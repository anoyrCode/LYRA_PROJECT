"""Membaca konfigurasi dan mengelola proyek aktif."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


def _aman(teks: str) -> str:
    """Buat teks aman ditaruh di dalam string TOML berkutip ganda.

    Tanpa ini, satu tanda kutip atau backslash di nama aplikasi membuat
    seluruh berkas konfigurasi tidak bisa diurai — LYRA gagal menyala, bukan
    sekadar kehilangan satu setelan.
    """
    return (teks.replace("\\", "\\\\").replace('"', '\\"')
            .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))


@dataclass
class SetelanWeb:
    """Setelan otomasi web. Semua punya nilai bawaan supaya konfigurasi yang
    dibuat sebelum fitur ini ada tetap bisa dimuat tanpa disunting.

    Modelnya sengaja BEDA dari [otak]. Tugas sesi pengemudi mekanis — baca
    daftar elemen bernomor, pilih satu nomor — dan giliran itulah yang diulang
    berkali-kali per perintah, jadi ia yang paling pantas murah.
    """
    model: str = "haiku"
    effort: str = "low"
    # Profil Chrome terpisah, BUKAN profil pribadi pengguna. Ini batas
    # keamanan utama fitur ini: yang bisa disentuh LYRA persis sebatas akun
    # yang pengguna login-kan sendiri di profil ini. Lihat spec bagian 5.5 —
    # termasuk kenapa akun bank tidak boleh ada di sana.
    profil: Path = field(
        default_factory=lambda: Path.home() / "AppData/Local/LYRA/chrome")
    # Bukan 9222. Port bawaan CDP sering sudah dipakai alat lain, termasuk
    # tools/periksa_halaman.py saat menguji halaman LYRA sendiri.
    port_debug: int = 9333
    # Loop yang tersesat adalah loop yang paling boros: tiap langkah membayar
    # satu giliran claude. Lebih baik berhenti dan bilang "tombolnya nggak
    # ketemu" daripada meraba sampai dua puluh.
    langkah_maks: int = 8


@dataclass
class Konfigurasi:
    sumber: Path
    kombinasi: str
    model: str
    effort: str
    batas_detik: int
    port: int
    bahasa: str
    suara: str
    laju: str
    nada: str
    menit_kedaluwarsa: int
    proyek_aktif: Path
    daftar_proyek: list[Path] = field(default_factory=list)
    # Bahasa yang KELUAR DARI SPEAKER — bukan bahasa jawaban di layar, dan
    # bukan bahasa pengenalan suara ([telinga] bahasa). "id" berarti tidak ada
    # yang berubah sama sekali; "ja" menyuruh model menulis kalimat Jepangnya
    # sendiri lewat penanda [UCAP ...]. Lihat lyra/ucapan.py.
    #
    # Ditaruh di sini, bukan bersama setelan suara lain di atas, karena
    # dataclass menuntut field bernilai bawaan datang setelah yang tidak.
    bahasa_suara: str = "id"
    watak: str = ""
    berkas_watak: Path | None = None
    vault: Path | None = None
    # Nama pengguna untuk sapaan di dashboard. Kosong berarti sapaan tanpa
    # nama — bukan nama bawaan yang salah.
    nama: str = ""
    # Nama aplikasi → path/nama executable, ditulis pengguna sendiri.
    # Model hanya boleh menyebut KUNCI-nya, tidak pernah path — itu batas
    # keamanan fitur [BUKA ...]. Lihat lyra/buka.py.
    aplikasi: dict[str, str] = field(default_factory=dict)
    # Otomasi web. Dipisah jadi dataclass sendiri karena isinya tumbuh
    # bersama-sama dan selalu dipakai bersama-sama — lyra/pengemudi.py
    # menerima objek ini utuh, bukan lima argumen lepas.
    web: SetelanWeb = field(default_factory=SetelanWeb)

    def set_proyek_aktif(self, path: Path) -> None:
        """Ganti proyek aktif dan simpan ke berkas konfigurasi."""
        path = Path(path)
        if not path.is_dir():
            raise ValueError(f"Folder tidak ada: {path}")
        self.proyek_aktif = path
        self._simpan()

    def _simpan(self) -> None:
        # Ditulis manual karena pustaka standar tidak bisa menulis TOML.
        daftar = ", ".join(f'"{p.as_posix()}"' for p in self.daftar_proyek)

        # PERHATIAN: blok ini menulis ulang SELURUH berkas dari field
        # dataclass. Setelan [lyra] yang baru HARUS ditambahkan di sini juga,
        # bukan cuma di muat() — kalau tidak, ia lenyap diam-diam begitu
        # pengguna mengganti project aktif.
        baris_lyra = []
        if self.vault:
            baris_lyra.append(f'vault = "{self.vault.as_posix()}"')
        if self.nama:
            baris_lyra.append(f'nama = "{self.nama}"')
        lyra = "\n[lyra]\n" + "\n".join(baris_lyra) + "\n" if baris_lyra else ""

        # PERHATIAN yang sama seperti [lyra] di atas: tanpa blok ini, seluruh
        # daftar aplikasi pengguna hilang begitu ia mengganti project aktif.
        #
        # Backslash diubah jadi garis miring depan, seperti as_posix() di
        # atas. Bukan kerapian: path aplikasi Windows hampir selalu
        # berbackslash, dan menuliskannya mentah ke string TOML biasa membuat
        # berkas ini TIDAK BISA DIBACA LAGI — LYRA gagal menyala sama sekali.
        # Windows sendiri menerima garis miring depan.
        # Kuncinya ikut dikutip. Berkas ini menyuruh pengguna memakai "nama
        # yang Anda ucapkan", dan TOML mengizinkan `"google chrome" = "..."`.
        # Menulis ulang kunci berspasi tanpa kutip merusak berkasnya sama
        # persis seperti backslash di atas — LYRA gagal menyala.
        #
        # Urutannya penting: backslash diubah jadi garis miring LEBIH DULU,
        # baru sisanya di-escape. Terbalik, escape-nya sendiri yang ikut
        # terganti.
        apl = ("\n[aplikasi]\n"
               + "\n".join(f'"{_aman(n)}" = "{_aman(p.replace(chr(92), "/"))}"'
                           for n, p in self.aplikasi.items())
               + "\n") if self.aplikasi else ""

        # PERHATIAN yang sama seperti [lyra] dan [aplikasi] di atas. Ditulis
        # SELALU, tidak cuma kalau berbeda dari bawaan: berkas ini juga
        # dokumentasi: pengguna harus bisa melihat setelan yang ada untuk
        # menyuntingnya. Path lewat as_posix() dengan alasan yang sama seperti
        # daftar aplikasi — backslash mentah membuat seluruh berkas ini tidak
        # bisa diurai dan LYRA gagal menyala.
        w = self.web
        web = (f"\n[web]\n"
               f'model = "{_aman(w.model)}"\n'
               f'effort = "{_aman(w.effort)}"\n'
               f'profil = "{Path(w.profil).as_posix()}"\n'
               f"port_debug = {w.port_debug}\n"
               f"langkah_maks = {w.langkah_maks}\n")
        isi = f"""[hotkey]
kombinasi = "{self.kombinasi}"

[otak]
model = "{self.model}"
effort = "{self.effort}"
batas_detik = {self.batas_detik}

[telinga]
port = {self.port}
bahasa = "{self.bahasa}"

[suara]
nama = "{self.suara}"
laju = "{self.laju}"
nada = "{self.nada}"
bahasa = "{self.bahasa_suara}"

[sesi]
menit_kedaluwarsa = {self.menit_kedaluwarsa}

[proyek]
aktif = "{self.proyek_aktif.as_posix()}"
daftar = [{daftar}]
{lyra}{apl}{web}"""
        self.sumber.write_text(isi, encoding="utf-8")


def _setelan_web(data: dict) -> SetelanWeb:
    """Baca bagian [web], jatuh ke bawaan untuk tiap kunci yang tidak ada.

    Per kunci, bukan per bagian: pengguna yang cuma menulis port_debug tetap
    mendapat model dan batas langkah yang benar.
    """
    bawaan = SetelanWeb()
    return SetelanWeb(
        model=str(data.get("model", bawaan.model)),
        effort=str(data.get("effort", bawaan.effort)),
        profil=Path(data["profil"]) if "profil" in data else bawaan.profil,
        port_debug=int(data.get("port_debug", bawaan.port_debug)),
        langkah_maks=int(data.get("langkah_maks", bawaan.langkah_maks)),
    )


def _bahasa_suara(nilai) -> str:
    """Normalkan saklar bahasa speaker jadi "ja" atau "id".

    Pencocokannya dulu persis `== "ja"`, jadi "JA", "ja-JP", atau "jp" — semua
    wajar ditulis orang — diam-diam berarti "id": kalimat Indonesia dibacakan
    dengan suara Jepang, bunyi rusak yang justru jadi alasan ucapan.py ada.
    """
    teks = str(nilai).strip().lower()
    return "ja" if teks.startswith(("ja", "jp")) else "id"


def peringatan_suara(konfig: "Konfigurasi") -> str:
    """Peringatan kalau bahasa speaker dan nama suaranya tidak sepasang.

    Kosong berarti tidak ada masalah. Pasangan yang salah tidak menghasilkan
    galat apa pun — cuma bunyi yang tidak bisa dimengerti, karena edge-tts
    membaca teks apa adanya menurut fonetik bahasa suaranya. Ini peringatan,
    bukan penolakan: LYRA tetap menyala.
    """
    suara_jepang = konfig.suara.lower().startswith("ja-")
    if suara_jepang and konfig.bahasa_suara != "ja":
        return (f'Suara "{konfig.suara}" berbahasa Jepang, tapi [suara] bahasa '
                f'bukan "ja". Kalimat Indonesia akan dibacakan dengan lafal '
                f"Jepang dan tidak bisa dimengerti.")
    if konfig.bahasa_suara == "ja" and not suara_jepang:
        return (f'[suara] bahasa = "ja", tapi suaranya "{konfig.suara}" bukan '
                f"suara Jepang. Kalimat Jepang akan dilafalkan salah.")
    return ""


def muat(path: Path) -> Konfigurasi:
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))

    # Watak disimpan di berkas terpisah supaya bisa disunting tanpa menyentuh
    # kode maupun konfigurasi. Tidak ada berkasnya berarti tanpa watak khusus.
    #
    # Path-nya ikut disimpan karena isinya TIDAK BOLEH dikirim sebagai argumen
    # baris perintah: di Windows `claude` adalah berkas batch, dan batch tidak
    # bisa menerima argumen yang mengandung baris baru — prosesnya mati diam
    # tanpa pesan apa pun. Lihat agent.py.
    berkas = path.parent / "watak.md"
    ada = berkas.is_file()

    return Konfigurasi(
        watak=berkas.read_text(encoding="utf-8") if ada else "",
        berkas_watak=berkas if ada else None,
        sumber=Path(path),
        kombinasi=data["hotkey"]["kombinasi"],
        model=data["otak"]["model"],
        effort=data["otak"]["effort"],
        batas_detik=data["otak"]["batas_detik"],
        port=data["telinga"]["port"],
        bahasa=data["telinga"]["bahasa"],
        suara=data["suara"]["nama"],
        # Nilai bawaan supaya konfigurasi lama tetap bisa dibaca.
        laju=data["suara"].get("laju", "+0%"),
        nada=data["suara"].get("nada", "+0Hz"),
        bahasa_suara=_bahasa_suara(data["suara"].get("bahasa", "id")),
        menit_kedaluwarsa=data["sesi"]["menit_kedaluwarsa"],
        proyek_aktif=Path(data["proyek"]["aktif"]),
        daftar_proyek=[Path(p) for p in data["proyek"]["daftar"]],
        vault=(Path(data["lyra"]["vault"])
               if "lyra" in data and "vault" in data["lyra"] else None),
        nama=data.get("lyra", {}).get("nama", ""),
        aplikasi={str(k): str(v) for k, v in data.get("aplikasi", {}).items()},
        web=_setelan_web(data.get("web", {})),
    )


def periksa_api_key() -> str | None:
    """Kembalikan peringatan kalau ANTHROPIC_API_KEY terpasang.

    Kunci API diam-diam menang atas login langganan, sehingga pemakaian
    berubah jadi tagihan pay-per-token tanpa pemberitahuan.
    """
    if os.environ.get("ANTHROPIC_API_KEY"):
        return (
            "ANTHROPIC_API_KEY terpasang di lingkungan ini. Kunci itu akan "
            "menimpa login langganan Anda dan LYRA akan menagih kredit API. "
            "Hapus variabel itu lalu jalankan ulang."
        )
    return None

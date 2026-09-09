"""Loop lihat-pikir-tindak untuk otomasi web.

KENAPA DUA LAPIS PENANDA: sesi Claude utama tidak pernah melihat halaman,
jadi menyuruhnya menyebut langkah sama dengan menyuruhnya menebak selector.
Ia hanya menyebut TUJUAN lewat "[WEB ...]". Sesi kedua — yang melihat snapshot
halaman — yang menyebut langkah.

Sesi kedua itu juga tidak tahu apa-apa tentang pengguna: tidak ada vault,
tidak ada nama proyek, tidak ada tool sama sekali. Isi halaman adalah masukan
tak tepercaya yang masuk ke prompt, jadi sesi yang membacanya dibuat sekosong
mungkin — kalau dibajak, yang dibajak adalah sesi yang tidak bisa berbuat
apa-apa dan tidak memegang rahasia apa pun.

Modul ini tidak menyentuh browser sendiri. Yang melakukannya chrome.py, dan
ia disuntikkan dari luar supaya seluruh logika di sini bisa diuji tanpa
browser — pytest tidak menjangkau perilaku Chrome.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from urllib.parse import urlparse

# Jeda supaya halaman sempat berubah sebelum snapshot berikutnya. Sengaja
# BUKAN menunggu "network idle": halaman modern tidak pernah benar-benar diam
# — iklan, telemetri, dan polling terus jalan — jadi menunggunya berarti
# menunggu selamanya.
_JEDA_MUAT = 1.2

# Kata yang membuat sebuah klik perlu ditanyakan lebih dulu.
#
# Dicocokkan sebagai POTONGAN, bukan kata utuh — dan itu kebalikan dari aturan
# di permissions.py, dengan sengaja. Di sana kecocokan longgar MEMBEBASKAN
# sesuatu ("ls" ikut membebaskan "lsof"), jadi harus ketat. Di sini kecocokan
# longgar MENAHAN sesuatu, jadi kelewat waspada cuma berarti satu dialog yang
# tidak perlu — sementara kelewat longgar berarti transaksi yang tidak pernah
# ditanyakan.
#
# BATAS REM INI: teks tombol ditulis oleh situsnya sendiri. Situs yang
# memusuhi pengguna bisa menamai tombol transfernya "Lanjut". Rem ini
# menangkap salah dengar dan kecelakaan, bukan situs jahat — lihat spec
# bagian 5.2, dan peringatan soal akun bank di config/lyra.toml.
_KATA_BAHAYA = (
    "bayar", "beli", "checkout", "pesan", "hapus", "kirim", "transfer",
    "konfirmasi", "submit", "langgan",
    "pay", "buy", "order", "delete", "remove", "send", "confirm",
    "purchase", "subscribe",
)


def tombol_berbahaya(label: str) -> bool:
    """Perlukah klik ini ditanyakan lebih dulu ke pengguna?"""
    return any(k in (label or "").lower() for k in _KATA_BAHAYA)


def _domain(url: str) -> str:
    host = (urlparse(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def lintas_domain(sekarang: str, tujuan: str) -> bool:
    """Apakah perpindahan ini keluar dari domain yang sedang dibuka?

    Pengguna menolak daftar putih domain saat brainstorming, jadi ini
    satu-satunya yang menahan data keluar. Halaman yang membajak pengemudi
    bisa mencoba "https://penyerang/?data=<isi halaman>", dan dialognya
    menampilkan alamat lengkap sehingga upaya itu terlihat.

    Subdomain yang berbeda dihitung berbeda, dan alamat tanpa host — file:,
    javascript: — selalu dianggap lintas. Keduanya bertanya lebih sering
    daripada perlu, dan itu arah salah yang benar untuk sebuah rem.
    """
    d_tujuan = _domain(tujuan)
    if not d_tujuan:
        return True
    return _domain(sekarang) != d_tujuan


# "[WEB tujuan]" atau "[WEB https://... | tujuan]"
#
# IGNORECASE dan tidak terikat ^...$, alasannya sama dengan buka.py: penanda
# yang tidak dikenali berarti permintaan pengguna hilang diam-diam, dan
# penanda yang tidak dibuang akan dibacakan keras-keras lewat speaker.
_PENANDA = re.compile(r"\[WEB\b([^\]]*)\]", re.IGNORECASE)


class Ditolak(Exception):
    """Usulan yang tidak boleh, atau tidak bisa, dijalankan."""


def _belah(isi: str) -> tuple[str | None, str]:
    """Pisahkan URL awal dari tujuan.

    Kiri hanya dianggap URL kalau ia benar-benar berskema http(s). Model
    memakai "|" sebagai tanda baca biasa juga, dan memperlakukan setiap "|"
    sebagai pemisah akan memotong tujuannya jadi separuh.
    """
    if "|" in isi:
        kiri, _, kanan = isi.partition("|")
        kiri, kanan = kiri.strip(), kanan.strip()
        if kiri.startswith(("http://", "https://")):
            return kiri, kanan
    return None, isi.strip()


def pisahkan(jawaban: str) -> tuple[str, list[tuple[str | None, str]]]:
    """Pisahkan penanda [WEB ...] dari teks jawaban.

    Bentuknya sengaja meniru buka.pisahkan() baris demi baris, termasuk
    perlakuan terhadap penanda yang muncul di tengah kalimat.

    Membatasi jadi satu tugas per perintah BUKAN tugas fungsi ini — itu
    keputusan main.py. Di sini semuanya harus tetap terlihat supaya yang
    kelebihan bisa dilaporkan, bukan hilang diam-diam.
    """
    baris_bersih: list[str] = []
    tugas: list[tuple[str | None, str]] = []

    for baris in jawaban.splitlines():
        ditemukan: list[tuple[str | None, str]] = []

        def ambil(cocok: re.Match) -> str:
            url, tujuan = _belah(cocok.group(1))
            if tujuan or url:
                ditemukan.append((url, tujuan))
            return ""

        sisa = _PENANDA.sub(ambil, baris)
        tugas.extend(ditemukan)

        if sisa == baris:                 # tidak ada penanda di baris ini
            baris_bersih.append(baris)
        elif sisa.strip():                # masih ada kalimat yang tersisa
            baris_bersih.append(sisa.strip())

    return "\n".join(baris_bersih).strip(), tugas


# Aksi yang boleh disebut sesi pengemudi. Satu penanda per giliran.
_AKSI = re.compile(
    r"\[(KLIK|KETIK|PERGI|GULIR|SELESAI|MENYERAH)\b([^\]]*)\]", re.IGNORECASE)


@dataclass
class Aksi:
    jenis: str                  # klik|ketik|pergi|gulir|selesai|menyerah
    nomor: int | None = None
    teks: str = ""
    enter: bool = False


def urai_aksi(jawaban: str) -> Aksi | None:
    """Ambil SATU aksi dari jawaban pengemudi.

    Mencari penanda, bukan mengurai seluruh jawaban — dan itu bukan
    kemalasan. Diverifikasi 2026-09-09: sesi claude tanpa tool MENGARANG teks
    yang menyerupai pemanggilan tool sebelum menyerah (bukti di
    spikes/HASIL.md). Pengurai yang menuntut jawaban bersih akan gagal di
    halaman sungguhan.

    Penanda pertama yang menang. Model yang tersendat kadang menulis beberapa
    sekaligus, dan menjalankan semuanya berarti bertindak di atas halaman yang
    penomorannya sudah basi begitu aksi pertama berjalan.
    """
    cocok = _AKSI.search(jawaban or "")
    if cocok is None:
        return None
    jenis = cocok.group(1).lower()
    isi = cocok.group(2).strip()

    if jenis in ("selesai", "menyerah"):
        return Aksi(jenis, teks=isi)
    if jenis == "gulir":
        return Aksi("gulir", teks=isi or "bawah")
    if jenis == "pergi":
        return Aksi("pergi", teks=isi)

    nomor, _, sisa = isi.partition(" ")
    if not nomor.isdigit():
        return None
    if jenis == "klik":
        return Aksi("klik", nomor=int(nomor))

    teks, enter = sisa.strip(), False
    if "|" in teks:
        kiri, _, kanan = teks.rpartition("|")
        if kanan.strip().upper() == "ENTER":
            teks, enter = kiri.strip(), True
    return Aksi("ketik", nomor=int(nomor), teks=teks, enter=enter)


class Pengemudi:
    """Loop lihat-pikir-tindak. Chrome dan sesi claude disuntikkan dari luar.

    Keduanya disuntikkan supaya tes bisa memalsukannya — cara yang sama sudah
    dipakai tests/test_alur.py untuk otak dan telinga. Perilaku browser tidak
    terjangkau pytest, jadi seluruh logika di sini harus bisa diuji tanpa
    browser sama sekali.

    Chrome maupun sesi claude baru dinyalakan saat tugas pertama datang, lalu
    dipakai ulang. Menyalakannya per perintah membuang detik yang terasa di
    alur suara; menyalakannya di awal berarti jendela Chrome nganggur
    sepanjang hari.
    """

    def __init__(self, setelan, buat_otak, buat_chrome,
                 jeda: float = _JEDA_MUAT):
        # `jeda` bisa dinolkan oleh tes. Tanpa itu satu berkas tes
        # menghabiskan sebelas detik hanya untuk tidur, dan seluruh suite
        # ini selesai dalam empat belas detik.
        self.setelan = setelan
        self._jeda = jeda
        self._buat_otak = buat_otak
        self._buat_chrome = buat_chrome
        self._otak = None
        self._chrome = None

    async def kerjakan(self, url_awal: str | None, tujuan: str,
                       tampilan, catatan) -> str:
        """Kerjakan satu tugas web, kembalikan kalimat untuk diucapkan.

        TIDAK melempar untuk kegagalan biasa: janji satu_putaran() adalah LYRA
        selalu kembali menunggu pemicu berikutnya, apa pun yang gagal. Yang
        keluar dari sini selalu kalimat yang layak diucapkan lewat speaker.
        Kegagalan browser yang sesungguhnya tetap naik sebagai chrome.TidakBisa
        dan ditangani main.py.
        """
        if self._chrome is None:
            self._chrome = self._buat_chrome()
        if self._otak is None:
            self._otak = self._buat_otak()
            await self._otak.nyalakan()
        else:
            # Percakapan dibuang di AWAL tiap tugas. Di dalam satu tugas ia
            # memang menumpuk — itu keputusan sadar — tapi antar tugas
            # menumpuknya berbahaya: tiap langkah menyisipkan isi halaman TAK
            # TEPERCAYA, jadi teks yang disuntikkan halaman di tugas pertama
            # masih ada di konteks saat tugas ketiga. Model juga masih bisa
            # melihat tujuan lama, yang bertentangan dengan janji watak_web.md
            # bahwa tujuannya tidak pernah berubah di tengah jalan.
            await self._otak.mulai_baru()

        await self._chrome.nyalakan()

        # URL awal datang dari sesi utama, jadi ia karangan model sama seperti
        # [BUKA https://...] — dan alamat bisa membawa data keluar. Aturan
        # berdiri di CLAUDE.md berlaku penuh: tidak ada cara bertanya berarti
        # tidak dibuka.
        if url_awal:
            boleh, alasan = await tampilan.tanya_buka(url_awal)
            if not boleh:
                return f"Nggak jadi dibuka, {alasan}"
            await self._chrome.pergi(url_awal)
            await asyncio.sleep(self._jeda)

        perintah = (f"Tujuan pengguna: {tujuan}\n\n"
                    "Pilih SATU aksi berikutnya.")
        sebelumnya = None

        for langkah in range(self.setelan.langkah_maks):
            blok, elemen, url = await self._chrome.snapshot()

            catatan.tambah("info", f"Web langkah {langkah + 1}")
            await tampilan.set_kejadian(catatan)

            hasil = await self._otak.jalankan(f"{perintah}\n\n{blok}")
            aksi = urai_aksi(hasil.detail or hasil.ringkasan)

            # Mentok = halaman DAN aksinya sama-sama berulang. Memakai
            # halamannya saja SALAH, dan sempat ditulis begitu: kasus tersering
            # justru halaman yang mirip setelah klik terakhir, lalu model bilang
            # SELESAI — penjaga yang cuma melihat halaman memotong giliran
            # konfirmasi itu dan melaporkan kegagalan untuk tugas yang berhasil.
            if aksi is None:
                # Satu giliran yang ngelantur tidak boleh membatalkan tugas.
                # Snapshot berikutnya akan menyodorkan daftarnya lagi, dan
                # `sebelumnya` sengaja TIDAK diperbarui: halaman yang tidak
                # pernah disentuh memang tidak berubah, dan melaporkannya
                # sebagai "halamannya nggak berubah" menyalahkan situs untuk
                # kesalahan model.
                perintah = ("Jawab HANYA dengan satu penanda aksi. "
                            f"Tujuan pengguna: {tujuan}")
                continue

            if (blok, aksi) == sebelumnya:
                return "Halamannya nggak berubah, aku berhenti dulu."
            sebelumnya = (blok, aksi)
            if aksi.jenis == "selesai":
                return aksi.teks or "Sudah selesai."
            if aksi.jenis == "menyerah":
                return aksi.teks or "Aku nggak nemu caranya."

            berhenti = await self._satu_aksi(aksi, elemen, url, tampilan)
            if berhenti is not None:
                return berhenti
            await asyncio.sleep(self._jeda)

        return "Udah aku coba beberapa langkah, tapi belum ketemu."

    async def _satu_aksi(self, aksi, elemen, url, tampilan) -> str | None:
        """Jalankan satu aksi. Kembalikan kalimat kalau loop harus berhenti."""
        if aksi.jenis == "gulir":
            await self._chrome.gulir(aksi.teks)
            return None

        if aksi.jenis == "pergi":
            if lintas_domain(url, aksi.teks):
                boleh, alasan = await tampilan.tanya_buka(aksi.teks)
                if not boleh:
                    return f"Nggak jadi pindah, {alasan}"
            await self._chrome.pergi(aksi.teks)
            return None

        # Klik dan ketik: nomornya harus ada di daftar yang LYRA susun sendiri.
        # Nomor karangan bukan kegagalan — snapshot berikutnya akan menyodorkan
        # daftarnya lagi, dan batas langkah yang menutup kalau model ngotot.
        if not aksi.nomor or aksi.nomor > len(elemen):
            return None
        el = elemen[aksi.nomor - 1]

        if aksi.jenis == "klik":
            label = el.get("label", "")

            # Tautan yang keluar domain diperlakukan sama dengan [PERGI].
            # Tanpa ini remnya bocor lewat pintu belakang: model mengklik
            # iklan atau tautan pihak ketiga, halaman berpindah, dan LYRA
            # terus mengemudi di situs yang tidak pernah disetujui pengguna.
            tuju = el.get("href") or ""
            if tuju and lintas_domain(url, tuju):
                boleh, alasan = await tampilan.tanya_buka(tuju)
                if not boleh:
                    return f"Nggak jadi pindah, {alasan}"
            elif tombol_berbahaya(label):
                boleh, alasan = await tampilan.tanya_klik(label, url)
                if not boleh:
                    return f"Nggak jadi diklik, {alasan}"

            await self._chrome.klik(el)
            return None

        await self._chrome.ketik(el, aksi.teks, aksi.enter)
        return None

    async def matikan(self) -> None:
        """Wajib dipanggil saat LYRA berhenti.

        Tanpa ini Chrome tertinggal hidup beserta renderer dan GPU-nya —
        sepuluh proses per peluncuran, diukur 2026-09-09.
        """
        if self._chrome is not None:
            await self._chrome.matikan()
            self._chrome = None
        if self._otak is not None:
            await self._otak.matikan()
            self._otak = None

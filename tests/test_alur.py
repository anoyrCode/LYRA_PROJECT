import asyncio
from pathlib import Path

import pytest

import lyra.main
from lyra.agent import Hasil
from lyra.main import satu_putaran, sebut_hotkey, sesi_kedaluwarsa


@pytest.fixture(autouse=True)
def jangan_tulis_log_asli(monkeypatch):
    """Tes tidak boleh menulis ke logs/ milik LYRA yang sungguhan.

    Tanpa ini, menjalankan pytest meninggalkan baris palsu di log harian dan
    membuat log tidak bisa dipercaya saat menelusuri masalah nyata.
    """
    monkeypatch.setattr(lyra.main, "_catat", lambda baris: None)


class OtakPalsu:
    def __init__(self, hasil=None, hidup=True):
        self.diterima = []
        self._hidup = hidup
        self._hasil = hasil or Hasil(ringkasan="Sudah diperbaiki.",
                                     detail="Detail panjang.")

    def hidup(self):
        return self._hidup

    async def jalankan(self, perintah, saat_tumbuh=None, saat_berpikir=None):
        self.diterima.append(perintah)
        if saat_berpikir is not None:
            await saat_berpikir(37)               # tiru proses berpikir
            await saat_berpikir(184)
        if saat_tumbuh is not None:
            await saat_tumbuh("Sudah")            # tiru jawaban yang tumbuh
            await saat_tumbuh("Sudah diperbaiki.")
        return self._hasil


class OtakMeledak:
    def hidup(self):
        return True

    async def jalankan(self, perintah, saat_tumbuh=None, saat_berpikir=None):
        raise RuntimeError("proses otak mati")


class TampilanPalsu:
    def __init__(self):
        self.status, self.keadaan = [], []
        self.ucapan, self.jawaban, self.detail, self.kaki = [], [], [], []
        self.tumbuh, self.berpikir = [], []
        self.tugas = []
        self.kejadian = []
        self.agenda = []
        self.ditanya = []
        self.jawab_izin = True

    async def tanya_buka(self, url):
        self.ditanya.append(url)
        return self.jawab_izin, ("Diizinkan pengguna." if self.jawab_izin
                                 else "Ditolak pengguna.")

    async def set_status(self, t, keadaan="diam"):
        self.status.append(t)
        self.keadaan.append(keadaan)

    async def set_dengar(self, t): self.ucapan.append(t)
    async def set_jawaban(self, t): self.jawaban.append(t)
    async def set_tumbuh(self, t): self.tumbuh.append(t)
    async def set_berpikir(self, n): self.berpikir.append(n)
    async def set_detail(self, t): self.detail.append(t)
    async def set_kaki(self, t): self.kaki.append(t)
    async def set_tugas(self, daftar): self.tugas.append(daftar)
    async def set_kejadian(self, catatan): self.kejadian.append(catatan)
    async def set_agenda(self, a): self.agenda.append(a)


class Konfig:
    suara = "id-ID-ArdiNeural"
    proyek_aktif = Path("C:/Users/ASUS/LYRA")
    batas_detik = 60
    menit_kedaluwarsa = 15
    vault = None
    aplikasi = {"chrome": "chrome.exe"}
    bahasa_suara = "id"


class KonfigJepang(Konfig):
    suara = "ja-JP-NanamiNeural"
    bahasa_suara = "ja"


def berbahasa_jepang(teks: str) -> bool:
    """Ada huruf non-latin, dan tidak ada satu pun kata beraksara latin.

    Kata latin yang lolos ke dalam kalimat Jepang tetap terdengar rusak —
    suara Jepang melafalkannya sebagai bahasa Inggris.
    """
    return (any(ord(c) > 127 for c in teks)
            and not any(c.isascii() and c.isalpha() for c in teks))


def perekam():
    diucapkan = []

    async def ucap(teks, suara):
        diucapkan.append(teks)

    return diucapkan, ucap


async def test_alur_penuh_mengucapkan_ringkasan():
    diucapkan, ucap = perekam()
    otak, tampilan = OtakPalsu(), TampilanPalsu()
    await satu_putaran(otak, tampilan, Konfig(), ucap, "perbaiki error")

    assert otak.diterima == ["perbaiki error"]
    assert diucapkan == ["Sudah diperbaiki."]
    assert tampilan.jawaban == ["Sudah diperbaiki."]
    assert "Detail panjang." in tampilan.detail


async def test_proses_berpikir_ditampilkan():
    """Model berpikir 4-5 detik sebelum teks pertama muncul. Tanpa tanda
    apa pun, layar terlihat membeku selama itu."""
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert tampilan.berpikir == [37, 184]


async def test_jawaban_ditampilkan_selagi_tumbuh():
    """Otak butuh beberapa detik menjawab; potongannya harus tampil selagi
    dibentuk supaya tampilan tidak terlihat membeku."""
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert tampilan.tumbuh == ["Sudah", "Sudah diperbaiki."]


async def test_ucapan_ditampilkan_sebelum_dikerjakan():
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert tampilan.ucapan == ["halo"]


async def test_suara_kosong_tidak_memanggil_otak():
    diucapkan, ucap = perekam()
    otak = OtakPalsu()
    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "   ")
    assert otak.diterima == []
    assert any("terdengar" in t.lower() for t in diucapkan)


async def test_penolakan_diucapkan_bukan_didiamkan():
    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(
        ringkasan="Saya tidak bisa menjalankan perintah lewat suara.",
        detail="", ditolak=["Bash"],
    ))
    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "hapus semua")
    assert diucapkan and "tidak bisa" in diucapkan[0].lower()


async def test_lampu_menyala_kerja_lalu_kembali_diam():
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert "kerja" in tampilan.keadaan
    assert tampilan.keadaan[-1] == "diam"


async def test_otak_gagal_tidak_menjatuhkan_putaran():
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    # Tidak boleh melempar keluar — LYRA harus kembali menunggu pemicu.
    await satu_putaran(OtakMeledak(), tampilan, Konfig(), ucap, "apa saja")
    assert diucapkan, "kegagalan harus terdengar, bukan didiamkan"
    assert tampilan.detail, "jejak kegagalan harus muncul di layar"
    assert tampilan.keadaan[-1] == "gagal"


def test_hotkey_ditulis_agar_bisa_dibaca_orang():
    assert sebut_hotkey("<ctrl>+<alt>+<space>") == "Ctrl+Alt+Spasi"


def test_hotkey_huruf_biasa_jadi_huruf_besar():
    assert sebut_hotkey("<ctrl>+<shift>+j") == "Ctrl+Shift+J"


def test_sesi_pertama_belum_kedaluwarsa():
    assert sesi_kedaluwarsa(None, menit=15, sekarang=1000.0) is False


def test_sesi_masih_segar():
    assert sesi_kedaluwarsa(1000.0, menit=15, sekarang=1000.0 + 14 * 60) is False


def test_sesi_lewat_batas_kedaluwarsa():
    assert sesi_kedaluwarsa(1000.0, menit=15, sekarang=1000.0 + 16 * 60) is True


# ---------- penyegaran panel tugas ----------

async def test_tugas_tidak_disegarkan_kalau_vault_tidak_diset(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert dipanggil == []
    assert tampilan.tugas == []


async def test_tugas_disegarkan_setelah_perintah_berhasil(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or ["palsu"])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, konfig, ucap, "halo")
    # Dipanggil dua kali sekarang: sekali menyusun konteks untuk model,
    # sekali menyegarkan panel. Yang diuji di sini penyegarannya terjadi,
    # bukan berapa kali berkasnya dibaca.
    assert (konfig.proyek_aktif, konfig.vault) in dipanggil
    assert tampilan.tugas == [["palsu"]]


async def test_tugas_disegarkan_setelah_timeout(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])

    class OtakTimeout:
        def hidup(self):
            return True

        async def jalankan(self, perintah, saat_tumbuh=None, saat_berpikir=None):
            raise asyncio.TimeoutError()

    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakTimeout(), TampilanPalsu(), konfig, ucap, "halo")
    # Dipanggil dua kali sekarang: sekali menyusun konteks untuk model,
    # sekali menyegarkan panel. Yang diuji di sini penyegarannya terjadi,
    # bukan berapa kali berkasnya dibaca.
    assert (konfig.proyek_aktif, konfig.vault) in dipanggil


async def test_tugas_disegarkan_setelah_otak_gagal(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakMeledak(), TampilanPalsu(), konfig, ucap, "halo")
    # Dipanggil dua kali sekarang: sekali menyusun konteks untuk model,
    # sekali menyegarkan panel. Yang diuji di sini penyegarannya terjadi,
    # bukan berapa kali berkasnya dibaca.
    assert (konfig.proyek_aktif, konfig.vault) in dipanggil


async def test_tugas_tidak_disegarkan_kalau_suara_kosong(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), konfig, ucap, "   ")
    assert dipanggil == []


# ---------- jalur tulis: model mengusulkan, LYRA menulis ----------

class KonfigVault(Konfig):
    def __init__(self, vault, proyek=None):
        self.vault = vault
        if proyek is not None:
            self.proyek_aktif = proyek


async def test_usulan_catat_ditulis_dan_tidak_ikut_terucap(tmp_path):
    """Ujung ke ujung: model mengusulkan lewat penanda, LYRA yang menulis,
    dan yang terucap sudah bersih dari penanda."""
    vault = tmp_path / "vault"
    vault.mkdir()
    proyek = tmp_path / "proyekku"

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(
        ringkasan="Sudah aku catat.",
        detail="Sudah aku catat.",
        dicatat=[("agenda", "- 2026-09-08 14:30 (meeting) Rapat tim")],
    ))
    tampilan = TampilanPalsu()

    await satu_putaran(otak, tampilan, KonfigVault(vault, proyek), ucap,
                       "tambah agenda rapat tim")

    assert (vault / "Agenda.md").read_text(encoding="utf-8") == \
        "- 2026-09-08 14:30 (meeting) Rapat tim\n"
    assert diucapkan == ["Sudah aku catat."]
    assert "CATAT" not in diucapkan[0]


async def test_usulan_yang_ditolak_tidak_menjatuhkan_giliran(tmp_path):
    """Model bisa mengusulkan baris yang tidak sah. Giliran ini tetap
    selesai dan jawabannya tetap terucap — penolakan bukan kegagalan LYRA."""
    vault = tmp_path / "vault"
    vault.mkdir()

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Beres.", detail="Beres.",
                           dicatat=[("agenda", "rm -rf /")]))

    await satu_putaran(otak, TampilanPalsu(), KonfigVault(vault), ucap,
                       "apa saja")

    assert diucapkan == ["Beres."]
    assert not (vault / "Agenda.md").exists()


async def test_otak_yang_mati_diberitahukan_ke_pengguna():
    """Menyalakan ulang otak membuang konteks percakapan. Kalau itu terjadi
    diam-diam, LYRA terlihat tiba-tiba lupa tanpa sebab."""
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    catatan = lyra.main.kejadian.Catatan()

    await satu_putaran(OtakPalsu(hidup=False), tampilan, Konfig(), ucap,
                       "halo", catatan)

    teks = [k.teks for k in catatan.semua()]
    assert any("dinyalakan ulang" in t.lower() for t in teks), teks


async def test_otak_hidup_tidak_memberi_peringatan_palsu():
    _, ucap = perekam()
    catatan = lyra.main.kejadian.Catatan()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), Konfig(), ucap, "halo",
                       catatan)
    teks = [k.teks for k in catatan.semua()]
    assert not any("dinyalakan ulang" in t.lower() for t in teks), teks


# ---------- isi vault disuapkan, bukan dibaca Claude ----------

async def test_konteks_kosong_kalau_vault_tidak_diatur():
    assert lyra.main.konteks_vault(Konfig()) == ""


async def test_konteks_kosong_kalau_tidak_ada_apa_apa(tmp_path):
    """Perintah biasa tidak perlu membawa beban token yang tidak dipakai."""
    vault = tmp_path / "vault"
    vault.mkdir()
    assert lyra.main.konteks_vault(KonfigVault(vault, tmp_path / "p")) == ""


async def test_konteks_memuat_tugas_dan_agenda_yang_relevan(tmp_path):
    """Claude tidak boleh membaca vault — isinya disisipkan ke perintah.
    Yang sudah selesai dan yang sudah lewat tidak ikut: keduanya cuma
    menambah token tanpa menjawab apa pun."""
    from datetime import datetime
    vault = tmp_path / "vault"
    (vault / "Tugas").mkdir(parents=True)
    proyek = tmp_path / "proyekku"
    (vault / "Tugas" / "proyekku.md").write_text(
        "- [ ] (tinggi) fix bug login\n- [x] sudah selesai\n", encoding="utf-8")
    (vault / "Agenda.md").write_text(
        "- 2026-09-01 09:00 Sudah lewat\n"
        "- 2026-09-20 14:30 Rapat nanti — Zoom\n", encoding="utf-8")

    teks = lyra.main.konteks_vault(KonfigVault(vault, proyek),
                                   sekarang=datetime(2026, 9, 7, 12, 0))

    assert "fix bug login" in teks
    assert "sudah selesai" not in teks
    assert "Rapat nanti" in teks
    assert "Sudah lewat" not in teks
    assert "<data-lyra>" in teks


async def test_konteks_disisipkan_ke_perintah_tapi_tidak_ke_tampilan(tmp_path):
    """Yang dilihat dan dicatat tetap kalimat pengguna; konteksnya cuma
    untuk model."""
    vault = tmp_path / "vault"
    (vault / "Tugas").mkdir(parents=True)
    proyek = tmp_path / "proyekku"
    (vault / "Tugas" / "proyekku.md").write_text(
        "- [ ] fix bug login\n", encoding="utf-8")

    _, ucap = perekam()
    otak, tampilan = OtakPalsu(), TampilanPalsu()
    await satu_putaran(otak, tampilan, KonfigVault(vault, proyek), ucap,
                       "tugas apa yang belum selesai")

    assert "fix bug login" in otak.diterima[0]
    assert otak.diterima[0].endswith("tugas apa yang belum selesai")
    assert tampilan.ucapan == ["tugas apa yang belum selesai"]


async def test_penanda_tidak_pernah_sampai_ke_ringkasan():
    """ambil_ringkasan() memakai baris TERAKHIR, dan watak.md menyuruh model
    menaruh kalimat ucapannya di sana. Kalau penandanya belum dibuang saat
    ringkasan dihitung, penanda itu yang akan diucapkan lewat speaker."""
    from lyra.agent import ambil_ringkasan
    from lyra.catat import pisahkan

    mentah = ("Aku catat agendanya ya.\n"
              "[CATAT agenda] - 2026-09-08 14:30 Rapat tim")
    bersih, perintah = pisahkan(mentah)

    assert ambil_ringkasan(bersih) == "Aku catat agendanya ya."
    assert perintah == [("agenda", "- 2026-09-08 14:30 Rapat tim")]


async def test_usulan_buka_dijalankan(monkeypatch):
    """Ujung ke ujung: model mengusulkan lewat penanda, LYRA yang membuka."""
    dibuka = []

    async def palsu(sasaran, aplikasi, tanya=None):
        dibuka.append((sasaran, aplikasi))
        return sasaran

    monkeypatch.setattr(lyra.main.buka, "jalankan", palsu)

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Chrome-nya udah kebuka.",
                           detail="Chrome-nya udah kebuka.",
                           dibuka=["chrome"]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "buka chrome")

    assert dibuka == [("chrome", {"chrome": "chrome.exe"})]
    assert diucapkan == ["Chrome-nya udah kebuka."]
    assert "BUKA" not in diucapkan[0]


async def test_usulan_buka_yang_ditolak_tidak_menjatuhkan_giliran(monkeypatch):
    """Model bisa mengusulkan nama yang tidak ada di daftar. Giliran tetap
    selesai — penolakan bukan kegagalan LYRA."""
    async def tolak(sasaran, aplikasi, tanya=None):
        raise lyra.main.buka.Ditolak("aplikasi tidak ada di daftar: 'anu'")

    monkeypatch.setattr(lyra.main.buka, "jalankan", tolak)

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Beres.", detail="Beres.",
                           dibuka=["anu"]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "buka anu")

    assert diucapkan, "giliran harus tetap selesai dan terdengar"


async def test_gagal_buka_tidak_diucapkan_sebagai_keberhasilan(monkeypatch):
    """Model sudah menulis "udah kebuka" sebelum LYRA mencoba. Kalau
    gagalnya cuma jadi chip kecil di panel, pengguna mendengar kabar baik
    untuk sesuatu yang tidak pernah terbuka."""
    async def tolak(sasaran, aplikasi, tanya=None):
        raise lyra.main.buka.Ditolak("aplikasi tidak terpasang")

    monkeypatch.setattr(lyra.main.buka, "jalankan", tolak)

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Chrome-nya udah kebuka.",
                           detail="Chrome-nya udah kebuka.",
                           dibuka=["chrome"]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "buka chrome")

    assert "udah kebuka" not in diucapkan[0].lower()
    assert "gagal" in diucapkan[0].lower()


async def test_penanda_berulang_tidak_membuka_berkali_kali(monkeypatch):
    """Model yang tersendat bisa mengulang penanda yang sama belasan kali.
    Baris kembar di catatan gampang dibatalkan; belasan proses tidak."""
    dibuka = []

    async def palsu(sasaran, aplikasi, tanya=None):
        dibuka.append(sasaran)
        return sasaran

    monkeypatch.setattr(lyra.main.buka, "jalankan", palsu)

    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Beres.", detail="Beres.",
                           dibuka=["chrome"] * 12))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "buka chrome")

    assert dibuka == ["chrome"]


async def test_banyak_sasaran_berbeda_dibatasi(monkeypatch):
    dibuka = []

    async def palsu(sasaran, aplikasi, tanya=None):
        dibuka.append(sasaran)
        return sasaran

    monkeypatch.setattr(lyra.main.buka, "jalankan", palsu)

    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Beres.", detail="Beres.",
                           dibuka=["a", "b", "c", "d", "e"]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "buka semua")

    assert len(dibuka) == lyra.main.BATAS_BUKA


async def test_url_dikonfirmasi_lewat_dialog(monkeypatch):
    """Alamat URL sepenuhnya ditentukan model dan bisa membawa data keluar,
    jadi dialognya harus muncul dan menampilkan URL lengkapnya."""
    diteruskan = []

    async def palsu(sasaran, aplikasi, tanya=None):
        diteruskan.append(tanya)
        return sasaran

    monkeypatch.setattr(lyra.main.buka, "jalankan", palsu)

    _, ucap = perekam()
    tampilan = TampilanPalsu()
    otak = OtakPalsu(Hasil(ringkasan="Kebuka.", detail="Kebuka.",
                           dibuka=["https://youtube.com"]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "buka youtube")

    assert diteruskan == [tampilan.tanya_buka]


# ---------- daftar aplikasi terpasang disuapkan, bukan dibaca Claude ----------

async def test_konteks_aplikasi_disisipkan_saat_ditanya(monkeypatch):
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Discord", "Spotify"])
    blok = await lyra.main.konteks_aplikasi("di laptop saya ada aplikasi spotify?")
    assert "<data-aplikasi>" in blok
    assert "Spotify" in blok and "Discord" in blok


async def test_blok_aplikasi_tidak_bentrok_dengan_blok_vault(monkeypatch):
    """agent.py memberi tahu model bahwa TIDAK ADA <data-lyra> berarti tidak
    ada tugas dan agenda. Kalau daftar aplikasi memakai tag yang sama, satu
    blok aplikasi terbaca seolah membawa keterangan tugas."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Discord"])
    blok = await lyra.main.konteks_aplikasi("aplikasi apa saja")
    assert "<data-lyra>" not in blok


async def test_konteks_aplikasi_kosong_untuk_perintah_biasa(monkeypatch):
    """konteks_vault() sudah menetapkan prinsipnya: perintah biasa tidak perlu
    membawa beban token yang tidak dipakai. Daftar ini ~6 KB."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Discord", "Spotify"])
    for biasa in ("perbaiki error di main.py", "tugas apa yang belum selesai",
                  "jam berapa sekarang"):
        assert await lyra.main.konteks_aplikasi(biasa) == ""


async def test_kata_pemicu_dicocokkan_sebagai_kata_utuh(monkeypatch):
    """Pelajaran yang sama dengan `ls` yang tidak boleh membebaskan `lsof`:
    tanpa batas kata, perintah koding biasa ikut menyeret 6 KB nama."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Discord"])
    for palsu in ("periksa reinstalasi modul ini", "lihat diagraminstalasi"):
        assert await lyra.main.konteks_aplikasi(palsu) == "", palsu

    # Bentuk berimbuhan yang MEMANG soal aplikasi tetap harus terpicu.
    for asli in ("aplikasinya apa saja", "sudah terinstall belum",
                 "program apa yang terpasang"):
        assert await lyra.main.konteks_aplikasi(asli) != "", asli


async def test_konteks_aplikasi_tidak_terpicu_oleh_buka(monkeypatch):
    """"buka chrome" adalah perintah tersering, dan daftar putih [aplikasi]
    sudah ada di system prompt untuk itu. Memicunya di sini cuma menambah
    6 KB di giliran tersibuk."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Discord"])
    assert await lyra.main.konteks_aplikasi("buka chrome") == ""


async def test_blok_tetap_dikirim_walau_tidak_ada_yang_terbaca(monkeypatch):
    """Kalau blok kosong berarti "" , model tidak bisa membedakan "tidak
    ditanyakan" dari "sudah diperiksa tapi nihil" — lalu menyuruh pengguna
    mengulang pertanyaan selamanya."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang", lambda: [])
    blok = await lyra.main.konteks_aplikasi("aplikasi apa saja yang terpasang")
    assert "<data-aplikasi>" in blok
    assert "(0)" in blok


async def test_daftar_aplikasi_ikut_ke_otak(monkeypatch):
    """Ujung ke ujung: yang diterima otak membawa datanya, sementara yang
    ditampilkan ke pengguna tetap kalimat aslinya."""
    monkeypatch.setattr(lyra.main.aplikasi, "daftar_terpasang",
                        lambda: ["Spotify"])
    otak = OtakPalsu()
    tampilan = TampilanPalsu()
    _, ucap = perekam()

    await satu_putaran(otak, tampilan, Konfig(), ucap,
                       "ada aplikasi spotify nggak?")

    assert "Spotify" in otak.diterima[0]
    assert tampilan.ucapan == ["ada aplikasi spotify nggak?"]


# ---------- otomasi web ----------

class PengemudiPalsu:
    def __init__(self, kalimat="Videonya udah diputar.", galat=None):
        self.dipanggil = []
        self._kalimat = kalimat
        self._galat = galat

    async def kerjakan(self, url_awal, tujuan, tampilan, catatan):
        self.dipanggil.append((url_awal, tujuan))
        if self._galat is not None:
            raise self._galat
        return self._kalimat


async def test_penanda_web_memanggil_pengemudi():
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    p = PengemudiPalsu()
    otak = OtakPalsu(Hasil(ringkasan="Bentar ya.", detail="Bentar ya.",
                           web=[(None, "putar video")]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "putar video",
                       pengemudi_web=p)

    assert p.dipanggil == [(None, "putar video")]
    # Yang diucapkan adalah kalimat penutup pengemudi, bukan kalimat pembuka
    # sesi utama — kalau tidak, pengguna mendengar kabar sebelum kerjanya.
    assert diucapkan == ["Videonya udah diputar."]
    assert tampilan.jawaban[-1] == "Videonya udah diputar."


async def test_url_awal_diteruskan_ke_pengemudi():
    _, ucap = perekam()
    p = PengemudiPalsu()
    otak = OtakPalsu(Hasil(
        ringkasan="Bentar.", detail="Bentar.",
        web=[("https://youtube.test/results?q=anjing", "putar")]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "putar lagu",
                       pengemudi_web=p)

    assert p.dipanggil == [("https://youtube.test/results?q=anjing", "putar")]


async def test_penanda_web_kedua_diabaikan():
    """Dua tugas browser berebut satu Chrome adalah cara paling mudah membuat
    keduanya gagal separuh jalan."""
    _, ucap = perekam()
    p = PengemudiPalsu()
    otak = OtakPalsu(Hasil(ringkasan="Oke.", detail="Oke.",
                           web=[(None, "tugas satu"), (None, "tugas dua")]))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "dua tugas",
                       pengemudi_web=p)

    assert p.dipanggil == [(None, "tugas satu")]


async def test_pengemudi_gagal_tidak_menjatuhkan_putaran():
    """Janji satu_putaran(): apa pun yang gagal, LYRA kembali menunggu pemicu
    berikutnya."""
    from lyra import chrome

    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    p = PengemudiPalsu(galat=chrome.TidakBisa("Chrome tidak ketemu"))
    otak = OtakPalsu(Hasil(ringkasan="Bentar.", detail="Bentar.",
                           web=[(None, "putar video")]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "putar video",
                       pengemudi_web=p)

    assert diucapkan and "Chrome tidak ketemu" in diucapkan[-1]
    assert tampilan.status[-1] == "siap"


async def test_tanpa_penanda_web_pengemudi_tidak_disentuh():
    """Loop hanya menyala kalau penandanya muncul — tidak pernah spekulatif.
    Disiplin yang sama dengan konteks_aplikasi()."""
    _, ucap = perekam()
    p = PengemudiPalsu()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), Konfig(), ucap, "halo",
                       pengemudi_web=p)
    assert p.dipanggil == []


async def test_penanda_web_tanpa_pengemudi_tidak_melempar():
    """Jalur masuk yang lupa meneruskan pengemudi_web tidak boleh membuat
    seluruh giliran mati."""
    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Oke.", detail="Oke.",
                           web=[(None, "putar video")]))
    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "putar")


async def test_pengemudi_kehabisan_waktu_tidak_mematikan_lyra():
    """satu_putaran() berjanji tidak pernah melempar keluar. Blok web ada di
    LUAR try/except besar yang menjaga panggilan otak utama, jadi
    asyncio.TimeoutError dari giliran pengemudi — sangat mungkin, satu tugas
    bisa delapan giliran — akan lolos, menjatuhkan while True di jalankan(),
    dan mematikan seluruh sesi pengguna gara-gara satu langkah browser."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    p = PengemudiPalsu(galat=asyncio.TimeoutError())
    otak = OtakPalsu(Hasil(ringkasan="Bentar.", detail="Bentar.",
                           web=[(None, "putar video")]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "putar video",
                       pengemudi_web=p)

    assert tampilan.status[-1] == "siap"
    assert diucapkan


async def test_pengemudi_galat_tak_terduga_tidak_mematikan_lyra():
    """ConnectionClosed dari websockets juga bukan Ditolak maupun TidakBisa."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    p = PengemudiPalsu(galat=RuntimeError("sambungan browser putus"))
    otak = OtakPalsu(Hasil(ringkasan="Bentar.", detail="Bentar.",
                           web=[(None, "putar video")]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "putar video",
                       pengemudi_web=p)

    assert tampilan.status[-1] == "siap"
    assert diucapkan


# ---------- suara bahasa Jepang, layar tetap bahasa Indonesia ----------

async def test_jepang_mengucapkan_kalimat_ucap_bukan_ringkasan():
    """Inti fiturnya: layar dan speaker memakai bahasa yang berbeda."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    otak = OtakPalsu(Hasil(ringkasan="Udah kok, typo-nya di baris 34.",
                           detail="Detail panjang.",
                           ucapan="直しといたよ、34行目のタイポ。"))

    await satu_putaran(otak, tampilan, KonfigJepang(), ucap, "perbaiki")

    assert diucapkan == ["直しといたよ、34行目のタイポ。"]
    assert tampilan.jawaban == ["Udah kok, typo-nya di baris 34."]


async def test_bahasa_indonesia_tidak_terpengaruh_penanda_ucap():
    """Saklar mati berarti yang diucapkan tetap ringkasan Indonesianya, walau
    modelnya kebetulan menulis [UCAP ...]."""
    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Udah kok.", detail="d",
                           ucapan="直しといたよ。"))

    await satu_putaran(otak, TampilanPalsu(), Konfig(), ucap, "perbaiki")

    assert diucapkan == ["Udah kok."]


async def test_jepang_tanpa_penanda_ucap_memakai_cadangan():
    """Model kadang lupa. Yang tidak boleh terjadi adalah kalimat Indonesia
    dibacakan dengan lafal Jepang — itu tidak bisa dimengerti sama sekali."""
    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Udah kok, typo-nya di baris 34.",
                           detail="d"))

    await satu_putaran(otak, TampilanPalsu(), KonfigJepang(), ucap, "perbaiki")

    assert berbahasa_jepang(diucapkan[0]), diucapkan


async def test_jepang_tidak_terdengar_diucapkan_dalam_jepang():
    """Kalimat LYRA sendiri, bukan milik model — dan justru yang paling
    sering terdengar, karena salah dengar itu sering."""
    diucapkan, ucap = perekam()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), KonfigJepang(), ucap, "   ")
    assert berbahasa_jepang(diucapkan[0]), diucapkan


async def test_jepang_kegagalan_diucapkan_dalam_jepang():
    diucapkan, ucap = perekam()
    await satu_putaran(OtakMeledak(), TampilanPalsu(), KonfigJepang(), ucap, "apa")
    assert berbahasa_jepang(diucapkan[0]), diucapkan


async def test_jepang_gagal_buka_diucapkan_dalam_jepang():
    """Penolakan membawa alasan berbahasa Indonesia ("nama tidak dikenal").
    Alasannya tetap ke layar; yang ke speaker harus tetap Jepang."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    tampilan.jawab_izin = False
    otak = OtakPalsu(Hasil(ringkasan="Situsnya udah aku minta buka.",
                           detail="d", ucapan="開いておいたよ。",
                           dibuka=["https://contoh.test"]))

    await satu_putaran(otak, tampilan, KonfigJepang(), ucap, "buka situs")

    assert berbahasa_jepang(diucapkan[0]), diucapkan
    assert tampilan.jawaban[0].startswith("Gagal buka:")


async def test_gagal_buka_bahasa_indonesia_tetap_menyebut_alasannya():
    """Regresi arah sebaliknya: jalur Indonesia tidak boleh ikut kehilangan
    alasan penolakan dari speaker."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    tampilan.jawab_izin = False
    otak = OtakPalsu(Hasil(ringkasan="Situsnya udah aku minta buka.",
                           detail="d", dibuka=["https://contoh.test"]))

    await satu_putaran(otak, tampilan, Konfig(), ucap, "buka situs")

    assert diucapkan[0].startswith("Gagal buka:")


async def test_kalimat_yang_diucapkan_tercatat_di_log(monkeypatch):
    """Tanpa jejak ini tidak ada cara memeriksa apa yang benar-benar terdengar:
    baris HASIL berisi teks layar, dan sejak suaranya berbahasa lain keduanya
    tidak lagi sama."""
    baris = []
    monkeypatch.setattr(lyra.main, "_catat", baris.append)
    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Udah kok.", detail="d",
                           ucapan="直しといたよ。"))

    await satu_putaran(otak, TampilanPalsu(), KonfigJepang(), ucap, "perbaiki")

    assert "UCAP: 直しといたよ。" in baris


async def test_bahasa_indonesia_tidak_menambah_baris_log_kembar(monkeypatch):
    """Kalau yang diucapkan sama dengan yang di layar, HASIL sudah cukup."""
    baris = []
    monkeypatch.setattr(lyra.main, "_catat", baris.append)
    _, ucap = perekam()

    await satu_putaran(OtakPalsu(), TampilanPalsu(), Konfig(), ucap, "halo")

    assert not any(b.startswith("UCAP:") for b in baris)


async def test_jepang_berbaris_banyak_sampai_utuh_ke_speaker():
    """Versi ucapan seluruh jawaban dibacakan apa adanya; layar tetap kalimat
    penutup Indonesia yang pendek."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    utuh = "昔、古い図書館があった。\nそして謎は解けたんだ。"
    otak = OtakPalsu(Hasil(ringkasan="Misterinya kepecahin.", detail="d",
                           ucapan=utuh))

    await satu_putaran(otak, tampilan, KonfigJepang(), ucap, "cerita")

    assert diucapkan == [utuh]
    assert tampilan.jawaban == ["Misterinya kepecahin."]


async def test_ucapan_berbaris_banyak_tercatat_satu_baris(monkeypatch):
    """Log dibaca per baris, dan tiap baris diawali jam. Versi ucapan yang
    berbaris-baris akan memecah satu kejadian jadi beberapa baris tanpa jam —
    dan tes di atas yang mencari awalan UCAP: tidak lagi menemukannya utuh."""
    baris = []
    monkeypatch.setattr(lyra.main, "_catat", baris.append)
    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Misterinya kepecahin.", detail="d",
                           ucapan="昔、古い図書館があった。\nそして謎は解けたんだ。"))

    await satu_putaran(otak, TampilanPalsu(), KonfigJepang(), ucap, "cerita")

    assert "UCAP: 昔、古い図書館があった。 そして謎は解けたんだ。" in baris

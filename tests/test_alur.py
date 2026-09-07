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
    def __init__(self, hasil=None):
        self.diterima = []
        self._hasil = hasil or Hasil(ringkasan="Sudah diperbaiki.",
                                     detail="Detail panjang.")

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
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]
    assert tampilan.tugas == [["palsu"]]


async def test_tugas_disegarkan_setelah_timeout(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])

    class OtakTimeout:
        async def jalankan(self, perintah, saat_tumbuh=None, saat_berpikir=None):
            raise asyncio.TimeoutError()

    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakTimeout(), TampilanPalsu(), konfig, ucap, "halo")
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]


async def test_tugas_disegarkan_setelah_otak_gagal(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakMeledak(), TampilanPalsu(), konfig, ucap, "halo")
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]


async def test_tugas_tidak_disegarkan_kalau_suara_kosong(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), konfig, ucap, "   ")
    assert dipanggil == []

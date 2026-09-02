from pathlib import Path

import pytest

import jarvis.main
from jarvis.agent import Hasil
from jarvis.main import satu_putaran, sesi_kedaluwarsa


@pytest.fixture(autouse=True)
def jangan_tulis_log_asli(monkeypatch):
    """Tes tidak boleh menulis ke logs/ milik JARVIS yang sungguhan.

    Tanpa ini, menjalankan pytest meninggalkan baris palsu di log harian dan
    membuat log tidak bisa dipercaya saat menelusuri masalah nyata.
    """
    monkeypatch.setattr(jarvis.main, "_catat", lambda baris: None)


class TelingaPalsu:
    def __init__(self, teks):
        self.teks, self.terhubung = teks, True

    async def dengar(self, batas_detik=10.0):
        return self.teks


class TelingaPutus:
    terhubung = False
    alamat_halaman = "http://localhost:8766/"

    async def dengar(self, batas_detik=10.0):
        raise ConnectionError("Tab telinga tidak terhubung.")


class TelingaBisu:
    terhubung = True

    async def dengar(self, batas_detik=10.0):
        raise TimeoutError("Tidak ada suara yang tertangkap.")


class OtakPalsu:
    def __init__(self, hasil=None):
        self.diterima = []
        self._hasil = hasil or Hasil(ringkasan="Sudah diperbaiki.",
                                     detail="Detail panjang.")

    async def jalankan(self, perintah):
        self.diterima.append(perintah)
        return self._hasil


class OtakMeledak:
    async def jalankan(self, perintah):
        raise RuntimeError("proses otak mati")


class JendelaPalsu:
    def __init__(self):
        self.status, self.keadaan, self.dengar_teks, self.detail = [], [], [], []

    def set_status(self, t, keadaan="diam"):
        self.status.append(t)
        self.keadaan.append(keadaan)

    def set_dengar(self, t): self.dengar_teks.append(t)
    def set_detail(self, t): self.detail.append(t)
    def set_kaki(self, t): pass


class Konfig:
    suara = "id-ID-ArdiNeural"
    proyek_aktif = Path("C:/Users/ASUS/JARVIS")
    batas_detik = 60
    menit_kedaluwarsa = 15


def perekam():
    diucapkan = []

    async def ucap(teks, suara):
        diucapkan.append(teks)

    return diucapkan, ucap


async def test_alur_penuh_mengucapkan_ringkasan():
    diucapkan, ucap = perekam()
    otak, jendela = OtakPalsu(), JendelaPalsu()
    await satu_putaran(otak, TelingaPalsu("perbaiki error"), jendela, Konfig(), ucap)

    assert otak.diterima == ["perbaiki error"]
    assert diucapkan == ["Sudah diperbaiki."]
    assert "Detail panjang." in jendela.detail


async def test_teks_dengar_ditampilkan_sebelum_dikerjakan():
    _, ucap = perekam()
    jendela = JendelaPalsu()
    await satu_putaran(OtakPalsu(), TelingaPalsu("halo"), jendela, Konfig(), ucap)
    assert "halo" in jendela.dengar_teks


async def test_telinga_putus_diucapkan_dan_otak_tidak_dipanggil():
    diucapkan, ucap = perekam()
    otak = OtakPalsu()
    await satu_putaran(otak, TelingaPutus(), JendelaPalsu(), Konfig(), ucap)

    assert otak.diterima == []
    assert any("telinga" in t.lower() for t in diucapkan)


async def test_tidak_terdengar_diucapkan():
    diucapkan, ucap = perekam()
    otak = OtakPalsu()
    await satu_putaran(otak, TelingaBisu(), JendelaPalsu(), Konfig(), ucap)

    assert otak.diterima == []
    assert any("terdengar" in t.lower() for t in diucapkan)


async def test_suara_kosong_tidak_memanggil_otak():
    _, ucap = perekam()
    otak = OtakPalsu()
    await satu_putaran(otak, TelingaPalsu("   "), JendelaPalsu(), Konfig(), ucap)
    assert otak.diterima == []


async def test_penolakan_diucapkan_bukan_didiamkan():
    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(
        ringkasan="Saya tidak bisa menjalankan perintah lewat suara.",
        detail="", ditolak=["Bash"],
    ))
    await satu_putaran(otak, TelingaPalsu("hapus semua"),
                       JendelaPalsu(), Konfig(), ucap)
    assert diucapkan and "tidak bisa" in diucapkan[0].lower()


async def test_lampu_menyala_mendengar_lalu_kembali_diam():
    _, ucap = perekam()
    jendela = JendelaPalsu()
    await satu_putaran(OtakPalsu(), TelingaPalsu("halo"), jendela, Konfig(), ucap)
    assert jendela.keadaan[0] == "dengar"
    assert "kerja" in jendela.keadaan
    assert jendela.keadaan[-1] == "diam"


async def test_lampu_merah_saat_telinga_putus():
    _, ucap = perekam()
    jendela = JendelaPalsu()
    await satu_putaran(OtakPalsu(), TelingaPutus(), jendela, Konfig(), ucap)
    assert jendela.keadaan[-1] == "gagal"


async def test_otak_gagal_tidak_menjatuhkan_putaran():
    diucapkan, ucap = perekam()
    jendela = JendelaPalsu()
    # Tidak boleh melempar keluar — JARVIS harus kembali menunggu hotkey.
    await satu_putaran(OtakMeledak(), TelingaPalsu("apa saja"),
                       jendela, Konfig(), ucap)
    assert diucapkan, "kegagalan harus terdengar, bukan didiamkan"
    assert jendela.detail, "jejak kegagalan harus muncul di layar"


def test_hotkey_ditulis_agar_bisa_dibaca_orang():
    from jarvis.main import sebut_hotkey
    assert sebut_hotkey("<ctrl>+<alt>+<space>") == "Ctrl+Alt+Spasi"


def test_hotkey_huruf_biasa_jadi_huruf_besar():
    from jarvis.main import sebut_hotkey
    assert sebut_hotkey("<ctrl>+<shift>+j") == "Ctrl+Shift+J"


def test_sesi_pertama_belum_kedaluwarsa():
    assert sesi_kedaluwarsa(None, menit=15, sekarang=1000.0) is False


def test_sesi_masih_segar():
    assert sesi_kedaluwarsa(1000.0, menit=15, sekarang=1000.0 + 14 * 60) is False


def test_sesi_lewat_batas_kedaluwarsa():
    assert sesi_kedaluwarsa(1000.0, menit=15, sekarang=1000.0 + 16 * 60) is True

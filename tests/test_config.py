from pathlib import Path

import pytest

from lyra.config import muat, periksa_api_key

ISI = """
[hotkey]
kombinasi = "<ctrl>+<alt>+<space>"

[otak]
model = "sonnet"
effort = "medium"
batas_detik = 60

[telinga]
port = 8765
bahasa = "id-ID"

[suara]
nama = "id-ID-GadisNeural"
laju = "+15%"
nada = "+55Hz"

[sesi]
menit_kedaluwarsa = 15

[proyek]
aktif = "C:/Users/ASUS/LYRA"
daftar = ["C:/Users/ASUS/LYRA"]
"""


@pytest.fixture
def berkas(tmp_path):
    p = tmp_path / "jarvis.toml"
    p.write_text(ISI, encoding="utf-8")
    return p


def test_membaca_nilai_dasar(berkas):
    k = muat(berkas)
    assert k.model == "sonnet"
    assert k.port == 8765
    assert k.menit_kedaluwarsa == 15
    assert k.proyek_aktif == Path("C:/Users/ASUS/LYRA")
    assert k.laju == "+15%"
    assert k.nada == "+55Hz"


def test_konfigurasi_lama_tanpa_laju_dan_nada_tetap_terbaca(tmp_path):
    """Konfigurasi yang dibuat sebelum setelan suara ada jangan sampai
    membuat LYRA gagal menyala."""
    p = tmp_path / "lama.toml"
    p.write_text(ISI.replace('laju = "+15%"\n', "").replace('nada = "+55Hz"\n', ""),
                 encoding="utf-8")
    k = muat(p)
    assert k.laju == "+0%"
    assert k.nada == "+0Hz"


def test_ganti_proyek_aktif_tersimpan(berkas, tmp_path):
    k = muat(berkas)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)
    assert muat(berkas).proyek_aktif == baru


def test_ganti_ke_folder_tak_ada_ditolak(berkas, tmp_path):
    k = muat(berkas)
    with pytest.raises(ValueError):
        k.set_proyek_aktif(tmp_path / "tidak-ada")


def test_menyimpan_tidak_merusak_nilai_lain(berkas, tmp_path):
    k = muat(berkas)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)
    ulang = muat(berkas)
    assert ulang.kombinasi == "<ctrl>+<alt>+<space>"
    assert ulang.model == "sonnet"
    assert ulang.suara == "id-ID-GadisNeural"
    assert ulang.batas_detik == 60
    assert ulang.laju == "+15%"          # setelan suara tidak boleh hilang
    assert ulang.nada == "+55Hz"


def test_tanpa_lyra_vault_kosong(berkas):
    assert muat(berkas).vault is None


def test_lyra_vault_terbaca(tmp_path):
    p = tmp_path / "dengan-vault.toml"
    p.write_text(ISI + '\n[lyra]\nvault = "C:/Users/ASUS/Documents/LYRA"\n',
                 encoding="utf-8")
    assert muat(p).vault == Path("C:/Users/ASUS/Documents/LYRA")


def test_simpan_mempertahankan_vault(tmp_path):
    """Regresi: _simpan() menulis ulang seluruh berkas dari field dataclass.
    Kalau vault tidak ikut ditulis, ganti project menghapusnya diam-diam."""
    p = tmp_path / "dengan-vault.toml"
    p.write_text(ISI + '\n[lyra]\nvault = "C:/Users/ASUS/Documents/LYRA"\n',
                 encoding="utf-8")
    k = muat(p)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)
    assert muat(p).vault == Path("C:/Users/ASUS/Documents/LYRA")


def test_nama_terbaca_dari_setelan(tmp_path):
    p = tmp_path / "dengan-nama.toml"
    p.write_text(ISI + '\n[lyra]\nnama = "Daiyan"\n', encoding="utf-8")
    assert muat(p).nama == "Daiyan"


def test_nama_kosong_kalau_tidak_diatur(berkas):
    """Tanpa nama, sapaannya tetap utuh — tanpa koma menggantung."""
    assert muat(berkas).nama == ""


def test_simpan_mempertahankan_nama(tmp_path):
    """Sama seperti vault: _simpan() menulis ulang seluruh berkas dari field
    dataclass, jadi setelan yang lupa ditambahkan ke sana lenyap diam-diam
    begitu pengguna mengganti project."""
    p = tmp_path / "dengan-nama.toml"
    p.write_text(ISI + '\n[lyra]\nnama = "Daiyan"\n'
                 'vault = "C:/Users/ASUS/Documents/LYRA"\n', encoding="utf-8")
    k = muat(p)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()

    k.set_proyek_aktif(baru)

    lagi = muat(p)
    assert lagi.nama == "Daiyan"
    assert lagi.vault == Path("C:/Users/ASUS/Documents/LYRA")


def test_api_key_terpasang_memberi_peringatan(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-contoh")
    assert periksa_api_key() is not None


def test_tanpa_api_key_tidak_ada_peringatan(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert periksa_api_key() is None


def test_api_key_kosong_dianggap_tidak_ada(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    assert periksa_api_key() is None


def test_aplikasi_terbaca_dari_setelan(tmp_path):
    p = tmp_path / "dengan-aplikasi.toml"
    p.write_text(ISI + '\n[aplikasi]\nchrome = "chrome.exe"\n', encoding="utf-8")
    assert muat(p).aplikasi == {"chrome": "chrome.exe"}


def test_aplikasi_kosong_kalau_tidak_diatur(berkas):
    assert muat(berkas).aplikasi == {}


def test_simpan_mempertahankan_aplikasi(tmp_path):
    """Regresi: _simpan() menulis ulang seluruh berkas dari field dataclass.

    Kalau [aplikasi] tidak ikut ditulis, seluruh daftar aplikasi pengguna
    lenyap diam-diam begitu ia mengganti project aktif. Jebakan yang sama
    sudah pernah kena untuk vault dan nama.
    """
    p = tmp_path / "dengan-aplikasi.toml"
    p.write_text(ISI + '\n[aplikasi]\nchrome = "chrome.exe"\n', encoding="utf-8")
    konfig = muat(p)
    tujuan = tmp_path / "proyek-lain"
    tujuan.mkdir()
    konfig.set_proyek_aktif(tujuan)
    assert muat(p).aplikasi == {"chrome": "chrome.exe"}


def test_simpan_tidak_merusak_path_windows_berbackslash(tmp_path):
    r"""Regresi: _simpan() menulis nilai sebagai string TOML biasa, dan
    backslash mentah di situ membuat berkasnya TIDAK BISA DIBACA LAGI —
    LYRA gagal menyala sama sekali.

    Path aplikasi Windows hampir selalu berbackslash ("C:\Program Files\..."),
    jadi ini kena pada pengguna pertama yang mendaftarkan Chrome lewat path
    lengkap. Bagian lain berkas ini sudah memakai as_posix() untuk alasan
    yang sama.
    """
    p = tmp_path / "path-windows.toml"
    p.write_text(
        ISI + "\n[aplikasi]\n"
        r"chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'"
        "\n",
        encoding="utf-8",
    )
    konfig = muat(p)
    tujuan = tmp_path / "proyek-lain"
    tujuan.mkdir()
    konfig.set_proyek_aktif(tujuan)

    # Harus tetap terbaca, dan tetap menunjuk berkas yang sama.
    assert muat(p).aplikasi["chrome"].lower().endswith("chrome.exe")


def test_simpan_mengutip_kunci_aplikasi_berspasi(tmp_path):
    """Regresi sisi KUNCI, pasangan dari test di atas.

    config/lyra.toml menyebut kunci sebagai "nama yang Anda ucapkan", dan
    TOML mengizinkan '"google chrome" = "..."'. Menulisnya ulang tanpa kutip
    membuat berkasnya tidak bisa diurai dan LYRA gagal menyala.
    """
    p = tmp_path / "kunci-berspasi.toml"
    p.write_text(ISI + '\n[aplikasi]\n"google chrome" = "chrome.exe"\n',
                 encoding="utf-8")
    konfig = muat(p)
    tujuan = tmp_path / "proyek-lain"
    tujuan.mkdir()
    konfig.set_proyek_aktif(tujuan)
    assert muat(p).aplikasi == {"google chrome": "chrome.exe"}

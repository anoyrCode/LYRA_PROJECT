from pathlib import Path

import pytest

from lyra.config import muat, periksa_api_key, peringatan_suara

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


def test_bahasa_suara_bawaannya_indonesia(berkas):
    """Saklar mati adalah keadaan bawaan: konfigurasi yang dibuat sebelum
    fitur ini ada tidak boleh tiba-tiba berbicara bahasa Jepang."""
    assert muat(berkas).bahasa_suara == "id"


def test_bahasa_suara_terbaca(tmp_path):
    p = tmp_path / "jepang.toml"
    p.write_text(ISI.replace('[suara]\n', '[suara]\nbahasa = "ja"\n'),
                 encoding="utf-8")
    assert muat(p).bahasa_suara == "ja"


@pytest.mark.parametrize("ditulis", ["ja", "JA", " Ja ", "ja-JP", "jp"])
def test_bahasa_suara_dinormalkan(tmp_path, ditulis):
    """Pencocokannya dulu persis `== "ja"`, jadi "JA" atau "ja-JP" — dua-duanya
    wajar ditulis orang — diam-diam berarti "id": kalimat Indonesia dibacakan
    suara Jepang, bunyi rusak yang justru jadi alasan ucapan.py ada."""
    p = tmp_path / "suara.toml"
    p.write_text(ISI.replace('[suara]\n', f'[suara]\nbahasa = "{ditulis}"\n'),
                 encoding="utf-8")
    assert muat(p).bahasa_suara == "ja"


def test_bahasa_suara_asing_tetap_indonesia(tmp_path):
    """Yang tidak dikenali jatuh ke saklar mati, bukan ke tebakan."""
    p = tmp_path / "asing.toml"
    p.write_text(ISI.replace('[suara]\n', '[suara]\nbahasa = "en"\n'),
                 encoding="utf-8")
    assert muat(p).bahasa_suara == "id"


def test_peringatan_saat_suara_jepang_tapi_saklarnya_mati(tmp_path):
    """Pasangan yang tidak cocok tidak menghasilkan galat apa pun — cuma bunyi
    yang tidak bisa dimengerti. Karena itu diperingatkan saat menyala."""
    p = tmp_path / "tak-cocok.toml"
    p.write_text(ISI.replace('nama = "id-ID-GadisNeural"',
                             'nama = "ja-JP-NanamiNeural"'), encoding="utf-8")
    assert "ja-JP-NanamiNeural" in peringatan_suara(muat(p))


def test_peringatan_saat_saklar_jepang_tapi_suaranya_bukan(tmp_path):
    p = tmp_path / "tak-cocok-2.toml"
    p.write_text(ISI.replace('[suara]\n', '[suara]\nbahasa = "ja"\n'),
                 encoding="utf-8")
    assert peringatan_suara(muat(p))


def test_tidak_ada_peringatan_saat_pasangannya_cocok(berkas, tmp_path):
    assert peringatan_suara(muat(berkas)) == ""
    p = tmp_path / "cocok-jepang.toml"
    p.write_text(ISI.replace('[suara]\n', '[suara]\nbahasa = "ja"\n')
                    .replace('nama = "id-ID-GadisNeural"',
                             'nama = "ja-JP-NanamiNeural"'), encoding="utf-8")
    assert peringatan_suara(muat(p)) == ""


def test_simpan_mempertahankan_bahasa_suara(tmp_path):
    """Jebakan yang sudah empat kali kena — vault, nama, [aplikasi], [web]:
    _simpan() menulis ulang SELURUH berkas dari field dataclass, jadi setelan
    yang cuma ditambahkan ke muat() lenyap diam-diam begitu pengguna mengganti
    proyek aktif."""
    p = tmp_path / "jepang-simpan.toml"
    p.write_text(ISI.replace('[suara]\n', '[suara]\nbahasa = "ja"\n'),
                 encoding="utf-8")
    k = muat(p)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)
    assert muat(p).bahasa_suara == "ja"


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


def test_setelan_web_dibaca_dari_toml(tmp_path):
    p = tmp_path / "dengan-web.toml"
    p.write_text(ISI + """
[web]
model = "haiku"
effort = "low"
profil = "C:/Users/ASUS/AppData/Local/LYRA/chrome"
port_debug = 9333
langkah_maks = 8
""", encoding="utf-8")
    k = muat(p)
    assert k.web.model == "haiku"
    assert k.web.effort == "low"
    assert k.web.profil == Path("C:/Users/ASUS/AppData/Local/LYRA/chrome")
    assert k.web.port_debug == 9333
    assert k.web.langkah_maks == 8


def test_setelan_web_punya_nilai_bawaan(berkas):
    """Konfigurasi yang dibuat sebelum otomasi web ada jangan sampai membuat
    LYRA gagal menyala."""
    k = muat(berkas)
    assert k.web.model == "haiku"
    assert k.web.langkah_maks == 8
    assert k.web.port_debug == 9333


def test_setelan_web_sebagian_memakai_bawaan_untuk_sisanya(tmp_path):
    p = tmp_path / "web-sebagian.toml"
    p.write_text(ISI + '\n[web]\nport_debug = 9444\n', encoding="utf-8")
    k = muat(p)
    assert k.web.port_debug == 9444
    assert k.web.model == "haiku"


def test_simpan_mempertahankan_setelan_web(tmp_path):
    """Regresi yang sudah tiga kali kena — vault, nama, lalu [aplikasi]:
    _simpan() menulis ulang SELURUH berkas dari field dataclass, jadi bagian
    yang cuma ditambahkan ke muat() lenyap diam-diam begitu pengguna
    mengganti proyek aktif."""
    p = tmp_path / "web-simpan.toml"
    p.write_text(ISI + '\n[web]\nport_debug = 9444\nlangkah_maks = 5\n',
                 encoding="utf-8")
    k = muat(p)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)

    ulang = muat(p)
    assert ulang.web.port_debug == 9444
    assert ulang.web.langkah_maks == 5

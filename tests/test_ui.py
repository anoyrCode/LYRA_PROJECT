from jarvis.ui import potong


def test_teks_pendek_tidak_dipotong():
    assert potong("halo", 10) == "halo"


def test_teks_pas_batas_tidak_dipotong():
    assert potong("1234567890", 10) == "1234567890"


def test_teks_panjang_dipotong_dengan_penanda():
    hasil = potong("x" * 100, 20)
    assert len(hasil) <= 20
    assert hasil.endswith("…")


def test_teks_kosong_aman():
    assert potong("", 10) == ""

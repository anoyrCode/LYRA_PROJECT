import pytest

from jarvis.hotkey import ubah_kombinasi


def test_kombinasi_valid_diterima():
    assert ubah_kombinasi("<ctrl>+<alt>+<space>") == "<ctrl>+<alt>+<space>"


def test_spasi_di_pinggir_dibuang():
    assert ubah_kombinasi("  <ctrl>+<alt>+j  ") == "<ctrl>+<alt>+j"


def test_kombinasi_kosong_ditolak():
    with pytest.raises(ValueError):
        ubah_kombinasi("")


def test_kombinasi_none_ditolak():
    with pytest.raises(ValueError):
        ubah_kombinasi(None)


def test_kombinasi_tanpa_pengubah_ditolak():
    # Tanpa Ctrl/Alt/Shift, hotkey akan terpicu saat mengetik biasa.
    with pytest.raises(ValueError):
        ubah_kombinasi("a")

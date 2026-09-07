"""Tes pembacaan metrik mesin.

Fungsi pemformatan diuji murni. `baca_metrik()` menyentuh mesin sungguhan,
jadi yang diperiksa cuma bentuk hasilnya — bukan angkanya, yang berubah tiap
detik.
"""
from lyra import sistem


def test_persen_membulatkan_ke_bilangan_bulat():
    assert sistem.persen(32.4) == "32%"
    assert sistem.persen(61.7) == "62%"


def test_persen_menampilkan_garis_saat_tidak_diketahui():
    """Nol adalah angka; garis adalah ketidaktahuan. Membedakannya penting
    karena seluruh dashboard ini tentang tidak menampilkan angka palsu."""
    assert sistem.persen(None) == "—"
    assert sistem.persen(0) == "0%"


def test_giga_satu_angka_di_belakang_koma():
    assert sistem.giga(7.34) == "7.3 GB"
    assert sistem.giga(None) == "—"


def test_baca_metrik_mengisi_semua_baris_panel():
    """Empat baris panel Status Sistem harus punya nilai; baterai boleh None
    kalau mesinnya desktop."""
    m = sistem.baca_metrik()
    assert 0 <= m.cpu <= 100
    assert 0 <= m.ram_persen <= 100
    assert 0 <= m.disk_persen <= 100
    assert m.ram_total_gb > 0
    assert m.disk_total_gb > 0
    assert m.baterai is None or 0 <= m.baterai <= 100


def test_pemakaian_tidak_melebihi_total():
    m = sistem.baca_metrik()
    assert m.ram_pakai_gb <= m.ram_total_gb
    assert m.disk_pakai_gb <= m.disk_total_gb

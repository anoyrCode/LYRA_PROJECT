from datetime import date
from pathlib import Path

from lyra.tugas import Tugas, baca_tugas, path_berkas_tugas, urai

PROYEK = Path("C:/Users/ASUS/LYRA")
VAULT = Path("C:/Users/ASUS/Documents/LYRA")


def test_path_berkas_tugas_dari_nama_project():
    assert path_berkas_tugas(PROYEK, VAULT) == VAULT / "Tugas" / "LYRA.md"


def test_baris_lengkap_prioritas_dan_tenggat():
    hasil = urai("- [ ] (tinggi, 2026-09-04) fix bug login", date(2026, 9, 1))
    assert hasil == [Tugas(teks="fix bug login", selesai=False,
                           prioritas="tinggi", tenggat=date(2026, 9, 4),
                           terlambat=False)]


def test_baris_tanpa_prioritas_dan_tenggat():
    hasil = urai("- [ ] tugas tanpa prioritas atau tenggat pun boleh",
                 date(2026, 9, 1))
    assert hasil == [Tugas(teks="tugas tanpa prioritas atau tenggat pun boleh",
                           selesai=False, prioritas=None, tenggat=None,
                           terlambat=False)]


def test_baris_prioritas_saja_tanpa_tenggat():
    hasil = urai("- [x] (sedang) desain halaman dashboard", date(2026, 9, 1))
    assert hasil == [Tugas(teks="desain halaman dashboard", selesai=True,
                           prioritas="sedang", tenggat=None, terlambat=False)]


def test_tenggat_tanpa_prioritas_jatuh_ke_fallback():
    """(tenggat) sendirian tidak dikenali — seluruh kurung ikut jadi teks."""
    hasil = urai("- [ ] (2026-09-04) fix bug", date(2026, 9, 1))
    assert hasil == [Tugas(teks="(2026-09-04) fix bug", selesai=False,
                           prioritas=None, tenggat=None, terlambat=False)]


def test_prioritas_tidak_dikenal_jatuh_ke_fallback():
    hasil = urai("- [ ] (urgent) tugas dengan kata asing", date(2026, 9, 1))
    assert hasil == [Tugas(teks="(urgent) tugas dengan kata asing",
                           selesai=False, prioritas=None, tenggat=None,
                           terlambat=False)]


def test_baris_bukan_checklist_diabaikan():
    hasil = urai("# Judul\nBukan checklist\n\n- [ ] tugas sungguhan",
                 date(2026, 9, 1))
    assert len(hasil) == 1
    assert hasil[0].teks == "tugas sungguhan"


def test_tenggat_bukan_tanggal_valid_dianggap_tidak_ada():
    """2026-13-99 cocok bentuknya (4-2-2 digit) tapi bukan tanggal asli."""
    hasil = urai("- [ ] (tinggi, 2026-13-99) tanggal rusak", date(2026, 9, 1))
    assert hasil[0].prioritas == "tinggi"
    assert hasil[0].tenggat is None
    assert hasil[0].teks == "tanggal rusak"


def test_prioritas_huruf_besar_dinormalkan():
    hasil = urai("- [ ] (TINGGI) huruf besar", date(2026, 9, 1))
    assert hasil[0].prioritas == "tinggi"


def test_marker_x_huruf_besar_dianggap_selesai():
    hasil = urai("- [X] sudah selesai", date(2026, 9, 1))
    assert hasil[0].selesai is True


def test_tugas_terlambat_terdeteksi():
    hasil = urai("- [ ] (tinggi, 2026-08-01) sudah lewat", date(2026, 9, 1))
    assert hasil[0].terlambat is True


def test_tugas_selesai_tidak_pernah_terlambat():
    """Tenggat lewat tapi sudah dicentang — bukan terlambat, sudah beres."""
    hasil = urai("- [x] (tinggi, 2026-08-01) sudah lewat tapi beres",
                 date(2026, 9, 1))
    assert hasil[0].terlambat is False


def test_tugas_belum_lewat_tenggat_tidak_terlambat():
    hasil = urai("- [ ] (tinggi, 2026-09-10) masih ada waktu", date(2026, 9, 1))
    assert hasil[0].terlambat is False


def test_baca_tugas_vault_none_kembalikan_kosong():
    assert baca_tugas(PROYEK, None) == []


def test_baca_tugas_berkas_tidak_ada_kembalikan_kosong(tmp_path):
    assert baca_tugas(PROYEK, tmp_path) == []


def test_baca_tugas_membaca_berkas_sungguhan(tmp_path):
    berkas = path_berkas_tugas(PROYEK, tmp_path)
    berkas.parent.mkdir(parents=True)
    berkas.write_text("- [ ] (tinggi) dari berkas\n", encoding="utf-8")
    hasil = baca_tugas(PROYEK, tmp_path, hari_ini=date(2026, 9, 1))
    assert hasil == [Tugas(teks="dari berkas", selesai=False,
                           prioritas="tinggi", tenggat=None, terlambat=False)]

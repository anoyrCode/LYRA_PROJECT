"""Tes pembacaan agenda dari vault Obsidian.

Kembaran test_tugas.py — `sekarang` selalu parameter, tidak pernah
datetime.now() di dalam modul, supaya hasilnya tidak berubah dari hari ke
hari.
"""
from datetime import datetime
from pathlib import Path

from lyra import agenda


def test_path_agenda_satu_berkas_di_akar_vault():
    """Satu sumber kebenaran untuk lokasi berkas agenda — jangan menyusun
    path ini di tempat lain."""
    assert agenda.path_berkas_agenda(Path("C:/vault")) == \
        Path("C:/vault/Agenda.md")


def test_urai_baris_lengkap():
    baris = "- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet"
    (a,) = agenda.urai(baris)
    assert a.mulai == datetime(2026, 9, 8, 14, 30)
    assert a.kategori == "meeting"
    assert a.durasi_menit == 35
    assert a.judul == "Meeting dengan Client"
    assert a.tempat == "Google Meet"


def test_urai_tanpa_kurung_dan_tanpa_tempat():
    (a,) = agenda.urai("- 2026-09-08 09:00 Standup harian")
    assert a.judul == "Standup harian"
    assert a.kategori is None
    assert a.durasi_menit is None
    assert a.tempat is None


def test_urai_kategori_saja_atau_durasi_saja():
    (a,) = agenda.urai("- 2026-09-08 09:00 (work) Fokus")
    assert (a.kategori, a.durasi_menit) == ("work", None)
    (b,) = agenda.urai("- 2026-09-08 09:00 (45m) Fokus")
    assert (b.kategori, b.durasi_menit) == (None, 45)


def test_urai_mengabaikan_baris_bukan_agenda():
    """Berkas vault boleh berisi judul dan catatan; hanya baris yang cocok
    pola yang diambil."""
    isi = "# Agenda\n\nCatatan bebas\n- 2026-09-08 09:00 Standup\n"
    assert len(agenda.urai(isi)) == 1


def test_urai_melewati_tanggal_tak_masuk_akal():
    """Baris rusak dilewati diam-diam, bukan meledakkan pembacaan seluruh
    berkas — vault ini milik pengguna, bukan berkas data LYRA."""
    assert agenda.urai("- 2026-13-45 99:99 Rusak") == []


def test_hasil_terurut_menurut_waktu():
    isi = ("- 2026-09-09 08:00 Nanti\n"
           "- 2026-09-08 09:00 Duluan\n")
    assert [a.judul for a in agenda.urai(isi)] == ["Duluan", "Nanti"]


def test_berikutnya_melewati_yang_sudah_lewat():
    isi = ("- 2026-09-08 09:00 Sudah lewat\n"
           "- 2026-09-08 14:30 Yang berikutnya\n")
    daftar = agenda.urai(isi)
    a = agenda.berikutnya(daftar, datetime(2026, 9, 8, 13, 55))
    assert a.judul == "Yang berikutnya"


def test_berikutnya_kosong_kalau_semua_sudah_lewat():
    daftar = agenda.urai("- 2026-09-08 09:00 Sudah lewat")
    assert agenda.berikutnya(daftar, datetime(2026, 9, 8, 13, 0)) is None


def test_baca_agenda_tanpa_vault_bukan_error(tmp_path):
    """Fitur mati dan berkas belum ada dua-duanya bukan error — sama seperti
    tugas.baca_tugas."""
    assert agenda.baca_agenda(None) == []
    assert agenda.baca_agenda(tmp_path / "vault-yang-tidak-ada") == []


def test_baca_agenda_membaca_berkas_sungguhan(tmp_path):
    (tmp_path / "Agenda.md").write_text(
        "# Agenda\n- 2026-09-08 14:30 (meeting) Rapat\n", encoding="utf-8")
    (a,) = agenda.baca_agenda(tmp_path)
    assert a.judul == "Rapat"

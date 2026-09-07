"""Tes catatan kejadian sesi.

Waktu selalu disuntikkan, tidak pernah datetime.now() di dalam modul —
supaya urutan dan tampilannya bisa diuji tanpa hasilnya berubah dari detik
ke detik.
"""
from datetime import datetime

import pytest

from lyra.kejadian import Catatan


def w(menit):
    return datetime(2026, 9, 7, 13, menit)


def test_terbaru_di_atas():
    c = Catatan()
    c.tambah("info", "pertama", w(10))
    c.tambah("info", "kedua", w(20))
    assert [k.teks for k in c.semua()] == ["kedua", "pertama"]


def test_batas_jumlah_membuang_yang_terlama():
    """Ini catatan sesi, bukan arsip — daftarnya tidak boleh tumbuh tanpa
    batas selama LYRA menyala berjam-jam."""
    c = Catatan(batas=3)
    for i in range(5):
        c.tambah("info", f"ke-{i}", w(i))
    assert [k.teks for k in c.semua()] == ["ke-4", "ke-3", "ke-2"]


def test_notifikasi_hanya_yang_layak_diperhatikan():
    """Aktivitas Terakhir menampilkan semuanya; Notifikasi hanya yang butuh
    perhatian. Dua tapisan dari daftar yang sama."""
    c = Catatan()
    c.tambah("info", "perintah didengar", w(1))
    c.tambah("sukses", "tugas selesai", w(2))
    c.tambah("peringatan", "izin ditolak", w(3))
    assert [k.teks for k in c.notifikasi()] == ["izin ditolak", "tugas selesai"]


def test_belum_dibaca_bertambah_hanya_untuk_notifikasi():
    c = Catatan()
    c.tambah("info", "perintah didengar", w(1))
    assert c.belum_dibaca == 0
    c.tambah("peringatan", "izin ditolak", w(2))
    assert c.belum_dibaca == 1


def test_tandai_dibaca_mengosongkan_hitungan():
    c = Catatan()
    c.tambah("peringatan", "izin ditolak", w(1))
    c.tandai_dibaca()
    assert c.belum_dibaca == 0


def test_belum_dibaca_tidak_ikut_terbuang_saat_daftar_penuh():
    """Hitungan belum-dibaca soal apa yang belum dilihat pengguna, bukan soal
    apa yang masih muat di daftar. Kalau ikut dikurangi saat baris terlama
    dibuang, notifikasi bisa hilang tanpa pernah terlihat."""
    c = Catatan(batas=2)
    for i in range(4):
        c.tambah("peringatan", f"ke-{i}", w(i))
    assert len(c.semua()) == 2
    assert c.belum_dibaca == 4


def test_tingkat_tak_dikenal_ditolak():
    """Salah ketik tingkat harus berisik, bukan diam-diam jadi kejadian yang
    tidak pernah muncul di panel mana pun."""
    c = Catatan()
    with pytest.raises(ValueError):
        c.tambah("gawat", "sesuatu", w(1))

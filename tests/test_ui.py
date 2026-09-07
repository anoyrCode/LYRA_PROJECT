from datetime import date, datetime

from lyra.agenda import Agenda
from lyra.kejadian import Catatan
from lyra.sistem import Metrik
from lyra.tugas import Tugas
from lyra.ui import Tampilan, potong


class TelingaPalsu:
    def __init__(self):
        self.terkirim = []

    async def kirim(self, data):
        self.terkirim.append(data)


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


async def test_status_dikirim_dengan_keadaannya():
    t = TelingaPalsu()
    await Tampilan(t).set_status("mengerjakan", "kerja")
    assert t.terkirim == [{"keadaan": "kerja", "status": "mengerjakan"}]


async def test_ucapan_panjang_dipotong_sebelum_dikirim():
    t = TelingaPalsu()
    await Tampilan(t).set_dengar("x" * 500)
    assert len(t.terkirim[0]["ucapan"]) <= 200


async def test_jawaban_dan_detail_terpisah():
    t = TelingaPalsu()
    tampilan = Tampilan(t)
    await tampilan.set_jawaban("Sudah.")
    await tampilan.set_detail("baris demi baris")
    assert t.terkirim[0] == {"jawaban": "Sudah."}
    assert t.terkirim[1] == {"detail": "baris demi baris"}


async def test_tugas_dikirim_sebagai_dict_polos():
    t = TelingaPalsu()
    daftar = [
        Tugas(teks="fix bug", selesai=False, prioritas="tinggi",
              tenggat=date(2026, 9, 4), terlambat=False),
        Tugas(teks="selesai", selesai=True, prioritas=None,
              tenggat=None, terlambat=False),
    ]
    await Tampilan(t).set_tugas(daftar)
    assert t.terkirim == [{"tugas": [
        {"teks": "fix bug", "selesai": False, "prioritas": "tinggi",
         "tenggat": "2026-09-04", "terlambat": False},
        {"teks": "selesai", "selesai": True, "prioritas": None,
         "tenggat": None, "terlambat": False},
    ]}]


async def test_tugas_kosong_kirim_array_kosong():
    t = TelingaPalsu()
    await Tampilan(t).set_tugas([])
    assert t.terkirim == [{"tugas": []}]


def _metrik(**ganti):
    # Angka sengaja dijauhkan dari titik tepat ,5: round() Python membulatkan
    # ke genap di sana, jadi 60,5 jadi "60%" — benar, tapi bikin tesnya
    # terbaca seperti ada yang salah.
    nilai = dict(cpu=32.4, ram_persen=61.0, ram_pakai_gb=7.5,
                 ram_total_gb=12.0, disk_persen=60.4, disk_pakai_gb=287.7,
                 disk_total_gb=475.4, baterai=98)
    nilai.update(ganti)
    return Metrik(**nilai)


async def test_sistem_mengirim_teks_dan_nilai():
    """Halaman butuh dua-duanya: teks untuk dibaca, angka untuk panjang bar."""
    t = TelingaPalsu()
    await Tampilan(t).set_sistem(_metrik())

    kirim = t.terkirim[-1]["sistem"]
    assert kirim["cpu"] == "32%"
    assert kirim["cpu_nilai"] == 32.4
    assert kirim["ram_teks"] == "7.5 GB / 12.0 GB"
    assert kirim["disk"] == "60%"
    assert kirim["disk_teks"] == "287.7 GB / 475.4 GB"


async def test_kejadian_mengirim_dua_tapisan_dan_hitungan():
    """Dikirim bersama, bukan dua pesan terpisah, supaya kedua panel tidak
    pernah menampilkan keadaan yang berbeda satu sama lain."""
    c = Catatan()
    c.tambah("info", "perintah didengar", datetime(2026, 9, 7, 13, 42))
    c.tambah("peringatan", "izin ditolak", datetime(2026, 9, 7, 13, 49))

    t = TelingaPalsu()
    await Tampilan(t).set_kejadian(c)

    kirim = t.terkirim[-1]
    assert kirim["belum_dibaca"] == 1
    assert kirim["kejadian"][0] == {
        "jam": "13:49", "tingkat": "peringatan", "teks": "izin ditolak"}
    assert len(kirim["kejadian"]) == 2
    assert len(kirim["notifikasi"]) == 1


async def test_agenda_mengirim_iso_untuk_hitung_mundur():
    """Waktu mulai dikirim sebagai ISO, bukan sisa detik: hitung mundurnya
    berjalan di halaman. Mengirim sisa detik dari Python berarti satu pesan
    WebSocket tiap detik hanya untuk mengubah tiga angka."""
    t = TelingaPalsu()
    await Tampilan(t).set_agenda(Agenda(
        mulai=datetime(2026, 9, 8, 14, 30), kategori="meeting",
        durasi_menit=35, judul="Meeting dengan Client", tempat="Google Meet"))

    a = t.terkirim[-1]["agenda"]
    assert a["jam"] == "14:30"
    assert a["mulai_iso"] == "2026-09-08T14:30:00"
    assert a["kategori"] == "meeting"
    assert a["judul"] == "Meeting dengan Client"


async def test_agenda_kosong_mengirim_none():
    """None dan daftar kosong dua hal berbeda di halaman: None
    menyembunyikan panelnya, bukan menampilkannya dengan angka nol."""
    t = TelingaPalsu()
    await Tampilan(t).set_agenda(None)
    assert t.terkirim[-1] == {"agenda": None}


async def test_sistem_tanpa_baterai_bergaris_bukan_nol():
    """Mesin desktop tidak punya baterai. Itu bukan kegagalan, tapi juga
    bukan nol persen — bar-nya harus kosong, bukan digambar penuh nol."""
    t = TelingaPalsu()
    await Tampilan(t).set_sistem(_metrik(baterai=None))

    kirim = t.terkirim[-1]["sistem"]
    assert kirim["baterai"] == "—"
    assert kirim["baterai_nilai"] is None

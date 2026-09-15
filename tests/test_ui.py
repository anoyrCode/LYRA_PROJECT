import asyncio
from datetime import date, datetime

from lyra import ui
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


async def test_ai_menyebut_langganan_bukan_cloud():
    """Mockup menulis "Mode: Cloud" dan "Claude 3.5 Sonnet" — dua-duanya
    keliru untuk proyek ini. LYRA jalan lewat langganan Claude Code, dan
    modelnya datang dari konfigurasi."""
    t = TelingaPalsu()
    await Tampilan(t).set_ai(model="sonnet", hidup=True, umur_menit=3,
                             latensi_ms=182)
    a = t.terkirim[-1]["ai"]
    assert a["mode"] == "Langganan"
    assert a["model"] == "sonnet"
    assert a["memori"] == "Aktif · 3 menit"
    assert a["latensi"] == "182 ms"


async def test_ai_saat_proses_otak_mati():
    """Belum pernah ada perintah berarti latensinya belum diketahui — garis,
    bukan nol milidetik."""
    t = TelingaPalsu()
    await Tampilan(t).set_ai(model="sonnet", hidup=False, umur_menit=0,
                             latensi_ms=None)
    a = t.terkirim[-1]["ai"]
    assert a["memori"] == "Tidak aktif"
    assert a["latensi"] == "—"


async def test_brief_sapaan_tanpa_nama_tetap_utuh():
    """Tanpa nama, sapaannya berhenti rapi — bukan koma menggantung."""
    t = TelingaPalsu()
    await Tampilan(t).set_brief(nama="", jam=14, tugas_aktif=3, agenda=1)
    b = t.terkirim[-1]["brief"]
    assert b["sapaan"] == "Selamat siang."
    assert b["tugas_aktif"] == 3


async def test_brief_sapaan_dengan_nama():
    t = TelingaPalsu()
    await Tampilan(t).set_brief(nama="Daiyan", jam=9, tugas_aktif=0, agenda=0)
    assert t.terkirim[-1]["brief"]["sapaan"] == "Selamat pagi, Daiyan."


async def test_brief_sapaan_mengikuti_jam():
    t = TelingaPalsu()
    tampilan = Tampilan(t)
    for jam, awal in ((5, "Selamat pagi"), (11, "Selamat siang"),
                      (15, "Selamat sore"), (19, "Selamat malam")):
        await tampilan.set_brief(nama="", jam=jam, tugas_aktif=0, agenda=0)
        assert t.terkirim[-1]["brief"]["sapaan"] == awal + "."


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


class TelingaTanya:
    """Telinga yang mencatat pertanyaan izin dan menjawab sesuai pesanan."""

    def __init__(self, jawaban=(True, "Diizinkan pengguna.")):
        self.ditanya = []
        self._jawaban = jawaban

    async def kirim(self, data):
        pass

    async def tanya_izin(self, aksi, data):
        self.ditanya.append((aksi, data))
        return self._jawaban


async def test_tanya_klik_menyertakan_tombol_dan_alamat():
    """Tombol "Bayar" di situs yang benar dan di situs tiruan terlihat sama
    persis kalau alamatnya disembunyikan."""
    telinga = TelingaTanya()
    boleh, _ = await Tampilan(telinga).tanya_klik("Bayar sekarang",
                                                  "https://toko.test/x")
    assert boleh
    aksi, data = telinga.ditanya[-1]
    assert aksi == "KlikTombol"
    assert data["tombol"] == "Bayar sekarang"
    assert data["url"] == "https://toko.test/x"


async def test_tanya_klik_meneruskan_penolakan():
    telinga = TelingaTanya(jawaban=(False, "Ditolak pengguna."))
    boleh, alasan = await Tampilan(telinga).tanya_klik("Hapus", "https://a.test")
    assert not boleh
    assert "olak" in alasan


# ---------- bacaan suara di latar ----------

class TtsPalsu:
    """Pengganti edge-tts: tanpa jaringan, dan bisa ditahan di tengah jalan."""

    def __init__(self, gagal_pada: str | None = None):
        self.dibuat: list[str] = []
        self.lepas = asyncio.Event()
        self.lepas.set()
        self._gagal_pada = gagal_pada

    async def jadikan_data_uri(self, teks, suara, laju="+0%", nada="+0Hz"):
        await self.lepas.wait()
        if teks == self._gagal_pada:
            raise ConnectionError("jaringan putus")
        self.dibuat.append(teks)
        return f"data:{teks}"


def _pakai_tts(monkeypatch, palsu: TtsPalsu) -> None:
    monkeypatch.setattr(ui.tts, "jadikan_data_uri", palsu.jadikan_data_uri)


async def _sampai(syarat, batas_detik: float = 2.0) -> None:
    """Tunggu tugas latar sampai syarat terpenuhi, tanpa mengintip atribut
    privat Tampilan."""
    for _ in range(int(batas_detik / 0.01)):
        if syarat():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("syarat tidak pernah terpenuhi")


def _teks_panjang() -> str:
    """Kalimat berbeda-beda, supaya tiap potongan bisa dikenali."""
    return "".join(f"これは{i}番目の文で、ちゃんと最後まで読むよ。"
                   for i in range(40))


def _suara(telinga) -> list[dict]:
    return [d for d in telinga.terkirim if "suara" in d]


async def test_ucapkan_kembali_sebelum_audio_jadi(monkeypatch):
    """Loop utama menunggu satu_putaran(), dan satu_putaran() menunggu ini.
    Kalau ucapkan() menunggu audio, perintah berikutnya tertahan belasan detik
    untuk jawaban panjang."""
    palsu = TtsPalsu()
    palsu.lepas.clear()                    # audionya tidak pernah jadi
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    await asyncio.wait_for(tampilan.ucapkan("直したよ。", "suara"), 1)

    assert _suara(t) == []
    tampilan.hentikan_suara()


async def test_nomor_bacaan_dikirim_sebelum_potongan_pertama(monkeypatch):
    """Potongan pertama baru tiba satu-dua detik kemudian. Kalau hotkey ditekan
    di jendela itu dan halaman belum tahu nomornya, potongan yang datang
    belakangan berbunyi selagi mikrofon mendengarkan."""
    palsu = TtsPalsu()
    palsu.lepas.clear()
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()

    await asyncio.wait_for(Tampilan(t).ucapkan("直したよ。", "suara"), 1)
    assert t.terkirim == [{"bacaan": 1}]

    palsu.lepas.set()
    await _sampai(lambda: len(t.terkirim) == 2)
    assert t.terkirim[1] == {"suara": "data:直したよ。", "bacaan": 1}


async def test_potongan_terkirim_berurutan_dengan_nomor_yang_sama(monkeypatch):
    _pakai_tts(monkeypatch, TtsPalsu())
    t = TelingaPalsu()
    teks = _teks_panjang()
    harapan = ui.tts.pecah_ucapan(teks)
    assert len(harapan) > 1

    await Tampilan(t).ucapkan(teks, "suara")
    await _sampai(lambda: len(_suara(t)) == len(harapan))

    assert [d["suara"] for d in _suara(t)] == [f"data:{p}" for p in harapan]
    assert all(d["bacaan"] == 1 for d in t.terkirim)


async def test_bacaan_baru_membatalkan_bacaan_lama(monkeypatch):
    """Sama seperti halaman memotong suara lama begitu suara baru datang — dan
    sisa bacaan lama tidak boleh ikut terkirim sesudahnya."""
    palsu = TtsPalsu()
    palsu.lepas.clear()                    # bacaan pertama tertahan
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    # Dibatasi waktu: ucapkan() yang menunggu audio harus GAGAL di sini,
    # bukan menggantungkan seluruh suite selamanya.
    await asyncio.wait_for(tampilan.ucapkan(_teks_panjang(), "suara"), 1)
    await asyncio.wait_for(tampilan.ucapkan("聞こえなかったよ。", "suara"), 1)
    palsu.lepas.set()
    await _sampai(lambda: len(_suara(t)) == 1)
    await asyncio.sleep(0.05)              # beri kesempatan bacaan lama bocor

    assert [d["bacaan"] for d in _suara(t)] == [2]
    assert _suara(t)[0]["suara"] == "data:聞こえなかったよ。"


async def test_hentikan_suara_membatalkan_bacaan(monkeypatch):
    palsu = TtsPalsu()
    palsu.lepas.clear()
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    await asyncio.wait_for(tampilan.ucapkan(_teks_panjang(), "suara"), 1)
    tampilan.hentikan_suara()
    palsu.lepas.set()
    await asyncio.sleep(0.05)

    assert _suara(t) == []


def test_hentikan_suara_tanpa_bacaan_aman():
    Tampilan(TelingaPalsu()).hentikan_suara()


async def test_potongan_gagal_menghentikan_sisanya_tanpa_melempar(monkeypatch):
    """Cerita yang meloncat di tengah lebih membingungkan daripada suara yang
    berhenti. Dan kegagalan suara tidak boleh menjatuhkan LYRA."""
    teks = _teks_panjang()
    potongan = ui.tts.pecah_ucapan(teks)
    palsu = TtsPalsu(gagal_pada=potongan[1])
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()

    await Tampilan(t).ucapkan(teks, "suara")
    await _sampai(lambda: len(_suara(t)) == 1)
    await asyncio.sleep(0.05)

    assert [d["suara"] for d in _suara(t)] == [f"data:{potongan[0]}"]
    assert palsu.dibuat == [potongan[0]]


async def test_teks_kosong_tidak_mengirim_apa_pun(monkeypatch):
    _pakai_tts(monkeypatch, TtsPalsu())
    t = TelingaPalsu()
    await Tampilan(t).ucapkan("   ", "suara")
    assert t.terkirim == []

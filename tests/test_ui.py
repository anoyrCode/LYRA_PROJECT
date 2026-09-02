from jarvis.ui import Tampilan, potong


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

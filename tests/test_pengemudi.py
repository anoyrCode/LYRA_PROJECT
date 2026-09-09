from types import SimpleNamespace

import pytest

from lyra import halaman, pengemudi
from lyra.config import SetelanWeb
from lyra.kejadian import Catatan


def test_pisahkan_mengambil_tujuan():
    bersih, tugas = pengemudi.pisahkan(
        "Bentar ya.\n[WEB cari lagu anjing di youtube]\nAku cariin dulu."
    )
    assert tugas == [(None, "cari lagu anjing di youtube")]
    assert "[WEB" not in bersih
    assert bersih.splitlines()[-1] == "Aku cariin dulu."


def test_pisahkan_mengambil_url_awal():
    """URL awal memotong 2-4 langkah dari perintah tersering."""
    _, tugas = pengemudi.pisahkan(
        "[WEB https://youtube.com/results?search_query=anjing | putar pertama]")
    assert tugas == [("https://youtube.com/results?search_query=anjing",
                      "putar pertama")]


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    teks = "Cuma jawaban biasa.\nTanpa penanda apa pun."
    bersih, tugas = pengemudi.pisahkan(teks)
    assert bersih == teks
    assert tugas == []


def test_pisahkan_tidak_peka_huruf_besar_kecil():
    """Model tidak selalu menyalin penanda persis seperti yang diajarkan."""
    _, tugas = pengemudi.pisahkan("[web buka gmail]\nSiap.")
    assert tugas == [(None, "buka gmail")]


def test_pisahkan_penanda_kosong_diabaikan():
    bersih, tugas = pengemudi.pisahkan("[WEB]\nSelesai.")
    assert tugas == []
    assert "[WEB" not in bersih


def test_pisahkan_penanda_di_tengah_kalimat_tetap_dibuang():
    """Regresi yang sudah pernah kena buka.py: penanda yang tidak dikenali
    DAN tidak dibuang akan dibacakan keras-keras oleh TTS."""
    bersih, tugas = pengemudi.pisahkan("Oke, [WEB cek harga] bentar.")
    assert tugas == [(None, "cek harga")]
    assert "[WEB" not in bersih


def test_pisahkan_pipa_tanpa_url_tetap_jadi_tujuan_utuh():
    """Model bisa memakai "|" sebagai tanda baca biasa. Memperlakukannya
    sebagai pemisah URL akan memotong tujuannya jadi separuh."""
    _, tugas = pengemudi.pisahkan("[WEB cari resep | yang pedas]")
    assert tugas == [(None, "cari resep | yang pedas")]


def test_pisahkan_menerima_dua_penanda():
    """Yang membatasi jadi satu tugas adalah main.py, bukan pengurai ini —
    di sini keduanya harus tetap terlihat supaya bisa dilaporkan."""
    _, tugas = pengemudi.pisahkan("[WEB satu]\n[WEB dua]\nOke.")
    assert tugas == [(None, "satu"), (None, "dua")]


# ---------- rem keamanan ----------


@pytest.mark.parametrize("label", [
    "Bayar sekarang", "Beli", "Checkout", "Hapus akun", "Kirim pesan",
    "Transfer", "Konfirmasi pesanan", "Submit", "Delete", "Place order",
])
def test_tombol_berbahaya_dikenali(label):
    assert pengemudi.tombol_berbahaya(label)


@pytest.mark.parametrize("label", [
    "Berikutnya", "Telusuri", "Tutup", "Selengkapnya", "Masuk", "Kembali",
])
def test_tombol_biasa_tidak_memicu_dialog(label):
    assert not pengemudi.tombol_berbahaya(label)


def test_tombol_berbahaya_tidak_peka_huruf_besar_kecil():
    assert pengemudi.tombol_berbahaya("BAYAR SEKARANG")


def test_tombol_tanpa_label_tidak_dianggap_berbahaya():
    assert not pengemudi.tombol_berbahaya("")


def test_lintas_domain_terdeteksi():
    """Tanpa daftar putih domain, ini SATU-SATUNYA yang menahan data keluar:
    alamat bisa membawa muatan, misalnya ?data=<isi halaman Gmail>."""
    assert pengemudi.lintas_domain("https://mail.google.test/x",
                                   "https://penyerang.test/?data=rahasia")


def test_domain_sama_tidak_bertanya():
    assert not pengemudi.lintas_domain("https://youtube.test/a",
                                       "https://youtube.test/b")


def test_www_dianggap_domain_yang_sama():
    assert not pengemudi.lintas_domain("https://youtube.test/a",
                                       "https://www.youtube.test/b")


def test_subdomain_berbeda_tetap_ditanyakan():
    """Bertanya lebih sering daripada perlu adalah arah salah yang benar
    untuk sebuah rem."""
    assert pengemudi.lintas_domain("https://mail.google.test",
                                   "https://drive.google.test")


def test_halaman_kosong_dianggap_lintas_domain():
    """Navigasi pertama dari about:blank tetap harus lewat dialog."""
    assert pengemudi.lintas_domain("about:blank", "https://youtube.test")


def test_skema_bukan_http_selalu_ditanyakan():
    """javascript: dan file: tidak punya host, dan justru itu yang paling
    perlu dilihat pengguna."""
    assert pengemudi.lintas_domain("https://a.test", "javascript:alert(1)")
    assert pengemudi.lintas_domain("https://a.test", "file:///C:/rahasia.txt")


# ---------- penguraian aksi ----------

def test_urai_klik():
    a = pengemudi.urai_aksi("[KLIK 3]")
    assert (a.jenis, a.nomor) == ("klik", 3)


def test_urai_ketik_dengan_enter():
    a = pengemudi.urai_aksi("[KETIK 2 lagu anjing | ENTER]")
    assert (a.jenis, a.nomor, a.teks, a.enter) == ("ketik", 2, "lagu anjing",
                                                   True)


def test_urai_ketik_tanpa_enter():
    a = pengemudi.urai_aksi("[KETIK 2 lagu anjing]")
    assert (a.teks, a.enter) == ("lagu anjing", False)


def test_urai_pergi():
    a = pengemudi.urai_aksi("[PERGI https://a.test/x]")
    assert (a.jenis, a.teks) == ("pergi", "https://a.test/x")


def test_urai_gulir_tanpa_arah_dianggap_bawah():
    assert pengemudi.urai_aksi("[GULIR]").teks == "bawah"


def test_urai_selesai_membawa_kalimat():
    a = pengemudi.urai_aksi("[SELESAI videonya udah diputar]")
    assert (a.jenis, a.teks) == ("selesai", "videonya udah diputar")


def test_urai_mengambil_penanda_pertama_saja():
    """Satu giliran satu langkah. Setelah aksi pertama penomorannya sudah
    basi, jadi penanda kedua pasti menunjuk elemen yang salah."""
    assert pengemudi.urai_aksi("[KLIK 1]\n[KLIK 2]").nomor == 1


def test_urai_tahan_sampah_di_sekitar_penanda():
    """Diverifikasi 2026-09-09: sesi tanpa tool MENGARANG teks menyerupai
    pemanggilan tool sebelum menyerah. Pengurai yang menuntut jawaban bersih
    akan gagal di halaman sungguhan."""
    kotor = ('<function_calls><invoke name="read">x</invoke></function_calls>\n'
             "Baik, aku klik yang pertama.\n[KLIK 1]\nSemoga benar.")
    assert pengemudi.urai_aksi(kotor).nomor == 1


def test_urai_jawaban_tanpa_penanda():
    assert pengemudi.urai_aksi("Aku bingung nih") is None


def test_urai_nomor_bukan_angka_ditolak():
    assert pengemudi.urai_aksi("[KLIK tombol cari]") is None


def test_urai_tidak_peka_huruf_besar_kecil():
    assert pengemudi.urai_aksi("[klik 5]").nomor == 5


# ---------- loop ----------

class ChromePalsu:
    def __init__(self, urutan):
        """Daftar (elemen, url) per langkah; yang terakhir dipakai berulang."""
        self._urutan = list(urutan)
        self.aksi = []
        self.dinyalakan = 0

    async def nyalakan(self):
        self.dinyalakan += 1

    async def snapshot(self):
        elemen, url = self._urutan[0]
        if len(self._urutan) > 1:
            self._urutan.pop(0)
        blok, dipakai = halaman.susun(url, "Judul", elemen, "")
        return blok, dipakai, url

    async def klik(self, el):
        self.aksi.append(("klik", el.get("label")))

    async def ketik(self, el, teks, enter=False):
        self.aksi.append(("ketik", teks, enter))

    async def pergi(self, url):
        self.aksi.append(("pergi", url))

    async def gulir(self, arah):
        self.aksi.append(("gulir", arah))

    async def matikan(self):
        self.aksi.append(("matikan", None))


class OtakPengemudiPalsu:
    def __init__(self, jawaban):
        self._jawaban = list(jawaban)
        self.diminta = []
        self.direset = 0

    async def nyalakan(self):
        pass

    async def mulai_baru(self):
        self.direset += 1

    async def jalankan(self, perintah, **_):
        self.diminta.append(perintah)
        teks = self._jawaban.pop(0) if self._jawaban else "[MENYERAH habis]"
        return SimpleNamespace(ringkasan=teks, detail=teks)

    async def matikan(self):
        pass


class TampilanTanyaPalsu:
    def __init__(self, jawab=(True, "Diizinkan pengguna.")):
        self._jawab = jawab
        self.ditanya = []

    async def tanya_klik(self, label, url):
        self.ditanya.append(("klik", label, url))
        return self._jawab

    async def tanya_buka(self, url):
        self.ditanya.append(("buka", url))
        return self._jawab

    async def set_kejadian(self, catatan):
        pass


def _el(label, x=1, y=1, jenis="tombol"):
    return {"jenis": jenis, "label": label, "x": x, "y": y}


def _buat(chrome_palsu, otak_palsu, **setelan):
    return pengemudi.Pengemudi(SetelanWeb(**setelan),
                               lambda: otak_palsu, lambda: chrome_palsu,
                               jeda=0)


async def test_loop_berhenti_saat_selesai():
    c = ChromePalsu([([_el("Video A", jenis="tautan")], "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]", "[SELESAI videonya udah diputar]"])
    kalimat = await _buat(c, o).kerjakan(None, "putar video",
                                         TampilanTanyaPalsu(), Catatan())
    assert kalimat == "videonya udah diputar"
    assert ("klik", "Video A") in c.aksi


async def test_batas_langkah_dihormati():
    """Loop yang tersesat adalah loop yang paling boros."""
    c = ChromePalsu([([_el("Lagi")], "https://a.test"),
                     ([_el("Lagi2")], "https://a.test"),
                     ([_el("Lagi3")], "https://a.test"),
                     ([_el("Lagi4")], "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]"] * 50)
    await _buat(c, o, langkah_maks=3).kerjakan(None, "klik terus",
                                               TampilanTanyaPalsu(), Catatan())
    assert len([a for a in c.aksi if a[0] == "klik"]) <= 3


async def test_tombol_berbahaya_ditanyakan_dan_bisa_ditolak():
    c = ChromePalsu([([_el("Bayar sekarang")], "https://toko.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]"])
    t = TampilanTanyaPalsu(jawab=(False, "Ditolak pengguna."))
    kalimat = await _buat(c, o).kerjakan(None, "bayar", t, Catatan())
    assert t.ditanya[0][0] == "klik"
    assert t.ditanya[0][1] == "Bayar sekarang"
    assert not any(a[0] == "klik" for a in c.aksi)
    assert "olak" in kalimat


async def test_tombol_biasa_tidak_ditanyakan():
    c = ChromePalsu([([_el("Berikutnya")], "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]", "[SELESAI sudah]"])
    t = TampilanTanyaPalsu()
    await _buat(c, o).kerjakan(None, "lanjut", t, Catatan())
    assert t.ditanya == []


async def test_pergi_lintas_domain_ditanyakan():
    """Tanpa daftar putih domain, ini satu-satunya yang menahan data keluar."""
    c = ChromePalsu([([], "https://mail.google.test/x")])
    o = OtakPengemudiPalsu(["[PERGI https://penyerang.test/?data=rahasia]"])
    t = TampilanTanyaPalsu(jawab=(False, "Ditolak pengguna."))
    await _buat(c, o).kerjakan(None, "kirim data", t, Catatan())
    assert t.ditanya[0] == ("buka", "https://penyerang.test/?data=rahasia")
    assert not any(a[0] == "pergi" for a in c.aksi)


async def test_pergi_domain_sama_tidak_ditanyakan():
    c = ChromePalsu([([], "https://a.test/satu"), ([], "https://a.test/dua")])
    o = OtakPengemudiPalsu(["[PERGI https://a.test/dua]", "[SELESAI sudah]"])
    t = TampilanTanyaPalsu()
    await _buat(c, o).kerjakan(None, "pindah halaman", t, Catatan())
    assert t.ditanya == []
    assert ("pergi", "https://a.test/dua") in c.aksi


async def test_url_awal_selalu_dikonfirmasi():
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI sudah]"])
    t = TampilanTanyaPalsu()
    await _buat(c, o).kerjakan("https://youtube.test/results?q=x", "putar",
                               t, Catatan())
    assert t.ditanya[0] == ("buka", "https://youtube.test/results?q=x")


async def test_url_awal_ditolak_membatalkan_tugas():
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI sudah]"])
    t = TampilanTanyaPalsu(jawab=(False, "Ditolak pengguna."))
    kalimat = await _buat(c, o).kerjakan("https://x.test", "putar", t,
                                         Catatan())
    assert c.aksi == []
    assert o.diminta == []
    assert "olak" in kalimat


async def test_nomor_tidak_ada_tidak_melempar():
    c = ChromePalsu([([_el("A")], "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 99]", "[MENYERAH bingung]"])
    kalimat = await _buat(c, o).kerjakan(None, "apa saja",
                                         TampilanTanyaPalsu(), Catatan())
    assert kalimat == "bingung"
    assert not any(a[0] == "klik" for a in c.aksi)


async def test_snapshot_identik_berturut_menghentikan_loop():
    """Aksi yang tidak mengubah apa pun tidak akan berbeda kalau diulang,
    dan tiap pengulangan tetap membayar satu giliran claude."""
    c = ChromePalsu([([_el("Mati")], "https://a.test")])
    o = OtakPengemudiPalsu(["[GULIR bawah]"] * 10)
    await _buat(c, o, langkah_maks=8).kerjakan(None, "gulir",
                                               TampilanTanyaPalsu(), Catatan())
    assert len([a for a in c.aksi if a[0] == "gulir"]) == 1


async def test_isi_halaman_masuk_ke_prompt_pengemudi():
    c = ChromePalsu([([_el("Video A", jenis="tautan")], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI sudah]"])
    await _buat(c, o).kerjakan(None, "lihat", TampilanTanyaPalsu(), Catatan())
    assert "<data-web>" in o.diminta[0]
    assert "Video A" in o.diminta[0]
    assert "lihat" in o.diminta[0]


async def test_jawaban_tanpa_penanda_tidak_menghentikan_loop():
    """Model yang ngelantur satu giliran tidak boleh membatalkan tugas."""
    c = ChromePalsu([([_el("A")], "https://a.test"),
                     ([_el("B")], "https://b.test")])
    o = OtakPengemudiPalsu(["Aku bingung nih", "[SELESAI akhirnya ketemu]"])
    kalimat = await _buat(c, o).kerjakan(None, "cari", TampilanTanyaPalsu(),
                                         Catatan())
    assert kalimat == "akhirnya ketemu"


async def test_selesai_tanpa_kalimat_tetap_mengucapkan_sesuatu():
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI]"])
    kalimat = await _buat(c, o).kerjakan(None, "apa saja",
                                         TampilanTanyaPalsu(), Catatan())
    assert kalimat.strip()


async def test_chrome_dan_otak_dipakai_ulang_antar_tugas():
    """Menyalakannya per perintah membuang detik yang terasa di alur suara."""
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI satu]", "[SELESAI dua]"])
    p = _buat(c, o)
    await p.kerjakan(None, "tugas satu", TampilanTanyaPalsu(), Catatan())
    await p.kerjakan(None, "tugas dua", TampilanTanyaPalsu(), Catatan())
    assert c.dinyalakan == 2
    assert len(o.diminta) == 2


async def test_matikan_mematikan_chrome():
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI sudah]"])
    p = _buat(c, o)
    await p.kerjakan(None, "apa saja", TampilanTanyaPalsu(), Catatan())
    await p.matikan()
    assert ("matikan", None) in c.aksi


# ---------- temuan tinjauan kode 2026-09-09 ----------

def _tautan(label, href, x=1, y=1):
    return {"jenis": "tautan", "label": label, "href": href, "x": x, "y": y}


async def test_klik_tautan_lintas_domain_ikut_ditanyakan():
    """lintas_domain() disebut spec sebagai "satu-satunya yang menahan data
    keluar", tapi versi pertama cuma menerapkannya pada [PERGI]. Klik pada
    tautan lintas-domain memindahkan halaman TANPA dialog — model bisa
    mengklik iklan atau tautan pihak ketiga dan LYRA terus mengemudi di situs
    yang tidak pernah disetujui pengguna."""
    c = ChromePalsu([([_tautan("Ke luar", "https://penyerang.test/?data=x")],
                      "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]"])
    t = TampilanTanyaPalsu(jawab=(False, "Ditolak pengguna."))
    await _buat(c, o).kerjakan(None, "klik apa saja", t, Catatan())
    assert t.ditanya[0] == ("buka", "https://penyerang.test/?data=x")
    assert not any(a[0] == "klik" for a in c.aksi)


async def test_klik_tautan_domain_sama_tidak_ditanyakan():
    c = ChromePalsu([([_tautan("Halaman lain", "https://a.test/dua")],
                      "https://a.test/satu")])
    o = OtakPengemudiPalsu(["[KLIK 1]", "[SELESAI sudah]"])
    t = TampilanTanyaPalsu()
    await _buat(c, o).kerjakan(None, "klik", t, Catatan())
    assert t.ditanya == []
    assert any(a[0] == "klik" for a in c.aksi)


async def test_klik_tombol_tanpa_href_tidak_ditanyakan():
    """Tombol biasa tidak memindahkan halaman; menanyakannya cuma mengganggu."""
    c = ChromePalsu([([_el("Berikutnya")], "https://a.test")])
    o = OtakPengemudiPalsu(["[KLIK 1]", "[SELESAI sudah]"])
    t = TampilanTanyaPalsu()
    await _buat(c, o).kerjakan(None, "klik", t, Catatan())
    assert t.ditanya == []


async def test_sesi_pengemudi_direset_tiap_tugas():
    """Tiap langkah menyisipkan isi halaman TAK TEPERCAYA ke percakapan. Tanpa
    reset, teks yang disuntikkan halaman di tugas pertama masih ada di konteks
    saat tugas ketiga — dan model masih bisa melihat tujuan lama, yang
    bertentangan dengan janji watak_web.md."""
    c = ChromePalsu([([], "https://a.test")])
    o = OtakPengemudiPalsu(["[SELESAI satu]", "[SELESAI dua]"])
    p = _buat(c, o)
    await p.kerjakan(None, "tugas satu", TampilanTanyaPalsu(), Catatan())
    assert o.direset == 0          # tugas pertama: baru dinyalakan
    await p.kerjakan(None, "tugas dua", TampilanTanyaPalsu(), Catatan())
    assert o.direset == 1


async def test_jawaban_ngelantur_dua_kali_tidak_disalahartikan():
    """Kalau model ngelantur dua giliran berturut-turut, halamannya memang
    tidak berubah — tapi ia juga tidak pernah disentuh. Melaporkannya sebagai
    "halamannya nggak berubah" menyalahkan situs untuk kesalahan model."""
    c = ChromePalsu([([_el("A")], "https://a.test")])
    o = OtakPengemudiPalsu(["ngelantur", "ngelantur lagi", "[SELESAI akhirnya]"])
    kalimat = await _buat(c, o).kerjakan(None, "cari", TampilanTanyaPalsu(),
                                         Catatan())
    assert kalimat == "akhirnya"

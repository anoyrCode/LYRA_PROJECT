import asyncio

import pytest

import websockets
import websockets.exceptions

from lyra import chrome
from lyra.config import SetelanWeb


class CDPPalsu:
    """Mencatat metode CDP yang dipanggil, memulangkan jawaban yang disiapkan."""

    def __init__(self, jawaban=None):
        self.dipanggil = []
        self._jawaban = jawaban or {}

    async def kirim(self, metode, params=None):
        self.dipanggil.append((metode, params or {}))
        return self._jawaban.get(metode, {"result": {}})


def _chrome_dengan(cdp):
    c = chrome.Chrome(SetelanWeb())
    c._cdp = cdp
    return c


def test_baris_perintah_memakai_profil_terpisah():
    """Batas keamanan utama fitur ini. Profil default berarti seluruh akun
    pribadi pengguna ikut terbuka."""
    setelan = SetelanWeb()
    baris = chrome.susun_baris_perintah("chrome.exe", setelan)
    assert f"--user-data-dir={setelan.profil}" in baris
    assert f"--remote-debugging-port={setelan.port_debug}" in baris


def test_baris_perintah_tidak_pernah_headless():
    """Jendela yang terlihat adalah salah satu penahan injeksi: pengguna
    melihat apa yang terjadi selagi terjadi."""
    baris = chrome.susun_baris_perintah("chrome.exe", SetelanWeb())
    assert not any("headless" in b for b in baris)


async def test_klik_memakai_koordinat_bukan_selector():
    c = _chrome_dengan(CDPPalsu())
    await c.klik({"x": 100, "y": 200})
    metode = [m for m, _ in c._cdp.dipanggil]
    assert metode.count("Input.dispatchMouseEvent") == 2   # turun lalu naik
    assert all("selector" not in str(p) for _, p in c._cdp.dipanggil)


async def test_ketik_dengan_enter_mengirim_tombol_enter():
    c = _chrome_dengan(CDPPalsu())
    await c.ketik({"x": 10, "y": 10}, "lagu anjing", enter=True)
    params = [p for m, p in c._cdp.dipanggil if m == "Input.dispatchKeyEvent"]
    assert any(p.get("key") == "Enter" for p in params)


async def test_ketik_tanpa_enter_tidak_mengirim_enter():
    c = _chrome_dengan(CDPPalsu())
    await c.ketik({"x": 10, "y": 10}, "halo", enter=False)
    params = [p for m, p in c._cdp.dipanggil if m == "Input.dispatchKeyEvent"]
    assert not any(p.get("key") == "Enter" for p in params)


async def test_ketik_mengklik_kolomnya_lebih_dulu():
    """Tanpa fokus, insertText jatuh ke elemen yang kebetulan aktif."""
    c = _chrome_dengan(CDPPalsu())
    await c.ketik({"x": 10, "y": 10}, "halo")
    metode = [m for m, _ in c._cdp.dipanggil]
    assert metode.index("Input.dispatchMouseEvent") < \
        metode.index("Input.insertText")


async def test_pergi_memakai_page_navigate():
    """Bukan lewat URL di baris perintah: daftar target sudah melaporkan URL
    tujuan sementara dokumennya masih about:blank, jadi skrip pernah
    dijalankan di halaman kosong."""
    c = _chrome_dengan(CDPPalsu())
    await c.pergi("https://a.test")
    assert ("Page.navigate", {"url": "https://a.test"}) in c._cdp.dipanggil


async def test_gulir_bawah_dan_atas_berlawanan_arah():
    c = _chrome_dengan(CDPPalsu())
    await c.gulir("bawah")
    await c.gulir("atas")
    delta = [p["deltaY"] for _, p in c._cdp.dipanggil]
    assert delta[0] > 0 > delta[1]


async def test_snapshot_menyusun_blok_dari_hasil_skrip():
    import json
    data = json.dumps({
        "url": "https://a.test", "judul": "Judul",
        "elemen": [{"jenis": "tombol", "label": "Cari", "x": 1, "y": 2}],
        "teks": "isi halaman",
    })
    cdp = CDPPalsu({"Runtime.evaluate": {"result": {"result": {"value": data}}}})
    blok, dipakai, url = await _chrome_dengan(cdp).snapshot()
    assert '[1] tombol "Cari"' in blok
    assert dipakai[0]["x"] == 1
    assert url == "https://a.test"


async def test_snapshot_halaman_yang_tidak_bisa_dibaca_ditolak_dengan_jelas():
    """Bukan traceback: janji satu_putaran() adalah LYRA selalu kembali
    menunggu pemicu berikutnya."""
    cdp = CDPPalsu({"Runtime.evaluate": {"result": {}}})
    with pytest.raises(chrome.TidakBisa):
        await _chrome_dengan(cdp).snapshot()


# ---------- balasan CDP yang tidak pernah datang ----------

class WSBisu:
    """WebSocket yang menerima kiriman tapi tidak pernah membalas.

    Meniru perilaku Chrome yang SAH: Input.dispatchMouseEvent tidak selalu
    di-ACK kalau klik itu memicu navigasi dan renderer-nya ditukar — ACK-nya
    hilang bersama renderer lama.
    """

    def __init__(self):
        self.dikirim = []

    async def send(self, pesan):
        self.dikirim.append(pesan)

    async def recv(self):
        await asyncio.sleep(3600)


class CDPBisu:
    """Semua perintah kehabisan waktu, seperti sambungan yang membeku."""

    def __init__(self):
        self.dipanggil = []

    async def kirim(self, metode, params=None):
        self.dipanggil.append(metode)
        raise chrome.TidakBisa(f"{metode} tidak dijawab")


async def test_perintah_cdp_tak_dijawab_menyerah_bukan_menggantung():
    """Ditemukan 2026-09-09 lewat uji sungguhan: satu klik yang tidak di-ACK
    membekukan seluruh giliran LYRA, permanen, karena penantiannya tanpa
    batas. Semua penantian lain di jalur ini punya batas."""
    cdp = chrome._CDP(WSBisu())
    mulai = asyncio.get_running_loop().time()
    with pytest.raises(chrome.TidakBisa):
        await cdp.kirim("Input.dispatchMouseEvent", {}, batas=0.2)
    assert asyncio.get_running_loop().time() - mulai < 5


async def test_klik_tak_diakui_tidak_menjatuhkan_giliran():
    """Klik yang tidak di-ACK hampir selalu berarti kliknya BERHASIL lalu
    halaman pindah. Snapshot berikutnya yang akan menceritakan keadaannya —
    jadi ini diteruskan, bukan digagalkan."""
    c = chrome.Chrome(SetelanWeb())
    c._cdp = CDPBisu()
    await c.klik({"x": 1, "y": 2})          # tidak boleh melempar
    await c.ketik({"x": 1, "y": 2}, "halo", enter=True)
    await c.gulir("bawah")
    await c.pergi("https://a.test")


async def test_snapshot_tak_dijawab_melempar_supaya_terlihat():
    """Beda dari klik: halaman yang tidak bisa dibaca berarti loop tidak punya
    apa pun untuk dikerjakan, dan pengguna berhak diberi tahu."""
    c = chrome.Chrome(SetelanWeb())
    c._cdp = CDPBisu()
    with pytest.raises(chrome.TidakBisa):
        await c.snapshot()


async def test_enter_membawa_teks_supaya_form_biasa_ikut_terkirim():
    """CDP baru membangkitkan keypress — dan karena itu pengiriman form —
    kalau keyDown membawa "text". Tanpa itu, situs dengan pendengar JS
    (YouTube) tetap jalan, tapi <form><input></form> biasa diam saja.
    watak_web.md menyuruh model memakai "| ENTER" hampir selalu, jadi ini
    jalur utama fitur, bukan sudut."""
    c = _chrome_dengan(CDPPalsu())
    await c.ketik({"x": 1, "y": 1}, "sejarah komputer", enter=True)
    turun = [p for m, p in c._cdp.dipanggil
             if m == "Input.dispatchKeyEvent" and p.get("type") == "keyDown"]
    assert turun and turun[0].get("text") == "\r"


class WSPutus:
    """Soket yang sudah tertutup di seberang."""

    async def send(self, pesan):
        raise websockets.exceptions.ConnectionClosedError(None, None)

    async def recv(self):
        raise websockets.exceptions.ConnectionClosedError(None, None)


async def test_sambungan_putus_jadi_tidakbisa_bukan_galat_mentah():
    """Tab otomasi bisa ditutup pengguna kapan saja. Kalau putusnya keluar
    sebagai ConnectionClosed mentah, ia lolos dari penangkap di main.py dan
    menjatuhkan seluruh sesi."""
    cdp = chrome._CDP(WSPutus())
    with pytest.raises(chrome.TidakBisa):
        await cdp.kirim("Runtime.evaluate")


async def test_menyambung_ke_chrome_yang_sudah_ada_tanpa_meluncurkan_lagi(
        monkeypatch):
    """Kalau Chrome profil LYRA dari sesi sebelumnya masih hidup, ia memegang
    profil dan portnya. Meluncurkan lagi cuma menghasilkan proses buangan yang
    langsung mati — dan hidup() lalu False selamanya, sehingga tiap perintah
    web meluncurkan satu lagi dan membuka soket baru tanpa menutup yang lama."""
    c = chrome.Chrome(SetelanWeb())
    diluncurkan = []
    monkeypatch.setattr(chrome.subprocess, "Popen",
                        lambda *a, **k: diluncurkan.append(a) or object())
    monkeypatch.setattr(c, "_ambil_daftar_target", lambda: [
        {"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:9333/x"}])

    async def sambung_palsu(alamat, **k):
        return WSBisu()

    monkeypatch.setattr(chrome.websockets, "connect", sambung_palsu)
    monkeypatch.setattr(chrome._CDP, "kirim",
                        lambda self, m, p=None, batas=None: _selesai())

    await c.nyalakan()
    assert diluncurkan == []          # tidak boleh meluncurkan Chrome kedua


async def _selesai():
    return {"result": {}}

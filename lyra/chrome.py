"""Satu-satunya kode di LYRA yang bicara ke browser.

Chrome-nya BUKAN Chrome pribadi pengguna: profilnya sendiri, di folder
sendiri. Itu batas keamanan utama fitur otomasi web — yang bisa disentuh LYRA
persis sebatas akun yang pengguna login-kan di profil itu, dan yang tidak ia
login-kan mustahil disentuh sekalipun halaman berhasil membajak pengemudi.

Diverifikasi 2026-09-09 di Chrome 152.0.7977.76: profil terpisah dengan
--remote-debugging-port menjawab 200 dan menyediakan target bertipe "page".
Bukti di spikes/HASIL.md.

Tiga pelajaran mahal dipindahkan dari tools/periksa_halaman.py:

1. taskkill /T /F, bukan terminate(). terminate() cuma membunuh peluncurnya;
   renderer dan GPU-nya menumpuk — pernah tersisa 16 proses memakan 1,3 GB,
   dan itu membuat pengukuran laju terlihat seperti regresi. Diukur lagi saat
   verifikasi: satu peluncuran Chrome berarti 10 proses.
2. Navigasi lewat Page.navigate, bukan lewat URL di baris perintah. Daftar
   target sudah melaporkan URL tujuan sementara dokumennya masih about:blank,
   jadi skrip sempat dijalankan di halaman kosong.
3. Ambil target bertipe "page" saja; halaman ekstensi dan omnibox ikut
   terdaftar. Terlihat lagi saat verifikasi: dari 4 target, hanya satu "page".
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

import websockets
# Submodul eksplisit: `websockets` memuat isinya secara malas, jadi
# websockets.exceptions TIDAK bisa diakses lewat atributnya saja —
# penangkap di bawah akan melempar AttributeError kalau tidak begini.
import websockets.exceptions

from lyra import halaman
from lyra.config import SetelanWeb

# Berapa lama menunggu balasan satu perintah CDP. Perintah yang wajar
# dijawab dalam milidetik; yang lewat dari ini berarti balasannya memang
# tidak akan datang. Lihat _CDP.kirim().
BATAS_CDP = 10.0

_KANDIDAT = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


class TidakBisa(Exception):
    """Browser tidak bisa dipakai. Pesannya ditulis untuk dibaca pengguna."""


def cari_chrome() -> str:
    """Chrome di Windows jarang ada di PATH; cari di lokasi bakunya.

    Diukur 2026-09-09 untuk aplikasi.py: dari lima aplikasi yang dicoba lewat
    which(), Chrome justru yang tidak ketemu padahal jelas terpasang.
    """
    lewat_path = shutil.which("chrome") or shutil.which("chrome.exe")
    if lewat_path:
        return lewat_path
    for k in _KANDIDAT:
        if Path(k).is_file():
            return k
    raise TidakBisa("Chrome tidak ketemu di komputer ini")


def susun_baris_perintah(exe: str, setelan: SetelanWeb) -> list[str]:
    """Dipisah dari nyalakan() supaya bisa diperiksa tanpa menjalankan apa pun.

    TIDAK headless, dan itu disengaja: jendela yang terlihat adalah salah satu
    dari empat penahan injeksi — pengguna melihat apa yang terjadi selagi
    terjadi, bukan sesudahnya.
    """
    return [
        exe,
        f"--remote-debugging-port={setelan.port_debug}",
        f"--user-data-dir={setelan.profil}",
        "--no-first-run",
        "--no-default-browser-check",
        "about:blank",
    ]


class _CDP:
    """Sambungan DevTools Protocol ke satu tab."""

    def __init__(self, ws):
        self._ws = ws
        self._nomor = 0

    async def kirim(self, metode: str, params: dict | None = None,
                    batas: float = BATAS_CDP) -> dict:
        """Kirim satu perintah dan tunggu balasannya, dengan BATAS WAKTU.

        Batasnya bukan kehati-hatian berlebihan. Ditemukan 2026-09-09 lewat
        uji sungguhan: Chrome tidak selalu membalas Input.dispatchMouseEvent
        kalau klik itu memicu navigasi — ACK-nya hilang bersama renderer lama.
        Versi pertama menunggu selamanya, dan satu klik seperti itu membekukan
        seluruh giliran LYRA secara permanen. Setiap penantian lain di jalur
        ini sudah berbatas; ini satu-satunya yang tidak, dan itulah yang kena.
        """
        self._nomor += 1
        saya = self._nomor
        try:
            await asyncio.wait_for(
                self._ws.send(json.dumps(
                    {"id": saya, "method": metode, "params": params or {}})),
                timeout=batas)
            # Balasan bercampur dengan event, jadi id-nya yang dicocokkan,
            # bukan urutannya. Batas waktunya untuk seluruh penantian, bukan
            # per pesan: aliran event yang ramai tidak boleh memperpanjangnya
            # tanpa batas.
            async with asyncio.timeout(batas):
                while True:
                    balasan = json.loads(await self._ws.recv())
                    if balasan.get("id") == saya:
                        return balasan
        except (asyncio.TimeoutError, TimeoutError) as e:
            raise TidakBisa(f"{metode} tidak dijawab browser") from e
        except websockets.exceptions.WebSocketException as e:
            # Tab otomasi bisa ditutup pengguna kapan saja. Dibiarkan mentah,
            # ConnectionClosed lolos dari penangkap di main.py dan
            # menjatuhkan seluruh sesi gara-gara satu tab yang ditutup.
            raise TidakBisa("sambungan ke browser putus") from e


class Chrome:
    """Satu Chrome yang dijaga hidup antar perintah.

    Dijaga hidup dengan alasan yang sama seperti proses claude di agent.py:
    menyalakannya per perintah membuang detik yang terasa di alur suara.
    Tapi tidak dinyalakan sampai perintah web pertama datang — jendela Chrome
    nganggur sepanjang hari lebih mengganggu daripada tiga detik sekali.
    """

    def __init__(self, setelan: SetelanWeb):
        self.setelan = setelan
        self._proc: subprocess.Popen | None = None
        self._ws = None
        self._cdp: _CDP | None = None

    def hidup(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    async def nyalakan(self) -> None:
        """Pastikan ada Chrome yang bisa dikemudikan, lalu sambungkan.

        MENYAMBUNG DULU, baru meluncurkan. Chrome profil LYRA dari sesi
        sebelumnya bisa saja masih hidup, dan ia memegang profil beserta
        portnya — peluncuran kedua cuma diteruskan ke instance itu lalu mati
        seketika. Versi pertama tidak memeriksanya, sehingga hidup() False
        selamanya: tiap perintah web meluncurkan satu proses buangan lagi dan
        membuka soket baru tanpa menutup yang lama.
        """
        if self._cdp is not None and self.hidup():
            return

        # Soket lama (kalau ada) sudah tidak dipakai siapa-siapa.
        await self._tutup_soket()

        alamat = await self._cari_tab()
        if alamat is None:
            exe = await asyncio.to_thread(cari_chrome)
            Path(self.setelan.profil).mkdir(parents=True, exist_ok=True)
            try:
                self._proc = await asyncio.to_thread(
                    subprocess.Popen,
                    susun_baris_perintah(exe, self.setelan),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError as e:
                raise TidakBisa(f"Chrome gagal dinyalakan: {e}") from e
            alamat = await self._tunggu_tab()

        self._ws = await websockets.connect(alamat, max_size=None)
        self._cdp = _CDP(self._ws)
        await self._cdp.kirim("Page.enable")
        await self._cdp.kirim("Runtime.enable")

    async def _cari_tab(self) -> str | None:
        """Alamat tab yang bisa dikemudikan, tanpa menunggu dan tanpa melempar.

        Dipakai untuk memutuskan apakah Chrome perlu diluncurkan sama sekali.
        """
        try:
            for t in await asyncio.to_thread(self._ambil_daftar_target):
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
        except OSError:
            pass
        return None

    async def _tutup_soket(self) -> None:
        try:
            if self._ws is not None:
                await self._ws.close()
        except Exception:
            pass
        finally:
            self._ws = self._cdp = None

    async def _tunggu_tab(self, batas: float = 15.0) -> str:
        """Alamat WebSocket satu tab yang bisa dikemudikan.

        Tab itu tidak langsung ada saat prosesnya menyala, jadi dicoba
        berulang alih-alih sekali lalu menyerah.
        """
        tenggat = asyncio.get_running_loop().time() + batas
        galat = "port tidak menjawab"
        while asyncio.get_running_loop().time() < tenggat:
            try:
                for t in await asyncio.to_thread(self._ambil_daftar_target):
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        return t["webSocketDebuggerUrl"]
                galat = "belum ada tab bertipe page"
            except OSError as e:
                galat = str(e)
            await asyncio.sleep(0.3)
        raise TidakBisa(
            f"Chrome menyala tapi port {self.setelan.port_debug} tidak bisa "
            f"dipakai ({galat}). Mungkin ada Chrome lain memakai profil itu.")

    def _ambil_daftar_target(self) -> list[dict]:
        alamat = f"http://127.0.0.1:{self.setelan.port_debug}/json"
        with urllib.request.urlopen(alamat, timeout=5) as r:
            return json.load(r)

    async def snapshot(self) -> tuple[str, list[dict], str]:
        """Blok <data-web>, elemen yang dinomori, dan URL sekarang.

        Koordinat tengah tiap elemen ikut dibawa daftar kedua; itulah cara
        "[KLIK 3]" jadi klik sungguhan tanpa selector apa pun.
        """
        balasan = await self._cdp.kirim("Runtime.evaluate", {
            "expression": halaman.SKRIP_PUNGUT,
            "returnByValue": True,
            "awaitPromise": True,
        })
        nilai = balasan.get("result", {}).get("result", {}).get("value")
        if not nilai:
            raise TidakBisa("halamannya nggak bisa dibaca")
        data = json.loads(nilai)
        blok, dipakai = halaman.susun(
            data["url"], data["judul"], data["elemen"], data["teks"])
        return blok, dipakai, data["url"]

    async def _masukan(self, metode: str, params: dict) -> None:
        """Kirim perintah masukan, dan MAAFKAN kalau balasannya tidak datang.

        Beda perlakuan dari snapshot, dan alasannya bukan kelonggaran: klik
        yang tidak di-ACK hampir selalu berarti kliknya BERHASIL lalu halaman
        pindah, sehingga renderer yang seharusnya membalas sudah tidak ada.
        Menganggapnya kegagalan berarti membatalkan tugas yang justru sedang
        berjalan benar. Snapshot berikutnya yang akan menceritakan keadaannya.
        """
        try:
            await self._cdp.kirim(metode, params)
        except TidakBisa:
            pass

    async def klik(self, el: dict) -> None:
        titik = {"x": el["x"], "y": el["y"], "button": "left", "clickCount": 1}
        await self._masukan("Input.dispatchMouseEvent",
                            {"type": "mousePressed", **titik})
        await self._masukan("Input.dispatchMouseEvent",
                            {"type": "mouseReleased", **titik})

    async def ketik(self, el: dict, teks: str, enter: bool = False) -> None:
        """Klik dulu, baru mengetik: tanpa fokus, insertText jatuh ke elemen
        yang kebetulan aktif — biasanya bukan yang dimaksud."""
        await self.klik(el)
        await self._masukan("Input.insertText", {"text": teks})
        if enter:
            for jenis in ("keyDown", "keyUp"):
                # "text" WAJIB di keyDown. CDP baru membangkitkan keypress —
                # dan karena itu pengiriman <form> — kalau teksnya ada. Tanpa
                # itu situs dengan pendengar JS tetap jalan, tapi kotak cari
                # <form> biasa diam saja, padahal watak_web.md menyuruh model
                # memakai "| ENTER" hampir selalu.
                await self._masukan("Input.dispatchKeyEvent", {
                    "type": jenis, "key": "Enter", "code": "Enter",
                    "windowsVirtualKeyCode": 13,
                    **({"text": "\r", "unmodifiedText": "\r"}
                       if jenis == "keyDown" else {}),
                })

    async def pergi(self, url: str) -> None:
        # Navigasi juga dimaafkan: halaman yang berpindah sebelum balasannya
        # tiba adalah persis hasil yang diminta.
        await self._masukan("Page.navigate", {"url": url})

    async def gulir(self, arah: str) -> None:
        jarak = -600 if str(arah).lower().startswith("atas") else 600
        await self._masukan("Input.dispatchMouseEvent", {
            "type": "mouseWheel", "x": 300, "y": 300,
            "deltaX": 0, "deltaY": jarak,
        })

    async def matikan(self) -> None:
        """taskkill /T /F, bukan terminate().

        terminate() cuma membunuh peluncurnya. Renderer dan GPU-nya tetap
        hidup dan menumpuk; diukur saat verifikasi, satu peluncuran Chrome
        berarti sepuluh proses.
        """
        # Soket ditutup lewat pembantu ber-try/finally, bukan berurutan:
        # matikan() dipanggil dari finally di jalankan(), jadi galat maupun
        # pembatalan saat menutup soket akan melewati taskkill di bawah dan
        # meninggalkan sepuluh proses Chrome hidup — persis yang docstring ini
        # ada untuk mencegahnya.
        #
        # Chrome yang BUKAN kita yang luncurkan (lihat nyalakan()) memang tidak
        # dimatikan: kita tidak memegang PID-nya, dan mematikan browser milik
        # proses lain bukan hak kita.
        await self._tutup_soket()

        if self._proc is not None:
            await asyncio.to_thread(
                subprocess.run,
                ["taskkill", "/PID", str(self._proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._proc = None

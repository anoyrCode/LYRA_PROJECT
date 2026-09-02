"""Telinga JARVIS: server WebSocket yang bicara dengan tab Chrome.

Pengenalan suara terjadi di browser (Web Speech API), bukan di sini. Modul ini
hanya menyuruh browser mulai mendengar dan menunggu teksnya kembali.

Alasannya anggaran: Web Speech API gratis dan bahasa Indonesianya bagus,
sementara mesin sasaran (RAM 7,3 GB tanpa GPU) tidak sanggup menjalankan model
pengenalan suara lokal yang cukup akurat.

Halaman telinganya dilayani sendiri di `port + 1`, supaya pengguna cukup
membuka satu alamat tanpa menyalakan server terpisah.
"""
from __future__ import annotations

import asyncio
import json
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from websockets.asyncio.server import serve

from jarvis.permissions import Keputusan, jelaskan, periksa

HALAMAN = Path(__file__).parent / "ear_page.html"

# Berapa lama menunggu pengguna mengklik sebelum dianggap menolak. Diam
# berarti tidak: pengguna yang meninggalkan meja tidak boleh berarti izin.
BATAS_IZIN = 60.0

# Diucapkan saat meminta izin. Sengaja pendek — ini interupsi, bukan laporan.
_UCAPAN = {
    "Bash": "jalanin perintah ini",
    "Write": "nulis file di luar proyek",
    "Edit": "ubah file di luar proyek",
    "WebFetch": "buka alamat ini",
    "WebSearch": "cari di internet",
}


def _ucapan_izin(tool: str) -> str:
    return _UCAPAN.get(tool, f"pakai {tool}")


class _Handler(BaseHTTPRequestHandler):
    """Melayani halaman telinga, dan menerima pertanyaan izin dari hook."""

    def __init__(self, *a, port_ws: int, bahasa: str, tombol: str,
                 telinga=None, loop=None, **kw):
        self.port_ws = port_ws
        self.bahasa = bahasa
        self.tombol = tombol
        self.telinga = telinga
        self.loop = loop
        super().__init__(*a, **kw)

    def do_POST(self):
        """Hook PreToolUse bertanya di sini.

        Berjalan di ulir server, sementara tampilan dan penantian ada di loop
        asyncio — jadi permintaannya diseberangkan lewat
        run_coroutine_threadsafe.
        """
        if self.path.rstrip("/") != "/izin":
            self.send_error(404)
            return
        try:
            panjang = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(panjang).decode("utf-8"))
            masa = asyncio.run_coroutine_threadsafe(
                self.telinga.tanya_izin(data.get("tool", ""),
                                        data.get("args", {}) or {}),
                self.loop,
            )
            boleh, alasan = masa.result(timeout=BATAS_IZIN + 5)
        except Exception as e:
            # Gagal apa pun berarti tolak — rem yang macet harus mengerem.
            boleh, alasan = False, f"JARVIS gagal bertanya: {e!r}"

        isi = json.dumps({"boleh": boleh, "alasan": alasan}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)

    def do_GET(self):
        isi = (
            HALAMAN.read_text(encoding="utf-8")
            .replace("__PORT_WS__", str(self.port_ws))
            .replace("__BAHASA__", self.bahasa)
            .replace("__TOMBOL__", self.tombol)
            .encode("utf-8")
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)

    def log_message(self, *a):
        pass          # jangan mengotori keluaran JARVIS


class Telinga:
    def __init__(self, port: int, bahasa: str, tombol: str = "hotkey",
                 proyek: Path | None = None, ucap=None):
        self.port = port
        self.bahasa = bahasa
        self.tombol = tombol
        self.proyek = Path(proyek) if proyek else Path.cwd()
        self.ucap = ucap                      # untuk mengumumkan permintaan izin
        self._klien = None
        self._server = None
        self._http: ThreadingHTTPServer | None = None
        self._masuk: asyncio.Queue[str] = asyncio.Queue()
        self._izin: dict[str, asyncio.Future] = {}
        self._nomor_izin = 0

    @property
    def terhubung(self) -> bool:
        return self._klien is not None

    @property
    def alamat_halaman(self) -> str:
        return f"http://localhost:{self.port + 1}/"

    async def mulai(self) -> None:
        self._server = await serve(self._tangani, "127.0.0.1", self.port)
        # Berulir: HTTPServer biasa hanya melayani satu koneksi pada satu
        # waktu, dan Chrome menahan koneksinya tetap terbuka — permintaan
        # berikutnya jadi terkunci sampai tab ditutup.
        self._http = ThreadingHTTPServer(
            ("127.0.0.1", self.port + 1),
            partial(_Handler, port_ws=self.port, bahasa=self.bahasa,
                    tombol=self.tombol, telinga=self,
                    loop=asyncio.get_running_loop()),
        )
        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    async def _tangani(self, ws):
        self._klien = ws
        try:
            async for pesan in ws:
                try:
                    data = json.loads(pesan)
                except json.JSONDecodeError:
                    continue
                if "teks" in data:
                    await self._masuk.put(data["teks"])
                elif "izin_jawab" in data:
                    j = data["izin_jawab"]
                    masa = self._izin.pop(str(j.get("id")), None)
                    if masa is not None and not masa.done():
                        masa.set_result(bool(j.get("boleh")))
        finally:
            if self._klien is ws:
                self._klien = None

    async def kirim(self, data: dict) -> None:
        """Kirim pembaruan ke halaman. Diam saja kalau tab belum terbuka —
        kehilangan pembaruan tampilan tidak boleh menjatuhkan JARVIS."""
        if not self.terhubung:
            return
        try:
            await self._klien.send(json.dumps(data))
        except Exception:
            pass

    async def tanya_izin(self, tool: str, args: dict) -> tuple[bool, str]:
        """Putuskan apakah sebuah aksi boleh jalan.

        Aksi yang aman diizinkan tanpa mengganggu pengguna. Sisanya
        ditampilkan sebagai dialog di halaman, diumumkan dengan suara supaya
        terdengar meski Chrome tersembunyi, lalu ditunggu jawabannya.
        """
        if periksa(tool, args, self.proyek) is Keputusan.IZINKAN:
            return True, "Aman, tidak perlu ditanyakan."

        keterangan = jelaskan(tool, args)

        if not self.terhubung:
            return False, "Halaman JARVIS tidak terbuka, jadi tidak bisa bertanya."

        self._nomor_izin += 1
        nomor = str(self._nomor_izin)
        masa: asyncio.Future = asyncio.get_running_loop().create_future()
        self._izin[nomor] = masa

        await self.kirim({"izin": {"id": nomor, "tool": tool,
                                   "keterangan": keterangan}})
        if self.ucap is not None:
            # Diumumkan supaya terdengar walau Chrome sedang tersembunyi.
            await self.ucap(f"Boleh {_ucapan_izin(tool)}?")

        try:
            boleh = await asyncio.wait_for(masa, timeout=BATAS_IZIN)
        except asyncio.TimeoutError:
            self._izin.pop(nomor, None)
            await self.kirim({"izin_tutup": nomor})
            return False, "Tidak dijawab dalam waktu yang ditentukan."
        finally:
            self._izin.pop(nomor, None)

        return (True, "Diizinkan pengguna.") if boleh else \
               (False, "Ditolak pengguna.")

    async def minta_dengar(self) -> None:
        """Suruh halaman mulai mendengar.

        Dipakai jalur hotkey. Jalur tombol tidak lewat sini — halaman mulai
        sendiri lalu mengirim teksnya, dan keduanya bertemu di tunggu_teks.
        """
        if not self.terhubung:
            raise ConnectionError(
                f"Tab telinga tidak terhubung. Buka {self.alamat_halaman} di Chrome."
            )
        # Buang sisa hasil lama: teks yang datang terlambat dari perintah
        # sebelumnya akan membuat JARVIS mengerjakan hal yang salah.
        while not self._masuk.empty():
            self._masuk.get_nowait()

        await self._klien.send(
            json.dumps({"perintah": "dengar", "bahasa": self.bahasa})
        )

    async def tunggu_teks(self, batas_detik: float | None = None) -> str:
        """Tunggu teks dari halaman, dari jalur mana pun."""
        if batas_detik is None:
            return await self._masuk.get()
        try:
            return await asyncio.wait_for(self._masuk.get(), timeout=batas_detik)
        except asyncio.TimeoutError as e:
            raise TimeoutError("Tidak ada suara yang tertangkap.") from e

    async def dengar(self, batas_detik: float = 10.0) -> str:
        """Minta halaman mendengar lalu tunggu hasilnya."""
        await self.minta_dengar()
        return await self.tunggu_teks(batas_detik)

    async def tutup(self) -> None:
        if self._http is not None:
            self._http.shutdown()
            self._http.server_close()
            self._http = None
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

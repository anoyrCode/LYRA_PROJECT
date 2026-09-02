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

HALAMAN = Path(__file__).parent / "ear_page.html"


class _Handler(BaseHTTPRequestHandler):
    """Melayani halaman telinga, dengan port dan bahasa disisipkan."""

    def __init__(self, *a, port_ws: int, bahasa: str, tombol: str, **kw):
        self.port_ws = port_ws
        self.bahasa = bahasa
        self.tombol = tombol
        super().__init__(*a, **kw)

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
    def __init__(self, port: int, bahasa: str, tombol: str = "hotkey"):
        self.port = port
        self.bahasa = bahasa
        self.tombol = tombol
        self._klien = None
        self._server = None
        self._http: ThreadingHTTPServer | None = None
        self._masuk: asyncio.Queue[str] = asyncio.Queue()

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
                    tombol=self.tombol),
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

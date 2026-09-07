"""Jalankan Chrome headless, evaluasi JavaScript di halaman LYRA, ambil gambar.

Alat pengembangan, bukan bagian dari LYRA yang berjalan. pytest tidak
menjangkau perilaku halaman, dan proyek ini sengaja tidak memasang kerangka
uji JavaScript (itu berarti menambah Node ke proyek Python). Chrome
dikemudikan lewat DevTools Protocol memakai `websockets` yang sudah ada.

PENTING: proses Chrome dimatikan dengan `taskkill /T /F`. `terminate()` hanya
membunuh peluncurnya — renderer dan GPU-nya tetap hidup dan menumpuk. Pernah
tersisa 16 proses memakan 1,3 GB, dan itu membuat pengukuran laju jadi salah
sampai terlihat seperti regresi.
"""
from __future__ import annotations

import asyncio
import base64
import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import websockets

LEBAR, TINGGI = 1672, 941

_KANDIDAT = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def cari_chrome() -> str:
    """Chrome di Windows jarang ada di PATH; cari di lokasi bakunya."""
    lewat_path = shutil.which("chrome") or shutil.which("chrome.exe")
    if lewat_path:
        return lewat_path
    for k in _KANDIDAT:
        if Path(k).is_file():
            return k
    raise FileNotFoundError("chrome.exe tidak ditemukan")


def _alamat_ws(port: int) -> str:
    """Ambil satu tab yang bisa dikemudikan.

    Yang penting cuma dapat tab; halamannya dinavigasikan sendiri lewat
    Page.navigate. Mengandalkan URL di baris perintah tidak bisa dipercaya:
    daftar target sudah melaporkan URL tujuan sementara dokumennya masih
    about:blank, jadi skrip sempat dijalankan di halaman kosong.

    Halaman ekstensi dan omnibox ikut terdaftar, jadi tipe "page" saja yang
    diambil.
    """
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=10) as r:
        daftar = json.load(r)
    for t in daftar:
        if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
            return t["webSocketDebuggerUrl"]
    raise RuntimeError("tidak ada tab yang bisa dikemudikan")


async def _bicara(ws_url: str, url: str, skrip: str, png: str | None,
                  tunggu: str):
    async with websockets.connect(ws_url, max_size=None) as ws:
        nomor = 0

        async def kirim(metode, params=None):
            nonlocal nomor
            nomor += 1
            saya = nomor
            await ws.send(json.dumps({"id": saya, "method": metode,
                                      "params": params or {}}))
            while True:
                balasan = json.loads(await ws.recv())
                if balasan.get("id") == saya:
                    return balasan

        async def nilai_dari(ekspresi):
            hasil = await kirim("Runtime.evaluate", {
                "expression": ekspresi,
                "returnByValue": True,
                "awaitPromise": True,
            })
            return hasil.get("result", {}).get("result", {}).get("value")

        await kirim("Page.enable")
        await kirim("Runtime.enable")
        await kirim("Page.navigate", {"url": url})

        # Dua penantian, dan keduanya perlu.
        #
        # Yang pertama: sampai di halaman yang benar. Chrome melaporkan URL
        # tujuan di daftar target sementara dokumennya masih about:blank —
        # skrip yang dijalankan saat itu mengembalikan hasil kosong yang
        # terlihat persis seperti kegagalan tampilan.
        #
        # Yang kedua: sampai syarat pemanggil terpenuhi. Panel LYRA diisi pesan
        # WebSocket yang datang SETELAH halaman dimuat, jadi `tunggu` bisa
        # berisi syarat seperti "#angkaCpu tidak lagi bergaris".
        sampai = (f"location.href.startsWith({url!r}) && "
                  f"document.readyState === 'complete'")
        for syarat in (sampai, tunggu):
            for _ in range(120):
                if await nilai_dari(syarat):
                    break
                await asyncio.sleep(0.25)
            else:
                raise TimeoutError(f"syarat tidak pernah terpenuhi: {syarat}")

        nilai = await nilai_dari(skrip)

        if png:
            gambar = await kirim("Page.captureScreenshot", {"format": "png"})
            Path(png).write_bytes(base64.b64decode(gambar["result"]["data"]))
        return nilai


SIAP_BAWAAN = "document.readyState === 'complete'"


def jalankan_periksa(url: str, skrip: str, keluaran_png: str | None = None,
                     tunggu: str = SIAP_BAWAAN,
                     lebar: int = LEBAR, tinggi: int = TINGGI):
    """Buka url di Chrome headless, jalankan skrip, kembalikan hasilnya.

    `tunggu` adalah ekspresi JavaScript yang harus bernilai benar sebelum
    `skrip` dijalankan — pakai untuk menunggu data WebSocket sampai, bukan
    sekadar halaman selesai dimuat.
    """
    port = 9222
    proc = subprocess.Popen(
        [cari_chrome(), "--headless=new", f"--remote-debugging-port={port}",
         "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         f"--window-size={lebar},{tinggi}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                ws_url = _alamat_ws(port)
                break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Chrome tidak pernah siap")
        return asyncio.run(_bicara(ws_url, url, skrip, keluaran_png, tunggu))
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8766/"
    skrip = sys.argv[2] if len(sys.argv) > 2 else "document.title"
    # PowerShell membuang argumen $null saat memanggil program biasa, sehingga
    # argumen sesudahnya bergeser satu dan ekspresi `tunggu` mendarat di slot
    # png — lalu gagal sebagai nama berkas. Pakai "" atau "-" untuk melewati.
    png = sys.argv[3] if len(sys.argv) > 3 else ""
    png = png if png not in ("", "-") else None
    tunggu = sys.argv[4] if len(sys.argv) > 4 else SIAP_BAWAAN
    lebar = int(sys.argv[5]) if len(sys.argv) > 5 else LEBAR
    tinggi = int(sys.argv[6]) if len(sys.argv) > 6 else TINGGI
    print(repr(jalankan_periksa(url, skrip, png, tunggu, lebar, tinggi)))

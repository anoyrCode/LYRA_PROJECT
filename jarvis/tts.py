"""Mengubah teks jadi suara memakai edge-tts.

Gratis, memakai suara neural Microsoft, dan pemrosesannya tidak di mesin ini
sehingga tidak membebani CPU — penting di mesin sasaran yang RAM-nya 7,3 GB.

Modul ini hanya menghasilkan audio; yang memutarnya adalah browser. Pemutar
lewat PowerShell sempat dipakai dan terbukti tidak andal: MediaPlayer Windows
gagal membaca durasi MP3-nya dan melapor "selesai" tanpa mengeluarkan bunyi.
Chrome sudah terbuka sebagai antarmuka, dan ia memutar MP3 dengan benar.
"""
from __future__ import annotations

import base64

import edge_tts


async def jadikan_audio(teks: str, suara: str) -> bytes:
    """Hasilkan audio MP3 dari teks."""
    teks = (teks or "").strip()
    if not teks:
        return b""
    komunikasi = edge_tts.Communicate(teks, suara)
    data = bytearray()
    async for bagian in komunikasi.stream():
        if bagian["type"] == "audio":
            data.extend(bagian["data"])
    return bytes(data)


async def jadikan_data_uri(teks: str, suara: str) -> str:
    """Hasilkan audio siap dimainkan browser. Kosong kalau tidak ada teks."""
    data = await jadikan_audio(teks, suara)
    if not data:
        return ""
    return "data:audio/mpeg;base64," + base64.b64encode(data).decode("ascii")

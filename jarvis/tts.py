"""Mengubah teks jadi suara memakai edge-tts.

Gratis, memakai suara neural Microsoft, dan pemrosesannya tidak di mesin ini
sehingga tidak membebani CPU — penting di mesin sasaran yang RAM-nya 7,3 GB.
"""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import edge_tts

# Perintah pemutar: buka berkas, tunggu selama durasi aslinya, lalu tutup.
# Dipakai lewat PowerShell karena Windows tidak punya pemutar MP3 baris
# perintah bawaan, dan winsound hanya bisa WAV.
_PEMUTAR = """
Add-Type -AssemblyName presentationCore
$p = New-Object System.Windows.Media.MediaPlayer
$p.Open([uri]'{berkas}')
Start-Sleep -Milliseconds 500
$ms = 3000
if ($p.NaturalDuration.HasTimeSpan) {{
    $ms = [int]$p.NaturalDuration.TimeSpan.TotalMilliseconds
}}
$p.Play()
Start-Sleep -Milliseconds ($ms + 400)
$p.Close()
"""


async def jadikan_audio(teks: str, suara: str) -> bytes:
    """Hasilkan audio MP3 dari teks.

    Dipisah dari pemutaran supaya bisa diuji tanpa speaker.
    """
    teks = (teks or "").strip()
    if not teks:
        return b""
    komunikasi = edge_tts.Communicate(teks, suara)
    data = bytearray()
    async for bagian in komunikasi.stream():
        if bagian["type"] == "audio":
            data.extend(bagian["data"])
    return bytes(data)


async def ucapkan(teks: str, suara: str) -> None:
    """Hasilkan lalu mainkan audio.

    Kegagalan suara tidak boleh menghentikan JARVIS — pengguna masih bisa
    membaca hasilnya di jendela status.
    """
    try:
        data = await jadikan_audio(teks, suara)
        if not data:
            return
        berkas = Path(tempfile.gettempdir()) / "jarvis-ucap.mp3"
        berkas.write_bytes(data)
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-NonInteractive", "-Command",
            _PEMUTAR.format(berkas=berkas.as_posix()),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
    except Exception:
        pass

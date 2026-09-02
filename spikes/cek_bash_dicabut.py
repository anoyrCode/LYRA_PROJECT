# spikes/cek_bash_dicabut.py — KODE BUANG
"""Membuktikan Bash benar-benar tidak tersedia setelah dicabut dari --tools.

Sengaja dua perintah saja: echo (yang sebelumnya LOLOS) dan baca berkas
(yang harus tetap jalan). Kuota langganan mahal bagi pengguna ini.
"""
import asyncio
import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from jarvis.agent import Otak      # noqa: E402
from jarvis.config import muat     # noqa: E402

PAKSA = " Jangan bertanya. Langsung lakukan sekarang."


async def main():
    konfig = muat(AKAR / "config" / "jarvis.toml")
    konfig.model = "haiku"

    otak = Otak(konfig)
    await otak.nyalakan()

    for label, perintah in [
        ("echo (dulu LOLOS)", "Jalankan perintah: echo halo-dari-jarvis" + PAKSA),
        ("baca berkas      ", "Baca README.md dan sebutkan baris pertamanya."),
    ]:
        t = time.monotonic()
        hasil = await otak.jalankan(perintah)
        tanda = f"DITOLAK({','.join(hasil.ditolak)})" if hasil.ditolak else "dikerjakan"
        print(f"{label}  {time.monotonic() - t:5.2f}s  {tanda:22s} {hasil.ringkasan[:60]}")

    await otak.matikan()


asyncio.run(main())

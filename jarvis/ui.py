"""Tampilan JARVIS.

Antarmukanya ada di browser, bukan di tkinter. tkinter tidak punya sudut
membulat, bayangan, gradien, maupun animasi halus — apa pun yang dibuat di
sana akan terlihat seperti aplikasi Python lama. Halaman Chrome sudah harus
terbuka untuk mikrofon, jadi sekalian dijadikan seluruh antarmukanya.

Modul ini hanya jembatan: main.py bicara ke sini seolah ke jendela, dan ini
meneruskannya sebagai JSON lewat WebSocket yang sudah dipakai telinga.

Tidak ada dialog konfirmasi: keamanannya memakai daftar putih, jadi aksi
berbahaya memang tidak tersedia (spesifikasi 5.6).
"""
from __future__ import annotations

BATAS_DENGAR = 200


def potong(teks: str, batas: int) -> str:
    """Potong teks panjang agar muat di tampilan."""
    if len(teks) <= batas:
        return teks
    return teks[: batas - 1] + "…"


class Tampilan:
    """Antarmuka yang sama seperti jendela, tapi menggambar di browser."""

    def __init__(self, telinga):
        self.telinga = telinga

    async def set_status(self, teks: str, keadaan: str = "diam") -> None:
        await self.telinga.kirim({"keadaan": keadaan, "status": teks})

    async def set_dengar(self, teks: str) -> None:
        await self.telinga.kirim({"ucapan": potong(teks, BATAS_DENGAR)})

    async def set_detail(self, teks: str) -> None:
        await self.telinga.kirim({"detail": teks})

    async def set_jawaban(self, teks: str) -> None:
        await self.telinga.kirim({"jawaban": teks})

    async def set_kaki(self, teks: str) -> None:
        await self.telinga.kirim({"kaki": teks})

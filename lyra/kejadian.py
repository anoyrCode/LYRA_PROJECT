"""Catatan kejadian LYRA selama satu sesi.

Panel "Aktivitas Terakhir" dan "Notifikasi" di mockup adalah dua tapisan dari
daftar yang sama, bukan dua sumber data.

Tidak disimpan ke berkas dengan sengaja: ini aktivitas sesi, hilang saat LYRA
mati, dan itu benar. Menyimpannya berarti berkas baru, rotasi, dan pertanyaan
retensi — semuanya untuk data yang tidak berguna besok pagi. Yang memang perlu
bertahan sudah masuk `logs/` lewat `_catat()` di main.py.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime

TINGKAT = ("info", "sukses", "peringatan")

# Hanya dua ini yang naik ke panel Notifikasi. "info" adalah denyut biasa
# LYRA — perintah didengar, jawaban selesai — dan tidak butuh perhatian.
_PENTING = ("sukses", "peringatan")


@dataclass
class Kejadian:
    waktu: datetime
    tingkat: str
    teks: str


class Catatan:
    def __init__(self, batas: int = 50):
        self._isi: deque[Kejadian] = deque(maxlen=batas)
        self.belum_dibaca = 0

    def tambah(self, tingkat: str, teks: str,
               waktu: datetime | None = None) -> None:
        if tingkat not in TINGKAT:
            raise ValueError(f"tingkat tak dikenal: {tingkat!r}")
        self._isi.append(Kejadian(waktu or datetime.now(), tingkat, teks))
        if tingkat in _PENTING:
            # Hitungan ini soal apa yang belum DILIHAT pengguna, bukan soal
            # apa yang masih muat di daftar. Karena itu ia tidak ikut
            # berkurang saat baris terlama terdorong keluar — kalau ikut,
            # notifikasi bisa hilang tanpa pernah terlihat.
            self.belum_dibaca += 1

    def semua(self) -> list[Kejadian]:
        """Terbaru di atas — arah baca panel."""
        return list(reversed(self._isi))

    def notifikasi(self) -> list[Kejadian]:
        return [k for k in self.semua() if k.tingkat in _PENTING]

    def tandai_dibaca(self) -> None:
        self.belum_dibaca = 0

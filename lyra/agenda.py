"""Membaca daftar agenda dari vault Obsidian.

Kembaran tugas.py. Berkasnya ditulis catat.py lewat perintah suara — modul
ini murni membaca dan mengurai.

Berbeda dari Tugas yang terikat project (`<vault>/Tugas/<project>.md`),
agenda milik pengguna dan bukan milik project: satu berkas
`<vault>/Agenda.md`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# "- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet"
#      tanggal    jam    kurung opsional      judul          tempat opsional
_BARIS = re.compile(
    r"^-\s+(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*"
    r"(?:\(([^)]*)\)\s*)?"
    r"(.+)$"
)

# Isi kurung: "meeting", "meeting, 35m", atau "35m".
_KURUNG = re.compile(r"^\s*([a-z]+)?\s*(?:,\s*)?(?:(\d+)m)?\s*$", re.IGNORECASE)

# Pemisah judul dan tempat. Em dash lebih dulu: " - " juga muncul di dalam
# judul biasa, jadi ia pilihan terakhir.
_PEMISAH = ("—", " – ", " - ")


@dataclass
class Agenda:
    mulai: datetime
    kategori: str | None
    durasi_menit: int | None
    judul: str
    tempat: str | None


def path_berkas_agenda(vault: Path) -> Path:
    """Satu sumber kebenaran untuk lokasi berkas agenda.

    Dipakai ulang catat.py saat menulis — jangan menyusun path ini di tempat
    lain.
    """
    return Path(vault) / "Agenda.md"


def urai(isi: str) -> list[Agenda]:
    """Ubah isi markdown jadi daftar Agenda, terurut menurut waktu.

    Baris yang tidak cocok pola atau tanggalnya tidak masuk akal dilewati
    diam-diam. Vault ini milik pengguna dan boleh berisi judul serta catatan
    bebas; satu baris rusak tidak boleh meledakkan pembacaan seluruh berkas.
    """
    hasil: list[Agenda] = []
    for baris in isi.splitlines():
        cocok = _BARIS.match(baris.strip())
        if not cocok:
            continue
        tanggal, jam, kurung, sisa = cocok.groups()

        try:
            mulai = datetime.strptime(f"{tanggal} {jam}", "%Y-%m-%d %H:%M")
        except ValueError:
            continue

        kategori = durasi = None
        if kurung is not None:
            k = _KURUNG.match(kurung)
            if k:
                kategori = k.group(1).lower() if k.group(1) else None
                durasi = int(k.group(2)) if k.group(2) else None

        judul, tempat = sisa.strip(), None
        for pemisah in _PEMISAH:
            if pemisah in judul:
                judul, tempat = judul.split(pemisah, 1)
                judul, tempat = judul.strip(), tempat.strip()
                break

        hasil.append(Agenda(mulai, kategori, durasi, judul, tempat))
    return sorted(hasil, key=lambda a: a.mulai)


def baca_agenda(vault: Path | None) -> list[Agenda]:
    """Kosong kalau fitur mati atau berkasnya belum ada — dua-duanya bukan
    error."""
    if vault is None:
        return []
    berkas = path_berkas_agenda(vault)
    if not berkas.is_file():
        return []
    return urai(berkas.read_text(encoding="utf-8"))


def berikutnya(daftar: list[Agenda], sekarang: datetime) -> Agenda | None:
    """Agenda terdekat yang belum lewat. Daftarnya sudah terurut."""
    for a in daftar:
        if a.mulai > sekarang:
            return a
    return None

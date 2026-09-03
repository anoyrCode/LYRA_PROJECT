"""Membaca dan mengurai daftar tugas coding project aktif dari vault Obsidian.

Berkasnya ditulis Claude Code lewat perintah suara biasa (lihat agent.py),
bukan modul ini — modul ini murni membaca dan menampilkan.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

# Baris checklist markdown: "- [ ] sisanya" atau "- [x] sisanya".
_BARIS = re.compile(r"^- \[([ xX])\]\s*(.*)$")

# Isi kurung opsional di depan teks tugas: "(prioritas)" atau
# "(prioritas, tenggat)". Tenggat sendirian tanpa prioritas TIDAK cocok pola
# ini dengan sengaja — turun ke fallback di urai().
_META = re.compile(
    r"^\((tinggi|sedang|rendah)(?:,\s*(\d{4}-\d{2}-\d{2}))?\)\s*(.*)$",
    re.IGNORECASE,
)


@dataclass
class Tugas:
    teks: str
    selesai: bool
    prioritas: str | None
    tenggat: date | None
    terlambat: bool


def path_berkas_tugas(proyek: Path, vault: Path) -> Path:
    """Satu sumber kebenaran untuk lokasi berkas tugas satu project.

    Dipakai ulang oleh permissions.py (izin) dan agent.py (system prompt) —
    jangan menyusun path ini di tempat lain.
    """
    return Path(vault) / "Tugas" / f"{Path(proyek).name}.md"


def urai(isi: str, hari_ini: date) -> list[Tugas]:
    """Ubah isi berkas markdown jadi daftar Tugas.

    `hari_ini` sengaja jadi parameter, bukan date.today() di dalam sini,
    supaya deteksi terlambat bisa diuji tanpa hasilnya berubah dari hari
    ke hari.
    """
    hasil: list[Tugas] = []
    for baris in isi.splitlines():
        cocok = _BARIS.match(baris)
        if not cocok:
            continue

        selesai = cocok.group(1).lower() == "x"
        sisa = cocok.group(2)

        prioritas: str | None = None
        tenggat: date | None = None
        meta = _META.match(sisa)
        if meta:
            prioritas = meta.group(1).lower()
            if meta.group(2):
                try:
                    tenggat = date.fromisoformat(meta.group(2))
                except ValueError:
                    tenggat = None
            teks = meta.group(3)
        else:
            teks = sisa

        terlambat = tenggat is not None and tenggat < hari_ini and not selesai
        hasil.append(Tugas(teks=teks, selesai=selesai, prioritas=prioritas,
                           tenggat=tenggat, terlambat=terlambat))
    return hasil


def baca_tugas(proyek: Path, vault: Path | None,
               hari_ini: date | None = None) -> list[Tugas]:
    """Baca daftar tugas project aktif. Kosong kalau fitur mati atau
    berkasnya belum ada — dua-duanya bukan error."""
    if vault is None:
        return []
    berkas = path_berkas_tugas(proyek, vault)
    if not berkas.is_file():
        return []
    isi = berkas.read_text(encoding="utf-8")
    return urai(isi, hari_ini or date.today())

"""Menyusun daftar tool yang boleh dipakai lewat suara.

Model keamanannya adalah daftar putih, bukan gerbang tanya-jawab. Pengujian
2026-09-02 membuktikan CLI menolak aksi tanpa izin alih-alih menanyakannya
(lihat spikes/HASIL.md), jadi tidak ada tombol "izinkan" yang bisa dibangun.

Bash sengaja TIDAK ADA di sini. Pengujian membuktikan pola Bash(...) tidak
menahan apa pun yang bisa JARVIS jamin: `echo` tetap jalan meski tidak ada di
daftar, karena yang menentukan adalah penilaian risiko bawaan Claude Code.
Batas yang tidak bisa kita jamin bukan batas. Dengan Bash dicabut dari
--tools, agent secara harfiah tidak punya cara menjalankan perintah shell —
dan itu bisa dibuktikan.

Konsekuensinya jujur: menjalankan test atau git lewat suara tidak tersedia di
v1. Pengguna mengetiknya sendiri di terminal.
"""
from __future__ import annotations

from pathlib import Path

# Tool baca — tidak bisa merusak apa pun.
TOOL_BACA = ["Read", "Grep", "Glob", "NotebookRead"]

# Diucapkan saat agent menabrak batas, supaya pengguna tahu kenapa gagal
# alih-alih mengira JARVIS rusak.
PENOLAKAN_RAMAH = {
    "Bash": "Saya tidak bisa menjalankan perintah lewat suara. Silakan ketik sendiri di terminal.",
    "Write": "Saya cuma boleh menulis di dalam folder proyek yang aktif.",
    "Edit": "Saya cuma boleh mengubah berkas di dalam folder proyek yang aktif.",
    "WebFetch": "Akses jaringan tidak diizinkan lewat suara.",
    "WebSearch": "Pencarian web tidak diizinkan lewat suara.",
}


def daftar_tool(proyek: Path) -> list[str]:
    """Susun nilai untuk --allowedTools, dibatasi ke folder proyek aktif."""
    akar = Path(proyek).as_posix()
    daftar = list(TOOL_BACA)
    # Bentuk berkurung membatasi path; bentuk polos ("Edit") akan
    # mengizinkan penulisan di mana saja — jangan pernah dipakai.
    # Batasan path ini TERBUKTI bekerja: penulisan di luar proyek ditolak.
    daftar.append(f"Edit({akar}/**)")
    daftar.append(f"Write({akar}/**)")
    return daftar

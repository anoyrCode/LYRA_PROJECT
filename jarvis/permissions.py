"""Menyusun daftar tool yang boleh dipakai lewat suara.

Model keamanannya adalah daftar putih, bukan gerbang tanya-jawab. Pengujian
2026-09-02 membuktikan CLI menolak aksi tanpa izin alih-alih menanyakannya
(lihat spikes/HASIL.md), jadi tidak ada tombol "izinkan" yang bisa dibangun.

Apa pun yang tidak ada di daftar ini mustahil dilakukan lewat suara. Itu
disengaja: perintah suara yang salah dengar tidak boleh merusak apa pun.
"""
from __future__ import annotations

from pathlib import Path

# Tool baca — tidak bisa merusak apa pun.
TOOL_BACA = ["Read", "Grep", "Glob", "NotebookRead"]

# Perintah shell yang aman dijalankan lewat suara. Sengaja sempit: menambah
# satu pola di sini menambah permukaan serangan salah-dengar.
BASH_AMAN = [
    "git status", "git diff", "git log", "git branch", "git show",
    "npm run", "pnpm run", "yarn run",
    "pytest", "python -m pytest",
    "ls", "dir", "cat", "type",
    "node --version", "python --version",
]

# Diucapkan saat agent menabrak batas, supaya pengguna tahu kenapa gagal
# alih-alih mengira JARVIS rusak.
PENOLAKAN_RAMAH = {
    "Bash": "Perintah itu tidak boleh dijalankan lewat suara. Silakan ketik sendiri.",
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
    daftar.append(f"Edit({akar}/**)")
    daftar.append(f"Write({akar}/**)")
    daftar.extend(f"Bash({perintah}:*)" for perintah in BASH_AMAN)
    return daftar

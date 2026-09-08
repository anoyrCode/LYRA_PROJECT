"""Satu-satunya kode di LYRA yang menjalankan proses di komputer pengguna.

KENAPA ADA: perintah suara "buka chrome" mustahil lewat Claude Code. Akses
tulis dan Bash dicabut 2026-09-03, dan penyelidikan 2026-09-08 membuktikan
gerbang izinnya memang tidak bisa dipercaya — hook PreToolUse tidak terpanggil
di satu pun konfigurasi yang diuji (lihat spikes/HASIL.md).

Jalan keluarnya memisahkan mengerti dari menjalankan, persis seperti catat.py.
Claude MENGUSULKAN lewat penanda "[BUKA ...]" — teks biasa, bukan pemanggilan
tool — dan modul ini yang memutuskan apakah usulan itu dijalankan.

Model boleh mengusulkan apa saja, termasuk yang mengada-ada. Semua pemeriksaan
di sini menganggap masukannya tidak tepercaya.
"""
from __future__ import annotations

import re

# "[BUKA chrome]" atau "[BUKA https://youtube.com]"
#
# IGNORECASE dengan sengaja, alasannya sama dengan catat.py: penanda yang
# tidak dikenali berarti permintaan pengguna hilang diam-diam, sementara ia
# sudah terlanjur mendengar jawaban bahwa aplikasinya dibuka.
#
# `\b(.*)` bukan `\s+(.+)`: bentuk kedua tidak cocok dengan "[BUKA]" kosong,
# jadi baris itu lolos ke teks bersih dan penandanya ikut terucap.
_PENANDA = re.compile(r"^\[BUKA\b(.*)\]\s*$", re.IGNORECASE)


def pisahkan(jawaban: str) -> tuple[str, list[str]]:
    """Pisahkan penanda [BUKA ...] dari teks jawaban.

    Teks bersihnya yang diucapkan dan ditampilkan; penandanya tidak boleh
    ikut terucap — TTS akan membacakan "kurung siku BUKA chrome" dengan suara
    keras.
    """
    baris_bersih: list[str] = []
    sasaran: list[str] = []

    for baris in jawaban.splitlines():
        cocok = _PENANDA.match(baris.strip())
        if not cocok:
            baris_bersih.append(baris)
            continue
        isi = cocok.group(1).strip()
        if isi:
            sasaran.append(isi)

    return "\n".join(baris_bersih).strip(), sasaran

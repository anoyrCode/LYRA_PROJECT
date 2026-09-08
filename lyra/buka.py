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
import shutil
import subprocess
import webbrowser
from urllib.parse import urlparse

# "[BUKA chrome]" atau "[BUKA https://youtube.com]"
#
# IGNORECASE dengan sengaja, alasannya sama dengan catat.py: penanda yang
# tidak dikenali berarti permintaan pengguna hilang diam-diam, sementara ia
# sudah terlanjur mendengar jawaban bahwa aplikasinya dibuka.
#
# `\b(.*)` bukan `\s+(.+)`: bentuk kedua tidak cocok dengan "[BUKA]" kosong,
# jadi baris itu lolos ke teks bersih dan penandanya ikut terucap.
_PENANDA = re.compile(r"^\[BUKA\b(.*)\]\s*$", re.IGNORECASE)

# Hanya dua skema ini yang boleh diserahkan ke browser. Menolak file: dan
# javascript: menutup jalan memutar untuk membuka berkas lokal atau
# menjalankan skrip lewat penanda yang kelihatannya cuma URL.
_SKEMA_BOLEH = ("http", "https")


class Ditolak(Exception):
    """Usulan yang tidak boleh dijalankan."""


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


def jalankan(sasaran: str, aplikasi: dict[str, str]) -> str:
    """Buka satu sasaran: URL di browser, atau aplikasi dari daftar pengguna.

    Mengembalikan keterangan singkat untuk ditampilkan. Melempar Ditolak
    untuk apa pun yang tidak lolos pemeriksaan — tidak pernah menebak
    maksudnya.
    """
    sasaran = (sasaran or "").strip()
    if not sasaran:
        raise Ditolak("sasaran kosong")
    if "\n" in sasaran or "\r" in sasaran:
        raise Ditolak("satu penanda hanya boleh membuka satu sasaran")

    # "://" yang menentukan ini URL, bukan sekadar ada titik dua. Dengan
    # begitu "javascript:alert(1)" dan "data:text/html,..." jatuh ke jalur
    # nama aplikasi, lalu ditolak karena tidak ada di daftar.
    if "://" in sasaran:
        skema = urlparse(sasaran).scheme.lower()
        if skema not in _SKEMA_BOLEH:
            raise Ditolak(f"skema URL tidak diizinkan: {skema!r}")
        webbrowser.open(sasaran)
        return sasaran

    # Nama dicocokkan tanpa peduli huruf besar-kecil: yang menulis daftarnya
    # pengguna, yang menyebut namanya model, dan keduanya tidak akan selalu
    # sepakat soal kapital.
    daftar = {n.lower(): p for n, p in (aplikasi or {}).items()}
    path = daftar.get(sasaran.lower())
    if path is None:
        raise Ditolak(f"aplikasi tidak ada di daftar: {sasaran!r}")

    # which() WAJIB, bukan kenyamanan. Di Windows subprocess tidak bisa
    # memanggil nama yang sebenarnya berkas .cmd/.bat — gagal dengan
    # FileNotFoundError. Persis masalah yang sudah pernah kena untuk `claude`
    # dan dipecahkan cari_claude() di agent.py. `code` (VS Code) adalah
    # contoh nyata yang akan kena: ia code.cmd.
    exe = shutil.which(path)
    if not exe:
        raise Ditolak(f"aplikasi tidak terpasang atau path salah: {path!r}")

    # Daftar argumen, TIDAK PERNAH shell=True. Karena path-nya datang dari
    # config pengguna (bukan dari model) dan argumennya daftar, tidak ada
    # jalur injeksi shell sama sekali.
    subprocess.Popen([exe])
    return sasaran

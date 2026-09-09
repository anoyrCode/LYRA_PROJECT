"""Satu-satunya kode di LYRA yang menjalankan proses di komputer pengguna.

KENAPA ADA: perintah suara "buka chrome" mustahil lewat Claude Code. Akses
tulis dan Bash dicabut 2026-09-03, dan penyelidikan 2026-09-08 membuktikan
gerbang izinnya memang tidak bisa dipercaya — hook PreToolUse tidak terpanggil
di satu pun konfigurasi yang diuji (lihat spikes/HASIL.md).

Jalan keluarnya memisahkan mengerti dari menjalankan, persis seperti catat.py.
Claude MENGUSULKAN lewat penanda "[BUKA ...]" — teks biasa, bukan pemanggilan
tool — dan modul ini yang memutuskan apakah usulan itu dijalankan.

Aplikasi dibatasi daftar putih milik pengguna, jadi model hanya bisa menyebut
KUNCI, tidak pernah path. URL tidak bisa dibatasi begitu, karena alamatnya
memang datang dari model — dan alamat bisa MEMBAWA DATA KELUAR
("https://penyerang/?data=..."). Karena itu URL selalu dikonfirmasi ke
pengguna dan tidak pernah dibuka diam-diam.

Model boleh mengusulkan apa saja, termasuk yang mengada-ada. Semua pemeriksaan
di sini menganggap masukannya tidak tepercaya.
"""
from __future__ import annotations

import asyncio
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
# TIDAK diikat ^...$ dan isinya `[^\]]*` yang tidak rakus. Bentuk terikat
# dulu membuat "Oke, [BUKA chrome] bentar ya." tidak dijalankan DAN tidak
# dibuang — lalu penandanya dibacakan keras-keras oleh TTS, persis kegagalan
# yang modul ini ada untuk mencegahnya. Yang rakus membuat dua penanda dalam
# satu baris menyatu jadi satu sasaran ngawur.
_PENANDA = re.compile(r"\[BUKA\b([^\]]*)\]", re.IGNORECASE)

# Hanya dua skema ini yang boleh diserahkan ke browser. Menolak file: dan
# javascript: menutup jalan memutar untuk membuka berkas lokal atau
# menjalankan skrip lewat penanda yang kelihatannya cuma URL.
_SKEMA_BOLEH = ("http", "https")

# Windows: jangan munculkan jendela konsol saat meluncurkan. Tanpa ini,
# "buka vscode" memunculkan jendela cmd hitam sekilas, karena `code`
# sebenarnya code.CMD. Nol di platform lain supaya tes tetap bisa jalan.
_TANPA_JENDELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Ditolak(Exception):
    """Usulan yang tidak boleh, atau tidak bisa, dijalankan."""


def pisahkan(jawaban: str) -> tuple[str, list[str]]:
    """Pisahkan penanda [BUKA ...] dari teks jawaban.

    Penanda dibuang dari mana pun ia muncul di dalam baris, bukan cuma kalau
    ia sendirian sebaris. Teks bersihnya yang diucapkan dan ditampilkan;
    penandanya tidak boleh ikut terucap — TTS akan membacakan "kurung siku
    BUKA chrome" dengan suara keras.
    """
    baris_bersih: list[str] = []
    sasaran: list[str] = []

    for baris in jawaban.splitlines():
        ditemukan: list[str] = []

        def ambil(cocok: re.Match) -> str:
            isi = cocok.group(1).strip()
            if isi:
                ditemukan.append(isi)
            return ""

        sisa = _PENANDA.sub(ambil, baris)
        sasaran.extend(ditemukan)

        if sisa == baris:                 # tidak ada penanda di baris ini
            baris_bersih.append(baris)
        elif sisa.strip():                # masih ada kalimat yang tersisa
            baris_bersih.append(sisa.strip())

    return "\n".join(baris_bersih).strip(), sasaran


def _luncurkan(exe: str) -> None:
    """Jalankan satu program. Dipanggil di thread terpisah, lihat jalankan().

    stdio diputus dan jendela konsol ditekan: tanpa itu program yang
    diluncurkan mewarisi konsol LYRA, keluarannya bercampur, dan Ctrl+C di
    jendela LYRA ikut terkirim ke sana.
    """
    subprocess.Popen(
        [exe],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=_TANPA_JENDELA,
    )


async def jalankan(sasaran: str, aplikasi: dict[str, str], tanya=None) -> str:
    """Buka satu sasaran: URL di browser, atau aplikasi dari daftar pengguna.

    `tanya` adalah coroutine `tanya(url) -> (boleh, alasan)` yang menampilkan
    dialog konfirmasi. WAJIB ada untuk URL: alamatnya sepenuhnya ditentukan
    model, jadi tanpa mata pengguna di situ tidak ada yang membatasi ke mana
    data bisa dikirim. Tidak ada cara bertanya berarti tidak dibuka.

    Mengembalikan keterangan singkat untuk ditampilkan. Melempar Ditolak
    untuk apa pun yang tidak lolos — tidak pernah menebak maksudnya.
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
        if tanya is None:
            raise Ditolak("tidak ada cara bertanya, jadi URL tidak dibuka")

        boleh, alasan = await tanya(sasaran)
        if not boleh:
            raise Ditolak(alasan)

        # open() mengembalikan False, bukan melempar, kalau tidak ada browser
        # yang bisa membukanya. Tanpa memeriksanya, LYRA melaporkan sukses
        # untuk sesuatu yang tidak pernah terbuka.
        if not await asyncio.to_thread(webbrowser.open, sasaran):
            raise Ditolak("tidak ada browser yang bisa membukanya")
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
    # contoh nyata yang akan kena: ia code.CMD.
    exe = await asyncio.to_thread(shutil.which, path)
    if not exe:
        raise Ditolak(f"aplikasi tidak terpasang atau path salah: {path!r}")

    # which() menerima lebih banyak daripada yang bisa dijalankan Popen:
    # PATHEXT memuat .vbs/.js/.msc, dan berkas .exe yang rusak juga lolos.
    # Semua itu melempar OSError. Diubah jadi Ditolak di sini supaya
    # satu_putaran() tidak mati — janji docstring-nya adalah LYRA selalu
    # kembali menunggu pemicu berikutnya, apa pun yang gagal.
    try:
        await asyncio.to_thread(_luncurkan, exe)
    except OSError as e:
        raise Ditolak(f"tidak bisa menjalankan {path!r}: {e}") from e

    return sasaran

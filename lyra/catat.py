"""Satu-satunya kode di LYRA yang menulis ke vault Obsidian.

KENAPA ADA: perintah suara "tambah agenda rapat besok jam 2" mustahil lewat
Claude Code — akses tulisnya dicabut 2026-09-03 karena hook PreToolUse
terbukti tidak dipanggil, dan mengembalikannya berarti akses tulis penuh ke
seluruh komputer tanpa dialog izin.

Jalan keluarnya memisahkan mengerti dari menulis. Claude MENGUSULKAN baris
lewat penanda "[CATAT jenis] ..." di akhir jawabannya — itu keluaran teks
biasa, bukan pemanggilan tool, jadi tidak ada tool baru dan tidak ada hook
yang perlu dipercaya. Modul ini yang memutuskan apakah usulan itu ditulis,
ke mana, dan dalam bentuk apa.

Model boleh mengusulkan apa saja, termasuk yang mengada-ada. Semua
pemeriksaan di sini menganggap masukannya tidak tepercaya.
"""
from __future__ import annotations

import re
from pathlib import Path

from lyra.agenda import path_berkas_agenda
from lyra.tugas import path_berkas_tugas

# "[CATAT agenda] - 2026-09-08 14:30 Rapat tim"
#
# IGNORECASE dengan sengaja: model tidak selalu menyalin penanda persis
# seperti yang diajarkan, dan penanda yang tidak dikenali berarti permintaan
# "catat ini" hilang tanpa tersimpan — sementara penggunanya sudah terlanjur
# mendengar jawaban bahwa sudah dicatat.
_PENANDA = re.compile(r"^\[CATAT\s+(\w+)\]\s*(.*)$", re.IGNORECASE)

# Hanya dua jenis ini yang punya berkas tujuan. Apa pun di luar ini ditolak —
# bukan ditebak maksudnya.
_JENIS = ("tugas", "agenda")

# Apa pun yang ditulis harus berbentuk butir daftar markdown. Ini yang
# mencegah penanda dipakai menyuntikkan isi sembarangan ke catatan pengguna.
_BUTIR = re.compile(r"^- \S")


class PathDitolak(Exception):
    """Usulan yang tidak boleh ditulis."""


def pisahkan(jawaban: str) -> tuple[str, list[tuple[str, str]]]:
    """Pisahkan penanda [CATAT …] dari teks jawaban.

    Teks bersihnya yang diucapkan dan ditampilkan; penandanya tidak boleh
    ikut terucap — TTS akan membacakan "kurung siku CATAT agenda" dengan
    suara keras. Jenis yang tidak dikenal dibuang bersama barisnya.
    """
    baris_bersih: list[str] = []
    perintah: list[tuple[str, str]] = []

    for baris in jawaban.splitlines():
        cocok = _PENANDA.match(baris.strip())
        if not cocok:
            baris_bersih.append(baris)
            continue
        jenis, isi = cocok.group(1).lower(), cocok.group(2).strip()
        if jenis in _JENIS and isi:
            perintah.append((jenis, isi))

    return "\n".join(baris_bersih).strip(), perintah


def tulis(jenis: str, baris: str, proyek: Path, vault: Path | None) -> Path:
    """Tambahkan satu baris ke berkas vault yang sesuai.

    Menambah, tidak pernah menimpa berkas utuh — vault berisi catatan pribadi
    pengguna yang tidak ada hubungannya dengan LYRA.
    """
    if vault is None:
        raise PathDitolak("vault tidak diatur")
    if jenis not in _JENIS:
        raise PathDitolak(f"jenis tak dikenal: {jenis!r}")
    if "\n" in baris or "\r" in baris:
        raise PathDitolak("satu penanda hanya boleh menulis satu baris")
    if not _BUTIR.match(baris):
        raise PathDitolak(f"bukan butir daftar markdown: {baris!r}")

    # Path dihitung dari fungsi milik modul masing-masing, tidak pernah dari
    # apa pun yang datang bersama usulan.
    vault = Path(vault).resolve()
    berkas = (path_berkas_agenda(vault) if jenis == "agenda"
              else path_berkas_tugas(proyek, vault)).resolve()

    # Nama project ikut menyusun path berkas tugas, dan project aktif bisa
    # diganti pengguna. Pemeriksaan ini membuat batas vault dijaga DI SINI,
    # bukan dititipkan ke cara path_berkas_tugas() kebetulan bekerja hari ini.
    if vault not in berkas.parents:
        raise PathDitolak(f"path di luar vault: {berkas}")

    berkas.parent.mkdir(parents=True, exist_ok=True)
    lama = berkas.read_text(encoding="utf-8") if berkas.is_file() else ""
    if lama and not lama.endswith("\n"):
        lama += "\n"
    berkas.write_text(lama + baris + "\n", encoding="utf-8")
    return berkas

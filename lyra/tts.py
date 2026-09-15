"""Mengubah teks jadi suara memakai edge-tts.

Gratis, memakai suara neural Microsoft, dan pemrosesannya tidak di mesin ini
sehingga tidak membebani CPU — penting di mesin sasaran yang RAM-nya 7,3 GB.

Modul ini hanya menghasilkan audio; yang memutarnya adalah browser. Pemutar
lewat PowerShell sempat dipakai dan terbukti tidak andal: MediaPlayer Windows
gagal membaca durasi MP3-nya dan melapor "selesai" tanpa mengeluarkan bunyi.
Chrome sudah terbuka sebagai antarmuka, dan ia memutar MP3 dengan benar.

Nada dan kecepatan bisa disetel. Suara bawaan terdengar datar seperti robot;
menaikkan nada membuatnya terdengar lebih muda dan hidup.

Teks panjang dipotong dulu per kalimat (pecah_ucapan), lalu audionya dibuat
dan dikirim potongan demi potongan — lihat Tampilan.ucapkan() di ui.py.
"""
from __future__ import annotations

import base64
import re

import edge_tts

# Batas satu potongan audio, dalam huruf.
#
# Diukur 2026-09-15 dengan ja-JP-NanamiNeural: 312 huruf selesai dibuat dalam
# 3,8 detik, 1.248 huruf baru selesai setelah 18,5 detik — dan audio baru bisa
# dikirim ke browser setelah selesai. Potongan sependek ini selesai dalam
# satu-dua detik, jadi bacaan panjang mulai terdengar tak lama setelah
# jawabannya ada.
BATAS_POTONGAN = 150

# Teks sependek ini tidak dipotong sama sekali. Angkanya BATAS_RINGKASAN di
# agent.py: di mode `id` yang diucapkan selalu ringkasan sependek itu, dan
# CLAUDE.md menuntut mode `id` tidak berubah — dulu satu MP3, tetap satu MP3.
# Tanpa ini kalimat 151-200 huruf tanpa koma terbelah jadi dua audio di tengah
# kata (ditemukan tinjauan kode 2026-09-16).
BATAS_UTUH = 200

# Akhir kalimat: tanda baca Jepang dan Latin (beserta kurung atau kutip
# penutup yang menempel), baris baru, dan titik yang diikuti spasi atau akhir
# teks. Syarat titik itu karena kalimat Indonesia milik LYRA juga lewat sini —
# titik di "chrome.exe" bukan akhir kalimat.
_AKHIR_KALIMAT = re.compile(r"[。！？!?]+[」』）)]*|\.+(?=\s|$)|\n")

# Tempat memotong kalimat yang sendirian sudah melebihi batas.
_KOMA = "、,，"


async def jadikan_audio(
    teks: str, suara: str, laju: str = "+0%", nada: str = "+0Hz"
) -> bytes:
    """Hasilkan audio MP3 dari teks.

    `laju` dan `nada` memakai format edge-tts: persen untuk kecepatan
    ("+15%"), hertz untuk tinggi suara ("+55Hz").
    """
    teks = (teks or "").strip()
    if not teks:
        return b""
    komunikasi = edge_tts.Communicate(teks, suara, rate=laju, pitch=nada)
    data = bytearray()
    async for bagian in komunikasi.stream():
        if bagian["type"] == "audio":
            data.extend(bagian["data"])
    return bytes(data)


async def jadikan_data_uri(
    teks: str, suara: str, laju: str = "+0%", nada: str = "+0Hz"
) -> str:
    """Hasilkan audio siap dimainkan browser. Kosong kalau tidak ada teks."""
    data = await jadikan_audio(teks, suara, laju, nada)
    if not data:
        return ""
    return "data:audio/mpeg;base64," + base64.b64encode(data).decode("ascii")


def pecah_ucapan(teks: str, batas: int = BATAS_POTONGAN,
                 utuh: int = BATAS_UTUH) -> list[str]:
    """Pecah teks jadi potongan untuk dibuat audionya satu per satu.

    KENAPA: audio edge-tts baru bisa dikirim setelah seluruhnya jadi, jadi satu
    MP3 utuh untuk jawaban panjang berarti hening belasan detik. Dipotong,
    potongan pertama terdengar dalam satu-dua detik dan sisanya dibuat selagi
    yang pertama diputar — edge-tts membuat audio sekitar 12 kali lebih cepat
    dari lama audionya (diukur 2026-09-15).

    Teks sampai `utuh` huruf tidak dipotong sama sekali — lihat BATAS_UTUH.

    Potongan berhenti di akhir kalimat, bukan di huruf ke-N, dengan alasan
    yang sama seperti ambil_ringkasan(): suara yang putus di tengah kata
    langsung terasa rusak. Hanya kalimat yang sendirian melebihi batas yang
    dipotong — di koma, lalu di spasi, baru kalau tidak ada keduanya keras.

    Potongan yang tidak berisi satu huruf pun dibuang: edge-tts menolaknya
    dengan NoAudioReceived, dan satu potongan gagal menghentikan seluruh sisa
    bacaan. Dicoba 2026-09-16: '……。', '――', dan '」' semuanya ditolak.
    """
    teks = (teks or "").strip()
    if len(teks) <= utuh:
        return [teks] if _berhuruf(teks) else []
    potongan: list[str] = []
    kini = ""
    for kalimat in _kalimat(teks):
        for bagian in _pecah_panjang(kalimat, batas):
            if not _berhuruf(bagian):
                continue
            if kini and len(kini) + 1 + len(bagian) > batas:
                potongan.append(kini)
                kini = bagian
            else:
                kini = f"{kini} {bagian}" if kini else bagian
    if kini:
        potongan.append(kini)
    return potongan


def _berhuruf(teks: str) -> bool:
    return any(c.isalnum() for c in teks)


def _kalimat(teks: str) -> list[str]:
    """Pecah teks di akhir kalimat. Tanda bacanya ikut kalimat di depannya."""
    hasil: list[str] = []
    awal = 0
    for cocok in _AKHIR_KALIMAT.finditer(teks):
        kalimat = teks[awal:cocok.end()].strip()
        if kalimat:
            hasil.append(kalimat)
        awal = cocok.end()
    sisa = teks[awal:].strip()
    if sisa:
        hasil.append(sisa)
    return hasil


def _pecah_panjang(kalimat: str, batas: int) -> list[str]:
    """Kalimat yang sendirian melebihi batas: potong di koma, lalu di spasi
    terakhir, dan baru dipotong keras kalau tidak ada keduanya."""
    hasil: list[str] = []
    while len(kalimat) > batas:
        kepala = kalimat[:batas]
        jeda = max(kepala.rfind(k) for k in _KOMA)
        if jeda > 0:
            titik = jeda + 1
        else:
            spasi = kepala.rfind(" ")
            titik = spasi if spasi > 0 else batas
        hasil.append(kalimat[:titik].strip())
        kalimat = kalimat[titik:].strip()
    if kalimat:
        hasil.append(kalimat)
    return hasil

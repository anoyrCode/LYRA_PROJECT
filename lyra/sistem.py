"""Membaca metrik mesin untuk panel Status Sistem.

Dua baris di mockup tidak bisa dipakai apa adanya, dan keduanya diganti
sesuatu yang benar-benar terbaca:

**TEMP** — mesin sasaran tidak punya sensor suhu yang terbaca
(`MSAcpi_ThermalZoneTemperature` tidak tersedia), dan satu-satunya jalan
adalah memasang LibreHardwareMonitor sebagai aplikasi terpisah yang harus
ikut menyala. Diganti baterai.

**GPU** — tidak ada NVIDIA di mesin sasaran (kartunya AMD terintegrasi), jadi
nvidia-smi bukan pilihan. Performance counter Windows bisa membacanya, tapi
diukur 2026-09-07: 2,8 detik sekali baca untuk 482 engine, dan 1,6 detik
kalau disaring ke engine 3D saja. Biaya itu milik Get-Counter mengenumerasi
instance, bukan biaya menyalakan PowerShell (yang cuma 0,24 detik), jadi
tidak bisa ditawar. Satu baris angka yang di GPU terintegrasi hampir selalu
mendekati nol tidak sepadan dengan 16–28% satu inti. Diganti pemakaian disk,
yang psutil baca dalam hitungan mikrodetik.

Semua metrik di sini murah. Kalau suatu saat ada yang mahal ditambahkan,
ia butuh iramanya sendiri — jangan diselipkan ke pembacaan ini.
"""
from __future__ import annotations

from dataclasses import dataclass

import psutil

GIGA = 1024 ** 3

# psutil.cpu_percent() tanpa interval melaporkan pemakaian SEJAK PANGGILAN
# TERAKHIR. Panggilan pertama tidak punya pembanding dan selalu mengembalikan
# 0.0 — angka yang terlihat seperti pengukuran padahal bukan. Panggilan buang
# ini menyediakan pembandingnya saat modul dimuat, jauh sebelum pembacaan
# pertama yang benar-benar ditampilkan.
psutil.cpu_percent()


@dataclass
class Metrik:
    cpu: float | None
    ram_persen: float | None
    ram_pakai_gb: float | None
    ram_total_gb: float | None
    disk_persen: float | None
    disk_pakai_gb: float | None
    disk_total_gb: float | None
    baterai: int | None


def persen(nilai: float | None) -> str:
    """Angka jadi teks. None jadi garis, BUKAN nol — nol adalah pengukuran,
    garis adalah ketidaktahuan."""
    if nilai is None:
        return "—"
    return f"{round(nilai)}%"


def giga(nilai: float | None) -> str:
    """Ukuran jadi teks pendek untuk keterangan di bawah bar."""
    if nilai is None:
        return "—"
    return f"{nilai:.1f} GB"


def baca_metrik() -> Metrik:
    """Baca seluruh metrik. Cukup murah untuk dipanggil tiap dua detik.

    Baterai None kalau mesinnya desktop — itu bukan kegagalan, dan panel
    menampilkannya sebagai garis.
    """
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    baterai = psutil.sensors_battery()
    return Metrik(
        cpu=psutil.cpu_percent(),
        ram_persen=ram.percent,
        ram_pakai_gb=round((ram.total - ram.available) / GIGA, 1),
        ram_total_gb=round(ram.total / GIGA, 1),
        disk_persen=disk.percent,
        disk_pakai_gb=round(disk.used / GIGA, 1),
        disk_total_gb=round(disk.total / GIGA, 1),
        baterai=round(baterai.percent) if baterai else None,
    )

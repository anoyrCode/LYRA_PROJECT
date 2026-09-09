"""Mendaftar aplikasi yang terpasang di komputer, untuk disuapkan ke model.

KENAPA ADA: pengguna bertanya "di laptop saya ada Spotify nggak?" dan dijawab
"Aksi Glob tidak diizinkan". Claude Code mengurung tool berkas ke folder kerja
(`--restricted`), jadi Claude memang tidak bisa melihat apa pun di luar
proyek — dan pengguna memilih untuk TIDAK melebarkan batas itu dengan
`--add-dir` (2026-09-09).

Jalan keluarnya sama seperti tugas dan agenda: LYRA yang membaca, lalu
menyisipkan hasilnya ke perintah sebagai blok `<data-lyra>`. Claude tidak
pernah menyentuh apa pun di luar proyek, aksesnya tidak melebar sedikit pun.

`shutil.which()` SENGAJA TIDAK DIPAKAI. Ia hanya melihat PATH, dan diukur
2026-09-09 di mesin sasaran: dari lima aplikasi yang dicoba hanya `code` yang
ketemu — Chrome pun tidak, padahal jelas terpasang. Dua sumber di bawah ini
yang benar-benar mewakili "terpasang".
"""
from __future__ import annotations

import os
import winreg
from pathlib import Path

# Tiga tempat Windows mencatat program yang bisa dicopot. WOW6432Node untuk
# program 32-bit di Windows 64-bit; tanpa itu separuh daftar hilang.
_KUNCI_UNINSTALL = (
    (winreg.HKEY_LOCAL_MACHINE,
     r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE,
     r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_CURRENT_USER,
     r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
)


def _folder_start_menu() -> list[Path]:
    """Start Menu ada dua: milik sistem dan milik pengguna."""
    folder = []
    for kunci in ("ProgramData", "APPDATA"):
        akar = os.environ.get(kunci)
        if akar:
            folder.append(Path(akar) / "Microsoft/Windows/Start Menu/Programs")
    return folder


# Nama ini ditulis oleh PEMASANG PROGRAM, bukan oleh pengguna maupun LYRA,
# lalu ditempelkan ke dalam prompt. Karakter di bawah ini bisa menutup blok
# data lebih awal atau menyamar jadi penanda, sehingga teks pilihan pemasang
# terbaca sebagai perintah. Setiap masukan tak tepercaya lain di proyek ini
# (catat.py, buka.py) diperiksa sebelum dipakai; ini tidak boleh jadi
# pengecualian. Contoh nyata di mesin ini: "Grand Theft Auto V Enhanced [7L]".
_BERBAHAYA = str.maketrans({c: " " for c in "<>[]\r\n"})


def _bersihkan_nama(nama: str) -> str:
    return " ".join(nama.translate(_BERBAHAYA).split())


def _dari_pintasan(folder: list[Path]) -> list[str]:
    """Nama pintasan .lnk, termasuk yang ada di subfolder seperti Adobe/.

    Pintasan "Uninstall ..." dibuang: itu pencopot, bukan aplikasinya, dan
    ikut menggelembungkan jumlah yang dilaporkan ke pengguna.
    """
    nama = []
    for f in folder:
        if Path(f).is_dir():
            nama += [p.stem for p in Path(f).rglob("*.lnk")
                     if not p.stem.lower().startswith("uninstall")]
    return nama


def _dari_registry() -> list[str]:
    """DisplayName dari daftar program yang bisa dicopot.

    Entri tanpa DisplayName (kebanyakan patch dan komponen) dilewati, bukan
    ditebak namanya dari kunci registry-nya.
    """
    # KEY_WOW64_64KEY supaya daftarnya sama walau LYRA dijalankan dengan
    # Python 32-bit: tanpa itu WOW64 mengalihkan kedua kunci HKLM ke tampilan
    # 32-bit, dan semua aplikasi 64-bit hilang diam-diam.
    akses = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    nama = []
    for hive, sub in _KUNCI_UNINSTALL:
        try:
            with winreg.OpenKey(hive, sub, 0, akses) as kunci:
                jumlah = winreg.QueryInfoKey(kunci)[0]
                for i in range(jumlah):
                    try:
                        with winreg.OpenKey(kunci, winreg.EnumKey(kunci, i),
                                            0, akses) as sk:
                            nilai = winreg.QueryValueEx(sk, "DisplayName")[0]
                    except OSError:
                        continue          # entri tanpa nama, lewati saja
                    # QueryValueEx mengembalikan tipe asli registry: REG_SZ
                    # jadi str, tapi REG_MULTI_SZ jadi list dan REG_BINARY
                    # jadi bytes. Keduanya membuat set()/sorted() melempar
                    # TypeError, dan itu menjatuhkan seluruh giliran.
                    if isinstance(nilai, str):
                        nama.append(nilai)
        except OSError:
            continue                      # kunci tidak ada di Windows ini
    return nama


def daftar_terpasang(folder: list[Path] | None = None) -> list[str]:
    """Nama aplikasi terpasang, gabungan dua sumber, unik dan terurut.

    Diukur 2026-09-09 di mesin sasaran: 241 nama, 0,09 detik. Tidak disaring
    dari nama yang terlihat seperti komponen sistem — menyaringnya berisiko
    membuang justru yang sedang ditanyakan.
    """
    folder = folder if folder is not None else _folder_start_menu()
    mentah = set(_dari_pintasan(folder)) | set(_dari_registry())
    return sorted({b for b in (_bersihkan_nama(n) for n in mentah) if b})

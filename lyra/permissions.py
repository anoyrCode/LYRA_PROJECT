"""Memutuskan aksi mana yang boleh jalan langsung dan mana yang harus ditanya.

Keputusan ini milik LYRA, bukan Claude Code, dan ditegakkan lewat hook
PreToolUse. Ini memperbaiki kelemahan rancangan sebelumnya: dulu batasnya
ditentukan Claude Code, dan perintah seperti `echo` lolos tanpa bisa dicegah
(lihat spikes/HASIL.md).

Prinsipnya konservatif: apa pun yang tidak jelas aman, ditanyakan. Daftar yang
bebas sengaja sempit — menambah satu pola di situ menambah permukaan serangan
salah-dengar, dan perintah suara memang sering salah dengar.
"""
from __future__ import annotations

import enum
import re
from pathlib import Path

from lyra.tugas import path_berkas_tugas


class Keputusan(enum.Enum):
    IZINKAN = "izinkan"
    TANYA = "tanya"


# Tool yang hanya membaca — tidak bisa merusak apa pun, jadi bebas di mana pun.
TOOL_BACA = {"Read", "Grep", "Glob", "NotebookRead"}

# Tool yang menulis — bebas hanya di dalam folder proyek aktif.
TOOL_TULIS = {"Write", "Edit", "NotebookEdit", "MultiEdit"}

# Perintah shell yang tidak mengubah apa pun. Hanya awalan persis ini yang
# bebas; sisanya ditanyakan.
PERINTAH_BEBAS = (
    "git status", "git diff", "git log", "git branch", "git show",
    "git remote -v", "git stash list",
    "ls", "dir", "pwd", "cd ", "cat ", "type ",
    "pytest", "python -m pytest",
    "npm run", "pnpm run", "yarn run",
    "node --version", "npm --version", "python --version", "git --version",
)

# Pemisah perintah: kalau ada, tiap bagian diperiksa sendiri-sendiri supaya
# "git status && rm -rf build" tidak lolos hanya karena diawali git status.
#
# `&` tunggal dan baris baru ikut di sini. Keduanya pernah lolos: di cmd
# Windows `a & b` menjalankan keduanya berurutan, di bash ia melatarbelakangkan
# yang pertama lalu tetap menjalankan yang kedua — dan baris baru memisahkan
# dua perintah utuh. "git status & rm -rf build" dulu dibaca sebagai satu
# bagian yang diawali "git status", lalu diizinkan.
_PEMISAH = re.compile(r"&&|\|\||[;|&\n\r]")

# Bentuk yang membuat isi perintah tidak bisa dinilai dari awalan kalimatnya:
#
#   $( ) dan backtick  menjalankan perintah lain LEBIH DULU, jadi "ls $(rm -rf
#                      build)" menghapus folder walau kalimatnya diawali "ls".
#   ${ }               bisa dipakai menyamarkan perintah lewat pengembangan.
#   > < >>             mengalihkan keluaran: "ls > penting.txt" menimpa berkas
#                      itu, dan "cat kunci.txt > //server/x" mengirim isinya
#                      keluar — padahal ls dan cat sendiri tidak merusak.
#
# Yang menentukan bahaya di sini bukan nama perintahnya, melainkan tanda ini.
# Karena itu kehadirannya saja sudah cukup untuk bertanya.
_TAK_BISA_DINILAI = re.compile(r"\$\(|\$\{|`|>|<")


def _di_dalam(path_teks: str, proyek: Path) -> bool:
    """True kalau path berada di dalam folder proyek aktif."""
    # Path relatif digabung ke folder proyek, jadi karakter aneh bisa lolos
    # dianggap "di dalam". Tolak lebih dulu apa pun yang mencurigakan.
    if "\x00" in path_teks or not path_teks.strip():
        return False
    try:
        sasaran = Path(path_teks)
        if not sasaran.is_absolute():
            sasaran = proyek / sasaran
        return sasaran.resolve().is_relative_to(Path(proyek).resolve())
    except (OSError, ValueError):
        return False          # tidak bisa diurai = jangan dianggap aman


def _tugas_diizinkan(path_teks: str, vault: Path | None, proyek: Path) -> bool:
    """True HANYA kalau path itu persis berkas tugas project aktif.

    Bukan "di dalam vault manapun" — vault berisi catatan pribadi pengguna
    yang lain, itu tetap harus ditanyakan seperti biasa. Hanya SATU berkas
    spesifik ini yang bebas, mengikuti prinsip yang sudah ada di modul ini:
    daftar bebas sengaja sempit.
    """
    if vault is None:
        return False
    try:
        sasaran = Path(path_teks)
        if not sasaran.is_absolute():
            return False   # Claude selalu diberi path absolut, lihat agent.py
        return sasaran.resolve() == path_berkas_tugas(proyek, vault).resolve()
    except (OSError, ValueError):
        return False


def _awalan_utuh(perintah: str, pola: str) -> bool:
    """True kalau `pola` adalah kata awal yang utuh, bukan sekadar huruf awal.

    Pencocokan awalan polos membuat `ls` di daftar bebas ikut membebaskan
    `lsof`, `pytest` membebaskan `pytest-watch`, dan `dir` membebaskan `dirb`.
    Semuanya perintah lain yang kebetulan berhuruf awal sama.
    """
    if not perintah.startswith(pola):
        return False
    if pola.endswith(" "):        # pola seperti "cat " sudah pasti kata utuh
        return True
    sisa = perintah[len(pola):]
    return sisa == "" or sisa[0] in " \t"


def _bagian_bebas(bagian: str) -> bool:
    b = bagian.strip().lower()
    if not b or _TAK_BISA_DINILAI.search(b):
        return False
    return any(_awalan_utuh(b, pola) for pola in PERINTAH_BEBAS)


def periksa(tool: str, args: dict, proyek: Path,
           vault: Path | None = None) -> Keputusan:
    if tool in TOOL_BACA:
        return Keputusan.IZINKAN

    if tool in TOOL_TULIS:
        path_teks = args.get("file_path") or args.get("path") or ""
        if path_teks and _di_dalam(path_teks, proyek):
            return Keputusan.IZINKAN
        if path_teks and _tugas_diizinkan(path_teks, vault, proyek):
            return Keputusan.IZINKAN
        return Keputusan.TANYA

    if tool == "Bash":
        perintah = str(args.get("command", ""))
        bagian = [b for b in _PEMISAH.split(perintah) if b.strip()]
        if bagian and all(_bagian_bebas(b) for b in bagian):
            return Keputusan.IZINKAN
        return Keputusan.TANYA

    # Apa pun yang tidak dikenal — termasuk WebFetch, WebSearch, Task —
    # ditanyakan.
    return Keputusan.TANYA


def jelaskan(tool: str, args: dict) -> str:
    """Susun keterangan singkat untuk dialog. Perintah ditampilkan persis."""
    if tool == "Bash":
        return str(args.get("command") or "(perintah tidak diketahui)")
    berkas = args.get("file_path") or args.get("path")
    if berkas:
        return str(berkas)
    tombol = args.get("tombol")
    if tombol:
        # Keduanya, bukan salah satu: teks tombol menjawab "apa yang terjadi",
        # alamat menjawab "di mana". Rem klik tidak berguna tanpa dua-duanya —
        # tombol "Bayar" di situs yang benar dan di situs tiruan terlihat sama.
        # Diperiksa sebelum cabang url di bawah, yang akan membuang tombolnya.
        return f'Klik "{tombol}" di {args.get("url") or "halaman ini"}'
    url = args.get("url")
    if url:
        return str(url)
    return str(args) if args else f"(tool {tool})"

from pathlib import Path

import pytest

from jarvis.agent import TOOL_DIPAKAI
from jarvis.permissions import Keputusan, jelaskan, periksa

PROYEK = Path("C:/Users/ASUS/JARVIS")


# ---------- yang boleh jalan tanpa bertanya ----------

@pytest.mark.parametrize("tool,args", [
    ("Read", {"file_path": "C:/Users/ASUS/JARVIS/main.py"}),
    ("Read", {"file_path": "C:/Users/ASUS/Documents/catatan.txt"}),  # di luar proyek
    ("Read", {"file_path": "D:/arsip/laporan.pdf"}),                 # drive lain
    ("Grep", {"pattern": "def "}),
    ("Glob", {"pattern": "**/*.py"}),
])
def test_membaca_bebas_di_mana_pun(tool, args):
    assert periksa(tool, args, PROYEK) is Keputusan.IZINKAN


@pytest.mark.parametrize("berkas", [
    "C:/Users/ASUS/JARVIS/jarvis/ui.py",
    "C:/Users/ASUS/JARVIS/sub/folder/baru.txt",
    "catatan.md",                                    # relatif = dalam proyek
])
def test_menulis_di_dalam_proyek_bebas(berkas):
    assert periksa("Write", {"file_path": berkas}, PROYEK) is Keputusan.IZINKAN
    assert periksa("Edit", {"file_path": berkas}, PROYEK) is Keputusan.IZINKAN


@pytest.mark.parametrize("perintah", [
    "git status", "git diff", "git log --oneline", "git branch",
    "ls -la", "dir", "pytest -q", "npm run build",
    "node --version", "python --version",
])
def test_perintah_tidak_merusak_bebas(perintah):
    assert periksa("Bash", {"command": perintah}, PROYEK) is Keputusan.IZINKAN


# ---------- yang harus ditanyakan ----------

@pytest.mark.parametrize("berkas", [
    "C:/Users/ASUS/Documents/punya-orang.txt",
    "C:/Windows/System32/penting.dll",
    "C:/Users/ASUS/.claude/settings.json",
])
def test_menulis_di_luar_proyek_ditanya(berkas):
    assert periksa("Write", {"file_path": berkas}, PROYEK) is Keputusan.TANYA
    assert periksa("Edit", {"file_path": berkas}, PROYEK) is Keputusan.TANYA


@pytest.mark.parametrize("perintah", [
    "rm -rf build",
    "del catatan.txt",
    "Remove-Item -Recurse data",
    "git push origin main",
    "git reset --hard HEAD~1",
    "git clean -fd",
    "npm install lodash",
    "pip install requests",
    "curl -X POST https://contoh.com",
    "wget https://contoh.com/x.sh",
    "shutdown /s",
    "echo halo",                        # tidak dikenal = ditanya
    "python bikin_sesuatu.py",          # menjalankan kode = ditanya
])
def test_perintah_berisiko_ditanya(perintah):
    assert periksa("Bash", {"command": perintah}, PROYEK) is Keputusan.TANYA


def test_perintah_gabungan_ikut_bagian_paling_berbahaya():
    assert periksa("Bash", {"command": "git status && rm -rf build"},
                   PROYEK) is Keputusan.TANYA
    assert periksa("Bash", {"command": "ls; git push"},
                   PROYEK) is Keputusan.TANYA
    assert periksa("Bash", {"command": "git log | grep rahasia"},
                   PROYEK) is Keputusan.TANYA


def test_tool_tak_dikenal_ditanya():
    assert periksa("ToolAsing", {}, PROYEK) is Keputusan.TANYA


def test_tool_jaringan_ditanya():
    for tool in ("WebFetch", "WebSearch"):
        assert periksa(tool, {"url": "https://contoh.com"},
                       PROYEK) is Keputusan.TANYA


def test_path_aneh_ditanya_bukan_diizinkan():
    """Path yang tidak bisa diurai jangan dianggap aman."""
    assert periksa("Write", {"file_path": "\x00tidak/valid"},
                   PROYEK) is Keputusan.TANYA


# ---------- keterangan untuk dialog ----------

def test_keterangan_perintah_menampilkan_perintah_persis():
    k = jelaskan("Bash", {"command": "rm -rf build"})
    assert "rm -rf build" in k


def test_keterangan_tulis_menampilkan_path():
    k = jelaskan("Write", {"file_path": "C:/Users/ASUS/Documents/x.txt"})
    assert "C:/Users/ASUS/Documents/x.txt" in k


def test_keterangan_selalu_ada_isinya():
    assert jelaskan("ToolAsing", {}).strip()


# ---------- tool yang diberikan ke agent ----------

def test_bash_sekarang_diberikan():
    # Dulu dicabut karena batasnya tidak bisa dijamin. Sekarang hook yang
    # menjaganya, dan keputusannya milik JARVIS.
    assert "Bash" in TOOL_DIPAKAI


def test_tool_baca_dan_tulis_diberikan():
    for t in ("Read", "Edit", "Write", "Glob", "Grep"):
        assert t in TOOL_DIPAKAI

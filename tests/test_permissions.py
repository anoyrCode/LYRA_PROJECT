from pathlib import Path

from jarvis.permissions import PENOLAKAN_RAMAH, daftar_tool

PROYEK = Path("C:/Users/ASUS/JARVIS")


def test_tool_baca_ada_di_daftar():
    d = daftar_tool(PROYEK)
    for tool in ("Read", "Grep", "Glob"):
        assert tool in d


def test_menulis_dibatasi_ke_folder_proyek():
    d = daftar_tool(PROYEK)
    tulis = [t for t in d if t.startswith(("Edit(", "Write("))]
    assert tulis, "Edit dan Write harus ada, dengan batasan path"
    for t in tulis:
        assert "C:/Users/ASUS/JARVIS" in t


def test_tool_menulis_tanpa_batas_tidak_ada():
    d = daftar_tool(PROYEK)
    assert "Edit" not in d      # bentuk polos = boleh menulis di mana saja
    assert "Write" not in d


def test_tidak_ada_bash_polos():
    # "Bash" tanpa tanda kurung mengizinkan perintah apa pun, termasuk rm -rf.
    assert "Bash" not in daftar_tool(PROYEK)


def test_perintah_berbahaya_tidak_ada_di_daftar():
    gabung = " ".join(daftar_tool(PROYEK)).lower()
    for bahaya in ("rm ", "git push", "reset --hard", "git clean",
                   "npm install", "pip install", "curl", "wget"):
        assert bahaya not in gabung, f"'{bahaya}' tidak boleh ada di daftar putih"


def test_setiap_tool_terlarang_punya_pesan_penolakan():
    for tool in ("Bash", "Write", "Edit"):
        assert tool in PENOLAKAN_RAMAH
        assert PENOLAKAN_RAMAH[tool].strip()


def test_daftar_berubah_mengikuti_proyek_aktif():
    lain = Path("C:/Users/ASUS/EMS")
    assert any("C:/Users/ASUS/EMS" in t for t in daftar_tool(lain))
    assert not any("C:/Users/ASUS/JARVIS" in t for t in daftar_tool(lain))

from lyra import aplikasi


def buat_pintasan(akar, nama):
    for n in nama:
        p = akar / f"{n}.lnk"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")


def test_pintasan_start_menu_dibaca_termasuk_subfolder(tmp_path):
    buat_pintasan(tmp_path, ["Spotify", "Google Chrome"])
    buat_pintasan(tmp_path / "Adobe", ["Photoshop"])
    assert set(aplikasi._dari_pintasan([tmp_path])) == {
        "Spotify", "Google Chrome", "Photoshop"}


def test_folder_yang_tidak_ada_diabaikan(tmp_path):
    """Start Menu pengguna bisa saja belum pernah dibuat."""
    assert aplikasi._dari_pintasan([tmp_path / "tidak-ada"]) == []


def test_berkas_selain_lnk_diabaikan(tmp_path):
    (tmp_path / "catatan.txt").write_text("bukan pintasan", encoding="utf-8")
    buat_pintasan(tmp_path, ["Steam"])
    assert aplikasi._dari_pintasan([tmp_path]) == ["Steam"]


def test_daftar_menggabungkan_dua_sumber_tanpa_duplikat(tmp_path, monkeypatch):
    """Satu aplikasi sering muncul di pintasan DAN di registry."""
    buat_pintasan(tmp_path, ["Spotify", "Discord"])
    monkeypatch.setattr(aplikasi, "_dari_registry",
                        lambda: ["Spotify", "7-Zip"])
    assert aplikasi.daftar_terpasang([tmp_path]) == ["7-Zip", "Discord", "Spotify"]


def test_daftar_diurutkan(tmp_path, monkeypatch):
    buat_pintasan(tmp_path, ["Zoom", "Anaconda"])
    monkeypatch.setattr(aplikasi, "_dari_registry", lambda: [])
    assert aplikasi.daftar_terpasang([tmp_path]) == ["Anaconda", "Zoom"]


def test_registry_sungguhan_tidak_meledak():
    """Dibaca dari mesin ini apa adanya; yang diuji cuma bahwa ia tidak
    melempar dan mengembalikan teks."""
    hasil = aplikasi._dari_registry()
    assert isinstance(hasil, list)
    assert all(isinstance(n, str) for n in hasil)

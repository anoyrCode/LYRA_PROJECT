import pytest

from lyra import buka


def test_pisahkan_mengambil_penanda_dan_membersihkan_teks():
    bersih, sasaran = buka.pisahkan(
        "Oke, aku bukain.\n[BUKA chrome]\nChrome-nya udah kebuka."
    )
    assert sasaran == ["chrome"]
    assert "[BUKA" not in bersih
    assert bersih.splitlines()[-1] == "Chrome-nya udah kebuka."


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    teks = "Cuma jawaban biasa.\nTanpa penanda apa pun."
    bersih, sasaran = buka.pisahkan(teks)
    assert bersih == teks
    assert sasaran == []


def test_pisahkan_menerima_beberapa_penanda():
    _, sasaran = buka.pisahkan(
        "[BUKA chrome]\n[BUKA https://youtube.com]\nDua-duanya kebuka."
    )
    assert sasaran == ["chrome", "https://youtube.com"]


def test_pisahkan_tidak_peka_huruf_besar_kecil():
    """Model tidak selalu menyalin penanda persis seperti yang diajarkan."""
    _, sasaran = buka.pisahkan("[buka Chrome]\nSiap.")
    assert sasaran == ["Chrome"]


def test_pisahkan_penanda_tanpa_isi_diabaikan():
    bersih, sasaran = buka.pisahkan("[BUKA]\nSelesai.")
    assert sasaran == []
    assert "[BUKA" not in bersih


# ---------- menjalankan usulan ----------

APLIKASI = {"chrome": "chrome.exe", "notepad": "notepad.exe"}


def test_jalankan_membuka_url_http(monkeypatch):
    dibuka = []
    monkeypatch.setattr(buka.webbrowser, "open", lambda u: dibuka.append(u))
    buka.jalankan("https://youtube.com", APLIKASI)
    assert dibuka == ["https://youtube.com"]


def test_jalankan_menolak_skema_selain_http(monkeypatch):
    """file:, javascript:, dan data: tidak boleh jadi jalan memutar untuk
    membuka berkas lokal atau menjalankan skrip.

    Yang berskema "://" ditolak karena skemanya; javascript: dan data: tidak
    punya "://" sehingga jatuh ke jalur nama aplikasi, lalu ditolak karena
    tidak ada di daftar. Dua jalan, hasil yang sama."""
    monkeypatch.setattr(buka.webbrowser, "open", lambda u: pytest.fail("terbuka"))
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda a: pytest.fail("tidak boleh jalan"))
    for jahat in ("file:///C:/Windows/System32", "ftp://contoh.com/x",
                  "javascript:alert(1)", "data:text/html,<script>x</script>"):
        with pytest.raises(buka.Ditolak):
            buka.jalankan(jahat, APLIKASI)


def test_jalankan_membuka_aplikasi_terdaftar(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\notepad.exe")
    monkeypatch.setattr(buka.subprocess, "Popen", lambda a: dipanggil.append(a))
    buka.jalankan("notepad", APLIKASI)
    assert dipanggil == [["C:\\x\\notepad.exe"]]


def test_jalankan_memakai_daftar_argumen_bukan_string(monkeypatch):
    """Regresi keamanan: string + shell berarti ada jalur injeksi."""
    dipanggil = []
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\notepad.exe")
    monkeypatch.setattr(buka.subprocess, "Popen", lambda a: dipanggil.append(a))
    buka.jalankan("notepad", APLIKASI)
    assert isinstance(dipanggil[0], list)


def test_jalankan_menolak_nama_di_luar_daftar(monkeypatch):
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda a: pytest.fail("tidak boleh jalan"))
    with pytest.raises(buka.Ditolak):
        buka.jalankan("rm -rf /", APLIKASI)


def test_jalankan_tidak_peka_huruf_besar_kecil(monkeypatch):
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\chrome.exe")
    monkeypatch.setattr(buka.subprocess, "Popen", lambda a: None)
    buka.jalankan("Chrome", APLIKASI)   # tidak melempar


def test_jalankan_menolak_aplikasi_yang_tidak_terpasang(monkeypatch):
    """which() gagal untuk code.cmd yang tidak ada — pesan jelas, bukan traceback."""
    monkeypatch.setattr(buka.shutil, "which", lambda n: None)
    with pytest.raises(buka.Ditolak):
        buka.jalankan("chrome", APLIKASI)


def test_jalankan_menolak_sasaran_kosong_atau_berbaris_baru():
    for jahat in ("", "   ", "chrome\nnotepad"):
        with pytest.raises(buka.Ditolak):
            buka.jalankan(jahat, APLIKASI)

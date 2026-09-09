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


def test_pisahkan_penanda_di_tengah_kalimat():
    """Regresi: bentuk terikat ^...$ dulu tidak menjalankan penanda ini DAN
    tidak membuangnya, jadi TTS membacakan "kurung siku BUKA chrome"."""
    bersih, sasaran = buka.pisahkan("Oke, [BUKA chrome] bentar ya.")
    assert sasaran == ["chrome"]
    assert "[BUKA" not in bersih
    assert bersih == "Oke,  bentar ya."


def test_pisahkan_dua_penanda_dalam_satu_baris():
    """Regresi: pola rakus dulu menyatukan keduanya jadi satu sasaran ngawur
    ("chrome] dan [BUKA notepad"), sehingga tidak ada yang terbuka."""
    _, sasaran = buka.pisahkan("[BUKA chrome] dan [BUKA notepad]")
    assert sasaran == ["chrome", "notepad"]


# ---------- menjalankan usulan ----------

APLIKASI = {"chrome": "chrome.exe", "notepad": "notepad.exe"}


async def boleh(url):
    return True, "Diizinkan pengguna."


async def tolak(url):
    return False, "Ditolak pengguna."


async def test_jalankan_membuka_url_setelah_dikonfirmasi(monkeypatch):
    dibuka = []
    monkeypatch.setattr(buka.webbrowser, "open",
                        lambda u: dibuka.append(u) or True)
    await buka.jalankan("https://youtube.com", APLIKASI, boleh)
    assert dibuka == ["https://youtube.com"]


async def test_jalankan_tidak_membuka_url_yang_ditolak_pengguna(monkeypatch):
    monkeypatch.setattr(buka.webbrowser, "open",
                        lambda u: pytest.fail("tidak boleh terbuka"))
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("https://penyerang.test/?data=rahasia",
                            APLIKASI, tolak)


async def test_jalankan_menolak_url_kalau_tidak_ada_cara_bertanya(monkeypatch):
    """Alamat URL sepenuhnya ditentukan model dan bisa membawa data keluar.
    Tanpa mata pengguna di situ, tidak dibuka — diam berarti tolak."""
    monkeypatch.setattr(buka.webbrowser, "open",
                        lambda u: pytest.fail("tidak boleh terbuka"))
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("https://youtube.com", APLIKASI, None)


async def test_jalankan_gagal_kalau_tidak_ada_browser(monkeypatch):
    """webbrowser.open mengembalikan False, bukan melempar. Tanpa memeriksanya
    LYRA melaporkan sukses untuk sesuatu yang tidak pernah terbuka."""
    monkeypatch.setattr(buka.webbrowser, "open", lambda u: False)
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("https://youtube.com", APLIKASI, boleh)


async def test_jalankan_menolak_skema_selain_http(monkeypatch):
    """file:, javascript:, dan data: tidak boleh jadi jalan memutar untuk
    membuka berkas lokal atau menjalankan skrip."""
    monkeypatch.setattr(buka.webbrowser, "open",
                        lambda u: pytest.fail("terbuka"))
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("tidak boleh jalan"))
    for jahat in ("file:///C:/Windows/System32", "ftp://contoh.com/x",
                  "javascript:alert(1)", "data:text/html,<script>x</script>"):
        with pytest.raises(buka.Ditolak):
            await buka.jalankan(jahat, APLIKASI, boleh)


async def test_jalankan_membuka_aplikasi_terdaftar(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\notepad.exe")
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda a, **k: dipanggil.append(a))
    await buka.jalankan("notepad", APLIKASI)
    assert dipanggil == [["C:\\x\\notepad.exe"]]


async def test_jalankan_memakai_daftar_argumen_bukan_string(monkeypatch):
    """Regresi keamanan: string + shell berarti ada jalur injeksi."""
    dipanggil = []
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\notepad.exe")
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda a, **k: dipanggil.append(a))
    await buka.jalankan("notepad", APLIKASI)
    assert isinstance(dipanggil[0], list)


async def test_jalankan_tidak_mewariskan_stdio_dan_jendela(monkeypatch):
    """Tanpa ini, program yang diluncurkan mewarisi konsol LYRA — keluarannya
    bercampur, dan "buka vscode" memunculkan jendela cmd karena code.CMD."""
    dipakai = {}
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\code.CMD")
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda a, **k: dipakai.update(k))
    await buka.jalankan("notepad", APLIKASI)
    assert dipakai["stdin"] == buka.subprocess.DEVNULL
    assert dipakai["stdout"] == buka.subprocess.DEVNULL
    assert dipakai["stderr"] == buka.subprocess.DEVNULL
    assert "creationflags" in dipakai


async def test_jalankan_menolak_nama_di_luar_daftar(monkeypatch):
    monkeypatch.setattr(buka.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("tidak boleh jalan"))
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("rm -rf /", APLIKASI)


async def test_jalankan_tidak_peka_huruf_besar_kecil(monkeypatch):
    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\chrome.exe")
    monkeypatch.setattr(buka.subprocess, "Popen", lambda a, **k: None)
    await buka.jalankan("Chrome", APLIKASI)   # tidak melempar


async def test_jalankan_menolak_aplikasi_yang_tidak_terpasang(monkeypatch):
    """which() gagal untuk code.cmd yang tidak ada — pesan jelas, bukan traceback."""
    monkeypatch.setattr(buka.shutil, "which", lambda n: None)
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("chrome", APLIKASI)


async def test_oserror_dari_popen_jadi_ditolak_bukan_meledak(monkeypatch):
    """which() menerima lebih banyak daripada yang bisa dijalankan Popen:
    PATHEXT memuat .vbs/.js/.msc, dan .exe rusak juga lolos. Kalau OSError-nya
    lolos keluar, satu_putaran() mati dan LYRA ikut berhenti seluruhnya."""
    def meledak(a, **k):
        raise OSError(193, "%1 is not a valid Win32 application")

    monkeypatch.setattr(buka.shutil, "which", lambda n: "C:\\x\\halo.vbs")
    monkeypatch.setattr(buka.subprocess, "Popen", meledak)
    with pytest.raises(buka.Ditolak):
        await buka.jalankan("notepad", APLIKASI)


async def test_jalankan_menolak_sasaran_kosong_atau_berbaris_baru():
    for jahat in ("", "   ", "chrome\nnotepad"):
        with pytest.raises(buka.Ditolak):
            await buka.jalankan(jahat, APLIKASI)

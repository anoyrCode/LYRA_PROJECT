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

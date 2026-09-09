from lyra import pengemudi


def test_pisahkan_mengambil_tujuan():
    bersih, tugas = pengemudi.pisahkan(
        "Bentar ya.\n[WEB cari lagu anjing di youtube]\nAku cariin dulu."
    )
    assert tugas == [(None, "cari lagu anjing di youtube")]
    assert "[WEB" not in bersih
    assert bersih.splitlines()[-1] == "Aku cariin dulu."


def test_pisahkan_mengambil_url_awal():
    """URL awal memotong 2-4 langkah dari perintah tersering."""
    _, tugas = pengemudi.pisahkan(
        "[WEB https://youtube.com/results?search_query=anjing | putar pertama]")
    assert tugas == [("https://youtube.com/results?search_query=anjing",
                      "putar pertama")]


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    teks = "Cuma jawaban biasa.\nTanpa penanda apa pun."
    bersih, tugas = pengemudi.pisahkan(teks)
    assert bersih == teks
    assert tugas == []


def test_pisahkan_tidak_peka_huruf_besar_kecil():
    """Model tidak selalu menyalin penanda persis seperti yang diajarkan."""
    _, tugas = pengemudi.pisahkan("[web buka gmail]\nSiap.")
    assert tugas == [(None, "buka gmail")]


def test_pisahkan_penanda_kosong_diabaikan():
    bersih, tugas = pengemudi.pisahkan("[WEB]\nSelesai.")
    assert tugas == []
    assert "[WEB" not in bersih


def test_pisahkan_penanda_di_tengah_kalimat_tetap_dibuang():
    """Regresi yang sudah pernah kena buka.py: penanda yang tidak dikenali
    DAN tidak dibuang akan dibacakan keras-keras oleh TTS."""
    bersih, tugas = pengemudi.pisahkan("Oke, [WEB cek harga] bentar.")
    assert tugas == [(None, "cek harga")]
    assert "[WEB" not in bersih


def test_pisahkan_pipa_tanpa_url_tetap_jadi_tujuan_utuh():
    """Model bisa memakai "|" sebagai tanda baca biasa. Memperlakukannya
    sebagai pemisah URL akan memotong tujuannya jadi separuh."""
    _, tugas = pengemudi.pisahkan("[WEB cari resep | yang pedas]")
    assert tugas == [(None, "cari resep | yang pedas")]


def test_pisahkan_menerima_dua_penanda():
    """Yang membatasi jadi satu tugas adalah main.py, bukan pengurai ini —
    di sini keduanya harus tetap terlihat supaya bisa dilaporkan."""
    _, tugas = pengemudi.pisahkan("[WEB satu]\n[WEB dua]\nOke.")
    assert tugas == [(None, "satu"), (None, "dua")]

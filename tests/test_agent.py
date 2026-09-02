from jarvis.agent import ambil_ringkasan, cari_claude, pesan_penolakan


def test_ringkasan_diambil_dari_kalimat_terakhir():
    detail = (
        "Saya membaca file.\n"
        "Lalu memperbaiki typo.\n"
        "Selesai: typo di baris 34 diperbaiki."
    )
    assert ambil_ringkasan(detail) == "Selesai: typo di baris 34 diperbaiki."


def test_ringkasan_dipotong_kalau_terlalu_panjang():
    assert len(ambil_ringkasan("x" * 500)) <= 200


def test_detail_kosong_menghasilkan_ringkasan_cadangan():
    assert ambil_ringkasan("") == "Selesai, tapi tidak ada keterangan."


def test_baris_kosong_diabaikan():
    assert ambil_ringkasan("Hasilnya ini.\n\n\n   \n") == "Hasilnya ini."


def test_claude_ditemukan_dan_bisa_dijalankan_windows():
    # Di Windows, claude adalah .cmd; memanggil "claude" lewat nama saja
    # gagal dengan FileNotFoundError. Terbukti di Tugas 1.
    p = cari_claude()
    assert p and p.lower().endswith((".cmd", ".exe"))


def test_penolakan_dijelaskan_bukan_didiamkan():
    pesan = pesan_penolakan(["Bash"])
    assert pesan
    assert "suara" in pesan.lower()


def test_tanpa_penolakan_tidak_ada_pesan():
    assert pesan_penolakan([]) == ""


def test_penolakan_tool_asing_tetap_dijelaskan():
    assert pesan_penolakan(["ToolAsing"])


def test_penolakan_ganda_tidak_diulang():
    pesan = pesan_penolakan(["Bash", "Bash", "Bash"])
    assert pesan.count("Silakan ketik sendiri") == 1

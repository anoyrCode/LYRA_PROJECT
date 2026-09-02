from pathlib import Path

from jarvis.agent import Otak, ambil_ringkasan, cari_claude, pesan_penolakan


class KonfigPalsu:
    model = "haiku"
    effort = "medium"
    batas_detik = 60
    proyek_aktif = Path("C:/Users/ASUS/JARVIS")

    def __init__(self, berkas_watak=None):
        self.berkas_watak = berkas_watak


def test_tidak_ada_argumen_yang_mengandung_baris_baru():
    """Di Windows, `claude` adalah berkas batch dan batch tidak bisa menerima
    argumen berisi baris baru — prosesnya mati diam tanpa pesan apa pun.
    Ini pernah terjadi saat isi watak dikirim langsung sebagai argumen."""
    perintah = Otak(KonfigPalsu(Path("config/watak.md"))).susun_perintah()
    for arg in perintah:
        assert "\n" not in arg, f"argumen mengandung baris baru: {arg[:60]!r}"
        assert "\r" not in arg


def test_watak_dikirim_sebagai_path_bukan_isi():
    perintah = Otak(KonfigPalsu(Path("config/watak.md"))).susun_perintah()
    assert "--append-system-prompt-file" in perintah
    assert "--append-system-prompt" not in perintah      # bentuk isi, berbahaya


def test_tanpa_berkas_watak_tidak_ada_flagnya():
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    assert not any(a.startswith("--append-system-prompt") for a in perintah)


def test_pengaman_wajib_selalu_terpasang():
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    for wajib in ("--restricted", "--permission-mode", "manual", "--allowedTools"):
        assert wajib in perintah


def test_effort_dari_konfigurasi_benar_benar_dikirim():
    # Nilainya sempat dibaca dari konfigurasi tapi tidak pernah dipakai.
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    assert "--effort" in perintah
    assert perintah[perintah.index("--effort") + 1] == "medium"


def test_jawaban_dikirim_bertahap():
    # Tanpa flag ini, jawaban baru muncul sekaligus di akhir dan pengguna
    # menatap layar diam selama beberapa detik.
    assert "--include-partial-messages" in Otak(KonfigPalsu(None)).susun_perintah()


def test_ringkasan_diambil_dari_kalimat_terakhir():
    detail = (
        "Saya membaca file.\n"
        "Lalu memperbaiki typo.\n"
        "Selesai: typo di baris 34 diperbaiki."
    )
    assert ambil_ringkasan(detail) == "Selesai: typo di baris 34 diperbaiki."


def test_ringkasan_dipotong_kalau_terlalu_panjang():
    assert len(ambil_ringkasan("x" * 500)) <= 200


def test_potongan_berhenti_di_akhir_kalimat():
    """Memotong di tengah kata membuat suaranya terdengar putus. Ini pernah
    terjadi: 'beresin file yang ber' lalu diam."""
    panjang = (
        "Oke deh, jadi gini. Aku ini JARVIS, asisten coding yang nemenin kamu "
        "lewat suara. Kamu tinggal ngomong aja mau ngapain, entah itu ngecek "
        "kode yang error, nambah fitur baru, atau beresin file yang berantakan "
        "biar rapi lagi dan enak dibaca."
    )
    hasil = ambil_ringkasan(panjang)
    assert len(hasil) <= 200
    assert hasil.endswith(".")            # berhenti di akhir kalimat
    assert "ber" != hasil[-3:]            # bukan potongan kata


def test_kalimat_pertama_dipakai_kalau_sudah_kepanjangan_sendiri():
    satu = "Ini satu kalimat yang sangat panjang sekali " + "panjang " * 40 + "titik."
    hasil = ambil_ringkasan(satu)
    assert len(hasil) <= 200
    assert not hasil.rstrip("…").endswith(" ")   # tidak putus di spasi
    assert hasil.endswith("…")                   # ditandai memang terpotong


def test_kalimat_pendek_tidak_disentuh():
    assert ambil_ringkasan("Udah kok, typo-nya di baris 34.") == \
        "Udah kok, typo-nya di baris 34."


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

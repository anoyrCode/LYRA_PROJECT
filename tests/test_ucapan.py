from lyra import ucapan


# ---------- memisahkan penanda [UCAP ...] ----------

def test_pisahkan_mengambil_kalimat_jepang_dan_membersihkan_teks():
    bersih, kalimat, _ = ucapan.pisahkan(
        "Udah kok, typo-nya di baris 34.\n[UCAP 直しといたよ、34行目のタイポ。]"
    )
    assert kalimat == "直しといたよ、34行目のタイポ。"
    assert "[UCAP" not in bersih
    assert bersih == "Udah kok, typo-nya di baris 34."


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    teks = "Cuma jawaban biasa.\nTanpa penanda apa pun."
    bersih, kalimat, pasangan = ucapan.pisahkan(teks)
    assert bersih == teks
    assert kalimat == ""
    assert pasangan == ""


def test_pisahkan_tidak_peka_huruf_besar_kecil():
    """Model tidak selalu menyalin penanda persis seperti yang diajarkan."""
    _, kalimat, _ = ucapan.pisahkan("[ucap おわったよ。]")
    assert kalimat == "おわったよ。"


def test_pisahkan_penanda_tanpa_isi_diabaikan():
    bersih, kalimat, _ = ucapan.pisahkan("[UCAP]\nSelesai.")
    assert kalimat == ""
    assert "[UCAP" not in bersih


def test_pisahkan_penanda_di_tengah_kalimat():
    """Jebakan yang sama seperti buka.py: bentuk terikat ^...$ tidak
    membuang penanda ini, lalu TTS membacakan "kurung siku UCAP" keras-keras."""
    bersih, kalimat, _ = ucapan.pisahkan("Oke. [UCAP はいよ。] Beres.")
    assert kalimat == "はいよ。"
    assert "[UCAP" not in bersih


def test_pisahkan_dua_penanda_memakai_yang_terakhir():
    """Yang diucapkan cuma satu kalimat. Yang terakhir dipilih dengan alasan
    yang sama seperti ambil_ringkasan(): kalimat penutup ada di bawah."""
    _, kalimat, _ = ucapan.pisahkan("[UCAP はじめ。]\nteks\n[UCAP おわり。]")
    assert kalimat == "おわり。"


def test_pisahkan_membuang_baris_yang_isinya_cuma_penanda():
    """Baris kosong yang tertinggal akan diambil ambil_ringkasan() sebagai
    kalimat terakhir, dan yang terucap jadi baris kosong."""
    bersih, _, _ = ucapan.pisahkan("Beres.\n[UCAP おわったよ。]")
    assert bersih.splitlines()[-1] == "Beres."


# ---------- satu penanda membawa kedua bahasa ----------

def test_penanda_membawa_jepang_dan_indonesia_sekaligus():
    """Ini yang mengikat layar dan speaker. Selama keduanya ditulis terpisah,
    model bebas membuat yang satu tidak berhubungan dengan yang lain."""
    _, jepang, indo = ucapan.pisahkan(
        "Penjelasan panjang.\n[UCAP 直しといたよ。 | Udah kok, typo-nya beres.]")
    assert jepang == "直しといたよ。"
    assert indo == "Udah kok, typo-nya beres."


def test_kalimat_indonesia_menggantikan_penanda_di_teks_bersih():
    """Kalimat penutupnya harus tetap terbaca di panel detail — kalau tidak,
    jawaban di layar berakhir menggantung di tengah daftar."""
    bersih, _, _ = ucapan.pisahkan(
        "1. Alasan pertama.\n[UCAP おわったよ。 | Itu alasannya.]")
    assert bersih.splitlines()[-1] == "Itu alasannya."
    assert "[UCAP" not in bersih


def test_pemisah_lebar_jepang_ikut_diterima():
    """Model yang sedang menulis bahasa Jepang gampang memakai ｜ lebar."""
    _, jepang, indo = ucapan.pisahkan("[UCAP はいよ。｜Siap.]")
    assert jepang == "はいよ。"
    assert indo == "Siap."


def test_tanpa_pemisah_seluruhnya_dianggap_jepang():
    """Model kadang lupa separuhnya. Yang diucapkan tetap benar; kalimat
    layarnya jatuh ke cara lama, bukan jadi kosong."""
    _, jepang, indo = ucapan.pisahkan("Beres kok.\n[UCAP おわったよ。]")
    assert jepang == "おわったよ。"
    assert indo == ""


def test_baris_setelah_penanda_tidak_menggeser_kalimat_layar():
    """Reproduksi log 2026-09-10 14:29:29: model menaruh penanda di tengah
    lalu menambah satu baris lagi sesudahnya. Dulu layar mengambil baris ekor
    itu sementara speaker mengucapkan hal lain."""
    _, jepang, indo = ucapan.pisahkan(
        "[UCAP 見つからなかったよ。 | Aku nggak nemu bagian kodenya.]\n"
        "Juga, kalimat terucapku dibatasi maksimal 15 kata.")
    assert indo == "Aku nggak nemu bagian kodenya."
    assert jepang == "見つからなかったよ。"


# ---------- versi ucapan seluruh jawaban ----------

def test_penanda_berbaris_banyak_terbaca_utuh():
    """Versi ucapan jawaban panjang ditulis berparagraf. Dulu teks diurai per
    baris, jadi penanda seperti ini tidak tertangkap sama sekali — isinya tampil
    mentah di panel detail dan speaker jatuh ke cadangan."""
    bersih, jepang, indo = ucapan.pisahkan(
        "Dulu ada perpustakaan tua.\n"
        "Lalu misterinya terpecahkan.\n"
        "[UCAP 昔、古い図書館があった。\n"
        "そして謎は解けたんだ。 | Misterinya kepecahin.]")
    assert jepang == "昔、古い図書館があった。\nそして謎は解けたんだ。"
    assert indo == "Misterinya kepecahin."
    assert "図書館" not in bersih
    assert "[UCAP" not in bersih
    assert bersih.splitlines() == ["Dulu ada perpustakaan tua.",
                                   "Lalu misterinya terpecahkan.",
                                   "Misterinya kepecahin."]


def test_pemisah_yang_dipakai_adalah_yang_terakhir():
    """Sisi Jepang kini seluruh jawaban dan bisa memuat |. Membelah di | pertama
    memotong versi ucapan dan menjadikan sisanya kalimat layar."""
    _, jepang, indo = ucapan.pisahkan(
        "[UCAP はい|いいえで答えてね。 | Jawab ya atau tidak.]")
    assert jepang == "はい|いいえで答えてね。"
    assert indo == "Jawab ya atau tidak."


def test_penanda_yang_tidak_ditutup_tidak_menelan_baris_berikutnya():
    """Penanda kini boleh melintasi baris, jadi `[UCAP` yang lupa ditutup bisa
    menelan teks sampai `]` berikutnya di mana pun — termasuk "[42]" beberapa
    baris di bawahnya. Isi penanda tidak boleh memuat `[`, supaya penelanan
    berhenti di kurung siku berikutnya."""
    bersih, jepang, indo = ucapan.pisahkan(
        "Tulis [UCAP di akhir.\n"
        "Lihat catatan [42] ya.\n"
        "[UCAP おわり。 | Selesai.]")
    assert jepang == "おわり。"
    assert indo == "Selesai."
    assert "Lihat catatan [42] ya." in bersih


def test_penanda_langsung_diikuti_huruf_jepang_tetap_terbaca():
    """`\\b` menganggap huruf Jepang sebagai huruf kata, jadi "[UCAPテスト"
    tidak punya batas kata sesudah UCAP dan seluruh penanda lolos tak terbaca —
    kini yang hilang seluruh versi ucapan, bukan satu kalimat."""
    _, jepang, indo = ucapan.pisahkan("[UCAPテストだよ。 | Ini tes.]")
    assert jepang == "テストだよ。"
    assert indo == "Ini tes."


def test_kata_ucapan_di_teks_biasa_bukan_penanda():
    """Batas sesudah UCAP tetap dijaga untuk huruf latin: "[UCAPAN ...]" di
    teks biasa bukan penanda."""
    teks = "Lihat bagian [UCAPAN TERIMA KASIH] di bawah."
    bersih, jepang, _ = ucapan.pisahkan(teks)
    assert jepang == ""
    assert bersih == teks


def test_kurung_siku_di_isi_penanda_tidak_membuang_seluruh_ucapan():
    """Isi penanda tidak boleh memuat kurung siku, dan model diberi tahu begitu.
    Kalau tetap terjadi, pola ketatnya tidak cocok sama sekali: penanda bocor
    mentah ke layar dan seluruh ucapan hilang. Pengurai longgar — penanda
    TERAKHIR sampai `]` TERAKHIR — menyelamatkan kasus itu."""
    bersih, jepang, indo = ucapan.pisahkan(
        "Udah kok.\n[UCAP 直しといたよ。 | Cek [README] ya.]")
    assert jepang == "直しといたよ。"
    assert indo == "Cek [README] ya."
    assert "[UCAP" not in bersih


def test_penanda_terakhir_tanpa_pemisah_tidak_mengosongkan_kalimat_layar():
    """Model kadang menulis penanda kedua tanpa sisi Indonesia. Mengosongkan
    kalimat layar membuat ambil_ringkasan() jatuh ke baris tengah jawaban, dan
    layar lalu mengatakan hal yang berbeda dari speaker — persis kejadian
    2026-09-10 yang jadi alasan seluruh modul ini."""
    _, jepang, indo = ucapan.pisahkan(
        "[UCAP はじめ。 | Kalimat penutup.]\nteks biasa\n[UCAP おわり。]")
    assert jepang == "おわり。"
    assert indo == "Kalimat penutup."


def test_dua_penanda_satu_baris_hanya_menyisakan_kalimat_terakhir():
    """Yang dipakai layar cuma kalimat dari penanda terakhir, jadi panel detail
    tidak boleh menampilkan kalimat penanda sebelumnya."""
    bersih, jepang, indo = ucapan.pisahkan("[UCAP AAA | satu] [UCAP BBB | dua]")
    assert (jepang, indo) == ("BBB", "dua")
    assert bersih == "dua"


def test_izin_jepang_menutupi_semua_aksi_yang_ditanyakan():
    """Aksi yang ada di ear.py tapi tidak di sini diucapkan sebagai nama
    internal mentah — "KlikTomboloを使ってもいい？". CLAUDE.md sudah mencatat
    aturannya untuk _UCAPAN; ini yang menjaganya untuk sisi Jepang."""
    from lyra.ear import _UCAPAN      # lokal: menjaga impor berkas ini tetap tipis

    assert set(ucapan.IZIN_JA) == set(_UCAPAN)


# ---------- kalimat milik LYRA sendiri ----------

def test_sistem_bahasa_indonesia_mengembalikan_teks_asli():
    """Saklar mati berarti tidak ada satu pun perilaku yang berubah."""
    assert ucapan.sistem("cadangan", "id", "Sudah beres.") == "Sudah beres."


def test_sistem_bahasa_jepang_mengganti_teksnya():
    hasil = ucapan.sistem("tidak_terdengar", "ja", "Tidak terdengar.")
    assert hasil != "Tidak terdengar."
    assert any(ord(c) > 127 for c in hasil)


def test_sistem_kunci_tak_dikenal_jatuh_ke_teks_asli():
    """Kunci salah ketik tidak boleh membuat LYRA bisu."""
    assert ucapan.sistem("belum-ada", "ja", "Apa adanya.") == "Apa adanya."


def test_semua_kalimat_sistem_punya_versi_jepang():
    """Kalimat yang lupa diterjemahkan akan dibaca dengan lafal Jepang dan
    terdengar rusak — itu justru yang paling sering terdengar pengguna."""
    for kunci, teks in ucapan.SISTEM_JA.items():
        assert teks.strip(), f"{kunci} kosong"
        assert any(ord(c) > 127 for c in teks), f"{kunci} bukan bahasa Jepang"


def test_kalimat_jepang_tidak_memakai_romaji():
    """Romaji dibaca sebagai bahasa Inggris oleh suara Jepang, bukan sebagai
    kata Jepang — hasilnya tidak bisa dimengerti."""
    for kunci, teks in ucapan.SISTEM_JA.items():
        assert not any(c.isascii() and c.isalpha() for c in teks), kunci


# ---------- permintaan izin ----------

def test_izin_bahasa_indonesia_mengembalikan_kalimat_asli():
    assert ucapan.izin("Bash", "id", "Boleh jalanin perintah ini?") == \
        "Boleh jalanin perintah ini?"


def test_izin_bahasa_jepang_untuk_tool_yang_dikenal():
    hasil = ucapan.izin("KlikTombol", "ja", "Boleh pencet tombol ini?")
    assert any(ord(c) > 127 for c in hasil)
    assert "KlikTombol" not in hasil


def test_izin_tool_tak_dikenal_tetap_menyebutkan_namanya():
    """Sama seperti _ucapan_izin() di ear.py: lebih baik menyebut nama internal
    daripada menanyakan sesuatu tanpa menyebut apa."""
    hasil = ucapan.izin("ToolBaru", "ja", "Boleh pakai ToolBaru?")
    assert "ToolBaru" in hasil


# ---------- memilih apa yang benar-benar diucapkan ----------

def test_untuk_speaker_bahasa_indonesia_selalu_memakai_ringkasan():
    """Model bisa menulis [UCAP ...] tanpa diminta — misalnya karena
    percakapan sebelumnya menyinggung bahasa Jepang. Saklar mati berarti
    kalimat itu diabaikan, bukan diucapkan."""
    assert ucapan.untuk_speaker("直したよ。", "id", "Udah kok.") == "Udah kok."


def test_untuk_speaker_bahasa_jepang_memakai_kalimat_ucap():
    assert ucapan.untuk_speaker("直したよ。", "ja", "Udah kok.") == "直したよ。"


def test_untuk_speaker_jepang_tanpa_kalimat_jatuh_ke_cadangan():
    hasil = ucapan.untuk_speaker("", "ja", "Udah kok, typo-nya di baris 34.")
    assert hasil == ucapan.SISTEM_JA["cadangan"]

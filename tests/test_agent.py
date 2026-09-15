import json
from pathlib import Path

from lyra import ucapan
from lyra.agent import (Otak, ambil_ringkasan, bersihkan_tumbuh,
                        cari_claude, pesan_penolakan)


class KonfigPalsu:
    model = "haiku"
    effort = "medium"
    batas_detik = 60
    port = 8765
    proyek_aktif = Path("C:/Users/ASUS/LYRA")
    aplikasi = {}

    def __init__(self, berkas_watak=None, sumber=None, vault=None,
                 bahasa_suara="id"):
        self.berkas_watak = berkas_watak
        self.sumber = sumber or Path("C:/Users/ASUS/LYRA/config/lyra.toml")
        self.vault = vault
        self.bahasa_suara = bahasa_suara


class PipaPalsu:
    """Pengganti stdin/stdout proses claude."""

    def __init__(self, keluaran=()):
        self._keluaran = list(keluaran)
        self.ditulis = []

    def write(self, b):
        self.ditulis.append(b)

    async def drain(self):
        pass

    async def readline(self):
        return self._keluaran.pop(0) if self._keluaran else b""


class ProsesPalsu:
    def __init__(self, returncode=None, keluaran=()):
        self.returncode = returncode
        self.stdin = PipaPalsu()
        self.stdout = PipaPalsu(keluaran)


async def test_otak_mati_dinyalakan_ulang_sebelum_perintah_dikirim():
    """Proses claude bisa mati kapan saja — crash, kuota habis, dimatikan
    dari luar.

    Tanpa pemeriksaan ini LYRA jadi zombi: ia tetap mendengar dan tetap
    menampilkan panel, tapi SETIAP perintah sesudahnya gagal dengan
    ConnectionResetError, selamanya, sampai pengguna mematikannya sendiri.

    Direproduksi 2026-09-07 dengan taskkill pada claude.exe: dua perintah
    berturut-turut gagal dengan galat yang sama dan tidak ada proses claude
    yang tersisa.
    """
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(returncode=1)          # sudah mati

    dinyalakan = []
    hidup_lagi = ProsesPalsu(
        keluaran=[json.dumps({"type": "result"}).encode() + b"\n"])

    async def mulai_baru_palsu():
        dinyalakan.append(True)
        otak._proc = hidup_lagi

    otak.mulai_baru = mulai_baru_palsu

    hasil = await otak.jalankan("halo")

    assert dinyalakan == [True], "otak yang mati harus dinyalakan ulang"
    assert hidup_lagi.stdin.ditulis, "perintah harus dikirim ke proses BARU"
    assert hasil.ringkasan


async def test_otak_hidup_tidak_dinyalakan_ulang():
    """Menyalakan ulang membuang konteks percakapan. Itu hanya boleh terjadi
    kalau prosesnya memang sudah mati."""
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(
        keluaran=[json.dumps({"type": "result"}).encode() + b"\n"])

    dinyalakan = []

    async def mulai_baru_palsu():
        dinyalakan.append(True)

    otak.mulai_baru = mulai_baru_palsu

    await otak.jalankan("halo")

    assert dinyalakan == []


def test_hidup_false_sebelum_proses_dinyalakan():
    """Panel AI Status menampilkan ini sebagai "Memori". Sebelum nyalakan(),
    jawabannya harus tidak aktif — bukan meledak karena _proc masih None."""
    assert Otak(KonfigPalsu(None)).hidup() is False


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
    for wajib in ("--restricted", "--allowedTools", "--settings"):
        assert wajib in perintah


def test_hook_izin_terpasang():
    """Hook adalah satu-satunya rem sekarang. Tanpa --settings, semua aksi
    berbahaya jalan tanpa ditanya."""
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    berkas = Path(perintah[perintah.index("--settings") + 1])
    isi = json.loads(berkas.read_text(encoding="utf-8"))
    hook = isi["hooks"]["PreToolUse"][0]
    assert "Bash" in hook["matcher"]
    assert "Write" in hook["matcher"]
    assert "hook_izin.py" in hook["hooks"][0]["command"]


def test_bypass_permissions_tidak_pernah_dipakai():
    """bypassPermissions melewati hook sepenuhnya — remnya hilang tanpa tanda
    apa pun. Terbukti saat pengujian; jangan sampai masuk lagi."""
    perintah = " ".join(Otak(KonfigPalsu(None)).susun_perintah())
    assert "bypassPermissions" not in perintah
    assert "dangerously-skip-permissions" not in perintah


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
        "Oke deh, jadi gini. Aku ini LYRA, asisten coding yang nemenin kamu "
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
    assert pesan and "Bash" in pesan


def test_tanpa_penolakan_tidak_ada_pesan():
    assert pesan_penolakan([]) == ""


def test_penolakan_tool_asing_tetap_dijelaskan():
    assert pesan_penolakan(["ToolAsing"])


def test_penolakan_ganda_tidak_diulang():
    assert pesan_penolakan(["Bash", "Bash", "Bash"]).count("Bash") == 1


# ---------- aliran keluaran setelah batas waktu ----------

class _StdinPalsu:
    def __init__(self):
        self.terkirim = []

    def write(self, data):
        self.terkirim.append(data)

    async def drain(self):
        pass

    def close(self):
        pass


def _baris_hasil(teks):
    """Satu giliran lengkap seperti yang dikeluarkan claude sungguhan."""
    return (
        json.dumps({"type": "assistant",
                    "message": {"content": [{"type": "text", "text": teks}]}})
        + "\n"
        + json.dumps({"type": "result"})
        + "\n"
    ).encode()


async def test_jawaban_lama_tidak_terbawa_ke_perintah_berikutnya():
    """Setelah satu perintah kehabisan waktu, jawaban berikutnya harus tetap
    milik pertanyaan yang baru.

    `jalankan()` dibatalkan saat kehabisan waktu, tapi proses claude di
    seberang sana tidak ikut berhenti — ia menyelesaikan perintah lamanya lalu
    menuliskan hasilnya ke pipa. Kalau pipa itu tidak dibersihkan, pembacaan
    berikutnya menemukan hasil lama itu lebih dulu dan mengembalikannya sebagai
    jawaban atas pertanyaan yang baru. Sekali kehabisan waktu, seluruh
    percakapan sesudahnya bergeser satu langkah.
    """
    import asyncio

    otak = Otak(KonfigPalsu())
    otak.konfig.batas_detik = 0.2

    class ProcPalsu:
        def __init__(self):
            self.stdin = _StdinPalsu()
            self.stdout = asyncio.StreamReader()
            self.returncode = None

        def kill(self):
            pass

        async def wait(self):
            return 0

    otak._proc = ProcPalsu()

    # Perintah pertama: tidak ada jawaban sampai batas waktu habis.
    try:
        await otak.jalankan("pertanyaan lama")
        raise AssertionError("seharusnya kehabisan waktu")
    except asyncio.TimeoutError:
        pass

    # Baru sekarang jawaban lama itu tiba — terlambat, tidak ada yang menunggu.
    otak._proc.stdout.feed_data(_baris_hasil("JAWABAN LAMA"))

    # Perintah kedua, dengan jawabannya sendiri menyusul di belakang.
    otak._proc.stdout.feed_data(_baris_hasil("JAWABAN BARU"))
    hasil = await otak.jalankan("pertanyaan baru")

    assert "BARU" in hasil.detail, (
        f"jawaban tertukar: dapat {hasil.detail!r}, seharusnya jawaban baru"
    )
    assert "LAMA" not in hasil.detail


# ---------- prompt gabungan untuk vault tugas ----------

def test_tanpa_vault_prompt_gabungan_tidak_dibuat(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    konfig = KonfigPalsu(sumber=sumber, vault=None)
    Otak(konfig).susun_perintah()
    assert not (sumber.parent / "watak_gabungan.md").exists()


def test_vault_diset_prompt_gabungan_berisi_path_tugas(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()

    gabungan = sumber.parent / "watak_gabungan.md"
    assert gabungan.exists()
    isi = gabungan.read_text(encoding="utf-8")
    assert str(vault / "Tugas" / "LYRA.md") in isi


def test_vault_diset_folder_tugas_dibuat(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()
    assert (vault / "Tugas").is_dir()


def test_vault_diset_watak_asli_ikut_tergabung(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    berkas_watak = tmp_path / "watak.md"
    berkas_watak.write_text("Kamu LYRA, ceria.", encoding="utf-8")
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(berkas_watak=berkas_watak, sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()

    isi = (sumber.parent / "watak_gabungan.md").read_text(encoding="utf-8")
    assert "Kamu LYRA, ceria." in isi


def test_vault_diset_perintah_pakai_berkas_gabungan(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    perintah = Otak(konfig).susun_perintah()
    idx = perintah.index("--append-system-prompt-file")
    assert perintah[idx + 1] == str(sumber.parent / "watak_gabungan.md")


def test_penanda_buka_tidak_ikut_terucap():
    """ambil_ringkasan() memakai baris TERAKHIR, dan watak.md menyuruh model
    menaruh kalimat ucapannya di sana. Kalau penanda masih ada saat ringkasan
    dihitung, penanda itu yang dibacakan keras-keras lewat speaker."""
    from lyra import buka
    bersih, sasaran = buka.pisahkan(
        "Oke.\n[BUKA chrome]\nChrome-nya udah kebuka."
    )
    assert sasaran == ["chrome"]
    assert ambil_ringkasan(bersih) == "Chrome-nya udah kebuka."


def test_daftar_aplikasi_disisipkan_ke_prompt(tmp_path):
    """Tanpa ini model mengarang nama dan setiap perintah berakhir
    'tidak dikenal'."""
    konfig = KonfigPalsu(sumber=tmp_path / "lyra.toml", vault=None)
    konfig.aplikasi = {"chrome": "chrome.exe", "vscode": "code"}
    isi = Otak(konfig)._siapkan_prompt().read_text(encoding="utf-8")
    assert "chrome" in isi and "vscode" in isi


def test_tanpa_aplikasi_dan_tanpa_vault_watak_dipakai_apa_adanya(tmp_path):
    """Jalur lama tidak boleh berubah: tanpa keduanya, tidak ada berkas
    gabungan yang perlu dibuat."""
    berkas = tmp_path / "watak.md"
    berkas.write_text("watak asli", encoding="utf-8")
    konfig = KonfigPalsu(berkas_watak=berkas, sumber=tmp_path / "lyra.toml")
    assert Otak(konfig)._siapkan_prompt() == berkas


def test_penanda_dibuang_dari_teks_yang_mengalir():
    """Penanda tidak boleh tergambar di layar, bahkan sekejap.

    Ditangkap 2026-09-09 lewat uji nyata di Chrome: giliran LYRA sempat
    menampilkan "Oke.\n[BUKA k" selagi jawaban mengalir. Suaranya memang
    tetap bersih (ringkasan dihitung setelah penanda dibuang) dan tampilan
    akhirnya juga bersih, tapi penandanya sempat terlihat.
    """
    from lyra.agent import bersihkan_tumbuh

    # Penanda yang baru separuh diketik.
    assert "[" not in bersihkan_tumbuh("Oke.\n[BUKA k")
    assert "[" not in bersihkan_tumbuh("Oke.\n[CATAT age")
    assert "[" not in bersihkan_tumbuh("Oke.\n[")

    # Penanda utuh.
    assert "[" not in bersihkan_tumbuh("Oke.\n[BUKA kalkulator]")

    # Kurung siku biasa BUKAN penanda — jangan ikut dibuang.
    assert bersihkan_tumbuh("Ada di baris [42] ya") == "Ada di baris [42] ya"
    assert bersihkan_tumbuh("Daftar [1, 2") == "Daftar [1, 2"


async def test_penanda_tidak_dikirim_ke_tampilan_selagi_tumbuh():
    """Uji lewat _kumpulkan(), bukan cuma fungsinya sendiri."""
    aliran = [
        {"type": "stream_event", "event": {"type": "content_block_delta",
         "delta": {"type": "text_delta", "text": "Oke.\n"}}},
        {"type": "stream_event", "event": {"type": "content_block_delta",
         "delta": {"type": "text_delta", "text": "[BUKA k"}}},
        {"type": "stream_event", "event": {"type": "content_block_delta",
         "delta": {"type": "text_delta", "text": "alkulator]\nUdah kebuka."}}},
        {"type": "result"},
    ]
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(
        keluaran=[json.dumps(p).encode() + b"\n" for p in aliran])

    terlihat = []

    async def saat_tumbuh(teks):
        terlihat.append(teks)

    await otak._kumpulkan(saat_tumbuh)

    assert terlihat, "harus ada teks yang tumbuh"
    for teks in terlihat:
        assert "[BUKA" not in teks, f"penanda tergambar: {teks!r}"
        assert "[" not in teks, f"kurung penanda tergambar: {teks!r}"


def test_penanda_web_tidak_ikut_terucap():
    """ambil_ringkasan() mengambil baris TERAKHIR, dan watak.md menyuruh model
    menaruh kalimat ucapannya di sana. Penanda yang tertinggal akan dibacakan
    keras-keras lewat speaker."""
    teks = bersihkan_tumbuh("Oke.\n[WEB cari lagu]\nBentar ya.")
    assert "[WEB" not in teks
    assert teks.splitlines()[-1] == "Bentar ya."


def test_penanda_web_setengah_diketik_tidak_berkelebat():
    """Regresi yang sudah kena [CATAT] dan [BUKA]: penanda yang belum punya
    "]" lolos pisahkan() dan sempat tergambar di layar."""
    assert "[WEB" not in bersihkan_tumbuh("Oke.\n[WEB cari la")


# ---------- sesi pengemudi browser ----------

def test_otak_pengemudi_memakai_watak_model_dan_effort_sendiri(tmp_path):
    watak = tmp_path / "watak_web.md"
    watak.write_text("kamu pengemudi browser", encoding="utf-8")
    perintah = Otak(KonfigPalsu(None), watak=watak, model="haiku",
                    effort="low", tools=[]).susun_perintah()
    assert perintah[perintah.index("--model") + 1] == "haiku"
    assert perintah[perintah.index("--effort") + 1] == "low"
    assert str(watak) in perintah


def test_otak_pengemudi_tidak_pernah_dapat_tool():
    """Isi halaman adalah masukan tak tepercaya yang masuk ke prompt. Sesi
    yang membacanya dibuat sekosong mungkin: kalau dibajak, yang dibajak
    adalah sesi yang tidak bisa berbuat apa-apa.

    Diverifikasi 2026-09-09 bahwa --tools "" memang mencabut tool, bukan
    sekadar diterima — lihat spikes/HASIL.md."""
    perintah = Otak(KonfigPalsu(None), tools=[]).susun_perintah()
    assert perintah[perintah.index("--tools") + 1] == ""
    for tool in ("Read", "Glob", "Grep", "Bash", "Write", "Edit"):
        assert tool not in perintah


def test_otak_pengemudi_tidak_ikut_menyisipkan_vault(tmp_path):
    """Pengemudi tidak boleh tahu apa pun yang layak dicuri."""
    watak = tmp_path / "watak_web.md"
    watak.write_text("kamu pengemudi browser", encoding="utf-8")
    konfig = KonfigPalsu(Path("config/watak.md"), sumber=tmp_path / "l.toml",
                         vault=tmp_path / "vault")
    otak = Otak(konfig, watak=watak, tools=[])
    assert otak._siapkan_prompt() == watak


def test_otak_utama_tidak_berubah():
    """Penjaga: parameterisasi untuk pengemudi tidak boleh diam-diam
    mengubah sesi utama."""
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    assert perintah[perintah.index("--tools") + 1] == "Read,Glob,Grep"
    assert perintah[perintah.index("--model") + 1] == "haiku"   # dari konfig
    assert perintah[perintah.index("--effort") + 1] == "medium"


def test_pengemudi_tanpa_tool_tidak_menelan_flag_sesudahnya():
    """Regresi terverifikasi 2026-09-09: "--allowedTools" bersifat variadic,
    jadi daftar kosong membuatnya memakan "--settings" beserta path-nya.
    Dibuktikan lewat claude sungguhan — berkas settings yang tidak ada pun
    tidak pernah diperiksa, tanda flag-nya memang tertelan."""
    perintah = Otak(KonfigPalsu(None), tools=[]).susun_perintah()
    assert "--allowedTools" not in perintah
    # --settings harus tetap utuh dan bersebelahan dengan path-nya.
    i = perintah.index("--settings")
    assert perintah[i + 1].endswith("hook.settings.json")


def test_sesi_utama_tetap_mengirim_allowedtools():
    perintah = Otak(KonfigPalsu(None)).susun_perintah()
    i = perintah.index("--allowedTools")
    assert perintah[i + 1:i + 4] == ["Read", "Glob", "Grep"]


# ---------- kalimat yang diucapkan ([UCAP ...]) ----------

def _balasan(teks: str, ditolak: str = "") -> list[bytes]:
    """Tiru keluaran stream-json claude untuk satu jawaban utuh."""
    baris = []
    if ditolak:
        baris.append(json.dumps({"type": "system",
                                 "subtype": "permission_denied",
                                 "tool_name": ditolak}).encode() + b"\n")
    baris.append(json.dumps({
        "type": "assistant",
        "message": {"content": [{"type": "text", "text": teks}]},
    }).encode() + b"\n")
    baris.append(json.dumps({"type": "result"}).encode() + b"\n")
    return baris


async def test_penanda_ucap_jadi_kalimat_speaker_bukan_kalimat_layar():
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=_balasan(
        "Udah kok, typo-nya di baris 34.\n[UCAP 直しといたよ。]"))

    hasil = await otak.jalankan("perbaiki")

    assert hasil.ucapan == "直しといたよ。"
    assert hasil.ringkasan == "Udah kok, typo-nya di baris 34."
    assert "[UCAP" not in hasil.detail


async def test_tanpa_penanda_ucap_kalimat_speaker_kosong():
    """Kosong berarti "pakai cadangan", dan yang memutuskan cadangannya
    main.py — bukan agent.py yang tidak tahu bahasa apa yang sedang dipakai."""
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=_balasan("Beres, tiga file kehapus."))

    hasil = await otak.jalankan("hapus")

    assert hasil.ucapan == ""
    assert hasil.ringkasan == "Beres, tiga file kehapus."


async def test_penolakan_membatalkan_kalimat_ucapan_model():
    """Model menulis kabar baik di [UCAP ...] sebelum tahu aksinya ditolak.
    Kalau kalimat itu tetap diucapkan, speaker mengabarkan keberhasilan
    sementara layar menunjukkan penolakan — jebakan yang sama sudah pernah
    kena untuk [BUKA ...] yang gagal."""
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=_balasan(
        "Udah aku hapus.\n[UCAP 消しといたよ。]", ditolak="Bash"))

    hasil = await otak.jalankan("hapus file")

    assert hasil.ucapan == ""
    assert "Bash" in hasil.ringkasan


def test_penanda_ucap_disembunyikan_selagi_diketik():
    """Potongan jawaban dikirim ke halaman selagi dibentuk, jadi penanda yang
    baru separuh diketik sempat tergambar — dan ini yang paling sering
    terlihat, karena [UCAP ...] ada di setiap jawaban."""
    assert bersihkan_tumbuh("Beres.\n[UCA") == "Beres."
    assert bersihkan_tumbuh("Beres.\n[UCAP 直し") == "Beres."
    assert bersihkan_tumbuh("Beres.\n[UCAP 直したよ。]") == "Beres."


async def test_teks_tumbuh_yang_tidak_berubah_tidak_dikirim_ulang():
    """Selagi model menulis versi ucapan Jepang yang panjang, teks bersihnya
    tidak berubah sama sekali — penanda yang belum ditutup disembunyikan.
    Mengirim ulang teks yang sama di setiap potongan aliran berarti ratusan
    pesan WebSocket yang memaksa halaman menggambar ulang untuk apa-apa."""
    def delta(teks: str) -> bytes:
        return json.dumps({"type": "stream_event", "event": {
            "type": "content_block_delta",
            "delta": {"type": "text_delta", "text": teks}}}).encode() + b"\n"

    jawaban = "Beres.\n[UCAP 一行目。 | Selesai.]"
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=[
        delta("Beres."), delta("\n[UCAP 一"), delta("行目。"),
        delta(" | Selesai.]"), *_balasan(jawaban)])
    terkirim = []

    async def saat_tumbuh(teks):
        terkirim.append(teks)

    await otak.jalankan("perbaiki", saat_tumbuh=saat_tumbuh)

    assert terkirim == ["Beres.", "Beres.\nSelesai."]


def test_penanda_ucap_berbaris_banyak_disembunyikan_selagi_diketik():
    """Versi ucapan jawaban panjang diketik berbaris-baris, dan selama belum
    ditutup ia tidak boleh berkelebat di layar."""
    assert bersihkan_tumbuh("Beres.\n[UCAP 一行目。\n二行目") == "Beres."


def test_bahasa_jepang_menyisipkan_instruksi_ucap(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    Otak(KonfigPalsu(sumber=sumber, bahasa_suara="ja")).susun_perintah()
    isi = (sumber.parent / "watak_gabungan.md").read_text(encoding="utf-8")
    assert "[UCAP" in isi


def _instruksi_jepang(tmp_path) -> str:
    sumber = tmp_path / "config" / "lyra.toml"
    Otak(KonfigPalsu(sumber=sumber, bahasa_suara="ja")).susun_perintah()
    return (sumber.parent / "watak_gabungan.md").read_text(encoding="utf-8")


def test_instruksi_jepang_membacakan_seluruh_jawaban(tmp_path):
    """Speaker kini membacakan seluruh jawaban, bukan cuma kalimat penutup.

    Batas 15 kata wajib dinyatakan hanya berlaku di sisi kanan: watak.md tetap
    termuat dan menyuruh kalimat yang diucapkan maksimal 15 kata. Tanpa
    pengecualian tertulis, model menerima dua perintah yang bertentangan."""
    datar = " ".join(_instruksi_jepang(tmp_path).split())
    assert "seluruh jawabanmu" in datar
    assert "hanya berlaku untuk sisi KANAN" in datar
    assert "コードは画面を見てね" in datar
    assert "Jangan menulis `[` atau `]` di kedua sisi" in datar


def test_contoh_instruksi_jepang_bisa_diurai_dan_menaati_aturannya(tmp_path):
    """Model meniru contoh lebih setia daripada aturan. Contoh jawaban panjang
    harus benar-benar terurai jadi versi ucapan berbaris banyak, dan sisi
    Jepangnya sendiri tidak boleh memuat huruf latin — kode, path, dan romaji
    semuanya terdengar rusak. Contoh itu penanda terakhir di prompt, jadi
    pisahkan() mengambilnya."""
    _, jepang, indo = ucapan.pisahkan(_instruksi_jepang(tmp_path))
    assert "\n" in jepang
    assert not any(c.isascii() and c.isalpha() for c in jepang), jepang
    assert indo == "Dua-duanya salah ketik nama fungsi."


def test_bahasa_indonesia_tidak_menyisipkan_instruksi_apa_pun(tmp_path):
    """Saklar mati harus benar-benar tidak mengubah apa pun, termasuk tidak
    membuat berkas watak gabungan."""
    sumber = tmp_path / "config" / "lyra.toml"
    Otak(KonfigPalsu(sumber=sumber)).susun_perintah()
    assert not (sumber.parent / "watak_gabungan.md").exists()


def test_sesi_pengemudi_tidak_ikut_bahasa_jepang(tmp_path):
    """Sesi pengemudi memakai wataknya sendiri apa adanya — ia tidak boleh
    tahu apa pun tentang pengguna, termasuk setelan suaranya. Ringkasannya
    tetap bahasa Indonesia sampai ada keputusan baru."""
    sumber = tmp_path / "config" / "lyra.toml"
    watak_web = tmp_path / "watak_web.md"
    watak_web.write_text("watak pengemudi", encoding="utf-8")
    konfig = KonfigPalsu(sumber=sumber, bahasa_suara="ja")

    perintah = Otak(konfig, watak=watak_web, tools=[]).susun_perintah()

    idx = perintah.index("--append-system-prompt-file")
    assert perintah[idx + 1] == str(watak_web)


async def test_layar_dan_speaker_datang_dari_penanda_yang_sama():
    """Regresi dari dua kejadian sungguhan.

    2026-09-10 14:29:29 model menulis satu baris LAGI sesudah penandanya, dan
    2026-09-11 06:38:51 ia mengakhiri jawaban dengan butir daftar tanpa
    kalimat penutup sama sekali. Dua-duanya membuat layar menampilkan
    potongan yang tidak ada hubungannya dengan yang terdengar.
    """
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=_balasan(
        "1. Alasan pertama yang panjang sekali penjelasannya.\n"
        "2. Alasan kedua yang juga panjang.\n"
        "[UCAP 理由は三つあるよ。 | Alasannya ada tiga.]\n"
        "Juga, kalimat terucapku dibatasi maksimal 15 kata."))

    hasil = await otak.jalankan("jelaskan")

    assert hasil.ringkasan == "Alasannya ada tiga."
    assert hasil.ucapan == "理由は三つあるよ。"
    # Isi daftarnya tidak hilang — semua tetap terbaca di panel detail.
    assert "Alasan pertama" in hasil.detail
    assert "15 kata" in hasil.detail


async def test_tanpa_penanda_layar_tetap_memakai_baris_terakhir():
    """Jalur bahasa Indonesia tidak boleh ikut berubah."""
    otak = Otak(KonfigPalsu(None))
    otak._proc = ProsesPalsu(keluaran=_balasan(
        "Penjelasan panjang.\nBaris terakhir yang diucapkan."))

    hasil = await otak.jalankan("apa saja")

    assert hasil.ringkasan == "Baris terakhir yang diucapkan."

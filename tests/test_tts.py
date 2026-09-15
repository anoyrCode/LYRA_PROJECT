import base64

import pytest

from lyra.tts import (BATAS_POTONGAN, BATAS_UTUH, jadikan_audio,
                      jadikan_data_uri, pecah_ucapan)

SUARA = "id-ID-ArdiNeural"


@pytest.mark.jaringan
async def test_menghasilkan_audio_tidak_kosong():
    data = await jadikan_audio("Halo, ini uji suara.", SUARA)
    assert isinstance(data, bytes)
    assert len(data) > 1000


async def test_teks_kosong_menghasilkan_kosong():
    assert await jadikan_audio("   ", SUARA) == b""


async def test_teks_none_aman():
    assert await jadikan_audio("", SUARA) == b""


@pytest.mark.jaringan
async def test_data_uri_bisa_dimainkan_browser():
    uri = await jadikan_data_uri("Halo.", SUARA)
    assert uri.startswith("data:audio/mpeg;base64,")
    isi = base64.b64decode(uri.split(",", 1)[1])
    # MP3 diawali penanda ID3 atau frame sync 0xFF.
    assert isi[:3] == b"ID3" or isi[0] == 0xFF


async def test_data_uri_kosong_kalau_tidak_ada_teks():
    assert await jadikan_data_uri("  ", SUARA) == ""


# ---------- memotong teks panjang jadi potongan audio ----------
#
# Tes mekanisme pemotongan memakai teks pendek supaya mudah dibaca, jadi
# `utuh=0` mematikan aturan "teks pendek tidak dipotong" di tes-tes itu.

def _tanpa_spasi(teks: str) -> str:
    return "".join(teks.split())


def test_teks_pendek_jadi_satu_potongan():
    """Kalimat penutup biasa tetap satu audio — terdengar persis seperti dulu."""
    assert pecah_ucapan("直したよ。") == ["直したよ。"]


def test_teks_kosong_tanpa_potongan():
    assert pecah_ucapan("") == []
    assert pecah_ucapan("  \n ") == []


def test_teks_sampai_batas_utuh_tidak_dipotong():
    """Mode `id` tidak boleh berubah sama sekali. Ringkasannya sampai 200 huruf
    (BATAS_RINGKASAN) dan dulu selalu satu MP3; kalimat seperti ini sempat
    terbelah jadi dua audio di tengah kata."""
    kalimat = ("Otomasi webnya gagal karena halaman tujuan tidak pernah selesai "
               "dimuat dan prosesnya berhenti sebelum sempat membuka halaman "
               "tujuan yang kamu minta tadi pagi")
    assert BATAS_POTONGAN < len(kalimat) <= BATAS_UTUH
    assert pecah_ucapan(kalimat) == [kalimat]


def test_potongan_berhenti_di_akhir_kalimat_jepang():
    kalimat = "夜の図書館で、古い時計が十二時を打った。"   # 20 huruf
    potongan = pecah_ucapan(kalimat * 10, batas=50, utuh=0)
    assert len(potongan) > 1
    assert all(p.endswith("。") for p in potongan)
    assert all(len(p) <= 50 for p in potongan)


def test_tidak_ada_kalimat_yang_hilang():
    """Potongan yang hilang berarti cerita yang meloncat tanpa tanda apa pun."""
    teks = ("昔、古い図書館があった。「誰?」と聞いた。\n"
            "返事はなかった! 地図だけが残っていた? " * 6)
    potongan = pecah_ucapan(teks, batas=40, utuh=0)
    assert _tanpa_spasi("".join(potongan)) == _tanpa_spasi(teks)


def test_kutip_penutup_ikut_kalimatnya():
    """Kalau 」 tertinggal di depan potongan berikutnya, TTS membuka potongan
    itu dengan jeda aneh."""
    potongan = pecah_ucapan("「そうだ。」と彼は言った。", batas=8, utuh=0)
    assert potongan == ["「そうだ。」", "と彼は言った。"]


def test_titik_di_dalam_kata_bukan_akhir_kalimat():
    """Kalimat Indonesia milik LYRA ikut lewat sini, dan titik di chrome.exe
    bukan akhir kalimat."""
    potongan = pecah_ucapan("Gagal buka: chrome.exe tidak ketemu. Coba lagi.",
                            batas=40, utuh=0)
    assert potongan == ["Gagal buka: chrome.exe tidak ketemu.", "Coba lagi."]


def test_baris_baru_jadi_batas_kalimat():
    """batas=7 sengaja tidak jatuh tepat di baris baru. Kalau aturan baris baru
    hilang, teks 8 huruf ini dipotong keras jadi '一行目\\n二行目' dan '。' —
    dengan batas=4 dulu, potongan keras kebetulan jatuh di tempat yang sama
    dan tesnya tetap lulus walau aturannya dihapus."""
    assert pecah_ucapan("一行目\n二行目。", batas=7, utuh=0) == ["一行目", "二行目。"]


def test_kalimat_panjang_tanpa_titik_dipotong_di_koma():
    teks = "、".join(["古い時計が鳴った"] * 12) + "。"
    potongan = pecah_ucapan(teks, batas=30, utuh=0)
    assert all(len(p) <= 30 for p in potongan)
    assert all(p.endswith(("、", "。")) for p in potongan)
    assert _tanpa_spasi("".join(potongan)) == _tanpa_spasi(teks)


def test_kalimat_tanpa_koma_dan_spasi_dipotong_keras_di_batas():
    potongan = pecah_ucapan("あ" * 70 + "。", batas=30, utuh=0)
    assert [len(p) for p in potongan] == [30, 30, 11]


def test_potong_keras_mundur_ke_spasi_terakhir():
    """Kalimat latin panjang tanpa koma dipotong di batas kata, bukan di tengah
    kata — alasan yang sama dengan ambil_ringkasan()."""
    kata = "halaman"
    teks = " ".join([kata] * 60) + "."
    potongan = pecah_ucapan(teks)
    assert len(potongan) > 1
    assert all(p.split(" ")[-1] in (kata, kata + ".") for p in potongan)
    assert _tanpa_spasi("".join(potongan)) == _tanpa_spasi(teks)


def test_potongan_tanpa_huruf_dibuang():
    """edge-tts menolak teks tanpa huruf dengan NoAudioReceived, dan satu
    potongan gagal menghentikan seluruh sisa bacaan. Dicoba 2026-09-16:
    '……。', '――', dan '」' semuanya ditolak."""
    teks = "あ" * 148 + "。" + "……。" + "い" * 148 + "。"
    potongan = pecah_ucapan(teks)
    assert all(any(c.isalnum() for c in p) for p in potongan)
    assert "".join(potongan).count("あ") == 148
    assert "".join(potongan).count("い") == 148


def test_batas_bawaan_dipakai():
    assert all(len(p) <= BATAS_POTONGAN for p in pecah_ucapan("夜。" * 200))

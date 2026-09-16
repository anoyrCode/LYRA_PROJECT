"""Menentukan APA yang keluar dari speaker, terpisah dari apa yang di layar.

KENAPA ADA: pengguna ingin mendengar LYRA berbahasa Jepang sementara layarnya
tetap bahasa Indonesia. edge-tts membaca teks APA ADANYA menurut fonetik
bahasa suaranya — jadi mengganti nama suara saja tidak menghasilkan bahasa
Jepang, melainkan bahasa Indonesia yang dilafalkan salah.

Karena itu kalimat Jepangnya harus benar-benar ada sebagai teks. Sumbernya
dua, dan keduanya diurus di sini:

1. Jawaban model. Ia MENGUSULKAN kalimat penutupnya lewat penanda
   [UCAP jepang | indonesia] — pola yang sama persis dengan [CATAT ...],
   [BUKA ...] dan [WEB ...]: teks biasa, bukan pemanggilan tool, jadi tidak
   ada akses baru yang dibuka. Kedua bahasa sengaja berada di dalam SATU
   penanda supaya layar dan speaker tidak bisa menyimpang — lihat pisahkan()
   untuk dua kejadian yang membuktikan kenapa itu perlu.
2. Kalimat milik LYRA sendiri ("Tidak terdengar.", permintaan izin). Model
   tidak pernah melihat kalimat-kalimat ini, jadi terjemahannya ditulis di
   sini. Justru inilah yang paling sering terdengar pengguna — melewatkannya
   berarti suara rusak di kejadian yang paling sering, bukan yang paling
   jarang.

Modul ini hanya tahu bahasa Jepang. Teks Indonesia dikembalikan apa adanya,
sehingga saklar `[suara] bahasa = "id"` benar-benar tidak mengubah perilaku
apa pun — bukan sekadar melewati terjemahan yang kebetulan sama.
"""
from __future__ import annotations

import re

# "[UCAP 直したよ | Udah kok]" — apa yang benar-benar diucapkan.
#
# Bentuk polanya menyalin buka.py, termasuk alasannya: TIDAK diikat ^...$
# supaya penanda di tengah kalimat tetap terbuang (kalau tidak, TTS
# membacakan "kurung siku UCAP" keras-keras).
#
# Isinya boleh melintasi baris — versi ucapan jawaban panjang ditulis
# berparagraf — tapi tidak boleh memuat `[` maupun `]`. Tanpa larangan `[`,
# `[UCAP` yang lupa ditutup menelan seluruh teks sampai `]` berikutnya di mana
# pun, termasuk "[42]" tiga paragraf di bawahnya. Larangan yang sama membuat
# dua penanda tidak bisa menyatu jadi satu kalimat ngawur.
#
# Sesudah UCAP dipakai `(?![A-Za-z0-9_])`, bukan `\b`. `\b` menganggap huruf
# Jepang sebagai huruf kata, jadi "[UCAPテスト" tidak punya batas kata dan
# seluruh penanda lolos tak terbaca — sekarang itu berarti seluruh versi
# ucapan hilang. Larangan huruf latin tetap menjaga "[UCAPAN ...]".
_PENANDA = re.compile(r"\[UCAP(?![A-Za-z0-9_])([^\[\]]*)\]", re.IGNORECASE)

# Pemisah kedua bahasa di dalam penanda. Bentuk lebar "｜" ikut diterima:
# model yang sedang menulis bahasa Jepang gampang memakainya tanpa sadar,
# dan penanda yang tidak terbaca berarti kalimat layarnya hilang diam-diam.
_PEMISAH = re.compile(r"\s*[|｜]\s*")

# Pengganti sementara penanda selagi teks dibersihkan. Penanda kini bisa
# melintasi baris, jadi baris mana yang tadinya berisi penanda tidak bisa lagi
# ditentukan dengan membandingkan baris sebelum dan sesudah. NUL tidak pernah
# muncul di jawaban model.
_BEKAS = "\x00"

# Penyelamat kalau pola ketat di atas tidak cocok sama sekali — isi penandanya
# memuat kurung siku, padahal model sudah dilarang menulisnya. Tanpa ini
# penanda bocor mentah ke layar dan SELURUH ucapan hilang. Dibaca dari "[UCAP"
# TERAKHIR sampai "]" TERAKHIR; teks sesudah penanda ikut tertelan kalau ia
# memuat "]", dan itu risiko yang diterima — aturannya penanda ada di paling
# akhir jawaban.
_AWALAN = re.compile(r"\[UCAP(?![A-Za-z0-9_])", re.IGNORECASE)
_LONGGAR = re.compile(r"\[UCAP(?![A-Za-z0-9_])(.*)\]",
                      re.IGNORECASE | re.DOTALL)


def _longgar(jawaban: str) -> re.Match | None:
    """Baca penanda TERAKHIR secara longgar, sampai `]` terakhir.

    Dipakai hanya kalau pola ketatnya tidak menemukan apa pun — lihat _LONGGAR.
    """
    awal = None
    for cocok in _AWALAN.finditer(jawaban):
        awal = cocok
    if awal is None:
        return None
    return _LONGGAR.search(jawaban, awal.start())

# Kalimat tetap milik LYRA, bukan milik model. Kuncinya dipakai di main.py
# dan ear.py; teks Indonesianya tetap tinggal di sana supaya kode itu masih
# bisa dibaca tanpa membuka berkas ini.
#
# Nadanya sengaja bentuk biasa (だ/よ/ね), bukan bentuk sopan です・ます —
# watak.md menyuruh LYRA bicara seperti teman dekat, dan bentuk sopan
# terdengar seperti pengumuman stasiun.
SISTEM_JA = {
    "tidak_terdengar": "聞こえなかったよ。",
    "terlalu_lama": "時間かかりすぎたから止めたよ。",
    "gagal": "エラーが出たよ。画面を見てね。",
    "gagal_buka": "開けなかったよ。画面を見てね。",
    "web_tak_bisa": "ブラウザが使えなかったよ。",
    "web_gagal": "ブラウザの操作が途中で失敗したよ。",
    "web_selesai": "ブラウザの操作が終わったよ。画面を見てね。",
    # Dipakai kalau model lupa menulis [UCAP ...]. Kalimat Indonesianya tidak
    # bisa dipakai sebagai cadangan — itu justru bunyi rusak yang dihindari
    # seluruh modul ini. Isinya hilang dari speaker, tapi jawaban lengkapnya
    # tetap ada di layar.
    "cadangan": "画面を見てね。",
}

# Permintaan izin. Kalimat utuh, bukan potongan: bentuk "Boleh ... ?" milik
# ear.py tidak punya padanan yang bisa disusun potong-potong dalam bahasa
# Jepang.
IZIN_JA = {
    "Bash": "このコマンド実行してもいい？",
    "Write": "プロジェクトの外にファイル作ってもいい？",
    "Edit": "プロジェクトの外のファイル変えてもいい？",
    "WebFetch": "このアドレス開いてもいい？",
    "WebSearch": "ネットで検索してもいい？",
    "BukaSitus": "このサイト開いてもいい？",
    "KlikTombol": "このボタン押してもいい？",
}


def pisahkan(jawaban: str) -> tuple[str, str, str]:
    """Pisahkan penanda [UCAP jepang | indonesia] dari teks jawaban.

    Kembalikan tiga hal: teks bersih untuk panel detail, versi ucapan
    berbahasa Jepang untuk speaker, dan kalimat penutup Indonesia untuk layar.

    Sisi Jepangnya SELURUH jawaban versi ucapan, bukan satu kalimat — pengguna
    ingin jawaban panjang dibacakan utuh (2026-09-15). Karena itu ia boleh
    berbaris-baris, dan pemisahnya adalah `|` yang TERAKHIR: sisi kiri yang
    panjang lebih mungkin memuat `|` daripada kalimat penutup yang pendek.

    KENAPA KEDUANYA DI DALAM SATU PENANDA: layar dan speaker harus mengatakan
    hal yang sama, dan selama keduanya ditulis terpisah model bebas membuatnya
    berbeda. Terbukti dua kali. 2026-09-10 14:29:29 model menaruh penanda di
    tengah lalu menulis satu baris lagi sesudahnya, jadi layar mengambil baris
    ekor itu. Lalu 2026-09-11 06:38:51 model malah tidak menulis kalimat
    penutup Indonesia sama sekali — ia mengakhiri jawaban dengan butir daftar,
    dan `ambil_ringkasan()` mengambil butir nomor 5 sementara speaker
    mengucapkan ringkasan seluruh jawaban.

    Sebabnya wajar: watak.md menuntut kalimat terakhir pendek KARENA kalimat
    itu yang diucapkan. Begitu ucapannya pindah ke penanda ini, alasan itu
    hilang dan disiplinnya ikut hilang. Satu penanda berisi keduanya
    mengembalikan sifat lama — hanya ada SATU kalimat penutup, cuma sekarang
    dalam dua bahasa.

    Kalimat Indonesianya menggantikan penanda di teks bersih, supaya jawaban
    di panel detail tidak berakhir menggantung di tengah daftar.

    Tanpa pemisah, seluruh isinya dianggap Jepang dan kalimat Indonesianya
    kosong — pemanggil jatuh ke cara lama, bukan menampilkan layar kosong.

    Kalau ada lebih dari satu penanda, yang TERAKHIR dipakai — alasannya sama
    dengan ambil_ringkasan() yang mengambil baris terakhir: kalimat penutup
    ada di bawah.
    """
    jepang = ""
    indonesia = ""

    cocokan = list(_PENANDA.finditer(jawaban))
    if not cocokan:
        longgar = _longgar(jawaban)
        if longgar is not None:
            cocokan = [longgar]

    potongan: list[str] = []
    akhir = 0
    for nomor, cocok in enumerate(cocokan):
        isi = cocok.group(1).strip()
        if isi:
            jepang, indo_ini = _belah(isi)
            # Sisi Indonesia yang kosong TIDAK menimpa yang sudah ada. Penanda
            # terakhir yang lupa sisi Indonesianya akan membuat ambil_ringkasan()
            # jatuh ke baris tengah jawaban, dan layar lalu mengatakan hal yang
            # berbeda dari speaker — kejadian 2026-09-10 yang jadi alasan modul
            # ini ada.
            indonesia = indo_ini or indonesia
        # Hanya penanda TERAKHIR yang meninggalkan kalimatnya di teks bersih:
        # yang tampil di layar cuma kalimat itu, jadi panel detail tidak boleh
        # ikut menampilkan kalimat penanda sebelumnya.
        ganti = indonesia if nomor == len(cocokan) - 1 else ""
        potongan.append(jawaban[akhir:cocok.start()])
        potongan.append(_BEKAS + ganti + _BEKAS)
        akhir = cocok.end()
    potongan.append(jawaban[akhir:])

    baris_bersih: list[str] = []
    for baris in "".join(potongan).splitlines():
        if _BEKAS not in baris:           # tidak ada penanda di baris ini
            baris_bersih.append(baris)
            continue
        sisa = baris.replace(_BEKAS, "").strip()
        if sisa:                          # kalimat Indonesianya, atau sisanya
            baris_bersih.append(sisa)

    return "\n".join(baris_bersih).strip(), jepang, indonesia


def _belah(isi: str) -> tuple[str, str]:
    """Belah isi penanda di pemisah TERAKHIR jadi (jepang, indonesia).

    Sisi Indonesia diratakan jadi satu baris: ia tampil sebagai satu kalimat
    di layar dan masuk log yang dibaca per baris.
    """
    pemisah = list(_PEMISAH.finditer(isi))
    if not pemisah:
        return isi, ""
    akhir = pemisah[-1]
    return isi[:akhir.start()].strip(), " ".join(isi[akhir.end():].split())


def untuk_speaker(kalimat: str, bahasa: str, ringkasan: str) -> str:
    """Pilih apa yang benar-benar diucapkan, dari dua calon yang tersedia.

    `kalimat` adalah isi penanda [UCAP ...] kalau model menulisnya, `ringkasan`
    kalimat Indonesia yang tampil di layar.

    Penanda itu hanya dihormati saat bahasa suaranya memang bukan Indonesia.
    Kalau tidak, model yang menulis [UCAP ...] tanpa diminta — misalnya karena
    percakapan sebelumnya menyinggung bahasa Jepang — bisa membuat LYRA
    berbicara Jepang padahal saklarnya mati.
    """
    if bahasa != "ja":
        return ringkasan
    return kalimat or sistem("cadangan", bahasa, ringkasan)


def sistem(kunci: str, bahasa: str, asli: str) -> str:
    """Kalimat milik LYRA sendiri, dalam bahasa yang sedang dipakai.

    `asli` adalah kalimat Indonesianya, dan ia yang dikembalikan kalau
    bahasanya bukan Jepang — termasuk kalau kuncinya salah ketik. Kunci yang
    tidak dikenal tidak boleh membuat LYRA bisu.
    """
    if bahasa != "ja":
        return asli
    return SISTEM_JA.get(kunci, asli)


def izin(tool: str, bahasa: str, asli: str) -> str:
    """Permintaan izin untuk satu tool, dalam bahasa yang sedang dipakai.

    Tool yang tidak dikenal tetap disebut namanya, dengan pertimbangan yang
    sama seperti _ucapan_izin() di ear.py: lebih baik menyebut nama internal
    daripada menanyakan sesuatu tanpa menyebut apa.
    """
    if bahasa != "ja":
        return asli
    return IZIN_JA.get(tool, f"{tool}を使ってもいい？")

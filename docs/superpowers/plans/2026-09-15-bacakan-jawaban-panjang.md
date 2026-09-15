# Membacakan Jawaban Panjang Lewat Suara Jepang — Rencana Implementasi

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Saat `[suara] bahasa = "ja"`, LYRA membacakan seluruh jawabannya lewat speaker (kode, path, URL, dan perintah terminal dilewati), dan bacaan berhenti begitu pengguna mulai memberi perintah.

**Architecture:** Sisi Jepang penanda `[UCAP jepang | indonesia]` diperluas dari satu kalimat jadi seluruh jawaban versi ucapan. Python memecahnya per ~150 huruf dan mengirim audio potongan demi potongan dari tugas latar, bernomor bacaan. Halaman memutar potongan berurutan dan menolak potongan milik bacaan yang sudah dipotong.

**Tech Stack:** Python 3.13, asyncio, edge-tts, pytest (`asyncio_mode = auto`), JavaScript di `lyra/ear_page.html`, Chrome headless lewat DevTools Protocol (`tools/periksa_halaman.py`).

**Spec:** `docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md` — baca lebih dulu; rencana ini berargumen dari sana.

## Global Constraints

- Mode `[suara] bahasa = "id"` tidak berubah sama sekali; `config/watak.md` tidak disentuh.
- Kedua bahasa tetap SATU penanda `[UCAP jepang | indonesia]`.
- Tidak ada dependensi baru. Claude tetap read-only: `TOOL_DIPAKAI` tetap `["Read", "Glob", "Grep"]`.
- `BATAS_POTONGAN = 150` huruf.
- Komentar dan docstring berbahasa Indonesia dan menjelaskan KENAPA, seperti kode di sekitarnya.
- Skrip `ear_page.html` tetap tiga blok terpisah; semua perubahan halaman hanya di blok pertama (otak halaman).
- Tes: `.\.venv\Scripts\python.exe -m pytest` (PowerShell). Di awal rencana: 449 tes, semua lulus.
- Kerja langsung di `main`, satu commit per task. Jangan push — `/code-review` dulu sebelum menawarkan push.
- Proses Chrome headless dimatikan dengan `taskkill /PID <pid> /T /F`, bukan `terminate()`.
- Task 4 (Python mengirim potongan) dan Task 5 (halaman memutar antrean) harus sama-sama selesai sebelum LYRA dinyalakan ulang. Di antara keduanya halaman lama memotong tiap potongan dengan potongan berikutnya.
- Kalau port 8765/8766 sedang dipakai, itu kemungkinan LYRA milik pengguna. **Jangan matikan tanpa bertanya.**

---

### Task 1: `ucapan.pisahkan()` — penanda berbaris banyak, dibelah di pemisah terakhir

**Files:**
- Modify: `lyra/ucapan.py:31-42` (pola penanda dan pemisah), `lyra/ucapan.py:80-133` (`pisahkan`)
- Modify: `docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md` bagian 6.2 butir 1
- Test: `tests/test_ucapan.py`, `tests/test_agent.py`

**Interfaces:**
- Consumes: —
- Produces: `ucapan.pisahkan(jawaban: str) -> tuple[str, str, str]` — tanda tangan tidak berubah. Nilai kedua (Jepang) kini boleh memuat `"\n"`; nilai ketiga (Indonesia) selalu satu baris.

- [x] **Step 1: Tulis tes yang gagal**

Tambahkan di `tests/test_ucapan.py`, tepat sesudah `test_baris_setelah_penanda_tidak_menggeser_kalimat_layar` (sebelum komentar `# ---------- kalimat milik LYRA sendiri ----------`):

```python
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
```

Tambahkan di `tests/test_agent.py`, tepat sesudah `test_penanda_ucap_disembunyikan_selagi_diketik`:

```python
def test_penanda_ucap_berbaris_banyak_disembunyikan_selagi_diketik():
    """Versi ucapan jawaban panjang diketik berbaris-baris, dan selama belum
    ditutup ia tidak boleh berkelebat di layar."""
    assert bersihkan_tumbuh("Beres.\n[UCAP 一行目。\n二行目") == "Beres."
```

- [x] **Step 2: Jalankan, pastikan dua tes baru gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ucapan.py tests/test_agent.py -v -k "berbaris_banyak or pemisah_yang_dipakai or tidak_ditutup"`

Expected:
- `test_penanda_berbaris_banyak_terbaca_utuh` FAILED (`jepang` kosong)
- `test_pemisah_yang_dipakai_adalah_yang_terakhir` FAILED (`jepang == "はい"`)
- `test_penanda_yang_tidak_ditutup_tidak_menelan_baris_berikutnya` PASSED — penjaga: lulus dengan pengurai per baris, dan harus tetap lulus sesudah pengurai dipindah ke seluruh teks
- `test_penanda_ucap_berbaris_banyak_disembunyikan_selagi_diketik` PASSED — penjaga yang sama untuk `bersihkan_tumbuh()`

- [x] **Step 3: Ganti pola penanda**

Di `lyra/ucapan.py`, ganti blok ini:

```python
# "[UCAP 直したよ]" — kalimat yang benar-benar diucapkan.
#
# Bentuk polanya menyalin buka.py, termasuk alasannya: TIDAK diikat ^...$
# supaya penanda di tengah kalimat tetap terbuang (kalau tidak, TTS
# membacakan "kurung siku UCAP" keras-keras), dan `[^\]]*` yang tidak rakus
# supaya dua penanda dalam satu baris tidak menyatu jadi satu kalimat ngawur.
_PENANDA = re.compile(r"\[UCAP\b([^\]]*)\]", re.IGNORECASE)
```

dengan:

```python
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
_PENANDA = re.compile(r"\[UCAP\b([^\[\]]*)\]", re.IGNORECASE)
```

Lalu, tepat sesudah baris `_PEMISAH = re.compile(r"\s*[|｜]\s*")`, tambahkan:

```python

# Pengganti sementara penanda selagi teks dibersihkan. Penanda kini bisa
# melintasi baris, jadi baris mana yang tadinya berisi penanda tidak bisa lagi
# ditentukan dengan membandingkan baris sebelum dan sesudah. NUL tidak pernah
# muncul di jawaban model.
_BEKAS = "\x00"
```

- [x] **Step 4: Ganti `pisahkan()` dan tambahkan `_belah()`**

Ganti seluruh fungsi `pisahkan` (dari `def pisahkan(` sampai `return "\n".join(baris_bersih).strip(), jepang, indonesia`) dengan:

```python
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

    def ambil(cocok: re.Match) -> str:
        nonlocal jepang, indonesia
        isi = cocok.group(1).strip()
        if not isi:
            return _BEKAS
        jepang, indonesia = _belah(isi)
        return _BEKAS + indonesia + _BEKAS

    baris_bersih: list[str] = []
    for baris in _PENANDA.sub(ambil, jawaban).splitlines():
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
```

- [x] **Step 5: Samakan spec dengan pola yang dipakai**

Di spec bagian 6.2, ganti butir 1:

```markdown
1. **Penanda boleh melintasi baris.** Sekarang teks diurai per baris, jadi
   penanda yang isinya berbaris-baris tidak tertangkap sama sekali — dan
   seluruh versi ucapan ikut tampil mentah di panel detail. Penguraian
   dipindah ke seluruh teks. Pola `[^\]]*` sudah menerima baris baru begitu
   diterapkan ke teks utuh; perilaku "baris yang isinya cuma penanda dibuang"
   dipertahankan.
```

dengan:

```markdown
1. **Penanda boleh melintasi baris.** Sekarang teks diurai per baris, jadi
   penanda yang isinya berbaris-baris tidak tertangkap sama sekali — dan
   seluruh versi ucapan ikut tampil mentah di panel detail. Penguraian
   dipindah ke seluruh teks, dengan pola isi `[^\[\]]*`: baris baru diterima,
   `[` tidak. Tanpa larangan itu, `[UCAP` yang lupa ditutup menelan teks
   sampai `]` berikutnya di mana pun. Perilaku "baris yang isinya cuma
   penanda dibuang" dipertahankan.
```

- [x] **Step 6: Jalankan tes yang terkait, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ucapan.py tests/test_agent.py tests/test_alur.py -v`
Expected: semua PASSED, termasuk 23 tes lama di `test_ucapan.py`.

- [x] **Step 7: Commit**

```bash
git add lyra/ucapan.py tests/test_ucapan.py tests/test_agent.py docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md
git commit -m "feat: penanda UCAP boleh berbaris banyak, dibelah di pemisah terakhir"
```

### Task 2: Instruksi model — sisi Jepang jadi seluruh jawaban versi ucapan

**Files:**
- Modify: `lyra/agent.py:310-347` (blok `if self.konfig.bahasa_suara == "ja":` di `_siapkan_prompt`)
- Test: `tests/test_agent.py`

**Interfaces:**
- Consumes: `ucapan.pisahkan()` dari Task 1 (dipakai tes untuk mengurai contoh di prompt)
- Produces: isi `config/watak_gabungan.md` yang baru saat `bahasa_suara == "ja"`. Contoh jawaban panjangnya WAJIB jadi penanda `[UCAP` terakhir di prompt.

- [x] **Step 1: Tulis tes yang gagal**

Di `tests/test_agent.py`, tambahkan impor di bawah impor `from lyra.agent import (...)`:

```python
from lyra import ucapan
```

Lalu tambahkan tepat sesudah `test_bahasa_jepang_menyisipkan_instruksi_ucap`:

```python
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
    assert "Jangan menulis `[` atau `]` di sisi kiri" in datar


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
```

- [x] **Step 2: Jalankan, pastikan keduanya gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v -k "instruksi_jepang"`
Expected: kedua tes FAILED — `"seluruh jawabanmu"` belum ada, dan penanda terakhir di prompt lama adalah contoh satu kalimat (`"\n" not in jepang`).

- [x] **Step 3: Tulis ulang blok instruksi Jepang**

Di `lyra/agent.py`, ganti seluruh blok mulai `        if self.konfig.bahasa_suara == "ja":` sampai penutup `(ファイル, バグ)."""")` (baris 310-347) dengan:

````python
        if self.konfig.bahasa_suara == "ja":
            # Sisi kiri penanda adalah SELURUH jawaban versi ucapan, bukan satu
            # kalimat: pengguna ingin jawaban panjang dibacakan utuh
            # (2026-09-15). Contoh panjangnya sengaja penanda TERAKHIR di
            # prompt — tes mengurainya dengan ucapan.pisahkan() untuk memastikan
            # contoh itu sendiri menaati aturannya.
            bagian.append("""## Suara keluar dalam bahasa Jepang, dan membacakan SELURUH jawabanmu

Penjelasanmu tetap bahasa Indonesia — itu yang dibaca pengguna di layar.
Tapi speaker tidak lagi cuma mengucapkan kalimat penutup: ia membacakan
**seluruh jawabanmu** dalam bahasa Jepang. Karena itu setiap jawaban diakhiri
satu penanda berisi DUA bahasa, dipisah tanda `|`:

    [UCAP seluruh jawabanmu versi ucapan, bahasa Jepang | kalimat penutup bahasa Indonesia]

Yang kiri dibacakan lewat speaker. Yang kanan muncul di layar sebagai kalimat
penutup.

Jawaban pendek — kiri dan kanan sama-sama satu kalimat:

    Aku nggak nemu bagian kodenya, jadi angkanya belum bisa kusebut.

    [UCAP その部分のコードは見つからなかったよ。 | Bagian kodenya nggak ketemu.]

Jawaban panjang — sisi kiri berisi semuanya, diceritakan ulang untuk didengar:

    Ada dua penyebab kenapa tesnya gagal:

    1. Nama fungsinya salah ketik di `lyra/agent.py`.
    2. Tesnya masih memanggil nama lama:

    ```python
    ambil_ringkasn(detail)
    ```

    [UCAP テストが落ちた原因は二つあるよ。
    まず、関数の名前にタイプミスがあった。
    次に、テストがまだ古い名前を呼んでた。コードは画面を見てね。
    両方直せば通るはずだよ。 | Dua-duanya salah ketik nama fungsi.]

Aturannya:

- **Sisi kiri adalah seluruh jawabanmu, bukan ringkasan.** Semua yang kamu
  tulis di layar — penjelasan, cerita, daftar — ada di situ, diakhiri kalimat
  penutup yang sama maksudnya dengan sisi kanan.
- **Aturan kalimat penutup di atas (maksimal 15 kata, satu kalimat) hanya
  berlaku untuk sisi KANAN.** Sisi kiri boleh sepanjang jawabanmu.
- **Kode, path berkas, URL, dan perintah terminal jangan masuk sisi kiri.**
  Dibacakan huruf per huruf, semuanya tidak bisa dimengerti. Ganti dengan
  frasa pendek seperti 「コードは画面を見てね」.
- **Daftar diubah jadi kalimat** (まず…、次に…、最後に…), jangan dibacakan
  sebagai butir bernomor.
- **Jangan menulis `[` atau `]` di sisi kiri, dan jangan `|` di sisi kanan.**
  Kurung siku menutup penanda terlalu cepat, dan `|` yang terakhir adalah
  pemisah kedua sisi.
- **Penanda ini bagian paling akhir jawabanmu,** boleh berbaris-baris. Jangan
  menulis apa pun sesudahnya. Penanda lain ([CATAT], [BUKA], [WEB]) tetap
  ditaruh sebelumnya dan tidak disebut di sisi kiri.
- **Selalu ada, di setiap jawaban.** Tanpa sisi kiri tidak ada yang bisa
  diucapkan; tanpa sisi kanan layar menampilkan potongan jawaban yang salah.
- Sisi Jepang pakai huruf Jepang biasa — kanji dan kana. **Jangan romaji**:
  pembaca suaranya melafalkannya sebagai bahasa Inggris. Nama diri seperti
  LYRA pun tulis katakana (ライラ).
- Nadanya santai seperti sisi Indonesianya: bentuk biasa (だ・だよ・ね),
  bukan bentuk sopan です・ます yang terdengar seperti pengumuman stasiun.
- Terjemahan maksudnya, bukan kata per kata. Istilah teknis yang memang
  dipakai orang Jepang boleh tetap katakana (ファイル, バグ).""")
````

Jangan menambah penanda `[UCAP` apa pun sesudah contoh panjang — tes Step 1 bergantung pada urutan itu, dan docstring tesnya menjelaskan kenapa.

- [x] **Step 4: Jalankan, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v`
Expected: semua PASSED, termasuk `test_bahasa_jepang_menyisipkan_instruksi_ucap` dan `test_bahasa_indonesia_tidak_menyisipkan_instruksi_apa_pun`.

- [x] **Step 5: Commit**

```bash
git add lyra/agent.py tests/test_agent.py
git commit -m "feat: model menulis seluruh jawaban versi ucapan di sisi Jepang"
```

### Task 3: `tts.pecah_ucapan()` — potongan audio per kalimat

**Files:**
- Modify: `lyra/tts.py` (docstring modul, impor `re`, konstanta dan tiga fungsi baru)
- Test: `tests/test_tts.py`

**Interfaces:**
- Consumes: —
- Produces: `tts.BATAS_POTONGAN: int = 150` dan `tts.pecah_ucapan(teks: str, batas: int = BATAS_POTONGAN) -> list[str]`. Setiap potongan panjangnya ≤ `batas`; teks kosong menghasilkan `[]`.

- [x] **Step 1: Tulis tes yang gagal**

Di `tests/test_tts.py`, ganti baris impor

```python
from lyra.tts import jadikan_audio, jadikan_data_uri
```

dengan

```python
from lyra.tts import BATAS_POTONGAN, jadikan_audio, jadikan_data_uri, pecah_ucapan
```

Lalu tambahkan di akhir berkas:

```python
# ---------- memotong teks panjang jadi potongan audio ----------

def _tanpa_spasi(teks: str) -> str:
    return "".join(teks.split())


def test_teks_pendek_jadi_satu_potongan():
    """Kalimat penutup biasa tetap satu audio — terdengar persis seperti dulu."""
    assert pecah_ucapan("直したよ。") == ["直したよ。"]


def test_teks_kosong_tanpa_potongan():
    assert pecah_ucapan("") == []
    assert pecah_ucapan("  \n ") == []


def test_potongan_berhenti_di_akhir_kalimat_jepang():
    kalimat = "夜の図書館で、古い時計が十二時を打った。"   # 20 huruf
    potongan = pecah_ucapan(kalimat * 10, batas=50)
    assert len(potongan) > 1
    assert all(p.endswith("。") for p in potongan)
    assert all(len(p) <= 50 for p in potongan)


def test_tidak_ada_kalimat_yang_hilang():
    """Potongan yang hilang berarti cerita yang meloncat tanpa tanda apa pun."""
    teks = ("昔、古い図書館があった。「誰?」と聞いた。\n"
            "返事はなかった! 地図だけが残っていた? " * 6)
    potongan = pecah_ucapan(teks, batas=40)
    assert _tanpa_spasi("".join(potongan)) == _tanpa_spasi(teks)


def test_kutip_penutup_ikut_kalimatnya():
    """Kalau 」 tertinggal di depan potongan berikutnya, TTS membuka potongan
    itu dengan jeda aneh."""
    potongan = pecah_ucapan("「そうだ。」と彼は言った。", batas=8)
    assert potongan == ["「そうだ。」", "と彼は言った。"]


def test_titik_di_dalam_kata_bukan_akhir_kalimat():
    """Kalimat Indonesia milik LYRA ikut lewat sini, dan titik di chrome.exe
    bukan akhir kalimat."""
    potongan = pecah_ucapan("Gagal buka: chrome.exe tidak ketemu. Coba lagi.",
                            batas=40)
    assert potongan == ["Gagal buka: chrome.exe tidak ketemu.", "Coba lagi."]


def test_baris_baru_jadi_batas_kalimat():
    assert pecah_ucapan("一行目\n二行目", batas=4) == ["一行目", "二行目"]


def test_kalimat_panjang_tanpa_titik_dipotong_di_koma():
    teks = "、".join(["古い時計が鳴った"] * 12) + "。"
    potongan = pecah_ucapan(teks, batas=30)
    assert all(len(p) <= 30 for p in potongan)
    assert all(p.endswith(("、", "。")) for p in potongan)
    assert _tanpa_spasi("".join(potongan)) == _tanpa_spasi(teks)


def test_kalimat_tanpa_koma_dipotong_keras_di_batas():
    assert [len(p) for p in pecah_ucapan("あ" * 70 + "。", batas=30)] == [30, 30, 11]


def test_batas_bawaan_dipakai():
    assert all(len(p) <= BATAS_POTONGAN for p in pecah_ucapan("夜。" * 200))
```

- [x] **Step 2: Jalankan, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_tts.py -v -m "not jaringan"`
Expected: gagal dikumpulkan dengan `ImportError: cannot import name 'BATAS_POTONGAN'`.

- [x] **Step 3: Tulis implementasinya**

Di `lyra/tts.py`, tambahkan paragraf ini di akhir docstring modul (sebelum `"""` penutup):

```python

Teks panjang dipotong dulu per kalimat (pecah_ucapan), lalu audionya dibuat
dan dikirim potongan demi potongan — lihat Tampilan.ucapkan() di ui.py.
```

Ganti blok impor

```python
import base64

import edge_tts
```

dengan

```python
import base64
import re

import edge_tts

# Batas satu potongan audio, dalam huruf.
#
# Diukur 2026-09-15 dengan ja-JP-NanamiNeural: 312 huruf selesai dibuat dalam
# 3,8 detik, 1.248 huruf baru selesai setelah 18,5 detik — dan audio baru bisa
# dikirim ke browser setelah selesai. Potongan sependek ini selesai dalam
# satu-dua detik, jadi bacaan panjang mulai terdengar tak lama setelah
# jawabannya ada.
BATAS_POTONGAN = 150

# Akhir kalimat: tanda baca Jepang dan Latin (beserta kurung atau kutip
# penutup yang menempel), baris baru, dan titik yang diikuti spasi atau akhir
# teks. Syarat titik itu karena kalimat Indonesia milik LYRA juga lewat sini —
# titik di "chrome.exe" bukan akhir kalimat.
_AKHIR_KALIMAT = re.compile(r"[。！？!?]+[」』）)]*|\.+(?=\s|$)|\n")

# Tempat memotong kalimat yang sendirian sudah melebihi batas.
_KOMA = "、,，"
```

Lalu tambahkan di akhir berkas:

```python


def pecah_ucapan(teks: str, batas: int = BATAS_POTONGAN) -> list[str]:
    """Pecah teks jadi potongan untuk dibuat audionya satu per satu.

    KENAPA: audio edge-tts baru bisa dikirim setelah seluruhnya jadi, jadi satu
    MP3 utuh untuk jawaban panjang berarti hening belasan detik. Dipotong,
    potongan pertama terdengar dalam satu-dua detik dan sisanya dibuat selagi
    yang pertama diputar — edge-tts membuat audio sekitar 12 kali lebih cepat
    dari lama audionya (diukur 2026-09-15).

    Potongan berhenti di akhir kalimat, bukan di huruf ke-N, dengan alasan
    yang sama seperti ambil_ringkasan(): suara yang putus di tengah kata
    langsung terasa rusak. Hanya kalimat yang sendirian melebihi batas yang
    dipotong di koma, dan yang tanpa koma dipotong keras.
    """
    potongan: list[str] = []
    kini = ""
    for kalimat in _kalimat(teks or ""):
        for bagian in _pecah_panjang(kalimat, batas):
            if kini and len(kini) + 1 + len(bagian) > batas:
                potongan.append(kini)
                kini = bagian
            else:
                kini = f"{kini} {bagian}" if kini else bagian
    if kini:
        potongan.append(kini)
    return potongan


def _kalimat(teks: str) -> list[str]:
    """Pecah teks di akhir kalimat. Tanda bacanya ikut kalimat di depannya."""
    hasil: list[str] = []
    awal = 0
    for cocok in _AKHIR_KALIMAT.finditer(teks):
        kalimat = teks[awal:cocok.end()].strip()
        if kalimat:
            hasil.append(kalimat)
        awal = cocok.end()
    sisa = teks[awal:].strip()
    if sisa:
        hasil.append(sisa)
    return hasil


def _pecah_panjang(kalimat: str, batas: int) -> list[str]:
    """Kalimat yang sendirian melebihi batas: potong di koma, lalu keras."""
    hasil: list[str] = []
    while len(kalimat) > batas:
        jeda = max(kalimat[:batas].rfind(k) for k in _KOMA)
        titik = jeda + 1 if jeda > 0 else batas
        hasil.append(kalimat[:titik].strip())
        kalimat = kalimat[titik:].strip()
    if kalimat:
        hasil.append(kalimat)
    return hasil
```

- [x] **Step 4: Jalankan, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_tts.py -v -m "not jaringan"`
Expected: semua PASSED.

- [x] **Step 5: Commit**

```bash
git add lyra/tts.py tests/test_tts.py
git commit -m "feat: pecah teks ucapan per kalimat untuk audio bertahap"
```

### Task 4: `Tampilan.ucapkan()` di latar, bernomor bacaan

**Files:**
- Modify: `lyra/ui.py:16-19` (impor), `lyra/ui.py:34-37` (`__init__`), `lyra/ui.py:209-220` (`ucapkan`)
- Test: `tests/test_ui.py`

**Interfaces:**
- Consumes: `tts.pecah_ucapan(teks) -> list[str]` dari Task 3
- Produces:
  - `async Tampilan.ucapkan(teks: str, suara: str) -> None` — tanda tangan tidak berubah, tapi kini kembali sebelum audio jadi.
  - `Tampilan.hentikan_suara() -> None` — sinkron, aman dipanggil kapan saja.
  - Pesan ke halaman: `{"bacaan": n}` lebih dulu, lalu `{"suara": "<data uri>", "bacaan": n}` per potongan, berurutan. `n` terus naik selama umur proses, mulai dari 1.

> Jangan nyalakan ulang LYRA sesudah task ini sebelum Task 5 selesai (lihat Global Constraints).

- [x] **Step 1: Tulis tes yang gagal**

Di `tests/test_ui.py`, ganti dua baris impor teratas

```python
from datetime import date, datetime

```

dengan

```python
import asyncio
from datetime import date, datetime

from lyra import ui
```

Lalu tambahkan di akhir berkas:

```python
# ---------- bacaan suara di latar ----------

class TtsPalsu:
    """Pengganti edge-tts: tanpa jaringan, dan bisa ditahan di tengah jalan."""

    def __init__(self, gagal_pada: str | None = None):
        self.dibuat: list[str] = []
        self.lepas = asyncio.Event()
        self.lepas.set()
        self._gagal_pada = gagal_pada

    async def jadikan_data_uri(self, teks, suara, laju="+0%", nada="+0Hz"):
        await self.lepas.wait()
        if teks == self._gagal_pada:
            raise ConnectionError("jaringan putus")
        self.dibuat.append(teks)
        return f"data:{teks}"


def _pakai_tts(monkeypatch, palsu: TtsPalsu) -> None:
    monkeypatch.setattr(ui.tts, "jadikan_data_uri", palsu.jadikan_data_uri)


async def _sampai(syarat, batas_detik: float = 2.0) -> None:
    """Tunggu tugas latar sampai syarat terpenuhi, tanpa mengintip atribut
    privat Tampilan."""
    for _ in range(int(batas_detik / 0.01)):
        if syarat():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("syarat tidak pernah terpenuhi")


def _teks_panjang() -> str:
    """Kalimat berbeda-beda, supaya tiap potongan bisa dikenali."""
    return "".join(f"これは{i}番目の文で、ちゃんと最後まで読むよ。"
                   for i in range(40))


def _suara(telinga) -> list[dict]:
    return [d for d in telinga.terkirim if "suara" in d]


async def test_ucapkan_kembali_sebelum_audio_jadi(monkeypatch):
    """Loop utama menunggu satu_putaran(), dan satu_putaran() menunggu ini.
    Kalau ucapkan() menunggu audio, perintah berikutnya tertahan belasan detik
    untuk jawaban panjang."""
    palsu = TtsPalsu()
    palsu.lepas.clear()                    # audionya tidak pernah jadi
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    await asyncio.wait_for(tampilan.ucapkan("直したよ。", "suara"), 1)

    assert _suara(t) == []
    tampilan.hentikan_suara()


async def test_nomor_bacaan_dikirim_sebelum_potongan_pertama(monkeypatch):
    """Potongan pertama baru tiba satu-dua detik kemudian. Kalau hotkey ditekan
    di jendela itu dan halaman belum tahu nomornya, potongan yang datang
    belakangan berbunyi selagi mikrofon mendengarkan."""
    palsu = TtsPalsu()
    palsu.lepas.clear()
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()

    await asyncio.wait_for(Tampilan(t).ucapkan("直したよ。", "suara"), 1)
    assert t.terkirim == [{"bacaan": 1}]

    palsu.lepas.set()
    await _sampai(lambda: len(t.terkirim) == 2)
    assert t.terkirim[1] == {"suara": "data:直したよ。", "bacaan": 1}


async def test_potongan_terkirim_berurutan_dengan_nomor_yang_sama(monkeypatch):
    _pakai_tts(monkeypatch, TtsPalsu())
    t = TelingaPalsu()
    teks = _teks_panjang()
    harapan = ui.tts.pecah_ucapan(teks)
    assert len(harapan) > 1

    await Tampilan(t).ucapkan(teks, "suara")
    await _sampai(lambda: len(_suara(t)) == len(harapan))

    assert [d["suara"] for d in _suara(t)] == [f"data:{p}" for p in harapan]
    assert all(d["bacaan"] == 1 for d in t.terkirim)


async def test_bacaan_baru_membatalkan_bacaan_lama(monkeypatch):
    """Sama seperti halaman memotong suara lama begitu suara baru datang — dan
    sisa bacaan lama tidak boleh ikut terkirim sesudahnya."""
    palsu = TtsPalsu()
    palsu.lepas.clear()                    # bacaan pertama tertahan
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    # Dibatasi waktu: ucapkan() yang menunggu audio harus GAGAL di sini,
    # bukan menggantungkan seluruh suite selamanya.
    await asyncio.wait_for(tampilan.ucapkan(_teks_panjang(), "suara"), 1)
    await asyncio.wait_for(tampilan.ucapkan("聞こえなかったよ。", "suara"), 1)
    palsu.lepas.set()
    await _sampai(lambda: len(_suara(t)) == 1)
    await asyncio.sleep(0.05)              # beri kesempatan bacaan lama bocor

    assert [d["bacaan"] for d in _suara(t)] == [2]
    assert _suara(t)[0]["suara"] == "data:聞こえなかったよ。"


async def test_hentikan_suara_membatalkan_bacaan(monkeypatch):
    palsu = TtsPalsu()
    palsu.lepas.clear()
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()
    tampilan = Tampilan(t)

    await asyncio.wait_for(tampilan.ucapkan(_teks_panjang(), "suara"), 1)
    tampilan.hentikan_suara()
    palsu.lepas.set()
    await asyncio.sleep(0.05)

    assert _suara(t) == []


def test_hentikan_suara_tanpa_bacaan_aman():
    Tampilan(TelingaPalsu()).hentikan_suara()


async def test_potongan_gagal_menghentikan_sisanya_tanpa_melempar(monkeypatch):
    """Cerita yang meloncat di tengah lebih membingungkan daripada suara yang
    berhenti. Dan kegagalan suara tidak boleh menjatuhkan LYRA."""
    teks = _teks_panjang()
    potongan = ui.tts.pecah_ucapan(teks)
    palsu = TtsPalsu(gagal_pada=potongan[1])
    _pakai_tts(monkeypatch, palsu)
    t = TelingaPalsu()

    await Tampilan(t).ucapkan(teks, "suara")
    await _sampai(lambda: len(_suara(t)) == 1)
    await asyncio.sleep(0.05)

    assert [d["suara"] for d in _suara(t)] == [f"data:{potongan[0]}"]
    assert palsu.dibuat == [potongan[0]]


async def test_teks_kosong_tidak_mengirim_apa_pun(monkeypatch):
    _pakai_tts(monkeypatch, TtsPalsu())
    t = TelingaPalsu()
    await Tampilan(t).ucapkan("   ", "suara")
    assert t.terkirim == []
```

- [x] **Step 2: Jalankan, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: `test_ucapkan_kembali_sebelum_audio_jadi` FAILED (`TimeoutError`), tes yang memanggil `hentikan_suara` FAILED (`AttributeError`), dan tes nomor bacaan FAILED (tidak ada pesan `{"bacaan": 1}`). `test_teks_kosong_tidak_mengirim_apa_pun` boleh sudah lulus.

- [x] **Step 3: Tulis implementasinya**

Di `lyra/ui.py`, ganti

```python
from __future__ import annotations

from lyra import sistem, tts
```

dengan

```python
from __future__ import annotations

import asyncio

from lyra import sistem, tts
```

Ganti `__init__`:

```python
    def __init__(self, telinga, laju: str = "+0%", nada: str = "+0Hz"):
        self.telinga = telinga
        self.laju = laju
        self.nada = nada
```

dengan

```python
    def __init__(self, telinga, laju: str = "+0%", nada: str = "+0Hz"):
        self.telinga = telinga
        self.laju = laju
        self.nada = nada
        # Terus naik selama umur proses. Halaman memakainya untuk menolak
        # potongan milik bacaan yang sudah dipotong pengguna.
        self._nomor_bacaan = 0
        # Disimpan, bukan cuma dibuat: event loop hanya memegang referensi
        # lemah ke task, jadi task yang tidak disimpan bisa lenyap di tengah
        # jalan tanpa galat apa pun.
        self._bacaan: asyncio.Task | None = None
```

Ganti seluruh method `ucapkan` (dari `    async def ucapkan(` sampai akhir berkas) dengan:

```python
    async def ucapkan(self, teks: str, suara: str) -> None:
        """Mulai membacakan teks, lalu langsung kembali.

        KENAPA TIDAK DITUNGGU: loop utama menunggu satu_putaran(), dan
        satu_putaran() menunggu ini. Jawaban 1.248 huruf butuh 18,5 detik
        untuk dijadikan audio (diukur 2026-09-15) — perintah yang diucapkan
        selama itu baru diproses setelahnya.

        Nomor bacaan dikirim ke halaman SEBELUM audio apa pun dibuat. Potongan
        pertama baru tiba satu-dua detik kemudian; kalau pengguna menekan
        hotkey di jendela itu dan halaman belum tahu nomornya, potongan yang
        datang belakangan dianggap bacaan baru dan berbunyi selagi mikrofon
        mendengarkan.

        Bacaan baru membatalkan bacaan lama, sama seperti halaman memotong
        suara lama begitu suara baru datang.
        """
        potongan = tts.pecah_ucapan(teks)
        if not potongan:
            return
        self.hentikan_suara()
        self._nomor_bacaan += 1
        nomor = self._nomor_bacaan
        await self.telinga.kirim({"bacaan": nomor})
        # Bacaan lain bisa dimulai selagi pesan di atas dikirim — misalnya
        # pengumuman izin. Yang lebih baru menang; yang ini tidak jadi.
        if nomor != self._nomor_bacaan:
            return
        self._bacaan = asyncio.create_task(
            self._bacakan(nomor, potongan, suara))

    def hentikan_suara(self) -> None:
        """Batalkan pembuatan audio bacaan yang sedang berjalan, kalau ada.

        Halaman sudah berhenti memutar lebih dulu begitu pengguna memberi
        perintah; ini membereskan sisi Python supaya audio yang tidak akan
        didengar tidak terus dibuat dan berebut jaringan dengan giliran baru.
        """
        if self._bacaan is not None and not self._bacaan.done():
            self._bacaan.cancel()
        self._bacaan = None

    async def _bacakan(self, nomor: int, potongan: list[str], suara: str) -> None:
        """Buat audio tiap potongan berurutan dan kirim satu per satu.

        Kegagalan suara tidak boleh menghentikan LYRA — jawabannya masih
        terbaca di halaman. Potongan yang gagal menghentikan sisa bacaannya,
        bukan dilompati: cerita yang meloncat di tengah lebih membingungkan
        daripada suara yang berhenti.
        """
        try:
            for bagian in potongan:
                audio = await tts.jadikan_data_uri(
                    bagian, suara, self.laju, self.nada)
                if not audio:
                    return
                await self.telinga.kirim({"suara": audio, "bacaan": nomor})
        except Exception:
            return
```

- [x] **Step 4: Jalankan, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py tests/test_alur.py tests/test_ear.py -v -m "not jaringan"`
Expected: semua PASSED.

- [x] **Step 5: Commit**

```bash
git add lyra/ui.py tests/test_ui.py
git commit -m "feat: bacaan suara dibuat di latar dan dikirim per potongan bernomor"
```

### Task 5: Halaman — antrean suara bernomor dan pemotongan

**Files:**
- Create: `tools/uji_antrean_suara.py` (uji halaman di Chrome headless)
- Modify: `lyra/ear_page.html` — chip saran (±baris 1356), kotak ketik (±1367), ikon suara (±1381), blok `suara balasan` (±1743-1771), `ws.onmessage` (±1806), awal `dengar()` (±1825)
- Modify: `docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md` bagian 7.2 (paragraf `--autoplay-policy`)

**Interfaces:**
- Consumes: pesan `{"bacaan": n}` dan `{"suara": "<data uri>", "bacaan": n}` dari Task 4
- Produces (skrip utama halaman, lingkup global): `terimaSuara(d)`, `hentikanSuara()`, `putarBerikutnya()`, `lepasAudio()`, dan variabel `audioAktif`, `antreanSuara`, `bacaanDiputar`, `bacaanTerakhir`, `bacaanDipotong`. `bunyikan()` dihapus.

- [x] **Step 1: Tulis uji halaman yang gagal**

Pastikan port cadangannya kosong: `Get-NetTCPConnection -LocalPort 8795,8796 -ErrorAction SilentlyContinue` harus tidak mengembalikan apa pun.

Buat `tools/uji_antrean_suara.py`:

````python
"""Uji antrean suara halaman LYRA di Chrome headless.

Alat pengembangan, bukan bagian dari LYRA yang berjalan. pytest tidak
menjangkau perilaku halaman (lihat periksa_halaman.py), padahal logika antrean
suara penuh balapan: potongan yang datang telat, hotkey yang ditekan sebelum
potongan pertama tiba, bacaan baru yang memotong bacaan lama.

Telinga sungguhan dinyalakan di port cadangan, supaya halaman yang diuji
persis halaman yang dilayani LYRA — termasuk isian __PORT_WS__ — lalu pesan
bacaan disuntikkan lewat penangan WebSocket halaman itu sendiri.

Audio diganti tiruan yang "selesai" setelah beberapa ratus milidetik. Yang
diuji logika antrean dan pemotongan, bukan kemampuan Chrome memutar MP3 —
itu sudah dipakai LYRA sejak awal. Karena itu Chrome tidak perlu
--autoplay-policy.

Jalankan dari akar proyek:

    .\\.venv\\Scripts\\python.exe -m tools.uji_antrean_suara
"""
from __future__ import annotations

import asyncio
import json
import sys
import threading
from pathlib import Path

from lyra.ear import Telinga
from tools.periksa_halaman import jalankan_periksa

# Jauh dari 8765/8766 milik LYRA, supaya uji ini bisa jalan selagi LYRA hidup.
PORT = 8795

SKRIP = r"""
(async () => {
  const hasil = {};
  hasil.fungsiAntreanAda =
    typeof terimaSuara === 'function' && typeof hentikanSuara === 'function';
  if (!hasil.fungsiAntreanAda) return JSON.stringify(hasil);

  const tidur = (ms) => new Promise((r) => setTimeout(r, ms));
  const pesan = (d) => ws.onmessage({ data: JSON.stringify(d) });
  const berbunyi = () => audioAktif !== null;

  // Audio tiruan: "selesai" setelah ms yang tertulis di alamatnya, "p:nama:ms".
  const diputar = [];
  let tolakPutar = false;
  class AudioTiruan extends EventTarget {
    constructor(src) { super(); this.src = src; this._t = null; }
    play() {
      if (tolakPutar) {
        return Promise.reject(new DOMException('ditolak', 'NotAllowedError'));
      }
      diputar.push(this.src);
      const ms = Number(this.src.split(':')[2]);
      this._t = setTimeout(() => this.dispatchEvent(new Event('ended')), ms);
      return Promise.resolve();
    }
    pause() { clearTimeout(this._t); }
  }
  window.Audio = AudioTiruan;

  // 1. Potongan satu bacaan diputar berurutan, bukan saling memotong.
  pesan({ bacaan: 1 });
  pesan({ bacaan: 1, suara: 'p:1a:150' });
  pesan({ bacaan: 1, suara: 'p:1b:150' });
  pesan({ bacaan: 1, suara: 'p:1c:150' });
  await tidur(50);
  hasil.orbBeriakSelagiBerbunyi = window.J.bersuara === true;
  await tidur(700);
  hasil.berurutan = JSON.stringify(diputar) ===
    JSON.stringify(['p:1a:150', 'p:1b:150', 'p:1c:150']);
  hasil.orbPadamSetelahHabis = window.J.bersuara === false && !berbunyi();

  // 2. dengar() di tengah bacaan: berhenti, dan potongan susulan ditolak.
  diputar.length = 0;
  pesan({ bacaan: 2 });
  pesan({ bacaan: 2, suara: 'p:2a:2000' });
  await tidur(100);
  dengar(BAHASA);
  pesan({ bacaan: 2, suara: 'p:2b:100' });
  await tidur(300);
  hasil.dengarMemotong = !berbunyi() && !diputar.includes('p:2b:100');

  // 3. Nomor sudah diumumkan, dengar() sebelum potongan pertama tiba.
  diputar.length = 0;
  pesan({ bacaan: 3 });
  dengar(BAHASA);
  pesan({ bacaan: 3, suara: 'p:3a:100' });
  await tidur(300);
  hasil.potonganPertamaDitolak = diputar.length === 0;

  // 4. Kotak ketik, chip, dan ikon suara masing-masing memotong.
  pesan({ bacaan: 4 });
  pesan({ bacaan: 4, suara: 'p:4a:2000' });
  await tidur(100);
  ketikEl.value = 'uji antrean suara';
  ketikEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
  hasil.ketikMemotong = !berbunyi();

  pesan({ bacaan: 5 });
  pesan({ bacaan: 5, suara: 'p:5a:2000' });
  await tidur(100);
  chipSaran.querySelector('.chip').click();
  hasil.chipMemotong = !berbunyi();

  pesan({ bacaan: 6 });
  pesan({ bacaan: 6, suara: 'p:6a:2000' });
  await tidur(100);
  tombolSuara.click();                          // matikan suara
  hasil.ikonMemotong = !berbunyi();
  pesan({ bacaan: 7 });
  pesan({ bacaan: 7, suara: 'p:7a:100' });
  await tidur(50);
  hasil.bisuTetapBisu = !berbunyi();
  tombolSuara.click();                          // nyalakan lagi

  // 5. Bacaan baru memotong yang lama; sisa bacaan lama yang telat ditolak.
  diputar.length = 0;
  pesan({ bacaan: 8 });
  pesan({ bacaan: 8, suara: 'p:8a:2000' });
  await tidur(100);
  pesan({ bacaan: 9 });
  pesan({ bacaan: 9, suara: 'p:9a:150' });
  pesan({ bacaan: 8, suara: 'p:8b:100' });      // telat
  await tidur(400);
  hasil.baruMemotongLama = JSON.stringify(diputar) ===
    JSON.stringify(['p:8a:2000', 'p:9a:150']);

  // 6. Chrome menolak memutar: pesan "klik halaman" muncul sekali per bacaan.
  const hitung = () =>
    document.body.textContent.split('Klik halaman ini sekali').length - 1;
  const sebelum = hitung();
  tolakPutar = true;
  pesan({ bacaan: 10 });
  pesan({ bacaan: 10, suara: 'p:10a:100' });
  pesan({ bacaan: 10, suara: 'p:10b:100' });
  pesan({ bacaan: 10, suara: 'p:10c:100' });
  await tidur(300);
  tolakPutar = false;
  hasil.pesanKlikSekaliPerBacaan = hitung() - sebelum === 1;

  return JSON.stringify(hasil);
})()
"""


def _nyalakan_telinga() -> None:
    """Nyalakan Telinga di utas sendiri.

    jalankan_periksa() memakai asyncio.run() di utas utama dan menahan utas
    itu sampai selesai, jadi server halaman butuh event loop-nya sendiri.
    """
    siap = threading.Event()
    galat: list[BaseException] = []

    def jalan() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        telinga = Telinga(PORT, "id-ID", proyek=Path.cwd())
        try:
            loop.run_until_complete(telinga.mulai())
        except BaseException as e:            # port terpakai, dan sejenisnya
            galat.append(e)
            siap.set()
            return
        siap.set()
        loop.run_forever()

    threading.Thread(target=jalan, daemon=True).start()
    if not siap.wait(10):
        raise RuntimeError("Telinga tidak menyala dalam 10 detik")
    if galat:
        raise galat[0]


def main() -> int:
    _nyalakan_telinga()
    mentah = jalankan_periksa(
        f"http://localhost:{PORT + 1}/", SKRIP,
        tunggu="typeof ws !== 'undefined' && ws.readyState === 1")
    if not mentah:
        print("  GAGAL  skrip uji tidak mengembalikan apa pun")
        return 1
    hasil = json.loads(mentah)
    for nama, lulus in hasil.items():
        print(f"  {'LULUS' if lulus is True else 'GAGAL'}  {nama}")
    return 0 if all(v is True for v in hasil.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
````

- [x] **Step 2: Jalankan, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m tools.uji_antrean_suara`
Expected: `  GAGAL  fungsiAntreanAda`, kode keluar 1. Sesudahnya pastikan tidak ada Chrome headless yang tertinggal (PowerShell 5.1 — `Get-Process` di sana tidak punya `CommandLine`): `Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object { $_.CommandLine -like '*remote-debugging-port=9222*' }` harus kosong.

- [x] **Step 3: Ganti pemutar tunggal dengan antrean bernomor**

Di `lyra/ear_page.html`, ganti seluruh blok mulai `  /* ---------- suara balasan ---------- */` sampai kurung penutup fungsi `bunyikan` (tepat sebelum `  /* ---------- pengenalan suara ---------- */`) dengan:

```js
  /* ---------- suara balasan ---------- */
  /* Audio dibuat di Python oleh edge-tts lalu dikirim sebagai data URI.
     Browser yang memutarnya: pemutar PowerShell terbukti tidak andal —
     MediaPlayer Windows gagal membaca MP3-nya lalu diam saja.

     Satu jawaban datang sebagai BACAAN bernomor yang terdiri dari beberapa
     potongan. Dulu satu MP3 utuh, dan jawaban panjang berarti 18,5 detik
     hening sampai audionya jadi (diukur 2026-09-15). Potongan diputar
     berurutan; bacaan yang lebih baru memotong yang lama. */
  let audioAktif = null;
  let antreanSuara = [];
  let bacaanDiputar = 0;    // nomor bacaan yang potongannya sedang diputar
  let bacaanTerakhir = 0;   // nomor terbesar yang pernah diumumkan Python
  let bacaanDipotong = 0;   // bacaan bernomor ≤ ini sudah dihentikan

  function lepasAudio() {
    if (!audioAktif) return;
    const a = audioAktif;
    audioAktif = null;        // dikosongkan dulu: kejadian milik `a` yang
    a.pause();                // datang sesudah ini harus diabaikan
  }

  /* Berhenti bicara, dan tolak sisa potongan bacaan yang sama.

     Menghentikan audio saja tidak cukup: Python terus membuat dan mengirim
     potongan sampai perintah berikutnya tiba, dan tanpa penolakan bernomor
     potongan susulan langsung melanjutkan cerita di tengah pengguna bicara.

     Yang ditandai nomor TERAKHIR YANG DIKETAHUI, bukan yang sedang diputar.
     Python mengumumkan nomor bacaan sebelum audio pertamanya jadi — kalau
     hotkey ditekan di jendela satu-dua detik itu, bacaan yang belum berbunyi
     pun ikut ditolak, bukannya berbunyi selagi mikrofon mendengarkan. */
  function hentikanSuara() {
    bacaanDipotong = Math.max(bacaanDipotong, bacaanTerakhir);
    antreanSuara = [];
    lepasAudio();
    window.J.bersuara = false;
  }

  function terimaSuara(d) {
    bacaanTerakhir = Math.max(bacaanTerakhir, d.bacaan);
    /* Dimatikan lewat ikon di pojok kanan atas. Audionya dibuang di sini,
       bukan di Python: jawabannya tetap muncul di layar dan LYRA tetap
       bekerja seperti biasa — yang hilang cuma suaranya. */
    if (!d.suara || suaraMati || d.bacaan <= bacaanDipotong) return;
    if (d.bacaan < bacaanDiputar) return;       // sisa bacaan lama yang telat
    if (d.bacaan > bacaanDiputar) {             // bacaan baru memotong yang lama
      antreanSuara = [];
      lepasAudio();
      bacaanDiputar = d.bacaan;
    }
    antreanSuara.push(d.suara);
    if (!audioAktif) putarBerikutnya();
  }

  function putarBerikutnya() {
    const dataUri = antreanSuara.shift();
    if (!dataUri) { window.J.bersuara = false; return; }
    const a = new Audio(dataUri);
    audioAktif = a;
    // Selagi LYRA bicara, orb-nya beriak — sama seperti keadaan "speaking"
    // di APEX, tapi dipicu suara yang benar-benar sedang diputar.
    window.J.bersuara = true;
    const lanjut = () => {
      if (audioAktif !== a) return;
      audioAktif = null;
      putarBerikutnya();
    };
    a.addEventListener('ended', lanjut);
    a.addEventListener('error', lanjut);
    a.play().catch((e) => {
      if (audioAktif !== a) return;             // dihentikan sebelum sempat main
      // Potongan yang rusak dilewati; hanya penolakan autoplay yang butuh
      // pengguna. Dulu setiap kegagalan memunculkan pesan klik di bawah.
      if (!e || e.name !== 'NotAllowedError') { lanjut(); return; }
      // Chrome menolak memutar sebelum ada interaksi pengguna di halaman.
      // Setelah tombol pernah diklik sekali, ini tidak terjadi lagi. Sisa
      // bacaannya ikut ditolak, jadi pesan ini muncul sekali per bacaan,
      // bukan sekali per potongan.
      hentikanSuara();
      giliran('lyra', 'Klik halaman ini sekali supaya Chrome mengizinkan suara.',
              'kosong');
    });
  }
```

- [x] **Step 4: Arahkan pesan bernomor ke antrean**

Di `ws.onmessage`, ganti

```js
      if (d.suara) bunyikan(d.suara);
```

dengan

```js
      if (d.bacaan) terimaSuara(d);
```

- [x] **Step 5: Mulai mendengar memotong suara**

Ganti awal `dengar()`:

```js
  function dengar(bahasa) {
    if (!SR) return;
```

dengan

```js
  function dengar(bahasa) {
    // Mulai bicara berarti menyela: suara LYRA berhenti dulu, bahkan kalau
    // pengenalan suara tidak tersedia. Menekan hotkey lalu diam pun cukup
    // untuk menghentikan bacaan panjang.
    hentikanSuara();
    if (!SR) return;
```

- [x] **Step 6: Chip dan kotak ketik memotong suara**

Di penangan chip, ganti

```js
    if (!chip || !ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ teks: chip.textContent }));
```

dengan

```js
    if (!chip || !ws || ws.readyState !== WebSocket.OPEN) return;
    hentikanSuara();                 // perintah baru menyela bacaan
    ws.send(JSON.stringify({ teks: chip.textContent }));
```

Di penangan kotak ketik, ganti

```js
    if (!teks || !ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ teks }));
    ketikEl.value = '';
```

dengan

```js
    if (!teks || !ws || ws.readyState !== WebSocket.OPEN) return;
    hentikanSuara();                 // perintah baru menyela bacaan
    ws.send(JSON.stringify({ teks }));
    ketikEl.value = '';
```

- [x] **Step 7: Ikon suara memotong bacaan yang sedang berjalan**

Di penangan `tombolSuara`, ganti

```js
    suaraMati = !suaraMati;
    tombolSuara.classList.toggle('mati', suaraMati);
```

dengan

```js
    suaraMati = !suaraMati;
    // Bacaan panjang yang sedang berjalan ikut berhenti — dulu ikon ini hanya
    // membuang suara berikutnya, dan cerita empat menit terus terdengar.
    if (suaraMati) hentikanSuara();
    tombolSuara.classList.toggle('mati', suaraMati);
```

Pastikan tidak ada sisa pemanggil lama: `bunyikan` tidak boleh muncul lagi di `lyra/ear_page.html`.

- [x] **Step 8: Jalankan uji halaman dan pytest, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m tools.uji_antrean_suara`
Expected: 12 baris `LULUS` (`fungsiAntreanAda`, `orbBeriakSelagiBerbunyi`, `berurutan`, `orbPadamSetelahHabis`, `dengarMemotong`, `potonganPertamaDitolak`, `ketikMemotong`, `chipMemotong`, `ikonMemotong`, `bisuTetapBisu`, `baruMemotongLama`, `pesanKlikSekaliPerBacaan`), kode keluar 0. Kalau ada yang GAGAL, perbaiki halaman — jangan melonggarkan ujinya.

Lalu: `.\.venv\Scripts\python.exe -m pytest -m "not jaringan"` — Expected: semua PASSED.

Pastikan tidak ada Chrome headless yang tertinggal (perintah yang sama dengan Step 2).

- [x] **Step 9: Samakan spec 7.2 dengan cara uji yang dipakai**

Di spec bagian 7.2, ganti

```markdown
Chrome headless menolak memutar audio tanpa gestur pengguna, jadi alat itu
perlu `--autoplay-policy=no-user-gesture-required`. Proses Chrome dibersihkan
dengan `taskkill /PID <pid> /T /F`, bukan `terminate()` (lihat CLAUDE.md).
```

dengan

```markdown
Ujinya ada di `tools/uji_antrean_suara.py`. Audio diganti tiruan yang
"selesai" setelah beberapa ratus milidetik — yang diuji logika antrean dan
pemotongan, bukan kemampuan Chrome memutar MP3 — jadi Chrome tidak perlu
`--autoplay-policy`, dan penolakan autoplay bisa ditiru dengan sengaja.
Proses Chrome dibersihkan dengan `taskkill /PID <pid> /T /F`, bukan
`terminate()` (lihat CLAUDE.md).
```

- [x] **Step 10: Commit**

```bash
git add lyra/ear_page.html tools/uji_antrean_suara.py docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md
git commit -m "feat: halaman memutar bacaan per potongan dan berhenti saat disela"
```

### Task 6: `main.py` — sela bacaan saat perintah baru masuk, log satu baris

**Files:**
- Modify: `lyra/main.py:384-385` (log `UCAP:`), `lyra/main.py:527-541` (loop utama dan `finally`)
- Test: `tests/test_alur.py`

**Interfaces:**
- Consumes: `Tampilan.hentikan_suara()` dari Task 4
- Produces: —

- [x] **Step 1: Tulis tes**

Tambahkan di akhir `tests/test_alur.py`:

```python
async def test_jepang_berbaris_banyak_sampai_utuh_ke_speaker():
    """Versi ucapan seluruh jawaban dibacakan apa adanya; layar tetap kalimat
    penutup Indonesia yang pendek."""
    diucapkan, ucap = perekam()
    tampilan = TampilanPalsu()
    utuh = "昔、古い図書館があった。\nそして謎は解けたんだ。"
    otak = OtakPalsu(Hasil(ringkasan="Misterinya kepecahin.", detail="d",
                           ucapan=utuh))

    await satu_putaran(otak, tampilan, KonfigJepang(), ucap, "cerita")

    assert diucapkan == [utuh]
    assert tampilan.jawaban == ["Misterinya kepecahin."]


async def test_ucapan_berbaris_banyak_tercatat_satu_baris(monkeypatch):
    """Log dibaca per baris, dan tiap baris diawali jam. Versi ucapan yang
    berbaris-baris akan memecah satu kejadian jadi beberapa baris tanpa jam —
    dan tes di atas yang mencari awalan UCAP: tidak lagi menemukannya utuh."""
    baris = []
    monkeypatch.setattr(lyra.main, "_catat", baris.append)
    _, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Misterinya kepecahin.", detail="d",
                           ucapan="昔、古い図書館があった。\nそして謎は解けたんだ。"))

    await satu_putaran(otak, TampilanPalsu(), KonfigJepang(), ucap, "cerita")

    assert "UCAP: 昔、古い図書館があった。 そして謎は解けたんだ。" in baris
```

- [x] **Step 2: Jalankan**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_alur.py -v -k "berbaris_banyak"`
Expected: `test_jepang_berbaris_banyak_sampai_utuh_ke_speaker` PASSED (penjaga — `satu_putaran()` sudah meneruskan versi ucapan apa adanya), `test_ucapan_berbaris_banyak_tercatat_satu_baris` FAILED (baris log masih memuat `\n`).

- [x] **Step 3: Ratakan baris log `UCAP:`**

Di `lyra/main.py`, ganti

```python
    if diucapkan != hasil.ringkasan:
        _catat(f"UCAP: {diucapkan}")
```

dengan

```python
    if diucapkan != hasil.ringkasan:
        # Diratakan jadi satu baris: versi ucapan jawaban panjang berbaris-
        # baris, sementara log dibaca per baris dan tiap baris diawali jam.
        _catat("UCAP: " + " ".join(diucapkan.split()))
```

- [x] **Step 4: Sela bacaan di loop utama**

Ganti

```python
        while True:
            teks = await telinga.tunggu_teks()
            sekarang = loop.time()
```

dengan

```python
        while True:
            teks = await telinga.tunggu_teks()
            # Perintah baru menyela bacaan yang masih berjalan. Halaman sudah
            # berhenti memutar lebih dulu; ini menghentikan pembuatan audio
            # yang tidak akan didengar dan berebut jaringan dengan giliran ini.
            tampilan.hentikan_suara()
            sekarang = loop.time()
```

Lalu ganti

```python
    finally:
        pengumpul.cancel()
        penyapa.cancel()
```

dengan

```python
    finally:
        tampilan.hentikan_suara()
        pengumpul.cancel()
        penyapa.cancel()
```

Loop utama tidak punya tes (spec 7.1); pemanggilan ini diperiksa di Task 7.

- [x] **Step 5: Jalankan seluruh tes tanpa jaringan**

Run: `.\.venv\Scripts\python.exe -m pytest -m "not jaringan"`
Expected: semua PASSED.

- [x] **Step 6: Commit**

```bash
git add lyra/main.py tests/test_alur.py
git commit -m "feat: perintah baru menyela bacaan, log ucapan tetap satu baris"
```

---

### Task 7: Uji ujung-ke-ujung dengan Claude asli

Memakai kuota langganan untuk tiga giliran. Tidak ada berkas repo yang berubah kecuali ada perbaikan.

**Files:**
- Create (sekali pakai, di direktori scratchpad sesi — BUKAN di repo): `uji_ujung.py`

**Interfaces:**
- Consumes: seluruh Task 1-6
- Produces: angka untuk Task 8 — jeda perintah → jawaban, jeda perintah → potongan audio pertama, jumlah potongan, dan panjang baris `UCAP:` cerita.

- [x] **Step 1: Pastikan tidak ada LYRA lain yang menyala**

Run: `Get-NetTCPConnection -LocalPort 8765,8766 -ErrorAction SilentlyContinue`
Expected: kosong. **Kalau ada, BERHENTI dan tanya pengguna** — hampir pasti itu LYRA miliknya, dan ia masih menjalankan kode lama.

- [x] **Step 2: Nyalakan LYRA di latar**

Run (di latar): `.\.venv\Scripts\python.exe -m lyra.main`
Tunggu sampai baris `MULAI:` baru muncul di `logs/<tanggal hari ini>.log`. Catat PID-nya: `(Get-NetTCPConnection -LocalPort 8765 -State Listen).OwningProcess`.

- [x] **Step 3: Tulis skrip uji**

```python
"""Uji ujung-ke-ujung sekali pakai: kirim perintah ke LYRA yang sedang
menyala lewat WebSocket, catat kapan jawaban dan potongan suara tiba.

Acuan kebenarannya log LYRA, bukan skrip ini: klien WebSocket terakhir yang
menang, jadi tab Chrome yang tersambung ulang bisa merebut siarannya."""
import asyncio
import json
import time

import websockets

PERINTAH = [
    "ceritakan kisah misteri yang agak panjang ya",
    "jelaskan singkat apa isi fungsi ambil_ringkasan di lyra/agent.py",
    "halo",
]


def detik(x):
    return "—" if x is None else f"{x:.1f} dtk"


async def satu(ws, teks: str) -> None:
    t0 = time.perf_counter()
    await ws.send(json.dumps({"teks": teks}))
    jawaban = pertama = terakhir = None
    potongan = 0
    while True:
        try:
            d = json.loads(await asyncio.wait_for(ws.recv(), timeout=1))
        except asyncio.TimeoutError:
            d = {}
        kini = time.perf_counter() - t0
        if "jawaban" in d and jawaban is None:
            jawaban = kini
        if "suara" in d:
            potongan += 1
            pertama = kini if pertama is None else pertama
            terakhir = kini
        # Selesai: jawaban sudah ada dan 20 detik tanpa potongan baru.
        acuan = terakhir if terakhir is not None else jawaban
        if (acuan is not None and kini - acuan > 20) or kini > 600:
            break
    print(f"{teks!r}: jawaban {detik(jawaban)}, potongan pertama "
          f"{detik(pertama)}, {potongan} potongan")


async def main() -> None:
    async with websockets.connect("ws://127.0.0.1:8765", max_size=None) as ws:
        for teks in PERINTAH:
            await satu(ws, teks)


asyncio.run(main())
```

- [x] **Step 4: Jalankan dan periksa log**

Run: `.\.venv\Scripts\python.exe -X utf8 <scratchpad>\uji_ujung.py`

Lalu tampilkan baris `UCAP:` terbaru:

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import datetime, pathlib, re; log = pathlib.Path('logs') / f'{datetime.date.today():%Y-%m-%d}.log'; [print(len(b[15:]), 'huruf; latin/kode:', re.findall(r'[A-Za-z_/()]+', b[15:])[:5], '|', b[15:95]) for b in log.read_text(encoding='utf-8').splitlines()[-12:] if b[9:].startswith('UCAP: ')]"
```

Expected:
- Cerita: baris `UCAP:` ratusan huruf (bukan satu kalimat), lebih dari satu potongan, dan potongan pertama tiba beberapa detik setelah jawaban — bukan belasan detik.
- Pertanyaan kode: daftar `latin/kode` kosong, atau hanya nama diri yang lolos. `ambil_ringkasan` atau `lyra/agent.py` di sisi Jepang berarti instruksi Task 2 belum cukup tegas — perbaiki kalimat aturannya, jalankan ulang `tests/test_agent.py`, commit terpisah (`fix: ...`), dan ulangi step ini.
- `halo`: satu potongan.
- Tidak ada baris `GAGAL` baru di log.

- [x] **Step 5: Matikan LYRA yang dinyalakan di Step 2**

Run: `taskkill /PID <pid dari Step 2> /T /F` — `/T` ikut mematikan proses `claude` anaknya.

- [x] **Step 6: Catat angkanya**

Simpan empat angka dari Step 4 (jeda jawaban cerita, jeda potongan pertama cerita, jumlah potongan cerita, panjang `UCAP:` cerita) untuk Task 8. Bandingkan jeda jawaban dengan patokan 17 detik dari log 2026-09-15 21:42 (spec bagian 2).

---

### Task 8: Catat di CLAUDE.md dan spec, lalu tinjau kode

**Files:**
- Modify: `CLAUDE.md` — jumlah tes (±baris 42), tabel struktur (±baris 71-73 dan baris `tools/periksa_halaman.py`), catatan "Kedua bahasa WAJIB satu penanda" (±baris 290), dua keputusan baru sebelum "Nada suara edge-tts", daftar "Yang belum selesai" (±baris 485-493)
- Modify: `docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md` — baris Status dan paragraf perkiraan di bagian 4
- Commit juga: `docs/superpowers/plans/2026-09-15-bacakan-jawaban-panjang.md` (rencana ini, dengan kotak yang sudah dicentang)

**Interfaces:**
- Consumes: jumlah tes dari Step 1, empat angka dari Task 7 Step 6
- Produces: —

Isian bertanda `<...>` di bawah adalah angka hasil pengukuran saat eksekusi, bukan teks yang ditulis apa adanya.

- [x] **Step 1: Jalankan seluruh tes, termasuk yang butuh jaringan**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: semua PASSED. Perkiraan jumlahnya 475 (449 + 26 tes baru); yang dicatat adalah angka yang dilaporkan pytest.

- [x] **Step 2: Perbarui jumlah tes dan tabel struktur di CLAUDE.md**

Ganti `# 449 tes, semua harus lulus` dengan `# <jumlah dari Step 1> tes, semua harus lulus`.

Ganti tiga baris tabel ini:

```markdown
| `lyra/tts.py` | edge-tts → data URI, diputar browser (PowerShell terbukti tidak andal) |
| `lyra/ucapan.py` | Apa yang keluar dari speaker dan dalam bahasa apa — penanda `[UCAP jepang \| indonesia]` + kalimat LYRA sendiri versi Jepang |
| `lyra/ui.py` | Jembatan tipis: memanggil `telinga.kirim()` dengan JSON |
```

dengan:

```markdown
| `lyra/tts.py` | edge-tts → data URI per potongan kalimat (`pecah_ucapan`), diputar browser berurutan (PowerShell terbukti tidak andal) |
| `lyra/ucapan.py` | Apa yang keluar dari speaker dan dalam bahasa apa — penanda `[UCAP seluruh jawaban jepang \| penutup indonesia]` + kalimat LYRA sendiri versi Jepang |
| `lyra/ui.py` | Jembatan tipis: memanggil `telinga.kirim()` dengan JSON; bacaan suara dibuat di latar dan bernomor |
```

Sesudah baris `` | `tools/periksa_halaman.py` | Alat dev: kemudikan Chrome headless, evaluasi JS, ambil gambar | `` tambahkan:

```markdown
| `tools/uji_antrean_suara.py` | Alat dev: uji antrean suara halaman di Chrome headless — Telinga sungguhan, audio tiruan |
```

- [x] **Step 3: Perbarui catatan satu penanda**

Sesudah paragraf yang berakhir `berakhir menggantung di tengah daftar.` (bagian "Kedua bahasa WAJIB satu penanda"), sisipkan satu baris kosong lalu:

```markdown
**Sejak 2026-09-15 sisi Jepangnya SELURUH jawaban versi ucapan, bukan satu
kalimat** — pengguna ingin jawaban panjang dibacakan utuh. Ini tidak membuka
lagi kegagalan di atas: penandanya tetap satu; yang bertambah panjang isinya,
bukan jumlahnya. Sisi kanan tetap satu kalimat penutup, dan instruksinya
menyatakan batas 15 kata dari `watak.md` hanya berlaku di sisi itu — tanpa
pengecualian tertulis, model menerima dua perintah yang bertentangan. Kode,
path, URL, dan perintah terminal tidak masuk sisi kiri. Pemisahnya `|` yang
TERAKHIR, dan isi penanda tidak boleh memuat `[`: penanda kini boleh
melintasi baris, dan `[UCAP` yang lupa ditutup akan menelan teks sampai `]`
berikutnya di mana pun.
```

- [x] **Step 4: Catat dua keputusan baru**

Tepat sebelum paragraf yang diawali `**Nada suara edge-tts jangan lebih dari ~+30Hz.**`, sisipkan:

```markdown
**Suara dikirim per potongan kalimat, bukan satu MP3 utuh.** Audio edge-tts
baru bisa dikirim setelah seluruhnya jadi. Diukur 2026-09-15: jawaban 1.248
huruf butuh 18,5 detik — hening selama itu setelah jawabannya muncul.
`tts.pecah_ucapan()` memotongnya per ~150 huruf di akhir kalimat, dan
`Tampilan.ucapkan()` membuat serta mengirim potongan satu per satu dari tugas
latar, lalu langsung kembali. Diukur ujung-ke-ujung sesudahnya: potongan
pertama cerita tiba <jeda potongan pertama> detik setelah perintah, jawabannya
<jeda jawaban> detik. Jangan kembalikan ke menunggu: loop utama menunggu
`satu_putaran()`, jadi perintah berikutnya ikut tertahan.

**Bacaan bernomor; potongan milik bacaan yang dipotong ditolak halaman.**
Hotkey, tombol mikrofon, chip, kotak ketik, dan mematikan ikon suara
menghentikan bacaan. Menghentikan audio saja tidak cukup, karena dua balapan:
Python terus mengirim potongan sampai perintah berikutnya tiba, dan potongan
pertama baru tiba satu-dua detik setelah jawaban. Karena itu Python
mengumumkan `{"bacaan": n}` SEBELUM audio pertama dibuat, dan halaman
menandai nomor terakhir yang DIKETAHUI — bukan yang sedang diputar — sebagai
dipotong. Tanpa itu potongan yang telat berbunyi selagi mikrofon
mendengarkan. Perilaku ini diuji `tools/uji_antrean_suara.py`, bukan pytest.

```

- [x] **Step 5: Perbarui "Yang belum selesai"**

Di butir "Suara TTS bahasa Jepang", ganti

```markdown
Perubahannya (2026-09-10/11) ada di
  working tree, **belum di-commit** — jalankan `/code-review` dulu sebelum
  commit kalau sesi berikutnya melanjutkan ini.
```

dengan

```markdown
Perubahannya sudah di-commit
  (`1ed75a3`).
```

Lalu tambahkan butir baru tepat sesudah butir itu:

```markdown
- **Membacakan jawaban panjang (2026-09-15)** sudah diuji lewat pytest,
  `tools/uji_antrean_suara.py`, dan ujung-ke-ujung dengan Claude asli lewat
  WebSocket, tapi **belum pernah terdengar dari speaker sungguhan** dan
  **belum pernah dipotong dengan hotkey dan mikrofon sungguhan**. Coba
  sendiri: minta *"ceritakan kisah misteri yang agak panjang"*, lalu tekan
  hotkey di tengah cerita — suaranya harus langsung berhenti, dan pengenalan
  suara tidak boleh menangkap sisa suara LYRA.
```

- [x] **Step 6: Ganti perkiraan di spec dengan angka terukur**

Di spec, ganti `**Status:** Desain, menunggu tinjauan pengguna` dengan `**Status:** Diimplementasikan <tanggal eksekusi>`.

Di bagian 4, ganti

```markdown
Jeda sebelum suara mulai juga ikut model: cerita di bagian 2 selesai ditulis
dalam 17 detik, dan dengan versi Jepang ikut ditulis perkiraannya sekitar dua
kali lipat. **Angka itu perkiraan, belum diukur** — diukur di uji
ujung-ke-ujung (bagian 7.3).
```

dengan

```markdown
Jeda sebelum suara mulai juga ikut model: cerita di bagian 2 selesai ditulis
dalam 17 detik tanpa versi Jepang. Diukur ujung-ke-ujung <tanggal eksekusi>
dengan versi Jepang ikut ditulis: jawaban cerita tiba <jeda jawaban> detik
setelah perintah, potongan audio pertama <jeda potongan pertama> detik,
<jumlah potongan> potongan, versi ucapan <panjang UCAP> huruf.
```

- [x] **Step 7: Commit**

```bash
git add CLAUDE.md docs/superpowers/specs/2026-09-15-bacakan-jawaban-panjang-design.md docs/superpowers/plans/2026-09-15-bacakan-jawaban-panjang.md
git commit -m "docs: catat pembacaan jawaban panjang dan dua balapan antrean suara"
```

- [ ] **Step 8: Tinjau kode sebelum menawarkan push**

Jalankan `/code-review` untuk seluruh perubahan sejak commit spec `03fdb95`. Tangani temuannya dengan `superpowers:receiving-code-review` (periksa dulu, jangan langsung menurut), dan setiap perbaikan dapat tesnya sendiri dan commit terpisah. Baru sesudah tinjauan bersih, tawarkan push ke pengguna — jangan push sendiri.

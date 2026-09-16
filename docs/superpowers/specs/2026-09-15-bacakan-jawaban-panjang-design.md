# Membacakan Jawaban Panjang Lewat Suara Jepang

**Tanggal:** 2026-09-15
**Status:** Diimplementasikan 2026-09-16

---

## 1. Tujuan

Saat `[suara] bahasa = "ja"`, LYRA membacakan **seluruh jawabannya** lewat
speaker, bukan cuma satu kalimat penutup. Berlaku untuk jawaban apa pun yang
panjang — cerita, penjelasan, daftar — bukan khusus cerita.

Pengguna bisa memotong bacaan kapan saja dengan cara yang sudah biasa ia
pakai untuk memberi perintah.

## 2. Masalah yang memicu

Dilaporkan pengguna 2026-09-15: jawaban panjang tertulis di layar, tapi yang
terdengar "hal lain". Log hari itu:

```
21:42:34 DENGAR: cerita misteri tolong buat agak panjang ya
21:42:51 HASIL: Misterinya kepecahin, tapi rahasianya tetap disimpan.
21:42:51 UCAP: それで謎は解けたけど、ライラは秘密のままにしたんだ。
```

Ini bukan kerusakan. Seluruh desain suara sejauh ini sengaja hanya mengucapkan
satu kalimat penutup: `watak.md` membatasinya 15 kata, dan penanda
`[UCAP jepang | indonesia]` hanya memuat satu kalimat. Aturan itu dibuat untuk
asisten coding — supaya kode dan daftar tidak dibacakan — dan untuk jawaban
panjang yang memang ingin didengar, aturan itu salah sasaran.

Terdengar seperti "hal lain" karena model memilih kalimat akhir cerita sebagai
kalimat penutup. Pendengar menerima ending tanpa ceritanya.

## 3. Batasan yang membentuk desain

- **Mode `id` tidak berubah sama sekali.** CLAUDE.md menetapkan nilai `"id"`
  harus benar-benar tidak mengubah apa pun. `watak.md` tidak disentuh; semua
  aturan baru hanya ada di blok instruksi Jepang di `agent.py`.
- **Kedua bahasa tetap SATU penanda.** Memisahkan kalimat layar dan kalimat
  ucapan sudah gagal dua kali (2026-09-10 14:29:29 dan 2026-09-11 06:38:51,
  lihat CLAUDE.md). Desain ini memperluas isi penanda, tidak memecahnya.
- **Kode, path berkas, URL, dan perintah terminal tidak dibacakan.**
  Diputuskan pengguna saat brainstorming 2026-09-15. Kode yang dilafalkan
  huruf per huruf dengan suara Jepang tidak bisa dimengerti.
- **Memotong bacaan = mulai memberi perintah.** Diputuskan pengguna
  2026-09-15. Hotkey, tombol mikrofon, chip saran, dan kotak ketik semuanya
  menghentikan suara. Tidak ada tombol stop baru.
- **Claude tetap read-only, tidak ada tool baru.** `[UCAP ...]` tetap teks
  biasa, bukan pemanggilan tool.
- **Tidak ada dependensi baru, Rp 0 tambahan.** edge-tts sudah terpasang.
  Bebannya ada di kuota langganan: model menulis jawaban panjang dua kali
  (Indonesia untuk layar, Jepang untuk speaker). Pengguna memilih ini dengan
  sadar.

## 4. Pengukuran yang membentuk desain

Diukur 2026-09-15 dengan `ja-JP-NanamiNeural`, laju `+10%`, suara dan setelan
yang sedang dipakai pengguna:

| Teks | Audio pertama tiba | Seluruh audio siap | Lama audio |
|---|---|---|---|
| 26 huruf (kalimat penutup sekarang) | 1,51 dtk | 1,71 dtk | ~4 dtk |
| 312 huruf | 0,58 dtk | 3,77 dtk | ~59 dtk |
| 1.248 huruf (cerita panjang) | 2,76 dtk | **18,54 dtk** | ~234 dtk |

Dua kesimpulan:

1. **Satu MP3 utuh tidak bisa dipakai untuk teks panjang.** `tts.py`
   sekarang menunggu seluruh audio jadi sebelum mengirimnya — untuk cerita
   panjang itu 18,5 detik hening setelah jawaban muncul. Audio harus dikirim
   per potongan.
2. **edge-tts membuat audio sekitar 12 kali lebih cepat dari lama audionya**
   (18,5 dtk untuk 234 dtk). Potongan berikutnya sudah siap jauh sebelum yang
   sedang diputar habis, jadi membuatnya berurutan sudah cukup — tidak perlu
   paralel.

Jeda sebelum suara mulai juga ikut model: cerita di bagian 2 selesai ditulis
dalam 17 detik tanpa versi Jepang. Diukur ujung-ke-ujung 2026-09-16 dengan
versi Jepang ikut ditulis: jawaban cerita tiba 23,1 detik setelah perintah,
potongan audio pertama 26,3 detik, 5 potongan, versi ucapan 634 huruf.
Perkiraan awal "sekitar dua kali lipat" ternyata terlalu pesimis.

## 5. Pendekatan

**Dipilih: memperluas penanda yang sudah ada.** Sisi Jepang `[UCAP ...]` jadi
seluruh jawaban versi ucapan; sisi Indonesianya tetap satu kalimat penutup.
Perubahan terkecil, dan aturan satu penanda tetap utuh.

Ditolak:

- **Bicara selagi model masih menulis.** Jedanya lebih pendek, tapi speaker
  bisa sudah mengabarkan keberhasilan sebelum LYRA tahu aksinya ditolak —
  persis yang dicegah `agent.py` sekarang dengan mengosongkan kalimat ucapan
  saat ada penolakan. Bagian aliran di `agent.py` juga jadi jauh lebih rumit.
- **Sesi penerjemah terpisah.** Terjemahannya dijamin cocok dengan layar,
  tapi butuh satu proses `claude` lagi yang tetap hidup di mesin ber-RAM
  7,3 GB, dan setiap jawaban menunggu satu giliran tambahan.

## 6. Rancangan

### 6.1 Instruksi model (`agent.py`, blok bahasa Jepang)

Blok yang disisipkan saat `bahasa_suara == "ja"` ditulis ulang. Aturan barunya:

- **Sisi kiri adalah seluruh jawabanmu versi ucapan, dalam bahasa Jepang.**
  Semua yang kamu tulis di layar, diceritakan ulang untuk didengar, diakhiri
  kalimat penutup yang sama maksudnya dengan sisi kanan.
- **Sisi kanan tetap satu kalimat penutup pendek bahasa Indonesia.** Aturan
  kalimat penutup dari `watak.md` (maksimal 15 kata, satu kalimat) berlaku di
  sisi kanan, **dan hanya di sisi kanan**. Ini wajib dinyatakan eksplisit:
  `watak.md` tetap termuat dan menyuruh kalimat yang diucapkan maksimal 15
  kata — tanpa pengecualian tertulis, model menerima dua perintah yang
  bertentangan.
- **Kode, path berkas, URL, dan perintah terminal tidak masuk sisi kiri.**
  Ganti dengan frasa pendek seperti 「コードは画面を見てね」.
- **Daftar diubah jadi kalimat** (まず…、次に…、最後に…), bukan dibacakan
  sebagai butir.
- **Jangan menulis `[` atau `]` di sisi kiri, dan jangan `|` di sisi kanan.**
  Alasannya ada di 6.2.
- **Penanda boleh terdiri dari beberapa baris,** dan tetap baris paling akhir
  jawaban. Penanda lain (`[CATAT]`, `[BUKA]`, `[WEB]`) tetap ditaruh
  sebelumnya dan tidak disebut di sisi kiri.
- Aturan yang sudah ada tetap: huruf Jepang biasa (bukan romaji, nama diri
  pakai katakana), nada santai だ・だよ・ね, terjemahan maksud bukan kata per
  kata.

Contohnya diganti dengan dua: jawaban pendek (sisi kiri dan kanan sama-sama
satu kalimat — terdengar persis seperti sekarang) dan jawaban panjang berisi
daftar dan blok kode.

### 6.2 `ucapan.pisahkan()`

Dua perubahan, keduanya dijaga tes:

1. **Penanda boleh melintasi baris.** Sekarang teks diurai per baris, jadi
   penanda yang isinya berbaris-baris tidak tertangkap sama sekali — dan
   seluruh versi ucapan ikut tampil mentah di panel detail. Penguraian
   dipindah ke seluruh teks, dengan pola isi `[^\[\]]*`: baris baru diterima,
   `[` tidak. Tanpa larangan itu, `[UCAP` yang lupa ditutup menelan teks
   sampai `]` berikutnya di mana pun. Perilaku "baris yang isinya cuma
   penanda dibuang" dipertahankan.
2. **Pemisah bahasa adalah `|` TERAKHIR, bukan yang pertama.** Sisi kiri kini
   panjang dan lebih mungkin memuat `|`; sisi kanan satu kalimat pendek. Membelah
   di `|` pertama akan memotong versi ucapan dan menjadikan sisanya kalimat
   layar. Pemisah lebar `｜` tetap diterima.

`]` di sisi kiri tetap tidak bisa diselamatkan: ia menutup penanda terlalu
cepat. Karena itu dilarang di instruksi, bukan ditangani di pengurai.

Tidak berubah: penanda terakhir yang dipakai kalau ada lebih dari satu; tanpa
pemisah seluruh isi dianggap Jepang; sisi Indonesia menggantikan penanda di
teks bersih.

### 6.3 `tts.pecah_ucapan(teks)` — fungsi murni baru

Memotong teks jadi potongan untuk dibuat audionya satu per satu.

- Batas kalimat: `。！？!?`, baris baru, dan `.` **yang diikuti spasi atau
  akhir teks**. Syarat terakhir itu penting karena fungsi ini juga dipakai
  kalimat Indonesia milik LYRA ("Gagal buka: …"), dan `.` di dalam `chrome.exe`
  bukan akhir kalimat.
- Kalimat digabung sampai sekitar **150 huruf** per potongan. Potongan
  sependek itu selesai dibuat dalam hitungan satu-dua detik (bagian 4), jadi
  suara mulai tak lama setelah jawaban selesai.
- Kalimat tunggal yang lebih dari 150 huruf dipotong di `、` atau `,`; kalau
  tidak ada, dipotong keras di batasnya.
- Teks pendek menghasilkan satu potongan; teks kosong menghasilkan daftar
  kosong.
- Menyambung ulang semua potongan tidak boleh kehilangan kalimat apa pun
  (spasi di batas potongan boleh hilang).

### 6.4 `Tampilan.ucapkan()` berjalan di latar (`ui.py`)

Tanda tangannya tetap `async ucapkan(teks, suara) -> None`, jadi
pemanggilnya — `satu_putaran()` dan pengumuman izin di `ear.py` — tidak
berubah, begitu pula perekam palsu yang menggantikannya di `test_alur.py`.

Yang berubah:

1. Setiap panggilan diberi **nomor bacaan** yang terus naik selama umur
   proses.
2. Nomornya **langsung dikirim** ke halaman: `{"bacaan": n}` — sebelum audio
   apa pun dibuat. Alasannya di 6.6.
3. Pembuatan audio diserahkan ke **satu tugas latar**, lalu `ucapkan()`
   langsung kembali. Tugas itu memotong teks dengan `pecah_ucapan()`, membuat
   audio tiap potongan berurutan, dan mengirim
   `{"suara": "<data uri>", "bacaan": n}` satu per satu.
4. **Bacaan baru membatalkan tugas bacaan lama** sebelum mulai.
5. `hentikan_suara()` membatalkan tugas yang sedang berjalan dari luar.

**Jebakan Python:** event loop hanya memegang referensi lemah ke task. Task
yang tidak disimpan bisa lenyap dikumpulkan sampah di tengah jalan, tanpa
galat. Task bacaan disimpan sebagai atribut `Tampilan`.

Kenapa tidak lagi ditunggu: `satu_putaran()` sekarang menunggu `ucap()`
selesai, dan loop utama menunggu `satu_putaran()`. Dengan audio 18,5 detik,
perintah yang diucapkan selama itu tetap masuk antrean `_masuk` di `ear.py`
tapi baru diproses setelah seluruh audio jadi.

### 6.5 `main.py`

- **Begitu teks baru keluar dari `tunggu_teks()`, loop utama memanggil
  `tampilan.hentikan_suara()`.** Audio bacaan lama tidak terus dibuat dan
  berebut jaringan dengan giliran baru. Halaman sudah berhenti lebih dulu
  (6.6); ini membereskan sisi Python.
- `hentikan_suara()` juga dipanggil di blok `finally` saat LYRA mati.
- **Baris log `UCAP:` diratakan jadi satu baris** (baris baru diganti spasi).
  Log dibaca per baris — termasuk oleh tes yang mencari awalan `UCAP:` — dan
  versi ucapan kini bisa berbaris-baris. Isinya tetap dicatat utuh: log adalah
  satu-satunya jejak apa yang benar-benar terdengar.

### 6.6 Halaman (`ear_page.html`)

`bunyikan(dataUri)` diganti antrean per nomor bacaan. Keadaan halaman:
nomor bacaan terakhir yang pernah diketahui, nomor bacaan yang sedang
diputar, nomor bacaan yang sudah dipotong, antrean potongan, dan audio aktif.

**Menerima pesan bernomor bacaan:**

- Catat nomornya sebagai "terakhir diketahui" — termasuk pesan pembuka
  `{"bacaan": n}` yang belum membawa audio.
- Abaikan kalau suara sedang dimatikan, atau nomornya ≤ nomor yang sudah
  dipotong.
- Potongan dari bacaan yang **lebih baru** menghentikan audio aktif dan
  mengosongkan antrean, lalu mulai bacaan itu — sama seperti sekarang jawaban
  baru memotong suara lama. Pesan pembuka saja tidak menghentikan apa-apa.
- Potongan dari bacaan yang **lebih lama** dari yang sedang diputar
  diabaikan.
- Potongan dimasukkan antrean; kalau tidak ada yang sedang diputar, putar.
  Saat satu potongan `ended`, putar berikutnya.

**`hentikanSuara()`** menghentikan audio aktif, mengosongkan antrean, dan
menandai **nomor terakhir yang diketahui** sebagai dipotong. Dipanggil dari:

- **Awal `dengar()`** — jalur hotkey dan tombol mikrofon. Ditaruh sebelum
  pemeriksaan `SpeechRecognition`, supaya suara tetap berhenti walau
  pengenalan suara tidak tersedia. Menekan hotkey lalu diam juga menghentikan
  bacaan, jadi hotkey sekaligus jadi tombol "diam".
- **Chip saran dan kotak ketik** — keduanya juga memberi perintah baru.
- **Ikon suara saat dimatikan.** Sekarang ikon itu hanya membuang audio
  berikutnya; bacaan empat menit yang sedang berjalan harus ikut berhenti.

**Kenapa nomor dikirim sebelum audio pertama.** Potongan pertama baru tiba
satu-dua detik setelah jawaban selesai. Kalau pengguna menekan hotkey di
jendela itu dan halaman belum tahu nomor bacaannya, `hentikanSuara()` tidak
punya apa pun untuk ditandai — potongan yang tiba sesudahnya dianggap bacaan
baru dan **berbunyi selagi mikrofon mendengarkan**. Pesan pembuka menutup
jendela itu sampai tinggal latensi WebSocket lokal.

**Kenapa potongan milik bacaan yang dipotong harus diabaikan, bukan cukup
menghentikan audio.** Python terus membuat dan mengirim potongan sampai
perintah berikutnya tiba (6.5). Tanpa penolakan bernomor, potongan susulan
langsung melanjutkan cerita di tengah pengguna berbicara.

**Lain-lain:**

- Pesan "Klik halaman ini sekali supaya Chrome mengizinkan suara" muncul
  sekali per bacaan, bukan sekali per potongan.
- `window.J.bersuara` (riak orb) tetap menyala selama antrean masih berisi,
  dan padam saat antrean habis atau bacaan dihentikan.

### 6.7 Kalau gagal

- **Satu potongan gagal dibuat atau dikirim:** sisa bacaan itu dihentikan
  diam-diam. Potongan tidak dilompati — cerita yang meloncat di tengah lebih
  membingungkan daripada suara yang berhenti. Teksnya tetap di layar. Tugas
  latar menelan semua galatnya sendiri, sesuai prinsip `ucapkan()` sekarang:
  kegagalan suara tidak boleh menghentikan LYRA.
- **Model tidak menulis penanda, atau formatnya rusak:** yang diucapkan
  cadangan 「画面を見てね。」, seperti sekarang.
- **Aksi ditolak, tugas web, atau gagal buka:** tidak berubah. Kalimat ucapan
  model sudah diganti kalimat milik LYRA sebelum sampai ke speaker.

## 7. Pengujian

### 7.1 pytest

Tes ditulis dulu dan dipastikan gagal sebelum kodenya.

- `test_ucapan.py`: penanda berbaris banyak terbaca utuh; pemisah `|`
  terakhir (sisi kiri yang memuat `|` tidak terbelah); 23 tes lama tetap
  lulus.
- `test_tts.py`: `pecah_ucapan` — teks pendek satu potongan; batas kalimat
  Jepang dan Indonesia; `.` di dalam kata bukan batas; tidak ada potongan
  melebihi batas; tidak ada kalimat hilang saat disambung; kalimat panjang
  dipotong di `、`, dan yang tanpa `、` maupun `,` dipotong keras; teks kosong
  tanpa potongan.
- `test_ui.py` (edge-tts dipalsukan, tanpa jaringan): pesan nomor bacaan
  terkirim sebelum potongan pertama; `ucapkan()` kembali sebelum semua audio
  jadi; potongan terkirim berurutan dengan nomor yang sama; bacaan baru
  membatalkan yang lama dan tidak ada potongan lama terkirim sesudahnya;
  `hentikan_suara()` membatalkan; potongan gagal menghentikan sisanya tanpa
  melempar.
- `test_agent.py`: instruksi Jepang memuat aturan baru (seluruh jawaban,
  pengecualian 15 kata hanya sisi kanan, kode/path/URL diganti frasa, larangan
  `[ ]`); mode `id` tetap tidak menyisipkan blok itu.
- `test_alur.py`: jawaban Jepang berbaris banyak sampai utuh ke speaker,
  layar tetap kalimat Indonesia pendek; baris log `UCAP:` tetap satu baris.

**Tidak terjangkau pytest:** panggilan `hentikan_suara()` di loop utama
`main.py` — loop itu tidak punya tes. Diperiksa di 7.3.

### 7.2 Chrome headless

Perilaku halaman di luar jangkauan pytest. Lewat `tools/periksa_halaman.py`,
dengan pesan bacaan dan audio pendek disuntikkan langsung ke penangan pesan
halaman:

1. Tiga potongan satu bacaan diputar berurutan, bukan saling memotong.
2. `dengar()` di tengah bacaan: audio berhenti, potongan susulan bernomor
   sama diabaikan.
3. Pesan pembuka bacaan tiba, `dengar()` dipanggil sebelum potongan pertama:
   potongan pertama diabaikan.
4. Kotak ketik, chip, dan ikon suara masing-masing menghentikan bacaan.
5. Bacaan yang lebih baru memotong bacaan lama; potongan bacaan lama yang
   datang terlambat diabaikan.

Ujinya ada di `tools/uji_antrean_suara.py`. Audio diganti tiruan yang
"selesai" setelah beberapa ratus milidetik — yang diuji logika antrean dan
pemotongan, bukan kemampuan Chrome memutar MP3 — jadi Chrome tidak perlu
`--autoplay-policy`, dan penolakan autoplay bisa ditiru dengan sengaja.
Proses Chrome dibersihkan dengan `taskkill /PID <pid> /T /F`, bukan
`terminate()` (lihat CLAUDE.md).

### 7.3 Ujung-ke-ujung dengan Claude asli

Memakai kuota langganan untuk beberapa giliran.

- Pastikan tidak ada LYRA lama di port 8765/8766 sebelum menyalakan.
- Minta cerita misteri panjang: baris `UCAP:` di log berisi seluruh cerita
  Jepang; ukur jeda perintah → potongan audio pertama, dan catat angkanya
  menggantikan perkiraan di bagian 4. Acuannya log, bukan klien uji — klien
  WebSocket terakhir yang menang.
- Tanya soal kode: sisi Jepang tidak berisi kode, path, atau URL.
- Jawaban pendek ("halo"): masih terdengar satu kalimat.

### 7.4 Yang hanya bisa dicoba pengguna

Menekan hotkey di tengah cerita dengan mikrofon sungguhan, dan memastikan
pengenalan suara tidak ikut menangkap sisa suara LYRA. Dicatat di "Yang belum
selesai" di CLAUDE.md sampai dicoba.

## 8. Dokumentasi

CLAUDE.md:

- Catatan **"Kedua bahasa WAJIB satu penanda"** diperbarui: sisi Jepang kini
  seluruh jawaban versi ucapan, dan kenapa itu tidak membuka lagi kegagalan
  lama (penandanya tetap satu; yang bertambah panjang isinya, bukan jumlahnya).
- Keputusan baru: **suara dikirim per potongan, bukan satu MP3** — dengan
  angka 18,5 dtk vs potongan pertama dalam hitungan detik.
- Keputusan baru: **bacaan bernomor; potongan milik bacaan yang dipotong
  diabaikan** — dengan dua alasan balapannya dari 6.6.
- Jumlah tes diperbarui; tabel struktur menyebut `pecah_ucapan` di `tts.py`.

## 9. Risiko yang diterima

- **Kuota lebih cepat habis** untuk jawaban panjang, karena model menulisnya
  dua kali.
- **Suara mulai lebih lambat** untuk jawaban panjang, karena menunggu model
  selesai menulis versi Jepangnya. Diukur di 7.3.
- **Model bisa melanggar format** — misalnya menulis `]` di sisi kiri. Akibat
  terburuknya sama dengan hari ini: cadangan 「画面を見てね。」 dan jawaban
  lengkap tetap di layar.
- **`[` di sisi kiri membuat versi ucapan sempat berkelebat di layar** selagi
  ditulis, karena `bersihkan_tumbuh()` memotong dari `[` terakhir. Hilang
  begitu jawaban selesai. Dilarang di instruksi.
- **Log jadi panjang** — satu cerita bisa ribuan huruf per baris `UCAP:`.
  Diterima demi jejak apa yang benar-benar terdengar.

## 10. Yang sengaja TIDAK dikerjakan

- **Membacakan jawaban penuh di mode `id`.** Pengguna memakai `ja`, dan
  CLAUDE.md menuntut `id` tidak berubah. Kalau nanti dibutuhkan, mode `id`
  butuh penyaring kode di Python karena modelnya tidak menulis versi ucapan.
- **Suara mulai selagi model masih menulis.** Lihat bagian 5.
- **Tombol stop terpisah.** Pengguna memilih memotong lewat perintah.
- **Melanjutkan bacaan yang dipotong.** Bacaan yang dipotong selesai.
- **Memberi tahu Python saat halaman memotong.** Sampai perintah berikutnya
  tiba, Python tetap membuat sisa potongan yang lalu diabaikan halaman —
  biayanya cuma lalu lintas jaringan ke layanan gratis. Menambah pesan balik
  dari halaman tidak sepadan untuk sekarang.

## 11. Perubahan sesudah tinjauan kode (2026-09-16)

Tinjauan `/code-review` atas implementasi menemukan 13 hal. Yang diperbaiki:

- **LYRA bisu total setelah dinyalakan ulang dengan tab tetap terbuka.**
  Nomor bacaan di halaman bertahan melewati sambung ulang, sementara proses
  baru menghitung dari 1. Setiap `ws.onopen` kini me-reset nomornya.
- **Halaman hanya memutar bacaan yang diumumkan kepadanya.** Tab yang
  tersambung ulang atau dimuat ulang di tengah bacaan tidak lagi memutar
  cerita dari tengah. Bacaan yang diumumkan selagi suara dimatikan langsung
  dianggap dipotong, jadi menyalakan suara lagi tidak melanjutkannya.
- **Bacaan yang diumumkan selagi mikrofon mendengarkan tidak diputar,** dan
  pantulan `{ucapan}` — tanda Python memulai giliran baru — menghentikan sisa
  bacaan lama dari jalur masuk mana pun.
- **Jeda dari luar (tombol media keyboard) menghentikan bacaan.** Dulu
  antreannya macet dengan orb terus beriak. Pemeriksaannya wajib memakai
  `ended`, karena saat audio habis 'pause' datang lebih dulu daripada 'ended'.
- **Hotkey ikut menghentikan pembuatan audio di Python** (`picu_dengar`). Ikon
  suara dan tombol mikrofon yang ditekan tanpa berbicara masih hanya
  menghentikan halaman — bagian 10 tetap berlaku untuk keduanya.
- **`[UCAPテスト` tanpa spasi kini terbaca.** `\b` menganggap huruf Jepang
  sebagai huruf kata; diganti batas yang hanya menolak huruf latin. Model juga
  dilarang memakai `[` dan `]` di kedua sisi, bukan hanya sisi kiri.
- **`pecah_ucapan`:** teks sampai 200 huruf (`BATAS_UTUH`, sama dengan
  `BATAS_RINGKASAN`) tidak dipotong, supaya mode `id` benar-benar tidak
  berubah; pemotongan keras mundur ke spasi terakhir; potongan tanpa huruf
  dibuang karena edge-tts menolaknya dengan `NoAudioReceived`.
- **Teks tumbuh yang tidak berubah tidak dikirim ulang** selama model menulis
  versi ucapan Jepang.
- Uji halaman dan tes baris baru diperkuat, supaya regresi yang sama
  tertangkap.

Diterima tanpa perubahan:

- **`[UCAP` yang lupa ditutup bisa menelan baris sampai `]` berikutnya** dari
  panel detail. Butuh model menulis `[UCAP` tanpa penutup lalu `]` telanjang
  sebelum penanda asli, dan akibatnya sebatas teks di panel detail. Pengaman
  tambahannya membuat pengurai jauh lebih rumit.

Diputuskan pengguna sesudah tinjauan:

- **Batas waktu satu giliran dinaikkan dari 60 ke 120 detik** (`batas_detik`
  di `config/lyra.toml`). Cerita 634 huruf selesai dalam 23,1 detik; cerita
  dua sampai tiga kali lebih panjang bisa mendekati 60 detik, dan giliran yang
  lewat batas kehilangan seluruh jawabannya. Imbalannya, Claude yang benar-
  benar macet baru dinyatakan "terlalu lama" setelah dua menit.

### Tinjauan commit suara Jepang (`1ed75a3`)

Tinjauan kedua, atas commit yang mendahului fitur ini, menemukan 14 hal. Lima
di antaranya sudah hilang sendiri karena perbaikan di atas. Yang diperbaiki
sesudahnya:

- **Kurung siku di isi penanda** membuat pola ketatnya tidak cocok sama
  sekali, jadi penanda bocor mentah ke layar dan seluruh ucapan hilang.
  Sekarang ada jalur longgar: penanda TERAKHIR sampai `]` terakhir.
- **Penanda terakhir tanpa sisi Indonesia** tidak lagi mengosongkan kalimat
  layar; yang sudah terbaca dari penanda sebelumnya dipertahankan.
- **Dua penanda dalam satu baris** kini hanya menyisakan kalimat penanda
  terakhir di panel detail.
- **Nilai `[suara] bahasa` dinormalkan** ("JA", "ja-JP", "jp" semuanya "ja"),
  dan LYRA memperingatkan saat menyala kalau nama suara dan bahasanya tidak
  sepasang.
- **`IZIN_JA` dijaga tes** supaya kuncinya tidak menyimpang dari `_UCAPAN` di
  `ear.py` — aturan yang sudah ada di CLAUDE.md, tapi belum pernah diuji.
- **Rantai `and` di `_siapkan_prompt()` dihapus.** Berkas watak dikembalikan
  apa adanya kalau tidak ada bagian tambahan yang jadi, jadi menambah bagian
  baru tidak lagi berarti menyunting dua tempat yang harus sinkron.

Ditolak:

- **"Mode `id` harus mengabaikan penanda sepenuhnya."** Penandanya tetap
  dibuang dari teks; kalau tidak, TTS membacakan kurung sikunya keras-keras.
- **"`config/lyra.toml` tidak boleh berisi setelan Jepang."** Berkas itu
  konfigurasi pribadi pengguna di repo pribadi, dan suara Jepang memang
  pilihannya sendiri.
- **"Satukan empat pengurai penanda jadi satu helper."** `ucapan.pisahkan`
  justru kini berbeda dari tiga lainnya: ia mengurai seluruh teks dan boleh
  melintasi baris, sementara `catat`, `buka`, dan `pengemudi` per baris.

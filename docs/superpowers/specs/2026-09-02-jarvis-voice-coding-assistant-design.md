# JARVIS — Asisten Coding Berbasis Suara

**Tanggal:** 2026-09-02
**Status:** Desain, menunggu tinjauan pengguna
**Revisi:** Arsitektur diubah setelah anggaran ditetapkan — pengenalan suara
pindah ke browser, otak memakai langganan yang sudah ada.

---

## 1. Tujuan

Memberi asisten coding sebuah telinga dan mulut, supaya bisa diperintah tanpa
melepas tangan dari editor.

Pengguna menahan hotkey, mengucapkan perintah, lalu melepas. Agent mengerjakan
perintah itu di dalam proyek yang sedang aktif, menjawab satu kalimat dengan
suara, dan menampilkan detail lengkapnya di jendela status.

Yang dibangun **bukan** otak agent-nya — itu sudah ada dan matang. Yang
dibangun adalah lapisan suara di sekelilingnya, plus gerbang izin agar akses
penuh ke komputer tetap aman.

## 2. Batasan

### 2.1 Anggaran: nol rupiah tambahan

Ini batasan yang paling membentuk desain. Pengguna tidak ingin tagihan baru,
jadi setiap bagian harus gratis atau memakai langganan yang sudah dibayar.

| Bagian | Biaya | Cara |
|---|---|---|
| Otak | Rp 0 | Claude Agent SDK di atas langganan Claude Code |
| Pengenalan suara | Rp 0 | Web Speech API bawaan Chrome |
| Suara balasan | Rp 0 | `edge-tts`, suara neural Microsoft |
| Sisanya | Rp 0 | Pustaka sumber terbuka |

**Biaya sebenarnya bukan uang, tapi kuota.** Setiap perintah suara memakan
jatah langganan yang sama dengan kerja coding harian. JARVIS yang boros akan
membuat Claude Code mentok di tengah pekerjaan. Karena itu JARVIS memakai
setelan model sendiri yang lebih hemat, terpisah dari setelan Claude Code
utama pengguna (lihat 6.2).

### 2.2 Mesin sasaran

Windows 11, AMD Ryzen 3 7320U (4 core / 8 thread), RAM 7,3 GB, grafis
terintegrasi tanpa GPU khusus.

RAM 7,3 GB dengan Windows yang sudah memakan 3–4 GB tidak menyisakan ruang
untuk model pengenalan suara lokal yang cukup akurat. Model kecil yang muat
lemah pada kalimat campur Indonesia–Inggris — cara bicara normal seorang
developer. Ini alasan kedua pengenalan suara dipindah ke browser: selain
gratis, bebannya juga nol.

### 2.3 Pengguna

Developer JavaScript tahap menengah, terbiasa Node dan React, Python terpasang
tapi jarang dipakai.

## 3. Alur pengguna

1. Chrome berjalan dengan satu tab "telinga" terbuka (lihat 5.2).
2. Pengguna sedang mengetik di editor, tangan di keyboard.
3. Menahan `Ctrl+Alt+Space` dan berbicara: *"perbaiki error di file yang
   barusan saya buka."*
4. Melepas tombol. Pendengaran berhenti.
5. Jendela status menampilkan teks hasil pendengaran, agar pengguna tahu
   perintahnya tertangkap benar.
6. Agent mengerjakan di dalam folder proyek aktif.
7. Jika ada aksi tak-terbalikkan, dialog konfirmasi muncul dan menunggu klik.
8. Jawaban satu kalimat diucapkan lewat speaker; detail lengkap muncul di
   jendela status dan tercatat di berkas log.

## 4. Arsitektur

Satu proses Python berumur panjang, ditambah satu halaman web lokal yang
berjalan di tab Chrome sebagai telinga.

```
        ┌──────────────── Chrome (tab telinga) ─────────────────┐
        │  halaman lokal · Web Speech API · bahasa id-ID        │
        └────────────▲──────────────────────────┬───────────────┘
                     │ "mulai dengar"           │ teks hasil
                     │                          ▼
        ┌────────────┴──────── proses Python ───────────────────┐
        │                                                       │
        │  hotkey ──▶ server WebSocket lokal ──▶ teks perintah  │
        │                                            │          │
        │                                            ▼          │
        │                                  Claude Agent SDK     │
        │                                cwd = proyek aktif     │
        │                              tool: baca/tulis, bash   │
        │                                            │          │
        │                        ┌───────────────────┤          │
        │                        ▼                   ▼          │
        │                gerbang izin        ringkasan 1 kalimat│
        │             (aksi tak-terbalikkan)         │          │
        │                        │                   ▼          │
        │               dialog konfirmasi     edge-tts ──▶ suara│
        │                                            +          │
        │                                     jendela detail    │
        │                                            +          │
        │                                           log         │
        └───────────────────────────────────────────────────────┘
```

### Modul

Setiap modul punya satu tanggung jawab, antarmuka yang jelas, dan bisa diuji
sendiri tanpa modul lain.

| Modul | Tanggung jawab | Antarmuka |
|---|---|---|
| `hotkey` | Deteksi tahan/lepas kombinasi tombol global | Memanggil callback saat mulai dan selesai |
| `ear` | Server WebSocket + halaman web pendengar | `listen() -> str` (teks perintah) |
| `agent` | Jaga proses claude hidup dan kirim perintah | `run(teks) -> Hasil` |
| `permissions` | Susun daftar tool yang diizinkan | `daftar_tool() -> list[str]` |
| `tts` | Ubah teks jadi audio dan mainkan | `speak(teks: str)` |
| `ui` | Jendela status | Dipanggil oleh modul lain |
| `state` | Proyek aktif, sesi percakapan, konfigurasi | Baca/tulis konfigurasi |

`ear` sengaja dibungkus di balik satu fungsi `listen()` yang mengembalikan
teks. Isinya bisa diganti tanpa menyentuh modul lain — diganti Whisper API
kalau ketergantungan pada Chrome ternyata mengganggu, diganti Whisper lokal
kalau nanti pengguna punya mesin lebih kuat, atau diganti versi palsu saat
pengujian.

### Pustaka

| Kebutuhan | Pustaka | Alasan |
|---|---|---|
| Hotkey global | `pynput` | Bekerja di Windows tanpa hak administrator |
| Jembatan ke browser | `websockets` | Ringan, tanpa kerangka kerja web |
| Suara balasan | `edge-tts` | Gratis, suara neural Indonesia, tanpa beban CPU |
| Jendela & dialog | `tkinter` | Bawaan Python, tidak perlu dipasang |
| Otak agent | `claude-agent-sdk` | Sudah membawa tool file dan terminal |

## 5. Keputusan desain

### 5.1 Otak memakai langganan, bukan kredit API

Pengguna tidak punya `ANTHROPIC_API_KEY`; otentikasinya lewat login Claude
Code (`.credentials.json`). Per dokumentasi resmi Anthropic per 2026-09-02,
Claude Agent SDK, `claude -p`, dan pemakaian aplikasi pihak ketiga masih
mengambil dari kuota langganan. Pemisahan kredit yang sempat diumumkan untuk
15 Juni 2026 ditunda dan belum berlaku.

> **Peringatan yang harus dijaga:** kalau `ANTHROPIC_API_KEY` suatu saat
> dipasang di variabel lingkungan — misalnya untuk proyek lain — kunci itu
> **diam-diam menang** atas login langganan, dan JARVIS mulai menagih kredit
> API tanpa pemberitahuan. Saat program mulai, JARVIS memeriksa variabel ini
> dan menolak jalan sambil menjelaskan kalau menemukannya.

Kebijakan ini bisa berubah. Kalau suatu saat berubah, yang perlu diganti hanya
setelan model dan sumber otentikasi — batas antar modul sudah menampung itu.

**Otak harus berupa proses yang tetap hidup, bukan dipanggil per perintah.**
Diukur di mesin pengguna pada 2026-09-02: `claude -p` dengan model Haiku dan
prompt sepele memakan 8,8–10,5 detik, konsisten pada pemanggilan berulang. Itu
ongkos menyalakan program, bukan lambatnya model. Sepuluh detik hening setelah
pengguna selesai bicara membuat alat ini tidak terpakai.

Karena itu JARVIS menyalakan satu proses Claude saat mulai dan menjaganya tetap
hidup, lalu mengirim tiap perintah lewat jalur yang sudah terbuka. Ongkos
penyalaan dibayar sekali. CLI mendukung ini lewat `--input-format` dan
`--output-format stream-json` bersama `--print`, tapi **ini belum diverifikasi
jalan** dan harus dibuktikan sebelum modul lain dibangun (lihat 8).

Target yang harus dicapai: **di bawah 3 detik** dari pengguna melepas tombol
sampai agent mulai bekerja.

### 5.2 Pengenalan suara di dalam Chrome

Web Speech API bawaan Chrome gratis, mendukung `id-ID` dengan baik, dan
membebani CPU nol karena pemrosesannya tidak di mesin ini.

Tukarannya nyata dan harus disebut: **satu tab Chrome harus tetap terbuka**
selama JARVIS dipakai. Halamannya dilayani dari `localhost` oleh proses Python
sendiri, dan izin mikrofon diberikan sekali untuk asal itu.

**Risiko utama desain ini:** Chrome membatasi aktivitas tab yang tidak aktif,
dan pengenalan suara di tab latar belakang bisa tersendat atau berhenti. Ini
belum diverifikasi dan harus diuji paling awal dalam implementasi — sebelum
modul lain dibangun. Kalau terbukti tidak andal, penanganannya berurutan:
jadikan tab itu jendela Chrome kecil yang selalu di atas; kalau masih gagal,
tukar `ear` ke Whisper API berbayar (~Rp 20 per perintah). Karena `ear` sudah
terbungkus satu fungsi, penukaran itu tidak menyentuh modul lain.

### 5.3 Satu proses Python, bukan Python + Node

Program ini harus hidup terus di latar belakang. Dua proses yang saling bicara
berarti dua kali lipat kemungkinan rusak.

Pengguna lebih nyaman di JavaScript, dan itu tukarannya yang nyata. Tapi modul
di luar `agent` semuanya kecil dan jarang disentuh setelah jadi, dan modul
`agent` lebih banyak konfigurasi (prompt sistem, aturan izin) daripada logika.

Perlu dicatat: tab Chrome membuat sistem ini tetap punya dua bagian yang
berjalan. Bedanya, halaman webnya sangat kecil dan tidak menyimpan keadaan —
kalau ia mati, ia tinggal dimuat ulang tanpa kehilangan apa pun.

### 5.4 Proyek aktif ditentukan eksplisit, bukan ditebak

Perintah *"perbaiki file itu"* tidak punya arti tanpa konteks folder.

Menebak dari jendela yang sedang aktif memang lebih nyaman, tapi tebakan yang
meleset berarti agent mengedit berkas di proyek yang salah — kesalahan yang
mahal dan tidak langsung ketahuan. Karena itu v1 memakai proyek aktif yang
disetel pengguna, lewat suara (*"pindah ke proyek CRM"*) atau lewat jendela
status. Nilai bawaannya adalah proyek terakhir yang dipakai.

### 5.5 Percakapan berlanjut antar perintah

Kerja coding lewat suara selalu bertahap: *"perbaiki itu"* lalu *"bukan, yang
satunya"*. Tanpa konteks yang bertahan, perintah kedua tidak bisa dimengerti.

Konteks disimpan sampai salah satu terjadi: pengguna berkata *"mulai baru"*,
pengguna berpindah proyek, atau 15 menit tanpa perintah.

Batas 15 menit ini juga menghemat kuota — percakapan yang panjang mengirim
ulang riwayat yang makin besar setiap giliran.

### 5.6 Daftar putih, bukan dialog konfirmasi

**Direvisi 2026-09-02 setelah pengujian risiko.** Rancangan awal adalah
mencegat aksi berbahaya lalu menampilkan dialog "izinkan / tolak". Pengujian
membuktikan itu tidak mungkin: `--permission-mode manual` **menolak** aksi,
bukan **menanyakannya**, dan tidak ada saluran untuk menyetujui di tengah
giliran (lihat `spikes/HASIL.md`).

Yang dipakai sebagai gantinya: JARVIS menjalankan otaknya dengan daftar tool
yang diizinkan secara eksplisit. Aksi di luar daftar itu **mustahil dilakukan
lewat suara** — bukan ditanyakan, tapi memang tidak tersedia.

Diizinkan (kerja sehari-hari lewat suara):

- Membaca berkas, mencari isi berkas, menelusuri folder
- Mengubah dan menulis berkas **di dalam folder proyek aktif**
- Perintah shell yang tidak merusak

Tidak tersedia lewat suara sama sekali:

- Menghapus berkas atau folder
- Menulis ke luar folder proyek aktif
- Perintah git yang mengirim keluar: `push`, `reset --hard`, `clean`
- Memasang atau menghapus paket
- Perintah jaringan yang mengirim data keluar

Saat agent menabrak batas ini, aliran keluaran memuat pesan
`system/permission_denied`. JARVIS menangkapnya dan **mengatakannya dengan
jelas** — misalnya *"Saya tidak boleh menghapus berkas lewat suara."* — bukan
diam atau menjawab seolah berhasil.

#### Batas sebenarnya, setelah diverifikasi

Pengujian Tugas 8 menemukan dua hal yang harus dicatat jujur.

**Pertama, `--restricted` wajib.** Tanpa flag itu sesi mewarisi
`settings.json` pengguna, dan daftar izin pribadinya digabung dengan daftar
putih JARVIS. Terbukti: `npm install` benar-benar dijalankan dan menulis ke
folder home pengguna, karena `Bash(npm install *)` ada di izin pribadi mereka.
Setelah `--restricted` dipasang, aksi yang sama ditolak.

**Kedua, pola `Bash(...)` bukan yang menahan.** `echo` tidak ada di daftar
putih tapi tetap dijalankan, sementara `rm` dan `npm install` ditolak. Yang
menentukan adalah penilaian risiko bawaan Claude Code di bawah
`--permission-mode manual`, bukan daftar yang JARVIS susun.

Batasan path pada `Edit(...)` dan `Write(...)` **terbukti bekerja** —
penulisan di luar folder proyek ditolak.

**Keputusan yang diambil: Bash dicabut sepenuhnya.** Batas yang tidak bisa
dijamin bukan batas. Karena pola `Bash(...)` tidak menentukan apa pun, tool
Bash tidak diberikan ke agent sama sekali lewat `--tools`.

Diverifikasi langsung dari pesan `init` CLI — bukan dari menafsirkan jawaban
model. Tool yang aktif tepat lima:

```
Edit, Glob, Grep, Read, Write
```

Bash, PowerShell, WebFetch, WebSearch, dan Task tidak ada. Agent secara
harfiah tidak punya cara menjalankan perintah shell atau menyentuh jaringan.

Jaminan yang sekarang bisa diklaim:

- Tidak ada perintah shell yang bisa dijalankan lewat suara — terbukti dari
  daftar tool aktif, bukan dari perilaku model
- Penulisan hanya di dalam folder proyek aktif — terbukti: penulisan ke luar
  ditolak
- Tidak ada akses jaringan

Ongkosnya jujur: menjalankan test atau perintah git lewat suara **tidak
tersedia di v1**. Pengguna mengetiknya sendiri di terminal. Itu tukaran yang
disengaja — v1 bertujuan membuktikan bahwa perintah suara berguna untuk
membaca, menjelaskan, dan memperbaiki kode, dan ketiganya tidak butuh shell.

Kalau nanti terasa terlalu sempit, Bash bisa dikembalikan — tapi dengan
kesadaran penuh bahwa batasnya akan kembali jadi milik Claude Code.

Konsekuensinya jujur: aksi berbahaya dikerjakan sendiri oleh pengguna di luar
JARVIS. Untuk v1 itu justru tepat. Maksud sebenarnya dari gerbang izin adalah
"perintah suara yang salah dengar tidak boleh merusak apa pun", dan daftar
putih memenuhi maksud itu lebih rapat daripada dialog — tidak ada tombol yang
bisa diklik karena terburu-buru.

Alasan rancangan awal memilih dialog — bahwa "ya" dan "tidak" terlalu mudah
tertukar oleh pengenalan suara — tetap berlaku dan sekarang jadi tidak relevan:
tidak ada konfirmasi apa pun, lewat suara maupun tombol.

### 5.7 Suara untuk ringkasan, layar untuk detail

Membacakan diff kode dengan suara tidak berguna dan memakan waktu. Agent
diminta selalu mengakhiri kerjanya dengan satu kalimat ringkas — itu yang
diucapkan. Isi lengkap, berkas yang tersentuh, dan perintah yang dijalankan
ditampilkan di jendela status dan ditulis ke log harian.

### 5.8 Teks hasil pendengaran ditampilkan sebelum dieksekusi

Pengguna perlu tahu apa yang didengar sistem, terutama saat salah tangkap.
Teksnya muncul di jendela status begitu tersedia, sebelum agent mulai bekerja.

## 6. Konfigurasi

### 6.1 Berkas

`config/jarvis.toml` menyimpan pengaturan tidak rahasia: hotkey, daftar folder
proyek, pilihan suara TTS, model, tingkat usaha, batas waktu sesi, dan port
WebSocket lokal.

Tidak ada kunci API yang perlu disimpan. `.gitignore` tetap menutup `.env`,
`config/secrets.toml`, dan `*.key` sejak commit pertama, sebagai pengaman kalau
suatu saat ada rahasia yang masuk.

### 6.2 Setelan hemat kuota

Setelan Claude Code pengguna saat ini adalah `model: opus` dengan
`effortLevel: xhigh` — paling kuat pada usaha paling tinggi. Itu tepat untuk
refactor besar, tapi berlebihan untuk *"perbaiki typo di baris 34"*, dan
memakan kuota jauh lebih cepat.

JARVIS memakai setelan sendiri yang lebih hemat, ditentukan di
`config/jarvis.toml`. **Setelan Claude Code pengguna tidak disentuh.** Angka
awalnya ditetapkan saat implementasi berdasarkan pengukuran nyata, bukan
tebakan, lalu disesuaikan setelah dipakai.

## 7. Penanganan kesalahan

Prinsipnya: setiap kegagalan harus terdengar, dan tidak boleh menggantung.

| Kegagalan | Perilaku |
|---|---|
| Tab Chrome tertutup atau tidak terhubung | Ucapkan "telinga tidak terhubung", tampilkan cara membukanya |
| Tidak ada internet | Ucapkan "tidak ada koneksi", batalkan perintah |
| Pendengaran tidak menghasilkan teks | Ucapkan "tidak terdengar", jangan panggil agent |
| Pendengaran lebih dari 10 detik tanpa hasil | Hentikan, ucapkan kegagalannya |
| Agent gagal | Ucapkan satu kalimat, tulis jejak lengkap ke log |
| Kuota langganan habis | Ucapkan sejelasnya, jangan diam — ini akan terjadi |
| `ANTHROPIC_API_KEY` terpasang | Tolak jalan saat mulai, jelaskan risiko tagihannya |
| Perintah lebih dari 60 detik | Hentikan otomatis dan proses apa adanya |

Program tidak boleh berhenti sendiri karena salah satu kegagalan di atas. Ia
kembali ke keadaan menunggu hotkey.

## 8. Pengujian

**Uji dua risiko lebih dulu.** Sebelum modul apa pun dibangun, dua asumsi harus
dibuktikan. Keduanya sanggup membatalkan seluruh proyek, dan keduanya murah
diuji sekarang tapi mahal kalau baru ketahuan di akhir.

1. **Otak yang tetap hidup** (lihat 5.1). Apakah satu proses `claude` bisa
   dijaga hidup dan menerima banyak perintah lewat `stream-json`, dengan
   jawaban di bawah 3 detik? Kalau tidak bisa, tidak ada asisten suara yang
   layak dipakai — ini diuji paling pertama.
2. **Telinga di tab latar belakang** (lihat 5.2). Apakah Web Speech API tetap
   andal saat tab Chrome tidak sedang aktif? Kalau tidak, jatuh ke jendela
   Chrome kecil yang selalu di atas, lalu ke Whisper API berbayar.

**Modul terpisah.** `tts` menghasilkan berkas audio tidak kosong.
`permissions` menerima daftar tool call contoh dan mengembalikan keputusan yang
benar — termasuk memastikan `rm -rf` dan `git push` selalu tertahan. `ear`
diuji dengan klien WebSocket palsu.

**Alur penuh tanpa suara.** Dengan `ear` diganti versi palsu yang mengembalikan
teks tetap, seluruh alur dari pemicu sampai jawaban bisa dijalankan berulang di
dalam pengujian otomatis, tanpa mikrofon dan tanpa Chrome.

**Manual.** Kualitas pendengaran bahasa Indonesia campur, kewajaran suara
balasan, kenyamanan hotkey, dan pemakaian kuota per perintah hanya bisa dinilai
dengan dipakai langsung.

## 9. Di luar lingkup v1

- Wake word ("Hey Jarvis") — mikrofon selalu aktif, jauh lebih rumit
- Kendali aplikasi desktop dan mouse
- Mode mendengar terus-menerus
- Deteksi otomatis proyek aktif dari jendela
- Beberapa proyek aktif sekaligus

Kendali browser tidak masuk daftar ini karena sudah tersedia lewat ekstensi
Claude in Chrome, di luar proyek ini.

## 10. Kriteria sukses

v1 berhasil kalau, setelah dipakai satu minggu:

1. Pengguna memakainya tanpa diminta, karena lebih cepat daripada mengetik.
2. Pengenalan suara menangkap perintah bahasa Indonesia campur dengan benar
   pada sebagian besar percobaan.
3. Tidak pernah terjadi perubahan berkas yang tidak diinginkan.
4. Pemakaian kuota tidak mengganggu kerja coding harian di Claude Code.
5. Ketergantungan pada tab Chrome tidak terasa merepotkan sehari-hari.

Kriteria pertama yang paling menentukan. Kalau alat ini dibuat lalu tidak
dipakai, tambahan fitur tidak akan memperbaikinya — yang salah asumsi dasarnya.

---

## Lampiran: sumber yang diverifikasi

- [Use the Claude Agent SDK with your Claude plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)
  — dasar keputusan 5.1
- Diperiksa langsung di mesin pengguna pada 2026-09-02: tidak ada
  `ANTHROPIC_API_KEY`, otentikasi lewat `.claude/.credentials.json`, CLI
  `claude` mendukung `-p/--print`.

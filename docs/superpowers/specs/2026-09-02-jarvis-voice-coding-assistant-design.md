# JARVIS — Asisten Coding Berbasis Suara

**Tanggal:** 2026-09-02
**Status:** Desain disetujui, siap masuk rencana implementasi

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

## 2. Konteks dan batasan

**Mesin sasaran:** Windows 11, AMD Ryzen 3 7320U (4 core / 8 thread), RAM
7,3 GB, grafis terintegrasi tanpa GPU khusus.

Batasan ini yang membentuk desainnya. RAM 7,3 GB dengan Windows yang sudah
memakan 3–4 GB tidak menyisakan ruang untuk model pengenalan suara lokal yang
cukup akurat. Model kecil yang muat (`whisper base`) lemah pada bahasa
Indonesia, terutama kalimat campur Indonesia–Inggris yang jadi cara bicara
normal seorang developer. Karena itu pengenalan suara dijalankan di cloud, dan
mesin lokal hanya menangani perekaman dan pemutaran audio — keduanya nyaris
tanpa beban CPU.

**Pengguna:** developer JavaScript tahap menengah, terbiasa Node dan React,
Python terpasang tapi jarang dipakai.

## 3. Alur pengguna

1. Pengguna sedang mengetik di editor, tangan di keyboard.
2. Menahan `Ctrl+Alt+Space` dan berbicara: *"perbaiki error di file yang
   barusan saya buka."*
3. Melepas tombol. Perekaman berhenti.
4. Jendela status menampilkan teks hasil pendengaran, agar pengguna tahu
   perintahnya tertangkap benar.
5. Agent mengerjakan di dalam folder proyek aktif.
6. Jika ada aksi tak-terbalikkan, dialog konfirmasi muncul dan menunggu klik.
7. Jawaban satu kalimat diucapkan lewat speaker; detail lengkap muncul di
   jendela status dan tercatat di berkas log.

## 4. Arsitektur

Satu proses Python berumur panjang, berjalan di latar belakang.

```
Tahan hotkey ──▶ rekam mic ──▶ STT (cloud) ──▶ teks perintah
                                                    │
                                                    ▼
                                         Claude Agent SDK
                                       cwd = proyek aktif
                                     tool: baca/tulis, bash
                                                    │
                                ┌───────────────────┤
                                ▼                   ▼
                        gerbang izin        ringkasan 1 kalimat
                     (aksi tak-terbalikkan)         │
                                │                   ▼
                       dialog konfirmasi     edge-tts ──▶ suara
                                                    +
                                             jendela detail
                                                    +
                                                   log
```

### Modul

Setiap modul punya satu tanggung jawab, antarmuka yang jelas, dan bisa diuji
sendiri tanpa modul lain.

| Modul | Tanggung jawab | Antarmuka |
|---|---|---|
| `hotkey` | Deteksi tahan/lepas kombinasi tombol global | Memanggil callback saat mulai dan selesai |
| `audio` | Rekam mikrofon selama tombol ditahan | Mengembalikan byte WAV |
| `stt` | Ubah byte WAV jadi teks | `transcribe(wav: bytes) -> str` |
| `agent` | Jalankan perintah lewat Claude Agent SDK | `run(teks, proyek, sesi) -> Hasil` |
| `permissions` | Putuskan apakah sebuah tool call perlu konfirmasi | `check(tool, args) -> Izinkan \| Tanya` |
| `tts` | Ubah teks jadi audio dan mainkan | `speak(teks: str)` |
| `ui` | Jendela status dan dialog konfirmasi | Dipanggil oleh modul lain |
| `state` | Proyek aktif, sesi percakapan, konfigurasi | Baca/tulis konfigurasi |

`stt` sengaja dibuat sebagai satu fungsi dengan tanda tangan sederhana. Ini
membuat penyedia layanannya bisa ditukar tanpa menyentuh modul lain — termasuk
diganti Whisper lokal nanti kalau pengguna membeli mesin yang lebih kuat, atau
diganti STT palsu saat pengujian.

Penyedia bawaannya adalah Whisper API dari OpenAI, dipilih karena akurasinya
pada bahasa Indonesia campur jauh di atas model kecil yang muat di mesin ini,
dan biayanya kecil pada pemakaian pribadi. Harga dan batasannya diverifikasi
ulang saat implementasi, bukan diambil dari ingatan. Kalau ternyata tidak
sesuai, yang diganti hanya isi satu fungsi.

### Pustaka

| Kebutuhan | Pustaka | Alasan |
|---|---|---|
| Hotkey global | `pynput` | Bekerja di Windows tanpa hak administrator |
| Rekam audio | `sounddevice` | Perekaman langsung ke memori, tanpa berkas sementara |
| Suara balasan | `edge-tts` | Gratis, suara neural Indonesia, tanpa beban CPU |
| Jendela & dialog | `tkinter` | Bawaan Python, tidak perlu dipasang |
| Otak agent | `claude-agent-sdk` | Sudah membawa tool file dan terminal |

## 5. Keputusan desain

### 5.1 Satu proses Python, bukan Python + Node

Program ini harus hidup terus di latar belakang. Dua proses yang saling bicara
berarti dua kali lipat kemungkinan rusak: proses mati sendiri, port bentrok,
pesan hilang di tengah jalan.

Pengguna lebih nyaman di JavaScript, dan itu tukarannya yang nyata. Tapi modul
audio hanya sekitar 100 baris yang ditulis sekali lalu jarang disentuh, dan
modul agent lebih banyak konfigurasi (prompt sistem, aturan izin) daripada
logika. Kalau nanti otaknya mau dipindahkan ke Node, batas antar modul sudah
memungkinkan itu.

### 5.2 Proyek aktif ditentukan eksplisit, bukan ditebak

Perintah *"perbaiki file itu"* tidak punya arti tanpa konteks folder.

Menebak dari jendela yang sedang aktif memang lebih nyaman, tapi tebakan yang
meleset berarti agent mengedit berkas di proyek yang salah — kesalahan yang
mahal dan tidak langsung ketahuan. Karena itu v1 memakai proyek aktif yang
disetel pengguna, lewat suara (*"pindah ke proyek CRM"*) atau lewat jendela
status. Nilai bawaannya adalah proyek terakhir yang dipakai.

Deteksi otomatis bisa ditambahkan nanti, setelah alur dasarnya terbukti.

### 5.3 Percakapan berlanjut antar perintah

Kerja coding lewat suara selalu bertahap: *"perbaiki itu"* lalu *"bukan, yang
satunya"*. Tanpa konteks yang bertahan, perintah kedua tidak bisa dimengerti.

Konteks percakapan disimpan sampai salah satu terjadi: pengguna berkata
*"mulai baru"*, pengguna berpindah proyek, atau 15 menit tanpa perintah.

### 5.4 Konfirmasi lewat tombol, bukan suara

"Ya" dan "tidak" adalah dua kata yang paling mudah tertukar oleh pengenalan
suara, dan tempat kesalahannya paling mahal. Maka konfirmasi untuk aksi
berbahaya selalu berupa dialog yang harus diklik.

Aksi yang berjalan langsung tanpa bertanya: membaca berkas, mencari isi
berkas, menelusuri folder, menjalankan perintah baca-saja, mengubah berkas di
dalam proyek aktif.

Aksi yang selalu meminta konfirmasi:

- Menghapus berkas atau folder
- Menulis ke luar folder proyek aktif
- Perintah git yang mengirim keluar: `push`, `reset --hard`, `clean`
- Memasang atau menghapus paket
- Perintah jaringan yang mengirim data keluar
- Menjalankan berkas yang baru saja dibuat

Dialog konfirmasi menampilkan perintah persisnya, bukan ringkasannya.

### 5.5 Suara untuk ringkasan, layar untuk detail

Membacakan diff kode dengan suara tidak berguna dan memakan waktu. Agent
diminta selalu mengakhiri kerjanya dengan satu kalimat ringkas — itu yang
diucapkan. Isi lengkap, berkas yang tersentuh, dan perintah yang dijalankan
ditampilkan di jendela status dan ditulis ke log harian.

### 5.6 Teks hasil pendengaran ditampilkan sebelum dieksekusi

Pengguna perlu tahu apa yang didengar sistem, terutama saat pengenalan suara
salah tangkap. Teksnya muncul di jendela status begitu tersedia, sebelum agent
mulai bekerja. Untuk aksi berbahaya, teks ini juga ikut di dialog konfirmasi.

## 6. Konfigurasi

Berkas `config/jarvis.toml` menyimpan pengaturan yang tidak rahasia: hotkey,
daftar folder proyek, pilihan suara TTS, model yang dipakai, batas waktu sesi.

Kunci API disimpan di `.env` dan tidak pernah masuk git. `.gitignore` sudah
menutup `.env`, `config/secrets.toml`, dan semua berkas `*.key` sejak commit
pertama.

Model bawaan: `claude-opus-5`, bisa diganti lewat konfigurasi.

## 7. Penanganan kesalahan

Prinsipnya: setiap kegagalan harus terdengar, dan tidak boleh menggantung.

| Kegagalan | Perilaku |
|---|---|
| Tidak ada internet | Ucapkan "tidak ada koneksi", batalkan perintah |
| Layanan STT gagal atau lambat | Batas 10 detik, lalu ucapkan kegagalannya |
| Hasil pendengaran kosong | Ucapkan "tidak terdengar", jangan panggil agent |
| Agent gagal | Ucapkan satu kalimat, tulis jejak lengkap ke log |
| Mikrofon tidak terdeteksi | Tampilkan di jendela status saat program mulai |
| Rekaman lebih dari 60 detik | Hentikan otomatis dan proses apa adanya |

Program tidak boleh berhenti sendiri karena salah satu kegagalan di atas. Ia
kembali ke keadaan menunggu hotkey.

## 8. Pengujian

**Modul terpisah.** `audio` menghasilkan WAV yang valid dan bisa dibaca ulang.
`tts` menghasilkan berkas audio tidak kosong. `permissions` menerima daftar
tool call contoh dan mengembalikan keputusan yang benar — termasuk memastikan
`rm -rf` dan `git push` selalu tertahan.

**Alur penuh tanpa suara.** Dengan `stt` diganti versi palsu yang selalu
mengembalikan teks tetap, seluruh alur dari pemicu sampai jawaban bisa
dijalankan berulang di dalam pengujian otomatis. Ini yang membuat sebagian
besar sistem bisa diuji tanpa mikrofon.

**Manual.** Kualitas pendengaran bahasa Indonesia campur, kewajaran suara
balasan, dan kenyamanan hotkey hanya bisa dinilai dengan dipakai langsung.

## 9. Di luar lingkup v1

Sengaja ditinggalkan agar alur dasarnya bisa dibuktikan dulu:

- Wake word ("Hey Jarvis") — mikrofon selalu aktif, jauh lebih rumit
- Kendali aplikasi desktop dan mouse
- Mode mendengar terus-menerus
- Deteksi otomatis proyek aktif dari jendela
- Beberapa proyek aktif sekaligus

Kendali browser tidak masuk daftar ini karena sudah tersedia lewat ekstensi
Claude in Chrome, di luar proyek ini.

## 10. Kriteria sukses

v1 dianggap berhasil kalau, setelah dipakai satu minggu:

1. Pengguna memakainya tanpa diminta, karena lebih cepat daripada mengetik.
2. Pengenalan suara menangkap perintah bahasa Indonesia campur dengan benar
   pada sebagian besar percobaan.
3. Tidak pernah terjadi perubahan berkas yang tidak diinginkan.
4. Waktu dari melepas tombol sampai agent mulai bekerja terasa singkat.

Kriteria pertama yang paling menentukan. Kalau alat ini dibuat lalu tidak
dipakai, tambahan fitur tidak akan memperbaikinya — yang salah asumsi dasarnya.

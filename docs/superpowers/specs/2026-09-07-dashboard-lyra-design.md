# Dashboard LYRA — Tata Letak Tiga Kolom + Tiga Sumber Data Baru

**Tanggal:** 2026-09-07
**Status:** Desain, menunggu tinjauan pengguna
**Referensi visual:** `refrensi_desain/refrensi2.png` (1672×941)

> Catatan: `refrensi.png` yang lama (dashboard dengan sidebar 10 menu) sudah
> **diganti** pengguna dengan `refrensi2.png`. Spec Tugas
> (`2026-09-03-tugas-obsidian-design.md`) masih menyebut berkas lama; rujukan
> itu sekarang menunjuk ke gambar yang tidak ada lagi. Mockup baru jauh lebih
> sempit cakupannya: tidak ada sidebar, dan orb suara tetap jadi pusat halaman.

---

## 1. Tujuan

Halaman LYRA berubah dari satu kolom terpusat menjadi dashboard tiga kolom
yang **setia pada `refrensi2.png`**, dengan syarat keras: setiap angka yang
tampil harus berasal dari pengukuran nyata. Panel yang di mockup berisi angka
karangan tidak boleh ikut tampil dengan angka karangan — ia harus mendapat
sumber data sungguhan, atau tidak dibuat.

Pengguna meminta eksplisit: *"pastikan desainnya benar-benar sama dengan
mockupnya."* Karena itu bagian 3 menetapkan nilai warna dan proporsi yang
diukur langsung dari berkas PNG-nya, bukan ditaksir dengan mata.

## 2. Batasan yang membentuk desain

- **Akses tulis Claude Code tetap dicabut.** `agent.py:63` menyetel
  `TOOL_DIPAKAI = ["Read", "Glob", "Grep"]` sejak 2026-09-03, karena hook
  `PreToolUse` terbukti tidak dipanggil. Desain ini **tidak mengembalikan satu
  pun tool menulis**, dan tes `test_tool_menulis_dicabut_sampai_hook_bisa_dipercaya`
  harus tetap lulus setelah semua pekerjaan ini selesai.
- **Hiasan tidak boleh menjatuhkan alat kerja.** Pemisahan tiga skrip di
  `ear_page.html` (otak halaman / latar plasma / inti partikel) dipertahankan
  persis. Panel-panel baru masuk ke **skrip pertama** — ia bagian dari alat
  kerja, bukan hiasan, jadi tidak boleh ikut mati saat WebGL gagal.
- **Mesin sasaran tanpa GPU diskrit.** Kartunya AMD Radeon terintegrasi.
  Penjaga fps yang ada (di bawah 24 fps selama 3 detik → lepas dua lapis
  WebGL) tetap berlaku dan tetap boleh menjatuhkan orb.
- **Tanpa biaya baru.** Satu-satunya dependency baru adalah `psutil` (BSD,
  gratis, ada wheel Windows). Tidak ada layanan berbayar, tidak ada API key,
  tidak ada aplikasi tambahan yang harus ikut menyala.
- **Tanpa akses jaringan dari halaman.** Halaman dilayani lokal dan three.js
  sudah di-vendor justru supaya tidak menarik apa pun dari internet. Font web
  dari CDN karena itu tidak dipakai (lihat 3.3).

## 3. Kesetiaan pada mockup

Nilai di bawah diambil dengan membaca `refrensi2.png` piksel demi piksel
(dekoder PNG sekali-pakai berbasis `zlib`, tidak masuk proyek). Ini yang
membuat "sama dengan mockup" bisa diperiksa ulang, bukan diperdebatkan.

### 3.1 Palet

Palet sekarang sudah turunan APEX-UI dan mendekati mockup. Yang berubah cuma
pergeseran kecil, plus empat warna status yang belum ada:

| Token | Sekarang | Mockup | Dipakai untuk |
|---|---|---|---|
| `--hitam` | `#04080f` | **`#00040a`** | latar halaman |
| `--cyan` | `#00e5ff` | **`#00f0ff`** | aksen utama: bar, badge, jalur aktif |
| `--emas` | `#f5a623` | **`#ffe25c`** | wordmark LYRA, sapaan "Good afternoon" |
| `--tulang` | `#dceef5` | **`#ffffff`** | nilai utama (angka, judul agenda) |
| `--redup` | `#6f8b98` | **`#8b97a0`** | teks penjelas |
| `--samar` | `#3d5560` | **`#5e8c9d`** | judul panel (uppercase, letterspaced) |
| `--kartu` | — | **`#00060b`** | isi kartu |
| `--tepi` | — | **`#0b1c25`** | garis tepi kartu & track bar kosong |
| `--hijau` | — | **`#00d08e`** | status normal/online, notif sukses |
| `--kuning` | — | **`#fbdb34`** | notif peringatan |
| `--biru` | — | **`#03b4f0`** | notif informasi |
| `--ungu` | — | **`#5d77d5`** | chip kategori agenda (MEETING/WORK) |

`--emas` bergeser dari oranye ke kuning emas. Ini mengubah cincin orb yang
sudah ada — **disengaja**, karena mockup memakai emas yang lebih pucat.

### 3.2 Proporsi tata letak

Diukur dari mockup 1672×941:

- **Tiga kolom** — kiri 373px, tengah 735px, kanan 496px, jarak antar kolom
  ~30px. Rasio **1 : 1,97 : 1,33** → `grid-template-columns: 22.5fr 44fr 29.5fr`.
- **Bilah atas** setinggi ~100px: jam besar + tanggal di kiri, badge SIAP di
  sebelahnya, wordmark LYRA + avatar + ikon setelan di kanan.
- **Kolom tengah** dari atas: orb (pusat ~y205, bola ~r110, cincin sampai
  ~y300), "TEKAN UNTUK BICARA" (~y345), mic + waveform (~y380–435), pintasan
  papan tik (~y458), jalur dengar/pahami/kerjakan (~y476–516), kartu LYRA
  BRIEF (~y530–785), chip "COBA UCAPKAN" (~y800–875).

  **Diameter cincin orb: 295px** pada kanvas 941 tinggi — diukur ulang dari
  PNG-nya 2026-09-09 dengan memindai garis mendatar di y=204 (`ukur_orb`),
  bukan ditaksir. Itu 31,3% dari tinggi kanvas, tapi CSS-nya memakai **35vh**
  dengan sengaja: jendela browser sungguhan hanya menyisakan ~843px dari
  layar 941, dan orb satu-satunya elemen yang diukur `vh` sementara panel dan
  teks di sekitarnya px. Dengan 30vh ia menyusut sendirian jadi 253px dan
  terlihat kekecilan; 35vh mengembalikannya ke 295px persis seperti mockup.

  Konsekuensi yang diterima: pada layar 941, bagian bawah kolom tengah
  (kotak ketik dan chip) terpotong ~16px dan harus digulir. Mockup memang
  tidak muat utuh di jendela browser dengan tinggi nominal yang sama —
  selisih ~98px itu harus diambil dari suatu tempat, dan diambil dari bagian
  paling bawah, bukan dari orb.
- **Kolom kiri:** Status Sistem (~y118–500), Aktivitas Terakhir (~y525–795).
- **Kolom kanan:** AI Status (~y110–460), Agenda Berikutnya (~y480–645),
  Notifikasi (~y665–870).
- **Kaki halaman** (~y890–920): "LYRA · AI ASSISTANT" + pita waveform.

Di bawah ~1100px lebar, grid runtuh jadi satu kolom dengan urutan: bilah atas
→ orb & mic → Brief → Status Sistem → Agenda → Notifikasi → Aktivitas. Orb
tetap di atas karena LYRA harus tetap terpakai di jendela sempit.

### 3.3 Huruf

Mockup memakai sans geometris bergaya teknis. Proyek ini **tidak menarik font
dari CDN** (lihat batasan di bagian 2), jadi ada dua pilihan jujur:

- **Dipilih untuk v1:** pertahankan tumpukan huruf sistem yang sekarang
  (`Cascadia Mono`/`Consolas` untuk label, `Sitka` untuk kalimat). Sistem
  tipografi mockup — label uppercase ber-*letterspacing* lebar, angka putih
  besar, teks penjelas abu — sudah dipakai halaman ini hari ini dan
  reproducible tanpa aset baru.
- **Kalau pengguna ingin bentuk huruf persis:** vendor satu font berlisensi
  OFL (mis. Rajdhani atau Orbitron untuk wordmark) sebagai `.woff2` di
  `lyra/vendor/`, ~20–40KB, gratis. Ini keputusan terbuka — bukan bagian v1,
  dan mudah ditambahkan belakangan tanpa mengubah apa pun yang lain.

### 3.4 Yang tidak bisa ditiru persis

Ilustrasi kepala kawat di panel AI Status adalah gambar hasil generate, bukan
sesuatu yang punya padanan langsung di CSS/WebGL. Diganti **SVG kepala
sederhana bergaya sama** (garis cyan tipis, titik simpul) yang digambar
tangan, bukan aset raster — supaya tetap tajam di layar mana pun dan tidak
menambah berkas gambar besar ke repo. Kalau hasilnya kurang mirip, alternatif
berikutnya adalah menyematkan potongan PNG dari mockup; itu jalan terakhir
karena menambah ~100KB dan tidak ikut tema.

## 4. Sumber data baru

Tiga modul Python baru, masing-masing satu tanggung jawab, mengikuti pola
`tugas.py`: fungsi murni yang bisa diuji tanpa mesin sungguhan, dengan
pembacaan I/O dipisah tipis di ujungnya.

### 4.1 `lyra/sistem.py` — Status Sistem

| Baris | Sumber | Catatan |
|---|---|---|
| CPU | `psutil.cpu_percent()` | murah |
| RAM | `psutil.virtual_memory()` | murah, tampilkan juga "6,4 GB / 7,3 GB" |
| DISK | `psutil.disk_usage("C:\\")` | murah, menggantikan GPU |
| BATERAI | `psutil.sensors_battery()` | murah, menggantikan TEMP |

Seluruh panel terbaca dalam **0,5 ms**. Karena itu tidak ada irama pembacaan
kedua: satu loop 2 detik mengurus semuanya.

**TEMP diganti BATERAI.** Mesin ini tidak punya sensor suhu yang terbaca —
`MSAcpi_ThermalZoneTemperature` tidak tersedia, dan satu-satunya jalan adalah
memasang LibreHardwareMonitor sebagai aplikasi terpisah yang harus ikut
menyala. Baterai terbaca, berubah sepanjang hari, dan `psutil` menyediakannya
tanpa proses tambahan.

**GPU diganti DISK — revisi 2026-09-07 setelah pengukuran.** Rancangan awal
memakai performance counter Windows dengan perkiraan ~0,5 detik sekali baca.
Diukur saat implementasi, angka sebenarnya **2,8 detik** untuk 482 engine, dan
1,6 detik kalau disaring ke engine 3D saja (yang juga melewatkan compute dan
video). Biaya itu milik `Get-Counter` mengenumerasi instance, bukan biaya
menyalakan PowerShell — yang cuma 0,24 detik — jadi tidak bisa ditawar dengan
perintah yang lebih pintar. Empat kali pengukuran konsisten.

Dibaca tiap 10 detik, satu baris itu sendirian akan memakan 16–28% satu inti
terus-menerus, di mesin yang justru dipilih karena hemat, untuk angka yang di
GPU terintegrasi hampir selalu mendekati nol. Disk memberi baris keempat yang
sama informatifnya dengan biaya mikrodetik.

**Pembacaan gagal menampilkan `—`, bukan `0%`.** Nol adalah angka; garis
adalah ketidaktahuan. Membedakannya penting justru karena seluruh spec ini
tentang tidak menampilkan angka palsu.

Konsekuensinya sampai ke `psutil.cpu_percent()`: tanpa interval, ia melaporkan
pemakaian sejak panggilan terakhir, dan **panggilan pertama selalu
mengembalikan 0.0** karena belum punya pembanding. Nol itu terlihat seperti
pengukuran padahal bukan. `sistem.py` memanggilnya sekali saat modul dimuat
dan membuang hasilnya, supaya pembacaan pertama yang benar-benar ditampilkan
sudah punya pembanding.

### 4.2 `lyra/kejadian.py` — Aktivitas Terakhir & Notifikasi

Satu daftar kejadian dalam memori dengan batas jumlah (deque). Tiap kejadian
punya waktu, tingkat (`info` / `sukses` / `peringatan`), dan teks.

Dua panel di mockup adalah **dua tapisan dari daftar yang sama**:
- *Aktivitas Terakhir* — semua kejadian, terbaru di atas.
- *Notifikasi* — hanya `peringatan` dan `sukses` yang layak diperhatikan,
  dengan penanda "belum dibaca".

Yang dicatat: perintah suara diterima, jawaban selesai, izin diminta,
izin ditolak, waktu habis, galat, berkas tugas/agenda berubah, metrik sistem
melewati ambang.

**Tidak disimpan ke berkas.** Ini aktivitas sesi; hilang saat LYRA mati, dan
itu benar. Menyimpannya berarti berkas baru, rotasi, dan pertanyaan retensi —
semuanya untuk data yang tidak berguna besok pagi.

### 4.3 `lyra/agenda.py` — Agenda Berikutnya

Kembaran `tugas.py`. Membaca `<vault>/Agenda.md`, satu baris per agenda:

```
- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet
```

Menghasilkan daftar agenda terurut, dan yang terdekat dipakai untuk kartu
Agenda Berikutnya beserta hitung mundurnya. Hitung mundur berjalan di
halaman, bukan dikirim tiap detik lewat WebSocket.

Vault pengguna praktis kosong (cuma folder `Tugas` tanpa isi), jadi tidak ada
kebiasaan lama yang harus diikuti — format di atas ditetapkan di sini, sejalan
dengan gaya checklist `tugas.py` yang sudah ada.

Path-nya lewat satu fungsi `path_berkas_agenda()` di modul ini, meniru aturan
`path_berkas_tugas()`: **satu sumber kebenaran, jangan menyusun path ini di
tempat lain.**

## 5. Jalur tulis LYRA

Perintah *"tambah agenda meeting client besok jam 2"* hari ini mustahil:
Claude Code tidak punya tool menulis, dan mengembalikannya berarti akses tulis
penuh ke seluruh komputer tanpa dialog izin.

Jalan keluarnya memisahkan mengerti dari menulis:

1. Perintah suara tetap dikirim ke Claude Code seperti biasa.
2. Claude **menjawab dengan baris terstruktur** — keluaran teks biasa, bukan
   pemanggilan tool. Tidak ada tool baru, tidak ada hook yang perlu dipercaya.
3. `lyra/catat.py` — satu-satunya kode di proyek ini yang menulis ke vault —
   memvalidasi baris itu lalu menuliskannya.

Aturan `catat.py`:
- Hanya menulis ke path dari `path_berkas_tugas()` / `path_berkas_agenda()`.
  Path lain ditolak, termasuk yang dihasilkan Claude sendiri.
- Baris yang tidak lolos pola ditolak, tidak "diperbaiki sebisanya".
- Menambah baris ke berkas yang ada; tidak pernah menimpa berkas utuh.

**Ini tidak membatalkan keputusan lama.** Spec Tugas menolak *klik checkbox di
panel* memicu tulis, karena itu jalur UI→berkas yang melewati Claude sepenuhnya
dan membuat panel jadi interaktif. Di sini asalnya tetap perintah suara lewat
Claude; panel tetap hanya menampilkan. Yang berpindah cuma **siapa yang
memegang pena**, dari Claude Code ke LYRA sendiri.

Efek sampingnya: fitur Tugas yang selama ini tercatat "belum diverifikasi
dengan suara" akhirnya bisa bekerja — jalur menulisnya memang tertutup selama
ini, bukan sekadar belum diuji.

## 6. Elemen mockup yang butuh keputusan perilaku

Tiga elemen di mockup terlihat seperti tombol tapi tidak jelas melakukan apa.
Dijawab di sini supaya tidak jadi hiasan mati saat implementasi:

- **Chip "COBA UCAPKAN"** (*"Apa agenda saya hari ini?"*, *"Buat tugas baru"*, …)
  — diklik berarti mengirim kalimat itu sebagai perintah, persis seperti
  diucapkan. Ini masukan, bukan aksi panel, jadi tidak melanggar aturan
  "panel hanya menampilkan": yang terjadi sesudahnya tetap alur suara biasa
  lewat Claude, termasuk dialog izin kalau perlu. Isinya statis.
- **Ikon setelan di pojok kanan atas** — menyalakan/mematikan suara TTS.
  Tidak ada halaman setelan di LYRA dan membuatnya di luar cakupan; memasang
  ikon yang tidak melakukan apa pun lebih buruk daripada memberinya satu
  fungsi nyata yang memang sering dibutuhkan (mematikan suara saat rapat).
- **Nama & avatar pengguna** — nama dibaca dari setelan baru `[lyra] nama`,
  bawaannya kosong; kalau kosong, sapaan memakai bentuk tanpa nama ("Good
  afternoon.") dan blok avatar hanya menampilkan status Online. Tidak ada
  foto: lingkaran berisi huruf pertama nama. Menambahkan berkas foto ke repo
  untuk satu piksel mockup tidak sepadan.
- **Badge "SIAP"** di sebelah jam memetakan `keadaan` yang sudah dikirim
  `Tampilan.set_status()` — siap / mendengar / berpikir / bicara — jadi ia
  bukan elemen baru, cuma tampil beda.

## 7. Urutan pengerjaan

Dipecah supaya tiap tahap berhenti di keadaan yang bisa dipakai, bukan
setengah jadi:

1. **Rangka & palet** — grid tiga kolom, token warna baru, bilah atas, kaki
   halaman. Panel yang sudah punya data (percakapan, tugas, jalur, orb)
   dipindahkan apa adanya. Setelah tahap ini halaman sudah mirip mockup,
   dengan panel yang belum berdata sengaja belum ada.
2. **`sistem.py`** → Status Sistem hidup.
3. **`kejadian.py`** → Aktivitas Terakhir & Notifikasi hidup.
4. **`agenda.py`** → Agenda Berikutnya + hitung mundur (baca saja).
5. **`catat.py`** → *"tambah agenda …"* dan *"tambah tugas …"* lewat suara
   benar-benar menulis.
6. **AI Status & LYRA Brief** — menyatukan angka dari tahap 2–5.

## 8. Data yang tetap tidak ada

Jujur dicatat supaya tidak ada yang mengira ini kelalaian:

- **Suhu (TEMP)** — diganti baterai (4.1).
- **Server Monitoring** (uptime MANAGORA di mockup lama) — tidak ada server
  yang dipantau; tidak dibuat.
- **"Memory: Active"** di panel AI Status — tidak jelas artinya di LYRA. Diisi
  sesuatu yang nyata: **umur sesi** (`[sesi] menit_kedaluwarsa` sudah ada) dan
  apakah proses claude masih hidup.
- **"Mode: Cloud"** dan **"Claude 3.5 Sonnet"** di mockup — dua-duanya keliru
  untuk proyek ini. Yang ditampilkan: model dari `konfig.model` dan mode
  `Langganan` (bukan API key), sesuai kenyataan.

## 9. Kinerja

- Tiap panel punya iramanya sendiri: metrik 2 detik, agenda & tugas hanya saat
  berkasnya berubah, kejadian saat terjadi. **Bukan satu timer yang menggambar
  ulang semuanya.** (Irama kedua untuk GPU tidak jadi ada — metriknya diganti
  disk, lihat 4.1.)
- Pembaruan panel menyentuh node teks yang sudah ada, tidak membangun ulang
  HTML kartu — kartu yang dibangun ulang tiap 2 detik membuat teks tidak bisa
  diseleksi dan memaksa layout ulang.
- Hitung mundur agenda berjalan di halaman dengan satu timer 1 detik yang
  hanya menyentuh tiga angka.
- Penjaga fps yang ada tidak diubah dan tetap berwenang menjatuhkan orb.

## 10. Pengujian

- `sistem.py`, `kejadian.py`, `agenda.py`, `catat.py` diuji seperti `tugas.py`:
  fungsi murni, masukan buatan, tanpa mesin atau vault sungguhan. Pembacaan
  `psutil` dan performance counter di-*stub*.
- `catat.py` mendapat tes penolakan: path di luar vault, path di dalam vault
  tapi bukan berkas yang dibolehkan, dan baris yang tidak sesuai pola.
- Tes penjaga yang sudah ada harus tetap lulus tanpa diubah — terutama
  `test_tool_menulis_dicabut_sampai_hook_bisa_dipercaya` dan
  `test_bypass_permissions_tidak_pernah_dipakai`.
- Perilaku halaman diuji di Chrome headless lewat DevTools Protocol memakai
  `websockets` yang sudah terpasang. Prosesnya dimatikan dengan
  `taskkill /PID <pid> /T /F` — `terminate()` menyisakan renderer dan GPU
  yang menumpuk dan merusak pengukuran laju.
- Kesetiaan visual diperiksa dengan tangkapan layar Chrome headless pada
  1672×941 lalu dibandingkan berdampingan dengan `refrensi2.png`.

## 11. Yang sengaja tidak dikerjakan

- Sidebar 10 menu dari mockup lama — sudah tidak ada di `refrensi2.png`.
- Panel interaktif (centang tugas, tutup notifikasi) — panel tetap menampilkan
  saja, konsisten dengan keputusan spec Tugas.
- Menyimpan kejadian ke berkas.
- Font web dari CDN.
- Memperbaiki hook `PreToolUse`. Itu penyelidikan tersendiri; desain ini
  sengaja dibuat supaya tidak bergantung padanya.

## 12. Risiko

- **Pergeseran `--emas` mengubah orb.** Cincin emas yang ada sekarang ikut
  berubah jadi lebih pucat. Kalau pengguna lebih suka yang lama, token ini
  dipisah jadi dua (emas orb vs emas teks) — perubahan sebaris.
- **Baterai tidak ada di mesin desktop.** Sudah ditangani: barisnya
  menampilkan `—`, bukan 0%.
- **Perkiraan biaya di spec bisa meleset jauh.** Sudah terjadi sekali: GPU
  ditaksir 0,5 detik, ternyata 2,8 detik, dan metriknya harus diganti saat
  implementasi. Angka biaya di spec ini adalah taksiran sampai ada yang
  mengukurnya — ukur sebelum membangun di atasnya.
- **Halaman jadi jauh lebih padat.** Kalau laju turun di mesin sasaran,
  urutan pelepasannya: inti partikel dulu, lalu latar plasma, panel terakhir —
  panel adalah alat kerja, bukan hiasan.

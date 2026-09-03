# LYRA

Asisten coding berbasis suara. Tahan hotkey (atau klik tombol di Chrome),
bicara, LYRA mengerjakan lewat Claude Code dan menjawab dengan suara.

**Baca ini dulu di setiap sesi baru** — sebagian besar isinya adalah jebakan
yang sudah pernah menipu, dicatat supaya tidak terulang.

## Apa ini, singkatnya

- Backend Python (`lyra/`) menjaga satu proses `claude` tetap hidup, bukan
  memanggilnya per perintah — memanggil per perintah butuh 8–10 detik,
  proses yang dijaga hidup mulai menjawab dalam <2 detik.
- Antarmukanya **di browser** (`lyra/ear_page.html`), bukan tkinter.
  tkinter dicoba dulu dan dibuang — tidak bisa dibuat terlihat modern.
  Halaman itu juga jadi mikrofon (Web Speech API) dan speaker (Audio API).
- Otaknya Claude Code lewat langganan yang sudah ada — **bukan API key**.
  `ANTHROPIC_API_KEY` tidak boleh terpasang; kalau ada, LYRA menolak jalan
  karena kunci itu diam-diam menang atas login langganan.
- Biaya: Rp 0 tambahan. Satu-satunya beban adalah kuota langganan Claude Code.

## Menjalankan

Klik dua kali `mulai.bat`, atau:

```powershell
.\.venv\Scripts\python.exe -m lyra.main
```

Lalu buka `http://localhost:8766/` di Chrome dan izinkan mikrofon. Port
`8765` dipakai WebSocket, `8766` untuk halaman — kalau salah satunya bentrok,
LYRA sekarang memberi pesan jelas (bukan traceback) dan menyebut port mana
yang terpakai.

**Kalau port bentrok:** biasanya instance LYRA lama masih hidup (termasuk
yang dijalankan Claude selama sesi pengembangan). Cek dengan
`Get-NetTCPConnection -LocalPort 8765,8766` sebelum menyalakan lagi.

## Menguji

```powershell
.\.venv\Scripts\python.exe -m pytest              # 130 tes, semua harus lulus
.\.venv\Scripts\python.exe -m pytest -m "not jaringan"   # tanpa internet
```

Seluruh alur (`tests/test_alur.py`) diuji dengan otak dan telinga palsu —
tidak perlu mikrofon atau Chrome untuk menjalankan test suite.

**Yang TIDAK terjangkau pytest:** perilaku halaman di browser. Tidak ada
kerangka uji JavaScript di sini (sengaja — menambahnya berarti menambah
Node ke proyek Python). Kalau menyentuh `ear_page.html`, ujilah sungguhan
di Chrome. Chrome headless bisa dikemudikan dari Python lewat DevTools
Protocol memakai `websockets` yang sudah terpasang; itu cara tiga bug
tampilan terakhir ditemukan.

**Kalau menguji dengan Chrome headless:** `proc.terminate()` hanya membunuh
peluncurnya. Proses renderer dan GPU-nya tetap hidup dan menumpuk — pernah
tersisa 16 proses memakan 1,3 GB, dan itu membuat pengukuran laju jadi
salah sampai terlihat seperti regresi. Pakai `taskkill /PID <pid> /T /F`.

## Struktur

| Berkas | Isi |
|---|---|
| `lyra/agent.py` | Menjaga proses `claude` hidup, menyusun baris perintahnya |
| `lyra/permissions.py` | Aturan apa yang bebas vs perlu izin — **milik LYRA, bukan Claude Code** |
| `lyra/hook_izin.py` | Hook `PreToolUse` yang dipanggil Claude Code, bertanya ke LYRA lewat HTTP |
| `lyra/ear.py` | Server WebSocket + HTTP, termasuk endpoint `/izin` untuk approval |
| `lyra/ear_page.html` | Seluruh antarmuka — mikrofon, dialog izin, percakapan, suara |
| `lyra/vendor/` | three.js (versi dikunci) untuk inti partikel — dilayani lokal |
| `lyra/tts.py` | edge-tts → data URI, diputar browser (PowerShell terbukti tidak andal) |
| `lyra/ui.py` | Jembatan tipis: memanggil `telinga.kirim()` dengan JSON |
| `lyra/tugas.py` | Parser tugas coding — baca/urai checklist markdown dari vault Obsidian |
| `config/lyra.toml` | Model, suara, hotkey, proyek aktif |
| `config/watak.md` | Kepribadian LYRA — teks biasa, boleh diedit bebas |
| `config/hook.settings.json` | **Dibuat ulang otomatis** tiap LYRA menyala, jangan disunting manual |
| `docs/superpowers/specs/` | Spesifikasi desain lengkap dengan alasan tiap keputusan |
| `docs/superpowers/plans/` | Rencana implementasi 12 tugas |
| `spikes/HASIL.md` | Bukti mentah semua eksperimen — baca ini kalau ragu soal keamanan |

## Keputusan yang JANGAN dibongkar tanpa alasan baru

Ini bukan preferensi gaya — masing-masing hasil eksperimen yang gagal dulu.

**Windows: `claude` harus lewat `claude.cmd`.** `subprocess` tidak bisa
memanggil `"claude"` langsung (`FileNotFoundError`). Selalu lewat
`shutil.which("claude.cmd")` — lihat `cari_claude()` di `agent.py`.

**Watak dikirim sebagai PATH, bukan isi.** `claude` di Windows adalah berkas
batch, dan batch tidak bisa menerima argumen berisi baris baru — prosesnya
mati diam tanpa pesan apa pun. Pakai `--append-system-prompt-file`, jangan
`--append-system-prompt`. Ini pernah bikin LYRA "macet" tanpa error sama
sekali; butuh reproduksi manual untuk ketahuan.

**`--restricted` wajib.** Tanpanya, sesi mewarisi `settings.json` pribadi
pengguna. Terbukti: `npm install` benar-benar jalan dan menulis ke
`C:\Users\ASUS\node_modules` karena `Bash(npm install *)` ada di izin
pribadi. Dampaknya nyata, bukan teori.

**`--permission-mode bypassPermissions` TIDAK PERNAH dipakai.** Ini melewati
hook `PreToolUse` sepenuhnya — approval hilang tanpa tanda apa pun. Ada tes
(`test_bypass_permissions_tidak_pernah_dipakai`) yang menjaga ini.

**⚠️ HOOK TERNYATA TIDAK DIPANGGIL — akses tulis dicabut 2026-09-03.**
Rancangannya: lapisan bawaan Claude Code dibuka lebar (`--allowedTools`),
dan hook `PreToolUse` (`hook_izin.py`) jadi rem satu-satunya. Itu
diverifikasi 2026-09-02 (spikes/HASIL.md baris 202) dan memang bekerja
saat itu.

**Sekarang tidak lagi.** Dibuktikan 2026-09-03: perintah suara "buat folder
tes 04 di Documents" benar-benar membuat folder di luar proyek **tanpa satu
pun dialog izin muncul**. Tiga lapis milik LYRA sendiri diuji terpisah dan
semuanya BENAR — `periksa()` mengembalikan TANYA, endpoint `/izin` menahan
61,8 detik lalu menolak karena tidak dijawab, `hook_izin.py` mengembalikan
deny saat server mati. Remnya tidak rusak; **remnya tidak pernah diinjak**.
Dugaan: tool yang sudah ada di `--allowedTools` melewati `PreToolUse`
sepenuhnya di Claude Code 2.1.258.

Pengaman sementara: `TOOL_DIPAKAI` di `agent.py` dipersempit jadi
`["Read", "Glob", "Grep"]` — baca saja, tidak ada jalur menulis sama
sekali. Ada tes yang menjaganya
(`test_tool_menulis_dicabut_sampai_hook_bisa_dipercaya`). **Jangan
kembalikan Edit/Write/Bash sebelum ada bukti baru bahwa hook benar-benar
dipanggil**, karena tanpa itu artinya akses tulis penuh ke seluruh
komputer tanpa pertanyaan.

`--permission-mode manual` tetap bukan jalan keluar: ia **menolak**, bukan
bertanya — tidak ada jalur menyetujui di tengah giliran.

**Diam berarti tolak.** Kalau dialog izin tidak dijawab 60 detik, LYRA
mati, atau tab Chrome tertutup — jawabannya otomatis tolak. Diverifikasi:
61,2 detik tanpa jawaban → `boleh=False`.

**Claude Code mengingat keputusan izin per perintah** dalam satu sesi.
Menguji perintah yang sama dua kali memberi hasil berbeda (kedua kalinya
hook tidak dipanggil). Kalau menguji ulang perilaku izin, pakai perintah
yang belum pernah dipakai di sesi itu.

**`ThreadingHTTPServer`, bukan `HTTPServer` biasa.** `HTTPServer` polos
hanya melayani satu koneksi sekaligus, dan Chrome menahan koneksi tetap
terbuka — permintaan kedua terkunci sampai tab ditutup.

**Di lapisan izin, bahaya ditentukan TANDA, bukan nama perintah.** `ls`
tidak merusak apa-apa, tapi `ls > penting.txt` menimpa berkas dan
`ls $(rm -rf x)` menghapus folder. Karena itu `$( )`, `${ }`, backtick,
`>` dan `<` selalu berarti bertanya, apa pun perintah di depannya. Dulu
tujuh bentuk seperti ini lolos — termasuk `&` tunggal dan baris baru, yang
memisahkan perintah persis seperti `&&` tapi tidak ada di daftar pemisah.
Awalan juga harus dicocokkan sebagai kata utuh: tanpa itu `ls` ikut
membebaskan `lsof`.

**Hasil yang kehabisan waktu harus dibuang sebelum perintah berikutnya.**
`asyncio.wait_for` menghentikan penantian kita, bukan pekerjaan claude. Ia
tetap menuliskan hasilnya ke pipa, dan pembacaan berikutnya menemukannya
lebih dulu — sekali kehabisan waktu, seluruh percakapan sesudahnya bergeser
satu langkah tanpa tanda apa pun. Lihat `_bersihkan_sisa()` di `agent.py`.

**Bentrok port memberi DUA nomor galat berbeda di Windows.** Port WebSocket
memberi 10048 (WSAEADDRINUSE), port halaman memberi 13 (WSAEACCES) karena
`HTTPServer` menyalakan `SO_REUSEADDR`. Dulu hanya 10048 yang dikenali, jadi
kasus tersering — dua LYRA menyala berbarengan — justru yang lolos jadi
traceback. Sekarang `Telinga` melempar `PortTerpakai` yang membawa nomor
portnya; jangan kembali menebak port di `main.py`.

**Hiasan tampilan tidak boleh menjatuhkan alat kerja.** Skrip di
`ear_page.html` sengaja dipisah tiga: otak halaman (WebSocket, mikrofon,
dialog izin) di skrip biasa yang wajib jalan, lalu latar plasma, lalu inti
partikel di module terpisah. Kalau three.js atau WebGL gagal, dua lapis
hiasan mati sendiri dan LYRA tetap terpakai. Jangan menggabungkan
ketiganya jadi satu skrip.

**Tampilan berhenti menggambar saat tab tersembunyi, dan turun sendiri
kalau lambat.** Mesin sasaran tanpa GPU, dan Chrome sering diminimize.
Ada penjaga laju: di bawah 24 fps selama 3 detik, kedua lapisan WebGL
dilepas dan halaman jatuh ke versi CSS. Lebih baik polos tapi lancar.

**`.gitignore` tidak boleh pakai pola glob longgar.** `tes*/` pernah dipakai
untuk mengabaikan folder uji coba dan diam-diam ikut mengabaikan `tests/`.
Selalu sebutkan folder satu per satu dengan `/` di depan.

**Nada suara edge-tts jangan lebih dari ~+30Hz.** Di atas itu suaranya
digeser (bukan dibentuk ulang) dan terdengar tipis/palsu — dikeluhkan
pengguna langsung.

**Ringkasan suara harus berhenti di akhir kalimat**, bukan potong keras di
karakter ke-N. Pemotongan sembarangan pernah membuat kalimat terputus di
tengah kata saat diucapkan — lihat `ambil_ringkasan()` di `agent.py`.

**Vault Obsidian untuk Tugas hanya membebaskan SATU berkas, bukan seluruh
vault.** `permissions.py` punya `_tugas_diizinkan()` yang mencocokkan path
persis `<vault>/Tugas/<project>.md` lewat `path_berkas_tugas()` di
`lyra/tugas.py` — bukan "di dalam folder Tugas manapun" apalagi "di dalam
vault manapun". Vault berisi catatan pribadi lain yang harus tetap
ditanyakan. Setting-nya `[lyra] vault` (bukan `[tugas] vault`) karena vault
ini dipakai bersama sub-project masa depan (kalender, project tracker),
bukan milik fitur Tugas semata — lihat
`docs/superpowers/specs/2026-09-03-tugas-obsidian-design.md`.

## Yang belum selesai

- Perintah suara *"pindah ke proyek …"* dan *"mulai baru"* belum ada —
  sengaja ditunda supaya bentuknya mengikuti kebiasaan pemakaian nyata.
- Belum ada konfirmasi eksplisit bahwa pengenalan suara tetap akurat saat
  Chrome diminimize dalam waktu lama (bukan sekadar tab pindah).
- Fitur Tugas (`lyra/tugas.py`) sudah aktif di konfigurasi, tapi belum
  pernah diverifikasi dengan suara sungguhan — cuma diuji lewat tes dan
  Chrome headless. Coba sendiri: *"tambah tugas ... prioritas tinggi"*.

## Konteks pengguna

Budget sangat terbatas — selalu utamakan solusi gratis / pakai yang sudah
dibayar sebelum mengusulkan sesuatu berbayar. Lihat memori
`budget-minim-hindari-biaya-baru` dan `perbaiki-jangan-ganti-desain` (yang
kedua: kalau diminta "perbagus" tampilan, asah yang ada — jangan rancang
ulang dari nol tanpa persetujuan eksplisit).

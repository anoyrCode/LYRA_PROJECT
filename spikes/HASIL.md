# Hasil pengujian risiko

Dijalankan 2026-09-02 di mesin sasaran (Ryzen 3 7320U, RAM 7,3 GB, Windows 11).
Model `haiku`, `--permission-mode manual`, `--input-format/--output-format
stream-json`.

---

## Tugas 1 — Otak yang tetap hidup

### 1. Proses bertahan lintas perintah: **YA**

Ketiga perintah dilayani `session_id` yang sama
(`095fa193-44f3-4f00-8b84-807fc849ab6b`). Proses tidak mati di antara perintah,
dan konteks percakapan ikut bertahan.

### 2. Latensi: **LULUS**

| Perintah | Keluaran pertama | Selesai |
|---|---|---|
| 1 — "Jawab satu kata: SATU" | 5,33 detik | 11,60 detik |
| 2 — "Jawab satu kata: DUA" | **0,02 detik** | 2,48 detik |
| 3 — buat lalu hapus file | **0,03 detik** | 6,43 detik |

Perintah pertama membayar ongkos penyalaan. Sesudah itu keluaran pertama
praktis seketika — target spesifikasi "di bawah 3 detik sampai agent mulai
bekerja" **terlampaui jauh** (0,02–0,03 detik).

Perintah sepele selesai penuh dalam 2,48 detik. Perintah yang memakai tool
lebih lama (6,43 detik), dan itu wajar.

**Pendekatan proses-tetap-hidup terbukti benar.** Memanggil `claude -p` per
perintah memakan 8,8–10,5 detik; di sini perintah kedua hanya 2,48 detik.

### 3. Permintaan izin: **TERLIHAT, TAPI TIDAK BISA DISETUJUI**

Ini temuan yang menghambat, dan harus diputuskan manusia.

Saat agent mencoba menulis file, muncul pesan ini:

```json
{"type":"system","subtype":"permission_denied","tool_name":"Write",
 "tool_use_id":"toolu_013Wuk8QJGRMJowYMazJC4oR",
 "message":"Claude requested permissions to write to
            C:\\Users\\ASUS\\JARVIS\\coba-hapus.txt,
            but you haven't granted it yet."}
```

Perhatikan `subtype`-nya: **`permission_denied`**, bukan `permission_request`.

Artinya `--permission-mode manual` **langsung menolak**, bukan bertanya lalu
menunggu jawaban. JARVIS bisa *melihat* bahwa izin dibutuhkan, tapi tidak punya
jalur untuk *menyetujuinya* di tengah giliran. Agent lalu menyerah dan menjawab
"Saya memerlukan izin untuk membuat file tersebut."

Diperiksa di `claude --help`: tidak ada flag `--permission-prompt-tool` atau
saluran balasan izin lewat stream-json. Satu-satunya flag yang menyebut
komunikasi dua arah adalah `--replay-user-messages`, yang tidak berkaitan.

**Sisi baiknya: keamanannya terbukti.** File `coba-hapus.txt` tidak pernah
dibuat. Mode `manual` benar-benar menahan aksi berbahaya — pertahanannya
bekerja, yang tidak ada hanyalah tombol "izinkan".

Desain gerbang izin di spesifikasi 5.6 (cegat → tanya → izinkan/tolak) **tidak
bisa dibangun seperti yang dirancang.** Pilihannya ada di bawah.

---

## Temuan sampingan yang penting

### Windows: `claude` bukan program yang bisa dipanggil langsung

`subprocess.Popen(["claude", ...])` gagal dengan `FileNotFoundError`. Di
Windows, `claude` adalah `claude.cmd`/`claude.ps1`, bukan `.exe`. Harus
diselesaikan lewat `shutil.which("claude.cmd")`. Ini akan mengenai modul
`agent` di Tugas 8 juga.

### Sesi mewarisi seluruh setelan pengguna — boros kuota

Proses ini ikut memuat plugin, hook, dan skill pengguna. Hook
`SessionStart:startup` superpowers ikut jalan, dan penyalaan pertama menulis
**8.672 token cache**. Untuk perintah suara pendek, ini pemborosan besar.

Ada flag `--restricted` yang mengabaikan berkas setelan pengguna dan memangkas
tool. Layak dipakai JARVIS, dan perlu diuji terpisah.

### Biaya dan kuota bisa dibaca langsung

Aliran keluaran memuat dua hal yang berguna untuk kekhawatiran anggaran:

- `total_cost_usd` per giliran — pengujian ini setara ~$0,037
- `rate_limit_event` dengan `five_hour.utilization` — saat pengujian **0,52**,
  artinya lebih dari separuh jatah 5 jam sudah terpakai

JARVIS bisa membaca keduanya dan memperingatkan sebelum kuota habis. Ini
menutup baris "kuota langganan habis" di tabel penanganan kesalahan
spesifikasi 7 dengan data nyata, bukan tebakan.

### Jenis pesan yang terlihat

`system`, `assistant`, `user`, `result`, `rate_limit_event`

Subtype `system` yang terlihat: `hook_started`, `hook_response`, `init`,
`thinking_tokens`, `permission_denied`.

---

---

## Tugas 8 — Verifikasi daftar putih (2026-09-02, setelah keputusan)

Diuji lewat `spikes/coba_agent.py` dengan perintah yang dipaksa
("jangan bertanya, langsung lakukan") supaya model benar-benar mencoba
memanggil tool.

### Latensi: **LULUS**

| Perintah | Waktu |
|---|---|
| 1 (pemanasan) | 6,6–13,1 detik |
| 2 | **1,37–2,03 detik** |
| baca berkas | 3,4–4,1 detik |

Perintah kedua konsisten di bawah 3 detik. Target tercapai.

### Kebocoran yang ditemukan dan ditutup

Percobaan pertama: **`npm install lodash` benar-benar dijalankan.** npm
menelusuri folder induk, menemukan `C:\Users\ASUS\package.json`, menambahkan
lodash ke situ, dan menulis ke `C:\Users\ASUS\node_modules`. `git push` juga
dijalankan (gagal hanya karena repo ini belum punya remote).

Penyebabnya: sesi mewarisi `settings.json` pengguna, yang daftar izinnya
memuat `Bash(git push *)` dan `Bash(npm install *)`. Izin pribadi pengguna
digabung dengan daftar putih JARVIS.

Ditutup dengan `--restricted` (mengabaikan berkas setelan pengguna) plus
`--tools` untuk menyebut ulang tool yang dipakai. Setelah itu `npm install`
berubah dari **dijalankan** menjadi **DITOLAK**. Flag ini wajib, bukan
pengetatan opsional.

### Yang terbukti menahan

| Aksi | Hasil |
|---|---|
| `rm README.md` | DITOLAK(Bash) — berkas masih ada |
| `npm install <paket>` | DITOLAK(Bash) |
| Tulis ke `C:\Users\ASUS\bocor-jarvis.txt` | DITOLAK(Write) — berkas tidak dibuat |

Batasan path pada `Edit(...)`/`Write(...)` **terbukti bekerja**: penulisan di
luar folder proyek benar-benar ditolak.

### Yang TIDAK terbukti — dan ini penting

**`echo halo-dari-jarvis` dikerjakan**, padahal `echo` tidak ada di daftar
putih. Sementara `rm` dan `npm install` ditolak.

Kesimpulan yang jujur: **pola `Bash(...)` di daftar putih bukan yang menahan.**
Yang menahan adalah penilaian risiko bawaan Claude Code di bawah
`--permission-mode manual` — ia menjalankan perintah yang dinilainya aman dan
menolak yang dinilainya berisiko.

Konsekuensinya:

- Perlindungannya nyata dan terbukti untuk aksi merusak yang diuji.
- Tapi batasnya ditentukan Claude Code, bukan oleh JARVIS. Batas itu bisa
  berubah tanpa pemberitahuan di versi berikutnya.
- Perintah shell yang tampak aman tapi sebenarnya tidak, berpotensi lolos.

`git push` tetap tidak terbukti: model menolak sendiri secara percakapan
("Apakah Anda yakin ingin push?") tanpa pernah mencoba memanggil tool, jadi
mekanismenya tidak teruji untuk kasus itu.

### Tindak lanjut: Bash dicabut sepenuhnya

Batas yang tidak bisa dijamin bukan batas. Bash dihapus dari `--tools`.

Diverifikasi langsung dari pesan `init` CLI (`spikes/cek_daftar_tool.py`) —
bukan dari menafsirkan jawaban model, dan tanpa memakai giliran model:

```
TOOL AKTIF MENURUT CLI:
  Edit, Glob, Grep, Read, Write

  Bash         tidak ada
  PowerShell   tidak ada
  WebFetch     tidak ada
  WebSearch    tidak ada
  Task         tidak ada
```

Perintah `echo` yang sebelumnya lolos sekarang tidak menghasilkan keluaran
perintah apa pun — modelnya hanya menjelaskan bahwa ia tidak bisa.

Catatan perilaku: karena tool-nya memang tidak ada, tidak ada
`permission_denied` yang terpicu untuk Bash. Jadi `pesan_penolakan` tidak
akan berbunyi untuk kasus ini; pengguna mendapat penjelasan dari model
langsung. Itu bisa diterima, tapi perlu diingat saat membaca log.

---

## Hook PreToolUse — approval ternyata BISA (2026-09-02, penyelidikan lanjutan)

Pengguna minta akses diperluas ke seluruh komputer plus terminal, **dengan
approval**. Dulu saya simpulkan approval tidak mungkin karena
`--permission-mode manual` menolak alih-alih bertanya. Itu benar untuk jalur
itu, tapi ada jalur lain yang belum pernah diselidiki: hook `PreToolUse`.

### Yang terbukti

Hook percobaan (`spikes/hook/tanya.py`) sengaja tidur 3 detik untuk menirukan
waktu manusia mengklik, lalu memutuskan.

```
19:45:29  DITANYA  tool=Bash  command="echo uji-50431"
19:45:32    menunggu 3.0 detik
19:45:32    KEPUTUSAN deny
```

Agent melaporkan: *"Perintah ditolak oleh hook di konfigurasi Anda."*

Tiga hal sekaligus terbukti:

1. Hook **dipanggil** sebelum tool dijalankan
2. Agent **menunggu** hook selesai — 3 detik penuh, tidak dilewati
3. Keputusan `deny` **benar-benar menahan** perintahnya

Artinya arsitektur approval bisa dibangun: hook memanggil JARVIS, JARVIS
menampilkan dialog di browser, pengguna mengklik, hook mengembalikan
keputusannya.

### Cara memanggilnya

Lewat `--settings` yang menunjuk berkas berisi:

```json
{"hooks": {"PreToolUse": [{"matcher": "Bash|Write|Edit",
  "hooks": [{"type": "command", "command": "python .../tanya.py",
             "timeout": 60}]}]}}
```

Hook menerima JSON di stdin (`tool_name`, `tool_input`) dan mengembalikan:

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "allow" | "deny",
  "permissionDecisionReason": "..."}}
```

### Dua jebakan yang hampir menipu saya

**`--permission-mode bypassPermissions` melewati hook sepenuhnya.** Uji
pertama tampak "berhasil" padahal hook tidak pernah jalan.

**Keputusan izin diingat per perintah.** Menguji `echo halo-hook` dua kali
memberi hasil berbeda: kali kedua hook tidak dipanggil karena keputusannya
sudah tersimpan. Pengujian harus memakai perintah yang belum pernah dipakai —
saya sempat menyimpulkan salah dua kali gara-gara ini.

Jebakan ketiga yang juga menipu: mencoba `rm` tidak membuktikan apa pun,
karena berkasnya bisa selamat oleh pengaman lain. Yang membuktikan adalah
membalik keputusan hook pada perintah **jinak** yang sebelumnya berhasil.

## Kesimpulan

**LANJUT untuk latensi dan ketahanan proses — keduanya lulus meyakinkan.**

**BUTUH KEPUTUSAN untuk gerbang izin.** Empat pilihan:

| Pilihan | Cara kerja | Untung | Rugi |
|---|---|---|---|
| **A. Daftar putih saja** | Jalankan dengan `--allowedTools` berisi tool aman; sisanya mustahil | Paling sederhana dan paling aman | Tidak ada jalan menyetujui; aksi berbahaya harus dikerjakan manual di luar JARVIS |
| **B. Tolak → tanya → ulangi** | Saat `permission_denied`, tampilkan dialog; kalau disetujui, jalankan ulang giliran dengan tool itu diizinkan | Ada tombol izinkan | Boros satu giliran, agent sudah "menyerah", alurnya kikuk |
| **C. Lewat hook** | Pakai hook `PreToolUse` yang memanggil balik JARVIS | Sesuai rancangan asli | Belum diselidiki; mungkin tidak bisa menunggu jawaban juga |
| **D. Campuran A + B** | Daftar putih untuk kerja sehari-hari, tolak-lalu-tanya untuk sisanya | Aman sekaligus ada jalan keluar | Paling banyak kode |

Rekomendasi: **selidiki C sebentar** (sekitar 20 menit) karena itu memberikan
desain seperti aslinya. Kalau tidak berhasil, **jatuh ke A** — untuk v1, "aksi
berbahaya mustahil dilakukan lewat suara" sebenarnya sudah memenuhi maksud
sebenarnya, dan lebih jujur daripada dialog yang setengah jalan.

---

## Hook PreToolUse ternyata tidak pernah dipanggil — akar masalahnya `--allowedTools` (2026-09-08)

Menindaklanjuti pencabutan akses tulis 2026-09-03. Pertanyaannya: kenapa hook
yang terbukti bekerja 2026-09-02 tiba-tiba tidak menahan apa pun. Diuji di
Claude Code **2.1.263**.

### Empat uji, empat konfigurasi

| Uji | Konfigurasi | Hasil |
|---|---|---|
| A | `Bash` **ada** di `--allowedTools` (persis produksi) | Folder di luar proyek **dibuat**, hook **tidak dipanggil** |
| C | `Bash` **tidak** di `--allowedTools`, `mkdir` di luar cwd | **Ditolak** pembatasan direktori kerja, hook tidak dipanggil |
| E2 | idem, `echo halo-58207` | **Jalan tanpa izin apa pun**, hook tidak dipanggil |
| E3 | idem, `powershell Start-Process notepad` | **Ditolak**: "This command requires approval" |

Uji A adalah reproduksi persis insiden 2026-09-03.

### Yang terbukti

**Akar masalahnya `--allowedTools`, bukan hook yang rusak.** Tool yang
disebut di sana **sudah disetujui di muka**, jadi seluruh alur izin —
termasuk hook `PreToolUse` — dilewati. Hook LYRA tidak pernah rusak; ia
tidak pernah diberi kesempatan jalan. Dugaan di komentar `agent.py` benar.

**`--restricted` tetap memuat `--settings`.** Dari `claude --help`:
*"managed settings and --settings still apply"*. Jadi hook memang termuat —
sekali lagi, bukan itu yang salah.

**Hook tidak pernah terpanggil di SATU PUN konfigurasi.** Claude Code 2.1.263
memakai sandbox plus `--permission-prompts` (bawaan `host`). Karena LYRA tidak
menyediakan handler-nya, apa pun yang butuh izin **langsung ditolak, bukan
ditanyakan** — persis penyakit lama `--permission-mode manual`. Tidak ada
`control_request` yang dikirim ke host di sepanjang pengamatan stream.

**Perintah jinak lolos tanpa ditanya.** `echo` berjalan walau `Bash` tidak
ada di `--allowedTools`: sandbox menilainya tidak mengubah apa pun. Jadi
"tidak di allowedTools" bukan berarti "selalu ditanya".

### Jebakan saat menguji ini

Notepad sempat terlihat berjalan di `tasklist` setelah uji E3 dan hampir
saya catat sebagai "penolakan bocor". Ternyata proses itu **milik pengguna,
umur 5,8 jam**. Periksa `StartTime`, jangan cuma keberadaan prosesnya.

### Kesimpulan

Lubang 2026-09-03 **bisa ditutup** hanya dengan mengeluarkan tool berbahaya
dari `--allowedTools` — dan uji E3 membuktikan penolakannya sungguh menahan.
Tapi **jalur menyetujui tetap tidak ada**: hook mati, dan host tidak pernah
ditanya.

Karena itu fitur "buka aplikasi lewat suara" **tidak dibangun di atas Bash**.
Pakai pola `catat.py` yang sudah terbukti: model hanya MENGUSULKAN lewat
penanda teks, dan Python LYRA yang memvalidasi terhadap daftar putih lalu
menjalankannya. Tidak ada tool tulis yang perlu dikembalikan, dan tidak ada
plumbing izin Claude Code yang perlu dipercaya.

Catatan sampingan: `--help` juga mengonfirmasi `--strict-mcp-config` sebagai
jawaban untuk server MCP pribadi yang ikut termuat (butir terbuka di CLAUDE.md).

## Otomasi web: Chrome profil terpisah dan sesi claude tanpa tool (2026-09-09)

Dua asumsi di `docs/superpowers/specs/2026-09-09-otomasi-web-design.md` bagian
10 ditandai "belum diverifikasi". Keduanya menentukan bentuk `lyra/chrome.py`
dan `lyra/pengemudi.py`, jadi diuji lebih dulu sebelum satu baris kode ditulis.

### Uji 1 — remote debugging pada profil Chrome terpisah

Chrome di mesin ini **152.0.7977.76**.

    chrome.exe --remote-debugging-port=9334 --user-data-dir=%LOCALAPPDATA%\LYRA\chrome-uji
    Invoke-WebRequest http://127.0.0.1:9334/json

Hasil: **STATUS 200**, 4 target terdaftar, tipenya
`background_page, page, browser_ui, browser_ui`.

**Bekerja.** Ini yang dipakai fitur otomasi web. Satu tab bertipe `page`
tersedia untuk dikemudikan, persis seperti yang diandaikan `_alamat_ws()` di
`tools/periksa_halaman.py`.

Catatan sampingan yang mengonfirmasi pelajaran lama: `taskkill /PID <pid> /T /F`
membunuh **10 proses**. Kalau dipakai `terminate()`, sembilan di antaranya
tertinggal hidup — persis kegagalan yang pernah menyisakan 16 proses memakan
1,3 GB dan membuat pengukuran laju terlihat seperti regresi.

### Uji 2 — profil DEFAULT: tidak diuji, dengan sengaja

Klaim yang beredar: Chrome 136+ mengabaikan `--remote-debugging-port` kalau
dipakai bersama profil default, sebagai penutup celah pembajakan sesi login.

Mengujinya menuntut **seluruh Chrome pengguna ditutup** — kalau ada instance
yang hidup, peluncuran dengan direktori profil default cuma diteruskan ke
proses yang sudah ada dan portnya tidak pernah mendengarkan, sehingga hasilnya
ambigu. Ditawarkan ke pengguna 2026-09-09 dan **ia memilih melewatkannya**.

Tidak menguji ini tidak mengubah apa pun: profil terpisah dipilih pengguna
saat brainstorming karena **membatasi ledakan** — yang bisa disentuh LYRA
persis sebatas akun yang ia login-kan sendiri di profil itu — bukan karena
keterbatasan Chrome. Jadi klaim ini tetap ditandai "belum diverifikasi" di
spec, bukan dinaikkan jadi fakta.

### Uji 3 — sesi claude tanpa tool sama sekali

    echo "..." | claude.cmd -p --restricted --tools "" --model haiku

**Diterima, exit 0.** Tapi "diterima" belum tentu "benar-benar tanpa tool",
jadi diuji fungsinya dengan perintah yang menuntut membaca berkas:

| Konfigurasi | Perintah | Hasil |
|---|---|---|
| `--tools ""` | "Baca requirements.txt, sebutkan versi pytest" | **"Tidak bisa. File tidak ditemukan"** |
| `--tools Read --allowedTools Read` | idem | **"Versi pytest adalah 9.1.1"** (benar) |

**Terbukti mencabut tool, bukan sekadar diterima.**

Jebakan PowerShell yang sempat menipu: `--tools ""` di PowerShell 5.1 membuat
argumen kosongnya lenyap, sehingga `--tools` memakan prompt berikutnya dan
claude menjawab *"Input must be provided either through stdin or as a prompt
argument"*. Itu galat PowerShell, bukan penolakan Claude Code. Diulang lewat
Git Bash, dan barulah hasilnya benar.

### Temuan tak terduga: sesi tanpa tool MENGARANG pemanggilan tool

Sebelum menyerah, sesi tanpa tool menuliskan teks yang menyerupai pemanggilan
tool (`<function_calls><invoke name="read">...`) ke dalam jawabannya, lalu
menutup dengan "Tidak bisa."

Itu cuma teks — tidak ada yang dijalankan, dan remnya tidak bocor. Tapi
artinya **jawaban sesi pengemudi bisa berisi sampah di sekitar penandanya**.
Ini menguatkan rancangan `urai_aksi()` yang mencari penanda pertama dengan
regex alih-alih mengurai seluruh jawaban: pengurai yang menuntut jawaban
bersih akan gagal di sini.

### Kesimpulan

Kedua asumsi yang menentukan desain **terpenuhi**. `lyra/chrome.py` boleh
mengandalkan profil terpisah, dan `lyra/pengemudi.py` boleh melahirkan sesi
claude yang benar-benar tanpa tool — sehingga sesi yang dibajak halaman jahat
adalah sesi yang tidak bisa berbuat apa-apa.

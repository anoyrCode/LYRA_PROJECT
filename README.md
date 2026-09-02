# JARVIS

Asisten coding yang dikendalikan suara. Tahan hotkey, bicara, lepas — agent
mengerjakan di proyek yang aktif, menjawab satu kalimat dengan suara, dan
menampilkan detailnya di jendela status.

Berjalan di atas langganan Claude Code yang sudah ada. **Tidak ada biaya API
tambahan.**

## Menjalankan

Klik dua kali **`mulai.bat`**. Jendela hitam yang muncul harus tetap terbuka —
di situlah JARVIS hidup. Menutupnya berarti mematikan JARVIS.

Lalu buka **http://localhost:8766/** di Chrome dan izinkan mikrofon. Biarkan
tab itu terbuka — itu telinganya.

Ada dua cara memberi perintah:

- **Klik bilah "tekan untuk bicara"** di halaman Chrome
- **Tekan Ctrl+Alt+Spasi** dari mana saja, termasuk saat Chrome tersembunyi

Lewat terminal, kalau lebih suka:

```powershell
cd C:\Users\ASUS\JARVIS
.\.venv\Scripts\python.exe -m jarvis.main
```

## Apa yang boleh dilakukan

JARVIS bisa menyentuh seluruh komputer, tapi aksi yang berisiko selalu minta
izin Anda dulu.

**Jalan langsung tanpa bertanya:**

- Membaca berkas, mencari isi, menelusuri folder — **di mana pun**
- Mengubah dan menulis berkas **di dalam folder proyek aktif**
- Perintah terminal yang tidak merusak: `git status`, `git diff`, `ls`,
  `pytest`, `npm run`

**Minta izin dulu — muncul dialog di Chrome dan diumumkan dengan suara:**

- Menulis atau mengubah berkas **di luar** folder proyek aktif
- Menghapus apa pun
- Perintah terminal lainnya
- Install paket, `git push`, akses jaringan

### Diam berarti tolak

Kalau dialognya tidak dijawab dalam 60 detik, JARVIS mati, atau tab Chrome
tertutup — jawabannya otomatis **tolak**. Rem yang macet harus macet dalam
keadaan mengerem.

### Yang perlu Anda waspadai

Claude Code **mengingat keputusan per perintah**. Sekali Anda izinkan
`rm data-lama.txt`, perintah yang sama persis tidak ditanya lagi di sesi itu.

Dan kelelahan approval itu nyata: kalau terlalu sering ditanya, Anda akan
mengklik "izinkan" tanpa membaca. Saat itu terjadi, remnya sudah tidak
berfungsi. Kalau mulai terasa begitu, **persempit aksesnya** — jangan tambah
aturan otomatis-izinkan.

Aturan lengkapnya ada di `jarvis/permissions.py`, dan itu keputusan JARVIS
sendiri — bukan Claude Code.

## Pengaturan

`config/jarvis.toml` — hotkey, model, proyek aktif, suara, batas waktu sesi.

**Jangan memasang `ANTHROPIC_API_KEY`.** Kunci itu diam-diam menang atas login
langganan dan membuat JARVIS menagih kredit API. JARVIS menolak jalan kalau
menemukannya.

## Pengembangan

```powershell
.\.venv\Scripts\python.exe -m pytest              # semua tes
.\.venv\Scripts\python.exe -m pytest -m "not jaringan"   # tanpa internet
```

Seluruh alur bisa diuji tanpa mikrofon dan tanpa Chrome, karena telinganya
diganti versi palsu di `tests/test_alur.py`.

## Status

v1, dalam pengembangan. Yang belum: uji telinga di tab Chrome latar belakang
(lihat `spikes/HASIL.md`), dan perintah suara *"pindah ke proyek …"* serta
*"mulai baru"*.

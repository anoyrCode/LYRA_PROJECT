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

## Yang bisa dilakukan lewat suara

- Membaca dan menjelaskan berkas
- Mencari isi berkas dan menelusuri folder
- Mengubah dan menulis berkas **di dalam folder proyek aktif**

Contoh: *"baca file config dan jelaskan isinya"*, *"perbaiki typo di
permissions.py"*, *"cari semua fungsi yang pakai daftar_tool"*.

## Yang sengaja TIDAK bisa

Menjalankan perintah shell, mengakses jaringan, dan menulis di luar folder
proyek aktif.

Ini bukan keterbatasan yang belum sempat dikerjakan — ini keputusan. Perintah
suara yang salah dengar tidak boleh merusak apa pun. Agent dijalankan tanpa
tool Bash sama sekali, jadi tidak ada perintah yang bisa lolos. Diverifikasi
langsung dari daftar tool yang dilaporkan CLI:

```
Edit, Glob, Grep, Read, Write
```

Untuk menjalankan test atau git, ketik sendiri di terminal.

Alasan lengkapnya ada di
[spesifikasi bagian 5.6](docs/superpowers/specs/2026-09-02-jarvis-voice-coding-assistant-design.md).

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

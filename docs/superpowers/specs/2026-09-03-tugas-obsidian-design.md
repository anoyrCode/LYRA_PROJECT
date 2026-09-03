# Tugas — Daftar Tugas Coding di Obsidian

**Tanggal:** 2026-09-03
**Status:** Desain, menunggu tinjauan pengguna
**Sub-project dari:** Dashboard produktivitas (lihat `refrensi_desain/refrensi.png`) —
dipecah jadi beberapa sub-project independen karena cakupannya terlalu besar
untuk satu spec. Ini yang pertama dikerjakan; lima lainnya (chat teks,
kalender, project tracker, notifikasi, monitoring sistem/server) belum
dirancang.

---

## 1. Tujuan

Pengguna bisa minta LYRA mencatat, mengubah, dan menyebutkan tugas coding
lewat suara — *"tambah tugas fix bug login prioritas tinggi"*, *"tugas apa
yang belum selesai?"* — dan melihatnya juga di panel LYRA maupun di Obsidian,
aplikasi catatan yang sudah dipakai pengguna sehari-hari.

Tugas terikat ke **project aktif**: tiap project punya daftarnya sendiri,
konsisten dengan cara LYRA bekerja sekarang (satu project aktif dalam satu
waktu, lihat `konfig.proyek_aktif`).

## 2. Batasan yang membentuk desain

- **Tidak ada database baru.** LYRA sekarang tidak punya penyimpanan
  terstruktur sama sekali (cuma `config/*.toml` dan `logs/*.log`). Menambah
  SQLite/JSON-server untuk satu fitur kecil berlebihan.
- **Tugas dibuat/diubah lewat suara saja** — bukan tombol di panel. Klik
  checkbox di layar butuh jalur WebSocket baru yang mengubah berkas TANPA
  lewat Claude Code (supaya tidak menunggu 2–4 detik respons AI untuk aksi
  sekecil centang). Itu ditolak eksplisit oleh pengguna saat brainstorming —
  scope ini sengaja dipersempit ke "suara saja" untuk v1.
- **Panel di layar cuma menampilkan**, tidak berinteraksi. Konsisten dengan
  batasan di atas.
- **Tidak merombak tata letak halaman.** Panel tugas jadi satu bagian baru di
  layout satu-kolom yang sekarang, sejajar dengan "Detail kerja" yang sudah
  ada. Kalau nanti sub-project lain (kalender, project tracker) butuh tempat
  juga, retata letak dipikirkan saat itu — bukan sekarang, untuk fitur yang
  belum ada.
- **Vault Obsidian pengguna sudah ada aplikasinya, belum ada vault khusus
  LYRA.** Path yang disepakati: `C:\Users\ASUS\Documents\LYRA`. LYRA hanya
  perlu menulis `.md` biasa ke situ — Obsidian tidak perlu terbuka atau
  bahkan tahu foldernya sudah dipakai, sampai pengguna membukanya sendiri.
- **Vault ini bukan milik fitur Tugas.** Ini tempat bersama untuk semua
  sub-project masa depan yang butuh menyimpan sesuatu di Obsidian (Kalender,
  Project tracker, Catatan, dst) — satu setting vault, dipakai ulang, bukan
  diduplikasi per fitur. `Tugas/` cuma subfolder pertama di dalamnya (lihat
  4.1). Ini muncul dari tinjauan pengguna atas draf pertama spec ini, yang
  awalnya keliru menamai setting-nya seolah milik Tugas semata.

## 3. Mengapa Obsidian, bukan berkas di dalam project

Rancangan awal menaruh `TUGAS.md` di root folder project. Pengguna merasa itu
"agak gimana gitu" — mencampur berkas bookkeeping pribadi dengan kode
sungguhan di repo yang sama. Dua alternatif dipertimbangkan:

1. `.lyra/tugas.md` di dalam project (folder titik, seperti `.vscode/`)
2. Vault Obsidian terpisah sepenuhnya di luar project

Pengguna memilih arah Obsidian setelah tahu itu tidak menambah beban: checklist
markdown (`- [ ] teks`) adalah format **asli** Obsidian — otomatis jadi kotak
centang yang bisa diklik di sana, tanpa plugin. Ini memberi manfaat nyata
(tugas terlihat di tempat yang sudah dibuka tiap hari, bisa dicentang manual
dan LYRA ikut membacanya) dengan ongkos yang jelas (satu pengecualian sempit
di `permissions.py`, dijelaskan di 5.3).

## 4. Format penyimpanan

### 4.1 Lokasi berkas

```
<vault>/Tugas/<nama-project>.md
```

`<nama-project>` = `proyek.name` — segmen terakhir dari path project aktif
(`C:/Users/ASUS/jarvis` → `jarvis`). Sederhana dan langsung dikenali di
Obsidian. Diketahui berisiko tabrakan kalau dua project berbeda punya nama
folder sama persis — diterima sebagai batasan v1 (lihat 8, Di luar cakupan).

Path ini punya **satu fungsi sumber kebenaran**: `path_berkas_tugas(proyek,
vault)` di `lyra/tugas.py`, dipakai ulang oleh `permissions.py` (izin) dan
`agent.py` (system prompt) supaya ketiganya tidak pernah punya rumus
penamaan yang berbeda-beda.

`Tugas/` adalah konvensi umum, bukan istimewa: setiap sub-project masa depan
yang menyimpan data di vault ini mendapat subfolder namanya sendiri di root
vault yang sama (`<vault>/Kalender/`, `<vault>/Project/`, dst, kalau/waktu
dibangun) — bukan vault terpisah per fitur.

### 4.2 Bentuk baris

```markdown
- [ ] (tinggi, 2026-09-04) fix bug login
- [ ] (rendah) tulis dokumentasi API
- [x] (sedang) desain halaman dashboard
- [ ] tugas tanpa prioritas atau tenggat pun boleh
```

Aturan:
- `[ ]` belum selesai, `[x]`/`[X]` selesai — standar checklist markdown/Obsidian.
- Prioritas: `tinggi` / `sedang` / `rendah`, dicocokkan tanpa peduli huruf
  besar-kecil. Opsional.
- Tenggat: `YYYY-MM-DD`, opsional. Parser HANYA mengenali dua bentuk isi
  kurung: `(prioritas)` atau `(prioritas, tenggat)` — tenggat sendirian tanpa
  prioritas, `(tenggat)`, **tidak dikenali** (turun ke aturan fallback di
  bawah, bagian kurung itu ikut jadi teks tugas apa adanya). Ini juga aturan
  yang diajarkan ke Claude (lihat 5.2) — jadi dalam praktiknya kombinasi
  tenggat-tanpa-prioritas seharusnya tidak pernah ditulis Claude sendiri;
  aturan ini hanya soal apa yang terjadi kalau pengguna toh menulisnya manual
  di Obsidian.
- Baris yang tidak diawali `- [ ]` atau `- [x]` (case-insensitive pada `x`)
  **bukan tugas** — diabaikan sepenuhnya (misalnya judul/komentar yang mungkin
  ditambahkan manual oleh pengguna di Obsidian).
- Baris checklist yang dikenali (diawali `- [ ]`/`- [x]`) tapi bagian
  `(...)`-nya tidak cocok salah satu dari dua bentuk di atas — tetap jadi
  tugas, `prioritas`/`tenggat` bernilai `None`, dan teks kurung yang gagal
  diurai ikut jadi bagian `teks` tugas apa adanya (bukan bikin baris itu
  hilang atau membuat parser gagal).
- Tenggat yang bukan tanggal ISO valid → dianggap tidak ada tenggat (bukan
  error).

### 4.3 Urutan tampil

Sesuai urutan baris di berkas — tidak diurutkan ulang berdasarkan prioritas
atau tenggat di v1. Claude menambah tugas baru di akhir secara alami; ini
membuat urutan bisa diprediksi tanpa logika tambahan.

## 5. Alur & komponen

### 5.1 Alur satu perintah

```
1. Pengguna: "tambah tugas fix bug login prioritas tinggi"
2. main.py -> otak.jalankan(teks) — perintah biasa ke Claude Code
3. Claude Code menulis/mengedit <vault>/Tugas/jarvis.md
   (diizinkan tanpa tanya — lihat 5.3)
4. Setelah otak.jalankan() selesai, main.py panggil
   tugas.baca_tugas(proyek_aktif, konfig.vault) -> list[Tugas]
5. tampilan.set_tugas(daftar) -> telinga.kirim({"tugas": [...]})
6. ear_page.html menerima d.tugas, gambar ulang panel
```

Langkah 4–6 juga dijalankan sekali saat halaman baru tersambung (di
`sapa_halaman()`), supaya daftar tugas langsung terlihat tanpa perlu bicara
dulu — bukan cuma diperbarui setelah tiap perintah.

Refresh terjadi **setelah setiap perintah**, bukan cuma yang berkaitan
dengan tugas — satu pembacaan berkas kecil murah, dan ini menghindari
kebutuhan mengklasifikasi "apakah perintah ini soal tugas" di Python.

### 5.2 System prompt gabungan

`agent.py` menulis satu berkas gabungan setiap `nyalakan()`/`mulai_baru()`
dipanggil (yaitu setiap kali proses Claude dinyalakan — termasuk saat ganti
project di masa depan, karena `mulai_baru()` sudah memicu penyalaan ulang):

```
config/watak_gabungan.md
=========================
{isi asli watak.md apa adanya}

## Tugas

Kalau pengguna minta menambah, mengubah, menandai selesai, atau melihat
tugas project ini, gunakan berkas berikut (buat foldernya dulu kalau
belum ada, berkasnya sendiri boleh belum ada — berarti belum ada tugas):

    C:\Users\ASUS\Documents\LYRA\Tugas\jarvis.md

Formatnya checklist markdown:
    - [ ] (tinggi, 2026-09-04) fix bug login
    - [ ] (rendah) tulis dokumentasi
    - [x] (sedang) desain dashboard
    - [ ] tugas tanpa prioritas/tenggat pun boleh

Prioritas: tinggi / sedang / rendah. Tenggat (opsional, YYYY-MM-DD) hanya
ditulis kalau prioritas juga ditulis. Centang [x] kalau pengguna bilang
tugas itu selesai. Kalau pengguna cuma tanya tanpa minta diubah, cukup baca
dan jawab lewat suara — tidak perlu menulis apa pun.
```

Path lengkap disisipkan **sudah jadi**, dihitung Python — Claude tidak
diminta menyusun path sendiri, supaya tidak ada risiko salah format.

Kenapa lewat berkas gabungan, bukan `--append-system-prompt` langsung: sudah
tercatat di CLAUDE.md — argumen baris perintah yang mengandung baris baru
membuat `claude.cmd` mati diam-diam di Windows. Konten dinamis **wajib**
lewat berkas, seperti `watak.md` sendiri.

Kalau `vault` tidak diset (fitur Tugas mati), `agent.py` memakai
`berkas_watak` apa adanya seperti sekarang — tidak ada berkas gabungan yang
dibuat, tidak ada perubahan perilaku.

`config/watak_gabungan.md` ditambahkan ke `.gitignore` (disebut namanya
persis, bukan pola glob — mengikuti aturan yang sudah ada di `.gitignore`),
karena ini dibuat ulang otomatis setiap sesi, sama seperti
`hook.settings.json`.

### 5.3 Izin — pengecualian sempit

`permissions.py` mendapat satu fungsi baru:

```python
def _tugas_diizinkan(path_teks: str, vault: Path | None, proyek: Path) -> bool:
    """True HANYA kalau path itu persis berkas tugas project aktif.

    Bukan "di dalam vault manapun" — vault berisi catatan pribadi pengguna
    yang lain, itu tetap harus ditanyakan seperti biasa. Hanya SATU berkas
    spesifik ini yang bebas, mengikuti prinsip yang sudah ada di modul ini:
    daftar bebas sengaja sempit.
    """
    if vault is None:
        return False
    try:
        sasaran = Path(path_teks)
        if not sasaran.is_absolute():
            return False   # Claude selalu diberi path absolut (lihat 5.2)
        return sasaran.resolve() == path_berkas_tugas(proyek, vault).resolve()
    except (OSError, ValueError):
        return False
```

Dipanggil dari `periksa()`, sebagai kemungkinan kedua setelah `_di_dalam()`
(bukan pengganti):

```python
if tool in TOOL_TULIS:
    path_teks = args.get("file_path") or args.get("path") or ""
    if path_teks and _di_dalam(path_teks, proyek):
        return Keputusan.IZINKAN
    if path_teks and _tugas_diizinkan(path_teks, vault, proyek):
        return Keputusan.IZINKAN
    return Keputusan.TANYA
```

`periksa()` dan `Telinga.tanya_izin()` mendapat parameter baru `vault: Path |
None`, diteruskan dari `Konfigurasi` lewat `main.py` saat membuat
`Telinga(...)`. Diberi nama umum (bukan `vault_tugas`) karena setting yang
sama akan dipakai sub-project masa depan juga — lihat §6.

### 5.4 Parser (`lyra/tugas.py`, baru)

```python
@dataclass
class Tugas:
    teks: str
    selesai: bool
    prioritas: str | None
    tenggat: date | None
    terlambat: bool          # tenggat lewat DAN belum selesai

def path_berkas_tugas(proyek: Path, vault: Path) -> Path: ...
def urai(isi: str, hari_ini: date) -> list[Tugas]: ...
def baca_tugas(proyek: Path, vault: Path | None,
                hari_ini: date | None = None) -> list[Tugas]: ...
```

`hari_ini` sengaja jadi parameter (bukan `date.today()` langsung dipanggil
di dalam `urai()`) supaya tes deteksi terlambat tidak berubah hasil dari
hari ke hari.

### 5.5 Tampilan (`ui.py`, `ear_page.html`)

`Tampilan.set_tugas(daftar: list[Tugas])` mengubah tiap `Tugas` jadi dict
polos (tanggal → string ISO, supaya bisa di-JSON-kan) lalu
`telinga.kirim({"tugas": [...]})`.

Panel baru di `ear_page.html`, di antara jejak DENGAR/PAHAMI/KERJAKAN dan
percakapan:

```
TUGAS · 2/4 selesai
  ○ fix bug login                    tinggi
  ○ tulis dokumentasi API            rendah
  ● desain halaman dashboard
  ○ tugas yang tenggatnya lewat      terlambat (merah)
```

- Ringkasan "2/4 selesai" dihitung dari data yang sama, tidak butuh field baru.
- Tugas selesai ditampilkan redup/dicoret (pola sama seperti teks `--samar`
  yang sudah ada).
- Tugas terlambat ditandai warna `--rust` (sudah dipakai untuk keadaan
  "gagal"/"putus" di halaman ini).
- Array kosong → bagian tugas tersembunyi seluruhnya (bukan kotak kosong
  yang memakan tempat).

## 6. Perubahan konfigurasi

`config/lyra.toml` — bagian baru, opsional. Sengaja diberi nama umum
`[lyra]`, bukan `[tugas]`: vault ini bukan milik fitur Tugas semata,
melainkan tempat bersama untuk sub-project masa depan yang juga butuh
menyimpan sesuatu di Obsidian. Satu setting ini dipakai ulang oleh
semuanya, tidak diduplikasi per fitur (lihat §2 dan §4.1).

```toml
[lyra]
vault = "C:/Users/ASUS/Documents/LYRA"
```

`Konfigurasi` (di `config.py`) mendapat field baru:

```python
vault: Path | None = None
```

Dibaca di `muat()`:
```python
vault=(Path(data["lyra"]["vault"])
       if "lyra" in data and "vault" in data["lyra"] else None),
```

Tidak ada section `[lyra]` di berkas TOML → `vault=None` → fitur Tugas mati
total (tidak ada perubahan izin, tidak ada berkas gabungan, tidak ada
panel). Ini penting untuk kompatibilitas mundur — konfigurasi yang ada
sekarang harus tetap terbaca tanpa berubah perilaku.

**Perbaikan sekaligus:** `Konfigurasi._simpan()` sekarang menulis ulang
seluruh berkas TOML dari field dataclass, tapi TIDAK menyertakan field baru
apa pun yang belum ada di template f-string-nya. Kalau `vault` tidak
ditambahkan ke `_simpan()`, setting itu **hilang** begitu
`set_proyek_aktif()` dipanggil (dipakai saat pindah project). `_simpan()`
diperbaiki untuk ikut menulis section `[lyra]` kalau `vault` terisi.

## 7. Penanganan kalau tidak sesuai harapan

| Situasi | Perilaku |
|---|---|
| Berkas tugas belum ada | `baca_tugas()` kembalikan `[]`, panel tersembunyi |
| Folder `Tugas/` belum ada, Claude mau menulis | `agent.py` buat foldernya (`mkdir(parents=True, exist_ok=True)`) saat menyiapkan berkas gabungan, sebelum Claude sempat menulis |
| Baris tidak diawali checkbox | Diabaikan, bukan tugas |
| Bagian `(...)` tidak cocok pola | Baris tetap jadi tugas, tanpa prioritas/tenggat |
| Tenggat bukan tanggal ISO valid | Dianggap tidak ada tenggat |
| `vault` tidak diset | Fitur Tugas mati total, tidak ada perubahan perilaku dari sekarang |
| Dua project nama foldernya sama | Berbagi satu berkas tugas (diterima, lihat 8) |

## 8. Di luar cakupan (sengaja, untuk v1 ini)

- Tugas dibuat/diubah lewat klik di panel (voice-only, lihat Batasan §2)
- Kalender, project tracker, notes, reminder, notifikasi, monitoring sistem/
  server — sub-project terpisah dari dashboard yang sama, belum dirancang
- Format kompatibel plugin "Tasks" Obsidian (emoji `📅`/`🔺`) — konvensi
  sendiri yang lebih sederhana dipakai dulu
- Pengurutan tampilan berdasar prioritas/tenggat — urutan file apa adanya
- Disambiguasi dua project dengan nama folder sama
- Instalasi/pembuatan vault Obsidian otomatis — folder disiapkan LYRA, tapi
  membuka sebagai vault di Obsidian dilakukan pengguna sendiri
- LYRA mengingatkan tugas terlambat tanpa diminta — murni tampilan pasif

## 9. Pengujian

- `tests/test_tugas.py` (baru): `urai()` untuk setiap baris di §4.2 dan
  §7 (lengkap, tanpa prioritas, tanpa tenggat, tenggat tanpa prioritas —
  harus jatuh ke fallback bukan terparsing, baris bukan checklist, baris
  checklist dengan kurung rusak, tenggat tidak valid, prioritas huruf
  besar, berkas kosong/tidak ada), deteksi terlambat dengan `hari_ini`
  yang dikunci.
- `tests/test_permissions.py` (tambahan): path persis cocok → izinkan;
  berkas tugas project LAIN di vault sama → tanya; berkas lain di vault
  (bukan folder Tugas) → tanya; `vault=None` → tanya; path relatif → tanya.
- `tests/test_config.py` (tambahan): TOML tanpa `[lyra]` → `vault` `None`;
  dengan `[lyra]` → terbaca benar; `_simpan()` mempertahankan `vault`
  setelah `set_proyek_aktif()` dipanggil (regresi untuk bug di §6).
- `tests/test_agent.py` (tambahan): berkas gabungan berisi path tugas yang
  benar saat `vault` diset; tidak ada berkas gabungan / perilaku tidak
  berubah saat `vault` `None`.
- Panel di `ear_page.html`: diverifikasi manual lewat Chrome headless
  (pola yang sama dipakai untuk fitur tampilan sebelumnya) — bukan bagian
  pytest, dicatat di CLAUDE.md kenapa.

# Dashboard LYRA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mengubah halaman LYRA dari satu kolom terpusat menjadi dashboard tiga kolom yang setia pada `refrensi_desain/refrensi2.png`, dengan setiap angka berasal dari pengukuran nyata.

**Architecture:** Empat modul Python murni baru (`sistem`, `kejadian`, `agenda`, `catat`) mengumpulkan data; `ui.Tampilan` mengirimnya sebagai JSON lewat WebSocket yang sudah ada; `ear_page.html` menggambarnya di grid tiga kolom. Claude Code tetap read-only — perintah "tambah agenda" dijawab Claude sebagai baris terstruktur, dan `catat.py` milik LYRA yang menuliskannya.

**Tech Stack:** Python 3.12 + asyncio, `psutil` (baru), `websockets` (sudah ada), pytest, HTML/CSS/JS polos, three.js yang sudah di-vendor.

**Spec:** `docs/superpowers/specs/2026-09-07-dashboard-lyra-design.md`

## Global Constraints

Berlaku untuk SEMUA task di bawah:

- **JANGAN mengubah `TOOL_DIPAKAI` di `lyra/agent.py:63`.** Nilainya harus tetap `["Read", "Glob", "Grep"]`. Tes `test_tool_menulis_dicabut_sampai_hook_bisa_dipercaya` dan `test_bypass_permissions_tidak_pernah_dipakai` harus tetap lulus tanpa disunting.
- **Semua 130 tes yang ada harus tetap lulus** setelah setiap task: `.\.venv\Scripts\python.exe -m pytest`
- **Pemisahan tiga skrip di `ear_page.html` dipertahankan.** Kode panel baru masuk ke **skrip pertama** (otak halaman, yang WAJIB jalan) — bukan ke skrip latar plasma maupun skrip module inti partikel.
- **Nilai warna diambil verbatim dari spec bagian 3.1.** Jangan menaksir ulang: `--hitam #00040a`, `--cyan #00f0ff`, `--emas #ffe25c`, `--tulang #ffffff`, `--redup #8b97a0`, `--samar #5e8c9d`, `--kartu #00060b`, `--tepi #0b1c25`, `--hijau #00d08e`, `--kuning #fbdb34`, `--biru #03b4f0`, `--ungu #5d77d5`.
- **Proporsi kolom verbatim dari spec 3.2:** `grid-template-columns: 22.5fr 44fr 29.5fr`, jarak antar kolom 30px, runtuh jadi satu kolom di bawah 1100px.
- **Pembacaan metrik yang gagal menampilkan `—`, bukan `0`.**
- **Bahasa kode dan komentar: Indonesia**, mengikuti seluruh proyek.
- **Chrome headless dimatikan dengan `taskkill /PID <pid> /T /F`**, bukan `terminate()` — `terminate()` menyisakan renderer dan GPU yang menumpuk.
- Perintah python selalu lewat `.\.venv\Scripts\python.exe`.

---

## File Structure

| Berkas | Tanggung jawab | Task |
|---|---|---|
| `tools/periksa_halaman.py` | Alat dev: jalankan Chrome headless, evaluasi JS, ambil tangkapan layar | 1 |
| `lyra/ear_page.html` | Palet, grid tiga kolom, semua panel | 2, 3, 6, 8, 10, 13, 14 |
| `lyra/sistem.py` | Baca CPU/RAM/GPU/baterai | 4 |
| `tests/test_sistem.py` | Tes `sistem.py` | 4 |
| `lyra/kejadian.py` | Simpan kejadian sesi, tapis jadi aktivitas & notifikasi | 7 |
| `tests/test_kejadian.py` | Tes `kejadian.py` | 7 |
| `lyra/agenda.py` | Baca & urai `<vault>/Agenda.md` | 9 |
| `tests/test_agenda.py` | Tes `agenda.py` | 9 |
| `lyra/catat.py` | **Satu-satunya** kode yang menulis ke vault | 11 |
| `tests/test_catat.py` | Tes `catat.py`, termasuk penolakan path | 11 |
| `lyra/ui.py` | Jembatan: tambah `set_sistem`/`set_kejadian`/`set_agenda`/`set_ai` | 5, 8, 10, 14 |
| `lyra/main.py` | Loop pengumpul metrik, sambungan `catat.py` ke alur perintah | 5, 8, 10, 12 |
| `lyra/config.py` | Setelan baru `[lyra] nama` | 13 |
| `config/watak.md` | Instruksi format baris `[CATAT …]` untuk Claude | 12 |

---

## Task 1: Alat periksa halaman (Chrome headless)

Semua task tampilan sesudah ini butuh cara memeriksa hasilnya. pytest tidak menjangkau perilaku halaman dan proyek ini sengaja tidak memasang kerangka uji JavaScript. Chrome dikemudikan dari Python lewat DevTools Protocol memakai `websockets` yang sudah terpasang.

**Files:**
- Create: `tools/periksa_halaman.py`

**Interfaces:**
- Consumes: tidak ada
- Produces: `jalankan_periksa(url: str, skrip: str, keluaran_png: str | None = None) -> Any` — menjalankan `skrip` JavaScript di halaman `url`, mengembalikan nilai hasilnya, opsional menyimpan tangkapan layar 1672×941.

- [ ] **Step 1: Tulis alatnya**

```python
# tools/periksa_halaman.py
"""Jalankan Chrome headless, evaluasi JavaScript di halaman LYRA, ambil gambar.

Alat pengembangan, bukan bagian dari LYRA yang berjalan. pytest tidak
menjangkau perilaku halaman, dan proyek ini sengaja tidak memasang kerangka
uji JavaScript (itu berarti menambah Node ke proyek Python). Chrome
dikemudikan lewat DevTools Protocol memakai `websockets` yang sudah ada.

PENTING: proses Chrome dimatikan dengan `taskkill /T /F`. `terminate()` hanya
membunuh peluncurnya — renderer dan GPU-nya tetap hidup dan menumpuk. Pernah
tersisa 16 proses memakan 1,3 GB, dan itu membuat pengukuran laju jadi salah
sampai terlihat seperti regresi.
"""
from __future__ import annotations

import asyncio
import base64
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

import websockets

LEBAR, TINGGI = 1672, 941

_KANDIDAT = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def cari_chrome() -> str:
    """Chrome di Windows jarang ada di PATH; cari di lokasi bakunya."""
    lewat_path = shutil.which("chrome") or shutil.which("chrome.exe")
    if lewat_path:
        return lewat_path
    for k in _KANDIDAT:
        if Path(k).is_file():
            return k
    raise FileNotFoundError("chrome.exe tidak ditemukan")


def _alamat_ws(port: int) -> str:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=10) as r:
        for t in json.load(r):
            if t.get("type") == "page":
                return t["webSocketDebuggerUrl"]
    raise RuntimeError("tidak ada tab yang bisa dikemudikan")


async def _bicara(ws_url: str, skrip: str, png: str | None):
    async with websockets.connect(ws_url, max_size=None) as ws:
        async def kirim(no, metode, params=None):
            await ws.send(json.dumps({"id": no, "method": metode,
                                      "params": params or {}}))
            while True:
                balasan = json.loads(await ws.recv())
                if balasan.get("id") == no:
                    return balasan

        await kirim(1, "Runtime.enable")
        hasil = await kirim(2, "Runtime.evaluate", {
            "expression": skrip,
            "returnByValue": True,
            "awaitPromise": True,
        })
        nilai = hasil.get("result", {}).get("result", {}).get("value")

        if png:
            gambar = await kirim(3, "Page.captureScreenshot", {"format": "png"})
            Path(png).write_bytes(
                base64.b64decode(gambar["result"]["data"]))
        return nilai


def jalankan_periksa(url: str, skrip: str, keluaran_png: str | None = None):
    """Buka url di Chrome headless, jalankan skrip, kembalikan hasilnya."""
    port = 9222
    proc = subprocess.Popen(
        [cari_chrome(), "--headless=new", f"--remote-debugging-port={port}",
         "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         f"--window-size={LEBAR},{TINGGI}", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                ws_url = _alamat_ws(port)
                break
            except Exception:
                import time
                time.sleep(0.25)
        else:
            raise RuntimeError("Chrome tidak pernah siap")
        return asyncio.run(_bicara(ws_url, skrip, keluaran_png))
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8766/"
    skrip = sys.argv[2] if len(sys.argv) > 2 else "document.title"
    png = sys.argv[3] if len(sys.argv) > 3 else None
    print(jalankan_periksa(url, skrip, png))
```

- [ ] **Step 2: Jalankan LYRA di terminal terpisah**

Run: `.\.venv\Scripts\python.exe -m lyra.main`

Kalau port bentrok, matikan LYRA lama dulu — cek dengan `Get-NetTCPConnection -LocalPort 8765,8766`.

- [ ] **Step 3: Buktikan alatnya bekerja**

Run:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "document.title"
```
Expected: mencetak `LYRA`

- [ ] **Step 4: Buktikan Chrome benar-benar mati**

Run: `Get-Process chrome -ErrorAction SilentlyContinue | Measure-Object`
Expected: `Count : 0` (kalau Chrome biasa Anda sedang terbuka, hitung selisihnya sebelum dan sesudah — tidak boleh bertambah)

- [ ] **Step 5: Commit**

```bash
git add tools/periksa_halaman.py
git commit -m "tools: alat periksa halaman lewat Chrome headless"
```

---

## Task 2: Palet warna mockup

**Files:**
- Modify: `lyra/ear_page.html:24-44` (blok `:root`)

**Interfaces:**
- Consumes: tidak ada
- Produces: token CSS `--hitam --cyan --emas --tulang --redup --samar --kartu --tepi --hijau --kuning --biru --ungu`

- [ ] **Step 1: Ganti blok `:root`**

Ganti baris 24–44 `lyra/ear_page.html` dengan:

```css
  :root {
    /* Palet diukur langsung dari refrensi_desain/refrensi2.png, bukan
       ditaksir dengan mata. Lihat spec bagian 3.1 — kalau nilainya diubah,
       ubah juga di sana supaya keduanya tidak berbeda diam-diam. */
    --hitam:    #00040a;
    --cyan:     #00f0ff;
    --bola:     #c8f7ff;
    --emas:     #ffe25c;
    --emas-tua: #ffd24a;
    --emas-muda:#fff3c4;
    --merah:    #ff5f56;

    /* Warna status: notifikasi, chip kategori, baris sistem. */
    --hijau:  #00d08e;
    --kuning: #fbdb34;
    --biru:   #03b4f0;
    --ungu:   #5d77d5;

    --kartu:  #00060b;
    --tepi:   #0b1c25;
    --kaca:   rgba(10, 20, 30, .55);
    --garis:  rgba(0, 240, 255, .18);
    --tulang: #ffffff;
    --redup:  #8b97a0;
    --samar:  #5e8c9d;

    --mono:  "Cascadia Mono", Consolas, ui-monospace, monospace;
    --serif: "Sitka Heading", "Sitka Text", Georgia, serif;

    --aksen: var(--cyan);
  }
```

- [ ] **Step 2: Ganti warna keras di SVG cincin orb**

`lyra/ear_page.html:554-599` menuliskan warna langsung (`#00e5ff`, `#f5a623`, `#ffb733`, `#ffe6ad`). Ganti semuanya jadi token supaya pergeseran palet ikut terasa di orb:

- `#00e5ff` → `var(--cyan)` (baris 557, 558, 566–569, 594)
- `#f5a623` → `var(--emas)` (baris 573, 591, 598)
- `#ffb733` → `var(--emas-tua)` (baris 578)
- `#ffe6ad` → `var(--emas-muda)` (baris 583, 590)

- [ ] **Step 3: Periksa di Chrome headless**

Run:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "JSON.stringify(['--hitam','--cyan','--emas','--hijau','--ungu'].map(n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim()))"
```
Expected: `["#00040a","#00f0ff","#ffe25c","#00d08e","#5d77d5"]`

- [ ] **Step 4: Tes lama tetap lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: 130 passed

- [ ] **Step 5: Commit**

```bash
git add lyra/ear_page.html
git commit -m "feat: palet warna mengikuti mockup refrensi2"
```

---

## Task 3: Rangka tiga kolom

Memindahkan blok yang sudah ada ke grid. **Tidak ada logika yang diubah** — orb, jalur, dialog izin, aliran percakapan tetap seperti sekarang, hanya berpindah tempat.

**Files:**
- Modify: `lyra/ear_page.html` — CSS `.dunia` dan struktur `#akar` (baris 537–641)

**Interfaces:**
- Consumes: token warna Task 2
- Produces: elemen kosong bertanda `id` yang diisi task berikutnya — `#kolomKiri`, `#kolomTengah`, `#kolomKanan`, `#panelSistem`, `#panelAktivitas`, `#panelAi`, `#panelAgenda`, `#panelNotifikasi`, `#panelBrief`, `#chipSaran`

- [ ] **Step 1: Tambah CSS grid**

Sisipkan sebelum `@media (prefers-reduced-motion: reduce)` di `lyra/ear_page.html`:

```css
  /* ---------- rangka tiga kolom ---------- */
  /* Proporsi diukur dari refrensi2.png (1672px): kiri 373, tengah 735,
     kanan 496 — rasio 1 : 1,97 : 1,33. Lihat spec 3.2. */
  .dunia {
    display: grid;
    grid-template-columns: 22.5fr 44fr 29.5fr;
    grid-template-rows: auto 1fr auto;
    grid-template-areas:
      "atas   atas    atas"
      "kiri   tengah  kanan"
      "kaki   kaki    kaki";
    gap: 0 30px;
    height: 100%;
    padding: 18px 24px;
  }

  .hud   { grid-area: atas; }
  .kolom { display: flex; flex-direction: column; gap: 22px; min-height: 0; }
  #kolomKiri   { grid-area: kiri; }
  #kolomTengah { grid-area: tengah; align-items: center; }
  #kolomKanan  { grid-area: kanan; }
  .bilah { grid-area: kaki; }

  .kartu-panel {
    background: var(--kartu);
    border: 1px solid var(--tepi);
    border-radius: 10px;
    padding: 16px 18px;
  }
  .kartu-judul {
    font-size: 9px; letter-spacing: .22em; text-transform: uppercase;
    color: var(--samar); margin-bottom: 14px;
    display: flex; justify-content: space-between; align-items: center;
  }

  /* ---------- bilah atas ---------- */
  .hud { display: flex; align-items: center; gap: 20px; }
  .merek { margin-left: auto; }

  /* Badge keadaan jadi pil seperti di mockup. Isinya tetap `keadaan` yang
     sudah dikirim Tampilan.set_status() — elemennya lama, tampilannya baru. */
  .hud-keadaan {
    display: inline-flex; align-items: center; gap: 7px;
    border: 1px solid var(--tepi); border-radius: 20px; padding: 5px 13px;
    font-size: 10px; letter-spacing: .2em; text-transform: uppercase;
    color: var(--cyan);
  }
  .hud-keadaan .lampu {
    width: 6px; height: 6px; border-radius: 50%; background: var(--cyan);
  }

  .hud-pengguna { display: flex; align-items: center; gap: 9px; }
  .hud-avatar {
    width: 28px; height: 28px; border-radius: 50%;
    border: 1px solid var(--tepi); background: var(--kartu);
    display: grid; place-items: center;
    font-size: 12px; color: var(--cyan);
  }
  .hud-nama { font-size: 13px; color: var(--tulang); }
  .hud-setelan {
    background: none; border: 0; color: var(--samar); cursor: pointer;
    font-size: 17px; line-height: 1; padding: 4px 6px;
  }
  .hud-setelan:hover { color: var(--cyan); }
  .hud-setelan.mati { color: var(--merah); }

  /* Di jendela sempit semuanya jadi satu kolom, orb tetap di atas —
     LYRA harus tetap terpakai walau jendelanya kecil. */
  @media (max-width: 1100px) {
    .dunia {
      grid-template-columns: 1fr;
      grid-template-areas: "atas" "tengah" "kiri" "kanan" "kaki";
      gap: 22px 0;
    }
  }
```

- [ ] **Step 2: Susun ulang `#akar`**

Ganti isi `#akar` (baris 537–641) dengan struktur ini. Blok `.panggung`, `.jalur`, `.isi`, `.bilah`, dan seluruh isinya **disalin apa adanya** dari yang sekarang — jangan ditulis ulang:

```html
<div class="dunia" id="akar">

  <div class="hud">
    <div class="hud-blok">
      <div class="hud-jam" id="hudJam">--:--</div>
      <div class="hud-tgl" id="hudTgl"></div>
    </div>
    <div class="hud-keadaan">
      <span class="lampu"></span>
      <span id="keadaan">menghubungkan</span>
    </div>
    <span class="merek">LYRA</span>
    <div class="hud-pengguna" id="hudPengguna" hidden></div>
    <button class="hud-setelan" id="tombolSuara" title="Matikan suara"
            aria-label="Matikan suara">≡</button>
  </div>

  <div class="kolom" id="kolomKiri">
    <div class="kartu-panel" id="panelSistem" hidden></div>
    <div class="kartu-panel" id="panelAktivitas" hidden></div>
  </div>

  <div class="kolom" id="kolomTengah">
    <!-- .panggung, .jalur, .isi disalin apa adanya dari versi lama -->
    <div class="kartu-panel" id="panelBrief" hidden></div>
    <div id="chipSaran" hidden></div>
  </div>

  <div class="kolom" id="kolomKanan">
    <div class="kartu-panel" id="panelAi" hidden></div>
    <div class="kartu-panel" id="panelAgenda" hidden></div>
    <div class="kartu-panel" id="panelNotifikasi" hidden></div>
  </div>

  <div class="bilah">
    <div class="eq" id="eq" aria-hidden="true"></div>
    <span id="kaki">—</span>
    <span id="jam"></span>
  </div>
</div>
```

Panel tugas lama (`#tugasPanel`, baris 617–620) dipindahkan ke dalam `#kolomKiri`, di antara `#panelSistem` dan `#panelAktivitas`. Fungsi `gambarTugas()` tidak diubah.

- [ ] **Step 3: Buktikan rasio kolomnya benar**

Run:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "(()=>{const w=n=>document.getElementById(n).getBoundingClientRect().width;const k=w('kolomKiri'),t=w('kolomTengah'),n=w('kolomKanan');return JSON.stringify([(t/k).toFixed(2),(n/k).toFixed(2)]);})()"
```
Expected: `["1.96","1.31"]` (toleransi ±0.03 — pembulatan sub-piksel)

- [ ] **Step 4: Buktikan orb dan dialog izin masih ada**

Run:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "JSON.stringify(['inti','bicara','s1','tirai','aliran','eq'].map(i=>!!document.getElementById(i)))"
```
Expected: `[true,true,true,true,true,true]`

- [ ] **Step 5: Uji dengan suara sungguhan**

Buka `http://localhost:8766/` di Chrome, izinkan mikrofon, tekan orb, ucapkan *"berapa jumlah berkas python di proyek ini"*. Jawaban harus muncul di aliran percakapan dan terdengar. Tata letak boleh berubah; alur kerjanya tidak boleh.

- [ ] **Step 6: Commit**

```bash
git add lyra/ear_page.html
git commit -m "feat: rangka dashboard tiga kolom"
```

---

## Task 4: `lyra/sistem.py` — baca metrik mesin

**Files:**
- Create: `lyra/sistem.py`
- Create: `tests/test_sistem.py`
- Modify: `requirements.txt` (kalau ada; kalau tidak, catat di README/CLAUDE.md bahwa `psutil` dibutuhkan)

**Interfaces:**
- Consumes: tidak ada
- Produces:
  - `@dataclass Metrik(cpu: float | None, ram_persen: float | None, ram_pakai_gb: float | None, ram_total_gb: float | None, gpu: float | None, baterai: int | None)`
  - `def urai_gpu(keluaran: str) -> float | None`
  - `def persen(nilai: float | None) -> str`
  - `def baca_metrik(gpu: float | None = None) -> Metrik`
  - `def baca_gpu() -> float | None`

- [ ] **Step 1: Pasang psutil**

Run: `.\.venv\Scripts\python.exe -m pip install psutil`
Expected: `Successfully installed psutil-...`

- [ ] **Step 2: Tulis tes yang gagal**

```python
# tests/test_sistem.py
"""Tes pembacaan metrik mesin.

Semua fungsi yang diuji di sini murni — pembacaan psutil dan PowerShell
dipisah ke ujung supaya tesnya tidak bergantung pada keadaan mesin yang
menjalankannya.
"""
from lyra import sistem


def test_persen_membulatkan_ke_bilangan_bulat():
    assert sistem.persen(32.4) == "32%"
    assert sistem.persen(61.7) == "62%"


def test_persen_menampilkan_garis_saat_tidak_diketahui():
    """Nol adalah angka; garis adalah ketidaktahuan. Membedakannya penting
    karena seluruh dashboard ini tentang tidak menampilkan angka palsu."""
    assert sistem.persen(None) == "—"
    assert sistem.persen(0) == "0%"


def test_urai_gpu_menjumlahkan_semua_engine():
    keluaran = "12.5\n0.0\n3.25\n"
    assert sistem.urai_gpu(keluaran) == 15.75


def test_urai_gpu_membatasi_di_seratus():
    """Penjumlahan lintas engine bisa melewati 100% karena satu pekerjaan
    tercatat di beberapa engine sekaligus."""
    assert sistem.urai_gpu("80\n50\n") == 100.0


def test_urai_gpu_kosong_berarti_tidak_diketahui():
    assert sistem.urai_gpu("") is None
    assert sistem.urai_gpu("   \n\n") is None


def test_urai_gpu_mengabaikan_baris_bukan_angka():
    """Get-Counter kadang menyisipkan baris judul atau peringatan."""
    assert sistem.urai_gpu("Utilization\n12.5\n") == 12.5


def test_metrik_menerima_gpu_dari_luar():
    """GPU dibaca di irama berbeda (10 detik) dari metrik lain (2 detik),
    jadi nilainya disuntikkan, bukan dibaca ulang di sini."""
    m = sistem.baca_metrik(gpu=42.0)
    assert m.gpu == 42.0
    assert m.cpu is not None
    assert m.ram_total_gb > 0
```

- [ ] **Step 3: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_sistem.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'lyra.sistem'`

- [ ] **Step 4: Tulis modulnya**

```python
# lyra/sistem.py
"""Membaca metrik mesin untuk panel Status Sistem.

Baris TEMP di mockup tidak dibuat: mesin sasaran tidak punya sensor suhu yang
terbaca (`MSAcpi_ThermalZoneTemperature` tidak tersedia), dan satu-satunya
jalan adalah memasang LibreHardwareMonitor sebagai aplikasi terpisah yang
harus ikut menyala. Slot keempat diisi baterai — terbaca, berubah sepanjang
hari, dan psutil menyediakannya tanpa proses tambahan.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass

import psutil

# Sekali baca menjumlahkan ratusan engine dan butuh spawn PowerShell ~0,5
# detik. Kalau ikut irama metrik lain, ia sendiri yang membebani CPU yang
# sedang diukurnya — karena itu dibaca terpisah, jauh lebih jarang.
_PERINTAH_GPU = (
    "(Get-Counter '\\GPU Engine(*)\\Utilization Percentage'"
    " -ErrorAction Stop).CounterSamples"
    " | ForEach-Object { $_.CookedValue }"
)


@dataclass
class Metrik:
    cpu: float | None
    ram_persen: float | None
    ram_pakai_gb: float | None
    ram_total_gb: float | None
    gpu: float | None
    baterai: int | None


def persen(nilai: float | None) -> str:
    """Angka jadi teks. None jadi garis, BUKAN nol — nol adalah pengukuran,
    garis adalah ketidaktahuan."""
    if nilai is None:
        return "—"
    return f"{round(nilai)}%"


def urai_gpu(keluaran: str) -> float | None:
    """Jumlahkan pemakaian semua engine GPU dari keluaran Get-Counter.

    Satu pekerjaan bisa tercatat di beberapa engine sekaligus, jadi jumlahnya
    dibatasi 100.
    """
    total = 0.0
    ada = False
    for baris in keluaran.splitlines():
        baris = baris.strip()
        if not baris:
            continue
        try:
            total += float(baris)
            ada = True
        except ValueError:
            continue          # baris judul atau peringatan
    if not ada:
        return None
    return min(total, 100.0)


def baca_gpu() -> float | None:
    """Baca pemakaian GPU lewat performance counter Windows.

    Tidak ada NVIDIA di mesin sasaran (kartunya AMD terintegrasi), jadi
    nvidia-smi bukan pilihan. Counter Windows bekerja untuk GPU apa pun.
    Kegagalan mengembalikan None, dan panel menampilkan garis.
    """
    try:
        hasil = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-Command", _PERINTAH_GPU],
            capture_output=True, text=True, timeout=8,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if hasil.returncode != 0:
        return None
    return urai_gpu(hasil.stdout)


def baca_metrik(gpu: float | None = None) -> Metrik:
    """Baca metrik murah. GPU disuntikkan dari luar karena iramanya berbeda."""
    ram = psutil.virtual_memory()
    baterai = psutil.sensors_battery()
    return Metrik(
        cpu=psutil.cpu_percent(),
        ram_persen=ram.percent,
        ram_pakai_gb=round((ram.total - ram.available) / 1024 ** 3, 1),
        ram_total_gb=round(ram.total / 1024 ** 3, 1),
        gpu=gpu,
        baterai=round(baterai.percent) if baterai else None,
    )
```

- [ ] **Step 5: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_sistem.py -v`
Expected: 7 passed

- [ ] **Step 6: Buktikan pembacaan sungguhannya masuk akal**

Run:
```powershell
.\.venv\Scripts\python.exe -c "from lyra import sistem; print(sistem.baca_metrik(sistem.baca_gpu()))"
```
Expected: nilai CPU/RAM/baterai yang wajar dan GPU bukan None (di mesin ini counter-nya terbaca)

- [ ] **Step 7: Commit**

```bash
git add lyra/sistem.py tests/test_sistem.py
git commit -m "feat: baca metrik CPU, RAM, GPU, baterai"
```

---

## Task 5: Kirim metrik ke halaman

**Files:**
- Modify: `lyra/ui.py` — tambah `set_sistem()`
- Modify: `lyra/main.py` — tugas asyncio pengumpul metrik
- Modify: `tests/test_ui.py` — tes `set_sistem()`

**Interfaces:**
- Consumes: `sistem.Metrik`, `sistem.baca_metrik`, `sistem.baca_gpu` (Task 4)
- Produces: pesan WebSocket `{"sistem": {"cpu": str, "ram": str, "ram_teks": str, "gpu": str, "baterai": str, "cpu_nilai": float|None, "ram_nilai": float|None, "gpu_nilai": float|None, "baterai_nilai": float|None}}`

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_ui.py`:

```python
def test_set_sistem_mengirim_teks_dan_nilai():
    """Halaman butuh dua-duanya: teks untuk dibaca, angka untuk panjang bar."""
    from lyra.sistem import Metrik
    telinga = TelingaPalsu()
    t = Tampilan(telinga)

    asyncio.run(t.set_sistem(Metrik(
        cpu=32.4, ram_persen=61.0, ram_pakai_gb=7.5, ram_total_gb=12.0,
        gpu=None, baterai=98)))

    kirim = telinga.terkirim[-1]["sistem"]
    assert kirim["cpu"] == "32%"
    assert kirim["gpu"] == "—"
    assert kirim["gpu_nilai"] is None
    assert kirim["ram_teks"] == "7.5 / 12.0 GB"
    assert kirim["cpu_nilai"] == 32.4
```

`TelingaPalsu` sudah ada di `tests/test_ui.py:7` — pakai itu, jangan membuat yang baru.

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py::test_set_sistem_mengirim_teks_dan_nilai -v`
Expected: FAIL — `AttributeError: 'Tampilan' object has no attribute 'set_sistem'`

- [ ] **Step 3: Tambah `set_sistem` ke `lyra/ui.py`**

Sisipkan setelah `set_tugas()`:

```python
    async def set_sistem(self, m) -> None:
        """Kirim metrik mesin ke halaman.

        Teks dan angka dikirim berpasangan: teks untuk dibaca manusia, angka
        untuk panjang bar. Angka None berarti pembacaan gagal — halaman
        menggambar bar kosong, bukan bar nol.
        """
        await self.telinga.kirim({"sistem": {
            "cpu": sistem.persen(m.cpu),
            "ram": sistem.persen(m.ram_persen),
            "ram_teks": (f"{m.ram_pakai_gb} / {m.ram_total_gb} GB"
                         if m.ram_total_gb else "—"),
            "gpu": sistem.persen(m.gpu),
            "baterai": sistem.persen(m.baterai),
            "cpu_nilai": m.cpu,
            "ram_nilai": m.ram_persen,
            "gpu_nilai": m.gpu,
            "baterai_nilai": m.baterai,
        }})
```

Tambahkan `from lyra import sistem` di bagian impor `lyra/ui.py`.

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: semua lulus, termasuk yang baru

- [ ] **Step 5: Tambah loop pengumpul di `lyra/main.py`**

Sisipkan sebelum `penyapa = asyncio.create_task(sapa_halaman())` (baris 187):

```python
    async def kumpulkan_metrik():
        """Baca metrik mesin dan kirim ke halaman.

        Dua irama berbeda dengan sengaja: metrik murah tiap 2 detik, GPU tiap
        10 detik karena sekali baca butuh spawn PowerShell ~0,5 detik. Satu
        irama untuk keduanya berarti LYRA membebani CPU yang sedang diukurnya.

        Kegagalan apa pun tidak boleh menjatuhkan LYRA — panel metrik adalah
        keterangan, bukan alat kerja.
        """
        gpu = None
        putaran = 0
        while True:
            try:
                if putaran % 5 == 0:
                    gpu = await asyncio.to_thread(sistem.baca_gpu)
                await tampilan.set_sistem(sistem.baca_metrik(gpu))
            except Exception:
                pass
            putaran += 1
            await asyncio.sleep(2)

    pengumpul = asyncio.create_task(kumpulkan_metrik())
```

Tambahkan `from lyra import sistem` di impor `lyra/main.py`, dan `pengumpul.cancel()` di blok `finally` (baris 202–206) tepat sebelum `penyapa.cancel()`.

- [ ] **Step 6: Seluruh tes lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: 131+ passed

- [ ] **Step 7: Commit**

```bash
git add lyra/ui.py lyra/main.py tests/test_ui.py
git commit -m "feat: kirim metrik mesin ke halaman tiap dua detik"
```

---

## Task 6: Panel Status Sistem

**Files:**
- Modify: `lyra/ear_page.html` — CSS panel, isi `#panelSistem`, `gambarSistem()`, cabang `d.sistem` di `ws.onmessage`

**Interfaces:**
- Consumes: pesan `{"sistem": {...}}` (Task 5)
- Produces: `gambarSistem(s)`

- [ ] **Step 1: Tambah CSS**

```css
  /* ---------- panel status sistem ---------- */
  .metrik { display: flex; align-items: center; gap: 12px; margin-bottom: 13px; }
  .metrik-nama {
    font-size: 10px; letter-spacing: .16em; text-transform: uppercase;
    color: var(--redup); width: 58px; flex: none;
  }
  .metrik-jalur {
    flex: 1; height: 3px; background: var(--tepi); border-radius: 2px;
    overflow: hidden;
  }
  .metrik-isi {
    height: 100%; width: 0; background: var(--cyan); border-radius: 2px;
    transition: width .4s ease;
  }
  .metrik-angka {
    font-family: var(--mono); font-size: 12px; color: var(--tulang);
    width: 42px; text-align: right; flex: none;
  }
  .metrik-ket { font-size: 9px; color: var(--samar); margin: -8px 0 12px 70px; }
```

- [ ] **Step 2: Isi `#panelSistem`**

```html
  <div class="kartu-panel" id="panelSistem" hidden>
    <div class="kartu-judul"><span>Status Sistem</span></div>
    <div class="metrik">
      <span class="metrik-nama">CPU</span>
      <span class="metrik-jalur"><i class="metrik-isi" id="barCpu"></i></span>
      <span class="metrik-angka" id="angkaCpu">—</span>
    </div>
    <div class="metrik">
      <span class="metrik-nama">RAM</span>
      <span class="metrik-jalur"><i class="metrik-isi" id="barRam"></i></span>
      <span class="metrik-angka" id="angkaRam">—</span>
    </div>
    <div class="metrik-ket" id="ketRam"></div>
    <div class="metrik">
      <span class="metrik-nama">GPU</span>
      <span class="metrik-jalur"><i class="metrik-isi" id="barGpu"></i></span>
      <span class="metrik-angka" id="angkaGpu">—</span>
    </div>
    <div class="metrik">
      <span class="metrik-nama">Baterai</span>
      <span class="metrik-jalur"><i class="metrik-isi" id="barBat"></i></span>
      <span class="metrik-angka" id="angkaBat">—</span>
    </div>
  </div>
```

- [ ] **Step 3: Tambah `gambarSistem()` di skrip pertama**

```javascript
  /* Menyentuh node teks yang sudah ada, tidak membangun ulang HTML kartu.
     Kartu yang dibangun ulang tiap 2 detik membuat teksnya tidak bisa
     diseleksi dan memaksa layout ulang terus-menerus. */
  function gambarSistem(s) {
    const panel = document.getElementById('panelSistem');
    panel.hidden = false;
    const isi = (bar, angka, teks, nilai) => {
      document.getElementById(angka).textContent = teks;
      /* Nilai null berarti pembacaan gagal: bar dikosongkan, bukan
         digambar nol — dua hal yang berbeda. */
      document.getElementById(bar).style.width =
        (nilai === null || nilai === undefined) ? '0%' : nilai + '%';
    };
    isi('barCpu', 'angkaCpu', s.cpu, s.cpu_nilai);
    isi('barRam', 'angkaRam', s.ram, s.ram_nilai);
    isi('barGpu', 'angkaGpu', s.gpu, s.gpu_nilai);
    isi('barBat', 'angkaBat', s.baterai, s.baterai_nilai);
    document.getElementById('ketRam').textContent = s.ram_teks;
  }
```

- [ ] **Step 4: Sambungkan ke `ws.onmessage`**

Tambahkan setelah baris `if (d.tugas !== undefined) gambarTugas(d.tugas);`:

```javascript
      if (d.sistem) gambarSistem(d.sistem);
```

- [ ] **Step 5: Periksa panelnya terisi angka nyata**

Jalankan LYRA, tunggu 12 detik supaya GPU sempat terbaca, lalu:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "JSON.stringify(['angkaCpu','angkaRam','angkaGpu','angkaBat'].map(i=>document.getElementById(i).textContent))" hasil_sistem.png
```
Expected: empat nilai persen sungguhan, mis. `["12%","61%","8%","98%"]` — bukan `["—","—","—","—"]`

- [ ] **Step 6: Bandingkan gambarnya dengan mockup**

Buka `hasil_sistem.png` dan `refrensi_desain/refrensi2.png` berdampingan. Panel kiri atas harus sepadan: empat baris, nama di kiri, bar cyan tipis di tengah, angka putih rata kanan.

- [ ] **Step 7: Commit**

```bash
git add lyra/ear_page.html
git commit -m "feat: panel Status Sistem dengan metrik nyata"
```

---

## Task 7: `lyra/kejadian.py` — catatan kejadian sesi

**Files:**
- Create: `lyra/kejadian.py`
- Create: `tests/test_kejadian.py`

**Interfaces:**
- Consumes: tidak ada
- Produces:
  - `@dataclass Kejadian(waktu: datetime, tingkat: str, teks: str)`
  - `class Catatan` dengan `tambah(tingkat: str, teks: str, waktu: datetime | None = None) -> None`, `semua() -> list[Kejadian]`, `notifikasi() -> list[Kejadian]`, `belum_dibaca: int`, `tandai_dibaca() -> None`
  - `TINGKAT = ("info", "sukses", "peringatan")`

- [ ] **Step 1: Tulis tes yang gagal**

```python
# tests/test_kejadian.py
"""Tes catatan kejadian sesi.

Waktu selalu disuntikkan, tidak pernah datetime.now() di dalam modul —
supaya urutan dan tampilannya bisa diuji tanpa hasilnya berubah dari detik
ke detik.
"""
from datetime import datetime

import pytest

from lyra.kejadian import Catatan, Kejadian


def w(menit):
    return datetime(2026, 9, 7, 13, menit)


def test_terbaru_di_atas():
    c = Catatan()
    c.tambah("info", "pertama", w(10))
    c.tambah("info", "kedua", w(20))
    assert [k.teks for k in c.semua()] == ["kedua", "pertama"]


def test_batas_jumlah_membuang_yang_terlama():
    """Ini catatan sesi, bukan arsip — daftarnya tidak boleh tumbuh
    tanpa batas selama LYRA menyala berjam-jam."""
    c = Catatan(batas=3)
    for i in range(5):
        c.tambah("info", f"ke-{i}", w(i))
    assert [k.teks for k in c.semua()] == ["ke-4", "ke-3", "ke-2"]


def test_notifikasi_hanya_yang_layak_diperhatikan():
    """Aktivitas Terakhir menampilkan semuanya; Notifikasi hanya yang
    butuh perhatian. Dua tapisan dari daftar yang sama."""
    c = Catatan()
    c.tambah("info", "perintah didengar", w(1))
    c.tambah("sukses", "tugas selesai", w(2))
    c.tambah("peringatan", "izin ditolak", w(3))
    assert [k.teks for k in c.notifikasi()] == ["izin ditolak", "tugas selesai"]


def test_belum_dibaca_bertambah_hanya_untuk_notifikasi():
    c = Catatan()
    c.tambah("info", "perintah didengar", w(1))
    assert c.belum_dibaca == 0
    c.tambah("peringatan", "izin ditolak", w(2))
    assert c.belum_dibaca == 1


def test_tandai_dibaca_mengosongkan_hitungan():
    c = Catatan()
    c.tambah("peringatan", "izin ditolak", w(1))
    c.tandai_dibaca()
    assert c.belum_dibaca == 0


def test_tingkat_tak_dikenal_ditolak():
    """Salah ketik tingkat harus berisik, bukan diam-diam jadi kejadian
    yang tidak pernah muncul di panel mana pun."""
    c = Catatan()
    with pytest.raises(ValueError):
        c.tambah("gawat", "sesuatu", w(1))
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_kejadian.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'lyra.kejadian'`

- [ ] **Step 3: Tulis modulnya**

```python
# lyra/kejadian.py
"""Catatan kejadian LYRA selama satu sesi.

Panel "Aktivitas Terakhir" dan "Notifikasi" di mockup adalah dua tapisan dari
daftar yang sama, bukan dua sumber data.

Tidak disimpan ke berkas dengan sengaja: ini aktivitas sesi, hilang saat LYRA
mati, dan itu benar. Menyimpannya berarti berkas baru, rotasi, dan pertanyaan
retensi — semuanya untuk data yang tidak berguna besok pagi.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime

TINGKAT = ("info", "sukses", "peringatan")

# Hanya dua ini yang naik ke panel Notifikasi. "info" adalah denyut biasa
# LYRA — perintah didengar, jawaban selesai — dan tidak butuh perhatian.
_PENTING = ("sukses", "peringatan")


@dataclass
class Kejadian:
    waktu: datetime
    tingkat: str
    teks: str


class Catatan:
    def __init__(self, batas: int = 50):
        self._isi: deque[Kejadian] = deque(maxlen=batas)
        self.belum_dibaca = 0

    def tambah(self, tingkat: str, teks: str,
               waktu: datetime | None = None) -> None:
        if tingkat not in TINGKAT:
            raise ValueError(f"tingkat tak dikenal: {tingkat!r}")
        self._isi.append(Kejadian(waktu or datetime.now(), tingkat, teks))
        if tingkat in _PENTING:
            self.belum_dibaca += 1

    def semua(self) -> list[Kejadian]:
        """Terbaru di atas — arah baca panel."""
        return list(reversed(self._isi))

    def notifikasi(self) -> list[Kejadian]:
        return [k for k in self.semua() if k.tingkat in _PENTING]

    def tandai_dibaca(self) -> None:
        self.belum_dibaca = 0
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_kejadian.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add lyra/kejadian.py tests/test_kejadian.py
git commit -m "feat: catatan kejadian sesi untuk aktivitas dan notifikasi"
```

---

## Task 8: Panel Aktivitas Terakhir & Notifikasi

**Files:**
- Modify: `lyra/ui.py` — `set_kejadian()`
- Modify: `lyra/main.py` — buat `Catatan`, catat di titik-titik alur
- Modify: `lyra/ear_page.html` — dua panel + `gambarKejadian()`
- Modify: `tests/test_ui.py`

**Interfaces:**
- Consumes: `kejadian.Catatan` (Task 7)
- Produces: pesan `{"kejadian": [{"jam": "13:42", "tingkat": "info", "teks": "..."}], "notifikasi": [...], "belum_dibaca": 0}`

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_ui.py`:

```python
def test_set_kejadian_mengirim_dua_tapisan_dan_hitungan():
    from datetime import datetime
    from lyra.kejadian import Catatan
    telinga = TelingaPalsu()
    t = Tampilan(telinga)
    c = Catatan()
    c.tambah("info", "perintah didengar", datetime(2026, 9, 7, 13, 42))
    c.tambah("peringatan", "izin ditolak", datetime(2026, 9, 7, 13, 49))

    asyncio.run(t.set_kejadian(c))

    kirim = telinga.terkirim[-1]
    assert kirim["belum_dibaca"] == 1
    assert kirim["kejadian"][0] == {
        "jam": "13:49", "tingkat": "peringatan", "teks": "izin ditolak"}
    assert len(kirim["kejadian"]) == 2
    assert len(kirim["notifikasi"]) == 1
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py::test_set_kejadian_mengirim_dua_tapisan_dan_hitungan -v`
Expected: FAIL — `AttributeError: 'Tampilan' object has no attribute 'set_kejadian'`

- [ ] **Step 3: Tambah `set_kejadian` ke `lyra/ui.py`**

```python
    async def set_kejadian(self, catatan) -> None:
        """Kirim kedua tapisan sekaligus.

        Dikirim bersama, bukan dua pesan terpisah, supaya kedua panel tidak
        pernah menampilkan keadaan yang berbeda satu sama lain.
        """
        def polos(daftar):
            return [{"jam": k.waktu.strftime("%H:%M"),
                     "tingkat": k.tingkat,
                     "teks": k.teks} for k in daftar]

        await self.telinga.kirim({
            "kejadian": polos(catatan.semua()),
            "notifikasi": polos(catatan.notifikasi()),
            "belum_dibaca": catatan.belum_dibaca,
        })
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: semua lulus

- [ ] **Step 5: Lengkapi `TampilanPalsu` di `tests/test_alur.py`**

`satu_putaran` akan mulai memanggil `set_kejadian`. `TampilanPalsu`
(`tests/test_alur.py:43`) belum punya metode itu, dan tanpa ini seluruh tes
alur yang sudah ada akan gagal dengan `AttributeError`. Tambahkan ke kelas
itu — `self.kejadian = []` di `__init__`, lalu:

```python
    async def set_kejadian(self, catatan): self.kejadian.append(catatan)
    async def set_sistem(self, m): pass
```

- [ ] **Step 6: Catat kejadian di `lyra/main.py`**

Buat `catatan = kejadian.Catatan()` di `jalankan()` sebelum loop perintah, dan
teruskan ke `satu_putaran(...)`.

**Parameternya WAJIB punya nilai bawaan.** `satu_putaran` sekarang dipanggil
dengan lima argumen oleh setiap tes di `tests/test_alur.py`; menambah
parameter wajib akan memecahkan semuanya sekaligus, dan batasan global
melarang itu. Ubah tanda tangannya jadi:

```python
async def satu_putaran(otak, tampilan, konfig, ucap, teks: str,
                       catatan=None) -> None:
```

lalu di baris pertama badannya:

```python
    # Pemanggil lama (dan tes) tidak menyertakan catatan. Catatan sekali pakai
    # membuat pencatatan di bawah tidak perlu dibungkus pemeriksaan None.
    catatan = catatan or kejadian.Catatan()
```

Titik pencatatannya:

```python
    # di satu_putaran, setelah _catat(f"DENGAR: {teks}")
    catatan.tambah("info", f"Perintah: {ui.potong(teks, 60)}")
    await tampilan.set_kejadian(catatan)

    # di cabang asyncio.TimeoutError
    catatan.tambah("peringatan", "Perintah dihentikan: terlalu lama")
    await tampilan.set_kejadian(catatan)

    # di cabang Exception
    catatan.tambah("peringatan", f"Gagal: {type(e).__name__}")
    await tampilan.set_kejadian(catatan)

    # setelah await tampilan.set_jawaban(hasil.ringkasan)
    catatan.tambah("sukses", ui.potong(hasil.ringkasan, 60))
    await tampilan.set_kejadian(catatan)
```

Tambahkan `from lyra import kejadian` ke impor `lyra/main.py`.

- [ ] **Step 7: Tambah CSS dan kedua panel**

```css
  .kejadian { display: flex; gap: 10px; align-items: baseline; margin-bottom: 11px; }
  .kejadian-titik {
    width: 6px; height: 6px; border-radius: 50%; flex: none;
    transform: translateY(-1px);
  }
  .t-info      { background: var(--biru); }
  .t-sukses    { background: var(--hijau); }
  .t-peringatan{ background: var(--kuning); }
  .kejadian-jam {
    font-family: var(--mono); font-size: 10px; color: var(--samar);
    width: 34px; flex: none;
  }
  .kejadian-teks { font-size: 12px; color: var(--redup); line-height: 1.4; }
  .lencana {
    font-size: 9px; color: var(--samar); letter-spacing: .1em;
  }
```

```html
  <div class="kartu-panel" id="panelAktivitas" hidden>
    <div class="kartu-judul"><span>Aktivitas Terakhir</span></div>
    <div id="daftarAktivitas"></div>
  </div>
```

```html
  <div class="kartu-panel" id="panelNotifikasi" hidden>
    <div class="kartu-judul"><span>Notifikasi</span></div>
    <div id="daftarNotifikasi"></div>
    <div class="lencana" id="belumDibaca"></div>
  </div>
```

- [ ] **Step 8: Tambah `gambarKejadian()` dan sambungkan**

```javascript
  function barisKejadian(k) {
    const b = document.createElement('div');
    b.className = 'kejadian';
    const titik = document.createElement('span');
    titik.className = 'kejadian-titik t-' + k.tingkat;
    const jam = document.createElement('span');
    jam.className = 'kejadian-jam';
    jam.textContent = k.jam;
    const teks = document.createElement('span');
    teks.className = 'kejadian-teks';
    teks.textContent = k.teks;          /* textContent, bukan innerHTML —
                                           isinya berasal dari perintah
                                           pengguna dan jawaban model */
    b.append(titik, jam, teks);
    return b;
  }

  function gambarKejadian(d) {
    const pasang = (wadah, panel, daftar) => {
      const el = document.getElementById(wadah);
      el.replaceChildren(...daftar.map(barisKejadian));
      document.getElementById(panel).hidden = daftar.length === 0;
    };
    pasang('daftarAktivitas', 'panelAktivitas', d.kejadian);
    pasang('daftarNotifikasi', 'panelNotifikasi', d.notifikasi);
    document.getElementById('belumDibaca').textContent =
      d.belum_dibaca > 0 ? d.belum_dibaca + ' belum dibaca' : '';
  }
```

Sambungkan di `ws.onmessage`:
```javascript
      if (d.kejadian) gambarKejadian(d);
```

- [ ] **Step 9: Uji dengan perintah sungguhan**

Jalankan LYRA, ucapkan satu perintah, lalu:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "document.querySelectorAll('#daftarAktivitas .kejadian').length"
```
Expected: minimal `2` (perintah didengar + hasil)

- [ ] **Step 10: Seluruh tes lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: semua lulus

- [ ] **Step 11: Commit**

```bash
git add lyra/ui.py lyra/main.py lyra/ear_page.html tests/test_ui.py
git commit -m "feat: panel Aktivitas Terakhir dan Notifikasi"
```

---

## Task 9: `lyra/agenda.py` — baca agenda dari vault

**Files:**
- Create: `lyra/agenda.py`
- Create: `tests/test_agenda.py`

**Interfaces:**
- Consumes: tidak ada
- Produces:
  - `@dataclass Agenda(mulai: datetime, kategori: str | None, durasi_menit: int | None, judul: str, tempat: str | None)`
  - `def path_berkas_agenda(vault: Path) -> Path`
  - `def urai(isi: str) -> list[Agenda]`
  - `def baca_agenda(vault: Path | None) -> list[Agenda]`
  - `def berikutnya(daftar: list[Agenda], sekarang: datetime) -> Agenda | None`

Format satu baris (ditetapkan di spec 4.3):
```
- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet
```

- [ ] **Step 1: Tulis tes yang gagal**

```python
# tests/test_agenda.py
"""Tes pembacaan agenda dari vault Obsidian.

Kembaran test_tugas.py — `sekarang` selalu parameter, tidak pernah
datetime.now() di dalam modul, supaya hasilnya tidak berubah dari hari ke
hari.
"""
from datetime import datetime
from pathlib import Path

from lyra import agenda


def test_path_agenda_satu_berkas_di_akar_vault():
    """Satu sumber kebenaran untuk lokasi berkas agenda — jangan menyusun
    path ini di tempat lain."""
    assert agenda.path_berkas_agenda(Path("C:/vault")) == \
        Path("C:/vault/Agenda.md")


def test_urai_baris_lengkap():
    baris = "- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet"
    (a,) = agenda.urai(baris)
    assert a.mulai == datetime(2026, 9, 8, 14, 30)
    assert a.kategori == "meeting"
    assert a.durasi_menit == 35
    assert a.judul == "Meeting dengan Client"
    assert a.tempat == "Google Meet"


def test_urai_tanpa_kurung_dan_tanpa_tempat():
    (a,) = agenda.urai("- 2026-09-08 09:00 Standup harian")
    assert a.judul == "Standup harian"
    assert a.kategori is None
    assert a.durasi_menit is None
    assert a.tempat is None


def test_urai_mengabaikan_baris_bukan_agenda():
    """Berkas vault boleh berisi judul dan catatan; hanya baris yang cocok
    pola yang diambil."""
    isi = "# Agenda\n\nCatatan bebas\n- 2026-09-08 09:00 Standup\n"
    assert len(agenda.urai(isi)) == 1


def test_urai_menolak_tanggal_tak_masuk_akal():
    """Baris rusak dilewati diam-diam, bukan meledakkan pembacaan seluruh
    berkas."""
    assert agenda.urai("- 2026-13-45 99:99 Rusak") == []


def test_hasil_terurut_menurut_waktu():
    isi = ("- 2026-09-09 08:00 Nanti\n"
           "- 2026-09-08 09:00 Duluan\n")
    assert [a.judul for a in agenda.urai(isi)] == ["Duluan", "Nanti"]


def test_berikutnya_melewati_yang_sudah_lewat():
    isi = ("- 2026-09-08 09:00 Sudah lewat\n"
           "- 2026-09-08 14:30 Yang berikutnya\n")
    daftar = agenda.urai(isi)
    a = agenda.berikutnya(daftar, datetime(2026, 9, 8, 13, 55))
    assert a.judul == "Yang berikutnya"


def test_berikutnya_kosong_kalau_semua_sudah_lewat():
    daftar = agenda.urai("- 2026-09-08 09:00 Sudah lewat")
    assert agenda.berikutnya(daftar, datetime(2026, 9, 8, 13, 0)) is None


def test_baca_agenda_tanpa_vault_bukan_error():
    """Fitur mati dan berkas belum ada dua-duanya bukan error — sama seperti
    tugas.baca_tugas."""
    assert agenda.baca_agenda(None) == []
    assert agenda.baca_agenda(Path("C:/vault-yang-tidak-ada")) == []
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agenda.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'lyra.agenda'`

- [ ] **Step 3: Tulis modulnya**

```python
# lyra/agenda.py
"""Membaca daftar agenda dari vault Obsidian.

Kembaran tugas.py. Berkasnya ditulis catat.py lewat perintah suara — modul
ini murni membaca dan mengurai.

Berbeda dari Tugas yang terikat project (`<vault>/Tugas/<project>.md`),
agenda milik pengguna, bukan milik project: satu berkas `<vault>/Agenda.md`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# "- 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet"
#            tanggal  jam   kurung opsional   judul       tempat opsional
_BARIS = re.compile(
    r"^-\s+(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*"
    r"(?:\(([^)]*)\)\s*)?"
    r"(.+)$"
)
# Isi kurung: "meeting" atau "meeting, 35m" atau "35m".
_KURUNG = re.compile(r"^\s*([a-z]+)?\s*(?:,\s*)?(?:(\d+)m)?\s*$", re.IGNORECASE)


@dataclass
class Agenda:
    mulai: datetime
    kategori: str | None
    durasi_menit: int | None
    judul: str
    tempat: str | None


def path_berkas_agenda(vault: Path) -> Path:
    """Satu sumber kebenaran untuk lokasi berkas agenda.

    Dipakai ulang catat.py — jangan menyusun path ini di tempat lain.
    """
    return Path(vault) / "Agenda.md"


def urai(isi: str) -> list[Agenda]:
    """Ubah isi markdown jadi daftar Agenda, terurut menurut waktu.

    Baris yang tidak cocok atau tanggalnya tidak masuk akal dilewati diam-diam
    — berkas vault boleh berisi judul dan catatan bebas, dan satu baris rusak
    tidak boleh meledakkan pembacaan seluruh berkas.
    """
    hasil: list[Agenda] = []
    for baris in isi.splitlines():
        cocok = _BARIS.match(baris.strip())
        if not cocok:
            continue
        tanggal, jam, kurung, sisa = cocok.groups()
        try:
            mulai = datetime.strptime(f"{tanggal} {jam}", "%Y-%m-%d %H:%M")
        except ValueError:
            continue

        kategori = durasi = None
        if kurung is not None:
            k = _KURUNG.match(kurung)
            if k:
                kategori = k.group(1).lower() if k.group(1) else None
                durasi = int(k.group(2)) if k.group(2) else None

        judul, tempat = sisa.strip(), None
        for pemisah in ("—", " - "):
            if pemisah in judul:
                judul, tempat = judul.split(pemisah, 1)
                judul, tempat = judul.strip(), tempat.strip()
                break

        hasil.append(Agenda(mulai, kategori, durasi, judul, tempat))
    return sorted(hasil, key=lambda a: a.mulai)


def baca_agenda(vault: Path | None) -> list[Agenda]:
    """Kosong kalau fitur mati atau berkasnya belum ada — dua-duanya bukan
    error."""
    if vault is None:
        return []
    berkas = path_berkas_agenda(vault)
    if not berkas.is_file():
        return []
    return urai(berkas.read_text(encoding="utf-8"))


def berikutnya(daftar: list[Agenda], sekarang: datetime) -> Agenda | None:
    """Agenda terdekat yang belum lewat."""
    for a in daftar:
        if a.mulai > sekarang:
            return a
    return None
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agenda.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add lyra/agenda.py tests/test_agenda.py
git commit -m "feat: baca agenda dari vault Obsidian"
```

---

## Task 10: Panel Agenda Berikutnya + hitung mundur

**Files:**
- Modify: `lyra/ui.py` — `set_agenda()`
- Modify: `lyra/main.py` — segarkan agenda bersama tugas
- Modify: `lyra/ear_page.html` — panel + hitung mundur
- Modify: `tests/test_ui.py`

**Interfaces:**
- Consumes: `agenda.baca_agenda`, `agenda.berikutnya` (Task 9)
- Produces: pesan `{"agenda": {"judul": str, "tempat": str|None, "kategori": str|None, "jam": "14:30", "mulai_iso": "2026-09-08T14:30:00"} | None}`

- [ ] **Step 1: Tulis tes yang gagal**

```python
def test_set_agenda_mengirim_iso_untuk_hitung_mundur():
    """Hitung mundur berjalan di halaman dengan satu timer 1 detik.
    Mengirim sisa detik dari Python berarti satu pesan WebSocket tiap
    detik untuk mengubah tiga angka."""
    from datetime import datetime
    from lyra.agenda import Agenda
    telinga = TelingaPalsu()
    t = Tampilan(telinga)

    asyncio.run(t.set_agenda(Agenda(
        mulai=datetime(2026, 9, 8, 14, 30), kategori="meeting",
        durasi_menit=35, judul="Meeting dengan Client", tempat="Google Meet")))

    a = telinga.terkirim[-1]["agenda"]
    assert a["jam"] == "14:30"
    assert a["mulai_iso"] == "2026-09-08T14:30:00"
    assert a["kategori"] == "meeting"


def test_set_agenda_kosong_mengirim_none():
    telinga = TelingaPalsu()
    asyncio.run(Tampilan(telinga).set_agenda(None))
    assert telinga.terkirim[-1] == {"agenda": None}
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -k agenda -v`
Expected: FAIL — `AttributeError: 'Tampilan' object has no attribute 'set_agenda'`

- [ ] **Step 3: Tambah `set_agenda` ke `lyra/ui.py`**

```python
    async def set_agenda(self, a) -> None:
        """Kirim agenda terdekat, atau None kalau tidak ada.

        Waktu mulai dikirim sebagai ISO, bukan sisa detik: hitung mundurnya
        berjalan di halaman. Mengirim sisa detik dari sini berarti satu pesan
        WebSocket tiap detik hanya untuk mengubah tiga angka.
        """
        if a is None:
            await self.telinga.kirim({"agenda": None})
            return
        await self.telinga.kirim({"agenda": {
            "judul": a.judul,
            "tempat": a.tempat,
            "kategori": a.kategori,
            "jam": a.mulai.strftime("%H:%M"),
            "mulai_iso": a.mulai.isoformat(),
        }})
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: semua lulus

- [ ] **Step 5: Segarkan agenda bersama tugas di `lyra/main.py`**

Ganti `_segarkan_tugas` jadi `_segarkan_vault` yang menyegarkan keduanya, dan ganti keempat pemanggilannya (baris 93, 100, 108, 181):

```python
async def _segarkan_vault(tampilan, konfig) -> None:
    """Baca ulang tugas dan agenda dari vault, kirim ke halaman.

    Dipanggil setelah setiap perintah — berhasil, gagal, atau kehabisan waktu
    — supaya panel selalu mencerminkan isi berkas terbaru. Tidak melakukan
    apa-apa kalau vault tidak diatur.
    """
    if konfig.vault is None:
        return
    await tampilan.set_tugas(tugas.baca_tugas(konfig.proyek_aktif, konfig.vault))
    daftar = agenda.baca_agenda(konfig.vault)
    await tampilan.set_agenda(agenda.berikutnya(daftar, datetime.now()))
```

Tambahkan `from datetime import datetime` dan `from lyra import agenda` ke impor.

`_segarkan_vault` sekarang memanggil `set_agenda`, jadi `TampilanPalsu`
(`tests/test_alur.py:43`) butuh metode itu — tanpanya tes alur yang memakai
konfig ber-vault akan gagal `AttributeError`. Tambahkan `self.agenda = []` di
`__init__` dan:

```python
    async def set_agenda(self, a): self.agenda.append(a)
```

- [ ] **Step 6: Tambah CSS dan panel**

```css
  .agenda-judul { font-size: 15px; color: var(--tulang); margin-bottom: 3px; }
  .agenda-tempat { font-size: 11px; color: var(--redup); }
  .agenda-garis {
    border-left: 2px solid var(--cyan); padding-left: 12px; margin-bottom: 16px;
  }
  .chip-kategori {
    font-size: 9px; letter-spacing: .12em; text-transform: uppercase;
    color: var(--ungu); border: 1px solid var(--ungu); border-radius: 3px;
    padding: 2px 7px;
  }
  .mundur {
    display: flex; justify-content: center; gap: 14px;
    border: 1px solid var(--tepi); border-radius: 8px; padding: 10px 0;
  }
  .mundur-blok { text-align: center; }
  .mundur-angka {
    font-family: var(--mono); font-size: 22px; color: var(--tulang);
  }
  .mundur-label {
    font-size: 8px; letter-spacing: .18em; color: var(--samar);
    text-transform: uppercase;
  }
```

```html
  <div class="kartu-panel" id="panelAgenda" hidden>
    <div class="kartu-judul">
      <span>Agenda Berikutnya</span><span id="agendaJam"></span>
    </div>
    <div class="agenda-garis">
      <div class="agenda-judul" id="agendaJudul"></div>
      <div class="agenda-tempat" id="agendaTempat"></div>
    </div>
    <div class="mundur">
      <div class="mundur-blok">
        <div class="mundur-angka" id="mJam">00</div>
        <div class="mundur-label">Jam</div>
      </div>
      <div class="mundur-blok">
        <div class="mundur-angka" id="mMenit">00</div>
        <div class="mundur-label">Menit</div>
      </div>
      <div class="mundur-blok">
        <div class="mundur-angka" id="mDetik">00</div>
        <div class="mundur-label">Detik</div>
      </div>
    </div>
  </div>
```

- [ ] **Step 7: Tambah `gambarAgenda()` dan timer**

```javascript
  let agendaMulai = null;          /* Date agenda terdekat, atau null */

  function gambarAgenda(a) {
    const panel = document.getElementById('panelAgenda');
    if (!a) { panel.hidden = true; agendaMulai = null; return; }
    panel.hidden = false;
    agendaMulai = new Date(a.mulai_iso);
    document.getElementById('agendaJam').textContent = a.jam;
    document.getElementById('agendaJudul').textContent = a.judul;
    document.getElementById('agendaTempat').textContent = a.tempat || '';
    hitungMundur();
  }

  /* Satu timer 1 detik yang hanya menyentuh tiga angka. */
  function hitungMundur() {
    if (!agendaMulai) return;
    let sisa = Math.max(0, Math.floor((agendaMulai - new Date()) / 1000));
    const dua = (n) => String(n).padStart(2, '0');
    document.getElementById('mJam').textContent = dua(Math.floor(sisa / 3600));
    document.getElementById('mMenit').textContent = dua(Math.floor(sisa / 60) % 60);
    document.getElementById('mDetik').textContent = dua(sisa % 60);
  }
  setInterval(hitungMundur, 1000);
```

Sambungkan di `ws.onmessage`:
```javascript
      if (d.agenda !== undefined) gambarAgenda(d.agenda);
```

- [ ] **Step 8: Uji dengan berkas sungguhan**

Buat `C:\Users\ASUS\Documents\LYRA\Agenda.md` berisi satu baris beragenda beberapa jam ke depan, jalankan LYRA, ucapkan satu perintah apa pun (supaya `_segarkan_vault` jalan), lalu:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "JSON.stringify([document.getElementById('agendaJudul').textContent, document.getElementById('mMenit').textContent])"
```
Expected: judul agendanya, dan angka menit yang berkurang tiap detik

- [ ] **Step 9: Seluruh tes lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: semua lulus

- [ ] **Step 10: Commit**

```bash
git add lyra/ui.py lyra/main.py lyra/ear_page.html tests/test_ui.py
git commit -m "feat: panel Agenda Berikutnya dengan hitung mundur"
```

---

## Task 11: `lyra/catat.py` — satu-satunya penulis vault

Inti dari seluruh rencana ini. Claude Code tidak punya tool menulis dan **tidak akan diberi**; yang menulis adalah LYRA sendiri, ke path yang sudah diketahui namanya.

**Files:**
- Create: `lyra/catat.py`
- Create: `tests/test_catat.py`

**Interfaces:**
- Consumes: `tugas.path_berkas_tugas`, `agenda.path_berkas_agenda`
- Produces:
  - `class PathDitolak(Exception)`
  - `def pisahkan(jawaban: str) -> tuple[str, list[tuple[str, str]]]`
  - `def tulis(jenis: str, baris: str, proyek: Path, vault: Path) -> Path`

Format penanda yang diucapkan Claude di akhir jawabannya:
```
[CATAT tugas] - [ ] (tinggi, 2026-09-08) Fix bug login
[CATAT agenda] - 2026-09-08 14:30 (meeting, 35m) Meeting dengan Client — Google Meet
```

- [ ] **Step 1: Tulis tes yang gagal**

```python
# tests/test_catat.py
"""Tes jalur tulis LYRA.

Ini satu-satunya kode di proyek yang menulis ke vault. Claude Code tetap
read-only (TOOL_DIPAKAI = ["Read", "Glob", "Grep"]); yang bisa dilakukan
model cuma MENGUSULKAN baris lewat penanda, dan modul inilah yang memutuskan
apakah baris itu ditulis. Karena itu tes penolakannya sama pentingnya dengan
tes penulisannya.
"""
from pathlib import Path

import pytest

from lyra import catat


def test_pisahkan_mengambil_penanda_dan_membersihkan_teks():
    """Penanda tidak boleh ikut terucap — ringkasan ini masuk ke TTS."""
    jawaban = ("Sudah saya catat.\n"
               "[CATAT agenda] - 2026-09-08 14:30 (meeting) Rapat tim\n")
    bersih, perintah = catat.pisahkan(jawaban)
    assert bersih == "Sudah saya catat."
    assert perintah == [("agenda", "- 2026-09-08 14:30 (meeting) Rapat tim")]


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    bersih, perintah = catat.pisahkan("Jawaban biasa saja.")
    assert bersih == "Jawaban biasa saja."
    assert perintah == []


def test_pisahkan_menolak_jenis_tak_dikenal():
    """Model bisa mengarang jenis. Yang tidak dikenal dibuang, bukan
    ditebak maksudnya."""
    bersih, perintah = catat.pisahkan("[CATAT rahasia] - apa pun")
    assert perintah == []


def test_tulis_menambah_baris_ke_berkas_agenda(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Agenda.md").write_text("# Agenda\n", encoding="utf-8")

    berkas = catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                         proyek=tmp_path / "proyek", vault=vault)

    assert berkas == vault / "Agenda.md"
    assert berkas.read_text(encoding="utf-8") == \
        "# Agenda\n- 2026-09-08 14:30 Rapat\n"


def test_tulis_membuat_berkas_kalau_belum_ada(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    berkas = catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                         proyek=tmp_path / "proyek", vault=vault)
    assert berkas.is_file()


def test_tulis_tidak_pernah_menimpa_isi_lama(tmp_path):
    """Menambah baris, tidak pernah menulis ulang berkas utuh — vault berisi
    catatan pribadi pengguna."""
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Agenda.md").write_text("baris lama\n", encoding="utf-8")
    catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                proyek=tmp_path / "proyek", vault=vault)
    assert "baris lama" in (vault / "Agenda.md").read_text(encoding="utf-8")


def test_tulis_tugas_masuk_ke_berkas_project(tmp_path):
    vault = tmp_path / "vault"
    (vault / "Tugas").mkdir(parents=True)
    proyek = tmp_path / "proyekku"

    berkas = catat.tulis("tugas", "- [ ] (tinggi) Fix bug login",
                         proyek=proyek, vault=vault)

    assert berkas == vault / "Tugas" / "proyekku.md"


def test_tulis_menolak_jenis_tak_dikenal(tmp_path):
    with pytest.raises(catat.PathDitolak):
        catat.tulis("catatan-pribadi", "- apa pun",
                    proyek=tmp_path, vault=tmp_path)


def test_tulis_menolak_baris_yang_tidak_berbentuk_daftar(tmp_path):
    """Baris yang tidak lolos pola ditolak, tidak 'diperbaiki sebisanya'."""
    vault = tmp_path / "vault"
    vault.mkdir()
    with pytest.raises(catat.PathDitolak):
        catat.tulis("agenda", "rm -rf /", proyek=tmp_path, vault=vault)


def test_tulis_menolak_baris_dengan_baris_baru(tmp_path):
    """Satu penanda menulis satu baris. Baris baru yang diselipkan bisa
    menambahkan isi yang tidak pernah ditinjau."""
    vault = tmp_path / "vault"
    vault.mkdir()
    with pytest.raises(catat.PathDitolak):
        catat.tulis("agenda", "- 2026-09-08 14:30 Rapat\n- baris selundupan",
                    proyek=tmp_path, vault=vault)


def test_tulis_menolak_vault_kosong(tmp_path):
    with pytest.raises(catat.PathDitolak):
        catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                    proyek=tmp_path, vault=None)
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_catat.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'lyra.catat'`

- [ ] **Step 3: Tulis modulnya**

```python
# lyra/catat.py
"""Satu-satunya kode di LYRA yang menulis ke vault Obsidian.

KENAPA ADA: perintah suara "tambah agenda rapat besok jam 2" mustahil lewat
Claude Code — akses tulisnya dicabut 2026-09-03 karena hook PreToolUse
terbukti tidak dipanggil, dan mengembalikannya berarti akses tulis penuh ke
seluruh komputer tanpa dialog izin.

Jalan keluarnya memisahkan mengerti dari menulis. Claude MENGUSULKAN baris
lewat penanda "[CATAT jenis] ..." — itu keluaran teks biasa, bukan tool call,
jadi tidak ada tool baru dan tidak ada hook yang perlu dipercaya. Modul ini
yang memutuskan apakah usulan itu ditulis, ke mana, dan dalam bentuk apa.

Model boleh mengusulkan apa saja, termasuk yang mengada-ada. Karena itu semua
pemeriksaan di sini menganggap masukannya tidak tepercaya.
"""
from __future__ import annotations

import re
from pathlib import Path

from lyra.agenda import path_berkas_agenda
from lyra.tugas import path_berkas_tugas

# "[CATAT agenda] - 2026-09-08 14:30 Rapat tim"
_PENANDA = re.compile(r"^\[CATAT\s+(\w+)\]\s*(.*)$")

# Hanya dua jenis ini yang punya berkas tujuan. Apa pun di luar ini ditolak
# — bukan ditebak maksudnya.
_JENIS = ("tugas", "agenda")

# Baris apa pun yang ditulis harus berbentuk butir daftar markdown. Ini
# mencegah penanda dipakai menyuntikkan isi sembarangan ke catatan pengguna.
_BUTIR = re.compile(r"^- \S")


class PathDitolak(Exception):
    """Usulan yang tidak boleh ditulis."""


def pisahkan(jawaban: str) -> tuple[str, list[tuple[str, str]]]:
    """Pisahkan penanda [CATAT …] dari teks jawaban.

    Teks bersihnya yang diucapkan dan ditampilkan; penandanya tidak boleh
    ikut terucap. Jenis yang tidak dikenal dibuang bersama barisnya.
    """
    baris_bersih: list[str] = []
    perintah: list[tuple[str, str]] = []
    for baris in jawaban.splitlines():
        cocok = _PENANDA.match(baris.strip())
        if not cocok:
            baris_bersih.append(baris)
            continue
        jenis, isi = cocok.group(1).lower(), cocok.group(2).strip()
        if jenis in _JENIS and isi:
            perintah.append((jenis, isi))
    return "\n".join(baris_bersih).strip(), perintah


def tulis(jenis: str, baris: str, proyek: Path, vault: Path | None) -> Path:
    """Tambahkan satu baris ke berkas vault yang sesuai.

    Menambah, tidak pernah menimpa berkas utuh — vault berisi catatan pribadi
    pengguna yang tidak ada hubungannya dengan LYRA.
    """
    if vault is None:
        raise PathDitolak("vault tidak diatur")
    if jenis not in _JENIS:
        raise PathDitolak(f"jenis tak dikenal: {jenis!r}")
    if "\n" in baris or "\r" in baris:
        raise PathDitolak("satu penanda hanya boleh menulis satu baris")
    if not _BUTIR.match(baris):
        raise PathDitolak(f"bukan butir daftar markdown: {baris!r}")

    berkas = (path_berkas_agenda(vault) if jenis == "agenda"
              else path_berkas_tugas(proyek, vault))

    # Path dihitung dari fungsi milik modul masing-masing, tidak pernah dari
    # apa pun yang datang bersama usulan — itu yang menjamin tulisannya tidak
    # bisa keluar dari dua berkas ini.
    berkas.parent.mkdir(parents=True, exist_ok=True)
    lama = berkas.read_text(encoding="utf-8") if berkas.is_file() else ""
    if lama and not lama.endswith("\n"):
        lama += "\n"
    berkas.write_text(lama + baris + "\n", encoding="utf-8")
    return berkas
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_catat.py -v`
Expected: 11 passed

- [ ] **Step 5: Pastikan penjaga akses tulis masih utuh**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v`
Expected: semua lulus, termasuk `test_tool_menulis_dicabut_sampai_hook_bisa_dipercaya`

- [ ] **Step 6: Commit**

```bash
git add lyra/catat.py tests/test_catat.py
git commit -m "feat: jalur tulis vault milik LYRA, bukan Claude Code"
```

---

## Task 12: Sambungkan `catat.py` ke alur perintah

**Files:**
- Modify: `config/watak.md` — instruksi format penanda
- Modify: `lyra/main.py` — panggil `catat.pisahkan()` sebelum menjawab
- Modify: `tests/test_alur.py` — tes ujung-ke-ujung dengan otak palsu

**Interfaces:**
- Consumes: `catat.pisahkan`, `catat.tulis` (Task 11)
- Produces: perintah suara *"tambah agenda …"* dan *"tambah tugas …"* benar-benar menulis

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_alur.py` (pakai otak palsu yang sudah ada di berkas itu):

```python
async def test_penanda_catat_ditulis_dan_tidak_ikut_terucap(tmp_path):
    """Ujung ke ujung: model menjawab dengan penanda, LYRA yang menulis,
    dan yang terucap sudah bersih dari penanda.

    `async def` mengikuti tes lain di berkas ini (lihat baris 80) — pytest
    di proyek ini sudah dikonfigurasi menjalankan tes asinkron.
    """
    vault = tmp_path / "vault"
    vault.mkdir()
    proyek = tmp_path / "proyekku"
    proyek.mkdir()

    jawaban = ("Sudah saya catat.\n"
               "[CATAT agenda] - 2026-09-08 14:30 (meeting) Rapat tim")

    class KonfigVault(Konfig):
        def __init__(self, vault, proyek):
            self.vault = vault
            self.proyek_aktif = proyek

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan=jawaban, detail=""))
    tampilan = TampilanPalsu()

    await satu_putaran(otak, tampilan, KonfigVault(vault, proyek), ucap,
                       "tambah agenda rapat tim")

    assert (vault / "Agenda.md").read_text(encoding="utf-8") == \
        "- 2026-09-08 14:30 (meeting) Rapat tim\n"
    assert diucapkan == ["Sudah saya catat."]
    assert tampilan.jawaban == ["Sudah saya catat."]


async def test_usulan_catat_yang_ditolak_tidak_menjatuhkan_giliran(tmp_path):
    """Model bisa mengusulkan baris yang tidak sah. Itu ditolak diam-diam
    dari sisi pengguna — jawabannya tetap terucap seperti biasa."""
    vault = tmp_path / "vault"
    vault.mkdir()

    class KonfigVault(Konfig):
        def __init__(self, vault):
            self.vault = vault

    diucapkan, ucap = perekam()
    otak = OtakPalsu(Hasil(ringkasan="Beres.\n[CATAT agenda] rm -rf /",
                           detail=""))

    await satu_putaran(otak, TampilanPalsu(), KonfigVault(vault), ucap,
                       "apa saja")

    assert diucapkan == ["Beres."]
    assert not (vault / "Agenda.md").exists()
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_alur.py -k catat -v`
Expected: FAIL — berkas Agenda.md tidak dibuat

- [ ] **Step 3: Sambungkan di `lyra/main.py`**

Di `satu_putaran`, ganti baris 103 (`await tampilan.set_jawaban(hasil.ringkasan)`) dengan:

```python
    # Penanda dipisah SEBELUM apa pun ditampilkan atau diucapkan: kalau ikut
    # terucap, TTS akan membacakan "kurung siku CATAT agenda" dengan suara
    # keras.
    ringkasan, perintah = catat.pisahkan(hasil.ringkasan)
    for jenis, baris in perintah:
        try:
            catat.tulis(jenis, baris, konfig.proyek_aktif, konfig.vault)
            catatan.tambah("sukses", f"Dicatat ke {jenis}")
        except catat.PathDitolak as e:
            # Usulan model yang ditolak bukan kegagalan LYRA — dicatat
            # supaya terlihat, lalu diabaikan.
            catatan.tambah("peringatan", f"Usulan ditolak: {e}")

    await tampilan.set_jawaban(ringkasan)
```

Ganti pemakaian `hasil.ringkasan` di baris 106 dan 107 jadi `ringkasan`. Tambahkan `from lyra import catat` ke impor.

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_alur.py -v`
Expected: semua lulus

- [ ] **Step 5: Ajari Claude formatnya lewat `config/watak.md`**

Tambahkan di akhir `config/watak.md`:

```markdown
## Mencatat tugas dan agenda

Kamu TIDAK punya tool untuk menulis berkas — itu memang disengaja. Kalau
pengguna minta menambah tugas atau agenda, jawab seperti biasa lalu akhiri
jawabanmu dengan satu baris penanda. LYRA yang akan menuliskannya.

Bentuknya persis seperti ini, satu baris, di akhir jawaban:

    [CATAT tugas] - [ ] (prioritas, YYYY-MM-DD) teks tugas
    [CATAT agenda] - YYYY-MM-DD HH:MM (kategori, 30m) judul — tempat

Prioritas: tinggi, sedang, atau rendah. Tanggal, kategori, durasi, dan tempat
semuanya opsional — hilangkan bagian yang tidak disebut pengguna, jangan
mengarang. Kalau pengguna menyebut waktu relatif ("besok", "jumat depan"),
hitung tanggalnya sendiri dari tanggal hari ini.

Jangan pernah menulis penanda ini kalau pengguna tidak meminta mencatat
sesuatu.
```

- [ ] **Step 6: Uji dengan suara sungguhan**

Jalankan LYRA, ucapkan *"tambah agenda rapat tim besok jam sepuluh pagi"*.

Expected:
- `C:\Users\ASUS\Documents\LYRA\Agenda.md` bertambah satu baris beragenda besok 10:00
- Panel Agenda Berikutnya di halaman terisi
- Yang terdengar tidak mengandung "CATAT" sama sekali

Catatan: Claude Code mengingat keputusan izin per perintah dalam satu sesi. Kalau menguji ulang, pakai kalimat yang berbeda.

- [ ] **Step 7: Seluruh tes lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: semua lulus

- [ ] **Step 8: Commit**

```bash
git add lyra/main.py config/watak.md tests/test_alur.py
git commit -m "feat: tambah tugas dan agenda lewat suara tanpa akses tulis Claude"
```

---

## Task 13: Setelan `[lyra] nama`

**Files:**
- Modify: `lyra/config.py` — `Konfigurasi.nama`, `muat()`, `_simpan()`
- Modify: `config/lyra.toml`
- Modify: `tests/test_config.py`

**Interfaces:**
- Consumes: tidak ada
- Produces: `Konfigurasi.nama: str` (bawaan `""`)

- [ ] **Step 1: Tulis tes yang gagal**

```python
def test_nama_terbaca_dari_setelan(tmp_path):
    berkas = tmp_path / "lyra.toml"
    berkas.write_text(ISI_MINIMAL + '\n[lyra]\nnama = "Daiyan"\n',
                      encoding="utf-8")
    assert config.muat(berkas).nama == "Daiyan"


def test_nama_kosong_kalau_tidak_diatur(tmp_path):
    berkas = tmp_path / "lyra.toml"
    berkas.write_text(ISI_MINIMAL, encoding="utf-8")
    assert config.muat(berkas).nama == ""


def test_simpan_tidak_menghilangkan_nama(tmp_path):
    """_simpan() menulis ulang SELURUH berkas TOML dengan tangan. Setelan
    yang lupa ditambahkan ke sana akan lenyap diam-diam begitu pengguna
    mengganti proyek aktif."""
    berkas = tmp_path / "lyra.toml"
    berkas.write_text(ISI_MINIMAL + '\n[lyra]\nnama = "Daiyan"\n'
                      f'vault = "{tmp_path.as_posix()}"\n', encoding="utf-8")
    k = config.muat(berkas)
    proyek_baru = tmp_path / "proyek-baru"
    proyek_baru.mkdir()

    k.set_proyek_aktif(proyek_baru)

    assert config.muat(berkas).nama == "Daiyan"
```

Konstantanya bernama `ISI` (`tests/test_config.py:7`), bukan `ISI_MINIMAL` — ganti ketiga pemakaian di atas. Polanya meniru `test_simpan_mempertahankan_vault` (baris 101) yang sudah menguji hal serupa untuk `vault`.

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py -k nama -v`
Expected: FAIL — `AttributeError: 'Konfigurasi' object has no attribute 'nama'`

- [ ] **Step 3: Tambah field ke `lyra/config.py`**

Di dataclass `Konfigurasi`, setelah `vault`:
```python
    nama: str = ""
```

Di `muat()`, setelah baris `vault=...`:
```python
        nama=(data["lyra"]["nama"]
              if "lyra" in data and "nama" in data["lyra"] else ""),
```

Di `_simpan()`, ganti blok `lyra`:
```python
        # Blok ini menulis ulang SELURUH berkas. Setelan baru di [lyra] harus
        # ditambahkan di sini juga — kalau tidak, ia lenyap diam-diam begitu
        # pengguna mengganti proyek aktif.
        baris_lyra = []
        if self.vault:
            baris_lyra.append(f'vault = "{self.vault.as_posix()}"')
        if self.nama:
            baris_lyra.append(f'nama = "{self.nama}"')
        lyra = "\n[lyra]\n" + "\n".join(baris_lyra) + "\n" if baris_lyra else ""
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py -v`
Expected: semua lulus

- [ ] **Step 5: Isi nama di konfigurasi sungguhan**

Tambahkan ke `config/lyra.toml` di blok `[lyra]`:
```toml
nama = "Daiyan"
```

- [ ] **Step 6: Commit**

```bash
git add lyra/config.py config/lyra.toml tests/test_config.py
git commit -m "feat: setelan nama pengguna untuk sapaan dashboard"
```

---

## Task 14: Panel AI Status, LYRA Brief, chip saran, tombol suara

Task penutup — menyatukan angka dari task 4–13 jadi tiga bagian terakhir mockup.

**Files:**
- Modify: `lyra/ui.py` — `set_ai()`, `set_brief()`
- Modify: `lyra/main.py` — kirim keduanya saat halaman tersambung dan setelah tiap perintah
- Modify: `lyra/ear_page.html` — tiga bagian + tombol suara + SVG kepala

**Interfaces:**
- Consumes: `Konfigurasi.nama` (Task 13), `sistem.Metrik` (Task 4), `tugas.baca_tugas`, `agenda.baca_agenda`
- Produces:
  - `{"ai": {"model": str, "mode": str, "memori": str, "suara": str, "latensi": str}}`
  - `{"brief": {"sapaan": str, "kalimat": str, "tugas_aktif": int, "agenda": int, "sistem": str}}`

- [ ] **Step 1: Tulis tes yang gagal**

```python
def test_set_ai_menyebut_langganan_bukan_cloud():
    """Mockup menulis "Mode: Cloud" dan "Claude 3.5 Sonnet" — dua-duanya
    keliru untuk proyek ini. LYRA jalan lewat langganan, bukan API key."""
    telinga = TelingaPalsu()
    asyncio.run(Tampilan(telinga).set_ai(
        model="sonnet", hidup=True, umur_menit=3, latensi_ms=182))
    a = telinga.terkirim[-1]["ai"]
    assert a["mode"] == "Langganan"
    assert a["model"] == "sonnet"
    assert a["memori"] == "Aktif · 3 menit"
    assert a["latensi"] == "182 ms"


def test_set_ai_saat_proses_mati():
    telinga = TelingaPalsu()
    asyncio.run(Tampilan(telinga).set_ai(
        model="sonnet", hidup=False, umur_menit=0, latensi_ms=None))
    a = telinga.terkirim[-1]["ai"]
    assert a["memori"] == "Tidak aktif"
    assert a["latensi"] == "—"


def test_set_brief_sapaan_tanpa_nama_kalau_kosong():
    telinga = TelingaPalsu()
    asyncio.run(Tampilan(telinga).set_brief(
        nama="", jam=14, tugas_aktif=3, agenda=1))
    b = telinga.terkirim[-1]["brief"]
    assert b["sapaan"] == "Selamat siang."
    assert b["tugas_aktif"] == 3


def test_set_brief_sapaan_dengan_nama():
    telinga = TelingaPalsu()
    asyncio.run(Tampilan(telinga).set_brief(
        nama="Daiyan", jam=9, tugas_aktif=0, agenda=0))
    assert telinga.terkirim[-1]["brief"]["sapaan"] == "Selamat pagi, Daiyan."
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -k "ai or brief" -v`
Expected: FAIL — `AttributeError: 'Tampilan' object has no attribute 'set_ai'`

- [ ] **Step 3: Tambah keduanya ke `lyra/ui.py`**

```python
    async def set_ai(self, model: str, hidup: bool, umur_menit: int,
                     latensi_ms: int | None) -> None:
        """Kirim keadaan otak ke panel AI Status.

        Mockup menulis "Mode: Cloud" dan "Claude 3.5 Sonnet"; dua-duanya
        keliru untuk proyek ini. LYRA jalan lewat langganan Claude Code, dan
        modelnya dari konfigurasi — yang ditampilkan kenyataannya.
        """
        await self.telinga.kirim({"ai": {
            "model": model,
            "mode": "Langganan",
            "memori": f"Aktif · {umur_menit} menit" if hidup else "Tidak aktif",
            "suara": "Aktif",
            "latensi": f"{latensi_ms} ms" if latensi_ms is not None else "—",
        }})

    async def set_brief(self, nama: str, jam: int, tugas_aktif: int,
                        agenda: int) -> None:
        """Kirim ringkasan pembuka. Tanpa nama, sapaannya tetap utuh."""
        if jam < 11:
            waktu = "Selamat pagi"
        elif jam < 15:
            waktu = "Selamat siang"
        elif jam < 18:
            waktu = "Selamat sore"
        else:
            waktu = "Selamat malam"
        await self.telinga.kirim({"brief": {
            "nama": nama,
            "sapaan": f"{waktu}, {nama}." if nama else f"{waktu}.",
            "kalimat": (f"Hari ini ada {tugas_aktif} tugas aktif "
                        f"dan {agenda} agenda."),
            "tugas_aktif": tugas_aktif,
            "agenda": agenda,
        }})
```

- [ ] **Step 4: Jalankan tes, pastikan lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: semua lulus

- [ ] **Step 5: Tambah ketiga bagian ke `lyra/ear_page.html`**

Panel AI Status (kolom kanan), dengan SVG kepala gantinya ilustrasi hasil generate di mockup:

```html
  <div class="kartu-panel" id="panelAi" hidden>
    <div class="kartu-judul">
      <span>AI Status</span><span style="color:var(--hijau)">● Online</span>
    </div>
    <div class="ai-baris"><span>Model</span><b id="aiModel">—</b></div>
    <div class="ai-baris"><span>Mode</span><b id="aiMode">—</b></div>
    <div class="ai-baris"><span>Memori</span><b id="aiMemori">—</b></div>
    <div class="ai-baris"><span>Suara</span><b id="aiSuara">—</b></div>
    <div class="ai-baris"><span>Latensi</span><b id="aiLatensi">—</b></div>
    <svg class="ai-kepala" viewBox="0 0 120 120" aria-hidden="true">
      <path d="M78 22c-16-8-34 0-40 16-4 10-2 18-8 26-3 4 1 7 4 8 2 6 1 10 4 14
               4 5 12 4 18 3l1 13" fill="none" stroke="var(--cyan)"
            stroke-width="1.1" stroke-opacity=".55"/>
      <circle cx="78" cy="22" r="1.8" fill="var(--cyan)"/>
      <circle cx="38" cy="38" r="1.4" fill="var(--cyan)" fill-opacity=".7"/>
      <circle cx="34" cy="72" r="1.4" fill="var(--cyan)" fill-opacity=".7"/>
      <circle cx="57" cy="89" r="1.8" fill="var(--cyan)"/>
    </svg>
  </div>
```

```css
  .ai-baris {
    display: flex; justify-content: space-between; align-items: baseline;
    margin-bottom: 13px; position: relative; z-index: 1;
  }
  .ai-baris span {
    font-size: 9px; letter-spacing: .18em; text-transform: uppercase;
    color: var(--samar);
  }
  .ai-baris b { font-size: 13px; color: var(--tulang); font-weight: 400; }
  #panelAi { position: relative; overflow: hidden; }
  .ai-kepala {
    position: absolute; right: -10px; bottom: -8px; width: 148px;
    opacity: .5; pointer-events: none;
  }
```

Kartu LYRA Brief dan chip saran (kolom tengah):

```html
  <div class="kartu-panel" id="panelBrief" hidden>
    <div class="kartu-judul"><span>LYRA Brief</span><span id="briefJam"></span></div>
    <div class="brief-sapaan" id="briefSapaan"></div>
    <div class="brief-kalimat" id="briefKalimat"></div>
    <div class="brief-angka">
      <div class="brief-kotak"><b id="briefTugas">0</b><span>Tugas Aktif</span></div>
      <div class="brief-kotak"><b id="briefAgenda">0</b><span>Agenda</span></div>
      <div class="brief-kotak"><b id="briefNotif">0</b><span>Notifikasi</span></div>
    </div>
  </div>

  <div id="chipSaran" hidden>
    <div class="chip-judul">Coba ucapkan</div>
    <div class="chip-baris">
      <button class="chip">Apa agenda saya hari ini?</button>
      <button class="chip">Tugas apa yang belum selesai?</button>
      <button class="chip">Berapa berkas python di proyek ini?</button>
    </div>
  </div>
```

```css
  .brief-sapaan {
    font-family: var(--serif); font-size: 24px; color: var(--emas);
    margin-bottom: 6px;
  }
  .brief-kalimat { font-size: 13px; color: var(--redup); margin-bottom: 18px; }
  .brief-angka { display: flex; gap: 12px; }
  .brief-kotak {
    flex: 1; border: 1px solid var(--tepi); border-radius: 8px;
    padding: 12px 0; text-align: center;
  }
  .brief-kotak b {
    display: block; font-size: 22px; color: var(--tulang); font-weight: 400;
  }
  .brief-kotak span {
    font-size: 8px; letter-spacing: .18em; text-transform: uppercase;
    color: var(--samar);
  }
  .chip-judul {
    font-size: 9px; letter-spacing: .22em; text-transform: uppercase;
    color: var(--samar); text-align: center; margin-bottom: 10px;
  }
  .chip-baris { display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; }
  .chip {
    background: var(--kartu); border: 1px solid var(--tepi); color: var(--redup);
    border-radius: 20px; padding: 8px 16px; font-family: inherit;
    font-size: 12px; cursor: pointer;
  }
  .chip:hover { border-color: var(--cyan); color: var(--tulang); }
```

- [ ] **Step 6: Tambah penggambar, chip, dan tombol suara di skrip pertama**

```javascript
  function gambarAi(a) {
    document.getElementById('panelAi').hidden = false;
    document.getElementById('aiModel').textContent   = a.model;
    document.getElementById('aiMode').textContent    = a.mode;
    document.getElementById('aiMemori').textContent  = a.memori;
    document.getElementById('aiSuara').textContent   = a.suara;
    document.getElementById('aiLatensi').textContent = a.latensi;
  }

  function gambarBrief(b) {
    document.getElementById('panelBrief').hidden = false;
    document.getElementById('chipSaran').hidden = false;
    document.getElementById('briefSapaan').textContent  = b.sapaan;
    document.getElementById('briefKalimat').textContent = b.kalimat;
    document.getElementById('briefTugas').textContent   = b.tugas_aktif;
    document.getElementById('briefAgenda').textContent  = b.agenda;

    /* Blok pengguna di bilah atas. Tanpa nama, blok ini tetap tersembunyi —
       lingkaran berisi huruf pertama dari nama kosong tidak berarti apa-apa. */
    const pengguna = document.getElementById('hudPengguna');
    pengguna.hidden = !b.nama;
    if (b.nama) {
      pengguna.replaceChildren();
      const bulat = document.createElement('span');
      bulat.className = 'hud-avatar';
      bulat.textContent = b.nama[0].toUpperCase();
      const teks = document.createElement('span');
      teks.className = 'hud-nama';
      teks.textContent = b.nama;
      pengguna.append(bulat, teks);
    }
  }

  /* Chip mengirim kalimatnya sebagai perintah, persis seperti diucapkan.
     Ini masukan, bukan aksi panel — yang terjadi sesudahnya tetap alur
     suara biasa lewat Claude, termasuk dialog izin kalau perlu. */
  document.getElementById('chipSaran').addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip || !ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ teks: chip.textContent }));
  });

  /* Ikon setelan di mockup tidak jelas melakukan apa. Tidak ada halaman
     setelan di LYRA, dan memasang ikon yang tidak berbuat apa-apa lebih
     buruk daripada memberinya satu fungsi yang memang sering dibutuhkan. */
  let suaraMati = false;
  document.getElementById('tombolSuara').addEventListener('click', (e) => {
    suaraMati = !suaraMati;
    e.currentTarget.classList.toggle('mati', suaraMati);
    e.currentTarget.title = suaraMati ? 'Nyalakan suara' : 'Matikan suara';
  });
```

Di `bunyikan()`, tambahkan penjaga di baris pertama:
```javascript
    if (suaraMati) return;
```

Sambungkan di `ws.onmessage`:
```javascript
      if (d.ai) gambarAi(d.ai);
      if (d.brief) gambarBrief(d.brief);
```

Notifikasi di kotak Brief diisi dari `gambarKejadian` — tambahkan di akhir fungsi itu:
```javascript
    const kotak = document.getElementById('briefNotif');
    if (kotak) kotak.textContent = d.belum_dibaca;
```

- [ ] **Step 7: Kirim dari `lyra/main.py`**

Di `sapa_halaman()` setelah `await _segarkan_vault(tampilan, konfig)`:

```python
                await tampilan.set_ai(
                    model=konfig.model, hidup=otak.hidup(),
                    umur_menit=0, latensi_ms=None)
                daftar_tugas = tugas.baca_tugas(konfig.proyek_aktif, konfig.vault) \
                    if konfig.vault else []
                await tampilan.set_brief(
                    nama=konfig.nama,
                    jam=datetime.now().hour,
                    tugas_aktif=sum(1 for t in daftar_tugas if not t.selesai),
                    agenda=len(agenda.baca_agenda(konfig.vault)),
                )
```

`Otak` belum punya `hidup()` — `agent.py` hanya menyimpan `self._proc`. Tambahkan metodenya, beserta tesnya di `tests/test_agent.py`:

```python
    def hidup(self) -> bool:
        """Apakah proses claude masih berjalan.

        Panel AI Status menampilkan ini sebagai "Memori". Mockup menulis
        "Memory: Active" tanpa keterangan apa pun; yang bisa dijawab jujur
        adalah apakah prosesnya masih hidup.
        """
        return self._proc is not None and self._proc.returncode is None
```

```python
def test_hidup_false_sebelum_dinyalakan():
    otak = Otak(konfig_uji())      # pakai pembangun yang sudah dipakai
    assert otak.hidup() is False   # tes lain di berkas ini
```

`TampilanPalsu` **tidak** perlu `set_ai`/`set_brief`: keduanya dipanggil dari `sapa_halaman()`, sedangkan `tests/test_alur.py` menguji `satu_putaran()` dan `sesi_kedaluwarsa()` saja. Jangan menambah metode palsu yang tidak pernah terpakai.

- [ ] **Step 8: Periksa semua panel terisi**

Run:
```powershell
.\.venv\Scripts\python.exe tools\periksa_halaman.py http://localhost:8766/ "JSON.stringify(['panelSistem','panelAktivitas','panelAi','panelAgenda','panelNotifikasi','panelBrief'].map(i=>!document.getElementById(i).hidden))" hasil_akhir.png
```
Expected: `[true,true,true,true,true,true]` (kecuali `panelAgenda` kalau `Agenda.md` kosong)

- [ ] **Step 9: Bandingkan berdampingan dengan mockup**

Buka `hasil_akhir.png` dan `refrensi_desain/refrensi2.png` bersebelahan. Periksa: tiga kolom dengan lebar sepadan, orb di tengah atas, sapaan emas di kartu Brief, tiga kotak angka, chip berbentuk pil di bawahnya, panel kanan bertumpuk tiga.

Perbedaan yang **diterima** (tercatat di spec 3.3 dan 3.4): bentuk huruf, dan ilustrasi kepala yang digambar SVG. Perbedaan lain berarti ada yang meleset — perbaiki sebelum commit.

- [ ] **Step 10: Uji dengan suara sungguhan**

Ucapkan *"tugas apa yang belum selesai"*, lalu klik salah satu chip. Keduanya harus menghasilkan jawaban dan panel Aktivitas bertambah.

- [ ] **Step 11: Seluruh tes lulus**

Run: `.\.venv\Scripts\python.exe -m pytest`
Expected: semua lulus

- [ ] **Step 12: Perbarui CLAUDE.md**

Tambahkan ke tabel Struktur: `sistem.py`, `kejadian.py`, `agenda.py`, `catat.py`, `tools/periksa_halaman.py`. Tambahkan ke "Keputusan yang JANGAN dibongkar":

```markdown
**`catat.py` satu-satunya yang menulis ke vault.** Claude Code tetap
read-only. Model MENGUSULKAN baris lewat penanda `[CATAT jenis]` di akhir
jawabannya — itu teks biasa, bukan tool call — dan `catat.py` yang memutuskan
apakah ditulis. Path selalu dihitung dari `path_berkas_tugas()` /
`path_berkas_agenda()`, tidak pernah dari apa pun yang datang bersama usulan.
Jangan menambah jalur tulis kedua.

**Setelan baru di `[lyra]` harus ditambahkan ke `_simpan()` juga.**
`config.py` menulis ulang seluruh TOML dengan tangan; setelan yang cuma
ditambahkan ke `muat()` akan lenyap diam-diam begitu pengguna mengganti
proyek aktif.
```

Hapus dari "Yang belum selesai" catatan bahwa fitur Tugas belum pernah diverifikasi dengan suara — sekarang jalur tulisnya ada.

- [ ] **Step 13: Commit**

```bash
git add lyra/ui.py lyra/main.py lyra/ear_page.html tests/test_ui.py CLAUDE.md
git commit -m "feat: panel AI Status, LYRA Brief, dan chip saran"
```

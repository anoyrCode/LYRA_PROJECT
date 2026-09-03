# Fitur Tugas — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pengguna bisa minta LYRA mencatat, mengubah, dan menyebutkan tugas coding lewat suara, tersimpan sebagai checklist markdown di vault Obsidian, dan tampil di panel LYRA.

**Architecture:** Claude Code menulis langsung ke `<vault>/Tugas/<project>.md` lewat tool Write/Edit yang sudah dipunyainya (satu pengecualian sempit di `permissions.py`). Python membaca ulang berkas itu setelah setiap perintah dan mengirim daftarnya ke halaman lewat WebSocket yang sudah ada. Tidak ada database baru, tidak ada endpoint baru, tidak ada tombol di panel — satu arah data: suara → Claude → berkas → Python → layar.

**Tech Stack:** Python 3.13 (stdlib `re`, `datetime`, `pathlib`, `tomllib`), tanpa dependensi baru. Vanilla JS di `ear_page.html`.

**Spec:** `docs/superpowers/specs/2026-09-03-tugas-obsidian-design.md`

## Global Constraints

- Vault adalah setting **umum LYRA** (`[lyra] vault` di TOML, field `Konfigurasi.vault`), bukan milik fitur Tugas — jangan namai apa pun `vault_tugas`.
- Path berkas tugas punya **satu fungsi sumber kebenaran**: `path_berkas_tugas()` di `lyra/tugas.py`. `permissions.py` dan `agent.py` memanggilnya, tidak pernah menyusun path sendiri.
- Tugas dibuat/diubah **lewat suara saja**. Panel di halaman murni menampilkan — tidak ada tombol, tidak ada pesan WebSocket baru dari browser ke Python untuk fitur ini.
- Konten dinamis untuk Claude **wajib lewat berkas**, tidak pernah lewat argumen `--append-system-prompt` langsung — `claude.cmd` di Windows mati diam-diam kalau argumennya mengandung baris baru.
- `vault` tidak diset (`None`) → fitur ini **sepenuhnya tidak aktif**: tidak ada perubahan izin, tidak ada berkas gabungan, tidak ada pesan `tugas` yang dikirim ke halaman. Konfigurasi lama harus tetap terbaca tanpa berubah perilaku.
- Vault path yang disepakati pengguna: `C:/Users/ASUS/Documents/LYRA`.
- **Koreksi dari spec:** spec §5.5 menyebut warna `--rust` untuk tugas terlambat. Variabel itu tidak ada lagi di `ear_page.html` sejak rombak tampilan APEX-UI — keadaan gagal/putus sekarang memakai `--merah`. Plan ini memakai `--merah`.

---

### Task 1: Parser berkas tugas (`lyra/tugas.py`) ✅ SELESAI

**Files:**
- Create: `lyra/tugas.py`
- Test: `tests/test_tugas.py`

**Interfaces:**
- Produces: `Tugas` (dataclass: `teks: str`, `selesai: bool`, `prioritas: str | None`, `tenggat: date | None`, `terlambat: bool`), `path_berkas_tugas(proyek: Path, vault: Path) -> Path`, `urai(isi: str, hari_ini: date) -> list[Tugas]`, `baca_tugas(proyek: Path, vault: Path | None, hari_ini: date | None = None) -> list[Tugas]`. Dipakai oleh Task 3 (`permissions.py`), Task 5 (`agent.py`), Task 7 (`main.py`).

- [ ] **Step 1: Tulis tes yang gagal untuk `path_berkas_tugas` dan `urai`**

Buat `tests/test_tugas.py`:

```python
from datetime import date
from pathlib import Path

from lyra.tugas import Tugas, baca_tugas, path_berkas_tugas, urai

PROYEK = Path("C:/Users/ASUS/LYRA")
VAULT = Path("C:/Users/ASUS/Documents/LYRA")


def test_path_berkas_tugas_dari_nama_project():
    assert path_berkas_tugas(PROYEK, VAULT) == VAULT / "Tugas" / "LYRA.md"


def test_baris_lengkap_prioritas_dan_tenggat():
    hasil = urai("- [ ] (tinggi, 2026-09-04) fix bug login", date(2026, 9, 1))
    assert hasil == [Tugas(teks="fix bug login", selesai=False,
                           prioritas="tinggi", tenggat=date(2026, 9, 4),
                           terlambat=False)]


def test_baris_tanpa_prioritas_dan_tenggat():
    hasil = urai("- [ ] tugas tanpa prioritas atau tenggat pun boleh",
                 date(2026, 9, 1))
    assert hasil == [Tugas(teks="tugas tanpa prioritas atau tenggat pun boleh",
                           selesai=False, prioritas=None, tenggat=None,
                           terlambat=False)]


def test_baris_prioritas_saja_tanpa_tenggat():
    hasil = urai("- [x] (sedang) desain halaman dashboard", date(2026, 9, 1))
    assert hasil == [Tugas(teks="desain halaman dashboard", selesai=True,
                           prioritas="sedang", tenggat=None, terlambat=False)]


def test_tenggat_tanpa_prioritas_jatuh_ke_fallback():
    """(tenggat) sendirian tidak dikenali — seluruh kurung ikut jadi teks."""
    hasil = urai("- [ ] (2026-09-04) fix bug", date(2026, 9, 1))
    assert hasil == [Tugas(teks="(2026-09-04) fix bug", selesai=False,
                           prioritas=None, tenggat=None, terlambat=False)]


def test_prioritas_tidak_dikenal_jatuh_ke_fallback():
    hasil = urai("- [ ] (urgent) tugas dengan kata asing", date(2026, 9, 1))
    assert hasil == [Tugas(teks="(urgent) tugas dengan kata asing",
                           selesai=False, prioritas=None, tenggat=None,
                           terlambat=False)]


def test_baris_bukan_checklist_diabaikan():
    hasil = urai("# Judul\nBukan checklist\n\n- [ ] tugas sungguhan",
                 date(2026, 9, 1))
    assert len(hasil) == 1
    assert hasil[0].teks == "tugas sungguhan"


def test_tenggat_bukan_tanggal_valid_dianggap_tidak_ada():
    """2026-13-99 cocok bentuknya (4-2-2 digit) tapi bukan tanggal asli."""
    hasil = urai("- [ ] (tinggi, 2026-13-99) tanggal rusak", date(2026, 9, 1))
    assert hasil[0].prioritas == "tinggi"
    assert hasil[0].tenggat is None
    assert hasil[0].teks == "tanggal rusak"


def test_prioritas_huruf_besar_dinormalkan():
    hasil = urai("- [ ] (TINGGI) huruf besar", date(2026, 9, 1))
    assert hasil[0].prioritas == "tinggi"


def test_marker_x_huruf_besar_dianggap_selesai():
    hasil = urai("- [X] sudah selesai", date(2026, 9, 1))
    assert hasil[0].selesai is True


def test_tugas_terlambat_terdeteksi():
    hasil = urai("- [ ] (tinggi, 2026-08-01) sudah lewat", date(2026, 9, 1))
    assert hasil[0].terlambat is True


def test_tugas_selesai_tidak_pernah_terlambat():
    """Tenggat lewat tapi sudah dicentang — bukan terlambat, sudah beres."""
    hasil = urai("- [x] (tinggi, 2026-08-01) sudah lewat tapi beres",
                 date(2026, 9, 1))
    assert hasil[0].terlambat is False


def test_tugas_belum_lewat_tenggat_tidak_terlambat():
    hasil = urai("- [ ] (tinggi, 2026-09-10) masih ada waktu", date(2026, 9, 1))
    assert hasil[0].terlambat is False


def test_baca_tugas_vault_none_kembalikan_kosong():
    assert baca_tugas(PROYEK, None) == []


def test_baca_tugas_berkas_tidak_ada_kembalikan_kosong(tmp_path):
    assert baca_tugas(PROYEK, tmp_path) == []


def test_baca_tugas_membaca_berkas_sungguhan(tmp_path):
    berkas = path_berkas_tugas(PROYEK, tmp_path)
    berkas.parent.mkdir(parents=True)
    berkas.write_text("- [ ] (tinggi) dari berkas\n", encoding="utf-8")
    hasil = baca_tugas(PROYEK, tmp_path, hari_ini=date(2026, 9, 1))
    assert hasil == [Tugas(teks="dari berkas", selesai=False,
                           prioritas="tinggi", tenggat=None, terlambat=False)]
```

- [ ] **Step 2: Jalankan tes, pastikan gagal karena modulnya belum ada**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_tugas.py -v`
Expected: FAIL dengan `ModuleNotFoundError: No module named 'lyra.tugas'`

- [ ] **Step 3: Tulis `lyra/tugas.py`**

```python
"""Membaca dan mengurai daftar tugas coding project aktif dari vault Obsidian.

Berkasnya ditulis Claude Code lewat perintah suara biasa (lihat agent.py),
bukan modul ini — modul ini murni membaca dan menampilkan.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

# Baris checklist markdown: "- [ ] sisanya" atau "- [x] sisanya".
_BARIS = re.compile(r"^- \[([ xX])\]\s*(.*)$")

# Isi kurung opsional di depan teks tugas: "(prioritas)" atau
# "(prioritas, tenggat)". Tenggat sendirian tanpa prioritas TIDAK cocok pola
# ini dengan sengaja — turun ke fallback di urai().
_META = re.compile(
    r"^\((tinggi|sedang|rendah)(?:,\s*(\d{4}-\d{2}-\d{2}))?\)\s*(.*)$",
    re.IGNORECASE,
)


@dataclass
class Tugas:
    teks: str
    selesai: bool
    prioritas: str | None
    tenggat: date | None
    terlambat: bool


def path_berkas_tugas(proyek: Path, vault: Path) -> Path:
    """Satu sumber kebenaran untuk lokasi berkas tugas satu project.

    Dipakai ulang oleh permissions.py (izin) dan agent.py (system prompt) —
    jangan menyusun path ini di tempat lain.
    """
    return Path(vault) / "Tugas" / f"{Path(proyek).name}.md"


def urai(isi: str, hari_ini: date) -> list[Tugas]:
    """Ubah isi berkas markdown jadi daftar Tugas.

    `hari_ini` sengaja jadi parameter, bukan date.today() di dalam sini,
    supaya deteksi terlambat bisa diuji tanpa hasilnya berubah dari hari
    ke hari.
    """
    hasil: list[Tugas] = []
    for baris in isi.splitlines():
        cocok = _BARIS.match(baris)
        if not cocok:
            continue

        selesai = cocok.group(1).lower() == "x"
        sisa = cocok.group(2)

        prioritas: str | None = None
        tenggat: date | None = None
        meta = _META.match(sisa)
        if meta:
            prioritas = meta.group(1).lower()
            if meta.group(2):
                try:
                    tenggat = date.fromisoformat(meta.group(2))
                except ValueError:
                    tenggat = None
            teks = meta.group(3)
        else:
            teks = sisa

        terlambat = tenggat is not None and tenggat < hari_ini and not selesai
        hasil.append(Tugas(teks=teks, selesai=selesai, prioritas=prioritas,
                           tenggat=tenggat, terlambat=terlambat))
    return hasil


def baca_tugas(proyek: Path, vault: Path | None,
               hari_ini: date | None = None) -> list[Tugas]:
    """Baca daftar tugas project aktif. Kosong kalau fitur mati atau
    berkasnya belum ada — dua-duanya bukan error."""
    if vault is None:
        return []
    berkas = path_berkas_tugas(proyek, vault)
    if not berkas.is_file():
        return []
    isi = berkas.read_text(encoding="utf-8")
    return urai(isi, hari_ini or date.today())
```

- [ ] **Step 4: Jalankan tes, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_tugas.py -v`
Expected: semua PASS (16 tes)

- [ ] **Step 5: Commit**

```bash
git add lyra/tugas.py tests/test_tugas.py
git commit -m "feat: parser berkas tugas coding dari vault Obsidian"
```

---

### Task 2: Field `vault` di konfigurasi ✅ SELESAI

**Files:**
- Modify: `lyra/config.py:10-97`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: tidak ada (berdiri sendiri)
- Produces: `Konfigurasi.vault: Path | None`. Dipakai Task 4 (`ear.py`/`main.py`), Task 5 (`agent.py`), Task 7 (`main.py`).

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_config.py`:

```python
def test_tanpa_lyra_vault_kosong(berkas):
    assert muat(berkas).vault is None


def test_lyra_vault_terbaca(tmp_path):
    p = tmp_path / "dengan-vault.toml"
    p.write_text(ISI + '\n[lyra]\nvault = "C:/Users/ASUS/Documents/LYRA"\n',
                 encoding="utf-8")
    assert muat(p).vault == Path("C:/Users/ASUS/Documents/LYRA")


def test_simpan_mempertahankan_vault(tmp_path):
    """Regresi: _simpan() menulis ulang seluruh berkas dari field dataclass.
    Kalau vault tidak ikut ditulis, ganti project menghapusnya diam-diam."""
    p = tmp_path / "dengan-vault.toml"
    p.write_text(ISI + '\n[lyra]\nvault = "C:/Users/ASUS/Documents/LYRA"\n',
                 encoding="utf-8")
    k = muat(p)
    baru = tmp_path / "proyek-lain"
    baru.mkdir()
    k.set_proyek_aktif(baru)
    assert muat(p).vault == Path("C:/Users/ASUS/Documents/LYRA")
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py -v -k vault`
Expected: FAIL — `AttributeError: 'Konfigurasi' object has no attribute 'vault'`

- [ ] **Step 3: Tambah field, baca, dan simpan**

Di `lyra/config.py`, tambahkan field ke dataclass `Konfigurasi` (setelah `berkas_watak: Path | None = None` baris 26):

```python
    vault: Path | None = None
```

Di method `_simpan()` (baris 36-63), tambahkan section `[lyra]` di akhir f-string, sebelum penutup `"""`:

```python
    def _simpan(self) -> None:
        # Ditulis manual karena pustaka standar tidak bisa menulis TOML.
        daftar = ", ".join(f'"{p.as_posix()}"' for p in self.daftar_proyek)
        lyra = (f'\n[lyra]\nvault = "{self.vault.as_posix()}"\n'
                if self.vault else "")
        isi = f"""[hotkey]
kombinasi = "{self.kombinasi}"

[otak]
model = "{self.model}"
effort = "{self.effort}"
batas_detik = {self.batas_detik}

[telinga]
port = {self.port}
bahasa = "{self.bahasa}"

[suara]
nama = "{self.suara}"
laju = "{self.laju}"
nada = "{self.nada}"

[sesi]
menit_kedaluwarsa = {self.menit_kedaluwarsa}

[proyek]
aktif = "{self.proyek_aktif.as_posix()}"
daftar = [{daftar}]
{lyra}"""
        self.sumber.write_text(isi, encoding="utf-8")
```

Di fungsi `muat()` (baris 66-97), tambahkan parameter `vault` ke konstruksi `Konfigurasi(...)`, setelah baris `daftar_proyek=[Path(p) for p in data["proyek"]["daftar"]],`:

```python
        daftar_proyek=[Path(p) for p in data["proyek"]["daftar"]],
        vault=(Path(data["lyra"]["vault"])
               if "lyra" in data and "vault" in data["lyra"] else None),
    )
```

- [ ] **Step 4: Jalankan tes, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py -v`
Expected: semua PASS (11 tes)

- [ ] **Step 5: Commit**

```bash
git add lyra/config.py tests/test_config.py
git commit -m "feat: field vault di Konfigurasi untuk vault Obsidian bersama"
```

---

### Task 3: Pengecualian sempit di `permissions.py` ✅ SELESAI
> Catatan eksekusi: contoh path relatif di Step 1 diganti dari `"Tugas/LYRA.md"`
> jadi `"../Documents/LYRA/Tugas/LYRA.md"` — yang pertama justru diizinkan
> `_di_dalam()` (benar, itu memang path sah di dalam project), jadi tidak
> pernah sampai menguji `_tugas_diizinkan()` sama sekali.

**Files:**
- Modify: `lyra/permissions.py:1-121`
- Test: `tests/test_permissions.py`

**Interfaces:**
- Consumes: `path_berkas_tugas(proyek, vault)` dari Task 1 (`lyra.tugas`)
- Produces: `periksa(tool, args, proyek, vault=None)` — parameter baru `vault`, default `None` supaya semua pemanggilan lama tetap sah. Dipakai Task 4 (`ear.py`).

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_permissions.py`, setelah `PROYEK = Path("C:/Users/ASUS/LYRA")` (baris 8):

```python
VAULT = Path("C:/Users/ASUS/Documents/LYRA")
```

Lalu tambahkan di akhir berkas:

```python
def test_berkas_tugas_project_aktif_diizinkan():
    path = str(VAULT / "Tugas" / "LYRA.md")   # proyek.name PROYEK = "LYRA"
    assert periksa("Write", {"file_path": path}, PROYEK, VAULT) is Keputusan.IZINKAN
    assert periksa("Edit", {"file_path": path}, PROYEK, VAULT) is Keputusan.IZINKAN


def test_berkas_tugas_project_lain_di_vault_sama_ditanya():
    path = str(VAULT / "Tugas" / "project-lain.md")
    assert periksa("Write", {"file_path": path}, PROYEK, VAULT) is Keputusan.TANYA


def test_berkas_lain_di_vault_bukan_folder_tugas_ditanya():
    """Vault berisi catatan pribadi lain — hanya SATU berkas yang bebas."""
    path = str(VAULT / "CatatanPribadi.md")
    assert periksa("Write", {"file_path": path}, PROYEK, VAULT) is Keputusan.TANYA


def test_berkas_tugas_tanpa_vault_dikonfigurasi_ditanya():
    path = str(VAULT / "Tugas" / "LYRA.md")
    assert periksa("Write", {"file_path": path}, PROYEK, None) is Keputusan.TANYA
    assert periksa("Write", {"file_path": path}, PROYEK) is Keputusan.TANYA


def test_berkas_tugas_path_relatif_ditanya():
    assert periksa("Write", {"file_path": "Tugas/LYRA.md"},
                   PROYEK, VAULT) is Keputusan.TANYA
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_permissions.py -v -k tugas`
Expected: FAIL — `TypeError: periksa() takes 3 positional arguments but 4 were given`

- [ ] **Step 3: Tambah fungsi dan wire ke `periksa()`**

Di `lyra/permissions.py`, tambahkan import setelah `from pathlib import Path` (baris 16):

```python
from lyra.tugas import path_berkas_tugas
```

Tambahkan fungsi baru setelah `_di_dalam()` (setelah baris 77, sebelum `_awalan_utuh`):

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
            return False   # Claude selalu diberi path absolut, lihat agent.py
        return sasaran.resolve() == path_berkas_tugas(proyek, vault).resolve()
    except (OSError, ValueError):
        return False
```

Ubah tanda tangan dan isi `periksa()` (baris 102-121):

```python
def periksa(tool: str, args: dict, proyek: Path,
           vault: Path | None = None) -> Keputusan:
    if tool in TOOL_BACA:
        return Keputusan.IZINKAN

    if tool in TOOL_TULIS:
        path_teks = args.get("file_path") or args.get("path") or ""
        if path_teks and _di_dalam(path_teks, proyek):
            return Keputusan.IZINKAN
        if path_teks and _tugas_diizinkan(path_teks, vault, proyek):
            return Keputusan.IZINKAN
        return Keputusan.TANYA

    if tool == "Bash":
        perintah = str(args.get("command", ""))
        bagian = [b for b in _PEMISAH.split(perintah) if b.strip()]
        if bagian and all(_bagian_bebas(b) for b in bagian):
            return Keputusan.IZINKAN
        return Keputusan.TANYA

    # Apa pun yang tidak dikenal — termasuk WebFetch, WebSearch, Task —
    # ditanyakan.
    return Keputusan.TANYA
```

- [ ] **Step 4: Jalankan seluruh test_permissions.py, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_permissions.py -v`
Expected: semua PASS (59 tes)

- [ ] **Step 5: Commit**

```bash
git add lyra/permissions.py tests/test_permissions.py
git commit -m "feat: izinkan Claude menulis berkas tugas tanpa bertanya"
```

---

### Task 4: Sambungkan `vault` lewat `Telinga` dan `main.py` ✅ SELESAI

**Files:**
- Modify: `lyra/ear.py:169-190, 251-259`
- Modify: `lyra/main.py:102-103`
- Test: `tests/test_ear.py`

**Interfaces:**
- Consumes: `periksa(tool, args, proyek, vault)` dari Task 3
- Produces: `Telinga(..., vault=...)` — parameter baru, dipakai `tanya_izin()` secara internal. Task 7 tidak butuh ini secara langsung (main.py-nya sudah tersambung di sini).

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_ear.py`, setelah import yang sudah ada:

```python
async def test_tugas_diizinkan_tanpa_perlu_klien_terhubung():
    """Path tugas project aktif harus lolos seketika — tidak perlu menunggu
    klien menjawab dialog izin sama sekali."""
    vault = Path("C:/Users/ASUS/Documents/LYRA")
    proyek = Path("C:/Users/ASUS/LYRA")
    t = Telinga(port=PORT + 40, bahasa="id-ID", proyek=proyek, vault=vault)
    path = str(vault / "Tugas" / f"{proyek.name}.md")
    boleh, alasan = await t.tanya_izin("Write", {"file_path": path})
    assert boleh is True


async def test_tanpa_vault_tugas_tetap_ditanya():
    proyek = Path("C:/Users/ASUS/LYRA")
    t = Telinga(port=PORT + 41, bahasa="id-ID", proyek=proyek)
    path = str(Path("C:/Users/ASUS/Documents/LYRA") / "Tugas" /
               f"{proyek.name}.md")
    boleh, alasan = await t.tanya_izin("Write", {"file_path": path})
    assert boleh is False
    assert "tidak terbuka" in alasan.lower()
```

Tambahkan `from pathlib import Path` ke bagian import `tests/test_ear.py` kalau belum ada (cek dulu — belum ada berdasarkan isi berkas saat ini).

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ear.py -v -k tugas`
Expected: FAIL — `TypeError: Telinga.__init__() got an unexpected keyword argument 'vault'`

- [ ] **Step 3: Tambah parameter `vault` ke `Telinga`**

Di `lyra/ear.py`, ubah `__init__` (baris 170-182):

```python
    def __init__(self, port: int, bahasa: str, tombol: str = "hotkey",
                 proyek: Path | None = None, ucap=None,
                 vault: Path | None = None):
        self.port = port
        self.bahasa = bahasa
        self.tombol = tombol
        self.proyek = Path(proyek) if proyek else Path.cwd()
        self.vault = vault
        self.ucap = ucap                      # untuk mengumumkan permintaan izin
        self._klien = None
        self._server = None
        self._http: ThreadingHTTPServer | None = None
        self._masuk: asyncio.Queue[str] = asyncio.Queue()
        self._izin: dict[str, asyncio.Future] = {}
        self._nomor_izin = 0
```

Ubah pemanggilan `periksa()` di `tanya_izin()` (baris 258):

```python
        if periksa(tool, args, self.proyek, self.vault) is Keputusan.IZINKAN:
```

- [ ] **Step 4: Sambungkan dari `main.py`**

Di `lyra/main.py`, ubah konstruksi `Telinga(...)` (baris 102-103):

```python
    telinga = Telinga(konfig.port, konfig.bahasa, tombol=tombol,
                      proyek=konfig.proyek_aktif, vault=konfig.vault)
```

- [ ] **Step 5: Jalankan tes, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ear.py tests/test_alur.py -v`
Expected: semua PASS

- [ ] **Step 6: Commit**

```bash
git add lyra/ear.py lyra/main.py tests/test_ear.py
git commit -m "feat: sambungkan konfigurasi vault ke pemeriksaan izin"
```

---

### Task 5: System prompt gabungan (`agent.py`) ✅ SELESAI

**Files:**
- Modify: `lyra/agent.py:135-190`
- Modify: `.gitignore`
- Test: `tests/test_agent.py`

**Interfaces:**
- Consumes: `path_berkas_tugas(proyek, vault)` dari Task 1, `konfig.vault` dari Task 2
- Produces: berkas `config/watak_gabungan.md` (dibuat otomatis, gitignored), dirujuk oleh `--append-system-prompt-file` saat `konfig.vault` diset.

- [ ] **Step 1: Tulis tes yang gagal**

Ubah `KonfigPalsu` di `tests/test_agent.py` (baris 7-16) supaya menerima `vault`:

```python
class KonfigPalsu:
    model = "haiku"
    effort = "medium"
    batas_detik = 60
    port = 8765
    proyek_aktif = Path("C:/Users/ASUS/LYRA")

    def __init__(self, berkas_watak=None, sumber=None, vault=None):
        self.berkas_watak = berkas_watak
        self.sumber = sumber or Path("C:/Users/ASUS/LYRA/config/lyra.toml")
        self.vault = vault
```

Tambahkan tes baru di akhir berkas (butuh `tmp_path`, jadi jadikan `def` biasa bukan `async def` — fungsi yang diuji, `susun_perintah()`, tidak async):

```python
def test_tanpa_vault_prompt_gabungan_tidak_dibuat(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    konfig = KonfigPalsu(sumber=sumber, vault=None)
    Otak(konfig).susun_perintah()
    assert not (sumber.parent / "watak_gabungan.md").exists()


def test_vault_diset_prompt_gabungan_berisi_path_tugas(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()

    gabungan = sumber.parent / "watak_gabungan.md"
    assert gabungan.exists()
    isi = gabungan.read_text(encoding="utf-8")
    assert str(vault / "Tugas" / "LYRA.md") in isi


def test_vault_diset_folder_tugas_dibuat(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()
    assert (vault / "Tugas").is_dir()


def test_vault_diset_watak_asli_ikut_tergabung(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    berkas_watak = tmp_path / "watak.md"
    berkas_watak.write_text("Kamu LYRA, ceria.", encoding="utf-8")
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(berkas_watak=berkas_watak, sumber=sumber, vault=vault)
    Otak(konfig).susun_perintah()

    isi = (sumber.parent / "watak_gabungan.md").read_text(encoding="utf-8")
    assert "Kamu LYRA, ceria." in isi


def test_vault_diset_perintah_pakai_berkas_gabungan(tmp_path):
    sumber = tmp_path / "config" / "lyra.toml"
    vault = tmp_path / "vault"
    konfig = KonfigPalsu(sumber=sumber, vault=vault)
    perintah = Otak(konfig).susun_perintah()
    idx = perintah.index("--append-system-prompt-file")
    assert perintah[idx + 1] == str(sumber.parent / "watak_gabungan.md")
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v -k vault`
Expected: FAIL — `AttributeError` (KonfigPalsu belum punya `vault`) atau `AssertionError` (berkas gabungan belum pernah dibuat)

- [ ] **Step 3: Tambah pembuatan berkas gabungan di `agent.py`**

Tambahkan import setelah `from lyra.config import Konfigurasi` (baris 23):

```python
from lyra.tugas import path_berkas_tugas
```

Tambahkan method baru di kelas `Otak`, setelah `__init__` (setelah baris 145, sebelum `susun_perintah`):

```python
    def _siapkan_prompt(self) -> Path | None:
        """Tentukan berkas system-prompt yang dipakai untuk sesi ini.

        Tanpa vault Obsidian, berkas_watak dipakai apa adanya seperti
        sebelumnya. Dengan vault, watak.md digabung dengan instruksi
        tentang berkas tugas jadi satu berkas baru — konten dinamis tidak
        boleh lewat argumen baris perintah (lihat susun_perintah()).

        Dipanggil dari susun_perintah(), yang berarti berkas ini dibuat
        ulang setiap nyalakan()/mulai_baru() — termasuk saat project aktif
        berganti di masa depan.
        """
        if self.konfig.vault is None:
            return self.konfig.berkas_watak

        isi_watak = (self.konfig.berkas_watak.read_text(encoding="utf-8")
                    if self.konfig.berkas_watak else "")
        path_tugas = path_berkas_tugas(self.konfig.proyek_aktif,
                                       self.konfig.vault)
        path_tugas.parent.mkdir(parents=True, exist_ok=True)

        gabungan = f"""{isi_watak}

## Tugas

Kalau pengguna minta menambah, mengubah, menandai selesai, atau melihat
tugas project ini, gunakan berkas berikut (buat foldernya dulu kalau
belum ada, berkasnya sendiri boleh belum ada — berarti belum ada tugas):

    {path_tugas}

Formatnya checklist markdown:
    - [ ] (tinggi, 2026-09-04) fix bug login
    - [ ] (rendah) tulis dokumentasi
    - [x] (sedang) desain dashboard
    - [ ] tugas tanpa prioritas/tenggat pun boleh

Prioritas: tinggi / sedang / rendah. Tenggat (opsional, YYYY-MM-DD) hanya
ditulis kalau prioritas juga ditulis. Centang [x] kalau pengguna bilang
tugas itu selesai. Kalau pengguna cuma tanya tanpa minta diubah, cukup baca
dan jawab lewat suara — tidak perlu menulis apa pun.
"""
        berkas = Path(self.konfig.sumber).parent / "watak_gabungan.md"
        berkas.write_text(gabungan, encoding="utf-8")
        return berkas
```

Ubah baris pembangunan `watak` di `susun_perintah()` (baris 152-156):

```python
        berkas_prompt = self._siapkan_prompt()
        watak = (
            ["--append-system-prompt-file", str(berkas_prompt)]
            if berkas_prompt
            else []
        )
```

- [ ] **Step 4: Tambah `config/watak_gabungan.md` ke `.gitignore`**

Di `.gitignore`, tambahkan baris setelah `config/hook.settings.json`:

```
config/watak_gabungan.md
```

- [ ] **Step 5: Jalankan seluruh test_agent.py, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v`
Expected: semua PASS (26 tes)

- [ ] **Step 6: Commit**

```bash
git add lyra/agent.py tests/test_agent.py .gitignore
git commit -m "feat: ajarkan konvensi berkas tugas ke Claude lewat prompt gabungan"
```

---

### Task 6: `Tampilan.set_tugas()` (`ui.py`) ✅ SELESAI

**Files:**
- Modify: `lyra/ui.py:1-27`
- Test: `tests/test_ui.py`

**Interfaces:**
- Consumes: `Tugas` dataclass dari Task 1 (`lyra.tugas`)
- Produces: `Tampilan.set_tugas(daftar: list[Tugas]) -> None`, mengirim `{"tugas": [...]}` lewat `telinga.kirim()`. Dipakai Task 7 (`main.py`).

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan ke `tests/test_ui.py`:

```python
from datetime import date

from lyra.tugas import Tugas


async def test_tugas_dikirim_sebagai_dict_polos():
    t = TelingaPalsu()
    daftar = [
        Tugas(teks="fix bug", selesai=False, prioritas="tinggi",
              tenggat=date(2026, 9, 4), terlambat=False),
        Tugas(teks="selesai", selesai=True, prioritas=None,
              tenggat=None, terlambat=False),
    ]
    await Tampilan(t).set_tugas(daftar)
    assert t.terkirim == [{"tugas": [
        {"teks": "fix bug", "selesai": False, "prioritas": "tinggi",
         "tenggat": "2026-09-04", "terlambat": False},
        {"teks": "selesai", "selesai": True, "prioritas": None,
         "tenggat": None, "terlambat": False},
    ]}]


async def test_tugas_kosong_kirim_array_kosong():
    t = TelingaPalsu()
    await Tampilan(t).set_tugas([])
    assert t.terkirim == [{"tugas": []}]
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v -k tugas`
Expected: FAIL — `AttributeError: 'Tampilan' object has no attribute 'set_tugas'`

- [ ] **Step 3: Tambah method `set_tugas`**

Di `lyra/ui.py`, tambahkan import di baris 18 (ubah `from lyra import tts` jadi dua baris):

```python
from lyra import tts
from lyra.tugas import Tugas
```

Tambahkan method di kelas `Tampilan`, setelah `set_kaki` (setelah baris 67):

```python
    async def set_tugas(self, daftar: list[Tugas]) -> None:
        """Kirim daftar tugas ke halaman.

        Tiap Tugas diubah jadi dict polos — terutama `tenggat` yang berupa
        `date`, tidak bisa langsung lewat json.dumps.
        """
        await self.telinga.kirim({"tugas": [
            {
                "teks": t.teks,
                "selesai": t.selesai,
                "prioritas": t.prioritas,
                "tenggat": t.tenggat.isoformat() if t.tenggat else None,
                "terlambat": t.terlambat,
            }
            for t in daftar
        ]})
```

- [ ] **Step 4: Jalankan tes, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v`
Expected: semua PASS (9 tes)

- [ ] **Step 5: Commit**

```bash
git add lyra/ui.py tests/test_ui.py
git commit -m "feat: Tampilan.set_tugas mengirim daftar tugas ke halaman"
```

---

### Task 7: Segarkan panel tugas dari `main.py` ✅ SELESAI

**Files:**
- Modify: `lyra/main.py:1-23, 52-90, 155-168`
- Test: `tests/test_alur.py`

**Interfaces:**
- Consumes: `tugas.baca_tugas()` dari Task 1, `Tampilan.set_tugas()` dari Task 6, `konfig.vault` dari Task 2
- Produces: `satu_putaran()` dan `sapa_halaman()` memanggil `tampilan.set_tugas()` setelah setiap perintah dan saat halaman baru tersambung.

- [ ] **Step 1: Tulis tes yang gagal**

Di `tests/test_alur.py`, tambahkan `import asyncio` di baris paling atas (sebelum `from pathlib import Path`), dan tambahkan `vault = None` ke kelas `Konfig` (setelah baris `menit_kedaluwarsa = 15`):

```python
class Konfig:
    suara = "id-ID-ArdiNeural"
    proyek_aktif = Path("C:/Users/ASUS/LYRA")
    batas_detik = 60
    menit_kedaluwarsa = 15
    vault = None
```

Tambahkan recorder `set_tugas` ke `TampilanPalsu.__init__` (setelah baris `self.tumbuh, self.berpikir = [], []`):

```python
        self.tugas = []
```

dan method-nya (setelah `async def set_kaki(self, t): self.kaki.append(t)`):

```python
    async def set_tugas(self, daftar): self.tugas.append(daftar)
```

Tambahkan tes baru di akhir berkas:

```python
async def test_tugas_tidak_disegarkan_kalau_vault_tidak_diset(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, Konfig(), ucap, "halo")
    assert dipanggil == []
    assert tampilan.tugas == []


async def test_tugas_disegarkan_setelah_perintah_berhasil(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or ["palsu"])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    tampilan = TampilanPalsu()
    await satu_putaran(OtakPalsu(), tampilan, konfig, ucap, "halo")
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]
    assert tampilan.tugas == [["palsu"]]


async def test_tugas_disegarkan_setelah_timeout(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])

    class OtakTimeout:
        async def jalankan(self, perintah, saat_tumbuh=None, saat_berpikir=None):
            raise asyncio.TimeoutError()

    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakTimeout(), TampilanPalsu(), konfig, ucap, "halo")
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]


async def test_tugas_disegarkan_setelah_otak_gagal(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakMeledak(), TampilanPalsu(), konfig, ucap, "halo")
    assert dipanggil == [(konfig.proyek_aktif, konfig.vault)]


async def test_tugas_tidak_disegarkan_kalau_suara_kosong(monkeypatch):
    dipanggil = []
    monkeypatch.setattr(lyra.main.tugas, "baca_tugas",
                        lambda p, v: dipanggil.append((p, v)) or [])
    konfig = Konfig()
    konfig.vault = Path("C:/Users/ASUS/Documents/LYRA")
    _, ucap = perekam()
    await satu_putaran(OtakPalsu(), TampilanPalsu(), konfig, ucap, "   ")
    assert dipanggil == []
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_alur.py -v -k tugas`
Expected: FAIL — `AttributeError: module 'lyra.main' has no attribute 'tugas'`

- [ ] **Step 3: Tambah helper dan panggil di titik yang tepat**

Di `lyra/main.py`, tambahkan import setelah `from lyra.hotkey import Pendengar` (baris 12):

```python
from lyra import tugas
```

Tambahkan fungsi baru setelah `sesi_kedaluwarsa()` (setelah baris 49, sebelum `satu_putaran`):

```python
async def _segarkan_tugas(tampilan, konfig) -> None:
    """Baca ulang berkas tugas project aktif dan kirim ke halaman.

    Dipanggil setelah setiap perintah — berhasil, gagal, atau kehabisan
    waktu — supaya panel selalu mencerminkan isi berkas terbaru. Tidak
    melakukan apa-apa kalau fitur Tugas tidak diaktifkan, supaya perilaku
    LYRA benar-benar tidak berubah saat konfig.vault kosong.
    """
    if konfig.vault is None:
        return
    daftar = tugas.baca_tugas(konfig.proyek_aktif, konfig.vault)
    await tampilan.set_tugas(daftar)
```

Ubah `satu_putaran()` (baris 52-90) — tambahkan panggilan `_segarkan_tugas` di tiga titik keluar (timeout, exception, sukses):

```python
async def satu_putaran(otak, tampilan, konfig, ucap, teks: str) -> None:
    """Kerjakan satu perintah lalu jawab.

    Menerima teks yang sudah terdengar, dari jalur mana pun — hotkey maupun
    tombol di halaman. Tidak boleh melempar keluar: apa pun yang gagal,
    LYRA harus kembali menunggu pemicu berikutnya.
    """
    if not teks.strip():
        await tampilan.set_status("tidak terdengar", "diam")
        await ucap("Tidak terdengar.", konfig.suara)
        return

    await tampilan.set_dengar(teks)
    await tampilan.set_status("mengerjakan", "kerja")
    _catat(f"DENGAR: {teks}")

    try:
        hasil = await otak.jalankan(
            teks,
            saat_tumbuh=tampilan.set_tumbuh,
            saat_berpikir=tampilan.set_berpikir,
        )
    except asyncio.TimeoutError:
        await tampilan.set_status("terlalu lama", "gagal")
        await ucap("Perintahnya terlalu lama, saya hentikan.", konfig.suara)
        _catat("GAGAL: batas waktu habis")
        await _segarkan_tugas(tampilan, konfig)
        return
    except Exception as e:
        await tampilan.set_status("gagal", "gagal")
        await tampilan.set_detail(repr(e))
        await ucap("Ada yang gagal, detailnya di layar.", konfig.suara)
        _catat(f"GAGAL: {e!r}")
        await _segarkan_tugas(tampilan, konfig)
        return

    await tampilan.set_jawaban(hasil.ringkasan)
    await tampilan.set_detail(hasil.detail or "(tidak ada detail)")
    await tampilan.set_status("siap", "diam")
    _catat(f"HASIL: {hasil.ringkasan}")
    await ucap(hasil.ringkasan, konfig.suara)
    await _segarkan_tugas(tampilan, konfig)
```

Ubah `sapa_halaman()` di dalam `jalankan()` (baris 155-166) — kirim tugas sekali saat halaman baru tersambung:

```python
    async def sapa_halaman():
        pernah = False
        while True:
            if telinga.terhubung and not pernah:
                await tampilan.set_kaki(
                    f"{konfig.proyek_aktif.name} · {konfig.model} · {tombol}"
                )
                await tampilan.set_status("siap", "diam")
                await _segarkan_tugas(tampilan, konfig)
                pernah = True
            elif not telinga.terhubung:
                pernah = False
            await asyncio.sleep(1)
```

- [ ] **Step 4: Jalankan seluruh test_alur.py, pastikan semua lulus**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_alur.py -v`
Expected: semua PASS (17 tes)

- [ ] **Step 5: Jalankan seluruh test suite, pastikan tidak ada yang rusak**

Run: `.\.venv\Scripts\python.exe -m pytest -v`
Expected: semua PASS

- [ ] **Step 6: Commit**

```bash
git add lyra/main.py tests/test_alur.py
git commit -m "feat: segarkan panel tugas setelah setiap perintah"
```

---

### Task 8: Panel tugas di `ear_page.html` ✅ SELESAI

**Files:**
- Modify: `lyra/ear_page.html`

**Interfaces:**
- Consumes: pesan `{"tugas": [...]}` dari Task 6/7 lewat WebSocket yang sudah ada
- Produces: elemen `#tugasPanel` yang tampil/sembunyi sesuai isi pesan. Tidak ada interface Python lain yang bergantung pada task ini.

Halaman ini tidak terjangkau pytest (lihat CLAUDE.md) — diverifikasi dengan Chrome headless lewat DevTools Protocol, pola yang sama dipakai untuk fitur tampilan sebelumnya di project ini.

- [ ] **Step 1: Tambah CSS panel**

Di `lyra/ear_page.html`, tambahkan blok CSS baru setelah blok `/* ---------- jalur sinyal ---------- */` berakhir (setelah baris 315, sebelum `/* ---------- percakapan ---------- */` baris 317):

```css
  /* ---------- panel tugas ---------- */
  /* Tugas coding project aktif, tersimpan di vault Obsidian dan diedit
     lewat suara/Claude — bukan diklik di sini. Panel ini murni menampilkan. */

  .tugas-panel {
    flex: none;
    max-width: 720px; width: 100%; margin: 0 auto;
    padding: .8rem 0;
    border-bottom: 1px solid var(--garis);
  }
  .tugas-judul {
    font-size: 9px; letter-spacing: .22em; text-transform: uppercase;
    color: var(--samar);
    margin-bottom: .6rem;
  }
  .tugas-baris {
    display: flex; align-items: baseline; gap: .6rem;
    font-size: 13px; line-height: 1.6;
    color: var(--tulang);
  }
  .tugas-baris.selesai {
    color: var(--samar);
    text-decoration: line-through;
  }
  .tugas-baris.terlambat {
    color: var(--merah);
  }
  .tugas-teks { flex: 1; min-width: 0; }
  .tugas-prioritas {
    font-size: 9px; letter-spacing: .12em; text-transform: uppercase;
    color: var(--emas); flex: none;
  }
```

- [ ] **Step 2: Tambah placeholder HTML**

Sisipkan `<div class="tugas-panel">` setelah `.jalur` ditutup (setelah baris 582 `</div>`, sebelum `<div class="isi">` baris 584):

```html
  <div class="tugas-panel" id="tugasPanel" hidden>
    <div class="tugas-judul" id="tugasJudul"></div>
    <div id="tugasDaftar"></div>
  </div>
```

- [ ] **Step 3: Tambah referensi elemen dan fungsi render**

Tambahkan tiga `const` baru di blok deklarasi awal script (setelah baris `const hudTgl = document.getElementById('hudTgl');`):

```javascript
  const tugasPanel  = document.getElementById('tugasPanel');
  const tugasJudul  = document.getElementById('tugasJudul');
  const tugasDaftar = document.getElementById('tugasDaftar');
```

Tambahkan fungsi `gambarTugas` setelah fungsi `gambarEq` selesai (setelah blok `if (!DIAM_GERAK) { ... } else { gambarEq(0); }`):

```javascript
  function gambarTugas(daftar) {
    if (!daftar || daftar.length === 0) {
      tugasPanel.hidden = true;
      tugasDaftar.innerHTML = '';
      return;
    }
    const selesai = daftar.filter(t => t.selesai).length;
    tugasJudul.textContent = `TUGAS · ${selesai}/${daftar.length} selesai`;
    tugasDaftar.innerHTML = '';
    for (const t of daftar) {
      const baris = document.createElement('div');
      baris.className = 'tugas-baris' +
        (t.selesai ? ' selesai' : '') +
        (t.terlambat ? ' terlambat' : '');
      const teks = document.createElement('span');
      teks.className = 'tugas-teks';
      teks.textContent = (t.selesai ? '● ' : '○ ') + t.teks;
      baris.append(teks);
      if (t.prioritas) {
        const label = document.createElement('span');
        label.className = 'tugas-prioritas';
        label.textContent = t.prioritas;
        baris.append(label);
      }
      tugasDaftar.append(baris);
    }
    tugasPanel.hidden = false;
  }
```

- [ ] **Step 4: Sambungkan ke `ws.onmessage`**

Tambahkan satu baris di `ws.onmessage`, setelah `if (d.jawaban) selesaikan(d.jawaban);`:

```javascript
      if (d.tugas !== undefined) gambarTugas(d.tugas);
```

- [ ] **Step 5: Verifikasi dengan Chrome headless**

Simpan skrip berikut ke scratchpad (misal `verifikasi_tugas.py`), sesuaikan path Chrome kalau beda:

```python
"""Verifikasi panel tugas: kirim {tugas: [...]} lewat Telinga asli, periksa
DOM-nya lewat Chrome headless. Bukan bagian test suite — dijalankan manual."""
import asyncio
import json
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r"C:\Users\ASUS\jarvis")
from websockets.asyncio.client import connect

from lyra.ear import Telinga

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE = r"C:\Users\ASUS\AppData\Local\Temp\verifikasi_tugas"


def bunuh(proc):
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                   capture_output=True)


async def utama():
    telinga = Telinga(port=8795, bahasa="id-ID")
    await telinga.mulai()

    proc = subprocess.Popen([
        CHROME, "--headless=new", "--disable-gpu", "--enable-unsafe-swiftshader",
        "--no-sandbox", "--no-first-run", "--window-size=1000,800",
        "--remote-debugging-port=9360", f"--user-data-dir={BASE}",
        "http://127.0.0.1:8796/",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    target = None
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:9360/json", timeout=1) as r:
                for t in json.load(r):
                    if t.get("type") == "page" and "8796" in t.get("url", ""):
                        target = t
                        break
            if target:
                break
        except Exception:
            pass
        await asyncio.sleep(0.5)

    n = [0]
    async with connect(target["webSocketDebuggerUrl"], max_size=None) as cdp:
        async def baca(ekspresi):
            n[0] += 1
            nid = n[0]
            await cdp.send(json.dumps({"id": nid, "method": "Runtime.evaluate",
                                       "params": {"expression": ekspresi,
                                                  "returnByValue": True}}))
            batas = time.time() + 8
            while time.time() < batas:
                d = json.loads(await cdp.recv())
                if d.get("id") == nid:
                    return d["result"]["result"].get("value")
            return None

        await baca("1")  # pastikan Runtime siap sebelum enable eksplisit
        for _ in range(40):
            if telinga.terhubung:
                break
            await asyncio.sleep(0.25)
        await asyncio.sleep(1)

        tersembunyi = await baca(
            "document.getElementById('tugasPanel').hidden")
        print("panel tersembunyi tanpa data:", tersembunyi)
        assert tersembunyi is True

        await telinga.kirim({"tugas": [
            {"teks": "fix bug login", "selesai": False, "prioritas": "tinggi",
             "tenggat": "2026-09-04", "terlambat": False},
            {"teks": "tugas lewat tenggat", "selesai": False,
             "prioritas": "rendah", "tenggat": "2020-01-01", "terlambat": True},
            {"teks": "sudah beres", "selesai": True, "prioritas": None,
             "tenggat": None, "terlambat": False},
        ]})
        await asyncio.sleep(1)

        tampil = await baca("!document.getElementById('tugasPanel').hidden")
        judul = await baca("document.getElementById('tugasJudul').textContent")
        jumlah_baris = await baca(
            "document.querySelectorAll('.tugas-baris').length")
        ada_terlambat = await baca(
            "!!document.querySelector('.tugas-baris.terlambat')")
        ada_selesai = await baca(
            "!!document.querySelector('.tugas-baris.selesai')")

        print("panel tampil dengan data:", tampil)
        print("judul:", judul)
        print("jumlah baris:", jumlah_baris)
        print("ada kelas terlambat:", ada_terlambat)
        print("ada kelas selesai:", ada_selesai)

        assert tampil is True
        assert "1/3" in judul
        assert jumlah_baris == 3
        assert ada_terlambat is True
        assert ada_selesai is True

        await telinga.kirim({"tugas": []})
        await asyncio.sleep(0.5)
        tersembunyi_lagi = await baca(
            "document.getElementById('tugasPanel').hidden")
        print("panel tersembunyi lagi setelah array kosong:", tersembunyi_lagi)
        assert tersembunyi_lagi is True

    bunuh(proc)
    await telinga.tutup()
    print("\nSEMUA VERIFIKASI LULUS")


asyncio.run(utama())
```

Catatan: skrip ini membuka halaman di `http://127.0.0.1:8796/` (port + 1 dari 8795) — pastikan `Telinga(port=8795, ...)` dan URL-nya cocok.

Run: `.\.venv\Scripts\python.exe verifikasi_tugas.py`
Expected: semua baris `assert` lulus, keluaran diakhiri `SEMUA VERIFIKASI LULUS`

- [ ] **Step 6: Bersihkan proses Chrome sisa**

Run (PowerShell): `Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue`

- [ ] **Step 7: Commit**

```bash
git add lyra/ear_page.html
git commit -m "feat: panel tugas di halaman LYRA"
```

---

### Task 9: Dokumentasi dan aktivasi ✅ SELESAI (Step 6 menunggu Anda)

**Files:**
- Modify: `CLAUDE.md`
- Modify: `config/lyra.toml` (berkas konfigurasi nyata milik pengguna)

**Interfaces:**
- Tidak menghasilkan interface baru — task penutup yang menyalakan fitur untuk pemakaian sungguhan dan mencatat keputusan untuk sesi mendatang.

- [ ] **Step 1: Tambah baris ke tabel struktur di CLAUDE.md**

Tambahkan baris baru di tabel "Struktur", setelah baris `| lyra/ui.py | ... |`:

```markdown
| `lyra/tugas.py` | Parser tugas coding — baca/urai checklist markdown dari vault Obsidian |
```

- [ ] **Step 2: Tambah entri keputusan baru**

Tambahkan di bagian "Keputusan yang JANGAN dibongkar tanpa alasan baru", setelah entri terakhir tentang penjaga laju:

```markdown
**Vault Obsidian untuk Tugas hanya membebaskan SATU berkas, bukan seluruh
vault.** `permissions.py` punya `_tugas_diizinkan()` yang mencocokkan path
persis `<vault>/Tugas/<project>.md` lewat `path_berkas_tugas()` di
`lyra/tugas.py` — bukan "di dalam folder Tugas manapun" apalagi "di dalam
vault manapun". Vault berisi catatan pribadi lain yang harus tetap
ditanyakan. Setting-nya `[lyra] vault` (bukan `[tugas] vault`) karena vault
ini dipakai bersama sub-project masa depan (kalender, project tracker),
bukan milik fitur Tugas semata — lihat
`docs/superpowers/specs/2026-09-03-tugas-obsidian-design.md`.
```

- [ ] **Step 3: Aktifkan fitur di konfigurasi nyata**

Baca `config/lyra.toml` untuk memastikan belum ada section `[lyra]`, lalu tambahkan di akhir berkas:

```toml

[lyra]
vault = "C:/Users/ASUS/Documents/LYRA"
```

- [ ] **Step 4: Jalankan seluruh test suite terakhir kali**

Run: `.\.venv\Scripts\python.exe -m pytest -v`
Expected: semua PASS

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md config/lyra.toml
git commit -m "docs: catat keputusan vault Tugas, aktifkan fitur di konfigurasi"
```

- [ ] **Step 6: Verifikasi manual oleh pengguna**

Bukan langkah otomatis — perlu suara sungguhan:

1. Restart LYRA (tutup jendela `mulai.bat` yang lama, klik dua kali lagi).
2. Refresh tab Chrome-nya.
3. Ucapkan: *"tambah tugas coba fitur baru prioritas tinggi"*.
4. Periksa panel baru muncul di bawah jejak DENGAR/PAHAMI/KERJAKAN.
5. Periksa berkasnya ada di `C:\Users\ASUS\Documents\LYRA\Tugas\JARVIS.md`
   (nama `JARVIS.md`, bukan `jarvis.md` — mengikuti huruf besar yang
   memang tertulis di `[proyek] aktif` pada `config/lyra.toml` saat ini).
6. Buka Obsidian, arahkan ke folder `C:\Users\ASUS\Documents\LYRA` sebagai
   vault baru (kalau belum), lihat tugasnya muncul sebagai checklist.

"""Ubah halaman hidup jadi teks yang cukup kecil untuk dikirim tiap langkah.

KENAPA ADA: HTML mentah satu halaman YouTube berukuran puluhan ribu token.
Dikirim delapan kali per perintah, fitur otomasi web mati sebelum lahir. Modul
ini memungut yang perlu saja — elemen yang terlihat dan bisa disentuh — lalu
memberinya NOMOR.

Nomor, bukan selector. Model hanya boleh menyebut angka dari daftar yang LYRA
sendiri susun, jadi ia tidak punya cara menyentuh elemen yang tidak
ditawarkan. Batas yang sama persis dengan daftar [aplikasi] di buka.py, tempat
model hanya boleh menyebut kunci dan tidak pernah path.

Isi halaman adalah masukan TAK TEPERCAYA — ditulis siapa saja di internet,
lalu ditempelkan ke dalam prompt. Semua yang keluar dari sini sudah
dibersihkan.

Modul ini tidak menyentuh browser sama sekali: teks masuk, teks keluar. Itu
yang membuatnya seluruhnya terjangkau pytest, sementara chrome.py tidak.
"""
from __future__ import annotations

# Snapshot besar adalah snapshot yang mahal, dan yang mahal diulang sampai
# delapan kali per perintah. Angka-angka ini yang menjaganya tetap kecil.
BATAS_ELEMEN = 40
BATAS_LABEL = 80
BATAS_TEKS = 600

# Alasannya sama persis dengan _BERBAHAYA di aplikasi.py: karakter ini bisa
# menutup blok data lebih awal atau menyamar jadi penanda, sehingga teks
# pilihan orang lain terbaca sebagai perintah. Di sini taruhannya lebih tinggi
# daripada di sana — yang menulisnya bukan pemasang program yang kebetulan
# kreatif, tapi situs mana pun yang dibuka pengemudi.
_BERBAHAYA = str.maketrans({c: " " for c in "<>[]\r\n"})

# Kolom yang TIDAK PERNAH dinomori. Ini bukan penyaring yang bisa gagal —
# yang tidak bernomor memang tidak ada di daftar, jadi model tidak punya cara
# menyebutnya. Pengguna login sendiri sekali di profil LYRA; LYRA tidak pernah
# memegang kredensial apa pun. Lihat spec bagian 5.1.
_TIPE_TERLARANG = {"password"}
_AUTOCOMPLETE_TERLARANG = ("cc-number", "cc-csc", "cc-exp", "cc-name",
                           "current-password", "new-password")
_KATA_TERLARANG = ("sandi", "password", "passwd", "cvv", "cvc", "kartu",
                   "card", "pin")


def bersihkan(teks: str, batas: int = BATAS_LABEL) -> str:
    """Buat teks aman ditaruh di dalam blok <data-web>, lalu potong.

    Baris baru ikut dibuang, bukan cuma kurung siku: satu elemen harus tetap
    satu baris, kalau tidak penomorannya kacau dan model bisa disesatkan
    menyebut nomor yang salah.
    """
    return " ".join(str(teks).translate(_BERBAHAYA).split())[:batas].strip()


def _terlarang(el: dict) -> bool:
    if str(el.get("tipe", "")).lower() in _TIPE_TERLARANG:
        return True
    auto = str(el.get("autocomplete", "")).lower()
    if any(a in auto for a in _AUTOCOMPLETE_TERLARANG):
        return True
    # Nama dan label diperiksa bersama, dan sebagai potongan, bukan kata utuh.
    # Situs menamai kolomnya semaunya dan sebagian tidak memakai type=password
    # sama sekali. Kelewat waspada di sini cuma berarti satu kolom tidak bisa
    # diisi; kelewat longgar berarti LYRA mengetik sandi ke halaman.
    gabungan = f"{el.get('nama', '')} {el.get('label', '')}".lower()
    return any(k in gabungan for k in _KATA_TERLARANG)


def susun(url: str, judul: str, elemen: list[dict],
          teks: str) -> tuple[str, list[dict]]:
    """Susun blok <data-web> dan kembalikan elemen yang benar-benar dinomori.

    Daftar kedua itu yang dipakai chrome.py menerjemahkan "[KLIK 3]" jadi klik
    sungguhan: nomor 3 berarti indeks 2. Keduanya WAJIB datang dari saringan
    yang sama — kalau penomoran di teks dan urutan daftar bisa berbeda,
    model akan mengklik elemen yang salah tanpa ada yang terlihat gagal.
    """
    dipakai = [e for e in elemen if not _terlarang(e)][:BATAS_ELEMEN]

    baris = [
        "<data-web>",
        f"url: {bersihkan(url, 200)}",
        f"judul: {bersihkan(judul, 120)}",
    ]
    for i, el in enumerate(dipakai, start=1):
        jenis = bersihkan(el.get("jenis", "elemen"), 20)
        label = bersihkan(el.get("label", ""))
        nilai = bersihkan(el.get("nilai", ""), 40)
        ekor = f" ({nilai})" if nilai else ""
        baris.append(f'[{i}] {jenis} "{label}"{ekor}')
    if teks:
        baris.append(f"teks: {bersihkan(teks, BATAS_TEKS)}")
    baris.append("</data-web>")
    return "\n".join(baris), dipakai


# Disuntikkan lewat Runtime.evaluate. Memulangkan JSON, bukan objek DOM — CDP
# tidak bisa menyeberangkan yang kedua.
#
# HANYA yang terlihat di viewport. Seluruh DOM YouTube ribuan elemen, dan
# model tidak bisa mengklik yang tidak terlihat juga. Penyaringan berat
# dilakukan di sini, di dalam halaman, supaya yang menyeberang sudah sedikit.
#
# Penentuan mana yang boleh dinomori TIDAK dilakukan di sini melainkan di
# susun(): aturan sandi dan kartu harus bisa diuji pytest, dan JS ini tidak
# terjangkau pytest sama sekali.
SKRIP_PUNGUT = r"""
(() => {
  const PILIH = 'a,button,input,textarea,select,[role=button],[role=link]';
  const terlihat = (e, r) => {
    if (r.width < 4 || r.height < 4) return false;
    if (r.bottom < 0 || r.top > innerHeight) return false;
    // Batas mendatar sama pentingnya: menu seluler dan slide karosel sering
    // diparkir di left:-9999px dengan ukuran normal. Tanpa pemeriksaan ini
    // mereka ikut bernomor, memakan jatah 40 elemen, dan "diklik" di
    // koordinat negatif — model mengira sudah mengklik dan langkahnya habis.
    if (r.right < 0 || r.left > innerWidth) return false;
    const g = getComputedStyle(e);
    return g.visibility !== 'hidden' && g.display !== 'none';
  };
  const jenisnya = (e) => {
    const t = e.tagName.toLowerCase();
    if (t === 'a') return 'tautan';
    if (t === 'select') return 'pilihan';
    if (t === 'textarea') return 'kolom-teks';
    if (t === 'input') {
      const ti = (e.type || 'text').toLowerCase();
      if (ti === 'checkbox' || ti === 'radio') return 'centang';
      if (ti === 'submit' || ti === 'button') return 'tombol';
      return 'kolom-teks';
    }
    return 'tombol';
  };
  const labelnya = (e) => (
    e.getAttribute('aria-label') || e.placeholder || e.title ||
    (e.innerText || '').trim() || e.value || e.name || ''
  );
  const elemen = [];
  for (const e of document.querySelectorAll(PILIH)) {
    const r = e.getBoundingClientRect();
    if (!terlihat(e, r)) continue;
    elemen.push({
      tag: e.tagName.toLowerCase(),
      jenis: jenisnya(e),
      label: String(labelnya(e)).slice(0, 200),
      tipe: (e.type || '').toLowerCase(),
      autocomplete: (e.getAttribute('autocomplete') || '').toLowerCase(),
      nama: String(e.name || e.id || '').toLowerCase(),
      nilai: e.value ? String(e.value).slice(0, 60) : '',
      href: e.href || '',
      x: Math.round(r.left + r.width / 2),
      y: Math.round(r.top + r.height / 2)
    });
    if (elemen.length >= 200) break;
  }
  return JSON.stringify({
    url: location.href,
    judul: document.title,
    elemen: elemen,
    teks: (document.body ? document.body.innerText : '').slice(0, 2000)
  });
})()
"""

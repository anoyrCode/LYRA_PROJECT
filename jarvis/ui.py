"""Jendela status JARVIS.

Tidak ada dialog konfirmasi: keamanannya memakai daftar putih, jadi aksi
berbahaya memang tidak tersedia dan tidak ada yang perlu ditanyakan.
Lihat spesifikasi 5.6 dan spikes/HASIL.md.

Catatan desain. Jendela ini menampilkan satu hal yang berubah terus — keadaan
— jadi bentuknya mengikuti alat, bukan dokumen: panel gelap tanpa bingkai
dengan lampu status yang berdenyut saat mendengar.

Tipografinya membedakan siapa yang bicara. Teks mesin (status, log, kaki
jendela) memakai Cascadia Mono huruf besar berjarak lebar; kata-kata yang
Anda ucapkan memakai Sitka Heading, serif yang dirancang untuk dibaca. Jadi
sekilas pandang sudah jelas mana ucapan Anda dan mana laporan mesin.
"""
from __future__ import annotations

import tkinter as tk

BATAS_DENGAR = 120

# Palet konsol studio: hitam kecokelatan hangat, bukan hitam kebiruan yang
# jadi bawaan hampir semua aplikasi gelap.
PANEL = "#191714"
PANEL2 = "#221F1B"
RULE = "#322D27"
BONE = "#EDE6D9"
DIM = "#8B8175"
AMBER = "#E9A13B"      # mendengar
SAGE = "#7FA06B"       # siap
RUST = "#C2603B"       # gagal

WARNA_KEADAAN = {
    "diam": SAGE,
    "dengar": AMBER,
    "kerja": AMBER,
    "gagal": RUST,
}

MONO = "Cascadia Mono"
SERIF = "Sitka Heading"


def potong(teks: str, batas: int) -> str:
    """Potong teks panjang agar muat di label."""
    if len(teks) <= batas:
        return teks
    return teks[: batas - 1] + "…"


def campur(depan: str, belakang: str, bagian: float) -> str:
    """Campur dua warna hex. Dipakai membuat halo lampu, karena kanvas tkinter
    tidak punya transparansi per-objek."""
    d = [int(depan[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(belakang[i:i + 2], 16) for i in (1, 3, 5)]
    c = [round(x * bagian + y * (1 - bagian)) for x, y in zip(d, b)]
    return "#%02x%02x%02x" % tuple(c)


class Jendela:
    """Panel status tanpa bingkai, selalu di atas."""

    LEBAR, TINGGI = 470, 350

    def __init__(self):
        self.akar = tk.Tk()
        self.akar.title("JARVIS")
        self.akar.overrideredirect(True)          # buang bingkai Windows
        self.akar.attributes("-topmost", True)
        self.akar.geometry(f"{self.LEBAR}x{self.TINGGI}+48+48")
        self.akar.configure(bg=RULE)              # jadi garis tepi 1px

        self._keadaan = "diam"
        self._denyut = 0.0
        self._naik = True
        self._detik = None                        # penghitung saat bekerja
        self._geser = (0, 0)

        luar = tk.Frame(self.akar, bg=PANEL)
        luar.pack(fill="both", expand=True, padx=1, pady=1)

        self._bangun_kepala(luar)
        self._garis(luar)
        self._bangun_ucapan(luar)
        self._garis(luar)
        self._bangun_detail(luar)
        self._garis(luar)
        self._bangun_kaki(luar)

        self._gambar_lampu()
        self._animasi()

    # ---------- bagian-bagian ----------

    def _garis(self, induk):
        tk.Frame(induk, bg=RULE, height=1).pack(fill="x")

    def _bangun_kepala(self, induk):
        kepala = tk.Frame(induk, bg=PANEL)
        kepala.pack(fill="x", padx=16, pady=(14, 12))

        self.lampu = tk.Canvas(kepala, width=22, height=22, bg=PANEL,
                               highlightthickness=0)
        self.lampu.pack(side="left")

        self.status = tk.Label(
            kepala, text="SIAP", fg=BONE, bg=PANEL,
            font=(MONO, 10, "bold"), anchor="w",
        )
        self.status.pack(side="left", padx=(10, 0))

        self.tutup = tk.Label(kepala, text="×", fg=DIM, bg=PANEL,
                              font=(MONO, 14), cursor="hand2")
        self.tutup.pack(side="right")
        self.tutup.bind("<Button-1>", lambda e: self.akar.destroy())
        self.tutup.bind("<Enter>", lambda e: self.tutup.config(fg=RUST))
        self.tutup.bind("<Leave>", lambda e: self.tutup.config(fg=DIM))

        self.jam = tk.Label(kepala, text="", fg=DIM, bg=PANEL,
                            font=(MONO, 10))
        self.jam.pack(side="right", padx=(0, 14))

        # Tanpa bingkai Windows, jendela digeser lewat header.
        for w in (kepala, self.status):
            w.bind("<Button-1>", self._mulai_geser)
            w.bind("<B1-Motion>", self._geser_ke)

    def _bangun_ucapan(self, induk):
        kotak = tk.Frame(induk, bg=PANEL)
        kotak.pack(fill="x", padx=16, pady=16)
        # Serif, ukuran besar: ini kata-kata manusia, bukan laporan mesin.
        self.dengar = tk.Label(
            kotak, text="Tekan hotkey lalu bicara.", fg=DIM, bg=PANEL,
            font=(SERIF, 13), anchor="w", justify="left",
            wraplength=self.LEBAR - 40,
        )
        self.dengar.pack(fill="x")

    def _bangun_detail(self, induk):
        kotak = tk.Frame(induk, bg=PANEL2)
        kotak.pack(fill="both", expand=True)
        self.detail = tk.Text(
            kotak, bg=PANEL2, fg=DIM, font=(MONO, 9), wrap="word",
            relief="flat", height=8, padx=16, pady=12,
            insertbackground=BONE, selectbackground=RULE,
        )
        self.detail.pack(fill="both", expand=True)
        self.detail.configure(state="disabled")

    def _bangun_kaki(self, induk):
        kaki = tk.Frame(induk, bg=PANEL)
        kaki.pack(fill="x", padx=16, pady=9)
        self.kaki = tk.Label(kaki, text="JARVIS", fg=RULE, bg=PANEL,
                             font=(MONO, 8), anchor="w")
        self.kaki.pack(fill="x")

    # ---------- lampu ----------

    def _gambar_lampu(self):
        """Lampu dengan halo. Halo dibuat dari lingkaran bertumpuk yang
        warnanya makin mendekati panel, karena kanvas tidak punya alpha."""
        self.lampu.delete("all")
        warna = WARNA_KEADAAN.get(self._keadaan, SAGE)
        pusat, r_inti = 11, 3.5
        # denyut hanya saat mendengar; selain itu halo tetap
        kuat = 0.35 + 0.65 * self._denyut if self._keadaan == "dengar" else 0.45

        for i in range(6, 0, -1):
            r = r_inti + i * 1.4
            bagian = (1 - i / 7) * kuat
            self.lampu.create_oval(
                pusat - r, pusat - r, pusat + r, pusat + r,
                fill=campur(warna, PANEL, bagian * 0.5), outline="",
            )
        self.lampu.create_oval(
            pusat - r_inti, pusat - r_inti, pusat + r_inti, pusat + r_inti,
            fill=warna, outline="",
        )

    def _animasi(self):
        if self._keadaan == "dengar":
            langkah = 0.09
            self._denyut += langkah if self._naik else -langkah
            if self._denyut >= 1:
                self._denyut, self._naik = 1, False
            elif self._denyut <= 0:
                self._denyut, self._naik = 0, True
            self._gambar_lampu()

        if self._detik is not None:
            self._detik += 0.06
            self.jam.config(text=f"{int(self._detik) // 60}:{int(self._detik) % 60:02d}")

        try:
            self.akar.after(60, self._animasi)
        except tk.TclError:
            pass          # jendela sudah ditutup

    # ---------- geser ----------

    def _mulai_geser(self, e):
        self._geser = (e.x_root - self.akar.winfo_x(),
                       e.y_root - self.akar.winfo_y())

    def _geser_ke(self, e):
        self.akar.geometry(f"+{e.x_root - self._geser[0]}+{e.y_root - self._geser[1]}")

    # ---------- antarmuka publik ----------

    def set_status(self, teks: str, keadaan: str = "diam") -> None:
        self._keadaan = keadaan
        if keadaan == "kerja":
            if self._detik is None:
                self._detik = 0.0
        else:
            self._detik = None
            self.jam.config(text="")
        self.status.config(text=teks.upper(),
                           fg=BONE if keadaan != "gagal" else RUST)
        self._gambar_lampu()
        self.akar.update_idletasks()

    def set_dengar(self, teks: str) -> None:
        if teks:
            self.dengar.config(text=f"“{potong(teks, BATAS_DENGAR)}”", fg=BONE)
        else:
            self.dengar.config(text="Tekan hotkey lalu bicara.", fg=DIM)
        self.akar.update_idletasks()

    def set_detail(self, teks: str) -> None:
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", teks)
        self.detail.configure(state="disabled")
        self.akar.update_idletasks()

    def set_kaki(self, teks: str) -> None:
        self.kaki.config(text=teks)
        self.akar.update_idletasks()

    def jalankan(self) -> None:
        self.akar.mainloop()

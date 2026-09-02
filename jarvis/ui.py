"""Jendela status kecil yang selalu di atas.

Tidak ada dialog konfirmasi: keamanannya memakai daftar putih, jadi aksi
berbahaya memang tidak tersedia dan tidak ada yang perlu ditanyakan.
Lihat spesifikasi 5.6 dan spikes/HASIL.md.
"""
from __future__ import annotations

import tkinter as tk

BATAS_DENGAR = 90


def potong(teks: str, batas: int) -> str:
    """Potong teks panjang agar muat di label satu baris."""
    if len(teks) <= batas:
        return teks
    return teks[: batas - 1] + "…"


class Jendela:
    """Jendela kecil selalu-di-atas yang menampilkan keadaan dan detail."""

    def __init__(self):
        self.akar = tk.Tk()
        self.akar.title("JARVIS")
        self.akar.geometry("440x320+40+40")
        self.akar.attributes("-topmost", True)
        self.akar.configure(bg="#0f1115")

        self.status = tk.Label(
            self.akar, text="siap", fg="#6c7686", bg="#0f1115",
            font=("Segoe UI", 11), anchor="w",
        )
        self.status.pack(fill="x", padx=12, pady=(12, 4))

        self.dengar = tk.Label(
            self.akar, text="", fg="#88c0d0", bg="#0f1115",
            font=("Segoe UI", 10), anchor="w", wraplength=410, justify="left",
        )
        self.dengar.pack(fill="x", padx=12, pady=4)

        self.detail = tk.Text(
            self.akar, bg="#141821", fg="#d8dee9", font=("Consolas", 9),
            wrap="word", relief="flat", height=12,
        )
        self.detail.pack(fill="both", expand=True, padx=12, pady=(4, 12))

    def set_status(self, teks: str) -> None:
        self.status.config(text=teks)
        self.akar.update_idletasks()

    def set_dengar(self, teks: str) -> None:
        isi = f"“{potong(teks, BATAS_DENGAR)}”" if teks else ""
        self.dengar.config(text=isi)
        self.akar.update_idletasks()

    def set_detail(self, teks: str) -> None:
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", teks)
        self.akar.update_idletasks()

    def jalankan(self) -> None:
        self.akar.mainloop()

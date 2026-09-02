"""Pendengar hotkey global.

Dipicu saat kombinasi ditekan. Mikrofon hanya hidup setelah pemicu ini, jadi
tidak ada yang mendengarkan saat Anda tidak menekan apa pun.
"""
from __future__ import annotations

from typing import Callable

from pynput import keyboard

PENGUBAH = ("<ctrl>", "<alt>", "<shift>", "<cmd>")


def ubah_kombinasi(teks: str | None) -> str:
    """Periksa kombinasi hotkey.

    Kombinasi tanpa tombol pengubah akan terpicu saat mengetik biasa — itu
    membuat JARVIS mendengarkan tanpa diminta, jadi ditolak.
    """
    teks = (teks or "").strip()
    if not teks:
        raise ValueError("Kombinasi hotkey kosong.")
    if not any(p in teks for p in PENGUBAH):
        raise ValueError(
            f"Kombinasi '{teks}' tanpa Ctrl, Alt, atau Shift akan terpicu "
            f"saat mengetik biasa."
        )
    return teks


class Pendengar:
    def __init__(self, kombinasi: str, saat_tekan: Callable[[], None]):
        self.kombinasi = ubah_kombinasi(kombinasi)
        self.saat_tekan = saat_tekan
        self._hotkeys: keyboard.GlobalHotKeys | None = None

    def mulai(self) -> None:
        self._hotkeys = keyboard.GlobalHotKeys({self.kombinasi: self.saat_tekan})
        self._hotkeys.start()

    def berhenti(self) -> None:
        if self._hotkeys is not None:
            self._hotkeys.stop()
            self._hotkeys = None

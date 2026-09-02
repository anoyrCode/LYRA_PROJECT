"""Titik masuk JARVIS: merangkai telinga, otak, suara, dan jendela."""
from __future__ import annotations

import asyncio
import datetime as dt
import sys
import threading
from pathlib import Path

from jarvis import tts, ui
from jarvis.agent import Otak
from jarvis.config import muat, periksa_api_key
from jarvis.ear import Telinga
from jarvis.hotkey import Pendengar

AKAR = Path(__file__).resolve().parent.parent
BERKAS_KONFIG = AKAR / "config" / "jarvis.toml"


def _catat(baris: str) -> None:
    berkas = AKAR / "logs" / f"{dt.date.today():%Y-%m-%d}.log"
    berkas.parent.mkdir(exist_ok=True)
    with berkas.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%H:%M:%S} {baris}\n")


def sesi_kedaluwarsa(terakhir: float | None, menit: int, sekarang: float) -> bool:
    """True kalau percakapan sudah terlalu lama diam dan konteksnya perlu dibuang.

    Selain menjaga perintah tetap nyambung, ini juga menghemat kuota: riwayat
    yang panjang dikirim ulang setiap giliran.
    """
    if terakhir is None:
        return False
    return (sekarang - terakhir) > menit * 60


async def satu_putaran(otak, telinga, jendela, konfig, ucap) -> None:
    """Satu siklus: dengar, kerjakan, jawab.

    Tidak boleh melempar keluar. Apa pun yang gagal, JARVIS harus kembali
    menunggu hotkey berikutnya.
    """
    try:
        jendela.set_status("mendengar…")
        teks = await telinga.dengar()
    except ConnectionError:
        pesan = "Telinga tidak terhubung. Buka halaman JARVIS di Chrome."
        jendela.set_status(pesan)
        await ucap(pesan, konfig.suara)
        _catat("GAGAL: telinga tidak terhubung")
        return
    except TimeoutError:
        jendela.set_status("tidak terdengar")
        await ucap("Tidak terdengar.", konfig.suara)
        return

    if not teks.strip():
        jendela.set_status("tidak terdengar")
        await ucap("Tidak terdengar.", konfig.suara)
        return

    jendela.set_dengar(teks)
    jendela.set_status("mengerjakan…")
    _catat(f"DENGAR: {teks}")

    try:
        hasil = await otak.jalankan(teks)
    except asyncio.TimeoutError:
        jendela.set_status("terlalu lama")
        await ucap("Perintahnya terlalu lama, saya hentikan.", konfig.suara)
        _catat("GAGAL: batas waktu habis")
        return
    except Exception as e:
        jendela.set_status("gagal")
        jendela.set_detail(repr(e))
        await ucap("Ada yang gagal, detailnya di layar.", konfig.suara)
        _catat(f"GAGAL: {e!r}")
        return

    jendela.set_detail(hasil.detail)
    jendela.set_status("siap")
    _catat(f"HASIL: {hasil.ringkasan}")
    await ucap(hasil.ringkasan, konfig.suara)


async def jalankan() -> None:
    peringatan = periksa_api_key()
    if peringatan:
        print(peringatan, file=sys.stderr)
        sys.exit(1)

    konfig = muat(BERKAS_KONFIG)
    jendela = ui.Jendela()
    telinga = Telinga(konfig.port, konfig.bahasa)
    await telinga.mulai()

    otak = Otak(konfig)
    await otak.nyalakan()

    pesan_siap = f"siap — buka {telinga.alamat_halaman} di Chrome"
    jendela.set_status(pesan_siap)
    print(pesan_siap)
    _catat("MULAI: " + pesan_siap)

    antre: asyncio.Queue[None] = asyncio.Queue()
    loop = asyncio.get_running_loop()
    pendengar = Pendengar(
        konfig.kombinasi,
        lambda: loop.call_soon_threadsafe(antre.put_nowait, None),
    )
    pendengar.mulai()

    # tkinter harus dipompa dari loop asyncio; ia tidak punya mainloop sendiri
    # di sini karena putaran utamanya milik asyncio.
    async def pompa_jendela():
        while True:
            jendela.akar.update()
            await asyncio.sleep(0.05)

    pompa = asyncio.create_task(pompa_jendela())

    terakhir: float | None = None
    try:
        while True:
            await antre.get()
            sekarang = loop.time()
            if sesi_kedaluwarsa(terakhir, konfig.menit_kedaluwarsa, sekarang):
                await otak.mulai_baru()
                _catat("SESI: konteks dibuang karena kedaluwarsa")
            await satu_putaran(otak, telinga, jendela, konfig, tts.ucapkan)
            terakhir = loop.time()
    finally:
        pompa.cancel()
        pendengar.berhenti()
        await otak.matikan()
        await telinga.tutup()


def main() -> None:
    try:
        asyncio.run(jalankan())
    except KeyboardInterrupt:
        print("\nJARVIS berhenti.")


if __name__ == "__main__":
    main()

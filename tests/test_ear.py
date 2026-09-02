import asyncio
import json
import urllib.request

import pytest
from websockets.asyncio.client import connect

from jarvis.ear import Telinga

# Port khusus tes, dijauhkan dari port konfigurasi (8765) supaya tidak
# bentrok dengan JARVIS yang mungkin sedang jalan.
PORT = 8890


async def test_belum_ada_klien_maka_tidak_terhubung():
    t = Telinga(port=PORT, bahasa="id-ID")
    await t.mulai()
    try:
        assert t.terhubung is False
    finally:
        await t.tutup()


async def test_menerima_teks_dari_klien():
    t = Telinga(port=PORT + 1, bahasa="id-ID")
    await t.mulai()
    try:
        async with connect(f"ws://127.0.0.1:{PORT + 1}") as ws:
            await asyncio.sleep(0.1)
            assert t.terhubung is True

            async def balas():
                pesan = json.loads(await ws.recv())
                assert pesan["perintah"] == "dengar"
                assert pesan["bahasa"] == "id-ID"
                await ws.send(json.dumps({"teks": "buka proyek crm"}))

            tugas = asyncio.create_task(balas())
            hasil = await t.dengar(batas_detik=5)
            await tugas
            assert hasil == "buka proyek crm"
    finally:
        await t.tutup()


async def test_tanpa_jawaban_maka_batas_waktu_habis():
    t = Telinga(port=PORT + 2, bahasa="id-ID")
    await t.mulai()
    try:
        async with connect(f"ws://127.0.0.1:{PORT + 2}"):
            await asyncio.sleep(0.1)
            with pytest.raises(TimeoutError):
                await t.dengar(batas_detik=0.5)
    finally:
        await t.tutup()


async def test_tanpa_klien_maka_menolak_mendengar():
    t = Telinga(port=PORT + 3, bahasa="id-ID")
    await t.mulai()
    try:
        with pytest.raises(ConnectionError):
            await t.dengar(batas_detik=1)
    finally:
        await t.tutup()


async def test_sisa_teks_lama_dibuang():
    """Hasil dengar yang datang terlambat tidak boleh dipakai untuk perintah
    berikutnya — itu akan membuat JARVIS mengerjakan hal yang salah."""
    t = Telinga(port=PORT + 4, bahasa="id-ID")
    await t.mulai()
    try:
        async with connect(f"ws://127.0.0.1:{PORT + 4}") as ws:
            await asyncio.sleep(0.1)
            await ws.send(json.dumps({"teks": "sisa lama yang basi"}))
            await asyncio.sleep(0.2)

            async def balas():
                await ws.recv()
                await ws.send(json.dumps({"teks": "perintah baru"}))

            tugas = asyncio.create_task(balas())
            hasil = await t.dengar(batas_detik=5)
            await tugas
            assert hasil == "perintah baru"
    finally:
        await t.tutup()


async def test_halaman_telinga_dilayani():
    t = Telinga(port=PORT + 5, bahasa="id-ID", tombol="Ctrl+Alt+Spasi")
    await t.mulai()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT + 6}/", timeout=3) as r:
            isi = r.read().decode("utf-8")
        assert "Telinga JARVIS" in isi
        assert str(PORT + 5) in isi              # port WebSocket disisipkan
        assert "id-ID" in isi
        assert "Ctrl+Alt+Spasi" in isi           # tombol disisipkan
        assert "__" not in isi                   # tidak ada placeholder tersisa
    finally:
        await t.tutup()

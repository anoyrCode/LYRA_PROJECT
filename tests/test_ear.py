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


async def test_tombol_halaman_juga_sampai_ke_python():
    """Jalur tombol: halaman mengirim teks tanpa diminta lebih dulu.
    Keduanya harus bertemu di tempat tunggu yang sama."""
    t = Telinga(port=PORT + 7, bahasa="id-ID")
    await t.mulai()
    try:
        async with connect(f"ws://127.0.0.1:{PORT + 7}") as ws:
            await asyncio.sleep(0.1)
            await ws.send(json.dumps({"teks": "dari tombol"}))
            assert await t.tunggu_teks(batas_detik=3) == "dari tombol"
    finally:
        await t.tutup()


async def test_kirim_tanpa_klien_tidak_meledak():
    """Halaman belum dibuka bukan alasan JARVIS berhenti."""
    t = Telinga(port=PORT + 8, bahasa="id-ID")
    await t.mulai()
    try:
        await t.kirim({"keadaan": "diam"})      # tidak boleh melempar
    finally:
        await t.tutup()


async def test_kirim_sampai_ke_halaman():
    t = Telinga(port=PORT + 9, bahasa="id-ID")
    await t.mulai()
    try:
        async with connect(f"ws://127.0.0.1:{PORT + 9}") as ws:
            await asyncio.sleep(0.1)
            await t.kirim({"keadaan": "kerja", "status": "mengerjakan"})
            data = json.loads(await asyncio.wait_for(ws.recv(), timeout=3))
            assert data["keadaan"] == "kerja"
            assert data["status"] == "mengerjakan"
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


async def test_halaman_bisa_diminta_berkali_kali():
    """HTTPServer biasa mengunci saat satu koneksi ditahan terbuka — persis
    yang dilakukan Chrome. Server harus berulir."""
    t = Telinga(port=PORT + 10, bahasa="id-ID")
    await t.mulai()
    try:
        for _ in range(3):
            with urllib.request.urlopen(
                f"http://127.0.0.1:{PORT + 11}/", timeout=3
            ) as r:
                assert r.status == 200
    finally:
        await t.tutup()


async def test_halaman_telinga_dilayani():
    t = Telinga(port=PORT + 5, bahasa="id-ID", tombol="Ctrl+Alt+Spasi")
    await t.mulai()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT + 6}/", timeout=3) as r:
            isi = r.read().decode("utf-8")
        assert "<title>JARVIS</title>" in isi
        assert 'id="bicara"' in isi              # tombol tekan-untuk-bicara ada
        assert str(PORT + 5) in isi              # port WebSocket disisipkan
        assert "id-ID" in isi
        assert "Ctrl+Alt+Spasi" in isi           # tombol disisipkan
        assert "__PORT_WS__" not in isi          # tidak ada placeholder tersisa
        assert "__BAHASA__" not in isi
        assert "__TOMBOL__" not in isi
    finally:
        await t.tutup()

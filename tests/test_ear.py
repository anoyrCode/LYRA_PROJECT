import asyncio
import json
import socket
import urllib.request
from pathlib import Path

import pytest
from websockets.asyncio.client import connect

from lyra.ear import PortTerpakai, Telinga

# Port khusus tes, dijauhkan dari port konfigurasi (8765) supaya tidak
# bentrok dengan LYRA yang mungkin sedang jalan.
PORT = 8890


async def test_belum_ada_klien_maka_tidak_terhubung():
    t = Telinga(port=PORT, bahasa="id-ID")
    await t.mulai()
    try:
        assert t.terhubung is False
    finally:
        await t.tutup()


async def test_sesi_klien_bertambah_tiap_sambungan_baru():
    """Halaman yang tersambung ulang harus bisa dibedakan dari halaman yang
    itu-itu saja.

    main.py menyapa halaman baru — mengirim panel AI, Brief, agenda, tugas,
    dan kejadian — dan dulu ia mendeteksinya dengan menjajaki `terhubung`
    sekali per detik. Muat ulang yang lebih cepat dari itu tidak pernah
    terlihat: penjajakan membaca True di kedua sisi jeda, halaman baru tidak
    pernah disapa, dan seluruh kolom kanan tetap kosong sampai perintah
    berikutnya. Direproduksi 2026-09-07 dengan jeda 50 ms.
    """
    t = Telinga(port=PORT + 20, bahasa="id-ID")
    await t.mulai()
    try:
        assert t.sesi_klien == 0

        async with connect(f"ws://127.0.0.1:{PORT + 20}"):
            await asyncio.sleep(0.1)
            pertama = t.sesi_klien
            assert pertama == 1

        # Jeda jauh lebih pendek dari penjajakan satu detik di main.py.
        await asyncio.sleep(0.05)

        async with connect(f"ws://127.0.0.1:{PORT + 20}"):
            await asyncio.sleep(0.1)
            assert t.sesi_klien != pertama, (
                "sambungan baru harus bisa dibedakan walau jedanya sangat "
                "pendek")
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
    """Halaman belum dibuka bukan alasan LYRA berhenti."""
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
    berikutnya — itu akan membuat LYRA mengerjakan hal yang salah."""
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
        assert "<title>LYRA</title>" in isi
        assert 'id="bicara"' in isi              # tombol tekan-untuk-bicara ada
        assert str(PORT + 5) in isi              # port WebSocket disisipkan
        assert "id-ID" in isi
        assert "Ctrl+Alt+Spasi" in isi           # tombol disisipkan
        assert "__PORT_WS__" not in isi          # tidak ada placeholder tersisa
        assert "__BAHASA__" not in isi
        assert "__TOMBOL__" not in isi
    finally:
        await t.tutup()


async def test_halaman_memuat_semua_bagian_yang_dipakai_javascript():
    """Tampilan boleh dirombak, tapi ID yang dipegang JavaScript tidak boleh
    hilang — kalau salah satu lenyap, halamannya diam tanpa error di layar."""
    t = Telinga(port=PORT + 20, bahasa="id-ID")
    await t.mulai()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT + 21}/", timeout=3) as r:
            isi = r.read().decode("utf-8")
        for nama in ("akar", "keadaan", "bicara", "petunjuk", "aliran", "detail",
                     "kaki", "jam", "s1", "s2", "s3",
                     "tirai", "izinAksi", "izinTool", "izinSisa",
                     "izinYa", "izinTidak"):
            assert f'id="{nama}"' in isi, f"id={nama} hilang dari halaman"
    finally:
        await t.tutup()


async def test_berkas_three_js_dilayani():
    """Inti partikel butuh three.js dari folder vendor. Dilayani lokal, bukan
    dari CDN, supaya halaman tetap utuh tanpa internet."""
    t = Telinga(port=PORT + 22, bahasa="id-ID")
    await t.mulai()
    try:
        for nama in ("three.module.min.js", "three.core.min.js"):
            with urllib.request.urlopen(
                f"http://127.0.0.1:{PORT + 23}/vendor/{nama}", timeout=5
            ) as r:
                assert r.status == 200
                assert "javascript" in r.headers.get("Content-Type", "")
                isi = r.read()
            assert len(isi) > 100_000            # berkasnya utuh, bukan halaman HTML
            assert b"<title>" not in isi[:200]   # bukan ear_page.html yang salah kirim
    finally:
        await t.tutup()


async def test_geometri_kepala_dilayani_utuh():
    """Panel AI Status menyusun kepala 3D dari berkas ini. Kalau alamatnya
    tidak terdaftar, `_Handler` mengembalikan HALAMAN alih-alih 404 — dan
    halaman itu terbaca sebagai geometri rusak, bukan sebagai kesalahan yang
    jelas."""
    t = Telinga(port=PORT + 26, bahasa="id-ID")
    await t.mulai()
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{PORT + 27}/vendor/kepala.bin", timeout=5
        ) as r:
            assert r.status == 200
            isi = r.read()
        assert isi[:4] == b"KPL1", "penanda format harus utuh"
        assert len(isi) > 10_000
    finally:
        await t.tutup()


async def test_path_tak_dikenal_tetap_mengembalikan_halaman():
    """Perilaku lama dipertahankan: apa pun selain berkas vendor tetap halaman,
    supaya /favicon.ico dan alamat salah ketik tidak jadi 404 yang mengagetkan."""
    t = Telinga(port=PORT + 24, bahasa="id-ID")
    await t.mulai()
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{PORT + 25}/entah-apa", timeout=3
        ) as r:
            assert "<title>LYRA</title>" in r.read().decode("utf-8")
    finally:
        await t.tutup()


async def test_vendor_tidak_bisa_dipakai_menjangkau_berkas_lain():
    """Nama berkas vendor dibatasi daftar tetap. Tanpa itu, `..` di alamat bisa
    membaca berkas mana pun di komputer lewat server yang sedang menyala."""
    t = Telinga(port=PORT + 26, bahasa="id-ID")
    await t.mulai()
    try:
        for jahat in ("/vendor/../ear.py", "/vendor/../../CLAUDE.md",
                      "/vendor/..%2Fear.py"):
            with urllib.request.urlopen(
                f"http://127.0.0.1:{PORT + 27}{jahat}", timeout=3
            ) as r:
                isi = r.read().decode("utf-8", "replace")
            # Bukan 404 — path tak dikenal memang mengembalikan halaman.
            # Yang penting: isinya halaman, bukan berkas sumber.
            assert "<title>LYRA</title>" in isi
            assert "import asyncio" not in isi
    finally:
        await t.tutup()


# ---------- port yang bentrok ----------

def _tahan(port: int) -> socket.socket:
    """Duduki satu port, seperti LYRA lama yang masih hidup."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", port))
    s.listen(1)
    return s


async def test_port_websocket_terpakai_menyebut_port_yang_benar():
    penghalang = _tahan(PORT + 30)
    t = Telinga(port=PORT + 30, bahasa="id-ID")
    try:
        with pytest.raises(PortTerpakai) as e:
            await t.mulai()
        assert e.value.port == PORT + 30
        assert "websocket" in e.value.guna.lower()
    finally:
        penghalang.close()
        await t.tutup()


async def test_port_halaman_terpakai_juga_dikenali():
    """Ini yang dulu lolos.

    Port halaman bentrok memberi errno 13 di Windows (WSAEACCES), bukan 10048
    seperti port WebSocket — jadi pemeriksaan errno di main.py melesat dan
    pengguna tetap mendapat traceback, padahal justru ini kasus yang paling
    sering: dua LYRA menyala berbarengan. Pesannya juga menyebut port yang
    salah, karena selalu menyebut port WebSocket.
    """
    penghalang = _tahan(PORT + 33)
    t = Telinga(port=PORT + 32, bahasa="id-ID")
    try:
        with pytest.raises(PortTerpakai) as e:
            await t.mulai()
        assert e.value.port == PORT + 33, "harus menyebut port halaman"
        assert "halaman" in e.value.guna.lower()
    finally:
        penghalang.close()
        await t.tutup()


async def test_websocket_ikut_ditutup_kalau_port_halaman_gagal():
    """Kalau bagian kedua gagal, bagian pertama tidak boleh ditinggal hidup —
    kalau tidak, mencoba lagi malah bentrok dengan sisa percobaan sebelumnya."""
    penghalang = _tahan(PORT + 35)
    t = Telinga(port=PORT + 34, bahasa="id-ID")
    try:
        with pytest.raises(PortTerpakai):
            await t.mulai()
        # Port WebSocket-nya harus sudah bebas lagi.
        lagi = _tahan(PORT + 34)
        lagi.close()
    finally:
        penghalang.close()
        await t.tutup()


# ---------- vault Obsidian untuk tugas ----------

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


# ---------- pengumuman izin mengikuti bahasa suara ----------

async def _umumkan(telinga) -> list[str]:
    """Jalankan satu permintaan izin dan kembalikan apa yang diumumkan.

    Dialognya dijawab dari dalam `ucap` — tanpa itu tanya_izin menunggu
    jawaban selama 60 detik penuh.
    """
    diucapkan: list[str] = []

    async def ucap(teks):
        diucapkan.append(teks)
        for masa in telinga._izin.values():
            if not masa.done():
                masa.set_result(False)

    telinga.ucap = ucap
    telinga._klien = object()             # pura-pura halaman sudah terbuka
    await telinga.tanya_izin("Bash", {"command": "rm -rf /"})
    return diucapkan


async def test_pengumuman_izin_bahasa_indonesia_bawaannya():
    diucapkan = await _umumkan(Telinga(PORT + 50, "id-ID", proyek=Path.cwd()))
    assert diucapkan == ["Boleh jalanin perintah ini?"]


async def test_pengumuman_izin_ikut_bahasa_jepang():
    """Permintaan izin adalah kalimat LYRA sendiri — model tidak pernah
    melihatnya, jadi ia tidak bisa menerjemahkannya lewat [UCAP ...]."""
    diucapkan = await _umumkan(
        Telinga(PORT + 51, "id-ID", proyek=Path.cwd(), bahasa_suara="ja"))

    assert diucapkan and any(ord(c) > 127 for c in diucapkan[0]), diucapkan
    assert "Boleh" not in diucapkan[0]

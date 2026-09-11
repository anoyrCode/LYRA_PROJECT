"""Telinga LYRA: server WebSocket yang bicara dengan tab Chrome.

Pengenalan suara terjadi di browser (Web Speech API), bukan di sini. Modul ini
hanya menyuruh browser mulai mendengar dan menunggu teksnya kembali.

Alasannya anggaran: Web Speech API gratis dan bahasa Indonesianya bagus,
sementara mesin sasaran (RAM 7,3 GB tanpa GPU) tidak sanggup menjalankan model
pengenalan suara lokal yang cukup akurat.

Halaman telinganya dilayani sendiri di `port + 1`, supaya pengguna cukup
membuka satu alamat tanpa menyalakan server terpisah.
"""
from __future__ import annotations

import asyncio
import json
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from websockets.asyncio.server import serve

from lyra import ucapan
from lyra.permissions import Keputusan, jelaskan, periksa

HALAMAN = Path(__file__).parent / "ear_page.html"

# Berkas pendamping halaman. Daftarnya sengaja tetap dan tertutup, bukan
# "layani apa pun di folder vendor": server ini menyala selama LYRA hidup,
# dan pemetaan alamat→berkas yang longgar berarti `..` di alamat bisa membaca
# berkas mana pun di komputer. Dengan daftar tetap, nama yang tidak terdaftar
# tidak pernah menyentuh cakram.
#
# three.js dilayani dari sini, bukan dari CDN, supaya halaman tetap utuh saat
# internet putus. (Pengenalan suara dan TTS memang butuh internet — tapi itu
# membuat fiturnya mati, bukan tampilannya hancur.)
_VENDOR = Path(__file__).parent / "vendor"
BERKAS_PENDAMPING = {
    "/vendor/three.module.min.js": (_VENDOR / "three.module.min.js",
                                    "text/javascript; charset=utf-8"),
    "/vendor/three.core.min.js":   (_VENDOR / "three.core.min.js",
                                    "text/javascript; charset=utf-8"),
    # Geometri kepala untuk panel AI Status, sudah disarikan dari model .glb
    # jadi hanya titik dan segitiga (lihat tools/sarikan_kepala.py). Bentuknya
    # biner mentah, bukan glTF — halaman menyusunnya sendiri tanpa loader.
    "/vendor/kepala.bin":          (_VENDOR / "kepala.bin",
                                    "application/octet-stream"),
}

# Berapa lama menunggu pengguna mengklik sebelum dianggap menolak. Diam
# berarti tidak: pengguna yang meninggalkan meja tidak boleh berarti izin.
BATAS_IZIN = 60.0

# Nomor galat yang berarti "port itu sudah ada yang punya".
#
# Windows memberi nomor berbeda untuk dua port yang dipakai LYRA: port
# WebSocket memberi 10048 (WSAEADDRINUSE), sementara port halaman memberi 13
# (WSAEACCES) karena HTTPServer menyalakan SO_REUSEADDR. Dulu hanya 10048 yang
# dikenali, jadi bentrok di port halaman — justru kasus yang paling sering,
# dua LYRA menyala berbarengan — tetap muncul sebagai traceback.
_GALAT_BENTROK = {13, 48, 98, 10013, 10048}


class PortTerpakai(OSError):
    """Port yang dibutuhkan LYRA sedang dipakai proses lain.

    Membawa nomor port dan kegunaannya supaya pesan ke pengguna bisa menyebut
    port yang benar-benar bermasalah, bukan menebak.
    """

    def __init__(self, port: int, guna: str):
        super().__init__(f"Port {port} ({guna}) sedang dipakai proses lain.")
        self.port = port
        self.guna = guna

# Diucapkan saat meminta izin. Sengaja pendek — ini interupsi, bukan laporan.
_UCAPAN = {
    "Bash": "jalanin perintah ini",
    "Write": "nulis file di luar proyek",
    "Edit": "ubah file di luar proyek",
    "WebFetch": "buka alamat ini",
    "WebSearch": "cari di internet",
    "BukaSitus": "buka situs ini",
    # Tanpa baris ini yang terucap adalah "Boleh pakai KlikTombol?" —
    # nama internal dibacakan keras-keras lewat speaker.
    "KlikTombol": "pencet tombol ini",
}


def _ucapan_izin(tool: str) -> str:
    return _UCAPAN.get(tool, f"pakai {tool}")


class _Handler(BaseHTTPRequestHandler):
    """Melayani halaman telinga, dan menerima pertanyaan izin dari hook."""

    def __init__(self, *a, port_ws: int, bahasa: str, tombol: str,
                 telinga=None, loop=None, **kw):
        self.port_ws = port_ws
        self.bahasa = bahasa
        self.tombol = tombol
        self.telinga = telinga
        self.loop = loop
        super().__init__(*a, **kw)

    def do_POST(self):
        """Hook PreToolUse bertanya di sini.

        Berjalan di ulir server, sementara tampilan dan penantian ada di loop
        asyncio — jadi permintaannya diseberangkan lewat
        run_coroutine_threadsafe.
        """
        if self.path.rstrip("/") != "/izin":
            self.send_error(404)
            return
        try:
            panjang = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(panjang).decode("utf-8"))
            masa = asyncio.run_coroutine_threadsafe(
                self.telinga.tanya_izin(data.get("tool", ""),
                                        data.get("args", {}) or {}),
                self.loop,
            )
            boleh, alasan = masa.result(timeout=BATAS_IZIN + 5)
        except Exception as e:
            # Gagal apa pun berarti tolak — rem yang macet harus mengerem.
            boleh, alasan = False, f"LYRA gagal bertanya: {e!r}"

        isi = json.dumps({"boleh": boleh, "alasan": alasan}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)

    def do_GET(self):
        pendamping = BERKAS_PENDAMPING.get(self.path.split("?", 1)[0])
        if pendamping is not None:
            self._kirim_berkas(*pendamping)
            return

        # Alamat lain tetap mengembalikan halaman, seperti sebelumnya: salah
        # ketik dan /favicon.ico lebih baik memperlihatkan LYRA daripada 404.
        isi = (
            HALAMAN.read_text(encoding="utf-8")
            .replace("__PORT_WS__", str(self.port_ws))
            .replace("__BAHASA__", self.bahasa)
            .replace("__TOMBOL__", self.tombol)
            .encode("utf-8")
        )
        self._balas(isi, "text/html; charset=utf-8")

    def _kirim_berkas(self, jalur: Path, jenis: str) -> None:
        try:
            isi = jalur.read_bytes()
        except OSError:
            # Berkas vendor hilang: beri tahu apa adanya. Halaman akan jalan
            # tanpa inti partikel — bukan layar kosong tanpa keterangan.
            self.send_error(404, "Berkas pendamping tidak ada")
            return
        # Berkasnya tidak pernah berubah (versinya dikunci), jadi biarkan
        # Chrome menyimpannya — tanpa ini 740 KB dibaca ulang tiap muat ulang.
        self._balas(isi, jenis, {"Cache-Control": "public, max-age=604800"})

    def _balas(self, isi: bytes, jenis: str, tambahan: dict | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", jenis)
        self.send_header("Content-Length", str(len(isi)))
        for kunci, nilai in (tambahan or {}).items():
            self.send_header(kunci, nilai)
        self.end_headers()
        self.wfile.write(isi)

    def log_message(self, *a):
        pass          # jangan mengotori keluaran LYRA


class Telinga:
    def __init__(self, port: int, bahasa: str, tombol: str = "hotkey",
                 proyek: Path | None = None, ucap=None,
                 vault: Path | None = None, bahasa_suara: str = "id"):
        self.port = port
        self.bahasa = bahasa
        # Bahasa pengenalan suara (`bahasa`) dan bahasa yang KELUAR dari
        # speaker (`bahasa_suara`) sengaja terpisah: pengguna berbicara
        # bahasa Indonesia, LYRA boleh menjawabnya dalam bahasa lain.
        self.bahasa_suara = bahasa_suara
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
        self._sesi = 0

    @property
    def terhubung(self) -> bool:
        return self._klien is not None

    @property
    def sesi_klien(self) -> int:
        """Bertambah tiap kali ada halaman baru tersambung.

        `terhubung` saja tidak cukup untuk mengenali halaman baru: pemanggil
        yang menjajakinya berkala akan melewatkan muat-ulang yang lebih cepat
        dari jarak penjajakannya, lalu mengira halamannya itu-itu saja. Nomor
        ini berubah walau jedanya nol.
        """
        return self._sesi

    @property
    def alamat_halaman(self) -> str:
        return f"http://localhost:{self.port + 1}/"

    async def mulai(self) -> None:
        try:
            self._server = await serve(self._tangani, "127.0.0.1", self.port)
        except OSError as e:
            if getattr(e, "errno", None) in _GALAT_BENTROK:
                raise PortTerpakai(self.port, "WebSocket") from e
            raise

        # Berulir: HTTPServer biasa hanya melayani satu koneksi pada satu
        # waktu, dan Chrome menahan koneksinya tetap terbuka — permintaan
        # berikutnya jadi terkunci sampai tab ditutup.
        try:
            self._http = ThreadingHTTPServer(
                ("127.0.0.1", self.port + 1),
                partial(_Handler, port_ws=self.port, bahasa=self.bahasa,
                        tombol=self.tombol, telinga=self,
                        loop=asyncio.get_running_loop()),
            )
        except OSError as e:
            # Bagian pertama sudah menyala; kalau ditinggal hidup, percobaan
            # berikutnya akan bentrok dengan sisa percobaan ini sendiri.
            self._server.close()
            await self._server.wait_closed()
            self._server = None
            if getattr(e, "errno", None) in _GALAT_BENTROK:
                raise PortTerpakai(self.port + 1, "halaman") from e
            raise

        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    async def _tangani(self, ws):
        self._klien = ws
        self._sesi += 1
        try:
            async for pesan in ws:
                try:
                    data = json.loads(pesan)
                except json.JSONDecodeError:
                    continue
                if "teks" in data:
                    await self._masuk.put(data["teks"])
                elif "izin_jawab" in data:
                    j = data["izin_jawab"]
                    masa = self._izin.pop(str(j.get("id")), None)
                    if masa is not None and not masa.done():
                        masa.set_result(bool(j.get("boleh")))
        finally:
            if self._klien is ws:
                self._klien = None

    async def kirim(self, data: dict) -> None:
        """Kirim pembaruan ke halaman. Diam saja kalau tab belum terbuka —
        kehilangan pembaruan tampilan tidak boleh menjatuhkan LYRA."""
        if not self.terhubung:
            return
        try:
            await self._klien.send(json.dumps(data))
        except Exception:
            pass

    async def tanya_izin(self, tool: str, args: dict) -> tuple[bool, str]:
        """Putuskan apakah sebuah aksi boleh jalan.

        Aksi yang aman diizinkan tanpa mengganggu pengguna. Sisanya
        ditampilkan sebagai dialog di halaman, diumumkan dengan suara supaya
        terdengar meski Chrome tersembunyi, lalu ditunggu jawabannya.
        """
        if periksa(tool, args, self.proyek, self.vault) is Keputusan.IZINKAN:
            return True, "Aman, tidak perlu ditanyakan."

        keterangan = jelaskan(tool, args)

        if not self.terhubung:
            return False, "Halaman LYRA tidak terbuka, jadi tidak bisa bertanya."

        self._nomor_izin += 1
        nomor = str(self._nomor_izin)
        masa: asyncio.Future = asyncio.get_running_loop().create_future()
        self._izin[nomor] = masa

        await self.kirim({"izin": {"id": nomor, "tool": tool,
                                   "keterangan": keterangan}})
        if self.ucap is not None:
            # Diumumkan supaya terdengar walau Chrome sedang tersembunyi.
            await self.ucap(ucapan.izin(tool, self.bahasa_suara,
                                        f"Boleh {_ucapan_izin(tool)}?"))

        try:
            boleh = await asyncio.wait_for(masa, timeout=BATAS_IZIN)
        except asyncio.TimeoutError:
            self._izin.pop(nomor, None)
            await self.kirim({"izin_tutup": nomor})
            return False, "Tidak dijawab dalam waktu yang ditentukan."
        finally:
            self._izin.pop(nomor, None)

        return (True, "Diizinkan pengguna.") if boleh else \
               (False, "Ditolak pengguna.")

    async def minta_dengar(self) -> None:
        """Suruh halaman mulai mendengar.

        Dipakai jalur hotkey. Jalur tombol tidak lewat sini — halaman mulai
        sendiri lalu mengirim teksnya, dan keduanya bertemu di tunggu_teks.
        """
        if not self.terhubung:
            raise ConnectionError(
                f"Tab telinga tidak terhubung. Buka {self.alamat_halaman} di Chrome."
            )
        # Buang sisa hasil lama: teks yang datang terlambat dari perintah
        # sebelumnya akan membuat LYRA mengerjakan hal yang salah.
        while not self._masuk.empty():
            self._masuk.get_nowait()

        await self._klien.send(
            json.dumps({"perintah": "dengar", "bahasa": self.bahasa})
        )

    async def tunggu_teks(self, batas_detik: float | None = None) -> str:
        """Tunggu teks dari halaman, dari jalur mana pun."""
        if batas_detik is None:
            return await self._masuk.get()
        try:
            return await asyncio.wait_for(self._masuk.get(), timeout=batas_detik)
        except asyncio.TimeoutError as e:
            raise TimeoutError("Tidak ada suara yang tertangkap.") from e

    async def dengar(self, batas_detik: float = 10.0) -> str:
        """Minta halaman mendengar lalu tunggu hasilnya."""
        await self.minta_dengar()
        return await self.tunggu_teks(batas_detik)

    async def tutup(self) -> None:
        if self._http is not None:
            self._http.shutdown()
            self._http.server_close()
            self._http = None
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

"""Menjaga satu proses claude tetap hidup dan mengirim perintah ke dalamnya.

Proses dinyalakan sekali saat JARVIS mulai. Diukur 2026-09-02 di mesin
sasaran: memanggil `claude -p` per perintah memakan 8,8-10,5 detik, sementara
proses yang dijaga hidup mulai menjawab dalam 0,02 detik dan menyelesaikan
perintah sederhana dalam 2,5 detik.

Keamanannya memakai daftar putih: --permission-mode manual menolak apa pun
yang tidak ada di --allowedTools. Tidak ada jalur menyetujui di tengah
giliran; itu sudah diuji dan tidak tersedia (spikes/HASIL.md).
"""
from __future__ import annotations

import asyncio
import json
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from jarvis.config import Konfigurasi

BATAS_RINGKASAN = 200

# --restricted membuang tool yang menjalankan perintah kecuali disebut di sini.
#
# Bash sekarang diberikan lagi. Dulu dicabut karena batasnya ditentukan Claude
# Code dan tidak bisa dijamin — `echo` lolos tanpa bisa dicegah. Sekarang hook
# PreToolUse yang menjaganya, dan keputusannya milik permissions.py.
#
# WebFetch, WebSearch, dan Task tetap tidak diberikan: perintah suara tidak
# perlu akses jaringan, dan subagent menyulitkan penelusuran siapa melakukan
# apa saat ada yang salah.
TOOL_DIPAKAI = ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]


@dataclass
class Hasil:
    ringkasan: str
    detail: str
    ditolak: list[str] = field(default_factory=list)


def tulis_setelan_hook(tujuan: Path, port: int) -> Path:
    """Tulis berkas setelan yang memasang hook izin, lalu kembalikan path-nya.

    Hook dipanggil sebelum setiap pemakaian tool berisiko dan menanyakannya ke
    JARVIS lewat port ini.
    """
    hook = Path(__file__).parent / "hook_izin.py"
    berkas = Path(tujuan) / "hook.settings.json"
    berkas.parent.mkdir(parents=True, exist_ok=True)
    berkas.write_text(json.dumps({
        "hooks": {
            "PreToolUse": [{
                "matcher": "Bash|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch",
                "hooks": [{
                    "type": "command",
                    "command": f'{sys.executable} "{hook}" {port}',
                    "timeout": 120,
                }],
            }]
        }
    }, indent=2), encoding="utf-8")
    return berkas


def cari_claude() -> str:
    """Cari executable claude.

    Di Windows, `claude` adalah claude.cmd/.ps1, bukan .exe — subprocess gagal
    dengan FileNotFoundError kalau dipanggil lewat nama saja. Terbukti di
    Tugas 1.
    """
    path = shutil.which("claude.cmd") or shutil.which("claude")
    if not path:
        raise RuntimeError(
            "Perintah 'claude' tidak ditemukan. Pasang Claude Code lebih dulu."
        )
    return path


def ambil_ringkasan(detail: str) -> str:
    """Ambil satu kalimat untuk diucapkan. Sisanya untuk layar.

    Pemotongan berhenti di akhir kalimat, bukan di tengah kata. Memotong
    sembarangan membuat suaranya terdengar putus di tengah — pernah terjadi
    dan langsung terasa rusak bagi pendengar.
    """
    baris = [b.strip() for b in (detail or "").strip().splitlines() if b.strip()]
    if not baris:
        return "Selesai, tapi tidak ada keterangan."

    teks = baris[-1]
    if len(teks) <= BATAS_RINGKASAN:
        return teks

    # Cari akhir kalimat terakhir yang masih muat.
    potong = teks[:BATAS_RINGKASAN]
    akhir = max(potong.rfind(t) for t in (". ", "! ", "? ", ".", "!", "?"))
    if akhir >= BATAS_RINGKASAN // 3:          # jangan sampai terlalu pendek
        return potong[: akhir + 1].strip()

    # Tidak ada akhir kalimat yang muat — potong di batas kata.
    # Ruang untuk "…" disisakan supaya hasilnya tidak melewati batas.
    potong = teks[: BATAS_RINGKASAN - 1]
    spasi = potong.rfind(" ")
    if spasi > 0:
        return potong[:spasi].rstrip(" ,;:-") + "…"
    return potong.rstrip() + "…"


def pesan_penolakan(ditolak: list[str]) -> str:
    """Jelaskan kenapa aksi gagal, supaya pengguna tidak mengira JARVIS rusak.

    Sekarang jarang terpakai: penolakan biasanya datang dari hook, dan agent
    sudah menjelaskannya sendiri. Tetap dipertahankan untuk penolakan yang
    datang dari lapisan bawaan Claude Code.
    """
    if not ditolak:
        return ""
    unik = list(dict.fromkeys(t for t in ditolak if t))
    if not unik:
        return "Aksi itu tidak diizinkan."
    return f"Aksi {', '.join(unik)} tidak diizinkan."


class Otak:
    def __init__(self, konfig: Konfigurasi, port_izin: int | None = None):
        self.konfig = konfig
        self._proc: asyncio.subprocess.Process | None = None
        # Hook menuju server HTTP-nya telinga, yang ada di port + 1.
        self._berkas_hook = tulis_setelan_hook(
            Path(konfig.sumber).parent, port_izin or konfig.port + 1
        )

    def susun_perintah(self) -> list[str]:
        """Susun baris perintah untuk menyalakan otak.

        Dipisah dari nyalakan() supaya bisa diperiksa tanpa menjalankan apa pun.
        """
        watak = (
            ["--append-system-prompt-file", str(self.konfig.berkas_watak)]
            if self.konfig.berkas_watak
            else []
        )
        return [
            cari_claude(), "-p",
            *watak,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            # Jawaban dikirim bertahap, bukan sekaligus di akhir. Diukur
            # 2026-09-02: potongan pertama tiba di 1,38 detik sementara
            # jawaban utuh baru 6,31 detik. Totalnya sama, tapi pengguna
            # berhenti menatap layar diam selama empat detik.
            "--include-partial-messages",
            # --restricted mengabaikan settings.json pengguna. WAJIB: tanpa ini,
            # daftar izin pribadi pengguna digabung dengan daftar putih JARVIS.
            # Diukur 2026-09-02: tanpa flag ini, "git push" dan "npm install"
            # benar-benar dijalankan karena keduanya ada di izin pribadi
            # pengguna — npm bahkan menulis ke folder home. Ini bukan
            # pengetatan opsional; ini menutup kebocoran nyata.
            "--restricted",
            "--tools", ",".join(TOOL_DIPAKAI),
            # Lapisan izin bawaan sengaja dibuka lebar. Yang menjadi rem
            # adalah hook, karena keputusannya milik JARVIS dan bisa dijamin.
            # Membiarkan lapisan bawaan ikut menahan justru berbahaya: aksi
            # yang sudah Anda izinkan bisa tetap tertolak diam-diam.
            #
            # Jangan pernah memakai --permission-mode bypassPermissions di
            # sini: itu melewati hook sepenuhnya, jadi remnya hilang tanpa
            # tanda apa pun. Terbukti saat pengujian (spikes/HASIL.md).
            "--allowedTools", *TOOL_DIPAKAI,
            "--settings", str(self._berkas_hook),
            "--verbose",
            "--model", self.konfig.model,
            # Sebelumnya nilai effort di konfigurasi dibaca tapi tidak pernah
            # dikirim — jadi sesi selalu jalan di tingkat bawaan.
            "--effort", self.konfig.effort,
        ]

    async def nyalakan(self) -> None:
        self._proc = await asyncio.create_subprocess_exec(
            *self.susun_perintah(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(self.konfig.proyek_aktif),
        )

    async def jalankan(self, perintah: str, saat_tumbuh=None,
                       saat_berpikir=None) -> Hasil:
        """Kirim perintah dan tunggu jawabannya.

        `saat_berpikir` dipanggil dengan jumlah token selagi model berpikir,
        `saat_tumbuh` dengan teks yang makin panjang selagi jawaban dibentuk.
        Keduanya supaya tampilan tidak terlihat membeku.
        """
        if self._proc is None:
            raise RuntimeError("Otak belum dinyalakan.")
        pesan = {
            "type": "user",
            "message": {
                "role": "user",
                "content": [{"type": "text", "text": perintah}],
            },
        }
        self._proc.stdin.write((json.dumps(pesan) + "\n").encode())
        await self._proc.stdin.drain()
        return await asyncio.wait_for(
            self._kumpulkan(saat_tumbuh, saat_berpikir),
            timeout=self.konfig.batas_detik,
        )

    async def _kumpulkan(self, saat_tumbuh=None, saat_berpikir=None) -> Hasil:
        potongan: list[str] = []
        ditolak: list[str] = []
        tumbuh = ""
        while True:
            baris = await self._proc.stdout.readline()
            if not baris:
                raise RuntimeError("Proses otak mati.")
            try:
                data = json.loads(baris.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                continue

            jenis = data.get("type")

            # Potongan jawaban selagi dibentuk. Bentuknya mengikuti format
            # streaming Anthropic; diperiksa langsung dari keluaran nyata.
            if jenis == "stream_event" and saat_tumbuh is not None:
                ev = data.get("event", {})
                if ev.get("type") == "content_block_delta":
                    delta = ev.get("delta", {})
                    if delta.get("type") == "text_delta":
                        tumbuh += delta.get("text", "")
                        await saat_tumbuh(tumbuh)
                continue

            if jenis == "system":
                sub = data.get("subtype")
                # Bentuk pesan ini disalin dari keluaran nyata di Tugas 1.
                if sub == "permission_denied":
                    ditolak.append(data.get("tool_name", ""))
                    continue
                # Model berpikir sekitar 4-5 detik sebelum teks pertama
                # muncul. Selama itu jumlah token yang dipikirkan mengalir
                # terus — bukti nyata bahwa ia bekerja, bukan macet.
                if sub == "thinking_tokens" and saat_berpikir is not None:
                    await saat_berpikir(data.get("estimated_tokens", 0))
                    continue
                continue

            if jenis == "assistant":
                for blok in data.get("message", {}).get("content", []):
                    if blok.get("type") == "text":
                        potongan.append(blok["text"])

            if jenis == "result":
                detail = "\n".join(potongan).strip()
                ringkasan = pesan_penolakan(ditolak) or ambil_ringkasan(detail)
                return Hasil(ringkasan=ringkasan, detail=detail, ditolak=ditolak)

    async def mulai_baru(self) -> None:
        """Buang konteks percakapan dengan menyalakan ulang proses."""
        await self.matikan()
        await self.nyalakan()

    async def matikan(self) -> None:
        if self._proc is None:
            return
        try:
            self._proc.stdin.close()
            await asyncio.wait_for(self._proc.wait(), timeout=5)
        except (asyncio.TimeoutError, ProcessLookupError):
            self._proc.kill()
        finally:
            self._proc = None

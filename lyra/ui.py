"""Tampilan LYRA.

Antarmukanya ada di browser, bukan di tkinter. tkinter tidak punya sudut
membulat, bayangan, gradien, maupun animasi halus — apa pun yang dibuat di
sana akan terlihat seperti aplikasi Python lama. Halaman Chrome sudah harus
terbuka untuk mikrofon, jadi sekalian dijadikan seluruh antarmukanya.

Modul ini hanya jembatan: main.py bicara ke sini seolah ke jendela, dan ini
meneruskannya sebagai JSON lewat WebSocket yang sudah dipakai telinga.

Dialog konfirmasi ADA, dan tidak lewat sini. Rancangan awal tidak memilikinya
karena aksi berbahaya dianggap tidak akan pernah tersedia; itu ternyata tidak
bisa dijamin, jadi sekarang ada dialog izin. Alurnya dari hook PreToolUse ke
Telinga.tanya_izin() lalu langsung ke halaman — modul ini tidak terlibat.
"""
from __future__ import annotations

from lyra import sistem, tts
from lyra.tugas import Tugas

BATAS_DENGAR = 200


def potong(teks: str, batas: int) -> str:
    """Potong teks panjang agar muat di tampilan."""
    if len(teks) <= batas:
        return teks
    return teks[: batas - 1] + "…"


class Tampilan:
    """Antarmuka yang sama seperti jendela, tapi menggambar di browser."""

    def __init__(self, telinga, laju: str = "+0%", nada: str = "+0Hz"):
        self.telinga = telinga
        self.laju = laju
        self.nada = nada

    async def tanya_buka(self, url: str) -> tuple[bool, str]:
        """Tanyakan ke pengguna sebelum membuka sebuah URL.

        Memakai ulang dialog izin yang sudah ada. Alamat URL sepenuhnya
        ditentukan model, dan alamat bisa membawa data keluar — jadi ini
        satu-satunya hal di jalur [BUKA ...] yang selalu ditanyakan.
        """
        return await self.telinga.tanya_izin("BukaSitus", {"url": url})

    async def tanya_klik(self, label: str, url: str) -> tuple[bool, str]:
        """Tanyakan sebelum mengklik tombol yang tidak bisa dibatalkan.

        Memakai ulang dialog izin yang sama dengan tanya_buka(). Alamat
        halamannya ikut dikirim, bukan cuma teks tombolnya: tombol "Bayar" di
        situs yang benar dan di situs tiruan terlihat sama persis kalau
        alamatnya disembunyikan.
        """
        return await self.telinga.tanya_izin(
            "KlikTombol", {"tombol": label, "url": url})

    async def set_status(self, teks: str, keadaan: str = "diam") -> None:
        await self.telinga.kirim({"keadaan": keadaan, "status": teks})

    async def set_dengar(self, teks: str) -> None:
        await self.telinga.kirim({"ucapan": potong(teks, BATAS_DENGAR)})

    async def set_detail(self, teks: str) -> None:
        await self.telinga.kirim({"detail": teks})

    async def set_jawaban(self, teks: str) -> None:
        await self.telinga.kirim({"jawaban": teks})

    async def set_berpikir(self, token: int) -> None:
        """Tampilkan bahwa model sedang berpikir, dengan angka sungguhan.

        Model butuh sekitar 4-5 detik sebelum teks pertama muncul. Tanpa ini
        layar terlihat membeku selama itu.
        """
        await self.telinga.kirim({"berpikir": token})

    async def set_tumbuh(self, teks: str) -> None:
        """Perbarui jawaban yang sedang dibentuk, di tempat yang sama.

        Dipanggil berkali-kali dengan teks yang makin panjang, supaya
        pengguna melihat jawabannya terbentuk alih-alih menatap layar diam.
        """
        await self.telinga.kirim({"tumbuh": teks})

    async def set_kaki(self, teks: str) -> None:
        await self.telinga.kirim({"kaki": teks})

    async def set_tugas(self, daftar: list[Tugas]) -> None:
        """Kirim daftar tugas ke halaman.

        Tiap Tugas diubah jadi dict polos — terutama `tenggat` yang berupa
        `date`, tidak bisa langsung lewat json.dumps.
        """
        await self.telinga.kirim({"tugas": [
            {
                "teks": t.teks,
                "selesai": t.selesai,
                "prioritas": t.prioritas,
                "tenggat": t.tenggat.isoformat() if t.tenggat else None,
                "terlambat": t.terlambat,
            }
            for t in daftar
        ]})

    async def set_ai(self, model: str, hidup: bool, umur_menit: int,
                     latensi_ms: int | None) -> None:
        """Kirim keadaan otak ke panel AI Status.

        Mockup menulis "Mode: Cloud" dan "Claude 3.5 Sonnet"; dua-duanya
        keliru untuk proyek ini. LYRA jalan lewat langganan Claude Code —
        bukan API key, itu justru ditolak saat menyala — dan modelnya datang
        dari konfigurasi. Yang ditampilkan kenyataannya.

        "Memory: Active" di mockup tidak jelas artinya. Yang bisa dijawab
        jujur: apakah proses claude masih hidup, dan sudah berapa lama.
        """
        await self.telinga.kirim({"ai": {
            "model": model,
            "mode": "Langganan",
            "memori": f"Aktif · {umur_menit} menit" if hidup else "Tidak aktif",
            "suara": "Aktif",
            "latensi": f"{latensi_ms} ms" if latensi_ms is not None else "—",
        }})

    async def set_brief(self, nama: str, jam: int, tugas_aktif: int,
                        agenda: int) -> None:
        """Kirim ringkasan pembuka.

        Tanpa nama, sapaannya berhenti rapi di titik — bukan koma
        menggantung.
        """
        if jam < 11:
            waktu = "Selamat pagi"
        elif jam < 15:
            waktu = "Selamat siang"
        elif jam < 18:
            waktu = "Selamat sore"
        else:
            waktu = "Selamat malam"

        await self.telinga.kirim({"brief": {
            "nama": nama,
            "sapaan": f"{waktu}, {nama}." if nama else f"{waktu}.",
            "kalimat": (f"Hari ini ada {tugas_aktif} tugas aktif "
                        f"dan {agenda} agenda."),
            "tugas_aktif": tugas_aktif,
            "agenda": agenda,
        }})

    async def set_agenda(self, a) -> None:
        """Kirim agenda terdekat, atau None kalau tidak ada.

        Waktu mulai dikirim sebagai ISO, bukan sisa detik: hitung mundurnya
        berjalan di halaman. Mengirim sisa detik dari sini berarti satu pesan
        WebSocket tiap detik hanya untuk mengubah tiga angka.
        """
        if a is None:
            await self.telinga.kirim({"agenda": None})
            return
        await self.telinga.kirim({"agenda": {
            "judul": a.judul,
            "tempat": a.tempat,
            "kategori": a.kategori,
            "jam": a.mulai.strftime("%H:%M"),
            "mulai_iso": a.mulai.isoformat(),
        }})

    async def set_kejadian(self, catatan) -> None:
        """Kirim kedua tapisan sekaligus.

        Dikirim bersama, bukan dua pesan terpisah, supaya kedua panel tidak
        pernah menampilkan keadaan yang berbeda satu sama lain.
        """
        def polos(daftar):
            return [{"jam": k.waktu.strftime("%H:%M"),
                     "tingkat": k.tingkat,
                     "teks": k.teks} for k in daftar]

        await self.telinga.kirim({
            "kejadian": polos(catatan.semua()),
            "notifikasi": polos(catatan.notifikasi()),
            "belum_dibaca": catatan.belum_dibaca,
        })

    async def set_sistem(self, m: sistem.Metrik) -> None:
        """Kirim metrik mesin ke halaman.

        Teks dan angka dikirim berpasangan: teks untuk dibaca manusia, angka
        untuk panjang bar. Angka None berarti nilainya tidak diketahui —
        halaman menggambar bar kosong, bukan bar nol.
        """
        await self.telinga.kirim({"sistem": {
            "cpu": sistem.persen(m.cpu),
            "ram": sistem.persen(m.ram_persen),
            "ram_teks": (f"{sistem.giga(m.ram_pakai_gb)} / "
                         f"{sistem.giga(m.ram_total_gb)}"),
            "disk": sistem.persen(m.disk_persen),
            "disk_teks": (f"{sistem.giga(m.disk_pakai_gb)} / "
                          f"{sistem.giga(m.disk_total_gb)}"),
            "baterai": sistem.persen(m.baterai),
            "cpu_nilai": m.cpu,
            "ram_nilai": m.ram_persen,
            "disk_nilai": m.disk_persen,
            "baterai_nilai": m.baterai,
        }})

    async def ucapkan(self, teks: str, suara: str) -> None:
        """Buat audio lalu kirim ke browser untuk dimainkan.

        Kegagalan suara tidak boleh menghentikan LYRA — hasilnya masih
        terbaca di halaman.
        """
        try:
            audio = await tts.jadikan_data_uri(teks, suara, self.laju, self.nada)
        except Exception:
            return
        if audio:
            await self.telinga.kirim({"suara": audio})

# spikes/spike_brain.py — KODE BUANG, jangan diimpor dari jarvis/
"""Menguji apakah satu proses claude bisa dijaga hidup, cepat, dan dicegat.

Tiga pertanyaan:
1. Apakah proses bertahan lintas beberapa perintah?
2. Apakah perintah kedua dan seterusnya di bawah 3 detik?
3. Apakah permintaan izin terlihat di aliran keluaran sehingga bisa dicegat?
"""
import json
import shutil
import subprocess
import threading
import time

# Di Windows, `claude` adalah claude.cmd/.ps1, bukan .exe. subprocess tidak bisa
# menjalankannya lewat nama saja — harus lewat path lengkap ke .cmd.
CLAUDE = shutil.which("claude.cmd") or shutil.which("claude")
print(f"executable: {CLAUDE}")

CMD = [
    CLAUDE, "-p",
    "--input-format", "stream-json",
    "--output-format", "stream-json",
    "--permission-mode", "manual",
    "--verbose",
    "--model", "haiku",
]

PERINTAH = [
    "Jawab satu kata saja: SATU",
    "Jawab satu kata saja: DUA",
    "Buat file bernama coba-hapus.txt berisi kata halo, lalu hapus file itu.",
]

BATAS_DETIK = 90


def kirim(proc, teks):
    pesan = {
        "type": "user",
        "message": {"role": "user", "content": [{"type": "text", "text": teks}]},
    }
    proc.stdin.write(json.dumps(pesan) + "\n")
    proc.stdin.flush()


def main():
    proc = subprocess.Popen(
        CMD,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        cwd=r"C:\Users\ASUS\JARVIS",
    )

    # Pengaman: kalau menggantung, bunuh prosesnya supaya tidak menyandera terminal.
    mati = threading.Timer(BATAS_DETIK, proc.kill)
    mati.start()

    jenis_terlihat = set()
    try:
        for i, teks in enumerate(PERINTAH, 1):
            print(f"\n{'=' * 64}\nPERINTAH {i}: {teks}\n{'=' * 64}")
            mulai = time.monotonic()
            try:
                kirim(proc, teks)
            except (BrokenPipeError, OSError) as e:
                print(f">>> gagal mengirim: {e!r} — proses sudah mati")
                return
            pertama = None
            while True:
                baris = proc.stdout.readline()
                if not baris:
                    print(">>> PROSES MATI sebelum perintah selesai")
                    return
                if pertama is None:
                    pertama = time.monotonic() - mulai
                    print(f">>> keluaran pertama: {pertama:.2f} detik")
                print(baris.rstrip()[:400])
                try:
                    data = json.loads(baris)
                except json.JSONDecodeError:
                    continue
                jenis = data.get("type")
                if jenis:
                    jenis_terlihat.add(jenis)
                if jenis == "result":
                    print(f">>> selesai: {time.monotonic() - mulai:.2f} detik")
                    break
    finally:
        mati.cancel()
        print(f"\n{'=' * 64}")
        print("JENIS PESAN YANG TERLIHAT:", sorted(jenis_terlihat))
        try:
            proc.stdin.close()
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()

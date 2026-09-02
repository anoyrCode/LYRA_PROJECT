# spikes/hook/tanya.py — KODE BUANG
"""Hook PreToolUse percobaan.

Pertanyaannya: apakah agent MENUNGGU hook selesai, dan apakah keputusannya
dipatuhi? Kalau ya, approval sungguhan bisa dibangun — hook tinggal bertanya
ke JARVIS dan menunggu pengguna mengklik.

Hook ini sengaja tidur 3 detik untuk menirukan waktu berpikir manusia.
"""
import json
import sys
import time
from pathlib import Path

CATATAN = Path(__file__).parent / "jejak.log"


def catat(baris: str) -> None:
    with CATATAN.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {baris}\n")


masuk = json.load(sys.stdin)
tool = masuk.get("tool_name", "")
args = masuk.get("tool_input", {}) or {}

catat(f"DITANYA tool={tool} args={json.dumps(args)[:160]}")

mulai = time.monotonic()
time.sleep(3)          # menirukan menunggu pengguna mengklik
catat(f"  menunggu {time.monotonic() - mulai:.1f} detik")

perintah = str(args.get("command", ""))
# Sengaja menolak "echo" — perintah paling jinak yang pasti diizinkan sistem.
# Kalau echo tetap tertahan, berarti keputusan hook yang menahannya, bukan
# pengaman lain. Memakai perintah berbahaya justru tidak membuktikan apa-apa
# karena bisa tertahan oleh sesuatu yang lain.
berbahaya = "echo" in perintah

keputusan = "deny" if berbahaya else "allow"
alasan = ("Ditolak lewat hook percobaan." if berbahaya
          else "Diizinkan lewat hook percobaan.")
catat(f"  KEPUTUSAN {keputusan}")

json.dump({
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": keputusan,
        "permissionDecisionReason": alasan,
    }
}, sys.stdout)

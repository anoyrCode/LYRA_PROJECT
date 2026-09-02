"""Hook PreToolUse: bertanya ke JARVIS sebelum tool berbahaya dijalankan.

Dipanggil Claude Code sebagai proses terpisah setiap kali agent hendak
memakai tool. Menerima JSON di stdin, bertanya ke JARVIS lewat HTTP, dan
mengembalikan keputusan izin.

Prinsip terpenting: **apa pun yang gagal berarti tolak.** JARVIS mati, tab
Chrome tertutup, jaringan lokal bermasalah, pengguna diam — semuanya berujung
"tidak". Rem yang macet harus macet dalam keadaan mengerem.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BATAS_DETIK = 90          # sedikit di atas batas tunggu JARVIS


def jawab(boleh: bool, alasan: str) -> None:
    json.dump({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow" if boleh else "deny",
            "permissionDecisionReason": alasan,
        }
    }, sys.stdout)
    sys.stdout.flush()


def main() -> None:
    try:
        port = int(sys.argv[1])
    except (IndexError, ValueError):
        jawab(False, "JARVIS: port tidak diberikan ke hook.")
        return

    try:
        masuk = json.load(sys.stdin)
    except Exception:
        jawab(False, "JARVIS: permintaan tidak bisa dibaca.")
        return

    muatan = json.dumps({
        "tool": masuk.get("tool_name", ""),
        "args": masuk.get("tool_input", {}) or {},
    }).encode("utf-8")

    permintaan = urllib.request.Request(
        f"http://127.0.0.1:{port}/izin",
        data=muatan,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(permintaan, timeout=BATAS_DETIK) as r:
            hasil = json.loads(r.read().decode("utf-8"))
    except urllib.error.URLError:
        jawab(False, "JARVIS tidak bisa dihubungi, jadi aksi ini ditolak.")
        return
    except Exception:
        jawab(False, "JARVIS gagal menjawab, jadi aksi ini ditolak.")
        return

    jawab(bool(hasil.get("boleh")), hasil.get("alasan", "Dijawab lewat JARVIS."))


if __name__ == "__main__":
    main()

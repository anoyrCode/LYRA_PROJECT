# spikes/cek_daftar_tool.py — KODE BUANG
"""Membaca daftar tool yang benar-benar aktif dari pesan init CLI.

Bukti langsung, tanpa menafsirkan jawaban model dan tanpa memakai giliran
model sama sekali.
"""
import json
import subprocess
import sys
import threading
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from jarvis.agent import TOOL_DIPAKAI, cari_claude   # noqa: E402
from jarvis.config import muat                       # noqa: E402
from jarvis.permissions import daftar_tool           # noqa: E402

konfig = muat(AKAR / "config" / "jarvis.toml")

proc = subprocess.Popen(
    [cari_claude(), "-p",
     "--input-format", "stream-json",
     "--output-format", "stream-json",
     "--restricted",
     "--tools", ",".join(TOOL_DIPAKAI),
     "--permission-mode", "manual",
     "--allowedTools", *daftar_tool(konfig.proyek_aktif),
     "--verbose",
     "--model", "haiku"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    text=True, encoding="utf-8", errors="replace", bufsize=1,
    cwd=str(konfig.proyek_aktif),
)
threading.Timer(60, proc.kill).start()

# Pancing pesan init dengan satu pesan sepele; init datang sebelum model
# menjawab, jadi tidak ada giliran model yang terpakai kalau kita berhenti
# begitu init terbaca.
proc.stdin.write(json.dumps({
    "type": "user",
    "message": {"role": "user", "content": [{"type": "text", "text": "hai"}]},
}) + "\n")
proc.stdin.flush()

while True:
    baris = proc.stdout.readline()
    if not baris:
        print("proses mati sebelum init")
        break
    try:
        data = json.loads(baris)
    except json.JSONDecodeError:
        continue
    if data.get("type") == "system" and data.get("subtype") == "init":
        tools = data.get("tools", [])
        print("TOOL AKTIF MENURUT CLI:")
        for t in sorted(tools):
            print(f"  - {t}")
        print()
        for terlarang in ("Bash", "PowerShell", "WebFetch", "WebSearch", "Task"):
            ada = terlarang in tools
            print(f"  {terlarang:12s} {'ADA — BOCOR!' if ada else 'tidak ada — aman'}")
        break

proc.kill()

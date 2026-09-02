# spikes/ear/serve.py — KODE BUANG
"""Melayani page.html di localhost.

Web Speech API menolak jalan dari berkas file:// — harus lewat localhost
atau HTTPS.
"""
import http.server
import os
import pathlib
import socketserver

PORT = 8765
os.chdir(pathlib.Path(__file__).parent)


class Diam(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


with socketserver.TCPServer(("127.0.0.1", PORT), Diam) as s:
    print(f"Buka di Chrome:  http://localhost:{PORT}/page.html")
    print("Tekan Ctrl+C untuk berhenti.")
    s.serve_forever()

"""Integrasi jaringan lokal. Tidak memakai layanan atau kunci eksternal."""
from contextlib import ExitStack
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
import tempfile
from threading import Thread
import unittest

ROOT = Path(__file__).resolve().parents[1]
if __package__:
    from .dukungan_native import BIN_EXE as CLI, pastikan_native
else:
    from dukungan_native import BIN_EXE as CLI, pastikan_native


class TestLayanan(unittest.TestCase):
    def test_kunci_endpoint_khusus(self):
        from unittest.mock import patch
        from mohede.stdlib_ai import _provider_config
        opsi = {"endpoint": "http://127.0.0.1:12345/v1"}
        with patch.dict(os.environ, {"OPENAI_API_KEY": "kunci-bawaan"}):
            self.assertEqual(_provider_config(opsi)[3], "")
            self.assertEqual(_provider_config(dict(opsi, apiKey="lokal"))[3], "lokal")

    def test_lokal(self):
        pastikan_native()
        class Tiruan(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path != "/v1/chat/completions" or data["model"] != "uji":
                    self.send_error(400)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                hasil = {"choices": [{"message": {"content": '{"nama":"Niha"}'}}]}
                self.wfile.write(json.dumps(hasil).encode())

        with tempfile.TemporaryDirectory() as td, HTTPServer(("127.0.0.1", 0), Tiruan) as ai, ExitStack() as cleanup:
            server = Thread(target=ai.serve_forever, daemon=True)
            server.start()
            cleanup.callback(server.join, 3)
            cleanup.callback(ai.shutdown)
            env = {k: v for k, v in os.environ.items() if k.upper() not in
                   ("OPENAI_API_KEY", "MOHEDE_AI_ENDPOINT", "GEMINI_API_KEY", "OLLAMA_HOST")}
            env["NO_PROXY"] = "127.0.0.1,localhost"
            kode = '''buat skema = {nama: "teks"}
buat data = Akal.tanyaAI("Halo", {skema: skema})
tulis Akal.validasi(data, skema)
tulis data.nama
'''
            if os.name == "nt":
                kode += '''buat opsi = {model: "uji", endpoint: "http://127.0.0.1:PORT/v1", skema: skema, ketat: benar}
tulis Akal.tanyaAI("Siapa", opsi).nama
'''.replace("PORT", str(ai.server_port))
            kode += 'Layanan.sajikan(0, {"/": "Börö", "/lain":"Nia"}, 3)'
            src = Path(td) / "uji.mhd"
            src.write_text(kode, encoding="utf-8")
            app = Path(td) / "uji.exe"
            buat = subprocess.run([CLI, "build", src, "--tanpa-python", "-o", app], cwd=td,
                                  capture_output=True, timeout=180)
            self.assertEqual(buat.returncode, 0, buat.stderr[-1300:])
            for cmd in ([sys.executable, ROOT/"mohede.py", "run", "--interpret", src],
                        [CLI, "--tanpa-python", src], [app]):
                with subprocess.Popen(cmd, cwd=td, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      encoding="utf-8", errors="replace") as proses:
                    q = Queue()
                    def baca(p, antre):
                        for s in p.stdout:
                            antre.put(s.strip())
                    t = Thread(target=baca, args=(proses,q), daemon=True)
                    t.start()
                    try:
                        self.assertEqual(q.get(timeout=10), "true")
                        self.assertEqual(q.get(timeout=10), "pengguna")
                        if os.name == "nt":
                            self.assertEqual(q.get(timeout=10), "Niha")
                        alamat = q.get(timeout=10)
                        self.assertTrue(alamat.startswith("http://127.0.0.1:"), alamat)
                        port = int(alamat.split(":")[-1])
                        for metode, url, status, isi in (("GET", "/?tes", 200, "Börö"),
                                                           ("HEAD", "/lain", 200, ""),
                                                           ("GET", "/hilang", 404, "Tidak ditemukan")):
                            h = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                            try:
                                h.request(metode, url)
                                r = h.getresponse()
                                self.assertEqual((r.status, r.read().decode()), (status, isi))
                            finally:
                                h.close()
                        self.assertEqual(proses.wait(timeout=6), 0)
                    finally:
                        if proses.poll() is None:
                            proses.kill()
                        t.join(timeout=3)

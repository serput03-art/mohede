"""Pengujian TDD Mohede v2.0.1:
build lokal .mohede_build, Berkas JSON native, string potong/ganti,
async/await (interpreter & native), paket tambah/lepas + lock SHA-256,
LSP server JSON-RPC, contoh 07, dan sinkronisasi versi 2.0.1.

Jalankan: python -m unittest discover -s tests -v
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__                # noqa: E402
from mohede.interpreter import Interpreter    # noqa: E402


def run_ns(code):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, "<uji-v201>")
    return out.getvalue()


def run_cli(*args, cwd=None, env=None, inp=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT), capture_output=True, text=True,
        encoding="utf-8", timeout=300, env=full_env, input=inp)


class TestBuildLokalWindows(unittest.TestCase):
    def test_build_memakai_dir_lokal_dan_bersih(self):
        code = "cetak(6 * 7)\n"
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "kecil.mhd"
            exe = Path(tmp) / "kecil.exe"
            src.write_text(code, encoding="utf-8")
            proc = run_cli("build", str(src), "-o", str(exe), cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(exe.is_file())
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.stdout.strip(), "42")
            build_root = Path(tmp) / ".mohede_build"
            self.assertTrue(build_root.is_dir())
            leftovers = list(build_root.glob("build-*"))
            self.assertEqual(leftovers, [])


class TestBerkasNativeDanString(unittest.TestCase):
    def test_berkas_json_potong_ganti_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).as_posix()
            code = f"""
                Berkas.tulisJSON("{folder}/data.json", {{nama: "Budi",
                    skor: 42, aktif: benar, daftar: [1, 2]}})
                buat data = Berkas.bacaJSON("{folder}/data.json")
                cetak(data.nama)
                cetak(data.skor + 1)
                cetak(data.daftar)
                cetak("halo dunia".potong(5))
                cetak("halo dunia".potong(0, 4))
                cetak("a-b-a".ganti("a", "x"))
                cetak(Berkas.daftarFile("{folder}").contains("data.json"))
            """
            src = Path(tmp) / "uji.mhd"
            exe = Path(tmp) / "uji.exe"
            src.write_text(code, encoding="utf-8")
            proc = run_cli("build", str(src), "-o", str(exe), cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(
                run.stdout.splitlines(),
                ["Budi", "43", "[1, 2]", "dunia", "halo", "x-b-x",
                 "true"])


class TestAsync(unittest.TestCase):
    def test_async_interpreter_paralel(self):
        out = run_ns("""
            asinkron tugas tidurDanKembali(nilai, jeda) {
                tunggu Waktu.tidurAsinkron(jeda)
                kembalikan nilai
            }
            buat a = tidurDanKembali("A", 0.25)
            buat b = tidurDanKembali("B", 0.05)
            cetak(tunggu b)
            cetak(tunggu a)
            cetak(tunggu 42)
        """)
        self.assertEqual(out.splitlines(), ["B", "A", "42"])

    def test_async_http_lokal_dan_berkas(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).as_posix()
            code = f"""
                buat app = Layanan.buat("Uji Async")
                app.dapatkan("/halo", tugas(req, res) {{
                    res.json({{pesan: "halo async"}})
                }})
                buat srv = app.mulaiDiThread(0)
                buat url = "http://127.0.0.1:" + teks(srv.port()) + "/halo"
                buat resp = tunggu KlienHTTP.dapatkanAsinkron(url)
                cetak(resp.status)
                cetak(resp.json.pesan)
                srv.berhenti()
                tunggu Berkas.tulisTeksAsinkron("{folder}/a.txt", "isi")
                cetak(tunggu Berkas.bacaTeksAsinkron("{folder}/a.txt"))
            """
            out = run_ns(code)
            # Baris pertama adalah banner server (print saat mulaiDiThread).
            self.assertEqual(out.splitlines()[1:],
                             ["200", "halo async", "isi"])

    def test_async_native_paritas(self):
        code = """
            asinkron tugas tidurDanKembali(nilai, jeda) {
                Waktu.tidur(jeda)
                kembalikan nilai
            }
            buat a = tidurDanKembali("A", 0.15)
            buat b = tidurDanKembali("B", 0.02)
            cetak(tunggu b)
            cetak(tunggu a)
            cetak(tunggu 42)
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "async.mhd"
            exe = Path(tmp) / "async.exe"
            src.write_text(code, encoding="utf-8")
            proc = run_cli("build", str(src), "-o", str(exe), cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(), ["B", "A", "42"])


class TestPaketTambahLepas(unittest.TestCase):
    def test_tambah_lepas_lokal_dan_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            lib = base / "libku.mhd"
            lib.write_text(
                "tugas dobelkan(x) { kembalikan x * 2 }\n",
                encoding="utf-8")
            proj = base / "proj"
            proj.mkdir()
            (proj / "mohede.toml").write_text(
                '[proyek]\nnama = "proj"\nversi = "2.0.1"\n'
                'entry = "utama.mhd"\n\n[dependensi]\n',
                encoding="utf-8")
            proc = run_cli("tambah", str(lib), "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            dest = proj / "paket_mohede" / "libku.mhd"
            self.assertTrue(dest.is_file())
            lock_text = (proj / "mohede.lock").read_text(
                encoding="utf-8")
            expected = hashlib.sha256(dest.read_bytes()).hexdigest()
            self.assertIn(f'sha256 = "{expected}"', lock_text)
            toml_text = (proj / "mohede.toml").read_text(
                encoding="utf-8")
            self.assertIn("paket_mohede/libku.mhd", toml_text)

            main = proj / "utama.mhd"
            main.write_text(
                "gunakan libku sebagai Lib\n"
                "cetak(Lib.dobelkan(21))\n", encoding="utf-8")
            proc = run_cli("run", "--interpret", str(main), cwd=proj)
            self.assertEqual(proc.stdout.strip(), "42", proc.stderr)

            proc = run_cli("lepas", "libku", "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(dest.exists())
            self.assertNotIn("libku",
                             (proj / "mohede.lock").read_text(
                                 encoding="utf-8"))

    def test_tambah_dari_url_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            lib = base / "sumber.mhd"
            lib.write_text("buat NILAI_URL = 7\n", encoding="utf-8")
            proj = base / "proj"
            proj.mkdir()
            (proj / "mohede.toml").write_text(
                '[proyek]\nnama = "proj"\nversi = "2.0.1"\n'
                'entry = "utama.mhd"\n\n[dependensi]\n',
                encoding="utf-8")
            url = lib.as_uri()
            proc = run_cli("tambah", url, "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(
                (proj / "paket_mohede" / "sumber.mhd").is_file())


class TestLspServer(unittest.TestCase):
    def _frame(self, obj):
        body = json.dumps(obj).encode("utf-8")
        return b"Content-Length: %d\r\n\r\n" % len(body) + body

    def _unframe(self, data):
        out = []
        while data:
            idx = data.find(b"\r\n\r\n")
            if idx < 0:
                break
            length = None
            for line in data[:idx].decode("ascii", "replace") \
                    .split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            if length is None or len(data) < idx + 4 + length:
                break
            out.append(json.loads(
                data[idx + 4:idx + 4 + length].decode("utf-8")))
            data = data[idx + 4 + length:]
        return out

    def test_lsp_completion_definition_hover_rename(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            lib = folder / "libku.mhd"
            lib.write_text(
                'tugas sapaPaket(nama) { kembalikan "Halo " + nama }\n',
                encoding="utf-8")
            main = folder / "utama.mhd"
            text = (
                'impor "libku.mhd" sebagai Lib\n'
                "tugas transfer(saldo, jumlah) syarat jumlah > 0 "
                "jamin hasil >= 0 { kembalikan saldo - jumlah }\n"
                'buat app = KlienHTTP.dapatkan("https://contoh.id")\n'
                "cetak(transfer(100, 30))\n"
                'cetak(Lib.sapaPaket("Dunia"))\n'
                "cetak(variabelHantu)\n")
            main.write_text(text, encoding="utf-8")
            uri = main.as_uri()
            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {}},
                {"jsonrpc": "2.0", "method": "initialized",
                 "params": {}},
                {"jsonrpc": "2.0",
                 "method": "textDocument/didOpen",
                 "params": {"textDocument": {
                     "uri": uri, "languageId": "mohede", "version": 1,
                     "text": text}}},
                {"jsonrpc": "2.0", "id": 2,
                 "method": "textDocument/completion",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 2, "character": len(
                                "buat app = KlienHTTP.")}}},
                {"jsonrpc": "2.0", "id": 3,
                 "method": "textDocument/definition",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 4, "character": 10}}},
                {"jsonrpc": "2.0", "id": 4,
                 "method": "textDocument/hover",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 3, "character": 8}}},
                {"jsonrpc": "2.0", "id": 5,
                 "method": "textDocument/rename",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 3, "character": 8},
                            "newName": "kirimUang"}},
                {"jsonrpc": "2.0", "id": 6, "method": "shutdown",
                 "params": None},
                {"jsonrpc": "2.0", "method": "exit"},
            ]
            payload = b"".join(self._frame(m) for m in messages)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "lsp"],
                input=payload, capture_output=True, timeout=120)
            self.assertEqual(proc.returncode, 0,
                             proc.stderr.decode("utf-8", "replace"))
            responses = self._unframe(proc.stdout)
            by_id = {r["id"]: r for r in responses if "id" in r}
            caps = by_id[1]["result"]["capabilities"]
            self.assertTrue(caps["renameProvider"])
            self.assertTrue(caps["definitionProvider"])
            diags = [r for r in responses
                     if r.get("method")
                     == "textDocument/publishDiagnostics"]
            self.assertTrue(any(
                "variabelHantu" in d["message"]
                for d in diags[-1]["params"]["diagnostics"]))
            labels = [i["label"] for i in by_id[2]["result"]]
            self.assertIn("dapatkan", labels)
            self.assertIn("dapatkanAsinkron", labels)
            definition = by_id[3]["result"]
            self.assertIsNotNone(definition)
            self.assertIn("libku.mhd", definition["uri"])
            hover = by_id[4]["result"]["contents"]["value"]
            self.assertIn("Syarat", hover)
            self.assertIn("Jamin", hover)
            edits = by_id[5]["result"]["changes"][uri]
            self.assertGreaterEqual(len(edits), 2)
            self.assertTrue(all(e["newText"] == "kirimUang"
                                for e in edits))


class TestContoh07DanVersi(unittest.TestCase):
    def test_contoh_07_asinkron_paket(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_cli(
                "run", "--interpret",
                str(ROOT / "examples" / "07_asinkron_dan_paket.mhd"),
                cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for needle in ("Selesai duluan:", "Unduhan 1:",
                           "Berkas async:", "Paket demo:"):
                self.assertIn(needle, proc.stdout)

    def test_versi_201_sinkron(self):
        self.assertTrue(__version__.startswith("2."))
        ext = ROOT / "vscode-mohede"
        pkg = json.loads((ext / "package.json").read_text(
            encoding="utf-8"))
        self.assertEqual(pkg["version"], __version__)
        self.assertTrue((ext / f"mohede-{__version__}.vsix").is_file())
        self.assertTrue((ROOT / "mohede.cmd").is_file())
        self.assertTrue((ROOT / "mohede" / "lsp.py").is_file())


if __name__ == "__main__":
    unittest.main()

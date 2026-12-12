"""Pengujian Mohede (Server/Web/Berkas/DB/Game) (Server/Web/Berkas/DB/Game).

Jalankan: python -m unittest discover -s tests -v
"""

import base64
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.interpreter import Interpreter  # noqa: E402


def run_env(code):
    out = io.StringIO()
    interp = Interpreter()
    with contextlib.redirect_stdout(out):
        env = interp.run_source(code, "<test-v2>")
    return out.getvalue(), env, interp


def run_ns(code):
    return run_env(code)[0]


def _http(method, url, data=None):
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


class TestServerInProcess(unittest.TestCase):
    def test_routing_params_query_dan_json(self):
        out = run_ns("""
            let app = Server.buat("Uji")
            app.get("/halo/:nama", fn(req, res) {
                res.json({nama: req.params.nama, q: req.query.x,
                          metode: req.method})
            })
            let r = app.tangani("GET", "/halo/dunia?x=42")
            cetak(r.statusCode)
            cetak(r.body)
        """)
        lines = out.splitlines()
        self.assertEqual(lines[0], "200")
        data = json.loads(lines[1])
        self.assertEqual(data, {"nama": "dunia", "q": "42",
                                "metode": "GET"})

    def test_post_put_delete_dan_status_chain(self):
        out = run_ns("""
            let app = Server.buat("Uji")
            app.post("/api/items", fn(req, res) {
                res.status(201).json({nama: req.json.nama})
            })
            app.put("/api/items/:id", fn(req, res) {
                res.json({id: int(req.params.id), aksi: "ubah"})
            })
            app.delete("/api/items/:id", fn(req, res) {
                res.json({dihapus: benar})
            })
            let r1 = app.tangani("POST", "/api/items", {nama: "Buku"})
            cetak(r1.statusCode)
            cetak(r1.body)
            cetak(app.tangani("PUT", "/api/items/7").body)
            cetak(app.tangani("DELETE", "/api/items/7").body)
        """)
        self.assertEqual(out.splitlines()[0], "201")
        self.assertIn('"nama": "Buku"', out)
        self.assertIn('"aksi": "ubah"', out)
        self.assertIn('"dihapus": true', out)

    def test_return_value_default_dan_404_405(self):
        out = run_ns("""
            let app = Server.buat("Uji")
            app.get("/angka", fn(req, res) { return {nilai: 42} })
            app.get("/teks", fn(req, res) { return "halo" })
            cetak(app.tangani("GET", "/angka").body)
            cetak(app.tangani("GET", "/teks").body)
            cetak(app.tangani("GET", "/tidakada").statusCode)
            cetak(app.tangani("POST", "/angka").statusCode)
        """)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[0]), {"nilai": 42})
        self.assertEqual(lines[1], "halo")
        self.assertEqual(lines[2], "404")
        self.assertEqual(lines[3], "405")

    def test_static_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "hello.txt").write_text("halo statis",
                                               encoding="utf-8")
            code = """
                let app = Server.buat("Uji")
                app.statis("__DIR__")
                let r = app.tangani("GET", "/static/hello.txt")
                cetak(r.statusCode)
                cetak(r.body)
            """.replace("__DIR__", folder.as_posix())
            out = run_ns(code)
            self.assertEqual(out.splitlines(), ["200", "halo statis"])


class TestServerSocket(unittest.TestCase):
    def test_server_asli_lewat_http(self):
        code = """
            let app = Server.buat("Uji Socket")
            app.get("/", fn(req, res) { res.json({ok: benar}) })
            app.post("/echo", fn(req, res) { res.json(req.json) })
            let srv = app.mulaiDiThread(0)
        """
        _out, env, _interp = run_env(code)
        handle = env.vars["srv"]
        port = handle._app.port_value()
        base = f"http://127.0.0.1:{port}"
        try:
            status, body = _http("GET", base + "/")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), {"ok": True})
            status, body = _http("POST", base + "/echo",
                                 {"pesan": "halo"})
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), {"pesan": "halo"})
        finally:
            handle._app.stop()
        self.assertGreater(port, 0)


class TestBerkasDanDB(unittest.TestCase):
    def test_berkas_dan_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).as_posix()
            code = """
                Berkas.tulisJSON("__DIR__/data.json", {angka: 7,
                    daftar: [1, 2]})
                cetak(Berkas.bacaJSON("__DIR__/data.json").angka)
                Berkas.tulisTeks("__DIR__/note.txt", "halo")
                Berkas.tambahTeks("__DIR__/note.txt", " dunia")
                cetak(Berkas.bacaTeks("__DIR__/note.txt"))
                cetak(Berkas.ada("__DIR__/note.txt"))
                cetak("data.json" in Berkas.daftarFile("__DIR__"))
            """.replace("__DIR__", folder)
            out = run_ns(code)
            self.assertEqual(out.splitlines(),
                             ["7", "halo dunia", "true", "true"])
            data = json.loads((Path(tmp) / "data.json")
                              .read_text(encoding="utf-8"))
            self.assertEqual(data, {"angka": 7, "daftar": [1, 2]})

    def test_db_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).as_posix()
            code = """
                let db = DB.buka("__DIR__/uji.db")
                db.eksekusi("CREATE TABLE produk (id INTEGER PRIMARY KEY," +
                    " nama TEXT, harga INTEGER)")
                db.eksekusi("INSERT INTO produk (nama, harga)" +
                    " VALUES (?, ?)", ["Kopi", 15000])
                db.eksekusi("INSERT INTO produk (nama, harga)" +
                    " VALUES (?, ?)", ["Teh", 8000])
                cetak(db.query("SELECT nama FROM produk ORDER BY id").len())
                cetak(db.satu("SELECT harga FROM produk WHERE nama = ?",
                    ["Kopi"]).harga)
                let hasil = db.eksekusi(
                    "UPDATE produk SET harga = ? WHERE nama = ?",
                    [16000, "Kopi"])
                cetak(hasil.rowcount)
                cetak(db.eksekusi("DELETE FROM produk").rowcount)
                db.tutup()
            """.replace("__DIR__", folder)
            out = run_ns(code)
            self.assertEqual(out.splitlines(),
                             ["2", "15000", "1", "2"])


class TestWeb(unittest.TestCase):
    def test_halaman_dan_builder(self):
        out = run_ns("""
            let isi = Web.kartu("Judul Kartu", "<p>Isi</p>") +
                Web.formAksi("/api/items",
                    Web.input("nama", "Nama", "text") +
                    Web.tombol("Tambah")) +
                Web.tombolAksi("Hapus", "DELETE", "/api/items/1")
            cetak(Web.halaman("Halaman Uji", isi))
        """)
        for needle in ("<!DOCTYPE html>", "<style>", "mhd-header",
                       "Judul Kartu", 'data-mhd-form',
                       'action="/api/items"',
                       'data-mhd-aksi="DELETE"',
                       'data-mhd-url="/api/items/1"'):
            self.assertIn(needle, out)

    def test_tabel_escape_html(self):
        out = run_ns("""cetak(Web.tabel(["Nama"], [["<script>"]]))""")
        self.assertIn("&lt;script&gt;", out)
        self.assertNotIn("<td><script>", out)

    def test_template_engine(self):
        out = run_ns("""
            cetak(Web.template("Halo {{nama}} {{{mentah}}}", {
                nama: "<Sari>", mentah: "<b>tebal</b>"}))
            cetak(Web.template("{{#if premium}}VIP{{else}}Biasa{{/if}}", {
                premium: salah}))
            cetak(Web.template("{{#each items}}{{@index}}:{{this}};{{/each}}", {
                items: ["a", "b"]}))
        """)
        lines = out.splitlines()
        self.assertEqual(lines[0], "Halo &lt;Sari&gt; <b>tebal</b>")
        self.assertEqual(lines[1], "Biasa")
        self.assertEqual(lines[2], "0:a;1:b;")


class TestGame(unittest.TestCase):
    def test_game_headless_input_tabrakan_skor(self):
        out = run_ns("""
            let g = Game.buat({judul: "Uji", modeUji: benar,
                               lebar: 400, tinggi: 300})
            let p = {x: 10, y: 10, w: 20, h: 20}
            g.saatUpdate(fn(dt) {
                if g.tombolDitekan("kanan") { p.x += 100 * dt }
            })
            g.saatGambar(fn() {
                g.gambarKotak(p.x, p.y, p.w, p.h, "merah")
                g.gambarLingkaran(50, 50, 10, "emas")
                g.gambarTeks(10, 10, "Hai")
            })
            g.aturTombolDitekan("ArrowRight", benar)
            g.langkah(0.5)
            cetak(int(p.x))
            cetak(g.tombolDitekan("kanan"))
            cetak(g.cekTabrakan(p, {x: 55, y: 15, w: 20, h: 20}))
            cetak(g.cekTabrakan({x: 0, y: 0, r: 5}, {x: 20, y: 0, r: 5}))
            g.tambahSkor(30)
            cetak(g.ambilSkor())
            cetak(g.skor)
        """)
        self.assertEqual(out.splitlines(),
                         ["60", "true", "true", "false", "30", "30"])

    def test_game_sprite_headless(self):
        with tempfile.TemporaryDirectory() as tmp:
            gif = Path(tmp) / "sprite.gif"
            gif.write_bytes(base64.b64decode(
                "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"))
            code = """
                let g = Game.buat({modeUji: benar})
                g.gambarSprite("__GIF__", 5, 5)
                cetak("sprite ok")
            """.replace("__GIF__", gif.as_posix())
            self.assertEqual(run_ns(code).strip(), "sprite ok")


class TestContohV2(unittest.TestCase):
    def _cli(self, *args, **kwargs):
        return subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), *args],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", timeout=60, **kwargs)

    def test_contoh_baru_valid(self):
        for name in ("03_fullstack_web.mhd", "04_game_arcade.mhd"):
            proc = self._cli("check", str(ROOT / "examples" / name))
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_game_contoh_headless(self):
        env = dict(os.environ)
        env["MOHEDE_HEADLESS"] = "1"
        proc = self._cli("run", str(ROOT / "examples"
                                    / "04_game_arcade.mhd"), env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("mode uji", proc.stdout)

    def test_fullstack_contoh_live(self):
        port = 18765
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env["PORT"] = str(port)
            env["MOHEDE_DB_PATH"] = str(Path(tmp) / "toko.db")
            env["PYTHONUNBUFFERED"] = "1"
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "mohede.py"), "run",
                 str(ROOT / "examples" / "03_fullstack_web.mhd")],
                cwd=tmp, env=env, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, encoding="utf-8")
            base = f"http://127.0.0.1:{port}"
            try:
                deadline = time.time() + 15
                status, body = None, ""
                while time.time() < deadline:
                    if proc.poll() is not None:
                        break
                    try:
                        status, body = _http("GET",
                                             base + "/api/items")
                        break
                    except Exception:
                        time.sleep(0.2)
                self.assertEqual(
                    status, 200,
                    f"server contoh tidak merespons; stdout/stderr "
                    f"proc.poll={proc.poll()}")
                items = json.loads(body)
                self.assertTrue(any(
                    i["nama"] == "Kopi Arabika 1kg" for i in items))

                status, body = _http("POST", base + "/api/items", {
                    "nama": "Produk Uji", "harga": 12345, "stok": 3})
                self.assertEqual(status, 201)
                new_id = json.loads(body)["id"]

                status, body = _http("GET", base + "/")
                self.assertEqual(status, 200)
                self.assertIn("Toko Mohede Fullstack", body)
                self.assertIn("data-mhd-form", body)
                self.assertIn("Produk Uji", body)

                status, _body = _http(
                    "DELETE", f"{base}/api/items/{new_id}")
                self.assertEqual(status, 200)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                for stream in (proc.stdout, proc.stderr):
                    try:
                        stream.close()
                    except Exception:
                        pass


if __name__ == "__main__":
    unittest.main()

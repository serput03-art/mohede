"""Kontrak publik Akal pada profil aplikasi."""
import contextlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch

from mohede.errors import MohedeError
from mohede.interpreter import Interpreter
from mohede.lexer import KEYWORDS

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "mohede.py")]


def run(source):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(source, "uji_akal.mhd")
    return out.getvalue().splitlines()


class TestAkal(unittest.TestCase):
    def test_anggota(self):
        from mohede.lsp import _module_member_names
        for nama in ("Akal", "AI"):
            for metode in ("latih prediksi evaluasi latihBahasa hasilkan simpanModel muatModel "
                           "lanjutLatih vektor kemiripan cari agen").split():
                self.assertNotIn(metode, KEYWORDS)
                self.assertIn(metode, _module_member_names()[nama])

    def test_bantuan_editor(self):
        from mohede.lsp import LspServer
        server = LspServer(io.BytesIO(), io.BytesIO())
        uri = "file:///uji.mhd"
        for modul in ("Akal", "AI"):
            baris = modul + ".lanjutLatih(model, data, "
            server.documents[uri] = baris
            p = {"textDocument": {"uri": uri}, "position": {"line": 0, "character": len(baris)}}
            sig = server._signature_help(p)
            self.assertEqual(sig["activeParameter"], 2)
            self.assertEqual(sig["signatures"][0]["label"], baris + "opsi?)")
            p["position"]["character"] = len(modul) + 2
            self.assertIn("opsi?", server._hover(p)["contents"]["value"])

    def test_lanjut_latih_dan_vektor(self):
        self.assertEqual(run('''
            buat data = [["pagi", "a"], ["sore", "b"]]
            buat m = Akal.latih(data, {putaran:1})
            buat rugi = Akal.evaluasi(m, data).rugi
            buat n = Akal.lanjutLatih(m, data, {putaran:20})
            tulis Akal.evaluasi(m, data).rugi == rugi, Akal.evaluasi(n, data).rugi < rugi
            tulis Akal.prediksi(n, "malam").dikenal
            buat v = Akal.vektor(n, "pagi")
            tulis Akal.kemiripan(v, v) > 0.9999
        '''), ["true true", "false", "true"])

    def test_agen_http_lokal(self):
        permintaan = []

        class Penyedia(BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                permintaan.append((self.path, data["messages"][0]["content"]))
                aksi = ({"alat":"kuadrat","masukan":4} if len(permintaan) == 1
                        else {"jawaban":"selesai"})
                body = json.dumps({"choices":[{"message":{"content":json.dumps(aksi)}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Penyedia) as server, patch.dict(os.environ, {"NO_PROXY":"*"}):
            th = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            th.start()
            try:
                kode = '''
                    buat hasil = Akal.agen("empat kuadrat", {
                        llm:{endpoint:"http://127.0.0.1:PORT/v1", apiKey:"uji-rahasia", batasWaktu:3},
                        riwayat:["matematika"], alat:{kuadrat:tugas(n) => n*n}, batas:2
                    })
                    tulis hasil.jawaban, hasil.jejak[0].hasil
                '''.replace("PORT", str(server.server_port))
                with self.assertRaisesRegex(MohedeError, "Izin 'jaringan'"):
                    run("izin(murni) tugas f() {" + kode + "}\nf()")
                self.assertEqual(permintaan, [])
                self.assertEqual(run(kode), ["selesai 16"])
            finally:
                server.shutdown()
                th.join(3)
        self.assertEqual(len(permintaan), 2)
        for path, isi in permintaan:
            self.assertEqual(path, "/v1/chat/completions")
            self.assertNotIn("uji-rahasia", isi)
            self.assertIn("matematika", isi)
        self.assertIn('"hasil": 16', permintaan[1][1])

    def test_xor(self):
        self.assertEqual(run('''
            buat data = [[[0,0],"a"], [[1,0],"b"], [[0,1],"b"], [[1,1],"a"]]
            buat model = Akal.latih(data, {putaran: 150, benih: 5})
            buat hasil = AI.prediksi(model, [1,0])
            tulis hasil.label, hasil.peluang > 0.9
            tulis Akal.evaluasi(model, data).akurasi
            tulis Akal.evaluasi(model, [[[1,0],"a"]]).akurasi
        '''), ["b true", "1", "0"])

    def test_simpan_muat(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "model.json"
            q = json.dumps(p.as_posix())
            self.assertEqual(run(f'''
                buat m = Akal.latih([["satu angka","a"], ["dua kata","b"]])
                Akal.simpanModel(m, {q})
                buat n = AI.muatModel({q})
                tulis Akal.prediksi(n, "SATU").label
                tulis Akal.prediksi(n, "dua").peluang == Akal.prediksi(m, "dua").peluang
            '''), ["a", "true"])
            model = json.loads(p.read_text("utf8"))
            for k, v in [("format", "salah"), ("bobot", {}), ("fitur", -1)]:
                p.write_text(json.dumps({**model, k: v}), encoding="utf8")
                with self.assertRaises(MohedeError):
                    run(f'Akal.muatModel({q})')
            p.write_text("rusak", encoding="utf8")
            with self.assertRaises(MohedeError):
                run(f'Akal.muatModel({q})')

    def test_izin(self):
        for aksi in ['Akal.muatModel("tidak-ada")', 'Akal.simpanModel({}, "dilarang")']:
            with self.assertRaisesRegex(MohedeError, "Izin 'berkas'"):
                run('izin(murni) tugas f() { ' + aksi + ' }\nf()')

    def test_data_rusak(self):
        for s in ['latih([])', 'latih([[[1], "x"]])', 'latih([[[1],"a"],[[2,3],"b"]])',
                  'latih([[[benar],"a"],[[1],"b"]])','latih([["x","a"], ["y","b"]], {putar:1})',
                  'latihBahasa("aaa")', 'latihBahasa("abc", {lebar:5, kepala:2})',
                  'prediksi({}, [1])','cari("a", ["x"], 0)', 'agen("uji", {})']:
            with self.subTest(s=s), self.assertRaises(MohedeError):
                run("Akal." + s)

    def test_pencarian(self):
        self.assertEqual(run('''
            buat r = Akal.cari("BÚKU rak", ["buku", "Búku di rak", "rak", "rak"], 3)
            tulis r[0].indeks, r[0].teks
            tulis r[1].indeks, r[2].indeks
            tulis panjang(Akal.cari("asing", ["halo"]))
        '''), ["1 Búku di rak", "2 3", "0"])

    def test_agen(self):
        self.assertEqual(run('''
            tugas rencana(s) {
                jika panjang(s.jejak) == 0 { kembalikan {alat:"ganda", masukan: 12} }
                kembalikan {jawaban: teks(s.jejak[0].hasil) + s.sumber[0].teks}
            }
            buat hasil = Akal.agen("jam", {
                rencana:rencana, alat:{ganda: tugas(x) => x * 2}, dokumen:["jam","hari"]
            })
            tulis hasil.jawaban, panjang(hasil.jejak), hasil.langkah
        '''), ["24jam 1 2"])

    def test_agen_menolak(self):
        for action in ['{alat:"liar", masukan:0}', '{alat:"x", masukan:0}', '{}',
                       '{jawaban:"ok", alat:"x"}', '{jawaban:1}']:
            with self.subTest(action=action), self.assertRaises(MohedeError):
                run('Akal.agen("uji", {batas:2, alat:{x:tugas(a) => a}, rencana:tugas(s) => ' + action + '})')

    def test_agen_model(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(MohedeError):
                run('Akal.agen("halo", {llm:{}})')
            with patch("mohede.stdlib_ai._call_provider", side_effect=[
                '{"alat":"kuadrat","masukan":3}', '{"jawaban":"sembilan"}'
            ]) as provider:
                self.assertEqual(run('''
                    buat a = Akal.agen("3 kuadrat", {llm:{penyedia:"ollama"},
                        alat:{kuadrat:tugas(n) => n*n}})
                    tulis a.jawaban, a.jejak[0].hasil
                '''), ["sembilan 9"])
                self.assertIn("9", provider.call_args.args[2])

    def test_transformer(self):
        with tempfile.TemporaryDirectory() as d:
            q = json.dumps((Path(d) / 'teks.json').as_posix())
            result = run('''
                buat m = Akal.latihBahasa("abcabcabcabcabcabc", {
                    konteks: 6, lebar: 8, kepala: 2, langkah: 90, benih: 17
                })
                buat laporan = Akal.evaluasi(m, "bcabcabcab")
                tulis laporan.perpleksitas
                Akal.simpanModel(m, PATH)
                buat n = Akal.muatModel(PATH)
                tulis Akal.hasilkan(n, "a", {panjang: 8, suhu: 0})
                buat o = {panjang: 10, benih: 99}
                tulis Akal.hasilkan(m, "b", o) == Akal.hasilkan(n, "b", o)
            '''.replace("PATH", q))
            self.assertLess(float(result[0]), 1.5)
            self.assertEqual(result[1:], ["abcabcabc", "true"])

    def test_template(self):
        with tempfile.TemporaryDirectory() as d:
            for args in [["init","asisten","--template","ai"],["uji","asisten"],
                         ["run","asisten/utama.mhd"]]:
                p = subprocess.run(CLI+args, cwd=d, capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            self.assertIn("instalasi", p.stdout)
            self.assertIn("Topik eksekusi", p.stdout)
            self.assertIn("Topik pengujian", p.stdout)
            self.assertIn("belum jelas", p.stdout)

    @unittest.skipUnless(sys.platform == "win32", "Pemasang Windows")
    def test_pemasang_akal_dan_obrolan(self):
        with tempfile.TemporaryDirectory() as d:
            tujuan = Path(d) / "Mohede lokal"
            exe = tujuan / "mohede.exe"

            def cli(args, cwd=d, pesan=""):
                p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                                   input=pesan, timeout=60)
                self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
                return p.stdout

            cli(["powershell.exe", "-NoProfile", "-File", ROOT / "pasang.ps1",
                 "-Tujuan", tujuan, "-DenganAkal"])
            cli([exe, "init", "asisten", "--template", "ai"])
            proyek = Path(d) / "asisten"
            cli([exe, "run", "latih.mhd"], proyek)
            self.assertTrue((proyek / "topik.akal.json").is_file())
            hasil = cli([exe, "run", "obrolan.mhd"], proyek,
                        "jalankan program\n/ulang\n/lupa\n/ulang\n/keluar\n")
            self.assertEqual(hasil.count("mohede run utama.mhd"), 2)
            self.assertIn("Belum ada percakapan", hasil)
            self.assertFalse((tujuan / "mohede" / "templat" / "ai" / "topik.akal.json").exists())

    def test_rute(self):
        src = ROOT / "examples" / "28_akal.mhd"
        p = subprocess.run(CLI+["run","--native",str(src)],capture_output=True,text=True,timeout=30)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Akal", p.stderr)
        if sys.platform == 'win32':
            p = subprocess.run([ROOT/"bin/mohede.exe",str(src),"--tanpa-python"],
                               capture_output=True,text=True,timeout=30)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("Akal", p.stderr)

    def test_q_learning_mohede_murni(self):
        src = ROOT / "examples" / "31_kebijakan.mhd"
        commands = [CLI + ["run", "--interpret", str(src)]]
        if sys.platform == "win32":
            commands.append([ROOT / "bin/mohede.exe", "--tanpa-python", src])
        for argv in commands:
            p = subprocess.run(argv, text=True, capture_output=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            self.assertEqual(p.stdout.strip().splitlines(), [
                "Tujuan 15 [0, 4, 8, 12, 13, 14, 15]", "Tujuan 12 [0, 4, 8, 12]"])

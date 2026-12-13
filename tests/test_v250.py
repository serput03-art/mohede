"""Regresi 2.5. Bekerja hanya di direktori sementara."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mohede.errors import MohedeError
from mohede.interpreter import Interpreter
from mohede import lumbung

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")


class TestMandiri(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def jalan(self, *args):
        p = subprocess.run(args, cwd=self.base, capture_output=True, text=True,
                           encoding="utf-8", env={**os.environ, "MOHEDE_HEADLESS": "1"},
                           timeout=180)
        self.assertEqual(p.returncode, 0, p.stderr[-1500:])
        return p.stdout.strip()

    def test_transaksi(self):
        p = self.base / "uji.lmb"
        def aksi(kode):
            Interpreter().run_source('buat p = "' + p.as_posix() + '"\n' + kode)
        aksi('Lumbung.simpan(p,"nama","Börö")')
        self.assertEqual(p.read_bytes()[:4], b"LMB1")
        aksi('Lumbung.transaksi(p,[["simpan","k2","z"],["simpan","k1","a"]])')
        data = p.read_bytes()
        self.assertEqual(data[:4], b"LMB2")
        aksi('Lumbung.transaksi(p,[["hapus","k2"],["cocok","nama","salah"]])')
        with self.assertRaises(MohedeError):
            aksi('Lumbung.transaksi(p,[["simpan","k1","b"],["salah"]])')
        self.assertEqual(p.read_bytes(), data)
        p.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        aksi('Lumbung.baca(p,"k1")')
        with self.assertRaises(MohedeError):
            aksi('Lumbung.simpan(p,"lain","tes")')
        self.assertNotEqual(p.read_bytes(), data)

    def test_kapasitas(self):
        p = self.base / "besar.lmb"
        isi = "x" * (17 * 1024 * 1024)
        lumbung._simpan(p, self.base / "sementara", {"a": isi, "b":"ok"})
        self.assertEqual(self.jalan(CLI, "--tanpa-python", ROOT / "examples/15_transaksi.mhd").splitlines()[-1], "80 20")
        src = self.base / "besar.mhd"
        src.write_text('tulis Lumbung.baca("besar.lmb","b")\ntulis Lumbung.jumlah("besar.lmb")')
        self.assertEqual(self.jalan(CLI, "--tanpa-python", src), "ok\n2")

    def test_antar_mesin(self):
        src = ROOT / "examples/15_transaksi.mhd"
        app = self.base / "uji.exe"
        expected = self.jalan(sys.executable, ROOT / "mohede.py", "run", "--interpret", src)
        self.assertTrue(expected.endswith("80 20"))
        self.assertEqual(self.jalan(CLI, "--tanpa-python", src), expected)
        for compiler in ([CLI, "build", "--tanpa-python"], [sys.executable, ROOT / "mohede.py", "build"]):
            self.jalan(*compiler, src, "-o", app)
            self.assertEqual(self.jalan(app), expected)

    def test_aplikasi(self):
        src = ROOT / "examples/16_aplikasi.mhd"
        html = self.base / "hasil-demo.html"
        app = self.base / "demo.exe"
        ref = self.jalan(sys.executable, ROOT / "mohede.py", "run", "--interpret", src)
        self.assertEqual(ref.splitlines()[:3], ["16", "49", "bantuan"])
        data = html.read_bytes()
        self.assertIn(b"Nia &amp; Mohede", data)
        self.jalan(CLI, "check", "--ketat", "--tanpa-python", src)
        self.jalan(CLI, "build", "--tanpa-python", src, "-o", app)
        for cmd in ([CLI, "run", "--tanpa-python", src], [app]):
            html.unlink()
            self.assertEqual(self.jalan(*cmd), ref)
            self.assertEqual(html.read_bytes(), data)

    def test_jendela(self):
        src = ROOT / "examples/20_jendela.mhd"
        app = self.base / "jendela.exe"
        self.jalan(CLI, "build", "--tanpa-python", src, "-o", app)
        for cmd in ([CLI, "--tanpa-python", src], [app],
                    [sys.executable, ROOT/"mohede.py", "run", "--interpret", src]):
            self.assertEqual(self.jalan(*cmd), "Yaahowu, Nia!")

    def test_kernel(self):
        img = self.base / "sistem.img"
        self.jalan(CLI, "kernel", ROOT / "examples/17_kernel.mhd", "-o", img)
        data = img.read_bytes()
        self.assertEqual(len(data), 1474560)
        self.assertEqual(data[510:512], b"\x55\xaa")
        self.assertIn(b"Selamat datang", data[512:])
        src = self.base / "salah.mhd"
        src.write_text("Berkas.baca(\"x\")")
        p = subprocess.run([CLI, "kernel", src, "-o", img], capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(img.read_bytes(), data)

    def test_tumbukan(self):
        import json
        src = ROOT / "examples/21_tumbukan.mhd"
        app = self.base / "tumbukan.exe"
        self.jalan(CLI, "build", "--tanpa-python", src, "-o", app)
        for cmd in ([CLI, "--tanpa-python", src], [app],
                    [sys.executable, ROOT/"mohede.py", "run", "--interpret", src]):
            self.assertEqual(self.jalan(*cmd), "true true\ntrue\n240")
        fisika = self.base / "gerak.mhd"
        fisika.write_text('tulis JSON.teks(Dunia3D.simulasikan([[0, 9, 0, 1, 0, 0]], 9, 120))')
        for cmd in ([CLI, "--tanpa-python", fisika],
                    [sys.executable, ROOT/"mohede.py", "run", "--interpret", fisika]):
            x, y, z, vx, vy, vz = json.loads(self.jalan(*cmd))[0]
            self.assertAlmostEqual(x, 1)
            self.assertAlmostEqual(y, 9 - 9 * 121 / 240)
            self.assertAlmostEqual(vy, -9)
            self.assertEqual((z, vx, vz), (0, 1, 0))

    def test_fisika(self):
        src = ROOT / "examples/18_fisika.mhd"
        self.assertEqual(self.jalan(CLI, "--tanpa-python", src), "240")
        self.assertEqual(self.jalan(sys.executable, ROOT / "mohede.py", "run", "--interpret", src), "240")

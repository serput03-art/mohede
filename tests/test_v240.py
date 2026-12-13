"""Uji sistem Mohede 2.4 dengan berkas dan direktori kerja terisolasi."""
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mohede.errors import MohedeError
from mohede.interpreter import Interpreter

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / ("mohede.exe" if sys.platform == "win32" else "mohede")


def hasil(source, interp=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        (interp or Interpreter()).run_source(source)
    return out.getvalue()


class TestTerpadu(unittest.TestCase):
    def test_loop_bulat(self):
        kode = """buat i = 0
buat n: bulat = 5
buat s = 0
selama i < n { s += i; i += 1 }
tulis s, i"""
        self.assertEqual(hasil(kode), "10 5\n")
        from mohede.tracer import Tracer
        mesin = Interpreter()
        mesin.tracer = Tracer("uji")
        self.assertEqual(hasil(kode, mesin), "10 5\n")
        self.assertEqual(hasil("buat i = 0\nbuat reaktif d = i * 2\nselama i < 4 { i += 1 }\ntulis d"), "8\n")
        with self.assertRaises(MohedeError):
            hasil("tetap i = 0\nselama i < 1 { i += 1 }")

    def test_loop_campuran_dan_fallback(self):
        kode = """buat i = 6
buat s: bulat = -5
selama i >= 1 { s = (s * 3 + i) % 7; i -= 1 }
tulis s, i
selama i < 3 { i += 1; s += i }
tulis s
selama i < 4 { i += 1; s = s / 2 }
tulis s
"""
        # Desimal pada target bertipe bulat harus tetap ditolak.
        with self.assertRaises(MohedeError):
            hasil(kode)
        kode = kode.replace("s: bulat", "s")
        acuan = -5
        for i in range(6, 0, -1):
            acuan = (acuan * 3 + i) % 7
        self.assertEqual(hasil(kode).splitlines()[:2], [f"{acuan} 0", str(acuan + 6)])
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "deret.mhd"
            src.write_text(kode, encoding="utf-8")
            self.assertEqual(self.jalan(td, CLI, "run", "--tanpa-python", src), hasil(kode))

    def test_klien_tolak_modul_lokal(self):
        for panggil in ('Lumbung.jumlah("lokal.lmb")', 'Inti.tombol()'):
            with self.assertRaisesRegex(MohedeError, "tidak tersedia di blok klien"):
                hasil("buat skrip = klien { tulis " + panggil + " }")

    def test_lumbung(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "catatan.lmb"
            awal = f'buat p = "{db.as_posix()}"\n'
            with patch.dict(sys.modules, {"sqlite3": None}):
                self.assertEqual(hasil(awal + 'tulis Lumbung.baca(p,"a") ?? "belum"'), "belum\n")
                hasil(awal + 'Lumbung.simpan(p,"a","Nia")')
                hasil(awal + 'Lumbung.simpan(p,"b","")')
                self.assertEqual(hasil(awal + 'tulis Lumbung.jumlah(p), Lumbung.ada(p,"b")'), "2 true\n")
                self.assertEqual(hasil(awal + 'tulis Lumbung.hapus(p,"a"), Lumbung.hapus(p,"a")'), "true false\n")
            data = db.read_bytes()
            self.assertTrue(data.startswith(b"LMB1"))
            lock = Path(str(db) + ".lock")
            lock.mkdir()
            with self.assertRaises(MohedeError):
                hasil(awal + 'Lumbung.simpan(p,"c","1")')
            lock.rmdir()
            with self.assertRaises(MohedeError):
                hasil(awal + 'izin(murni) { Lumbung.baca(p,"b") }')
            self.assertEqual(data, db.read_bytes())
            db.write_bytes(data[:-1])
            with self.assertRaises(MohedeError):
                hasil(awal + 'Lumbung.simpan(p,"a","123")')
            self.assertEqual(db.read_bytes(), data[:-1])

    def jalan(self, folder, *cmd):
        res = subprocess.run(cmd, cwd=folder, capture_output=True, text=True,
                             encoding="utf-8", timeout=180)
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        return res.stdout

    def test_lumbung_antar_mesin_dan_komponen(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "data.mhd"
            exe = Path(td) / "data.exe"
            src.write_text('''kompilasi { buat awal = [1, 2 * 3 + 1] }
komponen Skor {
    buat n = awal[1]
    tugas naik() { n += 1 }
}
Skor.naik()
tulis Skor.n
buat i = 0
buat a: bulat = -8
selama i < 4 { a = (a * 3 + i) % 7; i += 1 }
tulis i, a
buat terkecil = -9223372036854775807 - 1
tulis terkecil % -1
buat r = 0.5
selama r < 1.5 { r += 1 }
tulis r
modul Data { buat lokasi = "buku.lmb" }
buat p = Data.lokasi
tulis Lumbung.baca(p, "asal")
Lumbung.simpan(p, "balik", "Börö")
tulis Lumbung.jumlah(p)
''', encoding="utf-8")
            db = (Path(td) / "buku.lmb").as_posix()
            hasil(f'Lumbung.simpan("{db}", "asal", "Niha")')
            self.jalan(td, CLI, "check", "--ketat", "--tanpa-python", src)
            with src.open("a", encoding="utf-8") as f:
                f.write('tetap k = 0\ncoba { selama k < 1 { k += 1 } } tangkap e { tulis "tetap" }\n')
            expected = "8\n4 0\n0\n1.5\nNiha\n2\ntetap\n"
            self.assertEqual(self.jalan(td, CLI, "run", "--tanpa-python", src), expected)
            self.assertEqual(hasil(f'tulis Lumbung.baca("{db}", "balik")'), "Börö\n")
            self.jalan(td, CLI, "build", "--tanpa-python", src, "-o", exe)
            self.assertEqual(self.jalan(td, exe), expected)
            src.write_text('tulis Lumbung.baca("buku.lmb","asal")\nLumbung.simpan("buku.lmb","x","3")\n'
                           'buat n: bulat = -9223372036854775807 - 1\ntulis n % -1')
            self.jalan(td, sys.executable, ROOT / "mohede.py", "build", src, "-o", exe)
            self.assertEqual(self.jalan(td, exe), "Niha\n0\n")
            self.assertEqual(hasil(f'tulis Lumbung.baca("{db}", "x")'), "3\n")

    def test_kompilasi_mandiri(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "persiapan Niha ö.mhd"
            src.write_text('kompilasi { buat x = [2 ** 4, 3 * 9]; tetap y = 2 + 3 }\ntulis x[1] + y')
            self.assertEqual(self.jalan(td, CLI, "run", "--tanpa-python", src), "32\n")
            src.write_text('kompilasi { buat x = Berkas.tulisTeks("jejak", "x") }')
            res = subprocess.run([CLI, "check", "--tanpa-python", src], cwd=td, capture_output=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse((Path(td) / "jejak").exists())

    def test_inti(self):
        with tempfile.TemporaryDirectory() as td:
            img = Path(td) / "inti.img"
            self.jalan(td, CLI, "inti", ROOT / "examples" / "13_inti.mhd", "-o", img)
            data = img.read_bytes()
            self.assertEqual(len(data), 512)
            self.assertEqual(data[-2:], b"\x55\xaa")
            bad = Path(td) / "buruk.mhd"
            for kode in ['tulis "' + 'x'*600 + '"', 'Berkas.baca("x")']:
                bad.write_text(kode)
                res = subprocess.run([CLI, "inti", bad, "-o", img], capture_output=True)
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(img.read_bytes(), data)

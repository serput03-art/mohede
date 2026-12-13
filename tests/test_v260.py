"""Uji compiler skalar dan fitur web dengan tiga jalur eksekusi."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")


class TestMohede260(unittest.TestCase):
    def periksa(self, src, ref, python=True):
        with tempfile.TemporaryDirectory() as td:
            p, app = Path(td)/"uji.mhd", Path(td)/"uji.exe"
            p.write_text(src, encoding="utf-8")
            cmds = [[CLI, "run", "--tanpa-python", p], [app]]
            if python:
                cmds.append([sys.executable, ROOT/"mohede.py", "run", "--interpret", p])
            for i, cmd in enumerate([[CLI, "build", "--tanpa-python", p, "-o", app], *cmds]):
                res = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=180, cwd=td)
                self.assertEqual(res.returncode, 0, res.stderr[-1200:])
                if i:
                    self.assertEqual(res.stdout.strip(), ref)

    def test_bulat(self):
        self.periksa("""tugas hitung(n: bulat): bulat {
    buat i: bulat = 0
    buat a: bulat = 0
    selama i < n {
        a = (a - 5) % 13
        i += 1
    }
    kembalikan a
}
tulis hitung(0)
tulis hitung(6)
""", "0\n9")

    def test_bungkus(self):
        self.periksa("""tugas naik(n: bulat): bulat {
    kembalikan n + 1
}
tulis naik(9223372036854775807)
""", "-9223372036854775808", python=False)

    def test_gerak(self):
        src = ROOT / "examples/23_penjelajah.mhd"
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "penjelajah.m3d"
            for cmd in ([CLI, "--tanpa-python", src], [sys.executable, ROOT/"mohede.py","run","--interpret",src]):
                subprocess.run(cmd, cwd=td, check=True, capture_output=True, timeout=10)
                self.assertEqual(path.read_bytes(), ("MHD3D1\n" + "".join(
                    f"{i*6} {i*2} 1.68\n" for i in range(180))).encode())
                path.unlink()

    def test_pemulihan(self):
        from peralatan.pulihkan_lumbung import salin
        from mohede import lumbung
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "catatan.lmb"
            lock = root / "catatan.lmb.lock"
            lock.mkdir()
            pending = lock / "baru"
            lumbung._simpan(src, root / "x", {"nia": "lama"})
            lumbung._simpan(pending, root / "y", {"nia": "baru"})
            dst = root / "hasil.lmb"
            self.assertEqual(salin(src, dst, True), 1)
            self.assertEqual(lumbung._baca(dst), {"nia": "baru"})
            with self.assertRaises(ValueError):
                salin(src, dst)
            pending.write_bytes(pending.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                salin(src, root/"gagal.lmb", True)
            self.assertFalse((root/"gagal.lmb").exists())
            self.assertEqual(lumbung._baca(src), {"nia": "lama"})

    def test_laman(self):
        self.periksa((ROOT/"examples/22_laman.mhd").read_text(encoding="utf-8"),
            '<section class="kartu"><img src="ikon.png" alt="Mohede" loading="lazy">'
            '<a href="/teman">Nia &amp; Budi</a><strong>sapa</strong></section>')

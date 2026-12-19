"""Kontrak target 3D, tanpa browser, SDK Android, atau berkas dari APK."""
import base64
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UjiGim3D(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.src = self.base / "main.mhd"

    def bangun(self, src, *opsi):
        self.src.write_text(src, encoding="utf-8")
        return subprocess.run([sys.executable, str(ROOT / "mohede.py"), "build",
                               str(self.src), "--format", "gim3d", *opsi],
                              encoding="utf8", capture_output=True, cwd=self.base)

    def test_klien_aset_dan_urutan_modul(self):
        (self.base / "tema.mhd").write_text(
            'buat kode = klien { window.nomor = 81 }', encoding="utf8")
        (self.base / "ikon.png").write_bytes(b'abc\x00')
        r = self.bangun('''impor "tema.mhd" sebagai Tema
buat judul = "<Tes>"
buat antarmuka = "<b>Halo</b>"
buat adegan = klien { cetak("</ScRiPt>") }
buat permainan = [Tema.kode, adegan]''', "--aset", "ikon=ikon.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        h = self.src.with_suffix(".html").read_text(encoding="utf8")
        self.assertIn("<title>&lt;Tes&gt;</title>", h)
        self.assertIn("<b>Halo</b>", h)
        self.assertIn("data:image/png;base64," + base64.b64encode(b'abc\x00').decode(), h)
        self.assertNotIn("</ScRiPt>", h)
        self.assertIn("connect-src 'none'", h)
        self.assertIn("Pentas3D", h)
        self.assertLess(h.index("window.nomor = 81"), h.index(r'<\/ScRiPt>'))

    def test_tolak_program_di_luar_format(self):
        for src in ('buat permainan = "kode"', 'buat permainan = []',
                    'buat permainan = klien { Dunia3D.tampilkan() }',
                    'buat permainan = klien { kelas Jenis {} }',
                    'buat permainan = klien { buat v = Pentas3D.bukka() }',
                    'impor "main.mhd" sebagai Siklus\nbuat permainan = klien {}',
                    'buat permainan = klien {}\nBerkas.tulis("sisa","gagal")'):
            with self.subTest(src=src):
                r = self.bangun(src)
                self.assertNotEqual(r.returncode, 0)
                self.assertNotIn("Traceback", r.stderr)
                self.assertFalse(self.src.with_suffix(".html").exists())
                self.assertFalse((self.base / "sisa").exists())

    def test_lindungi_sumber_dan_tolak_profil_inti(self):
        kode = 'buat permainan = klien { buat dunia = Pentas3D.buka() }'
        for args in [("-o", str(self.src)), ("--profil", "inti"), ("--aset", "keliru")]:
            r = self.bangun(kode, *args)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(self.src.read_text(encoding="utf8"), kode)
            self.assertNotIn("Traceback", r.stderr)

    def test_contoh_dapat_dibangun_tanpa_aset_pribadi(self):
        for nama in ("27_pentas.mhd", "bola/utama.mhd"):
            with self.subTest(nama=nama):
                hasil = self.base / "contoh.html"
                r = subprocess.run([sys.executable, str(ROOT / "mohede.py"), "build",
                                    str(ROOT / "examples" / nama), "--format", "gim3d",
                                    "-o", str(hasil)], capture_output=True, encoding="utf8")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("Pentas3D.buka(", hasil.read_text(encoding="utf8"))

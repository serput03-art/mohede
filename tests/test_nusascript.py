"""Pengujian otomatis Mohede (tanpa dependensi eksternal).

Jalankan dari root proyek:
    python -m unittest discover -s tests -v
"""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.errors import MohedeError as NusaError          # noqa: E402
from mohede.interpreter import Interpreter   # noqa: E402


def run_ns(code, filename="<test>"):
    """Jalankan potongan kode Mohede; kembalikan teks stdout-nya."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, filename)
    return out.getvalue()


class TestDasar(unittest.TestCase):
    def test_variabel_dan_aritmetika(self):
        out = run_ns("""
            let x = 7
            x += 3
            cetak(x * 2)
            cetak(7 / 2)
            cetak(2 ** 10)
        """)
        self.assertEqual(out.splitlines(), ["20", "3.5", "1024"])

    def test_tipe_dan_anotasi(self):
        out = run_ns("""
            let umur: int = 30
            let phi: float = 3
            let nama: string = "Rina"
            cetak(type(umur) + "/" + type(nama) + "/" + type(benar))
        """)
        self.assertEqual(out.strip(), "int/string/bool")

    def test_cetak_alias_dan_print(self):
        out = run_ns('cetak("a")\nprint("b")\ntampilkan("c")')
        self.assertEqual(out.splitlines(), ["a", "b", "c"])


class TestFungsi(unittest.TestCase):
    def test_fungsi_dan_default(self):
        out = run_ns("""
            fn halo(nama, sapaan = "Halo") { return sapaan + " " + nama }
            cetak(halo("Dewi"))
            cetak(halo("Dewi", "Hai"))
        """)
        self.assertEqual(out.splitlines(), ["Halo Dewi", "Hai Dewi"])

    def test_rekursi_fibonacci(self):
        out = run_ns("""
            fn fib(n) {
                if n < 2 { return n }
                return fib(n - 1) + fib(n - 2)
            }
            cetak(fib(10))
        """)
        self.assertEqual(out.strip(), "55")

    def test_closure(self):
        out = run_ns("""
            fn buatPenghitung() {
                let n = 0
                return fn() { n += 1; return n }
            }
            let hitung = buatPenghitung()
            cetak(hitung())
            cetak(hitung())
        """)
        self.assertEqual(out.splitlines(), ["1", "2"])

    def test_lambda_panah(self):
        out = run_ns("""
            let dua = (x) => x * 2
            let kuadrat = x => x * x
            cetak(dua(21))
            cetak(kuadrat(9))
        """)
        self.assertEqual(out.splitlines(), ["42", "81"])


class TestPercabanganDanLoop(unittest.TestCase):
    def test_if_else_if_else(self):
        out = run_ns("""
            fn predikat(n) {
                if n >= 80 { return "A" }
                else if n >= 60 { return "B" }
                else { return "C" }
            }
            cetak(predikat(90))
            cetak(predikat(70))
            cetak(predikat(10))
        """)
        self.assertEqual(out.splitlines(), ["A", "B", "C"])

    def test_alias_jika(self):
        out = run_ns('jika salah { cetak("x") } selainnya { cetak("y") }')
        self.assertEqual(out.strip(), "y")

    def test_for_in_while_break_continue(self):
        out = run_ns("""
            let total = 0
            for n in [1, 2, 3, 4, 5] {
                if n == 3 { continue }
                if n == 5 { break }
                total += n
            }
            cetak(total)
            let i = 0
            while i < 3 { i += 1 }
            cetak(i)
        """)
        # 1 + 2 + 4 (3 di-skip oleh continue, 5 berhenti oleh break)
        self.assertEqual(out.splitlines(), ["7", "3"])

    def test_for_gaya_c(self):
        out = run_ns("""
            let total = 0
            for (let i = 0; i < 4; i++) { total += i }
            cetak(total)
        """)
        self.assertEqual(out.strip(), "6")


class TestKoleksiDanString(unittest.TestCase):
    def test_list_dan_method(self):
        out = run_ns("""
            let xs = [3, 1, 2]
            xs.push(4)
            cetak(xs.len())
            cetak(xs[0] + xs[-1])
            cetak(2 in xs)
            cetak(xs.pop())
        """)
        self.assertEqual(out.splitlines(), ["4", "7", "true", "4"])

    def test_map_dot_dan_indeks(self):
        out = run_ns("""
            let u = { nama: "Sari", umur: 28 }
            u.umur += 1
            cetak(u.nama)
            cetak(u["umur"])
            u["kota"] = "Bandung"
            cetak(u.kota)
        """)
        self.assertEqual(out.splitlines(), ["Sari", "29", "Bandung"])

    def test_interpolasi_string(self):
        out = run_ns("""
            let nama = "Budi"
            let nilai = 40 + 2
            cetak("Halo ${nama}, nilai=${nilai}")
        """)
        self.assertEqual(out.strip(), "Halo Budi, nilai=42")

    def test_string_umum(self):
        out = run_ns("""
            cetak("abc".upper())
            cetak("  x ".trim())
            cetak("a,b,c".split(",").len())
            cetak("halo" * 2)
        """)
        self.assertEqual(out.splitlines(), ["ABC", "x", "3", "halohalo"])


class TestStrukturAplikasi(unittest.TestCase):
    def test_component_counter(self):
        out = run_ns("""
            component Penghitung {
                let hitungan = 0
                fn naik() { hitungan += 1; return hitungan }
            }
            cetak(Penghitung.naik())
            cetak(Penghitung.naik())
        """)
        self.assertEqual(out.splitlines(), ["1", "2"])

    def test_module_inline(self):
        out = run_ns("""
            module Matematika {
                let PI_LOKAL = 3.14
                fn duaKali(x) { return x * 2 }
            }
            cetak(Matematika.PI_LOKAL)
            cetak(Matematika.duaKali(21))
        """)
        self.assertEqual(out.splitlines(), ["3.14", "42"])

    def test_import_file_relain(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "lib.mhd").write_text(
                'fn tambah(a, b) { return a + b }\nconst VERSI = 2\n',
                encoding="utf-8")
            main = folder / "main.mhd"
            main.write_text(
                'import "lib.mhd" as Lib\ncetak(Lib.tambah(20, 22))\n',
                encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                Interpreter().run_source(
                    main.read_text(encoding="utf-8"), str(main))
            self.assertEqual(out.getvalue().strip(), "42")


class TestError(unittest.TestCase):
    def test_error_sintaks_menunjuk_baris_dan_kolom(self):
        code = "let a = 1\nlet = 5\n"
        with self.assertRaises(NusaError) as ctx:
            run_ns(code, "rusak.mhd")
        text = str(ctx.exception)
        self.assertIn("baris 2", text)
        self.assertIn("rusak.mhd", text)
        self.assertIn("^", text)

    def test_error_variabel_belum_didefinisikan(self):
        with self.assertRaises(NusaError) as ctx:
            run_ns('cetak("aman")\ncetak(tidakAda)\n', "run.mhd")
        text = str(ctx.exception)
        self.assertIn("baris 2", text)
        self.assertIn("tidakAda", text)

    def test_error_bagi_nol(self):
        with self.assertRaises(NusaError) as ctx:
            run_ns("let x = 10 / 0")
        self.assertIn("nol", str(ctx.exception).lower())

    def test_error_ubah_konstanta(self):
        with self.assertRaises(NusaError) as ctx:
            run_ns("const PI2 = 3\nPI2 = 4")
        self.assertIn("konstanta", str(ctx.exception))

    def test_error_tipe_anotasi(self):
        with self.assertRaises(NusaError) as ctx:
            run_ns('let umur: int = "tiga puluh"')
        self.assertIn("Tipe tidak cocok", str(ctx.exception))

    def test_error_jumlah_argumen(self):
        with self.assertRaises(NusaError) as ctx:
            run_ns("fn f(a, b) { return a }\ncetak(f(1))")
        self.assertIn("argumen", str(ctx.exception))


class TestContohBawaan(unittest.TestCase):
    def _run_cli(self, name):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), "run",
             str(ROOT / "examples" / name)],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_contoh_dasar(self):
        out = self._run_cli("01_dasar.mhd")
        self.assertIn("Jumlah 1..5 = 15", out)
        self.assertIn("Semua contoh dasar berhasil", out)

    def test_contoh_aplikasi_toko(self):
        out = self._run_cli("02_aplikasi_toko.mhd")
        self.assertIn("TOTAL BAYAR: Rp352.203", out)
        self.assertIn("Subtotal (3 jenis item): Rp334.000", out)
        self.assertIn("Stok Susu Bubuk tidak cukup", out)


if __name__ == "__main__":
    unittest.main()

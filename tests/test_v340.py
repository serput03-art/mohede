"""Regresi 3.3, bootstrapping dan paritas pustaka Mohede 3.4."""
import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mohede.interpreter import Interpreter
from mohede.errors import MohedeError
from mohede.lexer import Lexer
from mohede.parser import Parser
from mohede.transpiler import transpile_program
from mohede.transpiler_js import transpile_js_block
from mohede.inti_compiler import compile_inti_source


def cli(*args, **kwargs):
    return subprocess.run([sys.executable, str(ROOT / "mohede.py"), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          timeout=120, **kwargs)


class Regresi(unittest.TestCase):
    def test_pisah_unicode(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            Interpreter().run_source('cetak(join(split("Nö🌱", ""), "|"), panjang("".split("")))')
        self.assertEqual(buf.getvalue(), "N|ö|🌱 0\n")

    def test_alur_cabang_dan_galat(self):
        kode = """
        impor "pustaka/Alur.mhd" sebagai Alur
        buat dag = [["terbit", ["A", "B"]], ["A", ["dasar"]], ["B", ["dasar"]], ["dasar", []]]
        buat biaya = Alur.jalurKritis(dag, {dasar: 1, A: 2, B: 4, terbit: 1})
        assert(biaya.ok dan biaya.durasi == 6 dan biaya.mulai["terbit"] == 5)
        assert(join(biaya.jalur, "/") == "dasar/B/terbit")
        assert(join(Alur.terdampak(dag, ["A", "A"]).urutan, " ") == "A terbit")
        assert(panjang(Alur.terdampak(dag, []).urutan) == 0)
        assert(Alur.rencana([]).ok)
        assert(bukan Alur.rencana([["x", []], ["x", []]]).ok)
        assert(bukan Alur.rencana([["x", ["y"]]]).ok)
        assert(bukan Alur.rencana([["x", ["x"]]]).ok)
        assert(bukan Alur.rencana([["x", ["y", "y"]], ["y", []]]).ok)
        assert(bukan Alur.terdampak(dag, ["takAda"]).ok)
        assert(bukan Alur.jalurKritis(dag, {}).ok)
        """
        Interpreter().run_source(kode, str(ROOT / "tes.mhd"))

    def test_csv_bulat_balik(self):
        kode = r"""
        impor "pustaka/Tabel.mhd" sebagai Tabel
        buat sumber = "nama;catatan;id\r\nNö;\"x;\"\"y\"\"\nz\";001\r\nRia;;002\r\n"
        buat t = Tabel.bacaCSV(sumber, ";")
        assert(t.ok, t.pesan)
        assert(t.data[0].catatan == "x;\"y\"\nz" dan t.data[0].id == "001")
        assert(t.data[1].catatan == "")
        buat hasil = Tabel.tulisCSV(t.kolom, t.data, ";")
        assert(hasil.ok dan hasil.teks == sumber)
        assert(bukan Tabel.bacaCSV("a,a\n1,2", ",").ok)
        assert(bukan Tabel.bacaCSV("a,b\n1", ",").ok)
        assert(bukan Tabel.bacaCSV("a\n\"rusak", ",").ok)
        assert(bukan Tabel.bacaCSV("a\n\"x\"rusak", ",").ok)
        assert(bukan Tabel.bacaCSV("a\nx\"y", ",").ok)
        assert(bukan Tabel.bacaCSV("a", "").ok)
        assert(bukan Tabel.tulisCSV(["a"], [{}], ",").ok)
        """
        Interpreter().run_source(kode, str(ROOT / "tes.mhd"))

    def test_verifikasi_rusak(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            src = p / "lib.mhd"
            src.write_text("cetak(1)", encoding="utf-8")
            self.assertEqual(cli("paket", "pasang", src, "--ke", tmp).returncode, 0)
            lock = p / "mohede.lock"
            isi = lock.read_text(encoding="utf-8")
            for rusak in [isi.split("sha256 =")[0], isi + isi, "acak", "",
                          isi.replace("paket_mohede/lib.mhd", "lib.mhd")]:
                with self.subTest(lock=rusak):
                    lock.write_text(rusak, encoding="utf-8")
                    r = cli("paket", "verifikasi", "--ke", tmp)
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertNotIn("Traceback", r.stderr)

    def test_indeks_rusak(self):
        with tempfile.TemporaryDirectory() as tmp:
            for isi in ["{", '["x"]', '{"paket": {}}']:
                (Path(tmp) / "mohede_registry.json").write_text(isi, encoding="utf-8")
                r = cli("paket", "cari", "--ke", tmp)
                self.assertEqual(r.returncode, 1)
                self.assertNotIn("Traceback", r.stderr)

    def test_generik_berbatas_dan_ruang_lingkup(self):
        baik = """
        tugas id<Elemen>(nilai: Elemen): Elemen { kembalikan nilai }
        assert(id(7) == 7)
        """
        Interpreter().run_source(baik)
        with self.assertRaises(MohedeError):
            Interpreter().run_source("buat isi: Z = 3")
        with self.assertRaisesRegex(MohedeError, "Bernama"):
            Interpreter().run_source("""
            sifat Bernama { tugas nama(): teks }
            tugas periksa<T: Bernama>(nilai: T) { kembalikan 1 }
            periksa(3)
            """)

    def test_sifat_native_tidak_mengubah_ast(self):
        src = (ROOT / "examples/32_generik_sifat.mhd").read_text(encoding="utf-8")
        prog = Parser(Lexer(src).tokenize(), "<uji>", src).parse()
        semula = repr(prog)
        cpp = transpile_program(prog)
        self.assertIn("memenuhiSifat", cpp)
        self.assertNotIn(', "T")', cpp)
        self.assertEqual(repr(prog), semula)

    def test_llvm_statis_dan_logika(self):
        kode = """
        statis tetap BATAS: u32 = 40u32 + 2u32
        @ekspor
        tugas aman(x: u32): logika {
            kembalikan x != 0u32 dan (BATAS / x) > 1u32
        }
        """
        with tempfile.TemporaryDirectory() as tmp:
            hasil = Path(tmp) / "aman.ll"
            r = compile_inti_source(kode, "uji.mhd", hasil, fmt="llvm")
            self.assertTrue(r.ok, (r.compiler_stderr, r.diagnostics))
            data = hasil.read_text(encoding="utf-8")
            self.assertIn("@BATAS = constant i32 42", data)
            self.assertIn("phi i1", data)
            self.assertLess(data.index("br i1"), data.index("udiv"))

    def test_nilai_struktur_llvm(self):
        src = ROOT / "examples/33_borrow_llvm.mhd"
        with tempfile.TemporaryDirectory() as tmp:
            for target, bits in [("x86_64-bebas", 64), ("wasm32-bebas", 32)]:
                ll = Path(tmp) / "contoh.ll"
                r = compile_inti_source(src.read_text(encoding="utf-8"), str(src), ll,
                                        fmt="llvm", target=target)
                self.assertTrue(r.ok, r.compiler_stderr)
                data = ll.read_text(encoding="utf-8")
                self.assertIn("insertvalue %struct.Penyangga", data)
                self.assertIn("extractvalue %struct.Penyangga", data)
                self.assertIn(f"i{bits} 4096", data)
                self.assertNotIn("store %struct.Penyangga 0", data)
                if shutil.which("clang"):
                    subprocess.run(["clang", "-x", "ir", "-c", ll, "-o", ll.with_suffix(".o")],
                                   capture_output=True, check=True, timeout=30)


@unittest.skipUnless(shutil.which("node"), "Node.js diperlukan untuk target ES2022")
class Mandiri(unittest.TestCase):
    def test_klien_unicode(self):
        src = 'buat skrip = klien { cetak(panjang("Nö🌱"), panjang(split("a🌱", "")), panjang("🌱".split(""))) }'
        block = Parser(Lexer(src).tokenize(), "<klien>", src).parse().statements[0].value.body
        r = subprocess.run(["node", "-"], input=transpile_js_block(block), text=True, capture_output=True,
                           encoding="utf-8", timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "3 2 1\n")

    def test_dua_generasi_dan_program_baru(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            kompiler = p / "mohede.cjs"
            r = cli("mandiri", "--uji", "-o", kompiler, cwd=p)
            self.assertEqual(r.returncode, 0, r.stderr)
            sumber = ROOT / "mohede_mandiri/kompiler.mhd"
            # Hanya Node dan artefak yang baru dibuat, tanpa bantuan CLI.
            def terjemah(path):
                return subprocess.run(["node", kompiler], cwd=p, input=str(path)+"\n",
                                      text=True, encoding="utf-8", capture_output=True, timeout=20)
            generasi = terjemah(sumber)
            self.assertEqual(generasi.returncode, 0, generasi.stderr)
            self.assertEqual(generasi.stdout, kompiler.read_text(encoding="utf-8"))
            berkas = p / "uji baru.mhd"
            berkas.write_text('tugas f(n) { jika n < 2 { kembalikan 1 } kembalikan n * f(n-1) }\n'
                              'cetak(f(6), 2 + 3 * 4, panjang("ö🌱"))', encoding="utf-8")
            js = terjemah(berkas)
            self.assertEqual(js.returncode, 0, js.stderr)
            hasil = subprocess.run(["node", "-"], input=js.stdout, text=True, capture_output=True,
                                   encoding="utf-8", timeout=10)
            self.assertEqual(hasil.stdout, "720 14 2\n", hasil.stderr)
            for rusak in ['buat x = 1\njika x {', 'buat x = "abc', 'buat x = 4 @ 3']:
                berkas.write_text(rusak, encoding="utf-8")
                gagal = terjemah(berkas)
                self.assertNotEqual(gagal.returncode, 0)
                self.assertIn("baris", gagal.stderr)
                self.assertEqual(gagal.stdout, "")

    def test_benih_node_dan_contoh(self):
        seed = ROOT / "mohede_mandiri/benih.cjs"
        src = seed.with_name("kompiler.mhd")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            def build(f):
                proc = subprocess.run(["node", seed], input=str(f)+"\n", capture_output=True,
                                      text=True, encoding="utf-8", cwd=p, timeout=25)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                return proc.stdout

            self.assertEqual(build(src), seed.read_text(encoding="utf-8"))
            for nama in ["01_dasar", "02_aplikasi_toko", "08_ketat_pola_native_oop",
                         "09_gaya_kertas_anak", "10_nilai_cadangan", "34_alur", "35_tabel"]:
                with self.subTest(nama=nama):
                    program = ROOT / "examples" / (nama + ".mhd")
                    js = build(program)
                    hasil = subprocess.run(["node", "-"], input=js, text=True, encoding="utf-8",
                                           capture_output=True, cwd=p, timeout=15)
                    self.assertEqual(hasil.returncode, 0, hasil.stderr)
                    py = cli("run", "--interpret", program, cwd=p)
                    self.assertEqual(py.returncode, 0, py.stderr)
                    self.assertEqual(hasil.stdout, py.stdout)

    def test_pustaka_alur(self):
        src = ROOT / "examples/34_alur.mhd"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "alur.cjs"
            r = cli("mandiri", src, "-o", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            py = cli("run", "--interpret", src)
            self.assertEqual(py.returncode, 0, py.stderr)
            self.assertIn("uji | kemas | terbit", py.stdout)
            self.assertIn("Siklus", py.stdout)
            js = subprocess.run(["node", out], capture_output=True, text=True, encoding="utf-8", timeout=20)
            self.assertEqual(js.returncode, 0, js.stderr)
            self.assertEqual(js.stdout, py.stdout)

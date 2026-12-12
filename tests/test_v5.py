"""Pengujian Mohede: compiler C++23 -O3 -march=native -flto, Arena,
memoriMB, bench memori, dan launcher mohede.cmd.

Jalankan: python -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__                # noqa: E402
from mohede.interpreter import Interpreter    # noqa: E402
from mohede.lexer import Lexer                # noqa: E402
from mohede.parser import Parser              # noqa: E402
from mohede.transpiler import transpile_program  # noqa: E402


def _transpile(code):
    tokens = Lexer(code, "<uji-v5>").tokenize()
    program = Parser(tokens, "<uji-v5>", code).parse()
    return transpile_program(program)


class TestCompilerFlagsArena(unittest.TestCase):
    def test_flag_compiler_cpp23_march_flto(self):
        source = (ROOT / "mohede.py").read_text(encoding="utf-8")
        start = source.index("def _compile_cpp_code")
        end = source.index("def _run_native_program")
        segment = source[start:end]
        for flag in ("-O3", "-march=native", "-flto", "-std=c++23",
                     "-pthread"):
            self.assertIn(flag, segment)

    def test_arena_di_hasil_transpilasi(self):
        cpp = _transpile("""
            buat xs = [1, 2, 3]
            xs.push(4)
            buat m = {nama: "x"}
            cetak(panjang(xs))
            cetak(m.nama)
        """)
        self.assertIn("struct ArenaMohede", cpp)
        self.assertIn("PembebasArena", cpp)
        self.assertIn("arenaMohede()", cpp)

    def test_mohede_cmd_ada(self):
        cmd = ROOT / "mohede.cmd"
        self.assertTrue(cmd.is_file())
        self.assertIn("mohede.py", cmd.read_text(encoding="utf-8"))


class TestMemori(unittest.TestCase):
    def test_memori_interpreter(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Interpreter().run_source(
                "cetak(memoriMB() > 0)", "<uji-v5>")
        self.assertEqual(out.getvalue().strip(), "true")

    def test_memori_native(self):
        code = """
            buat xs = [1, 2, 3]
            xs.push(4)
            cetak(panjang(xs))
            cetak(memoriMB() > 0)
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "mem.mhd"
            exe = Path(tmp) / "mem.exe"
            src.write_text(code, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "build",
                 str(src), "-o", str(exe)],
                cwd=str(ROOT), capture_output=True, text=True,
                encoding="utf-8", timeout=300)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(), ["4", "true"])


class TestBenchMemori(unittest.TestCase):
    def test_bench_menampilkan_memori(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), "bench", "--cepat"],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", timeout=900)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Memori puncak", proc.stdout)
        self.assertIn("MB", proc.stdout)
        self.assertIn("C++23", proc.stdout)


class TestVersiEkstensi(unittest.TestCase):
    def test_versi_sinkron(self):
        ext = ROOT / "vscode-mohede"
        pkg = json.loads((ext / "package.json").read_text(
            encoding="utf-8"))
        self.assertEqual(pkg["version"], __version__)
        self.assertTrue(
            (ext / f"mohede-{__version__}.vsix").is_file())


if __name__ == "__main__":
    unittest.main()

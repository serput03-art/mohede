"""Pengujian Diferensial Lintas 4 Mesin Mohede v3.0.0 (`profil aplikasi`).

Memastikan 100% paritas output dan perilaku galat pada matriks program di seluruh mesin:
1. Python Interpreter (`Interpreter().run_source`)
2. Python Transpiler (`python mohede.py build`)
3. Native C++23 CLI VM (`bin/mohede.exe run --tanpa-python`)
4. Native C++23 CLI Build (`bin/mohede.exe build --tanpa-python`)
"""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.errors import MohedeError        # noqa: E402
from mohede.interpreter import Interpreter   # noqa: E402

BIN_EXE = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")


def _run_py_interp(code: str) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        Interpreter().run_source(code, "<diff>")
    return buf.getvalue()


def _run_cmd(cmd, cwd, timeout=180):
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


class TestV30Differential(unittest.TestCase):
    def _assert_all_four_identical(self, code: str, expected: str):
        # 1. Python interpreter
        out_interp = _run_py_interp(code)
        self.assertEqual(out_interp, expected, "Python interpreter output mismatch")

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            src = tdir / "diff_prog.mhd"
            py_exe = tdir / ("py_build.exe" if os.name == "nt" else "py_build")
            nat_exe = tdir / ("nat_build.exe" if os.name == "nt" else "nat_build")
            src.write_text(code, encoding="utf-8")

            # 2. mohede.py build
            b_py = _run_cmd([sys.executable, str(ROOT / "mohede.py"), "build", str(src), "-o", str(py_exe)], tdir)
            self.assertEqual(b_py.returncode, 0, f"mohede.py build gagal:\n{b_py.stderr}")
            r_py = _run_cmd([str(py_exe)], tdir, timeout=60)
            self.assertEqual(r_py.returncode, 0, f"py_build runtime gagal:\n{r_py.stderr}")
            self.assertEqual(r_py.stdout, expected, "mohede.py build output mismatch")

            # 3. bin/mohede.exe run --tanpa-python
            r_vm = _run_cmd([str(BIN_EXE), "run", "--tanpa-python", str(src)], tdir, timeout=60)
            self.assertEqual(r_vm.returncode, 0, f"native VM gagal:\n{r_vm.stderr}")
            self.assertEqual(r_vm.stdout, expected, "native VM output mismatch")

            # 4. bin/mohede.exe build --tanpa-python
            b_nat = _run_cmd([str(BIN_EXE), "build", "--tanpa-python", str(src), "-o", str(nat_exe)], tdir)
            self.assertEqual(b_nat.returncode, 0, f"native build gagal:\n{b_nat.stderr}")
            r_nat = _run_cmd([str(nat_exe)], tdir, timeout=60)
            self.assertEqual(r_nat.returncode, 0, f"nat_build runtime gagal:\n{r_nat.stderr}")
            self.assertEqual(r_nat.stdout, expected, "native build output mismatch")

    def test_diff_pisah_unicode(self):
        self._assert_all_four_identical(
            'cetak(join(split("Nö🌱", ""), "|"), panjang("".split("")))\n',
            "N|ö|🌱 0\n",
        )

    def test_diff_hex_bin_oct_and_suffix_literals(self):
        code = (
            "buat a = 0xCAFE_BABE\n"
            "buat b = 0b1101_0010_1010\n"
            "buat c = 0o7654\n"
            "buat d = 255u8\n"
            "buat e = -128i8\n"
            "buat f = 0x10_0000u64\n"
            "cetak(a, b, c, d, e, f)\n"
        )
        expected = f"{0xCAFEBABE} {0b110100101010} {0o7654} 255 -128 {0x100000}\n"
        self._assert_all_four_identical(code, expected)

    def test_diff_bitwise_shifts_and_precedence(self):
        code = (
            "buat x = 0xF0\n"
            "buat y = 0x3C\n"
            "cetak(x & y, x | y, x ^ y, ~0, ~(-1))\n"
            "cetak(1 << 10, 1024 >> 3)\n"
            "buat flags = 0x35\n"
            "cetak(flags & 0x0F == 0x05)\n"
            "buat m = 0x0F\n"
            "m |= 0xA0\n"
            "m &= 0xF7\n"
            "m ^= 0x11\n"
            "m <<= 2\n"
            "m >>= 1\n"
            "cetak(m)\n"
        )
        m = 0x0F
        m |= 0xA0
        m &= 0xF7
        m ^= 0x11
        m <<= 2
        m >>= 1
        expected = f"{0xF0 & 0x3C} {0xF0 | 0x3C} {0xF0 ^ 0x3C} -1 0\n1024 128\ntrue\n{m}\n"
        self._assert_all_four_identical(code, expected)

    def test_diff_wrapping_arithmetic(self):
        code = (
            "buat maks = 9223372036854775807\n"
            "buat mins = -9223372036854775808\n"
            "cetak(maks +% 1)\n"
            "cetak(mins -% 1)\n"
            "cetak(4611686018427387904 *% 2)\n"
            "cetak(100 +% 23, 10 -% 30, -7 *% 6)\n"
        )
        expected = (
            "-9223372036854775808\n"
            "9223372036854775807\n"
            "-9223372036854775808\n"
            "123 -20 -42\n"
        )
        self._assert_all_four_identical(code, expected)

    def test_diff_control_flow_and_match(self):
        code = (
            "tugas klasifikasi(n: bulat): bulat {\n"
            "    kembalikan cocokkan n {\n"
            "        pola 0 => 100\n"
            "        pola 1 | 2 | 3 => 200\n"
            "        pola 4..10 => 300\n"
            "        lainnya => 400\n"
            "    }\n"
            "}\n"
            "buat total = 0\n"
            "buat i = 0\n"
            "selama i <= 12 {\n"
            "    total += klasifikasi(i)\n"
            "    i += 1\n"
            "}\n"
            "cetak(total)\n"
        )
        # 0->100, 1..3->600, 4..10->2100, 11..12->800 => 3600
        self._assert_all_four_identical(code, "3600\n")

    def test_diff_large_maps_order_and_lookup(self):
        code = (
            "buat m = {}\n"
            "buat i = 0\n"
            "selama i < 500 {\n"
            "    m[\"k_${i}\"] = i * 3 + 1\n"
            "    i += 1\n"
            "}\n"
            "buat jumlah = 0\n"
            "buat j = 0\n"
            "selama j < 500 {\n"
            "    jumlah += m[\"k_${j}\"]\n"
            "    j += 1\n"
            "}\n"
            "cetak(jumlah, m[\"k_0\"], m[\"k_499\"])\n"
        )
        total = sum(i * 3 + 1 for i in range(500))
        self._assert_all_four_identical(code, f"{total} 1 1498\n")

    def test_diff_recursion_guard_clean_error(self):
        code = (
            "tugas dalam_sekali(n: bulat): bulat {\n"
            "    jika n <= 0 { kembalikan 0 }\n"
            "    kembalikan 1 + dalam_sekali(n - 1)\n"
            "}\n"
            "cetak(dalam_sekali(5000))\n"
        )
        # 1. Python interpreter raises MohedeError or RecursionError (never crash)
        with self.assertRaises((MohedeError, RecursionError)):
            _run_py_interp(code)

        segfault_codes = {-11, 139, -1073741571, 3221225725, -1073741819, 3221225477}
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            src = tdir / "rec.mhd"
            py_exe = tdir / ("rec_py.exe" if os.name == "nt" else "rec_py")
            nat_exe = tdir / ("rec_nat.exe" if os.name == "nt" else "rec_nat")
            src.write_text(code, encoding="utf-8")

            # 2. mohede.py build -> clean non-zero exit (NOT SIGSEGV / stack overflow)
            b_py = _run_cmd([sys.executable, str(ROOT / "mohede.py"), "build", str(src), "-o", str(py_exe)], tdir)
            self.assertEqual(b_py.returncode, 0, b_py.stderr)
            r_py = _run_cmd([str(py_exe)], tdir, timeout=30)
            self.assertNotEqual(r_py.returncode, 0)
            self.assertNotIn(r_py.returncode, segfault_codes)
            self.assertIn("rekursi", (r_py.stderr + r_py.stdout).lower())

            # 3. Native CLI VM
            r_vm = _run_cmd([str(BIN_EXE), "run", "--tanpa-python", str(src)], tdir, timeout=30)
            self.assertNotEqual(r_vm.returncode, 0)
            self.assertNotIn(r_vm.returncode, segfault_codes)
            self.assertIn("rekursi", (r_vm.stderr + r_vm.stdout).lower())

            # 4. Native CLI build
            b_nat = _run_cmd([str(BIN_EXE), "build", "--tanpa-python", str(src), "-o", str(nat_exe)], tdir)
            self.assertEqual(b_nat.returncode, 0, b_nat.stderr)
            r_nat = _run_cmd([str(nat_exe)], tdir, timeout=30)
            self.assertNotEqual(r_nat.returncode, 0)
            self.assertNotIn(r_nat.returncode, segfault_codes)
            self.assertIn("rekursi", (r_nat.stderr + r_nat.stdout).lower())


if __name__ == "__main__":
    unittest.main()

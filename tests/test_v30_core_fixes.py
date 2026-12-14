"""Pengujian TDD Task 1 Mohede v3.0.0 — Core Engine Hardening & Systems Lexer/Operators.

Mencakup:
1. Literal 0x/0b/0o, pemisah `_`, akhiran tipe (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`),
   penolakan overflow integer (`Error Leksikal`, tidak pernah diam-diam jadi `double`).
2. Operator bitwise (`&`, `|`, `^`, `~`, `<<`, `>>`), compound (`&=`, `|=`, `^=`, `<<=`, `>>=`),
   presedensi di atas perbandingan (`flags & 0x0F == 0x05`), kompatibilitas `cocokkan` `pola 1 | 2`,
   serta token sistem `@`, `::`, `->`.
3. Aritmetika wrapping 64-bit dua-komplemen (`+%`, `-%`, `*%`) identik di semua mesin.
4. Bebas kebocoran memori RAII pada `Nilai::daftar`/`Nilai::peta`/`FnPtr` di transpiler C++23.
5. Pelindung kedalaman rekursi (`DepthGuard` maks 1024) tanpa SIGSEGV/stack-overflow di VM & build.
6. `OrderedValueMap` berindeks hash O(1) mempertahankan urutan penyisipan di `native_cli`.
7. Subperintah CLI `mohede bersih`, pemangkasan cache `.mohede_build/`, dan pesan fallback bersih.
8. Penguatan pemeriksaan tipe ketat (`--ketat`) untuk akses field & tipe kembalian fungsi.
"""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.errors import MohedeError            # noqa: E402
from mohede.interpreter import Interpreter       # noqa: E402
from mohede.lexer import Lexer, Token            # noqa: E402
from mohede.parser import Parser                 # noqa: E402
from mohede.transpiler import UnsupportedFeature, transpile_program  # noqa: E402
from mohede.typechecker import check_program     # noqa: E402

BIN_EXE = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")


def _run_py_interp(code, filename="<uji-v30>"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, filename)
    return out.getvalue()


def _run_py_cli(*args, cwd=None, timeout=180):
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )


def _run_native_cli(*args, cwd=None, timeout=180):
    return subprocess.run(
        [str(BIN_EXE), *args],
        cwd=str(cwd or ROOT),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )


class TestMohedeV30CoreFixes(unittest.TestCase):
    def _assert_all_engines_match(self, code, expected_stdout):
        # 1. Python interpreter
        py_out = _run_py_interp(code)
        self.assertEqual(py_out, expected_stdout, "Python interpreter mismatch")

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "prog.mhd"
            py_exe = Path(tmp) / "prog_py.exe"
            nat_exe = Path(tmp) / "prog_nat.exe"
            src.write_text(code, encoding="utf-8")

            # 2. Python transpiler (mohede.py build)
            b_py = _run_py_cli("build", str(src), "-o", str(py_exe), cwd=tmp)
            self.assertEqual(b_py.returncode, 0, f"mohede.py build gagal:\n{b_py.stderr}")
            r_py = subprocess.run(
                [str(py_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(r_py.returncode, 0, r_py.stderr)
            self.assertEqual(r_py.stdout, expected_stdout, "mohede.py build output mismatch")

            # 3. Native CLI VM (bin/mohede.exe run --tanpa-python)
            r_vm = _run_native_cli("run", "--tanpa-python", str(src), cwd=tmp)
            self.assertEqual(r_vm.returncode, 0, f"native CLI VM gagal:\n{r_vm.stderr}")
            self.assertEqual(r_vm.stdout, expected_stdout, "native CLI VM mismatch")

            # 4. Native CLI build (bin/mohede.exe build --tanpa-python)
            b_nat = _run_native_cli("build", "--tanpa-python", str(src), "-o", str(nat_exe), cwd=tmp)
            self.assertEqual(b_nat.returncode, 0, f"native CLI build gagal:\n{b_nat.stderr}")
            r_nat = subprocess.run(
                [str(nat_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(r_nat.returncode, 0, r_nat.stderr)
            self.assertEqual(r_nat.stdout, expected_stdout, "native CLI build output mismatch")

    # 1. Hex/bin/oct literals, `_`, type suffixes, and integer overflow rejection
    def test_hex_bin_oct_and_suffix_literals(self):
        # Verify Token.suffix metadata in Python lexer
        toks = Lexer("0xFF 0xDEAD_BEEF 0b1010_0101 0o755 255u8 0xB8000u64 0xFFFFFFFF80000000u64 3.14f32 @ :: ->").tokenize()
        num_toks = [t for t in toks if t.type == "NUMBER"]
        self.assertEqual([t.value for t in num_toks], [
            0xFF, 0xDEADBEEF, 0b10100101, 0o755, 255, 0xB8000, 0xFFFFFFFF80000000, 3.14
        ])
        self.assertEqual([t.suffix for t in num_toks], [
            None, None, None, None, "u8", "u64", "u64", "f32"
        ])
        punct_types = [t.type for t in toks if t.type in ("AT", "COLONCOLON", "THIN_ARROW")]
        self.assertEqual(punct_types, ["AT", "COLONCOLON", "THIN_ARROW"])

        # Evaluate identically across all 4 engines
        code = (
            "cetak(0xFF)\n"
            "cetak(0xDEAD_BEEF)\n"
            "cetak(0b1010_0101)\n"
            "cetak(0o755)\n"
            "cetak(255u8)\n"
            "cetak(0xB8000u64)\n"
            "cetak(1_000_000i64)\n"
        )
        expected = "255\n3735928559\n165\n493\n255\n753664\n1000000\n"
        self._assert_all_engines_match(code, expected)

        # Out-of-range integer literals MUST fail with Error Leksikal (never silent float!)
        for bad in (
            "999999999999999999999999999",
            "18446744073709551615",
            "9223372036854775808",
            "0x", "0b2", "0o8", "256u8", "0x1G",
        ):
            with self.subTest(bad_py=bad):
                with self.assertRaises(MohedeError) as ctx:
                    Lexer(f"buat x = {bad}\n", "<bad>").tokenize()
                self.assertEqual(ctx.exception.kind, "Error Leksikal")

        # Parser-level guard against standalone non-negated 9223372036854775808
        raw_toks = [
            Token("LET", "buat", 1, 1),
            Token("IDENT", "x", 1, 6),
            Token("ASSIGN", "=", 1, 8),
            Token("NUMBER", 9223372036854775808, 1, 10, suffix=None, base=10),
            Token("EOF", "", 1, 29),
        ]
        with self.assertRaises(MohedeError) as pctx:
            Parser(raw_toks, "<bad-parser>", "buat x = 9223372036854775808").parse()
        self.assertEqual(pctx.exception.kind, "Error Leksikal")

        with tempfile.TemporaryDirectory() as tmp:
            for bad in (
                "999999999999999999999999999",
                "18446744073709551615",
                "9223372036854775808",
                "0x", "0b2", "0o8", "256u8",
            ):
                with self.subTest(bad_native=bad):
                    fp = Path(tmp) / "overflow.mhd"
                    fp.write_text(f"buat x = {bad}\ncetak(tipe(x), x)\n", encoding="utf-8")
                    res = _run_native_cli("run", "--tanpa-python", str(fp), cwd=tmp)
                    self.assertNotEqual(res.returncode, 0, f"Seharusnya gagal untuk {bad}, stdout={res.stdout!r}")
                    self.assertIn("Error Leksikal", res.stderr + res.stdout)

        # Binary subtraction MUST NOT bypass signed-suffix range limits
        binary_sub_cases = (
            "buat x = 1 - 128i8\n",
            "buat x = 1 - 32768i16\n",
            "buat x = 1 - 2147483648i32\n",
            "buat x = 1 - 9223372036854775808\n",
            "buat x = 1 - 9223372036854775808i64\n",
            "buat a = 1\nbuat x = a - 128i8\n",
            "buat pola = 1\nbuat y = pola - 128i8\n",
            "buat x = (1) - 128i8\n",
        )
        for bad_src in binary_sub_cases:
            with self.subTest(bad_sub_py=bad_src.strip()):
                with self.assertRaises(MohedeError) as ctx:
                    toks = Lexer(bad_src, "<bad-sub>").tokenize()
                    Parser(toks, "<bad-sub>", bad_src).parse()
                self.assertEqual(ctx.exception.kind, "Error Leksikal")

        with tempfile.TemporaryDirectory() as tmp:
            for bad_src in binary_sub_cases:
                with self.subTest(bad_sub_native=bad_src.strip()):
                    fp = Path(tmp) / "bad_sub.mhd"
                    fp.write_text(bad_src, encoding="utf-8")
                    res = _run_native_cli("run", "--tanpa-python", str(fp), cwd=tmp)
                    self.assertNotEqual(res.returncode, 0, f"Seharusnya ditolak: {bad_src!r}")
                    self.assertIn("Error Leksikal", res.stderr + res.stdout)

        # True unary signed minimum literals (including after contextual keywords) MUST succeed across all 4 engines
        signed_min_code = (
            "buat a = -128i8\n"
            "buat b = -32768i16\n"
            "buat c = -2147483648i32\n"
            "buat d = -9223372036854775808\n"
            "buat e = -9223372036854775808i64\n"
            "buat f = 1 - -128i8\n"
            "cetak(a, b, c, d, e, f)\n"
            "buat m1 = cocokkan a {\n"
            "    pola -128i8 => 1\n"
            "    lainnya => 0\n"
            "}\n"
            "buat m2 = cocokkan d {\n"
            "    pola -9223372036854775808 => 1\n"
            "    lainnya => 0\n"
            "}\n"
            "cetak(m1, m2)\n"
            "x adalah -128i8\n"
            "tulis x\n"
            "x jadi -128i8\n"
            "tulis -128i8\n"
            "cetak(x)\n"
        )
        self._assert_all_engines_match(
            signed_min_code,
            "-128 -32768 -2147483648 -9223372036854775808 -9223372036854775808 129\n"
            "1 1\n"
            "-128\n"
            "-128\n"
            "-128\n",
        )

    # 1b. Unsigned 64-bit literals > INT64_MAX must NEVER silently sign-corrupt in profil aplikasi
    def test_unsigned_u64_no_silent_sign_corruption(self):
        code = (
            "buat x = 0xFFFFFFFF80000000u64\n"
            "cetak(x)\n"
            "cetak(x > 0)\n"
        )
        expected = "18446744071562067968\ntrue\n"

        # 1. Python interpreter preserves exact unsigned value
        self.assertEqual(_run_py_interp(code), expected)

        # 2. Python transpiler rejects cleanly via UnsupportedFeature (never static_cast<long long>)
        prog = Parser(Lexer(code, "<u64>").tokenize(), "<u64>", code).parse()
        with self.assertRaises(UnsupportedFeature):
            transpile_program(prog, "<u64>", code)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "u64_high.mhd"
            exe = Path(tmp) / "u64_high.exe"
            src.write_text(code, encoding="utf-8")

            # 3. mohede.py run falls back cleanly to interpreter with identical output
            r_py = _run_py_cli("run", str(src), cwd=tmp)
            self.assertEqual(r_py.returncode, 0, r_py.stderr)
            self.assertEqual(r_py.stdout, expected)

            # 4. bin/mohede.exe run auto-falls back cleanly to Python interpreter
            r_auto = _run_native_cli("run", str(src), cwd=tmp)
            self.assertEqual(r_auto.returncode, 0, r_auto.stderr)
            self.assertEqual(r_auto.stdout, expected)

            # 5. Under --tanpa-python, native CLI run & build fail cleanly (never print -2147483648!)
            r_no_py = _run_native_cli("run", "--tanpa-python", str(src), cwd=tmp)
            self.assertNotEqual(r_no_py.returncode, 0, f"Seharusnya menolak unsigned > INT64_MAX: {r_no_py.stdout!r}")
            self.assertNotIn("-2147483648", r_no_py.stdout)

            b_no_py = _run_native_cli("build", "--tanpa-python", str(src), "-o", str(exe), cwd=tmp)
            self.assertNotEqual(b_no_py.returncode, 0, "Build --tanpa-python seharusnya menolak unsigned > INT64_MAX")

    # 2. Bitwise & shift operators, compound assign, precedence above comparison, and cocokkan `|`
    def test_bitwise_and_shift_precedence(self):
        code = (
            "buat flags: bulat = 0x15\n"
            "cetak(flags & 0x0F == 0x05)\n"
            "cetak(0x03 | 0x04 == 0x07)\n"
            "cetak(0x0F ^ 0x05 == 0x0A)\n"
            "cetak(1 << 4 == 16)\n"
            "cetak(64 >> 2 == 16)\n"
            "cetak(~0)\n"
            "cetak(~5)\n"
            "buat v: bulat = 0xFF\n"
            "v &= 0x0F\n"
            "v |= 0x30\n"
            "v ^= 0x05\n"
            "v <<= 2\n"
            "v >>= 1\n"
            "cetak(v)\n"
            "buat x = 2\n"
            "buat res = cocokkan x {\n"
            "    pola 1 | 2 => \"ok\"\n"
            "    lainnya => \"no\"\n"
            "}\n"
            "cetak(res)\n"
        )
        # v trace: 0xFF & 0x0F = 0x0F (15); 15 | 0x30 = 0x3F (63); 63 ^ 5 = 58; 58 << 2 = 232; 232 >> 1 = 116
        expected = "true\ntrue\ntrue\ntrue\ntrue\n-1\n-6\n116\nok\n"
        self._assert_all_engines_match(code, expected)

        # Verify strict typechecking accepts valid bitwise/shift code
        prog = Parser(Lexer(code, "<bit>").tokenize(), "<bit>", code).parse()
        self.assertEqual(check_program(prog, "<bit>", code, strict=True), [])

    # 3. Wrapping 64-bit two's-complement arithmetic parity (+%, -%, *%)
    def test_wrapping_arithmetic_parity(self):
        code = (
            "buat a: bulat = 9223372036854775807 +% 1\n"
            "buat b: bulat = -9223372036854775808 -% 1\n"
            "buat c: bulat = 4611686018427387904 *% 2\n"
            "cetak(a)\n"
            "cetak(b)\n"
            "cetak(c)\n"
            "cetak(a == -9223372036854775808)\n"
            "cetak(b == 9223372036854775807)\n"
            "cetak(c == -9223372036854775808)\n"
        )
        expected = (
            "-9223372036854775808\n"
            "9223372036854775807\n"
            "-9223372036854775808\n"
            "true\ntrue\ntrue\n"
        )
        self._assert_all_engines_match(code, expected)

    # 4. Arena memory leak fix: 200,000 temporary 10-element lists stay under 60 MB
    def test_arena_no_memory_leak(self):
        code = (
            "buat total = 0\n"
            "buat i = 0\n"
            "selama i < 200000 {\n"
            "    buat xs = [1, 2, 3, 4, 5, 6, 7, 8, 9, i]\n"
            "    total += xs[9]\n"
            "    i += 1\n"
            "}\n"
            "cetak(total)\n"
            "cetak(memoriMB())\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "arena_loop.mhd"
            exe = Path(tmp) / "arena_loop.exe"
            src.write_text(code, encoding="utf-8")
            b = _run_py_cli("build", str(src), "-o", str(exe), cwd=tmp)
            self.assertEqual(b.returncode, 0, b.stderr)
            r = subprocess.run(
                [str(exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = r.stdout.strip().splitlines()
            self.assertEqual(len(lines), 2, r.stdout)
            self.assertEqual(int(lines[0]), 200000 * 199999 // 2)
            peak_mb = float(lines[1])
            self.assertLess(
                peak_mb, 60.0,
                f"Kebocoran memori arena terdeteksi! Peak RSS = {peak_mb:.2f} MB (>= 60 MB)"
            )

    # 5. Recursion depth guard (max 1024) prevents SIGSEGV in VM, Python build, & native build
    def test_recursion_guard_no_segfault(self):
        code = (
            "tugas f(n: bulat): bulat {\n"
            "    jika n <= 0 { kembalikan 0 }\n"
            "    kembalikan 1 + f(n - 1)\n"
            "}\n"
            "cetak(f(5000))\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "rekursi.mhd"
            py_exe = Path(tmp) / "rekursi_py.exe"
            nat_exe = Path(tmp) / "rekursi_nat.exe"
            src.write_text(code, encoding="utf-8")

            # (a) Native CLI VM
            r_vm = _run_native_cli("run", "--tanpa-python", str(src), cwd=tmp)
            self.assertEqual(r_vm.returncode, 1, f"VM exit={r_vm.returncode} (bukan exit bersih 1): {r_vm.stderr}")
            self.assertIn("rekursi", (r_vm.stderr + r_vm.stdout).lower())

            # (b) Python transpiler build
            b_py = _run_py_cli("build", str(src), "-o", str(py_exe), cwd=tmp)
            self.assertEqual(b_py.returncode, 0, b_py.stderr)
            r_py = subprocess.run(
                [str(py_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(r_py.returncode, 1, f"py-build exit={r_py.returncode} (stack overflow?): {r_py.stderr}")
            self.assertIn("rekursi", (r_py.stderr + r_py.stdout).lower())

            # (c) Native CLI build
            b_nat = _run_native_cli("build", "--tanpa-python", str(src), "-o", str(nat_exe), cwd=tmp)
            self.assertEqual(b_nat.returncode, 0, b_nat.stderr)
            r_nat = subprocess.run(
                [str(nat_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(r_nat.returncode, 1, f"nat-build exit={r_nat.returncode} (stack overflow?): {r_nat.stderr}")
            self.assertIn("rekursi", (r_nat.stderr + r_nat.stdout).lower())

            # (d) Recursive class field initializer without baru() must ALSO be guarded
            cls_code = (
                "kelas Bom {\n"
                "    buat anak = Bom()\n"
                "}\n"
                "buat b = Bom()\n"
            )
            cls_src = Path(tmp) / "rekursi_kelas.mhd"
            cls_py_exe = Path(tmp) / "rekursi_kelas_py.exe"
            cls_nat_exe = Path(tmp) / "rekursi_kelas_nat.exe"
            cls_src.write_text(cls_code, encoding="utf-8")

            c_vm = _run_native_cli("run", "--tanpa-python", str(cls_src), cwd=tmp)
            self.assertEqual(c_vm.returncode, 1, f"VM kelas exit={c_vm.returncode}: {c_vm.stderr}")
            self.assertIn("rekursi", (c_vm.stderr + c_vm.stdout).lower())

            cb_py = _run_py_cli("build", str(cls_src), "-o", str(cls_py_exe), cwd=tmp)
            self.assertEqual(cb_py.returncode, 0, cb_py.stderr)
            cr_py = subprocess.run(
                [str(cls_py_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(cr_py.returncode, 1, f"py-build kelas exit={cr_py.returncode}: {cr_py.stderr}")
            self.assertIn("rekursi", (cr_py.stderr + cr_py.stdout).lower())

            cb_nat = _run_native_cli("build", "--tanpa-python", str(cls_src), "-o", str(cls_nat_exe), cwd=tmp)
            self.assertEqual(cb_nat.returncode, 0, cb_nat.stderr)
            cr_nat = subprocess.run(
                [str(cls_nat_exe)], cwd=tmp, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(cr_nat.returncode, 1, f"nat-build kelas exit={cr_nat.returncode}: {cr_nat.stderr}")
            self.assertIn("rekursi", (cr_nat.stderr + cr_nat.stdout).lower())

    # 6. OrderedValueMap O(1) linear scaling for 20,000 keys + preserved insertion order
    def test_ordered_map_linear_scaling(self):
        code = (
            "buat m = {}\n"
            "buat i = 0\n"
            "selama i < 20000 {\n"
            "    m[\"k\" + teks(i)] = i\n"
            "    i += 1\n"
            "}\n"
            "buat total = 0\n"
            "buat j = 0\n"
            "selama j < 20000 {\n"
            "    total += m[\"k\" + teks(j)]\n"
            "    j += 1\n"
            "}\n"
            "buat ks = m.keys()\n"
            "cetak(total)\n"
            "cetak(panjang(ks), ks[0], ks[1], ks[19999])\n"
        )
        expected = f"{20000 * 19999 // 2}\n20000 k0 k1 k19999\n"
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "map_scale.mhd"
            src.write_text(code, encoding="utf-8")
            t0 = time.perf_counter()
            r_vm = _run_native_cli("run", "--tanpa-python", str(src), cwd=tmp)
            elapsed = time.perf_counter() - t0
            self.assertEqual(r_vm.returncode, 0, r_vm.stderr)
            self.assertEqual(r_vm.stdout, expected)
            self.assertLess(
                elapsed, 2.0,
                f"OrderedValueMap terlalu lambat (O(N^2)?): {elapsed:.3f}s >= 2.0s"
            )

    # 7. CLI `bersih` subcommand, cache pruning, & clean fallback reporting
    def test_cli_bersih_and_clean_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_dir = Path(tmp) / ".mohede_build"
            sub = build_dir / "build-dummy"
            sub.mkdir(parents=True)
            (sub / "a.cpp").write_bytes(b"x" * 2048)
            (sub / "b.obj").write_bytes(b"y" * 4096)

            res = _run_py_cli("bersih", cwd=tmp)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse(build_dir.exists(), ".mohede_build harus terhapus setelah mohede bersih")
            self.assertIn("2", res.stdout)
            self.assertIn("MB", res.stdout)

            # Running bersih again when empty succeeds cleanly
            res2 = _run_py_cli("bersih", cwd=tmp)
            self.assertEqual(res2.returncode, 0, res2.stderr)

            # Test automatic cache pruning helper when > threshold
            import importlib.util
            spec = importlib.util.spec_from_file_location("mohede_cli_mod", str(ROOT / "mohede.py"))
            mohede_cli = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mohede_cli)
            old_dir = build_dir / "old-run"
            new_dir = build_dir / "new-run"
            old_dir.mkdir(parents=True)
            new_dir.mkdir(parents=True)
            (old_dir / "big1.bin").write_bytes(b"1" * 4096)
            os.utime(old_dir / "big1.bin", (1000, 1000))
            os.utime(old_dir, (1000, 1000))
            (new_dir / "big2.bin").write_bytes(b"2" * 2048)
            mohede_cli._prune_build_cache(build_dir, max_bytes=3000)
            self.assertFalse(old_dir.exists(), "Cache lama harus dipangkas saat melebihi batas")
            self.assertTrue(new_dir.exists(), "Cache terbaru harus tetap dipertahankan")

            # Brand-new dir exceeding max_bytes is skipped under default min_age_seconds=60.0,
            # and pruned when min_age_seconds=0
            mohede_cli._prune_build_cache(build_dir, max_bytes=100)
            self.assertTrue(new_dir.exists(), "Cache baru (<60 detik) tidak boleh dipangkas saat aktif")
            mohede_cli._prune_build_cache(build_dir, max_bytes=100, min_age_seconds=0)
            self.assertFalse(new_dir.exists(), "Cache harus dipangkas saat min_age_seconds=0")

            # Test concise non-template-dump C++ error summary
            noisy = (
                "Kompilasi C++ gagal:\n"
                "In file included from program.cpp:1:\n"
                "program.cpp:42:10: error: no matching function for call to 'foo(std::variant<std::monostate, long long, double, std::__cxx11::basic_string<char, std::char_traits<char>, std::allocator<char>>>)'\n"
                "note: candidate: void foo(int)\n"
                "note:   no known conversion for argument 1\n"
            )
            summary = mohede_cli._summarize_cpp_error(noisy)
            self.assertNotIn("\n", summary)
            self.assertNotIn("note: candidate", summary)
            self.assertLessEqual(len(summary), 180)

    # 8. Strict typechecker hardening (Python & native CLI parity)
    def test_strict_typechecker_hardening(self):
        with tempfile.TemporaryDirectory() as tmp:
            def check_both(name, src, expect_ok, expected_substr=None):
                prog = Parser(Lexer(src, f"<{name}>").tokenize(), f"<{name}>", src).parse()
                diags = check_program(prog, f"<{name}>", src, strict=True)
                fp = Path(tmp) / f"{name}.mhd"
                fp.write_text(src, encoding="utf-8")
                nat = _run_native_cli("check", "--ketat", "--tanpa-python", str(fp), cwd=tmp)
                nat_out = nat.stderr + nat.stdout
                if expect_ok:
                    self.assertEqual(diags, [], f"Python strict seharusnya lolos ({name}): {diags}")
                    self.assertEqual(nat.returncode, 0, f"Native strict seharusnya lolos ({name}):\n{nat_out}")
                else:
                    self.assertTrue(len(diags) > 0, f"Python strict seharusnya menolak ({name})")
                    self.assertNotEqual(nat.returncode, 0, f"Native strict seharusnya menolak ({name}):\n{nat_out}")
                    if expected_substr:
                        self.assertTrue(
                            any(expected_substr in d.message for d in diags),
                            f"Python pesan error ({name}) tidak memuat {expected_substr!r}: {diags}",
                        )
                        self.assertIn(expected_substr, nat_out, f"Native pesan error ({name}): {nat_out}")

            # (a) Unknown field read on unannotated class instance
            check_both(
                "bad_field",
                "kelas Kucing {\n"
                "    tugas baru(nama: teks) { ini.nama = nama }\n"
                "}\n"
                "buat k = Kucing(\"Mimi\")\n"
                "cetak(k.tidakAda)\n",
                expect_ok=False,
                expected_substr="tidakAda",
            )

            # (b) Unknown method call on unannotated class instance
            check_both(
                "bad_method",
                "kelas Kucing {\n"
                "    tugas baru(nama: teks) { ini.nama = nama }\n"
                "}\n"
                "buat k = Kucing(\"Mimi\")\n"
                "k.tidakAda()\n",
                expect_ok=False,
                expected_substr="tidakAda",
            )

            # (c) Unannotated top-level function return leak into typed target
            check_both(
                "bad_ret_top",
                "tugas ambil() { kembalikan \"halo\" }\n"
                "buat x: bulat = ambil()\n",
                expect_ok=False,
                expected_substr="bulat",
            )

            # (d) Unannotated class method return leak into typed target
            check_both(
                "bad_ret_method",
                "kelas Alat {\n"
                "    tugas label() { kembalikan \"halo\" }\n"
                "}\n"
                "buat a = Alat()\n"
                "buat x: bulat = a.label()\n",
                expect_ok=False,
                expected_substr="bulat",
            )

            # (e) Dynamic external property write `k.ekstra = 1` MUST be allowed (no false positive!)
            check_both(
                "dyn_prop_write",
                "kelas Kucing {\n"
                "    tugas baru(nama: teks) { ini.nama = nama }\n"
                "}\n"
                "buat k = Kucing(\"Mimi\")\n"
                "k.ekstra = 1\n",
                expect_ok=True,
            )

            # (f) `ini.x` assigned inside `cocokkan` arm MUST be collected as class field
            check_both(
                "ini_in_match",
                "kelas Kotak {\n"
                "    tugas baru(mode: bulat) {\n"
                "        cocokkan mode {\n"
                "            pola 1 => { ini.x = 10 }\n"
                "            lainnya => { ini.x = 20 }\n"
                "        }\n"
                "    }\n"
                "}\n"
                "buat kt = Kotak(1)\n"
                "cetak(kt.x)\n",
                expect_ok=True,
            )

            # (g) Mixed-return function using `cocokkan` MUST infer `semua` (no false positive!)
            check_both(
                "mixed_return_match",
                "tugas campur(n: bulat) {\n"
                "    jika n == 0 { kembalikan 1 }\n"
                "    cocokkan n {\n"
                "        pola 1 => { kembalikan \"satu\" }\n"
                "        lainnya => { kembalikan \"lain\" }\n"
                "    }\n"
                "}\n"
                "buat a: bulat = campur(0)\n"
                "buat b: teks = campur(1)\n",
                expect_ok=True,
            )

            # (h) Bitwise operator on non-bulat rejected in both strict checkers
            check_both(
                "bad_bit",
                "buat s: teks = \"abc\"\n"
                "buat z = s & 1\n",
                expect_ok=False,
                expected_substr="bulat",
            )


if __name__ == "__main__":
    unittest.main()

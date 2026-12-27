"""Suite Uji TDD Mohede v3.3.0 — 5 Prioritas Utama + Self-Hosted Mohede.

Menguji:
1. Manajemen memori deterministik (`~ArenaMohede`, `kumpulMemori`/`gc`) & paritas.
2. Generics berbatas (`<T: Sifat>`) & Trait/Interface (`sifat`/`terapkan`) di
   parser, typechecker, interpreter, dan transpiler C++23 native.
3. Backend LLVM IR langsung (`mohede/llvm_backend.py`, `--format llvm`) lintas target.
4. Borrow Checker diperluas (`E013` aliasing/move-while-borrowed, `E014` dangling borrow)
   dan Work-Stealing Thread Pool (`KolamKerjaMohede`) pada `jalankan latar`.
5. Ekosistem: `bindgen` (Python + self-hosted `mohede_mandiri/bindgen.mhd`),
   `mohede_mandiri/verifikasi_paket.mhd`, `paket verifikasi`, dan `paket cari`.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__
from mohede.bindgen import generate_c_bindings
from mohede.inti_checker import check_inti_program
from mohede.inti_compiler import compile_inti_source
from mohede.interpreter import Interpreter
from mohede.lexer import Lexer
from mohede.llvm_backend import emit_llvm_ir
from mohede.parser import Parser
from mohede.transpiler import transpile_program
from mohede.typechecker import check_program


def _parse(src: str, name: str = "<test>"):
    return Parser(Lexer(src, name).tokenize(), name, src).parse()


def _run_interp(src: str):
    import contextlib
    import io
    prog = _parse(src)
    interp = Interpreter()
    env = interp.make_global_env()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        interp.execute(prog, env, "<test>", src)
    return buf.getvalue(), env


class TestV33Prioritas(unittest.TestCase):
    def test_version_340(self):
        self.assertEqual(__version__, "3.4.0")

    # -------------------------------------------------- Prioritas 1 & 4B
    def test_p1_deterministic_arena_and_work_stealing_pool_in_cpp(self):
        src = """
        buat t1 = jalankan latar { kembalikan 21 }
        buat t2 = jalankan latar { kembalikan 21 }
        buat total = (tunggu t1) + (tunggu t2)
        buat g = kumpulMemori()
        cetak(total)
        """
        cpp = transpile_program(_parse(src))
        self.assertIn("~ArenaMohede()", cpp)
        self.assertIn("struct KolamKerjaMohede", cpp)
        self.assertIn("ns_kumpul_memori", cpp)
        self.assertIn("bersihkanRegistryLatar", cpp)

    def test_p1_kumpul_memori_interp(self):
        out, _ = _run_interp("""
        buat n = kumpulMemori()
        cetak(tipe(n))
        """)
        self.assertEqual(out.strip(), "int")

    # -------------------------------------------------- Prioritas 2
    def test_p2_generics_and_traits_interp_and_typecheck(self):
        src = (ROOT / "examples" / "32_generik_sifat.mhd").read_text(encoding="utf-8")
        prog = _parse(src, "32_generik_sifat.mhd")
        diags = check_program(prog, filename="32_generik_sifat.mhd", source=src, strict=True)
        self.assertEqual(diags, [], f"Seharusnya tanpa error tipe: {diags}")
        out, _ = _run_interp(src)
        self.assertIn("[Ringkasan] Kotak(42) | total=100", out)

    def test_p2_trait_missing_method_detected_statically(self):
        src = """
        sifat Bersuara {
            tugas bunyi(): teks
        }
        kelas Batu {
            buat berat: bulat = 5
        }
        terapkan Bersuara untuk Batu {
        }
        """
        prog = _parse(src)
        diags = check_program(prog, strict=True)
        self.assertTrue(
            any("belum mengimplementasikan metode wajib 'bunyi'" in d.message for d in diags),
            f"Harus mendeteksi metode wajib sifat yang hilang, dapat: {diags}",
        )

    def test_p2_trait_transpiles_to_cpp23(self):
        src = """
        sifat Sapaan {
            tugas halo(): teks
            tugas seru(): teks {
                kembalikan ini.halo() + "!"
            }
        }
        kelas Orang {
            buat nama: teks
            tugas buatBaru(n: teks) { ini.nama = n }
        }
        terapkan Sapaan untuk Orang {
            tugas halo(): teks {
                kembalikan "Halo " + ini.nama
            }
        }
        buat o = Orang("Nias")
        cetak(o.seru())
        """
        cpp = transpile_program(_parse(src))
        self.assertIn("Halo ", cpp)

    def test_p2_native_cli_runs_generics_and_traits_via_fallback(self):
        """`bin/mohede.exe` (entry `jalan.kode`) wajib menjalankan contoh 32,
        bukan berhenti dengan Error Sintaks pada `sifat`/`terapkan`/`<T>`."""
        native_exe = ROOT / "bin" / ("mohede.exe" if sys.platform == "win32" else "mohede")
        if not native_exe.is_file():
            self.skipTest("bin/mohede.exe belum dibangun")
        ex32 = ROOT / "examples" / "32_generik_sifat.mhd"
        r = subprocess.run([str(native_exe), str(ex32)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[Ringkasan] Kotak(42) | total=100", r.stdout)

        with tempfile.TemporaryDirectory() as td:
            cases = {
                "generik_fn.mhd": "tugas identitas<T>(x: T): T {\n    kembalikan x\n}\ncetak(identitas(5))\n",
                "generik_kelas.mhd": (
                    "kelas Kotak<T> {\n    buat isi: T\n    tugas baru(n: T) { ini.isi = n }\n}\n"
                    "cetak(Kotak(7).isi)\n"
                ),
            }
            expected = {"generik_fn.mhd": "5", "generik_kelas.mhd": "7"}
            for name, code in cases.items():
                p = Path(td) / name
                p.write_text(code, encoding="utf-8")
                r = subprocess.run([str(native_exe), str(p)], capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", check=False)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}")
                self.assertEqual(r.stdout.strip(), expected[name], name)
                # Mode mandiri: harus menjelaskan butuh mohede.py, bukan Error Sintaks palsu.
                r2 = subprocess.run([str(native_exe), "--tanpa-python", str(p)], capture_output=True,
                                    text=True, encoding="utf-8", errors="replace", check=False)
                self.assertNotIn("Error Sintaks", r2.stderr, name)

            p = Path(td) / "sifat.mhd"
            p.write_text(ex32.read_text(encoding="utf-8"), encoding="utf-8")
            r3 = subprocess.run([str(native_exe), "--tanpa-python", str(p)], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", check=False)
            self.assertNotEqual(r3.returncode, 0)
            self.assertNotIn("Error Sintaks", r3.stderr)
            self.assertIn("--tanpa-python", r3.stderr)

    # -------------------------------------------------- Prioritas 3
    def test_p3_llvm_ir_backend_multi_target(self):
        src = (ROOT / "examples" / "33_borrow_llvm.mhd").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as td:
            for target, triple in [
                ("x86_64-bebas", "x86_64-unknown-none-elf"),
                ("aarch64-bebas", "aarch64-unknown-none-elf"),
                ("wasm32-bebas", "wasm32-unknown-unknown"),
            ]:
                out_ll = Path(td) / f"out_{target}.ll"
                res = compile_inti_source(
                    src, "33_borrow_llvm.mhd", out_ll, fmt="llvm", target=target
                )
                self.assertTrue(res.ok, f"LLVM emit gagal untuk {target}: {res.diagnostics} {res.compiler_stderr}")
                ll_text = out_ll.read_text(encoding="utf-8")
                self.assertIn(f'target triple = "{triple}"', ll_text)
                self.assertIn("%struct.Penyangga = type", ll_text)
                self.assertIn("define i32 @jumlah_rentang(i32 %arg_batas)", ll_text)
                self.assertIn("icmp ult i32", ll_text)

    # -------------------------------------------------- Prioritas 4A
    def test_p4_borrow_checker_e013_aliasing_and_move_while_borrowed(self):
        src_alias = """
        @tataletak(c)
        @milik
        struktur BerkasInti {
            fd: i32,
        }
        tugas uji(): i32 {
            buat b: BerkasInti = BerkasInti { fd: 3i32 }
            buat r1: *tetap BerkasInti = &b
            buat r2: *BerkasInti = &b
            kembalikan 0i32
        }
        """
        diags, _ = check_inti_program(_parse(src_alias))
        codes = {d.code for d in diags}
        self.assertIn("E013", codes, f"Konflik pinjaman ubah & baca harus memicu E013, dapat: {diags}")

        src_move_borrowed = """
        @tataletak(c)
        @milik
        struktur BerkasInti {
            fd: i32,
        }
        tugas uji(): i32 {
            buat b: BerkasInti = BerkasInti { fd: 3i32 }
            buat r1: *tetap BerkasInti = &b
            buat b2: BerkasInti = pindah b
            kembalikan b2.fd
        }
        """
        diags2, _ = check_inti_program(_parse(src_move_borrowed))
        codes2 = {d.code for d in diags2}
        self.assertIn("E013", codes2, f"Move saat dipinjam harus memicu E013, dapat: {diags2}")

    def test_p4_borrow_checker_e014_dangling_scope_borrow(self):
        src = """
        tugas uji(): i32 {
            buat p: *i32 = 0usize as *i32
            {
                buat lokal: i32 = 99i32
                p = &lokal
            }
            kembalikan 0i32
        }
        """
        diags, _ = check_inti_program(_parse(src))
        codes = {d.code for d in diags}
        self.assertIn("E014", codes, f"Dangling borrow lintas-blok harus memicu E014, dapat: {diags}")

    # -------------------------------------------------- Prioritas 5 + Self-Hosted
    def test_p5_bindgen_python_and_self_hosted_mhd(self):
        header = """
        typedef struct {
            uint32_t lebar;
            const uint8_t* data;
        } BufferC;
        int32_t proses_buffer(const BufferC* buf, size_t n);
        """
        mhd = generate_c_bindings(header, "uji.h")
        self.assertIn("@tataletak(c)", mhd)
        self.assertIn("struktur BufferC {", mhd)
        self.assertIn("lebar: u32,", mhd)
        self.assertIn('eksternal "C" {', mhd)
        self.assertIn("tugas proses_buffer(buf: *tetap BufferC, n: usize): i32", mhd)

        # Pastikan hasil bindgen lulus checker profil inti!
        diags, _ = check_inti_program(_parse(mhd, "uji_binding.mhd"))
        errors = [d for d in diags if d.severity == 1]
        self.assertEqual(errors, [], f"Binding hasil bindgen harus valid di profil inti: {errors}")

        # Uji self-hosted mohede_mandiri/bindgen.mhd & verifikasi_paket.mhd via CLI native!
        native_exe = ROOT / "bin" / ("mohede.exe" if sys.platform == "win32" else "mohede")
        if native_exe.is_file():
            r1 = subprocess.run(
                [str(native_exe), "--tanpa-python", str(ROOT / "mohede_mandiri" / "bindgen.mhd")],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertIn("struktur KanvasC", r1.stdout)
            self.assertIn("tugas hitung_crc32", r1.stdout)

            r2 = subprocess.run(
                [str(native_exe), "--tanpa-python", str(ROOT / "mohede_mandiri" / "verifikasi_paket.mhd")],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("VERIFIKASI_MANDIRI_OK", r2.stdout)

    def test_p5_paket_verifikasi_and_cari(self):
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proyek"
            lib = Path(td) / "libmat"
            proj.mkdir()
            lib.mkdir()
            (lib / "mohede.toml").write_text(
                '[proyek]\nnama = "libmat"\nversi = "1.2.0"\nentry = "utama.mhd"\n',
                encoding="utf-8",
            )
            (lib / "utama.mhd").write_text("tugas tambah(a, b) { kembalikan a + b }\n", encoding="utf-8")

            # Pasang & verifikasi lockfile
            r_inst = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "paket", "pasang", str(lib), "--ke", str(proj)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_inst.returncode, 0, r_inst.stderr)

            r_ver = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "paket", "verifikasi", "--ke", str(proj)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_ver.returncode, 0, r_ver.stderr)
            self.assertIn("1 valid, 0 gagal", r_ver.stdout)

            # Uji pencarian indeks registry JSON
            reg_file = proj / "mohede_registry.json"
            reg_file.write_text(
                json.dumps({
                    "paket": [
                        {"nama": "kripto_cepat", "versi": "1.0.0", "deskripsi": "Hash SHA-256 native"},
                        {"nama": "jaringan_http", "versi": "2.1.0", "deskripsi": "Klien HTTP asinkron"},
                    ]
                }),
                encoding="utf-8",
            )
            r_cari = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "paket", "cari", "kripto", "--ke", str(proj)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_cari.returncode, 0, r_cari.stderr)
            self.assertIn("kripto_cepat v1.0.0", r_cari.stdout)


if __name__ == "__main__":
    unittest.main()

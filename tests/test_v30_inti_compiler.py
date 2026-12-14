"""Pengujian TDD Task 4 Mohede v3.0.0 — Freestanding Bare-Metal Compiler & CLI Integration.

Mencakup:
1. Kemurnian header C++23 freestanding (nol STL/libc/new/delete/throw/try, static_assert layout).
2. Kompilasi `.o` bare-metal: `nm -u` == 0, `objdump` == 0 SSE/XMM, 0 exception/RTTI, seksi `.multiboot2`.
3. Format keluaran `pustaka` (`.a` via `ar`) dan `biner` (flat `.bin` via `objcopy` / `ld`).
4. Mode keamanan `--aman` (trap runtime pada luapan aritmetika & indeks irisan di luar batas)
   vs `--cepat` (nol overhead, kode mesin langsung).
5. Integrasi CLI (`check --profil inti --dump-ir --laporan-stack`, `build --profil inti`),
   penolakan bersih konstruksi `profil inti` di interpreter Python (nol fallback diam-diam),
   serta verifikasi langsung `mohede bench --sistem`.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.errors import MohedeError              # noqa: E402
from mohede.inti_checker import check_inti_program  # noqa: E402
from mohede.inti_compiler import (                  # noqa: E402
    CompileResult,
    PurityReport,
    compile_inti_source,
    emit_freestanding_cpp,
    verify_object_purity,
)
from mohede.interpreter import Interpreter         # noqa: E402
from mohede.lexer import Lexer                     # noqa: E402
from mohede.parser import Parser                   # noqa: E402


def _run_py_cli(*args, cwd=None, timeout=180):
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


KERNEL_SAMPLE = """\
@padat
struktur KepalaMB2 {
    sihir: u32,
    arsitektur: u32,
    panjang: u32,
    cek_jumlah: u32,
}

struktur EntriPTE {
    hadir: u64 : 1,
    tulis: u64 : 1,
    pengguna: u64 : 1,
    bendera: u64 : 9,
    alamat: u64 : 40,
    cadangan: u64 : 11,
    tanpa_eksekusi: u64 : 1,
}

@bagian(".multiboot2")
@sejajar(8)
@ekspor
statis tetap KEPALA_MB2: KepalaMB2 = KepalaMB2 {
    sihir: 0xE85250D6u32,
    arsitektur: 0u32,
    panjang: 16u32,
    cek_jumlah: 0u32 -% (0xE85250D6u32 +% 16u32),
}

enum GalatInti {
    Habis = 1,
    Batal = 2,
}

enum PesanInti {
    Kosong,
    Kode(u32),
    Data { x: u32, y: u32 },
}

pastikan_kompilasi(ukuran(KepalaMB2) == 16, "MB2 harus 16 byte")
pastikan_kompilasi(ukuran(EntriPTE) == 8, "PTE harus 8 byte")

ekspor tugas tulis_vga(buf: *volatil u16, idx: usize, ch: u8, warna: u8): kosong {
    bahaya {
        buat sel: u16 = ((warna sebagai u16) << 8) | (ch sebagai u16)
        tulis_volatil(buf + idx, sel)
    }
}

ekspor tugas baca_tulis_atomik(slot: *u64, delta: u64): u64 {
    buat lama: u64 = atomik_tambah(slot, delta, santai)
    buat kini: u64 = atomik_muat(slot, ambil)
    atomik_simpan(slot, kini, lepas)
    pagar_memori(urut)
    cpu_jeda()
    kembalikan lama +% kini
}

ekspor tugas uji_memori_dan_irisan(dst: *u8, src: *tetap u8, n: usize): u8 {
    bahaya {
        salin_memori(dst, src, n)
        isi_memori(dst, 0x5Au8, 1)
        buat ir: &[u8] = buat_irisan(dst, n)
        jika ir.panjang > 0 {
            kembalikan ir[0]
        }
        kembalikan 0u8
    }
}

ekspor tugas uji_hasil_dan_tunda(ok_flag: logika, log: *u32): Hasil<u32, GalatInti> {
    buat pos: usize = 0
    {
        tunda { bahaya { log[pos] = 1u32; pos += 1 } }
        tunda { bahaya { log[pos] = 2u32; pos += 1 } }
    }
    jika ok_flag {
        kembalikan Hasil::Ok(pos sebagai u32)
    }
    kembalikan Hasil::Galat(GalatInti::Habis)
}

ekspor tugas ekstrak_pesan(p: PesanInti): u32 {
    kembalikan cocokkan p {
        pola PesanInti::Kosong => 0u32
        pola PesanInti::Kode(k) => k
        pola PesanInti::Data { x, y } => x +% y
    }
}

ekspor tugas kirim_serial(port: u16, b: u8): kosong {
    bahaya {
        rakitan {
            "outb %0, %1"
            masukan("a"(b), "Nd"(port))
            rusak("memory")
        }
    }
}

@panik
tugas tangani_panik(pesan: &tetap [u8]): tak_kembali {
    selama benar {
        bahaya { cpu_henti() }
    }
}

@masuk
tugas _start(): tak_kembali {
    selama benar {
        bahaya {
            interupsi_mati()
            cpu_henti()
        }
    }
}
"""


class TestV30IntiCompiler(unittest.TestCase):
    # ------------------------------------------------------------ 1. Freestanding C++ Purity
    def test_emit_freestanding_headers_only(self):
        prog = Parser(Lexer(KERNEL_SAMPLE, "kernel.mhd").tokenize(), "kernel.mhd", KERNEL_SAMPLE).parse()
        diags, ir_mod = check_inti_program(prog, filename="kernel.mhd", source=KERNEL_SAMPLE)
        self.assertEqual(diags, [], f"Checker error: {diags}")
        self.assertIsNotNone(ir_mod)

        cpp = emit_freestanding_cpp(ir_mod, safety_mode="aman", host_test=False)

        # Wajib hanya header freestanding C
        self.assertIn("#include <stdint.h>", cpp)
        self.assertIn("#include <stddef.h>", cpp)
        self.assertIn("#include <stdbool.h>", cpp)

        # Terlarang keras: header hosted/STL/OS/libc & heap/exception
        for forbidden in (
            "<iostream>", "<vector>", "<string>", "<memory>", "<stdexcept>",
            "<windows.h>", "<cstdio>", "<cstdlib>", "<cmath>", "<thread>",
            "throw ", "try {", "catch (", " new ", " delete ",
        ):
            self.assertNotIn(forbidden, cpp, f"Ditemukan konstruk hosted terlarang: {forbidden!r}")

        # Wajib ada static_assert layout untuk setiap struktur & enum
        self.assertIn("static_assert(sizeof(KepalaMB2) == 16", cpp)
        self.assertIn("static_assert(sizeof(EntriPTE) == 8", cpp)
        self.assertIn("static_assert(offsetof(KepalaMB2, cek_jumlah) == 12", cpp)
        self.assertIn("static_assert(sizeof(PesanInti) ==", cpp)
        self.assertIn('.multiboot2', cpp)

    # ------------------------------------------------------------ 2. Pure Freestanding Object
    def test_compile_object_zero_undefined_symbols(self):
        with tempfile.TemporaryDirectory() as tmp:
            obj_path = Path(tmp) / "kernel.o"
            res = compile_inti_source(
                KERNEL_SAMPLE,
                filename="kernel.mhd",
                output_path=obj_path,
                fmt="objek",
                target="x86_64-bebas",
                safety_mode="aman",
            )
            self.assertIsInstance(res, CompileResult)
            self.assertTrue(res.ok, f"Kompilasi gagal: {res.diagnostics} {res.compiler_stderr}")
            self.assertTrue(obj_path.is_file())
            self.assertGreater(obj_path.stat().st_size, 0)
            self.assertNotIn("-march=native", res.command)
            self.assertIn("-ffreestanding", res.command)
            self.assertIn("-fno-exceptions", res.command)
            self.assertIn("-fno-rtti", res.command)
            self.assertIn("-mno-red-zone", res.command)
            self.assertIn("-mgeneral-regs-only", res.command)

            purity = verify_object_purity(obj_path)
            self.assertIsInstance(purity, PurityReport)
            self.assertEqual(purity.undefined_symbols, [], f"Undefined symbols: {purity.undefined_symbols}")
            self.assertEqual(purity.sse_instructions, [], f"SSE/XMM instructions: {purity.sse_instructions}")
            self.assertEqual(purity.exception_rtti_symbols, [], f"Exception/RTTI symbols: {purity.exception_rtti_symbols}")
            self.assertTrue(purity.is_pure)
            self.assertTrue(
                any(".multiboot2" in sec for sec in purity.sections),
                f"Seksi .multiboot2 tidak ditemukan dalam {purity.sections}",
            )
            # Zero compiler warnings under -Wall -Wextra
            self.assertEqual(res.compiler_stderr.strip(), "", f"Peringatan compiler: {res.compiler_stderr}")

    # ------------------------------------------------------------ 3. Archive (.a) & Flat Binary (.bin)
    def test_compile_static_library_and_flat_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            a_path = Path(tmp) / "libkernel.a"
            res_a = compile_inti_source(
                KERNEL_SAMPLE,
                filename="kernel.mhd",
                output_path=a_path,
                fmt="pustaka",
                target="x86_64-bebas",
                safety_mode="cepat",
            )
            self.assertTrue(res_a.ok, f"Pustaka gagal: {res_a.compiler_stderr}")
            self.assertTrue(a_path.is_file())
            self.assertTrue(a_path.read_bytes().startswith(b"!<arch>\n"))

            bin_path = Path(tmp) / "kernel.bin"
            res_bin = compile_inti_source(
                KERNEL_SAMPLE,
                filename="kernel.mhd",
                output_path=bin_path,
                fmt="biner",
                target="x86_64-bebas",
                safety_mode="kecil",
            )
            self.assertTrue(res_bin.ok, f"Biner gagal: {res_bin.compiler_stderr}")
            self.assertTrue(bin_path.is_file())
            self.assertGreater(bin_path.stat().st_size, 0)

    # ------------------------------------------------------------ 4. Safety Modes (--aman vs --cepat)
    def test_safety_modes_aman_vs_cepat(self):
        overflow_code = """\
tugas utama(): i32 {
    buat a: u8 = 250u8
    buat b: u8 = 20u8
    buat c: u8 = a + b
    kembalikan c sebagai i32
}
"""
        oob_code = """\
tugas akses(ir: &tetap [u8], idx: usize): u8 {
    kembalikan ir[idx]
}
tugas utama(): i32 {
    buat buf: [u8; 4] = [10u8, 20u8, 30u8, 40u8]
    buat ir: &tetap [u8] = buf[0..4]
    buat idx: usize = 7usize
    kembalikan akses(ir, idx) sebagai i32
}
"""
        safe_code = """\
tugas utama(): i32 {
    buat a: u8 = 250u8
    buat b: u8 = 20u8
    buat c: u8 = a +% b
    kembalikan c sebagai i32
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            # 4a. --aman traps on u8 overflow (non-zero crash/trap exit)
            ov_aman = Path(tmp) / "ov_aman.exe"
            r1 = compile_inti_source(
                overflow_code, "ov.mhd", ov_aman,
                fmt="eksekusi", target="host", safety_mode="aman", host_test=True,
            )
            self.assertTrue(r1.ok, r1.compiler_stderr)
            p1 = subprocess.run([str(ov_aman)], capture_output=True, timeout=15)
            self.assertNotEqual(p1.returncode, 0, "--aman harus menjebak luapan u8!")

            # 4b. --aman traps on slice out-of-bounds
            oob_aman = Path(tmp) / "oob_aman.exe"
            r2 = compile_inti_source(
                oob_code, "oob.mhd", oob_aman,
                fmt="eksekusi", target="host", safety_mode="aman", host_test=True,
            )
            self.assertTrue(r2.ok, r2.compiler_stderr)
            p2 = subprocess.run([str(oob_aman)], capture_output=True, timeout=15)
            self.assertNotEqual(p2.returncode, 0, "--aman harus menjebak indeks irisan di luar batas!")

            # 4c. --cepat compiles without trap overhead (wrapping 250+20 = 14 mod 256)
            ov_cepat = Path(tmp) / "ov_cepat.exe"
            r3 = compile_inti_source(
                overflow_code, "ov.mhd", ov_cepat,
                fmt="eksekusi", target="host", safety_mode="cepat", host_test=True,
            )
            self.assertTrue(r3.ok, r3.compiler_stderr)
            p3 = subprocess.run([str(ov_cepat)], capture_output=True, timeout=15)
            self.assertEqual(p3.returncode, 14, f"--cepat diharapkan 14, dapat {p3.returncode}")

            # 4d. Wrapping +% succeeds cleanly even in --aman mode!
            wrap_aman = Path(tmp) / "wrap_aman.exe"
            r4 = compile_inti_source(
                safe_code, "wrap.mhd", wrap_aman,
                fmt="eksekusi", target="host", safety_mode="aman", host_test=True,
            )
            self.assertTrue(r4.ok, r4.compiler_stderr)
            p4 = subprocess.run([str(wrap_aman)], capture_output=True, timeout=15)
            self.assertEqual(p4.returncode, 14)

    # ------------------------------------------------------------ 5. CLI & Interpreter Rejection
    def test_cli_profil_inti_and_interpreter_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "mini_inti.mhd"
            src.write_text(KERNEL_SAMPLE, encoding="utf-8")
            obj = Path(tmp) / "mini_inti.o"

            # 5a. CLI check --profil inti --dump-ir --laporan-stack
            ck = _run_py_cli("check", str(src), "--profil", "inti", "--dump-ir", "--laporan-stack")
            self.assertEqual(ck.returncode, 0, f"check gagal:\n{ck.stderr}")
            self.assertIn("KepalaMB2", ck.stdout)
            self.assertIn("Laporan Stack", ck.stdout)
            self.assertIn("OK:", ck.stdout)

            # 5b. CLI build --profil inti --format objek
            bd = _run_py_cli("build", str(src), "--profil", "inti", "--format", "objek", "-o", str(obj))
            self.assertEqual(bd.returncode, 0, f"build gagal:\n{bd.stderr}")
            self.assertTrue(obj.is_file())
            purity = verify_object_purity(obj)
            self.assertTrue(purity.is_pure, f"Objek tidak murni: {purity}")

            # 5c. CLI check --profil inti rejects invalid code cleanly (exit 1, Indonesian E003)
            bad_src = Path(tmp) / "bad_inti.mhd"
            bad_src.write_text("tugas f(p: *u64): u64 { kembalikan *p }\n", encoding="utf-8")
            ck_bad = _run_py_cli("check", str(bad_src), "--profil", "inti")
            self.assertNotEqual(ck_bad.returncode, 0)
            self.assertIn("E003", ck_bad.stderr)

            # 5d. Interpreter MUST reject profil inti constructs cleanly (NO silent fallback!)
            interp_run = _run_py_cli("run", "--interpret", str(src))
            self.assertNotEqual(interp_run.returncode, 0)
            self.assertIn("profil inti", (interp_run.stderr + interp_run.stdout).lower())

            # Direct Interpreter API check on individual inti-only nodes
            for label, snippet in (
                ("struktur", "struktur A { x: u64 }\n"),
                ("gabungan", "gabungan U { a: u64, b: u32 }\n"),
                ("enum", "enum E { A, B }\n"),
                ("eksternal", 'eksternal "C" { tugas f(): kosong }\n'),
                ("statis", "statis X: u64 = 1\n"),
                ("bahaya", "bahaya { buat x = 1 }\n"),
                ("tunda", "tunda { buat x = 1 }\n"),
                ("rakitan", 'rakitan { "nop" }\n'),
                ("pastikan_kompilasi", "pastikan_kompilasi(benar)\n"),
                ("sebagai", "buat x = 1 sebagai u64\n"),
                ("addr_of", "buat a = 1\nbuat p = &a\n"),
                ("array_repeat", "buat z = [0; 4]\n"),
            ):
                with self.subTest(interp_reject=label):
                    with self.assertRaises(MohedeError) as ctx:
                        Interpreter().run_source(snippet, f"<{label}>")
                    self.assertIn("profil inti", ctx.exception.message.lower())

    # ------------------------------------------------------------ 6. Complex Control Flow & Codegen Edge Cases
    def test_complex_match_early_return_loops_union_opsi(self):
        code = """\
gabungan Kata32 {
    penuh: u32,
    byte: [u8; 4],
}

enum ErrKecil {
    Gagal = 7,
}

tugas mungkin_gagal(ok_flag: logika): Hasil<u32, ErrKecil> {
    jika ok_flag {
        kembalikan Hasil::Ok(15u32)
    }
    kembalikan Hasil::Galat(ErrKecil::Gagal)
}

tugas ambil_opsional(ada_flag: logika): u32? {
    jika ada_flag {
        kembalikan Opsi::Ada(10u32)
    }
    kembalikan Opsi::Kosong
}

tugas uji_kompleks(flag: logika): i32 {
    // Early return di dalam let-match
    buat nilai: u32 = cocokkan mungkin_gagal(flag) {
        pola Hasil::Ok(v) => v
        pola Hasil::Galat(e) => {
            kembalikan e sebagai i32
        }
    }
    // Nested match dengan tipe u64 di dalam fungsi bertipe i32
    buat bonus: u64 = 1u64 + cocokkan flag {
        pola benar => 5u64
        pola salah => 0u64
    }
    // Opsi: == kosong & ??
    buat op1: u32? = ambil_opsional(salah)
    buat op2: u32? = ambil_opsional(benar)
    buat o_val: u32 = (op1 == kosong) ? (op2 ?? 0u32) : 99u32

    // Union
    buat k: Kata32 = Kata32 { penuh: 0x01020304u32 }
    buat b0: u32 = k.byte[0] sebagai u32

    // hitung ... sampai ... + ulangi
    buat acc: u32 = 0u32
    hitung i dari 1u32 sampai 4u32 {
        acc += i
    }
    ulangi 3 kali {
        acc += 1u32
    }
    // nilai(15) + bonus(6) + o_val(10) + b0(4) + acc(10 + 3 = 13) = 48
    kembalikan (nilai + (bonus sebagai u32) + o_val + b0 + acc) sebagai i32
}

tugas utama(): i32 {
    buat r_ok: i32 = uji_kompleks(benar)
    buat r_err: i32 = uji_kompleks(salah)
    jika r_ok == 48 && r_err == 7 {
        kembalikan 0
    }
    kembalikan 1
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("kompleks.exe" if os.name == "nt" else "kompleks")
            res = compile_inti_source(
                code, "kompleks.mhd", exe,
                fmt="eksekusi", target="host", safety_mode="aman", host_test=True,
            )
            self.assertTrue(res.ok, f"Kompilasi kompleks gagal: {res.diagnostics} {res.compiler_stderr}")
            self.assertEqual(res.compiler_stderr, "", f"Peringatan compiler: {res.compiler_stderr}")
            run = subprocess.run([str(exe)], capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, f"Hasil kompleks salah: rc={run.returncode}")

    # ------------------------------------------------------------ 7. bench --sistem live verification
    def test_bench_sistem_cli(self):
        res = _run_py_cli("bench", "--sistem", "--cepat", timeout=240)
        self.assertEqual(res.returncode, 0, f"bench --sistem gagal:\n{res.stdout}\n{res.stderr}")
        self.assertIn("Mohede", res.stdout)
        self.assertIn("profil inti", res.stdout.lower())
        self.assertIn("C (gcc", res.stdout)
        self.assertIn("C++ (g++", res.stdout)
        self.assertIn("0x", res.stdout.lower())


if __name__ == "__main__":
    unittest.main()

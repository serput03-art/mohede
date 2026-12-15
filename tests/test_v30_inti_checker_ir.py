"""Pengujian TDD Task 3 Mohede v3.0.0 — Strict Systems Static Analyzer (E001-E012) & Typed IR.

Mencakup:
1. E001: Penolakan fitur dinamis/hosted pada `profil inti`.
2. E002: Ketidakcocokan tipe, konversi menyempit/tanda implisit, koersi literal, jalur kembalian.
3. E003: Gerbang `bahaya { ... }` (pointer mentah, cast int->ptr/ptr->ptr, aritmetika ptr,
         `rakitan`, volatil MMIO, port I/O, CPU halt/irq, memori mentah, `buat_irisan`, FFI)
         serta operasi aman (atomik, `cpu_jeda`, `ukuran`/`sejajar`/`geser`, `panik`).
4. E004: Inisialisasi pasti (definite initialization) lintas cabang `jika`/`selainnya` & `rakitan keluaran`.
5. E005: Kepemilikan `@milik` & `pindah` (use-after-move, pemindahan dalam loop, re-inisialisasi).
6. E006: Kebocoran referensi stack (`kembalikan &lokal`, alias pointer, irisan stack) vs `statis`/parameter.
7. E007: Kelengkapan `cocokkan` pada `enum` (unit & tagged union), `Opsi<T>`/`T?`, `Hasil<T, E>`, dan guard.
8. E008: Layout ABI C/x86-64 eksak (GDT 8B, IDT 16B, TabelHalaman 4096B, bitfield, `@padat`, `@sejajar`,
         `gabungan`, tagged union, irisan, `Opsi`, `Hasil`) & `pastikan_kompilasi`.
9. E009: Pelanggaran imutabilitas (`tetap`, `statis tetap`, `*tetap T`, `&tetap [T]`, `.panjang`).
10. E010: Simbol/tipe/bidang/varian tak dikenal, `StructInitExpr` kurang/duplikat, siklus tipe by-value.
11. E011: Ketidakcocokan aritas panggilan & spesifikasi lebar bitfield ilegal.
12. E012: Indeks/irisan array statis di luar batas, atribut tidak valid, tanda tangan `@masuk`/`@panik`.
13. Kompilasi bersyarat `@jika(arsitektur == "...")`.
14. Pengumpulan multi-galat dalam satu lintasan & format diagnostik Bahasa Indonesia.
15. `format_ir()` (`--dump-ir`), `format_stack_report()` (`--laporan-stack` + deteksi rekursi), `expr_types`.
16. Modul OS realistis (Multiboot2, GDT/IDT/PTE, bump allocator `Hasil`, spinlock atomik, `tunda`, `rakitan`).
17. Verifikasi penutupan celah `typechecker.py` mode `--ketat`.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import ast_nodes as ast                 # noqa: E402
from mohede.inti_checker import (                   # noqa: E402
    IntiDiagnostic,
    check_inti_program,
)
from mohede.ir import (                             # noqa: E402
    IREnum,
    IREnumVariant,
    IRExternFn,
    IRField,
    IRFunction,
    IRLocal,
    IRModule,
    IRStatic,
    IRStruct,
    IRUnion,
    LayoutEngine,
    compute_struct_layout,
    eval_const_expr,
    format_ir,
    format_stack_report,
)
from mohede.lexer import Lexer                      # noqa: E402
from mohede.parser import Parser                    # noqa: E402
from mohede.typechecker import check_program        # noqa: E402


def _parse(code: str, filename: str = "<uji-inti>") -> ast.Program:
    tokens = Lexer(code, filename).tokenize()
    return Parser(tokens, filename, code).parse()


def _check(code: str, filename: str = "<uji-inti>", target_arch: str = "x86_64"):
    prog = _parse(code, filename)
    return check_inti_program(prog, filename=filename, source=code, target_arch=target_arch)


def _codes(diags):
    return [d.code for d in diags]


class TestV30IntiCheckerAndIR(unittest.TestCase):
    # ------------------------------------------------------------ 1. E001
    def test_reject_dynamic_features_E001(self):
        cases = [
            ("kelas", "kelas Hewan { buat nama: teks = \"a\" }\n"),
            ("coba_tangkap", "tugas f(): kosong { coba { buat a: u64 = 1 } tangkap e { buat b: u64 = 2 } }\n"),
            ("klien", "tugas f(): kosong { klien { buat x = 1 } }\n"),
            ("tampilan", "tampilan Kartu() { buat a = 1 }\n"),
            ("komponen", "komponen App { buat x = 1 }\n"),
            ("modul", "modul Util { tugas f(): kosong {} }\n"),
            ("reaktif", "tugas f(): kosong { reaktif x: u64 = 1 }\n"),
            ("kekal", "tugas f(): kosong { kekal x: u64 = 1 }\n"),
            ("jalankan_latar", "tugas f(): kosong { jalankan latar { buat a: u64 = 1 } }\n"),
            ("asinkron", "asinkron tugas f(): u64 { kembalikan 1 }\n"),
            ("izin", "izin(murni) tugas f(): u64 { kembalikan 1 }\n"),
            ("semua_type", "tugas f(x: semua): u64 { kembalikan 1 }\n"),
            ("untyped_param", "tugas f(x): u64 { kembalikan 1 }\n"),
            ("unannotated_uninit", "tugas f(): kosong { buat x }\n"),
            ("unannotated_kosong", "tugas f(): kosong { buat x = kosong }\n"),
            ("stdlib_layanan", "tugas f(): kosong { buat s = Layanan }\n"),
            ("stdlib_basisdata", "tugas f(): kosong { buat db = BasisData }\n"),
            ("stdlib_berkas", "tugas f(): kosong { buat b = Berkas }\n"),
            ("stdlib_akal", "tugas f(): kosong { buat a = Akal }\n"),
            ("stdlib_jendela", "tugas f(): kosong { buat j = Jendela }\n"),
            ("string_interp", "tugas f(x: u64): kosong { buat s = \"nilai=${x}\" }\n"),
            ("dynamic_list", "tugas f(): kosong { buat d = [1, 2, 3] }\n"),
            ("dynamic_map", "tugas f(): kosong { buat m = { a: 1 } }\n"),
        ]
        for label, code in cases:
            with self.subTest(case=label):
                diags, ir_mod = _check(code, f"<{label}>")
                self.assertIn("E001", _codes(diags), f"{label} gagal: {diags}")
                self.assertIsNone(ir_mod)

    # ------------------------------------------------------------ 2. E002
    def test_reject_narrowing_and_type_mismatch_E002(self):
        # Narrowing u64 -> u8 rejected
        diags, ir_mod = _check(
            "tugas f(x: u64): u8 {\n"
            "    buat b: u8 = x\n"
            "    kembalikan b\n"
            "}\n"
        )
        self.assertIn("E002", _codes(diags))
        self.assertIsNone(ir_mod)

        # Sign mismatch i64 -> u64 and u32 -> i32 rejected
        diags_sign, _ = _check(
            "tugas f(a: i64, b: u32): kosong {\n"
            "    buat x: u64 = a\n"
            "    buat y: i32 = b\n"
            "}\n"
        )
        self.assertGreaterEqual(_codes(diags_sign).count("E002"), 2)

        # Out-of-range untyped literal for u8 rejected
        diags_rng, _ = _check(
            "tugas f(): kosong {\n"
            "    buat a: u8 = 300\n"
            "    buat b: u8 = -1\n"
            "}\n"
        )
        self.assertGreaterEqual(_codes(diags_rng).count("E002"), 2)

        # Missing return path & wrong return type
        diags_ret, _ = _check(
            "tugas f(c: logika): u64 {\n"
            "    jika c { kembalikan 1 }\n"
            "}\n"
            "tugas g(): u8 {\n"
            "    buat x: u32 = 10\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertGreaterEqual(_codes(diags_ret).count("E002"), 2)

        # Non-bool condition in jika
        diags_cond, _ = _check(
            "tugas f(x: u64): kosong {\n"
            "    jika x { kembalikan }\n"
            "}\n"
        )
        self.assertIn("E002", _codes(diags_cond))

        # tak_kembali returning a value rejected
        diags_nr, _ = _check(
            "tugas halt(): tak_kembali {\n"
            "    kembalikan\n"
            "}\n"
        )
        self.assertIn("E002", _codes(diags_nr))

        # Positive: explicit cast `sebagai`, smooth untyped literal coercion, valid return paths
        diags_ok, ir_ok = _check(
            "tugas f(x: u64, c: logika): u8 {\n"
            "    buat a: u8 = 42\n"
            "    buat p: u64 = 0xB8000\n"
            "    buat n: i8 = -128\n"
            "    buat b: u8 = (x + p) sebagai u8\n"
            "    jika c {\n"
            "        kembalikan a +% b\n"
            "    } selainnya {\n"
            "        kembalikan n sebagai u8\n"
            "    }\n"
            "}\n"
            "tugas abadi(): tak_kembali {\n"
            "    selama benar {\n"
            "        cpu_jeda()\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(diags_ok, [])
        self.assertIsInstance(ir_ok, IRModule)

    # ------------------------------------------------------------ 3. E003
    def test_bahaya_gate_E003(self):
        unsafe_snippets = [
            ("deref_read", "tugas f(p: *u64): u64 { kembalikan *p }\n"),
            ("deref_write", "tugas f(p: *u64): kosong { *p = 1 }\n"),
            ("int_to_ptr", "tugas f(): *volatil u16 { kembalikan 0xB8000 sebagai *volatil u16 }\n"),
            ("ptr_to_ptr_change", "tugas f(p: *u8): *u32 { kembalikan p sebagai *u32 }\n"),
            ("ptr_arith_add", "tugas f(p: *u8): *u8 { kembalikan p + 4 }\n"),
            ("ptr_arith_sub", "tugas f(p: *u8): *u8 { kembalikan p - 1 }\n"),
            ("rakitan", "tugas f(): kosong { rakitan { \"nop\" } }\n"),
            ("baca_volatil", "tugas f(p: *volatil u16): u16 { kembalikan baca_volatil(p) }\n"),
            ("tulis_volatil", "tugas f(p: *volatil u16): kosong { tulis_volatil(p, 1) }\n"),
            ("port_baca_u8", "tugas f(): u8 { kembalikan port_baca_u8(0x3F8) }\n"),
            ("port_tulis_u8", "tugas f(): kosong { port_tulis_u8(0x3F8, 65) }\n"),
            ("port_baca_u16", "tugas f(): u16 { kembalikan port_baca_u16(0x1F0) }\n"),
            ("port_tulis_u16", "tugas f(): kosong { port_tulis_u16(0x1F0, 1) }\n"),
            ("cpu_henti", "tugas f(): kosong { cpu_henti() }\n"),
            ("interupsi_mati", "tugas f(): kosong { interupsi_mati() }\n"),
            ("interupsi_hidup", "tugas f(): kosong { interupsi_hidup() }\n"),
            ("salin_memori", "tugas f(d: *u8, s: *tetap u8): *u8 { kembalikan salin_memori(d, s, 8) }\n"),
            ("isi_memori", "tugas f(d: *u8): *u8 { kembalikan isi_memori(d, 0, 8) }\n"),
            ("geser_memori", "tugas f(d: *u8, s: *tetap u8): *u8 { kembalikan geser_memori(d, s, 8) }\n"),
            ("banding_memori", "tugas f(a: *tetap u8, b: *tetap u8): i32 { kembalikan banding_memori(a, b, 8) }\n"),
            ("buat_irisan", "tugas f(p: *u8): &[u8] { kembalikan buat_irisan(p, 16) }\n"),
            ("extern_call", "eksternal \"C\" { tugas kput(c: u8): kosong }\ntugas f(): kosong { kput(65) }\n"),
        ]
        for label, code in unsafe_snippets:
            with self.subTest(unsafe_op=label):
                diags, ir_mod = _check(code, f"<{label}>")
                self.assertIn("E003", _codes(diags), f"{label}: {diags}")
                e003 = [d for d in diags if d.code == "E003"][0]
                self.assertIn("bahaya", e003.hint.lower())
                self.assertIsNone(ir_mod)

        # Positive: ALL unsafe ops accepted inside `bahaya { ... }`, plus safe atomics & cpu_jeda outside
        safe_and_wrapped = (
            "eksternal \"C\" {\n"
            "    tugas kput(c: u8): kosong\n"
            "}\n"
            "tugas semua_sah(p: *u8, s: *tetap u8, atm: *u64): u64 {\n"
            "    buat v0: u64 = atomik_muat(atm, ambil)\n"
            "    atomik_simpan(atm, v0 + 1, lepas)\n"
            "    buat lama: u64 = atomik_tambah(atm, 2, santai)\n"
            "    buat kur: u64 = atomik_kurang(atm, 1, santai)\n"
            "    buat tuk: u64 = atomik_tukar(atm, 5, ambil_lepas)\n"
            "    buat harap: u64 = 5\n"
            "    buat ok: logika = atomik_banding_tukar(atm, &harap, 6, urut, santai)\n"
            "    pagar_memori(urut)\n"
            "    cpu_jeda()\n"
            "    buat acc: u64 = lama + kur + tuk\n"
            "    bahaya {\n"
            "        buat vga: *volatil u16 = 0xB8000 sebagai *volatil u16\n"
            "        tulis_volatil(vga, 0x0F41)\n"
            "        buat ch: u16 = baca_volatil(vga)\n"
            "        buat p32: *u32 = p sebagai *u32\n"
            "        *p32 = 7\n"
            "        buat p2: *u8 = p + 4\n"
            "        buat b: u8 = *p2\n"
            "        buat r1: u8 = port_baca_u8(0x3F8)\n"
            "        port_tulis_u8(0x3F8, r1)\n"
            "        buat r2: u16 = port_baca_u16(0x1F0)\n"
            "        port_tulis_u16(0x1F0, r2)\n"
            "        salin_memori(p, s, 4)\n"
            "        isi_memori(p, 0, 4)\n"
            "        geser_memori(p, s, 4)\n"
            "        buat cmp: i32 = banding_memori(p, s, 4)\n"
            "        buat ir: &[u8] = buat_irisan(p, 4)\n"
            "        kput(b)\n"
            "        rakitan { \"nop\" ; rusak(\"memory\") }\n"
            "        interupsi_mati()\n"
            "        interupsi_hidup()\n"
            "        cpu_henti()\n"
            "        acc = acc + (ch sebagai u64) + (cmp sebagai u64) + (ir.panjang sebagai u64)\n"
            "    }\n"
            "    jika ok { kembalikan acc }\n"
            "    kembalikan 0\n"
            "}\n"
        )
        diags_ok, ir_ok = _check(safe_and_wrapped)
        self.assertEqual(diags_ok, [])
        self.assertIsInstance(ir_ok, IRModule)

    # ------------------------------------------------------------ 4. E004
    def test_definite_initialization_E004(self):
        # Direct read before init
        diags1, _ = _check(
            "tugas f(): u64 {\n"
            "    buat x: u64\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertIn("E004", _codes(diags1))

        # Initialized only in `jika` without `selainnya`
        diags2, _ = _check(
            "tugas f(c: logika): u64 {\n"
            "    buat x: u64\n"
            "    jika c {\n"
            "        x = 10\n"
            "    }\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertIn("E004", _codes(diags2))

        # Positive: initialized on BOTH branches
        diags_ok1, ir_ok1 = _check(
            "tugas f(c: logika): u64 {\n"
            "    buat x: u64\n"
            "    jika c {\n"
            "        x = 10\n"
            "    } selainnya {\n"
            "        x = 20\n"
            "    }\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertEqual(diags_ok1, [])
        self.assertIsNotNone(ir_ok1)

        # Positive: early return in else branch guarantees init after if
        diags_ok2, _ = _check(
            "tugas f(c: logika): u64 {\n"
            "    buat x: u64\n"
            "    jika c {\n"
            "        x = 42\n"
            "    } selainnya {\n"
            "        kembalikan 0\n"
            "    }\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertEqual(diags_ok2, [])

        # Positive: initialized via inline asm output `=a`
        diags_asm, _ = _check(
            "tugas inb(port: u16): u8 {\n"
            "    buat hasil: u8\n"
            "    bahaya {\n"
            "        rakitan {\n"
            "            \"inb %1, %0\"\n"
            "            keluaran(\"=a\"(hasil))\n"
            "            masukan(\"Nd\"(port))\n"
            "        }\n"
            "    }\n"
            "    kembalikan hasil\n"
            "}\n"
        )
        self.assertEqual(diags_asm, [])

    # ------------------------------------------------------------ 5. E005
    def test_ownership_use_after_move_E005(self):
        base = (
            "@milik\n"
            "struktur Pegangan { fd: i32 }\n"
            "struktur Wadah { p: Pegangan }\n"
            "struktur Titik { x: u64, y: u64 }\n"
            "tugas tutup(h: Pegangan): kosong {}\n"
        )
        # Move via assignment
        d1, _ = _check(
            base +
            "tugas f(): i32 {\n"
            "    buat h1: Pegangan = Pegangan { fd: 3 }\n"
            "    buat h2: Pegangan = h1\n"
            "    kembalikan h1.fd\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d1))

        # Move via function call argument
        d2, _ = _check(
            base +
            "tugas f(): kosong {\n"
            "    buat h: Pegangan = Pegangan { fd: 4 }\n"
            "    tutup(h)\n"
            "    tutup(h)\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d2))

        # Move via struct literal field init
        d3, _ = _check(
            base +
            "tugas f(): kosong {\n"
            "    buat h: Pegangan = Pegangan { fd: 5 }\n"
            "    buat w: Wadah = Wadah { p: h }\n"
            "    tutup(h)\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d3))

        # Explicit `pindah` moves even plain primitive / non-@milik struct
        d4, _ = _check(
            base +
            "tugas f(): u64 {\n"
            "    buat t1: Titik = Titik { x: 1, y: 2 }\n"
            "    buat t2: Titik = pindah t1\n"
            "    kembalikan t1.x + t2.y\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d4))

        # Move outer @milik inside loop without re-init -> E005
        d5, _ = _check(
            base +
            "tugas f(n: u64): kosong {\n"
            "    buat h: Pegangan = Pegangan { fd: 1 }\n"
            "    buat i: u64 = 0\n"
            "    selama i < n {\n"
            "        tutup(h)\n"
            "        i += 1\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d5))

        # Positive: plain non-@milik struct copies freely, and re-init after move works!
        d_ok, ir_ok = _check(
            base +
            "tugas f(): u64 {\n"
            "    buat t1: Titik = Titik { x: 3, y: 4 }\n"
            "    buat t2: Titik = t1\n"
            "    buat h: Pegangan = Pegangan { fd: 7 }\n"
            "    tutup(h)\n"
            "    h = Pegangan { fd: 8 }\n"
            "    buat fd: i32 = h.fd\n"
            "    tutup(h)\n"
            "    kembalikan t1.x + t2.y + (fd sebagai u64)\n"
            "}\n"
        )
        self.assertEqual(d_ok, [])
        self.assertIsNotNone(ir_ok)

    # ------------------------------------------------------------ 6. E006
    def test_stack_escape_E006(self):
        # Direct return &lokal
        d1, _ = _check(
            "tugas buruk(): *u64 {\n"
            "    buat lokal: u64 = 99\n"
            "    kembalikan &lokal\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d1))

        # Indirect return through local pointer variable
        d2, _ = _check(
            "tugas buruk2(): *u64 {\n"
            "    buat lokal: u64 = 99\n"
            "    buat p: *u64 = &lokal\n"
            "    kembalikan p\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d2))

        # Escaping slice of local array
        d3, _ = _check(
            "tugas buruk3(): &[u8] {\n"
            "    buat buf: [u8; 16] = [0u8; 16]\n"
            "    kembalikan buf[0..8]\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d3))

        # Positive: returning pointer to `statis` or returning parameter pointer
        d_ok, ir_ok = _check(
            "struktur Header { versi: u32, panjang: u32 }\n"
            "statis GLOBAL: u64 = 123\n"
            "tugas ambil_statis(): *u64 {\n"
            "    kembalikan &GLOBAL\n"
            "}\n"
            "tugas teruskan_param(p: *u64): *u64 {\n"
            "    kembalikan p\n"
            "}\n"
            "tugas ambil_bidang(h: *Header): *u32 {\n"
            "    bahaya {\n"
            "        kembalikan &(*h).versi\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(d_ok, [])
        self.assertIsNotNone(ir_ok)

    # ------------------------------------------------------------ 7. E007
    def test_exhaustive_enum_match_E007(self):
        # Missing variant on C-like enum -> E007 listing missing variant
        d1, _ = _check(
            "enum Warna { Merah, Hijau, Biru }\n"
            "tugas kode(w: Warna): u32 {\n"
            "    kembalikan cocokkan w {\n"
            "        pola Warna::Merah => 1\n"
            "        pola Warna::Hijau => 2\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E007", _codes(d1))
        self.assertIn("Biru", [d for d in d1 if d.code == "E007"][0].message)

        # Guarded arm does NOT satisfy exhaustiveness
        d2, _ = _check(
            "enum Status { Siap, Sibuk }\n"
            "tugas cek(s: Status, ok: logika): u32 {\n"
            "    kembalikan cocokkan s {\n"
            "        pola Status::Siap => 1\n"
            "        pola Status::Sibuk jika ok => 2\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E007", _codes(d2))

        # Missing variant on Hasil<u64, u32>
        d3, _ = _check(
            "tugas buka(h: Hasil<u64, u32>): u64 {\n"
            "    kembalikan cocokkan h {\n"
            "        pola Hasil::Ok(v) => v\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E007", _codes(d3))

        # Positive: exhaustive tagged union (unit + tuple + struct destructuring), Hasil, Opsi, and `lainnya`
        d_ok, ir_ok = _check(
            "enum Pesan {\n"
            "    Kosong,\n"
            "    Kode(u32),\n"
            "    Paket { x: u16, y: u16 },\n"
            "}\n"
            "tugas proses(p: Pesan): u32 {\n"
            "    kembalikan cocokkan p {\n"
            "        pola Pesan::Kosong => 0\n"
            "        pola Pesan::Kode(k) => k\n"
            "        pola Pesan::Paket { x, y } => (x sebagai u32) + (y sebagai u32)\n"
            "    }\n"
            "}\n"
            "tugas dengan_lainnya(p: Pesan): u32 {\n"
            "    kembalikan cocokkan p {\n"
            "        pola Pesan::Kode(k) => k\n"
            "        lainnya => 0\n"
            "    }\n"
            "}\n"
            "tugas buka_hasil(h: Hasil<u64, u32>): u64 {\n"
            "    kembalikan cocokkan h {\n"
            "        pola Hasil::Ok(v) => v\n"
            "        pola Hasil::Galat(e) => e sebagai u64\n"
            "    }\n"
            "}\n"
            "tugas buka_opsi(o: u64?): u64 {\n"
            "    kembalikan cocokkan o {\n"
            "        pola Opsi::Ada(v) => v\n"
            "        pola Opsi::Kosong => 0\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(d_ok, [])
        self.assertIsNotNone(ir_ok)

    # ------------------------------------------------------------ 8. E008 & ABI Layout
    def test_compile_assert_and_layout_E008(self):
        code = (
            "@padat\n"
            "struktur EntriGDT {\n"
            "    batas_bawah: u16,\n"
            "    basis_bawah: u16,\n"
            "    basis_tengah: u8,\n"
            "    akses: u8,\n"
            "    granul: u8,\n"
            "    basis_atas: u8,\n"
            "}\n"
            "@padat\n"
            "struktur GerbangIDT {\n"
            "    offset_bawah: u16,\n"
            "    selektor: u16,\n"
            "    ist: u8,\n"
            "    atribut: u8,\n"
            "    offset_tengah: u16,\n"
            "    offset_atas: u32,\n"
            "    cadangan: u32,\n"
            "}\n"
            "@sejajar(4096)\n"
            "struktur TabelHalaman {\n"
            "    entri: [u64; 512],\n"
            "}\n"
            "struktur EntriHalaman {\n"
            "    hadir: u64 : 1,\n"
            "    tulis: u64 : 1,\n"
            "    pengguna: u64 : 1,\n"
            "    alamat: u64 : 40,\n"
            "    cadangan: u64 : 21,\n"
            "}\n"
            "struktur BitSpill {\n"
            "    a: u32 : 20,\n"
            "    b: u32 : 20,\n"
            "}\n"
            "struktur Header {\n"
            "    tag: u8,\n"
            "    panjang: u32,\n"
            "    bendera: u8,\n"
            "}\n"
            "@padat\n"
            "struktur HeaderPadat {\n"
            "    tag: u8,\n"
            "    panjang: u32,\n"
            "    bendera: u8,\n"
            "}\n"
            "@sejajar(16)\n"
            "struktur HeaderSejajar {\n"
            "    tag: u8,\n"
            "    panjang: u32,\n"
            "    bendera: u8,\n"
            "}\n"
            "gabungan Nilai64 {\n"
            "    angka: u64,\n"
            "    byte: [u8; 8],\n"
            "}\n"
            "enum Mode { Inti = 0, Pengguna = 3 }\n"
            "enum PesanTagged {\n"
            "    Kosong,\n"
            "    Kode(u32),\n"
            "    Data { a: u64, b: u8 },\n"
            "}\n"
            "struktur Komposit {\n"
            "    irisan: &[u8],\n"
            "    opt64: u64?,\n"
            "    opt8: u8?,\n"
            "    res: Hasil<u64, u32>,\n"
            "    res8: Hasil<u8, u8>,\n"
            "}\n"
            "pastikan_kompilasi(ukuran(EntriGDT) == 8, \"GDT harus 8 byte\")\n"
            "pastikan_kompilasi(ukuran(GerbangIDT) == 16, \"IDT harus 16 byte\")\n"
            "pastikan_kompilasi(ukuran(TabelHalaman) == 4096, \"TabelHalaman harus 4096 byte\")\n"
            "pastikan_kompilasi(sejajar(TabelHalaman) == 4096, \"TabelHalaman harus sejajar 4096\")\n"
            "pastikan_kompilasi(ukuran(EntriHalaman) == 8, \"PTE harus 8 byte\")\n"
            "pastikan_kompilasi(ukuran(BitSpill) == 8, \"BitSpill harus 2 unit u32 = 8 byte\")\n"
            "pastikan_kompilasi(ukuran(Header) == 12, \"Header C layout = 12 byte\")\n"
            "pastikan_kompilasi(geser(Header, panjang) == 4, \"geser Header.panjang == 4\")\n"
            "pastikan_kompilasi(geser(Header, bendera) == 8, \"geser Header.bendera == 8\")\n"
            "pastikan_kompilasi(ukuran(HeaderPadat) == 6, \"HeaderPadat = 6 byte\")\n"
            "pastikan_kompilasi(geser(HeaderPadat, panjang) == 1, \"geser HeaderPadat.panjang == 1\")\n"
            "pastikan_kompilasi(ukuran(HeaderSejajar) == 16, \"HeaderSejajar = 16 byte\")\n"
            "pastikan_kompilasi(sejajar(HeaderSejajar) == 16, \"sejajar HeaderSejajar == 16\")\n"
            "pastikan_kompilasi(ukuran(Nilai64) == 8, \"Union Nilai64 = 8 byte\")\n"
            "pastikan_kompilasi(ukuran(Mode) == 4, \"C-enum Mode = 4 byte\")\n"
            "pastikan_kompilasi(Mode::Pengguna == 3, \"Discriminant Mode::Pengguna == 3\")\n"
            "pastikan_kompilasi(ukuran(PesanTagged) == 24, \"Tagged union = 24 byte\")\n"
            "pastikan_kompilasi(ukuran(&[u8]) == 16, \"Irisan = 16 byte\")\n"
            "pastikan_kompilasi(ukuran(*u8) == 8, \"Pointer = 8 byte\")\n"
        )
        diags, ir_mod = _check(code)
        self.assertEqual(diags, [])
        self.assertIsNotNone(ir_mod)

        # Verify exact IR layouts directly
        self.assertEqual(ir_mod.structs["EntriGDT"].size, 8)
        self.assertEqual(ir_mod.structs["EntriGDT"].align, 1)
        self.assertEqual(ir_mod.structs["GerbangIDT"].size, 16)
        self.assertEqual(ir_mod.structs["TabelHalaman"].size, 4096)
        self.assertEqual(ir_mod.structs["TabelHalaman"].align, 4096)

        pte = ir_mod.structs["EntriHalaman"]
        self.assertEqual(pte.size, 8)
        self.assertEqual(pte.align, 8)
        self.assertEqual([(f.name, f.offset, f.bit_offset, f.bit_width) for f in pte.fields], [
            ("hadir", 0, 0, 1),
            ("tulis", 0, 1, 1),
            ("pengguna", 0, 2, 1),
            ("alamat", 0, 3, 40),
            ("cadangan", 0, 43, 21),
        ])

        spill = ir_mod.structs["BitSpill"]
        self.assertEqual(spill.size, 8)
        self.assertEqual([(f.offset, f.bit_offset) for f in spill.fields], [(0, 0), (4, 0)])

        tagged = ir_mod.enums["PesanTagged"]
        self.assertTrue(tagged.is_tagged_union)
        self.assertEqual(tagged.payload_offset, 8)
        self.assertEqual(tagged.size, 24)
        self.assertEqual(tagged.align, 8)

        komp = ir_mod.structs["Komposit"]
        by_f = {f.name: f for f in komp.fields}
        self.assertEqual((by_f["irisan"].size, by_f["irisan"].align), (16, 8))
        self.assertEqual((by_f["opt64"].size, by_f["opt64"].align), (16, 8))
        self.assertEqual((by_f["opt8"].size, by_f["opt8"].align), (2, 1))
        self.assertEqual((by_f["res"].size, by_f["res"].align), (16, 8))
        self.assertEqual((by_f["res8"].size, by_f["res8"].align), (2, 1))
        self.assertEqual(len(ir_mod.asserts), 19)
        self.assertTrue(all(a.evaluated for a in ir_mod.asserts))

        # False compile-time assert -> E008
        d_false, _ = _check(
            "struktur A { x: u64 }\n"
            "pastikan_kompilasi(ukuran(A) == 4, \"ukuran A bukan 4\")\n"
        )
        self.assertIn("E008", _codes(d_false))
        self.assertIn("ukuran A bukan 4", [d for d in d_false if d.code == "E008"][0].message)

        # Non-constant compile-time assert -> E008
        d_nonconst, _ = _check(
            "tugas f(x: u64): kosong {\n"
            "    pastikan_kompilasi(x > 0, \"bukan konstan\")\n"
            "}\n"
        )
        self.assertIn("E008", _codes(d_nonconst))

    # ------------------------------------------------------------ 9. E009
    def test_immutability_E009(self):
        cases = [
            ("tetap_local", "tugas f(): kosong { tetap x: u64 = 1; x = 2 }\n"),
            ("statis_tetap", "statis tetap K: u64 = 1\ntugas f(): kosong { K = 2 }\n"),
            ("const_ptr_write", "tugas f(p: *tetap u64): kosong { bahaya { *p = 2 } }\n"),
            ("const_slice_write", "tugas f(s: &tetap [u8]): kosong { s[0] = 1 }\n"),
            ("slice_len_write", "tugas f(s: &[u8]): kosong { s.panjang = 5 }\n"),
            ("const_ptr_to_mut", "tugas tulis(p: *u8): kosong {}\ntugas f(cp: *tetap u8): kosong { tulis(cp) }\n"),
            ("tulis_volatil_const", "tugas f(p: *tetap volatil u16): kosong { bahaya { tulis_volatil(p, 1) } }\n"),
        ]
        for label, code in cases:
            with self.subTest(immut=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E009", _codes(diags), f"{label}: {diags}")

    # ------------------------------------------------------------ 10. E010
    def test_unknown_symbols_fields_variants_and_struct_init_E010(self):
        cases = [
            ("unknown_var", "tugas f(): u64 { kembalikan tidak_ada }\n"),
            ("unknown_type", "tugas f(x: TipeAjaib): kosong {}\n"),
            ("unknown_field", "struktur S { a: u64 }\ntugas f(s: S): u64 { kembalikan s.b }\n"),
            ("unknown_variant", "enum E { A }\ntugas f(): E { kembalikan E::Z }\n"),
            ("missing_field", "struktur S { a: u64, b: u64 }\ntugas f(): S { kembalikan S { a: 1 } }\n"),
            ("dup_field", "struktur S { a: u64 }\ntugas f(): S { kembalikan S { a: 1, a: 2 } }\n"),
            ("extra_field", "struktur S { a: u64 }\ntugas f(): S { kembalikan S { a: 1, z: 2 } }\n"),
            ("cyclic_struct", "struktur A { b: B }\nstruktur B { a: A }\n"),
        ]
        for label, code in cases:
            with self.subTest(unknown=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E010", _codes(diags), f"{label}: {diags}")

        # Positive: pointer self-recursion & default struct field omitted
        d_ok, ir_ok = _check(
            "struktur Simpul { nilai: u64, berikut: *Simpul?, cadangan: u32 = 0 }\n"
            "tugas buat_simpul(): Simpul {\n"
            "    kembalikan Simpul { nilai: 10, berikut: kosong }\n"
            "}\n"
        )
        self.assertEqual(d_ok, [])
        self.assertIsNotNone(ir_ok)

    # ------------------------------------------------------------ 11. E011
    def test_arity_and_bitfield_width_E011(self):
        cases = [
            ("too_few_args", "tugas t(a: u64, b: u64): u64 { kembalikan a + b }\ntugas f(): u64 { kembalikan t(1) }\n"),
            ("too_many_args", "tugas t(a: u64): u64 { kembalikan a }\ntugas f(): u64 { kembalikan t(1, 2) }\n"),
            ("intrinsic_arity", "tugas f(p: *volatil u16): kosong { bahaya { tulis_volatil(p) } }\n"),
            ("bitfield_zero", "struktur B { x: u64 : 0 }\n"),
            ("bitfield_too_wide", "struktur B { x: u8 : 9 }\n"),
            ("bitfield_u64_65", "struktur B { x: u64 : 65 }\n"),
            ("bitfield_non_int", "struktur B { x: f32 : 4 }\n"),
        ]
        for label, code in cases:
            with self.subTest(e011=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E011", _codes(diags), f"{label}: {diags}")

        # Positive: variadic extern accepts >= fixed params
        d_ok, _ = _check(
            "eksternal \"C\" { tugas kprintf(fmt: *tetap u8, ...): i32 }\n"
            "tugas f(): i32 {\n"
            "    bahaya { kembalikan kprintf(\"ok\", 1u64, 2u64) }\n"
            "}\n"
        )
        self.assertEqual(d_ok, [])

    # ------------------------------------------------------------ 12. E012
    def test_static_bounds_attributes_and_entry_panic_E012(self):
        cases = [
            ("arr_oob_hi", "tugas f(): u8 { buat a: [u8; 512] = [0u8; 512]; kembalikan a[512] }\n"),
            ("arr_oob_neg", "tugas f(): u8 { buat a: [u8; 8] = [0u8; 8]; kembalikan a[-1] }\n"),
            ("slice_oob", "tugas f(): &[u8] { buat a: [u8; 8] = [0u8; 8]; kembalikan a[0..9] }\n"),
            ("slice_rev", "tugas f(): &[u8] { buat a: [u8; 8] = [0u8; 8]; kembalikan a[5..2] }\n"),
            ("align_non_pow2", "@sejajar(3)\nstruktur S { x: u32 }\n"),
            ("align_zero", "@sejajar(0)\nstruktur S { x: u32 }\n"),
            ("unknown_attr", "@ajaib\nstruktur S { x: u32 }\n"),
            ("wrong_attr_target", "@padat\ntugas f(): kosong {}\n"),
            ("bad_conv", "@konvensi(\"aneh\")\ntugas f(): kosong {}\n"),
            ("bad_masuk_ret", "@masuk\ntugas _start(): u64 { kembalikan 0 }\n"),
            ("bad_panik_ret", "@panik\ntugas p(): kosong {}\n"),
            ("bad_panik_param", "@panik\ntugas p(x: u64): tak_kembali { selama benar {} }\n"),
        ]
        for label, code in cases:
            with self.subTest(e012=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E012", _codes(diags), f"{label}: {diags}")

    # ------------------------------------------------------------ 13. @jika
    def test_conditional_compilation_jika_target_arch(self):
        code = (
            "@jika(arsitektur == \"x86_64\")\n"
            "struktur InfoCPU { rax: u64, rbx: u64 }\n"
            "@jika(arsitektur == \"aarch64\")\n"
            "struktur InfoCPU { x0: u64 }\n"
            "@jika(arsitektur == \"x86_64\")\n"
            "tugas baca_reg(): u64 { kembalikan 64 }\n"
            "@jika(arsitektur == \"aarch64\")\n"
            "tugas baca_reg(): u64 { kembalikan 86 }\n"
        )
        d64, ir64 = _check(code, target_arch="x86_64")
        self.assertEqual(d64, [])
        self.assertEqual(ir64.structs["InfoCPU"].size, 16)
        self.assertEqual([f.name for f in ir64.structs["InfoCPU"].fields], ["rax", "rbx"])
        self.assertEqual(len(ir64.functions), 1)

        d_arm, ir_arm = _check(code, target_arch="aarch64")
        self.assertEqual(d_arm, [])
        self.assertEqual(ir_arm.structs["InfoCPU"].size, 8)
        self.assertEqual([f.name for f in ir_arm.structs["InfoCPU"].fields], ["x0"])
        self.assertEqual(len(ir_arm.functions), 1)

    # ------------------------------------------------------------ 14. Multi-error
    def test_multi_error_collection_and_diagnostic_format(self):
        code = (
            "@sejajar(3)\n"
            "struktur S { x: u32 }\n"
            "tugas rusak(p: *u64, big: u64): u8 {\n"
            "    buat belum: u64\n"
            "    buat sempit: u8 = big\n"
            "    tetap k: u64 = 1\n"
            "    k = 2\n"
            "    buat v: u64 = *p + belum\n"
            "    kembalikan sempit\n"
            "}\n"
        )
        diags, ir_mod = _check(code, filename="kernel.mhd")
        self.assertIsNone(ir_mod)
        got = set(_codes(diags))
        for expected in ("E012", "E002", "E009", "E003", "E004"):
            self.assertIn(expected, got, f"Harusnya mengandung {expected}, dapat: {got}")

        formatted = diags[0].format("kernel.mhd", code)
        self.assertIn(f"[{diags[0].code}]", formatted)
        self.assertIn("kernel.mhd", formatted)
        self.assertIn("^", formatted)

    # ------------------------------------------------------------ 15. IR Dump & Stack Report
    def test_ir_dump_and_stack_report(self):
        code = (
            "struktur Paket { a: u32, b: u64 }\n"
            "statis tetap VERSI: u32 = 1\n"
            "eksternal \"C\" { tugas luar(n: u32): kosong }\n"
            "tugas daun(x: u64): u64 {\n"
            "    buat buf: [u8; 512] = [0u8; 512]\n"
            "    kembalikan x + (buf[0] sebagai u64)\n"
            "}\n"
            "tugas pemanggil(): u64 {\n"
            "    buat kecil: [u8; 64] = [0u8; 64]\n"
            "    kembalikan daun(kecil[0] sebagai u64)\n"
            "}\n"
            "tugas rekursif_a(n: u64): u64 {\n"
            "    jika n == 0 { kembalikan 0 }\n"
            "    kembalikan rekursif_b(n - 1)\n"
            "}\n"
            "tugas rekursif_b(n: u64): u64 {\n"
            "    kembalikan rekursif_a(n)\n"
            "}\n"
        )
        diags, ir_mod = _check(code, filename="uji_stack.mhd")
        self.assertEqual(diags, [])
        self.assertIsInstance(ir_mod, IRModule)
        self.assertGreater(len(ir_mod.expr_types), 0)

        fns = {f.name: f for f in ir_mod.functions}
        self.assertGreaterEqual(fns["daun"].stack_bytes, 512)
        self.assertGreaterEqual(fns["pemanggil"].stack_bytes, 64)
        self.assertIn("daun", fns["pemanggil"].callees)

        ir_text = format_ir(ir_mod)
        for token in ("struktur", "Paket", "layout", "fungsi", "daun", "lokal", "stack", "512"):
            self.assertIn(token, ir_text.lower() if token.islower() else ir_text)

        stack_text = format_stack_report(ir_mod)
        self.assertIn("daun", stack_text)
        self.assertIn("pemanggil", stack_text)
        self.assertIn("512", stack_text)
        self.assertIn("576", stack_text)  # 64 + 512 cumulative
        self.assertIn("rekursif", stack_text.lower())

    # ------------------------------------------------------------ 16. Realistic OS Module
    def test_realistic_os_kernel_and_allocator_module(self):
        code = (
            "@padat\n"
            "struktur KepalaMultiboot2 {\n"
            "    sihir: u32,\n"
            "    arsitektur: u32,\n"
            "    panjang_kepala: u32,\n"
            "    cek_jumlah: u32,\n"
            "}\n"
            "@bagian(\".multiboot2\")\n"
            "@sejajar(8)\n"
            "statis tetap KEPALA_MB2: KepalaMultiboot2 = KepalaMultiboot2 {\n"
            "    sihir: 0xE85250D6u32,\n"
            "    arsitektur: 0u32,\n"
            "    panjang_kepala: 16u32,\n"
            "    cek_jumlah: 0x17ADAF1Au32,\n"
            "}\n"
            "pastikan_kompilasi(ukuran(KepalaMultiboot2) == 16, \"Multiboot2 header 16B\")\n"
            "enum GalatAlokasi { HabisMemori, SejajarTidakValid }\n"
            "struktur AlokatorDorong {\n"
            "    awal: usize,\n"
            "    akhir: usize,\n"
            "    berikut: usize,\n"
            "}\n"
            "struktur KunciPutar {\n"
            "    tiket: u64,\n"
            "    dilayani: u64,\n"
            "}\n"
            "tugas kunci_ambil(k: *KunciPutar): kosong {\n"
            "    bahaya {\n"
            "        buat milikku: u64 = atomik_tambah(&(*k).tiket, 1, santai)\n"
            "        selama atomik_muat(&(*k).dilayani, ambil) != milikku {\n"
            "            cpu_jeda()\n"
            "        }\n"
            "    }\n"
            "}\n"
            "tugas kunci_lepas(k: *KunciPutar): kosong {\n"
            "    bahaya {\n"
            "        buat cur: u64 = atomik_muat(&(*k).dilayani, santai)\n"
            "        atomik_simpan(&(*k).dilayani, cur + 1, lepas)\n"
            "    }\n"
            "}\n"
            "ekspor tugas alokasi_dorong(a: *AlokatorDorong, n: usize): Hasil<*u8, GalatAlokasi> {\n"
            "    bahaya {\n"
            "        buat pos: usize = (*a).berikut\n"
            "        jika pos + n > (*a).akhir {\n"
            "            kembalikan Hasil::Galat(GalatAlokasi::HabisMemori)\n"
            "        }\n"
            "        (*a).berikut = pos + n\n"
            "        kembalikan Hasil::Ok(pos sebagai *u8)\n"
            "    }\n"
            "}\n"
            "ekspor tugas dengan_tunda(k: *KunciPutar): u64 {\n"
            "    kunci_ambil(k)\n"
            "    tunda kunci_lepas(k)\n"
            "    kembalikan 1\n"
            "}\n"
            "@panik\n"
            "tugas tangani_panik(pesan: &tetap [u8]): tak_kembali {\n"
            "    selama benar {\n"
            "        bahaya { cpu_henti() }\n"
            "    }\n"
            "}\n"
            "@masuk\n"
            "tugas _start(): tak_kembali {\n"
            "    selama benar {\n"
            "        bahaya { cpu_henti() }\n"
            "    }\n"
            "}\n"
        )
        diags, ir_mod = _check(code, filename="kernel_inti.mhd")
        self.assertEqual(diags, [])
        self.assertIsNotNone(ir_mod)
        fns = {f.name: f for f in ir_mod.functions}
        self.assertTrue(fns["_start"].is_entry)
        self.assertTrue(fns["tangani_panik"].is_panic_handler)
        self.assertTrue(fns["alokasi_dorong"].is_export)
        self.assertEqual(ir_mod.statics[0].section, ".multiboot2")
        self.assertEqual(ir_mod.statics[0].explicit_align, 8)

    # ------------------------------------------------------------ 17. Strict typechecker gaps
    def test_typechecker_strict_gaps_closed(self):
        # Gap 1: k.tidakAda on class instance k
        c1 = (
            "kelas Kotak {\n"
            "    buat lebar: bulat = 10\n"
            "}\n"
            "buat k = Kotak()\n"
            "buat hasil = k.tidakAda\n"
        )
        d1 = check_program(_parse(c1, "<gap1>"), "<gap1>", c1, strict=True)
        self.assertTrue(
            any("tidakAda" in d.message for d in d1),
            f"Harusnya mendeteksi field tak dikenal 'tidakAda', dapat: {d1}",
        )

        # Gap 2: unannotated function returning text assigned to `: bulat`
        c2 = (
            "tugas ambil_nama() {\n"
            "    kembalikan \"mohede\"\n"
            "}\n"
            "buat angka: bulat = ambil_nama()\n"
        )
        d2 = check_program(_parse(c2, "<gap2>"), "<gap2>", c2, strict=True)
        self.assertTrue(
            any("bulat" in d.message and "teks" in d.message for d in d2),
            f"Harusnya menolak kebocoran return teks ke bulat, dapat: {d2}",
        )

    # ------------------------------------------------------------ 18. Regression tests (final-reviewer fixes)
    def test_nested_match_and_bahaya_control_flow_escape_rejected(self):
        # Nested expression-position match / bahaya with kembalikan / berhenti / lanjut -> E002
        bad_cases = [
            (
                "nested_match_return",
                "tugas f(x: u64): u64 {\n"
                "    kembalikan 1u64 + cocokkan x {\n"
                "        pola 0u64 => { kembalikan 9u64 }\n"
                "        lainnya => 2u64\n"
                "    }\n"
                "}\n",
            ),
            (
                "nested_match_break",
                "tugas f(x: u64): u64 {\n"
                "    buat s: u64 = 0u64\n"
                "    selama s < 5u64 {\n"
                "        buat y: u64 = 1u64 + cocokkan x {\n"
                "            pola 0u64 => { berhenti }\n"
                "            lainnya => 2u64\n"
                "        }\n"
                "        s += y\n"
                "    }\n"
                "    kembalikan s\n"
                "}\n",
            ),
            (
                "nested_match_continue",
                "tugas f(x: u64): u64 {\n"
                "    buat s: u64 = 0u64\n"
                "    selama s < 5u64 {\n"
                "        s += 1u64\n"
                "        buat y: u64 = 1u64 + cocokkan x {\n"
                "            pola 0u64 => { lanjut }\n"
                "            lainnya => 2u64\n"
                "        }\n"
                "        s += y\n"
                "    }\n"
                "    kembalikan s\n"
                "}\n",
            ),
            (
                "expr_bahaya_return",
                "tugas f(): kosong {\n"
                "    buat x: kosong = bahaya { kembalikan }\n"
                "}\n",
            ),
        ]
        for label, code in bad_cases:
            with self.subTest(escape=label):
                diags, ir_mod = _check(code, f"<{label}>")
                self.assertIn("E002", _codes(diags), f"{label}: {diags}")
                self.assertIsNone(ir_mod)

        # Positive: direct let-match, direct return-match, stmt match, stmt bahaya, and inner loop break inside nested match
        ok_code = (
            "tugas f(x: u64): u64 {\n"
            "    buat a: u64 = cocokkan x {\n"
            "        pola 0u64 => { kembalikan 99u64 }\n"
            "        lainnya => 10u64\n"
            "    }\n"
            "    buat b: u64 = 1u64 + cocokkan x {\n"
            "        pola 1u64 => {\n"
            "            buat k: u64 = 0u64\n"
            "            selama k < 3u64 {\n"
            "                k += 1u64\n"
            "                berhenti\n"
            "            }\n"
            "            k\n"
            "        }\n"
            "        lainnya => 2u64\n"
            "    }\n"
            "    kembalikan cocokkan a {\n"
            "        pola 10u64 => { kembalikan b }\n"
            "        lainnya => a + b\n"
            "    }\n"
            "}\n"
        )
        diags, ir_mod = _check(ok_code)
        self.assertEqual(diags, [], f"Seharusnya valid: {diags}")
        self.assertIsNotNone(ir_mod)

    def test_non_const_static_initializers_rejected_E008(self):
        bad_cases = [
            (
                "fn_call_mutable_static",
                "tugas hitung(): u64 { kembalikan 7u64 }\n"
                "statis G: u64 = hitung()\n",
            ),
            (
                "fn_call_const_static",
                "tugas hitung(): u64 { kembalikan 7u64 }\n"
                "statis tetap K: u64 = hitung()\n",
            ),
            (
                "read_mutable_static",
                "statis A: u64 = 1u64\n"
                "statis B: u64 = A\n",
            ),
        ]
        for label, code in bad_cases:
            with self.subTest(static_init=label):
                diags, ir_mod = _check(code, f"<{label}>")
                self.assertIn("E008", _codes(diags), f"{label}: {diags}")
                self.assertIsNone(ir_mod)

        # Positive: constant arithmetic, &OTHER_STATIC, function pointer, struct literal
        ok_code = (
            "struktur S { a: u64, b: u32 }\n"
            "tugas op(x: u64): u64 { kembalikan x }\n"
            "statis A: u64 = 10u64\n"
            "statis P: *u64 = &A\n"
            "statis tetap K: S = S { a: 1u64 + 2u64, b: 3u32 }\n"
            "statis tetap TAB: [tugas(u64): u64; 1] = [op]\n"
        )
        diags, ir_mod = _check(ok_code)
        self.assertEqual(diags, [], f"Statis konstan gagal: {diags}")
        self.assertIsNotNone(ir_mod)

    def test_soundness_fixes_E003_E004_E005_E006(self):
        # E003: union field read outside bahaya
        d_union, _ = _check(
            "gabungan Cast { i: usize, p: *u8 }\n"
            "tugas f(): *u8 {\n"
            "    kembalikan Cast { i: 0xB8000usize }.p\n"
            "}\n"
        )
        self.assertIn("E003", _codes(d_union), f"Union read harus E003: {d_union}")

        d_union_ok, _ = _check(
            "gabungan Cast { i: usize, p: *u8 }\n"
            "tugas f(): *u8 {\n"
            "    bahaya { kembalikan Cast { i: 0xB8000usize }.p }\n"
            "}\n"
        )
        self.assertEqual(d_union_ok, [], f"Union read dalam bahaya harus valid: {d_union_ok}")

        # E006: expr_origins populated -> &(*(&x)) AND s.ptr = &lokal; kembalikan s
        d_deref_addr, _ = _check(
            "tugas f(): *u64 {\n"
            "    buat x: u64 = 1u64\n"
            "    bahaya { kembalikan &(*(&x)) }\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d_deref_addr), f"&(*(&x)) harus E006: {d_deref_addr}")

        d_struct_mut, _ = _check(
            "struktur Holder { ptr: *u64 }\n"
            "statis G: u64 = 0u64\n"
            "tugas f(): Holder {\n"
            "    buat lokal: u64 = 1u64\n"
            "    buat s: Holder = Holder { ptr: &G }\n"
            "    s.ptr = &lokal\n"
            "    kembalikan s\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d_struct_mut), f"s.ptr = &lokal; kembalikan s harus E006: {d_struct_mut}")

        d_arr_mut, _ = _check(
            "statis G: u64 = 0u64\n"
            "tugas f(): [*u64; 1] {\n"
            "    buat lokal: u64 = 1u64\n"
            "    buat a: [*u64; 1] = [&G]\n"
            "    a[0] = &lokal\n"
            "    kembalikan a\n"
            "}\n"
        )
        self.assertIn("E006", _codes(d_arr_mut), f"a[0] = &lokal; kembalikan a harus E006: {d_arr_mut}")

        # E004: tunda must NOT mark uninitialized var as initialized for subsequent stmts
        d_defer_init, _ = _check(
            "tugas f(): u64 {\n"
            "    buat x: u64\n"
            "    tunda { x = 42u64 }\n"
            "    kembalikan x\n"
            "}\n"
        )
        self.assertIn("E004", _codes(d_defer_init), f"tunda init palsu harus E004: {d_defer_init}")

        # tunda must reject break / continue escaping defer
        d_defer_brk, _ = _check(
            "tugas f(): kosong {\n"
            "    selama benar {\n"
            "        tunda { berhenti }\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E002", _codes(d_defer_brk), f"tunda berhenti harus E002: {d_defer_brk}")

        d_defer_cnt, _ = _check(
            "tugas f(): kosong {\n"
            "    selama benar {\n"
            "        tunda { lanjut }\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E002", _codes(d_defer_cnt), f"tunda lanjut harus E002: {d_defer_cnt}")

        # Positive: tunda moving @milik does not block borrowing before scope exit, but double-move is caught
        d_defer_borrow_ok, _ = _check(
            "@milik\n"
            "struktur H { id: u64 }\n"
            "tugas tutup(h: H): kosong {}\n"
            "tugas pakai(p: *H): kosong {}\n"
            "tugas f(): kosong {\n"
            "    buat h: H = H { id: 1u64 }\n"
            "    tunda { tutup(pindah h) }\n"
            "    pakai(&h)\n"
            "}\n"
        )
        self.assertEqual(d_defer_borrow_ok, [], f"tunda borrow sebelum keluar harus valid: {d_defer_borrow_ok}")

        d_defer_dbl, _ = _check(
            "@milik\n"
            "struktur H { id: u64 }\n"
            "tugas tutup(h: H): kosong {}\n"
            "tugas f(): kosong {\n"
            "    buat h: H = H { id: 1u64 }\n"
            "    tunda { tutup(pindah h) }\n"
            "    tutup(pindah h)\n"
            "}\n"
        )
        self.assertIn("E005", _codes(d_defer_dbl), f"tunda + manual move harus E005: {d_defer_dbl}")

        # E005: @milik double-move via cocokkan, a[0], and [h; 1] / [H{}; 2]
        e005_cases = [
            (
                "match_consumes_owned",
                "@milik\nstruktur H { id: u64 }\n"
                "tugas tutup(h: H): kosong {}\n"
                "tugas f(): kosong {\n"
                "    buat o: Opsi<H> = Opsi::Ada(H { id: 1u64 })\n"
                "    cocokkan o {\n"
                "        pola Opsi::Ada(v) => tutup(v)\n"
                "        pola Opsi::Kosong => {}\n"
                "    }\n"
                "    cocokkan o {\n"
                "        pola Opsi::Ada(v) => tutup(v)\n"
                "        pola Opsi::Kosong => {}\n"
                "    }\n"
                "}\n",
            ),
            (
                "index_double_move",
                "@milik\nstruktur H { id: u64 }\n"
                "tugas tutup(h: H): kosong {}\n"
                "tugas f(): kosong {\n"
                "    buat a: [H; 1] = [H { id: 1u64 }]\n"
                "    tutup(a[0])\n"
                "    tutup(a[0])\n"
                "}\n",
            ),
            (
                "repeat_1_consumes_owned",
                "@milik\nstruktur H { id: u64 }\n"
                "tugas tutup(h: H): kosong {}\n"
                "tugas f(): kosong {\n"
                "    buat h: H = H { id: 1u64 }\n"
                "    buat a: [H; 1] = [h; 1]\n"
                "    tutup(h)\n"
                "}\n",
            ),
            (
                "repeat_2_literal_owned",
                "@milik\nstruktur H { id: u64 }\n"
                "tugas f(): kosong {\n"
                "    buat a: [H; 2] = [H { id: 1u64 }; 2]\n"
                "}\n",
            ),
        ]
        for label, code in e005_cases:
            with self.subTest(e005_bypass=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E005", _codes(diags), f"{label}: {diags}")

    def test_checker_codegen_parity_generics_interrupt_and_minor_fixes(self):
        # Zero-length arrays rejected (E012)
        for label, code in (
            ("struct_zero_arr", "struktur Z { a: [u8; 0] }\n"),
            ("local_zero_arr", "tugas f(): kosong { buat a: [u8; 0] = [0u8; 0] }\n"),
        ):
            with self.subTest(zero_arr=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E012", _codes(diags), f"{label}: {diags}")

        # Aggregate == / != rejected (E002)
        for label, code in (
            ("eq_struct", "struktur S { x: u64 }\ntugas f(a: S, b: S): logika { kembalikan a == b }\n"),
            ("eq_array", "tugas f(a: [u8; 4], b: [u8; 4]): logika { kembalikan a == b }\n"),
            ("eq_slice", "tugas f(a: &[u8], b: &[u8]): logika { kembalikan a == b }\n"),
            ("eq_tagged", "enum E { A, B(u32) }\ntugas f(a: E, b: E): logika { kembalikan a == b }\n"),
            ("eq_hasil", "tugas f(a: Hasil<u32, u32>, b: Hasil<u32, u32>): logika { kembalikan a == b }\n"),
        ):
            with self.subTest(agg_eq=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E002", _codes(diags), f"{label}: {diags}")

        # &b.f on bitfield rejected (E002)
        d_bf_addr, _ = _check(
            "struktur B { f: u32 : 4 }\n"
            "tugas g(b: B): *u32 { kembalikan &b.f }\n"
        )
        self.assertIn("E002", _codes(d_bf_addr), f"&bitfield harus E002: {d_bf_addr}")

        # atomik_banding_tukar on struct pointer rejected (E002)
        d_cas_struct, _ = _check(
            "struktur S { a: u64, b: u64 }\n"
            "tugas g(p: *S, h: *S, baru: S): logika {\n"
            "    kembalikan atomik_banding_tukar(p, h, baru, urut, santai)\n"
            "}\n"
        )
        self.assertIn("E002", _codes(d_cas_struct), f"CAS struct harus E002: {d_cas_struct}")

        # Nested struct/union/enum/extern/static inside function rejected (E001)
        for label, code in (
            ("nested_struct", "tugas f(): kosong { struktur S { a: u64 } }\n"),
            ("nested_union", "tugas f(): kosong { gabungan U { a: u64, b: u32 } }\n"),
            ("nested_enum", "tugas f(): kosong { enum E { A } }\n"),
            ("nested_extern", 'tugas f(): kosong { eksternal "C" { tugas g(): kosong } }\n'),
            ("nested_static", "tugas f(): kosong { statis X: u64 = 1u64 }\n"),
        ):
            with self.subTest(nested=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E001", _codes(diags), f"{label}: {diags}")

        # User-defined generics rejected cleanly (E001)
        for label, code in (
            ("generic_struct", "struktur Kotak<T> { v: T }\n"),
            ("generic_enum", "enum Pilihan<T> { Ada(T), Kosong }\n"),
            ("generic_fn", "tugas identitas<T>(x: T): T { kembalikan x }\n"),
        ):
            with self.subTest(generic=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E001", _codes(diags), f"{label}: {diags}")

        # @interupsi signature validation (E012)
        for label, code in (
            ("isr_bad_ret", "struktur F { rip: u64 }\n@interupsi\ntugas isr(f: *F): u64 { kembalikan 0u64 }\n"),
            ("isr_zero_params", "@interupsi\ntugas isr(): kosong {}\n"),
            ("isr_non_ptr_p0", "@interupsi\ntugas isr(x: u64): kosong {}\n"),
            ("isr_bad_p1", "struktur F { rip: u64 }\n@interupsi\ntugas isr(f: *F, e: u8): kosong {}\n"),
        ):
            with self.subTest(isr=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E012", _codes(diags), f"{label}: {diags}")

        d_isr_ok, _ = _check(
            "struktur F { rip: u64 }\n"
            "@interupsi\ntugas isr1(f: *F): kosong {}\n"
            "@interupsi\ntugas isr2(f: *F, err: u64): kosong {}\n"
        )
        self.assertEqual(d_isr_ok, [], f"@interupsi valid harus lulus: {d_isr_ok}")

        # Minor: constant shift >= bit_width or < 0 -> E012
        for label, code in (
            ("shl_u32_32", "tugas f(x: u32): u32 { kembalikan x << 32 }\n"),
            ("shr_u8_8", "tugas f(x: u8): u8 { kembalikan x >> 8 }\n"),
            ("shl_neg", "tugas f(x: u64): u64 { kembalikan x << -1 }\n"),
            ("shl_untyped_64", "tugas f(): u64 { kembalikan (1 << 64) sebagai u64 }\n"),
        ):
            with self.subTest(shift=label):
                diags, _ = _check(code, f"<{label}>")
                self.assertIn("E012", _codes(diags), f"{label}: {diags}")

        # Minor: Opsi::Ada(_) and Hasil::Ok(_) must not bind `_`
        d_discard_opsi, _ = _check(
            "tugas f(o: u32?): u32 {\n"
            "    cocokkan o {\n"
            "        pola Opsi::Ada(_) => _\n"
            "        pola Opsi::Kosong => 0u32\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("E010", _codes(d_discard_opsi), f"Opsi::Ada(_) tidak boleh mengikat _: {d_discard_opsi}")

        # Minor: eval_const_expr TypeError & shift >= 128 -> ConstEvalError (not crash)
        from mohede.ir import ConstEvalError
        with self.assertRaises(ConstEvalError):
            eval_const_expr(ast.Binary("<", ast.Literal("abc"), ast.Literal(5)))
        with self.assertRaises(ConstEvalError):
            eval_const_expr(ast.Binary("<<", ast.Literal(1), ast.Literal(200)))


if __name__ == "__main__":
    unittest.main()

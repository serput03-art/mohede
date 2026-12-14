"""Pengujian TDD Task 2 Mohede v3.0.0 — Systems AST, Rich TypeExpr, Attributes, & Systems Parser.

Mencakup:
1. Semua bentuk `TypeExpr` (primitif sistem & aplikasi, pointer `*`/`*tetap`/`*volatil`,
   array `[T; N]`, irisan `&[T]`/`&tetap [T]`, opsional `T?`, generik bersarang `>>`,
   pointer fungsi `tugas(A, B): R` / `-> R`) + `type_expr_to_str` + kompatibilitas mundur.
2. Atribut `@` tunggal & bertumpuk (termasuk `@jika(...)`) pada `struktur`, `gabungan`,
   `enum`, `statis`, `eksternal`, `tugas`, `ekspor tugas`, `buat`/`tetap`.
3. Deklarasi sistem: `struktur` (bitfield & generik & default), `gabungan`, `enum`
   (C-enum & tagged union tuple/struct), `eksternal "C"` (termasuk variadik `...`),
   `ekspor tugas` (generik & `:`/`->`), `statis [tetap]`.
4. Pernyataan sistem: `bahaya { ... }`, `tunda { ... }` & `tunda stmt`,
   `rakitan { ... }` (keluaran/masukan/rusak), `pastikan_kompilasi(...)`.
5. Ekspresi sistem: `sebagai Tipe`, `&x`, `*ptr = 42`, `pindah s`, `Titik { x: 1, y: 2 }`,
   `Hasil::Ok(10)`, `Pesan::Data { kode: 1 }`, `[0u8; 512]`, `buf[0..16]`/`[..]`/`[a..]`/`[..b]`,
   dan pola destrukturisasi `cocokkan` pada `enum`.
6. Regresi bentrokan kata kunci kontekstual (`Layanan.statis`, `buat struktur = 1`,
   `buat tunda = 2`, `buat enum = 3`, `jika bahaya { ... }`, dll.).
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import ast_nodes as ast        # noqa: E402
from mohede.errors import MohedeError      # noqa: E402
from mohede.lexer import Lexer             # noqa: E402
from mohede.parser import Parser           # noqa: E402
from mohede.typechecker import check_program  # noqa: E402


def _parse(code: str, filename: str = "<uji-v30-ast>") -> ast.Program:
    tokens = Lexer(code, filename).tokenize()
    return Parser(tokens, filename, code).parse()


class TestV30SystemsFrontend(unittest.TestCase):
    # ------------------------------------------------------------ 1. TypeExpr
    def test_type_expr_all_forms_and_string_compat(self):
        code = (
            "buat a: u8\n"
            "buat b: u16\n"
            "buat c: u32\n"
            "buat d: u64\n"
            "buat e: i8\n"
            "buat f: i16\n"
            "buat g: i32\n"
            "buat h: i64\n"
            "buat i: usize\n"
            "buat j: isize\n"
            "buat k: f32\n"
            "buat l: f64\n"
            "buat m: logika\n"
            "buat n: kosong\n"
            "buat o: tak_kembali\n"
            "buat p1: *u8\n"
            "buat p2: *tetap u8\n"
            "buat p3: *volatil u16\n"
            "buat p4: *tetap volatil u32\n"
            "buat p5: *volatil tetap u32\n"
            "buat arr: [u8; 512]\n"
            "buat sl1: &[u8]\n"
            "buat sl2: &tetap [u8]\n"
            "buat opt1: u64?\n"
            "buat opt2: *u8?\n"
            "buat gen1: Hasil<u64, u32>\n"
            "buat gen2: Hasil<Opsi<u64>, u32>\n"
            "buat gen3: Daftar<Opsi<u64>>\n"
            "buat gen4: A<B<C<u8>>>\n"
            "buat gen5: Hasil<u64, u32>?\n"
            "buat fn1: tugas(u64, u64): u64\n"
            "buat fn2: tugas(u64, u64) -> u64\n"
            "buat mod_cls: Mod.Kelas\n"
            "buat legacy: bulat = 42\n"
        )
        prog = _parse(code)
        decls = {s.name: s for s in prog.statements}

        # Primitives & uninitialized LetDecl
        for pname, tname in [
            ("a", "u8"), ("b", "u16"), ("c", "u32"), ("d", "u64"),
            ("e", "i8"), ("f", "i16"), ("g", "i32"), ("h", "i64"),
            ("i", "usize"), ("j", "isize"), ("k", "f32"), ("l", "f64"),
            ("m", "logika"), ("n", "kosong"), ("o", "tak_kembali"),
        ]:
            decl = decls[pname]
            self.assertIsInstance(decl, ast.LetDecl)
            self.assertIsNone(decl.value)
            self.assertIsInstance(decl.type_expr, ast.TypePrimitive)
            self.assertEqual(decl.type_expr.name, tname)
            self.assertEqual(decl.type_name, tname)
            self.assertEqual(ast.type_expr_to_str(decl.type_expr), tname)

        # Pointers
        p1 = decls["p1"].type_expr
        self.assertIsInstance(p1, ast.TypePointer)
        self.assertEqual(p1.inner.name, "u8")
        self.assertFalse(p1.is_const)
        self.assertFalse(p1.is_volatile)
        self.assertEqual(decls["p1"].type_name, "*u8")

        p2 = decls["p2"].type_expr
        self.assertIsInstance(p2, ast.TypePointer)
        self.assertTrue(p2.is_const)
        self.assertFalse(p2.is_volatile)
        self.assertEqual(decls["p2"].type_name, "*tetap u8")

        p3 = decls["p3"].type_expr
        self.assertIsInstance(p3, ast.TypePointer)
        self.assertFalse(p3.is_const)
        self.assertTrue(p3.is_volatile)
        self.assertEqual(decls["p3"].type_name, "*volatil u16")

        for key in ("p4", "p5"):
            pt = decls[key].type_expr
            self.assertIsInstance(pt, ast.TypePointer)
            self.assertTrue(pt.is_const)
            self.assertTrue(pt.is_volatile)
            self.assertEqual(pt.inner.name, "u32")
            self.assertEqual(decls[key].type_name, "*tetap volatil u32")

        # Fixed-size array [u8; 512]
        arr_t = decls["arr"].type_expr
        self.assertIsInstance(arr_t, ast.TypeArray)
        self.assertIsInstance(arr_t.elem, ast.TypePrimitive)
        self.assertEqual(arr_t.elem.name, "u8")
        self.assertIsInstance(arr_t.length, ast.Literal)
        self.assertEqual(arr_t.length.value, 512)
        self.assertEqual(decls["arr"].type_name, "[u8; 512]")

        # Slices &[u8] & &tetap [u8]
        sl1 = decls["sl1"].type_expr
        self.assertIsInstance(sl1, ast.TypeSlice)
        self.assertFalse(sl1.is_const)
        self.assertEqual(sl1.elem.name, "u8")
        self.assertEqual(decls["sl1"].type_name, "&[u8]")

        sl2 = decls["sl2"].type_expr
        self.assertIsInstance(sl2, ast.TypeSlice)
        self.assertTrue(sl2.is_const)
        self.assertEqual(sl2.elem.name, "u8")
        self.assertEqual(decls["sl2"].type_name, "&tetap [u8]")

        # Optionals u64?, *u8?, Hasil<u64, u32>?
        opt1 = decls["opt1"].type_expr
        self.assertIsInstance(opt1, ast.TypeOptional)
        self.assertIsInstance(opt1.inner, ast.TypePrimitive)
        self.assertEqual(opt1.inner.name, "u64")
        self.assertEqual(decls["opt1"].type_name, "u64?")

        opt2 = decls["opt2"].type_expr
        self.assertIsInstance(opt2, ast.TypeOptional)
        self.assertIsInstance(opt2.inner, ast.TypePointer)
        self.assertEqual(decls["opt2"].type_name, "*u8?")

        # Generics including nested >> and >>>
        gen1 = decls["gen1"].type_expr
        self.assertIsInstance(gen1, ast.TypeNamed)
        self.assertEqual(gen1.name, "Hasil")
        self.assertEqual(len(gen1.type_args), 2)
        self.assertEqual(decls["gen1"].type_name, "Hasil<u64, u32>")

        gen2 = decls["gen2"].type_expr
        self.assertIsInstance(gen2, ast.TypeNamed)
        self.assertEqual(gen2.name, "Hasil")
        self.assertIsInstance(gen2.type_args[0], ast.TypeNamed)
        self.assertEqual(gen2.type_args[0].name, "Opsi")
        self.assertEqual(gen2.type_args[0].type_args[0].name, "u64")
        self.assertEqual(gen2.type_args[1].name, "u32")
        self.assertEqual(decls["gen2"].type_name, "Hasil<Opsi<u64>, u32>")

        gen3 = decls["gen3"].type_expr
        self.assertIsInstance(gen3, ast.TypeNamed)
        self.assertEqual(gen3.name, "Daftar")
        self.assertEqual(gen3.type_args[0].name, "Opsi")
        self.assertEqual(gen3.type_args[0].type_args[0].name, "u64")
        self.assertEqual(decls["gen3"].type_name, "Daftar<Opsi<u64>>")

        gen4 = decls["gen4"].type_expr
        self.assertEqual(decls["gen4"].type_name, "A<B<C<u8>>>")

        gen5 = decls["gen5"].type_expr
        self.assertIsInstance(gen5, ast.TypeOptional)
        self.assertIsInstance(gen5.inner, ast.TypeNamed)
        self.assertEqual(decls["gen5"].type_name, "Hasil<u64, u32>?")

        # Function pointer types
        for key in ("fn1", "fn2"):
            ft = decls[key].type_expr
            self.assertIsInstance(ft, ast.TypeFn)
            self.assertEqual(len(ft.param_types), 2)
            self.assertEqual([p.name for p in ft.param_types], ["u64", "u64"])
            self.assertEqual(ft.return_type.name, "u64")
            self.assertEqual(decls[key].type_name, "tugas(u64, u64): u64")

        # Dotted module class & legacy initialized decl
        self.assertIsInstance(decls["mod_cls"].type_expr, ast.TypeNamed)
        self.assertEqual(decls["mod_cls"].type_name, "Mod.Kelas")
        self.assertEqual(decls["legacy"].type_name, "bulat")
        self.assertEqual(decls["legacy"].value.value, 42)

    def test_literal_suffix_propagation(self):
        code = (
            "buat a = 0u8\n"
            "buat b = 0xB8000u64\n"
            "buat c = 3.14f32\n"
            "buat d = -128i8\n"
            "buat e = -9223372036854775808i64\n"
            "buat f = 42\n"
        )
        prog = _parse(code)
        vals = {s.name: s.value for s in prog.statements}
        self.assertEqual(vals["a"].suffix, "u8")
        self.assertEqual(vals["b"].value, 0xB8000)
        self.assertEqual(vals["b"].suffix, "u64")
        self.assertEqual(vals["c"].suffix, "f32")
        self.assertEqual(vals["d"].value, -128)
        self.assertEqual(vals["d"].suffix, "i8")
        self.assertEqual(vals["e"].value, -9223372036854775808)
        self.assertEqual(vals["e"].suffix, "i64")
        self.assertIsNone(vals["f"].suffix)

    # ------------------------------------------------------------ 2. Attributes
    def test_attributes_on_all_systems_declarations(self):
        code = (
            "@tataletak(c)\n"
            "@padat\n"
            "@sejajar(4096)\n"
            "struktur TabelHalaman {\n"
            "    entri: [u64; 512]\n"
            "}\n"
            "@milik\n"
            "struktur Pegangan { fd: i32 }\n"
            "@tataletak(c)\n"
            "gabungan Register {\n"
            "    penuh: u64,\n"
            "    byte: [u8; 8],\n"
            "}\n"
            "@tataletak(c)\n"
            "enum Mode { Inti = 0, Pengguna = 1 }\n"
            "@bagian(\".multiboot2\")\n"
            "@sejajar(8)\n"
            "statis tetap KEPALA: u32 = 0xE85250D6u32\n"
            "@masuk\n"
            "@tanpa_prolog\n"
            "@ekspor\n"
            "@konvensi(\"sysv\")\n"
            "@jika(arsitektur == \"x86_64\")\n"
            "tugas _mulai(): tak_kembali {\n"
            "    selama benar {}\n"
            "}\n"
            "@panik\n"
            "tugas penangan_panik(): tak_kembali {\n"
            "    selama benar {}\n"
            "}\n"
            "@interupsi\n"
            "tugas irq_timer(rangka: *u64) -> kosong {\n"
            "    kembalikan\n"
            "}\n"
        )
        prog = _parse(code)
        self.assertEqual(len(prog.statements), 8)

        s_tbl = prog.statements[0]
        self.assertIsInstance(s_tbl, ast.StructDecl)
        self.assertEqual([a.name for a in s_tbl.attrs], ["tataletak", "padat", "sejajar"])
        self.assertEqual(s_tbl.attrs[0].args[0].name, "c")
        self.assertEqual(s_tbl.attrs[1].args, [])
        self.assertEqual(s_tbl.attrs[2].args[0].value, 4096)

        s_own = prog.statements[1]
        self.assertEqual([a.name for a in s_own.attrs], ["milik"])

        u_reg = prog.statements[2]
        self.assertIsInstance(u_reg, ast.UnionDecl)
        self.assertEqual([a.name for a in u_reg.attrs], ["tataletak"])

        e_mode = prog.statements[3]
        self.assertIsInstance(e_mode, ast.EnumDecl)
        self.assertEqual([a.name for a in e_mode.attrs], ["tataletak"])

        st_hdr = prog.statements[4]
        self.assertIsInstance(st_hdr, ast.StaticDecl)
        self.assertTrue(st_hdr.is_const)
        self.assertEqual([a.name for a in st_hdr.attrs], ["bagian", "sejajar"])
        self.assertEqual(st_hdr.attrs[0].args[0].value, ".multiboot2")
        self.assertEqual(st_hdr.attrs[1].args[0].value, 8)

        fn_entry = prog.statements[5]
        self.assertIsInstance(fn_entry, ast.FnDecl)
        self.assertTrue(fn_entry.is_export)
        self.assertEqual(
            [a.name for a in fn_entry.attrs],
            ["masuk", "tanpa_prolog", "ekspor", "konvensi", "jika"],
        )
        self.assertEqual(fn_entry.attrs[3].args[0].value, "sysv")
        jika_arg = fn_entry.attrs[4].args[0]
        self.assertIsInstance(jika_arg, ast.Binary)
        self.assertEqual(jika_arg.op, "==")

        fn_panic = prog.statements[6]
        self.assertEqual([a.name for a in fn_panic.attrs], ["panik"])

        fn_irq = prog.statements[7]
        self.assertEqual([a.name for a in fn_irq.attrs], ["interupsi"])
        self.assertIsInstance(fn_irq.return_type_expr, ast.TypePrimitive)
        self.assertEqual(fn_irq.return_type, "kosong")

    # ------------------------------------------------------------ 3. Decls
    def test_struct_bitfields_union_enum_extern_export_static(self):
        code = (
            "struktur EntriHalaman<T> {\n"
            "    hadir: u64 : 1,\n"
            "    tulis: u64 : 1,\n"
            "    alamat: u64 : 40 = 0u64,\n"
            "    cadangan: T;\n"
            "}\n"
            "gabungan Nilai64 {\n"
            "    angka: u64\n"
            "    byte: [u8; 8]\n"
            "}\n"
            "enum Pesan<T> {\n"
            "    Kosong,\n"
            "    Kode = 1,\n"
            "    Isi(u32, T),\n"
            "    Paket { x: u16, y: u16 },\n"
            "}\n"
            "eksternal \"C\" {\n"
            "    tugas memset(dst: *u8, val: i32, n: usize): *u8;\n"
            "    tugas kprintf(fmt: *tetap u8, ...) -> i32\n"
            "}\n"
            "ekspor tugas tambah<T>(a: T, b: T) -> T {\n"
            "    kembalikan a + b\n"
            "}\n"
            "statis PENGHITUNG: u64 = 0u64\n"
            "statis tetap BATAS: usize = 4096usize\n"
            "statis BUFER: [u8; 64]\n"
        )
        prog = _parse(code)
        self.assertEqual(len(prog.statements), 8)

        # Struct with bitfields, default, generic param
        st = prog.statements[0]
        self.assertIsInstance(st, ast.StructDecl)
        self.assertEqual(st.name, "EntriHalaman")
        self.assertEqual(st.type_params, ["T"])
        self.assertEqual(len(st.fields), 4)
        self.assertEqual(st.fields[0].name, "hadir")
        self.assertEqual(st.fields[0].bit_width, 1)
        self.assertEqual(st.fields[2].name, "alamat")
        self.assertEqual(st.fields[2].bit_width, 40)
        self.assertEqual(st.fields[2].default_value.value, 0)
        self.assertEqual(st.fields[3].type_expr.name, "T")

        # Union
        un = prog.statements[1]
        self.assertIsInstance(un, ast.UnionDecl)
        self.assertEqual(un.name, "Nilai64")
        self.assertEqual([f.name for f in un.fields], ["angka", "byte"])

        # Enum (unit, discriminant, tuple, struct variants)
        en = prog.statements[2]
        self.assertIsInstance(en, ast.EnumDecl)
        self.assertEqual(en.name, "Pesan")
        self.assertEqual(en.type_params, ["T"])
        self.assertEqual(len(en.variants), 4)
        self.assertEqual(en.variants[0].name, "Kosong")
        self.assertIsNone(en.variants[0].discriminant)
        self.assertEqual(en.variants[1].name, "Kode")
        self.assertEqual(en.variants[1].discriminant.value, 1)
        self.assertEqual(en.variants[2].name, "Isi")
        self.assertEqual(len(en.variants[2].tuple_types), 2)
        self.assertEqual(en.variants[3].name, "Paket")
        self.assertEqual([f.name for f in en.variants[3].struct_fields], ["x", "y"])

        # Extern "C"
        ex = prog.statements[3]
        self.assertIsInstance(ex, ast.ExternDecl)
        self.assertEqual(ex.abi, "C")
        self.assertEqual(len(ex.decls), 2)
        fn_ms, fn_kp = ex.decls
        self.assertIsInstance(fn_ms, ast.ExternFnSig)
        self.assertEqual(fn_ms.name, "memset")
        self.assertEqual([p[0] for p in fn_ms.params], ["dst", "val", "n"])
        self.assertIsInstance(fn_ms.param_types["dst"], ast.TypePointer)
        self.assertIsInstance(fn_ms.return_type, ast.TypePointer)
        self.assertFalse(fn_ms.is_variadic)

        self.assertEqual(fn_kp.name, "kprintf")
        self.assertTrue(fn_kp.is_variadic)
        self.assertEqual(fn_kp.return_type.name, "i32")

        # Export generic function
        fn_add = prog.statements[4]
        self.assertIsInstance(fn_add, ast.FnDecl)
        self.assertTrue(fn_add.is_export)
        self.assertEqual(fn_add.name, "tambah")
        self.assertEqual(fn_add.type_params, ["T"])
        self.assertEqual(fn_add.param_types, {"a": "T", "b": "T"})
        self.assertEqual(fn_add.param_type_exprs["a"].name, "T")
        self.assertEqual(fn_add.return_type, "T")
        self.assertEqual(fn_add.return_type_expr.name, "T")

        # Statics
        s1, s2, s3 = prog.statements[5], prog.statements[6], prog.statements[7]
        self.assertIsInstance(s1, ast.StaticDecl)
        self.assertFalse(s1.is_const)
        self.assertEqual(s1.name, "PENGHITUNG")
        self.assertEqual(s1.value.value, 0)

        self.assertIsInstance(s2, ast.StaticDecl)
        self.assertTrue(s2.is_const)
        self.assertEqual(s2.name, "BATAS")
        self.assertEqual(s2.type_expr.name, "usize")

        self.assertIsInstance(s3, ast.StaticDecl)
        self.assertIsNone(s3.value)
        self.assertIsInstance(s3.type_expr, ast.TypeArray)

    # ------------------------------------------------------------ 4. Stmts
    def test_unsafe_defer_inline_asm_and_compile_assert(self):
        code = (
            "bahaya {\n"
            "    rakitan { \"outb %0, %1\" ; masukan(\"a\"(v), \"Nd\"(p)) ; rusak(\"memory\") }\n"
            "    rakitan {\n"
            "        \"inb %1, %0\"\n"
            "        keluaran(\"=a\"(hasil))\n"
            "        masukan(\"Nd\"(port))\n"
            "        rusak(\"memory\", \"cc\")\n"
            "    }\n"
            "}\n"
            "tunda {\n"
            "    tutup(fd)\n"
            "}\n"
            "tunda lepaskan(kunci)\n"
            "pastikan_kompilasi(ukuran(GerbangIDT) == 16, \"IDT harus 16 byte\")\n"
            "pastikan_kompilasi(sejajar(TabelHalaman) == 4096)\n"
        )
        prog = _parse(code)
        self.assertEqual(len(prog.statements), 5)

        ub = prog.statements[0]
        self.assertIsInstance(ub, ast.UnsafeBlock)
        self.assertEqual(len(ub.body.statements), 2)

        asm1 = ub.body.statements[0]
        self.assertIsInstance(asm1, ast.InlineAsmStmt)
        self.assertEqual(asm1.template, "outb %0, %1")
        self.assertEqual(asm1.outputs, [])
        self.assertEqual(len(asm1.inputs), 2)
        self.assertIsInstance(asm1.inputs[0], ast.AsmOperand)
        self.assertEqual(asm1.inputs[0].constraint, "a")
        self.assertEqual(asm1.inputs[0].expr.name, "v")
        self.assertEqual(asm1.inputs[1].constraint, "Nd")
        self.assertEqual(asm1.inputs[1].expr.name, "p")
        self.assertEqual(asm1.clobbers, ["memory"])
        self.assertTrue(asm1.is_volatile)

        asm2 = ub.body.statements[1]
        self.assertIsInstance(asm2, ast.InlineAsmStmt)
        self.assertEqual(asm2.template, "inb %1, %0")
        self.assertEqual(len(asm2.outputs), 1)
        self.assertEqual(asm2.outputs[0].constraint, "=a")
        self.assertEqual(asm2.outputs[0].expr.name, "hasil")
        self.assertEqual(len(asm2.inputs), 1)
        self.assertEqual(asm2.clobbers, ["memory", "cc"])

        d_blk = prog.statements[1]
        self.assertIsInstance(d_blk, ast.DeferStmt)
        self.assertTrue(d_blk.is_block)
        self.assertIsInstance(d_blk.body, ast.Block)

        d_stmt = prog.statements[2]
        self.assertIsInstance(d_stmt, ast.DeferStmt)
        self.assertFalse(d_stmt.is_block)
        self.assertIsInstance(d_stmt.body, ast.ExprStmt)

        ca1 = prog.statements[3]
        self.assertIsInstance(ca1, ast.CompileAssertStmt)
        self.assertIsInstance(ca1.condition, ast.Binary)
        self.assertEqual(ca1.message, "IDT harus 16 byte")

        ca2 = prog.statements[4]
        self.assertIsInstance(ca2, ast.CompileAssertStmt)
        self.assertIsNone(ca2.message)

    # ------------------------------------------------------------ 5. Exprs
    def test_systems_expressions_and_match_enum_patterns(self):
        code = (
            "buat vga = 0xB8000 sebagai *volatil u16\n"
            "buat sum = a + b sebagai u64\n"
            "buat cmp = x sebagai u64 < 10\n"
            "buat tern = flag sebagai logika ? 1 : 2\n"
            "buat opt_cast = ptr sebagai *u8?\n"
            "buat addr = &x\n"
            "buat raw = &x sebagai usize\n"
            "buat val = *ptr\n"
            "buat deref_cast = *ptr sebagai u64\n"
            "*ptr = 42\n"
            "*ptr += 1\n"
            "*(0xB8000 sebagai *volatil u16) = 0x0F41u16\n"
            "buat s2 = pindah s\n"
            "buat pt = Titik { x: 1, y: 2 }\n"
            "buat empty = Kosong {}\n"
            "buat ok = Hasil::Ok(10)\n"
            "buat unit = Status::Kosong\n"
            "buat pkt = Pesan::Data { kode: 1, isi: 2 }\n"
            "buat zeroes = [0u8; 512]\n"
            "buat s_ab = buf[0..16]\n"
            "buat s_to = buf[..16]\n"
            "buat s_from = buf[4..]\n"
            "buat s_all = buf[..]\n"
            "buat m = cocokkan res {\n"
            "    pola Hasil::Ok(v) => v\n"
            "    pola Hasil::Galat(e) => e\n"
            "    pola Warna::Merah | Warna::Biru => 1\n"
            "    pola Paket::Data { x, y } => x + y\n"
            "    pola Paket::Penuh { x: px, y: py } => px + py\n"
            "    lainnya => 0\n"
            "}\n"
        )
        prog = _parse(code)
        by_name = {s.name: s.value for s in prog.statements if isinstance(s, ast.LetDecl)}

        # CastExpr & precedence
        vga = by_name["vga"]
        self.assertIsInstance(vga, ast.CastExpr)
        self.assertEqual(vga.expr.value, 0xB8000)
        self.assertIsInstance(vga.target_type, ast.TypePointer)
        self.assertTrue(vga.target_type.is_volatile)

        # a + (b sebagai u64)
        sm = by_name["sum"]
        self.assertIsInstance(sm, ast.Binary)
        self.assertEqual(sm.op, "+")
        self.assertIsInstance(sm.right, ast.CastExpr)

        # (x sebagai u64) < 10
        cmp_e = by_name["cmp"]
        self.assertIsInstance(cmp_e, ast.Binary)
        self.assertEqual(cmp_e.op, "<")
        self.assertIsInstance(cmp_e.left, ast.CastExpr)

        # (flag sebagai logika) ? 1 : 2
        tern = by_name["tern"]
        self.assertIsInstance(tern, ast.Ternary)
        self.assertIsInstance(tern.condition, ast.CastExpr)
        self.assertIsInstance(tern.condition.target_type, ast.TypePrimitive)

        # ptr sebagai *u8?
        opt_c = by_name["opt_cast"]
        self.assertIsInstance(opt_c, ast.CastExpr)
        self.assertIsInstance(opt_c.target_type, ast.TypeOptional)

        # AddrOf, Deref, Cast interaction
        self.assertIsInstance(by_name["addr"], ast.AddrOfExpr)
        self.assertIsInstance(by_name["raw"], ast.CastExpr)
        self.assertIsInstance(by_name["raw"].expr, ast.AddrOfExpr)
        self.assertIsInstance(by_name["val"], ast.DerefExpr)
        self.assertIsInstance(by_name["deref_cast"], ast.CastExpr)
        self.assertIsInstance(by_name["deref_cast"].expr, ast.DerefExpr)

        # Deref assignments
        deref_assigns = [
            s.expr for s in prog.statements
            if isinstance(s, ast.ExprStmt) and isinstance(s.expr, ast.AssignExpr)
        ]
        self.assertEqual(len(deref_assigns), 3)
        self.assertIsInstance(deref_assigns[0].target, ast.DerefExpr)
        self.assertEqual(deref_assigns[0].op, "=")
        self.assertEqual(deref_assigns[0].value.value, 42)
        self.assertEqual(deref_assigns[1].op, "+=")
        self.assertIsInstance(deref_assigns[2].target.operand, ast.CastExpr)

        # MoveExpr
        mv = by_name["s2"]
        self.assertIsInstance(mv, ast.MoveExpr)
        self.assertEqual(mv.operand.name, "s")

        # StructInitExpr
        pt = by_name["pt"]
        self.assertIsInstance(pt, ast.StructInitExpr)
        self.assertEqual(pt.type_name, "Titik")
        self.assertEqual([(k, v.value) for k, v in pt.fields], [("x", 1), ("y", 2)])

        emp = by_name["empty"]
        self.assertIsInstance(emp, ast.StructInitExpr)
        self.assertEqual(emp.type_name, "Kosong")
        self.assertEqual(emp.fields, [])

        # EnumVariantExpr
        ok = by_name["ok"]
        self.assertIsInstance(ok, ast.EnumVariantExpr)
        self.assertEqual(ok.enum_name, "Hasil")
        self.assertEqual(ok.variant, "Ok")
        self.assertEqual(len(ok.args), 1)
        self.assertEqual(ok.args[0].value, 10)

        unit = by_name["unit"]
        self.assertIsInstance(unit, ast.EnumVariantExpr)
        self.assertEqual(unit.enum_name, "Status")
        self.assertEqual(unit.variant, "Kosong")
        self.assertEqual(unit.args, [])
        self.assertEqual(unit.named_args, [])

        pkt = by_name["pkt"]
        self.assertIsInstance(pkt, ast.EnumVariantExpr)
        self.assertEqual(pkt.enum_name, "Pesan")
        self.assertEqual(pkt.variant, "Data")
        self.assertEqual([(k, v.value) for k, v in pkt.named_args], [("kode", 1), ("isi", 2)])

        # ArrayRepeatExpr
        zr = by_name["zeroes"]
        self.assertIsInstance(zr, ast.ArrayRepeatExpr)
        self.assertEqual(zr.value.value, 0)
        self.assertEqual(zr.value.suffix, "u8")
        self.assertEqual(zr.count.value, 512)

        # SliceExpr variants
        s_ab = by_name["s_ab"]
        self.assertIsInstance(s_ab, ast.SliceExpr)
        self.assertEqual(s_ab.start.value, 0)
        self.assertEqual(s_ab.end.value, 16)

        s_to = by_name["s_to"]
        self.assertIsInstance(s_to, ast.SliceExpr)
        self.assertIsNone(s_to.start)
        self.assertEqual(s_to.end.value, 16)

        s_from = by_name["s_from"]
        self.assertIsInstance(s_from, ast.SliceExpr)
        self.assertEqual(s_from.start.value, 4)
        self.assertIsNone(s_from.end)

        s_all = by_name["s_all"]
        self.assertIsInstance(s_all, ast.SliceExpr)
        self.assertIsNone(s_all.start)
        self.assertIsNone(s_all.end)

        # Match enum destructuring patterns
        m = by_name["m"]
        self.assertIsInstance(m, ast.MatchExpr)
        self.assertEqual(len(m.arms), 6)

        p_ok = m.arms[0].patterns[0]
        self.assertEqual(p_ok.kind, "enum")
        self.assertEqual(p_ok.enum_name, "Hasil")
        self.assertEqual(p_ok.variant_name, "Ok")
        self.assertEqual(p_ok.bindings, ["v"])

        p_err = m.arms[1].patterns[0]
        self.assertEqual(p_err.kind, "enum")
        self.assertEqual(p_err.enum_name, "Hasil")
        self.assertEqual(p_err.variant_name, "Galat")
        self.assertEqual(p_err.bindings, ["e"])

        self.assertEqual(len(m.arms[2].patterns), 2)
        self.assertEqual(m.arms[2].patterns[0].variant_name, "Merah")
        self.assertEqual(m.arms[2].patterns[1].variant_name, "Biru")

        p_st = m.arms[3].patterns[0]
        self.assertEqual(p_st.kind, "enum")
        self.assertEqual(p_st.enum_name, "Paket")
        self.assertEqual(p_st.variant_name, "Data")
        self.assertEqual(p_st.bindings, ["x", "y"])

        p_ren = m.arms[4].patterns[0]
        self.assertEqual(p_ren.kind, "enum")
        self.assertEqual(p_ren.bindings, ["px", "py"])
        self.assertEqual(p_ren.value, {"x": "px", "y": "py"})

    def test_struct_literal_disambiguation_in_control_headers(self):
        code = (
            "jika kondisi { cetak(1) }\n"
            "jika kosong_ok {}\n"
            "selama jalan {}\n"
            "cocokkan x { pola 1 => 10, lainnya => 0 }\n"
            "untuk item dari koleksi {}\n"
            "tugas cek(a: bulat): bulat syarat a {\n"
            "    kembalikan a\n"
            "}\n"
            "jika (Titik { x: 1, y: 2 }).x == 1 { cetak(2) }\n"
        )
        prog = _parse(code)
        self.assertIsInstance(prog.statements[0], ast.IfStmt)
        self.assertIsInstance(prog.statements[0].condition, ast.Var)
        self.assertIsInstance(prog.statements[1], ast.IfStmt)
        self.assertIsInstance(prog.statements[1].condition, ast.Var)
        self.assertIsInstance(prog.statements[2], ast.WhileStmt)
        self.assertIsInstance(prog.statements[2].condition, ast.Var)
        self.assertIsInstance(prog.statements[3].expr, ast.MatchExpr)
        self.assertIsInstance(prog.statements[3].expr.subject, ast.Var)
        self.assertIsInstance(prog.statements[4], ast.ForInStmt)
        self.assertIsInstance(prog.statements[4].iterable, ast.Var)
        self.assertIsInstance(prog.statements[5], ast.FnDecl)
        self.assertIsInstance(prog.statements[5].syarat, ast.Var)
        # Parenthesized struct literal inside if condition MUST still work
        self.assertIsInstance(prog.statements[6], ast.IfStmt)
        self.assertIsInstance(prog.statements[6].condition.left.obj, ast.StructInitExpr)

    # ------------------------------------------------------------ 6. Collisions
    def test_contextual_keyword_no_collisions_regression(self):
        code = (
            "buat app = Layanan.baru()\n"
            "app.statis(\"/aset\", \"./public\")\n"
            "buat struktur = 1\n"
            "buat gabungan = 2\n"
            "buat enum = 3\n"
            "buat bahaya = 4\n"
            "buat tunda = 5\n"
            "buat rakitan = 6\n"
            "buat eksternal = 7\n"
            "buat ekspor = 8\n"
            "buat statis = 9\n"
            "buat volatil = 10\n"
            "buat pindah = 11\n"
            "buat pastikan_kompilasi = 12\n"
            "struktur = 100\n"
            "tunda = 200\n"
            "statis = 300\n"
            "pindah = 400\n"
            "jika bahaya { cetak(struktur + tunda + statis + pindah) }\n"
            "cetak(tunda(1), statis(2), pindah + 1, pindah & 1)\n"
        )
        prog = _parse(code)
        let_names = [s.name for s in prog.statements if isinstance(s, ast.LetDecl)]
        self.assertEqual(let_names, [
            "app", "struktur", "gabungan", "enum", "bahaya", "tunda",
            "rakitan", "eksternal", "ekspor", "statis", "volatil",
            "pindah", "pastikan_kompilasi",
        ])
        # Verify app.statis(...) parsed as method Call on Dot
        call_statis = prog.statements[1].expr
        self.assertIsInstance(call_statis, ast.Call)
        self.assertIsInstance(call_statis.callee, ast.Dot)
        self.assertEqual(call_statis.callee.name, "statis")

        # Verify `jika bahaya { ... }` parsed as IfStmt with Var("bahaya")
        if_stmt = prog.statements[18]
        self.assertIsInstance(if_stmt, ast.IfStmt)
        self.assertIsInstance(if_stmt.condition, ast.Var)
        self.assertEqual(if_stmt.condition.name, "bahaya")

    def test_backwards_compat_typechecker_untouched(self):
        code = (
            "kelas Titik2D {\n"
            "    buat x: bulat = 0\n"
            "    tugas baru(x: bulat) { ini.x = x }\n"
            "    tugas ambil(): bulat { kembalikan ini.x }\n"
            "}\n"
            "buat t: Titik2D = Titik2D(7)\n"
            "buat v: bulat = t.ambil()\n"
            "cetak(v)\n"
        )
        prog = _parse(code)
        diags = check_program(prog, "<compat>", code, strict=True)
        self.assertEqual(diags, [])

    def test_deep_generics_cast_edge_cases_and_attrs(self):
        code = (
            "buat g1: Hasil<Daftar<Opsi<u64>>, u32>\n"
            "buat g2: Hasil<Opsi<u64>, Opsi<u32>>\n"
            "buat g3: A<B<C<D<u8>>>>\n"
            "buat arr_expr: [u8; 4 * 1024]\n"
            "buat chained = a sebagai usize sebagai *volatil u32\n"
            "buat fn_cast = ptr sebagai tugas(u64, u64) -> u64\n"
            "buat arr_ptr = raw sebagai *tetap [u8; 16]\n"
            "buat sh = x sebagai u64 >> 8\n"
            "buat mask = x sebagai u64 & 0xFF\n"
            "jika x sebagai Ukuran < 10 { cetak(1) }\n"
            "@jika(arsitektur == \"x86_64\")\n"
            "eksternal \"C\" {\n"
            "    @konvensi(\"sysv\")\n"
            "    tugas tulis_serial(b: u8): kosong;\n"
            "    tugas henti()\n"
            "}\n"
            "@bagian(\".rodata\")\n"
            "tetap VERSI: u32 = 3u32\n"
            "tunda bahaya { *p = 0 }\n"
            "rakitan {\n"
            "    \"cli\"\n"
            "    \"hlt\"\n"
            "    tanpa_volatil\n"
            "}\n"
            "buat hasil_m = cocokkan kode {\n"
            "    pola Hasil::Ok(v) jika v > 0 => Titik { x: v, y: 1 }\n"
            "    pola Hasil::Ok(_) => Titik { x: 0, y: 0 }\n"
            "    lainnya => Titik { x: -1, y: -1 }\n"
            "}\n"
            "struktur adalah 1\n"
            "tunda jadi 5\n"
            "jika pindah maka cetak(1)\n"
        )
        prog = _parse(code)
        by_name = {s.name: s for s in prog.statements if isinstance(s, ast.LetDecl)}
        self.assertEqual(by_name["g1"].type_name, "Hasil<Daftar<Opsi<u64>>, u32>")
        self.assertEqual(by_name["g2"].type_name, "Hasil<Opsi<u64>, Opsi<u32>>")
        self.assertEqual(by_name["g3"].type_name, "A<B<C<D<u8>>>>")
        self.assertEqual(by_name["arr_expr"].type_name, "[u8; 4 * 1024]")

        # Chained casts
        ch = by_name["chained"].value
        self.assertIsInstance(ch, ast.CastExpr)
        self.assertIsInstance(ch.expr, ast.CastExpr)
        self.assertIsInstance(ch.target_type, ast.TypePointer)

        # Cast to fn ptr & array ptr
        self.assertIsInstance(by_name["fn_cast"].value.target_type, ast.TypeFn)
        self.assertIsInstance(by_name["arr_ptr"].value.target_type, ast.TypePointer)
        self.assertIsInstance(by_name["arr_ptr"].value.target_type.inner, ast.TypeArray)

        # Cast precedence with >> and &
        self.assertIsInstance(by_name["sh"].value, ast.Binary)
        self.assertEqual(by_name["sh"].value.op, ">>")
        self.assertIsInstance(by_name["sh"].value.left, ast.CastExpr)
        self.assertIsInstance(by_name["mask"].value, ast.Binary)
        self.assertEqual(by_name["mask"].value.op, "&")
        self.assertIsInstance(by_name["mask"].value.left, ast.CastExpr)

        # Named type cast followed by `< 10` backtracks cleanly
        if_named = prog.statements[9]
        self.assertIsInstance(if_named, ast.IfStmt)
        self.assertIsInstance(if_named.condition, ast.Binary)
        self.assertEqual(if_named.condition.op, "<")
        self.assertIsInstance(if_named.condition.left, ast.CastExpr)
        self.assertEqual(if_named.condition.left.target_type.name, "Ukuran")

        # Extern attrs & inner fn attrs
        ext = prog.statements[10]
        self.assertIsInstance(ext, ast.ExternDecl)
        self.assertEqual([a.name for a in ext.attrs], ["jika"])
        self.assertEqual([a.name for a in ext.decls[0].attrs], ["konvensi"])
        self.assertIsNone(ext.decls[1].return_type)

        # LetDecl attrs
        self.assertEqual([a.name for a in by_name["VERSI"].attrs], ["bagian"])

        # tunda bahaya { ... }
        defer_u = prog.statements[12]
        self.assertIsInstance(defer_u, ast.DeferStmt)
        self.assertFalse(defer_u.is_block)
        self.assertIsInstance(defer_u.body, ast.UnsafeBlock)

        # Multiline rakitan + tanpa_volatil
        asm_ml = prog.statements[13]
        self.assertIsInstance(asm_ml, ast.InlineAsmStmt)
        self.assertEqual(asm_ml.template, "cli\nhlt")
        self.assertFalse(asm_ml.is_volatile)

        # Match arm with guard, wildcard binding, & struct literal body
        mm = by_name["hasil_m"].value
        self.assertIsInstance(mm, ast.MatchExpr)
        self.assertIsNotNone(mm.arms[0].guard)
        self.assertIsInstance(mm.arms[0].body, ast.StructInitExpr)
        self.assertEqual(mm.arms[1].patterns[0].bindings, ["_"])

        # Paper-style contextual keywords didn't collide
        self.assertEqual(by_name["struktur"].value.value, 1)
        self.assertIsInstance(prog.statements[16].expr, ast.AssignExpr)
        self.assertEqual(prog.statements[16].expr.target.name, "tunda")
        self.assertIsInstance(prog.statements[17], ast.IfStmt)
        self.assertIsInstance(prog.statements[17].condition, ast.Var)
        self.assertEqual(prog.statements[17].condition.name, "pindah")

    def test_syntax_error_cases(self):
        bad_snippets = [
            "struktur S { a: u8 b: u8 }\n",
            "enum E { A B }\n",
            "buat p = Titik { x: 1 y: 2 }\n",
            "@padat\n123\n",
            "rakitan { \"nop\" ; salah(\"x\") }\n",
            "pastikan_kompilasi(1 == 1, 123)\n",
        ]
        for bad in bad_snippets:
            with self.subTest(bad=bad.strip()):
                with self.assertRaises(MohedeError) as ctx:
                    _parse(bad, "<bad-sys>")
                self.assertEqual(ctx.exception.kind, "Error Sintaks")

    def test_review_edge_cases_nested_ptrs_statis_ternary_match_and_layanan_statis(self):
        code = (
            # 1. Nested pointer types & nested derefs splitting POWER (`**`)
            "buat pp_t: **u8\n"
            "buat pp_const: **tetap u8\n"
            "buat ppp_t: ***u8\n"
            "buat cast_pp = raw sebagai **u8\n"
            "buat d2 = **pp\n"
            "buat d3 = ***ppp\n"
            "**pp = 42\n"
            "buat pow_v = 2 ** 3\n"
            # 2. Unannotated mutable `statis X = 0` + literal `Layanan.statis(...)`
            "statis X = 0\n"
            "Layanan.statis(\"/aset\", \"./public\")\n"
            "statis = 300\n"
            "statis(2)\n"
            "statis adalah 1\n"
            # 3. Ternary with unary/map/match starters after `sebagai` cast
            "buat t_deref = flag sebagai logika ? *p : 0\n"
            "buat t_deref2 = flag sebagai logika ? **pp : 0\n"
            "buat t_addr = flag sebagai logika ? &a : &b\n"
            "buat t_map = flag sebagai logika ? { a: 1 } : { a: 2 }\n"
            "buat t_match = flag sebagai logika ? cocokkan x { pola 1 => 1, lainnya => 2 } : 0\n"
            # 4. `cocokkan` with struct literals inside `jika` condition
            "jika cocokkan res { pola Hasil::Ok(v) => Titik { x: v, y: 1 }, lainnya => Titik { x: 0, y: 0 } }.x == 1 { cetak(1) }\n"
        )
        prog = _parse(code)
        by_let = {s.name: s for s in prog.statements if isinstance(s, ast.LetDecl)}

        # 1. Nested pointers & derefs
        pp_t = by_let["pp_t"].type_expr
        self.assertIsInstance(pp_t, ast.TypePointer)
        self.assertIsInstance(pp_t.inner, ast.TypePointer)
        self.assertEqual(pp_t.inner.inner.name, "u8")
        self.assertEqual(by_let["pp_t"].type_name, "**u8")

        pp_const = by_let["pp_const"].type_expr
        self.assertIsInstance(pp_const, ast.TypePointer)
        self.assertFalse(pp_const.is_const)
        self.assertIsInstance(pp_const.inner, ast.TypePointer)
        self.assertTrue(pp_const.inner.is_const)
        self.assertEqual(by_let["pp_const"].type_name, "**tetap u8")

        ppp_t = by_let["ppp_t"].type_expr
        self.assertIsInstance(ppp_t.inner.inner, ast.TypePointer)
        self.assertEqual(by_let["ppp_t"].type_name, "***u8")

        cast_pp = by_let["cast_pp"].value
        self.assertIsInstance(cast_pp, ast.CastExpr)
        self.assertIsInstance(cast_pp.target_type, ast.TypePointer)
        self.assertIsInstance(cast_pp.target_type.inner, ast.TypePointer)

        d2 = by_let["d2"].value
        self.assertIsInstance(d2, ast.DerefExpr)
        self.assertIsInstance(d2.operand, ast.DerefExpr)
        self.assertEqual(d2.operand.operand.name, "pp")

        d3 = by_let["d3"].value
        self.assertIsInstance(d3, ast.DerefExpr)
        self.assertIsInstance(d3.operand, ast.DerefExpr)
        self.assertIsInstance(d3.operand.operand, ast.DerefExpr)
        self.assertEqual(d3.operand.operand.operand.name, "ppp")

        assign_d2 = prog.statements[6].expr
        self.assertIsInstance(assign_d2, ast.AssignExpr)
        self.assertIsInstance(assign_d2.target, ast.DerefExpr)
        self.assertIsInstance(assign_d2.target.operand, ast.DerefExpr)
        self.assertEqual(assign_d2.value.value, 42)

        pow_v = by_let["pow_v"].value
        self.assertIsInstance(pow_v, ast.Binary)
        self.assertEqual(pow_v.op, "**")

        # 2. Unannotated mutable `statis X = 0` & zero collisions
        st_x = prog.statements[8]
        self.assertIsInstance(st_x, ast.StaticDecl)
        self.assertEqual(st_x.name, "X")
        self.assertIsNone(st_x.type_expr)
        self.assertFalse(st_x.is_const)
        self.assertEqual(st_x.value.value, 0)

        layanan_call = prog.statements[9].expr
        self.assertIsInstance(layanan_call, ast.Call)
        self.assertIsInstance(layanan_call.callee, ast.Dot)
        self.assertEqual(layanan_call.callee.obj.name, "Layanan")
        self.assertEqual(layanan_call.callee.name, "statis")

        self.assertIsInstance(prog.statements[10].expr, ast.AssignExpr)
        self.assertEqual(prog.statements[10].expr.target.name, "statis")
        self.assertIsInstance(prog.statements[11].expr, ast.Call)
        self.assertEqual(prog.statements[11].expr.callee.name, "statis")
        self.assertIsInstance(prog.statements[12], ast.LetDecl)
        self.assertEqual(prog.statements[12].name, "statis")

        # 3. Ternaries after `sebagai` casts
        for key, then_cls in [
            ("t_deref", ast.DerefExpr),
            ("t_deref2", ast.DerefExpr),
            ("t_addr", ast.AddrOfExpr),
            ("t_map", ast.MapLiteral),
            ("t_match", ast.MatchExpr),
        ]:
            tn = by_let[key].value
            self.assertIsInstance(tn, ast.Ternary, key)
            self.assertIsInstance(tn.condition, ast.CastExpr, key)
            self.assertIsInstance(tn.condition.target_type, ast.TypePrimitive, key)
            self.assertIsInstance(tn.then_expr, then_cls, key)

        # 4. Match with StructInitExpr inside `jika` condition
        if_match = prog.statements[-1]
        self.assertIsInstance(if_match, ast.IfStmt)
        self.assertIsInstance(if_match.condition, ast.Binary)
        self.assertEqual(if_match.condition.op, "==")
        self.assertIsInstance(if_match.condition.left, ast.Dot)
        match_in_cond = if_match.condition.left.obj
        self.assertIsInstance(match_in_cond, ast.MatchExpr)
        self.assertIsInstance(match_in_cond.arms[0].body, ast.StructInitExpr)
        self.assertIsInstance(match_in_cond.arms[1].body, ast.StructInitExpr)

    def test_optional_cast_before_control_blocks_vs_ternary_map_literal(self):
        code = (
            "jika x sebagai u64? { cetak(1) }\n"
            "jika x sebagai u64? {}\n"
            "buat y: u64 = 1\n"
            "saat p sebagai *u8? { cetak(1) }\n"
            "buat m = cocokkan v sebagai u64? { pola kosong => 0, lainnya => 1 }\n"
            "buat cm = cond ? cocokkan v sebagai u64? { pola kosong => 0, lainnya => 1 } : 2\n"
            "buat t1 = flag sebagai logika ? { a: 1 } : { a: 2 }\n"
            "buat t2 = flag sebagai logika ? {} : { a: 2 }\n"
            "buat t3 = flag sebagai logika ? { a: 1 }.a : 2\n"
            "buat t4 = flag sebagai logika ? { a: 1 }[\"a\"] : 2\n"
            "buat t5 = flag sebagai logika ? { a: 1 } == m : salah\n"
            "buat t6 = x sebagai u64? ? { a: 1 }.a : 2\n"
            "jika flag sebagai logika ? { a: 1 }.a : 2 { cetak(1) }\n"
            "jika flag sebagai logika ? { a: 1 }[\"a\"] : 2 { cetak(1) }\n"
            "jika flag sebagai logika ? { a: 1 } == m : salah { cetak(1) }\n"
        )
        prog = _parse(code)
        self.assertEqual(len(prog.statements), 15)

        # Control blocks preceded by optional cast `T? { ... }`
        if1 = prog.statements[0]
        self.assertIsInstance(if1, ast.IfStmt)
        self.assertIsInstance(if1.condition, ast.CastExpr)
        self.assertIsInstance(if1.condition.target_type, ast.TypeOptional)
        self.assertEqual(if1.condition.target_type.inner.name, "u64")
        self.assertEqual(len(if1.then_block.statements), 1)

        if2 = prog.statements[1]
        self.assertIsInstance(if2, ast.IfStmt)
        self.assertIsInstance(if2.condition, ast.CastExpr)
        self.assertIsInstance(if2.condition.target_type, ast.TypeOptional)
        self.assertEqual(if2.then_block.statements, [])

        # Next line typed let `buat y: u64 = 1` must not confuse `jika x sebagai u64? {}`
        self.assertIsInstance(prog.statements[2], ast.LetDecl)
        self.assertEqual(prog.statements[2].name, "y")

        wh = prog.statements[3]
        self.assertIsInstance(wh, ast.WhileStmt)
        self.assertIsInstance(wh.condition, ast.CastExpr)
        self.assertIsInstance(wh.condition.target_type, ast.TypeOptional)
        self.assertIsInstance(wh.condition.target_type.inner, ast.TypePointer)

        mm = prog.statements[4].value
        self.assertIsInstance(mm, ast.MatchExpr)
        self.assertIsInstance(mm.subject, ast.CastExpr)
        self.assertIsInstance(mm.subject.target_type, ast.TypeOptional)
        self.assertEqual(len(mm.arms), 2)

        # Match with optional cast subject inside outer ternary (`:` right after `}`)
        cm = prog.statements[5].value
        self.assertIsInstance(cm, ast.Ternary)
        self.assertIsInstance(cm.then_expr, ast.MatchExpr)
        self.assertIsInstance(cm.then_expr.subject, ast.CastExpr)
        self.assertIsInstance(cm.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(cm.else_expr.value, 2)

        # Ternary map literals after cast (direct, empty, .a, ["a"], == m, and double `? ?`)
        t1 = prog.statements[6].value
        self.assertIsInstance(t1, ast.Ternary)
        self.assertIsInstance(t1.condition.target_type, ast.TypePrimitive)
        self.assertIsInstance(t1.then_expr, ast.MapLiteral)
        self.assertEqual(len(t1.then_expr.pairs), 1)

        t2 = prog.statements[7].value
        self.assertIsInstance(t2, ast.Ternary)
        self.assertIsInstance(t2.then_expr, ast.MapLiteral)
        self.assertEqual(t2.then_expr.pairs, [])

        t3 = prog.statements[8].value
        self.assertIsInstance(t3, ast.Ternary)
        self.assertIsInstance(t3.then_expr, ast.Dot)
        self.assertIsInstance(t3.then_expr.obj, ast.MapLiteral)

        t4 = prog.statements[9].value
        self.assertIsInstance(t4, ast.Ternary)
        self.assertIsInstance(t4.then_expr, ast.Index)
        self.assertIsInstance(t4.then_expr.obj, ast.MapLiteral)

        t5 = prog.statements[10].value
        self.assertIsInstance(t5, ast.Ternary)
        self.assertIsInstance(t5.then_expr, ast.Binary)
        self.assertEqual(t5.then_expr.op, "==")
        self.assertIsInstance(t5.then_expr.left, ast.MapLiteral)

        t6 = prog.statements[11].value
        self.assertIsInstance(t6, ast.Ternary)
        self.assertIsInstance(t6.condition, ast.CastExpr)
        self.assertIsInstance(t6.condition.target_type, ast.TypeOptional)
        self.assertIsInstance(t6.then_expr, ast.Dot)
        self.assertIsInstance(t6.then_expr.obj, ast.MapLiteral)

        # Ternary with map literal + postfix/binary continuation INSIDE `jika` header
        for idx, then_cls in [(12, ast.Dot), (13, ast.Index), (14, ast.Binary)]:
            if_t = prog.statements[idx]
            self.assertIsInstance(if_t, ast.IfStmt)
            self.assertIsInstance(if_t.condition, ast.Ternary)
            self.assertIsInstance(if_t.condition.condition, ast.CastExpr)
            self.assertIsInstance(if_t.condition.condition.target_type, ast.TypePrimitive)
            self.assertIsInstance(if_t.condition.then_expr, then_cls)
            self.assertEqual(len(if_t.then_block.statements), 1)

    def test_speculative_question_ternary_disambiguation(self):
        # 1. Ternary with complex map expressions inside `jika` headers
        if_ternary_cases = [
            (
                "jika flag sebagai logika ? { a: 1 } == { a: 1 } : salah { cetak(1) }\n",
                ast.Binary, "==", ast.Literal,
            ),
            (
                "jika flag sebagai logika ? { a: 1 } ?? {} : { a: 2 } { cetak(1) }\n",
                ast.Binary, "??", ast.MapLiteral,
            ),
            (
                "jika flag sebagai logika ? { a, b } : m { cetak(1) }\n",
                ast.MapLiteral, None, ast.Var,
            ),
            (
                "jika flag sebagai logika ? { a: 1 } ==\n m : salah { cetak(1) }\n",
                ast.Binary, "==", ast.Literal,
            ),
        ]
        for snippet, then_cls, expected_op, else_cls in if_ternary_cases:
            with self.subTest(snippet=snippet):
                prog = _parse(snippet)
                self.assertEqual(len(prog.statements), 1)
                if_s = prog.statements[0]
                self.assertIsInstance(if_s, ast.IfStmt)
                self.assertIsInstance(if_s.condition, ast.Ternary)
                self.assertIsInstance(if_s.condition.condition, ast.CastExpr)
                self.assertIsInstance(if_s.condition.condition.target_type, ast.TypePrimitive)
                self.assertEqual(if_s.condition.condition.target_type.name, "logika")
                self.assertIsInstance(if_s.condition.then_expr, then_cls)
                if expected_op is not None:
                    self.assertEqual(if_s.condition.then_expr.op, expected_op)
                self.assertIsInstance(if_s.condition.else_expr, else_cls)
                self.assertEqual(len(if_s.then_block.statements), 1)

        # 2. Optional cast `T? { ... }` followed by next-line ternary expressions
        opt_if_nextline_cases = [
            ("jika x sebagai u64? {}\n*p = cond ? 1 : 2\n", 0, ast.AssignExpr),
            ("jika x sebagai u64? { x }\n*p = cond ? 1 : 2\n", 1, ast.AssignExpr),
            ("jika x sebagai u64? {}\n(cond) ? 1 : 2\n", 0, ast.Ternary),
            ("jika x sebagai u64? {}\n[1, 2][0] ? 1 : 2\n", 0, ast.Ternary),
            ("jika x sebagai u64? {}\n-a ? 1 : 2\n", 0, ast.Ternary),
        ]
        for snippet, body_len, second_expr_cls in opt_if_nextline_cases:
            with self.subTest(snippet=snippet):
                prog = _parse(snippet)
                self.assertEqual(len(prog.statements), 2)
                if_s = prog.statements[0]
                self.assertIsInstance(if_s, ast.IfStmt)
                self.assertIsInstance(if_s.condition, ast.CastExpr)
                self.assertIsInstance(if_s.condition.target_type, ast.TypeOptional)
                self.assertEqual(if_s.condition.target_type.inner.name, "u64")
                self.assertEqual(len(if_s.then_block.statements), body_len)
                self.assertIsInstance(prog.statements[1], ast.ExprStmt)
                self.assertIsInstance(prog.statements[1].expr, second_expr_cls)

        # 3. Optional cast followed by binary operators whose tokens also start unary exprs
        binop_cases = [
            ("buat y = x sebagai u64? * 2\n", "*", True),
            ("buat y = x sebagai u64? & 1\n", "&", True),
            ("buat y = x sebagai u64? ** 2\n", "**", True),
            ("buat y = x sebagai u64 ** 2\n", "**", False),
        ]
        for snippet, op, expect_opt in binop_cases:
            with self.subTest(snippet=snippet):
                prog = _parse(snippet)
                self.assertEqual(len(prog.statements), 1)
                val = prog.statements[0].value
                self.assertIsInstance(val, ast.Binary)
                self.assertEqual(val.op, op)
                self.assertIsInstance(val.left, ast.CastExpr)
                if expect_opt:
                    self.assertIsInstance(val.left.target_type, ast.TypeOptional)
                    self.assertEqual(val.left.target_type.inner.name, "u64")
                else:
                    self.assertIsInstance(val.left.target_type, ast.TypePrimitive)
                    self.assertEqual(val.left.target_type.name, "u64")

        # 4. Nested ternaries & empty match inside outer ternary / `jika`
        nested_code = (
            "buat nt_mul = cond ? x sebagai u64? * 2 : 3\n"
            "buat nt_and = cond ? x sebagai u64? & 1 : 3\n"
            "buat nt_pow = cond ? x sebagai u64? ** 2 : 3\n"
            "buat nt_inner = cond ? x sebagai u64 ? *p : 0 : 3\n"
            "buat nt_deep = c1 ? x sebagai u64 ? y sebagai u64? * 2 : 3 : 4\n"
            "buat empty_m_tern = cond ? cocokkan v sebagai u64? {} : 2\n"
            "jika cond ? cocokkan v sebagai u64? {} : 2 { cetak(1) }\n"
            "buat cm_tern_subj = cond ? cocokkan v sebagai u64 ? {} : { a: 1 } { pola _ => 1 } : 2\n"
            "buat dbl_q_deref = x sebagai u64? ? *p : 0\n"
            "buat cast_add_tern = a sebagai u64? + b sebagai u64 ? 1 : 2\n"
        )
        prog = _parse(nested_code)
        self.assertEqual(len(prog.statements), 10)
        by_name = {s.name: s.value for s in prog.statements if isinstance(s, ast.LetDecl)}

        for key, op in [("nt_mul", "*"), ("nt_and", "&"), ("nt_pow", "**")]:
            tn = by_name[key]
            self.assertIsInstance(tn, ast.Ternary, key)
            self.assertIsInstance(tn.then_expr, ast.Binary, key)
            self.assertEqual(tn.then_expr.op, op, key)
            self.assertIsInstance(tn.then_expr.left, ast.CastExpr, key)
            self.assertIsInstance(tn.then_expr.left.target_type, ast.TypeOptional, key)
            self.assertEqual(tn.else_expr.value, 3, key)

        nt_inner = by_name["nt_inner"]
        self.assertIsInstance(nt_inner, ast.Ternary)
        self.assertIsInstance(nt_inner.then_expr, ast.Ternary)
        self.assertIsInstance(nt_inner.then_expr.condition, ast.CastExpr)
        self.assertIsInstance(nt_inner.then_expr.condition.target_type, ast.TypePrimitive)
        self.assertIsInstance(nt_inner.then_expr.then_expr, ast.DerefExpr)
        self.assertEqual(nt_inner.else_expr.value, 3)

        nt_deep = by_name["nt_deep"]
        self.assertIsInstance(nt_deep, ast.Ternary)
        self.assertIsInstance(nt_deep.then_expr, ast.Ternary)
        self.assertIsInstance(nt_deep.then_expr.then_expr, ast.Binary)
        self.assertEqual(nt_deep.then_expr.then_expr.op, "*")
        self.assertIsInstance(nt_deep.then_expr.then_expr.left.target_type, ast.TypeOptional)
        self.assertEqual(nt_deep.then_expr.else_expr.value, 3)
        self.assertEqual(nt_deep.else_expr.value, 4)

        empty_m = by_name["empty_m_tern"]
        self.assertIsInstance(empty_m, ast.Ternary)
        self.assertIsInstance(empty_m.then_expr, ast.MatchExpr)
        self.assertIsInstance(empty_m.then_expr.subject, ast.CastExpr)
        self.assertIsInstance(empty_m.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(empty_m.then_expr.arms, [])
        self.assertEqual(empty_m.else_expr.value, 2)

        if_empty_m = prog.statements[6]
        self.assertIsInstance(if_empty_m, ast.IfStmt)
        self.assertIsInstance(if_empty_m.condition, ast.Ternary)
        self.assertIsInstance(if_empty_m.condition.then_expr, ast.MatchExpr)
        self.assertEqual(if_empty_m.condition.then_expr.arms, [])
        self.assertEqual(len(if_empty_m.then_block.statements), 1)

        cm_ts = by_name["cm_tern_subj"]
        self.assertIsInstance(cm_ts, ast.Ternary)
        self.assertIsInstance(cm_ts.then_expr, ast.MatchExpr)
        self.assertIsInstance(cm_ts.then_expr.subject, ast.Ternary)
        self.assertIsInstance(cm_ts.then_expr.subject.condition, ast.CastExpr)
        self.assertIsInstance(cm_ts.then_expr.subject.condition.target_type, ast.TypePrimitive)
        self.assertEqual(len(cm_ts.then_expr.arms), 1)
        self.assertEqual(cm_ts.else_expr.value, 2)

        dbl_q = by_name["dbl_q_deref"]
        self.assertIsInstance(dbl_q, ast.Ternary)
        self.assertIsInstance(dbl_q.condition, ast.CastExpr)
        self.assertIsInstance(dbl_q.condition.target_type, ast.TypeOptional)
        self.assertIsInstance(dbl_q.then_expr, ast.DerefExpr)

        cat = by_name["cast_add_tern"]
        self.assertIsInstance(cat, ast.Ternary)
        self.assertIsInstance(cat.condition, ast.Binary)
        self.assertEqual(cat.condition.op, "+")
        self.assertIsInstance(cat.condition.left.target_type, ast.TypeOptional)
        self.assertIsInstance(cat.condition.right.target_type, ast.TypePrimitive)

    def test_newline_struct_fields_and_outer_ternary_empty_match_regression(self):
        # 1. Newline-separated struct & enum-variant fields ending in `sebagai T?`
        struct_src = (
            "buat s = Titik {\n"
            "    a: x sebagai u64?\n"
            "    b: 2\n"
            "}\n"
            "buat e = E::V {\n"
            "    a: x sebagai u64?\n"
            "    b: 2\n"
            "}\n"
        )
        prog = _parse(struct_src)
        self.assertEqual(len(prog.statements), 2)

        s_val = prog.statements[0].value
        self.assertIsInstance(s_val, ast.StructInitExpr)
        self.assertEqual(s_val.type_name, "Titik")
        self.assertEqual([k for k, _ in s_val.fields], ["a", "b"])
        self.assertIsInstance(s_val.fields[0][1], ast.CastExpr)
        self.assertIsInstance(s_val.fields[0][1].target_type, ast.TypeOptional)
        self.assertEqual(s_val.fields[0][1].target_type.inner.name, "u64")
        self.assertEqual(s_val.fields[1][1].value, 2)

        e_val = prog.statements[1].value
        self.assertIsInstance(e_val, ast.EnumVariantExpr)
        self.assertEqual(e_val.enum_name, "E")
        self.assertEqual(e_val.variant, "V")
        self.assertEqual([k for k, _ in e_val.named_args], ["a", "b"])
        self.assertIsInstance(e_val.named_args[0][1], ast.CastExpr)
        self.assertIsInstance(e_val.named_args[0][1].target_type, ast.TypeOptional)
        self.assertEqual(e_val.named_args[1][1].value, 2)

        # 2. Empty `cocokkan` with optional-cast subject inside outer ternary in `jika`/`saat`/paper blocks
        p_if = _parse("jika cond ? cocokkan v sebagai u64? {} : 2 {}\n")
        self.assertEqual(len(p_if.statements), 1)
        self.assertIsInstance(p_if.statements[0], ast.IfStmt)
        self.assertIsInstance(p_if.statements[0].condition, ast.Ternary)
        self.assertIsInstance(p_if.statements[0].condition.then_expr, ast.MatchExpr)
        self.assertIsInstance(p_if.statements[0].condition.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(p_if.statements[0].condition.then_expr.arms, [])
        self.assertEqual(p_if.statements[0].condition.else_expr.value, 2)
        self.assertEqual(p_if.statements[0].then_block.statements, [])

        p_while = _parse("saat cond ? cocokkan v sebagai u64? {} : 2 {}\n")
        self.assertEqual(len(p_while.statements), 1)
        self.assertIsInstance(p_while.statements[0], ast.WhileStmt)
        self.assertIsInstance(p_while.statements[0].condition, ast.Ternary)
        self.assertIsInstance(p_while.statements[0].condition.then_expr, ast.MatchExpr)
        self.assertIsInstance(p_while.statements[0].condition.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(p_while.statements[0].condition.then_expr.arms, [])
        self.assertEqual(p_while.statements[0].condition.else_expr.value, 2)

        p_paper_if = _parse(
            "jika flag\n"
            "    buat x = cond ? cocokkan v sebagai u64? {} : 2\n"
            "selesai\n"
        )
        self.assertEqual(len(p_paper_if.statements), 1)
        self.assertIsInstance(p_paper_if.statements[0], ast.IfStmt)
        inner_let = p_paper_if.statements[0].then_block.statements[0]
        self.assertIsInstance(inner_let, ast.LetDecl)
        self.assertIsInstance(inner_let.value, ast.Ternary)
        self.assertIsInstance(inner_let.value.then_expr, ast.MatchExpr)
        self.assertIsInstance(inner_let.value.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(inner_let.value.then_expr.arms, [])
        self.assertEqual(inner_let.value.else_expr.value, 2)

        p_pola_call = _parse(
            "buat x = cond ? cocokkan v sebagai u64? {} : 2\n"
            "pola(1)\n"
        )
        self.assertEqual(len(p_pola_call.statements), 2)
        self.assertIsInstance(p_pola_call.statements[0], ast.LetDecl)
        self.assertIsInstance(p_pola_call.statements[0].value, ast.Ternary)
        self.assertIsInstance(p_pola_call.statements[0].value.then_expr, ast.MatchExpr)
        self.assertIsInstance(p_pola_call.statements[0].value.then_expr.subject.target_type, ast.TypeOptional)
        self.assertIsInstance(p_pola_call.statements[1].expr, ast.Call)
        self.assertEqual(p_pola_call.statements[1].expr.callee.name, "pola")

        p_paper_match = _parse(
            "jika flag\n"
            "    buat x = cond ? cocokkan v sebagai u64?\n"
            "    selesai\n"
            "    : 2\n"
            "selesai\n"
        )
        self.assertEqual(len(p_paper_match.statements), 1)
        pm_let = p_paper_match.statements[0].then_block.statements[0]
        self.assertIsInstance(pm_let, ast.LetDecl)
        self.assertIsInstance(pm_let.value, ast.Ternary)
        self.assertIsInstance(pm_let.value.then_expr, ast.MatchExpr)
        self.assertIsInstance(pm_let.value.then_expr.subject.target_type, ast.TypeOptional)
        self.assertEqual(pm_let.value.then_expr.arms, [])
        self.assertEqual(pm_let.value.else_expr.value, 2)

        # 3. Real ternary match subject with postfix/binary tail inside outer ternary
        p_tail = _parse(
            "buat r1 = cond ? cocokkan v sebagai u64 ? 1 : 2 { pola _ => 10 } + 5 : 2\n"
            "buat r2 = cond ? cocokkan v sebagai u64 ? 1 : 2 { pola _ => Titik { x: 1 } }.x == 1 : salah\n"
            "buat r3 = cond ? cocokkan a ? v sebagai u64? * 2 : 3 { pola _ => 1 } : 2\n"
            "buat r4 = cond ? cocokkan a ? v sebagai u64 ? 1 : 2 : 3 { pola _ => 1 } : 2\n"
        )
        self.assertEqual(len(p_tail.statements), 4)
        r = {s.name: s.value for s in p_tail.statements}
        self.assertIsInstance(r["r1"].then_expr, ast.Binary)
        self.assertIsInstance(r["r1"].then_expr.left, ast.MatchExpr)
        self.assertIsInstance(r["r1"].then_expr.left.subject, ast.Ternary)
        self.assertIsInstance(r["r2"].then_expr, ast.Binary)
        self.assertIsInstance(r["r2"].then_expr.left, ast.Dot)
        self.assertIsInstance(r["r2"].then_expr.left.obj.subject, ast.Ternary)
        self.assertIsInstance(r["r3"].then_expr.subject.then_expr, ast.Binary)
        self.assertIsInstance(r["r3"].then_expr.subject.then_expr.left.target_type, ast.TypeOptional)
        self.assertIsInstance(r["r4"].then_expr.subject.then_expr, ast.Ternary)
        self.assertIsInstance(r["r4"].then_expr.subject.then_expr.condition.target_type, ast.TypePrimitive)

    def test_audit_fixes_generics_perf_fn_cast_multiline_shorthand_ast(self):
        import time

        # 1. Stray `>>` in generic type params/args must fail (no `_pending_gt` leak)
        for bad in (
            "buat x: A<u8>>\n",
            "struktur S<T>> { a: u8 }\n",
            "buat x: Hasil<u64, u32>>\n",
            "buat x = a sebagai A<u8>>> 1\n",
        ):
            with self.subTest(bad_generic=bad.strip()):
                with self.assertRaises(MohedeError) as ctx:
                    _parse(bad, "<bad-gen>")
                self.assertEqual(ctx.exception.kind, "Error Sintaks")

        p_shift = _parse(
            "buat s1 = a sebagai A<u8> >> 1\n"
            "buat s2 = a sebagai A<B<u8>> >> 1\n"
        )
        self.assertEqual(len(p_shift.statements), 2)
        self.assertIsInstance(p_shift.statements[0].value, ast.Binary)
        self.assertEqual(p_shift.statements[0].value.op, ">>")
        self.assertEqual(p_shift.statements[0].value.left.target_type.name, "A")
        self.assertIsInstance(p_shift.statements[1].value, ast.Binary)
        self.assertEqual(p_shift.statements[1].value.op, ">>")
        self.assertEqual(
            ast.type_expr_to_str(p_shift.statements[1].value.left.target_type),
            "A<B<u8>>",
        )

        # 2. 60x chained optional casts must not blow up O(N^3) or hit RecursionError
        chain60 = " + ".join(["a sebagai u64?"] * 60)
        t0 = time.perf_counter()
        p60 = _parse(f"buat x = {chain60}\n")
        dt = time.perf_counter() - t0
        self.assertEqual(len(p60.statements), 1)
        self.assertIsInstance(p60.statements[0].value, ast.Binary)
        self.assertLess(dt, 0.5, f"60x optional-cast chain too slow: {dt:.3f}s")

        p60_tern = _parse(f"buat x = {chain60} + flag ? 1 : 2\n")
        self.assertEqual(len(p60_tern.statements), 1)
        self.assertIsInstance(p60_tern.statements[0].value, ast.Ternary)

        p60_next = _parse(f"buat x = {chain60}\nbuat y = flag ? 1 : 2\n")
        self.assertEqual(len(p60_next.statements), 2)
        self.assertIsInstance(p60_next.statements[0].value, ast.Binary)
        self.assertIsInstance(p60_next.statements[1].value, ast.Ternary)

        # 3. `TypeFn` must not steal ternary `:` inside ternary `then` branch
        p_fn = _parse(
            "buat r1 = cond ? ptr sebagai tugas(u64) : alt\n"
            "buat r2 = cond ? ptr sebagai tugas(u64): u64 : alt\n"
            "buat r3 = cond ? ptr sebagai tugas(u64) -> u64 : alt\n"
            "buat r4 = cond ? ptr sebagai tugas(u64) : alt ? 1 : 2\n"
            "buat r5 = ptr sebagai tugas(u64): u64\n"
        )
        fn_map = {s.name: s.value for s in p_fn.statements}
        self.assertIsInstance(fn_map["r1"], ast.Ternary)
        self.assertIsInstance(fn_map["r1"].then_expr, ast.CastExpr)
        self.assertIsInstance(fn_map["r1"].then_expr.target_type, ast.TypeFn)
        self.assertIsNone(fn_map["r1"].then_expr.target_type.return_type)
        self.assertEqual(fn_map["r1"].else_expr.name, "alt")

        self.assertIsInstance(fn_map["r2"].then_expr.target_type.return_type, ast.TypePrimitive)
        self.assertEqual(fn_map["r2"].then_expr.target_type.return_type.name, "u64")
        self.assertEqual(fn_map["r2"].else_expr.name, "alt")

        self.assertEqual(fn_map["r3"].then_expr.target_type.return_type.name, "u64")
        self.assertEqual(fn_map["r3"].else_expr.name, "alt")

        self.assertIsNone(fn_map["r4"].then_expr.target_type.return_type)
        self.assertIsInstance(fn_map["r4"].else_expr, ast.Ternary)

        self.assertIsInstance(fn_map["r5"], ast.CastExpr)
        self.assertEqual(fn_map["r5"].target_type.return_type.name, "u64")

        # 4. Speculative generic cast backtracking in call/list args vs valid generic cast
        p_gen_expr = _parse(
            "cek(a sebagai Ukuran < b, c > d)\n"
            "buat arr = [a sebagai Ukuran < b, c > d]\n"
            "cek(a sebagai Hasil<u64, u32>, d)\n"
            "jika a sebagai Opsi<u64> { cetak(1) }\n"
        )
        self.assertEqual(len(p_gen_expr.statements), 4)
        call1 = p_gen_expr.statements[0].expr
        self.assertIsInstance(call1, ast.Call)
        self.assertEqual(len(call1.args), 2)
        self.assertIsInstance(call1.args[0], ast.Binary)
        self.assertEqual(call1.args[0].op, "<")
        self.assertEqual(call1.args[0].left.target_type.name, "Ukuran")
        self.assertEqual(call1.args[0].left.target_type.type_args, [])
        self.assertIsInstance(call1.args[1], ast.Binary)
        self.assertEqual(call1.args[1].op, ">")

        arr_lit = p_gen_expr.statements[1].value
        self.assertIsInstance(arr_lit, ast.ListLiteral)
        self.assertEqual(len(arr_lit.elements), 2)
        self.assertEqual(arr_lit.elements[0].op, "<")
        self.assertEqual(arr_lit.elements[1].op, ">")

        call2 = p_gen_expr.statements[2].expr
        self.assertEqual(len(call2.args), 2)
        self.assertEqual(ast.type_expr_to_str(call2.args[0].target_type), "Hasil<u64, u32>")

        if_gen = p_gen_expr.statements[3]
        self.assertIsInstance(if_gen, ast.IfStmt)
        self.assertEqual(ast.type_expr_to_str(if_gen.condition.target_type), "Opsi<u64>")

        # 5. Multiline ternary after cast
        p_ml = _parse(
            "buat x = flag sebagai logika ?\n"
            "    1 :\n"
            "    2\n"
            "jika flag sebagai logika ?\n"
            "    { a: 1 } :\n"
            "    { a: 2 }\n"
            "{ cetak(1) }\n"
        )
        self.assertEqual(len(p_ml.statements), 2)
        self.assertIsInstance(p_ml.statements[0].value, ast.Ternary)
        self.assertEqual(p_ml.statements[0].value.then_expr.value, 1)
        self.assertEqual(p_ml.statements[0].value.else_expr.value, 2)
        self.assertIsInstance(p_ml.statements[1], ast.IfStmt)
        self.assertIsInstance(p_ml.statements[1].condition, ast.Ternary)

        # 6. Struct literal shorthand & rejecting hard-keyword shorthand
        p_sh = _parse(
            "buat p = Titik { x, y }\n"
            "buat p1 = Titik { x }\n"
            "buat p2 = Titik { x: 1, y }\n"
            "buat p3 = Pesan::Data { x, y }\n"
        )
        sh = {s.name: s.value for s in p_sh.statements}
        self.assertIsInstance(sh["p"], ast.StructInitExpr)
        self.assertEqual([(k, v.name) for k, v in sh["p"].fields], [("x", "x"), ("y", "y")])
        self.assertIsInstance(sh["p1"], ast.StructInitExpr)
        self.assertEqual([(k, v.name) for k, v in sh["p1"].fields], [("x", "x")])
        self.assertIsInstance(sh["p2"], ast.StructInitExpr)
        self.assertEqual(sh["p2"].fields[1][1].name, "y")
        self.assertIsInstance(sh["p3"], ast.EnumVariantExpr)
        self.assertEqual([(k, v.name) for k, v in sh["p3"].named_args], [("x", "x"), ("y", "y")])

        with self.assertRaises(MohedeError) as ctx_kw:
            _parse("buat bad = Titik { x: 1, jika }\n", "<bad-kw>")
        self.assertEqual(ctx_kw.exception.kind, "Error Sintaks")

        # 7. Keyword field/variant names in `cocokkan` patterns & multi-`::` paths
        p_kw_enum = _parse(
            "buat ev = Mod::Status::kosong\n"
            "buat m = cocokkan p {\n"
            "    pola Pesan::Data { dari: s } => s\n"
            "    pola Mod::Status::kosong => 0\n"
            "    lainnya => 1\n"
            "}\n"
        )
        ev = p_kw_enum.statements[0].value
        self.assertIsInstance(ev, ast.EnumVariantExpr)
        self.assertEqual(ev.enum_name, "Mod::Status")
        self.assertEqual(ev.variant, "kosong")

        mm = p_kw_enum.statements[1].value
        pat0 = mm.arms[0].patterns[0]
        self.assertEqual(pat0.kind, "enum")
        self.assertEqual(pat0.value, {"dari": "s"})
        self.assertEqual(pat0.bindings, ["s"])
        pat1 = mm.arms[1].patterns[0]
        self.assertEqual(pat1.enum_name, "Mod::Status")
        self.assertEqual(pat1.variant_name, "kosong")

        with self.assertRaises(MohedeError) as ctx_pat:
            _parse("buat bad = cocokkan p { pola Pesan::Data { dari } => 0 }\n", "<bad-pat>")
        self.assertEqual(ctx_pat.exception.kind, "Error Sintaks")

        # 8. Canonical `type_expr_to_str` parenthesization & `_const_expr_to_str`
        p_ast = _parse(
            "buat p_opt: *(u8?)\n"
            "buat opt_p: *u8?\n"
            "buat opt_fn: (tugas(u64): u64)?\n"
            "buat fn_opt: tugas(u64): u64?\n"
            "buat p_fn: *(tugas(u64): u64)\n"
            "buat buf1: [u8; ukuran(Header)]\n"
            "buat buf2: [u8; Mod.UKURAN * 2]\n"
            "buat buf3: [u8; Batas::Maks]\n"
        )
        td = {s.name: s for s in p_ast.statements}
        self.assertEqual(td["p_opt"].type_name, "*(u8?)")
        self.assertEqual(td["opt_p"].type_name, "*u8?")
        self.assertNotEqual(td["p_opt"].type_name, td["opt_p"].type_name)
        self.assertEqual(td["opt_fn"].type_name, "(tugas(u64): u64)?")
        self.assertEqual(td["fn_opt"].type_name, "tugas(u64): u64?")
        self.assertNotEqual(td["opt_fn"].type_name, td["fn_opt"].type_name)
        self.assertEqual(td["p_fn"].type_name, "*(tugas(u64): u64)")
        self.assertEqual(td["buf1"].type_name, "[u8; ukuran(Header)]")
        self.assertEqual(td["buf2"].type_name, "[u8; Mod.UKURAN * 2]")
        self.assertEqual(td["buf3"].type_name, "[u8; Batas::Maks]")

    def test_round2_quality_fixes_brackets_prescan_struct_defaults_and_fn_return_colon(self):
        import time

        # 1. `_generic_depth` & `_pending_gt` must reset inside bracketed type constructs
        for bad in (
            "buat x: A<(B<u8>>)\n",
            "buat x: A<&[B<u8>>]\n",
            "buat x: A<&tetap [B<u8>>]\n",
            "buat x: A<[B<u8>>; 4]\n",
            "buat x: A<tugas(B<u8>>)\n",
            "buat x: A<tugas(a: B<u8>>)\n",
            "buat x: A<(B<C<u8>>>)\n",
        ):
            with self.subTest(bad_bracketed_generic=bad.strip()):
                with self.assertRaises(MohedeError) as ctx:
                    _parse(bad, "<bad-bracket-gen>")
                self.assertEqual(ctx.exception.kind, "Error Sintaks")

        p_valid_nested = _parse(
            "buat v1: A<(B<u8>)>\n"
            "buat v2: A<&[B<u8>]>\n"
            "buat v3: A<[B<u8>; 4]>\n"
            "buat v4: A<tugas(B<u8>)>\n"
            "buat v5: A<B<C<u8>>>\n"
            "buat v6: A<tugas(u64): B<u8>>\n"
            "buat v7: A<[B<C<u8>>; a sebagai D<E<u8>> >> 1]>\n"
        )
        vn = {s.name: s for s in p_valid_nested.statements}
        self.assertEqual(vn["v1"].type_name, "A<B<u8>>")
        self.assertEqual(vn["v2"].type_name, "A<&[B<u8>]>")
        self.assertEqual(vn["v3"].type_name, "A<[B<u8>; 4]>")
        self.assertEqual(vn["v4"].type_name, "A<tugas(B<u8>)>")
        self.assertEqual(vn["v5"].type_name, "A<B<C<u8>>>")
        self.assertEqual(vn["v6"].type_name, "A<tugas(u64): B<u8>>")
        v7_arr = vn["v7"].type_expr.type_args[0]
        self.assertIsInstance(v7_arr, ast.TypeArray)
        self.assertEqual(ast.type_expr_to_str(v7_arr.elem), "B<C<u8>>")
        self.assertIsInstance(v7_arr.length, ast.Binary)
        self.assertEqual(v7_arr.length.op, ">>")
        self.assertIsInstance(v7_arr.length.left, ast.CastExpr)
        self.assertEqual(ast.type_expr_to_str(v7_arr.length.left.target_type), "D<E<u8>>")

        # 2. `_has_enough_ternary_colons` false-negative elimination & perf
        p_prescan = _parse(
            "buat x1 = flag sebagai logika ? ptr sebagai *tetap u8 : alt\n"
            "buat x2 = flag sebagai logika ? s sebagai &tetap [u8] : alt\n"
            "buat x3 = flag sebagai logika ? Layanan.buat() : alt\n"
            "buat x4 = flag sebagai logika ? Status::kembalikan : alt\n"
            "buat x5 = flag sebagai logika ? a sebagai Hasil<u64, u32>? : b\n"
            "buat x6 = flag sebagai logika ? ptr sebagai tugas(u64) : alt\n"
            "buat x7 = flag sebagai logika ? ptr sebagai tugas(u64): u64? : alt\n"
            "buat x8 = flag sebagai logika ? klien { cetak(1) } : alt\n"
            "buat x9 = flag sebagai logika ? tugas(a) => a + 1 : alt\n"
            "buat x10 = flag sebagai logika ? cocokkan v\n"
            "    pola a jika a > 0 => 1;\n"
            "    lainnya => 2\n"
            "selesai\n"
            ": 0\n"
        )
        px = {s.name: s.value for s in p_prescan.statements}
        for key in ("x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9", "x10"):
            self.assertIsInstance(px[key], ast.Ternary, key)
            self.assertIsInstance(px[key].condition, ast.CastExpr, key)
            self.assertIsInstance(px[key].condition.target_type, ast.TypePrimitive, key)
            self.assertEqual(px[key].condition.target_type.name, "logika", key)

        self.assertIsInstance(px["x1"].then_expr, ast.CastExpr)
        self.assertIsInstance(px["x1"].then_expr.target_type, ast.TypePointer)
        self.assertTrue(px["x1"].then_expr.target_type.is_const)
        self.assertEqual(px["x1"].else_expr.name, "alt")

        self.assertIsInstance(px["x2"].then_expr, ast.CastExpr)
        self.assertIsInstance(px["x2"].then_expr.target_type, ast.TypeSlice)
        self.assertTrue(px["x2"].then_expr.target_type.is_const)
        self.assertEqual(px["x2"].else_expr.name, "alt")

        self.assertIsInstance(px["x3"].then_expr, ast.Call)
        self.assertIsInstance(px["x3"].then_expr.callee, ast.Dot)
        self.assertEqual(px["x3"].then_expr.callee.name, "buat")

        self.assertIsInstance(px["x4"].then_expr, ast.EnumVariantExpr)
        self.assertEqual(px["x4"].then_expr.enum_name, "Status")
        self.assertEqual(px["x4"].then_expr.variant, "kembalikan")

        self.assertIsInstance(px["x5"].then_expr, ast.CastExpr)
        self.assertIsInstance(px["x5"].then_expr.target_type, ast.TypeOptional)
        self.assertEqual(ast.type_expr_to_str(px["x5"].then_expr.target_type), "Hasil<u64, u32>?")
        self.assertEqual(px["x5"].else_expr.name, "b")

        self.assertIsInstance(px["x6"].then_expr, ast.CastExpr)
        self.assertIsInstance(px["x6"].then_expr.target_type, ast.TypeFn)
        self.assertIsNone(px["x6"].then_expr.target_type.return_type)

        self.assertIsInstance(px["x7"].then_expr, ast.CastExpr)
        self.assertIsInstance(px["x7"].then_expr.target_type, ast.TypeFn)
        self.assertIsInstance(px["x7"].then_expr.target_type.return_type, ast.TypeOptional)

        self.assertIsInstance(px["x8"].then_expr, ast.ClientBlock)
        self.assertIsInstance(px["x9"].then_expr, ast.Lambda)
        self.assertIsInstance(px["x10"].then_expr, ast.MatchExpr)
        self.assertEqual(px["x10"].else_expr.value, 0)

        chain60 = " + ".join(["a sebagai u64?"] * 60)
        t0 = time.perf_counter()
        p60 = _parse(f"buat x = {chain60}\n")
        dt = time.perf_counter() - t0
        self.assertEqual(len(p60.statements), 1)
        self.assertIsInstance(p60.statements[0].value, ast.Binary)
        self.assertLess(dt, 0.05, f"60x optional-cast chain regressed: {dt * 1000:.2f}ms")

        # 3. `struktur` field default-value & bit-width newline regression
        p_struct = _parse(
            "struktur S {\n"
            "    ptr: *u8? = 0 sebagai *u8?\n"
            "    len: u64\n"
            "}\n"
            "struktur S2 {\n"
            "    val: u64 = flag sebagai logika ? 1 : 2\n"
            "    bw: u64 : N sebagai u64?\n"
            "    tail: u64\n"
            "}\n"
        )
        self.assertEqual(len(p_struct.statements), 2)
        st1 = p_struct.statements[0]
        self.assertIsInstance(st1, ast.StructDecl)
        self.assertEqual([f.name for f in st1.fields], ["ptr", "len"])
        self.assertIsInstance(st1.fields[0].default_value, ast.CastExpr)
        self.assertIsInstance(st1.fields[0].default_value.target_type, ast.TypeOptional)
        self.assertIsInstance(st1.fields[0].default_value.target_type.inner, ast.TypePointer)
        self.assertEqual(st1.fields[0].default_value.target_type.inner.inner.name, "u8")
        self.assertEqual(st1.fields[1].type_expr.name, "u64")
        self.assertIsNone(st1.fields[1].default_value)

        st2 = p_struct.statements[1]
        self.assertEqual([f.name for f in st2.fields], ["val", "bw", "tail"])
        self.assertIsInstance(st2.fields[0].default_value, ast.Ternary)
        self.assertIsInstance(st2.fields[1].bit_width, ast.CastExpr)
        self.assertIsInstance(st2.fields[1].bit_width.target_type, ast.TypeOptional)
        self.assertEqual(st2.fields[2].type_expr.name, "u64")

        # 4. Simplified `_colon_starts_fn_return_type()` exact check
        p_fn_colon = _parse(
            "buat f1 = cond ? ptr sebagai tugas(u64) : alt\n"
            "buat f2 = cond ? ptr sebagai tugas(u64) : flag sebagai logika ? -1 : 1\n"
            "buat f3 = cond ? ptr sebagai tugas(u64) : flag sebagai logika ? *p : 1\n"
            "buat f4 = cond ? ptr sebagai tugas(u64): u64 : alt\n"
            "buat f5 = cond ? ptr sebagai tugas(u64): u64? : alt\n"
            "buat f6 = cond ? ptr sebagai tugas(u64): *tetap u8 : alt\n"
            "buat f7 = c1 ? c2 ? ptr sebagai tugas(u64) : alt : 3\n"
            "buat f8 = c1 ? c2 ? ptr sebagai tugas(u64): u64? : alt : 3\n"
            "buat f9 = cond ? ptr sebagai tugas(u64): tugas(u8): u8 : alt\n"
        )
        fc = {s.name: s.value for s in p_fn_colon.statements}

        for key in ("f1", "f2", "f3"):
            self.assertIsInstance(fc[key], ast.Ternary, key)
            self.assertIsInstance(fc[key].then_expr, ast.CastExpr, key)
            self.assertIsInstance(fc[key].then_expr.target_type, ast.TypeFn, key)
            self.assertIsNone(fc[key].then_expr.target_type.return_type, key)
        self.assertEqual(fc["f1"].else_expr.name, "alt")

        self.assertIsInstance(fc["f2"].else_expr, ast.Ternary)
        self.assertIsInstance(fc["f2"].else_expr.condition, ast.CastExpr)
        self.assertEqual(fc["f2"].else_expr.condition.target_type.name, "logika")
        self.assertIsInstance(fc["f2"].else_expr.then_expr, ast.Unary)
        self.assertEqual(fc["f2"].else_expr.else_expr.value, 1)

        self.assertIsInstance(fc["f3"].else_expr, ast.Ternary)
        self.assertIsInstance(fc["f3"].else_expr.condition, ast.CastExpr)
        self.assertIsInstance(fc["f3"].else_expr.then_expr, ast.DerefExpr)
        self.assertEqual(fc["f3"].else_expr.else_expr.value, 1)

        self.assertIsInstance(fc["f4"].then_expr.target_type.return_type, ast.TypePrimitive)
        self.assertEqual(fc["f4"].then_expr.target_type.return_type.name, "u64")
        self.assertEqual(fc["f4"].else_expr.name, "alt")

        self.assertIsInstance(fc["f5"].then_expr.target_type.return_type, ast.TypeOptional)
        self.assertEqual(fc["f5"].then_expr.target_type.return_type.inner.name, "u64")
        self.assertEqual(fc["f5"].else_expr.name, "alt")

        self.assertIsInstance(fc["f6"].then_expr.target_type.return_type, ast.TypePointer)
        self.assertTrue(fc["f6"].then_expr.target_type.return_type.is_const)
        self.assertEqual(fc["f6"].then_expr.target_type.return_type.inner.name, "u8")
        self.assertEqual(fc["f6"].else_expr.name, "alt")

        self.assertIsInstance(fc["f7"].then_expr, ast.Ternary)
        self.assertIsNone(fc["f7"].then_expr.then_expr.target_type.return_type)
        self.assertEqual(fc["f7"].then_expr.else_expr.name, "alt")
        self.assertEqual(fc["f7"].else_expr.value, 3)

        self.assertIsInstance(fc["f8"].then_expr, ast.Ternary)
        self.assertIsInstance(fc["f8"].then_expr.then_expr.target_type.return_type, ast.TypeOptional)
        self.assertEqual(fc["f8"].then_expr.else_expr.name, "alt")
        self.assertEqual(fc["f8"].else_expr.value, 3)

        self.assertIsInstance(fc["f9"].then_expr.target_type.return_type, ast.TypeFn)
        self.assertEqual(fc["f9"].then_expr.target_type.return_type.return_type.name, "u8")
        self.assertEqual(fc["f9"].else_expr.name, "alt")

    def test_round3_quality_fixes_prescan_tetap_newline_and_fn_return_disambiguation(self):
        import time

        # 1. Fix 1: 60x chained optional casts followed by 60 typed `tetap` declarations
        #    must parse in < 50ms with zero RecursionError
        chain60 = " + ".join(["a sebagai u64?"] * 60)
        tetap60 = "".join(f"tetap t{i}: u64 = {i}\n" for i in range(60))
        src_tetap60 = f"buat x = {chain60}\n{tetap60}"
        t0 = time.perf_counter()
        p_tetap60 = _parse(src_tetap60, "<tetap-60>")
        dt_tetap = time.perf_counter() - t0
        self.assertEqual(len(p_tetap60.statements), 61)
        self.assertIsInstance(p_tetap60.statements[0], ast.LetDecl)
        self.assertIsInstance(p_tetap60.statements[0].value, ast.Binary)
        for i in range(60):
            st = p_tetap60.statements[i + 1]
            self.assertIsInstance(st, ast.LetDecl)
            self.assertTrue(st.is_const)
            self.assertEqual(st.name, f"t{i}")
            self.assertEqual(st.type_name, "u64")
            self.assertEqual(st.value.value, i)
        self.assertLess(
            dt_tetap, 0.05,
            f"60x optional-cast + 60 tetap too slow: {dt_tetap * 1000:.2f}ms",
        )

        # Also verify 60x optional casts followed by 60 typed `statis` declarations
        statis60 = "".join(f"statis s{i}: u64 = {i}\n" for i in range(60))
        t0 = time.perf_counter()
        p_statis60 = _parse(f"buat x = {chain60}\n{statis60}", "<statis-60>")
        dt_statis = time.perf_counter() - t0
        self.assertEqual(len(p_statis60.statements), 61)
        self.assertIsInstance(p_statis60.statements[0].value, ast.Binary)
        self.assertIsInstance(p_statis60.statements[1], ast.StaticDecl)
        self.assertLess(
            dt_statis, 0.25,
            f"60x optional-cast + 60 statis too slow: {dt_statis * 1000:.2f}ms",
        )

        # All valid qualifier / member / multiline prescan cases remain intact
        p_f1 = _parse(
            "buat q1 = flag sebagai logika ? ptr sebagai *tetap u8 : alt\n"
            "buat q2 = flag sebagai logika ? s sebagai &tetap [u8] : alt\n"
            "buat q3 = flag sebagai logika ? ptr sebagai *volatil tetap u8 : alt\n"
            "buat q4 = flag sebagai logika ? ptr sebagai **tetap u8 : alt\n"
            "buat q5 = flag sebagai logika ? Layanan.buat() : alt\n"
            "buat q6 = flag sebagai logika ? Status::kembalikan : alt\n"
            "buat q7 = flag sebagai logika ? obj.tetap : alt\n"
            "buat q8 = flag sebagai logika ? Status::tetap : alt\n"
            "buat q9 = flag sebagai logika ? a sebagai Hasil<u64, u32>? : b\n"
            "buat q10 = flag sebagai logika ?\n"
            "    1 :\n"
            "    2\n"
            "buat q11 = flag sebagai logika ?\n"
            "    1\n"
            "    : 2\n"
        )
        qf = {s.name: s.value for s in p_f1.statements}
        for key in (f"q{i}" for i in range(1, 12)):
            self.assertIsInstance(qf[key], ast.Ternary, key)
            self.assertIsInstance(qf[key].condition, ast.CastExpr, key)
            self.assertEqual(qf[key].condition.target_type.name, "logika", key)
        self.assertTrue(qf["q1"].then_expr.target_type.is_const)
        self.assertTrue(qf["q2"].then_expr.target_type.is_const)
        self.assertTrue(qf["q3"].then_expr.target_type.is_const)
        self.assertTrue(qf["q3"].then_expr.target_type.is_volatile)
        self.assertTrue(qf["q4"].then_expr.target_type.inner.is_const)
        self.assertEqual(qf["q5"].then_expr.callee.name, "buat")
        self.assertEqual(qf["q6"].then_expr.variant, "kembalikan")
        self.assertEqual(qf["q7"].then_expr.name, "tetap")
        self.assertEqual(qf["q8"].then_expr.variant, "tetap")
        self.assertEqual(ast.type_expr_to_str(qf["q9"].then_expr.target_type), "Hasil<u64, u32>?")
        self.assertEqual(qf["q10"].then_expr.value, 1)
        self.assertEqual(qf["q10"].else_expr.value, 2)
        self.assertEqual(qf["q11"].then_expr.value, 1)
        self.assertEqual(qf["q11"].else_expr.value, 2)

        # 2. Fix 2: All 14+ torture cases for `_colon_starts_fn_return_type()`
        # Case 1: TypeFn return type inside `cocokkan` subject inside ternary `then`
        p1 = _parse("buat x = cond ? cocokkan ptr sebagai tugas(u64): u64 { pola _ => 1 } : 2\n")
        t1 = p1.statements[0].value
        self.assertIsInstance(t1, ast.Ternary)
        self.assertIsInstance(t1.then_expr, ast.MatchExpr)
        self.assertIsInstance(t1.then_expr.subject, ast.CastExpr)
        self.assertIsInstance(t1.then_expr.subject.target_type, ast.TypeFn)
        self.assertEqual(t1.then_expr.subject.target_type.return_type.name, "u64")
        self.assertEqual(t1.else_expr.value, 2)

        # Case 2: Struct field default with nested ternary + TypeFn without return type
        p2 = _parse(
            "struktur S {\n"
            "    f: u64 = c1 ? c2 ? ptr sebagai tugas(u64) : alt : 0\n"
            "    g: u64\n"
            "}\n"
        )
        s2 = p2.statements[0]
        self.assertIsInstance(s2, ast.StructDecl)
        self.assertEqual([f.name for f in s2.fields], ["f", "g"])
        f_def = s2.fields[0].default_value
        self.assertIsInstance(f_def, ast.Ternary)
        self.assertIsInstance(f_def.then_expr, ast.Ternary)
        self.assertIsNone(f_def.then_expr.then_expr.target_type.return_type)
        self.assertEqual(f_def.then_expr.else_expr.name, "alt")
        self.assertEqual(f_def.else_expr.value, 0)

        # Case 3: Ternary else branch is a typed Lambda
        p3 = _parse("buat x = cond ? ptr sebagai tugas(u64) : tugas(a: u64): u64 { kembalikan a }\n")
        t3 = p3.statements[0].value
        self.assertIsInstance(t3, ast.Ternary)
        self.assertIsNone(t3.then_expr.target_type.return_type)
        self.assertIsInstance(t3.else_expr, ast.Lambda)
        self.assertEqual(t3.else_expr.return_type, "u64")

        # Case 4: Ternary else branch is a cast-condition ternary
        p4 = _parse("buat x = cond ? ptr sebagai tugas(u64) : flag sebagai logika ? -1 : 1\n")
        t4 = p4.statements[0].value
        self.assertIsInstance(t4, ast.Ternary)
        self.assertIsNone(t4.then_expr.target_type.return_type)
        self.assertIsInstance(t4.else_expr, ast.Ternary)
        self.assertEqual(t4.else_expr.else_expr.value, 1)

        # Case 5: TypeFn with primitive return type inside ternary
        p5 = _parse("buat x = cond ? ptr sebagai tugas(u64): u64 : alt\n")
        t5 = p5.statements[0].value
        self.assertIsInstance(t5, ast.Ternary)
        self.assertEqual(t5.then_expr.target_type.return_type.name, "u64")
        self.assertEqual(t5.else_expr.name, "alt")

        # Case 6: TypeFn return type followed by equality comparison before ternary ':'
        p6 = _parse("buat x = cond ? ptr sebagai tugas(u64): u64 == kosong : salah\n")
        t6 = p6.statements[0].value
        self.assertIsInstance(t6, ast.Ternary)
        self.assertIsInstance(t6.then_expr, ast.Binary)
        self.assertEqual(t6.then_expr.op, "==")
        self.assertIsInstance(t6.then_expr.left, ast.CastExpr)
        self.assertEqual(t6.then_expr.left.target_type.return_type.name, "u64")
        self.assertIsNone(t6.then_expr.right.value)
        self.assertEqual(t6.else_expr.value, False)

        # Case 7: TypeFn return type followed by chained `sebagai usize` before ternary ':'
        p7 = _parse("buat x = cond ? ptr sebagai tugas(u64): u64 sebagai usize : 0\n")
        t7 = p7.statements[0].value
        self.assertIsInstance(t7, ast.Ternary)
        self.assertIsInstance(t7.then_expr, ast.CastExpr)
        self.assertEqual(t7.then_expr.target_type.name, "usize")
        self.assertIsInstance(t7.then_expr.expr, ast.CastExpr)
        self.assertEqual(t7.then_expr.expr.target_type.return_type.name, "u64")
        self.assertEqual(t7.else_expr.value, 0)

        # Case 8: TypeFn optional return type `u64?`
        p8 = _parse("buat x = cond ? ptr sebagai tugas(u64): u64? : alt\n")
        t8 = p8.statements[0].value
        self.assertIsInstance(t8, ast.Ternary)
        self.assertIsInstance(t8.then_expr.target_type.return_type, ast.TypeOptional)
        self.assertEqual(t8.then_expr.target_type.return_type.inner.name, "u64")
        self.assertEqual(t8.else_expr.name, "alt")

        # Case 9: TypeFn pointer return type `*tetap u8`
        p9 = _parse("buat x = cond ? ptr sebagai tugas(u64): *tetap u8 : alt\n")
        t9 = p9.statements[0].value
        self.assertIsInstance(t9, ast.Ternary)
        self.assertIsInstance(t9.then_expr.target_type.return_type, ast.TypePointer)
        self.assertTrue(t9.then_expr.target_type.return_type.is_const)
        self.assertEqual(t9.else_expr.name, "alt")

        # Case 10: TypeFn optional return type followed by `?? fallback` before ternary ':'
        p10 = _parse("buat x = cond ? ptr sebagai tugas(u64): u64? ?? fallback : alt\n")
        t10 = p10.statements[0].value
        self.assertIsInstance(t10, ast.Ternary)
        self.assertIsInstance(t10.then_expr, ast.Binary)
        self.assertEqual(t10.then_expr.op, "??")
        self.assertIsInstance(t10.then_expr.left, ast.CastExpr)
        self.assertIsInstance(t10.then_expr.left.target_type.return_type, ast.TypeOptional)
        self.assertEqual(t10.then_expr.right.name, "fallback")
        self.assertEqual(t10.else_expr.name, "alt")

        # Case 11: Map literal value with nested ternary + TypeFn without return type
        p11 = _parse("buat m = { a: c1 ? c2 ? ptr sebagai tugas(u64) : alt : 0, b: 1 }\n")
        m11 = p11.statements[0].value
        self.assertIsInstance(m11, ast.MapLiteral)
        self.assertEqual(len(m11.pairs), 2)
        v11 = m11.pairs[0][1]
        self.assertIsInstance(v11, ast.Ternary)
        self.assertIsInstance(v11.then_expr, ast.Ternary)
        self.assertIsNone(v11.then_expr.then_expr.target_type.return_type)
        self.assertEqual(v11.then_expr.else_expr.name, "alt")
        self.assertEqual(v11.else_expr.value, 0)

        # Case 12: Nested ternary with another ternary in outer else
        p12 = _parse("buat x = c1 ? c2 ? ptr sebagai tugas(u64) : alt : c3 ? 1 : 2\n")
        t12 = p12.statements[0].value
        self.assertIsInstance(t12, ast.Ternary)
        self.assertIsInstance(t12.then_expr, ast.Ternary)
        self.assertIsNone(t12.then_expr.then_expr.target_type.return_type)
        self.assertEqual(t12.then_expr.else_expr.name, "alt")
        self.assertIsInstance(t12.else_expr, ast.Ternary)
        self.assertEqual(t12.else_expr.else_expr.value, 2)

        # Case 13: TypeFn return type `*volatil u8` and `*volatil tetap u8`
        p13 = _parse(
            "buat x = cond ? ptr sebagai tugas(u64): *volatil u8 : alt\n"
            "buat y = cond ? ptr sebagai tugas(u64): *volatil tetap u8 : alt\n"
        )
        t13a = p13.statements[0].value
        self.assertIsInstance(t13a, ast.Ternary)
        self.assertIsInstance(t13a.then_expr.target_type.return_type, ast.TypePointer)
        self.assertTrue(t13a.then_expr.target_type.return_type.is_volatile)
        self.assertEqual(t13a.then_expr.target_type.return_type.inner.name, "u8")
        self.assertEqual(t13a.else_expr.name, "alt")
        t13b = p13.statements[1].value
        self.assertTrue(t13b.then_expr.target_type.return_type.is_volatile)
        self.assertTrue(t13b.then_expr.target_type.return_type.is_const)
        self.assertEqual(t13b.else_expr.name, "alt")

        # Case 14: TypeFn generic multi-arg return type `Hasil<u64, u32>` vs call-arg `<` comparison
        p14 = _parse(
            "buat x = cond ? ptr sebagai tugas(u64): Hasil<u64, u32> : alt\n"
            "cek(cond ? ptr sebagai tugas(u64): Hasil<u64, u32> : alt, 1)\n"
            "cek(cond ? ptr sebagai tugas(u64) : a < b, c > d)\n"
            "buat y = c1 ? cocokkan c2 ? ptr sebagai tugas(u64) : alt { pola _ => 1 } : 2\n"
            "buat z = c1 ? cocokkan c2 ? ptr sebagai tugas(u64): u64 : alt { pola _ => 1 } : 2\n"
        )
        t14a = p14.statements[0].value
        self.assertIsInstance(t14a, ast.Ternary)
        self.assertEqual(ast.type_expr_to_str(t14a.then_expr.target_type.return_type), "Hasil<u64, u32>")
        self.assertEqual(t14a.else_expr.name, "alt")

        c14b = p14.statements[1].expr
        self.assertEqual(len(c14b.args), 2)
        self.assertEqual(
            ast.type_expr_to_str(c14b.args[0].then_expr.target_type.return_type),
            "Hasil<u64, u32>",
        )
        self.assertEqual(c14b.args[0].else_expr.name, "alt")

        c14c = p14.statements[2].expr
        self.assertEqual(len(c14c.args), 2)
        self.assertIsInstance(c14c.args[0], ast.Ternary)
        self.assertIsNone(c14c.args[0].then_expr.target_type.return_type)
        self.assertIsInstance(c14c.args[0].else_expr, ast.Binary)
        self.assertEqual(c14c.args[0].else_expr.op, "<")
        self.assertIsInstance(c14c.args[1], ast.Binary)
        self.assertEqual(c14c.args[1].op, ">")

        t14y = p14.statements[3].value
        self.assertIsInstance(t14y.then_expr, ast.MatchExpr)
        self.assertIsInstance(t14y.then_expr.subject, ast.Ternary)
        self.assertIsNone(t14y.then_expr.subject.then_expr.target_type.return_type)
        self.assertEqual(t14y.then_expr.subject.else_expr.name, "alt")
        self.assertEqual(t14y.else_expr.value, 2)

        t14z = p14.statements[4].value
        self.assertIsInstance(t14z.then_expr, ast.MatchExpr)
        self.assertIsInstance(t14z.then_expr.subject, ast.Ternary)
        self.assertEqual(t14z.then_expr.subject.then_expr.target_type.return_type.name, "u64")
        self.assertEqual(t14z.then_expr.subject.else_expr.name, "alt")
        self.assertEqual(t14z.else_expr.value, 2)


if __name__ == "__main__":
    unittest.main()

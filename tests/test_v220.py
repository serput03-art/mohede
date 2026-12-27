"""Pengujian TDD Mohede v2.2.0:
- Gaya Kertas Ramah Anak (bebas titik koma `;` & `{ }` opsional, kata kontekstual tanpa bentrokan).
- Paritas Interpreter vs Native C++23 `.exe`, TypeChecker `--ketat`, LSP, JS Transpiler, Formatter `rapikan`, REPL.
- Regresi penuh untuk seluruh 37 bug yang ditambal pada audit v2.2.0.
- Sinkronisasi 4 lapis & Ekstensi VS Code v2.2.0.
"""

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__
from mohede.errors import MohedeError
from mohede.interpreter import Interpreter
from mohede.lexer import Lexer
from mohede.lsp import LspServer
from mohede.parser import Parser
from mohede.transpiler import UnsupportedFeature, transpile_program
from mohede.transpiler_js import transpile_js_block
from mohede.typechecker import check_program

_CLI_SPEC = importlib.util.spec_from_file_location("mohede_cli_v220", ROOT / "mohede.py")
_CLI = importlib.util.module_from_spec(_CLI_SPEC)
_CLI_SPEC.loader.exec_module(_CLI)


def _parse(src, filename="<test>"):
    return Parser(Lexer(src, filename).tokenize(), filename, src).parse()


def _run_interp(src, filename="<test>"):
    buf = io.StringIO()
    interp = Interpreter()
    with contextlib.redirect_stdout(buf):
        interp.run_source(src, filename)
    return buf.getvalue()


def _run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _compile_and_run_native(src, source_path=None):
    prog = _parse(src, str(source_path or "<native>"))
    cpp = transpile_program(prog, source_path=source_path)
    with tempfile.TemporaryDirectory() as td:
        exe = Path(td) / ("prog.exe" if sys.platform.startswith("win") else "prog")
        _CLI._compile_cpp_code(cpp, exe)
        res = subprocess.run(
            [str(exe)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return res


class TestNilaiCadangan(unittest.TestCase):
    PROGRAM = """
buat jikaKosong = 8
buat n = 0
tulis n++ jikaKosong n++
tulis n, kosong ?? kosong jikaKosong jikaKosong
tulis salah ?? benar, ("" ?? "x") == "", panjang([] ?? [1])
tulis 0 atau 7, 1 dan 2, [] dan 5
tulis 0 dan n++, 1 atau n++
tulis n
tulis kosong ?? 2 > 1 ? 10 : 20
tulis salah atau salah ?? benar
tulis [] ? 1 : 2, bukan {}, bukan [0]
"""
    OUTPUT = "0\n1 8\nfalse true 0\ntrue true false\nfalse true\n1\n10\nfalse\n2 true false\n"

    def test_interpreter(self):
        self.assertEqual(_run_interp(self.PROGRAM), self.OUTPUT)
        self.assertEqual(_run_interp("tulis 7 ?? (1 / 0)"), "7\n")
        self.assertEqual(_run_interp("tulis [], [1, 2]"), "[] [1, 2]\n")
        self.assertEqual(_run_interp("buat tulis = [1]\ntulis[0] = 7\ncetak(tulis[0])"), "7\n")

    def test_klien(self):
        block = _parse("buat skrip = klien {\n" + self.PROGRAM + "}").statements[0].value.body
        result = subprocess.run(["node", "-e", transpile_js_block(block)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.OUTPUT)

    def test_transpiler_cpp(self):
        result = _compile_and_run_native(self.PROGRAM)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.OUTPUT)

    def test_tipe_dan_sintaks(self):
        self.assertFalse(check_program(_parse('buat x: bulat = kosong ??\n 42')))
        self.assertTrue(check_program(_parse('buat x: bulat = kosong ?? "salah"')))
        self.assertTrue(check_program(_parse('buat x: bulat = salah jikaKosong 42')))
        self.assertTrue(check_program(_parse('buat x = 1 ?? takDikenal')))
        with self.assertRaises(MohedeError):
            _parse("tulis 1 ??")

    def test_angka_tidak_valid(self):
        for literal in ("1e999", "²"):
            with self.subTest(literal=literal):
                with self.assertRaises(MohedeError) as err:
                    _parse("tulis " + literal)
                self.assertEqual((err.exception.line, err.exception.col), (1, 7))


class TestRegresiCliV220(unittest.TestCase):
    def test_bench_tolak_hasil_berbeda_atau_waktu_rusak(self):
        _CLI._cek_hasil_bench("contoh", "12", "12", "12")
        with self.assertRaisesRegex(RuntimeError, "contoh"):
            _CLI._cek_hasil_bench("contoh", "12", "13")
        for waktu in ("", "nan", "0", "-1", "bukan angka"):
            with self.subTest(waktu=waktu), self.assertRaises(RuntimeError):
                _CLI._baca_bench("contoh", "12\n" + waktu)

    def test_cmd_fmt_cek_file_rapi_dan_rapikan(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "rapi.mhd"
            f.write_text('nama adalah "Nia"\ntulis "Halo", nama\n', encoding="utf-8")
            r = _run_cli("fmt", "--cek", str(f))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("OK:", r.stdout)

            messy = Path(td) / "berantakan.mhd"
            messy.write_text(
                'jika benar maka\ntulis "Halo"\nselainnya\ntulis "Tidak"\nselesai\n',
                encoding="utf-8",
            )
            r_cek = _run_cli("rapikan", "--cek", str(messy))
            self.assertEqual(r_cek.returncode, 1)
            r_fix = _run_cli("rapikan", str(messy))
            self.assertEqual(r_fix.returncode, 0, r_fix.stdout + r_fix.stderr)
            formatted = messy.read_text(encoding="utf-8")
            self.assertIn('    tulis "Halo"\n', formatted)
            self.assertIn('selainnya\n    tulis "Tidak"\nselesai\n', formatted)
            self.assertEqual(_run_cli("rapikan", "--cek", str(messy)).returncode, 0)

    def test_format_raw_string_backslash_dan_repl_balanced(self):
        src = 'buat p = r"\\"\n'
        self.assertEqual(_CLI.format_mohede_source(src), src)

        self.assertTrue(_CLI._braces_balanced('buat s = r"\\"'))
        self.assertFalse(_CLI._braces_balanced('buat s = """belum tutup'))
        self.assertTrue(_CLI._braces_balanced('buat s = """tutup"""'))
        self.assertFalse(_CLI._braces_balanced('buat s = "halo ${1 + '))
        self.assertTrue(_CLI._braces_balanced('buat s = "halo ${1 + 2}"'))
        self.assertFalse(_CLI._braces_balanced("jika benar maka\n    tulis 1"))
        self.assertTrue(_CLI._braces_balanced("jika benar maka\n    tulis 1\nselesai"))
        self.assertTrue(_CLI._braces_balanced('jika benar maka tulis "ok"'))

    def test_mohede_cmd_portabel(self):
        cmd_text = (ROOT / "mohede.cmd").read_text(encoding="utf-8")
        self.assertIn("%~dp0mohede.py", cmd_text)
        self.assertNotIn("D:\\bahasa_baru", cmd_text)


class TestRegresiParserInterpreterV220(unittest.TestCase):
    def test_cocokkan_properti_guard_map_literal_dan_or_bind(self):
        src = """
        buat m = { cocokkan: 42 }
        cetak(m.cocokkan)

        buat aktif = benar
        buat batas = 5
        buat r1 = cocokkan 7 {
            pola n jika aktif => n * 2
            lainnya => 0
        }
        buat r2 = cocokkan 8 {
            pola n jika (n) => n + 1
            lainnya => 0
        }
        buat r3 = cocokkan 10 {
            pola n jika n > batas => { nilai: n }
            lainnya => { nilai: 0 }
        }
        buat r4 = cocokkan 99 {
            pola 1 | x => x
            lainnya => 0
        }
        buat nama = "Nia"
        buat obj = {
            nama
        }
        cetak(r1, r2, r3.nilai, r4, obj.nama)
        """
        out = _run_interp(src)
        self.assertEqual(out.strip().splitlines(), ["42", "14 9 10 99 Nia"])

    def test_tampilan_cocokkan_tidak_duplikasi_html(self):
        src = """
        tampilan Kartu(v) {
            cocokkan v {
                pola 1 => "<b>Satu</b>"
                lainnya => "<b>Lain</b>"
            }
        }
        cetak(Kartu(1))
        """
        self.assertEqual(_run_interp(src).strip(), "<b>Satu</b>")

    def test_gunakan_alias_default_dan_isolasi_import_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg_dir = root / "paket_mohede" / "demo"
            pkg_dir.mkdir(parents=True)
            (pkg_dir / "utama.mhd").write_text("tetap ANGKA = 77\n", encoding="utf-8")
            (root / "helper.mhd").write_text("tetap KODE = 9\n", encoding="utf-8")
            main_file = root / "app.mhd"
            main_file.write_text(
                'gunakan demo\n'
                'impor "helper.mhd" sebagai Satu\n'
                'impor "helper.mhd" sebagai Dua\n'
                'cetak(demo.ANGKA, Satu.KODE, Dua.KODE)\n',
                encoding="utf-8",
            )
            r = _run_cli("run", "--interpret", str(main_file), cwd=root)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "77 9 9")

    def test_kelas_field_bertipe_kelas_closure(self):
        src = """
        tugas buatRuang() {
            kelas Inti {
                buat v: bulat = 5
            }
            kelas Wadah {
                buat isi: Inti = Inti()
            }
            kembalikan Wadah().isi.v
        }
        cetak(buatRuang())
        """
        self.assertEqual(_run_interp(src).strip(), "5")


class TestRegresiTypeCheckerDanLspV220(unittest.TestCase):
    def test_typechecker_warisi_lintas_file_exhaustive_dan_gradual(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "dasar.mhd").write_text(
                "kelas A {\n"
                "    buat id: bulat = 1\n"
                "    tugas halo(): teks { kembalikan \"A\" }\n"
                "}\n"
                "kelas B warisi A {\n"
                "    buat nama: teks = \"B\"\n"
                "}\n",
                encoding="utf-8",
            )
            main_path = root / "main.mhd"
            main_src = (
                'impor "dasar.mhd" sebagai M\n'
                "kelas C warisi M.B {\n"
                "    buat isi = kosong\n"
                "    tugas uji(): teks {\n"
                "        buat x: bulat = ini.id\n"
                "        kembalikan ini.halo() + teks(x)\n"
                "    }\n"
                "}\n"
                "tugas cekLogika(flag: logika): bulat {\n"
                "    kembalikan cocokkan flag {\n"
                "        pola benar => 1\n"
                "        pola salah => 0\n"
                "    }\n"
                "}\n"
                "tugas cekCoba(): bulat {\n"
                "    coba { kembalikan 1 } tangkap e { kembalikan 0 }\n"
                "}\n"
                "buat daftarNol: daftar = [0] * 5\n"
                "buat daftarNol2: daftar = 5 * [0]\n"
            )
            main_path.write_text(main_src, encoding="utf-8")
            diags = check_program(_parse(main_src, str(main_path)),
                                  source_path=str(main_path), strict=True)
            self.assertEqual(diags, [], f"Seharusnya tanpa error: {diags}")

    def test_typechecker_menolak_uninitialized_dan_argumen_ctor_kosong(self):
        diags_uninit = check_program(_parse("buat x: bulat\n"), strict=True)
        self.assertTrue(any("nilai awal" in d.message for d in diags_uninit), diags_uninit)

        diags_ctor = check_program(_parse("kelas Polos {}\nbuat p = Polos(1)\n"), strict=True)
        self.assertTrue(any("tidak memiliki konstruktor" in d.message for d in diags_ctor), diags_ctor)

    def test_lsp_scope_diagnostik_dan_rename_interpolasi_catch_pola_hitung(self):
        srv = LspServer(io.BytesIO(), io.BytesIO())
        uri = (ROOT / "_lsp_v220_tmp.mhd").as_uri()

        # 1. Scope diagnostic (x dipakai di luar blok)
        srv.documents[uri] = "jika benar {\n    buat x = 1\n}\ncetak(x)\n"
        diags = srv._diagnostics(srv.documents[uri], uri)
        self.assertTrue(any("belum dideklarasikan" in d["message"] for d in diags), diags)

        # 2. Rename di dalam interpolasi ${nilai} + hitung + catch + pola
        code = (
            'buat nilai = 10\n'
            'tulis "Hasil: ${nilai + 1}"\n'
            'hitung langkahKe dari 1 sampai 3\n'
            '    tulis langkahKe\n'
            'selesai\n'
            'coba\n'
            '    buat a = 1 / 0\n'
            'tangkap errPesan\n'
            '    tulis errPesan\n'
            'selesai\n'
        )
        srv.documents[uri] = code
        # Rename 'nilai' (baris 0, kolom 5)
        res = srv._rename({
            "textDocument": {"uri": uri},
            "position": {"line": 0, "character": 5},
            "newName": "skor",
        })
        edits = res["changes"].get(uri, [])
        interp_edits = [e for e in edits if e["range"]["start"]["line"] == 1]
        self.assertEqual(len(interp_edits), 1, edits)
        s = interp_edits[0]["range"]["start"]["character"]
        e = interp_edits[0]["range"]["end"]["character"]
        self.assertEqual(code.splitlines()[1][s:e], "nilai")

        # Rename 'langkahKe' (baris 2, kolom 7)
        res_h = srv._rename({
            "textDocument": {"uri": uri},
            "position": {"line": 2, "character": 7},
            "newName": "nomor",
        })
        self.assertEqual(len(res_h["changes"].get(uri, [])), 2)

        # Rename 'errPesan' (baris 7, kolom 8)
        res_c = srv._rename({
            "textDocument": {"uri": uri},
            "position": {"line": 7, "character": 8},
            "newName": "galat",
        })
        self.assertEqual(len(res_c["changes"].get(uri, [])), 2)


class TestRegresiNativeDanJsV220(unittest.TestCase):
    def test_native_paritas_bugfix_lengkap(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "mod_a.mhd").write_text("tetap NILAI = 123\n", encoding="utf-8")
            (root / "mod_b.mhd").write_text('impor "mod_a.mhd" sebagai A\n', encoding="utf-8")
            main_path = root / "utama.mhd"
            src = (
                'impor "mod_b.mhd" sebagai B\n'
                "kelas Hewan {\n"
                "    asinkron tugas kerja(n) {\n"
                "        kembalikan n * 2\n"
                "    }\n"
                "}\n"
                "tugas ujiJamin(x) jamin hasil == x {\n"
                "    x = x + 5\n"
                "    kembalikan x\n"
                "}\n"
                "tugas ujiMutasiParam(a: bulat): bulat {\n"
                "    a /= 2\n"
                "    kembalikan int(a)\n"
                "}\n"
                "tugas ujiMutasiPecahan(a: pecahan): pecahan {\n"
                "    a %= 2.0\n"
                "    kembalikan a\n"
                "}\n"
                "buat a = 10\n"
                "{\n"
                "    buat a = a + 5\n"
                "    cetak(a)\n"
                "}\n"
                "cetak(a)\n"
                "buat p: pecahan = 5.5\n"
                "p %= 2.0\n"
                "cetak(p)\n"
                "cetak(tipe(Hewan))\n"
                "cetak(JSON.teks(1.0))\n"
                "cetak(B.A.NILAI)\n"
                "cetak(ujiJamin(7))\n"
                "cetak(ujiMutasiPecahan(5.5))\n"
                "coba { cetak(ujiMutasiParam(9)) } tangkap e { cetak(\"err_mut_bulat\") }\n"
                "buat h = Hewan()\n"
                "cetak(tunggu h.kerja(21))\n"
                "coba { buat s = \"abc\"; s++ } tangkap e { cetak(\"err_inc\") }\n"
                "coba { buat z = [...\"abc\"] } tangkap e { cetak(\"err_spread\") }\n"
            )
            main_path.write_text(src, encoding="utf-8")
            interp_out = _run_interp(src, str(main_path))
            res = _compile_and_run_native(src, source_path=str(main_path))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout, interp_out)
            self.assertIn("class", res.stdout)
            self.assertIn("1.0", res.stdout)
            self.assertIn("123", res.stdout)
            self.assertIn("err_mut_bulat", res.stdout)
            self.assertIn("err_inc", res.stdout)
            self.assertIn("err_spread", res.stdout)

    def test_native_kelas_izin_fallback_aman(self):
        src = 'kelas K { izin(murni) tugas f() { kembalikan 1 } }\n'
        with self.assertRaises(UnsupportedFeature):
            transpile_program(_parse(src))

    def test_js_transpiler_cocokkan_dan_hitung(self):
        src = (
            "buat skrip = klien {\n"
            "    buat total = 0\n"
            "    hitung i dari 1 sampai 4\n"
            "        total += cocokkan i\n"
            "            pola 1 maka 10\n"
            "            pola 2..3 maka 20\n"
            "            lainnya maka 30\n"
            "        selesai\n"
            "    selesai\n"
            "    tulis total\n"
            "}\n"
        )
        prog = _parse(src)
        client_block = prog.statements[0].value.body
        js = transpile_js_block(client_block)
        node = shutil.which("node")
        self.assertIsNotNone(node)
        res = subprocess.run([node, "-e", js], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "80")


class TestGayaKertasV220(unittest.TestCase):
    def test_contoh_09_gaya_kertas_paritas_ketat_rapikan(self):
        contoh = ROOT / "examples" / "09_gaya_kertas_anak.mhd"
        self.assertTrue(contoh.is_file())

        r_ketat = _run_cli("check", "--ketat", str(contoh))
        self.assertEqual(r_ketat.returncode, 0, r_ketat.stdout + r_ketat.stderr)

        r_rapi = _run_cli("rapikan", "--cek", str(contoh))
        self.assertEqual(r_rapi.returncode, 0, r_rapi.stdout + r_rapi.stderr)

        r_int = _run_cli("run", "--interpret", str(contoh))
        self.assertEqual(r_int.returncode, 0, r_int.stderr)

        src = contoh.read_text(encoding="utf-8")
        res_nat = _compile_and_run_native(src, source_path=str(contoh))
        self.assertEqual(res_nat.returncode, 0, res_nat.stderr)
        self.assertEqual(res_nat.stdout, r_int.stdout)
        self.assertIn("Halo, nama saya Nia", res_nat.stdout)
        self.assertIn("Total bintang: 9", res_nat.stdout)
        self.assertIn("Dua kali 15 = 30", res_nat.stdout)
        self.assertIn("Pujian: Luar biasa!", res_nat.stdout)

    def test_gaya_kertas_tanya_dan_perbandingan_alami(self):
        src = """
        tanya nama "Siapa namamu? "
        tulis "Halo", nama
        buat a = 5
        buat b = 8
        tulis a lebih kecil dari b
        tulis b lebih dari a
        tulis a kurang dari b
        tulis b lebih besar dari a
        tulis a lebih kecil sama dengan 5
        tulis a lebih besar atau sama dengan 5
        tulis a bukan sama dengan b
        """
        with mock.patch("builtins.input", return_value="Rani"):
            out = _run_interp(src)
        lines = out.strip().splitlines()
        self.assertEqual(lines[0], "Halo Rani")
        self.assertEqual(lines[1:], ["true"] * 7)

    def test_tanpa_bentrokan_keyword_kontekstual(self):
        src = """
        kelas Hewan
            tugas suara
                kembalikan "suara"
            selesai
        selesai
        buat h = Hewan()
        tulis adalah(h, Hewan)
        buat langkah = 3
        buat selesai = 4
        buat ubah = 5
        buat m = { ubah: 1, selesai: 2, cocokkan: 3 }
        tulis langkah, selesai, ubah, m.ubah, m.selesai, m.cocokkan
        """
        self.assertEqual(_run_interp(src).strip(), "true\n3 4 5 1 2 3")

    def test_versi_230_dan_vscode_language_data_node(self):
        self.assertEqual(__version__, "3.4.0")
        ext = ROOT / "vscode-mohede"
        pkg = json.loads((ext / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["version"], "3.4.0")
        self.assertTrue((ext / "mohede-3.4.0.vsix").is_file())

        node = shutil.which("node")
        self.assertIsNotNone(node)
        js_check = r'''
            const assert = require("assert");
            const fs = require("fs");
            const ld = require(process.argv[1]);
            const sample = fs.readFileSync(process.argv[2], "utf8");
            const diags = ld.analyzeDiagnostics(sample);
            assert.deepStrictEqual(diags, [], "0 false positive di 09_gaya_kertas_anak.mhd: " + JSON.stringify(diags));

            // Regresi languageData.js: triple escape, default param kurung, reaktif/kekal, OR-bind, interp quote
            const reg = [
                'buat a = """halo \\"dunia\\""""',
                'buat reaktif r = 10',
                'buat kekal k = 20',
                'tugas hitung(x = len([1, 2]), y = 3) { kembalikan x + y }',
                'buat z = cocokkan 5 { pola 1 | v jika v > 0 => v lainnya => 0 }',
                'cetak("teks ${"kutip"} " + teks(r + k + z + hitung()))'
            ].join("\n");
            const regDiags = ld.analyzeDiagnostics(reg);
            assert.deepStrictEqual(regDiags, [], "Regresi languageData.js: " + JSON.stringify(regDiags));

            // Pastikan kata kontekstual TIDAK ada di RESERVED_VAR_NAMES
            for (const w of ["maka", "selesai", "hitung", "sampai", "langkah", "ubah", "simpan", "jadi"]) {
                assert.strictEqual(ld.RESERVED_VAR_NAMES.has(w), false, w + " tidak boleh reserved");
            }
            // Pastikan IntelliSense & Hover mengenal Gaya Kertas
            assert.ok(ld.KEYWORDS_ID.maka);
            assert.ok(ld.KEYWORDS_ID.hitung);
            assert.ok(ld.BUILTINS.tulis);
            assert.ok(ld.BUILTINS.rentang);
        '''
        res = subprocess.run(
            [
                node,
                "-e",
                js_check,
                str(ext / "languageData.js"),
                str(ROOT / "examples" / "09_gaya_kertas_anak.mhd"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)


if __name__ == "__main__":
    unittest.main()

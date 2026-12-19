"""Pengujian TDD Mohede v2.1.0 (Jalur A):
- Parameter & return bertipe, Mod.Kelas, runtime reassignment type check
- Pattern matching `cocokkan` (literal, OR |, rentang .., bind+guard, blok, lainnya)
- Static Type Checker (`mohede/typechecker.py`, `mohede check --ketat`, LSP)
- Native C++23 Unboxed Primitives (`int64_t`/`double`/`bool`) + native `cocokkan`
- Native multi-file `impor`/`gunakan`, native `kelas`/`warisi`/`ini`/`induk`/`adalah`,
  native `JSON.urai`/`JSON.teks`, native `Kripto.sha256`
- Benchmark unboxed non-collapsible, contoh 08, & sinkronisasi ekstensi VS Code v2.1.0.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__                 # noqa: E402
from mohede.errors import MohedeError          # noqa: E402
from mohede.interpreter import Interpreter     # noqa: E402
from mohede.lexer import Lexer                 # noqa: E402
from mohede.parser import Parser               # noqa: E402


def parse_src(code, filename="<uji-v210>"):
    tokens = Lexer(code, filename).tokenize()
    return Parser(tokens, filename, code).parse()


def run_interp(code, filename="<uji-v210>"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, filename)
    return out.getvalue()


def run_cli(*args, cwd=None, env=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT), capture_output=True, text=True,
        encoding="utf-8", timeout=300, env=full_env)


class TestParserDanInterpreterV210(unittest.TestCase):
    def test_cocokkan_ekspresi_dan_pernyataan_lengkap(self):
        code = """
            tugas klasifikasi(n) {
                kembalikan cocokkan n {
                    pola 0 => "nol"
                    pola -1 => "minus-satu"
                    pola 1 | 2 | 3 => "kecil"
                    pola 4..10 => "sedang"
                    pola x jika x > 100 => {
                        buat label = "raksasa:" + teks(x)
                        label
                    }
                    pola x jika x > 10 => "besar:" + teks(x)
                    lainnya => "negatif"
                }
            }
            cetak(klasifikasi(0))
            cetak(klasifikasi(-1))
            cetak(klasifikasi(2))
            cetak(klasifikasi(7))
            cetak(klasifikasi(42))
            cetak(klasifikasi(150))
            cetak(klasifikasi(-9))

            // `cocokkan` sebagai pernyataan dengan `kembalikan` & `berhenti`
            tugas cari(xs) {
                buat ketemu = -1
                untuk setiap v dari xs {
                    cocokkan v {
                        pola 99 => { ketemu = 99; berhenti }
                        pola 77 => { kembalikan 77 }
                        pola _ => {}
                    }
                }
                kembalikan ketemu
            }
            cetak(cari([1, 99, 77]))
            cetak(cari([1, 77, 99]))
        """
        out = run_interp(code)
        self.assertEqual(out.splitlines(), [
            "nol", "minus-satu", "kecil", "sedang",
            "besar:42", "raksasa:150", "negatif",
            "99", "77",
        ])

    def test_kontekstual_pola_lainnya_dan_spread_or_tidak_rusak(self):
        code = """
            buat pola = "halo"
            buat lainnya = 5
            buat a = [1, 2]
            buat b = [...a, 3]
            buat ok = salah || benar
            cetak(pola, lainnya, b, ok)
        """
        out = run_interp(code)
        self.assertEqual(out.strip(), "halo 5 [1, 2, 3] true")

    def test_anotasi_parameter_return_reassignment_dan_kelas_runtime(self):
        code = """
            kelas Hewan {
                tugas baru(nama: teks) { ini.nama = nama }
            }
            kelas Kucing warisi Hewan {}

            tugas tambah(a: bulat, b: bulat): bulat {
                kembalikan a + b
            }
            tugas sapaHewan(h: Hewan): teks {
                kembalikan "Hai " + h.nama
            }
            asinkron tugas hitungAsync(x: bulat): bulat {
                kembalikan x * 3
            }

            cetak(tambah(10, 32))
            cetak(sapaHewan(Kucing("Milo")))
            cetak(tunggu hitungAsync(14))

            // Penugasan ulang variabel bertipe dengan tipe salah ditolak runtime
            buat angkaTetapTipe: bulat = 5
            coba {
                angkaTetapTipe = "bukan_angka"
                cetak("SALAH_LOLOS")
            } tangkap e {
                cetak("re_err:" + teks(e.contains("Tipe tidak cocok")))
            }

            // Argumen salah tipe ditolak runtime
            coba {
                tambah("x", 2)
                cetak("SALAH_ARG")
            } tangkap e {
                cetak("arg_err:" + teks(e.contains("Tipe tidak cocok")))
            }

            // Return salah tipe ditolak runtime
            tugas rusak(): bulat { kembalikan "teks" }
            coba {
                rusak()
                cetak("SALAH_RET")
            } tangkap e {
                cetak("ret_err:" + teks(e.contains("Tipe tidak cocok")))
            }
        """
        out = run_interp(code)
        self.assertEqual(out.splitlines(), [
            "42", "Hai Milo", "42",
            "re_err:true", "arg_err:true", "ret_err:true",
        ])

    def test_qualified_mod_kelas_anotasi_dan_warisi(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "dasar.mhd").write_text(
                "kelas Titik {\n"
                "    tugas baru(x: bulat) { ini.x = x }\n"
                "}\n", encoding="utf-8")
            main = base / "utama.mhd"
            main.write_text(
                'impor "dasar.mhd" sebagai D\n'
                "kelas Titik3D warisi D.Titik {\n"
                "    tugas baru(x: bulat, z: bulat) { induk.baru(x); ini.z = z }\n"
                "}\n"
                "tugas ambilX(t: D.Titik): bulat { kembalikan t.x }\n"
                "buat p: D.Titik = Titik3D(7, 9)\n"
                "cetak(ambilX(p), p.z)\n", encoding="utf-8")
            proc = run_cli("run", "--interpret", str(main), cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "7 9")


class TestTypeCheckerDanLspV210(unittest.TestCase):
    def test_gradual_typing_dan_semua_contoh_lama_lulus_ketat(self):
        from mohede.typechecker import check_program
        # Kode tanpa anotasi tetap gradual (tidak error walau ganti tipe)
        prog = parse_src('buat x = 5\nx = "halo"\ncetak(x)\n')
        self.assertEqual(check_program(prog, strict=True), [])
        self.assertEqual(check_program(prog, strict=False), [])

        # Seluruh contoh lama (01..07) wajib lulus `mohede check --ketat` tanpa false positive!
        for fp in sorted((ROOT / "examples").glob("0[1-7]_*.mhd")):
            proc = run_cli("check", "--ketat", str(fp))
            self.assertEqual(
                proc.returncode, 0,
                f"Contoh lama gagal --ketat ({fp.name}): {proc.stdout}\n{proc.stderr}")

    def test_deteksi_error_tipe_statis_dan_oop_idiomatik(self):
        from mohede.typechecker import check_program

        def msgs(code, strict=True):
            return [d.message for d in check_program(
                parse_src(code), "<uji>", code, strict=strict)]

        # 1. Deklarasi & reassignment mismatch
        self.assertTrue(any("bulat" in m for m in msgs('buat x: bulat = "teks"\n')))
        self.assertTrue(any("bulat" in m for m in msgs('buat x: bulat = 1\nx = "salah"\n')))
        # 2. Konstanta tetap tidak boleh diubah
        self.assertTrue(any("konstanta" in m.lower() for m in msgs('tetap K = 1\nK = 2\n')))
        # 3. Arity & argumen salah tipe + return salah tipe
        self.assertTrue(any("argumen" in m.lower() or "tipe" in m.lower()
                            for m in msgs('tugas f(a: bulat): bulat { kembalikan a }\nf("x")\n')))
        self.assertTrue(any("argumen" in m.lower()
                            for m in msgs('tugas f(a: bulat): bulat { kembalikan a }\nf(1, 2)\n')))
        self.assertTrue(any("kembalikan" in m.lower() or "tipe" in m.lower()
                            for m in msgs('tugas f(): bulat { kembalikan "bukan" }\n')))
        # 4. Operator ilegal statis
        self.assertTrue(any("operator" in m.lower() or "tipe" in m.lower()
                            for m in msgs('buat a: teks = "hi"\nbuat b = a - 3\n')))
        # 5. OOP idiomatik (ini.nama di baru()) lulus, typo field ditolak!
        oop_ok = """
            kelas Hewan {
                tugas baru(nama: teks) { ini.nama = nama }
                tugas suara(): teks { kembalikan ini.nama }
            }
            kelas Kucing warisi Hewan {
                tugas baru(nama: teks, umur: bulat) {
                    induk.baru(nama)
                    ini.umur = umur
                }
            }
            buat k: Kucing = Kucing("Milo", 2)
            buat n: teks = k.nama
            buat u: bulat = k.umur
            buat s: teks = k.suara()
            cetak(n, u, s)
        """
        self.assertEqual(msgs(oop_ok, strict=True), [])

        oop_bad = """
            kelas Hewan {
                tugas baru(nama: teks) { ini.nama = nama }
            }
            buat h: Hewan = Hewan("A")
            cetak(h.tidakAda)
        """
        self.assertTrue(any("tidakAda" in m for m in msgs(oop_bad, strict=True)))

        # 6. asinkron tugas f(): bulat -> tunggu f() bertipe bulat
        async_bad = """
            asinkron tugas ambil(): bulat { kembalikan 10 }
            buat s: teks = tunggu ambil()
            cetak(s)
        """
        self.assertTrue(any("teks" in m for m in msgs(async_bad, strict=True)))

        # 7. strict=True menolak cocokkan tanpa lainnya untuk target non-kosong
        match_non_exh = """
            buat n: bulat = 1
            buat s: teks = cocokkan n {
                pola 1 => "satu"
            }
            cetak(s)
        """
        self.assertTrue(any("lainnya" in m.lower() or "lengkap" in m.lower()
                            for m in msgs(match_non_exh, strict=True)))
        # Dengan lainnya => lulus!
        match_ok = """
            buat n: bulat = 1
            buat s: teks = cocokkan n {
                pola 1 => "satu"
                lainnya => "lain"
            }
            cetak(s)
        """
        self.assertEqual(msgs(match_ok, strict=True), [])

    def test_cli_check_ketat_dan_lsp_type_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "salah_tipe.mhd"
            bad.write_text(
                'tugas kalikan(a: bulat, b: bulat): bulat { kembalikan a * b }\n'
                'buat r: teks = kalikan(2, 3)\n'
                'cetak(r)\n', encoding="utf-8")
            # Tanpa --ketat tetap OK (cek sintaks saja)
            p_syn = run_cli("check", str(bad))
            self.assertEqual(p_syn.returncode, 0, p_syn.stderr)
            # Dengan --ketat wajib gagal dengan kode 1
            p_strict = run_cli("check", "--ketat", str(bad))
            self.assertNotEqual(p_strict.returncode, 0)
            self.assertIn("teks", p_strict.stderr + p_strict.stdout)

            # Unresolved import ditolak oleh --ketat
            bad_imp = Path(tmp) / "imp_hilang.mhd"
            bad_imp.write_text('impor "tidak_ada_file.mhd" sebagai X\n',
                               encoding="utf-8")
            p_imp = run_cli("check", "--ketat", str(bad_imp))
            self.assertNotEqual(p_imp.returncode, 0)

            # LSP mempublikasikan diagnostik ketidakcocokan tipe secara real-time
            from mohede.lsp import LspServer
            srv = LspServer()
            diags = srv._diagnostics(bad.read_text(encoding="utf-8"))
            self.assertTrue(
                any("teks" in d["message"] and "bulat" in d["message"]
                    for d in diags),
                f"LSP tidak melaporkan error tipe: {diags}")


class TestNativeUnboxedDanMatchV210(unittest.TestCase):
    def test_unboxed_codegen_statis_dan_toggle(self):
        from mohede.transpiler import transpile_program
        code = """
            tugas fib(n: bulat): bulat {
                jika n < 2 { kembalikan n }
                kembalikan fib(n - 1) + fib(n - 2)
            }
            tugas loopInferred(batas: bulat): bulat {
                buat acc = 1
                buat i = 0
                selama i < batas {
                    acc = (acc * 31 + i) % 1000000007
                    i += 1
                }
                kembalikan acc
            }
            cetak(fib(10), loopInferred(100))
        """
        cpp_unboxed = transpile_program(parse_src(code), enable_unbox=True)
        # Fungsi fib bertipe : bulat harus menghasilkan spesialisasi unboxed murni
        self.assertIn("long long f_fib__u(long long", cpp_unboxed)
        self.assertIn("f_fib__u(", cpp_unboxed)
        # Variabel lokal loopInferred tanpa anotasi harus diinfer otomatis ke long long
        self.assertIn("long long f_loopInferred__u(long long", cpp_unboxed)
        self.assertIn("long long n_acc", cpp_unboxed)

        # Dengan enable_unbox=False, kembali ke mode Nilai boxed
        cpp_boxed = transpile_program(parse_src(code), enable_unbox=False)
        self.assertNotIn("f_fib__u", cpp_boxed)

    def test_native_unboxed_paritas_dan_cocokkan(self):
        code = """
            tugas fib(n: bulat): bulat {
                jika n < 2 { kembalikan n }
                kembalikan fib(n - 1) + fib(n - 2)
            }
            tugas lcg(n: bulat): bulat {
                buat acc = 1
                buat i = 0
                selama i < n {
                    acc = (acc * 31 + i) % 1000000007
                    i += 1
                }
                kembalikan acc
            }
            tugas skala(x: pecahan, k: pecahan): pecahan {
                kembalikan (x * k) / 2.0
            }
            tugas cekPositif(n: bulat): logika {
                kembalikan n > 0
            }
            tugas klasifikasi(n: bulat): teks {
                kembalikan cocokkan n {
                    pola 0 => "nol"
                    pola -1 => "minus"
                    pola 1 | 2 | 3 => "kecil"
                    pola 4..10 => "sedang"
                    pola x jika x > 50 => {
                        buat r = "gede:" + teks(x)
                        r
                    }
                    lainnya => "lain"
                }
            }
            tugas cariBerhenti(xs): bulat {
                buat ketemu: bulat = -1
                untuk setiap v dari xs {
                    cocokkan v {
                        pola 88 => { ketemu = 88; berhenti }
                        pola 77 => { kembalikan 77 }
                        pola _ => {}
                    }
                }
                kembalikan ketemu
            }

            cetak(fib(25))
            cetak(lcg(5000))
            cetak(skala(5, 3.0))
            cetak(cekPositif(3), cekPositif(-1))
            // Paritas pembagian float & modulo bilangan negatif pada unboxed
            buat a: bulat = -1
            buat b: bulat = 5
            buat c: bulat = 2
            cetak(a % b, b / c)
            cetak(klasifikasi(0), klasifikasi(-1), klasifikasi(2), klasifikasi(8), klasifikasi(99), klasifikasi(-5))
            cetak(cariBerhenti([1, 88, 77]), cariBerhenti([1, 77, 88]))

            // Bagi nol di kode unboxed tetap tertangkap oleh coba/tangkap
            buat nol: bulat = 0
            coba {
                buat z = b % nol
                cetak("SALAH_MOD0", z)
            } tangkap e {
                cetak("mod0:caught")
            }

            // Runtime cekTipe pada fungsi non-unboxed bertipe
            tugas sapaTeks(s: teks): teks { kembalikan "Hai " + s }
            coba {
                sapaTeks(123)
                cetak("SALAH_CEK")
            } tangkap e {
                cetak("arg_native:caught")
            }
        """
        expected = run_interp(code).splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "unboxed_match.mhd"
            exe = Path(tmp) / "unboxed_match.exe"
            src.write_text(code, encoding="utf-8")
            built = run_cli("build", str(src), "-o", str(exe))
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), expected)


class TestNativeOopImporJsonKriptoV210(unittest.TestCase):
    def test_native_json_dan_kripto_sha256_paritas(self):
        code = """
            buat raw = "{\\"nama\\":\\"Mohede\\",\\"angka\\":[1,2,3],\\"aktif\\":true,\\"kosong\\":null}"
            buat obj = JSON.urai(raw)
            cetak(obj.nama, obj.angka[1], obj.aktif, obj.kosong)
            cetak(JSON.teks({"x": 10, "y": [benar, salah]}))
            cetak(JSON.teks({"a": 1}, benar))
            cetak(Kripto.sha256(""))
            cetak(Kripto.sha256("mohede"))
            cetak(Kripto.sha256("Halo Dunia dari Tanö Niha 2026!"))
            coba {
                JSON.urai("{rusak")
                cetak("SALAH_JSON")
            } tangkap e {
                cetak("json_err:caught")
            }
        """
        expected = run_interp(code).splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "json_kripto.mhd"
            exe = Path(tmp) / "json_kripto.exe"
            src.write_text(code, encoding="utf-8")
            built = run_cli("build", str(src), "-o", str(exe))
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), expected)

    def test_native_kelas_oop_paritas(self):
        code = """
            kelas Hewan {
                buat hidup: logika = benar
                buat energi: bulat = 10
                tugas baru(nama: teks) {
                    ini.nama = nama
                }
                tugas suara(): teks {
                    kembalikan ini.nama + ":..."
                }
                tugas makan(porsi: bulat): bulat {
                    ini.energi = ini.energi + porsi
                    kembalikan ini.energi
                }
            }
            kelas Kucing warisi Hewan {
                buat jenis: teks = "domestik"
                tugas baru(nama: teks, umur: bulat) {
                    induk.baru(nama)
                    ini.umur = umur
                }
                tugas suara(): teks {
                    kembalikan induk.suara() + "/meong"
                }
            }
            tugas ringkas(h: Hewan): teks {
                kembalikan h.nama + "|" + h.suara()
            }
            buat h = Hewan("Rex")
            buat k: Hewan = Kucing("Milo", 3)
            cetak(tipe(h), teks(h), tipe(k), teks(k))
            cetak(adalah(k, Kucing), adalah(k, Hewan), adalah(h, Kucing))
            cetak(k.hidup, k.jenis, k.umur, k.makan(5))
            cetak(ringkas(h), ringkas(k))
            coba {
                buat bukanHewan: Hewan = 123
                cetak("SALAH_OOP", bukanHewan)
            } tangkap e {
                cetak("oop_type:caught")
            }
        """
        expected = run_interp(code).splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "oop_native.mhd"
            exe = Path(tmp) / "oop_native.exe"
            src.write_text(code, encoding="utf-8")
            built = run_cli("build", str(src), "-o", str(exe))
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), expected)

    def test_native_impor_multifile_dan_oop_lintas_berkas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "util.mhd").write_text(
                'tetap VERSI = "2.1"\n'
                'tugas tambah(a: bulat, b: bulat): bulat { kembalikan a + b }\n'
                'kelas Vektor {\n'
                '    buat label: teks = "v"\n'
                '    tugas baru(x: bulat, y: bulat) {\n'
                '        ini.x = x\n'
                '        ini.y = y\n'
                '    }\n'
                '    tugas panjangKuadrat(): bulat {\n'
                '        kembalikan ini.x * ini.x + ini.y * ini.y\n'
                '    }\n'
                '}\n', encoding="utf-8")
            (root / "turunan.mhd").write_text(
                'impor "util.mhd" sebagai U\n'
                'kelas Vektor3D warisi U.Vektor {\n'
                '    tugas baru(x: bulat, y: bulat, z: bulat) {\n'
                '        induk.baru(x, y)\n'
                '        ini.z = z\n'
                '    }\n'
                '    tugas panjangKuadrat(): bulat {\n'
                '        kembalikan induk.panjangKuadrat() + ini.z * ini.z\n'
                '    }\n'
                '}\n'
                'tugas jumlahkan(a: bulat, b: bulat): bulat {\n'
                '    kembalikan U.tambah(a, b)\n'
                '}\n', encoding="utf-8")
            main_fp = root / "utama.mhd"
            main_fp.write_text(
                'impor "util.mhd" sebagai U\n'
                'impor "turunan.mhd" sebagai T\n'
                'tugas bacaPanjang(v: U.Vektor): bulat {\n'
                '    kembalikan v.panjangKuadrat()\n'
                '}\n'
                'buat v3 = T.Vektor3D(3, 4, 12)\n'
                'cetak(U.VERSI, T.jumlahkan(10, 25))\n'
                'cetak(v3.label, bacaPanjang(v3), adalah(v3, U.Vektor))\n'
                'cetak(Kripto.sha256(JSON.teks({"p": bacaPanjang(v3)})))\n',
                encoding="utf-8")

            p_interp = run_cli("run", "--interpret", str(main_fp), cwd=tmp)
            self.assertEqual(p_interp.returncode, 0, p_interp.stderr)

            exe = root / "utama.exe"
            built = run_cli("build", str(main_fp), "-o", str(exe), cwd=tmp)
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), p_interp.stdout.splitlines())

            # Deteksi impor melingkar tanpa rekursi tak terbatas
            (root / "a.mhd").write_text('impor "b.mhd" sebagai B\n', encoding="utf-8")
            (root / "b.mhd").write_text('impor "a.mhd" sebagai A\n', encoding="utf-8")
            cyc = run_cli("build", str(root / "a.mhd"), "-o", str(root / "a.exe"), cwd=tmp)
            self.assertNotEqual(cyc.returncode, 0)


class TestBenchmarkContohDanEkstensiV210(unittest.TestCase):
    def test_contoh_08_ketat_dan_paritas_native(self):
        ex08 = ROOT / "examples" / "08_ketat_pola_native_oop.mhd"
        self.assertTrue(ex08.is_file())
        self.assertTrue((ROOT / "examples" / "helper_vektor.mhd").is_file())

        # 1. Lulus check --ketat
        chk = run_cli("check", "--ketat", str(ex08))
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)

        # 2. Paritas penuh interpreter vs binary native .exe
        p_int = run_cli("run", "--interpret", str(ex08))
        self.assertEqual(p_int.returncode, 0, p_int.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "ex08.exe"
            built = run_cli("build", str(ex08), "-o", str(exe))
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), p_int.stdout.splitlines())
            self.assertIn("SHA-256:", res.stdout)

    def test_versi_210_dan_ekstensi_node(self):
        import json
        import shutil
        from mohede import __version__

        self.assertEqual(__version__, "3.2.0")
        ext = ROOT / "vscode-mohede"
        pkg = json.loads((ext / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["version"], "3.2.0")
        self.assertTrue((ext / "mohede-3.2.0.vsix").is_file())

        grammar = json.loads(
            (ext / "syntaxes" / "mohede.tmLanguage.json").read_text(encoding="utf-8"))
        ctrl = grammar["repository"]["control-keywords"]["patterns"][0]["match"]
        for kw in ("cocokkan", "pola", "lainnya"):
            self.assertIn(kw, ctrl)

        node = shutil.which("node")
        if node:
            js_test = r"""
                const fs = require("fs");
                const path = require("path");
                const ld = require(process.argv[1]);
                if (!ld.KEYWORDS_ID.cocokkan || !ld.KEYWORDS_ID.pola || !ld.KEYWORDS_ID.lainnya) {
                    throw new Error("KEYWORDS_ID kekurangan cocokkan/pola/lainnya");
                }
                for (const fp of [process.argv[2], process.argv[3]]) {
                    const src = fs.readFileSync(fp, "utf8");
                    const diags = ld.analyzeDiagnostics(src);
                    if (diags.length > 0) {
                        throw new Error("False positive di " + path.basename(fp) + ": " + JSON.stringify(diags));
                    }
                }
                console.log("NODE_V210_OK");
            """
            proc = subprocess.run(
                [node, "-e", js_test,
                 str(ext / "languageData.js"),
                 str(ROOT / "examples" / "08_ketat_pola_native_oop.mhd"),
                 str(ROOT / "examples" / "helper_vektor.mhd")],
                capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertIn("NODE_V210_OK", proc.stdout)

    def test_lsp_v3_profil_inti_diagnostics_dan_completion(self):
        import io
        from mohede.lsp import LspServer

        srv = LspServer(io.BytesIO(), io.BytesIO())
        uri_bad = (ROOT / "_lsp_v3_bad_inti.mhd").as_uri()
        bad_src = (
            "struktur Kotak { nilai: u64 }\n"
            "ekspor tugas baca_mentah(p: *u64): u64 {\n"
            "    kembalikan *p\n"
            "}\n"
        )
        diags = srv._diagnostics(bad_src, uri=uri_bad)
        self.assertTrue(
            any("[E003]" in d["message"] and d.get("code") == "E003" for d in diags),
            f"LSP harus memancarkan diagnostik [E003] untuk deref di luar bahaya: {diags}",
        )

        # Kode profil inti valid (contoh 24) -> 0 diagnostik di LSP
        ex24 = (ROOT / "examples" / "24_kernel_inti.mhd").read_text(encoding="utf-8")
        ok_diags = srv._diagnostics(ex24, uri=(ROOT / "examples" / "24_kernel_inti.mhd").as_uri())
        self.assertEqual(ok_diags, [], f"Contoh 24 seharusnya 0 diagnostik di LSP: {ok_diags}")

        # Completion untuk struktur, u64, baca_volatil, dan @padat
        uri_ok = (ROOT / "_lsp_v3_ok_inti.mhd").as_uri()
        srv.documents[uri_ok] = "buat x: u64 = 0u64\n@padat\nbaca_volatil(p)\n"
        comp_all = srv._completion({
            "textDocument": {"uri": uri_ok},
            "position": {"line": 0, "character": 0},
        })
        labels = {c["label"] for c in comp_all}
        for sym in ("struktur", "gabungan", "enum", "bahaya", "tunda", "rakitan",
                    "u64", "usize", "Hasil", "Opsi", "tak_kembali",
                    "baca_volatil", "atomik_tambah", "@padat"):
            self.assertIn(sym, labels, f"LSP completion kehilangan simbol v3: {sym}")

        comp_attr = srv._completion({
            "textDocument": {"uri": uri_ok},
            "position": {"line": 1, "character": 1},
        })
        attr_labels = {c["label"] for c in comp_attr}
        self.assertIn("@padat", attr_labels)
        self.assertIn("@masuk", attr_labels)

        # Hover pada tipe u64, atribut @padat, dan intrinsik baca_volatil
        h_u64 = srv._hover({
            "textDocument": {"uri": uri_ok},
            "position": {"line": 0, "character": 9},
        })
        self.assertIsNotNone(h_u64)
        self.assertIn("u64", h_u64["contents"]["value"])

        h_attr = srv._hover({
            "textDocument": {"uri": uri_ok},
            "position": {"line": 1, "character": 2},
        })
        self.assertIsNotNone(h_attr)
        self.assertIn("@padat", h_attr["contents"]["value"])

        # Regresi Important #1: v2.1 profil aplikasi dengan `teks?` tidak boleh memicu E001
        app_opt_src = "buat nama: teks? = kosong\ncetak(nama)\n"
        app_opt_diags = srv._diagnostics(app_opt_src, uri=(ROOT / "_lsp_v21_opt.mhd").as_uri())
        self.assertEqual(app_opt_diags, [], f"v2.1 `teks?` tidak boleh kena E001: {app_opt_diags}")

        # Regresi Important #6: hover atomik_banding_tukar (5 arg) & cpu_jeda (aman tanpa bahaya)
        uri_sig = (ROOT / "_lsp_v3_sig.mhd").as_uri()
        srv.documents[uri_sig] = "atomik_banding_tukar(p, &h, b, urut, santai)\ncpu_jeda()\n"
        h_cas = srv._hover({"textDocument": {"uri": uri_sig}, "position": {"line": 0, "character": 4}})
        self.assertIsNotNone(h_cas)
        self.assertIn("urutan_sukses", h_cas["contents"]["value"])
        self.assertIn("urutan_gagal", h_cas["contents"]["value"])
        h_jeda = srv._hover({"textDocument": {"uri": uri_sig}, "position": {"line": 1, "character": 2}})
        self.assertIsNotNone(h_jeda)
        self.assertNotIn("wajib `bahaya`", h_jeda["contents"]["value"])
        self.assertIn("aman tanpa `bahaya`", h_jeda["contents"]["value"])

        h_vol = srv._hover({
            "textDocument": {"uri": uri_ok},
            "position": {"line": 2, "character": 3},
        })
        self.assertIsNotNone(h_vol)
        self.assertIn("baca_volatil", h_vol["contents"]["value"])

    def test_bench_cepat_unboxed_v210(self):
        proc = run_cli("bench", "--cepat")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = proc.stdout
        self.assertIn("[4. Mode Ketat Unboxed C++23 vs Python 3]", out)
        self.assertIn("LCG Unboxed Ketat", out)
        self.assertIn("Fib(33) Unboxed", out)
        self.assertIn("Verifikasi hasil lulus", out)


if __name__ == "__main__":
    unittest.main()

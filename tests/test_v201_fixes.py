"""Pengujian regresi TDD untuk tambalan bug Mohede v2.0.1.

Mencakup bug nyata yang ditemukan pada audit v2.0.1 di:
- mohede/transpiler.py (ArenaMohede alignment, async error tertangkap,
  JsonParserMohede, paritas Waktu/Berkas async & Berkas.hapus, Pass 3
  variabel global sebelum deklarasi, _collect_free_vars, Channel props)
- mohede/interpreter.py (async error tertangkap, async di loop/helper
  tetap paralel tanpa memblokir iterasi, tracer thread-safe)
- mohede/parser.py (asinkron/izin di dalam kelas, lambda anonim asinkron,
  validasi token FN pada _parse_lambda)
- mohede.py (mohede lepas tidak merusak [proyek], blokir path traversal,
  exact lock match, hash POSIX abaikan .git, cmd_uji await async,
  _run_native_program lokal .mohede_build)
- mohede/lsp.py (blok klien bebas false positive, rename lintas file &
  keyword & parameter, signatureHelp CRLF/nested/user-fn, codeAction
  parser, definition custom entry & buffer unsaved, hover async/member)
- vscode-mohede/ (extension.js Range/Kind/deactivate/_onData,
  languageData.js raw string/klien/gunakan/multiline kontrak/v2.0.1 API,
  tmLanguage.json fileTypes & builtins, examples/07 cleanup).
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.errors import MohedeError                    # noqa: E402
from mohede.interpreter import Interpreter               # noqa: E402
from mohede.lexer import Lexer                           # noqa: E402
from mohede.parser import Parser                         # noqa: E402
from mohede.transpiler import (                          # noqa: E402
    CPP_PRELUDE, UnsupportedFeature, transpile_program,
)


def parse_src(code, filename="<uji-fix>"):
    tokens = Lexer(code, filename).tokenize()
    return Parser(tokens, filename, code).parse()


def run_interp(code, filename="<uji-fix>"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, filename)
    return out.getvalue()


def run_cli(*args, cwd=None, env=None, inp=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT), capture_output=True, text=True,
        encoding="utf-8", timeout=300, env=full_env, input=inp)


class TestAsyncDanKonkurensiFixes(unittest.TestCase):
    def test_error_async_tertangkap_tidak_crash_interpreter(self):
        code = """
            asinkron tugas boom() {
                assert(salah, "ledakan async")
            }
            buat t = boom()
            coba {
                tunggu t
            } tangkap e {
                cetak("tertangkap:" + teks(e.contains("ledakan async")))
            }
            cetak("lanjut_aman")
        """
        out = run_interp(code)
        self.assertEqual(out.splitlines(), ["tertangkap:true", "lanjut_aman"])

    def test_error_async_via_galat_tidak_crash_interpreter(self):
        code = """
            asinkron tugas gagalCepat() {
                assert(salah, "galat_teramati")
            }
            buat t = gagalCepat()
            selama bukan t.selesai() {
                Waktu.tidur(0.01)
            }
            buat g = t.galat()
            cetak("galat:" + teks(g.contains("galat_teramati")))
        """
        out = run_interp(code)
        self.assertEqual(out.splitlines(), ["galat:true"])

    def test_async_dalam_loop_dan_helper_berjalan_paralel(self):
        code = """
            asinkron tugas lambat(n) {
                tunggu Waktu.tidurAsinkron(0.14)
                kembalikan n * 2
            }
            tugas mulaiHelper(n) {
                kembalikan lambat(n)
            }
            buat daftarTask = []
            untuk setiap i dari [1, 2, 3, 4] {
                daftarTask.push(mulaiHelper(i))
            }
            buat hasil = []
            untuk setiap t dari daftarTask {
                hasil.push(tunggu t)
            }
            cetak(hasil)

            // Konkurensi terstruktur `jalankan latar` tetap selesai saat blok berakhir.
            buat ch = saluran(1)
            {
                jalankan latar {
                    Waktu.tidur(0.04)
                    ch.kirim("selesai_terstruktur")
                }
            }
            cetak(ch.cobaTerima())
        """
        t0 = time.perf_counter()
        out = run_interp(code)
        elapsed = time.perf_counter() - t0
        self.assertEqual(out.splitlines(), ["[2, 4, 6, 8]", "selesai_terstruktur"])
        # Jika dijalankan sekuensial: 4 * 0.14 + 0.03 = 0.59s+.
        # Secara paralel: ~0.17s (< 0.42s).
        self.assertLess(
            elapsed, 0.42,
            f"Tugas asinkron dalam loop/helper terblokir sekuensial ({elapsed:.2f}s)")

    def test_asinkron_dan_izin_metode_dalam_kelas(self):
        code = """
            kelas Pekerja {
                tugas baru(faktor) { ini.faktor = faktor }
                asinkron tugas kalikanAsync(x) {
                    tunggu Waktu.tidurAsinkron(0.01)
                    kembalikan x * ini.faktor
                }
                izin(murni) tugas murniCoba(path) {
                    kembalikan Berkas.ada(path)
                }
            }
            buat p = Pekerja(3)
            cetak(tunggu p.kalikanAsync(14))
            coba {
                p.murniCoba("tidak_ada")
            } tangkap e {
                cetak("izin_tolak:" + teks(e.contains("Izin 'berkas'")))
            }
        """
        out = run_interp(code)
        self.assertEqual(out.splitlines(), ["42", "izin_tolak:true"])

    def test_parser_lambda_asinkron_dan_validasi_fn(self):
        out = run_interp("""
            buat t = (asinkron tugas(x) { kembalikan x + 1 })(41)
            cetak(tunggu t)
            asinkron tugas(x) { cetak("anon:" + teks(x)) }(7)
        """)
        self.assertIn("42", out)
        self.assertIn("anon:7", out)

        for bad in (
            "buat f = asinkron 123",
            "buat f = izin(murni) 123",
            "izin(murni) asinkron { cetak(1) }",
        ):
            with self.assertRaises(MohedeError, msg=f"Harus error: {bad}"):
                parse_src(bad)


class TestNativeTranspilerFixes(unittest.TestCase):
    def test_transpiler_static_checks(self):
        # 1. Pass 3: baca variabel top-level sebelum baris deklarasi harus gagal.
        with self.assertRaises(UnsupportedFeature):
            transpile_program(parse_src("cetak(belumAda)\nbuat belumAda = 1\n"))

        # 2. _collect_free_vars: tunggu & jalankan latar dalam lambda harus cek closure lokal.
        with self.assertRaises(UnsupportedFeature):
            transpile_program(parse_src("""
                tugas f() {
                    buat lokal = 10
                    buat g = tugas() { kembalikan tunggu lokal }
                    kembalikan g()
                }
                cetak(f())
            """))
        with self.assertRaises(UnsupportedFeature):
            transpile_program(parse_src("""
                tugas f() {
                    buat lokal = 10
                    buat g = tugas() {
                        buat t = jalankan latar { kembalikan lokal }
                        kembalikan t.tunggu()
                    }
                    kembalikan g()
                }
                cetak(f())
            """))

        # 3. Tidak memakai std::filesystem::u8path yang deprecated di C++20/23.
        self.assertNotIn("filesystem::u8path", CPP_PRELUDE)
        # 4. TaskStateMohede memiliki joinMtx + galatDitangani.
        self.assertIn("joinMtx", CPP_PRELUDE)
        self.assertIn("galatDitangani", CPP_PRELUDE)

    def test_native_paritas_async_error_json_berkas_saluran(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            txt_async = (base / "async_native.txt").as_posix()
            json_async = (base / "async_native.json").as_posix()
            hilang = (base / "tidak_ada.txt").as_posix()
            bad1 = base / "bad_num1.json"
            bad2 = base / "bad_num2.json"
            bad3 = base / "bad_num3.json"
            bad4 = base / "bad_esc.json"
            bad5 = base / "bad_ctrl.json"
            surr = base / "surrogate.json"
            bad1.write_text("1.2.3", encoding="utf-8")
            bad2.write_text("+5", encoding="utf-8")
            bad3.write_text("01", encoding="utf-8")
            bad4.write_text(r'"a\qb"', encoding="utf-8")
            bad5.write_bytes(b'"a\x01b"')
            surr.write_text(r'{"emoji":"\uD83D\uDE00","mix":"\uD83D\u0041"}',
                            encoding="utf-8")

            code = f"""
                asinkron tugas gagalAsync() {{
                    assert(salah, "boom_native")
                }}
                buat tg = gagalAsync()
                coba {{
                    tunggu tg
                }} tangkap e {{
                    cetak("caught:" + teks(e.contains("boom_native")))
                }}

                // Waktu.tidurAsinkron & Berkas.*Asinkron native
                buat td = Waktu.tidurAsinkron(0.02)
                cetak("tidur:" + teks(tunggu td))
                tunggu Berkas.tulisTeksAsinkron("{txt_async}", "halo native async")
                cetak("baca:" + (tunggu Berkas.bacaTeksAsinkron("{txt_async}")))
                tunggu Berkas.tulisJSONAsinkron("{json_async}", {{ ok: benar, n: 7 }})
                buat obj = tunggu Berkas.bacaJSONAsinkron("{json_async}")
                cetak("json:" + teks(obj.ok) + ":" + teks(obj.n))

                // Berkas.hapus file tidak ada harus error (paritas interpreter)
                coba {{
                    Berkas.hapus("{hilang}")
                    cetak("hapus:salah")
                }} tangkap e {{
                    cetak("hapus:error")
                }}

                // JsonParserMohede ketat menolak angka/escape/kontrol buruk
                buat daftarBuruk = [
                    "{bad1.as_posix()}",
                    "{bad2.as_posix()}",
                    "{bad3.as_posix()}",
                    "{bad4.as_posix()}",
                    "{bad5.as_posix()}"
                ]
                buat ditolak = 0
                untuk setiap fp dari daftarBuruk {{
                    coba {{
                        Berkas.bacaJSON(fp)
                    }} tangkap e {{
                        ditolak += 1
                    }}
                }}
                cetak("json_ditolak:" + teks(ditolak))

                // Surrogate UTF-16 valid & non-pasangan tidak menghilangkan huruf 'A'
                buat hs = Berkas.bacaJSON("{surr.as_posix()}")
                cetak("surr_ok:" + teks(hs.mix.endswith("A")))

                // Saluran properties & penolakan anggota asing
                buat ch = saluran(4)
                cetak("ch_props:" + teks(ch.kapasitas) + ":" + teks(ch.ditutup) + ":" + teks(ch.ukuran))
                coba {{
                    buat x = ch.anggotaTidakAda
                    cetak("ch_bad:salah")
                }} tangkap e {{
                    cetak("ch_bad:error")
                }}
            """
            src = base / "uji_native_fix.mhd"
            exe = base / "uji_native_fix.exe"
            src.write_text(code, encoding="utf-8")
            built = run_cli("build", str(src), "-o", str(exe))
            self.assertEqual(built.returncode, 0, built.stderr)
            res = subprocess.run(
                [str(exe)], capture_output=True, text=True,
                encoding="utf-8", timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), [
                "caught:true",
                "tidur:true",
                "baca:halo native async",
                "json:true:7",
                "hapus:error",
                "json_ditolak:5",
                "surr_ok:true",
                "ch_props:4:false:0",
                "ch_bad:error",
            ])


class TestCliPaketDanUjiFixes(unittest.TestCase):
    def test_lepas_nama_tidak_merusak_proyek_toml_dan_tolak_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj = base / "proyek"
            proj.mkdir()
            (proj / "mohede.toml").write_text(
                '[proyek]\nnama = "appku"\nversi = "2.0.1"\nentry = "utama.mhd"\n\n'
                '[dependensi]\nlib = "paket_mohede/lib.mhd"\n'
                'lib_extra = "paket_mohede/lib_extra.mhd"\n',
                encoding="utf-8")
            (proj / "paket_mohede").mkdir()
            (proj / "paket_mohede" / "lib.mhd").write_text("buat a = 1\n", encoding="utf-8")
            (proj / "paket_mohede" / "lib_extra.mhd").write_text("buat b = 2\n", encoding="utf-8")
            (proj / "mohede.lock").write_text(
                '# lock\n[[paket]]\nnama = "lib"\nversi = "1.0.0"\n'
                'sumber = "x"\npath = "p"\nsha256 = "aaa"\n\n'
                '[[paket]]\nnama = "lib_extra"\nversi = "1.0.0"\n'
                'sumber = "y"\npath = "q"\nsha256 = "bbb"\n',
                encoding="utf-8")
            rahasia = base / "rahasia.txt"
            rahasia.write_text("jangan hapus", encoding="utf-8")

            # 1. `lepas nama` dan `lepas versi` tidak boleh menghapus field di [proyek]
            for key in ("nama", "versi"):
                proc = run_cli("lepas", key, "--ke", str(proj))
                self.assertNotEqual(proc.returncode, 0)
            toml_now = (proj / "mohede.toml").read_text(encoding="utf-8")
            self.assertIn('nama = "appku"', toml_now)
            self.assertIn('versi = "2.0.1"', toml_now)

            # 2. Path traversal harus ditolak & file di luar proyek aman
            proc = run_cli("lepas", "../../rahasia.txt", "--ke", str(proj))
            self.assertNotEqual(proc.returncode, 0)
            self.assertTrue(rahasia.is_file())

            # 3. `lepas lib` hanya menghapus `lib`, bukan `lib_extra`
            proc = run_cli("lepas", "lib", "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            toml_after = (proj / "mohede.toml").read_text(encoding="utf-8")
            lock_after = (proj / "mohede.lock").read_text(encoding="utf-8")
            self.assertNotIn('lib = "paket_mohede/lib.mhd"', toml_after)
            self.assertIn('lib_extra = "paket_mohede/lib_extra.mhd"', toml_after)
            self.assertNotIn('nama = "lib"\n', lock_after)
            self.assertIn('nama = "lib_extra"', lock_after)

    def test_package_hash_abaikan_git_dan_versi_berkas_tunggal(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "mohede_cli_mod", str(ROOT / "mohede.py"))
        cli_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli_mod)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pkg = base / "pkg"
            pkg.mkdir()
            (pkg / "utama.mhd").write_text("tugas x() { kembalikan 1 }\n", encoding="utf-8")
            h1 = cli_mod._package_hash(pkg)
            git_dir = pkg / ".git"
            git_dir.mkdir()
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            h2 = cli_mod._package_hash(pkg)
            self.assertEqual(h1, h2)

            # Pasang berkas tunggal membaca versi dari mohede.toml milik sumber, bukan tujuan
            src_dir = base / "sumber_tunggal"
            src_dir.mkdir()
            (src_dir / "mohede.toml").write_text(
                '[proyek]\nnama = "mini"\nversi = "3.4.5"\n', encoding="utf-8")
            single = src_dir / "mini.mhd"
            single.write_text("tugas hi() { kembalikan 1 }\n", encoding="utf-8")
            proj = base / "proj_tujuan"
            proj.mkdir()
            proc = run_cli("tambah", str(single), "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn('versi = "3.4.5"',
                          (proj / "mohede.lock").read_text(encoding="utf-8"))

    def test_cmd_uji_menunggu_asinkron(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok_file = Path(tmp) / "uji_async_ok.mhd"
            ok_file.write_text(
                'asinkron tugas uji_sukses() {\n'
                '    tunggu Waktu.tidurAsinkron(0.01)\n'
                '    assert(1 + 1 == 2, "harus dua")\n'
                '}\n', encoding="utf-8")
            p_ok = run_cli("uji", str(ok_file))
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)

            bad_file = Path(tmp) / "uji_async_gagal.mhd"
            bad_file.write_text(
                'asinkron tugas uji_harus_gagal() {\n'
                '    tunggu Waktu.tidurAsinkron(0.01)\n'
                '    assert(salah, "gagal_di_async")\n'
                '}\n', encoding="utf-8")
            p_bad = run_cli("uji", str(bad_file))
            self.assertNotEqual(
                p_bad.returncode, 0,
                "cmd_uji melewatkan kegagalan di dalam asinkron tugas uji_*")
            self.assertIn("GAGAL", p_bad.stdout)

    def test_tracer_thread_safe_dengan_asinkron(self):
        from mohede.tracer import Tracer
        code = """
            asinkron tugas kerja(id) {
                buat v = id * 10
                kembalikan v
            }
            buat ts = []
            untuk setiap i dari [1, 2, 3, 4, 5] { ts.push(kerja(i)) }
            untuk setiap t dari ts { tunggu t }
        """
        interp = Interpreter()
        tracer = Tracer("uji.mhd")
        interp.tracer = tracer
        interp.run_source(code, "uji.mhd")
        seqs = [e["seq"] for e in tracer.events]
        self.assertTrue(hasattr(tracer, "_lock"))
        self.assertEqual(seqs, list(range(1, len(seqs) + 1)))


class TestLspServerFixes(unittest.TestCase):
    def _frame(self, payload):
        body = json.dumps(payload).encode("utf-8")
        return f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body

    def _unframe(self, raw):
        out = []
        idx = 0
        while idx < len(raw):
            end = raw.find(b"\r\n\r\n", idx)
            if end < 0:
                break
            header = raw[idx:end].decode("ascii", errors="replace")
            length = 0
            for line in header.splitlines():
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            start = end + 4
            body = raw[start:start + length]
            idx = start + length
            out.append(json.loads(body.decode("utf-8")))
        return out

    def _session(self, messages, cwd=None):
        payload = b"".join(self._frame(m) for m in messages)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), "lsp"],
            input=payload, capture_output=True, timeout=60, cwd=cwd)
        self.assertEqual(proc.returncode, 0,
                         proc.stderr.decode("utf-8", "replace"))
        responses = self._unframe(proc.stdout)
        return responses, {r["id"]: r for r in responses if "id" in r}

    def test_lsp_klien_rename_sighelp_codeaction_custom_entry_hover(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Paket lokal dengan custom entry di mohede.toml
            pkg = base / "paket_mohede" / "halo"
            (pkg / "src").mkdir(parents=True)
            (pkg / "mohede.toml").write_text(
                '[proyek]\nnama = "halo"\nversi = "1.0.0"\n'
                'entry = "src/masuk.mhd"\n', encoding="utf-8")
            (pkg / "src" / "masuk.mhd").write_text(
                "tugas salam() { kembalikan 1 }\n", encoding="utf-8")

            main = base / "utama.mhd"
            # Sengaja memakai CRLF (\r\n) untuk menguji signatureHelp!
            text = (
                "gunakan halo sebagai Halo\r\n"
                "asinkron tugas cek_saldo(saldo, bonus) { kembalikan saldo + bonus }\r\n"
                "buat skrip = klien {\r\n"
                '    buat c = status(0)\r\n'
                '    console.log(window.location.href, document.title)\r\n'
                '    efek(tugas() { pilih("#x") })\r\n'
                "}\r\n"
                "cetak(Halo.salam(), JSON.teks({ a: 1 }))\r\n"
                "cetak(panjang([1, 2]), cek_saldo(10, 20))\r\n"
            )
            main.write_bytes(text.encode("utf-8"))
            uri = main.as_uri()

            # Baris 0: gunakan halo sebagai Halo
            # Baris 1: asinkron tugas cek_saldo(saldo, bonus) { kembalikan saldo + bonus }
            # Baris 7: cetak(Halo.salam(), JSON.teks({ a: 1 }))
            # Baris 8: cetak(panjang([1, 2]), cek_saldo(10, 20))
            bad_uri = (base / "sintaks_buruk.mhd").as_uri()
            bad_text = "ulangi 5 { cetak(1) }\n"

            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "initialized", "params": {}},
                {"jsonrpc": "2.0", "method": "textDocument/didOpen",
                 "params": {"textDocument": {
                     "uri": uri, "languageId": "mohede", "version": 1, "text": text}}},
                # id 2: definition pada Halo.salam (custom entry src/masuk.mhd)
                {"jsonrpc": "2.0", "id": 2, "method": "textDocument/definition",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 7, "character": 12}}},
                # id 3: rename lintas file pada Halo.salam tidak boleh menyisipkan range file lain ke uri utama
                {"jsonrpc": "2.0", "id": 3, "method": "textDocument/rename",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 7, "character": 12},
                            "newName": "salamBaru"}},
                # id 4: prepareRename pada kata kunci 'buat' -> None
                {"jsonrpc": "2.0", "id": 4, "method": "textDocument/prepareRename",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 2, "character": 1}}},
                # id 5: rename ke kata kunci 'jika' -> ditolak (changes kosong)
                {"jsonrpc": "2.0", "id": 5, "method": "textDocument/rename",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 2, "character": 6},
                            "newName": "jika"}},
                # id 6: definition parameter 'saldo' di baris 1 harus tepat di (saldo), bukan di cek_saldo!
                {"jsonrpc": "2.0", "id": 6, "method": "textDocument/definition",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 1, "character": 53}}},
                # id 7: hover asinkron tugas cek_saldo
                {"jsonrpc": "2.0", "id": 7, "method": "textDocument/hover",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 8, "character": 25}}},
                # id 8: hover JSON.teks tidak boleh menampilkan builtin global teks(nilai)
                {"jsonrpc": "2.0", "id": 8, "method": "textDocument/hover",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 7, "character": 26}}},
                # id 9: signatureHelp pada CRLF & nested call cek_saldo(10, |20)
                {"jsonrpc": "2.0", "id": 9, "method": "textDocument/signatureHelp",
                 "params": {"textDocument": {"uri": uri},
                            "position": {"line": 8, "character": 37}}},
                # id 10: codeAction pada parser error `ulangi 5 { cetak(1) }`
                {"jsonrpc": "2.0", "method": "textDocument/didOpen",
                 "params": {"textDocument": {
                     "uri": bad_uri, "languageId": "mohede", "version": 1, "text": bad_text}}},
                {"jsonrpc": "2.0", "id": 10, "method": "textDocument/codeAction",
                 "params": {
                     "textDocument": {"uri": bad_uri},
                     "range": {"start": {"line": 0, "character": 0},
                               "end": {"line": 0, "character": 10}},
                     "context": {"diagnostics": [{
                         "range": {"start": {"line": 0, "character": 9},
                                   "end": {"line": 0, "character": 10}},
                         "message": "Diharapkan 'kali' setelah jumlah pengulangan, contoh: ulangi 5 kali { ... }",
                     }]}}},
                {"jsonrpc": "2.0", "id": 11, "method": "shutdown", "params": None},
                {"jsonrpc": "2.0", "method": "exit"},
            ]
            responses, by_id = self._session(messages, cwd=str(base))

            # 1. Diagnostik dokumen utama harus 0 (tidak ada false positive di blok klien)
            main_diags = [r["params"]["diagnostics"] for r in responses
                          if r.get("method") == "textDocument/publishDiagnostics"
                          and r["params"]["uri"] == uri]
            self.assertTrue(main_diags)
            self.assertEqual(
                main_diags[-1], [],
                f"False positive di blok klien: {main_diags[-1]}")

            # 2. Custom entry definition -> src/masuk.mhd
            defn = by_id[2]["result"]
            self.assertIsNotNone(defn)
            self.assertIn("masuk.mhd", defn["uri"])

            # 3. Rename lintas file tidak boleh menyisipkan baris 0 dari masuk.mhd ke utama.mhd!
            ren_cross = by_id[3]["result"]["changes"].get(uri, [])
            self.assertFalse(
                any(e["range"]["start"]["line"] == 0 for e in ren_cross),
                f"Range dari file impor bocor ke dokumen saat ini: {ren_cross}")

            # 4. prepareRename pada keyword 'buat' -> None
            self.assertIsNone(by_id[4]["result"])
            # 5. rename ke keyword 'jika' -> changes kosong
            self.assertEqual(by_id[5]["result"]["changes"], {})

            # 6. definition parameter 'saldo' di baris 1 -> kolom di dalam '(saldo', bukan 'cek_saldo'
            param_def = by_id[6]["result"]
            self.assertIsNotNone(param_def)
            expected_col = text.splitlines()[1].index("(saldo") + 1
            self.assertEqual(param_def["range"]["start"]["character"], expected_col)

            # 7. hover asinkron tugas mencantumkan 'asinkron'
            hov_async = by_id[7]["result"]["contents"]["value"]
            self.assertIn("asinkron", hov_async)

            # 8. hover JSON.teks tidak mencampurkan builtin global `teks(nilai)`
            hov_json = by_id[8]["result"]["contents"]["value"]
            self.assertIn("JSON.teks", hov_json)
            self.assertNotIn("teks(nilai)", hov_json)

            # 9. signatureHelp pada CRLF & nested call menemukan cek_saldo(saldo, bonus), param 1
            sig = by_id[9]["result"]
            self.assertIsNotNone(sig)
            self.assertIn("cek_saldo", sig["signatures"][0]["label"])
            self.assertEqual(sig["activeParameter"], 1)

            # 10. codeAction mengenali pesan parser "Diharapkan 'kali'..."
            acts = by_id[10]["result"]
            self.assertTrue(
                any("kali" in a["title"] for a in acts),
                f"Quickfix 'kali' tidak muncul untuk error parser: {acts}")


class TestVscodeExtensionFixes(unittest.TestCase):
    def test_language_data_dan_grammar_fixes(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = r"""
            const assert = require("assert");
            const fs = require("fs");
            const ld = require("./languageData.js");

            // 1. Raw string dengan ${...} tidak boleh jadi undeclared var
            const rawErrs = ld.analyzeDiagnostics(
                'buat css = r"color: ${variabelCss};"\n' +
                'buat css2 = r\x22\x22\x22width: ${lebarPalsu};\x22\x22\x22\n' +
                'cetak(css, css2)\n'
            );
            assert.strictEqual(rawErrs.length, 0,
                "Raw string false positive: " + JSON.stringify(rawErrs));

            // 2. Blok klien dengan window/document/console tidak boleh false positive
            const klienErrs = ld.analyzeDiagnostics(
                'buat s = klien {\n' +
                '  buat c = status(0)\n' +
                '  console.log(window.location.href, document.title, Math.PI)\n' +
                '}\n' +
                'cetak(s)\n'
            );
            assert.strictEqual(klienErrs.length, 0,
                "Blok klien false positive: " + JSON.stringify(klienErrs));

            // 3. `gunakan paketku` tanpa `sebagai` tidak boleh false positive
            const gunaErrs = ld.analyzeDiagnostics(
                'gunakan paketku\ncetak(paketku.jalan())\n'
            );
            assert.strictEqual(gunaErrs.length, 0,
                "gunakan tanpa sebagai false positive: " + JSON.stringify(gunaErrs));

            // 4. extractDocumentSymbols mengenali asinkron tugas, izin(...) tugas, reaktif, kekal
            const symDoc = [
                'asinkron tugas unduhData(url) { kembalikan url }',
                'izin(murni) tugas hitungAman(x) { kembalikan x * 2 }',
                'buat dasar = 10',
                'reaktif ganda = dasar * 2',
                'kekal sesi = 1',
            ].join("\n");
            const { symbols } = ld.extractDocumentSymbols(symDoc);
            const names = symbols.map(s => s.name);
            for (const want of ["unduhData", "hitungAman", "ganda", "sesi"]) {
                assert(names.includes(want), `Simbol '${want}' tidak terdeteksi: ${names}`);
            }

            // 5. getHover mendukung kontrak syarat/jamin multi-baris
            const multiDoc = [
                'tugas transfer(saldo, jumlah)',
                '    syarat jumlah > 0 dan saldo >= jumlah',
                '    jamin hasil >= 0 {',
                '    kembalikan saldo - jumlah',
                '}',
                'cetak(transfer(100, 30))',
            ].join("\n");
            const hov = ld.getHover(multiDoc, multiDoc.split("\n")[5], 8);
            assert(hov && hov.markdown.includes("Syarat") && hov.markdown.includes("Jamin"),
                "Hover multi-baris kontrak gagal: " + JSON.stringify(hov));

            // 6. v2.0.1 completion untuk async stdlib, string potong/ganti, task, saluran
            const httpComps = ld.getCompletions("", "KlienHTTP.").map(i => i.label);
            assert(httpComps.includes("dapatkanAsinkron"));
            const waktuComps = ld.getCompletions("", "Waktu.").map(i => i.label);
            assert(waktuComps.includes("tidurAsinkron"));
            const berkasComps = ld.getCompletions("", "Berkas.").map(i => i.label);
            assert(berkasComps.includes("bacaTeksAsinkron"));
            const strComps = ld.getCompletions('buat s = "halo"', "s.").map(i => i.label);
            assert(strComps.includes("potong") && strComps.includes("ganti"));
            const chComps = ld.getCompletions("buat ch = saluran(4)", "ch.").map(i => i.label);
            assert(chComps.includes("kirim") && chComps.includes("terima"));
            const taskComps = ld.getCompletions("buat t = Waktu.tidurAsinkron(1)", "t.").map(i => i.label);
            assert(taskComps.includes("tunggu") && taskComps.includes("selesai"));

            // 7. Grammar fileTypes memuat .mhd dan builtins memuat saluran/memoriMB/tanyaAI
            const grammar = JSON.parse(fs.readFileSync("./syntaxes/mohede.tmLanguage.json", "utf8"));
            assert(grammar.fileTypes.includes("mhd"),
                "tmLanguage fileTypes kehilangan 'mhd': " + JSON.stringify(grammar.fileTypes));
            const bMatch = grammar.repository.builtins.patterns[0].match;
            assert(bMatch.includes("saluran") && bMatch.includes("memoriMB") && bMatch.includes("tanyaAI"),
                "tmLanguage builtins kurang v2.0 builtins");

            console.log("LANGDATA_FIXES_OK");
        """
        proc = subprocess.run(
            [node, "-e", script], cwd=str(ROOT / "vscode-mohede"),
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("LANGDATA_FIXES_OK", proc.stdout)

    def test_extension_js_codeaction_kind_ondata_dan_deactivate(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = r"""
            const assert = require("assert");
            const Module = require("module");

            // Mock modul `vscode` agar extension.js dapat diuji langsung di Node.
            const registered = {};
            const mockVscode = {
                CompletionItemKind: {
                    Text: 0, Method: 1, Function: 2, Constructor: 3, Field: 4,
                    Variable: 5, Class: 6, Interface: 7, Module: 8, Property: 9,
                    Unit: 10, Value: 11, Enum: 12, Keyword: 13, Snippet: 14,
                    Color: 15, File: 16, Reference: 17, Folder: 18, EnumMember: 19,
                    Constant: 20, Struct: 21, Event: 22, Operator: 23, TypeParameter: 24,
                },
                DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2, Hint: 3 },
                CodeActionKind: { QuickFix: "quickfix" },
                Range: class Range {
                    constructor(sl, sc, el, ec) {
                        this.start = { line: sl, character: sc };
                        this.end = { line: el, character: ec };
                    }
                },
                Position: class Position {
                    constructor(l, c) { this.line = l; this.character = c; }
                },
                Location: class Location { constructor(u, r) { this.uri = u; this.range = r; } },
                MarkdownString: class MarkdownString { constructor(v) { this.value = v; } },
                CompletionItem: class CompletionItem { constructor(l, k) { this.label = l; this.kind = k; } },
                SnippetString: class SnippetString { constructor(v) { this.value = v; } },
                Hover: class Hover { constructor(c) { this.contents = c; } },
                CodeAction: class CodeAction { constructor(t, k) { this.title = t; this.kind = k; } },
                WorkspaceEdit: class WorkspaceEdit {
                    constructor() { this.edits = []; }
                    replace(u, r, t) { this.edits.push({ u, r, t }); }
                },
                Uri: { parse: (s) => ({ toString: () => s }) },
                window: {
                    createOutputChannel: () => ({ append() {}, dispose() {} }),
                },
                workspace: {
                    workspaceFolders: [],
                    textDocuments: [],
                    onDidOpenTextDocument: () => ({ dispose() {} }),
                    onDidChangeTextDocument: () => ({ dispose() {} }),
                    onDidSaveTextDocument: () => ({ dispose() {} }),
                    onDidCloseTextDocument: () => ({ dispose() {} }),
                },
                languages: {
                    createDiagnosticCollection: () => ({ set() {}, delete() {}, dispose() {} }),
                    registerCompletionItemProvider: (_sel, prov) => { registered.completion = prov; return { dispose() {} }; },
                    registerHoverProvider: (_sel, prov) => { registered.hover = prov; return { dispose() {} }; },
                    registerSignatureHelpProvider: (_sel, prov) => { registered.sig = prov; return { dispose() {} }; },
                    registerDefinitionProvider: (_sel, prov) => { registered.def = prov; return { dispose() {} }; },
                    registerCodeActionProvider: (_sel, prov) => { registered.codeAction = prov; return { dispose() {} }; },
                    registerRenameProvider: (_sel, prov) => { registered.rename = prov; return { dispose() {} }; },
                },
            };

            const origLoad = Module._load;
            Module._load = function(request, parent, isMain) {
                if (request === "vscode") return mockVscode;
                return origLoad.apply(this, arguments);
            };

            const ext = require("./extension.js");
            const ctx = { subscriptions: [] };
            ext.activate(ctx);

            // 1. Test MohedeLspClient._onData tahan header rusak (tidak macet)
            assert(ext.MohedeLspClient, "MohedeLspClient harus diekspor untuk verifikasi");
            const client = new ext.MohedeLspClient(null);
            let gotDiag = null;
            client.onDiagnostics = (p) => { gotDiag = p; };
            const validPayload = JSON.stringify({
                jsonrpc: "2.0",
                method: "textDocument/publishDiagnostics",
                params: { uri: "file:///a.mhd", diagnostics: [] },
            });
            client._onData(Buffer.from(
                "X-Bad-Header: 1\r\n\r\n" +
                `Content-Length: ${Buffer.byteLength(validPayload)}\r\n\r\n${validPayload}`
            ));
            assert(gotDiag && gotDiag.uri === "file:///a.mhd",
                "_onData macet setelah header tanpa Content-Length");

            // 2. Test provideCodeActions menerima vscode.Range (bukan Position) dan mengirim start/end valid
            let capturedParams = null;
            const fakeClient = {
                proc: { killCalled: false, kill() { this.killCalled = true; } },
                async call(method, params) {
                    capturedParams = { method, params };
                    if (method === "textDocument/completion") {
                        // LSP kind 2 = Method, LSP kind 14 = Keyword (1-based)
                        return [
                            { label: "dapatkan", kind: 2 },
                            { label: "buat", kind: 14 },
                        ];
                    }
                    return [];
                },
            };
            ext._setServerClientForTest(fakeClient);

            (async () => {
                const doc = {
                    uri: { toString: () => "file:///tes.mhd" },
                    getText: () => "buat x = 1\n",
                    lineAt: () => ({ text: "buat x = 1" }),
                };
                // 2a. CompletionItemKind 1-based LSP -> 0-based VS Code
                const comps = await registered.completion.provideCompletionItems(
                    doc, new mockVscode.Position(0, 5));
                assert.strictEqual(comps[0].kind, mockVscode.CompletionItemKind.Method,
                    `Expected Method (1), got ${comps[0].kind}`);
                assert.strictEqual(comps[1].kind, mockVscode.CompletionItemKind.Keyword,
                    `Expected Keyword (13), got ${comps[1].kind}`);

                // 2b. provideCodeActions dengan vscode.Range
                await registered.codeAction.provideCodeActions(
                    doc,
                    new mockVscode.Range(0, 2, 0, 8),
                    { diagnostics: [] }
                );
                assert.strictEqual(capturedParams.method, "textDocument/codeAction");
                assert.strictEqual(capturedParams.params.range.start.line, 0);
                assert.strictEqual(capturedParams.params.range.start.character, 2);
                assert.strictEqual(capturedParams.params.range.end.line, 0);
                assert.strictEqual(capturedParams.params.range.end.character, 8);

                // 2c. deactivate() membersihkan server client
                let stopped = false;
                fakeClient.stop = () => { stopped = true; };
                ext.deactivate();
                assert.strictEqual(stopped, true, "deactivate() harus memanggil stop() pada LSP client");

                console.log("EXTENSION_JS_FIXES_OK");
            })().catch(err => {
                console.error(err);
                process.exit(1);
            });
        """
        proc = subprocess.run(
            [node, "-e", script], cwd=str(ROOT / "vscode-mohede"),
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("EXTENSION_JS_FIXES_OK", proc.stdout)


class TestContoh07Kebersihan(unittest.TestCase):
    def test_contoh_07_tidak_tinggalkan_file_sementara(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_cli(
                "run", "--interpret",
                str(ROOT / "examples" / "07_asinkron_dan_paket.mhd"),
                cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(
                (Path(tmp) / "catatan_async.txt").exists(),
                "examples/07_asinkron_dan_paket.mhd meninggalkan catatan_async.txt")


if __name__ == "__main__":
    unittest.main()

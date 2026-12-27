"""Suite uji TDD untuk toolchain C++23 mandiri (`bin/mohede.exe`) dan
launcher terminal `jalan.kode` (Mohede v2.2.0).

Jalankan:
    python -m unittest tests/test_native_cli.py -v
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN_EXE = ROOT / "bin" / "mohede.exe"
BUILD_PS1 = ROOT / "native_cli" / "build_cli.ps1"
JALAN_CMD = ROOT / "jalan.kode.cmd"


def _ensure_native_binary():
    if BIN_EXE.is_file():
        return
    if shutil.which("g++") is None:
        raise unittest.SkipTest("g++ tidak tersedia untuk membangun bin/mohede.exe")
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(BUILD_PS1)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", timeout=180,
    )
    if proc.returncode != 0 or not BIN_EXE.is_file():
        raise AssertionError(
            f"Gagal membangun bin/mohede.exe:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )


def _env_with_root_on_path():
    env = os.environ.copy()
    env["PATH"] = str(ROOT) + os.pathsep + env.get("PATH", "")
    return env


class TestNativeCliDanJalanKode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _ensure_native_binary()

    def _run_native(self, *args, cwd=None, input_text=None, timeout=60):
        return subprocess.run(
            [str(BIN_EXE), *args],
            cwd=str(cwd or ROOT),
            input=input_text,
            capture_output=True, text=True, encoding="utf-8",
            timeout=timeout,
        )

    def _run_py_interpret(self, filepath, cwd=None, input_text=None, timeout=120):
        return subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), "run", "--interpret", str(filepath)],
            cwd=str(cwd or ROOT),
            input=input_text,
            capture_output=True, text=True, encoding="utf-8",
            timeout=timeout,
        )

    # 1. Kompilasi, eksistensi binary mandiri, versi, & bantuan
    def test_compile_dan_versi_standalone(self):
        self.assertTrue(BIN_EXE.is_file(), "bin/mohede.exe wajib tersedia")
        self.assertTrue(JALAN_CMD.is_file(), "jalan.kode.cmd wajib tersedia di root")
        self.assertGreater(BIN_EXE.stat().st_size, 500_000)

        v = self._run_native("versi", "--tanpa-python")
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertIn("Mohede 3.3.0", v.stdout)
        self.assertIn("Native Standalone C++23", v.stdout)

        h = self._run_native("bantuan", "--tanpa-python")
        self.assertEqual(h.returncode, 0, h.stderr)
        self.assertIn("jalan.kode", h.stdout)
        self.assertIn("--tanpa-python", h.stdout)
        self.assertIn("--profil inti", h.stdout)
        self.assertIn("bersih", h.stdout)
        self.assertIn("--sistem", h.stdout)
        self.assertIn("[demo eksperimental]", h.stdout)

    # 2. Paritas byte-for-byte keempat contoh inti 100% tanpa Python
    def test_paritas_contoh_inti_tanpa_python(self):
        examples = [
            "examples/01_dasar.mhd",
            "examples/05_benchmark_kecepatan.mhd",
            "examples/08_ketat_pola_native_oop.mhd",
            "examples/09_gaya_kertas_anak.mhd",
        ]
        for rel in examples:
            with self.subTest(contoh=rel):
                py_res = self._run_py_interpret(ROOT / rel)
                self.assertEqual(py_res.returncode, 0, py_res.stderr)
                nat_res = self._run_native("run", "--tanpa-python", str(ROOT / rel))
                self.assertEqual(nat_res.returncode, 0, nat_res.stderr)
                self.assertEqual(nat_res.stdout, py_res.stdout)

    # 3. UTF-8 BOM + CRLF + Gaya Kertas penuh + tanya stdin + syarat/jamin + 0 bentrokan keyword
    def test_utf8_bom_crlf_dan_gaya_kertas_lengkap(self):
        code = (
            'tanya nama "Nama: "\n'
            'tulis "Halo", nama\n'
            'simpan skor = 10\n'
            'jika skor lebih besar atau sama dengan 10 maka tulis "cukup"\n'
            'ubah skor jadi 12\n'
            'tambah skor dengan 3\n'
            'kurangi skor dengan 5\n'
            'tulis "skor=", skor\n'
            'hitung i dari 1 sampai 3\n'
            '    tulis "naik", i\n'
            'selesai\n'
            'hitung dari 3 sampai 1\n'
            '    tulis "turun", angka\n'
            'selesai\n'
            'hitung g dari 0 sampai 4 langkah 2\n'
            '    tulis "langkah", g\n'
            'selesai\n'
            'untuk j dari 1..3\n'
            '    tulis "rentang", j\n'
            'selesai\n'
            'tugas bagiPositif(a: bulat, b: bulat): bulat\n'
            '    syarat b > 0\n'
            '    jamin hasil >= 0\n'
            '{\n'
            '    kembalikan int(a / b)\n'
            '}\n'
            'tulis bagiPositif(20, 4)\n'
            'coba\n'
            '    tulis bagiPositif(10, 0)\n'
            'tangkap err\n'
            '    tulis "syarat-tertangkap"\n'
            'selesai\n'
            'buat aktif = benar\n'
            'buat hasilPola = cocokkan 2 {\n'
            '    pola 1 | 2 jika aktif => { ok: benar, nilai: 2 }\n'
            '    lainnya => { ok: salah, nilai: 0 }\n'
            '}\n'
            'tulis hasilPola.ok, hasilPola.nilai\n'
            'kelas Hewan {\n'
            '    tugas suara() { kembalikan "..." }\n'
            '}\n'
            'kelas Kucing warisi Hewan {\n'
            '    tugas suara() { kembalikan "meong" }\n'
            '}\n'
            'buat h = Kucing()\n'
            'tulis adalah(h, Hewan), h.suara()\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "gaya_kertas_bom.mhd"
            raw = b"\xef\xbb\xbf" + code.replace("\n", "\r\n").encode("utf-8")
            fp.write_bytes(raw)

            py_res = self._run_py_interpret(fp, input_text="Rina\n")
            self.assertEqual(py_res.returncode, 0, py_res.stderr)
            nat_res = self._run_native("run", "--tanpa-python", str(fp), input_text="Rina\n")
            self.assertEqual(nat_res.returncode, 0, nat_res.stderr)
            self.assertEqual(nat_res.stdout, py_res.stdout)
            self.assertIn("Halo Rina", nat_res.stdout)
            self.assertIn("syarat-tertangkap", nat_res.stdout)
            self.assertIn("true meong", nat_res.stdout)

    # 4. check (sintaks saja) vs check --ketat & rapikan atomik pada folder campuran
    def test_check_ketat_dan_rapikan_atomik(self):
        ok08 = self._run_native("check", "--ketat", "--tanpa-python",
                                str(ROOT / "examples/08_ketat_pola_native_oop.mhd"))
        self.assertEqual(ok08.returncode, 0, ok08.stderr)
        ok09 = self._run_native("check", "--ketat", "--tanpa-python",
                                str(ROOT / "examples/09_gaya_kertas_anak.mhd"))
        self.assertEqual(ok09.returncode, 0, ok09.stderr)

        cek09 = self._run_native("rapikan", "--cek", "--tanpa-python",
                                 str(ROOT / "examples/09_gaya_kertas_anak.mhd"))
        self.assertEqual(cek09.returncode, 0, cek09.stdout + cek09.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            # Plain check (tanpa --ketat) harus sintaks-saja walau tipe salah!
            bad_type = tmp_p / "bad_type.mhd"
            bad_type.write_text('buat x: bulat = "bukan angka"\n', encoding="utf-8")
            plain = self._run_native("check", "--tanpa-python", str(bad_type))
            self.assertEqual(plain.returncode, 0, plain.stderr)
            strict = self._run_native("check", "--ketat", "--tanpa-python", str(bad_type))
            self.assertNotEqual(strict.returncode, 0)

            # Mutasi tetap, uninit typed var, & cocokkan logika tak lengkap ditolak --ketat
            bad_cases = {
                "const_mut.mhd": "tetap K = 1\nK = 2\n",
                "uninit.mhd": "buat n: bulat\n",
                "incomp_match.mhd": 'buat f: logika = benar\nbuat s: teks = cocokkan f {\n    pola benar => "ya"\n}\n',
            }
            for nm, src in bad_cases.items():
                p = tmp_p / nm
                p.write_text(src, encoding="utf-8")
                r = self._run_native("check", "--ketat", "--tanpa-python", str(p))
                self.assertNotEqual(r.returncode, 0, f"Seharusnya ditolak --ketat: {nm}")

            # Folder campuran untuk uji atomisitas rapikan!
            mix = tmp_p / "mix"
            mix.mkdir()
            messy = mix / "a_berantakan.mhd"
            messy_orig = "jika benar maka\ntulis \"acak\"\nselesai\n"
            messy.write_text(messy_orig, encoding="utf-8")
            ui_file = mix / "z_tampilan.mhd"
            ui_file.write_text('tampilan Kartu() {\nTampilan.elemen("p", "Halo")\n}\n', encoding="utf-8")

            # Dengan --tanpa-python: wajib gagal & TIDAK memodifikasi a_berantakan.mhd!
            r_no_py = self._run_native("rapikan", "--tanpa-python", str(mix))
            self.assertNotEqual(r_no_py.returncode, 0)
            self.assertEqual(messy.read_text(encoding="utf-8"), messy_orig,
                             "rapikan gagal namun sempat menimpa file pertama (tidak atomik!)")

            # Tanpa --tanpa-python: fallback utuh ke mohede.py dan berhasil merapikan!
            r_fb = self._run_native("rapikan", str(mix))
            self.assertEqual(r_fb.returncode, 0, r_fb.stdout + r_fb.stderr)
            self.assertIn('    tulis "acak"', messy.read_text(encoding="utf-8"))

    # 5. Pemindai statis pra-eksekusi: 0 side-effect ganda & sadar shadowing lokal
    def test_fallback_statis_tanpa_side_effect_ganda_dan_shadowing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            db_script = tmp_p / "pakai_db.mhd"
            db_script.write_text(
                'tulis "SEKALI"\n'
                'buat db = BasisData.buka(":memory:")\n'
                'db.tutup()\n'
                'tulis "OK"\n',
                encoding="utf-8",
            )
            # Mode --tanpa-python: tolak SEBELUM menjalankan baris 1 (0 output "SEKALI")
            no_py = self._run_native("run", "--tanpa-python", str(db_script))
            self.assertNotEqual(no_py.returncode, 0)
            self.assertEqual(no_py.stdout, "", "Baris sebelum BasisData tidak boleh sempat dieksekusi!")
            self.assertIn("--tanpa-python", no_py.stderr)

            # Mode default (auto-fallback): hanya cetak "SEKALI" tepat 1x!
            fb = self._run_native("run", str(db_script))
            self.assertEqual(fb.returncode, 0, fb.stderr)
            self.assertEqual(fb.stdout.splitlines(), ["SEKALI", "OK"])

            # Method parsial khusus Python (Kripto.uuid) juga terdeteksi sebelum eksekusi
            uuid_script = tmp_p / "pakai_uuid.mhd"
            uuid_script.write_text(
                'tulis "SEBELUM"\n'
                'buat u = Kripto.uuid()\n'
                'tulis panjang(u)\n',
                encoding="utf-8",
            )
            no_py_u = self._run_native("run", "--tanpa-python", str(uuid_script))
            self.assertNotEqual(no_py_u.returncode, 0)
            self.assertEqual(no_py_u.stdout, "")
            fb_u = self._run_native("run", str(uuid_script))
            self.assertEqual(fb_u.returncode, 0, fb_u.stderr)
            self.assertEqual(fb_u.stdout.splitlines(), ["SEBELUM", "36"])

            # Shadowing lokal: buat Layanan = { ok: 42 } berjalan 100% di --tanpa-python!
            shadow_script = tmp_p / "shadow_layanan.mhd"
            shadow_script.write_text(
                'buat Layanan = { ok: 42 }\n'
                'tulis Layanan.ok\n',
                encoding="utf-8",
            )
            sh = self._run_native("run", "--tanpa-python", str(shadow_script))
            self.assertEqual(sh.returncode, 0, sh.stderr)
            self.assertEqual(sh.stdout.splitlines(), ["42"])

    # 6. build --tanpa-python menghasilkan .exe mandiri + 0 sisa native-* di .mohede_build
    def test_build_exe_mandiri_tanpa_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            for rel, out_name in [
                ("examples/09_gaya_kertas_anak.mhd", "anak_mandiri.exe"),
                ("examples/08_ketat_pola_native_oop.mhd", "oop_mandiri.exe"),
            ]:
                with self.subTest(build=rel):
                    out_exe = tmp_p / out_name
                    b = self._run_native("build", "--tanpa-python", str(ROOT / rel),
                                         "-o", str(out_exe), cwd=tmp_p, timeout=120)
                    self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
                    self.assertTrue(out_exe.is_file())
                    self.assertGreater(out_exe.stat().st_size, 100_000)

                    # Jalankan .exe hasil build di folder terisolasi (tanpa source / helper)
                    iso = tmp_p / f"run_{out_exe.stem}"
                    iso.mkdir()
                    exe_run = subprocess.run(
                        [str(out_exe)], cwd=str(iso),
                        capture_output=True, text=True, encoding="utf-8", timeout=60,
                    )
                    self.assertEqual(exe_run.returncode, 0, exe_run.stderr)

                    py_ref = self._run_py_interpret(ROOT / rel)
                    self.assertEqual(py_ref.returncode, 0, py_ref.stderr)
                    self.assertEqual(exe_run.stdout, py_ref.stdout)

            # Pastikan 0 sisa direktori .mohede_build di CWD build!
            self.assertFalse((tmp_p / ".mohede_build").exists(),
                             "Direktori sementara .mohede_build tidak dibersihkan!")

    # 7. jalan.kode di PowerShell 5.1 & CMD + 5 skenario smart entry tanpa argumen
    def test_jalan_kode_powershell_cmd_dan_smart_entry(self):
        env = _env_with_root_on_path()
        py09 = self._run_py_interpret(ROOT / "examples/09_gaya_kertas_anak.mhd")
        self.assertEqual(py09.returncode, 0, py09.stderr)

        # PowerShell 5.1: ketik langsung `jalan.kode examples\09_gaya_kertas_anak.mhd`
        ps = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "jalan.kode --tanpa-python examples\\09_gaya_kertas_anak.mhd"],
            cwd=str(ROOT), env=env, capture_output=True, text=True,
            encoding="utf-8", timeout=60,
        )
        self.assertEqual(ps.returncode, 0, ps.stderr)
        self.assertEqual(ps.stdout, py09.stdout)

        # CMD: ketik langsung `jalan.kode examples\09_gaya_kertas_anak.mhd`
        cm = subprocess.run(
            ["cmd", "/c", "jalan.kode --tanpa-python examples\\09_gaya_kertas_anak.mhd"],
            cwd=str(ROOT), env=env, capture_output=True, text=True,
            encoding="utf-8", timeout=60,
        )
        self.assertEqual(cm.returncode, 0, cm.stderr)
        self.assertEqual(cm.stdout, py09.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # (a) Folder dengan mohede.toml -> entry = "app.mhd"
            d_toml = base / "proj_toml"
            d_toml.mkdir()
            (d_toml / "mohede.toml").write_text('[proyek]\nnama = "uji"\nentry = "app.mhd"\n', encoding="utf-8")
            (d_toml / "app.mhd").write_text('tulis "DARI_TOML"\n', encoding="utf-8")
            (d_toml / "lain.mhd").write_text('tulis "BUKAN_INI"\n', encoding="utf-8")
            r_toml = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_toml), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(r_toml.returncode, 0, r_toml.stderr)
            self.assertEqual(r_toml.stdout.splitlines(), ["DARI_TOML"])

            # (b) Folder dengan utama.mhd
            d_utama = base / "proj_utama"
            d_utama.mkdir()
            (d_utama / "utama.mhd").write_text('tulis "DARI_UTAMA"\n', encoding="utf-8")
            (d_utama / "ekstra.mhd").write_text('tulis "EKSTRA"\n', encoding="utf-8")
            r_utama = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_utama), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(r_utama.returncode, 0, r_utama.stderr)
            self.assertEqual(r_utama.stdout.splitlines(), ["DARI_UTAMA"])

            # (c) Folder dengan tepat 1 file *.mhd
            d_one = base / "proj_satu"
            d_one.mkdir()
            (d_one / "skrip_tunggal.mhd").write_text('tulis "TUNGGAL"\n', encoding="utf-8")
            r_one = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_one), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(r_one.returncode, 0, r_one.stderr)
            self.assertEqual(r_one.stdout.splitlines(), ["TUNGGAL"])

            # (d) Folder dengan >1 file *.mhd (tanpa mohede.toml / utama.mhd) -> pesan ramah
            d_multi = base / "proj_multi"
            d_multi.mkdir()
            (d_multi / "alpha.mhd").write_text('tulis "A"\n', encoding="utf-8")
            (d_multi / "beta.mhd").write_text('tulis "B"\n', encoding="utf-8")
            r_multi = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_multi), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertNotEqual(r_multi.returncode, 0)
            self.assertIn("alpha.mhd", r_multi.stdout)
            self.assertIn("beta.mhd", r_multi.stdout)
            self.assertIn("jalan.kode", r_multi.stdout)

            # (e) Folder kosong (0 file *.mhd) -> REPL interaktif
            d_empty = base / "proj_kosong"
            d_empty.mkdir()
            r_repl = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_empty), env=env, input="1 + 2\nkeluar\n",
                capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(r_repl.returncode, 0, r_repl.stderr)
            self.assertIn("3", r_repl.stdout)

    # 8. Keamanan CWE-426: binary standalone tidak boleh mengeksekusi mohede.py dari CWD
    def test_cwe426_standalone_tidak_eksekusi_mohede_py_di_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            solo_dir = base / "solo_dist" / "bin"
            solo_dir.mkdir(parents=True)
            solo_exe = solo_dir / "mohede.exe"
            shutil.copy2(BIN_EXE, solo_exe)

            untrusted = base / "untrusted_cwd"
            untrusted.mkdir()
            marker = untrusted / "HIJACKED.txt"
            (untrusted / "mohede.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned', encoding='utf-8')\n",
                encoding="utf-8",
            )
            script = untrusted / "pakai_db.mhd"
            script.write_text('buat db = BasisData.buka(":memory:")\ndb.tutup()\n', encoding="utf-8")

            proc = subprocess.run(
                [str(solo_exe), "run", str(script)],
                cwd=str(untrusted), capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertNotEqual(proc.returncode, 0, "Standalone mohede.exe harus menolak tanpa mohede.py resmi")
            self.assertFalse(marker.exists(), "CWE-426: mohede.exe mengeksekusi mohede.py dari CWD!")

    def test_nilai_cadangan_dan_angka_melimpah(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "cek.mhd"
            for expr, valid in [('kosong ?? 3', True), ('kosong jikaKosong "x"', False)]:
                src.write_text("buat x: bulat = " + expr, encoding="utf-8")
                res = self._run_native("check", "--ketat", "--tanpa-python", str(src))
                self.assertEqual(res.returncode == 0, valid, res.stdout + res.stderr)
            src.write_text("tulis 1e999", encoding="utf-8")
            res = self._run_native("run", "--tanpa-python", str(src))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Error Leksikal", res.stdout + res.stderr)

    # 9. Matriks paritas penuh 3-mesin: Python interpreter == C++ VM == C++ build .exe
    def test_matriks_paritas_vm_build_dan_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            norm_json = base / "data.json"
            norm_json.write_text('{"k": 7, "k": 9}', encoding="utf-8")
            bom_json = base / "bom.json"
            bom_json.write_bytes(b'\xef\xbb\xbf{"k": 7, "k": 9}')
            sub_log = base / "nested" / "sub" / "catatan.txt"
            missing_f = base / "tidak_ada_sama_sekali.txt"

            code = f'''
buat jumlahPanggilan = 0
tulis [], [1, 2]
tulis jumlahPanggilan++ jikaKosong jumlahPanggilan++
tulis jumlahPanggilan, kosong ?? kosong jikaKosong 99
tulis 0 atau 7, 1 dan 2, [] dan 5, salah ?? benar, "" ?? "x"
tulis 7 ?? (1 / 0), 1 atau (1 / 0), 0 dan (1 / 0)

// 1. Block-scope shadowing
buat x = 10
jika benar {{
    tulis "shadow1", x
    buat x = 20
    tulis "shadow2", x
}}
tulis "shadow3", x

// 2. ++/-- pada string harus error (tertangkap coba/tangkap)
buat s = "halo"
coba {{
    s++
    tulis "GAGAL_INC"
}} tangkap e {{
    tulis "INC_ERR_OK"
}}

// 3. Arity error & missing key/field harus tertangkap coba/tangkap (bukan crash std::out_of_range)
coba {{
    akar()
    tulis "GAGAL_AKAR"
}} tangkap e {{
    tulis "AKAR_ERR_OK"
}}

buat mp = {{ a: 1, b: 2 }}
tulis "get", mp.get("a", 0), mp.get("z", 99), mp.contains("b"), mp.len()
coba {{
    buat v = mp.hilang
    tulis "GAGAL_MAP_DOT", v
}} tangkap e {{
    tulis "MAP_DOT_ERR_OK"
}}
coba {{
    buat v = mp["hilang"]
    tulis "GAGAL_MAP_IDX", v
}} tangkap e {{
    tulis "MAP_IDX_ERR_OK"
}}

// 4. Runtime type check & const redeclaration
coba {{
    buat n: bulat = "salah"
    tulis "GAGAL_TYPE", n
}} tangkap e {{
    tulis "TYPE_ERR_OK"
}}
coba {{
    tetap C1 = 1
    C1 = 2
    tulis "GAGAL_CONST"
}} tangkap e {{
    tulis "CONST_ERR_OK"
}}

// 5. Koleksi, string, & builtin parity
buat xs = [3, 1, 2]
tulis "push", xs.push(4)
tulis "pop0", xs.pop(0), xs
tulis "urut", xs.urut(n => -n)
tulis "join", xs.join()
tulis "lmeta", xs.contains(2), xs.index(4), xs.irisan(0, 2), xs.jumlah(), xs.len()

buat kata = "  satu   dua  tiga "
tulis "str", kata.trim().split(), kata.trim().startswith("satu"), kata.trim().endswith("tiga"), kata.contains("dua"), kata.len()
tulis "b_str", upper("ab"), lower("CD"), trim(" hi "), split("a b"), join(["x", "y"], "-")
tulis "b_math", minimum(9, 2, 5), maksimum(9, 2, 5), tip(123), 2 ** 62
assert(benar, "ok")
tulis "int_ok", int(" 1_000 "), int("3.9")
coba {{
    tulis int("12abc")
}} tangkap e {{
    tulis "INT_STR_ERR_OK"
}}
coba {{
    tulis int(benar)
}} tangkap e {{
    tulis "INT_BOOL_ERR_OK"
}}

// 6. Parser looksLikeMapLiteral: lambda blok kosong & map ber-kunci angka di cocokkan
buat kosongFn = a => {{}}
tulis "empty_lambda", kosongFn(1)
buat mAngka = cocokkan 1 {{
    pola 1 => {{ 1: "satu" }}
    lainnya => {{}}
}}
tulis "map_num_key", mAngka[1]

// 7. induk sebagai bound method value
kelas Dasar {{
    tugas salam() {{ kembalikan "halo-dasar" }}
}}
kelas Turunan warisi Dasar {{
    tugas ujiInduk() {{
        buat fnS = induk.salam
        kembalikan fnS() + "!"
    }}
}}
buat tr = Turunan()
tulis "induk_val", tr.ujiInduk()

// 8. JSON duplicate key, surrogate pair, & Berkas parity
buat j1 = JSON.urai("{{\\"a\\": 1, \\"a\\": 2, \\"e\\": \\"\\\\uD83D\\\\uDE00\\"}}")
tulis "json_dup", j1.a, panjang(j1.e)
buat jb = Berkas.bacaJSON({str(norm_json).replace(chr(92), "/")!r})
tulis "norm_json", jb.k
tulis "env_empty", Berkas.env("MOHEDE_ENV_TIDAK_ADA_XYZ_999") == ""
Berkas.tambahTeks({str(sub_log).replace(chr(92), "/")!r}, "baris1")
tulis "tambah_ok", Berkas.baca({str(sub_log).replace(chr(92), "/")!r})
coba {{
    Berkas.hapus({str(missing_f).replace(chr(92), "/")!r})
    tulis "GAGAL_HAPUS"
}} tangkap e {{
    tulis "HAPUS_ERR_OK"
}}
'''
            src = base / "matriks.mhd"
            src.write_text(code, encoding="utf-8")

            py_res = self._run_py_interpret(src, cwd=base)
            self.assertEqual(py_res.returncode, 0, py_res.stderr)

            if sub_log.exists():
                sub_log.unlink()
            vm_res = self._run_native("run", "--tanpa-python", str(src), cwd=base)
            self.assertEqual(vm_res.returncode, 0, vm_res.stderr)
            self.assertEqual(vm_res.stdout, py_res.stdout, "Selisih VM C++ vs Python interpreter")

            if sub_log.exists():
                sub_log.unlink()
            out_exe = base / "matriks.exe"
            bld = self._run_native("build", "--tanpa-python", str(src), "-o", str(out_exe), cwd=base, timeout=120)
            self.assertEqual(bld.returncode, 0, bld.stdout + bld.stderr)
            exe_res = subprocess.run([str(out_exe)], cwd=str(base), capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(exe_res.returncode, 0, exe_res.stderr)
            self.assertEqual(exe_res.stdout, py_res.stdout, "Selisih built .exe vs Python interpreter")

            # Verifikasi BOM pada Berkas.bacaJSON ditangani bersih oleh C++ VM & build .exe
            bom_src = base / "bom_uji.mhd"
            bom_src.write_text(f'tulis Berkas.bacaJSON({str(bom_json).replace(chr(92), "/")!r}).k\n', encoding="utf-8")
            r_bvm = self._run_native("run", "--tanpa-python", str(bom_src), cwd=base)
            self.assertEqual(r_bvm.returncode, 0, r_bvm.stderr)
            self.assertEqual(r_bvm.stdout.splitlines(), ["9"])
            bom_exe = base / "bom_uji.exe"
            r_bb = self._run_native("build", "--tanpa-python", str(bom_src), "-o", str(bom_exe), cwd=base, timeout=120)
            self.assertEqual(r_bb.returncode, 0, r_bb.stderr)
            r_be = subprocess.run([str(bom_exe)], cwd=str(base), capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(r_be.returncode, 0, r_be.stderr)
            self.assertEqual(r_be.stdout.splitlines(), ["9"])

    # 10. Perbaikan edge case: same-named class beda modul di --ketat, mohede.toml BOM+komentar, & --native flag
    def test_perbaikan_checker_toml_dan_cli_edge_cases(self):
        env = _env_with_root_on_path()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # (a) Dua modul punya kelas bernama sama ("Item") -> M1.Item != M2.Item
            (base / "m1.mhd").write_text("kelas Item {\n    buat x: bulat = 1\n}\n", encoding="utf-8")
            (base / "m2.mhd").write_text("kelas Item {\n    buat y: teks = \"a\"\n}\n", encoding="utf-8")
            main_cls = base / "uji_cls.mhd"
            main_cls.write_text(
                'impor "m1.mhd" sebagai M1\n'
                'impor "m2.mhd" sebagai M2\n'
                'buat a: M1.Item = M2.Item()\n',
                encoding="utf-8",
            )
            chk = self._run_native("check", "--ketat", "--tanpa-python", str(main_cls), cwd=base)
            self.assertNotEqual(chk.returncode, 0, "M1.Item dan M2.Item dari modul berbeda tidak boleh dianggap sama!")

            # (b) mohede.toml dengan UTF-8 BOM + komentar inline
            d_bom = base / "proj_bom_toml"
            d_bom.mkdir()
            (d_bom / "mohede.toml").write_bytes(
                b'\xef\xbb\xbf[proyek] # header\r\nentry = "mulai.mhd" # komentar\r\n'
            )
            (d_bom / "mulai.mhd").write_text('tulis "TOML_BOM_OK"\n', encoding="utf-8")
            (d_bom / "lain.mhd").write_text('tulis "SALAH"\n', encoding="utf-8")
            r_bom = subprocess.run(
                ["cmd", "/c", "jalan.kode --tanpa-python"],
                cwd=str(d_bom), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(r_bom.returncode, 0, r_bom.stdout + r_bom.stderr)
            self.assertEqual(r_bom.stdout.splitlines(), ["TOML_BOM_OK"])

            # (c) --native pada run harus meneruskan ke transpiler Python (ditolak bersih bila --tanpa-python)
            p_simple = base / "halo.mhd"
            p_simple.write_text('tulis "halo"\n', encoding="utf-8")
            r_nat = self._run_native("run", "--native", "--tanpa-python", str(p_simple), cwd=base)
            self.assertNotEqual(r_nat.returncode, 0, "--native dengan --tanpa-python harus ditolak bersih, bukan diam-diam diabaikan")
            self.assertIn("--tanpa-python", r_nat.stderr)

    # 11. Mohede v3.0.0: bersih native (--tanpa-python) & routing --profil inti
    def test_v3_bersih_native_dan_routing_profil_inti(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # (a) bersih ketika .mohede_build belum ada -> 0 error, 100% tanpa Python
            r_empty = self._run_native("bersih", "--tanpa-python", cwd=base)
            self.assertEqual(r_empty.returncode, 0, r_empty.stderr)
            self.assertIn("Tidak ada cache .mohede_build/", r_empty.stdout)

            # (b) bersih menghapus .mohede_build beserta subdirektori di C++ native
            cache_dir = base / ".mohede_build" / "sub"
            cache_dir.mkdir(parents=True)
            (cache_dir / "temp.o").write_bytes(b"X" * 4096)
            (base / ".mohede_build" / "dummy.cpp").write_text("int main(){}\n", encoding="utf-8")
            r_clean = self._run_native("bersih", "--tanpa-python", cwd=base)
            self.assertEqual(r_clean.returncode, 0, r_clean.stderr)
            self.assertFalse((base / ".mohede_build").exists())
            self.assertIn("2 berkas dihapus", r_clean.stdout)

        # (c) check --profil inti lewat bin/mohede.exe (auto-route ke mohede.py)
        ex24 = ROOT / "examples" / "24_kernel_inti.mhd"
        r_chk = self._run_native("check", str(ex24), "--profil", "inti")
        self.assertEqual(r_chk.returncode, 0, r_chk.stdout + r_chk.stderr)
        self.assertIn("profil inti", r_chk.stdout)

        # (d) periksa --profil inti dengan --tanpa-python ditolak rapi
        r_no_py = self._run_native("periksa", str(ex24), "--profil=inti", "--tanpa-python")
        self.assertNotEqual(r_no_py.returncode, 0)
        self.assertIn("--tanpa-python", r_no_py.stderr)


if __name__ == "__main__":
    unittest.main()

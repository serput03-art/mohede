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
        self.assertIn("Mohede 2.2.0", v.stdout)
        self.assertIn("Native Standalone C++23", v.stdout)

        h = self._run_native("bantuan", "--tanpa-python")
        self.assertEqual(h.returncode, 0, h.stderr)
        self.assertIn("jalan.kode", h.stdout)
        self.assertIn("--tanpa-python", h.stdout)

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


if __name__ == "__main__":
    unittest.main()

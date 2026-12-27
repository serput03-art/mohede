"""Pengujian TDD Mohede v1.1.0: OOP kelas, stdlib modern, native paralel bebas GIL, CLI all-in-one, dan VS Code Diagnostics."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mohede import __version__  # noqa: E402
from mohede.errors import MohedeError  # noqa: E402
from mohede.interpreter import Interpreter  # noqa: E402


def run_mhd(code, filename="<uji-v11>"):
    buf = io.StringIO()
    with redirect_stdout(buf):
        Interpreter().run_source(code, filename)
    return buf.getvalue()


def run_cli(*args, cwd=None, env=None):
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=90,
    )


class TestOOPKelasDanFungsional(unittest.TestCase):
    def test_kelas_warisi_ini_induk_dan_adalah(self):
        out = run_mhd("""
            kelas Hewan {
                buat kaki = 4
                tugas baru(nama) {
                    ini.nama = nama
                }
                tugas info() {
                    kembalikan "${ini.nama}:${ini.kaki}"
                }
            }
            kelas Kucing warisi Hewan {
                tugas baru(nama, warna) {
                    induk.baru(nama)
                    ini.warna = warna
                }
                tugas info() {
                    kembalikan induk.info() + ":" + ini.warna
                }
            }
            buat k = Kucing("Milo", "emas")
            cetak(k.info())
            cetak(tipe(k))
            cetak(adalah(k, Hewan), adalah(k, Kucing))
        """)
        self.assertEqual(
            out.splitlines(),
            ["Milo:4:emas", "Kucing", "true true"],
        )

    def test_method_daftar_fungsional_dan_builtin(self):
        out = run_mhd("""
            buat angka = [5, 2, 8, 1, 4]
            cetak(angka.urut())
            cetak(angka.balik())
            cetak(angka.irisan(1, 4))
            cetak(angka.peta(tugas(x) => x * 2))
            cetak(angka.saring(tugas(x) => x >= 4))
            cetak(angka.lipat(tugas(a, b) => a + b, 0))
            cetak(angka.jumlah())
            cetak(peta([1, 2, 3], tugas(x) => x + 10))
            cetak(saring([1, 2, 3, 4], tugas(x) => x % 2 == 0))
            cetak(lipat([1, 2, 3, 4], tugas(a, b) => a * b, 1))
        """)
        self.assertEqual(
            out.splitlines(),
            [
                "[1, 2, 4, 5, 8]",
                "[4, 1, 8, 2, 5]",
                "[2, 8, 1]",
                "[10, 4, 16, 2, 8]",
                "[5, 8, 4]",
                "20",
                "20",
                "[11, 12, 13]",
                "[2, 4]",
                "24",
            ],
        )


class TestStdlibModernV11(unittest.TestCase):
    def test_kripto_regex_json_waktu(self):
        out = run_mhd(r"""
            cetak(panjang(Kripto.sha256("mohede")))
            cetak(panjang(Kripto.sha512("mohede")))
            cetak(panjang(Kripto.hmacSha256("kunci", "pesan")))
            cetak(panjang(Kripto.uuid()))
            buat b64 = Kripto.base64Enkode("Ya'ahowu Mohede!")
            cetak(Kripto.base64Dekode(b64))
            buat h = Kripto.sandiHash("rahasia123", 5000)
            cetak(Kripto.sandiVerifikasi("rahasia123", h))
            cetak(Kripto.sandiVerifikasi("salah", h))

            cetak(Regex.cocok(r"^\d{4}-\d{2}$", "2026-12"))
            buat c = Regex.cari(r"([a-z]+)@([a-z]+)\.id", "hubungi ama@mohede.id sekarang")
            cetak(c.teks, c.grup)
            cetak(Regex.cariSemua(r"\d+", "a10 b25 c300"))
            cetak(Regex.ganti(r"\s+", "-", "halo   mohede  nias"))
            cetak(Regex.pecah(r"[,;]\s*", "satu, dua; tiga"))

            buat js = JSON.teks({ nama: "Mohede", angka: [1, 2] })
            buat obj = JSON.urai(js)
            cetak(obj.nama, obj.angka)

            buat u = Waktu.ukur(tugas() { kembalikan 21 * 2 })
            cetak(u.hasil, u.ms >= 0)
            cetak(panjang(Waktu.format("%Y-%m-%d")) == 10)
            cetak(intiCPU() >= 1)
        """)
        self.assertEqual(
            out.splitlines(),
            [
                "64",
                "128",
                "64",
                "36",
                "Ya'ahowu Mohede!",
                "true",
                "false",
                "true",
                'ama@mohede.id ["ama", "mohede"]',
                '["10", "25", "300"]',
                "halo-mohede-nias",
                '["satu", "dua", "tiga"]',
                "Mohede [1, 2]",
                "42 true",
                "true",
                "true",
            ],
        )

    def test_klien_http_ke_server_lokal(self):
        out = run_mhd("""
            buat app = Layanan.buat("Uji KlienHTTP")
            app.dapatkan("/api/salam", tugas(req, res) {
                res.json({ pesan: "Ya'ahowu" })
            })
            app.tambah("/api/gema", tugas(req, res) {
                res.status(201).json({ diterima: req.json.teks })
            })
            buat h = app.mulaiDiThread(0)
            coba {
                buat r1 = KlienHTTP.dapatkan(h.url + "/api/salam")
                cetak(r1.status, r1.ok, r1.json.pesan)
                buat r2 = KlienHTTP.kirim(h.url + "/api/gema", { teks: "Mohede!" })
                cetak(r2.status, r2.ok, r2.json.diterima)
            } tangkap e {
                h.berhenti()
                assert(salah, e)
            }
            h.berhenti()
        """)
        self.assertEqual(
            out.splitlines()[-2:],
            ["200 true Ya'ahowu", "201 true Mohede!"],
        )


class TestNativeParalelDanStdlibCpp(unittest.TestCase):
    def test_native_paralel_spread_waktu_berkas_fungsional(self):
        if shutil.which("g++") is None and shutil.which("clang++") is None:
            self.skipTest("Compiler C++ tidak tersedia")
        with tempfile.TemporaryDirectory() as tmp:
            data_file = (Path(tmp) / "catatan.txt").as_posix()
            src = Path(tmp) / "uji_native_v11.mhd"
            src.write_text(
                f"""
                tugas kuadrat(x) {{
                    buat total = 0
                    ulangi 100 kali {{ total += x }}
                    kembalikan total
                }}
                buat a = [3, 1, 2]
                buat gabung = [...a, 4, 5]
                buat dasar = {{ x: 1 }}
                buat petaGabung = {{ ...dasar, y: 2 }}
                buat par = paralelPeta([1, 2, 3, 4], kuadrat)
                cetak(gabung.urut())
                cetak(gabung.saring(tugas(v) => v > 2).peta(tugas(v) => v * 10))
                cetak(petaGabung.x, petaGabung.y)
                cetak(par, par.jumlah())
                cetak(intiCPU() >= 1)
                Berkas.tulisTeks("{data_file}", "Halo Native Mohede")
                cetak(Berkas.ada("{data_file}"), Berkas.bacaTeks("{data_file}"))
                buat ukur = Waktu.ukur(tugas() => 6 * 7)
                cetak(ukur.hasil, ukur.ms >= 0)
                """,
                encoding="utf-8",
            )
            proc = run_cli("run", "--native", str(src))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                proc.stdout.strip().splitlines(),
                [
                    "[1, 2, 3, 4, 5]",
                    "[30, 40, 50]",
                    "1 2",
                    "[100, 200, 300, 400] 1000",
                    "true",
                    "true Halo Native Mohede",
                    "42 true",
                ],
            )


class TestCLIAllInOneV11(unittest.TestCase):
    def test_init_fmt_uji(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proyek_uji"
            r_init = run_cli("init", str(proj), "--template", "cli")
            self.assertEqual(r_init.returncode, 0, r_init.stderr)
            self.assertTrue((proj / "utama.mhd").is_file())
            self.assertTrue((proj / "uji_utama.mhd").is_file())

            # Jalankan test runner bawaan `mohede uji`
            r_uji = run_cli("uji", str(proj))
            self.assertEqual(r_uji.returncode, 0, r_uji.stdout + r_uji.stderr)
            self.assertIn("[LULUS]", r_uji.stdout)
            self.assertIn("1/1 lulus", r_uji.stdout)

            # Uji formatter `mohede fmt` + `--cek`
            messy = proj / "berantakan.mhd"
            messy.write_text(
                'tugas halo(){\n  cetak("ya")\n  jika benar {\ncetak("ok")\n}\n}\n',
                encoding="utf-8",
            )
            r_cek_before = run_cli("fmt", "--cek", str(messy))
            self.assertEqual(r_cek_before.returncode, 1)

            r_fmt = run_cli("fmt", str(messy))
            self.assertEqual(r_fmt.returncode, 0, r_fmt.stderr)
            formatted = messy.read_text(encoding="utf-8")
            self.assertIn('    cetak("ya")', formatted)
            self.assertIn('        cetak("ok")', formatted)

            r_cek_after = run_cli("fmt", "--cek", str(messy))
            self.assertEqual(r_cek_after.returncode, 0, r_cek_after.stdout)

    def test_contoh_06_dan_versi_1_1_0(self):
        self.assertEqual(__version__, "3.3.0")
        proc = run_cli("run", str(ROOT / "examples" / "06_paralel_dan_kelas.mhd"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Ama Nias <ama@mohede.id> [admin] (Level 9)", proc.stdout)
        self.assertIn("Kubik      : [1, 8, 27, 64] Jumlah: 100", proc.stdout)


class TestVSCodeDiagnosticsV11(unittest.TestCase):
    def test_realtime_diagnostics_engine_di_node(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = r"""
            const assert = require("assert");
            const fs = require("fs");
            const path = require("path");
            const ld = require("./languageData.js");

            // 1. Nol false-positive pada seluruh contoh .mhd valid
            const exDir = path.resolve("..", "examples");
            for (const f of fs.readdirSync(exDir)) {
              if (!f.endsWith(".mhd")) continue;
              const txt = fs.readFileSync(path.join(exDir, f), "utf8");
              const errs = ld.analyzeDiagnostics(txt);
              assert.strictEqual(errs.length, 0, `False positive di ${f}: ${JSON.stringify(errs)}`);
            }

            // 2. Deteksi error nyata
            assert(ld.analyzeDiagnostics('buat x = "belum tutup').some(d => d.message.includes("String tidak ditutup")));
            assert(ld.analyzeDiagnostics('tugas a() {\n  cetak(1)\n').some(d => d.message.includes("tidak ditutup")));
            assert(ld.analyzeDiagnostics('buat kosong = 5').some(d => d.message.includes("kata kunci Mohede")));
            assert(ld.analyzeDiagnostics('ulangi 5 { cetak(1) }').some(d => d.message.includes("kali")));
            assert(ld.analyzeDiagnostics('untuk setiap x { cetak(x) }').some(d => d.message.includes("dari")));

            // 3. Completion & hover v1.1.0 (kelas, KlienHTTP, Waktu, Kripto, Regex, JSON, paralelPeta)
            const doc = [
              'buat resp = KlienHTTP.dapatkan("https://contoh.id")',
              'kelas Admin { tugas baru(n) { ini.n = n } }'
            ].join("\n");
            const kws = new Set(ld.getCompletions(doc, "ke").map(i => i.label));
            for (const k of ["kelas", "warisi", "ini", "induk", "KlienHTTP", "Waktu", "Kripto", "Regex", "JSON", "paralelPeta", "intiCPU", "adalah", "Admin"]) {
              assert(kws.has(k), "Completion hilang: " + k);
            }
            assert(ld.getCompletions(doc, "resp.").some(i => i.label === "json"));
            assert(ld.getCompletions(doc, "Kripto.").some(i => i.label === "sandiHash"));
            assert(ld.getCompletions(doc, "Waktu.").some(i => i.label === "ukur"));
            assert(ld.getCompletions(doc, "Regex.").some(i => i.label === "cocok"));
            assert(ld.getCompletions(doc, "JSON.").some(i => i.label === "urai"));

            console.log("VSCODE_V11_DIAGNOSTICS_OK");
        """
        proc = subprocess.run(
            [node, "-e", script],
            cwd=str(ROOT / "vscode-mohede"),
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("VSCODE_V11_DIAGNOSTICS_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()

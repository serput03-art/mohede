"""Pengujian TDD Mohede v2.0.0 Future-Gen:
kontrak syarat/jamin, izin, reaktif/kekal, konkurensi latar+saluran,
Akal offline, Jendela headless, kompilasi, paket CLI, trace rekam/putar,
LSP diagnostics/definition/hover, native paritas, dan contoh 06.

Jalankan: python -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede import __version__                 # noqa: E402
from mohede.interpreter import Interpreter     # noqa: E402


def run_ns(code):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, "<uji-v20>")
    return out.getvalue()


def run_cli(*args, cwd=None, env=None, inp=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(ROOT / "mohede.py"), *args],
        cwd=str(cwd or ROOT), capture_output=True, text=True,
        encoding="utf-8", timeout=300, env=full_env, input=inp)


class TestKontrakDanIzin(unittest.TestCase):
    def test_kontrak_syarat_jamin(self):
        out = run_ns("""
            tugas transfer(saldo, jumlah)
                    syarat jumlah > 0 dan saldo >= jumlah
                    jamin hasil >= 0 {
                kembalikan saldo - jumlah
            }
            cetak(transfer(100, 30))
            coba { transfer(50, 80) } tangkap g {
                cetak("syarat kena: ${g.contains("syarat")}")
            }
            tugas bagi(a, b) jamin hasil > 0 { kembalikan a / b }
            coba { bagi(-1, 2) } tangkap g {
                cetak("jamin kena: ${g.contains("jamin")}")
            }
        """)
        self.assertEqual(out.splitlines(),
                         ["70", "syarat kena: true", "jamin kena: true"])

    def test_izin_murni_dan_berkas(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "data.txt"
            target.write_text("isi berkas", encoding="utf-8")
            code = """
                izin(murni) tugas bacaMurni() {
                    kembalikan Berkas.bacaTeks("__TARGET__")
                }
                coba { bacaMurni() } tangkap g {
                    cetak("ditolak: ${g.contains("Izin 'berkas'")}")
                }
                izin(berkas) tugas bacaBoleh() {
                    kembalikan Berkas.bacaTeks("__TARGET__")
                }
                cetak(bacaBoleh())
                izin(murni) tugas cobaJaringan() {
                    kembalikan KlienHTTP.dapatkan("http://127.0.0.1:9/")
                }
                coba { cobaJaringan() } tangkap g {
                    cetak("jaringan ditolak: ${g.contains("jaringan")}")
                }
            """.replace("__TARGET__", target.as_posix())
            out = run_ns(code)
            self.assertEqual(
                out.splitlines(),
                ["ditolak: true", "isi berkas",
                 "jaringan ditolak: true"])


class TestReaktifKekal(unittest.TestCase):
    def test_reaktif_berantai(self):
        out = run_ns("""
            buat harga = 10000
            buat jumlah = 3
            reaktif total = harga * jumlah
            reaktif pajak = total / 10
            cetak(total)
            cetak(pajak)
            harga = 20000
            cetak(total)
            cetak(pajak)
        """)
        self.assertEqual(out.splitlines(),
                         ["30000", "3000", "60000", "6000"])

    def test_kekal_pulih_antar_proses(self):
        code = """
            kekal penghitungSesi = 0
            penghitungSesi += 1
            cetak(penghitungSesi)
        """
        with tempfile.TemporaryDirectory() as tmp:
            env = {"MOHEDE_STATE_DIR": tmp}
            first = run_cli("run", "--interpret", "-"
                            if False else self._write(tmp, code),
                            env=env)
            second = run_cli("run", "--interpret",
                             self._write(tmp, code, "kedua.mhd"),
                             env=env)
            self.assertEqual(first.stdout.strip(), "1", first.stderr)
            self.assertEqual(second.stdout.strip(), "2", second.stderr)

    def _write(self, folder, code, name="utama.mhd"):
        path = Path(folder) / name
        path.write_text(code, encoding="utf-8")
        return str(path)


class TestKonkurensi(unittest.TestCase):
    def test_latar_dan_saluran(self):
        out = run_ns("""
            buat ch = saluran(4)
            jalankan latar {
                buat total = 0
                ulangi 100 kali { total += 1 }
                ch.kirim(total)
            }
            cetak(ch.terima())
            buat task = jalankan latar { kembalikan 6 * 7 }
            cetak(task.tunggu())
            cetak(task.selesai())
            ch.kirim("x")
            ch.tutup()
            cetak(ch.terima())
            cetak(ch.terima() == kosong)
        """)
        self.assertEqual(out.splitlines(),
                         ["100", "42", "true", "x", "true"])


class TestAkalDanJendela(unittest.TestCase):
    def test_akal_offline_tervalidasi(self):
        clean_env = {
            "MOHEDE_AI_ENDPOINT": "", "OPENAI_API_KEY": "",
            "GEMINI_API_KEY": "", "OLLAMA_HOST": "",
            "MOHEDE_AI_PROVIDER": "",
        }
        with patch.dict(os.environ, clean_env):
            out = run_ns("""
                buat data = Akal.tanyaAI("Jelaskan Mohede", {
                    skema: {jawaban: "teks", skor: "angka"}})
                cetak(Akal.validasi(data, {jawaban: "teks",
                                           skor: "angka"}))
                cetak(Akal.validasi(data, {jawaban: "angka"}))
                cetak(data.jawaban.contains("offline"))
                cetak(Akal.status().penyedia)
                cetak(tanyaAI("halo global"))
            """)
        self.assertEqual(out.splitlines()[0], "true")
        self.assertEqual(out.splitlines()[1], "false")
        self.assertEqual(out.splitlines()[2], "true")
        self.assertEqual(out.splitlines()[3], "offline")
        self.assertIn("halo global", out.splitlines()[4])

    def test_jendela_headless(self):
        out = run_ns("""
            buat j = Jendela.buat({judul: "Uji", modeUji: benar})
            j.label("Halo")
            buat m = j.masukan("awal")
            m.aturTeks("baru")
            buat terpicu = 0
            j.tombol("Klik", tugas() { terpicu += 1 })
            j.picuTombol("Klik")
            cetak(m.teks())
            cetak(terpicu)
            cetak(panjang(j.daftarWidget()))
        """)
        self.assertEqual(out.splitlines(), ["baru", "1", "3"])


class TestKompilasi(unittest.TestCase):
    def test_kompilasi_interpreter(self):
        out = run_ns("""
            kompilasi {
                buat tabel = [1, 4, 9, 16]
                buat LABEL = "kuadrat"
            }
            cetak(tabel[3])
            cetak(LABEL)
        """)
        self.assertEqual(out.splitlines(), ["16", "kuadrat"])


class TestPaketDanTraceCLI(unittest.TestCase):
    def test_init_toml_dan_paket_gunakan(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            lib = base / "libku"
            lib.mkdir()
            (lib / "mohede.toml").write_text(
                '[proyek]\nnama = "libku"\nversi = "0.1.0"\n'
                'entry = "utama.mhd"\n', encoding="utf-8")
            (lib / "utama.mhd").write_text(
                "tugas dobelkan(x) { kembalikan x * 2 }\n",
                encoding="utf-8")
            proj = base / "proj"
            proc = run_cli("init", str(proj), "--template", "cli")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            import tomllib
            config = tomllib.loads(
                (proj / "mohede.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["proyek"]["entry"], "utama.mhd")
            self.assertEqual(config["proyek"]["versi"], __version__)

            proc = run_cli("paket", "pasang", str(lib), "--ke", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = run_cli("paket", "daftar", "--ke", str(proj))
            self.assertIn("libku", proc.stdout)

            main = proj / "main.mhd"
            main.write_text(
                "gunakan libku sebagai Lib\n"
                "cetak(Lib.dobelkan(21))\n", encoding="utf-8")
            proc = run_cli("run", "--interpret", str(main), cwd=proj)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "42")

    def test_rekam_dan_putar(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "prog.mhd"
            src.write_text(
                "buat total = 0\n"
                "buat i = 0\n"
                "selama i < 3 { total += i; i += 1 }\n"
                "cetak(total)\n", encoding="utf-8")
            proc = run_cli("rekam", str(src))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            trace = Path(tmp) / "prog.mhdtrace"
            self.assertTrue(trace.is_file())
            data = json.loads(trace.read_text(encoding="utf-8"))
            self.assertEqual(data["format"], "mohede-trace-1")
            self.assertTrue(data["events"])

            proc = run_cli("putar", str(trace), "--daftar")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("total", proc.stdout)

            proc = run_cli("putar", str(trace), "--ke", "999999")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("total = 3", proc.stdout)

            proc = run_cli("putar", str(trace), "--langkah",
                           inp="\nlihat\nkeluar\n")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("langkah>", proc.stdout)


class TestLSPNode(unittest.TestCase):
    def test_diagnostics_definition_hover_di_node(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = r"""
            const assert = require("assert");
            const fs = require("fs");
            const path = require("path");
            const ld = require("./languageData.js");
            const exDir = path.resolve("..", "examples");
            for (const f of fs.readdirSync(exDir)) {
              if (!f.endsWith(".mhd")) continue;
              const txt = fs.readFileSync(path.join(exDir, f), "utf8");
              const errs = ld.analyzeDiagnostics(txt);
              assert.strictEqual(errs.length, 0,
                `False positive di ${f}: ${JSON.stringify(errs)}`);
            }
            const bad = ld.analyzeDiagnostics(
              "buat x = 1\ncetak(variabelHantu)\n");
            assert(bad.some(d => d.message.includes("variabelHantu") &&
              d.message.includes("belum dideklarasikan")));
            const doc = "tugas transfer(saldo, jumlah) syarat jumlah > 0 jamin hasil >= 0 {\n kembalikan saldo - jumlah\n}\ncetak(transfer(100, 30))\n";
            const def = ld.findDefinition(doc, 3, 8);
            assert(def && def.line === 0 && def.name === "transfer");
            const hov = ld.getHover(doc, doc.split("\n")[3], 8);
            assert(hov && hov.markdown.includes("Syarat") &&
              hov.markdown.includes("Jamin"));
            const comps = ld.getCompletions(doc, "Ak");
            assert(comps.some(i => i.label === "Akal"));
            console.log("LSP_V20_OK");
        """
        proc = subprocess.run(
            [node, "-e", script], cwd=str(ROOT / "vscode-mohede"),
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("LSP_V20_OK", proc.stdout)


class TestNativeParitasV20(unittest.TestCase):
    def test_build_kontrak_latar_saluran_kompilasi(self):
        code = """
            kompilasi {
                buat tabelKali = [1, 4, 9, 16]
            }
            tugas transfer(saldo, jumlah)
                    syarat jumlah > 0 dan saldo >= jumlah
                    jamin hasil >= 0 {
                kembalikan saldo - jumlah
            }
            cetak(transfer(100, 30))
            coba { transfer(50, 80) } tangkap gagal {
                cetak("tertangkap")
            }
            cetak(tabelKali[2])
            buat ch = saluran(2)
            buat hasilLatar = jalankan latar {
                buat total = 0
                ulangi 100 kali { total += 1 }
                ch.kirim(total)
                kembalikan total
            }
            cetak(ch.terima())
            cetak(hasilLatar.tunggu())
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "prog.mhd"
            exe = Path(tmp) / "prog.exe"
            src.write_text(code, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "mohede.py"), "build",
                 str(src), "-o", str(exe)],
                cwd=str(ROOT), capture_output=True, text=True,
                encoding="utf-8", timeout=300)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(),
                             ["70", "tertangkap", "9", "100", "100"])


class TestContohMasaDepan(unittest.TestCase):
    def test_contoh_06_headless(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_cli(
                "run", "--interpret",
                str(ROOT / "examples" / "06_fitur_masa_depan.mhd"),
                env={"MOHEDE_HEADLESS": "1",
                     "MOHEDE_STATE_DIR": tmp})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for needle in ("Tabel kompilasi", "Kontrak bekerja",
                           "Izin menolak", "Total reaktif sesudah",
                           "Saluran:", "Akal:", "Paket demo:",
                           "Widget jendela:"):
                self.assertIn(needle, proc.stdout)


if __name__ == "__main__":
    unittest.main()

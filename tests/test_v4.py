"""Pengujian TDD Mohede 1.0 (v3.1-v4.0 features).

Jalankan: python -m unittest tests.test_v4 -v
"""

import contextlib
import gzip
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import importlib.util  # noqa: E402
from mohede import __version__  # noqa: E402
from mohede.errors import MohedeError as NusaError  # noqa: E402
from mohede.interpreter import Interpreter  # noqa: E402
_cli_spec = importlib.util.spec_from_file_location('mohede_cli', ROOT / 'mohede.py')
mohede_cli = importlib.util.module_from_spec(_cli_spec)
_cli_spec.loader.exec_module(mohede_cli)


def run_ns(code, filename="<test-v4>"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, filename)
    return out.getvalue()


class TestV31BahasaDanMedia(unittest.TestCase):
    def test_string_multibaris_dan_interpolasi(self):
        out = run_ns('''
            buat kota = "Utah"
            buat teksMulti = """Baris 1
Baris 2: ${kota}"""
            buat teksSingle = \'\'\'Halo
Dunia\'\'\'
            cetak(teksMulti)
            cetak(teksSingle)
        ''')
        self.assertEqual(
            out.splitlines(),
            ["Baris 1", "Baris 2: Utah", "Halo", "Dunia"],
        )

    def test_string_sebaris_biasa_tetap_error_newline(self):
        with self.assertRaises(NusaError):
            run_ns('buat x = "baris1\nbaris2"')

    def test_raw_string_tanpa_escape_dan_interpolasi(self):
        out = run_ns(r'''
            buat a = r"jalan\nbaru ${bukanInterp}"
            buat b = r"""body {
  content: "${tetapMentah}";
  path: "C:\studio\reel";
}"""
            cetak(a)
            cetak(b)
        ''')
        self.assertIn(r"jalan\nbaru ${bukanInterp}", out)
        self.assertIn('content: "${tetapMentah}";', out)
        self.assertIn(r'path: "C:\studio\reel";', out)

    def test_server_http_206_range_etag_dan_gzip(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "clip.mp4").write_bytes(b"0123456789ABCDEF")
            (folder / "data.txt").write_text("Halo Mohede " * 40, encoding="utf-8")
            code = """
                buat app = Layanan.buat("Uji Media")
                app.statis("__DIR__", "/media")
                buat srv = app.mulaiDiThread(0)
            """.replace("__DIR__", folder.as_posix())
            out = io.StringIO()
            interp = Interpreter()
            with contextlib.redirect_stdout(out):
                env = interp.run_source(code, "<test-media>")
            handle = env.vars["srv"]
            base = f"http://127.0.0.1:{handle._app.port_value()}"
            try:
                # 1. Partial Content 206 Range request
                req = urllib.request.Request(
                    base + "/media/clip.mp4",
                    headers={"Range": "bytes=2-7"},
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 206)
                    self.assertEqual(resp.read(), b"234567")
                    self.assertEqual(resp.headers.get("Accept-Ranges"), "bytes")
                    self.assertEqual(resp.headers.get("Content-Range"), "bytes 2-7/16")
                    self.assertTrue(resp.headers.get("ETag"))

                # 2. Gzip compression on text response
                req2 = urllib.request.Request(
                    base + "/media/data.txt",
                    headers={"Accept-Encoding": "gzip"},
                )
                with urllib.request.urlopen(req2, timeout=5) as resp2:
                    self.assertEqual(resp2.status, 200)
                    self.assertEqual(resp2.headers.get("Content-Encoding"), "gzip")
                    raw = gzip.decompress(resp2.read()).decode("utf-8")
                    self.assertEqual(raw, "Halo Mohede " * 40)
            finally:
                handle._app.stop()

    def test_tampilan_video_svg_inline_dan_anak_daftar(self):
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "ikon.svg"
            svg_path.write_text('<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>', encoding="utf-8")
            ns_file = Path(tmp) / "uji.mhd"
            code = """
                buat v = Tampilan.video("/assets/reel.mp4", {
                    putarOtomatis: benar, ulang: benar, bisu: benar,
                    playsinline: benar, poster: "/assets/poster.jpg", kelas: "hero-vid"
                })
                buat s = Tampilan.svgInline("ikon.svg")
                buat w = Tampilan.wadah([v, s], { kelas: "bungkus" })
                cetak(w)
            """
            out = run_ns(code, str(ns_file))
            for needle in (
                '<video', 'src="/assets/reel.mp4"', 'autoplay', 'loop',
                'muted', 'playsinline', 'poster="/assets/poster.jpg"',
                'class="hero-vid"', '<svg viewBox="0 0 10 10">', 'class="bungkus"',
            ):
                self.assertIn(needle, out)


class TestV32MotionDanDev(unittest.TestCase):
    def test_panggung_gulir_dan_gulir_halus(self):
        out = run_ns("""
            buat panggung = Tampilan.panggungGulir("about",
                Tampilan.elemen("h2", "IMAGINED IN UTAH"),
                { tinggi: "320vh", kelas: "about-track" }
            )
            buat html = Tampilan.halaman("Motion", panggung, {
                tataLetak: "penuh",
                gulirHalus: benar
            })
            cetak(html)
        """)
        for needle in (
            'data-mhd-panggung',
            'height:320vh',
            'position:sticky',
            '--p',
            '--y1',
            'mhd-panggung__sticky',
            '__mhdGulirHalus',
            'data-mhd-toggle',
            'data-mhd-hover-aktif',
            'data-mhd-muat',
        ):
            self.assertIn(needle, out)
        self.assertIn("scrollBehavior = 'smooth'", out)
        self.assertNotIn("window.addEventListener('wheel'", out)

    def test_cli_dev_subcommand_dan_sse_hook(self):
        parser = mohede_cli.build_parser()
        args = parser.parse_args(["dev", "index.mhd", "--port", "8080"])
        self.assertEqual(args.command, "dev")
        self.assertEqual(args.file, "index.mhd")
        self.assertEqual(args.port, 8080)

        out = io.StringIO()
        interp = Interpreter()
        with contextlib.redirect_stdout(out):
            env = interp.run_source("""
                buat app = Layanan.buat("Dev Uji")
                app.aktifkanHotReload()
                app.dapatkan("/", tugas(req, res) {
                    res.html("<html><body><h1>Halo</h1></body></html>")
                })
            """, "<test-dev>")
        app = env.vars["app"]
        res = app.dispatch("GET", "/", {}, b"")
        body = res.body_bytes.decode("utf-8")
        self.assertIn("/___mohede_reload", body)
        self.assertIn("EventSource", body)


class TestV33SintaksDanDesignSystem(unittest.TestCase):
    def test_ternary_dan_spread(self):
        out = run_ns("""
            buat skor = 85
            buat label = skor >= 80 ? "LULUS" : "ULANG"
            buat grade = skor >= 90 ? "A" : skor >= 80 ? "B" : "C"
            buat a = [2, 3]
            buat b = [1, ...a, 4]
            buat dasar = { warna: "#760000", ukuran: 16 }
            buat tema = { ...dasar, warna: "#f85e34", tebal: benar }
            cetak(label)
            cetak(grade)
            cetak(b)
            cetak(tema.warna + ":" + teks(tema.ukuran) + ":" + teks(tema.tebal))
        """)
        self.assertEqual(
            out.splitlines(),
            ["LULUS", "B", "[1, 2, 3, 4]", "#f85e34:16:true"],
        )

    def test_css_in_nusa_fluid_dan_komponen_editorial(self):
        out = run_ns("""
            buat ukuran = Tampilan.fluid(2.5, 8.0)
            buat css = Tampilan.gayaPeta({
                ".hero": {
                    backgroundColor: "#760000",
                    fontSize: ukuran,
                    "&:hover": { color: "#f85e34" }
                }
            })
            buat grid = Tampilan.gridVektor("hero-grid", { warna: "rgba(206,31,26,0.65)", kolom: 24 })
            buat kursor = Tampilan.kursorKustom({ warna: "#f8a351", bentuk: "oktagon" })
            buat pita = Tampilan.akordeonPita([
                { id: "p1", judul: "CONTACT", judulPenuh: "GET IN CONTACT", deskripsi: "Say hi", cta: "CONTACT US", warnaLatar: "#760000", warnaTeks: "#f85e34", modal: "m1" },
                { id: "p2", judul: "PITCH US", judulPenuh: "YOUR IDEAS", deskripsi: "Send deck", cta: "PITCH", warnaLatar: "#3b758b", warnaTeks: "#eee3d1", aktif: benar, modal: "m2" }
            ])
            buat klip = Tampilan.potongOrganik("klip-rail", "sidebar")
            cetak(css)
            cetak(grid)
            cetak(kursor)
            cetak(pita)
            cetak(klip)
        """)
        for needle in (
            "clamp(2.5rem,",
            ".hero{background-color:#760000;font-size:clamp(",
            ".hero:hover{color:#f85e34}",
            'id="hero-grid"',
            'data-mhd-grid-vektor',
            'data-mhd-kursor',
            'mhd-pita-akordeon',
            'GET IN CONTACT',
            '<clipPath id="klip-rail"',
        ):
            self.assertIn(needle, out)


class TestV40ReaktifDanTampilanDeklaratif(unittest.TestCase):
    def test_versi_4_0_0(self):
        self.assertEqual(__version__, "3.3.0")

    def test_deklarasi_tampilan_komponen_deklaratif(self):
        out = run_ns("""
            tampilan Lencana(teksLabel, warna = "#f85e34") {
                Tampilan.elemen("span", teksLabel, { gaya: "color:" + warna })
            }
            tampilan KartuKarya(judul, daftarTag) {
                buat temp = []
                untuk setiap t dari daftarTag { temp.push(t) }
                Tampilan.elemen("h3", judul)
                untuk setiap tag dari temp {
                    Lencana(tag)
                }
            }
            cetak(KartuKarya("BOTCHED HOMES", ["HGTV", "2026"]))
        """)
        self.assertEqual(
            out.strip(),
            '<h3>BOTCHED HOMES</h3><span style="color:#f85e34">HGTV</span><span style="color:#f85e34">2026</span>',
        )

    def test_blok_klien_transpile_dan_jalan_di_node(self):
        js_code = run_ns("""
            buat skrip = klien {
                buat hitung = status(1)
                buat log = []
                efek(tugas() {
                    log.push("nilai=" + hitung.ambil())
                })
                tugas tambah(n) {
                    hitung.ubah(x => x + n)
                }
                ulangi 2 kali {
                    tambah(5)
                }
                buat daftarNama = ["Marty", "Nancy"]
                untuk setiap nama dari daftarNama {
                    buat label = nama == "Marty" ? "PRES" : "VP"
                    log.push("${nama}:${label}")
                }
                cetak(log.join("|"))
            }
            cetak(skrip)
        """)
        self.assertIn("function __mhdStatus", js_code)
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js diperlukan untuk eksekusi uji transpiler JS")
        proc = subprocess.run(
            [node, "-e", js_code],
            capture_output=True, text=True, encoding="utf-8", timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.strip(),
            "nilai=1|nilai=6|nilai=11|Marty:PRES|Nancy:VP",
        )


if __name__ == "__main__":
    unittest.main()

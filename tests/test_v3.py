"""Pengujian Mohede (Bahasa Indonesia murni + native + ekstensi) (Bahasa Indonesia murni + native + ekstensi).

Jalankan: python -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.interpreter import Interpreter  # noqa: E402


def run_ns(code):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(code, "<test-v3>")
    return out.getvalue()


class TestSintaksIndonesia(unittest.TestCase):
    def test_sintaks_lengkap_v3(self):
        out = run_ns("""
            buat nama: teks = "Budi"
            tetap NILAI_TETAP: angka = 10
            buat aktif: logika = benar
            tugas hitungLuas(panjang, lebar) {
                kembalikan panjang * lebar
            }
            cetak(hitungLuas(4, 5))
            buat skor = 75
            jika skor >= 80 {
                cetak("Lulus")
            } selain jika skor >= 60 {
                cetak("Remedial")
            } selainnya {
                cetak("Ulang")
            }
            buat total = 0
            ulangi 5 kali { total += 1 }
            cetak(total)
            buat keranjang = [10, 20]
            untuk setiap item dari keranjang {
                cetak(item)
            }
            buat berhentiSekali = salah
            selama !berhentiSekali {
                cetak("sekali")
                berhentiSekali = benar
            }
            cetak(NILAI_TETAP + 1)
        """)
        self.assertEqual(out.splitlines(),
                         ["20", "Remedial", "5", "10", "20",
                          "sekali", "11"])

    def test_coba_tangkap(self):
        out = run_ns("""
            coba {
                buat x = 10 / 0
                cetak("tidak tercapai")
            } tangkap gagal {
                cetak("Error: ${gagal}")
            }
            coba {
                cetak(variabelYangTidakAda)
            } tangkap {
                cetak("tertangkap tanpa variabel")
            }
            cetak("lanjut setelah error")
        """)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("Error: Pembagian dengan nol"))
        self.assertIn("baris 3", lines[0])
        self.assertEqual(lines[1], "tertangkap tanpa variabel")
        self.assertEqual(lines[2], "lanjut setelah error")

    def test_modul_indonesia_penuh(self):
        out = run_ns("""
            buat app = Layanan.buat("Uji")
            app.dapatkan("/halo", tugas(req, res) {
                res.json({pesan: "halo"})
            })
            cetak(app.tangani("GET", "/halo").body)
            buat db = BasisData.buka()
            db.eksekusi("CREATE TABLE t (nama TEXT)")
            db.eksekusi("INSERT INTO t (nama) VALUES (?)", ["Kopi"])
            cetak(db.satu("SELECT nama FROM t").nama)
            db.tutup()
            cetak(Tampilan.template("Halo {{nama}}", {nama: "Dunia"}))
            buat g = Permainan.buat({modeUji: benar})
            cetak(tipe(g))
            cetak(Berkas.env("MOHEDE_TEST_TIDAK_ADA", "bawaan"))
        """)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[0]), {"pesan": "halo"})
        self.assertEqual(lines[1:], ["Kopi", "Halo Dunia", "game",
                                     "bawaan"])


class TestNative(unittest.TestCase):
    def _cli(self, *args, **kwargs):
        return subprocess.run(
            [sys.executable, str(ROOT / "mohede.py"), *args],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", timeout=300, **kwargs)

    def test_build_exe_native(self):
        program = """
            buat total = 0
            buat i = 0
            selama i < 1000 {
                total += i
                i += 1
            }
            cetak(total)
            tugas fib(n) {
                jika n < 2 { kembalikan n }
                kembalikan fib(n - 1) + fib(n - 2)
            }
            cetak(fib(20))
            buat xs = [1, 2, 3]
            xs.push(4)
            cetak(panjang(xs))
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "prog.mhd"
            exe = Path(tmp) / "prog.exe"
            src.write_text(program, encoding="utf-8")
            proc = self._cli("build", str(src), "-o", str(exe))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(exe.is_file())
            self.assertGreater(exe.stat().st_size, 100_000)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(),
                             ["499500", "6765", "4"])

    def test_build_fitur_tidak_didukung(self):
        program = """
            komponen Kotak {
                buat isi = 1
            }
            cetak(Kotak.isi)
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "komponen.mhd"
            src.write_text(program, encoding="utf-8")
            proc = self._cli("build", str(src), "-o",
                             str(Path(tmp) / "x.exe"))
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("tidak didukung", proc.stderr)

    def test_contoh05_build_dan_jalan(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "benchmark05.exe"
            proc = self._cli(
                "build",
                str(ROOT / "examples" / "05_benchmark_kecepatan.mhd"),
                "-o", str(exe))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("499999500000", run.stdout)
            self.assertIn("fib(28) = 317811", run.stdout)
            self.assertIn("332833500", run.stdout)

    def test_bench_cepat(self):
        proc = self._cli("bench", "--cepat")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Interpreter Mohede", proc.stdout)
        self.assertIn("Python 3", proc.stdout)
        self.assertIn("Multi-Core bebas GIL", proc.stdout)
        self.assertIn("Native C++23", proc.stdout)
        self.assertIn("Loop per iterasi", proc.stdout)

    def test_native_bugfixes_dan_paritas(self):
        program = """
            // 1. Perbandingan kosong & logika
            cetak(kosong == kosong)
            cetak(benar == benar)
            cetak(salah == salah)
            cetak(benar != salah)
            cetak(kosong != 0)

            // 2. Urutan evaluasi buat global setelah mutasi & pemanggilan tugas
            tugas gandakan(v) { kembalikan v * 2 }
            buat daftarUji = []
            ulangi 4 kali { daftarUji.push(1) }
            buat panjangDaftar = panjang(daftarUji)
            buat hasilGanda = gandakan(panjangDaftar)
            cetak(panjangDaftar)
            cetak(hasilGanda)

            // 3. Cek anotasi tipe & error runtime tertangkap di native
            coba {
                buat salahTipe: angka = "bukan angka"
                cetak("TIDAK BOLEH")
            } tangkap e1 {
                cetak("tipe-ok")
            }

            // 4. ulangi negatif & desimal
            buat cUlang = 0
            ulangi 2.9 kali { cUlang += 1 }
            cetak(cUlang)
            coba {
                ulangi -1 kali { cetak("X") }
            } tangkap e2 {
                cetak("ulangi-negatif-ok")
            }

            // 5. Cek aritas builtin, 0 ** -1, unary + pada string
            coba { panjang() } tangkap { cetak("aritas-ok") }
            coba { buat z = 0 ** -1 } tangkap { cetak("pangkat-nol-ok") }
            coba { buat p = +"halo" } tangkap { cetak("unary-plus-ok") }
            cetak(2 ** 100 > 1e30)

            // 6. Postfix/prefix ++/-- pada indeks & anggota peta
            buat arr = [10, 20]
            cetak(arr[0]++)
            cetak(++arr[0])
            buat obj = { skor: 5, dari: "Jakarta" }
            cetak(obj.skor++)
            cetak(obj.skor)
            cetak(obj.dari)

            // 7. Tidak ada bentrok nama _x / x_ / x dan redefinisi buat
            buat x = 1
            buat _x = 2
            buat x_ = 3
            buat x = 4
            cetak(x + _x + x_)

            // 8. Lambda stateless & fungsi kelas satu
            buat tambah = tugas(a, b = 5) => a + b
            buat fnRef = gandakan
            cetak(tambah(7))
            cetak(tambah(7, 3))
            cetak(fnRef(9))
        """
        expected = run_ns(program).splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "paritas.mhd"
            exe = Path(tmp) / "paritas.exe"
            src.write_text(program, encoding="utf-8")
            proc = self._cli("build", str(src), "-o", str(exe))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(), expected)
            self.assertEqual(expected[:5],
                             ["true", "true", "true", "true", "true"])

    def test_contoh01_build_dan_jalan_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dasar01.exe"
            proc = self._cli("build",
                             str(ROOT / "examples" / "01_dasar.mhd"),
                             "-o", str(exe))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("duaKali(21) = 42", run.stdout)
            self.assertIn("Jumlah 1..5 = 15", run.stdout)
            self.assertIn("Tertangkap dengan aman: Pembagian dengan nol",
                          run.stdout)
            self.assertIn("Semua contoh dasar berhasil dijalankan.",
                          run.stdout)

    def test_closure_lokal_fallback_interpreter(self):
        program = """
            tugas buatPenghitung() {
                buat n = 0
                kembalikan tugas() { n += 1; kembalikan n }
            }
            buat hitung = buatPenghitung()
            cetak(hitung())
            cetak(hitung())
        """
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "closure.mhd"
            src.write_text(program, encoding="utf-8")
            build = self._cli("build", str(src), "-o",
                              str(Path(tmp) / "closure.exe"))
            self.assertNotEqual(build.returncode, 0)
            self.assertIn("closure", build.stderr.lower())
            run = self._cli("run", str(src))
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.splitlines(), ["1", "2"])


class TestPerbaikanV301(unittest.TestCase):
    def test_tombol_web_dan_db_dan_game_dan_helper(self):
        out = run_ns("""
            buat t1 = Tampilan.tombol("Simpan")
            buat t2 = Tampilan.tombol("Klik", { kelas: "danger", tipe: "button" })
            buat t3 = Tampilan.tombolAksi("Hapus", "DELETE", "/api/1", { kelas: "danger" })
            cetak(t1)
            cetak(t2)
            cetak(t3)

            buat db = BasisData.buka()
            db.run("CREATE TABLE u (nama TEXT)")
            db.run("INSERT INTO u (nama) VALUES (?)", ["Budi"])
            cetak(db.ambilSatu("SELECT nama FROM u").nama)
            db.tutup()

            buat g = Permainan.buat({ modeUji: benar })
            g.gambarTeks(16, 24, "HUD", "#fff", 18, "kiri")
            cetak("game-ok")

            buat m = { dari: "Bandung", untuk: "Surabaya" }
            cetak(m.dari + "->" + m.untuk)
        """)
        lines = out.splitlines()
        self.assertIn('type="submit"', lines[0])
        self.assertEqual(lines[1].count('class="'), 1)
        self.assertIn('class="mhd-button danger"', lines[1])
        self.assertEqual(lines[2].count('class="'), 1)
        self.assertIn('class="mhd-button danger"', lines[2])
        self.assertEqual(lines[3], "Budi")
        self.assertEqual(lines[4], "game-ok")
        self.assertEqual(lines[5], "Bandung->Surabaya")

    def test_helper_diskon_negatif(self):
        code = (
            'impor "examples/helper_diskon.mhd" sebagai Diskon\n'
            'cetak(Diskon.formatRupiah(-500))\n'
            'cetak(Diskon.formatRupiah(-150000))\n'
            'cetak(Diskon.formatRupiah(1234567))\n'
        )
        out = run_ns(code)
        self.assertEqual(out.splitlines(), ["-500", "-150.000", "1.234.567"])

    def test_tampilan_modern_v3(self):
        out = run_ns("""
            buat isi = Tampilan.bagian("hero",
                Tampilan.wadah(
                    Tampilan.elemen("h1", "MONUMENTAL", { kelas: "display" }) +
                    Tampilan.tautan("Karya", "#work", { kelas: "cta" }) +
                    Tampilan.tombol("<span>Tonton</span>", { raw: benar, kelas: "btn-play", polos: benar }) +
                    Tampilan.marquee(["<span>ABC</span>", "<span>HBO</span>"], { kelas: "pita" }) +
                    Tampilan.kanvas("grid-utama", { kelas: "vec-grid" }) +
                    Tampilan.modal("modal-uji", "Judul Modal",
                        Tampilan.formAksi("/api/uji",
                            Tampilan.input("nama", "Nama", "text", { petunjuk: "Isi nama", wajib: benar }) +
                            Tampilan.areaTeks("pesan", "Pesan", { baris: 4, petunjuk: "Tulis..." }) +
                            Tampilan.tombol("Kirim"),
                            { async: benar, id: "form-uji" }
                        )
                    ),
                    { kelas: "inner" }
                ),
                { kelas: "hero-sec", tema: "gelap", reveal: "skala" }
            )
            buat html = Tampilan.halaman("Studio Monument", isi, {
                tataLetak: "penuh",
                deskripsi: "Studio kreatif",
                font: ["Anton", "Inter:wght@400;600"],
                tema: { crimson: "#760000", coral: "#f85e34" },
                animasiHalus: benar,
                bodyKelas: "tema-monument",
                gaya: ".display{font-size:8rem}"
            })
            cetak(html)
        """)
        for needle in (
            "fonts.googleapis.com/css2?family=Anton&amp;family=Inter:wght@400;600",
            "--crimson:#760000",
            "--coral:#f85e34",
            'class="tema-monument"',
            'id="hero"',
            'data-tema="gelap"',
            'data-mhd-reveal="skala"',
            'class="btn-play"',
            'class="mhd-marquee pita"',
            'id="grid-utama"',
            'role="dialog"',
            'data-mhd-async="true"',
            'placeholder="Isi nama"',
            "required",
            'rows="4"',
            "IntersectionObserver",
        ):
            self.assertIn(needle, out)
        self.assertNotIn("mhd-header", out)
        self.assertNotIn("mhd-container", out)


class TestEkstensiV3(unittest.TestCase):
    def test_aset_ekstensi_v3(self):
        ext = ROOT / "vscode-mohede"
        pkg = json.loads((ext / "package.json").read_text(
            encoding="utf-8"))
        self.assertEqual(pkg["version"], "3.4.0")
        self.assertEqual(pkg["displayName"], "Mohede")
        self.assertEqual(pkg["contributes"]["languages"][0]["extensions"], [".mhd"])
        self.assertEqual(pkg["main"], "./extension.js")
        self.assertTrue((ext / "extension.js").is_file())
        self.assertTrue((ext / "languageData.js").is_file())
        self.assertTrue((ext / "CHANGELOG.md").is_file())
        self.assertTrue((ext / "images" / "mohede-icon.png").is_file())
        self.assertTrue((ext / "images" / "mohede-icon.svg").is_file())
        self.assertTrue((ext / "mohede-3.4.0.vsix").is_file())
        self.assertTrue((ROOT / "releases" / "nusascript-4.2.0-mohede-update.vsix").is_file())
        self.assertTrue((ext / "images" / "mohede-file-dark.svg").is_file())
        self.assertTrue((ext / "images" / "mohede-file-light.svg").is_file())
        self.assertTrue((ext / "images" / "mohede-logo.svg").is_file())
        self.assertTrue((ext / "images" / "mohede-logo-dark.svg").is_file())
        self.assertTrue((ext / "images" / "mohede-logo.png").is_file())
        self.assertTrue((ext / "images" / "mohede-logo-dark.png").is_file())

        grammar = (ext / "syntaxes" / "mohede.tmLanguage.json") \
            .read_text(encoding="utf-8")
        json.loads(grammar)
        for word in ("buat", "tetap", "tugas", "tampilan", "klien",
                     "ulangi", "coba", "tangkap", "logika",
                     "Layanan", "Tampilan", "BasisData", "Permainan",
                     "status", "efek", "dengar", "ambilJSON", "waktuZona",
                     "struktur", "gabungan", "enum", "bahaya", "rakitan",
                     "tunda", "eksternal", "ekspor", "statis", "pindah",
                     "pastikan_kompilasi", "u64", "usize", "tak_kembali",
                     "Hasil", "Opsi", "@[a-zA-Z_]", "0[xX]", "\\\\+%",
                     "baca_volatil", "atomik_tambah"):
            self.assertIn(word, grammar)

        snippets = json.loads((ext / "snippets" / "mohede.json")
                              .read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(snippets), 35)
        joined_snippets = json.dumps(snippets, ensure_ascii=False)
        for kw in ("buat", "tetap", "tugas", "tampilan", "klien",
                   "ulangi", "untuk setiap", "coba", "tangkap",
                   "Layanan", "Tampilan", "BasisData", "Permainan",
                   "status", "efek", "dengar", "panggungGulir",
                   "akordeonPita", "gridVektor", "gayaPeta", "mohede.py dev"):
            self.assertIn(kw, joined_snippets)

        readme = (ext / "README.md").read_text(encoding="utf-8")
        for needle in ("Mohede", ".mhd", "Nias", "buat", "tetap", "tugas", "tampilan",
                       "klien", "ulangi", "untuk setiap", "coba", "tangkap",
                       "mohede.py build", "mohede.py dev", "Layanan", "Tampilan",
                       "BasisData", "Permainan", "status", "efek", "dengar",
                       "ambilJSON", "panggungGulir", "akordeonPita",
                       "mohede-3.4.0.vsix"):
            self.assertIn(needle, readme)

        changelog = (ext / "CHANGELOG.md").read_text(encoding="utf-8")
        for needle in ("## [3.0.0]", "## [1.0.0]", "Mohede", ".mhd", "tampilan",
                       "klien", "HTTP 206", "Ni'owulurai"):
            self.assertIn(needle, changelog)

    def test_intellisense_dan_hover_ekstensi(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js diperlukan untuk uji ekstensi")
        script = r"""
            const assert = require("assert");
            const ld = require("./languageData.js");

            const doc = [
              'buat app = Layanan.buat("Toko")',
              'buat db = BasisData.buka("toko.db")',
              'buat g = Permainan.buat("Arcade", 800, 600)',
              'buat buah: daftar = ["apel"]',
              'buat gaya = r"body { color: #fff; }"',
              'buat klik = status(0)',
              'tampilan KartuKarya(judul, kategori) {',
              '    Tampilan.elemen("h3", judul)',
              '}',
              'tugas hitung(a, b) { kembalikan a + b }',
              'app.dapatkan("/", tugas(req, res) {',
              '    res.json({ ok: benar })',
              '})'
            ].join("\n");

            // 1. Kata kunci & builtin Bahasa Indonesia v3-v4
            const general = ld.getCompletions(doc, "bu");
            const labels = new Set(general.map(i => i.label));
            const namaAI = ["latih", "prediksi", "evaluasi", "latihBahasa", "hasilkan",
              "simpanModel", "muatModel", "cari", "agen", "lanjutLatih", "vektor", "kemiripan"];
            for (const alias of ["Akal", "AI"]) {
              const usulan = ld.getCompletions("", alias + ".");
              for (const nama of namaAI) assert(usulan.some(u => u.label === nama), alias + "." + nama);
              const s = ld.getSignatureHelp("", alias + ".lanjutLatih(model, data, ");
              assert(s && s.activeParameter === 2 && s.label.includes("opsi"));
              const h = ld.getHover("", alias + ".latihBahasa(teks)", alias.length + 2);
              assert(h && h.markdown.includes("Transformer"));
            }
            assert.deepStrictEqual(ld.analyzeDiagnostics(
              'buat model = Akal.latih([[[1], "ada"], [[0], "habis"]])\ntulis AI.prediksi(model, [1]).label'
            ), []);
            const pentas = "buat permainan = klien {\n  buat dunia = Pentas3D.buka()\n  buat bola = dunia.bola(1, 123)\n}";
            assert.deepStrictEqual(ld.analyzeDiagnostics(pentas), []);
            for (const nama of ["badan", "bola", "model", "mulai", "sentuh", "bidik"]) {
              assert(ld.getCompletions(pentas, "dunia.").some(i => i.label === nama));
            }
            for (const [mod, method] of [["Pentas3D","buka"], ["Pentas3D","objek"], ["Lumbung","simpan"], ["Inti","tombol"],
                ["Lumbung","transaksi"], ["Lumbung","awalan"], ["Inti","perintah"],
                ["Tampilan","dokumen"], ["Tampilan","teksAman"], ["Dunia3D","tampilkan"], ["Dunia3D","simulasikan"],
                ["Tampilan","elemen"], ["Tampilan","tautan"], ["Tampilan","gambar"], ["Layanan","sajikan"], ["Jendela","pesan"], ["Akal","klasifikasi"]]) {
              assert(labels.has(mod));
              assert(ld.getCompletions("",mod + ".").some(i => i.label === method));
            }
            assert.deepStrictEqual(ld.analyzeDiagnostics('Lumbung.simpan("p", "x", "42")\nInti.henti()'), []);
            assert.deepStrictEqual(ld.analyzeDiagnostics('Lumbung.transaksi("demo", [])\nDunia3D.tampilkan("Tes", 1, 9, 3)\nDunia3D.simulasikan(1, 9, 3)\nAkal.klasifikasi("a", [["b", "a"]])\nInti.perintah("hai", "Hai")\nLayanan.sajikan(0, {"/": "hai"}, 1)'), []);
            assert(labels.has("jikaKosong"));
            assert(!ld.RESERVED_VAR_NAMES.has("jikaKosong"));
            assert.deepStrictEqual(ld.analyzeDiagnostics(
              'buat a = kosong jikaKosong 0\nbuat b = a ?? 1'), []);
            assert(ld.analyzeDiagnostics('buat a = kosong ?? hilang')
              .some(d => d.message.includes("hilang")));
            for (const kw of [
              "buat", "tetap", "tugas", "tampilan", "klien",
              "ulangi", "untuk setiap", "coba", "tangkap",
              "Layanan", "Tampilan", "BasisData", "Permainan",
              "status", "efek", "pilih", "pilihSemua", "dengar",
              "ambilJSON", "waktuZona", "KartuKarya"
            ]) {
              assert(labels.has(kw), "Hilang completion: " + kw);
            }

            // 2. Lanjutan frasa Bahasa Indonesia
            const untukComp = ld.getCompletions(doc, "untuk ");
            assert(untukComp.some(i => i.filterText === "setiap"), "Lanjutan 'untuk setiap' hilang");
            const selainComp = ld.getCompletions(doc, "selain ");
            assert(selainComp.some(i => i.label === "jika"), "Lanjutan 'selain jika' hilang");
            const ulangiComp = ld.getCompletions(doc, "ulangi 5 ");
            assert(ulangiComp.some(i => i.label === "kali"), "Lanjutan 'ulangi N kali' hilang");

            // 3. Anotasi tipe setelah ':'
            const typeComp = ld.getCompletions(doc, "buat nama: ");
            const typeLabels = new Set(typeComp.map(i => i.label));
            for (const t of ["teks", "angka", "logika", "daftar", "objek"]) {
              assert(typeLabels.has(t), "Tipe hilang: " + t);
            }

            // 4. Member setelah '.' (modul + inferensi instance v3-v4)
            assert(ld.getCompletions(doc, "Layanan.").some(i => i.label === "buat"));
            const tampilMembers = new Set(ld.getCompletions(doc, "Tampilan.").map(i => i.label));
            for (const m of [
              "halaman", "elemen", "bagian", "wadah", "grid", "baris",
              "video", "svgInline", "modal", "marquee", "panggungGulir",
              "fluid", "gayaPeta", "gridVektor", "kursorKustom",
              "akordeonPita", "potongOrganik", "skripKustom"
            ]) {
              assert(tampilMembers.has(m), "Tampilan." + m + " hilang");
            }
            assert(ld.getCompletions(doc, "BasisData.").some(i => i.label === "buka"));
            assert(ld.getCompletions(doc, "Permainan.").some(i => i.label === "buat"));
            assert(ld.getCompletions(doc, "app.").some(i => i.label === "dapatkan"));
            assert(ld.getCompletions(doc, "app.").some(i => i.label === "aktifkanHotReload"));
            assert(ld.getCompletions(doc, "app.").some(i => i.label === "picuReload"));
            assert(ld.getCompletions(doc, "db.").some(i => i.label === "eksekusi"));
            assert(ld.getCompletions(doc, "g.").some(i => i.label === "gambarKotak"));
            assert(ld.getCompletions(doc, "res.").some(i => i.label === "json"));
            assert(ld.getCompletions(doc, "buah.").some(i => i.label === "push"));
            assert(ld.getCompletions(doc, "gaya.").some(i => i.label === "replace"));
            const sigMembers = new Set(ld.getCompletions(doc, "klik.").map(i => i.label));
            for (const m of ["ambil", "atur", "ubah", "pantau"]) {
              assert(sigMembers.has(m), "SignalInstance." + m + " hilang");
            }

            // 5. Hover documentation v3-v4
            const hBuat = ld.getHover(doc, "buat x = 1", 1);
            assert(hBuat && hBuat.markdown.includes("variabel"), "Hover buat gagal");
            const hUlangi = ld.getHover(doc, "ulangi 5 kali {}", 2);
            assert(hUlangi && hUlangi.markdown.includes("ulangi"), "Hover ulangi gagal");
            const hTampilanKw = ld.getHover(doc, "tampilan Kartu() {}", 2);
            assert(hTampilanKw && hTampilanKw.markdown.includes("UI deklaratif"), "Hover tampilan gagal");
            const hKlienKw = ld.getHover(doc, "buat s = klien {}", 11);
            assert(hKlienKw && hKlienKw.markdown.includes("ES2022"), "Hover klien gagal");
            const hMod = ld.getHover(doc, "Tampilan.halaman(\"A\", \"B\")", 11);
            assert(hMod && hMod.markdown.includes("HTML5"), "Hover Tampilan.halaman gagal");
            const hMotion = ld.getHover(doc, "Tampilan.panggungGulir(\"p\", \"\")", 12);
            assert(hMotion && hMotion.markdown.includes("--p"), "Hover Tampilan.panggungGulir gagal");
            const hInst = ld.getHover(doc, "g.gambarKotak(0, 0, 10, 10)", 4);
            assert(hInst && hInst.markdown.includes("gambarKotak"), "Hover g.gambarKotak gagal");
            const hSignal = ld.getHover(doc, "klik.ubah(tugas(n) => n + 1)", 6);
            assert(hSignal && hSignal.markdown.includes("sinyal"), "Hover klik.ubah gagal");
            const hLocal = ld.getHover(doc, "cetak(hitung(1, 2))", 8);
            assert(hLocal && hLocal.markdown.includes("hitung(a, b)"), "Hover simbol lokal gagal");
            const hLocalView = ld.getHover(doc, "buat html = KartuKarya(\"A\", \"B\")", 15);
            assert(hLocalView && hLocalView.markdown.includes("KartuKarya(judul, kategori)"), "Hover simbol tampilan lokal gagal");

            // 6. Signature help v3-v4
            const sig = ld.getSignatureHelp(doc, "g.gambarKotak(10, 20, ");
            assert(sig && sig.label.includes("gambarKotak") && sig.activeParameter === 2, "Signature help gagal");
            const sigView = ld.getSignatureHelp(doc, "KartuKarya(\"Film\", ");
            assert(sigView && sigView.label.includes("KartuKarya") && sigView.activeParameter === 1, "Signature help tampilan gagal");
            const sigDengar = ld.getSignatureHelp(doc, "dengar(\"#btn\", \"click\", ");
            assert(sigDengar && sigDengar.label.includes("dengar") && sigDengar.activeParameter === 2, "Signature help dengar gagal");

            for (const nama of ["sifat", "terapkan", "kumpulMemori", "Alur", "Tabel"]) {
              assert(labels.has(nama), "Pelengkapan 3.4 hilang: " + nama);
            }
            const alur = ld.getCompletions('impor "../pustaka/Alur.mhd" sebagai Alur', "Alur.");
            assert(alur.some(x => x.label === "terdampak"));
            assert(alur.some(x => x.label === "jalurKritis"));
            const tabel = ld.getCompletions('impor "../pustaka/Tabel.mhd" sebagai Tabel', "Tabel.");
            assert(tabel.some(x => x.label === "bacaCSV") && tabel.some(x => x.label === "tulisCSV"));
            const generik = "sifat Nama { tugas nama(): teks }\ntugas id<T: Nama>(x: T): T { kembalikan x }";
            assert.deepStrictEqual(ld.analyzeDiagnostics(generik), []);
            assert(ld.analyzeDiagnostics(generik + "\ncetak(tidakAda)").some(d => d.message.includes("tidakAda")));

            // 7. v3.0.0 profil inti: completion, @atribut, hover, & 0 false positive diagnostik
            for (const sysItem of [
              "struktur", "gabungan", "enum", "bahaya", "tunda", "rakitan",
              "eksternal", "ekspor", "statis", "pindah", "pastikan_kompilasi",
              "u8", "u64", "i64", "usize", "f64", "tak_kembali", "Hasil", "Opsi",
              "@padat", "@tataletak", "@masuk", "@panik", "@bagian", "@milik",
              "ukuran", "sejajar", "geser", "baca_volatil", "tulis_volatil",
              "atomik_muat", "atomik_simpan", "atomik_tambah", "salin_memori"
            ]) {
              assert(labels.has(sysItem), "Hilang completion v3 inti: " + sysItem);
            }
            const attrComp = new Set(ld.getCompletions("", "@").map(i => i.label));
            for (const a of ["@padat", "@tataletak", "@sejajar", "@masuk", "@panik", "@bagian", "@milik"]) {
              assert(attrComp.has(a), "Hilang completion atribut: " + a);
            }
            const hStruktur = ld.getHover("", "struktur Foo {}", 2);
            assert(hStruktur && hStruktur.markdown.includes("profil inti"), "Hover struktur gagal");
            const hU64 = ld.getHover("", "buat x: u64 = 1u64", 9);
            assert(hU64 && hU64.markdown.includes("64-bit"), "Hover u64 gagal");
            const hAttr = ld.getHover("", "@padat", 2);
            assert(hAttr && hAttr.markdown.includes("packed"), "Hover @padat gagal");
            const hVol = ld.getHover("", "baca_volatil(p)", 3);
            assert(hVol && hVol.markdown.includes("bahaya"), "Hover baca_volatil gagal");

            const intiSample = [
              '@padat',
              'struktur Header { magis: u32, bendera: u64 : 1 }',
              'statis PENGHITUNG: u64 = 0u64',
              'enum Status { Ok = 0, Gagal = 1 }',
              'pastikan_kompilasi(ukuran(Header) >= 4, "ok")',
              'ekspor tugas uji(p: *volatil u64): Hasil<u64, Status> {',
              '    buat v: u64 = 0xFFu64',
              '    bahaya {',
              '        v = baca_volatil(p) +% 1u64',
              '    }',
              '    kembalikan Hasil::Ok(v)',
              '}',
            ].join("\n");
            assert.deepStrictEqual(ld.analyzeDiagnostics(intiSample), [], "False positive di kode profil inti!");
            const symsInti = ld.extractDocumentSymbols(intiSample).symbols.map(s => s.name);
            assert(symsInti.includes("PENGHITUNG"), "extractSymbols harus menangkap mutable statis!");
            assert(ld.BUILTINS.atomik_banding_tukar.params.length === 5, "atomik_banding_tukar harus 5 param!");
            assert(!ld.BUILTINS.cpu_jeda.detail.includes("wajib `bahaya`"), "cpu_jeda aman tanpa bahaya!");

            console.log("INTELLISENSE_OK");
        """
        proc = subprocess.run(
            [node, "-e", script],
            cwd=str(ROOT / "vscode-mohede"),
            capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("INTELLISENSE_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()

"""Pentas3D di Node. Three.js asli, hanya kanvas dan penggambar GPU yang disulih."""
import json
import subprocess
import unittest
from pathlib import Path

from mohede.lexer import KEYWORDS, Lexer
from mohede.parser import Parser
from mohede.transpiler_js import transpile_js_block


MESIN = Path(__file__).resolve().parents[1] / "mohede" / "gim3d"
AWAL = r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const muat = path => vm.runInThisContext(fs.readFileSync(path, "utf8"), {filename:path});
muat("three.min.js");
class Renderer {
    constructor(options) { this.domElement = options.canvas; this.shadowMap = {}; this.frames = 0; }
    setPixelRatio(value) { this.ratio = value; }
    setSize(width, height) { this.size = [width, height]; }
    render(scene, camera) { assert(scene.isScene && camera.isCamera); this.frames++; }
    dispose() { this.closed = true; }
}
globalThis.THREE = {...THREE, WebGLRenderer:Renderer};
const canvas = {
    clientWidth: 960, clientHeight: 540,
    getBoundingClientRect() { return {left:20, top:40, width:this.clientWidth, height:this.clientHeight}; }
};
globalThis.document = Object.assign(new EventTarget(), {getElementById:id => id === "panggung" ? canvas : null});
globalThis.window = Object.assign(new EventTarget(), {devicePixelRatio:3});
const antre = new Map();
let urut = 0;
globalThis.requestAnimationFrame = fn => { antre.set(++urut, fn); return urut; };
globalThis.cancelAnimationFrame = id => antre.delete(id);
function bingkai(ms) {
    assert.equal(antre.size, 1);
    const [id, fn] = antre.entries().next().value;
    antre.delete(id);
    fn(ms);
}
muat("mesin.js");
const dekat = (x, y) => assert(Math.abs(x-y) < 1e-6, x+" != "+y);
"""


class TestMesinGim3D(unittest.TestCase):
    def jalankan(self, kode):
        hasil = subprocess.run(["node", "-"], input=AWAL + kode, cwd=MESIN,
                               capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(hasil.returncode, 0, hasil.stderr[-1800:])
        return hasil.stdout.strip()

    def test_api_mohede(self):
        sumber = """buat skrip = klien {
            buat dunia = Pentas3D.buka({langit: 0x110022, cahaya: salah})
            buat titik = Pentas3D.objek("Vector3", 1, 2, 3)
            buat kubus = dunia.kotak(1, 1, 1, "#ff9900")
            dunia.posisi(kubus, titik.x, titik.y, titik.z)
            dunia.putar(kubus, 0, 0.5, 0)
            tulis kubus.position.y, kubus.rotation.y, dunia.adegan.children.length
            dunia.tutup()
        }"""
        blok = Parser(Lexer(sumber).tokenize(), "<uji>", sumber).parse().statements[0].value.body
        self.assertEqual(self.jalankan(transpile_js_block(blok, gim3d=True)), "2 0.5 1")
        self.jalankan("const kunci = new Set(" + json.dumps(list(KEYWORDS)) + ");" + r"""
        const d = Pentas3D.buka();
        for (const nama of [...Object.keys(Pentas3D), ...Object.keys(d)]) {
            assert(!kunci.has(nama), "Bentrok dengan kata kunci Mohede: " + nama);
        }
        d.tutup();
        """)

    def test_adegan_dan_bidik(self):
        self.jalankan(r"""
        assert.throws(() => Pentas3D.buka({kanvas:"hilang"}), /kanvas/i);
        assert.throws(() => Pentas3D.objek("constructor"), /konstruktor/i);
        const d = Pentas3D.buka({bayangan:true});
        assert(d.cahayaLangit.isHemisphereLight && d.matahari.isDirectionalLight);
        assert.equal(d.perender.ratio, 1.5);
        assert.equal(d.perender.shadowMap.enabled, true);
        assert.deepEqual(d.perender.size, [960,540]);
        canvas.clientWidth = 540;
        window.dispatchEvent(new Event("resize"));
        dekat(d.kamera.aspect, 1);
        d.pandang(0, 0, 10, 0, 0, 0);
        const grup = d.kelompok();
        const kubus = d.kotak(2, 2, 2);
        grup.add(kubus);
        assert.equal(d.bidik(290,310).object, kubus);
        assert.equal(d.bidik(30,50), null);
        grup.visible = false;
        assert.equal(d.bidik(290,310), null);
        let dibuang = 0;
        kubus.geometry.addEventListener("dispose", () => dibuang++);
        d.hapus(grup);
        assert.equal(dibuang,1);
        d.gambar();
        assert.equal(d.perender.frames, 1);
        d.tutup();
        assert(d.perender.closed);
        """)

    def test_model_lokal(self):
        self.jalankan(r"""
        const d = Pentas3D.buka();
        const teks = "# contoh OBJ\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1/1/1 2 3 -1 # empat";
        const segi = d.model(teks, "#dd2200");
        assert.equal(segi.parent, d.adegan);
        assert.equal(segi.geometry.attributes.position.count, 6);
        dekat(segi.geometry.attributes.normal.getZ(5), 1);
        assert.throws(() => d.model(teks + "\nf 0 1 2"), /OBJ/);
        assert.throws(() => d.model("v 1 2 NaN"), /OBJ/);
        assert.throws(() => d.model("v 1 2 0"), /OBJ/);
        d.tutup();
        """)

    def test_bola_kotak_dan_gravitasi(self):
        self.jalankan(r"""
        const d = Pentas3D.buka();
        const bola = d.bola(0.5);
        const lantai = d.posisi(d.kotak(10, 2, 10), 0,-1,0);
        d.badan(lantai, {massa:0, pantul:1});
        const gerak = d.badan(bola, {pantul:1});
        d.posisi(bola, 0, 2, 0);
        assert(!d.sentuh(bola, lantai));
        d.fisika(1/60);
        dekat(gerak.kecepatan.y, -9.81/60);
        for (let i=0; i<34; ++i) d.fisika(1/60);
        assert(gerak.kecepatan.y > 0);
        assert(bola.position.y >= 0.5);
        dekat(lantai.position.y, -1);
        d.posisi(bola, 0, -0.1, 0);
        assert(d.sentuh(lantai, bola));
        d.fisika(1/60);
        dekat(bola.position.y, 0.5);
        d.posisi(bola, 5.4, 0.4, 0);
        assert(!d.sentuh(bola, lantai));
        d.hapus(bola);
        const y = bola.position.y;
        d.fisika(1/60);
        dekat(bola.position.y, y);
        assert.throws(() => d.badan(d.tabung(1,1)), /kotak/);
        assert.throws(() => d.badan(d.kotak(1,1,1), {massa:-1}), /massa/);
        assert.throws(() => d.fisika(-0.01), /detik/);
        d.tutup();
        """)

    def test_respons_tumbukan_antarbenda(self):
        self.jalankan(r"""
        const d = Pentas3D.buka();
        d.gravitasi.set(0,0,0);
        for (const bentuk of [() => d.kotak(1,1,1), () => d.bola(0.5)]) {
            const a = bentuk(), b = d.posisi(bentuk(), 1.01, 0, 0);
            const kiri = d.badan(a, {kecepatan:[1,0,0], pantul:1});
            const kanan = d.badan(b, {kecepatan:[-1,0,0], pantul:1});
            d.fisika(1/60);
            dekat(kiri.kecepatan.x, -1);
            dekat(kanan.kecepatan.x, 1);
            dekat(b.position.x - a.position.x, 1);
            d.hapus(a);
            d.hapus(b);
        }
        d.tutup();
        """)

    def test_putaran_dan_input(self):
        self.jalankan(r"""
        const d = Pentas3D.buka();
        const tekan = () => window.dispatchEvent(Object.assign(new Event("keydown"), {code:"KeyA"}));
        tekan();
        assert(d.tombol("KeyA"));
        window.dispatchEvent(new Event("blur"));
        assert(!d.tombol("KeyA"));
        let langkah = 0, gambar = 0;
        d.mulai(dt => { dekat(dt, 1/60); langkah++; },
                (alfa, dt) => { assert(alfa >= 0 && alfa < 1 && dt >= 0); gambar++; });
        bingkai(100);
        bingkai(150);
        assert.equal(langkah, 3);
        assert.equal(gambar, 2);
        bingkai(20150);
        assert(langkah <= 9);
        d.henti();
        assert.equal(antre.size, 0);
        d.mulai(() => d.henti());
        bingkai(23000);
        bingkai(23020);
        assert.equal(antre.size, 0);
        d.mulai();
        d.tutup();
        d.tutup();
        tekan();
        assert(!d.tombol("KeyA"));
        assert.equal(antre.size, 0);
        assert.throws(() => d.mulai(), /ditutup/);
        """)

    def test_benda_cepat_dan_rintangan_banyak(self):
        self.jalankan(r"""
        assert.throws(() => Pentas3D.buka({subLangkah:0}), /subLangkah/);
        const d = Pentas3D.buka({subLangkah:16});
        d.gravitasi.set(0,0,0);
        for (let i=64; i>=-64; --i) {
            const dinding = d.posisi(d.kotak(0.05,2,2), 5*i, 0, 0);
            d.badan(dinding, {massa:0, pantul:1});
        }
        const bola = d.posisi(d.bola(0.1), -1, 0, 0);
        const gerak = d.badan(bola, {kecepatan:[120,0,0], pantul:1});
        d.fisika(1/60);
        dekat(gerak.kecepatan.x, -120);
        assert(bola.position.x < -1);
        assert(d.lepasBadan(bola));
        assert(!d.lepasBadan(bola));
        d.tutup();
        """)

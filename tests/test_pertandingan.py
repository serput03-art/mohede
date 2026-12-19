"""Uji simulasi 7 vs 7 sesungguhnya tanpa browser, GPU, atau jaringan."""

import shutil
import subprocess
import unittest
from pathlib import Path

from mohede.lexer import Lexer
from mohede.parser import Parser
from mohede.transpiler_js import transpile_js_block


SUMBER = Path(__file__).resolve().parents[1] / "examples" / "bola" / "pertandingan.mhd"


@unittest.skipUnless(shutil.which("node"), "Perlu Node.js untuk menjalankan blok klien")
class UjiPertandingan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sumber = SUMBER.read_text(encoding="utf-8")
        ast = Parser(Lexer(sumber, str(SUMBER)).tokenize(), str(SUMBER), sumber).parse()
        cls.simulasi = transpile_js_block(ast.statements[0].value.body)

    def jalankan(self, tes):
        awal = """
            const assert = require('node:assert/strict');
            const window = {};
            const diam = {x:0, z:0, sprint:false, oper:false, tembak:false, ganti:false};
            const gerak = (s, n=1, aksi={}) => {
                for (let i=0; i<n; i++) s.langkah(1/60, {...diam, ...aksi});
            };
        """
        hasil = subprocess.run(
            ["node", "-"], input=awal + self.simulasi + "\n" + tes,
            text=True, encoding="utf-8", capture_output=True, timeout=20,
        )
        self.assertEqual(hasil.returncode, 0, hasil.stderr)

    def test_formasi_kontrol_oper_dan_stamina(self):
        self.jalankan("""
            const s = window.buatLaga(90, 2);
            assert.equal(s.pemain.length, 14);
            assert.equal(s.pemilik, s.aktif);
            const p = s.pemain[s.aktif];
            assert.equal(p.tim, 0);
            assert.ok(Math.hypot(s.bola.x, s.bola.z) < 0.01);
            for (const tim of [0, 1]) {
                const timku = s.pemain.filter(q => q.tim === tim);
                assert.equal(timku.length, 7);
                assert.equal(timku.filter(q => q.kiper).length, 1);
                assert.equal(new Set(timku.map(q => q.nomor)).size, 7);
            }
            const x0 = p.x;
            gerak(s, 30, {x:1, sprint:true});
            assert.ok(p.x > x0 + 3 && p.stamina < 1 && s.bola.x > p.x);
            const awal = s.aktif;
            gerak(s, 1, {oper:true, z:1});
            assert.equal(s.pemilik, -1);
            assert.ok(s.bola.vz > 0 && p.tendang > 0);
            assert.deepEqual(s.operan, [1, 0]);
            for (let i=0; i<95 && s.pemilik<0; i++) gerak(s);
            assert.equal(s.pemilik, s.aktif);
            assert.notEqual(s.aktif, awal);
            assert.ok(s.pemain[s.aktif].z > 0);
            gerak(s, 1, {ganti:true});
            assert.notEqual(s.aktif, s.pemilik);
            assert.equal(s.pemain[s.aktif].tim, 0);
        """)

    def test_tembakan_gol_mulai_ulang_dan_tendangan_meleset(self):
        self.jalankan("""
            const s = window.buatLaga(90, 2);
            const penyerang = s.pemain[s.aktif];
            penyerang.x = 40;
            penyerang.z = 0;
            s.pemain[7].z = -5;
            gerak(s, 1, {tembak:true, z:1});
            assert.equal(s.bola.vx > 0 && s.bola.vy > 0, true);
            assert.deepEqual(s.tembakan, [1, 0]);
            gerak(s, 30);
            assert.deepEqual(s.skor, [1, 0]);
            assert.equal(s.pencetak, penyerang.nama);
            assert.match(s.pesan, /GOL/);
            gerak(s, 110);
            assert.equal(s.pesan, "");
            assert.equal(s.pemain[s.pemilik].tim, 1);
            assert.deepEqual(s.skor, [1, 0]);
            for (const [z,y] of [[7,0.32],[0,4]]) {
                s.pemilik = -1;
                Object.assign(s.bola, {x:45.9,y,z,vx:18,vy:0,vz:0});
                gerak(s);
                assert.deepEqual(s.skor, [1, 0]);
                assert.ok(s.bola.vx < 0);
            }
            Object.assign(s.bola, {x:-45.9,y:0.32,z:-3,vx:-24,vy:0,vz:0});
            gerak(s);
            assert.deepEqual(s.skor, [1, 1]);
        """)

    def test_rebut_dan_penyelamatan_kiper(self):
        self.jalankan("""
            for (const aksi of [{oper:true}, {tembak:true}]) {
                const s = window.buatLaga(90, 2);
                gerak(s, 45);
                const p = s.pemain[s.aktif];
                const q = s.pemain[13];
                s.pemilik = 13;
                Object.assign(q, {x:p.x+1.5, z:p.z, arah:-Math.PI/2});
                gerak(s, 1, aksi);
                assert.equal(s.pemilik, s.aktif);
                assert.equal(s.tembakan[0], 0);
            }
            const s = window.buatLaga(90, 2);
            const k = s.pemain[0];
            s.pemilik = -1;
            Object.assign(s.bola, {x:k.x+1.5, y:1.9, z:k.z, vx:-26,vy:0,vz:0});
            gerak(s);
            assert.equal(s.pemilik, 0);
            gerak(s, 60);
            assert.equal(s.operan[0], 1);
        """)

    def test_pantulan_tembakan_dan_gravitasi(self):
        self.jalankan("""
            const s = window.buatLaga(90, 2);
            const bek = s.pemain[8];
            s.pemilik = -1;
            Object.assign(s.bola, {x:bek.x-1, y:1, z:bek.z, vx:32, vy:0, vz:0});
            gerak(s);
            assert.ok(s.pemilik === -1 && s.bola.vx < 0 && s.bola.vy > 0);
            Object.assign(s.bola, {x:5, y:1, z:28.9, vx:0, vy:-4, vz:12});
            gerak(s);
            assert.ok(s.bola.vz < 0 && s.bola.vy < -4);
            gerak(s, 9);
            assert.ok(s.bola.y >= 0.32 && s.bola.vy > 0);
        """)

    def test_laga_penuh_ai_aktif_dan_peluit_akhir(self):
        self.jalankan("""
            for (const level of [1,2,3]) {
                const s = window.buatLaga(90, level);
                for (let i=0; i < 60*130 && !s.selesai; i++) {
                    gerak(s);
                    assert.ok(s.pemilik >= -1 && s.pemilik < 14);
                    assert.ok(s.aktif >= 1 && s.aktif < 7);
                    assert.ok(s.bola.y >= 0.32 && Math.abs(s.bola.x) < 49 && Math.abs(s.bola.z) <= 29);
                    for (const p of s.pemain) {
                        assert.ok(Math.abs(p.x) <= 46 && Math.abs(p.z) <= 29);
                        assert.ok(Number.isFinite(p.arah + p.vx + p.vz + p.tendang));
                        assert.ok(p.stamina >= 0 && p.stamina <= 1);
                    }
                }
                assert.ok(s.selesai && s.sisa === 0);
                assert.ok(s.tembakan[1] > 0 && s.operan[1] > 0);
                const akhir = JSON.stringify(s);
                gerak(s, 10, {x:1, oper:true});
                assert.equal(JSON.stringify(s), akhir);
            }
        """)

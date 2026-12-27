// Hanya proses Node yang tersedia. Uji juga dijalankan dengan QuickJS dalam Docker.
"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");
const os = require("node:os");
const root = path.resolve(__dirname, "..");

function ruang(t) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "Mohede tanpa alat "));
    t.after(() => fs.rmSync(dir, {recursive: true, force: true}));
    for (const name of ["kompiler.mhd", "benih.cjs"]) {
        fs.copyFileSync(path.join(root, "mohede_mandiri", name), path.join(dir, name));
    }
    function perintah(args, berhasil = true, input = "") {
        const r = spawnSync(process.execPath, args, {cwd: dir, input, encoding: "utf8",
            windowsHide: true, timeout: 30000, env: {...process.env, PATH: "", MOHEDE_PYTHON: "tidak-ada"}});
        assert.ifError(r.error);
        assert.equal(r.status === 0, berhasil, JSON.stringify(args) + " " + r.stderr.slice(0,350));
        return r.stdout.replace(/\r\n/g, "\n");
    }
    const tulis = (file,data) => fs.writeFileSync(path.join(dir,file),data);
    const baca = file => fs.readFileSync(path.join(dir,file),"utf8");
    return {dir,perintah,tulis,baca};
}

test("CLI menyalin kemampuan kompilasi selama tiga generasi tanpa alat proyek", t => {
    const {dir,perintah,baca,tulis} = ruang(t);
    let awal = "benih.cjs";
    const acuan = baca(awal);
    for (const tujuan of ["satu.cjs","dua.cjs","tiga.cjs"]) {
        perintah([awal,"bangun","kompiler.mhd","-o",tujuan]);
        assert.equal(baca(tujuan),acuan);
        fs.unlinkSync(path.join(dir,awal));
        awal = tujuan;
    }
    assert.match(perintah([awal,"mandiri","--uji","-o","hasil.cjs"]),/Dua generasi identik/);
    tulis("contoh saya.mhd",'cetak("Mohede", masukan(), 6 * 7)');
    assert.equal(perintah([awal,"run","contoh saya.mhd"],true,"Niha\n"),"Mohede Niha 42\n");
    assert.match(perintah([awal,"versi"]),/Mohede 3.4.0/);
});

test("Pemeriksaan tidak menjalankan program, keluaran dijaga dan galat dipropagasikan", t => {
    const {perintah,tulis,baca} = ruang(t);
    const dasar = baca("benih.cjs");
    tulis("uji.mhd",'cetak(1 / 0)');
    perintah(["benih.cjs","periksa","uji.mhd"]);
    perintah(["benih.cjs","run","uji.mhd"],false);
    perintah(["benih.cjs","bangun","uji.mhd","-o","./benih.cjs"],false);
    assert.equal(baca("benih.cjs"),dasar);
    tulis("uji.mhd","buat x = ");
    tulis("lama.cjs","tetap");
    perintah(["benih.cjs","bangun","uji.mhd","-o","lama.cjs"],false);
    assert.equal(baca("lama.cjs"),"tetap");
    perintah(["benih.cjs","run","tidak-ada.mhd"],false);
    perintah(["benih.cjs","run","uji.mhd","--asing"],false);
});

test("Impor berulang berbagi satu modul, deteksi siklus dan isolasi berkas", t => {
    const {perintah,tulis} = ruang(t);
    tulis("hitung.mhd","buat n = 0\ntugas naik() { n += 1 kembalikan n }");
    tulis("a.mhd",'impor "./hitung.mhd" sebagai H\ntugas baca() { kembalikan H.naik() }');
    tulis("uji.mhd",'impor "a.mhd" sebagai A\nimpor "hitung.mhd" sebagai B\ncetak(A.baca(), B.naik())');
    assert.equal(perintah(["benih.cjs","run","uji.mhd"]),"1 2\n");
    tulis("a.mhd",'impor "uji.mhd" sebagai U');
    perintah(["benih.cjs","periksa","uji.mhd"],false);
});

test("SHA-256 UTF-8 cocok dengan node:crypto pada batas blok dan teks Unicode", t => {
    const {perintah,tulis} = ruang(t);
    const {createHash} = require("node:crypto");
    const teks = ["","abc","Åö Ω 🌱 🔎","a\u0000b", ...[1, 7, 55, 56, 57, 63, 64, 65, 119, 120, 128, 1025].map(n => "x".repeat(n))];
    tulis("input.json",JSON.stringify(teks));
    tulis("uji.mhd",'untuk setiap isi dari Berkas.bacaJSON("input.json") { cetak(Kripto.sha256(isi)) }');
    const hasil = perintah(["benih.cjs","jalan","uji.mhd"]);
    assert.deepEqual(hasil.trim().split("\n"), teks.map(x=>createHash("sha256").update(x).digest("hex")));
});

test("Berkas JSON dapat dibuat, dibaca, dan diganti di subfolder", t => {
    const {perintah,tulis,baca} = ruang(t);
    tulis("uji.mhd",[
        'buat p = "sub folder/data.json"',
        'Berkas.tulisJSON(p, [1])',
        'assert(Berkas.ada(p))',
        'Berkas.tulisJSON(p, {nama: "Nö", data: [benar,kosong]})',
        'cetak(Berkas.bacaJSON(p).nama)'
    ].join("\n"));
    assert.equal(perintah(["benih.cjs","jalan","uji.mhd"]),"Nö\n");
    assert.deepEqual(JSON.parse(baca("sub folder/data.json")), {nama:"Nö",data:[true,null]});
});

test("Program pustaka dan contoh AgenQ dapat dijalankan dari CLI baru", t => {
    const {perintah} = ruang(t);
    assert.match(perintah(["benih.cjs","jalan",path.join(root,"tests","mandiri.mhd")]),/Pustaka mandiri lulus/);
    assert.match(perintah(["benih.cjs","jalan",path.join(root,"examples","31_kebijakan.mhd")]),/Tujuan 12/);
});

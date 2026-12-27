// Jalankan dengan node --test tests/mandiri.test.cjs, termasuk tanpa Python dan g++.
"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const root = path.resolve(__dirname, "..");
const sumber = path.join(root, "mohede_mandiri", "kompiler.mhd");
const benih = path.join(root, "mohede_mandiri", "benih.cjs");
const driver = path.join(root, "peralatan", "mandiri.cjs");

function ruang(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mohede sendiri "));
  t.after(() => fs.rmSync(dir, {force: true, recursive: true}));
  function node(args, input = "", sukses = true) {
    const r = spawnSync(process.execPath, args, {cwd: dir, input, encoding: "utf8",
      windowsHide: true, timeout: 30000, env: {...process.env, PATH: ""}});
    assert.ifError(r.error);
    if (sukses) assert.equal(r.status, 0, r.stderr.slice(0, 500));
    else assert.notEqual(r.status, 0, "Seharusnya gagal");
    return r;
  }
  function jalankan(teks) {
    const berkas = path.join(dir, "program uji.mhd");
    fs.writeFileSync(berkas, teks);
    const kode = node([benih], berkas + "\n").stdout;
    return node(["-"], kode).stdout;
  }
  return {dir, node, jalankan};
}

test("Dua generasi identik dan hasilnya dapat berdiri sendiri", t => {
  const {dir, node} = ruang(t);
  const hasil = path.join(dir, "baru.cjs");
  node([driver, "--benih", "--uji", "-o", hasil]);
  assert.deepEqual(fs.readFileSync(hasil), fs.readFileSync(benih));
  assert.equal(node([hasil], sumber + "\n").stdout, fs.readFileSync(hasil, "utf8"));
  for (const nama of ["05_benchmark_kecepatan", "14_lintas", "34_alur", "35_tabel"]) {
    const kode = node([hasil], path.join(root, "examples", nama + ".mhd") + "\n").stdout;
    const keluaran = node(["-"], kode).stdout;
    assert.match(keluaran, { "05_benchmark_kecepatan": /fib\(28\) = 317811/,
      "14_lintas": /^121894264\n$/, "34_alur": /10 menit/, "35_tabel": /^001 Kopi/ }[nama]);
  }
  for (const nama of ["bindgen", "verifikasi_paket"]) {
    const kode = node([hasil], path.join(root, "mohede_mandiri", nama + ".mhd") + "\n").stdout;
    assert.match(node(["-"], kode).stdout, nama === "bindgen" ? /struktur KanvasC/ : /VERIFIKASI_MANDIRI_OK/);
  }
});

test("Prioritas operator, basis bilangan dan pemisah digit", t => {
  const {jalankan} = ruang(t);
  assert.equal(jalankan("cetak(0xff, 0B101, 0o17, 1_234, 007, 2.5e-1, 2 ** 3 ** 2)"),
               "255 5 15 1234 7 0.25 512\n");
});

test("Kesetaraan bertingkat dan evaluasi tunggal pada penugasan indeks", t => {
  const {jalankan} = ruang(t);
  const kode = [
    'buat xs = [[1], [2]]',
    'buat hitungAkses = 0',
    'tugas posisi() { hitungAkses += 1 kembalikan 1 }',
    'xs[posisi()] += [3]',
    'cetak(hitungAkses, xs == [[1], [2, 3]], [1] dalam xs, {a: [2]} != {a: [3]})',
    'buat n = -5',
    'n %= 3',
    'cetak(n, salah dan (1 / 0), benar atau (1 / 0))'
  ].join("\n");
  assert.equal(jalankan(kode), "1 true true true\n1 false true\n");
});

test("Sumber salah tidak mengganti hasil lama atau menjalankan program", t => {
  const {dir, node} = ruang(t);
  const src = path.join(dir, "tes.mhd");
  const out = path.join(dir, "tes.cjs");
  fs.writeFileSync(out, "lama");
  for (const salah of ['cetak("rusak)', "cetak(0b2)", "buat a = 3e+", "/* belum ditutup"]) {
    fs.writeFileSync(src, salah);
    const r = node([driver, "--benih", src, "-o", out], "", false);
    assert.match(r.stderr, /baris/);
    assert.equal(fs.readFileSync(out, "utf8"), "lama");
  }
  fs.writeFileSync(src, "cetak(1 / 0)");
  node([driver, "--benih", src, "-o", out]);
  assert.match(node([out], "", false).stderr, /Pembagian dengan nol.*baris 1/);
  // Uji pada salinan agar benih repositori selalu aman jika ada regresi.
  const salinan = path.join(dir, "peralatan", "mandiri.cjs");
  const lama = path.join(dir, "mohede_mandiri", "benih.cjs");
  fs.mkdirSync(path.dirname(salinan));
  fs.mkdirSync(path.dirname(lama));
  fs.copyFileSync(driver, salinan);
  fs.copyFileSync(benih, lama);
  fs.copyFileSync(sumber, path.join(path.dirname(lama), "kompiler.mhd"));
  assert.match(node([salinan, "--benih", "--uji", src, "-o", lama], "", false).stderr, /Benih/);
  assert.deepEqual(fs.readFileSync(lama), fs.readFileSync(benih));
});

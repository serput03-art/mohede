import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {
  runMohede,
  inspectIntiLayout,
  encodeShareCode,
  decodeShareCode,
} from '../site/js/mohede-engine.js';
import { PLAYGROUND_PRESETS } from '../site/js/playground.js';
import { initSiteUI } from '../site/js/site.js';

const ROOT = path.resolve(import.meta.dirname, '..');
const SITE = path.join(ROOT, 'site');

test('static assets, curated examples, and gitignore are configured', () => {
  const gitignore = fs.readFileSync(path.join(ROOT, '.gitignore'), 'utf8');
  assert.match(gitignore, /^site\/downloads\/$/m);
  for (const svg of ['mohede-icon.svg', 'mohede-logo.svg', 'mohede-logo-dark.svg']) {
    assert.ok(fs.existsSync(path.join(SITE, 'assets', svg)), `missing site/assets/${svg}`);
  }
  for (const ex of [
    '01_dasar.mhd',
    '09_gaya_kertas_anak.mhd',
    '11_lumbung.mhd',
    '19_layanan.mhd',
    '24_kernel_inti.mhd',
    '25_alokator_atomik.mhd',
    '26_ffi_c_driver.mhd',
  ]) {
    assert.ok(fs.existsSync(path.join(SITE, 'examples', ex)), `missing site/examples/${ex}`);
  }
  assert.equal(fs.existsSync(path.join(SITE, 'app.js')), false, 'legacy site/app.js should be removed');
});

test('variables, interpolation, arithmetic, precedence, hex literals, and ??', () => {
  const src = `
buat nama: teks = "Budi"
tetap TAHUN_LAHIR: angka = 2002
buat nilai = 92
buat cadangan = kosong ?? "Tamu"
tulis "Nilai \${nama}: \${2026 - TAHUN_LAHIR} (\${nilai >= 80})"
cetak(2 ** 10, 0x10 + 0b101, cadangan)
`;
  const res = runMohede(src);
  assert.equal(res.ok, true, res.error?.message);
  assert.equal(res.mode, 'aplikasi');
  assert.deepEqual(res.output, [
    'Nilai Budi: 24 (benar)',
    '1024 21 Tamu',
  ]);
});

test('Gaya Kertas syntax parity matches examples/09_gaya_kertas_anak.mhd idioms', () => {
  const src = `
nama adalah "Nia"
umur itu 10
simpan bintang = 0
tulis "Halo,", nama
jika umur lebih besar atau sama dengan 10 maka
    tulis "Anak Besar"
selain jika umur sama dengan 9 maka
    tulis "Hampir 10"
selainnya
    tulis "Anak Kecil"
selesai
jika umur tidak sama dengan 5 maka tulis "Bukan lima"
ubah bintang jadi 5
tambah bintang dengan 3
kurangi bintang dengan 1
bintang jadi bintang + 2
tulis "Bintang:", bintang
hitung i dari 1 sampai 3
    tulis "naik", i
selesai
hitung dari 2 sampai 1
    tulis "turun", angka
selesai
hitung g dari 0 sampai 4 langkah 2
    tulis "genap", g
selesai
ulangi 2 kali
    bilang "hore"
selesai
buat buah = ["apel", "mangga"]
untuk setiap b dari buah
    ucapkan "buah:", b
selesai
tugas sapaTeman
    tulis "Yaahowu!"
selesai
jalankan sapaTeman
buat pujian = cocokkan bintang
    pola 9 maka "Luar biasa!"
    pola 5..8 maka "Bagus!"
    lainnya maka "Berlatih!"
selesai
tulis pujian
`;
  const res = runMohede(src);
  assert.equal(res.ok, true, res.error?.message);
  assert.deepEqual(res.output, [
    'Halo, Nia',
    'Anak Besar',
    'Bukan lima',
    'Bintang: 9',
    'naik 1',
    'naik 2',
    'naik 3',
    'turun 2',
    'turun 1',
    'genap 0',
    'genap 2',
    'genap 4',
    'hore',
    'hore',
    'buah: apel',
    'buah: mangga',
    'Yaahowu!',
    'Luar biasa!',
  ]);
});

test('curly-brace functions, default args, lambdas, recursion, lists, maps, and loops', () => {
  const src = `
tugas sapa(nama, sapaan = "Halo") {
    kembalikan sapaan + ", " + nama + "!"
}
tugas faktorial(n) {
    jika n <= 1 { kembalikan 1 }
    kembalikan n * faktorial(n - 1)
}
buat duaKali = (x) => x * 2
buat tambah = tugas(a, b) => a + b
cetak(sapa("Sari"))
cetak(sapa("Andi", "Yaahowu"))
cetak("5! = " + faktorial(5))
cetak(duaKali(21), tambah(10, 5))

buat angka = [10, 20, 30]
angka.push(40)
cetak(panjang(angka), angka[-1], tipe(angka))

buat p = { nama: "Sari", umur: 28 }
p.umur += 1
cetak(p.nama, p["umur"])

buat total = 0
buat i = 0
selama i < 6 {
    i += 1
    jika i == 3 { lanjut }
    jika i == 5 { berhenti }
    total += i
}
cetak("total=" + total)
`;
  const res = runMohede(src);
  assert.equal(res.ok, true, res.error?.message);
  assert.deepEqual(res.output, [
    'Halo, Sari!',
    'Yaahowu, Andi!',
    '5! = 120',
    '42 15',
    '4 40 daftar',
    'Sari 29',
    'total=7',
  ]);
});

test('Review Focus: division by zero inside vs outside coba/tangkap', () => {
  const caught = runMohede(`
coba {
    buat x = 10 / 0
    tulis "tidak sampai"
} tangkap gagal {
    tulis "aman: \${gagal}"
}
`);
  assert.equal(caught.ok, true, caught.error?.message);
  assert.equal(caught.output.length, 1);
  assert.match(caught.output[0], /^aman: /);

  const uncaught = runMohede('tulis 10 / 0');
  assert.equal(uncaught.ok, false);
  assert.ok(uncaught.error);
  assert.equal(uncaught.error.line, 1);
  assert.match(uncaught.error.snippet, /\^/);
});

test('Review Focus: infinite loop and unbounded recursion guards abort cleanly', () => {
  const infLoop = runMohede('selama benar { buat x = 1 }', { maxSteps: 200 });
  assert.equal(infLoop.ok, false);
  assert.ok(infLoop.error);
  assert.match(infLoop.error.message, /langkah/i);

  const infRec = runMohede('tugas f(n) { kembalikan f(n + 1) }\ntulis f(0)', { maxCallDepth: 32 });
  assert.equal(infRec.ok, false);
  assert.ok(infRec.error);
  assert.match(infRec.error.message, /rekursi|kedalaman/i);
});

test('Review Focus: share code round-trip and malformed hash resilience', () => {
  const sample = 'tulis "Yaahowu! 🚀 — Mohede 3.0.0"';
  const encoded = encodeShareCode(sample);
  assert.ok(encoded.length > 0);
  assert.equal(decodeShareCode('#kode=' + encoded), sample);
  assert.equal(decodeShareCode(encoded), sample);
  assert.equal(decodeShareCode('#kode=!!!not-base64!!!'), null);
  assert.equal(decodeShareCode(''), null);
  assert.equal(decodeShareCode('#lain=abc'), null);
});

test('profil inti ABI layout inspector matches examples/24_kernel_inti.mhd', () => {
  const kernelSrc = fs.readFileSync(path.join(SITE, 'examples', '24_kernel_inti.mhd'), 'utf8');
  const report = inspectIntiLayout(kernelSrc);
  assert.equal(report.errors.length, 0, report.errors.join('\n'));
  const byName = Object.fromEntries(report.structs.map((s) => [s.name, s]));
  assert.equal(byName.KepalaMultiboot2.size, 24);
  assert.equal(byName.EntriGDT.size, 8);
  assert.equal(byName.GerbangIDT.size, 16);
  assert.equal(byName.GerbangIDT.fields.find((f) => f.name === 'offset_atas').offset, 8);
  assert.equal(byName.EntriHalaman.size, 8);
  assert.equal(byName.TabelHalaman.size, 4096);
  assert.equal(byName.TabelHalaman.align, 4096);
  assert.ok(report.assertions.length >= 7);
  assert.ok(report.assertions.every((a) => a.ok));

  const runRes = runMohede(kernelSrc);
  assert.equal(runRes.ok, true, runRes.error?.message);
  assert.equal(runRes.mode, 'inti');
  assert.ok(runRes.layoutReport && runRes.layoutReport.length >= 5);

  const failing = runMohede(`
@padat
struktur EntriGDT {
    batas_bawah: u16,
    basis_bawah: u16,
    basis_tengah: u8,
    akses: u8,
    granularitas: u8,
    basis_atas: u8,
}
pastikan_kompilasi(ukuran(EntriGDT) == 99, "harus 99")
`);
  assert.equal(failing.ok, false);
  assert.match(failing.error.message, /harus 99|pastikan_kompilasi/i);
});

test('all PLAYGROUND_PRESETS execute cleanly and include a profil inti ABI preset', () => {
  assert.equal(typeof initSiteUI, 'function');
  assert.ok(Array.isArray(PLAYGROUND_PRESETS) && PLAYGROUND_PRESETS.length >= 7);
  let sawInti = false;
  for (const preset of PLAYGROUND_PRESETS) {
    assert.ok(preset.id && preset.title && preset.tag && preset.code, `invalid preset metadata: ${preset?.id}`);
    const res = runMohede(preset.code);
    assert.equal(res.ok, true, `preset "${preset.id}" failed: ${res.error?.message}`);
    assert.ok(res.output.length > 0, `preset "${preset.id}" produced empty output`);
    if (res.mode === 'inti' && res.layoutReport?.length > 0) sawInti = true;
  }
  assert.equal(sawInti, true, 'expected at least one profil inti ABI preset');
});

const ALL_PAGES = ['index.html', 'install.html', 'learn.html', 'playground.html', 'community.html', '404.html'];
const PRIMARY_PAGES = ['index.html', 'install.html', 'learn.html', 'playground.html', 'community.html'];

function resolveSiteTarget(rawUrl) {
  const clean = rawUrl.split('#')[0].split('?')[0].trim();
  if (!clean || clean === '/') return path.join(SITE, 'index.html');
  const rel = clean.startsWith('/') ? clean.slice(1) : clean;
  const direct = path.join(SITE, rel);
  if (fs.existsSync(direct) && fs.statSync(direct).isFile()) return direct;
  const withHtml = path.join(SITE, `${rel}.html`);
  if (fs.existsSync(withHtml) && fs.statSync(withHtml).isFile()) return withHtml;
  return null;
}

test('Review Focus: all 6 HTML pages exist with shared chrome, valid internal links, and authentic Mohede 3.0.0 copy', () => {
  const verifyDownloads = fs.existsSync(path.join(SITE, 'downloads')) || process.env.MOHEDE_VERIFY_DOWNLOADS === '1';

  for (const file of ALL_PAGES) {
    const full = path.join(SITE, file);
    assert.ok(fs.existsSync(full), `missing HTML page site/${file}`);
    const html = fs.readFileSync(full, 'utf8');
    assert.match(html, /<html\s+lang="id"/, `${file} missing lang="id"`);
    assert.match(html, /href="\/?styles\.css"/, `${file} missing styles.css link`);
    assert.match(html, /href="\/?assets\/mohede-icon\.svg"/, `${file} missing favicon mohede-icon.svg`);
    assert.match(html, /src="\/?js\/site\.js"/, `${file} missing js/site.js module`);
    assert.match(html, /data-nav-toggle/, `${file} missing mobile nav toggle`);
    assert.match(html, /data-nav-drawer/, `${file} missing mobile nav drawer`);
    assert.doesNotMatch(html, /href="https:\/\/github\.com\/"/, `${file} still has placeholder GitHub URL`);
    assert.match(html, /https:\/\/github\.com\/serput03-art\/mohede/, `${file} missing real GitHub repo link`);

    if (PRIMARY_PAGES.includes(file)) {
      assert.match(html, /aria-current="page"/, `${file} missing aria-current="page"`);
    }

    // Audit every local href / src attribute
    const attrRe = /\b(?:href|src)="([^"]+)"/g;
    let m;
    while ((m = attrRe.exec(html)) !== null) {
      const target = m[1];
      if (/^(?:https?:|mailto:|tel:|data:|javascript:|#)/.test(target)) continue;
      if (target.includes('downloads/') && !verifyDownloads) continue;
      const resolved = resolveSiteTarget(target);
      assert.ok(resolved, `broken local link/asset "${target}" in site/${file}`);
    }
  }

  // Index benchmarks check
  const indexHtml = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8');
  assert.match(indexHtml, /16\.115 ms/);
  assert.match(indexHtml, /1\.048 B/);
  assert.match(indexHtml, /0xaf1f0c4d46b46380/);
  assert.match(indexHtml, /data-playground="mini"/);

  // Install commands & download links
  const installHtml = fs.readFileSync(path.join(SITE, 'install.html'), 'utf8');
  assert.match(installHtml, /\.\\pasang\.ps1 -TambahPath/);
  assert.match(installHtml, /sh pasang\.sh/);
  assert.match(installHtml, /downloads\/mohede-3\.0\.0-windows-x64\.zip/);
  assert.match(installHtml, /downloads\/mohede-3\.0\.0\.vsix/);
  assert.match(installHtml, /downloads\/Bahasa-Pemrograman-Mohede\.pdf/);

  // Learn docs: E001-E012, search, authentic syntax (no invented `lain {` / `lain maka`)
  const learnHtml = fs.readFileSync(path.join(SITE, 'learn.html'), 'utf8');
  assert.match(learnHtml, /data-doc-search/);
  for (let i = 1; i <= 12; i++) {
    const code = `E${String(i).padStart(3, '0')}`;
    assert.ok(learnHtml.includes(code), `site/learn.html missing diagnostic ${code}`);
  }
  assert.doesNotMatch(learnHtml, /\blain\s*(?:\{|maka)\b/, 'site/learn.html used non-existent keyword "lain" instead of "selainnya"');

  // Playground page check
  const pgHtml = fs.readFileSync(path.join(SITE, 'playground.html'), 'utf8');
  assert.match(pgHtml, /data-playground="full"/);
  assert.match(pgHtml, /src="\/?js\/playground\.js"/);

  // Community page check: all 7 self-hosted examples linked
  const commHtml = fs.readFileSync(path.join(SITE, 'community.html'), 'utf8');
  for (const ex of [
    '01_dasar.mhd', '09_gaya_kertas_anak.mhd', '11_lumbung.mhd',
    '19_layanan.mhd', '24_kernel_inti.mhd', '25_alokator_atomik.mhd', '26_ffi_c_driver.mhd',
  ]) {
    assert.ok(commHtml.includes(`examples/${ex}`), `site/community.html missing link to examples/${ex}`);
  }
});

test('firebase.json sets text/plain for .mhd examples and no-cache for clean-URL HTML routes', () => {
  const cfg = JSON.parse(fs.readFileSync(path.join(ROOT, 'firebase.json'), 'utf8'));
  const headers = cfg.hosting?.headers ?? [];
  const mhdRule = headers.find((h) => h.source === 'examples/*.mhd' && h.headers?.some((kv) => kv.key === 'Content-Type' && /text\/plain/i.test(kv.value)));
  assert.ok(mhdRule, 'firebase.json must serve examples/*.mhd as text/plain; charset=utf-8');
  const rootNoCache = headers.find((h) => h.source === '/' && h.headers?.some((kv) => kv.key === 'Cache-Control' && kv.value === 'no-cache'));
  assert.ok(rootNoCache, 'firebase.json must set Cache-Control: no-cache on clean-URL root "/"');
  const pagesNoCache = headers.find((h) => h.source === '/@(install|learn|playground|community)' && h.headers?.some((kv) => kv.key === 'Cache-Control' && kv.value === 'no-cache'));
  assert.ok(pagesNoCache, 'firebase.json must set Cache-Control: no-cache on clean-URL pages');
});


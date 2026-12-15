import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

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

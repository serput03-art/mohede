# Mohede Website, Documentation Portal & Firebase Hosting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and deploy the official multi-page Mohede v3.0.0 website, searchable documentation portal, and interactive client-side playground in `site/` onto a newly created Firebase Hosting project.

**Architecture:** Five zero-build static HTML5 pages (`index`, `install`, `learn`, `playground`, `community`, plus `404`) share a single editorial CSS design system (`site/styles.css`) and three focused ES modules (`mohede-engine.js`, `site.js`, `playground.js`). Official SVGs and curated v3.0.0 `.mhd` examples are self-hosted inside `site/` so zero links 404 regardless of GitHub branch state, while `site/downloads/` stays gitignored as deploy-only binary artifacts served directly by Firebase Hosting (`cleanUrls: true`).

**Architecture Diagram:**

```mermaid
graph TD
    subgraph "Static Portal (site/)"
        HTML["Pages: index, install, learn,<br/>playground, community, 404"]
        CSS["site/styles.css"]
        SITEJS["site/js/site.js<br/>(nav drawer, tabs, copy, docs search)"]
        PLAYJS["site/js/playground.js<br/>(presets, gutter, Ctrl+Enter, #kode=)"]
        ENG["site/js/mohede-engine.js<br/>(lexer, parser, evaluator, ABI inspector)"]
        ASSETS["site/assets/*.svg<br/>site/examples/*.mhd<br/>site/downloads/* (gitignored)"]
    end
    subgraph "Verification & Hosting"
        TESTS["tests/test_site_portal.mjs<br/>(node --test)"]
        FB["firebase.json + .firebaserc<br/>npx -y firebase-tools@latest"]
        CDN["Firebase Hosting CDN<br/>https://<project-id>.web.app"]
    end

    HTML --> CSS
    HTML --> SITEJS
    HTML --> PLAYJS
    PLAYJS --> ENG
    SITEJS --> ENG
    HTML --> ASSETS
    TESTS --> ENG
    TESTS --> PLAYJS
    TESTS --> HTML
    FB --> CDN
    HTML --> FB
```

**Tech Stack:** Static HTML5, CSS3, ES2022 JavaScript modules (zero bundler / zero `node_modules`), Node.js `v24.22.1` built-in test runner (`node --test`), Firebase CLI (`npx -y firebase-tools@latest` 15.40.0).

**Spec:** [2026-12-15-mohede-website-firebase-hosting-design.md](file:///d:/bahasa_baru/docs/superpowers/specs/2026-12-15-mohede-website-firebase-hosting-design.md)

## Global Constraints

- Static public root is `site/`; preserve `site/downloads/mohede-3.0.0-windows-x64.zip`, `site/downloads/mohede-3.0.0.vsix`, and `site/downloads/Bahasa-Pemrograman-Mohede.pdf` untouched on disk, and add `site/downloads/` to `.gitignore`.
- Zero external JS runtime dependencies or `node_modules` added to `d:\bahasa_baru` (Google Fonts `Playfair Display`, `DM Sans`, `DM Mono` loaded with system font fallbacks).
- Primary UI and documentation copy is 100% authentic Bahasa Indonesia matching `README.md`, `mohede/lexer.py` (never invent keywords like `lain` instead of `selainnya`), `pasang.ps1`, `pasang.sh`, and `docs/spesifikasi_mohede_v3_inti.md`.
- Every Firebase CLI command MUST use `npx -y firebase-tools@latest` (never bare `firebase`).
- Never deploy to the inaccessible `.firebaserc` project `studio-2189539436-7098`; create `mohede-lang` (fallback `mohede-lang-id` / `mohede-lang-3`) under `andryput03@gmail.com`.
- Do not modify Mohede compiler/extension internals (`mohede/`, `native_cli/`, `vscode-mohede/`); all existing repo tests (`python -m unittest discover -s tests -v`, `node --check vscode-mohede/extension.js`, `node --check vscode-mohede/languageData.js`) must remain 100% passing.

## Review Focus

- **Infinite loop in playground (`selama benar { buat x = 1 }`):** Must abort cleanly with a readable Indonesian step-limit error (`maxSteps = 50000`) instead of freezing the browser tab. (Pinned in Task 2)
- **Unbounded recursion in playground (`tugas f(n) { kembalikan f(n + 1) }`):** Must abort cleanly with a deterministic call-depth error (`maxCallDepth = 128`) instead of throwing an ugly JS `RangeError`. (Pinned in Task 2)
- **Malformed/corrupted `#kode=` URL share hash:** `decodeShareCode()` must return `null` cleanly instead of crashing page initialization. (Pinned in Task 2)
- **Division by zero inside vs. outside `coba`/`tangkap`:** Inside `coba { 10 / 0 } tangkap e { ... }` must enter the `tangkap` block; outside `coba` must return a structured error with line, column, and caret snippet. (Pinned in Task 2)
- **Broken internal links, stale placeholder GitHub URLs, or missing `E001`–`E012` / download references across the 6 multi-page HTML files:** Automated HTML audit test must catch missing targets, placeholder `https://github.com/"` links, and mismatched navigation across all pages. (Pinned in Task 4)

---

### Task 1: Git Hygiene, Official Assets, Self-Hosted Examples & Baseline Test Harness

**Files:**
- Modify: [`.gitignore`](file:///d:/bahasa_baru/.gitignore)
- Create: `site/assets/mohede-icon.svg`, `site/assets/mohede-logo.svg`, `site/assets/mohede-logo-dark.svg` (copied from `vscode-mohede/images/`)
- Create: `site/examples/01_dasar.mhd`, `site/examples/09_gaya_kertas_anak.mhd`, `site/examples/11_lumbung.mhd`, `site/examples/19_layanan.mhd`, `site/examples/24_kernel_inti.mhd`, `site/examples/25_alokator_atomik.mhd`, `site/examples/26_ffi_c_driver.mhd` (copied from `examples/`)
- Delete: [`site/app.js`](file:///d:/bahasa_baru/site/app.js) (superseded by modular `site/js/*.js`)
- Test: `tests/test_site_portal.mjs`

**Interfaces:**
- Consumes: `vscode-mohede/images/mohede-{icon,logo,logo-dark}.svg`, `examples/{01_dasar,09_gaya_kertas_anak,11_lumbung,19_layanan,24_kernel_inti,25_alokator_atomik,26_ffi_c_driver}.mhd`
- Produces: Static assets in `site/assets/` and `site/examples/`, gitignore entry `site/downloads/`, and baseline `tests/test_site_portal.mjs` suite runnable via `node --test tests/test_site_portal.mjs`.

- [ ] **Step 1: Write failing baseline asset & gitignore test in `tests/test_site_portal.mjs`**

```javascript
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
    '01_dasar.mhd', '09_gaya_kertas_anak.mhd', '11_lumbung.mhd',
    '19_layanan.mhd', '24_kernel_inti.mhd', '25_alokator_atomik.mhd', '26_ffi_c_driver.mhd',
  ]) {
    assert.ok(fs.existsSync(path.join(SITE, 'examples', ex)), `missing site/examples/${ex}`);
  }
  assert.equal(fs.existsSync(path.join(SITE, 'app.js')), false, 'legacy site/app.js should be removed');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/test_site_portal.mjs`
Expected: FAIL on `.gitignore` / missing `site/assets/` / `site/examples/`.

- [ ] **Step 3: Update `.gitignore`, copy SVG assets & 7 examples, and remove legacy `site/app.js`**

Append a `# Website deploy-only release downloads` block with `site/downloads/` to `.gitignore`. Copy the 3 SVGs from `vscode-mohede/images/` into `site/assets/` and the 7 `.mhd` files from `examples/` into `site/examples/`. Delete `site/app.js`. Verify all 3 files in `site/downloads/` remain untouched on disk.

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test tests/test_site_portal.mjs`
Expected: PASS (1 test passing).

- [ ] **Step 5: Commit Task 1**

```powershell
git add .gitignore docs/superpowers/specs/2026-12-15-mohede-website-firebase-hosting-design.md docs/superpowers/plans/2026-12-15-mohede-website-firebase-hosting.md site/assets site/examples tests/test_site_portal.mjs
git commit -m "chore(site): add portal assets, v3.0.0 examples, gitignore rule, and test harness"
```

---

### Task 2: Client-Side Mohede Playground Engine (`site/js/mohede-engine.js`)

**Files:**
- Create: `site/js/mohede-engine.js`
- Modify: `tests/test_site_portal.mjs`

**Interfaces:**
- Consumes: Standard ES2022 JS only (runs identically in browser and Node.js 24).
- Produces:
  - `export function runMohede(source: string, options?: { maxSteps?: number, maxCallDepth?: number }): { ok: boolean, output: string[], error: { message: string, line: number, col: number, snippet: string } | null, durationMs: number, mode: 'aplikasi' | 'inti', layoutReport: Array<{ name: string, size: number, align: number, packed: boolean, fields: Array<{ name: string, type: string, offset: number, size: number, bits?: number }> }> | null }`
  - `export function inspectIntiLayout(source: string): { structs: LayoutItem[], assertions: Array<{ expr: string, ok: boolean, message: string }>, errors: string[] }`
  - `export function encodeShareCode(source: string): string`
  - `export function decodeShareCode(hashOrCode: string): string | null`

- [ ] **Step 1: Add failing engine tests (including all 4 engine Review Focus cases) to `tests/test_site_portal.mjs`**

Add tests importing `{ runMohede, inspectIntiLayout, encodeShareCode, decodeShareCode }` from `../site/js/mohede-engine.js`:
1. `variables, interpolation, arithmetic, precedence, and ??`: verifies `buat`/`tetap`, optional type annotations `: teks`/`: angka`, `"Nilai ${nama}: ${2026 - 2002} (${nilai >= 80})"`, `2 ** 10`, `0x10`, `kosong ?? "cadangan"`.
2. `Gaya Kertas syntax parity`: runs core patterns from `examples/09_gaya_kertas_anak.mhd` (`nama adalah "Nia"`, `umur itu 10`, `jika umur lebih besar atau sama dengan 10 maka ... selain jika ... selainnya ... selesai`, 1-line `jika umur tidak sama dengan 5 maka tulis "ok"`, `ubah`/`tambah`/`kurangi`/`jadi`, `hitung i dari 1 sampai 4`, `hitung dari 3 sampai 1` with implicit `angka`, `hitung g dari 0 sampai 6 langkah 2`, `ulangi 2 kali ... selesai`, `untuk setiap b dari buah ... selesai`, `tugas sapaTeman ... selesai`, `jalankan sapaTeman`, `cocokkan bintang pola 9 maka "A" pola 5..8 maka "B" lainnya maka "C" selesai`).
3. `curly-brace functions, default args, lambdas, recursion, lists, maps, and loops`: verifies `tugas faktorial(n)`, default params `tugas sapa(n, s = "Halo")`, `(x) => x * 2`, `tugas(a, b) => a + b`, `selama` + `berhenti`/`lanjut`, `angka.push(40)`, `angka[-1]`, `panjang(angka)`, `tipe(angka)`, map property/bracket read+write.
4. `Review Focus — division by zero inside vs outside coba/tangkap`: verifies `coba { buat x = 10 / 0 } tangkap g { tulis "aman: ${g}" }` succeeds with `"aman: ..."`, while unguarded `tulis 10 / 0` returns `ok: false` with `error.line === 1` and `error.snippet` containing `^`.
5. `Review Focus — infinite loop & unbounded recursion guards`: verifies `selama benar { buat x = 1 }` with `{ maxSteps: 200 }` fails cleanly with `ok: false` and message matching `/langkah/i`; verifies `tugas f(n) { kembalikan f(n + 1) }\ntulis f(0)` fails cleanly with `ok: false` and message matching `/rekursi|kedalaman/i`.
6. `Review Focus — share code round-trip and malformed hash resilience`: verifies `decodeShareCode('#kode=' + encodeShareCode('tulis "Yaahowu! 🚀"')) === 'tulis "Yaahowu! 🚀"'`, and `decodeShareCode('#kode=!!!not-base64!!!') === null`, `decodeShareCode('') === null`.
7. `profil inti ABI layout inspector matches examples/24_kernel_inti.mhd`: verifies `inspectIntiLayout` on `KepalaMultiboot2` (`@padat`, 24B), `EntriGDT` (`@padat`, 8B), `GerbangIDT` (`@padat`, 16B, `geser(GerbangIDT, offset_atas) == 8`), `EntriHalaman` (bitfield 64-bit, 8B), `TabelHalaman` (`@sejajar(4096)`, `[EntriHalaman; 512]`, 4096B), all `pastikan_kompilasi` assertions pass, AND a false `pastikan_kompilasi(ukuran(EntriGDT) == 99, "salah")` fails cleanly (`ok: false`).

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/test_site_portal.mjs`
Expected: FAIL (`Cannot find module '../site/js/mohede-engine.js'`).

- [ ] **Step 3: Implement `site/js/mohede-engine.js`**

Implement clean modular sections inside `site/js/mohede-engine.js`:
- **UTF-8 safe Base64URL share codec** (`encodeShareCode`, `decodeShareCode`) using `TextEncoder`/`TextDecoder` (works identically in Browser and Node.js without `Buffer`).
- **Lexer** handling comments (`//`, `#`), strings (`"..."`, `'...'`) with escapes + `${...}` interpolation scanning, hex/bin/oct/decimal/float literals with `_` and type suffixes, multi-char operators (`**`, `??`, `..`, `=>`, `+%`, `-%`, `*%`, `<<`, `>>`, compound assigns), and Mohede keywords + Gaya Kertas multi-word phrases (`lebih besar atau sama dengan`, `lebih kecil atau sama dengan`, `lebih besar dari`, `lebih kecil dari`, `tidak sama dengan`, `sama dengan`).
- **Recursive-descent parser** handling both `{ ... }` blocks and Gaya Kertas `... selesai` blocks, optional `: Type` annotations, `buat`/`tetap`/`simpan`, `nama adalah ...`, `umur itu ...`, `ubah`/`tambah`/`kurangi`/`jadi`, `jika`/`selain jika`/`selainnya`, `selama`/`saat`, `ulangi N kali`, `hitung [var] dari a sampai b [langkah s]`, `untuk setiap v dari expr`, `tugas` + arrow lambdas, `jalankan`, `cocokkan`/`pola`/`lainnya` (expr & stmt), `coba`/`tangkap`, `kembalikan`/`berhenti`/`lanjut`, `tulis`/`cetak`/`ucapkan`/`bilang`, lists, maps, indexing (supporting negative indices), member/method calls.
- **Tree-walk evaluator** with lexical scoping, step counter (`maxSteps`), recursion depth guard (`maxCallDepth`), built-in helpers (`panjang`, `tipe`, `teks`, `bulat`, `pecahan`, `mutlak`, `rentang`), list/string methods, and Mohede-style error formatting (`Baris L, Kolom C` + source line + caret `^`).
- **`profil inti` ABI Layout Engine** (`inspectIntiLayout`) supporting scalar types (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`, `logika`, pointers `*T`), arrays `[T; N]`, nested structs, `@tataletak(c)`, `@padat`, `@sejajar(N)`, bitfield packing into backing integer storage units, and compile-time expression evaluation for `ukuran(T)`, `sejajar(T)`, `geser(T, field)`, and `pastikan_kompilasi(cond, msg?)`. When `runMohede` detects `struktur` or `pastikan_kompilasi` at top-level without imperative application entry, it automatically runs `inspectIntiLayout` and formats a clean `mode: 'inti'` layout report in `output`.

- [ ] **Step 4: Run tests to verify all engine tests pass**

Run: `node --check site/js/mohede-engine.js; node --test tests/test_site_portal.mjs`
Expected: PASS (all engine and baseline tests green).

- [ ] **Step 5: Commit Task 2**

```powershell
git add site/js/mohede-engine.js tests/test_site_portal.mjs
git commit -m "feat(site): add client-side Mohede playground engine and profil inti ABI inspector"
```

---

### Task 3: Design System (`site/styles.css`) & Interactive Controllers (`site/js/site.js`, `site/js/playground.js`)

**Files:**
- Modify: [`site/styles.css`](file:///d:/bahasa_baru/site/styles.css)
- Create: `site/js/site.js`
- Create: `site/js/playground.js`
- Modify: `tests/test_site_portal.mjs`

**Interfaces:**
- Consumes: `runMohede`, `encodeShareCode`, `decodeShareCode` from `./mohede-engine.js`.
- Produces:
  - `site/styles.css`: Responsive editorial design system (`--ink`, `--green`, `--mint`, `--yellow`, `--coral`, `--paper`, `--code-bg`), topbar + mobile drawer, multi-column footer, hero + dual-profile tabs, domain cards, benchmark bar chart, OS install tabs, docs two-column sticky sidebar + search bar + diagnostic table, full & compact split-pane playground IDE, 404 layout.
  - `site/js/site.js`: Auto-initializes on DOMContentLoaded (`initNavDrawer`, `initTabs`, `initCopyButtons`, `initDocSearch`, `initTryLinks`); also exports `initSiteUI()` cleanly without failing if imported in Node.
  - `site/js/playground.js`: Exports `PLAYGROUND_PRESETS` (array of 7 `{ id, title, tag, code }`) and `initPlayground(rootEl)` (line-number gutter sync, Tab 4-space indentation, `Ctrl+Enter`/`Cmd+Enter` execution, preset switching, `Pulihkan`, `Salin Tautan` with `#kode=`, `Bersihkan Output`, `#kode=` hash auto-load, and "Buka di Playground Penuh →" carry-over link).

- [ ] **Step 1: Add failing preset validation test to `tests/test_site_portal.mjs`**

Add a test importing `{ PLAYGROUND_PRESETS }` from `../site/js/playground.js` and `{ runMohede }` from `../site/js/mohede-engine.js`:
- Assert `PLAYGROUND_PRESETS.length >= 7`.
- Assert each preset has non-empty `id`, `title`, `tag`, `code`.
- Run `runMohede(preset.code)` on every preset and assert `res.ok === true` and `res.output.length > 0`, and that at least one preset produces `res.mode === 'inti'` with non-empty `res.layoutReport`.

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/test_site_portal.mjs`
Expected: FAIL (`Cannot find module '../site/js/playground.js'`).

- [ ] **Step 3: Implement `site/styles.css`, `site/js/site.js`, and `site/js/playground.js`**

- Write clean, well-structured, formatted `site/styles.css` (replacing the minified single-line legacy CSS) preserving Mohede's forest-green `#0b6b57`, paper `#fbfcfa`, mint `#e6f1ec`, yellow `#ffca3a`, subtle coral `#e06046` accents, `Playfair Display` + `DM Sans` + `DM Mono`, crisp keyboard focus rings, responsive grids down to `360px`, working `.nav-drawer`, and dark editor/terminal surfaces (`#12201c`).
- Implement `site/js/site.js` guarded for browser `typeof document !== 'undefined'` with accessible mobile menu drawer, tab groups (mouse + Left/Right arrow keys), clipboard copy buttons with 1.8s `"Tersalin ✓"` confirmation, live `/learn` search/filter with match count & empty-state hint, and automatic `/playground#kode=...` hydration for `[data-try-playground]` links.
- Implement `site/js/playground.js` with the 7 verified presets (`halo`, `gaya-kertas`, `fungsi-rekursi`, `daftar-peta`, `cocokkan`, `coba-tangkap`, `profil-inti-abi`) and full interactive IDE bindings.

- [ ] **Step 4: Run syntax checks & unit tests**

Run: `node --check site/js/site.js; node --check site/js/playground.js; node --test tests/test_site_portal.mjs`
Expected: PASS (all 7 presets execute cleanly in `mohede-engine.js` with `ok: true`).

- [ ] **Step 5: Commit Task 3**

```powershell
git add site/styles.css site/js/site.js site/js/playground.js tests/test_site_portal.mjs
git commit -m "feat(site): add editorial design system, shared UI behaviors, and playground controller"
```

---

### Task 4: Multi-Page Portal HTML (`index`, `install`, `learn`, `playground`, `community`, `404`)

**Files:**
- Modify: [`site/index.html`](file:///d:/bahasa_baru/site/index.html)
- Create: `site/install.html`, `site/learn.html`, `site/playground.html`, `site/community.html`, `site/404.html`
- Modify: `tests/test_site_portal.mjs`

**Interfaces:**
- Consumes: `styles.css`, `assets/mohede-icon.svg`, `assets/mohede-logo.svg`, `js/site.js`, `js/playground.js`, `examples/*.mhd`, `downloads/*`.
- Produces: Complete 6-page static portal served at clean URLs (`/`, `/install`, `/learn`, `/playground`, `/community`, and `404.html` fallback).

- [ ] **Step 1: Add failing HTML integrity, link-audit, and content tests (Review Focus #5) to `tests/test_site_portal.mjs`**

Add tests scanning all 6 HTML files (`index.html`, `install.html`, `learn.html`, `playground.html`, `community.html`, `404.html`):
1. Every page exists, declares `lang="id"`, links `/styles.css` (or `styles.css`), links favicon `assets/mohede-icon.svg`, loads `js/site.js`, and contains working mobile toggle (`data-nav-toggle`) + drawer (`data-nav-drawer`).
2. All 5 primary pages set `aria-current="page"` on their own nav link and link to the real GitHub repo `https://github.com/serput03-art/mohede` (assert NO placeholder `href="https://github.com/"`).
3. Every local `href` / `src` across all 6 HTML files resolves to a real file under `site/` (resolving Firebase `cleanUrls` like `/install` -> `site/install.html`, stripping `#hash`). Links into `downloads/` are verified whenever `site/downloads/` exists on disk OR `process.env.MOHEDE_VERIFY_DOWNLOADS === '1'`.
4. `site/learn.html` contains all 12 static diagnostic codes `E001` through `E012`, search input `data-doc-search`, and never uses non-existent keyword `lain {` or `lain maka` (must use `selainnya` / `selain jika`).
5. `site/index.html` includes the real `bench --sistem` numbers (`16.115 ms`, `1.048 B`, `0xaf1f0c4d46b46380`).
6. `site/install.html` includes exact real commands `.\pasang.ps1 -TambahPath` and `sh pasang.sh` and links to `downloads/mohede-3.0.0-windows-x64.zip`, `downloads/mohede-3.0.0.vsix`, and `downloads/Bahasa-Pemrograman-Mohede.pdf`.
7. `site/community.html` links all 7 self-hosted examples under `examples/*.mhd`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/test_site_portal.mjs`
Expected: FAIL (missing `install.html`, `learn.html`, `playground.html`, `community.html`, `404.html`, and old `index.html` lacks new structure).

- [ ] **Step 3: Author all 6 HTML pages**

Author each page cleanly per Design Doc §5.2–5.3:
- `site/index.html` — Hero + Dual-Profile interactive code tab card (`profil aplikasi` vs `profil inti`), Kenapa Mohede (3-col green band), Bangun dengan Mohede (4-domain grid), Performa Terukur v3.0.0 benchmark table + visual bars + purity badges, embedded Quick Playground widget (`data-playground="mini"`), closing Serikat Novan yellow CTA band, 4-column footer.
- `site/install.html` — Direct download cards (`mohede-3.0.0-windows-x64.zip`, `mohede-3.0.0.vsix`, `Bahasa-Pemrograman-Mohede.pdf`, plus honest Linux/macOS archive source build card), accessible OS install tabs (`Windows x64`, `Linux`, `macOS`, `Bangun dari Sumber`) with Copy buttons, verification terminal walkthrough (`mohede versi`, `jalan.kode versi`, `mohede run`, `mohede build`, `mohede check --profil inti`), VS Code setup & uninstall steps.
- `site/learn.html` — Two-column sticky TOC + live search bar (`data-doc-search`), sections `#mulai-cepat`, `#dasar`, `#fungsi-pola`, `#aplikasi`, `#inti` (exact scalar/compound ABI tables, `@` attributes, bitfields, `bahaya`, `tunda`, atomics, `rakitan`, FFI, `--aman`/`--cepat`/`--kecil`), and `#diagnostik` (`E001`–`E012`), with `Salin` and `Coba di Playground →` buttons on runnable snippets.
- `site/playground.html` — Full split-pane IDE (`data-playground="full"`), 7 presets selector, `Jalankan` (`Ctrl+Enter`), `Pulihkan`, `Salin Tautan`, `Bersihkan Output`, line-number gutter, output console, and honest CLI capability note.
- `site/community.html` — Serikat Novan mission, real GitHub links (`https://github.com/serput03-art/mohede`, Issues), 64-page PDF handbook, VS Code 3.0.0 `.vsix`, and curated gallery of all 7 self-hosted `.mhd` examples in `examples/` with view links & playground actions.
- `site/404.html` — Branded 404 fallback with helpful quick links.

- [ ] **Step 4: Run full site portal test suite (including download verification)**

Run: `$env:MOHEDE_VERIFY_DOWNLOADS="1"; node --test tests/test_site_portal.mjs`
Expected: PASS (every engine, preset, HTML, link, download, and content check passes).

- [ ] **Step 5: Commit Task 4**

```powershell
git add site/index.html site/install.html site/learn.html site/playground.html site/community.html site/404.html tests/test_site_portal.mjs
git commit -m "feat(site): build multi-page Mohede v3.0.0 website and documentation portal"
```

---

### Task 5: Firebase Project Creation, Hosting Configuration, Verification & Live Deployment

**Files:**
- Modify: [`firebase.json`](file:///d:/bahasa_baru/firebase.json)
- Modify: [`.firebaserc`](file:///d:/bahasa_baru/.firebaserc)

**Interfaces:**
- Consumes: Complete verified `site/` directory (including local `site/downloads/*`), Firebase CLI (`npx -y firebase-tools@latest`), authenticated account `andryput03@gmail.com`.
- Produces: Live Firebase Hosting site at `https://<project-id>.web.app` (where `<project-id>` is `mohede-lang` or fallback `mohede-lang-id` / `mohede-lang-3`) and committed `firebase.json` + `.firebaserc`.

- [ ] **Step 1: Update `firebase.json` per `firebase-hosting-basics` and Design Doc §5.5**

Write `firebase.json` with `"public": "site"`, `"cleanUrls": true`, `"trailingSlash": false`, standard ignore globs, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), `no-cache` for `**/*.html`, `max-age=3600` for static assets, and `max-age=86400` for `downloads/**`.

- [ ] **Step 2: Create the new Firebase project and bind `.firebaserc` via `npx -y firebase-tools@latest`**

Run:
```powershell
npx -y firebase-tools@latest projects:create mohede-lang --display-name "Mohede Lang"
```
(If `mohede-lang` is globally unavailable, retry with `mohede-lang-id`, then `mohede-lang-3`.)
Then run:
```powershell
npx -y firebase-tools@latest use <project-id>
npx -y firebase-tools@latest use
```
Expected: Active project outputs `<project-id>` (NOT `studio-2189539436-7098`), and `.firebaserc` reflects `<project-id>`.

- [ ] **Step 3: Local preview & visual browser verification**

Start local Firebase Hosting emulator (`npx -y firebase-tools@latest emulators:start --only hosting`) as a daemon (or fall back to a local clean-URL static server if emulator startup fails, reporting honestly). Inspect the live local pages in a real browser (`browser` subagent, desktop + mobile viewports):
- Verify `/` renders hero, dual-profile tabs, benchmark bars, and quick playground execution cleanly.
- Verify `/install` OS tabs switch and download links work.
- Verify `/learn` search filters `E001`–`E012` and "Coba di Playground →" transfers code into `/playground`.
- Verify `/playground` executes presets (including Gaya Kertas and `profil inti` ABI layout inspection) with zero console errors.
- Verify `/community` renders all 7 examples and mobile menu drawer opens/closes on narrow viewport.
Stop the local server/emulator after inspection.

- [ ] **Step 4: Run full repository & portal verification gate before deploying**

Run:
```powershell
$env:MOHEDE_VERIFY_DOWNLOADS="1"; node --test tests/test_site_portal.mjs
node --check vscode-mohede\extension.js
node --check vscode-mohede\languageData.js
python -m unittest discover -s tests -v
```
Expected: 100% PASS (`OK`, 0 failures).

- [ ] **Step 5: Deploy live to Firebase Hosting & verify live URLs**

Run:
```powershell
npx -y firebase-tools@latest deploy --only hosting
```
Verify the deployed live URL `https://<project-id>.web.app` responds with HTTP `200` on `/`, `/install`, `/learn`, `/playground`, `/community`, `/examples/24_kernel_inti.mhd`, and `HEAD /downloads/mohede-3.0.0-windows-x64.zip`, and HTTP `404` on `/tidak-ada-404`. Also run one live browser smoke check on `https://<project-id>.web.app`.

- [ ] **Step 6: Commit `firebase.json` and `.firebaserc`**

```powershell
git add firebase.json .firebaserc
git commit -m "chore(hosting): configure Firebase Hosting project and headers for Mohede portal"
```

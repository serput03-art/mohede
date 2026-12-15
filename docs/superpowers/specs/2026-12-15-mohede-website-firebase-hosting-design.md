# Design Doc: Official Mohede Website, Documentation Portal & Firebase Hosting Deployment

- **Date:** 2026-12-15
- **Project:** Mohede v3.0.0 (`d:\bahasa_baru`)
- **Status:** Ready for owner approval (builder-check completed)

---

## 1. Intent & Why

Mohede v3.0.0 is an Indonesian dual-profile programming language (`profil aplikasi` for fullstack/CLI/AI/data apps and `profil inti` for bare-metal freestanding OS development). Today, `d:\bahasa_baru\site\` holds only an untracked single-page starter with a 22-line regex evaluator, placeholder GitHub links, unwired mobile navigation, and an inaccessible Firebase project ID (`studio-2189539436-7098`) in `.firebaserc`.

The goal is to upgrade `site/` into a cohesive, trustworthy official website and documentation portal inspired by `rust-lang.org`—covering installation guides, searchable syntax & `profil inti` documentation, an interactive client-side playground, and community resources—and deploy it live on a newly created Firebase Hosting project.

---

## 2. Goals, Non-Goals, & Anti-Goals

### Goals
1. **Multi-page clean-URL portal in `site/`:** Dedicated pages for Home (`/`), Install (`/install`), Documentation (`/learn`), Playground (`/playground`), Community (`/community`), and a branded `404.html`.
2. **100% authentic Mohede v3.0.0 content:** Grounded directly in `README.md`, `pasang.ps1`, `pasang.sh`, `mohede/lexer.py`, `examples/*.mhd`, `docs/spesifikasi_mohede_v3_inti.md`, official SVG branding from `vscode-mohede/images/`, existing downloads in `site/downloads/`, and the real repository `https://github.com/serput03-art/mohede`.
3. **Real client-side Mohede Playground engine:** A modular ES-module lexer, recursive-descent parser, and tree-walk interpreter (`site/js/mohede-engine.js`) supporting both curly-brace and Gaya Kertas syntax, arithmetic/bitwise/logical operators, `${expr}` interpolation, control flow, loops, `tugas` recursion, `daftar`/`peta`, `cocokkan`, `coba`/`tangkap`, safety guards against infinite loops/recursion, shareable `#kode=` URLs, and a static `profil inti` ABI layout inspector for `struktur` / `@padat` / `@sejajar(N)` / `pastikan_kompilasi`.
4. **Accessible, responsive UX:** Working mobile navigation drawer, keyboard-accessible tabs, instant client-side docs search/filter, copy-to-clipboard code buttons, and "Coba di Playground →" deep links on runnable documentation snippets.
5. **Production Firebase Hosting setup & live deployment:** Create a new Firebase project (`mohede-lang`, falling back to `mohede-lang-id` if globally taken) under the authenticated account (`andryput03@gmail.com`), configure `.firebaserc` and `firebase.json` following the `firebase-basics` and `firebase-hosting-basics` skills, verify locally, and deploy straight to the live Hosting URL.
6. **Evidence-backed verification:** Node.js automated tests for the playground engine and site integrity, local visual verification in a real browser, live URL checks, and zero regression on existing Mohede repo tests.

### Non-Goals
- No backend compilation server, Cloud Functions, or Cloud Run (pure static Firebase Hosting only; native C++23 / bare-metal `.o` builds remain CLI-only and are documented honestly as such).
- No Node.js bundler, React/Astro/Vite toolchain, or `node_modules` added to `d:\bahasa_baru`.
- No English translation toggle (portal is primary Bahasa Indonesia matching Mohede's identity, with standard developer terms like Install/Playground/CLI where natural).
- No changes to the Mohede language engine (`mohede/`, `native_cli/`, `vscode-mohede/`).

### Anti-Goals
- **Invented syntax or broken links:** Never write non-existent keywords (e.g., `lain` instead of `selainnya`) or leave placeholder links (`https://github.com/`).
- **Brittle or unsafe playground:** Never rely on line-by-line regex hacking or allow `selama benar {}` to hang the browser tab.
- **Broken downloads or regressions:** Never delete or break `site/downloads/mohede-3.0.0-windows-x64.zip`, `mohede-3.0.0.vsix`, or `Bahasa-Pemrograman-Mohede.pdf`.
- **Stale Firebase target:** Never attempt to deploy to the inaccessible `studio-2189539436-7098`.

---

## 3. Constraints

- **Static root & Git hygiene:** `site/` is the Firebase Hosting public root. All website source files (`site/*.html`, `site/styles.css`, `site/assets/`, `site/examples/`, `site/js/`), `firebase.json`, `.firebaserc`, and `tests/test_site_portal.mjs` are tracked in git; `site/downloads/` (~3.9 MB of release binaries: `mohede-3.0.0-windows-x64.zip`, `mohede-3.0.0.vsix`, `Bahasa-Pemrograman-Mohede.pdf`) is added to `.gitignore` as deploy-only artifacts (preserved untouched on disk and uploaded by `firebase deploy --only hosting`, without bloating git history).
- **CI-safe tests:** `tests/test_site_portal.mjs` always verifies engine behavior, internal links, HTML structure, `site/assets/`, and `site/examples/`, and checks `site/downloads/` artifacts whenever `site/downloads/` is present locally (or when `MOHEDE_VERIFY_DOWNLOADS=1` is set before deploy).
- **Zero external JS runtime dependencies:** Vanilla HTML5, CSS3, and ES2022 modules. Google Fonts (`Playfair Display`, `DM Sans`, `DM Mono`) are loaded with system font fallbacks.
- **Firebase CLI convention:** Every Firebase CLI invocation uses `npx -y firebase-tools@latest` (never bare `firebase`).
- **Environment:** Windows PowerShell 5.1, Node.js `v24.22.1`, `firebase-tools 15.40.0`, authenticated as `andryput03@gmail.com`.
- **Repo health:** Existing tests (`python -m unittest discover -s tests -v`, `node --check vscode-mohede/extension.js`, `node --check vscode-mohede/languageData.js`) must remain 100% passing.

---

## 4. Approaches Considered

| Approach | Summary | Trade-offs | Decision |
|---|---|---|---|
| **1. Multi-page static portal in `site/` (Zero-build HTML/CSS/ES modules)** | 5 clean-URL static pages + `404.html`, shared CSS/JS modules, real JS Mohede interpreter, served directly by Firebase Hosting (`cleanUrls: true`). | Zero `node_modules` / zero build step; fast CDN caching; clean deep links (`/install`, `/learn`, `/playground`, `/community`); small header/footer HTML duplication across 5 files (verified by automated test). | **Chosen** |
| **2. Static Site Generator (Astro/Vite + Markdown)** | Node.js project compiling Markdown docs into `dist/`. | Shared layouts and Markdown authoring, but introduces `package.json`, `node_modules`, and a build pipeline into a zero-dependency repo. | Rejected |
| **3. Upgraded Single-Page App in `site/index.html`** | One HTML file with hash/client routing and Firebase rewrite catch-all. | Single file, no nav duplication, but weaker SEO/deep-linking and less faithful to `rust-lang.org`'s multi-page documentation portal. | Rejected |

---

## 5. Architecture & Detailed Design

### 5.1 File Layout (`site/` & Root Config)

```text
d:\bahasa_baru\
├── .firebaserc                      # Updated to new project ID (mohede-lang / fallback mohede-lang-id)
├── firebase.json                    # Static hosting config for site/, cleanUrls, security & cache headers
├── tests/
│   └── test_site_portal.mjs         # Node built-in test runner: engine unit tests + HTML/link/asset checks
└── site/
    ├── index.html                   # Home (/)
    ├── install.html                 # Installation guide (/install)
    ├── learn.html                   # Syntax, profil aplikasi, profil inti & E001-E012 docs (/learn)
    ├── playground.html              # Full interactive Mohede playground (/playground)
    ├── community.html               # Serikat Novan, GitHub, PDF handbook, VSIX, examples (/community)
    ├── 404.html                     # Branded 404 fallback
    ├── styles.css                   # Shared design system + responsive page layouts
    ├── assets/
    │   ├── mohede-icon.svg          # Copied from vscode-mohede/images/mohede-icon.svg (favicon & mark)
    │   ├── mohede-logo.svg          # Copied from vscode-mohede/images/mohede-logo.svg
    │   └── mohede-logo-dark.svg     # Copied from vscode-mohede/images/mohede-logo-dark.svg
    ├── examples/                    # Curated v3.0.0 .mhd examples hosted directly (zero 404s even while origin/main is v2.2.0)
    │   ├── 01_dasar.mhd
    │   ├── 09_gaya_kertas_anak.mhd
    │   ├── 11_lumbung.mhd
    │   ├── 19_layanan.mhd
    │   ├── 24_kernel_inti.mhd
    │   ├── 25_alokator_atomik.mhd
    │   └── 26_ffi_c_driver.mhd
    ├── js/
    │   ├── mohede-engine.js         # Client-side Mohede lexer, parser, evaluator & profil inti ABI inspector
    │   ├── site.js                  # Shared UI: mobile drawer, copy buttons, OS tabs, docs search, URL codec
    │   └── playground.js            # Interactive editor controller (presets, line numbers, Ctrl+Enter, share)
    └── downloads/                   # Existing binary/doc assets (untouched)
        ├── mohede-3.0.0-windows-x64.zip
        ├── mohede-3.0.0.vsix
        └── Bahasa-Pemrograman-Mohede.pdf
```

*(Note: The old `site/app.js` will be superseded by `site/js/mohede-engine.js`, `site/js/site.js`, and `site/js/playground.js`, and removed so no dead script remains deployed.)*

### 5.2 Visual Identity & Shared Chrome

- **Palette & Typography (elevating existing Mohede editorial identity with `rust-lang.org` rhythm):**
  - Primary green `#0b6b57` (hover `#084c40`), soft mint `#e6f1ec`, warm paper `#fbfcfa`, ink `#162321`, muted `#556660`, hairline `#bfd2c9`, signal yellow `#ffca3a`, subtle coral highlight `#e06046` (from official spiral icon), dark terminal/editor surface `#12201c`.
  - Headings: `Playfair Display`; UI/body: `DM Sans`; Code/CLI/kickers: `DM Mono`.
- **Sticky Topbar (all pages):**
  - Brand link (`/`) showing the official Mohede Spiral mark + `Mohede` + subtle `3.0.0` pill.
  - Navigation links: `Pasang` (`/install`), `Dokumentasi` (`/learn`), `Playground` (`/playground`), `Komunitas` (`/community`), plus external GitHub repository link (`https://github.com/serput03-art/mohede`). Current page marked with `aria-current="page"`.
  - Mobile menu toggle button (`aria-expanded`, `aria-controls`) toggling a clean slide-down nav drawer and closing on link click or `Escape`.
- **Multi-column Footer (all pages, `rust-lang.org`-style):**
  - Four compact columns: **Mulai** (`/install`, `/playground`, `downloads/Bahasa-Pemrograman-Mohede.pdf`), **Dokumentasi** (`/learn#dasar`, `/learn#aplikasi`, `/learn#inti`, `/learn#diagnostik`), **Komunitas** (`/community`, GitHub Repo, GitHub Issues), **Serikat Novan** (Mohede 3.0.0 · Bahasa Indonesia · Kembali ke atas).

### 5.3 Page Specifications

#### A. Home (`site/index.html` → `/`)
1. **Hero Band:** Eyebrow `BAHASA PEMROGRAMAN INDONESIA · v3.0.0`, display headline `Mohede`, tagline explaining the Tanö Niha origin (*mohede* = berbicara/bertutur) and dual-profile reach, primary button `Mulai Memasang` (`/install`), secondary button `Coba di Playground` (`/playground`). Right column: interactive Dual-Profile Preview Card with two tabs (`profil aplikasi` vs `profil inti`) showing real highlighted code + official Spiral mark.
2. **Kenapa Mohede? (Signature Green Band — 3 columns):**
   - `01` **Bahasa Indonesia Alami** (`buat`, `tugas`, `jika ... maka ... selesai`, `cocokkan`).
   - `02` **Cepat & Bare-Metal** (Native C++23 `-O3 -flto` + `profil inti` freestanding `0 libc`, `0 GC`, `0 SSE/XMM`).
   - `03` **Lengkap Tanpa `pip`** (Layanan HTTP, Tampilan, Lumbung LMB2, SQLite, Akal AI, LSP, Formatter, Test Runner dalam satu CLI `mohede` / `jalan.kode`).
3. **Bangun dengan Mohede (`rust-lang.org` Domains Grid — 4 cards):**
   - **CLI & Otomasi** (`mohede build --tanpa-python` → `.exe` mandiri)
   - **Web & Layanan** (`Layanan`, `Tampilan`, `klien { ... }` → ES2022 JS)
   - **Data, Lumbung & AI** (`Lumbung` LMB2 transaksi atomik, `BasisData` SQLite, `Akal`)
   - **Kernel & Sistem Operasi** (`--profil inti`, `@padat`, `@sejajar(4096)`, `bahaya`, `rakitan`, FFI C ABI)
4. **Performa Terukur v3.0.0 (Benchmark Band):**
   - Real measured data from `python mohede.py bench --sistem` (2.000.000 iterasi PTE bitfield + bump ring + FNV-1a):
     - Mohede v3 `profil inti` (`--cepat`): `16.115 ms` (`1.03×` vs C), `1.048 B` `.o`
     - C (`gcc -O3`): `15.644 ms` (`1.00×`), `2.218 B` `.o`
     - C++ (`g++ -O3`): `16.289 ms` (`1.04×`), `2.583 B` `.o`
     - Rust (`rustc -O`): `15.263 ms` (`0.98×`), `138.240 B` exe
   - Visual proportional bar chart + verified purity badges (`nm -u = 0`, `SSE/XMM = 0`, `RTTI/Exc = 0`, checksum `0xaf1f0c4d46b46380`).
5. **Quick Playground Band:** Compact live editor preloaded with a greeting/loop example using `mohede-engine.js`, with `Jalankan`, `Pulihkan`, and `Buka di Playground Penuh →` (carries current buffer via `/playground#kode=...`).
6. **Closing Accent Band (Yellow):** CTA to `/install`, `/learn`, and `/community`.

#### B. Install (`site/install.html` → `/install`)
- **Direct Download Cards:**
  - `Windows x64` → `downloads/mohede-3.0.0-windows-x64.zip` (ready, includes `mohede.exe`, `jalan.kode`, `pasang.ps1`)
  - `Ekstensi VS Code 3.0.0` → `downloads/mohede-3.0.0.vsix` (ready, syntax highlighting + LSP diagnostics `E001`–`E012`)
  - `Buku Panduan PDF` → `downloads/Bahasa-Pemrograman-Mohede.pdf` (64 pages)
  - Honest status card for Linux x64 / macOS arm64: *(Design call — verified `origin/main` on GitHub is still at v2.2.0)* instruct users to download the hosted v3.0.0 archive (`downloads/mohede-3.0.0-windows-x64.zip`, which already bundles `pasang.sh` and `native_cli/` C++23 source) and run `sh pasang.sh`, while also linking `https://github.com/serput03-art/mohede` for source tracking.
- **Interactive OS Install Tabs** (each with 1-click Copy):
  - **Windows (PowerShell):** `.\pasang.ps1 -TambahPath`, verify `mohede versi` & `jalan.kode versi`.
  - **Linux / macOS (`sh`):** extract the v3.0.0 archive, run `sh pasang.sh`, `export PATH="$HOME/.local/bin:$PATH"`, custom `PREFIX="$HOME/aplikasi" sh pasang.sh`.
  - **Dari Sumber (Source Build):** extract the v3.0.0 archive (or clone `https://github.com/serput03-art/mohede.git` on the v3.0.0 branch), run `.\pasang.ps1 -DariSumber -TambahPath` (Windows MinGW-w64 g++ C++23) or `sh pasang.sh` (Linux/macOS `c++`).
- **Langkah Pertama (First Program & Commands):** Run `halo.mhd`, compile native `.exe` (`mohede build`), check `profil inti` (`mohede check kernel.mhd --profil inti --dump-ir --laporan-stack`), and clean uninstall instructions.

#### C. Documentation (`site/learn.html` → `/learn`)
- **Layout:** Sticky sidebar TOC on desktop (collapsible summary on mobile) + instant client-side search input filtering sections and the `E001`–`E012` diagnostic table.
- **Sections (all examples verified against `mohede/lexer.py` and `docs/spesifikasi_mohede_v3_inti.md`):**
  1. `#mulai-cepat` — Program Pertama & Referensi Perintah CLI (`run`, `build`, `check`, `uji`, `rapikan`, `bersih`, `bench`, `rekam`/`putar`, `lsp`).
  2. `#dasar` — Sintaks Dasar & Gaya Kertas (`buat`/`tetap`, `nama adalah ...`, tipe, `${...}`, operator aritmetika/logika/bitwise/`??`, `jika`/`selain jika`/`selainnya`/`maka`/`selesai`, `selama`, `ulangi N kali`, `hitung i dari 1 sampai 5`, `untuk setiap b dari buah`).
  3. `#fungsi-pola` — `tugas`, parameter bawaan, lambda `=>`, `cocokkan`/`pola`/`lainnya` (termasuk rentang `5..8`), `coba`/`tangkap`, `kelas`/`warisi`, `daftar`, dan `peta`.
  4. `#aplikasi` — Ekosistem `profil aplikasi` (`Lumbung` + transaksi LMB2, `Layanan` HTTP + `Tampilan` + `klien`, `paralelPeta`, kontrak `syarat`/`jamin`, `Akal`).
  5. `#inti` — Fondasi OS `profil inti` (tabel tipe eksak `u8..u64`, `i8..i64`, `usize`, `isize`, `f32`, `f64`, `tak_kembali`, `*volatil T`, `&[T]`, `Opsi<T>`, `Hasil<T,E>`; atribut `@tataletak(c)`, `@padat`, `@sejajar(N)`, `@milik`, `@masuk`, `@panik`, `@bagian`; bitfield; `bahaya`; `tunda` LIFO; atomik `santai`/`ambil`/`lepas`/`ambil_lepas`/`urut`; `rakitan`; FFI `eksternal "C"`/`ekspor`; mode `--aman`/`--cepat`/`--kecil`).
  6. `#diagnostik` — Tabel Lengkap Diagnostik Statis `E001`–`E012` dengan kategori dan contoh pelanggaran.
- Runnable code blocks include both `Salin` and `Coba di Playground →` buttons.

#### D. Playground (`site/playground.html` → `/playground`)
- **Controls:**
  - Preset dropdown (7 curated examples):
    1. `Halo & Interpolasi` (default)
    2. `Gaya Kertas Ramah Anak` (`nama adalah ...`, `jika ... maka ... selesai`, `hitung i dari 1 sampai 4`, `cocokkan ... selesai`)
    3. `Fungsi, Lambda & Rekursi` (`tugas faktorial(n)`, default params, `(x) => x * 2`)
    4. `Daftar, Peta & Perulangan` (`untuk setiap b dari buah`, `selama`, `ulangi`, indeks negatif `angka[-1]`)
    5. `Pencocokan Pola (cocokkan)` (exact patterns, range `5..8`, `lainnya`)
    6. `Coba & Tangkap Galat` (`coba { 10 / 0 } tangkap pesan { ... }`)
    7. `Profil Inti: Inspeksi Tata Letak ABI` (`@padat struktur KepalaMultiboot2`, `struktur EntriHalaman` bitfield 64-bit, `@sejajar(4096) struktur TabelHalaman`, `pastikan_kompilasi(ukuran(...))`)
  - Action buttons: `Jalankan` (`Ctrl+Enter`), `Pulihkan`, `Salin Tautan` (encodes buffer to `#kode=...` URL hash and copies full URL), `Bersihkan Output`.
- **Workspace:** Split-pane editor with synchronized line-number gutter, Tab-to-4-spaces, status pill (`siap` / `selesai` / `galat`), execution time badge, and structured output panel (stdout, error caret `^` with line/column, or ABI layout verification table when running `profil inti` declarations).
- **Honest Capability Callout:** Clearly notes what runs locally in-browser vs. what requires the CLI (`mohede build`, `Layanan`, `Lumbung`, `Akal`, bare-metal `.o`/`.bin`).

#### E. Community (`site/community.html` → `/community`)
- Serikat Novan mission & ways to contribute (bug reports, examples, docs, compiler).
- Direct real links to `https://github.com/serput03-art/mohede` (Repository & Issues — avoiding `/blob/main/...` links that would 404 while `origin/main` is still on v2.2.0).
- Official resources: 64-page PDF handbook (`downloads/Bahasa-Pemrograman-Mohede.pdf`), VS Code 3.0.0 `.vsix` (`downloads/mohede-3.0.0.vsix`), and curated gallery of 7 verified v3.0.0 examples hosted directly under `site/examples/` (`01_dasar.mhd`, `09_gaya_kertas_anak.mhd`, `11_lumbung.mhd`, `19_layanan.mhd`, `24_kernel_inti.mhd`, `25_alokator_atomik.mhd`, `26_ffi_c_driver.mhd`) with direct file view links and "Coba di Playground →" actions where runnable. *(Design call: self-hosting these 7 small `.mhd` text files in `site/examples/` guarantees zero 404 links on day 1 regardless of when `feat/mohede-v3-os-foundation` merges to `origin/main`.)*

#### F. `site/404.html`
- Matches the portal chrome and styling, clearly explaining the page was not found in Indonesian with direct links to `/`, `/install`, `/learn`, and `/playground`.

### 5.4 Client-Side Mohede Engine (`site/js/mohede-engine.js`)

- **Exports:** `runMohede(source, options?)`, `inspectIntiLayout(source)`, `encodeShareCode(source)`, `decodeShareCode(hash)`.
- **Language Support (`profil aplikasi` subset):**
  - Comments: `// ...`, `# ...`
  - Literals: decimal/float/hex `0x`/bin `0b`/oct `0o` (with `_` separators and optional numeric suffixes), `"..."`/`'...'` strings with escapes & `${expr}` interpolation, `benar`/`salah`/`true`/`false`, `kosong`/`null`, lists `[...]`, objects `{ k: v }`.
  - Variables & Gaya Kertas bindings: `buat`, `tetap`, `simpan`, optional type annotations (`: teks`, `: bulat`, etc. parsed & accepted), `nama adalah expr`, `umur itu expr`, `ubah x jadi expr`, `tambah x dengan expr`, `kurangi x dengan expr`, `x jadi expr`.
  - Operators: `??`, `atau`/`||`, `dan`/`&&`, `bukan`/`!`, `|`, `^`, `&`, `==`, `!=`, `<`, `<=`, `>`, `>=`, Gaya Kertas comparisons (`sama dengan`, `tidak sama dengan`, `lebih besar dari`, `lebih kecil dari`, `lebih besar atau sama dengan`, `lebih kecil atau sama dengan`), `<<`, `>>`, `+`, `-`, `*`, `/`, `%`, `**`, `+%`, `-%`, `*%`, `dalam`/`dari`/`in`, compound assigns (`+=`, `-=`, `*=`, `/=`, `%=`).
  - Control flow (both `{ ... }` and Gaya Kertas `maka ... selesai` + single-line `jika cond maka stmt`): `jika` / `selain jika` / `selainnya`, `selama` / `saat`, `ulangi N kali`, `hitung [var] dari a sampai b [langkah s]` (default loop variable `angka` when omitted, matching `09_gaya_kertas_anak.mhd`!), `untuk setiap x dari expr` (also `untuk x dalam expr`), `cocokkan expr` (`pola v`, `pola a..b`, `lainnya` as both expression and statement), `coba` / `tangkap err`, `berhenti`, `lanjut`, `kembalikan`.
  - Functions: `tugas nama(a, b = 1) { ... }`, `tugas nama ... selesai`, `tugas nama(x) => expr`, `(x) => expr`, `jalankan nama`.
  - Output & built-ins: `tulis`, `cetak`, `ucapkan`, `bilang` (statement form `tulis a, b` and call form `cetak(a, b)`), `panjang(x)`, `tipe(x)`, `teks(x)`, `bulat(x)`, `pecahan(x)`, `mutlak(x)`, `rentang(a, b)`, list methods (`.push`/`.tambah`, `.pop`, `.gabung`, `.balik`), string methods (`.hurufBesar`, `.hurufKecil`, `.potong`, `.pisah`, `.ganti`).
  - **Safety Guards:** `maxSteps = 50000` (throws readable Indonesian error `"Batas langkah eksekusi (50.000) terlampaui — periksa perulangan tak berujung"`), `maxCallDepth = 128`, division-by-zero throws catchable error for `coba`/`tangkap`.
- **Static `profil inti` ABI Inspector (`inspectIntiLayout`):**
  - When a program declares `struktur` (with `@tataletak(c)`, `@padat`, `@sejajar(N)`, fields, fixed arrays `[T; N]`, or bitfields `nama: u64 : N`) and/or `pastikan_kompilasi(...)` using `ukuran(T)`, `sejajar(T)`, `geser(T, field)`, computes exact x86-64 sizes, alignments, and field offsets (matching `mohede/ir.py`'s ABI rules!) and evaluates every `pastikan_kompilasi(...)` assertion, printing a clean structured layout report in the playground console.

### 5.5 Firebase Hosting Setup & Deployment

1. **Create Firebase project** (via `firebase-basics`):
   - Run `npx -y firebase-tools@latest projects:create mohede-lang --display-name "Mohede Lang"`.
   - If `mohede-lang` is already taken globally, retry with `mohede-lang-id` (and if needed, `mohede-lang-3`).
2. **Bind active project:**
   - Run `npx -y firebase-tools@latest use <project-id>` so `.firebaserc` points cleanly to the new project.
3. **Configure `firebase.json`** (via `firebase-hosting-basics`):
   ```json
   {
     "hosting": {
       "public": "site",
       "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
       "cleanUrls": true,
       "trailingSlash": false,
       "headers": [
         {
           "source": "**",
           "headers": [
             { "key": "X-Content-Type-Options", "value": "nosniff" },
             { "key": "X-Frame-Options", "value": "SAMEORIGIN" },
             { "key": "Referrer-Policy", "value": "strict-origin-when-cross-origin" }
           ]
         },
         {
           "source": "**/*.html",
           "headers": [
             { "key": "Cache-Control", "value": "no-cache" }
           ]
         },
         {
           "source": "**/*.@(js|css|svg|png|woff2)",
           "headers": [
             { "key": "Cache-Control", "value": "public, max-age=3600" }
           ]
         },
         {
           "source": "downloads/**",
           "headers": [
             { "key": "Cache-Control", "value": "public, max-age=86400" }
           ]
         }
       ]
     }
   }
   ```
4. **Local verification & Live deployment:**
   - Run `node --test tests/test_site_portal.mjs`.
   - Start local preview via `npx -y firebase-tools@latest emulators:start --only hosting` (if the Hosting emulator runs without requiring extra Java/runtime setup; otherwise verify cleanly via local static server on `site/` and report honestly) and perform browser visual/interaction verification on desktop and mobile viewports.
   - Deploy live via `npx -y firebase-tools@latest deploy --only hosting`.
   - Verify live endpoints on `https://<project-id>.web.app` (`/`, `/install`, `/learn`, `/playground`, `/community`, `/404-check`, and `HEAD /downloads/mohede-3.0.0-windows-x64.zip`).

---

## 6. What's Left to the Builder

- Exact CSS spacing, responsive breakpoints, syntax highlighting CSS classes, and subtle hover transitions.
- Exact Indonesian copy polish for descriptions, callouts, and empty states.
- Exact unit test matrix inside `tests/test_site_portal.mjs` (must cover all language features listed in §5.4, `profil inti` ABI calculations matching `examples/24_kernel_inti.mhd`, URL hash round-trip, and broken-link/asset checks across all 6 HTML files).
- Exact fallback Project ID suffix if both `mohede-lang` and `mohede-lang-id` happen to be globally taken.

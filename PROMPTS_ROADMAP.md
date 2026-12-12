# Roadmap Prompt Pengembangan NusaScript (v3.1 → v4.0)

Dokumen ini berisi prompt teknis lengkap dan siap pakai untuk mengembangkan bahasa pemrograman **NusaScript** (`D:\bahasa_baru`) dari v3.0 menuju v4.0 — dirancang khusus agar pembuatan website sinematik, animatif, dan fullstack sekelas `https://monument.tv/` dapat ditulis **100% dalam `.ns`** dengan ringkas, ekspresif, dan tanpa boilerplate JavaScript mentah.

---

## Prompt v3.1 — Fondasi Web Modern & Media

```markdown
Kamu adalah engineer inti bahasa pemrograman NusaScript di repositori `D:\bahasa_baru`.
Baca terlebih dahulu `nusascript/lexer.py`, `nusascript/parser.py`, `nusascript/stdlib_web.py`, `nusascript/stdlib_server.py`, dan `tests/test_v2.py` / `tests/test_v3.py`.

Implementasikan rilis **NusaScript v3.1 (Modern Web & Media Foundation)** dengan pendekatan TDD (tulis unit test gagal dulu, lalu implementasi minimal hingga seluruh suite lulus):

1. **Multi-line String & Raw String (`lexer.py`, `parser.py`)**:
   - Dukung string multi-baris menggunakan triple-quote `"""..."""` dan `'''...'''` (tetap mendukung interpolasi `${...}`).
   - Dukung raw string `r"..."`, `r'...'`, `r"""..."""`, dan `r'''...'''` yang mengabaikan escape sequence (`\n`, `\"`) dan tidak menjalankan interpolasi `${...}` agar blok CSS/SVG/regex dapat ditulis alami.
   - Pertahankan error string sebaris untuk `"..."` / `'...'` biasa agar kompatibel 100% dengan suite v1–v3.

2. **Streaming Media HTTP 206, Kompresi Gzip & Port Eksklusif Windows (`stdlib_server.py`)**:
   - Tambahkan dukungan header `Accept-Ranges: bytes` dan `Range: bytes=start-end` (`206 Partial Content`, `Content-Range`) pada `_try_static` agar pemutaran/looping `<video>` `.mp4`/`.webm` berjalan mulus di semua browser.
   - Tambahkan `ETag`, `Cache-Control`, serta kompresi `gzip` otomatis untuk respons teks/HTML/CSS/JS/JSON/SVG saat klien mengirim `Accept-Encoding: gzip`.
   - Di Windows (`sys.platform.startswith("win")`), cegah dua proses mengikat port yang sama dengan mengatur `allow_reuse_address = False` pada `ThreadingHTTPServer`.

3. **Komponen Media & SVG Inline (`stdlib_web.py`)**:
   - Tambahkan `Tampilan.video(src, opsi?)` (mendukung `putarOtomatis`/`autoplay`, `ulang`/`loop`, `bisu`/`muted`, `playsinline`, `kontrol`/`controls`, `poster`, `kelas`, `gaya`).
   - Tambahkan `Tampilan.svgInline(jalur)` untuk memuat file `.svg` relatif terhadap skrip aktif secara aman (anti path-traversal) agar bisa diwarnai lewat `currentColor` dan variabel CSS.
   - Pastikan seluruh builder `Tampilan` menerima `isi` bertipe string maupun `daftar` (`list`) elemen anak.

Verifikasi: jalankan `python -m unittest discover -s tests -v` dan pastikan 100% lulus tanpa regresi.
```

---

## Prompt v3.2 — Motion Choreography & Hot-Reload DX

```markdown
Kamu adalah engineer inti bahasa pemrograman NusaScript di repositori `D:\bahasa_baru`.
Baca terlebih dahulu `nusa.py`, `nusascript/stdlib_web.py`, dan `nusascript/stdlib_server.py`.

Implementasikan rilis **NusaScript v3.2 (Scroll Choreography & Hot-Reload DX)** agar developer dapat membuat website interaktif sinematik sekelas https://monument.tv/ tanpa menulis boilerplate JS berulang:

1. **Mode Dev dengan Hot Reload (`nusa.py`, `stdlib_server.py`)**:
   - Tambahkan subperintah CLI `python nusa.py dev <file.ns> [--port 8000]`.
   - Pantau perubahan file `.ns` (dan direktori statis/aset terkait) secara berkala; saat ada perubahan, muat ulang definisi route/aplikasi otomatis (atau restart bersih) dengan menangkap error sintaks tanpa mematikan dev server.
   - Sediakan endpoint SSE internal `/___nusa_reload` dan injeksikan skrip listener otomatis ke respons HTML saat mode dev aktif agar browser me-refresh halaman secara instan setiap kali file disimpan.

2. **Panggung Gulir Menempel & Smooth Inertia Scroll (`stdlib_web.py`)**:
   - Tambahkan `Tampilan.panggungGulir(id, isi, opsi?)` (*Sticky-Root Scroll Timeline*):
     - Membungkus konten dalam track tinggi (`tinggi: "260vh"` default) dengan panggung `position: sticky; top: 0; min-height: 100vh`.
     - Menyuntikkan runtime ringan berbasis `requestAnimationFrame` + `scroll` yang memperbarui CSS custom properties `--p` (`0..1`), `--p-inv` (`1..0`), `--x1`, `--x2`, serta `--y1..--y5` secara halus untuk menggerakkan `clip-path` poligon bergerigi, parallax multi-layer, dan animasi berbasis gulir.
   - Tambahkan opsi `gulirHalus: benar` pada `Tampilan.halaman(...)` yang mengaktifkan *smooth inertia wheel scrolling* ala Lenis (otomatis nonaktif pada `prefers-reduced-motion: reduce` dan perangkat sentuh).

3. **Runtime Interaktivitas Deklaratif Tanpa JS Manual (`stdlib_web.py`)**:
   - Perluas `_RUNTIME_JS` dengan atribut deklaratif:
     - `data-nusa-toggle="#selector"` -> toggle kelas `is-open` + `aria-hidden` (menu overlay, drawer, modal).
     - `data-nusa-hover-aktif="namaGrup"` -> mengaktifkan kelas `is-active` pada item yang di-hover/klik dalam satu grup (ideal untuk swap potret tim & akordeon 3-pita).
     - `data-nusa-tab="namaGrup"` + `data-nusa-panel="nilai"` -> pergantian tab/filter kategori tanpa JS manual.
     - `data-nusa-muat="/endpoint"` + `data-nusa-target="#selector"` -> mengambil HTML/JSON parsial dari `Layanan` dan menyisipkannya ke elemen target (pola HTMX).

Verifikasi: tambahkan unit test lengkap untuk SSE/dev reload, `panggungGulir`, `gulirHalus`, dan atribut deklaratif, lalu jalankan seluruh suite `python -m unittest discover -s tests -v`.
```

---

## Prompt v3.3 — Design System, CSS-in-Nusa & Ergonomi Bahasa

```markdown
Kamu adalah engineer inti bahasa pemrograman NusaScript di repositori `D:\bahasa_baru`.
Baca `nusascript/lexer.py`, `nusascript/ast_nodes.py`, `nusascript/parser.py`, `nusascript/interpreter.py`, `nusascript/transpiler.py`, dan `nusascript/stdlib_web.py`.

Implementasikan rilis **NusaScript v3.3 (Design System & Modern Syntax Ergonomics)** secara TDD:

1. **Operator Ternary & Spread di Inti Bahasa (`lexer.py`, `ast_nodes.py`, `parser.py`, `interpreter.py`, `transpiler.py`)**:
   - Tambahkan token `?` (`QUESTION`) dan `...` (`SPREAD`).
   - Dukung ekspresi ternary `kondisi ? nilaiBenar : nilaiSalah` (asosiatif kanan, presedensi tepat di atas assignment dan di bawah `||`).
   - Dukung spread pada list literal `[1, ...daftarLain, 5]` dan map literal `{ ...gayaDasar, warna: "#f85e34" }`.
   - Tambahkan juga dukungan keduanya pada `transpiler.py` (atau fallback yang konsisten) agar tidak merusak paritas native.

2. **CSS-in-Nusa & Skala Tipografi Fluid (`stdlib_web.py`)**:
   - Tambahkan `Tampilan.fluid(minRem, maxRem, lebarIdeal?)` -> menghasilkan ekspresi CSS `clamp(...)` yang presisi untuk tipografi editorial responsif.
   - Tambahkan `Tampilan.gayaPeta(petaAturan)` / `Tampilan.cssMap(petaAturan)`: mengubah map bersarang NusaScript menjadi CSS valid, otomatis mengonversi kunci `camelCase` (`fontSize`, `backgroundColor`) ke `kebab-case` (`font-size`, `background-color`), serta mendukung nested selector (`&:hover`, `@media ...`).

3. **Komponen Editorial Kelas Produksi di `Tampilan` (`stdlib_web.py`)**:
   - `Tampilan.gridVektor(id, opsi?)` -> elemen `<canvas>` lengkap dengan engine animasi garis vektor bergelombang yang reaktif terhadap posisi mouse.
   - `Tampilan.kursorKustom(opsi?)` -> kursor melayang oktagonal/bulat berbasis lerp yang bermorfosis otomatis (`PLAY`, panah, link) sesuai atribut `data-kursor`.
   - `Tampilan.akordeonPita(daftarPita, opsi?)` -> komponen akordeon pita horizontal *color-blocking* siap pakai (dengan judul ringkas, judul penuh saat terbuka, deskripsi, tombol CTA, dan warna per pita).
   - `Tampilan.potongOrganik(id, bentuk?)` -> generator definisi `<svg>` tersembunyi berisi `<clipPath clipPathUnits="objectBoundingBox">` bergaya potongan tangan organik.

Verifikasi: pastikan seluruh unit test lama & baru lulus via `python -m unittest discover -s tests -v`.
```

---

## Prompt v4.0 — Fullstack Reactive (Transpiler `.ns` → JS & Komponen `tampilan`)

```markdown
Kamu adalah arsitek bahasa pemrograman NusaScript di repositori `D:\bahasa_baru`.
Baca `nusascript/lexer.py`, `nusascript/ast_nodes.py`, `nusascript/parser.py`, `nusascript/interpreter.py`, `nusascript/transpiler.py`, dan `nusascript/stdlib_web.py`.

Implementasikan rilis besar **NusaScript v4.0 (Fullstack Reactive: Transpiler `.ns` → JavaScript & Komponen Deklaratif `tampilan`)** secara TDD:

1. **Transpiler AST NusaScript → ES2022 JavaScript (`nusascript/transpiler_js.py`)**:
   - Buat modul `transpile_js(node)` yang mengompilasi AST NusaScript menjadi kode JavaScript ES2022 yang bersih, terisolasi (IIFE), dan siap jalan di browser:
     - Mendukung `buat` (`let`), `tetap` (`const`), `tugas` (`function`), lambda panah, `jika`/`selain jika`/`selainnya`, ternary `? :`, `selama`, `ulangi N kali`, `untuk setiap item dari daftar`, `coba`/`tangkap`, list/map + spread, interpolasi string `${...}`, operator logika/perbandingan/update.
     - Sertakan *reactive signal micro-runtime* (~35 baris JS) sehingga kode browser dalam `.ns` dapat memakai primitif Bahasa Indonesia:
       - `status(nilaiAwal)` -> sinyal reaktif (`.ambil()`, `.atur(nilai)`, `.ubah(fn)`, `.pantau(fn)`)
       - `efek(fn)` -> efek reaktif otomatis
       - `pilih(selector)` / `pilihSemua(selector)` -> DOM query
       - `dengar(el, event, handler)` -> event listener aman
       - `ambilJSON(url, opsi?)` -> wrapper `fetch` + `.json()`
       - `cetak(...)` -> `console.log(...)`, `panjang(x)` -> `.length`.

2. **Blok `klien { ... }` di Bahasa NusaScript (`lexer.py`, `ast_nodes.py`, `parser.py`, `interpreter.py`)**:
   - Tambahkan kata kunci `klien` (`CLIENT`).
   - Ekspresi `klien { ... }` mengompilasi badan blok AST-nya melalui `transpiler_js.py` dan menghasilkan string JavaScript siap pakai yang bisa langsung diberikan ke `Tampilan.halaman(..., { skrip: klien { ... } })` atau `Tampilan.skripKustom(klien { ... })` — sehingga developer menulis logika browser 100% dalam sintaks NusaScript tanpa menyentuh JS mentah.

3. **Deklarasi Komponen UI Deklaratif `tampilan Nama(params) { ... }` (`lexer.py`, `ast_nodes.py`, `parser.py`, `interpreter.py`)**:
   - Tambahkan kata kunci `tampilan` (`VIEW`, case-sensitive sehingga modul `Tampilan` tetap tidak bentrok).
   - Deklarasi `tampilan Kartu(judul, warna = "#f85e34") { ... }` berperilaku seperti fungsi komponen UI: setiap pernyataan ekspresi yang menghasilkan string/list HTML di dalam tubuhnya otomatis dikumpulkan dan digabungkan sebagai nilai kembalian HTML (kecuali ada `kembalikan` eksplisit).

4. **Versi & Dokumentasi + Contoh Fullstack**:
   - Perbarui `__version__ = "4.0.0"` di `nusascript/__init__.py` (pertahankan kompatibilitas penuh dengan seluruh tes v1, v2, v3, termasuk pengujian ekstensi VS Code).
   - Tulis suite uji menyeluruh (`tests/test_v4.py`) yang mengeksekusi hasil transpiler JS secara nyata menggunakan `node` (jika tersedia) sekaligus memverifikasi sintaks `klien { ... }` dan `tampilan ... { ... }`.
   - Mutakhirkan website contoh untuk mendemonstrasikan fitur v3.1–v4.0 secara menyeluruh dan verifikasi di browser tanpa error.
```

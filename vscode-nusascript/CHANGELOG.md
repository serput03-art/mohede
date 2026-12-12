# Changelog — Ekstensi VS Code NusaScript

Semua perubahan penting pada ekstensi resmi **NusaScript for VS Code** dicatat di sini.

## [4.0.0] — 2026-12-11
### Ditambahkan — NusaScript v4.0.0 (Reaktivitas Klien & Komponen UI Deklaratif)
- **Komponen UI Deklaratif (`tampilan Nama(parameter...) { ... }`)**:
  - Mendefinisikan blok tampilan HTML reusable yang otomatis mengumpulkan dan menggabungkan setiap ekspresi string HTML di dalamnya tanpa operator `+` berulang atau `kembalikan` manual.
  - Terdeteksi otomatis oleh **IntelliSense**, **Hover**, **Signature Help**, dan **Syntax Highlighting** sebagai simbol lokal yang dapat dipanggil.
- **Blok Skrip Browser Reaktif (`klien { ... }`) → Transpiler AST ke ES2022 JavaScript (`transpiler_js.py`)**:
  - Tulis logika interaksi browser 100% dalam sintaks Bahasa Indonesia NusaScript (0 baris JavaScript mentah), lalu kompilasi otomatis ke IIFE ES2022 terisolasi.
  - Micro-runtime reaktif & DOM bawaan lengkap dengan auto-complete, hover, dan signature help: `status(awal)` (`.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `efek(fn)`, `pilih(sel)`, `pilihSemua(sel)`, `dengar(target, event, fn, opsi?)`, `ambilJSON(url, opsiAtauCb?, cb?)`, dan `waktuZona(zonaIANA, lokal?)`.
  - Inferensi tipe otomatis `SignalInstance` di VS Code saat mendeklarasikan `buat x = status(...)` sehingga mengetik `x.` langsung menyarankan `.ambil()`, `.atur()`, `.ubah()`, `.pantau()`.

### Ditambahkan — Ergonomi Web, Motion, CSS-in-Nusa & Streaming (v3.1 – v3.3)
- **Sintaks Baru**:
  - String multi-baris (`"""..."""`, `'''...'''`) dan raw string tanpa escape/interpolasi (`r"..."`, `r'...'`, `r"""..."""`, `r'''...'''`) — ideal untuk blok CSS dan SVG inline.
  - Operator ternary (`kondisi ? nilaiBenar : nilaiSalah`) dengan dukungan native C++20 dan transpiler JS.
  - Operator spread (`...daftar` di dalam list dan `...peta` di dalam map/objek).
- **Komponen Web Modern, Motion & CSS-in-Nusa (`Tampilan`)**:
  - Mode kanvas penuh `Tampilan.halaman(..., { tataLetak: "penuh", font, tema, deskripsi, kepala, bodyKelas, animasiHalus, gulirHalus, tanpaRuntime })`.
  - Primitif semantik & layout: `elemen`, `bagian`, `wadah`, `grid`, `baris`, `navigasi`, `tautan`, `gambar`, `video`, `svgInline`, `lencana`, `modal`, `marquee`, `kanvas`, `variabelCSS`, `fontGoogle`, `skripKustom`.
  - Motion & desain studio (v3.2–v3.3): `panggungGulir` (sticky scroll stage dengan variabel CSS `--p` `0..1`), `fluid(min, max, vw?)`, `gayaPeta({...})` (CSS-in-Nusa bersarang `&`, `@media`, camelCase→kebab-case), `gridVektor`, `kursorKustom`, `akordeonPita`, dan `potongOrganik`.
  - Opsi form asinkron tanpa reload (`formAksi(..., { async: benar })`), tombol polos/HTML mentah (`tombol(..., { raw: benar, polos: benar })`), serta atribut `petunjuk`/`wajib`/`baris` pada `input` dan `areaTeks`.
- **Server HTTP Produksi & Mode Dev Live-Reload (`Layanan` & CLI `dev`)**:
  - `python nusa.py dev file.ns [--port 8000]` dengan SSE Live-Reload otomatis (`app.aktifkanHotReload()`, `app.picuReload()`, endpoint `/___nusa_reload`).
  - `app.statis(...)` mendukung **HTTP 206 Partial Content** (`Range` / `Accept-Ranges` untuk video scrubbing), `ETag` + `304 Not Modified`, `Cache-Control`, kompresi **Gzip otomatis**, serta MIME type `.webp`, `.woff2`, `.woff`, `.mp4`, `.webm`.

### Ekstensi VS Code v4.0.0
- **TextMate Grammar (`syntaxes/nusascript.tmLanguage.json`)**: highlighting lengkap untuk raw string `r"""..."""`/`r"..."`, multi-line string `"""..."""`, deklarasi & kata kunci `tampilan`, kata kunci `klien`, builtin reaktif v4.0 (`status`, `efek`, `pilih`, `pilihSemua`, `dengar`, `ambilJSON`, `waktuZona`), serta operator `...` dan `?`.
- **Snippets v4.0.0 (`snippets/nusascript.json`)**: penambahan 11 snippet modern baru (`tampilan`/`komptampilan`, `klien`/`reaktif`, `halamanpenuh`/`webmodern`, `panggunggulir`, `akordeonpita`, `gridvektor`, `gayapeta`, `video`, `rawstr`/`multibaris`, `ternary`, `devmode`) dan penyesuaian prefix snippet lama `Tampilan.halaman` menjadi `halamanweb`/`reshtml`/`webhalaman` agar tidak bentrok dengan kata kunci `tampilan`.
- **IntelliSense, Hover & Signature Help (`languageData.js`)**: dokumentasi lengkap seluruh API `Tampilan` v3.1–v4.0, method hot-reload `Layanan`, helper reaktif `klien`, tipe `SignalInstance`, serta pengindeksan simbol `tampilan`.

### Diperbaiki & Disempurnakan
- Pemakaian eksklusif port HTTP di Windows (`allow_reuse_address = False` di Windows) mencegah server lama yang tertinggal melayani respons usang secara diam-diam.
- Pengumpulan buffer di dalam `tampilan` hanya mengumpulkan hasil ekspresi bertipe string sehingga `daftar.push(...)` tidak menghasilkan duplikasi HTML.
- Pembaruan paket Marketplace `nusascript-4.0.0.vsix`, `README.md`, `package.json`, dan suite pengujian otomatis.

## [3.0.1] — 2026-12-11
### Ditambahkan
- **IntelliSense (Auto-Complete) Native VS Code (`extension.js` + `languageData.js`)**:
  - Prioritas saran kata kunci 100% Bahasa Indonesia (`buat`, `tetap`, `tugas`, `jika`, `selain jika`, `selainnya`, `selama`, `ulangi ... kali`, `untuk setiap ... dari`, `coba`, `tangkap`, `kembalikan`, `berhenti`, `lanjut`, `komponen`, `modul`, `impor`, `sebagai`).
  - Lanjutan frasa otomatis: ketik `untuk ` → `setiap ... dari`, `selain ` → `jika`, `ulangi N ` → `kali`.
  - Auto-complete anotasi tipe setelah `:` (`teks`, `angka`, `bulat`, `pecahan`, `logika`, `daftar`, `objek`, `semua`).
  - Auto-complete anggota setelah `.` berbasis inferensi tipe variabel untuk `Layanan`/`app`/`req`/`res`, `Tampilan`, `BasisData`/`db`, `Berkas`, `Permainan`/`g`, komponen/modul lokal, serta method `daftar`/`teks`/`peta`.
  - Deteksi simbol lokal otomatis (`buat`, `tetap`, `tugas`, `komponen`, `modul`, dan alias `impor`) dari dokumen `.ns` aktif.
- **Hover Documentation Bahasa Indonesia**: arahkan kursor ke kata kunci, modul, method, fungsi bawaan, anotasi tipe, atau simbol lokal untuk melihat tanda tangan, penjelasan, contoh kode, dan status dukungan native C++20.
- **Signature Help**: bantuan parameter interaktif saat mengetik `(` dan `,` pada pemanggilan fungsi bawaan, method modul, maupun `tugas` lokal.

### Diperbaiki & Disempurnakan
- **Seluruh Snippets dikonversi ke sintaks v3 Bahasa Indonesia murni** (tetap mempertahankan prefix pemicu Indonesia & Inggris) dan perbaikan escape interpolasi `\${gagal}` pada snippet `coba`/`tangkap`.
- **Syntax Highlighting (`nusascript.tmLanguage.json`)**: menambahkan tipe `logika` pada anotasi tipe serta memprioritaskan pewarnaan pemanggilan method setelah titik (`Layanan.buat`, `BasisData.buka`, `Permainan.buat`) agar tidak terwarnai sebagai kata kunci deklarasi.
- Pembaruan menyeluruh `README.md`, `package.json`, dan paket `nusascript-3.0.1.vsix`.

## [3.0.0] — Native Performance & Bahasa Indonesia Murni
- Dukungan syntax highlighting & snippets untuk kata kunci v3 (`buat`, `tetap`, `tugas`, `ulangi ... kali`, `untuk setiap ... dari`, `coba`/`tangkap`).
- Dukungan modul Bahasa Indonesia (`Layanan`, `Tampilan`, `BasisData`, `Berkas`, `Permainan`) dan alur kompilasi native `.exe` (`nusa.py build`).

## [2.0.0] — Fullstack Web, SQLite & Game 2D
- Penambahan highlighting, snippets, dan ikon resmi `.ns` (terang/gelap + logo PNG 128×128) untuk modul `Server`, `Web`, `DB`, `Berkas`, dan `Game`.

## [1.0.0] — Rilis Awal
- Grammar TextMate dasar, konfigurasi bahasa (auto-closing brackets, komentar, folding), dan snippets inti NusaScript.

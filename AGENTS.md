# AGENTS.md — Panduan Resmi Pengembangan Bahasa Pemrograman Mohede (`.mhd`)

Dokumen ini otomatis dibaca oleh Agent AI (Antigravity, Claude Code, Codex, Cursor, dll.) setiap kali membuka workspace `D:\bahasa_baru`.

## 1. Identitas & Visi
- **Nama Bahasa:** **Mohede** (terinspirasi dari Bahasa Nias / *Tanö Niha*: **"mohede"** = *berbicara / bertutur / bersuara*).
- **Ekstensi File Resmi:** `.mhd` *(kompatibel mundur dengan `.ns` di CLI)*.
- **Visi Utama:** Dual-profil Bahasa Indonesia 100%: (1) **`profil aplikasi`** yang mengungguli Python dalam kecepatan (native C++23 `-O3 -march=native -flto` + paralel multi-core bebas GIL) dan kesederhanaan all-in-one (fullstack web, sinyal reaktif browser, SQLite/Lumbung, HTTP client, Kripto, Regex, formatter, test runner, paket lokal, trace time-travel, kontrak `syarat`/`jamin`, `izin`, `reaktif`/`kekal`, AI `Akal`, GUI `Jendela`, `.exe` mandiri tanpa `pip`/`venv`), serta (2) **`profil inti`** sebagai **fondasi sistem operasi bare-metal freestanding** tanpa libc/STL/GC/exception/RTTI/red-zone/SSE (`mohede build --profil inti`).
- **Zero External Python Dependencies:** seluruh mesin bahasa di `mohede/` dan CLI `mohede.py` WAJIB hanya memakai Python 3.10+ standard library (tidak boleh butuh `pip install`).

## 2. Peta Arsitektur (`D:\bahasa_baru`)
| Jalur | Peran |
|---|---|
| `jalan.kode.cmd`, `native_cli/` (`mohede_*.hpp`, `mohede_main.cpp`, `build_cli.ps1`) → `bin/mohede.exe` | **Toolchain CLI C++23 mandiri v3.0.0** (0 Python, 0 DLL via `-static -pthread`): parser/VM Gaya Kertas, peta hash O(1), `DepthGuard`, OOP, `cocokkan`, `impor`, `check --ketat`, `rapikan` atomik, `bersih` native, `build` `.exe`, REPL, smart entry `jalan.kode`, + auto-fallback statis pra-eksekusi ke `mohede.py` (termasuk `--profil inti` & `bench --sistem`, dapat dimatikan via `--tanpa-python`) |
| `mohede.py`, `mohede.bat`, `mohede.cmd` | CLI utama: `run`, `dev`, `build` (`.exe` & `--profil inti`), `bersih`, `bench` (`--cepat`/`--lintas`/`--sistem`), `check` (`--ketat`/`--profil inti`), `repl`, `init` (+`mohede.toml`), `paket`, `tambah`, `lepas`, `rekam`, `putar`, `lsp`, `fmt`/`rapikan`, `uji`, `version` |
| `mohede/__init__.py` | Versi resmi (`__version__ = "3.0.0"`) |
| `mohede/lexer.py` | Tokenizer dwibahasa + literal `0x`/`0b`/`0o` + akhiran tipe (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`), operator bit & wrapping (`+%`, `-%`, `*%`), `@`, `::`, `->`, raw/multi-line string |
| `mohede/ast_nodes.py` | Definisi node AST `profil aplikasi` + `profil inti` (`TypeExpr`, `StructDecl`, `UnionDecl`, `EnumDecl`, `StaticDecl`, `ExternDecl`, `UnsafeBlock`, `DeferStmt`, `InlineAsmStmt`, `CompileAssertStmt`, `Attribute`, dll.) |
| `mohede/parser.py` | Recursive-descent parser dual-profil + operator precedence (bitwise di atas perbandingan, `? :`, `...`, `kelas`, `tampilan`, `klien`, serta deklarasi/ekspresi sistem kontekstual) |
| `mohede/ir.py` | **Typed Systems IR & ABI Layout Engine (`profil inti`)**: tata letak eksak `@tataletak(c)`/`@padat`/`@sejajar(N)`/bitfield, evaluator konstan (`ukuran`/`sejajar`/`geser`), `--dump-ir`, & `--laporan-stack` |
| `mohede/inti_checker.py` | **Analisis Statis Sistem Ketat (`profil inti`, `E001`–`E012`)**: gerbang `bahaya`, *definite initialization*, kepemilikan `@milik`/`pindah`, pencegahan kebocoran stack `&lokal`, kelengkapan `cocokkan`, & `pastikan_kompilasi` |
| `mohede/inti_compiler.py` | **Kompilator Bare-Metal Freestanding (`profil inti`)**: emitter C++23 freestanding murni + driver GCC (`-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only`), verifikasi kemurnian `nm`/`objdump`, & `bench --sistem` |
| `mohede/errors.py` | `MohedeError` dengan penunjuk file, baris, kolom, dan caret `^` |
| `mohede/interpreter.py` | Evaluator AST `profil aplikasi`, OOP `kelas`/`warisi`/`ini`/`induk`, fungsi fungsional, modul global |
| `mohede/nsvalues.py` | Konversi nilai Mohede ↔ Python & protokol objek Python-backed |
| `mohede/transpiler.py` | **Compiler AST → C++23 (`-O3 -march=native -flto -pthread`)**: skalar inline + `FnPtr`, RAII/Arena anti-leak, `DepthGuard`, paralel multi-core `paralelPeta` (`std::thread` bebas GIL), konkurensi `jalankan latar` + `saluran`, kontrak `syarat`/`jamin`, eksekusi `kompilasi {}` saat transpilasi, `Waktu`, `Berkas`, `Spread`, method daftar |
| `mohede/stdlib_ai.py` | `Akal`/`AI`: `tanyaAI` OpenAI-compatible/Gemini/Ollama + skema tervalidasi + fallback offline deterministik |
| `mohede/stdlib_window.py` | `Jendela`/`Window`: GUI desktop tkinter + mode headless (`MOHEDE_HEADLESS=1`) |
| `mohede/tracer.py` | Perekam jejak `.mhdtrace` untuk CLI `rekam`/`putar` (time-travel deterministik) |
| `mohede/lsp.py` | Language Server JSON-RPC stdio (`mohede lsp`): diagnostik parser asli + diagnostik `profil inti` (`E001`–`E012`), completion titik & `@atribut`, definisi lintas file, hover kontrak & tipe/intrinsik sistem, rename F2, code actions |
| `mohede/transpiler_js.py` | **Transpiler AST → ES2022 JS** untuk blok `klien { ... }` + micro-runtime sinyal (`status`/`efek`/`pilih`/`dengar`/`ambilJSON`/`waktuZona`) |
| `mohede/stdlib_server.py` | `Layanan` HTTP server: REST routing, HTTP 206 Range streaming, ETag/304, Gzip, SSE Live-Reload (`/___mohede_reload`) |
| `mohede/stdlib_web.py` | `Tampilan`: HTML5 full-bleed, Google Fonts, CSS-in-Mohede (`gayaPeta`), `panggungGulir`, `fluid`, `gridVektor`, `kursorKustom`, `akordeonPita`, `potongOrganik`, `video`, `svgInline`, `modal`, `marquee`, `formAksi` async |
| `mohede/stdlib_data.py` | `BasisData` (SQLite) & `Berkas` (File I/O, JSON, env) |
| `mohede/stdlib_extra.py` | `KlienHTTP`, `Waktu`, `Kripto` (SHA-256/512, HMAC, PBKDF2, UUID, Base64), `Regex`, `JSON` |
| `mohede/stdlib_game.py` | `Permainan` 2D desktop (tkinter Canvas + mode headless `MOHEDE_HEADLESS=1`) |
| `docs/spesifikasi_mohede_v3_inti.md` | Spesifikasi formal bahasa Mohede v3.0.0 `profil inti` (ABI, keamanan `E001`–`E012`, atomik, kemurnian freestanding, benchmark sistem) |
| `vscode-mohede/` | Ekstensi VS Code resmi (`mohede.mohede` v3.0.0): `package.json`, `extension.js`, `languageData.js`, `syntaxes/mohede.tmLanguage.json`, `snippets/mohede.json`, `images/*`, `README.md`, `CHANGELOG.md`, `mohede-3.0.0.vsix` |
| `examples/*.mhd` | Contoh program terverifikasi (`01`–`23` aplikasi + `24_kernel_inti.mhd`, `25_alokator_atomik.mhd`, `26_ffi_c_driver.mhd`, `linker_inti.ld`) |
| `tests/` | Suite unit test (`test_nusascript.py`, `test_v2..v5.py`, `test_v11..v260.py`, `test_native_cli.py`, `test_portabel.py`, `test_layanan250.py`, `test_v30_core_fixes.py`, `test_v30_systems_frontend.py`, `test_v30_inti_checker_ir.py`, `test_v30_inti_compiler.py`, `test_v30_os_runtime.py`, `test_v30_differential.py`) |
| `nusascript/`, `nusa.py` | Wrapper kompatibilitas tipis (jangan edit logika di sini; semua logika di `mohede/`) |

## 3. Aturan Keras (Non-Negotiable)
1. **Cek Bentrokan Keyword di `mohede/lexer.py` dulu:** Jangan pernah menamai fungsi builtin dengan kata kunci yang sudah ada (contoh: `saat` adalah keyword `WHILE`, sehingga event listener klien memakai `dengar`).
2. **Sintaks Utama 100% Bahasa Indonesia:** Setiap fitur baru wajib memiliki nama Bahasa Indonesia alami sebagai prioritas pertama (boleh tambahkan alias Inggris sekunder).
3. **Jaga Paritas Native vs Interpreter:** Fitur yang didukung di `transpiler.py` wajib menghasilkan output identik dengan `interpreter.py`. Fitur yang belum didukung native wajib melempar `UnsupportedFeature` dengan pesan jelas agar `mohede.py run` otomatis fallback ke interpreter.
4. **Sinkronisasi 4 Lapis Wajib** untuk setiap fitur baru:
   - **Lapis 1:** Engine `mohede/` + CLI `mohede.py` (dan `transpiler.py` / `transpiler_js.py`).
   - **Lapis 2:** Ekstensi VS Code `vscode-mohede/` (`tmLanguage.json`, `languageData.js`, `snippets/mohede.json`, `README.md`, `CHANGELOG.md`, bump `package.json`, lalu kemas `.vsix` via `npx --yes @vscode/vsce package`).
   - **Lapis 3:** Dokumentasi `README.md` utama & contoh di `examples/*.mhd`.
   - **Lapis 4:** Unit test TDD di `tests/` (termasuk uji Node.js IntelliSense & Diagnostics di `test_v3.py`).

## 4. Perintah Verifikasi Wajib Sebelum Menyatakan Selesai
```powershell
cd D:\bahasa_baru
python mohede.py version
bin\mohede.exe versi
python -m unittest discover -s tests -v
node --check vscode-mohede\extension.js
node --check vscode-mohede\languageData.js
python mohede.py bench --cepat
python mohede.py bench --sistem
```
Semua test **wajib 100% lulus (`OK`)** dan tidak boleh ada peringatan dari `@vscode/vsce package`. Lihat `ROADMAP_KALAHKAN_PYTHON.md` untuk peta jalan fitur berikutnya (v1.2 → v2.0).

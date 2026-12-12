# AGENTS.md — Panduan Resmi Pengembangan Bahasa Pemrograman Mohede (`.mhd`)

Dokumen ini otomatis dibaca oleh Agent AI (Antigravity, Claude Code, Codex, Cursor, dll.) setiap kali membuka workspace `D:\bahasa_baru`.

## 1. Identitas & Visi
- **Nama Bahasa:** **Mohede** (terinspirasi dari Bahasa Nias / *Tanö Niha*: **"mohede"** = *berbicara / bertutur / bersuara*).
- **Ekstensi File Resmi:** `.mhd` *(kompatibel mundur dengan `.ns` di CLI)*.
- **Visi Utama:** Mengungguli Python dalam kecepatan eksekusi (native C++23 `-O3 -march=native -flto` + ArenaMohede + paralel multi-core bebas GIL), kesederhanaan all-in-one (fullstack web, sinyal reaktif browser, SQLite, HTTP client, Kripto, Regex, formatter, test runner, paket lokal, trace time-travel, kontrak `syarat`/`jamin`, `izin`, `reaktif`/`kekal`, AI `Akal`, GUI `Jendela`, dan `.exe` mandiri tanpa `pip`/`venv`), serta keterbacaan 100% Bahasa Indonesia.
- **Zero External Python Dependencies:** seluruh mesin bahasa di `mohede/` dan CLI `mohede.py` WAJIB hanya memakai Python 3.10+ standard library (tidak boleh butuh `pip install`).

## 2. Peta Arsitektur (`D:\bahasa_baru`)
| Jalur | Peran |
|---|---|
| `jalan.kode.cmd`, `native_cli/` (`mohede_*.hpp`, `mohede_main.cpp`, `build_cli.ps1`) → `bin/mohede.exe` | **Toolchain CLI C++23 mandiri v2.2.0** (0 Python, 0 DLL via `-static -pthread`): parser/VM Gaya Kertas, OOP, `cocokkan`, `impor`, `check --ketat`, `rapikan` atomik, `build` `.exe`, REPL, smart entry `jalan.kode`, + auto-fallback statis pra-eksekusi ke `mohede.py` (dapat dimatikan via `--tanpa-python`) |
| `mohede.py`, `mohede.bat`, `mohede.cmd` | CLI utama: `run`, `dev`, `build`, `bench`, `check`, `repl`, `init` (+`mohede.toml`), `paket`, `tambah`, `lepas`, `rekam`, `putar`, `lsp`, `fmt`, `uji`, `version` |
| `mohede/__init__.py` | Versi resmi (`__version__`) |
| `mohede/lexer.py` | Tokenizer dwibahasa (kata kunci utama Bahasa Indonesia + alias Inggris), raw/multi-line string |
| `mohede/ast_nodes.py` | Definisi node AST |
| `mohede/parser.py` | Recursive-descent parser + operator precedence (`? :`, `...`, `kelas`, `tampilan`, `klien`) |
| `mohede/errors.py` | `MohedeError` dengan penunjuk file, baris, kolom, dan caret `^` |
| `mohede/interpreter.py` | Evaluator AST, OOP `kelas`/`warisi`/`ini`/`induk`, fungsi fungsional, modul global |
| `mohede/nsvalues.py` | Konversi nilai Mohede ↔ Python & protokol objek Python-backed |
| `mohede/transpiler.py` | **Compiler AST → C++23 (`-O3 -march=native -flto -pthread`)**: skalar inline + `FnPtr`, `ArenaMohede`, paralel multi-core `paralelPeta` (`std::thread` bebas GIL), konkurensi `jalankan latar` + `saluran`, kontrak `syarat`/`jamin`, eksekusi `kompilasi {}` saat transpilasi, `Waktu`, `Berkas`, `Spread`, method daftar |
| `mohede/stdlib_ai.py` | `Akal`/`AI`: `tanyaAI` OpenAI-compatible/Gemini/Ollama + skema tervalidasi + fallback offline deterministik |
| `mohede/stdlib_window.py` | `Jendela`/`Window`: GUI desktop tkinter + mode headless (`MOHEDE_HEADLESS=1`) |
| `mohede/tracer.py` | Perekam jejak `.mhdtrace` untuk CLI `rekam`/`putar` (time-travel deterministik) |
| `mohede/lsp.py` | Language Server JSON-RPC stdio (`mohede lsp`): diagnostik parser asli, completion titik, definisi lintas file, hover kontrak, rename F2, code actions |
| `mohede/transpiler_js.py` | **Transpiler AST → ES2022 JS** untuk blok `klien { ... }` + micro-runtime sinyal (`status`/`efek`/`pilih`/`dengar`/`ambilJSON`/`waktuZona`) |
| `mohede/stdlib_server.py` | `Layanan` HTTP server: REST routing, HTTP 206 Range streaming, ETag/304, Gzip, SSE Live-Reload (`/___mohede_reload`) |
| `mohede/stdlib_web.py` | `Tampilan`: HTML5 full-bleed, Google Fonts, CSS-in-Mohede (`gayaPeta`), `panggungGulir`, `fluid`, `gridVektor`, `kursorKustom`, `akordeonPita`, `potongOrganik`, `video`, `svgInline`, `modal`, `marquee`, `formAksi` async |
| `mohede/stdlib_data.py` | `BasisData` (SQLite) & `Berkas` (File I/O, JSON, env) |
| `mohede/stdlib_extra.py` | `KlienHTTP`, `Waktu`, `Kripto` (SHA-256/512, HMAC, PBKDF2, UUID, Base64), `Regex`, `JSON` |
| `mohede/stdlib_game.py` | `Permainan` 2D desktop (tkinter Canvas + mode headless `MOHEDE_HEADLESS=1`) |
| `vscode-mohede/` | Ekstensi VS Code resmi (`mohede.mohede`): `package.json`, `extension.js` (Real-Time Diagnostics + IntelliSense/Hover/Signature Help), `languageData.js`, `syntaxes/mohede.tmLanguage.json`, `snippets/mohede.json`, `images/*`, `README.md`, `CHANGELOG.md` |
| `examples/*.mhd` | Contoh program terverifikasi |
| `tests/` | Suite unit test (`test_nusascript.py`, `test_v2.py`, `test_v3.py`, `test_v4.py`, `test_v5.py`, `test_v11.py`, `test_v20.py`, `test_v201.py`, `test_v210.py`, `test_v220.py`, `test_native_cli.py`) |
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
python -m unittest discover -s tests -v
node --check vscode-mohede\extension.js
node --check vscode-mohede\languageData.js
python mohede.py bench --cepat
```
Semua test **wajib 100% lulus (`OK`)** dan tidak boleh ada peringatan dari `@vscode/vsce package`. Lihat `ROADMAP_KALAHKAN_PYTHON.md` untuk peta jalan fitur berikutnya (v1.2 → v2.0).

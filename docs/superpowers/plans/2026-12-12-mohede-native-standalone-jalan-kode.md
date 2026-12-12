# Toolchain Mandiri C++23 (`bin/mohede.exe`) & Perintah Terminal `jalan.kode` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Melengkapi `native_cli/` menjadi binary C++23 100% mandiri (`bin/mohede.exe`, bebas Python & DLL) dengan paritas penuh Mohede v2.2.0 + Gaya Kertas, serta menyediakan perintah terminal `jalan.kode` yang langsung jalan di PowerShell 5.1 & CMD dari folder mana saja dengan auto-fallback aman untuk modul khusus Python.

**Architecture:** `native_cli/mohede_main.cpp` menjadi satu unit kompilasi (`g++ -O3 -std=c++23 -static -pthread -o bin/mohede.exe`) yang meng-`#include` tujuh header modular terpisah (`mohede_ast.hpp`, `mohede_lexer.hpp`, `mohede_parser.hpp`, `mohede_checker.hpp`, `mohede_vm.hpp`, `mohede_fmt.hpp`, `mohede_build.hpp`). Sebelum satu baris pun dieksekusi, pemindai statis pra-eksekusi memeriksa file utama dan grafik `impor`-nya untuk menentukan apakah program dapat berjalan 100% di VM/transpiler C++23 atau perlu dialihkan secara atomik ke `mohede.py` (dinonaktifkan bila `--tanpa-python` dipakai). Launcher `jalan.kode.cmd` di root workspace (`D:\bahasa_baru`, sudah di Windows User `PATH`) memanggil `bin\mohede.exe` secara langsung.

**Architecture Diagram:**

```mermaid
graph TD
    subgraph "Terminal Windows (PowerShell 5.1 & CMD)"
        CMD["jalan.kode [file|subcmd]"] --> SHIM["D:\bahasa_baru\jalan.kode.cmd"]
        SHIM --> BIN["bin/mohede.exe (C++23 -static)"]
    end

    subgraph "Toolchain C++23 Mandiri (native_cli/)"
        BIN --> MAIN["mohede_main.cpp (CLI + Smart Entry + REPL)"]
        MAIN --> LEX["mohede_lexer.hpp"]
        LEX --> PAR["mohede_parser.hpp (v2.2.0 + Gaya Kertas)"]
        PAR --> AST["mohede_ast.hpp"]
        MAIN --> FMT["mohede_fmt.hpp (rapikan atomik)"]
        AST --> CHK["mohede_checker.hpp (check --ketat)"]
        AST --> SCAN["scanForPythonOnlyFeatures (mohede_vm.hpp)"]
        SCAN -->|Core v2.2.0| VM["VM + OOP + impor + Berkas/Waktu/JSON/Kripto"]
        SCAN -->|build Core| BLD["mohede_build.hpp -> g++ -static out.exe"]
        SCAN -->|NeedsPythonFallback & !--tanpa-python| PY["python mohede.py ... (Layanan/DB/Game/GUI)"]
    end
```

**Tech Stack:** C++23 (MinGW-W64 `g++ 14.0.1` `-O3 -std=c++23 -static -pthread`, stdlib + minimal Win32 `windows.h` / `psapi.h`), Windows CMD/PowerShell launcher (`jalan.kode.cmd`), Python `unittest` untuk suite paritas & regresi (`tests/test_native_cli.py`).

**Spec:** [2026-12-12-mohede-native-standalone-jalan-kode-design.md](file:///D:/bahasa_baru/docs/superpowers/specs/2026-12-12-mohede-native-standalone-jalan-kode-design.md)

## Global Constraints
- Kompilasi `bin/mohede.exe` WAJIB sukses 0 error lewat `g++ -O3 -std=c++23 -static -pthread -o bin/mohede.exe native_cli/mohede_main.cpp -lpsapi` (bebas ketergantungan Python & bebas DLL MinGW).
- Zero external C++ libraries (hanya C++23 standard library + header Win32 bawaan bila `#ifdef _WIN32`) dan zero external Python dependencies di seluruh test.
- Versi resmi tetap **Mohede `2.2.0`**; `mohede.cmd` dan `python mohede.py` tidak diubah perilakunya agar seluruh 153 test lama tetap 100% hijau.
- `bin/` tetap terabaikan di `.gitignore`; sumber `native_cli/*.hpp`, `native_cli/mohede_main.cpp`, `native_cli/build_cli.ps1`, `jalan.kode.cmd`, dan `tests/test_native_cli.py` dilacak di Git.
- Seluruh kata Gaya Kertas (`maka`, `selesai`, `akhir`, `hitung`, `sampai`, `langkah`, `simpan`, `ubah`, `ganti`, `jadi`, `tulis`, `ucapkan`, `bilang`, `tanya`, `adalah`, `itu`, dst.) WAJIB kontekstual di parser (0 bentrokan keyword).

## Review Focus
- **File `.mhd` dengan UTF-8 BOM + CRLF + karakter Unicode di terminal Windows:** `mohede_lexer.hpp` harus membuang BOM `\xEF\xBB\xBF` dan `mohede_main.cpp` harus memanggil `SetConsoleOutputCP(CP_UTF8)` / `SetConsoleCP(CP_UTF8)` agar output & parsing identik dengan Python (diuji di Task 1 & Task 6).
- **Side-effect ganda saat auto-fallback Python:** skrip yang memanggil `tulis "mulai"` lalu `Layanan.buat(...)` TIDAK boleh mencetak `"mulai"` dua kali — `scanForPythonOnlyFeatures` harus memicu fallback sebelum 1 baris pun dieksekusi (diuji di Task 3 & Task 6).
- **Shadowing variabel lokal bernama sama dengan modul Python-only:** `buat Layanan = { buat: tugas() => 1 }; cetak(Layanan.buat())` TIDAK boleh memicu fallback karena `Layanan` di-shadow secara lokal (diuji di Task 3 & Task 6).
- **Folder campuran pada `jalan.kode rapikan <folder>`:** jika folder berisi 1 file Gaya Kertas berantakan dan 1 file `tampilan`/`klien` (Python-only), mode `--tanpa-python` tidak boleh memodifikasi file pertama secara parsial, dan mode default harus meneruskan utuh ke `mohede.py` secara atomik (diuji di Task 4 & Task 6).
- **Folder kerja kosong vs banyak file `.mhd` saat mengetik `jalan.kode` tanpa argumen:** folder dengan `mohede.toml` (`entry`), `utama.mhd`, tepat 1 file `*.mhd`, >1 file `*.mhd` (menampilkan daftar ramah + exit 0/1 yang jelas), atau 0 file `.mhd` (masuk REPL dan keluar rapi pada EOF/`keluar`) (diuji di Task 5 & Task 6).

---

### Task 1: Pondasi AST, Runtime Value, Error, & Lexer v2.2.0

**Files:**
- Create: `native_cli/mohede_ast.hpp`
- Create: `native_cli/mohede_lexer.hpp`
- Test: `tests/test_native_cli.py` (tahap awal: uji kompilasi & tokenisasi lewat harness uji C++ sementara)

**Interfaces:**
- Consumes: C++23 stdlib saja.
- Produces:
  - `namespace mohede`:
    - `struct CompileError : std::runtime_error` (`int line, col; std::string kind, sourceLine;`)
    - `struct RuntimeError2 : std::runtime_error` (`int line; std::string message;`)
    - `struct NeedsPythonFallback : std::runtime_error` (`std::string reason;`)
    - `format_error(filename, kind, line, col, msg, sourceLine) -> std::string`
    - `strip_utf8_bom(std::string&) -> void`
    - `enum class VT { Null, Int, Float, Bool, Str, List, Map, Func, Native, Class, Instance, Module }`
    - `struct Value`, `struct UserFunction`, `struct ClassObj`, `struct InstanceObj`, `struct ModuleObj`, `struct Environment`
    - `enum class ExprKind` (`NumInt`, `NumFloat`, `BoolLit`, `NullLit`, `StrLit`, `Var`, `ListLit`, `MapLit`, `Spread`, `Unary`, `Binary`, `Logical`, `Ternary`, `Call`, `Index`, `Member`, `Assign`, `Update`, `Lambda`, `Match`)
    - `struct MatchPattern` (`enum Kind { Literal, Wildcard, Bind, Range }`), `struct MatchArm`, `struct Expr`, `struct ParamSpec` (`name`, `typeName`, `defaultExpr`)
    - `enum class StmtKind` (`Let`, `Const`, `ExprStmt`, `If`, `While`, `Repeat`, `ForIn`, `ForC`, `ForRange`, `Return`, `Break`, `Continue`, `Try`, `Block`, `FnDecl`, `ClassDecl`, `Import`)
    - `struct Stmt`, `struct Program`
    - `enum class TT` (lengkap dengan `PlusPlus`, `MinusMinus`, `Spread`, `DotDot`, `Question`, `Pipe`, `Arrow`, `Match`, `Import`, `As`, `Use`, `Syarat`, `Jamin`, `Jalankan`, `Latar`, `Async`, `Await`, `Izin`, `Reaktif`, `Kekal`, `Kompilasi`, `Tampilan`, `Klien`, `Komponen`, `Modul`, `Warisi`)
    - `class Lexer` (`tokenize() -> std::vector<Token>`), `unescape(const std::string& raw) -> std::string`

- [ ] **Step 1: Tulis `native_cli/mohede_ast.hpp`**

Definisi tunggal seluruh struktur error (`CompileError`, `RuntimeError2`, `NeedsPythonFallback`), runtime `Value` (termasuk `ClassObj`, `InstanceObj`, `ModuleObj`, `UserFunction` dengan `params`, `defaultExprs`, `syarat`, `jamin`, `returnType`, `ownerClass`, `bodyStmts`, `lambdaExpr`, `envHold`), serta seluruh node `Expr`/`Stmt`/`MatchArm`/`Program` tanpa circular dependency (memakai `std::shared_ptr` / `std::unique_ptr`). Pastikan `Value` menyimpan peta terurut (`std::vector<std::pair<std::string, Value>>`) dan `ModuleObj` menyimpan `name`, `canonicalPath`, `env`.

- [ ] **Step 2: Tulis `native_cli/mohede_lexer.hpp`**

Implementasikan `Lexer` C++23 penuh dengan paritas [mohede/lexer.py](file:///D:/bahasa_baru/mohede/lexer.py):
- Strip UTF-8 BOM (`\xEF\xBB\xBF`) di awal sumber; normalisasi `\r\n` / `\r` → `\n`.
- Komentar `#`, `//`, `/* ... */` (error bila tidak ditutup).
- Raw strings `r"..."`, `r'...'`, `r"""..."""`, `r'''...'''` (flag `bool isRaw = true` pada `Token`, tanpa escape maupun interpolasi `${...}`).
- Multi-line strings `"""..."""` & `'''...'''` (mendukung escape & interpolasi `${...}`).
- Single-line strings `"..."` & `'...'` (menolak newline mentah di luar `${...}`).
- Operator 3-char `...`, 2-char `**`, `==`, `!=`, `<=`, `>=`, `+=`, `-=`, `*=`, `/=`, `%=`, `&&`, `||`, `=>`, `..`, `++`, `--`, dan 1-char standar.
- Kata kunci dwibahasa identik [mohede/lexer.py](file:///D:/bahasa_baru/mohede/lexer.py); kata Gaya Kertas (`maka`, `selesai`, `akhir`, `hitung`, `sampai`, `langkah`, `simpan`, `ubah`, `ganti`, `jadi`, `tulis`, `ucapkan`, `bilang`, `tanya`, `adalah`, `itu`, `kelas`, `pola`, `lainnya`, dst.) tetap berjenis `TT::Ident`!

- [ ] **Step 3: Verifikasi kompilasi & uji tokenisasi (termasuk BOM + CRLF + raw/triple string)**

Jalankan smoke test C++ singkat via `g++ -std=c++23` yang meng-`#include` `mohede_ast.hpp` dan `mohede_lexer.hpp` serta memverifikasi tokenisasi UTF-8 BOM, `r"\"`, `"""a\nb"""`, `++`, `...`, `..`, dan kata Gaya Kertas sebagai `TT::Ident`.
Expected: exit code `0` & `LEXER_OK`.

- [ ] **Step 4: Commit**

```powershell
git add native_cli/mohede_ast.hpp native_cli/mohede_lexer.hpp
git commit -m "feat(native_cli): add modular AST, runtime Value, and v2.2.0 lexer headers"
```

---

### Task 2: Parser Recursive-Descent Penuh v2.2.0 + Gaya Kertas (`mohede_parser.hpp`)

**Files:**
- Create: `native_cli/mohede_parser.hpp`

**Interfaces:**
- Consumes: `mohede_ast.hpp`, `mohede_lexer.hpp`.
- Produces:
  - `class Parser` (`Parser(std::vector<Token>, filename, src)`, `parse() -> std::unique_ptr<Program>`, `parseExpressionOnly() -> ExprP`).

- [ ] **Step 1: Implementasikan `native_cli/mohede_parser.hpp` dengan paritas 100% terhadap `mohede/parser.py`**

Cakupan wajib:
- **Gaya Kertas kontekstual (urutan prioritas identik [mohede/parser.py](file:///D:/bahasa_baru/mohede/parser.py)):**
  - `_isIdent(...)`, `_isPaperCloser(stopWords)`, `_parsePaperBlock(openTok, label, stopWords, consumeEnd)` dengan `stopWords = {"selesai", "akhir"}`.
  - Output tanpa kurung (`tulis`/`ucapkan`/`bilang`/`cetak`/`tampilkan`) diperiksa **SEBELUM** `adalah`/`itu`/`jadi` agar `tulis adalah(h, Hewan)` tidak salah baca.
  - `nama adalah val`, `nama itu val`, `simpan nama [: tipe] [= | adalah | itu] val`, `tanya nama [prompt]`, `ubah/ganti x [= | jadi | menjadi] val`, `x jadi/menjadi val`, `tambah/kurangi x dengan val`, `jalankan fn [args]` (serta `jalankan latar` → `NeedsPythonFallback`).
  - `hitung [var] dari awal (sampai|hingga|..) akhir [(langkah|loncat) step] [{...} | maka stmt | ... selesai]` → `StmtKind::ForRange` (default `var = "angka"` bila `hitung dari ...`).
  - `untuk i dari a sampai b` / `untuk i dari a..b` → `StmtKind::ForRange`; `untuk setiap x dari iter` → `StmtKind::ForIn`; `untuk (init; cond; step)` / `for (x in iter)` → `ForC` / `ForIn`.
  - `jika ... [maka]` (3 mode: `{ ... }`, 1-baris `jika ... maka stmt [selainnya stmt]`, multi-baris `jika ... selain jika ... selainnya ... selesai` dengan invarian cabang terakhir mengonsumsi `selesai` tepat 1×).
  - `selama ... [maka|lakukan]`, `ulangi N kali` (multi-baris `selesai`, `{ }`, dan 1-baris), `coba ... tangkap [var] ... selesai`.
  - `tugas nama [(params)] [: retType] [syarat e] [jamin e] (=> expr | { ... } | ... selesai)` (0 parameter boleh tanpa `()`, default param disimpan sebagai `ExprP` nyata!).
  - Perbandingan alami di `equality()` & `comparison()`: `sama dengan`, `tidak sama dengan` / `bukan sama dengan`, `lebih besar dari` / `lebih dari`, `lebih kecil dari` / `kurang dari`, `lebih besar [atau] sama dengan`, `lebih kecil [atau] sama dengan`.
- **Fitur v2.1–v2.2 penuh:**
  - `cocokkan subj ({ ... } | ... selesai)` dengan `pola` (`|`, `a..b`, `_`, literal/negatif, bind + guard `jika` memakai flag `inMatchGuard_` agar `pola n jika aktif => ...` & `(n) =>` tidak salah baca sebagai lambda!), body `=>` atau `maka` (termasuk map literal `{ a: 1 }` via `looksLikeMapLiteral()`), dan `lainnya`.
  - `kelas Nama [warisi Induk[.Sub]] ({ ... } | ... selesai)` dengan field (`buat`/`tetap`) dan metode (`tugas`).
  - `impor "path" [sebagai Alias]` dan `gunakan [paket] ("path"|nama) [sebagai Alias]`.
  - Ternary `cond ? a : b`, prefix/postfix `++`/`--`, spread `...expr` pada list & map, map shorthand multi-baris `{\n nama\n}`, properti/kunci map memakai keyword (termasuk `cocokkan`, `pola`, `ubah`, `selesai`).
  - Konstruksi Python-only (`tampilan`, `klien`, `komponen`, `modul`, `reaktif`, `kekal`, `asinkron`, `tunggu`, `izin`, `kompilasi`, `jalankan latar`) langsung melempar `NeedsPythonFallback(namaFitur)`.

- [ ] **Step 2: Verifikasi parser terhadap seluruh contoh inti & kasus bentrokan keyword**

Kompilasi smoke test C++ yang mem-parse `examples/01_dasar.mhd`, `examples/05_benchmark_kecepatan.mhd`, `examples/08_ketat_pola_native_oop.mhd`, `examples/09_gaya_kertas_anak.mhd`, kasus `tulis adalah(h, Hewan)`, `pola n jika aktif => { a: 1 }`, serta memverifikasi `tampilan`/`klien` melempar `NeedsPythonFallback`.
Expected: exit code `0` & `PARSER_OK`.

- [ ] **Step 3: Commit**

```powershell
git add native_cli/mohede_parser.hpp
git commit -m "feat(native_cli): implement full v2.2.0 and Gaya Kertas recursive-descent parser"
```

---

### Task 3: Pemindai Fallback Pra-Eksekusi, VM C++23, OOP, Multi-File `impor`, & Stdlib Native (`mohede_vm.hpp`)

**Files:**
- Create: `native_cli/mohede_vm.hpp`

**Interfaces:**
- Consumes: `mohede_ast.hpp`, `mohede_lexer.hpp`, `mohede_parser.hpp`.
- Produces:
  - `resolve_import_path(const std::string& raw, const std::filesystem::path& baseDir) -> std::optional<std::filesystem::path>`
  - `scan_for_python_only_features(const Program& prog, const std::filesystem::path& sourcePath) -> void` (melempar `NeedsPythonFallback` jika ditemukan modul/builtin/method Python-only yang tidak di-shadow secara lokal, termasuk lintas `impor`/`gunakan`)
  - `class VM` (`VM(const Program& prog, const std::string& sourceFile = "<input>")`, `run() -> void`, `evalReplProgram(const Program&, std::shared_ptr<Environment>&, bool& hasVal, Value& outVal) -> void`, `stringifyFlat(const Value&) const -> std::string`)

- [ ] **Step 1: Implementasikan `resolve_import_path` & `scan_for_python_only_features` di `native_cli/mohede_vm.hpp`**

- Resolusi `impor`/`gunakan` identik [mohede/module_resolver.py](file:///D:/bahasa_baru/mohede/module_resolver.py): relatif terhadap `baseDir`, ekstensi `.mhd`/`.ns`, folder `paket_mohede/<nama>` & `paket/<nama>` (membaca `entry` dari `mohede.toml` atau `utama.mhd`/`index.mhd`/`<nama>.mhd`), deteksi impor melingkar.
- `scan_for_python_only_features` melacak set variabel lokal `shadowed` per blok/fungsi/parameter/`ForIn`/`ForRange`/`Try`/`MatchPattern::Bind`/`ClassDecl`/`Import`:
  - Jika `ExprKind::Var` tidak di-shadow dan namanya termasuk modul/builtin khusus Python (`Layanan`, `Server`, `Http`, `Tampilan`, `Web`, `UI`, `BasisData`, `DB`, `Database`, `Permainan`, `Game`, `Kanvas`, `Jendela`, `Window`, `KlienHTTP`, `Ambil`, `Fetch`, `Akal`, `AI`, `Regex`, `Pola`, `tanyaAI`, `askAI`, `saluran`, `buatSaluran`, `channel`, `paralelPeta`, `parallelMap`) → lempar `NeedsPythonFallback`.
  - Jika `ExprKind::Member` pada `Kripto`/`Crypto` (method selain `sha256`, `base64Enkode`, `base64Dekode`), `Waktu`/`Time` (selain `sekarang`, `ms`, `tidur`, `ukur`), atau `Berkas`/`File` (`*Asinkron` / `*Async`) yang tidak di-shadow → lempar `NeedsPythonFallback`.
  - Ikuti `StmtKind::Import` secara rekursif (dengan set `visited` per path kanonis) agar impor modul Python-only juga terdeteksi sebelum eksekusi.

- [ ] **Step 2: Implementasikan VM evaluator penuh, OOP, `impor`, kontrak `syarat`/`jamin`, builtins & stdlib di `native_cli/mohede_vm.hpp`**

- **Statements & Expressions:** `Let`/`Const` dengan runtime `checkType` (termasuk kelas `Mod.Kelas`), `FnDecl` dengan default parameter dievaluasi per panggilan + `syarat` & `jamin` (mengikat `hasil` dan melihat parameter yang dimutasi), `ForRange` inklusif (naik/turun, error `langkah == 0`), `ForC`, `ForIn`, `Repeat`, `While`, `If`, `Try`/`Catch` (menyertakan `baris`), `MatchExpr` (literal, `|`, `a..b`, guard `jika`, OR-pattern bind, blok bernilai ekspresi terakhir), `Ternary`, `Update` (`++`/`--` menolak string!), `Spread` (`[...list]` menolak string, `{...map}`), `ClassDecl` (`warisi`, field default + `checkType`, `baru`/`init`/`constructor`, penolakan argumen pada kelas tanpa konstruktor, `ini`, `induk.metode(...)`, `adalah(obj, Kelas)`, `tipe(Kelas) == "class"`, `tipe(inst) == NamaKelas`), `Import` (cache kanonis tanpa alias poisoning, alias default `Path(raw).stem` untuk `gunakan`).
- **Builtins:** `cetak`/`print`/`tampilkan`/`tulis`/`ucapkan`/`bilang`, `masukan`/`input`/`tanya`, `range`/`rentang`, `panjang`/`len`, `tipe`/`type`/`tip`, `teks`/`str`, `int`/`bulat`/`float`/`bool`/`angka`, `abs`, `min`/`minimum`, `max`/`maksimum`, `akar`/`sqrt`, `floor`, `ceil`, `round`/`bulatkan`, `pangkat`/`pow`, `push`, `pop`, `keys`, `values`, `contains`, `upper`, `lower`, `trim`, `split`, `join`, `acakInt`/`randint`, `acak`/`random`, `assert`, `adalah`/`isinstance`, `peta`/`map`, `saring`/`filter`, `lipat`/`reduce`, `intiCPU`/`cpuCount`, `memoriMB`/`memoryMB`, `cekTabrakan`/`tabrakan`.
- **Method Daftar/Teks/Peta:** `push`, `pop`, `len`/`length`/`panjang`, `contains`/`includes`, `index`, `join`, `peta`/`map`, `saring`/`filter`, `lipat`/`reduce`, `urut`/`sort`, `balik`/`reverse`, `irisan`/`slice`, `jumlah`/`sum`, `upper`, `lower`, `trim`, `split`, `replace`/`ganti`, `potong`, `startswith`, `endswith`, `keys`, `values`, `get`.
- **Modul Stdlib Native:**
  - `Berkas`/`File`: `bacaTeks`/`readText`, `tulisTeks`/`writeText`/`tulis`, `tambahTeks`/`appendText`, `bacaJSON`/`bacaJson`/`readJSON`, `tulisJSON`/`tulisJson`/`writeJSON`, `ada`/`exists`, `hapus`/`remove`/`delete`, `daftarFile`/`listFiles`/`daftar`, `gabungPath`/`joinPath`, `env`/`ambilEnv`/`getEnv`, `direktoriKerja`/`currentDir`.
  - `Waktu`/`Time`: `sekarang`/`now`, `ms`, `tidur`/`sleep`, `ukur`/`measure`.
  - `JSON`: `urai`/`parse` (parser JSON RFC 8259 ketat), `teks`/`stringify` (mempertahankan `.0` pada float bulat seperti `1.0`).
  - `Kripto`/`Crypto`: `sha256` (RFC 6234 C++23 murni), `base64Enkode`/`base64Encode`, `base64Dekode`/`base64Decode`.

- [ ] **Step 3: Verifikasi paritas output 100% byte-for-byte vs `python mohede.py run --interpret`**

Jalankan harness uji sementara pada `examples/01_dasar.mhd`, `examples/05_benchmark_kecepatan.mhd`, `examples/08_ketat_pola_native_oop.mhd`, `examples/09_gaya_kertas_anak.mhd` + cek bahwa skrip `tulis "mulai"; buat a = Layanan.buat("x")` melempar `NeedsPythonFallback` dengan 0 output `stdout` dan shadowing `buat Layanan = { ok: 1 }; tulis Layanan.ok` berjalan murni di VM!
Expected: seluruh output identik 100% dengan interpreter Python.

- [ ] **Step 4: Commit**

```powershell
git add native_cli/mohede_vm.hpp
git commit -m "feat(native_cli): implement pre-exec fallback scanner, full v2.2.0 VM, OOP, imports, and native stdlib"
```

---

### Task 4: TypeChecker Gradual (`check --ketat`) & Formatter Atomik (`rapikan`)

**Files:**
- Create: `native_cli/mohede_checker.hpp`
- Create: `native_cli/mohede_fmt.hpp`

**Interfaces:**
- Consumes: `mohede_ast.hpp`, `mohede_lexer.hpp`, `mohede_parser.hpp`, `resolve_import_path` (`mohede_vm.hpp`).
- Produces:
  - `struct TypeDiag { std::string message; int line; int col; };`
  - `check_program_strict(const Program& prog, const std::string& sourcePath = "") -> std::vector<TypeDiag>`
  - `format_mohede_source(const std::string& source) -> std::string`
  - `braces_balanced(const std::string& text) -> bool`
  - `run_format_command(const std::filesystem::path& target, bool cekOnly) -> int` (atomik: parse & format semua file di memori dulu sebelum menulis ke disk; melempar `NeedsPythonFallback` sebelum menulis satu pun file jika ada file Python-only)

- [ ] **Step 1: Implementasikan `native_cli/mohede_checker.hpp`**

Paritas penuh dengan subset inti [mohede/typechecker.py](file:///D:/bahasa_baru/mohede/typechecker.py) saat `--ketat`:
- Scope-aware undefined variable checking (termasuk semua builtin/modul bawaan & variabel `ForIn`/`ForRange`/`Try`/`MatchPattern::Bind`/`ClassDecl`/`Import`).
- Penolakan mutasi konstanta `tetap`.
- Normalisasi tipe (`bulat`/`pecahan`/`angka`/`teks`/`logika`/`daftar`/`objek`/`kosong`/`tugas`/`semua`/`NamaKelas`/`Mod.Kelas`) & aturan assignability (`bulat` → `pecahan`/`angka`, subkelas `warisi` multi-level lintas file `impor`/`gunakan` → induk!).
- Validasi anotasi variabel (`buat x: bulat` tanpa nilai awal ditolak), parameter default, nilai `kembalikan`, return-path reachability (`jika`/`selainnya`, `coba`/`tangkap`, exhaustive `cocokkan`), arity fungsi & konstruktor kelas (`baru`/`init`/`constructor` & penolakan argumen pada kelas polos), operasi ilegal (`teks - angka`, tetap izinkan `daftar * bulat` & `bulat * daftar`), serta exhaustiveness `cocokkan` (`lainnya`, `pola _`, unconditional bind, `logika` `benar`+`salah`).

- [ ] **Step 2: Implementasikan `native_cli/mohede_fmt.hpp`**

Paritas 100% dengan `format_mohede_source` & `_braces_balanced` di [mohede.py](file:///D:/bahasa_baru/mohede.py):
- Indentasi 4-spasi untuk blok `{ ... }` **dan** blok Gaya Kertas (`jika ... maka`, `selama`, `ulangi ... kali`, `hitung ... sampai`, `untuk ... dari`, `tugas`, `kelas`, `coba`, `cocokkan` → dedent `selain jika`/`selainnya`/`tangkap` → dedent `selesai`/`akhir`, tidak salah mengindentasi 1-liner maupun raw/triple string).
- `run_format_command` bersifat **atomik**: kumpulkan semua file `*.mhd`, parse & format seluruhnya ke `vector<pair<path, string>>` di memori dulu — hanya tulis ke disk setelah seluruh file lulus validasi!

- [ ] **Step 3: Verifikasi `check --ketat` pada `08` & `09` + atomisitas `rapikan`**

Jalankan uji C++ bahwa:
- `check_program_strict` lulus (0 error) pada `examples/08_ketat_pola_native_oop.mhd` dan `examples/09_gaya_kertas_anak.mhd`, dan menolak `buat x: bulat = "salah"`, `tetap a = 1; a = 2`, `buat x: bulat`, dan `cocokkan` tidak lengkap.
- `format_mohede_source` idempoten pada `examples/09_gaya_kertas_anak.mhd` dan `run_format_command` pada folder campuran (file berantakan + file `tampilan`) melempar `NeedsPythonFallback` **tanpa mengubah file pertama**.

- [ ] **Step 4: Commit**

```powershell
git add native_cli/mohede_checker.hpp native_cli/mohede_fmt.hpp
git commit -m "feat(native_cli): add strict gradual typechecker and atomic Gaya Kertas formatter"
```

---

### Task 5: Transpiler `build` Mandiri, CLI `mohede_main.cpp`, Build `bin/mohede.exe`, & Launcher `jalan.kode`

**Files:**
- Create: `native_cli/mohede_build.hpp`
- Rewrite: `native_cli/mohede_main.cpp`
- Create: `native_cli/build_cli.ps1`
- Create: `jalan.kode.cmd`

**Interfaces:**
- Consumes: semua 6 header `native_cli/mohede_*.hpp`.
- Produces:
  - `build_standalone_exe(const std::filesystem::path& sourcePath, const std::filesystem::path& outExePath) -> void` di `mohede_build.hpp`
  - Binary `bin/mohede.exe` (terkompilasi `-O3 -std=c++23 -static -pthread`)
  - Launcher `D:\bahasa_baru\jalan.kode.cmd` (langsung aktif di Windows `PATH`)

- [ ] **Step 1: Implementasikan `native_cli/mohede_build.hpp`**

Transpiler AST → C++23 mandiri untuk `mohede.exe build`:
- Jalankan `scan_for_python_only_features` dulu (jika ada fitur transpiler khusus Python, lempar `NeedsPythonFallback` agar `jalan.kode build` tanpa `--tanpa-python` jatuh ke `python mohede.py build`).
- Emit kode C++23 dengan runtime boxed-`Value` kompak + loop `ForRange` unboxed `long long`, dukungan penuh Gaya Kertas, `cocokkan`, OOP `kelas`/`warisi`/`ini`/`induk`/`adalah`, kontrak `syarat`/`jamin`, multi-file `impor` (inline/bundled saat compile), `Berkas`, `Waktu`, `JSON`, `Kripto.sha256`.
- Tulis file `.cpp` sementara ke direktori `.mohede_build/native-<pid>/` lokal, panggil `g++ -O3 -std=c++23 -static -pthread -o <outExe> <tmp.cpp>`, bersihkan direktori sementara di akhir (termasuk saat gagal).

- [ ] **Step 2: Tulis ulang `native_cli/mohede_main.cpp`, `native_cli/build_cli.ps1`, dan `jalan.kode.cmd`**

- `mohede_main.cpp`:
  - Atur UTF-8 console di Windows (`SetConsoleOutputCP(CP_UTF8)` & `SetConsoleCP(CP_UTF8)`).
  - Parsing flag global `--tanpa-python` (juga honor env `MOHEDE_NO_PYTHON=1`).
  - Smart default ketika dipanggil **tanpa argumen** (`jalan.kode`):
    1. Baca `mohede.toml` di CWD (`[proyek] entry = "..."`) jika ada.
    2. Cek `utama.mhd`, lalu `main.mhd`, lalu `index.mhd`.
    3. Hitung file `*.mhd` di CWD: jika tepat 1 → jalankan; jika >1 → tampilkan daftar file `.mhd` dan contoh `jalan.kode <namafile.mhd>` lalu exit `1`; jika 0 → buka **REPL interaktif**.
  - Subcommand lengkap: `version`/`versi`/`--version`/`-v`, `help`/`bantuan`/`--help`/`-h`, `run`/`jalankan`, `check`/`periksa` (`--ketat`), `rapikan`/`fmt` (`--cek`), `build` (`-o`), `repl`, `bench`, serta meneruskan subcommand khusus Python (`dev`, `uji`, `init`, `paket`, `tambah`, `lepas`, `rekam`, `putar`, `lsp`) lewat helper `exec_python_fallback(...)` (menolak bersih bila `--tanpa-python`).
  - Tangkap `NeedsPythonFallback` pada `run`, `check`, `rapikan`, `build`: jika `--tanpa-python` cetak pesan ramah + exit `1`; jika tidak, jalankan `python <root>/mohede.py <args>` dan teruskan exit code apa adanya!
- `native_cli/build_cli.ps1`: skrip 1-perintah untuk membangun `bin/mohede.exe` (`g++ -O3 -std=c++23 -static -pthread -o bin\mohede.exe native_cli\mohede_main.cpp -lpsapi`).
- `jalan.kode.cmd` di root `D:\bahasa_baru\`:
  ```bat
  @echo off
  if exist "%~dp0bin\mohede.exe" (
      "%~dp0bin\mohede.exe" %*
  ) else (
      python "%~dp0mohede.py" %*
  )
  ```

- [ ] **Step 3: Bangun `bin/mohede.exe` & uji langsung `jalan.kode` di PowerShell 5.1 dan CMD**

Jalankan:
```powershell
powershell -ExecutionPolicy Bypass -File D:\bahasa_baru\native_cli\build_cli.ps1
jalan.kode versi
jalan.kode examples\09_gaya_kertas_anak.mhd
cmd /c "jalan.kode examples\09_gaya_kertas_anak.mhd"
```
Expected: `bin/mohede.exe` terkompilasi 0 error, `jalan.kode versi` mencetak `Mohede 2.2.0 (Native Standalone C++23)`, dan `09_gaya_kertas_anak.mhd` berjalan mulus di PowerShell & CMD!

- [ ] **Step 4: Commit**

```powershell
git add native_cli/mohede_build.hpp native_cli/mohede_main.cpp native_cli/build_cli.ps1 jalan.kode.cmd
git commit -m "feat(native_cli): complete standalone bin/mohede.exe toolchain and jalan.kode launcher"
```

---

### Task 6: Suite Uji TDD `tests/test_native_cli.py`, Sinkronisasi Dokumentasi, Verifikasi Penuh & Push

**Files:**
- Create: `tests/test_native_cli.py`
- Modify: `README.md`
- Modify: `vscode-mohede/README.md`
- Modify: `AGENTS.md`

**Interfaces:**
- Consumes: `bin/mohede.exe`, `jalan.kode.cmd`, `native_cli/build_cli.ps1`, `mohede.py`.
- Produces: suite TDD lengkap `tests/test_native_cli.py` + dokumentasi terbarui.

- [ ] **Step 1: Tulis `tests/test_native_cli.py` mencakup seluruh kriteria spec & 5 item Review Focus**

Kasus uji wajib di `tests/test_native_cli.py`:
1. `test_compile_dan_versi_standalone`: memastikan `bin/mohede.exe` ada (atau bangun lewat `g++` jika belum), `bin/mohede.exe versi` → `Mohede 2.2.0`, dan **tanpa** dependensi Python (`--tanpa-python`).
2. `test_paritas_contoh_inti_tanpa_python`: output `bin/mohede.exe run --tanpa-python` **identik byte-for-byte** dengan `python mohede.py run --interpret` untuk `01_dasar.mhd`, `05_benchmark_kecepatan.mhd`, `08_ketat_pola_native_oop.mhd`, dan `09_gaya_kertas_anak.mhd`.
3. `test_utf8_bom_crlf_dan_gaya_kertas_lengkap`: file ber-BOM + CRLF dengan `tanya` (mock stdin), `hitung` naik/turun/langkah, `untuk i dari 1..4`, perbandingan alami, `syarat`/`jamin`, `cocokkan` OR-bind & guard, dan 0 bentrokan keyword (`tulis adalah(h, Hewan)`).
4. `test_check_ketat_dan_rapikan_atomik`: `check --ketat --tanpa-python` lulus pada `08` & `09` dan menolak tipe salah/mutasi `tetap`/uninit/incomplete `cocokkan`; `rapikan --tanpa-python` pada folder campuran (1 file berantakan + 1 file `tampilan`) menolak **tanpa memodifikasi file pertama** (atomik!), dan `rapikan` tanpa `--tanpa-python` berhasil lewat fallback!
5. `test_fallback_statis_tanpa_side_effect_ganda_dan_shadowing`:
   - Skrip `tulis "SEKALI"; buat db = BasisData.buka(":memory:"); tulis "OK"` dijalankan via `bin/mohede.exe` hanya mencetak `"SEKALI"` **tepat 1 kali** (0 duplikasi side-effect!), dan ditolak bersih dengan `--tanpa-python`.
   - Skrip `buat Layanan = { ok: 42 }; tulis Layanan.ok` berjalan **100% di `--tanpa-python`** (shadowing tidak memicu fallback!).
6. `test_build_exe_mandiri_tanpa_python`: `bin/mohede.exe build --tanpa-python examples/09_gaya_kertas_anak.mhd -o <tmp.exe>` menghasilkan `.exe` yang berjalan mandiri dengan output identik dan 0 sisa di `.mohede_build/`.
7. `test_jalan_kode_powershell_cmd_dan_smart_entry`:
   - `jalan.kode examples\09_gaya_kertas_anak.mhd` lulus di PowerShell & CMD.
   - `jalan.kode` tanpa argumen di folder dengan `mohede.toml` (`entry`), folder dengan `utama.mhd`, folder dengan tepat 1 file `*.mhd`, folder dengan >1 file `*.mhd` (pesan ramah), dan folder kosong (REPL menerima `1 + 2\nkeluar\n` → `3`).

- [ ] **Step 2: Perbarui dokumentasi (`README.md`, `vscode-mohede/README.md`, `AGENTS.md`)**

Tambahkan bagian singkat **Menjalankan Langsung dengan `jalan.kode` (100% Mandiri Tanpa Python)** di `README.md`, `vscode-mohede/README.md` (tetap menjaga seluruh string assertion di `tests/test_v3.py`), dan tabel arsitektur `native_cli/` + `jalan.kode.cmd` di `AGENTS.md`. Kemas ulang `vscode-mohede/mohede-2.2.0.vsix` & pasang `--force` bila `vscode-mohede/README.md` berubah.

- [ ] **Step 3: Jalankan verifikasi penuh seluruh proyek**

```powershell
python mohede.py version
bin\mohede.exe versi
node --check vscode-mohede\extension.js
node --check vscode-mohede\languageData.js
python -m unittest discover -s tests -v
```
Expected: 100% seluruh unit test (153 lama + seluruh test baru di `test_native_cli.py`) lulus (`OK`) dan `LEFTOVER_MOHE_BUILD=0`.

- [ ] **Step 4: Commit**

```powershell
git add tests/test_native_cli.py README.md vscode-mohede/README.md vscode-mohede/mohede-2.2.0.vsix AGENTS.md
git commit -m "test(native_cli): add full parity & jalan.kode TDD suite and update docs"
```

# Mohede v2.1.0 (Jalur A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline execution explicitly requested by user) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver Mohede v2.1.0 with Static Type Checker (`mohede check --ketat` + LSP), Native C++23 Unboxed Primitives (`int64_t`/`double`/`bool` for explicit annotations + inferred pure-primitive local loops), Pattern Matching (`cocokkan`), Native multi-file `impor`/`gunakan` + `kelas`/`warisi`/`ini`/`induk`/`adalah` OOP + `JSON`/`Kripto.sha256`, honest non-collapsible benchmark comparison, and full 4-layer sync (`vscode-mohede/mohede-2.1.0.vsix`).

**Architecture:** Extract shared module-path resolution (`mohede/module_resolver.py`) used by interpreter, typechecker, transpiler, and LSP. Extend lexer/AST/parser for typed parameters (`nama: tipe`), preserved `return_type`, dotted class type names (`Mod.Kelas`), and `cocokkan` (`MatchExpr`). Add `mohede/typechecker.py` (gradual typing) wired into `mohede check --ketat` and `mohede/lsp.py`. Upgrade `mohede/transpiler.py` with multi-file bundling, native `ObjekKelasMohede` OOP, native `JSON`/`Kripto.sha256`, native `cocokkan`, and an unboxed typed specialization pass (`_analyze_unboxed`) that emits raw `long long`/`double`/`bool` code alongside `Nilai` wrappers.

**Architecture Diagram:**

```mermaid
graph TD
    SRC[".mhd + impor/gunakan"] --> LEX["mohede/lexer.py (MATCH, DOTDOT, PIPE)"]
    LEX --> PARSE["mohede/parser.py + ast_nodes.py"]
    PARSE --> RES["mohede/module_resolver.py"]
    PARSE --> TC["mohede/typechecker.py"]
    RES --> TC
    TC --> CLI["mohede.py (check --ketat, bench)"]
    TC --> LSP["mohede/lsp.py"]
    PARSE --> INTERP["mohede/interpreter.py"]
    RES --> INTERP
    PARSE --> TRANS["mohede/transpiler.py"]
    RES --> TRANS
    TRANS --> EXE["Standalone C++23 .exe (-O3 -march=native -flto)"]
```

**Tech Stack:** Python 3.10+ stdlib only (zero `pip` dependencies), MinGW-w64 `g++` C++23 (`-O3 -march=native -flto -pthread`), Node.js + `@vscode/vsce`, VS Code CLI.

**Spec:** [2026-12-11-mohede-v210-jalur-a-design.md](file:///D:/bahasa_baru/docs/superpowers/specs/2026-12-11-mohede-v210-jalur-a-design.md)

## Global Constraints

- Zero external Python dependencies in `mohede/` and `mohede.py` (stdlib only).
- Primary syntax 100% Bahasa Indonesia (`cocokkan`, `pola`, `lainnya`, `bulat`, `pecahan`, `logika`, `kosong`).
- `pola` and `lainnya` MUST remain contextual inside `cocokkan { ... }` so existing variables named `pola` or `lainnya` never break.
- Strict Native C++23 vs Interpreter parity (including `5 / 2 == 2.5`, `-1 % 5 == 4`, `cekTipe` on `kosong`/`tugas`/`kelas`, `tipe(inst) == NamaKelas`, `teks(inst) == "<NamaKelas>"`).
- Full 4-layer sync to version `2.1.0` with zero warnings from `@vscode/vsce package` and 100% passing unit tests (`python -m unittest discover -s tests -v`).

## Review Focus

- `...` spread inside list/map literals MUST NOT be broken by the new `..` range token, and `||` logical OR MUST NOT be broken by the new `|` pattern OR token.
- `buat pola = "abc"; buat lainnya = 1` outside `cocokkan` MUST continue to parse and run cleanly.
- `cocokkan` used as a statement with `kembalikan`/`berhenti`/`lanjut` inside a block arm MUST execute control flow natively (and not silently return from an inner C++ lambda).
- Unboxed C++23 integer loops MUST preserve Mohede division (`/` returns float) and Python floored modulo (`-1 % 5 == 4`) and throw on division/modulo by zero.
- Multi-file native `impor`/`gunakan` with circular imports or interpreter-only modules (`Layanan`/`BasisData`) MUST report circular-import error or cleanly fall back via `UnsupportedFeature`.

---

### Task 1: Shared Module Resolver, Lexer/AST/Parser Extensions & Interpreter Parity

**Files:**
- Create: `mohede/module_resolver.py`
- Modify: `mohede/lexer.py`, `mohede/ast_nodes.py`, `mohede/parser.py`, `mohede/interpreter.py`
- Test: `tests/test_v210.py` (`TestParserDanInterpreterV210`)

**Interfaces:**
- Produces:
  - `mohede.module_resolver.resolve_import_path(raw_path: str, current_dir: Path, cwd: Optional[Path] = None) -> Tuple[Optional[Path], List[Path]]`
  - `ast.MatchPattern(kind, value, line, col)`, `ast.MatchArm(patterns, guard, body, body_is_block, is_default, line, col)`, `ast.MatchExpr(subject, arms, line, col)`
  - `ast.FnDecl` & `ast.Lambda`: optional `param_types: Dict[str, Optional[str]]`, `return_type: Optional[str]`
  - `Interpreter._check_type(value, type_name_raw, node, env=None)` supporting `kosong`/`tugas`/class names (`Mod.Kelas`), plus `Environment.var_types` checked on `assign()` and `_call_function_sync()` checking `param_types` & `return_type`.

- [ ] **Step 1:** Write failing TDD tests in `tests/test_v210.py` covering `cocokkan` (literal, OR `|`, range `..`, bind + `jika` guard, block arm value, `lainnya`, statement `kembalikan`/`berhenti`), contextual `buat pola = 1; buat lainnya = 2`, spread `...` + `||` non-regression, typed params/return (`tugas f(a: bulat, b: pecahan): teks`), `Mod.Kelas` type annotation & `warisi`, runtime reassignment type error (`buat x: bulat = 1; x = "a"`), and `asinkron tugas f(): bulat`.
- [ ] **Step 2:** Run `python -m unittest tests.test_v210.TestParserDanInterpreterV210 -v` and confirm RED.
- [ ] **Step 3:** Create `mohede/module_resolver.py`; update `mohede/lexer.py` (`"cocokkan": "MATCH"`, `".."`: `DOTDOT` after `"..."`, `"|"`: `PIPE` after `"||"`), `mohede/ast_nodes.py`, `mohede/parser.py` (dotted `_parse_optional_type`, `parse_params_typed`, `return_type` capture, dotted `warisi`, `parse_match`), and `mohede/interpreter.py` (`_exec_import` using `resolve_import_path`, `MatchExpr` eval, `var_types` on `Environment`, extended `_check_type` & `_call_function_sync`).
- [ ] **Step 4:** Run `python -m unittest tests.test_v210.TestParserDanInterpreterV210 -v` and verify GREEN.

---

### Task 2: Static Type Checker (`mohede/typechecker.py`) + CLI `--ketat` + LSP Diagnostics

**Files:**
- Create: `mohede/typechecker.py`
- Modify: `mohede.py` (`cmd_check` + CLI parser `--ketat`/`--strict`), `mohede/lsp.py` (`_diagnostics` + `KEYWORDS` + `_resolve_import_alias`)
- Test: `tests/test_v210.py` (`TestTypeCheckerDanLspV210`)

**Interfaces:**
- Consumes: `ast.FnDecl.param_types`, `ast.FnDecl.return_type`, `ast.MatchExpr`, `mohede.module_resolver.resolve_import_path`.
- Produces:
  - `TypeDiagnostic(message: str, line: int, col: int, length: int = 1, severity: int = 1)`
  - `check_program(program, filename="<input>", source="", strict=True, source_path=None) -> List[TypeDiagnostic]`

- [ ] **Step 1:** Write failing TDD tests in `tests/test_v210.py` covering:
  - Gradual typing: `buat x = 5; x = "ok"` passes BOTH `strict=True` and `strict=False`; all `examples/01..07` pass `mohede check --ketat` with 0 errors!
  - Type errors caught in both modes: `buat x: bulat = "a"`, `buat x: bulat = 1; x = "a"`, `tetap K = 1; K = 2`, wrong argument type/arity, wrong `kembalikan` type, invalid operator `"a" - 2`, unknown class field read/method call on `kelas` (while idiomatic `ini.nama = nama` in `baru()` is recognized!), `asinkron tugas f(): bulat` -> `tunggu f()` typed `bulat`, `Mod.Kelas` imported signature check.
  - Strict-only checks: unresolved `impor` path errors in `--ketat` (ignored in LSP); non-exhaustive `cocokkan` assigned to `: teks` errors in `--ketat`.
  - LSP server publishes static type mismatch diagnostics on annotated files with 0 false positives on untyped files.
- [ ] **Step 2:** Run `python -m unittest tests.test_v210.TestTypeCheckerDanLspV210 -v` and confirm RED.
- [ ] **Step 3:** Implement `mohede/typechecker.py`, wire `--ketat`/`--strict` into `mohede.py:cmd_check`, and integrate `check_program(..., strict=False)` + `cocokkan` into `mohede/lsp.py`.
- [ ] **Step 4:** Run `python -m unittest tests.test_v210.TestTypeCheckerDanLspV210 -v` and verify GREEN.

---

### Task 3: Native C++23 Unboxed Typed Specialization + Native `cocokkan`

**Files:**
- Modify: `mohede/transpiler.py`
- Test: `tests/test_v210.py` (`TestNativeUnboxedDanMatchV210`)

**Interfaces:**
- Consumes: `ast.FnDecl.param_types`, `ast.FnDecl.return_type`, `ast.MatchExpr`.
- Produces:
  - `transpile_program(program, source_path=None, enable_unbox=True) -> str`
  - Unboxed C++ functions (`static long long f_<name>__u(...)` / `double` / `bool`) + `Nilai` wrappers, unboxed pure-primitive local/loop variables (explicitly annotated + safely inferred local), `ns_mod_i64` / `ns_div_i64` helpers, runtime `cekTipe` on non-unboxed typed functions + `kosong`/`tugas` checks, and native `cocokkan` (both expression IIFE and direct statement `if/else if` supporting `kembalikan`/`berhenti`/`lanjut`).

- [ ] **Step 1:** Write failing TDD tests in `tests/test_v210.py`:
  - Static C++ codegen checks: `tugas fib(n: bulat): bulat` generates `long long f_fib__u(long long` with direct unboxed recursive call `f_fib__u(`; unannotated pure-integer local loop generates `long long` unboxed loop vars; `enable_unbox=False` keeps `Nilai` boxed.
  - Compiled native `.exe` execution & exact interpreter parity: unboxed `fib(30)`, non-collapsible modular loop `(acc * 31 + i) % 1000000007`, negative modulo `-1 % 5 == 4`, float division `5 / 2 == 2.5`, div-by-zero caught by `coba/tangkap`, typed `: pecahan` / `: logika` functions, runtime `cekTipe` rejection on non-unboxed typed function & typed reassignment, and full `cocokkan` (literal, `|`, `..`, bind+guard, block arm value, statement `kembalikan` & loop `berhenti`).
- [ ] **Step 2:** Run `python -m unittest tests.test_v210.TestNativeUnboxedDanMatchV210 -v` and confirm RED.
- [ ] **Step 3:** Implement `_analyze_unboxed`, unboxed function/variable/expression codegen, extended `cekTipe`, and native `MatchExpr` codegen in `mohede/transpiler.py`.
- [ ] **Step 4:** Run `python -m unittest tests.test_v210.TestNativeUnboxedDanMatchV210 -v` and verify GREEN.

---

### Task 4: Native Multi-File `impor`/`gunakan`, Native `kelas` OOP, Native `JSON` & `Kripto.sha256`

**Files:**
- Modify: `mohede/transpiler.py`, `mohede.py` (pass `source_path` in `cmd_build` / `cmd_run`)
- Test: `tests/test_v210.py` (`TestNativeOopImporJsonKriptoV210`)

**Interfaces:**
- Consumes: `mohede.module_resolver.resolve_import_path`.
- Produces:
  - Native C++ `ObjekKelasMohede` (`tagEkstra = 3`), `kelasIndukMap`, `ns_adalah`, native constructor/method dispatch with `ini` & `induk`, `cekTipe` class inheritance check.
  - Multi-file `impor`/`gunakan` bundler in `Transpiler` with circular-import detection and clean `UnsupportedFeature` fallback for interpreter-only imported modules.
  - Native `JSON.urai`/`JSON.teks` (with optional `rapi` indent) and `Kripto.sha256` (`Crypto.sha256`).

- [ ] **Step 1:** Write failing TDD tests in `tests/test_v210.py`:
  - Build & execute a multi-file native `.exe` that imports a local `.mhd` helper AND a `paket_mohede/` package via `gunakan`, defines `kelas Hewan` + `kelas Kucing warisi Hewan` (with default fields, `baru`, `induk.baru`, method override, `induk.metode`, dynamic field mutation, `tipe(k) == "Kucing"`, `teks(k) == "<Kucing>"`, `adalah(k, Hewan) == true`, `cekTipe` on `: Hewan`), calls `JSON.urai` / `JSON.teks` (compact & pretty), and verifies `Kripto.sha256("mohede")` matches Python's `hashlib.sha256(b"mohede").hexdigest()` — verifying 100% identical stdout against interpreter!
  - Circular import raises `MohedeError`; importing a file using `Layanan` raises `UnsupportedFeature` cleanly.
- [ ] **Step 2:** Run `python -m unittest tests.test_v210.TestNativeOopImporJsonKriptoV210 -v` and confirm RED.
- [ ] **Step 3:** Implement multi-file bundler, native OOP (`ObjekKelasMohede` + constructors/methods/inheritance/`induk`/`adalah`), native `JSON.urai`/`JSON.teks`, and pure-C++23 `Kripto.sha256` in `mohede/transpiler.py`, and pass `source_path` from `mohede.py`.
- [ ] **Step 4:** Run `python -m unittest tests.test_v210.TestNativeOopImporJsonKriptoV210 -v` and verify GREEN.

---

### Task 5: Honest Unboxed Benchmark (`mohede bench`), Example `08`, and 4-Layer Sync to v2.1.0

**Files:**
- Modify: `mohede/__init__.py` (`"2.1.0"`), `mohede.py` (`cmd_bench` section `[4. Mode Ketat Unboxed C++23 vs Python 3]` with non-collapsible LCG loop + typed `fib` + boxed vs unboxed comparison)
- Create: `examples/helper_vektor.mhd`, `examples/08_ketat_pola_native_oop.mhd`
- Modify: `vscode-mohede/package.json`, `vscode-mohede/syntaxes/mohede.tmLanguage.json`, `vscode-mohede/languageData.js`, `vscode-mohede/snippets/mohede.json`, `vscode-mohede/README.md`, `vscode-mohede/CHANGELOG.md`, `README.md`
- Modify: `tests/test_v201.py` (keep version sync assertion compatible with `>= 2.0.1` / `__version__`), `tests/test_v210.py` (`TestBenchmarkContohDanEkstensiV210`)

- [ ] **Step 1:** Write failing TDD tests in `tests/test_v210.py` verifying:
  - `__version__ == "2.1.0"`, `package.json["version"] == "2.1.0"`, `mohede-2.1.0.vsix` exists.
  - `examples/08_ketat_pola_native_oop.mhd` passes `mohede check --ketat`, runs via interpreter AND builds/runs as native `.exe` with identical output.
  - `mohede bench --cepat` displays `[4. Mode Ketat Unboxed C++23]` with real speedup over Python 3 and non-zero honest execution time.
  - Node.js checks on `vscode-mohede/languageData.js` & `mohede.tmLanguage.json`: zero false positives on ALL `examples/*.mhd` (including `08`), `cocokkan`/`pola`/`lainnya` recognized in grammar/completions/hover/diagnostics, typed params `tugas f(a: bulat): bulat` parsed cleanly without false positives.
- [ ] **Step 2:** Bump versions, add `examples/helper_vektor.mhd` & `examples/08_ketat_pola_native_oop.mhd`, upgrade `cmd_bench`, update `vscode-mohede/*` + `README.md`, and adjust `tests/test_v201.py` version check.
- [ ] **Step 3:** Package `vscode-mohede/mohede-2.1.0.vsix` via `npx --yes @vscode/vsce package` (0 warnings) and install via `code --install-extension vscode-mohede\mohede-2.1.0.vsix --force`.
- [ ] **Step 4:** Run ALL mandatory verification commands fresh:
  - `python mohede.py version`
  - `node --check vscode-mohede\extension.js`
  - `node --check vscode-mohede\languageData.js`
  - `python mohede.py bench --cepat`
  - `python -m unittest discover -s tests -v`
  Verify 100% green and 0 leftover temp/build files.

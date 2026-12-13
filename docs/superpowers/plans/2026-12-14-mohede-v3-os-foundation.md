# Mohede v3.0.0 — Fondasi Sistem Operasi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade Mohede (`d:\bahasa_baru`) from v2.6.0 to v3.0.0 with a hardened dual-profile architecture (`profil aplikasi` + freestanding bare-metal `profil inti`), complete systems type system & static ownership/safety checker, Typed IR (`--dump-ir`, `--laporan-stack`), real zero-runtime freestanding compiler (`-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only`), real compiled OS kernel/allocator/FFI modules verified via `nm`/`objdump`/C-ABI execution, multi-language systems benchmarks, native C++23 CLI v3.0.0, and full 4-layer sync (VS Code `.vsix`, docs, formal spec, tests).

**Architecture:** Preserve 100% backwards compatibility for `profil aplikasi` while fixing its critical correctness/memory/performance defects (arena leak, O(N²) map, recursion SIGSEGV, >INT64_MAX silent float corruption, unbounded build cache, strict checker gaps). Add a dedicated, clean, zero-dependency `profil inti` compiler pipeline (`lexer` → `parser` → `inti_checker` → `ir` → `inti_compiler`) emitting pure freestanding C++23 with zero libc/STL/exceptions/RTTI/red-zone/SSE, compiled via GCC/binutils into verifiable `.o`/`.a`/`.bin`/C-ABI executables.

**Architecture Diagram:**

```mermaid
graph TD
    SRC[".mhd Source"] --> LEX["Lexer (Python + C++23)\n0x/0b/0o, suffixes, bitwise, +%/ -%/ *%, @, ::, ->"]
    LEX --> PARSE["Parser + AST\nTypeExpr, struktur, gabungan, enum, bahaya, tunda, rakitan, statis, eksternal, @attrs"]
    PARSE -->|profil aplikasi| APP["typechecker.py + interpreter.py + transpiler.py\n+ native_cli (VM/Build O1 Map & DepthGuard)"]
    PARSE -->|profil inti| CHECK["mohede/inti_checker.py\nE001-E012: Types, Bahaya, DefInit, Move, Escape, Exhaustive, Comptime"]
    CHECK --> IR["mohede/ir.py\nTyped Systems IR, Exact C/Packed Layout, --dump-ir, --laporan-stack"]
    IR --> CC["mohede/inti_compiler.py\nFreestanding C++23 Emitter + GCC Freestanding Driver"]
    CC --> BIN["Bare-Metal .o (nm -u = 0) | .a | .bin | C-ABI Interop Exe"]
```

**Tech Stack:** Python 3.10+ stdlib only (`mohede/`), C++23 MinGW-w64 GCC 14 (`native_cli/`, freestanding backend), `ld`/`ar`/`nm`/`objdump`/`objcopy`, Node.js & `@vscode/vsce` (`vscode-mohede/`), `rustc` & `gcc`/`g++` (systems benchmarks).

**Spec:** [2026-12-14-mohede-v3-os-foundation-design.md](file:///d:/bahasa_baru/docs/superpowers/specs/2026-12-14-mohede-v3-os-foundation-design.md)

## Global Constraints

- Zero external Python dependencies in `mohede/` and `mohede.py` (Python stdlib only).
- All new systems keywords (`struktur`, `gabungan`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `ekspor`, `statis`, `volatil`, `atomik`, `pindah`) MUST remain contextual `IDENT` tokens (NOT hard reserved keywords in `KEYWORDS`), preserving zero breakage for `Layanan.statis(...)` and existing user identifiers.
- Primary syntax is 100% natural Bahasa Indonesia.
- Zero fake/hardcoded kernel templates in `profil inti`: all generated machine code must compile directly from `.mhd` source.
- Freestanding purity: `profil inti` emits zero libc/STL/heap/exception/RTTI dependencies, never passes `-march=native`, passes `-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only -fno-stack-protector -fno-asynchronous-unwind-tables`, and compiles standalone kernel modules with 0 undefined symbols (`nm -u` empty).
- Backwards compatibility: all 195 existing unit tests remain passing (with `test_v3.py` version updated to `3.0.0`).
- 4-layer sync required: Engine (`mohede/` + `native_cli/`/`bin/mohede.exe`), VS Code extension (`vscode-mohede/` + `mohede-3.0.0.vsix`), Docs (`README.md`, `AGENTS.md`, `docs/spesifikasi_mohede_v3_inti.md`, `examples/`), and Tests (`tests/`).

## Review Focus

- `Layanan.statis(...)` and existing `cocokkan` `pola 1 | 2 => ...` MUST NOT break when bitwise `|` and contextual `statis`/`enum`/`struktur` are added.
- Integer literals > `INT64_MAX` (e.g. `0xFFFFFFFF80000000u64` vs `18446744073709551615` vs `99999999999999999999999`): unsigned 64-bit literals with `u64`/`usize` suffix (or hex in `profil inti`) must preserve all 64 bits accurately; out-of-range literals must fail with a clear Indonesian lexical error instead of silently turning into `double`.
- `profil inti` negative safety gates MUST actually reject invalid programs at compile time (not silently pass or fall back to interpreter): deref outside `bahaya`, use-after-move on `@milik`, stack reference escape `kembalikan &lokal`, non-exhaustive `cocokkan` on `enum`, uninitialized variable read, dynamic `semua` / `kelas` usage.
- Generated freestanding `.o` files MUST have 0 unresolved symbols in `nm -u`, 0 `xmm`/`ymm` instructions in `objdump -d`, and 0 `__cxa_`/`_Unwind_` references.
- Rebuilding `bin/mohede.exe` via `native_cli/build_cli.ps1` MUST compile with zero warnings under `-Wall -Wextra` and keep all `test_native_cli.py` and `test_v260.py` tests passing.

---

### Task 1: Core Engine Hardening, Bug Fixes, & Systems Lexer/Operator Foundation

**Files:**
- Modify: `mohede/lexer.py`
- Modify: `mohede/parser.py`
- Modify: `mohede/interpreter.py`
- Modify: `mohede/transpiler.py`
- Modify: `mohede/typechecker.py`
- Modify: `mohede.py`
- Modify: `native_cli/mohede_lexer.hpp`
- Modify: `native_cli/mohede_ast.hpp`
- Modify: `native_cli/mohede_parser.hpp`
- Modify: `native_cli/mohede_vm.hpp`
- Modify: `native_cli/mohede_build.hpp`
- Modify: `native_cli/mohede_checker.hpp`
- Create: `tests/test_v30_core_fixes.py`

**Interfaces:**
- Produces:
  - `Token` in `mohede/lexer.py` with optional `suffix: Optional[str] = None` (default `None`) and token types `AMP`, `CARET`, `TILDE`, `SHL`, `SHR`, `AMP_ASSIGN`, `PIPE_ASSIGN`, `CARET_ASSIGN`, `SHL_ASSIGN`, `SHR_ASSIGN`, `WRAP_PLUS`, `WRAP_MINUS`, `WRAP_STAR`, `AT`, `COLONCOLON`, `THIN_ARROW`.
  - `TT` enum entries in `native_cli/mohede_lexer.hpp` matching the same operators/punctuation plus `0x`/`0b`/`0o` integer parsing and out-of-range rejection.
  - Insertion-ordered O(1) `OrderedMap` backing `ValueMap` in `native_cli/mohede_ast.hpp` and `native_cli/mohede_build.hpp`.
  - Recursion depth guard (max 1024) in `mohede/transpiler.py`, `native_cli/mohede_vm.hpp`, and `native_cli/mohede_build.hpp`.
  - Leak-free RAII `Nilai::daftar` / `Nilai::peta` / `FnPtr` in `mohede/transpiler.py`.
  - `mohede bersih` CLI subcommand + automatic `.mohede_build/` cache pruning + clean fallback error reporting in `mohede.py`.

- [ ] **Step 1: Write failing tests in `tests/test_v30_core_fixes.py`**
  Test cases:
  1. `test_hex_bin_oct_and_suffix_literals`: verifies `0xFF`, `0xDEAD_BEEF`, `0b1010_0101`, `0o755`, `255u8`, `0xB8000u64` lex and evaluate identically across Python interpreter, transpiler, and native CLI VM/build; verifies `999999999999999999999999999` raises lexical error (never silent float in native CLI).
  2. `test_bitwise_and_shift_precedence`: verifies `&`, `|`, `^`, `~`, `<<`, `>>`, compound `&=`, `|=`, `^=`, `<<=`, `>>=`, AND verifies `flags & 0x0F == 0x05` evaluates `(flags & 0x0F) == 0x05` AND verifies `cocokkan x { pola 1 | 2 => "ok" lainnya => "no" }` still works!
  3. `test_wrapping_arithmetic_parity`: verifies `9223372036854775807 +% 1 == -9223372036854775808`, `-9223372036854775808 -% 1 == 9223372036854775807`, `4611686018427387904 *% 2 == -9223372036854775808` identically across Python interpreter, `mohede.py build`, and `bin/mohede.exe`.
  4. `test_arena_no_memory_leak`: compiles and runs a program allocating 200,000 temporary 10-element lists in a loop via `mohede.py build`, asserting peak/final `memoriMB()` stays under 60 MB (previously leaked ~100–500 MB!).
  5. `test_recursion_guard_no_segfault`: runs recursive `f(5000)` in VM, `mohede.py build`, and `bin/mohede.exe build` — asserts non-zero clean exit with Indonesian recursion error message (NOT SIGSEGV / exit -11 / 3221225725!).
  6. `test_ordered_map_linear_scaling`: inserts & looks up 20,000 keys in `bin/mohede.exe run --tanpa-python` and asserts completion < 2.0 seconds and preserved insertion order.
  7. `test_cli_bersih_and_clean_fallback`: runs `python mohede.py bersih` and verifies `.mohede_build` cleanup and clean non-C++-dump fallback behavior.

- [ ] **Step 2: Run `python -m unittest tests.test_v30_core_fixes -v` to confirm tests fail**

- [ ] **Step 3: Implement lexer, parser, interpreter, transpiler, typechecker, CLI `bersih`, and native_cli upgrades**
  - Update `mohede/lexer.py` & `native_cli/mohede_lexer.hpp`: `0x`/`0b`/`0o` + `_` + type suffixes + reject integer overflow (do not convert int > `INT64_MAX` to float silently; allow up to `UINT64_MAX` when `u64`/`usize` suffix or `0x`/`0b`/`0o` literal) + new operators (`&`, `^`, `~`, `<<`, `>>`, `&=`, `|=`, `^=`, `<<=`, `>>=`, `+%`, `-%`, `*%`, `@`, `::`, `->`).
  - Update `mohede/parser.py` & `native_cli/mohede_parser.hpp`: parse bitwise (`|`, `^`, `&`), shift (`<<`, `>>`) ABOVE comparison (`< <= > >=`), wrapping (`+%`, `-%`, `*%`) at additive/multiplicative levels, unary `~`, and bitwise compound assignments. Keep `cocokkan` `pola 1 | 2` intact.
  - Update `mohede/interpreter.py`, `mohede/transpiler.py`, `mohede/typechecker.py`, `native_cli/mohede_vm.hpp`, `native_cli/mohede_build.hpp`, `native_cli/mohede_checker.hpp`: execute & typecheck all bitwise/shift/wrapping ops consistently.
  - Fix `mohede/transpiler.py`: use proper `std::make_shared` RAII reclamation on `Nilai::daftar`/`Nilai::peta`/`FnPtr` (eliminating the `PembebasArena` leak) + add `KedalamanRekursiGuard` (max 1024) to generated user functions.
  - Fix `native_cli/mohede_ast.hpp` & `native_cli/mohede_build.hpp`: replace linear `ValueMap` (`vector<pair<string, Value>>`) with an `OrderedValueMap` (keeping `vector<pair<string, Value>>` + `unordered_map<string, size_t>` index for O(1) lookup/update while preserving iteration order and vector-compatible methods!) + add `DepthGuard` (max 1024) in `mohede_vm.hpp` and `mohede_build.hpp`.
  - Update `mohede.py`: add `bersih` (`clean`) subcommand, prune `.mohede_build/` when > 64 MB, and format native compilation fallback messages cleanly without dumping raw C++ templates (unless `--debug-cpp`).
  - Rebuild `bin/mohede.exe` with `native_cli/build_cli.ps1` (verify 0 warnings!).

- [ ] **Step 4: Run `python -m unittest tests.test_v30_core_fixes tests.test_v260 tests.test_native_cli -v` and verify ALL pass**

- [ ] **Step 5: Commit Task 1**

---

### Task 2: Systems AST, Rich `TypeExpr`, Attributes, & Systems Parser

**Files:**
- Modify: `mohede/ast_nodes.py`
- Modify: `mohede/parser.py`
- Create: `tests/test_v30_systems_frontend.py`

**Interfaces:**
- Consumes: Task 1 tokens (`AT`, `COLONCOLON`, `THIN_ARROW`, `AMP`, `STAR`, `SEMI`, `LBRACK`, `RBRACK`, `LT`, `GT`, `AS`, `CONST`, `FN`, `IDENT`, `Token.suffix`).
- Produces:
  - AST type nodes in `mohede/ast_nodes.py`: `TypeExpr` base, `TypePrimitive(name)`, `TypeNamed(name, type_args)`, `TypePointer(inner, is_const, is_volatile)`, `TypeArray(elem, length)`, `TypeSlice(elem, is_const)`, `TypeOptional(inner)`, `TypeFn(param_types, return_type)` + helper `type_expr_to_str(t) -> str`.
  - AST systems declaration/statement/expression nodes in `mohede/ast_nodes.py`:
    - `Attribute(name, args, line, col)`
    - `StructField(name, type_expr, bit_width, default_value, line, col)`
    - `StructDecl(name, type_params, fields, attrs, line, col)`
    - `UnionDecl(name, fields, attrs, line, col)`
    - `EnumVariant(name, discriminant, tuple_types, struct_fields, line, col)`
    - `EnumDecl(name, type_params, variants, attrs, line, col)`
    - `ExternFnSig(name, params, param_types, return_type, is_variadic, attrs, line, col)`
    - `ExternDecl(abi, decls, attrs, line, col)`
    - `StaticDecl(name, type_expr, value, is_const, attrs, line, col)`
    - `UnsafeBlock(body, line, col)`
    - `DeferStmt(body, is_block, line, col)`
    - `AsmOperand(constraint, expr, line, col)`
    - `InlineAsmStmt(template, outputs, inputs, clobbers, is_volatile, line, col)`
    - `CompileAssertStmt(condition, message, line, col)`
    - `CastExpr(expr, target_type, line, col)`
    - `AddrOfExpr(operand, line, col)`
    - `DerefExpr(operand, line, col)`
    - `MoveExpr(operand, line, col)`
    - `StructInitExpr(type_name, fields, line, col)`
    - `EnumVariantExpr(enum_name, variant, args, named_args, line, col)`
    - `ArrayRepeatExpr(value, count, line, col)`
    - `SliceExpr(target, start, end, line, col)`
  - Extended fields on `LetDecl` (`type_expr=None`, `attrs=[]`), `FnDecl` (`attrs=[]`, `type_params=[]`, `is_export=False`, `param_type_exprs={}`, `return_type_expr=None`), `Literal` (`suffix=None`), `MatchPattern` (`enum_name=None`, `variant_name=None`, `bindings=[]`).

- [ ] **Step 1: Write failing tests in `tests/test_v30_systems_frontend.py`**
  Test parsing of:
  1. All `TypeExpr` forms: `u8..u64`, `i8..i64`, `usize`, `isize`, `f32`, `f64`, `tak_kembali`, `*u8`, `*tetap u8`, `*volatil u16`, `*tetap volatil u32`, `[u8; 512]`, `&[u8]`, `&tetap [u8]`, `u64?`, `Hasil<u64, u32>`, `tugas(u64, u64): u64`.
  2. `@tataletak(c)`, `@padat`, `@sejajar(4096)`, `@milik`, `@bagian(".multiboot2")`, `@masuk`, `@ekspor`, `@panik`, `@tanpa_prolog`, `@interupsi`, `@konvensi("sysv")`, `@jika(arsitektur == "x86_64")` on `struktur`, `gabungan`, `enum`, `statis`, and `tugas`.
  3. `struktur` with bitfields (`hadir: u64 : 1`, `alamat: u64 : 40`), `gabungan`, C-like & tagged-union `enum`, `eksternal "C" { ... }`, `ekspor tugas ...`, `statis [tetap] ...`.
  4. `bahaya { ... }`, `tunda { ... }` & `tunda tutup()`, `rakitan { "outb %0, %1" ; masukan("a"(v), "Nd"(p)) ; rusak("memory") }`, `pastikan_kompilasi(ukuran(GerbangIDT) == 16, "IDT harus 16 byte")`.
  5. Expressions: `0xB8000 sebagai *volatil u16`, `&x`, `*ptr = 42`, `pindah s`, `Titik { x: 1, y: 2 }`, `Hasil::Ok(10)`, `[0u8; 512]`, `buf[0..16]`, and `cocokkan` with `pola Hasil::Ok(v) => v` / `pola Hasil::Galat(e) => e`.
  6. Regression collision test: `Layanan.statis(...)`, `buat struktur = 1`, `buat tunda = 2`, `buat enum = 3` still parse cleanly as ordinary identifiers!

- [ ] **Step 2: Run `python -m unittest tests.test_v30_systems_frontend -v` to confirm tests fail**

- [ ] **Step 3: Implement AST nodes in `mohede/ast_nodes.py` and parser support in `mohede/parser.py`**
  - Keep ALL new systems keywords contextual (`_is_ident(...)` checks + lookahead so `buat statis = 1`, `Layanan.statis(...)`, `buat struktur = 5` never collide!).
  - Support `*ptr = val` assignment targets in `parse_assignment()` (`DerefExpr` allowed alongside `Var`, `Index`, `Dot`).
  - Support `StructInitExpr` safely without ambiguity with `if cond { ... }` / `while cond { ... }` / `cocokkan x { ... }` (only parse `Ident { field: expr, ... }` when lookahead after `{` is `IDENT COLON` or empty `}` in expression position where block is not expected, using a clean `_disallow_struct_literal` flag inside `if`/`while`/`cocokkan` condition headers, just like Rust!).

- [ ] **Step 4: Run `python -m unittest tests.test_v30_systems_frontend tests.test_nusascript tests.test_v210 tests.test_v220 -v` and verify ALL pass**

- [ ] **Step 5: Commit Task 2**

---

### Task 3: Strict Systems Static Analyzer (`mohede/inti_checker.py`), Typed IR (`mohede/ir.py`), & Strict Checker Hardening (`mohede/typechecker.py`)

**Files:**
- Create: `mohede/inti_checker.py`
- Create: `mohede/ir.py`
- Modify: `mohede/typechecker.py` (close strict checker gaps: unknown `k.tidakAda` on class instance & unannotated return leakage into typed target)
- Create: `tests/test_v30_inti_checker_ir.py`

**Interfaces:**
- Consumes: Task 2 AST nodes (`ast_nodes.py`).
- Produces:
  - `IntiDiagnostic(code: str, message: str, line: int, col: int, hint: str = "", severity: int = 1)`
  - `check_inti_program(program: ast.Program, filename: str = "<input>", source: str = "", target_arch: str = "x86_64") -> Tuple[List[IntiDiagnostic], Optional[IRModule]]`
  - `IRModule`, `IRStruct`, `IRField`, `IRUnion`, `IREnum`, `IREnumVariant`, `IRStatic`, `IRExternFn`, `IRFunction` in `mohede/ir.py`
  - `lower_to_ir(program: ast.Program, type_info: dict, target_arch: str = "x86_64") -> IRModule`
  - `format_ir(ir_mod: IRModule) -> str` (human-readable typed IR dump for `--dump-ir`)
  - `format_stack_report(ir_mod: IRModule) -> str` (per-function stack bytes + max call depth estimate for `--laporan-stack`)
  - Exact ABI layout tables (`compute_struct_layout`) honoring `@tataletak(c)`, `@padat`, `@sejajar(N)`, and bitfield widths (`u8..u64`).

- [ ] **Step 1: Write failing tests in `tests/test_v30_inti_checker_ir.py`**
  Test cases (positive + negative with exact error codes!):
  1. `test_reject_dynamic_features_E001`: rejects `kelas`, `coba/tangkap`, `klien`, `Layanan`, untyped dynamic `semua` in `profil inti`.
  2. `test_reject_narrowing_and_type_mismatch_E002`: rejects `buat b: u8 = x` when `x: u64`, accepts `buat b: u8 = x sebagai u8`.
  3. `test_bahaya_gate_E003`: rejects `*ptr`, `0xB8000 sebagai *volatil u16`, `rakitan { "nop" }`, `baca_volatil(p)`, `tulis_volatil(p, 1)`, `port_baca_u8(0x3F8)`, `eksternal "C"` calls OUTSIDE `bahaya { ... }`; accepts all of them INSIDE `bahaya { ... }`.
  4. `test_definite_initialization_E004`: rejects reading `buat x: u64` before initialization (including only initialized in `jika` without `selainnya`); accepts when initialized on both branches.
  5. `test_ownership_use_after_move_E005`: rejects using `@milik struktur Pegangan` variable after move via assignment, function call, or `pindah h`.
  6. `test_stack_escape_E006`: rejects `kembalikan &lokal` (returning pointer to stack local variable); accepts returning pointer to `statis` or parameter pointer.
  7. `test_exhaustive_enum_match_E007`: rejects `cocokkan` on `enum` missing a variant without `lainnya`; accepts when all variants or `lainnya` are covered.
  8. `test_compile_assert_and_layout_E008`: verifies `ukuran(GerbangIDT) == 16`, `sejajar(TabelHalaman) == 4096`, `geser(Header, bidang)` computed accurately at compile time; rejects false `pastikan_kompilasi(...)` with `E008`.
  9. `test_ir_dump_and_stack_report`: verifies `format_ir()` produces structured typed IR (`struktur`, `layout`, `fungsi`, `lokal`, `stack`) and `format_stack_report()` accurately totals local array/struct frame sizes (e.g., `[u8; 512]` → >= 512 bytes).
  10. `test_typechecker_strict_gaps_closed`: verifies `periksa --ketat` catches `k.tidakAda` on class instance `k` AND catches unannotated function returning text assigned to `: bulat`!

- [ ] **Step 2: Run `python -m unittest tests.test_v30_inti_checker_ir -v` to confirm tests fail**

- [ ] **Step 3: Implement `mohede/ir.py`, `mohede/inti_checker.py`, and tighten `mohede/typechecker.py`**
  - Ensure `inti_checker.py` collects multiple diagnostics in one pass (does not abort on first error unless fatal), includes `code` (`E001`..`E012`), `line`, `col`, Indonesian `message`, and actionable `hint`.
  - Ensure `@jika(arsitektur == "x86_64")` filters declarations cleanly based on `target_arch`.
  - Ensure layout engine handles nested structs, `[T; N]`, `&[T]` (16 bytes, align 8 on 64-bit), pointers (8 bytes, align 8), `T?` (value + bool padded to align), `Hasil<T, E>` (tag + max(T, E) aligned), `@padat` (align 1, no padding), `@sejajar(N)`, and bitfields (packed into storage units matching C/GCC rules).

- [ ] **Step 4: Run `python -m unittest tests.test_v30_inti_checker_ir tests.test_v210 -v` and verify ALL pass**

- [ ] **Step 5: Commit Task 3**

---

### Task 4: Freestanding Bare-Metal Compiler Backend (`mohede/inti_compiler.py`) & CLI Integration (`mohede.py`)

**Files:**
- Create: `mohede/inti_compiler.py`
- Modify: `mohede.py`
- Modify: `mohede/interpreter.py` (explicit Indonesian error if user tries to run `profil inti` AST nodes in Python interpreter)
- Create: `tests/test_v30_inti_compiler.py`

**Interfaces:**
- Consumes: `check_inti_program`, `IRModule`, `format_ir`, `format_stack_report` from Task 3.
- Produces:
  - `emit_freestanding_cpp(ir_mod: IRModule, safety_mode: str = "aman", host_test: bool = False) -> str`
  - `compile_inti_source(source: str, filename: str, output_path: Path, fmt: str = "objek", target: str = "x86_64-bebas", safety_mode: str = "aman", linker_script: Optional[Path] = None, emit_ir: bool = False, stack_report: bool = False) -> CompileResult`
  - `verify_object_purity(obj_path: Path, allowed_externs: Set[str] = set()) -> PurityReport` (runs `nm -u` and `objdump -d -M intel` and reports undefined symbols, SSE/XMM instructions, exception/RTTI symbols, and red-zone violations!).
  - CLI flags in `mohede.py`:
    - `mohede build <file> --profil inti [--format objek|pustaka|biner|eksekusi|cpp] [--target x86_64-bebas|host] [--aman|--cepat|--kecil] [--skrip-tautan <ld>] [--dump-ir] [--laporan-stack] [-o <out>]`
    - `mohede check <file> --profil inti [--dump-ir] [--laporan-stack]`
    - `mohede bench --sistem` (real benchmark comparing Mohede v3 `profil inti` vs C `gcc -O3` vs C++ `g++ -O3` vs Rust `rustc -O`!).

- [ ] **Step 1: Write failing tests in `tests/test_v30_inti_compiler.py`**
  Test cases:
  1. `test_emit_freestanding_headers_only`: emitted C++ contains ZERO `#include <iostream>`, `<vector>`, `<string>`, `<memory>`, `<stdexcept>`, `<windows.h>`, ZERO `new`/`delete`/`throw`/`try`, and includes `static_assert(sizeof(...) == ...)` for every struct.
  2. `test_compile_object_zero_undefined_symbols`: compiles a freestanding `.mhd` kernel program (structs, bitfields, volatile MMIO, inline asm, atomics, defer, slices, Hasil, memcpy/memset intrinsics, `@masuk`, `@panik`, `@bagian(".multiboot2")`) to `.o`, runs `verify_object_purity()`, asserts **0 undefined symbols (`nm -u` empty)**, **0 `xmm`/`ymm` SSE instructions**, **0 `__cxa_`/`_Unwind_`**, and valid section `.multiboot2`!
  3. `test_compile_static_library_and_flat_binary`: compiles `--format pustaka` (`.a` archive via `ar`) and `--format biner` (flat `.bin` via `objcopy -O binary`), asserting non-empty valid outputs.
  4. `test_safety_modes_aman_vs_cepat`: verifies `--aman` emits checked arithmetic/slice-bounds calls to `mhd_panik` and catches out-of-bounds/overflow at runtime in host-test mode, while `--cepat` compiles to zero-overhead direct machine code!
  5. `test_cli_profil_inti_and_interpreter_rejection`: verifies `python mohede.py check --profil inti --dump-ir --laporan-stack`, `python mohede.py build --profil inti --format objek`, and verifies `python mohede.py run --interpret` cleanly rejects `profil inti` constructs with an Indonesian error guiding the user to `--profil inti` (no silent fallback!).

- [ ] **Step 2: Run `python -m unittest tests.test_v30_inti_compiler -v` to confirm tests fail**

- [ ] **Step 3: Implement `mohede/inti_compiler.py`, update `mohede/interpreter.py`, and integrate CLI in `mohede.py`**
  - Compiler flags for `--profil inti`:
    - Always: `-std=c++23 -ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only -fno-stack-protector -fno-asynchronous-unwind-tables -Wall -Wextra`
    - Optimization: `--aman` → `-O2 -DMHD_AMAN=1`; `--cepat` → `-O3 -DMHD_AMAN=0`; `--kecil` → `-Os -DMHD_AMAN=0`.
    - NEVER pass `-march=native` in `profil inti`.
  - Pure freestanding intrinsics emitted inline (`static inline` / `extern "C"` weak or internal): `mhd_memcpy`, `mhd_memset`, `mhd_memmove`, `mhd_memcmp`, `MhdIrisan<T>`, `MhdOpsi<T>`, `MhdHasil<T, E>`, `MhdTunda<F>`, checked overflow/div helpers, volatile helpers, `__atomic_*` wrappers (`santai`/`ambil`/`lepas`/`ambil_lepas`/`urut`).
  - `mohede bench --sistem`: compiles identical OS-relevant benchmark (struct bitfield PTE table walk + bump-allocator ring operations + FNV/CRC checksum over 1M iterations) in Mohede v3 `profil inti` (`--cepat`), C (`gcc -O3`), C++ (`g++ -O3`), and Rust (`rustc -O`), runs multiple trials, verifies all outputs match byte-for-byte, and prints median ms + binary size!

- [ ] **Step 4: Run `python -m unittest tests.test_v30_inti_compiler -v` and verify ALL pass**

- [ ] **Step 5: Commit Task 4**

---

### Task 5: Real Compiled OS Kernel Subsystems (`examples/24..26`), C-ABI Runtime Verification (`tests/test_v30_os_runtime.py`), & Differential Test Suite (`tests/test_v30_differential.py`)

**Files:**
- Create: `examples/24_kernel_inti.mhd`
- Create: `examples/25_alokator_atomik.mhd`
- Create: `examples/26_ffi_c_driver.mhd`
- Create: `examples/linker_inti.ld`
- Create: `tests/test_v30_os_runtime.py`
- Create: `tests/test_v30_differential.py`

**Interfaces:**
- Consumes: Task 4 `compile_inti_source`, `verify_object_purity`, `mohede.py build --profil inti`.
- Produces: Real, end-to-end verified OS kernel/allocator/FFI examples written 100% in Mohede + real C11-linked runtime test suite + 4-engine differential parity suite.

- [ ] **Step 1: Write the 3 real OS-foundation `.mhd` programs and `examples/linker_inti.ld`**
  1. `examples/24_kernel_inti.mhd`:
     - `@bagian(".multiboot2")` `statis tetap KEPALA_MB2: KepalaMultiboot2` with exact Multiboot2 magic `0xE85250D6` and valid checksum!
     - `@padat struktur EntriGDT` (8 bytes), `@padat struktur GerbangIDT` (16 bytes), `@sejajar(4096) struktur TabelHalaman` (4096 bytes), `struktur EntriHalaman` with bitfields (`hadir: u64 : 1`, `tulis: u64 : 1`, `pengguna: u64 : 1`, `alamat: u64 : 40`), verified by `pastikan_kompilasi`!
     - Exported (`ekspor tugas`) hardware functions: `buat_gerbang_idt(...)`, `buat_entri_halaman(...)`, `vga_tulis_ke_buffer(buf: *volatil u16, baris: u32, kolom: u32, ch: u8, warna: u8)`, `uart_kirim_byte(port: u16, b: u8)` (using real `rakitan` `outb`/`inb`), `@panik tugas tangani_panik(...)`, and `@masuk tugas _start(): tak_kembali`.
  2. `examples/25_alokator_atomik.mhd`:
     - `enum GalatAlokasi { HabisMemori, SejajarTidakValid, Penuh }`
     - `struktur AlokatorDorong` (Bump Allocator with alignment & reset, returning `Hasil<*u8, GalatAlokasi>`)
     - `struktur AlokatorLempeng` (Fixed-block 64-byte Slab Allocator with bitmap allocation & free, returning `Hasil<*u8, GalatAlokasi>`)
     - `struktur KunciPutar` (Lock-free Atomic Ticket Spinlock using `atomik_tambah(..., santai)` + `atomik_muat(..., ambil)` + `atomik_simpan(..., lepas)` + `cpu_jeda()`)
     - `struktur PenyanggaCincin` (Lock-free SPSC ring buffer)
     - Exported C-ABI functions testing `tunda` LIFO ordering, bump/slab allocate/free/OOM, ring buffer push/pop, and spinlock acquire/release!
  3. `examples/26_ffi_c_driver.mhd`:
     - `eksternal "C"` firmware functions (`fw_baca_register`, `fw_tulis_register`, `fw_jumlahkan`)
     - `ekspor tugas` driver entry points and function pointer dispatch table (`tugas(u64, u64): u64`) invoked directly from C11!

- [ ] **Step 2: Write `tests/test_v30_os_runtime.py` and `tests/test_v30_differential.py`**
  - `test_v30_os_runtime.py`:
    1. Compiles `24_kernel_inti.mhd` and `25_alokator_atomik.mhd` to pure freestanding `.o`; asserts **0 undefined symbols (`nm -u`)**, **0 SSE/XMM instructions**, **0 exception/RTTI symbols**, `.multiboot2` section present, `lock` atomic instructions present, `out`/`hlt` asm present!
    2. Links `24_kernel_inti.o`, `25_alokator_atomik.o`, and `26_ffi_c_driver.o` directly against a REAL C11 test driver compiled with `gcc -O2 -Wall -Wextra -pthread` and RUNS IT LIVE, asserting:
       - Exact byte-level GDT/IDT/PTE/Multiboot2 structures & checksum == 0 (mod 2^32)
       - Simulated VGA memory buffer receives exact `0x0F4D` ('M' white-on-black) volatile writes
       - Bump allocator aligns pointers to 16/64/4096 bytes, resets cleanly, and returns `GalatAlokasi::HabisMemori` on OOM (NO crash!)
       - Slab allocator allocates, frees, reuses slots, and detects OOM
       - **4 POSIX threads × 100,000 increments = EXACTLY 400,000** guarded by Mohede's compiled `KunciPutar` atomic ticket spinlock!
       - `tunda` executes in exact LIFO order `3 → 2 → 1`
       - Ring buffer FIFO exactness & full/empty states
       - Bidirectional C ABI FFI + function-pointer syscall table execution!
    3. Compiles a flat bare-metal `.bin` and verifies valid machine code output.
  - `test_v30_differential.py`:
    - Runs a matrix of programs (hex/bin/oct literals, bitwise & shifts, wrapping `+%`/`-%`/`*%`, recursion guard, large maps, control flow) across Python interpreter, `mohede.py build`, `bin/mohede.exe run --tanpa-python`, and `bin/mohede.exe build --tanpa-python`, asserting 100% identical outputs and error exit status!

- [ ] **Step 3: Run `python -m unittest tests.test_v30_os_runtime tests.test_v30_differential -v` and verify ALL pass**

- [ ] **Step 4: Commit Task 5**

---

### Task 6: Native C++23 Standalone CLI (`native_cli/` → `bin/mohede.exe`) & LSP Synchronization

**Files:**
- Modify: `native_cli/mohede_main.cpp`
- Modify: `mohede/lsp.py`
- Rebuild: `bin/mohede.exe` (via `native_cli/build_cli.ps1`)
- Test: `tests/test_native_cli.py`, `tests/test_v210.py`, `tests/test_v30_core_fixes.py`

**Interfaces:**
- Consumes: Task 1–4 `mohede.py` (`--profil inti`, `bersih`), `mohede/inti_checker.py`, `mohede/ir.py`.
- Produces: Updated `bin/mohede.exe` reporting version `3.0.0`, routing `--profil inti` and `bersih`, warning-free `-Wall -Wextra`, and `mohede/lsp.py` aware of v3 systems keywords/types/attributes/`inti_checker`.

- [ ] **Step 1: Update `native_cli/mohede_main.cpp`**
  - Bump `MOHEDE_VERSION = "3.0.0"`.
  - Support `bersih` (`clean`) subcommand directly in C++ (deletes `.mohede_build/` cleanly) and route `build`/`check` with `--profil inti` (or `bench --sistem`) cleanly to `mohede.py` (with clear message if `--tanpa-python` is set).
  - Clarify legacy `kernel` and `inti` help descriptions as `[demo eksperimental]` and highlight `build <file.mhd> --profil inti` as the real OS compiler!
- [ ] **Step 2: Update `mohede/lsp.py`**
  - Add v3 systems types (`u8..u64`, `i8..i64`, `usize`, `isize`, `f32`, `f64`, `tak_kembali`, `Hasil`, `Opsi`), contextual keywords (`struktur`, `gabungan`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `ekspor`, `statis`, `pindah`), attributes (`@tataletak`, `@padat`, `@sejajar`, `@masuk`, `@ekspor`, `@panik`, `@bagian`, `@milik`, `@interupsi`, `@tanpa_prolog`, `@konvensi`), and freestanding intrinsics (`ukuran`, `sejajar`, `geser`, `pastikan_kompilasi`, `baca_volatil`, `tulis_volatil`, `atomik_*`, `salin_memori`, `isi_memori`) to LSP completions and hover!
  - Auto-run `inti_checker` diagnostics in LSP when a file contains `profil inti` constructs (`struktur`, `rakitan`, `@masuk`, `@padat`, `eksternal`, etc.)!
- [ ] **Step 3: Rebuild `bin/mohede.exe` with `powershell -ExecutionPolicy Bypass -File native_cli\build_cli.ps1`**
  - Verify exit code 0 and ZERO compiler warnings (`-Wall -Wextra`)!
  - Verify `bin\mohede.exe versi` outputs `Mohede 3.0.0`.
- [ ] **Step 4: Run `python -m unittest tests.test_native_cli tests.test_v210 tests.test_v260 -v` and verify ALL pass**
- [ ] **Step 5: Commit Task 6**

---

### Task 7: 4-Layer Sync — Version `3.0.0`, VS Code Extension (`.vsix`), Formal OS Spec, Docs, & Full Final Verification + Systems Benchmark

**Files:**
- Modify: `mohede/__init__.py` (`__version__ = "3.0.0"`)
- Modify: `vscode-mohede/package.json` (`3.0.0`)
- Modify: `vscode-mohede/syntaxes/mohede.tmLanguage.json` (add hex/bin/oct literals, fixed-width types, `@attributes`, systems keywords, bitwise & wrapping ops)
- Modify: `vscode-mohede/languageData.js` (add v3 types, attributes, systems keywords, freestanding intrinsics, safe diagnostics)
- Modify: `vscode-mohede/snippets/mohede.json` (add snippets for `struktur`, `@padat`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `@masuk`, `AlokatorDorong`, `KunciPutar`)
- Modify: `vscode-mohede/README.md`, `vscode-mohede/CHANGELOG.md`
- Package: `vscode-mohede/mohede-3.0.0.vsix`
- Modify: `tests/test_v3.py` (update version assertions `2.6.0` → `3.0.0` + add VS Code grammar/IntelliSense checks for v3 systems constructs)
- Create: `docs/spesifikasi_mohede_v3_inti.md` (Formal Mohede v3 OS-Foundation Language Specification)
- Modify: `README.md`, `AGENTS.md` (update to v3.0.0 dual-profile architecture & real measured benchmark numbers!)

- [ ] **Step 1: Bump version and sync all VS Code extension files (`vscode-mohede/`)**
- [ ] **Step 2: Validate JS syntax (`node --check`) and package `vscode-mohede/mohede-3.0.0.vsix` via `npx --yes @vscode/vsce package` (0 warnings)**
- [ ] **Step 3: Write `docs/spesifikasi_mohede_v3_inti.md` and update `README.md`, `AGENTS.md`, and `tests/test_v3.py`**
- [ ] **Step 4: Run FULL verification suite (EVERY test + `bin/mohede.exe` + `node --check` + `bench --cepat` + `bench --sistem`!)**
  ```powershell
  python mohede.py version
  bin\mohede.exe versi
  python -m unittest discover -s tests -v
  node --check vscode-mohede\extension.js
  node --check vscode-mohede\languageData.js
  python mohede.py bench --cepat
  python mohede.py bench --sistem
  ```
- [ ] **Step 5: Commit Task 7**

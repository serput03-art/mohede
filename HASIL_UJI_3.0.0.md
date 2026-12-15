# Laporan Mohede 3.0.0 — Fondasi Sistem Operasi

Pengukuran dan verifikasi penuh dilakukan di Windows x64 (MinGW-w64 GCC 14.0.1, Python 3.15.2, Node.js, Rust `rustc`) pada cabang `feat/mohede-v3-os-foundation` (commit `286921c`).

## Ringkasan Peningkatan v2.6.0 → v3.0.0

1. **Dual-Profil Resmi (`profil aplikasi` + `profil inti`):**
   - `profil aplikasi`: 100% kompatibel mundur, ditambah literal `0x`/`0b`/`0o` + akhiran tipe (`u8`..`f64`), penolakan ketat overflow literal, operator bit/shift (`&`, `|`, `^`, `~`, `<<`, `>>`, compound) dengan presedensi di atas perbandingan, wrapping eksplisit `+%`/`-%`/`*%`, perbaikan kebocoran memori arena (RAII `std::make_shared`), `OrderedValueMap` O(1) di CLI native, guard rekursi anti-SIGSEGV, dan perintah `mohede bersih`.
   - `profil inti`: kompilator bare-metal freestanding sejati ([mohede/ir.py](mohede/ir.py), [mohede/inti_checker.py](mohede/inti_checker.py), [mohede/inti_compiler.py](mohede/inti_compiler.py)) dengan analisis statis `E001`–`E012` (gerbang `bahaya`, *definite initialization*, kepemilikan `@milik`/`pindah`, anti *stack-escape* `&lokal`, exhaustive `cocokkan`, `statis` konstan `constinit`, `pastikan_kompilasi`, `--dump-ir`, `--laporan-stack`) dan emisi C++23 freestanding (`-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only -fno-stack-protector -fno-asynchronous-unwind-tables -mno-ms-bitfields`).
2. **Subsistem OS Nyata 100% `.mhd`:**
   - [examples/24_kernel_inti.mhd](examples/24_kernel_inti.mhd), [examples/25_alokator_atomik.mhd](examples/25_alokator_atomik.mhd), [examples/26_ffi_c_driver.mhd](examples/26_ffi_c_driver.mhd), [examples/linker_inti.ld](examples/linker_inti.ld).
3. **Sinkronisasi 4 Lapis:**
   - CLI native `bin/mohede.exe` v3.0.0 (`-Wall -Wextra`, 0 warning).
   - LSP `mohede/lsp.py` dengan diagnostik `[E001]`–`[E012]`.
   - Ekstensi VS Code `vscode-mohede/mohede-3.0.0.vsix` (0 warning).
   - Spesifikasi formal [docs/spesifikasi_mohede_v3_inti.md](docs/spesifikasi_mohede_v3_inti.md).

## Benchmark Sistem OS (`python mohede.py bench --sistem`)

Beban: 2.000.000 iterasi PTE Bitfield Walk + Bump Allocator Ring + FNV-1a 64-bit (1 pemanasan + 5 putaran, checksum terverifikasi identik `0xaf1f0c4d46b46380`):

| Bahasa / Kompilator | Median (ms) | vs C | Ukuran `.o` / biner | Kemurnian Freestanding |
|---|---:|---:|---:|---|
| **Mohede v3 `profil inti` (`--cepat`)** | **25,237** | **1,06x** | **1.048 B** (`.o`, 92 KB exe) | `nm -u = 0, SSE/XMM = 0, RTTI/Exc = 0, .ctors = 0` |
| C (`gcc -O3`) | 23,829 | 1,00x | 2.218 B (`.o`, 92 KB exe) | hosted/C |
| C++ (`g++ -O3`) | 24,876 | 1,04x | 2.583 B (`.o`, 92 KB exe) | hosted/C++ |
| Rust (`rustc -O`) | 25,513 | 1,07x | 138.240 B (exe, 135 KB) | hosted/Rust |

## Verifikasi Penuh

- **Unit test lengkap (23/23 modul di `tests/`):** **267/267 OK** (0 failure, 0 error).
- **Kemurnian objek & C11 4-thread live:** `24_kernel_inti.o` (1.413 B) & `25_alokator_atomik.o` (1.850 B) memiliki `nm -u = []`, `SSE/XMM = 0`, `RTTI/Exc = 0`, `.ctors = 0`, `red-zone = 0`; driver C11 `gcc -O2 -pthread` yang di-link langsung ke `.o` Mohede lulus 4 thread × 100.000 inkremen (`counter=400000`, `mb2_chk=0`, `lifo=3,2,1`).
- **Versi & Ekstensi:** `python mohede.py version` & `bin\mohede.exe versi` melaporkan `Mohede 3.0.0`; `node --check` exit 0; `vscode-mohede/mohede-3.0.0.vsix` 0 warning.

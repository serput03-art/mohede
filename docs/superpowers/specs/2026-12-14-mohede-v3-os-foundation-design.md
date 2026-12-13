# Mohede v3.0.0 — Arsitektur Fondasi Sistem Operasi (Design Spec)

Tanggal: 14 Desember 2026
Dasar Audit: Mohede v2.6.0 (`d:\bahasa_baru`), riset primer Rust `no_std`/`minimal-rust-kernel` (`os.phil-opp.com`), Zig freestanding/comptime (`ziglang.org`), dan .NET NativeAOT (`learn.microsoft.com`), serta peta jalan `Prompt Mohede v3 Fondasi Sistem Operasi.md`.

## 1. Visi & Tujuan Utama
Mengubah Mohede (`.mhd`) dari bahasa aplikasi ber-runtime menjadi **bahasa pemrograman dual-profil kelas sistem & fondasi OS** yang:
1. **Mempertahankan Profil `aplikasi` (100% kompatibel mundur):** tetap ramah pemula, dinamis bertahap, fullstack web/SQLite/GUI/AI, dengan perbaikan fondasi kritis (kebocoran memori arena, peta linear O(N²) → hash map berurutan O(1), segfault rekursi, korupsi literal > `INT64_MAX`, cache `.mohede_build/`).
2. **Menambahkan Profil `inti` (Freestanding Bare-Metal Systems Compiler):** tanpa libc, tanpa STL heap, tanpa GC, tanpa exception, tanpa RTTI, tanpa red zone, tanpa SSE otomatis — menghasilkan kode mesin bare-metal (`.o`, `.a`, `.bin`, FFI C ABI) langsung dari kode `.mhd` asli (bukan template assembly palsu).
3. **Mengatasi kelemahan C, C++, C#, dan Rust sekaligus:**
   - **Mengalahkan C:** bebas UB aritmetika/null/bounds (mode `--aman` vs `--cepat`), bitfield & layout struktur deterministik (`@padat`, `@tataletak(c)`, `@sejajar(N)`), `tunda` (`defer`), `Hasil<T, E>` & `Opsi<T>`, slice `&[T]` dengan panjang eksplisit, tanpa makro praprosesor rapuh.
   - **Mengalahkan C++:** inti 100% freestanding secara bawaan (tidak seperti `libc++`/MSVC STL), tanpa exception/RTTI/aliran kontrol tersembunyi, tanpa konstruktor statis tersembunyi, pemeriksaan kepemilikan/use-after-move & stack-escape saat kompilasi, compile-time layout verification (`ukuran`, `sejajar`, `geser`, `pastikan_kompilasi`).
   - **Mengalahkan C# (termasuk NativeAOT):** nol Garbage Collector, nol jeda GC, nol metadata runtime/boxing, kompilasi langsung ke target bare-metal freestanding (`-nostdlib`), kendali penuh register/MMIO/inline assembly/linker section.
   - **Menyaingi & menyederhanakan Rust/Zig:** sintaks 100% Bahasa Indonesia yang bersih, blok `bahaya` terisolasi untuk operasi mentah, kepemilikan opt-in `@milik` + `pindah` & `tunda` tanpa friksi borrow-checker berlebihan pada struktur kernel intrusif, alokator eksplisit (`AlokatorDorong`, `ArenaReset`, `AlokatorLempeng`), FFI `eksternal "C"`/`ekspor` langsung tanpa alat eksternal `bindgen`, serta flag kernel bare-metal built-in (`--profil inti`).

## 2. Kendala Keras (Global Constraints)
- **Zero External Python Dependencies:** seluruh engine `mohede/` dan `mohede.py` wajib hanya memakai Python 3.10+ standard library.
- **Zero Keyword Collisions:** semua kata kunci sistem baru (`struktur`, `gabungan`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `ekspor`, `statis`, `volatil`, `atomik`, `pindah`) wajib kontekstual di parser (bukan hard keyword di `KEYWORDS`), agar kode lama seperti `Layanan.statis(...)` tidak rusak.
- **Bilingual Integrity:** sintaks utama 100% Bahasa Indonesia alami.
- **Zero Fake Templates:** biner `profil inti` harus 100% dihasilkan dari kode `.mhd` yang dikompilasi; tidak boleh memakai stub/template hasil keras.
- **Freestanding Purity Contract:** objek `.o` yang dihasilkan `profil inti` wajib memiliki **0 simbol tak terpecahkan** (`nm -u` kosong) untuk program freestanding mandiri, **0 instruksi SSE/XMM** (`-mgeneral-regs-only`), **0 red-zone** (`-mno-red-zone`), **0 exception/RTTI** (`-fno-exceptions -fno-rtti`), dan **tidak memakai `-march=native`**.
- **Backwards Compatibility:** seluruh 195 tes eksisting (`test_nusascript.py` s.d. `test_v260.py`, `test_native_cli.py`, dll.) wajib tetap lulus (dengan pembaruan versi `2.6.0` → `3.0.0` di `test_v3.py`).
- **4-Layer Synchronization:** Engine (`mohede/` + `native_cli/` → `bin/mohede.exe`), Ekstensi VS Code (`vscode-mohede/` + `mohede-3.0.0.vsix`), Dokumentasi (`README.md`, `AGENTS.md`, `docs/spesifikasi_mohede_v3_inti.md`, `examples/`), dan Test Suite TDD (`tests/`).

## 3. Arsitektur Komponen

```mermaid
flowchart TD
    SRC[".mhd Source"] --> LEX["mohede/lexer.py & native_cli/mohede_lexer.hpp\n(0x/0b/0o, suffixes, bitwise, +%/ -%/ *%, @, ::, ->)"]
    LEX --> PARSE["mohede/parser.py\n(TypeExpr, struktur, gabungan, enum, bahaya, tunda, rakitan, statis, eksternal, @attrs)"]
    PARSE -->|profil aplikasi| APP_TC["mohede/typechecker.py\n(gradual + strict fixes)"]
    APP_TC --> APP_BACK["interpreter.py / transpiler.py (fixed arena & depth)\nnative_cli VM & Build (O1 map & depth guard)"]
    PARSE -->|profil inti| INTI_TC["mohede/inti_checker.py\n(E001-E012: static types, bahaya gate, def-init,\nownership/move, stack-escape, exhaustive match, comptime)"]
    INTI_TC --> IR["mohede/ir.py\n(Typed Systems IR, exact ABI layout, --dump-ir, --laporan-stack)"]
    IR --> CC["mohede/inti_compiler.py\n(Freestanding C++23 Emitter + GCC -ffreestanding -mno-red-zone -mgeneral-regs-only)"]
    CC --> OUT["Outputs: .o (0 undefined syms) | .a | .bin | C-ABI linked exe"]
```

## 4. Kontrak Spesifikasi Fitur per Subsistem

### 4.1 Perbaikan Inti v2.6 → v3.0 (Hardening)
- **Literal Numerik:** `0x` (heksa), `0b` (biner), `0o` (oktal), pemisah `_`, akhiran tipe (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`). Literal bulat > `UINT64_MAX` (atau > `INT64_MAX` tanpa akhiran unsigned pada jalur `aplikasi` C++) wajib gagal dengan `Error Leksikal` (tidak boleh diam-diam berubah menjadi `double`).
- **Operator Bit & Wrapping:** `&`, `|`, `^`, `~`, `<<`, `>>`, `&=`, `|=`, `^=`, `<<=`, `>>=`, serta `+%`, `-%`, `*%` (wrapping 64-bit dua-komplemen konsisten di semua mesin). Presedensi operator bit di atas perbandingan (`==`, `<`, `>`), mencegah jebakan klasik C (`flags & MASK == 0`).
- **Perbaikan Memori & Performa:**
  - `mohede/transpiler.py`: hentikan kebocoran `PembebasArena` pada `daftar`/`peta`/closure dengan lifecycle RAII `std::make_shared` sehingga 200.000 alokasi sementara di loop tetap konstan memorinya.
  - `native_cli/mohede_ast.hpp` & `mohede_build.hpp`: ganti `ValueMap` pencarian linear O(N) menjadi `OrderedMap` berindeks hash O(1) yang tetap mempertahankan urutan penyisipan.
  - `native_cli/mohede_vm.hpp`, `mohede_build.hpp`, `mohede/transpiler.py`: `DepthGuard` batas rekursi deterministik (maks 1024) yang melempar error Mohede rapi alih-alih SIGSEGV.
  - `mohede.py`: subperintah `mohede bersih` untuk membersihkan `.mohede_build/`, pemangkasan otomatis cache build lama (> 64 MB), dan pesan error terformat bersih (tanpa membuang template C++ mentah saat fallback).
  - `mohede/typechecker.py`: tutup celah `periksa --ketat` terhadap akses field `k.tidakAda` pada instance kelas dan kebocoran tipe kembalian fungsi tak beranotasi ke target bertipe eksplisit.

### 4.2 Sistem Tipe & Konstruksi OS (`profil inti`)
- **Tipe Primitif Eksplisit:** `u8`, `u16`, `u32`, `u64`, `i8`, `i16`, `i32`, `i64`, `usize`, `isize`, `f32`, `f64`, `logika`, `kosong`, `tak_kembali`.
- **Tipe Majemuk Tanpa Alokasi:** `*T`, `*tetap T`, `*volatil T`, `*tetap volatil T`, `[T; N]`, `&[T]`, `&tetap [T]`, `T?` (`Opsi<T>`), `Hasil<T, E>`, `tugas(A, B): R`.
- **Deklarasi:** `struktur` (termasuk bitfield `bidang: u64 : N`), `gabungan` (union), `enum` (C-enum & tagged union), `statis [tetap]`, `eksternal "C" { ... }`, `ekspor tugas`.
- **Atribut `@`:** `@tataletak(c)`, `@padat`, `@sejajar(N)`, `@masuk`, `@ekspor`, `@tanpa_prolog`, `@panik`, `@interupsi`, `@bagian("...")`, `@konvensi("sysv"|"win64"|"c"|"uefi")`, `@milik`, `@jika(arsitektur == "...")`.
- **Pernyataan & Ekspresi Sistem:** `bahaya { ... }`, `tunda { ... }` / `tunda stmt`, `rakitan { ... }`, `pastikan_kompilasi(cond, msg)`, `expr sebagai Tipe`, `&expr`, `*expr`, `pindah x`, `NamaStruktur { f: v }`, `Enum::Varian(...)`, `[val; N]`, `ukuran(T)`, `sejajar(T)`, `geser(T, f)`.
- **Intrinsik Freestanding:** `baca_volatil`, `tulis_volatil`, `atomik_muat`, `atomik_simpan`, `atomik_tukar`, `atomik_banding_tukar`, `atomik_tambah`, `pagar_memori`, `salin_memori`, `isi_memori`, `geser_memori`, `banding_memori`, `port_baca_u8`, `port_tulis_u8`, `port_baca_u16`, `port_tulis_u16`, `cpu_henti`, `interupsi_mati`, `interupsi_hidup`, `cpu_jeda`, `panik`.

### 4.3 Analisis Statis & Keamanan (`mohede/inti_checker.py`)
Kode error terstandar (`E001`–`E012`) dengan baris, kolom, dan saran perbaikan Bahasa Indonesia:
- `E001`: Fitur dinamis terlarang di `profil inti` (nol fallback diam-diam).
- `E002`: Ketidakcocokan tipe / konversi menyempit implisit tanpa `sebagai`.
- `E003`: Operasi mentah (deref `*p`, cast int→ptr, aritmetika ptr, `rakitan`, `volatil`, port I/O, `eksternal "C"`) di luar blok `bahaya`.
- `E004`: Pembacaan variabel sebelum inisialisasi pasti.
- `E005`: Use-after-move pada tipe `@milik` atau nilai setelah `pindah`.
- `E006`: Referensi variabel stack (`&lokal`) keluar dari fungsi via `kembalikan`.
- `E007`: `cocokkan` pada `enum` tidak lengkap (ada varian tertinggal tanpa `lainnya`).
- `E008`: Kegagalan `pastikan_kompilasi(...)` pada waktu kompilasi.
- `E009`: Pengubahan konstanta `tetap` / pointer `*tetap T`.
- `E010`: Simbol, tipe, atau field struktur tidak dikenal.
- `E011`: Ketidakcocokan jumlah argumen / spesifikasi bitfield melebihi lebar tipe dasar.
- `E012`: Akses indeks/irisan statis di luar batas atau atribut tidak dikenal.

### 4.4 Mode Keamanan & Keluaran CLI
- `mohede build <file.mhd> --profil inti [--format objek|pustaka|biner|eksekusi|cpp] [--target x86_64-bebas|host] [--aman|--cepat|--kecil] [--skrip-tautan <ld>] [--dump-ir] [--laporan-stack] [-o <out>]`
- `mohede check <file.mhd> --profil inti [--dump-ir] [--laporan-stack]`
- `mohede bersih`
- `mohede bench --sistem` (benchmark nyata lintas bahasa: Mohede v3 `profil inti` vs C `gcc -O3` vs C++ `g++ -O3` vs Rust `rustc -O`).

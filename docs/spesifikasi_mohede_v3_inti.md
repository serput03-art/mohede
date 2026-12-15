# Spesifikasi Resmi Bahasa Mohede v3.0.0 — `profil inti` (Fondasi Sistem Operasi)

> **Versi Dokumen:** 3.0.0 (14 Desember 2026)  
> **Cakupan:** Arsitektur Dual-Profil Mohede, Sistem Tipe Deterministik, Tata Letak Memori ABI, Jaminan Keamanan Statis (`E001`–`E012`), Konkurensi Atomik, FFI C ABI, Kontrak Kemurnian Freestanding, dan Perbandingan Arsitektur & Benchmark Sistem.

---

## 1. Model Dual-Profil (`profil aplikasi` vs `profil inti`)

Mohede v3.0.0 memisahkan kebutuhan pengembangan aplikasi produktif dari kebutuhan pengembangan sistem operasi bare-metal melalui **dua profil kompilasi resmi** dengan satu leksikon Bahasa Indonesia yang seragam:

| Aspek | `profil aplikasi` (Bawaan) | `profil inti` (`--profil inti`) |
|---|---|---|
| **Sasaran utama** | CLI, backend web (`Layanan`/`Tampilan`), SQLite/Lumbung, AI (`Akal`), GUI (`Jendela`), Game 2D/3D | Kernel OS, bootloader, driver perangkat keras, alokator memori, hypervisor, pustaka FFI C ABI, firmware |
| **Runtime & Heap** | Nilai bertag / Unboxed C++23, `ArenaMohede`/RAII, libc/STL, thread OS | **Nol runtime** (0 libc, 0 STL, 0 heap implisit, 0 GC, 0 exception, 0 RTTI) |
| **Pemeriksaan tipe** | Dinamis bertahap (`check` / `check --ketat`) | **Statis ketat 100%** (`mohede/inti_checker.py`, kode `E001`–`E012`, tanpa fallback interpreter diam-diam) |
| **Keluaran kompilasi** | Binary `.exe` mandiri / eksekusi langsung VM & interpreter | Objek `.o` murni (`nm -u = 0`), pustaka `.a`, biner datar `.bin` (via skrip linker `.ld`), `.cpp` freestanding, atau executable uji C-ABI |
| **Kompatibilitas kata kunci** | Semua kata kunci sistem (`struktur`, `gabungan`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `ekspor`, `statis`, `volatil`, `pindah`) tetap kontekstual (`Layanan.statis(...)` tidak rusak) | Konstruksi sistem dikenali sebagai AST kelas satu (`StructDecl`, `UnionDecl`, `EnumDecl`, `UnsafeBlock`, `DeferStmt`, `InlineAsmStmt`, dll.) |

---

## 2. Sistem Tipe Eksak & Tabel Ukuran/Penjajaran ABI

Seluruh tipe pada `profil inti` memiliki ukuran dan penjajaran yang pasti pada waktu kompilasi (dihitung oleh `LayoutEngine` di `mohede/ir.py`). Tipe dinamis (`semua`, `daftar`, `objek`, `angka`) ditolak secara tegas dengan **`E001`**.

### 2.1 Tipe Primitif Skalar

| Tipe Mohede | Pemetaan C++23 Freestanding | Ukuran (x86-64) | Penjajaran (x86-64) | Ukuran (32-bit) | Rentang / Keterangan |
|---|---|---:|---:|---:|---|
| `u8` | `uint8_t` | 1 B | 1 B | 1 B | `0 .. 255` |
| `u16` | `uint16_t` | 2 B | 2 B | 2 B | `0 .. 65.535` |
| `u32` | `uint32_t` | 4 B | 4 B | 4 B | `0 .. 4.294.967.295` |
| `u64` | `uint64_t` | 8 B | 8 B | 8 B | `0 .. 18.446.744.073.709.551.615` |
| `i8` | `int8_t` | 1 B | 1 B | 1 B | `-128 .. 127` |
| `i16` | `int16_t` | 2 B | 2 B | 2 B | `-32.768 .. 32.767` |
| `i32` | `int32_t` | 4 B | 4 B | 4 B | `-2.147.483.648 .. 2.147.483.647` |
| `i64` / `bulat` | `int64_t` | 8 B | 8 B | 8 B | `-2^63 .. 2^63 - 1` |
| `usize` | `size_t` | 8 B | 8 B | 4 B | Integer indeks/alamat tak bertanda selebar pointer |
| `isize` | `ptrdiff_t` | 8 B | 8 B | 4 B | Integer selisih alamat bertanda selebar pointer |
| `f32` | `float` | 4 B | 4 B | 4 B | IEEE 754 presisi tunggal (non-SSE/soft-float di mode bare-metal) |
| `f64` / `pecahan` | `double` | 8 B | 8 B | 8 B | IEEE 754 presisi ganda |
| `logika` | `bool` | 1 B | 1 B | 1 B | `benar` (`1`) / `salah` (`0`) |
| `kosong` | `void` | 0 B | 1 B | 0 B | Tipe unit / tanpa nilai kembalian |
| `tak_kembali` | `[[noreturn]] void` | 0 B | 1 B | 0 B | Tipe *never* (`!`) untuk `@masuk`, `@panik`, loop henti CPU |

### 2.2 Tipe Majemuk Tanpa Alokasi Heap

| Sintaks Tipe | Representasi ABI (x86-64) | Ukuran / Penjajaran | Keterangan |
|---|---|---|---|
| `*T`, `*tetap T`, `*volatil T`, `*tetap volatil T` | `T*`, `const T*`, `volatile T*`, `const volatile T*` | `8 B` / `8 B` (`4 B` di 32-bit) | Pointer mentah; dereferensi, indeks, aritmetika pointer, & cast integer→pointer wajib di dalam `bahaya { ... }` |
| `[T; N]` | `MhdArray<T, N>` | `N * ukuran(T)` / `sejajar(T)` | Array ukuran tetap di stack/statis (`N` ekspresi konstan `usize`) |
| `&[T]`, `&tetap [T]` | `struct { T* data; size_t panjang; }` | `16 B` / `8 B` (`8 B` di 32-bit) | Irisan (*slice*) *non-owning* dengan panjang eksplisit (anti buffer-overread C) |
| `teks` (pada `profil inti`) | `MhdIrisan<const uint8_t>` | `16 B` / `8 B` | Literal UTF-8 statis tanpa heap/alokator |
| `Opsi<T>` / `T?` | `struct { T nilai; bool ada; }` (`struct { bool ada; }` untuk `Opsi<kosong>`) | `align_up(ukuran(T) + 1, sejajar(T))` (`1 B / 1 B` untuk `Opsi<kosong>`) | Nilai opsional tanpa null (`Opsi::Ada(v)` / `Opsi::Kosong`) |
| `Hasil<T, E>` | `struct { bool ok; union { T nilai; E galat; }; }` | `align_up(align_up(1, max_a) + max(sz(T), sz(E)), max_a)` | Pengembalian galat eksplisit tanpa exception (`Hasil::Ok(v)` / `Hasil::Galat(e)`) |
| `tugas(A, B): R` | `R (*)(A, B)` | `8 B` / `8 B` (`4 B` di 32-bit) | Pointer fungsi C-ABI murni (tanpa tangkapan closure / tanpa heap) |

### 2.3 Literal Numerik & Konversi Tipe Eksplisit

- Basis literal yang didukung: desimal (`1_000_000`), heksadesimal (`0xE85250D6u32`), biner (`0b1010_0101u8`), oktal (`0o755u32`).
- Akhiran tipe eksplisit: `u8`, `u16`, `u32`, `u64`, `i8`, `i16`, `i32`, `i64`, `usize`, `isize`, `f32`, `f64`.
- Literal bulat melebihi batas tipe tujuan (atau melebihi `UINT64_MAX`) ditolak pada tahap leksikal/pemeriksaan statis — tidak pernah diam-diam berubah menjadi `double`.
- Konversi antar-tipe numerik yang menyempit (*narrowing*) atau mengubah tanda (*signed* ↔ *unsigned*) **tidak pernah implisit** (`E002`); wajib ditulis eksplisit menggunakan `ekspresi sebagai Tipe`.

---

## 3. Semantik Luapan Aritmetika, Wrapping & Mode Kompilasi

### 3.1 Operator Aritmetika, Bitwise & Wrapping

- **Aritmetika terperiksa (`+`, `-`, `*`, `/`, `%`):**
  - Pada mode **`--aman`** (bawaan): luapan integer bertanda/tak bertanda, pembagian/modulo dengan nol, dan geser bit di luar lebar tipe (`>= lebar_bit`) diperiksa pada runtime dan memanggil handler `@panik` deterministik (tanpa *Undefined Behavior*).
  - Pada mode **`--cepat`** dan **`--kecil`**: pengecekan runtime dihilangkan untuk kecepatan maksimal / ukuran biner minimal.
- **Aritmetika wrapping eksplisit (`+%`, `-%`, `*%`):**
  - Selalu melakukan aritmetika modular dua-komplemen tepat sebesar lebar tipe (8/16/32/64-bit) di **semua mode** (`--aman`, `--cepat`, `--kecil`), penting untuk checksum Multiboot2 (`0u32 -% (sihir +% panjang)`), counter tiket spinlock, dan fungsi hash (FNV-1a).
- **Presedensi operator bit (`&`, `|`, `^`, `~`, `<<`, `>>`):**
  - Operator bitwise dan shift memiliki presedensi **lebih tinggi daripada perbandingan** (`==`, `!=`, `<`, `<=`, `>`, `>=`), menghindari jebakan klasik C pada ekspresi seperti `(bendera & MASK) == 0`.

### 3.2 Tabel Mode Kompilasi `profil inti`

| Flag CLI | Optimasi GCC | Makro Keamanan | Cek Luapan / Batas Array & Irisan | Sasaran Pemakaian |
|---|---|---|---|---|
| `--aman` *(bawaan)* | `-O2` | `-DMHD_AMAN=1` | **Aktif** (memanggil `@panik` bila meluap / keluar batas) | Pengembangan kernel, pengujian, & produksi berkeamanan tinggi |
| `--cepat` | `-O3` | `-DMHD_AMAN=0` | Nonaktif (nol overhead pemeriksaan) | Jalur panas (*hot path*) scheduler, kripto, & benchmark sistem |
| `--kecil` | `-Os` | `-DMHD_AMAN=0` | Nonaktif (prioritas ukuran kode minimal) | Bootloader terbatas ruang, firmware mikrokontroler, & seksi boot |

---

## 4. Tata Letak Memori, Atribut `@`, Bitfield & Evaluasi Waktu Kompilasi

### 4.1 Atribut Kompilasi (`@`)

| Atribut | Target Valid | Efek ABI & Kompilator |
|---|---|---|
| `@tataletak(c)` | `struktur`, `gabungan`, `enum` | Tata letak C ABI standar (urutan bidang sesuai deklarasi, padding alami) |
| `@padat` | `struktur`, `gabungan` | Penjajaran 1 byte tanpa padding (`__attribute__((packed))`) untuk GDT, IDT, header Multiboot2, deskriptor DMA |
| `@sejajar(N)` | `struktur`, `gabungan`, `enum`, `statis`, `lokal` | Memaksa alignment `N` byte (`N` wajib pangkat 2, mis. `@sejajar(4096)` untuk `TabelHalaman`) |
| `@milik` | `struktur` | Semantik *move-only* (kepemilikan tunggal); penggunaan nilai setelah `pindah` ditolak (`E005`) |
| `@masuk` | `tugas` | Titik masuk bare-metal (`extern "C"`, tanda tangan wajib `: tak_kembali`) |
| `@panik` | `tugas` | Handler panik freestanding (`(pesan: &tetap [u8]): tak_kembali`) |
| `@ekspor` | `tugas`, `statis` | Ekspor simbol C ABI tanpa name-mangling (juga tersedia via awalan `ekspor tugas`) |
| `@bagian("...")` | `statis`, `tugas` | Menempatkan simbol ke seksi ELF/COFF khusus (mis. `@bagian(".multiboot2")`) |
| `@interupsi` | `tugas` | Menandai Interrupt Service Routine (ISR) |
| `@tanpa_prolog` | `tugas` | Fungsi *naked* tanpa prolog/epilog stack (`__attribute__((naked))`) |
| `@konvensi("...")` | `tugas`, `eksternal` | Konvensi pemanggilan eksplisit: `"c"`, `"sysv"`, `"win64"`, `"uefi"`, `"stdcall"`, `"fastcall"` |
| `@jika(kondisi)` | deklarasi | Kompilasi kondisional berbasis arsitektur/target |

### 4.2 Bitfield Deterministik

Struktur dapat mendeklarasikan bitfield pada tipe bulat/`logika` dengan sintaks `nama: Tipe : lebar_bit`:

```mohede
struktur EntriHalaman {
    hadir: u64 : 1,
    tulis: u64 : 1,
    pengguna: u64 : 1,
    // ...
    alamat: u64 : 40,
    cadangan: u64 : 11,
    tanpa_eksekusi: u64 : 1,
}
```

- `LayoutEngine` mengepak bitfield ke unit penyimpanan tipe dasarnya (mis. 64 bit total = tepat 8 byte) dan menolak bitfield yang melebihi lebar tipe dasarnya dengan **`E011`**.

### 4.3 Intrinsik Waktu Kompilasi & `pastikan_kompilasi`

- `ukuran(T)` → ukuran byte tipe `T` (`usize`) dievaluasi saat kompilasi.
- `sejajar(T)` → penjajaran byte tipe `T` (`usize`) dievaluasi saat kompilasi.
- `geser(Struktur, bidang)` → offset byte bidang di dalam `Struktur` (`usize`) dievaluasi saat kompilasi.
- `pastikan_kompilasi(kondisi, "pesan")` → diverifikasi oleh `inti_checker.py` (`E008`) sekaligus dipancarkan sebagai `static_assert(...)` pada keluaran C++23 freestanding sehingga layout di Python IR dan GCC backend dijamin 100% cocok!

---

## 5. Jaminan Keamanan Statis (`E001`–`E012`) & Pembersihan `tunda`

Seluruh pelanggaran pada `profil inti` dihentikan pada waktu kompilasi dengan kode diagnostik terstandar, nomor baris/kolom, caret `^`, dan saran perbaikan Bahasa Indonesia:

| Kode | Kategori | Contoh Pelanggaran yang Ditolak |
|---|---|---|
| **`E001`** | Kemurnian `profil inti` | Pemakaian fitur dinamis (`kelas`, `tampilan`, `klien`, `semua`, `daftar`, `Layanan`, `cetak`, `reaktif`, `kekal`) |
| **`E002`** | Tipe & Konversi | Ketidakcocokan tipe, konversi menyempit/tanda implisit tanpa `sebagai`, jalur fungsi tidak mengembalikan nilai |
| **`E003`** | Gerbang `bahaya` | Dereferensi `*p`, indeks pointer `p[i]`, aritmetika pointer, cast int→ptr, `baca_volatil`/`tulis_volatil`, `rakitan`, `port_*`, `cpu_henti`, `interupsi_*`, pembacaan bidang `gabungan`, panggilan `eksternal "C"` di luar `bahaya { ... }` |
| **`E004`** | Inisialisasi Pasti | Membaca variabel lokal `buat x: u64` sebelum diberi nilai pada semua jalur kontrol |
| **`E005`** | Kepemilikan (`@milik` / `pindah`) | *Use-after-move*: membaca atau memindahkan kembali variabel bertipe `@milik` setelah `pindah x` |
| **`E006`** | Anti Kebocoran Stack | Mengembalikan alamat variabel/parameter lokal (`kembalikan &lokal`) atau irisan stack keluar dari fungsi |
| **`E007`** | Kelengkapan `cocokkan` | Pencocokan pola pada `enum`, `Opsi<T>`, atau `Hasil<T, E>` yang melewatkan varian tanpa cabang `lainnya` / `pola _` |
| **`E008`** | Asersi Kompilasi | `pastikan_kompilasi(...)` bernilai `salah` atau ekspresinya tidak konstan pada waktu kompilasi |
| **`E009`** | Imutabilitas | Mengubah variabel `tetap`, `statis tetap`, target pointer `*tetap T`, atau elemen irisan `&tetap [T]` |
| **`E010`** | Resolusi Simbol/Tipe | Variabel, fungsi, tipe, bidang struktur/gabungan, atau varian enum tidak dikenal; siklus ukuran tipe by-value |
| **`E011`** | Arity & Bitfield | Jumlah argumen panggilan tidak sesuai deklarasi; lebar bitfield `<= 0` atau melebihi lebar bit tipe dasarnya |
| **`E012`** | Batas & Atribut | Indeks array konstan di luar batas `[0..N-1]`, atribut tak dikenal/salah target, atau tanda tangan `@masuk`/`@panik` keliru |

### 5.1 Semantik `tunda` (LIFO Defer)

Pernyataan `tunda { ... }` (atau satu pernyataan `tunda kunci_lepas(k)`) dieksekusi otomatis dalam urutan **Last-In, First-Out (LIFO)** saat kontrol keluar dari blok leksikal tempat `tunda` berada — baik lewat akhir blok normal, `kembalikan`, `berhenti`, maupun `lanjut` — tanpa memerlukan mekanisme exception C++.

---

## 6. Atomik, MMIO Volatil, Rakitan Sebaris, FFI C ABI & Seksi Linker

### 6.1 Operasi Atomik & Pengurutan Memori

Pengurutan memori standar dipetakan langsung ke intrinsik atomik GCC/C11 (`__atomic_*`) tanpa pustaka runtime:

| Urutan Mohede | Pemetaan GCC/C11 | Semantik |
|---|---|---|
| `santai` | `__ATOMIC_RELAXED` | Atomisitas tanpa pengurutan memori lintas-variabel |
| `ambil` | `__ATOMIC_ACQUIRE` | Cegah pembacaan/penulisan berikutnya naik sebelum operasi ini (ambil kunci) |
| `lepas` | `__ATOMIC_RELEASE` | Cegah pembacaan/penulisan sebelumnya turun setelah operasi ini (lepas kunci) |
| `ambil_lepas` | `__ATOMIC_ACQ_REL` | Gabungan `ambil` + `lepas` untuk operasi RMW (`atomik_tambah`, CAS) |
| `urut` | `__ATOMIC_SEQ_CST` | Urutan konsisten sekuensial total |

Intrinsik atomik: `atomik_muat(ptr, urutan)`, `atomik_simpan(ptr, nilai, urutan)`, `atomik_tukar(ptr, nilai, urutan)`, `atomik_tambah(ptr, delta, urutan)`, `atomik_kurang(ptr, delta, urutan)`, `atomik_banding_tukar(ptr, &harap, baru, urutan_sukses, urutan_gagal)`, `pagar_memori(urutan)`.

### 6.2 MMIO Volatil, Memori Freestanding & Port I/O

- **MMIO Volatil (wajib `bahaya`):** `baca_volatil(ptr)`, `tulis_volatil(ptr, nilai)` pada `*volatil T` / `*tetap volatil T`.
- **Operasi Memori Freestanding (0 libc, wajib `bahaya`):** `salin_memori`, `isi_memori`, `geser_memori`, `banding_memori`.
- **Kontrol CPU & Port x86 (wajib `bahaya`):** `port_baca_u8`, `port_tulis_u8`, `port_baca_u16`, `port_tulis_u16`, `cpu_henti`, `interupsi_mati`, `interupsi_hidup`.
- **Petunjuk Spin-Wait Aman (tidak memerlukan `bahaya`):** `cpu_jeda()`.

### 6.3 Inline Assembly (`rakitan`)

```mohede
ekspor tugas uart_kirim_byte(port: u16, b: u8): kosong {
    bahaya {
        rakitan {
            "outb %0, %1"
            masukan("a"(b), "Nd"(port))
            rusak("memory")
        }
    }
}
```

### 6.4 Interoperabilitas FFI C ABI & Seksi Linker

- **Impor simbol C:** `eksternal "C" { tugas fw_baca_register(alamat: u32): u32 }` (tanpa alat eksternal *bindgen*; pemanggilan wajib di dalam `bahaya`).
- **Ekspor simbol C:** `ekspor tugas nama(...)` atau `@ekspor` menghasilkan linkage `extern "C"` yang dapat ditautkan langsung dengan C11, C++, Rust, atau assembly.
- **Penempatan seksi linker:** `@bagian(".multiboot2")` / `@bagian(".text.boot")` dipadukan dengan skrip linker GNU `ld` via `--skrip-tautan examples/linker_inti.ld` untuk menghasilkan citra biner datar (`--format biner`).

---

## 7. Kontrak Kemurnian Kompilator Freestanding

Setiap kompilasi `mohede build <file.mhd> --profil inti` wajib mematuhi kontrak keras berikut:

1. **Flag kompilator wajib (x86-64 bare-metal):**
   `-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only -fno-stack-protector -fno-asynchronous-unwind-tables -fno-tree-loop-distribute-patterns -mstringop-strategy=rep_byte -mno-ms-bitfields -fwrapv`
2. **Dilarang memakai `-march=native`** agar biner kernel portabel lintas CPU x86-64 generik.
3. **Verifikasi kemurnian objek (`verify_object_purity` via `nm` & `objdump`):**
   - `nm -u <obj.o>`: **0 simbol eksternal tak terpecahkan** untuk modul freestanding mandiri (selain deklarasi `eksternal "C"` eksplisit bila ada).
   - `objdump -d <obj.o>`: **0 register `xmm`/`ymm`/`zmm`** (bebas SSE/AVX di konteks kernel/ISR) dan **0 akses red-zone** `[rsp - N]`.
   - **0 referensi `__cxa_*`, `_Unwind_*`, `__gxx_personality*`, `_ZTI*`, `_ZTS*`** (bebas exception & RTTI).
4. **Inspeksi IR & Stack Statis:**
   - `--dump-ir` mencetak Typed Systems IR lengkap beserta ukuran, penjajaran, dan offset setiap struktur/bitfield.
   - `--laporan-stack` mencetak estimasi ukuran bingkai stack per fungsi dan mendeteksi siklus rekursi pada graf panggilan.

---

## 8. Perbandingan Arsitektur & Benchmark Sistem Terukur

### 8.1 Perbandingan Arsitektur untuk Fondasi Sistem Operasi

| Kriteria Fondasi OS | Mohede v3 `profil inti` | C (C11/C23) | C++ (C++23) | C# (NativeAOT) | Rust (`no_std`) | Zig |
|---|---|---|---|---|---|---|
| **Freestanding bawaan (0 libc/GC/runtime)** | **Ya** (`--profil inti`, 0 `nm -u`) | Ya | Parsial (STL umumnya butuh runtime/exceptions) | Tidak (butuh GC & runtime NativeAOT) | Ya (`#![no_std]`) | Ya |
| **Bebas exception/RTTI/red-zone/SSE secara bawaan** | **Ya** (otomatis & diverifikasi) | Manual via flag | Manual via flag | Tidak berlaku (managed) | Manual via target spec | Ya |
| **Isolasi operasi mentah (`bahaya`/`unsafe`)** | **Ya** (`E003`) | Tidak ada | Tidak ada | `unsafe` (tapi bergantung GC) | Ya (`unsafe`) | Tidak ada blok khusus |
| **Anti *use-after-move* & kebocoran stack** | **Ya** (`@milik`/`pindah` `E005`, `&lokal` `E006`) | Tidak ada | Tidak ada (hanya konvensi) | GC (bukan statis nol-overhead) | Ya (borrow checker penuh) | Tidak (manual) |
| **Slice dengan panjang eksplisit & `Hasil`/`Opsi`** | **Ya** (`&[T]`, `Hasil<T,E>`, `T?`, `E007`) | Tidak ada (pointer+len manual) | `std::span`/`expected` (tidak murni freestanding) | Ya (managed) | Ya | Ya |
| **Pembersihan deterministik tanpa exception** | **Ya** (`tunda` LIFO) | Tidak ada (`goto cleanup`) | RAII (kompleks dengan move/copy) | `using` / finalizer GC | RAII `Drop` | Ya (`defer`) |
| **FFI C ABI langsung tanpa *bindgen*** | **Ya** (`eksternal "C"` / `ekspor`) | Native | Ya (`extern "C"`) | P/Invoke / marshaling | Manual / butuh `bindgen` | Ya (`@cImport`) |
| **Keterbacaan Bahasa Indonesia alami** | **100% Bahasa Indonesia** | Inggris | Inggris | Inggris | Inggris | Inggris |

### 8.2 Hasil Benchmark Sistem Nyata (`python mohede.py bench --sistem`)

Pengukuran nyata dilakukan pada mesin pengembangan (Windows x86-64, MinGW-w64 GCC 14, `rustc -O`) menggunakan beban kerja identik: **2.000.000 iterasi** (1 pemanasan + 5 putaran, median ms) mencakup manipulasi bitfield *Page Table Entry* (PTE), alokator dorong cincin (*bump ring*), dan checksum FNV-1a 64-bit:

- **Checksum FNV-1a 64-bit terverifikasi identik di semua bahasa:** `0xaf1f0c4d46b46380`
- **Kemurnian objek Mohede `profil inti`:** `nm -u = 0`, `SSE/XMM = 0`, `RTTI/Exc = 0`

| Bahasa / Kompilator | Median (ms) | Relatif vs C | Ukuran Objek / Biner |
|---|---:|---:|---|
| **Mohede v3 `profil inti` (`--cepat`)** | **16.115 ms** | **1.03×** | **1.048 B** (`.o`), 92 KB exe |
| C (`gcc -O3`) | 15.644 ms | 1.00× | 2.218 B (`.o`), 92 KB exe |
| C++ (`g++ -O3`) | 16.289 ms | 1.04× | 2.583 B (`.o`), 92 KB exe |
| Rust (`rustc -O`) | 15.263 ms | 0.98× | 138.240 B (135 KB exe) |

> **Kesimpulan terukur:** Mohede v3 `profil inti` mencapai performa kelas bare-metal sejajar C/C++/Rust (selisih ~3% dari `gcc -O3`, sedikit lebih cepat dari `g++ -O3`) dengan ukuran berkas objek `.o` terkecil (`1.048 B`), nol simbol eksternal tak terpecahkan, nol instruksi SSE/XMM, dan nol runtime.

---

## 9. Contoh Terverifikasi di Repositori

1. [`examples/24_kernel_inti.mhd`](../examples/24_kernel_inti.mhd) + [`examples/linker_inti.ld`](../examples/linker_inti.ld) — Header Multiboot2 (`@bagian(".multiboot2")`), GDT/IDT (`@padat`), `EntriHalaman` bitfield 64-bit, `TabelHalaman` (`@sejajar(4096)`), driver VGA MMIO (`*volatil u16`), UART inline assembly (`rakitan`), `@panik`, dan `@masuk _start()`.
2. [`examples/25_alokator_atomik.mhd`](../examples/25_alokator_atomik.mhd) — `AlokatorDorong` (bump allocator), `AlokatorLempeng` (64B slab bitmap), `KunciPutar` (ticket spinlock atomik teruji multi-thread C11), `PenyanggaCincin` (ring buffer deterministik tanpa alokasi), dan bukti LIFO `tunda`.
3. [`examples/26_ffi_c_driver.mhd`](../examples/26_ffi_c_driver.mhd) — FFI C ABI dua arah (`eksternal "C"` + `ekspor tugas`), tabel dispatch pointer fungsi `TabelSyscall` (`[tugas(u64, u64): u64; 4]`), dan callback fungsi.

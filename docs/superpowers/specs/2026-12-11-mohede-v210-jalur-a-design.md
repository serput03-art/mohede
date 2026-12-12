# Desain Arsitektur: Mohede v2.1.0 — Jalur A (Kecepatan Setara C++/Rust + Static Type Checker + Pattern Matching + Native OOP & Multi-File)

Tanggal: 2026-12-11  
Versi Target: **Mohede 2.1.0** (naik dari `2.0.1`)  
Workspace: `D:\bahasa_baru`

---

## 1. Tujuan & Mengapa Sekarang (Intent & Why)

Pengguna menantang keraguan skeptis bahwa bahasa buatan lokal seperti Mohede tidak bisa menyamai standar rekayasa Python, Go, C#, C++, dan Rust. Untuk mematahkan keraguan tersebut dengan **bukti terukur dan dapat direproduksi siapa saja**, Mohede v2.1.0 menutup 4 celah teknis paling mencolok pada v2.0.1:

1. **Celah kecepatan vs C++/Rust**: `mohede/transpiler.py` saat ini membungkus setiap angka dalam `struct Nilai` (`std::variant`) dan melakukan dispatch runtime (`tambah`, `ltNilai`), sehingga loop native masih ~12 ns/iter (~11,5× Python), belum ~0,5–1,5 ns/iter (100×–250× Python, setara C++/Rust).
2. **Celah keamanan tipe statis vs C#/Rust**: anotasi tipe hanya dicek saat runtime, parameter fungsi belum menerima anotasi `: tipe`, dan `return_type` dibuang oleh parser.
3. **Celah ekspresivitas modern vs Rust/C#**: belum ada pattern matching `cocokkan` (literal, OR `|`, rentang `a..b`, binding + guard `jika`, `lainnya`).
4. **Celah cakupan native `.exe` vs Go/C++**: `impor`/`gunakan` multi-file, `kelas`/`warisi`/`ini`/`induk`/`adalah`, `JSON.urai`/`JSON.teks`, dan `Kripto.sha256` masih memaksa fallback ke interpreter Python.

---

## 2. Tujuan, Non-Tujuan & Anti-Tujuan

### Tujuan (Goals)
- **Unboxed Native C++23**: fungsi dan loop beranotasi/terinferensi `: bulat` (`long long` / `int64_t`), `: pecahan` (`double`), atau `: logika` (`bool`) dikompilasi ke operasi primitif C++23 murni tanpa boxing `Nilai`, mencapai **≥ 80×–250× lebih cepat dari Python 3** pada `mohede bench`.
- **Static Type Checker (`mohede/typechecker.py`)**: pemeriksaan tipe statis *gradual* sebelum eksekusi melalui `python mohede.py check --ketat <file.mhd>` dan diagnostik otomatis di `mohede lsp` untuk kode beranotasi tipe (nol false positive untuk kode lama tanpa anotasi).
- **Pattern Matching (`cocokkan`)**: sintaks 100% Bahasa Indonesia yang berlaku sebagai ekspresi maupun pernyataan, dengan paritas penuh di interpreter dan transpiler native C++23.
- **Native Multi-File `impor`/`gunakan`, Native `kelas` OOP, Native `JSON` & `Kripto.sha256`**: program multi-file OOP Mohede dapat dibangun menjadi 1 file `.exe` mandiri tanpa Python.
- **Sinkronisasi 4 Lapis (`AGENTS.md`)**: Engine + CLI (`mohede/` & `mohede.py`), Ekstensi VS Code (`vscode-mohede/` + `mohede-2.1.0.vsix` tanpa peringatan), Dokumentasi & Contoh (`README.md`, `examples/08_ketat_pola_native_oop.mhd`), serta pengujian TDD 100% lulus.

### Non-Tujuan (Non-Goals untuk v2.1.0)
- Belum mengganti seluruh CLI Python menjadi `mohede.exe` standalone tanpa Python (itu **Jalur B / v3.0**).
- Belum mengompilasi `Layanan` HTTP server, `BasisData` SQLite, `Tampilan`, `Permainan`, `Jendela`, `Akal`, atau FFI C ABI ke native (itu **Jalur C / v2.2**).
- Belum menambahkan generics parametris (`daftar<T>`), trait/interface penuh, atau debugger DAP penuh.

### Anti-Tujuan (Anti-Goals — kegagalan meski secara teknis jalan)
- **Merusak kompatibilitas mundur**: semua 121 test yang ada saat ini (`test_nusascript.py` s.d. `test_v201_fixes.py`) dan seluruh contoh `examples/01..07` wajib tetap berjalan tanpa perubahan sintaks.
- **Bentrokan keyword**: kata `pola` atau `lainnya` tidak boleh mematahkan kode lama yang memakai nama variabel `pola` atau `lainnya`.
- **Perbedaan hasil Native vs Interpreter**: optimasi unboxed tidak boleh mengubah semantik pembagian (`5 / 2 == 2.5`) atau modulo bilangan negatif (`-1 % 5 == 4`) dibandingkan interpreter.
- **Dependensi eksternal Python**: seluruh `mohede/` dan `mohede.py` wajib tetap 100% Python 3.10+ stdlib.

---

## 3. Pendekatan yang Dipertimbangkan (Approaches)

| Pendekatan | Kelebihan | Kekurangan / Trade-Off | Keputusan |
|---|---|---|---|
| **Jalur A (Dipilih Pengguna):** Unboxed Native C++23 + Static Type Checker + `cocokkan` + Native `kelas`/`impor`/`JSON`/`Kripto` | Langsung memberi bukti angka benchmark setara C++/Rust (100×+ Python), menangkap bug tipe pra-eksekusi, dan mengompilasi aplikasi OOP multi-file ke `.exe` | Masih memakai Python saat transpilasi (belum `mohede.exe` self-hosted) | **Dipilih** |
| **Jalur B:** Self-hosted `mohede.exe` dalam C++23 murni | Menghilangkan ketergantungan Python sejak hari pertama | Ruang lingkup besar; kecepatan awal VM masih di bawah C++ unboxed dan butuh waktu lama untuk menyamai cakupan fitur v2.0.1 | Ditunda ke v3.0 |
| **Jalur C:** Native HTTP Server (`Layanan`) + SQLite + Work-Stealing + FFI | Memperkuat backend ala Go | Belum menaikkan kecepatan komputasi inti maupun keamanan tipe statis | Ditunda ke v2.2 |

---

## 4. Desain Teknis Terperinci

```mermaid
flowchart LR
    SRC[".mhd + impor/gunakan"] --> LEX["Lexer (MATCH, DOTDOT, PIPE)"]
    LEX --> PARSE["Parser (param_types, return_type, MatchExpr)"]
    PARSE --> TC["TypeChecker (mohede/typechecker.py)"]
    TC -- "mohede check --ketat & LSP" --> DIAG["Diagnostik Tipe Statis"]
    PARSE --> INTERP["Interpreter (paritas penuh)"]
    PARSE --> BUNDLE["Module Bundler (impor/gunakan)"]
    BUNDLE --> SPEC["Typed Specialization Analysis"]
    SPEC --> CPP["Transpiler C++23 (Unboxed + OOP + Match + JSON + SHA256)"]
    CPP --> EXE["Standalone .exe (-O3 -march=native -flto)"]
```

### 4.1 Perubahan Lexer, Parser & AST

1. **Token baru di `mohede/lexer.py`:**
   - Kata kunci baru: `"cocokkan": "MATCH"` (100% Bahasa Indonesia; tidak menabrak identifier di seluruh codebase).
   - Operator baru: `".."` → `DOTDOT` (diletakkan *setelah* pengecekan `"..."` `DOTDOTDOT` agar spread `...` tetap diprioritaskan!), dan `"|"` → `PIPE` (diletakkan *setelah* `"||"` `OR`).
   - Kata `pola` dan `lainnya` (serta `_`) di-parse **secara kontekstual** hanya di dalam blok `cocokkan { ... }`, sehingga tidak dijadikan keyword global dan tidak merusak variabel biasa bernama `pola`/`lainnya`.

2. **Node AST di `mohede/ast_nodes.py`:**
   - `FnDecl` dan `Lambda` ditambah field opsional berkompatibilitas mundur:
     - `param_types: Dict[str, Optional[str]] = field(default_factory=dict)`
     - `return_type: Optional[str] = None`
     - `params` tetap `List[Tuple[str, Any]]` agar seluruh kode pemanggil lama tetap kompatibel.
   - Node baru untuk pattern matching:
     - `MatchPattern(Node)`: `kind` (`"literal"`, `"range"`, `"bind"`, `"wildcard"`), `value` (AST literal/unary literal untuk `"literal"`, `(start_expr, end_expr)` untuk `"range"`, `name: str` untuk `"bind"`).
     - `MatchArm(Node)`: `patterns: List[MatchPattern]`, `guard: Optional[Node]`, `body: Any`, `body_is_block: bool`, `is_default: bool`.
     - `MatchExpr(Node)`: `subject: Any`, `arms: List[MatchArm]`.

3. **Aturan Parser (`mohede/parser.py`):**
   - `_parse_optional_type()` mendukung nama tipe tunggal maupun ber-namespace modul `IDENT ('.' IDENT)*` (mis. `Vek.Vektor`), begitu pula klausa `warisi` pada `parse_class` (`kelas Anak warisi Mod.Induk`) *(keputusan desain)*.
   - `parse_params()` menerima anotasi tipe opsional per parameter: `nama [: tipe] [= default]` (memakai helper `parse_params_typed()` agar pemanggil lama tetap aman).
   - `parse_fn_decl()` dan `_parse_lambda()` menyimpan hasil `_parse_optional_type()` ke `return_type` (sebelumnya dibuang!).
   - `cocokkan <ekspresi> { ... }` di-parse di `parse_primary()` (sehingga otomatis valid baik sebagai ekspresi `buat x = cocokkan v { ... }` maupun sebagai pernyataan lewat `ExprStmt`!).
   - Bentuk arm di dalam `cocokkan`:
     - `pola <pat1> [| <pat2> ...] [jika <guard>] => <ekspresi | { blok }>`
     - `lainnya => <ekspresi | { blok }>` (atau `pola _ => ...`)
     - Pemisah antar arm: baris baru, `;`, atau `,` (opsional).
   - **Paritas runtime tipe (keputusan desain):**
     - `interpreter._check_type` dan C++ `cekTipe` diperluas mendukung `kosong`, `tugas`, serta nama `kelas` (termasuk pewarisan `warisi` dan `Mod.Kelas`).
     - Fungsi bertipe (termasuk fungsi *non-unboxed* di C++23 seperti `tugas f(a: teks, h: Hewan): kosong`) memverifikasi tipe parameter & nilai kembalikan saat runtime di kedua backend.
     - `Environment` menyimpan tipe deklarasi variabel beranotasi eksplisit (`var_types`) sehingga penugasan ulang yang melanggar anotasi (`buat x: bulat = 1; x = "a"`) juga ditolak di runtime, selaras dengan static checker dan variabel unboxed C++.
     - Pada `asinkron tugas f(): T`, `: T` menandai tipe nilai *hasil `tunggu`* (di static checker: `f()` bertipe `task<T>`, `tunggu f()` bertipe `T`; di runtime: `T` diverifikasi saat worker selesai).

---

### 4.2 Static Type Checker (`mohede/typechecker.py`)

Modul baru murni stdlib dengan API publik `check_program(program, filename="<input>", source="", strict=True, source_path=None) -> List[TypeDiagnostic]`.

- **Representasi tipe kanonis (`_norm_type`):**
  - `"bulat"` (alias: `int`, `integer`)
  - `"pecahan"` (alias: `float`)
  - `"angka"` (alias: `number` — supertype dari `bulat` dan `pecahan`)
  - `"teks"` (alias: `string`, `str`)
  - `"logika"` (alias: `bool`, `boolean`)
  - `"daftar"` (alias: `list`, `array`)
  - `"objek"` (alias: `map`, `dict`)
  - `"kosong"` (alias: `null`, `nil`)
  - `"tugas"` (fungsi/lambda)
  - `"task:<T>"` (hasil panggilan `asinkron tugas ...: T`; `tunggu` membuka bungkus menjadi `T`)
  - `"kelas:<Nama>"` (untuk deklarasi `kelas Nama`, termasuk `Mod.Kelas`)
  - `"semua"` (alias: `any` — default gradual typing untuk kode tanpa anotasi)
- **Model Gradual Typing (Keputusan Pengguna):**
  - Deklarasi tanpa anotasi eksplisit seperti `buat x = 5` tetap bertipe `"semua"` (gradual ala TypeScript), sehingga penugasan ulang dinamis tetap sah dan seluruh `examples/01..07` lulus `--ketat` maupun LSP tanpa false positive.
  - Deklarasi/parameter dengan anotasi eksplisit (`buat x: bulat = 5`, `tugas f(a: bulat): teks`) mengunci tipenya secara statis dan menolak ketidakcocokan pada deklarasi, penugasan ulang, argumen panggilan, dan `kembalikan`.
- **Aturan kompatibilitas (`is_assignable(expected, actual)`):**
  - `"semua"` cocok dengan semua tipe di kedua arah (menjaga gradual typing bebas false positive).
  - `"angka"` menerima `"bulat"` dan `"pecahan"`; `"pecahan"` juga menerima `"bulat"` (selaras dengan runtime `_check_type` di `interpreter.py`).
  - `"kelas:Anak"` cocok ke `"kelas:Induk"` bila `Anak warisi Induk` (rantai pewarisan).
- **Batas Exact `strict=False` (LSP) vs `strict=True` (`mohede check --ketat`) *(keputusan desain)*:**
  - **Aktif di KEDUANYA (`strict=False` & `strict=True`):**
    1. Variabel belum dideklarasikan (kecuali builtin, modul global, `ini`/`induk`/`hasil`, dan runtime browser di dalam `ClientBlock`).
    2. Penugasan ulang ke `tetap` (konstanta).
    3. Ketidakcocokan tipe pada `buat x: T = expr` dan assignment `x = expr` (untuk variabel beranotasi eksplisit non-`semua`).
    4. Ketidakcocokan arity dan tipe argumen saat memanggil fungsi/metode kelas/konstruktor bertipe.
    5. Ketidakcocokan tipe `kembalikan expr` terhadap `return_type` fungsi (termasuk jalur tanpa `kembalikan` jika `return_type` bukan `kosong`/`semua`).
    6. Operator aritmetika/perbandingan yang jelas salah secara statis (mis. `teks - bulat`, `teks * teks`, `logika / bulat`; tetap mengizinkan `teks + apa_saja` atau `teks * bulat` sesuai semantik Mohede!).
    7. **Pemeriksaan anggota kelas idiomatik Mohede *(keputusan desain)*:** indeks field kelas dikumpulkan dari `ClassDecl.fields` **DAN** seluruh penugasan `ini.<field> = ...` di dalam `baru()` serta metode kelas sepanjang rantai `warisi`. Pembacaan field tak dikenal (`obj.typo`) atau pemanggilan metode tak dikenal (`obj.salah()`) pada objek bertipe `kelas:<Nama>` dilaporkan sebagai error statis; penulisan atribut eksternal dinamis (`obj.extra = ...`) tetap diizinkan agar kompatibel dengan pola dinamis Mohede.
    8. Resolusi `impor`/`gunakan` (bila `source_path` diberikan) mengindeks signature fungsi/kelas yang diimpor.
    9. Pemeriksaan `cocokkan`: tipe literal/rentang pola kompatibel dengan tipe `subject` bila diketahui secara statis, serta rentang `a..b` wajib numerik.
  - **Tambahan khusus `strict=True` (`mohede check --ketat`):**
    10. File `impor`/`gunakan` yang tidak ditemukan dilaporkan sebagai error statis (di LSP diabaikan bila belum ada di disk).
    11. `cocokkan` tanpa cabang default tak bersyarat (`lainnya` atau `pola _`) yang ditugaskan ke variabel bertipe non-`kosong`/non-`semua` atau dikembalikan dari fungsi bertipe non-`kosong`/non-`semua` dilaporkan sebagai error exhaustiveness (karena berpotensi menghasilkan `kosong`).
- **Integrasi CLI & LSP:**
  - `python mohede.py check [--ketat] <file.mhd>`: flag `--ketat` (alias `--strict`) menjalankan `check_program(..., strict=True)`; bila ada error, cetak dengan format `MohedeError` (baris, kolom, caret `^`) dan keluar dengan kode `1`.
  - `mohede/lsp.py`: di `_diagnostics()`, setelah AST valid, jalankan `check_program(..., strict=False)` untuk melaporkan error tipe nyata ke VS Code tanpa mengganggu file tanpa anotasi.

---

### 4.3 Native C++23 Unboxed Typed Specialization (`mohede/transpiler.py`)

Ini inti pembuktian kecepatan setara C++/Rust:

1. **Analisis Tipe Lokal & Fungsi (`_analyze_unboxed` — Keputusan Pengguna: Eksplisit + Inferensi Otomatis Lokal):**
   - `transpile_program(program, source_path=None, enable_unbox=True)` mendukung flag `enable_unbox` (default `True`; `False` hanya dipakai internal untuk benchmark pembanding mode `Nilai` boxed).
   - Menentukan tipe primitif native untuk variabel & fungsi yang **100% aman di-unbox** baik dari **anotasi eksplisit** (`: bulat`, `: pecahan`, `: logika`) maupun **inferensi otomatis pada variabel lokal/loop tanpa anotasi** yang terbukti murni primitif:
     - `"i64"` (`long long`): `bulat`, atau variabel lokal/loop yang diinisialisasi literal integer dan seluruh penugasan/update-nya tetap `i64` (`+`, `-`, `*`, `%`, `++`, `--`, panggilan fungsi unboxed `i64`, `cocokkan` bertipe `i64`).
     - `"f64"` (`double`): `pecahan`, atau variabel lokal yang hanya menerima operasi floating-point/`i64`/`f64`.
     - `"bool"` (`bool`): `logika`, atau variabel lokal yang hanya menerima literal boolean / operasi logika & perbandingan.
   - **Konservatif & Aman:** jika sebuah variabel kapan saja diberi nilai non-primitif (string, list, map, null, hasil fungsi dinamis), ditangkap oleh closure/latar mutabel, atau merupakan global level-atas yang dimutasi dari fungsi dinamis tanpa anotasi, variabel itu **tetap memakai `Nilai`** — tidak pernah salah tipe atau crash.

2. **Pembuatan Kode Dual-Entry untuk Fungsi Bertipe:**
   - Untuk fungsi `tugas fib(n: bulat): bulat` (non-async, tanpa `izin`), transpiler menghasilkan:
     - **Versi unboxed murni:** `static long long f_fib__u(long long n_n) { ... }` (tanpa alokasi, tanpa `Nilai`, tanpa branch `variant`, mendukung `syarat`/`jamin` langsung dengan `bool`/`long long`!).
     - **Wrapper `Nilai`:** `Nilai f_fib(Nilai n_n) { return Nilai(f_fib__u(keIntStrict(n_n))); }` (untuk pemanggil dinamis, `FnPtr`, default overload, `paralelPeta`, dll.).
   - Ketika kode unboxed memanggil fungsi unboxed lain (termasuk rekursi `fib(n - 1) + fib(n - 2)`!), ia memanggil `f_fib__u(...)` **secara langsung**!
   - Untuk variabel lokal terunbox di `main()` atau di dalam fungsi biasa (mis. loop `selama i < 10000000` dengan `buat i: bulat = 0` dan `buat total: bulat = 0`):
     - Dideklarasikan langsung sebagai `long long n_i = 0LL;` / `double n_x = 0.0;` / `bool n_ok = false;`!
     - Di dalam loop, `n_total += n_i; n_i += 1LL;` terkompilasi oleh `g++ -O3 -march=native -flto` menjadi instruksi register/SIMD murni!
     - Saat variabel unboxed dipakai di konteks `Nilai` (mis. `cetak(total)`, `xs.push(i)`, atau map literal), otomatis dibungkus `Nilai(n_total)` **di batas keluar saja**, bukan di dalam loop!

3. **Jaminan Paritas Semantik:**
   - Pembagian `/`: `a / b` pada dua `i64` tetap mengecek `b == 0` (`gagal("Pembagian dengan nol")`) dan menghasilkan `double` (`(double)a / (double)b`) — persis seperti interpreter!
   - Modulo `%`: helper inline `static inline long long ns_mod_i64(long long a, long long b)` yang mengecek `b == 0` dan memakai semantik floored modulo Python (`long long r = a % b; return (r != 0 && ((r < 0) != (b < 0))) ? r + b : r;`) — tetap unboxed tanpa `Nilai` dan 100% identik dengan interpreter!
   - Perpangkatan `**` pada `i64` dengan eksponen non-negatif memakai integer pow / `pow(double)` yang sesuai aturan interpreter.

4. **Upgrade Benchmark (`mohede.py bench`) — Bebas Kecurangan Constant-Folding *(keputusan desain)*:**
   - Mempertahankan benchmark lama (`[1..3]` untuk kompatibilitas `test_v3.py`/`test_v5.py`) dan menambahkan bagian **`[4. Mode Ketat Unboxed C++23 vs Python 3]`**:
     - **Loop integer non-collapsible** (mis. rekurensi LCG/hash `acc = (acc * 31 + i) % 1000000007` — bukan `total += i` yang bisa dilipat `O(1)` oleh GCC SCEV `-O3`!) sehingga setiap iterasi benar-benar dieksekusi CPU secara jujur dan tidak bisa dibantah skeptis!
     - **Rekursi `fib(35)` bertipe `: bulat`** (unboxed `f_fib__u` vs Python 3) — murni call-overhead & integer ALU tanpa kemungkinan folding!
     - **Paralel Multi-Core `: bulat` bebas GIL** (`paralelPeta` memanggil fungsi unboxed).
   - Menampilkan perbandingan `ns/iter` untuk Python 3 vs Native `Nilai` (`enable_unbox=False`) vs Native **Unboxed C++23** (`enable_unbox=True`).

---

### 4.4 Pattern Matching (`cocokkan`) — Interpreter & Native

- **Sintaks:**
  ```mohede
  buat hasil = cocokkan nilai {
      pola 0 => "nol"
      pola 1 | 2 | 3 => "kecil"
      pola 4..10 => "sedang"
      pola x jika x > 10 => "besar: ${x}"
      lainnya => "negatif"
  }
  ```
- **Semantik evaluasi (identik di interpreter & native):**
  - `subject` dievaluasi **tepat satu kali**.
  - Setiap arm dievaluasi dari atas ke bawah:
    - `literal`: cocok bila `values_equal(subject, val)` (`samaNilai`).
    - `range` (`a..b`): cocok bila `subject`, `a`, `b` numerik (bukan `bool`) dan `a <= subject <= b` (inklusif).
    - `bind` (`pola x`): selalu cocok dan mengikat `x = subject` di scope lokal arm (jika ada guard `jika cond`, dievaluasi di scope tersebut; jika guard salah, lanjut ke arm berikutnya!).
    - `wildcard` (`pola _` atau `lainnya`): selalu cocok (tetap mendukung guard bila ditulis `pola _ jika ...`).
  - Jika arm cocok:
    - Ekspresi `=> expr`: mengembalikan hasil `expr`.
    - Blok `=> { ... }`: mengeksekusi blok di scope arm; bila ada `kembalikan` di dalam blok, tetap berperilaku seperti `return` dari fungsi pembungkusnya (sama dengan `if { ... }` di Mohede), dan nilai ekspresi blok `cocokkan` tanpa nilai eksplisit adalah `kosong` (atau nilai pernyataan terakhir jika berupa `ExprStmt` tunggal — **pilihan desain**: konsisten dengan blok Mohede: blok `{ ... }` pada arm mengembalikan nilai ekspresi pernyataan terakhir jika berupa `ExprStmt`, selainnya `kosong`, sehingga `pola x => { buat y = x * 2; y + 1 }` terasa alami seperti Rust!).
  - Jika tidak ada arm yang cocok: mengembalikan `kosong` (`Nilai()`).
- **Transpilasi C++23:**
  - Dikompilasi menjadi IIFE C++ `[&]() -> Nilai { Nilai _sub = ...; if (...) { ... } else if (...) { ... } return Nilai(); }()` (dan jika seluruh arm menghasilkan tipe unboxed yang sama di dalam konteks unboxed, menghasilkan `long long`/`double`/`bool` langsung!).
  - **Penting tentang `kembalikan`/`berhenti`/`lanjut` di dalam blok arm `cocokkan`**: jika `cocokkan` dipakai sebagai *statement* (`ExprStmt(MatchExpr)`), emit langsung sebagai `if / else if` block tanpa membungkus lambda C++, sehingga `kembalikan`, `berhenti`, dan `lanjut` di dalam arm bekerja 100% native! Jika dipakai sebagai *ekspresi* yang mengandung `ReturnStmt`/`BreakStmt`/`ContinueStmt`, tolak dengan `UnsupportedFeature` agar fallback aman ke interpreter.

---

### 4.5 Native Multi-File `impor`/`gunakan`, Native `kelas` OOP, `JSON` & `Kripto.sha256`

1. **Multi-File Bundler di `transpiler.py` (`transpile_program(program, source_path=None)`):**
   - `mohede.py` (`cmd_build`, `cmd_run`) meneruskan `source_path=Path(args.file).resolve()` ke `transpile_program`.
   - Saat menemukan `ast.ImportStmt` top-level:
     - Resolusi file memakai helper bersama yang diekstrak dari `interpreter.py` (mendukung file relatif, `.mhd`, `paket/`, `paket_mohede/`, dan `mohede.toml` `[proyek].entry`).
     - Deteksi siklus impor (`_import_stack`) → melempar `MohedeError("Circular import ...")` persis seperti interpreter.
     - Cache modul yang sudah di-bundle per canonical path (dieksekusi sekali saja).
     - Setiap modul dikompilasi ke namespace C++ unik (`m_<id>_...`): fungsi & variabel top-level modul di-prefix agar tidak bentrok, inisialisasi dijalankan lewat fungsi `init_mod_<id>()` pada posisi pernyataan `impor`/`gunakan` di `main()`, dan objek namespace-nya direpresentasikan sebagai `Nilai::peta(...)` berisi fungsi & nilai ekspor (atau properti dinamis via getter/setter map sehingga mutasi `Alias.x = 2` dan `Alias.fungsi()` bekerja konsisten!).
     - Jika file impor memakai fitur interpreter-only (mis. `Layanan`, `BasisData`, `Jendela`), transpiler otomatis melempar `UnsupportedFeature` sehingga `mohede run` fallback mulus ke interpreter.

2. **Native `kelas` / `warisi` / `ini` / `induk` / `adalah`:**
   - Tambahkan `struct ObjekKelasMohede { string namaKelas; map<string, Nilai> fields; };` pada `CPP_PRELUDE` dengan `tagEkstra = 3` di `Nilai` (`isObjekKelas()`, `tipeNama` → `"instance:" + namaKelas` atau nama kelas yang sama dengan `interpreter.py:type_name` yaitu `f"instance<{cls.name}>"` — **cek persis `type_name` di `interpreter.py`** agar 100% paritas!).
   - Untuk setiap `ClassDecl`:
     - Tabel pewarisan statis `kelasIndukMap[namaAnak] = namaInduk` untuk fungsi native `ns_adalah(obj, namaKelas)` / `adalah(obj, NamaKelas)`.
     - Konstruktor native `Nilai cls_<Nama>__buat(const vector<Nilai>& args)`: membuat `ObjekKelasMohede`, menjalankan inisialisasi field default dari induk ke anak, lalu memanggil metode `baru` bila ada, dan mengembalikan instance.
     - Nama kelas `Nama` didaftarkan sebagai objek `Nilai` (callable + penanda nama kelas untuk `adalah(x, Nama)`).
     - Metode `m(p1, p2)` dikompilasi sebagai `Nilai mth_<Kelas>_<m>(Nilai n_ini, Nilai p1, Nilai p2)`.
     - Di dalam metode: `ini` merujuk ke `n_ini`; `induk.metode(...)` / `induk.baru(...)` langsung men-dispatch ke `mth_<Induk>_<metode>(n_ini, ...)` (mengikuti rantai pewarisan secara statis!).
     - `panggilMethod(obj, name, args)` untuk `obj.isObjekKelas()` mencari metode pada tabel metode kelas lalu ke induknya, atau memanggil closure field jika nama ada di `fields`; `ambilAnggota`/`tetapkanAnggota` membaca/menulis `obj->fields`.
   - Mendukung `kelas` baik di file utama maupun di modul hasil `impor`/`gunakan`!

3. **Native `JSON` & `Kripto.sha256`:**
   - `JSON.urai` / `JSON.parse` → memanggil `JsonParserMohede` yang sudah diperkeras di v2.0.1.
   - `JSON.teks` / `JSON.stringify` → memanggil `tulisJsonNilai` (mendukung argumen opsional `rapi` / pretty-print 2 spasi untuk paritas dengan `stdlib_extra.py`!).
   - `Kripto.sha256` / `Crypto.sha256` → implementasi SHA-256 RFC 6234 murni C++23 (~60 baris, zero dependencies) menghasilkan 64 karakter hex lowercase identik dengan `hashlib.sha256`.

---

### 4.6 Sinkronisasi 4 Lapis (Ekstensi VS Code, Dokumentasi, Contoh & Pengujian)

- **Lapis 1 (Engine & CLI):** `mohede/__init__.py` (`2.1.0`), `mohede/lexer.py`, `mohede/ast_nodes.py`, `mohede/parser.py`, `mohede/typechecker.py` (baru), `mohede/interpreter.py`, `mohede/transpiler.py`, `mohede/lsp.py`, `mohede.py`.
- **Lapis 2 (VS Code Extension):** `vscode-mohede/package.json` (`2.1.0`), `syntaxes/mohede.tmLanguage.json` (`cocokkan`, `pola`, `lainnya`, `..`, `|`), `languageData.js` (completion/hover/diagnostics untuk `cocokkan`, parameter bertipe `tugas f(a: bulat): bulat`, serta pembaruan status native `JSON`/`Kripto.sha256`/`kelas`/`impor`), `snippets/mohede.json` (snippet `cocokkan` & fungsi bertipe ketat), `README.md`, `CHANGELOG.md`, lalu kemas `vscode-mohede/mohede-2.1.0.vsix` (0 peringatan) & pasang dengan `--force`.
- **Lapis 3 (Docs & Contoh):** `README.md` utama, `examples/08_ketat_pola_native_oop.mhd` + modul pendamping `examples/helper_vektor.mhd` yang mendemonstrasikan `check --ketat`, unboxed `: bulat`/`: pecahan`, `cocokkan`, `kelas`/`warisi`, `impor`, `JSON`, dan `Kripto.sha256` — dan bisa di-`build` langsung menjadi `.exe` native mandiri!
- **Lapis 4 (TDD Unit Tests):** `tests/test_v210.py` menguji semua 4 pilar (termasuk paritas interpreter vs native `.exe`, bukti lonjakan kecepatan unboxed vs Python, `check --ketat`, LSP type diagnostics, dan Node.js extension checks), plus pembaruan assert versi di `tests/test_v201.py` agar tetap kompatibel dengan `2.1.0`.

---

## 5. Keputusan yang Diserahkan ke Implementer (Left to the Builder)

- Detail penamaan internal fungsi C++ mangled (`f_*__u`, `mth_*`, `cls_*`, `m_*`).
- Struktur internal helper `mohede/module_resolver.py` (atau fungsi bersama di `interpreter.py`) untuk resolusi path impor agar interpreter, typechecker, transpiler, dan LSP memakai satu sumber kebenaran.
- Pengaturan jumlah iterasi persis pada sub-benchmark unboxed di `mohede bench --cepat` agar durasi benchmark tetap < 60 detik sambil akurat secara statistik.

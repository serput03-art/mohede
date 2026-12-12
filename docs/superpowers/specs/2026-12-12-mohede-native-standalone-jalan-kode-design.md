# Desain: Toolchain Mandiri C++23 (`bin/mohede.exe`) & Perintah Terminal `jalan.kode` (Mohede v2.2.0)

## 1. Tujuan & Latar Belakang
Saat ini runtime utama Mohede (`mohede.py` + `mohede/`) masih membutuhkan Python 3.10+ terpasang, sementara draf [native_cli/mohede_main.cpp](../../../native_cli/mohede_main.cpp) baru selesai sebagian (belum memiliki `main()`, belum dapat dikompilasi, dan belum mendukung Gaya Kertas v2.2.0, `cocokkan`, OOP `kelas`, `impor`, `check --ketat`, `rapikan`, maupun `build`). Selain itu, pengguna ingin bisa menjalankan program Mohede di terminal PowerShell maupun CMD dengan perintah super singkat dan alami: **`jalan.kode`**.

Tujuan desain ini:
1. Menjadikan `bin/mohede.exe` sebuah **binary C++23 mandiri** (`-O3 -std=c++23 -static -pthread`, 0 ketergantungan Python maupun DLL eksternal) yang sepenuhnya selaras dengan **Mohede v2.2.0** (termasuk seluruh **Gaya Kertas ramah anak**, `cocokkan`, OOP `kelas`/`warisi`/`ini`/`induk`/`adalah`, multi-file `impor`/`gunakan`, stdlib `Berkas`/`Waktu`/`JSON`/`Kripto`, `check --ketat`, `rapikan`/`fmt`, `build`, dan `repl`).
2. Menyediakan perintah terminal **`jalan.kode`** langsung dari folder mana saja di Windows (PowerShell 5.1 & CMD) menggunakan launcher di `D:\bahasa_baru\` (yang sudah ada di Windows User `PATH`), dengan pengalaman paling ramah pemula dan **auto-fallback transparan** ke `mohede.py` khusus untuk fitur stdlib Python (`Layanan`, `Tampilan`, `BasisData`, `Permainan`, `Jendela`, `KlienHTTP`, `Akal`, `tampilan`, `klien`, `komponen`, `modul`, `reaktif`, `kekal`, `asinkron`/`tunggu`, `jalankan latar`, `izin`, `kompilasi`).

## 2. Sasaran, Non-Sasaran & Anti-Sasaran
- **Sasaran (Goals):**
  - `g++ -O3 -std=c++23 -static -pthread -o bin/mohede.exe native_cli/mohede_main.cpp` terkompilasi bersih (0 error) dan menghasilkan satu `.exe` mandiri.
  - Paritas 100% output antara `bin/mohede.exe` dan `python mohede.py run --interpret` untuk `examples/01_dasar.mhd`, `examples/05_benchmark_kecepatan.mhd`, `examples/08_ketat_pola_native_oop.mhd`, dan `examples/09_gaya_kertas_anak.mhd`.
  - Ketik `jalan.kode <file.mhd>` (atau `jalan.kode` tanpa argumen di folder proyek) di PowerShell 5.1 maupun CMD langsung berjalan menggunakan `bin/mohede.exe` tanpa memerlukan Python untuk seluruh kode inti & Gaya Kertas.
  - Flag `--tanpa-python` pada `bin/mohede.exe` menonaktifkan auto-fallback Python (penting untuk pengujian kemandirian 100% dan lingkungan tanpa Python).
  - Seluruh 153 unit test lama tetap hijau 100%, ditambah suite TDD baru (`tests/test_native_cli.py`) yang memverifikasi kompilasi `bin/mohede.exe`, kemandirian `--tanpa-python`, paritas Gaya Kertas/OOP/`cocokkan`/`impor`/`check --ketat`/`rapikan`/`build`, dan resolusi `jalan.kode` di PowerShell & CMD.
- **Non-Sasaran (Non-Goals):**
  - Tidak menulis ulang HTTP server (`Layanan`), SQLite (`BasisData`), GUI tkinter (`Permainan`/`Jendela`), maupun `Akal` di C++23 pada tahap ini (tetap ditangani auto-fallback ke `mohede.py`).
  - Tidak mengubah perilaku `python mohede.py ...` atau `mohede.cmd` agar kompatibilitas mundur seluruh 153 test lama dan `test_v220.py` (`mohede.cmd` menggunakan `%~dp0mohede.py`) tetap 100% terjaga.
  - Tidak mem-bump versi bahasa ke `2.3.0` (tetap **Mohede `2.2.0`** agar selaras dengan rilis & `.vsix` saat ini; dokumentasi & README diperbarui mencantumkan `jalan.kode` dan `bin/mohede.exe`).
- **Anti-Sasaran (Anti-Goals):**
  - Jangan sampai `jalan.kode` gagal diam-diam atau memunculkan error mentah jika pengguna berada di folder kosong atau memakai fitur Python-only tanpa Python terpasang — pesan harus selalu jelas dalam Bahasa Indonesia.
  - Jangan sampai `bin/mohede.exe` ikut ter-commit besar-besaran ke Git tanpa kontrol: `bin/` tetap di `.gitignore` (dibangun lewat skrip/perintah build lokal atau `tests/test_native_cli.py` saat perlu), sementara seluruh sumber C++ di `native_cli/` dan launcher `jalan.kode.cmd` masuk ke Git.

## 3. Batasan Teknis (Constraints)
- Compiler tersedia di host: MinGW-W64 `g++ 14.0.1` (`-O3 -std=c++23 -static -pthread`), OS Windows (PowerShell 5.1 + CMD).
- `D:\bahasa_baru` sudah ada di Windows User `PATH`; pengujian langsung membuktikan `jalan.kode.cmd` di dalam folder `PATH` dapat dipanggil dengan mengetik persis `jalan.kode` di PowerShell 5.1 maupun CMD.
- Zero external C++ libraries (C++23 standard library + Win32 minimal bila perlu untuk UTF-8 console `SetConsoleOutputCP(CP_UTF8)`).
- Zero external Python dependencies untuk seluruh test dan tooling Python.

## 4. Pendekatan yang Dipertimbangkan & Keputusan
1. **Pendekatan 1 (Dipilih Pengguna):** Melengkapi `native_cli/` → `bin/mohede.exe` C++23 mandiri penuh v2.2.0 (Gaya Kertas + `cocokkan` + OOP `kelas`/`warisi`/`ini`/`induk`/`adalah` + `impor` + `Berkas`/`Waktu`/`JSON`/`Kripto.sha256` + `check --ketat` + `rapikan` + `build` + `repl`) + launcher `jalan.kode.cmd` yang memanggil `bin\mohede.exe`, dengan auto-fallback transparan ke `mohede.py` **khusus** saat mendeteksi fitur/modul khusus Python (`Layanan`, `Tampilan`, `BasisData`, `Permainan`, `Jendela`, `KlienHTTP`, `Akal`, `tampilan`, `klien`, `komponen`, `modul`, `reaktif`, `kekal`, `asinkron`/`tunggu`, `jalankan latar`, `izin`, `kompilasi`).
2. **Pendekatan 2 (Ditolak):** 100% murni C++ tanpa fallback Python sama sekali — pengguna harus memakai perintah berbeda untuk proyek web/game/SQLite.
3. **Pendekatan 3 (Ditolak):** Cakupan parsial tanpa OOP/`impor`/`build` di C++ — contoh `08_ketat_pola_native_oop.mhd` belum mandiri tanpa Python.

## 5. Arsitektur Modular (`native_cli/`)

Daripada menumpuk 4.000+ baris di satu file monolitik, `native_cli/mohede_main.cpp` meng-`#include` header modular terpisah di `native_cli/` sehingga tetap dikompilasi dengan satu perintah `g++ -O3 -std=c++23 -static -pthread -o bin/mohede.exe native_cli/mohede_main.cpp`:

```
native_cli/
├─ mohede_ast.hpp      # CompileError, RuntimeError, NeedsPythonFallback, Value (Null/Int/Float/Bool/Str/List/Map/Func/Class/Instance/Module/Native), node AST lengkap
├─ mohede_lexer.hpp    # Lexer v2.2.0 (UTF-8 BOM, raw/triple string, ++/--, ..., .., ?, |, =>, komentar // # /* */)
├─ mohede_parser.hpp   # Parser v2.2.0 (100% Gaya Kertas kontekstual + cocokkan + kelas/warisi + impor/gunakan + syarat/jamin + for-C + ternary + spread + default param)
├─ mohede_checker.hpp  # TypeChecker gradual (`check --ketat` saja; `check` polos tetap sintaks-saja): scope undefined var, mutasi `tetap`, anotasi tipe lintas-file/subkelas `warisi`, arity, return-path, exhaustiveness `cocokkan`, uninitialized typed var
├─ mohede_vm.hpp       # Pre-exec static fallback scanner + VM evaluator + OOP kelas/warisi/ini/induk/adalah + impor multi-file + kontrak syarat/jamin + builtins + Berkas/Waktu/JSON/Kripto.sha256
├─ mohede_fmt.hpp      # Formatter 4-spasi atomik (`rapikan`/`fmt`, validasi seluruh file di memori sebelum menulis ke disk) untuk blok `{ }` & Gaya Kertas + `_braces_balanced` untuk REPL
├─ mohede_build.hpp    # Transpiler AST -> C++23 mandiri (`g++ -O3 -std=c++23 -static -pthread -o <out.exe>`) menghasilkan binary `.exe` bebas DLL & tanpa Python
└─ mohede_main.cpp     # Entry CLI (`mohede.exe` / dipanggil lewat `jalan.kode.cmd`) + UTF-8 console + smart entry detection + REPL + fallback terkontrol
```

### 5.1 Spesifikasi Perilaku `jalan.kode` & `bin/mohede.exe`
File launcher **`D:\bahasa_baru\jalan.kode.cmd`**:
```bat
@echo off
if exist "%~dp0bin\mohede.exe" (
    "%~dp0bin\mohede.exe" %*
) else (
    python "%~dp0mohede.py" %*
)
```
*(Keputusan builder: juga sediakan alias `bin\jalan.kode.exe` tidak diperlukan karena `jalan.kode.cmd` di `D:\bahasa_baru` langsung bekerja di PowerShell 5.1 & CMD tanpa duplikasi binary 2 MB, serta menyediakan skrip `native_cli/build_cli.ps1` untuk rebuild `bin/mohede.exe` satu perintah.)*

Pemetaan argumen pada `bin/mohede.exe`:
| Perintah di Terminal | Perilaku |
|---|---|
| `jalan.kode` *(tanpa argumen)* | Cari entry otomatis di direktori kerja saat ini secara berurutan: (1) field `entry` di `mohede.toml`, (2) `utama.mhd`, (3) `main.mhd`, (4) `index.mhd`, (5) jika tepat ada **1** file `*.mhd` di folder saat ini jalankan file itu; jika ada >1 file `.mhd` tampilkan daftar pilihan yang ramah; jika tidak ada file `.mhd` buka **REPL interaktif** |
| `jalan.kode halo.mhd` | Langsung jalankan `halo.mhd` pada VM C++23 mandiri |
| `jalan.kode run halo.mhd` / `jalan.kode jalankan halo.mhd` | Jalankan `halo.mhd` (mendukung flag `--tanpa-python`) |
| `jalan.kode periksa halo.mhd [--ketat]` / `check` | Validasi sintaks (dan dengan `--ketat` jalankan `mohede_checker.hpp`) |
| `jalan.kode rapikan <file\|folder> [--cek]` / `fmt` | Format 4-spasi deterministik (blok `{ }` & Gaya Kertas) |
| `jalan.kode build halo.mhd [-o out.exe]` | Kompilasi `halo.mhd` menjadi `.exe` native mandiri via `g++` tanpa Python |
| `jalan.kode repl` | REPL interaktif multi-baris (mendukung `{ }` & `maka ... selesai`) |
| `jalan.kode bench` | Benchmark cepat VM/Native C++23 |
| `jalan.kode versi` / `version` / `--version` | Cetak `Mohede 2.2.0 (Native Standalone C++23)` |
| Subcommand khusus Python (`dev`, `uji`, `paket`, `tambah`, `lepas`, `rekam`, `putar`, `lsp`, `init`) | Otomatis diteruskan ke `python <root>/mohede.py ...` (kecuali `--tanpa-python`, yang menampilkan pesan jelas) |

### 5.2 Mekanisme Auto-Fallback Python yang Aman, Statis & Deterministik *(Keputusan Teknis)*
1. **Deteksi Sintaks di Parser (`mohede_parser.hpp`):** Konstruksi khusus runtime Python (`tampilan`, `klien`, `komponen`, `modul`, `reaktif`, `kekal`, `asinkron`, `tunggu`, `izin`, `kompilasi`, `jalankan latar`) langsung melempar `NeedsPythonFallback(alasan)` sebelum eksekusi.
2. **Pemindaian Statis Pra-Eksekusi (`scanForPythonOnlyFeatures` di `mohede_vm.hpp`):**
   - Sebelum `VM::run()` mengeksekusi satu baris pun (sehingga **0 duplikasi** `stdout`, `stdin`, atau mutasi berkas!), pemindai AST rekursif menelusuri file utama dan grafik `impor`/`gunakan`-nya (sadar shadowing variabel lokal) untuk mendeteksi:
     - **Modul & builtin khusus Python:** `Layanan`/`Server`/`Http`, `Tampilan`/`Web`/`UI`, `BasisData`/`DB`/`Database`, `Permainan`/`Game`/`Kanvas`, `Jendela`/`Window`, `KlienHTTP`/`Ambil`/`Fetch`, `Akal`/`AI`, `Regex`/`Pola`, `tanyaAI`/`askAI`, `saluran`/`buatSaluran`/`channel`, `paralelPeta`/`parallelMap`.
     - **Method parsial khusus Python pada modul semi-native:** `Kripto.{uuid, sha512, hmacSha256, tokenAcak, sandiHash, sandiVerifikasi}`, `Waktu.{format, iso, tidurAsinkron}`, serta `Berkas.{bacaTeksAsinkron, tulisTeksAsinkron, bacaJSONAsinkron, tulisJSONAsinkron}` (beserta alias Inggrisnya).
   - Pemeriksaan serupa tetap dijaga sebagai pengaman sekunder saat runtime dispatch.
3. **Atomisitas `rapikan`/`fmt`:** Saat memformat folder, `mohede_fmt.hpp` mem-parse dan memformat **semua** file `.mhd` di memori dulu. Jika ada 1 file yang memicu `NeedsPythonFallback`, tidak ada satu pun file yang ditulis setengah jalan; perintah otomatis diteruskan utuh ke `python mohede.py rapikan ...` (kecuali `--tanpa-python`).
4. **Perilaku `--tanpa-python` & `build`:**
   - Jika `--tanpa-python` aktif → cetak pesan error ramah Bahasa Indonesia bahwa fitur tersebut membutuhkan `mohede.py` lalu keluar dengan kode `1`.
   - Jika `--tanpa-python` tidak aktif → cari `<exe_dir>/../mohede.py`; jika ada dan `python` tersedia, jalankan `python <mohede.py> <argumen asli>` (termasuk `build` bila file memakai fitur transpiler Python seperti `asinkron`/`jalankan latar`/`kompilasi`/`paralelPeta`/`saluran`) dan teruskan exit code apa adanya.
   - Program inti (100% Gaya Kertas, `01_dasar.mhd`, `05_benchmark_kecepatan.mhd`, `08_ketat_pola_native_oop.mhd`, `09_gaya_kertas_anak.mhd`) **tidak pernah** memicu fallback dan berjalan 100% di `bin/mohede.exe` tanpa menyentuh Python.

### 5.3 Paritas Fitur Bahasa v2.2.0 di C++23
- **Gaya Kertas penuh (semua kontekstual, 0 bentrokan keyword):**
  - Blok `maka ... selesai` / `... selesai` / `akhir` + 1-baris (`jika ... maka ... [selainnya ...]`, `ulangi N kali stmt`, `selama ... maka stmt`, `hitung ... maka stmt`).
  - Output tanpa kurung: `tulis`, `ucapkan`, `bilang`, `cetak`, `tampilkan` (+ urutan prioritas: cek output statement sebelum `adalah`/`jadi` agar `tulis adalah(h, Hewan)` tetap benar).
  - Variabel & mutasi kalimat: `nama adalah val`, `nama itu val`, `simpan nama [= | adalah | itu] val`, `tanya nama ["prompt"]`, `ubah/ganti x [= | jadi | menjadi] val`, `x jadi/menjadi val`, `tambah/kurangi x dengan val`, `jalankan namaTugas [args]`.
  - Perulangan rentang inklusif `ForRange`: `hitung [var] dari awal sampai/hingga akhir [langkah/loncat step]`, `untuk var dari awal..akhir` (default var `angka` bila `hitung dari ...`, auto step `+1`/`-1`, error jika `step == 0`).
  - Perbandingan alami: `sama dengan`, `tidak sama dengan` / `bukan sama dengan`, `lebih besar dari` / `lebih dari`, `lebih kecil dari` / `kurang dari`, `lebih besar [atau] sama dengan`, `lebih kecil [atau] sama dengan`.
  - `tugas` tanpa `()` untuk 0 parameter & `tugas nama(params) => expr`.
- **Pattern Matching (`cocokkan`):**
  - Sebagai ekspresi dan pernyataan, baik `{ ... }` maupun `... selesai`, mendukung `=>` dan `maka`, literal, alternatif OR `|` (termasuk OR-pattern bind), rentang inklusif `a..b`, ikatan variabel + guard `jika` (`pola n jika aktif => ...` tidak salah baca sebagai lambda), map literal `{ a: 1 }` pada body cabang, dan `lainnya` / `pola _`.
- **OOP (`kelas` / `warisi` / `ini` / `induk` / `adalah`):**
  - Field default + anotasi tipe opsional, konstruktor `baru` / `init` / `constructor`, pewarisan tunggal lintas file (`warisi Mod.Induk`), akses `ini.field` & `induk.metode(...)`, cek `adalah(obj, Kelas)`, `tipe(Kelas) == "class"`, `tipe(inst) == NamaKelas`.
- **Multi-File `impor` & `gunakan`:**
  - Resolusi relatif terhadap file pemanggil (`.mhd` / `.ns`), cache per path kanonis tanpa alias poisoning, `gunakan nama` mencari `paket_mohede/<nama>` / `paket/<nama>` + `mohede.toml` / `utama.mhd` dengan alias default = nama paket.
- **Kontrak & Builtin Tambahan C++23:**
  - Kontrak `syarat` & `jamin` (`hasil`) pada deklarasi `tugas` didukung langsung di parser, VM, dan `build`.
  - Builtin tambahan native: `intiCPU`/`cpuCount`, `memoriMB`/`memoryMB`, `cekTabrakan`/`tabrakan`, `peta`/`map`, `saring`/`filter`, `lipat`/`reduce`.
- **Pemeriksa Tipe (`check` vs `check --ketat` — *Keputusan Teknis*):**
  - `check <file>` (tanpa `--ketat`): **validasi sintaks saja** (identik dengan `mohede.py check`).
  - `check --ketat <file>`: menjalankan `mohede_checker.hpp` dengan cakupan penuh subset inti v2.2.0 — variabel tak terdeklarasi sadar-scope, mutasi `tetap`, cek anotasi tipe termasuk kelas & lintas-file `impor`/`gunakan`, pewarisan subkelas `warisi` (termasuk `Vektor3D warisi V.Vektor2D`), arity fungsi/konstruktor, jalur `kembalikan` (`jika`/`coba`/`cocokkan`), variabel bertipe tanpa inisialisasi, dan kelengkapan `cocokkan`.
- **Stdlib Native C++23:**
  - `Berkas` / `File`: `bacaTeks`, `tulisTeks`, `tambahTeks`, `bacaJSON`, `tulisJSON`, `ada`, `hapus`, `daftarFile`, `gabungPath`, `env`, `direktoriKerja`.
  - `Waktu` / `Time`: `sekarang`, `ms`, `tidur`, `ukur`.
  - `JSON`: `urai`, `teks` (mempertahankan `.0` pada float utuh seperti `1.0`).
  - `Kripto` / `Crypto`: `sha256` (RFC 6234 C++23 murni), `base64Enkode`, `base64Dekode`.
- **Perintah `build` Mandiri (`mohede_build.hpp` — *Keputusan Teknis*):**
  - Menggunakan **Boxed-`Value` + Fast-`ForRange` (`long long`) AST → C++23 Transpiler** dengan dukungan penuh fitur v2.2.0 (Gaya Kertas, `ForRange`, `cocokkan`, OOP `kelas`/`warisi`/`ini`/`induk`/`adalah`, kontrak `syarat`/`jamin`, `impor` multi-file, `Berkas`, `Waktu`, `JSON`, `Kripto.sha256`).
  - Mengompilasi langsung via `g++ -O3 -std=c++23 -static -pthread -o <out.exe>` sehingga `.exe` hasil build benar-benar mandiri (bebas `libstdc++-6.dll` / `libgcc_s_seh-1.dll` dan bebas Python) dengan kecepatan kompilasi native C++.
  - Untuk benchmark unboxed ekstrem atau fitur khusus transpiler Python (`asinkron`, `jalankan latar`, `kompilasi`, `paralelPeta`, `saluran`), `jalan.kode build` (tanpa `--tanpa-python`) otomatis jatuh ke `python mohede.py build`.

## 6. Yang Diserahkan ke Builder
- Struktur detail internal AST (`std::variant` vs `enum` struct) dan alokasi `shared_ptr` di `native_cli/*.hpp`.
- Detail pesan bantuan `--help` Bahasa Indonesia dan tata letak format error baris/kolom (selama konsisten dengan format caret `^` Mohede).
- Cara merapikan `README.md`, `vscode-mohede/README.md`, dan `AGENTS.md` untuk mendokumentasikan `jalan.kode` dan `bin/mohede.exe` (dan tidak melanggar assertion test ekstensi mana pun).

## 7. Verifikasi & Kriteria Selesai
1. `g++ -O3 -std=c++23 -static -pthread -o bin/mohede.exe native_cli/mohede_main.cpp` sukses dengan exit code `0`.
2. `bin/mohede.exe run --tanpa-python examples/09_gaya_kertas_anak.mhd`, `08_ketat_pola_native_oop.mhd`, `01_dasar.mhd`, `05_benchmark_kecepatan.mhd` menghasilkan output **100% identik byte-for-byte** dengan `python mohede.py run --interpret`.
3. `jalan.kode examples\09_gaya_kertas_anak.mhd` dan `jalan.kode` (tanpa argumen pada folder proyek `utama.mhd`) lulus di **PowerShell 5.1** maupun **CMD** dengan exit code `0`.
4. `bin/mohede.exe build --tanpa-python examples/09_gaya_kertas_anak.mhd -o <tmp.exe>` menghasilkan `.exe` mandiri yang berjalan identik tanpa Python.
5. `bin/mohede.exe check --ketat --tanpa-python examples/09_gaya_kertas_anak.mhd`, `bin/mohede.exe check --ketat --tanpa-python examples/08_ketat_pola_native_oop.mhd`, & `bin/mohede.exe rapikan --cek --tanpa-python examples/09_gaya_kertas_anak.mhd` lulus exit `0`.
6. Seluruh unit test lama + `tests/test_native_cli.py` lulus 100% (`OK`).

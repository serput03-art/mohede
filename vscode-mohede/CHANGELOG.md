# Changelog — Ekstensi VS Code Mohede

Semua perubahan penting pada ekstensi resmi **Mohede for VS Code** (`.mhd`) dicatat di sini.

## [3.4.0] — 2026-12-27

- Diagnostik mengenali parameter generik, deklarasi sifat, implementasi dan kumpulMemori.
- Pelengkapan Alur.rencana, Alur.terdampak dan Alur.jalurKritis. Cuplikan alurRencana dan ujiMandiri.
- Pelengkapan Tabel.bacaCSV, Tabel.tulisCSV dan cuplikan tabelCSV.
- Panduan membangun dan menguji kompiler yang ditulis dalam Mohede.

## [3.2.0] — 2026-12-17 — Akal

- Pelengkapan dan bantuan parameter untuk klasifikasi, Transformer karakter, pencarian dokumen, penyimpanan model dan agen.
- Snippet baru untuk pelatihan dan pengambilan jawaban dari dokumen.

## [3.1.0] — 2026-12-16 — Game 3D offline

- Tambahkan snippet `gim3d`, penyorotan `Pentas3D`, pelengkapan metode dunia dan petunjuk build HTML serta APK.

## [3.0.0] — 2026-12-14 — Fondasi Sistem Operasi (Dual-Profile: `profil aplikasi` + Freestanding Bare-Metal `profil inti`)
### Mesin Bahasa & Kompilator Bare-Metal (`profil inti`)
- **Dual-Profile Architecture**: `profil aplikasi` (100% kompatibel mundur untuk fullstack web, SQLite, AI, GUI, Game 2D) + `profil inti` (kompilator sistem bare-metal freestanding tanpa libc, tanpa STL heap, tanpa GC, tanpa exception, tanpa RTTI, tanpa red-zone, dan tanpa SSE otomatis).
- **Sistem Tipe & Konstruksi OS**: integer/float lebar tetap (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`), `tak_kembali`, `Hasil<T, E>`, `Opsi<T>` / `T?`, pointer `*T`/`*tetap T`/`*volatil T`, array `[T; N]`, slice `&[T]`, `struktur` + bitfield (`hadir: u64 : 1`), `gabungan`, `enum` / *tagged union*, `bahaya`, `tunda` (LIFO), `rakitan`, `eksternal "C"` / `ekspor`, `statis`, `pindah`, dan atribut `@tataletak(c)`, `@padat`, `@sejajar(N)`, `@masuk`, `@panik`, `@bagian`, `@milik`, `@interupsi`, `@tanpa_prolog`, `@konvensi`, `@jika`.
- **Analisis Statis Ketat (`mohede/inti_checker.py`, `E001`–`E012`) & Typed Systems IR (`mohede/ir.py`)**: pemeriksaan tipe deterministik, gerbang `bahaya`, inisialisasi pasti, anti *use-after-move* (`@milik`/`pindah`), pencegahan kebocoran referensi stack (`&lokal`), kelengkapan `cocokkan` pada `enum`, verifikasi waktu kompilasi `pastikan_kompilasi`/`ukuran`/`sejajar`/`geser`, serta keluaran `--dump-ir` dan `--laporan-stack`.
- **Kompilator Freestanding Nyata (`mohede/inti_compiler.py`)**: `mohede build <file.mhd> --profil inti [--format objek|pustaka|biner|eksekusi|cpp] [--aman|--cepat|--kecil] [--skrip-tautan <ld>]` menghasilkan `.o` murni dengan `nm -u = 0`, `SSE/XMM = 0`, `RTTI/Exc = 0`, diverifikasi pada contoh kernel x86-64 (`examples/24_kernel_inti.mhd`), alokator/spinlock atomik (`examples/25_alokator_atomik.mhd`), dan FFI C ABI dua arah (`examples/26_ffi_c_driver.mhd`).
- **Pengerasan `profil aplikasi` & CLI C++23 v3.0.0 (`bin/mohede.exe`)**: literal `0x`/`0b`/`0o` + akhiran tipe, operator bitwise & wrapping (`+%`, `-%`, `*%`), perbaikan kebocoran arena transpiler, hash map O(1) di native CLI, batas rekursi deterministik (`DepthGuard`), subperintah native `mohede bersih`, serta `mohede bench --sistem` (Mohede `profil inti` sejajar C `gcc -O3` & Rust `rustc -O`).

### Ekstensi VS Code & LSP v3.0.0
- **Mohede LSP (`mohede/lsp.py`)**: deteksi otomatis dokumen `profil inti` dengan publikasi diagnostik `[E001]`–`[E012]` real-time, plus completion, hover, dan signature help untuk seluruh tipe sistem, kata kunci kontekstual, atribut `@`, dan intrinsik freestanding.
- **TextMate Grammar (`syntaxes/mohede.tmLanguage.json`)**: sorotan literal hex/bin/oct + akhiran tipe, tipe lebar tetap & `Hasil`/`Opsi`/`tak_kembali`, atribut `@nama`, kata kunci sistem kontekstual, intrinsik freestanding, serta operator bitwise, shift, wrapping (`+%`, `-%`, `*%`), `::`, dan `->`.
- **IntelliSense, Diagnostics & Snippets (`languageData.js`, `extension.js`, `snippets/mohede.json`)**: trigger `@` untuk atribut, completion & hover sistem lengkap, nol *false positive* diagnostik pada seluruh contoh `profil inti` (`24_kernel_inti.mhd`, `25_alokator_atomik.mhd`, `26_ffi_c_driver.mhd`), dan 9 snippet sistem baru (`struktur`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `masukkernel`, `kunciputar`, `alokatordorong`).

## [2.6.0] — 2026-12-12

- Tambah contoh HTML mandiri dan perbarui keterangan Lumbung 2 GiB.
- Compiler mendukung jalur bilangan bulat tanpa dispatch dinamis dan tugas asinkron pemroses HTML.

## [2.5.0] — 2026-12-12

- Tambah saran anggota, bantuan parameter dan snippet untuk transaksi, indeks, HTML, klasifikasi, jendela, layanan HTTP lokal, kernel dan simulasi 3D. Gunakan `fisika3d` untuk menghitung gerak bola pada 120 langkah per detik.
- Warnai modul Dunia3D dan jelaskan batas format LMB2.

## [2.4.0] — 2026-12-12

- Tambah saran anggota, dokumentasi, pewarnaan dan snippet untuk database Lumbung dan target Inti BIOS.
- Perbarui keterangan dukungan komponen, modul dan deklarasi konstan dalam blok kompilasi pada CLI mandiri.

## [2.3.0] — 2026-12-12

- IntelliSense dan hover menjelaskan kapan `jikaKosong` mengambil nilai cadangan. Snippet `cadangan` dan pewarnaan sintaks mendukung penulisan ekspresi ini.
- Operator `dan` dan `atau` kini menghasilkan nilai logika juga di CLI mandiri dan blok `klien`. Gunakan `??` untuk memilih nilai cadangan saat operand kiri `kosong`.

## [2.2.0] — 2026-12-12 — Gaya Kertas Ramah Anak (Bebas `;` & `{}` Opsional) + 37 Tambalan Bug Stabilitas
### Gaya Kertas Ramah Anak (100% Kompatibel `{ ... }` & Native C++23)
- **Blok tanpa kurung kurawal & bebas titik koma**: `maka ... selesai` / `... selesai` (alias `akhir`) untuk `jika`/`selain jika`/`selainnya`, `selama`, `ulangi N kali`, `hitung ... sampai ...`, `untuk setiap`, `tugas`, `kelas`, `coba`/`tangkap`, dan `cocokkan` — termasuk bentuk 1 baris (`jika hujan maka tulis "Bawa payung"`).
- **Kalimat alami Bahasa Indonesia (semua kata kontekstual — 0 bentrokan keyword!)**:
  - Output tanpa kurung: `tulis "Halo", nama`, `ucapkan`, `bilang`, `cetak`, `tampilkan` (+ builtin `tulis`/`ucapkan`/`bilang`/`tanya`/`rentang`).
  - Variabel & mutasi kalimat: `nama adalah "Nia"`, `umur itu 10`, `simpan skor = 0`, `tanya nama "Siapa namamu?"`, `ubah skor jadi 10`, `skor jadi 12`, `tambah skor dengan 5`, `kurangi skor dengan 2`, `jalankan sapa`.
  - Perulangan rentang inklusif (`ForRangeStmt`, unboxed `long long` di native C++23): `hitung i dari 1 sampai 5 [langkah 2]`, `hitung dari 3 sampai 1` (otomatis mengikat `angka`), `untuk i dari 1..5`.
  - Perbandingan alami: `sama dengan` (`==`), `tidak sama dengan` / `bukan sama dengan` (`!=`), `lebih besar dari` / `lebih dari` (`>`), `lebih kecil dari` / `kurang dari` (`<`), `lebih besar [atau] sama dengan` (`>=`), `lebih kecil [atau] sama dengan` (`<=`).
  - Fungsi ringkas: `tugas sapa ... selesai` (tanpa `()` untuk 0 parameter) dan `tugas kuadrat(x: bulat): bulat => x * x`.
- **CLI & Formatter**: perbaikan pemulihan `mohede.py` & `mohede.cmd`, alias resmi `mohede rapikan` (`fmt`) dengan dukungan indentasi blok Gaya Kertas, serta pembaruan REPL `_braces_balanced` untuk blok multi-baris `maka ... selesai`.
- **Contoh Baru**: `examples/09_gaya_kertas_anak.mhd`.

### Audit & Tambalan 37 Bug Menyeluruh (P0 / P1 / P2)
- **CLI & REPL (`mohede.py`, `mohede.cmd`)**: pemulihan baris tergabung, perbaikan logika `cmd_fmt --cek`, perbaikan raw-string escape di `format_mohede_source`, perbaikan infinite-loop & raw/triple/interpolasi di `_braces_balanced`, serta launcher portabel `mohede.cmd`.
- **Parser & Interpreter**: kata kunci `cocokkan` sebagai properti/kunci map, perbaikan guard `cocokkan` (`pola n jika aktif => ...`), akurasi kolom interpolasi `${...}` untuk LSP F2 rename, map shorthand multi-baris, `{ a: 1 }` pada cabang `cocokkan`, perbaikan alias default `gunakan` & isolasi `import_cache`, pewarisan closure pada cek tipe field kelas, penghapusan duplikasi HTML `tampilan`+`cocokkan`, dan pengikatan variabel pada pola OR (`pola 1 | x => x`).
- **TypeChecker (`--ketat`) & LSP**: pewarisan `warisi` multi-level lintas file (`parent_info`), analisis guaranteed-return pada `cocokkan`/`coba`, exhaustiveness `logika` (`benar`/`salah`) & `bind`, menjaga gradual typing pada field `kosong`, `daftar * bulat`, `ClassDecl` lokal, cek argumen konstruktor `baru`/`init`/`constructor`, deteksi variabel bertipe tanpa inisialisasi, diagnostik scope akurat di LSP, serta definisi & rename F2 untuk `catch_var`, binding `pola`, dan `hitung`.
- **Transpiler Native C++23 & Transpiler JS**: `tipe(Kelas) == "class"`, `incDecAngka` menolak `s++` pada string, `JSON.teks(1.0)` mempertahankan `.0`, perbaikan C++ self-init UB pada shadowing `buat a = a + 5`, analisis unboxed sadar-shadowing & validasi ulang dependensi/mutasi parameter/`pecahan %=`, re-export modul `B.A.x`, prefix global `kompilasi {}`, method `asinkron`/`izin` di kelas, perbaikan `jamin` saat parameter diubah, penolakan `[..."abc"]`, serta dukungan penuh `cocokkan` dan `ForRangeStmt` di `klien { ... }`.
- **Ekstensi VS Code v2.2.0**: pewarnaan sintaks, IntelliSense/Hover, 3 snippet Gaya Kertas (`kertas-jika`, `kertas-hitung`, `kertas-tugas`), pembaruan diagnostik `languageData.js` (0 *false positive* untuk Gaya Kertas, triple-string escape, parameter default berkurung, `buat reaktif/kekal`, pola OR, dan interpolasi `${...}`), serta **identitas visual baru Mohede | Spiral** (`mohede-icon.png`/`.svg`, ikon file `.mhd` gelap `#FF795B` & terang `#201A26`, wordmark terang/gelap, dan `galleryBanner` `#201A26`).

## [2.1.0] — 2026-12-12 — Pemeriksa Tipe Statis `--ketat`, Unboxed C++23, Pattern Matching `cocokkan`, & OOP/Multi-File Native
### Mesin Bahasa & Compiler Native C++23
- **Pemeriksa Tipe Statis Gradual (`mohede/typechecker.py` + `mohede check --ketat` + LSP)**: memeriksa anotasi tipe variabel, parameter, nilai kembalian (`: bulat`, `: pecahan`, `: teks`, `: logika`, `: kosong`, `: tugas`, `: NamaKelas`, `: Mod.Kelas`), konstanta `tetap`, arity panggilan, operator ilegal, skema field kelas OOP (termasuk `ini.<field>` di `baru()` lintas `warisi`), unwrapping `asinkron`/`tunggu`, validasi `impor`, dan kelengkapan cabang `cocokkan` (`lainnya`) — tetap 100% kompatibel mundur untuk kode dinamis tanpa anotasi.
- **Spesialisasi Native C++23 Unboxed (`int64_t` / `double` / `bool`)**: fungsi dengan anotasi primitif (`: bulat`, `: pecahan`, `: logika`) menghasilkan spesialisasi unboxed C++23 (`f_<nama>__u`) beserta analisis fixed-point otomatis untuk variabel lokal/loop murni — berjalan langsung di register CPU tanpa overhead `Nilai`, sambil menjaga paritas penuh pembagian float (`5 / 2 == 2.5`), modulo Pythonic (`-1 % 5 == 4`), dan pengecekan bagi-nol (`coba`/`tangkap`).
- **Pattern Matching (`cocokkan`)**: dukungan penuh sebagai ekspresi dan pernyataan (`pola`, `|`, rentang inklusif `a..b`, ikatan variabel + guard `jika`, blok cabang bernilai ekspresi terakhir, `lainnya`/`pola _`, dengan `pola`/`lainnya` kontekstual) di interpreter maupun native C++23.
- **Cakupan Native `.exe` Diperluas**:
  - **Bundler multi-file `impor`/`gunakan`** (resolusi path bersama via `mohede/module_resolver.py`, deduplikasi berlian, deteksi impor melingkar).
  - **OOP Native Penuh**: `kelas`, `warisi` (termasuk `warisi Mod.Induk`), `ini`, `induk.metode(...)`, `adalah(obj, Kelas)`, `tipe(inst)`, `teks(inst)`, dan `cekTipeKelas`.
  - **Stdlib Native Baru**: `JSON.urai`, `JSON.teks` (kompak & rapi), serta `Kripto.sha256` (RFC 6234 murni C++23).
- **Benchmark Unboxed Jujur (`mohede bench`)**: menambah sesi `[4. Mode Ketat Unboxed C++23 vs Python 3]` dengan loop LCG modular non-collapsible (`acc = (acc * 31 + i) % 1000000007`) dan rekursif `fib(n: bulat): bulat` (Python 3 vs Native `Nilai` vs Native Unboxed C++23).
- **Contoh Baru**: `examples/helper_vektor.mhd` dan `examples/08_ketat_pola_native_oop.mhd`.

### Ekstensi VS Code v2.1.0
- **TextMate Grammar (`mohede.tmLanguage.json`)**: sorotan sintaks untuk `cocokkan`, `pola`, `lainnya`, operator `..` & `|`, tipe `kosong`/`tugas`, dan pewarisan `warisi Mod.Induk`.
- **IntelliSense, Diagnostics & Snippets**: dokumentasi & auto-complete `cocokkan`/`pola`/`lainnya`, pengenalan binding pola `pola x jika ...` dan tipe terkualifikasi `Mod.Kelas` pada diagnostik lokal agar bebas *false positive*, diagnostik tipe statis real-time dari `mohede lsp`, serta 2 snippet baru (`cocokkan`, `tugasketat`).

## [2.0.1] — 2026-12-11 — Native Build Windows Andal, Async/Await, Paket Terkunci SHA-256 & LSP Server Nyata
- **Build Windows tangguh**: kompilasi C++23 kini memakai direktori lokal `.mohede_build/` (bukan temp sistem) dengan pemindahan `.exe` ber-retry anti-lock — menghindarkan kegagalan akibat penguncian antivirus/OS Windows saat build.
- **Cakupan native diperluas**: `Berkas.bacaJSON/tulisJSON` (+ parser JSON native), `Berkas.daftarFile/gabungPath`, dan string `potong`/`ganti`, semuanya dengan paritas output interpreter.
- **`asinkron` & `tunggu`**: fungsi async mengembalikan task; terintegrasi `KlienHTTP.*Asinkron`, `Waktu.tidurAsinkron`, dan `Berkas.*Asinkron` (interpreter + native via `ns_jalankan_latar`).
- **Manajer paket**: `mohede tambah <lokal|Git|URL>` memasang ke `paket_mohede/` dan mencatat **versi + SHA-256** di `mohede.toml` & `mohede.lock`; `mohede lepas <nama>` membersihkannya.
- **LSP server nyata** (`mohede lsp`, JSON-RPC stdio murni stdlib): completion anggota setelah titik, definisi lintas file `impor`, hover parameter/kontrak, rename F2, signature help, code actions, dan diagnostik berbasis parser asli — dihubungkan `extension.js` dengan fallback lokal bila server tidak ditemukan.
- **Perbaikan stabilitas & paritas v2.0.1**: perbaikan batas alignment `ArenaMohede`, penandaan galat async tertangkap (`coba`/`tangkap`) agar tidak crash saat keluar, konkurensi paralel `asinkron` dalam loop/fungsi pembantu, validasi ketat `JsonParserMohede`, paritas native `Waktu.tidurAsinkron`/`Berkas.*Asinkron`/`Berkas.hapus`/properti `saluran`, metode `asinkron`/`izin` dalam `kelas`, proteksi `mohede lepas` terhadap `[proyek]` & path traversal, perbaikan klien LSP (`Range` pada `provideCodeActions`, pemetaan 1-based `CompletionItemKind`, `deactivate()` cleanup, blok `klien` & raw string di diagnostik), serta pembersihan file sementara `examples/07_asinkron_dan_paket.mhd`.

## [2.0.0] — 2026-12-11 — Future-Gen Edition: Paket, LSP Penuh, Konkurensi, Kontrak, AI, Trace & GUI Native
### Mesin Bahasa & CLI
- **Backend native C++23 `-O3 -march=native -flto -pthread`** (fallback `-O3 -std=c++20` bila compiler lama), dengan **ArenaMohede** (region/bump allocator untuk list/map/fungsi di kode hasil transpiler) dan `memoriMB()` (peak working set, native & interpreter) yang ditampilkan `mohede bench`.
- **Manajer paket & proyek**: `mohede init` kini menghasilkan `mohede.toml`; perintah baru `mohede paket pasang|daftar|info|hapus` mengelola dependensi lokal (`paket/`), dipakai dari kode dengan `gunakan [paket] <nama> [sebagai Alias]` (resolusi folder paket + entry `mohede.toml`).
- **Time-travel**: `mohede rekam <file.mhd>` merekam perubahan variabel/percabangan/panggilan/I/O ke `.mhdtrace`; `mohede putar <trace>` mendukung `--langkah` interaktif (Enter/kembali/lihat/pergi N), `--ke N` (state pada seq N), dan `--daftar`.
- **Konkurensi terstruktur**: `jalankan latar { ... }` (task otomatis di-join di akhir blok/fungsi/program, capture-by-value) dan `saluran(kapasitas)` thread-safe — di interpreter (`queue`) maupun native C++ (`SaluranMohede` + registry task, join di akhir `main`).
- **Design-by-Contract**: `tugas f(...) syarat ... jamin hasil ... { ... }` diverifikasi runtime (interpreter) dan native (wrapper pasca-kondisi).
- **Zero-Trust `izin(...)`**: `izin(murni)` / `izin(berkas, jaringan, basisdata, ...)` membatasi fungsi/blok; akses Berkas/BasisData/jaringan/Jendela/input tanpa izin ditolak runtime dengan pesan jelas (native menolak transpilasi agar selalu fallback aman).
- **`reaktif`** (variabel turunan ala spreadsheet, propagasi antar-variabel) dan **`kekal`** (state transaksional atomik di `.mohede-state/`, pulih otomatis antar-run).
- **Modul `Akal`/`tanyaAI`**: AI kelas satu dengan skema output terstruktur tervalidasi; endpoint OpenAI-compatible/Gemini/Ollama lokal via env, **fallback offline deterministik tanpa crash** tanpa API key.
- **Modul `Jendela`**: GUI desktop native tkinter (`label/tombol/masukan/area/tampilkan`) + mode headless untuk pengujian.
- **Blok `kompilasi {}`**: dieksekusi transpiler saat build; variabel level-atasnya menjadi global native (tabel konstan & validasi aset), dan berjalan pada titik deklarasinya di interpreter.
- Launcher `mohede.cmd` ditambahkan di samping `mohede.bat`.

### Ekstensi VS Code v2.0.0
- **LSP-ish penuh di `extension.js`**: diagnostik real-time kini juga mendeteksi **variabel belum dideklarasikan**, **Go-to-Definition (F12)**, **Code Actions** perbaikan cepat (deklarasikan variabel, tambah `kali`/`dari`, ganti nama kata kunci), hover memuat **kontrak syarat/jamin/izin**, modul `Akal`/`Jendela` di grammar + IntelliSense, dan snippet v2 (`latar`, `saluran`, `kontrak`, `izin`, `reaktif`, `akal`, `jendela`, `kompilasi`, `gunakan`).

## [1.1.0] — 2026-12-11 — Melampaui Python: Native Paralel Bebas GIL, OOP `kelas`, Stdlib All-in-One & Diagnostics Real-Time
### Ditambahkan — Mesin Bahasa & Compiler Native C++20
- **Kecepatan & Paralelisme Multi-Core Sejati Bebas GIL (`paralelPeta` / `intiCPU`)**:
  - Kompilasi native C++20 (`-O3 -pthread`) dengan `std::thread` paralel lintas inti CPU + fast-path integer inline dan boxing `FnPtr` — terukur **~20,9× lebih cepat dari Python 3 pada loop (4,65 ns/iter)** dan **~21,1× lebih cepat pada beban kerja paralel multi-core (`paralelPeta`)**.
  - Perluasan dukungan native C++20: `Spread` (`[...a, ...b]`, `{ ...x, ...y }`), method fungsional daftar (`peta`, `saring`, `lipat`, `urut`, `balik`, `irisan`, `jumlah`), serta modul native `Waktu` (`sekarang`, `ms`, `tidur`, `ukur`) dan `Berkas` (`bacaTeks`, `tulisTeks`, `tambahTeks`, `ada`, `hapus`, `env`, `direktoriKerja`).
- **OOP Modern Bebas Boilerplate `self` (`kelas` / `warisi` / `ini` / `induk` / `adalah`)**:
  - Deklarasi kelas dengan field default, konstruktor `baru(...)`, pewarisan tunggal (`warisi`), referensi instance otomatis `ini`, akses kelas induk `induk`, dan pemeriksa tipe `adalah(obj, Kelas)`.
- **5 Modul Stdlib Modern Bawaan (Zero `pip install`)**:
  - **`KlienHTTP`** (alias `Ambil`, `Fetch`): `dapatkan`, `kirim`, `ubah`, `hapus`, `minta` (auto-JSON `{ status, ok, teks, json, header }`).
  - **`Waktu`** (alias `Time`): `sekarang`, `ms`, `format`, `iso`, `tidur`, `ukur`.
  - **`Kripto`** (alias `Crypto`): `sha256`, `sha512`, `hmacSha256`, `uuid`, `tokenAcak`, `base64Enkode`, `base64Dekode`, `sandiHash` & `sandiVerifikasi` (PBKDF2-HMAC-SHA256 + constant-time compare).
  - **`Regex`** (alias `Pola`): `cocok`, `cari`, `cariSemua`, `ganti`, `pecah`.
  - **`JSON`**: `urai`, `teks`.
- **CLI All-in-One (`mohede.py`)**:
  - `mohede init <nama> --template cli|web|api|game` (generator kerangka proyek).
  - `mohede fmt <file_atau_folder> [--cek]` (auto-formatter 4 spasi bawaan).
  - `mohede uji [path]` (test runner otomatis `uji_*.mhd` / `*_uji.mhd`).
  - `mohede bench` kini menyertakan adu cepat multi-core `paralelPeta` vs Python 3 Threads (GIL).

### Ditambahkan — Ekstensi VS Code v1.1.0
- **Real-Time Syntax Diagnostics (`DiagnosticCollection`)**: mendeteksi langsung saat mengetik (garis merah) untuk kurung/blok tidak seimbang, string/multi-line string tidak ditutup, komentar blok tidak ditutup, lupa `kali` pada `ulangi`, lupa `dari` pada `untuk setiap`, serta pemakaian kata kunci sebagai nama variabel — tanpa setup ekstensi tambahan.
- **Grammar, IntelliSense, Hover, Signature Help & 8 Snippets Baru**: dukungan penuh untuk `kelas`, `warisi`, `ini`, `induk`, `KlienHTTP`, `Waktu`, `Kripto`, `Regex`, `JSON`, `paralelPeta`, `intiCPU`, `adalah`, method fungsional daftar, dan inferensi `HTTPResponseInstance`.

## [1.0.0] — 2026-12-11 — Rilis Resmi Mohede (Terinspirasi dari Bahasa Nias)
### Identitas Baru & Filosofi
- **Rebrand Resmi menjadi Mohede (`.mhd`)**:
  - Terinspirasi dari Bahasa Nias (*Tanö Niha*): **"mohede"** berarti *berbicara / bertutur / bersuara* — mencerminkan filosofi bahasa pemrograman yang mengalir sealami bertutur dalam Bahasa Indonesia.
  - **Ekstensi File Resmi `.mhd`** (menggantikan `.ns`), dengan CLI baru `mohede.py` & `mohede.bat` (serta kompatibilitas mundur penuh untuk file `.ns` lama).
  - **Logo & Ikon Baru Bernuansa Nias Modern**: monogram geometris **M** memadukan puncak atap *Omo Hada* dan aksen tanda kurung kode `< >`, motif segitiga merah *Ni'owulurai*, serta palet **Hitam Obsidian, Merah Nias, dan Emas** (`mohede-icon.png` 256×256, `mohede-icon.svg`, serta ikon file `.mhd` tema gelap & terang).

### Fitur Lengkap Mohede 1.0.0 (Dibangun di Atas Mesin Fullstack Reaktif & Native C++20)
- **Komponen UI Deklaratif (`tampilan Nama(parameter...) { ... }`)**:
  - Mendefinisikan komponen HTML reusable yang otomatis mengumpulkan dan menggabungkan setiap ekspresi string HTML di dalamnya tanpa operator `+` berulang atau `kembalikan` manual.
- **Blok Skrip Browser Reaktif (`klien { ... }`) → Transpiler AST ke ES2022 JavaScript (`transpiler_js.py`)**:
  - Tulis logika browser, state reaktif, event listener, dan `fetch` API 100% dalam Bahasa Indonesia tanpa menulis JavaScript mentah.
  - Micro-runtime sinyal & DOM bawaan: `status(awal)` (`.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `efek(fn)`, `pilih(sel)`, `pilihSemua(sel)`, `dengar(target, event, fn, opsi?)`, `ambilJSON(url, opsiAtauCb?, cb?)`, dan `waktuZona(zonaIANA, lokal?)`.
- **Sintaks Modern & Ergonomi Web**:
  - String multi-baris (`"""..."""`, `'''...'''`) dan raw string tanpa escape/interpolasi (`r"..."`, `r'...'`, `r"""..."""`, `r'''...'''`).
  - Operator ternary (`kondisi ? a : b`) dengan dukungan interpreter, native C++20, dan transpiler JS.
  - Operator spread (`...daftar`, `...peta`).
- **Komponen Web Modern, Motion & CSS-in-Mohede (`Tampilan`)**:
  - Mode kanvas penuh `Tampilan.halaman(..., { tataLetak: "penuh", font, tema, deskripsi, kepala, bodyKelas, animasiHalus, gulirHalus, tanpaRuntime })`.
  - Builder semantik, media & editorial: `elemen`, `bagian`, `wadah`, `grid`, `baris`, `navigasi`, `tautan`, `gambar`, `video`, `svgInline`, `lencana`, `modal`, `marquee`, `kanvas`, `panggungGulir`, `fluid`, `gayaPeta` (CSS-in-Mohede bersarang `&` & `@media`), `gridVektor`, `kursorKustom`, `akordeonPita`, `potongOrganik`, `variabelCSS`, `fontGoogle`, `skripKustom`.
  - Tema bawaan `Tampilan` diperbarui dengan palet Obsidian, Merah Nias, dan Emas serta kelas CSS `mhd-*` / atribut `data-mhd-*`.
- **Server HTTP Produksi & Mode Dev Live-Reload (`Layanan` & `mohede.py dev`)**:
  - `python mohede.py dev index.mhd` memantau perubahan `.mhd`/aset dengan SSE Hot-Reload otomatis (`/___mohede_reload`, `app.aktifkanHotReload()`, `app.picuReload()`).
  - `app.statis(...)` mendukung **HTTP 206 Partial Content** (streaming video), `ETag` + `304 Not Modified`, `Cache-Control`, kompresi **Gzip otomatis**, serta MIME `.webp`, `.woff2`, `.mp4`, `.webm`.
- **Compiler Native `.exe` C++20 (`mohede.py build`)**, **Database SQLite (`BasisData`)**, **File I/O (`Berkas`)**, dan **Game Engine 2D (`Permainan`)**.

### Fitur Ekstensi VS Code Mohede
- **TextMate Grammar (`syntaxes/mohede.tmLanguage.json`)**: scope `source.mohede` lengkap untuk kata kunci Bahasa Indonesia, `tampilan`, `klien`, raw/multi-line string, builtin reaktif, anotasi tipe, dan operator `...` / `?`.
- **IntelliSense, Hover Documentation & Signature Help (`extension.js` + `languageData.js`)**:
  - Auto-complete kata kunci, lanjutan frasa (`untuk setiap`, `selain jika`, `ulangi N kali`), tipe setelah `:`, anggota 5 modul global setelah `.`, inferensi otomatis `SignalInstance` (`status(...)`), `LayananInstance`, `RequestInstance`, `ResponseInstance`, `DBInstance`, `GameInstance`, koleksi/raw string, dan pengindeksan simbol lokal (`buat`, `tetap`, `tugas`, `tampilan`, `komponen`, `modul`, `impor`).
- **37+ Snippets Siap Pakai (`snippets/mohede.json`)** untuk semua sintaks inti, komponen `tampilan`, blok `klien`, web modern, motion, SQLite, Game 2D, dan CLI `mohede.py`.

---

*Catatan sejarah: Mohede 1.0.0 merupakan evolusi dan rebrand resmi dari mesin generasi sebelumnya (NusaScript v1.0–v4.0), membawa seluruh kapabilitasnya ke identitas, logo, dan ekstensi file `.mhd` yang baru.*

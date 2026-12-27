<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="vscode-mohede/images/mohede-logo-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="vscode-mohede/images/mohede-logo.svg" />
    <img src="vscode-mohede/images/mohede-logo.svg" alt="Mohede | Spiral" width="340" />
  </picture>
</p>

# Mohede 3.4.0

**Mohede** adalah bahasa pemrograman Indonesia untuk membangun aplikasi dan perangkat lunak sistem. Nama *mohede* berasal dari bahasa Nias (*Tanö Niha*) dan berarti *bertutur*.

Di versi **3.4.0**, kompiler yang ditulis dalam Mohede sudah dapat mengompilasi dirinya sendiri untuk Node.js. Dua pustaka baru membantu Anda menyusun pekerjaan yang saling bergantung dan mengolah tabel CSV.

[**Kode sumber 3.4.0**](https://github.com/serput03-art/mohede/tree/feat/mohede-3.4.0) · [**Unduh ZIP sumber**](https://github.com/serput03-art/mohede/archive/refs/heads/feat/mohede-3.4.0.zip) · [Panduan kompiler](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/mandiri.md) · [Hasil pengujian](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_3.4.0.md) · [Berkontribusi](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/CONTRIBUTING.md)

## Ambil Mohede 3.4.0

**Halaman ini menampilkan dokumentasi Mohede 3.4.0.** Kode di `main` masih versi sebelumnya. Gunakan cabang `feat/mohede-3.4.0` untuk menjalankan semua contoh di bawah. Jika memakai Git, pilih cabang tersebut saat mengunduh repositori.

```sh
git clone --branch feat/mohede-3.4.0 --single-branch https://github.com/serput03-art/mohede.git mohede-3.4.0
cd mohede-3.4.0
```

Jika memakai ZIP, ekstrak arsip lalu buka terminal di folder yang berisi `mohede.py` dan `peralatan/`. [Dokumentasi untuk kode lama di `main`](https://github.com/serput03-art/mohede/blob/d427e3da7a11525765f1ef55afa7ac7ac00a67c2/README.md) tetap tersedia.

## Coba kompiler yang ditulis dalam Mohede

Dari akar repositori, jalankan tiga perintah berikut dengan Node.js 22. Tidak perlu memasang paket npm atau Python.

```sh
node peralatan/mandiri.cjs --benih --uji
node peralatan/mandiri.cjs --benih examples/34_alur.mhd -o bin/alur.cjs
node bin/alur.cjs
```

Perintah pertama mengompilasi [kompiler.mhd](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/mohede_mandiri/kompiler.mhd), lalu meminta hasilnya mengompilasi sumber yang sama. Pengujian gagal jika kedua generasi berbeda setelah normalisasi akhir baris. Dua perintah berikutnya membangun dan menjalankan perencana pekerjaan. Ubah daftar `pekerjaan` untuk melihat tugas mana yang bisa berjalan bersama dan apa yang perlu diulang bila satu tugas berubah.

**Self-hosting** di versi ini mencakup pemindai, parser, dan pembangkit kode ES2022 untuk sebagian profil aplikasi. Program `.cjs` berjalan di Node.js. Mesin Python dan C++ tetap menyediakan profil inti, kompilasi native, serta fitur aplikasi yang belum didukung jalur ini. Lihat [panduan dan batas dukungan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/mandiri.md), [hasil pengujian](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_3.4.0.md) dan [cara berkontribusi](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/CONTRIBUTING.md).

### Dua pustaka baru dalam `.mhd`

| Masalah | Contoh yang bisa diubah |
|---|---|
| Menentukan urutan pekerjaan, siklus dependensi, dampak perubahan dan jalur kritis | [Alur](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/pustaka/Alur.mhd) · [contoh 34](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/34_alur.mhd) |
| Memproses tabel tanpa kehilangan nol awal, tanda kutip atau baris baru di dalam sel | [Tabel](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/pustaka/Tabel.mhd) · [contoh 35](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/35_tabel.mhd) |

```sh
node peralatan/mandiri.cjs --benih examples/35_tabel.mhd -o bin/tabel.cjs
node bin/tabel.cjs
```

Kedua pustaka memakai `impor` dengan jalur relatif terhadap berkas pemanggil. [Ekstensi VS Code 3.4.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/vscode-mohede/mohede-3.4.0.vsix) menyediakan bantuan parameter dan cuplikan `alurRencana`, `tabelCSV` serta `ujiMandiri`.

### Generik dan kode sistem

[Contoh 32](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/32_generik_sifat.mhd) memadukan `sifat`, `terapkan`, batas tipe dan tugas latar. [Contoh 33](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/33_borrow_llvm.mhd) memakai struktur dan perpindahan kepemilikan. Jalankan keduanya lewat CLI lengkap dengan Python 3.10+.

```sh
python mohede.py run --interpret examples/32_generik_sifat.mhd
python mohede.py build examples/33_borrow_llvm.mhd --profil inti --format llvm -o bin/contoh.ll
```

Keluaran teks LLVM IR dapat diperiksa tanpa instalasi LLVM. Untuk `--format objek-llvm` sediakan Clang atau llc yang mendukung target. Perintah `python mohede.py paket verifikasi` memeriksa berkas kunci dan isi paket lokal.

## Profil bahasa

- **`profil aplikasi`** (bawaan, kompatibel mundur 100%): fullstack web (`tampilan`, `klien { ... }` → ES2022 JS), OOP `kelas`/`warisi`, Gaya Kertas ramah anak (`maka ... selesai`), `cocokkan`, kontrak `syarat`/`jamin`, `izin`, `reaktif`/`kekal`, 10+ modul bawaan zero-`pip` (`Layanan`, `Tampilan`, `Lumbung`, `KlienHTTP`, `Waktu`, `Kripto`, `Regex`, `JSON`, `BasisData`, `Berkas`, `Permainan`, `Akal`, `Jendela`, `Dunia3D`), serta **transpiler Native C++23 `-O3 -march=native -flto` + `paralelPeta` multi-core bebas GIL** menghasilkan **`.exe` native mandiri** tanpa Python.
- **`profil inti` (`--profil inti`)**: **kompilator sistem & fondasi sistem operasi bare-metal freestanding** tanpa libc, tanpa STL heap, tanpa GC, tanpa exception/RTTI, tanpa red-zone, dan tanpa SSE otomatis — dilengkapi tipe lebar tetap (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`, `tak_kembali`, `Hasil<T, E>`, `Opsi<T>`/`T?`), `struktur` + bitfield, `gabungan`, `enum`, pointer `*T`/`*tetap T`/`*volatil T`, slice `&[T]`, `bahaya`, `tunda` (LIFO), `rakitan`, FFI `eksternal "C"`/`ekspor`, atribut `@tataletak(c)`/`@padat`/`@sejajar(N)`/`@masuk`/`@panik`/`@bagian`/`@milik`, analisis statis ketat **`E001`–`E012`** (`mohede/inti_checker.py`), Typed IR (`mohede/ir.py`, `--dump-ir`, `--laporan-stack`), dan keluaran objek `.o` murni (`nm -u = 0`), `.a`, `.bin` (via skrip linker `.ld`), serta benchmark sistem lintas bahasa (`python mohede.py bench --sistem`).

- Ekstensi file resmi: **`.mhd`** *(kompatibel mundur dengan `.ns`)*
- Versi: **3.4.0**
- [Panduan Akal untuk melatih model dan membangun agen](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/akal.md)
- Spesifikasi Sistem & OS (`profil inti`): [`docs/spesifikasi_mohede_v3_inti.md`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/spesifikasi_mohede_v3_inti.md)
- CLI utama: `jalan.kode` (`bin/mohede.exe` C++23 mandiri tanpa Python) / `python mohede.py` / `.\mohede.bat` / `.\mohede.cmd`
- Panduan Agent AI & Roadmap: [`AGENTS.md`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/AGENTS.md) & [`ROADMAP_KALAHKAN_PYTHON.md`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/ROADMAP_KALAHKAN_PYTHON.md)
- UI contoh & pesan error: Bahasa Indonesia

---

## Panduan aplikasi dan instalasi

### Melatih AI sendiri dengan Akal

Gunakan profil aplikasi dan Python 3.10+ dari folder paket lengkap. Tidak ada paket pip yang perlu dipasang.

```powershell
python mohede.py run examples/28_akal.mhd
python mohede.py run examples/29_transformer.mhd
python mohede.py run examples/30_saraf.mhd
python mohede.py run examples/31_kebijakan.mhd
python mohede.py init asisten --template ai
python mohede.py uji asisten
cd asisten
python ../mohede.py run ukur.mhd
python ../mohede.py run latih.mhd
python ../mohede.py run obrolan.mhd
```

Coba ketik `jalankan kode`, `/ulang`, lalu `/keluar`. Ubah contoh dan panduan di `topik.mhd` untuk mengajarkan topik lain. Jalankan lagi `latih.mhd` agar berkas model ikut berubah.

Untuk percobaan pembelajaran penguatan tanpa Python, jalankan `.\bin\mohede.exe --tanpa-python examples/31_kebijakan.mhd`. Kelas `AgenQ` di [belajar_q.mhd](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/belajar_q.mhd) memakai operasi dasar Mohede dan dapat diimpor ke program lain.

```mohede
buat data = [["unduh paket", "pasang"], ["jalankan berkas", "mulai"]]
buat model = Akal.latih(data, {benih: 7})
buat hasil = Akal.prediksi(model, "unduh")
jika hasil.dikenal { tulis hasil.label, hasil.peluang }
```

`Akal` (alias `AI`) melatih jaringan saraf dan Transformer karakter kecil di CPU. Aplikasi bisa mengevaluasi, menyimpan dan melanjutkan pelatihan model, mencari dokumen dengan BM25, serta menggunakan agen dengan alat terdaftar. Contoh bawaan bekerja tanpa koneksi. Kemampuan ini mendukung pengembangan aplikasi AI dan eksperimen riset. Mohede belum mendemonstrasikan kecerdasan umum (AGI).

Di Windows, jalankan `.\pasang.ps1 -DenganAkal -TambahPath` dari ZIP lengkap untuk menyertakan runtime di samping CLI. Sediakan `python` 3.10+ pada PATH. Buka terminal baru lalu gunakan `mohede init asisten --template ai`. Pemasang standar menyertakan CLI, kompiler mandiri dan pustaka Alur serta Tabel. Pelatihan dan agen baru masih memerlukan interpreter, termasuk saat dipanggil dari CLI C++.

Lihat [panduan Akal](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/akal.md) untuk opsi pelatihan, hasil evaluasi, izin dan penyedia LLM. [Laporan pengujian 3.2.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_3.2.0.md) menjelaskan cakupan verifikasi.

### Instalasi per pengguna

- **Windows x64** — Ekstrak paket Windows lalu jalankan `.\pasang.ps1 -TambahPath` di PowerShell. Buka terminal baru dan jalankan `mohede versi`. Tanpa `-TambahPath`, pemasang hanya menyalin berkas ke `%LOCALAPPDATA%\Programs\Mohede`. Dari checkout sumber, gunakan `.\pasang.ps1 -DariSumber -TambahPath` dengan MinGW-w64 g++ C++23.
- **Linux dan macOS** — Ekstrak arsip sesuai sistem dan jalankan `sh pasang.sh` dari folder hasil ekstraksi. Jika arsip hanya memuat sumber, sediakan kompiler C++23 yang mendukung pustaka standar C++ dan thread. Pemasang memakai `c++` atau variabel `CXX` dan menaruh perintah di `$HOME/.local/bin`. Tambahkan `export PATH="$HOME/.local/bin:$PATH"` ke profil shell jika perlu. Untuk lokasi lain gunakan `PREFIX="$HOME/aplikasi" sh pasang.sh`.
- **Portabel** — Jika arsip sudah berisi binary yang sesuai dengan OS dan arsitektur Anda, jalankan langsung dari `bin`. Simpan direktori contoh untuk mempelajari bahasa. Perintah `build` memerlukan kompiler C++ di mesin pembuat, sedangkan program hasil kompilasi tidak memerlukan Python. Buat ulang untuk tiap kombinasi OS dan CPU.

Pemasang menyalin CLI mandiri dan alias `jalan.kode`. Ia tidak memasang Python, kompiler C++, maupun ekstensi VS Code. Untuk menghapus instalasi, hapus hanya kedua berkas tersebut di direktori pemasangan serta entri PATH yang Anda tambahkan. Pemasangan Windows telah diuji secara lokal. Paket Linux x64 dan macOS 13+ Apple Silicon dibuat lewat kompilasi silang. CLI Linux sudah menjalankan enam contoh dalam VM Linux x86_64. Biner macOS belum diuji di Mac. Paket macOS belum dinotarisasi Apple. Untuk Mac Intel, Linux ARM atau bila sistem menolak biner, gunakan arsip sumber dengan kompiler C++23. Alur [portabel.yml](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/.github/workflows/portabel.yml) menyiapkan build dan uji Linux, macOS serta Windows di runner terpisah.

Untuk menjalankan benchmark dari arsip sumber di Linux atau macOS, gunakan `PREFIX="$PWD" sh pasang.sh` dari direktori yang berisi `mohede.py`. Perintah ini meletakkan CLI pendamping di `bin`. Di Windows, arsip portabel sudah menyertakan CLI tersebut. Jalankan `python peralatan/kemas.py` untuk membuat ulang arsip sumber di `dist`. Pada Windows x64 skrip ini juga mengemas CLI yang sudah dibangun. File SHA-256 di direktori yang sama dapat dipakai untuk memeriksa integritas arsip.

### Batas dukungan

| Fitur | Jalur yang tersedia |
|---|---|
| Loop bulat, OOP, impor, `komponen`, `modul`, Lumbung | CLI mandiri C++ untuk `run` dan `build`. Jalur Python juga bisa menginterpretasikannya. |
| `kompilasi` tingkat atas | Compiler mandiri menghitung deklarasi angka, logika, teks literal, `kosong` dan daftar berisi nilai tersebut. Ekspresi angka dapat memakai operator. Referensi nama atau pemanggilan fungsi memerlukan jalur Python. |
| Game Lintas Awan | Mohede menghasilkan satu HTML berisi renderer WebGL dan logika kontrol JavaScript. Browser dengan WebGL menjalankan game. |
| Target `inti` | CLI mandiri menghasilkan satu sektor BIOS x86 dari subset bahasa. |
| Target `kernel` | Disket virtual BIOS i386 dengan shell, paging, dua tugas dan penyimpanan sementara di RAM. Proses pembuatan memerlukan NASM. |
| `Dunia3D` | Fisika di CPU pada Windows, Linux dan macOS. Renderer OpenGL native tersedia di Windows. |
| Web mandiri | Pembuatan HTML serta server GET dan HEAD di komputer lokal. |
| AI mandiri | Klasifikasi lokal dan validasi skema. Pemanggilan penyedia daring lewat WinHTTP di Windows. |
| GUI mandiri | Dialog dan formulir Win32 di Windows. Mode tanpa layar untuk pengujian. |
| `asinkron tugas` | Argumen skalar, variabel lokal, `tunggu`, timer dan baca berkas. |
| Cakupan interpreter | Aplikasi dengan `klien`, routing dinamis, `jalankan latar`, `izin`, `reaktif`, `kekal`, SQLite atau penangkapan variabel asinkron masih dapat memerlukan `python mohede.py`. Gunakan `--tanpa-python` untuk memeriksa kompatibilitas mandiri. |
| Benchmark lintas bahasa | `python mohede.py bench --lintas --cepat` dari paket sumber lengkap, dengan CLI mandiri hasil build di `bin`. |

Lihat [laporan pengujian Mohede 2.6.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_2.6.0.md) untuk pengukuran sembilan implementasi, batas Lumbung dan pengujian Linux serta Vulkan.

### Pembaruan 3.0.0 — Fondasi Sistem Operasi (`profil inti`) & Pengerasan Mesin

Lihat spesifikasi formal lengkap di [`docs/spesifikasi_mohede_v3_inti.md`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/spesifikasi_mohede_v3_inti.md).

**Kompilator Freestanding Bare-Metal (`--profil inti`).** Kompilator baru di `mohede/inti_checker.py`, `mohede/ir.py`, dan `mohede/inti_compiler.py` mengompilasi kode `.mhd` asli menjadi objek bare-metal `.o`, pustaka statis `.a`, biner datar `.bin` (dengan skrip linker GNU `ld`), atau biner FFI C ABI dengan flag `-ffreestanding -fno-exceptions -fno-rtti -mno-red-zone -mgeneral-regs-only -fno-stack-protector -fno-asynchronous-unwind-tables` (tanpa `-march=native`, **0 simbol tak terpecahkan `nm -u`**, **0 instruksi SSE/XMM**, dan **0 runtime**).

```powershell
# Periksa analisis statis E001-E012, cetak Typed Systems IR & laporan bingkai stack:
python mohede.py check examples/24_kernel_inti.mhd --profil inti --dump-ir --laporan-stack

# Kompilasi subsistem kernel x86-64 menjadi objek bare-metal murni (.o, nm -u = 0):
python mohede.py build examples/24_kernel_inti.mhd --profil inti --format objek -o kernel_inti.o

# Kompilasi menjadi citra biner datar dengan skrip linker GNU ld:
python mohede.py build examples/24_kernel_inti.mhd --profil inti --format biner --skrip-tautan examples/linker_inti.ld -o kernel_inti.bin

# Bersihkan cache build sementara .mohede_build/ (100% native C++ di bin\mohede.exe):
jalan.kode bersih

# Benchmark sistem OS lintas bahasa (PTE bitfield + bump ring + FNV-1a, 2.000.000 iterasi):
python mohede.py bench --sistem
```

**Contoh OS nyata yang terverifikasi (`examples/24..26`):**
- [`examples/24_kernel_inti.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/24_kernel_inti.mhd) + [`examples/linker_inti.ld`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/linker_inti.ld) — Header Multiboot2 (`@bagian(".multiboot2")`), GDT/IDT (`@padat`), `EntriHalaman` bitfield 64-bit, `TabelHalaman` (`@sejajar(4096)`), driver VGA MMIO `*volatil u16`, UART `rakitan`, `@panik`, `@masuk _start()`.
- [`examples/25_alokator_atomik.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/25_alokator_atomik.mhd) — `AlokatorDorong` (bump), `AlokatorLempeng` (slab 64B), `KunciPutar` (ticket spinlock atomik teruji multi-thread C11), `PenyanggaCincin` (SPSC ring buffer), dan bukti LIFO `tunda`.
- [`examples/26_ffi_c_driver.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/26_ffi_c_driver.mhd) — FFI C ABI dua arah (`eksternal "C"` + `ekspor tugas`), tabel dispatch pointer fungsi `TabelSyscall`, dan callback.

**Hasil benchmark sistem nyata (`python mohede.py bench --sistem`, checksum FNV-1a identik `0xaf1f0c4d46b46380`, `nm -u = 0`, `SSE/XMM = 0`, `RTTI/Exc = 0`):**

| Bahasa / Kompilator | Median (ms) | vs C | Ukuran `.o` / Biner |
|---|---:|---:|---|
| **Mohede v3 `profil inti` (`--cepat`)** | **16.115 ms** | **1.03×** | **1.048 B** (`.o`), 92 KB exe |
| C (`gcc -O3`) | 15.644 ms | 1.00× | 2.218 B (`.o`), 92 KB exe |
| C++ (`g++ -O3`) | 16.289 ms | 1.04× | 2.583 B (`.o`), 92 KB exe |
| Rust (`rustc -O`) | 15.263 ms | 0.98× | 138.240 B (135 KB exe) |

**Pengerasan `profil aplikasi` v3.0.0:** literal `0x`/`0b`/`0o` + akhiran tipe (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`), penolakan tegas literal bulat > `UINT64_MAX`, operator bitwise (`&`, `|`, `^`, `~`, `<<`, `>>`) & wrapping (`+%`, `-%`, `*%`), perbaikan kebocoran memori arena transpiler, peta hash O(1) berurutan di native CLI, `DepthGuard` batas rekursi deterministik (anti SIGSEGV), pemangkasan otomatis cache `.mohede_build/` + `mohede bersih`, serta sinkronisasi LSP (`E001`–`E012`) & Ekstensi VS Code `mohede-3.0.0.vsix`.

### Pembaruan 2.6.0

**Compiler mandiri.** `mohede build --tanpa-python` mengenali program tertutup dengan tugas `bulat`, parameter dan lokal bertipe bulat, operasi aritmetika, loop `selama` serta `tulis`. Compiler menerjemahkan bagian ini ke fungsi C++ skalar, menggunakan optimasi lintas unit saat penautan (LTO) dan mempertahankan pembungkusan 64 bit. Kode dengan tipe dinamis atau fitur lain tetap memakai runtime umum. Lihat [deret uji](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/14_lintas.mhd).

**Web dan asinkron.** [Laman mandiri](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/22_laman.mhd) menyusun elemen HTML, gambar dan tautan, lalu menunggu klasifikasi teks lokal. Pekerja mandiri bisa menyusun daftar literal dan memanggil `Akal.klasifikasi`, `Tampilan.teksAman`, `Tampilan.dokumen` atau `Tampilan.elemen`. Belum semua opsi HTML dan operasi asinkron interpreter didukung. `Berkas.tulisTeks` serta `tambahTeks` mempertahankan akhir baris sebagaimana diberikan.

**Vulkan di Windows x64.** [Penjelajah](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/23_penjelajah.mhd) membuat data langkah dan posisi kamera sebanyak 180 bingkai. Program pendamping `mohede-vulkan.exe` membaca data tersebut. Ia menggunakan compute shader SPIR-V, model robot prosedural dengan sendi bergerak, tekstur lantai prosedural, pencahayaan dan bayangan. Presentasi memakai DIB Windows. Ini contoh renderer khusus dengan kontrol kamera lewat berkas, belum merupakan pemuat model umum. Gunakan GPU dan driver dengan dukungan Vulkan.

```powershell
.\bin\mohede.exe run --tanpa-python examples/23_penjelajah.mhd
.\dist\mohede-vulkan.exe penjelajah.m3d
```

Esc menutup jendela. Untuk verifikasi tanpa tampilan, tambahkan `--uji` setelah nama berkas. Perintah itu menulis `pose-0.bmp` dan `pose-22.bmp` di direktori kerja. ZIP Windows menyertakan penampil dan contoh `dist/penjelajah.m3d`. Untuk membangunnya dari sumber jalankan `.\peralatan\vulkan\build.ps1` dengan g++, dlltool dan Node.js. Saat build pertama skrip mengambil header Vulkan Khronos dan glslang untuk membangun shader. Dependensi itu terpisah dari mesin Python.

**Riwayat pengujian.** Lihat [catatan uji 2.5.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_2.5.0.md) untuk mengulang pengujian basis data, kernel dan grafis. [Hasil uji lokal 2.4.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_2.4.0.md) mencatat waktu sembilan implementasi, versi kompiler, pengujian game dan cara mengulang boot di emulator x86.

### Database Lumbung

```mhd
buat berkas = "catatan.lmb"
Lumbung.simpan(berkas, "nama", "Nia")
tulis Lumbung.baca(berkas, "nama") ?? "Tamu"
tulis Lumbung.ada(berkas, "nama"), Lumbung.jumlah(berkas)
tulis Lumbung.hapus(berkas, "nama")
```

Lumbung menyimpan kunci dan nilai teks UTF-8 tanpa SQL, SQLite atau layanan eksternal. Gunakan `JSON.teks` dan `JSON.urai` untuk data terstruktur. `baca` menghasilkan `kosong` untuk kunci yang hilang. `hapus` menghasilkan `salah` bila kunci tidak ada. Interpreter memeriksa izin `basisdata`. Modul SQLite lama `BasisData` tetap terpisah dan dimuat saat dibuka. Gunakan nama berkas berbeda untuk kedua format.

Untuk menyimpan beberapa perubahan sekaligus, kirim satu daftar operasi seperti di [contoh transfer](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/15_transaksi.mhd).

```mhd
buat buku = "saldo.lmb"
buat berhasil = Lumbung.transaksi(buku, [
    ["absen", "akun/nia"],
    ["simpan", "akun/nia", "100"],
    ["simpan", "akun/edi", "0"]
])
tulis berhasil
tulis Lumbung.awalan(buku, "akun/")
```

Operasi dijalankan berurutan pada salinan data. `cocok` memeriksa nilai, `absen` memeriksa ketiadaan kunci. Syarat yang gagal atau `hapus` untuk kunci yang hilang membatalkan seluruh transaksi dan menghasilkan `salah`. Format operasi yang keliru memicu galat tanpa menyimpan perubahan. `awalan` mengembalikan daftar kunci terurut.

Berkas lama LMB1 tetap dapat dibaca. Transaksi yang berhasil atau penyimpanan di atas 16 MiB beralih otomatis ke **LMB2 dengan batas 2 GiB per berkas**, termasuk metadata. Buat salinan sebelum migrasi karena versi lama tidak memahami LMB2. Indeks kunci terurut menyimpan ukuran dan CRC32 per nilai. Pembacaan satu kunci memuat indeks dan nilai yang diminta. CRC32 indeks diperiksa saat dibuka. CRC32 nilai diperiksa saat nilai itu dibaca.

Setiap penulisan memeriksa seluruh data dan mengganti berkas secara atomik, sehingga penggunaan RAM dan waktu tulis bertambah seiring ukuran data. Hanya satu penulis dapat memegang direktori `.lock`. Bila proses terhenti paksa, pastikan tidak ada penulis aktif sebelum membersihkan kunci yang tertinggal. Simpan cadangan terpisah. Lumbung belum memiliki jurnal pemulihan setelah listrik padam, enkripsi atau transaksi lintas berkas.

**Pemulihan setelah interupsi.** Penulis menyelesaikan sinkronisasi snapshot sebelum penggantian atomik. Jalur Windows memakai penggantian write-through dan jalur POSIX menyinkronkan direktori. Jika proses berhenti di tengah transaksi, hentikan semua penulis dan simpan salinan data asli beserta folder `.lock`. Gunakan `python peralatan/pulihkan_lumbung.py saldo.lmb salinan.lmb` untuk memeriksa semua CRC dan membuat salinan valid. Opsi `--tertunda` memeriksa `saldo.lmb.lock/baru` yang mungkin belum dikomit. Gunakan nama tujuan lain. Alat memerlukan sistem berkas dengan dukungan hard link, tidak menimpa berkas tujuan dan membiarkan lock asli tetap utuh. Pemulihan ini memerlukan snapshot lengkap yang lolos pemeriksaan. Belum ada pemulihan otomatis dari jurnal atau pengujian pemadaman perangkat fisik. Pembacaan satu nilai tidak memuat seluruh basis data. Penulisan masih memerlukan memori sebanding dengan isi berkas.

### Aplikasi mandiri tanpa Python

Dari folder proyek di PowerShell, gunakan CLI lokal. Sesudah memasang Mohede ke PATH, perintah `mohede` dapat menggantikan `.\bin\mohede.exe` dari folder mana pun.

```powershell
.\bin\mohede.exe run --tanpa-python examples/16_aplikasi.mhd
.\bin\mohede.exe run --tanpa-python examples/19_layanan.mhd
.\bin\mohede.exe build --tanpa-python examples/20_jendela.mhd -o sapaan.exe
.\sapaan.exe
```

- [Aplikasi](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/16_aplikasi.mhd) memulai dua tugas, menunggu hasilnya, mengelompokkan teks dengan Naive Bayes, menulis `hasil-demo.html` dan membacanya secara asinkron. Setiap tugas mandiri memiliki pekerja sendiri. Hindari meluncurkan banyak tugas sekaligus. Tugas mandiri hanya memakai argumen skalar dan tidak menangkap variabel luar.
- [Layanan HTTP](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/19_layanan.mhd) menyajikan `/` dan `/tentang` di `http://127.0.0.1:8080`. Permintaan ikon dari browser ikut dihitung dalam batas tiga permintaan. Port nol memilih port bebas. Batas nol melayani sampai Ctrl+C. `Tampilan.dokumen` menerima isi HTML mentah. Bungkus teks dari pengguna dengan `Tampilan.teksAman`.
- [Formulir](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/20_jendela.mhd) memuat kolom input, label, area teks dan tombol yang memanggil tugas Mohede. Untuk tes tanpa jendela, tetapkan `MOHEDE_HEADLESS=1` pada proses uji.
- `Akal.klasifikasi` bekerja lokal. `Akal.tanyaAI` menerima `skema` dan `ketat`. Pada Windows, jalur native menyediakan permintaan kompatibel OpenAI, Gemini atau Ollama. Pakai HTTPS atau HTTP loopback untuk layanan lokal. URL khusus memakai `apiKey` yang diberikan eksplisit. Kunci bawaan OpenAI tidak dikirim ke URL khusus. Tanpa penyedia, jawaban cadangan bersifat deterministik. Aktifkan `ketat: benar` agar kegagalan permintaan terlihat.

### Fisika dan grafis native

[Gravitasi](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/18_fisika.mhd) menampilkan 32 bola. Panah kiri dan kanan memutar kamera, spasi melontarkan bola pertama dan Esc menutup layar. [Tumbukan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/21_tumbukan.mhd) memperlihatkan cara mengendalikan keadaan awal dan menggunakan hasil simulasi.

```mhd
buat bola = [[0, 9, 0, 1, 0, 0]]
buat hasil = Dunia3D.simulasikan(bola, 9, 120)
tulis hasil[0]
```

Setiap baris berisi `[x, y, z, vx, vy, vz]`. Satu langkah adalah 1/120 detik. Fungsi mengembalikan daftar baru. `Dunia3D.tampilkan("Demo", hasil, 9, 240)` menerima daftar tersebut atau jumlah bola 1–64. Batas nol menunggu sampai jendela ditutup. Mode tanpa layar memerlukan batas positif. Simulasi menghitung gravitasi, pantulan dinding dan benturan antarbola dengan radius 0,42. Kecepatan yang terlalu tinggi bisa melewati tumbukan di antara langkah. Renderer Win32 memakai OpenGL untuk menggambar, sedangkan CPU menghitung fisika. Jalur interpreter memerlukan CLI native di `bin` untuk kedua fungsi.

### Kernel i386

```sh
mohede kernel examples/17_kernel.mhd -o sistem.img
qemu-system-i386 -drive file=sistem.img,format=raw,if=floppy -boot a
```

Target [kernel](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/17_kernel.mhd) menerima `tulis` dengan literal ASCII serta `Inti.perintah(nama, jawaban)`. Kernel dan data hasil kompilasi dibatasi 8 KiB setelah sektor boot. Boot disket virtual 1.474.560 byte pada emulator BIOS x86. Coba `bantuan`, `halo`, `waktu` lalu `memori`. Timer mengalihkan eksekusi antara shell dan indikator status. Papan ketik PS/2 menggunakan antrean interupsi.

Coba `simpan nia halo`, `tambah nia mohede`, `daftar`, `baca nia` lalu `hapus nia`. Setiap berkas menggunakan satu halaman 4 KiB dari 64 halaman. Nama maksimal 15 karakter. Seluruh berkas hilang saat emulator direset. Perintah `henti` menghentikan CPU virtual. Kernel ini masih eksperimental. Kedua tugas berjalan dalam mode supervisor. Belum ada pemisahan proses pengguna, penyimpanan permanen, UEFI atau driver perangkat umum.

### Game 3D dan target BIOS

```sh
mohede run --tanpa-python examples/12_terbang.mhd
mohede inti examples/13_inti.mhd -o inti.img
```

Buka `lintas-awan.html` dari direktori kerja. Gunakan WASD, panah atau geser untuk terbang melewati 16 dari 24 cincin. Tekan P untuk jeda dan spasi untuk mulai. [Ruang3D](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/ruang3d.mhd) menyediakan pembuat game lintasan. Ubah koordinat `[x, y, jarak]`, laju, target dan radius di [contoh](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/12_terbang.mhd). Ini contoh WebGL dengan rute yang diprogram di Mohede.

Citra `inti.img` berisi sektor boot 512 byte dengan tanda tangan BIOS. Citra `inti-floppy.img` dari uji emulator memuat sektor yang sama dalam disket virtual berukuran 1,44 MB. Gunakan disket ini jika emulator memerlukan ukuran standar. Jalankan sebagai floppy virtual pada emulator BIOS x86. Contoh dengan QEMU menggunakan `qemu-system-i386 -drive file=inti.img,format=raw,if=floppy -boot a`. Gunakan h untuk bantuan, c untuk membersihkan layar dan q untuk menghentikan CPU virtual. Target ini mendukung `tulis` satu literal ASCII, `selama benar`, satu variabel tombol per lingkup, `jika tombol == "h"`, `Inti.tombol()`, `Inti.bersihkan()` dan `Inti.henti()`. Batas kode dan teks 510 byte. Dukungan ini belum mencakup UEFI, pengelolaan proses, sistem berkas atau driver OS lengkap.

### Kinerja yang dapat diulang

`python mohede.py bench --lintas` mengukur median sembilan proses per implementasi setelah satu pemanasan. Opsi `--cepat` memakai tiga. Setiap program menghitung satu juta iterasi dari [deret acuan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/14_lintas.mhd) dengan akumulator awal 1 dan hasil akhir 121894264. Waktu peluncuran proses, runtime dan pencetakan ikut dihitung. Waktu kompilasi dilaporkan terpisah pada `bench` biasa dan dikecualikan dari `--lintas`. Kompiler eksternal yang tidak tersedia ditandai dilewati. Kegagalan kompilasi atau perbedaan hasil menyebabkan kode keluar 1. C# menggunakan csc .NET Framework di Windows atau .NET SDK. Untuk membandingkan perangkat, catat versi toolchain dan jalankan saat beban sistem rendah.

VM dan interpreter mempercepat `selama` dengan penugasan bilangan bulat sederhana, termasuk ekspresi `+`, `-`, `*` dan sisa bagi dengan literal positif. Interpreter memakai optimasi ini saat tidak ada tracer, reaktivitas, persistensi atau thread lain. Compiler mandiri memeriksa jenis dan mutabilitas sebelum menjalankan loop bulat dengan aritmetika langsung. Kasus lain tetap memakai jalur dinamis.

## Nilai cadangan di Mohede 2.3.0

Gunakan `jikaKosong` atau `??` saat pengaturan yang belum diisi perlu nilai bawaan. Misalnya, pengguna yang sengaja mematikan suara harus tetap mendapat volume nol.

```mhd
buat volume = 0
tulis volume jikaKosong 60       // 0
tulis kosong ?? kosong ?? "Tamu" // Tamu
tulis salah ?? benar             // false
```

Mohede menghitung operand kiri sekali. Hanya `kosong` yang memicu perhitungan operand kanan. Nilai `0`, `salah`, `""`, `[]` dan `{}` tetap dipakai. Kesalahan saat menghitung operand kiri tetap diteruskan. Untuk kunci objek yang mungkin hilang, gunakan `data.get("nama", kosong) ?? "Tamu"`.

Urutan evaluasi dari prioritas tertinggi adalah `dan`, `atau`, `jikaKosong` lalu ternary `? :`. Operator cadangan dapat dirangkai dari kiri ke kanan. Lihat [contoh nilai cadangan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/10_nilai_cadangan.mhd) untuk penggunaan dengan fungsi.

**Catatan kompatibilitas** — CLI mandiri, hasil kompilasi dan blok `klien` kini mengikuti interpreter dalam menghasilkan nilai logika untuk `dan` dan `atau`. Bila sebelumnya Anda memakai `atau` untuk memilih nilai, gunakan `??` untuk menangani `kosong` atau `kondisi ? a : b` untuk memilih berdasarkan kondisi.

Untuk mencetak daftar secara langsung, sisipkan spasi seperti pada `tulis [1, 2]`. Penulisan `tulis[0]` tetap mengakses indeks jika `tulis` adalah nama variabel.

## Daftar Isi

1. [Quick Start](#quick-start)
2. [CLI Runner](#cli-runner)
3. [Contoh Program](#contoh-program)
4. [Backend, Web Fullstack, dan Game 2D (v2.0.0)](#backend-web-fullstack-dan-game-2d-v200)
5. [Compiler Native & Benchmark (v3.0.0)](#compiler-native--benchmark-v300)
6. [Fitur Future-Gen 2.0.0](#fitur-future-gen-200)
7. [Panduan Sintaks Lengkap](#panduan-sintaks-lengkap)
8. [Struktur Aplikasi: Component & Module](#struktur-aplikasi-component--module)
9. [Import / Modul File](#import--modul-file)
10. [Fungsi Bawaan (Builtins)](#fungsi-bawaan-builtins)
11. [Kata Kunci](#kata-kunci)
12. [Penanganan Error](#penanganan-error)
13. [Arsitektur](#arsitektur)
14. [Menjalankan Pengujian](#menjalankan-pengujian)
15. [Membuat Aplikasi Sendiri](#membuat-aplikasi-sendiri)
16. [Keterbatasan & Roadmap](#keterbatasan--roadmap)
17. [Troubleshooting](#troubleshooting)

---

## Quick Start

Kompiler mandiri memakai Node.js 22 atau lebih baru. CLI lengkap memakai Python 3.10+ dengan pustaka standar. Untuk membangun program native, siapkan kompiler C++23.

### Menjalankan program dengan `jalan.kode` di Windows

Dari direktori sumber Mohede 3.4.0, bangun CLI native dengan MinGW-w64. Tambahkan direktori sumber ke `PATH` agar `jalan.kode` dapat dipanggil dari PowerShell dan CMD.

```powershell
# 1. Bangun binary mandiri bin\mohede.exe sekali saja (C++23 static, 0 DLL, 0 Python):
powershell -ExecutionPolicy Bypass -File native_cli\build_cli.ps1

# 2. Jalankan langsung dari terminal mana saja:
jalan.kode examples\09_gaya_kertas_anak.mhd
jalan.kode examples\08_ketat_pola_native_oop.mhd
jalan.kode                              # otomatis jalankan entry mohede.toml / utama.mhd / 1 file .mhd / buka REPL
jalan.kode periksa utama.mhd --ketat    # pemeriksa tipe statis gradual mandiri
jalan.kode rapikan .                    # formatter 4 spasi atomik mandiri
jalan.kode build utama.mhd -o app.exe   # kompilasi aplikasi .exe mandiri bebas Python & DLL
jalan.kode build examples\24_kernel_inti.mhd --profil inti --format objek -o kernel.o
jalan.kode check examples\24_kernel_inti.mhd --profil inti --dump-ir
jalan.kode bersih                       # bersihkan cache .mohede_build/ (native C++)
jalan.kode versi                        # -> Mohede 3.4.0 (Native Standalone C++23)
```

> **Auto-Fallback Cerdas & `--tanpa-python`:** Gaya Kertas, `komponen`, `modul`, `Lumbung`, `cocokkan`, OOP `kelas`/`warisi`/`induk`, multi-file `impor`, `syarat`/`jamin`, `Berkas`, `Waktu`, `JSON`, dan `Kripto.sha256` berjalan **100% di `bin\mohede.exe` tanpa Python**. Jika berkas memakai modul web/DB/game/GUI (`Layanan`, `Tampilan`, `BasisData`, `Permainan`, `Jendela`, `Akal`), `jalan.kode` mendeteksinya **sebelum eksekusi** (0 side-effect ganda) dan meneruskannya ke `mohede.py` — atau gunakan flag `--tanpa-python` untuk menolak fallback secara tegas.

Atau jalankan lewat CLI Python (`mohede.py`):

```powershell
python mohede.py run examples\01_dasar.mhd
python mohede.py run examples\02_aplikasi_toko.mhd
python mohede.py run examples\03_fullstack_web.mhd   # buka http://localhost:8000
python mohede.py run examples\04_game_arcade.mhd    # jendela game 2D (tkinter)
python mohede.py build examples\05_benchmark_kecepatan.mhd  # -> .exe native
python mohede.py bench                              # native vs interpreter vs Python
```

Atau cukup sebutkan filenya langsung:

```powershell
python mohede.py examples\01_dasar.mhd
```

Pengguna Windows juga bisa memakai launcher yang disediakan — di PowerShell
tambahkan `.\` di depan (karena folder kerja tidak ada di `PATH`):

```powershell
.\mohede.bat run examples\01_dasar.mhd
```

Dengan **Gaya Kertas**, Anda bisa menulis blok `maka ... selesai` tanpa kurung kurawal atau titik koma.

```mohede
nama adalah "Nia"
umur itu 10
tulis "Halo,", nama

jika umur lebih besar atau sama dengan 10 maka
    tulis "Siap jadi programmer cilik!"
selainnya
    tulis "Ayo terus belajar!"
selesai

hitung i dari 1 sampai 3
    tulis "Langkah ke", i
selesai
```

Contoh cepat gaya klasik `{ ... }` (100% tetap didukung penuh):

```mohede
let nama = "dunia"
fn sapa(salam = "Halo") { return "${salam}, ${nama}!" }
cetak(sapa())
cetak(sapa("Selamat pagi"))
```

Output:

```
Halo, dunia!
Selamat pagi, dunia!
```

## CLI Runner

| Perintah | Fungsi |
|---|---|
| `python mohede.py run file.mhd` | Menjalankan file `.mhd` (native C++23 bila bisa, interpreter sebagai fallback; `--native`/`--interpret` untuk memaksa) |
| `python mohede.py dev file.mhd [--port 8000]` | Mode pengembangan web: memantau perubahan `.mhd`/aset & menyegarkan browser otomatis via SSE Live-Reload |
| `python mohede.py init <nama> [-t cli\|web\|api\|game]` | Buat kerangka proyek Mohede baru lengkap dengan `utama.mhd`, `uji_utama.mhd`, & `mohede.toml` |
| `python mohede.py paket pasang\|daftar\|info\|hapus [target] [--ke folder]` | Kelola dependensi paket lokal (tersimpan di `paket_mohede/` + `mohede.toml` + `mohede.lock`) |
| `python mohede.py tambah <sumber> [--ke folder]` | Tambah paket dari folder lokal, URL berkas, atau repo Git — tercatat versi + SHA-256 di `mohede.lock` |
| `python mohede.py lepas <nama> [--ke folder]` | Lepas paket dari proyek (menghapus entri toml/lock & folder paket) |
| `python mohede.py lsp` | Jalankan Mohede Language Server (JSON-RPC stdio) untuk VS Code |
| `python mohede.py rekam file.mhd [-o out.mhdtrace]` | Rekam jejak eksekusi deterministik ke `.mhdtrace` |
| `python mohede.py putar file.mhdtrace [--langkah\|--ke N\|--daftar]` | Putar trace: langkah interaktif / state pada seq N / daftar event |
| `python mohede.py rapikan <file\|folder> [--cek]` (alias `fmt`) | Auto-formatter 4 spasi bawaan untuk file `.mhd` (mendukung blok `{ ... }` dan Gaya Kertas `maka ... selesai`) |
| `python mohede.py uji [path]` | Test runner bawaan untuk menjalankan semua fungsi `uji_*` pada `uji_*.mhd` |
| `python mohede.py build file.mhd [-o out.exe]` | Mengompilasi file `.mhd` menjadi `.exe` native mandiri (`-O3 -march=native -flto -std=c++23 -pthread`) |
| `python mohede.py bench [--cepat]` | Benchmark loop + Fibonacci: native vs interpreter vs Python |
| `python mohede.py file.mhd` | Sama seperti `run` (jalan pintas) |
| `python mohede.py repl` | REPL interaktif (`>>>`, ketik `keluar` untuk berhenti) |
| `python mohede.py check file.mhd [--ketat]` | Periksa sintaks (lexer + parser); dengan `--ketat` jalankan pemeriksa tipe statis gradual + kelengkapan `cocokkan` |
| `python mohede.py run file.mhd --dump-ast` | Cetak pohon AST untuk debugging |
| `python mohede.py version` | Tampilkan versi Mohede |
| `python mohede.py --help` | Bantuan |

Kode keluar (exit code): `0` sukses, `1` bila ada error bahasa/file,
`130` bila dihentikan pengguna (Ctrl+C).

Mode REPL mendukung blok multi-baris (prompt berubah menjadi `...`)
dan menampilkan nilai ekspresi tunggal secara otomatis:

```
>>> let x = 21
>>> x * 2
42
>>> fn duaKali(n) { return n * 2 }
>>> duaKali(x)
42
>>> keluar
```

## Contoh Program

Folder [`examples/`](https://github.com/serput03-art/mohede/tree/feat/mohede-3.4.0/examples) berisi:

| File | Isi |
|---|---|
| `01_dasar.mhd` | Dasar v3: `buat`/`tetap`, `tugas` + rekursi, lambda, `jika/selain jika/selainnya`, `selama`, `ulangi ... kali`, `untuk setiap ... dari`, `coba`/`tangkap`, daftar & peta. |
| `02_aplikasi_toko.mhd` | Kasir v3: `impor ... sebagai`, `komponen Keranjang`, `tugas beli/cariProduk`, checkout diskon member + PPN, struk belanja. |
| `helper_diskon.mhd` | Modul v3 yang di-import contoh 02 (diskon, pajak, format rupiah). |
| `03_fullstack_web.mhd` | **Website fullstack 100% `.mhd` v3**: `Layanan` + `Tampilan` (form interaktif) + `BasisData` SQLite. Buka `http://localhost:8000`. |
| `04_game_arcade.mhd` | **Game 2D arcade v3** (`Permainan`, tkinter): `saatUpdate`/`saatGambar`, input panah/WASD, koin, musuh, tabrakan, skor & nyawa. |
| `05_benchmark_kecepatan.mhd` | Beban kerja subset-native (loop 1 juta, `fib(28)`, pemrosesan daftar) — dibuat `.exe` dengan `build`, atau dibanding melalui `bench`. |
| `06_fitur_masa_depan.mhd` | Showcase v2.0.0: `kompilasi`, kontrak `syarat`/`jamin`, `izin`, `reaktif`/`kekal`, `jalankan latar`+`saluran`, `Akal` offline, paket `gunakan`, dan `Jendela` headless/GUI. |
| `07_asinkron_dan_paket.mhd` | Showcase v2.0.1: tugas `asinkron` + `tunggu` paralel, `KlienHTTP` async ke server lokal, `Berkas` async, dan paket `gunakan`. |
| `08_ketat_pola_native_oop.mhd` | Showcase v2.1.0: pemeriksa tipe `--ketat`, unboxed C++23, `cocokkan`, OOP `kelas`/`warisi` + multi-file `impor` native `.exe`, `JSON`, & `Kripto.sha256`. |
| `09_gaya_kertas_anak.mhd` | Gaya Kertas tanpa tanda titik koma dengan blok `maka ... selesai` dan pemeriksaan tipe ketat. |
| [`10_nilai_cadangan.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/10_nilai_cadangan.mhd) | Pengaturan volume dan nama pengguna dengan `jikaKosong` dan `??`. |
| [`11_lumbung.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/11_lumbung.mhd) | Skor persisten tanpa SQLite. |
| [`12_terbang.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/12_terbang.mhd) | Game penerbangan 3D dengan pustaka Ruang3D. |
| [`13_inti.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/13_inti.mhd) | Monitor keyboard untuk sektor boot BIOS x86. |
| [`14_lintas.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/14_lintas.mhd) | LCG untuk benchmark identik. |
| [`32_generik_sifat.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/32_generik_sifat.mhd) | Generik berbatas, sifat dan tugas latar. |
| [`33_borrow_llvm.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/33_borrow_llvm.mhd) | Pemeriksaan kepemilikan dan pembentukan LLVM IR. |
| [`34_alur.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/34_alur.mhd) | Jadwal kerja, dampak perubahan, jalur kritis dan siklus dependensi. |
| [`35_tabel.mhd`](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/35_tabel.mhd) | Baca dan tulis CSV dengan sel multibaris serta nomor pesanan bernol awal. |

## Backend, Web Fullstack, dan Game 2D (v2.0.0)

Semua modul berikut adalah **bawaan bahasa** (global, tanpa `import`),
murni pustaka standar Python — tidak perlu `pip install` apa pun.

### Server / Http — Backend API

```mohede
let app = Server.buat("Aplikasi Saya")

app.get("/api/items/:id", fn(req, res) {
    // req.params.id, req.query.cari, req.headers, req.method, req.path
    res.json({ id: int(req.params.id), cari: req.query.cari })
})

app.post("/api/items", fn(req, res) {
    let data = req.json                 // body JSON otomatis ter-parse
    res.status(201).json({ dibuat: data.nama })
})

app.put("/api/items/:id", fn(req, res) { res.json({ ok: benar }) })
app.delete("/api/items/:id", fn(req, res) { res.json({ ok: benar }) })

app.jalankan(8000)                      // blocking; Ctrl+C berhenti
```

| API | Keterangan |
|---|---|
| `Server.buat(nama?)` (alias `Http`; nama v3: `Layanan.buat`) | Membuat aplikasi server |
| `app.get/post/put/delete/patch(path, handler)` | Registrasi route; alias ID: `dapatkan`, `tambah`, `ubah`, `hapus`, `perbarui`. Path mendukung `:param` dan `{param}`. Handler: `fn(req, res) { ... }` |
| `req.params`, `req.query`, `req.headers`, `req.method`, `req.path` | Data request |
| `req.body` (teks mentah), `req.json` (ter-parse / `null`) | Isi body |
| `res.json(data)`, `res.html(teks)`, `res.teks(...)`, `res.kirim(...)` | Respons; `res.send`/`res.text` alias Inggris |
| `res.status(code)`, `res.header(nama, nilai)`, `res.redirect(url)` | Dapat dirantai: `res.status(201).json({...})` |
| Handler `return nilai` | Bila respons belum dikirim: map/list → JSON, string → teks |
| `app.statis(folder, prefix="/static")` | Sajian file statis aman path-traversal dengan **HTTP 206 Partial Content** (video scrubbing), **ETag/304**, `Cache-Control`, dan **Gzip otomatis** |
| `app.aktifkanHotReload()` / `app.picuReload()` | SSE Live-Reload (`/___nusa_reload`), otomatis aktif saat `python mohede.py dev` |
| `app.jalankan(port)` / `app.mulaiDiThread(port)` | Blocking / thread latar (mengembalikan handle berisi `port()` & `url`) |
| `app.tangani(method, path, body?)` | Dispatch in-process tanpa socket — untuk pengujian |

### Berkas / File & DB — Persistensi

```mohede
Berkas.tulisJSON("data.json", { nama: "Budi" })
let data = Berkas.bacaJSON("data.json")
Berkas.tulisTeks("catatan.txt", "halo")
cetak(Berkas.bacaTeks("catatan.txt"))
cetak(Berkas.env("PORT", "8000"))       // baca variabel lingkungan

let db = DB.buka("toko.db")             // SQLite (default ":memory:")
db.eksekusi("CREATE TABLE IF NOT EXISTS produk " +
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT)")
db.eksekusi("INSERT INTO produk (nama) VALUES (?)", ["Kopi"])
let rows = db.query("SELECT * FROM produk")
let satu = db.satu("SELECT nama FROM produk WHERE id = ?", [1])
db.tutup()
```

- `Berkas`: `bacaTeks`/`tulisTeks`/`tambahTeks`, `bacaJSON`/`tulisJSON`,
  `ada`, `hapus`, `daftarFile`, `env`/`ambilEnv`, `gabungPath`, `direktoriKerja`
  (alias Inggris tersedia untuk semuanya).
- `DB` (nama v3: `BasisData`, mis. `BasisData.buka(...)`): `query(sql, params?)` → list-of-map, `satu(...)` → map/`null`,
  `eksekusi(...)` → `{rowcount, lastInsertId}`, `mulaiTransaksi`/`commit`/`rollback`, `tutup`.
  Parameter SQL memakai `?` (aman dari SQL injection).

### Web / UI — Website Fullstack Murni `.mhd`

Builder deklaratif mengembalikan string HTML dengan CSS modern bawaan
(responsif + mode gelap otomatis) — tanpa file `.html`/`.js` terpisah:

```mohede
let isi =
    Web.kartu("Daftar Produk", Web.tabel(["Nama", "Harga"],
        [["Kopi", 95000], ["Teh", 45000]])) +
    Web.formAksi("/api/items",
        Web.input("nama", "Nama produk", "text") +
        Web.input("harga", "Harga", "number") +
        Web.tombol("Tambah"))
res.html(Web.halaman("Toko Saya", isi))
```

| Fungsi | Keterangan |
|---|---|
| `Web.halaman(judul, isi, opsi?)` | Dokumen HTML lengkap + CSS + runtime. Opsi map: `{tataLetak: "penuh"\|"bawaan", font, tema, deskripsi, gaya, skrip, kepala, bodyKelas, animasiHalus, gulirHalus, tanpaRuntime, bahasa}` |
| `Web.kartu(judul, isi)` | Panel kartu |
| `Web.elemen/bagian/wadah/grid/baris/navigasi/tautan/gambar` | Primitif semantik, CSS Grid, Flexbox, navigasi, tautan, gambar lazy-load |
| `Web.video(src, opsi?)`, `Web.svgInline(path)`, `Web.modal(...)`, `Web.marquee(...)`, `Web.kanvas(...)` | Media siap HTTP 206, SVG inline aman, dialog modal, pita berjalan, HTML5 Canvas |
| `Web.panggungGulir`, `Web.fluid`, `Web.gayaPeta`, `Web.gridVektor`, `Web.kursorKustom`, `Web.akordeonPita`, `Web.potongOrganik` | Motion scroll (`--p`), tipografi fluid `clamp`, CSS-in-Mohede bersarang (`&`/`@media`), dan komponen editorial v3.2–v3.3 |
| `Web.formAksi(url, isi, opsi?)` | Form: submit otomatis POST JSON ke backend (reload atau `{ async: benar }` tanpa reload) |
| `Web.tombolAksi(teks, method, url)` | Klik → `fetch(method, url)` → reload (mis. DELETE item) |
| `Web.input(nama, label, tipe, nilaiAtauOpsi)`, `Web.areaTeks`, `Web.pilih` | Kontrol form berlabel (mendukung `{ petunjuk, wajib, baris }`) |
| `Web.tabel(header, baris)`, `Web.daftar(items)` | Isi tabel/list ter-escape HTML otomatis |
| `Web.template(teks, data)` | Template: `{{kunci}}` (escape), `{{{kunci}}}` (raw), `{{#each list}}...{{/each}}` (`{{@index}}`, `{{this}}`), `{{#if}}...{{else}}...{{/if}}` |

### Komponen UI Deklaratif & Reaktivitas Browser (`tampilan` & `klien`)

Tulis komponen HTML terstruktur dan logika browser reaktif **100% dalam `.mhd`** tanpa menulis JavaScript mentah:

```mohede
tampilan Kartu(judul, deskripsi) {
    Tampilan.wadah(
        Tampilan.elemen("h3", judul) + Tampilan.elemen("p", deskripsi),
        { kelas: "kartu-studio" }
    )
}

buat gaya = r"""
.kartu-studio { padding: 1.5rem; border: 1px solid rgba(255,255,255,.15); }
"""

buat skrip = klien {
    buat hitung = status(0)
    buat out = pilih("#angka")
    efek(tugas() { jika out { out.textContent = teks(hitung.ambil()) } })
    dengar("#btn", "click", tugas() { hitung.ubah(tugas(n) => n + 1) })
}
```

Mendukung juga raw/multi-line string (`"""..."""`, `r"""..."""`), operator ternary (`kondisi ? a : b`), dan spread (`[...a, ...b]`, `{ ...x, ...y }`).

### Game / Kanvas — Engine Game 2D (tkinter)

```mohede
let g = Game.buat("Game Saya", 800, 600)   // atau Game.buat({judul, lebar, modeUji})
let pemain = {x: 100, y: 100, w: 40, h: 40}

g.saatUpdate(fn(dt) {                       // alias onUpdate
    if g.tombolDitekan("ArrowRight") || g.tombolDitekan("d") {
        pemain.x += 200 * dt
    }
})
g.saatGambar(fn() {                         // alias onDraw
    g.bersihkan("#0f172a")
    g.gambarKotak(pemain.x, pemain.y, pemain.w, pemain.h, "biru")
    g.gambarLingkaran(300, 200, 14, "emas")
    g.gambarTeks(16, 24, "Skor: " + g.ambilSkor())
})
g.jalankan()
```

| API | Alias Inggris |
|---|---|
| `Game.buat(...)` / `Game.buat({judul, lebar, tinggi, modeUji})` (nama v3: `Permainan.buat`) | `create` |
| `g.saatUpdate(fn)` / `g.saatGambar(fn)` — game loop | `g.onUpdate` / `g.onDraw` |
| `g.gambarKotak(x,y,w,h,warna)`, `gambarLingkaran(x,y,r,warna)`, `gambarTeks(x,y,teks,warna,ukuran)`, `gambarGaris`, `gambarSprite("file.gif", x, y)`, `g.bersihkan(warna)` | `drawRect`, `drawCircle`, `drawText`, `drawLine`, `drawSprite`, `clear` |
| `g.tombolDitekan("ArrowLeft"/"a"/"Spasi"/...)` | `g.keyDown` — juga `posisiMouse()`, `klikMouse()`, `saatTombol(fn)`, `saatKlik(fn)` |
| `g.cekTabrakan(a, b)` (objek `{x,y,w,h}` atau `{x,y,r}`) — juga global `cekTabrakan(a,b)` | `g.collides` |
| `g.tambahSkor(n)`, `g.aturSkor(n)`, `g.ambilSkor()`, properti `g.skor` | `addScore`, `setScore`, `getScore` |
| `g.langkah(dt)` — satu frame manual | `g.step` |

Warna menerima nama Indonesia/Inggris (`"merah"`, `"biru"`, `"emas"`, `"ungu"`, …)
atau kode hex (`"#38bdf8"`).

**Mode headless** (CI/pengujian tanpa jendela): buat game dengan
`Game.buat({modeUji: benar})` atau set env `MOHEDE_HEADLESS=1`.
Gambar direkam, bukan digambar; `jalankan()` menjalankan 120 frame contoh
(atau `jalankan(frame)`), dan input bisa dipalsukan dengan
`g.aturTombolDitekan("kanan", benar)`.

### Ekstensi VS Code Mohede 3.4.0

[Ekstensi resmi](https://github.com/serput03-art/mohede/tree/feat/mohede-3.4.0/vscode-mohede) menyediakan penyorotan sintaks, diagnostik, IntelliSense, bantuan parameter dan navigasi ke definisi. Untuk memasang [paket VSIX 3.4.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/vscode-mohede/mohede-3.4.0.vsix) dari folder sumber, jalankan perintah berikut.

```sh
code --install-extension vscode-mohede/mohede-3.4.0.vsix
```

Buka berkas `.mhd` dan ketik `alurRencana`, `tabelCSV` atau `ujiMandiri` untuk mencoba cuplikan baru. Sesuaikan jalur impor dengan lokasi program.

## Compiler Native & Benchmark (v3.0.0)

Mohede v3 menyertakan **transpiler AST → C++23** (`mohede/transpiler.py`)
yang mengompilasi program menjadi binary native mandiri lewat compiler
yang tersedia di `PATH` (`g++` → `clang++`, flag utama
`-O3 -march=native -flto -std=c++23 -pthread`, statis di Windows;
fallback `-O3 -std=c++20` untuk compiler lama). Hasilnya `.exe` yang
berjalan **tanpa Python**, dengan region/Arena allocator
(`ArenaMohede`) untuk list/map/fungsi hasil transpiler — alokasi
bump cepat tanpa urusan lifetime di kode sumber — dan instruksi CPU
modern dari `-march=native` (termasuk auto-vectorization bila pola
loop memungkinkan).

```powershell
python mohede.py build examples\05_benchmark_kecepatan.mhd
# -> examples\05_benchmark_kecepatan.exe

python mohede.py build file.mhd -o aplikasi.exe   # target khusus
python mohede.py run file.mhd                     # native bila bisa, interpreter bila tidak
python mohede.py run --native file.mhd            # paksa native (error bila tidak didukung)
python mohede.py run --interpret file.mhd         # paksa interpreter
python mohede.py bench                           # loop + Fibonacci: native vs interpreter vs Python
python mohede.py bench --cepat                   # skala kecil untuk pengujian
```

Sejak 2.3.0, `bench` memeriksa hasil setiap perhitungan sebelum menampilkan rasio kecepatan. Jika hasil tidak cocok atau durasi native tidak sah, perintah berakhir dengan kode 1. Beban native dikelompokkan ke dua kompilasi, satu untuk mode Nilai dan satu untuk mode Unboxed. Durasi kompilasi dilaporkan terpisah dari waktu eksekusi.

Python dan Mohede native menjalankan jumlah iterasi yang sama untuk uji paralel, LCG dan Fibonacci bertipe. Loop sederhana memakai ukuran berbeda dan dilaporkan per iterasi. Angka memori menunjukkan puncak proses Python yang juga menjalankan interpreter dan nilai tertinggi dari kedua proses native. Hasil bergantung pada perangkat, kompiler dan beban sistem.

**Cakupan backend native** meliputi inti bahasa: `buat`/`tetap`, `tugas`
(termasuk rekursi dan parameter default di ekor), percabangan, semua
perulangan (`selama`, `ulangi ... kali`, `untuk setiap`, gaya-C),
`coba`/`tangkap`, daftar/peta, interpolasi teks, operator lengkap, dan
fungsi bawaan inti. Fitur runtime penuh — modul `Layanan`/`Tampilan`/
`BasisData`/`Permainan`, `komponen`/`modul`, `impor`, lambda/closure —
belum ditranspilasi: `build` akan gagal dengan pesan jelas, sedangkan
`run` otomatis jatuh ke interpreter (dengan catatan di stderr) sehingga
**semua program tetap berjalan**. Bila tidak ada compiler C++ di `PATH`,
`build` menyimpan sumber `.cpp` sebagai fallback dan memberi petunjuk
memasang MinGW-w64/clang.

## Fitur Future-Gen 2.0.0

### Kontrak `syarat` / `jamin` (Design-by-Contract)
Ditulis langsung di tanda tangan tugas; `hasil` adalah nilai return pada pasca-kondisi. Diverifikasi interpreter **dan** native (wrapper C++):

```mohede
tugas transfer(saldo, jumlah) syarat jumlah > 0 dan saldo >= jumlah jamin hasil >= 0 {
    kembalikan saldo - jumlah
}
```

### Izin kapabilitas (`izin`)
`izin(murni) tugas f() {...}`, `izin(berkas, jaringan) tugas g() {...}`, atau blok `izin(berkas) { ... }`. Kapabilitas: `berkas`, `jaringan`, `basisdata`, `layanan`, `antarmuka`, `masukan`, `semua` (`murni` = himpunan kosong). Akses tanpa izin yang dideklarasikan ditolak runtime dengan pesan jelas berisi kapabilitas yang hilang. Di backend native, fungsi/blok ber`izin` sengaja ditolak transpilasi agar selalu jatuh ke interpreter yang menegakkannya.

### Konkurensi terstruktur (`jalankan latar` + `saluran`)
```mohede
buat ch = saluran(16)
jalankan latar {
    ch.kirim(6 * 7)
}
buat task = jalankan latar { kembalikan 42 }
cetak(ch.terima())        // 42 (task otomatis di-join di akhir blok/fungsi/program)
cetak(task.tunggu())      // 42
```
`saluran` thread-safe (`kirim/terima/cobaKirim/cobaTerima/tutup/panjang`) di interpreter maupun C++23 (`SaluranMohede` + condition_variable, task `std::thread` dengan registry yang di-join di akhir `main`). Capture latar bersifat by-value untuk skalar (daftar/peta tetap berbagi referensi) — samakan perilaku dengan berkomunikasi lewat saluran.

### `reaktif` & `kekal`
```mohede
buat harga = 10000
reaktif total = harga * 3     // turunan spreadsheet: hitung ulang otomatis
harga = 20000                // total langsung berubah
kekal penghitung = 0         // tersimpan atomik di .mohede-state/, pulih saat restart
```

### AI kelas satu (`Akal` / `tanyaAI`)
```mohede
buat data = Akal.tanyaAI("Jelaskan Mohede", { skema: { jawaban: "teks", skor: "angka" } })
```
Skema divalidasi tipe otomatis (bentuk ringkas `{kunci: "teks"}` maupun JSON-Schema `{type:"object", properties, required}`). Endpoint diatur env: `MOHEDE_AI_ENDPOINT` (OpenAI-compatible), `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OLLAMA_HOST`/`MOHEDE_AI_PROVIDER=ollama`, model via `MOHEDE_AI_MODEL`/`{model}`. **Tanpa kredensial, Akal memakai fallback offline deterministik yang tetap memenuhi skema** — tidak pernah crash saat pengujian (opsi `{ketat: benar}` mengubah kegagalan menjadi error). `Akal.status()` melaporkan penyedia aktif.

### GUI desktop native (`Jendela`)
```mohede
buat j = Jendela.buat("Aplikasi Saya", 800, 500)   // atau {judul, lebar, tinggi, modeUji}
j.label("Halo!")
buat nama = j.masukan()
j.tombol("Sapa", tugas() { cetak(nama.teks()) })
j.tampilkan()
```
Headless otomatis dengan env `MOHEDE_HEADLESS=1` atau `{modeUji: benar}` (widget dicatat, `picuTombol("teks")` memicu callback untuk pengujian).

### Time-travel (`rekam` / `putar`)
```powershell
python mohede.py rekam program.mhd            # -> program.mhdtrace
python mohede.py putar program.mhdtrace --langkah   # Enter=lanjut, kembali, lihat, pergi N
python mohede.py putar program.mhdtrace --ke 42     # state variabel pada seq 42
python mohede.py putar program.mhdtrace --daftar    # semua event
```
Trace merekam perubahan variabel, keputusan cabang, panggilan/return fungsi, dan I/O `cetak` ke JSON ringan.

### Metaprogramming `kompilasi { ... }`
Blok dieksekusi **saat transpilasi** (sebelum `.exe` dibuat): variabel level-atas yang didefinisikannya menjadi global native terinisialisasi (tabel konstan, validasi aset via `Berkas.ada(...)` dsb). Di interpreter, blok berjalan pada titik deklarasinya dengan scope yang sama.

### Paket & proyek (`init` / `paket` / `gunakan`)
```powershell
python mohede.py init proyekku                 # utama.mhd + uji_utama.mhd + mohede.toml
python mohede.py tambah ../libku               # salin ke paket_mohede/ + mohede.toml + mohede.lock (SHA-256)
python mohede.py paket daftar
```
```mohede
gunakan libku sebagai Lib          // atau: gunakan paket libku / impor "lib.mhd"
cetak(Lib.dobelkan(21))
```
Resolusi dependensi lokal: folder file saat ini → `paket/<nama>` (berkas `.mhd`, folder dengan `entry` dari `mohede.toml`, `utama.mhd`, atau `index.mhd`) → folder kerja/proyek.

### LSP di VS Code
Ekstensi Mohede 3.4.0 menyediakan diagnostik real-time (sintaks **dan variabel belum dideklarasikan**), **Go-to-Definition (F12)**, hover tipe/kontrak (`syarat`/`jamin`/`izin` ditampilkan), signature help, completion modul baru (`Akal`, `Jendela`, `saluran`, …), dan **Code Actions** perbaikan cepat (deklarasikan variabel hilang, tambah `kali`/`dari`, ganti nama kata kunci).

### Async/Await & Paket Terkunci (v2.0.1)
```mohede
asinkron tugas unduh(jalur) {
    buat resp = tunggu KlienHTTP.dapatkanAsinkron("http://127.0.0.1" + jalur)
    kembalikan resp.json
}
buat a = unduh("/satu")     // task — langsung kembali, tidak memblokir
buat b = unduh("/dua")      // berjalan paralel
cetak(tunggu a)
cetak(tunggu b)
```
Varian async tersedia di `KlienHTTP.dapatkanAsinkron/kirimAsinkron/mintaAsinkron`, `Waktu.tidurAsinkron(detik)`, dan `Berkas.bacaTeksAsinkron/tulisTeksAsinkron/bacaJSONAsinkron/tulisJSONAsinkron` (interpreter; native mendukung `asinkron tugas` + `tunggu` atas task). Manajer paket: `mohede tambah <folder|file|URL|repo.git>` memasang ke `paket_mohede/` dengan versi + **SHA-256 di `mohede.toml` & `mohede.lock`**; `mohede lepas <nama>` membersihkannya. Server LSP nyata (`mohede lsp`, JSON-RPC stdio) melayani completion anggota setelah titik, definisi lintas file `impor`, hover, **rename F2**, signature help, dan code actions ke `extension.js` (dengan fallback lokal bila server tidak ditemukan).

### Build Windows yang tangguh (v2.0.1)
`mohede build` kini menulis sumber/objek di direktori lokal **`.mohede_build/`** (bukan temp sistem) dan memindahkan `.exe` dengan retry anti-lock — menghindarkan kegagalan build akibat file sementara yang dikunci antivirus/OS Windows. Cakupan native diperluas: `Berkas` JSON/daftar/gabungPath, string `potong`/`ganti`, serta paritas `asinkron`/`tunggu` atas task.

## Panduan Sintaks Lengkap

### Komentar

```mohede
// komentar satu baris
# komentar satu baris juga boleh
/* komentar
   multi-baris */
```

### Variabel & Konstanta

```mohede
buat nama: teks = "Budi"     // standar v3; tipe terinferensi otomatis
buat umur: angka = 24        // anotasi opsional: angka/teks/logika/daftar/...
tetap PI_LOKAL = 3.14        // konstanta: tidak boleh diubah / didefinisikan ulang
buat tanpaNilai                 // otomatis bernilai kosong (null)
nama = "Budi Baru"           // penugasan ulang
umur += 1                    // +=, -=, *=, /=, %= juga didukung
// Alias lama tetap berfungsi: let/var/variabel, const/konstanta.
```

`buat`/`let` membaca seperti kalimat: *"buat nama …"*, *"tetap PI …"*.
Tanpa anotasi, tipe disimpulkan dari nilai awal.

Titik koma (`;`) bersifat **opsional** — akhir baris sudah menjadi pemisah
pernyataan (gaya modern). Keduanya boleh dicampur.

### Tipe Data & Anotasi Tipe (Opsional)

| Tipe | Literal | Keterangan |
|---|---|---|
| `int` | `42`, `-7`, `1_000` | Bilangan bulat (underscore sebagai pemisah ribuan boleh) |
| `float` | `3.14`, `1.72` | Pembagian selalu menghasilkan float (`7 / 2` → `3.5`) |
| `string` | `"halo"`, `'halo'` | Di bawah dibahas terpisah |
| `bool` | `true`/`false`, `benar`/`salah` | Ditampilkan sebagai `true`/`false` |
| `null` | `null`, `kosong` | Nilai kosong |
| `list` | `[1, 2, 3]` | Daftar terurut (indeks negatif didukung: `xs[-1]`) |
| `map` | `{ nama: "Sari" }` | Objek/kamus (poin di bawah) |
| function | `fn(x) => x` | Nilai fungsi kelas satu (first-class) |

Anotasi tipe bersifat opsional dan **dicek saat runtime**:

```mohede
let umur: int = 30
let harga: float = 15000      // literal int diterima untuk anotasi float
let aktif: bool = benar
let kode: string = "NS-001"
let daftar: list = [1, 2]
let data: map = { a: 1 }
let bebas: any = [1, "dua"]   // any = tipe apa pun
```

Nama tipe lain yang diterima: `integer`, `bulat`, `pecahan`, `teks`, `str`,
`boolean`, `array`, `daftar`, `dict`, `objek`, `number`, `angka`, `semua`.

> Tampilan float: nilai float yang bulat dicetak tanpa desimal
> (`6 / 3` tercetak `2`), tetapi `type(6 / 3)` tetap `"float"`.

### String & Interpolasi

```mohede
let nama = "Sari"
let nilai = 92
cetak("Halo, ${nama}! Nilai=${nilai + 8}")   // interpolasi ${ekspresi}
cetak('single quote juga bisa')
cetak("Baris baru:\nTab:\tPenutup:\" halohalo")
cetak("ab" * 3)                               // pengulangan string -> ababab
```

Escape yang didukung: `\n`, `\t`, `\r`, `\0`, `\\`, `\"`, `\'`, `\$`,
dan `\uXXXX`. Operator `+` pada string akan mengubah operand lain menjadi
teks secara otomatis (`"total: " + 42` → `"total: 42"`).

### List

```mohede
let buah = ["apel", "jeruk"]
buah.push("mangga")              // method: push, pop, len, contains, index, join
cetak(buah.len())                // 3
cetak(buah[0])                   // "apel"
cetak(buah[-1])                  // "mangga"
buah[1] = "jeruk bali"           // ubah elemen
cetak("apel" in buah)            // true  (operator `in`)
```

### Map (Objek)

```mohede
let pengguna = { nama: "Sari", umur: 28, aktif: true }
cetak(pengguna.nama)             // akses dengan titik
cetak(pengguna["umur"])          // akses dengan indeks
pengguna.umur += 1               // penugasan anggota (+= juga bisa)
pengguna["kota"] = "Bandung"     // menambah kunci baru

// shorthand (gaya JavaScript): { nama } sama dengan { nama: nama }
let nama = "Rina"
let profil = { nama, umur: 20 }
```

Method bawaan map: `keys()`, `values()`, `get(kunci, default)`, `len()`,
`contains(kunci)`. Kunci boleh berupa identifier, string, atau angka.

### Operator

| Kelompok | Operator | Catatan |
|---|---|---|
| Aritmetika | `+  -  *  /  %  **` | `**` pangkat; `/` selalu float; `%` modulo gaya Python. `*` juga mengulang string/list dengan int. |
| Perbandingan | `==  !=  <  <=  >  >=` | `==` membandingkan nilai dalam list/map secara mendalam; int dan float dibandingkan sebagai angka. |
| Logika | `&&`/`dan`, `&#124;&#124;`/`atau`, `!`/`bukan` | Short-circuit; hasil selalu bool. |
| Keanggotaan | `in` | `x in list`, `kunci in map`, `sub in string`. |
| Penugasan | `=  +=  -=  *=  /=  %=` | Bisa untuk variabel, indeks, dan anggota objek. |
| Update | `++  --` | Prefix (`++x`) dan postfix (`x++`). |
| Unary | `-  +  !` | Negasi angka dan logika. |

Presedensi (dari terendah): penugasan → `||` → `&&` → `==`/`!=` →
`<`/`<=`/`>`/`>=`/`in` → `+`/`-` → `*`/`/`/`%` → unary → `**` → postfix
(panggilan, indeks, titik). Karena unary menempel ke operand kirinya lebih
dulu, `-2 ** 2` bernilai `4`.

Semua operator di atas bersifat **ekspresi** — nilainya bisa dipakai langsung,
mis. `let lulus = nilai >= 75 && nilai != 100`.

### Fungsi

```mohede
tugas faktorial(n) {                 // standar v3 (`fn`/`fungsi` alias)
    jika n < 2 { kembalikan 1 }
    kembalikan n * faktorial(n - 1)  // rekursi didukung
}

tugas hitungLuas(panjang, lebar) { kembalikan panjang * lebar }

fn sapa(nama, sapaan = "Halo") {     // parameter default
    return sapaan + ", " + nama
}

let duaKali = (x) => x * 2           // lambda panah (kurung)
let geng = nama => "Tim " + nama     // lambda satu parameter tanpa kurung
let tambah = fn(a, b) => a + b       // lambda dengan kata kunci fn
let panjang = fn(s) { return s.len() }  // lambda badan blok

fn buatPenghitung() {                // closure
    let n = 0
    return fn() { n += 1; return n }
}
let hitung = buatPenghitung()
cetak(hitung())                      // 1
```

- Fungsi adalah nilai: bisa disimpan, dikirim sebagai argumen, dikembalikan.
- `return` tanpa nilai menghasilkan `null`.
- Jumlah argumen dicek: terlalu sedikit/melebihi parameter adalah error runtime.
- **Urutan penting:** fungsi harus *dideklarasikan sebelum dipanggil* saat
  runtime (tidak ada hoisting), kecuali pemanggilan rekursif di dalam tubuhnya sendiri.

### Percabangan

```mohede
if nilai >= 90 {
    cetak("A")
} else if nilai >= 80 {
    cetak("B")
} else {
    cetak("C")
}
```

Aliasnya: `jika ... selainnya { ... }`.

### Perulangan

```mohede
// Bentuk kalimat v3 (standar utama)
buat keranjang = ["apel", "jeruk"]
untuk setiap item dari keranjang {
    cetak(item)
}
ulangi 10 kali {
    cetak("lagi")
}
buat aktif = benar
selama aktif {
    aktif = salah
}

// for-in gaya lama tetap didukung (list, string per karakter, map per kunci)
for buahItem in ["apel", "jeruk"] {
    cetak(buahItem)
}
for i in range(0, 3) {            // range(awal, akhir) — akhir eksklusif
    cetak(i)                      // 0, 1, 2
}

// for-in berkurung juga bisa
for (huruf in "abc") { cetak(huruf) }

// for gaya C
for (let i = 0; i < 3; i++) {
    if i == 1 { continue }        // lewati iterasi ini
    cetak(i)
}

// while
let n = 0
while n < 3 {
    n += 1
    if n == 2 { break }           // hentikan loop
}
```

`break`/`continue` hanya boleh di dalam perulangan (tidak bisa melintasi
batas fungsi). Alias: `untuk`, `saat`/`selama`, `berhenti`, `lanjut`.

### Penanganan Error: coba / tangkap

```mohede
coba {
    buat hasil = 10 / 0
} tangkap gagal {
    cetak("Error: ${gagal}")   // pesan + posisi (baris, kolom)
}
```

Nama variabel tangkapan bersifat opsional (`tangkap { ... }`).
Hanya error bahasa yang tertangkap; `kembalikan`/`berhenti`/`lanjut`
di dalam `coba` tetap bekerja normal.

### Truthiness (Nilai Kebenaran)

Falsy: `false`, `null`, `0`, `0.0`, `""`, `[]`, `{}`.
Selain itu truthy — termasuk string `"false"` dan list `[0]`.

### Scope

- Blok `{ ... }` membuat scope baru; shadowing diizinkan:

```mohede
let x = 1
if true {
    let x = 2        // variabel baru di scope blok
    cetak(x)         // 2
}
cetak(x)             // 1
```

- Menugasi variabel yang belum didefinisikan adalah error (tidak ada
  deklarasi implisit ke scope global).
- Konstanta (`const`) tidak dapat diubah dari scope mana pun.

## Struktur Aplikasi: Component & Module

Dua konstruksi ini adalah kunci kerangka aplikasi Mohede. Keduanya
membuat *namespace* berisi field dan fungsi yang bisa diakses/member
melalui titik:

```mohede
component Keranjang {
    let items = []                       // field/state komponen

    fn tambah(nama, harga) {
        items.push({ nama, harga })
    }

    fn subtotal() {
        let total = 0
        for item in items { total += item.harga }
        return total
    }
}

Keranjang.tambah("Kopi", 15000)
cetak(Keranjang.subtotal())              // 15000
cetak(Keranjang.items.len())             // 1
```

Perbedaan niat pakai:

- **`component`** — komponen aplikasi yang memiliki *state* (field) dan
  perilaku. Fungsi di dalamnya menutup (closure) atas field komponen,
  jadi `items.push(...)` di atas mengubah state komponen itu sendiri.
- **`module`** — mengelompokkan fungsi & konstanta utilitas yang stateless:

```mohede
module Matematika {
    const VERSI = 1
    fn duaKali(x) { return x * 2 }
}
cetak(Matematika.duaKali(21))            // 42
cetak(Matematika.VERSI)                  // 1
```

Anggota yang tidak ada menghasilkan error yang mencantumkan anggota yang
tersedia.

## Import / Modul File

```mohede
import "helper_diskon.mhd" as Diskon
cetak(Diskon.hitungDiskon(600000, true))
```

- Path relatif diresolusi **relatif terhadap file yang meng-import**,
  lalu relatif terhadap folder kerja.
- Tanpa `as`, nama namespace berasal dari nama file
  (mis. `import "lib.mhd"` menjadi namespace `lib`; anggotanya diakses
  lewat `lib.<anggota>`).
- Semua deklarasi level atas file yang di-import menjadi anggota namespace-nya.
  Program modul dijalankan **sekali** (hasilnya di-cache); import sirkular
  terdeteksi sebagai error.
- Alias: `impor`/`sebagai` juga didukung.

## Fungsi Bawaan (Builtins)

| Fungsi | Alias | Keterangan |
|---|---|---|
| `print(...)` | `cetak`, `tampilkan` | Cetak argumen dipisah spasi + newline; mengembalikan `null` |
| `len(x)` | `panjang` | Panjang string/list/map |
| `type(x)` | `tip`, `tipe` | Nama tipe: `int`/`float`/`string`/`bool`/`null`/`list`/`map`/`function`/… |
| `str(x)` | `teks` | Ubah nilai menjadi teks |
| `int(x)`, `float(x)`, `bool(x)` | — | Konversi (string angka diterima) |
| `input(prompt)` | `masukan` | Baca satu baris dari pengguna (selalu string) |
| `range(a)` / `range(a, b)` / `range(a, b, langkah)` | — | List `[a, b, …)` |
| `abs`, `min`, `max` | `minimum`, `maksimum` | `min`/`max` menerima banyak argumen atau satu list |
| `sqrt` | `akar` | Akar kuadrat |
| `floor`, `ceil`, `round` | `bulatkan` | Pembulatan (`round(x, digit)`) |
| `pow(a, b)` | `pangkat` | Sama dengan `a ** b` |
| `push(list, x)`, `pop(list)` | — | Versi fungsi dari method list |
| `keys(map)`, `values(map)` | — | Daftar kunci / nilai |
| `contains(container, item)` | — | Sama dengan `item in container` |
| `upper(s)`, `lower(s)`, `trim(s)` | — | Transformasi string |
| `split(s, sep)`, `join(list, sep)` | — | Pecah/gabung string |
| `randint(bawah, atas)`, `random()` | `acakInt`, `acak` | Angka acak (inklusif) / float acak `[0,1)` |
| `assert(kondisi, pesan)` | — | Error runtime bila kondisi falsy |

Konstanta bawaan: `PI`, `E`.

Method bawaan (melalui titik):

- **list**: `push(...)`, `pop()`, `len()`, `length()`, `contains(x)`,
  `includes(x)`, `index(x)`, `join(sep)`
- **string**: `upper()`, `lower()`, `trim()`, `len()`, `length()`,
  `split(sep)`, `contains(s)`, `includes(s)`, `replace(lama, baru)`,
  `startswith(p)` / `endswith(p)` (string atau konversi teks)
- **map**: `keys()`, `values()`, `get(kunci, default)`, `len()`,
  `length()`, `contains(kunci)`, `includes(kunci)`

## Kata Kunci

Kata kunci tidak boleh dipakai sebagai nama variabel/fungsi. Setiap kata
kunci Inggris memiliki alias Indonesia yang setara persis:

| Inggris | Indonesia | Arti |
|---|---|---|
| `let`, `var` | **`buat`** (utama), `variabel` | Deklarasi variabel |
| `const` | **`tetap`** (utama), `konstanta` | Deklarasi konstanta |
| `fn`, `func`, `function` | **`tugas`** (utama), `fungsi` | Fungsi |
| `if` | `jika` (`selain jika` untuk else-if) | Percabangan |
| `else` | `selainnya`, `selain` | Cabang lain |
| `while` | `saat`, `selama` | Perulangan bersyarat |
| `for` | `untuk` (`untuk setiap ... dari ...`) | Perulangan |
| — | `ulangi ... kali` | Ulangi blok N kali |
| — | `coba` / `tangkap` | Penanganan error |
| `in` | `dari`, `dalam` | Sumber perulangan / operator keanggotaan |
| `return` | `kembalikan` | Keluar dari fungsi |
| `break` | `berhenti` | Hentikan perulangan |
| `continue` | `lanjut` | Iterasi berikutnya |
| `true` / `false` | `benar` / `salah` | Boolean |
| `null` | `kosong`, `nil` | Nilai kosong |
| `and` / `or` / `not` | `dan` / `atau` / `bukan` | Logika |
| `component` | `komponen` | Komponen aplikasi |
| `module` | `modul` | Modul inline |
| `import` | `impor` | Import file |
| `as` | `sebagai` | Alias import |
| — | **`tampilan`** | Deklarasi komponen HTML deklaratif |
| — | **`klien`** | Blok skrip browser reaktif → ES2022 JS |

## Penanganan Error

Ada tiga kelas error, semuanya menampilkan **file, baris, kolom**, cuplikan
baris sumber, dan penunjuk `^`:

```
Error Sintaks pada contoh_rusak.mhd baris 2, kolom 5: Diharapkan nama variabel; ditemukan '=' 
  | let = 5
  |     ^
```

- **Error Leksikal** — karakter tidak dikenal, string/komentar tidak ditutup.
- **Error Sintaks** — struktur salah (kurung tidak seimbang, nama hilang,
  target penugasan tidak valid, dsb).
- **Error Runtime** — variabel belum didefinisikan, pembagian dengan nol,
  indeks di luar jangkauan, kunci map tidak ditemukan, tipe tidak cocok
  dengan anotasi, konstanta diubah, jumlah argumen salah, `break` di luar
  loop, rekursi tak berujung (batas kedalaman panggilan 1000), dsb.

Contoh error runtime:

```
Error Runtime pada program.mhd baris 2, kolom 7: Variabel 'tidakAda' belum didefinisikan
  | cetak(tidakAda)
  |       ^
```

## Arsitektur

Pipeline interpreter (*tree-walking*):

```
sumber .mhd ──► Lexer ──► token ──► Parser ──► AST ──► Interpreter ──► output
              (lexer.py)        (parser.py)   (ast_nodes.py)  (interpreter.py)
                                              error : errors.py (+ penunjuk baris)
CLI         : mohede.py (run / repl / check / --dump-ast / version)
```

| File | Tugas |
|---|---|
| `mohede_mandiri/kompiler.mhd` | Pemindai, parser dan pembangkit kode mandiri untuk Node.js |
| `peralatan/mandiri.cjs` | Penggerak bootstrap dan pembanding dua generasi |
| `pustaka/` | Perencana dependensi dan pembaca serta penulis CSV dalam Mohede |
| `mohede/llvm_backend.py` | Pembangkit LLVM IR untuk sebagian profil inti |
| `mohede/lexer.py` | Tokenisasi, kata kunci dwibahasa, string + interpolasi, komentar, posisi token |
| `mohede/parser.py` | Recursive descent + precedence; membangun AST; interpolasi `${}` menjadi ekspresi |
| `mohede/ast_nodes.py` | Definisi node AST (program, pernyataan, ekspresi) |
| `mohede/interpreter.py` | Evaluasi AST: environment berjenjang, closure, konstanta, namespace modul/komponen, builtins, import |
| `mohede/errors.py` | `MohedeError` dengan format baris + caret, serta sinyal alur internal (`return`/`break`/`continue`) |
| `mohede/nsvalues.py` | Protokol objek Python-backed + konversi nilai NS↔Python (JSON/SQLite) |
| `mohede/stdlib_server.py` | v2 `Server`/`Http`: routing, request/response, static files, socket server |
| `mohede/stdlib_web.py` | v2 `Web`/`UI`: builder HTML + runtime form/aksi + template engine |
| `mohede/stdlib_data.py` | v2 `Berkas`/`File` (I/O, JSON, env) & `DB` (SQLite) |
| `mohede/stdlib_game.py` | v2 `Game`/`Kanvas`: engine tkinter + mode headless, input, tabrakan |
| `mohede/stdlib_ai.py` | v2.0 `Akal`/`AI`: LLM OpenAI-compatible/Gemini/Ollama + fallback offline & validasi skema |
| `mohede/akal_*.py` | v3.2.0 pelatihan, inferensi, evaluasi, penyimpanan model, pencarian BM25 dan agen |
| `mohede/templat/ai/` | Proyek dari `init --template ai` dengan data, pengujian, penyimpanan model dan obrolan lokal |
| `mohede/lsp.py` | v2.0.1–3.0.0 Language Server JSON-RPC stdio (`mohede lsp`): diagnostik parser asli + analisis `profil inti` (`E001`–`E012`), completion titik & `@atribut`, definisi lintas file, hover kontrak & intrinsik sistem, rename, code actions |
| `mohede/ir.py` | v3.0.0 Typed Systems IR, mesin tata letak ABI C/x86-64 (`@tataletak(c)`, `@padat`, `@sejajar`, bitfield), evaluator konstan, `--dump-ir` & `--laporan-stack` |
| `mohede/inti_checker.py` | v3.0.0 Analisis statis sistem ketat `profil inti` (`E001`–`E012`: gerbang `bahaya`, *definite init*, `@milik`/`pindah`, anti kebocoran stack, kelengkapan `cocokkan`, `pastikan_kompilasi`) |
| `mohede/inti_compiler.py` | v3.0.0 Kompilator freestanding bare-metal C++23 (`-ffreestanding -mno-red-zone -mgeneral-regs-only`), verifikasi kemurnian `nm`/`objdump`, dan `bench --sistem` |
| `mohede/stdlib_window.py` | v2.0 `Jendela`/`Window`: GUI desktop tkinter + mode headless |
| `mohede/tracer.py` | v2.0 Perekam jejak `.mhdtrace` untuk `rekam`/`putar` (time-travel) |
| `mohede/transpiler.py` | v3–3.0.0 Transpiler AST → C++23 + runtime native (`Nilai`, RAII/Arena, `DepthGuard`, latar/saluran, kontrak, `kompilasi`) |
| `mohede/transpiler_js.py` | v4 Transpiler AST → ES2022 JavaScript (`klien { ... }`) + micro-runtime sinyal |
| `mohede.py` | CLI: `mandiri`, `run`, `dev`, `build` (`.exe` & `--profil inti`), `bersih`, `bench` (`--cepat`/`--lintas`/`--sistem`), `init`+`paket`, `rekam`/`putar`, `fmt`/`rapikan`, `uji`, `repl`, `check` (`--ketat`/`--profil inti`), `lsp`, `version` |
| `mohede.bat` / `mohede.cmd` | Launcher Windows |

Struktur proyek:

```
bahasa_baru/
├── README.md
├── mohede.py / mohede.bat
├── mohede_mandiri/  (kompiler.mhd dan benih.cjs)
├── peralatan/       (mandiri.cjs dan uji_pustaka.py)
├── pustaka/         (Alur.mhd dan Tabel.mhd)
├── .vscode/tasks.json   (Ctrl+Shift+B menjalankan file .mhd)
├── mohede/          (lexer, parser, ast_nodes, interpreter, errors,
│                         nsvalues, stdlib_server/web/data/game/ai/window,
│                         tracer, transpiler, transpiler_js)
├── examples/
│   ├── 01_dasar.mhd
│   ├── 02_aplikasi_toko.mhd
│   ├── 03_fullstack_web.mhd
│   ├── 04_game_arcade.mhd
│   ├── 05_benchmark_kecepatan.mhd
│   ├── 06_fitur_masa_depan.mhd
│   ├── 06_paralel_dan_kelas.mhd
│   ├── helper_diskon.mhd
│   └── paket/demo/        (paket lokal untuk `gunakan demo`)
├── vscode-mohede/   (ekstensi VS Code Mohede 3.4.0: klien LSP server
│                         `mohede lsp` dengan diagnostik E001-E012,
│                         IntelliSense/hover sistem & `@atribut`, grammar,
│                         snippets, ikon .mhd, mohede-3.4.0.vsix)
├── docs/
│   ├── mandiri.md
│   └── spesifikasi_mohede_v3_inti.md
└── tests/
    ├── test_nusascript.py, test_v2..v5.py, test_v11..v260.py
    ├── test_native_cli.py, test_portabel.py, test_layanan250.py
    ├── test_v30_core_fixes.py, test_v30_systems_frontend.py
    ├── test_v30_inti_checker_ir.py, test_v30_inti_compiler.py
    ├── test_v30_os_runtime.py, test_v30_differential.py
    └── test_v33_prioritas.py, test_v340.py, mandiri.test.cjs
```

## Menjalankan Pengujian

[Pengujian lokal 3.4.0](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/HASIL_UJI_3.4.0.md) di Windows x64 mencatat **334 tes Python dan 4 tes Node.js lulus**. Uji pustaka juga memeriksa 100 tabel dan 100 graf di interpreter, VM native dan Node.js.

```sh
node --test tests/mandiri.test.cjs
python -m unittest discover -s tests -v
python peralatan/uji_pustaka.py
```

Uji Node dapat dijalankan langsung dari arsip sumber. Untuk rangkaian lengkap, ikuti [petunjuk penyiapan VM dan alat pengembangan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/CONTRIBUTING.md).

## Membuat Aplikasi Sendiri

Pola kerangka aplikasi yang dianjurkan: data sebagai list-of-map, state
aplikasi sebagai `component`, utilitas lintas file sebagai modul import.

```mohede
// app.mhd
import "util.mhd" as Util

component App {
    let pengguna = []
    fn tambahPengguna(nama) { pengguna.push({ nama }) }
    fn total() { return pengguna.len() }
}

App.tambahPengguna("Sari")
App.tambahPengguna("Budi")
cetak("Total pengguna: ${App.total()}")
```

Untuk menjalankan: `python mohede.py run app.mhd`. Batas kedalaman panggilan
fungsi adalah 1000 — struktur data yang dalam (mis. pohon sangat besar)
sebaiknya diproses secara iteratif.

## Keterbatasan & Roadmap

Pilih jalur eksekusi sesuai fitur yang dipakai program.

- **Kompiler mandiri** menerjemahkan sebagian profil aplikasi ke ES2022. Hasil `.cjs` berjalan di Node.js. Lihat [batas dukungan dan cara menguji dua generasi](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/mandiri.md).
- **CLI lengkap** memakai interpreter Python untuk fitur seperti layanan web, SQLite, GUI dan Akal. Perintah `run` dapat beralih ke interpreter saat program memerlukan fitur yang belum tersedia di backend native.
- **Build native** memerlukan kompiler C++23. Perintah `build` melaporkan fitur yang belum dapat dikompilasi ke executable.
- **Profil inti** memakai pemeriksaan dan format keluaran tersendiri. Lihat [spesifikasi profil inti](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/docs/spesifikasi_mohede_v3_inti.md) dan [contoh LLVM](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/examples/33_borrow_llvm.mhd).

Usulan pengembangan dan petunjuk kontribusi tersedia di [peta jalan](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/ROADMAP_KALAHKAN_PYTHON.md) dan [panduan kontributor](https://github.com/serput03-art/mohede/blob/feat/mohede-3.4.0/CONTRIBUTING.md).

## Troubleshooting

| Gejala | Solusi |
|---|---|
| `'python' tidak dikenali` | Pasang Python 3.10+ lalu ulangi dari terminal baru, atau jalankan dengan launcher: `py mohede.py run file.mhd`. |
| Di PowerShell: `mohede.bat tidak dikenali` | Jalankan `.\mohede.bat ...` (PowerShell tidak menjalankan file dari folder kerja tanpa `.\`). |
| `Variabel 'x' belum didefinisikan` | Deklarasikan dengan `let`/`const` sebelum dipakai; fungsi juga harus dideklarasikan sebelum dipanggil. |
| Nama variabel ditolak parser | Nama tidak boleh berupa kata kunci (mis. `kosong`, `untuk`, `dari` adalah kata kunci; beri nama lain seperti `dataKosong`). |
| File hasil import tidak ditemukan | Path import relatif terhadap file peng-import — periksa lokasi file `.mhd` yang di-import. |
| `Izin 'berkas' tidak dimiliki...` | Fungsi/blok berjalan dalam konteks `izin(...)` yang tidak menyertakan kapabilitas itu. Tambahkan kapabilitasnya, mis. `izin(berkas) tugas ...`, atau panggil dari konteks tanpa batasan. |
| `build` menolak program ber-`izin`/`reaktif`/`kekal`/modul runtime | Fitur tersebut ditegakkan runtime interpreter; jalankan dengan `mohede.py run` (fallback otomatis) — `build` hanya untuk subset native. |
| `Address already in use` saat server jalan | Port sudah dipakai program/server lain: pilih port lain, mis. `app.jalankan(8001)` atau set env `PORT`. |
| Jendela game tidak muncul / error tkinter | Pastikan Python terpasang dengan tkinter (bawaan installer Python Windows). Untuk CI/tanpa layar gunakan mode headless: env `MOHEDE_HEADLESS=1`. |
| Ikon `.mhd` tidak berubah di Explorer | Bahasa memakai ikon default bila tema ikon kustom aktif; matikan tema kustom (Default) untuk melihat logo Mohede, atau muat ulang jendela VS Code setelah memasang ekstensi Mohede 3.4.0. |
| `build` gagal: fitur tidak didukung backend native | Program memakai modul runtime/`komponen`/lambda. Jalankan dengan `python mohede.py run file.mhd` (fallback interpreter) atau pindahkan logika intinya ke subset native (lihat contoh 05). |
| `build` menyimpan `.cpp` bukan `.exe` | Compiler C++ (`g++`/`clang++`) tidak ada di `PATH`. Pasang MinGW-w64 atau clang, buka terminal baru, lalu ulangi `build`. |

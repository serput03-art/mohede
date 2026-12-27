# Hasil pengujian Mohede 3.4.0

Pengujian lokal tanggal 27 Desember 2026 menggunakan Windows x64, Python 3.15.2, Node.js 24.22.1 dan MinGW-w64 GCC/G++ 14.0.1. Mode tanpa layar aktif untuk pengujian GUI. Mesin dan CLI Python memakai pustaka standar.

## Kompiler mandiri di QuickJS

Kompiler dan penggerak perintah berada di [kompiler.mhd](mohede_mandiri/kompiler.mhd). [Langkah reproduksi](docs/mandiri.md) menghasilkan **74.913 byte identik** pada generasi pertama, kedua dan ketiga. SHA-256 keluaran UTF-8 dengan akhir baris LF adalah `0d4fa1f004eb82c8a6d41ab89ee80cd2b67397f5033e055ac4d56b3fb141f37b`.

- Pengujian memakai QuickJS 2026-06-04 di Windows x64 dan QuickJS 2025-04-26 di Alpine Linux. [Uji pustaka](tests/mandiri.mhd) dijalankan oleh kompiler hasil pembangunan.
- [Uji perubahan sintaks](tests/ubah_kompiler.mhd) lulus melalui QuickJS di Windows dan Docker serta Node.js. Kata `wartakan` hanya dikenal setelah perubahan pada salinan kompiler. Tiga hasil kompilasi identik menghasilkan `Ya'ahowu! 42` dari program uji.
- Seluruh 334 pengujian regresi lokal lulus dalam 1.488,282 detik. Pemeriksaan sintaks terpisah terhadap 46 berkas di `examples/` meloloskan 30 berkas. Enam belas berkas memakai sintaks lanjutan seperti `klien`, `asinkron` atau atribut sistem yang masih memerlukan mesin klasik. Pemeriksaan sintaks tidak menjamin semua modul tersedia saat program dijalankan.
- Image `mohede/mohede:3.4.0-mandiri` untuk Linux AMD64 dan ARM64 memakai generasi ketiga tanpa Python, Node.js, VM C++ atau berkas benih awal. Digest indeks saat penerbitan adalah `sha256:058ecd08876971cf7d4f8577871973336724bc8d9a76e372268ddc34f26a8d0b`.
- Sepuluh tes kompatibilitas dalam `tests/mandiri.test.cjs` dan `tests/mandiri-murni.test.cjs` lulus. Node.js dipakai untuk pengujian ini.
- Cakupan ini berlaku untuk [profil mandiri](docs/mandiri.md). Implementasi klasik untuk modul lain masih tersedia di repositori.

## Arsip pengujian awal 3.4.0 sebelum perubahan QuickJS

Hasil di bawah memakai [revisi 997446c](https://github.com/serput03-art/mohede/tree/997446c) dan menggambarkan versi lama dari kompiler serta runtime.

### Kompiler mandiri

Empat jalur berikut menerjemahkan [sumber yang sama](https://github.com/serput03-art/mohede/blob/997446c/mohede_mandiri/kompiler.mhd) menjadi **45.740 byte identik** setelah menyamakan akhir baris ke LF. Nilai SHA-256 keluaran UTF-8 adalah `07e18b01581d0f5a980a193d95b03133d698a713839fe24c7d54489bdb5dc212`.

| Jalur awal | Pemeriksaan |
|---|---|
| Interpreter Python | `python mohede.py run --interpret mohede_mandiri/kompiler.mhd` dengan jalur sumber sebagai masukan |
| VM C++23 | `bin/mohede.exe mandiri --tanpa-python --uji` |
| Executable yang dibuat dari sumber Mohede | `python mohede.py build mohede_mandiri/kompiler.mhd -o bin/kompiler.exe` lalu jalankan executable dengan jalur sumber sebagai masukan |
| Node.js | `node peralatan/mandiri.cjs --benih --uji` |

Empat tes `node --test tests/mandiri.test.cjs` lulus dengan `PATH` kosong pada proses anak. Tes mencakup dua generasi, penggunaan hasil kompilasi di direktori terpisah, contoh 05, 14, 34, 35, generator binding, validator paket, literal bilangan, operator, perbandingan koleksi dan perlindungan hasil sebelumnya saat sumber salah.

Uji paritas keluaran dengan interpreter mencakup contoh 01, 02, 08, 09, 10, 34 dan 35. Ketiga cuplikan [panduan](docs/mandiri.md) juga dijalankan di kedua jalur. Kompiler mandiri mencakup sebagian profil aplikasi. Runtime yang disertakan dalam `.cjs` memerlukan Node.js. Fitur sistem dan beberapa fitur aplikasi masih memakai implementasi Python atau C++.

## Regresi dan integrasi

| Pemeriksaan | Cakupan |
|---|---|
| `python -m unittest discover -s tests -v` | 334 tes lulus dalam 1.130,833 detik, tanpa kegagalan atau tes yang dilewati |
| `python -m unittest discover -s tests -p test_v340.py -v` | 13 tes regresi dan paritas lulus |
| `python peralatan/uji_pustaka.py` | 100 tabel CSV dan 100 graf dependensi lulus pada setiap mesin, yaitu interpreter, VM tanpa Python dan keluaran mandiri di Node.js |
| `node --check` | `extension.js`, `languageData.js`, `mandiri.cjs` dan `benih.cjs` lulus |
| `npx --yes @vscode/vsce package` | VSIX 3.4.0 terdiri dari 19 berkas dan dikemas tanpa peringatan |
| Pemasangan sementara | `pasang.ps1 -Tujuan` di folder dengan spasi, dua generasi tanpa Python, serta kompilasi dan eksekusi contoh CSV berhasil |

Pembangkit kasus pustaka menggunakan benih tetap 340. Pembanding CSV berasal dari `csv.DictWriter` Python. Untuk graf, acuan menghitung waktu selesai sebelum urutan simpul diacak, kemudian memeriksa durasi dan himpunan pekerjaan terdampak.

Delapan percobaan menimpa berkas sumber ditolak. Pengujian memakai tujuan yang sama dan tautan keras pada `build` native, `build` aplikasi Python, `build` LLVM dan `bindgen`. Isi berkas tetap utuh. Contoh 32 juga dijalankan sebagai executable native dengan keluaran `[Ringkasan] Kotak(42) | total=100`. Jumlah objek yang dikumpulkan bergantung pada mesin.

Diagnostik ekstensi VS Code tidak melaporkan kesalahan untuk tiga sumber di `mohede_mandiri/`, dua pustaka dan contoh 32–35. Arsip sumber dan ZIP Windows diuji setelah diekstrak ke direktori kosong. Pemeriksaan meliputi checksum, isi VSIX, bootstrap dua generasi serta contoh dan uji pustaka.

## LLVM

IR contoh 33 berhasil diubah menjadi objek untuk `x86_64-unknown-none-elf`, `aarch64-unknown-none-elf` dan `wasm32-unknown-unknown` memakai frontend Clang dalam Zig 0.14.1. Untuk pengujian antarmuka C pada Windows, target x86-64 diubah menjadi `x86_64-w64-windows-gnu` saat pembentukan objek. Clang melaporkan perubahan target tersebut.

Program uji C yang ditautkan dengan GCC memeriksa `jumlah_rentang(10) == 45`, `uji_pinjam_aman() == 64` dan evaluasi singkat ekspresi pembagian pada `aman(0)`, `aman(2)` serta `aman(42)`. Pengujian eksekusi hanya dilakukan di Windows x64. AArch64 dan wasm32 diuji sampai pembentukan objek.

## Pengukuran lokal

- `python mohede.py bench --cepat` memverifikasi nilai loop, Fibonacci, pemrosesan paralel dan LCG. Contohnya, delapan tugas menghasilkan total `5976008129`, LCG menghasilkan `337877735` dan `fib(33)` menghasilkan `3524578`.
- `python mohede.py bench --sistem` menghasilkan checksum `0xaf1f0c4d46b46380` yang sama untuk Mohede profil inti, C dan C++ pada 2.000.000 iterasi. Objek Mohede berukuran 1.048 byte tanpa simbol eksternal tak terpecahkan. Rust dilewati karena instalasi MSVC tidak menyediakan `link.exe`.

Angka ini berasal dari satu mesin pengembangan dengan pekerjaan lain yang berjalan bersamaan. Gunakan benchmark tersebut untuk memeriksa hasil dan ulangi pada mesin target sebelum menilai performa.

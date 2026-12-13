# Hasil uji lokal Mohede 2.4.0

Pengukuran pada 12 Desember 2026 menggunakan Windows x64 dan AMD Ryzen 7 5825U. Angka di bawah hanya berlaku untuk mesin dan beban ini.

## Deret satu juta langkah

Jalankan `python mohede.py bench --lintas` dari folder sumber dengan CLI di `bin`. Contoh [14_lintas.mhd](examples/14_lintas.mhd) menggunakan nilai awal `x = 1`. Untuk setiap `i` dari 0 sampai 999999 inklusif, semua implementasi menghitung `x = (x * 31 + i) % 1000000007`. Nilai antara muat dalam bilangan bulat bertanda 64 bit. Hasil akhir yang dicetak setiap proses adalah **121894264**.

| Implementasi | Median awal (ms) | Median paket akhir (ms) | Hasil cocok |
|---|---:|---:|---:|
| Mohede hasil `mohede build --tanpa-python` | 17,503 | 17,484 | 18/18 |
| Mohede hasil `python mohede.py build` dengan tipe bulat | 16,600 | 15,638 | 18/18 |
| Mohede VM C++ lewat `mohede run --tanpa-python` | 29,351 | 27,219 | 18/18 |
| Interpreter Mohede lewat `python mohede.py run --interpret` | 1.162,809 | 1.223,389 | 18/18 |
| Python 3.12.10 | 182,999 | 204,205 | 18/18 |
| C++ GCC 14.0.1 | 23,246 | 20,443 | 18/18 |
| Rust 1.100.1 | 20,152 | 18,279 | 18/18 |
| Go 1.27.2 | 21,912 | 21,599 | 18/18 |
| C# csc .NET Framework 14.8.10001.0 | 45,445 | 39,804 | 18/18 |

Pengukuran dilakukan dua kali, sebelum dan sesudah perbaikan kasus sisa bagi bilangan bulat terkecil. Pada setiap pengukuran, satu proses pemanasan per implementasi dijalankan sebelum sembilan putaran terukur. Urutan eksekusi bergeser setiap putaran. Waktu dihitung dari peluncuran proses sampai keluar, termasuk inisialisasi, pemuatan kode, I/O, dan pencetakan. Kompilasi dikecualikan. Kode sumber dan opsi kompilasi pembanding tersedia di [mohede/lintas.py](mohede/lintas.py). Angka ini sensitif terhadap biaya memulai proses terutama untuk program singkat. Selisih beberapa milidetik belum cukup untuk menentukan peringkat bahasa.

Loop ini memenuhi syarat optimasi aritmetika bilangan bulat. Program yang banyak melakukan alokasi, pemanggilan fungsi, grafik atau I/O bisa memberi hasil berbeda. Untuk mengukur beban lain di Mohede, gunakan `python mohede.py bench --cepat` yang mencakup Fibonacci, loop dan pemrosesan paralel.

## Pemeriksaan fitur

Perintah `python -m unittest discover -s tests -v` menyelesaikan 180 tes dengan hasil `OK`. Pemeriksaan sintaks kedua berkas JavaScript ekstensi, pengemasan VSIX dan `python mohede.py bench --cepat` juga selesai. Sebagai uji tambahan, 120 variasi loop bilangan bulat menghasilkan keluaran identik antara interpreter biasa, jalur optimasi dan VM mandiri.

- **Windows x64**. ZIP diuji di direktori sementara berisi spasi dan huruf non-ASCII. CLI terpasang bisa menjalankan contoh tanpa Python dalam PATH. Pemeriksaan ketat untuk contoh 11 sampai 14 berhasil.
- **Linux x64 dan macOS ARM64**. Kompilasi silang menggunakan [Zig](https://ziglang.org/download/) 0.15.2 berhasil di Windows. Biner Linux berformat ELF64 x86-64 statis. Biner macOS berformat Mach-O ARM64, menargetkan macOS 13.0 dan memuat libSystem. Format, arsitektur dan isi arsip diperiksa. Belum ada uji eksekusi pada Linux atau macOS. Biner macOS belum dinotarisasi.
- **Lumbung**. Data yang ditulis Python dapat dibaca CLI mandiri dan sebaliknya. Uji dua proses berurutan menyimpan skor 10 lalu 20. Pengujian juga meliputi berkas rusak, pembatasan izin dan penulis kedua.
- **Lintas Awan**. CLI mandiri dan program hasil kompilasi menghasilkan HTML yang sama. Uji Chrome dengan WebGL melalui SwiftShader meliputi kontrol, jeda, lanjut, menang, kalah dan mulai ulang. Belum ada pengukuran laju bingkai GPU fisik.
- **Inti**. Sektor 512 byte diuji dalam disket virtual 1,44 MB lewat emulator x86 v86 dan SeaBIOS. Layar pertama, bantuan dengan H, pembersihan dengan C dan pesan akhir dengan Q terverifikasi pada layar VGA virtual. Uji ini tidak menulis disk fisik.

## Membuat ulang paket lintas platform

Dari root sumber, dengan `zig` di PATH dan folder `.mohede_build` tersedia, jalankan perintah berikut untuk setiap target. Contoh ini memakai sintaks shell POSIX. Arahkan `--zig` ke direktori distribusi yang berisi berkas LICENSE dan subdirektori lib untuk menyertakan lisensi runtime.

```sh
for target in x86_64-linux-musl aarch64-macos
do
    zig build-exe -j1 -target "$target" -O ReleaseFast -fstrip -lc++ -lc -cflags -std=c++23 -pthread -- native_cli/mohede_main.cpp "-femit-bin=.mohede_build/mohede-$target"
done
python3 peralatan/kemas.py --zig /lokasi/zig --target x86_64-linux-musl --target aarch64-macos
```

Pemasang `pasang.sh` menyalin biner pada paket khusus OS. Pada paket sumber, pemasang membangun CLI dari C++ terlebih dahulu. CI menyiapkan pengujian terpisah di Windows, Linux dan macOS.

## Mengulang uji boot

Buat folder `dist` bila belum ada dan jalankan `mohede inti examples/13_inti.mhd -o dist/inti.img`. Emulator berikut hanya dibutuhkan untuk uji pengembangan tambahan. Gunakan [v86](https://github.com/copy/v86) versi npm 0.5.494. Siapkan satu direktori berisi `package/build/` dari arsip npm v86 serta [seabios.bin](https://github.com/copy/v86/blob/master/bios/seabios.bin) dan [vgabios.bin](https://github.com/copy/v86/blob/master/bios/vgabios.bin). Jalankan `node peralatan/uji_boot.mjs direktori-emulator`. Setelah berhasil, uji menghasilkan `dist/inti-floppy.img`.

Citra ini mendemonstrasikan sektor boot interaktif BIOS x86. Belum ada kernel umum, multitasking, sistem berkas maupun dukungan boot UEFI.

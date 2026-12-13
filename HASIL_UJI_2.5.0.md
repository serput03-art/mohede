# Uji lokal Mohede 2.5.0

Pengujian dilakukan di Windows x64 pada 12 Desember 2026. Untuk menjalankan perintah dari checkout sumber, gunakan Python 3.10+ dengan pustaka standar, Node.js, MinGW-w64 dengan C++23 dan NASM. Aplikasi mandiri yang sudah dikompilasi berjalan tanpa Python. Perintah `build` menggunakan kompiler C++ eksternal.

## Langkah pemeriksaan

```powershell
.\native_cli\build_cli.ps1
python mohede.py version
.\bin\mohede.exe versi --tanpa-python
node --check vscode-mohede\extension.js
node --check vscode-mohede\languageData.js
Push-Location vscode-mohede
npx --yes @vscode/vsce package
Pop-Location
python -m unittest discover -s tests -v
python peralatan/uji_lumbung.py
python mohede.py bench --cepat
```

Perintah penemuan tes menjalankan 189 tes dalam 619 detik dan berakhir dengan `OK`. Tes `python -m unittest tests.test_v250.TestMandiri.test_tumbukan -v` ditambahkan saat suite berlangsung dan lulus secara terpisah. Total 190 tes berbeda lulus.

| Bagian | Hasil yang diamati |
|---|---|
| Lumbung | Pertukaran data LMB1/LMB2 antara interpreter, VM dan kedua jalur build. Uji konflik transaksi, perubahan yang dibatalkan dan kerusakan CRC. Pembacaan nilai kecil pada berkas tepat 256 MiB berhasil. Tambahan satu byte ditolak oleh VM dan interpreter. |
| Web dan AI | GET, HEAD, jalur hilang, skema jawaban AI dan JSON dari layanan tiruan di 127.0.0.1 diperiksa di interpreter, VM dan aplikasi hasil build. Tidak ada permintaan ke penyedia AI publik dalam uji ini. |
| Asinkron | Dua tugas dengan jeda berbeda menghasilkan 16 lalu 49. Berkas HTML yang dibaca kembali secara asinkron identik di tiga jalur eksekusi. |
| Formulir | Empat kontrol Win32 dibuat pada jendela tersembunyi. Klik tombol dipicu melalui Win32. Contoh mengeluarkan `Yaahowu, Nia!` di konsol. |
| Fisika | Dua bola bertumbukan dan berbalik arah. Posisi dan kecepatan vertikal setelah 120 langkah sesuai integrasi Euler semi-implisit. |
| OpenGL | Pada AMD Radeon (TM) Graphics, aplikasi gravitasi dan tumbukan menyelesaikan 240 bingkai per aplikasi. Pemeriksaan buffer pertama menemukan 35.119 dan 7.236 piksel terang. Angka ini bergantung pada renderer dan bukan pengukuran FPS. |
| Ekstensi | Pemeriksaan sintaks, saran anggota dan diagnostik Node.js lulus. VSIX 2.5.0 memuat 19 berkas dan dikemas tanpa peringatan. |

## Uji kernel BIOS

```powershell
.\bin\mohede.exe kernel examples/17_kernel.mhd -o dist/sistem.img
node peralatan/uji_kernel.mjs .mohede_build/boot-v86 dist/sistem.img
```

Siapkan berkas emulator pada direktori argumen pertama, yaitu `package/build/libv86.mjs`, `package/build/v86.wasm`, `seabios.bin` dan `vgabios.bin`. Emulator merupakan alat pengujian terpisah. Skrip memakai disket virtual di memori. Uji memeriksa boot, perintah yang berasal dari kode Mohede, pergantian tugas, akses berkas, jumlah halaman bebas dan penghentian CPU virtual. Setelah 64 berkas dibuat, kernel menolak berkas ke-65. Isi berkas pertama dan terakhir tetap bisa dibaca. Menghapus satu berkas membebaskan satu halaman yang kemudian berhasil digunakan kembali.

## Pengukuran cepat

Satu putaran lokal saat pengujian lain berjalan. Nilai dalam detik tidak memasukkan waktu kompilasi. Angka absolut dan perbandingannya dapat berubah karena beban sistem.

| Pekerjaan yang sama | Python 3 | Interpreter Mohede | Native dinamis | Native bertipe |
|---|---:|---:|---:|---:|
| Loop 200.000 iterasi | 0,031 | 0,163 | — | — |
| Fibonacci 20 | 0,002 | 0,615 | — | — |
| LCG 25 juta iterasi | 4,255 | — | 1,300 | 0,106 |
| Fibonacci 33 | 0,617 | — | 0,578 | 0,006 |

Kompilasi yang diukur oleh benchmark memerlukan 9,4 detik untuk jalur dinamis dan 9,3 detik untuk jalur bertipe. Benchmark ini menggunakan transpiler yang dijalankan oleh `mohede.py`. Angka native di tabel tidak mewakili setiap program hasil `mohede.exe build`. Untuk membandingkan bahasa pada satu pekerjaan yang identik gunakan `python mohede.py bench --lintas --cepat`.

## Satu juta iterasi dengan beban kerja identik

Ketiga pengukuran untuk masing-masing dari sembilan implementasi menghasilkan **121894264**. Angka berikut adalah median waktu proses termasuk waktu mulai, sesudah satu pemanasan. Kompilasi tidak dihitung. Hasil lokal ini berlaku untuk [deret LCG](examples/14_lintas.mhd) dan tidak cukup untuk menentukan peringkat bahasa secara umum.

| Implementasi | Median (ms) |
|---|---:|
| Mohede mandiri, hasil `mohede.exe build --tanpa-python` | 85,496 |
| Mohede bertipe, hasil `python mohede.py build` | 21,828 |
| Mohede VM | 95,614 |
| Mohede interpreter | 1.463,794 |
| Python | 259,076 |
| C++ | 25,855 |
| Rust | 20,214 |
| Go | 22,928 |
| C# | 46,149 |

## Cakupan sistem

Uji instalasi Windows menyalin CLI ke direktori sementara dengan spasi dan karakter non-ASCII. Contoh transaksi, aplikasi asinkron, GUI tanpa layar dan tumbukan berhasil dijalankan dengan Python dikeluarkan dari PATH proses uji. CLI Linux x64 musl dan macOS Apple Silicon dikompilasi silang dengan Zig 0.15.2. Keduanya perlu pengujian di mesin tujuan. Antarmuka Win32, renderer OpenGL dan akses penyedia AI lewat WinHTTP khusus Windows. Lihat [batas dukungan](README.md#batas-dukungan) serta status kernel, basis data dan compiler sebelum penggunaan di produksi.

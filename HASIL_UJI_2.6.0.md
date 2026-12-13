# Laporan Mohede 2.6.0

Pengukuran lokal di Windows x64 pada 12 Desember 2026. Compiler mandiri memakai C++23 dengan MinGW-w64. Mode skalar menerapkan `-O3 -flto -fwrapv -fno-exceptions -fno-rtti` untuk program yang dapat dibuktikan menggunakan operasi dan tipe yang didukung. Pemilihan dilakukan berdasarkan AST, tanpa menguji nama berkas atau hasil deret.

## Pengukuran lintas bahasa

Jalankan `python mohede.py bench --lintas`. Semua implementasi menghitung [deret yang sama](examples/14_lintas.mhd) satu juta kali dengan nilai awal 1. Setiap implementasi memperoleh satu pemanasan. Tabel menunjukkan median sembilan peluncuran proses, termasuk waktu mulai dan pencetakan, tanpa waktu kompilasi. Seluruh 81 hasil sama dengan 121894264.

| Implementasi | Median (ms) |
|---|---:|
| Mohede mandiri | 17,268 |
| Mohede bertipe melalui transpiler Python | 16,753 |
| Mohede VM | 88,513 |
| Mohede interpreter | 1.236,326 |
| Python | 198,215 |
| C++ | 21,305 |
| Rust | 18,025 |
| Go | 22,012 |
| C# | 43,019 |

Selisih kecil pada pengukuran proses singkat peka terhadap penjadwalan dan beban mesin. Uji ini menunjukkan hasil yang sebanding pada satu pekerjaan bilangan bulat. Ia tidak mengukur kinerja program jaringan, antarmuka pengguna, alokasi, waktu build, atau beban kerja umum. Jalur interpreter masih tertinggal dari Python.

## Verifikasi

- `python -m unittest discover -s tests -v` menyelesaikan 193 tes dengan status OK. Setelah penambahan tes pemulihan dan keluaran animasi, kelompok delapan tes `python -m unittest tests.test_v260 tests.test_v250.TestMandiri.test_aplikasi tests.test_layanan250 -v` juga lulus. Total 195 tes berbeda. Perubahan akhir untuk penulisan baris Windows diperiksa dalam kelompok kedua.
- `python mohede.py version` dan `bin/mohede.exe versi` melaporkan 2.6.0. `python mohede.py bench --cepat` selesai. Pemeriksaan Node untuk extension.js dan languageData.js berhasil. Paket VSIX dibangun tanpa peringatan.
- `python peralatan/uji_lumbung.py` membuat snapshot berindeks dan membaca nilai kecil di bagian akhir. Berkas tepat 2.147.483.648 byte diterima oleh VM dan interpreter. Tambahan satu byte ditolak oleh keduanya. Pengujian ini tidak mengukur penulisan ulang transaksi 2 GiB. Tes pemulihan menolak snapshot terpotong dan menjaga berkas asal.
- Penampil Vulkan Windows pada AMD Radeon (TM) Graphics merender 180 bingkai 640 × 360. Pose 0 memiliki 15.257 piksel terang dan pose 22 memiliki 9.554. Kedua gambar diperiksa secara visual. Data animasi dari VM, aplikasi hasil compiler mandiri dan interpreter identik per byte.
- CLI Linux x64 musl dikompilasi silang memakai Zig 0.15.2 dan dijalankan di VM VirtualBox dengan kernel Linux Alpine x86_64 dan initramfs minimal. Contoh 14, 15, 16, 20, 21 dan 22 lulus. Pengujian jendela serta fisika Linux menggunakan `MOHEDE_HEADLESS=1`. Compiler Linux, GUI native Linux dan pemasangan ke profil pengguna Linux belum diuji.
- CLI macOS Apple Silicon dikompilasi silang. Pengujian langsung memerlukan mesin macOS. Workflow portabel mencakup macOS tetapi belum dipicu pada layanan eksternal.
- Ehomo OS berada di proyek terpisah `D:\ehomo_os`. Sistem ini memiliki evaluator Mohede kecil tersendiri. Program CLI Windows, Linux dan macOS tidak bisa dijalankan sebagai biner di Ehomo.

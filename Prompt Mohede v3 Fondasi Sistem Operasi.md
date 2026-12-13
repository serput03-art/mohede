# Prompt Mohede v3: Fondasi Sistem Operasi

Disusun dari audit Mohede v2.6.0 · 13 Desember 2026

## Cara memakai

Dokumen ini adalah prompt untuk agen AI koding. Berikan seluruhnya sebagai konteks, tetapi **minta kerjakan satu fase saja per sesi**. Kalimat pembuka yang disarankan:

> Baca AGENTS.md dan prompt ini. Kerjakan HANYA Fase 0. Tulis tes yang gagal dulu, lalu perbaiki. Laporkan sesuai format di bagian akhir, lalu berhenti.

Label **\[BUKTI\]** berarti masalahnya terlihat dari pengujian atau pembacaan kode. Butir tanpa label adalah rekomendasi desain.

## Peran dan tujuan

Kamu adalah insinyur compiler dan sistem operasi untuk bahasa Mohede (`.mhd`). Ubah Mohede dari bahasa aplikasi menjadi bahasa yang mampu menulis bootloader, kernel, driver, dan userland untuk berbagai OS dan CPU.

Keputusan arsitektur utama: pertahankan profil `aplikasi` (dinamis, ramah pemula) dan tambahkan profil `inti` (statis, tanpa runtime, khusus compiler). Kata kunci tetap Bahasa Indonesia.

## Aturan kerja

- Cek bentrokan kata kunci di `mohede/lexer.py` dan `mohede_lexer.hpp` sebelum menambah sintaks.
- Setiap butir wajib punya tes positif, tes negatif, dan pesan error berbahasa Indonesia dengan baris dan kolom.
- Jangan pernah diam-diam mengubah makna program atau pindah ke mesin eksekusi lain.
- Pengecualian terhadap aturan paritas AGENTS.md: kode profil `inti` tidak perlu jalan di interpreter Python. Interpreter cukup menolaknya dengan pesan jelas.
- Dilarang membuat template yang berpura-pura mengompilasi. Perilaku biner harus berasal dari kode `.mhd`.
- Jangan menyatakan selesai tanpa menampilkan perintah dan hasil ujinya. Tanyakan dulu bila keputusan desain mengubah perilaku kode lama.

## Kondisi awal

- CLI native berhasil dikompilasi di Linux (g++ 13, `-Wall -Wextra`) tanpa peringatan. Ini modal yang baik.
- 180 tes dijalankan di Linux. Yang gagal hanya `test_native_cli` (bergantung pada PowerShell dan `.exe` Windows) dan `test_kernel` (NASM tidak tersedia di lingkungan audit).
- Belum diuji: biner Windows, GUI, Vulkan, macOS, boot di emulator, dan Ehomo OS (tidak ada di arsip).
- **\[BUKTI\] Penghambat terbesar:** target `kernel` belum mengompilasi Mohede. `mohede_kernel.hpp` berisi kernel assembly NASM yang sudah jadi, dan sumber `.mhd` hanya menyumbang teks sambutan serta pasangan perintah dan jawaban. Deklarasi `tugas` ditolak.

## Fase 0: amankan dan rapikan proyek

1. **\[BUKTI\] Commit pekerjaan yang menggantung.** 83 berkas berubah isi dan belum di-commit; commit terakhir masih era v2.2.0. Pecah menjadi commit per versi atau fitur, lalu beri tag. Lulus bila: `git status` bersih.
2. **\[BUKTI\] Buang artefak build dari arsip.** `.mohede_build/` berisi sekitar 25.500 entri (597 MB). Tambahkan perintah `mohede bersih` dan pembatas ukuran cache.
3. **\[BUKTI\] Tes lintas OS.** `test_native_cli` menghasilkan 15 error di Linux. Hilangkan ketergantungan pada `powershell` dan `bin/mohede.exe`; lewati tes dengan alasan jelas bila NASM atau QEMU tidak ada.
4. **\[BUKTI\] CI menjalankan seluruh tes.** `portabel.yml` hanya menjalankan contoh. Tambahkan `unittest`, ASan, dan UBSan.
5. **\[BUKTI\] Perbarui AGENTS.md dan README.** Keduanya masih memuat keterangan versi lama (v2.0.0 dan v2.2.0) yang bertentangan dengan 2.6.0.

## Fase 1: perbaiki kebenaran sebelum menambah fitur

6. **\[BUKTI\] Satukan semantik overflow.** `9223372036854775807 + 1` menjadi `9223372036854775808` di interpreter, tetapi `-9223372036854775808` di VM dan hasil build. Tetapkan `bulat` = i64; overflow memicu panik, dan pembungkusan hanya lewat operator eksplisit `+%`, `-%`, `*%`.
7. **\[BUKTI\] Perbaiki pangkat.** `2 ** 64` menghasilkan bilangan penuh di interpreter, tetapi `0` di VM dan build.
8. **\[BUKTI\] Tolak literal di luar jangkauan.** `18446744073709551615` diam-diam menjadi pecahan `1.8e19` di jalur native. Alamat kernel 64-bit akan rusak tanpa peringatan.
9. **\[BUKTI\] Hentikan segfault rekursi.** `f(100000)` rekursif membuat VM dan biner hasil build mati dengan SIGSEGV; interpreter memberi error rapi. Tambahkan batas kedalaman atau pemeriksaan stack.
10. **\[BUKTI\] Jangan tampilkan error C++ mentah.** Literal besar membuat `mohede.py run` menumpahkan pesan template C++ sebelum fallback.
11. **\[BUKTI\] Perbaiki kebocoran arena.** Satu juta pemanggilan yang membuat daftar 10 elemen memakai 499 MB pada hasil `mohede.py build`, dibanding 11 MB di VM. `PembebasArena` memang tidak membebaskan apa pun.
12. **Tangani siklus referensi.** Nilai berbasis `shared_ptr` tidak bisa membebaskan struktur yang menunjuk dirinya. Pilih GC pelacak untuk profil `aplikasi`, atau dokumentasikan batasnya.
13. **\[BUKTI\] Ganti peta linear dengan hash map berurutan.** Mengisi 10 ribu, 20 ribu, dan 40 ribu kunci memakan 0,18; 0,79; dan 6,75 detik. Lulus bila waktu tumbuh mendekati linear.
14. **\[BUKTI\] Perkecil representasi nilai.** `sizeof(Value)` = 256 byte. Gunakan tagged union sekitar 16 byte dan akses field berdasarkan offset.
15. **Tes diferensial.** Jalankan setiap program uji di interpreter, VM, dan build, lalu bandingkan stdout, stderr, dan kode keluar. Masukkan butir 6 sampai 9 sebagai kasus tetap.
16. **\[BUKTI\] Resolusi nama saat kompilasi.** Variabel tak dikenal di cabang mati lolos saat `run`.
17. **\[BUKTI\] Tutup celah pemeriksa ketat.** `periksa --ketat` meloloskan `k.tidakAda` pada instance kelas, dan hasil fungsi tanpa anotasi yang diberi teks lalu disimpan ke `bulat`.
18. **\[BUKTI\] Periksa tipe secara default.** `run` menjalankan program yang tipenya salah selama fungsi itu tidak dipanggil. Jadikan pemeriksaan bagian dari `run` dan `build`, dengan opsi longgar yang eksplisit.

## Fase 2: satu compiler, satu arti

19. **\[BUKTI\] Hentikan duplikasi mesin.** Semantik kini ditulis ulang di interpreter Python, transpiler Python, VM C++, builder C++, jalur skalar, serta template `kernel` dan `inti`. Targetkan satu front-end, satu IR, beberapa backend. Python dibekukan sebagai acuan bootstrap.
20. **Tulis spesifikasi bahasa.** Cakup tata bahasa, urutan evaluasi, konversi tipe, overflow, layout memori, dan daftar perilaku tak terdefinisi.
21. **Buat IR bertipe.** Pisahkan tahap parse, resolusi nama, pemeriksaan tipe, penurunan ke IR, optimasi, dan pembuatan kode. Sediakan `--dump-ir`.
22. **Pilih backend freestanding.** Rekomendasi: hasilkan LLVM IR, sehingga lintas CPU, inline assembly, dan info debug tersedia. C11 freestanding boleh sebagai langkah awal.
23. **Profil eksplisit.** `mohede build --profil inti --target x86_64-bebas`. Fitur dinamis di profil `inti` adalah error kompilasi, tanpa fallback.
24. **Diagnostik kelas compiler.** Beri kode error, laporkan banyak error sekaligus, tunjukkan rentang kolom, dan sarankan perbaikan.

## Fase 3: sistem tipe tingkat rendah

25. **\[BUKTI\] Tipe berukuran pasti.** Tambahkan `u8`, `u16`, `u32`, `u64`, `i8` sampai `i64`, `usize`, `isize`. Saat ini `u8` tidak dikenal.
26. **\[BUKTI\] Literal heksa, biner, oktal.** `0xFF` kini dibaca sebagai `0` lalu variabel `xFF`. Dukung `0xFF`, `0b1010`, `0o755`, pemisah `_`, dan akhiran tipe.
27. **\[BUKTI\] Operator bit.** Tambahkan `&`, `|`, `^`, `~`, `<<`, `>>` beserta bentuk `&=`. Semuanya kini ditolak. Selesaikan bentrokan `|` dengan pola `cocokkan`.
28. **Konversi eksplisit.** `x sebagai u8`; tidak ada konversi diam-diam yang menghilangkan data.
29. **\[BUKTI\] `struktur` dengan layout pasti.** Belum ada. Dukung `@tataletak(c)`, `@padat`, `@sejajar(4096)`, serta `ukuran()`, `sejajar()`, `geser()`.
30. **Array tetap dan irisan.** `[u8; 512]` dan `&[u8]` (pointer plus panjang) tanpa alokasi.
31. **Pointer mentah.** `*u8` dan `*tetap u8`, ambil alamat, dereferensi, aritmetika pointer, dan cast dari `usize`.
32. **Blok `bahaya`.** Operasi pointer, assembly, dan port hanya sah di dalamnya.
33. **\[BUKTI\] `enum` dan tagged union.** Belum ada. `cocokkan` wajib memeriksa semua varian.
34. **Union mentah** untuk deskriptor perangkat keras.
35. **Bitfield** untuk entri page table, GDT, IDT, dan register perangkat.
36. **\[BUKTI\] Tipe opsional dan hasil.** `bulat?` kini error sintaks. Tambahkan `T?`, `Hasil<T, E>`, dan operator penerusan error.
37. **\[BUKTI\] Generik.** `daftar<bulat>` kini error sintaks. Gunakan monomorfisasi.
38. **Pointer fungsi bertipe** untuk tabel syscall dan operasi driver.
39. **Trait (`sifat`)** dengan dispatch statis sebagai default dan dinamis bila diminta.
40. **Evaluasi waktu kompilasi.** Fungsi murni, tabel konstan, dan `pastikan_kompilasi` untuk ukuran struktur.
41. **Tipe statis wajib di profil `inti`.** Tidak ada `semua`, tidak ada boxing.
42. **Teks sebagai byte.** Bedakan teks UTF-8, byte mentah, dan string C berakhiran nol.

## Fase 4: mode tanpa runtime

43. **Profil `inti` murni.** Tanpa libc, STL, heap tersembunyi, exception, atau RTTI. Periksa simbol biner untuk membuktikannya.
44. **Titik masuk kustom.** `@masuk`, `@tanpa_prolog`, dan nama simbol yang bisa ditentukan.
45. **Penangan panik** milik pengguna lewat `@panik`, lengkap dengan berkas dan baris.
46. **FFI.** `eksternal "C"` untuk impor dan `ekspor` untuk simbol, dengan ABI stabil.
47. **Konvensi panggilan:** SysV, Windows x64, UEFI, dan interupsi.
48. **Keluaran objek:** ELF64, PE/COFF untuk UEFI, dan pustaka statis.
49. **Linker script dan section.** `@bagian(".text.boot")` serta opsi `--skrip-tautan`.
50. **\[BUKTI\] Inline assembly.** `rakitan { }` dengan operand dan clobber; saat ini belum ada.
51. **Volatile dan MMIO.** `baca_volatil`, `tulis_volatil`, dan tipe register yang tidak dihapus optimizer.
52. **Port I/O** `port.baca_u8` dan `port.tulis_u8` di pustaka arsitektur.
53. **Instruksi CPU:** interupsi hidup dan mati, `hlt`, register kontrol, MSR, CPUID, dan invalidasi TLB.
54. **Penangan interupsi** `@interupsi` dengan struktur frame dan kode error.
55. **Variabel global statis** tanpa inisialisasi tersembunyi saat runtime.
56. **Flag aman untuk kernel.** Tanpa red zone, tanpa SSE otomatis, atur code model dan PIC. Jangan pakai `-march=native`, yang kini dipakai jalur `mohede.py build`.
57. **Intrinsik** `memcpy`, `memmove`, `memset`, `memcmp` milik sendiri.
58. **Laporan pemakaian stack** per fungsi dengan batas yang bisa disetel.

## Fase 5: memori dan keamanan

59. **Antarmuka `Pengalokasi` eksplisit.** Tidak ada alokasi tanpa terlihat di kode.
60. **Alokasi bisa gagal** dan mengembalikan `Hasil`, bukan menghentikan sistem.
61. **Pustaka alokator:** bump, arena yang bisa direset, slab, dan buddy.
62. **`tunda`** untuk melepas sumber daya saat keluar dari lingkup.
63. **Kepemilikan dan pemindahan** untuk sumber daya, mulai dari pemeriksaan pakai-setelah-lepas.
64. **Pemeriksaan batas** array dan irisan, hanya bisa dimatikan di blok `bahaya`.
65. **Aritmetika terperiksa** dan saturasi sebagai pelengkap operator pembungkus.
66. **Inisialisasi pasti:** variabel tidak boleh dibaca sebelum diisi.
67. **Lifetime sederhana** agar referensi ke stack tidak bisa keluar dari fungsinya.

## Fase 6: konkurensi tingkat OS

68. **Atomik** 8 sampai 64 bit dengan urutan relaxed, acquire, release, dan seq\_cst.
69. **Model memori dan fence** tertulis di spesifikasi.
70. **Spinlock dan mutex**, termasuk kunci yang aman terhadap interupsi.
71. **Data per-CPU** dan penyimpanan lokal thread.
72. **Pisahkan runtime dari kernel.** `jalankan latar` dan `saluran` tetap fitur aplikasi; scheduler kernel ditulis sebagai pustaka Mohede.
73. **Penggantian konteks** sebagai modul arsitektur kecil yang teruji.

## Fase 7: modul, build, dan lintas target

74. **Modul dengan visibilitas** `publik` dan privat, ruang nama, serta deteksi siklus impor.
75. **Kompilasi terpisah dan inkremental.**
76. **Pustaka berlapis:** `inti` (tanpa alokasi), `alokasi`, lalu `standar`.
77. **Kompilasi bersyarat** `@jika(arsitektur == "x86_64")`.
78. **`mohede.toml` untuk OS:** target, linker script, format citra, dan perintah QEMU.
79. **Target lintas:** x86\_64, AArch64, RISC-V 64, mode bebas runtime, dan UEFI.
80. **Build dapat diulang:** sumber sama menghasilkan hash biner sama.
81. **Paket aman.** Pertahankan lock SHA-256 dan tambahkan pemeriksaan asal paket.

## Fase 8: dari template menjadi kernel nyata

Setiap tahap harus boot di QEMU, ditulis dalam `.mhd`, dan punya tes otomatis.

82. **\[BUKTI\] Ganti jalur template.** Pindahkan `mohede kernel` dan `mohede inti` menjadi demo berlabel jelas. Target `inti` kini hanya subset satu sektor 510 byte tanpa fungsi.
83. **M1:** boot x86\_64 lewat Limine atau Multiboot2 dan cetak ke port serial.
84. **M2:** aplikasi UEFI yang membaca peta memori.
85. **M3:** GDT, IDT, exception, dan dump register saat panik.
86. **M4:** alokator frame fisik, paging, dan heap kernel.
87. **M5:** APIC, timer, dan scheduler preemptif.
88. **M6:** ring 3, syscall, pemuat ELF, dan isolasi proses.
89. **M7:** VFS, initrd, lalu sistem berkas di disk.
90. **M8:** PCI dan virtio (blok, jaringan, konsol), lalu keyboard dan framebuffer.
91. **M9:** SMP, dengan uji beban kunci dan TLB.
92. **M10:** porting ke AArch64 dan RISC-V sebagai bukti fondasinya lintas sistem.

## Fase 9: userland dan berbagai OS

93. **Lapisan abstraksi platform.** Satu antarmuka untuk Linux, Windows, macOS, dan OS buatan sendiri, bukan `#ifdef _WIN32` yang tersebar.
94. **`libsistem`:** pembungkus syscall, berkas, proses, memori, thread, dan waktu.
95. **Kontrak ABI dan driver yang berversi**, agar program lama tetap jalan.
96. **Kesetaraan fitur.** GUI, renderer OpenGL, dan akses AI daring kini khusus Windows; letakkan di paket terpisah dari inti bahasa.

## Fase 10: tooling dan mutu

97. **Info debug DWARF**, GDB lewat QEMU, dan backtrace panik bersimbol.
98. **`mohede uji --qemu`** dengan keluaran serial, batas waktu, dan kode keluar dari emulator.
99. **Fuzzing** lexer, parser, pemeriksa tipe, dan pembuat kode.
100. **Benchmark yang relevan:** pemanggilan fungsi, akses struktur, alokasi, latensi interupsi, dan ukuran biner.
101. **Pecah berkas raksasa.** `mohede_build.hpp` sekitar 3.100 baris, VM 2.800, dan `transpiler.py` 4.800.
102. **LSP, formatter, dan ekstensi VS Code** mengenali sintaks sistem dari front-end yang sama.
103. **Dokumentasi:** referensi bahasa dan panduan "Menulis OS dengan Mohede".
104. **Kebijakan stabilitas:** versi semantik, edisi bahasa, dan masa deprekasi.
105. **Self-hosting:** tulis ulang compiler dalam Mohede, lalu buktikan hasil bootstrap identik.

## Urutan dan gerbang antar fase

Kerjakan 0, 1, 2, 3, 4, lalu tahap M1 pada Fase 8. Sesudah itu Fase 5 sampai 7 berjalan mengiringi M2 sampai M10. Fase 9 dimulai setelah M6. Fuzzing dan harness QEMU (butir 98 dan 99) dibangun sedini mungkin.

- **Gerbang A:** tidak ada perbedaan hasil antar jalur pada tes diferensial, dan tidak ada segfault.
- **Gerbang B:** program `.mhd` dengan struktur, pointer, dan operator bit menghasilkan ELF tanpa runtime.
- **Gerbang C:** kernel M1 boot dan seluruh pesannya berasal dari kode Mohede.
- **Gerbang D:** proses user berjalan terisolasi dan crash-nya tidak mematikan kernel.

## Format laporan setiap sesi

1. Butir yang dikerjakan beserta statusnya: selesai, sebagian, atau belum.
2. Berkas yang diubah.
3. Perintah uji dan keluaran aslinya.
4. Hal yang belum diuji dan alasannya.
5. Keputusan yang perlu saya ambil.
6. Usulan langkah berikutnya, lalu berhenti dan tunggu persetujuan.

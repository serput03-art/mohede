# Matriks uji · 17 Desember 2026

PASS hanya berlaku untuk lingkup yang tertulis di baris tersebut. Node menjalankan modul aturan dari HTML terkompilasi. WebGL menjalankan salinan HTML yang diberi pengemudi uji setelah kode produksi. Pengemudi mengirim peristiwa tombol ke jendela, memeriksa keadaan, dan menggunakan loop Pentas3D. Foto memakai jam deterministik terpisah. Edge desktop membuka berkas Windows asli lewat peluncur. Bukti lokal ada di [Build/Bukti](../Build/Bukti/).

| ID | Mode/build | Kondisi awal | Langkah | Ekspektasi | Hasil | Bukti |
|---|---|---|---|---|---|---|
| T01a | Node + Chrome + Edge | Pasar Sore | Lompat, lari ke warung, putar kamera dengan mouse di Edge | Mendarat, mendekati loket, pandangan bergerak | PASS | A01, bawah-720-run.txt, uji desktop |
| T01b | Manual | Sisi toko | Susuri dinding sambil memutar kamera | Tidak menembus atau bergetar | NOT RUN | Belum ada penilaian manual menyeluruh |
| T02 | Node | Van di pasar | Naik, maju, belok, rem, mundur, berhenti, turun 3 kali | Urutan mode, arah kecepatan dan kontrol benar | PASS | A02 |
| T03 | Node + Chrome | Di samping van dan saat melaju | Tekan E dua kali, tekan saat bergerak | Hanya satu transisi, kecepatan mengunci keluar | PASS | A02, dua perjalanan WebGL |
| T04 | Node | Van, penghalang uji | Blokir sisi kanan, tambah kiri, lalu kedua ujung | Pilih kiri, belakang, lalu tolak dengan alasan | PASS | A03, volume uji terisolasi |
| T05 | WebGL 720p | Surut, mulai baru | Ambil, naik van, lurus, turun dan naik di kolom, serahkan di loket | Tepat satu completion, jalur kolom | PASS | A04, A09, [log bawah](../Build/Bukti/bawah-720-run.txt), [turun](../Build/Bukti/bawah-720-turun.png), [serah](../Build/Bukti/bawah-720-selesai.png) |
| T06 | WebGL 720p dan 1080p | Mulai ulang saat pasang | Coba masuk, mundur di portal, lewati empat simpang, turun dan serahkan | Portal menolak, rute pasar sah, selesai satu kali | PASS | A05, [portal](../Build/Bukti/atas-720-portal.png), [720p](../Build/Bukti/atas-720-run.txt), [1080p](../Build/Bukti/atas-1080-run.txt) |
| T07 | Node | Di tengah ramp dan mengangkangi ambang | Naik → Pasang, setir menuju kedua ujung. Jalan kaki saat tutup, tunggu Turun berakhir | Jalan keluar bebas, masuk tertahan sampai surut | PASS | A06, A09 |
| T08 | Node + WebGL | Tanpa paket di gudang, kemudian misi baru | E sebelum ambil, dua E saat ambil dan selesai | Pesan yang tepat, satu paket dan satu kejadian bunyi selesai | PASS | A04, A05, A07 |
| T09a | Node | Paket di van berhenti | Tahan R, kemudian diam di air tinggi 10 detik | Van yang sama kembali ke jalan kering, paket tetap ada | PASS | A07 |
| T09b | Kendaraan terguling | Roda terbalik | Pulihkan | Kembali tegak | NOT RUN | Prototipe kinematik tidak bisa terguling |
| T10 | Edge + WebGL + Node | Mode bermain dan transisi | Esc, tombol Ⅱ, ulang surut dan pasang di Edge. Pilih resolusi dalam uji Chrome. Jeda dan lanjut saat keluar dalam A07 | Reset pemain, menu hilang, ukuran kanvas cocok, waktu jeda beku | PASS | Uji desktop, A07, dimensi kanvas di log |
| T11a | Windows x64 | Hasil Bangun.ps1 | Buka EXE, periksa HUD, gerakkan mouse, tunggu Naik, jeda, ulang | Jendela Edge memuat adegan dari berkas lokal dan HUD merespons | PASS | Observasi langsung. Edge menandai audio aktif setelah input |
| T11b | Paket Windows manual | Jaringan diputus, keluaran audio diperiksa | Mainkan sendiri dari awal sampai akhir | Satu misi penuh dan audio terdengar | NOT RUN | Tidak mengubah jaringan perangkat. Perjalanan otomatis memakai berkas lokal dengan CSP, tanpa verifikasi dengar |
| T12a | Node + WebGL | Empat tepi, jalan sempit dan tikungan | Coba lewati setiap pagar dengan kurir dan mobil, susuri pasar dan trotoar | Tetap di kawasan, kedua jalur dapat dituntaskan | PASS | A01, A04–A06, A08, dua log WebGL |
| T12b | Manual | Sudut bangunan dan tepi laut | Uji seluruh sudut, trotoar dan batas pada malam hari | Tidak ada kebuntuan di luar lintasan uji | NOT RUN | Belum ada penyisiran manual lengkap |
| T13 | UE5 | Editor dan paket | Ulangi T01–T12 dengan Third Person dan Chaos | Hasil sesuai rancangan | NOT RUN | Editor dan template tidak ditemukan |
| T14 | Node + Edge | Ketukan cepat di Windows, kehilangan fokus | W cepat, Shift+W, Spasi, jeda, lanjutkan, E | Kurir bergerak, tombol tidak tersangkut, menu melepas fokus | PASS | [Uji masukan](../Build/Bukti/masukan.txt), pengamatan langsung di Edge untuk gerak, jeda dan E |
| T15 | Node | Peristiwa penunjuk tiruan dan API kamera simulasi | Seret, lepas, batalkan, gulir, C tanpa dukungan lalu dengan kunci, P | Kamera merespons, jalur seret tetap tersedia, kunci dilepas saat jeda | PASS | [Uji masukan](../Build/Bukti/masukan.txt) |
| T16 | Node | Stik simulasi | Sumbu kecil, tuas kanan dan kiri, tahan Y, RT, putus | Zona mati, kamera, satu transisi, maju, jeda | PASS | [Uji masukan](../Build/Bukti/masukan.txt) |
| T17 | Windows | Stik fisik dan kamera bebas peramban | Periksa perangkat dan penguncian kursor secara langsung | Gerak dan kamera tanpa seret | NOT RUN | Stik fisik belum diuji. Uji mouse langsung mencakup seret |

## Reproduksi dan perbaikan

Lihat [README](../README.md) untuk perintah. Untuk mengambil ulang gambar, tambahkan nama tahap setelah resolusi, misalnya `node KotaPasang/Uji/perjalanan.cjs bawah 720 turun`. Tahap bawah yang tersedia mencakup awal, pintu, mobil, ramp, kolom, turun, gudang dan selesai. Untuk palang tertutup gunakan atas 720 portal. Pengujian menghasilkan berkas di Temp. Bukti rilis disalin terpisah.

Kejadian awal yang sudah ditangani meliputi peti menghalangi pendekatan van, genangan dangkal menolak turun, palang menghilang terlalu awal, dan kamera keluar mengarah ke lokasi naik sebelumnya. Masukan Esc dari desktop juga diuji ulang setelah menambahkan pemetaan berdasarkan nama tombol. Pemeriksaan keadaan otomatis tidak mengukur kenyamanan mengemudi atau kualitas audio.

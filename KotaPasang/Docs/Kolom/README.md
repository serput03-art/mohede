# Kolom Jembatan · pemeriksaan jalur bawah

Kajian ini memakai Build 3D Game Rooms untuk memeriksa jalan yang sudah ada di Kota Pasang. Van menghadap Gudang Sembilan dari simpang Pasar Sore. Di titik [pendekatan saat surut](../../Build/Bukti/bawah-720-ramp.png) kamera berada di X 0, Y 3,70 dan Z 34,18 m, mengarah ke van di Z 27,10 m. Sudut pandang vertikal terukur 62,02°. Semua angka memakai sumbu Pentas3D, dengan Y vertikal dan Z positif menuju pasar.

## Keterbacaan dari posisi pemain

| [Surut di simpang](../../Build/Bukti/bawah-720-ramp.png) | [Pasang di palang](../../Build/Bukti/atas-720-portal.png) |
|---|---|
| ![Portal terbuka dan rambu ke gudang](../../Build/Bukti/bawah-720-ramp.png) | ![Portal tertutup dan radar mengarah ke Jalan Pasar](../../Build/Bukti/atas-720-portal.png) |
| Papan menyebut kedua rute dan lampu menandai tepi jalan. | Van menutupi bagian tengah palang dan papan paling kanan terpotong. Pesan layar, panah kuning dan rute radar masih terbaca. |

Kedua gambar berasal dari gim yang berjalan pada posisi berbeda. Untuk membandingkan resolusi dengan posisi tetap, lihat [pengukuran kinerja](../PERFORMANCE.md). Saat [turun di kolong](../../Build/Bukti/bawah-720-turun.png), pintu kuning dan angka 9 tetap terlihat di antara kolom. Dalam perjalanan simulasi, kurir turun di X 1,65 dan Z −7,49 m, naik lagi, dan melanjutkan pengiriman.

## Dimensi dari geometri lokal

- [Denah jalan](plans/jalan.svg) dan [langit-langit](plans/langit.svg) menempatkan pasar di kiri dan gudang di kanan. [Tampak samping](plans/sisi.svg) menunjukkan kemiringan ramp dan balok. [Tampak portal](plans/portal.svg) dilihat dari selatan.
- Jarak kedua portal 56 m. Dua ramp sepanjang 15 m secara horizontal mengapit bagian datar sepanjang 26 m yang berada 1,25 m di bawah jalan. Pelat jembatan berada 6 m di atas bagian datar. Di bawah lampu, tinggi bebas terendah pada bagian datar sekitar 5,24 m.
- Tiap pasangan pilar berjarak 12,8 m dari sumbu ke sumbu. Lebar bebas di antara lis pilar 11,55 m. Van menggunakan ruang perencanaan selebar 2,2 m. Palang saat pasang mencegah masuk. Orang atau kendaraan yang sudah berada di dalam tetap bisa keluar lewat kedua ujung.
- Di kedua ujung, jalan terbuka dan memiliki palang. Tidak ada pintu pada dinding yang memerlukan pemotongan geometri. Lampu di bawah jembatan simetris. Papan arah mengikuti letak Jalan Pasar di timur.

## Reproduksi

Jalankan setelah membangun versi Windows. Tunggu setiap proses selesai sebelum memakai profil Chrome yang sama lagi.

```powershell
node KotaPasang/Uji/perjalanan.cjs bawah 720 ramp
node KotaPasang/Uji/kolom.cjs
```

Skrip mengambil vertex dari salinan adegan Pentas3D, menerapkan matriks dunia tiap instans dan memproyeksikan siluet primitif konveks. Skrip memisahkan objek berdasarkan tinggi pusat, mengabaikan lapisan transparan dan memotong bidang di luar koridor. Gambar membantu membaca jarak serta susunan konstruksi. Aturan gerak tetap diuji melalui [matriks permainan](../TESTS.md).

## Batas peninjauan

Validasi formal Function untuk produksi ruang baru masih tertahan. Jalan ini tidak mempunyai potongan dinding atau paket tekstur terpisah. Belum ada usulan aset Meshy, verifikasi harga, anggaran kredit atau persetujuan manusia. Berkas JSON mempertahankan status tersebut. Tidak ada pemesanan aset, komposisi Blender, ekspor ruang atau publikasi. Hasil pengujian gim Mohede tercatat terpisah.

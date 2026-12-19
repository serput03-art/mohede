# Kota Pasang · Paket Terakhir

Prototipe pembanding 3D pemain tunggal untuk Windows, ditulis dalam **Mohede 3.2.0**. Satu kawasan pesisir Teluk Ranu, satu pengiriman, dua rute dan satu van. Hasil build memakai Pentas3D dan WebGL 2. Target produksi tetap Unreal Engine 5. Editor, proyek dan template UE tidak tersedia pada mesin saat audit.

## Mainkan

Buka [Build/Windows/KotaPasang.html](Build/Windows/KotaPasang.html) di Edge atau Chrome. Berkas HTML berisi logika, runtime dan seluruh aset adegan. Tidak memerlukan server, internet atau Python saat bermain. Alternatif untuk Windows x64 adalah mengekstrak seluruh [KotaPasang-Windows.zip](Build/KotaPasang-Windows.zip) dan membuka `KotaPasang.exe`. Peluncur .NET Framework 4 memakai peramban yang sudah terpasang.

Dekati loket bercahaya biru di Warung Penjaga Ombak. Tekan **E** sekali, lalu ambil van jingga di kanan atau lanjut jalan kaki. Saat surut, lurus melalui Kolom Jembatan. Saat pasang, belok kanan sebelum palang, lalu kiri dua kali mengikuti Jalan Pasar. Jika terlanjur berhenti di palang, mundur ke tengah simpang sebelum berputar. Turun di depan Gudang Sembilan dan serahkan paket di pintu kuning. Setelah itu kota tetap terbuka. Progres berakhir ketika sesi ditutup atau diulang.

| Tombol | Fungsi |
|---|---|
| W A S D | Jalan relatif terhadap kamera. Di mobil, W maju, S rem lalu mundur, A/D setir. |
| Shift / Spasi | Lari / lompat. Di mobil, Spasi untuk rem tangan. |
| ↑ ↓ / ← → | Maju atau mundur / putar kamera saat berjalan, setir saat berkendara. |
| Seret mouse / roda | Putar kamera / atur jarak. Saat mengemudi kamera kembali mengikuti arah van. |
| C | Alihkan kamera bebas. Jika peramban menolak penguncian penunjuk, gunakan seret mouse. |
| H | Klakson van. |
| E / F | Ambil, masuk, turun saat berhenti, atau serahkan sesuai petunjuk. |
| Tahan R 1,5 detik | Saat mobil berhenti, pulihkan mobil ke titik kering tanpa membuang paket. |
| Esc / P / tombol Ⅱ | Jeda, lanjut, kontrol layar, volume, sensitivitas, 720p/1080p, atau ulang dari surut/pasang. |

Saat jendela kehilangan fokus, gim melepas tombol dan menjeda permainan. Klik **Lanjutkan** atau gunakan tombol arah setelah kembali ke jendela. Jeda manual tetap menunggu perintah lanjut. Di menu **Esc**, centang **Kontrol layar** untuk menampilkan tuas dan tombol sebagai pengganti radar.

Stik standar memakai tuas kiri untuk berjalan atau menyetir, tuas kanan untuk melihat, LB untuk lari, Y untuk aksi, A untuk lompat atau rem tangan, RT/LT untuk gas dan rem atau mundur, tahan B untuk pemulihan dan Start untuk jeda. Dukungan ini diuji dengan simulasi input.

## Bangun ulang

Dari akar workspace jalankan perintah berikut di PowerShell.

```powershell
.\KotaPasang\Bangun.ps1
```

Skrip memakai Python 3.10+ standar, CLI Mohede lokal dengan format gim3d, Node.js untuk uji dan ekspor CSV, serta csc .NET Framework untuk peluncur. Tidak mengunduh paket. Untuk HTML saja cukup jalankan perintah pertama di bawah. Perintah lain menguji hasilnya. Uji perjalanan memerlukan Chrome lokal. Variabel proses CHROME dapat menunjuk lokasi lain. Jalankan uji peramban satu per satu karena menggunakan profil sementara yang sama.

```powershell
python mohede.py build KotaPasang/Sumber/utama.mhd --format gim3d -o KotaPasang/Build/Windows/KotaPasang.html
node KotaPasang/Uji/aturan.cjs
node KotaPasang/Uji/masukan.cjs
node KotaPasang/Uji/perjalanan.cjs bawah 720
node KotaPasang/Uji/perjalanan.cjs atas 720
node KotaPasang/Uji/perjalanan.cjs atas 1080
```

Untuk pengembangan, `.\KotaPasang\Bangun.ps1 -Pengembangan` menulis folder terpisah Build/Pengembangan. Tombol **1** surut, **2** mulai naik, **3** pasang, **4** bekukan/lanjutkan jam air, tombol **Backquote** di bawah Esc untuk panel status. Versi Windows biasa tidak mengaktifkan tombol tersebut.

## Susunan proyek

- [Sumber/utama.mhd](Sumber/utama.mhd) merangkai modul aturan, dunia, pelaku, suara, antarmuka dan kendali. [Aturan](Sumber/aturan.mhd) dipakai bersama oleh gim dan uji Node.
- [Masukan](Sumber/masukan.mhd) menangani perangkat dan fokus jendela. [Navigasi](Sumber/navigasi.mhd) menggambar radar dan rute sesuai kondisi air.
- [Denah](Docs/PETA.svg), [skala](Docs/WORLD.md) dan [tabel data](Data/) mendukung blockout UE. CSV tidak mengandung aset Unreal.
- [Status](Docs/STATUS.md), [matriks uji](Docs/TESTS.md), [kinerja](Docs/PERFORMANCE.md), [manifest](Docs/ASSETS.md) dan [backlog](Docs/BACKLOG.md) mencatat batas verifikasi.
- Build dan Temp dikecualikan dari Git. Build memuat hasil lokal, Temp berisi salinan QA, profil uji lokal, tangkapan dan log.

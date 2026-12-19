# Status produksi · Kota Pasang

## Audit awal · 17 Desember 2026

- Workspace D:\bahasa_baru, Git feat/mohede-v3-os-foundation pada 18e349d. Sudah ada banyak perubahan lokal termasuk mesin gim, CLI dan ekstensi. Pekerjaan diisolasi dalam KotaPasang dan salinan PROMPT-KOTA-PASANG.md di akar. Tidak ada proyek Kota Pasang sebelumnya.
- Windows 11 Pro 64 bit 10.0.26300, Axioo HYPE 7 AMD X7-2. Ryzen 7 5825U 8 inti / 16 utas, RAM terlihat OS 7,40 GiB (sekitar 560 MiB bebas saat audit). AMD Radeon (TM) Graphics 31.0.21921.1000, layar 1920 × 1080. Ruang bebas awal C 9,8 GiB, D 98,2 GiB. Hasil CIM lokal, kapasitas memori GPU efektif tidak diketahui.
- VS 2022 Community, cl x64, SDK 10.0.26100.0, MinGW, .NET Framework csc, Python 3.15.2, Node 24.22.1, kedua CLI Mohede 3.2.0. Edge 159, Chrome 158. FFmpeg menyediakan gdigrab. OBS dan Blender tidak ditemukan di PATH.
- Tidak ditemukan UnrealEditor.exe, UnrealEditor-Cmd.exe, UE4Editor.exe, UnrealBuildTool.exe, EpicGamesLauncher.exe atau .uproject pada pencarian nama di C dan D yang dapat dibaca. PATH, lokasi umum, registri Unreal dan manifes launcher juga tidak memberi instalasi. Versi UE5, Third Person, Chaos Vehicles, aset, input, proses masak dan editor play belum bisa diverifikasi. Tidak ada instalasi, migrasi, paket UE atau perubahan konfigurasi global.
- Keputusan M0. Pertahankan UE5 sebagai target. Siapkan tata letak metrik dan prototipe pembanding terpisah menggunakan Mohede dengan Pentas3D lokal. Fisika kinematik ini tidak memvalidasi Chaos. Izinkan jalan kaki agar pemain bisa meninggalkan mobil dan tetap menuntaskan pengiriman. Semua progres hanya selama sesi.

## Hasil yang tersedia

| Tahap | Prototipe Mohede | Target Unreal Engine 5 |
|---|---|---|
| M0 | Denah metrik, 29 volume, 15 titik, kurva fase dan manifest tersedia | Spesifikasi dan data siap ditinjau |
| M1 | WebGL berjalan, kurir dan van dapat dikendalikan. Model kinematik sederhana | Proyek dan editor belum tersedia |
| M2 | Pengiriman dari spawn ke gudang berhasil lewat kedua rute pada uji tombol otomatis. Jalan kaki lulus dalam uji aturan | Belum diuji |
| M3 | Geometri prosedural, HUD, pencahayaan lokal, bunyi sintetis dan profil resolusi. Penilaian dengar serta kenyamanan manual masih terbuka | Belum diuji |
| M4 | ZIP Windows x64, peluncur dan HTML lokal. Peluncur membuka jendela Edge, kamera mouse, Esc, klik jeda dan kedua tombol mulai ulang diuji. Dua rute otomatis memakai salinan HTML di Chrome | Tidak ada build hasil cooking atau pengujian UE |

Berkas HTML produksi memiliki SHA-256 `EB37C7C0774EE5D83F6A1F5D0FE63F03302B4DB9F16590B6A44D687667514A4E`. Peluncur hanya membuka berkas pendamping. Hasil lokal terpisah dari sumber di Build/Windows, Build/Pengembangan, Build/Bukti dan Build/KotaPasang-Windows.zip. Tidak ada VSIX baru karena pekerjaan ini adalah aplikasi yang memakai sintaks serta API yang sudah tersedia.

## Pembaruan kontrol dan kota

- Jendela menerima tombol sejak awal. Ketukan yang selesai sebelum pembaruan simulasi berikutnya tetap terbaca. Fokus kembali ke kanvas saat menu ditutup. Kegagalan membuka audio tidak memutus proses tombol.
- Uji peluncur Edge pada Windows memperlihatkan W dan Shift+W mengubah jarak loket dari 8 ke 7 m, Spasi mengangkat kurir, seret mouse memutar pandangan dan radar, Esc menjeda, klik Lanjutkan mengembalikan kontrol, dan E di luar jangkauan memberi arahan. Kontrol layar muncul setelah diaktifkan di menu.
- Radar menggambar jalan, van, tujuan dan pengalihan rute saat air naik. Kamera bahu, sudut pandang berkendara, lampu kolong, permukaan jalan basah, warung, kurir dan detail van diperbarui. [Kajian Kolom Jembatan](Kolom/README.md) memeriksa ruang yang sudah ada.
- Keyboard dan mouse menjadi prioritas. Kamera bebas dengan C dan stik standar telah diuji lewat simulasi peristiwa. Belum ada uji langsung penguncian kursor atau stik fisik.

## Verifikasi workspace

Kedua perintah versi melaporkan 3.2.0. Suite `python -m unittest discover -s tests -v` menyelesaikan 308 tes dalam 1119,001 detik dengan hasil OK. Kedua pemeriksaan node --check pada extension.js dan languageData.js serta bench --cepat dan bench --sistem keluar dengan kode nol. Sembilan skenario aturan aplikasi lulus untuk build biasa dan pengembangan. Rincian ada di [TESTS.md](TESTS.md) dan [PERFORMANCE.md](PERFORMANCE.md).

## Batas dan titik lanjut

Misi belum ditempuh penuh secara manual dalam jendela Edge dengan jaringan perangkat diputus. Uji otomatis berjalan lewat file lokal dengan koneksi aplikasi diblokir oleh CSP. Pengukuran audio, rasa kemudi dan target sesi manusia 6–10 menit belum terverifikasi. Prioritas target produksi ialah memeriksa satu ramp dan kendaraan Chaos di instalasi UE5 yang tersedia nanti. Untuk melanjutkan pembanding dari sumber, jalankan `.\KotaPasang\Bangun.ps1` dari akar workspace.

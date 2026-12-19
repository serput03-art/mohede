# Kinerja prototipe Mohede · Windows

Uji pada Axioo HYPE 7 AMD X7-2, Ryzen 7 5825U, 7,40 GiB RAM terlihat, AMD Radeon Graphics, Windows 11 Pro 26300. Mohede 3.2.0, Pentas3D WebGL 2, Chrome 158 headless, file lokal. Mode grafis aktual driver headless tidak diverifikasi. Preset ringan dan tinggi mengubah resolusi internal, tanpa efek tambahan. Tidak ada angka kinerja Unreal.

| Build dan rute | Resolusi kanvas | Durasi sampel | Bingkai | Rerata fps | P95 selang | Selang > 50 ms |
|---|---|---:|---:|---:|---:|---:|
| Akhir · [pasar](../Build/Bukti/atas-720-run.txt) | 1280 × 720 | 55,07 dtk | 3301 | 59,95 | 16,8 ms | 1 |
| Akhir · [pasar](../Build/Bukti/atas-1080-run.txt) | 1920 × 1080 | 54,93 dtk | 3160 | 57,53 | 16,9 ms | 5 |
| Akhir · [kolom](../Build/Bukti/bawah-720-run.txt) | 1280 × 720 | 31,18 dtk | 1856 | 59,52 | 16,8 ms | 2 |

Perjalanan identik di Jalan Pasar dimulai dari Pasar Sore, meliputi penolakan di portal, mundur, berbelok, berhenti di empat titik, parkir lalu jalan kaki ke pintu. Rute pendek menyertakan turun dan naik kembali di bawah jembatan. Uji memakai input otomatis mengikuti langkah simulasi 1/60 detik. Hitungan interval requestAnimationFrame membuang sepuluh interval awal dan tidak mengukur lama membuka berkas. P95 adalah selang yang tidak dilampaui oleh 95% sampel. Log juga menyimpan jumlah panggilan gambar dan segitiga pada akhir perjalanan.

Pada versi sebelumnya, rute pasar mencatat 59,89 fps di 720p dan 58,93 fps di 1080p. Jumlah segitiga pada bingkai akhir 1080p naik dari 43.292 menjadi 73.860 setelah penambahan detail kota, kurir dan van. Pada pengukuran baru, ada aktivitas aplikasi lain termasuk rangkaian tes workspace selama sebagian perjalanan. Perbedaan beban komputer membuat penyebab perubahan kinerja sulit dipisahkan. Rerata melebihi 30 fps, tetapi masih ada jeda di atas 50 ms. Belum ada pengukuran presentasi layar nyata atau uji durasi 6–10 menit oleh pemain baru.

Bandingkan tangkapan dari titik yang sama di [720p](../Build/Bukti/bawah-720-ramp.png) dan [1080p](../Build/Bukti/bawah-1080-ramp.png). Pengambilan gambar memakai replay deterministik dan tidak ikut dalam penghitungan fps. Ulang dengan perintah di [README](../README.md).

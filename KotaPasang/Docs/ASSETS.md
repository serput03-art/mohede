# Manifest aset

| Kelompok | Sumber dan fungsi | Izin, atribusi, pengganti |
|---|---|---|
| Asli · lingkungan | Sumber/pelabuhan.mhd. Kotak dan silinder berkelompok, kanvas aspal, beton, air, papan, langit, kios, kontainer, kapal dan crane. | Dibuat di workspace untuk proyek ini. Tidak memakai gambar, peta, merek atau model yang diunduh. Bahan prosedural dan cahaya lokal masih bersifat prototipe. |
| Asli · pelaku | Sumber/pelaku.mhd. Kurir Kilat, pedagang, penerima, van utilitas KP 09 MR, roda, tas, paket dan bayangan kontak. | Geometri dan gerak sendi orisinal. Pergantian posisi dan kamera sederhana. Belum ada rig skeletal atau animasi membuka pintu. |
| Asli · antarmuka | Sumber/layar.mhd, kendali.mhd, masukan.mhd dan navigasi.mhd. Ikon SVG, radar berputar, HUD, papan dan teks Indonesia. | Tipografi sistem Segoe UI / Arial / sans-serif. Tidak ada berkas font yang disalin. |
| Asli · bunyi | Sumber/suara.mhd. Osilator dan derau Web Audio untuk laut, kipas, rantai, pintu, mesin, ban, langkah, cipratan, klakson, kapal, portal dan misi. | Sintesis sementara. Tidak ada suara tiruan, sampel komersial atau musik. Atenuasi jarak sederhana tanpa spasialisasi HRTF. |
| Mesin lokal | Mohede 3.2.0, mohede/gim3d/mesin.js, transpiler_js.py. | Dipakai dari workspace sebagaimana tersedia. Build menyematkan runtime Pentas3D. Tidak menetapkan lisensi baru atas mesin. |
| Eksternal yang sudah ada | mohede/gim3d/three.min.js. | MIT, © 2010–2025 three.js authors. Teks asli LICENSE.three disertakan di dalam HTML dan ZIP. |
| Platform | .NET Framework 4 x64 dan peramban yang terpasang. | Hanya rujukan runtime. Tidak ada salinan DLL, SDK, peramban atau installer. |
| Template UE / Blender | Tidak ada. | Belum ada impor atau migrasi. Model pembanding perlu diganti atau disiapkan ulang jika masuk UE5. |

Build 3D Game Rooms digunakan untuk peninjauan jarak bebas dan kamera di koridor jembatan. Proyeksi [Kolom](Kolom/README.md) berasal dari geometri lokal. Tidak ada pembuatan aset Meshy. Pencarian katalog efek suara Higgsfield menjadi referensi suasana ombak, kapal dan dengung pelabuhan. Tidak ada audio katalog yang diunduh, disematkan atau diputar. Seluruh bunyi permainan dihitung oleh Web Audio dari sumber Mohede.

Nama tempat, nomor kendaraan dan usaha merupakan fiksi. Semua aset untuk adegan dan logika WebGL dibaca dari berkas lokal. Kebijakan halaman menolak koneksi aplikasi ke jaringan. Tidak ada unggahan atau publikasi.

# Asisten lokal Mohede

Buka terminal di folder proyek ini. Gunakan Mohede 3.2.0 lengkap dengan Python 3.10 atau lebih baru.
Di Windows, opsi `-DenganAkal` pada pemasang menyediakan runtime lengkap. Tidak perlu paket pip.

```powershell
mohede run utama.mhd
mohede uji .
mohede run ukur.mhd
mohede run latih.mhd
mohede run obrolan.mhd
```

Jika proyek dibuat langsung di dalam folder sumber Mohede, ganti `mohede` dengan `python ../mohede.py`.

- Ubah `contoh` dan `panduan` di `topik.mhd`. Tiap topik yang dilayani memerlukan pesan contoh dan panduan dengan kunci yang sama. Pakai label `asing` untuk kalimat di luar bidangmu. Kelas ini tidak memerlukan panduan. Pertahankan sedikitnya dua kelas.
- `ukur.mhd` melatih ulang dari contoh dan menghitung berapa kali agen memilih panduan yang tepat atau menolak topik asing. Periksa baris `Tinjau`. Jika menggunakan hasil pengukuran untuk memperbaiki model, siapkan kalimat lain untuk evaluasi terakhir.
- Masukkan kalimat lain ke `uji_utama.mhd` untuk menguji model. Jalankan ulang `mohede uji .` setelah mengubah data.
- `utama.mhd` dan pengujian melatih model baru di memori. `latih.mhd` menulis atau mengganti `topik.akal.json` di folder kerja. Jalankan ulang sesudah mengubah contoh.
- `obrolan.mhd` memuat model tersebut jika tersedia. Jika belum ada, program melatih model di memori. Ketik `pasang paket`, `jalankan kode` atau `uji kode`. Gunakan `/ulang`, `/lupa` dan `/keluar`.
- Delapan giliran terakhir disimpan di RAM selama sesi. Model tidak otomatis belajar dari percakapan. Jawaban bersumber dari panduan yang kamu tulis. Contoh ini tidak mengirim data ke jaringan.

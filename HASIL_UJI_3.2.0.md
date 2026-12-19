# Mohede 3.2.0 · Akal

Pengujian lokal 17 Desember 2026 pada Windows x64, Python 3.15.2 dan Node.js 24.22.1. Fokus rilis ini adalah pemrograman AI pada profil aplikasi.

## Hasil yang dapat diulang

Seluruh 308 pengujian proyek lulus. Perintah `python -m unittest discover -s tests -v` menjalankan 306 uji dengan hasil `OK`. Setelah mencocokkan semua nama uji dengan hasil tersebut, dua uji tambahan yang dibuat selama pengujian dijalankan terpisah dan keduanya lulus. Keduanya mencakup pemasangan Akal beserta obrolan dan kesetaraan Q-learning di interpreter serta CLI mandiri. Sebanyak 22 uji khusus Akal di tabel ini sudah termasuk dalam 308 pengujian tersebut.

Arsip Windows juga diuji di direktori sementara yang terpisah dari repositori. Pengujian meliputi verifikasi checksum, pencocokan isi ekstensi, empat program contoh, pemasangan dengan `-DenganAkal`, pembuatan proyek, pengukuran, penyimpanan dan pemuatan model, serta percakapan melalui terminal.

| Pemeriksaan | Hasil |
| --- | --- |
| `python mohede.py version` dan `bin\mohede.exe versi` | Keduanya melaporkan 3.2.0 |
| `python -m unittest discover -s tests -p "test_v32*.py" -v` | 22 uji Akal lulus |
| `python mohede.py uji mohede/templat/ai` | Dua uji dalam Mohede lulus |
| `check --ketat` | Contoh 28–31, modul `belajar_q.mhd` dan keenam berkas Mohede templat AI lulus |
| VS Code | Kedua pemeriksaan `node --check` dan dua uji ekstensi di `test_v3.py` lulus. `npx --yes @vscode/vsce package` menghasilkan VSIX tanpa peringatan |
| `python mohede.py bench --cepat` | Selesai dengan kode keluar 0 |
| `python mohede.py bench --sistem` | Checksum lintas implementasi `0xaf1f0c4d46b46380` identik. Tidak ada simbol eksternal yang belum terselesaikan pada objek inti |

Benchmark umum dan sistem dijalankan ketika rangkaian pengujian lain masih aktif. Hasilnya dipakai untuk pemeriksaan fungsi, tanpa klaim perbandingan kinerja AI.

## Apa yang dipelajari model

- `examples/28_akal.mhd` melatih enam contoh pesan. Dua pesan uji yang terpisah diklasifikasikan dengan tepat. Pesan “jadwal kereta” tidak memicu pemanggilan alat.
- `examples/29_transformer.mhd` memakai pola “pagi sore”, 120 pembaruan dan benih 7. Entropi silang rata-rata cuplikan turun dari 2,05612 ke 0,00852. Perpleksitas pola berulang mencapai 1,00932. Ini pengujian pola pendek yang serupa dengan data latih.
- Pada Transformer uji kecil, gradien analitis untuk seluruh 168 parameter cocok dengan selisih hingga terpusat dalam toleransi absolut 0,00001. Mengganti karakter terakhir tidak mengubah logit sebelumnya.
- `examples/30_saraf.mhd` mempelajari seluruh empat kombinasi XOR pada data latih.
- `examples/31_kebijakan.mhd` menemukan jalur enam dan tiga langkah untuk dua tujuan yang dilatih terpisah. Interpreter, CLI mandiri tanpa Python dan hasil kompilasi native menghasilkan rute yang sama.

## Evaluasi asisten lokal

Jalankan `python mohede.py run mohede/templat/ai/ukur.mhd`. Program melatih ulang model dari `topik.mhd`. Ia menghitung sebuah jawaban sesuai jika agen memilih label yang benar dan memperoleh setidaknya satu dokumen untuk label tersebut. Pengujian ini belum menilai isi tiap kalimat jawaban.

| Kelompok berisi 18 pesan | Panduan sesuai | Pesan luar topik tanpa panduan |
| --- | --- | --- |
| Pengembangan pertama, sebelum batas dua kata | 10/12 | 2/6 |
| Pengembangan kedua, sebelum tambahan kelas `asing` | 9/12 | 5/6 |
| Evaluasi akhir pada pertanyaan lain di `ukur.mhd` | 10/12 | 5/6 |

Kedua kelompok pengembangan dipakai untuk memperbaiki templat. Hasil akhir pada kedua kelompok tersebut mencapai 12/12 dan 6/6 setelah penyetelan. Kelompok terakhir disisihkan sampai penyetelan selesai. Model melewatkan dua pertanyaan pengujian dan mengira “mulai program televisi sekarang” membahas eksekusi program. Gunakan contoh baru dari bidangmu untuk mengevaluasi aplikasi yang sebenarnya.

## Integrasi dan batas

Pemasang Windows diuji dengan `-DenganAkal` ke lokasi sementara tanpa menulis PATH pengguna. Dari sana CLI membuat proyek baru, menyimpan model, memuatnya di proses lain, mengulang jawaban dan mengosongkan riwayat. Pengujian mencakup penolakan berkas model rusak, kegagalan penyimpanan tanpa kehilangan berkas asli dan batas izin.

Uji integrasi HTTP memakai server lokal di 127.0.0.1 yang menirukan format layanan kompatibel OpenAI. Ia memeriksa tindakan alat, pengiriman hasil pada langkah kedua, izin jaringan dan pemisahan kunci dari prompt. Tidak ada pengujian dengan penyedia LLM sungguhan, model pralatih besar, GPU atau perangkat lain. Hasil di atas tidak membuktikan AGI atau mutu model pada data produksi.

Lihat [panduan Akal](docs/akal.md) untuk menyiapkan percobaan dengan data sendiri.

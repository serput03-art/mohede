# Membangun AI dengan Mohede 3.2.0

Akal adalah modul bawaan profil aplikasi. Nama `AI` mengarah ke modul yang sama. Kamu bisa melatih model kecil dari nol, mengukur kesalahannya, lalu memakai model tersebut dalam aplikasi Mohede. Untuk percakapan bebas, kamu juga bisa menghubungkan agen ke penyedia model bahasa secara eksplisit.

## Jalur cepat

Gunakan paket lengkap dengan Python 3.10 atau lebih baru. Runtime hanya memakai pustaka standar. Pelatihan berjalan di CPU. Tiga contoh dan templat bawaan tidak mengakses jaringan.

Dari folder yang memuat `mohede.py`, jalankan perintah berikut.

```powershell
python mohede.py init asisten --template ai
python mohede.py uji asisten
cd asisten
python ../mohede.py run utama.mhd
python ../mohede.py run ukur.mhd
python ../mohede.py run latih.mhd
python ../mohede.py run obrolan.mhd
```

Ketik `pasang paket` atau `jalankan kode`. Gunakan `/ulang` untuk menampilkan balasan terakhir, `/lupa` untuk membersihkan riwayat, dan `/keluar` untuk selesai. Program mengingat paling banyak delapan giliran di RAM. Ia hanya bisa menjawab berdasarkan panduan yang ada di `topik.mhd`.

Untuk menyesuaikan asisten, ubah `contoh` dan `panduan` di `topik.mhd`. Label `asing` menandai pesan yang seharusnya tidak memicu panduan. Perencana membutuhkan sedikitnya dua kata berbeda yang dikenal dan skor kelas minimal 0,75. Ini kebijakan khusus contoh. Sesuaikan dengan kebutuhan aplikasimu. `ukur.mhd` menampilkan kekeliruan topik pada 18 kalimat evaluasi. Setelah mengubah data latih, jalankan kembali `latih.mhd` untuk memperbarui model obrolan.

Di Windows, kamu juga bisa memasang CLI lengkap dari folder ekstraksi dengan `.\pasang.ps1 -DenganAkal -TambahPath`. Sediakan perintah `python` di PATH. Buka terminal baru, lalu ganti `python mohede.py` atau `python ../mohede.py` pada contoh dengan `mohede`. Di Linux atau macOS, gunakan `python3 mohede.py` dari paket sumber lengkap.

CLI C++ meneruskan metode Akal baru ke interpreter sebelum eksekusi. Perintah `--tanpa-python` dan mode paksa `run --native` menolak operasi ini. Hindari `klien { ... }` dan `profil inti` untuk pelatihan atau agen. Metode ini belum tersedia sebagai executable mandiri atau operasi GPU.

## 1. Ajari model mengenali topik

Misalkan kamu ingin memilah permintaan bantuan. Tulis beberapa kalimat untuk tiap kelas dan sisihkan pesan lain untuk evaluasi. Simpan sebagai `pesan.mhd` dan jalankan dengan `python mohede.py run pesan.mhd` dari folder sumber.

```mohede
buat latih = [
    ["lupa sandi", "akun"], ["atur ulang sandi", "akun"],
    ["tagihan ganda", "pembayaran"], ["cek tagihan", "pembayaran"]
]
buat ujiBaru = [["sandi saya", "akun"], ["tagihan saya", "pembayaran"]]
buat model = Akal.latih(latih, {putaran: 60, benih: 7})
buat skor = Akal.evaluasi(model, ujiBaru)
tulis skor.akurasi, skor.kelas, skor.matriks
buat p = Akal.prediksi(model, "saya lupa sandi")
jika p.dikenal dan p.peluang >= 0.75 {
    tulis p.label, p.peluang
} selainnya {
    tulis "Boleh beri keterangan tambahan?"
}
```

Setiap contoh untuk `latih` berurutan `[masukan, label]`. Bedakan dengan metode lama `Akal.klasifikasi(pesan, contoh)` yang memakai `[label, teks]`. Gunakan sedikitnya dua kelas. Semua masukan harus berjenis sama.

- **Teks** dipecah menjadi kata dengan huruf diseragamkan. Model menyimpan hingga 4.096 kata teratas. Frekuensi kata memakai `log(1 + frekuensi)` dan normalisasi L2. Urutan kata tidak ikut menentukan hasil.
- **Angka** diberikan sebagai daftar dengan panjang tetap. Mesin menyimpan rata-rata dan skala tiap fitur dari data latih. Contoh [XOR](../examples/30_saraf.mhd) memasukkan dua angka per baris.

Mesin melatih satu lapisan tersembunyi tanh diikuti softmax. Angka `peluang` adalah skor softmax tertinggi. `distribusi` memuat skor tiap label. `dikenal` bernilai salah jika seluruh kata masukan teks berada di luar kosakata. Ambang 0,75 di atas hanya contoh. Sesuaikan pada data validasi. Skor tinggi tetap bisa keliru.

`evaluasi` menghasilkan `akurasi` antara 0 dan 1, `rugi` berupa rata-rata entropi silang, `jumlah`, `kelas`, dan `matriks`. Baris matriks mengikuti kelas sebenarnya dan kolom mengikuti prediksi. Pakai urutan dari `kelas`. Semua label pengujian harus sudah ada di model.

| Opsi `Akal.latih(data, opsi)` | Bawaan | Batas |
| --- | --- | --- |
| `putaran` | 80 | 1–10.000 putaran penuh |
| `lebar` | 12 | 1–256 unit tersembunyi |
| `kelompok` | 16 | 1–2.048 contoh per pembaruan |
| `laju` | 0,03 | lebih dari 0 hingga 1 |
| `benih` | 42 | bilangan bulat dari 0 hingga 2⁶³ − 1 |

Batas model klasifikasi mencakup 512 kelas, 4.096 fitur, dan 4 juta elemen masukan per sesi. Jumlah bobot dan bias dibatasi 250.000 parameter. Numerik masukan harus hingga dengan nilai absolut maksimal 10¹².

## 2. Simpan, muat dan latih lagi

Tambahkan kode berikut ke `pesan.mhd`. Gunakan jalur model milik aplikasi. Penyimpanan mengganti berkas tujuan bila berhasil.

```mohede
Akal.simpanModel(model, "pesan.akal.json")
buat lama = Akal.muatModel("pesan.akal.json")
buat baru = Akal.lanjutLatih(lama, latih, {putaran: 5, laju: 0.002})
tulis Akal.evaluasi(lama, ujiBaru).rugi
tulis Akal.evaluasi(baru, ujiBaru).rugi
buat a = Akal.vektor(baru, "lupa sandi")
buat b = Akal.vektor(baru, "atur ulang sandi")
tulis Akal.kemiripan(a, b)
```

`simpanModel` dan `muatModel` memerlukan izin `berkas`. Jalur relatif dihitung dari folder kerja. Buat folder induk terlebih dahulu. Model tersimpan sebagai JSON `mohede.akal/1` maksimal 16 MiB, berisi bobot, kosakata atau statistik fitur, arsitektur dan ringkasan sesi. Pembaca memeriksa nilai dan dimensi bobot. Simpan berkas di lokasi yang sesuai karena kosakata bisa berisi informasi sensitif.

`lanjutLatih` mengembalikan salinan dengan bobot baru. Arsitektur, kelas, normalisasi dan kosakata tetap. Optimizer Adam dimulai ulang. Jika memerlukan label atau karakter baru, latih ulang dari kumpulan data lengkap. Bandingkan kedua versi sebelum mengganti model aktif.

`vektor` mengambil aktivasi lapisan tersembunyi klasifikasi. `kemiripan` menghitung kosinus dua vektor bukan nol berdimensi sama, dari −1 sampai 1. Bandingkan vektor dari model yang sama. Kegunaannya bergantung pada tugas dan data pelatihan.

## 3. Latih Transformer karakter

```mohede
buat pola = "pagi sore pagi sore pagi sore pagi sore pagi sore "
buat m = Akal.latihBahasa(pola, {
    lebar: 12, kepala: 2, konteks: 10, langkah: 120, benih: 7
})
tulis m.latihan.rugiAwal, m.latihan.rugiAkhir
tulis Akal.evaluasi(m, "sore pagi sore pagi ").perpleksitas
tulis Akal.hasilkan(m, "pagi ", {panjang: 14, suhu: 0})
```

Setiap karakter menjadi satu token. Model belajar memprediksi karakter berikut dari karakter sebelumnya. Satu blok Transformer memakai embedding karakter dan posisi, RMSNorm, perhatian kausal multi-kepala, jaringan umpan maju tanh dan koneksi residual. Pelatihan memperbarui semua matriks dengan propagasi balik dan Adam. Kedua jenis model membatasi norma gradien rata-rata ke 5.

| Opsi `Akal.latihBahasa(teks, opsi)` | Bawaan | Batas |
| --- | --- | --- |
| `langkah` | 120 | 1–10.000 jendela latih acak |
| `konteks` | 8 | 2–64 karakter |
| `lebar` | 12 | 4–64 dan habis dibagi `kepala` |
| `kepala` | 2 | 1–8 |
| `laju` dan `benih` | 0,03 dan 42 | sama dengan klasifikasi |

Teks pelatihan berisi 2 hingga 1.000.000 karakter, dengan 2 hingga 512 karakter unik. Jaga ukuran kecil ketika mencoba. Biaya perhatian naik seiring kuadrat panjang konteks. Awalan harus berisi sedikitnya satu karakter. Semua karakter awalan, evaluasi dan pelatihan lanjutan harus dikenal, termasuk spasi, huruf besar dan baris baru.

`hasilkan` mengembalikan awalan beserta kelanjutannya. `panjang` menentukan jumlah karakter tambahan, bawaan 40 dan maksimal 2.048. `suhu: 0` memilih karakter dengan skor tertinggi. Untuk pengambilan sampel gunakan suhu 0,000001 sampai 10, bawaan 0,8. `teratas` membatasi kandidat dari 1 hingga ukuran kosakata. `benih` mengendalikan pengacakan.

`latihan.rugiAwal` dan `rugiAkhir` memakai cuplikan awal yang sama, hingga empat jendela. `targetDiukur` mencatat jumlah target cuplikan. `evaluasi` menghitung rugi rata-rata semua target dalam jendela berurutan dan `perpleksitas` sebesar eksponensial rugi. Untuk data evaluasi dan kosakata yang sama, lebih kecil berarti lebih baik. Pola berulang menguji pembelajaran pola pendek. Kemampuan bahasa bebas dan kecerdasan umum belum diuji oleh contoh ini.

Lihat [contoh lengkap beserta pelatihan lanjutan](../examples/29_transformer.mhd).

## 4. Gabungkan pencarian dan alat

Mulailah dengan sumber kecil. Satu elemen daftar mewakili satu petunjuk. `Akal.cari(pertanyaan, dokumen, jumlah)` mengurutkan dokumen berdasarkan kecocokan kata memakai BM25. Setiap hasil berisi `indeks` mulai dari nol, `teks` dan `skor`. Nilai `jumlah` bawaan 3, diizinkan dari 1 hingga 100. Tidak ada kecocokan menghasilkan daftar kosong. Pencarian dibangun ulang setiap kali dipanggil. Gunakan potongan yang ringkas dan sediakan sinonim yang lazim.

```mohede
buat dokumen = ["Kelas pagi mulai pukul 08.00.", "Kelas sore mulai pukul 16.00."]
tugas pilihAksi(s) {
    jika panjang(s.sumber) == 0 {
        kembalikan {jawaban: "Jadwal belum ditemukan."}
    }
    jika panjang(s.jejak) == 0 {
        kembalikan {alat: "kutip", masukan: s.sumber[0].teks}
    }
    kembalikan {jawaban: s.jejak[0].hasil}
}
buat hasil = Akal.agen("kelas sore", {
    rencana: pilihAksi, dokumen: dokumen, jumlah: 1, batas: 2,
    alat: {kutip: tugas(x) => "Dari jadwal sekolah · " + x}
})
tulis hasil.jawaban, hasil.langkah
```

Pemanggilan ini mengambil sumber teratas, menjalankan satu tugas, lalu menjawab. Fungsi `pilihAksi` menetapkan keputusan di setiap langkah. Lihat [asisten topik](../examples/28_akal.mhd) untuk keputusan yang juga memakai hasil klasifikasi.

Dalam `Akal.agen(tujuan, opsi)` pilih tepat satu perencana, `rencana` atau `llm`. Keduanya menerima data yang sama.

| Bidang | Fungsi |
| --- | --- |
| `tujuan`, `petunjuk` | Pertanyaan dan instruksi aplikasi |
| `sumber` | Hasil pencarian pada `dokumen` dengan batas `jumlah` |
| `alat` | Peta nama alat ke deskripsinya |
| `riwayat` | Daftar riwayat yang disediakan aplikasi, maksimal 32 entri |
| `jejak` | Daftar tindakan sebelumnya, masing-masing berisi `alat`, `masukan` dan `hasil` |
| `langkah`, `batas` | Nomor keputusan mulai dari 1 dan batas keputusan, bawaan 5, rentang 1–32 |

Perencana mengembalikan tepat `{alat: "nama", masukan: nilai}` atau `{jawaban: "teks akhir"}`. Alat dan perencana lokal harus berupa `tugas` sinkron berparameter tunggal. Sisakan langkah terakhir untuk jawaban. Bila batas tercapai, permintaan alat baru gagal sebelum alat dipanggil. Nilai akhir agen berisi `jawaban`, `sumber`, `jejak` dan `langkah`. Aplikasi memilih bagian yang akan disimpan sebagai riwayat sesi selanjutnya.

## 5. Hubungkan model bahasa secara opsional

Gunakan contoh berikut hanya setelah menyediakan server Ollama dan memilih nama model yang terpasang. Misalnya, simpan nama tersebut dalam variabel lingkungan `MOHEDE_AI_MODEL`. Tinjau `OLLAMA_HOST` untuk memastikan alamat pemrosesan yang diinginkan. Kosongkan `MOHEDE_AI_ENDPOINT` jika beralih dari endpoint khusus ke Ollama.

```mohede
buat namaModel = Berkas.env("MOHEDE_AI_MODEL", "")
assert(namaModel != "", "Tentukan MOHEDE_AI_MODEL dahulu")
tugas kuadrat(n) {
    kembalikan n * n
}
buat hasil = Akal.agen("Hitung kuadrat dari 12 memakai alat yang tersedia.", {
    llm: {penyedia: "ollama", model: namaModel, batasWaktu: 60},
    alat: {kuadrat: {panggil: kuadrat, deskripsi: "Menerima satu angka dan mengembalikan kuadratnya."}},
    batas: 3
})
tulis hasil.jawaban, hasil.jejak
```

Untuk layanan lain, isi `llm.penyedia` dengan `"openai"` atau `"gemini"` dan berikan model yang tersedia di layanan itu. Runtime mengenal `OPENAI_API_KEY` dan `GEMINI_API_KEY` untuk penyedia bawaan. Untuk layanan kompatibel OpenAI, berikan `llm.endpoint` hingga alamat dasar API. Runtime menambahkan `/chat/completions`. Kunci untuk endpoint khusus harus diberikan terpisah melalui `llm.apiKey` bila diperlukan. Hindari menulis kunci di sumber program. `batasWaktu` dihitung per permintaan dalam detik, bawaan 15, maksimum 120.

Panggilan jaringan memerlukan izin `jaringan`. Tujuan, petunjuk, deskripsi alat, sumber terpilih, riwayat, masukan dan keluaran alat akan menjadi bagian dari permintaan model. Hanya berikan data yang boleh diproses oleh penyedia tersebut. Jika penyedia tidak merespons atau keputusan melanggar format, agen melaporkan galat. Aplikasi bisa menanganinya dengan `coba` dan `tangkap`.

**Kendalikan kemampuan agen.** Model hanya memilih nama alat yang didaftarkan aplikasi. Respons model dibaca sebagai data JSON. Periksa tipe, panjang dan rentang setiap masukan di dalam alat. Hindari memberikan akses bebas ke perintah shell, penulisan berkas atau operasi akun. Tugas yang kamu daftarkan tetap menjalankan kode dengan hak aplikasi. Batas langkah hanya menghitung keputusan, sehingga alat yang lama tetap perlu batas waktu sendiri. Data keadaan atau keputusan dibatasi hingga 65.536 karakter JSON per nilai.

## 6. Belajar mengambil keputusan dari imbalan

Contoh [pencarian rute](../examples/31_kebijakan.mhd) memakai kelas [AgenQ](../examples/belajar_q.mhd) yang seluruhnya ditulis dalam Mohede. Jalankan `python mohede.py run examples/31_kebijakan.mhd`. Di Windows, kamu juga bisa memakai `.\bin\mohede.exe --tanpa-python examples/31_kebijakan.mhd` tanpa interpreter.

Bayangkan petak 4 × 4 dengan nomor 0 sampai 15. Agen mulai di 0. Petak 5, 9 dan 10 tertutup. Agen memperoleh 10 poin saat tiba di tujuan dan kehilangan satu poin untuk langkah lainnya. Setiap tujuan dilatih terpisah. Agen melihat imbalan saat berinteraksi dengan lingkungan, tanpa daftar rute yang benar.

Salin `belajar_q.mhd` ke sebelah berkas programmu, lalu gunakan `impor "belajar_q.mhd" sebagai Belajar`.

1. Buat `Belajar.AgenQ(16, 4, 0.4, 0.95, 17)`. Angka berturut-turut menentukan banyak keadaan, banyak aksi, laju belajar, faktor diskon imbalan masa depan dan benih.
2. Panggil `agen.pilih(posisi, 0.25)`. Dengan peluang 25 persen, agen mencoba aksi acak. Pada kesempatan lain ia memilih aksi bernilai tertinggi.
3. Terapkan aksi di lingkunganmu. Panggil `agen.pelajari(posisi, aksi, imbalan, berikut, terminal)`. Jika episode selesai, sasaran pembaruan hanya imbalan akhir. Jika belum, agen menambahkan nilai aksi terbaik di keadaan berikut yang sudah dikalikan faktor diskon.
4. Uji dengan `agen.terbaik(posisi)` tanpa memperbarui tabel. Ukur langkah, jumlah episode berhasil dan imbalan. Ubah letak rintangan lalu latih ulang untuk melihat pengaruhnya.

Q-learning tabular sesuai untuk keadaan dan aksi diskret dalam jumlah terbatas. Kelas ini menyimpan tabel di `agen.q` selama program berjalan. Format `simpanModel` berlaku untuk model dari `Akal.latih` dan `Akal.latihBahasa`.

## 7. Batas dan cara mengukur kemajuan

Mulai dengan pertanyaan yang bisa diuji. Misalnya, pada berapa banyak pesan baru agen memilih panduan yang tepat, meminta klarifikasi saat ragu, dan menyelesaikan tugas dalam batas langkah? Pisahkan data latihan, data untuk menyetel ambang, dan data pengujian akhir. Periksa kesalahan per kelas dan baca jejak tindakan. Pertahankan salinan model lama untuk perbandingan.

Mohede menyediakan komponen untuk menjalankan percobaan tersebut. Model lokal di sini memiliki konteks pendek, kosakata tetap dan ukuran terbatas. Agen mengandalkan tugas atau model yang disediakan programmer. Keberhasilan pada contoh ini belum membuktikan kemampuan AGI.

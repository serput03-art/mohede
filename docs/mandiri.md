# Kompiler mandiri Mohede 3.4.0

[`kompiler.mhd`](../mohede_mandiri/kompiler.mhd) membaca kode Mohede, memecahnya menjadi token, mengurai ekspresi dan pernyataan, lalu menghasilkan JavaScript ES2022. Bahasa yang bisa diterjemahkannya sudah cukup untuk menulis kompiler itu sendiri. Hasil akhirnya adalah satu berkas CommonJS yang berjalan di Node.js.

## Coba dengan satu berkas

Dari akar repositori, simpan program berikut sebagai `halo.mhd`.

```mohede
tugas kuadrat(n) {
    kembalikan n * n
}
cetak("Ya'ahowu!", kuadrat(7))
```

Gunakan Node.js 22 atau lebih baru. Tidak ada langkah `npm install`.

```sh
node peralatan/mandiri.cjs --benih --uji
node peralatan/mandiri.cjs --benih halo.mhd -o bin/halo.cjs
node bin/halo.cjs
```

Keluaran program adalah `Ya'ahowu! 49`. Pindahkan `halo.cjs` ke direktori baru dan jalankan kembali. Modul Mohede yang diimpor sudah ikut di dalamnya. Berkas data yang dibaca program saat berjalan tetap perlu tersedia.

Tanpa nama sumber, hasilnya `bin/kompiler.cjs`. Dengan nama sumber tanpa `-o`, hasilnya berada di samping berkas `.mhd` atau `.ns`. Penggerak memeriksa sintaks keluaran melalui `node --check` sebelum mengganti berkas tujuan. Ia tidak menjalankan program pengguna saat membangun.

## Bagaimana self-hosting diuji

1. **Tahap awal.** `--benih` memakai [benih.cjs](../mohede_mandiri/benih.cjs) yang ikut di repositori. Tanpa opsi ini, [penggerak](../peralatan/mandiri.cjs) memilih VM native jika tersedia. Jika VM belum dibangun, pemanggilan dari `python mohede.py mandiri` memakai interpreter dan pemanggilan langsung lewat Node memakai benih.
2. **Generasi pertama.** Jalankan kompiler awal pada `kompiler.mhd`. Simpan teks keluaran sebagai program Node.js baru.
3. **Generasi kedua.** Dengan `--uji`, jalankan generasi pertama pada sumber yang sama. Perintah gagal jika teks kedua keluaran berbeda setelah CRLF diseragamkan ke LF.
4. **Uji program lain.** Uji Node menghapus isi `PATH` pada proses anak dan memakai jalur absolut untuk Node. Ia menguji kompilasi ulang, program baru, contoh, kesalahan sintaks dan kesalahan saat program berjalan. Uji Python juga membandingkan keluaran beberapa contoh dengan interpreter.

```sh
node --test tests/mandiri.test.cjs
python -m unittest discover -s tests -p test_v340.py -v
```

Setelah VM dibangun, jalankan `python peralatan/uji_pustaka.py` untuk membandingkan 100 tabel dan 100 graf dengan data acuan yang sama di interpreter, VM native dan Node.js.

Untuk mengulang dari mesin lain, gunakan salah satu perintah berikut dari akar proyek. Pada Windows, executable native bernama `bin/mohede.exe`.

```sh
bin/mohede mandiri --tanpa-python --uji -o bin/dari-vm.cjs
python mohede.py mandiri --uji -o bin/dari-cli.cjs
```

Kompiler hasil bootstrap sendiri hanya memerlukan satu baris masukan berupa jalur berkas. Kode dikirim ke keluaran standar dan pesan galat ke aliran galat. Contoh berikut menggunakan shell POSIX.

```sh
printf '%s\n' 'examples/35_tabel.mhd' | node bin/kompiler.cjs > bin/tabel.cjs
node bin/tabel.cjs
```

Pengujian dua generasi membuktikan bahwa keluaran stabil untuk sumber kompiler itu sendiri. Kesamaan itu belum menjamin semua program pengguna akan berperilaku sama dengan interpreter. Laporkan contoh perbedaan melalui [panduan kontribusi](../CONTRIBUTING.md).

## Batas bahasa

| Bagian | Dukungan jalur mandiri |
|---|---|
| Nilai | `benar`, `salah`, `kosong`, angka desimal, biner, oktal dan heksadesimal, teks UTF-8, daftar dan peta |
| Ekspresi | Operasi aritmetika, perbandingan isi daftar dan peta, indeks negatif, `dan` dan `atau` dengan evaluasi singkat, `??` dan ternari |
| Pernyataan | `buat`, `tetap`, `tugas`, lambda, rekursi, percabangan, perulangan, `coba` dan `tangkap`, sebagian Gaya Kertas dan `cocokkan` |
| Objek dan modul | `kelas`, `baru`, `warisi`, `ini`, `induk`, `komponen` dan `impor "lokal.mhd" sebagai Nama` |
| Runtime | Operasi dasar teks, daftar, peta, `cetak`, `masukan`, `Berkas.bacaTeks`, `JSON.teks`, `JSON.urai` dan `Kripto.sha256`. Prolog JavaScript ada di bagian awal `kompiler.mhd`. |
| Impor | Relatif terhadap berkas yang mengimpor. Isi modul disisipkan saat kompilasi dengan batas kedalaman 24. Pengimporan berulang dapat membuat lebih dari satu instans modul. |

Gunakan pengenal ASCII. Isi interpolasi harus berupa ekspresi satu baris. Angka mengikuti `Number` JavaScript dengan batas bilangan bulat aman ±(2⁵³−1). Anotasi tipe sederhana dibaca tanpa pemeriksaan statis penuh. `masukan()` membaca aliran masukan sampai akhir.

Gunakan CLI lengkap untuk profil inti, LLVM, generik berbatas dan sifat, tugas latar, `klien`, layanan web, GUI dan Akal. Jalur mandiri belum menyediakan seluruh pustaka bawaan dan belum menegakkan kontrak maupun izin. Batasi eksekusi pada sumber dan modul yang Anda percaya.

## Pustaka Alur

Jalur berikut berlaku untuk berkas yang disimpan di `examples/`. Dari akar proyek gunakan `"pustaka/Alur.mhd"`.

```mohede
impor "../pustaka/Alur.mhd" sebagai Alur
buat tugasProyek = [
    ["uji", ["sumber"]],
    ["sumber", []],
    ["panduan", []],
    ["rilis", ["uji", "panduan"]]
]
buat daftarUlang = Alur.terdampak(tugasProyek, ["uji"])
assert(daftarUlang.ok, daftarUlang.pesan)
cetak(join(daftarUlang.urutan, " -> "))

buat rute = Alur.jalurKritis(tugasProyek, {sumber: 2, uji: 5, panduan: 4, rilis: 1})
assert(rute.ok, rute.pesan)
cetak(rute.durasi, join(rute.jalur, " -> "))
```

Hasilnya `uji -> rilis` dan `8 sumber -> uji -> rilis`. Setiap langkah berbentuk `[nama, daftarPrasyarat]`. Periksa `ok` sebelum membaca hasil. `pesan` menerangkan prasyarat tak dikenal, duplikasi, siklus atau durasi yang tidak sah.

- `rencana(langkah)` mengurutkan pekerjaan. `gelombang` mengelompokkan pekerjaan yang dapat dilakukan bersamaan. `urutan` meratakan kelompok tersebut.
- `terdampak(langkah, berubah)` mengambil langkah yang berubah beserta semua pekerjaan yang bergantung padanya.
- `jalurKritis(langkah, durasi)` menghitung `mulai`, `selesai`, `jalur` dan `durasi`. Gunakan satuan waktu yang sama dan nilai nonnegatif. Perhitungan mengasumsikan pekerja tak terbatas dan tiap tugas dapat mulai segera setelah prasyaratnya selesai.

Lihat [implementasi](../pustaka/Alur.mhd) dan [contoh lengkap](../examples/34_alur.mhd).

## Pustaka Tabel

```mohede
impor "../pustaka/Tabel.mhd" sebagai Tabel
buat pesanan = Tabel.bacaCSV("id,barang\n001,\"Buku, biru\"\n", ",")
assert(pesanan.ok, pesanan.pesan)
cetak(pesanan.data[0].id)
buat balik = Tabel.tulisCSV(["barang", "id"], pesanan.data, ",")
assert(balik.ok, balik.pesan)
cetak(trim(balik.teks.ganti("\r\n", "\n")))
```

- `bacaCSV(sumber, pemisah)` mengembalikan `kolom` dan `data`. Semua sel berupa teks sehingga `001` tetap utuh. Pembaca menerima BOM di awal masukan, akhir baris CR, LF atau CRLF, nilai kosong, tanda kutip ganda yang digandakan dan baris baru dalam kutipan.
- `tulisCSV(kolom, data, pemisah)` mengambil kolom sesuai urutan yang diminta. Setiap baris harus memiliki nilai teks untuk seluruh kolom itu. Hasil `teks` memakai CRLF, termasuk setelah rekaman terakhir.
- Jika `ok` bernilai `salah`, baca `pesan` dan `rekaman`. Judul dihitung sebagai rekaman 1. Rekaman 0 menandakan masalah pada argumen. Satu rekaman bisa menempati beberapa baris fisik.

Kedua fungsi bekerja di memori. Pilih satu karakter pemisah selain tanda kutip, CR atau LF. Lihat [implementasi](../pustaka/Tabel.mhd) dan [contoh lengkap](../examples/35_tabel.mhd).

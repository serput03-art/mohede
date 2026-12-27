# Kompiler mandiri Mohede 3.4.0

[kompiler.mhd](../mohede_mandiri/kompiler.mhd) memuat pemindai, parser, pembangkit kode ES2022, penggerak perintah dan sumber pustaka dasar. Semua bagian ini dibangun ulang dari satu berkas. Hasilnya berjalan dengan [QuickJS](https://bellard.org/quickjs/) yang ditulis dalam C. Tidak perlu Python, kompiler C++, pustaka standar C++ atau Node.js. Node.js 22 ke atas juga dapat menjalankan hasilnya.

## Menjalankan program

Dari akar proyek, simpan contoh berikut dalam `halo.mhd`.

```mohede
tugas kuadrat(n) {
    kembalikan n * n
}
cetak("Ya'ahowu!", kuadrat(7))
```

Di Windows x64, jalankan pemasang dari PowerShell. Pemasang memeriksa SHA-256 [arsip QuickJS](https://bellard.org/quickjs/binary_releases/) dan menyimpan mesin di `bin/quickjs-mandiri/` dalam proyek. Folder proyek dapat berisi spasi. Jika sudah ada `qjs.exe` di PATH, peluncur juga bisa memakainya.

```powershell
.\peralatan\pasang-mandiri.ps1
.\mohede.cmd periksa halo.mhd
.\mohede.cmd jalan halo.mhd
.\mohede.cmd bangun halo.mhd -o bin/halo.cjs
.\bin\quickjs-mandiri\qjs.exe --std bin/halo.cjs
```

Di Linux atau macOS, pasang QuickJS dengan dukungan `--std`. Di Alpine Linux 3.23 paketnya bernama `quickjs`.

```sh
sh mohede.sh periksa halo.mhd
sh mohede.sh jalan halo.mhd
sh mohede.sh bangun halo.mhd -o bin/halo.cjs
qjs --std bin/halo.cjs
```

Hasilnya `Ya'ahowu! 49`. Perintah `periksa` memeriksa sintaks sumber dan hasil tanpa menjalankan program. `bangun` menulis kode ke berkas sementara sebelum menerbitkan keluaran, dan menolak penggantian benih. Modul yang diimpor ikut dalam hasil. Berkas data yang dibaca saat program berjalan harus tetap tersedia.

## Ulangi pengujian self-hosting

```sh
sh mohede.sh mandiri --uji
sh mohede.sh bangun mohede_mandiri/kompiler.mhd -o bin/satu.cjs
qjs --std bin/satu.cjs bangun mohede_mandiri/kompiler.mhd -o bin/dua.cjs
qjs --std bin/dua.cjs bangun mohede_mandiri/kompiler.mhd -o bin/tiga.cjs
cmp mohede_mandiri/benih.cjs bin/satu.cjs
cmp bin/satu.cjs bin/dua.cjs
cmp bin/dua.cjs bin/tiga.cjs
qjs --std bin/tiga.cjs jalan tests/mandiri.mhd
```

1. [benih.cjs](../mohede_mandiri/benih.cjs) adalah hasil kompilasi yang disimpan di Git agar orang bisa memulai tanpa alat versi lama.
2. Setiap generasi membaca kembali `kompiler.mhd` dan menghasilkan pengganti dirinya dengan seluruh perintah yang sama. `mandiri --uji` mencari sumber ini di samping kompiler yang dijalankan. Gunakan `bangun` dengan jalur sumber eksplisit jika memindahkan hasil ke folder lain.
3. [Dockerfile](https://github.com/serput03-art/mohede/blob/main/Dockerfile) menghapus benih sebelum generasi kedua dan menghapus generasi pertama sebelum generasi ketiga. Image akhir hanya menerima hasil terakhir beserta sumber untuk pengujian ulang, pustaka, contoh dan peluncur. QuickJS mengeksekusi JavaScript yang dihasilkan.
4. Pengujian di `tests/mandiri.mhd` menjalankan kode lain dengan kompiler baru. Cakupannya meliputi CSV, graf, daftar, Unicode, JSON, waktu, regex, variabel lingkungan dan SHA-256.

### Buktikan bahwa perubahan sumber ikut diwariskan

Jalankan [uji perubahan sintaks](../tests/ubah_kompiler.mhd) dari akar proyek di Windows dengan `.\mohede.cmd jalan tests/ubah_kompiler.mhd` atau di Linux dan macOS dengan `sh mohede.sh jalan tests/ubah_kompiler.mhd`.

Uji ini membuat salinan kompiler dan menambahkan kata `wartakan` sebagai padanan `tulis` hanya dalam salinan itu. Kompiler awal harus menolak `wartakan "Ya'ahowu!", 6 * 7`. Setiap generasi berikutnya harus mengompilasi program tersebut dan menghasilkan `Ya'ahowu! 42`. Hasil generasi pertama harus berbeda dari berkas awal dan identik dengan dua hasil berikutnya. Sumber asli diperiksa lagi di akhir.

Secara lokal, dua berkas uji disimpan di `bin/ubah-<waktu>/` untuk diperiksa. GitHub Actions memakai direktori sementara dalam kontainer tanpa jaringan dan memasang repositori hanya-baca.

### Batas antara bahasa dan mesin

`sumberDasar` adalah teks Mohede yang diparsing dan dikompilasi bersama program. Bagian `prolog` dan `penutup` di `kompiler.mhd` berisi templat JavaScript untuk target ES2022, termasuk operasi nilai, representasi kelas dan penghubung ke layanan mesin. Pustaka [Alur](../pustaka/Alur.mhd) dan [Tabel](../pustaka/Tabel.mhd) merupakan modul Mohede biasa.

### Kompatibilitas

Untuk menjalankan kompiler yang sama di Node.js, gunakan `node mohede_mandiri/benih.cjs jalan halo.mhd`. Tanpa argumen, benih membaca jalur sumber dari satu baris masukan dan mengirim kode ke keluaran standar. Penggerak lama `peralatan/mandiri.cjs` dan VM C++ disimpan untuk menguji kompatibilitas hasil.

```sh
node --test tests/mandiri.test.cjs tests/mandiri-murni.test.cjs
python -m unittest discover -s tests -p test_v340.py -v
python peralatan/uji_pustaka.py
```

Perintah terakhir memakai VM yang sudah dibangun dan membandingkan 100 tabel serta 100 graf pada mesin kompatibilitas dan Node.js.

## Batas bahasa

| Bagian | Dukungan jalur mandiri |
|---|---|
| Nilai | `benar`, `salah`, `kosong`, angka desimal, biner, oktal dan heksadesimal, teks UTF-8, daftar dan peta |
| Ekspresi | Operasi aritmetika, perbandingan isi daftar dan peta, indeks negatif, `dan` dan `atau` dengan evaluasi singkat, `??` dan ternari |
| Pernyataan | `buat`, `tetap`, `tugas`, lambda, rekursi, percabangan, perulangan, `coba` dan `tangkap`, sebagian Gaya Kertas dan `cocokkan` |
| Objek dan modul | `kelas`, `baru`, `warisi`, `ini`, `induk`, `komponen` dan `impor "lokal.mhd" sebagai Nama` |
| Runtime | Daftar, teks, peta, `cetak`, `masukan`, `Berkas` (teks, JSON, env dan ada), `JSON`, `Waktu` (ms, sekarang, ukur), `Regex` (sintaks ECMAScript, pengganti literal) dan `Kripto.sha256` untuk teks UTF-8. |
| Impor | Relatif terhadap pengimpor. Jalur `.` dan `..` dinormalisasi. Satu instans per jalur, penolakan siklus dan batas kedalaman 48. |

Gunakan pengenal ASCII. Isi interpolasi harus berupa ekspresi satu baris. Angka mengikuti `Number` JavaScript dengan batas bilangan bulat aman ±(2⁵³−1). Anotasi tipe sederhana dibaca tanpa pemeriksaan statis penuh. `masukan()` membaca satu baris di QuickJS. Di Node.js aliran dibaca sampai akhir.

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

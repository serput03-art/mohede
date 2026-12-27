# Kode Mohede di GitHub

Berkas program Mohede memakai ekstensi `.mhd`. Baca [kompiler](../mohede_mandiri/kompiler.mhd), pustaka [Alur](../pustaka/Alur.mhd) dan [Tabel](../pustaka/Tabel.mhd), atau mulai dari [program pembuka Docker](../kontainer/halo.mhd). [Tata bahasa TextMate](../vscode-mohede/syntaxes/mohede.tmLanguage.json) memakai nama `Mohede` dan cakupan `source.mohede` untuk VS Code.

## Mengapa panel Languages bisa kosong?

GitHub menghitung bahasa dengan [Linguist](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-repository-languages). Saat 3.4.0 diterbitkan, daftar [languages.yml](https://github.com/github-linguist/linguist/blob/main/lib/linguist/languages.yml) belum memuat Mohede. [Aturan Linguist](https://github.com/github-linguist/linguist/blob/main/docs/overrides.md) menjelaskan bahwa pengaturan repositori hanya dapat memilih bahasa yang sudah dikenal.

[.gitattributes](../.gitattributes) mengaktifkan perhitungan hanya untuk `.mhd` dan menetapkan nama Mohede untuk ekstensi ini. Akibatnya, panel dapat kosong sampai GitHub mendukung Mohede. Kode Python untuk kompatibilitas, mesin C++ dan JavaScript untuk editor serta hasil kompilasi tetap tersedia di repositori.

## Hitung berkas dengan Mohede

Dari akar klona Git, jalankan salah satu perintah berikut setelah [memasang QuickJS](mandiri.md).

```powershell
git ls-files | .\mohede.cmd jalan peralatan/statistik.mhd
```

```sh
git ls-files | sh mohede.sh jalan peralatan/statistik.mhd
```

Atau gunakan Docker dengan folder proyek hanya-baca.

```sh
git ls-files | docker run --rm -i --network none --read-only --mount "type=bind,source=$PWD,target=/kerja,readonly" mohede/mohede:3.4.0-mandiri run peralatan/statistik.mhd
```

[statistik.mhd](../peralatan/statistik.mhd) memeriksa tata bahasa editor dan menghitung setiap jalur satu kali. Versi mandiri mencatat 77 berkas, termasuk salinan contoh di situs. Pemeriksaan kedua menghitung semua berkas yang dilacak di `mohede_mandiri/` dan `pustaka/` kecuali `benih.cjs`, artefak yang kesamaannya diperiksa dengan `cmp`. Kelima berkas sumber berekstensi `.mhd`. Perhitungan ini tidak memeriksa bahasa di dalam literal teks seperti templat kode JavaScript. Angka ini menghitung berkas fisik dalam satu repositori. GitHub memakai ukuran kode dalam byte untuk panel Languages.

## Menuju dukungan bawaan

Untuk ekstensi yang muncul berkali-kali dalam satu proyek, [pedoman penerimaan Linguist](https://github.com/github-linguist/linguist/blob/main/CONTRIBUTING.md#language-extension-and-filename-usage-requirements) mensyaratkan sedikitnya 2.000 berkas yang terindeks dalam setahun terakhir, tersebar di berbagai akun dan repositori publik. Fork dikecualikan. Pengelola dapat mengabaikan akun yang mendominasi hasil.

Jika Anda memakai Mohede untuk membuat alat, aplikasi, atau materi belajar terbuka, terbitkan sumber asli dan perintah untuk menjalankannya. Saat menyiapkan usulan ke Linguist, periksa [hasil pencarian .mhd](https://github.com/search?q=path%3A%2F%5C.mhd%24%2F+NOT+is%3Afork&type=code) secara manual untuk menyisihkan berkas format lain. Sertakan contoh yang mewakili beberapa proyek beserta tata bahasa dan izin penggunaannya. Keputusan penerimaan berada pada pengelola Linguist.

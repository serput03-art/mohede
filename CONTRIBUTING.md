# Berkontribusi ke Mohede

Jika menemukan masalah, [buka issue](https://github.com/serput03-art/mohede/issues/new) dengan contoh `.mhd` terkecil yang bisa mengulanginya. Sertakan versi Mohede, sistem operasi, perintah, keluaran yang Anda harapkan dan keluaran sebenarnya. Hapus data pribadi, token dan isi berkas konfigurasi lokal.

## Mulai dari sumber 3.4.0

Pasang [QuickJS](docs/mandiri.md) dengan dukungan `--std`. Di Windows, setelah mengunduh repositori, jalankan `.\peralatan\pasang-mandiri.ps1` dari PowerShell dan ganti `sh mohede.sh` dengan `.\mohede.cmd`.

Gunakan tombol **Fork** di GitHub. Ganti `NAMA_ANDA` dengan akun pemilik fork lalu buat cabang kerja.

```sh
git clone https://github.com/NAMA_ANDA/mohede.git
cd mohede
git switch -c perbaikan/contoh
sh mohede.sh mandiri --uji
sh mohede.sh jalan tests/mandiri.mhd
```

Jika fork Anda tertinggal, gunakan **Sync fork** di GitHub sebelum mengunduhnya. Untuk mencoba contoh tanpa memasang alat kompilasi di komputer, ikuti [panduan Docker](docs/docker.md).

Kami juga menyambut contoh proyek nyata dalam Mohede. Sertakan cara menjalankan berkas `.mhd` dan keluaran yang diharapkan. [Panduan GitHub Linguist](docs/linguist.md) menjelaskan bagaimana penggunaan di berbagai proyek dapat membantu pengenalan bahasa.

Untuk menguji kompatibilitas Node.js 22 atau lebih baru, jalankan `node --test tests/mandiri.test.cjs tests/mandiri-murni.test.cjs`. Python 3.10+ dengan pustaka standar menjalankan CLI lengkap. Siapkan GCC dan G++ yang mendukung C++23, beserta binutils, untuk membangun VM dan menjalankan rangkaian pengujian native.

## Pilih area kerja

| Ingin mengubah | Mulai dari | Periksa dengan |
|---|---|---|
| Sintaks yang dapat dikompilasi sendiri | [kompiler.mhd](mohede_mandiri/kompiler.mhd) | [Uji Node](tests/mandiri.test.cjs) dan [uji paritas](tests/test_v340.py) |
| Graf dependensi atau CSV | [Alur](pustaka/Alur.mhd) dan [Tabel](pustaka/Tabel.mhd) | [Contoh 34](examples/34_alur.mhd) dan [35](examples/35_tabel.mhd) |
| Interpreter dan mesin native | [Interpreter](mohede/interpreter.py), [transpiler C++](mohede/transpiler.py) dan [VM](native_cli/) | Jalankan contoh yang sama pada setiap mesin yang mendukung fitur |
| Profil inti | [Pemeriksa](mohede/inti_checker.py), [kompilator](mohede/inti_compiler.py) dan [LLVM](mohede/llvm_backend.py) | [Contoh 33](examples/33_borrow_llvm.mhd) dan pengujian `test_v30_*` |
| Bantuan editor | [LSP](mohede/lsp.py) dan [ekstensi](vscode-mohede/) | [Diagnostik dan pelengkapan](tests/test_v3.py) |

Contoh kontribusi pertama yang berguna adalah menambah kasus pembacaan CSV berisi Unicode, memeriksa pesan untuk impor melingkar atau memperluas [matriks dukungan](docs/mandiri.md) dengan contoh yang bisa diulang.

## Mengubah kompiler mandiri

Edit `mohede_mandiri/kompiler.mhd`. Tambahkan uji yang gagal untuk kasus yang ingin diperbaiki. Bangun VM dari sumber dan perbarui `benih.cjs` melalui VM setelah uji dua generasi berhasil. Sertakan perubahan sumber dan benih hasil kompilasi dalam commit yang sama. Perlakukan `benih.cjs` sebagai hasil penerjemahan otomatis.

Pada Windows gunakan PowerShell dari akar proyek.

```powershell
.\native_cli\build_cli.ps1
.\bin\mohede.exe mandiri --tanpa-python --uji -o mohede_mandiri/benih.cjs
node --test tests/mandiri.test.cjs
```

Pada Linux dan macOS, bangun VM lokal dengan C++23.

```sh
mkdir -p bin
c++ -O3 -std=c++23 -pthread native_cli/mohede_main.cpp -o bin/mohede
bin/mohede mandiri --tanpa-python --uji -o mohede_mandiri/benih.cjs
node --test tests/mandiri.test.cjs
```

## Sebelum mengirim perubahan

- Gunakan nama Bahasa Indonesia. Periksa [kata kunci](mohede/lexer.py) terlebih dahulu.
- Sertakan uji yang membuktikan perbaikan. Bandingkan hasil interpreter dengan program yang benar-benar dijalankan setelah kompilasi. Jika suatu fitur belum tersedia di transpiler C++, laporkan `UnsupportedFeature` dengan pesan yang menjelaskan batasnya.
- Untuk fitur bahasa, perbarui mesin, ekstensi VS Code, dokumentasi, contoh dan tes sesuai [AGENTS.md](AGENTS.md). Kemas ekstensi dari folder `vscode-mohede` dengan `npx --yes @vscode/vsce package`.
- Jalankan pemeriksaan berikut dari akar proyek. Di Windows ganti `bin/mohede` dengan `.\bin\mohede.exe`. Untuk mesin tanpa layar, atur `MOHEDE_HEADLESS=1`.

```sh
python mohede.py version
bin/mohede versi
node --test tests/mandiri.test.cjs
python peralatan/uji_pustaka.py
python -m unittest discover -s tests -v
node --check vscode-mohede/extension.js
node --check vscode-mohede/languageData.js
python mohede.py bench --cepat
python mohede.py bench --sistem
git diff --check
```

Kirim cabang kerja ke fork dan buka pull request dengan cabang tujuan `serput03-art/mohede` → `main`. Jelaskan langkah reproduksi, perubahan perilaku, hasil pengujian dan bagian yang belum diuji. Pisahkan perbaikan yang tidak berkaitan agar setiap perubahan mudah ditinjau.

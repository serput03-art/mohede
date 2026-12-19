# Membuat APK gim Mohede yang bisa dimainkan luring

Dari akar repositori, jalankan perintah ini untuk mengemas contoh sepak bola.

```powershell
python mohede.py build examples/bola/utama.mhd --format apk -o dist/MohedeFC/MohedeFC.apk
```

Pengemas menyertakan halaman HTML hasil kompilasi sebagai `assets/index.html`. Android membuka halaman itu di WebView layar penuh dalam orientasi mendatar. APK berdiri sendiri, tidak meminta izin Android dan tidak membutuhkan server, akun, Python atau APK game lain. Simpan model, suara, gaya dan skrip di dalam halaman. Tautan jaringan dan navigasi ke halaman lain diblokir.

## Persiapan mesin pengembang

- Gunakan Python 3.10+ dan JDK dengan `java`, `javac` serta `keytool` di `PATH` atau `JAVA_HOME`.
- Pasang Android SDK Platform API 30 atau lebih baru dan Build Tools yang menyediakan `aapt2`, `zipalign`, `lib/d8.jar` dan `lib/apksigner.jar`. Kombinasi yang diuji memakai JDK 21, Platform 37 dan Build Tools 36.0.0.
- Jika SDK berada di lokasi khusus, arahkan `ANDROID_HOME` ke folder yang memuat `platforms` dan `build-tools`. Pengemas memilih versi stabil tertinggi dari masing-masing folder dan memakai nomor API platform sebagai target.

Contoh pengaturan PowerShell untuk lokasi standar Windows berikut bersifat opsional.

```powershell
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
```

Setelah SDK dan JDK terpasang, build dapat dijalankan tanpa akses internet. Proses ini tidak memerlukan Gradle atau paket Python pihak ketiga.

## Identitas dan kunci

Contoh [Mohede FC](../examples/bola/utama.mhd) memakai dua deklarasi berikut.

```mhd
buat judul = "Mohede FC"
buat identitas = "id.mohede.sepakbola"
```

Berikan identitas paket berbeda untuk setiap gim agar pemasangan aplikasi baru tidak menggantikan aplikasi terdahulu. Setiap bagian nama harus dimulai huruf Latin, lalu boleh memuat huruf, angka atau garis bawah. Pisahkan setidaknya dua bagian dengan titik.

Pengemas membuat kunci uji dan sandi lokal di `~/.mohede/kunci-android/` pada build pertama. Keduanya perlu dijaga bersama di luar repositori. Build berikutnya menggunakan pasangan yang sama agar Android dapat mengenali pembaruan. Build melalui akun pengguna lain menggunakan kunci berbeda. APK ini untuk pengujian pribadi dengan versi 1.0 dan kode versi 1. Sebelum distribusi publik, siapkan alur rilis dengan pengelolaan kunci dan versi tersendiri.

## Memeriksa hasil

Setiap build memverifikasi tanda tangan sebelum menerbitkan berkas tujuan. Perintah tambahan ini berlaku untuk Build Tools 36.0.0 di Windows.

```powershell
$alat = "$env:LOCALAPPDATA\Android\Sdk\build-tools\36.0.0"
$apk = "dist\MohedeFC\MohedeFC.apk"
java -jar "$alat\lib\apksigner.jar" verify --verbose --print-certs $apk
& "$alat\aapt2.exe" dump badging $apk
& "$alat\zipalign.exe" -c 4 $apk
python -m unittest discover -s tests -p test_apk_gim3d.py -v
```

Periksa nama paket, judul dan ikon di keluaran `aapt2`. Tidak ada baris `uses-permission`. Uji integrasi membuat APK terpisah di direktori sementara dan tidak memasang aplikasi ke ponsel.

## Uji di Android

Perangkat memerlukan Android 7.0 (API 24) atau lebih baru, OpenGL ES 3.0, GPU yang mendukung WebGL 2 serta Android System WebView yang cukup baru untuk JavaScript hasil kompilasi. Versi Android saja tidak menjamin ketersediaan WebGL 2.

Untuk memeriksa permainan luring, pasang APK uji lalu buka pertama kali dalam mode pesawat. Periksa kontrol sentuh, suara setelah sentuhan pertama, putaran layar mendatar, dan jeda ketika berpindah aplikasi. Uji juga buka ulang jika gim menyimpan preferensi di `localStorage`. Pemeriksaan tanda tangan dan isi arsip tidak menguji tampilan atau laju bingkai pada GPU perangkat.

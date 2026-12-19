# Membuat gim 3D luring dengan Pentas3D

Mulai dari [bola yang dapat melompat](../examples/27_pentas.mhd). Di direktori proyek, jalankan perintah berikut.

```powershell
python mohede.py build examples/27_pentas.mhd --format gim3d
```

Buka `examples/27_pentas.html` dengan peramban yang mendukung WebGL 2. Klik, sentuh layar, atau tekan spasi ketika bola berada di lantai. HTML sudah memuat perender Three.js, Pentas3D, kode gim, dan aset yang disertakan. Permainan dapat dijalankan tanpa server, Python, atau koneksi internet.

## Gim pertama

Simpan contoh ini sebagai `kubus.mhd`. Bangun dengan `python mohede.py build kubus.mhd --format gim3d`. Tahan panah kiri atau kanan untuk menggeser kubus yang berputar.

```mhd
buat judul = "Kubus Senja"
buat identitas = "id.mohede.kubussenja"
buat antarmuka = "<div style='position:fixed;top:1em;left:1em'>Geser dengan ← →</div>"
buat permainan = klien {
    buat dunia = Pentas3D.buka({langit: "#212949"})
    buat kubus = dunia.kotak(2, 2, 2, "#ffc857")
    dunia.pandang(0, 3, 8, 0, 0, 0)

    tugas gerak(dt) {
        kubus.rotation.y += dt
        jika dunia.tombol("ArrowLeft") { kubus.position.x -= 3 * dt }
        jika dunia.tombol("ArrowRight") { kubus.position.x += 3 * dt }
    }
    dunia.mulai(gerak)
}
```

Dengan `-o hasil/kubus.html`, hasil masuk ke folder `hasil`. Tanpa `-o`, hasil disimpan di sebelah berkas sumber.

### Bagian program

Di tingkat terluar, deklarasikan nilai dengan `buat` atau `tetap` dan gunakan `impor` dengan alias. Nilai yang diperbolehkan berupa teks, blok `klien`, daftar, atau referensi ke nilai yang sudah dideklarasikan. Letakkan logika yang dijalankan di perangkat pemain di dalam `klien`. Kompilator menerjemahkannya ke JavaScript.

| Nama | Fungsi |
|---|---|
| `permainan` | Wajib. Satu blok `klien` atau daftar blok yang dijalankan berurutan. |
| `judul` | Judul halaman dan nama aplikasi Android. Bawaan mengikuti nama berkas tanpa ekstensi. |
| `identitas` | Nama paket Android. Bawaan `id.mohede.permainan`. Beri setiap gim identitas berbeda agar dapat dipasang berdampingan. |
| `antarmuka` | HTML opsional setelah kanvas `#panggung` dan sebelum skrip. Gunakan `position:fixed` untuk menaruh elemen di depan kanvas layar penuh. |

Untuk memecah berkas, simpan tema di `tema.mhd`, dalam folder yang sama dengan berkas utama.

```mhd
buat kode = klien {
    window.temaGim = {langit: "#121d39", benda: "#e59856"}
}
```

Gunakan tema itu di `utama.mhd`. Setiap blok memiliki lingkup sendiri. Nilai yang dibagikan antarblok dalam contoh ini disimpan di `window.temaGim`.

```mhd
impor "tema.mhd" sebagai Tema
buat adegan = klien {
    buat dunia = Pentas3D.buka({langit: window.temaGim.langit})
    dunia.bola(1.5, window.temaGim.benda)
    dunia.mulai()
}
buat permainan = [Tema.kode, adegan]
```

Jalur impor relatif terhadap berkas yang mengimpor. Modul `.mhd` atau `.ns` harus berada di folder sumber utama atau subfoldernya. Hindari impor melingkar. Untuk contoh beberapa modul, lihat [gim sepak bola](../examples/bola/utama.mhd).

### Aset lokal

Sertakan aset dari direktori kerja dengan `--aset nama=jalur`. Nama harus unik, diawali huruf Latin lalu boleh berisi huruf Latin, angka, dan garis bawah.

```powershell
python mohede.py build utama.mhd --format gim3d --aset ikon=gambar/tim.png --aset bunyi=suara/gol.ogg
```

Di dalam `klien`, `asetGim.ikon` dan `asetGim.bunyi` berisi URL data siap pakai. Misalnya, jika `antarmuka` memuat `<img id='logo'>`, tulis `pilih("#logo").src = asetGim.ikon`. Halaman membatasi koneksi jaringan. Gunakan aset lokal yang boleh Anda sertakan. Hasil HTML berisi salinan aset dalam Base64 sehingga ukuran berkas bertambah.

### APK Android

```powershell
python mohede.py build examples/27_pentas.mhd --format apk -o hasil/pantulan.apk
```

Pengemasan memerlukan JDK, Android SDK Build Tools, dan SDK Platform API 30 atau lebih baru. Jika SDK berada di luar lokasi standar, atur `ANDROID_HOME` ke direktori SDK. Paket uji menyimpan halaman di dalam APK, menampilkannya melalui WebView lanskap, dan tidak meminta izin internet. Perangkat perlu Android API 24 ke atas, OpenGL ES 3, dan WebView yang mendukung WebGL 2 serta JavaScript modern. Kunci uji lokal disimpan di `~/.mohede/kunci-android`. Simpan folder itu secara pribadi untuk menandatangani pembaruan uji dari mesin yang sama.

## Acuan Pentas3D

`Pentas3D.buka(opsi)` mengembalikan dunia. Semua opsi boleh dihilangkan. Panggil `Pentas3D.buka()` untuk memakai nilai bawaan.

| Opsi | Bawaan | Efek |
|---|---|---|
| `kanvas` | `"panggung"` | ID tanpa tanda `#` atau elemen kanvas. Ukuran mengikuti lebar dan tinggi CSS. |
| `langit` | `0x98d7ff` | Warna latar. Nilai `kosong` membuat latar transparan. |
| `sudut` | `50` | Sudut pandang vertikal kamera dalam derajat. |
| `dekat`, `jauh` | `0.05`, `1000` | Rentang jarak tampak kamera dengan `0 < dekat < jauh`. |
| `dpr` | `1.5` | Batas atas rasio piksel terhadap piksel CSS. Coba `1` pada perangkat yang lambat. |
| `antialias` | `benar` | Penghalusan tepi saat membuat perender. |
| `cahaya` | `benar` | Tambahkan cahaya langit dan matahari. |
| `bayangan` | `salah` | Aktifkan peta bayangan, termasuk untuk bentuk yang dibuat melalui dunia. |
| `subLangkah` | `1` | Bagilah setiap langkah fisika menjadi 1–16 bagian, misalnya `4` untuk benda cepat. Waktu komputasi naik. |

### Adegan, bentuk, dan kamera

Dalam tabel berikut, `d` adalah hasil `Pentas3D.buka()`. Sumbu Y menunjuk ke atas. Kamera awal berada di `(0, 3, 8)` dan memandang pusat dunia. Bentuk dan kelompok otomatis masuk ke `d.adegan`. Nilai warna dapat berupa angka heksadesimal atau teks seperti `"#ffcc00"`.

| Panggilan | Hasil |
|---|---|
| `d.kotak(lebar, tinggi, tebal, warna)` | Balok dengan pusat di titik asal. |
| `d.bola(radius, warna)` | Bola. |
| `d.tabung(radius, tinggi, warna)` | Silinder tegak di sumbu Y. |
| `d.model(teksOBJ, warna)` | Model lokal dari **isi teks** Wavefront OBJ. Baca titik `v` dan sisi cembung `f`, termasuk indeks negatif. Normal dihitung ulang. Tekstur dan bahan eksternal diabaikan. |
| `d.kelompok()` | Kelompok yang dapat digerakkan bersama. Gunakan `grup.add(obj)` untuk memindahkan objek ke dalamnya. |
| `d.posisi(obj, x, y, z)` | Tetapkan posisi lokal dan kembalikan objek. |
| `d.putar(obj, x, y, z)` | Tetapkan rotasi lokal absolut dalam **radian** dan kembalikan objek. |
| `d.pandang(x, y, z, tx, ty, tz)` | Tempatkan kamera di `(x, y, z)` menghadap titik `(tx, ty, tz)`. |
| `d.bidik(x, y)` | Lempar sinar dari kamera melalui koordinat layar `clientX` dan `clientY`. Hasil terdekat memuat `object`, `point`, dan `distance`. Jika meleset, hasilnya `kosong`. |

Gunakan `d.adegan`, `d.kamera`, `d.perender`, `d.cahayaLangit`, dan `d.matahari` untuk pengaturan Three.js langsung. Dua cahaya bernilai `kosong` bila `cahaya` dimatikan. `Pentas3D.objek("Vector3", 1, 2, 3)` membuat vektor melalui konstruktor publik Three.js. Objek yang Anda buat sendiri melalui `Pentas3D.objek` harus dimasukkan dengan `d.adegan.add(obj)` jika ingin ditampilkan.

### Putaran gim dan input

`d.mulai(langkah, gambar)` memulai satu putaran dan menggantikan putaran sebelumnya. Kedua fungsi bersifat opsional.

1. `langkah(dt)` memperbarui logika dengan `dt` tetap 1/60 detik, lalu mesin menggerakkan benda fisika. Gunakan kecepatan per detik dikali `dt`. Maksimal enam langkah susulan per bingkai agar gim yang lama di latar tidak mengejar seluruh waktu hilang.
2. `gambar(alfa, delta)` dipanggil sekali sebelum merender. `alfa` adalah sisa pecahan langkah untuk interpolasi dan `delta` adalah selang bingkai dalam detik, dibatasi 0,1.
3. Perender menggambar adegan. Untuk adegan diam atau putaran buatan sendiri, gunakan `d.gambar()` secara langsung.

`d.tombol("KeyW")` memeriksa kode tombol yang sedang ditekan. Untuk penunjuk dan sentuhan, gunakan `dengar` di dalam blok `klien`.

```mhd
dengar("#panggung", "pointerdown", tugas(e) {
    buat kena = d.bidik(e.clientX, e.clientY)
    jika kena != kosong { kena.object.material.color.set("#ffd200") }
})
```

`d.henti()` menghentikan putaran. `d.hapus(obj)` melepas satu objek beserta turunannya, badan fisika, geometri, dan bahan. Gunakan `d.hapus(obj, salah)` bila geometri atau bahan masih dipakai objek lain. `d.tutup()` menghentikan putaran, melepas pengendali bawaan, dan membuang sumber daya adegan serta perender. Kelola sendiri tekstur dan pendengar tambahan buatan Anda.

### Fisika

`d.badan(obj, opsi)` memasukkan bola atau kotak ke simulasi. Benda harus menjadi anak langsung dari adegan. Gunakan kotak tanpa rotasi dan bola dengan skala seragam. Semua ukuran harus positif. `d.sentuh(a, b)` menguji irisan kedua bentuk, termasuk tanpa mendaftarkannya sebagai badan.

| Opsi badan | Bawaan | Arti |
|---|---|---|
| `massa` | `1` | Nilai nol membuat benda statis, misalnya lantai. |
| `pantul` | `0.35` | Nilai dari 0 hingga 1. Saat bertumbukan mesin menggunakan nilai terkecil dari kedua benda. |
| `gesek` | `0.25` | Koefisien gesekan saat bertumbukan, minimal nol. |
| `kecepatan` | `[0, 0, 0]` | Daftar komponen awal per detik dalam urutan X, Y, Z. |

Gunakan hasil `buat badan = d.badan(bola)` untuk mengatur `badan.kecepatan.y = 8` sewaktu melompat. Gravitasi awal adalah `(0, -9.81, 0)`. Atur `d.gravitasi.set(0, 0, 0)` untuk adegan tanpa gravitasi. `d.lepasBadan(obj)` mengeluarkan objek dari simulasi sambil mempertahankannya di adegan.

`d.fisika(dt)` menjalankan simulasi manual. `d.mulai` sudah memanggilnya otomatis. Mesin menyaring pasangan dengan menyapu rentang sumbu X lalu menyelesaikan irisan dan impuls linear. Deteksi bersifat diskret sehingga benda cepat masih bisa menembus permukaan tipis. Perbesar `subLangkah` atau tebalkan penghalang bila diperlukan. Mesin ini belum menyimulasikan torsi, sendi, atau tumbukan permukaan model OBJ.

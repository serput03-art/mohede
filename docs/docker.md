# Mohede 3.4.0 di Docker

[mohede/mohede](https://hub.docker.com/r/mohede/mohede) adalah image publik yang diterbitkan oleh proyek Mohede. Pilih kontainer Linux di Docker Desktop atau gunakan Docker Engine di Linux. Docker memilih varian `linux/amd64` atau `linux/arm64` sesuai perangkat.

## Coba tanpa menyalin repositori

```sh
docker run --rm mohede/mohede:3.4.0
docker run --rm mohede/mohede:3.4.0 versi
docker run --rm mohede/mohede:3.4.0 mandiri --uji
```

Perintah pertama menjalankan [halo.mhd](../kontainer/halo.mhd). Program membaca durasi dari CSV memakai [Tabel](../pustaka/Tabel.mhd) dan menghitung jalur kritis dengan [Alur](../pustaka/Alur.mhd). Perintah terakhir mengompilasi [kompiler.mhd](../mohede_mandiri/kompiler.mhd) dua kali dan memeriksa kesamaan hasil. Cari pesan `Dua generasi identik`.

Tag `3.4.0` memilih versi ini. Tag `latest` mengikuti versi terbaru yang diterbitkan. Lihat daftar platform dan digest dengan `docker buildx imagetools inspect mohede/mohede:3.4.0`.

## Jalankan berkas sendiri

Simpan program ini sebagai `salam.mhd` dalam folder baru.

```mohede
tugas kuadrat(n) {
    kembalikan n * n
}

cetak(kuadrat(7))
```

Buka PowerShell atau Bash di folder tersebut. Pasang folder secara hanya-baca di `/kerja`. Berikan nama berkas relatif terhadap folder itu.

```sh
docker run --rm --network none --read-only --mount "type=bind,source=$PWD,target=/kerja,readonly" mohede/mohede:3.4.0 run salam.mhd
```

Hasilnya `49`. Kontainer dapat membaca seluruh folder yang Anda pasang. Gunakan folder khusus berisi sumber program dan modul yang diperlukan. Jika namanya memakai spasi, gunakan tanda kutip, misalnya `run "program saya.mhd"`.

## Coba pustaka dan kompiler

```sh
docker run --rm mohede/mohede:3.4.0 run /opt/mohede/examples/34_alur.mhd
docker run --rm mohede/mohede:3.4.0 run /opt/mohede/examples/35_tabel.mhd
docker run --rm --network none --read-only --tmpfs /tmp mohede/mohede:3.4.0 mandiri --uji -o /tmp/kompiler.cjs
```

Untuk menyimpan kode JavaScript hasil kompilasi di komputer, buat subfolder `hasil` yang dapat ditulis oleh pengguna kontainer (UID 1000). Jalankan dari folder `salam.mhd`. Perintah ini memberi akses tulis hanya pada subfolder yang dipasang di `/hasil`.

```sh
mkdir hasil
docker run --rm --network none --read-only --tmpfs /tmp --mount "type=bind,source=$PWD,target=/kerja,readonly" --mount "type=bind,source=$PWD/hasil,target=/hasil" mohede/mohede:3.4.0 mandiri --benih salam.mhd -o /hasil/salam.cjs
docker run --rm --network none --read-only --mount "type=bind,source=$PWD/hasil,target=/hasil,readonly" --entrypoint node mohede/mohede:3.4.0 /hasil/salam.cjs
```

## Dukungan dan batasan

- Image menjalankan CLI dan mesin virtual C++23 sebagai pengguna biasa. `run` hanya memakai mesin virtual di dalam image. Python dan kompiler C++ tidak disertakan di tahap akhir.
- `mandiri` menggunakan kompiler yang ditulis dalam Mohede dan Node.js 24. Lihat [cakupan sintaks](mandiri.md). Program yang membutuhkan modul khusus interpreter Python, antarmuka desktop, atau toolchain native memerlukan [instalasi lengkap](../README.md).
- Hasil yang disimpan di dalam kontainer hilang saat `--rm` menghapus kontainer. Untuk pengujian hanya-baca, arahkan keluaran kompiler ke `/tmp` dan pasang `--tmpfs /tmp`.

## Bangun dan uji dari kode sumber

Jalankan dari akar repositori dalam shell Linux. [Dockerfile](../Dockerfile) membangun biner pada tahap terpisah. [Pengujian](../kontainer/uji.sh) memeriksa keluaran, pengguna non-root, ketiadaan Python dan g++, pembacaan nama berkas dengan spasi serta penolakan program yang salah.

```sh
docker build -t mohede:uji .
sh kontainer/uji.sh mohede:uji
```

[GitHub Actions](../.github/workflows/docker.yml) menguji build pada runner x64 dan ARM64. Workflow ini hanya menguji kode. Penerbitan tag dilakukan oleh pengelola proyek.

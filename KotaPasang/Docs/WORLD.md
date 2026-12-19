# Teluk Ranu · satu kawasan 200 × 160 m

Pusat (0,0) di ruas bawah. X ke timur, Z ke selatan, tinggi Y. Di UE gunakan X = −100Z, Y = 100X, Z = 100Y dalam cm. Utara di atas.

```
                     LAUT   /   DERMAGA
               parkir  9 loket (0,−65)
                       │
             (0,−43)   └───────────────────┐ (68,−43)
                    portal −36             │
  PAGAR / LAUT        ramp              Jalan Pasar
  ════════════════ jembatan −8 ══════     │
                      ramp                 │
                    portal +20             │
              (0,27)   ┌───────────────────┘ (68,27)
             warung   van (0,49)
          (−10,51)    │
      kurir (−10,59)  │    PASAR SORE
```

Simpang dan pelataran bebas untuk memutar. Dua mulut ramp 14 m, ambang terpisah 56 m. Rute pasar melalui timur tetap kering. Barat dan timur dibatasi pagar serta bangunan. Laut, pulau, perahu dan crane di luar area permainan. Target tinggi mata 1,6 m, pintu minimal 2,2 m, ban radius 0,36 m, trotoar 12 cm. Uji kembali berdampingan dengan mannequin dan roda template saat UE tersedia.

![Denah dua jalur](PETA.svg)

## Penempatan dan sumber nilai

- [Titik.csv](../Data/Titik.csv) memuat lokasi interaksi, simpang, ramp dan dua kamera acuan dalam cm. Rotasi nol menghadap utara, positif ke timur. Jarak awal kurir ke van sekitar 14,1 m. Interaksi loket 2,3 m, pintu 2,6 m dan van 3,25 m, disertai pemeriksaan garis bebas.
- [Tapak.csv](../Data/Tapak.csv) memuat pusat dan ukuran 29 volume kotak untuk tata letak, diekspor dari aturan.mhd melalui uji Node. Tinggi tengah CSV dihitung dari dasar nominal nol. Tambahkan elevasi dasar lokal saat memasang tiang di tanjakan, trotoar atau bawah kolom. Gunakan volume sebagai panduan blockout. Permukaan jalan, ornamen dan jembatan sendiri terpisah di pelabuhan.mhd.
- Kemiringan setiap ramp 1,25 m dalam 15 m. Dasar datar 26 m pada elevasi −1,25 m. Ujung selatan Z 20 dan ujung utara Z −36. Jembatan melintang di Z −19,5 sampai 3,5 dengan bagian bawah 4,75 m. Kendaraan berukuran kira-kira 1,9 × 4,2 m dan tinggi 2,2 m. Kamera memakai uji ruang berkala dari titik pandang dan memendek dekat penghalang.
- [Pasang.csv](../Data/Pasang.csv) memakai sentimeter dari dasar ramp, bukan dari muka jalan. Siklus 256 detik terdiri atas Surut 78, Naik 24, Pasang 130 dan Turun 24. Kedalaman bergerak linier dari 2,5 sampai 92 cm. Ambang masuk ditutup mulai fase Pasang, dibuka saat Surut. Jika sudah bersinggungan dengan koridor sebelum penutupan, kurir atau van dapat keluar ke kedua sisi. Keluar dari van dibatasi kedalaman lokal 12 cm. Van diam di bagian rendah saat tertutup menerima peringatan sebelum dipulihkan. Jam permainan berhenti di menu.
- Van kinematik mengikuti permukaan. Tiga lingkaran mendekati bentuk badan, setir melunak pada kecepatan tinggi, rem mendahului mundur, dan aspal basah mengurangi kemampuan belok serta pengereman. Titik pemulihan diperbarui setelah bergerak lebih dari 4 m di lokasi kering yang ruangnya cukup. Kendaraan tunggal dan paket dipertahankan.
- Misi bergerak dari BelumDiambil ke DalamPengantaran lalu Selesai. Jam antar dimulai ketika paket diambil. Rute ditandai saat melintasi penampang Z −8 dan mengikuti lintasan terakhir jika pemain berbalik. UI menampilkan hasil dan memungkinkan eksplorasi tanpa akhir.

## Arah seni

Malam biru, warung hangat dan satu papan sian. Lampu portal dilengkapi palang dan petunjuk tertulis. Garis air, genangan, penanda kuning gudang dan pantulan lokal membantu membaca kondisi. Perahu bergoyang, kipas berputar dan permukaan air bergeser. Logam berkarat masih diwakili blok warna. Pedagang dan penerima memakai pose statis. Aset dan batas izin dicatat di [ASSETS.md](ASSETS.md).

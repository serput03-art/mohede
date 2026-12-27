"use strict";

/**
 * Data bahasa, IntelliSense, Hover, Signature Help & Real-Time Diagnostics Mohede v3.4.0.
 * Tanpa dependensi eksternal agar ringan di VS Code dan mudah diuji dengan Node.
 */

// ---------------------------------------------------------------------------
// Kata kunci utama Bahasa Indonesia v3-v4 (prioritas tertinggi pada auto-complete)
// ---------------------------------------------------------------------------
const KEYWORDS_ID = {
  sifat: {
    detail: "Kontrak metode untuk kelas",
    doc: "Deklarasikan metode wajib dan metode dengan implementasi bawaan.",
    insertText: "sifat ${1:Ringkas} {\n    tugas ${2:ringkas}(): teks\n}", isSnippet: true
  },
  terapkan: {
    detail: "Terapkan sifat pada kelas",
    doc: "Gunakan terapkan NamaSifat untuk NamaKelas untuk memenuhi kontrak metode.",
    insertText: "terapkan ${1:Ringkas} untuk ${2:Produk} {\n    $0\n}", isSnippet: true
  },
  buat: {
    detail: "Deklarasi variabel (v3)",
    insertText: "buat ${1:nama} = ${2:nilai}",
    isSnippet: true,
    doc: [
      "**`buat`** — Mendeklarasikan variabel baru yang nilainya dapat diubah.",
      "",
      "Mendukung anotasi tipe opsional (`teks`, `angka`, `logika`, `daftar`, `objek`).",
      "",
      "```mohede",
      "buat nama: teks = \"Budi\"",
      "buat skor = 0",
      "skor += 10",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `let`, `var`, `variabel`."
    ].join("\n")
  },
  tetap: {
    detail: "Deklarasi konstanta (v3)",
    insertText: "tetap ${1:NAMA} = ${2:nilai}",
    isSnippet: true,
    doc: [
      "**`tetap`** — Mendeklarasikan konstanta yang tidak dapat diubah atau didefinisikan ulang.",
      "",
      "```mohede",
      "tetap TAHUN_LAHIR: angka = 2002",
      "tetap PPN = 0.11",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `const`, `konstanta`."
    ].join("\n")
  },
  tugas: {
    detail: "Deklarasi fungsi / tugas (v3)",
    insertText: "tugas ${1:namaTugas}(${2:parameter}) {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`tugas`** — Mendefinisikan fungsi bernama maupun fungsi anonim/handler.",
      "",
      "Mendukung rekursi, parameter default di ekor, dan ekspresi panah (`=>`).",
      "",
      "```mohede",
      "tugas sapa(nama, salam = \"Halo\") {",
      "    kembalikan \"${salam}, ${nama}!\"",
      "}",
      "buat tambah = tugas(a, b) => a + b",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `fn`, `fungsi`, `func`, `function`."
    ].join("\n")
  },
  jika: {
    detail: "Percabangan kondisi",
    insertText: "jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`jika`** — Menjalankan blok kode apabila kondisi bernilai benar (*truthy*).",
      "",
      "```mohede",
      "jika nilai >= 90 {",
      "    cetak(\"A\")",
      "} selain jika nilai >= 80 {",
      "    cetak(\"B\")",
      "} selainnya {",
      "    cetak(\"C\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `if`."
    ].join("\n")
  },
  "selain jika": {
    detail: "Percabangan alternatif (else if)",
    insertText: "selain jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selain jika`** — Cabang kondisi alternatif setelah blok `jika`.",
      "",
      "```mohede",
      "} selain jika skor >= 60 {",
      "    cetak(\"Remedial\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `else if`."
    ].join("\n")
  },
  selainnya: {
    detail: "Cabang bawaan percabangan (else)",
    insertText: "selainnya {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selainnya`** — Cabang yang dijalankan jika semua kondisi `jika`/`selain jika` sebelumnya salah.",
      "",
      "```mohede",
      "jika aktif {",
      "    cetak(\"Aktif\")",
      "} selainnya {",
      "    cetak(\"Nonaktif\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias: `selain`, `else`."
    ].join("\n")
  },
  selain: {
    detail: "Awalan `selain jika` / alias `selainnya`",
    insertText: "selain jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selain`** — Dipakai dalam `selain jika kondisi { ... }` atau sebagai alias singkat `selainnya { ... }`.",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  selama: {
    detail: "Perulangan bersyarat (v3)",
    insertText: "selama ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selama`** — Mengulangi blok selama kondisi tetap bernilai benar.",
      "",
      "```mohede",
      "buat i = 0",
      "selama i < 10 {",
      "    i += 1",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias: `saat`, `while`."
    ].join("\n")
  },
  saat: {
    detail: "Perulangan bersyarat (alias `selama`)",
    insertText: "saat ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`saat`** — Alias untuk `selama` (`while`).",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  ulangi: {
    detail: "Perulangan ringkas N kali (v3)",
    insertText: "ulangi ${1:10} kali {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`ulangi N kali`** — Mengulangi blok kode tepat sebanyak `N` kali (`N >= 0`).",
      "",
      "```mohede",
      "ulangi 5 kali {",
      "    cetak(\"Halo Nusantara!\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  kali: {
    detail: "Pelengkap sintaks `ulangi N kali`",
    insertText: "kali {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`kali`** — Kata pelengkap wajib setelah jumlah pengulangan pada `ulangi N kali { ... }`.",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  "untuk setiap": {
    detail: "Perulangan koleksi v3",
    insertText: "untuk setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`untuk setiap <item> dari <koleksi>`** — Mengiterasi setiap elemen dalam daftar (`list`), karakter dalam `teks`, atau kunci dalam peta (`map`).",
      "",
      "```mohede",
      "buat buah = [\"apel\", \"jeruk\", \"mangga\"]",
      "untuk setiap b dari buah {",
      "    cetak(\"Buah: ${b}\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `for x in koleksi`."
    ].join("\n")
  },
  untuk: {
    detail: "Perulangan (`untuk setiap ... dari ...`)",
    insertText: "untuk setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`untuk`** — Memulai perulangan `untuk setiap item dari koleksi { ... }` atau perulangan gaya C `untuk (buat i = 0; i < 10; i++) { ... }`.",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `for`."
    ].join("\n")
  },
  setiap: {
    detail: "Pelengkap `untuk setiap item dari koleksi`",
    insertText: "setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`setiap`** — Dipakai bersama `untuk`: `untuk setiap item dari koleksi { ... }`.",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  dari: {
    detail: "Sumber iterasi pada `untuk setiap`",
    insertText: "dari ",
    isSnippet: false,
    doc: [
      "**`dari`** — Menentukan sumber koleksi pada `untuk setiap item dari koleksi` (juga alias operator keanggotaan `in`/`dalam`).",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  dalam: {
    detail: "Operator keanggotaan (`x dalam koleksi`)",
    insertText: "dalam ",
    isSnippet: false,
    doc: [
      "**`dalam`** — Memeriksa apakah elemen/kunci/subteks ada di dalam daftar, peta, atau teks.",
      "",
      "```mohede",
      "jika \"nama\" dalam data {",
      "    cetak(data.nama)",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** | Alias: `in`, `dari`."
    ].join("\n")
  },
  coba: {
    detail: "Blok penanganan error (v3)",
    insertText: "coba {\n\t$0\n} tangkap ${1:gagal} {\n\tcetak(\"Error: \\${${1:gagal}}\")\n}",
    isSnippet: true,
    doc: [
      "**`coba { ... } tangkap [pesan] { ... }`** — Menangkap error runtime secara aman agar program tidak berhenti mendadak.",
      "",
      "Nama variabel tangkapan bersifat opsional (`tangkap { ... }`).",
      "",
      "```mohede",
      "coba {",
      "    buat hasil = 10 / 0",
      "} tangkap gagal {",
      "    cetak(\"Tertangkap: ${gagal}\")",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  tangkap: {
    detail: "Penangkap error setelah blok `coba` (v3)",
    insertText: "tangkap ${1:gagal} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`tangkap`** — Menangani error yang terjadi di dalam blok `coba`. Variabel pesan error bersifat opsional.",
      "",
      "Dukungan native C++23: **Ya**."
    ].join("\n")
  },
  jalankan: {
    detail: "Konkurensi terstruktur: jalankan latar { ... } (v2.0)",
    insertText: "jalankan latar {\n\t$0\n}",
    isSnippet: true,
    doc: "**`jalankan latar { ... }`** — Blok dijalankan sebagai task latar; konteks terstruktur otomatis menunggu & membersihkan semua task saat blok/fungsi/program berakhir (tanpa leak). Sebagai ekspresi (`buat t = jalankan latar { ... }`) menghasilkan handle task (`.tunggu()`, `.selesai()`, `.hasil()`).\n\nNative C++23: **Ya** (`ns_jalankan_latar`, registry + join di akhir main)."
  },
  latar: {
    detail: "Bagian dari jalankan latar (v2.0)",
    insertText: "latar",
    isSnippet: false,
    doc: "**`latar`** — Penanda konkurensi terstruktur setelah `jalankan`."
  },
  syarat: {
    detail: "Pra-kondisi fungsi (Design-by-Contract, v2.0)",
    insertText: "syarat ${1:kondisi}",
    isSnippet: true,
    doc: "**`syarat <ekspresi>`** — Kontrak awal fungsi, dievaluasi sebelum badan berjalan; pelanggaran menghentikan panggilan dengan error jelas.\n\nNative C++23: **Ya**."
  },
  jamin: {
    detail: "Pasca-kondisi fungsi via hasil (v2.0)",
    insertText: "jamin ${1:hasil >= 0}",
    isSnippet: true,
    doc: "**`jamin <ekspresi>`** — Pasca-kondisi fungsi; variabel khusus `hasil` berisi nilai yang akan dikembalikan. Dievaluasi interpreter & wrapper native sebelum return."
  },
  izin: {
    detail: "Kapabilitas eksplisit (Zero-Trust, v2.0)",
    insertText: "izin(${1:murni}) ",
    isSnippet: true,
    doc: "**`izin(murni)` / `izin(berkas, jaringan)`** — Membatasi hak akses fungsi/blok: `murni` = tanpa I/O sama sekali. Akses Berkas/BasisData/jaringan/Jendela tanpa izin yang dideklarasikan ditolak runtime. Kapabilitas: `berkas`, `jaringan`, `basisdata`, `layanan`, `antarmuka`, `masukan`, `semua`."
  },
  reaktif: {
    detail: "Variabel turunan otomatis (v2.0)",
    insertText: "reaktif ${1:nama} = ${2:ekspresi}",
    isSnippet: true,
    doc: "**`reaktif nama = ekspresi`** — Variabel turunan ala spreadsheet: nilai dihitung ulang otomatis setiap variabel yang dirujuk expression berubah."
  },
  kekal: {
    detail: "Variabel persisten otomatis (v2.0)",
    insertText: "kekal ${1:nama} = ${2:nilai}",
    isSnippet: true,
    doc: "**`kekal nama = nilai`** — State aplikasi tersimpan transaksional (atomik) ke `.mohede-state/<nama>.json` pada setiap perubahan dan pulih otomatis saat program dijalankan ulang."
  },
  kompilasi: {
    detail: "Blok dieksekusi saat kompilasi (v2.0)",
    insertText: "kompilasi {\n\t$0\n}",
    isSnippet: true,
    doc: "**`kompilasi { ... }`** menghitung nilai sebelum program native dibuat. Compiler mandiri mendukung deklarasi tingkat atas berisi literal, daftar dan ekspresi angka tanpa referensi nama atau panggilan. Interpreter menjalankan blok pada baris deklarasi dalam scope yang sama."
  },
  gunakan: {
    detail: "Pakai paket lokal (v2.0)",
    insertText: "gunakan ${1:namaPaket}",
    isSnippet: true,
    doc: "**`gunakan [paket] <nama>`** — Memuat paket lokal dari `paket/<nama>` proyek (folder dengan `mohede.toml`/`utama.mhd` atau berkas `<nama>.mhd`), setara `impor`. Alias: `sebagai` untuk nama julukan."
  },
  asinkron: {
    detail: "Deklarasi fungsi async (v2.0.1)",
    insertText: "asinkron tugas ${1:nama}(${2:parameter}) {\n\t$0\n}",
    isSnippet: true,
    doc: "**`asinkron tugas f(...) { ... }`** — Fungsi async: panggilan langsung mengembalikan task (handle) tanpa memblokir pemanggil; nilainya diambil dengan `tunggu`. Terintegrasi `KlienHTTP.*Asinkron`, `Waktu.tidurAsinkron`, dan `Berkas.*Asinkron`.\n\nNative C++23: **Ya** (dijalankan via `ns_jalankan_latar` pada thread task)."
  },
  tunggu: {
    detail: "Tunggu task/async sampai selesai (v2.0.1)",
    insertText: "tunggu ${1:task}",
    isSnippet: true,
    doc: "**`tunggu <ekspresi>`** — Menunggu task `jalankan latar`/fungsi `asinkron` (atau menerima dari `saluran`) dan menghasilkan nilainya; nilai biasa diteruskan apa adanya."
  },
  kembalikan: {
    detail: "Keluar dari tugas/fungsi dengan nilai",
    insertText: "kembalikan ",
    isSnippet: false,
    doc: [
      "**`kembalikan [nilai]`** — Mengakhiri eksekusi `tugas`/`fungsi` dan mengembalikan nilai (atau `kosong` bila tanpa nilai).",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `return`."
    ].join("\n")
  },
  berhenti: {
    detail: "Hentikan perulangan (break)",
    insertText: "berhenti",
    isSnippet: false,
    doc: [
      "**`berhenti`** — Keluar segera dari perulangan (`selama`, `ulangi`, `untuk setiap`).",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `break`."
    ].join("\n")
  },
  lanjut: {
    detail: "Loncat ke iterasi berikutnya (continue)",
    insertText: "lanjut",
    isSnippet: false,
    doc: [
      "**`lanjut`** — Melewati sisa blok iterasi saat ini dan lanjut ke iterasi berikutnya.",
      "",
      "Dukungan native C++23: **Ya** | Alias lama: `continue`."
    ].join("\n")
  },
  benar: {
    detail: "Literal logika true",
    insertText: "benar",
    isSnippet: false,
    doc: "**`benar`** — Nilai boolean `true`.\n\nDukungan native C++23: **Ya** | Alias: `true`."
  },
  salah: {
    detail: "Literal logika false",
    insertText: "salah",
    isSnippet: false,
    doc: "**`salah`** — Nilai boolean `false`.\n\nDukungan native C++23: **Ya** | Alias: `false`."
  },
  kosong: {
    detail: "Literal nilai kosong (null)",
    insertText: "kosong",
    isSnippet: false,
    doc: "**`kosong`** — Nilai ketiadaan data (`null`).\n\nDukungan native C++23: **Ya** | Alias: `null`, `nil`."
  },
  jikaKosong: {
    detail: "Nilai cadangan saat operand kiri kosong (??)",
    insertText: "jikaKosong ",
    isSnippet: false,
    doc: "**`nilai jikaKosong cadangan`** atau **`nilai ?? cadangan`**. Mohede hanya menghitung cadangan jika nilai kiri `kosong`. Angka nol, `salah`, teks kosong dan daftar kosong tetap dipakai."
  },
  dan: {
    detail: "Operator logika AND (&&)",
    insertText: "dan ",
    isSnippet: false,
    doc: "**`dan`** — Operator logika AND dengan *short-circuit* (setara `&&`).\n\nDukungan native C++23: **Ya** | Alias: `and`, `&&`."
  },
  atau: {
    detail: "Operator logika OR (||)",
    insertText: "atau ",
    isSnippet: false,
    doc: "**`atau`** — Operator logika OR dengan *short-circuit* (setara `||`).\n\nDukungan native C++23: **Ya** | Alias: `or`, `||`."
  },
  bukan: {
    detail: "Operator negasi logika NOT (!)",
    insertText: "bukan ",
    isSnippet: false,
    doc: "**`bukan`** — Membalik nilai kebenaran (*negasi*, setara `!`).\n\nDukungan native C++23: **Ya** | Alias: `not`, `!`."
  },
  komponen: {
    detail: "Deklarasi komponen ber-state",
    insertText: "komponen ${1:NamaKomponen} {\n\tbuat ${2:data} = ${3:[]}\n\n\ttugas ${4:mulai}() {\n\t\t$0\n\t}\n}",
    isSnippet: true,
    doc: [
      "**`komponen`** — Wadah state dan tugas bisnis yang dapat diakses sebagai namespace (`NamaKomponen.anggota`).",
      "",
      "```mohede",
      "komponen Keranjang {",
      "    buat items = []",
      "    tugas tambah(nama, harga) { items.push({ nama, harga }) }",
      "}",
      "```",
      "",
      "Didukung interpreter dan CLI mandiri C++23. Alias lama `component`."
    ].join("\n")
  },
  modul: {
    detail: "Deklarasi modul inline",
    insertText: "modul ${1:NamaModul} {\n\ttetap ${2:VERSI} = ${3:1}\n\n\ttugas ${4:hitung}(${5:x}) {\n\t\t$0\n\t}\n}",
    isSnippet: true,
    doc: [
      "**`modul`** — Mengelompokkan fungsi utilitas dan konstanta dalam satu namespace inline.",
      "",
      "Didukung interpreter dan CLI mandiri C++23. Alias lama `module`."
    ].join("\n")
  },
  impor: {
    detail: "Muat file .mhd sebagai modul",
    insertText: "impor \"${1:file.mhd}\" sebagai ${2:Alias}",
    isSnippet: true,
    doc: [
      "**`impor \"path.mhd\" [sebagai Alias]`** — Memuat file `.mhd` lain (relatif terhadap file saat ini) menjadi namespace.",
      "",
      "```mohede",
      "impor \"helper_diskon.mhd\" sebagai Diskon",
      "cetak(Diskon.formatRupiah(150000))",
      "```",
      "",
      "Mode eksekusi: **Interpreter** | Alias lama: `import ... as ...`."
    ].join("\n")
  },
  sebagai: {
    detail: "Alias nama modul pada `impor`",
    insertText: "sebagai ",
    isSnippet: false,
    doc: "**`sebagai`** — Menentukan nama alias namespace pada `impor \"file.mhd\" sebagai Alias`.\n\nAlias lama: `as`."
  },
  tampilan: {
    detail: "Deklarasi komponen tampilan HTML deklaratif (v4.0)",
    insertText: "tampilan ${1:NamaKomponen}(${2:judul}) {\n\tTampilan.elemen(\"h3\", ${2:judul})\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`tampilan Nama(parameter...) { ... }`** — Mendefinisikan komponen UI deklaratif (v4.0).",
      "",
      "Setiap ekspresi string HTML di dalam blok `tampilan` otomatis digabungkan dan dikembalikan sebagai satu string HTML tanpa perlu operator `+` berulang atau `kembalikan`.",
      "",
      "```mohede",
      "tampilan KartuKarya(judul, kategori) {",
      "    Tampilan.wadah(",
      "        Tampilan.lencana(kategori) + Tampilan.elemen(\"h3\", judul),",
      "        { kelas: \"kartu-karya\" }",
      "    )",
      "}",
      "```",
      "",
      "Mode eksekusi: **Interpreter** (v4.0)."
    ].join("\n")
  },
  klien: {
    detail: "Blok skrip browser reaktif -> ES2022 JS (v4.0)",
    insertText: "klien {\n\tbuat ${1:hitung} = status(${2:0})\n\tefek(tugas() {\n\t\t$0\n\t})\n}",
    isSnippet: true,
    doc: [
      "**`klien { ... }`** — Ekspresi blok yang mentranspilasi kode Mohede ke ES2022 JavaScript terisolasi (IIFE) lengkap dengan micro-runtime reaktif untuk browser.",
      "",
      "Helper bawaan di dalam `klien { ... }`: `status(awal)` (`.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `efek(fn)`, `pilih(sel)`, `pilihSemua(sel)`, `dengar(target, event, fn)`, `ambilJSON(url, cb)`, dan `waktuZona(tz)`.",
      "",
      "```mohede",
      "buat skrip = klien {",
      "    buat klik = status(0)",
      "    buat lbl = pilih(\"#jumlah\")",
      "    efek(tugas() { jika lbl { lbl.textContent = teks(klik.ambil()) } })",
      "    dengar(\"#btn\", \"click\", tugas() { klik.ubah(tugas(n) => n + 1) })",
      "}",
      "res.html(Tampilan.halaman(\"App\", isi, { skrip: skrip }))",
      "```",
      "",
      "Mode eksekusi: **Transpiler AST → JS ES2022** (v4.0)."
    ].join("\n")
  },
  kelas: {
    detail: "Deklarasi kelas OOP modern tanpa parameter `self` (v1.1)",
    insertText: "kelas ${1:NamaKelas} {\n\ttugas baru(${2:nama}) {\n\t\tini.${2:nama} = ${2:nama}\n\t}\n\n\ttugas ${3:sapa}() {\n\t\t$0\n\t}\n}",
    isSnippet: true,
    doc: [
      "**`kelas Nama [warisi Induk] { ... }`** — Mendefinisikan kelas OOP bersih dengan field default, konstruktor `baru(...)`, pewarisan tunggal (`warisi`), referensi instance otomatis **`ini`**, dan proxy kelas induk **`induk`**.",
      "",
      "```mohede",
      "kelas Hewan {",
      "    tugas baru(nama) { ini.nama = nama }",
      "    tugas suara() { kembalikan \"${ini.nama} bersuara\" }",
      "}",
      "kelas Kucing warisi Hewan {",
      "    tugas suara() { kembalikan \"${ini.nama}: Meong!\" }",
      "}",
      "buat k = Kucing(\"Milo\")",
      "```",
      "",
      "Dukungan native C++23: **Ya** (v2.1.0) | Alias: `class`."
    ].join("\n")
  },
  warisi: {
    detail: "Pewarisan kelas OOP (`kelas Anak warisi Induk`, v1.1)",
    insertText: "warisi ",
    isSnippet: false,
    doc: "**`warisi`** — Menurunkan seluruh field & metode dari kelas induk ke kelas anak. Gunakan `induk.metode(...)` di dalam kelas anak.\n\nAlias: `extends`."
  },
  ini: {
    detail: "Referensi instance saat ini di dalam metode `kelas` (v1.1)",
    insertText: "ini.",
    isSnippet: false,
    doc: "**`ini`** — Terikat otomatis ke objek instance saat ini di dalam metode `kelas` (tidak perlu menulis parameter `self` berulang seperti di Python)."
  },
  induk: {
    detail: "Akses konstruktor/metode kelas induk (`induk.baru(...)`, v1.1)",
    insertText: "induk.",
    isSnippet: false,
    doc: "**`induk`** — Memanggil konstruktor atau metode dari kelas induk di dalam kelas turunan `warisi`.\n\nDukungan native C++23: **Ya** (v2.1.0)."
  },
  cocokkan: {
    detail: "Pencocokan pola ekspresif (`cocokkan x { pola ... => ... }`, v2.1.0)",
    insertText: "cocokkan ${1:nilai} {\n\tpola ${2:1} => ${3:\"satu\"}\n\tlainnya => ${4:\"lain\"}\n}",
    isSnippet: true,
    doc: [
      "**`cocokkan <ekspresi> { pola ... => ... lainnya => ... }`** — *Pattern matching* kelas satu sebagai ekspresi maupun pernyataan (v2.1.0).",
      "",
      "Mendukung pola literal, alternatif OR (`|`), rentang inklusif (`a..b`), ikatan variabel dengan guard (`pola x jika x > 10`), blok cabang bernilai ekspresi terakhir, serta cabang bawaan `lainnya` / `pola _`.",
      "",
      "```mohede",
      "buat label = cocokkan skor {",
      "    pola 0 => \"kosong\"",
      "    pola 1 | 2 | 3 => \"awal\"",
      "    pola 4..10 => \"menengah\"",
      "    pola x jika x >= 90 => \"unggul\"",
      "    lainnya => \"reguler\"",
      "}",
      "```",
      "",
      "Dukungan native C++23: **Ya** (v2.1.0) | Cek kelengkapan cabang via `mohede check --ketat`."
    ].join("\n")
  },
  pola: {
    detail: "Cabang pola di dalam `cocokkan` (kontekstual, v2.1.0)",
    insertText: "pola ${1:pola} => ${2:hasil}",
    isSnippet: true,
    doc: "**`pola <pola> [jika <syarat>] => <hasil>`** — Mendefinisikan satu cabang pencocokan di dalam blok `cocokkan { ... }` (kontekstual, tetap aman memakai nama variabel `pola` di luar blok `cocokkan`).\n\nDukungan native C++23: **Ya** (v2.1.0)."
  },
  lainnya: {
    detail: "Cabang bawaan di dalam `cocokkan` (kontekstual, v2.1.0)",
    insertText: "lainnya => ${1:hasil}",
    isSnippet: true,
    doc: "**`lainnya => <hasil>`** — Cabang *default* (setara `pola _`) pada blok `cocokkan { ... }`.\n\nDukungan native C++23: **Ya** (v2.1.0)."
  },
  maka: {
    detail: "Pembuka isi blok Gaya Kertas (v2.2.0)",
    insertText: "maka\n\t$0\nselesai",
    isSnippet: true,
    doc: "**`maka ... selesai`** — Menulis blok `jika`, `selama`, `hitung`, atau cabang `pola` tanpa tanda kurung kurawal `{ }` (Gaya Kertas ramah anak, v2.2.0).\n\nMendukung pula 1 baris: `jika hujan maka tulis \"Bawa payung\"`.\n\nDukungan native C++23: **Ya**."
  },
  selesai: {
    detail: "Penutup blok Gaya Kertas (v2.2.0)",
    insertText: "selesai",
    isSnippet: false,
    doc: "**`selesai`** — Menutup blok Gaya Kertas (`jika`, `selama`, `ulangi`, `hitung`, `untuk`, `tugas`, `kelas`, `coba`, `cocokkan`) tanpa kurung kurawal `{ }`.\n\nAlias: `akhir`. Kontekstual (aman dipakai sebagai nama variabel/metode).\n\nDukungan native C++23: **Ya**."
  },
  hitung: {
    detail: "Perulangan rentang inklusif ramah kertas (v2.2.0)",
    insertText: "hitung ${1:i} dari ${2:1} sampai ${3:5}\n\t$0\nselesai",
    isSnippet: true,
    doc: [
      "**`hitung [var] dari <awal> sampai <akhir> [langkah <k>] ... selesai`** — Perulangan angka inklusif bergaya bahasa sehari-hari (v2.2.0).",
      "",
      "Otomatis menghitung naik atau turun, atau gunakan `hitung dari 3 sampai 1` (otomatis mengisi variabel `angka`).",
      "",
      "```mohede",
      "hitung i dari 1 sampai 5",
      "    tulis \"Nomor\", i",
      "selesai",
      "```",
      "",
      "Dukungan native C++23: **Ya** (unboxed `long long`)."
    ].join("\n")
  },
  sampai: {
    detail: "Batas akhir inklusif pada `hitung`/`untuk` (v2.2.0)",
    insertText: "sampai ",
    isSnippet: false,
    doc: "**`sampai`** — Menentukan batas akhir inklusif pada perulangan `hitung i dari 1 sampai 10` (alias: `hingga`, `..`).\n\nDukungan native C++23: **Ya**."
  },
  langkah: {
    detail: "Loncatan langkah pada `hitung`/`untuk` (v2.2.0)",
    insertText: "langkah ",
    isSnippet: false,
    doc: "**`langkah`** — Menentukan selisih setiap iterasi pada `hitung i dari 0 sampai 10 langkah 2` (alias: `loncat`).\n\nDukungan native C++23: **Ya**."
  },
  simpan: {
    detail: "Deklarasi variabel Gaya Kertas (v2.2.0)",
    insertText: "simpan ${1:nama} = ${2:nilai}",
    isSnippet: true,
    doc: "**`simpan <nama> = <nilai>`** — Cara ramah pemula mendeklarasikan variabel (setara `buat`). Bisa juga `simpan nama adalah \"Nia\"` atau `nama adalah \"Nia\"`.\n\nDukungan native C++23: **Ya**."
  },
  ubah: {
    detail: "Ubah nilai variabel Gaya Kertas (v2.2.0)",
    insertText: "ubah ${1:variabel} jadi ${2:nilai}",
    isSnippet: true,
    doc: "**`ubah <variabel> jadi <nilai>`** — Mengubah nilai variabel secara ekspresif seperti kalimat biasa (alias: `ganti`, atau singkat `<variabel> jadi <nilai>`).\n\nDukungan native C++23: **Ya**."
  },
  jadi: {
    detail: "Penugasan nilai Gaya Kertas (`skor jadi 10`, v2.2.0)",
    insertText: "jadi ",
    isSnippet: false,
    doc: "**`jadi`** — Mengubah isi variabel (`ubah skor jadi 10` atau `skor jadi 10`, alias: `menjadi`).\n\nDukungan native C++23: **Ya**."
  },
  struktur: {
    detail: "Deklarasi struktur data sistem (`profil inti`, v3.0.0)",
    insertText: "@tataletak(c)\nstruktur ${1:NamaStruktur} {\n\t${2:bidang}: ${3:u64},\n}$0",
    isSnippet: true,
    doc: "**`struktur Nama { bidang: Tipe, ... }`** — Mendefinisikan tipe agregat bertata letak deterministik pada `profil inti` (mendukung `@tataletak(c)`, `@padat`, `@sejajar(N)`, `@milik`, serta bitfield `hadir: u64 : 1`).\n\nKontekstual (tidak memblokir nama variabel biasa). Freestanding C++23: **Ya**."
  },
  gabungan: {
    detail: "Deklarasi union memori bersama (`profil inti`, v3.0.0)",
    insertText: "gabungan ${1:NamaGabungan} {\n\t${2:mentah}: ${3:u64},\n\t${4:byte}: [u8; 8],\n}$0",
    isSnippet: true,
    doc: "**`gabungan Nama { ... }`** — Union C-ABI dengan semua bidang berbagi offset 0. Akses bidang union wajib di dalam blok `bahaya { ... }` (`E003`).\n\nFreestanding C++23: **Ya**."
  },
  enum: {
    detail: "Deklarasi enum / tagged union (`profil inti`, v3.0.0)",
    insertText: "enum ${1:Status} {\n\t${2:Ok} = 0,\n\t${3:Galat} = 1,\n}$0",
    isSnippet: true,
    doc: "**`enum Nama { VarianA = 1, VarianB(u32) }`** — Enum C-ABI maupun *tagged union* tanpa heap yang kelengkapan cabangnya diperiksa oleh `cocokkan` (`E007`).\n\nFreestanding C++23: **Ya**."
  },
  bahaya: {
    detail: "Blok operasi tingkat rendah terkontrol (`profil inti`, v3.0.0)",
    insertText: "bahaya {\n\t$0\n}",
    isSnippet: true,
    doc: "**`bahaya { ... }`** — Membatasi operasi mentah tingkat rendah (dereferensi `*ptr`, cast int↔ptr, MMIO volatil, `rakitan`, port I/O, FFI `eksternal \"C\"`) agar teraudit eksplisit (`E003`).\n\nFreestanding C++23: **Ya**."
  },
  tunda: {
    detail: "Pembersihan LIFO saat keluar scope (`defer`, v3.0.0)",
    insertText: "tunda {\n\t$0\n}",
    isSnippet: true,
    doc: "**`tunda { ... }`** — Menjadwalkan pernyataan pembersihan dieksekusi terbalik (LIFO) secara otomatis saat keluar dari blok atau fungsi (termasuk saat `kembalikan` / `berhenti`).\n\nFreestanding C++23: **Ya**."
  },
  rakitan: {
    detail: "Inline assembly terkontrol (`profil inti`, v3.0.0)",
    insertText: "rakitan {\n\t\"${1:nop}\"\n\tmasukan(${2})\n\trusak(\"memory\")\n}$0",
    isSnippet: true,
    doc: "**`rakitan { \"instruksi\" masukan(...) keluaran(...) rusak(...) }`** — Inline assembly GCC/Clang terstruktur di dalam blok `bahaya` untuk kontrol CPU/port/CSR bare-metal.\n\nFreestanding C++23: **Ya**."
  },
  eksternal: {
    detail: "Deklarasi FFI C ABI (`eksternal \"C\"`, v3.0.0)",
    insertText: "eksternal \"C\" {\n\ttugas ${1:nama_c}(${2:x}: ${3:u64}): ${4:u64}\n}$0",
    isSnippet: true,
    doc: "**`eksternal \"C\" { tugas nama(...): Tipe }`** — Mengimpor simbol eksternal C ABI secara langsung tanpa alat *bindgen*. Pemanggilannya wajib di dalam blok `bahaya` (`E003`).\n\nFreestanding C++23: **Ya**."
  },
  ekspor: {
    detail: "Ekspor simbol C ABI (`ekspor tugas`, v3.0.0)",
    insertText: "ekspor tugas ${1:nama}(${2:x}: ${3:u64}): ${4:u64} {\n\t$0\n}",
    isSnippet: true,
    doc: "**`ekspor tugas ...`** — Mengekspor fungsi dengan linkage C (`extern \"C\"`) tanpa name-mangling agar dapat dipanggil dari C, bootloader, atau assembly.\n\nFreestanding C++23: **Ya**."
  },
  statis: {
    detail: "Penyimpanan statis global (`statis [tetap]`, v3.0.0)",
    insertText: "statis tetap ${1:NAMA}: ${2:u64} = ${3:0u64}$0",
    isSnippet: true,
    doc: "**`statis [tetap] NAMA: Tipe = nilai`** — Variabel/konstanta statis global pada `.data`/`.rodata`/`.bss` atau seksi kustom `@bagian(\"...\")`. Kontekstual (`Layanan.statis` tetap valid).\n\nFreestanding C++23: **Ya**."
  },
  volatil: {
    detail: "Kualifikasi pointer MMIO volatil (`*volatil T`, v3.0.0)",
    insertText: "volatil ",
    isSnippet: false,
    doc: "**`volatil`** — Kualifikasi pointer register perangkat keras (`*volatil u16`, `*tetap volatil u32`) agar baca/tulis MMIO tidak dihilangkan optimasi compiler."
  },
  pindah: {
    detail: "Pemindahan kepemilikan eksplisit (`@milik`, v3.0.0)",
    insertText: "pindah ${1:nilai}",
    isSnippet: true,
    doc: "**`pindah nilai`** — Memindahkan kepemilikan sumber daya `@milik` secara eksplisit; pembacaan variabel asal setelah `pindah` ditolak saat kompilasi (`E005`)."
  },
  pastikan_kompilasi: {
    detail: "Asersi waktu kompilasi (`static_assert`, v3.0.0)",
    insertText: "pastikan_kompilasi(${1:ukuran(Struktur) == 8}, \"${2:Ukuran harus 8 byte}\")$0",
    isSnippet: true,
    doc: "**`pastikan_kompilasi(kondisi, \"pesan\")`** — Memverifikasi ekspresi konstan (`ukuran`, `sejajar`, `geser`, aritmetika) pada waktu kompilasi (`E008`)."
  }
};

// Alias kata kunci Inggris / v1-v2 (ditampilkan sebagai pelengkap)
const KEYWORDS_ALIAS = {
  let: { aliasOf: "buat", detail: "Alias `buat` (variabel)" },
  var: { aliasOf: "buat", detail: "Alias `buat` (variabel)" },
  variabel: { aliasOf: "buat", detail: "Alias `buat` (variabel)" },
  const: { aliasOf: "tetap", detail: "Alias `tetap` (konstanta)" },
  konstanta: { aliasOf: "tetap", detail: "Alias `tetap` (konstanta)" },
  fn: { aliasOf: "tugas", detail: "Alias `tugas` (fungsi)" },
  func: { aliasOf: "tugas", detail: "Alias `tugas` (fungsi)" },
  fungsi: { aliasOf: "tugas", detail: "Alias `tugas` (fungsi)" },
  function: { aliasOf: "tugas", detail: "Alias `tugas` (fungsi)" },
  if: { aliasOf: "jika", detail: "Alias `jika` (percabangan)" },
  else: { aliasOf: "selainnya", detail: "Alias `selainnya` (else)" },
  while: { aliasOf: "selama", detail: "Alias `selama` (perulangan)" },
  for: { aliasOf: "untuk", detail: "Alias `untuk` (perulangan)" },
  in: { aliasOf: "dalam", detail: "Alias `dalam`/`dari`" },
  return: { aliasOf: "kembalikan", detail: "Alias `kembalikan`" },
  break: { aliasOf: "berhenti", detail: "Alias `berhenti`" },
  continue: { aliasOf: "lanjut", detail: "Alias `lanjut`" },
  true: { aliasOf: "benar", detail: "Alias `benar` (boolean true)" },
  false: { aliasOf: "salah", detail: "Alias `salah` (boolean false)" },
  null: { aliasOf: "kosong", detail: "Alias `kosong` (null)" },
  nil: { aliasOf: "kosong", detail: "Alias `kosong` (null)" },
  and: { aliasOf: "dan", detail: "Alias `dan` (&&)" },
  or: { aliasOf: "atau", detail: "Alias `atau` (||)" },
  not: { aliasOf: "bukan", detail: "Alias `bukan` (!)" },
  component: { aliasOf: "komponen", detail: "Alias `komponen`" },
  module: { aliasOf: "modul", detail: "Alias `modul`" },
  import: { aliasOf: "impor", detail: "Alias `impor`" },
  as: { aliasOf: "sebagai", detail: "Alias `sebagai`" },
  class: { aliasOf: "kelas", detail: "Alias `kelas` (OOP)" },
  extends: { aliasOf: "warisi", detail: "Alias `warisi` (pewarisan OOP)" }
};

// ---------------------------------------------------------------------------
// Anotasi Tipe Data (diperiksa saat runtime di interpreter & native C++23)
// ---------------------------------------------------------------------------
const TYPES = {
  teks: { detail: "Tipe string (v3)", doc: "**`teks`** — Tipe data string/teks (alias: `string`, `str`)." },
  angka: { detail: "Tipe numerik int/float (v3)", doc: "**`angka`** — Tipe data bilangan bulat atau pecahan (alias: `number`)." },
  bulat: { detail: "Tipe bilangan bulat (v3)", doc: "**`bulat`** — Tipe bilangan bulat `int` (alias: `int`, `integer`)." },
  pecahan: { detail: "Tipe bilangan desimal (v3)", doc: "**`pecahan`** — Tipe bilangan desimal `float` (menerima `int` juga)." },
  logika: { detail: "Tipe boolean benar/salah (v3)", doc: "**`logika`** — Tipe boolean `benar`/`salah` (alias: `bool`, `boolean`)." },
  daftar: { detail: "Tipe koleksi list (v3)", doc: "**`daftar`** — Tipe daftar terurut `[a, b, c]` (alias: `list`, `array`)." },
  objek: { detail: "Tipe peta kunci-nilai (v3)", doc: "**`objek`** — Tipe map/kamus `{ kunci: nilai }` (alias: `map`, `dict`)." },
  kosong: { detail: "Tipe nilai kosong/null (v2.1)", doc: "**`kosong`** — Tipe nilai kosong/null (alias: `null`, `nil`)." },
  tugas: { detail: "Tipe fungsi/callable (v2.1)", doc: "**`tugas`** — Tipe nilai fungsi/callable (alias: `fn`, `fungsi`, `function`)." },
  semua: { detail: "Tipe bebas apa saja (v3)", doc: "**`semua`** — Menerima nilai tipe apa pun (alias: `any`)." },
  string: { detail: "Alias tipe `teks`", doc: "**`string`** — Alias untuk tipe `teks`." },
  int: { detail: "Alias tipe `bulat`", doc: "**`int`** — Bilangan bulat (alias `bulat`)." },
  float: { detail: "Alias tipe `pecahan`", doc: "**`float`** — Bilangan desimal (alias `pecahan`)." },
  number: { detail: "Alias tipe `angka`", doc: "**`number`** — Bilangan bulat atau pecahan (alias `angka`)." },
  bool: { detail: "Alias tipe `logika`", doc: "**`bool`** — Boolean `benar`/`salah` (alias `logika`)." },
  list: { detail: "Alias tipe `daftar`", doc: "**`list`** — Koleksi daftar terurut (alias `daftar`)." },
  map: { detail: "Alias tipe `objek`", doc: "**`map`** — Peta kunci-nilai (alias `objek`)." },
  any: { detail: "Alias tipe `semua`", doc: "**`any`** — Tipe bebas (alias `semua`)." },
  u8: { detail: "Integer tak bertanda 8-bit (`profil inti`, v3.0.0)", doc: "**`u8`** — Bilangan bulat tak bertanda 8-bit (`0..255`, 1 byte, align 1)." },
  u16: { detail: "Integer tak bertanda 16-bit (`profil inti`, v3.0.0)", doc: "**`u16`** — Bilangan bulat tak bertanda 16-bit (`0..65535`, 2 byte, align 2)." },
  u32: { detail: "Integer tak bertanda 32-bit (`profil inti`, v3.0.0)", doc: "**`u32`** — Bilangan bulat tak bertanda 32-bit (4 byte, align 4)." },
  u64: { detail: "Integer tak bertanda 64-bit (`profil inti`, v3.0.0)", doc: "**`u64`** — Bilangan bulat tak bertanda 64-bit (8 byte, align 8)." },
  i8: { detail: "Integer bertanda 8-bit (`profil inti`, v3.0.0)", doc: "**`i8`** — Bilangan bulat bertanda 8-bit (`-128..127`, 1 byte, align 1)." },
  i16: { detail: "Integer bertanda 16-bit (`profil inti`, v3.0.0)", doc: "**`i16`** — Bilangan bulat bertanda 16-bit (`-32768..32767`, 2 byte, align 2)." },
  i32: { detail: "Integer bertanda 32-bit (`profil inti`, v3.0.0)", doc: "**`i32`** — Bilangan bulat bertanda 32-bit (4 byte, align 4)." },
  i64: { detail: "Integer bertanda 64-bit (`profil inti`, v3.0.0)", doc: "**`i64`** — Bilangan bulat bertanda 64-bit (8 byte, align 8)." },
  usize: { detail: "Integer alamat/indeks tak bertanda selebar pointer (v3.0.0)", doc: "**`usize`** — Integer tak bertanda selebar pointer arsitektur (`size_t`, 8 byte di x86-64)." },
  isize: { detail: "Integer selisih alamat bertanda selebar pointer (v3.0.0)", doc: "**`isize`** — Integer bertanda selebar pointer arsitektur (`ptrdiff_t`, 8 byte di x86-64)." },
  f32: { detail: "Float IEEE 754 32-bit (`profil inti`, v3.0.0)", doc: "**`f32`** — Bilangan titik mengambang presisi tunggal 32-bit (4 byte, align 4)." },
  f64: { detail: "Float IEEE 754 64-bit (`profil inti`, v3.0.0)", doc: "**`f64`** — Bilangan titik mengambang presisi ganda 64-bit (8 byte, align 8)." },
  tak_kembali: { detail: "Tipe never `!` — fungsi tak pernah kembali (v3.0.0)", doc: "**`tak_kembali`** — Menandai fungsi yang tidak pernah kembali (`@masuk _start()`, `@panik`, loop henti CPU)." },
  Hasil: { detail: "Hasil<T, E> tanpa exception (Ok / Galat, v3.0.0)", doc: "**`Hasil<T, E>`** — Tipe hasil deterministik tanpa exception (`Hasil::Ok(v)` / `Hasil::Galat(e)`)." },
  Opsi: { detail: "Opsi<T> atau T? tanpa null (Ada / Kosong, v3.0.0)", doc: "**`Opsi<T>`** (atau `T?`) — Nilai opsional aman tanpa null pointer (`Opsi::Ada(v)` / `Opsi::Kosong`)." }
};

// ---------------------------------------------------------------------------
// Atribut Kompilasi Sistem v3.0.0 (`profil inti`)
// ---------------------------------------------------------------------------
const ATTRIBUTES = {
  "@tataletak": {
    detail: "Atur tata letak ABI (`@tataletak(c)`, v3.0.0)",
    insertText: "@tataletak(${1:c})",
    isSnippet: true,
    doc: "**`@tataletak(c)`** — Menetapkan tata letak memori kompatibel C ABI pada `struktur`, `gabungan`, atau `enum`."
  },
  "@padat": {
    detail: "Struktur tanpa padding (`packed`, v3.0.0)",
    insertText: "@padat",
    isSnippet: false,
    doc: "**`@padat`** — Menghapus padding antar bidang untuk deskriptor perangkat keras (GDT, IDT, Multiboot2)."
  },
  "@sejajar": {
    detail: "Penjajaran memori eksplisit pangkat 2 (v3.0.0)",
    insertText: "@sejajar(${1:4096})",
    isSnippet: true,
    doc: "**`@sejajar(N)`** — Memaksa penjajaran `N` byte (pangkat 2) pada struktur, statis, atau lokal (mis. 4096 byte untuk tabel halaman)."
  },
  "@masuk": {
    detail: "Titik masuk bare-metal kernel (`_start`, v3.0.0)",
    insertText: "@masuk",
    isSnippet: false,
    doc: "**`@masuk`** — Menandai fungsi titik masuk bare-metal dengan simbol C tak ter-mangle (`tak_kembali`)."
  },
  "@ekspor": {
    detail: "Ekspor simbol C ABI pada fungsi/statis (v3.0.0)",
    insertText: "@ekspor",
    isSnippet: false,
    doc: "**`@ekspor`** — Mengekspor simbol dengan linkage C agar dapat ditautkan dari C/assembly/skrip linker."
  },
  "@panik": {
    detail: "Handler panik bare-metal freestanding (v3.0.0)",
    insertText: "@panik",
    isSnippet: false,
    doc: "**`@panik`** — Menandai fungsi penangan panik freestanding (`tugas tangani_panik(pesan: &tetap [u8]): tak_kembali`)."
  },
  "@bagian": {
    detail: "Penempatan seksi linker (`@bagian(\".multiboot2\")`, v3.0.0)",
    insertText: "@bagian(\"${1:.multiboot2}\")",
    isSnippet: true,
    doc: "**`@bagian(\"nama_seksi\")`** — Menempatkan fungsi atau data statis ke seksi ELF/COFF tertentu untuk skrip linker `.ld`."
  },
  "@milik": {
    detail: "Tipe kepemilikan tunggal anti use-after-move (v3.0.0)",
    insertText: "@milik",
    isSnippet: false,
    doc: "**`@milik`** — Menandai `struktur` sebagai tipe *move-only*; pembacaan setelah `pindah` ditolak saat kompilasi (`E005`)."
  },
  "@interupsi": {
    detail: "Handler interupsi perangkat keras (ISR, v3.0.0)",
    insertText: "@interupsi",
    isSnippet: false,
    doc: "**`@interupsi`** — Menandai fungsi sebagai Interrupt Service Routine (ISR)."
  },
  "@tanpa_prolog": {
    detail: "Fungsi naked tanpa prolog/epilog stack (v3.0.0)",
    insertText: "@tanpa_prolog",
    isSnippet: false,
    doc: "**`@tanpa_prolog`** — Menghilangkan prolog/epilog stack compiler (`__attribute__((naked))`) untuk stub bare-metal."
  },
  "@konvensi": {
    detail: "Konvensi pemanggilan ABI (`sysv`|`win64`|`c`|`uefi`, v3.0.0)",
    insertText: "@konvensi(\"${1:sysv}\")",
    isSnippet: true,
    doc: "**`@konvensi(\"abi\")`** — Menetapkan konvensi pemanggilan (`c`, `sysv`, `win64`, `uefi`, `stdcall`, `fastcall`)."
  },
  "@jika": {
    detail: "Kompilasi kondisional target (v3.0.0)",
    insertText: "@jika(${1:arsitektur == \"x86_64\"})",
    isSnippet: true,
    doc: "**`@jika(kondisi)`** — Mengaktifkan deklarasi secara kondisional berdasarkan arsitektur/target."
  }
};

// ---------------------------------------------------------------------------
// Fungsi Bawaan (Builtins) & Konstanta
// ---------------------------------------------------------------------------
const BUILTINS = {
  kumpulMemori: {
    sig: "kumpulMemori()", params: [], detail: "Bersihkan objek yang tidak dipakai",
    doc: "Mengembalikan jumlah objek yang dibersihkan. Jumlah bergantung pada mesin eksekusi."
  },
  gc: { aliasOf: "kumpulMemori" },
  cetak: {
    sig: "cetak(...nilai)",
    params: ["...nilai: Nilai yang akan dicetak (dipisah spasi)"],
    detail: "Cetak nilai ke terminal",
    doc: "Mencetak satu atau lebih nilai ke output standar diikuti baris baru. Mengembalikan `kosong`.\n\nNative C++23: **Ya** | Alias: `tampilkan`, `print`."
  },
  tampilkan: {
    sig: "tampilkan(...nilai)",
    params: ["...nilai: Nilai yang akan ditampilkan"],
    detail: "Alias `cetak`",
    doc: "Alias Bahasa Indonesia untuk `cetak(...)`.\n\nNative C++23: **Ya**."
  },
  tulis: {
    sig: "tulis ...nilai | tulis(...nilai)",
    params: ["...nilai: Nilai yang akan ditulis (bisa tanpa tanda kurung!)"],
    detail: "Tulis teks/nilai ke layar (Gaya Kertas, v2.2.0)",
    doc: "Menulis satu atau lebih nilai ke layar. Bisa dipanggil tanpa tanda kurung: `tulis \"Halo\", nama` atau dengan kurung `tulis(\"Halo\")`.\n\nNative C++23: **Ya** | Alias: `ucapkan`, `bilang`, `cetak`, `tampilkan`, `print`."
  },
  ucapkan: {
    sig: "ucapkan ...nilai | ucapkan(...nilai)",
    params: ["...nilai: Nilai yang diucapkan ke layar"],
    detail: "Alias ramah anak untuk `tulis`/`cetak` (v2.2.0)",
    doc: "Alias Gaya Kertas untuk `tulis`/`cetak`. Bisa dipakai tanpa kurung: `ucapkan \"Selamat pagi!\"`.\n\nNative C++23: **Ya**."
  },
  bilang: {
    sig: "bilang ...nilai | bilang(...nilai)",
    params: ["...nilai: Nilai yang dicetak ke layar"],
    detail: "Alias ramah anak untuk `tulis`/`cetak` (v2.2.0)",
    doc: "Alias Gaya Kertas untuk `tulis`/`cetak`. Bisa dipakai tanpa kurung: `bilang \"Hore!\"`.\n\nNative C++23: **Ya**."
  },
  tanya: {
    sig: "tanya <var> \"prompt\" | tanya(prompt?)",
    params: ["prompt?: Pertanyaan opsional untuk pengguna"],
    detail: "Baca masukan pengguna (Gaya Kertas, v2.2.0)",
    doc: "Membaca satu baris input dari pengguna. Dalam Gaya Kertas dapat langsung menyimpan ke variabel: `tanya nama \"Siapa namamu? \"`.\n\nNative C++23: **Ya** | Alias: `masukan`, `input`."
  },
  rentang: {
    sig: "rentang(akhir) | rentang(awal, akhir, langkah?)",
    params: ["awal/akhir: Batas bilangan bulat", "akhir?: Batas eksklusif", "langkah?: Selisih tiap langkah (≠ 0)"],
    detail: "Alias Bahasa Indonesia untuk `range` (v2.2.0)",
    doc: "Menghasilkan daftar bilangan bulat `[awal, ..., akhir - 1]`.\n\nNative C++23: **Ya** | Alias: `range`."
  },
  panjang: {
    sig: "panjang(koleksi)",
    params: ["koleksi: teks, daftar, atau objek (map)"],
    detail: "Hitung panjang teks/daftar/peta",
    doc: "Mengembalikan jumlah karakter (`teks`), elemen (`daftar`), atau pasangan kunci (`objek`).\n\nNative C++23: **Ya** | Alias: `len`."
  },
  tipe: {
    sig: "tipe(nilai)",
    params: ["nilai: Ekspresi atau variabel"],
    detail: "Ambil nama tipe nilai",
    doc: "Mengembalikan nama tipe sebagai teks: `\"int\"`, `\"float\"`, `\"string\"`, `\"bool\"`, `\"null\"`, `\"list\"`, `\"map\"`, `\"function\"`, dll.\n\nNative C++23: **Ya** | Alias: `type`, `tip`."
  },
  teks: {
    sig: "teks(nilai)",
    params: ["nilai: Nilai apa pun"],
    detail: "Konversi nilai menjadi teks",
    doc: "Mengubah nilai apa pun menjadi representasi string (`teks`).\n\nNative C++23: **Ya** | Alias: `str`."
  },
  int: {
    sig: "int(nilai)",
    params: ["nilai: angka atau teks numerik"],
    detail: "Konversi ke bilangan bulat (int)",
    doc: "Mengubah bilangan desimal atau teks angka menjadi bilangan bulat (`int`).\n\nNative C++23: **Ya**."
  },
  float: {
    sig: "float(nilai)",
    params: ["nilai: angka atau teks numerik"],
    detail: "Konversi ke bilangan desimal (float)",
    doc: "Mengubah bilangan atau teks angka menjadi `float`.\n\nNative C++23: **Ya**."
  },
  bool: {
    sig: "bool(nilai)",
    params: ["nilai: Nilai apa pun"],
    detail: "Konversi ke logika benar/salah",
    doc: "Mengubah nilai menjadi `benar` atau `salah` sesuai aturan *truthiness* (`kosong`, `salah`, `0`, `\"\"`, `[]`, `{}` bernilai `salah`).\n\nNative C++23: **Ya**."
  },
  masukan: {
    sig: "masukan(pesan?)",
    params: ["pesan?: Teks prompt opsional sebelum membaca input"],
    detail: "Baca satu baris input dari pengguna",
    doc: "Menampilkan prompt opsional lalu membaca satu baris teks dari terminal.\n\nNative C++23: **Ya** | Alias: `input`."
  },
  range: {
    sig: "range(akhir) | range(awal, akhir, langkah?)",
    params: ["awal/akhir: Batas bilangan bulat", "akhir?: Batas eksklusif", "langkah?: Selisih tiap langkah (≠ 0)"],
    detail: "Buat daftar deret bilangan bulat",
    doc: "Menghasilkan daftar angka `[awal, ..., akhir - 1]`.\n\nNative C++23: **Ya**."
  },
  abs: {
    sig: "abs(angka)",
    params: ["angka: Nilai numerik"],
    detail: "Nilai mutlak",
    doc: "Mengembalikan nilai mutlak (non-negatif) dari sebuah angka.\n\nNative C++23: **Ya**."
  },
  minimum: {
    sig: "minimum(...nilai) | minimum(daftar)",
    params: ["...nilai: Daftar nilai atau beberapa argumen"],
    detail: "Ambil nilai terkecil",
    doc: "Mengembalikan nilai terkecil dari beberapa argumen atau dari satu `daftar`.\n\nNative C++23: **Ya** | Alias: `min`."
  },
  maksimum: {
    sig: "maksimum(...nilai) | maksimum(daftar)",
    params: ["...nilai: Daftar nilai atau beberapa argumen"],
    detail: "Ambil nilai terbesar",
    doc: "Mengembalikan nilai terbesar dari beberapa argumen atau dari satu `daftar`.\n\nNative C++23: **Ya** | Alias: `max`."
  },
  akar: {
    sig: "akar(angka)",
    params: ["angka: Bilangan >= 0"],
    detail: "Akar kuadrat",
    doc: "Menghitung akar kuadrat (√x).\n\nNative C++23: **Ya** | Alias: `sqrt`."
  },
  floor: {
    sig: "floor(angka)",
    params: ["angka: Bilangan"],
    detail: "Pembulatan ke bawah",
    doc: "Membulatkan angka ke bilangan bulat terbesar yang <= angka.\n\nNative C++23: **Ya**."
  },
  ceil: {
    sig: "ceil(angka)",
    params: ["angka: Bilangan"],
    detail: "Pembulatan ke atas",
    doc: "Membulatkan angka ke bilangan bulat terkecil yang >= angka.\n\nNative C++23: **Ya**."
  },
  bulatkan: {
    sig: "bulatkan(angka, digit?)",
    params: ["angka: Bilangan", "digit?: Jumlah angka di belakang koma (opsional)"],
    detail: "Bulatkan angka",
    doc: "Membulatkan bilangan ke bilangan bulat terdekat atau ke jumlah digit desimal tertentu.\n\nNative C++23: **Ya** | Alias: `round`."
  },
  pangkat: {
    sig: "pangkat(basis, eksponen)",
    params: ["basis: Bilangan pokok", "eksponen: Pangkat"],
    detail: "Hitung perpangkatan (a ** b)",
    doc: "Menghitung `basis ** eksponen`.\n\nNative C++23: **Ya** | Alias: `pow`."
  },
  acakInt: {
    sig: "acakInt(bawah, atas)",
    params: ["bawah: Batas bawah inklusif (int)", "atas: Batas atas inklusif (int)"],
    detail: "Bilangan bulat acak [bawah, atas]",
    doc: "Menghasilkan bilangan bulat acak antara `bawah` hingga `atas` (keduanya inklusif).\n\nNative C++23: **Ya** | Alias: `randint`."
  },
  acak: {
    sig: "acak()",
    params: [],
    detail: "Bilangan acak desimal [0.0, 1.0)",
    doc: "Menghasilkan angka acak bertipe `float` pada rentang `[0.0, 1.0)`.\n\nNative C++23: **Ya** | Alias: `random`."
  },
  cekTabrakan: {
    sig: "cekTabrakan(objekA, objekB)",
    params: ["objekA: Peta {x, y, w, h} atau {x, y, r}", "objekB: Peta {x, y, w, h} atau {x, y, r}"],
    detail: "Deteksi tabrakan 2D (AABB / Lingkaran)",
    doc: "Mengembalikan `benar` jika dua objek 2D (kotak-kotak, lingkaran-lingkaran, atau kotak-lingkaran) saling bertabrakan.\n\nNative C++23: **Ya** | Alias: `tabrakan`, `g.cekTabrakan`."
  },
  push: {
    sig: "push(daftar, ...elemen)",
    params: ["daftar: List tujuan", "...elemen: Satu atau lebih elemen yang ditambahkan"],
    detail: "Tambahkan elemen ke akhir daftar",
    doc: "Menambahkan elemen ke akhir `daftar` secara in-place dan mengembalikan `daftar`.\n\nNative C++23: **Ya**."
  },
  pop: {
    sig: "pop(daftar, indeks?)",
    params: ["daftar: List sumber", "indeks?: Indeks yang dihapus (default: -1 / terakhir)"],
    detail: "Ambil dan hapus elemen daftar",
    doc: "Menghapus dan mengembalikan elemen dari `daftar`.\n\nNative C++23: **Ya**."
  },
  keys: {
    sig: "keys(peta)",
    params: ["peta: Objek map"],
    detail: "Daftar semua kunci peta",
    doc: "Mengembalikan daftar berisi semua kunci dalam `peta`.\n\nNative C++23: **Ya**."
  },
  values: {
    sig: "values(peta)",
    params: ["peta: Objek map"],
    detail: "Daftar semua nilai peta",
    doc: "Mengembalikan daftar berisi semua nilai dalam `peta`.\n\nNative C++23: **Ya**."
  },
  contains: {
    sig: "contains(wadah, item)",
    params: ["wadah: Daftar, peta, atau teks", "item: Nilai/kunci/subteks yang dicari"],
    detail: "Periksa keberadaan item",
    doc: "Sama dengan operator `item dalam wadah`.\n\nNative C++23: **Ya**."
  },
  upper: {
    sig: "upper(teks)",
    params: ["teks: String sumber"],
    detail: "Ubah ke HURUF BESAR",
    doc: "Mengubah semua huruf menjadi kapital.\n\nNative C++23: **Ya**."
  },
  lower: {
    sig: "lower(teks)",
    params: ["teks: String sumber"],
    detail: "Ubah ke huruf kecil",
    doc: "Mengubah semua huruf menjadi huruf kecil.\n\nNative C++23: **Ya**."
  },
  trim: {
    sig: "trim(teks)",
    params: ["teks: String sumber"],
    detail: "Hapus spasi di awal & akhir",
    doc: "Menghapus spasi, tab, dan newline di awal dan akhir teks.\n\nNative C++23: **Ya**."
  },
  split: {
    sig: "split(teks, pemisah?)",
    params: ["teks: String sumber", "pemisah?: Teks pemisah (default: whitespace)"],
    detail: "Pecah teks menjadi daftar",
    doc: "Memecah string menjadi `daftar` bagian berdasarkan pemisah.\n\nNative C++23: **Ya**."
  },
  join: {
    sig: "join(daftar, pemisah?)",
    params: ["daftar: List elemen", "pemisah?: Teks penghubung (default: \"\")"],
    detail: "Gabungkan daftar menjadi satu teks",
    doc: "Menggabungkan semua elemen daftar menjadi string.\n\nNative C++23: **Ya**."
  },
  assert: {
    sig: "assert(kondisi, pesan?)",
    params: ["kondisi: Ekspresi yang harus benar", "pesan?: Pesan error opsional"],
    detail: "Verifikasi asersi runtime",
    doc: "Memicu error runtime apabila `kondisi` bernilai salah.\n\nNative C++23: **Ya**."
  },
  memoriMB: {
    sig: "memoriMB()",
    params: [],
    detail: "Memori puncak proses saat ini (MB)",
    doc: "Mengembalikan memori puncak proses saat ini dalam megabita (peak working set) — dipakai membandingkan jejak memori interpreter Python vs binary native.\n\nNative C++23: **Ya** | Alias: `memoryMB`."
  },
  saluran: {
    sig: "saluran(kapasitas?)",
    params: ["kapasitas?: Kapasitas antrean (0 = tanpa batas)"],
    detail: "Buat saluran konkurensi thread-safe (v2.0)",
    doc: "Membuat saluran message-passing: `.kirim(v)`, `.terima()`, `.cobaKirim(v)`, `.cobaTerima()`, `.tutup()`.\n\nNative C++23: **Ya** (`SaluranMohede`, queue + condition_variable) | Alias: `buatSaluran`, `channel`."
  },
  tanyaAI: {
    sig: "tanyaAI(prompt, opsi?)",
    params: ["prompt: Instruksi teks", "opsi?: Peta { skema, endpoint, model, timeout, ketat }"],
    detail: "Tanya AI global (modul Akal, v2.0)",
    doc: "Alias global `Akal.tanyaAI(...)` — LLM OpenAI-compatible/Gemini/Ollama atau fallback offline deterministik, divalidasi terhadap `opsi.skema` bila diberikan."
  },
  // Helper reaktif & DOM bawaan blok `klien { ... }` (v4.0)
  status: {
    sig: "status(nilaiAwal)",
    params: ["nilaiAwal: Nilai awal sinyal reaktif"],
    detail: "Buat sinyal reaktif browser (`klien { ... }`, v4.0)",
    doc: "Membuat sinyal state reaktif di dalam blok `klien { ... }` dengan method `.ambil()`, `.atur(baru)`, `.ubah(fn)`, dan `.pantau(fn)`.\n\nSetiap perubahan otomatis memicu ulang semua `efek(...)` yang membaca sinyal ini."
  },
  efek: {
    sig: "efek(tugas() { ... })",
    params: ["fn: Fungsi efek samping yang melacak sinyal otomatis"],
    detail: "Jalankan efek reaktif saat sinyal berubah (`klien`, v4.0)",
    doc: "Menjalankan `fn` sekali langsung lalu otomatis menjalankannya ulang setiap kali sinyal `status(...)` yang dibaca via `.ambil()` berubah nilainya."
  },
  pilih: {
    sig: "pilih(selektor, akar?)",
    params: ["selektor: Selektor CSS (mis. \"#judul\", \".kartu\")", "akar?: Elemen DOM akar (default: document)"],
    detail: "Pilih satu elemen DOM (`querySelector`, `klien` v4.0)",
    doc: "Helper DOM di dalam blok `klien { ... }` setara `(akar || document).querySelector(selektor)`."
  },
  pilihSemua: {
    sig: "pilihSemua(selektor, akar?)",
    params: ["selektor: Selektor CSS", "akar?: Elemen DOM akar (default: document)"],
    detail: "Pilih daftar elemen DOM (`querySelectorAll`, `klien` v4.0)",
    doc: "Helper DOM di dalam blok `klien { ... }` yang mengembalikan array elemen DOM setara `Array.from((akar || document).querySelectorAll(selektor))`."
  },
  dengar: {
    sig: "dengar(target, namaEvent, handler, opsi?)",
    params: ["target: Elemen DOM, window/document, atau string selektor CSS", "namaEvent: Nama event (\"click\", \"scroll\", \"keydown\", dll)", "handler: tugas(e) { ... }", "opsi?: Peta opsi addEventListener (mis. { passive: benar })"],
    detail: "Pasang event listener DOM/window (`klien` v4.0)",
    doc: "Mendaftarkan event listener pada elemen DOM, `window`, `document`, atau seluruh elemen yang cocok dengan string selektor CSS di dalam blok `klien { ... }`."
  },
  ambilJSON: {
    sig: "ambilJSON(url, opsiAtauCallback?, callback?)",
    params: ["url: Endpoint API tujuan", "opsiAtauCallback?: Opsi fetch atau fungsi callback(data)", "callback?: Fungsi callback(data) bila argumen ke-2 adalah opsi"],
    detail: "Fetch JSON asinkron di browser (`klien` v4.0)",
    doc: "Memanggil `fetch(url, opsi).then(r => r.json())` di dalam blok `klien { ... }` dan meneruskan data ke `callback` (jika diberikan) sambil mengembalikan Promise."
  },
  waktuZona: {
    sig: "waktuZona(zonaIANA, lokal?)",
    params: ["zonaIANA: Nama zona waktu IANA (mis. \"Asia/Jakarta\", \"America/Denver\")", "lokal?: Kode lokal Intl (default: \"en-US\")"],
    detail: "Format jam real-time zona waktu IANA (`klien` v4.0)",
    doc: "Mengembalikan teks jam saat ini sesuai zona waktu IANA menggunakan `Intl.DateTimeFormat` di dalam blok `klien { ... }`."
  },
  // Fungsi fungsional, paralel multi-core bebas GIL & OOP (v1.1)
  peta: {
    sig: "peta(daftar, fungsi)",
    params: ["daftar: Koleksi sumber", "fungsi: tugas(elemen) => hasil"],
    detail: "Transformasi tiap elemen daftar menjadi daftar baru (v1.1)",
    doc: "Menerapkan `fungsi` ke setiap elemen daftar dan mengembalikan daftar baru.\n\nNative C++23: **Ya** | Alias: `map`."
  },
  saring: {
    sig: "saring(daftar, predikat)",
    params: ["daftar: Koleksi sumber", "predikat: tugas(elemen) => logika"],
    detail: "Saring elemen daftar yang memenuhi kondisi (v1.1)",
    doc: "Mengembalikan daftar baru berisi elemen yang membuat `predikat(elemen)` bernilai benar.\n\nNative C++23: **Ya** | Alias: `filter`."
  },
  lipat: {
    sig: "lipat(daftar, fungsi, nilaiAwal?)",
    params: ["daftar: Koleksi sumber", "fungsi: tugas(akumulator, elemen) => akumulatorBaru", "nilaiAwal?: Nilai awal akumulator"],
    detail: "Reduksi/lipat daftar menjadi satu nilai (v1.1)",
    doc: "Menggabungkan elemen daftar dari kiri ke kanan menggunakan fungsi akumulator.\n\nNative C++23: **Ya** | Alias: `reduce`."
  },
  paralelPeta: {
    sig: "paralelPeta(daftar, fungsi)",
    params: ["daftar: Daftar beban kerja", "fungsi: tugas(elemen) => hasil (murni / thread-safe)"],
    detail: "Eksekusi paralel multi-core sejati bebas GIL (`std::thread`, v1.1)",
    doc: "Menjalankan `fungsi` pada tiap elemen secara paralel lintas inti CPU menggunakan `std::thread` pada mode native C++23 (`-O3`, **bebas GIL Python**, 20×+ lebih cepat dari Python 3).\n\nNative C++23: **Ya (Multi-Core)** | Alias: `parallelMap`."
  },
  intiCPU: {
    sig: "intiCPU()",
    params: [],
    detail: "Jumlah inti/thread CPU perangkat keras (v1.1)",
    doc: "Mengembalikan jumlah logical CPU cores yang tersedia di mesin.\n\nNative C++23: **Ya** | Alias: `cpuCount`."
  },
  adalah: {
    sig: "adalah(objek, Kelas)",
    params: ["objek: Instance yang diperiksa", "Kelas: Nama kelas OOP target"],
    detail: "Periksa apakah objek adalah instance dari kelas/turunannya (v1.1)",
    doc: "Mengembalikan `benar` apabila `objek` merupakan instance dari `Kelas` atau kelas turunannya (`warisi`).\n\nAlias: `isinstance`."
  },
  // Alias Inggris untuk builtin
  print: { aliasOf: "cetak" },
  len: { aliasOf: "panjang" },
  type: { aliasOf: "tipe" },
  tip: { aliasOf: "tipe" },
  str: { aliasOf: "teks" },
  input: { aliasOf: "masukan" },
  min: { aliasOf: "minimum" },
  max: { aliasOf: "maksimum" },
  sqrt: { aliasOf: "akar" },
  round: { aliasOf: "bulatkan" },
  pow: { aliasOf: "pangkat" },
  randint: { aliasOf: "acakInt" },
  random: { aliasOf: "acak" },
  tabrakan: { aliasOf: "cekTabrakan" },
  map: { aliasOf: "peta" },
  filter: { aliasOf: "saring" },
  reduce: { aliasOf: "lipat" },
  parallelMap: { aliasOf: "paralelPeta" },
  cpuCount: { aliasOf: "intiCPU" },
  isinstance: { aliasOf: "adalah" },
  // Intrinsik Freestanding v3.0.0 (`profil inti`)
  ukuran: {
    sig: "ukuran(Tipe)",
    params: ["Tipe: Nama tipe primitif atau struktur/enum"],
    detail: "Ukuran tipe dalam byte pada waktu kompilasi (v3.0.0)",
    doc: "Evaluasi waktu kompilasi (`sizeof`) yang mengembalikan ukuran tepat tipe `T` bertipe `usize` sesuai ABI layout engine."
  },
  sejajar: {
    sig: "sejajar(Tipe)",
    params: ["Tipe: Nama tipe primitif atau struktur/enum"],
    detail: "Penjajaran tipe dalam byte pada waktu kompilasi (v3.0.0)",
    doc: "Evaluasi waktu kompilasi (`alignof`) yang mengembalikan alignment tipe `T` bertipe `usize`."
  },
  geser: {
    sig: "geser(Struktur, bidang)",
    params: ["Struktur: Nama struktur", "bidang: Nama bidang pada struktur"],
    detail: "Offset byte bidang struktur pada waktu kompilasi (v3.0.0)",
    doc: "Evaluasi waktu kompilasi (`offsetof`) yang mengembalikan offset byte bidang di dalam `Struktur`."
  },
  baca_volatil: {
    sig: "baca_volatil(ptr)",
    params: ["ptr: Pointer *volatil T atau *tetap volatil T"],
    detail: "Baca MMIO volatil tanpa dioptimasi hilang (wajib `bahaya`, v3.0.0)",
    doc: "Membaca register/memori perangkat keras melalui pointer volatil di dalam blok `bahaya { ... }`."
  },
  tulis_volatil: {
    sig: "tulis_volatil(ptr, nilai)",
    params: ["ptr: Pointer *volatil T", "nilai: Nilai bertipe T"],
    detail: "Tulis MMIO volatil ke perangkat keras (wajib `bahaya`, v3.0.0)",
    doc: "Menulis `nilai` ke alamat MMIO/buffer perangkat keras (mis. VGA `0xB8000`) di dalam blok `bahaya { ... }`."
  },
  atomik_muat: {
    sig: "atomik_muat(ptr, urutan)",
    params: ["ptr: Pointer *T", "urutan: santai | ambil | urut"],
    detail: "Muat atomik bebas data-race (v3.0.0)",
    doc: "Membaca nilai secara atomik dengan pengurutan memori eksplisit (`santai`, `ambil`, `urut`)."
  },
  atomik_simpan: {
    sig: "atomik_simpan(ptr, nilai, urutan)",
    params: ["ptr: Pointer *T", "nilai: Nilai T", "urutan: santai | lepas | urut"],
    detail: "Simpan atomik bebas data-race (v3.0.0)",
    doc: "Menyimpan nilai secara atomik dengan pengurutan memori eksplisit (`santai`, `lepas`, `urut`)."
  },
  atomik_tukar: {
    sig: "atomik_tukar(ptr, nilai, urutan)",
    params: ["ptr: Pointer *T", "nilai: Nilai baru", "urutan: santai | ambil | lepas | ambil_lepas | urut"],
    detail: "Tukar nilai atomik (atomic exchange, v3.0.0)",
    doc: "Menukar isi memori secara atomik dan mengembalikan nilai sebelumnya."
  },
  atomik_tambah: {
    sig: "atomik_tambah(ptr, delta, urutan)",
    params: ["ptr: Pointer *T", "delta: Penambahan", "urutan: santai | ambil | lepas | ambil_lepas | urut"],
    detail: "Fetch-and-add atomik (v3.0.0)",
    doc: "Menambahkan `delta` secara atomik dan mengembalikan nilai lama (ideal untuk ticket spinlock)."
  },
  atomik_kurang: {
    sig: "atomik_kurang(ptr, delta, urutan)",
    params: ["ptr: Pointer *T", "delta: Pengurangan", "urutan: santai | ambil | lepas | ambil_lepas | urut"],
    detail: "Fetch-and-sub atomik (v3.0.0)",
    doc: "Mengurangi `delta` secara atomik dan mengembalikan nilai lama."
  },
  atomik_banding_tukar: {
    sig: "atomik_banding_tukar(ptr, &harap, baru, urutan_sukses, urutan_gagal)",
    params: [
      "ptr: Pointer *T",
      "harap: Pointer *T nilai yang diharapkan (diperbarui jika gagal)",
      "baru: Nilai pengganti T",
      "urutan_sukses: Pengurutan memori saat sukses",
      "urutan_gagal: Pengurutan memori saat gagal"
    ],
    detail: "Compare-and-swap (CAS) atomik (v3.0.0)",
    doc: "Membandingkan `*ptr` dengan `*harap` dan menukarnya dengan `baru` secara atomik (memperbarui `*harap` bila gagal); mengembalikan `logika`."
  },
  pagar_memori: {
    sig: "pagar_memori(urutan)",
    params: ["urutan: santai | ambil | lepas | ambil_lepas | urut"],
    detail: "Memory fence / barrier CPU (v3.0.0)",
    doc: "Memasang pagar pengurutan memori secara freestanding."
  },
  salin_memori: {
    sig: "salin_memori(tujuan, sumber, jumlah)",
    params: ["tujuan: *u8", "sumber: *tetap u8", "jumlah: usize"],
    detail: "Salin byte freestanding tanpa libc (`memcpy`, v3.0.0)",
    doc: "Menyalin `jumlah` byte non-tumpang-tindih tanpa bergantung pada libc (wajib `bahaya`)."
  },
  isi_memori: {
    sig: "isi_memori(tujuan, nilai, jumlah)",
    params: ["tujuan: *u8", "nilai: u8", "jumlah: usize"],
    detail: "Isi byte freestanding tanpa libc (`memset`, v3.0.0)",
    doc: "Mengisi `jumlah` byte memori dengan nilai `u8` tanpa libc (wajib `bahaya`)."
  },
  geser_memori: {
    sig: "geser_memori(tujuan, sumber, jumlah)",
    params: ["tujuan: *u8", "sumber: *tetap u8", "jumlah: usize"],
    detail: "Salin byte aman overlap (`memmove`, v3.0.0)",
    doc: "Menyalin `jumlah` byte memori yang dapat tumpang-tindih secara freestanding (wajib `bahaya`)."
  },
  banding_memori: {
    sig: "banding_memori(a, b, jumlah)",
    params: ["a: *tetap u8", "b: *tetap u8", "jumlah: usize"],
    detail: "Bandingkan byte freestanding (`memcmp`, v3.0.0)",
    doc: "Membandingkan `jumlah` byte dari dua pointer dan mengembalikan `i32` (wajib `bahaya`)."
  },
  port_baca_u8: {
    sig: "port_baca_u8(port)",
    params: ["port: u16"],
    detail: "Baca 1 byte dari port I/O x86 (`inb`, wajib `bahaya`, v3.0.0)",
    doc: "Membaca nilai `u8` dari port I/O perangkat keras x86/x86-64."
  },
  port_tulis_u8: {
    sig: "port_tulis_u8(port, nilai)",
    params: ["port: u16", "nilai: u8"],
    detail: "Tulis 1 byte ke port I/O x86 (`outb`, wajib `bahaya`, v3.0.0)",
    doc: "Menulis `nilai` `u8` ke port I/O perangkat keras x86/x86-64."
  },
  port_baca_u16: {
    sig: "port_baca_u16(port)",
    params: ["port: u16"],
    detail: "Baca 16-bit dari port I/O x86 (`inw`, wajib `bahaya`, v3.0.0)",
    doc: "Membaca nilai `u16` dari port I/O perangkat keras x86/x86-64."
  },
  port_tulis_u16: {
    sig: "port_tulis_u16(port, nilai)",
    params: ["port: u16", "nilai: u16"],
    detail: "Tulis 16-bit ke port I/O x86 (`outw`, wajib `bahaya`, v3.0.0)",
    doc: "Menulis `nilai` `u16` ke port I/O perangkat keras x86/x86-64."
  },
  cpu_henti: {
    sig: "cpu_henti()",
    params: [],
    detail: "Hentikan CPU hingga interupsi (`hlt`, wajib `bahaya`, v3.0.0)",
    doc: "Menjalankan instruksi `hlt` pada x86-64 atau `wfi` pada ARM64."
  },
  cpu_jeda: {
    sig: "cpu_jeda()",
    params: [],
    detail: "Petunjuk spin-wait CPU (`pause`, aman tanpa `bahaya`, v3.0.0)",
    doc: "Menjalankan instruksi `pause` di dalam loop spinlock untuk menghemat daya & pipeline (aman dipanggil tanpa `bahaya`)."
  },
  interupsi_mati: {
    sig: "interupsi_mati()",
    params: [],
    detail: "Nonaktifkan interupsi maskable (`cli`, wajib `bahaya`, v3.0.0)",
    doc: "Mematikan interupsi CPU saat memasuki seksi kritis kernel."
  },
  interupsi_hidup: {
    sig: "interupsi_hidup()",
    params: [],
    detail: "Aktifkan interupsi maskable (`sti`, wajib `bahaya`, v3.0.0)",
    doc: "Mengaktifkan kembali interupsi CPU."
  },
  panik: {
    sig: "panik(pesan)",
    params: ["pesan: &tetap [u8] atau teks literal"],
    detail: "Picu handler `@panik` freestanding (`tak_kembali`, v3.0.0)",
    doc: "Menghentikan eksekusi secara terkontrol melalui handler `@panik` tanpa exception/unwinding."
  },
  buat_irisan: {
    sig: "buat_irisan(ptr, panjang)",
    params: ["ptr: *T atau *tetap T", "panjang: usize"],
    detail: "Bentuk irisan `&[T]` dari pointer + panjang (wajib `bahaya`, v3.0.0)",
    doc: "Membangun slice non-owning `&[T]` dengan panjang eksplisit untuk akses terverifikasi batas."
  }
};

const CONSTANTS = {
  PI: { detail: "Konstanta matematika π (3.141592653589793)", doc: "**`PI`** — Konstanta matematika `3.141592653589793`.\n\nNative C++23: **Ya**." },
  E: { detail: "Konstanta Euler e (2.718281828459045)", doc: "**`E`** — Konstanta bilangan Euler `2.718281828459045`.\n\nNative C++23: **Ya**." }
};

// ---------------------------------------------------------------------------
// Modul Bawaan v3 (Layanan, Tampilan, BasisData, Berkas, Permainan) & Instance
// ---------------------------------------------------------------------------
const MODULES = {
  Tabel: {
    detail: "Pustaka CSV dengan judul",
    doc: "Impor pustaka/Tabel.mhd sebagai Tabel. Semua sel dipertahankan sebagai teks.",
    members: {
      bacaCSV: { kind: "Method", sig: "Tabel.bacaCSV(sumber, pemisah)", params: ["sumber", "pemisah"], detail: "Urai CSV menjadi daftar peta", doc: "Periksa ok. Hasil berisi kolom dan data, atau pesan dan nomor rekaman yang gagal." },
      tulisCSV: { kind: "Method", sig: "Tabel.tulisCSV(kolom, data, pemisah)", params: ["kolom", "data", "pemisah"], detail: "Kutip dan gabungkan data menjadi CSV", doc: "Urutan kolom eksplisit. Ambil hasil pada teks jika ok bernilai benar." }
    }
  },
  Alur: {
    detail: "Pustaka perencana dependensi",
    doc: 'Impor pustaka/Alur.mhd sebagai Alur. Setiap langkah memiliki nama dan daftar prasyarat.',
    members: {
      rencana: { kind: "Method", sig: "Alur.rencana(langkah)", params: ["langkah"], detail: "Urutkan langkah per gelombang", doc: "Menghasilkan ok, pesan, urutan dan gelombang. Menolak siklus serta nama ganda atau hilang." },
      jalurKritis: { kind: "Method", sig: "Alur.jalurKritis(langkah, durasi)", params: ["langkah", "durasi"], detail: "Hitung jalur kritis", doc: "Berikan peta durasi untuk menghitung waktu mulai, selesai dan durasi minimum dengan pekerja tak terbatas." },
      terdampak: { kind: "Method", sig: "Alur.terdampak(langkah, berubah)", params: ["langkah", "berubah"], detail: "Hitung ulang bagian yang berubah", doc: "Mengembalikan rencana untuk langkah yang berubah dan seluruh dependennya." }
    }
  },
  Layanan: {
    detail: "Modul Backend HTTP Server, Streaming 206, Gzip & Hot-Reload (v4.0)",
    doc: [
      "**`Layanan`** — Modul bawaan untuk membangun backend HTTP server & REST API tanpa dependensi eksternal.",
      "",
      "Mendukung routing REST, file statis dengan **HTTP 206 Partial Content** (video scrubbing), **ETag/304**, **kompresi Gzip otomatis**, serta **SSE Hot-Reload** (`python mohede.py dev`).",
      "",
      "```mohede",
      "buat app = Layanan.buat(\"API Toko\")",
      "app.statis(\"assets\", \"/assets\")",
      "app.dapatkan(\"/\", tugas(req, res) {",
      "    res.json({ pesan: \"Halo dari Mohede 1.0!\" })",
      "})",
      "app.jalankan(8000)",
      "```",
      "",
      "Alias: `Server`, `Http`."
    ].join("\n"),
    members: {
      sajikan: { kind: "Method", sig: "Layanan.sajikan(port, rute, batas)", params: ["port", "rute", "batas"], detail: "Sajikan HTML di 127.0.0.1", doc: "Rute berupa peta jalur ke teks HTML. Port 0 memilih port bebas. Batas 0 melayani sampai dihentikan." },
      buat: {
        kind: "Method",
        sig: "Layanan.buat(nama?)",
        params: ["nama?: Nama aplikasi server (string atau peta { nama })"],
        insertText: "buat(\"${1:Aplikasi Saya}\")",
        isSnippet: true,
        detail: "Buat instance aplikasi server HTTP",
        doc: "Membuat objek server HTTP baru dengan dukungan routing (`dapatkan`, `tambah`, `ubah`, `hapus`), parameter path `:id`, file statis (HTTP 206/ETag/gzip), SSE hot-reload, dan mode uji `tangani`."
      }
    }
  },
  Tampilan: {
    detail: "Modul Fullstack HTML5, Tata Letak Penuh, Motion & CSS-in-Mohede (v4.0)",
    doc: [
      "**`Tampilan`** — Modul bawaan untuk membangun aplikasi web fullstack hingga situs editorial interaktif kelas studio (HTML5 + CSS variabel + Google Fonts + komponen gerak/scroll + runtime form/tab/modal) 100% dari `.mhd`.",
      "",
      "```mohede",
      "buat isi = Tampilan.bagian(\"hero\", Tampilan.elemen(\"h1\", \"Halo!\"), { tema: \"gelap\" })",
      "res.html(Tampilan.halaman(\"Beranda\", isi, { tataLetak: \"penuh\", animasiHalus: benar }))",
      "```",
      "",
      "Alias: `Web`, `UI`."
    ].join("\n"),
    members: {
      dokumen: { kind: "Method", sig: "Tampilan.dokumen(judul, isi)", params: ["judul","isi"], detail: "HTML lengkap dengan judul aman dan isi HTML mentah.", doc: "HTML lengkap dengan judul aman dan isi HTML mentah." },
      teksAman: { kind: "Method", sig: "Tampilan.teksAman(teks)", params: ["teks"], detail: "Escape teks untuk menyisipkannya ke HTML.", doc: "Escape teks untuk menyisipkannya ke HTML." },
      halaman: {
        kind: "Method",
        sig: "Tampilan.halaman(judul, isi, opsi?)",
        params: ["judul: Judul halaman HTML", "isi: Konten HTML halaman", "opsi?: Peta { tataLetak: \"penuh\"|\"bawaan\", font, tema, deskripsi, gaya, skrip, kepala, bodyKelas, animasiHalus, gulirHalus, tanpaRuntime, bahasa }"],
        insertText: "halaman(\"${1:Judul Halaman}\", ${2:isi}, { tataLetak: \"penuh\" })",
        isSnippet: true,
        detail: "Bangun dokumen HTML5 lengkap (mode bawaan atau tataLetak: \"penuh\")",
        doc: "Menghasilkan dokumen HTML5 lengkap. Gunakan `{ tataLetak: \"penuh\" }` untuk kanvas penuh tanpa header bawaan, `{ font: [\"Anton\", \"Inter\"] }` untuk Google Fonts, `{ tema: { ... } }` untuk CSS variables `:root`, `{ animasiHalus: benar }` untuk scroll-reveal & panggung gulir, serta `{ skrip: klien { ... } }` untuk logika browser Mohede 1.0."
      },
      kartu: {
        kind: "Method",
        sig: "Tampilan.kartu(judul, isi, opsi?)",
        params: ["judul: Judul kartu", "isi: HTML isi kartu", "opsi?: Peta { kelas, id, gaya, data }"],
        insertText: "kartu(\"${1:Judul Kartu}\", ${2:isi})",
        isSnippet: true,
        detail: "Komponen panel kartu modern",
        doc: "Membuat elemen `<section class=\"mhd-card\">` dengan judul `<h3>` dan isi."
      },
      elemen: {
        kind: "Method",
        sig: "Tampilan.elemen(tag, isi?, opsi?)",
        params: ["tag: Nama tag HTML (mis. \"h1\", \"p\", \"header\", \"footer\")", "isi?: Konten HTML (atau peta opsi untuk void tag)", "opsi?: Peta { kelas, id, gaya, data, aria, ... }"],
        insertText: "elemen(\"${1:div}\", ${2:isi}, { kelas: \"${3:kelas}\" })",
        isSnippet: true,
        detail: "Bangun elemen HTML semantik bebas (v3.1+)",
        doc: "Membuat tag HTML apa pun (termasuk void tag seperti `hr`, `br`, `meta`) dengan peta atribut Bahasa Indonesia (`kelas`, `id`, `gaya`, `data`, `aria`). Alias: `tag`."
      },
      bagian: {
        kind: "Method",
        sig: "Tampilan.bagian(id, isi, opsi?)",
        params: ["id: Atribut id section", "isi: HTML di dalam <section>", "opsi?: Peta { kelas, tema, reveal, gaya, data }"],
        insertText: "bagian(\"${1:hero}\", ${2:isi}, { kelas: \"${3:sec}\", tema: \"${4:gelap}\" })",
        isSnippet: true,
        detail: "Elemen `<section>` ber-id, data-tema & scroll-reveal",
        doc: "Membuat `<section id=\"...\">` dengan dukungan `data-tema` dan `data-mhd-reveal` (`benar`, `\"skala\"`, `\"kiri\"`, `\"kanan\"`). Alias: `section`."
      },
      wadah: {
        kind: "Method",
        sig: "Tampilan.wadah(isi, opsi?)",
        params: ["isi: HTML di dalam <div>", "opsi?: Peta { kelas, id, gaya, data }"],
        insertText: "wadah(${1:isi}, { kelas: \"${2:wadah}\" })",
        isSnippet: true,
        detail: "Elemen pembungkus `<div>`",
        doc: "Membuat elemen `<div>` dengan atribut peta opsional. Alias: `container`."
      },
      grid: {
        kind: "Method",
        sig: "Tampilan.grid(kolom, isi, opsi?)",
        params: ["kolom: Jumlah kolom (mis. 3) atau template CSS (mis. \"1fr 2fr\")", "isi: HTML anak grid", "opsi?: Peta { jarak, kelas, id, gaya }"],
        insertText: "grid(${1:3}, ${2:isi}, { jarak: \"${3:1.5rem}\" })",
        isSnippet: true,
        detail: "Tata letak CSS Grid deklaratif",
        doc: "Membuat `<div>` bergaya `display:grid` dengan `grid-template-columns` dan `gap` (`jarak`)."
      },
      baris: {
        kind: "Method",
        sig: "Tampilan.baris(isi, opsi?)",
        params: ["isi: HTML anak flex", "opsi?: Peta { jarak, sejajar, rata, bungkus, arah, kelas, gaya }"],
        insertText: "baris(${1:isi}, { jarak: \"${2:1rem}\", rata: \"${3:space-between}\" })",
        isSnippet: true,
        detail: "Tata letak Flexbox deklaratif",
        doc: "Membuat `<div>` bergaya `display:flex` dengan opsi `jarak`, `sejajar` (align-items), `rata` (justify-content), `bungkus` (flex-wrap), dan `arah`. Alias: `flex`."
      },
      navigasi: {
        kind: "Method",
        sig: "Tampilan.navigasi(daftarAtauIsi, opsi?)",
        params: ["daftarAtauIsi: Daftar peta [{ teks, href }] atau string HTML", "opsi?: Peta { kelas, id, aria }"],
        insertText: "navigasi([{ teks: \"${1:Beranda}\", href: \"${2:#}\" }], { kelas: \"${3:nav}\" })",
        isSnippet: true,
        detail: "Elemen `<nav>` dari daftar tautan atau HTML",
        doc: "Membuat `<nav>` berisi tautan otomatis dari daftar objek atau konten HTML kustom. Alias: `nav`."
      },
      tautan: {
        kind: "Method",
        sig: "Tampilan.tautan(teks, href, opsi?)",
        params: ["teks: Label tautan (atau HTML jika raw: benar)", "href: URL tujuan", "opsi?: Peta { kelas, target, raw, gaya, data }"],
        insertText: "tautan(\"${1:Lihat Karya}\", \"${2:#karya}\", { kelas: \"${3:cta}\" })",
        isSnippet: true,
        detail: "Elemen hyperlink `<a>`",
        doc: "Membuat `<a href=\"...\">` dengan escape otomatis (atau HTML mentah bila `{ raw: benar }`). Alias: `link`."
      },
      gambar: {
        kind: "Method",
        sig: "Tampilan.gambar(src, alt?, opsi?)",
        params: ["src: URL gambar", "alt?: Teks alternatif", "opsi?: Peta { kelas, loading, gaya, lebar, tinggi }"],
        insertText: "gambar(\"${1:/assets/foto.jpg}\", \"${2:Deskripsi}\", { kelas: \"${3:foto}\" })",
        isSnippet: true,
        detail: "Elemen `<img>` dengan lazy-loading bawaan",
        doc: "Membuat `<img src=\"...\" alt=\"...\" loading=\"lazy\">`. Alias: `image`."
      },
      video: {
        kind: "Method",
        sig: "Tampilan.video(src, opsi?)",
        params: ["src: URL file video (.mp4/.webm)", "opsi?: Peta { autoplay, loop, muted, playsinline, controls, poster, preload, kelas }"],
        insertText: "video(\"${1:/assets/reel.mp4}\", { autoplay: benar, loop: benar, muted: benar, playsinline: benar })",
        isSnippet: true,
        detail: "Elemen `<video>` siap streaming HTTP 206 (v3.1)",
        doc: "Membuat elemen `<video>` HTML5 dengan atribut boolean (`autoplay`, `loop`, `muted`, `playsinline`, `controls`) yang otomatis cocok dengan dukungan HTTP 206 Range pada `Layanan.statis`."
      },
      svgInline: {
        kind: "Method",
        sig: "Tampilan.svgInline(jalurFile)",
        params: ["jalurFile: Path file .svg relatif terhadap file .mhd"],
        insertText: "svgInline(\"${1:assets/logo.svg}\")",
        isSnippet: true,
        detail: "Sisipkan isi file `.svg` inline dengan aman (v3.1)",
        doc: "Membaca file `.svg` dari direktori proyek (aman dari path traversal) dan menyisipkannya langsung ke HTML."
      },
      lencana: {
        kind: "Method",
        sig: "Tampilan.lencana(teks, opsi?)",
        params: ["teks: Isi teks badge", "opsi?: Peta { kelas, gaya }"],
        insertText: "lencana(\"${1:BARU}\")",
        isSnippet: true,
        detail: "Komponen badge/pill `<span class=\"mhd-badge\">`",
        doc: "Membuat elemen lencana/tag teks ter-escape otomatis. Alias: `badge`."
      },
      modal: {
        kind: "Method",
        sig: "Tampilan.modal(id, judul, isi, opsi?)",
        params: ["id: ID unik modal (dipicu via data-modal-buka=\"id\")", "judul: Judul dialog", "isi: HTML isi modal", "opsi?: Peta { kelas, labelTutup }"],
        insertText: "modal(\"${1:modal-info}\", \"${2:Judul}\", ${3:isi})",
        isSnippet: true,
        detail: "Dialog modal interaktif (buka/tutup otomatis via runtime)",
        doc: "Membuat dialog modal aksesibel (`role=\"dialog\"`) lengkap dengan backdrop dan tombol tutup; pemicu tombol cukup memakai atribut `{ data: { \"modal-buka\": id } }`. Alias: `dialog`."
      },
      marquee: {
        kind: "Method",
        sig: "Tampilan.marquee(items, opsi?)",
        params: ["items: Daftar teks/HTML yang berjalan mulus berulang", "opsi?: Peta { kelas, gaya }"],
        insertText: "marquee([${1:\"<span>A</span>\", \"<span>B</span>\"}])",
        isSnippet: true,
        detail: "Pita teks/logo berjalan tak terbatas (seamless loop)",
        doc: "Membuat marquee dua-jalur otomatis agar animasi berjalan mulus tanpa jeda. Alias: `pitaBerjalan`."
      },
      kanvas: {
        kind: "Method",
        sig: "Tampilan.kanvas(id, opsi?)",
        params: ["id: Atribut id elemen canvas", "opsi?: Peta { kelas, gaya, lebar, tinggi }"],
        insertText: "kanvas(\"${1:kanvas-utama}\", { kelas: \"${2:canvas-bg}\" })",
        isSnippet: true,
        detail: "Elemen HTML5 `<canvas>`",
        doc: "Membuat `<canvas id=\"...\">` untuk grafis 2D/WebGL kustom. Alias: `canvas`."
      },
      panggungGulir: {
        kind: "Method",
        sig: "Tampilan.panggungGulir(id, isi, opsi?)",
        params: ["id: ID panggung gulir", "isi: HTML di dalam wadah sticky", "opsi?: Peta { tinggi: \"260vh\", kelas, kelasSticky, gaya }"],
        insertText: "panggungGulir(\"${1:panggung-hero}\", ${2:isi}, { tinggi: \"${3:240vh}\" })",
        isSnippet: true,
        detail: "Sticky scroll stage dengan variabel CSS `--p` (0..1) otomatis (v3.2)",
        doc: "Membuat panggung scroll tinggi dengan wadah sticky yang otomatis memperbarui CSS variable `--p` (`0` hingga `1`) mengikuti progres gulir layar. Alias: `scrollStage`."
      },
      fluid: {
        kind: "Method",
        sig: "Tampilan.fluid(minRem, maxRem, vw?)",
        params: ["minRem: Ukuran minimum (rem)", "maxRem: Ukuran maksimum (rem)", "vw?: Skala viewport width opsional"],
        insertText: "fluid(${1:2.2}, ${2:7.5})",
        isSnippet: true,
        detail: "Helper tipografi responsif `clamp(min, vw, max)` (v3.2)",
        doc: "Menghasilkan ekspresi CSS `clamp(minRem, vw, maxRem)` untuk tipografi dan spasi yang mulus di segala ukuran layar."
      },
      gayaPeta: {
        kind: "Method",
        sig: "Tampilan.gayaPeta(petaAturan)",
        params: ["petaAturan: Objek peta CSS bersarang mendukung `&` dan `@media`"],
        insertText: "gayaPeta({\n\t\"${1:.kartu}\": { background: \"${2:#111}\", \"&:hover\": { transform: \"translateY(-4px)\" } }\n})",
        isSnippet: true,
        detail: "Kompilator CSS-in-Mohede bersarang (`&`, `@media`, camelCase -> kebab) (v3.2)",
        doc: "Mengompilasi peta objek Mohede menjadi string CSS valid, mendukung nesting `&`, media query `@media`, serta konversi otomatis `fontSize` → `font-size`. Alias: `cssMap`."
      },
      gridVektor: {
        kind: "Method",
        sig: "Tampilan.gridVektor(id, opsi?)",
        params: ["id: ID elemen canvas", "opsi?: Peta { warna, kolom, tebal, kelas }"],
        insertText: "gridVektor(\"${1:grid-utama}\", { warna: \"${2:rgba(238,227,209,0.22)}\", kolom: ${3:14} })",
        isSnippet: true,
        detail: "Kanvas latar grid vektor interaktif bereaksi pada kursor (v3.3)",
        doc: "Merender `<canvas>` latar grid garis vektor tipis yang otomatis dianimasikan runtime Mohede mengikuti pergerakan mouse. Alias: `vectorGrid`."
      },
      kursorKustom: {
        kind: "Method",
        sig: "Tampilan.kursorKustom(opsi?)",
        params: ["opsi?: Peta { warna, bentuk: \"oktagon\"|\"lingkaran\", kelas, id }"],
        insertText: "kursorKustom({ warna: \"${1:#f8a351}\", bentuk: \"${2:oktagon}\" })",
        isSnippet: true,
        detail: "Kursor editorial kustom beranimasi spring (v3.3)",
        doc: "Menambahkan elemen kursor kustom yang otomatis mengikuti pointer dengan easing lembut dan merespons atribut `data-kursor`. Alias: `customCursor`."
      },
      akordeonPita: {
        kind: "Method",
        sig: "Tampilan.akordeonPita(daftarPita, opsi?)",
        params: ["daftarPita: Daftar peta [{ id, judul, judulPenuh, deskripsi, cta, warnaLatar, warnaTeks, modal, aktif }]", "opsi?: Peta { grup, kelas }"],
        insertText: "akordeonPita([\n\t{ judul: \"${1:KOLABORASI}\", deskripsi: \"${2:Hubungi studio kami.}\", cta: \"${3:HUBUNGI}\", warnaLatar: \"#760000\", aktif: benar }\n])",
        isSnippet: true,
        detail: "Komponen akordeon pita horizontal ekspansif saat hover/klik (v3.3)",
        doc: "Membuat deretan pita penuh-lebar bergaya editorial yang meluas mulus saat disorot/diklik (didukung langsung oleh runtime `data-mhd-hover-aktif`). Alias: `bandAccordion`."
      },
      potongOrganik: {
        kind: "Method",
        sig: "Tampilan.potongOrganik(idClip, bentuk?)",
        params: ["idClip: ID SVG clipPath (dipakai via clip-path: url(#id))", "bentuk?: \"sidebar\" | \"oktagon\" | \"bergerigi\""],
        insertText: "potongOrganik(\"${1:klip-panel}\", \"${2:sidebar}\")",
        isSnippet: true,
        detail: "Definisi SVG `<clipPath>` tepi organik responsif (v3.3)",
        doc: "Menghasilkan SVG tersembunyi berisi `<clipPath clipPathUnits=\"objectBoundingBox\">` untuk efek potongan tepi organik/oktagon/bergerigi. Alias: `organicClip`."
      },
      variabelCSS: {
        kind: "Method",
        sig: "Tampilan.variabelCSS(petaVariabel, selektor?)",
        params: ["petaVariabel: Peta nama -> nilai CSS (otomatis diawali --)", "selektor?: Selektor target (default: \":root\")"],
        insertText: "variabelCSS({ ${1:aksen}: \"${2:#f85e34}\" })",
        isSnippet: true,
        detail: "Hasilkan blok CSS Custom Properties (`--var`)",
        doc: "Mengubah peta Mohede menjadi aturan variabel CSS (`:root{--aksen:#f85e34}`). Alias: `cssVars`."
      },
      fontGoogle: {
        kind: "Method",
        sig: "Tampilan.fontGoogle(daftarFont)",
        params: ["daftarFont: Daftar nama font Google (mis. [\"Anton\", \"Inter:wght@400;600\"])"],
        insertText: "fontGoogle([\"${1:Anton}\", \"${2:Inter:wght@400;600}\"])",
        isSnippet: true,
        detail: "Hasilkan tag `<link>` preconnect + Google Fonts CSS2",
        doc: "Membuat tag `<link>` Google Fonts yang di-escape aman untuk disisipkan di `<head>`. Alias: `googleFonts`."
      },
      tombol: {
        kind: "Method",
        sig: "Tampilan.tombol(teks, aksiAtauOpsi?)",
        params: ["teks: Label tombol (atau HTML bila raw: benar)", "aksiAtauOpsi?: String onclick atau peta { tipe, kelas, id, onclick, title, raw, polos, data }"],
        insertText: "tombol(\"${1:Kirim}\")",
        isSnippet: true,
        detail: "Tombol HTML bergaya modern (atau polos tanpa kelas bawaan)",
        doc: "Membuat `<button>`. Mendukung `{ polos: benar }` untuk tombol tanpa kelas `mhd-button`, `{ raw: benar }` untuk isi HTML/ikon SVG, serta atribut `data`."
      },
      tombolAksi: {
        kind: "Method",
        sig: "Tampilan.tombolAksi(teks, metode, url, opsi?)",
        params: ["teks: Label tombol", "metode: Metode HTTP (mis. \"DELETE\", \"POST\")", "url: Endpoint backend", "opsi?: Peta { kelas, konfirmasi }"],
        insertText: "tombolAksi(\"${1:Hapus}\", \"${2:DELETE}\", \"${3:/api/items/}\" + ${4:id})",
        isSnippet: true,
        detail: "Tombol klik -> fetch(metode, url) -> reload",
        doc: "Membuat tombol interaktif yang mengirim permintaan `fetch` ke backend (opsional dengan dialog `konfirmasi` dan kelas `\"danger\"`) lalu memuat ulang halaman."
      },
      formAksi: {
        kind: "Method",
        sig: "Tampilan.formAksi(url, isi, opsi?)",
        params: ["url: Endpoint POST tujuan", "isi: HTML field input & tombol", "opsi?: Peta { id, kelas, async, metode }"],
        insertText: "formAksi(\"${1:/api/items}\", ${2:isiForm}, { async: benar })",
        isSnippet: true,
        detail: "Form otomatis POST JSON ke backend (reload atau async tanpa reload)",
        doc: "Membuat `<form data-mhd-form>` yang mengumpulkan input sebagai JSON dan mengirim ke `url`. Setel `{ async: benar }` untuk pengiriman tanpa memuat ulang halaman dengan pesan status inline."
      },
      input: {
        kind: "Method",
        sig: "Tampilan.input(nama, label?, tipe?, nilaiAtauOpsi?, opsi?)",
        params: ["nama: Atribut name/id field", "label?: Label teks di atas input", "tipe?: Tipe input (\"text\", \"number\", \"email\", dll)", "nilaiAtauOpsi?: Nilai awal atau peta { petunjuk, wajib, kelas }", "opsi?: Peta atribut tambahan"],
        insertText: "input(\"${1:nama}\", \"${2:Label}\", \"${3:text}\", { petunjuk: \"${4:Masukkan teks}\", wajib: benar })",
        isSnippet: true,
        detail: "Input form berlabel (mendukung petunjuk/placeholder & wajib/required)",
        doc: "Menghasilkan pasangan `<label>` dan `<input>` dengan escape HTML otomatis serta dukungan `{ petunjuk, wajib, kelas }`."
      },
      masukan: {
        kind: "Method",
        sig: "Tampilan.masukan(nama, label?, tipe?, nilaiAtauOpsi?, opsi?)",
        params: ["nama: Atribut name/id", "label?: Label", "tipe?: Tipe input", "nilaiAtauOpsi?: Nilai awal atau peta opsi", "opsi?: Peta atribut tambahan"],
        insertText: "masukan(\"${1:nama}\", \"${2:Label}\", \"${3:text}\")",
        isSnippet: true,
        detail: "Alias `Tampilan.input`",
        doc: "Alias Bahasa Indonesia untuk `Tampilan.input(...)`."
      },
      areaTeks: {
        kind: "Method",
        sig: "Tampilan.areaTeks(nama, label?, nilaiAtauOpsi?, opsi?)",
        params: ["nama: Nama field", "label?: Label", "nilaiAtauOpsi?: Teks awal atau peta { baris, petunjuk, wajib }", "opsi?: Peta atribut tambahan"],
        insertText: "areaTeks(\"${1:catatan}\", \"${2:Catatan}\", { baris: ${3:4}, petunjuk: \"${4:Tulis pesan...}\" })",
        isSnippet: true,
        detail: "Textarea multi-baris berlabel",
        doc: "Membuat `<textarea>` berlabel untuk masukan teks panjang dengan dukungan opsi `{ baris, petunjuk, wajib }`."
      },
      pilih: {
        kind: "Method",
        sig: "Tampilan.pilih(nama, daftarOpsi, label?, opsi?)",
        params: ["nama: Nama field", "daftarOpsi: Daftar string atau peta { teks, nilai }", "label?: Label", "opsi?: Peta atribut tambahan"],
        insertText: "pilih(\"${1:kategori}\", [${2:\"Umum\", \"Khusus\"}], \"${3:Kategori}\")",
        isSnippet: true,
        detail: "Dropdown `<select>` berlabel",
        doc: "Membuat elemen `<select>` dari daftar pilihan."
      },
      daftar: {
        kind: "Method",
        sig: "Tampilan.daftar(items)",
        params: ["items: Daftar teks/nilai"],
        insertText: "daftar(${1:items})",
        isSnippet: true,
        detail: "Daftar `<ul><li>...</li></ul>` ter-escape aman",
        doc: "Mengubah `daftar` Mohede menjadi HTML `<ul>` dengan escape XSS otomatis."
      },
      tabel: {
        kind: "Method",
        sig: "Tampilan.tabel(header, baris)",
        params: ["header: Daftar judul kolom", "baris: Daftar berisi daftar sel"],
        insertText: "tabel([${1:\"Nama\", \"Harga\"}], ${2:baris})",
        isSnippet: true,
        detail: "Tabel HTML ter-escape aman",
        doc: "Membuat `<table>` lengkap dari daftar header dan baris dengan escape HTML otomatis."
      },
      template: {
        kind: "Method",
        sig: "Tampilan.template(pola, data?)",
        params: ["pola: String template (`{{var}}`, `{{{raw}}}`, `{{#each}}`, `{{#if}}`)", "data?: Peta data konteks"],
        insertText: "template(\"${1:Halo {{nama}}!}\", { ${2:nama}: ${3:\"Dunia\"} })",
        isSnippet: true,
        detail: "Render template HTML aman (Mustache-like)",
        doc: "Merender template dengan `{{kunci}}` (auto-escape XSS), `{{{kunci}}}` (HTML mentah), `{{#each daftar}}...{{/each}}`, dan `{{#if kondisi}}...{{else}}...{{/if}}`."
      },
      templat: {
        kind: "Method",
        sig: "Tampilan.templat(pola, data?)",
        params: ["pola: String template", "data?: Peta data"],
        insertText: "templat(\"${1:Halo {{nama}}!}\", { ${2:nama}: ${3:\"Dunia\"} })",
        isSnippet: true,
        detail: "Alias `Tampilan.template`",
        doc: "Alias Bahasa Indonesia untuk `Tampilan.template(...)`."
      },
      gayaKustom: {
        kind: "Method",
        sig: "Tampilan.gayaKustom(css)",
        params: ["css: Kode CSS mentah"],
        insertText: "gayaKustom(r\"\"\"\n\t${1:body { font-size: 16px; }}\n\"\"\")",
        isSnippet: true,
        detail: "Sisipkan blok `<style>...</style>`",
        doc: "Membungkus kode CSS dalam tag `<style>`. Sangat nyaman dipadukan dengan raw string multi-baris `r\"\"\"...\"\"\"`."
      },
      skripKustom: {
        kind: "Method",
        sig: "Tampilan.skripKustom(js)",
        params: ["js: String JavaScript (termasuk hasil blok `klien { ... }`)"],
        insertText: "skripKustom(${1:skrip})",
        isSnippet: true,
        detail: "Sisipkan blok `<script>...</script>`",
        doc: "Membungkus kode JavaScript (atau output transpilasi `klien { ... }`) ke dalam tag `<script>`. Alias: `customScript`."
      }
    }
  },
  BasisData: {
    detail: "Modul Database SQLite Bawaan (v3)",
    doc: [
      "**`BasisData`** — Modul bawaan untuk database SQLite persisten maupun in-memory (`:memory:`), mendukung query berparameter `?` yang aman dari SQL injection.",
      "",
      "```mohede",
      "buat db = BasisData.buka(\"toko.db\")",
      "db.eksekusi(\"CREATE TABLE IF NOT EXISTS produk (id INTEGER PRIMARY KEY, nama TEXT)\")",
      "buat baris = db.query(\"SELECT * FROM produk\")",
      "```",
      "",
      "Alias: `DB`, `Database`."
    ].join("\n"),
    members: {
      buka: {
        kind: "Method",
        sig: "BasisData.buka(jalur?)",
        params: ["jalur?: Path file SQLite (default: \":memory:\")"],
        insertText: "buka(\"${1:data.db}\")",
        isSnippet: true,
        detail: "Buka / buat koneksi database SQLite",
        doc: "Membuka database SQLite pada `jalur` (membuat folder induk otomatis jika belum ada). Tanpa argumen, membuat database di memori."
      },
      buat: {
        kind: "Method",
        sig: "BasisData.buat(jalur?)",
        params: ["jalur?: Path file SQLite"],
        insertText: "buat(\"${1:data.db}\")",
        isSnippet: true,
        detail: "Alias `BasisData.buka`",
        doc: "Alias untuk `BasisData.buka(jalur?)`."
      }
    }
  },
  Pentas3D: {
    detail: "Game 3D offline untuk HTML dan Android",
    doc: "Pakai dalam blok klien di target --format gim3d atau apk. Koordinat Y ke atas.",
    members: {
      buka: { kind: "Method", sig: "Pentas3D.buka(opsi?)", params: ["opsi?: langit, sudut, bayangan, dpr"], detail: "Buka panggung WebGL 2", doc: "Siapkan kamera perspektif, kanvas, masukan, cahaya dan fisika." },
      objek: { kind: "Method", sig: "Pentas3D.objek(nama, ...argumen)", params: ["nama", "...argumen"], detail: "Buat objek Three.js", doc: "Contoh Pentas3D.objek(\"Vector3\", 0, 1, 2)." }
    }
  },
  Dunia3D: {
    detail: "Simulasi fisika dan OpenGL",
    doc: "Renderer Windows dengan bola dinamis dan mode uji tanpa layar.",
    members: {
      simulasikan: { kind: "Method", sig: "Dunia3D.simulasikan(bola, gravitasi, langkah)", params: ["bola", "gravitasi", "langkah"], detail: "Hitung gerak dan tumbukan tanpa layar", doc: "Kembalikan daftar [x,y,z,vx,vy,vz] baru. Setiap langkah berlangsung 1/120 detik. Isi bola dengan jumlah atau daftar keadaan awal." },
      tampilkan: { kind: "Method", sig: "Dunia3D.tampilkan(judul, bola, gravitasi, bingkai)", params: ["judul", "bola", "gravitasi", "bingkai"], detail: "Simulasi bola 3D", doc: "Jumlah 1 hingga 64 bola atau daftar [x,y,z,vx,vy,vz]. Bingkai nol untuk menjalankan sampai Esc." }
    }
  },
  Lumbung: {
    detail: "Database kunci dan nilai teks tanpa SQLite",
    doc: "Transaksi menggunakan format LMB2 berindeks, maksimal 256 MiB. Gunakan izin basisdata.",
    members: {
      transaksi: { kind: "Method", sig: "Lumbung.transaksi(jalur, operasi)", params: ["jalur","operasi"], detail: "Terapkan daftar simpan, hapus, cocok dan absen secara atomik.", doc: "Terapkan daftar simpan, hapus, cocok dan absen secara atomik." },
      awalan: { kind: "Method", sig: "Lumbung.awalan(jalur, prefiks)", params: ["jalur","prefiks"], detail: "Daftar kunci yang dimulai dengan prefiks tertentu, terurut.", doc: "Daftar kunci yang dimulai dengan prefiks tertentu, terurut." },
      simpan: { sig: "Lumbung.simpan(jalur, kunci, nilai)", params: ["jalur", "kunci", "nilai"], detail: "Tulis atau perbarui teks", doc: "Mengganti snapshot secara atomik. Batas LMB2 sebesar 2 GiB termasuk indeks." },
      baca: { sig: "Lumbung.baca(jalur, kunci)", params: ["jalur", "kunci"], detail: "Baca teks", doc: "Mengembalikan kosong jika kunci tidak ada." },
      ada: { sig: "Lumbung.ada(jalur, kunci)", params: ["jalur", "kunci"], detail: "Periksa keberadaan kunci", doc: "Menghasilkan nilai logika." },
      hapus: { sig: "Lumbung.hapus(jalur, kunci)", params: ["jalur", "kunci"], detail: "Hapus satu kunci", doc: "Menghasilkan salah bila kunci tidak ada." },
      jumlah: { sig: "Lumbung.jumlah(jalur)", params: ["jalur"], detail: "Hitung kunci", doc: "Jumlah rekaman tersimpan." }
    }
  },
  Inti: {
    detail: "Target khusus mohede inti untuk BIOS x86",
    doc: "Kompilasi dengan mohede inti sumber.mhd -o demo.img.",
    members: {
      perintah: { kind: "Method", sig: "Inti.perintah(nama, jawaban)", params: ["nama","jawaban"], detail: "Perintah shell statis dalam target kernel i386.", doc: "Perintah shell statis dalam target kernel i386." },
      tombol: { sig: "Inti.tombol()", detail: "Baca tombol BIOS", doc: "Gunakan dalam deklarasi buat tombol = Inti.tombol()." },
      bersihkan: { sig: "Inti.bersihkan()", detail: "Bersihkan layar", doc: "Aktifkan mode teks BIOS." },
      henti: { sig: "Inti.henti()", detail: "Hentikan inti", doc: "Menunggu reset mesin virtual." }
    }
  },
  Berkas: {
    detail: "Modul File I/O, JSON & Variabel Lingkungan",
    doc: [
      "**`Berkas`** — Modul bawaan untuk membaca/menulis file teks & JSON, mengelola direktori, dan membaca variabel lingkungan (`env`).",
      "",
      "```mohede",
      "Berkas.tulisJSON(\"config.json\", { port: 8000 })",
      "buat cfg = Berkas.bacaJSON(\"config.json\")",
      "buat port = Berkas.env(\"PORT\", \"8000\")",
      "```",
      "",
      "Alias: `File`."
    ].join("\n"),
    members: {
      bacaTeks: {
        kind: "Method",
        sig: "Berkas.bacaTeks(path)",
        params: ["path: Jalur file teks"],
        insertText: "bacaTeks(\"${1:file.txt}\")",
        isSnippet: true,
        detail: "Baca seluruh isi file teks (UTF-8)",
        doc: "Membaca isi file sebagai `teks` UTF-8."
      },
      tulisTeks: {
        kind: "Method",
        sig: "Berkas.tulisTeks(path, isi)",
        params: ["path: Jalur file tujuan", "isi: Teks yang ditulis"],
        insertText: "tulisTeks(\"${1:file.txt}\", ${2:\"isi\"})",
        isSnippet: true,
        detail: "Tulis teks ke file (menimpa file lama)",
        doc: "Menulis teks ke file (membuat folder induk otomatis bila perlu)."
      },
      tambahTeks: {
        kind: "Method",
        sig: "Berkas.tambahTeks(path, isi)",
        params: ["path: Jalur file tujuan", "isi: Teks yang ditambahkan"],
        insertText: "tambahTeks(\"${1:log.txt}\", ${2:\"baris baru\\n\"})",
        isSnippet: true,
        detail: "Tambahkan teks ke akhir file (append)",
        doc: "Menambahkan teks di bagian akhir file tanpa menghapus isi lama."
      },
      bacaJSON: {
        kind: "Method",
        sig: "Berkas.bacaJSON(path)",
        params: ["path: Jalur file JSON"],
        insertText: "bacaJSON(\"${1:data.json}\")",
        isSnippet: true,
        detail: "Baca dan parse file JSON ke peta/daftar",
        doc: "Membaca file JSON dan mengonversinya menjadi peta (`objek`) atau `daftar` Mohede."
      },
      tulisJSON: {
        kind: "Method",
        sig: "Berkas.tulisJSON(path, data)",
        params: ["path: Jalur file JSON", "data: Peta, daftar, atau nilai JSON"],
        insertText: "tulisJSON(\"${1:data.json}\", ${2:{ kunci: \"nilai\" }})",
        isSnippet: true,
        detail: "Simpan data Mohede sebagai file JSON",
        doc: "Menyimpan struktur data Mohede ke file JSON dengan indentasi rapi."
      },
      ada: {
        kind: "Method",
        sig: "Berkas.ada(path)",
        params: ["path: Jalur file atau folder"],
        insertText: "ada(\"${1:file.txt}\")",
        isSnippet: true,
        detail: "Cek apakah file/folder ada",
        doc: "Mengembalikan `benar` bila jalur ada di sistem berkas, selainnya `salah`."
      },
      hapus: {
        kind: "Method",
        sig: "Berkas.hapus(path)",
        params: ["path: Jalur file yang dihapus"],
        insertText: "hapus(\"${1:file.txt}\")",
        isSnippet: true,
        detail: "Hapus file",
        doc: "Menghapus file pada jalur yang ditentukan."
      },
      daftarFile: {
        kind: "Method",
        sig: "Berkas.daftarFile(folder)",
        params: ["folder: Jalur direktori"],
        insertText: "daftarFile(\"${1:.}\")",
        isSnippet: true,
        detail: "Daftar nama file di dalam folder",
        doc: "Mengembalikan `daftar` nama file/folder terurut di dalam direktori."
      },
      env: {
        kind: "Method",
        sig: "Berkas.env(nama, bawaan?)",
        params: ["nama: Nama environment variable", "bawaan?: Nilai default jika tidak ada"],
        insertText: "env(\"${1:PORT}\", \"${2:8000}\")",
        isSnippet: true,
        detail: "Baca variabel lingkungan (environment variable)",
        doc: "Mengambil nilai environment variable `nama`, atau mengembalikan `bawaan` (default `\"\"`) jika tidak disetel."
      },
      ambilEnv: {
        kind: "Method",
        sig: "Berkas.ambilEnv(nama, bawaan?)",
        params: ["nama: Nama environment variable", "bawaan?: Nilai default"],
        insertText: "ambilEnv(\"${1:PORT}\", \"${2:8000}\")",
        isSnippet: true,
        detail: "Alias `Berkas.env`",
        doc: "Alias untuk `Berkas.env(nama, bawaan?)`."
      },
      gabungPath: {
        kind: "Method",
        sig: "Berkas.gabungPath(...bagian)",
        params: ["...bagian: Potongan path folder/file"],
        insertText: "gabungPath(\"${1:folder}\", \"${2:file.txt}\")",
        isSnippet: true,
        detail: "Gabungkan path lintas sistem operasi",
        doc: "Menggabungkan segmen jalur file secara aman untuk Windows/Linux/macOS."
      },
      direktoriKerja: {
        kind: "Method",
        sig: "Berkas.direktoriKerja()",
        params: [],
        insertText: "direktoriKerja()",
        isSnippet: false,
        detail: "Ambil path direktori kerja saat ini",
        doc: "Mengembalikan direktori kerja aktif (`cwd`)."
      },
      bacaTeksAsinkron: {
        kind: "Method",
        sig: "Berkas.bacaTeksAsinkron(path)",
        params: ["path: Jalur file teks"],
        insertText: "bacaTeksAsinkron(\"${1:file.txt}\")",
        isSnippet: true,
        detail: "Baca file teks secara asinkron (mengembalikan task, v2.0.1)",
        doc: "Membaca file teks pada task latar; gunakan `tunggu Berkas.bacaTeksAsinkron(...)`.\n\nNative C++23: **Ya** | Alias: `readTextAsync`."
      },
      tulisTeksAsinkron: {
        kind: "Method",
        sig: "Berkas.tulisTeksAsinkron(path, isi)",
        params: ["path: Jalur file tujuan", "isi: Teks yang ditulis"],
        insertText: "tulisTeksAsinkron(\"${1:file.txt}\", ${2:\"isi\"})",
        isSnippet: true,
        detail: "Tulis file teks secara asinkron (mengembalikan task, v2.0.1)",
        doc: "Menulis file teks pada task latar; gunakan `tunggu Berkas.tulisTeksAsinkron(...)`.\n\nNative C++23: **Ya** | Alias: `writeTextAsync`."
      },
      bacaJSONAsinkron: {
        kind: "Method",
        sig: "Berkas.bacaJSONAsinkron(path)",
        params: ["path: Jalur file JSON"],
        insertText: "bacaJSONAsinkron(\"${1:data.json}\")",
        isSnippet: true,
        detail: "Baca & parse JSON secara asinkron (mengembalikan task, v2.0.1)",
        doc: "Membaca dan mengurai file JSON pada task latar.\n\nNative C++23: **Ya** | Alias: `readJSONAsync`."
      },
      tulisJSONAsinkron: {
        kind: "Method",
        sig: "Berkas.tulisJSONAsinkron(path, data)",
        params: ["path: Jalur file JSON", "data: Peta/daftar Mohede"],
        insertText: "tulisJSONAsinkron(\"${1:data.json}\", ${2:{ ok: benar }})",
        isSnippet: true,
        detail: "Tulis file JSON secara asinkron (mengembalikan task, v2.0.1)",
        doc: "Menyimpan data Mohede sebagai JSON pada task latar.\n\nNative C++23: **Ya** | Alias: `writeJSONAsync`."
      }
    }
  },
  Permainan: {
    detail: "Modul Engine Game 2D Desktop (tkinter Canvas, v3)",
    doc: [
      "**`Permainan`** — Engine game 2D desktop bawaan (tkinter Canvas) lengkap dengan game loop 60 FPS, keyboard/mouse real-time, gambar bentuk/sprite, skor, deteksi tabrakan, dan mode uji *headless*.",
      "",
      "```mohede",
      "buat g = Permainan.buat(\"Mohede Arcade\", 800, 600)",
      "g.saatUpdate(tugas(dt) { ... })",
      "g.saatGambar(tugas() { g.bersihkan(\"#0f172a\") })",
      "g.jalankan()",
      "```",
      "",
      "Alias: `Game`, `Kanvas`."
    ].join("\n"),
    members: {
      buat: {
        kind: "Method",
        sig: "Permainan.buat(judul?, lebar?, tinggi?, modeUji?) | Permainan.buat({ judul, lebar, tinggi, modeUji })",
        params: ["judul?: Judul jendela game (atau peta opsi)", "lebar?: Lebar kanvas piksel (default 800)", "tinggi?: Tinggi kanvas piksel (default 600)", "modeUji?: benar untuk mode headless tanpa jendela"],
        insertText: "buat(\"${1:Game Saya}\", ${2:800}, ${3:600})",
        isSnippet: true,
        detail: "Buat jendela game 2D baru",
        doc: "Membuat objek game 2D baru. Setel `{ modeUji: benar }` atau env `MOHEDE_HEADLESS=1` untuk pengujian tanpa jendela GUI."
      },
      cekTabrakan: {
        kind: "Method",
        sig: "Permainan.cekTabrakan(a, b)",
        params: ["a: Peta {x, y, w, h} atau {x, y, r}", "b: Peta {x, y, w, h} atau {x, y, r}"],
        insertText: "cekTabrakan(${1:pemain}, ${2:koin})",
        isSnippet: true,
        detail: "Cek tabrakan dua bentuk 2D",
        doc: "Mengembalikan `benar` bila dua kotak/lingkaran saling bersinggungan."
      },
      warna: {
        kind: "Method",
        sig: "Permainan.warna(nama)",
        params: ["nama: Nama warna Indonesia/Inggris (\"merah\", \"biru\", \"emas\", dll)"],
        insertText: "warna(\"${1:emas}\")",
        isSnippet: true,
        detail: "Ubah nama warna menjadi kode hex",
        doc: "Mengonversi nama warna seperti `\"merah\"`, `\"biru\"`, `\"hijau\"`, `\"emas\"`, `\"ungu\"` menjadi kode hex `#RRGGBB`."
      }
    }
  },
  KlienHTTP: {
    detail: "Modul Klien HTTP Bawaan Zero-Dependency (v1.1)",
    doc: [
      "**`KlienHTTP`** — Klien HTTP ergonomis bawaan (tanpa `pip install requests`) dengan auto-parse JSON dan respons seragam `{ status, ok, teks, json, header }`.",
      "",
      "```mohede",
      "buat resp = KlienHTTP.dapatkan(\"https://api.contoh.id/info\")",
      "jika resp.ok { cetak(resp.json) }",
      "```",
      "",
      "Alias: `Ambil`, `Fetch`."
    ].join("\n"),
    members: {
      dapatkan: { kind: "Method", sig: "KlienHTTP.dapatkan(url, header?, timeout?)", params: ["url: URL tujuan", "header?: Peta header opsional", "timeout?: Batas waktu detik (default 15)"], insertText: "dapatkan(\"${1:https://}\")", isSnippet: true, detail: "Kirim permintaan HTTP GET", doc: "Mengembalikan `{ status, ok, teks, json, header }`. Alias: `get`." },
      kirim: { kind: "Method", sig: "KlienHTTP.kirim(url, body?, header?, timeout?)", params: ["url: URL tujuan", "body?: Peta/daftar (otomatis JSON) atau string", "header?: Peta header opsional", "timeout?: Detik"], insertText: "kirim(\"${1:https://}\", { ${2:kunci}: ${3:\"nilai\"} })", isSnippet: true, detail: "Kirim permintaan HTTP POST", doc: "Mengirim payload JSON/teks dengan metode POST. Alias: `post`." },
      ubah: { kind: "Method", sig: "KlienHTTP.ubah(url, body?, header?, timeout?)", params: ["url: URL tujuan", "body?: Peta/daftar/teks", "header?: Peta header", "timeout?: Detik"], insertText: "ubah(\"${1:https://}\", ${2:data})", isSnippet: true, detail: "Kirim permintaan HTTP PUT", doc: "Memperbarui resource dengan metode PUT. Alias: `put`." },
      hapus: { kind: "Method", sig: "KlienHTTP.hapus(url, header?, timeout?)", params: ["url: URL tujuan", "header?: Peta header", "timeout?: Detik"], insertText: "hapus(\"${1:https://}\")", isSnippet: true, detail: "Kirim permintaan HTTP DELETE", doc: "Menghapus resource dengan metode DELETE. Alias: `delete`." },
      minta: { kind: "Method", sig: "KlienHTTP.minta(metode, url, opsi?)", params: ["metode: Metode HTTP", "url: URL tujuan", "opsi?: Peta { body, json, header, timeout }"], insertText: "minta(\"${1:GET}\", \"${2:https://}\")", isSnippet: true, detail: "Permintaan HTTP umum kustom", doc: "Mengirim permintaan HTTP dengan metode dan opsi lengkap. Alias: `request`." },
      dapatkanAsinkron: { kind: "Method", sig: "KlienHTTP.dapatkanAsinkron(url, header?, timeout?)", params: ["url: URL tujuan", "header?: Peta header opsional", "timeout?: Batas waktu detik"], insertText: "dapatkanAsinkron(\"${1:https://}\")", isSnippet: true, detail: "HTTP GET non-blocking (mengembalikan task, v2.0.1)", doc: "Menjalankan HTTP GET pada task latar; ambil responsnya dengan `tunggu`. Alias: `getAsync`." },
      kirimAsinkron: { kind: "Method", sig: "KlienHTTP.kirimAsinkron(url, body?, header?, timeout?)", params: ["url: URL tujuan", "body?: Peta/daftar/teks", "header?: Peta header", "timeout?: Detik"], insertText: "kirimAsinkron(\"${1:https://}\", ${2:data})", isSnippet: true, detail: "HTTP POST non-blocking (mengembalikan task, v2.0.1)", doc: "Menjalankan HTTP POST pada task latar; ambil responsnya dengan `tunggu`. Alias: `postAsync`." },
      mintaAsinkron: { kind: "Method", sig: "KlienHTTP.mintaAsinkron(metode, url, opsi?)", params: ["metode: Metode HTTP", "url: URL tujuan", "opsi?: Peta { body, json, header, timeout }"], insertText: "mintaAsinkron(\"${1:GET}\", \"${2:https://}\")", isSnippet: true, detail: "Permintaan HTTP umum non-blocking (v2.0.1)", doc: "Menjalankan permintaan HTTP kustom pada task latar. Alias: `requestAsync`." }
    }
  },
  Waktu: {
    detail: "Modul Waktu, Timer Presisi & Pengukur Kecepatan (v1.1)",
    doc: "**`Waktu`** — Pengukuran waktu presisi tinggi, format tanggal, `tidur`, `tidurAsinkron`, dan benchmark blok kode (`Waktu.ukur`).\n\nNative C++23: **Ya** (`sekarang`, `ms`, `tidur`, `tidurAsinkron`, `ukur`) | Alias: `Time`.",
    members: {
      sekarang: { kind: "Method", sig: "Waktu.sekarang()", params: [], insertText: "sekarang()", isSnippet: false, detail: "Timestamp Unix epoch (detik)", doc: "Mengembalikan waktu saat ini dalam detik Unix epoch. Native C++23: **Ya**." },
      ms: { kind: "Method", sig: "Waktu.ms()", params: [], insertText: "ms()", isSnippet: false, detail: "Jam monotonik milidetik presisi tinggi", doc: "Cocok untuk pengukuran performa dan selisih durasi. Native C++23: **Ya**." },
      format: { kind: "Method", sig: "Waktu.format(pola?, timestamp?)", params: ["pola?: Pola strftime (default \"%Y-%m-%d %H:%M:%S\")", "timestamp?: Epoch opsional"], insertText: "format(\"${1:%Y-%m-%d %H:%M:%S}\")", isSnippet: true, detail: "Format tanggal/waktu menjadi teks", doc: "Memformat waktu lokal menggunakan pola `strftime`." },
      iso: { kind: "Method", sig: "Waktu.iso(timestamp?)", params: ["timestamp?: Epoch opsional"], insertText: "iso()", isSnippet: false, detail: "Format ISO-8601 (YYYY-MM-DDTHH:MM:SS)", doc: "Mengembalikan string timestamp standar ISO-8601." },
      tidur: { kind: "Method", sig: "Waktu.tidur(detik)", params: ["detik: Durasi jeda dalam detik (>= 0)"], insertText: "tidur(${1:0.5})", isSnippet: true, detail: "Jeda eksekusi selama N detik", doc: "Menunda eksekusi thread saat ini. Native C++23: **Ya**." },
      tidurAsinkron: { kind: "Method", sig: "Waktu.tidurAsinkron(detik)", params: ["detik: Durasi jeda dalam detik (>= 0)"], insertText: "tidurAsinkron(${1:0.5})", isSnippet: true, detail: "Jeda non-blocking (mengembalikan task, v2.0.1)", doc: "Menunda pada task latar tanpa memblokir pemanggil; gunakan `tunggu Waktu.tidurAsinkron(detik)`. Native C++23: **Ya** | Alias: `sleepAsync`." },
      ukur: { kind: "Method", sig: "Waktu.ukur(tugas() { ... })", params: ["fn: Fungsi tanpa argumen yang diukur durasinya"], insertText: "ukur(tugas() {\n\t$0\n})", isSnippet: true, detail: "Ukur durasi eksekusi -> `{ hasil, ms }`", doc: "Menjalankan `fn()` dan mengembalikan peta `{ hasil, ms }`. Native C++23: **Ya**." }
    }
  },
  Kripto: {
    detail: "Modul Kriptografi, Hash Sandi PBKDF2, HMAC, UUID & Base64 (v1.1)",
    doc: "**`Kripto`** — Modul keamanan bawaan untuk SHA-256/512, HMAC, hashing kata sandi PBKDF2 aman, UUIDv4, token acak CSPRNG, dan Base64.\n\nAlias: `Crypto`.",
    members: {
      sha256: { kind: "Method", sig: "Kripto.sha256(teks)", params: ["teks: String masukan"], insertText: "sha256(${1:teks})", isSnippet: true, detail: "Hash SHA-256 hex", doc: "Menghasilkan digest SHA-256 64 karakter hex." },
      sha512: { kind: "Method", sig: "Kripto.sha512(teks)", params: ["teks: String masukan"], insertText: "sha512(${1:teks})", isSnippet: true, detail: "Hash SHA-512 hex", doc: "Menghasilkan digest SHA-512 128 karakter hex." },
      hmacSha256: { kind: "Method", sig: "Kripto.hmacSha256(kunci, pesan)", params: ["kunci: Secret key", "pesan: Pesan yang ditandatangani"], insertText: "hmacSha256(${1:kunci}, ${2:pesan})", isSnippet: true, detail: "Tanda tangan HMAC-SHA256 hex", doc: "Menghasilkan kode autentikasi pesan HMAC-SHA256." },
      uuid: { kind: "Method", sig: "Kripto.uuid()", params: [], insertText: "uuid()", isSnippet: false, detail: "Buat UUID v4 acak", doc: "Menghasilkan pengenal unik global UUID versi 4." },
      tokenAcak: { kind: "Method", sig: "Kripto.tokenAcak(byte?)", params: ["byte?: Jumlah byte entropi (default 32)"], insertText: "tokenAcak(${1:32})", isSnippet: true, detail: "Token aman URL acak (CSPRNG)", doc: "Menghasilkan token kriptografis aman untuk session/API key." },
      base64Enkode: { kind: "Method", sig: "Kripto.base64Enkode(teks)", params: ["teks: Teks UTF-8"], insertText: "base64Enkode(${1:teks})", isSnippet: true, detail: "Enkode string ke Base64", doc: "Mengubah teks UTF-8 menjadi string Base64." },
      base64Dekode: { kind: "Method", sig: "Kripto.base64Dekode(teksB64)", params: ["teksB64: String Base64"], insertText: "base64Dekode(${1:teksB64})", isSnippet: true, detail: "Dekode Base64 ke teks UTF-8", doc: "Mengembalikan teks asli dari string Base64." },
      sandiHash: { kind: "Method", sig: "Kripto.sandiHash(kataSandi, iterasi?)", params: ["kataSandi: Kata sandi mentah", "iterasi?: Iterasi PBKDF2 (default 120000)"], insertText: "sandiHash(${1:kataSandi})", isSnippet: true, detail: "Hash sandi aman (PBKDF2-HMAC-SHA256 + salt)", doc: "Menghasilkan hash kata sandi bergaram acak siap simpan di database." },
      sandiVerifikasi: { kind: "Method", sig: "Kripto.sandiVerifikasi(kataSandi, hashTersimpan)", params: ["kataSandi: Masukan pengguna", "hashTersimpan: Hash dari Kripto.sandiHash"], insertText: "sandiVerifikasi(${1:kataSandi}, ${2:hashTersimpan})", isSnippet: true, detail: "Verifikasi sandi constant-time", doc: "Membandingkan kata sandi terhadap hash PBKDF2 secara aman terhadap timing attack." }
    }
  },
  Regex: {
    detail: "Modul Ekspresi Reguler / Pola Teks (v1.1)",
    doc: "**`Regex`** — Pencarian, validasi, penggantian, dan pemecahan string berbasis ekspresi reguler (padukan dengan raw string `r\"...\"`).\n\nAlias: `Pola`.",
    members: {
      cocok: { kind: "Method", sig: "Regex.cocok(pola, teks)", params: ["pola: Pola regex (mis. r\"^\\d+$\")", "teks: String target"], insertText: "cocok(r\"${1:pola}\", ${2:teks})", isSnippet: true, detail: "Cek apakah pola cocok di dalam teks", doc: "Mengembalikan `benar` bila `pola` ditemukan pada `teks`. Alias: `test`." },
      cari: { kind: "Method", sig: "Regex.cari(pola, teks)", params: ["pola: Pola regex", "teks: String target"], insertText: "cari(r\"${1:pola}\", ${2:teks})", isSnippet: true, detail: "Cari kecocokan pertama -> `{ teks, mulai, akhir, grup }`", doc: "Mengembalikan peta detail kecocokan pertama atau `kosong`. Alias: `match`." },
      cariSemua: { kind: "Method", sig: "Regex.cariSemua(pola, teks)", params: ["pola: Pola regex", "teks: String target"], insertText: "cariSemua(r\"${1:pola}\", ${2:teks})", isSnippet: true, detail: "Ambil daftar semua kecocokan", doc: "Mengembalikan `daftar` semua kecocokan pada `teks`. Alias: `findAll`." },
      ganti: { kind: "Method", sig: "Regex.ganti(pola, pengganti, teks)", params: ["pola: Pola regex", "pengganti: Teks pengganti", "teks: String sumber"], insertText: "ganti(r\"${1:pola}\", \"${2:baru}\", ${3:teks})", isSnippet: true, detail: "Ganti semua kecocokan pola", doc: "Mengembalikan teks baru hasil substitusi regex. Alias: `replace`." },
      pecah: { kind: "Method", sig: "Regex.pecah(pola, teks)", params: ["pola: Pola pemisah regex", "teks: String sumber"], insertText: "pecah(r\"${1:\\s+}\", ${2:teks})", isSnippet: true, detail: "Pecah teks berdasarkan pola regex", doc: "Mengembalikan `daftar` potongan teks. Alias: `split`." }
    }
  },
  JSON: {
    detail: "Modul Parsing & Serialisasi JSON Cepat (v1.1)",
    doc: "**`JSON`** — Mengurai string JSON ke peta/daftar Mohede (`JSON.urai`) dan mengubah data Mohede menjadi teks JSON (`JSON.teks`).",
    members: {
      urai: { kind: "Method", sig: "JSON.urai(teksJson)", params: ["teksJson: String JSON valid"], insertText: "urai(${1:teksJson})", isSnippet: true, detail: "Parse string JSON ke peta/daftar", doc: "Mengubah string JSON menjadi objek/daftar Mohede. Alias: `parse`." },
      teks: { kind: "Method", sig: "JSON.teks(nilai, rapi?)", params: ["nilai: Peta, daftar, atau nilai", "rapi?: benar untuk indentasi 2 spasi"], insertText: "teks(${1:data}, ${2:benar})", isSnippet: true, detail: "Serialisasi nilai ke string JSON", doc: "Mengubah peta/daftar/nilai menjadi string JSON UTF-8. Alias: `stringify`." }
    }
  },
  Akal: {
    detail: "Pelatihan saraf, Transformer, pencarian, agen dan penyedia model",
    doc: "**`Akal`** — Primitif AI sebagai tipe data kelas satu. `Akal.tanyaAI(prompt, { skema: {...} })` mengembalikan data terstruktur tervalidasi tipe; tanpa API key/endpoint, Akal memakai **fallback offline deterministik** (tidak crash). Endpoint OpenAI-compatible/Gemini/Ollama diatur via env `MOHEDE_AI_ENDPOINT`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OLLAMA_HOST`. Alias: `AI`.",
    members: {
      ...Object.fromEntries([
        ["latih", "data, opsi?", "Latih pengklasifikasi dari [masukan, label]. Masukan berupa teks atau vektor angka. Opsi meliputi lebar, putaran, kelompok, laju dan benih."],
        ["lanjutLatih", "model, data, opsi?", "Latih salinan model dengan bobot awal yang sama dan pengoptimal baru."],
        ["prediksi", "model, masukan", "Kembalikan label, peluang, distribusi dan dikenal."],
        ["evaluasi", "model, data", "Hitung rugi, akurasi dan matriks klasifikasi atau perpleksitas bahasa."],
        ["latihBahasa", "teks, opsi?", "Latih Transformer karakter dengan konteks, lebar, kepala, langkah, laju dan benih."],
        ["hasilkan", "model, awalan, opsi?", "Lanjutkan awalan. Atur panjang, suhu, teratas dan benih."],
        ["vektor", "model, masukan", "Ambil aktivasi tersembunyi dari pengklasifikasi."],
        ["kemiripan", "a, b", "Hitung kemiripan kosinus dua vektor tidak nol."],
        ["simpanModel", "model, jalur", "Simpan model JSON secara atomik dengan izin berkas."],
        ["muatModel", "jalur", "Baca dan periksa struktur model JSON dengan izin berkas."],
        ["cari", "pertanyaan, dokumen, jumlah?", "Peringkat BM25 atas daftar teks. Hasil memuat indeks, teks dan skor."],
        ["agen", "tujuan, opsi", "Gunakan rencana lokal atau llm, daftar alat, dokumen, riwayat dan batas keputusan."]
      ].map(([nama, arg, doc]) => [nama, {
        kind: "Method", sig: "Akal." + nama + "(" + arg + ")", params: arg.split(", "),
        detail: doc.split(".")[0], doc: doc + " Profil aplikasi dengan Python 3.10+."
      }])),
      klasifikasi: { kind: "Method", sig: "Akal.klasifikasi(pesan, contoh)", params: ["pesan","contoh"], detail: "Naive Bayes lokal dari pasangan [label, teks].", doc: "Naive Bayes lokal dari pasangan [label, teks]." },
      tanyaAI: { kind: "Method", sig: "Akal.tanyaAI(prompt, opsi?)", params: ["prompt: Instruksi/diajuan teks", "opsi?: Peta { skema, model, endpoint, timeout, ketat }"], insertText: "tanyaAI(\"${1:prompt}\", { skema: { ${2:jawaban}: \"teks\" } })", isSnippet: true, detail: "Tanya AI dengan skema output terstruktur", doc: "Memanggil LLM (OpenAI/Gemini/Ollama) atau fallback offline deterministik; hasil divalidasi terhadap `skema` bila diberikan. Alias global: `tanyaAI(...)`." },
      tanya: { kind: "Method", sig: "Akal.tanya(prompt, opsi?)", params: ["prompt: Teks pertanyaan"], insertText: "tanya(\"${1:prompt}\")", isSnippet: true, detail: "Alias tanyaAI", doc: "Alias singkat `tanyaAI`." },
      ringkas: { kind: "Method", sig: "Akal.ringkas(teks)", params: ["teks: Teks yang diringkas"], insertText: "ringkas(${1:teks})", isSnippet: true, detail: "Ringkas teks via AI (offline-safe)", doc: "Mengembalikan peta `{ ringkasan }`." },
      status: { kind: "Method", sig: "Akal.status()", params: [], insertText: "status()", isSnippet: false, detail: "Status penyedia AI", doc: "Mengembalikan `{ tersedia, penyedia, model }`." },
      validasi: { kind: "Method", sig: "Akal.validasi(data, skema)", params: ["data: Nilai yang diperiksa", "skema: Peta skema tipe"], insertText: "validasi(${1:data}, { ${2:kunci}: \"teks\" })", isSnippet: true, detail: "Validasi data terhadap skema", doc: "Mengembalikan `benar` bila data memenuhi skema." }
    }
  },
  Jendela: {
    detail: "Modul GUI Desktop Native Windows (tkinter, v2.0)",
    doc: "**`Jendela`** — Aplikasi desktop native tanpa browser: `Jendela.buat(judul, lebar, tinggi)` lalu `label`, `tombol` (dengan callback), `masukan`, `area`, dan `tampilkan()`. Mode headless (`{ modeUji: benar }` / env `MOHEDE_HEADLESS=1`) untuk pengujian. Alias: `Window`.",
    members: {
      pesan: { kind: "Method", sig: "Jendela.pesan(judul, isi)", params: ["judul","isi"], detail: "Dialog pesan Windows. Mode uji memakai MOHEDE_HEADLESS=1.", doc: "Dialog pesan Windows. Mode uji memakai MOHEDE_HEADLESS=1." },
      buat: { kind: "Method", sig: "Jendela.buat(judul?, lebar?, tinggi?)", params: ["judul?: Judul jendela", "lebar?: Lebar piksel", "tinggi?: Tinggi piksel"], insertText: "buat(\"${1:Jendela Saya}\", ${2:800}, ${3:500})", isSnippet: true, detail: "Buat jendela aplikasi desktop", doc: "Membuat jendela tkinter native; opsi peta `{ modeUji: benar }` untuk headless." }
    }
  }
};

// Alias modul (Server/Http -> Layanan, Web/UI -> Tampilan, DB/Database -> BasisData, File -> Berkas, Game/Kanvas -> Permainan, Ambil/Fetch -> KlienHTTP, Time -> Waktu, Crypto -> Kripto, Pola -> Regex)
const MODULE_ALIASES = {
  Server: "Layanan",
  Http: "Layanan",
  Web: "Tampilan",
  UI: "Tampilan",
  DB: "BasisData",
  Database: "BasisData",
  File: "Berkas",
  Game: "Permainan",
  Kanvas: "Permainan",
  Ambil: "KlienHTTP",
  Fetch: "KlienHTTP",
  Time: "Waktu",
  Crypto: "Kripto",
  Pola: "Regex",
  AI: "Akal",
  Window: "Jendela"
};

// ---------------------------------------------------------------------------
// Member untuk Instance Objek (app, req, res, db, g, list, string, map)
// ---------------------------------------------------------------------------
const INSTANCE_MEMBERS = {
  LayananInstance: {
    dapatkan: { kind: "Method", sig: "app.dapatkan(path, handler)", params: ["path: Pola URL (mendukung :param)", "handler: tugas(req, res) { ... }"], insertText: "dapatkan(\"${1:/}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP GET (v3)", doc: "Mendaftarkan handler untuk request `GET` pada `path`. Alias: `get`." },
    tambah: { kind: "Method", sig: "app.tambah(path, handler)", params: ["path: Pola URL", "handler: tugas(req, res) { ... }"], insertText: "tambah(\"${1:/api/items}\", tugas(req, res) {\n\tbuat data = req.json\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP POST (v3)", doc: "Mendaftarkan handler untuk request `POST` pada `path`. Alias: `post`." },
    ubah: { kind: "Method", sig: "app.ubah(path, handler)", params: ["path: Pola URL (mis. /api/items/:id)", "handler: tugas(req, res) { ... }"], insertText: "ubah(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP PUT (v3)", doc: "Mendaftarkan handler untuk request `PUT` pada `path`. Alias: `put`." },
    hapus: { kind: "Method", sig: "app.hapus(path, handler)", params: ["path: Pola URL (mis. /api/items/:id)", "handler: tugas(req, res) { ... }"], insertText: "hapus(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP DELETE (v3)", doc: "Mendaftarkan handler untuk request `DELETE` pada `path`. Alias: `delete`." },
    perbarui: { kind: "Method", sig: "app.perbarui(path, handler)", params: ["path: Pola URL", "handler: tugas(req, res) { ... }"], insertText: "perbarui(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP PATCH (v3)", doc: "Mendaftarkan handler untuk request `PATCH` pada `path`. Alias: `patch`." },
    rute: { kind: "Method", sig: "app.rute(metode, path, handler)", params: ["metode: Metode HTTP", "path: Pola URL", "handler: tugas(req, res) { ... }"], insertText: "rute(\"${1:GET}\", \"${2:/path}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan route HTTP umum", doc: "Mendaftarkan route dengan metode HTTP kustom. Alias: `route`." },
    statis: { kind: "Method", sig: "app.statis(folder, prefix?)", params: ["folder: Folder file statis", "prefix?: Prefix URL (default: \"/static\")"], insertText: "statis(\"${1:assets}\", \"${2:/assets}\")", isSnippet: true, detail: "Sajikan file statis (HTTP 206 Range, ETag/304, Gzip otomatis)", doc: "Menyajikan file statis dari `folder` pada URL `prefix` dengan proteksi path-traversal, dukungan HTTP 206 Partial Content (video/audio scrubbing), `ETag`/`304 Not Modified`, dan kompresi `gzip` otomatis." },
    aktifkanHotReload: { kind: "Method", sig: "app.aktifkanHotReload()", params: [], insertText: "aktifkanHotReload()", isSnippet: false, detail: "Aktifkan SSE Live-Reload browser (v3.1)", doc: "Mengaktifkan endpoint SSE `/___mohede_reload` dan menyuntikkan klien auto-refresh ke respons HTML (otomatis aktif saat menjalankan `python mohede.py dev`)." },
    picuReload: { kind: "Method", sig: "app.picuReload()", params: [], insertText: "picuReload()", isSnippet: false, detail: "Picu pembaruan layar browser via SSE Hot-Reload (v3.1)", doc: "Mengirim sinyal reload ke seluruh tab browser yang tersambung ke `/___mohede_reload`." },
    jalankan: { kind: "Method", sig: "app.jalankan(port?)", params: ["port?: Nomor port HTTP (default: 8000)"], insertText: "jalankan(${1:8000})", isSnippet: true, detail: "Jalankan server HTTP (blocking)", doc: "Menjalankan server HTTP lokal di `http://localhost:<port>` hingga dihentikan dengan Ctrl+C." },
    mulaiDiThread: { kind: "Method", sig: "app.mulaiDiThread(port?)", params: ["port?: Nomor port (0 untuk port acak)"], insertText: "mulaiDiThread(${1:8000})", isSnippet: true, detail: "Jalankan server di thread latar belakang", doc: "Menjalankan server HTTP secara non-blocking dan mengembalikan handle berisi `port()`, `url`, dan `berhenti()`." },
    tangani: { kind: "Method", sig: "app.tangani(metode, path, body?, headers?)", params: ["metode: GET/POST/PUT/DELETE", "path: Path + query", "body?: Peta/teks body opsional", "headers?: Peta header opsional"], insertText: "tangani(\"${1:GET}\", \"${2:/}\")", isSnippet: true, detail: "Uji route in-process tanpa socket", doc: "Mensimulasikan permintaan HTTP langsung ke router tanpa membuka socket jaringan — cocok untuk pengujian otomatis." },
    berhenti: { kind: "Method", sig: "app.berhenti()", params: [], insertText: "berhenti()", isSnippet: false, detail: "Hentikan server", doc: "Menghentikan server HTTP yang sedang berjalan." },
    routes: { kind: "Property", detail: "Daftar route terdaftar", doc: "Properti berisi daftar string semua route yang terdaftar pada server." },
    name: { kind: "Property", detail: "Nama aplikasi server", doc: "Nama aplikasi server yang diberikan saat `Layanan.buat(...)`." },
    get: { kind: "Method", sig: "app.get(path, handler)", params: ["path", "handler"], insertText: "get(\"${1:/}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Alias `app.dapatkan`", doc: "Alias Inggris untuk `app.dapatkan(path, handler)`." },
    post: { kind: "Method", sig: "app.post(path, handler)", params: ["path", "handler"], insertText: "post(\"${1:/api/items}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Alias `app.tambah`", doc: "Alias Inggris untuk `app.tambah(path, handler)`." },
    put: { kind: "Method", sig: "app.put(path, handler)", params: ["path", "handler"], insertText: "put(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Alias `app.ubah`", doc: "Alias Inggris untuk `app.ubah(path, handler)`." },
    delete: { kind: "Method", sig: "app.delete(path, handler)", params: ["path", "handler"], insertText: "delete(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Alias `app.hapus`", doc: "Alias Inggris untuk `app.hapus(path, handler)`." },
    patch: { kind: "Method", sig: "app.patch(path, handler)", params: ["path", "handler"], insertText: "patch(\"${1:/api/items/:id}\", tugas(req, res) {\n\t$0\n})", isSnippet: true, detail: "Alias `app.perbarui`", doc: "Alias Inggris untuk `app.perbarui(path, handler)`." }
  },
  RequestInstance: {
    params: { kind: "Property", detail: "Peta parameter path (:id)", doc: "Parameter dinamis dari pola route, misalnya `req.params.id` untuk `/api/items/:id`." },
    query: { kind: "Property", detail: "Peta parameter query string (?k=v)", doc: "Parameter query string dari URL, misalnya `req.query.cari`." },
    headers: { kind: "Property", detail: "Peta header HTTP (huruf kecil)", doc: "Header permintaan HTTP dengan nama kunci huruf kecil." },
    method: { kind: "Property", detail: "Metode HTTP (GET, POST, dll)", doc: "Metode permintaan HTTP dalam huruf besar." },
    path: { kind: "Property", detail: "Jalur URL permintaan", doc: "Path URL tanpa query string." },
    body: { kind: "Property", detail: "Body mentah sebagai teks UTF-8", doc: "Isi body permintaan dalam bentuk string mentah." },
    json: { kind: "Property", detail: "Body JSON ter-parse (atau kosong)", doc: "Objek/daftar hasil parsing JSON body otomatis, atau `kosong` jika bukan JSON valid." },
    jsonValid: { kind: "Property", detail: "Logika validitas JSON body", doc: "Bernilai `benar` jika body permintaan berhasil di-parse sebagai JSON." },
    ambilParam: { kind: "Method", sig: "req.ambilParam(nama, bawaan?)", params: ["nama: Nama parameter path", "bawaan?: Nilai default"], insertText: "ambilParam(\"${1:id}\")", isSnippet: true, detail: "Ambil nilai parameter path", doc: "Mengambil parameter path dengan nilai bawaan opsional." },
    ambilQuery: { kind: "Method", sig: "req.ambilQuery(nama, bawaan?)", params: ["nama: Nama parameter query", "bawaan?: Nilai default"], insertText: "ambilQuery(\"${1:cari}\", \"${2:}\")", isSnippet: true, detail: "Ambil nilai parameter query", doc: "Mengambil parameter query string dengan nilai bawaan opsional." }
  },
  ResponseInstance: {
    status: { kind: "Method", sig: "res.status(kode)", params: ["kode: Kode status HTTP (mis. 200, 201, 400, 404)"], insertText: "status(${1:200})", isSnippet: true, detail: "Atur status HTTP (bisa dirantai)", doc: "Mengatur kode status HTTP dan mengembalikan `res` agar bisa dirantai: `res.status(201).json({...})`." },
    json: { kind: "Method", sig: "res.json(data)", params: ["data: Peta, daftar, atau nilai JSON"], insertText: "json({ ${1:ok}: ${2:benar} })", isSnippet: true, detail: "Kirim respons application/json", doc: "Mengubah `data` menjadi JSON UTF-8 dan mengirimkannya sebagai respons." },
    html: { kind: "Method", sig: "res.html(konten)", params: ["konten: String HTML (mis. dari Tampilan.halaman)"], insertText: "html(${1:Tampilan.halaman(\"Judul\", isi)})", isSnippet: true, detail: "Kirim respons text/html", doc: "Mengirimkan dokumen atau fragmen HTML dengan `Content-Type: text/html; charset=utf-8`." },
    teks: { kind: "Method", sig: "res.teks(pesan)", params: ["pesan: String teks polos"], insertText: "teks(\"${1:OK}\")", isSnippet: true, detail: "Kirim respons text/plain", doc: "Mengirimkan teks polos UTF-8. Alias: `text`." },
    kirim: { kind: "Method", sig: "res.kirim(nilai)", params: ["nilai: Peta/daftar (JSON), HTML, atau teks"], insertText: "kirim(${1:nilai})", isSnippet: true, detail: "Kirim respons otomatis sesuai tipe", doc: "Mendeteksi otomatis tipe konten (JSON, HTML, atau teks polos). Alias: `send`." },
    header: { kind: "Method", sig: "res.header(nama, nilai)", params: ["nama: Nama header HTTP", "nilai: Nilai header"], insertText: "header(\"${1:X-App}\", \"${2:Mohede}\")", isSnippet: true, detail: "Tambahkan header HTTP (bisa dirantai)", doc: "Menambahkan/mengubah header respons HTTP dan mengembalikan `res`." },
    alihkan: { kind: "Method", sig: "res.alihkan(url)", params: ["url: URL tujuan redirect (302)"], insertText: "alihkan(\"${1:/}\")", isSnippet: true, detail: "Redirect HTTP 302 ke URL lain", doc: "Mengalihkan browser ke `url` dengan status 302. Alias: `redirect`." },
    redirect: { kind: "Method", sig: "res.redirect(url)", params: ["url: URL tujuan"], insertText: "redirect(\"${1:/}\")", isSnippet: true, detail: "Alias `res.alihkan`", doc: "Alias Inggris untuk `res.alihkan(url)`." },
    statusCode: { kind: "Property", detail: "Kode status HTTP respons", doc: "Properti kode status HTTP saat ini (berguna pada hasil `app.tangani(...)`)." },
    body: { kind: "Property", detail: "Isi body respons sebagai teks", doc: "Properti isi body respons (berguna pada hasil `app.tangani(...)`)." }
  },
  DBInstance: {
    eksekusi: { kind: "Method", sig: "db.eksekusi(sql, params?)", params: ["sql: Perintah SQL (CREATE/INSERT/UPDATE/DELETE)", "params?: Daftar parameter untuk placeholder ?"], insertText: "eksekusi(\"${1:INSERT INTO tabel (nama) VALUES (?)}\", [${2:nilai}])", isSnippet: true, detail: "Jalankan perintah SQL tulis/DDL", doc: "Menjalankan perintah SQL. Mengembalikan `{ rowcount, lastInsertId, id }` untuk perintah non-SELECT." },
    query: { kind: "Method", sig: "db.query(sql, params?)", params: ["sql: Perintah SELECT", "params?: Daftar parameter ?"], insertText: "query(\"${1:SELECT * FROM tabel}\")", isSnippet: true, detail: "Ambil semua baris hasil SELECT", doc: "Mengembalikan `daftar` berisi peta (`objek`) untuk setiap baris hasil query." },
    satu: { kind: "Method", sig: "db.satu(sql, params?)", params: ["sql: Perintah SELECT", "params?: Daftar parameter ?"], insertText: "satu(\"${1:SELECT * FROM tabel WHERE id = ?}\", [${2:id}])", isSnippet: true, detail: "Ambil satu baris pertama (atau kosong)", doc: "Mengembalikan satu peta baris pertama hasil SELECT, atau `kosong` jika tidak ada hasil. Alias: `ambilSatu`, `one`." },
    ambilSatu: { kind: "Method", sig: "db.ambilSatu(sql, params?)", params: ["sql: Perintah SELECT", "params?: Daftar parameter ?"], insertText: "ambilSatu(\"${1:SELECT * FROM tabel WHERE id = ?}\", [${2:id}])", isSnippet: true, detail: "Alias `db.satu`", doc: "Alias untuk `db.satu(sql, params?)`." },
    jalankan: { kind: "Method", sig: "db.jalankan(sql, params?)", params: ["sql: Perintah SQL", "params?: Daftar parameter ?"], insertText: "jalankan(\"${1:SQL}\")", isSnippet: true, detail: "Alias `db.eksekusi`", doc: "Alias untuk `db.eksekusi(sql, params?)`." },
    mulaiTransaksi: { kind: "Method", sig: "db.mulaiTransaksi()", params: [], insertText: "mulaiTransaksi()", isSnippet: false, detail: "Mulai transaksi SQL (BEGIN)", doc: "Memulai transaksi database SQLite." },
    commit: { kind: "Method", sig: "db.commit()", params: [], insertText: "commit()", isSnippet: false, detail: "Simpan perubahan transaksi (COMMIT)", doc: "Menyimpan perubahan transaksi yang tertunda." },
    rollback: { kind: "Method", sig: "db.rollback()", params: [], insertText: "rollback()", isSnippet: false, detail: "Batalkan transaksi (ROLLBACK)", doc: "Membatalkan perubahan pada transaksi aktif." },
    tutup: { kind: "Method", sig: "db.tutup()", params: [], insertText: "tutup()", isSnippet: false, detail: "Tutup koneksi database", doc: "Menutup koneksi SQLite dengan bersih." },
    path: { kind: "Property", detail: "Path file database SQLite", doc: "Jalur file SQLite atau `\":memory:\"`." }
  },
  PentasInstance: Object.fromEntries([
    ["kotak", "lebar, tinggi, tebal, warna", "Buat balok"],
    ["bola", "radius, warna", "Buat bola"],
    ["tabung", "radius, tinggi, warna", "Buat tabung"],
    ["kelompok", "", "Kelompokkan objek dalam ruang lokal"],
    ["pandang", "x, y, z, tx, ty, tz", "Tempatkan kamera dan arahkan ke target"],
    ["posisi", "objek, x, y, z", "Atur posisi objek"],
    ["putar", "objek, x, y, z", "Atur rotasi dalam radian"],
    ["badan", "objek, opsi", "Tambahkan fisika. Massa nol untuk benda statis"],
    ["lepasBadan", "objek", "Lepas benda dari simulasi fisika"],
    ["sentuh", "a, b", "Uji irisan dua benda"],
    ["bidik", "x, y", "Cari objek pada koordinat layar"],
    ["model", "teksOBJ, warna", "Muat model Wavefront OBJ sederhana"],
    ["fisika", "dt", "Simulasikan satu langkah manual"],
    ["gambar", "", "Gambar satu bingkai"],
    ["tombol", "kode", "Periksa tombol yang sedang ditekan"],
    ["mulai", "langkah, gambar?", "Jalankan simulasi 60 langkah per detik"],
    ["henti", "", "Hentikan animasi"],
    ["hapus", "objek, bersihkan?", "Keluarkan objek dari adegan"],
    ["tutup", "", "Lepas pengendali dan sumber daya"]
  ].map(([nama, args, detail]) => [nama, {
    kind: "Method", sig: `dunia.${nama}(${args})`, params: args ? args.split(", ") : [], detail, doc: detail
  }])),
  GameInstance: {
    saatUpdate: { kind: "Method", sig: "g.saatUpdate(tugas(dt) { ... })", params: ["callback: Fungsi pembaruan logika per frame menerima dt (detik)"], insertText: "saatUpdate(tugas(dt) {\n\t$0\n})", isSnippet: true, detail: "Daftarkan callback logika game loop", doc: "Dipanggil setiap frame (~60 FPS) dengan delta waktu `dt` (detik). Alias: `onUpdate`." },
    saatGambar: { kind: "Method", sig: "g.saatGambar(tugas() { ... })", params: ["callback: Fungsi render frame"], insertText: "saatGambar(tugas() {\n\tg.bersihkan(\"#0f172a\")\n\t$0\n})", isSnippet: true, detail: "Daftarkan callback render kanvas", doc: "Dipanggil setiap frame untuk menggambar objek pada kanvas. Alias: `onDraw`." },
    saatTombol: { kind: "Method", sig: "g.saatTombol(tugas(tombol) { ... })", params: ["callback: Fungsi saat tombol ditekan"], insertText: "saatTombol(tugas(tombol) {\n\t$0\n})", isSnippet: true, detail: "Callback event penekanan tombol", doc: "Dipanggil saat tombol keyboard ditekan. Alias: `onKey`." },
    saatKlik: { kind: "Method", sig: "g.saatKlik(tugas(x, y) { ... })", params: ["callback: Fungsi saat mouse diklik pada (x, y)"], insertText: "saatKlik(tugas(x, y) {\n\t$0\n})", isSnippet: true, detail: "Callback klik mouse pada kanvas", doc: "Dipanggil saat pengguna mengklik kanvas pada koordinat `(x, y)`. Alias: `onClick`." },
    jalankan: { kind: "Method", sig: "g.jalankan(jumlahFrameHeadless?)", params: ["jumlahFrameHeadless?: Jumlah frame saat modeUji (default: 120)"], insertText: "jalankan()", isSnippet: false, detail: "Mulai game loop utama", doc: "Membuka jendela tkinter dan memulai loop 60 FPS (atau menjalankan frame deterministik pada mode headless)." },
    langkah: { kind: "Method", sig: "g.langkah(dt?)", params: ["dt?: Delta waktu detik (default 1/60)"], insertText: "langkah(${1:0.016})", isSnippet: true, detail: "Jalankan satu frame manual (mode uji)", doc: "Menjalankan satu siklus update + gambar secara manual untuk pengujian deterministik." },
    bersihkan: { kind: "Method", sig: "g.bersihkan(warna?)", params: ["warna?: Warna latar (nama warna atau #hex)"], insertText: "bersihkan(\"${1:#0f172a}\")", isSnippet: true, detail: "Bersihkan layar dengan warna latar", doc: "Menghapus gambar frame sebelumnya dan mengisi latar kanvas dengan `warna`." },
    aturLatar: { kind: "Method", sig: "g.aturLatar(warna)", params: ["warna: Warna latar"], insertText: "aturLatar(\"${1:#0f172a}\")", isSnippet: true, detail: "Atur warna latar belakang kanvas", doc: "Mengubah warna latar default kanvas." },
    gambarKotak: { kind: "Method", sig: "g.gambarKotak(x, y, lebar, tinggi, warna?)", params: ["x: Koordinat kiri", "y: Koordinat atas", "lebar: Lebar kotak", "tinggi: Tinggi kotak", "warna?: Warna isi (default #38bdf8)"], insertText: "gambarKotak(${1:x}, ${2:y}, ${3:lebar}, ${4:tinggi}, \"${5:biru}\")", isSnippet: true, detail: "Gambar persegi panjang", doc: "Menggambar kotak berisi warna pada posisi `(x, y)` dengan ukuran `lebar × tinggi`." },
    gambarLingkaran: { kind: "Method", sig: "g.gambarLingkaran(x, y, radius, warna?)", params: ["x: Pusat X", "y: Pusat Y", "radius: Jari-jari", "warna?: Warna isi (default #eab308)"], insertText: "gambarLingkaran(${1:x}, ${2:y}, ${3:14}, \"${4:emas}\")", isSnippet: true, detail: "Gambar lingkaran", doc: "Menggambar lingkaran berpusat di `(x, y)` dengan jari-jari `radius`." },
    gambarTeks: { kind: "Method", sig: "g.gambarTeks(x, y, teks, warna?, ukuran?, rata?)", params: ["x: Koordinat X", "y: Koordinat Y", "teks: Teks yang ditampilkan", "warna?: Warna teks (default #f8fafc)", "ukuran?: Ukuran font (default 16)", "rata?: Perataan \"kiri\" | \"tengah\" | \"kanan\" (default \"tengah\")"], insertText: "gambarTeks(${1:16}, ${2:24}, ${3:\"Skor: \" + skor}, \"${4:#f8fafc}\", ${5:18}, \"${6:kiri}\")", isSnippet: true, detail: "Gambar teks HUD/label pada kanvas", doc: "Menampilkan teks pada posisi `(x, y)`. Gunakan `\"kiri\"` sebagai argumen ke-6 agar teks di tepi kiri tidak terpotong." },
    gambarGaris: { kind: "Method", sig: "g.gambarGaris(x1, y1, x2, y2, warna?)", params: ["x1: Titik awal X", "y1: Titik awal Y", "x2: Titik akhir X", "y2: Titik akhir Y", "warna?: Warna garis"], insertText: "gambarGaris(${1:x1}, ${2:y1}, ${3:x2}, ${4:y2}, \"${5:putih}\")", isSnippet: true, detail: "Gambar segmen garis", doc: "Menggambar garis lurus dari `(x1, y1)` ke `(x2, y2)`." },
    gambarSprite: { kind: "Method", sig: "g.gambarSprite(jalurGambar, x, y)", params: ["jalurGambar: Path file .gif / .png", "x: Koordinat X", "y: Koordinat Y"], insertText: "gambarSprite(\"${1:sprite.png}\", ${2:x}, ${3:y})", isSnippet: true, detail: "Gambar sprite dari file gambar", doc: "Memuat dan menggambar file gambar (`.png`/`.gif`) pada `(x, y)`." },
    tombolDitekan: { kind: "Method", sig: "g.tombolDitekan(kode)", params: ["kode: \"kiri\"/\"kanan\"/\"atas\"/\"bawah\"/\"spasi\"/\"a\"/\"ArrowLeft\"/..."], insertText: "tombolDitekan(\"${1:kanan}\")", isSnippet: true, detail: "Cek apakah tombol sedang ditekan", doc: "Mengembalikan `benar` selama tombol `kode` ditahan. Mendukung nama Indonesia (`\"kiri\"`, `\"kanan\"`, `\"atas\"`, `\"bawah\"`, `\"spasi\"`) maupun Inggris (`\"ArrowLeft\"`, `\"a\"`, dll)." },
    aturTombolDitekan: { kind: "Method", sig: "g.aturTombolDitekan(kode, ditekan?)", params: ["kode: Nama tombol", "ditekan?: benar/salah (default benar)"], insertText: "aturTombolDitekan(\"${1:kanan}\", ${2:benar})", isSnippet: true, detail: "Simulasikan input tombol (mode uji)", doc: "Mengatur status tombol secara terprogram untuk pengujian headless." },
    posisiMouse: { kind: "Method", sig: "g.posisiMouse()", params: [], insertText: "posisiMouse()", isSnippet: false, detail: "Ambil koordinat mouse `{ x, y }`", doc: "Mengembalikan peta `{ x, y }` posisi kursor mouse terakhir pada kanvas." },
    klikMouse: { kind: "Method", sig: "g.klikMouse()", params: [], insertText: "klikMouse()", isSnippet: false, detail: "Cek apakah tombol kiri mouse ditekan", doc: "Mengembalikan `benar` bila tombol mouse kiri sedang ditekan." },
    cekTabrakan: { kind: "Method", sig: "g.cekTabrakan(a, b)", params: ["a: Peta {x,y,w,h} atau {x,y,r}", "b: Peta {x,y,w,h} atau {x,y,r}"], insertText: "cekTabrakan(${1:pemain}, ${2:koin})", isSnippet: true, detail: "Deteksi tabrakan dua objek game", doc: "Mengembalikan `benar` jika objek `a` dan `b` bertabrakan." },
    tambahSkor: { kind: "Method", sig: "g.tambahSkor(nilai?)", params: ["nilai?: Poin yang ditambahkan (default 1)"], insertText: "tambahSkor(${1:10})", isSnippet: true, detail: "Tambahkan skor game", doc: "Menambah skor internal engine game dan mengembalikan skor terbaru." },
    aturSkor: { kind: "Method", sig: "g.aturSkor(nilai)", params: ["nilai: Skor baru"], insertText: "aturSkor(${1:0})", isSnippet: true, detail: "Tetapkan skor game", doc: "Mengubah skor internal engine game ke `nilai`." },
    ambilSkor: { kind: "Method", sig: "g.ambilSkor()", params: [], insertText: "ambilSkor()", isSnippet: false, detail: "Ambil skor saat ini", doc: "Mengembalikan skor yang tercatat di engine game." },
    aturUkuran: { kind: "Method", sig: "g.aturUkuran(lebar, tinggi)", params: ["lebar: Lebar baru", "tinggi: Tinggi baru"], insertText: "aturUkuran(${1:800}, ${2:600})", isSnippet: true, detail: "Ubah ukuran kanvas game", doc: "Mengubah lebar dan tinggi kanvas secara dinamis." },
    tutup: { kind: "Method", sig: "g.tutup()", params: [], insertText: "tutup()", isSnippet: false, detail: "Tutup jendela game", doc: "Menghentikan loop game dan menutup jendela." },
    judul: { kind: "Property", detail: "Judul jendela game", doc: "Judul jendela game saat ini." },
    lebar: { kind: "Property", detail: "Lebar kanvas (piksel)", doc: "Lebar kanvas dalam piksel." },
    tinggi: { kind: "Property", detail: "Tinggi kanvas (piksel)", doc: "Tinggi kanvas dalam piksel." },
    skor: { kind: "Property", detail: "Skor game saat ini", doc: "Properti baca/tulis untuk skor game." },
    frame: { kind: "Property", detail: "Nomor frame saat ini", doc: "Jumlah frame yang telah dijalankan oleh game loop." }
  },
  ListInstance: {
    push: { kind: "Method", sig: "daftar.push(...elemen)", params: ["...elemen: Elemen yang ditambahkan"], insertText: "push(${1:elemen})", isSnippet: true, detail: "Tambahkan elemen ke akhir daftar", doc: "Menambahkan satu atau lebih elemen ke akhir daftar.\n\nNative C++23: **Ya**." },
    pop: { kind: "Method", sig: "daftar.pop(indeks?)", params: ["indeks?: Posisi (default: -1)"], insertText: "pop()", isSnippet: false, detail: "Hapus dan kembalikan elemen daftar", doc: "Mengambil dan menghapus elemen terakhir (atau pada indeks tertentu).\n\nNative C++23: **Ya**." },
    len: { kind: "Method", sig: "daftar.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah elemen daftar", doc: "Mengembalikan jumlah elemen (sama seperti `panjang(daftar)`).\n\nNative C++23: **Ya**." },
    contains: { kind: "Method", sig: "daftar.contains(item)", params: ["item: Nilai yang dicari"], insertText: "contains(${1:item})", isSnippet: true, detail: "Cek apakah item ada di daftar", doc: "Mengembalikan `benar` jika `item` terdapat di dalam daftar. Alias: `includes`.\n\nNative C++23: **Ya**." },
    index: { kind: "Method", sig: "daftar.index(item)", params: ["item: Nilai yang dicari"], insertText: "index(${1:item})", isSnippet: true, detail: "Cari indeks pertama item (-1 jika tidak ada)", doc: "Mengembalikan indeks pertama kemunculan `item`, atau `-1` jika tidak ditemukan.\n\nNative C++23: **Ya**." },
    join: { kind: "Method", sig: "daftar.join(pemisah?)", params: ["pemisah?: Pemisah teks (default: \", \")"], insertText: "join(\"${1:, }\")", isSnippet: true, detail: "Gabungkan elemen daftar menjadi teks", doc: "Menggabungkan semua elemen daftar menjadi string.\n\nNative C++23: **Ya**." },
    peta: { kind: "Method", sig: "daftar.peta(tugas(x) => ...)", params: ["fn: Fungsi transformasi tiap elemen"], insertText: "peta(tugas(${1:x}) => ${2:x})", isSnippet: true, detail: "Transformasi tiap elemen menjadi daftar baru (v1.1)", doc: "Mengembalikan daftar baru hasil pemetaan setiap elemen. Alias: `map`.\n\nNative C++23: **Ya**." },
    saring: { kind: "Method", sig: "daftar.saring(tugas(x) => kondisi)", params: ["fn: Predikat penyaring"], insertText: "saring(tugas(${1:x}) => ${2:x > 0})", isSnippet: true, detail: "Saring elemen sesuai predikat (v1.1)", doc: "Mengembalikan daftar baru berisi elemen yang memenuhi kondisi. Alias: `filter`.\n\nNative C++23: **Ya**." },
    lipat: { kind: "Method", sig: "daftar.lipat(tugas(acc, x) => ..., awal?)", params: ["fn: Fungsi akumulator", "awal?: Nilai awal opsional"], insertText: "lipat(tugas(acc, x) => acc + x, ${1:0})", isSnippet: true, detail: "Reduksi daftar menjadi satu nilai (v1.1)", doc: "Mengakumulasi seluruh elemen daftar. Alias: `reduce`.\n\nNative C++23: **Ya**." },
    urut: { kind: "Method", sig: "daftar.urut(kunciFn?)", params: ["kunciFn?: Fungsi kunci pengurutan opsional"], insertText: "urut()", isSnippet: false, detail: "Kembalikan salinan daftar terurut (v1.1)", doc: "Mengurutkan daftar secara menaik tanpa mengubah daftar asli. Alias: `sort`.\n\nNative C++23: **Ya**." },
    balik: { kind: "Method", sig: "daftar.balik()", params: [], insertText: "balik()", isSnippet: false, detail: "Kembalikan salinan daftar urutan terbalik (v1.1)", doc: "Membalik urutan elemen daftar. Alias: `reverse`.\n\nNative C++23: **Ya**." },
    irisan: { kind: "Method", sig: "daftar.irisan(awal, akhir?)", params: ["awal: Indeks mulai", "akhir?: Indeks batas eksklusif"], insertText: "irisan(${1:0}, ${2:3})", isSnippet: true, detail: "Ambil potongan sub-daftar (v1.1)", doc: "Mengembalikan irisan elemen `[awal..akhir)`. Alias: `slice`.\n\nNative C++23: **Ya**." },
    jumlah: { kind: "Method", sig: "daftar.jumlah()", params: [], insertText: "jumlah()", isSnippet: false, detail: "Total penjumlahan daftar angka (v1.1)", doc: "Menjumlahkan semua angka di dalam daftar. Alias: `sum`.\n\nNative C++23: **Ya**." }
  },
  StringInstance: {
    upper: { kind: "Method", sig: "teks.upper()", params: [], insertText: "upper()", isSnippet: false, detail: "Ubah menjadi HURUF BESAR", doc: "Mengembalikan salinan teks dalam huruf kapital.\n\nNative C++23: **Ya**." },
    lower: { kind: "Method", sig: "teks.lower()", params: [], insertText: "lower()", isSnippet: false, detail: "Ubah menjadi huruf kecil", doc: "Mengembalikan salinan teks dalam huruf kecil.\n\nNative C++23: **Ya**." },
    trim: { kind: "Method", sig: "teks.trim()", params: [], insertText: "trim()", isSnippet: false, detail: "Hapus spasi di awal & akhir", doc: "Menghapus spasi, tab, dan baris baru di ujung teks.\n\nNative C++23: **Ya**." },
    len: { kind: "Method", sig: "teks.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah karakter (codepoint UTF-8)", doc: "Mengembalikan panjang karakter teks.\n\nNative C++23: **Ya**." },
    split: { kind: "Method", sig: "teks.split(pemisah?)", params: ["pemisah?: String pemisah"], insertText: "split(\"${1:,}\")", isSnippet: true, detail: "Pecah teks menjadi daftar", doc: "Memecah string menjadi daftar bagian.\n\nNative C++23: **Ya**." },
    contains: { kind: "Method", sig: "teks.contains(subteks)", params: ["subteks: String yang dicari"], insertText: "contains(\"${1:kata}\")", isSnippet: true, detail: "Cek keberadaan subteks", doc: "Mengembalikan `benar` jika `subteks` ada di dalam string. Alias: `includes`.\n\nNative C++23: **Ya**." },
    replace: { kind: "Method", sig: "teks.replace(lama, baru)", params: ["lama: Teks target", "baru: Teks pengganti"], insertText: "replace(\"${1:lama}\", \"${2:baru}\")", isSnippet: true, detail: "Ganti semua kemunculan subteks", doc: "Mengganti semua kemunculan `lama` dengan `baru`.\n\nNative C++23: **Ya**." },
    ganti: { kind: "Method", sig: "teks.ganti(lama, baru)", params: ["lama: Teks target", "baru: Teks pengganti"], insertText: "ganti(\"${1:lama}\", \"${2:baru}\")", isSnippet: true, detail: "Ganti semua kemunculan subteks (v2.0.1)", doc: "Alias Bahasa Indonesia untuk `teks.replace(lama, baru)`.\n\nNative C++23: **Ya**." },
    potong: { kind: "Method", sig: "teks.potong(mulai, akhir?)", params: ["mulai: Indeks karakter mulai (mendukung negatif)", "akhir?: Indeks batas eksklusif opsional"], insertText: "potong(${1:0}, ${2:4})", isSnippet: true, detail: "Ambil potongan subteks per codepoint UTF-8 (v2.0.1)", doc: "Mengembalikan irisan karakter `[mulai..akhir)` sadar UTF-8.\n\nNative C++23: **Ya**." },
    startswith: { kind: "Method", sig: "teks.startswith(awalan)", params: ["awalan: Teks awalan"], insertText: "startswith(\"${1:awalan}\")", isSnippet: true, detail: "Cek apakah diawali teks tertentu", doc: "Mengembalikan `benar` jika string diawali `awalan`.\n\nNative C++23: **Ya**." },
    endswith: { kind: "Method", sig: "teks.endswith(akhiran)", params: ["akhiran: Teks akhiran"], insertText: "endswith(\"${1:akhiran}\")", isSnippet: true, detail: "Cek apakah diakhiri teks tertentu", doc: "Mengembalikan `benar` jika string diakhiri `akhiran`.\n\nNative C++23: **Ya**." }
  },
  MapInstance: {
    keys: { kind: "Method", sig: "peta.keys()", params: [], insertText: "keys()", isSnippet: false, detail: "Daftar kunci peta", doc: "Mengembalikan daftar semua kunci dalam objek map.\n\nNative C++23: **Ya**." },
    values: { kind: "Method", sig: "peta.values()", params: [], insertText: "values()", isSnippet: false, detail: "Daftar nilai peta", doc: "Mengembalikan daftar semua nilai dalam objek map.\n\nNative C++23: **Ya**." },
    get: { kind: "Method", sig: "peta.get(kunci, bawaan?)", params: ["kunci: Kunci yang dicari", "bawaan?: Nilai default jika tidak ada"], insertText: "get(\"${1:kunci}\", ${2:kosong})", isSnippet: true, detail: "Ambil nilai dengan nilai bawaan aman", doc: "Mengambil nilai untuk `kunci` tanpa error bila kunci tidak ditemukan.\n\nNative C++23: **Ya**." },
    len: { kind: "Method", sig: "peta.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah pasangan kunci-nilai", doc: "Mengembalikan jumlah kunci di dalam peta.\n\nNative C++23: **Ya**." },
    contains: { kind: "Method", sig: "peta.contains(kunci)", params: ["kunci: Kunci yang diperiksa"], insertText: "contains(\"${1:kunci}\")", isSnippet: true, detail: "Cek apakah kunci ada pada peta", doc: "Mengembalikan `benar` jika `kunci` ada di dalam peta. Alias: `includes`.\n\nNative C++23: **Ya**." }
  },
  SignalInstance: {
    ambil: { kind: "Method", sig: "sinyal.ambil()", params: [], insertText: "ambil()", isSnippet: false, detail: "Baca nilai sinyal saat ini & daftarkan pelacakan efek (v4.0)", doc: "Mengembalikan nilai terkini sinyal `status(...)`. Bila dipanggil di dalam `efek(...)`, otomatis mendaftarkan ketergantungan reaktif." },
    atur: { kind: "Method", sig: "sinyal.atur(nilaiBaru)", params: ["nilaiBaru: Nilai baru untuk sinyal"], insertText: "atur(${1:nilaiBaru})", isSnippet: true, detail: "Tetapkan nilai baru sinyal & picu efek (v4.0)", doc: "Mengubah nilai sinyal dan langsung memicu ulang seluruh `efek(...)` serta listener `.pantau(...)` bila nilainya berubah." },
    ubah: { kind: "Method", sig: "sinyal.ubah(tugas(lama) => baru)", params: ["fn: Fungsi transformasi menerima nilai lama dan mengembalikan nilai baru"], insertText: "ubah(tugas(n) => ${1:n + 1})", isSnippet: true, detail: "Ubah nilai sinyal berdasarkan nilai sebelumnya (v4.0)", doc: "Memperbarui nilai sinyal secara fungsional: `hitung.ubah(tugas(n) => n + 1)`." },
    pantau: { kind: "Method", sig: "sinyal.pantau(tugas() { ... })", params: ["fn: Callback yang dijalankan setiap kali sinyal berubah"], insertText: "pantau(tugas() {\n\t$0\n})", isSnippet: true, detail: "Langganan perubahan sinyal manual (mengembalikan fungsi berhenti)", doc: "Mendaftarkan fungsi pendengar pada sinyal dan mengembalikan fungsi *unsubscribe*." }
  },
  HTTPResponseInstance: {
    status: { kind: "Property", detail: "Kode status HTTP (mis. 200, 201, 404)", doc: "Kode status numerik dari respons `KlienHTTP`." },
    ok: { kind: "Property", detail: "Benar bila status 200..299", doc: "Nilai logika `benar` jika permintaan berhasil (`2xx`)." },
    teks: { kind: "Property", detail: "Body respons sebagai teks UTF-8", doc: "Isi mentah respons HTTP sebagai `teks`." },
    json: { kind: "Property", detail: "Body JSON ter-parse (atau kosong)", doc: "Peta/daftar hasil parsing JSON otomatis, atau `kosong` jika bukan JSON." },
    header: { kind: "Property", detail: "Peta header respons HTTP", doc: "Header respons HTTP dengan kunci huruf kecil." }
  },
  TaskInstance: {
    tunggu: { kind: "Method", sig: "task.tunggu()", params: [], insertText: "tunggu()", isSnippet: false, detail: "Tunggu task selesai dan kembalikan hasilnya (v2.0)", doc: "Menunggu task `asinkron`/`jalankan latar` sampai selesai lalu mengembalikan nilainya.\n\nNative C++23: **Ya**." },
    selesai: { kind: "Method", sig: "task.selesai()", params: [], insertText: "selesai()", isSnippet: false, detail: "Cek apakah task sudah selesai", doc: "Mengembalikan `benar` jika eksekusi task telah rampung.\n\nNative C++23: **Ya**." },
    hasil: { kind: "Method", sig: "task.hasil()", params: [], insertText: "hasil()", isSnippet: false, detail: "Ambil nilai hasil task (menunggu bila belum selesai)", doc: "Alias `task.tunggu()`.\n\nNative C++23: **Ya**." },
    batal: { kind: "Method", sig: "task.batal()", params: [], insertText: "batal()", isSnippet: false, detail: "Tandai pembatalan task secara kooperatif", doc: "Mengirim sinyal pembatalan ke task.\n\nNative C++23: **Ya**." },
    galat: { kind: "Method", sig: "task.galat()", params: [], insertText: "galat()", isSnippet: false, detail: "Ambil pesan error task bila gagal (atau kosong)", doc: "Mengembalikan pesan error jika task selesai dengan kegagalan, selainnya `kosong`.\n\nNative C++23: **Ya**." }
  },
  ChannelInstance: {
    kirim: { kind: "Method", sig: "ch.kirim(nilai)", params: ["nilai: Nilai yang dikirim ke saluran"], insertText: "kirim(${1:nilai})", isSnippet: true, detail: "Kirim nilai ke saluran thread-safe (v2.0)", doc: "Mengirim nilai ke saluran (menunggu bila antrean penuh).\n\nNative C++23: **Ya**." },
    terima: { kind: "Method", sig: "ch.terima()", params: [], insertText: "terima()", isSnippet: false, detail: "Terima nilai berikutnya dari saluran (v2.0)", doc: "Mengambil nilai dari saluran (atau `kosong` bila saluran ditutup dan kosong).\n\nNative C++23: **Ya**." },
    cobaKirim: { kind: "Method", sig: "ch.cobaKirim(nilai)", params: ["nilai: Nilai yang dikirim non-blocking"], insertText: "cobaKirim(${1:nilai})", isSnippet: true, detail: "Kirim non-blocking -> benar/salah", doc: "Mengembalikan `salah` segera bila saluran penuh/ditutup.\n\nNative C++23: **Ya**." },
    cobaTerima: { kind: "Method", sig: "ch.cobaTerima()", params: [], insertText: "cobaTerima()", isSnippet: false, detail: "Terima non-blocking -> nilai atau kosong", doc: "Mengambil nilai segera bila ada, atau `kosong`.\n\nNative C++23: **Ya**." },
    tutup: { kind: "Method", sig: "ch.tutup()", params: [], insertText: "tutup()", isSnippet: false, detail: "Tutup saluran", doc: "Menandai saluran selesai menerima pesan baru.\n\nNative C++23: **Ya**." },
    panjang: { kind: "Method", sig: "ch.panjang()", params: [], insertText: "panjang()", isSnippet: false, detail: "Jumlah item yang mengantre di saluran", doc: "Mengembalikan jumlah pesan yang belum diambil.\n\nNative C++23: **Ya**." },
    kapasitas: { kind: "Property", detail: "Kapasitas maksimum saluran (0 = tak terbatas)", doc: "Kapasitas antrean yang diberikan saat `saluran(kapasitas)`." },
    ditutup: { kind: "Property", detail: "Benar bila saluran sudah ditutup", doc: "Status penutupan saluran." },
    ukuran: { kind: "Property", detail: "Jumlah item yang sedang mengantre", doc: "Ukuran antrean saluran saat ini." }
  }
};

// ---------------------------------------------------------------------------
// Analisis Dokumen Ringan (Simbol Lokal & Inferensi Tipe Variabel)
// ---------------------------------------------------------------------------
function resolveModuleName(name) {
  if (MODULES[name]) return name;
  if (MODULE_ALIASES[name]) return MODULE_ALIASES[name];
  return null;
}

function resolveBuiltin(name) {
  const entry = BUILTINS[name];
  if (!entry) return null;
  if (entry.aliasOf) {
    const base = BUILTINS[entry.aliasOf];
    return {
      sig: base.sig.replace(new RegExp("\\b" + entry.aliasOf + "\\b", "g"), name),
      params: base.params,
      detail: `Alias \`${entry.aliasOf}\` — ${base.detail}`,
      doc: `Alias untuk \`${entry.aliasOf}\`.\n\n${base.doc}`
    };
  }
  return entry;
}

function inferVariableTypes(text) {
  const types = Object.create(null);
  const lines = text.split(/\r?\n/);

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("//") || trimmed.startsWith("#")) continue;

    // Pola deklarasi variabel dengan inisialisasi modul bawaan
    const decl = trimmed.match(
      /^(?:buat|tetap|reaktif|kekal|let|var|variabel|const|konstanta)\s+([A-Za-z_][\w$]*)(?:\s*:\s*([A-Za-z_][\w$]*))?\s*(?:=\s*(.+))?$/
    );
    if (decl) {
      const varName = decl[1];
      const typeAnn = (decl[2] || "").toLowerCase();
      const rhs = (decl[3] || "").trim();

      if (/^(?:Layanan|Server|Http)\.(?:buat|create|baru|app|layanan)\s*\(/.test(rhs)) {
        types[varName] = "LayananInstance";
      } else if (/^(?:BasisData|DB|Database)\.(?:buka|open|buat|connect)\s*\(/.test(rhs)) {
        types[varName] = "DBInstance";
      } else if (/^(?:Permainan|Game|Kanvas)\.(?:buat|create|baru|newGame)\s*\(/.test(rhs)) {
        types[varName] = "GameInstance";
      } else if (/^Pentas3D\.buka\s*\(/.test(rhs)) {
        types[varName] = "PentasInstance";
      } else if (/^(?:saluran|buatSaluran|channel)\s*\(/.test(rhs)) {
        types[varName] = "ChannelInstance";
      } else if (/^jalankan\s+latar\b/.test(rhs) ||
          /^(?:KlienHTTP|Ambil|Fetch|Waktu|Time|Berkas|File)\.[A-Za-z_][\w$]*(?:Asinkron|Async)\s*\(/.test(rhs)) {
        types[varName] = "TaskInstance";
      } else if (/^status\s*\(/.test(rhs)) {
        types[varName] = "SignalInstance";
      } else if (/^(?:tunggu\s+)?(?:KlienHTTP|Ambil|Fetch)\./.test(rhs)) {
        types[varName] = "HTTPResponseInstance";
      } else if (/\.tangani\s*\(/.test(rhs)) {
        types[varName] = "ResponseInstance";
      } else if (typeAnn === "daftar" || typeAnn === "list" || typeAnn === "array" || rhs.startsWith("[")) {
        types[varName] = "ListInstance";
      } else if (typeAnn === "teks" || typeAnn === "string" || typeAnn === "str" || /^[rR]?["']/.test(rhs)) {
        types[varName] = "StringInstance";
      } else if (typeAnn === "objek" || typeAnn === "map" || typeAnn === "dict" || rhs.startsWith("{")) {
        types[varName] = "MapInstance";
      }
    }

    // Parameter handler HTTP: app.dapatkan("...", tugas(req, res) {
    const routeMatch = trimmed.match(
      /\.(?:dapatkan|tambah|ubah|hapus|perbarui|rute|get|post|put|delete|patch|route)\s*\([^)]*(?:tugas|fn|fungsi|function)\s*\(\s*([A-Za-z_][\w$]*)\s*(?:,\s*([A-Za-z_][\w$]*))?\s*\)/
    );
    if (routeMatch) {
      if (routeMatch[1]) types[routeMatch[1]] = "RequestInstance";
      if (routeMatch[2]) types[routeMatch[2]] = "ResponseInstance";
    }
  }

  // Konvensi umum jika belum terdeteksi dari deklarasi
  if (!types.req) types.req = "RequestInstance";
  if (!types.res) types.res = "ResponseInstance";

  return types;
}

function extractDocumentSymbols(text) {
  const symbols = [];
  const seen = new Set();
  const containers = Object.create(null); // komponen/modul -> member list
  const lines = text.split(/\r?\n/);

  let currentContainer = null;
  let braceDepth = 0;
  let containerDepth = 0;

  for (let idx = 0; idx < lines.length; idx++) {
    const raw = lines[idx];
    const trimmed = raw.trim();
    if (!trimmed || trimmed.startsWith("//") || trimmed.startsWith("#")) continue;

    // Komponen / Modul / Kelas OOP / Struktur / Gabungan / Enum (v1.1 + v3.0.0)
    const structMatch = trimmed.match(/^(komponen|component|modul|module|kelas|class|struktur|gabungan|enum|sifat)\s+([A-Za-z_][\w$]*)/);
    if (structMatch) {
      const kindWord = structMatch[1];
      const name = structMatch[2];
      currentContainer = name;
      containerDepth = braceDepth;
      if (!containers[name]) containers[name] = [];
      if (!seen.has("struct:" + name)) {
        seen.add("struct:" + name);
        symbols.push({
          name,
          kind: "Class",
          detail: `${kindWord} (baris ${idx + 1})`,
          doc: `**\`${kindWord} ${name}\`** — Dideklarasikan pada baris ${idx + 1}.`
        });
      }
    }

    // Fungsi / Tugas / Ekspor / Asinkron / Izin / Komponen Tampilan (v2.0.1 + v3.0.0)
    const fnMatch = trimmed.match(
      /^(?:izin\s*\([^)]*\)\s*)?(?:ekspor\s+)?(asinkron\s+)?(tugas|tampilan|fn|fungsi|func|function)\s+([A-Za-z_][\w$]*)\s*(?:<[^>\n]+>\s*)?\(([^)]*)\)/
    );
    if (fnMatch) {
      const asyncPrefix = fnMatch[1] ? "asinkron " : "";
      const kindWord = fnMatch[2];
      const name = fnMatch[3];
      const paramsRaw = fnMatch[4].trim();
      const sig = `${name}(${paramsRaw})`;
      const paramList = paramsRaw ? paramsRaw.split(",").map(p => p.trim()).filter(Boolean) : [];
      const entry = {
        name,
        kind: currentContainer ? "Method" : "Function",
        sig,
        params: paramList,
        detail: `${asyncPrefix}${kindWord} ${sig} (baris ${idx + 1})`,
        doc: `**\`${asyncPrefix}${kindWord} ${sig}\`** — Dideklarasikan pada baris ${idx + 1}.`
      };
      if (currentContainer) {
        containers[currentContainer].push(entry);
      } else if (!seen.has("fn:" + name)) {
        seen.add("fn:" + name);
        symbols.push(entry);
      }
    }

    // Variabel / Konstanta / Statis / Reaktif / Kekal
    const varMatch = trimmed.match(
      /^(statis(?:\s+tetap)?|buat|tetap|reaktif|kekal|let|var|variabel|const|konstanta)\s+([A-Za-z_][\w$]*)(?:\s*:\s*([A-Za-z_][\w$]*))?/
    );
    if (varMatch) {
      const kw = varMatch[1];
      const name = varMatch[2];
      const tAnn = varMatch[3];
      const isConst = kw === "tetap" || kw === "statis tetap" || kw === "const" || kw === "konstanta" || /^statis\s+tetap$/.test(kw);
      const entry = {
        name,
        kind: isConst ? "Constant" : "Variable",
        detail: `${kw} ${name}${tAnn ? ": " + tAnn : ""} (baris ${idx + 1})`,
        doc: `**\`${kw} ${name}${tAnn ? ": " + tAnn : ""}\`** — Dideklarasikan pada baris ${idx + 1}.`
      };
      if (currentContainer && braceDepth === containerDepth + 1) {
        containers[currentContainer].push(entry);
      } else if (!seen.has("var:" + name)) {
        seen.add("var:" + name);
        symbols.push(entry);
      }
    }

    // Impor / Gunakan alias
    const impMatch = trimmed.match(/^(?:impor|import)\s+["']([^"']+)["'](?:\s+(?:sebagai|as)\s+([A-Za-z_][\w$]*))?/);
    if (impMatch) {
      const filePath = impMatch[1];
      const alias = impMatch[2] || filePath.replace(/^.*[\\/]/, "").replace(/\.(?:mhd|ns)$/i, "");
      if (alias && !seen.has("imp:" + alias)) {
        seen.add("imp:" + alias);
        symbols.push({
          name: alias,
          kind: "Module",
          detail: `Modul impor "${filePath}" (baris ${idx + 1})`,
          doc: `**\`${alias}\`** — Diimpor dari \`"${filePath}"\` pada baris ${idx + 1}.`
        });
      }
    }
    const useMatch = trimmed.match(
      /^gunakan\s+(?:paket\s+)?(?:["']([^"']+)["']|([A-Za-z_][\w$]*))(?:\s+(?:sebagai|as)\s+([A-Za-z_][\w$]*))?/
    );
    if (useMatch) {
      const target = useMatch[1] || useMatch[2];
      const alias = useMatch[3] || target.replace(/^.*[\\/]/, "").replace(/\.(?:mhd|ns)$/i, "");
      if (alias && !seen.has("imp:" + alias)) {
        seen.add("imp:" + alias);
        symbols.push({
          name: alias,
          kind: "Module",
          detail: `Paket lokal "${target}" (baris ${idx + 1})`,
          doc: `**\`${alias}\`** — Paket lokal \`"${target}"\` pada baris ${idx + 1}.`
        });
      }
    }

    // Lacak kurung kurawal sederhana
    for (const ch of trimmed) {
      if (ch === "{") braceDepth++;
      else if (ch === "}") {
        braceDepth = Math.max(0, braceDepth - 1);
        if (currentContainer && braceDepth <= containerDepth) {
          currentContainer = null;
        }
      }
    }
  }

  return { symbols, containers };
}

// ---------------------------------------------------------------------------
// Mesin Auto-Complete (CompletionItemProvider)
// ---------------------------------------------------------------------------
function getCompletions(documentText, linePrefix) {
  const items = [];

  // 0. Konteks atribut kompilasi '@' (v3.0.0 profil inti)
  if (/@[A-Za-z_]*$/.test(linePrefix)) {
    for (const [attrName, info] of Object.entries(ATTRIBUTES)) {
      items.push({
        label: attrName,
        kind: "Keyword",
        detail: info.detail,
        documentation: info.doc,
        insertText: info.insertText || attrName,
        isSnippet: Boolean(info.isSnippet),
        sortText: "00_" + attrName
      });
    }
    return items;
  }

  // 1. Konteks anotasi tipe setelah ':' pada deklarasi buat/tetap/statis/tugas
  if (/(?:(?:buat|tetap|statis|let|var|variabel|const|konstanta)\s+[A-Za-z_][\w$]*|\))\s*:\s*[A-Za-z_]*$/.test(linePrefix)) {
    const primaryTypes = new Set([
      "teks", "angka", "bulat", "pecahan", "logika", "daftar", "objek", "semua",
      "u8", "u16", "u32", "u64", "i8", "i16", "i32", "i64", "usize", "isize",
      "f32", "f64", "tak_kembali", "Hasil", "Opsi"
    ]);
    for (const [name, info] of Object.entries(TYPES)) {
      items.push({
        label: name,
        kind: "TypeParameter",
        detail: info.detail,
        documentation: info.doc,
        insertText: name,
        isSnippet: false,
        sortText: (primaryTypes.has(name) ? "0_" : "1_") + name
      });
    }
    return items;
  }

  // 2. Konteks akses anggota setelah '.' (Layanan., Tampilan., app., db., g., dll)
  const dotMatch = linePrefix.match(/([A-Za-z_][\w$]*)\.\s*[A-Za-z_$]*$/);
  if (dotMatch) {
    const receiver = dotMatch[1];
    const modName = resolveModuleName(receiver);
    if (modName) {
      const members = MODULES[modName].members;
      for (const [mName, mInfo] of Object.entries(members)) {
        items.push({
          label: mName,
          kind: mInfo.kind || "Method",
          detail: mInfo.sig || mInfo.detail,
          documentation: `${mInfo.detail}\n\n${mInfo.doc}`,
          insertText: mInfo.insertText || mName,
          isSnippet: Boolean(mInfo.isSnippet),
          sortText: "0_" + mName
        });
      }
      return items;
    }

    const { containers } = extractDocumentSymbols(documentText);
    if (containers[receiver]) {
      for (const m of containers[receiver]) {
        items.push({
          label: m.name,
          kind: m.kind,
          detail: m.detail,
          documentation: m.doc,
          insertText: m.kind === "Method" ? `${m.name}($0)` : m.name,
          isSnippet: m.kind === "Method",
          sortText: "0_" + m.name
        });
      }
      return items;
    }

    const varTypes = inferVariableTypes(documentText);
    const inferred = varTypes[receiver];
    if (inferred && INSTANCE_MEMBERS[inferred]) {
      for (const [mName, mInfo] of Object.entries(INSTANCE_MEMBERS[inferred])) {
        items.push({
          label: mName,
          kind: mInfo.kind || "Method",
          detail: mInfo.sig || mInfo.detail,
          documentation: `${mInfo.detail}\n\n${mInfo.doc}`,
          insertText: mInfo.insertText || mName,
          isSnippet: Boolean(mInfo.isSnippet),
          sortText: "0_" + mName
        });
      }
      return items;
    }

    // Fallback: tampilkan method koleksi/string umum (daftar, teks, peta)
    const added = new Set();
    for (const groupName of ["ListInstance", "StringInstance", "MapInstance"]) {
      for (const [mName, mInfo] of Object.entries(INSTANCE_MEMBERS[groupName])) {
        if (added.has(mName)) continue;
        added.add(mName);
        items.push({
          label: mName,
          kind: mInfo.kind || "Method",
          detail: mInfo.sig || mInfo.detail,
          documentation: `${mInfo.detail}\n\n${mInfo.doc}`,
          insertText: mInfo.insertText || mName,
          isSnippet: Boolean(mInfo.isSnippet),
          sortText: "1_" + mName
        });
      }
    }
    return items;
  }

  // 3. Konteks lanjutan frasa Bahasa Indonesia
  if (/\buntuk\s+[A-Za-z_]*$/.test(linePrefix)) {
    items.push({
      label: "setiap ... dari",
      filterText: "setiap",
      kind: "Snippet",
      detail: "Lengkapi: untuk setiap item dari koleksi",
      documentation: KEYWORDS_ID["untuk setiap"].doc,
      insertText: "setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
      isSnippet: true,
      sortText: "00_setiap"
    });
  }
  if (/\bselain\s+[A-Za-z_]*$/.test(linePrefix)) {
    items.push({
      label: "jika",
      kind: "Snippet",
      detail: "Lengkapi: selain jika kondisi { ... }",
      documentation: KEYWORDS_ID["selain jika"].doc,
      insertText: "jika ${1:kondisi} {\n\t$0\n}",
      isSnippet: true,
      sortText: "00_jika"
    });
  }
  if (/\bulangi\s+\S+\s+[A-Za-z_]*$/.test(linePrefix)) {
    items.push({
      label: "kali",
      kind: "Snippet",
      detail: "Lengkapi: ulangi N kali { ... }",
      documentation: KEYWORDS_ID.kali.doc,
      insertText: "kali {\n\t$0\n}",
      isSnippet: true,
      sortText: "00_kali"
    });
  }

  // 4. Konteks umum: Kata kunci v3 Bahasa Indonesia (prioritas 0)
  for (const [kw, info] of Object.entries(KEYWORDS_ID)) {
    items.push({
      label: kw,
      kind: "Keyword",
      detail: info.detail,
      documentation: info.doc,
      insertText: info.insertText || kw,
      isSnippet: Boolean(info.isSnippet),
      sortText: "0_" + kw
    });
  }

  // Modul bawaan v3 (prioritas 1)
  for (const [modName, info] of Object.entries(MODULES)) {
    items.push({
      label: modName,
      kind: "Module",
      detail: info.detail,
      documentation: info.doc,
      insertText: modName,
      isSnippet: false,
      sortText: "1_" + modName
    });
  }

  // Fungsi bawaan (Indonesia prioritas 1, alias Inggris prioritas 3)
  for (const [fnName, raw] of Object.entries(BUILTINS)) {
    const info = resolveBuiltin(fnName);
    const isAlias = Boolean(raw.aliasOf);
    items.push({
      label: fnName,
      kind: "Function",
      detail: info.sig,
      documentation: `${info.detail}\n\n${info.doc}`,
      insertText: fnName + "($0)",
      isSnippet: true,
      sortText: (isAlias ? "3_" : "1_") + fnName
    });
  }

  // Konstanta bawaan
  for (const [cName, info] of Object.entries(CONSTANTS)) {
    items.push({
      label: cName,
      kind: "Constant",
      detail: info.detail,
      documentation: info.doc,
      insertText: cName,
      isSnippet: false,
      sortText: "1_" + cName
    });
  }

  // Tipe sistem & atribut v3.0.0 (`profil inti`)
  for (const tName of [
    "u8", "u16", "u32", "u64", "i8", "i16", "i32", "i64",
    "usize", "isize", "f32", "f64", "tak_kembali", "Hasil", "Opsi"
  ]) {
    const info = TYPES[tName];
    if (info) {
      items.push({
        label: tName,
        kind: "TypeParameter",
        detail: info.detail,
        documentation: info.doc,
        insertText: tName,
        isSnippet: false,
        sortText: "1_" + tName
      });
    }
  }
  for (const [attrName, info] of Object.entries(ATTRIBUTES)) {
    items.push({
      label: attrName,
      kind: "Keyword",
      detail: info.detail,
      documentation: info.doc,
      insertText: info.insertText || attrName,
      isSnippet: Boolean(info.isSnippet),
      sortText: "1_" + attrName
    });
  }

  // Simbol lokal dalam file saat ini (prioritas 2)
  const { symbols } = extractDocumentSymbols(documentText);
  for (const sym of symbols) {
    items.push({
      label: sym.name,
      kind: sym.kind,
      detail: sym.detail,
      documentation: sym.doc,
      insertText: sym.name,
      isSnippet: false,
      sortText: "2_" + sym.name
    });
  }

  // Alias modul & kata kunci Inggris (prioritas 4)
  for (const [alias, target] of Object.entries(MODULE_ALIASES)) {
    items.push({
      label: alias,
      kind: "Module",
      detail: `Alias modul \`${target}\``,
      documentation: `Alias untuk modul **\`${target}\`**.\n\n${MODULES[target].doc}`,
      insertText: alias,
      isSnippet: false,
      sortText: "4_" + alias
    });
  }
  for (const [kw, meta] of Object.entries(KEYWORDS_ALIAS)) {
    const base = KEYWORDS_ID[meta.aliasOf];
    items.push({
      label: kw,
      kind: "Keyword",
      detail: meta.detail,
      documentation: `Alias untuk **\`${meta.aliasOf}\`**.\n\n${base ? base.doc : ""}`,
      insertText: kw,
      isSnippet: false,
      sortText: "4_" + kw
    });
  }

  return items;
}

// ---------------------------------------------------------------------------
// Mesin Hover Documentation (HoverProvider)
// ---------------------------------------------------------------------------
function wordBoundsAt(lineText, charIndex) {
  const isWord = ch => /[A-Za-z0-9_$]/.test(ch);
  let pos = Math.min(Math.max(charIndex, 0), Math.max(lineText.length - 1, 0));
  if (!lineText || !isWord(lineText[pos])) {
    if (pos > 0 && isWord(lineText[pos - 1])) pos -= 1;
    else return null;
  }
  let start = pos;
  let end = pos + 1;
  while (start > 0 && isWord(lineText[start - 1])) start--;
  while (end < lineText.length && isWord(lineText[end])) end++;
  return { word: lineText.slice(start, end), start, end };
}

function getHover(documentText, lineText, charIndex) {
  const bounds = wordBoundsAt(lineText, charIndex);
  if (!bounds) return null;
  const { word, start } = bounds;

  // Cek apakah atribut @nama (v3.0.0 profil inti)
  const before = lineText.slice(0, start);
  if (before.endsWith("@") && ATTRIBUTES["@" + word]) {
    const a = ATTRIBUTES["@" + word];
    return {
      title: "@" + word,
      markdown: `\`\`\`mohede\n@${word}\n\`\`\`\n\n**${a.detail}**\n\n${a.doc}`
    };
  }

  // Cek apakah didahului receiver.member (mis. Layanan.buat, app.dapatkan, g.gambarKotak)
  const receiverMatch = before.match(/([A-Za-z_][\w$]*)\.\s*$/);
  if (receiverMatch) {
    const receiver = receiverMatch[1];
    const modName = resolveModuleName(receiver);
    if (modName && MODULES[modName].members[word]) {
      const m = MODULES[modName].members[word];
      return {
        title: m.sig || `${modName}.${word}`,
        markdown: `\`\`\`ns\n${m.sig || `${modName}.${word}`}\n\`\`\`\n\n**${m.detail}**\n\n${m.doc}`
      };
    }

    const { containers } = extractDocumentSymbols(documentText);
    if (containers[receiver]) {
      const found = containers[receiver].find(m => m.name === word);
      if (found) {
        return { title: `${receiver}.${word}`, markdown: found.doc };
      }
    }

    const varTypes = inferVariableTypes(documentText);
    const instType = varTypes[receiver];
    if (instType && INSTANCE_MEMBERS[instType] && INSTANCE_MEMBERS[instType][word]) {
      const m = INSTANCE_MEMBERS[instType][word];
      const header = m.sig ? `\`\`\`ns\n${m.sig}\n\`\`\`\n\n` : `**\`${receiver}.${word}\`** — `;
      return {
        title: m.sig || `${receiver}.${word}`,
        markdown: `${header}${m.detail}\n\n${m.doc}`
      };
    }

    for (const g of ["ListInstance", "StringInstance", "MapInstance"]) {
      if (INSTANCE_MEMBERS[g][word]) {
        const m = INSTANCE_MEMBERS[g][word];
        return {
          title: m.sig || word,
          markdown: `\`\`\`ns\n${m.sig || word}\n\`\`\`\n\n${m.detail}\n\n${m.doc}`
        };
      }
    }
  }

  const hoverLocalSymbol = () => {
    const { symbols } = extractDocumentSymbols(documentText);
    const local = symbols.find(s => s.name === word);
    if (!local) return null;
    let markdown = local.doc;
    const escaped = word.replace(/[$]/g, "\\$");
    const allLines = documentText.split(/\r?\n/);
    const declIdx = allLines.findIndex(l =>
      new RegExp(`\\b(?:tugas|fn|fungsi|function)\\s+${escaped}\\b`).test(l));
    if (declIdx >= 0) {
      let header = "";
      for (let li = declIdx; li < Math.min(allLines.length, declIdx + 8); li++) {
        header += (header ? " " : "") + allLines[li].trim();
        if (allLines[li].includes("{")) break;
      }
      const sm = header.match(/\bsyarat\b(.*?)(?=\bjamin\b|\{)/);
      const jm = header.match(/\bjamin\b(.*?)(?=\{)/);
      const im = header.match(/\bizin\s*\(([^)]*)\)/);
      const notes = [];
      if (sm) notes.push(`**Syarat (pra-kondisi):** \`${sm[1].trim()}\``);
      if (jm) notes.push(`**Jamin (pasca-kondisi, \`hasil\`):** \`${jm[1].trim()}\``);
      if (im) notes.push(`**Izin:** \`${im[1].trim()}\``);
      if (notes.length) markdown += "\n\n**Kontrak:**\n" + notes.join("\n");
    }
    return { title: local.name, markdown };
  };

  // Utamakan simbol lokal dokumen jika kata bukan kata kunci reserved keras
  // (mis. fungsi pengguna `tugas hitung(a, b)` atau variabel `langkah`)
  if (!RESERVED_VAR_NAMES.has(word) && !/:\s*$/.test(before)) {
    const localHit = hoverLocalSymbol();
    if (localHit) return localHit;
  }

  // Kata kunci Bahasa Indonesia v3
  if (KEYWORDS_ID[word]) {
    return { title: word, markdown: KEYWORDS_ID[word].doc };
  }
  // Alias kata kunci
  if (KEYWORDS_ALIAS[word]) {
    const base = KEYWORDS_ID[KEYWORDS_ALIAS[word].aliasOf];
    return {
      title: word,
      markdown: `**\`${word}\`** — ${KEYWORDS_ALIAS[word].detail}\n\n${base ? base.doc : ""}`
    };
  }
  // Modul bawaan & alias
  const modName = resolveModuleName(word);
  if (modName) {
    const prefix = modName !== word ? `**\`${word}\`** (alias modul **\`${modName}\`**)\n\n` : "";
    return { title: word, markdown: prefix + MODULES[modName].doc };
  }
  // Builtin function
  const builtin = resolveBuiltin(word);
  if (builtin) {
    return {
      title: builtin.sig,
      markdown: `\`\`\`ns\n${builtin.sig}\n\`\`\`\n\n**${builtin.detail}**\n\n${builtin.doc}`
    };
  }
  // Konstanta
  if (CONSTANTS[word]) {
    return { title: word, markdown: CONSTANTS[word].doc };
  }
  // Anotasi tipe (jika berada setelah ':' atau tipe sistem v3.0.0)
  if (TYPES[word]) {
    const t = TYPES[word];
    return { title: word, markdown: t.doc };
  }
  if (/:\s*$/.test(before) && TYPES[word.toLowerCase()]) {
    const t = TYPES[word.toLowerCase()];
    return { title: word, markdown: t.doc };
  }
  // Simbol lokal dalam dokumen
  return hoverLocalSymbol();
}

// ---------------------------------------------------------------------------
// Mesin Signature Help (SignatureHelpProvider)
// ---------------------------------------------------------------------------
function getSignatureHelp(documentText, linePrefix) {
  // Cari '(' terakhir yang belum tertutup
  let depth = 0;
  let commaCount = 0;
  let openIndex = -1;
  let quote = null;

  for (let i = linePrefix.length - 1; i >= 0; i--) {
    const ch = linePrefix[i];
    if (quote) {
      if (ch === quote && linePrefix[i - 1] !== "\\") quote = null;
      continue;
    }
    if (ch === "\"" || ch === "'") {
      quote = ch;
      continue;
    }
    if (ch === ")" || ch === "]" || ch === "}") {
      depth++;
    } else if (ch === "(" || ch === "[" || ch === "{") {
      if (depth === 0 && ch === "(") {
        openIndex = i;
        break;
      }
      if (depth > 0) depth--;
    } else if (ch === "," && depth === 0) {
      commaCount++;
    }
  }
  if (openIndex === -1) return null;

  const beforeParen = linePrefix.slice(0, openIndex).trimEnd();
  const dotCall = beforeParen.match(/([A-Za-z_][\w$]*)\.([A-Za-z_][\w$]*)$/);
  if (dotCall) {
    const receiver = dotCall[1];
    const member = dotCall[2];
    const modName = resolveModuleName(receiver);
    if (modName && MODULES[modName].members[member]) {
      const m = MODULES[modName].members[member];
      return {
        label: m.sig || `${modName}.${member}()`,
        documentation: m.doc,
        parameters: m.params || [],
        activeParameter: commaCount
      };
    }
    const varTypes = inferVariableTypes(documentText);
    const instType = varTypes[receiver];
    if (instType && INSTANCE_MEMBERS[instType] && INSTANCE_MEMBERS[instType][member]) {
      const m = INSTANCE_MEMBERS[instType][member];
      return {
        label: m.sig || `${receiver}.${member}()`,
        documentation: m.doc,
        parameters: m.params || [],
        activeParameter: commaCount
      };
    }
    const { containers } = extractDocumentSymbols(documentText);
    if (containers[receiver]) {
      const found = containers[receiver].find(m => m.name === member && m.sig);
      if (found) {
        return {
          label: `${receiver}.${found.sig}`,
          documentation: found.doc,
          parameters: found.params || [],
          activeParameter: commaCount
        };
      }
    }
    return null;
  }

  const fnCall = beforeParen.match(/([A-Za-z_][\w$]*)$/);
  if (!fnCall) return null;
  const fnName = fnCall[1];
  const builtin = resolveBuiltin(fnName);
  if (builtin) {
    return {
      label: builtin.sig,
      documentation: builtin.doc,
      parameters: builtin.params || [],
      activeParameter: commaCount
    };
  }
  const { symbols } = extractDocumentSymbols(documentText);
  const localFn = symbols.find(s => s.name === fnName && s.sig);
  if (localFn) {
    return {
      label: localFn.sig,
      documentation: localFn.doc,
      parameters: localFn.params || [],
      activeParameter: commaCount
    };
  }
  return null;
}

// ---------------------------------------------------------------------------
// Mesin Real-Time Diagnostics (DiagnosticCollection v1.1.0)
// ---------------------------------------------------------------------------
const RESERVED_VAR_NAMES = new Set([
  "buat", "tetap", "tugas", "jika", "selain", "selainnya", "selama", "saat",
  "untuk", "ulangi", "kali", "setiap", "dari", "dalam", "coba", "tangkap",
  "kembalikan", "berhenti", "lanjut", "benar", "salah", "kosong", "dan",
  "atau", "bukan", "komponen", "modul", "impor", "sebagai",
  "tampilan", "klien", "let", "var", "const", "fn", "func", "function", "if",
  "else", "while", "for", "in", "return", "break", "continue", "true",
  "false", "null", "nil", "and", "or", "not",
  "jalankan", "latar", "izin", "syarat", "jamin", "reaktif", "kekal",
  "kompilasi", "gunakan", "paket", "asinkron", "tunggu", "cocokkan"
]);

function stripStringsAndComments(text) {
  const out = text.split("");
  const blank = (idx) => {
    if (idx >= 0 && idx < out.length && out[idx] !== "\n" && out[idx] !== "\r") {
      out[idx] = " ";
    }
  };
  const stack = [];
  let i = 0;
  while (i < text.length) {
    const frame = stack[stack.length - 1];
    const mode = frame ? frame.mode : "code";
    if (mode === "line") {
      if (text[i] === "\n") stack.pop();
      else blank(i);
      i++;
      continue;
    }
    if (mode === "block") {
      if (text.slice(i, i + 2) === "*/") {
        blank(i); blank(i + 1); i += 2; stack.pop();
      } else { blank(i); i++; }
      continue;
    }
    if (mode === "string" || mode === "triple") {
      const q = frame.quote;
      const isRaw = Boolean(frame.raw);
      if (!isRaw && text[i] === "$" && text[i + 1] === "{") {
        blank(i); blank(i + 1);
        stack.push({ mode: "code", interp: true, depth: 0 });
        i += 2;
        continue;
      }
      if (!isRaw && text[i] === "\\") {
        blank(i); blank(i + 1); i += 2; continue;
      }
      if (mode === "triple" && text.slice(i, i + 3) === q + q + q) {
        blank(i); blank(i + 1); blank(i + 2); i += 3; stack.pop(); continue;
      }
      if (mode === "string" && text[i] === q) {
        blank(i); i++; stack.pop(); continue;
      }
      blank(i); i++; continue;
    }
    // mode code (top-level atau di dalam ${ ... })
    if (frame && frame.interp) {
      if (text[i] === "{") frame.depth++;
      else if (text[i] === "}") {
        if (frame.depth === 0) { blank(i); i++; stack.pop(); continue; }
        frame.depth--;
      }
    }
    if (text.slice(i, i + 2) === "//") {
      blank(i); blank(i + 1); stack.push({ mode: "line" }); i += 2; continue;
    }
    if (text[i] === "#") {
      blank(i); stack.push({ mode: "line" }); i++; continue;
    }
    if (text.slice(i, i + 2) === "/*") {
      blank(i); blank(i + 1); stack.push({ mode: "block" }); i += 2; continue;
    }
    if ((text[i] === "r" || text[i] === "R") &&
        !/[\w$]/.test(text[i - 1] || " ")) {
      const tri = text.slice(i + 1, i + 4);
      if (tri === '"""' || tri === "'''") {
        blank(i); blank(i + 1); blank(i + 2); blank(i + 3);
        stack.push({ mode: "triple", quote: tri[0], raw: true }); i += 4; continue;
      }
      if (text[i + 1] === '"' || text[i + 1] === "'") {
        blank(i); blank(i + 1);
        stack.push({ mode: "string", quote: text[i + 1], raw: true }); i += 2; continue;
      }
    }
    const tri3 = text.slice(i, i + 3);
    if (tri3 === '"""' || tri3 === "'''") {
      blank(i); blank(i + 1); blank(i + 2);
      stack.push({ mode: "triple", quote: text[i], raw: false }); i += 3; continue;
    }
    if (text[i] === '"' || text[i] === "'") {
      blank(i);
      stack.push({ mode: "string", quote: text[i], raw: false });
      i++;
      continue;
    }
    i++;
  }
  return out.join("");
}

const CLIENT_RUNTIME_GLOBALS = new Set([
  "window", "document", "console", "Math", "Date", "JSON", "Array",
  "Object", "Number", "String", "Boolean", "Promise", "fetch",
  "setTimeout", "setInterval", "clearTimeout", "clearInterval",
  "requestAnimationFrame", "cancelAnimationFrame", "localStorage",
  "sessionStorage", "navigator", "location", "history", "Intl",
  "Event", "CustomEvent", "URL", "URLSearchParams", "FormData",
  "Headers", "Response", "Request", "HTMLElement", "Error", "RegExp",
  "Map", "Set", "Symbol", "undefined", "NaN", "Infinity", "isNaN",
  "isFinite", "parseInt", "parseFloat", "encodeURIComponent",
  "decodeURIComponent",
]);

function _extractParenParamLists(codeText, headRe) {
  const lists = [];
  let m;
  while ((m = headRe.exec(codeText)) !== null) {
    let i = m.index + m[0].length;
    let depth = 1;
    const start = i;
    while (i < codeText.length && depth > 0) {
      if (codeText[i] === "(") depth++;
      else if (codeText[i] === ")") depth--;
      i++;
    }
    if (depth === 0) lists.push(codeText.slice(start, i - 1));
  }
  return lists;
}

function _splitTopLevelParams(paramText) {
  const parts = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < paramText.length; i++) {
    const ch = paramText[i];
    if (ch === "(" || ch === "[" || ch === "{") depth++;
    else if (ch === ")" || ch === "]" || ch === "}") depth = Math.max(0, depth - 1);
    else if (ch === "," && depth === 0) {
      parts.push(paramText.slice(start, i));
      start = i + 1;
    }
  }
  parts.push(paramText.slice(start));
  return parts;
}

function _declaredSymbols(codeText, rawText) {
  const declared = new Set();
  const addParams = (paramText) => {
    if (!paramText) return;
    for (const part of _splitTopLevelParams(paramText)) {
      const m = part.trim().match(/^([A-Za-z_][\w$]*)/);
      if (m) declared.add(m[1]);
    }
  };
  const generics = /\b(?:kelas|class|tugas|fn|fungsi|func|function)\s+[A-Za-z_][\w$]*\s*<([^>\n]+)>/g;
  for (const m of codeText.matchAll(generics)) addParams(m[1]);
  const declPatterns = [
    /\b(?:(?:buat|tetap|statis|let|var|const|variabel|konstanta|reaktif|kekal)\s+)+([A-Za-z_][\w$]*)/g,
    /\bsimpan\s+([A-Za-z_][\w$]*)/g,
    /(?:^|[\n;])\s*([A-Za-z_][\w$]*)\s+(?:adalah(?!\s*\()|itu)\b/g,
    /(?:^|[\n;])\s*tanya\s+([A-Za-z_][\w$]*)\b(?!\s*\()/g,
    /\b(?:tugas|fn|fungsi|func|function)\s+([A-Za-z_][\w$]*)/g,
    /\b(?:kelas|class|komponen|component|modul|module|tampilan|struktur|gabungan|enum|sifat)\s+([A-Za-z_][\w$]*)/g,
    /\buntuk\s+setiap\s+([A-Za-z_][\w$]*)/g,
    /\bhitung\s+([A-Za-z_][\w$]*)\s+dari\b/g,
    /\b(?:untuk|for)\s+(?:\(\s*)?([A-Za-z_][\w$]*)\s+(?:in|dari|dalam)\b/g,
    /\b(?:untuk|for)\s*\(\s*(?:buat|let|var|tetap|const)?\s*([A-Za-z_][\w$]*)\s*=/g,
    /\btangkap\s+([A-Za-z_][\w$]*)/g,
    /\b(?:sebagai|as)\s+([A-Za-z_][\w$]*)/g,
    /\bgunakan\s+(?:paket\s+)?([A-Za-z_][\w$]*)(?!\s+(?:sebagai|as)\b)/g,
  ];
  for (const re of declPatterns) {
    let m;
    while ((m = re.exec(codeText)) !== null) declared.add(m[1]);
  }
  if (/\bhitung\s+dari\b/.test(codeText)) declared.add("angka");
  // Pola binding pada `cocokkan` (termasuk pola OR, enum destrukturisasi, & `maka`)
  const polaRe = /\bpola\s+([^\n=>]+?)(?=\s*(?:=>|\bmaka\b|\bjika\b))/g;
  let pm;
  while ((pm = polaRe.exec(codeText)) !== null) {
    for (const seg of pm[1].split("|")) {
      const s = seg.trim();
      if (/^[A-Za-z_][\w$]*$/.test(s) && s !== "_" && s !== "benar" && s !== "salah" && s !== "kosong" && s !== "true" && s !== "false" && s !== "null" && s !== "nil") {
        declared.add(s);
      }
      const tupleBind = s.match(/^[A-Za-z_][\w$]*::[A-Za-z_][\w$]*\s*\(([^)]*)\)$/);
      if (tupleBind) {
        for (const p of tupleBind[1].split(",")) {
          const id = p.trim();
          if (/^[A-Za-z_][\w$]*$/.test(id) && id !== "_") declared.add(id);
        }
      }
      const structBind = s.match(/^[A-Za-z_][\w$]*::[A-Za-z_][\w$]*\s*\{([^}]*)\}$/);
      if (structBind) {
        for (const p of structBind[1].split(",")) {
          const parts = p.split(":");
          const id = (parts.length > 1 ? parts[1] : parts[0]).trim();
          if (/^[A-Za-z_][\w$]*$/.test(id) && id !== "_") declared.add(id);
        }
      }
    }
  }
  if (rawText) {
    const bareImp = /\b(?:impor|import|gunakan)\s+(?:paket\s+)?["']([^"']+)["'](?!\s+(?:sebagai|as)\b)/g;
    let im;
    while ((im = bareImp.exec(rawText)) !== null) {
      const stem = im[1].replace(/^.*[\\/]/, "").replace(/\.(?:mhd|ns)$/i, "");
      if (stem) declared.add(stem);
    }
  }
  for (const pl of _extractParenParamLists(codeText, /\b(?:tugas|fn|fungsi|func|function)\s*(?:[A-Za-z_][\w$]*)?\s*(?:<[^>\n]+>\s*)?\(/g)) {
    addParams(pl);
  }
  for (const pl of _extractParenParamLists(codeText, /\btampilan\s+[A-Za-z_][\w$]*\s*\(/g)) {
    addParams(pl);
  }
  const arrowParen = /\(([^()]*)\)\s*=>/g;
  let fm;
  while ((fm = arrowParen.exec(codeText)) !== null) addParams(fm[1]);
  const arrowSingle = /(?<![\w$])([A-Za-z_][\w$]*)\s*=>/g;
  while ((fm = arrowSingle.exec(codeText)) !== null) declared.add(fm[1]);
  return declared;
}

function _klienRanges(stripped) {
  const ranges = [];
  const re = /\bklien\s*\{/g;
  let m;
  while ((m = re.exec(stripped)) !== null) {
    const start = m.index + m[0].length - 1;
    let depth = 0;
    let end = stripped.length;
    for (let i = start; i < stripped.length; i++) {
      if (stripped[i] === "{") depth++;
      else if (stripped[i] === "}") {
        depth--;
        if (depth === 0) { end = i + 1; break; }
      }
    }
    ranges.push([start, end]);
  }
  return ranges;
}

function analyzeUndefinedVariables(text) {
  const stripped = stripStringsAndComments(text);
  const declared = _declaredSymbols(stripped, text);
  const klienSpans = _klienRanges(stripped);
  const inKlien = (offset) => klienSpans.some(([s, e]) => offset >= s && offset < e);
  const allowed = new Set([
    ...Object.keys(KEYWORDS_ID), ...Object.keys(KEYWORDS_ALIAS),
    ...Object.keys(BUILTINS), ...Object.keys(MODULES),
    ...Object.keys(MODULE_ALIASES), ...Object.keys(CONSTANTS),
    ...Object.keys(TYPES),
    "ini", "induk", "hasil",
    "murni", "berkas", "jaringan", "basisdata", "layanan", "antarmuka",
    "masukan", "semua",
    "maka", "selesai", "akhir", "lakukan", "sampai", "hingga",
    "langkah", "loncat", "simpan", "itu", "jadi", "menjadi",
    "ubah", "ganti", "tambah", "kurangi", "dengan", "hitung",
    "sama", "tidak", "lebih", "besar", "kecil", "kurang",
    "tulis", "ucapkan", "bilang", "tanya", "rentang",
    // Pengurutan memori atomik, klausa rakitan, varian Hasil/Opsi (`profil inti` v3.0.0)
    "santai", "ambil", "lepas", "ambil_lepas", "urut",
    "keluaran", "rusak", "Ada", "Ok", "Galat", "Kosong",
  ]);
  // Kumpulkan juga nama varian enum & bidang struktur agar tidak dianggap variabel tak terdeklarasi
  const enumBodyRe = /\benum\s+[A-Za-z_][\w$]*\s*(?:<[^>]*>\s*)?\{([^}]*)\}/g;
  let em;
  while ((em = enumBodyRe.exec(stripped)) !== null) {
    for (const seg of em[1].split(",")) {
      const vm = seg.trim().match(/^([A-Za-z_][\w$]*)/);
      if (vm) declared.add(vm[1]);
    }
  }
  const diagnostics = [];
  const rawLines = stripped.split(/\n/);
  let lineStartOffset = 0;
  const wordRe = /[A-Za-z_][\w$]*/g;
  for (let lineIdx = 0; lineIdx < rawLines.length; lineIdx++) {
    const rawLine = rawLines[lineIdx];
    const line = rawLine.endsWith("\r") ? rawLine.slice(0, -1) : rawLine;
    // Lewati baris atribut kompilasi `@tataletak(c)`, `@jika(arsitektur == "x86_64")`, dll.
    if (/^\s*@[A-Za-z_][\w$]*/.test(line)) {
      lineStartOffset += rawLine.length + 1;
      continue;
    }
    let m;
    wordRe.lastIndex = 0;
    while ((m = wordRe.exec(line)) !== null) {
      const word = m[0];
      const idx = m.index;
      // Abaikan akhiran literal numerik (0xFFu32, 0b1010u8, 0o755, 24u32, 1e5)
      if (idx > 0 && /[0-9]/.test(line[idx - 1])) continue;
      if (declared.has(word) || allowed.has(word)) continue;
      if (CLIENT_RUNTIME_GLOBALS.has(word) && inKlien(lineStartOffset + idx)) continue;
      const before = line.slice(0, idx).replace(/\s+$/, "");
      if (before.endsWith(".") || before.endsWith("::") || before.endsWith("@")) continue;
      if (/\bgeser\s*\(\s*[A-Za-z_][\w$]*\s*,\s*$/.test(before)) continue;
      if (/(?:buat|tetap|statis|let|var|const|variabel|konstanta|reaktif|kekal|tugas|fn|fungsi|func|function|kelas|warisi|extends|komponen|modul|tampilan|struktur|gabungan|enum|setiap|tangkap|gunakan|paket)\s*$/.test(before)) continue;
      const after = line.slice(idx + word.length).replace(/^\s+/, "");
      if (after.startsWith(":")) continue;
      if (before.endsWith(":")) continue;
      if (/:\s*[A-Za-z_][\w$]*\.\s*$/.test(before)) continue;
      diagnostics.push({
        line: lineIdx,
        startCol: idx,
        endCol: idx + word.length,
        severity: "Error",
        message: `Variabel '${word}' belum dideklarasikan`,
      });
    }
    lineStartOffset += rawLine.length + 1;
  }
  return diagnostics;
}

function findDefinition(text, lineIdx, charIndex) {
  const lines = text.split(/\r?\n/);
  const lineText = lines[lineIdx] || "";
  const bounds = wordBoundsAt(lineText, charIndex);
  if (!bounds) return null;
  const word = bounds.word;
  const stripped = stripStringsAndComments(text);
  const codeLines = stripped.split(/\r?\n/);
  const declPatterns = [
    /\b(?:buat|tetap|let|var|const|variabel|konstanta|reaktif|kekal|simpan)\s+([A-Za-z_][\w$]*)/g,
    /(?:^|[\n;])\s*([A-Za-z_][\w$]*)\s+(?:adalah(?!\s*\()|itu)\b/g,
    /(?:^|[\n;])\s*tanya\s+([A-Za-z_][\w$]*)\b(?!\s*\()/g,
    /\b(?:tugas|fn|fungsi|func|function)\s+([A-Za-z_][\w$]*)/g,
    /\b(?:kelas|class|komponen|component|modul|module|tampilan|sifat)\s+([A-Za-z_][\w$]*)/g,
    /\b(?:sebagai|as)\s+([A-Za-z_][\w$]*)/g,
  ];
  for (let li = 0; li < codeLines.length; li++) {
    const codeLine = codeLines[li];
    for (const re of declPatterns) {
      re.lastIndex = 0;
      let m;
      while ((m = re.exec(codeLine)) !== null) {
        if (m[1] === word) {
          const startCol = m.index + m[0].length - word.length;
          return { name: word, line: li, startCol, endCol: startCol + word.length };
        }
      }
    }
    const head = codeLine.match(/\b(?:tugas|fn|fungsi|func|function|tampilan)\s*(?:[A-Za-z_][\w$]*)?\s*\(([^()]*)\)/);
    if (head) {
      const paramsText = head[1];
      const paramRe = /[A-Za-z_][\w$]*/g;
      let pm;
      while ((pm = paramRe.exec(paramsText)) !== null) {
        if (pm[0] === word) {
          const parenIdx = codeLine.indexOf("(", head.index);
          const startCol = parenIdx + 1 + pm.index;
          return { name: word, line: li, startCol, endCol: startCol + word.length };
        }
      }
    }
  }
  return null;
}

function analyzeDiagnostics(text) {
  const diagnostics = [];
  const lines = text.split(/\r?\n/);
  const stack = []; // { ch, expected, line, col }
  const openMap = { "{": "}", "(": ")", "[": "]" };
  const closeMap = { "}": "{", ")": "(", "]": "[" };

  let inTriple = null; // { quote: '"""'|"'''", line, col }
  let inBlockComment = null; // { line, col }

  for (let lineIdx = 0; lineIdx < lines.length; lineIdx++) {
    const line = lines[lineIdx];
    const n = line.length;
    let i = 0;
    let quote = null; // '"' or "'"
    let quoteStart = 0;
    let rawQuote = false;
    let codeOnly = "";

    while (i < n) {
      const ch = line[i];

      if (inBlockComment) {
        if (line.slice(i, i + 2) === "*/") {
          inBlockComment = null;
          i += 2;
        } else {
          i++;
        }
        continue;
      }

      if (inTriple) {
        if (!inTriple.raw && ch === "\\" && i + 1 < n) {
          i += 2;
        } else if (line.slice(i, i + 3) === inTriple.quote) {
          inTriple = null;
          i += 3;
        } else {
          i++;
        }
        continue;
      }

      if (quote) {
        if (!rawQuote && line.slice(i, i + 2) === "${") {
          // Lewati seluruh ekspresi interpolasi ${ ... } termasuk kutip bersarangnya
          let d = 1;
          let iq = null;
          i += 2;
          while (i < n && d > 0) {
            const ic = line[i];
            if (iq) {
              if (ic === "\\" && i + 1 < n) { i += 2; continue; }
              if (ic === iq) iq = null;
              i++;
              continue;
            }
            if (ic === '"' || ic === "'") { iq = ic; i++; continue; }
            if (ic === "{") d++;
            else if (ic === "}") d--;
            i++;
          }
          continue;
        }
        if (!rawQuote && ch === "\\" && i + 1 < n) {
          i += 2;
          continue;
        }
        if (ch === quote) {
          quote = null;
          rawQuote = false;
        }
        i++;
        continue;
      }

      // Komentar satu baris
      if (line.slice(i, i + 2) === "//" || ch === "#") {
        break;
      }
      // Komentar blok
      if (line.slice(i, i + 2) === "/*") {
        inBlockComment = { line: lineIdx, col: i };
        i += 2;
        continue;
      }
      // Raw string r"""...""", r'''...''', r"...", r'...'
      if ((ch === "r" || ch === "R") && (i === 0 || !/[A-Za-z0-9_$]/.test(line[i - 1]))) {
        const tri = line.slice(i + 1, i + 4);
        if (tri === '"""' || tri === "'''") {
          inTriple = { quote: tri, line: lineIdx, col: i, raw: true };
          i += 4;
          continue;
        }
        const nxt = line[i + 1];
        if (nxt === '"' || nxt === "'") {
          quote = nxt;
          quoteStart = i;
          rawQuote = true;
          i += 2;
          continue;
        }
      }
      // Triple-quoted string
      const tri = line.slice(i, i + 3);
      if (tri === '"""' || tri === "'''") {
        inTriple = { quote: tri, line: lineIdx, col: i, raw: false };
        i += 3;
        continue;
      }
      // Single-line string
      if (ch === '"' || ch === "'") {
        quote = ch;
        quoteStart = i;
        rawQuote = false;
        i++;
        continue;
      }

      codeOnly += ch;

      if (openMap[ch]) {
        stack.push({ ch, expected: openMap[ch], line: lineIdx, col: i });
      } else if (closeMap[ch]) {
        if (stack.length === 0) {
          diagnostics.push({
            line: lineIdx,
            startCol: i,
            endCol: i + 1,
            severity: "Error",
            message: `Tanda penutup '${ch}' tidak memiliki pasangan pembuka '${closeMap[ch]}'`
          });
        } else {
          const top = stack[stack.length - 1];
          if (top.expected !== ch) {
            diagnostics.push({
              line: lineIdx,
              startCol: i,
              endCol: i + 1,
              severity: "Error",
              message: `Diharapkan '${top.expected}' untuk menutup '${top.ch}' (baris ${top.line + 1}), tetapi ditemukan '${ch}'`
            });
          } else {
            stack.pop();
          }
        }
      }
      i++;
    }

    if (quote) {
      diagnostics.push({
        line: lineIdx,
        startCol: quoteStart,
        endCol: Math.max(quoteStart + 1, n),
        severity: "Error",
        message: `String tidak ditutup dengan tanda kutip ${quote} (gunakan ${quote}${quote}${quote}...${quote}${quote}${quote} untuk string multi-baris)`
      });
    }

    // Cek aturan sintaks Mohede per baris (di luar string & komentar)
    const trimmed = codeOnly.trim();
    if (trimmed) {
      // 1. Nama variabel tidak boleh kata kunci (kecuali modifier `buat reaktif x` / `buat kekal x`)
      const badVar = trimmed.match(/^(?:(?:buat|tetap|let|var|const|reaktif|kekal)\s+)+([A-Za-z_][\w$]*)\b/);
      if (badVar && RESERVED_VAR_NAMES.has(badVar[1])) {
        const col = line.indexOf(badVar[1]);
        diagnostics.push({
          line: lineIdx,
          startCol: Math.max(0, col),
          endCol: Math.max(0, col) + badVar[1].length,
          severity: "Error",
          message: `'${badVar[1]}' adalah kata kunci Mohede dan tidak boleh dipakai sebagai nama variabel`
        });
      }

      // 2. `ulangi N { ... }` lupa kata `kali`
      if (/^ulangi\s+[^\{]+\{/.test(trimmed) && !/\bkali\b/.test(trimmed)) {
        diagnostics.push({
          line: lineIdx,
          startCol: line.indexOf("ulangi"),
          endCol: n,
          severity: "Error",
          message: "Sintaks 'ulangi' membutuhkan kata kunci 'kali', contoh: ulangi 5 kali { ... }"
        });
      }

      // 3. `untuk setiap x { ... }` lupa kata `dari`
      if (/^untuk\s+setiap\s+[A-Za-z_][\w$]*\s*\{/.test(trimmed)) {
        diagnostics.push({
          line: lineIdx,
          startCol: line.indexOf("untuk"),
          endCol: n,
          severity: "Error",
          message: "Sintaks 'untuk setiap' membutuhkan kata kunci 'dari', contoh: untuk setiap item dari koleksi { ... }"
        });
      }
    }
  }

  if (inTriple) {
    diagnostics.push({
      line: inTriple.line,
      startCol: inTriple.col,
      endCol: inTriple.col + 3,
      severity: "Error",
      message: `String multi-baris ${inTriple.quote} tidak ditutup hingga akhir file`
    });
  }

  if (inBlockComment) {
    diagnostics.push({
      line: inBlockComment.line,
      startCol: inBlockComment.col,
      endCol: inBlockComment.col + 2,
      severity: "Error",
      message: "Komentar blok /* tidak ditutup dengan */"
    });
  }

  for (const unclosed of stack) {
    diagnostics.push({
      line: unclosed.line,
      startCol: unclosed.col,
      endCol: unclosed.col + 1,
      severity: "Error",
      message: `Tanda pembuka '${unclosed.ch}' tidak ditutup dengan '${unclosed.expected}'`
    });
  }

  diagnostics.push(...analyzeUndefinedVariables(text));
  return diagnostics;
}

module.exports = {
  KEYWORDS_ID,
  KEYWORDS_ALIAS,
  TYPES,
  ATTRIBUTES,
  BUILTINS,
  CONSTANTS,
  MODULES,
  MODULE_ALIASES,
  INSTANCE_MEMBERS,
  inferVariableTypes,
  extractDocumentSymbols,
  getCompletions,
  getHover,
  getSignatureHelp,
  analyzeDiagnostics,
  analyzeUndefinedVariables,
  findDefinition,
  stripStringsAndComments,
  RESERVED_VAR_NAMES
};

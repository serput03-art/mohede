"use strict";

/**
 * Data bahasa & mesin IntelliSense / Hover / Signature Help NusaScript v4.0.0.
 * Tanpa dependensi eksternal agar ringan di VS Code dan mudah diuji dengan Node.
 */

// ---------------------------------------------------------------------------
// Kata kunci utama Bahasa Indonesia v3-v4 (prioritas tertinggi pada auto-complete)
// ---------------------------------------------------------------------------
const KEYWORDS_ID = {
  buat: {
    detail: "Deklarasi variabel (v3)",
    insertText: "buat ${1:nama} = ${2:nilai}",
    isSnippet: true,
    doc: [
      "**`buat`** — Mendeklarasikan variabel baru yang nilainya dapat diubah.",
      "",
      "Mendukung anotasi tipe opsional (`teks`, `angka`, `logika`, `daftar`, `objek`).",
      "",
      "```ns",
      "buat nama: teks = \"Budi\"",
      "buat skor = 0",
      "skor += 10",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `let`, `var`, `variabel`."
    ].join("\n")
  },
  tetap: {
    detail: "Deklarasi konstanta (v3)",
    insertText: "tetap ${1:NAMA} = ${2:nilai}",
    isSnippet: true,
    doc: [
      "**`tetap`** — Mendeklarasikan konstanta yang tidak dapat diubah atau didefinisikan ulang.",
      "",
      "```ns",
      "tetap TAHUN_LAHIR: angka = 2002",
      "tetap PPN = 0.11",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `const`, `konstanta`."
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
      "```ns",
      "tugas sapa(nama, salam = \"Halo\") {",
      "    kembalikan \"${salam}, ${nama}!\"",
      "}",
      "buat tambah = tugas(a, b) => a + b",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `fn`, `fungsi`, `func`, `function`."
    ].join("\n")
  },
  jika: {
    detail: "Percabangan kondisi",
    insertText: "jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`jika`** — Menjalankan blok kode apabila kondisi bernilai benar (*truthy*).",
      "",
      "```ns",
      "jika nilai >= 90 {",
      "    cetak(\"A\")",
      "} selain jika nilai >= 80 {",
      "    cetak(\"B\")",
      "} selainnya {",
      "    cetak(\"C\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `if`."
    ].join("\n")
  },
  "selain jika": {
    detail: "Percabangan alternatif (else if)",
    insertText: "selain jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selain jika`** — Cabang kondisi alternatif setelah blok `jika`.",
      "",
      "```ns",
      "} selain jika skor >= 60 {",
      "    cetak(\"Remedial\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `else if`."
    ].join("\n")
  },
  selainnya: {
    detail: "Cabang bawaan percabangan (else)",
    insertText: "selainnya {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selainnya`** — Cabang yang dijalankan jika semua kondisi `jika`/`selain jika` sebelumnya salah.",
      "",
      "```ns",
      "jika aktif {",
      "    cetak(\"Aktif\")",
      "} selainnya {",
      "    cetak(\"Nonaktif\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias: `selain`, `else`."
    ].join("\n")
  },
  selain: {
    detail: "Awalan `selain jika` / alias `selainnya`",
    insertText: "selain jika ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selain`** — Dipakai dalam `selain jika kondisi { ... }` atau sebagai alias singkat `selainnya { ... }`.",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  selama: {
    detail: "Perulangan bersyarat (v3)",
    insertText: "selama ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`selama`** — Mengulangi blok selama kondisi tetap bernilai benar.",
      "",
      "```ns",
      "buat i = 0",
      "selama i < 10 {",
      "    i += 1",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias: `saat`, `while`."
    ].join("\n")
  },
  saat: {
    detail: "Perulangan bersyarat (alias `selama`)",
    insertText: "saat ${1:kondisi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`saat`** — Alias untuk `selama` (`while`).",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  ulangi: {
    detail: "Perulangan ringkas N kali (v3)",
    insertText: "ulangi ${1:10} kali {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`ulangi N kali`** — Mengulangi blok kode tepat sebanyak `N` kali (`N >= 0`).",
      "",
      "```ns",
      "ulangi 5 kali {",
      "    cetak(\"Halo Nusantara!\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  kali: {
    detail: "Pelengkap sintaks `ulangi N kali`",
    insertText: "kali {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`kali`** — Kata pelengkap wajib setelah jumlah pengulangan pada `ulangi N kali { ... }`.",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  "untuk setiap": {
    detail: "Perulangan koleksi v3",
    insertText: "untuk setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`untuk setiap <item> dari <koleksi>`** — Mengiterasi setiap elemen dalam daftar (`list`), karakter dalam `teks`, atau kunci dalam peta (`map`).",
      "",
      "```ns",
      "buat buah = [\"apel\", \"jeruk\", \"mangga\"]",
      "untuk setiap b dari buah {",
      "    cetak(\"Buah: ${b}\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `for x in koleksi`."
    ].join("\n")
  },
  untuk: {
    detail: "Perulangan (`untuk setiap ... dari ...`)",
    insertText: "untuk setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`untuk`** — Memulai perulangan `untuk setiap item dari koleksi { ... }` atau perulangan gaya C `untuk (buat i = 0; i < 10; i++) { ... }`.",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `for`."
    ].join("\n")
  },
  setiap: {
    detail: "Pelengkap `untuk setiap item dari koleksi`",
    insertText: "setiap ${1:item} dari ${2:koleksi} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`setiap`** — Dipakai bersama `untuk`: `untuk setiap item dari koleksi { ... }`.",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  dari: {
    detail: "Sumber iterasi pada `untuk setiap`",
    insertText: "dari ",
    isSnippet: false,
    doc: [
      "**`dari`** — Menentukan sumber koleksi pada `untuk setiap item dari koleksi` (juga alias operator keanggotaan `in`/`dalam`).",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  dalam: {
    detail: "Operator keanggotaan (`x dalam koleksi`)",
    insertText: "dalam ",
    isSnippet: false,
    doc: [
      "**`dalam`** — Memeriksa apakah elemen/kunci/subteks ada di dalam daftar, peta, atau teks.",
      "",
      "```ns",
      "jika \"nama\" dalam data {",
      "    cetak(data.nama)",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya** | Alias: `in`, `dari`."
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
      "```ns",
      "coba {",
      "    buat hasil = 10 / 0",
      "} tangkap gagal {",
      "    cetak(\"Tertangkap: ${gagal}\")",
      "}",
      "```",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  tangkap: {
    detail: "Penangkap error setelah blok `coba` (v3)",
    insertText: "tangkap ${1:gagal} {\n\t$0\n}",
    isSnippet: true,
    doc: [
      "**`tangkap`** — Menangani error yang terjadi di dalam blok `coba`. Variabel pesan error bersifat opsional.",
      "",
      "Dukungan native C++20: **Ya**."
    ].join("\n")
  },
  kembalikan: {
    detail: "Keluar dari tugas/fungsi dengan nilai",
    insertText: "kembalikan ",
    isSnippet: false,
    doc: [
      "**`kembalikan [nilai]`** — Mengakhiri eksekusi `tugas`/`fungsi` dan mengembalikan nilai (atau `kosong` bila tanpa nilai).",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `return`."
    ].join("\n")
  },
  berhenti: {
    detail: "Hentikan perulangan (break)",
    insertText: "berhenti",
    isSnippet: false,
    doc: [
      "**`berhenti`** — Keluar segera dari perulangan (`selama`, `ulangi`, `untuk setiap`).",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `break`."
    ].join("\n")
  },
  lanjut: {
    detail: "Loncat ke iterasi berikutnya (continue)",
    insertText: "lanjut",
    isSnippet: false,
    doc: [
      "**`lanjut`** — Melewati sisa blok iterasi saat ini dan lanjut ke iterasi berikutnya.",
      "",
      "Dukungan native C++20: **Ya** | Alias lama: `continue`."
    ].join("\n")
  },
  benar: {
    detail: "Literal logika true",
    insertText: "benar",
    isSnippet: false,
    doc: "**`benar`** — Nilai boolean `true`.\n\nDukungan native C++20: **Ya** | Alias: `true`."
  },
  salah: {
    detail: "Literal logika false",
    insertText: "salah",
    isSnippet: false,
    doc: "**`salah`** — Nilai boolean `false`.\n\nDukungan native C++20: **Ya** | Alias: `false`."
  },
  kosong: {
    detail: "Literal nilai kosong (null)",
    insertText: "kosong",
    isSnippet: false,
    doc: "**`kosong`** — Nilai ketiadaan data (`null`).\n\nDukungan native C++20: **Ya** | Alias: `null`, `nil`."
  },
  dan: {
    detail: "Operator logika AND (&&)",
    insertText: "dan ",
    isSnippet: false,
    doc: "**`dan`** — Operator logika AND dengan *short-circuit* (setara `&&`).\n\nDukungan native C++20: **Ya** | Alias: `and`, `&&`."
  },
  atau: {
    detail: "Operator logika OR (||)",
    insertText: "atau ",
    isSnippet: false,
    doc: "**`atau`** — Operator logika OR dengan *short-circuit* (setara `||`).\n\nDukungan native C++20: **Ya** | Alias: `or`, `||`."
  },
  bukan: {
    detail: "Operator negasi logika NOT (!)",
    insertText: "bukan ",
    isSnippet: false,
    doc: "**`bukan`** — Membalik nilai kebenaran (*negasi*, setara `!`).\n\nDukungan native C++20: **Ya** | Alias: `not`, `!`."
  },
  komponen: {
    detail: "Deklarasi komponen ber-state",
    insertText: "komponen ${1:NamaKomponen} {\n\tbuat ${2:data} = ${3:[]}\n\n\ttugas ${4:mulai}() {\n\t\t$0\n\t}\n}",
    isSnippet: true,
    doc: [
      "**`komponen`** — Wadah state dan tugas bisnis yang dapat diakses sebagai namespace (`NamaKomponen.anggota`).",
      "",
      "```ns",
      "komponen Keranjang {",
      "    buat items = []",
      "    tugas tambah(nama, harga) { items.push({ nama, harga }) }",
      "}",
      "```",
      "",
      "Mode eksekusi: **Interpreter** | Alias lama: `component`."
    ].join("\n")
  },
  modul: {
    detail: "Deklarasi modul inline",
    insertText: "modul ${1:NamaModul} {\n\ttetap ${2:VERSI} = ${3:1}\n\n\ttugas ${4:hitung}(${5:x}) {\n\t\t$0\n\t}\n}",
    isSnippet: true,
    doc: [
      "**`modul`** — Mengelompokkan fungsi utilitas dan konstanta dalam satu namespace inline.",
      "",
      "Mode eksekusi: **Interpreter** | Alias lama: `module`."
    ].join("\n")
  },
  impor: {
    detail: "Muat file .ns sebagai modul",
    insertText: "impor \"${1:file.ns}\" sebagai ${2:Alias}",
    isSnippet: true,
    doc: [
      "**`impor \"path.ns\" [sebagai Alias]`** — Memuat file `.ns` lain (relatif terhadap file saat ini) menjadi namespace.",
      "",
      "```ns",
      "impor \"helper_diskon.ns\" sebagai Diskon",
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
    doc: "**`sebagai`** — Menentukan nama alias namespace pada `impor \"file.ns\" sebagai Alias`.\n\nAlias lama: `as`."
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
      "```ns",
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
      "**`klien { ... }`** — Ekspresi blok yang mentranspilasi kode NusaScript ke ES2022 JavaScript terisolasi (IIFE) lengkap dengan micro-runtime reaktif untuk browser.",
      "",
      "Helper bawaan di dalam `klien { ... }`: `status(awal)` (`.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `efek(fn)`, `pilih(sel)`, `pilihSemua(sel)`, `dengar(target, event, fn)`, `ambilJSON(url, cb)`, dan `waktuZona(tz)`.",
      "",
      "```ns",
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
  as: { aliasOf: "sebagai", detail: "Alias `sebagai`" }
};

// ---------------------------------------------------------------------------
// Anotasi Tipe Data (diperiksa saat runtime di interpreter & native C++20)
// ---------------------------------------------------------------------------
const TYPES = {
  teks: { detail: "Tipe string (v3)", doc: "**`teks`** — Tipe data string/teks (alias: `string`, `str`)." },
  angka: { detail: "Tipe numerik int/float (v3)", doc: "**`angka`** — Tipe data bilangan bulat atau pecahan (alias: `number`)." },
  bulat: { detail: "Tipe bilangan bulat (v3)", doc: "**`bulat`** — Tipe bilangan bulat `int` (alias: `int`, `integer`)." },
  pecahan: { detail: "Tipe bilangan desimal (v3)", doc: "**`pecahan`** — Tipe bilangan desimal `float` (menerima `int` juga)." },
  logika: { detail: "Tipe boolean benar/salah (v3)", doc: "**`logika`** — Tipe boolean `benar`/`salah` (alias: `bool`, `boolean`)." },
  daftar: { detail: "Tipe koleksi list (v3)", doc: "**`daftar`** — Tipe daftar terurut `[a, b, c]` (alias: `list`, `array`)." },
  objek: { detail: "Tipe peta kunci-nilai (v3)", doc: "**`objek`** — Tipe map/kamus `{ kunci: nilai }` (alias: `map`, `dict`)." },
  semua: { detail: "Tipe bebas apa saja (v3)", doc: "**`semua`** — Menerima nilai tipe apa pun (alias: `any`)." },
  string: { detail: "Alias tipe `teks`", doc: "**`string`** — Alias untuk tipe `teks`." },
  int: { detail: "Alias tipe `bulat`", doc: "**`int`** — Bilangan bulat (alias `bulat`)." },
  float: { detail: "Alias tipe `pecahan`", doc: "**`float`** — Bilangan desimal (alias `pecahan`)." },
  number: { detail: "Alias tipe `angka`", doc: "**`number`** — Bilangan bulat atau pecahan (alias `angka`)." },
  bool: { detail: "Alias tipe `logika`", doc: "**`bool`** — Boolean `benar`/`salah` (alias `logika`)." },
  list: { detail: "Alias tipe `daftar`", doc: "**`list`** — Koleksi daftar terurut (alias `daftar`)." },
  map: { detail: "Alias tipe `objek`", doc: "**`map`** — Peta kunci-nilai (alias `objek`)." },
  any: { detail: "Alias tipe `semua`", doc: "**`any`** — Tipe bebas (alias `semua`)." }
};

// ---------------------------------------------------------------------------
// Fungsi Bawaan (Builtins) & Konstanta
// ---------------------------------------------------------------------------
const BUILTINS = {
  cetak: {
    sig: "cetak(...nilai)",
    params: ["...nilai: Nilai yang akan dicetak (dipisah spasi)"],
    detail: "Cetak nilai ke terminal",
    doc: "Mencetak satu atau lebih nilai ke output standar diikuti baris baru. Mengembalikan `kosong`.\n\nNative C++20: **Ya** | Alias: `tampilkan`, `print`."
  },
  tampilkan: {
    sig: "tampilkan(...nilai)",
    params: ["...nilai: Nilai yang akan ditampilkan"],
    detail: "Alias `cetak`",
    doc: "Alias Bahasa Indonesia untuk `cetak(...)`.\n\nNative C++20: **Ya**."
  },
  panjang: {
    sig: "panjang(koleksi)",
    params: ["koleksi: teks, daftar, atau objek (map)"],
    detail: "Hitung panjang teks/daftar/peta",
    doc: "Mengembalikan jumlah karakter (`teks`), elemen (`daftar`), atau pasangan kunci (`objek`).\n\nNative C++20: **Ya** | Alias: `len`."
  },
  tipe: {
    sig: "tipe(nilai)",
    params: ["nilai: Ekspresi atau variabel"],
    detail: "Ambil nama tipe nilai",
    doc: "Mengembalikan nama tipe sebagai teks: `\"int\"`, `\"float\"`, `\"string\"`, `\"bool\"`, `\"null\"`, `\"list\"`, `\"map\"`, `\"function\"`, dll.\n\nNative C++20: **Ya** | Alias: `type`, `tip`."
  },
  teks: {
    sig: "teks(nilai)",
    params: ["nilai: Nilai apa pun"],
    detail: "Konversi nilai menjadi teks",
    doc: "Mengubah nilai apa pun menjadi representasi string (`teks`).\n\nNative C++20: **Ya** | Alias: `str`."
  },
  int: {
    sig: "int(nilai)",
    params: ["nilai: angka atau teks numerik"],
    detail: "Konversi ke bilangan bulat (int)",
    doc: "Mengubah bilangan desimal atau teks angka menjadi bilangan bulat (`int`).\n\nNative C++20: **Ya**."
  },
  float: {
    sig: "float(nilai)",
    params: ["nilai: angka atau teks numerik"],
    detail: "Konversi ke bilangan desimal (float)",
    doc: "Mengubah bilangan atau teks angka menjadi `float`.\n\nNative C++20: **Ya**."
  },
  bool: {
    sig: "bool(nilai)",
    params: ["nilai: Nilai apa pun"],
    detail: "Konversi ke logika benar/salah",
    doc: "Mengubah nilai menjadi `benar` atau `salah` sesuai aturan *truthiness* (`kosong`, `salah`, `0`, `\"\"`, `[]`, `{}` bernilai `salah`).\n\nNative C++20: **Ya**."
  },
  masukan: {
    sig: "masukan(pesan?)",
    params: ["pesan?: Teks prompt opsional sebelum membaca input"],
    detail: "Baca satu baris input dari pengguna",
    doc: "Menampilkan prompt opsional lalu membaca satu baris teks dari terminal.\n\nNative C++20: **Ya** | Alias: `input`."
  },
  range: {
    sig: "range(akhir) | range(awal, akhir, langkah?)",
    params: ["awal/akhir: Batas bilangan bulat", "akhir?: Batas eksklusif", "langkah?: Selisih tiap langkah (≠ 0)"],
    detail: "Buat daftar deret bilangan bulat",
    doc: "Menghasilkan daftar angka `[awal, ..., akhir - 1]`.\n\nNative C++20: **Ya**."
  },
  abs: {
    sig: "abs(angka)",
    params: ["angka: Nilai numerik"],
    detail: "Nilai mutlak",
    doc: "Mengembalikan nilai mutlak (non-negatif) dari sebuah angka.\n\nNative C++20: **Ya**."
  },
  minimum: {
    sig: "minimum(...nilai) | minimum(daftar)",
    params: ["...nilai: Daftar nilai atau beberapa argumen"],
    detail: "Ambil nilai terkecil",
    doc: "Mengembalikan nilai terkecil dari beberapa argumen atau dari satu `daftar`.\n\nNative C++20: **Ya** | Alias: `min`."
  },
  maksimum: {
    sig: "maksimum(...nilai) | maksimum(daftar)",
    params: ["...nilai: Daftar nilai atau beberapa argumen"],
    detail: "Ambil nilai terbesar",
    doc: "Mengembalikan nilai terbesar dari beberapa argumen atau dari satu `daftar`.\n\nNative C++20: **Ya** | Alias: `max`."
  },
  akar: {
    sig: "akar(angka)",
    params: ["angka: Bilangan >= 0"],
    detail: "Akar kuadrat",
    doc: "Menghitung akar kuadrat (√x).\n\nNative C++20: **Ya** | Alias: `sqrt`."
  },
  floor: {
    sig: "floor(angka)",
    params: ["angka: Bilangan"],
    detail: "Pembulatan ke bawah",
    doc: "Membulatkan angka ke bilangan bulat terbesar yang <= angka.\n\nNative C++20: **Ya**."
  },
  ceil: {
    sig: "ceil(angka)",
    params: ["angka: Bilangan"],
    detail: "Pembulatan ke atas",
    doc: "Membulatkan angka ke bilangan bulat terkecil yang >= angka.\n\nNative C++20: **Ya**."
  },
  bulatkan: {
    sig: "bulatkan(angka, digit?)",
    params: ["angka: Bilangan", "digit?: Jumlah angka di belakang koma (opsional)"],
    detail: "Bulatkan angka",
    doc: "Membulatkan bilangan ke bilangan bulat terdekat atau ke jumlah digit desimal tertentu.\n\nNative C++20: **Ya** | Alias: `round`."
  },
  pangkat: {
    sig: "pangkat(basis, eksponen)",
    params: ["basis: Bilangan pokok", "eksponen: Pangkat"],
    detail: "Hitung perpangkatan (a ** b)",
    doc: "Menghitung `basis ** eksponen`.\n\nNative C++20: **Ya** | Alias: `pow`."
  },
  acakInt: {
    sig: "acakInt(bawah, atas)",
    params: ["bawah: Batas bawah inklusif (int)", "atas: Batas atas inklusif (int)"],
    detail: "Bilangan bulat acak [bawah, atas]",
    doc: "Menghasilkan bilangan bulat acak antara `bawah` hingga `atas` (keduanya inklusif).\n\nNative C++20: **Ya** | Alias: `randint`."
  },
  acak: {
    sig: "acak()",
    params: [],
    detail: "Bilangan acak desimal [0.0, 1.0)",
    doc: "Menghasilkan angka acak bertipe `float` pada rentang `[0.0, 1.0)`.\n\nNative C++20: **Ya** | Alias: `random`."
  },
  cekTabrakan: {
    sig: "cekTabrakan(objekA, objekB)",
    params: ["objekA: Peta {x, y, w, h} atau {x, y, r}", "objekB: Peta {x, y, w, h} atau {x, y, r}"],
    detail: "Deteksi tabrakan 2D (AABB / Lingkaran)",
    doc: "Mengembalikan `benar` jika dua objek 2D (kotak-kotak, lingkaran-lingkaran, atau kotak-lingkaran) saling bertabrakan.\n\nNative C++20: **Ya** | Alias: `tabrakan`, `g.cekTabrakan`."
  },
  push: {
    sig: "push(daftar, ...elemen)",
    params: ["daftar: List tujuan", "...elemen: Satu atau lebih elemen yang ditambahkan"],
    detail: "Tambahkan elemen ke akhir daftar",
    doc: "Menambahkan elemen ke akhir `daftar` secara in-place dan mengembalikan `daftar`.\n\nNative C++20: **Ya**."
  },
  pop: {
    sig: "pop(daftar, indeks?)",
    params: ["daftar: List sumber", "indeks?: Indeks yang dihapus (default: -1 / terakhir)"],
    detail: "Ambil dan hapus elemen daftar",
    doc: "Menghapus dan mengembalikan elemen dari `daftar`.\n\nNative C++20: **Ya**."
  },
  keys: {
    sig: "keys(peta)",
    params: ["peta: Objek map"],
    detail: "Daftar semua kunci peta",
    doc: "Mengembalikan daftar berisi semua kunci dalam `peta`.\n\nNative C++20: **Ya**."
  },
  values: {
    sig: "values(peta)",
    params: ["peta: Objek map"],
    detail: "Daftar semua nilai peta",
    doc: "Mengembalikan daftar berisi semua nilai dalam `peta`.\n\nNative C++20: **Ya**."
  },
  contains: {
    sig: "contains(wadah, item)",
    params: ["wadah: Daftar, peta, atau teks", "item: Nilai/kunci/subteks yang dicari"],
    detail: "Periksa keberadaan item",
    doc: "Sama dengan operator `item dalam wadah`.\n\nNative C++20: **Ya**."
  },
  upper: {
    sig: "upper(teks)",
    params: ["teks: String sumber"],
    detail: "Ubah ke HURUF BESAR",
    doc: "Mengubah semua huruf menjadi kapital.\n\nNative C++20: **Ya**."
  },
  lower: {
    sig: "lower(teks)",
    params: ["teks: String sumber"],
    detail: "Ubah ke huruf kecil",
    doc: "Mengubah semua huruf menjadi huruf kecil.\n\nNative C++20: **Ya**."
  },
  trim: {
    sig: "trim(teks)",
    params: ["teks: String sumber"],
    detail: "Hapus spasi di awal & akhir",
    doc: "Menghapus spasi, tab, dan newline di awal dan akhir teks.\n\nNative C++20: **Ya**."
  },
  split: {
    sig: "split(teks, pemisah?)",
    params: ["teks: String sumber", "pemisah?: Teks pemisah (default: whitespace)"],
    detail: "Pecah teks menjadi daftar",
    doc: "Memecah string menjadi `daftar` bagian berdasarkan pemisah.\n\nNative C++20: **Ya**."
  },
  join: {
    sig: "join(daftar, pemisah?)",
    params: ["daftar: List elemen", "pemisah?: Teks penghubung (default: \"\")"],
    detail: "Gabungkan daftar menjadi satu teks",
    doc: "Menggabungkan semua elemen daftar menjadi string.\n\nNative C++20: **Ya**."
  },
  assert: {
    sig: "assert(kondisi, pesan?)",
    params: ["kondisi: Ekspresi yang harus benar", "pesan?: Pesan error opsional"],
    detail: "Verifikasi asersi runtime",
    doc: "Memicu error runtime apabila `kondisi` bernilai salah.\n\nNative C++20: **Ya**."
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
  tabrakan: { aliasOf: "cekTabrakan" }
};

const CONSTANTS = {
  PI: { detail: "Konstanta matematika π (3.141592653589793)", doc: "**`PI`** — Konstanta matematika `3.141592653589793`.\n\nNative C++20: **Ya**." },
  E: { detail: "Konstanta Euler e (2.718281828459045)", doc: "**`E`** — Konstanta bilangan Euler `2.718281828459045`.\n\nNative C++20: **Ya**." }
};

// ---------------------------------------------------------------------------
// Modul Bawaan v3 (Layanan, Tampilan, BasisData, Berkas, Permainan) & Instance
// ---------------------------------------------------------------------------
const MODULES = {
  Layanan: {
    detail: "Modul Backend HTTP Server, Streaming 206, Gzip & Hot-Reload (v4.0)",
    doc: [
      "**`Layanan`** — Modul bawaan untuk membangun backend HTTP server & REST API tanpa dependensi eksternal.",
      "",
      "Mendukung routing REST, file statis dengan **HTTP 206 Partial Content** (video scrubbing), **ETag/304**, **kompresi Gzip otomatis**, serta **SSE Hot-Reload** (`python nusa.py dev`).",
      "",
      "```ns",
      "buat app = Layanan.buat(\"API Toko\")",
      "app.statis(\"assets\", \"/assets\")",
      "app.dapatkan(\"/\", tugas(req, res) {",
      "    res.json({ pesan: \"Halo dari NusaScript v4.0!\" })",
      "})",
      "app.jalankan(8000)",
      "```",
      "",
      "Alias: `Server`, `Http`."
    ].join("\n"),
    members: {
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
    detail: "Modul Fullstack HTML5, Tata Letak Penuh, Motion & CSS-in-Nusa (v4.0)",
    doc: [
      "**`Tampilan`** — Modul bawaan untuk membangun aplikasi web fullstack hingga situs editorial interaktif kelas studio (HTML5 + CSS variabel + Google Fonts + komponen gerak/scroll + runtime form/tab/modal) 100% dari `.ns`.",
      "",
      "```ns",
      "buat isi = Tampilan.bagian(\"hero\", Tampilan.elemen(\"h1\", \"Halo!\"), { tema: \"gelap\" })",
      "res.html(Tampilan.halaman(\"Beranda\", isi, { tataLetak: \"penuh\", animasiHalus: benar }))",
      "```",
      "",
      "Alias: `Web`, `UI`."
    ].join("\n"),
    members: {
      halaman: {
        kind: "Method",
        sig: "Tampilan.halaman(judul, isi, opsi?)",
        params: ["judul: Judul halaman HTML", "isi: Konten HTML halaman", "opsi?: Peta { tataLetak: \"penuh\"|\"bawaan\", font, tema, deskripsi, gaya, skrip, kepala, bodyKelas, animasiHalus, gulirHalus, tanpaRuntime, bahasa }"],
        insertText: "halaman(\"${1:Judul Halaman}\", ${2:isi}, { tataLetak: \"penuh\" })",
        isSnippet: true,
        detail: "Bangun dokumen HTML5 lengkap (mode bawaan atau tataLetak: \"penuh\")",
        doc: "Menghasilkan dokumen HTML5 lengkap. Gunakan `{ tataLetak: \"penuh\" }` untuk kanvas penuh tanpa header bawaan, `{ font: [\"Anton\", \"Inter\"] }` untuk Google Fonts, `{ tema: { ... } }` untuk CSS variables `:root`, `{ animasiHalus: benar }` untuk scroll-reveal & panggung gulir, serta `{ skrip: klien { ... } }` untuk logika browser NusaScript v4.0."
      },
      kartu: {
        kind: "Method",
        sig: "Tampilan.kartu(judul, isi, opsi?)",
        params: ["judul: Judul kartu", "isi: HTML isi kartu", "opsi?: Peta { kelas, id, gaya, data }"],
        insertText: "kartu(\"${1:Judul Kartu}\", ${2:isi})",
        isSnippet: true,
        detail: "Komponen panel kartu modern",
        doc: "Membuat elemen `<section class=\"nusa-card\">` dengan judul `<h3>` dan isi."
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
        doc: "Membuat `<section id=\"...\">` dengan dukungan `data-tema` dan `data-nusa-reveal` (`benar`, `\"skala\"`, `\"kiri\"`, `\"kanan\"`). Alias: `section`."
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
        params: ["jalurFile: Path file .svg relatif terhadap file .ns"],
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
        detail: "Komponen badge/pill `<span class=\"nusa-badge\">`",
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
        detail: "Kompilator CSS-in-Nusa bersarang (`&`, `@media`, camelCase -> kebab) (v3.2)",
        doc: "Mengompilasi peta objek NusaScript menjadi string CSS valid, mendukung nesting `&`, media query `@media`, serta konversi otomatis `fontSize` → `font-size`. Alias: `cssMap`."
      },
      gridVektor: {
        kind: "Method",
        sig: "Tampilan.gridVektor(id, opsi?)",
        params: ["id: ID elemen canvas", "opsi?: Peta { warna, kolom, tebal, kelas }"],
        insertText: "gridVektor(\"${1:grid-utama}\", { warna: \"${2:rgba(238,227,209,0.22)}\", kolom: ${3:14} })",
        isSnippet: true,
        detail: "Kanvas latar grid vektor interaktif bereaksi pada kursor (v3.3)",
        doc: "Merender `<canvas>` latar grid garis vektor tipis yang otomatis dianimasikan runtime NusaScript mengikuti pergerakan mouse. Alias: `vectorGrid`."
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
        doc: "Membuat deretan pita penuh-lebar bergaya editorial yang meluas mulus saat disorot/diklik (didukung langsung oleh runtime `data-nusa-hover-aktif`). Alias: `bandAccordion`."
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
        doc: "Mengubah peta NusaScript menjadi aturan variabel CSS (`:root{--aksen:#f85e34}`). Alias: `cssVars`."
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
        doc: "Membuat `<button>`. Mendukung `{ polos: benar }` untuk tombol tanpa kelas `nusa-button`, `{ raw: benar }` untuk isi HTML/ikon SVG, serta atribut `data`."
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
        doc: "Membuat `<form data-nusa-form>` yang mengumpulkan input sebagai JSON dan mengirim ke `url`. Setel `{ async: benar }` untuk pengiriman tanpa memuat ulang halaman dengan pesan status inline."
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
        doc: "Mengubah `daftar` NusaScript menjadi HTML `<ul>` dengan escape XSS otomatis."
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
      "```ns",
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
  Berkas: {
    detail: "Modul File I/O, JSON & Variabel Lingkungan",
    doc: [
      "**`Berkas`** — Modul bawaan untuk membaca/menulis file teks & JSON, mengelola direktori, dan membaca variabel lingkungan (`env`).",
      "",
      "```ns",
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
        doc: "Membaca file JSON dan mengonversinya menjadi peta (`objek`) atau `daftar` NusaScript."
      },
      tulisJSON: {
        kind: "Method",
        sig: "Berkas.tulisJSON(path, data)",
        params: ["path: Jalur file JSON", "data: Peta, daftar, atau nilai JSON"],
        insertText: "tulisJSON(\"${1:data.json}\", ${2:{ kunci: \"nilai\" }})",
        isSnippet: true,
        detail: "Simpan data NusaScript sebagai file JSON",
        doc: "Menyimpan struktur data NusaScript ke file JSON dengan indentasi rapi."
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
      }
    }
  },
  Permainan: {
    detail: "Modul Engine Game 2D Desktop (tkinter Canvas, v3)",
    doc: [
      "**`Permainan`** — Engine game 2D desktop bawaan (tkinter Canvas) lengkap dengan game loop 60 FPS, keyboard/mouse real-time, gambar bentuk/sprite, skor, deteksi tabrakan, dan mode uji *headless*.",
      "",
      "```ns",
      "buat g = Permainan.buat(\"Nusa Arcade\", 800, 600)",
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
        doc: "Membuat objek game 2D baru. Setel `{ modeUji: benar }` atau env `NUSASCRIPT_HEADLESS=1` untuk pengujian tanpa jendela GUI."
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
  }
};

// Alias modul (Server/Http -> Layanan, Web/UI -> Tampilan, DB/Database -> BasisData, File -> Berkas, Game/Kanvas -> Permainan)
const MODULE_ALIASES = {
  Server: "Layanan",
  Http: "Layanan",
  Web: "Tampilan",
  UI: "Tampilan",
  DB: "BasisData",
  Database: "BasisData",
  File: "Berkas",
  Game: "Permainan",
  Kanvas: "Permainan"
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
    aktifkanHotReload: { kind: "Method", sig: "app.aktifkanHotReload()", params: [], insertText: "aktifkanHotReload()", isSnippet: false, detail: "Aktifkan SSE Live-Reload browser (v3.1)", doc: "Mengaktifkan endpoint SSE `/___nusa_reload` dan menyuntikkan klien auto-refresh ke respons HTML (otomatis aktif saat menjalankan `python nusa.py dev`)." },
    picuReload: { kind: "Method", sig: "app.picuReload()", params: [], insertText: "picuReload()", isSnippet: false, detail: "Picu pembaruan layar browser via SSE Hot-Reload (v3.1)", doc: "Mengirim sinyal reload ke seluruh tab browser yang tersambung ke `/___nusa_reload`." },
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
    header: { kind: "Method", sig: "res.header(nama, nilai)", params: ["nama: Nama header HTTP", "nilai: Nilai header"], insertText: "header(\"${1:X-App}\", \"${2:NusaScript}\")", isSnippet: true, detail: "Tambahkan header HTTP (bisa dirantai)", doc: "Menambahkan/mengubah header respons HTTP dan mengembalikan `res`." },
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
    push: { kind: "Method", sig: "daftar.push(...elemen)", params: ["...elemen: Elemen yang ditambahkan"], insertText: "push(${1:elemen})", isSnippet: true, detail: "Tambahkan elemen ke akhir daftar", doc: "Menambahkan satu atau lebih elemen ke akhir daftar.\n\nNative C++20: **Ya**." },
    pop: { kind: "Method", sig: "daftar.pop(indeks?)", params: ["indeks?: Posisi (default: -1)"], insertText: "pop()", isSnippet: false, detail: "Hapus dan kembalikan elemen daftar", doc: "Mengambil dan menghapus elemen terakhir (atau pada indeks tertentu).\n\nNative C++20: **Ya**." },
    len: { kind: "Method", sig: "daftar.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah elemen daftar", doc: "Mengembalikan jumlah elemen (sama seperti `panjang(daftar)`).\n\nNative C++20: **Ya**." },
    contains: { kind: "Method", sig: "daftar.contains(item)", params: ["item: Nilai yang dicari"], insertText: "contains(${1:item})", isSnippet: true, detail: "Cek apakah item ada di daftar", doc: "Mengembalikan `benar` jika `item` terdapat di dalam daftar. Alias: `includes`.\n\nNative C++20: **Ya**." },
    index: { kind: "Method", sig: "daftar.index(item)", params: ["item: Nilai yang dicari"], insertText: "index(${1:item})", isSnippet: true, detail: "Cari indeks pertama item (-1 jika tidak ada)", doc: "Mengembalikan indeks pertama kemunculan `item`, atau `-1` jika tidak ditemukan.\n\nNative C++20: **Ya**." },
    join: { kind: "Method", sig: "daftar.join(pemisah?)", params: ["pemisah?: Pemisah teks (default: \", \")"], insertText: "join(\"${1:, }\")", isSnippet: true, detail: "Gabungkan elemen daftar menjadi teks", doc: "Menggabungkan semua elemen daftar menjadi string.\n\nNative C++20: **Ya**." }
  },
  StringInstance: {
    upper: { kind: "Method", sig: "teks.upper()", params: [], insertText: "upper()", isSnippet: false, detail: "Ubah menjadi HURUF BESAR", doc: "Mengembalikan salinan teks dalam huruf kapital.\n\nNative C++20: **Ya**." },
    lower: { kind: "Method", sig: "teks.lower()", params: [], insertText: "lower()", isSnippet: false, detail: "Ubah menjadi huruf kecil", doc: "Mengembalikan salinan teks dalam huruf kecil.\n\nNative C++20: **Ya**." },
    trim: { kind: "Method", sig: "teks.trim()", params: [], insertText: "trim()", isSnippet: false, detail: "Hapus spasi di awal & akhir", doc: "Menghapus spasi, tab, dan baris baru di ujung teks.\n\nNative C++20: **Ya**." },
    len: { kind: "Method", sig: "teks.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah karakter (codepoint UTF-8)", doc: "Mengembalikan panjang karakter teks.\n\nNative C++20: **Ya**." },
    split: { kind: "Method", sig: "teks.split(pemisah?)", params: ["pemisah?: String pemisah"], insertText: "split(\"${1:,}\")", isSnippet: true, detail: "Pecah teks menjadi daftar", doc: "Memecah string menjadi daftar bagian.\n\nNative C++20: **Ya**." },
    contains: { kind: "Method", sig: "teks.contains(subteks)", params: ["subteks: String yang dicari"], insertText: "contains(\"${1:kata}\")", isSnippet: true, detail: "Cek keberadaan subteks", doc: "Mengembalikan `benar` jika `subteks` ada di dalam string. Alias: `includes`.\n\nNative C++20: **Ya**." },
    replace: { kind: "Method", sig: "teks.replace(lama, baru)", params: ["lama: Teks target", "baru: Teks pengganti"], insertText: "replace(\"${1:lama}\", \"${2:baru}\")", isSnippet: true, detail: "Ganti semua kemunculan subteks", doc: "Mengganti semua kemunculan `lama` dengan `baru`.\n\nNative C++20: **Ya**." },
    startswith: { kind: "Method", sig: "teks.startswith(awalan)", params: ["awalan: Teks awalan"], insertText: "startswith(\"${1:awalan}\")", isSnippet: true, detail: "Cek apakah diawali teks tertentu", doc: "Mengembalikan `benar` jika string diawali `awalan`.\n\nNative C++20: **Ya**." },
    endswith: { kind: "Method", sig: "teks.endswith(akhiran)", params: ["akhiran: Teks akhiran"], insertText: "endswith(\"${1:akhiran}\")", isSnippet: true, detail: "Cek apakah diakhiri teks tertentu", doc: "Mengembalikan `benar` jika string diakhiri `akhiran`.\n\nNative C++20: **Ya**." }
  },
  MapInstance: {
    keys: { kind: "Method", sig: "peta.keys()", params: [], insertText: "keys()", isSnippet: false, detail: "Daftar kunci peta", doc: "Mengembalikan daftar semua kunci dalam objek map.\n\nNative C++20: **Ya**." },
    values: { kind: "Method", sig: "peta.values()", params: [], insertText: "values()", isSnippet: false, detail: "Daftar nilai peta", doc: "Mengembalikan daftar semua nilai dalam objek map.\n\nNative C++20: **Ya**." },
    get: { kind: "Method", sig: "peta.get(kunci, bawaan?)", params: ["kunci: Kunci yang dicari", "bawaan?: Nilai default jika tidak ada"], insertText: "get(\"${1:kunci}\", ${2:kosong})", isSnippet: true, detail: "Ambil nilai dengan nilai bawaan aman", doc: "Mengambil nilai untuk `kunci` tanpa error bila kunci tidak ditemukan.\n\nNative C++20: **Ya**." },
    len: { kind: "Method", sig: "peta.len()", params: [], insertText: "len()", isSnippet: false, detail: "Jumlah pasangan kunci-nilai", doc: "Mengembalikan jumlah kunci di dalam peta.\n\nNative C++20: **Ya**." },
    contains: { kind: "Method", sig: "peta.contains(kunci)", params: ["kunci: Kunci yang diperiksa"], insertText: "contains(\"${1:kunci}\")", isSnippet: true, detail: "Cek apakah kunci ada pada peta", doc: "Mengembalikan `benar` jika `kunci` ada di dalam peta. Alias: `includes`.\n\nNative C++20: **Ya**." }
  },
  SignalInstance: {
    ambil: { kind: "Method", sig: "sinyal.ambil()", params: [], insertText: "ambil()", isSnippet: false, detail: "Baca nilai sinyal saat ini & daftarkan pelacakan efek (v4.0)", doc: "Mengembalikan nilai terkini sinyal `status(...)`. Bila dipanggil di dalam `efek(...)`, otomatis mendaftarkan ketergantungan reaktif." },
    atur: { kind: "Method", sig: "sinyal.atur(nilaiBaru)", params: ["nilaiBaru: Nilai baru untuk sinyal"], insertText: "atur(${1:nilaiBaru})", isSnippet: true, detail: "Tetapkan nilai baru sinyal & picu efek (v4.0)", doc: "Mengubah nilai sinyal dan langsung memicu ulang seluruh `efek(...)` serta listener `.pantau(...)` bila nilainya berubah." },
    ubah: { kind: "Method", sig: "sinyal.ubah(tugas(lama) => baru)", params: ["fn: Fungsi transformasi menerima nilai lama dan mengembalikan nilai baru"], insertText: "ubah(tugas(n) => ${1:n + 1})", isSnippet: true, detail: "Ubah nilai sinyal berdasarkan nilai sebelumnya (v4.0)", doc: "Memperbarui nilai sinyal secara fungsional: `hitung.ubah(tugas(n) => n + 1)`." },
    pantau: { kind: "Method", sig: "sinyal.pantau(tugas() { ... })", params: ["fn: Callback yang dijalankan setiap kali sinyal berubah"], insertText: "pantau(tugas() {\n\t$0\n})", isSnippet: true, detail: "Langganan perubahan sinyal manual (mengembalikan fungsi berhenti)", doc: "Mendaftarkan fungsi pendengar pada sinyal dan mengembalikan fungsi *unsubscribe*." }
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
      /^(?:buat|tetap|let|var|variabel|const|konstanta)\s+([A-Za-z_][\w$]*)(?:\s*:\s*([A-Za-z_][\w$]*))?\s*(?:=\s*(.+))?$/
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
      } else if (/^status\s*\(/.test(rhs)) {
        types[varName] = "SignalInstance";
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

    // Komponen / Modul
    const structMatch = trimmed.match(/^(komponen|component|modul|module)\s+([A-Za-z_][\w$]*)/);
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

    // Fungsi / Tugas / Komponen Tampilan (v4.0)
    const fnMatch = trimmed.match(/^(tugas|tampilan|fn|fungsi|func|function)\s+([A-Za-z_][\w$]*)\s*\(([^)]*)\)/);
    if (fnMatch) {
      const name = fnMatch[2];
      const paramsRaw = fnMatch[3].trim();
      const sig = `${name}(${paramsRaw})`;
      const paramList = paramsRaw ? paramsRaw.split(",").map(p => p.trim()).filter(Boolean) : [];
      const entry = {
        name,
        kind: currentContainer ? "Method" : "Function",
        sig,
        params: paramList,
        detail: `${fnMatch[1]} ${sig} (baris ${idx + 1})`,
        doc: `**\`${fnMatch[1]} ${sig}\`** — Dideklarasikan pada baris ${idx + 1}.`
      };
      if (currentContainer) {
        containers[currentContainer].push(entry);
      } else if (!seen.has("fn:" + name)) {
        seen.add("fn:" + name);
        symbols.push(entry);
      }
    }

    // Variabel / Konstanta
    const varMatch = trimmed.match(
      /^(buat|tetap|let|var|variabel|const|konstanta)\s+([A-Za-z_][\w$]*)(?:\s*:\s*([A-Za-z_][\w$]*))?/
    );
    if (varMatch) {
      const kw = varMatch[1];
      const name = varMatch[2];
      const tAnn = varMatch[3];
      const isConst = kw === "tetap" || kw === "const" || kw === "konstanta";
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

    // Impor alias
    const impMatch = trimmed.match(/^(?:impor|import)\s+["']([^"']+)["'](?:\s+(?:sebagai|as)\s+([A-Za-z_][\w$]*))?/);
    if (impMatch) {
      const filePath = impMatch[1];
      const alias = impMatch[2] || filePath.replace(/^.*[\\/]/, "").replace(/\.ns$/i, "");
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

  // 1. Konteks anotasi tipe setelah ':' pada deklarasi buat/tetap/tugas
  if (/(?:buat|tetap|let|var|variabel|const|konstanta)\s+[A-Za-z_][\w$]*\s*:\s*[A-Za-z_]*$/.test(linePrefix)) {
    const primaryTypes = new Set(["teks", "angka", "bulat", "pecahan", "logika", "daftar", "objek", "semua"]);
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

  // Cek apakah didahului receiver.member (mis. Layanan.buat, app.dapatkan, g.gambarKotak)
  const before = lineText.slice(0, start);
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
  // Anotasi tipe (jika berada setelah ':')
  if (/:\s*$/.test(before) && TYPES[word.toLowerCase()]) {
    const t = TYPES[word.toLowerCase()];
    return { title: word, markdown: t.doc };
  }
  // Simbol lokal dalam dokumen
  const { symbols } = extractDocumentSymbols(documentText);
  const local = symbols.find(s => s.name === word);
  if (local) {
    return { title: local.name, markdown: local.doc };
  }
  return null;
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

module.exports = {
  KEYWORDS_ID,
  KEYWORDS_ALIAS,
  TYPES,
  BUILTINS,
  CONSTANTS,
  MODULES,
  MODULE_ALIASES,
  INSTANCE_MEMBERS,
  inferVariableTypes,
  extractDocumentSymbols,
  getCompletions,
  getHover,
  getSignatureHelp
};

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/mohede-logo-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="images/mohede-logo.png" />
    <img src="images/mohede-logo.png" alt="Mohede | Spiral" width="320" />
  </picture>
</p>

# Mohede for VS Code — Tulis Kode Seperti Bertutur (`.mhd`)

### Mohede 3.4.0

Jalankan *python mohede.py mandiri --uji* di direktori sumber untuk membandingkan dua generasi kompiler ES2022. Target ini memerlukan Node.js dan mendukung subset bahasa aplikasi. Dengan Node.js saja, jalankan *node peralatan/mandiri.cjs --benih --uji*. Ketik *ujiMandiri* untuk melihat perintah build. Gunakan *alurRencana* untuk menambahkan impor pustaka Alur dan contoh penjadwalan pekerjaan, lalu sesuaikan jalur relatifnya. Pelengkapan tersedia untuk *Alur.rencana*, *Alur.terdampak*, *Alur.jalurKritis*, *sifat*, *terapkan* dan *kumpulMemori*. Ketik *tabelCSV* untuk membaca data berjudul dengan *Tabel.bacaCSV* dan gunakan *Tabel.tulisCSV* untuk ekspor.

Ketik `akalLatih`, `akalBahasa` atau `akalAgen` untuk memulai eksperimen AI. Ketik `Akal.` atau `AI.` untuk membuka pelengkapan metode. Buat proyek dengan `python mohede.py init asisten --template ai` dari folder sumber Mohede 3.4.0. Fitur pelatihan dan agen memakai interpreter Python 3.10+ tanpa paket tambahan.

> **Mengapa Mohede?**
> Terinspirasi dari **Bahasa Nias (*Tanö Niha*)**, kata ***"mohede"*** berarti **berbicara / bertutur / bersuara**. Bahasa pemrograman **Mohede** (`.mhd`) dirancang agar menulis logika program, server API, tampilan web interaktif, hingga game 2D terasa sealami bertutur dalam Bahasa Indonesia — ringan dipelajari, kuat untuk produksi, dan dapat dikompilasi ke binary native `.exe` (C++23).

Dukungan resmi bahasa **Mohede** (`.mhd`) untuk Visual Studio Code **v3.4.0** — **Dual-Profile: `profil aplikasi` (Fullstack) + `profil inti` (Fondasi Sistem Operasi Bare-Metal Freestanding)**.

Ketik `gim3d` untuk menyisipkan contoh 3D. Di dalam blok `klien`, ketik `buat dunia = Pentas3D.buka()` lalu `dunia.` untuk melihat kamera, bentuk, masukan, model OBJ dan fisika. Bangun HTML mandiri dengan `python mohede.py build examples/27_pentas.mhd --format gim3d`, atau gunakan `--format apk` dengan JDK dan SDK Android.

- **Baru di v3.0.0 — Fondasi Sistem Operasi (`profil inti`) + Pengerasan Mesin Inti:**
  - **Kompilator Bare-Metal Freestanding Nyata (`mohede build <file.mhd> --profil inti`)**: mengompilasi `.mhd` langsung ke objek `.o` murni (**0 simbol tak terpecahkan `nm -u`**, **0 instruksi SSE/XMM**, **0 red-zone**, **0 libc/STL/exception/RTTI**), pustaka statis `.a`, biner datar `.bin` via skrip linker `.ld`, maupun executable FFI C ABI!
  - **Sistem Tipe & Konstruksi OS 100% Bahasa Indonesia**: tipe lebar tetap (`u8`..`u64`, `i8`..`i64`, `usize`, `isize`, `f32`, `f64`, `tak_kembali`, `Hasil<T, E>`, `Opsi<T>`/`T?`), `struktur` (termasuk bitfield `hadir: u64 : 1`), `gabungan`, `enum` / *tagged union*, pointer `*T` / `*tetap T` / `*volatil T`, array `[T; N]`, slice `&[T]`, `bahaya { ... }`, `tunda { ... }` (LIFO), `rakitan { ... }`, `eksternal "C"` / `ekspor`, `statis [tetap]`, `pindah`, serta atribut `@tataletak(c)`, `@padat`, `@sejajar(N)`, `@masuk`, `@panik`, `@bagian`, `@milik`, `@konvensi`, `@interupsi`, `@tanpa_prolog`, `@jika`.
  - **Analisis Statis Sistem Ketat (`E001`–`E012`) & Typed IR di LSP**: `mohede lsp` otomatis mendeteksi dokumen `profil inti` dan menampilkan diagnostik `E001`–`E012` secara real-time (isolasi `bahaya`, *definite initialization*, *use-after-move* `@milik`/`pindah`, pencegahan kebocoran stack `&lokal`, kelengkapan `cocokkan`, `pastikan_kompilasi`), dilengkapi completion & hover untuk seluruh tipe sistem, atribut `@`, dan intrinsik freestanding (`ukuran`, `sejajar`, `geser`, `baca_volatil`, `tulis_volatil`, `atomik_*`, `salin_memori`, `port_baca_u8`, `cpu_henti`, dll.).
  - **Pengerasan `profil aplikasi` & CLI Baru**: literal `0x`/`0b`/`0o` + akhiran tipe, operator bitwise & wrapping (`+%`, `-%`, `*%`), perbaikan kebocoran arena transpiler, hash map O(1) di CLI native, guard rekursi deterministik (`DepthGuard`), subperintah `mohede bersih` (native C++), dan `mohede bench --sistem` (Mohede `profil inti` vs C `gcc -O3` vs C++ `g++ -O3` vs Rust `rustc -O`).
  - **9 Snippet Sistem Baru**: `struktur`, `enum`, `bahaya`, `tunda`, `rakitan`, `eksternal`, `masukkernel`, `kunciputar`, dan `alokatordorong`.
- **v2.6.0** — Mempercepat fungsi bulat murni dengan LTO. Ketik `lamanMandiri` untuk mencoba HTML native. Lumbung mendukung berkas hingga 2 GiB.

Ketik `transaksi`, `intiKernel`, `aplikasiMandiri`, `layananLokal` atau `dunia3d` untuk mencoba fitur 2.5. Lumbung menerima daftar operasi atomik dan pencarian awalan. Compiler mandiri mendukung dokumen HTML, klasifikasi teks lokal, dialog Windows, tugas asinkron terisolasi dan adegan bola OpenGL. Ketik `fisika3d` untuk menghitung posisi dan kecepatan setelah tumbukan dengan `Dunia3D.simulasikan`. `Layanan.sajikan` melayani GET dan HEAD di 127.0.0.1. Di Windows, gunakan `Jendela.buat` untuk formulir dan `Akal.tanyaAI` untuk respons terstruktur melalui HTTP lokal atau HTTPS. `mohede kernel` memerlukan NASM dan menghasilkan disket virtual i386.

- **Baru di v2.4.0** — Ketik `lumbung` untuk menyimpan teks tanpa SQLite dan `intiBIOS` untuk membuat contoh sektor boot. Perintah `mohede inti file.mhd -o demo.img` menggunakan CLI mandiri. CLI mandiri juga mendukung `komponen`, `modul` dan deklarasi konstan sederhana di blok `kompilasi` tingkat atas. Uji kinerja lintas bahasa tersedia melalui `python mohede.py bench --lintas`.
- **Baru di v2.3.0** — Ketik `cadangan` untuk menyisipkan `nilai jikaKosong 0`. Alias `nilai ?? 0` juga tersedia. Hanya `kosong` yang memicu cadangan. Nilai nol dan `salah` tetap dipakai.
- **Baru di v2.2.0 — Gaya Kertas Ramah Anak (Bebas `;` & `{}` Opsional) + 37 Tambalan Bug Stabilitas:**
  - **Tulis kode seperti menulis di kertas**: blok `maka ... selesai` (dan 1 baris `jika hujan maka tulis "Bawa payung"`), cetak tanpa kurung (`tulis "Halo", nama`, `ucapkan`, `bilang`), variabel kalimat (`nama adalah "Nia"`, `simpan skor = 0`, `ubah skor jadi 10`, `tambah skor dengan 5`, `tanya nama "Siapa namamu?"`), perulangan rentang inklusif (`hitung i dari 1 sampai 5 [langkah 2]`), perbandingan alami (`sama dengan`, `tidak sama dengan`, `lebih besar dari`, `lebih kecil dari`, `lebih besar atau sama dengan`), tugas tanpa `()` & `jalankan sapa` — **100% kompatibel `{ ... }`, lulus `check --ketat`, dan dikompilasi ke Native C++23 `.exe`**.
  - **Audit & Tambalan 37 Bug Menyeluruh**: perbaikan CLI (`mohede.py`, `mohede.cmd`, `mohede rapikan`/`fmt`, REPL), parser (`cocokkan` guard/map literal, interpolasi F2 rename, shorthand multi-baris), interpreter (`impor`/`gunakan` alias cache, kelas field, OR-pattern bind, `tampilan`+`cocokkan`), typechecker (`warisi` multi-level lintas file, exhaustiveness `logika`/bind, `[0]*5`), transpiler C++23 (self-init shadowing UB, unboxed param/modulo/fall-off, `jamin` param mutasi, `JSON.teks(1.0)`, `s++`, spread ketat, re-export modul), transpiler JS (`cocokkan`), LSP, dan diagnostik VS Code.
- **v2.1.0 — Pemeriksa Tipe Statis Gradual, Spesialisasi Unboxed C++23, Pattern Matching & Native OOP/Multi-File:**
  - **Pemeriksa tipe statis gradual** (`mohede check --ketat` + diagnostik tipe real-time di `mohede lsp`): mendeteksi salah tipe variabel/parameter/return, mutasi `tetap`, arity, operator ilegal, field `kelas` (`ini.<field>` + pewarisan `warisi`), `tunggu` task async, impor tak ditemukan, serta kelengkapan `cocokkan` — tanpa mengganggu kode dinamis lama.
  - **Spesialisasi Native C++23 Unboxed (`int64_t`/`double`/`bool`)**: fungsi bertipe (`: bulat`, `: pecahan`, `: logika`) dan variabel lokal loop murni dikompilasi ke primitif register CPU murni tanpa pembungkus `Nilai` — dibuktikan pada benchmark non-collapsible LCG & rekursif `fib` di `mohede bench`.
  - **Pattern Matching (`cocokkan`)**: ekspresi & pernyataan lengkap dengan literal, alternatif OR (`|`), rentang inklusif (`a..b`), ikatan variabel + guard (`pola x jika ...`), blok arm, dan `lainnya`/`pola _` — paritas penuh interpreter & native C++23.
  - **Cakupan Native `.exe` Diperluas**: multi-file `impor`/`gunakan` bundler (deteksi sirkular + deduplikasi berlian), OOP penuh `kelas`/`warisi`/`ini`/`induk`/`adalah`, serta `JSON.urai`/`JSON.teks` & `Kripto.sha256` (RFC 6234) murni di C++23!
- **Jauh Lebih Cepat dari Python 3 (Bebas GIL):** kompilasi native **`.exe` C++23 (`-O3 -march=native -flto`)** lengkap dengan **`paralelPeta`** multi-core sejati (`std::thread`), `Waktu`, `Berkas`, `JSON`, `Kripto.sha256`, `Spread`, dan method fungsional daftar.
- **OOP Modern Tanpa Boilerplate `self`:** `kelas`, `warisi`, `ini`, `induk`, `adalah` (interpreter & native C++23).
- **10 Modul Bawaan Zero `pip install`:** `Layanan`, `Tampilan`, `BasisData`, `Berkas`, `Permainan`, plus **`KlienHTTP`**, **`Waktu`**, **`Kripto`** (PBKDF2/SHA-256/HMAC/UUID/Base64), **`Regex`**, dan **`JSON`**.
- **Komponen UI Deklaratif (`tampilan`)** & **Blok Reaktif Browser (`klien { ... }` → ES2022 JS)** — bangun web interaktif modern dengan **0 baris JavaScript mentah**.
- **CLI All-in-One:** `run`, `dev` (SSE Hot-Reload), `build` (`.exe` native), `bench`, **`init`** (dengan `mohede.toml`), **`paket`** (dependensi lokal `gunakan`), **`rekam`/`putar`** (time-travel trace `.mhdtrace`), **`fmt`**, dan **`uji`**.
- **Future-Gen v2.0:** kontrak `syarat`/`jamin`, kapabilitas `izin(...)`, konkurensi terstruktur `jalankan latar` + `saluran`, variabel `reaktif`/`kekal`, AI kelas satu `Akal.tanyaAI` (skema tervalidasi + fallback offline), GUI `Jendela`, dan metaprogramming `kompilasi { ... }`.
- **Baru di v2.0.1:** `asinkron`/`tunggu` (dengan `KlienHTTP.*Asinkron`, `Waktu.tidurAsinkron`, `Berkas.*Asinkron`), manajer paket `tambah`/`lepas` (`paket_mohede/` + `mohede.lock` SHA-256), build Windows via direktori lokal `.mohede_build/`, dan **LSP server nyata** (`mohede lsp`) yang dihubungkan `extension.js` — completion anggota setelah titik, definisi lintas file, hover kontrak, **rename F2**, signature help, dan code actions (dengan fallback lokal bila server tidak ditemukan).
- **Real-Time Diagnostics (sintaks + variabel belum dideklarasikan), Go-to-Definition (F12), Rename (F2), Hover tipe/kontrak, Code Actions perbaikan cepat, IntelliSense, Signature Help & 48+ Snippets** + Logo & Ikon File `.mhd` **Mohede | Spiral** (*Obsidian Plum `#201A26`, Coral `#FF795B`, Cream `#FBF1E8`*).

---

## Sekilas Sintaks Mohede (`.mhd`)

### 1. Dasar Bahasa yang Mengalir Seperti Kalimat
```mohede
buat nama: teks = "Ama Nias"
tetap TAHUN: angka = 2026
buat aktif: logika = benar

tugas sapa(orang, salam = "Ya'ahowu") {
    kembalikan "${salam}, ${orang}!"
}

ulangi 3 kali {
    cetak(sapa(nama))
}

buat kota: daftar = ["Gunungsitoli", "Teluk Dalam", "Jakarta"]
untuk setiap k dari kota {
    cetak("Kota: ${k}")
}
```

### 2. Komponen UI Deklaratif (`tampilan`) & Blok Reaktif Browser (`klien { ... }`)
Bangun halaman web penuh interaksi dan state reaktif **100% di dalam satu file `.mhd`**:

```mohede
tampilan KartuKarya(judul, kategori, foto) {
    Tampilan.wadah(
        Tampilan.gambar(foto, judul, { kelas: "kartu-img" }) +
        Tampilan.lencana(kategori) +
        Tampilan.elemen("h3", judul, { kelas: "kartu-judul" }),
        { kelas: "kartu-karya" }
    )
}

buat gaya = r"""
.kartu-karya { background: #18141a; border: 1px solid rgba(245,179,53,.28); padding: 1.5rem; }
"""

buat skrip = klien {
    buat hitung = status(0)
    buat label = pilih("#angka")

    efek(tugas() {
        jika label {
            label.textContent = "Klik: " + teks(hitung.ambil())
        }
    })

    dengar("#tombol-tambah", "click", tugas() {
        hitung.ubah(tugas(n) => n + 1)
    })

    ambilJSON("/api/kesehatan", tugas(data) {
        cetak("Status:", data.mesin)
    })
}

buat app = Layanan.buat("Studio Mohede")
app.statis("assets", "/assets")
app.dapatkan("/", tugas(req, res) {
    buat isi = KartuKarya("Omo Hada", "Budaya", "/assets/omo-hada.jpg")
    res.html(Tampilan.halaman("Mohede Studio", isi, {
        tataLetak: "penuh",
        font: ["Anton", "Inter:wght@400;600"],
        animasiHalus: benar,
        gaya: gaya,
        skrip: skrip
    }))
})
app.jalankan(8000)
```

### 3. Sintaks Modern & Komponen Web Studio
- **Raw & Multi-Line String**: `"""..."""`, `'''...'''`, `r"..."`, `r"""..."""` (bebas escape backslash & `${...}` untuk CSS/SVG/regex).
- **Ternary & Spread**: `buat tema = aktif ? "gelap" : "terang"`, `[...lama, baru]`, `{ ...dasar, warna: "#f59e0b" }`.
- **Motion & CSS-in-Mohede (`Tampilan`)**:
  - `Tampilan.panggungGulir(id, isi, { tinggi: "260vh" })` — panggung scroll *sticky* dengan CSS variable `--p` (`0..1`) otomatis.
  - `Tampilan.fluid(2.2, 7.5)` — tipografi responsif `clamp(...)`.
  - `Tampilan.gayaPeta({ ".kartu": { background: "#111", "&:hover": { transform: "scale(1.02)" } } })` — CSS-in-Mohede bersarang (`&`, `@media`, camelCase → kebab-case).
  - `Tampilan.gridVektor`, `Tampilan.kursorKustom`, `Tampilan.akordeonPita`, `Tampilan.potongOrganik`, `Tampilan.video`, `Tampilan.svgInline`, `Tampilan.modal`, `Tampilan.marquee`.

---

## Fitur Ekstensi VS Code Mohede

### 1. IntelliSense, Hover Documentation & Signature Help
- **Auto-Complete Kata Kunci Bahasa Indonesia**: `buat`, `tetap`, `tugas`, `tampilan`, `klien`, `jika`, `selain jika`, `selainnya`, `selama`, `ulangi ... kali`, `untuk setiap ... dari`, `coba`, `tangkap`, `kembalikan`, `komponen`, `modul`, `impor`, `sebagai`.
- **Lanjutan Frasa Cerdas**: ketik `untuk ` → `setiap item dari koleksi { ... }`; `selain ` → `jika ...`; `ulangi 5 ` → `kali { ... }`.
- **Auto-Complete Anotasi Tipe (`:`)**: `teks`, `angka`, `bulat`, `pecahan`, `logika`, `daftar`, `objek`, `semua`.
- **Auto-Complete Modul & Inferensi Instance (`.`)**:
  - Modul global: `Layanan.`, `Tampilan.` (30+ builder web & motion), `BasisData.`, `Berkas.`, `Permainan.`.
  - Inferensi instance otomatis: `app.` (`aktifkanHotReload`, `picuReload`, `statis`, routing REST), `req.`, `res.`, `db.`, `g.`, **`sinyal.`** (`buat s = status(0)` → `.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `daftar.`, `teks.` (termasuk raw string `r"..."`), `peta.`, serta anggota `komponen`/`modul` lokal.
  - Pengindeksan simbol lokal otomatis untuk `buat`, `tetap`, `tugas`, `tampilan`, `komponen`, `modul`, dan alias `impor`.
- **Hover Documentation & Signature Help**: arahkan kursor ke simbol mana pun atau ketik `(` / `,` untuk melihat dokumentasi lengkap Bahasa Indonesia, contoh kode, parameter aktif, dan status dukungan native C++23.

### 2. Syntax Highlighting TextMate & 37+ Snippets
- **TextMate Grammar (`source.mohede`)**: pewarnaan presisi untuk raw/multi-line string, interpolasi `${...}`, deklarasi `tampilan`, blok `klien`, helper reaktif (`status`, `efek`, `pilih`, `pilihSemua`, `dengar`, `ambilJSON`, `waktuZona`), operator `...` & `?`, tipe, modul, dan komentar `//`, `#`, `/* ... */`.
- **Snippets Siap Pakai** (ketik prefix lalu `Tab`):
  - **Web Modern & Reaktif**: `tampilan` / `komptampilan`, `klien` / `reaktif`, `halamanpenuh` / `webmodern`, `panggunggulir`, `akordeonpita`, `gridvektor`, `gayapeta`, `video`, `rawstr` / `multibaris`, `ternary`, `devmode`.
  - **Inti, Backend, SQLite & Game 2D**: `buat`, `tetap`, `tugas`, `jika`, `selainjika`, `jikaselainnya`, `ulangi`, `untuksetiap`, `selama`, `coba`, `komponen`, `modul`, `impor`, `layanan`, `fullstack`, `routeget`, `routepost`, `ruteubah`, `rutehapus`, `halamanweb`, `formaksi`, `basisdata`, `berkas`, `permainan`, `gambar`, `tabrakan`, `buildnative`.

---

## Perintah CLI & Modul Bawaan Mohede

### Perintah Super Singkat `jalan.kode` (100% Mandiri C++23 Tanpa Python)
```powershell
# Bangun binary mandiri bin\mohede.exe (sekali saja):
powershell -ExecutionPolicy Bypass -File native_cli\build_cli.ps1

# Jalankan dari terminal PowerShell maupun CMD:
jalan.kode                                 # otomatis jalankan mohede.toml / utama.mhd / 1 file .mhd / REPL
jalan.kode examples\09_gaya_kertas_anak.mhd
jalan.kode periksa utama.mhd --ketat       # cek tipe ketat mandiri (--tanpa-python)
jalan.kode rapikan .                       # rapikan 4 spasi secara atomik
jalan.kode build utama.mhd -o app.exe      # bangun .exe mandiri bebas Python & DLL
jalan.kode build utama.mhd --profil inti --format objek -o kernel.o   # kompilator bare-metal freestanding
jalan.kode check utama.mhd --profil inti --dump-ir --laporan-stack    # analisis statis E001-E012 & IR
jalan.kode bersih                          # bersihkan cache .mohede_build/ (100% native C++)
jalan.kode versi                           # Mohede 3.4.0 (Native Standalone C++23)
```

### Perintah CLI (`mohede.py` / `mohede.bat`)
```powershell
python mohede.py init proyekku --template web              # buat proyek baru (cli/web/api/game)
python mohede.py dev index.mhd                             # server dev + SSE Live-Reload
python mohede.py run examples\01_dasar.mhd                 # native C++23 -O3, fallback interpreter otomatis
python mohede.py build examples\05_benchmark_kecepatan.mhd # kompilasi -> .exe native mandiri
python mohede.py fmt utama.mhd                             # format otomatis 4 spasi (seperti gofmt)
python mohede.py uji                                       # jalankan semua pengujian uji_*.mhd
python mohede.py check index.mhd                           # validasi lexer & parser
python mohede.py bench                                     # benchmark Mohede Native & Multi-Core vs Python 3
python mohede.py repl                                      # REPL interaktif
```

### Modul Bawaan Global (Tanpa Instalasi Paket Eksternal)

| Modul | Alias | Kegunaan | Contoh API Utama |
|---|---|---|---|
| **`Layanan`** | `Server`, `Http` | HTTP Server, REST API, Streaming HTTP 206, ETag/Gzip & Hot-Reload | `Layanan.buat`, `app.dapatkan`, `app.tambah`, `app.ubah`, `app.hapus`, `app.statis`, `app.aktifkanHotReload`, `res.json`, `res.html`, `app.jalankan` |
| **`Tampilan`** | `Web`, `UI` | HTML5 Fullstack, Motion, CSS-in-Mohede & Template | `Tampilan.halaman`, `Tampilan.bagian`, `Tampilan.wadah`, `Tampilan.elemen`, `Tampilan.grid`, `Tampilan.baris`, `Tampilan.video`, `Tampilan.svgInline`, `Tampilan.panggungGulir`, `Tampilan.fluid`, `Tampilan.gayaPeta`, `Tampilan.gridVektor`, `Tampilan.kursorKustom`, `Tampilan.akordeonPita`, `Tampilan.potongOrganik`, `Tampilan.modal`, `Tampilan.marquee`, `Tampilan.formAksi`, `Tampilan.template` |
| **`KlienHTTP`** | `Ambil`, `Fetch` | Klien HTTP bawaan (pengganti `requests`) | `KlienHTTP.dapatkan`, `KlienHTTP.kirim`, `KlienHTTP.ubah`, `KlienHTTP.hapus`, `KlienHTTP.minta` |
| **`Waktu`** | `Time` | Timer presisi, format tanggal, tidur & benchmark (Native C++23) | `Waktu.sekarang`, `Waktu.ms`, `Waktu.format`, `Waktu.iso`, `Waktu.tidur`, `Waktu.ukur` |
| **`Kripto`** | `Crypto` | SHA-256/512, HMAC, PBKDF2 sandi aman, UUID & Base64 | `Kripto.sha256`, `Kripto.hmacSha256`, `Kripto.uuid`, `Kripto.tokenAcak`, `Kripto.base64Enkode`, `Kripto.sandiHash`, `Kripto.sandiVerifikasi` |
| **`Regex`** | `Pola` | Ekspresi reguler (padukan dengan `r"..."`) | `Regex.cocok`, `Regex.cari`, `Regex.cariSemua`, `Regex.ganti`, `Regex.pecah` |
| **`JSON`** | — | Parsing & serialisasi JSON | `JSON.urai`, `JSON.teks` |
| **`BasisData`** | `DB`, `Database` | Database SQLite (query `?` aman SQLi) | `BasisData.buka`, `db.eksekusi`, `db.query`, `db.satu`, `db.mulaiTransaksi`, `db.commit`, `db.tutup` |
| **`Berkas`** | `File` | File I/O, JSON & variabel lingkungan (Native C++23 untuk teks/env) | `Berkas.bacaTeks`, `Berkas.tulisTeks`, `Berkas.bacaJSON`, `Berkas.tulisJSON`, `Berkas.env` |
| **`Permainan`** | `Game`, `Kanvas` | Engine Game 2D Desktop (tkinter Canvas) | `Permainan.buat`, `g.saatUpdate`, `g.saatGambar`, `g.gambarKotak`, `g.gambarLingkaran`, `g.gambarTeks`, `g.tombolDitekan`, `g.cekTabrakan`, `g.jalankan` |

---

## Ikon & Identitas Visual (**Mohede | Spiral**)

Logo resmi **Mohede | Spiral** menggunakan bentuk pita spiral dinamis yang melambangkan alur tutur yang mengalir luwes dan berkesinambungan — memadukan palet **Obsidian Plum (`#201A26`)**, **Vibrant Coral (`#FF795B`)**, dan **Warm Cream (`#FBF1E8`)** untuk keterbacaan tajam di tema gelap maupun terang.

| File | Pemakaian |
|---|---|
| `images/mohede-icon.png` (256×256) | Logo ekstensi resmi di VS Code Marketplace & panel Extensions |
| `images/mohede-icon.svg` | Master vektor logo lencana Mohede Spiral |
| `images/mohede-file-dark.svg` | Ikon file `.mhd` tema gelap (`#FF795B` Coral Spiral) |
| `images/mohede-file-light.svg` | Ikon file `.mhd` tema terang (`#201A26` Obsidian Spiral) |
| `images/mohede-logo.svg` / `images/mohede-logo.png` | Wordmark lengkap Mohede Spiral (tema terang) |
| `images/mohede-logo-dark.svg` / `images/mohede-logo-dark.png` | Wordmark lengkap Mohede Spiral (tema gelap) |

---

## Instalasi Lokal & Publish ke VS Code Marketplace

### Memasang paket `.vsix` ke VS Code lokal
```powershell
code --install-extension mohede-3.4.0.vsix --force
code --list-extensions --show-versions
```
Jika jendela VS Code sudah terbuka, jalankan **Developer: Reload Window** agar ikon `.mhd`, Grammar, IntelliSense, dan Snippets **Mohede** langsung aktif.

### Mengemas ulang `.vsix` dari sumber
```powershell
cd vscode-mohede
npx --yes @vscode/vsce package
# -> menghasilkan mohede-3.4.0.vsix
```

### Publish ke VS Code Marketplace / OpenVSX
1. Buat publisher **`mohede`** di [Visual Studio Marketplace Management Portal](https://marketplace.visualstudio.com/manage) (atau pakai publisher Anda lalu sesuaikan kolom `"publisher"` di `package.json`).
2. Publish via CLI:
   ```powershell
   npx --yes @vscode/vsce login mohede
   npx --yes @vscode/vsce publish
   ```
   Atau unggah langsung file **`mohede-3.4.0.vsix`** lewat tombol **`+ New extension`** di Marketplace Portal.

---

Bahasa & runtime: **Mohede v3.0.0** (*Terinspirasi dari Bahasa Nias — Tulis Kode Seperti Bertutur, Dual-Profile Aplikasi Fullstack & Fondasi Sistem Operasi Bare-Metal Freestanding*).
Ekstensi ini berlisensi MIT (lihat `LICENSE`).

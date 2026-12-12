# NusaScript for VS Code — Fullstack Web Reaktif, UI Deklaratif & Native C++20

Dukungan resmi bahasa **NusaScript** (`.ns`) untuk Visual Studio Code **v4.0.0**: sintaks **100% Bahasa Indonesia**, komponen UI deklaratif **`tampilan`**, blok skrip browser reaktif **`klien { ... }`** yang dikompilasi ke **ES2022 JavaScript** (0 baris JS mentah), **IntelliSense (auto-complete)**, **Hover Documentation**, **Signature Help**, syntax highlighting TextMate, snippets v4.0 lengkap, ikon file `.ns` resmi, mode dev **Hot-Reload (`nusa.py dev`)**, serta compiler native **`.exe` C++20 (`nusa.py build`)**.

Bangun CLI cepat native `.exe`, backend HTTP API + streaming video HTTP 206, database SQLite, situs editorial interaktif kelas studio, dan game 2D desktop — **100% dari file `.ns`** tanpa dependensi eksternal.

---

## Yang Baru di v4.0.0

### 1. Komponen UI Deklaratif (`tampilan`)
Tulis komponen HTML reusable secara bersih tanpa merangkai operator `+` berulang atau `kembalikan` manual — setiap ekspresi string di dalam blok `tampilan` otomatis digabungkan:

```ns
tampilan KartuKarya(judul, kategori, gambarUrl) {
    Tampilan.wadah(
        Tampilan.gambar(gambarUrl, judul, { kelas: "kartu-img" }) +
        Tampilan.lencana(kategori) +
        Tampilan.elemen("h3", judul, { kelas: "kartu-judul" }),
        { kelas: "kartu-karya" }
    )
}
```

### 2. Blok Reaktif Browser (`klien { ... }` → ES2022 JS)
Tulis interaksi frontend, state reaktif, animasi scroll, dan `fetch` API **100% dalam Bahasa Indonesia** tanpa menulis JavaScript mentah. NusaScript v4.0 mentranspilasi blok `klien { ... }` ke IIFE ES2022 terisolasi lengkap dengan micro-runtime sinyal (`status`, `efek`, `pilih`, `pilihSemua`, `dengar`, `ambilJSON`, `waktuZona`):

```ns
buat skripHalaman = klien {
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
        cetak("Status API:", data.mesin)
    })
}

res.html(Tampilan.halaman("Aplikasi Reaktif", isi, {
    tataLetak: "penuh",
    skrip: skripHalaman
}))
```

### 3. Sintaks Modern v3.1 – v4.0
- **String Multi-Baris & Raw String**: `"""..."""`, `'''...'''`, `r"..."`, `r"""..."""` (bebas escape backslash dan `${...}` — sangat nyaman untuk blok CSS, SVG, dan regex).
- **Operator Ternary**: `buat tema = aktif ? "gelap" : "terang"` (didukung di interpreter, native C++20, dan `klien { ... }`).
- **Operator Spread (`...`)**: gabungkan daftar `[...lama, itemBaru]` maupun objek peta `{ ...dasar, warna: "#f85e34" }`.

### 4. Komponen Web Studio, Motion & CSS-in-Nusa (`Tampilan`)
- **Mode Kanvas Penuh**: `Tampilan.halaman(judul, isi, { tataLetak: "penuh", font: ["Anton", "Inter:wght@400;600"], tema: { aksen: "#f85e34" }, animasiHalus: benar, gulirHalus: benar })`.
- **Komponen Semantik & Media**: `elemen`, `bagian`, `wadah`, `grid`, `baris`, `navigasi`, `tautan`, `gambar`, `video`, `svgInline`, `lencana`, `modal`, `marquee`, `kanvas`, `variabelCSS`, `fontGoogle`, `skripKustom`.
- **Motion & Editorial Primitives**:
  - `Tampilan.panggungGulir(id, isi, { tinggi: "260vh" })` — panggung scroll *sticky* dengan CSS variable `--p` (`0..1`) otomatis.
  - `Tampilan.fluid(2.2, 7.5)` — tipografi responsif `clamp(...)`.
  - `Tampilan.gayaPeta({ ".kartu": { background: "#111", "&:hover": { transform: "scale(1.02)" } } })` — CSS-in-Nusa bersarang (`&`, `@media`, camelCase → kebab-case).
  - `Tampilan.gridVektor`, `Tampilan.kursorKustom`, `Tampilan.akordeonPita`, dan `Tampilan.potongOrganik`.
- **Form Asinkron Tanpa Reload**: `Tampilan.formAksi("/api/kontak", isi, { async: benar })` + opsi `petunjuk`, `wajib`, `baris`, `raw`, dan `polos`.

### 5. Server HTTP Produksi & Mode Dev Hot-Reload (`Layanan` + `nusa.py dev`)
- **`python nusa.py dev index.ns`** — pantau perubahan file `.ns` & aset lalu segarkan browser otomatis melalui SSE (`/___nusa_reload`, `app.aktifkanHotReload()`, `app.picuReload()`).
- **`app.statis("assets", "/assets")`** — kini mendukung **HTTP 206 Partial Content** (`Range`/`Accept-Ranges` untuk streaming & scrubbing video), **`ETag` / `304 Not Modified`**, `Cache-Control`, kompresi **Gzip otomatis**, serta MIME `.webp`, `.woff2`, `.mp4`, `.webm`.

---

## Fitur Utama Ekstensi VS Code v4.0.0

### 1. IntelliSense, Hover Documentation & Signature Help
- **Auto-Complete Kata Kunci Bahasa Indonesia**: `buat`, `tetap`, `tugas`, `tampilan`, `klien`, `jika`, `selain jika`, `selainnya`, `selama`, `ulangi ... kali`, `untuk setiap ... dari`, `coba`, `tangkap`, `kembalikan`, `komponen`, `modul`, `impor`, `sebagai`.
- **Lanjutan Frasa Cerdas**: mengetik `untuk ` → `setiap item dari koleksi { ... }`; `selain ` → `jika ...`; `ulangi 5 ` → `kali { ... }`.
- **Auto-Complete Anotasi Tipe (`:`)**: `teks`, `angka`, `bulat`, `pecahan`, `logika`, `daftar`, `objek`, `semua`.
- **Auto-Complete Modul & Inferensi Instance (`.`)**:
  - Modul global: `Layanan.`, `Tampilan.` (30+ builder v3–v4), `BasisData.`, `Berkas.`, `Permainan.`.
  - Inferensi instance variabel otomatis: `app.` (`LayananInstance` termasuk `aktifkanHotReload`/`picuReload`), `req.`, `res.`, `db.`, `g.`, **`sinyal.`** (`SignalInstance` dari `buat s = status(...)` → `.ambil()`, `.atur()`, `.ubah()`, `.pantau()`), `daftar.`, `teks.` (termasuk raw string `r"..."`), `peta.`, serta anggota `komponen`/`modul` lokal.
  - Pengindeksan simbol lokal otomatis untuk `buat`, `tetap`, `tugas`, **`tampilan`**, `komponen`, `modul`, dan alias `impor`.
- **Hover Documentation Bahasa Indonesia**: arahkan kursor ke kata kunci, modul, method, helper reaktif `klien`, anotasi tipe, atau simbol lokal untuk melihat tanda tangan, penjelasan lengkap, contoh kode, dan status native C++20.
- **Signature Help**: bantuan parameter aktif saat mengetik `(` dan `,` (termasuk pada pemanggilan fungsi `tampilan` lokal dan method `Tampilan.*`).

### 2. Syntax Highlighting TextMate & Snippets v4.0.0
- **TextMate Grammar (`nusascript.tmLanguage.json`)**:
  - Pewarnaan khusus untuk raw string `r"""..."""` / `r"..."`, multi-line string `"""..."""` dengan interpolasi `${...}`, deklarasi `tampilan Nama(...)`, blok `klien { ... }`, helper reaktif (`status`, `efek`, `pilih`, `pilihSemua`, `dengar`, `ambilJSON`, `waktuZona`), operator spread `...` dan ternary `?`, serta seluruh kata kunci & modul v3–v4.
- **Snippets Siap Pakai** (ketik prefix lalu tekan `Tab`):
  - **Baru di v4.0.0**: `tampilan` / `komptampilan`, `klien` / `reaktif`, `halamanpenuh` / `webmodern`, `panggunggulir`, `akordeonpita`, `gridvektor`, `gayapeta`, `video`, `rawstr` / `multibaris`, `ternary`, `devmode`.
  - **Inti & Fullstack**: `buat`, `tetap`, `tugas`, `jika`, `selainjika`, `jikaselainnya`, `ulangi`, `untuksetiap`, `selama`, `coba`, `komponen`, `modul`, `impor`, `layanan`, `fullstack`, `routeget`, `routepost`, `ruteubah`, `rutehapus`, `halamanweb` / `webhalaman`, `formaksi`, `basisdata`, `berkas`, `permainan`, `gambar`, `tabrakan`, `buildnative` (prefix Inggris seperti `fn`, `let`, `server`, `db`, `game` tetap aktif).
- **Language Configuration**: auto-closing kurung/kutip, surrounding pairs, toggle komentar `//` & `/* ... */`, auto-indent `{ ... }`, dan code folding.

---

## Ringkasan CLI & Modul Bawaan

### Perintah CLI NusaScript
```powershell
python nusa.py dev index.ns                               # server dev + SSE Live-Reload
python nusa.py run examples\01_dasar.ns                   # native-first, fallback interpreter otomatis
python nusa.py build examples\05_benchmark_kecepatan.ns   # kompilasi -> .exe native C++20 mandiri
python nusa.py check index.ns                             # validasi lexer & parser tanpa eksekusi
python nusa.py bench                                      # benchmark native vs interpreter vs Python
python nusa.py repl                                       # REPL interaktif
```

### Modul Bawaan Global (Tanpa Instalasi Eksternal)

| Modul | Alias | Kegunaan | Contoh API Utama |
|---|---|---|---|
| **`Layanan`** | `Server`, `Http` | HTTP Server, REST API, Streaming 206, Gzip & Hot-Reload | `Layanan.buat`, `app.dapatkan`, `app.tambah`, `app.ubah`, `app.hapus`, `app.statis`, `app.aktifkanHotReload`, `res.json`, `res.html`, `app.jalankan` |
| **`Tampilan`** | `Web`, `UI` | HTML5 Fullstack, Motion, CSS-in-Nusa & Template | `Tampilan.halaman`, `Tampilan.bagian`, `Tampilan.wadah`, `Tampilan.elemen`, `Tampilan.grid`, `Tampilan.baris`, `Tampilan.video`, `Tampilan.svgInline`, `Tampilan.panggungGulir`, `Tampilan.fluid`, `Tampilan.gayaPeta`, `Tampilan.gridVektor`, `Tampilan.kursorKustom`, `Tampilan.akordeonPita`, `Tampilan.potongOrganik`, `Tampilan.modal`, `Tampilan.marquee`, `Tampilan.formAksi`, `Tampilan.template` |
| **`BasisData`** | `DB`, `Database` | Database SQLite (query `?` aman SQLi) | `BasisData.buka`, `db.eksekusi`, `db.query`, `db.satu`, `db.mulaiTransaksi`, `db.commit`, `db.tutup` |
| **`Berkas`** | `File` | File I/O, JSON & variabel lingkungan | `Berkas.bacaTeks`, `Berkas.tulisTeks`, `Berkas.bacaJSON`, `Berkas.tulisJSON`, `Berkas.env` |
| **`Permainan`** | `Game`, `Kanvas` | Engine Game 2D Desktop (tkinter Canvas) | `Permainan.buat`, `g.saatUpdate`, `g.saatGambar`, `g.gambarKotak`, `g.gambarLingkaran`, `g.gambarTeks`, `g.tombolDitekan`, `g.cekTabrakan`, `g.jalankan` |

---

## Ikon & Branding

| File | Pemakaian |
|---|---|
| `images/nusascript-icon.png` (128×128) | Logo ekstensi di Marketplace & panel Extensions |
| `images/nusascript-icon.svg` | Master vektor logo |
| `images/nusascript-file-light.svg` | Ikon file `.ns` (tema terang) |
| `images/nusascript-file-dark.svg` | Ikon file `.ns` (tema gelap) |

---

## Instalasi Lokal & Publish ke Marketplace

### Memasang paket `.vsix` ke VS Code lokal
```powershell
code --install-extension nusascript-4.0.0.vsix --force
code --list-extensions --show-versions
```
Jika jendela VS Code sudah terbuka, jalankan **Developer: Reload Window** agar seluruh fitur IntelliSense, Grammar, dan Snippets **v4.0.0** langsung aktif.

### Mengemas ulang `.vsix` dari sumber
```powershell
cd vscode-nusascript
npx --yes @vscode/vsce package
# -> menghasilkan nusascript-4.0.0.vsix
```

### Publish Pembaruan ke VS Code Marketplace / OpenVSX
1. Pastikan `publisher`, `version` (`4.0.0`), `repository.url`, `LICENSE`, `README.md`, `CHANGELOG.md`, dan `images/nusascript-icon.png` sudah sesuai.
2. Publish langsung lewat CLI ke VS Code Marketplace:
   ```powershell
   npx --yes @vscode/vsce login nusascript
   npx --yes @vscode/vsce publish
   ```
   Atau unggah file `nusascript-4.0.0.vsix` secara manual di **Visual Studio Marketplace Management Portal** (`https://marketplace.visualstudio.com/manage/publishers/nusascript`).
3. Publish ke OpenVSX (opsional):
   ```powershell
   npx --yes ovsx publish nusascript-4.0.0.vsix -p <TOKEN_OVSX>
   ```

---

## Ringkasan Changelog

- **4.0.0**: Dukungan penuh NusaScript v3.1–v4.0 — komponen UI deklaratif `tampilan`, blok reaktif browser `klien { ... }` → ES2022 JS (`status`, `efek`, `pilih`, `pilihSemua`, `dengar`, `ambilJSON`, `waktuZona`), inferensi `SignalInstance`, raw & multi-line string (`r"""..."""`, `"""..."""`), operator `? :` & `...`, 20+ API baru `Tampilan` (motion, scroll-stage, CSS-in-Nusa, video, SVG inline, akordeon pita, grid vektor, kursor kustom, potong organik), `Layanan` HTTP 206/ETag/Gzip/SSE Hot-Reload (`nusa.py dev`), 11 snippets baru, dan paket `nusascript-4.0.0.vsix`.
- **3.0.1**: IntelliSense native VS Code, Hover Documentation Bahasa Indonesia, Signature Help, konversi penuh snippets ke sintaks v3 Bahasa Indonesia, dan penyempurnaan grammar.
- **3.0.0**: Edisi *Native Performance & Bahasa Indonesia Murni* — kata kunci v3, modul `Layanan`/`Tampilan`/`BasisData`/`Permainan`, dan compiler native C++20 `.exe`.
- **2.0.0**: Dukungan modul fullstack (`Server`, `Web`, `DB`, `Berkas`, `Game`) dan ikon file `.ns` resmi.
- **1.0.0**: Rilis awal syntax highlighting, language configuration, dan snippets dasar.

Lihat [`CHANGELOG.md`](CHANGELOG.md) untuk rincian lengkap setiap versi.

---

Bahasa & runtime: proyek **NusaScript v4.0.0** (*Fullstack Web Reaktif, UI Deklaratif & Native C++20*).
Ekstensi ini berlisensi MIT (lihat `LICENSE`).

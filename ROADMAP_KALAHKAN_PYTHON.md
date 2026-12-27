# Roadmap Master: Membuat Mohede Mengalahkan Python di Semua Lini

Visi: menjadikan **Mohede (`.mhd`)** bahasa pemrograman modern asal Indonesia (terinspirasi dari Bahasa Nias) yang **lebih cepat dari Python secara terukur, bebas GIL, lebih produktif untuk fullstack/CLI/desktop tanpa `pip`/`venv`, lebih aman dengan static type-checking, dan akhirnya berdiri 100% mandiri tanpa perlu Python terpasang**.

---

> **Catatan status:** dokumen ini ditulis pada era v1.1.0. Versi resmi saat ini adalah **v3.3.0** (lihat `mohede/__init__.py`); `profil inti` (diperkenalkan di v3.0) dijelaskan di `docs/spesifikasi_mohede_v3_inti.md`. Tabel dan fase di bawah masih berstatus historis sampai ditinjau ulang per fitur.

## Peta Keunggulan Mohede vs Python (Status Saat Ini: v1.1.0)

| Aspek | Python 3 (CPython) | Mohede v1.1.0 | Status |
|---|---|---|---|
| Kecepatan Loop CPU | ~97 ns/iter | **~4,65 ns/iter (~21× lebih cepat)** via Native C++20 `-O3` | **Mohede Menang** |
| Paralelisme Multi-Core | Terhambat GIL (~96 ns/op) | **Bebas GIL (`paralelPeta` `std::thread`, ~4,55 ns/op, ~21× lebih cepat)** | **Mohede Menang** |
| Distribusi Binary `.exe` | Butuh Python / PyInstaller ~30–60 MB | **1 perintah `mohede build` → `.exe` mandiri tanpa Python** | **Mohede Menang** |
| Fullstack Web + Reaktif Browser | Butuh FastAPI + Jinja + React/Node.js | **1 file `.mhd` (`Layanan` + `Tampilan` + `tampilan` + `klien { ... }`)** | **Mohede Menang** |
| Tooling Bawaan | Pisah-pisah (`venv`, `black`, `pytest`, `pip`) | **1 CLI terpadu (`init`, `fmt`, `uji`, `dev`, `build`, `bench`)** | **Mohede Menang** |
| OOP Ergonomi | Wajib tulis `self` di setiap metode | **`kelas` / `warisi` / `ini` / `induk` tanpa parameter `self`** | **Mohede Menang** |
| Stdlib Harian (HTTP, Kripto PBKDF2, SQLite) | `requests`/`bcrypt` harus `pip install` | **Bawaan global (`KlienHTTP`, `Kripto`, `Waktu`, `Regex`, `JSON`, `BasisData`)** | **Mohede Menang** |
| VS Code Error Real-Time | Butuh pasang Pylance / Ruff | **Bawaan langsung di ekstensi `mohede.mohede` (`DiagnosticCollection`)** | **Mohede Menang** |
| Async/Await & WebSocket | `asyncio` + `websockets` | Target **v1.2.0** | Tahap Berikutnya |
| Static Type Checker & Package Manager | `mypy` + `pip`/`uv` | Target **v1.3.0** | Tahap Berikutnya |
| Eksekusi 100% Mandiri Tanpa Python + AI/Tensor | CPython + NumPy/PyTorch | Target **v2.0.0** (Compiler/VM Mandiri C++/Rust + `Matriks` SIMD) | Target Puncak |

---

## Fase 1 — v1.1.0 (SELESAI & TERVERIFIKASI)
- Native C++20 `-O3` + `FnPtr` boxing + inline int fast-path (~21× lebih cepat dari Python 3).
- Multi-core sejati bebas GIL (`paralelPeta`, `intiCPU`), native `Waktu`, `Berkas`, `Spread`, method daftar fungsional (`peta`/`saring`/`lipat`/`urut`/`balik`/`irisan`/`jumlah`).
- OOP `kelas` / `warisi` / `ini` / `induk` / `adalah`.
- 5 modul stdlib baru (`KlienHTTP`, `Waktu`, `Kripto`, `Regex`, `JSON`).
- CLI all-in-one (`init`, `fmt`, `uji`, `bench` multi-core).
- VS Code Extension v1.1.0 dengan Real-Time Diagnostics.

---

## Fase 2 — v1.2.0: Konkurensi `asinkron`/`tunggu`, WebSocket & Middleware/Auth
**Tujuan:** Mengalahkan Python (FastAPI/Django) di backend real-time & aplikasi produksi modern.

### Prompt Siap Pakai untuk Agent AI (Fase 2 — v1.2.0):
```text
Baca AGENTS.md dan ROADMAP_KALAHKAN_PYTHON.md, lalu implementasikan Mohede v1.2.0:
1. Tambahkan kata kunci `asinkron` dan `tunggu` (`async`/`await`) + `tungguSemua(daftarTugas)` berbasis event loop / thread-pool non-blocking untuk I/O `KlienHTTP` dan `BasisData`.
2. Tambahkan dukungan WebSocket native RFC 6455 murni Python stdlib pada `Layanan` (`app.ws("/chat", tugas(ws) { ... })` dengan `ws.kirim`, `ws.terima`, `ws.siarkan`) serta helper `sambungWS(url, handler)` di dalam `klien { ... }` (`transpiler_js.py`).
3. Tambahkan sistem middleware (`app.pakai(tugas(req, res, lanjut) { ... })`), cookie & session terenkripsi HMAC (`Kripto`), CORS helper (`Layanan.cors(...)`), dan rate-limiter bawaan.
4. Sinkronkan seluruh 4 lapis sesuai AGENTS.md (engine, ekstensi VS Code `vscode-mohede/` versi 1.2.0 + build `.vsix`, contoh `examples/07_chat_realtime.mhd`, README, dan unit test TDD 100% lulus).
```

---

## Fase 3 — v1.3.0: Static Type Checker (`mohede periksa --ketat`), Package Manager (`mohede pasang`) & Pattern Matching (`cocokkan`)
**Tujuan:** Mengalahkan Python di keamanan kode skala besar & manajemen paket tanpa ribet `venv`/`requirements.txt`.

### Prompt Siap Pakai untuk Agent AI (Fase 3 — v1.3.0):
```text
Baca AGENTS.md dan ROADMAP_KALAHKAN_PYTHON.md, lalu implementasikan Mohede v1.3.0:
1. Tambahkan **Static Type Checker** (`mohede/typechecker.py`) yang memeriksa kecocokan tipe variabel, parameter `tugas`, nilai `kembalikan`, dan keberadaan variabel/field SEBELUM program dijalankan (`python mohede.py check --ketat file.mhd`).
2. Tambahkan sintaks **Pattern Matching** modern (`cocokkan nilai { pola 1 => ... pola "a" => ... lainnya => ... }`) di interpreter dan transpiler C++20.
3. Tambahkan **Package Manager & Manifest Proyek (`mohede.json`)**: perintah `mohede pasang <sumber_git_atau_lokal>`, `mohede hapus <paket>`, dan resolusi otomatis `impor "nama_paket"` dari folder `paket_mohede/` tanpa virtualenv.
4. Sinkronkan seluruh 4 lapis (engine, ekstensi VS Code 1.3.0 + `.vsix`, contoh, README, unit test 100% lulus).
```

---

## Fase 4 — v1.5.0: Native C++20 Penuh (`kelas`, `impor`, `komponen`, `Kripto`, `JSON`, `Layanan`) + Language Server Protocol (LSP)
**Tujuan:** Hampir seluruh program Mohede — termasuk aplikasi OOP, multi-file `impor`, dan server HTTP — dapat dikompilasi menjadi 1 binary `.exe` ultra-cepat tanpa butuh Python!

### Prompt Siap Pakai untuk Agent AI (Fase 4 — v1.5.0):
```text
Baca AGENTS.md dan ROADMAP_KALAHKAN_PYTHON.md, lalu implementasikan Mohede v1.5.0:
1. Perluas `mohede/transpiler.py` agar mendukung kompilasi native C++20 untuk:
   - `impor "file.mhd" sebagai Alias` (inlining/bundling multi-file saat compile),
   - `modul` & `komponen`,
   - `kelas` / `warisi` / `ini` / `induk` (vtable/map instance native),
   - `JSON.urai` / `JSON.teks` & `Kripto.sha256` native C++20.
2. Tambahkan **Native Typed Specialization Pass** di `transpiler.py`: untuk fungsi/variabel bertipe eksplisit `: bulat` atau `: pecahan`, hasilkan `long long` / `double` C++ murni tanpa pembungkus `Nilai` agar kecepatan mencapai **50×–150× lebih cepat dari Python 3** (setara C/Rust).
3. Upgrade `vscode-mohede/` ke full **Language Server (LSP)** ringan berbasis Node.js/stdio dengan Go-to-Definition (`F12`), Find References, Rename Symbol (`F2`), Format Document (`Shift+Alt+F`), dan Diagnostics real-time.
4. Sinkronkan 4 lapis + jalankan `mohede.py bench` dan buktikan lonjakan kecepatan baru!
```

---

## Fase 5 — v2.0.0: Kemandirian Penuh (Self-Hosted Compiler/VM C++/Rust) + Modul `Matriks` / AI Native SIMD
**Tujuan:** Puncak dominasi atas Python — Mohede tidak lagi bergantung pada instalasi Python sama sekali, distribusi installer tunggal `mohede.exe` (< 5 MB), dan komputasi vektor/matriks SIMD native untuk AI & Data Science!

### Prompt Siap Pakai untuk Agent AI (Fase 5 — v2.0.0):
```text
Baca AGENTS.md dan ROADMAP_KALAHKAN_PYTHON.md, lalu rancang & bangun Mohede v2.0.0:
1. Bangun runtime & bytecode VM / compiler mandiri Mohede dalam C++20 atau Rust (menghasilkan satu executable `mohede.exe` mandiri tanpa ketergantungan Python di sistem pengguna).
2. Tambahkan modul bawaan **`Matriks`** (operasi vektor/matriks 1D/2D `dot`, `matmul`, `transpose`, `relu`, `softmax` dengan optimasi SIMD + paralel multi-core bebas GIL) yang mengalahkan Python + loop murni hingga ratusan kali lipat dan mendekati kecepatan NumPy/BLAS.
3. Sediakan installer Windows (`winget`/MSI/portable zip) dan integrasi CLI `mohede` langsung dari terminal VS Code Extension v2.0.0.
```

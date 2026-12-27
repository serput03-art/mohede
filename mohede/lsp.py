"""Mohede Language Server — JSON-RPC/stdio ringan (LSP), stdlib saja.

Menjalankan: ``python mohede.py lsp``
Metode: initialize, didOpen/didChange/didSave/didClose,
publishDiagnostics (sintaks parser asli + variabel belum
dideklarasikan via analisis AST), completion (termasuk anggota
setelah titik), hover (termasuk kontrak syarat/jamin), definition
(termasuk lintas file `impor`/`gunakan`), rename (F2),
signatureHelp, dan codeAction perbaikan cepat.
"""

import dataclasses
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import ast_nodes as ast
from .errors import MohedeError
from .inti_checker import check_inti_program
from .lexer import KEYWORDS as LEXER_KEYWORDS, Lexer
from .module_resolver import resolve_import_path
from .parser import Parser
from .typechecker import check_program

_CLIENT_RUNTIME_NAMES = frozenset({
    "status", "efek", "pilih", "pilihSemua", "dengar", "ambilJSON",
    "waktuZona", "window", "document", "console", "Math", "Date",
    "JSON", "Array", "Object", "Number", "String", "Boolean",
    "Promise", "fetch", "setTimeout", "setInterval", "clearTimeout",
    "clearInterval", "requestAnimationFrame", "cancelAnimationFrame",
    "localStorage", "sessionStorage", "navigator", "location",
    "history", "Intl", "Event", "CustomEvent", "URL",
    "URLSearchParams", "FormData", "Headers", "Response", "Request",
    "HTMLElement", "Error", "RegExp", "Map", "Set", "Symbol",
    "undefined", "NaN", "Infinity", "isNaN", "isFinite", "parseInt",
    "parseFloat", "encodeURIComponent", "decodeURIComponent",
})

try:
    from . import __version__
except Exception:  # pragma: no cover
    __version__ = "3.4.0"

_SYSTEMS_FIXED_TYPES = frozenset({
    "u8", "u16", "u32", "u64",
    "i8", "i16", "i32", "i64",
    "usize", "isize",
    "f32", "f64",
    "tak_kembali",
})

SYSTEMS_TYPES = {
    "u8": ("Bilangan bulat tak bertanda 8-bit (0..255)",
           "**`u8`** — Integer tak bertanda 8-bit (`uint8_t`, 1 byte, align 1)."),
    "u16": ("Bilangan bulat tak bertanda 16-bit (0..65535)",
            "**`u16`** — Integer tak bertanda 16-bit (`uint16_t`, 2 byte, align 2)."),
    "u32": ("Bilangan bulat tak bertanda 32-bit",
            "**`u32`** — Integer tak bertanda 32-bit (`uint32_t`, 4 byte, align 4)."),
    "u64": ("Bilangan bulat tak bertanda 64-bit",
            "**`u64`** — Integer tak bertanda 64-bit (`uint64_t`, 8 byte, align 8)."),
    "i8": ("Bilangan bulat bertanda 8-bit (-128..127)",
           "**`i8`** — Integer bertanda 8-bit (`int8_t`, 1 byte, align 1)."),
    "i16": ("Bilangan bulat bertanda 16-bit (-32768..32767)",
            "**`i16`** — Integer bertanda 16-bit (`int16_t`, 2 byte, align 2)."),
    "i32": ("Bilangan bulat bertanda 32-bit",
            "**`i32`** — Integer bertanda 32-bit (`int32_t`, 4 byte, align 4)."),
    "i64": ("Bilangan bulat bertanda 64-bit",
            "**`i64`** — Integer bertanda 64-bit (`int64_t`, 8 byte, align 8)."),
    "usize": ("Integer tak bertanda selebar pointer arsitektur",
              "**`usize`** — Integer indeks/alamat tak bertanda selebar pointer (`size_t`, 8 byte di x86-64)."),
    "isize": ("Integer bertanda selebar pointer arsitektur",
              "**`isize`** — Integer selisih alamat bertanda selebar pointer (`ptrdiff_t`, 8 byte di x86-64)."),
    "f32": ("Bilangan titik mengambang IEEE 754 32-bit",
            "**`f32`** — Float presisi tunggal IEEE 754 (`float`, 4 byte, align 4)."),
    "f64": ("Bilangan titik mengambang IEEE 754 64-bit",
            "**`f64`** — Float presisi ganda IEEE 754 (`double`, 8 byte, align 8)."),
    "tak_kembali": ("Tipe never (!) untuk fungsi yang tidak pernah kembali",
                    "**`tak_kembali`** — Menandai fungsi yang tidak pernah kembali (mis. `@masuk _start()`, `@panik`, loop henti CPU)."),
    "Hasil": ("Tipe hasil tanpa exception: Hasil<T, E> (Ok / Galat)",
              "**`Hasil<T, E>`** — Nilai kembalian terstruktur tanpa exception (`Hasil::Ok(v)` / `Hasil::Galat(e)`)."),
    "Opsi": ("Tipe nilai opsional tanpa null: Opsi<T> atau T? (Ada / Kosong)",
             "**`Opsi<T>`** (atau `T?`) — Nilai opsional aman (`Opsi::Ada(v)` / `Opsi::Kosong`)."),
}

SYSTEMS_KEYWORDS = {
    "struktur": ("Deklarasi struktur data sistem (`profil inti`)",
                 "**`struktur Nama { bidang: Tipe, ... }`** — Mendefinisikan tipe agregat bertata letak deterministik (mendukung `@tataletak(c)`, `@padat`, `@sejajar(N)`, dan bitfield `bidang: u64 : N`)."),
    "gabungan": ("Deklarasi union memori bersama (`profil inti`)",
                 "**`gabungan Nama { a: u64, b: [u8; 8] }`** — Union C-ABI dengan semua bidang berbagi offset 0 (akses di dalam `bahaya`)."),
    "enum": ("Deklarasi enum / tagged union (`profil inti`)",
             "**`enum Nama { VarianA = 1, VarianB(u32) }`** — Enum C-ABI maupun *tagged union* yang diperiksa kelengkapannya oleh `cocokkan` (`E007`)."),
    "bahaya": ("Blok operasi tingkat rendah terkontrol (`profil inti`)",
               "**`bahaya { ... }`** — Membatasi operasi mentah (dereferensi `*p`, cast int↔ptr, MMIO volatil, `rakitan`, FFI `eksternal \"C\"`, port I/O) agar teraudit eksplisit (`E003`)."),
    "tunda": ("Eksekusi pembersihan LIFO saat keluar scope (`defer`)",
              "**`tunda { ... }`** — Menjadwalkan kode pembersihan dieksekusi terbalik (LIFO) secara otomatis saat keluar dari blok/fungsi."),
    "rakitan": ("Inline assembly terkontrol (`profil inti`)",
                "**`rakitan { \"instruksi\" masukan(...) keluaran(...) rusak(...) }`** — Instruksi assembly GCC/Clang terstruktur di dalam blok `bahaya`."),
    "eksternal": ("Deklarasi FFI C ABI (`eksternal \"C\" { ... }`)",
                  "**`eksternal \"C\" { tugas nama(...): R }`** — Mengimpor simbol eksternal C ABI secara langsung tanpa alat *bindgen*."),
    "ekspor": ("Ekspor simbol C ABI (`ekspor tugas`)",
               "**`ekspor tugas nama(...): R`** — Mengekspor fungsi dengan linkage C (`extern \"C\"`) agar dapat dipanggil dari C, bootloader, atau assembly."),
    "statis": ("Deklarasi penyimpanan statis global (`statis [tetap]`)",
               "**`statis [tetap] NAMA: Tipe = nilai`** — Variabel atau konstanta dengan durasi hidup statis di seksi `.data`/`.rodata`/`.bss` atau `@bagian(...)`."),
    "pindah": ("Pemindahan kepemilikan eksplisit (`@milik`)",
               "**`pindah nilai`** — Memindahkan kepemilikan sumber daya `@milik`; penggunaan setelah pindah ditolak statis (`E005`)."),
    "volatil": ("Kualifikasi pointer MMIO volatil (`*volatil T`)",
                "**`volatil`** — Kualifikasi pointer register perangkat keras (`*volatil u16`, `*tetap volatil u32`) agar tidak dioptimasi hilang oleh compiler."),
    "pastikan_kompilasi": ("Asersi waktu kompilasi (`static_assert`)",
                           "**`pastikan_kompilasi(kondisi, \"pesan\")`** — Memverifikasi invarian tata letak/konstanta pada waktu kompilasi (`E008`)."),
}

SYSTEMS_ATTRIBUTES = {
    "@tataletak": ("Atur tata letak ABI (`@tataletak(c)`)",
                   "**`@tataletak(c)`** — Menetapkan tata letak memori kompatibel C ABI pada `struktur`, `gabungan`, atau `enum`."),
    "@padat": ("Struktur tanpa padding (`__attribute__((packed))`)",
               "**`@padat`** — Menghapus padding antar bidang untuk header perangkat keras (GDT, IDT, Multiboot2, deskriptor DMA)."),
    "@sejajar": ("Penjajaran memori eksplisit (`@sejajar(4096)`)",
                 "**`@sejajar(N)`** — Memaksa alignment `N` byte (pangkat 2) pada struktur/statis/lokal (mis. 4096 byte untuk tabel halaman)."),
    "@masuk": ("Titik masuk bare-metal kernel (`_start`)",
               "**`@masuk`** — Menandai titik masuk bare-metal dengan simbol C tak ter-mangle (`tak_kembali`)."),
    "@ekspor": ("Ekspor simbol C ABI untuk fungsi/statis",
                "**`@ekspor`** — Mengekspor simbol dengan nama aslinya (linkage C) di berkas objek `.o`."),
    "@panik": ("Penangan panik freestanding (`@panik`)",
               "**`@panik`** — Menandai handler panik bare-metal (`tugas tangani_panik(pesan: &tetap [u8]): tak_kembali`)."),
    "@bagian": ("Penempatan seksi linker (`@bagian(\".multiboot2\")`)",
                "**`@bagian(\"nama_seksi\")`** — Menempatkan fungsi atau data statis ke seksi ELF/COFF tertentu untuk skrip linker `.ld`."),
    "@milik": ("Tipe kepemilikan tunggal (move-only, anti use-after-move)",
               "**`@milik`** — Menandai `struktur` sebagai sumber daya *move-only*; pembacaan setelah `pindah` ditolak pada waktu kompilasi (`E005`)."),
    "@interupsi": ("Handler interupsi perangkat keras",
                   "**`@interupsi`** — Menandai fungsi sebagai Interrupt Service Routine (ISR)."),
    "@tanpa_prolog": ("Fungsi naked tanpa prolog/epilog stack",
                      "**`@tanpa_prolog`** — Menghilangkan prolog/epilog compiler (`__attribute__((naked))`) untuk stub assembly bare-metal."),
    "@konvensi": ("Konvensi pemanggilan ABI (`@konvensi(\"sysv\"|\"win64\"|\"c\"|\"uefi\")`)",
                  "**`@konvensi(\"abi\")`** — Menetapkan ABI pemanggilan fungsi (`c`, `sysv`, `win64`, `uefi`, `stdcall`, `fastcall`)."),
    "@jika": ("Kompilasi kondisional target (`@jika(...)`)",
              "**`@jika(kondisi)`** — Kompilasi kondisional berbasis arsitektur/target pada deklarasi sistem."),
}

SYSTEMS_INTRINSICS = {
    "ukuran": ("ukuran(Tipe)", "Ukuran tipe dalam byte (waktu kompilasi)",
               "Mengembalikan ukuran tepat tipe `T` dalam byte (`usize`) yang dievaluasi saat kompilasi sesuai layout engine ABI."),
    "sejajar": ("sejajar(Tipe)", "Penjajaran tipe dalam byte (waktu kompilasi)",
                "Mengembalikan kebutuhan alignment tipe `T` dalam byte (`usize`) pada waktu kompilasi."),
    "geser": ("geser(Struktur, bidang)", "Offset byte bidang struktur (waktu kompilasi)",
              "Mengembalikan offset byte bidang dalam `Struktur` (`offsetof`) pada waktu kompilasi."),
    "pastikan_kompilasi": ("pastikan_kompilasi(kondisi, pesan?)", "Asersi waktu kompilasi (`E008`)",
                           "Menghentikan kompilasi dengan kode `E008` bila ekspresi konstan `kondisi` bernilai `salah`."),
    "baca_volatil": ("baca_volatil(ptr)", "Baca MMIO volatil (wajib `bahaya`)",
                     "Membaca nilai dari alamat `*volatil T` atau `*tetap volatil T` tanpa dioptimasi hilang oleh compiler."),
    "tulis_volatil": ("tulis_volatil(ptr, nilai)", "Tulis MMIO volatil (wajib `bahaya`)",
                      "Menulis `nilai` ke alamat `*volatil T` (mis. buffer VGA `0xB8000` atau register MMIO)."),
    "atomik_muat": ("atomik_muat(ptr, urutan)", "Muat atomik bebas data-race",
                    "Memuat nilai secara atomik dengan urutan memori: `santai`, `ambil`, `urut`."),
    "atomik_simpan": ("atomik_simpan(ptr, nilai, urutan)", "Simpan atomik bebas data-race",
                      "Menyimpan nilai secara atomik dengan urutan memori: `santai`, `lepas`, `urut`."),
    "atomik_tukar": ("atomik_tukar(ptr, nilai, urutan)", "Tukar atomik (atomic exchange)",
                     "Menukar isi alamat secara atomik dan mengembalikan nilai sebelumnya."),
    "atomik_tambah": ("atomik_tambah(ptr, delta, urutan)", "Fetch-and-add atomik",
                      "Menambahkan `delta` secara atomik dan mengembalikan nilai lama (ideal untuk ticket spinlock)."),
    "atomik_kurang": ("atomik_kurang(ptr, delta, urutan)", "Fetch-and-sub atomik",
                      "Mengurangi `delta` secara atomik dan mengembalikan nilai lama."),
    "atomik_banding_tukar": ("atomik_banding_tukar(ptr, &harap, baru, urutan_sukses, urutan_gagal)", "Compare-and-swap (CAS) atomik",
                             "Membandingkan `*ptr` dengan `*harap` dan menukarnya dengan `baru` secara atomik (memperbarui `*harap` bila gagal); mengembalikan `logika`."),
    "pagar_memori": ("pagar_memori(urutan)", "Memory fence / barrier CPU",
                     "Memasang pagar pengurutan memori (`santai`, `ambil`, `lepas`, `ambil_lepas`, `urut`)."),
    "salin_memori": ("salin_memori(tujuan, sumber, jumlah)", "Salin byte freestanding (`memcpy`)",
                     "Menyalin `jumlah` byte non-tumpang-tindih secara freestanding tanpa libc (wajib `bahaya`)."),
    "isi_memori": ("isi_memori(tujuan, nilai_u8, jumlah)", "Isi memori freestanding (`memset`)",
                   "Mengisi `jumlah` byte memori dengan nilai `u8` secara freestanding tanpa libc (wajib `bahaya`)."),
    "geser_memori": ("geser_memori(tujuan, sumber, jumlah)", "Geser memori aman overlap (`memmove`)",
                     "Menyalin `jumlah` byte memori yang boleh tumpang-tindih tanpa libc (wajib `bahaya`)."),
    "banding_memori": ("banding_memori(a, b, jumlah)", "Bandingkan byte freestanding (`memcmp`)",
                       "Membandingkan `jumlah` byte dari dua pointer dan mengembalikan `i32` (`<0`, `0`, `>0`, wajib `bahaya`)."),
    "port_baca_u8": ("port_baca_u8(port)", "Baca 1 byte dari port I/O x86 (`inb`, wajib `bahaya`)",
                     "Membaca `u8` dari port I/O perangkat keras x86/x86-64."),
    "port_tulis_u8": ("port_tulis_u8(port, nilai)", "Tulis 1 byte ke port I/O x86 (`outb`, wajib `bahaya`)",
                      "Menulis `u8` ke port I/O perangkat keras x86/x86-64."),
    "port_baca_u16": ("port_baca_u16(port)", "Baca 16-bit dari port I/O x86 (`inw`, wajib `bahaya`)",
                      "Membaca `u16` dari port I/O perangkat keras x86/x86-64."),
    "port_tulis_u16": ("port_tulis_u16(port, nilai)", "Tulis 16-bit ke port I/O x86 (`outw`, wajib `bahaya`)",
                       "Menulis `u16` ke port I/O perangkat keras x86/x86-64."),
    "cpu_henti": ("cpu_henti()", "Hentikan CPU hingga interupsi berikutnya (`hlt`, wajib `bahaya`)",
                  "Menjalankan instruksi `hlt` (x86-64) atau `wfi` (ARM64)."),
    "cpu_jeda": ("cpu_jeda()", "Petunjuk spin-wait CPU (`pause`, aman tanpa `bahaya`)",
                 "Menjalankan instruksi `pause` untuk efisiensi daya dan pipeline pada spinlock (aman dipanggil tanpa `bahaya`)."),
    "interupsi_mati": ("interupsi_mati()", "Nonaktifkan interupsi maskable (`cli`, wajib `bahaya`)",
                       "Mematikan interupsi CPU saat seksi kritis kernel."),
    "interupsi_hidup": ("interupsi_hidup()", "Aktifkan interupsi maskable (`sti`, wajib `bahaya`)",
                        "Mengaktifkan kembali interupsi CPU."),
    "panik": ("panik(pesan)", "Picu handler `@panik` (`tak_kembali`)",
              "Menghentikan eksekusi secara terkontrol dengan memanggil handler `@panik` freestanding."),
    "buat_irisan": ("buat_irisan(ptr, panjang)", "Bentuk irisan `&[T]` dari pointer + panjang (wajib `bahaya`)",
                    "Membuat slice non-owning `&[T]` dari pointer mentah dan panjang elemen eksplisit."),
}


def _uses_profil_inti(program):
    """Deteksi apakah dokumen memakai konstruksi sistem `profil inti` v3.0.0."""
    found = [False]
    inti_nodes = (
        ast.StructDecl, ast.UnionDecl, ast.EnumDecl, ast.ExternDecl,
        ast.StaticDecl, ast.UnsafeBlock, ast.DeferStmt, ast.InlineAsmStmt,
        ast.CompileAssertStmt, ast.CastExpr, ast.AddrOfExpr, ast.DerefExpr,
        ast.MoveExpr, ast.StructInitExpr, ast.EnumVariantExpr,
        ast.ArrayRepeatExpr, ast.SliceExpr, ast.Attribute,
        ast.TypePointer, ast.TypeArray, ast.TypeSlice,
        ast.TypeFn,
    )

    def visit(node):
        if found[0]:
            return
        if isinstance(node, inti_nodes):
            found[0] = True
            return
        if isinstance(node, ast.TypePrimitive) and node.name in _SYSTEMS_FIXED_TYPES:
            found[0] = True
            return
        if isinstance(node, ast.TypeNamed) and node.name in ("Hasil", "Opsi"):
            found[0] = True
            return
        if isinstance(node, ast.FnDecl) and (
                getattr(node, "is_export", False)
                or getattr(node, "attrs", None)
                or getattr(node, "return_type", None) in _SYSTEMS_FIXED_TYPES):
            found[0] = True
            return
        if isinstance(node, ast.LetDecl) and (
                getattr(node, "attrs", None)
                or getattr(node, "type_name", None) in _SYSTEMS_FIXED_TYPES):
            found[0] = True
            return

    _walk(program, visit)
    return found[0]


def _uri_to_path(uri):
    parsed = urlparse(uri or "")
    path = unquote(parsed.path or "")
    if len(path) > 2 and path[0] == "/" and path[2] == ":":
        path = path[1:]
    return Path(path)


def _path_to_uri(path):
    return Path(path).resolve().as_uri()


def _module_member_names():
    members = {}
    try:
        from .stdlib_ai import akal_members
        from .stdlib_data import berkas_members, db_members
        from .lumbung import lumbung_members
        from .stdlib_extra import (http_client_members, json_members,
                                   kripto_members, regex_members,
                                   waktu_members)
        from .stdlib_game import game_members
        from .stdlib_server import server_members
        from .stdlib_web import web_members
        from .stdlib_window import jendela_members
        members.update({
            "Akal": list(akal_members()),
            "AI": list(akal_members()),
            "Inti": ["tombol", "bersihkan", "henti", "perintah"],
            "Dunia3D": ["tampilkan", "simulasikan"],
            "Pentas3D": ["buka", "objek"],
            "Lumbung": list(lumbung_members()),
            "Berkas": list(berkas_members()),
            "File": list(berkas_members()),
            "BasisData": ["buka", "open", "buat", "connect"],
            "DB": ["buka", "open", "buat", "connect"],
            "Database": ["buka", "open", "buat", "connect"],
            "KlienHTTP": list(http_client_members()),
            "Ambil": list(http_client_members()),
            "Fetch": list(http_client_members()),
            "Waktu": list(waktu_members()),
            "Time": list(waktu_members()),
            "Kripto": list(kripto_members()),
            "Crypto": list(kripto_members()),
            "Regex": list(regex_members()),
            "Pola": list(regex_members()),
            "JSON": list(json_members()),
            "Layanan": list(server_members()),
            "Server": list(server_members()),
            "Http": list(server_members()),
            "Tampilan": list(web_members()),
            "Web": list(web_members()),
            "UI": list(web_members()),
            "Permainan": list(game_members()),
            "Game": list(game_members()),
            "Kanvas": list(game_members()),
            "Jendela": list(jendela_members()),
            "Window": list(jendela_members()),
        })
    except Exception:
        pass
    members.setdefault("Layanan", ["buat", "create", "baru"])
    members.setdefault("Server", ["buat", "create", "baru"])
    return members


MODULE_MEMBERS = _module_member_names()

_AKAL_BANTUAN = {
    "latih": ("data, opsi?", "Latih klasifikasi dari pasangan [teks atau vektor, label]."),
    "lanjutLatih": ("model, data, opsi?", "Latih salinan model dengan arsitektur dan kosakata yang sama."),
    "latihBahasa": ("teks, opsi?", "Latih Transformer karakter dengan konteks, lebar dan kepala."),
    "prediksi": ("model, masukan", "Periksa label, peluang, distribusi dan apakah masukan dikenal."),
    "evaluasi": ("model, data", "Hitung rugi dan akurasi klasifikasi atau perpleksitas bahasa."),
    "hasilkan": ("model, awalan, opsi?", "Lanjutkan awalan dengan panjang, suhu, teratas dan benih."),
    "vektor": ("model, masukan", "Ambil aktivasi lapisan tersembunyi model klasifikasi."),
    "kemiripan": ("a, b", "Kosinus antara dua vektor bukan nol dengan dimensi sama."),
    "simpanModel": ("model, jalur", "Simpan model ke JSON secara atomik dengan izin berkas."),
    "muatModel": ("jalur", "Baca dan periksa model JSON dengan izin berkas."),
    "cari": ("pertanyaan, dokumen, jumlah?", "Urutkan dokumen menurut kecocokan kata dengan BM25."),
    "agen": ("tujuan, opsi", "Gunakan rencana lokal atau llm dengan alat terdaftar dan batas langkah."),
}


def _bantuan_akal(modul, nama):
    if modul in ("Akal", "AI") and nama in _AKAL_BANTUAN:
        arg, doc = _AKAL_BANTUAN[nama]
        return f"{modul}.{nama}({arg})", doc
    return None

INSTANCE_MEMBERS = {
    "app": ["dapatkan", "tambah", "ubah", "hapus", "perbarui", "get",
            "post", "put", "delete", "patch", "route", "statis",
            "static", "jalankan", "mulai", "listen", "serve",
            "jalankanDiThread", "mulaiDiThread", "tangani", "handle",
            "berhenti", "stop"],
    "server": ["dapatkan", "tambah", "ubah", "hapus", "perbarui",
               "get", "post", "put", "delete", "jalankan", "tangani"],
    "db": ["query", "satu", "eksekusi", "jalankan", "execute",
           "commit", "mulaiTransaksi", "rollback", "tutup", "path"],
    "g": ["saatUpdate", "onUpdate", "saatGambar", "onDraw",
          "gambarKotak", "gambarLingkaran", "gambarTeks",
          "gambarGaris", "gambarSprite", "bersihkan", "tombolDitekan",
          "cekTabrakan", "tambahSkor", "ambilSkor", "jalankan",
          "langkah", "tutup"],
    "game": ["saatUpdate", "onUpdate", "gambarKotak",
             "gambarLingkaran", "gambarTeks", "tombolDitekan",
             "cekTabrakan", "jalankan"],
    "jendela": ["label", "tombol", "masukan", "area", "tampilkan",
                "tutup", "aturJudul", "daftarWidget", "picuTombol"],
    "window": ["label", "tombol", "masukan", "area", "tampilkan",
               "tutup"],
    "req": ["method", "path", "params", "query", "headers", "body",
            "json", "param"],
    "res": ["status", "json", "html", "teks", "text", "kirim", "send",
            "header", "redirect"],
    "ch": ["kirim", "send", "terima", "recv", "cobaKirim",
           "cobaTerima", "tutup", "panjang"],
    "saluran": ["kirim", "send", "terima", "recv"],
}

GENERIC_MEMBERS = [
    "push", "pop", "len", "length", "panjang", "contains",
    "includes", "index", "join", "peta", "map", "saring", "filter",
    "lipat", "reduce", "urut", "sort", "balik", "reverse", "irisan",
    "slice", "jumlah", "sum", "upper", "lower", "trim", "split",
    "replace", "ganti", "potong", "startswith", "endswith", "keys",
    "values", "get",
]

KEYWORDS = [
    "buat", "tetap", "tugas", "jika", "selain", "selainnya", "selama",
    "untuk", "ulangi", "kali", "setiap", "dari", "coba", "tangkap",
    "kembalikan", "berhenti", "lanjut", "benar", "salah", "kosong",
    "dan", "atau", "bukan", "komponen", "modul", "impor", "sebagai",
    "gunakan", "paket", "jalankan", "latar", "izin", "syarat",
    "jamin", "reaktif", "kekal", "kompilasi", "asinkron", "tunggu",
    "cocokkan", "pola", "lainnya",
    "kelas", "warisi", "sifat", "terapkan", "tampilan", "klien",
    "maka", "selesai", "hitung", "sampai", "langkah", "simpan",
    "ubah", "ganti", "jadi", "tulis", "ucapkan", "bilang", "tanya", "rentang",
]

BUILTIN_SIGS = {
    "cetak": "cetak(...nilai)",
    "tulis": "tulis(...nilai)",
    "ucapkan": "ucapkan(...nilai)",
    "bilang": "bilang(...nilai)",
    "print": "print(...nilai)",
    "panjang": "panjang(koleksi)",
    "len": "len(koleksi)",
    "teks": "teks(nilai)",
    "str": "str(nilai)",
    "tipe": "tipe(nilai)",
    "type": "type(nilai)",
    "int": "int(nilai)",
    "float": "float(nilai)",
    "bool": "bool(nilai)",
    "range": "range(awal, akhir?, langkah?)",
    "rentang": "rentang(awal, akhir?, langkah?)",
    "saluran": "saluran(kapasitas?)",
    "tanyaAI": "tanyaAI(prompt, opsi?)",
    "memoriMB": "memoriMB()",
    "kumpulMemori": "kumpulMemori()",
    "cekTabrakan": "cekTabrakan(a, b)",
    "paralelPeta": "paralelPeta(daftar, tugas)",
    "intiCPU": "intiCPU()",
    "adalah": "adalah(objek, kelas)",
    "input": "input(prompt?)",
    "masukan": "masukan(prompt?)",
    "tanya": "tanya(prompt?)",
    "abs": "abs(angka)",
    "min": "min(...nilai)",
    "max": "max(...nilai)",
    "sqrt": "sqrt(angka)",
    "akar": "akar(angka)",
    "assert": "assert(kondisi, pesan?)",
}


def _walk(node, visit):
    if isinstance(node, ast.Node):
        visit(node)
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        for f in dataclasses.fields(node):
            if f.name in ("line", "col"):
                continue
            _walk(getattr(node, f.name), visit)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _walk(item, visit)
    elif isinstance(node, dict):
        for item in node.values():
            _walk(item, visit)


def _expr_text(node):
    if node is None:
        return ""
    if isinstance(node, ast.Literal):
        value = node.value
        if isinstance(value, str):
            return json.dumps(value, ensure_ascii=False)
        if value is True:
            return "benar"
        if value is False:
            return "salah"
        if value is None:
            return "kosong"
        return str(value)
    if isinstance(node, ast.Var):
        return node.name
    if isinstance(node, ast.Binary):
        return f"{_expr_text(node.left)} {node.op} {_expr_text(node.right)}"
    if isinstance(node, ast.Unary):
        return f"{node.op}{_expr_text(node.operand)}"
    if isinstance(node, ast.Call):
        callee = _expr_text(node.callee)
        args = ", ".join(_expr_text(a) for a in node.args)
        return f"{callee}({args})"
    if isinstance(node, ast.Dot):
        return f"{_expr_text(node.obj)}.{node.name}"
    if isinstance(node, ast.Index):
        return f"{_expr_text(node.obj)}[{_expr_text(node.index)}]"
    return "..."


def _builtin_names():
    cached = globals().get("_BUILTIN_NAMES_CACHE")
    if cached is None:
        try:
            from .interpreter import Interpreter
            cached = set(Interpreter().make_global_env().vars.keys())
        except Exception:
            cached = set(BUILTIN_SIGS) | set(MODULE_MEMBERS)
        globals()["_BUILTIN_NAMES_CACHE"] = cached
    return cached


def _declared_and_usages(program):
    declared = {}
    usages = []

    def walk(node, in_client=False):
        if isinstance(node, ast.Node):
            if isinstance(node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                                 ast.ViewDecl, ast.ComponentDecl,
                                 ast.ModuleDecl, ast.StructDecl,
                                 ast.UnionDecl, ast.EnumDecl,
                                 ast.StaticDecl, ast.ExternFnSig)):
                declared.setdefault(node.name, node)
            if isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)):
                declared.setdefault(node.var_name, node)
            if isinstance(node, ast.TryStmt) and node.catch_var:
                declared.setdefault(node.catch_var, node)
            if isinstance(node, ast.ImportStmt):
                alias = node.alias or Path(node.path).stem
                declared.setdefault(alias, node)
            if isinstance(node, (ast.FnDecl, ast.Lambda, ast.ViewDecl,
                                 ast.ExternFnSig)):
                for pname, _default in getattr(node, "params", []):
                    declared.setdefault(pname, node)
            if isinstance(node, ast.MatchPattern):
                if node.kind == "bind" and node.value:
                    declared.setdefault(node.value, node)
                for b in getattr(node, "bindings", ()) or ():
                    if isinstance(b, str) and b and b != "_":
                        declared.setdefault(b, node)
                if isinstance(node.value, dict):
                    for bv in node.value.values():
                        if isinstance(bv, str) and bv and bv != "_":
                            declared.setdefault(bv, node)
            if isinstance(node, ast.Var):
                if not (in_client and node.name in _CLIENT_RUNTIME_NAMES):
                    usages.append(node)
        next_client = in_client or isinstance(node, ast.ClientBlock)
        if dataclasses.is_dataclass(node) and not isinstance(node, type):
            for f in dataclasses.fields(node):
                if f.name in ("line", "col"):
                    continue
                walk(getattr(node, f.name), next_client)
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item, next_client)
        elif isinstance(node, dict):
            for item in node.values():
                walk(item, next_client)

    walk(program, False)
    return declared, usages


class _ExitServer(Exception):
    def __init__(self, code):
        self.code = code


class LspServer:
    def __init__(self, instream=None, outstream=None):
        self.instream = instream or sys.stdin.buffer
        self.outstream = outstream or sys.stdout.buffer
        self.documents = {}
        self.shutdown = False

    # -- transport -----------------------------------------------------
    def _send(self, payload):
        body = json.dumps(payload, ensure_ascii=False) \
            .encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self.outstream.write(header + body)
        self.outstream.flush()

    def _read_message(self):
        content_length = None
        while True:
            line = self.instream.readline()
            if not line:
                return None
            text = line.decode("ascii", errors="replace").strip()
            if text == "":
                if content_length is not None:
                    break
                continue
            if ":" in text:
                key, value = text.split(":", 1)
                if key.strip().lower() == "content-length":
                    try:
                        content_length = int(value.strip())
                    except ValueError:
                        content_length = None
        if content_length is None:
            return None
        body = b""
        while len(body) < content_length:
            chunk = self.instream.read(content_length - len(body))
            if not chunk:
                return None
            body += chunk
        try:
            return json.loads(body.decode("utf-8"))
        except Exception:
            return None

    def serve(self):
        while True:
            message = self._read_message()
            if message is None:
                return 0 if self.shutdown else 1
            try:
                self._handle(message)
            except _ExitServer as exc:
                return exc.code
            except Exception as exc:  # jangan putus karena satu request
                print(f"LSP error: {exc}", file=sys.stderr)

    def _handle(self, message):
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}
        if method == "exit":
            raise _ExitServer(0 if self.shutdown else 1)
        try:
            result = self._dispatch(method, params)
        except Exception as exc:
            if msg_id is not None:
                self._send({"jsonrpc": "2.0", "id": msg_id,
                            "error": {"code": -32603,
                                      "message": str(exc)}})
            return
        if msg_id is not None:
            self._send({"jsonrpc": "2.0", "id": msg_id,
                        "result": result})

    # -- dispatch --------------------------------------------------------
    def _dispatch(self, method, params):
        if method == "initialize":
            return {
                "capabilities": {
                    "textDocumentSync": 1,
                    "completionProvider": {
                        "triggerCharacters": [".", ":", " ", "@"]},
                    "hoverProvider": True,
                    "definitionProvider": True,
                    "renameProvider": True,
                    "signatureHelpProvider": {
                        "triggerCharacters": ["(", ","]},
                    "codeActionProvider": True,
                },
                "serverInfo": {"name": "Mohede Language Server",
                               "version": __version__},
            }
        if method == "initialized":
            return None
        if method == "shutdown":
            self.shutdown = True
            return None
        if method == "textDocument/didOpen":
            doc = params.get("textDocument", {})
            self.documents[doc.get("uri", "")] = doc.get("text", "")
            self._publish_diagnostics(doc.get("uri", ""))
            return None
        if method == "textDocument/didChange":
            uri = params.get("textDocument", {}).get("uri", "")
            changes = params.get("contentChanges") or []
            if changes:
                self.documents[uri] = changes[-1].get("text", "")
            self._publish_diagnostics(uri)
            return None
        if method == "textDocument/didSave":
            uri = params.get("textDocument", {}).get("uri", "")
            if params.get("text") is not None:
                self.documents[uri] = params["text"]
            self._publish_diagnostics(uri)
            return None
        if method == "textDocument/didClose":
            uri = params.get("textDocument", {}).get("uri", "")
            self.documents.pop(uri, None)
            self._send({
                "jsonrpc": "2.0",
                "method": "textDocument/publishDiagnostics",
                "params": {"uri": uri, "diagnostics": []}})
            return None
        if method == "textDocument/completion":
            return self._completion(params)
        if method == "textDocument/hover":
            return self._hover(params)
        if method == "textDocument/definition":
            return self._definition(params)
        if method == "textDocument/prepareRename":
            return self._prepare_rename(params)
        if method == "textDocument/rename":
            return self._rename(params)
        if method == "textDocument/signatureHelp":
            return self._signature_help(params)
        if method == "textDocument/codeAction":
            return self._code_actions(params)
        return None

    # -- util dokumen ----------------------------------------------------
    def _text(self, uri):
        return self.documents.get(uri, "")

    def _position_word(self, text, position):
        lines = text.splitlines()
        line_no = position.get("line", 0)
        char = position.get("character", 0)
        line = lines[line_no] if 0 <= line_no < len(lines) else ""
        matches = list(re.finditer(r"[A-Za-z_][\w$]*", line))
        for m in matches:
            if m.start() <= char <= m.end():
                return m.group(0), m.start(), m.end(), line_no, line
        return None, 0, 0, line_no, line

    def _parse(self, text):
        tokens = Lexer(text, "<lsp>").tokenize()
        return Parser(tokens, "<lsp>", text).parse()

    def _diagnostics(self, text, uri=""):
        try:
            program = self._parse(text)
        except MohedeError as err:
            line = max(err.line - 1, 0)
            col = max(err.col - 1, 0)
            return [{
                "range": {"start": {"line": line, "character": col},
                          "end": {"line": line,
                                  "character": col + 1}},
                "severity": 1, "source": "Mohede LSP",
                "message": err.message,
            }]
        except Exception:
            return []
        if _uses_profil_inti(program):
            src_path = _uri_to_path(uri) if uri else None
            fname = str(src_path) if (src_path is not None and str(src_path).strip()) else "<lsp>"
            try:
                inti_diags, _ir_mod = check_inti_program(
                    program, filename=fname, source=text)
            except Exception:
                inti_diags = []
            lines = text.splitlines()
            out = []
            for d in inti_diags:
                line = max(d.line - 1, 0)
                col = max(d.col - 1, 0)
                span = 1
                if 0 <= line < len(lines) and col < len(lines[line]):
                    m_tok = re.match(r"[A-Za-z_][\w$]*|[^\s]+", lines[line][col:])
                    if m_tok:
                        span = max(len(m_tok.group(0)), 1)
                msg = f"[{d.code}] {d.message}"
                if d.hint:
                    msg += f" — Saran: {d.hint}"
                out.append({
                    "range": {
                        "start": {"line": line, "character": col},
                        "end": {"line": line, "character": col + span},
                    },
                    "severity": d.severity,
                    "code": d.code,
                    "source": "Mohede Inti LSP",
                    "message": msg,
                })
            return out
        declared, usages = _declared_and_usages(program)
        allowed = set(declared) | _builtin_names() | {
            "ini", "induk", "hasil"}
        out = []
        seen_keys = set()
        for usage in usages:
            if usage.name in allowed:
                continue
            line = max(getattr(usage, "line", 1) - 1, 0)
            col = max(getattr(usage, "col", 1) - 1, 0)
            key = ("undef", usage.name)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            out.append({
                "range": {
                    "start": {"line": line, "character": col},
                    "end": {"line": line,
                            "character": col + len(usage.name)}},
                "severity": 1, "source": "Mohede LSP",
                "message": f"Variabel '{usage.name}' belum dideklarasikan",
            })
        try:
            src_path = _uri_to_path(uri) if uri else None
            if src_path is not None and not str(src_path).strip():
                src_path = None
            tc_diags = check_program(
                program, filename=str(src_path or "<lsp>"), source=text,
                strict=False, source_path=src_path)
            for d in tc_diags:
                line = max(d.line - 1, 0)
                col = max(d.col - 1, 0)
                if "belum dideklarasikan" in d.message:
                    m_var = re.search(r"'([^']+)'", d.message)
                    if m_var and ("undef", m_var.group(1)) in seen_keys:
                        continue
                key = ("tc", line, col, d.message)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                out.append({
                    "range": {
                        "start": {"line": line, "character": col},
                        "end": {"line": line,
                                "character": col + max(d.length, 1)}},
                    "severity": d.severity, "source": "Mohede LSP",
                    "message": d.message,
                })
        except Exception:
            pass
        return out

    def _publish_diagnostics(self, uri):
        if uri not in self.documents:
            return
        self._send({
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri,
                       "diagnostics": self._diagnostics(
                           self.documents[uri], uri=uri)}})

    # -- completion --------------------------------------------------------
    def _completion(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        lines = text.splitlines()
        line_no = position.get("line", 0)
        line = lines[line_no] if 0 <= line_no < len(lines) else ""
        prefix = line[:position.get("character", 0)]
        items = []
        member_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$", prefix)
        if member_match:
            receiver = member_match.group(1)
            names = MODULE_MEMBERS.get(receiver)
            if names is None:
                resolved = self._resolve_import_alias(uri, receiver)
                if resolved is not None:
                    names = self._top_level_names(resolved)
            if names is None:
                names = INSTANCE_MEMBERS.get(receiver) \
                    or GENERIC_MEMBERS
            for name in names:
                bantuan = _bantuan_akal(receiver, name)
                items.append({
                    "label": name, "kind": 2,
                    "detail": bantuan[0] if bantuan else f"Anggota {receiver}"})
            return items
        attr_match = re.search(r"@[A-Za-z_]*$", prefix)
        if attr_match:
            for attr_name, (detail, doc) in SYSTEMS_ATTRIBUTES.items():
                items.append({
                    "label": attr_name, "kind": 14,
                    "detail": detail,
                    "documentation": {"kind": "markdown", "value": doc},
                })
            return items
        seen = set()
        for kw in KEYWORDS:
            seen.add(kw)
            items.append({"label": kw, "kind": 14,
                          "detail": "Kata kunci Mohede"})
        for kw, (detail, doc) in SYSTEMS_KEYWORDS.items():
            if kw in seen:
                continue
            seen.add(kw)
            items.append({
                "label": kw, "kind": 14,
                "detail": detail,
                "documentation": {"kind": "markdown", "value": doc},
            })
        for tname, (detail, doc) in SYSTEMS_TYPES.items():
            if tname in seen:
                continue
            seen.add(tname)
            items.append({
                "label": tname, "kind": 25,
                "detail": detail,
                "documentation": {"kind": "markdown", "value": doc},
            })
        for attr_name, (detail, doc) in SYSTEMS_ATTRIBUTES.items():
            if attr_name in seen:
                continue
            seen.add(attr_name)
            items.append({
                "label": attr_name, "kind": 14,
                "detail": detail,
                "documentation": {"kind": "markdown", "value": doc},
            })
        for iname, (sig, detail, doc) in SYSTEMS_INTRINSICS.items():
            if iname in seen:
                continue
            seen.add(iname)
            items.append({
                "label": iname, "kind": 3,
                "detail": f"{sig} — {detail}",
                "documentation": {"kind": "markdown", "value": doc},
            })
        for name in sorted(_builtin_names()):
            if name in seen:
                continue
            seen.add(name)
            if name in MODULE_MEMBERS:
                items.append({"label": name, "kind": 9,
                              "detail": "Modul bawaan"})
            else:
                items.append({"label": name, "kind": 3,
                              "detail": BUILTIN_SIGS.get(
                                  name, "Fungsi bawaan")})
        try:
            declared, _usages = _declared_and_usages(self._parse(text))
            for name in sorted(declared):
                if name in seen:
                    continue
                seen.add(name)
                items.append({"label": name, "kind": 6,
                              "detail": "Simbol lokal"})
        except Exception:
            pass
        return items

    # -- hover -------------------------------------------------------------
    def _hover(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        word, start, _end, line_no, line = self._position_word(
            text, position)
        if not word:
            return None
        if start > 0 and line[start - 1] == "@":
            attr_key = f"@{word}"
            if attr_key in SYSTEMS_ATTRIBUTES:
                detail, doc = SYSTEMS_ATTRIBUTES[attr_key]
                return {"contents": {
                    "kind": "markdown",
                    "value": f"```mohede\n{attr_key}\n```\n\n**{detail}**\n\n{doc}",
                }}
        receiver = None
        dot_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$",
                              line[:start])
        if dot_match:
            receiver = dot_match.group(1)
        value = None
        if receiver:
            if bantuan := _bantuan_akal(receiver, word):
                sig, doc = bantuan
                value = f"```mohede\n{sig}\n```\n\n{doc}"
            elif receiver in MODULE_MEMBERS and word in MODULE_MEMBERS[receiver]:
                value = (f"```mohede\n{receiver}.{word}\n```\n\n"
                         f"Anggota modul **{receiver}**.")
            elif word in (INSTANCE_MEMBERS.get(receiver) or ()) \
                    or word in GENERIC_MEMBERS:
                value = (f"```mohede\n{receiver}.{word}\n```\n\n"
                         f"Anggota `{receiver}`.")
            else:
                return None
        elif word in BUILTIN_SIGS:
            value = (f"```mohede\n{BUILTIN_SIGS[word]}\n```\n\n"
                     f"Fungsi bawaan Mohede.")
        elif word in SYSTEMS_INTRINSICS:
            sig, detail, doc = SYSTEMS_INTRINSICS[word]
            value = (f"```mohede\n{sig}\n```\n\n"
                     f"**{detail}**\n\n{doc}")
        elif word in MODULE_MEMBERS:
            value = (f"**{word}** — modul bawaan Mohede "
                     f"({len(MODULE_MEMBERS[word])} anggota).")
        elif word in SYSTEMS_TYPES:
            detail, doc = SYSTEMS_TYPES[word]
            value = f"**`{word}`** — {detail}\n\n{doc}"
        else:
            try:
                program = self._parse(text)
            except Exception:
                program = None
            if program is not None:
                decls = []

                def collect(node):
                    if isinstance(node, (ast.FnDecl, ast.Lambda,
                                         ast.StructDecl, ast.UnionDecl,
                                         ast.EnumDecl, ast.StaticDecl,
                                         ast.ExternFnSig)) \
                            and getattr(node, "name", None) == word:
                        decls.append(node)
                    if isinstance(node, ast.LetDecl) \
                            and node.name == word:
                        decls.append(node)
                _walk(program, collect)
                if decls:
                    node = decls[0]
                    if isinstance(node, ast.LetDecl):
                        tipe = (ast.type_expr_to_str(node.type_expr)
                                if getattr(node, "type_expr", None)
                                else (node.type_name or "otomatis"))
                        value = (f"**{word}** — variabel "
                                 f"(tipe: `{tipe}`, baris {node.line})")
                    elif isinstance(node, ast.StaticDecl):
                        tipe = ast.type_expr_to_str(node.type_expr) or "otomatis"
                        kind_s = "statis tetap" if node.is_const else "statis"
                        value = (f"```mohede\n{kind_s} {word}: {tipe}\n```\n\n"
                                 f"Deklarasi statis `profil inti` (baris {node.line}).")
                    elif isinstance(node, ast.StructDecl):
                        fields_s = ", ".join(
                            f"{f.name}: {ast.type_expr_to_str(f.type_expr)}"
                            for f in node.fields[:8]
                        )
                        value = (f"```mohede\nstruktur {word} {{ {fields_s} }}\n```\n\n"
                                 f"Struktur sistem (`{len(node.fields)}` bidang, baris {node.line}).")
                    elif isinstance(node, ast.UnionDecl):
                        fields_s = ", ".join(
                            f"{f.name}: {ast.type_expr_to_str(f.type_expr)}"
                            for f in node.fields[:8]
                        )
                        value = (f"```mohede\ngabungan {word} {{ {fields_s} }}\n```\n\n"
                                 f"Gabungan (union) sistem (baris {node.line}).")
                    elif isinstance(node, ast.EnumDecl):
                        vars_s = ", ".join(v.name for v in node.variants[:8])
                        value = (f"```mohede\nenum {word} {{ {vars_s} }}\n```\n\n"
                                 f"Enum sistem (`{len(node.variants)}` varian, baris {node.line}).")
                    elif isinstance(node, ast.ExternFnSig):
                        params_text = ", ".join(
                            f"{p}: {ast.type_expr_to_str(node.param_types.get(p))}"
                            if node.param_types.get(p) else p
                            for p, _d in node.params
                        )
                        ret_s = f": {ast.type_expr_to_str(node.return_type)}" if node.return_type else ""
                        value = (f"```mohede\neksternal \"C\" tugas {word}({params_text}){ret_s}\n```\n\n"
                                 f"Fungsi eksternal FFI C ABI (baris {node.line}).")
                    else:
                        params_text = ", ".join(
                            p for p, _d in node.params)
                        prefix = "asinkron " \
                            if getattr(node, "is_async", False) else (
                                "ekspor " if getattr(node, "is_export", False) else "")
                        value = (f"```mohede\n"
                                 f"{prefix}tugas {word}({params_text})\n```")
                        notes = []
                        if getattr(node, "syarat", None) is not None:
                            notes.append(
                                "**Syarat (pra-kondisi):** `"
                                + _expr_text(node.syarat) + "`")
                        if getattr(node, "jamin", None) is not None:
                            notes.append(
                                "**Jamin (pasca-kondisi, `hasil`):** `"
                                + _expr_text(node.jamin) + "`")
                        if getattr(node, "izin", None):
                            notes.append(
                                "**Izin:** `" + ", ".join(node.izin)
                                + "`")
                        if notes:
                            value += "\n\n**Kontrak:**\n" \
                                + "\n".join(notes)
            if value is None and word in SYSTEMS_KEYWORDS:
                detail, doc = SYSTEMS_KEYWORDS[word]
                value = f"**`{word}`** — {detail}\n\n{doc}"
        if value is None:
            return None
        return {"contents": {"kind": "markdown", "value": value}}

    # -- definition / rename -------------------------------------------------
    def _decl_location(self, path, node, text_override=None,
                       uri_override=None):
        if text_override is not None:
            lines = text_override.splitlines()
        else:
            try:
                lines = Path(path).read_text(
                    encoding="utf-8").splitlines()
            except Exception:
                lines = []
        line_no = max(getattr(node, "line", 1) - 1, 0)
        name = (getattr(node, "name", None)
                or getattr(node, "var_name", None)
                or getattr(node, "catch_var", None)
                or (node.value if isinstance(node, ast.MatchPattern)
                    and node.kind == "bind" else ""))
        start_col = max(getattr(node, "col", 1) - 1, 0)
        if 0 <= line_no < len(lines) and name:
            m = re.search(rf"\b{re.escape(name)}\b",
                          lines[line_no][start_col:])
            if m:
                start_col += m.start()
            else:
                m2 = re.search(rf"\b{re.escape(name)}\b", lines[line_no])
                if m2:
                    start_col = m2.start()
        return {
            "uri": uri_override or _path_to_uri(path),
            "range": {
                "start": {"line": line_no, "character": start_col},
                "end": {"line": line_no,
                        "character": start_col + len(name or "")}}}

    def _find_decl_in_program(self, program, word):
        found = []

        def collect(node):
            if getattr(node, "name", None) == word and isinstance(
                    node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                           ast.ViewDecl, ast.ComponentDecl,
                           ast.ModuleDecl, ast.StructDecl,
                           ast.UnionDecl, ast.EnumDecl,
                           ast.StaticDecl, ast.ExternFnSig)):
                found.append(node)
            if isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)) \
                    and node.var_name == word:
                found.append(node)
            if isinstance(node, ast.TryStmt) \
                    and node.catch_var == word:
                found.append(node)
            if isinstance(node, ast.MatchPattern) \
                    and node.kind == "bind" and node.value == word:
                found.append(node)
        _walk(program, collect)
        return found[0] if found else None

    def _package_entry_file(self, folder, stem):
        toml_path = folder / "mohede.toml"
        if toml_path.is_file():
            try:
                import tomllib
                data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
                entry = (data.get("proyek") or {}).get("entry")
                if entry and (folder / entry).is_file():
                    return folder / entry
            except Exception:
                pass
        for entry in ("utama.mhd", "index.mhd", f"{stem}.mhd"):
            if (folder / entry).is_file():
                return folder / entry
        return None

    def _resolve_import_alias(self, uri, alias):
        text = self._text(uri)
        try:
            program = self._parse(text)
        except Exception:
            return None
        doc_path = _uri_to_path(uri)
        imports = []

        def collect(node):
            if isinstance(node, ast.ImportStmt):
                imports.append(node)
        _walk(program, collect)
        for stmt in imports:
            stmt_alias = stmt.alias or Path(stmt.path).stem
            if stmt_alias != alias:
                continue
            resolved, _cands = resolve_import_path(
                stmt.path, doc_path.parent)
            if resolved is not None:
                return resolved
        return None

    def _find_param_range(self, lines, node, word):
        start_line = max(getattr(node, "line", 1) - 1, 0)
        pat = re.compile(rf"\b{re.escape(word)}\b")
        in_parens = False
        for li in range(start_line, min(len(lines), start_line + 12)):
            seg = lines[li]
            search_from = 0
            if not in_parens:
                open_p = seg.find("(")
                if open_p < 0:
                    continue
                in_parens = True
                search_from = open_p + 1
            close_p = seg.find(")", search_from)
            chunk = seg[search_from:close_p] if close_p >= 0 \
                else seg[search_from:]
            m = pat.search(chunk)
            if m:
                col = search_from + m.start()
                return {
                    "start": {"line": li, "character": col},
                    "end": {"line": li, "character": col + len(word)}}
            if close_p >= 0:
                break
        return None

    def _definition(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        word, start, _end, line_no, line = self._position_word(
            text, position)
        if not word:
            return None
        dot_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$",
                              line[:start])
        if dot_match:
            resolved = self._resolve_import_alias(
                uri, dot_match.group(1))
            if resolved is not None:
                try:
                    target_program = self._parse(
                        resolved.read_text(encoding="utf-8-sig"))
                    node = self._find_decl_in_program(
                        target_program, word)
                    if node is not None:
                        return self._decl_location(resolved, node)
                except Exception:
                    pass
            return None
        try:
            program = self._parse(text)
        except Exception:
            return None
        node = self._find_decl_in_program(program, word)
        if node is not None:
            return self._decl_location(
                _uri_to_path(uri), node,
                text_override=text, uri_override=uri)
        # Parameter fungsi
        params_found = []

        def collect_params(candidate):
            if isinstance(candidate, (ast.FnDecl, ast.Lambda, ast.ViewDecl)) \
                    and word in [p for p, _d in candidate.params]:
                params_found.append(candidate)
        _walk(program, collect_params)
        if params_found:
            lines = text.splitlines()
            for cand in params_found:
                rng = self._find_param_range(lines, cand, word)
                if rng is not None:
                    return {"uri": uri, "range": rng}
        return None

    def _word_range(self, uri, position):
        text = self._text(uri)
        word, start, end, line_no, _line = self._position_word(
            text, position)
        if not word:
            return None, None
        return word, {
            "start": {"line": line_no, "character": start},
            "end": {"line": line_no, "character": end}}

    def _prepare_rename(self, params):
        word, rng = self._word_range(
            params.get("textDocument", {}).get("uri", ""),
            params.get("position", {}))
        if not word or word in LEXER_KEYWORDS:
            return None
        return {"range": rng, "placeholder": word}

    def _rename(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        new_name = params.get("newName", "")
        word, _rng = self._word_range(uri, position)
        if not word or word in LEXER_KEYWORDS \
                or not re.fullmatch(r"[A-Za-z_][\w$]*", new_name or "") \
                or new_name in LEXER_KEYWORDS:
            return {"changes": {}}
        text = self._text(uri)
        lines = text.splitlines()
        edits = []
        seen_ranges = set()

        def add_range(rng):
            key = (rng["start"]["line"], rng["start"]["character"],
                   rng["end"]["line"], rng["end"]["character"])
            if key not in seen_ranges:
                seen_ranges.add(key)
                edits.append({"range": rng, "newText": new_name})

        try:
            program = self._parse(text)
        except Exception:
            program = None
        if program is not None:
            def collect(node):
                if isinstance(node, ast.Var) and node.name == word:
                    line = max(node.line - 1, 0)
                    col = max(node.col - 1, 0)
                    add_range({
                        "start": {"line": line, "character": col},
                        "end": {"line": line, "character": col + len(word)}})
                elif getattr(node, "name", None) == word and isinstance(
                        node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                               ast.ViewDecl, ast.ComponentDecl,
                               ast.ModuleDecl, ast.StructDecl,
                               ast.UnionDecl, ast.EnumDecl,
                               ast.StaticDecl, ast.ExternFnSig)):
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)) \
                        and node.var_name == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, ast.TryStmt) and node.catch_var == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, ast.MatchPattern) \
                        and node.kind == "bind" and node.value == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, (ast.FnDecl, ast.Lambda, ast.ViewDecl)) \
                        and word in [p for p, _d in node.params]:
                    pr = self._find_param_range(lines, node, word)
                    if pr is not None:
                        add_range(pr)
            _walk(program, collect)
            decl = self._definition({
                "textDocument": {"uri": uri}, "position": position})
            if decl and decl.get("uri") == uri and decl.get("range"):
                add_range(decl["range"])
        return {"changes": {uri: edits}}

    # -- signature help ------------------------------------------------------
    def _signature_help(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        lines_keep = text.splitlines(keepends=True)
        lines = text.splitlines()
        line_no = position.get("line", 0)
        if line_no < 0 or line_no >= len(lines):
            return None
        char_no = position.get("character", 0)
        prefix = "".join(lines_keep[:line_no]) + lines[line_no][:char_no]
        # Pindai mundur untuk menemukan '(' tak tertutup terdalam (tahan nested call)
        depth = 0
        commas = 0
        open_idx = -1
        quote = None
        i = len(prefix) - 1
        while i >= 0:
            ch = prefix[i]
            if quote is not None:
                if ch == quote and (i == 0 or prefix[i - 1] != "\\"):
                    quote = None
                i -= 1
                continue
            if ch in ('"', "'"):
                quote = ch
            elif ch in ")]}":
                depth += 1
            elif ch in "([{":
                if depth == 0 and ch == "(":
                    open_idx = i
                    break
                if depth > 0:
                    depth -= 1
            elif ch == "," and depth == 0:
                commas += 1
            i -= 1
        if open_idx < 0:
            return None
        name_match = re.search(r"([A-Za-z_][\w$]*)\s*$",
                               prefix[:open_idx])
        if not name_match:
            return None
        name = name_match.group(1)
        sig = BUILTIN_SIGS.get(name)
        modul = re.search(r"\b(Akal|AI)\s*\.\s*$", prefix[:name_match.start()])
        bantuan = _bantuan_akal(modul.group(1), name) if modul else None
        doc_text = f"Fungsi bawaan `{name}`."
        if bantuan:
            sig, doc_text = bantuan
        if sig is None and name in SYSTEMS_INTRINSICS:
            sig, detail, idoc = SYSTEMS_INTRINSICS[name]
            doc_text = f"**{detail}**\n\n{idoc}"
        if sig is None:
            try:
                program = self._parse(text)
            except Exception:
                program = None
            if program is not None:
                found_fn = []

                def find_fn(node):
                    if isinstance(node, (ast.FnDecl, ast.ViewDecl)) \
                            and node.name == name:
                        found_fn.append(node)
                _walk(program, find_fn)
                if found_fn:
                    fn = found_fn[0]
                    pnames = ", ".join(p for p, _d in fn.params)
                    sig = f"{name}({pnames})"
                    doc_text = f"Fungsi `{name}` (baris {fn.line})."
        if sig is None:
            return None
        inner = sig[sig.find("(") + 1:sig.rfind(")")] \
            if "(" in sig else ""
        param_names = [p.strip() for p in inner.split(",") if p.strip()]
        return {
            "signatures": [{
                "label": sig,
                "documentation": {"kind": "markdown",
                                  "value": doc_text},
                "parameters": [{"label": p} for p in param_names],
            }],
            "activeSignature": 0,
            "activeParameter": commas,
        }

    # -- code actions ----------------------------------------------------------
    def _code_actions(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        context = params.get("context", {})
        actions = []
        text = self._text(uri)
        lines = text.splitlines()
        for diag in context.get("diagnostics", []):
            message = diag.get("message", "")
            rng = diag.get("range", {})
            start = rng.get("start", {})
            line_no = start.get("line", 0)
            line_text = lines[line_no] if 0 <= line_no < len(lines) else ""
            undef = re.search(r"Variabel '([^']+)' belum dideklarasikan",
                              message)
            if undef:
                actions.append({
                    "title": f"Deklarasikan variabel '{undef.group(1)}'",
                    "kind": "quickfix",
                    "diagnostics": [diag],
                    "edit": {"changes": {uri: [{
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 0}},
                        "newText": f"buat {undef.group(1)} = kosong\n"}]}},
                })
                continue
            if "membutuhkan kata kunci 'kali'" in message \
                    or "Diharapkan 'kali'" in message:
                brace = line_text.find("{")
                if brace >= 0:
                    pos = {"line": line_no, "character": brace}
                    actions.append({
                        "title": "Tambahkan 'kali' pada ulangi",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": {"start": pos, "end": pos},
                            "newText": " kali "}]}},
                    })
                continue
            if "membutuhkan kata kunci 'dari'" in message \
                    or "Diharapkan 'dari'" in message:
                brace = line_text.find("{")
                if brace >= 0:
                    pos = {"line": line_no, "character": brace}
                    actions.append({
                        "title": "Tambahkan 'dari koleksi' pada untuk setiap",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": {"start": pos, "end": pos},
                            "newText": " dari koleksiBaru "}]}},
                    })
                continue
            if "kata kunci Mohede" in message:
                col = start.get("character", 0)
                word = re.match(r"[A-Za-z_][\w$]*",
                                line_text[col:])
                if word:
                    renamed = word.group(0) + "_baru"
                    actions.append({
                        "title": f"Ganti nama menjadi '{renamed}'",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": rng,
                            "newText": renamed}]}},
                    })
        return actions

    # -- anggota impor untuk completion lintas file -------------------------
    def _top_level_names(self, path):
        try:
            program = self._parse(Path(path).read_text(encoding="utf-8"))
        except Exception:
            return None
        names = []

        def collect(node):
            if isinstance(node, (ast.FnDecl, ast.LetDecl, ast.ClassDecl,
                                 ast.ViewDecl, ast.ComponentDecl,
                                 ast.ModuleDecl, ast.StructDecl,
                                 ast.UnionDecl, ast.EnumDecl,
                                 ast.StaticDecl, ast.ExternFnSig)):
                if node.name not in names:
                    names.append(node.name)
        _walk(program, collect)
        return names


def serve_stdio():
    return LspServer().serve()


if __name__ == "__main__":
    sys.exit(serve_stdio())

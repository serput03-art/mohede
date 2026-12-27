"""Pengujian Runtime OS Nyata Task 5 Mohede v3.0.0 — Freestanding Purity + C11 ABI + Multi-Thread.

Memverifikasi secara langsung subsistem kernel & alokator yang ditulis 100% dalam Mohede:
- `examples/24_kernel_inti.mhd`
- `examples/25_alokator_atomik.mhd`
- `examples/26_ffi_c_driver.mhd`
- `examples/linker_inti.ld`

Pengujian mencakup:
1. Kemurnian objek `.o` (`nm -u` == 0, 0 SSE/XMM, 0 exception/RTTI, `.multiboot2`, `lock`, `out`/`hlt`).
2. Penautan langsung 3 objek Mohede dengan harness C11 (`gcc -O2 -Wall -Wextra -pthread`) dan
   eksekusi nyata: Multiboot2/GDT/IDT/PTE layout, VGA MMIO, Bump/Slab allocator + OOM,
   4 POSIX thread x 100.000 inkremen = 400.000 dengan spinlock atomik Mohede,
   urutan LIFO `tunda` [3, 2, 1], SPSC ring buffer, serta FFI dua arah & pointer fungsi.
3. Kompilasi biner datar bare-metal `.bin` dengan `examples/linker_inti.ld` (magic Multiboot2 di offset 0).
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mohede.inti_compiler import compile_inti_source, verify_object_purity  # noqa: E402


EX_KERNEL = ROOT / "examples" / "24_kernel_inti.mhd"
EX_ALLOC = ROOT / "examples" / "25_alokator_atomik.mhd"
EX_FFI = ROOT / "examples" / "26_ffi_c_driver.mhd"
EX_LINKER = ROOT / "examples" / "linker_inti.ld"


C11_HARNESS = r"""
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* ---- 24_kernel_inti.mhd ABI ---- */
typedef struct __attribute__((packed)) {
    uint32_t sihir;
    uint32_t arsitektur;
    uint32_t panjang_kepala;
    uint32_t cek_jumlah;
    uint16_t tag_akhir_jenis;
    uint16_t tag_akhir_bendera;
    uint32_t tag_akhir_ukuran;
} KepalaMultiboot2;

typedef struct __attribute__((packed)) {
    uint16_t batas_bawah;
    uint16_t basis_bawah;
    uint8_t basis_tengah;
    uint8_t akses;
    uint8_t granularitas;
    uint8_t basis_atas;
} EntriGDT;

typedef struct __attribute__((packed)) {
    uint16_t offset_bawah;
    uint16_t selektor;
    uint8_t ist;
    uint8_t atribut;
    uint16_t offset_tengah;
    uint32_t offset_atas;
    uint32_t cadangan;
} GerbangIDT;

typedef struct {
    uint64_t hadir : 1;
    uint64_t tulis : 1;
    uint64_t pengguna : 1;
    uint64_t tulis_tembus : 1;
    uint64_t tanpa_cache : 1;
    uint64_t diakses : 1;
    uint64_t kotor : 1;
    uint64_t besar : 1;
    uint64_t global : 1;
    uint64_t tersedia : 3;
    uint64_t alamat : 40;
    uint64_t cadangan : 11;
    uint64_t tanpa_eksekusi : 1;
} EntriHalaman;

_Static_assert(sizeof(KepalaMultiboot2) == 24, "MB2 24B");
_Static_assert(sizeof(EntriGDT) == 8, "GDT 8B");
_Static_assert(sizeof(GerbangIDT) == 16, "IDT 16B");
_Static_assert(sizeof(EntriHalaman) == 8, "PTE 8B");

extern const KepalaMultiboot2 KEPALA_MB2;
extern uint32_t cek_checksum_mb2(void);
extern EntriGDT buat_entri_gdt(uint32_t basis, uint32_t batas, uint8_t akses, uint8_t bendera);
extern GerbangIDT buat_gerbang_idt(uint64_t alamat, uint16_t selektor, uint8_t atribut, uint8_t ist);
extern EntriHalaman buat_entri_halaman(uint64_t alamat_fisik, bool tulis, bool pengguna, bool tanpa_eksekusi);
extern void vga_tulis_ke_buffer(volatile uint16_t* buf, uint32_t baris, uint32_t kolom, uint8_t ch, uint8_t warna);
extern size_t vga_tulis_pesan(volatile uint16_t* buf, uint32_t baris, uint32_t kolom, const uint8_t* pesan, size_t panjang, uint8_t warna);

/* ---- 25_alokator_atomik.mhd ABI ---- */
enum GalatAlokasi {
    GALAT_HABIS_MEMORI = 1,
    GALAT_SEJAJAR_TIDAK_VALID = 2,
    GALAT_PENUH = 3,
};

typedef struct {
    bool ok;
    union {
        uint8_t* nilai;
        int32_t galat;
    };
} HasilPtr;

typedef struct {
    bool ok;
    union {
        size_t nilai;
        int32_t galat;
    };
} HasilSize;

typedef struct {
    uint64_t nilai;
    bool ada;
} OpsiU64;

typedef struct {
    size_t awal;
    size_t akhir;
    size_t berikut;
    size_t jumlah_alokasi;
} AlokatorDorong;

typedef struct {
    size_t dasar;
    uint64_t peta_bit;
    size_t kapasitas;
} AlokatorLempeng;

typedef struct {
    uint64_t tiket;
    uint64_t dilayani;
} KunciPutar;

typedef struct {
    uint64_t data[64];
    size_t kepala;
    size_t ekor;
    size_t jumlah;
} PenyanggaCincin;

extern void dorong_inisialisasi(AlokatorDorong* a, size_t awal, size_t ukuran_byte);
extern HasilPtr alokasi_dorong(AlokatorDorong* a, size_t ukuran_byte, size_t sejajar_byte);
extern void dorong_reset(AlokatorDorong* a);

extern void lempeng_inisialisasi(AlokatorLempeng* s, size_t dasar, size_t kapasitas);
extern HasilPtr lempeng_alokasi(AlokatorLempeng* s);
extern bool lempeng_bebas(AlokatorLempeng* s, uint8_t* ptr);

extern void kunci_inisialisasi(KunciPutar* k);
extern void kunci_ambil(KunciPutar* k);
extern void kunci_lepas(KunciPutar* k);

extern void cincin_inisialisasi(PenyanggaCincin* r);
extern HasilSize cincin_dorong(PenyanggaCincin* r, uint64_t nilai);
extern OpsiU64 cincin_ambil(PenyanggaCincin* r);

extern uint32_t uji_tunda_lifo(uint32_t* log);

/* ---- 26_ffi_c_driver.mhd ABI (dua arah!) ---- */
static uint32_t g_regs[64];

uint32_t fw_baca_register(uint32_t alamat) {
    return g_regs[alamat & 63U];
}

void fw_tulis_register(uint32_t alamat, uint32_t nilai) {
    g_regs[alamat & 63U] = nilai;
}

uint64_t fw_jumlahkan(uint64_t a, uint64_t b) {
    return a + b;
}

extern uint32_t driver_inisialisasi_perangkat(uint32_t reg_ctrl, uint32_t reg_status);
extern uint64_t driver_hitung_via_fw(uint64_t a, uint64_t b);
extern uint64_t driver_panggil_syscall(size_t nomor, uint64_t a, uint64_t b);
extern uint64_t driver_terapkan_callback(uint64_t (*cb)(uint64_t, uint64_t), uint64_t x, uint64_t y);

static uint64_t c_callback_fn(uint64_t x, uint64_t y) {
    return x * y + 100ULL;
}

/* ---- Thread worker untuk uji KunciPutar ---- */
typedef struct {
    KunciPutar* kunci;
    volatile uint64_t* penghitung;
    uint64_t iterasi;
} ArgThread;

static void* pekerja_kunci(void* arg) {
    ArgThread* a = (ArgThread*)arg;
    for (uint64_t i = 0; i < a->iterasi; ++i) {
        kunci_ambil(a->kunci);
        *(a->penghitung) = *(a->penghitung) + 1ULL;
        kunci_lepas(a->kunci);
    }
    return NULL;
}

int main(void) {
    /* 1. Multiboot2, GDT, IDT, PTE */
    assert(KEPALA_MB2.sihir == 0xE85250D6U);
    assert(KEPALA_MB2.arsitektur == 0U);
    assert(KEPALA_MB2.panjang_kepala == 24U);
    assert(cek_checksum_mb2() == 0U);
    assert((uint32_t)(KEPALA_MB2.sihir + KEPALA_MB2.arsitektur + KEPALA_MB2.panjang_kepala + KEPALA_MB2.cek_jumlah) == 0U);

    EntriGDT gdt = buat_entri_gdt(0x12345678U, 0xABCDEU, 0x9AU, 0xC0U);
    assert(gdt.batas_bawah == 0xBCDEU);
    assert(gdt.basis_bawah == 0x5678U);
    assert(gdt.basis_tengah == 0x34U);
    assert(gdt.akses == 0x9AU);
    assert(gdt.granularitas == 0xCAU);
    assert(gdt.basis_atas == 0x12U);

    GerbangIDT idt = buat_gerbang_idt(0xFFFF800012345678ULL, 0x0008U, 0x8EU, 0x01U);
    assert(idt.offset_bawah == 0x5678U);
    assert(idt.selektor == 0x0008U);
    assert(idt.ist == 0x01U);
    assert(idt.atribut == 0x8EU);
    assert(idt.offset_tengah == 0x1234U);
    assert(idt.offset_atas == 0xFFFF8000U);
    assert(idt.cadangan == 0U);

    EntriHalaman pte = buat_entri_halaman(0x0000000123456000ULL, true, false, true);
    assert(pte.hadir == 1ULL);
    assert(pte.tulis == 1ULL);
    assert(pte.pengguna == 0ULL);
    assert(pte.alamat == 0x000123456ULL);
    assert(pte.tanpa_eksekusi == 1ULL);
    uint64_t pte_raw = 0;
    memcpy(&pte_raw, &pte, sizeof(pte_raw));
    uint64_t expected_raw = 1ULL | (1ULL << 1) | (0x000123456ULL << 12) | (1ULL << 63);
    assert(pte_raw == expected_raw);

    /* 2. VGA MMIO simulasi */
    volatile uint16_t vga_buf[25 * 80];
    for (size_t i = 0; i < 25 * 80; ++i) vga_buf[i] = 0;
    vga_tulis_ke_buffer(vga_buf, 0, 0, 'M', 0x0F);
    assert(vga_buf[0] == 0x0F4DU);
    const uint8_t msg[] = "MOHEDE";
    size_t n_written = vga_tulis_pesan(vga_buf, 2, 5, msg, 6, 0x1E);
    assert(n_written == 6U);
    assert(vga_buf[2 * 80 + 5] == 0x1E4DU);
    assert(vga_buf[2 * 80 + 10] == 0x1E45U);

    /* 3. Bump Allocator: sejajar 16/64/4096, OOM, reset */
    static _Alignas(4096) uint8_t arena_mem[16384];
    AlokatorDorong dorong;
    dorong_inisialisasi(&dorong, (size_t)(uintptr_t)arena_mem, sizeof(arena_mem));

    HasilPtr bad_al = alokasi_dorong(&dorong, 16, 3);
    assert(!bad_al.ok && bad_al.galat == GALAT_SEJAJAR_TIDAK_VALID);

    HasilPtr p1 = alokasi_dorong(&dorong, 13, 16);
    assert(p1.ok && (((uintptr_t)p1.nilai & 15U) == 0U));
    HasilPtr p2 = alokasi_dorong(&dorong, 25, 64);
    assert(p2.ok && (((uintptr_t)p2.nilai & 63U) == 0U) && p2.nilai > p1.nilai);
    HasilPtr p3 = alokasi_dorong(&dorong, 128, 4096);
    assert(p3.ok && (((uintptr_t)p3.nilai & 4095U) == 0U));
    HasilPtr oom = alokasi_dorong(&dorong, 65536, 16);
    assert(!oom.ok && oom.galat == GALAT_HABIS_MEMORI);
    /* Uji guard pos > batas tidak menyebabkan underflow trap pada mode --aman */
    dorong.berikut = dorong.akhir + 16U;
    HasilPtr over = alokasi_dorong(&dorong, 16, 16);
    assert(!over.ok && over.galat == GALAT_HABIS_MEMORI);
    dorong_reset(&dorong);
    assert(dorong.jumlah_alokasi == 0U);
    HasilPtr p4 = alokasi_dorong(&dorong, 32, 16);
    assert(p4.ok && p4.nilai == arena_mem);

    /* 4. Slab Allocator: alokasi, OOM, bebas, guna ulang */
    static _Alignas(64) uint8_t slab_mem[64 * 4];
    AlokatorLempeng lempeng;
    lempeng_inisialisasi(&lempeng, (size_t)(uintptr_t)slab_mem, 4);
    uint8_t* slots[4];
    for (int i = 0; i < 4; ++i) {
        HasilPtr hs = lempeng_alokasi(&lempeng);
        assert(hs.ok);
        slots[i] = hs.nilai;
        assert(slots[i] == slab_mem + (size_t)i * 64U);
    }
    HasilPtr hs_oom = lempeng_alokasi(&lempeng);
    assert(!hs_oom.ok && hs_oom.galat == GALAT_HABIS_MEMORI);
    assert(lempeng_bebas(&lempeng, slots[1]) == true);
    assert(lempeng_bebas(&lempeng, slots[1]) == false); /* double free ditolak */
    HasilPtr hs_reuse = lempeng_alokasi(&lempeng);
    assert(hs_reuse.ok && hs_reuse.nilai == slots[1]);

    /* 5. Atomic Ticket Spinlock: 4 thread x 100.000 = 400.000 */
    KunciPutar kunci;
    kunci_inisialisasi(&kunci);
    volatile uint64_t penghitung = 0;
    pthread_t th[4];
    ArgThread targs[4];
    for (int i = 0; i < 4; ++i) {
        targs[i].kunci = &kunci;
        targs[i].penghitung = &penghitung;
        targs[i].iterasi = 100000ULL;
        int rc = pthread_create(&th[i], NULL, pekerja_kunci, &targs[i]);
        assert(rc == 0);
    }
    for (int i = 0; i < 4; ++i) {
        pthread_join(th[i], NULL);
    }
    assert(penghitung == 400000ULL);

    /* 6. tunda LIFO [3, 2, 1] */
    uint32_t tlog[4] = {0, 0, 0, 0};
    uint32_t tcnt = uji_tunda_lifo(tlog);
    assert(tcnt == 3U);
    assert(tlog[0] == 3U && tlog[1] == 2U && tlog[2] == 1U);

    /* 7. SPSC Ring Buffer FIFO + penuh/kosong */
    PenyanggaCincin cincin;
    cincin_inisialisasi(&cincin);
    OpsiU64 empty_pop = cincin_ambil(&cincin);
    assert(!empty_pop.ada);
    for (uint64_t i = 0; i < 64; ++i) {
        HasilSize hr = cincin_dorong(&cincin, 100ULL + i);
        assert(hr.ok && hr.nilai == (size_t)(i + 1));
    }
    HasilSize hr_full = cincin_dorong(&cincin, 999ULL);
    assert(!hr_full.ok && hr_full.galat == GALAT_PENUH);
    for (uint64_t i = 0; i < 64; ++i) {
        OpsiU64 op = cincin_ambil(&cincin);
        assert(op.ada && op.nilai == 100ULL + i);
    }
    assert(!cincin_ambil(&cincin).ada);

    /* 8. FFI C ABI dua arah & tabel pointer fungsi */
    memset(g_regs, 0, sizeof(g_regs));
    g_regs[0x14] = 0x000000A5U;
    uint32_t dev_res = driver_inisialisasi_perangkat(0x10U, 0x14U);
    assert(dev_res == 0x800000A5U);
    assert(g_regs[0x10] == 0x800000A5U);
    assert(driver_hitung_via_fw(15ULL, 27ULL) == 84ULL);
    assert(driver_panggil_syscall(0, 20ULL, 7ULL) == 27ULL);
    assert(driver_panggil_syscall(1, 20ULL, 7ULL) == 13ULL);
    assert(driver_panggil_syscall(2, 20ULL, 7ULL) == 140ULL);
    assert(driver_panggil_syscall(3, 20ULL, 7ULL) == (20ULL ^ 7ULL));
    assert(driver_panggil_syscall(99, 1ULL, 2ULL) == 0ULL);
    assert(driver_terapkan_callback(c_callback_fn, 6ULL, 7ULL) == 142ULL);

    printf("C11_OS_RUNTIME_OK counter=%llu mb2_chk=%u lifo=%u,%u,%u\n",
           (unsigned long long)penghitung,
           (unsigned)cek_checksum_mb2(),
           (unsigned)tlog[0], (unsigned)tlog[1], (unsigned)tlog[2]);
    return 0;
}
"""


class TestV30OSRuntime(unittest.TestCase):
    # ------------------------------------------------------------ 1. Purity Audit
    def test_kernel_and_allocator_object_purity(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # 1a. 24_kernel_inti.mhd -> 0 undefined, 0 SSE, 0 RTTI/Exc, .multiboot2, out + hlt
            k_obj = tdir / "24_kernel_inti.o"
            k_res = compile_inti_source(
                EX_KERNEL.read_text(encoding="utf-8"),
                str(EX_KERNEL), k_obj, fmt="objek", safety_mode="aman",
            )
            self.assertTrue(k_res.ok, f"24_kernel_inti gagal: {k_res.diagnostics} {k_res.compiler_stderr}")
            self.assertEqual(k_res.compiler_stderr, "", f"Peringatan compiler: {k_res.compiler_stderr}")
            k_pur = verify_object_purity(k_obj)
            self.assertEqual(k_pur.undefined_symbols, [], f"nm -u kernel: {k_pur.undefined_symbols}")
            self.assertEqual(k_pur.sse_instructions, [], f"SSE kernel: {k_pur.sse_instructions}")
            self.assertEqual(k_pur.exception_rtti_symbols, [], f"Exc/RTTI kernel: {k_pur.exception_rtti_symbols}")
            self.assertTrue(k_pur.is_pure)
            self.assertTrue(any(".multiboot2" in s for s in k_pur.sections), k_pur.sections)
            self.assertRegex(k_pur.disassembly, r"\bout\s+dx\s*,\s*al\b")
            self.assertRegex(k_pur.disassembly, r"\bhlt\b")

            # 1b. 25_alokator_atomik.mhd -> 0 undefined, 0 SSE, 0 RTTI/Exc, lock + pause
            a_obj = tdir / "25_alokator_atomik.o"
            a_res = compile_inti_source(
                EX_ALLOC.read_text(encoding="utf-8"),
                str(EX_ALLOC), a_obj, fmt="objek", safety_mode="aman",
            )
            self.assertTrue(a_res.ok, f"25_alokator_atomik gagal: {a_res.diagnostics} {a_res.compiler_stderr}")
            self.assertEqual(a_res.compiler_stderr, "", f"Peringatan compiler: {a_res.compiler_stderr}")
            a_pur = verify_object_purity(a_obj)
            self.assertEqual(a_pur.undefined_symbols, [], f"nm -u alloc: {a_pur.undefined_symbols}")
            self.assertEqual(a_pur.sse_instructions, [], f"SSE alloc: {a_pur.sse_instructions}")
            self.assertEqual(a_pur.exception_rtti_symbols, [], f"Exc/RTTI alloc: {a_pur.exception_rtti_symbols}")
            self.assertTrue(a_pur.is_pure)
            self.assertRegex(a_pur.disassembly, r"\block\b")
            self.assertRegex(a_pur.disassembly, r"\bpause\b")

            # 1c. 26_ffi_c_driver.mhd -> only declared extern "C" symbols
            f_obj = tdir / "26_ffi_c_driver.o"
            f_res = compile_inti_source(
                EX_FFI.read_text(encoding="utf-8"),
                str(EX_FFI), f_obj, fmt="objek", safety_mode="aman",
            )
            self.assertTrue(f_res.ok, f"26_ffi_c_driver gagal: {f_res.diagnostics} {f_res.compiler_stderr}")
            self.assertEqual(f_res.compiler_stderr, "", f"Peringatan compiler: {f_res.compiler_stderr}")
            f_pur = verify_object_purity(
                f_obj,
                allowed_externs={"fw_baca_register", "fw_tulis_register", "fw_jumlahkan"},
            )
            self.assertTrue(f_pur.is_pure, f"FFI object not pure: {f_pur}")

    # ------------------------------------------------------------ 2. Live C11 ABI + 4-Thread Spinlock
    def test_live_c11_abi_and_multithreaded_spinlock(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            k_obj = tdir / "24_kernel_inti.o"
            a_obj = tdir / "25_alokator_atomik.o"
            f_obj = tdir / "26_ffi_c_driver.o"

            for src_path, out_obj in ((EX_KERNEL, k_obj), (EX_ALLOC, a_obj), (EX_FFI, f_obj)):
                res = compile_inti_source(
                    src_path.read_text(encoding="utf-8"),
                    str(src_path), out_obj, fmt="objek", safety_mode="aman",
                )
                self.assertTrue(res.ok, f"{src_path.name} gagal: {res.diagnostics} {res.compiler_stderr}")

            if sys.platform.startswith("linux"):
                # Hanya objek uji yang ditautkan dengan CRT Linux. Biarkan CRT
                # menyediakan _start, tanpa mengubah titik masuk kernel produksi.
                subprocess.run(["objcopy", "--redefine-sym", "_start=mohede_kernel_start",
                                str(k_obj)], check=True, timeout=30)

            harness_c = tdir / "os_harness.c"
            harness_c.write_text(C11_HARNESS, encoding="utf-8")
            exe = tdir / ("os_harness.exe" if os.name == "nt" else "os_harness")

            link = subprocess.run(
                ["gcc", "-O2", "-Wall", "-Wextra", "-pthread",
                 str(harness_c), str(k_obj), str(a_obj), str(f_obj), "-o", str(exe)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(link.returncode, 0, f"gcc link gagal:\n{link.stderr}")
            self.assertEqual(link.stderr.strip(), "", f"gcc warning:\n{link.stderr}")

            run = subprocess.run(
                [str(exe)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(run.returncode, 0, f"C11 harness gagal:\nstdout={run.stdout}\nstderr={run.stderr}")
            self.assertIn("C11_OS_RUNTIME_OK", run.stdout)
            self.assertIn("counter=400000", run.stdout)
            self.assertIn("mb2_chk=0", run.stdout)
            self.assertIn("lifo=3,2,1", run.stdout)

    # ------------------------------------------------------------ 3. Flat Bare-Metal .bin + Linker Script
    def test_flat_baremetal_binary_with_linker_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_path = Path(tmp) / "kernel_inti.bin"
            res = compile_inti_source(
                EX_KERNEL.read_text(encoding="utf-8"),
                str(EX_KERNEL),
                bin_path,
                fmt="biner",
                target="x86_64-bebas",
                safety_mode="kecil",
                linker_script=EX_LINKER,
            )
            self.assertTrue(res.ok, f"Build flat .bin gagal: {res.compiler_stderr}")
            self.assertTrue(bin_path.is_file())
            raw = bin_path.read_bytes()
            self.assertGreater(len(raw), 64)
            # Multiboot2 magic 0xE85250D6 (little-endian: D6 50 52 E8) pada awal biner
            self.assertEqual(raw[:4], b"\xd6\x50\x52\xe8", f"Header Multiboot2 tidak di offset 0: {raw[:16].hex()}")
            # Pastikan terdapat kode mesin non-nol setelah header
            self.assertTrue(any(b != 0 for b in raw[24:]), "Biner datar tidak mengandung kode mesin non-nol")


if __name__ == "__main__":
    unittest.main()

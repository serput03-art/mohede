/* Skrip Linker Bare-Metal x86-64 untuk Mohede v3.0.0 (profil inti)
 *
 * Menempatkan header Multiboot2 di awal citra kernel (sejajar 8 byte)
 * agar ditemukan bootloader GRUB/Limine dalam 32 KiB pertama, diikuti
 * .text, .rodata/.rdata, .data, dan .bss pada batas halaman 4 KiB.
 */

ENTRY(_start)

SECTIONS
{
    . = 0x100000;

    .multiboot2 ALIGN(8) : {
        KEEP(*(.multiboot2))
    }

    .text ALIGN(4K) : {
        *(.text .text.*)
    }

    .rodata ALIGN(4K) : {
        *(.rodata .rodata.* .rdata .rdata.*)
    }

    .data ALIGN(4K) : {
        *(.data .data.*)
    }

    .bss ALIGN(4K) : {
        *(COMMON)
        *(.bss .bss.*)
    }

    /DISCARD/ : {
        *(.eh_frame*)
        *(.comment)
        *(.note*)
        *(.rdata$zzz)
        *(.pdata)
        *(.xdata)
    }
}

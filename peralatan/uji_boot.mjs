// Pengujian opsional dengan v86. Jalankan dari root sumber setelah mohede inti.
// Argumen direktori berisi package/build/ hasil npm pack v86, seabios.bin dan vgabios.bin.
import fs from "node:fs";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {setTimeout as tunggu} from "node:timers/promises";

const sumber = path.resolve(process.argv[2] || ".mohede_build/boot-v86");
const pustaka = path.join(sumber, "package", "build");
const {V86} = await import(pathToFileURL(path.join(pustaka, "libv86.mjs")));
const sektor = fs.readFileSync("dist/inti.img");
if (sektor.length !== 512 || sektor.readUInt16LE(510) !== 0xaa55) {
    throw Error("Sektor boot tidak valid");
}

const disk = new Uint8Array(1440 * 1024);
disk.set(sektor);
const vm = new V86({
    wasm_path: path.join(pustaka, "v86.wasm"),
    bios: {url: path.join(sumber, "seabios.bin")},
    vga_bios: {url: path.join(sumber, "vgabios.bin")},
    fda: {buffer: disk.buffer},
    memory_size: 16 << 20,
    boot_order: 0x321,
    autostart: true,
    disable_audio: true,
});

async function cek(teks, tombol) {
    if (tombol) vm.keyboard_send_scancodes([tombol, tombol | 0x80]);
    await tunggu(200);
    if (!await vm.wait_until_vga_screen_contains(teks, {timeout_msec: 10000})) {
        throw Error("Teks tidak muncul di VGA: " + teks);
    }
    console.log("VGA OK", teks);
}

try {
    await cek("Mohede / Inti 01");
    await cek("Ya'ahowu!", 0x23); // h
    await cek("Mohede / Tekan h", 0x2e); // c
    if (vm.screen_adapter.get_text_screen().join("\n").includes("Ya'ahowu!")) {
        throw Error("Layar belum bersih");
    }
    await cek("Sampai jumpa.", 0x10); // q
    fs.writeFileSync("dist/inti-floppy.img", disk);
} finally {
    await vm.destroy();
}

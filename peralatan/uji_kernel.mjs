// Pengujian disket virtual di v86. Tidak memerlukan drive fisik.
import fs from "node:fs";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {setTimeout as jeda} from "node:timers/promises";
import assert from "node:assert/strict";

const root = path.resolve(process.argv[2] || ".mohede_build/boot-v86");
const build = path.join(root, "package", "build");
const {V86} = await import(pathToFileURL(path.join(build, "libv86.mjs")));
const disk = new Uint8Array(fs.readFileSync(process.argv[3] || "dist/sistem.img"));
assert.equal(disk.length, 1474560);
const vm = new V86({
    wasm_path: path.join(build, "v86.wasm"),
    bios: {url: path.join(root, "seabios.bin")},
    vga_bios: {url: path.join(root, "vgabios.bin")},
    fda: {buffer: disk.buffer}, boot_order: 0x321,
    memory_size: 16 << 20, autostart: true, disable_audio: true,
});
await new Promise(resolve => vm.add_listener("emulator-ready", resolve));
const layar = () => vm.screen_adapter.get_text_screen().map(s => s.trimEnd()).join("\n");
const tabel = "..1234567890-=..qwertyuiop[]\n.asdfghjkl;'".padEnd(44, ".") + "zxcvbnm,./... ";
async function uji(teks, perintah = "") {
    if (perintah) {
        for (const c of perintah + "\n") {
            const sc = tabel.indexOf(c);
            assert(sc > 0);
            vm.keyboard_send_scancodes([sc, sc | 128]);
            await jeda(20);
        }
    }
    const sesuai = () => {
        const s = layar();
        if (!perintah) return s.includes(teks);
        if (perintah === "bersih") return s.startsWith("mhd>") && !s.includes("bersih");
        const riwayat = "mhd> " + perintah + "\n";
        const pos = s.lastIndexOf(riwayat);
        return pos >= 0 && s.slice(pos + riwayat.length).includes(teks);
    };
    for (let i=0; i<120 && !sesuai(); i++) await jeda(50);
    assert(sesuai(), teks);
    await jeda(80);
    console.log("OK", perintah || "boot", teks);
}
try {
    await uji("Selamat datang di Mohede");
    await uji("Yaahowu dari kernel Mohede!", "halo");
    await uji("giliran tugas status", "waktu");
    assert.match(layar(), /[1-9]\d* giliran tugas status/);
    await uji("64 halaman bebas", "memori");
    await uji("OK", "simpan nia yaahowu");
    await uji("63 halaman bebas", "memori");
    await uji("mhd>", "bersih");
    await uji("OK", "tambah nia niha");
    await uji("mhd>", "bersih");
    assert(!layar().includes("Selamat datang"));
    await uji("yaahowuniha", "baca nia");
    await uji("OK", "hapus nia");
    await uji("Tidak ditemukan", "baca nia");
    await uji("64 halaman bebas", "memori");
    await uji("Tidak ditemukan", "simpan abcdefghijklmnop x");
    await uji("64 halaman bebas", "memori");
    for (let i = 0; i < 64; ++i) await uji("OK", "simpan f" + i + " isi" + i);
    await uji("0 halaman bebas", "memori");
    await uji("RAM penuh", "simpan ekstra halo");
    await uji("isi0", "baca f0");
    await uji("isi63", "baca f63");
    await uji("OK", "hapus f32");
    await uji("1 halaman bebas", "memori");
    await uji("OK", "simpan ekstra halo");
    await uji("halo", "baca ekstra");
    await uji("Sistem berhenti.", "henti");
} catch (e) {
    console.error(layar());
    throw e;
} finally {
    await vm.destroy();
}

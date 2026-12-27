#!/usr/bin/env node
// Driver bootstrap saja. Lexer, parser dan pembangkit kode ada di kompiler.mhd.
"use strict";
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const {randomUUID} = require("node:crypto");
const root = path.resolve(__dirname, "..");
const compiler = path.join(root, "mohede_mandiri", "kompiler.mhd");
const benih = path.join(root, "mohede_mandiri", "benih.cjs");
const vm = process.platform === "win32" ? "mohede.exe" : "mohede";
const candidates = [path.join(root, "bin", vm), path.join(root, vm)];
if (path.basename(path.dirname(root)) === "share" && path.basename(root) === "mohede") {
  candidates.push(path.resolve(root, "..", "..", "bin", vm));
}
const native = candidates.find(f => fs.statSync(f, {throwIfNoEntry: false})?.isFile());

function proses(cmd, args, input) {
  const result = spawnSync(cmd, args, {
    input, encoding: "utf8", maxBuffer: 64 * 1024 * 1024, timeout: 120000,
    env: {...process.env, PYTHONUTF8: "1"}, windowsHide: true
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw Error(result.stderr.trim() || "Kompilasi gagal.");
  return result.stdout.replace(/\r\n/g, "\n");
}

function utama(args) {
  let uji = false, dariBenih = false, source, output;
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--uji") uji = true;
    else if (arg === "--benih") dariBenih = true;
    else if (arg === "-o" || arg === "--output") {
      if (!args[++i]) throw Error("Tujuan -o belum diberikan.");
      output = path.resolve(args[i]);
    } else if (arg.startsWith("-") || source) throw Error("Argumen tidak dikenal: " + arg);
    else source = path.resolve(arg);
  }
  if (source && !/\.(mhd|ns)$/i.test(source)) throw Error("Sumber harus .mhd atau .ns.");
  output ??= source ? source.replace(/\.(mhd|ns)$/i, ".cjs") : path.resolve("bin/kompiler.cjs");
  const cocok = file => process.platform === "win32" ?
    output.toLowerCase() === file.toLowerCase() : output === file;
  if (!/\.cjs$/i.test(output) || cocok(__filename)) throw Error("Gunakan tujuan .cjs baru.");
  if (cocok(benih) && (source || !uji)) {
    throw Error("Benih hanya boleh diganti lewat kompilasi ulang kompiler dengan --uji.");
  }
  if (source && !fs.statSync(source).isFile()) throw Error("Sumber harus berupa berkas.");

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "mohede-"));
  const tempOutput = output + "." + randomUUID() + ".tmp";
  try {
    let seed = [process.execPath, [benih]];
    if (!dariBenih && native) {
      seed = [native, ["--tanpa-python", "run", compiler]];
    } else if (!dariBenih && process.env.MOHEDE_PYTHON) {
      seed = [process.env.MOHEDE_PYTHON, [path.join(root, "mohede.py"), "run", "--interpret", compiler]];
    }
    const first = proses(...seed, compiler + "\n");
    const stage = path.join(tmp, "kompiler.cjs");
    fs.writeFileSync(stage, first);
    proses(process.execPath, ["--check", stage]);
    if (uji) {
      const second = proses(process.execPath, [stage], compiler + "\n");
      if (second !== first) throw Error("Generasi pertama dan kedua berbeda.");
      fs.writeFileSync(stage, second);
      console.log("Dua generasi identik (" + Buffer.byteLength(second) + " byte UTF-8, LF).");
    }
    const code = source ? proses(process.execPath, [stage], source + "\n") : first;
    // Periksa tanpa mengeksekusi program pengguna. Terbitkan hanya bila valid.
    proses(process.execPath, ["--check", "-"], code);
    fs.mkdirSync(path.dirname(output), {recursive: true});
    fs.writeFileSync(tempOutput, code, {flag: "wx"});
    fs.renameSync(tempOutput, output);
    console.log("Hasil mandiri: " + output);
  } finally {
    fs.rmSync(tempOutput, {force: true});
    fs.rmSync(tmp, {recursive: true, force: true});
  }
}

try { utama(process.argv.slice(2)); }
catch (err) { console.error("Gagal membangun: " + err.message); process.exitCode = 1; }

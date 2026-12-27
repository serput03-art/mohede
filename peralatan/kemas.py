"""Buat arsip sumber dan, dari Windows x64, ZIP portabel setelah build CLI."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSI = json.loads((ROOT / "vscode-mohede/package.json").read_text("utf-8"))["version"]
NAMA = f"mohede-{VERSI}"


def sumber():
    # Jangan ikutkan database, status runtime, output tes, atau proyek pengguna.
    for name in ("README.md", "CONTRIBUTING.md", "docs/mandiri.md", "peralatan/mandiri.cjs", "mohede.py", "pasang.sh", "pasang.ps1",
                 "jalan.kode.cmd", "mohede.cmd", "mohede.bat", "peralatan/kemas.py",
                 "peralatan/uji_boot.mjs", "peralatan/uji_kernel.mjs", "peralatan/uji_lumbung.py", "peralatan/uji_pustaka.py",
                 "peralatan/pulihkan_lumbung.py", "peralatan/vulkan/build.ps1",
                 "peralatan/vulkan/penampil.cpp", "peralatan/vulkan/robot.comp", "HASIL_UJI_2.5.0.md",
                 "HASIL_UJI_2.6.0.md", "HASIL_UJI_3.0.0.md", "HASIL_UJI_3.2.0.md",
                 f"HASIL_UJI_{VERSI}.md", "HASIL_UJI_2.4.0.md",
                 "docs/spesifikasi_mohede_v3_inti.md", "docs/akal.md", "examples/linker_inti.ld",
                 "nusa.py", "nusa.bat",
                 f"vscode-mohede/{NAMA}.vsix", "releases/nusascript-4.2.0-mohede-update.vsix",
                 ".github/workflows/portabel.yml", ".github/workflows/uji-unit.yml",
                 ".github/workflows/docker.yml", "Dockerfile", ".dockerignore",
                 "kontainer/halo.mhd", "kontainer/uji.sh", "docs/docker.md",
                 "docs/linguist.md", "peralatan/statistik.mhd", "peralatan/pasang-mandiri.ps1",
                 "mohede.sh", "tests/mandiri.mhd", "tests/ubah_kompiler.mhd", "tests/mandiri-murni.test.cjs",
                 "tests/dukungan_native.py", "tests/mandiri.test.cjs", ".gitattributes", ".gitignore",
                 "AGENTS.md", "ROADMAP_KALAHKAN_PYTHON.md", "vscode-mohede/LICENSE",
                 "vscode-mohede/.vscodeignore"):
        yield ROOT / name
    for pattern in ("mohede_mandiri/*.mhd", "mohede_mandiri/benih.cjs", "pustaka/*.mhd",
                    "mohede/*.py", "mohede/*.hpp", "nusascript/*.py", "tests/test_*.py", "native_cli/mohede_*.hpp",
                    "mohede/templat/ai/*.mhd", "mohede/templat/ai/README.md",
                    "mohede/gim3d/*.py", "mohede/gim3d/*.js", "mohede/gim3d/LICENSE.three",
                    "mohede/gim3d/android/*.java", "mohede/gim3d/android/**/*.xml",
                    "native_cli/mohede_main.cpp", "native_cli/build_cli.ps1",
                    "examples/**/*.mhd", "examples/paket/*/mohede.toml",
                    "vscode-mohede/*.js", "vscode-mohede/*.json", "vscode-mohede/*.md",
                    "vscode-mohede/images/*.svg", "vscode-mohede/images/*.png",
                    "vscode-mohede/snippets/*.json", "vscode-mohede/syntaxes/*.json"):
        yield from sorted(ROOT.glob(pattern))


def isi(path):
    data = path.read_bytes()
    if path.suffix in (".sh", ".mhd", ".cjs") or path.name == "Dockerfile":
        return data.replace(b"\r\n", b"\n")
    return data


def tambah(tar, tujuan, path):
    data = isi(path)
    info = tarfile.TarInfo(NAMA + "/" + tujuan)
    info.size = len(data)
    info.mode = 0o755 if tujuan in ("pasang.sh", "bin/mohede") else 0o644
    tar.addfile(info, BytesIO(data))


def paket_unix(target, zig):
    # Hanya kemas hasil kompilasi untuk target yang diminta secara eksplisit.
    biner = ROOT / ".mohede_build" / ("mohede-" + target)
    data = biner.read_bytes()
    if target == "x86_64-linux-musl":
        cocok = data.startswith(b"\x7fELF\x02\x01") and data[18:20] == b"\x3e\0"
        label = "linux-x64"
    else:
        cocok = data.startswith(b"\xcf\xfa\xed\xfe\x0c\0\0\x01")
        label = "macos-arm64"
    if not cocok or VERSI.encode() not in data:
        raise RuntimeError(f"Periksa target dan versi {biner}")
    arsip = DIST / f"{NAMA}-{label}.tar.gz"
    with tarfile.open(arsip, "w:gz") as tar:
        tambah(tar, "bin/mohede", biner)
        for path in sumber():
            relatif = path.relative_to(ROOT).as_posix()
            if relatif in ("pasang.sh", "README.md", "HASIL_UJI_2.4.0.md", "HASIL_UJI_2.5.0.md", f"HASIL_UJI_{VERSI}.md") or relatif.startswith(("examples/", "pustaka/", "mohede_mandiri/")) or relatif == "peralatan/mandiri.cjs":
                tambah(tar, relatif, path)
        tambah(tar, "lisensi/zig.txt", zig / "LICENSE")
        for nama in ("libcxx", "libcxxabi", "libunwind"):
            tambah(tar, f"lisensi/{nama}.txt", zig / "lib" / nama / "LICENSE.TXT")
        if label.startswith("linux"):
            tambah(tar, "lisensi/musl.txt", zig / "lib/libc/musl/COPYRIGHT")
    return arsip


def kemas():
    DIST.mkdir(exist_ok=True)
    arsip = DIST / (NAMA + "-sumber.tar.gz")
    with tarfile.open(arsip, "w:gz") as tar:
        for path in sumber():
            tambah(tar, path.relative_to(ROOT).as_posix(), path)
    yield arsip

    if os.name == "nt":
        exe = ROOT / "bin/mohede.exe"
        biner = exe.read_bytes()
        pe = int.from_bytes(biner[60:64], "little")
        if biner[pe:pe+6] != b"PE\0\0\x64\x86":
            raise RuntimeError("Biner Windows x64 diperlukan")
        versi = subprocess.check_output([exe, "versi", "--tanpa-python"], text=True)
        if not versi.startswith(f"Mohede {VERSI} "):
            raise RuntimeError("Versi CLI dan ekstensi berbeda")
        zip_path = DIST / (NAMA + "-windows-x64.zip")
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path in (*sumber(), exe):
                z.writestr(NAMA + "/" + path.relative_to(ROOT).as_posix(), isi(path))
            for nama in ("mohede-vulkan.exe", "penjelajah.m3d"):
                if (DIST / nama).is_file():
                    z.write(DIST / nama, NAMA + "/dist/" + nama)
        yield zip_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, help="direktori toolchain Zig untuk lisensi pustaka")
    parser.add_argument("--target", action="append", default=[],
                        choices=("x86_64-linux-musl", "aarch64-macos"))
    args = parser.parse_args()
    if args.target and not args.zig:
        parser.error("--target memerlukan --zig")
    daftar = list(kemas())
    for target in dict.fromkeys(args.target):
        daftar.append(paket_unix(target, args.zig))
    hasil = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in daftar)
    (DIST / (NAMA + "-SHA256.txt")).write_text(hasil, encoding="ascii", newline="\n")
    print(hasil, end="")

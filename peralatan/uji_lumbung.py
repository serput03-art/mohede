"""Uji kapasitas terpisah. Butuh ruang sementara sedikitnya 2 GiB dan 1 byte."""
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from zlib import crc32
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")
BATAS = 2 * 1024 * 1024 * 1024


def buat(path, ukuran):
    # Dua kunci satu byte. Hitung data pertama per blok agar pemakaian RAM kecil.
    n = ukuran - 12 - 2 * 13 - 2
    blok = b"z" * (1024 * 1024)
    penuh, sisa = divmod(n, len(blok))
    crc = 0
    for _ in range(penuh):
        crc = crc32(blok, crc)
    crc = crc32(blok[:sisa], crc)
    indeks = (pack("<III", 1, n, crc) + b"a"
              + pack("<III", 1, 2, crc32(b"ok")) + b"b")
    with path.open("wb") as f:
        f.write(b"LMB2" + pack("<II", len(indeks), crc32(indeks)) + indeks)
        for _ in range(penuh):
            f.write(blok)
        f.write(blok[:sisa])
        f.write(b"ok")
    assert path.stat().st_size == ukuran


def main():
    with TemporaryDirectory() as folder:
        tempat = Path(folder)
        src = tempat / "batas.mhd"
        src.write_text('tulis Lumbung.jumlah("data.lmb"), Lumbung.baca("data.lmb", "b")', encoding="utf-8")
        for ukuran in (BATAS, BATAS + 1):
            buat(tempat / "data.lmb", ukuran)
            for cmd in ([CLI, "run", "--tanpa-python"], [sys.executable, ROOT / "mohede.py", "run", "--interpret"]):
                p = subprocess.run([*cmd, src], cwd=tempat, capture_output=True, timeout=30)
                if ukuran == BATAS:
                    assert p.returncode == 0 and p.stdout.strip() == b"2 ok", p
                else:
                    assert p.returncode != 0 and b"ukuran" in p.stderr.lower(), p
                print("OK", Path(cmd[0]).name, ukuran, "byte", "diterima" if not p.returncode else "ditolak")


if __name__ == "__main__":
    main()

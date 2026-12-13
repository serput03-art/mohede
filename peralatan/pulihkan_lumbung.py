"""Salin snapshot utuh ke berkas baru dan verifikasi seluruh CRC sebelum publikasi."""
import argparse
import codecs
import os
from pathlib import Path
import shutil
import sys
import tempfile
from zlib import crc32

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mohede import lumbung


def periksa(path):
    with path.open("rb") as f:
        if f.read(4) != b"LMB2":
            return len(lumbung._baca(path))
        tabel = lumbung._indeks(f)
        for offset, panjang, cap in tabel.values():
            f.seek(offset)
            decode = codecs.getincrementaldecoder("utf-8")()
            crc = 0
            while panjang:
                data = lumbung._ambil(f, min(panjang, 1024*1024))
                panjang -= len(data)
                decode.decode(data, final=not panjang)
                crc = crc32(data, crc)
            if cap != crc:
                raise ValueError("CRC nilai tidak cocok")
        return len(tabel)


def salin(asal, tujuan, tertunda=False):
    sumber = Path(str(asal) + ".lock") / "baru" if tertunda else asal
    if tujuan.exists() or tujuan.resolve() == asal.resolve():
        raise ValueError("pilih tujuan baru")
    if not sumber.is_file() or sumber.stat().st_size > lumbung._BATAS:
        raise ValueError("sumber tidak ada atau terlalu besar")
    with tempfile.TemporaryDirectory(dir=tujuan.parent) as td:
        temp = Path(td)/"salinan"
        with sumber.open("rb") as f, temp.open("xb") as g:
            shutil.copyfileobj(f, g, 1024*1024)
            g.flush()
            os.fsync(g.fileno())
        n = periksa(temp)
        # Publikasi tanpa menimpa berkas yang dibuat proses lain saat verifikasi.
        os.link(temp, tujuan)
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asal", type=Path)
    parser.add_argument("tujuan", type=Path)
    parser.add_argument("--tertunda", action="store_true",
                        help="ambil .lock/baru yang mungkin belum dikomit, setelah semua penulis berhenti")
    a = parser.parse_args()
    try:
        n = salin(a.asal, a.tujuan, a.tertunda)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Salinan valid berisi {n} kunci di {a.tujuan}")

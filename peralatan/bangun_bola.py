"""Bangun Mohede FC sebagai HTML dan APK lokal, opsional dengan dua font dari APK pengguna."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


AKAR = Path(__file__).resolve().parents[1]
SUMBER = AKAR / "examples/bola/utama.mhd"
HASIL = AKAR / "dist/MohedeFC"
FONT = {
    "angka": "Numbers-Bold.ttf",
    "judul": "CruyffSansExtended+NotoArabic+NotoThai+NotoVietnamese+MangalHindi-Heavy.otf",
}


def _font(apk, ruang):
    opsi = []
    with ZipFile(apk) as arsip:
        for kunci, nama in FONT.items():
            try:
                info = arsip.getinfo("assets/project/published/fonts/" + nama)
            except KeyError:
                raise ValueError(f"Font {nama} tidak ditemukan dalam APK sumber.") from None
            if info.file_size > 8 * 1024 * 1024:
                raise ValueError(f"Font {nama} melebihi 8 MiB.")
            data = arsip.read(info)
            if data[:4] not in (b"OTTO", b"\x00\x01\x00\x00"):
                raise ValueError(f"Berkas {nama} tidak memiliki header OpenType atau TrueType.")
            jalur = ruang / nama
            jalur.write_bytes(data)
            opsi.extend(("--aset", f"{kunci}={jalur}"))
    return opsi


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sumber-apk", type=Path, metavar="BERKAS",
                        help="Ambil hanya font angka dan judul dari APK FC Mobile lokal.")
    parser.add_argument("--html-saja", action="store_true",
                        help="Hanya bangun HTML, tanpa memerlukan Android SDK atau JDK.")
    args = parser.parse_args(argv)
    target = [("gim3d", HASIL / "MohedeFC.html")]
    if not args.html_saja:
        target.append(("apk", HASIL / "MohedeFC.apk"))
    if args.sumber_apk and any(args.sumber_apk.resolve() == path.resolve() for _, path in target):
        parser.error("Pisahkan berkas sumber dari tujuan build.")
    try:
        with TemporaryDirectory(prefix="mohede-bola-") as ruang:
            aset = _font(args.sumber_apk, Path(ruang)) if args.sumber_apk else []
            for fmt, path in target:
                proses = subprocess.run([sys.executable, AKAR / "mohede.py", "build", SUMBER,
                                         "--format", fmt, "-o", path, *aset])
                if proses.returncode:
                    return proses.returncode
    except (BadZipFile, OSError, ValueError, RuntimeError) as galat:
        parser.error(f"Gagal membangun Mohede FC. {galat}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

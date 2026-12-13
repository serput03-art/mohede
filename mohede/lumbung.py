"""Lumbung 1 dan 2. Kunci dan nilai berupa teks UTF-8. Satu snapshot per berkas."""
from contextlib import contextmanager
from pathlib import Path
from struct import Struct
from zlib import crc32
import os
from bisect import bisect_left

_BULAT = Struct("<I")
_BATAS = 2 * 1024 * 1024 * 1024
_LAMA = 16 * 1024 * 1024
_BARIS = Struct("<III")


def _indeks(f):
    panjang, cap = Struct("<II").unpack(_ambil(f, 8))
    ukuran = os.fstat(f.fileno()).st_size
    if ukuran > _BATAS or panjang > ukuran - 12:
        raise ValueError("ukuran indeks tidak sah")
    buf = _ambil(f, panjang)
    if crc32(buf) != cap:
        raise ValueError("checksum indeks tidak sah")
    posisi, offset, tabel = 0, panjang + 12, {}
    terakhir = None
    while posisi < panjang:
        if posisi + 12 > panjang:
            raise ValueError("indeks terpotong")
        nk, nv, cap = _BARIS.unpack_from(buf, posisi)
        posisi += 12
        if posisi + nk > panjang or offset + nv > ukuran:
            raise ValueError("nilai di luar berkas")
        k = buf[posisi:posisi+nk].decode("utf-8")
        if terakhir is not None and k <= terakhir:
            raise ValueError("urutan indeks tidak sah")
        tabel[k] = (offset, nv, cap)
        posisi += nk
        offset += nv
        terakhir = k
    if offset != ukuran:
        raise ValueError("ukuran isi tidak sah")
    return tabel


def _ambil(f, jumlah):
    buf = f.read(jumlah)
    if len(buf) != jumlah:
        raise ValueError("berkas terpotong")
    return buf


def _nilai(f, entri):
    offset, n, cap = entri
    f.seek(offset)
    buf = _ambil(f, n)
    if crc32(buf) != cap:
        raise ValueError("checksum nilai tidak sah")
    return buf.decode("utf-8")


def _baca(path, nama=None, kunci=None):
    try:
        with path.open("rb") as f:
            if f.read(4) == b"LMB2":
                indeks = _indeks(f)
                if nama == "baca":
                    return {kunci: _nilai(f, indeks[kunci])} if kunci in indeks else {}
                if nama in ("ada", "jumlah", "awalan"):
                    return indeks
                return {k: _nilai(f, v) for k, v in indeks.items()}
            f.seek(0)
            data = f.read(_LAMA + 1)
    except FileNotFoundError:
        return {}
    if (not 8 <= len(data) <= _LAMA or data[:4] != b"LMB1"
            or crc32(data[:-4]) != _BULAT.unpack(data[-4:])[0]):
        raise ValueError("format, ukuran atau checksum tidak sah")
    hasil = {}
    pos, akhir = 4, len(data) - 4

    def teks():
        nonlocal pos
        if pos + 4 > akhir:
            raise ValueError("panjang tidak lengkap")
        n = _BULAT.unpack_from(data, pos)[0]
        pos += 4
        if n > akhir - pos:
            raise ValueError("rekaman terpotong")
        pos += n
        return data[pos-n:pos].decode("utf-8")

    while pos < akhir:
        kunci = teks()
        if kunci in hasil:
            raise ValueError("kunci ganda")
        hasil[kunci] = teks()
    return hasil


@contextmanager
def _kunci(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = Path(str(path) + ".lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise ValueError("penulis lain aktif atau kunci tertinggal") from None
    temp = lock / "baru"
    try:
        yield temp
    finally:
        temp.unlink(missing_ok=True)
        lock.rmdir()


def _simpan(path, temp, tabel, indeks=True):
    baris = [(k.encode(), tabel[k].encode()) for k in sorted(tabel)]
    ukuran = sum(len(k) + len(v) + 8 for k, v in baris) + 8
    indeks = indeks or ukuran > _LAMA
    if ukuran + (4 + 4 * len(baris) if indeks else 0) > _BATAS:
        raise ValueError("batas 2 GiB terlampaui")
    with temp.open("xb") as out:
        if indeks:
            data = bytearray()
            for k, v in baris:
                data.extend(_BARIS.pack(len(k), len(v), crc32(v)))
                data.extend(k)
            out.write(b"LMB2" + _BULAT.pack(len(data)) + _BULAT.pack(crc32(data)))
            out.write(data)
            for _, v in baris:
                out.write(v)
        else:
            data = bytearray(b"LMB1")
            for k, v in baris:
                for s in (k, v):
                    data.extend(_BULAT.pack(len(s)))
                    data.extend(s)
            out.write(data)
            out.write(_BULAT.pack(crc32(data)))
        out.flush()
        os.fsync(out.fileno())
    if os.name == "nt":
        import ctypes
        pindah = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        pindah.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        pindah.restype = ctypes.c_int
        if not pindah(str(temp), str(path), 0x1 | 0x8):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        os.replace(temp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _ubah(tabel, operasi):
    if not isinstance(operasi, list):
        raise ValueError("transaksi membutuhkan daftar operasi")
    for op in operasi:
        if not isinstance(op, list) or not op or not all(isinstance(s, str) for s in op):
            raise ValueError("setiap operasi harus berupa daftar teks")
        if op[0] == "simpan" and len(op) == 3:
            tabel[op[1]] = op[2]
        elif op[0] == "hapus" and len(op) == 2:
            if op[1] not in tabel:
                return False
            del tabel[op[1]]
        elif op[0] == "cocok" and len(op) == 3:
            if tabel.get(op[1]) != op[2]:
                return False
        elif op[0] == "absen" and len(op) == 2:
            if op[1] in tabel:
                return False
        else:
            raise ValueError("operasi transaksi tidak sah")
    return True


def _operasi(nama):
    def jalankan(interp, args, node):
        interp.require_capability("basisdata", node, "mengakses Lumbung")
        if not isinstance(args[0], str) or not args[0] or "\0" in args[0]:
            interp.error("Jalur Lumbung tidak sah", node)
        path = Path(args[0])
        try:
            if nama != "transaksi" and not all(isinstance(a, str) for a in args):
                raise ValueError("argumen wajib teks")
            if nama in ("simpan", "hapus", "transaksi"):
                with _kunci(path) as temp:
                    tabel = _baca(path)
                    operasi = args[1] if nama == "transaksi" else [[nama, *args[1:]]]
                    if not _ubah(tabel, operasi):
                        return False
                    indeks = nama == "transaksi"
                    if not indeks and path.exists():
                        with path.open("rb") as f:
                            indeks = f.read(4) == b"LMB2"
                    _simpan(path, temp, tabel, indeks)
                    return True
            tabel = _baca(path, nama, args[1] if len(args) > 1 else None)
            if nama == "jumlah":
                return len(tabel)
            if nama == "ada":
                return args[1] in tabel
            if nama == "awalan":
                keys = sorted(tabel)
                i = bisect_left(keys, args[1])
                j = i
                while j < len(keys) and keys[j].startswith(args[1]):
                    j += 1
                return keys[i:j]
            return tabel.get(args[1])
        except (ValueError, OSError) as exc:
            interp.error(f"Lumbung.{nama} gagal: {exc}", node)
    return jalankan


def lumbung_members():
    return {n: (_operasi(n), a, a) for n, a in
            (("simpan", 3), ("baca", 2), ("ada", 2), ("hapus", 2), ("jumlah", 1),
             ("transaksi", 2), ("awalan", 2))}

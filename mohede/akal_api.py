"""Antarmuka Akal untuk pemanggil .mhd. Hanya model JSON, tanpa kode terserialisasi."""
import copy
import json
import math
import os
from pathlib import Path
import tempfile

from . import akal_bahasa, akal_klasifikasi
from .akal_agen import agen, cari
from .akal_numerik import FORMAT, bilangan, cek, muat_json

MAKS_BERKAS = 16 * 1024 * 1024


def _mesin(model):
    cek(isinstance(model, dict) and model.get("format") == FORMAT, "format model tidak didukung")
    jenis = model.get("jenis")
    cek(jenis in ("klasifikasi", "bahasa"), "jenis model tidak dikenal")
    mesin = akal_bahasa if jenis == "bahasa" else akal_klasifikasi
    mesin.periksa(model)
    return mesin


def _jalur(jalur):
    cek(isinstance(jalur, str) and jalur.strip(), "jalur model harus teks")
    return Path(jalur)


def _simpan(model, tujuan):
    _mesin(model)
    berkas = _jalur(tujuan)
    isi = json.dumps(model, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    cek(len(isi) <= MAKS_BERKAS, "model melebihi batas 16 MiB")
    nama = None
    try:
        with tempfile.NamedTemporaryFile(dir=berkas.parent, delete=False) as f:
            nama = f.name
            f.write(isi)
            f.flush()
            os.fsync(f.fileno())
        os.replace(nama, berkas)
    except BaseException:
        if nama is not None:
            Path(nama).unlink(missing_ok=True)
        raise
    return True


def _muat(jalur):
    with _jalur(jalur).open("rb") as f:
        isi = f.read(MAKS_BERKAS + 1)
    cek(len(isi) <= MAKS_BERKAS, "model melebihi batas 16 MiB")
    model = muat_json(isi.decode("utf-8"))
    _mesin(model)
    return model


def _kemiripan(a, b):
    cek(isinstance(a, list) and isinstance(b, list) and a and len(a) == len(b)
        and all(map(bilangan, a)) and all(map(bilangan, b)), "dua vektor angka harus sama panjang")
    na, nb = math.hypot(*a), math.hypot(*b)
    cek(na > 0 and nb > 0, "kemiripan tidak terdefinisi untuk vektor nol")
    nilai = math.fsum((x / na) * (y / nb) for x, y in zip(a, b))
    return max(-1.0, min(1.0, nilai))


def _panggil(nama, interp, args, node):
    if nama in ("simpanModel", "muatModel"):
        interp.require_capability("berkas", node, "mengakses berkas model")
        return _simpan(*args) if nama == "simpanModel" else _muat(*args)
    if nama == "cari":
        return cari(*args)
    if nama == "agen":
        return agen(interp, node, *args)
    if nama == "kemiripan":
        return _kemiripan(*args)
    if nama in ("latih", "latihBahasa"):
        mesin = akal_bahasa if nama == "latihBahasa" else akal_klasifikasi
        return mesin.latih(args[0], args[1] if len(args) > 1 else {})
    model, data = args[:2]
    mesin = _mesin(model)
    opsi = args[2] if len(args) > 2 else {}
    if nama == "evaluasi":
        return mesin.evaluasi(model, data)
    if nama == "lanjutLatih":
        return mesin.latih(data, opsi, awal=copy.deepcopy(model))
    if nama == "hasilkan":
        cek(mesin is akal_bahasa, "hasilkan membutuhkan model bahasa")
        return mesin.hasilkan(model, data, opsi)
    cek(mesin is akal_klasifikasi, f"{nama} membutuhkan model klasifikasi")
    if nama == "vektor":
        return mesin.vektor(model, data)
    if nama == "prediksi":
        return mesin.prediksi(model, data)
    raise ValueError("metode tidak dikenal")


def jalankan(nama, interp, args, node):
    try:
        return _panggil(nama, interp, args, node)
    except KeyError as exc:
        interp.error(f"Akal.{nama} kehilangan bidang {exc}", node)
    except (ValueError, TypeError, OSError, ArithmeticError, RecursionError) as exc:
        interp.error(f"Akal.{nama} gagal. {exc}", node)

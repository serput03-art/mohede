"""Klasifikasi teks atau vektor dengan satu lapisan tersembunyi tanh."""
from collections import Counter
import math
import re

from .akal_numerik import (
    Adam, FORMAT, acak, bilangan, bulat, cek, gradien_nol, inisialisasi,
    laju, linear, mundur, periksa_bobot, pilihan, rugi, softmax, tambah,
)


def kata(teks):
    return re.findall(r"\w+", teks.casefold())


def _baris(data):
    cek(isinstance(data, list) and data, "data harus berisi pasangan [masukan, label]")
    for i, entri in enumerate(data, 1):
        cek(isinstance(entri, list) and len(entri) == 2 and
            isinstance(entri[1], str) and entri[1].strip(),
            f"data ke-{i} harus [masukan, label teks]")
    return data


def _bentuk(m):
    f, h, k = m["fitur"], m["lebar"], len(m["kelas"])
    return {"masuk": (h, f), "biasMasuk": (1, h), "keluar": (k, h), "biasKeluar": (1, k)}


def _daftar_teks(x, nama, batas):
    cek(isinstance(x, list) and len(x) <= batas and
        all(isinstance(k, str) and k.strip() for k in x) and len(set(x)) == len(x),
        f"daftar {nama} tidak sah")


def periksa(m):
    n = bulat(m["fitur"], 1, 4096, "fitur")
    bulat(m["lebar"], 1, 256, "lebar")
    _daftar_teks(m["kelas"], "kelas", 512)
    _daftar_teks(m["kata"], "kata", 4096)
    cek(len(m["kelas"]) >= 2, "minimal dua kelas")
    if m["kata"]:
        cek(len(m["kata"]) == n, "panjang kosakata tidak sesuai")
    else:
        for k in ("rata", "skala"):
            cek(isinstance(m[k], list) and len(m[k]) == n and all(map(bilangan, m[k])),
                f"{k} tidak sah")
        cek(all(v >= 1e-12 for v in m["skala"]), "skala tidak sah")
    periksa_bobot(m["bobot"], _bentuk(m))


def _vektor(x, n):
    cek(isinstance(x, list) and len(x) == n and all(map(bilangan, x)),
        f"masukan harus berupa vektor {n} angka hingga dengan nilai absolut maksimal 1e12")


def _fitur(m, x):
    if m["kata"]:
        cek(isinstance(x, str), "model teks memerlukan masukan teks")
        frek = Counter(kata(x))
        v = [math.log1p(frek[k]) for k in m["kata"]]
        norma = math.sqrt(sum(a * a for a in v)) or 1.0
        return [a / norma for a in v]
    _vektor(x, m["fitur"])
    return [(a - b) / s for a, b, s in zip(x, m["rata"], m["skala"])]


def _arsitektur(data, opsi):
    kelas = sorted({k for _, k in data})
    cek(2 <= len(kelas) <= 512, "perlu 2 sampai 512 kelas berbeda")
    m = {"format": FORMAT, "jenis": "klasifikasi", "kelas": kelas, "kata": [],
         "lebar": bulat(opsi.get("lebar", 12), 1, 256, "lebar")}
    pertama = data[0][0]
    if isinstance(pertama, str):
        frek = Counter()
        for teks, _ in data:
            cek(isinstance(teks, str), "semua masukan model teks harus berupa teks")
            token = kata(teks)
            cek(token, "teks latih perlu sedikitnya satu kata")
            frek.update(token)
        m["kata"] = [k for k, _ in frek.most_common(4096)]
        m["fitur"] = len(m["kata"])
    else:
        cek(isinstance(pertama, list), "masukan harus teks atau daftar angka")
        n = m["fitur"] = bulat(len(pertama), 1, 4096, "jumlah fitur")
        for x, _ in data:
            _vektor(x, n)
        rata, skala = [], []
        for j in range(n):
            mu = math.fsum(x[j] for x, _ in data) / len(data)
            sd = math.sqrt(math.fsum((x[j] - mu)**2 for x, _ in data) / len(data))
            rata.append(mu)
            skala.append(sd if sd >= 1e-12 else 1.0)
        m.update(rata=rata, skala=skala)
    return m


def _maju(b, x):
    h = list(map(math.tanh, tambah(linear(b["masuk"], x), b["biasMasuk"][0])))
    return h, tambah(linear(b["keluar"], h), b["biasKeluar"][0])


def _contoh(m, data):
    kelas = {nama: i for i, nama in enumerate(m["kelas"])}
    for x, label in data:
        cek(label in kelas, f"label tidak dikenal: {label}")
        yield _fitur(m, x), kelas[label]


def latih(data, opsi, awal=None):
    _baris(data)
    pilihan(opsi, {"putaran", "benih", "laju", "kelompok"} | ({"lebar"} if awal is None else set()))
    rng = acak(opsi)
    putaran = bulat(opsi.get("putaran", 80), 1, 10000, "putaran")
    kelompok = bulat(opsi.get("kelompok", 16), 1, 2048, "kelompok")
    if awal is None:
        m = _arsitektur(data, opsi)
        m["bobot"] = inisialisasi(_bentuk(m), rng)
    else:
        m = awal
    b = m["bobot"]
    optim = Adam(b, laju(opsi))
    cek(m["fitur"] * len(data) <= 4_000_000, "data terlalu besar, bagi menjadi beberapa sesi")
    contoh = list(_contoh(m, data))
    if m["kata"]:
        cek(all(any(x) for x, _ in contoh), "teks latih di luar kosakata model")
    awal_rugi = sum(rugi(_maju(b, x)[1], y) for x, y in contoh) / len(contoh)
    for _ in range(putaran):
        rng.shuffle(contoh)
        for i in range(0, len(data), kelompok):
            batch = contoh[i:i + kelompok]
            g = gradien_nol(b)
            for x, y in batch:
                h, logits = _maju(b, x)
                dz = softmax(logits)
                dz[y] -= 1
                dh = mundur(b["keluar"], g["keluar"], h, dz)
                da = [v * (1 - a * a) for v, a in zip(dh, h)]
                mundur(b["masuk"], g["masuk"], x, da)
                g["biasMasuk"][0] = tambah(g["biasMasuk"][0], da)
                g["biasKeluar"][0] = tambah(g["biasKeluar"][0], dz)
            optim.langkah(g, len(batch))
    m["latihan"] = {"langkah": optim.t, "rugiAwal": awal_rugi,
                    "rugiAkhir": sum(rugi(_maju(b, x)[1], y) for x, y in contoh) / len(contoh)}
    return m


def vektor(m, masukan):
    return _maju(m["bobot"], _fitur(m, masukan))[0]


def prediksi(m, masukan):
    x = _fitur(m, masukan)
    _, logits = _maju(m["bobot"], x)
    p = softmax(logits)
    i = p.index(max(p))
    return {"label": m["kelas"][i], "peluang": p[i], "distribusi": dict(zip(m["kelas"], p)),
            "dikenal": not m["kata"] or any(x)}


def evaluasi(m, data):
    _baris(data)
    kelas = m["kelas"]
    matriks = [[0] * len(kelas) for _ in kelas]
    total = 0.0
    tepat = 0
    for x, y in _contoh(m, data):
        _, logits = _maju(m["bobot"], x)
        pred = logits.index(max(logits))
        matriks[y][pred] += 1
        total += rugi(logits, y)
        tepat += pred == y
    return {"akurasi": tepat / len(data), "rugi": total / len(data), "jumlah": len(data),
            "kelas": kelas[:], "matriks": matriks}

"""Transformer autoregresif tingkat karakter, satu blok pre-RMSNorm.

Semua matriks dipelajari dengan propagasi balik, termasuk embedding posisi,
Q/K/V, proyeksi perhatian, jaringan umpan maju dan proyeksi kosakata.
"""
import math

from .akal_numerik import (
    Adam, FORMAT, acak, bilangan, bulat, cek, gradien_nol, inisialisasi, laju,
    linear, mundur, nol, periksa_bobot, pilihan, rugi, softmax, tambah, titik,
)


def _bentuk(m):
    d, n, v = m["lebar"], m["konteks"], len(m["karakter"])
    return {"token": (v, d), "posisi": (n, d), "q": (d, d), "k": (d, d),
            "v": (d, d), "proyeksi": (d, d), "naik": (2*d, d), "turun": (d, 2*d),
            "keluar": (v, d)}


def _ukuran(m):
    d = bulat(m["lebar"], 4, 64, "lebar")
    h = bulat(m["kepala"], 1, 8, "kepala")
    bulat(m["konteks"], 2, 64, "konteks")
    cek(d % h == 0, "lebar harus habis dibagi jumlah kepala")
    v = m["karakter"]
    cek(isinstance(v, str) and 2 <= len(v) <= 512 and len(set(v)) == len(v),
        "perlu 2 sampai 512 karakter unik")


def periksa(m):
    _ukuran(m)
    periksa_bobot(m["bobot"], _bentuk(m))


def _norm(x):
    faktor = (titik(x, x) / len(x) + 1e-6) ** -0.5
    return [a * faktor for a in x], faktor


def _d_norm(hasil, faktor, grad):
    koreksi = titik(hasil, grad) / len(hasil)
    return [faktor * (g - y * koreksi) for y, g in zip(hasil, grad)]


def _perhatian(q, k, v, kepala):
    n, d = len(q), len(q[0])
    lebar = d // kepala
    z = nol(n, d)
    cache = []
    for t in range(n):
        for j in range(0, d, lebar):
            # Hanya indeks 0..t. Token masa depan tidak ikut dalam softmax.
            irisan = slice(j, j + lebar)
            query = q[t][irisan]
            p = softmax([titik(query, k[i][irisan]) / math.sqrt(lebar) for i in range(t + 1)])
            for i, pi in enumerate(p):
                for a in range(j, j + lebar):
                    z[t][a] += pi * v[i][a]
            cache.append((t, j, p))
    return z, cache


def _d_perhatian(q, k, v, kepala, cache, dz):
    n, d = len(q), len(q[0])
    dq, dk, dv = nol(n, d), nol(n, d), nol(n, d)
    lebar = d // kepala
    for t, j, p in cache:
        irisan = slice(j, j + lebar)
        dp = [titik(dz[t][irisan], v[i][irisan]) for i in range(t + 1)]
        rata = titik(p, dp)
        for i, pi in enumerate(p):
            ds = pi * (dp[i] - rata) / math.sqrt(lebar)
            for a in range(j, j + lebar):
                dq[t][a] += ds * k[i][a]
                dk[i][a] += ds * q[t][a]
                dv[i][a] += pi * dz[t][a]
    return dq, dk, dv


def _maju(m, ids):
    b = m["bobot"]
    x = [tambah(b["token"][idx], b["posisi"][t]) for t, idx in enumerate(ids)]
    norm = [_norm(row) for row in x]
    q, k, v = [[linear(b[nama], a) for a, _ in norm] for nama in "qkv"]
    z, cache = _perhatian(q, k, v, m["kepala"])
    logit, state = [], []
    for row, konteks in zip(x, z):
        r = tambah(row, linear(b["proyeksi"], konteks))
        u, f = _norm(r)
        h = list(map(math.tanh, linear(b["naik"], u)))
        y, fy = _norm(tambah(r, linear(b["turun"], h)))
        logit.append(linear(b["keluar"], y))
        state.append((u, f, h, y, fy))
    return logit, (norm, q, k, v, z, cache, state)


def _gradien(m, ids, target):
    """Kembalikan jumlah entropi silang dan gradien jumlah itu."""
    b = m["bobot"]
    grad = gradien_nol(b)
    logit, (norm, q, k, v, z, cache, state) = _maju(m, ids)
    total, dz, dx = 0.0, [], []
    for t, label in enumerate(target):
        u, f, h, y, fy = state[t]
        total += rugi(logit[t], label)
        dl = softmax(logit[t])
        dl[label] -= 1
        dy = mundur(b["keluar"], grad["keluar"], y, dl)
        dr = _d_norm(y, fy, dy)
        dh = mundur(b["turun"], grad["turun"], h, dr)
        du = mundur(b["naik"], grad["naik"], u, [g*(1-a*a) for g, a in zip(dh, h)])
        dr = tambah(dr, _d_norm(u, f, du))
        dx.append(dr)
        dz.append(mundur(b["proyeksi"], grad["proyeksi"], z[t], dr))
    dqkv = _d_perhatian(q, k, v, m["kepala"], cache, dz)
    for t, idx in enumerate(ids):
        a, f = norm[t]
        da = [0.0] * m["lebar"]
        for nama, g in zip("qkv", dqkv):
            da = tambah(da, mundur(b[nama], grad[nama], a, g[t]))
        der = tambah(dx[t], _d_norm(a, f, da))
        grad["token"][idx] = tambah(grad["token"][idx], der)
        grad["posisi"][t] = der
    return total, grad


def _indeks(m, teks):
    cek(isinstance(teks, str) and teks, "teks tidak boleh kosong")
    tabel = {c: i for i, c in enumerate(m["karakter"])}
    for c in teks:
        if c not in tabel:
            raise ValueError(f"karakter {c!r} di luar kosakata model")
    return [tabel[c] for c in teks]


def _rugi(m, ids):
    # Jendela berurutan tanpa menghitung satu target dua kali.
    n = m["konteks"]
    total = 0.0
    for i in range(0, len(ids)-1, n):
        label = ids[i+1:i+n+1]
        logit, _ = _maju(m, ids[i:i+len(label)])
        total += sum(rugi(a, y) for a, y in zip(logit, label))
    return total / (len(ids)-1)


def latih(teks, opsi, awal=None):
    cek(isinstance(teks, str) and 2 <= len(teks) <= 1_000_000, "teks perlu 2 sampai 1000000 karakter")
    arsitektur = {"lebar", "kepala", "konteks"} if awal is None else set()
    pilihan(opsi, {"benih", "langkah", "laju"} | arsitektur)
    rng = acak(opsi)
    langkah = bulat(opsi.get("langkah", 120), 1, 10000, "langkah")
    if awal is None:
        m = {"format": FORMAT, "jenis": "bahasa", "karakter": "".join(sorted(set(teks))),
             "lebar": opsi.get("lebar", 12), "kepala": opsi.get("kepala", 2),
             "konteks": opsi.get("konteks", 8)}
        _ukuran(m)
        m["bobot"] = inisialisasi(_bentuk(m), rng)
    else:
        m = awal
    optim = Adam(m["bobot"], laju(opsi))
    ids = _indeks(m, teks)
    n = min(len(ids) - 1, m["konteks"])
    # Nilai sebelum dan sesudah diukur pada potongan tetap yang sama.
    cuplikan = ids[:1 + 4*n]
    awal_rugi = _rugi(m, cuplikan)
    for _ in range(langkah):
        i = rng.randrange(len(ids) - n)
        _, g = _gradien(m, ids[i:i+n], ids[i+1:i+n+1])
        optim.langkah(g, n)
    m["latihan"] = {"langkah": langkah, "rugiAwal": awal_rugi, "rugiAkhir": _rugi(m, cuplikan),
                    "targetDiukur": len(cuplikan) - 1}
    return m


def evaluasi(m, teks):
    cek(isinstance(teks, str) and len(teks) >= 2, "evaluasi perlu sedikitnya dua karakter")
    nilai = _rugi(m, _indeks(m, teks))
    return {"rugi": nilai, "perpleksitas": math.exp(nilai), "jumlah": len(teks)-1}


def hasilkan(m, awal, opsi):
    pilihan(opsi, {"suhu", "benih", "panjang", "teratas"})
    n = bulat(opsi.get("panjang", 40), 0, 2048, "panjang")
    v = m["karakter"]
    k = bulat(opsi.get("teratas", len(v)), 1, len(v), "teratas")
    suhu = opsi.get("suhu", 0.8)
    cek(bilangan(suhu) and (suhu == 0 or 1e-6 <= suhu <= 10), "suhu harus 0 atau 0.000001 sampai 10")
    rng = acak(opsi)
    ids = _indeks(m, awal)
    for _ in range(n):
        logit = _maju(m, ids[-m["konteks"]:])[0][-1]
        urut = sorted(range(len(v)), key=logit.__getitem__, reverse=True)[:k]
        if suhu == 0:
            idx = urut[0]
        else:
            bobot = softmax([logit[i] / suhu for i in urut])
            idx = rng.choices(urut, weights=bobot, k=1)[0]
        ids.append(idx)
    return "".join(v[i] for i in ids)

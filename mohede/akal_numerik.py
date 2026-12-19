"""Operasi matriks kecil untuk Akal. Satu baris bobot per unit keluaran."""
import json
import math
from random import Random

FORMAT = "mohede.akal/1"
MAKS_BOBOT = 250_000


def cek(syarat, pesan):
    if not syarat:
        raise ValueError(pesan)


def bilangan(x):
    return type(x) in (int, float) and abs(x) <= 1e12


def muat_json(teks):
    """Tolak kunci ambigu atau angka tak hingga pada model dan keputusan agen."""
    def objek(pasangan):
        hasil = dict(pasangan)
        cek(len(hasil) == len(pasangan), "ada kunci ganda dalam JSON")
        return hasil

    def angka(teks_angka):
        x = float(teks_angka)
        cek(math.isfinite(x), "angka JSON harus hingga")
        return x

    return json.loads(teks, object_pairs_hook=objek, parse_float=angka, parse_constant=angka)


def bulat(x, bawah, atas, nama):
    cek(type(x) is int and bawah <= x <= atas,
        f"{nama} harus bilangan bulat {bawah} sampai {atas}")
    return x


def pilihan(opsi, nama):
    cek(isinstance(opsi, dict), "opsi harus peta")
    for k in opsi:
        cek(k in nama, f"opsi tidak dikenal: {k}")
    return opsi


def acak(opsi):
    return Random(bulat(opsi.get("benih", 42), 0, 2**63 - 1, "benih"))


def laju(opsi):
    nilai = opsi.get("laju", 0.03)
    cek(bilangan(nilai) and 0 < nilai <= 1, "laju harus lebih dari 0 dan maksimal 1")
    return nilai


def nol(n, d):
    return [[0.0] * d for _ in range(n)]


def inisialisasi(bentuk, rng):
    cek(sum(n * d for n, d in bentuk.values()) <= MAKS_BOBOT,
        f"model terlalu besar, batas {MAKS_BOBOT} parameter")
    bobot = {}
    for nama, (n, d) in bentuk.items():
        skala = math.sqrt(6 / (n + d))
        if nama.startswith("bias"):
            bobot[nama] = nol(n, d)
        else:
            bobot[nama] = [[rng.uniform(-skala, skala) for _ in range(d)] for _ in range(n)]
    return bobot


def periksa_bobot(bobot, bentuk):
    cek(isinstance(bobot, dict) and bobot.keys() == bentuk.keys(), "daftar bobot tidak sesuai")
    cek(sum(n * d for n, d in bentuk.values()) <= MAKS_BOBOT, "model terlalu besar")
    for k, (n, d) in bentuk.items():
        m = bobot[k]
        cek(isinstance(m, list) and len(m) == n and
            all(isinstance(r, list) and len(r) == d and all(map(bilangan, r)) for r in m),
            f"bentuk atau nilai bobot {k} tidak sah")


def titik(a, b):
    return sum(x * y for x, y in zip(a, b))


def linear(w, x):
    return [titik(r, x) for r in w]


def tambah(a, b):
    return [x + y for x, y in zip(a, b)]


def mundur(w, dw, x, dy):
    """y = Wx. Akumulasikan dW dan kembalikan gradien terhadap x."""
    dx = [0.0] * len(x)
    for row, grad, g in zip(w, dw, dy):
        for j, v in enumerate(x):
            grad[j] += g * v
            dx[j] += g * row[j]
    return dx


def softmax(logit):
    puncak = max(logit)
    eks = [math.exp(v - puncak) for v in logit]
    total = sum(eks)
    return [v / total for v in eks]


def rugi(logit, target):
    puncak = max(logit)
    return (puncak - logit[target]) + math.log(sum(math.exp(v - puncak) for v in logit))


def gradien_nol(bobot):
    return {k: nol(len(m), len(m[0])) for k, m in bobot.items()}


class Adam:
    """Adam dengan koreksi bias dan pemangkasan norma gradien global."""
    def __init__(self, bobot, kecepatan):
        self.bobot = bobot
        self.laju = kecepatan
        self.m = gradien_nol(bobot)
        self.v = gradien_nol(bobot)
        self.t = 0

    def langkah(self, grad, ukuran):
        self.t += 1
        norma = math.sqrt(sum(g * g for m in grad.values() for row in m for g in row))
        cek(math.isfinite(norma), "gradien tidak hingga, turunkan laju belajar")
        bagi = max(ukuran, norma / 5.0)
        alpha = self.laju / (1 - 0.9 ** self.t)
        koreksi = 1 / (1 - 0.999 ** self.t)
        for k, matriks in self.bobot.items():
            for w, m, v, g in zip(matriks, self.m[k], self.v[k], grad[k]):
                for j, nilai in enumerate(g):
                    x = nilai / bagi
                    m[j] = 0.9 * m[j] + 0.1 * x
                    v[j] = 0.999 * v[j] + 0.001 * x * x
                    w[j] -= alpha * m[j] / (math.sqrt(v[j] * koreksi) + 1e-8)

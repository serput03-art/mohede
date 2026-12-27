"""Bandingkan Alur dan Tabel dengan acuan independen. Hanya pustaka standar."""
import csv
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def kasus_csv(acak):
    pemisah = acak.choice([",", ";", "\t", "|"])
    kolom = ["id", "nama", "uraian", "biaya"]
    contoh = ["", "001", "dö", "🌱", "a\r\nb", "a\nb", 'dua "kutip"', pemisah, " x ", "a\rb"]
    data = [{k: acak.choice(contoh) for k in kolom} for _ in range(acak.randrange(1, 7))]
    hasil = io.StringIO(newline="")
    penulis = csv.DictWriter(hasil, fieldnames=kolom, delimiter=pemisah)
    penulis.writeheader()
    penulis.writerows(data)
    return dict(pemisah=pemisah, teks=hasil.getvalue(), data=data)


def kasus_graf(acak):
    # Nomor simpul memberikan urutan topologis yang diketahui sebelum diacak.
    nama = [f"x{i}" for i in range(acak.randrange(1, 16))]
    berubah = acak.choice(nama)
    biaya = {n: acak.randrange(0, 15) for n in nama}
    akhir = {}
    terkena = {berubah}
    graf = []
    for i, n in enumerate(nama):
        perlu = acak.sample(nama[:i], acak.randrange(min(i, 4) + 1))
        if terkena.intersection(perlu):
            terkena.add(n)
        graf.append([n, perlu])
        akhir[n] = biaya[n] + max((akhir[p] for p in perlu), default=0)
    acak.shuffle(graf)
    return dict(graf=graf, berubah=berubah, biaya=biaya, akhir=akhir,
                durasi=max(akhir.values()), terkena=sorted(terkena))


PROGRAM = r'''
impor "pustaka/Alur.mhd" sebagai Alur
impor "pustaka/Tabel.mhd" sebagai Tabel
buat semua = JSON.urai(Berkas.bacaTeks("contoh.json"))
untuk setiap u dari semua.tabel {
    buat t = Tabel.bacaCSV(u.teks, u.pemisah)
    assert(t.ok, t.pesan)
    assert(panjang(t.data) == panjang(u.data))
    buat i = 0
    untuk setiap baris dari u.data {
        untuk setiap nama dari t.kolom { assert(baris[nama] == t.data[i][nama]) }
        i += 1
    }
    buat balik = Tabel.tulisCSV(t.kolom, t.data, u.pemisah)
    assert(balik.ok dan balik.teks == u.teks)
}
untuk setiap u dari semua.alur {
    buat hasil = Alur.jalurKritis(u.graf, u.biaya)
    assert(hasil.ok, hasil.pesan)
    assert(hasil.durasi == u.durasi)
    untuk setiap simpul dari u.graf {
        assert(hasil.selesai[simpul[0]] == u.akhir[simpul[0]])
    }
    buat dipilih = Alur.terdampak(u.graf, [u.berubah])
    assert(dipilih.ok dan panjang(dipilih.urutan) == panjang(u.terkena))
    untuk setiap nama dari u.terkena { assert(dipilih.urutan.contains(nama)) }
}
cetak("Lulus", panjang(semua.tabel), "tabel dan", panjang(semua.alur), "graf")
'''


def main():
    acak = random.Random(340)
    cases = dict(tabel=[kasus_csv(acak) for _ in range(100)],
                 alur=[kasus_graf(acak) for _ in range(100)])
    with TemporaryDirectory(prefix="mohede pustaka ") as folder:
        p = Path(folder)
        shutil.copytree(ROOT / "pustaka", p / "pustaka")
        (p / "contoh.json").write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
        (p / "uji.mhd").write_text(PROGRAM, encoding="utf-8")
        vm = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")
        cmds = [
            [sys.executable, ROOT / "mohede.py", "run", "--interpret", "uji.mhd"],
            [vm, "--tanpa-python", "uji.mhd"],
            ["node", ROOT / "peralatan/mandiri.cjs", "--benih", "uji.mhd"],
            ["node", "uji.cjs"],
        ]
        for cmd in cmds:
            subprocess.run(cmd, cwd=p, check=True, timeout=120)


if __name__ == "__main__":
    main()

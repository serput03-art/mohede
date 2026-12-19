"""Uji gradien tanpa dependensi pustaka numerik eksternal."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mohede import akal_bahasa as bahasa, akal_klasifikasi as klasifikasi
from mohede.akal_api import _kemiripan, _simpan, _muat
from mohede.akal_numerik import muat_json, rugi


class TestNumerikAkal(unittest.TestCase):
    def test_kausal_dan_gradien_semua_parameter(self):
        m = bahasa.latih("abcabc", dict(lebar=4, kepala=2, konteks=4, langkah=1))
        ids, target = [0, 1, 0, 2], [1, 0, 2, 1]
        logit, _ = bahasa._maju(m, ids)
        ubah, _ = bahasa._maju(m, [0, 1, 0, 1])
        self.assertEqual(logit[:3], ubah[:3])
        self.assertNotEqual(logit[3], ubah[3])

        def nilai():
            y, _ = bahasa._maju(m, ids)
            return sum(rugi(a, b) for a, b in zip(y, target))

        total, gradien = bahasa._gradien(m, ids, target)
        self.assertAlmostEqual(nilai(), total)
        h = 1e-5
        for nama, matriks in m["bobot"].items():
            self.assertTrue(any(x for baris in gradien[nama] for x in baris), nama)
            for i, baris in enumerate(matriks):
                for j, awal in enumerate(baris):
                    baris[j] = awal + h
                    atas = nilai()
                    baris[j] = awal - h
                    bawah = nilai()
                    baris[j] = awal
                    self.assertAlmostEqual((atas - bawah)/(2*h), gradien[nama][i][j],
                                           delta=1e-5, msg=f"{nama}[{i}][{j}]")

    def test_keadaan_dan_benih(self):
        for mesin, data, awal, lanjut in [
            (klasifikasi, [["sore","a"], ["pagi","b"]], {"putaran":1}, {"putaran":10}),
            (bahasa, "abcabcabcabc", {"langkah":1}, {"langkah":20})
        ]:
            model = mesin.latih(data, awal)
            sebelum = copy.deepcopy(model)
            self.assertEqual(model, mesin.latih(data, awal))
            sesudah = mesin.latih(data, lanjut, awal=copy.deepcopy(model))
            self.assertEqual(model, sebelum)
            self.assertLess(mesin.evaluasi(sesudah, data)["rugi"], mesin.evaluasi(model, data)["rugi"])

    def test_kosinus_stabil(self):
        self.assertAlmostEqual(_kemiripan([1e-200,0], [-2e-200,0]), -1.0)
        self.assertEqual(_kemiripan([1,0], [0,2]), 0.0)
        for a, b in [([0], [1]), ([1,2], [1]), ([True], [1]), ([1], [float("nan")])]:
            with self.assertRaises(ValueError):
                _kemiripan(a, b)

    def test_simpan_gagal_mempertahankan_model(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.json"
            model = bahasa.latih("abc", {"langkah":1})
            _simpan(model, str(path))
            with patch("mohede.akal_api.os.replace", side_effect=OSError), self.assertRaises(OSError):
                _simpan(klasifikasi.latih([[[1],"a"],[[2],"b"]], {}), str(path))
            self.assertEqual(_muat(str(path)), model)
            self.assertEqual(list(Path(d).iterdir()), [path])

    def test_json_tegas(self):
        for teks in ['{"alat":"a","alat":"b"}', '1e999', 'NaN', '-Infinity']:
            with self.assertRaises(ValueError):
                muat_json(teks)

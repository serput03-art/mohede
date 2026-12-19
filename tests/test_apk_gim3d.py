"""Uji pengemasan HTML mandiri tanpa memasang aplikasi di perangkat."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mohede.gim3d import android


class UjiApk(unittest.TestCase):
    def test_tolak_masukan_tanpa_menimpa_berkas(self):
        with tempfile.TemporaryDirectory() as nama:
            tujuan = Path(nama) / "uji.apk"
            tujuan.write_bytes(b"sebelumnya")
            for identitas in ("tanpatitik", ".id", "id.2tes", "id./uji", 'id."ujian', "id..uji"):
                with self.subTest(identitas=identitas), self.assertRaisesRegex(RuntimeError, "identitas"):
                    android.kemas_apk("<p>tes</p>", tujuan, "Uji", identitas)
            with self.assertRaisesRegex(RuntimeError, "judul"):
                android.kemas_apk("<p>tes</p>", tujuan, " ", "id.mohede.uji")
            with self.assertRaisesRegex(RuntimeError, "HTML"):
                android.kemas_apk("", tujuan, "Uji", "id.mohede.uji")
            self.assertEqual(tujuan.read_bytes(), b"sebelumnya")

    def test_sdk_tidak_ditemukan(self):
        with tempfile.TemporaryDirectory() as nama, patch.dict("os.environ", {"ANDROID_HOME": nama}):
            with self.assertRaisesRegex(RuntimeError, "Android SDK"):
                android.kemas_apk("tes", Path(nama) / "uji.apk", "Uji", "id.mohede.uji")

    def test_apk_luring_asli(self):
        try:
            alat, platform = android._sdk()
            android._jdk("javac")
        except RuntimeError as galat:
            self.skipTest(str(galat))
        html = '<!DOCTYPE html><title>Sehat</title><h1>Tanö Niha</h1>'
        with tempfile.TemporaryDirectory(prefix="uji apk ") as nama:
            rumah = Path(nama)
            tujuan = rumah / "hasil" / "Bola Mohede.apk"
            with patch.object(Path, "home", return_value=rumah), \
                    patch.object(android, "_sdk", return_value=(alat, platform)):
                android.kemas_apk(html, tujuan, "Bola & Gol", "id.mohede.uji")
                kunci, _ = android._kunci()
                self.assertTrue(kunci.is_file())
            with ZipFile(tujuan) as arsip:
                self.assertEqual(arsip.read("assets/index.html"), html.encode())
                self.assertTrue(arsip.read("classes.dex").startswith(b"dex\n"))
                self.assertIn("AndroidManifest.xml", arsip.namelist())
                self.assertFalse(any(n.endswith((".p12", ".keystore")) for n in arsip.namelist()))
            info = android._perintah(alat / "aapt2", "dump", "badging", tujuan)
            self.assertIn("name='id.mohede.uji'", info)
            self.assertIn("application-label:'Bola & Gol'", info)
            self.assertIn("launchable-activity:", info)
            self.assertRegex(info, "(?:minSdk|sdk)Version:'24'")
            self.assertNotIn("uses-permission", info)


if __name__ == "__main__":
    unittest.main()

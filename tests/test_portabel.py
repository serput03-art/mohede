"""Uji artefak yang dibuat oleh CLI, tanpa menyentuh disk boot atau membuka GUI."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from mohede.lintas import acuan

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / ("mohede.exe" if sys.platform == "win32" else "mohede")


def simulasi(data, keys):
    """Simulasi terbatas instruksi sektor Inti. BIOS diganti antrean tombol dan log layar."""
    ip = ax = si = key = 0
    out = []
    stack = []
    tombol = iter(keys)
    zero = False

    def ambil(n=1, signed=False):
        nonlocal ip
        periksa(0 <= ip <= 510 - n)
        ip += n
        return int.from_bytes(data[ip-n:ip], "little", signed=signed)

    def periksa(sesuai):
        if not sesuai:
            raise AssertionError(f"Instruksi tidak sesuai di {ip:04x}")

    for _ in range(20000):
        op = ambil()
        if op == 0xea:
            target = ambil(2) - 0x7c00
            periksa(ambil(2) == 0)
            ip = target
        elif op in (0xfa, 0xfb, 0xfc):
            continue
        elif op == 0xf4:
            return "".join(out)
        elif op == 0x31:
            periksa(ambil() == 0xc0)
            ax = 0
        elif op == 0x8e:
            periksa(ambil() in (0xd0, 0xd8, 0xc0) and ax == 0)
        elif op == 0xbc:
            periksa(ambil(2) == 0x7c00)
        elif op in (0xe8, 0xe9, 0xeb, 0x74):
            offset = ambil(2 if op in (0xe8, 0xe9) else 1, signed=True)
            if op == 0xe8:
                stack.append(ip)
            if op != 0x74 or zero:
                ip += offset
        elif op == 0x5e:
            si = stack.pop()
        elif op == 0xac:
            ax = (ax & 0xff00) | data[si]
            si += 1
        elif op == 0x84:
            periksa(ambil() == 0xc0)
            zero = (ax & 255) == 0
        elif op == 0xb4:
            ax = (ambil() << 8) | (ax & 255)
        elif op == 0xbb:
            periksa(ambil(2) == 7)
        elif op == 0xb8:
            ax = ambil(2)
        elif op == 0xcd:
            irq = ambil()
            if irq == 0x16 and ax >> 8 == 0:
                ax = ord(next(tombol))
            elif irq == 0x10 and ax >> 8 == 14:
                out.append(chr(ax & 255))
            else:
                periksa(irq == 0x10 and ax == 3)
                out.append("\f")
        elif op == 0xff:
            periksa(ambil() == 0xe6)
            ip = si
        elif op == 0x30:
            periksa(ambil() == 0xe4)
            ax &= 255
        elif op == 0xa2:
            periksa(ambil(2) == 0x500)
            key = ax & 255
        elif op == 0x80:
            periksa(ambil() == 0x3e and ambil(2) == 0x500)
            zero = key == ambil()
        else:
            raise AssertionError(f"Opcode tidak didukung {op:02x} di {ip-1:04x}")
    raise AssertionError("Tidak berhenti")


class TestPortabel(unittest.TestCase):
    def test_boot_dan_tombol(self):
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([CLI, "inti", ROOT / "examples/13_inti.mhd", "-o", "uji.img"],
                           cwd=td, check=True, capture_output=True)
            layar = simulasi((Path(td) / "uji.img").read_bytes(), "xhcq")
            self.assertIn("Ya'ahowu!", layar)
            self.assertEqual(layar.count("\f"), 2)
            self.assertTrue(layar.endswith("Sampai jumpa.\r\n"))

    def test_lintas(self):
        self.assertEqual(acuan(), "121894264")
        out = subprocess.check_output([CLI, "--tanpa-python", ROOT / "examples/14_lintas.mhd"])
        self.assertEqual(out.strip(), b"121894264")

    def test_game_webgl(self):
        with tempfile.TemporaryDirectory() as td:
            src = ROOT / "examples/12_terbang.mhd"
            for cmd in ([CLI, "--tanpa-python", src],
                        [sys.executable, ROOT / "mohede.py", "run", "--interpret", src]):
                subprocess.run(cmd, cwd=td, check=True, capture_output=True)
                html = Path(td) / "lintas-awan.html"
                js = html.read_text(encoding="utf-8").split("<script>")[1].split("</script>")[0]
                cfg = json.loads(js.split("const cfg = ")[1].split(";")[0])
                self.assertEqual(len(cfg["lintasan"]), 24)
                self.assertEqual(cfg["sasaran"], 16)
                subprocess.run(["node", "--check"], input=js.encode(), check=True)
                html.unlink()

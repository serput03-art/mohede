"""Siapkan VM sebelum uji integrasi, juga dalam checkout baru tanpa bin/."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BIN_EXE = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")


def pastikan_native():
    folder = ROOT / "native_cli"
    if BIN_EXE.is_file() and all(
        f.stat().st_mtime <= BIN_EXE.stat().st_mtime for f in folder.glob("mohede_*")
    ):
        return
    if os.name == "nt":
        if not shutil.which("g++"):
            raise unittest.SkipTest("g++ tidak tersedia untuk membangun CLI native")
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", folder / "build_cli.ps1"]
    else:
        compiler = os.environ.get("CXX", "c++")
        if not shutil.which(compiler):
            raise unittest.SkipTest("Kompiler C++23 tidak tersedia")
        BIN_EXE.parent.mkdir(exist_ok=True)
        cmd = [compiler, "-std=c++23", "-O3", "-pthread", folder / "mohede_main.cpp", "-o", BIN_EXE]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
    if proc.returncode or not BIN_EXE.is_file():
        raise AssertionError(f"Gagal membangun {BIN_EXE}:\n{proc.stdout}\n{proc.stderr}")

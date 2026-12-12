#!/usr/bin/env python3
"""Wrapper kompatibilitas untuk perintah lama `nusa.py` -> `mohede.py`."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "mohede.py"), run_name="__main__")

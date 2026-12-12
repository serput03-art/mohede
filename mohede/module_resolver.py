"""Resolusi path modul/paket lokal bersama untuk Mohede.

Dipakai secara seragam oleh Interpreter, TypeChecker, Transpiler C++23,
dan LSP Server agar resolusi `impor` dan `gunakan` (termasuk `mohede.toml`
`[proyek].entry`, `paket/`, dan `paket_mohede/`) selalu konsisten.
"""

from pathlib import Path
from typing import List, Optional, Tuple


def _package_entry_candidates(folder: Path, stem: str) -> List[Path]:
    entries: List[Path] = []
    toml_file = folder / "mohede.toml"
    if toml_file.is_file():
        try:
            import tomllib
            info = tomllib.loads(toml_file.read_text(encoding="utf-8"))
            entry = (info.get("proyek") or {}).get("entry")
            if entry:
                entries.append(folder / entry)
        except Exception:
            pass
    entries.extend([
        folder / "utama.mhd",
        folder / "index.mhd",
        folder / f"{stem}.mhd",
    ])
    return entries


def resolve_import_path(
    raw_path_str: str,
    current_dir: Path,
    cwd: Optional[Path] = None,
) -> Tuple[Optional[Path], List[Path]]:
    """Cari berkas `.mhd` target untuk pernyataan `impor` / `gunakan`.

    Mengembalikan ``(resolved_path | None, tried_candidates)``.
    """
    raw_path = Path(raw_path_str)
    if raw_path.is_absolute():
        candidates = [raw_path]
    else:
        search_bases = [current_dir]
        work_dir = cwd if cwd is not None else Path.cwd()
        if work_dir not in search_bases:
            search_bases.append(work_dir)
        roots: List[Path] = []
        for base in search_bases:
            cur = base.resolve()
            for _ in range(12):
                if (cur / "mohede.toml").is_file():
                    if cur not in roots:
                        roots.append(cur)
                    break
                if cur.parent == cur:
                    break
                cur = cur.parent
            if base not in roots:
                roots.append(base)
        candidates = []
        variants = [raw_path]
        if raw_path.suffix == "":
            variants.append(raw_path.with_suffix(".mhd"))
        for root in roots:
            for variant in variants:
                candidates.append(root / variant)
                candidates.append(root / "paket" / variant)
                candidates.append(
                    root / "paket" / variant.parent / variant.name)
                candidates.append(root / "paket_mohede" / variant)
                candidates.append(
                    root / "paket_mohede" / variant.parent / variant.name)

    for cand in candidates:
        if cand.is_file():
            return cand.resolve(), candidates
        if cand.is_dir():
            for entry_cand in _package_entry_candidates(cand, raw_path.stem):
                if entry_cand.is_file():
                    return entry_cand.resolve(), candidates
    return None, candidates

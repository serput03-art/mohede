"""Generator Binding FFI C -> Mohede (`mohede bindgen`) — v3.4.0.

Menerjemahkan berkas header C (`.h`) secara otomatis menjadi deklarasi
`profil inti` Mohede (`@tataletak(c) struktur ...`, `enum ...`, dan
`eksternal "C" { ... }`). Menggunakan 100% Python standard library dan
sepenuhnya sinkron dengan implementasi self-hosted `mohede_mandiri/bindgen.mhd`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

_C_TYPE_MAP = {
    "void": "kosong",
    "bool": "logika",
    "_Bool": "logika",
    "char": "i8",
    "signed char": "i8",
    "int8_t": "i8",
    "unsigned char": "u8",
    "uint8_t": "u8",
    "short": "i16",
    "short int": "i16",
    "signed short": "i16",
    "int16_t": "i16",
    "unsigned short": "u16",
    "unsigned short int": "u16",
    "uint16_t": "u16",
    "int": "i32",
    "signed": "i32",
    "signed int": "i32",
    "int32_t": "i32",
    "unsigned": "u32",
    "unsigned int": "u32",
    "uint32_t": "u32",
    "long": "i64",
    "long int": "i64",
    "long long": "i64",
    "long long int": "i64",
    "int64_t": "i64",
    "unsigned long": "u64",
    "unsigned long int": "u64",
    "unsigned long long": "u64",
    "uint64_t": "u64",
    "size_t": "usize",
    "uintptr_t": "usize",
    "ssize_t": "isize",
    "ptrdiff_t": "isize",
    "intptr_t": "isize",
    "float": "f32",
    "double": "f64",
}


def map_c_type(raw: str) -> str:
    s = re.sub(r"\s+", " ", raw.strip())
    is_const = False
    if s.startswith("const "):
        is_const = True
        s = s[6:].strip()
    if s.startswith("struct "):
        s = s[7:].strip()
    ptr_depth = 0
    while s.endswith("*"):
        ptr_depth += 1
        s = s[:-1].strip()
    if s.endswith(" const"):
        is_const = True
        s = s[:-6].strip()
    if s.startswith("const "):
        is_const = True
        s = s[6:].strip()
    base = _C_TYPE_MAP.get(s, s)
    if ptr_depth > 0:
        if base == "kosong":
            base = "u8"
        res = base
        for k in range(ptr_depth):
            if k == 0 and is_const:
                res = f"*tetap {res}"
            else:
                res = f"*{res}"
        return res
    return base


def _split_type_and_name(decl: str) -> Tuple[str, str]:
    s = re.sub(r"\s+", " ", decl.strip())
    if not s or s == "void":
        return "", ""
    m = re.match(r"^(.*?)([A-Za-z_][A-Za-z0-9_]*)$", s)
    if not m:
        return s, "arg"
    return m.group(1).strip(), m.group(2).strip()


def generate_c_bindings(c_source: str, header_name: str = "<header.h>") -> str:
    """Parse header C (`.h`) dan hasilkan kode deklarasi FFI Mohede `profil inti`."""
    # Hapus komentar /* ... */ dan // ...
    cleaned = re.sub(r"/\*.*?\*/", "", c_source, flags=re.DOTALL)
    lines = cleaned.splitlines()

    out: List[str] = [
        "// Dihasilkan otomatis oleh Mohede Bindgen v3.4.0",
        f"// Sumber header: {header_name}",
        "",
    ]
    extern_fns: List[str] = []

    in_struct = False
    struct_name = ""
    struct_fields: List[str] = []
    in_enum = False
    enum_name = ""
    enum_variants: List[str] = []

    for raw_line in lines:
        line = re.sub(r"//.*$", "", raw_line).strip()
        if not line or line.startswith("#"):
            continue

        if not in_struct and not in_enum and (
            line.startswith("typedef struct") or line.startswith("struct ")
        ) and "{" in line:
            in_struct = True
            struct_fields = []
            left = line.split("{", 1)[0].strip()
            parts = left.split()
            struct_name = parts[-1] if len(parts) >= 2 and parts[-1] != "struct" else ""
            continue

        if in_struct:
            if "}" in line:
                tail = line.split("}", 1)[1].strip().rstrip(";").strip()
                if tail:
                    struct_name = tail
                sname = struct_name or "StrukturAnonim"
                out.append("@tataletak(c)")
                out.append(f"struktur {sname} {{")
                for fld in struct_fields:
                    out.append(f"    {fld}")
                out.append("}")
                out.append("")
                in_struct = False
                continue
            item = line.rstrip(";").strip()
            t_raw, fname = _split_type_and_name(item)
            if t_raw and fname:
                struct_fields.append(f"{fname}: {map_c_type(t_raw)},")
            continue

        if not in_enum and (
            line.startswith("typedef enum") or line.startswith("enum ")
        ) and "{" in line:
            in_enum = True
            enum_variants = []
            left = line.split("{", 1)[0].strip()
            parts = left.split()
            enum_name = parts[-1] if len(parts) >= 2 and parts[-1] != "enum" else ""
            continue

        if in_enum:
            if "}" in line:
                tail = line.split("}", 1)[1].strip().rstrip(";").strip()
                if tail:
                    enum_name = tail
                ename = enum_name or "EnumAnonim"
                out.append("@tataletak(c)")
                out.append(f"enum {ename} {{")
                for v in enum_variants:
                    out.append(f"    {v}")
                out.append("}")
                out.append("")
                in_enum = False
                continue
            for seg in line.split(","):
                seg = seg.strip()
                if seg:
                    enum_variants.append(f"{seg},")
            continue

        if "(" in line and ")" in line and line.endswith(";") and not line.startswith("typedef "):
            fn_line = line[:-1].strip()
            if fn_line.startswith("extern "):
                fn_line = fn_line[7:].strip()
            if fn_line.startswith("static "):
                continue
            head, rest = fn_line.split("(", 1)
            params_raw = rest.rsplit(")", 1)[0].strip()
            ret_raw, fn_name = _split_type_and_name(head)
            if not fn_name or not ret_raw:
                continue
            ret_mhd = map_c_type(ret_raw)
            params_mhd: List[str] = []
            if params_raw and params_raw != "void":
                for idx, p in enumerate(params_raw.split(",")):
                    pt_raw, pname = _split_type_and_name(p)
                    if not pt_raw:
                        continue
                    params_mhd.append(f"{pname or f'p{idx}'}: {map_c_type(pt_raw)}")
            sig = f"    tugas {fn_name}({', '.join(params_mhd)})"
            if ret_mhd and ret_mhd != "kosong":
                sig += f": {ret_mhd}"
            extern_fns.append(sig)

    if extern_fns:
        out.append('eksternal "C" {')
        out.extend(extern_fns)
        out.append("}")

    return "\n".join(out).rstrip() + "\n"


def generate_c_bindings_file(header_path: Path, output_path: Path | None = None) -> str:
    header_path = Path(header_path)
    if output_path is not None:
        output_path = Path(output_path)
        if output_path.resolve() == header_path.resolve() or (
            output_path.exists() and output_path.samefile(header_path)
        ):
            raise ValueError("Tujuan bindgen tidak boleh menimpa berkas header.")
    src = header_path.read_text(encoding="utf-8-sig")
    result = generate_c_bindings(src, header_name=Path(header_path).name)
    if output_path is not None:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(result, encoding="utf-8")
    return result

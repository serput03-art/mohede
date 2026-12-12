"""Utilitas nilai bersama antara interpreter dan pustaka standar v2.

Protokol objek Python-backed (dipakai Server/Web/Game/DB):
- ``__ns_type__()``      -> nama tipe untuk type()
- ``__ns_str__()``       -> representasi teks untuk cetak()
- ``__ns_get__(name)``   -> properti atau NSBoundMethod; KeyError bila tak ada
- ``__ns_set__(name, v)``-> tetapkan properti (opsional)
- ``__ns_call__(name, args, interp, node)`` -> jalankan method
- ``__ns_members__()``   -> daftar nama anggota (untuk pesan error)
"""

import math
from dataclasses import dataclass

from .errors import MohedeError


@dataclass
class NSBoundMethod:
    obj: object
    name: str


def ns_method(obj, name):
    return NSBoundMethod(obj, name)


def format_float(value):
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    return "%.15g" % value


def plain_text(value):
    """Teks sederhana nilai Python polos (setelah konversi dari NS)."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float):
        return format_float(value)
    return str(value)


_FUNCTION_TYPE_NAMES = {"MohedeFunction", "NusaFunction", "BuiltinFunction",
                        "BoundMethod", "NSBoundMethod", "InstanceMethod",
                        "MohedeClass"}


def _is_function(value):
    return type(value).__name__ in _FUNCTION_TYPE_NAMES


def stringify_key(key):
    if isinstance(key, str):
        return key
    if key is True:
        return "true"
    if key is False:
        return "false"
    if key is None:
        return "null"
    if isinstance(key, float):
        return format_float(key)
    return str(key)


def ns_to_python(value, interp=None, node=None):
    """Ubah nilai Mohede menjadi struktur Python murni (JSON-ready).

    Fungsi, namespace modul/komponen, dan objek bawaan v2 tidak dapat
    diubah menjadi data JSON -> error runtime yang jelas.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [ns_to_python(v, interp, node) for v in value]
    if isinstance(value, dict):
        return {stringify_key(k): ns_to_python(v, interp, node)
                for k, v in value.items()}
    if _is_function(value) or hasattr(value, "__ns_type__") \
            or type(value).__name__ == "Namespace":
        message = (f"Nilai tipe '{type(value).__name__}' tidak dapat "
                   f"disimpan sebagai data (JSON/database)")
        if interp is not None:
            interp.error(message, node)
        raise MohedeError(message)
    return value


def python_to_ns(value):
    """Ubah hasil Python (json/sqlite/urllib) menjadi nilai Mohede."""
    if isinstance(value, dict):
        return {str(k): python_to_ns(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [python_to_ns(v) for v in value]
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def truthy_plain(value):
    if value is None or value is False:
        return False
    if isinstance(value, (str, list, tuple, dict, set)):
        return len(value) > 0
    if isinstance(value, (int, float)):
        return value != 0
    return True

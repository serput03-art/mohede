"""Interpreter tree-walking Mohede.

Menjalankan AST secara langsung dengan lingkungan (environment)
berjenjang untuk lexical scoping, closure, konstanta, serta
namespace modul/komponen.
"""

import builtins as _pybuiltins
import math
import os
import queue as _queue
import random as _random
import re as _re
import threading
from dataclasses import dataclass, field, is_dataclass
from pathlib import Path

from . import ast_nodes as ast
from .errors import (BreakSignal, ContinueSignal, MohedeError, ReturnSignal)
from .lexer import Lexer
from .module_resolver import resolve_import_path
from .nsvalues import NSBoundMethod, ns_to_python, python_to_ns
from .parser import Parser

MAX_CALL_DEPTH = 1000


# ======================================================================
# Nilai bantu
# ======================================================================
def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _wrap_i64(value):
    v = value & 0xFFFFFFFFFFFFFFFF
    return v - 0x10000000000000000 if v >= 0x8000000000000000 else v


def truthy(value):
    if value is None or value is False:
        return False
    if is_number(value):
        return value != 0
    if isinstance(value, (str, list, dict)):
        return len(value) > 0
    return True


def format_float(value):
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    return "%.15g" % value


def peak_memory_mb():
    """Memori puncak proses saat ini dalam MB (Windows psapi / POSIX).

    Dipakai builtin ``memoriMB()`` dan bench v3: memberi bukti jejak
    memori interpreter Python dibandingkan binary native.
    """
    try:
        import ctypes
        import sys as _sys
        if _sys.platform.startswith("win"):
            class _PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("page_fault_count", ctypes.c_ulong),
                    ("peak_working_set", ctypes.c_size_t),
                    ("working_set", ctypes.c_size_t),
                    ("quota_peak_paged_pool", ctypes.c_size_t),
                    ("quota_paged_pool", ctypes.c_size_t),
                    ("quota_peak_non_paged_pool", ctypes.c_size_t),
                    ("quota_non_paged_pool", ctypes.c_size_t),
                    ("pagefile_usage", ctypes.c_size_t),
                    ("peak_pagefile_usage", ctypes.c_size_t),
                ]
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_bool
            counters = _PMC()
            counters.cb = ctypes.sizeof(_PMC)
            ok = psapi.GetProcessMemoryInfo(
                kernel32.GetCurrentProcess(),
                ctypes.byref(counters), ctypes.sizeof(_PMC))
            if ok:
                return counters.peak_working_set / (1024 * 1024)
        import resource
        peak_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux melaporkan KB, macOS melaporkan byte.
        return peak_kb / 1024 if _sys.platform.startswith("linux") \
            else peak_kb / (1024 * 1024)
    except Exception:
        return 0.0


def _collect_var_names(node):
    """Kumpulkan nama variabel yang dirujuk sebuah subtree AST."""
    names = set()
    stack = [node]
    while stack:
        cur = stack.pop()
        if isinstance(cur, ast.Var):
            names.add(cur.name)
        elif is_dataclass(cur) and not isinstance(cur, type):
            for f in cur.__dataclass_fields__:
                if f not in ("line", "col"):
                    stack.append(getattr(cur, f))
        elif isinstance(cur, (list, tuple)):
            stack.extend(cur)
        elif isinstance(cur, dict):
            stack.extend(cur.values())
    return names


def type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "map"
    if isinstance(value, (MohedeFunction, BuiltinFunction, BoundMethod,
                          NSBoundMethod)):
        return "function"
    if isinstance(value, Namespace):
        return "module" if value.kind == "modul" else "component"
    if hasattr(value, "__ns_type__"):
        return value.__ns_type__()
    return type(value).__name__


def stringify(value, nested=False):
    """Representasi teks nilai Mohede (untuk cetak/print)."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return format_float(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        if nested:
            import json
            return json.dumps(value, ensure_ascii=False)
        return value
    if isinstance(value, list):
        return "[" + ", ".join(stringify(v, True) for v in value) + "]"
    if isinstance(value, dict):
        items = []
        for key, val in value.items():
            if isinstance(key, str) and key.isidentifier():
                shown = key
            elif isinstance(key, str):
                import json
                shown = json.dumps(key, ensure_ascii=False)
            else:
                shown = stringify(key, True)
            items.append(f"{shown}: {stringify(val, True)}")
        return "{" + ", ".join(items) + "}"
    if isinstance(value, MohedeFunction):
        return f"<fungsi {value.name}>"
    if isinstance(value, BuiltinFunction):
        return f"<fungsi bawaan {value.name}>"
    if isinstance(value, BoundMethod):
        return f"<method {value.name}>"
    if isinstance(value, Namespace):
        label = "modul" if value.kind == "modul" else "komponen"
        return f"<{label} {value.name}>"
    if isinstance(value, NSBoundMethod):
        return f"<method {value.name}>"
    if hasattr(value, "__ns_str__"):
        return value.__ns_str__()
    return str(value)


def values_equal(left, right):
    if hasattr(left, "__ns_type__") or hasattr(right, "__ns_type__"):
        return left is right
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) \
            and left == right
    if is_number(left) and is_number(right):
        return left == right
    if type(left) is not type(right):
        if isinstance(left, list) and isinstance(right, list):
            pass
        else:
            return False
    if isinstance(left, list):
        return len(left) == len(right) and all(
            values_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            values_equal(left[k], right[k]) for k in left)
    return left == right


# ======================================================================
# Environment (scope)
# ======================================================================
class Environment:
    def __init__(self, parent=None):
        self.vars = {}
        self.consts = set()
        self.var_types = {}
        self.parent = parent
        self.type_bounds = parent.type_bounds if parent is not None else {}

    def with_type_params(self, decl):
        names = getattr(decl, "type_params", ())
        if not names:
            return self
        child = Environment(self)
        child.type_bounds = dict(self.type_bounds)
        for name in names:
            child.type_bounds[name] = decl.type_bounds.get(name, ())
        return child

    def define(self, name, value, is_const=False, interp=None, node=None,
               type_name=None):
        if name in self.vars and name in self.consts and interp is not None:
            interp.error(f"Tidak dapat mendefinisikan ulang konstanta "
                         f"'{name}'", node)
        self.vars[name] = value
        if is_const:
            self.consts.add(name)
        else:
            self.consts.discard(name)
        if type_name:
            self.var_types[name] = type_name
        else:
            self.var_types.pop(name, None)
        return value

    def get(self, name, interp=None, node=None):
        env = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        if interp is not None:
            interp.error(f"Variabel '{name}' belum didefinisikan", node)
        raise KeyError(name)

    def get_local(self, name):
        return self.vars.get(name, _MISSING)

    def assign(self, name, value, interp=None, node=None):
        env = self
        while env is not None:
            if name in env.vars:
                if name in env.consts and interp is not None:
                    interp.error(
                        f"Tidak dapat mengubah konstanta '{name}'", node)
                declared_type = env.var_types.get(name)
                if declared_type and interp is not None:
                    interp._check_type(value, declared_type, node, env=env)
                env.vars[name] = value
                if interp is not None:
                    interp._after_var_change(env, name, value, node)
                return value
            env = env.parent
        if interp is not None:
            interp.error(f"Variabel '{name}' belum didefinisikan", node)
        raise KeyError(name)

    def clone_chain(self):
        """Salinan dangkal rantai scope (untuk capture nilai `latar`)."""
        parent_clone = self.parent.clone_chain() \
            if self.parent is not None else None
        clone = Environment(parent_clone)
        clone.vars = dict(self.vars)
        clone.consts = set(self.consts)
        clone.var_types = dict(self.var_types)
        return clone

    def set_local(self, name, value, interp=None, node=None):
        if name in self.consts and interp is not None:
            interp.error(f"Tidak dapat mengubah konstanta '{name}'", node)
        self.vars[name] = value
        return value


class _Missing:
    pass


_MISSING = _Missing()


# ======================================================================
# Objek callable & namespace
# ======================================================================
class MohedeFunction:
    def __init__(self, name, params, body, closure, body_is_block,
                 is_view=False, syarat=None, jamin=None, izin=None,
                 is_async=False, param_types=None, return_type=None):
        self.name = name or "<anonim>"
        self.params = params            # [(nama, default_node|None)]
        self.body = body
        self.closure = closure
        self.body_is_block = body_is_block
        self.is_view = is_view
        self.syarat = syarat
        self.jamin = jamin
        self.izin = izin
        self.is_async = is_async
        self.param_types = dict(param_types) if param_types else {}
        self.return_type = return_type


class BuiltinFunction:
    def __init__(self, name, func, min_args=0, max_args=None):
        self.name = name
        self.func = func                # func(interp, args, node)
        self.min_args = min_args
        self.max_args = max_args


class BoundMethod:
    def __init__(self, obj, name):
        self.obj = obj
        self.name = name


class _TaskCancelled(Exception):
    pass


class TaskHandle:
    """Handle tugas `jalankan latar` (konkurensi terstruktur)."""

    def __init__(self, name="<latar>"):
        self.name = name
        self.thread = None
        self.result = None
        self.error = None
        self.error_handled = False
        self.done_event = threading.Event()
        self.cancel_event = threading.Event()

    def __ns_type__(self):
        return "task"

    def __ns_str__(self):
        state = "selesai" if self.done_event.is_set() else "berjalan"
        return f"<task {self.name} {state}>"

    def __ns_members__(self):
        return ["tunggu", "wait", "join", "selesai", "done", "hasil",
                "result", "batal", "cancel", "galat", "error"]

    def __ns_get__(self, name):
        if name in self.__ns_members__():
            return NSBoundMethod(self, name)
        raise KeyError(name)

    def _wait(self, interp, node):
        if self.thread is not None and \
                threading.current_thread() is not self.thread:
            self.thread.join()
        if self.error is not None:
            self.error_handled = True
            if isinstance(self.error, MohedeError):
                raise self.error
            interp.error(str(self.error), node)
        return self.result

    def __ns_call__(self, name, args, interp, node):
        if name in ("tunggu", "wait", "join"):
            return self._wait(interp, node)
        if name in ("selesai", "done", "isSelesai"):
            return self.done_event.is_set()
        if name in ("hasil", "result"):
            return self._wait(interp, node)
        if name in ("batal", "cancel"):
            self.cancel_event.set()
            return True
        if name in ("galat", "error"):
            if not self.done_event.is_set() or self.error is None:
                return None
            self.error_handled = True
            return getattr(self.error, "message", str(self.error))
        interp.error(f"Method task '{name}' tidak dikenal", node)


class ChannelHandle:
    """Saluran message-passing aman antar thread (`saluran`)."""

    def __init__(self, capacity=0):
        capacity = int(capacity) if capacity else 0
        self.capacity = capacity
        self._queue = _queue.Queue(maxsize=capacity)
        self._closed = False
        self._lock = threading.Lock()

    def __ns_type__(self):
        return "saluran"

    def __ns_str__(self):
        return f"<saluran kapasitas={self.capacity}>"

    def __ns_members__(self):
        return ["kirim", "send", "masukkan", "terima", "recv", "ambil",
                "cobaKirim", "cobaTerima", "tutup", "close", "panjang",
                "ukuran", "kapasitas", "ditutup"]

    def __ns_get__(self, name):
        if name in ("kapasitas", "capacity"):
            return self.capacity
        if name in ("ditutup", "closed"):
            return self._closed
        if name in ("ukuran", "size"):
            return self._queue.qsize()
        if name in self.__ns_members__():
            return NSBoundMethod(self, name)
        raise KeyError(name)

    def _is_closed(self):
        with self._lock:
            return self._closed

    def __ns_call__(self, name, args, interp, node):
        if name in ("kirim", "send", "masukkan"):
            if not args:
                interp.error("saluran.kirim(value) butuh nilai", node)
            value = args[0]
            while True:
                if self._is_closed():
                    interp.error("Saluran sudah ditutup; tidak dapat "
                                 "mengirim", node)
                try:
                    self._queue.put(value, timeout=0.05)
                    return True
                except _queue.Full:
                    continue
        if name in ("terima", "recv", "ambil"):
            while True:
                try:
                    return self._queue.get(timeout=0.05)
                except _queue.Empty:
                    if self._is_closed():
                        return None
                    continue
        if name == "cobaKirim":
            if not args or self._is_closed():
                return False
            try:
                self._queue.put_nowait(args[0])
                return True
            except _queue.Full:
                return False
        if name == "cobaTerima":
            try:
                return self._queue.get_nowait()
            except _queue.Empty:
                return None
        if name in ("tutup", "close"):
            with self._lock:
                self._closed = True
            return True
        if name in ("panjang", "size", "ukuran"):
            return self._queue.qsize()
        interp.error(f"Method saluran '{name}' tidak dikenal", node)


class MohedeClass:
    """Representasi kelas OOP Mohede (`kelas Nama [warisi Induk]`)."""

    def __init__(self, name, parent, field_decls, methods, closure):
        self.name = name
        self.parent = parent            # MohedeClass | None
        self.field_decls = field_decls  # [ast.LetDecl]
        self.methods = methods          # {name: MohedeFunction}
        self.closure = closure
        self.traits = set()             # set of trait names

    def lookup_method(self, name):
        cur = self
        while cur is not None:
            if name in cur.methods:
                return cur.methods[name], cur
            cur = cur.parent
        return None, None

    def is_subclass_of(self, other):
        cur = self
        while cur is not None:
            if cur is other:
                return True
            cur = cur.parent
        return False

    def implements_trait(self, trait_name):
        cur = self
        while cur is not None:
            if trait_name in cur.traits:
                return True
            cur = cur.parent
        return False

    def __ns_type__(self):
        return "class"

    def __ns_str__(self):
        return f"<kelas {self.name}>"


class MohedeTrait:
    """Representasi sifat/antarmuka Mohede (`sifat Nama { ... }`)."""

    def __init__(self, name, method_sigs, default_methods):
        self.name = name
        self.method_sigs = method_sigs          # {name: ast.TraitMethodSig}
        self.default_methods = default_methods  # {name: MohedeFunction}

    def __ns_type__(self):
        return "trait"

    def __ns_str__(self):
        return f"<sifat {self.name}>"


class SuperProxy:
    """Proxy `induk` untuk memanggil metode kelas induk di dalam metode kelas."""

    def __init__(self, instance, parent_cls):
        self.instance = instance
        self.parent_cls = parent_cls

    def __ns_type__(self):
        return f"induk<{self.parent_cls.name}>"

    def __ns_str__(self):
        return f"<induk {self.parent_cls.name}>"

    def __ns_get__(self, name):
        fn, owner = self.parent_cls.lookup_method(name)
        if fn is None:
            raise KeyError(name)
        return InstanceMethod(self.instance, fn, owner)


class InstanceMethod:
    """Metode terikat pada sebuah MohedeInstance (`ini` & `induk`)."""

    def __init__(self, instance, func, owner_cls):
        self.instance = instance
        self.func = func
        self.owner_cls = owner_cls


class MohedeInstance:
    """Objek hasil instansiasi `NamaKelas(...)`."""

    def __init__(self, cls):
        self.cls = cls
        self.fields = {}

    def __ns_type__(self):
        return self.cls.name

    def __ns_str__(self):
        return f"<{self.cls.name}>"

    def __ns_members__(self):
        names = list(self.fields.keys())
        cur = self.cls
        while cur is not None:
            for m in cur.methods:
                if m not in names:
                    names.append(m)
            cur = cur.parent
        return names

    def __ns_get__(self, name):
        if name in self.fields:
            return self.fields[name]
        fn, owner = self.cls.lookup_method(name)
        if fn is not None:
            return InstanceMethod(self, fn, owner)
        raise KeyError(name)

    def __ns_set__(self, name, value, interp, node):
        self.fields[name] = value


class Namespace:
    """Hasil module/komponen/import: sekumpulan anggota bernama."""

    def __init__(self, name, env, kind="modul"):
        self.name = name
        self.env = env
        self.kind = kind

    def member_names(self, exclude_ids=()):
        return [k for k, v in self.env.vars.items()
                if id(v) not in exclude_ids]


class TargetRef:
    def __init__(self, getter, setter, description):
        self.getter = getter
        self.setter = setter
        self.description = description


# ======================================================================
# Interpreter
# ======================================================================
_TYPE_ALIASES = {
    "int": "int", "integer": "int", "bulat": "int",
    "float": "float", "pecahan": "float",
    "string": "string", "teks": "string", "str": "string",
    "bool": "bool", "boolean": "bool", "logika": "bool",
    "list": "list", "array": "list", "daftar": "list",
    "map": "map", "dict": "dict", "objek": "map",
    "number": "number", "angka": "number",
    "null": "null", "nil": "null", "kosong": "null",
    "tugas": "function", "fn": "function", "fungsi": "function",
    "function": "function",
    "any": "any", "semua": "any",
}

_LIST_METHODS = {"push", "pop", "len", "length", "contains", "includes",
                 "index", "join", "peta", "map", "saring", "filter",
                 "lipat", "reduce", "urut", "sort", "balik", "reverse",
                 "irisan", "slice", "jumlah", "sum"}
_STR_METHODS = {"upper", "lower", "trim", "len", "length", "split",
                "contains", "includes", "replace", "ganti", "potong",
                "startswith", "endswith"}
_DICT_METHODS = {"keys", "values", "get", "len", "length", "contains",
                 "includes"}


_INTI_STMT_LABELS = {
    ast.StructDecl: "struktur",
    ast.UnionDecl: "gabungan",
    ast.EnumDecl: "enum",
    ast.ExternDecl: "eksternal",
    ast.StaticDecl: "statis",
    ast.UnsafeBlock: "bahaya",
    ast.DeferStmt: "tunda",
    ast.InlineAsmStmt: "rakitan",
    ast.CompileAssertStmt: "pastikan_kompilasi",
}

_INTI_EXPR_LABELS = {
    ast.CastExpr: "konversi 'sebagai'",
    ast.AddrOfExpr: "alamat memori '&'",
    ast.DerefExpr: "dereferensi pointer '*'",
    ast.MoveExpr: "pemindahan kepemilikan 'pindah'",
    ast.StructInitExpr: "inisialisasi struktur",
    ast.EnumVariantExpr: "varian enum '::'",
    ast.ArrayRepeatExpr: "array statis '[nilai; N]'",
    ast.SliceExpr: "irisan '[a..b]'",
    ast.UnsafeBlock: "blok 'bahaya'",
}


class Interpreter:
    """Stack sumber & kedalaman panggilan disimpan per-thread agar aman
    dipakai HTTP server v2 yang menangani request di thread lain."""

    def __init__(self):
        self._tls = threading.local()
        self.import_cache = {}
        self.importing = set()
        self._builtin_value_ids = set()
        self.tracer = None
        self._reactive = {}
        self._persistent = {}
        self._state_lock = threading.RLock()
        self._orphan_tasks = []

    @property
    def file_stack(self):
        if not hasattr(self._tls, "file_stack"):
            self._tls.file_stack = []
        return self._tls.file_stack

    @file_stack.setter
    def file_stack(self, value):
        self._tls.file_stack = value

    @property
    def source_stack(self):
        if not hasattr(self._tls, "source_stack"):
            self._tls.source_stack = []
        return self._tls.source_stack

    @source_stack.setter
    def source_stack(self, value):
        self._tls.source_stack = value

    @property
    def call_depth(self):
        return getattr(self._tls, "call_depth", 0)

    @call_depth.setter
    def call_depth(self, value):
        self._tls.call_depth = value

    @property
    def view_buffers(self):
        if not hasattr(self._tls, "view_buffers"):
            self._tls.view_buffers = []
        return self._tls.view_buffers

    @property
    def _bg_frames(self):
        if not hasattr(self._tls, "bg_frames"):
            self._tls.bg_frames = []
        return self._tls.bg_frames

    @property
    def _cap_stack(self):
        if not hasattr(self._tls, "cap_stack"):
            self._tls.cap_stack = []
        return self._tls.cap_stack

    def _trace(self, jenis, node=None, nama=None, nilai=None, pesan=None):
        if self.tracer is not None:
            self.tracer.record(jenis, node=node, nama=nama,
                               nilai=nilai, pesan=pesan)

    # ---------------------------------------------------------- izin
    def _current_caps(self):
        stack = self._cap_stack
        return stack[-1] if stack else None

    def _effective_caps(self, declared):
        current = self._current_caps()
        if declared is None:
            return current
        declared_set = set(declared)
        if "murni" in declared_set:
            effective = set()
        elif "semua" in declared_set:
            effective = None
        else:
            effective = declared_set
        if current is None:
            return effective
        if effective is None:
            return current
        return current & effective

    def require_capability(self, cap, node=None, what="operasi ini"):
        caps = self._current_caps()
        if caps is not None and cap not in caps:
            self.error(
                f"Izin '{cap}' tidak dimiliki konteks saat ini saat "
                f"mencoba {what}; deklarasikan izin({cap}) pada "
                f"fungsi/blok yang membutuhkannya", node)

    # ---------------------------------------------------------- reaktif & kekal
    def _after_var_change(self, found_env, name, value, node=None):
        self._trace("variabel", node, nama=name, nilai=value)
        if not self._reactive and not self._persistent:
            return
        key = (id(found_env), name)
        if key in self._persistent:
            self._persist_value(name, value, node)
        queue = [(found_env, name)]
        visited = set()
        while queue:
            changed_env, changed_name = queue.pop(0)
            for (env_id, rname), reg in list(self._reactive.items()):
                if changed_name not in reg["deps"]:
                    continue
                if not self._env_resolves_to(reg["env"], changed_name,
                                             changed_env):
                    continue
                rkey = (env_id, rname)
                if rkey in visited:
                    continue
                visited.add(rkey)
                new_value = self.eval_expr(reg["expr"], reg["env"])
                reg["env"].vars[rname] = new_value
                self._trace("variabel", reg.get("node"), nama=rname,
                            nilai=new_value)
                if rkey in self._persistent:
                    self._persist_value(rname, new_value, reg.get("node"))
                queue.append((reg["env"], rname))

    def _env_resolves_to(self, env, name, target_env):
        current = env
        while current is not None:
            if name in current.vars:
                return current is target_env
            current = current.parent
        return False

    def _state_dir(self):
        override = os.environ.get("MOHEDE_STATE_DIR")
        if override:
            return Path(override)
        return Path.cwd() / ".mohede-state"

    def _persistent_path(self, name):
        safe = _re.sub(r"[^A-Za-z0-9_.-]", "_", str(name))
        return self._state_dir() / f"{safe}.json"

    def _load_persistent(self, name):
        path = self._persistent_path(name)
        if not path.is_file():
            return False, None
        try:
            import json as _json
            return True, python_to_ns(
                _json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            return False, None

    def _persist_value(self, name, value, node=None):
        import json as _json
        path = self._persistent_path(name)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(
                _json.dumps(ns_to_python(value, self, node),
                            ensure_ascii=False),
                encoding="utf-8")
            os.replace(tmp, path)
        except MohedeError:
            raise
        except Exception as exc:
            self.error(
                f"Gagal menyimpan variabel kekal '{name}': {exc}", node)

    # ---------------------------------------------------------- konkurensi
    def _push_bg_frame(self):
        frame = []
        self._bg_frames.append(frame)
        return frame

    def _join_bg_frame(self, frame):
        first_error = None
        for record in list(frame):
            if record.thread is not None and \
                    threading.current_thread() is not record.thread:
                record.thread.join()
            if first_error is None and record.error is not None \
                    and not getattr(record, "error_handled", False):
                first_error = record.error
        return first_error

    def _pop_bg_frame(self):
        if not self._bg_frames:
            return None
        frame = self._bg_frames.pop()
        return self._join_bg_frame(frame)

    def _register_bg(self, record, scoped=True):
        frames = self._bg_frames
        if frames:
            target = frames[-1] if scoped else frames[0]
            target.append(record)
        else:
            with self._state_lock:
                self._orphan_tasks.append(record)

    def _check_task_cancel(self, node=None):
        record = getattr(self._tls, "current_task", None)
        if record is not None and record.cancel_event.is_set():
            raise _TaskCancelled()

    def _launch_task(self, execute_fn, node=None, name="<task>",
                     scoped=False):
        """Jalankan ``execute_fn()`` pada thread task.

        ``scoped=True`` dipakai oleh ``jalankan latar`` (konkurensi
        terstruktur: selesai sebelum blok/fungsi berakhir).
        ``scoped=False`` dipakai oleh fungsi ``asinkron`` dan varian
        ``*Asinkron`` agar task yang dikembalikan dari fungsi pembantu
        atau dibuat di dalam loop tetap berjalan paralel sampai
        di-``tunggu`` (dan tetap di-join pada frame terluar).
        """
        captured_file = self.file_stack[-1] \
            if self.file_stack else "<input>"
        captured_source = self.source_stack[-1] \
            if self.source_stack else ""
        caps_snapshot = self._current_caps()
        caps_copy = set(caps_snapshot) \
            if caps_snapshot is not None else None
        record = TaskHandle(name)

        def runner():
            self.file_stack = [captured_file]
            self.source_stack = [captured_source]
            self._tls.current_task = record
            self._cap_stack.append(caps_copy)
            self._push_bg_frame()
            try:
                record.result = execute_fn()
            except _TaskCancelled:
                record.result = None
            except (BreakSignal, ContinueSignal) as sig:
                try:
                    self.error(
                        "'break'/'continue' tidak boleh melintasi batas "
                        "latar", sig.node)
                except MohedeError as err:
                    record.error = err
            except BaseException as exc:  # simpan untuk diangkat saat join
                record.error = exc
            finally:
                nested_error = self._pop_bg_frame()
                if nested_error is not None and record.error is None:
                    record.error = nested_error
                self._cap_stack.pop()
                self._tls.current_task = None
                record.done_event.set()

        thread = threading.Thread(target=runner, daemon=True,
                                  name="mohede-latar")
        record.thread = thread
        self._register_bg(record, scoped=scoped)
        thread.start()
        return record

    def _launch_background(self, body, env, node, name="<latar>"):
        snapshot_env = env.clone_chain()

        def execute_fn():
            try:
                self._exec_block(body, snapshot_env)
            except ReturnSignal as sig:
                return sig.value
            return None

        return self._launch_task(execute_fn, node, name, scoped=True)

    # ---------------------------------------------------------- util error
    def error(self, message, node=None, kind="Error Runtime"):
        filename = self.file_stack[-1] if self.file_stack else "<input>"
        source = self.source_stack[-1] if self.source_stack else ""
        line = getattr(node, "line", 1) or 1
        col = getattr(node, "col", 1) or 1
        raise MohedeError(message, line, col, filename, source, kind=kind)

    def _current_dir(self):
        if self.file_stack:
            return Path(self.file_stack[-1]).resolve().parent
        return Path.cwd()

    # ---------------------------------------------------------- publik
    def make_global_env(self):
        env = Environment()
        self._install_builtins(env)
        return env

    def run_source(self, source, filename="<input>"):
        """Jalankan kode sumber; mengembalikan global environment-nya."""
        tokens = Lexer(source, filename).tokenize()
        program = Parser(tokens, filename, source).parse()
        env = self.make_global_env()
        self.execute(program, env, filename, source)
        return env

    def execute(self, program, env, filename, source):
        self.file_stack.append(filename)
        self.source_stack.append(source)
        self._push_bg_frame()
        try:
            self._exec_statements(program.statements, env)
        except ReturnSignal as sig:
            self.error("'return' hanya boleh di dalam fungsi", sig.node)
        except BreakSignal as sig:
            self.error("'break' hanya boleh di dalam perulangan", sig.node)
        except ContinueSignal as sig:
            self.error("'continue' hanya boleh di dalam perulangan",
                       sig.node)
        finally:
            import sys as _sys
            join_error = self._pop_bg_frame()
            self.file_stack.pop()
            self.source_stack.pop()
            if join_error is not None and _sys.exc_info()[0] is None:
                raise join_error

    def eval_repl_chunk(self, program, env, filename, source):
        """REPL: satu ExprStmt dievaluasi & nilainya dikembalikan."""
        self.file_stack.append(filename)
        self.source_stack.append(source)
        self._push_bg_frame()
        try:
            stmts = program.statements
            if len(stmts) == 1 and isinstance(stmts[0], ast.ExprStmt):
                return ('expr', self.eval_expr(stmts[0].expr, env))
            self._exec_statements(stmts, env)
            return ('stmt', None)
        except ReturnSignal as sig:
            self.error("'return' hanya boleh di dalam fungsi", sig.node)
        except (BreakSignal, ContinueSignal) as sig:
            self.error("Break/continue hanya boleh di dalam perulangan",
                       sig.node)
        finally:
            import sys as _sys
            join_error = self._pop_bg_frame()
            self.file_stack.pop()
            self.source_stack.pop()
            if join_error is not None and _sys.exc_info()[0] is None:
                raise join_error

    # ---------------------------------------------------------- statements
    def _exec_statements(self, statements, env):
        for stmt in statements:
            self.exec_stmt(stmt, env)

    def _exec_block(self, block, env):
        child = Environment(env)
        self._push_bg_frame()
        body_exc = None
        try:
            self._exec_statements(block.statements, child)
        except BaseException as exc:  # gabung task latar dulu, lalu ulang
            body_exc = exc
        join_error = self._pop_bg_frame()
        if body_exc is not None:
            raise body_exc
        if join_error is not None:
            raise join_error

    def _loop_bulat(self, node, env):
        """Resolusi nama satu kali untuk blok datar yang hanya mengubah bilangan bulat."""
        if (self.tracer is not None or self._reactive or self._persistent
                or threading.active_count() != 1 or not node.body.statements):
            return False
        import operator
        banding = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
        operasi = {"+=": operator.add, "-=": operator.sub, "*=": operator.mul,
                   "=": lambda _, nilai: nilai}
        aritmetika = {"+": operator.add, "-": operator.sub, "*": operator.mul, "%": operator.mod}
        cond = node.condition
        if not isinstance(cond, ast.Binary) or cond.op not in banding:
            return False

        def pemilik(var):
            if not isinstance(var, ast.Var):
                return None
            scope = env
            while scope is not None and var.name not in scope.vars:
                scope = scope.parent
            if scope is not None and type(scope.vars[var.name]) is int:
                return scope
            return None

        def baca(expr):
            if isinstance(expr, ast.Literal) and type(expr.value) is int:
                return lambda: expr.value
            if isinstance(expr, ast.Binary) and expr.op in aritmetika:
                if expr.op == "%" and not (isinstance(expr.right, ast.Literal)
                                           and type(expr.right.value) is int and expr.right.value > 0):
                    return None
                kiri, kanan = baca(expr.left), baca(expr.right)
                if kiri and kanan:
                    op = aritmetika[expr.op]
                    return lambda: op(kiri(), kanan())
                return None
            scope = pemilik(expr)
            if scope is not None:
                return lambda: scope.vars[expr.name]
            return None

        kiri, kanan = baca(cond.left), baca(cond.right)
        if not kiri or not kanan:
            return False
        langkah = []
        for stmt in node.body.statements:
            if not isinstance(stmt, ast.ExprStmt) or not isinstance(stmt.expr, ast.AssignExpr):
                return False
            expr = stmt.expr
            scope = pemilik(expr.target)
            operand = baca(expr.value)
            if scope is None or operand is None or expr.op not in operasi:
                return False
            name = expr.target.name
            if name in scope.consts or scope.var_types.get(name) not in (None, "bulat", "int"):
                return False
            langkah.append((scope.vars, name, operasi[expr.op], operand))
        uji = banding[cond.op]
        while uji(kiri(), kanan()):
            for variables, name, op, operand in langkah:
                variables[name] = op(variables[name], operand())
        return True

    def exec_stmt(self, node, env):
        if isinstance(node, ast.LetDecl):
            if getattr(node, "attrs", None):
                self._reject_inti_only("atribut sistem '@...'", node)
            value = None
            if node.value is not None:
                value = self.eval_expr(node.value, env)
            if getattr(node, "persistent", False):
                found_stored, stored_value = self._load_persistent(
                    node.name)
                if found_stored:
                    value = stored_value
            if node.type_name:
                self._check_type(value, node.type_name, node, env=env)
            env.define(node.name, value, node.is_const, self, node,
                       type_name=node.type_name)
            self._trace("variabel", node, nama=node.name, nilai=value)
            if getattr(node, "persistent", False):
                self._persistent[(id(env), node.name)] = {
                    "env": env, "name": node.name}
                self._persist_value(node.name, value, node)
            if getattr(node, "reactive", False) and node.value is not None:
                self._reactive[(id(env), node.name)] = {
                    "expr": node.value,
                    "env": env,
                    "deps": _collect_var_names(node.value),
                    "node": node,
                }
        elif isinstance(node, ast.ExprStmt):
            val = self.eval_expr(node.expr, env)
            if self.view_buffers and self.view_buffers[-1] is not None \
                    and not isinstance(node.expr, (ast.AssignExpr, ast.UpdateExpr)):
                if isinstance(val, str):
                    self.view_buffers[-1].append(val)
        elif isinstance(node, ast.Block):
            self._exec_block(node, env)
        elif isinstance(node, ast.FnDecl):
            if getattr(node, "is_export", False) or getattr(node, "attrs", None):
                self._reject_inti_only("deklarasi fungsi sistem (@atribut/ekspor)", node)
            func = MohedeFunction(
                node.name, node.params, node.body,
                env.with_type_params(node), True, syarat=node.syarat,
                jamin=node.jamin, izin=node.izin,
                is_async=getattr(node, "is_async", False),
                param_types=getattr(node, "param_types", None),
                return_type=getattr(node, "return_type", None))
            env.define(node.name, func, False, self, node)
        elif isinstance(node, ast.BackgroundStmt):
            self._launch_background(node.body, env, node)
        elif isinstance(node, ast.IzinBlockStmt):
            self._cap_stack.append(
                self._effective_caps(node.caps))
            try:
                self._exec_block(node.body, env)
            finally:
                self._cap_stack.pop()
        elif isinstance(node, ast.KompilasiStmt):
            # Deklarasi di blok kompilasi terlihat sesudahnya (scope sama).
            self._exec_statements(node.body.statements, env)
        elif isinstance(node, ast.ViewDecl):
            func = MohedeFunction(node.name, node.params, node.body,
                                env, True, is_view=True)
            env.define(node.name, func, False, self, node)
        elif isinstance(node, (ast.ComponentDecl, ast.ModuleDecl)):
            kind = "komponen" if isinstance(node, ast.ComponentDecl) \
                else "modul"
            ns_env = Environment(env)
            try:
                self._exec_statements(node.body.statements, ns_env)
            except ReturnSignal as sig:
                self.error("'return' hanya boleh di dalam fungsi", sig.node)
            except (BreakSignal, ContinueSignal):
                self.error("'break'/'continue' hanya boleh di dalam "
                           "perulangan", node)
            env.define(node.name, Namespace(node.name, ns_env, kind),
                       False, self, node)
        elif isinstance(node, ast.ClassDecl):
            parent_cls = None
            if node.parent is not None:
                parent_val = self._resolve_dotted_name(node.parent, env, node)
                if not isinstance(parent_val, MohedeClass):
                    self.error(
                        f"Kelas induk '{node.parent}' bukan sebuah kelas", node)
                parent_cls = parent_val
            class_env = env.with_type_params(node)
            methods = {}
            for m in node.methods:
                methods[m.name] = MohedeFunction(
                    m.name, m.params, m.body, class_env.with_type_params(m), True,
                    syarat=getattr(m, "syarat", None),
                    jamin=getattr(m, "jamin", None),
                    izin=getattr(m, "izin", None),
                    is_async=getattr(m, "is_async", False),
                    param_types=getattr(m, "param_types", None),
                    return_type=getattr(m, "return_type", None))
            cls_obj = MohedeClass(
                node.name, parent_cls, node.fields, methods, class_env)
            env.define(node.name, cls_obj, False, self, node)
        elif isinstance(node, ast.TraitDecl):
            sigs = {}
            defaults = {}
            for m in node.methods:
                sigs[m.name] = m
                if m.default_body is not None:
                    defaults[m.name] = MohedeFunction(
                        m.name, m.params, m.default_body, env, True,
                        is_async=getattr(m, "is_async", False),
                        param_types=getattr(m, "param_types", None),
                        return_type=getattr(m, "return_type", None))
            env.define(node.name, MohedeTrait(node.name, sigs, defaults),
                       False, self, node)
        elif isinstance(node, ast.ImplDecl):
            target_cls = self._resolve_dotted_name(node.target_name, env, node)
            if not isinstance(target_cls, MohedeClass):
                self.error(f"Target '{node.target_name}' pada 'terapkan' bukan kelas", node)
            for m in node.methods:
                target_cls.methods[m.name] = MohedeFunction(
                    m.name, m.params, m.body, env.with_type_params(node).with_type_params(m), True,
                    syarat=getattr(m, "syarat", None),
                    jamin=getattr(m, "jamin", None),
                    izin=getattr(m, "izin", None),
                    is_async=getattr(m, "is_async", False),
                    param_types=getattr(m, "param_types", None),
                    return_type=getattr(m, "return_type", None))
            if node.trait_name:
                trait_obj = self._resolve_dotted_name(node.trait_name, env, node)
                if not isinstance(trait_obj, MohedeTrait):
                    self.error(f"'{node.trait_name}' bukan sebuah sifat", node)
                for mname, d_fn in trait_obj.default_methods.items():
                    if mname not in target_cls.methods:
                        target_cls.methods[mname] = d_fn
                for mname in trait_obj.method_sigs:
                    fn, _ = target_cls.lookup_method(mname)
                    if fn is None:
                        self.error(
                            f"Kelas '{target_cls.name}' belum mengimplementasikan metode wajib '{mname}' dari sifat '{trait_obj.name}'",
                            node)
                target_cls.traits.add(trait_obj.name)
        elif isinstance(node, ast.ImportStmt):
            namespace = self._exec_import(node)
            env.define(node.alias or namespace.name, namespace,
                       False, self, node)
        elif isinstance(node, ast.IfStmt):
            cond_value = truthy(self.eval_expr(node.condition, env))
            self._trace("cabang", node, nilai=cond_value)
            if cond_value:
                self._exec_block(node.then_block, env)
            elif node.else_branch is not None:
                if isinstance(node.else_branch, ast.Block):
                    self._exec_block(node.else_branch, env)
                else:
                    self.exec_stmt(node.else_branch, env)
        elif isinstance(node, ast.WhileStmt):
            if self._loop_bulat(node, env):
                return
            while truthy(self.eval_expr(node.condition, env)):
                self._check_task_cancel(node)
                self._trace("cabang", node, nilai=True)
                try:
                    self._exec_block(node.body, env)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
        elif isinstance(node, ast.ForInStmt):
            iterable = self.eval_expr(node.iterable, env)
            items = self._iter_items(iterable, node)
            for item in items:
                self._check_task_cancel(node)
                loop_env = Environment(env)
                loop_env.define(node.var_name, item, False, self, node)
                self._trace("variabel", node, nama=node.var_name,
                            nilai=item)
                try:
                    self._exec_block(node.body, loop_env)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
        elif isinstance(node, ast.ForRangeStmt):
            start_v = self.eval_expr(node.start, env)
            end_v = self.eval_expr(node.end, env)
            if not is_number(start_v) or not is_number(end_v):
                self.error("Perulangan 'hitung/untuk ... sampai ...' butuh angka bulat", node)
            start_i = int(start_v)
            end_i = int(end_v)
            if node.step is not None:
                step_v = self.eval_expr(node.step, env)
                if not is_number(step_v):
                    self.error("'langkah' pada perulangan harus berupa angka", node)
                step_i = int(step_v)
                if step_i == 0:
                    self.error("'langkah' pada perulangan tidak boleh 0", node)
            else:
                step_i = 1 if start_i <= end_i else -1
            cur = start_i
            while (cur <= end_i) if step_i > 0 else (cur >= end_i):
                self._check_task_cancel(node)
                loop_env = Environment(env)
                loop_env.define(node.var_name, cur, False, self, node)
                self._trace("variabel", node, nama=node.var_name,
                            nilai=cur)
                try:
                    self._exec_block(node.body, loop_env)
                except ContinueSignal:
                    cur += step_i
                    continue
                except BreakSignal:
                    break
                cur += step_i
        elif isinstance(node, ast.RepeatStmt):
            count_value = self.eval_expr(node.count, env)
            if not is_number(count_value):
                self.error("'ulangi' butuh jumlah angka", node)
            count = int(count_value)
            if count < 0:
                self.error("'ulangi' butuh jumlah >= 0", node)
            for _ in range(count):
                self._check_task_cancel(node)
                try:
                    self._exec_block(node.body, env)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
        elif isinstance(node, ast.TryStmt):
            try:
                self._exec_block(node.body, env)
            except MohedeError as err:
                catch_env = Environment(env)
                if node.catch_var:
                    message = (f"{err.message} "
                               f"(baris {err.line}, kolom {err.col})")
                    catch_env.define(node.catch_var, message,
                                     False, self, node)
                self._exec_statements(node.catch_body.statements,
                                      catch_env)
            except RecursionError:
                catch_env = Environment(env)
                if node.catch_var:
                    catch_env.define(node.catch_var,
                                     "Rekursi terlalu dalam",
                                     False, self, node)
                self._exec_statements(node.catch_body.statements,
                                      catch_env)
        elif isinstance(node, ast.ForStmt):
            loop_env = Environment(env)
            if node.init is not None:
                self.exec_stmt(node.init, loop_env)
            while True:
                self._check_task_cancel(node)
                if node.condition is not None and not truthy(
                        self.eval_expr(node.condition, loop_env)):
                    break
                try:
                    self._exec_block(node.body, loop_env)
                except ContinueSignal:
                    pass
                except BreakSignal:
                    break
                if node.step is not None:
                    self.eval_expr(node.step, loop_env)
        elif isinstance(node, ast.ReturnStmt):
            value = None
            if node.value is not None:
                value = self.eval_expr(node.value, env)
            raise ReturnSignal(value, node)
        elif isinstance(node, ast.BreakStmt):
            raise BreakSignal(node)
        elif isinstance(node, ast.ContinueStmt):
            raise ContinueSignal(node)
        elif type(node) in _INTI_STMT_LABELS:
            self._reject_inti_only(_INTI_STMT_LABELS[type(node)], node)
        else:
            self.error(f"Pernyataan tidak dikenal: {node!r}", node)

    def _reject_inti_only(self, label, node):
        fname = self.file_stack[-1] if self.file_stack else "<berkas.mhd>"
        self.error(
            f"Konstruksi sistem '{label}' hanya tersedia pada profil inti (bare-metal), "
            f"tidak dapat dijalankan di interpreter profil aplikasi. "
            f"Kompilasi dengan: python mohede.py build {fname} --profil inti",
            node,
        )

    def _iter_items(self, value, node):
        if isinstance(value, list):
            return list(value)
        if isinstance(value, str):
            return list(value)
        if isinstance(value, dict):
            return list(value.keys())
        self.error(f"Tipe {type_name(value)} tidak dapat diulang "
                   f"(gunakan list, string, atau map)", node)

    def _resolve_dotted_name(self, dotted, env, node):
        parts = dotted.split(".")
        val = env.get(parts[0], self, node)
        for seg in parts[1:]:
            val = self._dot_get(val, seg, node)
        return val

    def _try_resolve_class(self, dotted, env):
        if env is None:
            return None
        parts = dotted.split(".")
        try:
            cur = env.get(parts[0])
            for seg in parts[1:]:
                if isinstance(cur, Namespace):
                    nxt = cur.env.get_local(seg)
                    if nxt is _MISSING:
                        return None
                    cur = nxt
                else:
                    return None
            return cur if isinstance(cur, MohedeClass) else None
        except KeyError:
            return None

    def _check_type(self, value, type_name_raw, node, env=None):
        if "<" in type_name_raw and type_name_raw.endswith(">"):
            type_name_raw = type_name_raw.split("<", 1)[0].strip()
        if type_name_raw.endswith("?") and len(type_name_raw) > 1:
            if value is None:
                return
            type_name_raw = type_name_raw[:-1]
        if env is not None and type_name_raw in env.type_bounds:
            for bound in env.type_bounds[type_name_raw]:
                trait = self._resolve_dotted_name(bound, env, node)
                if not isinstance(trait, MohedeTrait):
                    self.error(f"Batas generik '{bound}' bukan sifat", node)
                if not isinstance(value, MohedeInstance) or not value.cls.implements_trait(trait.name):
                    self.error(f"Tipe tidak memenuhi sifat {bound} untuk {type_name_raw}", node)
            return
        key = type_name_raw.lower()
        normalized = _TYPE_ALIASES.get(key)
        if normalized is None:
            target_cls = self._try_resolve_class(type_name_raw, env)
            if target_cls is not None:
                ok = isinstance(value, MohedeInstance) \
                    and value.cls.is_subclass_of(target_cls)
                if not ok:
                    self.error(
                        f"Tipe tidak cocok: diharapkan {type_name_raw}, "
                        f"mendapat {type_name(value)} "
                        f"(nilai: {stringify(value, True)})", node)
                return
            if env is not None:
                try:
                    maybe_trait = env.get(type_name_raw)
                    if isinstance(maybe_trait, MohedeTrait):
                        if not (isinstance(value, MohedeInstance) and value.cls.implements_trait(maybe_trait.name)):
                            self.error(
                                f"Tipe tidak cocok: diharapkan sifat {type_name_raw}, "
                                f"mendapat {type_name(value)}", node)
                        return
                except KeyError:
                    pass
            self.error(f"Nama tipe tidak dikenal: '{type_name_raw}' "
                       f"(pilihan: bulat, pecahan, angka, teks, logika, "
                       f"daftar, objek, kosong, tugas, semua, atau nama kelas)",
                       node)
        ok = True
        if normalized == "int":
            ok = is_int(value)
        elif normalized == "float":
            ok = isinstance(value, float) or is_int(value)
        elif normalized == "number":
            ok = is_number(value)
        elif normalized == "string":
            ok = isinstance(value, str)
        elif normalized == "bool":
            ok = isinstance(value, bool)
        elif normalized == "list":
            ok = isinstance(value, list)
        elif normalized in ("map", "dict"):
            ok = isinstance(value, dict)
        elif normalized == "null":
            ok = value is None
        elif normalized == "function":
            ok = isinstance(value, (MohedeFunction, BuiltinFunction,
                                    BoundMethod, NSBoundMethod, InstanceMethod))
        elif normalized == "any":
            ok = True
        if not ok:
            self.error(f"Tipe tidak cocok: diharapkan {type_name_raw}, "
                       f"mendapat {type_name(value)} "
                       f"(nilai: {stringify(value, True)})", node)

    # ---------------------------------------------------------- import
    def _exec_import(self, node):
        resolved, candidates = resolve_import_path(
            node.path, self._current_dir())
        if resolved is None:
            tried = ", ".join(str(c) for c in candidates)
            self.error(f"File import tidak ditemukan: '{node.path}' "
                       f"(dicari di: {tried})", node)
        default_alias = Path(node.path).stem
        target_alias = node.alias or default_alias
        key = str(resolved)
        if key in self.import_cache:
            cached = self.import_cache[key]
            return Namespace(target_alias, cached.env, "modul")
        if key in self.importing:
            self.error(f"Import sirkular terdeteksi: '{node.path}'", node)
        self.importing.add(key)
        try:
            source = resolved.read_text(encoding="utf-8-sig")
            tokens = Lexer(source, str(resolved)).tokenize()
            program = Parser(tokens, str(resolved), source).parse()
            module_env = self.make_global_env()
            self.execute(program, module_env, str(resolved), source)
        except OSError as exc:
            self.error(f"Gagal membaca file import '{node.path}': {exc}",
                       node)
        finally:
            self.importing.discard(key)
        # Hanya ekspor buatan pengguna (buang builtin bawaan interpreter).
        export_env = Environment()
        for name, value in module_env.vars.items():
            if id(value) in self._builtin_value_ids:
                continue
            export_env.vars[name] = value
            if name in module_env.consts:
                export_env.consts.add(name)
        namespace = Namespace(target_alias, export_env, "modul")
        self.import_cache[key] = namespace
        return namespace

    # ---------------------------------------------------------- ekspresi
    def eval_expr(self, node, env):
        if isinstance(node, ast.Literal):
            return node.value
        if isinstance(node, ast.Var):
            return env.get(node.name, self, node)
        if isinstance(node, ast.ListLiteral):
            items = []
            for e in node.elements:
                if isinstance(e, ast.Spread):
                    val = self.eval_expr(e.expr, env)
                    if not isinstance(val, list):
                        self.error(f"Spread '...' pada list membutuhkan list, mendapat {type_name(val)}", e)
                    items.extend(val)
                else:
                    items.append(self.eval_expr(e, env))
            return items
        if isinstance(node, ast.MapLiteral):
            result = {}
            for key_node, value_node in node.pairs:
                if key_node is None and isinstance(value_node, ast.Spread):
                    val = self.eval_expr(value_node.expr, env)
                    if not isinstance(val, dict):
                        self.error(f"Spread '...' pada map membutuhkan map, mendapat {type_name(val)}", value_node)
                    result.update(val)
                    continue
                key = self.eval_expr(key_node, env)
                if not isinstance(key, (str, int, float, bool)) \
                        and key is not None:
                    self.error(f"Kunci map harus string/angka/bool, "
                               f"mendapat {type_name(key)}", node)
                result[key] = self.eval_expr(value_node, env)
            return result
        if isinstance(node, ast.Ternary):
            if truthy(self.eval_expr(node.condition, env)):
                return self.eval_expr(node.then_expr, env)
            return self.eval_expr(node.else_expr, env)
        if isinstance(node, ast.ClientBlock):
            from .transpiler import UnsupportedFeature
            from .transpiler_js import transpile_js_block
            try:
                return transpile_js_block(node.body)
            except UnsupportedFeature as err:
                self.error(err.feature, err.node or node)
        if isinstance(node, ast.Binary):
            return self._eval_binary(node, env)
        if isinstance(node, ast.Unary):
            operand = self.eval_expr(node.operand, env)
            if node.op == "!":
                return not truthy(operand)
            if node.op == "~":
                if not is_int(operand):
                    self.error(f"Unary '~' membutuhkan bilangan bulat, mendapat "
                               f"{type_name(operand)}", node)
                return ~operand
            if node.op == "-":
                if not is_number(operand):
                    self.error(f"Unary '-' membutuhkan angka, mendapat "
                               f"{type_name(operand)}", node)
                return -operand
            if node.op == "+":
                if not is_number(operand):
                    self.error(f"Unary '+' membutuhkan angka, mendapat "
                               f"{type_name(operand)}", node)
                return +operand
            self.error(f"Operator unary tidak dikenal: {node.op}", node)
        if isinstance(node, ast.AssignExpr):
            ref = self._resolve_target(node.target, env)
            if node.op == "=":
                value = self.eval_expr(node.value, env)
            else:
                current = ref.getter()
                operand = self.eval_expr(node.value, env)
                value = self._binary_op(node.op[:-1], current, operand,
                                        node)
            ref.setter(value)
            return value
        if isinstance(node, ast.UpdateExpr):
            ref = self._resolve_target(node.target, env)
            old = ref.getter()
            if not is_number(old):
                self.error(f"Operator '{node.op}' membutuhkan angka, "
                           f"mendapat {type_name(old)}", node)
            new = old + 1 if node.op == "++" else old - 1
            ref.setter(new)
            return new if node.prefix else old
        if isinstance(node, ast.Call):
            callee = self.eval_expr(node.callee, env)
            args = [self.eval_expr(a, env) for a in node.args]
            return self._call(callee, args, node)
        if isinstance(node, ast.Index):
            obj = self.eval_expr(node.obj, env)
            index = self.eval_expr(node.index, env)
            return self._index_get(obj, index, node)
        if isinstance(node, ast.Dot):
            obj = self.eval_expr(node.obj, env)
            return self._dot_get(obj, node.name, node)
        if isinstance(node, ast.Lambda):
            return MohedeFunction(
                node.name or "<anonim>", node.params,
                node.body, env, node.body_is_block,
                syarat=node.syarat, jamin=node.jamin,
                izin=node.izin,
                is_async=getattr(node, "is_async", False),
                param_types=getattr(node, "param_types", None),
                return_type=getattr(node, "return_type", None))
        if isinstance(node, ast.MatchExpr):
            return self._eval_match(node, env)
        if isinstance(node, ast.AwaitExpr):
            value = self.eval_expr(node.operand, env)
            if isinstance(value, TaskHandle):
                return value._wait(self, node)
            if isinstance(value, ChannelHandle):
                return value.__ns_call__("terima", [], self, node)
            return value
        if isinstance(node, ast.BackgroundExpr):
            return self._launch_background(node.body, env, node)
        if type(node) in _INTI_EXPR_LABELS:
            self._reject_inti_only(_INTI_EXPR_LABELS[type(node)], node)
        self.error(f"Ekspresi tidak dikenal: {node!r}", node)

    def _eval_match(self, node, env):
        subject = self.eval_expr(node.subject, env)
        for arm in node.arms:
            arm_env = Environment(env)
            matched = False
            if arm.is_default and not arm.patterns:
                matched = True
            else:
                for pat in arm.patterns:
                    if pat.kind == "wildcard":
                        matched = True
                        break
                    if pat.kind == "literal":
                        lit_val = self.eval_expr(pat.value, arm_env)
                        if values_equal(subject, lit_val):
                            matched = True
                            break
                    elif pat.kind == "range":
                        lo = self.eval_expr(pat.value[0], arm_env)
                        hi = self.eval_expr(pat.value[1], arm_env)
                        if not (is_number(lo) and is_number(hi)):
                            self.error(
                                "Rentang pola '..' membutuhkan batas angka",
                                pat)
                        if is_number(subject) and lo <= subject <= hi:
                            matched = True
                            break
                    elif pat.kind == "bind":
                        arm_env.define(pat.value, subject, False, self, pat)
                        matched = True
                        break
            if not matched:
                continue
            # Pastikan pola ikatan pada pola OR (mis. `pola 1 | x => x`) juga terikat
            for pat in arm.patterns:
                if pat.kind == "bind" and pat.value and pat.value not in arm_env.vars:
                    arm_env.define(pat.value, subject, False, self, pat)
            if arm.guard is not None:
                if not truthy(self.eval_expr(arm.guard, arm_env)):
                    continue
            if not arm.body_is_block:
                return self.eval_expr(arm.body, arm_env)
            self._push_bg_frame()
            body_exc = None
            last_val = None
            try:
                stmts = arm.body.statements
                for idx, st in enumerate(stmts):
                    if idx == len(stmts) - 1 and isinstance(st, ast.ExprStmt):
                        last_val = self.eval_expr(st.expr, arm_env)
                    else:
                        self.exec_stmt(st, arm_env)
            except BaseException as exc:
                body_exc = exc
            join_error = self._pop_bg_frame()
            if body_exc is not None:
                raise body_exc
            if join_error is not None:
                raise join_error
            return last_val
        return None

    def _eval_binary(self, node, env):
        op = node.op
        if op == "??":
            left = self.eval_expr(node.left, env)
            return self.eval_expr(node.right, env) if left is None else left
        if op == "&&":
            if not truthy(self.eval_expr(node.left, env)):
                return False
            return truthy(self.eval_expr(node.right, env))
        if op == "||":
            if truthy(self.eval_expr(node.left, env)):
                return True
            return truthy(self.eval_expr(node.right, env))
        left = self.eval_expr(node.left, env)
        right = self.eval_expr(node.right, env)
        if op == "==":
            return values_equal(left, right)
        if op == "!=":
            return not values_equal(left, right)
        if op == "in":
            return self._contains(right, left, node)
        if op in ("<", "<=", ">", ">="):
            return self._compare(op, left, right, node)
        return self._binary_op(op, left, right, node)

    def _compare(self, op, left, right, node):
        pairs = {
            "<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
            ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
        }
        if (is_number(left) and is_number(right)) or \
                (isinstance(left, str) and isinstance(right, str)):
            return pairs[op](left, right)
        self.error(f"Operator '{op}' tidak mendukung tipe "
                   f"{type_name(left)} dan {type_name(right)}", node)

    def _contains(self, container, item, node):
        if isinstance(container, list):
            return any(values_equal(item, e) for e in container)
        if isinstance(container, dict):
            try:
                return item in container
            except TypeError:
                self.error(f"Kunci map tidak valid: "
                           f"{stringify(item, True)}", node)
        if isinstance(container, str):
            if not isinstance(item, str):
                self.error("Pencarian di dalam string membutuhkan string",
                           node)
            return item in container
        self.error(f"Operator 'in' tidak mendukung tipe kanan "
                   f"{type_name(container)}", node)

    def _binary_op(self, op, left, right, node):
        if op in ("&", "|", "^", "<<", ">>", "+%", "-%", "*%"):
            if not (is_int(left) and is_int(right)):
                self.error(f"Operator '{op}' membutuhkan bilangan bulat, mendapat "
                           f"{type_name(left)} dan {type_name(right)}", node)
            if op == "&":
                return left & right
            if op == "|":
                return left | right
            if op == "^":
                return left ^ right
            if op == "<<":
                if right < 0 or right >= 64:
                    self.error("Jumlah geser bit '<<' harus di antara 0 dan 63", node)
                return _wrap_i64(left << right)
            if op == ">>":
                if right < 0 or right >= 64:
                    self.error("Jumlah geser bit '>>' harus di antara 0 dan 63", node)
                return left >> right
            if op == "+%":
                return _wrap_i64(left + right)
            if op == "-%":
                return _wrap_i64(left - right)
            if op == "*%":
                return _wrap_i64(left * right)
        if op == "+":
            if isinstance(left, str) or isinstance(right, str):
                return stringify(left) + stringify(right)
            if isinstance(left, list) and isinstance(right, list):
                return left + right
            if is_number(left) and is_number(right):
                return left + right
            self.error(f"Operator '+' tidak mendukung tipe "
                       f"{type_name(left)} dan {type_name(right)}", node)
        if op == "*":
            if isinstance(left, (str, list)) and is_int(right):
                return left * max(right, 0)
            if is_int(left) and isinstance(right, (str, list)):
                return right * max(left, 0)
        if not (is_number(left) and is_number(right)):
            self.error(f"Operator '{op}' membutuhkan angka, mendapat "
                       f"{type_name(left)} dan {type_name(right)}", node)
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                self.error("Pembagian dengan nol", node)
            return left / right
        if op == "%":
            if right == 0:
                self.error("Modulo dengan nol", node)
            return left % right
        if op == "**":
            try:
                result = left ** right
            except (OverflowError, ZeroDivisionError, ValueError) as exc:
                self.error(f"Tidak dapat menghitung {stringify(left)} ** "
                           f"{stringify(right)}: {exc}", node)
            if isinstance(result, complex):
                self.error("Hasil pangkat bukan bilangan real", node)
            return result
        self.error(f"Operator tidak dikenal: '{op}'", node)

    # ---------------------------------------------------------- target & akses
    def _resolve_target(self, target, env):
        interp = self
        if isinstance(target, ast.Var):
            name = target.name

            def getter(env=env, name=name, target=target):
                return env.get(name, interp, target)

            def setter(value, env=env, name=name, target=target):
                env.assign(name, value, interp, target)

            return TargetRef(getter, setter, f"variabel '{name}'")

        if isinstance(target, ast.Index):
            obj = self.eval_expr(target.obj, env)
            index = self.eval_expr(target.index, env)

            def getter(obj=obj, index=index, target=target):
                return interp._index_get(obj, index, target)

            def setter(value, obj=obj, index=index, target=target):
                interp._index_set(obj, index, value, target)

            return TargetRef(getter, setter, "elemen indeks")

        if isinstance(target, ast.Dot):
            obj = self.eval_expr(target.obj, env)
            name = target.name

            def getter(obj=obj, name=name, target=target):
                return interp._dot_get(obj, name, target)

            def setter(value, obj=obj, name=name, target=target):
                interp._dot_set(obj, name, value, target)

            return TargetRef(getter, setter, f"anggota '{name}'")

        self.error("Target penugasan tidak valid", target)

    def _index_get(self, obj, index, node):
        if isinstance(obj, (list, str)):
            label = "list" if isinstance(obj, list) else "string"
            if not is_int(index):
                self.error(f"Indeks {label} harus int, mendapat "
                           f"{type_name(index)}", node)
            pos = index if index >= 0 else len(obj) + index
            if pos < 0 or pos >= len(obj):
                self.error(f"Indeks {index} di luar jangkauan {label} "
                           f"(panjang {len(obj)})", node)
            return obj[pos]
        if isinstance(obj, dict):
            self._check_hashable(index, node)
            if index not in obj:
                available = ", ".join(stringify(k, True)
                                      for k in obj.keys()) or "(kosong)"
                self.error(f"Kunci {stringify(index, True)} tidak "
                           f"ditemukan pada map. Kunci tersedia: "
                           f"{available}", node)
            return obj[index]
        self.error(f"Tipe {type_name(obj)} tidak dapat diindeks", node)

    def _index_set(self, obj, index, value, node):
        if isinstance(obj, list):
            if not is_int(index):
                self.error(f"Indeks list harus int, mendapat "
                           f"{type_name(index)}", node)
            pos = index if index >= 0 else len(obj) + index
            if pos < 0 or pos >= len(obj):
                self.error(f"Indeks {index} di luar jangkauan list "
                           f"(panjang {len(obj)})", node)
            obj[pos] = value
            return
        if isinstance(obj, str):
            self.error("String bersifat immutable dan tidak dapat diubah "
                       "melalui indeks", node)
        if isinstance(obj, dict):
            self._check_hashable(index, node)
            obj[index] = value
            return
        self.error(f"Tipe {type_name(obj)} tidak dapat ditetapkan "
                   f"melalui indeks", node)

    def _check_hashable(self, key, node):
        if not isinstance(key, (str, int, float, bool)) and key is not None:
            self.error(f"Kunci map harus string/angka/bool/null, "
                       f"mendapat {type_name(key)}", node)

    def _dot_get(self, obj, name, node):
        if isinstance(obj, Namespace):
            value = obj.env.get_local(name)
            if value is not _MISSING:
                return value
            members = ", ".join(obj.member_names(
                self._builtin_value_ids)) or "(kosong)"
            label = "modul" if obj.kind == "modul" else "komponen"
            self.error(f"Anggota '{name}' tidak ditemukan pada {label} "
                       f"'{obj.name}'. Anggota tersedia: {members}", node)
        if isinstance(obj, dict):
            if name in obj:
                return obj[name]
            if name in _DICT_METHODS:
                return BoundMethod(obj, name)
            available = ", ".join(stringify(k, True)
                                  for k in obj.keys()) or "(kosong)"
            self.error(f"Kunci '{name}' tidak ditemukan pada map. "
                       f"Kunci tersedia: {available}", node)
        if isinstance(obj, list):
            if name in _LIST_METHODS:
                return BoundMethod(obj, name)
            self.error(f"Method list '{name}' tidak dikenal "
                       f"(tersedia: {', '.join(sorted(_LIST_METHODS))})",
                       node)
        if isinstance(obj, str):
            if name in _STR_METHODS:
                return BoundMethod(obj, name)
            self.error(f"Method string '{name}' tidak dikenal "
                       f"(tersedia: {', '.join(sorted(_STR_METHODS))})",
                       node)
        if hasattr(obj, "__ns_get__"):
            try:
                return obj.__ns_get__(name)
            except KeyError:
                members = []
                if hasattr(obj, "__ns_members__"):
                    members = obj.__ns_members__()
                available = ", ".join(members) or "(tidak ada)"
                self.error(f"Anggota '{name}' tidak ditemukan pada "
                           f"{type_name(obj)}. Anggota tersedia: "
                           f"{available}", node)
        self.error(f"Tipe {type_name(obj)} tidak memiliki anggota "
                   f"'{name}'", node)

    def _dot_set(self, obj, name, value, node):
        if isinstance(obj, Namespace):
            obj.env.set_local(name, value, self, node)
            return
        if isinstance(obj, dict):
            obj[name] = value
            return
        if hasattr(obj, "__ns_set__"):
            obj.__ns_set__(name, value, self, node)
            return
        self.error(f"Tidak dapat menetapkan anggota pada tipe "
                   f"{type_name(obj)}", node)

    # ---------------------------------------------------------- panggilan
    def _call(self, callee, args, node):
        if isinstance(callee, MohedeFunction):
            return self._call_function(callee, args, node)
        if isinstance(callee, InstanceMethod):
            return self._call_instance_method(callee, args, node)
        if isinstance(callee, MohedeClass):
            return self._instantiate_class(callee, args, node)
        if isinstance(callee, BuiltinFunction):
            if len(args) < callee.min_args:
                self.error(f"Fungsi '{callee.name}' membutuhkan minimal "
                           f"{callee.min_args} argumen, diberikan "
                           f"{len(args)}", node)
            if callee.max_args is not None and len(args) > callee.max_args:
                self.error(f"Fungsi '{callee.name}' menerima maksimal "
                           f"{callee.max_args} argumen, diberikan "
                           f"{len(args)}", node)
            return callee.func(self, args, node)
        if isinstance(callee, (BoundMethod, NSBoundMethod)):
            return self._call_bound_method(callee, args, node)
        hint = ""
        if isinstance(node, ast.Call):
            if isinstance(node.callee, ast.Var):
                hint = f" '{node.callee.name}'"
            elif isinstance(node.callee, ast.Dot):
                hint = f" '{node.callee.name}'"
        self.error(f"{stringify(callee, True)} (tipe "
                   f"{type_name(callee)}){hint} tidak dapat dipanggil",
                   node)

    def _call_function(self, func, args, node, extra_bindings=None):
        if getattr(func, "is_async", False):
            required = sum(1 for _, default in func.params
                           if default is None)
            if len(args) > len(func.params):
                self.error(f"Fungsi '{func.name}' menerima maksimal "
                           f"{len(func.params)} argumen, diberikan "
                           f"{len(args)}", node)
            if len(args) < required:
                self.error(f"Fungsi '{func.name}' membutuhkan minimal "
                           f"{required} argumen, diberikan {len(args)}",
                           node)
            return self._launch_task(
                lambda: self._call_function_sync(
                    func, args, node, extra_bindings),
                node, func.name)
        return self._call_function_sync(func, args, node, extra_bindings)

    def _call_function_sync(self, func, args, node, extra_bindings=None):
        required = sum(1 for _, default in func.params if default is None)
        if len(args) > len(func.params):
            self.error(f"Fungsi '{func.name}' menerima maksimal "
                       f"{len(func.params)} argumen, diberikan {len(args)}",
                       node)
        if len(args) < required:
            self.error(f"Fungsi '{func.name}' membutuhkan minimal "
                       f"{required} argumen, diberikan {len(args)}", node)
        if self.call_depth >= MAX_CALL_DEPTH:
            self.error("Batas kedalaman pemanggilan fungsi terlampaui "
                       "(kemungkinan rekursi tak berujung)", node)
        call_env = Environment(func.closure)
        if extra_bindings:
            for b_name, b_val in extra_bindings.items():
                call_env.define(b_name, b_val, False, self, node)
        param_types = getattr(func, "param_types", None) or {}
        for idx, (param_name, default) in enumerate(func.params):
            if idx < len(args):
                val = args[idx]
            else:
                val = self.eval_expr(default, call_env)
            declared_pt = param_types.get(param_name)
            if declared_pt:
                self._check_type(val, declared_pt, node, env=func.closure)
            call_env.define(param_name, val, False, self, node,
                            type_name=declared_pt)
        self.call_depth += 1
        buf = [] if getattr(func, "is_view", False) else None
        self.view_buffers.append(buf)
        self._cap_stack.append(
            self._effective_caps(getattr(func, "izin", None)))
        self._push_bg_frame()
        result = None
        pending = None
        try:
            syarat = getattr(func, "syarat", None)
            if syarat is not None and not truthy(
                    self.eval_expr(syarat, call_env)):
                self.error(
                    f"Pra-kondisi (syarat) fungsi '{func.name}' "
                    f"dilanggar", node)
            self._trace("panggilan", node, nama=func.name, nilai=list(args))
            if not func.body_is_block:
                result = self.eval_expr(func.body, call_env)
            else:
                try:
                    self._exec_statements(func.body.statements, call_env)
                    result = "".join(buf) if buf is not None else None
                except ReturnSignal as sig:
                    result = sig.value
            ret_type = getattr(func, "return_type", None)
            if ret_type:
                self._check_type(result, ret_type, node, env=func.closure)
            jamin = getattr(func, "jamin", None)
            if jamin is not None:
                call_env.define("hasil", result, False, self, node)
                if not truthy(self.eval_expr(jamin, call_env)):
                    self.error(
                        f"Pasca-kondisi (jamin) fungsi '{func.name}' "
                        f"dilanggar (hasil: {stringify(result, True)})",
                        node)
            self._trace("kembali", node, nama=func.name, nilai=result)
        except (BreakSignal, ContinueSignal):
            try:
                self.error("'break'/'continue' tidak boleh melintasi "
                           "batas fungsi", node)
            except MohedeError as err:
                pending = err
        except BaseException as exc:
            pending = exc
        finally:
            join_error = self._pop_bg_frame()
            self._cap_stack.pop()
            self.view_buffers.pop()
            self.call_depth -= 1
        if pending is not None:
            raise pending
        if join_error is not None:
            raise join_error
        return result

    def _call_instance_method(self, im, args, node):
        bindings = {"ini": im.instance}
        if im.owner_cls.parent is not None:
            bindings["induk"] = SuperProxy(im.instance, im.owner_cls.parent)
        return self._call_function(im.func, args, node, extra_bindings=bindings)

    def _instantiate_class(self, cls, args, node):
        inst = MohedeInstance(cls)
        # Inisialisasi field bawaan dari induk ke anak
        chain = []
        cur = cls
        while cur is not None:
            chain.append(cur)
            cur = cur.parent
        for c in reversed(chain):
            for fdecl in c.field_decls:
                val = self.eval_expr(fdecl.value, c.closure) if fdecl.value is not None else None
                if fdecl.type_name:
                    self._check_type(val, fdecl.type_name, fdecl, env=c.closure)
                inst.fields[fdecl.name] = val
        # Panggil konstruktor `baru` / `init` / `constructor` jika ada
        for ctor_name in ("baru", "init", "constructor"):
            fn, owner = cls.lookup_method(ctor_name)
            if fn is not None:
                self._call_instance_method(InstanceMethod(inst, fn, owner), args, node)
                return inst
        if args:
            self.error(
                f"Kelas '{cls.name}' tidak memiliki konstruktor 'baru(...)' tetapi diberi {len(args)} argumen",
                node,
            )
        return inst

    def _call_bound_method(self, method, args, node):
        obj, name = method.obj, method.name
        if hasattr(obj, "__ns_call__"):
            return obj.__ns_call__(name, args, self, node)

        def arity(min_a, max_a=None):
            max_a = min_a if max_a is None else max_a
            if not (min_a <= len(args) <= max_a):
                expected = str(min_a) if min_a == max_a else \
                    f"{min_a}..{max_a}"
                self.error(f"Method '{name}' membutuhkan {expected} "
                           f"argumen, diberikan {len(args)}", node)

        if isinstance(obj, list):
            if name == "push":
                arity(1, 16)
                obj.extend(args)
                return obj
            if name == "pop":
                arity(0, 1)
                if not obj:
                    self.error("pop dari list kosong", node)
                idx = args[0] if args else -1
                if not is_int(idx):
                    self.error("Indeks pop harus int", node)
                try:
                    return obj.pop(idx)
                except IndexError:
                    self.error(f"Indeks pop {idx} di luar jangkauan", node)
            if name in ("len", "length"):
                arity(0)
                return len(obj)
            if name in ("contains", "includes"):
                arity(1)
                return any(values_equal(args[0], e) for e in obj)
            if name == "index":
                arity(1)
                for i, elem in enumerate(obj):
                    if values_equal(args[0], elem):
                        return i
                return -1
            if name == "join":
                arity(0, 1)
                sep = stringify(args[0]) if args else ", "
                return sep.join(stringify(e) for e in obj)
            if name in ("peta", "map"):
                arity(1)
                return [self._call(args[0], [e], node) for e in obj]
            if name in ("saring", "filter"):
                arity(1)
                return [e for e in obj if truthy(self._call(args[0], [e], node))]
            if name in ("lipat", "reduce"):
                arity(1, 2)
                if len(args) == 2:
                    acc = args[1]
                    start_idx = 0
                else:
                    if not obj:
                        self.error("lipat/reduce pada list kosong membutuhkan nilai awal", node)
                    acc = obj[0]
                    start_idx = 1
                for e in obj[start_idx:]:
                    acc = self._call(args[0], [acc, e], node)
                return acc
            if name in ("urut", "sort"):
                arity(0, 1)
                if args:
                    return sorted(obj, key=lambda e: self._call(args[0], [e], node))
                try:
                    return sorted(obj)
                except TypeError:
                    self.error("Elemen daftar tidak dapat diurutkan (tipe bercampur)", node)
            if name in ("balik", "reverse"):
                arity(0)
                return list(reversed(obj))
            if name in ("irisan", "slice"):
                arity(1, 2)
                if not is_int(args[0]) or (len(args) == 2 and not is_int(args[1])):
                    self.error("Indeks irisan/slice harus int", node)
                start = args[0]
                end = args[1] if len(args) == 2 else None
                return obj[start:end]
            if name in ("jumlah", "sum"):
                arity(0)
                total = 0
                for e in obj:
                    if not is_number(e):
                        self.error("jumlah/sum membutuhkan daftar angka", node)
                    total += e
                return total
        if isinstance(obj, dict):
            if name == "keys":
                arity(0)
                return list(obj.keys())
            if name == "values":
                arity(0)
                return list(obj.values())
            if name == "get":
                arity(1, 2)
                self._check_hashable(args[0], node)
                return obj.get(args[0], args[1] if len(args) > 1 else None)
            if name in ("len", "length"):
                arity(0)
                return len(obj)
            if name in ("contains", "includes"):
                arity(1)
                self._check_hashable(args[0], node)
                return args[0] in obj
        if isinstance(obj, str):
            if name == "upper":
                arity(0)
                return obj.upper()
            if name == "lower":
                arity(0)
                return obj.lower()
            if name == "trim":
                arity(0)
                return obj.strip()
            if name in ("len", "length"):
                arity(0)
                return len(obj)
            if name == "split":
                arity(0, 1)
                if args and not isinstance(args[0], str):
                    self.error("Pemisah split harus string", node)
                if not args:
                    return obj.split()
                return obj.split(args[0]) if args[0] else list(obj)
            if name in ("contains", "includes"):
                arity(1)
                if not isinstance(args[0], str):
                    self.error("Pencarian string membutuhkan string", node)
                return args[0] in obj
            if name in ("replace", "ganti"):
                arity(2)
                if not all(isinstance(a, str) for a in args):
                    self.error("replace/ganti membutuhkan 2 string", node)
                return obj.replace(args[0], args[1])
            if name == "potong":
                arity(1, 2)
                if not all(is_int(a) for a in args):
                    self.error("potong membutuhkan indeks int", node)
                chars = list(obj)
                start = args[0]
                stop = args[1] if len(args) > 1 else None
                return "".join(chars[start:stop])
            if name == "startswith":
                arity(1)
                return obj.startswith(stringify(args[0]))
            if name == "endswith":
                arity(1)
                return obj.endswith(stringify(args[0]))
        self.error(f"Method '{name}' tidak tersedia untuk tipe "
                   f"{type_name(obj)}", node)

    # ---------------------------------------------------------- builtins
    def _install_builtins(self, env):
        def define(names, func, min_args=0, max_args=None):
            if isinstance(names, str):
                names = [names]
            builtin = BuiltinFunction(names[0], func, min_args, max_args)
            self._builtin_value_ids.add(id(builtin))
            for name in names:
                env.define(name, builtin, False)
            return builtin

        def fn_print(interp, args, node):
            text = " ".join(stringify(a) for a in args)
            _pybuiltins.print(text)
            interp._trace("io", node, pesan=text)
            return None

        def fn_len(interp, args, node):
            value = args[0]
            if isinstance(value, (str, list, dict)):
                return len(value)
            interp.error(f"len membutuhkan string/list/map, mendapat "
                         f"{type_name(value)}", node)

        def fn_type(interp, args, node):
            return type_name(args[0])

        def fn_to_str(interp, args, node):
            return stringify(args[0])

        def fn_int(interp, args, node):
            value = args[0]
            if isinstance(value, bool) or value is None:
                interp.error(f"int tidak dapat mengubah "
                             f"{type_name(value)}", node)
            if is_int(value):
                return value
            if isinstance(value, float):
                return int(value)
            if isinstance(value, str):
                try:
                    return int(float(value.strip().replace("_", "")))
                except ValueError:
                    interp.error(f"Tidak dapat mengubah string "
                                 f"'{value}' menjadi int", node)
            interp.error(f"int tidak mendukung tipe "
                         f"{type_name(value)}", node)

        def fn_float(interp, args, node):
            value = args[0]
            if isinstance(value, bool) or value is None:
                interp.error(f"float tidak dapat mengubah "
                             f"{type_name(value)}", node)
            if is_number(value):
                return float(value)
            if isinstance(value, str):
                try:
                    return float(value.strip().replace("_", ""))
                except ValueError:
                    interp.error(f"Tidak dapat mengubah string "
                                 f"'{value}' menjadi float", node)
            interp.error(f"float tidak mendukung tipe "
                         f"{type_name(value)}", node)

        def fn_bool(interp, args, node):
            return truthy(args[0])

        def fn_input(interp, args, node):
            interp.require_capability("masukan", node, "membaca input")
            prompt = stringify(args[0]) if args else ""
            try:
                return _pybuiltins.input(prompt)
            except EOFError:
                interp.error("Input berakhir (EOF)", node)

        def fn_range(interp, args, node):
            for arg in args:
                if not is_int(arg):
                    interp.error(f"range membutuhkan argumen int, "
                                 f"mendapat {type_name(arg)}", node)
            if len(args) == 1:
                start, stop, step = 0, args[0], 1
            elif len(args) == 2:
                start, stop, step = args[0], args[1], 1
            else:
                start, stop, step = args
            if step == 0:
                interp.error("Langkah range tidak boleh nol", node)
            return list(range(start, stop, step))

        def num_unary(name, pyfn, domain_check=None):
            def handler(interp, args, node):
                value = args[0]
                if not is_number(value):
                    interp.error(f"{name} membutuhkan angka, mendapat "
                                 f"{type_name(value)}", node)
                try:
                    return pyfn(value)
                except (ValueError, OverflowError) as exc:
                    interp.error(f"{name} gagal: {exc}", node)
            return handler

        def fn_minmax(interp, args, node, choose=min):
            values = args
            if len(args) == 1 and isinstance(args[0], list):
                values = args[0]
            if not values:
                interp.error("min/max membutuhkan setidaknya 1 nilai",
                             node)
            try:
                return choose(values)
            except TypeError:
                interp.error("Nilai untuk min/max tidak dapat "
                             "dibandingkan", node)

        def fn_pow(interp, args, node):
            return interp._binary_op("**", args[0], args[1], node)

        def fn_push(interp, args, node):
            if not isinstance(args[0], list):
                interp.error(f"push membutuhkan list, mendapat "
                             f"{type_name(args[0])}", node)
            args[0].extend(args[1:])
            return args[0]

        def fn_pop(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("pop membutuhkan list sebagai argumen "
                             "pertama", node)
            return interp._call_bound_method(
                BoundMethod(args[0], "pop"), list(args[1:]), node)

        def fn_keys(interp, args, node):
            if not isinstance(args[0], dict):
                interp.error("keys membutuhkan map", node)
            return list(args[0].keys())

        def fn_values(interp, args, node):
            if not isinstance(args[0], dict):
                interp.error("values membutuhkan map", node)
            return list(args[0].values())

        def fn_contains(interp, args, node):
            return interp._contains(args[0], args[1], node)

        def str_unary(pyfn):
            def handler(interp, args, node):
                if not isinstance(args[0], str):
                    interp.error(f"Membutuhkan string, mendapat "
                                 f"{type_name(args[0])}", node)
                return pyfn(args[0])
            return handler

        def fn_split(interp, args, node):
            if not isinstance(args[0], str):
                interp.error("split membutuhkan string", node)
            if len(args) == 2:
                if not isinstance(args[1], str):
                    interp.error("Pemisah split harus string", node)
                return args[0].split(args[1]) if args[1] else list(args[0])
            return args[0].split()

        def fn_join(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("join membutuhkan list sebagai argumen "
                             "pertama", node)
            sep = stringify(args[1]) if len(args) > 1 else ""
            return sep.join(stringify(e) for e in args[0])

        def fn_randint(interp, args, node):
            if not all(is_int(a) for a in args):
                interp.error("acakInt membutuhkan argumen int", node)
            if args[0] > args[1]:
                interp.error("Batas acakInt terbalik", node)
            return _random.randint(args[0], args[1])

        def fn_random(interp, args, node):
            return _random.random()

        def fn_assert(interp, args, node):
            if not truthy(args[0]):
                message = stringify(args[1]) if len(args) > 1 \
                    else "Asersi gagal"
                interp.error(message, node)
            return True

        define(["print", "cetak", "tampilkan", "tulis", "ucapkan", "bilang"],
               fn_print, 0, None)
        define(["len", "panjang"], fn_len, 1, 1)
        define(["type", "tip", "tipe"], fn_type, 1, 1)
        define(["str", "teks"], fn_to_str, 1, 1)
        define(["int"], fn_int, 1, 1)
        define(["float"], fn_float, 1, 1)
        define(["bool"], fn_bool, 1, 1)
        define(["input", "masukan", "tanya"], fn_input, 0, 1)
        define(["range", "rentang"], fn_range, 1, 3)
        define(["abs"], num_unary("abs", abs), 1, 1)
        define(["min", "minimum"], lambda i, a, n: fn_minmax(i, a, n, min),
               1, None)
        define(["max", "maksimum"], lambda i, a, n: fn_minmax(i, a, n, max),
               1, None)
        define(["sqrt", "akar"], num_unary("sqrt", math.sqrt), 1, 1)
        define(["floor"], num_unary("floor", math.floor), 1, 1)
        define(["ceil"], num_unary("ceil", math.ceil), 1, 1)

        def fn_round(interp, args, node):
            if not is_number(args[0]):
                interp.error("round membutuhkan angka", node)
            if len(args) == 2:
                if not is_int(args[1]):
                    interp.error("Digit round harus int", node)
                return round(args[0], args[1])
            return round(args[0])

        define(["round", "bulatkan"], fn_round, 1, 2)
        define(["pow", "pangkat"], fn_pow, 2, 2)
        define(["push"], fn_push, 2, None)
        define(["pop"], fn_pop, 1, 2)
        define(["keys"], fn_keys, 1, 1)
        define(["values"], fn_values, 1, 1)
        define(["contains"], fn_contains, 2, 2)
        define(["upper"], str_unary(str.upper), 1, 1)
        define(["lower"], str_unary(str.lower), 1, 1)
        define(["trim"], str_unary(str.strip), 1, 1)
        define(["split"], fn_split, 1, 2)
        define(["join"], fn_join, 1, 2)
        define(["randint", "acakInt"], fn_randint, 2, 2)
        define(["random", "acak"], fn_random, 0, 0)
        define(["assert"], fn_assert, 1, 2)
        define(["memoriMB", "memoryMB"],
               lambda i, a, n: float(peak_memory_mb()), 0, 0)

        def fn_kumpul_memori(interp, args, node):
            import gc as _py_gc
            return int(_py_gc.collect())

        define(["kumpulMemori", "gc"], fn_kumpul_memori, 0, 0)

        def fn_saluran(interp, args, node):
            capacity = args[0] if args else 0
            if not is_int(capacity) or capacity < 0:
                interp.error("Kapasitas saluran harus int >= 0", node)
            return ChannelHandle(capacity)

        define(["saluran", "buatSaluran", "channel"], fn_saluran, 0, 1)

        from .stdlib_ai import ai_tanya as _ai_tanya
        define(["tanyaAI", "askAI"], _ai_tanya, 1, 2)

        # ------------------------------------------------------ v2.0.0
        # Modul bawaan: Server/Http, Web/UI, Berkas/File, DB, Game/Kanvas.
        from .stdlib_ai import akal_members
        from .stdlib_data import berkas_members, db_members
        from .stdlib_game import cek_tabrakan_values, game_members
        from .stdlib_server import server_members
        from .stdlib_web import web_members
        from .stdlib_window import jendela_members

        def _module(namespace_name, members):
            ns_env = Environment()
            for member_name, (func, min_a, max_a) in members.items():
                builtin = BuiltinFunction(member_name, func,
                                          min_a, max_a)
                self._builtin_value_ids.add(id(builtin))
                ns_env.define(member_name, builtin, False)
            return Namespace(namespace_name, ns_env, "modul")

        def khusus_inti(interp, args, node):
            interp.error("Inti khusus target BIOS. Gunakan mohede inti sumber.mhd -o demo.img", node)

        env.define("Inti", _module("Inti", {nama: (khusus_inti, 0, 0)
                    for nama in ("tombol", "bersihkan", "henti")} | {"perintah": (khusus_inti, 2, 2)}), False)
        from .lumbung import lumbung_members
        env.define("Lumbung", _module("Lumbung", lumbung_members()), False)
        berkas = _module("Berkas", berkas_members())
        env.define("Berkas", berkas, False)
        env.define("File", berkas, False)

        database = _module("DB", db_members())
        env.define("DB", database, False)
        env.define("Database", database, False)
        env.define("BasisData", database, False)

        server = _module("Server", server_members())
        env.define("Server", server, False)
        env.define("Http", server, False)
        env.define("Layanan", server, False)

        web = _module("Web", web_members())
        env.define("Web", web, False)
        env.define("UI", web, False)
        env.define("Tampilan", web, False)

        game = _module("Game", game_members())
        env.define("Game", game, False)
        env.define("Kanvas", game, False)
        env.define("Permainan", game, False)

        akal = _module("Akal", akal_members())
        env.define("Akal", akal, False)
        env.define("AI", akal, False)

        from .stdlib_window import dunia_members
        env.define("Dunia3D", _module("Dunia3D", dunia_members()), False)
        jendela = _module("Jendela", jendela_members())
        env.define("Jendela", jendela, False)
        env.define("Window", jendela, False)

        def fn_tabrakan(interp, args, node):
            return cek_tabrakan_values(args[0], args[1])

        define(["cekTabrakan", "tabrakan"], fn_tabrakan, 2, 2)

        # ------------------------------------------------------ v1.1.0
        # Fungsi fungsional, paralel multi-core, OOP `adalah`, dan stdlib modern
        def fn_peta(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("peta/map membutuhkan daftar sebagai argumen pertama", node)
            return [interp._call(args[1], [e], node) for e in args[0]]

        def fn_saring(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("saring/filter membutuhkan daftar sebagai argumen pertama", node)
            return [e for e in args[0] if truthy(interp._call(args[1], [e], node))]

        def fn_lipat(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("lipat/reduce membutuhkan daftar sebagai argumen pertama", node)
            return interp._call_bound_method(
                BoundMethod(args[0], "lipat"), list(args[1:]), node)

        def fn_paralel_peta(interp, args, node):
            if not isinstance(args[0], list):
                interp.error("paralelPeta membutuhkan daftar sebagai argumen pertama", node)
            return [interp._call(args[1], [e], node) for e in args[0]]

        def fn_inti_cpu(interp, args, node):
            return max(1, os.cpu_count() or 1)

        def fn_adalah(interp, args, node):
            obj, target_cls = args[0], args[1]
            if isinstance(target_cls, MohedeTrait):
                return isinstance(obj, MohedeInstance) and obj.cls.implements_trait(target_cls.name)
            if not isinstance(target_cls, MohedeClass):
                interp.error("Argumen kedua 'adalah' harus berupa kelas atau sifat", node)
            return isinstance(obj, MohedeInstance) and obj.cls.is_subclass_of(target_cls)

        define(["peta", "map"], fn_peta, 2, 2)
        define(["saring", "filter"], fn_saring, 2, 2)
        define(["lipat", "reduce"], fn_lipat, 2, 3)
        define(["paralelPeta", "parallelMap"], fn_paralel_peta, 2, 2)
        define(["intiCPU", "cpuCount"], fn_inti_cpu, 0, 0)
        define(["adalah", "isinstance"], fn_adalah, 2, 2)

        from .stdlib_extra import (
            http_client_members,
            json_members,
            kripto_members,
            regex_members,
            waktu_members,
        )

        klien_http = _module("KlienHTTP", http_client_members())
        env.define("KlienHTTP", klien_http, False)
        env.define("Ambil", klien_http, False)
        env.define("Fetch", klien_http, False)

        waktu_mod = _module("Waktu", waktu_members())
        env.define("Waktu", waktu_mod, False)
        env.define("Time", waktu_mod, False)

        kripto_mod = _module("Kripto", kripto_members())
        env.define("Kripto", kripto_mod, False)
        env.define("Crypto", kripto_mod, False)

        regex_mod = _module("Regex", regex_members())
        env.define("Regex", regex_mod, False)
        env.define("Pola", regex_mod, False)

        json_mod = _module("JSON", json_members())
        env.define("JSON", json_mod, False)

        env.define("PI", 3.141592653589793, True)
        env.define("E", 2.718281828459045, True)

MohedeFunction = MohedeFunction

NusaFunction = MohedeFunction

"""Pustaka standar data v2: Berkas (file I/O + JSON) dan DB (SQLite).

Murni pustaka standar Python: os, json, sqlite3. Semua fungsi
menerima (interp, args, node) agar error runtime menunjuk baris kode.
"""

import json
import os
import threading

from .nsvalues import ns_method, ns_to_python, python_to_ns


def _str_arg(interp, args, index, node, what="argumen"):
    value = args[index]
    if not isinstance(value, str):
        interp.error(f"{what} harus string, mendapat "
                     f"{type(value).__name__}", node)
    return value


def _ensure_parent(path):
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)


def _izin_berkas(interp, node):
    interp.require_capability("berkas", node, "mengakses berkas")


# =====================================================================
# Berkas (file I/O)
# =====================================================================
def _fn_baca_teks(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        interp.error(f"Gagal membaca file '{path}': {exc}", node)


def _fn_tulis_teks(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    isi = args[1]
    if not isinstance(isi, str):
        from .interpreter import stringify  # siklus aman saat runtime
        isi = stringify(isi)
    try:
        _ensure_parent(path)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(isi)
    except OSError as exc:
        interp.error(f"Gagal menulis file '{path}': {exc}", node)
    return True


def _fn_tambah_teks(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    isi = args[1]
    if not isinstance(isi, str):
        from .interpreter import stringify
        isi = stringify(isi)
    try:
        _ensure_parent(path)
        with open(path, "a", encoding="utf-8", newline="") as fh:
            fh.write(isi)
    except OSError as exc:
        interp.error(f"Gagal menambahkan teks ke '{path}': {exc}", node)
    return True


def _fn_baca_json(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        interp.error(f"File JSON tidak ditemukan: '{path}'", node)
    except json.JSONDecodeError as exc:
        interp.error(f"Isi '{path}' bukan JSON valid: {exc}", node)
    except OSError as exc:
        interp.error(f"Gagal membaca file '{path}': {exc}", node)
    return python_to_ns(data)


def _fn_tulis_json(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    data = ns_to_python(args[1], interp, node)
    try:
        _ensure_parent(path)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except OSError as exc:
        interp.error(f"Gagal menulis JSON ke '{path}': {exc}", node)
    return True


def _fn_ada(interp, args, node):
    _izin_berkas(interp, node)
    return os.path.exists(_str_arg(interp, args, 0, node, "Path"))


def _fn_hapus(interp, args, node):
    _izin_berkas(interp, node)
    path = _str_arg(interp, args, 0, node, "Path file")
    try:
        os.remove(path)
        return True
    except FileNotFoundError:
        interp.error(f"File tidak ditemukan: '{path}'", node)
    except OSError as exc:
        interp.error(f"Gagal menghapus '{path}': {exc}", node)


def _fn_daftar_file(interp, args, node):
    _izin_berkas(interp, node)
    folder = _str_arg(interp, args, 0, node, "Folder")
    try:
        return sorted(os.listdir(folder))
    except OSError as exc:
        interp.error(f"Gagal membaca folder '{folder}': {exc}", node)


def _fn_env(interp, args, node):
    name = _str_arg(interp, args, 0, node, "Nama variabel lingkungan")
    default = args[1] if len(args) > 1 else ""
    value = os.environ.get(name, default)
    return value if isinstance(value, str) else str(value)


def _fn_gabung_path(interp, args, node):
    parts = [_str_arg(interp, args, i, node, "Bagian path")
             for i in range(len(args))]
    return os.path.join(*parts)


def _async_of(fn):
    def handler(interp, args, node):
        return interp._launch_task(
            lambda: fn(interp, args, node), node, fn.__name__)
    return handler


def berkas_members():
    return {
        "bacaTeks": (_fn_baca_teks, 1, 1),
        "readText": (_fn_baca_teks, 1, 1),
        "baca": (_fn_baca_teks, 1, 1),
        "tulisTeks": (_fn_tulis_teks, 2, 2),
        "writeText": (_fn_tulis_teks, 2, 2),
        "tulis": (_fn_tulis_teks, 2, 2),
        "tambahTeks": (_fn_tambah_teks, 2, 2),
        "appendText": (_fn_tambah_teks, 2, 2),
        "bacaJSON": (_fn_baca_json, 1, 1),
        "bacaJson": (_fn_baca_json, 1, 1),
        "readJSON": (_fn_baca_json, 1, 1),
        "tulisJSON": (_fn_tulis_json, 2, 2),
        "tulisJson": (_fn_tulis_json, 2, 2),
        "writeJSON": (_fn_tulis_json, 2, 2),
        "ada": (_fn_ada, 1, 1),
        "exists": (_fn_ada, 1, 1),
        "hapus": (_fn_hapus, 1, 1),
        "remove": (_fn_hapus, 1, 1),
        "delete": (_fn_hapus, 1, 1),
        "daftarFile": (_fn_daftar_file, 1, 1),
        "listFiles": (_fn_daftar_file, 1, 1),
        "daftar": (_fn_daftar_file, 1, 1),
        "env": (_fn_env, 1, 2),
        "ambilEnv": (_fn_env, 1, 2),
        "getEnv": (_fn_env, 1, 2),
        "gabungPath": (_fn_gabung_path, 1, None),
        "joinPath": (_fn_gabung_path, 1, None),
        "direktoriKerja": (lambda i, a, n: os.getcwd(), 0, 0),
        "currentDir": (lambda i, a, n: os.getcwd(), 0, 0),
        "bacaTeksAsinkron": (_async_of(_fn_baca_teks), 1, 1),
        "readTextAsync": (_async_of(_fn_baca_teks), 1, 1),
        "tulisTeksAsinkron": (_async_of(_fn_tulis_teks), 2, 2),
        "writeTextAsync": (_async_of(_fn_tulis_teks), 2, 2),
        "bacaJSONAsinkron": (_async_of(_fn_baca_json), 1, 1),
        "readJSONAsync": (_async_of(_fn_baca_json), 1, 1),
        "tulisJSONAsinkron": (_async_of(_fn_tulis_json), 2, 2),
        "writeJSONAsync": (_async_of(_fn_tulis_json), 2, 2),
    }


# =====================================================================
# DB (SQLite)
# =====================================================================
class DBHandle:
    def __init__(self, path):
        import sqlite3
        self.path = path
        self._lock = threading.RLock()
        self._closed = False
        try:
            self._conn = sqlite3.connect(path, check_same_thread=False,
                                         isolation_level=None)
        except sqlite3.Error:
            raise
        self._conn.row_factory = sqlite3.Row

    # -- protokol NS ---------------------------------------------------
    def __ns_type__(self):
        return "db"

    def __ns_str__(self):
        return f"<db {self.path}>"

    def __ns_members__(self):
        return ["path", "query", "satu", "eksekusi", "jalankan",
                "commit", "mulaiTransaksi", "rollback", "tutup"]

    def __ns_get__(self, name):
        if name == "path":
            return self.path
        if name in ("query", "select", "satu", "one", "ambilSatu",
                    "eksekusi", "execute", "jalankan", "run",
                    "commit", "simpan",
                    "mulaiTransaksi", "begin", "rollback", "batal",
                    "tutup", "close"):
            return ns_method(self, name)
        raise KeyError(name)

    def __ns_call__(self, name, args, interp, node):
        import sqlite3
        aliases = {
            "query": "query", "select": "query",
            "satu": "one", "one": "one", "ambilSatu": "one",
            "eksekusi": "execute", "execute": "execute",
            "jalankan": "execute", "run": "execute",
            "commit": "commit", "simpan": "commit",
            "mulaiTransaksi": "begin", "begin": "begin",
            "rollback": "rollback", "batal": "rollback",
            "tutup": "close", "close": "close",
        }
        action = aliases.get(name)
        if action is None:
            interp.error(f"Method DB '{name}' tidak dikenal", node)
        if self._closed and action != "close":
            interp.error("Database sudah ditutup", node)
        if action != "close":
            interp.require_capability(
                "basisdata", node, "mengakses BasisData")
        if action == "close":
            with self._lock:
                if not self._closed:
                    self._conn.close()
                    self._closed = True
            return True
        if action == "commit":
            with self._lock:
                self._conn.commit()
            return True
        if action == "begin":
            with self._lock:
                self._conn.execute("BEGIN")
            return True
        if action == "rollback":
            with self._lock:
                self._conn.rollback()
            return True
        sql = self._sql(interp, args, node)
        params = self._params(interp, args, node)
        with self._lock:
            try:
                cursor = self._conn.execute(sql, params)
                if action == "query":
                    return [python_to_ns(dict(row))
                            for row in cursor.fetchall()]
                if action == "one":
                    row = cursor.fetchone()
                    return python_to_ns(dict(row)) if row else None
                # execute: SELECT mengembalikan baris, sisanya info hasil
                if cursor.description is not None:
                    return [python_to_ns(dict(row))
                            for row in cursor.fetchall()]
                return {
                    "rowcount": cursor.rowcount,
                    "lastInsertId": cursor.lastrowid,
                    "id": cursor.lastrowid,
                }
            except sqlite3.Error as exc:
                interp.error(f"SQL gagal: {exc} (SQL: {sql})", node)

    # -- util ----------------------------------------------------------
    def _sql(self, interp, args, node):
        if not args or not isinstance(args[0], str):
            interp.error("SQL harus berupa string", node)
        return args[0]

    def _params(self, interp, args, node):
        if len(args) < 2 or args[1] is None:
            return []
        raw = args[1]
        values = raw if isinstance(raw, list) else [raw]
        return [ns_to_python(v, interp, node) for v in values]


def _fn_db_buka(interp, args, node):
    interp.require_capability("basisdata", node, "membuka BasisData")
    try:
        import sqlite3
    except ImportError:
        interp.error("BasisData membutuhkan sqlite3. Lumbung tersedia tanpa SQLite.", node)
    path = ":memory:"
    if args:
        if isinstance(args[0], dict):
            path = args[0].get("path") or args[0].get("nama") \
                or ":memory:"
        elif isinstance(args[0], str):
            path = args[0]
        else:
            interp.error("Path database harus string", node)
    if path != ":memory:":
        _ensure_parent(path)
    try:
        return DBHandle(path)
    except sqlite3.Error as exc:
        interp.error(f"Gagal membuka database '{path}': {exc}", node)


def db_members():
    return {
        "buka": (_fn_db_buka, 0, 1),
        "open": (_fn_db_buka, 0, 1),
        "buat": (_fn_db_buka, 0, 1),
        "connect": (_fn_db_buka, 0, 1),
    }

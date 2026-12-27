"""Analisis Statis Sistem Ketat (E001-E012) untuk Mohede v3.0.0 (`profil inti`).

Modul ini (100% Python stdlib) memverifikasi program bare-metal `profil inti`
secara menyeluruh sebelum penurunan ke Typed IR (`mohede/ir.py`) dan kompilasi
C++23 freestanding (`mohede/inti_compiler.py`).

Kode diagnostik terstandar:
- E001: Fitur dinamis / runtime aplikasi terlarang pada `profil inti`.
- E002: Ketidakcocokan tipe / konversi menyempit atau tanda implisit / jalur kembali.
- E003: Operasi mentah tingkat rendah di luar blok `bahaya { ... }`.
- E004: Pembacaan variabel sebelum inisialisasi pasti (definite initialization).
- E005: Pelanggaran kepemilikan `@milik` / `pindah` (use-after-move).
- E006: Kebocoran referensi stack (`&lokal` / irisan stack) keluar melalui `kembalikan`.
- E007: `cocokkan` pada `enum` / `Opsi` / `Hasil` tidak lengkap (non-exhaustive).
- E008: Kegagalan atau non-konstanta pada `pastikan_kompilasi(...)`.
- E009: Pelanggaran imutabilitas (`tetap`, `statis tetap`, `*tetap T`, `&tetap [T]`).
- E010: Simbol, tipe, bidang struktur/gabungan, varian enum tak dikenal, atau siklus tipe.
- E011: Ketidakcocokan jumlah argumen panggilan atau lebar bitfield tidak valid.
- E012: Indeks/irisan array statis di luar batas, atribut tidak valid, atau tanda tangan `@masuk`/`@panik`.
- E013: Konflik peminjaman / aliasing pada nilai `@milik` (pinjaman ubah bersamaan atau move saat dipinjam).
- E014: Kebocoran masa hidup referensi lintas-blok (dangling borrow ke variabel lokal berskope lebih pendek).
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from . import ast_nodes as ast
from .ir import (
    BITFIELD_ELIGIBLE_TYPES,
    FLOAT_TYPES,
    INT_TYPES,
    NUMERIC_TYPES,
    SIGNED_INT_TYPES,
    UNSIGNED_INT_TYPES,
    ConstEvalError,
    IRCompileAssert,
    IRLocal,
    IRModule,
    LayoutCycleError,
    LayoutEngine,
    LayoutError,
    eval_const_expr,
    expr_to_type_expr,
    int_bit_width,
    int_bounds,
    is_power_of_two,
    lower_to_ir,
    normalize_primitive_name,
)

# ---------------------------------------------------------------- Konstanta
_BAHAYA_HINT = "Bungkus operasi tingkat rendah ini di dalam blok 'bahaya { ... }'"

_FORBIDDEN_HOSTED_STDLIB = frozenset({
    "Layanan", "Tampilan", "BasisData", "Permainan", "KlienHTTP",
    "Akal", "AI", "Jendela", "Window", "Dunia3D", "Pentas3D", "Berkas",
    "JSON", "Kripto", "Regex", "Waktu",
    "cetak", "tampilkan", "print", "tulis", "ucapkan", "bilang",
    "masukan", "input", "tanya",
    "paralelPeta", "parallelMap", "peta", "saring", "saluran",
})

_DYNAMIC_TYPE_NAMES = frozenset({
    "semua", "any", "daftar", "list", "array", "objek", "map", "dict",
    "angka", "number", "string", "str", "tugas", "fn", "fungsi", "function",
})

_ALLOWED_PRIMITIVES = frozenset({
    "u8", "u16", "u32", "u64",
    "i8", "i16", "i32", "i64",
    "usize", "isize",
    "f32", "f64",
    "bulat", "pecahan",
    "logika", "kosong", "tak_kembali", "teks",
})

_ATOMIC_ORDERINGS = frozenset({
    "santai", "ambil", "lepas", "ambil_lepas", "urut",
})

_CALLING_CONVS = frozenset({
    "c", "C", "sysv", "win64", "uefi", "stdcall", "fastcall",
})

_INTRINSIC_NAMES = frozenset({
    "ukuran", "sejajar", "geser",
    "baca_volatil", "tulis_volatil",
    "salin_memori", "isi_memori", "geser_memori", "banding_memori",
    "atomik_muat", "atomik_simpan", "atomik_tukar",
    "atomik_tambah", "atomik_kurang", "atomik_banding_tukar",
    "pagar_memori",
    "port_baca_u8", "port_tulis_u8", "port_baca_u16", "port_tulis_u16",
    "cpu_henti", "interupsi_mati", "interupsi_hidup", "cpu_jeda",
    "panik", "Ada", "Ok", "Galat", "buat_irisan",
})

_ATTR_RULES: Dict[str, Tuple[Set[str], int]] = {
    # nama -> (target yang diizinkan, jumlah argumen)
    "tataletak": ({"struktur", "gabungan", "enum"}, 1),
    "padat": ({"struktur", "gabungan"}, 0),
    "sejajar": ({"struktur", "gabungan", "enum", "statis", "lokal"}, 1),
    "milik": ({"struktur"}, 0),
    "bagian": ({"statis", "fungsi"}, 1),
    "masuk": ({"fungsi"}, 0),
    "ekspor": ({"fungsi", "statis"}, 0),
    "panik": ({"fungsi"}, 0),
    "tanpa_prolog": ({"fungsi"}, 0),
    "interupsi": ({"fungsi"}, 0),
    "konvensi": ({"fungsi", "eksternal"}, 1),
    "jika": ({"struktur", "gabungan", "enum", "statis", "eksternal", "fungsi", "lokal"}, 1),
}


# ---------------------------------------------------------------- Diagnostik
@dataclass
class IntiDiagnostic:
    code: str
    message: str
    line: int = 1
    col: int = 1
    hint: str = ""
    severity: int = 1  # 1 = Error, 2 = Warning

    def format(self, filename: str = "<input>", source: str = "") -> str:
        sev = "Galat" if self.severity == 1 else "Peringatan"
        header = (
            f"{sev} [{self.code}] pada {filename} "
            f"baris {self.line}, kolom {self.col}: {self.message}"
        )
        out = [header]
        if source:
            src_lines = source.splitlines()
            idx = self.line - 1
            if 0 <= idx < len(src_lines):
                text = src_lines[idx].expandtabs(4)
                caret = " " * max(self.col - 1, 0) + "^"
                out.append(f"  | {text}")
                out.append(f"  | {caret}")
        if self.hint:
            out.append(f"  Saran: {self.hint}")
        return "\n".join(out)

    def __str__(self) -> str:
        return self.format()


# ------------------------------------------------------------ Sentinel Tipe Internal
@dataclass
class _UntypedInt(ast.TypeExpr):
    value: int = 0
    line: int = 1
    col: int = 1


@dataclass
class _UntypedFloat(ast.TypeExpr):
    value: float = 0.0
    line: int = 1
    col: int = 1


@dataclass
class _StringLitType(ast.TypeExpr):
    line: int = 1
    col: int = 1


@dataclass
class _NullLitType(ast.TypeExpr):
    line: int = 1
    col: int = 1


@dataclass
class _ErrorType(ast.TypeExpr):
    line: int = 1
    col: int = 1


@dataclass
class _VarInfo:
    var_id: int
    name: str
    type_expr: ast.TypeExpr
    is_const: bool = False
    is_static: bool = False
    is_param: bool = False
    const_val: Any = None
    has_const_val: bool = False
    line: int = 1
    col: int = 1
    scope_depth: int = 0


@dataclass
class _FnSigInfo:
    name: str
    params: List[Tuple[str, ast.TypeExpr, bool]]  # (nama, tipe, punya_default)
    return_type: ast.TypeExpr
    is_extern: bool = False
    is_variadic: bool = False
    line: int = 1
    col: int = 1


# ------------------------------------------------------------ Helper Tipe
def _t_prim(name: str, node: Any = None) -> ast.TypePrimitive:
    return ast.TypePrimitive(
        name,
        getattr(node, "line", 1) if node else 1,
        getattr(node, "col", 1) if node else 1,
    )


def _t_bytes_slice(is_const: bool = True, node: Any = None) -> ast.TypeSlice:
    return ast.TypeSlice(
        _t_prim("u8", node),
        is_const=is_const,
        line=getattr(node, "line", 1) if node else 1,
        col=getattr(node, "col", 1) if node else 1,
    )


def _canon_type(t: Optional[ast.TypeExpr]) -> Optional[ast.TypeExpr]:
    """Normalisasi alias tipe (`bool`->`logika`, `Opsi<T>`->`T?`, `bulat`->`i64`, `pecahan`->`f64`)."""
    if t is None or isinstance(t, (_UntypedInt, _UntypedFloat, _StringLitType, _NullLitType, _ErrorType)):
        return t
    if isinstance(t, ast.TypePrimitive):
        norm = normalize_primitive_name(t.name)
        if norm == "bulat":
            norm = "i64"
        elif norm == "pecahan":
            norm = "f64"
        if norm != t.name:
            return ast.TypePrimitive(norm, t.line, t.col)
        return t
    if isinstance(t, ast.TypeNamed):
        if t.name == "Opsi" and len(t.type_args) == 1:
            return ast.TypeOptional(_canon_type(t.type_args[0]), t.line, t.col)
        if t.type_args:
            return ast.TypeNamed(t.name, [_canon_type(a) for a in t.type_args], t.line, t.col)
        return t
    if isinstance(t, ast.TypePointer):
        return ast.TypePointer(_canon_type(t.inner), t.is_const, t.is_volatile, t.line, t.col)
    if isinstance(t, ast.TypeArray):
        return ast.TypeArray(_canon_type(t.elem), t.length, t.line, t.col)
    if isinstance(t, ast.TypeSlice):
        return ast.TypeSlice(_canon_type(t.elem), t.is_const, t.line, t.col)
    if isinstance(t, ast.TypeOptional):
        return ast.TypeOptional(_canon_type(t.inner), t.line, t.col)
    if isinstance(t, ast.TypeFn):
        rt = _canon_type(t.return_type) if t.return_type is not None else _t_prim("kosong", t)
        return ast.TypeFn([_canon_type(p) for p in t.param_types], rt, t.line, t.col)
    return t


def _is_never(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) == "tak_kembali"


def _is_void(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) == "kosong"


def _is_bool(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) == "logika"


def _is_int_type(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) in INT_TYPES


def _is_float_type(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) in FLOAT_TYPES


def _is_numeric_type(t: Optional[ast.TypeExpr]) -> bool:
    return _is_int_type(t) or _is_float_type(t)


def _is_string_like(t: Optional[ast.TypeExpr]) -> bool:
    if isinstance(t, _StringLitType):
        return True
    if isinstance(t, ast.TypePrimitive) and t.name == "teks":
        return True
    return False


def _display_type(t: Optional[ast.TypeExpr]) -> str:
    if t is None:
        return "kosong"
    if isinstance(t, _UntypedInt):
        return f"literal bulat ({t.value})"
    if isinstance(t, _UntypedFloat):
        return f"literal pecahan ({t.value})"
    if isinstance(t, _StringLitType):
        return "&tetap [u8]"
    if isinstance(t, _NullLitType):
        return "kosong"
    if isinstance(t, _ErrorType):
        return "<galat>"
    return ast.type_expr_to_str(t)


# ------------------------------------------------------------ IntiChecker
class IntiChecker:
    """Pemeriksa statis lintas-lintasan untuk Mohede `profil inti`."""

    def __init__(
        self,
        filename: str = "<input>",
        source: str = "",
        target_arch: str = "x86_64",
    ):
        self.filename = filename
        self.source = source
        self.target_arch = target_arch
        self.diagnostics: List[IntiDiagnostic] = []

        self.layout = LayoutEngine(target_arch=target_arch)
        self.ptr_bits = self.layout.ptr_bits
        self.layout.set_const("arsitektur", target_arch)
        self.layout.set_const("ukuran_pointer", self.layout.ptr_size)

        self.structs: Dict[str, ast.StructDecl] = {}
        self.unions: Dict[str, ast.UnionDecl] = {}
        self.enums: Dict[str, ast.EnumDecl] = {}
        self.statics: Dict[str, ast.StaticDecl] = {}
        self.static_types: Dict[str, ast.TypeExpr] = {}
        self.funcs: Dict[str, _FnSigInfo] = {}
        self.fn_decls: Dict[str, ast.FnDecl] = {}

        self.active_stmts: List[Any] = []
        self.active_externs: Dict[int, List[ast.ExternFnSig]] = {}
        self.expr_types: Dict[int, ast.TypeExpr] = {}
        self.expr_origins: Dict[int, Optional[str]] = {}
        self.fn_locals: Dict[str, List[IRLocal]] = {}
        self.fn_callees: Dict[str, List[str]] = {}
        self.asserts: List[IRCompileAssert] = []

        # Status per-fungsi saat Pass 4
        self._next_var_id = 1
        self.scopes: List[Dict[str, _VarInfo]] = []
        self.var_state: Dict[int, str] = {}
        self.var_origin: Dict[int, Optional[str]] = {}
        self._active_borrows: Dict[int, List[Tuple[int, bool, int]]] = {}
        self.unsafe_depth = 0
        self.in_defer = False
        self.current_fn_name: Optional[str] = None
        self.current_ret_type: Optional[ast.TypeExpr] = None
        self._loop_break_stack: List[bool] = []
        self._owned_cache: Dict[str, bool] = {}
        self._ref_cache: Dict[str, bool] = {}
        self._in_expr_lambda_depth: int = 0
        self._loop_depth_in_lambda: int = 0
        self._defer_loop_depth: int = 0
        self._direct_match_ids: Set[int] = set()
        self._scope_deferred_moves: List[Set[int]] = []

    # ------------------------------------------------------------ Diagnostik
    def _emit(
        self,
        code: str,
        message: str,
        node: Any = None,
        hint: str = "",
        severity: int = 1,
    ) -> None:
        line = getattr(node, "line", 1) or 1
        col = getattr(node, "col", 1) or 1
        self.diagnostics.append(IntiDiagnostic(code, message, line, col, hint, severity))

    def _has_errors(self) -> bool:
        return any(d.severity == 1 for d in self.diagnostics)

    # ------------------------------------------------------------ Tipe helpers
    def _types_equal(self, a: Optional[ast.TypeExpr], b: Optional[ast.TypeExpr]) -> bool:
        ca = _canon_type(a)
        cb = _canon_type(b)
        if ca is None or cb is None:
            return ca is cb
        if isinstance(ca, _ErrorType) or isinstance(cb, _ErrorType):
            return True
        if type(ca) is not type(cb):
            return False
        if isinstance(ca, ast.TypePrimitive):
            return ca.name == cb.name
        if isinstance(ca, ast.TypeNamed):
            return (
                ca.name == cb.name
                and len(ca.type_args) == len(cb.type_args)
                and all(self._types_equal(x, y) for x, y in zip(ca.type_args, cb.type_args))
            )
        if isinstance(ca, ast.TypePointer):
            return (
                ca.is_const == cb.is_const
                and ca.is_volatile == cb.is_volatile
                and self._types_equal(ca.inner, cb.inner)
            )
        if isinstance(ca, ast.TypeSlice):
            return ca.is_const == cb.is_const and self._types_equal(ca.elem, cb.elem)
        if isinstance(ca, ast.TypeOptional):
            return self._types_equal(ca.inner, cb.inner)
        if isinstance(ca, ast.TypeArray):
            if not self._types_equal(ca.elem, cb.elem):
                return False
            try:
                la = eval_const_expr(ca.length, self.layout, self._current_const_env())
                lb = eval_const_expr(cb.length, self.layout, self._current_const_env())
                return la == lb
            except ConstEvalError:
                return False
        if isinstance(ca, ast.TypeFn):
            return (
                len(ca.param_types) == len(cb.param_types)
                and all(self._types_equal(x, y) for x, y in zip(ca.param_types, cb.param_types))
                and self._types_equal(ca.return_type, cb.return_type)
            )
        return False

    def _finalize_type(self, t: ast.TypeExpr) -> ast.TypeExpr:
        if isinstance(t, _UntypedInt):
            if -(1 << 63) <= t.value <= (1 << 63) - 1:
                return _t_prim("i64", t)
            return _t_prim("u64", t)
        if isinstance(t, _UntypedFloat):
            return _t_prim("f64", t)
        if isinstance(t, _StringLitType):
            return _t_bytes_slice(is_const=True, node=t)
        return _canon_type(t)

    def _record_expr(self, node: Any, t: ast.TypeExpr) -> None:
        if node is None or isinstance(t, _ErrorType):
            return
        if isinstance(t, _NullLitType):
            return
        self.expr_types[id(node)] = self._finalize_type(t)

    def _current_const_env(self) -> Dict[str, Any]:
        env = dict(self.layout.const_env)
        for scope in self.scopes:
            for name, info in scope.items():
                if info.is_const and info.has_const_val:
                    env[name] = info.const_val
        return env

    def _is_owned_type(self, t: Optional[ast.TypeExpr], _seen: Optional[Set[str]] = None) -> bool:
        if t is None or isinstance(t, (ast.TypePrimitive, ast.TypePointer, ast.TypeSlice, ast.TypeFn,
                                       _UntypedInt, _UntypedFloat, _StringLitType, _NullLitType, _ErrorType)):
            return False
        if isinstance(t, ast.TypeArray):
            return self._is_owned_type(t.elem, _seen)
        if isinstance(t, ast.TypeOptional):
            return self._is_owned_type(t.inner, _seen)
        if isinstance(t, ast.TypeNamed):
            if t.name == "Opsi" and len(t.type_args) == 1:
                return self._is_owned_type(t.type_args[0], _seen)
            if t.name == "Hasil" and len(t.type_args) == 2:
                return self._is_owned_type(t.type_args[0], _seen) or self._is_owned_type(t.type_args[1], _seen)
            if t.name in self._owned_cache:
                return self._owned_cache[t.name]
            if _seen is None:
                _seen = set()
            if t.name in _seen:
                return False
            _seen.add(t.name)
            res = False
            if t.name in self.structs:
                decl = self.structs[t.name]
                if any(a.name == "milik" for a in decl.attrs):
                    res = True
                else:
                    res = any(self._is_owned_type(f.type_expr, _seen) for f in decl.fields)
            elif t.name in self.enums:
                decl = self.enums[t.name]
                for v in decl.variants:
                    if any(self._is_owned_type(tt, _seen) for tt in v.tuple_types):
                        res = True
                        break
                    if any(self._is_owned_type(sf.type_expr, _seen) for sf in v.struct_fields):
                        res = True
                        break
            _seen.discard(t.name)
            self._owned_cache[t.name] = res
            return res
        return False

    def _may_contain_ref(self, t: Optional[ast.TypeExpr], _seen: Optional[Set[str]] = None) -> bool:
        """Periksa apakah tipe `t` adalah atau dapat memuat pointer/irisan (untuk pelacakan E006)."""
        ct = _canon_type(t)
        if ct is None or isinstance(ct, (ast.TypeFn, _UntypedInt, _UntypedFloat, _StringLitType, _NullLitType, _ErrorType)):
            return False
        if isinstance(ct, (ast.TypePointer, ast.TypeSlice)):
            return True
        if isinstance(ct, ast.TypePrimitive):
            return ct.name == "teks"
        if isinstance(ct, ast.TypeArray):
            return self._may_contain_ref(ct.elem, _seen)
        if isinstance(ct, ast.TypeOptional):
            return self._may_contain_ref(ct.inner, _seen)
        if isinstance(ct, ast.TypeNamed):
            if ct.name == "Opsi" and len(ct.type_args) == 1:
                return self._may_contain_ref(ct.type_args[0], _seen)
            if ct.name == "Hasil" and len(ct.type_args) == 2:
                return self._may_contain_ref(ct.type_args[0], _seen) or self._may_contain_ref(ct.type_args[1], _seen)
            if ct.name in self._ref_cache:
                return self._ref_cache[ct.name]
            if _seen is None:
                _seen = set()
            if ct.name in _seen:
                return False
            _seen.add(ct.name)
            res = False
            if ct.name in self.structs:
                res = any(self._may_contain_ref(f.type_expr, _seen) for f in self.structs[ct.name].fields)
            elif ct.name in self.unions:
                res = any(self._may_contain_ref(f.type_expr, _seen) for f in self.unions[ct.name].fields)
            elif ct.name in self.enums:
                for v in self.enums[ct.name].variants:
                    if any(self._may_contain_ref(tt, _seen) for tt in v.tuple_types):
                        res = True
                        break
                    if any(self._may_contain_ref(sf.type_expr, _seen) for sf in v.struct_fields):
                        res = True
                        break
            _seen.discard(ct.name)
            self._ref_cache[ct.name] = res
            return res
        return False

    def _supports_equality(self, t: Optional[ast.TypeExpr]) -> bool:
        """Periksa apakah tipe mendukung operator `==` / `!=` secara langsung pada freestanding C++."""
        ct = _canon_type(t)
        if ct is None or isinstance(ct, (_ErrorType, _UntypedInt, _UntypedFloat, _NullLitType)):
            return True
        if _is_numeric_type(ct) or _is_bool(ct):
            return True
        if isinstance(ct, (ast.TypePointer, ast.TypeFn)):
            return True
        if isinstance(ct, ast.TypeOptional):
            if _is_void(ct.inner):
                return True
            return self._supports_equality(ct.inner)
        if isinstance(ct, ast.TypeNamed) and ct.name in self.enums:
            try:
                en = self.layout.get_enum_layout(ct.name)
                return not en.is_tagged_union
            except LayoutError:
                return False
        return False

    def _validate_type_expr(
        self,
        t: Optional[ast.TypeExpr],
        node: Any = None,
        type_params: Optional[Set[str]] = None,
    ) -> ast.TypeExpr:
        """Validasi sebuah `TypeExpr` (tolak tipe dinamis E001, tipe tak dikenal E010, panjang array E012)."""
        if t is None:
            return _t_prim("kosong", node)
        loc = t if getattr(t, "line", None) else node
        if isinstance(t, ast.TypePrimitive):
            norm = normalize_primitive_name(t.name)
            if norm in _DYNAMIC_TYPE_NAMES:
                self._emit(
                    "E001",
                    f"Tipe dinamis '{t.name}' tidak diperbolehkan pada profil inti",
                    loc,
                    hint="Gunakan tipe sistem eksplisit seperti u64, i64, [T; N], atau &[T]",
                )
                return _ErrorType()
            if norm not in _ALLOWED_PRIMITIVES:
                self._emit("E010", f"Tipe primitif tidak dikenal: '{t.name}'", loc)
                return _ErrorType()
            return _canon_type(t)

        if isinstance(t, ast.TypeNamed):
            if type_params and t.name in type_params and not t.type_args:
                return t
            if t.name in _DYNAMIC_TYPE_NAMES or t.name in _FORBIDDEN_HOSTED_STDLIB:
                self._emit(
                    "E001",
                    f"Tipe dinamis/hosted '{t.name}' tidak diperbolehkan pada profil inti",
                    loc,
                    hint="Gunakan tipe nilai statis (struktur, gabungan, enum, [T; N], &[T])",
                )
                return _ErrorType()
            if t.name == "Opsi":
                if len(t.type_args) != 1:
                    self._emit("E011", f"Tipe 'Opsi' membutuhkan tepat 1 argumen tipe, mendapat {len(t.type_args)}", loc)
                    return _ErrorType()
                inner = self._validate_type_expr(t.type_args[0], loc, type_params)
                return ast.TypeOptional(inner, t.line, t.col)
            if t.name == "Hasil":
                if len(t.type_args) != 2:
                    self._emit("E011", f"Tipe 'Hasil' membutuhkan tepat 2 argumen tipe, mendapat {len(t.type_args)}", loc)
                    return _ErrorType()
                ok_t = self._validate_type_expr(t.type_args[0], loc, type_params)
                err_t = self._validate_type_expr(t.type_args[1], loc, type_params)
                return ast.TypeNamed("Hasil", [ok_t, err_t], t.line, t.col)
            if t.name in self.structs:
                sdecl = self.structs[t.name]
                if len(t.type_args) != len(sdecl.type_params):
                    self._emit(
                        "E011",
                        f"Struktur '{t.name}' membutuhkan {len(sdecl.type_params)} argumen tipe, mendapat {len(t.type_args)}",
                        loc,
                    )
                    return _ErrorType()
                args = [self._validate_type_expr(a, loc, type_params) for a in t.type_args]
                return ast.TypeNamed(t.name, args, t.line, t.col)
            if t.name in self.unions:
                if t.type_args:
                    self._emit("E011", f"Gabungan '{t.name}' tidak menerima argumen tipe generik", loc)
                    return _ErrorType()
                return t
            if t.name in self.enums:
                edecl = self.enums[t.name]
                if len(t.type_args) != len(edecl.type_params):
                    self._emit(
                        "E011",
                        f"Enum '{t.name}' membutuhkan {len(edecl.type_params)} argumen tipe, mendapat {len(t.type_args)}",
                        loc,
                    )
                    return _ErrorType()
                args = [self._validate_type_expr(a, loc, type_params) for a in t.type_args]
                return ast.TypeNamed(t.name, args, t.line, t.col)
            self._emit("E010", f"Tipe tidak dikenal: '{t.name}'", loc)
            return _ErrorType()

        if isinstance(t, ast.TypePointer):
            inner = self._validate_type_expr(t.inner, loc, type_params)
            return ast.TypePointer(inner, t.is_const, t.is_volatile, t.line, t.col)

        if isinstance(t, ast.TypeSlice):
            elem = self._validate_type_expr(t.elem, loc, type_params)
            return ast.TypeSlice(elem, t.is_const, t.line, t.col)

        if isinstance(t, ast.TypeOptional):
            inner = self._validate_type_expr(t.inner, loc, type_params)
            return ast.TypeOptional(inner, t.line, t.col)

        if isinstance(t, ast.TypeArray):
            elem = self._validate_type_expr(t.elem, loc, type_params)
            try:
                length = eval_const_expr(t.length, self.layout, self._current_const_env())
                if not isinstance(length, int) or isinstance(length, bool) or length <= 0:
                    self._emit("E012", f"Ukuran array tetap harus lebih besar dari 0, mendapat {length!r}", loc)
            except ConstEvalError:
                # Boleh merujuk konstanta yang dihitung di Pass 2; dicek ulang saat layout
                pass
            return ast.TypeArray(elem, t.length, t.line, t.col)

        if isinstance(t, ast.TypeFn):
            pts = [self._validate_type_expr(p, loc, type_params) for p in t.param_types]
            rt = self._validate_type_expr(t.return_type, loc, type_params) if t.return_type is not None else _t_prim("kosong", t)
            return ast.TypeFn(pts, rt, t.line, t.col)

        self._emit("E010", f"Ekspresi tipe tidak valid: '{_display_type(t)}'", loc)
        return _ErrorType()

    def _check_assignable(
        self,
        expected: ast.TypeExpr,
        actual: ast.TypeExpr,
        node: Any,
        context_label: str = "nilai",
    ) -> Tuple[bool, ast.TypeExpr]:
        """Verifikasi `actual` dapat masuk ke `expected` sesuai aturan ketat profil inti."""
        exp = _canon_type(expected)
        act = _canon_type(actual)
        if isinstance(exp, _ErrorType) or isinstance(act, _ErrorType):
            return True, exp if not isinstance(exp, _ErrorType) else act
        if _is_never(act):
            return True, exp

        # Koersi literal bulat tanpa akhiran
        if isinstance(act, _UntypedInt):
            if _is_int_type(exp):
                bounds = int_bounds(exp.name, self.ptr_bits)
                if bounds is not None and not (bounds[0] <= act.value <= bounds[1]):
                    self._emit(
                        "E002",
                        f"Nilai literal {act.value} di luar rentang tipe '{exp.name}' "
                        f"({bounds[0]}..{bounds[1]})",
                        node,
                    )
                    return False, exp
                self._record_expr(node, exp)
                return True, exp
            self._emit(
                "E002",
                f"Ketidakcocokan tipe pada {context_label}: diharapkan '{_display_type(exp)}', "
                f"mendapat {_display_type(act)}",
                node,
            )
            return False, exp

        # Koersi literal pecahan tanpa akhiran
        if isinstance(act, _UntypedFloat):
            if _is_float_type(exp):
                self._record_expr(node, exp)
                return True, exp
            self._emit(
                "E002",
                f"Ketidakcocokan tipe pada {context_label}: diharapkan '{_display_type(exp)}', "
                f"mendapat {_display_type(act)}",
                node,
            )
            return False, exp

        # Koersi literal string statis -> &tetap [u8] / *tetap u8 / teks
        if isinstance(act, _StringLitType):
            if isinstance(exp, ast.TypeSlice) and isinstance(exp.elem, ast.TypePrimitive) and exp.elem.name == "u8":
                if not exp.is_const:
                    self._emit(
                        "E009",
                        "Literal string bersifat tetap (read-only) dan tidak dapat masuk ke irisan dapat diubah '&[u8]'",
                        node,
                        hint="Gunakan tipe '&tetap [u8]'",
                    )
                    return False, exp
                self._record_expr(node, exp)
                return True, exp
            if isinstance(exp, ast.TypePointer) and isinstance(exp.inner, ast.TypePrimitive) and exp.inner.name == "u8":
                if not exp.is_const:
                    self._emit(
                        "E009",
                        "Literal string bersifat tetap (read-only) dan tidak dapat masuk ke pointer dapat diubah '*u8'",
                        node,
                        hint="Gunakan tipe '*tetap u8'",
                    )
                    return False, exp
                self._record_expr(node, exp)
                return True, exp
            if isinstance(exp, ast.TypePrimitive) and exp.name == "teks":
                self._record_expr(node, exp)
                return True, exp
            self._emit(
                "E002",
                f"Ketidakcocokan tipe pada {context_label}: diharapkan '{_display_type(exp)}', "
                "mendapat literal string '&tetap [u8]'",
                node,
            )
            return False, exp

        # Koersi kosong / Opsi::Kosong -> T? atau kosong
        if isinstance(act, _NullLitType):
            if isinstance(exp, ast.TypeOptional) or _is_void(exp):
                self._record_expr(node, exp)
                return True, exp
            self._emit(
                "E002",
                f"Nilai 'kosong' hanya valid untuk tipe opsional 'T?', bukan '{_display_type(exp)}'",
                node,
            )
            return False, exp

        # Pointer: izinkan penambahan `tetap` atau `volatil`, tolak penghapusan `tetap` (E009)
        if isinstance(exp, ast.TypePointer) and isinstance(act, ast.TypePointer):
            if self._types_equal(exp.inner, act.inner):
                if act.is_const and not exp.is_const:
                    self._emit(
                        "E009",
                        f"Tidak dapat mengubah pointer tetap '{_display_type(act)}' "
                        f"menjadi pointer dapat diubah '{_display_type(exp)}'",
                        node,
                        hint="Gunakan parameter '*tetap T' agar imutabilitas terjaga",
                    )
                    return False, exp
                if act.is_volatile and not exp.is_volatile:
                    self._emit(
                        "E002",
                        f"Tidak dapat menghilangkan kualifikasi 'volatil' secara implisit "
                        f"dari '{_display_type(act)}' ke '{_display_type(exp)}'",
                        node,
                        hint=f"Gunakan konversi eksplisit 'sebagai {_display_type(exp)}' di dalam blok 'bahaya'",
                    )
                    return False, exp
                return True, exp

        # Slice: izinkan &[T] -> &tetap [T], tolak &tetap [T] -> &[T] (E009)
        if isinstance(exp, ast.TypeSlice) and isinstance(act, ast.TypeSlice):
            if self._types_equal(exp.elem, act.elem):
                if act.is_const and not exp.is_const:
                    self._emit(
                        "E009",
                        f"Tidak dapat mengubah irisan tetap '{_display_type(act)}' "
                        f"menjadi irisan dapat diubah '{_display_type(exp)}'",
                        node,
                        hint="Gunakan tipe '&tetap [T]'",
                    )
                    return False, exp
                return True, exp

        if self._types_equal(exp, act):
            return True, exp

        hint = ""
        if _is_numeric_type(exp) and _is_numeric_type(act):
            hint = f"Konversi menyempit/tanda implisit dilarang; gunakan 'sebagai {_display_type(exp)}'"
        self._emit(
            "E002",
            f"Ketidakcocokan tipe pada {context_label}: diharapkan '{_display_type(exp)}', "
            f"mendapat '{_display_type(act)}'",
            node,
            hint=hint,
        )
        return False, exp

    # ------------------------------------------------------------ Atribut & @jika
    def _eval_jika_attrs(self, attrs: List[ast.Attribute]) -> bool:
        """Evaluasi semua atribut `@jika(...)`; kembalikan False jika deklarasi dikecualikan."""
        for attr in attrs:
            if attr.name != "jika":
                continue
            if len(attr.args) != 1:
                self._emit("E012", "Atribut '@jika' membutuhkan tepat 1 ekspresi kondisi", attr)
                return False
            try:
                val = eval_const_expr(attr.args[0], self.layout, self.layout.const_env)
            except ConstEvalError as exc:
                self._emit(
                    "E012",
                    f"Kondisi '@jika' tidak dapat dievaluasi saat kompilasi: {exc}",
                    attr,
                )
                return False
            if not isinstance(val, bool):
                self._emit("E012", "Kondisi '@jika' harus bernilai logika (benar/salah)", attr)
                return False
            if not val:
                return False
        return True

    def _validate_attrs(self, attrs: List[ast.Attribute], target_kind: str) -> None:
        for attr in attrs:
            if attr.name not in _ATTR_RULES:
                self._emit(
                    "E012",
                    f"Atribut '@{attr.name}' tidak dikenal pada profil inti",
                    attr,
                    hint="Atribut valid: @tataletak(c), @padat, @sejajar(N), @milik, @bagian, @masuk, @ekspor, @panik, @tanpa_prolog, @interupsi, @konvensi, @jika",
                )
                continue
            allowed_targets, expected_arity = _ATTR_RULES[attr.name]
            if target_kind not in allowed_targets:
                self._emit(
                    "E012",
                    f"Atribut '@{attr.name}' tidak berlaku pada deklarasi '{target_kind}'",
                    attr,
                )
                continue
            if len(attr.args) != expected_arity:
                self._emit(
                    "E012",
                    f"Atribut '@{attr.name}' membutuhkan {expected_arity} argumen, mendapat {len(attr.args)}",
                    attr,
                )
                continue
            if attr.name == "sejajar":
                try:
                    val = eval_const_expr(attr.args[0], self.layout, self.layout.const_env)
                except ConstEvalError as exc:
                    self._emit("E012", f"Argumen '@sejajar' harus konstanta bulat: {exc}", attr)
                    continue
                if not is_power_of_two(val):
                    self._emit(
                        "E012",
                        f"Nilai '@sejajar({val})' harus pangkat dua positif (1, 2, 4, 8, ..., 4096)",
                        attr,
                        hint="Gunakan nilai pangkat dua seperti @sejajar(8), @sejajar(16), atau @sejajar(4096)",
                    )
            elif attr.name == "tataletak":
                arg = attr.args[0]
                ok = (
                    (isinstance(arg, ast.Var) and arg.name.lower() == "c")
                    or (isinstance(arg, ast.Literal) and isinstance(arg.value, str) and arg.value.lower() == "c")
                )
                if not ok:
                    self._emit("E012", "Argumen '@tataletak' yang didukung hanya 'c' (@tataletak(c))", attr)
            elif attr.name == "bagian":
                arg = attr.args[0]
                if not (isinstance(arg, ast.Literal) and isinstance(arg.value, str) and arg.value.strip()):
                    self._emit("E012", "Argumen '@bagian' harus berupa literal string nama bagian non-kosong", attr)
            elif attr.name == "konvensi":
                arg = attr.args[0]
                if not (isinstance(arg, ast.Literal) and isinstance(arg.value, str) and arg.value in _CALLING_CONVS):
                    self._emit(
                        "E012",
                        f"Konvensi pemanggilan pada '@konvensi' tidak dikenal (pilihan: {', '.join(sorted(_CALLING_CONVS))})",
                        attr,
                    )

    # ------------------------------------------------------------ Main Pipeline
    def check(self, program: ast.Program) -> Tuple[List[IntiDiagnostic], Optional[IRModule]]:
        # Pass 0: Filter @jika & tolak konstruk dinamis tingkat atas (E001) + validasi atribut (E012)
        self._pass0_filter_and_validate_top(program)

        # Pass 1: Registrasi nama tipe & tanda tangan fungsi/eksternal/statis
        self._pass1_register_decls()

        # Pass 2: Validasi bidang, bitfield, konstanta kompilasi, dan tata letak ABI
        self._pass2_layouts_and_consts()

        # Pass 3: Pemeriksaan inisialisasi `statis` & evaluasi `pastikan_kompilasi` (E008)
        self._pass3_statics_and_asserts()

        # Pass 4: Pemeriksaan lengkap badan fungsi (E001-E012, expr_types, locals, callees)
        self._pass4_check_functions()

        if self._has_errors():
            return self.diagnostics, None

        type_info = {
            "filename": self.filename,
            "layout_engine": self.layout,
            "active_stmts": self.active_stmts,
            "active_externs": self.active_externs,
            "expr_types": self.expr_types,
            "fn_locals": self.fn_locals,
            "fn_callees": self.fn_callees,
            "asserts": self.asserts,
            "static_types": self.static_types,
        }
        ir_mod = lower_to_ir(program, type_info, target_arch=self.target_arch)
        return self.diagnostics, ir_mod

    # ------------------------------------------------------------ Pass 0
    def _pass0_filter_and_validate_top(self, program: ast.Program) -> None:
        forbidden_top = (
            (ast.ClassDecl, "kelas OOP"),
            (ast.TryStmt, "coba/tangkap (exception)"),
            (ast.ClientBlock, "blok klien JS"),
            (ast.ViewDecl, "tampilan UI"),
            (ast.ComponentDecl, "komponen"),
            (ast.ModuleDecl, "modul dinamis"),
            (ast.BackgroundStmt, "jalankan latar"),
            (ast.IzinBlockStmt, "blok izin(...)"),
            (ast.KompilasiStmt, "blok kompilasi { ... } dinamis"),
            (ast.ImportStmt, "impor/gunakan dinamis"),
        )
        for stmt in program.statements:
            matched_forbidden = False
            for cls_t, label in forbidden_top:
                if isinstance(stmt, cls_t):
                    self._emit(
                        "E001",
                        f"Fitur dinamis '{label}' tidak diperbolehkan pada profil inti",
                        stmt,
                        hint="Gunakan profil aplikasi untuk fitur runtime dinamis, atau tulis ulang memakai struktur/tugas statis",
                    )
                    matched_forbidden = True
                    break
            if matched_forbidden:
                continue

            attrs = getattr(stmt, "attrs", None) or []
            if not self._eval_jika_attrs(attrs):
                continue

            if isinstance(stmt, ast.StructDecl):
                if stmt.type_params:
                    self._emit(
                        "E001",
                        f"Parameter tipe generik buatan pengguna pada struktur '{stmt.name}' belum didukung pada profil inti v3.0.0; gunakan tipe konkret atau Opsi<T>/Hasil<T, E>",
                        stmt,
                    )
                    continue
                self._validate_attrs(attrs, "struktur")
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.UnionDecl):
                self._validate_attrs(attrs, "gabungan")
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.EnumDecl):
                if stmt.type_params:
                    self._emit(
                        "E001",
                        f"Parameter tipe generik buatan pengguna pada enum '{stmt.name}' belum didukung pada profil inti v3.0.0; gunakan tipe konkret atau Opsi<T>/Hasil<T, E>",
                        stmt,
                    )
                    continue
                self._validate_attrs(attrs, "enum")
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.StaticDecl):
                self._validate_attrs(attrs, "statis")
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.ExternDecl):
                self._validate_attrs(attrs, "eksternal")
                kept_sigs = []
                for sig in stmt.decls:
                    if self._eval_jika_attrs(sig.attrs):
                        self._validate_attrs(sig.attrs, "eksternal")
                        kept_sigs.append(sig)
                self.active_externs[id(stmt)] = kept_sigs
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.FnDecl):
                if stmt.type_params:
                    self._emit(
                        "E001",
                        f"Parameter tipe generik buatan pengguna pada fungsi '{stmt.name}' belum didukung pada profil inti v3.0.0; gunakan tipe konkret atau Opsi<T>/Hasil<T, E>",
                        stmt,
                    )
                    continue
                if stmt.is_async:
                    self._emit("E001", f"Fungsi 'asinkron' ('{stmt.name}') tidak diperbolehkan pada profil inti", stmt)
                if stmt.izin is not None:
                    self._emit("E001", f"Klausa 'izin(...)' pada fungsi '{stmt.name}' tidak diperbolehkan pada profil inti", stmt)
                self._validate_attrs(attrs, "fungsi")
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.CompileAssertStmt):
                self.active_stmts.append(stmt)
            elif isinstance(stmt, ast.LetDecl):
                if stmt.reactive or stmt.persistent:
                    self._emit("E001", f"Variabel 'reaktif'/'kekal' ('{stmt.name}') tidak diperbolehkan pada profil inti", stmt)
                else:
                    self._emit(
                        "E001",
                        f"Deklarasi variabel top-level '{stmt.name}' tidak diperbolehkan di profil inti; gunakan 'statis [tetap]'",
                        stmt,
                        hint=f"Ganti dengan 'statis {'tetap ' if stmt.is_const else ''}{stmt.name}: ...'",
                    )
            else:
                self._emit(
                    "E001",
                    f"Pernyataan top-level '{type(stmt).__name__}' tidak diperbolehkan pada profil inti",
                    stmt,
                    hint="Letakkan logika eksekusi di dalam deklarasi 'tugas'",
                )

    # ------------------------------------------------------------ Pass 1
    def _pass1_register_decls(self) -> None:
        seen_types: Set[str] = set()
        seen_values: Set[str] = set()
        entry_count = 0
        panic_count = 0

        # 1a. Daftarkan seluruh nama tipe (struktur, gabungan, enum) dulu untuk forward-ref
        for stmt in self.active_stmts:
            if isinstance(stmt, ast.StructDecl):
                if stmt.name in seen_types:
                    self._emit("E010", f"Deklarasi ganda tipe '{stmt.name}'", stmt)
                seen_types.add(stmt.name)
                self.structs[stmt.name] = stmt
                self.layout.register_struct(stmt)
            elif isinstance(stmt, ast.UnionDecl):
                if stmt.name in seen_types:
                    self._emit("E010", f"Deklarasi ganda tipe '{stmt.name}'", stmt)
                seen_types.add(stmt.name)
                self.unions[stmt.name] = stmt
                self.layout.register_union(stmt)
            elif isinstance(stmt, ast.EnumDecl):
                if stmt.name in seen_types:
                    self._emit("E010", f"Deklarasi ganda tipe '{stmt.name}'", stmt)
                seen_types.add(stmt.name)
                self.enums[stmt.name] = stmt
                self.layout.register_enum(stmt)

        # 1b. Daftarkan fungsi, eksternal, dan statis
        for stmt in self.active_stmts:
            if isinstance(stmt, ast.StaticDecl):
                if stmt.name in seen_values:
                    self._emit("E010", f"Deklarasi ganda simbol '{stmt.name}'", stmt)
                seen_values.add(stmt.name)
                self.statics[stmt.name] = stmt
                if stmt.type_expr is not None:
                    vt = self._validate_type_expr(stmt.type_expr, stmt)
                    self.static_types[stmt.name] = vt
                    if stmt.is_const and isinstance(vt, ast.TypePrimitive) and vt.name in INT_TYPES:
                        self.layout.set_const_type(stmt.name, vt.name)

            elif isinstance(stmt, ast.ExternDecl):
                for sig in self.active_externs.get(id(stmt), stmt.decls):
                    if sig.name in seen_values:
                        self._emit("E010", f"Deklarasi ganda fungsi '{sig.name}'", sig)
                    seen_values.add(sig.name)
                    params: List[Tuple[str, ast.TypeExpr, bool]] = []
                    for pname, pdef in sig.params:
                        pt = self._validate_type_expr(sig.param_types.get(pname), sig)
                        sig.param_types[pname] = pt
                        params.append((pname, pt, pdef is not None))
                    rt = self._validate_type_expr(sig.return_type, sig) if sig.return_type is not None else _t_prim("kosong", sig)
                    sig.return_type = rt
                    self.funcs[sig.name] = _FnSigInfo(
                        name=sig.name,
                        params=params,
                        return_type=rt,
                        is_extern=True,
                        is_variadic=sig.is_variadic,
                        line=sig.line,
                        col=sig.col,
                    )

            elif isinstance(stmt, ast.FnDecl):
                if stmt.name in seen_values:
                    self._emit("E010", f"Deklarasi ganda fungsi '{stmt.name}'", stmt)
                seen_values.add(stmt.name)
                self.fn_decls[stmt.name] = stmt
                tparams = set(stmt.type_params)
                params = []
                for pname, pdef in stmt.params:
                    raw_pt = stmt.param_type_exprs.get(pname)
                    if raw_pt is None:
                        self._emit(
                            "E001",
                            f"Parameter '{pname}' pada fungsi '{stmt.name}' wajib memiliki anotasi tipe eksplisit di profil inti",
                            stmt,
                            hint=f"Tambahkan anotasi tipe, mis. '{pname}: u64'",
                        )
                        pt: ast.TypeExpr = _ErrorType()
                    else:
                        pt = self._validate_type_expr(raw_pt, stmt, type_params=tparams)
                    stmt.param_type_exprs[pname] = pt
                    params.append((pname, pt, pdef is not None))
                rt = (
                    self._validate_type_expr(stmt.return_type_expr, stmt, type_params=tparams)
                    if stmt.return_type_expr is not None
                    else _t_prim("kosong", stmt)
                )
                stmt.return_type_expr = rt
                self.funcs[stmt.name] = _FnSigInfo(
                    name=stmt.name,
                    params=params,
                    return_type=rt,
                    is_extern=False,
                    is_variadic=False,
                    line=stmt.line,
                    col=stmt.col,
                )

                # Validasi tanda tangan khusus `@masuk` dan `@panik` (E012)
                attr_names = {a.name for a in stmt.attrs}
                if "masuk" in attr_names:
                    entry_count += 1
                    if entry_count > 1:
                        self._emit("E012", "Hanya boleh ada satu fungsi '@masuk' dalam satu modul", stmt)
                    if not _is_never(rt):
                        self._emit(
                            "E012",
                            f"Fungsi '@masuk' ('{stmt.name}') wajib bertipe kembalian 'tak_kembali', mendapat '{_display_type(rt)}'",
                            stmt,
                            hint="Ubah tanda tangan menjadi '@masuk tugas _start(): tak_kembali'",
                        )
                    if len(params) > 2:
                        self._emit(
                            "E012",
                            f"Fungsi '@masuk' ('{stmt.name}') hanya menerima 0 hingga 2 parameter bootloader",
                            stmt,
                        )

                if "panik" in attr_names:
                    panic_count += 1
                    if panic_count > 1:
                        self._emit("E012", "Hanya boleh ada satu fungsi '@panik' dalam satu modul", stmt)
                    if not _is_never(rt):
                        self._emit(
                            "E012",
                            f"Fungsi '@panik' ('{stmt.name}') wajib bertipe kembalian 'tak_kembali', mendapat '{_display_type(rt)}'",
                            stmt,
                            hint="Ubah tanda tangan menjadi '@panik tugas tangani_panik(pesan: &tetap [u8]): tak_kembali'",
                        )
                    if len(params) > 2:
                        self._emit(
                            "E012",
                            f"Fungsi '@panik' ('{stmt.name}') menerima paling banyak 2 parameter",
                            stmt,
                        )
                    elif len(params) >= 1:
                        p0_t = _canon_type(params[0][1])
                        valid_msg = (
                            isinstance(p0_t, _ErrorType)
                            or (isinstance(p0_t, ast.TypeSlice) and isinstance(p0_t.elem, ast.TypePrimitive) and p0_t.elem.name == "u8")
                            or (isinstance(p0_t, ast.TypePointer) and isinstance(p0_t.inner, ast.TypePrimitive) and p0_t.inner.name == "u8")
                            or (isinstance(p0_t, ast.TypePrimitive) and p0_t.name == "teks")
                        )
                        if not valid_msg:
                            self._emit(
                                "E012",
                                f"Parameter pertama '@panik' harus bertipe '&tetap [u8]', '*tetap u8', atau 'teks', mendapat '{_display_type(p0_t)}'",
                                stmt,
                                hint="Gunakan '@panik tugas tangani_panik(pesan: &tetap [u8]): tak_kembali'",
                            )

                if "interupsi" in attr_names:
                    if not (_is_void(rt) or isinstance(rt, _ErrorType)):
                        self._emit(
                            "E012",
                            f"Fungsi '@interupsi' ('{stmt.name}') wajib bertipe kembalian 'kosong', mendapat '{_display_type(rt)}'",
                            stmt,
                            hint="Ubah tanda tangan menjadi '@interupsi tugas isr(bingkai: *BingkaiInterupsi): kosong'",
                        )
                    if len(params) not in (1, 2):
                        self._emit(
                            "E012",
                            f"Fungsi '@interupsi' ('{stmt.name}') wajib menerima 1 parameter (*BingkaiInterupsi) atau 2 parameter (*BingkaiInterupsi, kode_galat: u64), mendapat {len(params)}",
                            stmt,
                            hint="Gunakan 1 parameter pointer bingkai interupsi, atau 2 parameter dengan kode galat u64",
                        )
                    else:
                        p0_t = _canon_type(params[0][1])
                        if not isinstance(p0_t, (_ErrorType, ast.TypePointer)):
                            self._emit(
                                "E012",
                                f"Parameter pertama '@interupsi' ('{stmt.name}') wajib berupa pointer bingkai interupsi (*T / *tetap T), mendapat '{_display_type(p0_t)}'",
                                stmt,
                            )
                        if len(params) == 2:
                            p1_t = _canon_type(params[1][1])
                            if not isinstance(p1_t, _ErrorType) and not (
                                isinstance(p1_t, ast.TypePrimitive) and p1_t.name in ("u64", "usize")
                            ):
                                self._emit(
                                    "E012",
                                    f"Parameter kedua '@interupsi' ('{stmt.name}') wajib bertipe kode galat 'u64' (atau 'usize'), mendapat '{_display_type(p1_t)}'",
                                    stmt,
                                )

    # ------------------------------------------------------------ Pass 2
    def _pass2_layouts_and_consts(self) -> None:
        # 2a. Validasi bidang & bitfield pada struktur, gabungan, enum
        for sdecl in self.structs.values():
            tparams = set(sdecl.type_params)
            seen_f: Set[str] = set()
            for f in sdecl.fields:
                if f.name in seen_f:
                    self._emit("E010", f"Bidang ganda '{f.name}' pada struktur '{sdecl.name}'", f)
                seen_f.add(f.name)
                f.type_expr = self._validate_type_expr(f.type_expr, f, type_params=tparams)
                if f.bit_width is not None:
                    self._validate_bitfield(f, sdecl.name)

        for udecl in self.unions.values():
            seen_f = set()
            for f in udecl.fields:
                if f.name in seen_f:
                    self._emit("E010", f"Bidang ganda '{f.name}' pada gabungan '{udecl.name}'", f)
                seen_f.add(f.name)
                f.type_expr = self._validate_type_expr(f.type_expr, f)
                if f.bit_width is not None:
                    self._validate_bitfield(f, udecl.name)

        for edecl in self.enums.values():
            tparams = set(edecl.type_params)
            seen_v: Set[str] = set()
            for v in edecl.variants:
                if v.name in seen_v:
                    self._emit("E010", f"Varian ganda '{v.name}' pada enum '{edecl.name}'", v)
                seen_v.add(v.name)
                v.tuple_types = [self._validate_type_expr(t, v, type_params=tparams) for t in v.tuple_types]
                seen_sf: Set[str] = set()
                for sf in v.struct_fields:
                    if sf.name in seen_sf:
                        self._emit("E010", f"Bidang ganda '{sf.name}' pada varian '{edecl.name}::{v.name}'", sf)
                    seen_sf.add(sf.name)
                    sf.type_expr = self._validate_type_expr(sf.type_expr, sf, type_params=tparams)
                    if sf.bit_width is not None:
                        self._validate_bitfield(sf, f"{edecl.name}::{v.name}")

        # 2b. Evaluasi konstanta `statis tetap` secara iteratif (mendukung ketergantungan antar konstanta)
        pending_consts = [
            s for s in self.statics.values()
            if s.is_const and s.value is not None
        ]
        for _ in range(max(len(pending_consts), 1)):
            progressed = False
            for s in pending_consts:
                if s.name in self.layout.const_env:
                    continue
                try:
                    val = eval_const_expr(s.value, self.layout, self.layout.const_env)
                    self.layout.set_const(s.name, val)
                    progressed = True
                except ConstEvalError:
                    pass
            if not progressed:
                break

        # 2c. Hitung tata letak ABI seluruh struktur, gabungan, dan enum (deteksi siklus by-value!)
        self.layout.clear_cache()
        for sdecl in self.structs.values():
            if sdecl.type_params:
                continue
            try:
                self.layout.get_struct_layout(sdecl.name)
            except LayoutCycleError as exc:
                self._emit(
                    "E010",
                    str(exc),
                    sdecl,
                    hint="Gunakan pointer mentah (*NamaStruktur) untuk memutus siklus ukuran tak hingga",
                )
            except LayoutError as exc:
                if not self._has_errors():
                    self._emit("E012", str(exc), sdecl)

        for udecl in self.unions.values():
            try:
                self.layout.get_union_layout(udecl.name)
            except LayoutCycleError as exc:
                self._emit("E010", str(exc), udecl)
            except LayoutError as exc:
                if not self._has_errors():
                    self._emit("E012", str(exc), udecl)

        for edecl in self.enums.values():
            if edecl.type_params:
                continue
            try:
                self.layout.get_enum_layout(edecl.name)
            except LayoutCycleError as exc:
                self._emit("E010", str(exc), edecl)
            except LayoutError as exc:
                if not self._has_errors():
                    self._emit("E012", str(exc), edecl)

        # Evaluasi ulang `statis tetap` yang mungkin bergantung pada `ukuran(...)` / `sejajar(...)` secara iteratif
        for _ in range(max(len(pending_consts), 1)):
            progressed = False
            for s in pending_consts:
                if s.name not in self.layout.const_env:
                    try:
                        val = eval_const_expr(s.value, self.layout, self.layout.const_env)
                        self.layout.set_const(s.name, val)
                        progressed = True
                    except ConstEvalError:
                        pass
            if not progressed:
                break

    def _validate_bitfield(self, f: ast.StructField, owner_name: str) -> None:
        ft = _canon_type(f.type_expr)
        if isinstance(ft, _ErrorType):
            return
        if not (isinstance(ft, ast.TypePrimitive) and ft.name in BITFIELD_ELIGIBLE_TYPES):
            self._emit(
                "E011",
                f"Bidang bitfield '{owner_name}.{f.name}' harus bertipe bilangan bulat atau logika, mendapat '{_display_type(ft)}'",
                f,
                hint="Gunakan tipe bulat seperti u8, u16, u32, atau u64 untuk bitfield",
            )
            return
        try:
            bw = eval_const_expr(f.bit_width, self.layout, self.layout.const_env)
        except ConstEvalError as exc:
            self._emit("E011", f"Lebar bitfield '{owner_name}.{f.name}' harus ekspresi konstan: {exc}", f)
            return
        if not isinstance(bw, int) or isinstance(bw, bool):
            self._emit("E011", f"Lebar bitfield '{owner_name}.{f.name}' harus bilangan bulat", f)
            return
        max_bits = 1 if ft.name == "logika" else (int_bit_width(ft.name, self.ptr_bits) or 64)
        if bw <= 0 or bw > max_bits:
            self._emit(
                "E011",
                f"Lebar bitfield '{owner_name}.{f.name}' ({bw} bit) tidak valid untuk tipe '{ft.name}' (rentang 1..{max_bits})",
                f,
                hint=f"Gunakan lebar bit antara 1 hingga {max_bits}",
            )

    # ------------------------------------------------------------ Pass 3
    def _pass3_statics_and_asserts(self) -> None:
        # Bangun global scope dengan seluruh `statis` & `fungsi`
        self.scopes = [{}]
        self.var_state = {}
        self.var_origin = {}
        for sname, sdecl in self.statics.items():
            st_type = self.static_types.get(sname)
            if st_type is None and sdecl.value is None:
                self._emit(
                    "E001",
                    f"Variabel statis '{sname}' wajib memiliki anotasi tipe eksplisit",
                    sdecl,
                )
                st_type = _ErrorType()
                self.static_types[sname] = st_type
            elif st_type is None and sdecl.value is not None:
                val_t, _orig = self._check_expr(sdecl.value)
                if isinstance(val_t, _NullLitType):
                    self._emit("E001", f"Tipe statis '{sname}' tidak dapat disimpulkan dari 'kosong'", sdecl)
                    st_type = _ErrorType()
                else:
                    st_type = self._finalize_type(val_t)
                self.static_types[sname] = st_type
                sdecl.type_expr = st_type
                if sdecl.is_const and isinstance(st_type, ast.TypePrimitive) and st_type.name in INT_TYPES:
                    self.layout.set_const_type(sname, st_type.name)

            if not isinstance(st_type, _ErrorType):
                try:
                    self.layout.size_align(st_type)
                except LayoutError as exc:
                    if not self._has_errors():
                        self._emit("E012", str(exc), sdecl)

            has_cv = sname in self.layout.const_env
            cv = self.layout.const_env.get(sname)
            self._define_var(
                sname, st_type, is_const=sdecl.is_const, is_static=True,
                is_param=False, initialized=True, node=sdecl,
                has_const_val=has_cv, const_val=cv,
            )

        # Validasi nilai default bidang struktur
        for sdecl in self.structs.values():
            if sdecl.type_params:
                continue
            for f in sdecl.fields:
                if f.default_value is not None:
                    dt, _orig = self._check_expr(f.default_value, expected=f.type_expr)
                    self._check_assignable(f.type_expr, dt, f.default_value, f"nilai baku '{sdecl.name}.{f.name}'")

        # Validasi ekspresi inisialisasi `statis` (wajib konstanta waktu kompilasi agar nol .ctors/.text.startup!)
        for sname, sdecl in self.statics.items():
            st_type = self.static_types[sname]
            if sdecl.value is None:
                if sdecl.is_const:
                    self._emit("E004", f"Konstanta 'statis tetap {sname}' wajib diinisialisasi", sdecl)
                continue
            val_t, _orig = self._check_expr(sdecl.value, expected=st_type)
            self._check_assignable(st_type, val_t, sdecl.value, f"statis '{sname}'")
            if not self._is_static_const_init(sdecl.value):
                self._emit(
                    "E008",
                    f"Inisialisasi variabel statis '{sname}' harus berupa ekspresi konstan waktu kompilasi (dilarang memanggil fungsi runtime pada statis)",
                    sdecl.value,
                    hint="Gunakan literal, konstanta 'statis tetap', literal struktur/array konstan, pointer fungsi, atau '&STATIS_LAIN'",
                )

        # Evaluasi `pastikan_kompilasi` tingkat atas (E008)
        for stmt in self.active_stmts:
            if isinstance(stmt, ast.CompileAssertStmt):
                self._check_compile_assert(stmt)

    def _is_static_lvalue(self, node: Any) -> bool:
        """Periksa apakah node merujuk alamat variabel statis (dan indeks konstan)."""
        if isinstance(node, ast.Var):
            return node.name in self.statics
        if isinstance(node, ast.Dot):
            return self._is_static_lvalue(node.obj)
        if isinstance(node, ast.Index):
            return self._is_static_lvalue(node.obj) and self._is_static_const_init(node.index)
        return False

    def _is_static_const_init(self, expr: Any) -> bool:
        """Verifikasi bahwa ekspresi inisialisasi `statis` murni konstan (nol konstruktor dinamis .ctors)."""
        if expr is None:
            return True
        if isinstance(expr, ast.Literal):
            return True
        if isinstance(expr, ast.Var):
            if expr.name == "Kosong":
                return True
            if expr.name in self.funcs:
                return True
            if expr.name in self.statics:
                return bool(self.statics[expr.name].is_const)
            if expr.name in self.layout.const_env:
                return True
            return False
        if isinstance(expr, ast.Unary):
            return expr.op in ("-", "+", "~", "!") and self._is_static_const_init(expr.operand)
        if isinstance(expr, ast.Binary):
            if expr.op == "??":
                return False
            if expr.op in ("==", "!="):
                lt = self.expr_types.get(id(expr.left))
                rt = self.expr_types.get(id(expr.right))
                if isinstance(_canon_type(lt), ast.TypeOptional) and isinstance(_canon_type(rt), ast.TypeOptional):
                    return False
            if expr.op in (
                "+", "-", "*", "/", "%", "+%", "-%", "*%",
                "&", "|", "^", "<<", ">>",
                "==", "!=", "<", "<=", ">", ">=", "&&", "||",
            ):
                return self._is_static_const_init(expr.left) and self._is_static_const_init(expr.right)
            return False
        if isinstance(expr, ast.Ternary):
            return (
                self._is_static_const_init(expr.condition)
                and self._is_static_const_init(expr.then_expr)
                and self._is_static_const_init(expr.else_expr)
            )
        if isinstance(expr, ast.CastExpr):
            dst = _canon_type(expr.target_type)
            src = _canon_type(self.expr_types.get(id(expr.expr)))
            if isinstance(dst, ast.TypePointer) and not isinstance(src, ast.TypePointer):
                return False
            if isinstance(src, ast.TypePointer) and _is_int_type(dst):
                return False
            return self._is_static_const_init(expr.expr)
        if isinstance(expr, ast.AddrOfExpr):
            return self._is_static_lvalue(expr.operand)
        if isinstance(expr, ast.StructInitExpr):
            if not all(self._is_static_const_init(fe) for _, fe in expr.fields):
                return False
            if expr.type_name in self.structs:
                provided = {fn for fn, _ in expr.fields}
                for f in self.structs[expr.type_name].fields:
                    if f.name not in provided and f.default_value is not None:
                        if not self._is_static_const_init(f.default_value):
                            return False
            return True
        if isinstance(expr, ast.EnumVariantExpr):
            if not all(self._is_static_const_init(a) for a in expr.args):
                return False
            if not all(self._is_static_const_init(fe) for _, fe in expr.named_args):
                return False
            return True
        if isinstance(expr, ast.ListLiteral):
            return all(self._is_static_const_init(el) for el in expr.elements)
        if isinstance(expr, ast.ArrayRepeatExpr):
            return self._is_static_const_init(expr.value)
        if isinstance(expr, ast.Dot):
            obj_t = _canon_type(self.expr_types.get(id(expr.obj)))
            if isinstance(obj_t, ast.TypeArray) and expr.name == "data":
                return self._is_static_lvalue(expr.obj)
            if isinstance(obj_t, ast.TypeArray) and expr.name == "panjang":
                return self._is_static_lvalue(expr.obj) or self._is_static_const_init(expr.obj)
            return self._is_static_const_init(expr.obj)
        if isinstance(expr, ast.Index):
            return self._is_static_const_init(expr.obj) and self._is_static_const_init(expr.index)
        if isinstance(expr, ast.SliceExpr):
            ok_s = expr.start is None or self._is_static_const_init(expr.start)
            ok_e = expr.end is None or self._is_static_const_init(expr.end)
            return self._is_static_lvalue(expr.target) and ok_s and ok_e
        if isinstance(expr, ast.Call) and isinstance(expr.callee, ast.Var):
            if expr.callee.name in ("ukuran", "sejajar", "geser"):
                return True
            if expr.callee.name in ("Ada", "Ok", "Galat"):
                return all(self._is_static_const_init(a) for a in expr.args)
        return False

    def _check_compile_assert(self, stmt: ast.CompileAssertStmt) -> None:
        env = self._current_const_env()
        try:
            val = eval_const_expr(stmt.condition, self.layout, env)
        except ConstEvalError as exc:
            self._emit(
                "E008",
                f"Ekspresi 'pastikan_kompilasi' tidak dapat dievaluasi saat kompilasi: {exc}",
                stmt,
                hint="Pastikan kondisi hanya memakai konstanta, ukuran(T), sejajar(T), atau geser(Struktur, bidang)",
            )
            return
        if not isinstance(val, bool):
            self._emit(
                "E008",
                f"Kondisi 'pastikan_kompilasi' harus bertipe logika, mendapat {type(val).__name__}",
                stmt,
            )
            return
        if not val:
            msg = stmt.message if stmt.message else "kondisi bernilai salah"
            self._emit("E008", f"Asersi kompilasi gagal: {msg}", stmt)
            return
        self.asserts.append(IRCompileAssert(
            condition_expr=stmt.condition,
            message=stmt.message or "",
            evaluated=True,
            line=stmt.line,
            col=stmt.col,
        ))

    # ------------------------------------------------------------ Scope Helpers
    def _define_var(
        self,
        name: str,
        type_expr: ast.TypeExpr,
        is_const: bool = False,
        is_static: bool = False,
        is_param: bool = False,
        initialized: bool = True,
        node: Any = None,
        has_const_val: bool = False,
        const_val: Any = None,
        origin: Optional[str] = None,
    ) -> _VarInfo:
        vid = self._next_var_id
        self._next_var_id += 1
        sdepth = max(0, len(self.scopes) - 1)
        info = _VarInfo(
            var_id=vid,
            name=name,
            type_expr=type_expr,
            is_const=is_const,
            is_static=is_static,
            is_param=is_param,
            const_val=const_val,
            has_const_val=has_const_val,
            line=getattr(node, "line", 1) if node else 1,
            col=getattr(node, "col", 1) if node else 1,
            scope_depth=sdepth,
        )
        self.scopes[-1][name] = info
        self.var_state[vid] = "init" if initialized else "uninit"
        self.var_origin[vid] = origin
        if origin is not None and isinstance(_canon_type(type_expr), (ast.TypePointer, ast.TypeSlice)):
            self._register_borrow(vid, origin, _canon_type(type_expr), sdepth, node)
        if not is_static and self.current_fn_name is not None:
            self._record_local(info)
        return info

    def _register_borrow(
        self, borrower_vid: int, origin_name: str, ref_type: ast.TypeExpr, sdepth: int, node: Any
    ) -> None:
        if self.unsafe_depth > 0:
            return
        owner = self._lookup_var(origin_name)
        if owner is None or owner.is_static or not self._is_owned_type(owner.type_expr):
            return
        is_mut = not getattr(ref_type, "is_const", False)
        active = self._active_borrows.get(owner.var_id, [])
        active = [b for b in active if b[0] != borrower_vid]
        if active:
            has_mut = any(b[1] for b in active)
            if is_mut or has_mut:
                self._emit(
                    "E013",
                    f"Konflik peminjaman pada '@milik' '{owner.name}': tidak boleh memiliki pinjaman ubah (*T) bersamaan dengan pinjaman aktif lain",
                    node,
                    hint=f"Akhiri masa hidup pinjaman sebelumnya terhadap '{owner.name}' atau gunakan pinjaman baca '*tetap T'",
                )
        active.append((borrower_vid, is_mut, sdepth))
        self._active_borrows[owner.var_id] = active

    def _release_scope_borrows(self, popped_depth: int) -> None:
        for owner_id in list(self._active_borrows.keys()):
            rem = [b for b in self._active_borrows[owner_id] if b[2] < popped_depth]
            if rem:
                self._active_borrows[owner_id] = rem
            else:
                self._active_borrows.pop(owner_id, None)

    def _record_local(self, info: _VarInfo) -> None:
        if isinstance(info.type_expr, _ErrorType):
            sz, al = (0, 1)
        else:
            try:
                sz, al = self.layout.size_align(info.type_expr)
            except LayoutError:
                sz, al = (0, 1)
        self.fn_locals.setdefault(self.current_fn_name, []).append(IRLocal(
            name=info.name,
            type_expr=info.type_expr,
            is_const=info.is_const,
            size=sz,
            align=al,
            is_param=info.is_param,
        ))

    def _lookup_var(self, name: str) -> Optional[_VarInfo]:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def _snapshot(self) -> Tuple[Dict[int, str], Dict[int, Optional[str]]]:
        return (dict(self.var_state), dict(self.var_origin))

    def _restore(self, snap: Tuple[Dict[int, str], Dict[int, Optional[str]]]) -> None:
        self.var_state = dict(snap[0])
        self.var_origin = dict(snap[1])

    def _join_branch_states(
        self,
        branches: List[Tuple[Dict[int, str], Dict[int, Optional[str]]]],
    ) -> None:
        if not branches:
            return
        common_vids = set(branches[0][0].keys())
        for st, _or in branches[1:]:
            common_vids &= set(st.keys())
        new_state = dict(self.var_state)
        new_origin = dict(self.var_origin)
        for vid in common_vids:
            vals = [st[vid] for st, _ in branches]
            if any(v == "moved" for v in vals):
                new_state[vid] = "moved"
            elif any(v == "uninit" for v in vals):
                new_state[vid] = "uninit"
            else:
                new_state[vid] = "init"
            orig: Optional[str] = None
            for _, og in branches:
                if og.get(vid) is not None:
                    orig = og[vid]
                    break
            new_origin[vid] = orig
        self.var_state = new_state
        self.var_origin = new_origin

    # ------------------------------------------------------------ Pass 4
    def _pass4_check_functions(self) -> None:
        for stmt in self.active_stmts:
            if not isinstance(stmt, ast.FnDecl):
                continue
            if stmt.type_params:
                continue
            self._check_fn_decl(stmt)

    def _check_fn_decl(self, fn: ast.FnDecl) -> None:
        sig = self.funcs[fn.name]
        self.current_fn_name = fn.name
        self.current_ret_type = sig.return_type
        self.fn_locals[fn.name] = []
        self.fn_callees[fn.name] = []
        self.unsafe_depth = 0
        self.in_defer = False
        self._loop_break_stack = []
        self._in_expr_lambda_depth = 0
        self._loop_depth_in_lambda = 0
        self._defer_loop_depth = 0
        self._direct_match_ids = set()
        self._scope_deferred_moves = [set()]

        saved_state = self._snapshot()
        self.scopes.append({})
        try:
            for pname, ptype, _has_def in sig.params:
                self._define_var(
                    pname, ptype, is_const=False, is_static=False,
                    is_param=True, initialized=True, node=fn, origin=None,
                )
            terminated = self._check_block(fn.body, push_scope=False)
            self._check_deferred_moves_at_exit(self._scope_deferred_moves[-1], fn.body)
            if (
                not terminated
                and not _is_void(sig.return_type)
                and not isinstance(sig.return_type, _ErrorType)
            ):
                if _is_never(sig.return_type):
                    self._emit(
                        "E002",
                        f"Fungsi '{fn.name}' bertipe 'tak_kembali' dapat mencapai akhir tanpa berhenti/panik",
                        fn,
                        hint="Akhiri dengan 'selama benar { ... }' atau 'panik(...)'",
                    )
                else:
                    self._emit(
                        "E002",
                        f"Fungsi '{fn.name}' bertipe kembalian '{_display_type(sig.return_type)}' tidak mengembalikan nilai pada semua jalur",
                        fn,
                        hint="Tambahkan pernyataan 'kembalikan ...' pada setiap cabang alur kontrol",
                    )
        finally:
            self.scopes.pop()
            self._scope_deferred_moves.pop()
            self._restore(saved_state)
            self.current_fn_name = None
            self.current_ret_type = None

    def _check_deferred_moves_at_exit(self, deferred_vids: Set[int], node: Any) -> None:
        for vid in deferred_vids:
            if self.var_state.get(vid) == "moved":
                vname = self._var_name_by_id(vid)
                self._emit(
                    "E005",
                    f"Nilai '{vname}' sudah dipindahkan sebelum keluar blok padahal juga dipindahkan oleh 'tunda' (double-move)",
                    node,
                    hint=f"Jangan pindahkan '{vname}' lagi setelah menjadwalkan pemindahannya di dalam 'tunda'",
                )
            else:
                self.var_state[vid] = "moved"

    def _check_block(self, block: ast.Block, push_scope: bool = True) -> bool:
        if block is None:
            return False
        if push_scope:
            self.scopes.append({})
            self._scope_deferred_moves.append(set())
        terminated = False
        try:
            for st in block.statements:
                if self._check_stmt(st):
                    terminated = True
            if push_scope and not terminated:
                self._check_deferred_moves_at_exit(self._scope_deferred_moves[-1], block)
        finally:
            if push_scope:
                popped_depth = len(self.scopes) - 1
                self.scopes.pop()
                self._scope_deferred_moves.pop()
                self._release_scope_borrows(popped_depth)
        return terminated

    def _check_stmt(self, stmt: Any) -> bool:
        if stmt is None:
            return False

        # Pernyataan dinamis / deklarasi tingkat atas bersarang terlarang (E001)
        forbidden_map = (
            (ast.ClassDecl, "kelas"),
            (ast.TryStmt, "coba/tangkap"),
            (ast.ClientBlock, "klien"),
            (ast.ViewDecl, "tampilan"),
            (ast.ComponentDecl, "komponen"),
            (ast.ModuleDecl, "modul"),
            (ast.BackgroundStmt, "jalankan latar"),
            (ast.IzinBlockStmt, "izin(...)"),
            (ast.KompilasiStmt, "kompilasi { ... }"),
            (ast.ImportStmt, "impor"),
            (ast.ForInStmt, "perulangan iterator dinamis 'untuk ... dalam ...'"),
            (ast.FnDecl, "fungsi bersarang"),
            (ast.StructDecl, "deklarasi struktur bersarang di dalam fungsi"),
            (ast.UnionDecl, "deklarasi gabungan bersarang di dalam fungsi"),
            (ast.EnumDecl, "deklarasi enum bersarang di dalam fungsi"),
            (ast.ExternDecl, "deklarasi eksternal bersarang di dalam fungsi"),
            (ast.StaticDecl, "deklarasi statis bersarang di dalam fungsi"),
        )
        for cls_t, label in forbidden_map:
            if isinstance(stmt, cls_t):
                self._emit("E001", f"Konstruksi '{label}' tidak diperbolehkan pada profil inti", stmt)
                return False

        if isinstance(stmt, ast.Block):
            return self._check_block(stmt, push_scope=True)

        if isinstance(stmt, ast.LetDecl):
            return self._check_let_decl(stmt)

        if isinstance(stmt, ast.ExprStmt):
            if isinstance(stmt.expr, ast.MatchExpr):
                self._direct_match_ids.add(id(stmt.expr))
                t, _orig = self._check_expr(stmt.expr, expected=_t_prim("kosong", stmt.expr))
                return _is_never(t)
            if (
                isinstance(stmt.expr, ast.AssignExpr)
                and stmt.expr.op == "="
                and isinstance(stmt.expr.value, ast.MatchExpr)
            ):
                self._direct_match_ids.add(id(stmt.expr.value))
            t, _orig = self._check_expr(stmt.expr)
            return _is_never(t)

        if isinstance(stmt, ast.UnsafeBlock):
            self.unsafe_depth += 1
            try:
                return self._check_block(stmt.body, push_scope=True)
            finally:
                self.unsafe_depth -= 1

        if isinstance(stmt, ast.DeferStmt):
            snap = self._snapshot()
            prev_defer = self.in_defer
            prev_defer_loop = self._defer_loop_depth
            self.in_defer = True
            self._defer_loop_depth = 0
            try:
                if stmt.is_block:
                    self._check_block(stmt.body, push_scope=True)
                else:
                    self._check_stmt(stmt.body)
                # Catat variabel yang dipindahkan di dalam `tunda` untuk mendeteksi double-move
                for vid, pre_st in snap[0].items():
                    if pre_st == "init" and self.var_state.get(vid) == "moved":
                        if self._scope_deferred_moves:
                            if vid in self._scope_deferred_moves[-1]:
                                vname = self._var_name_by_id(vid)
                                self._emit(
                                    "E005",
                                    f"Nilai '{vname}' dipindahkan lebih dari sekali oleh blok 'tunda' pada lingkup yang sama",
                                    stmt,
                                )
                            else:
                                self._scope_deferred_moves[-1].add(vid)
            finally:
                self.in_defer = prev_defer
                self._defer_loop_depth = prev_defer_loop
                self._restore(snap)
            return False

        if isinstance(stmt, ast.InlineAsmStmt):
            self._check_inline_asm(stmt)
            return False

        if isinstance(stmt, ast.CompileAssertStmt):
            self._check_compile_assert(stmt)
            return False

        if isinstance(stmt, ast.ReturnStmt):
            self._check_return_stmt(stmt)
            return True

        if isinstance(stmt, ast.BreakStmt):
            if self.in_defer and self._defer_loop_depth == 0:
                self._emit("E002", "Pernyataan 'berhenti' tidak diperbolehkan keluar dari blok 'tunda'", stmt)
                return False
            if self._in_expr_lambda_depth > 0 and self._loop_depth_in_lambda == 0:
                self._emit(
                    "E002",
                    "Pernyataan 'kembalikan'/'berhenti'/'lanjut' tidak diizinkan di dalam ekspresi 'cocokkan'/'bahaya' bersarang; simpan hasil ke variabel sementara terlebih dahulu",
                    stmt,
                )
                return False
            if self._loop_break_stack:
                self._loop_break_stack[-1] = True
            return False

        if isinstance(stmt, ast.ContinueStmt):
            if self.in_defer and self._defer_loop_depth == 0:
                self._emit("E002", "Pernyataan 'lanjut' tidak diperbolehkan keluar dari blok 'tunda'", stmt)
                return False
            if self._in_expr_lambda_depth > 0 and self._loop_depth_in_lambda == 0:
                self._emit(
                    "E002",
                    "Pernyataan 'kembalikan'/'berhenti'/'lanjut' tidak diizinkan di dalam ekspresi 'cocokkan'/'bahaya' bersarang; simpan hasil ke variabel sementara terlebih dahulu",
                    stmt,
                )
                return False
            return False

        if isinstance(stmt, ast.IfStmt):
            return self._check_if_stmt(stmt)

        if isinstance(stmt, ast.WhileStmt):
            return self._check_while_stmt(stmt)

        if isinstance(stmt, ast.ForStmt):
            return self._check_for_stmt(stmt)

        if isinstance(stmt, ast.ForRangeStmt):
            return self._check_for_range_stmt(stmt)

        if isinstance(stmt, ast.RepeatStmt):
            return self._check_repeat_stmt(stmt)

        return False

    def _check_let_decl(self, stmt: ast.LetDecl) -> bool:
        if stmt.reactive or stmt.persistent:
            self._emit("E001", f"Deklarasi 'reaktif'/'kekal' ('{stmt.name}') tidak diperbolehkan pada profil inti", stmt)
            return False
        if stmt.attrs:
            self._validate_attrs(stmt.attrs, "lokal")

        decl_type: Optional[ast.TypeExpr] = None
        if stmt.type_expr is not None:
            decl_type = self._validate_type_expr(stmt.type_expr, stmt)
            stmt.type_expr = decl_type

        if stmt.value is None:
            if decl_type is None:
                self._emit(
                    "E001",
                    f"Variabel '{stmt.name}' tanpa inisialisasi wajib memiliki anotasi tipe sistem eksplisit",
                    stmt,
                    hint=f"Tulis 'buat {stmt.name}: u64' atau berikan nilai awal",
                )
                self._define_var(stmt.name, _ErrorType(), is_const=stmt.is_const, initialized=False, node=stmt)
                return False
            if stmt.is_const:
                self._emit("E004", f"Konstanta 'tetap {stmt.name}' wajib diinisialisasi saat deklarasi", stmt)
            self._define_var(stmt.name, decl_type, is_const=stmt.is_const, initialized=False, node=stmt)
            return False

        if isinstance(stmt.value, ast.MatchExpr):
            self._direct_match_ids.add(id(stmt.value))
        val_t, val_orig = self._consume_expr(stmt.value, expected=decl_type)
        if decl_type is not None:
            self._check_assignable(decl_type, val_t, stmt.value, f"variabel '{stmt.name}'")
            final_t = decl_type
        else:
            if isinstance(val_t, _NullLitType):
                self._emit(
                    "E001",
                    f"Tipe variabel '{stmt.name}' tidak dapat disimpulkan dari 'kosong' tanpa anotasi",
                    stmt,
                    hint=f"Tambahkan anotasi tipe opsional, mis. 'buat {stmt.name}: u64? = kosong'",
                )
                final_t = _ErrorType()
            else:
                final_t = self._finalize_type(val_t)
                stmt.type_expr = final_t

        has_cv = False
        cv = None
        if stmt.is_const:
            try:
                cv = eval_const_expr(stmt.value, self.layout, self._current_const_env())
                has_cv = True
            except ConstEvalError:
                pass

        self._define_var(
            stmt.name, final_t, is_const=stmt.is_const, initialized=True,
            node=stmt, has_const_val=has_cv, const_val=cv, origin=val_orig,
        )
        return _is_never(val_t)

    def _check_return_stmt(self, stmt: ast.ReturnStmt) -> None:
        if self.in_defer:
            self._emit("E002", "Pernyataan 'kembalikan' tidak diperbolehkan di dalam blok 'tunda'", stmt)
            return
        if self._in_expr_lambda_depth > 0:
            self._emit(
                "E002",
                "Pernyataan 'kembalikan'/'berhenti'/'lanjut' tidak diizinkan di dalam ekspresi 'cocokkan'/'bahaya' bersarang; simpan hasil ke variabel sementara terlebih dahulu",
                stmt,
            )
            return
        ret_t = self.current_ret_type
        if ret_t is None:
            return
        if _is_never(ret_t):
            self._emit(
                "E002",
                f"Fungsi '{self.current_fn_name}' bertipe 'tak_kembali' tidak boleh mengeksekusi 'kembalikan'",
                stmt,
            )
            return
        if stmt.value is None:
            if not _is_void(ret_t) and not isinstance(ret_t, _ErrorType):
                self._emit(
                    "E002",
                    f"Fungsi '{self.current_fn_name}' mengharapkan nilai kembali bertipe '{_display_type(ret_t)}'",
                    stmt,
                )
            for def_set in self._scope_deferred_moves:
                self._check_deferred_moves_at_exit(def_set, stmt)
            return
        if isinstance(stmt.value, ast.MatchExpr):
            self._direct_match_ids.add(id(stmt.value))
        val_t, val_orig = self._consume_expr(stmt.value, expected=ret_t)
        for def_set in self._scope_deferred_moves:
            self._check_deferred_moves_at_exit(def_set, stmt)
        if _is_void(ret_t):
            if not _is_void(val_t) and not isinstance(val_t, _ErrorType):
                self._emit(
                    "E002",
                    f"Fungsi '{self.current_fn_name}' bertipe 'kosong' tidak boleh mengembalikan nilai '{_display_type(val_t)}'",
                    stmt,
                )
            return
        self._check_assignable(ret_t, val_t, stmt.value, f"nilai kembali fungsi '{self.current_fn_name}'")
        if val_orig is not None:
            self._emit(
                "E006",
                f"Referensi ke variabel stack lokal '{val_orig}' tidak boleh keluar dari fungsi melalui 'kembalikan'",
                stmt,
                hint="Kembalikan nilai secara salin/pindah, pointer ke 'statis', atau pointer dari parameter pemanggil",
            )

    def _check_if_stmt(self, stmt: ast.IfStmt) -> bool:
        cond_t, _ = self._check_expr(stmt.condition, expected=_t_prim("logika", stmt.condition))
        if not isinstance(cond_t, _ErrorType) and not _is_bool(cond_t) and not _is_never(cond_t):
            self._emit(
                "E002",
                f"Kondisi 'jika' harus bertipe 'logika', mendapat '{_display_type(cond_t)}'",
                stmt.condition,
            )

        snap = self._snapshot()
        then_term = self._check_block(stmt.then_block, push_scope=True)
        then_snap = self._snapshot()

        self._restore(snap)
        if stmt.else_branch is not None:
            if isinstance(stmt.else_branch, ast.IfStmt):
                else_term = self._check_if_stmt(stmt.else_branch)
            else:
                else_term = self._check_block(stmt.else_branch, push_scope=True)
            else_snap = self._snapshot()
        else:
            else_term = False
            else_snap = snap

        if then_term and else_term:
            return True
        if then_term and not else_term:
            self._restore(else_snap)
            return False
        if not then_term and else_term:
            self._restore(then_snap)
            return False

        self._join_branch_states([then_snap, else_snap])
        return False

    def _check_loop_body_moves(
        self, pre_snap: Tuple[Dict[int, str], Dict[int, Optional[str]]], body_node: Any
    ) -> None:
        """Deteksi pemindahan variabel `@milik` luar di dalam perulangan tanpa inisialisasi ulang."""
        pre_state = pre_snap[0]
        for vid, st_before in pre_state.items():
            if st_before == "init" and self.var_state.get(vid) == "moved":
                vname = self._var_name_by_id(vid)
                self._emit(
                    "E005",
                    f"Variabel '{vname}' dipindahkan di dalam perulangan tanpa inisialisasi ulang (use-after-move pada iterasi berikutnya)",
                    body_node,
                    hint="Inisialisasi ulang variabel di akhir iterasi atau pindahkan deklarasi ke dalam perulangan",
                )

    def _var_name_by_id(self, vid: int) -> str:
        for scope in reversed(self.scopes):
            for info in scope.values():
                if info.var_id == vid:
                    return info.name
        return "<variabel>"

    def _check_while_stmt(self, stmt: ast.WhileStmt) -> bool:
        cond_t, _ = self._check_expr(stmt.condition, expected=_t_prim("logika", stmt.condition))
        if not isinstance(cond_t, _ErrorType) and not _is_bool(cond_t) and not _is_never(cond_t):
            self._emit(
                "E002",
                f"Kondisi 'selama' harus bertipe 'logika', mendapat '{_display_type(cond_t)}'",
                stmt.condition,
            )
        is_infinite = isinstance(stmt.condition, ast.Literal) and stmt.condition.value is True
        snap = self._snapshot()
        self._loop_break_stack.append(False)
        self._loop_depth_in_lambda += 1
        if self.in_defer:
            self._defer_loop_depth += 1
        try:
            self._check_block(stmt.body, push_scope=True)
            has_break = self._loop_break_stack[-1]
        finally:
            self._loop_depth_in_lambda -= 1
            if self.in_defer:
                self._defer_loop_depth -= 1
            self._loop_break_stack.pop()
        self._check_loop_body_moves(snap, stmt.body)
        # Perulangan bisa 0 kali: kembalikan status inisialisasi luar, tapi pertahankan status `moved`
        body_snap = self._snapshot()
        self._join_branch_states([snap, body_snap])
        return is_infinite and not has_break

    def _check_for_stmt(self, stmt: ast.ForStmt) -> bool:
        self.scopes.append({})
        try:
            if stmt.init is not None:
                self._check_stmt(stmt.init)
            if stmt.condition is not None:
                ct, _ = self._check_expr(stmt.condition, expected=_t_prim("logika", stmt.condition))
                if not isinstance(ct, _ErrorType) and not _is_bool(ct):
                    self._emit(
                        "E002",
                        f"Kondisi perulangan 'untuk' harus bertipe 'logika', mendapat '{_display_type(ct)}'",
                        stmt.condition,
                    )
            snap = self._snapshot()
            self._loop_break_stack.append(False)
            self._loop_depth_in_lambda += 1
            if self.in_defer:
                self._defer_loop_depth += 1
            try:
                self._check_block(stmt.body, push_scope=True)
                if stmt.step is not None:
                    self._check_expr(stmt.step)
            finally:
                self._loop_depth_in_lambda -= 1
                if self.in_defer:
                    self._defer_loop_depth -= 1
                self._loop_break_stack.pop()
            self._check_loop_body_moves(snap, stmt.body)
            self._join_branch_states([snap, self._snapshot()])
        finally:
            self.scopes.pop()
        return False

    def _check_for_range_stmt(self, stmt: ast.ForRangeStmt) -> bool:
        st_t, _ = self._check_expr(stmt.start)
        en_t, _ = self._check_expr(stmt.end)
        loop_t: ast.TypeExpr
        if _is_int_type(st_t):
            loop_t = st_t
            self._check_assignable(loop_t, en_t, stmt.end, "batas akhir 'hitung'")
        elif _is_int_type(en_t):
            loop_t = en_t
            self._check_assignable(loop_t, st_t, stmt.start, "batas awal 'hitung'")
        elif isinstance(st_t, _UntypedInt) and isinstance(en_t, _UntypedInt):
            loop_t = _t_prim("i64", stmt)
            self._record_expr(stmt.start, loop_t)
            self._record_expr(stmt.end, loop_t)
        else:
            self._emit("E002", "Batas perulangan 'hitung' harus bertipe bilangan bulat", stmt)
            loop_t = _ErrorType()
        if stmt.step is not None:
            sp_t, _ = self._check_expr(stmt.step, expected=loop_t if not isinstance(loop_t, _ErrorType) else None)
            if not isinstance(loop_t, _ErrorType):
                self._check_assignable(loop_t, sp_t, stmt.step, "langkah 'hitung'")

        snap = self._snapshot()
        self.scopes.append({})
        self._loop_break_stack.append(False)
        self._loop_depth_in_lambda += 1
        if self.in_defer:
            self._defer_loop_depth += 1
        try:
            self._define_var(stmt.var_name, loop_t, is_const=False, initialized=True, node=stmt)
            self._check_block(stmt.body, push_scope=False)
        finally:
            self._loop_depth_in_lambda -= 1
            if self.in_defer:
                self._defer_loop_depth -= 1
            self._loop_break_stack.pop()
            self.scopes.pop()
        self._check_loop_body_moves(snap, stmt.body)
        self._join_branch_states([snap, self._snapshot()])
        return False

    def _check_repeat_stmt(self, stmt: ast.RepeatStmt) -> bool:
        ct, _ = self._check_expr(stmt.count)
        if not isinstance(ct, (_UntypedInt, _ErrorType)) and not _is_int_type(ct):
            self._emit(
                "E002",
                f"Jumlah perulangan 'ulangi' harus bilangan bulat, mendapat '{_display_type(ct)}'",
                stmt.count,
            )
        snap = self._snapshot()
        self._loop_break_stack.append(False)
        self._loop_depth_in_lambda += 1
        if self.in_defer:
            self._defer_loop_depth += 1
        try:
            self._check_block(stmt.body, push_scope=True)
        finally:
            self._loop_depth_in_lambda -= 1
            if self.in_defer:
                self._defer_loop_depth -= 1
            self._loop_break_stack.pop()
        self._check_loop_body_moves(snap, stmt.body)
        self._join_branch_states([snap, self._snapshot()])
        return False

    def _check_inline_asm(self, stmt: ast.InlineAsmStmt) -> None:
        if self.unsafe_depth <= 0:
            self._emit(
                "E003",
                "Blok 'rakitan { ... }' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                stmt,
                hint=_BAHAYA_HINT,
            )
        for inp in stmt.inputs:
            self._check_expr(inp.expr)
        for out in stmt.outputs:
            is_rw = out.constraint.startswith("+")
            if isinstance(out.expr, ast.Var):
                info = self._lookup_var(out.expr.name)
                if info is None:
                    self._emit("E010", f"Variabel keluaran rakitan '{out.expr.name}' tidak dikenal", out.expr)
                    continue
                if info.is_const:
                    self._emit("E009", f"Tidak dapat menulis keluaran rakitan ke konstanta '{out.expr.name}'", out.expr)
                    continue
                if is_rw:
                    self._check_var_readable(info, out.expr)
                self.var_state[info.var_id] = "init"
                self._record_expr(out.expr, info.type_expr)
            else:
                self._check_lvalue_mutable(out.expr, is_read_too=is_rw)

    # ------------------------------------------------------------ Ekspresi
    def _consume_expr(
        self, node: Any, expected: Optional[ast.TypeExpr] = None
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        """Periksa ekspresi dan pindahkan kepemilikan jika nilainya bertipe `@milik`."""
        t, orig = self._check_expr(node, expected=expected)
        if not self._is_owned_type(t):
            return t, orig
        self._mark_moved_lvalue(node, require_owned_msg=True)
        return t, orig

    def _mark_moved_lvalue(self, node: Any, require_owned_msg: bool = False) -> None:
        if isinstance(node, ast.Var):
            info = self._lookup_var(node.name)
            if info is not None:
                if info.is_static:
                    self._emit(
                        "E005",
                        f"Tidak dapat memindahkan kepemilikan dari variabel statis '{info.name}'",
                        node,
                    )
                elif self.unsafe_depth <= 0 and self._active_borrows.get(info.var_id):
                    self._emit(
                        "E013",
                        f"Tidak dapat memindahkan nilai '@milik' '{info.name}' saat masih dipinjam secara aktif",
                        node,
                        hint=f"Akhiri blok peminjaman '{info.name}' terlebih dahulu sebelum memindahkannya",
                    )
                elif self.var_state.get(info.var_id) == "init":
                    self.var_state[info.var_id] = "moved"
        elif isinstance(node, ast.Dot):
            obj_t = _canon_type(self.expr_types.get(id(node.obj)))
            if isinstance(obj_t, ast.TypePointer) or self._target_traverses_indirection(node.obj):
                self._emit(
                    "E005",
                    f"Tidak dapat memindahkan nilai '@milik' melalui pointer/irisan '.{node.name}'",
                    node,
                )
            else:
                root = self._root_var_of_lvalue(node.obj)
                if root is not None:
                    if root.is_static:
                        self._emit("E005", f"Tidak dapat memindahkan nilai '@milik' dari variabel statis '{root.name}'", node)
                    elif self.var_state.get(root.var_id) == "init":
                        self.var_state[root.var_id] = "moved"
        elif isinstance(node, ast.Index):
            obj_t = _canon_type(self.expr_types.get(id(node.obj)))
            if isinstance(obj_t, (ast.TypeSlice, ast.TypePointer)) or self._target_traverses_indirection(node.obj):
                self._emit(
                    "E005",
                    "Tidak dapat memindahkan nilai '@milik' keluar dari irisan atau pointer melalui indeks '[...]'",
                    node,
                )
            else:
                root = self._root_var_of_lvalue(node.obj)
                if root is not None:
                    if root.is_static:
                        self._emit("E005", f"Tidak dapat memindahkan nilai '@milik' dari variabel statis '{root.name}'", node)
                    elif self.var_state.get(root.var_id) == "init":
                        self.var_state[root.var_id] = "moved"
                else:
                    self._emit("E005", "Tidak dapat memindahkan nilai '@milik' dari ekspresi indeks", node)
        elif isinstance(node, ast.DerefExpr):
            self._emit(
                "E005",
                "Tidak dapat memindahkan nilai '@milik' keluar dari dereferensi pointer '*ptr'",
                node,
            )

    def _check_var_readable(self, info: _VarInfo, node: Any) -> None:
        st = self.var_state.get(info.var_id, "init")
        if st == "uninit":
            self._emit(
                "E004",
                f"Variabel '{info.name}' dibaca sebelum diinisialisasi secara pasti",
                node,
                hint=f"Berikan nilai awal pada '{info.name}' di semua cabang sebelum digunakan",
            )
        elif st == "moved":
            self._emit(
                "E005",
                f"Nilai '{info.name}' sudah dipindahkan dan tidak dapat digunakan lagi (use-after-move)",
                node,
                hint=f"Inisialisasi ulang '{info.name}' terlebih dahulu atau oper pointer '*T' jika hanya ingin meminjam",
            )

    def _root_var_of_lvalue(self, node: Any) -> Optional[_VarInfo]:
        cur = node
        while isinstance(cur, (ast.Dot, ast.Index)):
            cur = cur.obj
        if isinstance(cur, ast.Var):
            return self._lookup_var(cur.name)
        return None

    def _check_lvalue_mutable(self, target: Any, is_read_too: bool = False) -> Tuple[ast.TypeExpr, Optional[_VarInfo]]:
        """Validasi sisi kiri penugasan (mutabilitas E009, bahaya E003, init E004)."""
        if isinstance(target, ast.Var):
            info = self._lookup_var(target.name)
            if info is None:
                if target.name in _FORBIDDEN_HOSTED_STDLIB:
                    self._emit("E001", f"Simbol pustaka dinamis '{target.name}' tidak tersedia pada profil inti", target)
                else:
                    self._emit("E010", f"Variabel '{target.name}' belum dideklarasikan", target)
                return _ErrorType(), None
            if info.is_const:
                self._emit(
                    "E009",
                    f"Tidak dapat mengubah konstanta '{target.name}'",
                    target,
                    hint="Deklarasikan dengan 'buat' (atau 'statis' tanpa 'tetap') jika perlu diubah",
                )
            if is_read_too:
                self._check_var_readable(info, target)
            self._record_expr(target, info.type_expr)
            return info.type_expr, info

        if isinstance(target, ast.DerefExpr):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    "Dereferensi pointer '*ptr' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                    target,
                    hint=_BAHAYA_HINT,
                )
            pt, _ = self._check_expr(target.operand)
            pt = _canon_type(pt)
            if isinstance(pt, _ErrorType):
                return _ErrorType(), None
            if not isinstance(pt, ast.TypePointer):
                self._emit("E002", f"Operator dereferensi '*' membutuhkan pointer, mendapat '{_display_type(pt)}'", target)
                return _ErrorType(), None
            if pt.is_const:
                self._emit(
                    "E009",
                    f"Tidak dapat menulis melalui pointer tetap '{_display_type(pt)}'",
                    target,
                    hint="Gunakan pointer dapat diubah '*T'",
                )
            self._record_expr(target, pt.inner)
            return pt.inner, None

        if isinstance(target, ast.Dot):
            obj_t, _ = self._check_expr(target.obj)
            obj_t = _canon_type(obj_t)
            if isinstance(obj_t, _ErrorType):
                return _ErrorType(), None
            if isinstance(obj_t, (ast.TypeSlice, ast.TypeArray)) and target.name in ("panjang", "data"):
                self._emit(
                    "E009",
                    f"Bidang bawaan '.{target.name}' bersifat hanya-baca dan tidak dapat diubah",
                    target,
                )
                return _ErrorType(), None
            if isinstance(obj_t, ast.TypePointer):
                if self.unsafe_depth <= 0:
                    self._emit(
                        "E003",
                        f"Akses bidang melalui pointer mentah '.{target.name}' membutuhkan blok 'bahaya {{ ... }}'",
                        target,
                        hint=_BAHAYA_HINT,
                    )
                if obj_t.is_const:
                    self._emit("E009", f"Tidak dapat mengubah bidang melalui pointer tetap '{_display_type(obj_t)}'", target)
                ft = self._lookup_struct_or_union_field(obj_t.inner, target.name, target, is_read=False)
                self._record_expr(target, ft)
                return ft, None
            # Periksa imutabilitas root variabel jika bukan melalui deref pointer
            if not self._target_traverses_deref(target.obj):
                root = self._root_var_of_lvalue(target.obj)
                if root is not None and root.is_const:
                    self._emit("E009", f"Tidak dapat mengubah bidang pada konstanta '{root.name}'", target)
            elif self._target_traverses_const_deref(target.obj):
                self._emit("E009", "Tidak dapat mengubah bidang melalui pointer tetap '*tetap T'", target)
            ft = self._lookup_struct_or_union_field(obj_t, target.name, target, is_read=is_read_too)
            self._record_expr(target, ft)
            return ft, None

        if isinstance(target, ast.Index):
            obj_t, _ = self._check_expr(target.obj)
            obj_t = _canon_type(obj_t)
            idx_t, _ = self._check_expr(target.index, expected=_t_prim("usize", target.index))
            if isinstance(obj_t, _ErrorType):
                return _ErrorType(), None
            if isinstance(obj_t, ast.TypeArray):
                if not self._target_traverses_deref(target.obj):
                    root = self._root_var_of_lvalue(target.obj)
                    if root is not None and root.is_const:
                        self._emit("E009", f"Tidak dapat mengubah elemen array tetap '{root.name}'", target)
                elif self._target_traverses_const_deref(target.obj):
                    self._emit("E009", "Tidak dapat mengubah elemen array melalui pointer tetap", target)
                self._check_index_bounds(obj_t, target.index, idx_t, target)
                self._record_expr(target, obj_t.elem)
                return obj_t.elem, None
            if isinstance(obj_t, ast.TypeSlice):
                if obj_t.is_const:
                    self._emit(
                        "E009",
                        f"Tidak dapat mengubah elemen pada irisan tetap '{_display_type(obj_t)}'",
                        target,
                        hint="Gunakan irisan dapat diubah '&[T]'",
                    )
                self._check_index_int(idx_t, target.index)
                self._record_expr(target, obj_t.elem)
                return obj_t.elem, None
            if isinstance(obj_t, ast.TypePointer):
                if self.unsafe_depth <= 0:
                    self._emit(
                        "E003",
                        "Pengindeksan pointer mentah 'ptr[i]' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                        target,
                        hint=_BAHAYA_HINT,
                    )
                if obj_t.is_const:
                    self._emit("E009", f"Tidak dapat menulis melalui pointer tetap '{_display_type(obj_t)}'", target)
                self._check_index_int(idx_t, target.index)
                self._record_expr(target, obj_t.inner)
                return obj_t.inner, None
            self._emit("E002", f"Tipe '{_display_type(obj_t)}' tidak mendukung pengindeksan", target)
            return _ErrorType(), None

        self._emit("E002", "Target penugasan tidak valid", target)
        return _ErrorType(), None

    def _target_traverses_deref(self, node: Any) -> bool:
        cur = node
        while isinstance(cur, (ast.Dot, ast.Index)):
            cur = cur.obj
        return isinstance(cur, ast.DerefExpr)

    def _target_traverses_indirection(self, node: Any) -> bool:
        """Deteksi apakah lvalue melewati dereferensi pointer, auto-deref pointer, atau irisan."""
        cur = node
        while isinstance(cur, (ast.Dot, ast.Index)):
            ot = _canon_type(self.expr_types.get(id(cur.obj)))
            if isinstance(ot, (ast.TypePointer, ast.TypeSlice)):
                return True
            cur = cur.obj
        return isinstance(cur, ast.DerefExpr)

    def _target_traverses_const_deref(self, node: Any) -> bool:
        cur = node
        while isinstance(cur, (ast.Dot, ast.Index)):
            cur = cur.obj
        if isinstance(cur, ast.DerefExpr):
            pt = self.expr_types.get(id(cur.operand))
            return isinstance(pt, ast.TypePointer) and pt.is_const
        return False

    def _check_index_int(self, idx_t: ast.TypeExpr, idx_node: Any) -> None:
        if isinstance(idx_t, (_ErrorType, _UntypedInt)):
            if isinstance(idx_t, _UntypedInt) and idx_t.value < 0:
                self._emit("E012", f"Indeks tidak boleh bernilai negatif ({idx_t.value})", idx_node)
            return
        if not _is_int_type(idx_t):
            self._emit("E002", f"Indeks harus bertipe bilangan bulat, mendapat '{_display_type(idx_t)}'", idx_node)

    def _check_index_bounds(
        self, arr_t: ast.TypeArray, idx_node: Any, idx_t: ast.TypeExpr, loc_node: Any
    ) -> None:
        self._check_index_int(idx_t, idx_node)
        try:
            arr_len = eval_const_expr(arr_t.length, self.layout, self._current_const_env())
            idx_val = eval_const_expr(idx_node, self.layout, self._current_const_env())
        except ConstEvalError:
            return
        if isinstance(arr_len, int) and isinstance(idx_val, int) and not isinstance(idx_val, bool):
            if idx_val < 0 or idx_val >= arr_len:
                self._emit(
                    "E012",
                    f"Indeks array statis di luar batas: indeks {idx_val} pada array berukuran {arr_len}",
                    loc_node,
                    hint=f"Indeks valid berada dalam rentang 0..{max(arr_len - 1, 0)}",
                )

    def _lookup_struct_or_union_field(
        self, owner_t: ast.TypeExpr, field_name: str, node: Any, is_read: bool = True
    ) -> ast.TypeExpr:
        ct = _canon_type(owner_t)
        if isinstance(ct, _ErrorType):
            return _ErrorType()
        if isinstance(ct, ast.TypeNamed):
            if ct.name in self.structs:
                sdecl = self.structs[ct.name]
                for f in sdecl.fields:
                    if f.name == field_name:
                        return f.type_expr
                self._emit("E010", f"Bidang '{field_name}' tidak ditemukan pada struktur '{ct.name}'", node)
                return _ErrorType()
            if ct.name in self.unions:
                udecl = self.unions[ct.name]
                for f in udecl.fields:
                    if f.name == field_name:
                        if is_read and self.unsafe_depth <= 0:
                            self._emit(
                                "E003",
                                f"Membaca bidang gabungan (union) '{ct.name}.{field_name}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                                node,
                                hint=_BAHAYA_HINT,
                            )
                        return f.type_expr
                self._emit("E010", f"Bidang '{field_name}' tidak ditemukan pada gabungan '{ct.name}'", node)
                return _ErrorType()
        self._emit("E010", f"Tipe '{_display_type(ct)}' tidak memiliki bidang '.{field_name}'", node)
        return _ErrorType()

    def _is_bitfield_dot(self, dot_node: ast.Dot) -> bool:
        obj_t = _canon_type(self.expr_types.get(id(dot_node.obj)))
        if isinstance(obj_t, ast.TypePointer):
            obj_t = _canon_type(obj_t.inner)
        if isinstance(obj_t, ast.TypeNamed) and obj_t.name in self.structs:
            return any(
                f.name == dot_node.name and f.bit_width is not None
                for f in self.structs[obj_t.name].fields
            )
        return False

    def _check_expr(
        self, node: Any, expected: Optional[ast.TypeExpr] = None
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        t, orig = self._check_expr_inner(node, expected)
        if node is not None and orig is not None:
            self.expr_origins[id(node)] = orig
        return t, orig

    def _check_expr_inner(
        self, node: Any, expected: Optional[ast.TypeExpr] = None
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        if node is None:
            return _t_prim("kosong"), None

        # Literal
        if isinstance(node, ast.Literal):
            return self._check_literal(node, expected)

        # Variabel / simbol
        if isinstance(node, ast.Var):
            return self._check_var_expr(node, expected)

        # Blok bahaya di posisi ekspresi (diturunkan via lambda IIFE -> tolak escape kembalikan/berhenti/lanjut)
        if isinstance(node, ast.UnsafeBlock):
            prev_loop = self._loop_depth_in_lambda
            self._in_expr_lambda_depth += 1
            self._loop_depth_in_lambda = 0
            self.unsafe_depth += 1
            try:
                term = self._check_block(node.body, push_scope=True)
            finally:
                self.unsafe_depth -= 1
                self._in_expr_lambda_depth -= 1
                self._loop_depth_in_lambda = prev_loop
            t = _t_prim("tak_kembali", node) if term else _t_prim("kosong", node)
            self._record_expr(node, t)
            return t, None

        # Ekspresi dinamis terlarang (E001)
        if isinstance(node, ast.MapLiteral):
            self._emit("E001", "Peta dinamis '{ ... }' tidak diperbolehkan pada profil inti; gunakan 'struktur'", node)
            return _ErrorType(), None
        if isinstance(node, ast.Spread):
            self._emit("E001", "Operator spread '...' tidak diperbolehkan pada profil inti", node)
            return _ErrorType(), None
        if isinstance(node, ast.Lambda):
            self._emit("E001", "Closure/lambda tidak diperbolehkan pada profil inti; gunakan fungsi 'tugas' bernama", node)
            return _ErrorType(), None
        if isinstance(node, ast.AwaitExpr):
            self._emit("E001", "Ekspresi 'tunggu' (async) tidak diperbolehkan pada profil inti", node)
            return _ErrorType(), None
        if isinstance(node, ast.BackgroundExpr):
            self._emit("E001", "Ekspresi 'jalankan latar' tidak diperbolehkan pada profil inti", node)
            return _ErrorType(), None
        if isinstance(node, ast.ClientBlock):
            self._emit("E001", "Blok 'klien' tidak diperbolehkan pada profil inti", node)
            return _ErrorType(), None

        # ListLiteral: hanya valid sebagai inisialisasi array tetap `[T; N]`
        if isinstance(node, ast.ListLiteral):
            return self._check_list_literal(node, expected)

        # ArrayRepeatExpr `[nilai; N]`
        if isinstance(node, ast.ArrayRepeatExpr):
            return self._check_array_repeat(node, expected)

        # Unary
        if isinstance(node, ast.Unary):
            return self._check_unary(node, expected)

        # Binary
        if isinstance(node, ast.Binary):
            return self._check_binary(node, expected)

        # Ternary
        if isinstance(node, ast.Ternary):
            return self._check_ternary(node, expected)

        # AssignExpr
        if isinstance(node, ast.AssignExpr):
            return self._check_assign_expr(node)

        # UpdateExpr (`++`, `--`)
        if isinstance(node, ast.UpdateExpr):
            return self._check_update_expr(node)

        # CastExpr (`expr sebagai Tipe`)
        if isinstance(node, ast.CastExpr):
            return self._check_cast_expr(node)

        # AddrOfExpr (`&expr`)
        if isinstance(node, ast.AddrOfExpr):
            return self._check_addr_of(node)

        # DerefExpr (`*expr`)
        if isinstance(node, ast.DerefExpr):
            return self._check_deref(node)

        # MoveExpr (`pindah expr`)
        if isinstance(node, ast.MoveExpr):
            return self._check_move_expr(node, expected)

        # StructInitExpr (`Nama { f: v }`)
        if isinstance(node, ast.StructInitExpr):
            return self._check_struct_init(node)

        # EnumVariantExpr (`Enum::Varian(...)`)
        if isinstance(node, ast.EnumVariantExpr):
            return self._check_enum_variant(node, expected)

        # Dot (`obj.field`)
        if isinstance(node, ast.Dot):
            return self._check_dot(node)

        # Index (`obj[i]`)
        if isinstance(node, ast.Index):
            return self._check_index(node)

        # SliceExpr (`target[a..b]`)
        if isinstance(node, ast.SliceExpr):
            return self._check_slice(node)

        # Call
        if isinstance(node, ast.Call):
            return self._check_call(node, expected)

        # MatchExpr
        if isinstance(node, ast.MatchExpr):
            return self._check_match(node, expected)

        return _ErrorType(), None

    def _check_literal(
        self, node: ast.Literal, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        v = node.value
        if v is None:
            if isinstance(expected, ast.TypeOptional):
                self._record_expr(node, expected)
                return expected, None
            return _NullLitType(node.line, node.col), None
        if isinstance(v, bool):
            t = _t_prim("logika", node)
            self._record_expr(node, t)
            return t, None
        if isinstance(v, int):
            if node.suffix:
                t = _t_prim(node.suffix, node)
                self._record_expr(node, t)
                return t, None
            t_u = _UntypedInt(v, node.line, node.col)
            if expected is not None and _is_int_type(_canon_type(expected)):
                ce = _canon_type(expected)
                bounds = int_bounds(ce.name, self.ptr_bits)
                if bounds is not None and bounds[0] <= v <= bounds[1]:
                    self._record_expr(node, ce)
                    return ce, None
            self._record_expr(node, t_u)
            return t_u, None
        if isinstance(v, float):
            if node.suffix:
                t = _t_prim(node.suffix, node)
                self._record_expr(node, t)
                return t, None
            t_f = _UntypedFloat(v, node.line, node.col)
            if expected is not None and _is_float_type(_canon_type(expected)):
                ce = _canon_type(expected)
                self._record_expr(node, ce)
                return ce, None
            self._record_expr(node, t_f)
            return t_f, None
        if isinstance(v, str):
            t_s = _StringLitType(node.line, node.col)
            self._record_expr(node, _t_bytes_slice(is_const=True, node=node))
            return t_s, None
        return _ErrorType(), None

    def _check_var_expr(
        self, node: ast.Var, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        if node.name == "Kosong":
            if isinstance(expected, ast.TypeOptional):
                self._record_expr(node, expected)
                return expected, None
            return _NullLitType(node.line, node.col), None
        info = self._lookup_var(node.name)
        if info is not None:
            self._check_var_readable(info, node)
            self._record_expr(node, info.type_expr)
            return info.type_expr, self.var_origin.get(info.var_id)
        if node.name in self.funcs:
            sig = self.funcs[node.name]
            ft = ast.TypeFn([p[1] for p in sig.params], sig.return_type, node.line, node.col)
            self._record_expr(node, ft)
            return ft, None
        if node.name in _FORBIDDEN_HOSTED_STDLIB:
            self._emit(
                "E001",
                f"Modul/fungsi runtime '{node.name}' tidak tersedia pada profil inti",
                node,
                hint="Profil inti berjalan bare-metal tanpa pustaka runtime/stdlib hosted",
            )
            return _ErrorType(), None
        self._emit("E010", f"Simbol '{node.name}' tidak dikenal", node)
        return _ErrorType(), None

    def _check_list_literal(
        self, node: ast.ListLiteral, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        if any(isinstance(el, ast.Spread) for el in node.elements):
            self._emit("E001", "Spread '...' pada daftar dinamis tidak diperbolehkan pada profil inti", node)
            return _ErrorType(), None
        ce = _canon_type(expected) if expected is not None else None
        if isinstance(ce, ast.TypeArray):
            origin: Optional[str] = None
            for el in node.elements:
                et, eo = self._consume_expr(el, expected=ce.elem)
                self._check_assignable(ce.elem, et, el, "elemen array")
                if eo is not None and origin is None:
                    origin = eo
            try:
                exp_len = eval_const_expr(ce.length, self.layout, self._current_const_env())
                if isinstance(exp_len, int) and len(node.elements) != exp_len:
                    self._emit(
                        "E002",
                        f"Jumlah elemen inisialisasi array ({len(node.elements)}) tidak cocok dengan panjang tipe ({exp_len})",
                        node,
                    )
            except ConstEvalError:
                pass
            self._record_expr(node, ce)
            return ce, origin
        self._emit(
            "E001",
            "Daftar dinamis '[...]' tidak diperbolehkan pada profil inti",
            node,
            hint="Beri anotasi tipe array tetap '[T; N]' atau gunakan sintaks pengulangan '[nilai; N]'",
        )
        return _ErrorType(), None

    def _check_array_repeat(
        self, node: ast.ArrayRepeatExpr, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        ce = _canon_type(expected) if expected is not None else None
        elem_exp = ce.elem if isinstance(ce, ast.TypeArray) else None
        val_t, val_orig = self._consume_expr(node.value, expected=elem_exp)
        final_elem = elem_exp if elem_exp is not None else self._finalize_type(val_t)
        if elem_exp is not None:
            self._check_assignable(elem_exp, val_t, node.value, "nilai pengulangan array")
        try:
            count_val = eval_const_expr(node.count, self.layout, self._current_const_env())
        except ConstEvalError as exc:
            self._emit("E012", f"Jumlah elemen '[nilai; N]' harus ekspresi konstan: {exc}", node.count)
            return _ErrorType(), None
        if not isinstance(count_val, int) or isinstance(count_val, bool) or count_val <= 0:
            self._emit("E012", f"Ukuran array tetap '[nilai; N]' harus lebih besar dari 0, mendapat {count_val!r}", node.count)
            return _ErrorType(), None
        if count_val > 1 and self._is_owned_type(final_elem):
            self._emit(
                "E005",
                f"Tidak dapat menggandakan nilai bertipe '@milik' sebanyak {count_val} kali dalam array",
                node,
            )
        arr_t = ast.TypeArray(final_elem, ast.Literal(count_val, node.line, node.col), node.line, node.col)
        self._record_expr(node, arr_t)
        return arr_t, val_orig

    def _check_unary(
        self, node: ast.Unary, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        if node.op == "!":
            ot, _ = self._check_expr(node.operand, expected=_t_prim("logika", node.operand))
            if not isinstance(ot, _ErrorType) and not _is_bool(ot):
                self._emit("E002", f"Operator '!' membutuhkan tipe 'logika', mendapat '{_display_type(ot)}'", node)
            t = _t_prim("logika", node)
            self._record_expr(node, t)
            return t, None

        if node.op == "~":
            ot, _ = self._check_expr(node.operand, expected=expected)
            if isinstance(ot, _UntypedInt):
                res = _UntypedInt(~ot.value, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            if not isinstance(ot, _ErrorType) and not _is_int_type(ot):
                self._emit("E002", f"Operator '~' membutuhkan bilangan bulat, mendapat '{_display_type(ot)}'", node)
                return _ErrorType(), None
            self._record_expr(node, ot)
            return ot, None

        if node.op in ("-", "+"):
            # Negasi literal bulat: izinkan `-128` masuk ke `i8`
            if node.op == "-" and isinstance(node.operand, ast.Literal) and isinstance(node.operand.value, int) and not isinstance(node.operand.value, bool) and not node.operand.suffix:
                neg_val = -node.operand.value
                if expected is not None and _is_int_type(_canon_type(expected)):
                    ce = _canon_type(expected)
                    bounds = int_bounds(ce.name, self.ptr_bits)
                    if bounds is not None and bounds[0] <= neg_val <= bounds[1]:
                        self._record_expr(node.operand, ce)
                        self._record_expr(node, ce)
                        return ce, None
                res = _UntypedInt(neg_val, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            ot, _ = self._check_expr(node.operand, expected=expected)
            if isinstance(ot, _UntypedInt):
                val = -ot.value if node.op == "-" else +ot.value
                res = _UntypedInt(val, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            if isinstance(ot, _UntypedFloat):
                val = -ot.value if node.op == "-" else +ot.value
                res = _UntypedFloat(val, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            if not isinstance(ot, _ErrorType) and not _is_numeric_type(ot):
                self._emit("E002", f"Operator unary '{node.op}' membutuhkan tipe numerik, mendapat '{_display_type(ot)}'", node)
                return _ErrorType(), None
            if node.op == "-" and isinstance(ot, ast.TypePrimitive) and ot.name in UNSIGNED_INT_TYPES:
                self._emit("E002", f"Tidak dapat menegasikan tipe tak bertanda '{ot.name}'", node)
                return _ErrorType(), None
            self._record_expr(node, ot)
            return ot, None

        return _ErrorType(), None

    def _check_binary(
        self, node: ast.Binary, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        op = node.op
        if op in ("&&", "||"):
            lt, _ = self._check_expr(node.left, expected=_t_prim("logika", node.left))
            rt, _ = self._check_expr(node.right, expected=_t_prim("logika", node.right))
            if not isinstance(lt, _ErrorType) and not _is_bool(lt):
                self._emit("E002", f"Operator '{op}' membutuhkan 'logika' di sisi kiri, mendapat '{_display_type(lt)}'", node.left)
            if not isinstance(rt, _ErrorType) and not _is_bool(rt):
                self._emit("E002", f"Operator '{op}' membutuhkan 'logika' di sisi kanan, mendapat '{_display_type(rt)}'", node.right)
            t = _t_prim("logika", node)
            self._record_expr(node, t)
            return t, None

        if op == "??":
            lt, lo = self._check_expr(node.left)
            lt = _canon_type(lt)
            if isinstance(lt, ast.TypeOptional):
                rt, ro = self._check_expr(node.right, expected=lt.inner)
                self._check_assignable(lt.inner, rt, node.right, "cabang kanan '??'")
                self._record_expr(node, lt.inner)
                return lt.inner, lo or ro
            self._emit("E002", f"Operator '??' membutuhkan tipe opsional 'T?', mendapat '{_display_type(lt)}'", node)
            return _ErrorType(), None

        # Evaluasi operan
        if op in ("<<", ">>"):
            left_hint = expected if (expected is not None and _is_int_type(_canon_type(expected))) else None
            lt, lo = self._check_expr(node.left, expected=left_hint)
            rt, ro = self._check_expr(node.right)
        else:
            hint_exp = expected if op in ("+", "-", "*", "/", "%", "+%", "-%", "*%", "&", "|", "^") else None
            lt, lo = self._check_expr(node.left, expected=hint_exp)
            rt_exp = lt if (not isinstance(lt, (_UntypedInt, _UntypedFloat, _ErrorType))) else hint_exp
            rt, ro = self._check_expr(node.right, expected=rt_exp)

        if isinstance(lt, _ErrorType) or isinstance(rt, _ErrorType):
            if op in ("==", "!=", "<", "<=", ">", ">="):
                return _t_prim("logika", node), None
            return _ErrorType(), None

        # Deteksi interpolasi/penggabungan string dinamis (E001)
        if op == "+" and (_is_string_like(lt) or _is_string_like(rt)):
            self._emit(
                "E001",
                "Interpolasi '${...}' dan penggabungan string dinamis tidak diperbolehkan pada profil inti",
                node,
                hint="Gunakan irisan byte statis '&tetap [u8]' atau tulis langsung ke penyangga tetap [u8; N]",
            )
            return _ErrorType(), None

        # Aritmetika pointer: ptr + int, ptr - int, ptr - ptr (wajib bahaya E003!)
        clt = _canon_type(lt)
        crt = _canon_type(rt)
        if op in ("+", "-") and isinstance(clt, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Aritmetika pointer 'ptr {op} ...' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            if op == "-" and isinstance(crt, ast.TypePointer):
                if not self._types_equal(clt.inner, crt.inner):
                    self._emit("E002", f"Pengurangan pointer berbeda tipe: '{_display_type(clt)}' dan '{_display_type(crt)}'", node)
                res = _t_prim("isize", node)
                self._record_expr(node, res)
                return res, None
            if isinstance(crt, _UntypedInt) or _is_int_type(crt):
                if isinstance(crt, _UntypedInt):
                    self._record_expr(node.right, _t_prim("isize", node.right))
                self._record_expr(node, clt)
                return clt, lo
            self._emit("E002", f"Aritmetika pointer membutuhkan offset bulat, mendapat '{_display_type(crt)}'", node.right)
            return clt, lo

        # Pergeseran bit: `<<`, `>>`
        if op in ("<<", ">>"):
            if isinstance(clt, _UntypedInt) and isinstance(crt, _UntypedInt):
                if crt.value < 0 or crt.value >= 64:
                    self._emit(
                        "E012",
                        f"Jumlah geser bit konstan ({crt.value}) di luar rentang valid 0..63",
                        node.right,
                    )
                    return _ErrorType(), None
                val = (clt.value << crt.value) if op == "<<" else (clt.value >> crt.value)
                res = _UntypedInt(val, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            if not (isinstance(clt, _UntypedInt) or _is_int_type(clt)):
                self._emit("E002", f"Operator '{op}' membutuhkan bilangan bulat di sisi kiri, mendapat '{_display_type(clt)}'", node.left)
                return _ErrorType(), None
            if not (isinstance(crt, _UntypedInt) or _is_int_type(crt)):
                self._emit("E002", f"Operator '{op}' membutuhkan bilangan bulat di sisi kanan, mendapat '{_display_type(crt)}'", node.right)
                return _ErrorType(), None
            res_t = self._finalize_type(clt) if isinstance(clt, _UntypedInt) else clt
            bw = int_bit_width(res_t.name, self.ptr_bits) if isinstance(res_t, ast.TypePrimitive) else 64
            shift_const = None
            if isinstance(crt, _UntypedInt):
                shift_const = crt.value
            else:
                try:
                    sv = eval_const_expr(node.right, self.layout, self._current_const_env())
                    if isinstance(sv, int) and not isinstance(sv, bool):
                        shift_const = sv
                except ConstEvalError:
                    pass
            if shift_const is not None and bw is not None and (shift_const < 0 or shift_const >= bw):
                self._emit(
                    "E012",
                    f"Jumlah geser bit konstan ({shift_const}) di luar rentang valid 0..{bw - 1} untuk tipe '{_display_type(res_t)}'",
                    node.right,
                )
            if isinstance(crt, _UntypedInt):
                self._record_expr(node.right, _t_prim("u32", node.right))
            self._record_expr(node, res_t)
            return res_t, None

        # Perbandingan kesetaraan & urutan
        if op in ("==", "!=", "<", "<=", ">", ">="):
            unified = self._unify_binary_operands(clt, crt, node.left, node.right, node, op)
            if unified is not None:
                if op in ("<", "<=", ">", ">="):
                    if not (_is_numeric_type(unified) or isinstance(unified, ast.TypePointer)):
                        self._emit(
                            "E002",
                            f"Operator perbandingan '{op}' tidak berlaku pada tipe '{_display_type(unified)}'",
                            node,
                        )
                else:
                    is_opt_null_cmp = (
                        (isinstance(clt, ast.TypeOptional) and isinstance(crt, _NullLitType))
                        or (isinstance(crt, ast.TypeOptional) and isinstance(clt, _NullLitType))
                    )
                    if not is_opt_null_cmp and not self._supports_equality(unified):
                        self._emit(
                            "E002",
                            f"Operator '{op}' tidak mendukung tipe agregat '{_display_type(unified)}' secara langsung; bandingkan bidangnya",
                            node,
                        )
            res = _t_prim("logika", node)
            self._record_expr(node, res)
            return res, None

        # Aritmetika & Bitwise umum
        if op in ("+", "-", "*", "/", "%", "+%", "-%", "*%", "&", "|", "^"):
            if op in ("+%", "-%", "*%", "&", "|", "^", "%"):
                if not (isinstance(clt, _UntypedInt) or _is_int_type(clt)):
                    self._emit("E002", f"Operator '{op}' membutuhkan bilangan bulat, mendapat '{_display_type(clt)}'", node.left)
                    return _ErrorType(), None
                if not (isinstance(crt, _UntypedInt) or _is_int_type(crt)):
                    self._emit("E002", f"Operator '{op}' membutuhkan bilangan bulat, mendapat '{_display_type(crt)}'", node.right)
                    return _ErrorType(), None
            else:
                if not (isinstance(clt, (_UntypedInt, _UntypedFloat)) or _is_numeric_type(clt)):
                    self._emit("E002", f"Operator '{op}' membutuhkan tipe numerik, mendapat '{_display_type(clt)}'", node.left)
                    return _ErrorType(), None
                if not (isinstance(crt, (_UntypedInt, _UntypedFloat)) or _is_numeric_type(crt)):
                    self._emit("E002", f"Operator '{op}' membutuhkan tipe numerik, mendapat '{_display_type(crt)}'", node.right)
                    return _ErrorType(), None

            res_t = self._unify_binary_operands(clt, crt, node.left, node.right, node, op)
            if res_t is None:
                return _ErrorType(), None
            self._record_expr(node, res_t)
            return res_t, None

        self._emit("E002", f"Operator biner '{op}' tidak didukung pada profil inti", node)
        return _ErrorType(), None

    def _unify_binary_operands(
        self,
        lt: ast.TypeExpr,
        rt: ast.TypeExpr,
        left_node: Any,
        right_node: Any,
        op_node: Any,
        op: str,
    ) -> Optional[ast.TypeExpr]:
        if isinstance(lt, _UntypedInt) and isinstance(rt, _UntypedInt):
            return _t_prim("i64", op_node)
        if isinstance(lt, _UntypedFloat) and isinstance(rt, _UntypedFloat):
            return _t_prim("f64", op_node)
        if isinstance(lt, _UntypedInt) and _is_int_type(rt):
            ok, _ = self._check_assignable(rt, lt, left_node, f"operan kiri '{op}'")
            return rt if ok else None
        if isinstance(rt, _UntypedInt) and _is_int_type(lt):
            ok, _ = self._check_assignable(lt, rt, right_node, f"operan kanan '{op}'")
            return lt if ok else None
        if isinstance(lt, _UntypedFloat) and _is_float_type(rt):
            self._record_expr(left_node, rt)
            return rt
        if isinstance(rt, _UntypedFloat) and _is_float_type(lt):
            self._record_expr(right_node, lt)
            return lt
        # Perbandingan pointer dengan beda `tetap`/`volatil` tapi pointee sama
        if op in ("==", "!=", "<", "<=", ">", ">=") and isinstance(lt, ast.TypePointer) and isinstance(rt, ast.TypePointer):
            if self._types_equal(lt.inner, rt.inner):
                return lt
        # Perbandingan optional dengan `kosong`
        if op in ("==", "!="):
            if isinstance(lt, ast.TypeOptional) and isinstance(rt, _NullLitType):
                self._record_expr(right_node, lt)
                return lt
            if isinstance(rt, ast.TypeOptional) and isinstance(lt, _NullLitType):
                self._record_expr(left_node, rt)
                return rt
        if self._types_equal(lt, rt):
            return lt
        self._emit(
            "E002",
            f"Ketidakcocokan tipe pada operator '{op}': '{_display_type(lt)}' dan '{_display_type(rt)}'",
            op_node,
            hint=f"Samakan tipe kedua operan menggunakan 'sebagai {_display_type(lt)}'",
        )
        return None

    def _check_ternary(
        self, node: ast.Ternary, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        ct, _ = self._check_expr(node.condition, expected=_t_prim("logika", node.condition))
        if not isinstance(ct, _ErrorType) and not _is_bool(ct):
            self._emit("E002", f"Kondisi ternary '?' harus bertipe 'logika', mendapat '{_display_type(ct)}'", node.condition)
        snap = self._snapshot()
        t1, o1 = self._consume_expr(node.then_expr, expected=expected)
        s1 = self._snapshot()
        self._restore(snap)
        t2, o2 = self._consume_expr(node.else_expr, expected=expected if expected is not None else (None if isinstance(t1, (_UntypedInt, _UntypedFloat, _NullLitType)) else t1))
        s2 = self._snapshot()
        self._join_branch_states([s1, s2])

        if _is_never(t1):
            self._record_expr(node, t2)
            return t2, o2
        if _is_never(t2):
            self._record_expr(node, t1)
            return t1, o1
        if expected is not None:
            self._check_assignable(expected, t1, node.then_expr, "cabang benar ternary")
            self._check_assignable(expected, t2, node.else_expr, "cabang salah ternary")
            self._record_expr(node, expected)
            return expected, o1 or o2
        unified = self._unify_binary_operands(_canon_type(t1), _canon_type(t2), node.then_expr, node.else_expr, node, "?:")
        if unified is None:
            return _ErrorType(), o1 or o2
        self._record_expr(node, unified)
        return unified, o1 or o2

    def _check_assign_expr(self, node: ast.AssignExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        is_compound = node.op != "="
        target_t, var_info = self._check_lvalue_mutable(node.target, is_read_too=is_compound)
        if not is_compound:
            val_t, val_orig = self._consume_expr(node.value, expected=target_t if not isinstance(target_t, _ErrorType) else None)
            if not isinstance(target_t, _ErrorType):
                self._check_assignable(target_t, val_t, node.value, "penugasan '='")
            if var_info is not None:
                if val_orig is not None and isinstance(_canon_type(var_info.type_expr), (ast.TypePointer, ast.TypeSlice)):
                    src_info = self._lookup_var(val_orig)
                    if src_info is not None and not src_info.is_static and var_info.scope_depth < src_info.scope_depth:
                        self._emit(
                            "E014",
                            f"Referensi ke variabel lokal '{src_info.name}' tidak dapat disimpan ke '{var_info.name}' yang memiliki masa hidup lebih panjang (dangling borrow)",
                            node,
                            hint=f"Deklarasikan '{src_info.name}' di blok yang sama atau lebih luar daripada '{var_info.name}'",
                        )
                    else:
                        self._register_borrow(var_info.var_id, val_orig, _canon_type(var_info.type_expr), var_info.scope_depth, node)
                self.var_state[var_info.var_id] = "init"
                self.var_origin[var_info.var_id] = val_orig
            elif val_orig is not None and not self._target_traverses_indirection(node.target):
                root = self._root_var_of_lvalue(node.target)
                if root is not None and not root.is_static:
                    self.var_origin[root.var_id] = val_orig
            self._record_expr(node, target_t)
            return target_t, val_orig

        base_op = node.op[:-1]
        val_t, _ = self._check_expr(node.value, expected=target_t if (not isinstance(target_t, _ErrorType) and base_op not in ("<<", ">>") and not isinstance(target_t, ast.TypePointer)) else None)
        if isinstance(target_t, ast.TypePointer) and base_op in ("+", "-"):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Aritmetika pointer '{node.op}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            if not (isinstance(val_t, (_UntypedInt, _ErrorType)) or _is_int_type(val_t)):
                self._emit("E002", f"Offset pointer '{node.op}' harus bilangan bulat", node.value)
            self._record_expr(node, target_t)
            return target_t, None

        if not isinstance(target_t, _ErrorType) and not isinstance(val_t, _ErrorType):
            if base_op in ("<<", ">>"):
                if not _is_int_type(target_t) or not (isinstance(val_t, _UntypedInt) or _is_int_type(val_t)):
                    self._emit("E002", f"Operator '{node.op}' membutuhkan bilangan bulat", node)
                else:
                    bw = int_bit_width(target_t.name, self.ptr_bits) if isinstance(target_t, ast.TypePrimitive) else 64
                    shift_const = val_t.value if isinstance(val_t, _UntypedInt) else None
                    if shift_const is None:
                        try:
                            sv = eval_const_expr(node.value, self.layout, self._current_const_env())
                            if isinstance(sv, int) and not isinstance(sv, bool):
                                shift_const = sv
                        except ConstEvalError:
                            pass
                    if shift_const is not None and bw is not None and (shift_const < 0 or shift_const >= bw):
                        self._emit(
                            "E012",
                            f"Jumlah geser bit konstan ({shift_const}) di luar rentang valid 0..{bw - 1} untuk tipe '{_display_type(target_t)}'",
                            node.value,
                        )
            else:
                self._check_assignable(target_t, val_t, node.value, f"penugasan '{node.op}'")
        self._record_expr(node, target_t)
        return target_t, None

    def _check_update_expr(self, node: ast.UpdateExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        target_t, _ = self._check_lvalue_mutable(node.target, is_read_too=True)
        ct = _canon_type(target_t)
        if isinstance(ct, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Aritmetika pointer '{node.op}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
        elif not isinstance(ct, _ErrorType) and not _is_int_type(ct):
            self._emit("E002", f"Operator '{node.op}' membutuhkan bilangan bulat atau pointer, mendapat '{_display_type(ct)}'", node)
        self._record_expr(node, ct)
        return ct, None

    def _check_cast_expr(self, node: ast.CastExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        target_t = self._validate_type_expr(node.target_type, node)
        node.target_type = target_t
        src_t, src_orig = self._check_expr(node.expr)
        cs = _canon_type(src_t)
        ct = _canon_type(target_t)

        if isinstance(cs, _ErrorType) or isinstance(ct, _ErrorType):
            return ct, src_orig

        # Int -> Pointer (wajib bahaya E003!)
        if (isinstance(cs, _UntypedInt) or _is_int_type(cs)) and isinstance(ct, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Konversi integer ke pointer mentah 'sebagai {_display_type(ct)}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            if isinstance(cs, _UntypedInt):
                self._record_expr(node.expr, _t_prim("usize", node.expr))
            self._record_expr(node, ct)
            return ct, src_orig

        # Pointer -> Integer (aman, seperti Rust `ptr as usize`; hasil adalah alamat bulat biasa)
        if isinstance(cs, ast.TypePointer) and _is_int_type(ct):
            self._record_expr(node, ct)
            return ct, None

        # Pointer -> Pointer (ubah pointee atau hapus tetap/volatil -> wajib bahaya E003!)
        if isinstance(cs, ast.TypePointer) and isinstance(ct, ast.TypePointer):
            changes_pointee = not self._types_equal(cs.inner, ct.inner)
            drops_const = cs.is_const and not ct.is_const
            drops_volatile = cs.is_volatile and not ct.is_volatile
            if (changes_pointee or drops_const or drops_volatile) and self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Konversi pointer '{_display_type(cs)}' ke '{_display_type(ct)}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            self._record_expr(node, ct)
            return ct, src_orig

        # Numerik <-> Numerik / logika
        if (isinstance(cs, (_UntypedInt, _UntypedFloat)) or _is_numeric_type(cs) or _is_bool(cs)) and (
            _is_numeric_type(ct) or _is_bool(ct)
        ):
            self._record_expr(node, ct)
            return ct, None

        # Unit enum <-> Integer
        if isinstance(cs, ast.TypeNamed) and cs.name in self.enums and _is_int_type(ct):
            en = self.layout.get_enum_layout(cs.name)
            if not en.is_tagged_union:
                self._record_expr(node, ct)
                return ct, None
        if isinstance(ct, ast.TypeNamed) and ct.name in self.enums and (isinstance(cs, _UntypedInt) or _is_int_type(cs)):
            en = self.layout.get_enum_layout(ct.name)
            if not en.is_tagged_union:
                self._record_expr(node, ct)
                return ct, None

        # Function pointer <-> pointer / usize dalam bahaya
        if (isinstance(cs, ast.TypeFn) and (isinstance(ct, ast.TypePointer) or _is_int_type(ct))) or (
            isinstance(ct, ast.TypeFn) and (isinstance(cs, ast.TypePointer) or _is_int_type(cs))
        ):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Konversi pointer fungsi 'sebagai {_display_type(ct)}' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            self._record_expr(node, ct)
            return ct, src_orig

        # Optional cast (mis. `0 sebagai *u8?` atau `p sebagai *u8?`)
        if isinstance(ct, ast.TypeOptional):
            if self._types_equal(cs, ct.inner):
                self._record_expr(node, ct)
                return ct, src_orig

        self._emit(
            "E002",
            f"Konversi 'sebagai' tidak valid dari '{_display_type(cs)}' ke '{_display_type(ct)}'",
            node,
        )
        return _ErrorType(), None

    def _check_addr_of(self, node: ast.AddrOfExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        op = node.operand
        if not isinstance(op, (ast.Var, ast.Dot, ast.Index, ast.DerefExpr)):
            self._emit("E002", "Operator '&' hanya dapat mengambil alamat dari variabel, bidang, atau elemen (lvalue)", node)
            return _ErrorType(), None

        inner_t, _inner_orig = self._check_expr(op)
        if isinstance(inner_t, _ErrorType):
            return _ErrorType(), None

        if isinstance(op, ast.Dot) and self._is_bitfield_dot(op):
            self._emit("E002", f"Tidak dapat mengambil alamat bidang bitfield '.{op.name}'", node)
            return _ErrorType(), None

        is_const = False
        origin: Optional[str] = None

        # Tentukan asal stack & imutabilitas (berhenti saat melewati deref / auto-deref pointer / slice)
        cur = op
        traverses_indirection = False
        while isinstance(cur, (ast.Dot, ast.Index)):
            obj_t = _canon_type(self.expr_types.get(id(cur.obj)))
            if isinstance(obj_t, (ast.TypePointer, ast.TypeSlice)):
                traverses_indirection = True
                if obj_t.is_const:
                    is_const = True
                origin = self.expr_origins.get(id(cur.obj))
                if origin is None and isinstance(cur.obj, ast.Var):
                    vinfo = self._lookup_var(cur.obj.name)
                    if vinfo is not None:
                        origin = self.var_origin.get(vinfo.var_id)
                break
            cur = cur.obj

        if not traverses_indirection:
            if isinstance(cur, ast.DerefExpr):
                pt = _canon_type(self.expr_types.get(id(cur.operand)))
                if isinstance(pt, ast.TypePointer) and pt.is_const:
                    is_const = True
                origin = self.expr_origins.get(id(cur.operand))
                if origin is None and isinstance(cur.operand, ast.Var):
                    vinfo = self._lookup_var(cur.operand.name)
                    if vinfo is not None:
                        origin = self.var_origin.get(vinfo.var_id)
            elif isinstance(cur, ast.Var):
                vinfo = self._lookup_var(cur.name)
                if vinfo is not None:
                    if vinfo.is_const:
                        is_const = True
                    if not vinfo.is_static:
                        # Variabel lokal atau parameter by-value berada di stack fungsi ini!
                        origin = vinfo.name

        ptr_t = ast.TypePointer(_canon_type(inner_t), is_const=is_const, is_volatile=False, line=node.line, col=node.col)
        self._record_expr(node, ptr_t)
        return ptr_t, origin

    def _check_deref(self, node: ast.DerefExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        if self.unsafe_depth <= 0:
            self._emit(
                "E003",
                "Dereferensi pointer mentah '*ptr' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                node,
                hint=_BAHAYA_HINT,
            )
        pt, orig = self._check_expr(node.operand)
        pt = _canon_type(pt)
        if isinstance(pt, _ErrorType):
            return _ErrorType(), None
        if not isinstance(pt, ast.TypePointer):
            self._emit("E002", f"Operator '*' membutuhkan tipe pointer, mendapat '{_display_type(pt)}'", node)
            return _ErrorType(), None
        self._record_expr(node, pt.inner)
        out_orig: Optional[str] = None
        if self._may_contain_ref(pt.inner):
            if isinstance(node.operand, ast.AddrOfExpr) and isinstance(node.operand.operand, ast.Var):
                vinfo = self._lookup_var(node.operand.operand.name)
                out_orig = self.var_origin.get(vinfo.var_id) if vinfo is not None else orig
            else:
                out_orig = orig
        return pt.inner, out_orig

    def _check_move_expr(
        self, node: ast.MoveExpr, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        t, orig = self._check_expr(node.operand, expected=expected)
        self._mark_moved_lvalue(node.operand, require_owned_msg=False)
        self._record_expr(node, t)
        return t, orig

    def _check_struct_init(self, node: ast.StructInitExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        if node.type_name not in self.structs:
            if node.type_name in self.unions:
                udecl = self.unions[node.type_name]
                fmap = {f.name: f for f in udecl.fields}
                if len(node.fields) != 1:
                    self._emit("E010", f"Inisialisasi gabungan '{node.type_name}' harus mengisi tepat 1 bidang", node)
                origin: Optional[str] = None
                for fname, fexpr in node.fields:
                    if fname not in fmap:
                        self._emit("E010", f"Bidang '{fname}' tidak ditemukan pada gabungan '{node.type_name}'", fexpr)
                        continue
                    ft, fo = self._consume_expr(fexpr, expected=fmap[fname].type_expr)
                    self._check_assignable(fmap[fname].type_expr, ft, fexpr, f"bidang '{node.type_name}.{fname}'")
                    origin = origin or fo
                ut = ast.TypeNamed(node.type_name, [], node.line, node.col)
                self._record_expr(node, ut)
                return ut, origin
            self._emit("E010", f"Struktur '{node.type_name}' tidak dikenal", node)
            return _ErrorType(), None

        sdecl = self.structs[node.type_name]
        fmap = {f.name: f for f in sdecl.fields}
        seen: Set[str] = set()
        origin = None
        for fname, fexpr in node.fields:
            if fname in seen:
                self._emit("E010", f"Bidang ganda '{fname}' pada literal struktur '{node.type_name}'", fexpr)
                continue
            seen.add(fname)
            if fname not in fmap:
                self._emit("E010", f"Bidang '{fname}' tidak dikenal pada struktur '{node.type_name}'", fexpr)
                self._check_expr(fexpr)
                continue
            ft, fo = self._consume_expr(fexpr, expected=fmap[fname].type_expr)
            self._check_assignable(fmap[fname].type_expr, ft, fexpr, f"bidang '{node.type_name}.{fname}'")
            if fo is not None and origin is None:
                origin = fo

        for f in sdecl.fields:
            if f.name not in seen and f.default_value is None:
                self._emit(
                    "E010",
                    f"Bidang wajib '{f.name}' belum diisi pada literal struktur '{node.type_name}'",
                    node,
                    hint=f"Tambahkan '{f.name}: ...' pada inisialisasi '{node.type_name}'",
                )

        st = ast.TypeNamed(node.type_name, [], node.line, node.col)
        self._record_expr(node, st)
        return st, origin

    def _check_enum_variant(
        self, node: ast.EnumVariantExpr, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        ce = _canon_type(expected) if expected is not None else None

        # Builtin Opsi::Ada(v) & Opsi::Kosong
        if node.enum_name == "Opsi":
            if node.variant == "Kosong":
                if node.args or node.named_args:
                    self._emit("E011", "'Opsi::Kosong' tidak menerima argumen", node)
                if isinstance(ce, ast.TypeOptional):
                    self._record_expr(node, ce)
                    return ce, None
                return _NullLitType(node.line, node.col), None
            if node.variant == "Ada":
                inner_exp = ce.inner if isinstance(ce, ast.TypeOptional) else None
                if _is_void(inner_exp) and not node.args and not node.named_args:
                    res = ast.TypeOptional(inner_exp, node.line, node.col)
                    self._record_expr(node, res)
                    return res, None
                if len(node.args) != 1 or node.named_args:
                    self._emit("E011", f"'Opsi::Ada' membutuhkan tepat 1 argumen, mendapat {len(node.args)}", node)
                    return _ErrorType(), None
                vt, vo = self._consume_expr(node.args[0], expected=inner_exp)
                inner_t = inner_exp if inner_exp is not None else (
                    _t_prim("kosong", node) if isinstance(vt, _NullLitType) else self._finalize_type(vt)
                )
                if inner_exp is not None:
                    self._check_assignable(inner_exp, vt, node.args[0], "nilai 'Opsi::Ada'")
                res = ast.TypeOptional(inner_t, node.line, node.col)
                self._record_expr(node, res)
                return res, vo
            self._emit("E010", f"Varian tidak dikenal '{node.variant}' pada 'Opsi' (gunakan Ada atau Kosong)", node)
            return _ErrorType(), None

        # Builtin Hasil::Ok(v) & Hasil::Galat(e)
        if node.enum_name == "Hasil":
            if node.variant not in ("Ok", "Galat"):
                self._emit("E010", f"Varian tidak dikenal '{node.variant}' pada 'Hasil' (gunakan Ok atau Galat)", node)
                return _ErrorType(), None
            if isinstance(ce, ast.TypeNamed) and ce.name == "Hasil" and len(ce.type_args) == 2:
                ok_t, err_t = ce.type_args
                target_arg = ok_t if node.variant == "Ok" else err_t
                if _is_void(target_arg) and not node.args and not node.named_args:
                    self._record_expr(node, ce)
                    return ce, None
                if len(node.args) != 1 or node.named_args:
                    self._emit("E011", f"'Hasil::{node.variant}' membutuhkan tepat 1 argumen, mendapat {len(node.args)}", node)
                    return _ErrorType(), None
                vt, vo = self._consume_expr(node.args[0], expected=target_arg)
                self._check_assignable(target_arg, vt, node.args[0], f"argumen 'Hasil::{node.variant}'")
                self._record_expr(node, ce)
                return ce, vo
            if len(node.args) != 1 or node.named_args:
                self._emit("E011", f"'Hasil::{node.variant}' membutuhkan tepat 1 argumen, mendapat {len(node.args)}", node)
                return _ErrorType(), None
            vt, vo = self._consume_expr(node.args[0])
            ft = _t_prim("kosong", node) if isinstance(vt, _NullLitType) else self._finalize_type(vt)
            res = (
                ast.TypeNamed("Hasil", [ft, _t_prim("i32", node)], node.line, node.col)
                if node.variant == "Ok"
                else ast.TypeNamed("Hasil", [_t_prim("kosong", node), ft], node.line, node.col)
            )
            self._record_expr(node, res)
            return res, vo

        # User-defined enum
        if node.enum_name not in self.enums:
            self._emit("E010", f"Enum '{node.enum_name}' tidak dikenal", node)
            return _ErrorType(), None
        edecl = self.enums[node.enum_name]
        vdecl = next((v for v in edecl.variants if v.name == node.variant), None)
        if vdecl is None:
            self._emit("E010", f"Varian '{node.variant}' tidak ditemukan pada enum '{node.enum_name}'", node)
            return _ErrorType(), None

        origin: Optional[str] = None
        if vdecl.tuple_types:
            if node.named_args or len(node.args) != len(vdecl.tuple_types):
                self._emit(
                    "E011",
                    f"Varian '{node.enum_name}::{node.variant}' membutuhkan {len(vdecl.tuple_types)} argumen, mendapat {len(node.args)}",
                    node,
                )
            else:
                for arg_e, exp_t in zip(node.args, vdecl.tuple_types):
                    at, ao = self._consume_expr(arg_e, expected=exp_t)
                    self._check_assignable(exp_t, at, arg_e, f"argumen '{node.enum_name}::{node.variant}'")
                    origin = origin or ao
        elif vdecl.struct_fields:
            if node.args:
                self._emit("E011", f"Varian struktur '{node.enum_name}::{node.variant}' harus memakai inisialisasi '{{ bidang: nilai }}'", node)
            fmap = {f.name: f for f in vdecl.struct_fields}
            seen: Set[str] = set()
            for fname, fexpr in node.named_args:
                if fname in seen:
                    self._emit("E010", f"Bidang ganda '{fname}' pada varian '{node.enum_name}::{node.variant}'", fexpr)
                    continue
                seen.add(fname)
                if fname not in fmap:
                    self._emit("E010", f"Bidang '{fname}' tidak ditemukan pada varian '{node.enum_name}::{node.variant}'", fexpr)
                    continue
                ft, fo = self._consume_expr(fexpr, expected=fmap[fname].type_expr)
                self._check_assignable(fmap[fname].type_expr, ft, fexpr, f"bidang '{fname}'")
                origin = origin or fo
            for f in vdecl.struct_fields:
                if f.name not in seen and f.default_value is None:
                    self._emit("E010", f"Bidang wajib '{f.name}' belum diisi pada varian '{node.enum_name}::{node.variant}'", node)
        else:
            if node.args or node.named_args:
                self._emit("E011", f"Varian unit '{node.enum_name}::{node.variant}' tidak menerima argumen", node)

        et = ast.TypeNamed(node.enum_name, [], node.line, node.col)
        self._record_expr(node, et)
        return et, origin

    def _check_dot(self, node: ast.Dot) -> Tuple[ast.TypeExpr, Optional[str]]:
        obj_t, obj_orig = self._check_expr(node.obj)
        ct = _canon_type(obj_t)
        if isinstance(ct, _ErrorType):
            return _ErrorType(), None

        # Builtin `.panjang` & `.data` pada irisan dan array
        if isinstance(ct, (ast.TypeSlice, ast.TypeArray)):
            if node.name == "panjang":
                res = _t_prim("usize", node)
                self._record_expr(node, res)
                return res, None
            if node.name == "data":
                is_const = ct.is_const if isinstance(ct, ast.TypeSlice) else False
                origin = obj_orig
                if isinstance(ct, ast.TypeArray):
                    root = self._root_var_of_lvalue(node.obj)
                    if root is not None:
                        if root.is_const:
                            is_const = True
                        if not root.is_static:
                            origin = root.name
                res = ast.TypePointer(ct.elem, is_const=is_const, is_volatile=False, line=node.line, col=node.col)
                self._record_expr(node, res)
                return res, origin

        # Auto-deref pointer ke struktur/gabungan (membutuhkan bahaya E003!)
        if isinstance(ct, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    f"Akses bidang '.{node.name}' melalui pointer mentah membutuhkan blok 'bahaya {{ ... }}'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            ft = self._lookup_struct_or_union_field(ct.inner, node.name, node, is_read=False)
            self._record_expr(node, ft)
            return ft, obj_orig if self._may_contain_ref(ft) else None

        ft = self._lookup_struct_or_union_field(ct, node.name, node, is_read=True)
        self._record_expr(node, ft)
        return ft, obj_orig if self._may_contain_ref(ft) else None

    def _check_index(self, node: ast.Index) -> Tuple[ast.TypeExpr, Optional[str]]:
        obj_t, obj_orig = self._check_expr(node.obj)
        ct = _canon_type(obj_t)
        idx_t, _ = self._check_expr(node.index, expected=_t_prim("usize", node.index))
        if isinstance(ct, _ErrorType):
            return _ErrorType(), None
        if isinstance(ct, ast.TypeArray):
            self._check_index_bounds(ct, node.index, idx_t, node)
            self._record_expr(node, ct.elem)
            return ct.elem, obj_orig if self._may_contain_ref(ct.elem) else None
        if isinstance(ct, ast.TypeSlice):
            self._check_index_int(idx_t, node.index)
            self._record_expr(node, ct.elem)
            return ct.elem, obj_orig if self._may_contain_ref(ct.elem) else None
        if isinstance(ct, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    "Pengindeksan pointer mentah 'ptr[i]' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            self._check_index_int(idx_t, node.index)
            self._record_expr(node, ct.inner)
            return ct.inner, obj_orig if self._may_contain_ref(ct.inner) else None
        self._emit("E002", f"Tipe '{_display_type(ct)}' tidak mendukung pengindeksan '[...]'", node)
        return _ErrorType(), None

    def _check_slice(self, node: ast.SliceExpr) -> Tuple[ast.TypeExpr, Optional[str]]:
        tgt_t, tgt_orig = self._check_expr(node.target)
        ct = _canon_type(tgt_t)
        if node.start is not None:
            st_t, _ = self._check_expr(node.start, expected=_t_prim("usize", node.start))
            self._check_index_int(st_t, node.start)
        if node.end is not None:
            en_t, _ = self._check_expr(node.end, expected=_t_prim("usize", node.end))
            self._check_index_int(en_t, node.end)

        if isinstance(ct, _ErrorType):
            return _ErrorType(), None

        if isinstance(ct, ast.TypeArray):
            # Pemeriksaan batas irisan statis (E012)
            try:
                arr_len = eval_const_expr(ct.length, self.layout, self._current_const_env())
            except ConstEvalError:
                arr_len = None
            s_val = None
            e_val = None
            if node.start is not None:
                try:
                    s_val = eval_const_expr(node.start, self.layout, self._current_const_env())
                except ConstEvalError:
                    pass
            if node.end is not None:
                try:
                    e_val = eval_const_expr(node.end, self.layout, self._current_const_env())
                except ConstEvalError:
                    pass
            if arr_len is not None:
                if s_val is not None and (s_val < 0 or s_val > arr_len):
                    self._emit("E012", f"Batas awal irisan ({s_val}) di luar batas array berukuran {arr_len}", node)
                if e_val is not None and (e_val < 0 or e_val > arr_len):
                    self._emit("E012", f"Batas akhir irisan ({e_val}) di luar batas array berukuran {arr_len}", node)
            if s_val is not None and e_val is not None and s_val > e_val:
                self._emit("E012", f"Batas awal irisan ({s_val}) lebih besar dari batas akhir ({e_val})", node)

            is_const = False
            origin = tgt_orig
            root = self._root_var_of_lvalue(node.target)
            if root is not None:
                if root.is_const:
                    is_const = True
                if not root.is_static:
                    origin = root.name
            res = ast.TypeSlice(ct.elem, is_const=is_const, line=node.line, col=node.col)
            self._record_expr(node, res)
            return res, origin

        if isinstance(ct, ast.TypeSlice):
            if node.start is not None and node.end is not None:
                try:
                    sv = eval_const_expr(node.start, self.layout, self._current_const_env())
                    ev = eval_const_expr(node.end, self.layout, self._current_const_env())
                    if isinstance(sv, int) and isinstance(ev, int) and sv > ev:
                        self._emit("E012", f"Batas awal irisan ({sv}) lebih besar dari batas akhir ({ev})", node)
                except ConstEvalError:
                    pass
            self._record_expr(node, ct)
            return ct, tgt_orig

        if isinstance(ct, ast.TypePointer):
            if self.unsafe_depth <= 0:
                self._emit(
                    "E003",
                    "Mengiris pointer mentah 'ptr[a..b]' hanya diperbolehkan di dalam blok 'bahaya { ... }'",
                    node,
                    hint=_BAHAYA_HINT,
                )
            if node.end is None:
                self._emit("E002", "Irisan pada pointer mentah wajib menyertakan batas akhir 'ptr[a..b]'", node)
            res = ast.TypeSlice(ct.inner, is_const=ct.is_const, line=node.line, col=node.col)
            self._record_expr(node, res)
            return res, tgt_orig

        self._emit("E002", f"Tipe '{_display_type(ct)}' tidak dapat diiris '[a..b]'", node)
        return _ErrorType(), None

    # ------------------------------------------------------------ Panggilan & Intrinsik
    def _check_call(
        self, node: ast.Call, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        if isinstance(node.callee, ast.Var):
            name = node.callee.name
            if name in _INTRINSIC_NAMES:
                return self._check_intrinsic_call(name, node, expected)
            if self._lookup_var(name) is None:
                if name in self.funcs:
                    sig = self.funcs[name]
                    if self.current_fn_name is not None:
                        self.fn_callees.setdefault(self.current_fn_name, []).append(name)
                    if sig.is_extern and self.unsafe_depth <= 0:
                        self._emit(
                            "E003",
                            f"Pemanggilan fungsi eksternal '{name}()' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                            node,
                            hint=_BAHAYA_HINT,
                        )
                    self._check_call_args(name, sig.params, node.args, node, is_variadic=sig.is_variadic)
                    self._record_expr(node, sig.return_type)
                    return sig.return_type, None
                if name in _FORBIDDEN_HOSTED_STDLIB:
                    self._emit(
                        "E001",
                        f"Fungsi pustaka dinamis '{name}()' tidak diperbolehkan pada profil inti",
                        node,
                        hint="Profil inti tidak terhubung ke runtime aplikasi/libc",
                    )
                    return _ErrorType(), None

        # Panggilan melalui pointer fungsi (`fn_ptr(a, b)`)
        callee_t, _ = self._check_expr(node.callee)
        ct = _canon_type(callee_t)
        if isinstance(ct, _ErrorType):
            for a in node.args:
                self._check_expr(a)
            return _ErrorType(), None
        if isinstance(ct, ast.TypeFn):
            params = [(f"_{i}", pt, False) for i, pt in enumerate(ct.param_types)]
            self._check_call_args("<pointer fungsi>", params, node.args, node, is_variadic=False)
            ret = ct.return_type if ct.return_type is not None else _t_prim("kosong", node)
            self._record_expr(node, ret)
            return ret, None

        self._emit("E002", f"Ekspresi bertipe '{_display_type(ct)}' bukan fungsi yang dapat dipanggil", node)
        return _ErrorType(), None

    def _check_call_args(
        self,
        fn_name: str,
        params: List[Tuple[str, ast.TypeExpr, bool]],
        args: List[Any],
        node: Any,
        is_variadic: bool = False,
    ) -> None:
        min_args = sum(1 for _n, _t, has_def in params if not has_def)
        max_args = len(params)
        if len(args) < min_args or (not is_variadic and len(args) > max_args):
            exp_s = f"minimal {min_args}" if is_variadic else (
                f"{min_args}" if min_args == max_args else f"{min_args}..{max_args}"
            )
            self._emit(
                "E011",
                f"Fungsi '{fn_name}' mengharapkan {exp_s} argumen, mendapat {len(args)}",
                node,
            )
            for a in args:
                self._check_expr(a)
            return
        for idx, arg in enumerate(args):
            if idx < len(params):
                pname, ptype, _ = params[idx]
                at, _ = self._consume_expr(arg, expected=ptype)
                self._check_assignable(ptype, at, arg, f"argumen '{pname}' pada '{fn_name}'")
            else:
                # Argumen variadik
                self._consume_expr(arg)

    def _require_arity(self, name: str, args: List[Any], expected_n: int, node: Any) -> bool:
        if len(args) != expected_n:
            self._emit(
                "E011",
                f"Intrinsik '{name}' membutuhkan tepat {expected_n} argumen, mendapat {len(args)}",
                node,
            )
            return False
        return True

    def _require_bahaya(self, name: str, node: Any) -> None:
        if self.unsafe_depth <= 0:
            self._emit(
                "E003",
                f"Intrinsik tingkat rendah '{name}()' hanya diperbolehkan di dalam blok 'bahaya {{ ... }}'",
                node,
                hint=_BAHAYA_HINT,
            )

    def _check_atomic_ordering(self, arg: Any, name: str) -> None:
        if isinstance(arg, ast.Var) and arg.name in _ATOMIC_ORDERINGS:
            return
        self._emit(
            "E002",
            f"Urutan memori atomik pada '{name}' tidak valid (pilihan: santai, ambil, lepas, ambil_lepas, urut)",
            arg,
        )

    def _check_intrinsic_call(
        self, name: str, node: ast.Call, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        args = node.args

        # 1. Layout / Comptime: ukuran, sejajar, geser
        if name in ("ukuran", "sejajar"):
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            te = expr_to_type_expr(args[0])
            if te is None:
                self._emit("E010", f"Argumen '{name}()' harus berupa nama tipe sistem yang valid", args[0])
                return _ErrorType(), None
            vte = self._validate_type_expr(te, args[0])
            if not isinstance(vte, _ErrorType):
                try:
                    self.layout.size_align(vte)
                except LayoutError as exc:
                    self._emit("E010", str(exc), args[0])
            res = _t_prim("usize", node)
            self._record_expr(node, res)
            return res, None

        if name == "geser":
            if not self._require_arity(name, args, 2, node):
                return _ErrorType(), None
            if not isinstance(args[0], ast.Var) or not isinstance(args[1], ast.Var):
                self._emit("E010", "Argumen 'geser(Struktur, bidang)' harus nama struktur dan nama bidang", node)
                return _ErrorType(), None
            try:
                self.layout.field_offset(args[0].name, args[1].name)
            except LayoutError as exc:
                self._emit("E010", str(exc), node)
            res = _t_prim("usize", node)
            self._record_expr(node, res)
            return res, None

        # 2. Volatile MMIO (wajib bahaya)
        if name == "baca_volatil":
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            pt, _ = self._check_expr(args[0])
            pt = _canon_type(pt)
            if isinstance(pt, _ErrorType):
                return _ErrorType(), None
            if not isinstance(pt, ast.TypePointer):
                self._emit("E002", f"'baca_volatil' membutuhkan pointer, mendapat '{_display_type(pt)}'", args[0])
                return _ErrorType(), None
            self._record_expr(node, pt.inner)
            return pt.inner, None

        if name == "tulis_volatil":
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 2, node):
                return _ErrorType(), None
            pt, _ = self._check_expr(args[0])
            pt = _canon_type(pt)
            if isinstance(pt, _ErrorType):
                self._check_expr(args[1])
                return _t_prim("kosong", node), None
            if not isinstance(pt, ast.TypePointer):
                self._emit("E002", f"'tulis_volatil' membutuhkan pointer, mendapat '{_display_type(pt)}'", args[0])
                self._check_expr(args[1])
                return _t_prim("kosong", node), None
            if pt.is_const:
                self._emit("E009", f"Tidak dapat memanggil 'tulis_volatil' pada pointer tetap '{_display_type(pt)}'", args[0])
            vt, _ = self._consume_expr(args[1], expected=pt.inner)
            self._check_assignable(pt.inner, vt, args[1], "nilai 'tulis_volatil'")
            res = _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        # 3. Memori mentah (wajib bahaya)
        if name in ("salin_memori", "geser_memori"):
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 3, node):
                return _ErrorType(), None
            p_mut_u8 = ast.TypePointer(_t_prim("u8", node), False, False, node.line, node.col)
            p_const_u8 = ast.TypePointer(_t_prim("u8", node), True, False, node.line, node.col)
            t0, _ = self._check_expr(args[0], expected=p_mut_u8)
            t1, _ = self._check_expr(args[1], expected=p_const_u8)
            t2, _ = self._check_expr(args[2], expected=_t_prim("usize", args[2]))
            self._check_assignable(p_mut_u8, t0, args[0], f"tujuan '{name}'")
            self._check_assignable(p_const_u8, t1, args[1], f"sumber '{name}'")
            self._check_assignable(_t_prim("usize", args[2]), t2, args[2], f"ukuran '{name}'")
            self._record_expr(node, p_mut_u8)
            return p_mut_u8, None

        if name == "isi_memori":
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 3, node):
                return _ErrorType(), None
            p_mut_u8 = ast.TypePointer(_t_prim("u8", node), False, False, node.line, node.col)
            t0, _ = self._check_expr(args[0], expected=p_mut_u8)
            t1, _ = self._check_expr(args[1], expected=_t_prim("u8", args[1]))
            t2, _ = self._check_expr(args[2], expected=_t_prim("usize", args[2]))
            self._check_assignable(p_mut_u8, t0, args[0], "tujuan 'isi_memori'")
            self._check_assignable(_t_prim("u8", args[1]), t1, args[1], "nilai 'isi_memori'")
            self._check_assignable(_t_prim("usize", args[2]), t2, args[2], "ukuran 'isi_memori'")
            self._record_expr(node, p_mut_u8)
            return p_mut_u8, None

        if name == "banding_memori":
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 3, node):
                return _ErrorType(), None
            p_const_u8 = ast.TypePointer(_t_prim("u8", node), True, False, node.line, node.col)
            t0, _ = self._check_expr(args[0], expected=p_const_u8)
            t1, _ = self._check_expr(args[1], expected=p_const_u8)
            t2, _ = self._check_expr(args[2], expected=_t_prim("usize", args[2]))
            self._check_assignable(p_const_u8, t0, args[0], "argumen a 'banding_memori'")
            self._check_assignable(p_const_u8, t1, args[1], "argumen b 'banding_memori'")
            self._check_assignable(_t_prim("usize", args[2]), t2, args[2], "ukuran 'banding_memori'")
            res = _t_prim("i32", node)
            self._record_expr(node, res)
            return res, None

        # 4. Atomik (AMAN - tidak memerlukan bahaya!)
        if name == "pagar_memori":
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            self._check_atomic_ordering(args[0], name)
            res = _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        if name == "atomik_muat":
            if not self._require_arity(name, args, 2, node):
                return _ErrorType(), None
            pt, _ = self._check_expr(args[0])
            pt = _canon_type(pt)
            self._check_atomic_ordering(args[1], name)
            if isinstance(pt, _ErrorType):
                return _ErrorType(), None
            if not isinstance(pt, ast.TypePointer) or not (_is_int_type(pt.inner) or _is_bool(pt.inner) or isinstance(pt.inner, ast.TypePointer)):
                self._emit("E002", f"'atomik_muat' membutuhkan pointer ke integer/logika/pointer, mendapat '{_display_type(pt)}'", args[0])
                return _ErrorType(), None
            self._record_expr(node, pt.inner)
            return pt.inner, None

        if name in ("atomik_simpan", "atomik_tukar", "atomik_tambah", "atomik_kurang"):
            if not self._require_arity(name, args, 3, node):
                return _ErrorType(), None
            pt, _ = self._check_expr(args[0])
            pt = _canon_type(pt)
            self._check_atomic_ordering(args[2], name)
            if isinstance(pt, _ErrorType):
                self._check_expr(args[1])
                return _ErrorType(), None
            if not isinstance(pt, ast.TypePointer):
                self._emit("E002", f"'{name}' membutuhkan pointer, mendapat '{_display_type(pt)}'", args[0])
                self._check_expr(args[1])
                return _ErrorType(), None
            if pt.is_const:
                self._emit("E009", f"Tidak dapat memanggil '{name}' pada pointer tetap '{_display_type(pt)}'", args[0])
            if name in ("atomik_tambah", "atomik_kurang") and not _is_int_type(pt.inner):
                self._emit("E002", f"'{name}' membutuhkan pointer ke bilangan bulat, mendapat '{_display_type(pt)}'", args[0])
            elif not (_is_int_type(pt.inner) or _is_bool(pt.inner) or isinstance(pt.inner, ast.TypePointer)):
                self._emit("E002", f"'{name}' membutuhkan pointer ke integer/logika/pointer, mendapat '{_display_type(pt)}'", args[0])
            vt, _ = self._check_expr(args[1], expected=pt.inner)
            self._check_assignable(pt.inner, vt, args[1], f"nilai '{name}'")
            res = _t_prim("kosong", node) if name == "atomik_simpan" else pt.inner
            self._record_expr(node, res)
            return res, None

        if name == "atomik_banding_tukar":
            if not self._require_arity(name, args, 5, node):
                return _ErrorType(), None
            pt, _ = self._check_expr(args[0])
            pt = _canon_type(pt)
            ht, _ = self._check_expr(args[1])
            ht = _canon_type(ht)
            self._check_atomic_ordering(args[3], name)
            self._check_atomic_ordering(args[4], name)
            if not isinstance(pt, _ErrorType):
                if not isinstance(pt, ast.TypePointer):
                    self._emit("E002", f"'atomik_banding_tukar' argumen 1 harus pointer, mendapat '{_display_type(pt)}'", args[0])
                else:
                    if pt.is_const:
                        self._emit("E009", "Target 'atomik_banding_tukar' tidak boleh '*tetap T'", args[0])
                    if not (_is_int_type(pt.inner) or _is_bool(pt.inner) or isinstance(pt.inner, ast.TypePointer)):
                        self._emit(
                            "E002",
                            f"'atomik_banding_tukar' membutuhkan pointer ke integer/logika/pointer, mendapat '{_display_type(pt)}'",
                            args[0],
                        )
                    if not isinstance(ht, _ErrorType):
                        if not isinstance(ht, ast.TypePointer) or not self._types_equal(ht.inner, pt.inner):
                            self._emit("E002", f"Argumen harapan harus bertipe '*{_display_type(pt.inner)}', mendapat '{_display_type(ht)}'", args[1])
                        elif ht.is_const:
                            self._emit("E009", "Argumen harapan 'atomik_banding_tukar' tidak boleh '*tetap T'", args[1])
                    nt, _ = self._check_expr(args[2], expected=pt.inner)
                    self._check_assignable(pt.inner, nt, args[2], "nilai baru 'atomik_banding_tukar'")
            else:
                self._check_expr(args[2])
            res = _t_prim("logika", node)
            self._record_expr(node, res)
            return res, None

        # 5. Port I/O & CPU
        if name in ("port_baca_u8", "port_baca_u16"):
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            t0, _ = self._check_expr(args[0], expected=_t_prim("u16", args[0]))
            self._check_assignable(_t_prim("u16", args[0]), t0, args[0], f"port '{name}'")
            res = _t_prim("u8" if name == "port_baca_u8" else "u16", node)
            self._record_expr(node, res)
            return res, None

        if name in ("port_tulis_u8", "port_tulis_u16"):
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 2, node):
                return _ErrorType(), None
            val_t_exp = _t_prim("u8" if name == "port_tulis_u8" else "u16", args[1])
            t0, _ = self._check_expr(args[0], expected=_t_prim("u16", args[0]))
            t1, _ = self._check_expr(args[1], expected=val_t_exp)
            self._check_assignable(_t_prim("u16", args[0]), t0, args[0], f"port '{name}'")
            self._check_assignable(val_t_exp, t1, args[1], f"nilai '{name}'")
            res = _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        if name in ("cpu_henti", "interupsi_mati", "interupsi_hidup"):
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 0, node):
                return _ErrorType(), None
            res = _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        if name == "cpu_jeda":
            # Aman! Tidak butuh bahaya
            if not self._require_arity(name, args, 0, node):
                return _ErrorType(), None
            res = _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        # 6. Kontrol, Opsi, Hasil, Irisan
        if name == "panik":
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            mt, _ = self._check_expr(args[0], expected=_t_bytes_slice(is_const=True, node=args[0]))
            cmt = _canon_type(mt)
            valid = (
                isinstance(cmt, (_ErrorType, _StringLitType))
                or (isinstance(cmt, ast.TypeSlice) and isinstance(cmt.elem, ast.TypePrimitive) and cmt.elem.name == "u8")
                or (isinstance(cmt, ast.TypePointer) and isinstance(cmt.inner, ast.TypePrimitive) and cmt.inner.name == "u8")
                or (isinstance(cmt, ast.TypePrimitive) and cmt.name == "teks")
            )
            if not valid:
                self._emit(
                    "E002",
                    f"'panik' membutuhkan pesan '&tetap [u8]', '&[u8]', '*tetap u8', atau 'teks', mendapat '{_display_type(cmt)}'",
                    args[0],
                )
            res = _t_prim("tak_kembali", node)
            self._record_expr(node, res)
            return res, None

        if name == "Ada":
            ce = _canon_type(expected) if expected is not None else None
            inner_exp = ce.inner if isinstance(ce, ast.TypeOptional) else None
            if _is_void(inner_exp) and len(args) == 0:
                res = ast.TypeOptional(inner_exp, node.line, node.col)
                self._record_expr(node, res)
                return res, None
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            vt, vo = self._consume_expr(args[0], expected=inner_exp)
            inner_t = inner_exp if inner_exp is not None else (
                _t_prim("kosong", node) if isinstance(vt, _NullLitType) else self._finalize_type(vt)
            )
            if inner_exp is not None:
                self._check_assignable(inner_exp, vt, args[0], "argumen 'Ada'")
            res = ast.TypeOptional(inner_t, node.line, node.col)
            self._record_expr(node, res)
            return res, vo

        if name in ("Ok", "Galat"):
            ce = _canon_type(expected) if expected is not None else None
            if isinstance(ce, ast.TypeNamed) and ce.name == "Hasil" and len(ce.type_args) == 2:
                target_arg = ce.type_args[0] if name == "Ok" else ce.type_args[1]
                if _is_void(target_arg) and len(args) == 0:
                    self._record_expr(node, ce)
                    return ce, None
                if not self._require_arity(name, args, 1, node):
                    return _ErrorType(), None
                vt, vo = self._consume_expr(args[0], expected=target_arg)
                self._check_assignable(target_arg, vt, args[0], f"argumen '{name}'")
                self._record_expr(node, ce)
                return ce, vo
            if not self._require_arity(name, args, 1, node):
                return _ErrorType(), None
            self._emit("E002", f"Konstruktor '{name}(...)' membutuhkan konteks tipe 'Hasil<T, E>' yang eksplisit", node)
            return _ErrorType(), None

        if name == "buat_irisan":
            self._require_bahaya(name, node)
            if not self._require_arity(name, args, 2, node):
                return _ErrorType(), None
            pt, po = self._check_expr(args[0])
            pt = _canon_type(pt)
            lt, _ = self._check_expr(args[1], expected=_t_prim("usize", args[1]))
            self._check_assignable(_t_prim("usize", args[1]), lt, args[1], "panjang 'buat_irisan'")
            if isinstance(pt, _ErrorType):
                return _ErrorType(), None
            if not isinstance(pt, ast.TypePointer):
                self._emit("E002", f"'buat_irisan' argumen pertama harus pointer, mendapat '{_display_type(pt)}'", args[0])
                return _ErrorType(), None
            res = ast.TypeSlice(pt.inner, is_const=pt.is_const, line=node.line, col=node.col)
            self._record_expr(node, res)
            return res, po

        return _ErrorType(), None

    # ------------------------------------------------------------ Cocokkan & E007
    def _check_match(
        self, node: ast.MatchExpr, expected: Optional[ast.TypeExpr]
    ) -> Tuple[ast.TypeExpr, Optional[str]]:
        subj_t, subj_orig = self._consume_expr(node.subject)
        cs = _canon_type(subj_t)

        is_direct = id(node) in self._direct_match_ids
        if is_direct:
            self._direct_match_ids.discard(id(node))

        # Analisis exhaustiveness (E007)
        has_unconditional_wild = False
        covered_variants: Set[str] = set()
        covered_bools: Set[bool] = set()

        snap = self._snapshot()
        arm_types: List[ast.TypeExpr] = []
        arm_origins: List[Optional[str]] = []
        non_term_snaps: List[Tuple[Dict[int, str], Dict[int, Optional[str]]]] = []
        all_arms_terminate = True

        prev_loop = self._loop_depth_in_lambda
        if not is_direct:
            self._in_expr_lambda_depth += 1
            self._loop_depth_in_lambda = 0
        try:
            for arm in node.arms:
                self._restore(snap)
                self.scopes.append({})
                self._scope_deferred_moves.append(set())
                try:
                    is_uncond = arm.guard is None
                    if is_uncond and arm.is_default:
                        has_unconditional_wild = True

                    for pat in arm.patterns:
                        if pat.kind == "wildcard":
                            if is_uncond:
                                has_unconditional_wild = True
                        elif pat.kind == "bind":
                            if is_uncond:
                                has_unconditional_wild = True
                            self._define_var(
                                pat.value, cs, is_const=False, initialized=True,
                                node=pat, origin=subj_orig,
                            )
                        elif pat.kind == "literal":
                            lt, _ = self._check_expr(pat.value, expected=cs if not isinstance(cs, _ErrorType) else None)
                            if isinstance(cs, ast.TypeOptional) and isinstance(pat.value, ast.Literal) and pat.value.value is None:
                                if is_uncond:
                                    covered_variants.add("Kosong")
                            elif _is_bool(cs) and isinstance(pat.value, ast.Literal) and isinstance(pat.value.value, bool):
                                if is_uncond:
                                    covered_bools.add(pat.value.value)
                            elif not isinstance(cs, _ErrorType):
                                self._check_assignable(cs, lt, pat.value, "pola literal 'cocokkan'")
                        elif pat.kind == "range":
                            lo_t, _ = self._check_expr(pat.value[0], expected=cs if _is_int_type(cs) else None)
                            hi_t, _ = self._check_expr(pat.value[1], expected=cs if _is_int_type(cs) else None)
                            if not isinstance(cs, _ErrorType):
                                self._check_assignable(cs, lo_t, pat.value[0], "batas bawah pola rentang")
                                self._check_assignable(cs, hi_t, pat.value[1], "batas atas pola rentang")
                        elif pat.kind == "enum":
                            self._check_enum_match_pattern(pat, cs, subj_orig, is_uncond, covered_variants)

                    if arm.guard is not None:
                        gt, _ = self._check_expr(arm.guard, expected=_t_prim("logika", arm.guard))
                        if not isinstance(gt, _ErrorType) and not _is_bool(gt):
                            self._emit("E002", f"Penjaga 'jika' pada 'cocokkan' harus bertipe 'logika', mendapat '{_display_type(gt)}'", arm.guard)

                    arm_term = False
                    if not arm.body_is_block:
                        bt, bo = self._consume_expr(arm.body, expected=expected)
                        arm_types.append(bt)
                        arm_origins.append(bo)
                        if _is_never(bt):
                            arm_term = True
                    else:
                        stmts = arm.body.statements
                        last_t: ast.TypeExpr = _t_prim("kosong", arm)
                        last_o: Optional[str] = None
                        for idx, st in enumerate(stmts):
                            is_last = idx == len(stmts) - 1
                            if is_last and isinstance(st, ast.ExprStmt) and not (
                                expected is not None
                                and _is_void(expected)
                                and isinstance(st.expr, (ast.AssignExpr, ast.UpdateExpr))
                            ):
                                last_t, last_o = self._consume_expr(st.expr, expected=expected)
                                if _is_never(last_t):
                                    arm_term = True
                            else:
                                if self._check_stmt(st):
                                    arm_term = True
                        arm_types.append(_t_prim("tak_kembali", arm) if arm_term else last_t)
                        arm_origins.append(last_o)

                    if not arm_term:
                        self._check_deferred_moves_at_exit(self._scope_deferred_moves[-1], arm)
                        all_arms_terminate = False
                        non_term_snaps.append(self._snapshot())
                finally:
                    self.scopes.pop()
                    self._scope_deferred_moves.pop()
        finally:
            if not is_direct:
                self._in_expr_lambda_depth -= 1
                self._loop_depth_in_lambda = prev_loop

        # Verifikasi exhaustiveness (E007)
        is_exhaustive = has_unconditional_wild
        if not has_unconditional_wild and not isinstance(cs, _ErrorType):
            if isinstance(cs, ast.TypeNamed) and cs.name in self.enums:
                edecl = self.enums[cs.name]
                all_vars = [v.name for v in edecl.variants]
                missing = [v for v in all_vars if v not in covered_variants]
                if missing:
                    self._emit(
                        "E007",
                        f"Pencocokan 'cocokkan' pada enum '{cs.name}' tidak lengkap; "
                        f"varian belum ditangani: {', '.join(missing)}",
                        node,
                        hint=f"Tambahkan cabang 'pola {cs.name}::{missing[0]} => ...' atau cabang 'lainnya => ...'",
                    )
                else:
                    is_exhaustive = True
            elif isinstance(cs, ast.TypeOptional):
                missing = [v for v in ("Ada", "Kosong") if v not in covered_variants]
                if missing:
                    self._emit(
                        "E007",
                        f"Pencocokan 'cocokkan' pada tipe opsional '{_display_type(cs)}' tidak lengkap; "
                        f"cabang belum ditangani: {', '.join(missing)}",
                        node,
                        hint="Tangani 'Opsi::Ada(v)' dan 'Opsi::Kosong' (atau tambahkan 'lainnya => ...')",
                    )
                else:
                    is_exhaustive = True
            elif isinstance(cs, ast.TypeNamed) and cs.name == "Hasil" and len(cs.type_args) == 2:
                missing = [v for v in ("Ok", "Galat") if v not in covered_variants]
                if missing:
                    self._emit(
                        "E007",
                        f"Pencocokan 'cocokkan' pada 'Hasil' tidak lengkap; "
                        f"varian belum ditangani: {', '.join(missing)}",
                        node,
                        hint="Tangani 'Hasil::Ok(v)' dan 'Hasil::Galat(e)' (atau tambahkan 'lainnya => ...')",
                    )
                else:
                    is_exhaustive = True
            elif _is_bool(cs):
                if covered_bools == {True, False}:
                    is_exhaustive = True
                else:
                    self._emit(
                        "E007",
                        "Pencocokan 'cocokkan' pada 'logika' belum mencakup 'benar' dan 'salah'",
                        node,
                        hint="Tambahkan cabang yang hilang atau 'lainnya => ...'",
                    )
            else:
                self._emit(
                    "E007",
                    f"Pencocokan 'cocokkan' pada '{_display_type(cs)}' wajib menyertakan cabang 'lainnya => ...' atau 'pola _'",
                    node,
                    hint="Tambahkan cabang 'lainnya => ...'",
                )

        if is_exhaustive and non_term_snaps:
            self._join_branch_states(non_term_snaps)
        elif not is_exhaustive:
            self._join_branch_states([snap] + non_term_snaps)
        elif is_exhaustive and all_arms_terminate and node.arms:
            res = _t_prim("tak_kembali", node)
            self._record_expr(node, res)
            return res, None

        # Satukan tipe hasil dari seluruh cabang non-divergen
        non_never = [t for t in arm_types if not _is_never(t)]
        merged_orig = next((o for o in arm_origins if o is not None), None)
        if not non_never:
            res = _t_prim("tak_kembali", node) if (is_exhaustive and node.arms) else _t_prim("kosong", node)
            self._record_expr(node, res)
            return res, None

        if expected is not None and not _is_void(expected):
            for idx, (arm, at) in enumerate(zip(node.arms, arm_types)):
                if not _is_never(at):
                    self._check_assignable(expected, at, arm.body, f"cabang #{idx + 1} 'cocokkan'")
            self._record_expr(node, expected)
            return expected, merged_orig

        concrete = [t for t in non_never if not isinstance(t, (_UntypedInt, _UntypedFloat, _NullLitType, _ErrorType))]
        res_t = concrete[0] if concrete else self._finalize_type(non_never[0])
        for idx, (arm, at) in enumerate(zip(node.arms, arm_types)):
            if not _is_never(at):
                self._check_assignable(res_t, at, arm.body, f"cabang #{idx + 1} 'cocokkan'")
        self._record_expr(node, res_t)
        return res_t, merged_orig

    def _check_enum_match_pattern(
        self,
        pat: ast.MatchPattern,
        subj_t: ast.TypeExpr,
        subj_orig: Optional[str],
        is_uncond: bool,
        covered_variants: Set[str],
    ) -> None:
        if isinstance(subj_t, _ErrorType):
            return

        # Opsi<T> / T?
        if isinstance(subj_t, ast.TypeOptional):
            if pat.enum_name != "Opsi" or pat.variant_name not in ("Ada", "Kosong"):
                self._emit("E010", f"Pola '{pat.enum_name}::{pat.variant_name}' tidak cocok untuk tipe '{_display_type(subj_t)}'", pat)
                return
            if is_uncond:
                covered_variants.add(pat.variant_name)
            if pat.variant_name == "Ada":
                if _is_void(subj_t.inner) and len(pat.bindings) == 0:
                    return
                if len(pat.bindings) != 1:
                    self._emit("E011", f"Pola 'Opsi::Ada' mengharapkan 1 pengikatan, mendapat {len(pat.bindings)}", pat)
                elif pat.bindings[0] != "_":
                    if _is_void(subj_t.inner):
                        self._emit("E002", "Tidak dapat mengikat variabel pada muatan 'Opsi<kosong>'; gunakan 'Opsi::Ada' atau 'Opsi::Ada(_)'", pat)
                    else:
                        self._define_var(pat.bindings[0], subj_t.inner, initialized=True, node=pat, origin=subj_orig)
            elif pat.bindings:
                self._emit("E011", "Pola 'Opsi::Kosong' tidak menerima pengikatan", pat)
            return

        # Hasil<T, E>
        if isinstance(subj_t, ast.TypeNamed) and subj_t.name == "Hasil" and len(subj_t.type_args) == 2:
            if pat.enum_name != "Hasil" or pat.variant_name not in ("Ok", "Galat"):
                self._emit("E010", f"Pola '{pat.enum_name}::{pat.variant_name}' tidak cocok untuk '{_display_type(subj_t)}'", pat)
                return
            if is_uncond:
                covered_variants.add(pat.variant_name)
            bind_t = subj_t.type_args[0] if pat.variant_name == "Ok" else subj_t.type_args[1]
            if _is_void(bind_t) and len(pat.bindings) == 0:
                return
            if len(pat.bindings) != 1:
                self._emit("E011", f"Pola 'Hasil::{pat.variant_name}' mengharapkan 1 pengikatan, mendapat {len(pat.bindings)}", pat)
            elif pat.bindings[0] != "_":
                if _is_void(bind_t):
                    self._emit("E002", f"Tidak dapat mengikat variabel pada muatan 'kosong' di 'Hasil::{pat.variant_name}'; gunakan 'Hasil::{pat.variant_name}' atau 'Hasil::{pat.variant_name}(_)'", pat)
                else:
                    self._define_var(pat.bindings[0], bind_t, initialized=True, node=pat, origin=subj_orig)
            return

        # User-defined enum
        if isinstance(subj_t, ast.TypeNamed) and subj_t.name in self.enums:
            if pat.enum_name != subj_t.name:
                self._emit(
                    "E002",
                    f"Pola enum '{pat.enum_name}' tidak cocok dengan subjek bertipe '{subj_t.name}'",
                    pat,
                )
                return
            edecl = self.enums[subj_t.name]
            vdecl = next((v for v in edecl.variants if v.name == pat.variant_name), None)
            if vdecl is None:
                self._emit("E010", f"Varian '{pat.variant_name}' tidak ditemukan pada enum '{subj_t.name}'", pat)
                return
            if is_uncond:
                covered_variants.add(vdecl.name)
            if vdecl.tuple_types:
                if pat.value != "tuple" or len(pat.bindings) != len(vdecl.tuple_types):
                    self._emit(
                        "E011",
                        f"Varian '{subj_t.name}::{vdecl.name}' mengharapkan {len(vdecl.tuple_types)} pengikatan tuple",
                        pat,
                    )
                else:
                    for bname, bt in zip(pat.bindings, vdecl.tuple_types):
                        if bname != "_":
                            self._define_var(bname, bt, initialized=True, node=pat, origin=subj_orig)
            elif vdecl.struct_fields:
                if not isinstance(pat.value, dict):
                    self._emit("E011", f"Varian struktur '{subj_t.name}::{vdecl.name}' membutuhkan pola '{{ bidang, ... }}'", pat)
                else:
                    fmap = {f.name: f.type_expr for f in vdecl.struct_fields}
                    for fname, bname in pat.value.items():
                        if fname not in fmap:
                            self._emit("E010", f"Bidang '{fname}' tidak ditemukan pada varian '{subj_t.name}::{vdecl.name}'", pat)
                        elif bname != "_":
                            self._define_var(bname, fmap[fname], initialized=True, node=pat, origin=subj_orig)
            else:
                if pat.bindings:
                    self._emit("E011", f"Varian unit '{subj_t.name}::{vdecl.name}' tidak menerima pengikatan", pat)
            return

        self._emit("E002", f"Pola enum '{pat.enum_name}::{pat.variant_name}' tidak cocok untuk subjek bertipe '{_display_type(subj_t)}'", pat)


# ------------------------------------------------------------ Entry point publik
def check_inti_program(
    program: ast.Program,
    filename: str = "<input>",
    source: str = "",
    target_arch: str = "x86_64",
) -> Tuple[List[IntiDiagnostic], Optional[IRModule]]:
    """Jalankan analisis statis ketat `profil inti` dan turunkan ke `IRModule` bila bersih."""
    checker = IntiChecker(filename=filename, source=source, target_arch=target_arch)
    return checker.check(program)

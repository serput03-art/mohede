"""Typed Systems IR & Exact C/x86-64 ABI Layout Engine untuk Mohede v3.0.0 (`profil inti`).

Modul ini (100% Python stdlib) menjadi jembatan antara analisis statis
(`mohede/inti_checker.py`) dan backend kompilator bare-metal freestanding
(`mohede/inti_compiler.py`):

- Representasi IR bertipe eksplisit (`IRModule`, `IRStruct`, `IRUnion`,
  `IREnum`, `IRStatic`, `IRExternFn`, `IRFunction`, `IRLocal`, `IRCompileAssert`).
- Mesin tata letak ABI C / x86-64 eksak (`LayoutEngine`, `compute_struct_layout`)
  yang mematuhi `@tataletak(c)`, `@padat`, `@sejajar(N)`, dan pengepakan bitfield.
- Evaluator ekspresi konstan waktu kompilasi (`eval_const_expr`) termasuk
  `ukuran(T)`, `sejajar(T)`, `geser(Struktur, bidang)`, dan diskriminan `Enum::Varian`.
- Formatter `--dump-ir` (`format_ir`) dan `--laporan-stack` (`format_stack_report`)
  lengkap dengan deteksi siklus rekursi pada graf panggilan.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from . import ast_nodes as ast

# ---------------------------------------------------------------- Konstanta tipe
ARCH_32BIT = frozenset({"x86", "i386", "i686", "arm", "armv7", "riscv32", "wasm32"})

UNSIGNED_INT_TYPES = frozenset({"u8", "u16", "u32", "u64", "usize"})
SIGNED_INT_TYPES = frozenset({"i8", "i16", "i32", "i64", "isize", "bulat"})
INT_TYPES = UNSIGNED_INT_TYPES | SIGNED_INT_TYPES
FLOAT_TYPES = frozenset({"f32", "f64", "pecahan"})
NUMERIC_TYPES = INT_TYPES | FLOAT_TYPES

PRIMITIVE_ALIASES = {
    "bool": "logika",
    "boolean": "logika",
    "null": "kosong",
    "nil": "kosong",
}

BITFIELD_ELIGIBLE_TYPES = INT_TYPES | frozenset({"logika"})

FIXED_INT_BIT_WIDTHS = {
    "u8": 8, "i8": 8, "logika": 8,
    "u16": 16, "i16": 16,
    "u32": 32, "i32": 32,
    "u64": 64, "i64": 64, "bulat": 64,
}


def normalize_primitive_name(name: str) -> str:
    return PRIMITIVE_ALIASES.get(name, name)


def int_bit_width(type_name: str, ptr_bits: int = 64) -> Optional[int]:
    norm = normalize_primitive_name(type_name)
    if norm in ("usize", "isize"):
        return ptr_bits
    return FIXED_INT_BIT_WIDTHS.get(norm)


def int_bounds(type_name: str, ptr_bits: int = 64) -> Optional[Tuple[int, int]]:
    norm = normalize_primitive_name(type_name)
    bits = int_bit_width(norm, ptr_bits)
    if bits is None or norm == "logika":
        return None
    if norm in UNSIGNED_INT_TYPES:
        return (0, (1 << bits) - 1)
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def align_up(offset: int, align: int) -> int:
    if align <= 1:
        return offset
    rem = offset % align
    return offset if rem == 0 else offset + (align - rem)


def is_power_of_two(n: int) -> bool:
    return isinstance(n, int) and not isinstance(n, bool) and n >= 1 and (n & (n - 1)) == 0


# ---------------------------------------------------------------- Eksepsi IR
class LayoutError(Exception):
    """Galat saat menghitung ukuran/penjajaran tipe sistem."""


class LayoutCycleError(LayoutError):
    """Siklus tipe by-value dengan ukuran tak hingga (mis. A memuat B, B memuat A)."""


class ConstEvalError(Exception):
    """Galat saat mengevaluasi ekspresi konstan waktu kompilasi."""


# ---------------------------------------------------------------- Dataclass IR
@dataclass
class IRField:
    name: str
    type_expr: ast.TypeExpr
    offset: int
    size: int
    align: int
    bit_width: Optional[int] = None
    bit_offset: int = 0
    default_value: Any = None


@dataclass
class IRStruct:
    name: str
    fields: List[IRField]
    size: int
    align: int
    is_packed: bool = False
    explicit_align: Optional[int] = None
    is_c_layout: bool = True
    is_owned: bool = False
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IRUnion:
    name: str
    fields: List[IRField]
    size: int
    align: int
    is_packed: bool = False
    explicit_align: Optional[int] = None
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IREnumVariant:
    name: str
    tag: int
    payload_kind: str = "unit"  # "unit" | "tuple" | "struct"
    tuple_types: List[ast.TypeExpr] = field(default_factory=list)
    struct_fields: List[IRField] = field(default_factory=list)
    payload_size: int = 0
    payload_align: int = 1


@dataclass
class IREnum:
    name: str
    variants: List[IREnumVariant]
    is_tagged_union: bool = False
    tag_type: str = "i32"
    size: int = 4
    align: int = 4
    payload_offset: int = 0
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IRStatic:
    name: str
    type_expr: ast.TypeExpr
    value: Any
    is_const: bool
    section: Optional[str] = None
    explicit_align: Optional[int] = None
    is_export: bool = False
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IRExternFn:
    name: str
    abi: str
    params: List[Tuple[str, ast.TypeExpr]]
    return_type: ast.TypeExpr
    is_variadic: bool = False
    calling_conv: Optional[str] = None
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IRLocal:
    name: str
    type_expr: ast.TypeExpr
    is_const: bool
    size: int
    align: int
    is_param: bool = False


@dataclass
class IRFunction:
    name: str
    params: List[Tuple[str, ast.TypeExpr]]
    return_type: ast.TypeExpr
    locals: List[IRLocal]
    body: ast.Block
    is_entry: bool = False
    is_export: bool = False
    is_panic_handler: bool = False
    is_naked: bool = False
    is_interrupt: bool = False
    section: Optional[str] = None
    calling_conv: Optional[str] = None
    stack_bytes: int = 0
    callees: List[str] = field(default_factory=list)
    attrs: List[ast.Attribute] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class IRCompileAssert:
    condition_expr: Any
    message: str
    evaluated: bool
    line: int = 1
    col: int = 1


@dataclass
class IRModule:
    filename: str
    target_arch: str
    structs: Dict[str, IRStruct] = field(default_factory=dict)
    unions: Dict[str, IRUnion] = field(default_factory=dict)
    enums: Dict[str, IREnum] = field(default_factory=dict)
    statics: List[IRStatic] = field(default_factory=list)
    externs: List[IRExternFn] = field(default_factory=list)
    functions: List[IRFunction] = field(default_factory=list)
    asserts: List[IRCompileAssert] = field(default_factory=list)
    decl_order: List[Tuple[str, str]] = field(default_factory=list)
    expr_types: Dict[int, ast.TypeExpr] = field(default_factory=dict)
    layout_engine: Optional["LayoutEngine"] = None


# ------------------------------------------------------------ Konversi Expr->Type
_SYSTEM_PRIMITIVES = frozenset({
    "u8", "u16", "u32", "u64",
    "i8", "i16", "i32", "i64",
    "usize", "isize",
    "f32", "f64",
    "bulat", "pecahan",
    "logika", "bool", "boolean",
    "kosong", "null", "nil",
    "tak_kembali", "teks",
})


def expr_to_type_expr(node: Any) -> Optional[ast.TypeExpr]:
    """Konversi argumen ekspresi pada `ukuran(...)` / `sejajar(...)` menjadi `TypeExpr`."""
    if isinstance(node, ast.TypeExpr):
        return node
    if isinstance(node, ast.Literal) and node.value is None:
        return ast.TypePrimitive("kosong", node.line, node.col)
    if isinstance(node, ast.Var):
        name = normalize_primitive_name(node.name)
        if name in _SYSTEM_PRIMITIVES:
            return ast.TypePrimitive(name, node.line, node.col)
        return ast.TypeNamed(node.name, [], node.line, node.col)
    if isinstance(node, ast.DerefExpr):
        inner = expr_to_type_expr(node.operand)
        if inner is not None:
            return ast.TypePointer(inner, False, False, node.line, node.col)
        return None
    if isinstance(node, ast.ArrayRepeatExpr):
        elem = expr_to_type_expr(node.value)
        if elem is not None:
            return ast.TypeArray(elem, node.count, node.line, node.col)
        return None
    if isinstance(node, ast.AddrOfExpr):
        if isinstance(node.operand, ast.ListLiteral) and len(node.operand.elements) == 1:
            elem = expr_to_type_expr(node.operand.elements[0])
            if elem is not None:
                return ast.TypeSlice(elem, False, node.line, node.col)
        return None
    return None


def substitute_type_expr(t: ast.TypeExpr, mapping: Dict[str, ast.TypeExpr]) -> ast.TypeExpr:
    """Substitusi parameter tipe generik pada `TypeExpr`."""
    if not mapping or t is None:
        return t
    if isinstance(t, ast.TypeNamed):
        if not t.type_args and t.name in mapping:
            return mapping[t.name]
        if t.type_args:
            return ast.TypeNamed(
                t.name,
                [substitute_type_expr(a, mapping) for a in t.type_args],
                t.line, t.col,
            )
        return t
    if isinstance(t, ast.TypePointer):
        return ast.TypePointer(
            substitute_type_expr(t.inner, mapping),
            t.is_const, t.is_volatile, t.line, t.col,
        )
    if isinstance(t, ast.TypeArray):
        return ast.TypeArray(
            substitute_type_expr(t.elem, mapping),
            t.length, t.line, t.col,
        )
    if isinstance(t, ast.TypeSlice):
        return ast.TypeSlice(
            substitute_type_expr(t.elem, mapping),
            t.is_const, t.line, t.col,
        )
    if isinstance(t, ast.TypeOptional):
        return ast.TypeOptional(
            substitute_type_expr(t.inner, mapping),
            t.line, t.col,
        )
    if isinstance(t, ast.TypeFn):
        return ast.TypeFn(
            [substitute_type_expr(p, mapping) for p in t.param_types],
            substitute_type_expr(t.return_type, mapping) if t.return_type else None,
            t.line, t.col,
        )
    return t


# ------------------------------------------------------------ Atribut helper
def _extract_layout_attrs(
    attrs: List[ast.Attribute],
    layout_engine: "LayoutEngine",
) -> Tuple[bool, Optional[int], bool, bool]:
    """Ekstrak (is_packed, explicit_align, is_c_layout, is_owned) dari daftar atribut."""
    is_packed = False
    explicit_align: Optional[int] = None
    is_c_layout = True
    is_owned = False
    for attr in attrs:
        if attr.name == "padat":
            is_packed = True
        elif attr.name == "milik":
            is_owned = True
        elif attr.name == "tataletak":
            is_c_layout = True
        elif attr.name == "sejajar" and len(attr.args) == 1:
            try:
                val = eval_const_expr(attr.args[0], layout_engine, layout_engine.const_env)
                if isinstance(val, int) and not isinstance(val, bool) and is_power_of_two(val):
                    explicit_align = val if explicit_align is None else max(explicit_align, val)
            except ConstEvalError:
                pass
    return is_packed, explicit_align, is_c_layout, is_owned


# ------------------------------------------------------------ Mesin Layout ABI
class LayoutEngine:
    """Mesin penghitung ukuran, penjajaran, dan offset bidang eksak ABI C / x86-64."""

    def __init__(
        self,
        target_arch: str = "x86_64",
        const_env: Optional[Dict[str, Any]] = None,
    ):
        self.target_arch = target_arch
        self.ptr_size = 4 if target_arch in ARCH_32BIT else 8
        self.ptr_align = self.ptr_size
        self.ptr_bits = self.ptr_size * 8
        self.const_env: Dict[str, Any] = dict(const_env) if const_env else {}
        self.const_types: Dict[str, str] = {}

        self._struct_decls: Dict[str, ast.StructDecl] = {}
        self._union_decls: Dict[str, ast.UnionDecl] = {}
        self._enum_decls: Dict[str, ast.EnumDecl] = {}

        self._struct_cache: Dict[str, IRStruct] = {}
        self._union_cache: Dict[str, IRUnion] = {}
        self._enum_cache: Dict[str, IREnum] = {}

    def set_const(self, name: str, value: Any) -> None:
        self.const_env[name] = value

    def set_const_type(self, name: str, type_name: str) -> None:
        self.const_types[name] = normalize_primitive_name(type_name)

    def register_struct(self, decl: ast.StructDecl) -> None:
        self._struct_decls[decl.name] = decl
        self._struct_cache.pop(decl.name, None)

    def register_union(self, decl: ast.UnionDecl) -> None:
        self._union_decls[decl.name] = decl
        self._union_cache.pop(decl.name, None)

    def register_enum(self, decl: ast.EnumDecl) -> None:
        self._enum_decls[decl.name] = decl
        self._enum_cache.pop(decl.name, None)

    def clear_cache(self) -> None:
        self._struct_cache.clear()
        self._union_cache.clear()
        self._enum_cache.clear()

    def _primitive_size_align(self, name: str) -> Tuple[int, int]:
        norm = normalize_primitive_name(name)
        if norm in ("u8", "i8", "logika"):
            return (1, 1)
        if norm in ("u16", "i16"):
            return (2, 2)
        if norm in ("u32", "i32", "f32"):
            return (4, 4)
        if norm in ("u64", "i64", "bulat", "f64", "pecahan"):
            return (8, 8)
        if norm in ("usize", "isize"):
            return (self.ptr_size, self.ptr_align)
        if norm in ("kosong", "tak_kembali"):
            return (0, 1)
        if norm == "teks":
            return (2 * self.ptr_size, self.ptr_align)
        raise LayoutError(f"Tipe primitif tidak memiliki tata letak sistem: '{name}'")

    def size_align(
        self,
        type_expr: ast.TypeExpr,
        _visiting: Optional[Set[str]] = None,
    ) -> Tuple[int, int]:
        if _visiting is None:
            _visiting = set()

        if isinstance(type_expr, ast.TypePrimitive):
            return self._primitive_size_align(type_expr.name)

        if isinstance(type_expr, (ast.TypePointer, ast.TypeFn)):
            return (self.ptr_size, self.ptr_align)

        if isinstance(type_expr, ast.TypeSlice):
            return (2 * self.ptr_size, self.ptr_align)

        if isinstance(type_expr, ast.TypeArray):
            elem_size, elem_align = self.size_align(type_expr.elem, _visiting)
            try:
                length = eval_const_expr(type_expr.length, self, self.const_env)
            except ConstEvalError as exc:
                raise LayoutError(f"Panjang array bukan ekspresi konstan: {exc}") from exc
            if not isinstance(length, int) or isinstance(length, bool) or length <= 0:
                raise LayoutError(f"Ukuran array tetap harus lebih besar dari 0, mendapat {length!r}")
            return (length * elem_size, elem_align)

        if isinstance(type_expr, ast.TypeOptional):
            return self._optional_size_align(type_expr.inner, _visiting)

        if isinstance(type_expr, ast.TypeNamed):
            name = type_expr.name
            if name == "Opsi" and len(type_expr.type_args) == 1:
                return self._optional_size_align(type_expr.type_args[0], _visiting)
            if name == "Hasil" and len(type_expr.type_args) == 2:
                return self._result_size_align(
                    type_expr.type_args[0], type_expr.type_args[1], _visiting
                )
            if name in self._struct_decls:
                if type_expr.type_args:
                    st = self._compute_generic_struct(self._struct_decls[name], type_expr.type_args, _visiting)
                    return (st.size, st.align)
                st = self.get_struct_layout(name, _visiting)
                return (st.size, st.align)
            if name in self._union_decls:
                un = self.get_union_layout(name, _visiting)
                return (un.size, un.align)
            if name in self._enum_decls:
                if type_expr.type_args:
                    en = self._compute_generic_enum(self._enum_decls[name], type_expr.type_args, _visiting)
                    return (en.size, en.align)
                en = self.get_enum_layout(name, _visiting)
                return (en.size, en.align)
            raise LayoutError(f"Tipe tidak dikenal saat menghitung tata letak: '{name}'")

        raise LayoutError(f"Node tipe tidak didukung untuk tata letak: {type_expr!r}")

    def _optional_size_align(
        self, inner: ast.TypeExpr, _visiting: Set[str]
    ) -> Tuple[int, int]:
        # Cocok dengan C++: struct MhdOpsi<T> { T nilai; bool ada; };
        t_size, t_align = self.size_align(inner, _visiting)
        if t_size == 0:
            return (1, 1)
        eff_align = max(1, t_align)
        return (align_up(t_size + 1, eff_align), eff_align)

    def _result_size_align(
        self, ok_t: ast.TypeExpr, err_t: ast.TypeExpr, _visiting: Set[str]
    ) -> Tuple[int, int]:
        # Cocok dengan C++: struct MhdHasil<T, E> { bool ok; union { T nilai; E galat; }; };
        t_size, t_align = self.size_align(ok_t, _visiting)
        e_size, e_align = self.size_align(err_t, _visiting)
        union_align = max(1, t_align, e_align)
        raw_union_size = max(t_size, e_size)
        if raw_union_size == 0:
            return (1, 1)
        union_size = align_up(raw_union_size, union_align)
        union_offset = align_up(1, union_align)
        total_size = align_up(union_offset + union_size, union_align)
        return (total_size, union_align)

    def _layout_fields_struct(
        self,
        fields: List[ast.StructField],
        is_packed: bool,
        explicit_align: Optional[int],
        _visiting: Set[str],
    ) -> Tuple[List[IRField], int, int]:
        """Hitung offset/ukuran/penjajaran daftar bidang struktur sesuai GCC gcc_struct (-mno-ms-bitfields)."""
        ir_fields: List[IRField] = []
        cur_bit = 0
        max_align = 1

        for f in fields:
            f_size, f_align = self.size_align(f.type_expr, _visiting)
            eff_align = 1 if is_packed else max(1, f_align)

            if f.bit_width is not None:
                try:
                    bw = eval_const_expr(f.bit_width, self, self.const_env)
                except ConstEvalError as exc:
                    raise LayoutError(
                        f"Lebar bitfield '{f.name}' bukan ekspresi konstan: {exc}"
                    ) from exc
                if not isinstance(bw, int) or isinstance(bw, bool) or bw < 0:
                    raise LayoutError(f"Lebar bitfield '{f.name}' tidak valid: {bw!r}")

                if bw == 0:
                    if is_packed:
                        cur_bit = align_up(cur_bit, 8)
                    else:
                        cur_bit = align_up(cur_bit, max(8, eff_align * 8))
                    ir_fields.append(IRField(
                        name=f.name,
                        type_expr=f.type_expr,
                        offset=cur_bit // 8,
                        size=f_size,
                        align=eff_align,
                        bit_width=0,
                        bit_offset=0,
                        default_value=f.default_value,
                    ))
                    continue

                if is_packed:
                    # @padat: bitfield dikemas rapat bit demi bit tanpa padding alignment
                    bit_pos = cur_bit
                    cur_bit += bw
                    field_offset = bit_pos // 8
                    field_bit_offset = bit_pos % 8
                else:
                    # System V / gcc_struct: berbagi bit selama tidak melintasi batas unit alignment tipe bidang
                    align_bits = max(8, eff_align * 8)
                    if (cur_bit // align_bits) != ((cur_bit + bw - 1) // align_bits):
                        cur_bit = align_up(cur_bit, align_bits)
                    bit_pos = cur_bit
                    cur_bit += bw
                    max_align = max(max_align, eff_align)
                    unit_start_bit = (bit_pos // align_bits) * align_bits
                    field_offset = unit_start_bit // 8
                    field_bit_offset = bit_pos - unit_start_bit

                ir_fields.append(IRField(
                    name=f.name,
                    type_expr=f.type_expr,
                    offset=field_offset,
                    size=f_size,
                    align=eff_align,
                    bit_width=bw,
                    bit_offset=field_bit_offset,
                    default_value=f.default_value,
                ))
            else:
                byte_off = align_up((cur_bit + 7) // 8, eff_align)
                field_offset = byte_off
                cur_bit = (byte_off + f_size) * 8
                max_align = max(max_align, eff_align)
                ir_fields.append(IRField(
                    name=f.name,
                    type_expr=f.type_expr,
                    offset=field_offset,
                    size=f_size,
                    align=eff_align,
                    bit_width=None,
                    bit_offset=0,
                    default_value=f.default_value,
                ))

        struct_align = 1 if is_packed else max_align
        if explicit_align is not None:
            struct_align = max(struct_align, explicit_align)

        raw_size = ((cur_bit + 7) // 8) if fields else 1
        total_size = align_up(raw_size, struct_align)
        return ir_fields, total_size, struct_align

    def get_struct_layout(
        self, name: str, _visiting: Optional[Set[str]] = None
    ) -> IRStruct:
        if name in self._struct_cache:
            return self._struct_cache[name]
        if name not in self._struct_decls:
            raise LayoutError(f"Struktur tidak ditemukan: '{name}'")
        if _visiting is None:
            _visiting = set()
        if name in _visiting:
            raise LayoutCycleError(
                f"Siklus definisi tipe by-value terdeteksi pada struktur '{name}'"
            )
        decl = self._struct_decls[name]
        is_packed, explicit_align, is_c_layout, is_owned = _extract_layout_attrs(
            decl.attrs, self
        )
        _visiting.add(name)
        try:
            ir_fields, total_size, struct_align = self._layout_fields_struct(
                decl.fields, is_packed, explicit_align, _visiting
            )
        finally:
            _visiting.discard(name)

        result = IRStruct(
            name=decl.name,
            fields=ir_fields,
            size=total_size,
            align=struct_align,
            is_packed=is_packed,
            explicit_align=explicit_align,
            is_c_layout=is_c_layout,
            is_owned=is_owned,
            attrs=list(decl.attrs),
            line=decl.line,
            col=decl.col,
        )
        self._struct_cache[name] = result
        return result

    def _compute_generic_struct(
        self,
        decl: ast.StructDecl,
        type_args: List[ast.TypeExpr],
        _visiting: Set[str],
    ) -> IRStruct:
        mapping = dict(zip(decl.type_params, type_args))
        inst_fields = [
            ast.StructField(
                name=f.name,
                type_expr=substitute_type_expr(f.type_expr, mapping),
                bit_width=f.bit_width,
                default_value=f.default_value,
                line=f.line,
                col=f.col,
            )
            for f in decl.fields
        ]
        is_packed, explicit_align, is_c_layout, is_owned = _extract_layout_attrs(
            decl.attrs, self
        )
        key = f"{decl.name}<{','.join(ast.type_expr_to_str(a) for a in type_args)}>"
        if key in _visiting:
            raise LayoutCycleError(f"Siklus definisi tipe generik '{key}'")
        _visiting.add(key)
        try:
            ir_fields, total_size, struct_align = self._layout_fields_struct(
                inst_fields, is_packed, explicit_align, _visiting
            )
        finally:
            _visiting.discard(key)
        return IRStruct(
            name=key,
            fields=ir_fields,
            size=total_size,
            align=struct_align,
            is_packed=is_packed,
            explicit_align=explicit_align,
            is_c_layout=is_c_layout,
            is_owned=is_owned,
            attrs=list(decl.attrs),
            line=decl.line,
            col=decl.col,
        )

    def get_union_layout(
        self, name: str, _visiting: Optional[Set[str]] = None
    ) -> IRUnion:
        if name in self._union_cache:
            return self._union_cache[name]
        if name not in self._union_decls:
            raise LayoutError(f"Gabungan (union) tidak ditemukan: '{name}'")
        if _visiting is None:
            _visiting = set()
        if name in _visiting:
            raise LayoutCycleError(
                f"Siklus definisi tipe by-value terdeteksi pada gabungan '{name}'"
            )
        decl = self._union_decls[name]
        is_packed, explicit_align, _is_c, _is_own = _extract_layout_attrs(
            decl.attrs, self
        )
        _visiting.add(name)
        ir_fields: List[IRField] = []
        max_size = 0
        max_align = 1
        try:
            for f in decl.fields:
                f_size, f_align = self.size_align(f.type_expr, _visiting)
                eff_align = 1 if is_packed else max(1, f_align)
                max_size = max(max_size, f_size)
                max_align = max(max_align, eff_align)
                ir_fields.append(IRField(
                    name=f.name,
                    type_expr=f.type_expr,
                    offset=0,
                    size=f_size,
                    align=eff_align,
                    bit_width=None,
                    bit_offset=0,
                    default_value=f.default_value,
                ))
        finally:
            _visiting.discard(name)

        union_align = 1 if is_packed else max_align
        if explicit_align is not None:
            union_align = max(union_align, explicit_align)
        raw_size = max_size if decl.fields else 1
        total_size = align_up(raw_size, union_align)

        result = IRUnion(
            name=decl.name,
            fields=ir_fields,
            size=total_size,
            align=union_align,
            is_packed=is_packed,
            explicit_align=explicit_align,
            attrs=list(decl.attrs),
            line=decl.line,
            col=decl.col,
        )
        self._union_cache[name] = result
        return result

    def _compute_enum_decl(
        self,
        decl: ast.EnumDecl,
        mapping: Dict[str, ast.TypeExpr],
        cache_key: str,
        _visiting: Set[str],
    ) -> IREnum:
        if cache_key in _visiting:
            raise LayoutCycleError(
                f"Siklus definisi tipe by-value terdeteksi pada enum '{cache_key}'"
            )
        _is_packed, explicit_align, _is_c, _is_own = _extract_layout_attrs(
            decl.attrs, self
        )
        _visiting.add(cache_key)
        try:
            is_tagged_union = any(
                bool(v.tuple_types or v.struct_fields) for v in decl.variants
            )
            ir_variants: List[IREnumVariant] = []
            next_tag = 0
            max_payload_size = 0
            max_payload_align = 1

            for v in decl.variants:
                if v.discriminant is not None:
                    try:
                        tag_val = eval_const_expr(v.discriminant, self, self.const_env)
                    except ConstEvalError as exc:
                        raise LayoutError(
                            f"Diskriminan varian '{decl.name}::{v.name}' bukan konstan: {exc}"
                        ) from exc
                    if not isinstance(tag_val, int) or isinstance(tag_val, bool):
                        raise LayoutError(
                            f"Diskriminan varian '{decl.name}::{v.name}' harus bilangan bulat"
                        )
                    tag = tag_val
                else:
                    tag = next_tag
                next_tag = tag + 1

                if v.tuple_types:
                    sub_types = [substitute_type_expr(t, mapping) for t in v.tuple_types]
                    synth_fields = [
                        ast.StructField(f"_{i}", t, None, None, v.line, v.col)
                        for i, t in enumerate(sub_types)
                    ]
                    t_fields, p_size, p_align = self._layout_fields_struct(
                        synth_fields, False, None, _visiting
                    )
                    ir_variants.append(IREnumVariant(
                        name=v.name,
                        tag=tag,
                        payload_kind="tuple",
                        tuple_types=sub_types,
                        struct_fields=t_fields,
                        payload_size=p_size,
                        payload_align=p_align,
                    ))
                    max_payload_size = max(max_payload_size, p_size)
                    max_payload_align = max(max_payload_align, p_align)
                elif v.struct_fields:
                    sub_fields = [
                        ast.StructField(
                            f.name,
                            substitute_type_expr(f.type_expr, mapping),
                            f.bit_width,
                            f.default_value,
                            f.line,
                            f.col,
                        )
                        for f in v.struct_fields
                    ]
                    s_fields, p_size, p_align = self._layout_fields_struct(
                        sub_fields, False, None, _visiting
                    )
                    ir_variants.append(IREnumVariant(
                        name=v.name,
                        tag=tag,
                        payload_kind="struct",
                        tuple_types=[],
                        struct_fields=s_fields,
                        payload_size=p_size,
                        payload_align=p_align,
                    ))
                    max_payload_size = max(max_payload_size, p_size)
                    max_payload_align = max(max_payload_align, p_align)
                else:
                    ir_variants.append(IREnumVariant(
                        name=v.name,
                        tag=tag,
                        payload_kind="unit",
                        payload_size=0,
                        payload_align=1,
                    ))

            tag_size, tag_align = (4, 4)
            if not is_tagged_union:
                enum_align = tag_align
                if explicit_align is not None:
                    enum_align = max(enum_align, explicit_align)
                total_size = align_up(tag_size, enum_align)
                payload_offset = 0
            else:
                enum_align = max(tag_align, max_payload_align)
                if explicit_align is not None:
                    enum_align = max(enum_align, explicit_align)
                payload_offset = align_up(tag_size, max_payload_align)
                total_size = align_up(payload_offset + max_payload_size, enum_align)

            return IREnum(
                name=cache_key,
                variants=ir_variants,
                is_tagged_union=is_tagged_union,
                tag_type="i32",
                size=total_size,
                align=enum_align,
                payload_offset=payload_offset,
                attrs=list(decl.attrs),
                line=decl.line,
                col=decl.col,
            )
        finally:
            _visiting.discard(cache_key)

    def get_enum_layout(
        self, name: str, _visiting: Optional[Set[str]] = None
    ) -> IREnum:
        if name in self._enum_cache:
            return self._enum_cache[name]
        if name not in self._enum_decls:
            raise LayoutError(f"Enum tidak ditemukan: '{name}'")
        if _visiting is None:
            _visiting = set()
        result = self._compute_enum_decl(self._enum_decls[name], {}, name, _visiting)
        self._enum_cache[name] = result
        return result

    def _compute_generic_enum(
        self,
        decl: ast.EnumDecl,
        type_args: List[ast.TypeExpr],
        _visiting: Set[str],
    ) -> IREnum:
        mapping = dict(zip(decl.type_params, type_args))
        key = f"{decl.name}<{','.join(ast.type_expr_to_str(a) for a in type_args)}>"
        return self._compute_enum_decl(decl, mapping, key, _visiting)

    def field_offset(self, struct_name: str, field_name: str) -> int:
        if struct_name in self._struct_decls:
            st = self.get_struct_layout(struct_name)
            for f in st.fields:
                if f.name == field_name:
                    if f.bit_width is not None:
                        raise LayoutError(
                            f"Tidak dapat mengambil geser() byte pada bidang bitfield '{struct_name}.{field_name}'"
                        )
                    return f.offset
            raise LayoutError(f"Bidang '{field_name}' tidak ditemukan pada struktur '{struct_name}'")
        if struct_name in self._union_decls:
            un = self.get_union_layout(struct_name)
            for f in un.fields:
                if f.name == field_name:
                    return 0
            raise LayoutError(f"Bidang '{field_name}' tidak ditemukan pada gabungan '{struct_name}'")
        raise LayoutError(f"Struktur/gabungan '{struct_name}' tidak ditemukan untuk geser()")


def compute_struct_layout(
    decl: ast.StructDecl,
    layout_engine: Optional[LayoutEngine] = None,
    target_arch: str = "x86_64",
) -> IRStruct:
    """Hitung tata letak ABI eksak untuk satu `StructDecl`."""
    eng = layout_engine if layout_engine is not None else LayoutEngine(target_arch=target_arch)
    if decl.name not in eng._struct_decls:
        eng.register_struct(decl)
    return eng.get_struct_layout(decl.name)


# ---------------------------------------------------- Evaluator Ekspresi Konstan
def _wrap_int(n: int, type_name: Optional[str] = None, ptr_bits: int = 64) -> int:
    tname = normalize_primitive_name(type_name) if type_name else "i64"
    bits = int_bit_width(tname, ptr_bits) or 64
    mask = (1 << bits) - 1
    v = n & mask
    if tname in SIGNED_INT_TYPES:
        sign_bit = 1 << (bits - 1)
        return v - (1 << bits) if v >= sign_bit else v
    return v


def _wrap_i64(n: int) -> int:
    return _wrap_int(n, "i64", 64)


def infer_const_int_type(
    expr: Any, layout_engine: Optional[LayoutEngine] = None
) -> Optional[str]:
    """Tentukan nama tipe integer eksplisit pada ekspresi konstan (atau None bila literal tanpa akhiran)."""
    if isinstance(expr, ast.Literal):
        if expr.suffix:
            norm = normalize_primitive_name(expr.suffix)
            if norm in INT_TYPES:
                return norm
        return None
    if isinstance(expr, ast.Var):
        if layout_engine is not None and expr.name in layout_engine.const_types:
            ct = layout_engine.const_types[expr.name]
            if ct in INT_TYPES:
                return ct
        return None
    if isinstance(expr, ast.CastExpr):
        if isinstance(expr.target_type, ast.TypePrimitive):
            norm = normalize_primitive_name(expr.target_type.name)
            if norm in INT_TYPES:
                return norm
        return None
    if isinstance(expr, ast.Unary):
        if expr.op in ("~", "-", "+"):
            return infer_const_int_type(expr.operand, layout_engine)
        return None
    if isinstance(expr, ast.Binary):
        if expr.op in ("<<", ">>"):
            return infer_const_int_type(expr.left, layout_engine)
        if expr.op in ("+", "-", "*", "/", "%", "+%", "-%", "*%", "&", "|", "^"):
            lt = infer_const_int_type(expr.left, layout_engine)
            if lt is not None:
                return lt
            return infer_const_int_type(expr.right, layout_engine)
        return None
    if isinstance(expr, ast.Ternary):
        t1 = infer_const_int_type(expr.then_expr, layout_engine)
        return t1 if t1 is not None else infer_const_int_type(expr.else_expr, layout_engine)
    if isinstance(expr, ast.Call) and isinstance(expr.callee, ast.Var):
        if expr.callee.name in ("ukuran", "sejajar", "geser"):
            return "usize"
    return None


def _trunc_div(a: int, b: int) -> int:
    if b == 0:
        raise ConstEvalError("Pembagian dengan nol pada ekspresi konstan")
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


def _cast_const_value(val: Any, target: ast.TypeExpr, ptr_bits: int) -> Any:
    if isinstance(target, ast.TypePrimitive):
        name = normalize_primitive_name(target.name)
        if name == "logika":
            return bool(val)
        if name in INT_TYPES:
            iv = int(val)
            bits = int_bit_width(name, ptr_bits) or 64
            mask = (1 << bits) - 1
            masked = iv & mask
            if name in SIGNED_INT_TYPES:
                sign_bit = 1 << (bits - 1)
                return masked - (1 << bits) if masked >= sign_bit else masked
            return masked
        if name in FLOAT_TYPES:
            return float(val)
    raise ConstEvalError(f"Konversi konstan ke '{ast.type_expr_to_str(target)}' tidak didukung")


def eval_const_expr(
    expr: Any,
    layout_engine: Optional[LayoutEngine] = None,
    const_env: Optional[Dict[str, Any]] = None,
) -> Any:
    """Evaluasi ekspresi konstan waktu kompilasi (integer, logika, string, ukuran/sejajar/geser, enum)."""
    if isinstance(expr, (bool, int, float, str)):
        return expr
    if expr is None:
        raise ConstEvalError("Ekspresi konstan kosong")

    env = const_env if const_env is not None else (
        layout_engine.const_env if layout_engine is not None else {}
    )
    ptr_bits = layout_engine.ptr_bits if layout_engine is not None else 64

    if isinstance(expr, ast.Literal):
        if expr.value is None:
            raise ConstEvalError("Literal 'kosong' bukan nilai konstan numerik")
        return expr.value

    if isinstance(expr, ast.Var):
        if expr.name in env:
            return env[expr.name]
        raise ConstEvalError(f"Konstanta '{expr.name}' tidak dikenal pada waktu kompilasi")

    if isinstance(expr, ast.EnumVariantExpr):
        if expr.args or expr.named_args:
            raise ConstEvalError(
                f"Varian '{expr.enum_name}::{expr.variant}' dengan muatan bukan konstanta skalar"
            )
        if layout_engine is not None and expr.enum_name in layout_engine._enum_decls:
            en = layout_engine.get_enum_layout(expr.enum_name)
            for v in en.variants:
                if v.name == expr.variant:
                    return v.tag
            raise ConstEvalError(
                f"Varian '{expr.variant}' tidak ditemukan pada enum '{expr.enum_name}'"
            )
        raise ConstEvalError(f"Enum '{expr.enum_name}' tidak dikenal pada waktu kompilasi")

    if isinstance(expr, ast.Unary):
        val = eval_const_expr(expr.operand, layout_engine, env)
        if expr.op == "-":
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ConstEvalError("Operator unary '-' membutuhkan angka")
            return -val
        if expr.op == "+":
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ConstEvalError("Operator unary '+' membutuhkan angka")
            return +val
        if expr.op == "~":
            if isinstance(val, bool) or not isinstance(val, int):
                raise ConstEvalError("Operator unary '~' membutuhkan bilangan bulat")
            tname = infer_const_int_type(expr.operand, layout_engine)
            if tname is not None:
                return _wrap_int(~val, tname, ptr_bits)
            return ~val
        if expr.op == "!":
            return not bool(val)
        raise ConstEvalError(f"Operator unary tidak didukung pada ekspresi konstan: '{expr.op}'")

    if isinstance(expr, ast.Binary):
        op = expr.op
        if op == "&&":
            lv = eval_const_expr(expr.left, layout_engine, env)
            return bool(lv) and bool(eval_const_expr(expr.right, layout_engine, env))
        if op == "||":
            lv = eval_const_expr(expr.left, layout_engine, env)
            return bool(lv) or bool(eval_const_expr(expr.right, layout_engine, env))

        lv = eval_const_expr(expr.left, layout_engine, env)
        rv = eval_const_expr(expr.right, layout_engine, env)

        try:
            if op == "==":
                return lv == rv
            if op == "!=":
                return lv != rv
            if op in ("<", "<=", ">", ">="):
                if type(lv) is bool or type(rv) is bool:
                    raise ConstEvalError(f"Operator perbandingan '{op}' membutuhkan angka")
                if op == "<":
                    return lv < rv
                if op == "<=":
                    return lv <= rv
                if op == ">":
                    return lv > rv
                return lv >= rv

            if isinstance(lv, bool) or isinstance(rv, bool):
                raise ConstEvalError(f"Operator '{op}' tidak berlaku pada tipe logika")
            if op == "+":
                return lv + rv
            if op == "-":
                return lv - rv
            if op == "*":
                return lv * rv
            if op == "/":
                if isinstance(lv, int) and isinstance(rv, int):
                    return _trunc_div(lv, rv)
                if rv == 0:
                    raise ConstEvalError("Pembagian dengan nol pada ekspresi konstan")
                return lv / rv
            if op == "%":
                if isinstance(lv, int) and isinstance(rv, int):
                    q = _trunc_div(lv, rv)
                    return lv - q * rv
                raise ConstEvalError("Operator '%' membutuhkan bilangan bulat")
            if op == "+%":
                if not (isinstance(lv, int) and isinstance(rv, int)):
                    raise ConstEvalError("Operator '+%' membutuhkan bilangan bulat")
                tname = infer_const_int_type(expr, layout_engine) or "i64"
                return _wrap_int(lv + rv, tname, ptr_bits)
            if op == "-%":
                if not (isinstance(lv, int) and isinstance(rv, int)):
                    raise ConstEvalError("Operator '-%' membutuhkan bilangan bulat")
                tname = infer_const_int_type(expr, layout_engine) or "i64"
                return _wrap_int(lv - rv, tname, ptr_bits)
            if op == "*%":
                if not (isinstance(lv, int) and isinstance(rv, int)):
                    raise ConstEvalError("Operator '*%' membutuhkan bilangan bulat")
                tname = infer_const_int_type(expr, layout_engine) or "i64"
                return _wrap_int(lv * rv, tname, ptr_bits)
            if op in ("&", "|", "^", "<<", ">>"):
                if not (isinstance(lv, int) and isinstance(rv, int)):
                    raise ConstEvalError(f"Operator bit '{op}' membutuhkan bilangan bulat")
                if op == "&":
                    return lv & rv
                if op == "|":
                    return lv | rv
                if op == "^":
                    return lv ^ rv
                if rv < 0:
                    raise ConstEvalError("Jumlah geser bit tidak boleh negatif")
                if rv >= 128:
                    raise ConstEvalError(f"Jumlah geser bit terlalu besar ({rv}); maksimum 127")
                if op == "<<":
                    return lv << rv
                return lv >> rv
        except TypeError as exc:
            raise ConstEvalError(
                f"Operasi konstan '{op}' tidak valid antara '{type(lv).__name__}' dan '{type(rv).__name__}'"
            ) from exc
        raise ConstEvalError(f"Operator biner '{op}' tidak didukung pada ekspresi konstan")

    if isinstance(expr, ast.Ternary):
        cond = eval_const_expr(expr.condition, layout_engine, env)
        branch = expr.then_expr if bool(cond) else expr.else_expr
        return eval_const_expr(branch, layout_engine, env)

    if isinstance(expr, ast.CastExpr):
        val = eval_const_expr(expr.expr, layout_engine, env)
        return _cast_const_value(val, expr.target_type, ptr_bits)

    if isinstance(expr, ast.Call) and isinstance(expr.callee, ast.Var):
        fname = expr.callee.name
        if fname in ("ukuran", "sejajar"):
            if layout_engine is None:
                raise ConstEvalError(f"Mesin tata letak tidak tersedia untuk '{fname}()'")
            if len(expr.args) != 1:
                raise ConstEvalError(f"'{fname}()' membutuhkan tepat 1 argumen tipe")
            te = expr_to_type_expr(expr.args[0])
            if te is None:
                raise ConstEvalError(f"Argumen '{fname}()' bukan tipe sistem yang valid")
            try:
                sz, al = layout_engine.size_align(te)
            except LayoutError as exc:
                raise ConstEvalError(str(exc)) from exc
            return sz if fname == "ukuran" else al

        if fname == "geser":
            if layout_engine is None:
                raise ConstEvalError("Mesin tata letak tidak tersedia untuk 'geser()'")
            if len(expr.args) != 2:
                raise ConstEvalError("'geser(Struktur, bidang)' membutuhkan tepat 2 argumen")
            if not isinstance(expr.args[0], ast.Var) or not isinstance(expr.args[1], ast.Var):
                raise ConstEvalError("Argumen 'geser(Struktur, bidang)' harus nama struktur dan nama bidang")
            try:
                return layout_engine.field_offset(expr.args[0].name, expr.args[1].name)
            except LayoutError as exc:
                raise ConstEvalError(str(exc)) from exc

    raise ConstEvalError(f"Ekspresi '{type(expr).__name__}' tidak dapat dievaluasi saat kompilasi")


# ------------------------------------------------------------ Penurunan ke IR
def _compute_stack_bytes(locals_list: List[IRLocal], is_naked: bool = False) -> int:
    """Hitung estimasi bingkai stack lokal per fungsi (penjajaran ABI 16-byte)."""
    offset = 0
    for loc in locals_list:
        if loc.is_param:
            continue
        offset = align_up(offset, max(1, loc.align))
        offset += loc.size
    if offset == 0:
        return 0
    if is_naked:
        return offset
    return align_up(offset, 16)


def _attr_str_arg(attrs: List[ast.Attribute], name: str) -> Optional[str]:
    for attr in attrs:
        if attr.name == name and len(attr.args) == 1 and isinstance(attr.args[0], ast.Literal):
            if isinstance(attr.args[0].value, str):
                return attr.args[0].value
    return None


def _attr_align_arg(
    attrs: List[ast.Attribute], layout_engine: LayoutEngine
) -> Optional[int]:
    result: Optional[int] = None
    for attr in attrs:
        if attr.name == "sejajar" and len(attr.args) == 1:
            try:
                val = eval_const_expr(attr.args[0], layout_engine, layout_engine.const_env)
                if isinstance(val, int) and not isinstance(val, bool) and is_power_of_two(val):
                    result = val if result is None else max(result, val)
            except ConstEvalError:
                pass
    return result


def lower_to_ir(
    program: ast.Program,
    type_info: dict,
    target_arch: str = "x86_64",
) -> IRModule:
    """Turunkan AST yang telah lulus pemeriksaan statis menjadi `IRModule`."""
    filename = type_info.get("filename", "<input>")
    layout_engine: LayoutEngine = type_info.get("layout_engine") or LayoutEngine(target_arch=target_arch)
    active_stmts = type_info.get("active_stmts")
    if active_stmts is None:
        active_stmts = program.statements

    expr_types: Dict[int, ast.TypeExpr] = dict(type_info.get("expr_types", {}))
    fn_locals_map: Dict[str, List[IRLocal]] = type_info.get("fn_locals", {})
    fn_callees_map: Dict[str, List[str]] = type_info.get("fn_callees", {})
    asserts_list: List[IRCompileAssert] = list(type_info.get("asserts", []))
    static_types: Dict[str, ast.TypeExpr] = type_info.get("static_types", {})
    active_externs: Dict[int, List[ast.ExternFnSig]] = type_info.get("active_externs", {})

    ir_mod = IRModule(
        filename=filename,
        target_arch=target_arch,
        expr_types=expr_types,
        layout_engine=layout_engine,
    )

    for stmt in active_stmts:
        if isinstance(stmt, ast.StructDecl):
            if stmt.type_params:
                continue
            ir_st = layout_engine.get_struct_layout(stmt.name)
            ir_mod.structs[stmt.name] = ir_st
            ir_mod.decl_order.append(("struktur", stmt.name))

        elif isinstance(stmt, ast.UnionDecl):
            ir_un = layout_engine.get_union_layout(stmt.name)
            ir_mod.unions[stmt.name] = ir_un
            ir_mod.decl_order.append(("gabungan", stmt.name))

        elif isinstance(stmt, ast.EnumDecl):
            if stmt.type_params:
                continue
            ir_en = layout_engine.get_enum_layout(stmt.name)
            ir_mod.enums[stmt.name] = ir_en
            ir_mod.decl_order.append(("enum", stmt.name))

        elif isinstance(stmt, ast.StaticDecl):
            t_expr = static_types.get(stmt.name) or stmt.type_expr
            section = _attr_str_arg(stmt.attrs, "bagian")
            exp_align = _attr_align_arg(stmt.attrs, layout_engine)
            is_export = any(a.name == "ekspor" for a in stmt.attrs)
            ir_mod.statics.append(IRStatic(
                name=stmt.name,
                type_expr=t_expr,
                value=stmt.value,
                is_const=stmt.is_const,
                section=section,
                explicit_align=exp_align,
                is_export=is_export,
                attrs=list(stmt.attrs),
                line=stmt.line,
                col=stmt.col,
            ))
            ir_mod.decl_order.append(("statis", stmt.name))

        elif isinstance(stmt, ast.ExternDecl):
            blk_conv = _attr_str_arg(stmt.attrs, "konvensi")
            sigs = active_externs.get(id(stmt), stmt.decls)
            for sig in sigs:
                params = [(pname, sig.param_types[pname]) for pname, _def in sig.params]
                ret = sig.return_type if sig.return_type is not None else ast.TypePrimitive("kosong", sig.line, sig.col)
                conv = _attr_str_arg(sig.attrs, "konvensi") or blk_conv
                ir_mod.externs.append(IRExternFn(
                    name=sig.name,
                    abi=stmt.abi,
                    params=params,
                    return_type=ret,
                    is_variadic=sig.is_variadic,
                    calling_conv=conv,
                    attrs=list(sig.attrs),
                    line=sig.line,
                    col=sig.col,
                ))
                ir_mod.decl_order.append(("eksternal", sig.name))

        elif isinstance(stmt, ast.FnDecl):
            if stmt.type_params:
                continue
            params = [(pname, stmt.param_type_exprs[pname]) for pname, _def in stmt.params]
            ret = stmt.return_type_expr if stmt.return_type_expr is not None else ast.TypePrimitive("kosong", stmt.line, stmt.col)
            attr_names = {a.name for a in stmt.attrs}
            is_entry = "masuk" in attr_names
            is_export = stmt.is_export or ("ekspor" in attr_names)
            is_panic = "panik" in attr_names
            is_naked = "tanpa_prolog" in attr_names
            is_interrupt = "interupsi" in attr_names
            section = _attr_str_arg(stmt.attrs, "bagian")
            calling_conv = _attr_str_arg(stmt.attrs, "konvensi")

            locals_list = list(fn_locals_map.get(stmt.name, []))
            callees = sorted(set(fn_callees_map.get(stmt.name, [])))
            stack_bytes = _compute_stack_bytes(locals_list, is_naked=is_naked)

            ir_mod.functions.append(IRFunction(
                name=stmt.name,
                params=params,
                return_type=ret,
                locals=locals_list,
                body=stmt.body,
                is_entry=is_entry,
                is_export=is_export,
                is_panic_handler=is_panic,
                is_naked=is_naked,
                is_interrupt=is_interrupt,
                section=section,
                calling_conv=calling_conv,
                stack_bytes=stack_bytes,
                callees=callees,
                attrs=list(stmt.attrs),
                line=stmt.line,
                col=stmt.col,
            ))
            ir_mod.decl_order.append(("fungsi", stmt.name))

    ir_mod.asserts = asserts_list
    return ir_mod


# ------------------------------------------------------------ --dump-ir
def format_ir(ir_mod: IRModule) -> str:
    """Format deterministik manusiawi untuk `--dump-ir`."""
    lines: List[str] = [
        "; Mohede v3.0.0 Typed Systems IR (profil inti)",
        f"modul {ir_mod.filename}",
        f"target {ir_mod.target_arch}",
        "",
    ]

    for name, st in ir_mod.structs.items():
        layout_tag = "padat" if st.is_packed else ("c" if st.is_c_layout else "mohede")
        flags = [
            f"ukuran={st.size}",
            f"sejajar={st.align}",
            f"layout={layout_tag}",
        ]
        if st.explicit_align is not None:
            flags.append(f"sejajar_eksplisit={st.explicit_align}")
        if st.is_owned:
            flags.append("milik=ya")
        lines.append(f"struktur {name} [{', '.join(flags)}] {{")
        for f in st.fields:
            t_str = ast.type_expr_to_str(f.type_expr)
            if f.bit_width is not None:
                b_end = f.bit_offset + max(f.bit_width - 1, 0)
                lines.append(
                    f"  +{f.offset} bit[{f.bit_offset}..{b_end}] (lebar={f.bit_width}) "
                    f"{f.name}: {t_str} [ukuran={f.size}, sejajar={f.align}]"
                )
            else:
                lines.append(
                    f"  +{f.offset} {f.name}: {t_str} [ukuran={f.size}, sejajar={f.align}]"
                )
        lines.append("}")
        lines.append("")

    for name, un in ir_mod.unions.items():
        layout_tag = "padat" if un.is_packed else "c"
        lines.append(
            f"gabungan {name} [ukuran={un.size}, sejajar={un.align}, layout={layout_tag}] {{"
        )
        for f in un.fields:
            t_str = ast.type_expr_to_str(f.type_expr)
            lines.append(f"  +0 {f.name}: {t_str} [ukuran={f.size}, sejajar={f.align}]")
        lines.append("}")
        lines.append("")

    for name, en in ir_mod.enums.items():
        kind_s = "tagged_union" if en.is_tagged_union else "c_enum"
        hdr = (
            f"enum {name} [ukuran={en.size}, sejajar={en.align}, layout={kind_s}, "
            f"tag={en.tag_type}"
        )
        if en.is_tagged_union:
            hdr += f", offset_muatan=+{en.payload_offset}"
        hdr += "] {"
        lines.append(hdr)
        for v in en.variants:
            if v.payload_kind == "unit":
                lines.append(f"  {v.name} = {v.tag}")
            elif v.payload_kind == "tuple":
                ts = ", ".join(ast.type_expr_to_str(t) for t in v.tuple_types)
                lines.append(
                    f"  {v.name}({ts}) = {v.tag} "
                    f"[muatan_ukuran={v.payload_size}, muatan_sejajar={v.payload_align}]"
                )
            else:
                fs = ", ".join(
                    f"{sf.name}: {ast.type_expr_to_str(sf.type_expr)} @+{sf.offset}"
                    for sf in v.struct_fields
                )
                lines.append(
                    f"  {v.name} {{ {fs} }} = {v.tag} "
                    f"[muatan_ukuran={v.payload_size}, muatan_sejajar={v.payload_align}]"
                )
        lines.append("}")
        lines.append("")

    for st_decl in ir_mod.statics:
        qual = "statis tetap" if st_decl.is_const else "statis"
        meta = []
        if st_decl.section:
            meta.append(f'bagian="{st_decl.section}"')
        if st_decl.explicit_align is not None:
            meta.append(f"sejajar={st_decl.explicit_align}")
        if st_decl.is_export:
            meta.append("ekspor")
        meta_s = f" [{', '.join(meta)}]" if meta else ""
        lines.append(
            f"{qual} {st_decl.name}: {ast.type_expr_to_str(st_decl.type_expr)}{meta_s}"
        )
    if ir_mod.statics:
        lines.append("")

    for ext in ir_mod.externs:
        p_str = ", ".join(f"{n}: {ast.type_expr_to_str(t)}" for n, t in ext.params)
        if ext.is_variadic:
            p_str = f"{p_str}, ..." if p_str else "..."
        conv_s = f' [konvensi="{ext.calling_conv}"]' if ext.calling_conv else ""
        lines.append(
            f'eksternal "{ext.abi}" tugas {ext.name}({p_str}) -> '
            f"{ast.type_expr_to_str(ext.return_type)}{conv_s}"
        )
    if ir_mod.externs:
        lines.append("")

    for idx, ca in enumerate(ir_mod.asserts, start=1):
        status = "LULUS" if ca.evaluated else "GAGAL"
        msg_s = f' "{ca.message}"' if ca.message else ""
        lines.append(f"pastikan_kompilasi #{idx}: {status}{msg_s}")
    if ir_mod.asserts:
        lines.append("")

    for fn in ir_mod.functions:
        p_str = ", ".join(f"{n}: {ast.type_expr_to_str(t)}" for n, t in fn.params)
        flags = [f"stack={fn.stack_bytes}B"]
        if fn.is_entry:
            flags.append("masuk")
        if fn.is_export:
            flags.append("ekspor")
        if fn.is_panic_handler:
            flags.append("panik")
        if fn.is_naked:
            flags.append("tanpa_prolog")
        if fn.is_interrupt:
            flags.append("interupsi")
        if fn.section:
            flags.append(f'bagian="{fn.section}"')
        if fn.calling_conv:
            flags.append(f'konvensi="{fn.calling_conv}"')
        lines.append(
            f"fungsi {fn.name}({p_str}) -> {ast.type_expr_to_str(fn.return_type)} "
            f"[{', '.join(flags)}] {{"
        )
        for loc in fn.locals:
            role = "param" if loc.is_param else ("tetap" if loc.is_const else "lokal")
            lines.append(
                f"  {role} {loc.name}: {ast.type_expr_to_str(loc.type_expr)} "
                f"[ukuran={loc.size}B, sejajar={loc.align}]"
            )
        if fn.callees:
            lines.append(f"  panggil: {', '.join(fn.callees)}")
        lines.append("}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ------------------------------------------------------------ --laporan-stack
def format_stack_report(ir_mod: IRModule) -> str:
    """Laporan estimasi penggunaan stack per fungsi & puncak graf panggilan."""
    fn_map: Dict[str, IRFunction] = {f.name: f for f in ir_mod.functions}
    extern_names: Set[str] = {e.name for e in ir_mod.externs}

    memo: Dict[str, Tuple[Optional[int], bool, bool]] = {}
    # (cum_bytes_or_None_if_recursive, is_recursive, calls_extern)

    def calc_cum(name: str, visiting: Set[str]) -> Tuple[Optional[int], bool, bool]:
        if name in memo:
            return memo[name]
        if name in visiting:
            return (None, True, False)
        fn = fn_map.get(name)
        if fn is None:
            return (0, False, name in extern_names)

        visiting.add(name)
        max_child = 0
        has_rec = False
        has_ext = False
        for callee in fn.callees:
            if callee in fn_map:
                c_bytes, c_rec, c_ext = calc_cum(callee, visiting)
                if c_rec or c_bytes is None:
                    has_rec = True
                else:
                    max_child = max(max_child, c_bytes)
                if c_ext:
                    has_ext = True
            elif callee in extern_names:
                has_ext = True
        visiting.discard(name)

        if has_rec:
            res = (None, True, has_ext)
        else:
            res = (fn.stack_bytes + max_child, False, has_ext)
        if not has_rec or not visiting:
            memo[name] = res
        return res

    lines: List[str] = [
        f"Laporan Stack Mohede profil inti ({ir_mod.filename} | {ir_mod.target_arch})",
        "-" * 72,
    ]
    if not ir_mod.functions:
        lines.append("(tidak ada fungsi)")
        lines.append("Puncak estimasi stack: 0 byte")
        return "\n".join(lines) + "\n"

    finite_peak = 0
    any_recursive = False
    for fn in ir_mod.functions:
        cum_bytes, is_rec, has_ext = calc_cum(fn.name, set())
        if is_rec or cum_bytes is None:
            any_recursive = True
            cum_str = "rekursif (tak terbatas)"
        else:
            finite_peak = max(finite_peak, cum_bytes)
            cum_str = f"{cum_bytes} byte" + (" (+eksternal)" if has_ext else "")
        callees_s = f" -> [{', '.join(fn.callees)}]" if fn.callees else ""
        lines.append(
            f"  {fn.name:<24} lokal={fn.stack_bytes:>6} byte | "
            f"kumulatif={cum_str}{callees_s}"
        )

    lines.append("-" * 72)
    if any_recursive:
        lines.append(
            f"Puncak estimasi stack: rekursif terdeteksi "
            f"(puncak non-rekursif: {finite_peak} byte)"
        )
    else:
        lines.append(f"Puncak estimasi stack: {finite_peak} byte")
    return "\n".join(lines) + "\n"

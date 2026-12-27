"""Node AST (Abstract Syntax Tree) Mohede.

Setiap node menyimpan posisi (line, col) token pertamanya agar pesan
error runtime dapat menunjuk baris yang tepat.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


class Node:
    """Kelas dasar penanda semua node AST."""
    line: int = 1
    col: int = 1


# ---------------------------------------------------------------- program
@dataclass
class Program(Node):
    statements: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class Block(Node):
    statements: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


# -------------------------------------------------------------- pernyataan
@dataclass
class LetDecl(Node):
    name: str = ""
    value: Any = None
    is_const: bool = False
    type_name: Optional[str] = None
    reactive: bool = False
    persistent: bool = False
    line: int = 1
    col: int = 1
    type_expr: Any = None
    attrs: List[Any] = field(default_factory=list)


@dataclass
class ExprStmt(Node):
    expr: Any = None
    line: int = 1
    col: int = 1


@dataclass
class IfStmt(Node):
    condition: Any = None
    then_block: Any = None
    else_branch: Any = None  # Block | IfStmt | None
    line: int = 1
    col: int = 1


@dataclass
class WhileStmt(Node):
    condition: Any = None
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ForInStmt(Node):
    var_name: str = ""
    iterable: Any = None
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ForStmt(Node):
    """Perulangan gaya C: for (init; kondisi; langkah) { ... }"""
    init: Any = None
    condition: Any = None
    step: Any = None
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ForRangeStmt(Node):
    """Perulangan rentang ramah kertas: hitung i dari 1 sampai 5 [langkah 1] ... selesai"""
    var_name: str = "angka"
    start: Any = None
    end: Any = None
    step: Any = None
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class RepeatStmt(Node):
    """ulangi N kali { ... }"""
    count: Any = None
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class TryStmt(Node):
    """coba { ... } tangkap [variabel] { ... }"""
    body: Any = None
    catch_var: Any = None
    catch_body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class BreakStmt(Node):
    line: int = 1
    col: int = 1


@dataclass
class ContinueStmt(Node):
    line: int = 1
    col: int = 1


@dataclass
class ReturnStmt(Node):
    value: Any = None
    line: int = 1
    col: int = 1


@dataclass
class FnDecl(Node):
    name: str = ""
    params: List[Tuple[str, Any]] = field(default_factory=list)
    body: Any = None
    syarat: Any = None
    jamin: Any = None
    izin: Any = None
    is_async: bool = False
    param_types: Dict[str, Optional[str]] = field(default_factory=dict)
    return_type: Optional[str] = None
    line: int = 1
    col: int = 1
    attrs: List[Any] = field(default_factory=list)
    type_params: List[str] = field(default_factory=list)
    type_bounds: Dict[str, List[str]] = field(default_factory=dict)
    is_export: bool = False
    param_type_exprs: Dict[str, Any] = field(default_factory=dict)
    return_type_expr: Any = None


@dataclass
class BackgroundStmt(Node):
    """jalankan latar { ... } sebagai pernyataan."""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class IzinBlockStmt(Node):
    """izin(berkas, jaringan) { ... } — blok berkapabilitas."""
    caps: List[str] = field(default_factory=list)
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class KompilasiStmt(Node):
    """kompilasi { ... } — dieksekusi saat kompilasi (transpiler)
    dan sekali di awal interpreter pada titik deklarasinya."""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ComponentDecl(Node):
    """Komponen aplikasi: wadah field + fungsi (mirip kelas ringan)."""
    name: str = ""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ModuleDecl(Node):
    name: str = ""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ClassDecl(Node):
    """Deklarasi kelas OOP: kelas Nama[<T>] [warisi Induk] { buat ... tugas ... }"""
    name: str = ""
    parent: Optional[str] = None
    fields: List[Any] = field(default_factory=list)
    methods: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1
    type_params: List[str] = field(default_factory=list)
    type_bounds: Dict[str, List[str]] = field(default_factory=dict)


@dataclass
class TraitMethodSig(Node):
    """Tanda tangan (atau metode bawaan) di dalam deklarasi `sifat` / `antarmuka`."""
    name: str = ""
    params: List[Tuple[str, Any]] = field(default_factory=list)
    param_types: Dict[str, Optional[str]] = field(default_factory=dict)
    return_type: Optional[str] = None
    default_body: Any = None
    is_async: bool = False
    line: int = 1
    col: int = 1


@dataclass
class TraitDecl(Node):
    """Deklarasi trait/interface: sifat Nama[<T>] { tugas metode(...): Tipe }"""
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    type_bounds: Dict[str, List[str]] = field(default_factory=dict)
    methods: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class ImplDecl(Node):
    """Implementasi trait atau blok metode: terapkan Sifat untuk Kelas { ... }"""
    trait_name: Optional[str] = None
    target_name: str = ""
    type_params: List[str] = field(default_factory=list)
    type_bounds: Dict[str, List[str]] = field(default_factory=dict)
    methods: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class ImportStmt(Node):
    path: str = ""
    alias: Optional[str] = None
    line: int = 1
    col: int = 1


# ---------------------------------------------------------------- ekspresi
@dataclass
class Literal(Node):
    value: Any = None
    line: int = 1
    col: int = 1
    suffix: Optional[str] = None


@dataclass
class Var(Node):
    name: str = ""
    line: int = 1
    col: int = 1


@dataclass
class ListLiteral(Node):
    elements: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class MapLiteral(Node):
    pairs: List[Tuple[Any, Any]] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class Binary(Node):
    op: str = ""
    left: Any = None
    right: Any = None
    line: int = 1
    col: int = 1


@dataclass
class Unary(Node):
    op: str = ""
    operand: Any = None
    line: int = 1
    col: int = 1


@dataclass
class AssignExpr(Node):
    target: Any = None
    op: str = "="
    value: Any = None
    line: int = 1
    col: int = 1


@dataclass
class UpdateExpr(Node):
    """++ / -- pada variabel, indeks, atau anggota (prefix/postfix)."""
    target: Any = None
    op: str = "++"
    prefix: bool = False
    line: int = 1
    col: int = 1


@dataclass
class Call(Node):
    callee: Any = None
    args: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class Index(Node):
    obj: Any = None
    index: Any = None
    line: int = 1
    col: int = 1


@dataclass
class Dot(Node):
    obj: Any = None
    name: str = ""
    line: int = 1
    col: int = 1


@dataclass
class Lambda(Node):
    params: List[Tuple[str, Any]] = field(default_factory=list)
    body: Any = None          # ekspresi (body_is_block=False) atau Block
    body_is_block: bool = False
    name: Optional[str] = None
    syarat: Any = None
    jamin: Any = None
    izin: Any = None
    is_async: bool = False
    param_types: Dict[str, Optional[str]] = field(default_factory=dict)
    return_type: Optional[str] = None
    line: int = 1
    col: int = 1
    param_type_exprs: Dict[str, Any] = field(default_factory=dict)
    return_type_expr: Any = None


@dataclass
class MatchPattern(Node):
    """Satu pola pada cabang `cocokkan`: literal, range (a..b), bind, wildcard, enum.

    Kontrak bidang untuk `kind == "enum"`:
      - `enum_name`: jalur enum (mis. `"Hasil"` atau `"Mod::Status"`).
      - `variant_name`: nama varian enum (mis. `"Ok"`, `"Data"`, `"kosong"`).
      - `bindings`: daftar nama variabel pengikatan sesuai urutan penulisan.
      - `value`: bentuk destrukturisasi varian:
          * `None` untuk varian unit (`Status::Kosong`),
          * `"tuple"` untuk varian tuple (`Hasil::Ok(v)`),
          * `Dict[str, str]` `{nama_bidang: nama_ikatan}` untuk varian struktur
            (`Paket::Data { x, y: py }`).
    """
    kind: str = "wildcard"   # "literal" | "range" | "bind" | "wildcard" | "enum"
    value: Any = None
    line: int = 1
    col: int = 1
    enum_name: Optional[str] = None
    variant_name: Optional[str] = None
    bindings: List[Any] = field(default_factory=list)


@dataclass
class MatchArm(Node):
    """Satu cabang pada `cocokkan`: pola ... [jika guard] => body."""
    patterns: List[Any] = field(default_factory=list)
    guard: Any = None
    body: Any = None
    body_is_block: bool = False
    is_default: bool = False
    line: int = 1
    col: int = 1


@dataclass
class MatchExpr(Node):
    """cocokkan <subjek> { pola ... => ... lainnya => ... }"""
    subject: Any = None
    arms: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class AwaitExpr(Node):
    """tunggu <ekspresi> — tunggu task/async sampai selesai."""
    operand: Any = None
    line: int = 1
    col: int = 1


@dataclass
class BackgroundExpr(Node):
    """jalankan latar { ... } sebagai ekspresi (menghasilkan task)."""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class Ternary(Node):
    """kondisi ? nilaiBenar : nilaiSalah"""
    condition: Any = None
    then_expr: Any = None
    else_expr: Any = None
    line: int = 1
    col: int = 1


@dataclass
class Spread(Node):
    """...ekspresi di dalam list atau map literal."""
    expr: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ClientBlock(Node):
    """klien { ... } — dikompilasi ke JavaScript ES2022 reaktif."""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class ViewDecl(Node):
    """tampilan Nama(params) { ... } — komponen UI deklaratif."""
    name: str = ""
    params: List[Tuple[str, Any]] = field(default_factory=list)
    body: Any = None
    line: int = 1
    col: int = 1


# --------------------------------------------------- v3.0.0 tipe sistem
class TypeExpr(Node):
    """Kelas dasar untuk semua ekspresi tipe Mohede v3.0.0."""
    line: int = 1
    col: int = 1


@dataclass
class TypePrimitive(TypeExpr):
    name: str = ""
    line: int = 1
    col: int = 1


@dataclass
class TypeNamed(TypeExpr):
    name: str = ""
    type_args: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class TypePointer(TypeExpr):
    inner: Any = None
    is_const: bool = False
    is_volatile: bool = False
    line: int = 1
    col: int = 1


@dataclass
class TypeArray(TypeExpr):
    elem: Any = None
    length: Any = None
    line: int = 1
    col: int = 1


@dataclass
class TypeSlice(TypeExpr):
    elem: Any = None
    is_const: bool = False
    line: int = 1
    col: int = 1


@dataclass
class TypeOptional(TypeExpr):
    inner: Any = None
    line: int = 1
    col: int = 1


@dataclass
class TypeFn(TypeExpr):
    param_types: List[Any] = field(default_factory=list)
    return_type: Any = None
    line: int = 1
    col: int = 1


def _const_expr_to_str(expr: Any) -> str:
    if isinstance(expr, int) and not isinstance(expr, bool):
        return str(expr)
    if isinstance(expr, Literal):
        return str(expr.value)
    if isinstance(expr, Var):
        return expr.name
    if isinstance(expr, Unary):
        return f"{expr.op}{_const_expr_to_str(expr.operand)}"
    if isinstance(expr, Binary):
        return f"{_const_expr_to_str(expr.left)} {expr.op} {_const_expr_to_str(expr.right)}"
    if isinstance(expr, Dot):
        return f"{_const_expr_to_str(expr.obj)}.{expr.name}"
    if isinstance(expr, Call):
        args = ", ".join(_const_expr_to_str(a) for a in expr.args)
        return f"{_const_expr_to_str(expr.callee)}({args})"
    if isinstance(expr, EnumVariantExpr):
        base = f"{expr.enum_name}::{expr.variant}"
        if expr.args:
            args = ", ".join(_const_expr_to_str(a) for a in expr.args)
            return f"{base}({args})"
        if expr.named_args:
            fields = ", ".join(
                f"{k}: {_const_expr_to_str(v)}" for k, v in expr.named_args
            )
            return f"{base} {{ {fields} }}"
        return base
    return str(expr)


def type_expr_to_str(t: Any) -> str:
    """Konversi TypeExpr menjadi representasi string kanonik (kompatibel mundur)."""
    if t is None:
        return ""
    if isinstance(t, str):
        return t
    if isinstance(t, TypePrimitive):
        return t.name
    if isinstance(t, TypeNamed):
        if t.type_args:
            args = ", ".join(type_expr_to_str(a) for a in t.type_args)
            return f"{t.name}<{args}>"
        return t.name
    if isinstance(t, TypePointer):
        quals = []
        if t.is_const:
            quals.append("tetap")
        if t.is_volatile:
            quals.append("volatil")
        inner_s = type_expr_to_str(t.inner)
        if isinstance(t.inner, (TypeOptional, TypeFn)):
            inner_s = f"({inner_s})"
        if quals:
            return f"*{' '.join(quals)} {inner_s}"
        return f"*{inner_s}"
    if isinstance(t, TypeArray):
        return f"[{type_expr_to_str(t.elem)}; {_const_expr_to_str(t.length)}]"
    if isinstance(t, TypeSlice):
        elem_s = type_expr_to_str(t.elem)
        return f"&tetap [{elem_s}]" if t.is_const else f"&[{elem_s}]"
    if isinstance(t, TypeOptional):
        inner_s = type_expr_to_str(t.inner)
        if isinstance(t.inner, TypeFn):
            return f"({inner_s})?"
        return f"{inner_s}?"
    if isinstance(t, TypeFn):
        params = ", ".join(type_expr_to_str(p) for p in t.param_types)
        if t.return_type is not None:
            return f"tugas({params}): {type_expr_to_str(t.return_type)}"
        return f"tugas({params})"
    return str(t)


# ----------------------------------------- v3.0.0 deklarasi/pernyataan sistem
@dataclass
class Attribute(Node):
    """Atribut kompilasi `@nama` atau `@nama(arg1, ...)`."""
    name: str = ""
    args: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class StructField(Node):
    """Satu bidang pada `struktur`, `gabungan`, atau varian struktur `enum`.

    Kontrak bidang:
      - `type_expr`: node `TypeExpr` untuk tipe bidang.
      - `bit_width`: `None` jika bukan bitfield; `int` jika lebar ditulis sebagai
        literal bulat sederhana (mis. `hadir: u64 : 1`), atau node ekspresi `Node`
        jika lebar adalah ekspresi konstan majemuk (mis. `lebar: u64 : 2 + 2`).
      - `default_value`: ekspresi nilai baku opsional (`Optional[Node]`).
    """
    name: str = ""
    type_expr: Any = None
    bit_width: Any = None
    default_value: Any = None
    line: int = 1
    col: int = 1


@dataclass
class StructDecl(Node):
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    fields: List[Any] = field(default_factory=list)
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class UnionDecl(Node):
    name: str = ""
    fields: List[Any] = field(default_factory=list)
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class EnumVariant(Node):
    name: str = ""
    discriminant: Any = None
    tuple_types: List[Any] = field(default_factory=list)
    struct_fields: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class EnumDecl(Node):
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    variants: List[Any] = field(default_factory=list)
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class ExternFnSig(Node):
    """Tanda tangan fungsi di dalam blok `eksternal "ABI" { ... }`.

    Kontrak bidang:
      - `params`: daftar pasangan `(nama_param, default_expr)` (tanpa tipe).
      - `param_types`: peta `{nama_param: TypeExpr}` (berisi node `TypeExpr`,
        bukan string seperti `FnDecl.param_types`).
      - `return_type`: `Optional[TypeExpr]` (node `TypeExpr` atau `None`).
      - `is_variadic`: `True` jika diakhiri `...`.
    """
    name: str = ""
    params: List[Tuple[str, Any]] = field(default_factory=list)
    param_types: Dict[str, Any] = field(default_factory=dict)
    return_type: Any = None
    is_variadic: bool = False
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class ExternDecl(Node):
    abi: str = "C"
    decls: List[Any] = field(default_factory=list)
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class StaticDecl(Node):
    name: str = ""
    type_expr: Any = None
    value: Any = None
    is_const: bool = False
    attrs: List[Any] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class UnsafeBlock(Node):
    """bahaya { ... } — blok operasi mentah (pointer, volatil, rakitan, FFI)."""
    body: Any = None
    line: int = 1
    col: int = 1


@dataclass
class DeferStmt(Node):
    """tunda { ... } atau tunda pernyataan — dieksekusi saat keluar scope."""
    body: Any = None
    is_block: bool = True
    line: int = 1
    col: int = 1


@dataclass
class AsmOperand(Node):
    constraint: str = ""
    expr: Any = None
    line: int = 1
    col: int = 1


@dataclass
class InlineAsmStmt(Node):
    """rakitan { "template" ; keluaran(...) ; masukan(...) ; rusak(...) }."""
    template: str = ""
    outputs: List[Any] = field(default_factory=list)
    inputs: List[Any] = field(default_factory=list)
    clobbers: List[str] = field(default_factory=list)
    is_volatile: bool = True
    line: int = 1
    col: int = 1


@dataclass
class CompileAssertStmt(Node):
    """pastikan_kompilasi(kondisi [, "pesan"])."""
    condition: Any = None
    message: Optional[str] = None
    line: int = 1
    col: int = 1


# ----------------------------------------------- v3.0.0 ekspresi sistem
@dataclass
class CastExpr(Node):
    """ekspresi sebagai Tipe."""
    expr: Any = None
    target_type: Any = None
    line: int = 1
    col: int = 1


@dataclass
class AddrOfExpr(Node):
    """&ekspresi — alamat memori."""
    operand: Any = None
    line: int = 1
    col: int = 1


@dataclass
class DerefExpr(Node):
    """*ekspresi — dereferensi pointer mentah."""
    operand: Any = None
    line: int = 1
    col: int = 1


@dataclass
class MoveExpr(Node):
    """pindah ekspresi — pemindahan kepemilikan eksplisit."""
    operand: Any = None
    line: int = 1
    col: int = 1


@dataclass
class StructInitExpr(Node):
    """NamaStruktur { bidang: nilai, ... }."""
    type_name: str = ""
    fields: List[Tuple[str, Any]] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class EnumVariantExpr(Node):
    """Enum::Varian, Enum::Varian(a, b), atau Enum::Varian { x: 1 }."""
    enum_name: str = ""
    variant: str = ""
    args: List[Any] = field(default_factory=list)
    named_args: List[Tuple[str, Any]] = field(default_factory=list)
    line: int = 1
    col: int = 1


@dataclass
class ArrayRepeatExpr(Node):
    """[nilai; jumlah] — inisialisasi array berukuran tetap."""
    value: Any = None
    count: Any = None
    line: int = 1
    col: int = 1


@dataclass
class SliceExpr(Node):
    """target[awal..akhir] — irisan non-owning."""
    target: Any = None
    start: Any = None
    end: Any = None
    line: int = 1
    col: int = 1

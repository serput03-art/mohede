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
    """Deklarasi kelas OOP: kelas Nama [warisi Induk] { buat ... tugas ... }"""
    name: str = ""
    parent: Optional[str] = None
    fields: List[Any] = field(default_factory=list)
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


@dataclass
class MatchPattern(Node):
    """Satu pola pada cabang `cocokkan`: literal, range (a..b), bind, wildcard."""
    kind: str = "wildcard"   # "literal" | "range" | "bind" | "wildcard"
    value: Any = None
    line: int = 1
    col: int = 1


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

"""Static Type Checker (Gradual Typing) untuk Mohede v2.1.0.

Menganalisis AST secara statis sebelum program dijalankan:
- Mode gradual (default): hanya deklarasi/parameter/return yang diberi
  anotasi eksplisit (`: bulat`, `: teks`, `: Hewan`, dst.) yang mengunci
  tipenya; variabel tanpa anotasi tetap bertipe `semua` sehingga kode
  dinamis lama 100% lulus tanpa false positive.
- Mode `strict=True` (`mohede check --ketat`): juga memverifikasi file
  `impor`/`gunakan` ditemukan dan `cocokkan` memiliki cabang default tak
  bersyarat (`lainnya`/`pola _`) bila hasilnya masuk ke target bertipe
  non-`kosong`/non-`semua`.
- Mode `strict=False` (`mohede lsp`): melaporkan semua error tipe nyata
  (mismatch anotasi, penugasan ulang `tetap`, arity, operator ilegal,
  field/metode kelas tak dikenal) secara real-time di VS Code.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from . import ast_nodes as ast
from .errors import MohedeError
from .lexer import Lexer
from .module_resolver import resolve_import_path
from .parser import Parser

_CANON_TYPES = {
    "bulat": "bulat", "int": "bulat", "integer": "bulat",
    "pecahan": "pecahan", "float": "pecahan",
    "angka": "angka", "number": "angka",
    "teks": "teks", "string": "teks", "str": "teks",
    "logika": "logika", "bool": "logika", "boolean": "logika",
    "daftar": "daftar", "list": "daftar", "array": "daftar",
    "objek": "objek", "map": "objek", "dict": "objek",
    "kosong": "kosong", "null": "kosong", "nil": "kosong",
    "tugas": "tugas", "fn": "tugas", "fungsi": "tugas", "function": "tugas",
    "semua": "semua", "any": "semua",
}

_CLIENT_RUNTIME_NAMES = frozenset({
    "status", "efek", "pilih", "pilihSemua", "dengar", "ambilJSON",
    "waktuZona", "window", "document", "console", "Math", "Date",
    "JSON", "Array", "Object", "Number", "String", "Boolean",
    "Promise", "fetch", "setTimeout", "setInterval", "clearTimeout",
    "clearInterval", "requestAnimationFrame", "cancelAnimationFrame",
    "localStorage", "sessionStorage", "navigator", "location",
    "history", "Intl", "Event", "CustomEvent", "URL",
    "URLSearchParams", "FormData", "Headers", "Response", "Request",
    "HTMLElement", "Error", "RegExp", "Map", "Set", "Symbol",
    "undefined", "NaN", "Infinity", "isNaN", "isFinite", "parseInt",
    "parseFloat", "encodeURIComponent", "decodeURIComponent",
})

_BUILTIN_RETURN_TYPES = {
    "cetak": "kosong", "tampilkan": "kosong", "print": "kosong",
    "tulis": "kosong", "ucapkan": "kosong", "bilang": "kosong",
    "panjang": "bulat", "len": "bulat",
    "tipe": "teks", "type": "teks", "tip": "teks",
    "teks": "teks", "str": "teks",
    "int": "bulat", "float": "pecahan", "bool": "logika",
    "masukan": "teks", "input": "teks", "tanya": "teks",
    "range": "daftar", "rentang": "daftar", "abs": "angka",
    "akar": "pecahan", "sqrt": "pecahan",
    "floor": "bulat", "ceil": "bulat", "bulatkan": "angka", "round": "angka",
    "pangkat": "angka", "pow": "angka",
    "acakInt": "bulat", "randint": "bulat",
    "acak": "pecahan", "random": "pecahan",
    "cekTabrakan": "logika", "tabrakan": "logika",
    "keys": "daftar", "values": "daftar", "contains": "logika",
    "upper": "teks", "lower": "teks", "trim": "teks",
    "split": "daftar", "join": "teks",
    "assert": "kosong", "memoriMB": "pecahan", "memoryMB": "pecahan",
    "kumpulMemori": "bulat", "gc": "bulat",
    "intiCPU": "bulat", "cpuCount": "bulat",
    "adalah": "logika", "isinstance": "logika",
    "peta": "daftar", "map": "daftar",
    "saring": "daftar", "filter": "daftar",
    "paralelPeta": "daftar", "parallelMap": "daftar",
}


@dataclass
class TypeDiagnostic:
    message: str
    line: int = 1
    col: int = 1
    length: int = 1
    severity: int = 1  # 1 = Error, 2 = Warning


@dataclass
class _FnSig:
    name: str
    params: List[Tuple[str, object]]
    param_types: Dict[str, str]
    return_type: str
    is_async: bool = False
    inferred_return_type: Optional[str] = None

    @property
    def required(self) -> int:
        return sum(1 for _n, d in self.params if d is None)

    @property
    def max_args(self) -> int:
        return len(self.params)


@dataclass
class _ClassInfo:
    name: str
    parent: Optional[str] = None
    fields: Dict[str, str] = field(default_factory=dict)
    methods: Dict[str, _FnSig] = field(default_factory=dict)
    parent_info: Optional["_ClassInfo"] = None


@dataclass
class _TraitInfo:
    name: str
    methods: Dict[str, Tuple[_FnSig, bool]] = field(default_factory=dict)  # name -> (sig, has_default)
    type_params: List[str] = field(default_factory=list)


@dataclass
class _ModuleInfo:
    name: str
    vars: Dict[str, str] = field(default_factory=dict)
    funcs: Dict[str, _FnSig] = field(default_factory=dict)
    classes: Dict[str, _ClassInfo] = field(default_factory=dict)


def _builtin_global_names() -> Set[str]:
    cached = globals().get("_TC_BUILTINS_CACHE")
    if cached is None:
        try:
            from .interpreter import Interpreter
            cached = set(Interpreter().make_global_env().vars.keys())
        except Exception:
            cached = set(_BUILTIN_RETURN_TYPES) | {"PI", "E"}
        globals()["_TC_BUILTINS_CACHE"] = cached
    return cached


def _is_numeric(t: str) -> bool:
    return t in ("bulat", "pecahan", "angka")


class TypeChecker:
    def __init__(self, filename="<input>", source="", strict=True,
                 source_path=None):
        self.filename = filename
        self.source = source
        self.strict = strict
        self.source_path = Path(source_path).resolve() if source_path else None
        self.diagnostics: List[TypeDiagnostic] = []
        self.classes: Dict[str, _ClassInfo] = {}
        self.traits: Dict[str, _TraitInfo] = {}
        self.class_traits: Dict[str, Set[str]] = {}
        self.active_type_params: Set[str] = set()
        self.modules: Dict[str, _ModuleInfo] = {}
        self.funcs: Dict[str, _FnSig] = {}
        # scopes: list of dict[name -> (declared_type, is_const, is_locked)]
        self.scopes: List[Dict[str, Tuple[str, bool, bool]]] = []
        self.current_class: Optional[_ClassInfo] = None
        self.current_return_type: Optional[str] = None
        self.in_client = False
        self._import_cache: Dict[Path, _ModuleInfo] = {}
        self._import_stack: Set[Path] = set()

    def _error(self, msg: str, node=None, length: int = 1):
        line = getattr(node, "line", 1) or 1
        col = getattr(node, "col", 1) or 1
        self.diagnostics.append(TypeDiagnostic(msg, line, col, length, 1))

    # -------------------------------------------------------- type algebra
    def norm_type(self, raw: Optional[str], node=None) -> str:
        if not raw:
            return "semua"
        if raw.endswith("?") and len(raw) > 1:
            inner = self.norm_type(raw[:-1], node)
            return inner if inner.endswith("?") else f"{inner}?"
        if "<" in raw and raw.endswith(">"):
            base = raw.split("<", 1)[0].strip()
            return self.norm_type(base, node)
        if raw in self.active_type_params:
            return f"tparam:{raw}"
        low = raw.lower()
        if low in _CANON_TYPES:
            return _CANON_TYPES[low]
        if raw in self.traits:
            return f"sifat:{raw}"
        if raw in self.classes:
            return f"kelas:{raw}"
        if "." in raw:
            mod_name, cls_name = raw.split(".", 1)
            mod = self.modules.get(mod_name)
            if mod and cls_name in mod.classes:
                return f"kelas:{raw}"
            if mod is not None:
                # Modul ada tapi kelas tidak ditemukan di modul
                self._error(
                    f"Kelas '{cls_name}' tidak ditemukan pada modul '{mod_name}'",
                    node, len(raw))
                return "semua"
            # Modul belum terindeks (mis. tanpa source_path di LSP)
            return f"kelas:{raw}"
        # Jika nama tipe tidak ada di builtins maupun kelas yang dikenal
        if raw[0].isupper():
            return f"kelas:{raw}"
        self._error(f"Nama tipe tidak dikenal: '{raw}'", node, len(raw))
        return "semua"

    def _lookup_class(self, class_key: str) -> Optional[_ClassInfo]:
        if class_key.startswith("kelas:"):
            class_key = class_key[6:]
        if class_key in self.classes:
            return self.classes[class_key]
        if "." in class_key:
            mod_name, cls_name = class_key.split(".", 1)
            mod = self.modules.get(mod_name)
            if mod and cls_name in mod.classes:
                return mod.classes[cls_name]
        return None

    def _is_subclass(self, child_name: str, parent_name: str) -> bool:
        if child_name == parent_name:
            return True
        target_info = self._lookup_class(parent_name)
        seen_ids = set()
        cur = self._lookup_class(child_name)
        while cur is not None and id(cur) not in seen_ids:
            seen_ids.add(id(cur))
            if target_info is not None and cur is target_info:
                return True
            if cur.parent == parent_name:
                return True
            cur = cur.parent_info or (
                self._lookup_class(cur.parent) if cur.parent else None)
        return False

    def is_assignable(self, expected: str, actual: str) -> bool:
        if expected == "semua" or actual == "semua":
            return True
        if expected.startswith("tparam:") or actual.startswith("tparam:"):
            return True
        if expected == actual:
            return True
        if expected.endswith("?"):
            if actual == "kosong":
                return True
            inner_exp = expected[:-1]
            inner_act = actual[:-1] if actual.endswith("?") else actual
            return self.is_assignable(inner_exp, inner_act)
        if expected == "angka" and actual in ("bulat", "pecahan"):
            return True
        if expected == "pecahan" and actual == "bulat":
            return True
        if expected.startswith("sifat:") and actual.startswith("kelas:"):
            tname = expected[6:]
            cname = actual[6:]
            return tname in self.class_traits.get(cname, set())
        if expected.startswith("kelas:") and actual.startswith("kelas:"):
            return self._is_subclass(actual[6:], expected[6:])
        return False

    def _unify_types(self, types: List[str]) -> str:
        clean = [t for t in types if t]
        if not clean:
            return "kosong"
        if any(t == "semua" for t in clean):
            return "semua"
        first = clean[0]
        if all(t == first for t in clean):
            return first
        if all(_is_numeric(t) for t in clean):
            if "pecahan" in clean and "angka" not in clean:
                return "pecahan"
            return "angka"
        return "semua"

    def _display_type(self, t: str) -> str:
        if t.endswith("?"):
            return f"{self._display_type(t[:-1])}?"
        if t.startswith("kelas:"):
            return t[6:]
        if t.startswith("task:"):
            return f"task<{self._display_type(t[5:])}>"
        return t

    # ------------------------------------------------------------ scopes
    def _define(self, name: str, typ: str, is_const: bool = False,
                locked: bool = False):
        self.scopes[-1][name] = (typ, is_const, locked)

    def _lookup(self, name: str) -> Optional[Tuple[str, bool, bool]]:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    # ------------------------------------------------------------ imports
    def _current_dir(self) -> Path:
        if self.source_path is not None:
            return self.source_path.parent
        return Path.cwd()

    def _load_import(self, stmt: ast.ImportStmt):
        alias = stmt.alias or Path(stmt.path).stem
        if self.source_path is None and not Path(stmt.path).is_absolute():
            # Di mode LSP tanpa path fisik, jangan error import hilang
            self._define(alias, "semua", False, False)
            return
        resolved, _cands = resolve_import_path(
            stmt.path, self._current_dir())
        if resolved is None:
            if self.strict:
                self._error(
                    f"File import/paket tidak ditemukan: '{stmt.path}'",
                    stmt, len(stmt.path))
            self._define(alias, "semua", False, False)
            return
        if resolved in self._import_cache:
            mod = self._import_cache[resolved]
            self.modules[alias] = mod
            self._define(alias, f"modul:{alias}", False, False)
            return
        if resolved in self._import_stack:
            self._define(alias, "semua", False, False)
            return
        self._import_stack.add(resolved)
        try:
            text = resolved.read_text(encoding="utf-8-sig")
            tokens = Lexer(text, str(resolved)).tokenize()
            sub_prog = Parser(tokens, str(resolved), text).parse()
            sub_tc = TypeChecker(
                filename=str(resolved), source=text,
                strict=False, source_path=resolved)
            sub_tc._import_cache = self._import_cache
            sub_tc._import_stack = self._import_stack
            sub_tc._collect_top_level(sub_prog)
            mod = _ModuleInfo(name=alias)
            for fname, sig in sub_tc.funcs.items():
                mod.funcs[fname] = sig
            for cname, cinfo in sub_tc.classes.items():
                if cinfo.parent and cinfo.parent_info is None:
                    cinfo.parent_info = sub_tc._lookup_class(cinfo.parent)
                mod.classes[cname] = cinfo
            for s in sub_prog.statements:
                if isinstance(s, ast.LetDecl):
                    mod.vars[s.name] = sub_tc.norm_type(s.type_name, s) \
                        if s.type_name else "semua"
            self._import_cache[resolved] = mod
            self.modules[alias] = mod
            self._define(alias, f"modul:{alias}", False, False)
        except Exception:
            self._define(alias, "semua", False, False)
        finally:
            self._import_stack.discard(resolved)

    # -------------------------------------------------------- collection
    def _collect_ini_fields(self, block_or_node, fields: Dict[str, str],
                            local_types: Dict[str, str]):
        """Indeks penugasan `ini.<field> = ...` di metode kelas (OOP idiomatik)."""
        if block_or_node is None:
            return
        if isinstance(block_or_node, ast.Block):
            for st in block_or_node.statements:
                self._collect_ini_fields(st, fields, local_types)
        elif isinstance(block_or_node, ast.ExprStmt):
            self._collect_ini_fields(block_or_node.expr, fields, local_types)
        elif isinstance(block_or_node, ast.AssignExpr):
            if isinstance(block_or_node.target, ast.Dot) \
                    and isinstance(block_or_node.target.obj, ast.Var) \
                    and block_or_node.target.obj.name == "ini":
                fname = block_or_node.target.name
                inferred = self._quick_expr_type(
                    block_or_node.value, local_types)
                if fname not in fields or fields[fname] == "semua":
                    fields[fname] = inferred
        elif isinstance(block_or_node, ast.IfStmt):
            self._collect_ini_fields(block_or_node.then_block, fields, local_types)
            self._collect_ini_fields(block_or_node.else_branch, fields, local_types)
        elif isinstance(block_or_node, (ast.WhileStmt, ast.RepeatStmt,
                                        ast.ForInStmt, ast.ForStmt,
                                        ast.ForRangeStmt)):
            self._collect_ini_fields(block_or_node.body, fields, local_types)
        elif isinstance(block_or_node, ast.TryStmt):
            self._collect_ini_fields(block_or_node.body, fields, local_types)
            self._collect_ini_fields(block_or_node.catch_body, fields, local_types)
        elif isinstance(block_or_node, ast.MatchExpr):
            for arm in block_or_node.arms:
                self._collect_ini_fields(arm.body, fields, local_types)

    def _quick_expr_type(self, expr, local_types: Dict[str, str]) -> str:
        if isinstance(expr, ast.Literal):
            v = expr.value
            if v is None:
                return "kosong"
            if isinstance(v, bool):
                return "logika"
            if isinstance(v, int):
                return "bulat"
            if isinstance(v, float):
                return "pecahan"
            if isinstance(v, str):
                return "teks"
        if isinstance(expr, ast.Var):
            return local_types.get(expr.name, "semua")
        if isinstance(expr, ast.ListLiteral):
            return "daftar"
        if isinstance(expr, ast.MapLiteral):
            return "objek"
        return "semua"

    def _collect_return_exprs(self, node, out):
        if node is None or isinstance(node, (ast.Lambda, ast.FnDecl)):
            return
        if isinstance(node, ast.ReturnStmt):
            out.append(node.value)
            return
        if isinstance(node, ast.Block):
            for st in node.statements:
                self._collect_return_exprs(st, out)
        elif isinstance(node, ast.ExprStmt):
            if isinstance(node.expr, ast.MatchExpr):
                for arm in node.expr.arms:
                    if arm.body_is_block:
                        self._collect_return_exprs(arm.body, out)
        elif isinstance(node, ast.IfStmt):
            self._collect_return_exprs(node.then_block, out)
            self._collect_return_exprs(node.else_branch, out)
        elif isinstance(node, (ast.WhileStmt, ast.RepeatStmt,
                               ast.ForInStmt, ast.ForStmt, ast.ForRangeStmt,
                               ast.IzinBlockStmt, ast.KompilasiStmt)):
            self._collect_return_exprs(node.body, out)
        elif isinstance(node, ast.TryStmt):
            self._collect_return_exprs(node.body, out)
            self._collect_return_exprs(node.catch_body, out)

    def _infer_unannotated_return(self, node, pt: Dict[str, str]) -> Optional[str]:
        if isinstance(node, ast.Lambda) and not node.body_is_block:
            t = self._quick_expr_type(node.body, pt)
            return t if t != "semua" else None
        body = getattr(node, "body", None)
        if not isinstance(body, ast.Block) or not self._has_guaranteed_return(body):
            return None
        rets = []
        self._collect_return_exprs(body, rets)
        if not rets:
            return None
        rtypes = [
            "kosong" if r is None else self._quick_expr_type(r, pt)
            for r in rets
        ]
        unified = self._unify_types(rtypes)
        return unified if unified != "semua" else None

    def _build_fn_sig(self, node) -> _FnSig:
        raw_pt = getattr(node, "param_types", None) or {}
        pt = {pname: self.norm_type(tname, node)
              for pname, tname in raw_pt.items() if tname}
        raw_rt = getattr(node, "return_type", None)
        rt = self.norm_type(raw_rt, node) if raw_rt else "semua"
        inferred_rt = self._infer_unannotated_return(node, pt) \
            if rt == "semua" else None
        return _FnSig(
            name=getattr(node, "name", "<anonim>") or "<anonim>",
            params=node.params,
            param_types=pt,
            return_type=rt,
            is_async=getattr(node, "is_async", False),
            inferred_return_type=inferred_rt,
        )

    def _collect_top_level(self, program: ast.Program):
        self.scopes = [{}]
        for name in _builtin_global_names():
            btype = "pecahan" if name in ("PI", "E") else "semua"
            self._define(name, btype, name in ("PI", "E"), False)

        # Pass 0: impor & kelas names dulu agar anotasi kelas forward-ref valid
        for stmt in program.statements:
            if isinstance(stmt, ast.ImportStmt):
                self._load_import(stmt)
        for stmt in program.statements:
            if isinstance(stmt, ast.ClassDecl):
                self.classes[stmt.name] = _ClassInfo(
                    name=stmt.name, parent=stmt.parent)
                self._define(stmt.name, f"kelas_ctor:{stmt.name}", False, False)
            elif isinstance(stmt, ast.TraitDecl):
                self.traits[stmt.name] = _TraitInfo(
                    name=stmt.name, type_params=list(stmt.type_params))
                self._define(stmt.name, f"sifat:{stmt.name}", False, False)

        # Pass 1: isi detail kelas, sifat, terapkan, & fungsi top-level
        for stmt in program.statements:
            if isinstance(stmt, ast.TraitDecl):
                tinfo = self.traits[stmt.name]
                saved_tp = set(self.active_type_params)
                self.active_type_params.update(stmt.type_params)
                try:
                    for m in stmt.methods:
                        ptypes = {k: self.norm_type(v, m) for k, v in m.param_types.items()}
                        rtype = self.norm_type(m.return_type, m) if m.return_type else "semua"
                        sig = _FnSig(m.name, m.params, ptypes, rtype, m.is_async)
                        tinfo.methods[m.name] = (sig, m.default_body is not None)
                finally:
                    self.active_type_params = saved_tp
            elif isinstance(stmt, ast.ClassDecl):
                cinfo = self.classes[stmt.name]
                saved_tp = set(self.active_type_params)
                self.active_type_params.update(getattr(stmt, "type_params", []))
                try:
                    if cinfo.parent:
                        cinfo.parent_info = self._lookup_class(cinfo.parent)
                    for f in stmt.fields:
                        if f.type_name:
                            ft = self.norm_type(f.type_name, f)
                        else:
                            inferred = self._quick_expr_type(f.value, {})
                            ft = "semua" if inferred == "kosong" else inferred
                        cinfo.fields[f.name] = ft
                    for m in stmt.methods:
                        msig = self._build_fn_sig(m)
                        cinfo.methods[m.name] = msig
                        self._collect_ini_fields(m.body, cinfo.fields, msig.param_types)
                finally:
                    self.active_type_params = saved_tp
            elif isinstance(stmt, ast.FnDecl):
                saved_tp = set(self.active_type_params)
                self.active_type_params.update(getattr(stmt, "type_params", []))
                try:
                    sig = self._build_fn_sig(stmt)
                finally:
                    self.active_type_params = saved_tp
                self.funcs[stmt.name] = sig
                self._define(stmt.name, "tugas", False, False)
            elif isinstance(stmt, ast.ViewDecl):
                sig = _FnSig(stmt.name, stmt.params, {}, "teks", False)
                self.funcs[stmt.name] = sig
                self._define(stmt.name, "tugas", False, False)
            elif isinstance(stmt, (ast.ComponentDecl, ast.ModuleDecl)):
                self._define(stmt.name, "semua", False, False)

        # Pass 1b: terapkan sifat/metode ke kelas target & validasi kelengkapan sifat
        for stmt in program.statements:
            if isinstance(stmt, ast.ImplDecl):
                cinfo = self._lookup_class(stmt.target_name)
                if cinfo is None:
                    self._error(
                        f"Target '{stmt.target_name}' pada blok 'terapkan' bukan kelas yang dikenal",
                        stmt, len(stmt.target_name))
                    continue
                saved_tp = set(self.active_type_params)
                self.active_type_params.update(getattr(stmt, "type_params", []))
                try:
                    impl_names = set()
                    for m in stmt.methods:
                        msig = self._build_fn_sig(m)
                        cinfo.methods[m.name] = msig
                        impl_names.add(m.name)
                        self._collect_ini_fields(m.body, cinfo.fields, msig.param_types)
                    if stmt.trait_name:
                        tinfo = self.traits.get(stmt.trait_name)
                        if tinfo is None:
                            self._error(
                                f"Sifat '{stmt.trait_name}' tidak ditemukan",
                                stmt, len(stmt.trait_name))
                        else:
                            for mname, (tsig, has_default) in tinfo.methods.items():
                                if mname not in cinfo.methods:
                                    if has_default:
                                        cinfo.methods[mname] = tsig
                                    else:
                                        self._error(
                                            f"Kelas '{stmt.target_name}' belum mengimplementasikan metode wajib '{mname}' dari sifat '{stmt.trait_name}'",
                                            stmt, len(stmt.target_name))
                                else:
                                    csig = cinfo.methods[mname]
                                    if csig.required > tsig.max_args or csig.max_args < tsig.required:
                                        self._error(
                                            f"Jumlah parameter metode '{mname}' pada '{stmt.target_name}' tidak cocok dengan sifat '{stmt.trait_name}'",
                                            stmt, len(mname))
                            self.class_traits.setdefault(stmt.target_name, set()).add(stmt.trait_name)
                finally:
                    self.active_type_params = saved_tp

    # ------------------------------------------------------------ public
    def check(self, program: ast.Program) -> List[TypeDiagnostic]:
        self._collect_top_level(program)
        for stmt in program.statements:
            self._check_stmt(stmt)
        return self.diagnostics

    # -------------------------------------------------------- statements
    def _is_match_exhaustive(self, match_expr: ast.MatchExpr,
                             subj_type: str = "semua") -> bool:
        for arm in match_expr.arms:
            if arm.guard is not None:
                continue
            if arm.is_default or any(
                    p.kind in ("wildcard", "bind") for p in arm.patterns):
                return True
        if subj_type == "logika":
            seen_bools = set()
            for arm in match_expr.arms:
                if arm.guard is not None:
                    continue
                for p in arm.patterns:
                    if p.kind == "literal" and isinstance(p.value, ast.Literal) \
                            and isinstance(p.value.value, bool):
                        seen_bools.add(p.value.value)
            if True in seen_bools and False in seen_bools:
                return True
        return False

    def _has_guaranteed_return(self, block: ast.Block) -> bool:
        for st in block.statements:
            if isinstance(st, ast.ReturnStmt):
                return True
            if isinstance(st, ast.IfStmt) and st.else_branch is not None:
                then_ret = self._has_guaranteed_return(st.then_block)
                else_ret = self._has_guaranteed_return(st.else_branch) \
                    if isinstance(st.else_branch, ast.Block) else \
                    self._has_guaranteed_return(ast.Block([st.else_branch]))
                if then_ret and else_ret:
                    return True
            if isinstance(st, ast.TryStmt):
                if self._has_guaranteed_return(st.body) \
                        and self._has_guaranteed_return(st.catch_body):
                    return True
            if isinstance(st, ast.ExprStmt) and isinstance(st.expr, ast.MatchExpr):
                m = st.expr
                if m.arms and self._is_match_exhaustive(m) and all(
                        arm.body_is_block and self._has_guaranteed_return(arm.body)
                        for arm in m.arms):
                    return True
        return False

    def _check_block(self, block: ast.Block):
        self.scopes.append({})
        try:
            for st in block.statements:
                self._check_stmt(st)
        finally:
            self.scopes.pop()

    def _check_fn_body(self, node, sig: _FnSig, owner_cls: Optional[_ClassInfo] = None):
        saved_ret = self.current_return_type
        saved_cls = self.current_class
        self.current_return_type = sig.return_type
        self.current_class = owner_cls
        self.scopes.append({})
        try:
            if owner_cls is not None:
                self._define("ini", f"kelas:{owner_cls.name}", True, True)
                if owner_cls.parent:
                    self._define("induk", f"induk:{owner_cls.parent}", True, True)
            for pname, default in node.params:
                ptype = sig.param_types.get(pname, "semua")
                if default is not None:
                    dt = self._check_expr(default)
                    if ptype != "semua" and not self.is_assignable(ptype, dt):
                        self._error(
                            f"Nilai default parameter '{pname}' tidak cocok: "
                            f"diharapkan {self._display_type(ptype)}, "
                            f"mendapat {self._display_type(dt)}", default)
                self._define(pname, ptype, False, ptype != "semua")
            if getattr(node, "syarat", None) is not None:
                self._check_expr(node.syarat)
            if isinstance(node, ast.Lambda) and not node.body_is_block:
                bt = self._check_expr(node.body)
                if sig.return_type != "semua" and not self.is_assignable(sig.return_type, bt):
                    self._error(
                        f"Tipe nilai kembalikan tidak cocok: diharapkan "
                        f"{self._display_type(sig.return_type)}, "
                        f"mendapat {self._display_type(bt)}", node.body)
            else:
                for st in node.body.statements:
                    self._check_stmt(st)
                if sig.return_type not in ("semua", "kosong") \
                        and not self._has_guaranteed_return(node.body):
                    self._error(
                        f"Fungsi '{sig.name}' mendeklarasikan kembalikan "
                        f"'{self._display_type(sig.return_type)}' tetapi "
                        f"tidak semua jalur mengembalikan nilai", node)
            if getattr(node, "jamin", None) is not None:
                self._define("hasil", sig.return_type, False, False)
                self._check_expr(node.jamin)
        finally:
            self.scopes.pop()
            self.current_return_type = saved_ret
            self.current_class = saved_cls

    def _check_match_exhaustiveness(self, match_expr: ast.MatchExpr,
                                    target_type: str, node):
        if not self.strict:
            return
        if target_type in ("semua", "kosong"):
            return
        subj_t = self._quick_expr_type(match_expr.subject, {})
        if isinstance(match_expr.subject, ast.Var):
            found = self._lookup(match_expr.subject.name)
            if found is not None:
                subj_t = found[0]
        if not self._is_match_exhaustive(match_expr, subj_t):
            self._error(
                f"Ekspresi 'cocokkan' belum lengkap (tambahkan cabang "
                f"'lainnya => ...' atau 'pola _ => ...') untuk target "
                f"bertipe '{self._display_type(target_type)}'",
                node)

    def _check_stmt(self, node):
        if isinstance(node, ast.LetDecl):
            declared = self.norm_type(node.type_name, node) \
                if node.type_name else "semua"
            locked = bool(node.type_name and declared != "semua")
            tracked_type = declared
            if node.value is not None:
                if isinstance(node.value, ast.MatchExpr) and locked:
                    self._check_match_exhaustiveness(node.value, declared, node.value)
                val_type = self._check_expr(node.value)
                if locked and not self.is_assignable(declared, val_type):
                    self._error(
                        f"Tipe tidak cocok untuk '{node.name}': diharapkan "
                        f"{self._display_type(declared)}, mendapat "
                        f"{self._display_type(val_type)}",
                        node, len(node.name))
                elif not locked and val_type.startswith("kelas:"):
                    tracked_type = val_type
            elif locked and not self.is_assignable(declared, "kosong"):
                self._error(
                    f"Variabel bertipe '{self._display_type(declared)}' "
                    f"('{node.name}') harus diberi nilai awal",
                    node, len(node.name))
            self._define(node.name, tracked_type, node.is_const, locked)
        elif isinstance(node, ast.ExprStmt):
            self._check_expr(node.expr)
        elif isinstance(node, ast.Block):
            self._check_block(node)
        elif isinstance(node, ast.FnDecl):
            sig = self.funcs.get(node.name) or self._build_fn_sig(node)
            if len(self.scopes) > 1:
                self._define(node.name, "tugas", False, False)
            self._check_fn_body(node, sig, owner_cls=None)
        elif isinstance(node, ast.ViewDecl):
            self.scopes.append({})
            try:
                for pname, default in node.params:
                    if default is not None:
                        self._check_expr(default)
                    self._define(pname, "semua", False, False)
                for st in node.body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.ClassDecl):
            cinfo = self.classes.get(node.name)
            if cinfo is None:
                cinfo = _ClassInfo(
                    name=node.name, parent=node.parent,
                    parent_info=self._lookup_class(node.parent) if node.parent else None)
                self.classes[node.name] = cinfo
                self._define(node.name, f"kelas_ctor:{node.name}", False, False)
                for f in node.fields:
                    if f.type_name:
                        ft = self.norm_type(f.type_name, f)
                    else:
                        inf = self._quick_expr_type(f.value, {})
                        ft = "semua" if inf == "kosong" else inf
                    cinfo.fields[f.name] = ft
                for m in node.methods:
                    msig = self._build_fn_sig(m)
                    cinfo.methods[m.name] = msig
                    self._collect_ini_fields(m.body, cinfo.fields, msig.param_types)
            if node.parent and self._lookup_class(node.parent) is None:
                if self.strict or "." not in node.parent:
                    self._error(
                        f"Kelas induk '{node.parent}' tidak ditemukan",
                        node, len(node.parent))
            for f in node.fields:
                ft = cinfo.fields.get(f.name, "semua")
                if f.value is not None:
                    vt = self._check_expr(f.value)
                    if f.type_name and ft != "semua" \
                            and not self.is_assignable(ft, vt):
                        self._error(
                            f"Field '{f.name}' pada kelas '{node.name}': "
                            f"diharapkan {self._display_type(ft)}, "
                            f"mendapat {self._display_type(vt)}", f)
                elif f.type_name and ft not in ("semua", "kosong") and not ft.startswith("tparam:"):
                    self._error(
                        f"Field '{f.name}' pada kelas '{node.name}' bertipe "
                        f"'{self._display_type(ft)}' harus diberi nilai awal", f)
            saved_tp = set(self.active_type_params)
            self.active_type_params.update(getattr(node, "type_params", []))
            try:
                for m in node.methods:
                    msig = cinfo.methods.get(m.name) or self._build_fn_sig(m)
                    self._check_fn_body(m, msig, owner_cls=cinfo)
            finally:
                self.active_type_params = saved_tp
        elif isinstance(node, ast.TraitDecl):
            saved_tp = set(self.active_type_params)
            self.active_type_params.update(getattr(node, "type_params", []))
            try:
                for m in node.methods:
                    if m.default_body is not None:
                        ptypes = {k: self.norm_type(v, m) for k, v in m.param_types.items()}
                        rtype = self.norm_type(m.return_type, m) if m.return_type else "semua"
                        sig = _FnSig(m.name, m.params, ptypes, rtype, m.is_async)
                        dummy_fn = ast.FnDecl(name=m.name, params=m.params, body=m.default_body,
                                              param_types=m.param_types, return_type=m.return_type,
                                              line=m.line, col=m.col)
                        self._check_fn_body(dummy_fn, sig, owner_cls=None)
            finally:
                self.active_type_params = saved_tp
        elif isinstance(node, ast.ImplDecl):
            cinfo = self._lookup_class(node.target_name)
            if cinfo is not None:
                saved_tp = set(self.active_type_params)
                self.active_type_params.update(getattr(node, "type_params", []))
                try:
                    for m in node.methods:
                        msig = cinfo.methods.get(m.name) or self._build_fn_sig(m)
                        self._check_fn_body(m, msig, owner_cls=cinfo)
                finally:
                    self.active_type_params = saved_tp
        elif isinstance(node, (ast.ComponentDecl, ast.ModuleDecl)):
            self.scopes.append({})
            try:
                for st in node.body.statements:
                    if isinstance(st, ast.FnDecl):
                        self._define(st.name, "tugas", False, False)
                for st in node.body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.ImportStmt):
            pass  # sudah diproses di _collect_top_level
        elif isinstance(node, ast.IfStmt):
            self._check_expr(node.condition)
            self._check_block(node.then_block)
            if isinstance(node.else_branch, ast.Block):
                self._check_block(node.else_branch)
            elif node.else_branch is not None:
                self._check_stmt(node.else_branch)
        elif isinstance(node, ast.WhileStmt):
            self._check_expr(node.condition)
            self._check_block(node.body)
        elif isinstance(node, ast.RepeatStmt):
            ct = self._check_expr(node.count)
            if ct != "semua" and not _is_numeric(ct):
                self._error(
                    f"Jumlah 'ulangi' harus angka, mendapat "
                    f"{self._display_type(ct)}", node.count)
            self._check_block(node.body)
        elif isinstance(node, ast.ForInStmt):
            self._check_expr(node.iterable)
            self.scopes.append({})
            try:
                self._define(node.var_name, "semua", False, False)
                for st in node.body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.ForRangeStmt):
            st_t = self._check_expr(node.start)
            en_t = self._check_expr(node.end)
            if st_t != "semua" and not _is_numeric(st_t):
                self._error(
                    f"Batas awal 'hitung/untuk' harus angka, mendapat "
                    f"{self._display_type(st_t)}", node.start)
            if en_t != "semua" and not _is_numeric(en_t):
                self._error(
                    f"Batas akhir 'hitung/untuk' harus angka, mendapat "
                    f"{self._display_type(en_t)}", node.end)
            if node.step is not None:
                sp_t = self._check_expr(node.step)
                if sp_t != "semua" and not _is_numeric(sp_t):
                    self._error(
                        f"Nilai 'langkah' harus angka, mendapat "
                        f"{self._display_type(sp_t)}", node.step)
            self.scopes.append({})
            try:
                self._define(node.var_name, "bulat", False, False)
                for st in node.body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.ForStmt):
            self.scopes.append({})
            try:
                if node.init is not None:
                    self._check_stmt(node.init)
                if node.condition is not None:
                    self._check_expr(node.condition)
                if node.step is not None:
                    self._check_expr(node.step)
                for st in node.body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.TryStmt):
            self._check_block(node.body)
            self.scopes.append({})
            try:
                if node.catch_var:
                    self._define(node.catch_var, "teks", False, False)
                for st in node.catch_body.statements:
                    self._check_stmt(st)
            finally:
                self.scopes.pop()
        elif isinstance(node, ast.ReturnStmt):
            if node.value is not None:
                if isinstance(node.value, ast.MatchExpr) \
                        and self.current_return_type not in (None, "semua", "kosong"):
                    self._check_match_exhaustiveness(
                        node.value, self.current_return_type, node.value)
                rt = self._check_expr(node.value)
            else:
                rt = "kosong"
            if self.current_return_type and self.current_return_type != "semua":
                if not self.is_assignable(self.current_return_type, rt):
                    self._error(
                        f"Tipe 'kembalikan' tidak cocok: diharapkan "
                        f"{self._display_type(self.current_return_type)}, "
                        f"mendapat {self._display_type(rt)}", node)
        elif isinstance(node, (ast.BackgroundStmt, ast.IzinBlockStmt)):
            self._check_block(node.body)
        elif isinstance(node, ast.KompilasiStmt):
            for st in node.body.statements:
                self._check_stmt(st)

    # -------------------------------------------------------- expressions
    def _lookup_class_field(self, cinfo: _ClassInfo, member: str) -> Optional[str]:
        cur = cinfo
        seen = set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            if member in cur.fields:
                return cur.fields[member]
            cur = cur.parent_info or (
                self._lookup_class(cur.parent) if cur.parent else None)
        return None

    def _lookup_class_method(self, cinfo: _ClassInfo, member: str) -> Optional[_FnSig]:
        cur = cinfo
        seen = set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            if member in cur.methods:
                return cur.methods[member]
            cur = cur.parent_info or (
                self._lookup_class(cur.parent) if cur.parent else None)
        return None

    def _lookup_class_ctor(self, cinfo: _ClassInfo) -> Optional[_FnSig]:
        for cname in ("baru", "init", "constructor"):
            ctor = self._lookup_class_method(cinfo, cname)
            if ctor is not None:
                return ctor
        return None

    def _check_call_sig(self, sig: _FnSig, args: List[ast.Node], node) -> str:
        if len(args) < sig.required:
            self._error(
                f"Fungsi '{sig.name}' membutuhkan minimal {sig.required} "
                f"argumen, diberikan {len(args)}", node)
        elif len(args) > sig.max_args:
            self._error(
                f"Fungsi '{sig.name}' menerima maksimal {sig.max_args} "
                f"argumen, diberikan {len(args)}", node)
        for idx, arg in enumerate(args):
            at = self._check_expr(arg)
            if idx < len(sig.params):
                pname = sig.params[idx][0]
                expected = sig.param_types.get(pname, "semua")
                if expected != "semua" and not self.is_assignable(expected, at):
                    self._error(
                        f"Tipe argumen '{pname}' pada '{sig.name}' tidak cocok: "
                        f"diharapkan {self._display_type(expected)}, "
                        f"mendapat {self._display_type(at)}", arg)
        eff_ret = sig.return_type
        if eff_ret == "semua" and sig.inferred_return_type:
            eff_ret = sig.inferred_return_type
        if sig.is_async:
            return f"task:{eff_ret}"
        return eff_ret

    def _check_binary_types(self, op: str, lt: str, rt: str, node) -> str:
        if op == "??":
            if lt == "kosong":
                return rt
            return lt[:-1] if lt.endswith("?") else lt
        if op in ("&&", "||", "==", "!=", "in"):
            return "logika"
        if op in ("&", "|", "^", "<<", ">>", "+%", "-%", "*%"):
            if lt != "semua" and lt != "bulat":
                self._error(
                    f"Operator '{op}' membutuhkan bulat, mendapat "
                    f"{self._display_type(lt)}", node)
            if rt != "semua" and rt != "bulat":
                self._error(
                    f"Operator '{op}' membutuhkan bulat, mendapat "
                    f"{self._display_type(rt)}", node)
            return "bulat"
        if op in ("<", "<=", ">", ">="):
            if lt != "semua" and rt != "semua":
                if not ((_is_numeric(lt) and _is_numeric(rt))
                        or (lt == "teks" and rt == "teks")):
                    self._error(
                        f"Operator '{op}' tidak mendukung tipe "
                        f"{self._display_type(lt)} dan "
                        f"{self._display_type(rt)}", node)
            return "logika"
        if op == "+":
            if lt == "teks" or rt == "teks":
                return "teks"
            if lt == "daftar" and rt == "daftar":
                return "daftar"
            if lt == "bulat" and rt == "bulat":
                return "bulat"
            if _is_numeric(lt) and _is_numeric(rt):
                return "pecahan" if ("pecahan" in (lt, rt)) else "angka"
            if lt != "semua" and rt != "semua":
                self._error(
                    f"Operator '+' tidak mendukung tipe "
                    f"{self._display_type(lt)} dan "
                    f"{self._display_type(rt)}", node)
            return "semua"
        if op == "*":
            if (lt == "teks" and rt == "bulat") \
                    or (lt == "bulat" and rt == "teks"):
                return "teks"
            if (lt == "daftar" and rt == "bulat") \
                    or (lt == "bulat" and rt == "daftar"):
                return "daftar"
            if lt == "bulat" and rt == "bulat":
                return "bulat"
            if _is_numeric(lt) and _is_numeric(rt):
                return "pecahan" if ("pecahan" in (lt, rt)) else "angka"
            if lt != "semua" and rt != "semua":
                self._error(
                    f"Operator '*' tidak mendukung tipe "
                    f"{self._display_type(lt)} dan "
                    f"{self._display_type(rt)}", node)
            return "semua"
        if op in ("-", "%", "**"):
            if lt == "bulat" and rt == "bulat":
                return "bulat" if op != "**" else "angka"
            if _is_numeric(lt) and _is_numeric(rt):
                return "pecahan" if ("pecahan" in (lt, rt)) else "angka"
            if lt != "semua" and rt != "semua":
                self._error(
                    f"Operator '{op}' membutuhkan angka, mendapat "
                    f"{self._display_type(lt)} dan "
                    f"{self._display_type(rt)}", node)
            return "semua"
        if op == "/":
            if lt != "semua" and rt != "semua" \
                    and not (_is_numeric(lt) and _is_numeric(rt)):
                self._error(
                    f"Operator '/' membutuhkan angka, mendapat "
                    f"{self._display_type(lt)} dan "
                    f"{self._display_type(rt)}", node)
                return "semua"
            return "pecahan"
        return "semua"

    def _check_expr(self, node) -> str:
        if node is None:
            return "kosong"
        if isinstance(node, ast.Literal):
            v = node.value
            if v is None:
                return "kosong"
            if isinstance(v, bool):
                return "logika"
            if isinstance(v, int):
                return "bulat"
            if isinstance(v, float):
                return "pecahan"
            if isinstance(v, str):
                return "teks"
            return "semua"
        if isinstance(node, ast.Var):
            found = self._lookup(node.name)
            if found is not None:
                return found[0]
            if self.in_client and node.name in _CLIENT_RUNTIME_NAMES:
                return "semua"
            if node.name in ("ini", "induk", "hasil"):
                return "semua"
            self._error(
                f"Variabel '{node.name}' belum dideklarasikan",
                node, len(node.name))
            return "semua"
        if isinstance(node, ast.ListLiteral):
            for el in node.elements:
                self._check_expr(el)
            return "daftar"
        if isinstance(node, ast.MapLiteral):
            for k, v in node.pairs:
                if k is not None:
                    self._check_expr(k)
                self._check_expr(v)
            return "objek"
        if isinstance(node, ast.Spread):
            self._check_expr(node.expr)
            return "semua"
        if isinstance(node, ast.Ternary):
            self._check_expr(node.condition)
            t1 = self._check_expr(node.then_expr)
            t2 = self._check_expr(node.else_expr)
            return self._unify_types([t1, t2])
        if isinstance(node, ast.ClientBlock):
            saved = self.in_client
            self.in_client = True
            try:
                self._check_block(node.body)
            finally:
                self.in_client = saved
            return "teks"
        if isinstance(node, ast.Unary):
            ot = self._check_expr(node.operand)
            if node.op == "!":
                return "logika"
            if node.op == "~":
                if ot != "semua" and ot != "bulat":
                    self._error(
                        f"Operator unary '~' membutuhkan bulat, "
                        f"mendapat {self._display_type(ot)}", node)
                    return "semua"
                return "bulat"
            if node.op in ("-", "+"):
                if ot != "semua" and not _is_numeric(ot):
                    self._error(
                        f"Operator unary '{node.op}' membutuhkan angka, "
                        f"mendapat {self._display_type(ot)}", node)
                    return "semua"
                return ot
            return "semua"
        if isinstance(node, ast.Binary):
            lt = self._check_expr(node.left)
            rt = self._check_expr(node.right)
            return self._check_binary_types(node.op, lt, rt, node)
        if isinstance(node, ast.AssignExpr):
            if isinstance(node.target, ast.Var):
                found = self._lookup(node.target.name)
                if found is None:
                    if not (self.in_client and node.target.name in _CLIENT_RUNTIME_NAMES):
                        self._error(
                            f"Variabel '{node.target.name}' belum dideklarasikan",
                            node.target, len(node.target.name))
                    return self._check_expr(node.value)
                decl_type, is_const, locked = found
                if is_const:
                    self._error(
                        f"Tidak dapat mengubah konstanta '{node.target.name}'",
                        node.target, len(node.target.name))
                if isinstance(node.value, ast.MatchExpr) and locked:
                    self._check_match_exhaustiveness(
                        node.value, decl_type, node.value)
                val_type = self._check_expr(node.value)
                if node.op == "=":
                    if locked and not self.is_assignable(decl_type, val_type):
                        self._error(
                            f"Tipe penugasan ulang '{node.target.name}' tidak "
                            f"cocok: diharapkan {self._display_type(decl_type)}, "
                            f"mendapat {self._display_type(val_type)}",
                            node, len(node.target.name))
                else:
                    # Compound assignment (+=, -=, ...) tanpa mengecek ulang node.value
                    base_op = node.op[:-1]
                    res_t = self._check_binary_types(base_op, decl_type, val_type, node)
                    if locked and not self.is_assignable(decl_type, res_t):
                        self._error(
                            f"Hasil '{node.op}' pada '{node.target.name}' "
                            f"tidak cocok dengan tipe "
                            f"{self._display_type(decl_type)}", node)
                if not locked:
                    new_t = val_type if val_type.startswith("kelas:") else "semua"
                    for scope in reversed(self.scopes):
                        if node.target.name in scope:
                            scope[node.target.name] = (new_t, is_const, False)
                            break
                return decl_type if locked else val_type
            if isinstance(node.target, ast.Dot):
                # Penulisan atribut eksternal pada objek diperbolehkan dinamis
                self._check_expr(node.target.obj)
                return self._check_expr(node.value)
            if isinstance(node.target, ast.Index):
                self._check_expr(node.target.obj)
                self._check_expr(node.target.index)
                return self._check_expr(node.value)
            return self._check_expr(node.value)
        if isinstance(node, ast.UpdateExpr):
            if isinstance(node.target, ast.Var):
                found = self._lookup(node.target.name)
                if found is None:
                    self._error(
                        f"Variabel '{node.target.name}' belum dideklarasikan",
                        node.target, len(node.target.name))
                    return "semua"
                decl_type, is_const, _locked = found
                if is_const:
                    self._error(
                        f"Tidak dapat mengubah konstanta '{node.target.name}'",
                        node.target, len(node.target.name))
                if decl_type != "semua" and not _is_numeric(decl_type):
                    self._error(
                        f"Operator '{node.op}' membutuhkan angka, mendapat "
                        f"{self._display_type(decl_type)}", node)
                return decl_type
            return self._check_expr(node.target)
        if isinstance(node, ast.Index):
            self._check_expr(node.obj)
            self._check_expr(node.index)
            return "semua"
        if isinstance(node, ast.Dot):
            obj_type = self._check_expr(node.obj)
            if obj_type.startswith("modul:"):
                mod_name = obj_type[6:]
                mod = self.modules.get(mod_name)
                if mod is not None:
                    if node.name in mod.classes:
                        return f"kelas_ctor:{mod_name}.{node.name}"
                    if node.name in mod.funcs:
                        return "tugas"
                    if node.name in mod.vars:
                        return mod.vars[node.name]
                return "semua"
            if obj_type.startswith("kelas:"):
                cinfo = self._lookup_class(obj_type)
                if cinfo is not None:
                    ft = self._lookup_class_field(cinfo, node.name)
                    if ft is not None:
                        return ft
                    msig = self._lookup_class_method(cinfo, node.name)
                    if msig is not None:
                        return "tugas"
                    self._error(
                        f"Anggota '{node.name}' tidak ditemukan pada kelas "
                        f"'{cinfo.name}'", node, len(node.name))
                return "semua"
            if obj_type.startswith("induk:"):
                cinfo = self._lookup_class(obj_type[6:])
                if cinfo is not None:
                    msig = self._lookup_class_method(cinfo, node.name)
                    if msig is not None:
                        return "tugas"
                    self._error(
                        f"Metode '{node.name}' tidak ditemukan pada kelas "
                        f"induk '{cinfo.name}'", node, len(node.name))
                return "semua"
            return "semua"
        if isinstance(node, ast.Call):
            callee = node.callee
            if isinstance(callee, ast.Var):
                name = callee.name
                found = self._lookup(name)
                if found is None:
                    if not (self.in_client and name in _CLIENT_RUNTIME_NAMES):
                        self._error(
                            f"Variabel '{name}' belum dideklarasikan",
                            callee, len(name))
                    for a in node.args:
                        self._check_expr(a)
                    return "semua"
                ctype = found[0]
                if ctype.startswith("kelas_ctor:"):
                    cls_name = ctype[11:]
                    cinfo = self._lookup_class(cls_name)
                    if cinfo is not None:
                        ctor = self._lookup_class_ctor(cinfo)
                        if ctor is not None:
                            self._check_call_sig(ctor, node.args, node)
                        else:
                            if node.args:
                                self._error(
                                    f"Kelas '{cinfo.name}' tidak memiliki konstruktor "
                                    f"'baru(...)' tetapi diberi {len(node.args)} argumen",
                                    node)
                            for a in node.args:
                                self._check_expr(a)
                    else:
                        for a in node.args:
                            self._check_expr(a)
                    return f"kelas:{cls_name}"
                if name in self.funcs:
                    return self._check_call_sig(self.funcs[name], node.args, node)
                for a in node.args:
                    self._check_expr(a)
                return _BUILTIN_RETURN_TYPES.get(name, "semua")
            if isinstance(callee, ast.Dot):
                obj_type = self._check_expr(callee.obj)
                if obj_type.startswith("modul:"):
                    mod_name = obj_type[6:]
                    mod = self.modules.get(mod_name)
                    if mod is not None:
                        if callee.name in mod.classes:
                            cinfo = mod.classes[callee.name]
                            ctor = self._lookup_class_ctor(cinfo)
                            if ctor is not None:
                                self._check_call_sig(ctor, node.args, node)
                            else:
                                if node.args:
                                    self._error(
                                        f"Kelas '{cinfo.name}' tidak memiliki konstruktor "
                                        f"'baru(...)' tetapi diberi {len(node.args)} argumen",
                                        node)
                                for a in node.args:
                                    self._check_expr(a)
                            return f"kelas:{mod_name}.{callee.name}"
                        if callee.name in mod.funcs:
                            return self._check_call_sig(
                                mod.funcs[callee.name], node.args, node)
                    for a in node.args:
                        self._check_expr(a)
                    return "semua"
                if obj_type.startswith("kelas:"):
                    cinfo = self._lookup_class(obj_type)
                    if cinfo is not None:
                        msig = self._lookup_class_method(cinfo, callee.name)
                        if msig is not None:
                            return self._check_call_sig(msig, node.args, node)
                        ft = self._lookup_class_field(cinfo, callee.name)
                        if ft is None:
                            self._error(
                                f"Metode '{callee.name}' tidak ditemukan pada "
                                f"kelas '{cinfo.name}'",
                                callee, len(callee.name))
                    for a in node.args:
                        self._check_expr(a)
                    return "semua"
                if obj_type.startswith("induk:"):
                    cinfo = self._lookup_class(obj_type[6:])
                    if cinfo is not None:
                        msig = self._lookup_class_method(cinfo, callee.name)
                        if msig is not None:
                            return self._check_call_sig(msig, node.args, node)
                        self._error(
                            f"Metode '{callee.name}' tidak ditemukan pada "
                            f"kelas induk '{cinfo.name}'",
                            callee, len(callee.name))
                    for a in node.args:
                        self._check_expr(a)
                    return "semua"
                for a in node.args:
                    self._check_expr(a)
                return "semua"
            self._check_expr(callee)
            for a in node.args:
                self._check_expr(a)
            return "semua"
        if isinstance(node, ast.Lambda):
            sig = self._build_fn_sig(node)
            self._check_fn_body(node, sig, owner_cls=self.current_class)
            return "tugas"
        if isinstance(node, ast.MatchExpr):
            subj_type = self._check_expr(node.subject)
            arm_types = []
            for arm in node.arms:
                self.scopes.append({})
                try:
                    for pat in arm.patterns:
                        if pat.kind == "literal":
                            lt = self._check_expr(pat.value)
                            if subj_type != "semua" and lt != "semua" \
                                    and not self.is_assignable(subj_type, lt) \
                                    and not self.is_assignable(lt, subj_type):
                                self._error(
                                    f"Pola bertipe '{self._display_type(lt)}' "
                                    f"tidak cocok dengan subjek bertipe "
                                    f"'{self._display_type(subj_type)}'", pat)
                        elif pat.kind == "range":
                            lo_t = self._check_expr(pat.value[0])
                            hi_t = self._check_expr(pat.value[1])
                            if (lo_t != "semua" and not _is_numeric(lo_t)) \
                                    or (hi_t != "semua" and not _is_numeric(hi_t)):
                                self._error(
                                    "Rentang pola '..' membutuhkan batas angka",
                                    pat)
                            if subj_type != "semua" and not _is_numeric(subj_type):
                                self._error(
                                    f"Pola rentang '..' tidak cocok untuk "
                                    f"subjek bertipe '{self._display_type(subj_type)}'",
                                    pat)
                        elif pat.kind == "bind":
                            self._define(
                                pat.value, subj_type, False,
                                subj_type != "semua")
                    if arm.guard is not None:
                        self._check_expr(arm.guard)
                    if not arm.body_is_block:
                        arm_types.append(self._check_expr(arm.body))
                    else:
                        stmts = arm.body.statements
                        last_t = "kosong"
                        for idx, st in enumerate(stmts):
                            if idx == len(stmts) - 1 \
                                    and isinstance(st, ast.ExprStmt):
                                last_t = self._check_expr(st.expr)
                            else:
                                self._check_stmt(st)
                        arm_types.append(last_t)
                finally:
                    self.scopes.pop()
            return self._unify_types(arm_types)
        if isinstance(node, ast.AwaitExpr):
            op_t = self._check_expr(node.operand)
            if op_t.startswith("task:"):
                return op_t[5:]
            return op_t
        if isinstance(node, ast.BackgroundExpr):
            self._check_block(node.body)
            return "task:semua"
        return "semua"


def check_program(program: ast.Program, filename: str = "<input>",
                  source: str = "", strict: bool = True,
                  source_path=None) -> List[TypeDiagnostic]:
    """Jalankan static type checking gradual pada AST Mohede."""
    tc = TypeChecker(filename=filename, source=source,
                     strict=strict, source_path=source_path)
    return tc.check(program)

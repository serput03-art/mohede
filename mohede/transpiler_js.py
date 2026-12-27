"""Transpiler Mohede 1.0 -> ES2022 JavaScript (untuk blok `klien { ... }`).

Mengompilasi AST Mohede menjadi kode JavaScript terisolasi (IIFE) dengan
micro-runtime reaktif (status/efek/pilih/saat/ambilJSON) agar logika browser
dapat ditulis 100% dalam sintaks Bahasa Indonesia Mohede.
"""

import json

from . import ast_nodes as ast

_JS_PRELUDE = """
var __mhdAktifEfek = null;
function __mhdStatus(awal) {
  var nilai = awal;
  var pendengar = new Set();
  return {
    ambil: function() {
      if (__mhdAktifEfek) pendengar.add(__mhdAktifEfek);
      return nilai;
    },
    atur: function(baru) {
      if (Object.is(nilai, baru)) return baru;
      nilai = baru;
      Array.from(pendengar).forEach(function(fn) { fn(); });
      return nilai;
    },
    ubah: function(fn) {
      return this.atur(fn(nilai));
    },
    pantau: function(fn) {
      pendengar.add(fn);
      return function() { pendengar.delete(fn); };
    }
  };
}
function __mhdEfek(fn) {
  function jalankan() {
    var prev = __mhdAktifEfek;
    __mhdAktifEfek = jalankan;
    try { fn(); } finally { __mhdAktifEfek = prev; }
  }
  jalankan();
  return jalankan;
}
function __mhdLen(x) {
  if (x == null) return 0;
  if (typeof x === 'string') return Array.from(x).length;
  if (typeof x.length === 'number') return x.length;
  if (typeof x === 'object') return Object.keys(x).length;
  return 0;
}
function __mhdSplit(x, sep) {
  if (sep === '') return Array.from(x);
  if (sep === undefined) return x.trim() ? x.trim().split(/\\s+/) : [];
  return x.split(sep);
}
function __mhdLogika(x) {
  if (Array.isArray(x)) return x.length !== 0;
  if (x && typeof x === 'object' && Object.getPrototypeOf(x) === Object.prototype)
    return Object.keys(x).length !== 0;
  return !!x;
}
function __mhdIn(item, wadah) {
  if (wadah == null) return false;
  if (Array.isArray(wadah) || typeof wadah === 'string') return wadah.indexOf(item) !== -1;
  if (typeof wadah === 'object') return Object.prototype.hasOwnProperty.call(wadah, item);
  return false;
}
var status = __mhdStatus;
var efek = __mhdEfek;
var panjang = __mhdLen;
var len = __mhdLen;
var teks = function(v) { return v == null ? '' : String(v); };
var str = teks;
var __mhdRange = function(a, b, s) {
  var start = (b === undefined) ? 0 : a;
  var stop = (b === undefined) ? a : b;
  var step = (s === undefined) ? 1 : s;
  if (step === 0) throw new Error('Langkah rentang tidak boleh 0');
  var out = [];
  for (var i = start; step > 0 ? i < stop : i > stop; i += step) out.push(i);
  return out;
};
var range = __mhdRange;
var rentang = __mhdRange;
var pilih = function(sel, akar) { return (akar || document).querySelector(sel); };
var pilihSemua = function(sel, akar) { return Array.prototype.slice.call((akar || document).querySelectorAll(sel)); };
var dengar = function(el, ev, fn, opts) {
  if (typeof el === 'string') {
    pilihSemua(el).forEach(function(node) { node.addEventListener(ev, fn, opts); });
    return;
  }
  if (el && el.addEventListener) el.addEventListener(ev, fn, opts);
};
var ambilJSON = function(url, opsiAtauCb, cb) {
  var opsi = (typeof opsiAtauCb === 'function') ? undefined : opsiAtauCb;
  var callback = (typeof opsiAtauCb === 'function') ? opsiAtauCb : cb;
  var p = fetch(url, opsi).then(function(r) { return r.json(); });
  if (typeof callback === 'function') p.then(callback);
  return p;
};
var waktuZona = function(tz, lokal) {
  try {
    return new Intl.DateTimeFormat(lokal || 'en-US', {
      timeZone: tz, hour: 'numeric', minute: '2-digit', hour12: true
    }).format(new Date());
  } catch (_) {
    return '10:45 AM';
  }
};
""".strip()

_BUILTIN_CALL_MAP = {
    "split": "__mhdSplit",
    "cetak": "console.log",
    "print": "console.log",
    "tampilkan": "console.log",
    "tulis": "console.log",
    "ucapkan": "console.log",
    "bilang": "console.log",
    "int": "Math.trunc",
    "float": "Number",
    "bool": "Boolean",
    "abs": "Math.abs",
    "floor": "Math.floor",
    "ceil": "Math.ceil",
    "round": "Math.round",
    "bulatkan": "Math.round",
    "sqrt": "Math.sqrt",
    "akar": "Math.sqrt",
    "min": "Math.min",
    "minimum": "Math.min",
    "max": "Math.max",
    "maksimum": "Math.max",
}


class _JSEmitter:
    def __init__(self, gim3d=False):
        self._repeat_id = 0
        self.gim3d = gim3d

    def _unsupported(self, node, fallback):
        if self.gim3d:
            from .transpiler import UnsupportedFeature
            raise UnsupportedFeature(f"{type(node).__name__} belum didukung di klien 3D", node)
        return fallback

    def emit_block_body(self, block, indent=2):
        lines = []
        for stmt in block.statements:
            lines.append(self.emit_stmt(stmt, indent))
        return "\n".join(lines)

    def emit_stmt(self, node, indent=2):
        pad = " " * indent
        if isinstance(node, ast.LetDecl):
            kw = "const" if node.is_const else "let"
            if node.value is None:
                return f"{pad}{kw} {node.name} = null;"
            return f"{pad}{kw} {node.name} = {self.emit_expr(node.value)};"
        if isinstance(node, ast.FnDecl):
            params = self._emit_params(node.params)
            body = self.emit_block_body(node.body, indent + 2)
            return f"{pad}function {node.name}({params}) {{\n{body}\n{pad}}}"
        if isinstance(node, ast.ExprStmt):
            return f"{pad}{self.emit_expr(node.expr)};"
        if isinstance(node, ast.Block):
            body = self.emit_block_body(node, indent + 2)
            return f"{pad}{{\n{body}\n{pad}}}"
        if isinstance(node, ast.IfStmt):
            cond = f"__mhdLogika({self.emit_expr(node.condition)})"
            then_s = self.emit_block_body(node.then_block, indent + 2)
            out = f"{pad}if ({cond}) {{\n{then_s}\n{pad}}}"
            if node.else_branch is not None:
                if isinstance(node.else_branch, ast.IfStmt):
                    sub = self.emit_stmt(node.else_branch, indent).lstrip()
                    out += f" else {sub}"
                else:
                    else_s = self.emit_block_body(node.else_branch, indent + 2)
                    out += f" else {{\n{else_s}\n{pad}}}"
            return out
        if isinstance(node, ast.WhileStmt):
            cond = f"__mhdLogika({self.emit_expr(node.condition)})"
            body = self.emit_block_body(node.body, indent + 2)
            return f"{pad}while ({cond}) {{\n{body}\n{pad}}}"
        if isinstance(node, ast.RepeatStmt):
            self._repeat_id += 1
            idx_var = f"__nusaUlang{self._repeat_id}"
            cnt = self.emit_expr(node.count)
            body = self.emit_block_body(node.body, indent + 2)
            return f"{pad}for (let {idx_var} = 0; {idx_var} < ({cnt}); {idx_var}++) {{\n{body}\n{pad}}}"
        if isinstance(node, ast.ForInStmt):
            it = self.emit_expr(node.iterable)
            body = self.emit_block_body(node.body, indent + 2)
            return f"{pad}for (const {node.var_name} of ({it})) {{\n{body}\n{pad}}}"
        if isinstance(node, ast.ForRangeStmt):
            self._repeat_id += 1
            rid = self._repeat_id
            st_e = self.emit_expr(node.start)
            en_e = self.emit_expr(node.end)
            st_v = f"__mhdRngSt{rid}"
            en_v = f"__mhdRngEn{rid}"
            sp_v = f"__mhdRngSp{rid}"
            cur_v = f"__mhdRngCur{rid}"
            sp_e = self.emit_expr(node.step) if node.step is not None \
                else f"({st_v} <= {en_v} ? 1 : -1)"
            body = self.emit_block_body(node.body, indent + 4)
            return (
                f"{pad}{{\n"
                f"{pad}  const {st_v} = Math.trunc(Number({st_e}));\n"
                f"{pad}  const {en_v} = Math.trunc(Number({en_e}));\n"
                f"{pad}  const {sp_v} = Math.trunc(Number({sp_e}));\n"
                f"{pad}  if ({sp_v} === 0) throw new Error(\"'langkah' tidak boleh 0\");\n"
                f"{pad}  for (let {cur_v} = {st_v}; {sp_v} > 0 ? {cur_v} <= {en_v} : {cur_v} >= {en_v}; {cur_v} += {sp_v}) {{\n"
                f"{pad}    let {node.var_name} = {cur_v};\n"
                f"{body}\n"
                f"{pad}  }}\n"
                f"{pad}}}"
            )
        if isinstance(node, ast.ForStmt):
            init = ""
            if isinstance(node.init, ast.LetDecl):
                init = self.emit_stmt(node.init, 0).rstrip(";")
            elif isinstance(node.init, ast.ExprStmt):
                init = self.emit_expr(node.init.expr)
            cond = f"__mhdLogika({self.emit_expr(node.condition)})" if node.condition else ""
            step = self.emit_expr(node.step) if node.step else ""
            body = self.emit_block_body(node.body, indent + 2)
            return f"{pad}for ({init}; {cond}; {step}) {{\n{body}\n{pad}}}"
        if isinstance(node, ast.TryStmt):
            body = self.emit_block_body(node.body, indent + 2)
            cbody = self.emit_block_body(node.catch_body, indent + 2)
            cvar = f"({node.catch_var})" if node.catch_var else "(__nusaErr)"
            return f"{pad}try {{\n{body}\n{pad}}} catch {cvar} {{\n{cbody}\n{pad}}}"
        if isinstance(node, ast.ReturnStmt):
            if node.value is None:
                return f"{pad}return;"
            return f"{pad}return {self.emit_expr(node.value)};"
        if isinstance(node, ast.BreakStmt):
            return f"{pad}break;"
        if isinstance(node, ast.ContinueStmt):
            return f"{pad}continue;"
        return self._unsupported(node, f"{pad}/* unsupported stmt */")

    def _emit_params(self, params):
        parts = []
        for pname, default in params:
            if default is not None:
                parts.append(f"{pname} = {self.emit_expr(default)}")
            else:
                parts.append(pname)
        return ", ".join(parts)

    def emit_expr(self, node):
        if isinstance(node, ast.Literal):
            val = node.value
            if val is None:
                return "null"
            if isinstance(val, bool):
                return "true" if val else "false"
            if isinstance(val, (int, float)):
                return repr(val)
            if isinstance(val, str):
                return json.dumps(val, ensure_ascii=False)
            return json.dumps(str(val), ensure_ascii=False)
        if isinstance(node, ast.Var):
            return _BUILTIN_CALL_MAP.get(node.name, node.name)
        if isinstance(node, ast.ListLiteral):
            items = []
            for elem in node.elements:
                if isinstance(elem, ast.Spread):
                    items.append(f"...({self.emit_expr(elem.expr)})")
                else:
                    items.append(self.emit_expr(elem))
            return "[" + ", ".join(items) + "]"
        if isinstance(node, ast.MapLiteral):
            items = []
            for key_node, val_node in node.pairs:
                if key_node is None and isinstance(val_node, ast.Spread):
                    items.append(f"...({self.emit_expr(val_node.expr)})")
                else:
                    if isinstance(key_node, ast.Literal) and isinstance(key_node.value, str):
                        k = json.dumps(key_node.value, ensure_ascii=False)
                    else:
                        k = "[" + self.emit_expr(key_node) + "]"
                    items.append(f"{k}: {self.emit_expr(val_node)}")
            return "{" + ", ".join(items) + "}"
        if isinstance(node, ast.Ternary):
            return (
                f"(__mhdLogika({self.emit_expr(node.condition)}) ? "
                f"({self.emit_expr(node.then_expr)}) : "
                f"({self.emit_expr(node.else_expr)}))"
            )
        if isinstance(node, ast.Binary):
            left = self.emit_expr(node.left)
            right = self.emit_expr(node.right)
            if node.op in ("&&", "||"):
                return f"(__mhdLogika({left}) {node.op} __mhdLogika({right}))"
            if node.op == "in":
                return f"__mhdIn({left}, {right})"
            if node.op == "==":
                return f"({left} === {right})"
            if node.op == "!=":
                return f"({left} !== {right})"
            return f"({left} {node.op} {right})"
        if isinstance(node, ast.Unary):
            if node.op == "!":
                return f"(!__mhdLogika({self.emit_expr(node.operand)}))"
            return f"({node.op}{self.emit_expr(node.operand)})"
        if isinstance(node, ast.AssignExpr):
            return f"({self.emit_expr(node.target)} {node.op} {self.emit_expr(node.value)})"
        if isinstance(node, ast.UpdateExpr):
            t = self.emit_expr(node.target)
            return f"({node.op}{t})" if node.prefix else f"({t}{node.op})"
        if isinstance(node, ast.Call):
            if (isinstance(node.callee, ast.Dot) and isinstance(node.callee.obj, ast.Var)
                    and (node.callee.obj.name in ("Lumbung", "Inti", "Dunia3D", "Akal", "AI", "Jendela", "Tampilan")
                         or (node.callee.obj.name == "Layanan" and node.callee.name == "sajikan"))):
                from .transpiler import UnsupportedFeature
                raise UnsupportedFeature(f"{node.callee.obj.name} tidak tersedia di blok klien", node)
            if isinstance(node.callee, ast.Var):
                name = node.callee.name
                if name == "lower" and len(node.args) == 1:
                    return f"String({self.emit_expr(node.args[0])}).toLowerCase()"
                if name == "upper" and len(node.args) == 1:
                    return f"String({self.emit_expr(node.args[0])}).toUpperCase()"
                if name == "trim" and len(node.args) == 1:
                    return f"String({self.emit_expr(node.args[0])}).trim()"
                if name == "int" and len(node.args) == 1:
                    return f"Math.trunc(Number({self.emit_expr(node.args[0])}))"
            if isinstance(node.callee, ast.Dot) and node.callee.name == "split":
                args = ", ".join(self.emit_expr(a) for a in [node.callee.obj, *node.args])
                return f"__mhdSplit({args})"
            if isinstance(node.callee, ast.Dot) and node.callee.name in ("len", "length") and not node.args:
                return f"__mhdLen({self.emit_expr(node.callee.obj)})"
            if isinstance(node.callee, ast.Dot) and node.callee.name in ("contains", "includes") and len(node.args) == 1:
                return f"__mhdIn({self.emit_expr(node.args[0])}, {self.emit_expr(node.callee.obj)})"
            callee = self.emit_expr(node.callee)
            args = ", ".join(self.emit_expr(a) for a in node.args)
            return f"{callee}({args})"
        if isinstance(node, ast.Index):
            return f"{self.emit_expr(node.obj)}[{self.emit_expr(node.index)}]"
        if isinstance(node, ast.Dot):
            if (self.gim3d and isinstance(node.obj, ast.Var)
                    and node.obj.name == "Pentas3D" and node.name not in ("buka", "objek")):
                from .transpiler import UnsupportedFeature
                raise UnsupportedFeature(f"Pentas3D.{node.name} tidak dikenal. Gunakan buka atau objek", node)
            return f"{self.emit_expr(node.obj)}.{node.name}"
        if isinstance(node, ast.Lambda):
            params = self._emit_params(node.params)
            if node.body_is_block:
                body = self.emit_block_body(node.body, 4)
                return f"(({params}) => {{\n{body}\n  }})"
            return f"(({params}) => ({self.emit_expr(node.body)}))"
        if isinstance(node, ast.MatchExpr):
            subj = "__mhdMatchSubj"
            parts = [f"const {subj} = {self.emit_expr(node.subject)};"]
            for arm in node.arms:
                binds = [p.value for p in arm.patterns if p.kind == "bind" and p.value]
                if arm.is_default or any(p.kind in ("wildcard", "bind") for p in arm.patterns):
                    pat_cond = "true"
                else:
                    checks = []
                    for p in arm.patterns:
                        if p.kind == "literal":
                            checks.append(f"({subj} === {self.emit_expr(p.value)})")
                        elif p.kind == "range":
                            lo = self.emit_expr(p.value[0])
                            hi = self.emit_expr(p.value[1])
                            checks.append(f"(typeof {subj} === 'number' && {subj} >= ({lo}) && {subj} <= ({hi}))")
                    pat_cond = "(" + " || ".join(checks) + ")" if checks else "false"
                decls = " ".join(f"const {b} = {subj};" for b in dict.fromkeys(binds))
                cond = pat_cond
                if arm.guard is not None:
                    g = f"__mhdLogika({self.emit_expr(arm.guard)})"
                    cond = g if pat_cond == "true" else f"({pat_cond} && ({g}))"
                if not arm.body_is_block:
                    ret_part = f"return {self.emit_expr(arm.body)};"
                else:
                    stmts = arm.body.statements
                    if stmts and isinstance(stmts[-1], ast.ExprStmt):
                        pre = "\n".join(self.emit_stmt(st, 4) for st in stmts[:-1])
                        ret_part = f"{pre}\n    return {self.emit_expr(stmts[-1].expr)};"
                    else:
                        pre = "\n".join(self.emit_stmt(st, 4) for st in stmts)
                        ret_part = f"{pre}\n    return null;"
                parts.append(f"{{ {decls} if ({cond}) {{ {ret_part} }} }}")
            parts.append("return null;")
            return "(() => { " + " ".join(parts) + " })()"
        return self._unsupported(node, "null")


def transpile_js_block(block, *, gim3d=False):
    """Kompilasi ast.Block (dari `klien { ... }`) menjadi string ES2022 JS."""
    emitter = _JSEmitter(gim3d=gim3d)
    body = emitter.emit_block_body(block, 2)
    return f"(function() {{\n  'use strict';\n{_JS_PRELUDE}\n{body}\n}})();"

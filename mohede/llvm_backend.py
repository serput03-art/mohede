"""Backend LLVM IR Langsung untuk Mohede v3.4.0 (`profil inti`).

Modul ini (100% Python standard library) menurunkan Typed Systems IR
(`mohede/ir.py`) langsung menjadi teks LLVM IR (`.ll`) berstandar opaque
pointer (`ptr`) — tanpa melalui transpilasi C++23 — sehingga mendukung
target lintas-arsitektur (`x86_64`, `aarch64`, `riscv64`, `wasm32`) serta
kompilasi langsung via `clang`/`llc` bila tersedia di sistem.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from . import ast_nodes as ast
from .ir import (
    IRFunction,
    IRModule,
    ConstEvalError,
    eval_const_expr,
    UNSIGNED_INT_TYPES,
    normalize_primitive_name,
)

_TARGET_META: Dict[str, Tuple[str, str]] = {
    "x86_64": (
        "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-f80:128-n8:16:32:64-S128",
        "x86_64-unknown-none-elf",
    ),
    "aarch64": (
        "e-m:e-i8:8:32-i16:16:32-i64:64-i128:128-n32:64-S128",
        "aarch64-unknown-none-elf",
    ),
    "riscv64": (
        "e-m:e-p:64:64-i64:64-i128:128-n32:64-S128",
        "riscv64-unknown-none-elf",
    ),
    "wasm32": (
        "e-m:e-p:32:32-p10:8:8-p20:8:8-i64:64-n32:64-S128-ni:1:10:20",
        "wasm32-unknown-unknown",
    ),
    "riscv32": (
        "e-m:e-p:32:32-i64:64-n32-S128",
        "riscv32-unknown-none-elf",
    ),
    "i386": (
        "e-m:e-p:32:32-p270:32:32-p271:32:32-p272:64:64-f64:32:64-f80:32-n8:16:32-S128",
        "i686-unknown-none-elf",
    ),
}

_PRIM_LLVM: Dict[str, str] = {
    "u8": "i8", "i8": "i8",
    "u16": "i16", "i16": "i16",
    "u32": "i32", "i32": "i32",
    "u64": "i64", "i64": "i64", "bulat": "i64",
    "f32": "float", "f64": "double", "pecahan": "double",
    "logika": "i1",
    "kosong": "void",
    "tak_kembali": "void",
    "teks": "ptr",
}


class LLVMUnsupported(ValueError):
    """Hentikan emisi alih-alih mengganti operasi yang belum didukung dengan nol."""


class _LLVMFunctionEmitter:
    def __init__(self, mod_emitter: "LLVMEmitter", fn: IRFunction):
        self.mod = mod_emitter
        self.fn = fn
        self.lines: List[str] = []
        self._reg = 0
        self._lbl = 0
        self.locals_ptr: Dict[str, Tuple[str, str, bool]] = {}  # name -> (ptr_reg, llvm_ty, is_unsigned)
        self.loop_stack: List[Tuple[str, str]] = []  # (cond_lbl, end_lbl)
        self.terminated = False

    def next_reg(self, prefix: str = "t") -> str:
        self._reg += 1
        return f"%{prefix}{self._reg}"

    def next_lbl(self, prefix: str = "L") -> str:
        self._lbl += 1
        return f"{prefix}{self._lbl}"

    def emit_line(self, text: str) -> None:
        self.lines.append(f"  {text}")

    def emit_label(self, name: str) -> None:
        self.current_label = name
        self.lines.append(f"{name}:")
        self.terminated = False

    def _is_unsigned_type(self, te: Any) -> bool:
        if isinstance(te, ast.TypePrimitive):
            return normalize_primitive_name(te.name) in UNSIGNED_INT_TYPES
        return False

    def emit(self) -> str:
        ret_ty = self.mod.llvm_type(self.fn.return_type)
        params_sig: List[str] = []
        param_meta: List[Tuple[str, str, bool]] = []
        for pname, pte in self.fn.params:
            pty = self.mod.llvm_type(pte)
            if pty == "void":
                pty = "i8"
            params_sig.append(f"{pty} %arg_{pname}")
            param_meta.append((pname, pty, self._is_unsigned_type(pte)))

        linkage = "" if (self.fn.is_export or self.fn.is_entry) else "internal "
        header = f"define {linkage}{ret_ty} @{self.fn.name}({', '.join(params_sig)}) {{"
        self.lines.append(header)
        self.emit_label("entry")

        for pname, pty, is_u in param_meta:
            slot = self.next_reg(f"p_{pname}_")
            self.emit_line(f"{slot} = alloca {pty}")
            self.emit_line(f"store {pty} %arg_{pname}, ptr {slot}")
            self.locals_ptr[pname] = (slot, pty, is_u)

        if self.fn.body is not None:
            self._emit_block(self.fn.body)

        if not self.terminated:
            if ret_ty == "void":
                self.emit_line("ret void")
            elif ret_ty in ("float", "double"):
                self.emit_line(f"ret {ret_ty} 0.0")
            elif ret_ty == "ptr":
                self.emit_line("ret ptr null")
            elif ret_ty.startswith("%struct.") or ret_ty.startswith("["):
                self.emit_line(f"ret {ret_ty} zeroinitializer")
            else:
                self.emit_line(f"ret {ret_ty} 0")

        self.lines.append("}")
        return "\n".join(self.lines)

    def _emit_block(self, blk: ast.Block) -> None:
        outer = self.locals_ptr.copy()
        for st in blk.statements:
            if self.terminated:
                break
            self._emit_stmt(st)
        self.locals_ptr = outer

    def _emit_stmt(self, st: Any) -> None:
        if isinstance(st, ast.LetDecl):
            ty = self.mod.llvm_type(st.type_expr) if st.type_expr else "i64"
            if ty == "void":
                ty = "i64"
            is_u = self._is_unsigned_type(st.type_expr)
            slot = self.next_reg(f"v_{st.name}_")
            self.emit_line(f"{slot} = alloca {ty}")
            if st.value is not None:
                val_reg, val_ty, src_u = self._emit_expr(st.value)
                val_reg = self._coerce(val_reg, val_ty, ty, src_u)
                self.emit_line(f"store {ty} {val_reg}, ptr {slot}")
            else:
                zero = "0.0" if ty in ("float", "double") else ("null" if ty == "ptr" else ("zeroinitializer" if ty.startswith(("%", "[")) else "0"))
                self.emit_line(f"store {ty} {zero}, ptr {slot}")
            self.locals_ptr[st.name] = (slot, ty, is_u)
        elif isinstance(st, ast.ReturnStmt):
            ret_ty = self.mod.llvm_type(self.fn.return_type)
            if ret_ty == "void" or st.value is None:
                self.emit_line("ret void")
            else:
                vreg, vty, is_u = self._emit_expr(st.value)
                vreg = self._coerce(vreg, vty, ret_ty, is_u)
                self.emit_line(f"ret {ret_ty} {vreg}")
            self.terminated = True
        elif isinstance(st, ast.IfStmt):
            creg, cty, _ = self._emit_expr(st.condition)
            creg = self._to_i1(creg, cty)
            then_l = self.next_lbl("then")
            else_l = self.next_lbl("else") if st.else_branch is not None else None
            end_l = self.next_lbl("endif")
            self.emit_line(f"br i1 {creg}, label %{then_l}, label %{else_l or end_l}")
            self.emit_label(then_l)
            self._emit_block(st.then_block)
            if not self.terminated:
                self.emit_line(f"br label %{end_l}")
            if else_l is not None:
                self.emit_label(else_l)
                if isinstance(st.else_branch, ast.Block):
                    self._emit_block(st.else_branch)
                else:
                    self._emit_stmt(st.else_branch)
                if not self.terminated:
                    self.emit_line(f"br label %{end_l}")
            self.emit_label(end_l)
        elif isinstance(st, ast.WhileStmt):
            cond_l = self.next_lbl("while_cond")
            body_l = self.next_lbl("while_body")
            end_l = self.next_lbl("while_end")
            self.emit_line(f"br label %{cond_l}")
            self.emit_label(cond_l)
            creg, cty, _ = self._emit_expr(st.condition)
            creg = self._to_i1(creg, cty)
            self.emit_line(f"br i1 {creg}, label %{body_l}, label %{end_l}")
            self.emit_label(body_l)
            self.loop_stack.append((cond_l, end_l))
            self._emit_block(st.body)
            self.loop_stack.pop()
            if not self.terminated:
                self.emit_line(f"br label %{cond_l}")
            self.emit_label(end_l)
        elif isinstance(st, ast.BreakStmt):
            if self.loop_stack:
                self.emit_line(f"br label %{self.loop_stack[-1][1]}")
                self.terminated = True
        elif isinstance(st, ast.ContinueStmt):
            if self.loop_stack:
                self.emit_line(f"br label %{self.loop_stack[-1][0]}")
                self.terminated = True
        elif isinstance(st, ast.UnsafeBlock):
            self._emit_block(st.body)
        elif isinstance(st, ast.ExprStmt):
            self._emit_expr(st.expr)
        elif isinstance(st, ast.Block):
            self._emit_block(st)
        else:
            raise LLVMUnsupported(f"{type(st).__name__} pada baris {st.line}")

    def _to_i1(self, reg: str, ty: str) -> str:
        if ty == "i1":
            return reg
        out = self.next_reg("cmp")
        if ty in ("float", "double"):
            self.emit_line(f"{out} = fcmp one {ty} {reg}, 0.0")
        elif ty == "ptr":
            self.emit_line(f"{out} = icmp ne ptr {reg}, null")
        else:
            self.emit_line(f"{out} = icmp ne {ty} {reg}, 0")
        return out

    def _int_bits(self, ty: str) -> Optional[int]:
        if ty.startswith("i") and ty[1:].isdigit():
            return int(ty[1:])
        return None

    def _coerce(self, reg: str, src_ty: str, dst_ty: str, is_unsigned: bool = False) -> str:
        if src_ty == dst_ty or dst_ty == "void":
            return reg
        sb = self._int_bits(src_ty)
        db = self._int_bits(dst_ty)
        if sb is not None and db is not None:
            out = self.next_reg("cast")
            if db > sb:
                op = "zext" if (is_unsigned or sb == 1) else "sext"
                self.emit_line(f"{out} = {op} {src_ty} {reg} to {dst_ty}")
                return out
            self.emit_line(f"{out} = trunc {src_ty} {reg} to {dst_ty}")
            return out
        if sb is not None and dst_ty in ("float", "double"):
            out = self.next_reg("fp")
            op = "uitofp" if is_unsigned else "sitofp"
            self.emit_line(f"{out} = {op} {src_ty} {reg} to {dst_ty}")
            return out
        if src_ty in ("float", "double") and db is not None:
            out = self.next_reg("fi")
            op = "fptoui" if is_unsigned else "fptosi"
            self.emit_line(f"{out} = {op} {src_ty} {reg} to {dst_ty}")
            return out
        if src_ty == "float" and dst_ty == "double":
            out = self.next_reg("fext")
            self.emit_line(f"{out} = fpext float {reg} to double")
            return out
        if src_ty == "double" and dst_ty == "float":
            out = self.next_reg("ftrunc")
            self.emit_line(f"{out} = fptrunc double {reg} to float")
            return out
        if sb is not None and dst_ty == "ptr":
            out = self.next_reg("i2p")
            self.emit_line(f"{out} = inttoptr {src_ty} {reg} to ptr")
            return out
        if src_ty == "ptr" and db is not None:
            out = self.next_reg("p2i")
            self.emit_line(f"{out} = ptrtoint ptr {reg} to {dst_ty}")
            return out
        raise LLVMUnsupported(f"konversi {src_ty} ke {dst_ty}")

    def _bidang(self, ty, name):
        st = self.mod.ir_mod.structs.get(ty.removeprefix("%struct."))
        if st:
            for i, field in enumerate(st.fields):
                if field.name == name:
                    return i, self.mod.llvm_type(field.type_expr), self._is_unsigned_type(field.type_expr)
        raise LLVMUnsupported(f"bidang {ty}.{name}")

    def _emit_expr(self, expr: Any) -> Tuple[str, str, bool]:
        if isinstance(expr, ast.MoveExpr):
            return self._emit_expr(expr.operand)
        if isinstance(expr, ast.StructInitExpr):
            ty = f"%struct.{expr.type_name}"
            value = "zeroinitializer"
            for name, item in expr.fields:
                i, field_ty, _ = self._bidang(ty, name)
                v, src_ty, unsigned = self._emit_expr(item)
                v = self._coerce(v, src_ty, field_ty, unsigned)
                out = self.next_reg("isi")
                self.emit_line(f"{out} = insertvalue {ty} {value}, {field_ty} {v}, {i}")
                value = out
            return (value, ty, False)
        if isinstance(expr, ast.Dot):
            base, ty, _ = self._emit_expr(expr.obj)
            i, field_ty, unsigned = self._bidang(ty, expr.name)
            out = self.next_reg("bidang")
            self.emit_line(f"{out} = extractvalue {ty} {base}, {i}")
            return (out, field_ty, unsigned)
        if isinstance(expr, ast.Literal):
            val = expr.value
            if isinstance(val, bool):
                return ("1" if val else "0", "i1", True)
            if isinstance(val, int):
                ty = _PRIM_LLVM.get(expr.suffix or "", "i64")
                if expr.suffix in ("isize", "usize"):
                    ty = f"i{self.mod.ptr_bits}"
                is_u = (expr.suffix or "") in UNSIGNED_INT_TYPES
                return (str(val), ty, is_u)
            if isinstance(val, float):
                ty = "float" if expr.suffix == "f32" else "double"
                return (repr(float(val)), ty, False)
            if val is None:
                return ("null", "ptr", False)
            raise LLVMUnsupported(f"literal teks pada baris {expr.line}")

        if isinstance(expr, ast.Var):
            if expr.name in self.locals_ptr:
                slot, ty, is_u = self.locals_ptr[expr.name]
                out = self.next_reg(expr.name)
                self.emit_line(f"{out} = load {ty}, ptr {slot}")
                return (out, ty, is_u)
            if expr.name in self.mod.static_types:
                ty, is_u = self.mod.static_types[expr.name]
                out = self.next_reg(expr.name)
                self.emit_line(f"{out} = load {ty}, ptr @{expr.name}")
                return (out, ty, is_u)
            raise LLVMUnsupported(f"nama '{expr.name}' pada baris {expr.line}")

        if isinstance(expr, ast.AssignExpr):
            rval, rty, ru = self._emit_expr(expr.value)
            if isinstance(expr.target, ast.Var) and expr.target.name in self.locals_ptr:
                slot, lty, lu = self.locals_ptr[expr.target.name]
                if expr.op != "=":
                    cur = self.next_reg("cur")
                    self.emit_line(f"{cur} = load {lty}, ptr {slot}")
                    rval = self._coerce(rval, rty, lty, lu)
                    op = expr.op[:-1]
                    rval, lty, lu = self._emit_binop_values(op, cur, lty, rval, lty, lu)
                else:
                    rval = self._coerce(rval, rty, lty, lu)
                self.emit_line(f"store {lty} {rval}, ptr {slot}")
                return (rval, lty, lu)
            raise LLVMUnsupported(f"tujuan penugasan pada baris {expr.line}")

        if isinstance(expr, ast.Unary):
            v, ty, is_u = self._emit_expr(expr.operand)
            out = self.next_reg("un")
            if expr.op == "-":
                if ty in ("float", "double"):
                    self.emit_line(f"{out} = fneg {ty} {v}")
                else:
                    self.emit_line(f"{out} = sub {ty} 0, {v}")
                return (out, ty, is_u)
            if expr.op in ("!", "not", "bukan"):
                b = self._to_i1(v, ty)
                self.emit_line(f"{out} = xor i1 {b}, 1")
                return (out, "i1", True)
            if expr.op == "~":
                self.emit_line(f"{out} = xor {ty} {v}, -1")
                return (out, ty, is_u)
            raise LLVMUnsupported(f"operator unary '{expr.op}'")

        if isinstance(expr, ast.Binary):
            lv, lty, lu = self._emit_expr(expr.left)
            if expr.op in ("&&", "dan", "and", "||", "atau", "or"):
                # Cabang kedua boleh punya efek samping, atau pembagian yang
                # hanya aman bila syarat pertama benar.
                kondisi = self._to_i1(lv, lty)
                awal = self.current_label
                kanan = self.next_lbl("logika")
                akhir = self.next_lbl("hasil")
                konjungsi = expr.op in ("&&", "dan", "and")
                ya, tidak = (kanan, akhir) if konjungsi else (akhir, kanan)
                self.emit_line(f"br i1 {kondisi}, label %{ya}, label %{tidak}")
                self.emit_label(kanan)
                rv, rty, _ = self._emit_expr(expr.right)
                nilai = self._to_i1(rv, rty)
                sisi = self.current_label
                self.emit_line(f"br label %{akhir}")
                self.emit_label(akhir)
                out = self.next_reg("bool")
                self.emit_line(f"{out} = phi i1 [{int(not konjungsi)}, %{awal}], [{nilai}, %{sisi}]")
                return (out, "i1", True)
            rv, rty, ru = self._emit_expr(expr.right)
            return self._emit_binop_values(expr.op, lv, lty, rv, rty, lu or ru)

        if isinstance(expr, ast.CastExpr):
            v, ty, is_u = self._emit_expr(expr.expr)
            dst_ty = self.mod.llvm_type(expr.target_type)
            dst_u = self._is_unsigned_type(expr.target_type)
            return (self._coerce(v, ty, dst_ty, is_u), dst_ty, dst_u)

        if isinstance(expr, ast.AddrOfExpr):
            if isinstance(expr.operand, ast.Var) and expr.operand.name in self.locals_ptr:
                slot, _, _ = self.locals_ptr[expr.operand.name]
                return (slot, "ptr", False)
            if isinstance(expr.operand, ast.Var) and expr.operand.name in self.mod.static_types:
                return (f"@{expr.operand.name}", "ptr", False)
            raise LLVMUnsupported(f"alamat pada baris {expr.line}")

        if isinstance(expr, ast.DerefExpr):
            pv, _, _ = self._emit_expr(expr.operand)
            te = self.mod.ir_mod.expr_types.get(id(expr))
            if te is None:
                raise LLVMUnsupported(f"tipe dereferensi pada baris {expr.line}")
            ty = self.mod.llvm_type(te)
            out = self.next_reg("deref")
            self.emit_line(f"{out} = load {ty}, ptr {pv}")
            return (out, ty, self._is_unsigned_type(te))

        if isinstance(expr, ast.Call):
            if isinstance(expr.callee, ast.Var):
                fname = expr.callee.name
                sig = self.mod.fn_sigs.get(fname)
                if sig is None:
                    raise LLVMUnsupported(f"pemanggilan '{fname}' pada baris {expr.line}")
                arg_strs: List[str] = []
                for idx, a in enumerate(expr.args):
                    av, aty, au = self._emit_expr(a)
                    if sig is not None and idx < len(sig[1]):
                        expected_ty = sig[1][idx]
                        av = self._coerce(av, aty, expected_ty, au)
                        aty = expected_ty
                    arg_strs.append(f"{aty} {av}")
                ret_ty = sig[0] if sig is not None else "i64"
                if ret_ty == "void":
                    self.emit_line(f"call void @{fname}({', '.join(arg_strs)})")
                    return ("0", "void", False)
                out = self.next_reg("call")
                self.emit_line(f"{out} = call {ret_ty} @{fname}({', '.join(arg_strs)})")
                return (out, ret_ty, False)
        raise LLVMUnsupported(f"{type(expr).__name__} pada baris {expr.line}")

    def _emit_binop_values(
        self, op: str, lv: str, lty: str, rv: str, rty: str, is_u: bool
    ) -> Tuple[str, str, bool]:
        if lty != rty:
            rv = self._coerce(rv, rty, lty, is_u)
            rty = lty
        out = self.next_reg("op")
        is_fp = lty in ("float", "double")
        if op in ("+", "+%"):
            self.emit_line(f"{out} = {'fadd' if is_fp else 'add'} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op in ("-", "-%"):
            self.emit_line(f"{out} = {'fsub' if is_fp else 'sub'} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op in ("*", "*%"):
            self.emit_line(f"{out} = {'fmul' if is_fp else 'mul'} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "/":
            inst = "fdiv" if is_fp else ("udiv" if is_u else "sdiv")
            self.emit_line(f"{out} = {inst} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "%":
            inst = "frem" if is_fp else ("urem" if is_u else "srem")
            self.emit_line(f"{out} = {inst} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "&":
            self.emit_line(f"{out} = and {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "|":
            self.emit_line(f"{out} = or {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "^":
            self.emit_line(f"{out} = xor {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == "<<":
            self.emit_line(f"{out} = shl {lty} {lv}, {rv}")
            return (out, lty, is_u)
        if op == ">>":
            inst = "lshr" if is_u else "ashr"
            self.emit_line(f"{out} = {inst} {lty} {lv}, {rv}")
            return (out, lty, is_u)
        cmp_map_int = {
            "==": "eq", "!=": "ne",
            "<": "ult" if is_u else "slt",
            "<=": "ule" if is_u else "sle",
            ">": "ugt" if is_u else "sgt",
            ">=": "uge" if is_u else "sge",
        }
        cmp_map_fp = {
            "==": "oeq", "!=": "one", "<": "olt", "<=": "ole", ">": "ogt", ">=": "oge",
        }
        if op in cmp_map_int:
            if is_fp:
                self.emit_line(f"{out} = fcmp {cmp_map_fp[op]} {lty} {lv}, {rv}")
            else:
                self.emit_line(f"{out} = icmp {cmp_map_int[op]} {lty} {lv}, {rv}")
            return (out, "i1", True)
        raise LLVMUnsupported(f"operator '{op}'")


class LLVMEmitter:
    def __init__(self, ir_mod: IRModule):
        self.ir_mod = ir_mod
        le = getattr(ir_mod, "layout_engine", None)
        self.ptr_bits = getattr(ir_mod, "ptr_bits", None) or getattr(le, "ptr_bits", 64)
        self.static_types: Dict[str, Tuple[str, bool]] = {}
        self.fn_sigs: Dict[str, Tuple[str, List[str]]] = {}

    def llvm_type(self, te: Any) -> str:
        if te is None:
            return "void"
        if isinstance(te, ast.TypePrimitive):
            norm = normalize_primitive_name(te.name)
            if norm in ("usize", "isize"):
                return f"i{self.ptr_bits}"
            return _PRIM_LLVM.get(norm, "i64")
        if isinstance(te, ast.TypePointer):
            return "ptr"
        if isinstance(te, ast.TypeSlice):
            return f"{{ ptr, i{self.ptr_bits} }}"
        if isinstance(te, ast.TypeArray):
            elem_ty = self.llvm_type(te.elem)
            length = te.length.value if isinstance(te.length, ast.Literal) and isinstance(te.length.value, int) else 0
            return f"[{length} x {elem_ty}]"
        if isinstance(te, ast.TypeNamed):
            snames = set(self.ir_mod.structs.keys()) if isinstance(self.ir_mod.structs, dict) else {s.name for s in self.ir_mod.structs}
            enames = set(self.ir_mod.enums.keys()) if isinstance(self.ir_mod.enums, dict) else {e.name for e in self.ir_mod.enums}
            if te.name in snames:
                return f"%struct.{te.name}"
            if te.name in enames:
                return "i32"
            return "i64"
        return "i64"

    def emit(self) -> str:
        arch = self.ir_mod.target_arch or "x86_64"
        filename = "".join(chr(c) if 32 <= c < 127 and c not in (34, 92)
                           else f"\\{c:02X}" for c in str(self.ir_mod.filename).encode("utf-8"))
        if arch not in _TARGET_META:
            raise LLVMUnsupported(f"target {arch}")
        datalayout, triple = _TARGET_META[arch]
        out: List[str] = [
            "; Dihasilkan langsung oleh Backend LLVM IR Mohede v3.4.0 (profil inti)",
            f'source_filename = "{filename}"',
            f'target datalayout = "{datalayout}"',
            f'target triple = "{triple}"',
            "",
        ]

        # 1. Struct types
        struct_items = self.ir_mod.structs.values() if isinstance(self.ir_mod.structs, dict) else self.ir_mod.structs
        for st in struct_items:
            st_name = st.name
            ftypes = [self.llvm_type(f.type_expr) for f in st.fields]
            body = ", ".join(ftypes) if ftypes else "i8"
            if st.is_packed:
                out.append(f"%struct.{st_name} = type <{{ {body} }}>")
            else:
                out.append(f"%struct.{st_name} = type {{ {body} }}")
        if self.ir_mod.structs:
            out.append("")

        # 2. Global statics
        static_items = self.ir_mod.statics.values() if isinstance(self.ir_mod.statics, dict) else self.ir_mod.statics
        for s in static_items:
            sname = s.name
            sty = self.llvm_type(s.type_expr)
            is_u = isinstance(s.type_expr, ast.TypePrimitive) and normalize_primitive_name(s.type_expr.name) in UNSIGNED_INT_TYPES
            self.static_types[sname] = (sty, is_u)
            kind = "constant" if s.is_const else "global"
            init_val = "zeroinitializer"
            if s.value is not None:
                try:
                    konstanta = eval_const_expr(s.value, self.ir_mod.layout_engine)
                except ConstEvalError as exc:
                    raise LLVMUnsupported(f"nilai statis {sname}: {exc}") from exc
                if sty.startswith("i") and isinstance(konstanta, int):
                    init_val = str(int(konstanta))
                elif sty in ("float", "double") and isinstance(konstanta, (float, int)):
                    init_val = repr(float(konstanta))
                elif sty == "ptr" and konstanta in (None, 0):
                    init_val = "null"
                else:
                    raise LLVMUnsupported(f"nilai statis {sname} bertipe {sty}")
            sec = f', section "{s.section}"' if s.section else ""
            out.append(f"@{sname} = {kind} {sty} {init_val}{sec}")
        if self.ir_mod.statics:
            out.append("")

        # 3. Extern C declarations
        extern_items = self.ir_mod.externs.values() if isinstance(self.ir_mod.externs, dict) else self.ir_mod.externs
        for ext in extern_items:
            ename = ext.name
            rty = self.llvm_type(ext.return_type)
            ptys = [self.llvm_type(pt) for _pn, pt in ext.params]
            self.fn_sigs[ename] = (rty, ptys)
            out.append(f"declare {rty} @{ename}({', '.join(ptys)})")
        if self.ir_mod.externs:
            out.append("")

        # Register internal function signatures
        fn_items = list(self.ir_mod.functions.values()) if isinstance(self.ir_mod.functions, dict) else list(self.ir_mod.functions)
        for fn in fn_items:
            rty = self.llvm_type(fn.return_type)
            ptys = [self.llvm_type(pt) for _pn, pt in fn.params]
            self.fn_sigs[fn.name] = (rty, ptys)

        # 4. Function bodies
        for fn in fn_items:
            emitter = _LLVMFunctionEmitter(self, fn)
            out.append(emitter.emit())
            out.append("")

        return "\n".join(out)


def emit_llvm_ir(ir_mod: IRModule) -> str:
    """Turunkan `IRModule` profil inti langsung menjadi teks LLVM IR (`.ll`)."""
    return LLVMEmitter(ir_mod).emit()

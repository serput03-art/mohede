"""Backend Kompilator Freestanding Bare-Metal Mohede v3.0.0 (`profil inti`).

Modul ini (100% Python standard library) menurunkan Typed Systems IR
(`mohede/ir.py`) menjadi kode C++23 freestanding murni — TANPA libc,
TANPA STL, TANPA heap/new/delete, TANPA exception/RTTI, TANPA red-zone,
dan TANPA SSE/AVX otomatis — lalu mengompilasinya melalui GCC/Binutils
menjadi objek `.o` murni (`nm -u` kosong), pustaka statis `.a`, biner
datar bare-metal `.bin`, atau executable host untuk pengujian/benchmark.

API publik:
- `CompileResult`, `PurityReport`
- `emit_freestanding_cpp(ir_mod, safety_mode="aman", host_test=False) -> str`
- `compile_inti_source(...) -> CompileResult`
- `verify_object_purity(obj_path, allowed_externs=None) -> PurityReport`
- `run_systems_benchmark(cepat=False) -> int`
"""

from dataclasses import dataclass, field
from pathlib import Path
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from . import ast_nodes as ast
from .errors import MohedeError
from .inti_checker import IntiDiagnostic, check_inti_program
from .ir import (
    FLOAT_TYPES,
    INT_TYPES,
    SIGNED_INT_TYPES,
    UNSIGNED_INT_TYPES,
    ConstEvalError,
    IRCompileAssert,
    IREnum,
    IRExternFn,
    IRFunction,
    IRModule,
    IRStatic,
    IRStruct,
    IRUnion,
    LayoutEngine,
    eval_const_expr,
    expr_to_type_expr,
    format_ir,
    format_stack_report,
    infer_const_int_type,
    int_bit_width,
    normalize_primitive_name,
)
from .lexer import Lexer
from .parser import Parser


# ---------------------------------------------------------------- Konstanta
_ATOMIC_ORDER_CPP: Dict[str, str] = {
    "santai": "__ATOMIC_RELAXED",
    "ambil": "__ATOMIC_ACQUIRE",
    "lepas": "__ATOMIC_RELEASE",
    "ambil_lepas": "__ATOMIC_ACQ_REL",
    "urut": "__ATOMIC_SEQ_CST",
}

_CPP_KEYWORDS = frozenset({
    "alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor",
    "bool", "break", "case", "catch", "char", "char8_t", "char16_t", "char32_t",
    "class", "compl", "concept", "const", "consteval", "constexpr", "constinit",
    "const_cast", "continue", "co_await", "co_return", "co_yield", "decltype",
    "default", "delete", "do", "double", "dynamic_cast", "else", "enum",
    "explicit", "export", "extern", "false", "float", "for", "friend", "goto",
    "if", "inline", "int", "long", "mutable", "namespace", "new", "noexcept",
    "not", "not_eq", "nullptr", "operator", "or", "or_eq", "private",
    "protected", "public", "register", "reinterpret_cast", "requires", "return",
    "short", "signed", "sizeof", "static", "static_assert", "static_cast",
    "struct", "switch", "template", "this", "thread_local", "throw", "true",
    "try", "typedef", "typeid", "typename", "union", "unsigned", "using",
    "virtual", "void", "volatile", "wchar_t", "while", "xor", "xor_eq",
})

_PRIM_CPP: Dict[str, str] = {
    "u8": "uint8_t",
    "u16": "uint16_t",
    "u32": "uint32_t",
    "u64": "uint64_t",
    "i8": "int8_t",
    "i16": "int16_t",
    "i32": "int32_t",
    "i64": "int64_t",
    "bulat": "int64_t",
    "usize": "size_t",
    "isize": "ptrdiff_t",
    "f32": "float",
    "f64": "double",
    "pecahan": "double",
    "logika": "bool",
    "bool": "bool",
    "boolean": "bool",
    "kosong": "void",
    "null": "void",
    "nil": "void",
    "tak_kembali": "void",
    "teks": "MhdIrisan<const uint8_t>",
}

_EXCEPTION_RTTI_PREFIXES = (
    "__cxa_",
    "_Unwind_",
    "__gxx_personality",
    "__gcc_personality",
    "_ZTI",
    "_ZTS",
)

_SSE_REG_RE = re.compile(r"\b(?:xmm|ymm|zmm)[0-9]+\b", re.IGNORECASE)
_RED_ZONE_RE = re.compile(r"\[rsp\s*-\s*(?:0x)?[0-9a-fA-F]+\]", re.IGNORECASE)


# ---------------------------------------------------------------- Dataclass Hasil
@dataclass
class CompileResult:
    ok: bool
    output_path: Optional[Path] = None
    fmt: str = "objek"
    target: str = "x86_64-bebas"
    safety_mode: str = "aman"
    cpp_source: str = ""
    ir_dump: str = ""
    stack_report: str = ""
    diagnostics: List[IntiDiagnostic] = field(default_factory=list)
    compiler_stderr: str = ""
    compile_seconds: float = 0.0
    size_bytes: int = 0
    command: List[str] = field(default_factory=list)


@dataclass
class PurityReport:
    obj_path: Path
    undefined_symbols: List[str] = field(default_factory=list)
    sse_instructions: List[str] = field(default_factory=list)
    exception_rtti_symbols: List[str] = field(default_factory=list)
    red_zone_violations: List[str] = field(default_factory=list)
    ctor_sections: List[str] = field(default_factory=list)
    sections: List[str] = field(default_factory=list)
    disassembly: str = ""
    is_pure: bool = False


# ---------------------------------------------------------------- Util String / Tipe
def _c_escape(text: str) -> str:
    out: List[str] = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\0":
            out.append("\\0")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            for b in ch.encode("utf-8"):
                out.append(f"\\x{b:02x}")
    return "".join(out)


def _ident(name: str, preserve: bool = False) -> str:
    if preserve:
        return name
    if name in _CPP_KEYWORDS:
        return f"_mhd_kw_{name}"
    return name


def _is_prim(t: Optional[ast.TypeExpr], names: Set[str]) -> bool:
    return isinstance(t, ast.TypePrimitive) and normalize_primitive_name(t.name) in names


def _is_void(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, {"kosong", "null", "nil"})


def _is_never(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, {"tak_kembali"})


def _is_int(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, set(INT_TYPES))


def _is_unsigned(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, set(UNSIGNED_INT_TYPES))


def _is_float(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, set(FLOAT_TYPES))


def _is_bool(t: Optional[ast.TypeExpr]) -> bool:
    return _is_prim(t, {"logika", "bool", "boolean"})


def _is_optional(t: Optional[ast.TypeExpr]) -> bool:
    if isinstance(t, ast.TypeOptional):
        return True
    if isinstance(t, ast.TypeNamed) and t.name == "Opsi" and len(t.type_args) == 1:
        return True
    return False


def _optional_inner(t: ast.TypeExpr) -> ast.TypeExpr:
    if isinstance(t, ast.TypeOptional):
        return t.inner
    if isinstance(t, ast.TypeNamed) and t.name == "Opsi" and len(t.type_args) == 1:
        return t.type_args[0]
    raise ValueError(f"Bukan tipe opsional: {t!r}")


def _is_hasil(t: Optional[ast.TypeExpr]) -> bool:
    return isinstance(t, ast.TypeNamed) and t.name == "Hasil" and len(t.type_args) == 2


def _is_aligned_unit_enum(en: Optional[IREnum]) -> bool:
    return en is not None and (not en.is_tagged_union) and en.align > 4


def _has_control_flow_escape(node: Any, in_loop: bool = False) -> bool:
    """Deteksi apakah blok/ekspresi mengandung kembalikan / hentikan / lanjutkan keluar."""
    if node is None:
        return False
    if isinstance(node, ast.ReturnStmt):
        return True
    if isinstance(node, (ast.BreakStmt, ast.ContinueStmt)):
        return not in_loop
    if isinstance(node, ast.Block):
        return any(_has_control_flow_escape(s, in_loop) for s in node.statements)
    if isinstance(node, ast.IfStmt):
        return (
            _has_control_flow_escape(node.condition, in_loop)
            or _has_control_flow_escape(node.then_block, in_loop)
            or _has_control_flow_escape(node.else_branch, in_loop)
        )
    if isinstance(node, ast.WhileStmt):
        return (
            _has_control_flow_escape(node.condition, in_loop)
            or _has_control_flow_escape(node.body, in_loop=True)
        )
    if isinstance(node, ast.ForStmt):
        return (
            _has_control_flow_escape(node.init, in_loop)
            or _has_control_flow_escape(node.condition, in_loop=True)
            or _has_control_flow_escape(node.step, in_loop=True)
            or _has_control_flow_escape(node.body, in_loop=True)
        )
    if isinstance(node, ast.ForRangeStmt):
        return (
            _has_control_flow_escape(node.start, in_loop)
            or _has_control_flow_escape(node.end, in_loop)
            or _has_control_flow_escape(node.step, in_loop)
            or _has_control_flow_escape(node.body, in_loop=True)
        )
    if isinstance(node, ast.RepeatStmt):
        return (
            _has_control_flow_escape(node.count, in_loop)
            or _has_control_flow_escape(node.body, in_loop=True)
        )
    if isinstance(node, ast.UnsafeBlock):
        return _has_control_flow_escape(node.body, in_loop)
    if isinstance(node, ast.DeferStmt):
        return _has_control_flow_escape(node.body, in_loop=False)
    if isinstance(node, ast.ExprStmt):
        return _has_control_flow_escape(node.expr, in_loop)
    if isinstance(node, ast.MatchExpr):
        return (
            _has_control_flow_escape(node.subject, in_loop)
            or any(
                _has_control_flow_escape(a.guard, in_loop) or _has_control_flow_escape(a.body, in_loop)
                for a in node.arms
            )
        )
    if isinstance(node, ast.LetDecl):
        return _has_control_flow_escape(node.value, in_loop)
    if isinstance(node, ast.Binary):
        return _has_control_flow_escape(node.left, in_loop) or _has_control_flow_escape(node.right, in_loop)
    if isinstance(node, (ast.Unary, ast.AddrOfExpr, ast.DerefExpr, ast.MoveExpr)):
        return _has_control_flow_escape(node.operand, in_loop)
    if isinstance(node, ast.Ternary):
        return (
            _has_control_flow_escape(node.condition, in_loop)
            or _has_control_flow_escape(node.then_expr, in_loop)
            or _has_control_flow_escape(node.else_expr, in_loop)
        )
    if isinstance(node, ast.AssignExpr):
        return _has_control_flow_escape(node.target, in_loop) or _has_control_flow_escape(node.value, in_loop)
    if isinstance(node, ast.UpdateExpr):
        return _has_control_flow_escape(node.target, in_loop)
    if isinstance(node, ast.CastExpr):
        return _has_control_flow_escape(node.expr, in_loop)
    if isinstance(node, ast.Call):
        return _has_control_flow_escape(node.callee, in_loop) or any(
            _has_control_flow_escape(a, in_loop) for a in node.args
        )
    if isinstance(node, ast.Dot):
        return _has_control_flow_escape(node.obj, in_loop)
    if isinstance(node, ast.Index):
        return _has_control_flow_escape(node.obj, in_loop) or _has_control_flow_escape(node.index, in_loop)
    if isinstance(node, ast.SliceExpr):
        return (
            _has_control_flow_escape(node.target, in_loop)
            or _has_control_flow_escape(node.start, in_loop)
            or _has_control_flow_escape(node.end, in_loop)
        )
    if isinstance(node, ast.StructInitExpr):
        return any(_has_control_flow_escape(fe, in_loop) for _, fe in node.fields)
    if isinstance(node, ast.EnumVariantExpr):
        return any(_has_control_flow_escape(a, in_loop) for a in node.args) or any(
            _has_control_flow_escape(fe, in_loop) for _, fe in node.named_args
        )
    if isinstance(node, ast.ListLiteral):
        return any(_has_control_flow_escape(el, in_loop) for el in node.elements)
    if isinstance(node, ast.ArrayRepeatExpr):
        return _has_control_flow_escape(node.value, in_loop)
    return False


def _collect_value_deps(t: ast.TypeExpr, out: Set[str]) -> None:
    """Kumpulkan ketergantungan tipe by-value (untuk urutan topologis definisi C++)."""
    if t is None:
        return
    if isinstance(t, ast.TypeNamed):
        if t.name in ("Opsi", "Hasil"):
            for a in t.type_args:
                _collect_value_deps(a, out)
        else:
            out.add(t.name)
            for a in t.type_args:
                _collect_value_deps(a, out)
    elif isinstance(t, ast.TypeArray):
        _collect_value_deps(t.elem, out)
    elif isinstance(t, ast.TypeOptional):
        _collect_value_deps(t.inner, out)


# ---------------------------------------------------------------- Freestanding Preamble
_FREESTANDING_RUNTIME = r"""// Dihasilkan oleh Mohede v3.0.0 — Freestanding Bare-Metal Compiler (profil inti)
// Nol libc, nol STL, nol heap, nol exception, nol RTTI.

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

#ifndef MHD_AMAN
#define MHD_AMAN __MHD_AMAN_DEFAULT__
#endif

[[noreturn]] static inline void mhd_panik(
    const char* pesan, const char* berkas, uint32_t baris
) noexcept;

// --- Pemetaan tipe unsigned bebas <type_traits> ---
template<typename T> struct MhdMakeUnsigned { using type = T; };
template<> struct MhdMakeUnsigned<signed char>        { using type = unsigned char; };
template<> struct MhdMakeUnsigned<short>              { using type = unsigned short; };
template<> struct MhdMakeUnsigned<int>                { using type = unsigned int; };
template<> struct MhdMakeUnsigned<long>               { using type = unsigned long; };
template<> struct MhdMakeUnsigned<long long>          { using type = unsigned long long; };

template<typename T> struct MhdRemoveCV                 { using type = T; };
template<typename T> struct MhdRemoveCV<const T>        { using type = T; };
template<typename T> struct MhdRemoveCV<volatile T>     { using type = T; };
template<typename T> struct MhdRemoveCV<const volatile T> { using type = T; };

template<typename A, typename B> struct MhdIsSame { static constexpr bool value = false; };
template<typename A> struct MhdIsSame<A, A>       { static constexpr bool value = true; };

template<typename Sig> using MhdFnPtr = Sig*;

// --- Array berukuran tetap [T; N] ---
template<typename T, size_t N>
struct MhdArray {
    T elem[N];
    static constexpr size_t panjang = N;

    constexpr T& operator[](size_t idx) noexcept {
#if MHD_AMAN
        if (idx >= N) {
            mhd_panik("indeks array di luar batas", "<inti>", 0);
        }
#endif
        return elem[idx];
    }
    constexpr const T& operator[](size_t idx) const noexcept {
#if MHD_AMAN
        if (idx >= N) {
            mhd_panik("indeks array di luar batas", "<inti>", 0);
        }
#endif
        return elem[idx];
    }
};

template<typename T>
struct MhdArray<T, 0> {
    static constexpr size_t panjang = 0;
    uint8_t _kosong;
};

template<typename T, size_t N>
static inline constexpr MhdArray<T, N> mhd_arr_ulang(const T& val) noexcept {
    MhdArray<T, N> out{};
    for (size_t i = 0; i < N; ++i) {
        out.elem[i] = val;
    }
    return out;
}

// --- Irisan non-owning &[T] / &tetap [T] ---
template<typename T>
struct MhdIrisan {
    T* data;
    size_t panjang;

    constexpr MhdIrisan() noexcept : data(nullptr), panjang(0) {}
    constexpr MhdIrisan(T* d, size_t n) noexcept : data(d), panjang(n) {}

    template<typename U>
    constexpr MhdIrisan(const MhdIrisan<U>& other) noexcept
        requires (!MhdIsSame<T, U>::value && MhdIsSame<T, const U>::value)
        : data(other.data), panjang(other.panjang) {}

    constexpr T& operator[](size_t idx) const noexcept {
#if MHD_AMAN
        if (idx >= panjang) {
            mhd_panik("indeks irisan di luar batas", "<inti>", 0);
        }
#endif
        return data[idx];
    }

    constexpr MhdIrisan<T> iris(size_t mulai, size_t akhir) const noexcept {
#if MHD_AMAN
        if (mulai > akhir || akhir > panjang) {
            mhd_panik("batas irisan di luar jangkauan", "<inti>", 0);
        }
#endif
        return MhdIrisan<T>{ data + mulai, akhir - mulai };
    }
};

template<typename T, size_t N>
static inline constexpr MhdIrisan<T> mhd_iris_arr(
    MhdArray<T, N>& arr, size_t mulai, size_t akhir
) noexcept {
#if MHD_AMAN
    if (mulai > akhir || akhir > N) {
        mhd_panik("batas irisan array di luar jangkauan", "<inti>", 0);
    }
#endif
    return MhdIrisan<T>{ arr.elem + mulai, akhir - mulai };
}

template<typename T, size_t N>
static inline constexpr MhdIrisan<const T> mhd_iris_arr(
    const MhdArray<T, N>& arr, size_t mulai, size_t akhir
) noexcept {
#if MHD_AMAN
    if (mulai > akhir || akhir > N) {
        mhd_panik("batas irisan array di luar jangkauan", "<inti>", 0);
    }
#endif
    return MhdIrisan<const T>{ arr.elem + mulai, akhir - mulai };
}

// --- Opsional T? / Opsi<T> ---
template<typename T>
struct MhdOpsi {
    T nilai;
    bool ada;

    static constexpr MhdOpsi<T> buat_ada(T v) noexcept {
        return MhdOpsi<T>{ v, true };
    }
    static constexpr MhdOpsi<T> buat_kosong() noexcept {
        return MhdOpsi<T>{ T{}, false };
    }
    constexpr bool operator==(const MhdOpsi<T>& o) const noexcept {
        if (ada != o.ada) return false;
        return !ada || (nilai == o.nilai);
    }
    constexpr bool operator!=(const MhdOpsi<T>& o) const noexcept {
        return !(*this == o);
    }
};

template<>
struct MhdOpsi<void> {
    bool ada;

    static constexpr MhdOpsi<void> buat_ada() noexcept {
        return MhdOpsi<void>{ true };
    }
    static constexpr MhdOpsi<void> buat_kosong() noexcept {
        return MhdOpsi<void>{ false };
    }
    constexpr bool operator==(const MhdOpsi<void>& o) const noexcept {
        return ada == o.ada;
    }
    constexpr bool operator!=(const MhdOpsi<void>& o) const noexcept {
        return ada != o.ada;
    }
};

// --- Hasil<T, E> (zero-allocation, C-ABI compatible) ---
template<typename T, typename E>
struct MhdHasil {
    bool ok;
    union {
        T nilai;
        E galat;
    };

    static constexpr MhdHasil<T, E> buat_ok(T v) noexcept {
        MhdHasil<T, E> r{};
        r.ok = true;
        r.nilai = v;
        return r;
    }
    static constexpr MhdHasil<T, E> buat_galat(E e) noexcept {
        MhdHasil<T, E> r{};
        r.ok = false;
        r.galat = e;
        return r;
    }
};

template<typename E>
struct MhdHasil<void, E> {
    bool ok;
    union {
        uint8_t _kosong;
        E galat;
    };

    static constexpr MhdHasil<void, E> buat_ok() noexcept {
        MhdHasil<void, E> r{};
        r.ok = true;
        return r;
    }
    static constexpr MhdHasil<void, E> buat_galat(E e) noexcept {
        MhdHasil<void, E> r{};
        r.ok = false;
        r.galat = e;
        return r;
    }
};

template<typename T>
struct MhdHasil<T, void> {
    bool ok;
    union {
        T nilai;
        uint8_t _kosong;
    };

    static constexpr MhdHasil<T, void> buat_ok(T v) noexcept {
        MhdHasil<T, void> r{};
        r.ok = true;
        r.nilai = v;
        return r;
    }
    static constexpr MhdHasil<T, void> buat_galat() noexcept {
        MhdHasil<T, void> r{};
        r.ok = false;
        return r;
    }
};

template<>
struct MhdHasil<void, void> {
    bool ok;

    static constexpr MhdHasil<void, void> buat_ok() noexcept {
        return MhdHasil<void, void>{ true };
    }
    static constexpr MhdHasil<void, void> buat_galat() noexcept {
        return MhdHasil<void, void>{ false };
    }
};

// --- Penjaga scope LIFO deterministik `tunda` (defer) ---
template<typename F>
struct MhdTunda {
    F fn;
    explicit MhdTunda(F f) noexcept : fn(f) {}
    ~MhdTunda() noexcept { fn(); }
    MhdTunda(const MhdTunda&) = delete;
    MhdTunda& operator=(const MhdTunda&) = delete;
};

template<typename F>
static inline MhdTunda<F> mhd_buat_tunda(F fn) noexcept {
    return MhdTunda<F>(fn);
}

// --- Panjang string freestanding ---
static inline size_t mhd_strlen(const char* s) noexcept {
    if (!s) return 0;
    size_t n = 0;
    while (s[n] != '\0') {
        ++n;
    }
    return n;
}

// --- Operasi memori freestanding murni (bebas libc) ---
static inline uint8_t* mhd_memcpy(uint8_t* dst, const uint8_t* src, size_t n) noexcept {
    for (size_t i = 0; i < n; ++i) {
        dst[i] = src[i];
        asm volatile("" ::: "memory");
    }
    return dst;
}

static inline uint8_t* mhd_memset(uint8_t* dst, uint8_t val, size_t n) noexcept {
    for (size_t i = 0; i < n; ++i) {
        dst[i] = val;
        asm volatile("" ::: "memory");
    }
    return dst;
}

static inline uint8_t* mhd_memmove(uint8_t* dst, const uint8_t* src, size_t n) noexcept {
    if (dst == src || n == 0) return dst;
    if (reinterpret_cast<uintptr_t>(dst) < reinterpret_cast<uintptr_t>(src)) {
        for (size_t i = 0; i < n; ++i) {
            dst[i] = src[i];
            asm volatile("" ::: "memory");
        }
    } else {
        for (size_t i = n; i > 0; --i) {
            dst[i - 1] = src[i - 1];
            asm volatile("" ::: "memory");
        }
    }
    return dst;
}

static inline int32_t mhd_memcmp(const uint8_t* a, const uint8_t* b, size_t n) noexcept {
    for (size_t i = 0; i < n; ++i) {
        if (a[i] != b[i]) {
            return (a[i] < b[i]) ? -1 : 1;
        }
    }
    return 0;
}

// --- Aritmetika wrapping dua-komplemen (+%, -%, *%) — bebas UB ---
template<typename T>
static inline constexpr T mhd_wrap_add(T a, T b) noexcept {
    using U = typename MhdMakeUnsigned<T>::type;
    return static_cast<T>(static_cast<U>(static_cast<U>(a) + static_cast<U>(b)));
}

template<typename T>
static inline constexpr T mhd_wrap_sub(T a, T b) noexcept {
    using U = typename MhdMakeUnsigned<T>::type;
    return static_cast<T>(static_cast<U>(static_cast<U>(a) - static_cast<U>(b)));
}

template<typename T>
static inline constexpr T mhd_wrap_mul(T a, T b) noexcept {
    using U = typename MhdMakeUnsigned<T>::type;
    return static_cast<T>(static_cast<U>(static_cast<U>(a) * static_cast<U>(b)));
}

// --- Aritmetika terperiksa (MHD_AMAN=1) / langsung mesin (MHD_AMAN=0) ---
template<typename T>
static inline constexpr T mhd_add(T a, T b) noexcept {
#if MHD_AMAN
    T res{};
    if (__builtin_add_overflow(a, b, &res)) {
        mhd_panik("luapan aritmetika pada penjumlahan (+)", "<inti>", 0);
    }
    return res;
#else
    return static_cast<T>(a + b);
#endif
}

template<typename T>
static inline constexpr T mhd_sub(T a, T b) noexcept {
#if MHD_AMAN
    T res{};
    if (__builtin_sub_overflow(a, b, &res)) {
        mhd_panik("luapan aritmetika pada pengurangan (-)", "<inti>", 0);
    }
    return res;
#else
    return static_cast<T>(a - b);
#endif
}

template<typename T>
static inline constexpr T mhd_mul(T a, T b) noexcept {
#if MHD_AMAN
    T res{};
    if (__builtin_mul_overflow(a, b, &res)) {
        mhd_panik("luapan aritmetika pada perkalian (*)", "<inti>", 0);
    }
    return res;
#else
    return static_cast<T>(a * b);
#endif
}

template<typename T>
static inline constexpr T mhd_div(T a, T b) noexcept {
#if MHD_AMAN
    if (b == 0) {
        mhd_panik("pembagian dengan nol (/)", "<inti>", 0);
    }
    if constexpr (static_cast<T>(-1) < static_cast<T>(0)) {
        using U = typename MhdMakeUnsigned<T>::type;
        constexpr T t_min = static_cast<T>(static_cast<U>(1) << (sizeof(T) * 8 - 1));
        if (a == t_min && b == static_cast<T>(-1)) {
            mhd_panik("luapan aritmetika pada pembagian (/)", "<inti>", 0);
        }
    }
#endif
    return static_cast<T>(a / b);
}

template<typename T>
static inline constexpr T mhd_mod(T a, T b) noexcept {
#if MHD_AMAN
    if (b == 0) {
        mhd_panik("sisa bagi dengan nol (%)", "<inti>", 0);
    }
    if constexpr (static_cast<T>(-1) < static_cast<T>(0)) {
        using U = typename MhdMakeUnsigned<T>::type;
        constexpr T t_min = static_cast<T>(static_cast<U>(1) << (sizeof(T) * 8 - 1));
        if (a == t_min && b == static_cast<T>(-1)) {
            return static_cast<T>(0);
        }
    }
#endif
    return static_cast<T>(a % b);
}

template<typename T, typename S>
static inline constexpr T mhd_shl(T a, S s) noexcept {
#if MHD_AMAN
    if (static_cast<uint64_t>(s) >= sizeof(T) * 8) {
        mhd_panik("geser bit kiri (<<) melebihi lebar tipe", "<inti>", 0);
    }
#endif
    using U = typename MhdMakeUnsigned<T>::type;
    return static_cast<T>(static_cast<U>(a) << s);
}

template<typename T, typename S>
static inline constexpr T mhd_shr(T a, S s) noexcept {
#if MHD_AMAN
    if (static_cast<uint64_t>(s) >= sizeof(T) * 8) {
        mhd_panik("geser bit kanan (>>) melebihi lebar tipe", "<inti>", 0);
    }
#endif
    return static_cast<T>(a >> s);
}

// --- Akses MMIO volatil ---
template<typename T>
static inline T mhd_baca_volatil(const volatile T* ptr) noexcept {
    return *ptr;
}

template<typename T, typename V>
static inline void mhd_tulis_volatil(volatile T* ptr, V val) noexcept {
    *ptr = static_cast<T>(val);
}

// --- Operasi atomik perangkat keras (GCC builtins) ---
template<int Ord, typename T>
static inline typename MhdRemoveCV<T>::type mhd_atomik_muat(const T* p) noexcept {
    return __atomic_load_n(p, Ord);
}

template<int Ord, typename T, typename V>
static inline void mhd_atomik_simpan(T* p, V v) noexcept {
    __atomic_store_n(p, static_cast<typename MhdRemoveCV<T>::type>(v), Ord);
}

template<int Ord, typename T, typename V>
static inline typename MhdRemoveCV<T>::type mhd_atomik_tukar(T* p, V v) noexcept {
    return __atomic_exchange_n(p, static_cast<typename MhdRemoveCV<T>::type>(v), Ord);
}

template<int Ord, typename T, typename V>
static inline typename MhdRemoveCV<T>::type mhd_atomik_tambah(T* p, V v) noexcept {
    return __atomic_fetch_add(p, static_cast<typename MhdRemoveCV<T>::type>(v), Ord);
}

template<int Ord, typename T, typename V>
static inline typename MhdRemoveCV<T>::type mhd_atomik_kurang(T* p, V v) noexcept {
    return __atomic_fetch_sub(p, static_cast<typename MhdRemoveCV<T>::type>(v), Ord);
}

template<int SuccOrd, int FailOrd, typename T, typename V>
static inline bool mhd_atomik_cas(T* p, T* expected, V desired) noexcept {
    return __atomic_compare_exchange_n(
        p, expected, static_cast<typename MhdRemoveCV<T>::type>(desired),
        false, SuccOrd, FailOrd
    );
}

// --- Port I/O & instruksi CPU x86-64 ---
#if defined(__x86_64__) || defined(__i386__)
static inline uint8_t mhd_port_baca_u8(uint16_t port) noexcept {
    uint8_t val = 0;
    asm volatile("inb %1, %0" : "=a"(val) : "Nd"(port));
    return val;
}

static inline void mhd_port_tulis_u8(uint16_t port, uint8_t val) noexcept {
    asm volatile("outb %0, %1" : : "a"(val), "Nd"(port));
}

static inline uint16_t mhd_port_baca_u16(uint16_t port) noexcept {
    uint16_t val = 0;
    asm volatile("inw %1, %0" : "=a"(val) : "Nd"(port));
    return val;
}

static inline void mhd_port_tulis_u16(uint16_t port, uint16_t val) noexcept {
    asm volatile("outw %0, %1" : : "a"(val), "Nd"(port));
}

static inline void mhd_cpu_henti() noexcept {
    asm volatile("hlt");
}

static inline void mhd_interupsi_mati() noexcept {
    asm volatile("cli" ::: "memory");
}

static inline void mhd_interupsi_hidup() noexcept {
    asm volatile("sti" ::: "memory");
}

static inline void mhd_cpu_jeda() noexcept {
    asm volatile("pause");
}
#endif
"""


# ---------------------------------------------------------------- Emitter C++23 Freestanding
class FreestandingEmitter:
    """Penghasil C++23 freestanding murni dari `IRModule`."""

    def __init__(
        self,
        ir_mod: IRModule,
        safety_mode: str = "aman",
        host_test: bool = False,
        export_utama: bool = False,
    ):
        self.ir = ir_mod
        self.safety_mode = safety_mode
        self.host_test = host_test
        self.export_utama = export_utama
        self._tmp_id = 0
        if ir_mod.layout_engine is not None:
            self._layout = ir_mod.layout_engine
            self._const_env = dict(self._layout.const_env)
        else:
            self._const_env = {
                "arsitektur": ir_mod.target_arch,
                "ukuran_pointer": 4 if ir_mod.target_arch in ("x86", "i386", "i686", "arm", "armv7", "riscv32", "wasm32") else 8,
            }
            self._layout = LayoutEngine(target_arch=ir_mod.target_arch, const_env=self._const_env)
            for sname, st_ir in ir_mod.structs.items():
                self._layout._struct_cache[sname] = st_ir
                self._layout._struct_decls[sname] = ast.StructDecl(sname, [], [], st_ir.attrs, st_ir.line, st_ir.col)
            for uname, un_ir in ir_mod.unions.items():
                self._layout._union_cache[uname] = un_ir
                self._layout._union_decls[uname] = ast.UnionDecl(uname, [], un_ir.attrs, un_ir.line, un_ir.col)
            for ename, en_ir in ir_mod.enums.items():
                self._layout._enum_cache[ename] = en_ir
                self._layout._enum_decls[ename] = ast.EnumDecl(ename, [], [], en_ir.attrs, en_ir.line, en_ir.col)
        # Pastikan seluruh konstanta `statis tetap` (termasuk forward reference) terisi di const_env
        pending_consts = [st for st in ir_mod.statics if st.is_const and st.value is not None]
        for st in pending_consts:
            if isinstance(st.type_expr, ast.TypePrimitive) and normalize_primitive_name(st.type_expr.name) in INT_TYPES:
                self._layout.set_const_type(st.name, st.type_expr.name)
        for _ in range(max(len(pending_consts), 1)):
            progressed = False
            for st in pending_consts:
                if st.name in self._const_env:
                    continue
                try:
                    val = eval_const_expr(st.value, self._layout, self._const_env)
                    self._const_env[st.name] = val
                    self._layout.set_const(st.name, val)
                    progressed = True
                except ConstEvalError:
                    pass
            if not progressed:
                break
        self._hoisted_strings: List[str] = []
        self._fn_map: Dict[str, IRFunction] = {f.name: f for f in ir_mod.functions}
        self._extern_names: Set[str] = {e.name for e in ir_mod.externs}
        self._static_map: Dict[str, IRStatic] = {s.name: s for s in ir_mod.statics}
        self._current_fn: Optional[IRFunction] = None

    def _fresh(self, prefix: str = "_mhd_t") -> str:
        self._tmp_id += 1
        return f"{prefix}_{self._tmp_id}"

    # ------------------------------------------------------------ Tipe -> C++
    def _cpp_type(self, t: Optional[ast.TypeExpr]) -> str:
        if t is None:
            return "void"
        if isinstance(t, ast.TypePrimitive):
            norm = normalize_primitive_name(t.name)
            return _PRIM_CPP.get(norm, norm)
        if isinstance(t, ast.TypePointer):
            inner_s = self._cpp_type(t.inner)
            quals = []
            if t.is_const:
                quals.append("const")
            if t.is_volatile:
                quals.append("volatile")
            if quals:
                return f"{inner_s} {' '.join(quals)}*"
            return f"{inner_s}*"
        if isinstance(t, ast.TypeArray):
            elem_s = self._cpp_type(t.elem)
            length = eval_const_expr(t.length, self._layout, self._const_env)
            return f"MhdArray<{elem_s}, {int(length)}>"
        if isinstance(t, ast.TypeSlice):
            elem_s = self._cpp_type(t.elem)
            if t.is_const:
                return f"MhdIrisan<const {elem_s}>"
            return f"MhdIrisan<{elem_s}>"
        if isinstance(t, ast.TypeOptional):
            return f"MhdOpsi<{self._cpp_type(t.inner)}>"
        if isinstance(t, ast.TypeNamed):
            if t.name == "Opsi" and len(t.type_args) == 1:
                return f"MhdOpsi<{self._cpp_type(t.type_args[0])}>"
            if t.name == "Hasil" and len(t.type_args) == 2:
                return f"MhdHasil<{self._cpp_type(t.type_args[0])}, {self._cpp_type(t.type_args[1])}>"
            return _ident(t.name)
        if isinstance(t, ast.TypeFn):
            ret_s = self._cpp_type(t.return_type) if t.return_type is not None else "void"
            params_s = ", ".join(self._cpp_type(p) for p in t.param_types)
            return f"MhdFnPtr<{ret_s}({params_s})>"
        return "void"

    # ------------------------------------------------------------ Urutan tipe topologis
    def _ordered_type_decls(self) -> List[Tuple[str, str]]:
        raw: List[Tuple[str, str]] = [
            (k, n) for (k, n) in self.ir.decl_order
            if k in ("struktur", "gabungan", "enum")
        ]
        kind_by_name: Dict[str, str] = {n: k for k, n in raw}
        order_idx: Dict[str, int] = {n: i for i, (_, n) in enumerate(raw)}
        deps: Dict[str, Set[str]] = {n: set() for _, n in raw}

        for name, st in self.ir.structs.items():
            for f in st.fields:
                _collect_value_deps(f.type_expr, deps[name])
        for name, un in self.ir.unions.items():
            for f in un.fields:
                _collect_value_deps(f.type_expr, deps[name])
        for name, en in self.ir.enums.items():
            if en.is_tagged_union:
                for v in en.variants:
                    for tt in v.tuple_types:
                        _collect_value_deps(tt, deps[name])
                    for sf in v.struct_fields:
                        _collect_value_deps(sf.type_expr, deps[name])

        # Filter deps to known module types
        for name in list(deps.keys()):
            deps[name] = {d for d in deps[name] if d in kind_by_name and d != name}

        emitted: Set[str] = set()
        result: List[Tuple[str, str]] = []

        def visit(n: str, stack: Set[str]) -> None:
            if n in emitted or n in stack:
                return
            stack.add(n)
            for d in sorted(deps.get(n, set()), key=lambda x: order_idx.get(x, 0)):
                visit(d, stack)
            stack.discard(n)
            emitted.add(n)
            result.append((kind_by_name[n], n))

        for _, name in raw:
            visit(name, set())
        return result

    def _ordered_statics(self) -> List[IRStatic]:
        """Urutkan `statis` secara topologis agar referensi maju `statis tetap` / `&STATIS` valid di C++."""
        by_name: Dict[str, IRStatic] = {s.name: s for s in self.ir.statics}
        order_idx: Dict[str, int] = {s.name: i for i, s in enumerate(self.ir.statics)}
        deps: Dict[str, Set[str]] = {s.name: set() for s in self.ir.statics}

        def walk_refs(node: Any, out: Set[str]) -> None:
            if node is None:
                return
            if isinstance(node, ast.Var):
                if node.name in by_name:
                    out.add(node.name)
                return
            if isinstance(node, ast.TypeArray):
                walk_refs(node.elem, out)
                walk_refs(node.length, out)
                return
            if isinstance(node, (ast.TypePointer, ast.TypeSlice, ast.TypeOptional)):
                walk_refs(getattr(node, "inner", getattr(node, "elem", None)), out)
                return
            if isinstance(node, ast.TypeNamed):
                for a in node.type_args:
                    walk_refs(a, out)
                return
            if isinstance(node, ast.Binary):
                walk_refs(node.left, out)
                walk_refs(node.right, out)
            elif isinstance(node, (ast.Unary, ast.AddrOfExpr, ast.DerefExpr, ast.MoveExpr)):
                walk_refs(node.operand, out)
            elif isinstance(node, ast.Ternary):
                walk_refs(node.condition, out)
                walk_refs(node.then_expr, out)
                walk_refs(node.else_expr, out)
            elif isinstance(node, ast.CastExpr):
                walk_refs(node.expr, out)
                walk_refs(node.target_type, out)
            elif isinstance(node, ast.Call):
                walk_refs(node.callee, out)
                for a in node.args:
                    walk_refs(a, out)
            elif isinstance(node, ast.Dot):
                walk_refs(node.obj, out)
            elif isinstance(node, ast.Index):
                walk_refs(node.obj, out)
                walk_refs(node.index, out)
            elif isinstance(node, ast.SliceExpr):
                walk_refs(node.target, out)
                walk_refs(node.start, out)
                walk_refs(node.end, out)
            elif isinstance(node, ast.StructInitExpr):
                for _, fe in node.fields:
                    walk_refs(fe, out)
            elif isinstance(node, ast.EnumVariantExpr):
                for a in node.args:
                    walk_refs(a, out)
                for _, fe in node.named_args:
                    walk_refs(fe, out)
            elif isinstance(node, ast.ListLiteral):
                for el in node.elements:
                    walk_refs(el, out)
            elif isinstance(node, ast.ArrayRepeatExpr):
                walk_refs(node.value, out)
                walk_refs(node.count, out)

        for st in self.ir.statics:
            walk_refs(st.type_expr, deps[st.name])
            walk_refs(st.value, deps[st.name])
            deps[st.name].discard(st.name)

        emitted: Set[str] = set()
        result: List[IRStatic] = []

        def visit_st(n: str, stack: Set[str]) -> None:
            if n in emitted or n in stack:
                return
            stack.add(n)
            for d in sorted(deps.get(n, set()), key=lambda x: order_idx.get(x, 0)):
                visit_st(d, stack)
            stack.discard(n)
            emitted.add(n)
            result.append(by_name[n])

        for st in self.ir.statics:
            visit_st(st.name, set())
        return result

    # ------------------------------------------------------------ Emisi Modul Lengkap
    def emit(self) -> str:
        aman_default = "1" if self.safety_mode == "aman" else "0"
        out: List[str] = [_FREESTANDING_RUNTIME.replace("__MHD_AMAN_DEFAULT__", aman_default)]

        ordered_types = self._ordered_type_decls()

        # 1. Forward declarations untuk seluruh tipe
        if ordered_types:
            out.append("// --- Deklarasi Maju Tipe ---")
            for kind, name in ordered_types:
                cname = _ident(name)
                if kind == "struktur":
                    out.append(f"struct {cname};")
                elif kind == "gabungan":
                    out.append(f"union {cname};")
                elif kind == "enum":
                    en = self.ir.enums[name]
                    if en.is_tagged_union or _is_aligned_unit_enum(en):
                        out.append(f"struct {cname};")
                    else:
                        out.append(f"enum class {cname} : int32_t;")
            out.append("")

        # 2. Definisi tipe + static_assert ABI layout
        if ordered_types:
            out.append("// --- Definisi Tipe & Verifikasi Tata Letak ABI ---")
            for kind, name in ordered_types:
                if kind == "struktur":
                    out.append(self._emit_struct(self.ir.structs[name]))
                elif kind == "gabungan":
                    out.append(self._emit_union(self.ir.unions[name]))
                elif kind == "enum":
                    out.append(self._emit_enum(self.ir.enums[name]))
            out.append("")

        # 3. Deklarasi eksternal "C"
        if self.ir.externs:
            out.append("// --- Deklarasi Eksternal (FFI) ---")
            for ext in self.ir.externs:
                out.append(self._emit_extern(ext))
            out.append("")

        # 4. Deklarasi maju seluruh fungsi
        if self.ir.functions:
            out.append("// --- Deklarasi Maju Fungsi ---")
            for fn in self.ir.functions:
                out.append(self._emit_fn_signature(fn, is_decl=True) + ";")
            out.append("")

        # 5. Definisi mhd_panik (memanggil @panik bila ada dan bukan host_test)
        out.append(self._emit_panic_impl())
        out.append("")

        # 6. Variabel & konstanta statis (terurut topologis untuk referensi maju)
        statics_block: List[str] = []
        if self.ir.statics:
            statics_block.append("// --- Data Statis ---")
            for st in self._ordered_statics():
                statics_block.append(self._emit_static(st))
            statics_block.append("")

        if self._hoisted_strings:
            out.append("// --- Literal Byte Statis ---")
            out.extend(self._hoisted_strings)
            out.append("")
        out.extend(statics_block)

        # 7. pastikan_kompilasi -> static_assert
        if self.ir.asserts:
            out.append("// --- Asersi Waktu Kompilasi (pastikan_kompilasi) ---")
            for ca in self.ir.asserts:
                cond_cpp = self._emit_const_expr(ca.condition_expr)
                msg = _c_escape(ca.message or "pastikan_kompilasi gagal")
                out.append(f'static_assert({cond_cpp}, "{msg}");')
            out.append("")

        # 8. Definisi fungsi
        if self.ir.functions:
            out.append("// --- Definisi Fungsi ---")
            for fn in self.ir.functions:
                out.append(self._emit_function(fn))
                out.append("")

        return "\n".join(out).rstrip() + "\n"

    # ------------------------------------------------------------ Struktur / Gabungan / Enum
    def _emit_struct(self, st: IRStruct) -> str:
        cname = _ident(st.name)
        mods: List[str] = []
        if st.explicit_align is not None:
            mods.append(f"alignas({st.explicit_align})")
        if st.is_packed:
            mods.append("__attribute__((packed))")
        mod_s = (" " + " ".join(mods)) if mods else ""
        lines = [f"struct{mod_s} {cname} {{"]
        for f in st.fields:
            ft = self._cpp_type(f.type_expr)
            fname = _ident(f.name)
            if f.bit_width is not None:
                lines.append(f"    {ft} {fname} : {f.bit_width};")
            else:
                lines.append(f"    {ft} {fname};")
        lines.append("};")
        lines.append(
            f'static_assert(sizeof({cname}) == {st.size} && alignof({cname}) == {st.align}, '
            f'"tata letak struktur {st.name} tidak sesuai IR");'
        )
        for f in st.fields:
            if f.bit_width is None:
                fname = _ident(f.name)
                lines.append(
                    f'static_assert(offsetof({cname}, {fname}) == {f.offset}, '
                    f'"offset bidang {st.name}.{f.name} tidak sesuai IR");'
                )
        return "\n".join(lines)

    def _emit_union(self, un: IRUnion) -> str:
        cname = _ident(un.name)
        mods: List[str] = []
        if un.explicit_align is not None:
            mods.append(f"alignas({un.explicit_align})")
        if un.is_packed:
            mods.append("__attribute__((packed))")
        mod_s = (" " + " ".join(mods)) if mods else ""
        lines = [f"union{mod_s} {cname} {{"]
        for f in un.fields:
            lines.append(f"    {self._cpp_type(f.type_expr)} {_ident(f.name)};")
        lines.append("};")
        lines.append(
            f'static_assert(sizeof({cname}) == {un.size} && alignof({cname}) == {un.align}, '
            f'"tata letak gabungan {un.name} tidak sesuai IR");'
        )
        return "\n".join(lines)

    def _emit_enum(self, en: IREnum) -> str:
        cname = _ident(en.name)
        if not en.is_tagged_union:
            if _is_aligned_unit_enum(en):
                lines = [f"struct alignas({en.align}) {cname} {{"]
                lines.append("    int32_t _tag;")
                lines.append(f"    constexpr bool operator==(const {cname}&) const noexcept = default;")
                lines.append(f"    constexpr bool operator!=(const {cname}&) const noexcept = default;")
                for v in en.variants:
                    lines.append(
                        f"    static constexpr {cname} buat_{v.name}() noexcept {{ return {cname}{{ {v.tag} }}; }}"
                    )
                lines.append("};")
                lines.append(
                    f'static_assert(sizeof({cname}) == {en.size} && alignof({cname}) == {en.align}, '
                    f'"tata letak enum {en.name} tidak sesuai IR");'
                )
                return "\n".join(lines)
            lines = [f"enum class {cname} : int32_t {{"]
            for v in en.variants:
                lines.append(f"    {_ident(v.name)} = {v.tag},")
            lines.append("};")
            lines.append(
                f'static_assert(sizeof({cname}) == {en.size} && alignof({cname}) == {en.align}, '
                f'"tata letak enum {en.name} tidak sesuai IR");'
            )
            return "\n".join(lines)

        exp_align = None
        for attr in en.attrs:
            if attr.name == "sejajar" and len(attr.args) == 1:
                try:
                    val = eval_const_expr(attr.args[0], self._layout, self._const_env)
                    if isinstance(val, int):
                        exp_align = val if exp_align is None else max(exp_align, val)
                except ConstEvalError:
                    pass
        align_s = f" alignas({exp_align})" if exp_align is not None else ""
        lines = [f"struct{align_s} {cname} {{"]
        lines.append("    int32_t tag;")
        lines.append("    union Payload {")
        lines.append("        uint8_t _unit;")
        for v in en.variants:
            vmem = f"v_{v.name}"
            if v.payload_kind == "tuple":
                fields_s = " ".join(
                    f"{self._cpp_type(tt)} _{i};" for i, tt in enumerate(v.tuple_types)
                )
                lines.append(f"        struct {{ {fields_s} }} {vmem};")
            elif v.payload_kind == "struct":
                sf_parts = []
                for sf in v.struct_fields:
                    if sf.bit_width is not None:
                        sf_parts.append(f"{self._cpp_type(sf.type_expr)} {_ident(sf.name)} : {sf.bit_width};")
                    else:
                        sf_parts.append(f"{self._cpp_type(sf.type_expr)} {_ident(sf.name)};")
                fields_s = " ".join(sf_parts)
                lines.append(f"        struct {{ {fields_s} }} {vmem};")
        lines.append("    } payload;")

        # Factory methods untuk konstruksi varian bersih
        for v in en.variants:
            vmem = f"v_{v.name}"
            if v.payload_kind == "unit":
                lines.append(
                    f"    static constexpr {cname} buat_{v.name}() noexcept {{ "
                    f"{cname} r{{}}; r.tag = {v.tag}; return r; }}"
                )
            elif v.payload_kind == "tuple":
                params_s = ", ".join(
                    f"{self._cpp_type(tt)} _a{i}" for i, tt in enumerate(v.tuple_types)
                )
                inits_s = ", ".join(f"_a{i}" for i in range(len(v.tuple_types)))
                lines.append(
                    f"    static constexpr {cname} buat_{v.name}({params_s}) noexcept {{ "
                    f"{cname} r{{}}; r.tag = {v.tag}; r.payload.{vmem} = {{ {inits_s} }}; return r; }}"
                )
            elif v.payload_kind == "struct":
                params_s = ", ".join(
                    f"{self._cpp_type(sf.type_expr)} _f_{_ident(sf.name)}"
                    for sf in v.struct_fields
                )
                inits_s = ", ".join(
                    f"static_cast<{self._cpp_type(sf.type_expr)}>(_f_{_ident(sf.name)})"
                    if sf.bit_width is not None
                    else f"_f_{_ident(sf.name)}"
                    for sf in v.struct_fields
                )
                lines.append(
                    f"    static constexpr {cname} buat_{v.name}({params_s}) noexcept {{ "
                    f"{cname} r{{}}; r.tag = {v.tag}; r.payload.{vmem} = {{ {inits_s} }}; return r; }}"
                )

        lines.append("};")
        lines.append(
            f'static_assert(sizeof({cname}) == {en.size} && alignof({cname}) == {en.align}, '
            f'"tata letak enum {en.name} tidak sesuai IR");'
        )
        lines.append(
            f'static_assert(offsetof({cname}, payload) == {en.payload_offset}, '
            f'"offset muatan enum {en.name} tidak sesuai IR");'
        )
        return "\n".join(lines)

    # ------------------------------------------------------------ Calling Conv & Extern
    def _conv_attr(self, conv: Optional[str]) -> str:
        if not conv:
            return ""
        if conv == "sysv":
            return "__attribute__((sysv_abi))"
        if conv in ("win64", "uefi"):
            return "__attribute__((ms_abi))"
        if conv == "stdcall":
            return "__attribute__((stdcall))"
        if conv == "fastcall":
            return "__attribute__((fastcall))"
        return ""

    def _emit_extern(self, ext: IRExternFn) -> str:
        ret_s = self._cpp_type(ext.return_type)
        p_parts = [f"{self._cpp_type(pt)} {_ident(pn)}" for pn, pt in ext.params]
        if ext.is_variadic:
            p_parts.append("...")
        params_s = ", ".join(p_parts)
        conv = self._conv_attr(ext.calling_conv)
        conv_s = f"{conv} " if conv else ""
        abi = _c_escape(ext.abi or "C")
        return f'extern "{abi}" {conv_s}{ret_s} {ext.name}({params_s}) noexcept;'

    # ------------------------------------------------------------ Statis
    def _emit_static(self, st: IRStatic) -> str:
        t_s = self._cpp_type(st.type_expr)
        cname = _ident(st.name, preserve=st.is_export)
        align_s = f"alignas({st.explicit_align}) " if st.explicit_align is not None else ""
        sec_s = f'__attribute__((section("{_c_escape(st.section)}"), used)) ' if st.section else ""

        if st.value is not None:
            val_cpp = self._emit_expr(st.value, static_ctx=True, expected=st.type_expr)
            init_s = f" = {val_cpp}"
        else:
            init_s = " = {}"

        if st.is_const:
            if st.is_export:
                return f'extern "C" {align_s}{sec_s}constinit const {t_s} {cname}{init_s};'
            if st.section:
                return f"{align_s}static {sec_s}constinit const {t_s} {cname}{init_s};"
            return f"{align_s}static constexpr {t_s} {cname}{init_s};"

        if st.is_export:
            return f'extern "C" {align_s}{sec_s}constinit {t_s} {cname}{init_s};'
        return f"{align_s}static {sec_s}constinit {t_s} {cname}{init_s};"

    # ------------------------------------------------------------ Panic Implementation
    def _emit_panic_impl(self) -> str:
        panic_fn = next((f for f in self.ir.functions if f.is_panic_handler), None)
        lines = [
            "[[noreturn]] static inline void mhd_panik(",
            "    [[maybe_unused]] const char* pesan,",
            "    [[maybe_unused]] const char* berkas,",
            "    [[maybe_unused]] uint32_t baris",
            ") noexcept {",
        ]
        if self.host_test:
            lines.append("    __builtin_trap();")
        elif panic_fn is not None:
            call_args: List[str] = []
            if len(panic_fn.params) >= 1:
                p0_t = panic_fn.params[0][1]
                if isinstance(p0_t, ast.TypePointer):
                    call_args.append("reinterpret_cast<const uint8_t*>(pesan)")
                else:
                    call_args.append(
                        "MhdIrisan<const uint8_t>{ reinterpret_cast<const uint8_t*>(pesan), mhd_strlen(pesan) }"
                    )
            if len(panic_fn.params) >= 2:
                p1_t = panic_fn.params[1][1]
                if _is_int(p1_t):
                    call_args.append(f"static_cast<{self._cpp_type(p1_t)}>(baris)")
                elif isinstance(p1_t, ast.TypePointer):
                    call_args.append("reinterpret_cast<const uint8_t*>(berkas)")
                else:
                    call_args.append(
                        "MhdIrisan<const uint8_t>{ reinterpret_cast<const uint8_t*>(berkas), mhd_strlen(berkas) }"
                    )
            fn_cname = _ident(panic_fn.name, preserve=panic_fn.is_export or panic_fn.is_entry)
            lines.append(f"    {fn_cname}({', '.join(call_args)});")
        else:
            lines.append('#if defined(__x86_64__) || defined(__i386__)')
            lines.append('    for (;;) { asm volatile("cli; hlt"); }')
            lines.append('#else')
            lines.append('    for (;;) { asm volatile(""); }')
            lines.append('#endif')
        lines.append("}")
        return "\n".join(lines)

    # ------------------------------------------------------------ Fungsi
    def _is_extern_c_fn(self, fn: IRFunction) -> bool:
        if fn.is_export or fn.is_entry:
            return True
        if self.export_utama and fn.name == "utama":
            return True
        return False

    def _emit_fn_signature(self, fn: IRFunction, is_decl: bool = False) -> str:
        ext_c = self._is_extern_c_fn(fn)
        ret_s = self._cpp_type(fn.return_type)
        is_nr = _is_never(fn.return_type)

        prefix_parts: List[str] = []
        if ext_c:
            prefix_parts.append('extern "C"')
            if is_nr:
                prefix_parts.append("[[noreturn]]")
        else:
            if is_nr:
                prefix_parts.append("[[noreturn]]")
            prefix_parts.append("static")

        gnu_attrs: List[str] = []
        if fn.section:
            gnu_attrs.append(f'section("{_c_escape(fn.section)}")')
        if fn.is_naked:
            gnu_attrs.append("naked")
        if fn.is_interrupt:
            gnu_attrs.append("interrupt")
        if fn.calling_conv:
            if fn.calling_conv == "sysv":
                gnu_attrs.append("sysv_abi")
            elif fn.calling_conv in ("win64", "uefi"):
                gnu_attrs.append("ms_abi")
            elif fn.calling_conv in ("stdcall", "fastcall"):
                gnu_attrs.append(fn.calling_conv)
        if gnu_attrs:
            prefix_parts.append(f"__attribute__(({', '.join(gnu_attrs)}))")

        fn_name = "_start" if (fn.is_entry and fn.name == "_start") else _ident(fn.name, preserve=ext_c)
        p_parts = []
        for pname, pt in fn.params:
            maybe = "" if is_decl else "[[maybe_unused]] "
            p_parts.append(f"{maybe}{self._cpp_type(pt)} {_ident(pname)}")
        params_s = ", ".join(p_parts)
        return f"{' '.join(prefix_parts)} {ret_s} {fn_name}({params_s}) noexcept"

    def _emit_function(self, fn: IRFunction) -> str:
        prev_fn = self._current_fn
        self._current_fn = fn
        try:
            sig = self._emit_fn_signature(fn, is_decl=False)
            lines = [f"{sig} {{"]
            body_lines = self._emit_block_stmts(fn.body, indent=1)
            lines.extend(body_lines)
            if _is_never(fn.return_type) and not fn.is_naked:
                lines.append("    __builtin_unreachable();")
            lines.append("}")
            # Bila @masuk memakai nama selain `_start`, tambahkan jembatan `_start`
            if fn.is_entry and fn.name != "_start":
                ext_c = self._is_extern_c_fn(fn)
                cname = _ident(fn.name, preserve=ext_c)
                p_decl = ", ".join(f"{self._cpp_type(pt)} {_ident(pn)}" for pn, pt in fn.params)
                p_call = ", ".join(_ident(pn) for pn, _ in fn.params)
                lines.append(
                    f'extern "C" [[noreturn]] void _start({p_decl}) noexcept {{ {cname}({p_call}); }}'
                )
            return "\n".join(lines)
        finally:
            self._current_fn = prev_fn

    # ------------------------------------------------------------ Pernyataan
    def _emit_block_stmts(self, block: Optional[ast.Block], indent: int) -> List[str]:
        if block is None:
            return []
        lines: List[str] = []
        for stmt in block.statements:
            lines.extend(self._emit_stmt(stmt, indent))
        return lines

    def _emit_stmt(self, stmt: Any, indent: int) -> List[str]:
        pad = "    " * indent
        if stmt is None:
            return []

        if isinstance(stmt, ast.Block):
            out = [f"{pad}{{"]
            out.extend(self._emit_block_stmts(stmt, indent + 1))
            out.append(f"{pad}}}")
            return out

        if isinstance(stmt, ast.UnsafeBlock):
            out = [f"{pad}/* bahaya */ {{"]
            out.extend(self._emit_block_stmts(stmt.body, indent + 1))
            out.append(f"{pad}}}")
            return out

        if isinstance(stmt, ast.DeferStmt):
            guard_name = self._fresh("_mhd_tunda")
            out = [f"{pad}auto {guard_name} = mhd_buat_tunda([&]() noexcept {{"]
            if stmt.is_block:
                out.extend(self._emit_block_stmts(stmt.body, indent + 1))
            else:
                out.extend(self._emit_stmt(stmt.body, indent + 1))
            out.append(f"{pad}}});")
            return out

        if isinstance(stmt, ast.InlineAsmStmt):
            return [f"{pad}{self._emit_inline_asm(stmt)}"]

        if isinstance(stmt, ast.CompileAssertStmt):
            cond_cpp = self._emit_const_expr(stmt.condition)
            msg = _c_escape(stmt.message or "pastikan_kompilasi gagal")
            return [f'{pad}static_assert({cond_cpp}, "{msg}");']

        if isinstance(stmt, ast.LetDecl):
            return self._emit_let_decl(stmt, indent)

        if isinstance(stmt, ast.ReturnStmt):
            if stmt.value is None:
                return [f"{pad}return;"]
            ret_exp = self._current_fn.return_type if self._current_fn else None
            if isinstance(stmt.value, ast.MatchExpr):
                return self._emit_match_stmt(stmt.value, indent, mode="return", result_type=ret_exp)
            val_cpp = self._emit_expr(stmt.value, expected=ret_exp)
            return [f"{pad}return {val_cpp};"]

        if isinstance(stmt, ast.BreakStmt):
            return [f"{pad}break;"]

        if isinstance(stmt, ast.ContinueStmt):
            return [f"{pad}continue;"]

        if isinstance(stmt, ast.IfStmt):
            return self._emit_if_stmt(stmt, indent)

        if isinstance(stmt, ast.WhileStmt):
            cond = self._emit_expr(stmt.condition)
            out = [f"{pad}while ({cond}) {{"]
            out.extend(self._emit_block_stmts(stmt.body, indent + 1))
            out.append(f"{pad}}}")
            return out

        if isinstance(stmt, ast.ForStmt):
            return self._emit_for_stmt(stmt, indent)

        if isinstance(stmt, ast.ForRangeStmt):
            return self._emit_for_range_stmt(stmt, indent)

        if isinstance(stmt, ast.RepeatStmt):
            idx_v = self._fresh("_mhd_rep")
            lim_v = self._fresh("_mhd_lim")
            cnt = self._emit_expr(stmt.count)
            out = [
                f"{pad}for (int64_t {idx_v} = 0, {lim_v} = static_cast<int64_t>({cnt}); "
                f"{idx_v} < {lim_v}; ++{idx_v}) {{"
            ]
            out.extend(self._emit_block_stmts(stmt.body, indent + 1))
            out.append(f"{pad}}}")
            return out

        if isinstance(stmt, ast.ExprStmt):
            if isinstance(stmt.expr, ast.MatchExpr):
                return self._emit_match_stmt(stmt.expr, indent, mode="void")
            if (
                isinstance(stmt.expr, ast.AssignExpr)
                and stmt.expr.op == "="
                and isinstance(stmt.expr.value, ast.MatchExpr)
            ):
                tgt_cpp = self._emit_expr(stmt.expr.target)
                tgt_t = self.ir.expr_types.get(id(stmt.expr.target))
                return self._emit_match_stmt(
                    stmt.expr.value, indent, mode="assign", target=tgt_cpp, result_type=tgt_t
                )
            expr_cpp = self._emit_expr(stmt.expr)
            return [f"{pad}{expr_cpp};"]

        return []

    def _emit_let_decl(self, stmt: ast.LetDecl, indent: int) -> List[str]:
        pad = "    " * indent
        t_expr = stmt.type_expr
        if t_expr is None and stmt.value is not None:
            t_expr = self.ir.expr_types.get(id(stmt.value))
        t_cpp = self._cpp_type(t_expr) if t_expr is not None else "auto"
        cname = _ident(stmt.name)
        qual = "const " if stmt.is_const else ""

        align_prefix = ""
        for attr in (stmt.attrs or []):
            if attr.name == "sejajar" and len(attr.args) == 1:
                try:
                    av = eval_const_expr(attr.args[0], self._layout, self._const_env)
                    if isinstance(av, int):
                        align_prefix = f"alignas({av}) "
                except ConstEvalError:
                    pass

        if stmt.value is None:
            return [f"{pad}[[maybe_unused]] {align_prefix}{qual}{t_cpp} {cname}{{}};"]

        # Hoist `cocokkan` saat mungkin ada kembalikan/hentikan di cabang
        if isinstance(stmt.value, ast.MatchExpr):
            if stmt.is_const:
                tmp_v = self._fresh("_mhd_m")
                lines = [f"{pad}{t_cpp} {tmp_v}{{}};"]
                lines.extend(
                    self._emit_match_stmt(
                        stmt.value, indent, mode="assign", target=tmp_v, result_type=t_expr
                    )
                )
                lines.append(f"{pad}[[maybe_unused]] {align_prefix}const {t_cpp} {cname} = {tmp_v};")
                return lines
            lines = [f"{pad}[[maybe_unused]] {align_prefix}{t_cpp} {cname}{{}};"]
            lines.extend(
                self._emit_match_stmt(
                    stmt.value, indent, mode="assign", target=cname, result_type=t_expr
                )
            )
            return lines

        val_cpp = self._emit_expr(stmt.value, expected=t_expr)
        return [f"{pad}[[maybe_unused]] {align_prefix}{qual}{t_cpp} {cname} = {val_cpp};"]

    def _emit_if_stmt(self, stmt: ast.IfStmt, indent: int) -> List[str]:
        pad = "    " * indent
        cond = self._emit_expr(stmt.condition)
        out = [f"{pad}if ({cond}) {{"]
        out.extend(self._emit_block_stmts(stmt.then_block, indent + 1))
        if stmt.else_branch is None:
            out.append(f"{pad}}}")
        elif isinstance(stmt.else_branch, ast.IfStmt):
            nested = self._emit_if_stmt(stmt.else_branch, indent)
            first = nested[0].lstrip()
            out.append(f"{pad}}} else {first}")
            out.extend(nested[1:])
        else:
            out.append(f"{pad}}} else {{")
            out.extend(self._emit_block_stmts(stmt.else_branch, indent + 1))
            out.append(f"{pad}}}")
        return out

    def _emit_for_stmt(self, stmt: ast.ForStmt, indent: int) -> List[str]:
        pad = "    " * indent
        out = [f"{pad}{{"]
        if stmt.init is not None:
            out.extend(self._emit_stmt(stmt.init, indent + 1))
        cond = self._emit_expr(stmt.condition) if stmt.condition is not None else "true"
        step = self._emit_expr(stmt.step) if stmt.step is not None else ""
        pad2 = "    " * (indent + 1)
        out.append(f"{pad2}for (; {cond}; {step}) {{")
        out.extend(self._emit_block_stmts(stmt.body, indent + 2))
        out.append(f"{pad2}}}")
        out.append(f"{pad}}}")
        return out

    def _emit_for_range_stmt(self, stmt: ast.ForRangeStmt, indent: int) -> List[str]:
        pad = "    " * indent
        pad2 = "    " * (indent + 1)
        loop_t = (
            self.ir.expr_types.get(id(stmt.start))
            or self.ir.expr_types.get(id(stmt.end))
            or ast.TypePrimitive("i64", stmt.line, stmt.col)
        )
        t_cpp = self._cpp_type(loop_t)
        vname = _ident(stmt.var_name)
        s_var = self._fresh("_mhd_mulai")
        e_var = self._fresh("_mhd_akhir")
        st_var = self._fresh("_mhd_langkah")
        go_var = self._fresh("_mhd_jalan")

        start_cpp = self._emit_expr(stmt.start, expected=loop_t)
        end_cpp = self._emit_expr(stmt.end, expected=loop_t)
        out = [
            f"{pad}{{",
            f"{pad2}const {t_cpp} {s_var} = static_cast<{t_cpp}>({start_cpp});",
            f"{pad2}const {t_cpp} {e_var} = static_cast<{t_cpp}>({end_cpp});",
        ]
        if _is_unsigned(loop_t):
            step_cpp = (
                f"static_cast<{t_cpp}>({self._emit_expr(stmt.step, expected=loop_t)})"
                if stmt.step is not None
                else f"static_cast<{t_cpp}>(1)"
            )
            out.append(f"{pad2}const {t_cpp} {st_var} = {step_cpp};")
            out.append(f"{pad2}bool {go_var} = ({s_var} <= {e_var});")
            out.append(
                f"{pad2}for ([[maybe_unused]] {t_cpp} {vname} = {s_var}; {go_var}; "
                f"{go_var} = ({st_var} > 0 && {vname} < {e_var} && static_cast<{t_cpp}>({e_var} - {vname}) >= {st_var}), "
                f"{vname} = {go_var} ? static_cast<{t_cpp}>({vname} + {st_var}) : {vname}) {{"
            )
        else:
            step_cpp = (
                f"static_cast<{t_cpp}>({self._emit_expr(stmt.step, expected=loop_t)})"
                if stmt.step is not None
                else f"static_cast<{t_cpp}>(({s_var} <= {e_var}) ? 1 : -1)"
            )
            out.append(f"{pad2}const {t_cpp} {st_var} = {step_cpp};")
            out.append(
                f"{pad2}for ([[maybe_unused]] {t_cpp} {vname} = {s_var}; "
                f"({st_var} > 0) ? ({vname} <= {e_var}) : ({st_var} < 0 ? ({vname} >= {e_var}) : false); "
                f"{vname} = static_cast<{t_cpp}>({vname} + {st_var})) {{"
            )
        out.extend(self._emit_block_stmts(stmt.body, indent + 2))
        out.append(f"{pad2}}}")
        out.append(f"{pad}}}")
        return out

    def _emit_inline_asm(self, stmt: ast.InlineAsmStmt) -> str:
        tmpl = _c_escape(stmt.template)
        qual = "volatile" if stmt.is_volatile else ""
        if not stmt.outputs and not stmt.inputs and not stmt.clobbers:
            return f'asm {qual}("{tmpl}");'
        outs = ", ".join(
            f'"{_c_escape(o.constraint)}"({self._emit_expr(o.expr)})'
            for o in stmt.outputs
        )
        inps = ", ".join(
            f'"{_c_escape(i.constraint)}"({self._emit_expr(i.expr)})'
            for i in stmt.inputs
        )
        clobs = ", ".join(f'"{_c_escape(c)}"' for c in stmt.clobbers)
        return f'asm {qual}("{tmpl}" : {outs} : {inps} : {clobs});'

    # ------------------------------------------------------------ Cocokkan (Match)
    def _pattern_cond_and_binds(
        self, pat: ast.MatchPattern, subj_var: str, subj_t: Optional[ast.TypeExpr]
    ) -> Tuple[str, List[str]]:
        if pat.kind == "wildcard":
            return "true", []
        if pat.kind == "bind":
            bname = _ident(pat.value)
            return "true", [f"[[maybe_unused]] auto {bname} = {subj_var};"]
        if pat.kind == "literal":
            if isinstance(pat.value, ast.Literal) and pat.value.value is None and _is_optional(subj_t):
                return f"(!{subj_var}.ada)", []
            lit_cpp = self._emit_expr(pat.value, expected=subj_t)
            return f"({subj_var} == {lit_cpp})", []
        if pat.kind == "range":
            lo = self._emit_expr(pat.value[0], expected=subj_t)
            hi = self._emit_expr(pat.value[1], expected=subj_t)
            return f"({subj_var} >= {lo} && {subj_var} <= {hi})", []
        if pat.kind == "enum":
            # Opsi<T>
            if pat.enum_name == "Opsi":
                if pat.variant_name == "Kosong":
                    return f"(!{subj_var}.ada)", []
                binds = []
                if pat.bindings and pat.bindings[0] != "_":
                    if _is_optional(subj_t) and not _is_void(_optional_inner(subj_t)):
                        binds.append(f"[[maybe_unused]] auto {_ident(pat.bindings[0])} = {subj_var}.nilai;")
                return f"({subj_var}.ada)", binds
            # Hasil<T, E>
            if pat.enum_name == "Hasil":
                if pat.variant_name == "Ok":
                    binds = []
                    if pat.bindings and pat.bindings[0] != "_":
                        if _is_hasil(subj_t) and not _is_void(subj_t.type_args[0]):
                            binds.append(f"[[maybe_unused]] auto {_ident(pat.bindings[0])} = {subj_var}.nilai;")
                    return f"({subj_var}.ok)", binds
                binds = []
                if pat.bindings and pat.bindings[0] != "_":
                    if _is_hasil(subj_t) and not _is_void(subj_t.type_args[1]):
                        binds.append(f"[[maybe_unused]] auto {_ident(pat.bindings[0])} = {subj_var}.galat;")
                return f"(!{subj_var}.ok)", binds
            # User enum
            en = self.ir.enums.get(pat.enum_name or "")
            if en is not None:
                cname = _ident(en.name)
                if not en.is_tagged_union:
                    if _is_aligned_unit_enum(en):
                        var_ir = next((v for v in en.variants if v.name == pat.variant_name), None)
                        if var_ir is not None:
                            return f"({subj_var}._tag == {var_ir.tag})", []
                        return "false", []
                    return f"({subj_var} == {cname}::{_ident(pat.variant_name or '')})", []
                var_ir = next((v for v in en.variants if v.name == pat.variant_name), None)
                if var_ir is not None:
                    cond = f"({subj_var}.tag == {var_ir.tag})"
                    binds = []
                    vmem = f"v_{var_ir.name}"
                    if var_ir.payload_kind == "tuple":
                        for i, bn in enumerate(pat.bindings):
                            if bn != "_":
                                binds.append(
                                    f"[[maybe_unused]] auto {_ident(bn)} = {subj_var}.payload.{vmem}._{i};"
                                )
                    elif var_ir.payload_kind == "struct" and isinstance(pat.value, dict):
                        for fname, bn in pat.value.items():
                            if bn != "_":
                                binds.append(
                                    f"[[maybe_unused]] auto {_ident(bn)} = {subj_var}.payload.{vmem}.{_ident(fname)};"
                                )
                    return cond, binds
        return "false", []

    def _emit_match_arm_body(
        self, arm: ast.MatchArm, indent: int, mode: str, target: str, res_t: Optional[ast.TypeExpr]
    ) -> List[str]:
        pad = "    " * indent
        if not arm.body_is_block:
            expr_cpp = self._emit_expr(arm.body, expected=res_t if mode != "void" else None)
            arm_t = self.ir.expr_types.get(id(arm.body))
            if mode == "return":
                if _is_never(arm_t):
                    return [f"{pad}{expr_cpp};"]
                if _is_void(res_t):
                    return [f"{pad}{expr_cpp};", f"{pad}return;"]
                return [f"{pad}return {expr_cpp};"]
            if mode == "assign":
                if _is_never(arm_t):
                    return [f"{pad}{expr_cpp};"]
                return [f"{pad}{target} = {expr_cpp};"]
            return [f"{pad}{expr_cpp};"]

        stmts = arm.body.statements if arm.body else []
        lines: List[str] = []
        for idx, st in enumerate(stmts):
            is_last = idx == len(stmts) - 1
            is_void_stmt_expr = (
                mode == "return"
                and _is_void(res_t)
                and isinstance(st, ast.ExprStmt)
                and isinstance(st.expr, (ast.AssignExpr, ast.UpdateExpr))
            )
            if is_last and isinstance(st, ast.ExprStmt) and mode in ("return", "assign") and not is_void_stmt_expr:
                arm_t = self.ir.expr_types.get(id(st.expr))
                expr_cpp = self._emit_expr(st.expr, expected=res_t)
                if mode == "return":
                    if _is_never(arm_t):
                        lines.append(f"{pad}{expr_cpp};")
                    elif _is_void(res_t):
                        lines.append(f"{pad}{expr_cpp};")
                        lines.append(f"{pad}return;")
                    else:
                        lines.append(f"{pad}return {expr_cpp};")
                else:
                    if _is_never(arm_t):
                        lines.append(f"{pad}{expr_cpp};")
                    else:
                        lines.append(f"{pad}{target} = {expr_cpp};")
            else:
                lines.extend(self._emit_stmt(st, indent))
        if mode == "return" and _is_void(res_t):
            if not lines or lines[-1].strip() != "return;":
                lines.append(f"{pad}return;")
        return lines

    def _emit_match_stmt(
        self,
        node: ast.MatchExpr,
        indent: int,
        mode: str = "void",
        target: str = "",
        result_type: Optional[ast.TypeExpr] = None,
    ) -> List[str]:
        pad = "    " * indent
        pad2 = "    " * (indent + 1)
        subj_var = self._fresh("_mhd_subj")
        subj_t = self.ir.expr_types.get(id(node.subject))
        res_t = result_type if result_type is not None else self.ir.expr_types.get(id(node))

        has_guard = any(arm.guard is not None for arm in node.arms)
        matched_var = self._fresh("_mhd_cocok")

        lines = [
            f"{pad}{{",
            f"{pad2}auto {subj_var} = {self._emit_expr(node.subject)};",
        ]
        if has_guard:
            lines.append(f"{pad2}bool {matched_var} = false;")

        for idx, arm in enumerate(node.arms):
            if arm.is_default and not arm.patterns:
                cond_s = "true"
                binds: List[str] = []
            else:
                conds: List[str] = []
                binds = []
                for pat in arm.patterns:
                    c, b = self._pattern_cond_and_binds(pat, subj_var, subj_t)
                    conds.append(c)
                    binds.extend(b)
                cond_s = " || ".join(conds) if conds else "false"

            is_uncond_default = (arm.guard is None) and (
                (arm.is_default and not arm.patterns)
                or any(p.kind in ("wildcard", "bind") for p in arm.patterns)
            )

            if has_guard:
                if is_uncond_default:
                    lines.append(f"{pad2}if (!{matched_var}) {{")
                else:
                    lines.append(f"{pad2}if (!{matched_var} && ({cond_s})) {{")
                for b in binds:
                    lines.append(f"{pad2}    {b}")
                if arm.guard is not None:
                    g_cpp = self._emit_expr(arm.guard)
                    lines.append(f"{pad2}    if ({g_cpp}) {{")
                    lines.append(f"{pad2}        {matched_var} = true;")
                    lines.extend(self._emit_match_arm_body(arm, indent + 3, mode, target, res_t))
                    lines.append(f"{pad2}    }}")
                else:
                    lines.append(f"{pad2}    {matched_var} = true;")
                    lines.extend(self._emit_match_arm_body(arm, indent + 2, mode, target, res_t))
                lines.append(f"{pad2}}}")
            else:
                if idx == 0:
                    kw = "if"
                elif is_uncond_default:
                    kw = "else"
                else:
                    kw = "else if"
                if kw == "else":
                    lines.append(f"{pad2}else {{")
                else:
                    lines.append(f"{pad2}{kw} ({cond_s}) {{")
                for b in binds:
                    lines.append(f"{pad2}    {b}")
                lines.extend(self._emit_match_arm_body(arm, indent + 2, mode, target, res_t))
                lines.append(f"{pad2}}}")

        if mode == "return":
            if _is_void(res_t):
                lines.append(f"{pad2}return;")
            else:
                # Pastikan GCC tahu semua jalur kembali tertutup pada match exhaustive
                lines.append(f"{pad2}__builtin_unreachable();")
        lines.append(f"{pad}}}")
        return lines

    # ------------------------------------------------------------ Ekspresi Konstan (static_assert)
    def _emit_const_expr(self, expr: Any) -> str:
        if isinstance(expr, bool):
            return "true" if expr else "false"
        if isinstance(expr, int):
            return self._emit_int_literal(expr, None, None)
        if isinstance(expr, ast.Literal):
            if isinstance(expr.value, bool):
                return "true" if expr.value else "false"
            if isinstance(expr.value, int):
                return self._emit_int_literal(expr.value, expr.suffix, None)
            if isinstance(expr.value, float):
                return repr(expr.value)
            return "0"
        if isinstance(expr, ast.Var):
            return _ident(expr.name)
        if isinstance(expr, ast.EnumVariantExpr):
            en = self.ir.enums.get(expr.enum_name)
            if en is not None:
                v = next((x for x in en.variants if x.name == expr.variant), None)
                if v is not None:
                    return str(v.tag)
            return "0"
        if isinstance(expr, ast.Unary):
            if expr.op == "~":
                tname = infer_const_int_type(expr.operand, self._layout)
                op_cpp = self._emit_const_expr(expr.operand)
                if tname is not None and tname in _PRIM_CPP:
                    t_cpp = _PRIM_CPP[tname]
                    return f"static_cast<{t_cpp}>(~static_cast<{t_cpp}>({op_cpp}))"
                return f"(~({op_cpp}))"
            return f"({expr.op}({self._emit_const_expr(expr.operand)}))"
        if isinstance(expr, ast.Binary):
            l = self._emit_const_expr(expr.left)
            r = self._emit_const_expr(expr.right)
            if expr.op in ("+%", "-%", "*%"):
                tname = infer_const_int_type(expr, self._layout)
                t_cpp = _PRIM_CPP[tname] if (tname is not None and tname in _PRIM_CPP) else "int64_t"
                fn_map = {"+%": "mhd_wrap_add", "-%": "mhd_wrap_sub", "*%": "mhd_wrap_mul"}
                return f"{fn_map[expr.op]}<{t_cpp}>(static_cast<{t_cpp}>({l}), static_cast<{t_cpp}>({r}))"
            return f"({l} {expr.op} {r})"
        if isinstance(expr, ast.Ternary):
            return f"(({self._emit_const_expr(expr.condition)}) ? ({self._emit_const_expr(expr.then_expr)}) : ({self._emit_const_expr(expr.else_expr)}))"
        if isinstance(expr, ast.CastExpr):
            return f"static_cast<{self._cpp_type(expr.target_type)}>({self._emit_const_expr(expr.expr)})"
        if isinstance(expr, ast.Call) and isinstance(expr.callee, ast.Var):
            fname = expr.callee.name
            if fname == "ukuran" and len(expr.args) == 1:
                te = expr_to_type_expr(expr.args[0])
                if te is not None:
                    return f"sizeof({self._cpp_type(te)})"
            if fname == "sejajar" and len(expr.args) == 1:
                te = expr_to_type_expr(expr.args[0])
                if te is not None:
                    return f"alignof({self._cpp_type(te)})"
            if fname == "geser" and len(expr.args) == 2:
                if isinstance(expr.args[0], ast.Var) and isinstance(expr.args[1], ast.Var):
                    return f"offsetof({_ident(expr.args[0].name)}, {_ident(expr.args[1].name)})"
        # Fallback: evaluasi konstan Python -> literal C++
        val = eval_const_expr(expr, self._layout, self._const_env)
        if isinstance(val, bool):
            return "true" if val else "false"
        return str(val)

    # ------------------------------------------------------------ Ekspresi
    def _emit_int_literal(
        self, val: int, suffix: Optional[str], expr_t: Optional[ast.TypeExpr]
    ) -> str:
        t_name: Optional[str] = None
        if suffix:
            t_name = normalize_primitive_name(suffix)
        elif isinstance(expr_t, ast.TypePrimitive) and normalize_primitive_name(expr_t.name) in INT_TYPES:
            t_name = normalize_primitive_name(expr_t.name)

        if val == -(1 << 63):
            raw = "(-9223372036854775807LL - 1LL)"
        elif val < 0:
            raw = f"({val}LL)"
        elif val > (1 << 63) - 1:
            raw = f"{val}ULL"
        elif t_name in UNSIGNED_INT_TYPES:
            raw = f"{val}ULL"
        else:
            raw = f"{val}LL"

        if t_name is not None and t_name in _PRIM_CPP:
            return f"static_cast<{_PRIM_CPP[t_name]}>({raw})"
        return raw

    def _emit_string_literal(
        self, text: str, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> str:
        raw_bytes = text.encode("utf-8")
        if isinstance(expr_t, ast.TypePointer):
            if static_ctx:
                arr_name = self._fresh("_mhd_str")
                bvals = ", ".join(str(b) for b in raw_bytes) + (", 0" if raw_bytes else "0")
                self._hoisted_strings.append(
                    f"static constexpr uint8_t {arr_name}[{len(raw_bytes) + 1}] = {{ {bvals} }};"
                )
                return arr_name
            return f'reinterpret_cast<const uint8_t*>("{_c_escape(text)}")'

        if static_ctx:
            arr_name = self._fresh("_mhd_str")
            bvals = ", ".join(str(b) for b in raw_bytes) + (", 0" if raw_bytes else "0")
            self._hoisted_strings.append(
                f"static constexpr uint8_t {arr_name}[{len(raw_bytes) + 1}] = {{ {bvals} }};"
            )
            return f"MhdIrisan<const uint8_t>{{ {arr_name}, {len(raw_bytes)}ULL }}"

        return (
            f'MhdIrisan<const uint8_t>{{ reinterpret_cast<const uint8_t*>("{_c_escape(text)}"), '
            f"{len(raw_bytes)}ULL }}"
        )

    def _emit_expr(
        self,
        node: Any,
        static_ctx: bool = False,
        expected: Optional[ast.TypeExpr] = None,
    ) -> str:
        expr_t = self.ir.expr_types.get(id(node)) or expected

        if isinstance(node, ast.Literal):
            v = node.value
            if v is None:
                opt_t = expr_t if _is_optional(expr_t) else expected
                if opt_t is not None and _is_optional(opt_t):
                    return f"MhdOpsi<{self._cpp_type(_optional_inner(opt_t))}>::buat_kosong()"
                return "nullptr"
            if isinstance(v, bool):
                return "true" if v else "false"
            if isinstance(v, int):
                return self._emit_int_literal(v, node.suffix, expr_t)
            if isinstance(v, float):
                if node.suffix == "f32" or (isinstance(expr_t, ast.TypePrimitive) and expr_t.name == "f32"):
                    return f"{repr(v)}f"
                return repr(v)
            if isinstance(v, str):
                return self._emit_string_literal(v, expr_t, static_ctx)
            return "0"

        if isinstance(node, ast.Var):
            if node.name == "Kosong":
                opt_t = expr_t if _is_optional(expr_t) else expected
                if opt_t is not None and _is_optional(opt_t):
                    return f"MhdOpsi<{self._cpp_type(_optional_inner(opt_t))}>::buat_kosong()"
            if node.name in self._fn_map:
                fn = self._fn_map[node.name]
                return _ident(node.name, preserve=self._is_extern_c_fn(fn))
            if node.name in self._extern_names:
                return node.name
            if node.name in self._static_map:
                return _ident(node.name, preserve=self._static_map[node.name].is_export)
            return _ident(node.name)

        if isinstance(node, ast.Unary):
            return self._emit_unary(node, expr_t, static_ctx)

        if isinstance(node, ast.Binary):
            return self._emit_binary(node, expr_t, static_ctx)

        if isinstance(node, ast.Ternary):
            c = self._emit_expr(node.condition, static_ctx=static_ctx)
            t1 = self._emit_expr(node.then_expr, static_ctx=static_ctx, expected=expr_t)
            t2 = self._emit_expr(node.else_expr, static_ctx=static_ctx, expected=expr_t)
            return f"(({c}) ? ({t1}) : ({t2}))"

        if isinstance(node, ast.AssignExpr):
            return self._emit_assign(node)

        if isinstance(node, ast.UpdateExpr):
            return self._emit_update(node)

        if isinstance(node, ast.CastExpr):
            return self._emit_cast(node, static_ctx)

        if isinstance(node, ast.AddrOfExpr):
            return f"(&({self._emit_expr(node.operand, static_ctx=static_ctx)}))"

        if isinstance(node, ast.DerefExpr):
            return f"(*({self._emit_expr(node.operand, static_ctx=static_ctx)}))"

        if isinstance(node, ast.MoveExpr):
            return f"({self._emit_expr(node.operand, static_ctx=static_ctx, expected=expr_t)})"

        if isinstance(node, ast.StructInitExpr):
            return self._emit_struct_init(node, static_ctx)

        if isinstance(node, ast.EnumVariantExpr):
            return self._emit_enum_variant(node, expr_t, static_ctx)

        if isinstance(node, ast.ListLiteral):
            arr_t = expr_t if isinstance(expr_t, ast.TypeArray) else expected
            if isinstance(arr_t, ast.TypeArray):
                arr_cpp = self._cpp_type(arr_t)
                elems = ", ".join(
                    self._emit_expr(el, static_ctx=static_ctx, expected=arr_t.elem)
                    for el in node.elements
                )
                return f"{arr_cpp}{{ {{ {elems} }} }}"
            return "{}"

        if isinstance(node, ast.ArrayRepeatExpr):
            arr_t = expr_t if isinstance(expr_t, ast.TypeArray) else expected
            if isinstance(arr_t, ast.TypeArray):
                elem_cpp = self._cpp_type(arr_t.elem)
                count_val = int(eval_const_expr(arr_t.length, self._layout, self._const_env))
                # Optimasi inisialisasi nol langsung ke `{}` (.bss untuk statis!)
                if isinstance(node.value, ast.Literal) and node.value.value in (0, False, 0.0):
                    return f"MhdArray<{elem_cpp}, {count_val}>{{}}"
                val_cpp = self._emit_expr(node.value, static_ctx=static_ctx, expected=arr_t.elem)
                return f"mhd_arr_ulang<{elem_cpp}, {count_val}>(static_cast<{elem_cpp}>({val_cpp}))"
            return "{}"

        if isinstance(node, ast.Dot):
            obj_t = self.ir.expr_types.get(id(node.obj))
            obj_cpp = self._emit_expr(node.obj, static_ctx=static_ctx)
            if isinstance(obj_t, ast.TypePointer):
                return f"(({obj_cpp})->{_ident(node.name)})"
            if isinstance(obj_t, ast.TypeArray):
                if node.name == "data":
                    return f"(({obj_cpp}).elem)"
                if node.name == "panjang":
                    return f"(({obj_cpp}).panjang)"
            if isinstance(obj_t, ast.TypeSlice):
                if node.name == "data":
                    return f"(({obj_cpp}).data)"
                if node.name == "panjang":
                    return f"(({obj_cpp}).panjang)"
            return f"(({obj_cpp}).{_ident(node.name)})"

        if isinstance(node, ast.Index):
            obj_t = self.ir.expr_types.get(id(node.obj))
            obj_cpp = self._emit_expr(node.obj, static_ctx=static_ctx)
            idx_cpp = self._emit_expr(node.index, static_ctx=static_ctx)
            if isinstance(obj_t, ast.TypePointer):
                return f"(({obj_cpp})[static_cast<ptrdiff_t>({idx_cpp})])"
            return f"(({obj_cpp})[static_cast<size_t>({idx_cpp})])"

        if isinstance(node, ast.SliceExpr):
            return self._emit_slice(node, expr_t)

        if isinstance(node, ast.Call):
            return self._emit_call(node, expr_t, static_ctx)

        if isinstance(node, ast.MatchExpr):
            if _has_control_flow_escape(node):
                raise ValueError(
                    "Internal compiler error: ekspresi 'cocokkan' bersarang mengandung "
                    "lompatan alur kontrol (kembalikan/berhenti/lanjut) di dalam lambda IIFE"
                )
            ret_cpp = self._cpp_type(expr_t) if expr_t is not None else "void"
            lines = [f"[&]() noexcept -> {ret_cpp} {{"]
            lines.extend(
                self._emit_match_stmt(
                    node,
                    indent=1,
                    mode="return" if ret_cpp != "void" else "void",
                    result_type=expr_t,
                )
            )
            lines.append("}()")
            return "\n".join(lines)

        if isinstance(node, ast.UnsafeBlock):
            if _has_control_flow_escape(node):
                raise ValueError(
                    "Internal compiler error: ekspresi 'bahaya' bersarang mengandung "
                    "lompatan alur kontrol (kembalikan/berhenti/lanjut) di dalam lambda IIFE"
                )
            lines = ["[&]() noexcept {"]
            lines.extend(self._emit_block_stmts(node.body, indent=1))
            lines.append("}()")
            return "\n".join(lines)

        return "0"

    def _emit_unary(
        self, node: ast.Unary, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> str:
        if node.op == "!":
            return f"(!({self._emit_expr(node.operand, static_ctx=static_ctx)}))"
        if node.op == "~":
            t_cpp = self._cpp_type(expr_t) if _is_int(expr_t) else "uint64_t"
            op_cpp = self._emit_expr(node.operand, static_ctx=static_ctx, expected=expr_t)
            return f"static_cast<{t_cpp}>(~static_cast<{t_cpp}>({op_cpp}))"
        if node.op == "-":
            if (
                isinstance(node.operand, ast.Literal)
                and isinstance(node.operand.value, int)
                and not isinstance(node.operand.value, bool)
            ):
                return self._emit_int_literal(-node.operand.value, node.operand.suffix, expr_t)
            op_cpp = self._emit_expr(node.operand, static_ctx=static_ctx, expected=expr_t)
            if _is_int(expr_t):
                t_cpp = self._cpp_type(expr_t)
                return f"mhd_sub<{t_cpp}>(static_cast<{t_cpp}>(0), static_cast<{t_cpp}>({op_cpp}))"
            return f"(-({op_cpp}))"
        if node.op == "+":
            return f"(+({self._emit_expr(node.operand, static_ctx=static_ctx, expected=expr_t)}))"
        return self._emit_expr(node.operand, static_ctx=static_ctx)

    def _emit_binary(
        self, node: ast.Binary, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> str:
        op = node.op
        lt = self.ir.expr_types.get(id(node.left))
        rt = self.ir.expr_types.get(id(node.right))

        if op in ("&&", "||"):
            l = self._emit_expr(node.left, static_ctx=static_ctx)
            r = self._emit_expr(node.right, static_ctx=static_ctx)
            return f"(({l}) {op} ({r}))"

        if op == "??":
            l = self._emit_expr(node.left, static_ctx=static_ctx)
            r = self._emit_expr(node.right, static_ctx=static_ctx, expected=expr_t)
            ov = self._fresh("_mhd_o")
            return f"[&]() noexcept {{ auto {ov} = ({l}); return {ov}.ada ? {ov}.nilai : ({r}); }}()"

        if op in ("==", "!="):
            l_is_null = (isinstance(node.left, ast.Literal) and node.left.value is None) or (
                isinstance(node.left, ast.Var) and node.left.name == "Kosong"
            ) or (
                isinstance(node.left, ast.EnumVariantExpr)
                and node.left.enum_name == "Opsi"
                and node.left.variant == "Kosong"
            )
            r_is_null = (isinstance(node.right, ast.Literal) and node.right.value is None) or (
                isinstance(node.right, ast.Var) and node.right.name == "Kosong"
            ) or (
                isinstance(node.right, ast.EnumVariantExpr)
                and node.right.enum_name == "Opsi"
                and node.right.variant == "Kosong"
            )
            if _is_optional(lt) and r_is_null:
                l = self._emit_expr(node.left, static_ctx=static_ctx)
                return f"(!({l}).ada)" if op == "==" else f"(({l}).ada)"
            if _is_optional(rt) and l_is_null:
                r = self._emit_expr(node.right, static_ctx=static_ctx)
                return f"(!({r}).ada)" if op == "==" else f"(({r}).ada)"
            if _is_optional(lt) and _is_optional(rt):
                l = self._emit_expr(node.left, static_ctx=static_ctx)
                r = self._emit_expr(node.right, static_ctx=static_ctx)
                va, vb = self._fresh("_mhd_oa"), self._fresh("_mhd_ob")
                if _is_void(_optional_inner(lt)):
                    eq = f"({va}.ada == {vb}.ada)"
                else:
                    eq = f"(({va}.ada == {vb}.ada) && (!{va}.ada || ({va}.nilai == {vb}.nilai)))"
                return f"[&]() noexcept {{ auto {va} = ({l}); auto {vb} = ({r}); return {eq if op == '==' else '!' + eq}; }}()"
            l = self._emit_expr(node.left, static_ctx=static_ctx)
            r = self._emit_expr(node.right, static_ctx=static_ctx)
            return f"(({l}) {op} ({r}))"

        if op in ("<", "<=", ">", ">="):
            l = self._emit_expr(node.left, static_ctx=static_ctx)
            r = self._emit_expr(node.right, static_ctx=static_ctx)
            return f"(({l}) {op} ({r}))"

        # Aritmetika pointer
        if op in ("+", "-") and isinstance(lt, ast.TypePointer):
            l = self._emit_expr(node.left, static_ctx=static_ctx)
            r = self._emit_expr(node.right, static_ctx=static_ctx)
            if op == "-" and isinstance(rt, ast.TypePointer):
                return f"static_cast<ptrdiff_t>(({l}) - ({r}))"
            return f"(({l}) {op} static_cast<ptrdiff_t>({r}))"

        # Wrapping arithmetic (+%, -%, *%)
        if op in ("+%", "-%", "*%"):
            t_eff = expr_t if _is_int(expr_t) else (lt if _is_int(lt) else rt)
            t_cpp = self._cpp_type(t_eff) if t_eff is not None else "int64_t"
            l = self._emit_expr(node.left, static_ctx=static_ctx, expected=t_eff)
            r = self._emit_expr(node.right, static_ctx=static_ctx, expected=t_eff)
            fn_map = {"+%": "mhd_wrap_add", "-%": "mhd_wrap_sub", "*%": "mhd_wrap_mul"}
            return f"{fn_map[op]}<{t_cpp}>(static_cast<{t_cpp}>({l}), static_cast<{t_cpp}>({r}))"

        # Checked/direct arithmetic (+, -, *, /, %)
        if op in ("+", "-", "*", "/", "%"):
            t_eff = expr_t if (_is_int(expr_t) or _is_float(expr_t)) else (lt or rt)
            l = self._emit_expr(node.left, static_ctx=static_ctx, expected=t_eff)
            r = self._emit_expr(node.right, static_ctx=static_ctx, expected=t_eff)
            if _is_int(t_eff):
                t_cpp = self._cpp_type(t_eff)
                fn_map = {"+": "mhd_add", "-": "mhd_sub", "*": "mhd_mul", "/": "mhd_div", "%": "mhd_mod"}
                return f"{fn_map[op]}<{t_cpp}>(static_cast<{t_cpp}>({l}), static_cast<{t_cpp}>({r}))"
            t_cpp = self._cpp_type(t_eff) if t_eff is not None else "double"
            return f"static_cast<{t_cpp}>(({l}) {op} ({r}))"

        # Bitwise (&, |, ^)
        if op in ("&", "|", "^"):
            t_eff = expr_t if _is_int(expr_t) else (lt or rt)
            t_cpp = self._cpp_type(t_eff) if t_eff is not None else "uint64_t"
            l = self._emit_expr(node.left, static_ctx=static_ctx, expected=t_eff)
            r = self._emit_expr(node.right, static_ctx=static_ctx, expected=t_eff)
            return f"static_cast<{t_cpp}>(static_cast<{t_cpp}>({l}) {op} static_cast<{t_cpp}>({r}))"

        # Shift (<<, >>)
        if op in ("<<", ">>"):
            t_eff = expr_t if _is_int(expr_t) else lt
            t_cpp = self._cpp_type(t_eff) if t_eff is not None else "uint64_t"
            l = self._emit_expr(node.left, static_ctx=static_ctx, expected=t_eff)
            r = self._emit_expr(node.right, static_ctx=static_ctx)
            fn_name = "mhd_shl" if op == "<<" else "mhd_shr"
            return f"{fn_name}<{t_cpp}>(static_cast<{t_cpp}>({l}), ({r}))"

        l = self._emit_expr(node.left, static_ctx=static_ctx)
        r = self._emit_expr(node.right, static_ctx=static_ctx)
        return f"(({l}) {op} ({r}))"

    def _is_bitfield_target(self, target: Any) -> bool:
        if not isinstance(target, ast.Dot):
            return False
        obj_t = self.ir.expr_types.get(id(target.obj))
        if isinstance(obj_t, ast.TypePointer):
            obj_t = obj_t.inner
        if isinstance(obj_t, ast.TypeNamed) and obj_t.name in self.ir.structs:
            st = self.ir.structs[obj_t.name]
            if st.is_packed:
                return True
            for f in st.fields:
                if f.name == target.name and f.bit_width is not None:
                    return True
        if isinstance(obj_t, ast.TypeNamed) and obj_t.name in self.ir.unions:
            if self.ir.unions[obj_t.name].is_packed:
                return True
        return False

    def _emit_assign(self, node: ast.AssignExpr) -> str:
        tgt_t = self.ir.expr_types.get(id(node.target))
        tgt = self._emit_expr(node.target)
        val = self._emit_expr(node.value, expected=tgt_t if node.op not in ("<<=", ">>=") else None)

        if node.op == "=":
            return f"({tgt} = {val})"

        base_op = node.op[:-1]
        if isinstance(tgt_t, ast.TypePointer):
            return f"({tgt} {node.op} static_cast<ptrdiff_t>({val}))"

        if _is_int(tgt_t):
            t_cpp = self._cpp_type(tgt_t)
            def _apply(lhs_expr: str) -> str:
                if base_op in ("+", "-", "*", "/", "%"):
                    fn_map = {"+": "mhd_add", "-": "mhd_sub", "*": "mhd_mul", "/": "mhd_div", "%": "mhd_mod"}
                    return f"{fn_map[base_op]}<{t_cpp}>(static_cast<{t_cpp}>({lhs_expr}), static_cast<{t_cpp}>({val}))"
                if base_op in ("<<", ">>"):
                    fn_name = "mhd_shl" if base_op == "<<" else "mhd_shr"
                    return f"{fn_name}<{t_cpp}>(static_cast<{t_cpp}>({lhs_expr}), ({val}))"
                if base_op in ("&", "|", "^"):
                    return f"static_cast<{t_cpp}>(static_cast<{t_cpp}>({lhs_expr}) {base_op} static_cast<{t_cpp}>({val}))"
                return f"({lhs_expr} {base_op} {val})"

            if isinstance(node.target, ast.Var):
                return f"({tgt} = {_apply(tgt)})"
            if self._is_bitfield_target(node.target):
                ov = self._fresh("_mhd_bf")
                obj_t = self.ir.expr_types.get(id(node.target.obj))
                obj_cpp = self._emit_expr(node.target.obj)
                fname = _ident(node.target.name)
                if isinstance(obj_t, ast.TypePointer):
                    acc = f"{ov}->{fname}"
                    return f"[&]() noexcept -> {t_cpp} {{ auto {ov} = ({obj_cpp}); {acc} = {_apply(acc)}; return static_cast<{t_cpp}>({acc}); }}()"
                acc = f"{ov}.{fname}"
                return f"[&]() noexcept -> {t_cpp} {{ auto& {ov} = ({obj_cpp}); {acc} = {_apply(acc)}; return static_cast<{t_cpp}>({acc}); }}()"
            lv = self._fresh("_mhd_lhs")
            return f"[&]() noexcept -> {t_cpp} {{ auto& {lv} = ({tgt}); {lv} = {_apply(lv)}; return {lv}; }}()"

        return f"({tgt} {node.op} {val})"

    def _emit_update(self, node: ast.UpdateExpr) -> str:
        tgt_t = self.ir.expr_types.get(id(node.target))
        tgt = self._emit_expr(node.target)
        if isinstance(tgt_t, ast.TypePointer) or self.safety_mode != "aman":
            return f"({node.op}{tgt})" if node.prefix else f"({tgt}{node.op})"
        t_cpp = self._cpp_type(tgt_t) if tgt_t is not None else "int64_t"
        fn_name = "mhd_add" if node.op == "++" else "mhd_sub"
        ov = self._fresh("_mhd_u")
        if isinstance(node.target, ast.Var):
            if node.prefix:
                return f"({tgt} = {fn_name}<{t_cpp}>(static_cast<{t_cpp}>({tgt}), static_cast<{t_cpp}>(1)))"
            return (
                f"[&]() noexcept -> {t_cpp} {{ {t_cpp} {ov} = {tgt}; "
                f"{tgt} = {fn_name}<{t_cpp}>({ov}, static_cast<{t_cpp}>(1)); return {ov}; }}()"
            )
        if self._is_bitfield_target(node.target):
            bv = self._fresh("_mhd_bf")
            obj_t = self.ir.expr_types.get(id(node.target.obj))
            obj_cpp = self._emit_expr(node.target.obj)
            fname = _ident(node.target.name)
            if isinstance(obj_t, ast.TypePointer):
                acc = f"{bv}->{fname}"
                bind = f"auto {bv} = ({obj_cpp});"
            else:
                acc = f"{bv}.{fname}"
                bind = f"auto& {bv} = ({obj_cpp});"
            if node.prefix:
                return (
                    f"[&]() noexcept -> {t_cpp} {{ {bind} "
                    f"{acc} = {fn_name}<{t_cpp}>(static_cast<{t_cpp}>({acc}), static_cast<{t_cpp}>(1)); "
                    f"return static_cast<{t_cpp}>({acc}); }}()"
                )
            return (
                f"[&]() noexcept -> {t_cpp} {{ {bind} "
                f"{t_cpp} {ov} = static_cast<{t_cpp}>({acc}); "
                f"{acc} = {fn_name}<{t_cpp}>({ov}, static_cast<{t_cpp}>(1)); return {ov}; }}()"
            )
        lv = self._fresh("_mhd_lhs")
        if node.prefix:
            return (
                f"[&]() noexcept -> {t_cpp} {{ auto& {lv} = ({tgt}); "
                f"{lv} = {fn_name}<{t_cpp}>(static_cast<{t_cpp}>({lv}), static_cast<{t_cpp}>(1)); return {lv}; }}()"
            )
        return (
            f"[&]() noexcept -> {t_cpp} {{ auto& {lv} = ({tgt}); {t_cpp} {ov} = {lv}; "
            f"{lv} = {fn_name}<{t_cpp}>({ov}, static_cast<{t_cpp}>(1)); return {ov}; }}()"
        )

    def _emit_cast(self, node: ast.CastExpr, static_ctx: bool) -> str:
        src_t = self.ir.expr_types.get(id(node.expr))
        dst_t = node.target_type
        src_cpp = self._emit_expr(node.expr, static_ctx=static_ctx)

        if _is_optional(dst_t):
            inner_cpp = self._cpp_type(_optional_inner(dst_t))
            return f"MhdOpsi<{inner_cpp}>::buat_ada({src_cpp})"

        dst_cpp = self._cpp_type(dst_t)
        # Integer -> Pointer / FnPtr
        if isinstance(dst_t, (ast.TypePointer, ast.TypeFn)) and not isinstance(src_t, (ast.TypePointer, ast.TypeFn)):
            return f"reinterpret_cast<{dst_cpp}>(static_cast<uintptr_t>({src_cpp}))"
        # Pointer / FnPtr -> Integer
        if isinstance(src_t, (ast.TypePointer, ast.TypeFn)) and _is_int(dst_t):
            return f"static_cast<{dst_cpp}>(reinterpret_cast<uintptr_t>({src_cpp}))"
        # Pointer / FnPtr -> Pointer / FnPtr (termasuk ubah const/volatile)
        if isinstance(src_t, (ast.TypePointer, ast.TypeFn)) and isinstance(dst_t, (ast.TypePointer, ast.TypeFn)):
            return f"(({dst_cpp})({src_cpp}))"
        # Aligned unit enum <-> Integer
        if isinstance(src_t, ast.TypeNamed) and src_t.name in self.ir.enums and _is_aligned_unit_enum(self.ir.enums[src_t.name]):
            return f"static_cast<{dst_cpp}>(({src_cpp})._tag)"
        if isinstance(dst_t, ast.TypeNamed) and dst_t.name in self.ir.enums and _is_aligned_unit_enum(self.ir.enums[dst_t.name]):
            return f"{dst_cpp}{{ static_cast<int32_t>({src_cpp}) }}"
        return f"static_cast<{dst_cpp}>({src_cpp})"

    def _emit_struct_init(self, node: ast.StructInitExpr, static_ctx: bool) -> str:
        cname = _ident(node.type_name)
        if node.type_name in self.ir.unions:
            if not node.fields:
                return f"{cname}{{}}"
            fname, fexpr = node.fields[0]
            un = self.ir.unions[node.type_name]
            f_ir = next((f for f in un.fields if f.name == fname), None)
            val_cpp = self._emit_expr(fexpr, static_ctx=static_ctx, expected=f_ir.type_expr if f_ir else None)
            return f"{cname}{{ .{_ident(fname)} = {val_cpp} }}"

        st = self.ir.structs.get(node.type_name)
        if st is None or not st.fields:
            return f"{cname}{{}}"
        provided = dict(node.fields)
        vals: List[str] = []
        for f in st.fields:
            expr = provided.get(f.name, f.default_value)
            if expr is None:
                vals.append("{}")
            else:
                v_cpp = self._emit_expr(expr, static_ctx=static_ctx, expected=f.type_expr)
                if f.bit_width is not None or isinstance(f.type_expr, ast.TypePrimitive):
                    vals.append(f"static_cast<{self._cpp_type(f.type_expr)}>({v_cpp})")
                else:
                    vals.append(v_cpp)
        return f"{cname}{{ {', '.join(vals)} }}"

    def _emit_enum_variant(
        self, node: ast.EnumVariantExpr, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> str:
        if node.enum_name == "Opsi":
            inner_t = _optional_inner(expr_t) if _is_optional(expr_t) else ast.TypePrimitive("i64")
            inner_cpp = self._cpp_type(inner_t)
            if node.variant == "Kosong":
                return f"MhdOpsi<{inner_cpp}>::buat_kosong()"
            if _is_void(inner_t):
                return "MhdOpsi<void>::buat_ada()"
            arg_cpp = self._emit_expr(
                node.args[0], static_ctx=static_ctx,
                expected=inner_t if _is_optional(expr_t) else None,
            )
            return f"MhdOpsi<{inner_cpp}>::buat_ada({arg_cpp})"

        if node.enum_name == "Hasil":
            ok_t = expr_t.type_args[0] if _is_hasil(expr_t) else ast.TypePrimitive("i64")
            err_t = expr_t.type_args[1] if _is_hasil(expr_t) else ast.TypePrimitive("i32")
            ok_cpp = self._cpp_type(ok_t)
            err_cpp = self._cpp_type(err_t)
            if node.variant == "Ok":
                if _is_void(ok_t):
                    return f"MhdHasil<void, {err_cpp}>::buat_ok()"
                arg_cpp = self._emit_expr(node.args[0], static_ctx=static_ctx, expected=ok_t)
                return f"MhdHasil<{ok_cpp}, {err_cpp}>::buat_ok({arg_cpp})"
            if _is_void(err_t):
                return f"MhdHasil<{ok_cpp}, void>::buat_galat()"
            arg_cpp = self._emit_expr(node.args[0], static_ctx=static_ctx, expected=err_t)
            return f"MhdHasil<{ok_cpp}, {err_cpp}>::buat_galat({arg_cpp})"

        en = self.ir.enums.get(node.enum_name)
        cname = _ident(node.enum_name)
        if en is None or not en.is_tagged_union:
            if _is_aligned_unit_enum(en):
                return f"{cname}::buat_{node.variant}()"
            return f"{cname}::{_ident(node.variant)}"

        v_ir = next((v for v in en.variants if v.name == node.variant), None)
        if v_ir is None or v_ir.payload_kind == "unit":
            return f"{cname}::buat_{node.variant}()"
        if v_ir.payload_kind == "tuple":
            args_cpp = [
                self._emit_expr(a, static_ctx=static_ctx, expected=tt)
                for a, tt in zip(node.args, v_ir.tuple_types)
            ]
            return f"{cname}::buat_{node.variant}({', '.join(args_cpp)})"
        # struct payload
        provided = dict(node.named_args)
        vals = []
        for sf in v_ir.struct_fields:
            fexpr = provided.get(sf.name, sf.default_value)
            vals.append(
                self._emit_expr(fexpr, static_ctx=static_ctx, expected=sf.type_expr)
                if fexpr is not None
                else "{}"
            )
        return f"{cname}::buat_{node.variant}({', '.join(vals)})"

    def _emit_slice(self, node: ast.SliceExpr, expr_t: Optional[ast.TypeExpr]) -> str:
        tgt_t = self.ir.expr_types.get(id(node.target))
        tgt_cpp = self._emit_expr(node.target)
        start_cpp = f"static_cast<size_t>({self._emit_expr(node.start)})" if node.start is not None else "0ULL"

        if isinstance(tgt_t, ast.TypeArray):
            length = int(eval_const_expr(tgt_t.length, self._layout, self._const_env))
            end_cpp = f"static_cast<size_t>({self._emit_expr(node.end)})" if node.end is not None else f"{length}ULL"
            return f"mhd_iris_arr(({tgt_cpp}), {start_cpp}, {end_cpp})"

        if isinstance(tgt_t, ast.TypeSlice):
            sv = self._fresh("_mhd_sl")
            end_cpp = f"static_cast<size_t>({self._emit_expr(node.end)})" if node.end is not None else f"{sv}.panjang"
            return f"[&]() noexcept {{ auto {sv} = ({tgt_cpp}); return {sv}.iris({start_cpp}, {end_cpp}); }}()"

        if isinstance(tgt_t, ast.TypePointer):
            pv = self._fresh("_mhd_p")
            sv = self._fresh("_mhd_s")
            ev = self._fresh("_mhd_e")
            end_cpp = f"static_cast<size_t>({self._emit_expr(node.end)})" if node.end is not None else "0ULL"
            sl_cpp = self._cpp_type(expr_t) if expr_t is not None else f"MhdIrisan<{self._cpp_type(tgt_t.inner)}>"
            guard = (
                f'if ({sv} > {ev}) {{ mhd_panik("batas irisan pointer tidak valid", "<inti>", 0); }} '
                if self.safety_mode == "aman"
                else ""
            )
            return (
                f"[&]() noexcept {{ auto {pv} = ({tgt_cpp}); size_t {sv} = {start_cpp}; "
                f"size_t {ev} = {end_cpp}; {guard}"
                f"return {sl_cpp}{{ {pv} + {sv}, ({ev} >= {sv}) ? ({ev} - {sv}) : 0ULL }}; }}()"
            )
        return "{}"

    def _emit_call(
        self, node: ast.Call, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> str:
        if isinstance(node.callee, ast.Var):
            name = node.callee.name
            intrinsic = self._try_emit_intrinsic(name, node, expr_t, static_ctx)
            if intrinsic is not None:
                return intrinsic

        callee_cpp = self._emit_expr(node.callee, static_ctx=static_ctx)
        # Dapatkan ekspektasi tipe parameter bila memanggil fungsi bernama
        param_expected: List[Optional[ast.TypeExpr]] = []
        if isinstance(node.callee, ast.Var):
            if node.callee.name in self._fn_map:
                param_expected = [pt for _, pt in self._fn_map[node.callee.name].params]
            else:
                ext = next((e for e in self.ir.externs if e.name == node.callee.name), None)
                if ext is not None:
                    param_expected = [pt for _, pt in ext.params]
        else:
            ct = self.ir.expr_types.get(id(node.callee))
            if isinstance(ct, ast.TypeFn):
                param_expected = list(ct.param_types)

        args_cpp = [
            self._emit_expr(
                a,
                static_ctx=static_ctx,
                expected=param_expected[i] if i < len(param_expected) else None,
            )
            for i, a in enumerate(node.args)
        ]
        return f"{callee_cpp}({', '.join(args_cpp)})"

    def _try_emit_intrinsic(
        self, name: str, node: ast.Call, expr_t: Optional[ast.TypeExpr], static_ctx: bool
    ) -> Optional[str]:
        args = node.args

        if name == "ukuran" and len(args) == 1:
            te = expr_to_type_expr(args[0])
            if te is not None:
                return f"sizeof({self._cpp_type(te)})"

        if name == "sejajar" and len(args) == 1:
            te = expr_to_type_expr(args[0])
            if te is not None:
                return f"alignof({self._cpp_type(te)})"

        if name == "geser" and len(args) == 2:
            if isinstance(args[0], ast.Var) and isinstance(args[1], ast.Var):
                return f"offsetof({_ident(args[0].name)}, {_ident(args[1].name)})"

        if name == "baca_volatil":
            return f"mhd_baca_volatil({self._emit_expr(args[0])})"
        if name == "tulis_volatil":
            return f"mhd_tulis_volatil({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"

        if name == "salin_memori":
            return f"mhd_memcpy({self._emit_expr(args[0])}, {self._emit_expr(args[1])}, static_cast<size_t>({self._emit_expr(args[2])}))"
        if name == "isi_memori":
            return f"mhd_memset({self._emit_expr(args[0])}, static_cast<uint8_t>({self._emit_expr(args[1])}), static_cast<size_t>({self._emit_expr(args[2])}))"
        if name == "geser_memori":
            return f"mhd_memmove({self._emit_expr(args[0])}, {self._emit_expr(args[1])}, static_cast<size_t>({self._emit_expr(args[2])}))"
        if name == "banding_memori":
            return f"mhd_memcmp({self._emit_expr(args[0])}, {self._emit_expr(args[1])}, static_cast<size_t>({self._emit_expr(args[2])}))"

        if name == "pagar_memori":
            ord_s = _ATOMIC_ORDER_CPP.get(args[0].name, "__ATOMIC_SEQ_CST")
            return f"__atomic_thread_fence({ord_s})"
        if name == "atomik_muat":
            ord_s = _ATOMIC_ORDER_CPP.get(args[1].name, "__ATOMIC_SEQ_CST")
            return f"mhd_atomik_muat<{ord_s}>({self._emit_expr(args[0])})"
        if name == "atomik_simpan":
            ord_s = _ATOMIC_ORDER_CPP.get(args[2].name, "__ATOMIC_SEQ_CST")
            return f"mhd_atomik_simpan<{ord_s}>({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if name == "atomik_tukar":
            ord_s = _ATOMIC_ORDER_CPP.get(args[2].name, "__ATOMIC_SEQ_CST")
            return f"mhd_atomik_tukar<{ord_s}>({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if name == "atomik_tambah":
            ord_s = _ATOMIC_ORDER_CPP.get(args[2].name, "__ATOMIC_SEQ_CST")
            return f"mhd_atomik_tambah<{ord_s}>({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if name == "atomik_kurang":
            ord_s = _ATOMIC_ORDER_CPP.get(args[2].name, "__ATOMIC_SEQ_CST")
            return f"mhd_atomik_kurang<{ord_s}>({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if name == "atomik_banding_tukar":
            s_ord = _ATOMIC_ORDER_CPP.get(args[3].name, "__ATOMIC_SEQ_CST")
            f_ord = _ATOMIC_ORDER_CPP.get(args[4].name, "__ATOMIC_RELAXED")
            return f"mhd_atomik_cas<{s_ord}, {f_ord}>({self._emit_expr(args[0])}, {self._emit_expr(args[1])}, {self._emit_expr(args[2])})"

        if name == "port_baca_u8":
            return f"mhd_port_baca_u8(static_cast<uint16_t>({self._emit_expr(args[0])}))"
        if name == "port_tulis_u8":
            return f"mhd_port_tulis_u8(static_cast<uint16_t>({self._emit_expr(args[0])}), static_cast<uint8_t>({self._emit_expr(args[1])}))"
        if name == "port_baca_u16":
            return f"mhd_port_baca_u16(static_cast<uint16_t>({self._emit_expr(args[0])}))"
        if name == "port_tulis_u16":
            return f"mhd_port_tulis_u16(static_cast<uint16_t>({self._emit_expr(args[0])}), static_cast<uint16_t>({self._emit_expr(args[1])}))"

        if name == "cpu_henti":
            return "mhd_cpu_henti()"
        if name == "interupsi_mati":
            return "mhd_interupsi_mati()"
        if name == "interupsi_hidup":
            return "mhd_interupsi_hidup()"
        if name == "cpu_jeda":
            return "mhd_cpu_jeda()"

        if name == "panik":
            fn_esc = _c_escape(self.ir.filename)
            if isinstance(args[0], ast.Literal) and isinstance(args[0].value, str):
                return f'mhd_panik("{_c_escape(args[0].value)}", "{fn_esc}", {node.line}U)'
            at = self.ir.expr_types.get(id(args[0]))
            arg_cpp = self._emit_expr(args[0])
            if isinstance(at, ast.TypePointer):
                return f'mhd_panik(reinterpret_cast<const char*>({arg_cpp}), "{fn_esc}", {node.line}U)'
            return f'mhd_panik(reinterpret_cast<const char*>(({arg_cpp}).data), "{fn_esc}", {node.line}U)'

        if name == "Ada":
            inner_t = _optional_inner(expr_t) if _is_optional(expr_t) else ast.TypePrimitive("i64")
            if _is_void(inner_t):
                return "MhdOpsi<void>::buat_ada()"
            inner_cpp = self._cpp_type(inner_t)
            arg_cpp = self._emit_expr(
                args[0], static_ctx=static_ctx,
                expected=inner_t if _is_optional(expr_t) else None,
            )
            return f"MhdOpsi<{inner_cpp}>::buat_ada({arg_cpp})"

        if name in ("Ok", "Galat"):
            ok_t = expr_t.type_args[0] if _is_hasil(expr_t) else ast.TypePrimitive("i64")
            err_t = expr_t.type_args[1] if _is_hasil(expr_t) else ast.TypePrimitive("i32")
            ok_cpp, err_cpp = self._cpp_type(ok_t), self._cpp_type(err_t)
            if name == "Ok":
                if _is_void(ok_t):
                    return f"MhdHasil<void, {err_cpp}>::buat_ok()"
                return f"MhdHasil<{ok_cpp}, {err_cpp}>::buat_ok({self._emit_expr(args[0], static_ctx=static_ctx, expected=ok_t)})"
            if _is_void(err_t):
                return f"MhdHasil<{ok_cpp}, void>::buat_galat()"
            return f"MhdHasil<{ok_cpp}, {err_cpp}>::buat_galat({self._emit_expr(args[0], static_ctx=static_ctx, expected=err_t)})"

        if name == "buat_irisan":
            sl_cpp = self._cpp_type(expr_t) if expr_t is not None else "MhdIrisan<uint8_t>"
            return f"{sl_cpp}{{ {self._emit_expr(args[0])}, static_cast<size_t>({self._emit_expr(args[1])}) }}"

        return None


# ---------------------------------------------------------------- Fungsi Publik Emitter
def emit_freestanding_cpp(
    ir_mod: IRModule,
    safety_mode: str = "aman",
    host_test: bool = False,
    export_utama: bool = False,
) -> str:
    """Hasilkan sumber C++23 freestanding murni dari `IRModule`."""
    emitter = FreestandingEmitter(
        ir_mod,
        safety_mode=safety_mode,
        host_test=host_test,
        export_utama=export_utama,
    )
    return emitter.emit()


# ---------------------------------------------------------------- Driver Toolchain GCC/Binutils
def _target_to_arch(target: str) -> str:
    t = (target or "x86_64-bebas").lower()
    if t.startswith(("aarch64", "arm64")):
        return "aarch64"
    if t.startswith(("riscv64",)):
        return "riscv64"
    if t.startswith(("riscv32",)):
        return "riscv32"
    if t.startswith(("wasm32",)):
        return "wasm32"
    if t.startswith(("i386", "i686", "x86-")):
        return "i386"
    return "x86_64"


def _find_tool(candidates: Tuple[str, ...]) -> Optional[str]:
    for c in candidates:
        found = shutil.which(c)
        if found:
            return found
    return None


def _freestanding_cxx_flags(safety_mode: str) -> List[str]:
    opt_map = {
        "aman": ["-O2", "-DMHD_AMAN=1"],
        "cepat": ["-O3", "-DMHD_AMAN=0"],
        "kecil": ["-Os", "-DMHD_AMAN=0"],
    }
    opt = opt_map.get(safety_mode, ["-O2", "-DMHD_AMAN=1"])
    flags = [
        "-std=c++23",
        "-ffreestanding",
        "-fno-exceptions",
        "-fno-rtti",
        "-mno-red-zone",
        "-mgeneral-regs-only",
        "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables",
        "-fno-tree-loop-distribute-patterns",
        "-mstringop-strategy=rep_byte",
        "-mno-ms-bitfields",
        "-Wno-packed-bitfield-compat",
        "-fwrapv",
        *opt,
        "-Wall",
        "-Wextra",
    ]
    if sys.platform.startswith("win"):
        flags.append("-mno-stack-arg-probe")
    return flags


def compile_inti_source(
    source: str,
    filename: str,
    output_path: Path,
    fmt: str = "objek",
    target: str = "x86_64-bebas",
    safety_mode: str = "aman",
    linker_script: Optional[Path] = None,
    emit_ir: bool = False,
    stack_report: bool = False,
    host_test: bool = False,
) -> CompileResult:
    """Pipeline lengkap `profil inti`: Lexer -> Parser -> IntiChecker -> IR -> Freestanding C++23 -> GCC/Binutils."""
    output_path = Path(output_path)
    target_arch = _target_to_arch(target)

    try:
        tokens = Lexer(source, filename).tokenize()
        program = Parser(tokens, filename, source).parse()
    except MohedeError as err:
        return CompileResult(
            ok=False,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            diagnostics=[IntiDiagnostic("E000", err.message, err.line, err.col)],
            compiler_stderr=err.format(),
        )

    diags, ir_mod = check_inti_program(
        program, filename=filename, source=source, target_arch=target_arch
    )
    if ir_mod is None or any(d.severity == 1 for d in diags):
        return CompileResult(
            ok=False,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            diagnostics=diags,
        )

    ir_text = format_ir(ir_mod) if emit_ir else ""
    stack_text = format_stack_report(ir_mod) if stack_report else ""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt in ("llvm", "objek-llvm"):
        from .llvm_backend import emit_llvm_ir, LLVMUnsupported, _TARGET_META
        try:
            llvm_ir = emit_llvm_ir(ir_mod)
        except LLVMUnsupported as exc:
            return CompileResult(ok=False, output_path=output_path, fmt=fmt, target=target,
                                 safety_mode=safety_mode, diagnostics=diags,
                                 compiler_stderr=f"LLVM belum mendukung {exc}.")
    if fmt == "llvm":
        output_path.write_text(llvm_ir, encoding="utf-8")
        return CompileResult(
            ok=True,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            cpp_source=llvm_ir,
            ir_dump=ir_text,
            stack_report=stack_text,
            diagnostics=diags,
            size_bytes=output_path.stat().st_size,
        )
    if fmt == "objek-llvm":
        clang_bin = _find_tool(("clang", "llc"))
        if not clang_bin:
            return CompileResult(
                ok=False,
                output_path=output_path,
                fmt=fmt,
                target=target,
                safety_mode=safety_mode,
                cpp_source=llvm_ir,
                ir_dump=ir_text,
                stack_report=stack_text,
                diagnostics=diags,
                compiler_stderr=(
                    "Format 'objek-llvm' memerlukan 'clang' atau 'llc' di PATH; "
                    "gunakan '--format llvm' untuk menghasilkan berkas .ll secara mandiri."
                ),
            )
        with tempfile.TemporaryDirectory(prefix="mohede_llvm_") as td:
            ll_path = Path(td) / "modul.ll"
            ll_path.write_text(llvm_ir, encoding="utf-8")
            cmd = (
                [clang_bin, "-filetype=obj", str(ll_path), "-o", str(output_path)]
                if Path(clang_bin).stem.lower() == "llc"
                else [clang_bin, "-target", _TARGET_META[ir_mod.target_arch][1],
                      "-c", "-O2", "-ffreestanding", str(ll_path), "-o", str(output_path)]
            )
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                return CompileResult(
                    ok=False,
                    output_path=output_path,
                    fmt=fmt,
                    target=target,
                    safety_mode=safety_mode,
                    cpp_source=llvm_ir,
                    ir_dump=ir_text,
                    stack_report=stack_text,
                    diagnostics=diags,
                    compiler_stderr=proc.stderr,
                )
        return CompileResult(
            ok=True,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            cpp_source=llvm_ir,
            ir_dump=ir_text,
            stack_report=stack_text,
            diagnostics=diags,
            size_bytes=output_path.stat().st_size,
        )
    export_utama = (fmt == "eksekusi") or host_test
    cpp_code = emit_freestanding_cpp(
        ir_mod,
        safety_mode=safety_mode,
        host_test=host_test,
        export_utama=export_utama,
    )

    if fmt == "cpp":
        output_path.write_text(cpp_code, encoding="utf-8")
        return CompileResult(
            ok=True,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            cpp_source=cpp_code,
            ir_dump=ir_text,
            stack_report=stack_text,
            diagnostics=diags,
            size_bytes=output_path.stat().st_size,
        )

    t_norm = (target or "x86_64-bebas").strip().lower()
    is_x86_64_target = (
        t_norm in ("x86_64-bebas", "x86_64", "host")
        or t_norm.startswith("x86_64-")
    )
    if not is_x86_64_target:
        return CompileResult(
            ok=False,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            cpp_source=cpp_code,
            ir_dump=ir_text,
            stack_report=stack_text,
            diagnostics=diags,
            compiler_stderr=(
                f"Target '{target}' memerlukan cross-compiler dan tidak didukung untuk emisi objek/biner native pada host x86-64 ini; "
                "gunakan target 'x86_64-bebas' / 'host', atau gunakan '--format cpp' / 'check --profil inti --target ...' untuk pemeriksaan lintas-target."
            ),
        )

    cxx = _find_tool(("g++", "clang++", "c++"))
    if cxx is None:
        return CompileResult(
            ok=False,
            output_path=output_path,
            fmt=fmt,
            target=target,
            safety_mode=safety_mode,
            cpp_source=cpp_code,
            ir_dump=ir_text,
            stack_report=stack_text,
            diagnostics=diags,
            compiler_stderr="Compiler C++ (g++/clang++) tidak ditemukan di PATH.",
        )

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="mohede-inti-") as td:
        workdir = Path(td)
        cpp_file = workdir / "inti_module.cpp"
        obj_file = workdir / "inti_module.o"
        cpp_file.write_text(cpp_code, encoding="utf-8")

        cxx_cmd = [cxx, *_freestanding_cxx_flags(safety_mode), "-c", str(cpp_file), "-o", str(obj_file)]
        proc = subprocess.run(
            cxx_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        stderr_all = proc.stderr or ""
        if proc.returncode != 0:
            return CompileResult(
                ok=False,
                output_path=output_path,
                fmt=fmt,
                target=target,
                safety_mode=safety_mode,
                cpp_source=cpp_code,
                ir_dump=ir_text,
                stack_report=stack_text,
                diagnostics=diags,
                compiler_stderr=stderr_all,
                compile_seconds=time.perf_counter() - started,
                command=cxx_cmd,
            )

        if fmt == "objek":
            shutil.copy2(obj_file, output_path)
        elif fmt == "pustaka":
            ar = _find_tool(("ar", "llvm-ar"))
            if ar is None:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr="Tool 'ar' tidak ditemukan di PATH.", command=cxx_cmd,
                )
            if output_path.exists():
                output_path.unlink()
            ar_proc = subprocess.run(
                [ar, "rcs", str(output_path), str(obj_file)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if ar_proc.returncode != 0:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr=(stderr_all + "\n" + (ar_proc.stderr or "")).strip(),
                    compile_seconds=time.perf_counter() - started,
                    command=cxx_cmd,
                )
        elif fmt == "biner":
            objcopy = _find_tool(("objcopy", "llvm-objcopy"))
            if objcopy is None:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr="Tool 'objcopy' tidak ditemukan di PATH.", command=cxx_cmd,
                )
            source_for_objcopy = obj_file
            if linker_script is not None:
                if not Path(linker_script).is_file():
                    return CompileResult(
                        ok=False, output_path=output_path, fmt=fmt, target=target,
                        safety_mode=safety_mode, cpp_source=cpp_code,
                        compiler_stderr=f"Skrip linker tidak ditemukan: {linker_script}",
                        command=cxx_cmd,
                    )
                ld = _find_tool(("ld", "ld.lld"))
                if ld is None:
                    return CompileResult(
                        ok=False, output_path=output_path, fmt=fmt, target=target,
                        safety_mode=safety_mode, cpp_source=cpp_code,
                        compiler_stderr="Linker 'ld' tidak ditemukan di PATH.", command=cxx_cmd,
                    )
                linked_file = workdir / "inti_linked.elf"
                ld_cmd = [ld, "-nostdlib"]
                if sys.platform.startswith("win"):
                    ld_cmd.append("--image-base=0x100000")
                ld_cmd.extend(["-T", str(linker_script), "-o", str(linked_file), str(obj_file)])
                ld_proc = subprocess.run(
                    ld_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                if ld_proc.returncode != 0:
                    return CompileResult(
                        ok=False, output_path=output_path, fmt=fmt, target=target,
                        safety_mode=safety_mode, cpp_source=cpp_code,
                        compiler_stderr=(stderr_all + "\n" + (ld_proc.stderr or "")).strip(),
                        compile_seconds=time.perf_counter() - started,
                        command=ld_cmd,
                    )
                if ld_proc.stderr:
                    stderr_all = (stderr_all + "\n" + ld_proc.stderr).strip()
                source_for_objcopy = linked_file

            oc_proc = subprocess.run(
                [objcopy, "-O", "binary", str(source_for_objcopy), str(output_path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if oc_proc.returncode != 0:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr=(stderr_all + "\n" + (oc_proc.stderr or "")).strip(),
                    compile_seconds=time.perf_counter() - started,
                    command=cxx_cmd,
                )
        elif fmt == "eksekusi":
            utama_fn = next((f for f in ir_mod.functions if f.name == "utama"), None)
            if utama_fn is None:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr="Format 'eksekusi' membutuhkan fungsi 'tugas utama()' pada modul profil inti.",
                    command=cxx_cmd,
                )
            emitter = FreestandingEmitter(ir_mod, safety_mode=safety_mode, host_test=host_test, export_utama=True)
            ret_cpp = emitter._cpp_type(utama_fn.return_type)
            if _is_void(utama_fn.return_type):
                wrapper = 'extern "C" void utama() noexcept;\nint main() { utama(); return 0; }\n'
            else:
                wrapper = (
                    "#include <stdint.h>\n#include <stddef.h>\n"
                    f'extern "C" {ret_cpp} utama() noexcept;\n'
                    "int main() { return static_cast<int>(utama()); }\n"
                )
            wrap_cpp = workdir / "host_entry.cpp"
            wrap_cpp.write_text(wrapper, encoding="utf-8")
            link_cmd = [cxx, "-O2", "-std=c++23", str(wrap_cpp), str(obj_file), "-o", str(output_path)]
            lk_proc = subprocess.run(
                link_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if lk_proc.returncode != 0:
                return CompileResult(
                    ok=False, output_path=output_path, fmt=fmt, target=target,
                    safety_mode=safety_mode, cpp_source=cpp_code,
                    compiler_stderr=(stderr_all + "\n" + (lk_proc.stderr or "")).strip(),
                    compile_seconds=time.perf_counter() - started,
                    command=link_cmd,
                )
        else:
            return CompileResult(
                ok=False, output_path=output_path, fmt=fmt, target=target,
                safety_mode=safety_mode, cpp_source=cpp_code,
                compiler_stderr=f"Format keluaran tidak dikenal: '{fmt}' (pilihan: objek, pustaka, biner, eksekusi, cpp)",
            )

    elapsed = time.perf_counter() - started
    size_bytes = output_path.stat().st_size if output_path.is_file() else 0
    return CompileResult(
        ok=True,
        output_path=output_path,
        fmt=fmt,
        target=target,
        safety_mode=safety_mode,
        cpp_source=cpp_code,
        ir_dump=ir_text,
        stack_report=stack_text,
        diagnostics=diags,
        compiler_stderr=stderr_all.strip(),
        compile_seconds=elapsed,
        size_bytes=size_bytes,
        command=cxx_cmd,
    )


# ---------------------------------------------------------------- Verifikasi Kemurnian Objek
def verify_object_purity(
    obj_path: Path, allowed_externs: Optional[Set[str]] = None
) -> PurityReport:
    """Periksa kemurnian objek `.o` bare-metal melalui `nm -u`, `nm`, dan `objdump`."""
    obj_path = Path(obj_path)
    allowed = set(allowed_externs or ())

    nm = _find_tool(("nm", "llvm-nm"))
    objdump = _find_tool(("objdump", "llvm-objdump"))
    if nm is None or objdump is None:
        raise RuntimeError("Tool 'nm' dan 'objdump' wajib tersedia untuk verifikasi kemurnian objek.")

    # 1. nm -u -> simbol tak terpecahkan
    nm_u = subprocess.run(
        [nm, "-u", str(obj_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    undef_syms: List[str] = []
    for line in nm_u.stdout.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-2] == "U":
            sym = parts[-1]
            if sym not in allowed:
                undef_syms.append(sym)
        elif len(parts) == 1 and parts[0] and parts[0] != "U":
            if parts[0] not in allowed:
                undef_syms.append(parts[0])

    # 2. nm -> cek simbol exception/RTTI
    nm_all = subprocess.run(
        [nm, str(obj_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    exc_rtti: List[str] = []
    for line in nm_all.stdout.splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        sym = parts[-1]
        if any(sym.startswith(pref) or pref in sym for pref in _EXCEPTION_RTTI_PREFIXES):
            exc_rtti.append(sym)

    # 3. objdump -d -M intel -> cek instruksi SSE/AVX (xmm/ymm/zmm) & red-zone ([rsp-...])
    od_d = subprocess.run(
        [objdump, "-d", "-M", "intel", str(obj_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    disasm = od_d.stdout
    sse_lines: List[str] = []
    red_zone_lines: List[str] = []
    for line in disasm.splitlines():
        # Baris instruksi memiliki tab alamat/hex/mnemonic
        if "\t" in line:
            if _SSE_REG_RE.search(line):
                sse_lines.append(line.strip())
            if _RED_ZONE_RE.search(line):
                red_zone_lines.append(line.strip())

    # 4. objdump -h -> daftar seksi objek (+ deteksi konstruktor global .ctors/.init_array/.text.startup)
    od_h = subprocess.run(
        [objdump, "-h", str(obj_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    sections: List[str] = []
    ctor_sections: List[str] = []
    for line in od_h.stdout.splitlines():
        m = re.match(r"^\s*\d+\s+(\S+)\s+[0-9a-fA-F]+", line)
        if m:
            sec = m.group(1)
            sections.append(sec)
            if (
                sec in (".ctors", ".init_array", ".text.startup")
                or sec.startswith((".ctors.", ".init_array.", ".text.startup.", ".CRT$XC"))
            ):
                ctor_sections.append(sec)

    is_pure = (
        len(undef_syms) == 0
        and len(sse_lines) == 0
        and len(exc_rtti) == 0
        and len(red_zone_lines) == 0
        and len(ctor_sections) == 0
    )
    return PurityReport(
        obj_path=obj_path,
        undefined_symbols=undef_syms,
        sse_instructions=sse_lines,
        exception_rtti_symbols=exc_rtti,
        red_zone_violations=red_zone_lines,
        ctor_sections=ctor_sections,
        sections=sections,
        disassembly=disasm,
        is_pure=is_pure,
    )


# ---------------------------------------------------------------- Benchmark Sistem Lintas Bahasa
_BENCH_MHD_SRC = """\
// Benchmark Sistem OS — Mohede v3.0.0 profil inti
// PTE bitfield walk + bump allocator ring + FNV-1a 64-bit checksum
struktur EntriPTE {
    hadir: u64 : 1,
    tulis: u64 : 1,
    pengguna: u64 : 1,
    bendera: u64 : 9,
    bingkai: u64 : 40,
    cadangan: u64 : 11,
    nx: u64 : 1,
}

pastikan_kompilasi(ukuran(EntriPTE) == 8, "EntriPTE harus 8 byte")

ekspor tugas bench_sistem_inti(iterasi: u64): u64 {
    buat tabel: [EntriPTE; 512] = [EntriPTE {
        hadir: 0u64, tulis: 0u64, pengguna: 0u64, bendera: 0u64,
        bingkai: 0u64, cadangan: 0u64, nx: 0u64,
    }; 512]
    buat cincin: [u64; 64] = [0u64; 64]

    buat i: usize = 0usize
    selama i < 512usize {
        buat iu: u64 = i sebagai u64
        tabel[i] = EntriPTE {
            hadir: 1u64,
            tulis: iu & 1u64,
            pengguna: (iu >> 1) & 1u64,
            bendera: iu & 0x1FFu64,
            bingkai: 0x1000u64 +% (iu *% 7u64),
            cadangan: 0u64,
            nx: ((iu & 3u64) == 0u64) ? 1u64 : 0u64,
        }
        i += 1usize
    }

    tetap awal: u64 = 0x100000u64
    tetap batas: u64 = 0x200000u64
    buat kursor: u64 = awal
    buat h: u64 = 0xCBF29CE484222325u64
    tetap prima: u64 = 0x100000001B3u64

    buat it: u64 = 0u64
    selama it < iterasi {
        buat idx: usize = ((h ^ it) & 511u64) sebagai usize
        buat pte: EntriPTE = tabel[idx]
        buat fisik: u64 = (pte.bingkai << 12) | ((it & 0xFFFu64) ^ (pte.tulis << 1) ^ pte.hadir ^ pte.nx)
        buat next_idx: usize = (idx + 1usize) & 511usize
        tabel[next_idx].bingkai = (pte.bingkai +% 1u64) & 0xFFFFFFFFFFu64

        buat sejajar_b: u64 = 16u64 << ((it & 3u64) sebagai u32)
        buat mask: u64 = sejajar_b -% 1u64
        buat sej: u64 = (kursor +% mask) & (~mask)
        buat berikut_k: u64 = sej +% 64u64
        jika berikut_k > batas {
            sej = awal
            berikut_k = awal +% 64u64
        }
        kursor = berikut_k

        buat rpos: usize = (it & 63u64) sebagai usize
        cincin[rpos] = sej ^ fisik
        buat mix_pos: usize = ((it ^ (idx sebagai u64)) & 63u64) sebagai usize
        h = (h ^ cincin[mix_pos]) *% prima
        it += 1u64
    }
    kembalikan h
}
"""

_BENCH_C_HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

extern uint64_t bench_sistem_inti(uint64_t iterasi);

int main(int argc, char** argv) {
    uint64_t iters = (argc > 1) ? strtoull(argv[1], NULL, 10) : 2000000ULL;
    uint64_t res = bench_sistem_inti(iters);
    printf("0x%016llx\n", (unsigned long long)res);
    return 0;
}
"""

_BENCH_C_SRC = r"""
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    uint64_t hadir : 1;
    uint64_t tulis : 1;
    uint64_t pengguna : 1;
    uint64_t bendera : 9;
    uint64_t bingkai : 40;
    uint64_t cadangan : 11;
    uint64_t nx : 1;
} EntriPTE;

_Static_assert(sizeof(EntriPTE) == 8, "EntriPTE harus 8 byte");

static uint64_t bench_sistem_c(uint64_t iterasi) {
    EntriPTE tabel[512];
    uint64_t cincin[64];
    for (size_t i = 0; i < 64; ++i) cincin[i] = 0;
    for (size_t i = 0; i < 512; ++i) {
        uint64_t iu = (uint64_t)i;
        tabel[i].hadir = 1ULL;
        tabel[i].tulis = iu & 1ULL;
        tabel[i].pengguna = (iu >> 1) & 1ULL;
        tabel[i].bendera = iu & 0x1FFULL;
        tabel[i].bingkai = 0x1000ULL + iu * 7ULL;
        tabel[i].cadangan = 0ULL;
        tabel[i].nx = ((iu & 3ULL) == 0ULL) ? 1ULL : 0ULL;
    }
    const uint64_t awal = 0x100000ULL;
    const uint64_t batas = 0x200000ULL;
    uint64_t kursor = awal;
    uint64_t h = 0xCBF29CE484222325ULL;
    const uint64_t prima = 0x100000001B3ULL;

    for (uint64_t it = 0; it < iterasi; ++it) {
        size_t idx = (size_t)((h ^ it) & 511ULL);
        EntriPTE pte = tabel[idx];
        uint64_t fisik = (pte.bingkai << 12) | ((it & 0xFFFULL) ^ (pte.tulis << 1) ^ pte.hadir ^ pte.nx);
        size_t next_idx = (idx + 1U) & 511U;
        tabel[next_idx].bingkai = (pte.bingkai + 1ULL) & 0xFFFFFFFFFFULL;

        uint64_t sejajar_b = 16ULL << (uint32_t)(it & 3ULL);
        uint64_t mask = sejajar_b - 1ULL;
        uint64_t sej = (kursor + mask) & (~mask);
        uint64_t lanjut = sej + 64ULL;
        if (lanjut > batas) {
            sej = awal;
            lanjut = awal + 64ULL;
        }
        kursor = lanjut;

        cincin[(size_t)(it & 63ULL)] = sej ^ fisik;
        h = (h ^ cincin[(size_t)((it ^ (uint64_t)idx) & 63ULL)]) * prima;
    }
    return h;
}

int main(int argc, char** argv) {
    uint64_t iters = (argc > 1) ? strtoull(argv[1], NULL, 10) : 2000000ULL;
    uint64_t res = bench_sistem_c(iters);
    printf("0x%016llx\n", (unsigned long long)res);
    return 0;
}
"""

_BENCH_CPP_SRC = r"""
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstdlib>

struct EntriPTE {
    uint64_t hadir : 1;
    uint64_t tulis : 1;
    uint64_t pengguna : 1;
    uint64_t bendera : 9;
    uint64_t bingkai : 40;
    uint64_t cadangan : 11;
    uint64_t nx : 1;
};

static_assert(sizeof(EntriPTE) == 8, "EntriPTE harus 8 byte");

static uint64_t bench_sistem_cpp(uint64_t iterasi) noexcept {
    EntriPTE tabel[512]{};
    uint64_t cincin[64]{};
    for (size_t i = 0; i < 512; ++i) {
        uint64_t iu = static_cast<uint64_t>(i);
        tabel[i] = EntriPTE{
            1ULL, iu & 1ULL, (iu >> 1) & 1ULL, iu & 0x1FFULL,
            0x1000ULL + iu * 7ULL, 0ULL, ((iu & 3ULL) == 0ULL) ? 1ULL : 0ULL
        };
    }
    constexpr uint64_t awal = 0x100000ULL;
    constexpr uint64_t batas = 0x200000ULL;
    uint64_t kursor = awal;
    uint64_t h = 0xCBF29CE484222325ULL;
    constexpr uint64_t prima = 0x100000001B3ULL;

    for (uint64_t it = 0; it < iterasi; ++it) {
        size_t idx = static_cast<size_t>((h ^ it) & 511ULL);
        EntriPTE pte = tabel[idx];
        uint64_t fisik = (pte.bingkai << 12) | ((it & 0xFFFULL) ^ (pte.tulis << 1) ^ pte.hadir ^ pte.nx);
        size_t next_idx = (idx + 1U) & 511U;
        tabel[next_idx].bingkai = (pte.bingkai + 1ULL) & 0xFFFFFFFFFFULL;

        uint64_t sejajar_b = 16ULL << static_cast<uint32_t>(it & 3ULL);
        uint64_t mask = sejajar_b - 1ULL;
        uint64_t sej = (kursor + mask) & (~mask);
        uint64_t lanjut = sej + 64ULL;
        if (lanjut > batas) {
            sej = awal;
            lanjut = awal + 64ULL;
        }
        kursor = lanjut;

        cincin[static_cast<size_t>(it & 63ULL)] = sej ^ fisik;
        h = (h ^ cincin[static_cast<size_t>((it ^ static_cast<uint64_t>(idx)) & 63ULL)]) * prima;
    }
    return h;
}

int main(int argc, char** argv) {
    uint64_t iters = (argc > 1) ? std::strtoull(argv[1], nullptr, 10) : 2000000ULL;
    uint64_t res = bench_sistem_cpp(iters);
    std::printf("0x%016llx\n", static_cast<unsigned long long>(res));
    return 0;
}
"""

_BENCH_RUST_SRC = r"""
use std::env;

#[derive(Copy, Clone)]
#[repr(transparent)]
struct EntriPTE(u64);

impl EntriPTE {
    #[inline(always)]
    fn new(hadir: u64, tulis: u64, pengguna: u64, bendera: u64, bingkai: u64, cadangan: u64, nx: u64) -> Self {
        let v = (hadir & 1)
            | ((tulis & 1) << 1)
            | ((pengguna & 1) << 2)
            | ((bendera & 0x1FF) << 3)
            | ((bingkai & 0xFF_FFFF_FFFF) << 12)
            | ((cadangan & 0x7FF) << 52)
            | ((nx & 1) << 63);
        Self(v)
    }
    #[inline(always)] fn hadir(self) -> u64 { self.0 & 1 }
    #[inline(always)] fn tulis(self) -> u64 { (self.0 >> 1) & 1 }
    #[inline(always)] fn bingkai(self) -> u64 { (self.0 >> 12) & 0xFF_FFFF_FFFF }
    #[inline(always)] fn nx(self) -> u64 { (self.0 >> 63) & 1 }
    #[inline(always)] fn set_bingkai(&mut self, b: u64) {
        self.0 = (self.0 & !(0xFF_FFFF_FFFFu64 << 12)) | ((b & 0xFF_FFFF_FFFF) << 12);
    }
}

fn bench_sistem_rust(iterasi: u64) -> u64 {
    let mut tabel = [EntriPTE(0); 512];
    let mut cincin = [0u64; 64];
    for i in 0..512usize {
        let iu = i as u64;
        tabel[i] = EntriPTE::new(
            1, iu & 1, (iu >> 1) & 1, iu & 0x1FF,
            0x1000u64.wrapping_add(iu.wrapping_mul(7)), 0,
            if (iu & 3) == 0 { 1 } else { 0 },
        );
    }
    let awal: u64 = 0x100000;
    let batas: u64 = 0x200000;
    let mut kursor: u64 = awal;
    let mut h: u64 = 0xCBF29CE484222325;
    let prima: u64 = 0x100000001B3;

    let mut it: u64 = 0;
    while it < iterasi {
        let idx = ((h ^ it) & 511) as usize;
        let pte = tabel[idx];
        let fisik = (pte.bingkai() << 12) | ((it & 0xFFF) ^ (pte.tulis() << 1) ^ pte.hadir() ^ pte.nx());
        let next_idx = (idx + 1) & 511;
        tabel[next_idx].set_bingkai(pte.bingkai().wrapping_add(1));

        let sejajar_b = 16u64 << ((it & 3) as u32);
        let mask = sejajar_b.wrapping_sub(1);
        let mut sej = kursor.wrapping_add(mask) & (!mask);
        let mut lanjut = sej.wrapping_add(64);
        if lanjut > batas {
            sej = awal;
            lanjut = awal.wrapping_add(64);
        }
        kursor = lanjut;

        cincin[(it & 63) as usize] = sej ^ fisik;
        h = (h ^ cincin[((it ^ (idx as u64)) & 63) as usize]).wrapping_mul(prima);
        it += 1;
    }
    h
}

fn main() {
    let iters: u64 = env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(2_000_000);
    let res = bench_sistem_rust(iters);
    println!("0x{:016x}", res);
}
"""


def run_systems_benchmark(cepat: bool = False) -> int:
    """Benchmark sistem OS lintas bahasa: Mohede v3 `profil inti` vs C vs C++ vs Rust."""
    from . import __version__

    iters = 500_000 if cepat else 2_000_000
    trials = 5
    exe_ext = ".exe" if os.name == "nt" else ""

    gcc = _find_tool(("gcc", "cc"))
    gxx = _find_tool(("g++", "c++"))
    rustc = _find_tool(("rustc",))

    if gcc is None or gxx is None:
        print("Error: gcc dan g++ wajib tersedia di PATH untuk 'mohede bench --sistem'.", file=sys.stderr)
        return 1

    print("=" * 78)
    print(f"Benchmark Sistem OS Mohede v{__version__} — PTE Bitfield Walk + Bump Ring + FNV-1a")
    print(f"Beban: {iters:,} iterasi | 1 pemanasan + {trials} putaran (median ms)")
    print("=" * 78)

    with tempfile.TemporaryDirectory(prefix="mohede-bench-sistem-") as td:
        d = Path(td)
        targets: List[Tuple[str, Path, int]] = []  # (label, exe_path, artifact_size_bytes)

        # 1. Mohede v3 profil inti (--cepat) -> pure .o + thin C driver
        mhd_obj = d / "bench_mhd.o"
        mhd_res = compile_inti_source(
            _BENCH_MHD_SRC,
            filename="bench_sistem.mhd",
            output_path=mhd_obj,
            fmt="objek",
            target="x86_64-bebas",
            safety_mode="cepat",
        )
        if not mhd_res.ok:
            print(f"Gagal kompilasi Mohede profil inti: {mhd_res.diagnostics} {mhd_res.compiler_stderr}", file=sys.stderr)
            return 1
        purity = verify_object_purity(mhd_obj)
        if not purity.is_pure:
            print(f"Objek Mohede profil inti tidak murni: {purity}", file=sys.stderr)
            return 1

        harness_c = d / "harness.c"
        harness_c.write_text(_BENCH_C_HARNESS, encoding="utf-8")
        mhd_exe = d / f"bench_mhd{exe_ext}"
        subprocess.run(
            [gcc, "-O3", str(harness_c), str(mhd_obj), "-o", str(mhd_exe)],
            check=True, capture_output=True, text=True,
        )
        targets.append(("Mohede v3 profil inti (--cepat)", mhd_exe, mhd_obj.stat().st_size))

        # 2. C (gcc -O3)
        c_src = d / "bench.c"
        c_obj = d / "bench_c.o"
        c_exe = d / f"bench_c{exe_ext}"
        c_src.write_text(_BENCH_C_SRC, encoding="utf-8")
        subprocess.run([gcc, "-O3", "-c", str(c_src), "-o", str(c_obj)], check=True, capture_output=True, text=True)
        subprocess.run([gcc, "-O3", str(c_src), "-o", str(c_exe)], check=True, capture_output=True, text=True)
        targets.append(("C (gcc -O3)", c_exe, c_obj.stat().st_size))

        # 3. C++ (g++ -O3)
        cpp_src = d / "bench.cpp"
        cpp_obj = d / "bench_cpp.o"
        cpp_exe = d / f"bench_cpp{exe_ext}"
        cpp_src.write_text(_BENCH_CPP_SRC, encoding="utf-8")
        subprocess.run([gxx, "-O3", "-std=c++23", "-c", str(cpp_src), "-o", str(cpp_obj)], check=True, capture_output=True, text=True)
        subprocess.run([gxx, "-O3", "-std=c++23", str(cpp_src), "-o", str(cpp_exe)], check=True, capture_output=True, text=True)
        targets.append(("C++ (g++ -O3)", cpp_exe, cpp_obj.stat().st_size))

        # 4. Rust (rustc -O) jika tersedia
        if rustc is not None:
            rs_src = d / "bench.rs"
            rs_exe = d / f"bench_rs{exe_ext}"
            rs_src.write_text(_BENCH_RUST_SRC, encoding="utf-8")
            rust = subprocess.run([rustc, "-O", str(rs_src), "-o", str(rs_exe)],
                                  capture_output=True, text=True, errors="replace")
            if rust.returncode:
                pesan = (rust.stderr or rust.stdout).strip() or f"kode keluar {rust.returncode}"
                print(f"Pembanding Rust dilewati. {pesan.splitlines()[0]}", file=sys.stderr)
            else:
                targets.append(("Rust (rustc -O)", rs_exe, rs_exe.stat().st_size))

        # Warmup + validasi checksum identik
        checksums: Dict[str, str] = {}
        times_ms: Dict[str, List[float]] = {label: [] for label, _, _ in targets}
        for label, exe_p, _ in targets:
            p = subprocess.run(
                [str(exe_p), str(iters)],
                capture_output=True, text=True, encoding="utf-8", check=True, timeout=60,
            )
            checksums[label] = p.stdout.strip()

        unique_checksums = set(checksums.values())
        if len(unique_checksums) != 1:
            print(f"VERIFIKASI GAGAL: checksum 64-bit berbeda antar bahasa: {checksums}", file=sys.stderr)
            return 1
        ref_checksum = next(iter(unique_checksums))

        # 5 putaran berotasi
        for r_idx in range(trials):
            rotated = targets[r_idx % len(targets):] + targets[:r_idx % len(targets)]
            for label, exe_p, _ in rotated:
                t0 = time.perf_counter_ns()
                p = subprocess.run(
                    [str(exe_p), str(iters)],
                    capture_output=True, text=True, encoding="utf-8", check=True, timeout=60,
                )
                dt_ms = (time.perf_counter_ns() - t0) / 1e6
                if p.stdout.strip() != ref_checksum:
                    print(f"VERIFIKASI GAGAL pada {label}: {p.stdout.strip()} != {ref_checksum}", file=sys.stderr)
                    return 1
                times_ms[label].append(dt_ms)

        c_median = statistics.median(times_ms["C (gcc -O3)"])
        print(f"Checksum FNV-1a 64-bit terverifikasi identik: {ref_checksum}")
        print(f"Kemurnian objek Mohede profil inti: nm -u = 0, SSE/XMM = 0, RTTI/Exc = 0")
        print("-" * 78)
        print(f"{'Bahasa / Kompilator':<34} {'Median (ms)':>12} {'vs C':>8} {'Ukuran .o/bin':>16}")
        print("-" * 78)
        for label, exe_p, art_sz in targets:
            med = statistics.median(times_ms[label])
            ratio = med / c_median if c_median > 0 else 1.0
            unit = ".o" if not label.startswith("Rust") else "exe"
            exe_kb = exe_p.stat().st_size / 1024.0
            print(f"{label:<34} {med:12.3f} {ratio:7.2f}x {art_sz:>7} B ({unit}, {exe_kb:.0f} KB exe)")
        print("=" * 78)
    return 0

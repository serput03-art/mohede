#!/usr/bin/env python3
"""CLI runner Mohede.
Contoh:
    python mohede.py run examples/01_dasar.mhd
    python mohede.py build examples/05_benchmark_kecepatan.mhd
    python mohede.py bench
    python mohede.py repl
    python mohede.py check file.mhd
    python mohede.py rapikan file.mhd
    python mohede.py run file.mhd --dump-ast
"""


import argparse
import contextlib
import dataclasses
import hashlib
import io
import json
import math
import os
import re
import shutil
import urllib.parse
import urllib.request
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


from mohede import __version__          # noqa: E402
from mohede.errors import MohedeError              # noqa: E402
from mohede.interpreter import Interpreter, peak_memory_mb, stringify  # noqa: E402
from mohede.lexer import Lexer                   # noqa: E402
from mohede.parser import Parser                # noqa: E402
from mohede.transpiler import (                   # noqa: E402
    UnsupportedFeature, transpile_program)


_SUBCOMMANDS = {
    "run", "dev", "repl", "check", "version", "build", "bench", "inti", "kernel",
    "init", "fmt", "rapikan", "uji", "paket", "rekam", "putar",
    "tambah", "lepas", "lsp", "bersih", "clean", "bindgen", "mandiri",
}




def _read_source(path):
    return Path(path).read_text(encoding="utf-8-sig")



def _parse(source, filename):
    tokens = Lexer(source, filename).tokenize()
    return Parser(tokens, filename, source).parse()



def dump_ast(node, indent=0):
    """Cetak pohon AST untuk debugging (--dump-ast)."""
    pad = "  " * indent
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        fields = []
        for f in dataclasses.fields(node):
            if f.name in ("line", "col"):
                continue
            value = getattr(node, f.name)
            if value is None or isinstance(value, (str, int, float, bool)):
                fields.append(f"{f.name}={value!r}")
            else:
                fields.append(f.name)
        print(f"{pad}{type(node).__name__}({', '.join(fields)})")
        for f in dataclasses.fields(node):
            if f.name in ("line", "col"):
                continue
            value = getattr(node, f.name)
            if isinstance(value, (str, int, float, bool)) or value is None:
                continue
            print(f"{pad}  {f.name}:")
            _dump_value(value, indent + 2)
    else:
        _dump_value(node, indent)


def _dump_value(value, indent):
    if isinstance(value, list):
        for item in value:
            dump_ast(item, indent)
    elif isinstance(value, tuple):
        for item in value:
            dump_ast(item, indent)
    elif dataclasses.is_dataclass(value):
        dump_ast(value, indent)
    else:
        print("  " * indent + repr(value))


def _find_cpp_compiler():
    """Deteksi compiler C++ native: g++ -> clang++ -> c++."""
    for candidate in ("g++", "clang++", "c++"):
        found = shutil.which(candidate)
        if found:
            return found
    return None



_BUILD_CACHE_MAX_BYTES = 64 * 1024 * 1024


def _dir_size_bytes(path):
    total = 0
    count = 0
    if path.is_file():
        try:
            return path.stat().st_size, 1
        except OSError:
            return 0, 0
    for fp in path.rglob("*"):
        if fp.is_file():
            count += 1
            try:
                total += fp.stat().st_size
            except OSError:
                pass
    return total, count


def _prune_build_cache(root, max_bytes=_BUILD_CACHE_MAX_BYTES,
                       min_age_seconds=60.0):
    """Pangkas entri cache .mohede_build/ terlama bila total melebihi batas."""
    root = Path(root)
    if not root.is_dir():
        return 0
    now = time.time()
    entries = []
    total = 0
    for child in root.iterdir():
        sz, _cnt = _dir_size_bytes(child)
        try:
            mtime = child.stat().st_mtime
        except OSError:
            mtime = 0.0
        entries.append((mtime, sz, child))
        total += sz
    if total <= max_bytes:
        return 0
    entries.sort(key=lambda item: item[0])
    freed = 0
    for mtime, sz, child in entries:
        if total <= max_bytes:
            break
        if min_age_seconds > 0 and (now - mtime) < min_age_seconds:
            continue
        try:
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)
            if not child.exists():
                total -= sz
                freed += sz
        except OSError:
            pass
    return freed


def _summarize_cpp_error(raw_error):
    """Ringkas log gagal kompilasi C++ menjadi 1 baris bersih tanpa dump template."""
    text = str(raw_error or "").strip()
    if not text:
        return "kompilasi C++ gagal"
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "kompilasi C++ gagal"
    if not text.startswith("Kompilasi C++ gagal"):
        first = lines[0]
        return first[:157] + "..." if len(first) > 160 else first
    picked = ""
    for ln in lines[1:]:
        low = ln.lower()
        if "fatal error:" in low or ": error:" in low or low.startswith("error:"):
            idx = low.find("error:")
            picked = ln[idx + 6:].strip() if idx != -1 else ln
            break
    if not picked:
        for ln in lines[1:]:
            if not ln.lower().startswith("note:") and not ln.startswith("In file included"):
                picked = ln
                break
    if not picked:
        picked = "kompilasi C++ gagal"
    # Sederhanakan nama template STL panjang agar terbaca manusia
    picked = re.sub(r"std::__cxx11::basic_string<[^>]+>", "string", picked)
    picked = re.sub(r"<[^<>]{24,}>", "<...>", picked)
    picked = re.sub(r"<[^<>]{24,}>", "<...>", picked)
    picked = " ".join(picked.split())
    if len(picked) > 140:
        picked = picked[:137] + "..."
    return picked


def _local_build_root():
    """Direktori build lokal yang aman dari penguncian temp Windows."""
    root = Path.cwd() / ".mohede_build"
    root.mkdir(parents=True, exist_ok=True)
    _prune_build_cache(root)
    return root


def cmd_bersih(args):
    """Bersihkan direktori cache build sementara (.mohede_build/)."""
    root = Path.cwd() / ".mohede_build"
    if not root.exists():
        print("Tidak ada cache .mohede_build/ yang perlu dibersihkan.")
        return 0
    total_bytes, file_count = _dir_size_bytes(root)
    _cleanup_build_dir(root)
    if root.exists():
        rem_bytes, rem_count = _dir_size_bytes(root)
        freed_files = max(0, file_count - rem_count)
        freed_mb = max(0, total_bytes - rem_bytes) / (1024 * 1024)
        print(
            f"Sebagian .mohede_build/ dibersihkan: {freed_files} berkas dihapus "
            f"({freed_mb:.2f} MB dibebaskan); {rem_count} berkas masih terkunci."
        )
        return 0
    mb = total_bytes / (1024 * 1024)
    print(f"Berhasil membersihkan .mohede_build/: {file_count} berkas dihapus ({mb:.2f} MB dibebaskan).")
    return 0



def _cleanup_build_dir(workdir):
    for _attempt in range(5):
        try:
            shutil.rmtree(workdir)
            return
        except OSError:
            time.sleep(0.2)
    shutil.rmtree(workdir, ignore_errors=True)



def _move_exe_into_place(intermediate, exe_path):
    """Pindahkan .exe hasil kompilasi dengan retry anti-lock Windows."""
    exe_path = Path(exe_path)
    exe_path.parent.mkdir(parents=True, exist_ok=True)
    last_exc = None
    for attempt in range(6):
        try:
            os.replace(intermediate, exe_path)
            return exe_path
        except OSError as exc:
            last_exc = exc
            try:
                shutil.copy2(intermediate, exe_path)
                return exe_path
            except OSError as copy_exc:
                last_exc = copy_exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(
        f"File output terkunci (mungkin sedang berjalan/dipindai "
        f"antivirus): {exe_path}. Tutup prosesnya lalu build ulang. "
        f"Binary sementara tersedia di: {intermediate} ({last_exc})")

def _compile_cpp_code(cpp_code, exe_path):
    """Kompilasi kode C++23 menjadi binary native yang teroptimasi agresif.
    Flag utama: ``-O3 -march=native -flto -std=c++23 -pthread``
    (auto-vectorization/SIMD diaktifkan compiler bila pola loop
    memungkinkan). Bila compiler tidak mendukung C++23/-march=native
    (mis. clang sangat lama), dicoba fallback ``-O3 -std=c++20``.

    Sumber & objek antara ditulis di direktori lokal ``.mohede_build/``
    (bukan temp sistem) dan `.exe` antara dipindahkan ke tujuan dengan
    retry — menghindari penguncian file sementara oleh antivirus/OS
    Windows yang kerap menggagalkan build di folder temp.
    """
    compiler = _find_cpp_compiler()
    if compiler is None:
        raise RuntimeError("Compiler C++ (g++/clang++) tidak ditemukan di PATH")

    exe_path = Path(exe_path)
    exe_path.parent.mkdir(parents=True, exist_ok=True)
    flag_sets = [
        ["-O3", "-march=native", "-flto", "-std=c++23", "-pthread"],
        ["-O3", "-std=c++20", "-pthread"],
    ]
    last_error = ""
    total_elapsed = 0.0
    workdir = Path(tempfile.mkdtemp(prefix="build-", dir=str(_local_build_root())))

    try:
        cpp_path = workdir / "program.cpp"
        cpp_path.write_text(cpp_code, encoding="utf-8")
        intermediate = workdir / "program.exe" if sys.platform.startswith("win") else workdir / "program"

        for flags in flag_sets:
            cmd = [compiler, *flags]
            if sys.platform.startswith("win"):
                cmd.extend(["-static", "-Wl,--stack,16777216"])
            cmd += ["-o", str(intermediate), str(cpp_path)]
            if sys.platform.startswith("win"):
                cmd.append("-lpsapi")

            started = time.perf_counter()
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace")
            total_elapsed += time.perf_counter() - started

            if proc.returncode == 0:
                _move_exe_into_place(intermediate, exe_path)
                return compiler, total_elapsed

            last_error = (proc.stderr or proc.stdout or "")[-3000:]
    finally:
        _cleanup_build_dir(workdir)

    raise RuntimeError(f"Kompilasi C++ gagal:\n{last_error}")

def _run_native_program(program, source_path=None):
    """Transpile + compile + jalankan native; kembalikan exit code."""
    cpp_code = transpile_program(program, source_path=source_path)
    rundir = Path(tempfile.mkdtemp(
        prefix="run-", dir=str(_local_build_root())))
    try:
        exe_name = "program_native.exe" if sys.platform.startswith("win") \
            else "program_native"
        exe_path = rundir / exe_name
        _compile_cpp_code(cpp_code, exe_path)
        proc = subprocess.run([str(exe_path)])
        return proc.returncode
    finally:
        _cleanup_build_dir(rundir)



def _berkas_sama(a, b):
    a, b = Path(a), Path(b)
    return a.resolve() == b.resolve() or (a.exists() and b.exists() and a.samefile(b))


def _build_profil_inti(args):
    from mohede.inti_compiler import compile_inti_source
    source = _read_source(args.file)
    fmt = getattr(args, "format", None) or "objek"
    target = getattr(args, "target", None) or "x86_64-bebas"
    if getattr(args, "cepat", False):
        safety_mode = "cepat"
    elif getattr(args, "kecil", False):
        safety_mode = "kecil"
    else:
        safety_mode = "aman"
    ext_map = {
        "objek": ".o",
        "pustaka": ".a",
        "biner": ".bin",
        "eksekusi": ".exe" if os.name == "nt" else "",
        "cpp": ".cpp",
        "llvm": ".ll",
        "objek-llvm": ".o",
    }
    if getattr(args, "output", None):
        out_path = Path(args.output)
    else:
        out_path = Path(args.file).with_suffix(ext_map.get(fmt, ".o"))
    if _berkas_sama(out_path, args.file):
        print("Tujuan build tidak boleh menimpa sumber.", file=sys.stderr)
        return 1
    ld_script = Path(args.skrip_tautan) if getattr(args, "skrip_tautan", None) else None
    emit_ir = bool(getattr(args, "dump_ir", False))
    stack_rep = bool(getattr(args, "laporan_stack", False))

    res = compile_inti_source(
        source=source,
        filename=str(args.file),
        output_path=out_path,
        fmt=fmt,
        target=target,
        safety_mode=safety_mode,
        linker_script=ld_script,
        emit_ir=emit_ir,
        stack_report=stack_rep,
    )
    if not res.ok:
        if res.diagnostics:
            for d in res.diagnostics:
                print(d.format(str(args.file), source), file=sys.stderr)
        if res.compiler_stderr:
            if getattr(args, "debug_cpp", False) or not res.diagnostics:
                print(res.compiler_stderr, file=sys.stderr)
            else:
                print(f"Gagal kompilasi inti: {_summarize_cpp_error(res.compiler_stderr)}",
                      file=sys.stderr)
        return 1
    if emit_ir and res.ir_dump:
        print(res.ir_dump)
    if stack_rep and res.stack_report:
        print(res.stack_report)
    print(
        f"Berhasil (profil inti): {res.output_path} "
        f"[format={fmt}, target={target}, mode={safety_mode}, "
        f"{res.size_bytes} byte, {res.compile_seconds:.2f}s]"
    )
    return 0


def cmd_build(args):
    if args.format in ("llvm", "objek-llvm") and args.profil != "inti":
        print("Format LLVM memerlukan --profil inti.", file=sys.stderr)
        return 1
    if getattr(args, "format", None) in ("gim3d", "apk"):
        from mohede.gim3d import bangun
        try:
            if args.profil == "inti":
                raise ValueError("Pentas3D memerlukan profil aplikasi")
            hasil = bangun(Path(args.file), args.format, args.output, args.aset)
        except (ValueError, RuntimeError, OSError) as err:
            print(f"Gagal membangun gim 3D: {err}", file=sys.stderr)
            return 1
        print(f"Berhasil: {hasil} ({hasil.stat().st_size // 1024} KB, offline)")
        return 0
    if getattr(args, "aset", None):
        print("--aset hanya untuk --format gim3d atau apk", file=sys.stderr)
        return 1
    if getattr(args, "profil", "aplikasi") == "inti":
        return _build_profil_inti(args)
    source = _read_source(args.file)
    program = _parse(source, str(args.file))
    exe_path = Path(args.output) if getattr(args, "output", None) \
        else Path(args.file).with_suffix(".exe")
    if _berkas_sama(exe_path, args.file):
        print("Tujuan build tidak boleh menimpa sumber.", file=sys.stderr)
        return 1
    try:
        cpp_code = transpile_program(
            program, source_path=Path(args.file).resolve())
    except UnsupportedFeature as err:
        print(f"Gagal build native: {err}", file=sys.stderr)
        print("Program ini memakai fitur runtime penuh (mis. "
              "Layanan/Web/BasisData/Permainan, komponen, lambda) yang "
              "dijalankan lewat interpreter: "
              f"python mohede.py run {args.file}", file=sys.stderr)
        return 1
    if _find_cpp_compiler() is None:
        cpp_path = exe_path.with_suffix(".cpp")
        if _berkas_sama(cpp_path, args.file):
            print("Tujuan C++ tidak boleh menimpa sumber.", file=sys.stderr)
            return 1
        cpp_path.write_text(cpp_code, encoding="utf-8")
        print("Compiler C++ (g++/clang++) tidak ditemukan di PATH.",
              file=sys.stderr)
        print(f"Sumber C++23 disimpan sebagai fallback: {cpp_path}",
              file=sys.stderr)
        print("Pasang MinGW-w64 (g++) atau clang, lalu ulangi build.",
              file=sys.stderr)
        return 1
    try:
        compiler, seconds = _compile_cpp_code(cpp_code, exe_path)
    except RuntimeError as err:
        if getattr(args, "debug_cpp", False):
            print(str(err), file=sys.stderr)
        else:
            print(f"Gagal build native: {_summarize_cpp_error(err)} "
                  f"(gunakan --debug-cpp untuk rincian log C++)", file=sys.stderr)
        return 1
    size_kb = exe_path.stat().st_size // 1024
    print(f"Berhasil: {exe_path} ({Path(compiler).name} -O3 "
          f"-march=native -flto C++23, kompilasi {seconds:.1f}s, "
          f"{size_kb} KB) — mandiri, tanpa Python")
    return 0

def cmd_run(args):
    source = _read_source(args.file)
    program = _parse(source, str(args.file))
    if args.dump_ast:
        dump_ast(program)
        return 0
    native_only = getattr(args, "native", False)
    use_interpreter = getattr(args, "interpret", False)
    if not use_interpreter:
        try:
            return _run_native_program(
                program, source_path=Path(args.file).resolve())
        except UnsupportedFeature as err:
            if native_only:
                print(f"Gagal menjalankan native: {err}",
                      file=sys.stderr)
                return 1
            print(f"Catatan: {err}; menjalankan via interpreter.",
                  file=sys.stderr)
        except RuntimeError as err:
            debug_cpp = getattr(args, "debug_cpp", False)
            if native_only:
                if debug_cpp:
                    print(str(err), file=sys.stderr)
                else:
                    print(f"Gagal menjalankan native: {_summarize_cpp_error(err)} "
                          f"(gunakan --debug-cpp untuk rincian log C++)",
                          file=sys.stderr)
                return 1
            if debug_cpp:
                print(f"Catatan: kompilasi native gagal ({err}); "
                      f"menjalankan via interpreter.", file=sys.stderr)
            else:
                print(f"Catatan: kompilasi native gagal "
                      f"({_summarize_cpp_error(err)}); menjalankan via interpreter. "
                      f"(gunakan --debug-cpp untuk rincian)",
                      file=sys.stderr)
    interp = Interpreter()
    env = interp.make_global_env()
    interp.execute(program, env, str(args.file), source)
    return 0

def cmd_check(args):
    source = _read_source(args.file)
    program = _parse(source, str(args.file))
    if getattr(args, "profil", "aplikasi") == "inti":
        from mohede.inti_checker import check_inti_program
        from mohede.inti_compiler import _target_to_arch
        from mohede.ir import format_ir, format_stack_report
        target = getattr(args, "target", None) or "x86_64-bebas"
        diags, ir_mod = check_inti_program(
            program, filename=str(args.file), source=source,
            target_arch=_target_to_arch(target),
        )
        if diags:
            for d in diags:
                print(d.format(str(args.file), source), file=sys.stderr)
            if any(d.severity == 1 for d in diags) or ir_mod is None:
                return 1
        if ir_mod is not None:
            if getattr(args, "dump_ir", False):
                print(format_ir(ir_mod))
            if getattr(args, "laporan_stack", False):
                print(format_stack_report(ir_mod))
        print(f"OK: {args.file} valid (profil inti: analisis statis E001-E012 + IR lulus)")
        return 0
    if getattr(args, "ketat", False):
        from mohede.typechecker import check_program
        diags = check_program(
            program, filename=str(args.file), source=source,
            strict=True, source_path=Path(args.file).resolve())
        if diags:
            for d in diags:
                err = MohedeError(
                    d.message, d.line, d.col, str(args.file), source,
                    kind="Error Tipe Statis")
                print(err.format(), file=sys.stderr)
            return 1
        print(f"OK: {args.file} valid (sintaks + pemeriksaan tipe ketat lulus)")
        return 0
    print(f"OK: {args.file} valid (lexer + parser berhasil)")
    return 0

def _snapshot_mtimes(target_file):
    base = Path(target_file).resolve().parent
    snap = {}
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".mhd", ".ns", ".css", ".js", ".svg", ".html"):
            try:
                snap[str(p)] = p.stat().st_mtime_ns
            except OSError:
                pass
    try:
        resolved = str(Path(target_file).resolve())
        snap[resolved] = Path(resolved).stat().st_mtime_ns
    except OSError:
        pass
    return snap


def cmd_dev(args):
    """Jalankan aplikasi web .mhd dalam mode dev dengan hot-reload otomatis."""
    import os
    target = Path(args.file).resolve()
    if not target.is_file():
        print(f"Error: file tidak ditemukan: {args.file}", file=sys.stderr)
        return 1
    env = dict(os.environ)
    env["MOHEDE_DEV_MODE"] = "1"
    if getattr(args, "port", None):
        env["PORT"] = str(args.port)

    def spawn():
        return subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run", "--interpret", str(target)],
            cwd=str(target.parent), env=env,
        )

    print(f"[Mohede Dev] Memantau {target.name} (hot-reload aktif, Ctrl+C untuk berhenti)...", flush=True)
    snap = _snapshot_mtimes(target)
    proc = spawn()
    try:
        while True:
            time.sleep(0.5)
            new_snap = _snapshot_mtimes(target)
            if new_snap != snap:
                snap = new_snap
                print(f"[Mohede Dev] Perubahan terdeteksi — memuat ulang {target.name}...", flush=True)
                try:
                    _parse(_read_source(target), str(target))
                except MohedeError as err:
                    print(err.format(), file=sys.stderr, flush=True)
                    continue
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                proc = spawn()
    except KeyboardInterrupt:
        print("\n[Mohede Dev] Dihentikan.", flush=True)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
    return 0


def _strip_line_code_skeleton(line):
    """Hapus komentar dan isi string pada satu baris untuk klasifikasi blok kertas."""
    out = []
    i = 0
    n = len(line)
    quote = None
    raw_q = False
    while i < n:
        ch = line[i]
        if quote:
            if not raw_q and ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                out.append(quote)
                quote = None
                raw_q = False
            i += 1
            continue
        if line[i:i + 2] == "//" or ch == "#":
            break
        if line[i:i + 2] == "/*":
            end = line.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
            continue
        if ch in "rR" and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] in "_$")):
            if i + 1 < n and line[i + 1] in ('"', "'"):
                quote = line[i + 1]
                raw_q = True
                out.append(quote)
                i += 2
                continue
        if ch in ('"', "'"):
            quote = ch
            raw_q = False
            out.append(quote)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out).strip()


def _classify_paper_line(clean, next_starts_brace=False):
    """Klasifikasikan satu baris skeleton menjadi 'open' | 'mid' | 'close' | 'none'."""
    if not clean:
        return "none"
    if clean in ("selesai", "akhir"):
        return "close"
    if clean.endswith("{") or clean.endswith("}") or next_starts_brace:
        return "none"
    if re.match(r"^(selainnya\b|selain\s+jika\b|tangkap\b)", clean):
        return "mid"
    if re.match(r"^jika\b", clean):
        if re.search(r"\bmaka\s+\S", clean):
            return "none"
        return "open"
    if re.match(r"^selama\b", clean):
        if re.search(r"\b(maka|lakukan)\s+\S", clean):
            return "none"
        return "open"
    if re.match(r"^ulangi\b.*\bkali\s*$", clean):
        return "open"
    if re.match(r"^hitung\b.*(\bsampai\b|\.\.)", clean):
        if re.search(r"\b(maka|lakukan)\s+\S", clean):
            return "none"
        return "open"
    if re.match(r"^untuk\b", clean) and not re.match(r"^untuk\s*\(", clean) \
            and re.search(r"\bdari\b", clean):
        if re.search(r"\b(maka|lakukan)\s+\S", clean):
            return "none"
        return "open"
    if re.match(r"^(asinkron\s+)?tugas\s+[A-Za-z_][\w$]*", clean):
        if "=>" in clean:
            return "none"
        return "open"
    if re.match(r"^(kelas|class)\s+[A-Za-z_][\w$]*", clean):
        return "open"
    if clean == "coba":
        return "open"
    if re.search(r"(?:^|=\s*|kembalikan\s+)cocokkan\b", clean):
        return "open"
    return "none"


def _paper_block_depth(text):
    """Hitung kedalaman blok bergaya kertas (maka/hitung/tugas/... sampai selesai)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    depth = 0
    in_triple = None
    in_block_comment = False
    for idx, raw in enumerate(lines):
        if in_triple or in_block_comment:
            i = 0
            while i < len(raw):
                if in_block_comment:
                    if raw[i:i + 2] == "*/":
                        in_block_comment = False
                        i += 2
                    else:
                        i += 1
                elif in_triple:
                    if raw[i:i + 3] == in_triple:
                        in_triple = None
                        i += 3
                    else:
                        i += 1
            continue
        stripped = raw.strip()
        if not stripped:
            continue
        if '"""' in stripped or "'''" in stripped:
            for q in ('"""', "'''"):
                if stripped.count(q) % 2 == 1:
                    in_triple = q
                    break
            continue
        if "/*" in stripped and "*/" not in stripped:
            in_block_comment = True
            continue
        nxt_brace = False
        for j in range(idx + 1, len(lines)):
            s2 = lines[j].strip()
            if s2:
                nxt_brace = s2.startswith("{")
                break
        kind = _classify_paper_line(_strip_line_code_skeleton(stripped), nxt_brace)
        if kind == "open":
            depth += 1
        elif kind == "close":
            depth = max(0, depth - 1)
    return depth


def _braces_balanced(text):
    brace_depth = 0
    paren_depth = 0
    brack_depth = 0
    stack = []  # ("string"|"triple", quote, raw) or ("interp", depth)
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        frame = stack[-1] if stack else None
        if frame and frame[0] in ("string", "triple"):
            kind, quote, is_raw = frame
            if not is_raw and ch == "$" and i + 1 < n and text[i + 1] == "{":
                stack.append(("interp", 0))
                i += 2
                continue
            if not is_raw and ch == "\\" and i + 1 < n:
                i += 2
                continue
            if kind == "triple" and text[i:i + 3] == quote * 3:
                stack.pop()
                i += 3
                continue
            if kind == "string" and ch == quote:
                stack.pop()
                i += 1
                continue
            i += 1
            continue
        if frame and frame[0] == "interp":
            if ch == "{":
                stack[-1] = ("interp", frame[1] + 1)
                i += 1
                continue
            if ch == "}":
                if frame[1] == 0:
                    stack.pop()
                else:
                    stack[-1] = ("interp", frame[1] - 1)
                i += 1
                continue
        if ch == "#" or (ch == "/" and i + 1 < n and text[i + 1] == "/"):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                return False
            i = end + 2
            continue
        if ch in "rR" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] in "_$")):
            if text[i + 1:i + 4] in ('"""', "'''"):
                stack.append(("triple", text[i + 1], True))
                i += 4
                continue
            if i + 1 < n and text[i + 1] in ('"', "'"):
                stack.append(("string", text[i + 1], True))
                i += 2
                continue
        if text[i:i + 3] in ('"""', "'''"):
            stack.append(("triple", ch, False))
            i += 3
            continue
        if ch in ('"', "'"):
            stack.append(("string", ch, False))
            i += 1
            continue
        if ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1
        elif ch == "(":
            paren_depth += 1
        elif ch == ")":
            paren_depth -= 1
        elif ch == "[":
            brack_depth += 1
        elif ch == "]":
            brack_depth -= 1
        i += 1
    return (brace_depth <= 0 and paren_depth <= 0
            and brack_depth <= 0 and not stack
            and _paper_block_depth(text) <= 0)



def cmd_repl(args):
    interp = Interpreter()
    env = interp.make_global_env()
    print(f"Mohede REPL v{__version__} — ketik 'keluar' untuk berhenti.")
    buffer = ""
    while True:
        prompt = "... " if buffer else ">>> "
        try:
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not buffer and line.strip() in ("keluar", "exit", "quit"):
            break
        buffer = (buffer + "\n" + line) if buffer else line
        if not buffer.strip():
            buffer = ""
            continue
        if not _braces_balanced(buffer):
            continue
        chunk, buffer = buffer, ""
        try:
            program = _parse(chunk, "<repl>")
            kind, value = interp.eval_repl_chunk(
                program, env, "<repl>", chunk)
            if kind == "expr" and value is not None:
                print(stringify(value))
        except MohedeError as err:
            print(err.format(), file=sys.stderr)
        except RecursionError:
            print("Error Runtime: rekursi terlalu dalam", file=sys.stderr)
    return 0

def _bench_loop_source(loop_count):
    return (
        "buat total = 0\n"
        "buat i = 0\n"
        f"selama i < {int(loop_count)} {{\n"
        "    total += i\n"
        "    i += 1\n"
        "}\n"
        "cetak(total)\n"
    )


def _bench_fib_source(fib_n):
    return (
        "tugas fib(n) {\n"
        "    jika n < 2 { kembalikan n }\n"
        "    kembalikan fib(n - 1) + fib(n - 2)\n"
        "}\n"
        f"cetak(fib({int(fib_n)}))\n"
    )



def _time_interpreter(source):
    out = io.StringIO()
    started = time.perf_counter()
    with contextlib.redirect_stdout(out):
        Interpreter().run_source(source, "<bench>")
    return time.perf_counter() - started, out.getvalue().strip()


def _time_python(code):
    """Jalankan beban kerja Python setara dari string kode."""
    out = io.StringIO()
    namespace = {}
    started = time.perf_counter()
    with contextlib.redirect_stdout(out):
        exec(code, namespace)  # noqa: S102 - beban kerja bench internal
    return time.perf_counter() - started, out.getvalue().strip()


def _cek_hasil_bench(nama, *hasil):
    if not hasil or not hasil[0] or len(set(hasil)) != 1:
        raise RuntimeError(f"Hasil {nama} berbeda: {', '.join(hasil)}")


def _baca_bench(nama, data):
    try:
        nilai, waktu = data.splitlines()
        detik = float(waktu)
        if not nilai or not math.isfinite(detik) or detik <= 0:
            raise ValueError
    except ValueError:
        raise RuntimeError(f"Hasil atau waktu {nama} tidak valid") from None
    return detik, nilai


def _time_native(beban, enable_unbox=True):
    """Kompilasi sekali per mode. Setiap beban mencetak satu hasil dan diukur terpisah."""
    wrapped = "".join(
        f"buat awal{i} = Waktu.ms()\n{source}\ncetak((Waktu.ms() - awal{i}) / 1000.0)\n"
        for i, source in enumerate(beban.values())
    ) + "cetak(memoriMB())\n"
    program = _parse(wrapped, "<bench-native>")
    cpp_code = transpile_program(program, enable_unbox=enable_unbox)
    benchdir = Path(tempfile.mkdtemp(
        prefix="bench-", dir=str(_local_build_root())))
    try:
        exe_name = "bench_native.exe" if sys.platform.startswith("win") \
            else "bench_native"
        exe_path = benchdir / exe_name
        compiler, compile_seconds = _compile_cpp_code(cpp_code, exe_path)
        proc = subprocess.run([str(exe_path)], capture_output=True,
                              text=True, encoding="utf-8",
                              errors="replace")
    finally:
        _cleanup_build_dir(benchdir)

    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "binary native gagal")
    lines = proc.stdout.strip().splitlines()
    if len(lines) != 2 * len(beban) + 1:
        raise RuntimeError("Jumlah hasil benchmark native tidak sesuai")
    try:
        memori = float(lines[-1])
        if not math.isfinite(memori) or memori < 0:
            raise ValueError
    except ValueError:
        raise RuntimeError("Data memori benchmark tidak valid") from None
    hasil = {nama: _baca_bench(nama, "\n".join(lines[2 * i:2 * i + 2]))
             for i, nama in enumerate(beban)}
    return hasil, compiler, compile_seconds, memori


def _bench_parallel_source(jobs, work_n):
    return (
        f"tugas kerjaBerat(benih) {{\n"
        f"    buat total = 0\n"
        f"    buat i = 0\n"
        f"    selama i < {work_n} {{\n"
        f"        total += ((i + benih) * 31) % 997\n"
        f"        i += 1\n"
        f"    }}\n"
        f"    kembalikan total\n"
        f"}}\n"
        f"buat daftarBenih = range(1, {jobs + 1})\n"
        f"buat hasil = paralelPeta(daftarBenih, kerjaBerat)\n"
        f"cetak(hasil.jumlah())\n"
    )


def _bench_lcg_source(lcg_n):
    return (
        "tugas lcgKetat(batas: bulat): bulat {\n"
        "    buat acc: bulat = 1\n"
        "    buat i: bulat = 0\n"
        "    selama i < batas {\n"
        "        acc = (acc * 31 + i) % 1000000007\n"
        "        i += 1\n"
        "    }\n"
        "    kembalikan acc\n"
        "}\n"
        f"cetak(lcgKetat({int(lcg_n)}))\n"
    )


def _bench_fib_ketat_source(fib_n):
    return (
        "tugas fibKetat(n: bulat): bulat {\n"
        "    jika n < 2 { kembalikan n }\n"
        "    kembalikan fibKetat(n - 1) + fibKetat(n - 2)\n"
        "}\n"
        f"cetak(fibKetat({int(fib_n)}))\n"
    )


def cmd_bench(args):
    if getattr(args, "sistem", False):
        from mohede.inti_compiler import run_systems_benchmark
        return run_systems_benchmark(cepat=getattr(args, "cepat", False))
    if getattr(args, "lintas", False):
        from mohede.lintas import ukur
        return ukur(args.cepat)
    cepat = getattr(args, "cepat", False)
    if cepat:
        loop_small, fib_small = 200_000, 20
        loop_native, fib_native = 10_000_000, 30
        par_jobs, par_work = 8, 1_500_000
        lcg_n, fib_typed_n = 25_000_000, 33
    else:
        loop_small, fib_small = 1_000_000, 24
        loop_native, fib_native = 100_000_000, 35
        par_jobs, par_work = 8, 10_000_000
        lcg_n, fib_typed_n = 100_000_000, 36

    print("=" * 68)
    print(f"Benchmark Mohede {__version__} vs Python 3 — Loop, Fib, Multi-Core & Unboxed")
    print("=" * 68)



    py_loop = (
        "total = 0\n"
        "i = 0\n"
        f"while i < {loop_small}:\n"
        "    total += i\n"
        "    i += 1\n"
        "print(total)\n")
    py_fib = (
        "def fib(n):\n"
        "    return n if n < 2 else fib(n - 1) + fib(n - 2)\n"
        f"print(fib({fib_small}))\n")
    py_par = (
        "from concurrent.futures import ThreadPoolExecutor\n"
        "def kerja(benih):\n"
        "    total = 0\n"
        "    i = 0\n"
        f"    while i < {par_work}:\n"
        "        total += ((i + benih) * 31) % 997\n"
        "        i += 1\n"
        "    return total\n"
        f"with ThreadPoolExecutor(max_workers={par_jobs}) as ex:\n"
        f"    res = list(ex.map(kerja, range(1, {par_jobs + 1})))\n"
        "print(sum(res))\n")

    print(f"[1. Loop] {loop_small:,} iterasi (interpreter & Python)")
    t_interp_loop, out_i = _time_interpreter(
        _bench_loop_source(loop_small))
    print(f"  Interpreter Mohede   : {t_interp_loop:.3f} dtk [hasil: {out_i}]")
    t_py_loop, out_p = _time_python(py_loop)
    print(f"  Python 3 (setara)    : {t_py_loop:.3f} dtk [hasil: {out_p}]")

    print(f"[2. Fibonacci] fib({fib_small}) rekursif (interpreter & Python)")
    t_interp_fib, out_i2 = _time_interpreter(
        _bench_fib_source(fib_small))
    print(f"  Interpreter Mohede   : {t_interp_fib:.3f} dtk [hasil: {out_i2}]")
    t_py_fib, out_p2 = _time_python(py_fib)
    print(f"  Python 3 (setara)    : {t_py_fib:.3f} dtk [hasil: {out_p2}]")

    print(f"[3. Multi-Core Thread] {par_jobs}x {par_work:,} iterasi (Python ThreadPoolExecutor)")
    t_py_par, out_pp = _time_python(py_par)
    print(f"  Python 3 Threads     : {t_py_par:.3f} dtk [hasil: {out_pp}]")


    if _find_cpp_compiler() is None:
        print("Native C++23           : compiler C++ tidak ditemukan "
              "di PATH (pasang g++/clang++ untuk hasil native).")
        return 0
    try:
        ketat = {"LCG": _bench_lcg_source(lcg_n), "Fib ketat": _bench_fib_ketat_source(fib_typed_n)}
        boxed, compiler, cs_box, mem_box = _time_native({
            "loop": _bench_loop_source(loop_native),
            "Fib": _bench_fib_source(fib_native), **ketat,
        }, enable_unbox=False)
        unboxed, _, cs_unb, mem_unb = _time_native({
            "paralel": _bench_parallel_source(par_jobs, par_work), **ketat,
        }, enable_unbox=True)
        mem_native = max(mem_box, mem_unb)
        t_nat_loop, out_n = boxed["loop"]
        t_nat_fib, out_n2 = boxed["Fib"]
        t_nat_par, out_np = unboxed["paralel"]
        t_lcg_box, v_lcg_box = boxed["LCG"]
        t_fib_box, v_fib_box = boxed["Fib ketat"]
        t_lcg_unb, v_lcg_unb = unboxed["LCG"]
        t_fib_unb, v_fib_unb = unboxed["Fib ketat"]
    except (UnsupportedFeature, RuntimeError) as err:
        print(f"Native C++23           : gagal ({err})")
        return 1

    py_lcg = (
        "acc = 1\n"
        "i = 0\n"
        f"while i < {lcg_n}:\n"
        "    acc = (acc * 31 + i) % 1000000007\n"
        "    i += 1\n"
        "print(acc)\n")
    py_fib_typed = (
        "def fib(n):\n"
        "    return n if n < 2 else fib(n - 1) + fib(n - 2)\n"
        f"print(fib({fib_typed_n}))\n")
    t_py_lcg, v_py_lcg = _time_python(py_lcg)
    t_py_fib_t, v_py_fib_t = _time_python(py_fib_typed)


    try:
        _cek_hasil_bench("loop interpreter", out_i, out_p)
        _cek_hasil_bench("Fib interpreter", out_i2, out_p2)
        _cek_hasil_bench("loop native", out_n, str(loop_native * (loop_native - 1) // 2))
        a, b = 0, 1
        for _ in range(fib_native):
            a, b = b, a + b
        _cek_hasil_bench("Fib native", out_n2, str(a))
        _cek_hasil_bench("paralel", out_pp, out_np)
        _cek_hasil_bench("LCG", v_py_lcg, v_lcg_box, v_lcg_unb)
        _cek_hasil_bench("Fib ketat", v_py_fib_t, v_fib_box, v_fib_unb)
    except RuntimeError as err:
        print(f"Verifikasi gagal: {err}")
        return 1

    cxx = Path(compiler).name
    print(f"Verifikasi hasil lulus. Kompilasi mode Nilai {cs_box:.1f} dtk, Unboxed {cs_unb:.1f} dtk.")
    print(f"[1. Loop Native C++23] {loop_native:,} iterasi ({cxx} -O3 "
          f"-march=native -flto): "
          f"{t_nat_loop:.3f} dtk [hasil: {out_n}]")
    print(f"[2. Fib Native C++23] fib({fib_native}) ({cxx} -O3 "
          f"-march=native -flto): "
          f"{t_nat_fib:.3f} dtk [hasil: {out_n2}]")
    print(f"[3. Paralel Native C++23] {par_jobs}x {par_work:,} iterasi bebas GIL ({cxx} -O3): "
          f"{t_nat_par:.3f} dtk [hasil: {out_np}]")
    print(f"[4. Mode Ketat Unboxed C++23 vs Python 3] — non-collapsible LCG & fib({fib_typed_n}): bulat")
    print(f"  4a. LCG Python 3      ({lcg_n:,} iter)  : {t_py_lcg:.3f} dtk [hasil: {v_py_lcg}]")
    print(f"  4a. LCG Native Nilai  ({lcg_n:,} iter) : {t_lcg_box:.3f} dtk [hasil: {v_lcg_box}]")
    print(f"  4a. LCG Native Unboxed({lcg_n:,} iter) : {t_lcg_unb:.3f} dtk [hasil: {v_lcg_unb}]")
    print(f"  4b. Fib Python 3      (fib({fib_typed_n}))         : {t_py_fib_t:.3f} dtk [hasil: {v_py_fib_t}]")
    print(f"  4b. Fib Native Nilai  (fib({fib_typed_n}))         : {t_fib_box:.3f} dtk [hasil: {v_fib_box}]")
    print(f"  4b. Fib Native Unboxed(fib({fib_typed_n}): bulat)  : {t_fib_unb:.3f} dtk [hasil: {v_fib_unb}]")
    mem_python = peak_memory_mb()

    print(f"Memori puncak          : proses Python/interpreter "
          f"{mem_python:.1f} MB vs binary native {mem_native:.1f} MB "
          f"(puncak memori proses)")
    print("-" * 68)

    per_iter_interp = t_interp_loop / max(loop_small, 1)

    per_iter_py = t_py_loop / max(loop_small, 1)
    per_iter_native = t_nat_loop / max(loop_native, 1)
    ratio_interp = per_iter_interp / per_iter_native if per_iter_native else 0
    ratio_py_loop = per_iter_py / per_iter_native if per_iter_native else 0

    par_py_per_op = t_py_par / max(par_jobs * par_work, 1)

    par_nat_per_op = t_nat_par / max(par_jobs * par_work, 1)
    ratio_py_par = par_py_per_op / par_nat_per_op if par_nat_per_op else 0

    lcg_py_ns = (t_py_lcg / max(lcg_n, 1)) * 1e9

    lcg_box_ns = (t_lcg_box / max(lcg_n, 1)) * 1e9
    lcg_unb_ns = (t_lcg_unb / max(lcg_n, 1)) * 1e9
    ratio_lcg_py = lcg_py_ns / lcg_unb_ns if lcg_unb_ns else 0
    ratio_lcg_box = lcg_box_ns / lcg_unb_ns if lcg_unb_ns else 0
    ratio_fib_py = t_py_fib_t / t_fib_unb if t_fib_unb else 0
    ratio_fib_box = t_fib_box / t_fib_unb if t_fib_unb else 0

    print("Rasio di atas 1 berarti waktu eksekusi native lebih singkat.")
    print(f"Loop per iterasi   : Python {per_iter_py * 1e9:.1f} ns vs Mohede Native "
          f"{per_iter_native * 1e9:.2f} ns (Python/native {ratio_py_loop:.2f}x, "
          f"interpreter/native {ratio_interp:.2f}x)")
    print(f"Multi-Core bebas GIL: Python {par_py_per_op * 1e9:.1f} ns/op vs Mohede Native "
          f"{par_nat_per_op * 1e9:.2f} ns/op (Python/native {ratio_py_par:.2f}x)")
    print(f"LCG Unboxed Ketat  : Python {lcg_py_ns:.1f} ns/iter vs Nilai {lcg_box_ns:.2f} ns vs Unboxed "
          f"{lcg_unb_ns:.2f} ns (Python/Unboxed {ratio_lcg_py:.2f}x, "
          f"Nilai/Unboxed {ratio_lcg_box:.2f}x)")
    print(f"Fib({fib_typed_n}) Unboxed  : Python {t_py_fib_t:.3f} dtk vs Nilai {t_fib_box:.3f} dtk vs Unboxed "
          f"{t_fib_unb:.3f} dtk (Python/Unboxed {ratio_fib_py:.2f}x, "
          f"Nilai/Unboxed {ratio_fib_box:.2f}x)")
    return 0

# =====================================================================
# CLI All-in-One v1.1.0: init, fmt, uji
# =====================================================================
_INIT_TEMPLATES = {
    "ai": Path(__file__).resolve().parent / "mohede" / "templat" / "ai",
    "cli": {
        "utama.mhd": (
            "// Proyek CLI Mohede\n"
            "buat nama = \"Dunia\"\n"
            "buat angka = [1, 2, 3, 4, 5]\n"
            "buat kuadrat = angka.peta(tugas(x) => x * x)\n"
            "cetak(\"Ya'ahowu, ${nama}!\")\n"
            "cetak(\"Kuadrat: ${kuadrat}, Jumlah: ${kuadrat.jumlah()}\")\n"
        ),
        "uji_utama.mhd": (
            "tugas uji_kuadrat() {\n"
            "    buat hasil = [2, 3, 4].peta(tugas(x) => x * x)\n"
            "    assert(hasil.jumlah() == 29, \"Jumlah harus 29\")\n"
            "}\n"
        ),
    },
    "web": {
        "utama.mhd": (
            "// Aplikasi Web Fullstack Mohede\n"
            "tampilan Kartu(judul, isi) {\n"
            "    Tampilan.kartu(judul, Tampilan.elemen(\"p\", isi))\n"
            "}\n\n"
            "buat skrip = klien {\n"
            "    buat klik = status(0)\n"
            "    buat lbl = pilih(\"#hitung\")\n"
            "    efek(tugas() { jika lbl { lbl.textContent = teks(klik.ambil()) } })\n"
            "    dengar(\"#btn-klik\", \"click\", tugas() { klik.ubah(tugas(n) => n + 1) })\n"
            "}\n\n"
            "buat app = Layanan.buat(\"Web Mohede\")\n"
            "app.dapatkan(\"/\", tugas(req, res) {\n"
            "    buat isi = Kartu(\"Ya'ahowu dari Mohede!\", \"Klik tombol: <strong id='hitung'>0</strong>\") +\n"
            "        Tampilan.tombol(\"Tambah +1\", { id: \"btn-klik\", tipe: \"button\" })\n"
            "    res.html(Tampilan.halaman(\"Web Mohede\", isi, { skrip: skrip }))\n"
            "})\n"
            "app.jalankan(int(Berkas.env(\"PORT\", \"8000\")))\n"
        ),
        "uji_utama.mhd": (
            "tugas uji_halaman_web() {\n"
            "    buat html = Tampilan.halaman(\"Tes\", Tampilan.kartu(\"Halo\", \"Isi\"))\n"
            "    assert(html.contains(\"Halo\"), \"Judul kartu harus tampil\")\n"
            "}\n"
        ),
    },
    "api": {
        "utama.mhd": (
            "// REST API + Kripto + SQLite Mohede\n"
            "buat app = Layanan.buat(\"API Mohede\")\n"
            "app.dapatkan(\"/api/kesehatan\", tugas(req, res) {\n"
            "    res.json({ ok: benar, waktu: Waktu.iso(), id: Kripto.uuid() })\n"
            "})\n"
            "app.jalankan(int(Berkas.env(\"PORT\", \"8000\")))\n"
        ),
        "uji_utama.mhd": (
            "tugas uji_kripto_uuid() {\n"
            "    buat id = Kripto.uuid()\n"
            "    assert(panjang(id) == 36, \"UUID v4 harus 36 karakter\")\n"
            "}\n"
        ),
    },
    "game": {
        "utama.mhd": (
            "// Game 2D Mohede\n"
            "buat g = Permainan.buat(\"Mohede Arcade\", 800, 600)\n"
            "buat px = 380\n"
            "g.saatUpdate(tugas(dt) {\n"
            "    jika g.tombolDitekan(\"kanan\") { px += 240 * dt }\n"
            "    jika g.tombolDitekan(\"kiri\") { px -= 240 * dt }\n"
            "})\n"
            "g.saatGambar(tugas() {\n"
            "    g.bersihkan(\"#110f14\")\n"
            "    g.gambarKotak(px, 280, 44, 44, \"emas\")\n"
            "    g.gambarTeks(16, 24, \"Mohede Arcade\", \"putih\", 18, \"kiri\")\n"
            "})\n"
            "g.jalankan()\n"
        ),
        "uji_utama.mhd": (
            "tugas uji_tabrakan() {\n"
            "    assert(cekTabrakan({ x: 0, y: 0, w: 20, h: 20 }, { x: 10, y: 10, w: 20, h: 20 }))\n"
            "}\n"
        ),
    },
}

def _toml_escape(text):
    return str(text).replace("\\", "\\\\").replace('"', '\\"')



def _mohede_toml_text(name, template="cli"):
    return (
        "# Konfigurasi proyek Mohede\n"
        "[proyek]\n"
        f'nama = "{_toml_escape(name)}"\n'
        f'versi = "{__version__}"\n'
        'entry = "utama.mhd"\n'
        'bahasa = "id"\n'
        f'template = "{_toml_escape(template)}"\n'
        "\n"
        "[dependensi]\n"
        "# Contoh dependensi lokal (folder/file .mhd):\n"
        '# libku = "paket/libku"\n'
    )



def _read_toml(path):
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        import tomllib
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}



def _find_project_root(start):
    current = Path(start).resolve()
    if current.is_file():
        current = current.parent
    for _ in range(16):
        if (current / "mohede.toml").is_file():
            return current
        if current.parent == current:
            break
        current = current.parent
    return None



def cmd_init(args):
    target = Path(args.nama).resolve()
    tmpl_name = getattr(args, "template", "cli") or "cli"
    files = _INIT_TEMPLATES[tmpl_name]
    if isinstance(files, Path):
        if not (files / "utama.mhd").is_file():
            print(f"Templat {tmpl_name} belum terpasang. Gunakan paket Mohede lengkap.", file=sys.stderr)
            return 1
        files = {p.name: p.read_text(encoding="utf-8") for p in sorted(files.iterdir())
                 if p.is_file() and (p.suffix == ".mhd" or p.name == "README.md")}
    target.mkdir(parents=True, exist_ok=True)
    created = []
    for rel, content in files.items():
        fp = target / rel
        if not fp.exists():
            fp.write_text(content, encoding="utf-8")
            created.append(rel)
    toml_path = target / "mohede.toml"
    if not toml_path.exists():
        toml_path.write_text(
            _mohede_toml_text(target.name, tmpl_name),
            encoding="utf-8")
        created.append("mohede.toml")
    readme = target / "README.md"
    if not readme.exists():
        readme.write_text(
            f"# {target.name} (Mohede — template `{tmpl_name}`)\n\n"
            "```powershell\n"
            "python mohede.py run utama.mhd\n"
            "python mohede.py uji\n"
            "python mohede.py rapikan utama.mhd\n"
            "```\n",
            encoding="utf-8",
        )
        created.append("README.md")
    print(f"Proyek Mohede ({tmpl_name}) siap di: {target}")
    for c in created:
        print(f"  + {c}")
    return 0

def format_mohede_source(source):
    """Formatter deterministik 4-spasi untuk file .mhd (v2.2.0 `rapikan`).

    Merapikan indentasi berbasis kedalaman kurung kurawal, menghapus
    spasi di ujung baris, menormalkan baris kosong berlebih, dan aman
    terhadap string multi-line serta komentar blok.
    """
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []
    depth = 0
    in_triple = None  # '"""' atau "'''"
    in_block_comment = False
    def _scan_braces_outside_strings(line):
        nonlocal in_triple, in_block_comment
        opens = 0
        closes = 0
        i = 0
        n = len(line)
        quote = None
        raw_quote = False
        while i < n:
            ch = line[i]
            if in_block_comment:
                if line[i:i + 2] == "*/":
                    in_block_comment = False
                    i += 2
                else:
                    i += 1
                continue
            if in_triple:
                if line[i:i + 3] == in_triple:
                    in_triple = None
                    i += 3
                else:
                    i += 1
                continue
            if quote:
                if not raw_quote and ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                    raw_quote = False
                i += 1
                continue
            if line[i:i + 2] == "//" or ch == "#":
                break
            if line[i:i + 2] == "/*":
                in_block_comment = True
                i += 2
                continue
            if ch in "rR" and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] in "_$")):
                if line[i + 1:i + 4] in ('"""', "'''"):
                    in_triple = line[i + 1:i + 4]
                    i += 4
                    continue
                if i + 1 < n and line[i + 1] in ('"', "'"):
                    quote = line[i + 1]
                    raw_quote = True
                    i += 2
                    continue
            if line[i:i + 3] in ('"""', "'''"):
                in_triple = line[i:i + 3]
                i += 3
                continue
            if ch in ('"', "'"):
                quote = ch
                raw_quote = False
                i += 1
                continue
            if ch == "{":
                opens += 1
            elif ch == "}":
                closes += 1
            i += 1
        return opens, closes


    paper_depth = 0
    for idx, raw in enumerate(lines):
        if in_triple or in_block_comment:
            out.append(raw.rstrip())
            _scan_braces_outside_strings(raw)
            continue
        stripped = raw.strip()
        if not stripped:
            if out and out[-1] != "":
                out.append("")
            continue
        leading_closes = 0
        for ch in stripped:
            if ch == "}":
                leading_closes += 1
            else:
                break
        nxt_brace = False
        for j in range(idx + 1, len(lines)):
            s2 = lines[j].strip()
            if s2:
                nxt_brace = s2.startswith("{")
                break
        pkind = _classify_paper_line(
            _strip_line_code_skeleton(stripped), nxt_brace)
        if pkind == "close" and paper_depth > 0:
            paper_depth -= 1
            depth = max(0, depth - 1)
            out.append(("    " * depth) + stripped)
            _scan_braces_outside_strings(stripped)
            continue
        if pkind == "mid" and paper_depth > 0:
            line_depth = max(0, depth - 1)
            out.append(("    " * line_depth) + stripped)
            _scan_braces_outside_strings(stripped)
            continue
        line_depth = max(0, depth - leading_closes)
        out.append(("    " * line_depth) + stripped)
        opens, closes = _scan_braces_outside_strings(stripped)
        depth = max(0, depth + opens - closes)
        if pkind == "open" and opens == closes:
            paper_depth += 1
            depth += 1
    while out and out[-1] == "":
        out.pop()
    return ("\n".join(out) + "\n") if out else ""




def cmd_fmt(args):
    target = Path(args.target)
    if target.is_dir():
        files = sorted(target.rglob("*.mhd"))
    elif target.is_file():
        files = [target]
    else:
        print(f"Error: jalur tidak ditemukan: {target}", file=sys.stderr)
        return 1
    cek = getattr(args, "cek", False)
    changed = 0
    for fp in files:
        orig = fp.read_text(encoding="utf-8-sig")
        # Pastikan valid sintaks sebelum memformat
        _parse(orig, str(fp))
        formatted = format_mohede_source(orig)
        if formatted != orig:
            changed += 1
            if cek:
                print(f"Perlu diformat: {fp}")
            else:
                fp.write_text(formatted, encoding="utf-8")
                print(f"Diformat: {fp}")
    if cek:
        if changed:
            print(f"{changed} file perlu diformat (jalankan 'mohede rapikan').")
            return 1
        print(f"OK: {len(files)} file sudah rapi.")
        return 0
    print(f"Selesai memformat {changed}/{len(files)} file .mhd.")
    return 0


# Alias Bahasa Indonesia resmi: `mohede rapikan` == `mohede fmt`.
cmd_rapikan = cmd_fmt






def cmd_uji(args):
    target = Path(getattr(args, "target", ".") or ".")
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = sorted(
            p for p in target.rglob("*.mhd")
            if p.name.startswith("uji_") or p.stem.endswith("_uji")
            or p.name.startswith("test_")
        )
    else:
        print(f"Error: jalur pengujian tidak ditemukan: {target}", file=sys.stderr)
        return 1
    if not files:
        print("Tidak ditemukan file pengujian (pola: uji_*.mhd atau *_uji.mhd).")
        return 0


    total = 0
    passed = 0
    failed = 0
    t_all = time.perf_counter()
    for fp in files:
        source = _read_source(fp)
        program = _parse(source, str(fp))
        interp = Interpreter()
        env = interp.make_global_env()
        interp.execute(program, env, str(fp), source)
        test_fns = [
            (name, val) for name, val in env.vars.items()
            if (name.startswith("uji_") or name.startswith("test_"))
            and type(val).__name__ == "MohedeFunction"
        ]
        for fn_name, fn_obj in test_fns:
            total += 1
            t0 = time.perf_counter()
            interp.file_stack.append(str(fp))
            interp.source_stack.append(source)
            try:
                res = interp._call_function(fn_obj, [], program)
                if type(res).__name__ == "TaskHandle":
                    res._wait(interp, program)
                ms = (time.perf_counter() - t0) * 1000.0
                passed += 1
                print(f"  [LULUS] {fp.name}::{fn_name} ({ms:.1f} ms)")
            except MohedeError as err:
                failed += 1
                print(f"  [GAGAL] {fp.name}::{fn_name}\n    {err.format()}")
            finally:
                interp.file_stack.pop()
                interp.source_stack.pop()
    elapsed_ms = (time.perf_counter() - t_all) * 1000.0
    print("-" * 56)
    print(f"Hasil Uji Mohede: {passed}/{total} lulus, {failed} gagal ({elapsed_ms:.1f} ms)")
    return 0 if failed == 0 else 1



def _is_valid_package_name(name):
    if not isinstance(name, str) or not name or name in (".", ".."):
        return False
    if "/" in name or "\\" in name or ".." in name:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+", name))



def _toml_key_matches(line, name):
    return bool(re.match(rf"^{re.escape(name)}\s*=", line.strip()))



def _update_toml_dependency(project, name, value):
    """Tambahkan/ganti satu baris pada seksi [dependensi] mohede.toml."""
    toml_path = Path(project) / "mohede.toml"
    if not toml_path.is_file():
        toml_path.write_text(
            _mohede_toml_text(Path(project).name, "cli"),
            encoding="utf-8")
    lines = toml_path.read_text(encoding="utf-8").splitlines()
    new_line = f'{name} = "{_toml_escape(value)}"'
    in_deps = False
    replaced = False
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            if in_deps and not replaced:
                out.append(new_line)
                replaced = True
            in_deps = stripped == "[dependensi]"
            out.append(line)
            continue
        if in_deps and _toml_key_matches(stripped, name):
            out.append(new_line)
            replaced = True
            continue
        out.append(line)
    if in_deps and not replaced:
        out.append(new_line)
        replaced = True
    if not any(l.strip() == "[dependensi]" for l in out):
        out += ["", "[dependensi]", new_line]
        replaced = True
    toml_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return replaced



def _remove_toml_dependency(project, name):
    toml_path = Path(project) / "mohede.toml"
    if not toml_path.is_file():
        return False
    lines = toml_path.read_text(encoding="utf-8").splitlines()
    in_deps = False
    kept = []
    removed = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            in_deps = stripped == "[dependensi]"
            kept.append(line)
            continue
        if in_deps and _toml_key_matches(stripped, name):
            removed = True
            continue
        kept.append(line)
    if removed:
        toml_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return removed



def _package_hash(path):
    """SHA-256 konten paket (berkas tunggal atau pohon folder terurut)."""
    path = Path(path)
    digest = hashlib.sha256()
    if path.is_file():
        digest.update(path.read_bytes())
        return digest.hexdigest()
    files = []
    for fp in path.rglob("*"):
        if not fp.is_file():
            continue
        rel = fp.relative_to(path)
        if ".git" in rel.parts:
            continue
        files.append((rel.as_posix(), fp))
    for rel_posix, fp in sorted(files, key=lambda item: item[0]):
        digest.update(rel_posix.encode("utf-8"))
        digest.update(b"\0")
        digest.update(fp.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()

def _package_version_of(source):
    source = Path(source)
    toml_path = source / "mohede.toml" if source.is_dir() \
        else source.parent / "mohede.toml"
    data = _read_toml(toml_path)
    proyek = data.get("proyek", {}) if isinstance(data, dict) else {}
    return str(proyek.get("versi") or "1.0.0")

def _lock_blocks(text):
    import re as _re
    parts = _re.split(r"(?m)(?=^\[\[paket\]\][ \t]*$)", text)
    header = parts[0] if parts else ""
    blocks = [p for p in parts[1:] if p.strip()]
    return header, blocks



def _lock_block_has_name(block, name):
    target = f'nama = "{_toml_escape(name)}"'
    return any(line.strip() == target for line in block.splitlines())



def _write_lock_entry(project, name, version, source_display, rel,
                      digest):
    lock_path = Path(project) / "mohede.lock"
    header = "# Mohede lock v2.0.1 — integritas SHA-256 paket lokal\n"
    blocks = []
    if lock_path.is_file():
        _old_header, old_blocks = _lock_blocks(
            lock_path.read_text(encoding="utf-8"))
        for block in old_blocks:
            if not _lock_block_has_name(block, name):
                blocks.append(block.rstrip() + "\n")
    blocks.append(
        "[[paket]]\n"
        f'nama = "{_toml_escape(name)}"\n'
        f'versi = "{_toml_escape(version)}"\n'
        f'sumber = "{_toml_escape(source_display)}"\n'
        f'path = "{_toml_escape(rel)}"\n'
        f'sha256 = "{digest}"\n')
    lock_path.write_text(header + "\n".join(blocks), encoding="utf-8")


def _remove_lock_entry(project, name):
    lock_path = Path(project) / "mohede.lock"
    if not lock_path.is_file():
        return False
    header, blocks = _lock_blocks(
        lock_path.read_text(encoding="utf-8"))
    kept = [b for b in blocks if not _lock_block_has_name(b, name)]
    if len(kept) != len(blocks):
        lock_path.write_text(
            (header if header.strip() else
             "# Mohede lock v2.0.1 — integritas SHA-256 paket lokal\n")
            + "\n".join(b.rstrip() + "\n" for b in kept),
            encoding="utf-8")
    return len(kept) != len(blocks)



def _install_package(source_arg, project):
    """Pasang paket lokal/Git/URL ke paket_mohede/ + toml + lock.

    Mengembalikan (nama, rel_path, versi, sha256).
    """
    project = Path(project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    root = project / "paket_mohede"
    root.mkdir(parents=True, exist_ok=True)
    raw = str(source_arg)
    is_url = raw.startswith(("http://", "https://", "file://")) \
        or raw.startswith("git@") or raw.endswith(".git")
    if is_url:
        parsed = urllib.parse.urlparse(raw)
        base_name = Path(parsed.path).name or "paket"
        if base_name.endswith(".git"):
            base_name = base_name[:-4]
        stem = Path(base_name).stem or "paket"
        if not _is_valid_package_name(stem):
            raise RuntimeError(f"Nama paket tidak valid dari sumber: {raw}")
        staging = root / f".staging-{stem}-{os.getpid()}"
        staging_file = root / f".staging-{stem}-{os.getpid()}.mhd"
        try:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            if staging_file.exists():
                staging_file.unlink(missing_ok=True)
            if raw.startswith("git@") or raw.endswith(".git"):
                git = shutil.which("git")
                if not git:
                    raise RuntimeError(
                        "Git tidak ditemukan di PATH untuk memasang "
                        f"paket dari {raw}")
                proc = subprocess.run(
                    [git, "clone", "--depth", "1", raw, str(staging)],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace")
                if proc.returncode != 0:
                    raise RuntimeError(
                        f"git clone gagal: {(proc.stderr or '')[-800:]}")
                name = stem
                version = _package_version_of(staging)
                dest = root / name
                if dest.resolve() != staging.resolve():
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.move(str(staging), str(dest))
                rel = f"paket_mohede/{name}"
            else:
                # Unduh berkas .mhd tunggal (http/https/file).
                with urllib.request.urlopen(raw, timeout=30) as resp:
                    staging_file.write_bytes(resp.read())
                name = stem
                dest = root / f"{name}.mhd"
                version = "1.0.0"
                if dest.exists():
                    dest.unlink()
                shutil.move(str(staging_file), str(dest))
                rel = f"paket_mohede/{name}.mhd"
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            if staging_file.exists():
                staging_file.unlink(missing_ok=True)
        digest = _package_hash(dest)
        _update_toml_dependency(project, name, rel)
        _write_lock_entry(project, name, version, raw, rel, digest)
        return name, rel, version, digest
    source = Path(raw).resolve()
    if not source.exists():
        raise RuntimeError(f"Paket tidak ditemukan: {source}")
    version = _package_version_of(source)
    if source.is_file():
        name = source.stem
        if not _is_valid_package_name(name):
            raise RuntimeError(f"Nama paket tidak valid: {name}")
        dest = root / source.name
        if source.resolve() != dest.resolve():
            shutil.copy2(source, dest)
        rel = f"paket_mohede/{source.name}"
    else:
        name = source.name
        if not _is_valid_package_name(name):
            raise RuntimeError(f"Nama paket tidak valid: {name}")
        dest = root / name
        if source.resolve() != dest.resolve():
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(source, dest)
        rel = f"paket_mohede/{name}"
    digest = _package_hash(dest)
    _update_toml_dependency(project, name, rel)
    _write_lock_entry(project, name, version, raw, rel, digest)
    return name, rel, version, digest

def _remove_package(name, project):
    if not _is_valid_package_name(name):
        return False
    project = Path(project).resolve()
    removed = _remove_toml_dependency(project, name)
    removed = _remove_lock_entry(project, name) or removed
    for base in ("paket_mohede", "paket"):
        base_dir = (project / base).resolve()
        for candidate in (base_dir / name, base_dir / f"{name}.mhd"):
            resolved = candidate.resolve()
            if resolved.parent != base_dir:
                continue
            if resolved.is_dir():
                shutil.rmtree(resolved, ignore_errors=True)
                removed = True
            elif resolved.is_file():
                resolved.unlink(missing_ok=True)
                removed = True
    return removed

def cmd_tambah(args):
    project = Path(getattr(args, "ke", ".") or ".").resolve()
    try:
        name, rel, version, digest = _install_package(
            args.sumber, project)
    except (OSError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Paket '{name}' v{version} terpasang dari {args.sumber}")
    print(f"  -> {rel} (sha256 {digest[:12]}…, tercatat di "
          f"mohede.toml & mohede.lock)")
    print(f"  Pakai dengan: gunakan {name}")
    return 0



def cmd_lepas(args):
    project = Path(getattr(args, "ke", ".") or ".").resolve()
    removed = _remove_package(args.nama, project)
    if removed:
        print(f"Paket '{args.nama}' dilepas dari proyek.")
        return 0
    print(f"Paket '{args.nama}' tidak ditemukan di proyek.",
          file=sys.stderr)
    return 1


def _verify_packages(project):
    """Baca format lock yang ditulis CLI, juga pada Python 3.10 tanpa tomllib."""
    lock = project / "mohede.lock"
    if not lock.is_file():
        print("Tidak ada mohede.lock di proyek ini.", file=sys.stderr)
        return 1
    seen = set()
    passed = failed = 0
    try:
        header, blocks = _lock_blocks(lock.read_text(encoding="utf-8-sig"))
        if any(line.strip() and not line.lstrip().startswith("#") for line in header.splitlines()):
            raise ValueError("header tidak dikenal")
        if not blocks and not header.strip():
            raise ValueError("berkas kosong")
        for block in blocks:
            record = {}
            for line in block.splitlines()[1:]:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                key, sep, value = line.partition("=")
                key = key.strip()
                if not sep or key in record:
                    raise ValueError(f"kolom rusak atau ganda '{key}'")
                record[key] = json.loads(value)
                if not isinstance(record[key], str):
                    raise ValueError(f"kolom '{key}' harus teks")
            name = record.get("nama")
            rel = record.get("path", record.get("jalur"))
            expected = record.get("sha256", "")
            if (not _is_valid_package_name(name) or name in seen
                    or not re.fullmatch("[0-9a-f]{64}", expected)
                    or not rel or ("path" in record and "jalur" in record)):
                raise ValueError("entri paket tidak lengkap, ganda atau salah format")
            seen.add(name)
            path = project / rel
            if (Path(rel).is_absolute() or Path(rel).parent != Path("paket_mohede")
                    or name not in (path.name, path.stem) or path.resolve() != path):
                raise ValueError(f"jalur paket tidak sesuai untuk '{name}'")
            if not path.exists():
                print(f"GAGAL {name}: berkas/folder hilang ({rel})", file=sys.stderr)
                failed += 1
            elif _package_hash(path) != expected:
                print(f"GAGAL {name}: checksum SHA-256 tidak cocok", file=sys.stderr)
                failed += 1
            else:
                print(f"OK    {name} ({expected[:12]}…)")
                passed += 1
        deps = _read_toml(project / "mohede.toml").get("dependensi", {})
        for name, rel in deps.items():
            if isinstance(rel, str) and rel.startswith("paket_mohede/") and name not in seen:
                print(f"GAGAL {name}: entri hilang dari mohede.lock", file=sys.stderr)
                failed += 1
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"GAGAL memverifikasi mohede.lock: {exc}", file=sys.stderr)
        return 1
    print(f"Verifikasi selesai: {passed} valid, {failed} gagal.")
    return int(failed > 0)


def cmd_paket(args):
    action = args.aksi
    project = Path(getattr(args, "ke", ".") or ".").resolve()
    if action in ("daftar", "list"):
        data = _read_toml(project / "mohede.toml")
        deps = data.get("dependensi", {}) if isinstance(data, dict) \
            else {}
        if deps:
            print("Dependensi lokal proyek:")
            for name, value in deps.items():
                print(f"  {name} = {value}")
        else:
            print("Belum ada dependensi lokal di mohede.toml.")
        for folder_name in ("paket_mohede", "paket"):
            paket_dir = project / folder_name
            if paket_dir.is_dir():
                entries = sorted(p.name for p in paket_dir.iterdir()
                                 if not p.name.startswith(".staging"))
                if entries:
                    print(f"Isi folder {folder_name}/: "
                          + ", ".join(entries))
        lock_path = project / "mohede.lock"
        if lock_path.is_file():
            print(f"Lockfile: {lock_path.name} "
                  f"({sum(1 for l in lock_path.read_text(encoding='utf-8').splitlines() if l.startswith('sha256'))} paket terverifikasi SHA-256)")
        return 0
    if action in ("info", "show"):
        target = Path(args.target).resolve() \
            if args.target else project
        if target.is_file():
            print(f"Paket berkas: {target.name}")
            return 0
        data = _read_toml(target / "mohede.toml")
        proyek = data.get("proyek", {}) if isinstance(data, dict) else {}
        if not proyek:
            print(f"Tidak ditemukan mohede.toml di: {target}")
            return 1
        print(f"Paket: {proyek.get('nama', target.name)}")
        print(f"Versi: {proyek.get('versi', '-')}")
        print(f"Entry: {proyek.get('entry', '-')}")
        deps = data.get("dependensi", {})
        if deps:
            print("Dependensi: " + ", ".join(
                f"{k} ({v})" for k, v in deps.items()))
        return 0
    if action in ("verifikasi", "verify"):
        return _verify_packages(project)
    if action in ("cari", "search"):
        reg_arg = getattr(args, "registry", None)
        reg_path = Path(reg_arg).resolve() if reg_arg else (project / "mohede_registry.json")
        if not reg_path.is_file():
            print(f"Indeks registry tidak ditemukan: {reg_path}", file=sys.stderr)
            return 1
        try:
            data = json.loads(reg_path.read_text(encoding="utf-8-sig"))
            items = data.get("paket") if isinstance(data, dict) else data
            if not isinstance(items, list) or not all(
                isinstance(it, dict) and isinstance(it.get("nama"), str) for it in items
            ):
                raise ValueError("diperlukan daftar paket dengan kolom nama")
        except (ValueError, OSError) as exc:
            print(f"Indeks registry tidak valid: {exc}", file=sys.stderr)
            return 1
        q = (args.target or "").strip().lower()
        matched = [
            it for it in items
            if not q or q in str(it.get("nama", "")).lower() or q in str(it.get("deskripsi", "")).lower()
        ]
        if not matched:
            print(f"Tidak ada paket cocok untuk '{args.target or ''}'.")
            return 0
        for it in matched:
            print(f"  {it.get('nama', '-')} v{it.get('versi', '0.0.0')} — {it.get('deskripsi', '')}")
        return 0
    if action in ("hapus", "remove", "uninstall"):
        if not args.target:
            print("Error: nama paket wajib diberikan", file=sys.stderr)
            return 1
        name = args.target
        removed = _remove_package(name, project)
        print(f"Dependensi '{name}' dihapus dari proyek."
              if removed else f"Dependensi '{name}' tidak ditemukan.")
        return 0 if removed else 1
    # pasang / install / tambah
    if not args.target:
        print("Error: path paket lokal wajib diberikan "
              "(contoh: mohede paket pasang ../libku)",
              file=sys.stderr)
        return 1
    try:
        name, rel, version, digest = _install_package(
            args.target, project)
    except (OSError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Paket '{name}' v{version} terpasang dari {args.target}")
    print(f"  -> {rel} (sha256 {digest[:12]}…, terdaftar di "
          f"mohede.toml & mohede.lock)")
    print(f"  Pakai dengan: gunakan {name}")
    return 0


def cmd_mandiri(args):
    node = shutil.which("node")
    if not node:
        print("Kompiler mandiri memerlukan Node.js.", file=sys.stderr)
        return 1
    driver = Path(__file__).resolve().parent / "peralatan" / "mandiri.cjs"
    cmd = [node, str(driver)]
    if args.file:
        cmd.append(str(Path(args.file).resolve()))
    if args.uji:
        cmd.append("--uji")
    if args.benih:
        cmd.append("--benih")
    if args.output:
        cmd.extend(["-o", args.output])
    return subprocess.run(cmd, env=dict(os.environ, MOHEDE_PYTHON=sys.executable)).returncode


def cmd_bindgen(args):
    """Hasilkan deklarasi FFI Mohede `profil inti` dari berkas header C (.h)."""
    from mohede.bindgen import generate_c_bindings_file
    header = Path(args.header)
    if not header.is_file():
        print(f"Error: berkas header tidak ditemukan: {header}", file=sys.stderr)
        return 1
    out_path = Path(args.output) if getattr(args, "output", None) else None
    try:
        code = generate_c_bindings_file(header, out_path)
    except (OSError, ValueError) as exc:
        print(f"Gagal membuat binding C. {exc}", file=sys.stderr)
        return 1
    if out_path is not None:
        print(f"Binding FFI Mohede ditulis ke: {out_path}")
    else:
        print(code, end="")
    return 0


def cmd_rekam(args):
    """Rekam jejak eksekusi deterministik ke file .mhdtrace."""
    from mohede.tracer import Tracer
    source = _read_source(args.file)
    program = _parse(source, str(args.file))
    output = Path(args.output) if getattr(args, "output", None) \
        else Path(args.file).with_suffix(".mhdtrace")
    tracer = Tracer(args.file)
    interp = Interpreter()
    interp.tracer = tracer
    env = interp.make_global_env()
    error = None
    try:
        interp.execute(program, env, str(args.file), source)
    except MohedeError as err:
        error = err
    count = tracer.save(output)
    print(f"Trace disimpan: {output} ({count} event)")
    if error is not None:
        print(error.format(), file=sys.stderr)
        return 1
    return 0



def cmd_putar(args):
    """Putar ulang trace .mhdtrace langkah demi langkah."""
    from mohede.tracer import format_event, load_trace, state_at
    try:
        data = load_trace(args.trace)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    events = data.get("events", [])
    if getattr(args, "daftar", False):
        for event in events:
            print(format_event(event))
        return 0
    if getattr(args, "ke", None) is not None:
        state = state_at(events, args.ke)
        print(f"State pada langkah {args.ke}:")
        for name in sorted(state):
            print(f"  {name} = {state[name]}")
        return 0
    if getattr(args, "langkah", False):
        index = 0
        print(f"Memutar {data.get('program', args.trace)} "
              f"({len(events)} event). Perintah: Enter/langkah, "
              f"kembali, lihat, pergi N, keluar.")
        if events:
            print(format_event(events[0]))
        while True:
            try:
                command = input("langkah> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if command in ("keluar", "exit", "quit"):
                break
            if command in ("", "langkah", "lanjut", "next"):
                index = min(index + 1, len(events) - 1) \
                    if events else 0
                if events:
                    print(format_event(events[index]))
                continue
            if command in ("kembali", "back", "prev"):
                index = max(index - 1, 0)
                if events:
                    print(format_event(events[index]))
                continue
            if command in ("lihat", "state"):
                state = state_at(events, events[index]["seq"]) \
                    if events else {}
                for name in sorted(state):
                    print(f"  {name} = {state[name]}")
                continue
            if command.startswith("pergi"):
                parts = command.split()
                if len(parts) == 2 and parts[1].isdigit():
                    target_seq = int(parts[1])
                    for pos, event in enumerate(events):
                        if event.get("seq") == target_seq:
                            index = pos
                            print(format_event(event))
                            break
                continue
            print("Perintah tidak dikenal; gunakan Enter, kembali, "
                  "lihat, pergi N, atau keluar.")
        return 0
    print(f"Program : {data.get('program', '-')}")
    print(f"Event   : {len(events)}")
    if events:
        print(f"Pertama : {format_event(events[0])}")
        print(f"Terakhir: {format_event(events[-1])}")
    state = state_at(events, events[-1]["seq"]) if events else {}
    if state:
        print("State akhir:")
        for name in sorted(state):
            print(f"  {name} = {state[name]}")
    print("Gunakan --langkah untuk memutar langkah demi langkah, "
          "--ke N untuk state pada seq N, --daftar untuk semua event.")
    return 0



def cmd_inti(args):
    cli = Path(__file__).resolve().parent / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")
    if not cli.is_file():
        print("Target inti memerlukan CLI mandiri. Gunakan perintah mohede inti dari instalasi native.", file=sys.stderr)
        return 1
    try:
        return subprocess.run([str(cli), args.command, args.file, "-o", args.output]).returncode
    except OSError as err:
        print(f"Tidak dapat menjalankan CLI mandiri untuk target inti: {err}", file=sys.stderr)
        return 1


def cmd_lsp(args):
    """Jalankan Mohede Language Server di atas stdio (JSON-RPC)."""
    from mohede.lsp import serve_stdio
    return serve_stdio()



def build_parser():
    parser = argparse.ArgumentParser(
        prog="mohede",
        description="Mohede — jalankan program .mhd dari terminal.",
        epilog="Contoh: python mohede.py run examples/01_dasar.mhd")

    sub = parser.add_subparsers(dest="command", required=False)

    def _add_command(name, aliases=None):
        if aliases:
            return sub.add_parser(name, aliases=aliases)
        return sub.add_parser(name)

    p_mandiri = sub.add_parser("mandiri", help="kompiler Mohede ke ES2022 (Node.js)")
    p_mandiri.add_argument("file", nargs="?", help="sumber .mhd, bawaan kompiler sendiri")
    p_mandiri.add_argument("--uji", action="store_true", help="bandingkan dua generasi kompiler")
    p_mandiri.add_argument("--benih", action="store_true", help="mulai dari benih.cjs di Node.js")
    p_mandiri.add_argument("-o", "--output", help="berkas keluaran .cjs")
    p_mandiri.set_defaults(func=cmd_mandiri)

    p_run = sub.add_parser(
        "run", help="jalankan file .mhd (native bila bisa, interpreter "
                    "sebagai fallback)")
    p_run.add_argument("file", help="file .mhd yang dijalankan")
    p_run.add_argument("--dump-ast", action="store_true",
                       help="cetak pohon AST lalu berhenti (debugging)")
    p_run.add_argument("--native", action="store_true",
                       help="paksa backend native (gagal bila tidak "
                            "didukung, tanpa fallback interpreter)")
    p_run.add_argument("--interpret", "--interpreter",
                       action="store_true", dest="interpret",
                       help="jalankan via interpreter (tanpa kompilasi)")
    p_run.add_argument("--debug-cpp", action="store_true", dest="debug_cpp",
                       help="tampilkan log compiler C++ penuh saat kompilasi native gagal")
    p_run.set_defaults(func=cmd_run)


    p_build = sub.add_parser(
        "build", help="kompilasi file .mhd menjadi .exe native mandiri atau objek bare-metal (--profil inti)")

    p_build.add_argument("file", help="file .mhd yang dikompilasi")
    p_build.add_argument("-o", "--output", default=None,
                         help="path output (default: <file>.exe untuk aplikasi, .o/.a/.bin/.cpp untuk inti)")
    p_build.add_argument("--profil", choices=["aplikasi", "inti"], default="aplikasi",
                         help="profil kompilasi: 'aplikasi' (default) atau 'inti' (freestanding bare-metal)")
    p_build.add_argument("--format", choices=["objek", "pustaka", "biner", "eksekusi", "cpp", "llvm", "objek-llvm", "gim3d", "apk"],
                         default="objek",
                         help="gim3d (HTML) atau apk (Android), atau format --profil inti (bawaan objek)")
    p_build.add_argument("--aset", action="append", default=[], metavar="NAMA=JALUR",
                         help="sematkan berkas lokal untuk asetGim[NAMA], dapat diulang")
    p_build.add_argument("--target", default="x86_64-bebas",
                         help="target arsitektur untuk --profil inti (default: x86_64-bebas)")
    p_build.add_argument("--aman", action="store_true",
                         help="mode keamanan --profil inti: cek luapan & batas (-O2 -DMHD_AMAN=1, default)")
    p_build.add_argument("--cepat", action="store_true",
                         help="mode kecepatan --profil inti: nol overhead cek (-O3 -DMHD_AMAN=0)")
    p_build.add_argument("--kecil", action="store_true",
                         help="mode ukuran kecil --profil inti (-Os -DMHD_AMAN=0)")
    p_build.add_argument("--skrip-tautan", dest="skrip_tautan", default=None,
                         help="skrip linker GNU ld (.ld) untuk --format biner")
    p_build.add_argument("--dump-ir", action="store_true", dest="dump_ir",
                         help="cetak Typed Systems IR (--profil inti)")
    p_build.add_argument("--laporan-stack", action="store_true", dest="laporan_stack",
                         help="cetak estimasi ukuran bingkai stack per fungsi (--profil inti)")
    p_build.add_argument("--debug-cpp", action="store_true", dest="debug_cpp",
                         help="tampilkan log compiler C++ penuh saat kompilasi gagal")
    p_build.set_defaults(func=cmd_build)

    p_bersih = sub.add_parser(
        "bersih", aliases=["clean"],
        help="bersihkan cache build sementara (.mohede_build/)")
    p_bersih.set_defaults(func=cmd_bersih)
    p_kernel = sub.add_parser("kernel", help="buat disket virtual dengan kernel i386 melalui NASM")
    p_kernel.add_argument("file")
    p_kernel.add_argument("-o", "--output", required=True)
    p_kernel.set_defaults(func=cmd_inti)

    p_inti = sub.add_parser("inti", help="buat sektor boot BIOS x86 dengan compiler mandiri")
    p_inti.add_argument("file")
    p_inti.add_argument("-o", "--output", required=True)
    p_inti.set_defaults(func=cmd_inti)
    p_bench = sub.add_parser(
        "bench", help="benchmark kecepatan native vs interpreter vs "
                      "Python")

    p_bench.add_argument("--cepat", action="store_true",
                         help="jumlah iterasi kecil (untuk pengujian)")
    p_bench.add_argument("--lintas", action="store_true",
                         help="ukur beban LCG identik pada Mohede, Python, C++, Rust, Go dan C#")
    p_bench.add_argument("--sistem", action="store_true",
                         help="benchmark sistem OS (PTE bitfield + bump ring + FNV-1a): Mohede profil inti vs C vs C++ vs Rust")
    p_bench.set_defaults(func=cmd_bench)
    p_check = sub.add_parser(
        "check", help="periksa sintaks, tipe ketat (--ketat), atau profil sistem (--profil inti)")

    p_check.add_argument("file")
    p_check.add_argument("--ketat", "--strict", action="store_true",
                         dest="ketat",
                         help="aktifkan static type checker sebelum jalan")
    p_check.add_argument("--profil", choices=["aplikasi", "inti"], default="aplikasi",
                         help="profil pemeriksaan: 'aplikasi' (default) atau 'inti' (E001-E012)")
    p_check.add_argument("--target", default="x86_64-bebas",
                         help="target arsitektur untuk --profil inti (default: x86_64-bebas)")
    p_check.add_argument("--dump-ir", action="store_true", dest="dump_ir",
                         help="cetak Typed Systems IR (--profil inti)")
    p_check.add_argument("--laporan-stack", action="store_true", dest="laporan_stack",
                         help="cetak laporan stack (--profil inti)")
    p_check.set_defaults(func=cmd_check)
    p_dev = sub.add_parser(
        "dev", help="jalankan server web .mhd dengan hot-reload otomatis")

    p_dev.add_argument("file", help="file .mhd yang dijalankan dalam mode dev")
    p_dev.add_argument("--port", type=int, default=None,
                       help="port HTTP server (default mengikuti env PORT/8000)")
    p_dev.set_defaults(func=cmd_dev)
    p_init = sub.add_parser(
        "init", help="buat kerangka proyek Mohede baru (cli/web/api/game/ai)")

    p_init.add_argument("nama", help="nama folder proyek baru")
    p_init.add_argument("--template", "-t", choices=list(_INIT_TEMPLATES),
                        default="cli", help="pilihan template proyek")
    p_init.set_defaults(func=cmd_init)
    p_fmt = sub.add_parser(
        "fmt", aliases=["rapikan"],
        help="format otomatis file atau folder .mhd (4 spasi) "
             "(alias: rapikan)")
    p_fmt.add_argument("target", help="file .mhd atau folder proyek")
    p_fmt.add_argument("--cek", "--check", action="store_true", dest="cek",
                       help="periksa saja tanpa menimpa file (exit 1 jika belum rapi)")
    p_fmt.set_defaults(func=cmd_fmt, rapikan=True)


    p_uji = sub.add_parser(
        "uji", help="jalankan pengujian otomatis (uji_*.mhd / *_uji.mhd)")

    p_uji.add_argument("target", nargs="?", default=".",
                       help="file atau folder pengujian (default: folder saat ini)")
    p_uji.set_defaults(func=cmd_uji)
    p_paket = sub.add_parser(
        "paket", help="kelola paket lokal & registry (pasang/daftar/info/hapus/verifikasi/cari)")

    p_paket.add_argument(
        "aksi", choices=["pasang", "install", "tambah", "daftar", "list",
                         "info", "hapus", "remove", "verifikasi", "verify",
                         "cari", "search"],
        help="aksi paket yang dijalankan")
    p_paket.add_argument("target", nargs="?", default=None,
                         help="path paket lokal (pasang), nama paket, atau kata kunci cari")
    p_paket.add_argument("--ke", dest="ke", default=".",
                         help="folder proyek (default: folder saat ini)")
    p_paket.add_argument("--registry", dest="registry", default=None,
                         help="path indeks mohede_registry.json untuk aksi cari")
    p_paket.set_defaults(func=cmd_paket)
    p_bindgen = sub.add_parser(
        "bindgen", help="hasilkan binding FFI profil inti dari header C (.h)")
    p_bindgen.add_argument("header", help="path berkas header C (.h)")
    p_bindgen.add_argument("-o", "--output", default=None,
                           help="berkas keluaran .mhd (default: stdout)")
    p_bindgen.set_defaults(func=cmd_bindgen)
    p_rekam = sub.add_parser(
        "rekam", help="rekam jejak eksekusi ke file .mhdtrace")

    p_rekam.add_argument("file", help="file .mhd yang direkam")
    p_rekam.add_argument("-o", "--output", default=None,
                         help="path trace keluar (default: <file>.mhdtrace)")
    p_rekam.set_defaults(func=cmd_rekam)
    p_putar = sub.add_parser(
        "putar", help="putar ulang trace .mhdtrace langkah demi langkah")

    p_putar.add_argument("trace", help="file .mhdtrace hasil mohede rekam")
    p_putar.add_argument("--langkah", action="store_true",
                         help="mode interaktif langkah demi langkah")
    p_putar.add_argument("--ke", type=int, default=None,
                         help="tampilkan state variabel pada seq N")
    p_putar.add_argument("--daftar", action="store_true",
                         help="daftar semua event trace")
    p_putar.set_defaults(func=cmd_putar)
    p_tambah = sub.add_parser(
        "tambah", help="tambah paket lokal/Git/URL ke paket_mohede/")

    p_tambah.add_argument("sumber",
                          help="folder lokal, berkas .mhd, URL, atau repo Git")
    p_tambah.add_argument("--ke", dest="ke", default=".",
                          help="folder proyek (default: folder saat ini)")
    p_tambah.set_defaults(func=cmd_tambah)

    p_lepas = sub.add_parser(
        "lepas", help="lepas paket dari proyek (toml, lock & folder)")

    p_lepas.add_argument("nama", help="nama paket yang dilepas")
    p_lepas.add_argument("--ke", dest="ke", default=".",
                         help="folder proyek (default: folder saat ini)")
    p_lepas.set_defaults(func=cmd_lepas)

    p_lsp = sub.add_parser(
        "lsp", help="jalankan Mohede Language Server (JSON-RPC stdio)")

    p_lsp.set_defaults(func=cmd_lsp)
    p_repl = sub.add_parser("repl", help="mode interaktif (REPL)")
    p_repl.set_defaults(func=cmd_repl)
    sub.add_parser("version", help="tampilkan versi Mohede")
    return parser

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Dukungan: `python nusa.py file.mhd` == `python nusa.py run file.mhd`
    if argv and argv[0] not in _SUBCOMMANDS and not argv[0].startswith("-"):
        argv.insert(0, "run")
    args = build_parser().parse_args(argv)
    if getattr(args, "command", None) is None:
        build_parser().print_help()
        return 2
    if args.command == "version":
        print(f"Mohede {__version__}")
        return 0
    if args.command == "rapikan":
        args.command = "fmt"
    try:
        return args.func(args)
    except MohedeError as err:
        print(err.format(), file=sys.stderr)
        return 1
    except FileNotFoundError as err:
        print(f"Error: file tidak ditemukan: {err.filename or err}",
              file=sys.stderr)
        return 1
    except RecursionError:
        print("Error Runtime: rekursi terlalu dalam", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.", file=sys.stderr)
        return 130

if __name__ == "__main__":
    sys.exit(main())

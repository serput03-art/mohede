"""Benchmark lintas bahasa. Kompilasi terpisah, pengukuran proses utuh."""
from pathlib import Path
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
N = 1_000_000


def acuan():
    x = 1
    for i in range(N):
        x = (x * 31 + i) % 1000000007
    return str(x)


def _jalankan(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=240)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or "proses gagal")[-900:].strip())
    return p.stdout.strip()


def _siapkan(folder, bahasa):
    exe = folder / ("deret.exe" if os.name == "nt" else "deret")
    cli = ROOT / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")
    src = ROOT / "examples" / "14_lintas.mhd"
    if bahasa == "Python":
        return [sys.executable, "-c", f"x=1\ni=0\nwhile i<{N}:\n x=(x*31+i)%1000000007\n i+=1\nprint(x)"]
    if bahasa == "Mohede interpreter":
        return [sys.executable, ROOT / "mohede.py", "run", "--interpret", src]
    if bahasa == "Mohede VM":
        return [cli, "run", "--tanpa-python", src]
    if bahasa == "Mohede mandiri":
        cmd = [cli, "build", "--tanpa-python", src, "-o", exe]
    elif bahasa == "Mohede bertipe":
        cmd = [sys.executable, ROOT / "mohede.py", "build", src, "-o", exe]
    elif bahasa == "C++":
        if not (cc := shutil.which(os.getenv("CXX", "g++")) or shutil.which("c++")):
            return None
        (folder / "main.cpp").write_text(
            '#include <iostream>\nint main(){long long x=1,i=0;while(i<1000000){x=(x*31+i)%1000000007;++i;}std::cout<<x<<"\\n";}')
        cmd = [cc, "-O3", "-std=c++23", "main.cpp", "-o", exe]
    elif bahasa == "Rust":
        if not shutil.which("rustc"):
            return None
        (folder / "main.rs").write_text(
            'fn main(){let(mut x,mut i)=(1i64,0i64);while i<1000000{x=(x*31+i)%1000000007;i+=1;}println!("{}",x);}')
        cmd = ["rustc", "-O", "main.rs", "-o", exe]
    elif bahasa == "Go":
        if not shutil.which("go"):
            return None
        (folder / "main.go").write_text(
            'package main\nimport "fmt"\nfunc main(){var x,i int64=1,0;for i<1000000{x=(x*31+i)%1000000007;i++};fmt.Println(x)}')
        cmd = ["go", "build", "-o", exe, "main.go"]
    else:
        (folder / "Program.cs").write_text(
            'class Deret {static void Main(){long x=1,i=0;while(i<1000000){x=(x*31+i)%1000000007;i++;}System.Console.WriteLine(x);}}')
        csc = Path(os.getenv("SystemRoot", "C:/Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        if os.name == "nt" and csc.is_file():
            cmd = [csc, "/nologo", "/optimize+", "/out:deret.exe", "Program.cs"]
        elif shutil.which("dotnet"):
            major = int(_jalankan(["dotnet", "--version"], folder).split(".")[0])
            (folder / "deret.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                f'<TargetFramework>net{major}.0</TargetFramework></PropertyGroup></Project>')
            _jalankan(["dotnet", "build", "-c", "Release", "-o", "hasil"], folder)
            return ["dotnet", folder / "hasil" / "deret.dll"]
        else:
            return None
    _jalankan(cmd, folder)
    return [exe]


def ukur(cepat=False):
    jumlah = 3 if cepat else 9
    target = acuan()
    print(f"LCG {N:,} iterasi, hasil acuan {target}. Median {jumlah} proses termasuk waktu mulai.")
    print("Satu pemanasan per bahasa. Waktu kompilasi tidak dihitung.")
    gagal = False
    with tempfile.TemporaryDirectory(prefix="mohede-lintas-") as td:
        siap = {}
        for i, bahasa in enumerate(("Mohede mandiri", "Mohede bertipe", "Mohede VM", "Mohede interpreter",
                                    "Python", "C++", "Rust", "Go", "C#")):
            folder = Path(td) / str(i)
            folder.mkdir()
            try:
                cmd = _siapkan(folder, bahasa)
                if cmd is None:
                    print(f"{bahasa} dilewati, kompiler tidak tersedia")
                    continue
                if _jalankan(cmd, folder) != target:
                    raise RuntimeError("hasil pemanasan berbeda")
                siap[bahasa] = (cmd, folder, [])
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as e:
                print(f"{bahasa} gagal: {e}", file=sys.stderr)
                gagal = True
        for putaran in range(jumlah):
            urutan = list(siap)
            if not urutan:
                break
            awal = putaran % len(urutan)
            for nama in urutan[awal:] + urutan[:awal]:
                cmd, folder, waktu = siap[nama]
                try:
                    start = time.perf_counter_ns()
                    nilai = _jalankan(cmd, folder)
                    durasi = time.perf_counter_ns() - start
                    if nilai != target:
                        raise RuntimeError(f"hasil berbeda ({nilai})")
                    waktu.append(durasi / 1e6)
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
                    print(f"{nama} gagal: {e}", file=sys.stderr)
                    del siap[nama]
                    gagal = True
        for nama, (_, _, waktu) in siap.items():
            print(f"{nama:18} {statistics.median(waktu):10.3f} ms  {len(waktu)} hasil cocok")
    return int(gagal)

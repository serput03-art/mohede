"""Pengemasan deklaratif blok klien Mohede ke HTML WebGL dan APK mandiri."""
import base64
from dataclasses import dataclass
from html import escape
import json
import mimetypes
from pathlib import Path
import re
import tempfile

from .. import ast_nodes as ast
from ..errors import MohedeError
from ..lexer import Lexer
from ..parser import Parser
from ..transpiler import UnsupportedFeature
from ..transpiler_js import transpile_js_block

PUSAT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class _Klien:
    skrip: str


def _baca(jalur, akar, rantai=()):
    """Batasi deklarasi agar build tidak menjalankan efek samping program."""
    if jalur in rantai:
        raise ValueError(f"Impor berulang di {jalur}")
    if not jalur.is_relative_to(akar) or jalur.suffix.lower() not in (".mhd", ".ns"):
        raise ValueError(f"Gunakan sumber Mohede di dalam {akar}: {jalur}")
    sumber = jalur.read_text(encoding="utf-8-sig")
    token = Lexer(sumber, str(jalur)).tokenize()
    program = Parser(token, str(jalur), sumber).parse()
    nilai = {}

    def gagal(node, pesan):
        raise MohedeError(pesan, node.line, node.col, str(jalur), sumber, "Error Gim 3D")

    def ambil(expr):
        if isinstance(expr, ast.ClientBlock):
            try:
                return _Klien(transpile_js_block(expr.body, gim3d=True))
            except UnsupportedFeature as exc:
                gagal(exc.node or expr, exc.feature)
        if isinstance(expr, ast.Literal) and isinstance(expr.value, str):
            return expr.value
        if isinstance(expr, ast.ListLiteral):
            return [ambil(item) for item in expr.elements]
        if isinstance(expr, ast.Var) and expr.name in nilai:
            return nilai[expr.name]
        if isinstance(expr, ast.Dot):
            modul = ambil(expr.obj)
            if isinstance(modul, dict) and expr.name in modul:
                return modul[expr.name]
        gagal(expr, "Gunakan teks, blok klien, daftar blok atau nama yang sudah dideklarasikan")

    for stmt in program.statements:
        if isinstance(stmt, ast.ImportStmt) and stmt.alias:
            nama = stmt.alias
            isi = _baca((jalur.parent / stmt.path).resolve(), akar, (*rantai, jalur))
        elif isinstance(stmt, ast.LetDecl) and stmt.value is not None:
            nama, isi = stmt.name, ambil(stmt.value)
        else:
            gagal(stmt, "Gunakan deklarasi buat/tetap atau impor dengan alias. Letakkan logika di dalam klien")
        if nama in nilai:
            gagal(stmt, f"Nama '{nama}' dideklarasikan dua kali")
        nilai[nama] = isi
    return nilai


def _sematkan(aset):
    hasil = {}
    for item in aset:
        nama, _, lokasi = item.partition("=")
        if not lokasi or not re.fullmatch(r"[A-Za-z][a-zA-Z0-9_]*", nama) or nama in hasil:
            raise ValueError(f"--aset memerlukan nama unik dan jalur, misalnya ikon=bola.png ({item})")
        tipe = mimetypes.guess_type(lokasi)[0] or "application/octet-stream"
        data = base64.b64encode(Path(lokasi).read_bytes()).decode("ascii")
        hasil[nama] = f"data:{tipe};base64,{data}"
    return json.dumps(hasil)


def _halaman(judul, antarmuka, blok, aset):
    if not isinstance(blok, list):
        blok = [blok]
    if not blok or not all(isinstance(b, _Klien) for b in blok):
        raise ValueError("Deklarasikan 'buat permainan = klien { ... }' atau daftar blok klien")
    lisensi = (PUSAT / "LICENSE.three").read_text(encoding="utf8")
    skrip = [f"/* {lisensi} */", (PUSAT / "three.min.js").read_text(encoding="utf8"),
             (PUSAT / "mesin.js").read_text(encoding="utf8"),
             f"const asetGim = Object.freeze({_sematkan(aset)});"]
    skrip.extend(b.skrip for b in blok)
    kode = re.sub(r"</(?=script)", r"<\\/", "\n;\n".join(skrip), flags=re.I)
    return f"""<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>{escape(judul)}</title>
<style>body{{margin:0;background:#081322;color:white;overflow:hidden}}
#panggung{{display:block;width:100vw;height:100vh;touch-action:none}}
#gagal{{position:fixed;inset:15%;padding:2em;background:#162438;font:16px/1.6 system-ui;z-index:999}}</style>
</head><body><canvas id="panggung"></canvas>{antarmuka}
<div id="gagal" role="alert" hidden></div>
<script>window.addEventListener("error",function(e){{
 const pesan=document.getElementById("gagal");
 pesan.hidden=false;
 pesan.textContent="Gim 3D tidak dapat berjalan. "+e.message+" (baris "+e.lineno+"). Periksa dukungan WebGL 2 di peramban atau WebView.";
}});</script>
<script>{kode}</script></body></html>
"""


def bangun(sumber, format_gim, keluaran=None, aset=()):
    sumber = sumber.resolve()
    nilai = _baca(sumber, sumber.parent)
    judul = nilai.get("judul", sumber.stem)
    identitas = nilai.get("identitas", "id.mohede.permainan")
    antarmuka = nilai.get("antarmuka", "")
    if not all(isinstance(v, str) for v in (judul, identitas, antarmuka)):
        raise ValueError("judul, identitas dan antarmuka harus berupa teks")
    akhiran = ".apk" if format_gim == "apk" else ".html"
    hasil = Path(keluaran) if keluaran else sumber.with_suffix(akhiran)
    if hasil.suffix.lower() != akhiran or hasil.is_symlink():
        raise ValueError(f"Keluaran harus berupa berkas {akhiran}")
    html = _halaman(judul, antarmuka, nilai.get("permainan"), aset)
    hasil.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=hasil.parent) as tmp:
        paket = Path(tmp) / ("gim" + akhiran)
        if format_gim == "apk":
            from .android import kemas_apk
            kemas_apk(html, paket, judul, identitas)
        else:
            paket.write_text(html, encoding="utf8", newline="\n")
        paket.replace(hasil)
    return hasil

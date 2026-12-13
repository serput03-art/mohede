"""Mohede Language Server — JSON-RPC/stdio ringan (LSP), stdlib saja.

Menjalankan: ``python mohede.py lsp``
Metode: initialize, didOpen/didChange/didSave/didClose,
publishDiagnostics (sintaks parser asli + variabel belum
dideklarasikan via analisis AST), completion (termasuk anggota
setelah titik), hover (termasuk kontrak syarat/jamin), definition
(termasuk lintas file `impor`/`gunakan`), rename (F2),
signatureHelp, dan codeAction perbaikan cepat.
"""

import dataclasses
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import ast_nodes as ast
from .errors import MohedeError
from .lexer import KEYWORDS as LEXER_KEYWORDS, Lexer
from .module_resolver import resolve_import_path
from .parser import Parser
from .typechecker import check_program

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

try:
    from . import __version__
except Exception:  # pragma: no cover
    __version__ = "2.0.1"


def _uri_to_path(uri):
    parsed = urlparse(uri or "")
    path = unquote(parsed.path or "")
    if len(path) > 2 and path[0] == "/" and path[2] == ":":
        path = path[1:]
    return Path(path)


def _path_to_uri(path):
    return Path(path).resolve().as_uri()


def _module_member_names():
    members = {}
    try:
        from .stdlib_ai import akal_members
        from .stdlib_data import berkas_members, db_members
        from .lumbung import lumbung_members
        from .stdlib_extra import (http_client_members, json_members,
                                   kripto_members, regex_members,
                                   waktu_members)
        from .stdlib_game import game_members
        from .stdlib_server import server_members
        from .stdlib_web import web_members
        from .stdlib_window import jendela_members
        members.update({
            "Akal": list(akal_members()),
            "AI": list(akal_members()),
            "Inti": ["tombol", "bersihkan", "henti", "perintah"],
            "Dunia3D": ["tampilkan", "simulasikan"],
            "Lumbung": list(lumbung_members()),
            "Berkas": list(berkas_members()),
            "File": list(berkas_members()),
            "BasisData": ["buka", "open", "buat", "connect"],
            "DB": ["buka", "open", "buat", "connect"],
            "Database": ["buka", "open", "buat", "connect"],
            "KlienHTTP": list(http_client_members()),
            "Ambil": list(http_client_members()),
            "Fetch": list(http_client_members()),
            "Waktu": list(waktu_members()),
            "Time": list(waktu_members()),
            "Kripto": list(kripto_members()),
            "Crypto": list(kripto_members()),
            "Regex": list(regex_members()),
            "Pola": list(regex_members()),
            "JSON": list(json_members()),
            "Layanan": list(server_members()),
            "Server": list(server_members()),
            "Http": list(server_members()),
            "Tampilan": list(web_members()),
            "Web": list(web_members()),
            "UI": list(web_members()),
            "Permainan": list(game_members()),
            "Game": list(game_members()),
            "Kanvas": list(game_members()),
            "Jendela": list(jendela_members()),
            "Window": list(jendela_members()),
        })
    except Exception:
        pass
    members.setdefault("Layanan", ["buat", "create", "baru"])
    members.setdefault("Server", ["buat", "create", "baru"])
    return members


MODULE_MEMBERS = _module_member_names()

INSTANCE_MEMBERS = {
    "app": ["dapatkan", "tambah", "ubah", "hapus", "perbarui", "get",
            "post", "put", "delete", "patch", "route", "statis",
            "static", "jalankan", "mulai", "listen", "serve",
            "jalankanDiThread", "mulaiDiThread", "tangani", "handle",
            "berhenti", "stop"],
    "server": ["dapatkan", "tambah", "ubah", "hapus", "perbarui",
               "get", "post", "put", "delete", "jalankan", "tangani"],
    "db": ["query", "satu", "eksekusi", "jalankan", "execute",
           "commit", "mulaiTransaksi", "rollback", "tutup", "path"],
    "g": ["saatUpdate", "onUpdate", "saatGambar", "onDraw",
          "gambarKotak", "gambarLingkaran", "gambarTeks",
          "gambarGaris", "gambarSprite", "bersihkan", "tombolDitekan",
          "cekTabrakan", "tambahSkor", "ambilSkor", "jalankan",
          "langkah", "tutup"],
    "game": ["saatUpdate", "onUpdate", "gambarKotak",
             "gambarLingkaran", "gambarTeks", "tombolDitekan",
             "cekTabrakan", "jalankan"],
    "jendela": ["label", "tombol", "masukan", "area", "tampilkan",
                "tutup", "aturJudul", "daftarWidget", "picuTombol"],
    "window": ["label", "tombol", "masukan", "area", "tampilkan",
               "tutup"],
    "req": ["method", "path", "params", "query", "headers", "body",
            "json", "param"],
    "res": ["status", "json", "html", "teks", "text", "kirim", "send",
            "header", "redirect"],
    "ch": ["kirim", "send", "terima", "recv", "cobaKirim",
           "cobaTerima", "tutup", "panjang"],
    "saluran": ["kirim", "send", "terima", "recv"],
}

GENERIC_MEMBERS = [
    "push", "pop", "len", "length", "panjang", "contains",
    "includes", "index", "join", "peta", "map", "saring", "filter",
    "lipat", "reduce", "urut", "sort", "balik", "reverse", "irisan",
    "slice", "jumlah", "sum", "upper", "lower", "trim", "split",
    "replace", "ganti", "potong", "startswith", "endswith", "keys",
    "values", "get",
]

KEYWORDS = [
    "buat", "tetap", "tugas", "jika", "selain", "selainnya", "selama",
    "untuk", "ulangi", "kali", "setiap", "dari", "coba", "tangkap",
    "kembalikan", "berhenti", "lanjut", "benar", "salah", "kosong",
    "dan", "atau", "bukan", "komponen", "modul", "impor", "sebagai",
    "gunakan", "paket", "jalankan", "latar", "izin", "syarat",
    "jamin", "reaktif", "kekal", "kompilasi", "asinkron", "tunggu",
    "cocokkan", "pola", "lainnya",
    "kelas", "warisi", "tampilan", "klien",
    "maka", "selesai", "hitung", "sampai", "langkah", "simpan",
    "ubah", "ganti", "jadi", "tulis", "ucapkan", "bilang", "tanya", "rentang",
]

BUILTIN_SIGS = {
    "cetak": "cetak(...nilai)",
    "tulis": "tulis(...nilai)",
    "ucapkan": "ucapkan(...nilai)",
    "bilang": "bilang(...nilai)",
    "print": "print(...nilai)",
    "panjang": "panjang(koleksi)",
    "len": "len(koleksi)",
    "teks": "teks(nilai)",
    "str": "str(nilai)",
    "tipe": "tipe(nilai)",
    "type": "type(nilai)",
    "int": "int(nilai)",
    "float": "float(nilai)",
    "bool": "bool(nilai)",
    "range": "range(awal, akhir?, langkah?)",
    "rentang": "rentang(awal, akhir?, langkah?)",
    "saluran": "saluran(kapasitas?)",
    "tanyaAI": "tanyaAI(prompt, opsi?)",
    "memoriMB": "memoriMB()",
    "cekTabrakan": "cekTabrakan(a, b)",
    "paralelPeta": "paralelPeta(daftar, tugas)",
    "intiCPU": "intiCPU()",
    "adalah": "adalah(objek, kelas)",
    "input": "input(prompt?)",
    "masukan": "masukan(prompt?)",
    "tanya": "tanya(prompt?)",
    "abs": "abs(angka)",
    "min": "min(...nilai)",
    "max": "max(...nilai)",
    "sqrt": "sqrt(angka)",
    "akar": "akar(angka)",
    "assert": "assert(kondisi, pesan?)",
}


def _walk(node, visit):
    if isinstance(node, ast.Node):
        visit(node)
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        for f in dataclasses.fields(node):
            if f.name in ("line", "col"):
                continue
            _walk(getattr(node, f.name), visit)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _walk(item, visit)
    elif isinstance(node, dict):
        for item in node.values():
            _walk(item, visit)


def _expr_text(node):
    if node is None:
        return ""
    if isinstance(node, ast.Literal):
        value = node.value
        if isinstance(value, str):
            return json.dumps(value, ensure_ascii=False)
        if value is True:
            return "benar"
        if value is False:
            return "salah"
        if value is None:
            return "kosong"
        return str(value)
    if isinstance(node, ast.Var):
        return node.name
    if isinstance(node, ast.Binary):
        return f"{_expr_text(node.left)} {node.op} {_expr_text(node.right)}"
    if isinstance(node, ast.Unary):
        return f"{node.op}{_expr_text(node.operand)}"
    if isinstance(node, ast.Call):
        callee = _expr_text(node.callee)
        args = ", ".join(_expr_text(a) for a in node.args)
        return f"{callee}({args})"
    if isinstance(node, ast.Dot):
        return f"{_expr_text(node.obj)}.{node.name}"
    if isinstance(node, ast.Index):
        return f"{_expr_text(node.obj)}[{_expr_text(node.index)}]"
    return "..."


def _builtin_names():
    cached = globals().get("_BUILTIN_NAMES_CACHE")
    if cached is None:
        try:
            from .interpreter import Interpreter
            cached = set(Interpreter().make_global_env().vars.keys())
        except Exception:
            cached = set(BUILTIN_SIGS) | set(MODULE_MEMBERS)
        globals()["_BUILTIN_NAMES_CACHE"] = cached
    return cached


def _declared_and_usages(program):
    declared = {}
    usages = []

    def walk(node, in_client=False):
        if isinstance(node, ast.Node):
            if isinstance(node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                                 ast.ViewDecl, ast.ComponentDecl,
                                 ast.ModuleDecl)):
                declared.setdefault(node.name, node)
            if isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)):
                declared.setdefault(node.var_name, node)
            if isinstance(node, ast.TryStmt) and node.catch_var:
                declared.setdefault(node.catch_var, node)
            if isinstance(node, ast.ImportStmt):
                alias = node.alias or Path(node.path).stem
                declared.setdefault(alias, node)
            if isinstance(node, (ast.FnDecl, ast.Lambda, ast.ViewDecl)):
                for pname, _default in getattr(node, "params", []):
                    declared.setdefault(pname, node)
            if isinstance(node, ast.MatchPattern) and node.kind == "bind":
                declared.setdefault(node.value, node)
            if isinstance(node, ast.Var):
                if not (in_client and node.name in _CLIENT_RUNTIME_NAMES):
                    usages.append(node)
        next_client = in_client or isinstance(node, ast.ClientBlock)
        if dataclasses.is_dataclass(node) and not isinstance(node, type):
            for f in dataclasses.fields(node):
                if f.name in ("line", "col"):
                    continue
                walk(getattr(node, f.name), next_client)
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item, next_client)
        elif isinstance(node, dict):
            for item in node.values():
                walk(item, next_client)

    walk(program, False)
    return declared, usages


class _ExitServer(Exception):
    def __init__(self, code):
        self.code = code


class LspServer:
    def __init__(self, instream=None, outstream=None):
        self.instream = instream or sys.stdin.buffer
        self.outstream = outstream or sys.stdout.buffer
        self.documents = {}
        self.shutdown = False

    # -- transport -----------------------------------------------------
    def _send(self, payload):
        body = json.dumps(payload, ensure_ascii=False) \
            .encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self.outstream.write(header + body)
        self.outstream.flush()

    def _read_message(self):
        content_length = None
        while True:
            line = self.instream.readline()
            if not line:
                return None
            text = line.decode("ascii", errors="replace").strip()
            if text == "":
                if content_length is not None:
                    break
                continue
            if ":" in text:
                key, value = text.split(":", 1)
                if key.strip().lower() == "content-length":
                    try:
                        content_length = int(value.strip())
                    except ValueError:
                        content_length = None
        if content_length is None:
            return None
        body = b""
        while len(body) < content_length:
            chunk = self.instream.read(content_length - len(body))
            if not chunk:
                return None
            body += chunk
        try:
            return json.loads(body.decode("utf-8"))
        except Exception:
            return None

    def serve(self):
        while True:
            message = self._read_message()
            if message is None:
                return 0 if self.shutdown else 1
            try:
                self._handle(message)
            except _ExitServer as exc:
                return exc.code
            except Exception as exc:  # jangan putus karena satu request
                print(f"LSP error: {exc}", file=sys.stderr)

    def _handle(self, message):
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}
        if method == "exit":
            raise _ExitServer(0 if self.shutdown else 1)
        try:
            result = self._dispatch(method, params)
        except Exception as exc:
            if msg_id is not None:
                self._send({"jsonrpc": "2.0", "id": msg_id,
                            "error": {"code": -32603,
                                      "message": str(exc)}})
            return
        if msg_id is not None:
            self._send({"jsonrpc": "2.0", "id": msg_id,
                        "result": result})

    # -- dispatch --------------------------------------------------------
    def _dispatch(self, method, params):
        if method == "initialize":
            return {
                "capabilities": {
                    "textDocumentSync": 1,
                    "completionProvider": {
                        "triggerCharacters": [".", ":", " "]},
                    "hoverProvider": True,
                    "definitionProvider": True,
                    "renameProvider": True,
                    "signatureHelpProvider": {
                        "triggerCharacters": ["(", ","]},
                    "codeActionProvider": True,
                },
                "serverInfo": {"name": "Mohede Language Server",
                               "version": __version__},
            }
        if method == "initialized":
            return None
        if method == "shutdown":
            self.shutdown = True
            return None
        if method == "textDocument/didOpen":
            doc = params.get("textDocument", {})
            self.documents[doc.get("uri", "")] = doc.get("text", "")
            self._publish_diagnostics(doc.get("uri", ""))
            return None
        if method == "textDocument/didChange":
            uri = params.get("textDocument", {}).get("uri", "")
            changes = params.get("contentChanges") or []
            if changes:
                self.documents[uri] = changes[-1].get("text", "")
            self._publish_diagnostics(uri)
            return None
        if method == "textDocument/didSave":
            uri = params.get("textDocument", {}).get("uri", "")
            if params.get("text") is not None:
                self.documents[uri] = params["text"]
            self._publish_diagnostics(uri)
            return None
        if method == "textDocument/didClose":
            uri = params.get("textDocument", {}).get("uri", "")
            self.documents.pop(uri, None)
            self._send({
                "jsonrpc": "2.0",
                "method": "textDocument/publishDiagnostics",
                "params": {"uri": uri, "diagnostics": []}})
            return None
        if method == "textDocument/completion":
            return self._completion(params)
        if method == "textDocument/hover":
            return self._hover(params)
        if method == "textDocument/definition":
            return self._definition(params)
        if method == "textDocument/prepareRename":
            return self._prepare_rename(params)
        if method == "textDocument/rename":
            return self._rename(params)
        if method == "textDocument/signatureHelp":
            return self._signature_help(params)
        if method == "textDocument/codeAction":
            return self._code_actions(params)
        return None

    # -- util dokumen ----------------------------------------------------
    def _text(self, uri):
        return self.documents.get(uri, "")

    def _position_word(self, text, position):
        lines = text.splitlines()
        line_no = position.get("line", 0)
        char = position.get("character", 0)
        line = lines[line_no] if 0 <= line_no < len(lines) else ""
        matches = list(re.finditer(r"[A-Za-z_][\w$]*", line))
        for m in matches:
            if m.start() <= char <= m.end():
                return m.group(0), m.start(), m.end(), line_no, line
        return None, 0, 0, line_no, line

    def _parse(self, text):
        tokens = Lexer(text, "<lsp>").tokenize()
        return Parser(tokens, "<lsp>", text).parse()

    def _diagnostics(self, text, uri=""):
        try:
            program = self._parse(text)
        except MohedeError as err:
            line = max(err.line - 1, 0)
            col = max(err.col - 1, 0)
            return [{
                "range": {"start": {"line": line, "character": col},
                          "end": {"line": line,
                                  "character": col + 1}},
                "severity": 1, "source": "Mohede LSP",
                "message": err.message,
            }]
        except Exception:
            return []
        declared, usages = _declared_and_usages(program)
        allowed = set(declared) | _builtin_names() | {
            "ini", "induk", "hasil"}
        out = []
        seen_keys = set()
        for usage in usages:
            if usage.name in allowed:
                continue
            line = max(getattr(usage, "line", 1) - 1, 0)
            col = max(getattr(usage, "col", 1) - 1, 0)
            key = ("undef", usage.name)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            out.append({
                "range": {
                    "start": {"line": line, "character": col},
                    "end": {"line": line,
                            "character": col + len(usage.name)}},
                "severity": 1, "source": "Mohede LSP",
                "message": f"Variabel '{usage.name}' belum dideklarasikan",
            })
        try:
            src_path = _uri_to_path(uri) if uri else None
            if src_path is not None and not str(src_path).strip():
                src_path = None
            tc_diags = check_program(
                program, filename=str(src_path or "<lsp>"), source=text,
                strict=False, source_path=src_path)
            for d in tc_diags:
                line = max(d.line - 1, 0)
                col = max(d.col - 1, 0)
                if "belum dideklarasikan" in d.message:
                    m_var = re.search(r"'([^']+)'", d.message)
                    if m_var and ("undef", m_var.group(1)) in seen_keys:
                        continue
                key = ("tc", line, col, d.message)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                out.append({
                    "range": {
                        "start": {"line": line, "character": col},
                        "end": {"line": line,
                                "character": col + max(d.length, 1)}},
                    "severity": d.severity, "source": "Mohede LSP",
                    "message": d.message,
                })
        except Exception:
            pass
        return out

    def _publish_diagnostics(self, uri):
        if uri not in self.documents:
            return
        self._send({
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri,
                       "diagnostics": self._diagnostics(
                           self.documents[uri], uri=uri)}})

    # -- completion --------------------------------------------------------
    def _completion(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        lines = text.splitlines()
        line_no = position.get("line", 0)
        line = lines[line_no] if 0 <= line_no < len(lines) else ""
        prefix = line[:position.get("character", 0)]
        items = []
        member_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$", prefix)
        if member_match:
            receiver = member_match.group(1)
            names = MODULE_MEMBERS.get(receiver)
            if names is None:
                resolved = self._resolve_import_alias(uri, receiver)
                if resolved is not None:
                    names = self._top_level_names(resolved)
            if names is None:
                names = INSTANCE_MEMBERS.get(receiver) \
                    or GENERIC_MEMBERS
            for name in names:
                items.append({
                    "label": name, "kind": 2,
                    "detail": f"Anggota {receiver}"})
            return items
        for kw in KEYWORDS:
            items.append({"label": kw, "kind": 14,
                          "detail": "Kata kunci Mohede"})
        for name in sorted(_builtin_names()):
            if name in MODULE_MEMBERS:
                items.append({"label": name, "kind": 9,
                              "detail": "Modul bawaan"})
            else:
                items.append({"label": name, "kind": 3,
                              "detail": BUILTIN_SIGS.get(
                                  name, "Fungsi bawaan")})
        try:
            declared, _usages = _declared_and_usages(self._parse(text))
            for name in sorted(declared):
                items.append({"label": name, "kind": 6,
                              "detail": "Simbol lokal"})
        except Exception:
            pass
        return items

    # -- hover -------------------------------------------------------------
    def _hover(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        word, start, _end, line_no, line = self._position_word(
            text, position)
        if not word:
            return None
        receiver = None
        dot_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$",
                              line[:start])
        if dot_match:
            receiver = dot_match.group(1)
        value = None
        if receiver:
            if receiver in MODULE_MEMBERS and word in MODULE_MEMBERS[receiver]:
                value = (f"```mohede\n{receiver}.{word}\n```\n\n"
                         f"Anggota modul **{receiver}**.")
            elif word in (INSTANCE_MEMBERS.get(receiver) or ()) \
                    or word in GENERIC_MEMBERS:
                value = (f"```mohede\n{receiver}.{word}\n```\n\n"
                         f"Anggota `{receiver}`.")
            else:
                return None
        elif word in BUILTIN_SIGS:
            value = (f"```mohede\n{BUILTIN_SIGS[word]}\n```\n\n"
                     f"Fungsi bawaan Mohede.")
        elif word in MODULE_MEMBERS:
            value = (f"**{word}** — modul bawaan Mohede "
                     f"({len(MODULE_MEMBERS[word])} anggota).")
        else:
            try:
                program = self._parse(text)
            except Exception:
                program = None
            if program is not None:
                decls = []

                def collect(node):
                    if isinstance(node, (ast.FnDecl, ast.Lambda)) \
                            and getattr(node, "name", None) == word:
                        decls.append(node)
                    if isinstance(node, ast.LetDecl) \
                            and node.name == word:
                        decls.append(node)
                _walk(program, collect)
                if decls:
                    node = decls[0]
                    if isinstance(node, ast.LetDecl):
                        tipe = node.type_name or "otomatis"
                        value = (f"**{word}** — variabel "
                                 f"(tipe: {tipe}, baris {node.line})")
                    else:
                        params_text = ", ".join(
                            p for p, _d in node.params)
                        prefix = "asinkron " \
                            if getattr(node, "is_async", False) else ""
                        value = (f"```mohede\n"
                                 f"{prefix}tugas {word}({params_text})\n```")
                        notes = []
                        if getattr(node, "syarat", None) is not None:
                            notes.append(
                                "**Syarat (pra-kondisi):** `"
                                + _expr_text(node.syarat) + "`")
                        if getattr(node, "jamin", None) is not None:
                            notes.append(
                                "**Jamin (pasca-kondisi, `hasil`):** `"
                                + _expr_text(node.jamin) + "`")
                        if getattr(node, "izin", None):
                            notes.append(
                                "**Izin:** `" + ", ".join(node.izin)
                                + "`")
                        if notes:
                            value += "\n\n**Kontrak:**\n" \
                                + "\n".join(notes)
        if value is None:
            return None
        return {"contents": {"kind": "markdown", "value": value}}

    # -- definition / rename -------------------------------------------------
    def _decl_location(self, path, node, text_override=None,
                       uri_override=None):
        if text_override is not None:
            lines = text_override.splitlines()
        else:
            try:
                lines = Path(path).read_text(
                    encoding="utf-8").splitlines()
            except Exception:
                lines = []
        line_no = max(getattr(node, "line", 1) - 1, 0)
        name = (getattr(node, "name", None)
                or getattr(node, "var_name", None)
                or getattr(node, "catch_var", None)
                or (node.value if isinstance(node, ast.MatchPattern)
                    and node.kind == "bind" else ""))
        start_col = max(getattr(node, "col", 1) - 1, 0)
        if 0 <= line_no < len(lines) and name:
            m = re.search(rf"\b{re.escape(name)}\b",
                          lines[line_no][start_col:])
            if m:
                start_col += m.start()
            else:
                m2 = re.search(rf"\b{re.escape(name)}\b", lines[line_no])
                if m2:
                    start_col = m2.start()
        return {
            "uri": uri_override or _path_to_uri(path),
            "range": {
                "start": {"line": line_no, "character": start_col},
                "end": {"line": line_no,
                        "character": start_col + len(name or "")}}}

    def _find_decl_in_program(self, program, word):
        found = []

        def collect(node):
            if getattr(node, "name", None) == word and isinstance(
                    node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                           ast.ViewDecl, ast.ComponentDecl,
                           ast.ModuleDecl)):
                found.append(node)
            if isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)) \
                    and node.var_name == word:
                found.append(node)
            if isinstance(node, ast.TryStmt) \
                    and node.catch_var == word:
                found.append(node)
            if isinstance(node, ast.MatchPattern) \
                    and node.kind == "bind" and node.value == word:
                found.append(node)
        _walk(program, collect)
        return found[0] if found else None

    def _package_entry_file(self, folder, stem):
        toml_path = folder / "mohede.toml"
        if toml_path.is_file():
            try:
                import tomllib
                data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
                entry = (data.get("proyek") or {}).get("entry")
                if entry and (folder / entry).is_file():
                    return folder / entry
            except Exception:
                pass
        for entry in ("utama.mhd", "index.mhd", f"{stem}.mhd"):
            if (folder / entry).is_file():
                return folder / entry
        return None

    def _resolve_import_alias(self, uri, alias):
        text = self._text(uri)
        try:
            program = self._parse(text)
        except Exception:
            return None
        doc_path = _uri_to_path(uri)
        imports = []

        def collect(node):
            if isinstance(node, ast.ImportStmt):
                imports.append(node)
        _walk(program, collect)
        for stmt in imports:
            stmt_alias = stmt.alias or Path(stmt.path).stem
            if stmt_alias != alias:
                continue
            resolved, _cands = resolve_import_path(
                stmt.path, doc_path.parent)
            if resolved is not None:
                return resolved
        return None

    def _find_param_range(self, lines, node, word):
        start_line = max(getattr(node, "line", 1) - 1, 0)
        pat = re.compile(rf"\b{re.escape(word)}\b")
        in_parens = False
        for li in range(start_line, min(len(lines), start_line + 12)):
            seg = lines[li]
            search_from = 0
            if not in_parens:
                open_p = seg.find("(")
                if open_p < 0:
                    continue
                in_parens = True
                search_from = open_p + 1
            close_p = seg.find(")", search_from)
            chunk = seg[search_from:close_p] if close_p >= 0 \
                else seg[search_from:]
            m = pat.search(chunk)
            if m:
                col = search_from + m.start()
                return {
                    "start": {"line": li, "character": col},
                    "end": {"line": li, "character": col + len(word)}}
            if close_p >= 0:
                break
        return None

    def _definition(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        word, start, _end, line_no, line = self._position_word(
            text, position)
        if not word:
            return None
        dot_match = re.search(r"([A-Za-z_][\w$]*)\.\s*$",
                              line[:start])
        if dot_match:
            resolved = self._resolve_import_alias(
                uri, dot_match.group(1))
            if resolved is not None:
                try:
                    target_program = self._parse(
                        resolved.read_text(encoding="utf-8-sig"))
                    node = self._find_decl_in_program(
                        target_program, word)
                    if node is not None:
                        return self._decl_location(resolved, node)
                except Exception:
                    pass
            return None
        try:
            program = self._parse(text)
        except Exception:
            return None
        node = self._find_decl_in_program(program, word)
        if node is not None:
            return self._decl_location(
                _uri_to_path(uri), node,
                text_override=text, uri_override=uri)
        # Parameter fungsi
        params_found = []

        def collect_params(candidate):
            if isinstance(candidate, (ast.FnDecl, ast.Lambda, ast.ViewDecl)) \
                    and word in [p for p, _d in candidate.params]:
                params_found.append(candidate)
        _walk(program, collect_params)
        if params_found:
            lines = text.splitlines()
            for cand in params_found:
                rng = self._find_param_range(lines, cand, word)
                if rng is not None:
                    return {"uri": uri, "range": rng}
        return None

    def _word_range(self, uri, position):
        text = self._text(uri)
        word, start, end, line_no, _line = self._position_word(
            text, position)
        if not word:
            return None, None
        return word, {
            "start": {"line": line_no, "character": start},
            "end": {"line": line_no, "character": end}}

    def _prepare_rename(self, params):
        word, rng = self._word_range(
            params.get("textDocument", {}).get("uri", ""),
            params.get("position", {}))
        if not word or word in LEXER_KEYWORDS:
            return None
        return {"range": rng, "placeholder": word}

    def _rename(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        new_name = params.get("newName", "")
        word, _rng = self._word_range(uri, position)
        if not word or word in LEXER_KEYWORDS \
                or not re.fullmatch(r"[A-Za-z_][\w$]*", new_name or "") \
                or new_name in LEXER_KEYWORDS:
            return {"changes": {}}
        text = self._text(uri)
        lines = text.splitlines()
        edits = []
        seen_ranges = set()

        def add_range(rng):
            key = (rng["start"]["line"], rng["start"]["character"],
                   rng["end"]["line"], rng["end"]["character"])
            if key not in seen_ranges:
                seen_ranges.add(key)
                edits.append({"range": rng, "newText": new_name})

        try:
            program = self._parse(text)
        except Exception:
            program = None
        if program is not None:
            def collect(node):
                if isinstance(node, ast.Var) and node.name == word:
                    line = max(node.line - 1, 0)
                    col = max(node.col - 1, 0)
                    add_range({
                        "start": {"line": line, "character": col},
                        "end": {"line": line, "character": col + len(word)}})
                elif getattr(node, "name", None) == word and isinstance(
                        node, (ast.LetDecl, ast.FnDecl, ast.ClassDecl,
                               ast.ViewDecl, ast.ComponentDecl,
                               ast.ModuleDecl)):
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, (ast.ForInStmt, ast.ForRangeStmt)) \
                        and node.var_name == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, ast.TryStmt) and node.catch_var == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, ast.MatchPattern) \
                        and node.kind == "bind" and node.value == word:
                    loc = self._decl_location(
                        _uri_to_path(uri), node,
                        text_override=text, uri_override=uri)
                    add_range(loc["range"])
                elif isinstance(node, (ast.FnDecl, ast.Lambda, ast.ViewDecl)) \
                        and word in [p for p, _d in node.params]:
                    pr = self._find_param_range(lines, node, word)
                    if pr is not None:
                        add_range(pr)
            _walk(program, collect)
            decl = self._definition({
                "textDocument": {"uri": uri}, "position": position})
            if decl and decl.get("uri") == uri and decl.get("range"):
                add_range(decl["range"])
        return {"changes": {uri: edits}}

    # -- signature help ------------------------------------------------------
    def _signature_help(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        text = self._text(uri)
        lines_keep = text.splitlines(keepends=True)
        lines = text.splitlines()
        line_no = position.get("line", 0)
        if line_no < 0 or line_no >= len(lines):
            return None
        char_no = position.get("character", 0)
        prefix = "".join(lines_keep[:line_no]) + lines[line_no][:char_no]
        # Pindai mundur untuk menemukan '(' tak tertutup terdalam (tahan nested call)
        depth = 0
        commas = 0
        open_idx = -1
        quote = None
        i = len(prefix) - 1
        while i >= 0:
            ch = prefix[i]
            if quote is not None:
                if ch == quote and (i == 0 or prefix[i - 1] != "\\"):
                    quote = None
                i -= 1
                continue
            if ch in ('"', "'"):
                quote = ch
            elif ch in ")]}":
                depth += 1
            elif ch in "([{":
                if depth == 0 and ch == "(":
                    open_idx = i
                    break
                if depth > 0:
                    depth -= 1
            elif ch == "," and depth == 0:
                commas += 1
            i -= 1
        if open_idx < 0:
            return None
        name_match = re.search(r"([A-Za-z_][\w$]*)\s*$",
                               prefix[:open_idx])
        if not name_match:
            return None
        name = name_match.group(1)
        sig = BUILTIN_SIGS.get(name)
        doc_text = f"Fungsi bawaan `{name}`."
        if sig is None:
            try:
                program = self._parse(text)
            except Exception:
                program = None
            if program is not None:
                found_fn = []

                def find_fn(node):
                    if isinstance(node, (ast.FnDecl, ast.ViewDecl)) \
                            and node.name == name:
                        found_fn.append(node)
                _walk(program, find_fn)
                if found_fn:
                    fn = found_fn[0]
                    pnames = ", ".join(p for p, _d in fn.params)
                    sig = f"{name}({pnames})"
                    doc_text = f"Fungsi `{name}` (baris {fn.line})."
        if sig is None:
            return None
        inner = sig[sig.find("(") + 1:sig.rfind(")")] \
            if "(" in sig else ""
        param_names = [p.strip() for p in inner.split(",") if p.strip()]
        return {
            "signatures": [{
                "label": sig,
                "documentation": {"kind": "markdown",
                                  "value": doc_text},
                "parameters": [{"label": p} for p in param_names],
            }],
            "activeSignature": 0,
            "activeParameter": commas,
        }

    # -- code actions ----------------------------------------------------------
    def _code_actions(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        context = params.get("context", {})
        actions = []
        text = self._text(uri)
        lines = text.splitlines()
        for diag in context.get("diagnostics", []):
            message = diag.get("message", "")
            rng = diag.get("range", {})
            start = rng.get("start", {})
            line_no = start.get("line", 0)
            line_text = lines[line_no] if 0 <= line_no < len(lines) else ""
            undef = re.search(r"Variabel '([^']+)' belum dideklarasikan",
                              message)
            if undef:
                actions.append({
                    "title": f"Deklarasikan variabel '{undef.group(1)}'",
                    "kind": "quickfix",
                    "diagnostics": [diag],
                    "edit": {"changes": {uri: [{
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 0}},
                        "newText": f"buat {undef.group(1)} = kosong\n"}]}},
                })
                continue
            if "membutuhkan kata kunci 'kali'" in message \
                    or "Diharapkan 'kali'" in message:
                brace = line_text.find("{")
                if brace >= 0:
                    pos = {"line": line_no, "character": brace}
                    actions.append({
                        "title": "Tambahkan 'kali' pada ulangi",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": {"start": pos, "end": pos},
                            "newText": " kali "}]}},
                    })
                continue
            if "membutuhkan kata kunci 'dari'" in message \
                    or "Diharapkan 'dari'" in message:
                brace = line_text.find("{")
                if brace >= 0:
                    pos = {"line": line_no, "character": brace}
                    actions.append({
                        "title": "Tambahkan 'dari koleksi' pada untuk setiap",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": {"start": pos, "end": pos},
                            "newText": " dari koleksiBaru "}]}},
                    })
                continue
            if "kata kunci Mohede" in message:
                col = start.get("character", 0)
                word = re.match(r"[A-Za-z_][\w$]*",
                                line_text[col:])
                if word:
                    renamed = word.group(0) + "_baru"
                    actions.append({
                        "title": f"Ganti nama menjadi '{renamed}'",
                        "kind": "quickfix",
                        "diagnostics": [diag],
                        "edit": {"changes": {uri: [{
                            "range": rng,
                            "newText": renamed}]}},
                    })
        return actions

    # -- anggota impor untuk completion lintas file -------------------------
    def _top_level_names(self, path):
        try:
            program = self._parse(Path(path).read_text(encoding="utf-8"))
        except Exception:
            return None
        names = []

        def collect(node):
            if isinstance(node, (ast.FnDecl, ast.LetDecl, ast.ClassDecl,
                                 ast.ViewDecl, ast.ComponentDecl,
                                 ast.ModuleDecl)):
                if node.name not in names:
                    names.append(node.name)
        _walk(program, collect)
        return names


def serve_stdio():
    return LspServer().serve()


if __name__ == "__main__":
    sys.exit(serve_stdio())

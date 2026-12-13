"""Pustaka standar Server/Http v2 — HTTP server dengan http.server.

Routing GET/POST/PUT/DELETE/PATCH, path params (``/items/:id``),
query string, body JSON, respons ``res.json``/``res.html``, static
files, dan dispatch in-process (``app.tangani``) untuk pengujian.
Murni pustaka standar Python.
"""

import contextlib
import gzip
import hashlib
import json
import mimetypes
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .nsvalues import (ns_method, ns_to_python, plain_text, python_to_ns)

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
}


_COMPRESSIBLE_PREFIXES = (
    "text/",
    "application/json",
    "application/javascript",
    "image/svg+xml",
)

_HOT_RELOAD_SNIPPET = (
    "<script>(function(){if(!window.EventSource)return;"
    "var es=new EventSource('/___mohede_reload');"
    "es.onmessage=function(e){if(e.data==='reload')location.reload();};"
    "es.onerror=function(){setTimeout(function(){location.reload();},1200);};"
    "})();</script>"
)


class _MohedeHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = not sys.platform.startswith("win")


def _split_path(path):
    return [seg for seg in (path or "").split("/") if seg != ""]


def _content_type_for(path):
    ext = Path(str(path)).suffix.lower()
    if ext in _CONTENT_TYPES:
        return _CONTENT_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


# =====================================================================
# Request / Response
# =====================================================================
class RequestState:
    def __init__(self, method, path, params, query, headers, body):
        self.method = method
        self.path = path
        self.params = dict(params)
        self.query = dict(query)
        self.headers = {str(k).lower(): str(v)
                        for k, v in (headers or {}).items()}
        self.body_bytes = body or b""
        self.body_text = self.body_bytes.decode("utf-8", errors="replace")
        self.json_data = None
        self.json_valid = False
        text = self.body_text.strip()
        if text.startswith("{") or text.startswith("["):
            try:
                self.json_data = json.loads(text)
                self.json_valid = True
            except (ValueError, TypeError):
                pass

    def __ns_type__(self):
        return "request"

    def __ns_str__(self):
        return f"<request {self.method} {self.path}>"

    def __ns_members__(self):
        return ["method", "path", "params", "query", "headers",
                "body", "json", "param", "ambilParam"]

    def __ns_get__(self, name):
        props = {
            "method": self.method,
            "path": self.path,
            "url": self.path,
            "params": dict(self.params),
            "query": dict(self.query),
            "headers": dict(self.headers),
            "body": self.body_text,
            "json": python_to_ns(self.json_data)
            if self.json_valid else None,
            "jsonValid": self.json_valid,
        }
        if name in props:
            return props[name]
        if name in ("param", "ambilParam", "getParam", "queryValue",
                    "ambilQuery"):
            return ns_method(self, name)
        raise KeyError(name)

    def __ns_call__(self, name, args, interp, node):
        if not args:
            interp.error(f"Method request '{name}' butuh nama parameter",
                         node)
        key = str(args[0])
        source = self.params if name in ("param", "ambilParam",
                                         "getParam") else self.query
        default = args[1] if len(args) > 1 else None
        value = source.get(key, default)
        return python_to_ns(value)


class ResponseState:
    def __init__(self):
        self.status_code = 200
        self.headers = {"Content-Type": "text/plain; charset=utf-8"}
        self.body_bytes = b""
        self.sent = False

    def __ns_type__(self):
        return "response"

    def __ns_str__(self):
        return f"<response {self.status_code}>"

    def __ns_members__(self):
        return ["status", "json", "html", "teks", "text", "kirim",
                "send", "header", "setHeader", "redirect", "statusCode",
                "body"]

    def __ns_get__(self, name):
        if name in ("statusCode", "code", "kode"):
            return self.status_code
        if name == "body":
            return self.body_bytes.decode("utf-8", errors="replace")
        if name == "headers":
            return dict(self.headers)
        if name in ("terkirim", "sent"):
            return self.sent
        if name in ("status", "json", "html", "teks", "text", "kirim",
                    "send", "header", "setHeader", "set", "redirect",
                    "alihkan", "selesai", "end"):
            return ns_method(self, name)
        raise KeyError(name)

    def _set_body(self, payload, content_type):
        if isinstance(payload, str):
            self.body_bytes = payload.encode("utf-8")
        elif isinstance(payload, (bytes, bytearray)):
            self.body_bytes = bytes(payload)
        else:
            self.body_bytes = str(payload).encode("utf-8")
        self.headers["Content-Type"] = content_type
        self.headers["Content-Length"] = str(len(self.body_bytes))
        self.sent = True
        return self

    def __ns_call__(self, name, args, interp, node):
        if name == "status":
            if not args or not isinstance(args[0], (int, float)) \
                    or isinstance(args[0], bool):
                interp.error("res.status(code) butuh angka", node)
            self.status_code = int(args[0])
            # Perbarui Content-Length bila body sudah dikirim.
            self.headers["Content-Length"] = str(len(self.body_bytes))
            return self
        if name in ("header", "setHeader", "set"):
            if len(args) < 2:
                interp.error("header(nama, nilai) butuh 2 argumen", node)
            key = plain_text(ns_to_python(args[0], interp, node))
            val = plain_text(ns_to_python(args[1], interp, node))
            self.headers[key] = val
            return self
        if name == "json":
            if not args:
                interp.error("res.json(data) butuh data", node)
            data = ns_to_python(args[0], interp, node)
            payload = json.dumps(data, ensure_ascii=False)
            return self._set_body(payload,
                                  "application/json; charset=utf-8")
        if name == "html":
            text = plain_text(ns_to_python(args[0], interp, node)) \
                if args else ""
            return self._set_body(text, "text/html; charset=utf-8")
        if name in ("teks", "text"):
            value = args[0] if args else ""
            if isinstance(value, (dict, list)):
                return self.__ns_call__("json", [value], interp, node)
            text = plain_text(ns_to_python(value, interp, node))
            return self._set_body(text, "text/plain; charset=utf-8")
        if name in ("kirim", "send"):
            value = args[0] if args else ""
            if isinstance(value, (dict, list)):
                return self.__ns_call__("json", [value], interp, node)
            text = plain_text(ns_to_python(value, interp, node))
            ctype = ("text/html; charset=utf-8"
                     if text.lstrip().startswith("<")
                     else "text/plain; charset=utf-8")
            return self._set_body(text, ctype)
        if name in ("redirect", "alihkan"):
            if not args:
                interp.error("redirect(url) butuh URL", node)
            self.status_code = 302
            self.headers["Location"] = plain_text(
                ns_to_python(args[0], interp, node))
            return self._set_body("", "text/plain; charset=utf-8")
        if name in ("selesai", "end"):
            self.sent = True
            return self
        interp.error(f"Method response '{name}' tidak dikenal", node)


# =====================================================================
# Aplikasi HTTP
# =====================================================================
class _ServerHandle:
    def __init__(self, app):
        self._app = app

    def __ns_type__(self):
        return "server"

    def __ns_str__(self):
        return f"<server {self.url_text()}>"

    def __ns_members__(self):
        return ["port", "url", "berhenti", "stop", "tutup", "close"]

    def url_text(self):
        return f"http://localhost:{self._app.port_value()}"

    def __ns_get__(self, name):
        if name == "url":
            return self.url_text()
        if name in ("port", "berhenti", "stop", "tutup", "close"):
            return ns_method(self, name)
        raise KeyError(name)

    def __ns_call__(self, name, args, interp, node):
        if name == "port":
            return self._app.port_value()
        self._app.stop()
        return True


class MohedeHTTPApp:
    def __init__(self, name="Mohede App", interp=None):
        self.name = name
        self.routes = []       # {method, segments, pattern, handler}
        self.statics = []      # (prefix_segments, Path folder)
        self._interp = interp
        self._httpd = None
        self._thread = None
        self._bound_port = None
        self._source_file = None
        self._source_text = None
        self._hot_reload = (os.environ.get("MOHEDE_DEV_MODE") == "1" or os.environ.get("NUSA_DEV_MODE") == "1")
        self._reload_version = 0
        self._reload_cond = threading.Condition()

    # -- protokol NS --------------------------------------------------
    def __ns_type__(self):
        return "server"

    def __ns_str__(self):
        return f"<server {self.name}>"

    def __ns_members__(self):
        return ["get", "post", "put", "delete", "patch", "route",
                "statis", "static", "jalankan", "mulaiDiThread",
                "tangani", "berhenti", "routes", "name"]

    def __ns_get__(self, name):
        if name == "name":
            return self.name
        if name == "routes":
            return [f"{r['method']} /{'/'.join(r['segments'])}"
                    if r["segments"] else f"{r['method']} /"
                    for r in self.routes]
        if name in ("get", "dapatkan", "post", "tambah", "put", "ubah",
                    "delete", "hapus", "patch", "perbarui", "route",
                    "rute", "statis", "static", "serveStatic",
                    "jalankan", "mulai", "start", "listen", "serve",
                    "jalankanDiThread", "mulaiDiThread",
                    "startDiLatarBelakang", "tangani", "handle", "uji",
                    "berhenti", "stop", "tutup",
                    "aktifkanHotReload", "picuReload"):
            return ns_method(self, name)
        raise KeyError(name)

    def __ns_call__(self, name, args, interp, node):
        self._interp = interp
        route_methods = {
            "get": "GET", "dapatkan": "GET",
            "post": "POST", "tambah": "POST",
            "put": "PUT", "ubah": "PUT",
            "delete": "DELETE", "hapus": "DELETE",
            "patch": "PATCH", "perbarui": "PATCH",
        }
        if name in route_methods:
            self._add_route(route_methods[name], args, interp, node)
            return self
        if name in ("route", "rute"):
            if len(args) < 3:
                interp.error(f"{name}(method, path, handler) butuh "
                             f"3 argumen", node)
            self._add_route(str(args[0]).upper(), args[1:], interp, node)
            return self
        if name in ("statis", "static", "serveStatic"):
            self._add_static(args, interp, node)
            return self
        if name in ("jalankan", "mulai", "start", "listen", "serve"):
            interp.require_capability("jaringan", node, "menjalankan Layanan")
            port = self._port_arg(args, interp, node)
            self._capture_source(interp)
            self._run_blocking(port, interp, node)
            return self
        if name in ("jalankanDiThread", "mulaiDiThread",
                    "startDiLatarBelakang"):
            interp.require_capability("jaringan", node, "menjalankan Layanan")
            port = self._port_arg(args, interp, node)
            self._capture_source(interp)
            self._start_thread(port)
            return _ServerHandle(self)
        if name in ("tangani", "handle", "uji"):
            return self._tangani(args, interp, node)
        if name in ("berhenti", "stop", "tutup"):
            self.stop()
            return True
        if name == "aktifkanHotReload":
            self._hot_reload = True
            return self
        if name == "picuReload":
            self.notify_reload()
            return True
        interp.error(f"Method server '{name}' tidak dikenal", node)

    def notify_reload(self):
        with self._reload_cond:
            self._reload_version += 1
            self._reload_cond.notify_all()

    # -- registrasi ----------------------------------------------------
    def _add_route(self, method, args, interp, node):
        if len(args) < 2:
            interp.error(f"Route {method} butuh (path, handler)", node)
        pattern, handler = args[0], args[1]
        if not isinstance(pattern, str):
            interp.error("Path route harus string", node)
        if not pattern.startswith("/"):
            pattern = "/" + pattern
        self.routes.append({
            "method": method.upper(),
            "segments": _split_path(pattern),
            "pattern": pattern,
            "handler": handler,
        })

    def _add_static(self, args, interp, node):
        if not args:
            interp.error("statis(folder, prefix?) butuh folder", node)
        folder = args[0]
        if not isinstance(folder, str):
            interp.error("Folder statis harus string", node)
        prefix = args[1] if len(args) > 1 else "/static"
        if not isinstance(prefix, str):
            prefix = "/static"
        folder_path = Path(folder)
        if not folder_path.is_absolute():
            folder_path = interp._current_dir() / folder_path
        self.statics.append((_split_path(prefix), folder_path))

    def _port_arg(self, args, interp, node):
        if not args:
            return 8000
        value = args[0]
        if isinstance(value, dict):
            value = value.get("port", 8000)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            interp.error("Port server harus angka", node)
        return int(value)

    def _capture_source(self, interp):
        if interp is not None and interp.file_stack:
            self._source_file = interp.file_stack[-1]
            self._source_text = interp.source_stack[-1] \
                if interp.source_stack else ""

    # -- dispatch ------------------------------------------------------
    def _match(self, method, path):
        segments = _split_path(path)
        path_matched = False
        for route in self.routes:
            params = {}
            pat = route["segments"]
            if len(pat) != len(segments):
                continue
            ok = True
            for pseg, seg in zip(pat, segments):
                if pseg.startswith(":") and len(pseg) > 1:
                    params[pseg[1:]] = unquote(seg)
                elif pseg.startswith("{") and pseg.endswith("}") \
                        and len(pseg) > 2:
                    params[pseg[1:-1]] = unquote(seg)
                elif pseg != unquote(seg):
                    ok = False
                    break
            if not ok:
                continue
            if route["method"] == method:
                return route["handler"], params, True
            path_matched = True
        return None, {}, path_matched

    def _call_handler(self, interp, handler, req, res, node):
        params_len = getattr(handler, "params", None)
        if params_len is not None and hasattr(handler, "body"):
            count = len(params_len)
            hargs = [req, res][:count] if count else []
            return interp._call(handler, hargs, node)
        return interp._call(handler, [req, res], node)

    @contextlib.contextmanager
    def _source_context(self, interp):
        pushed = False
        if interp is not None and self._source_file is not None:
            interp.file_stack.append(self._source_file)
            interp.source_stack.append(self._source_text or "")
            pushed = True
        try:
            yield
        finally:
            if pushed:
                interp.file_stack.pop()
                interp.source_stack.pop()

    def dispatch(self, method, raw_path, headers, body,
                 from_socket=False):
        interp = self._interp
        parsed = urlsplit(raw_path or "/")
        path = parsed.path or "/"
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")
        query_multi = parse_qs(parsed.query, keep_blank_values=True)
        query = {k: v[0] for k, v in query_multi.items() if v}
        method = (method or "GET").upper()
        handler, params, path_matched = self._match(method, path)
        req = RequestState(method, path, params, query, headers, body)
        res = ResponseState()

        if handler is None:
            static_res = self._try_static(path, req.headers)
            if static_res is not None:
                return self._postprocess_response(static_res, req.headers)
            if path_matched:
                res.status_code = 405
                return self._finalize(
                    res, {"error": "Method Not Allowed", "path": path})
            res.status_code = 404
            return self._finalize(
                res, {"error": "Not Found", "path": path})

        if interp is None:
            res.status_code = 500
            return self._finalize(
                res, {"error": "Interpreter tidak tersedia"})
        self._capture_source(interp)
        try:
            with self._source_context(interp):
                result = self._call_handler(interp, handler, req, res,
                                            None)
        except Exception as exc:  # error handler -> 500 JSON
            from .errors import MohedeError
            sys.stderr.write(
                exc.format() + "\n"
                if isinstance(exc, MohedeError) else f"{exc!r}\n")
            res = ResponseState()
            res.status_code = 500
            detail = getattr(exc, "message", None) or str(exc)
            payload = {"error": "Internal Server Error",
                       "detail": detail}
            if isinstance(exc, MohedeError):
                payload["baris"] = exc.line
                payload["kolom"] = exc.col
            return self._finalize(res, payload)
        if not res.sent:
            if result is not None:
                if isinstance(result, str):
                    res._set_body(result,
                                  "text/plain; charset=utf-8")
                else:
                    try:
                        payload = json.dumps(
                            ns_to_python(result, interp, None),
                            ensure_ascii=False)
                        res._set_body(
                            payload, "application/json; charset=utf-8")
                    except Exception:
                        res._set_body(result,
                                      "text/plain; charset=utf-8")
            else:
                res.headers.setdefault(
                    "Content-Length", str(len(res.body_bytes)))
        return self._postprocess_response(res, req.headers)

    def _postprocess_response(self, res, req_headers):
        ctype = res.headers.get("Content-Type", "")
        if self._hot_reload and "text/html" in ctype.lower() and res.status_code == 200:
            text = res.body_bytes.decode("utf-8", errors="replace")
            if "/___mohede_reload" not in text and "/___nusa_reload" not in text:
                if "</body>" in text:
                    text = text.replace("</body>", _HOT_RELOAD_SNIPPET + "\n</body>", 1)
                else:
                    text = text + _HOT_RELOAD_SNIPPET
                res.body_bytes = text.encode("utf-8")
                res.headers["Content-Length"] = str(len(res.body_bytes))
        accept_enc = (req_headers or {}).get("accept-encoding", "")
        if (
            "gzip" in accept_enc.lower()
            and res.status_code == 200
            and "Content-Encoding" not in res.headers
            and len(res.body_bytes) >= 128
            and any(ctype.lower().startswith(p) for p in _COMPRESSIBLE_PREFIXES)
        ):
            compressed = gzip.compress(res.body_bytes, compresslevel=6)
            if len(compressed) < len(res.body_bytes):
                res.body_bytes = compressed
                res.headers["Content-Encoding"] = "gzip"
                res.headers["Vary"] = "Accept-Encoding"
                res.headers["Content-Length"] = str(len(res.body_bytes))
        return res

    def _finalize(self, res, payload):
        body = json.dumps(payload, ensure_ascii=False)
        res._set_body(body, "application/json; charset=utf-8")
        return res

    def _try_static(self, path, req_headers=None):
        segments = _split_path(path)
        req_headers = req_headers or {}
        for prefix_seg, folder in self.statics:
            if segments[:len(prefix_seg)] != prefix_seg:
                continue
            rest = segments[len(prefix_seg):]
            target = folder.joinpath(*rest) if rest else folder
            if target.is_dir():
                index = target / "index.html"
                target = index if index.is_file() else target
            root = folder.resolve()
            try:
                resolved = target.resolve()
            except OSError:
                continue
            if root != resolved and root not in resolved.parents:
                res = ResponseState()
                res.status_code = 403
                return self._finalize(res, {"error": "Forbidden"})
            if resolved.is_file():
                raw = resolved.read_bytes()
                total = len(raw)
                ctype = _content_type_for(resolved)
                stat = resolved.stat()
                etag = '"' + hashlib.md5(
                    f"{stat.st_mtime_ns}:{total}".encode("utf-8")
                ).hexdigest()[:16] + '"'
                res = ResponseState()
                res.headers["Accept-Ranges"] = "bytes"
                res.headers["ETag"] = etag
                res.headers["Cache-Control"] = "public, max-age=3600"
                if req_headers.get("if-none-match") == etag:
                    res.status_code = 304
                    res.headers["Content-Type"] = ctype
                    res.headers["Content-Length"] = "0"
                    res.body_bytes = b""
                    res.sent = True
                    return res
                range_hdr = req_headers.get("range", "")
                if range_hdr.startswith("bytes=") and total > 0:
                    match = re.match(r"bytes=(\d*)-(\d*)", range_hdr.strip())
                    if match:
                        s_str, e_str = match.group(1), match.group(2)
                        if s_str == "" and e_str != "":
                            suffix = int(e_str)
                            start = max(0, total - suffix)
                            end = total - 1
                        else:
                            start = int(s_str) if s_str else 0
                            end = int(e_str) if e_str else total - 1
                        if start < 0 or start >= total or end < start:
                            res.status_code = 416
                            res.headers["Content-Range"] = f"bytes */{total}"
                            res._set_body(b"", ctype)
                            return res
                        end = min(end, total - 1)
                        chunk = raw[start:end + 1]
                        res.status_code = 206
                        res.headers["Content-Range"] = f"bytes {start}-{end}/{total}"
                        res._set_body(chunk, ctype)
                        return res
                res._set_body(raw, ctype)
                return res
            return None
        return None

    def _tangani(self, args, interp, node):
        if len(args) < 2:
            interp.error("tangani(method, path, body?) butuh 2 argumen",
                         node)
        method = plain_text(ns_to_python(args[0], interp, node)).upper()
        path = plain_text(ns_to_python(args[1], interp, node))
        body = b""
        headers = {}
        if len(args) > 2 and args[2] is not None:
            raw = args[2]
            if isinstance(raw, str):
                body = raw.encode("utf-8")
            elif isinstance(raw, (dict, list)):
                body = json.dumps(ns_to_python(raw, interp, node),
                                  ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            else:
                body = plain_text(
                    ns_to_python(raw, interp, node)).encode("utf-8")
        if len(args) > 3 and isinstance(args[3], dict):
            for key, val in args[3].items():
                headers[str(key)] = plain_text(
                    ns_to_python(val, interp, node))
        return self.dispatch(method, path, headers, body)

    # -- menjalankan HTTP server --------------------------------------
    def port_value(self):
        if self._bound_port is not None:
            return self._bound_port
        return 8000

    def _make_httpd(self, port):
        app = self

        class Handler(BaseHTTPRequestHandler):
            def _handle_sse(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                last_ver = app._reload_version
                try:
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    while app._httpd is not None:
                        with app._reload_cond:
                            app._reload_cond.wait(timeout=15)
                            cur = app._reload_version
                        if cur != last_ver:
                            last_ver = cur
                            self.wfile.write(b"data: reload\n\n")
                        else:
                            self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                except OSError:
                    pass

            def _handle(self):
                if app._hot_reload and self.command == "GET" and self.path.split("?", 1)[0] in ("/___mohede_reload", "/___nusa_reload"):
                    self._handle_sse()
                    return
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length > 0 else b""
                headers = {k: v for k, v in self.headers.items()}
                res = app.dispatch(self.command, self.path, headers,
                                   body, from_socket=True)
                self.send_response(res.status_code)
                for key, val in res.headers.items():
                    if key.lower() == "content-length":
                        continue
                    self.send_header(key, val)
                self.send_header("Content-Length",
                                 str(len(res.body_bytes)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(res.body_bytes)

            do_GET = _handle
            do_POST = _handle
            do_PUT = _handle
            do_DELETE = _handle
            do_PATCH = _handle
            do_HEAD = _handle
            do_OPTIONS = _handle

            def log_message(self, fmt, *rest):
                pass

        return _MohedeHTTPServer(("127.0.0.1", port), Handler)

    def _start_thread(self, port):
        self.stop()
        httpd = self._make_httpd(port)
        self._httpd = httpd
        self._bound_port = httpd.server_address[1]
        self._thread = threading.Thread(target=httpd.serve_forever,
                                        daemon=True)
        self._thread.start()
        print(f"Server {self.name} berjalan di "
              f"http://localhost:{self._bound_port}", flush=True)
        return self

    def _run_blocking(self, port, interp, node):
        httpd = self._make_httpd(port)
        self._httpd = httpd
        self._bound_port = httpd.server_address[1]
        print(f"Server {self.name} berjalan di "
              f"http://localhost:{self._bound_port} "
              f"(Ctrl+C untuk berhenti)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer dihentikan.")
        finally:
            httpd.server_close()
            self._httpd = None
            self._bound_port = None

    def stop(self):
        if self._httpd is not None:
            httpd, self._httpd = self._httpd, None
            httpd.shutdown()
            httpd.server_close()
            self._bound_port = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None


def _fn_buat(interp, args, node):
    name = "Mohede App"
    if args:
        if isinstance(args[0], str):
            name = args[0]
        elif isinstance(args[0], dict):
            name = str(args[0].get("nama") or args[0].get("name")
                       or name)
    return MohedeHTTPApp(name, interp)


def _sajikan(interp, args, node):
    from http.server import HTTPServer
    interp.require_capability("jaringan", node, "menjalankan layanan lokal")
    port, rute, batas = args
    rute = ns_to_python(rute, interp, node)
    if (type(port) is not int or not 0 <= port <= 65535 or type(batas) is not int
            or batas < 0 or not isinstance(rute, dict)
            or not all(k.startswith("/") and isinstance(v, str) for k, v in rute.items())):
        interp.error("sajikan(port, peta jalur HTML, batas)", node)

    class Halaman(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def log_message(self, *args):
            pass

        def do_GET(self):
            jalur = self.path.split("?")[0]
            if self.command not in ("GET", "HEAD"):
                status, isi = 405, "Metode tidak didukung"
            elif jalur not in rute:
                status, isi = 404, "Tidak ditemukan"
            else:
                status, isi = 200, rute[jalur]
            data = isi.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_GET

    try:
        with HTTPServer(("127.0.0.1", port), Halaman) as srv:
            print(f"http://127.0.0.1:{srv.server_port}", flush=True)
            jumlah = 0
            while not batas or jumlah < batas:
                srv.handle_request()
                jumlah += 1
            return jumlah
    except OSError as exc:
        interp.error(f"Layanan lokal gagal: {exc}", node)


def server_members():
    return {
        "sajikan": (_sajikan, 3, 3),
        "buat": (_fn_buat, 0, 1),
        "create": (_fn_buat, 0, 1),
        "baru": (_fn_buat, 0, 1),
        "app": (_fn_buat, 0, 1),
        "layanan": (_fn_buat, 0, 1),
    }

NusaHTTPApp = MohedeHTTPApp

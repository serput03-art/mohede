"""Pustaka standar modern Mohede v1.1.0 (zero external dependencies).

Menyediakan 5 modul global siap pakai tanpa pip install:
- ``KlienHTTP`` (alias ``Ambil``, ``Fetch``): klien HTTP ergonomis
- ``Waktu`` (alias ``Time``): epoch, timer ms presisi, format, tidur, ukur
- ``Kripto`` (alias ``Crypto``): SHA-256/512, HMAC, PBKDF2 sandi aman, UUID, Base64
- ``Regex`` (alias ``Pola``): ekspresi reguler lengkap
- ``JSON``: parsing & serialisasi JSON cepat
"""

import base64
import datetime
import hashlib
import hmac
import json
import re
import secrets
import time
import urllib.error
import urllib.request
import uuid

from .nsvalues import ns_to_python, plain_text, python_to_ns, truthy_plain


# =====================================================================
# 1. KlienHTTP / Ambil / Fetch
# =====================================================================
def _http_request(interp, method, url, body=None, headers=None, timeout=15, node=None):
    interp.require_capability("jaringan", node, "memanggil jaringan (KlienHTTP)")
    req_headers = {"User-Agent": "Mohede/2.0 KlienHTTP"}
    if isinstance(headers, dict):
        for k, v in headers.items():
            req_headers[str(k)] = plain_text(v)

    data_bytes = None
    if body is not None:
        if isinstance(body, (dict, list)):
            plain_body = ns_to_python(body, interp, node)
            data_bytes = json.dumps(plain_body, ensure_ascii=False).encode("utf-8")
            if not any(k.lower() == "content-type" for k in req_headers):
                req_headers["Content-Type"] = "application/json; charset=utf-8"
        elif isinstance(body, bytes):
            data_bytes = body
        else:
            data_bytes = plain_text(body).encode("utf-8")

    req = urllib.request.Request(
        str(url),
        data=data_bytes,
        headers=req_headers,
        method=str(method).upper(),
    )

    try:
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            status = resp.status
            raw = resp.read()
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as err:
        status = err.code
        raw = err.read() if err.fp is not None else b""
        resp_headers = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
    except Exception as exc:
        interp.error(f"KlienHTTP gagal menghubungi '{url}': {exc}", node)

    teks = raw.decode("utf-8", errors="replace")
    parsed_json = None
    try:
        if teks.strip():
            parsed_json = python_to_ns(json.loads(teks))
    except Exception:
        parsed_json = None

    return {
        "status": int(status),
        "ok": 200 <= int(status) < 300,
        "teks": teks,
        "body": teks,
        "json": parsed_json,
        "header": resp_headers,
        "headers": resp_headers,
    }


def _http_get(interp, args, node):
    url = plain_text(args[0])
    headers = ns_to_python(args[1], interp, node) if len(args) > 1 and args[1] is not None else None
    timeout = args[2] if len(args) > 2 and args[2] is not None else 15
    return _http_request(interp, "GET", url, None, headers, timeout, node)


def _http_body_method(method):
    def _fn(interp, args, node):
        url = plain_text(args[0])
        body = args[1] if len(args) > 1 else None
        headers = ns_to_python(args[2], interp, node) if len(args) > 2 and args[2] is not None else None
        timeout = args[3] if len(args) > 3 and args[3] is not None else 15
        return _http_request(interp, method, url, body, headers, timeout, node)
    return _fn


def _http_delete(interp, args, node):
    url = plain_text(args[0])
    headers = ns_to_python(args[1], interp, node) if len(args) > 1 and args[1] is not None else None
    timeout = args[2] if len(args) > 2 and args[2] is not None else 15
    return _http_request(interp, "DELETE", url, None, headers, timeout, node)


def _http_generic(interp, args, node):
    method = plain_text(args[0]).upper()
    url = plain_text(args[1])
    opsi = ns_to_python(args[2], interp, node) if len(args) > 2 and isinstance(args[2], dict) else {}
    body = opsi.get("body") if "body" in opsi else opsi.get("json")
    headers = opsi.get("header") or opsi.get("headers")
    timeout = opsi.get("timeout", 15)
    return _http_request(interp, method, url, body, headers, timeout, node)


def _async_wrap(fn):
    """Jalankan fungsi sinkron pada task latar (dipakai tunggu/asinkron)."""
    def handler(interp, args, node):
        return interp._launch_task(
            lambda: fn(interp, args, node), node, fn.__name__)
    return handler


def http_client_members():
    post_fn = _http_body_method("POST")
    put_fn = _http_body_method("PUT")
    patch_fn = _http_body_method("PATCH")
    return {
        "dapatkan": (_http_get, 1, 3),
        "get": (_http_get, 1, 3),
        "kirim": (post_fn, 1, 4),
        "post": (post_fn, 1, 4),
        "ubah": (put_fn, 1, 4),
        "put": (put_fn, 1, 4),
        "perbarui": (patch_fn, 1, 4),
        "patch": (patch_fn, 1, 4),
        "hapus": (_http_delete, 1, 3),
        "delete": (_http_delete, 1, 3),
        "minta": (_http_generic, 2, 3),
        "request": (_http_generic, 2, 3),
        "dapatkanAsinkron": (_async_wrap(_http_get), 1, 3),
        "getAsync": (_async_wrap(_http_get), 1, 3),
        "kirimAsinkron": (_async_wrap(post_fn), 1, 4),
        "postAsync": (_async_wrap(post_fn), 1, 4),
        "mintaAsinkron": (_async_wrap(_http_generic), 2, 3),
        "requestAsync": (_async_wrap(_http_generic), 2, 3),
    }


# =====================================================================
# 2. Waktu / Time
# =====================================================================
def _waktu_sekarang(interp, args, node):
    return time.time()


def _waktu_ms(interp, args, node):
    return time.perf_counter() * 1000.0


def _waktu_format(interp, args, node):
    pola = plain_text(args[0]) if args and args[0] is not None else "%Y-%m-%d %H:%M:%S"
    ts = float(args[1]) if len(args) > 1 and args[1] is not None else time.time()
    try:
        return datetime.datetime.fromtimestamp(ts).strftime(pola)
    except Exception as exc:
        interp.error(f"Waktu.format gagal: {exc}", node)


def _waktu_iso(interp, args, node):
    ts = float(args[0]) if args and args[0] is not None else time.time()
    return datetime.datetime.fromtimestamp(ts).isoformat(timespec="seconds")


def _waktu_tidur(interp, args, node):
    val = args[0]
    if not isinstance(val, (int, float)) or isinstance(val, bool) or val < 0:
        interp.error("Waktu.tidur membutuhkan angka detik >= 0", node)
    time.sleep(float(val))
    return None


def _waktu_tidur_asinkron(interp, args, node):
    val = args[0]
    if not isinstance(val, (int, float)) or isinstance(val, bool) or val < 0:
        interp.error("Waktu.tidurAsinkron membutuhkan angka detik >= 0", node)
    seconds = float(val)
    return interp._launch_task(
        lambda: (time.sleep(seconds), True)[1], node, "tidurAsinkron")


def _waktu_ukur(interp, args, node):
    started = time.perf_counter()
    hasil = interp._call(args[0], [], node)
    ms = (time.perf_counter() - started) * 1000.0
    return {"hasil": hasil, "ms": round(ms, 4)}


def waktu_members():
    return {
        "sekarang": (_waktu_sekarang, 0, 0),
        "now": (_waktu_sekarang, 0, 0),
        "ms": (_waktu_ms, 0, 0),
        "format": (_waktu_format, 0, 2),
        "iso": (_waktu_iso, 0, 1),
        "tidur": (_waktu_tidur, 1, 1),
        "sleep": (_waktu_tidur, 1, 1),
        "tidurAsinkron": (_waktu_tidur_asinkron, 1, 1),
        "sleepAsync": (_waktu_tidur_asinkron, 1, 1),
        "ukur": (_waktu_ukur, 1, 1),
        "measure": (_waktu_ukur, 1, 1),
    }


# =====================================================================
# 3. Kripto / Crypto
# =====================================================================
def _kripto_sha256(interp, args, node):
    return hashlib.sha256(plain_text(args[0]).encode("utf-8")).hexdigest()


def _kripto_sha512(interp, args, node):
    return hashlib.sha512(plain_text(args[0]).encode("utf-8")).hexdigest()


def _kripto_hmac_sha256(interp, args, node):
    key = plain_text(args[0]).encode("utf-8")
    msg = plain_text(args[1]).encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def _kripto_uuid(interp, args, node):
    return str(uuid.uuid4())


def _kripto_token(interp, args, node):
    n = int(args[0]) if args else 32
    if n < 1 or n > 1024:
        interp.error("Kripto.tokenAcak membutuhkan ukuran 1..1024 byte", node)
    return secrets.token_urlsafe(n)


def _kripto_b64_enc(interp, args, node):
    return base64.b64encode(plain_text(args[0]).encode("utf-8")).decode("ascii")


def _kripto_b64_dec(interp, args, node):
    try:
        return base64.b64decode(plain_text(args[0]).encode("ascii")).decode("utf-8")
    except Exception as exc:
        interp.error(f"Kripto.base64Dekode gagal: {exc}", node)


def _kripto_sandi_hash(interp, args, node):
    pwd = plain_text(args[0]).encode("utf-8")
    iters = int(args[1]) if len(args) > 1 else 120_000
    if iters < 1000:
        interp.error("Iterasi PBKDF2 minimal 1000", node)
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pwd, salt, iters)
    return f"pbkdf2_sha256${iters}${salt.hex()}${dk.hex()}"


def _kripto_sandi_verif(interp, args, node):
    pwd = plain_text(args[0]).encode("utf-8")
    stored = plain_text(args[1])
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", pwd, salt, iters)
    return hmac.compare_digest(actual, expected)


def kripto_members():
    return {
        "sha256": (_kripto_sha256, 1, 1),
        "sha512": (_kripto_sha512, 1, 1),
        "hmacSha256": (_kripto_hmac_sha256, 2, 2),
        "uuid": (_kripto_uuid, 0, 0),
        "tokenAcak": (_kripto_token, 0, 1),
        "randomToken": (_kripto_token, 0, 1),
        "base64Enkode": (_kripto_b64_enc, 1, 1),
        "base64Dekode": (_kripto_b64_dec, 1, 1),
        "sandiHash": (_kripto_sandi_hash, 1, 2),
        "hashPassword": (_kripto_sandi_hash, 1, 2),
        "sandiVerifikasi": (_kripto_sandi_verif, 2, 2),
        "verifyPassword": (_kripto_sandi_verif, 2, 2),
    }


# =====================================================================
# 4. Regex / Pola
# =====================================================================
def _regex_cocok(interp, args, node):
    try:
        return re.search(plain_text(args[0]), plain_text(args[1])) is not None
    except re.error as exc:
        interp.error(f"Pola regex tidak valid: {exc}", node)


def _regex_cari(interp, args, node):
    try:
        m = re.search(plain_text(args[0]), plain_text(args[1]))
    except re.error as exc:
        interp.error(f"Pola regex tidak valid: {exc}", node)
    if not m:
        return None
    return {
        "teks": m.group(0),
        "mulai": m.start(),
        "akhir": m.end(),
        "grup": [g if g is not None else "" for g in m.groups()],
    }


def _regex_cari_semua(interp, args, node):
    try:
        res = re.findall(plain_text(args[0]), plain_text(args[1]))
    except re.error as exc:
        interp.error(f"Pola regex tidak valid: {exc}", node)
    return [list(item) if isinstance(item, tuple) else item for item in res]


def _regex_ganti(interp, args, node):
    try:
        return re.sub(plain_text(args[0]), plain_text(args[1]), plain_text(args[2]))
    except re.error as exc:
        interp.error(f"Pola regex tidak valid: {exc}", node)


def _regex_pecah(interp, args, node):
    try:
        return re.split(plain_text(args[0]), plain_text(args[1]))
    except re.error as exc:
        interp.error(f"Pola regex tidak valid: {exc}", node)


def regex_members():
    return {
        "cocok": (_regex_cocok, 2, 2),
        "test": (_regex_cocok, 2, 2),
        "cari": (_regex_cari, 2, 2),
        "match": (_regex_cari, 2, 2),
        "cariSemua": (_regex_cari_semua, 2, 2),
        "findAll": (_regex_cari_semua, 2, 2),
        "ganti": (_regex_ganti, 3, 3),
        "replace": (_regex_ganti, 3, 3),
        "pecah": (_regex_pecah, 2, 2),
        "split": (_regex_pecah, 2, 2),
    }


# =====================================================================
# 5. JSON
# =====================================================================
def _json_urai(interp, args, node):
    try:
        return python_to_ns(json.loads(plain_text(args[0])))
    except json.JSONDecodeError as exc:
        interp.error(f"JSON.urai gagal: {exc}", node)


def _json_teks(interp, args, node):
    plain = ns_to_python(args[0], interp, node)
    rapi = truthy_plain(args[1]) if len(args) > 1 else False
    return json.dumps(plain, ensure_ascii=False, indent=2 if rapi else None)


def json_members():
    return {
        "urai": (_json_urai, 1, 1),
        "parse": (_json_urai, 1, 1),
        "teks": (_json_teks, 1, 2),
        "stringify": (_json_teks, 1, 2),
    }

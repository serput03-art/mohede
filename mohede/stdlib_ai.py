"""Modul Akal v2.0 — primitif AI/LLM sebagai tipe data kelas satu.

Mendukung endpoint OpenAI-compatible, Gemini, dan Ollama lokal via
urllib (stdlib). Tanpa API key/endpoint, Akal jatuh ke **fallback
offline deterministik** (tidak pernah crash saat pengujian): dengan
skema terstruktur, fallback tetap menghasilkan objek yang lolos
validasi skema. Opsi ``ketat: benar`` mengubah kegagalan menjadi error.
"""

import json
import os
import urllib.error
import urllib.request

from .errors import MohedeError
from .nsvalues import ns_to_python, python_to_ns

_TYPE_ALIASES = {
    "string": "string", "teks": "string", "str": "string",
    "number": "number", "angka": "number", "int": "number",
    "integer": "number", "float": "number", "pecahan": "number",
    "boolean": "bool", "logika": "bool", "bool": "bool",
    "array": "list", "daftar": "list", "list": "list",
    "object": "map", "map": "map", "objek": "map", "peta": "map",
}


def _norm_schema(schema):
    """Normalisasi skema -> (fields: dict[str,str], required: list)."""
    if not isinstance(schema, dict):
        return {}, []
    props = schema.get("properties")
    if isinstance(props, dict) and props:
        fields = {}
        for key, spec in props.items():
            if isinstance(spec, dict):
                fields[str(key)] = str(spec.get("type", "string"))
            else:
                fields[str(key)] = str(spec)
        required = [str(x) for x in schema.get("required", [])]
        return fields, required or list(fields)
    # Bentuk ringkas Mohede: {nama: "teks", skor: "angka"}
    fields = {str(k): str(v) for k, v in schema.items()
              if isinstance(v, str)}
    return fields, list(fields)


def _type_ok(value, type_name):
    kind = _TYPE_ALIASES.get(str(type_name).lower(), "string")
    if kind == "string":
        return isinstance(value, str)
    if kind == "number":
        return isinstance(value, (int, float)) \
            and not isinstance(value, bool)
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "list":
        return isinstance(value, list)
    if kind == "map":
        return isinstance(value, dict)
    return True


def validate_schema(data, schema):
    """True bila data (Python polos) memenuhi skema."""
    fields, required = _norm_schema(schema)
    if not fields:
        return True
    if not isinstance(data, dict):
        return False
    for key in required:
        if key not in data:
            return False
    for key, type_name in fields.items():
        if key in data and not _type_ok(data[key], type_name):
            return False
    return True


def _fallback_value(prompt, schema):
    fields, _required = _norm_schema(schema)
    if not fields:
        return f"[AI offline] Jawaban untuk: {prompt}"
    result = {}
    short = str(prompt).strip()
    if len(short) > 80:
        short = short[:77] + "..."
    for key, type_name in fields.items():
        kind = _TYPE_ALIASES.get(str(type_name).lower(), "string")
        lowered = key.lower()
        if kind == "string":
            if "ringkas" in lowered or "summar" in lowered:
                result[key] = f"Ringkasan offline: {short}"
            elif "judul" in lowered or "title" in lowered:
                result[key] = "Jawaban"
            elif "nama" in lowered or "name" in lowered:
                result[key] = "pengguna"
            else:
                result[key] = f"Jawaban offline untuk: {short}"
        elif kind == "number":
            result[key] = 0
        elif kind == "bool":
            result[key] = False
        elif kind == "list":
            result[key] = []
        elif kind == "map":
            result[key] = {}
        else:
            result[key] = None
    return result


def _provider_config(opsi):
    provider = str(opsi.get("penyedia") or opsi.get("provider") or "")
    endpoint = opsi.get("endpoint") or opsi.get("url") \
        or os.environ.get("MOHEDE_AI_ENDPOINT") or ""
    model = opsi.get("model") or os.environ.get("MOHEDE_AI_MODEL") or ""
    api_key = opsi.get("apiKey") or opsi.get("api_key") or ""
    if endpoint:
        # Kunci bawaan OpenAI hanya untuk layanan OpenAI, bukan URL khusus.
        return ("openai", endpoint, model or "mohede-ai", api_key)
    if provider.lower() == "ollama" or os.environ.get("OLLAMA_HOST"):
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return ("ollama", host.rstrip("/"), model or "llama3.1", "")
    if os.environ.get("GEMINI_API_KEY") or provider.lower() == "gemini":
        return ("gemini", "https://generativelanguage.googleapis.com",
                model or "gemini-1.5-flash",
                api_key or os.environ.get("GEMINI_API_KEY", ""))
    if os.environ.get("OPENAI_API_KEY") or provider.lower() == "openai":
        return ("openai", "https://api.openai.com/v1",
                model or "gpt-4o-mini",
                api_key or os.environ.get("OPENAI_API_KEY", ""))
    return ("offline", "", model, api_key)


def _http_json(interp, node, url, payload, headers, timeout):
    interp.require_capability("jaringan", node,
                              "memanggil endpoint AI")
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _call_provider(interp, node, prompt, opsi, schema):
    provider, base, model, api_key = _provider_config(opsi)
    if provider == "offline":
        return None
    timeout = opsi.get("timeout") or opsi.get("batasWaktu") or 15
    instruction = prompt
    fields, _req = _norm_schema(schema) if schema else ({}, [])
    if fields:
        instruction += (
            "\nBalas HANYA JSON valid dengan kunci: "
            + ", ".join(fields.keys()) + ".")
    if provider == "openai":
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": instruction}],
        }
        if fields and schema and str(schema.get("type", "")).lower() \
                == "object":
            payload["response_format"] = {"type": "json_object"}
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        data = _http_json(interp, node, base.rstrip("/")
                          + "/chat/completions", payload, headers,
                          float(timeout))
        return data["choices"][0]["message"]["content"]
    if provider == "gemini":
        payload = {"contents": [{"parts": [{"text": instruction}]}]}
        url = (base.rstrip("/")
               + f"/v1beta/models/{model}:generateContent")
        if api_key:
            url += f"?key={api_key}"
        data = _http_json(interp, node, url, payload, {}, float(timeout))
        return data["candidates"][0]["content"]["parts"][0]["text"]
    # Ollama lokal
    payload = {"model": model, "stream": False,
               "messages": [{"role": "user", "content": instruction}]}
    data = _http_json(interp, node, base.rstrip("/") + "/api/chat",
                      payload, {}, float(timeout))
    return data["message"]["content"]


def _parse_content(content, schema):
    if not isinstance(content, str):
        return content
    text = content.strip()
    fields, _req = _norm_schema(schema) if schema else ({}, [])
    if fields:
        try:
            return json.loads(text)
        except ValueError:
            start, end = text.find("{"), text.rfind("}")
            if start >= 0 and end > start:
                return json.loads(text[start:end + 1])
            raise
    try:
        return json.loads(text)
    except ValueError:
        return content


def ai_tanya(interp, args, node):
    if not args or not isinstance(args[0], str):
        interp.error("tanyaAI(prompt, opsi?) butuh prompt string", node)
    prompt = args[0]
    opsi = {}
    if len(args) > 1 and args[1] is not None:
        converted = ns_to_python(args[1], interp, node)
        if not isinstance(converted, dict):
            interp.error("Opsi tanyaAI harus berupa map", node)
        opsi = converted
    schema = opsi.get("skema") or opsi.get("schema")
    ketat = bool(opsi.get("ketat") or opsi.get("strict"))
    try:
        content = _call_provider(interp, node, prompt, opsi, schema)
    except MohedeError:
        raise
    except Exception as exc:
        if ketat:
            interp.error(f"AI gagal dipanggil: {exc}", node)
        content = None
    if content is None:
        if ketat and _provider_config(opsi)[0] != "offline":
            interp.error(
                "AI tidak tersedia dan mode ketat aktif; atur "
                "MOHEDE_AI_ENDPOINT / OPENAI_API_KEY / GEMINI_API_KEY "
                "/ OLLAMA_HOST", node)
        return python_to_ns(_fallback_value(prompt, schema))
    try:
        result = _parse_content(content, schema)
    except Exception as exc:
        if ketat:
            interp.error(f"Respons AI tidak valid: {exc}", node)
        return python_to_ns(_fallback_value(prompt, schema))
    if schema and not validate_schema(
            result if isinstance(result, dict) else {"_": result},
            schema):
        if ketat:
            interp.error(
                "Respons AI tidak memenuhi skema terstruktur", node)
        return python_to_ns(_fallback_value(prompt, schema))
    return python_to_ns(result)


def _fn_status(interp, args, node):
    provider, _base, model, _key = _provider_config({})
    return {
        "tersedia": provider != "offline",
        "penyedia": provider,
        "provider": provider,
        "model": model,
    }


def _fn_validasi(interp, args, node):
    if len(args) < 2:
        interp.error("Akal.validasi(data, skema) butuh 2 argumen", node)
    data = ns_to_python(args[0], interp, node)
    schema = ns_to_python(args[1], interp, node)
    target = data if isinstance(data, dict) else {"_": data}
    return validate_schema(target, schema)


def _fn_ringkas(interp, args, node):
    if not args:
        interp.error("Akal.ringkas(teks) butuh teks", node)
    text = args[0] if isinstance(args[0], str) else str(args[0])
    return ai_tanya(interp, [
        f"Ringkas teks berikut secara singkat:\n{text}",
        {"skema": {"ringkasan": "teks"}},
    ], node)


def _klasifikasi(interp, args, node):
    """Naive Bayes multinomial dengan penghalusan Laplace, tanpa jaringan."""
    from collections import Counter
    from math import log
    import re
    def kata(teks):
        huruf = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
        return re.findall(r"[a-z0-9\x80-\U0010ffff]+", teks.translate(huruf))
    pesan, contoh = args
    if not isinstance(pesan, str) or not isinstance(contoh, list) or not contoh:
        interp.error("klasifikasi membutuhkan pesan dan contoh [label, teks]", node)
    frek, jumlah, kosakata = {}, Counter(), set()
    for item in contoh:
        if not isinstance(item, list) or len(item) != 2 or not all(isinstance(x, str) for x in item):
            interp.error("contoh harus [label, teks]", node)
        label, teks = item
        jumlah[label] += 1
        token = kata(teks)
        frek.setdefault(label, Counter()).update(token)
        kosakata.update(token)
    query = [w for w in kata(pesan) if w in kosakata]
    def skor(k):
        semua = sum(frek[k].values()) + len(kosakata)
        hasil = log(jumlah[k])
        for w in query:
            hasil += log((1 + frek[k][w]) / semua)
        return hasil
    return max(sorted(jumlah), key=skor)


def _lokal(nama):
    # Modul pelatihan hanya dimuat saat benar-benar dipakai.
    def panggil(interp, args, node):
        from .akal_api import jalankan
        return jalankan(nama, interp, args, node)
    return panggil


def akal_members():
    return {
        "latih": (_lokal("latih"), 1, 2),
        "lanjutLatih": (_lokal("lanjutLatih"), 2, 3),
        "vektor": (_lokal("vektor"), 2, 2),
        "kemiripan": (_lokal("kemiripan"), 2, 2),
        "prediksi": (_lokal("prediksi"), 2, 2),
        "evaluasi": (_lokal("evaluasi"), 2, 2),
        "latihBahasa": (_lokal("latihBahasa"), 1, 2),
        "hasilkan": (_lokal("hasilkan"), 2, 3),
        "simpanModel": (_lokal("simpanModel"), 2, 2),
        "muatModel": (_lokal("muatModel"), 1, 1),
        "cari": (_lokal("cari"), 2, 3),
        "agen": (_lokal("agen"), 2, 2),
        "klasifikasi": (_klasifikasi, 2, 2),
        "tanyaAI": (ai_tanya, 1, 2),
        "tanya": (ai_tanya, 1, 2),
        "askAI": (ai_tanya, 1, 2),
        "ringkas": (_fn_ringkas, 1, 1),
        "summarize": (_fn_ringkas, 1, 1),
        "status": (_fn_status, 0, 0),
        "validasi": (_fn_validasi, 2, 2),
        "validate": (_fn_validasi, 2, 2),
    }

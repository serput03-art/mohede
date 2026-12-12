"""Perekam jejak deterministik v2.0 — dasar `mohede rekam`/`putar`.

Format `.mhdtrace` adalah JSON satu objek:
``{"format": "mohede-trace-1", "program": <path>, "events": [...]}``
Setiap event: ``{seq, jenis, baris, kolom, nama, nilai, pesan}``.
``nilai`` disimpan sebagai representasi teks ringkas (dipotong) agar
trace tetap ringan dan mudah ditulis/dibaca manusia.
"""

import json
import threading
from pathlib import Path

from .interpreter import stringify

MAX_EVENTS = 1_000_000
MAX_VALUE_CHARS = 200


class Tracer:
    def __init__(self, program):
        self.program = str(program)
        self.events = []
        self._seq = 0
        self._lock = threading.Lock()

    def record(self, jenis, node=None, nama=None, nilai=None,
               pesan=None):
        with self._lock:
            if len(self.events) >= MAX_EVENTS:
                return
            self._seq += 1
            if nilai is None:
                nilai_repr = None
            elif isinstance(nilai, str):
                nilai_repr = nilai
            else:
                try:
                    nilai_repr = stringify(nilai)
                except Exception:
                    nilai_repr = repr(nilai)
            if isinstance(nilai_repr, str) \
                    and len(nilai_repr) > MAX_VALUE_CHARS:
                nilai_repr = nilai_repr[:MAX_VALUE_CHARS - 3] + "..."
            self.events.append({
                "seq": self._seq,
                "jenis": jenis,
                "baris": getattr(node, "line", None),
                "kolom": getattr(node, "col", None),
                "nama": nama,
                "nilai": nilai_repr,
                "pesan": pesan,
            })

    def save(self, path):
        payload = {
            "format": "mohede-trace-1",
            "program": self.program,
            "events": self.events,
        }
        Path(path).write_text(
            json.dumps(payload, ensure_ascii=False, indent=1),
            encoding="utf-8")
        return len(self.events)


def load_trace(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") \
            != "mohede-trace-1":
        raise ValueError("File bukan .mhdtrace Mohede yang valid")
    return data


def state_at(events, upto_seq):
    """Reconstruksi state variabel dari event sampai ``upto_seq``."""
    state = {}
    for event in events:
        if event.get("seq", 0) > upto_seq:
            break
        if event.get("jenis") == "variabel" and event.get("nama"):
            state[event["nama"]] = event.get("nilai")
    return state


def format_event(event):
    parts = [f"#{event.get('seq')}"]
    if event.get("baris"):
        parts.append(f"baris {event['baris']}")
    parts.append(str(event.get("jenis", "?")))
    if event.get("nama"):
        parts.append(f"{event['nama']} = {event.get('nilai')}")
    elif event.get("pesan"):
        parts.append(str(event["pesan"]))
    elif event.get("nilai") is not None:
        parts.append(str(event["nilai"]))
    return " ".join(parts)

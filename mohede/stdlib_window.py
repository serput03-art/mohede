"""Modul Jendela v2.0 — aplikasi GUI desktop native (tkinter).

Tanpa browser: jendela Windows asli dengan label, tombol, masukan,
dan area teks. Mode headless (opsi ``modeUji`` atau env
``MOHEDE_HEADLESS=1``) mencatat widget tanpa membuka jendela,
sehingga dapat diuji otomatis.
"""

import os

from .nsvalues import ns_method


class _WidgetHandle:
    """Handle widget teks (masukan/area) — nilai bisa dibaca/ditulis."""

    def __init__(self, window, kind, widget=None, text=""):
        self.window = window
        self.kind = kind
        self.widget = widget
        self._text = str(text)

    def __ns_type__(self):
        return "widget"

    def __ns_str__(self):
        return f"<widget {self.kind}>"

    def __ns_members__(self):
        return ["teks", "ambilTeks", "teksAwal", "aturTeks", "setText",
                "nilai", "value"]

    def __ns_get__(self, name):
        if name in ("nilai", "value"):
            return self.get_text()
        if name in self.__ns_members__():
            return ns_method(self, name)
        raise KeyError(name)

    def get_text(self):
        if self.widget is not None:
            try:
                return self.widget.get("1.0", "end").strip("\n") \
                    if self.kind == "area" else self.widget.get()
            except Exception:
                return self._text
        return self._text

    def set_text(self, value):
        self._text = str(value)
        if self.widget is not None:
            try:
                if self.kind == "area":
                    self.widget.delete("1.0", "end")
                    self.widget.insert("1.0", self._text)
                else:
                    self.widget.delete(0, "end")
                    self.widget.insert(0, self._text)
            except Exception:
                pass

    def __ns_call__(self, name, args, interp, node):
        if name in ("teks", "ambilTeks", "teksAwal", "nilai", "value"):
            return self.get_text()
        if name in ("aturTeks", "setText"):
            if not args:
                interp.error("aturTeks(value) butuh nilai", node)
            self.set_text(args[0])
            return self
        interp.error(f"Method widget '{name}' tidak dikenal", node)


class WindowHandle:
    def __init__(self, interp, judul, lebar, tinggi, headless,
                 warna=None):
        self._interp = interp
        self.judul = judul
        self.lebar = int(lebar)
        self.tinggi = int(tinggi)
        self.headless = bool(headless)
        self.warna = warna
        self.widgets = []          # [(jenis, teks)] — mode headless
        self._shown = False
        self._closed = False
        self.root = None
        self._buttons = {}
        if not self.headless:
            import tkinter as tk
            self._tk = tk
            self.root = tk.Tk()
            self.root.title(self.judul)
            self.root.geometry(f"{self.lebar}x{self.tinggi}")
            if warna:
                try:
                    self.root.configure(bg=str(warna))
                except Exception:
                    pass
            self.root.protocol("WM_DELETE_WINDOW", self.close)

    def __ns_type__(self):
        return "jendela"

    def __ns_str__(self):
        return f"<jendela {self.judul}>"

    def __ns_members__(self):
        return ["judul", "lebar", "tinggi", "label", "teksLabel",
                "tombol", "button", "masukan", "input", "area", "areaTeks",
                "tampilkan", "show", "run", "jalankan", "tutup", "close",
                "aturJudul", "widget", "daftarWidget", "picuTombol"]

    def __ns_get__(self, name):
        props = {
            "judul": self.judul, "title": self.judul,
            "lebar": self.lebar, "width": self.lebar,
            "tinggi": self.tinggi, "height": self.tinggi,
        }
        if name in props:
            return props[name]
        if name in self.__ns_members__():
            return ns_method(self, name)
        raise KeyError(name)

    def _check_open(self, interp, node):
        if self._closed:
            interp.error("Jendela sudah ditutup", node)

    def __ns_call__(self, name, args, interp, node):
        if self._closed and name not in ("tutup", "close"):
            self._check_open(interp, node)
        if name in ("label", "teksLabel"):
            teks = str(args[0]) if args else ""
            self.widgets.append(("label", teks))
            if self.root is not None:
                self._tk.Label(self.root, text=teks).pack(padx=8, pady=4)
            return self
        if name in ("tombol", "button"):
            teks = str(args[0]) if args else ""
            callback = args[1] if len(args) > 1 else None
            self.widgets.append(("tombol", teks))
            handle = _WidgetHandle(self, "tombol", text=teks)
            self._buttons[teks] = (callback, node)
            if self.root is not None:
                def _klik(cb=callback, nd=node):
                    if cb is not None:
                        try:
                            interp._call(cb, [], nd)
                        except Exception as exc:
                            import sys as _sys
                            print(f"Error pada klik tombol '{teks}': "
                                  f"{exc}", file=_sys.stderr)
                self._tk.Button(self.root, text=teks,
                                command=_klik).pack(padx=8, pady=4)
            return handle
        if name in ("masukan", "input"):
            awal = str(args[0]) if args else ""
            self.widgets.append(("masukan", awal))
            widget = None
            if self.root is not None:
                widget = self._tk.Entry(self.root)
                if awal:
                    widget.insert(0, awal)
                widget.pack(padx=8, pady=4)
            return _WidgetHandle(self, "masukan", widget, awal)
        if name in ("area", "areaTeks", "textarea"):
            awal = str(args[0]) if args else ""
            self.widgets.append(("area", awal))
            widget = None
            if self.root is not None:
                widget = self._tk.Text(self.root, height=8)
                if awal:
                    widget.insert("1.0", awal)
                widget.pack(padx=8, pady=4, fill="both", expand=True)
            return _WidgetHandle(self, "area", widget, awal)
        if name in ("tampilkan", "show", "run", "jalankan"):
            self._shown = True
            if self.root is not None:
                self.root.mainloop()
            return self
        if name in ("tutup", "close"):
            self._closed = True
            if self.root is not None:
                try:
                    self.root.destroy()
                except Exception:
                    pass
                self.root = None
            return True
        if name == "aturJudul":
            if args:
                self.judul = str(args[0])
                if self.root is not None:
                    self.root.title(self.judul)
            return self
        if name == "daftarWidget":
            return [f"{kind}:{teks}" for kind, teks in self.widgets]
        if name == "picuTombol":
            teks = str(args[0]) if args else ""
            callback, cb_node = self._buttons.get(teks, (None, node))
            if callback is not None:
                return interp._call(callback, [], cb_node)
            return None
        interp.error(f"Method jendela '{name}' tidak dikenal", node)

    def close(self):
        self._closed = True
        if self.root is not None:
            try:
                self.root.destroy()
            except Exception:
                pass
            self.root = None


def _fn_buat(interp, args, node):
    interp.require_capability("antarmuka", node, "membuat jendela")
    judul, lebar, tinggi = "Jendela Mohede", 800, 500
    warna = None
    headless = os.environ.get("MOHEDE_HEADLESS", "").strip().lower() \
        in ("1", "true", "yes")
    if args and isinstance(args[0], dict):
        opts = args[0]
        judul = str(opts.get("judul") or opts.get("title") or judul)
        lebar = opts.get("lebar") or opts.get("width") or lebar
        tinggi = opts.get("tinggi") or opts.get("height") or tinggi
        warna = opts.get("warna") or opts.get("background")
        headless = bool(opts.get("modeUji") or opts.get("headless")
                        or headless)
    else:
        if args and isinstance(args[0], str):
            judul = args[0]
        if len(args) > 1:
            lebar = args[1]
        if len(args) > 2:
            tinggi = args[2]
    if not isinstance(lebar, (int, float)) \
            or not isinstance(tinggi, (int, float)):
        interp.error("Lebar/tinggi jendela harus angka", node)
    try:
        return WindowHandle(interp, judul, int(lebar), int(tinggi),
                            headless, warna)
    except Exception as exc:
        interp.error(
            f"Tidak dapat membuat jendela: {exc}. Gunakan modeUji "
            f"(headless) untuk pengujian tanpa GUI.", node)


def _pesan(interp, args, node):
    interp.require_capability("antarmuka", node, "menampilkan dialog")
    if not all(isinstance(a, str) for a in args):
        interp.error("pesan membutuhkan judul dan isi teks", node)
    if os.environ.get("MOHEDE_HEADLESS") != "1":
        try:
            from tkinter import messagebox
            messagebox.showinfo(*args)
        except Exception as exc:
            interp.error(f"Gagal menampilkan dialog: {exc}", node)
    return True


def _dunia(interp, args, node):
    import json
    import subprocess
    from pathlib import Path
    if len(args) == 4:
        interp.require_capability("antarmuka", node, "menampilkan dunia 3D")
        if not isinstance(args[0], str):
            interp.error("Judul harus berupa teks", node)
    bola, gravitasi, jumlah = args[-3:]
    if (type(bola) not in (int, list) or type(gravitasi) not in (float, int)
            or type(jumlah) is not int):
        interp.error("Periksa bola, gravitasi dan jumlah langkah atau bingkai", node)
    if isinstance(bola, list) and (not 1 <= len(bola) <= 64 or any(
            not isinstance(b, list) or len(b) != 6 or
            any(type(v) not in (int, float) for v in b) for b in bola)):
        interp.error("Gunakan 1..64 bola dengan [x,y,z,vx,vy,vz]", node)
    cli = Path(__file__).resolve().parents[1] / "bin" / ("mohede.exe" if os.name == "nt" else "mohede")
    try:
        p = subprocess.run([cli, "adegan"], input=json.dumps(args, allow_nan=False),
                           capture_output=True, encoding="utf-8", errors="replace")
        if p.returncode:
            interp.error(p.stderr.strip() or "Simulasi 3D gagal", node)
        return json.loads(p.stdout)
    except (OSError, ValueError) as exc:
        interp.error(f"Dunia3D memerlukan CLI native di bin. {exc}", node)


def dunia_members():
    return {"tampilkan": (_dunia, 4, 4), "simulasikan": (_dunia, 3, 3)}


def jendela_members():
    return {
        "pesan": (_pesan, 2, 2),
        "buat": (_fn_buat, 0, 3),
        "create": (_fn_buat, 0, 3),
        "baru": (_fn_buat, 0, 3),
        "window": (_fn_buat, 0, 3),
    }

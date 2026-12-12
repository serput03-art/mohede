"""Pustaka standar Game/Kanvas v2 — engine game 2D tkinter Canvas.

Jendela desktop native via tkinter (standar Python). Untuk pengujian
tanpa GUI tersedia mode headless (``{modeUji: true}`` pada
``Game.buat`` atau env ``MOHEDE_HEADLESS=1``) yang mencatat semua
perintah gambar dan menjalankan callback secara deterministik.
"""

import math
import os
import time

from .nsvalues import _is_function, ns_method

COLORS = {
    "merah": "#e11d48", "red": "#e11d48",
    "biru": "#2563eb", "blue": "#2563eb",
    "hijau": "#16a34a", "green": "#16a34a",
    "kuning": "#eab308", "yellow": "#eab308",
    "hitam": "#111827", "black": "#111827",
    "putih": "#f8fafc", "white": "#f8fafc",
    "ungu": "#7c3aed", "purple": "#7c3aed", "violet": "#7c3aed",
    "jingga": "#ea580c", "oranye": "#ea580c", "orange": "#ea580c",
    "pink": "#ec4899", "merah muda": "#ec4899",
    "abu": "#64748b", "abu-abu": "#64748b", "gray": "#64748b",
    "grey": "#64748b", "cyan": "#06b6d4", "biru muda": "#38bdf8",
    "coklat": "#92400e", "brown": "#92400e",
    "emas": "#f59e0b", "gold": "#f59e0b",
    "lime": "#84cc16",
}

_KEY_ALIASES = {
    "kiri": "left", "left": "left", "arrowleft": "left",
    "panah_kiri": "left", "panahkiri": "left",
    "kanan": "right", "right": "right", "arrowright": "right",
    "panah_kanan": "right", "panahkanan": "right",
    "atas": "up", "up": "up", "arrowup": "up",
    "panah_atas": "up", "panahatas": "up",
    "bawah": "down", "down": "down", "arrowdown": "down",
    "panah_bawah": "down", "panahbawah": "down",
    "spasi": "space", "space": "space", "spacebar": "space",
    "enter": "enter", "return": "enter",
    "esc": "escape", "escape": "escape",
    "hapus": "backspace", "backspace": "backspace",
    "tab": "tab", "shift": "shift", "ctrl": "control",
    "control": "control", "alt": "alt",
}


def normalize_color(value, default="#f8fafc"):
    if value is None:
        return default
    text = str(value).strip()
    return COLORS.get(text.lower(), text)


_ANCHOR_ALIASES = {
    "kiri": "w", "left": "w", "w": "w",
    "tengah": "center", "center": "center",
    "kanan": "e", "right": "e", "e": "e",
    "nw": "nw", "ne": "ne", "sw": "sw", "se": "se", "n": "n", "s": "s",
}


def normalize_anchor(value, default="center"):
    if value is None:
        return default
    return _ANCHOR_ALIASES.get(str(value).strip().lower(), default)


def normalize_key(key):
    text = str(key).strip().lower()
    return _KEY_ALIASES.get(text, text)


def _shape(value):
    if not isinstance(value, dict):
        return None
    def get(*names):
        for name in names:
            if value.get(name) is not None:
                return value[name]
        return None
    x = get("x")
    y = get("y")
    posisi = value.get("posisi")
    if (x is None or y is None) and isinstance(posisi, list) \
            and len(posisi) >= 2:
        x, y = posisi[0], posisi[1]
    return {
        "x": float(x or 0), "y": float(y or 0),
        "w": get("w", "lebar", "width"),
        "h": get("h", "tinggi", "height"),
        "r": get("r", "radius", "jari"),
    }


def cek_tabrakan_values(a, b):
    sa, sb = _shape(a), _shape(b)
    if sa is None or sb is None:
        return False
    a_circle = sa["r"] is not None and sa["w"] is None
    b_circle = sb["r"] is not None and sb["w"] is None
    if a_circle and b_circle:
        dist = math.hypot(sa["x"] - sb["x"], sa["y"] - sb["y"])
        return dist <= float(sa["r"]) + float(sb["r"])
    if a_circle or b_circle:
        circle, rect = (sa, sb) if a_circle else (sb, sa)
        rw, rh = float(rect["w"] or 0), float(rect["h"] or 0)
        cx = min(max(circle["x"], rect["x"]), rect["x"] + rw)
        cy = min(max(circle["y"], rect["y"]), rect["y"] + rh)
        return math.hypot(circle["x"] - cx, circle["y"] - cy) \
            <= float(circle["r"])
    aw, ah = float(sa["w"] or 0), float(sa["h"] or 0)
    bw, bh = float(sb["w"] or 0), float(sb["h"] or 0)
    return (sa["x"] < sb["x"] + bw and sa["x"] + aw > sb["x"]
            and sa["y"] < sb["y"] + bh and sa["y"] + ah > sb["y"])


# =====================================================================
# Backend gambar
# =====================================================================
class HeadlessBackend:
    is_tk = False

    def __init__(self, handle):
        self.handle = handle
        self.commands = []

    def clear(self, color):
        self.commands.append(("bersihkan", color))

    def rect(self, x, y, w, h, color):
        self.commands.append(("kotak", x, y, w, h, color))

    def circle(self, x, y, r, color):
        self.commands.append(("lingkaran", x, y, r, color))

    def text(self, x, y, text, color, size, anchor="center"):
        self.commands.append(("teks", x, y, str(text), color, size, anchor))

    def line(self, x1, y1, x2, y2, color):
        self.commands.append(("garis", x1, y1, x2, y2, color))

    def sprite(self, path, x, y):
        self.commands.append(("sprite", str(path), x, y))

    def close(self):
        pass


class TkBackend:
    is_tk = True

    def __init__(self, handle):
        import tkinter as tk
        self._tk = tk
        self.handle = handle
        self._sprites = {}
        self.root = tk.Tk()
        self.root.title(handle.judul)
        self.canvas = tk.Canvas(self.root, width=handle.lebar_v,
                                height=handle.tinggi_v,
                                bg=handle.bg, highlightthickness=0)
        self.canvas.pack()
        self.canvas.focus_set()
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", handle.close_from_tk)
        self.canvas.bind("<KeyPress>", handle._tk_key_press)
        self.canvas.bind("<KeyRelease>", handle._tk_key_release)
        self.canvas.bind("<ButtonPress-1>", handle._tk_mouse_press)
        self.canvas.bind("<ButtonRelease-1>", handle._tk_mouse_release)
        self.canvas.bind("<Motion>", handle._tk_mouse_move)

    def clear(self, color):
        self.canvas.delete("all")
        self.canvas.configure(bg=color)

    def rect(self, x, y, w, h, color):
        self.canvas.create_rectangle(x, y, x + w, y + h,
                                     fill=color, outline="")

    def circle(self, x, y, r, color):
        self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                fill=color, outline="")

    def text(self, x, y, text, color, size, anchor="center"):
        self.canvas.create_text(x, y, text=str(text), fill=color,
                                anchor=anchor,
                                font=("Segoe UI", int(size)))

    def line(self, x1, y1, x2, y2, color):
        self.canvas.create_line(x1, y1, x2, y2, fill=color, width=2)

    def sprite(self, path, x, y):
        key = str(path)
        if key not in self._sprites:
            self._sprites[key] = self._tk.PhotoImage(file=key)
        self.canvas.create_image(x, y, image=self._sprites[key],
                                 anchor="nw")

    def close(self):
        try:
            self.root.destroy()
        except Exception:
            pass


# =====================================================================
# Handle game yang terlihat dari .mhd
# =====================================================================
_UPDATE_NAMES = {"saatUpdate", "onUpdate", "setOnUpdate", "saatTick",
                 "onTick"}
_DRAW_NAMES = {"saatGambar", "onDraw", "setOnDraw"}
_KEY_NAMES = {"saatTombol", "onKey", "saatTekan", "onKeyPress"}
_CLICK_NAMES = {"saatKlik", "onClick", "saatMouse", "onMouseClick"}
_RUN_NAMES = {"jalankan", "run", "mulai", "start", "play"}
_STEP_NAMES = {"langkah", "step", "updateSatuFrame", "frame"}
_CLOSE_NAMES = {"tutup", "close", "berhenti", "stop"}
_CLEAR_NAMES = {"bersihkan", "clear", "hapusGambar"}
_RECT_NAMES = {"gambarKotak", "drawRect", "rect", "gambarPersegi",
               "kotak"}
_CIRCLE_NAMES = {"gambarLingkaran", "drawCircle", "circle", "lingkaran"}
_TEXT_NAMES = {"gambarTeks", "drawText", "text", "teks", "tulis"}
_LINE_NAMES = {"gambarGaris", "drawLine", "line", "garis"}
_SPRITE_NAMES = {"gambarSprite", "drawSprite", "sprite", "gambarGambar"}
_KEYCHECK_NAMES = {"tombolDitekan", "keyDown", "isKeyDown", "cekTombol"}
_KEYSET_NAMES = {"aturTombolDitekan", "palsukanTekanan", "tekanTombol",
                 "simulateKey", "setKeyDown"}
_COLLIDE_NAMES = {"cekTabrakan", "tabrakan", "collides",
                 "checkCollision", "overlap"}
_SCORE_ADD_NAMES = {"tambahSkor", "addScore", "tambahNilai"}
_SCORE_SET_NAMES = {"aturSkor", "setScore"}
_SCORE_GET_NAMES = {"ambilSkor", "getScore", "skorSekarang"}
_MOUSEPOS_NAMES = {"posisiMouse", "mousePos", "mousePosition",
                   "getMousePos"}
_MOUSEDOWN_NAMES = {"klikMouse", "mouseDitekan", "mousePressed",
                    "isMouseDown", "tombolMouseDitekan"}
_BG_NAMES = {"aturLatar", "setBackground", "background", "latar"}


class GameHandle:
    def __init__(self, judul, lebar, tinggi, headless):
        self.judul = judul
        self.lebar_v = int(lebar)
        self.tinggi_v = int(tinggi)
        self.headless = bool(headless)
        self.bg = "#0f172a"
        self.score = 0
        self.closed = False
        self.frame = 0
        self.pressed = set()
        self.mouse_x = 0
        self.mouse_y = 0
        self.mouse_down = False
        self._update_cb = None
        self._draw_cb = None
        self._key_cb = None
        self._click_cb = None
        self._interp = None
        self._run_error = None
        if self.headless:
            self.backend = HeadlessBackend(self)
        else:
            self.backend = TkBackend(self)

    # -- protokol NS --------------------------------------------------
    def __ns_type__(self):
        return "game"

    def __ns_str__(self):
        return f"<game {self.judul}>"

    def __ns_members__(self):
        return ["judul", "lebar", "tinggi", "skor", "saatUpdate",
                "onUpdate", "saatGambar", "onDraw", "jalankan",
                "gambarKotak", "gambarLingkaran", "gambarTeks",
                "gambarGaris", "gambarSprite", "bersihkan",
                "tombolDitekan", "posisiMouse", "cekTabrakan",
                "tambahSkor", "ambilSkor", "langkah", "tutup"]

    def __ns_get__(self, name):
        props = {
            "judul": self.judul, "title": self.judul,
            "lebar": self.lebar_v, "width": self.lebar_v,
            "tinggi": self.tinggi_v, "height": self.tinggi_v,
            "skor": self.score, "score": self.score,
            "modeUji": self.headless, "headless": self.headless,
            "mouseX": self.mouse_x, "mouseY": self.mouse_y,
            "frame": self.frame,
        }
        if name in props:
            return props[name]
        method_names = (_UPDATE_NAMES | _DRAW_NAMES | _KEY_NAMES
                        | _CLICK_NAMES | _RUN_NAMES | _STEP_NAMES
                        | _CLOSE_NAMES | _CLEAR_NAMES | _RECT_NAMES
                        | _CIRCLE_NAMES | _TEXT_NAMES | _LINE_NAMES
                        | _SPRITE_NAMES | _KEYCHECK_NAMES
                        | _KEYSET_NAMES | _COLLIDE_NAMES
                        | _SCORE_ADD_NAMES | _SCORE_SET_NAMES
                        | _SCORE_GET_NAMES | _MOUSEPOS_NAMES
                        | _MOUSEDOWN_NAMES | _BG_NAMES
                        | {"update", "draw", "aturUkuran", "resize"})
        if name in method_names:
            return ns_method(self, name)
        raise KeyError(name)

    def __ns_set__(self, name, value, interp, node):
        if name in ("skor", "score"):
            if not isinstance(value, (int, float)) \
                    or isinstance(value, bool):
                interp.error("Skor harus angka", node)
            self.score = int(value)
            return
        if name in ("judul", "title") and isinstance(value, str):
            self.judul = value
            return
        interp.error(f"Properti game '{name}' tidak dapat diubah", node)

    # -- util internal -------------------------------------------------
    def _num(self, interp, args, index, node, what="koordinat"):
        if index >= len(args) or not isinstance(
                args[index], (int, float)) or isinstance(args[index],
                                                          bool):
            interp.error(f"{what} harus berupa angka", node)
        return float(args[index])

    def _need(self, interp, args, count, node, what):
        if len(args) < count:
            interp.error(f"{what} butuh minimal {count} argumen", node)

    def _invoke(self, interp, entry, args):
        fn, node = entry
        return interp._call(fn, args, node)

    def _register(self, interp, args, node, what):
        if not args or not _is_function(args[0]):
            interp.error(f"{what} butuh fungsi callback", node)
        return (args[0], node)

    def close_from_tk(self):
        self.closed = True
        self.backend.close()

    def _tk_key_press(self, event):
        key = normalize_key(event.keysym)
        self.pressed.add(key)
        if self._key_cb and self._interp is not None \
                and not self.headless:
            try:
                self._invoke(self._interp, self._key_cb, [key])
            except Exception as exc:  # hentikan loop dengan error ini
                self._run_error = exc
                self.close_from_tk()

    def _tk_key_release(self, event):
        self.pressed.discard(normalize_key(event.keysym))

    def _tk_mouse_press(self, event):
        self.mouse_x, self.mouse_y = event.x, event.y
        self.mouse_down = True
        if self._click_cb and self._interp is not None \
                and not self.headless:
            try:
                self._invoke(self._interp, self._click_cb,
                             [event.x, event.y])
            except Exception as exc:
                self._run_error = exc
                self.close_from_tk()

    def _tk_mouse_release(self, event):
        self.mouse_x, self.mouse_y = event.x, event.y
        self.mouse_down = False

    def _tk_mouse_move(self, event):
        self.mouse_x, self.mouse_y = event.x, event.y

    def _step(self, interp, dt):
        self.frame += 1
        if self._update_cb:
            self._invoke(interp, self._update_cb, [dt])
        if not self.closed:
            self.backend.clear(self.bg)
            if self._draw_cb:
                self._invoke(interp, self._draw_cb, [])

    def _run_engine(self, interp, args, node):
        if self.closed:
            interp.error("Game sudah ditutup", node)
        self._interp = interp
        if self.headless:
            frames = 120
            if args and isinstance(args[0], (int, float)) \
                    and not isinstance(args[0], bool):
                frames = int(args[0])
            print(f"Game '{self.judul}' berjalan dalam mode uji "
                  f"(headless) sebanyak {frames} frame.")
            for _ in range(frames):
                if self.closed:
                    break
                self._step(interp, 1.0 / 60.0)
            return True
        backend = self.backend
        last = [time.monotonic()]

        def tick():
            if self.closed:
                return
            now = time.monotonic()
            dt = min(now - last[0], 0.05)
            last[0] = now
            try:
                self._step(interp, dt)
            except Exception as exc:
                self._run_error = exc
                self.close_from_tk()
                return
            if not self.closed:
                backend.root.after(16, tick)

        backend.root.after(16, tick)
        backend.root.mainloop()
        if self._run_error is not None:
            error, self._run_error = self._run_error, None
            raise error
        return True

    # -- dispatch method ------------------------------------------------
    def __ns_call__(self, name, args, interp, node):
        self._interp = interp
        if name in _UPDATE_NAMES or (
                name == "update" and args and _is_function(args[0])):
            self._update_cb = self._register(
                interp, args, node, "saatUpdate/onUpdate")
            return self
        if name in _DRAW_NAMES or (
                name == "draw" and args and _is_function(args[0])):
            self._draw_cb = self._register(
                interp, args, node, "saatGambar/onDraw")
            return self
        if name in _KEY_NAMES:
            self._key_cb = self._register(interp, args, node,
                                          "saatTombol/onKey")
            return self
        if name in _CLICK_NAMES:
            self._click_cb = self._register(interp, args, node,
                                            "saatKlik/onClick")
            return self
        if name in _RUN_NAMES:
            return self._run_engine(interp, args, node)
        if name in _STEP_NAMES or name == "update":
            dt = 1.0 / 60.0
            if args and isinstance(args[0], (int, float)) \
                    and not isinstance(args[0], bool):
                dt = float(args[0])
            self._step(interp, dt)
            return self
        if name in _CLOSE_NAMES:
            if not self.closed:
                self.closed = True
                self.backend.close()
            return True
        if name in _BG_NAMES:
            if args:
                self.bg = normalize_color(args[0], self.bg)
            if not self.headless:
                self.backend.clear(self.bg)
            return self
        if name in _CLEAR_NAMES:
            warna = self.bg
            if args:
                warna = normalize_color(args[0], self.bg)
                self.bg = warna
            self.backend.clear(warna)
            return self
        if name in _RECT_NAMES:
            self._need(interp, args, 4, node, "gambarKotak(x,y,w,h)")
            warna = normalize_color(args[4]) if len(args) > 4 \
                else "#38bdf8"
            self.backend.rect(
                self._num(interp, args, 0, node, "x"),
                self._num(interp, args, 1, node, "y"),
                self._num(interp, args, 2, node, "w"),
                self._num(interp, args, 3, node, "h"), warna)
            return self
        if name in _CIRCLE_NAMES:
            self._need(interp, args, 3, node,
                       "gambarLingkaran(x,y,r)")
            warna = normalize_color(args[3]) if len(args) > 3 \
                else "#eab308"
            self.backend.circle(
                self._num(interp, args, 0, node, "x"),
                self._num(interp, args, 1, node, "y"),
                self._num(interp, args, 2, node, "r"), warna)
            return self
        if name in _TEXT_NAMES:
            self._need(interp, args, 3, node, "gambarTeks(x,y,teks)")
            warna = normalize_color(args[3]) if len(args) > 3 \
                else "#f8fafc"
            ukuran = args[4] if len(args) > 4 else 16
            rata = normalize_anchor(args[5]) if len(args) > 5 else "center"
            size_val = (float(ukuran)
                        if isinstance(ukuran, (int, float))
                        and not isinstance(ukuran, bool)
                        else 16)
            self.backend.text(
                self._num(interp, args, 0, node, "x"),
                self._num(interp, args, 1, node, "y"),
                args[2], warna, size_val, rata)
            return self
        if name in _LINE_NAMES:
            self._need(interp, args, 4, node, "gambarGaris(x1,y1,x2,y2)")
            warna = normalize_color(args[4]) if len(args) > 4 \
                else "#f8fafc"
            self.backend.line(
                self._num(interp, args, 0, node, "x1"),
                self._num(interp, args, 1, node, "y1"),
                self._num(interp, args, 2, node, "x2"),
                self._num(interp, args, 3, node, "y2"), warna)
            return self
        if name in _SPRITE_NAMES:
            self._need(interp, args, 3, node,
                       'gambarSprite("file.gif", x, y)')
            path = str(args[0])
            if not self.headless and not os.path.exists(path):
                interp.error(f"File sprite tidak ditemukan: '{path}'",
                             node)
            self.backend.sprite(
                path,
                self._num(interp, args, 1, node, "x"),
                self._num(interp, args, 2, node, "y"))
            return self
        if name in _KEYCHECK_NAMES:
            self._need(interp, args, 1, node, "tombolDitekan(kode)")
            return normalize_key(args[0]) in self.pressed
        if name in _KEYSET_NAMES:
            self._need(interp, args, 1, node, "aturTombolDitekan(kode)")
            key = normalize_key(args[0])
            ditekan = args[1] if len(args) > 1 else True
            if ditekan:
                self.pressed.add(key)
            else:
                self.pressed.discard(key)
            return True
        if name in _COLLIDE_NAMES:
            self._need(interp, args, 2, node, "cekTabrakan(a, b)")
            return cek_tabrakan_values(args[0], args[1])
        if name in _SCORE_ADD_NAMES:
            nilai = self._num(interp, args, 0, node, "skor") \
                if args else 1
            self.score += int(nilai)
            return self.score
        if name in _SCORE_SET_NAMES:
            self.score = int(self._num(interp, args, 0, node, "skor"))
            return self.score
        if name in _SCORE_GET_NAMES:
            return self.score
        if name in _MOUSEPOS_NAMES:
            return {"x": self.mouse_x, "y": self.mouse_y}
        if name in _MOUSEDOWN_NAMES:
            return bool(self.mouse_down)
        if name in ("aturUkuran", "resize"):
            self._need(interp, args, 2, node, "aturUkuran(w,h)")
            self.lebar_v = int(self._num(interp, args, 0, node, "w"))
            self.tinggi_v = int(self._num(interp, args, 1, node, "h"))
            if not self.headless:
                self.backend.canvas.configure(
                    width=self.lebar_v, height=self.tinggi_v)
            return self
        interp.error(f"Method game '{name}' tidak dikenal", node)


def _fn_game_buat(interp, args, node):
    judul, lebar, tinggi = "Game Mohede", 800, 600
    headless = (os.environ.get("MOHEDE_HEADLESS") or os.environ.get("MOHEDE_HEADLESS", "")) \
        .strip().lower() in ("1", "true", "yes")
    if args and isinstance(args[0], dict):
        opts = args[0]
        judul = str(opts.get("judul") or opts.get("title")
                    or opts.get("nama") or judul)
        lebar = opts.get("lebar") or opts.get("width") or lebar
        tinggi = opts.get("tinggi") or opts.get("height") or tinggi
        headless = bool(opts.get("modeUji") or opts.get("headless")
                        or opts.get("uji") or headless)
    else:
        if len(args) > 0 and isinstance(args[0], str):
            judul = args[0]
        if len(args) > 1:
            lebar = args[1]
        if len(args) > 2:
            tinggi = args[2]
        if len(args) > 3:  # buat(judul, w, h, headless?)
            headless = bool(args[3]) or headless
    if not isinstance(lebar, (int, float)) \
            or not isinstance(tinggi, (int, float)):
        interp.error("Lebar/tinggi game harus angka", node)
    try:
        return GameHandle(judul, int(lebar), int(tinggi), headless)
    except Exception as exc:
        interp.error(
            f"Tidak dapat membuat jendela game: {exc}. "
            f"Gunakan Game.buat({{modeUji: benar}}) untuk mode headless.",
            node)


def _fn_cek_tabrakan(interp, args, node):
    if len(args) < 2:
        interp.error("cekTabrakan(a, b) butuh 2 objek", node)
    return cek_tabrakan_values(args[0], args[1])


def _fn_warna(interp, args, node):
    if not args:
        interp.error("warna(nama) butuh nama warna", node)
    return normalize_color(args[0])


def game_members():
    return {
        "buat": (_fn_game_buat, 0, 4),
        "create": (_fn_game_buat, 0, 4),
        "baru": (_fn_game_buat, 0, 4),
        "newGame": (_fn_game_buat, 0, 4),
        "cekTabrakan": (_fn_cek_tabrakan, 2, 2),
        "tabrakan": (_fn_cek_tabrakan, 2, 2),
        "collides": (_fn_cek_tabrakan, 2, 2),
        "checkCollision": (_fn_cek_tabrakan, 2, 2),
        "warna": (_fn_warna, 1, 1),
        "color": (_fn_warna, 1, 1),
    }

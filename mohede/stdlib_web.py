"""Pustaka standar Web/UI v2: builder HTML deklaratif + template engine.

Semua fungsi mengembalikan string HTML yang siap dikirim dengan
``res.html(...)`` — tanpa file .html/.js terpisah. Halaman yang dibuat
dengan ``Web.halaman`` menyertakan CSS modern dan runtime JavaScript
kecil yang menangani form & tombol aksi ke route backend (fetch).
"""

import html as _html
import re
from pathlib import Path

from .nsvalues import ns_to_python, plain_text, truthy_plain

_CSS = """
:root{--mhd-bg:#110f14;--mhd-card:#1b171f;--mhd-text:#f6f1e7;--mhd-accent:#f59e0b;--mhd-accent2:#dc2626}
@media (prefers-color-scheme: light){:root{--mhd-bg:#faf5eb;--mhd-card:#ffffff;--mhd-text:#18141a}}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--mhd-bg);color:var(--mhd-text)}
.mhd-header{padding:2.5rem 1rem;text-align:center;background:linear-gradient(120deg,#991b1b,#b45309);color:#fff}
.mhd-header h1{margin:0;font-size:2.2rem}
.mhd-container{max-width:880px;margin:0 auto;padding:1.5rem 1rem 3rem}
.mhd-card{background:var(--mhd-card);border-radius:14px;padding:1.25rem 1.5rem;margin:1rem 0;box-shadow:0 8px 24px rgba(2,6,23,.25)}
.mhd-card h2,.mhd-card h3{margin-top:0}
.mhd-button{display:inline-block;border:0;border-radius:10px;padding:.55rem 1.1rem;background:linear-gradient(120deg,#b91c1c,#d97706);color:#fff;font-weight:600;cursor:pointer;text-decoration:none}
.mhd-button:hover{filter:brightness(1.15)}
.mhd-button.danger{background:linear-gradient(120deg,#dc2626,#b91c1c)}
label{display:block;margin:.7rem 0 .25rem;font-weight:600}
input,select,textarea{width:100%;padding:.55rem .7rem;border-radius:8px;border:1px solid #64748b;background:transparent;color:inherit;font:inherit}
table{width:100%;border-collapse:collapse;margin-top:.5rem}
th,td{text-align:left;padding:.5rem .6rem;border-bottom:1px solid rgba(148,163,184,.35)}
.mhd-muted{opacity:.75}
"""

_BASE_RESET_CSS = (
    "*,*::before,*::after{box-sizing:border-box}"
    "html{scroll-behavior:smooth;-webkit-font-smoothing:antialiased}"
    "body{margin:0}"
    "img,svg,video,canvas{display:block;max-width:100%}"
)

_REVEAL_CSS = """
[data-mhd-reveal]{opacity:0;transform:translate3d(0,28px,0);transition:opacity .55s cubic-bezier(.22,1,.36,1),transform .55s cubic-bezier(.22,1,.36,1)}
[data-mhd-reveal="kiri"]{transform:translate3d(-32px,0,0)}
[data-mhd-reveal="kanan"]{transform:translate3d(32px,0,0)}
[data-mhd-reveal="skala"]{transform:scale(.96)}
[data-mhd-reveal].mhd-terlihat{opacity:1;transform:none}
@media (prefers-reduced-motion: reduce){
  [data-mhd-reveal]{opacity:1!important;transform:none!important;transition:none!important}
}
"""

_REVEAL_JS = """
(function(){
  const els = Array.prototype.slice.call(document.querySelectorAll('[data-mhd-reveal]'));
  if (!els.length) return;
  function show(el) {
    const delay = el.getAttribute('data-mhd-delay');
    if (delay) el.style.transitionDelay = delay;
    el.classList.add('mhd-terlihat');
  }
  function checkVisible() {
    const vh = window.innerHeight || 900;
    els.forEach((el) => {
      if (el.classList.contains('mhd-terlihat')) return;
      const r = el.getBoundingClientRect();
      if (r.top < vh + 80 && r.bottom > -80) show(el);
    });
  }
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          show(entry.target);
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.01, rootMargin: '80px 0px 80px 0px' });
    els.forEach((el) => io.observe(el));
  } else {
    window.addEventListener('scroll', checkVisible, { passive: true });
  }
  checkVisible();
})();
"""

_SMOOTH_SCROLL_JS = """
(function __mhdGulirHalus(){
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  if ('ontouchstart' in window && navigator.maxTouchPoints > 0) return;
  document.documentElement.style.scrollBehavior = 'smooth';
})();
"""

_PANGGUNG_CSS = """
.mhd-panggung{position:relative;--p:0;--p-inv:1;--x1:0%;--x2:0%;--y1:0%;--y2:0%;--y3:0%;--y4:0%;--y5:0%}
.mhd-panggung__sticky{position:sticky;top:0;min-height:100vh;width:100%;overflow:hidden}
"""

_PANGGUNG_JS = """
(function(){
  var stages = Array.prototype.slice.call(document.querySelectorAll('[data-mhd-panggung]'));
  if (!stages.length) return;
  var frame = 0;
  function updateStages() {
    frame = 0;
    var vh = window.innerHeight || 900;
    stages.forEach(function(el) {
      var r = el.getBoundingClientRect();
      if (r.bottom < -vh || r.top > vh * 2) return;
      var span = Math.max(1, r.height - vh);
      var p = Math.min(1, Math.max(0, -r.top / span));
      el.style.setProperty('--p', p.toFixed(4));
      el.style.setProperty('--p-inv', (1 - p).toFixed(4));
      el.style.setProperty('--x1', (p * 100).toFixed(2) + '%');
      el.style.setProperty('--x2', (Math.min(1, p * 1.15) * 100).toFixed(2) + '%');
      el.style.setProperty('--y1', ((1 - p) * 28).toFixed(2) + 'px');
      el.style.setProperty('--y2', ((1 - p) * 8).toFixed(2) + 'px');
      el.style.setProperty('--y3', ((1 - p) * 24).toFixed(2) + 'px');
      el.style.setProperty('--y4', ((1 - p) * 4).toFixed(2) + 'px');
      el.style.setProperty('--y5', ((1 - p) * 22).toFixed(2) + 'px');
    });
  }
  window.addEventListener('scroll', function(){
    if (!frame) frame = requestAnimationFrame(updateStages);
  }, { passive: true });
  window.addEventListener('resize', updateStages);
  updateStages();
})();
"""

_EDITORIAL_RUNTIME_JS = """
(function(){
  var grids = Array.prototype.slice.call(document.querySelectorAll('[data-mhd-grid-vektor]'));
  var cursorEl = document.querySelector('[data-mhd-kursor]');
  var mx = -200, my = -200, cx = -200, cy = -200, tick = 0, raf = 0;
  function resizeGrids() {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    grids.forEach(function(cv) {
      var r = cv.getBoundingClientRect();
      if (r.width < 10 || r.height < 10) return;
      cv.width = Math.floor(r.width * dpr);
      cv.height = Math.floor(r.height * dpr);
      var ctx = cv.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    });
  }
  function hasVisibleGrid() {
    var vh = window.innerHeight || 900;
    for (var i = 0; i < grids.length; i++) {
      var r = grids[i].getBoundingClientRect();
      if (r.bottom >= 0 && r.top <= vh && r.width >= 10 && r.height >= 10) return true;
    }
    return false;
  }
  function loop() {
    raf = 0;
    if (document.hidden) return;
    tick += 0.012;
    if (!hasVisibleGrid()) {
      if (cursorEl && cursorEl.classList.contains('is-visible')) {
        cx += (mx - cx) * 0.2;
        cy += (my - cy) * 0.2;
        cursorEl.style.transform = 'translate3d(' + cx.toFixed(1) + 'px,' + cy.toFixed(1) + 'px,0) translate(-50%,-50%)';
        raf = requestAnimationFrame(loop);
      }
      return;
    }
    grids.forEach(function(cv) {
      var r = cv.getBoundingClientRect();
      if (r.width < 10 || r.height < 10) return;
      var ctx = cv.getContext('2d');
      var w = r.width, h = r.height;
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = cv.getAttribute('data-mhd-grid-vektor') || 'rgba(238,227,209,0.22)';
      ctx.lineWidth = Number(cv.getAttribute('data-mhd-grid-tebal') || 1.15);
      var cols = Number(cv.getAttribute('data-mhd-grid-kolom') || Math.max(12, Math.floor(w / 42)));
      var step = w / cols;
      var bendY = h * 0.56;
      var nx = (mx - r.left) / Math.max(1, w);
      var sway = isNaN(nx) ? 0 : (nx - 0.5) * 18;
      for (var i = -2; i <= cols + 2; i++) {
        var x0 = i * step;
        var wave = Math.sin(tick + i * 0.35) * 5;
        ctx.beginPath();
        ctx.moveTo(x0, 0);
        ctx.lineTo(x0 + 30 + sway + wave, bendY);
        ctx.lineTo(x0 - 16 + sway * 0.6, h);
        ctx.stroke();
      }
    });
    if (cursorEl) {
      cx += (mx - cx) * 0.2;
      cy += (my - cy) * 0.2;
      cursorEl.style.transform = 'translate3d(' + cx.toFixed(1) + 'px,' + cy.toFixed(1) + 'px,0) translate(-50%,-50%)';
    }
    if (grids.length || cursorEl) raf = requestAnimationFrame(loop);
  }
  if (grids.length || cursorEl) {
    document.addEventListener('mousemove', function(e) {
      mx = e.clientX; my = e.clientY;
      if (!raf && !document.hidden) raf = requestAnimationFrame(loop);
      if (!cursorEl) return;
      cursorEl.classList.add('is-visible');
      var z = e.target.closest ? e.target.closest('[data-kursor],[data-cursor]') : null;
      var mode = z ? (z.getAttribute('data-kursor') || z.getAttribute('data-cursor') || '') : '';
      cursorEl.classList.remove('mode-play', 'mode-arrows', 'mode-link');
      if (mode === 'play') { cursorEl.classList.add('mode-play'); cursorEl.textContent = 'PLAY'; }
      else if (mode === 'arrows') { cursorEl.classList.add('mode-arrows'); cursorEl.innerHTML = '&#9666;&nbsp;&#9656;'; }
      else if (mode === 'link') { cursorEl.classList.add('mode-link'); cursorEl.textContent = ''; }
      else { cursorEl.textContent = ''; }
    });
    document.addEventListener('mouseleave', function(){ if (cursorEl) cursorEl.classList.remove('is-visible'); });
    window.addEventListener('resize', resizeGrids);
    window.addEventListener('scroll', function(){
      if (!raf && !document.hidden && hasVisibleGrid()) raf = requestAnimationFrame(loop);
    }, { passive: true });
    resizeGrids();
    if (hasVisibleGrid()) raf = requestAnimationFrame(loop);
    document.addEventListener('visibilitychange', function(){
      if (!document.hidden && !raf) raf = requestAnimationFrame(loop);
    });
  }
})();
"""

_RUNTIME_JS = """
async function __mhdCekResp(resp) {
  if (resp.ok) return true;
  let pesan = 'Permintaan gagal (HTTP ' + resp.status + ')';
  try {
    const j = await resp.json();
    if (j && (j.error || j.detail)) pesan = j.error || j.detail;
  } catch (_) {}
  alert(pesan);
  return false;
}
document.addEventListener('submit', async function (e) {
  const f = e.target.closest ? e.target.closest('[data-mhd-form]') : null;
  if (!f) return;
  e.preventDefault();
  const data = {};
  for (const el of f.elements) {
    if (!el.name) continue;
    if ((el.type === 'checkbox' || el.type === 'radio') && !el.checked) continue;
    let v = el.value;
    if (el.type === 'number' && v !== '') v = Number(v);
    data[el.name] = v;
  }
  const isAsync = f.hasAttribute('data-mhd-async');
  try {
    const resp = await fetch(f.getAttribute('action'), {
      method: (f.getAttribute('method') || 'POST').toUpperCase(),
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    if (isAsync) {
      let body = null;
      try { body = await resp.json(); } catch (_) {}
      const evtName = resp.ok ? 'mhd:form-sukses' : 'mhd:form-galat';
      f.dispatchEvent(new CustomEvent(evtName, {
        bubbles: true,
        detail: { ok: resp.ok, status: resp.status, data: body, form: f }
      }));
      return;
    }
    if (await __mhdCekResp(resp)) location.reload();
  } catch (err) {
    if (isAsync) {
      f.dispatchEvent(new CustomEvent('mhd:form-galat', {
        bubbles: true,
        detail: { ok: false, status: 0, data: { error: String(err) }, form: f }
      }));
      return;
    }
    alert('Tidak dapat menghubungi server: ' + err);
  }
});
document.addEventListener('click', async function (e) {
  const toggleBtn = e.target.closest ? e.target.closest('[data-mhd-toggle]') : null;
  if (toggleBtn) {
    const sel = toggleBtn.getAttribute('data-mhd-toggle');
    const target = sel ? document.querySelector(sel) : null;
    if (target) {
      const open = target.classList.toggle('is-open');
      toggleBtn.classList.toggle('is-open', open);
      target.setAttribute('aria-hidden', open ? 'false' : 'true');
    }
  }
  const tabBtn = e.target.closest ? e.target.closest('[data-mhd-tab]') : null;
  if (tabBtn) {
    const grp = tabBtn.getAttribute('data-mhd-tab');
    const val = tabBtn.getAttribute('data-mhd-nilai') || 'ALL';
    document.querySelectorAll('[data-mhd-tab="' + grp + '"]').forEach(function (t) {
      t.classList.toggle('is-active', t === tabBtn);
    });
    document.querySelectorAll('[data-mhd-panel="' + grp + '"]').forEach(function (p) {
      const pval = p.getAttribute('data-mhd-nilai') || '';
      p.style.display = (val === 'ALL' || pval === val) ? '' : 'none';
    });
  }
  const loadEl = e.target.closest ? e.target.closest('[data-mhd-muat]') : null;
  if (loadEl) {
    const url = loadEl.getAttribute('data-mhd-muat');
    const targetSel = loadEl.getAttribute('data-mhd-target');
    const target = targetSel ? document.querySelector(targetSel) : null;
    if (url && target) {
      try {
        const resp = await fetch(url);
        if (resp.ok) target.innerHTML = await resp.text();
      } catch (_) {}
    }
  }
  const b = e.target.closest ? e.target.closest('[data-mhd-aksi]') : null;
  if (!b) return;
  const method = (b.getAttribute('data-mhd-aksi') || 'GET').toUpperCase();
  const url = b.getAttribute('data-mhd-url');
  if (!url) return;
  if (b.hasAttribute('data-mhd-konfirmasi') &&
      !confirm(b.getAttribute('data-mhd-konfirmasi'))) return;
  try {
    const resp = await fetch(url, { method: method });
    if (await __mhdCekResp(resp)) location.reload();
  } catch (err) { alert('Tidak dapat menghubungi server: ' + err); }
});
function __mhdAktifkanGrup(el) {
  const grp = el.getAttribute('data-mhd-hover-aktif');
  if (!grp) return;
  document.querySelectorAll('[data-mhd-hover-aktif="' + grp + '"]').forEach(function (item) {
    item.classList.toggle('is-active', item === el);
  });
}
document.addEventListener('mouseover', function (e) {
  const el = e.target.closest ? e.target.closest('[data-mhd-hover-aktif]') : null;
  if (el) __mhdAktifkanGrup(el);
});
document.addEventListener('click', function (e) {
  const el = e.target.closest ? e.target.closest('[data-mhd-hover-aktif]') : null;
  if (el) __mhdAktifkanGrup(el);
});
"""

_MISSING = object()


def _text(interp, value, node):
    try:
        plain = ns_to_python(value, interp, node)
    except Exception:
        plain = value
    if plain is None:
        return ""
    return plain_text(plain)


def _esc(interp, value, node):
    return _html.escape(_text(interp, value, node), quote=True)


def _html_of(interp, value, node):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_html_of(interp, v, node) for v in value)
    return _esc(interp, value, node)


def _opts(interp, value, node):
    if value is None:
        return {}
    plain = ns_to_python(value, interp, node)
    return plain if isinstance(plain, dict) else {}


def _attr(name, value):
    return f' {name}="{_html.escape(str(value), quote=True)}"'


# =====================================================================
# Template engine: {{var}} {{{raw}}} {{#each}} {{#if}}
# =====================================================================
_TOKEN_RE = re.compile(r"\{\{\{(.*?)\}\}\}|\{\{(.*?)\}\}", re.S)


def _parse_template(text):
    tokens = []
    pos = 0
    for match in _TOKEN_RE.finditer(text):
        if match.start() > pos:
            tokens.append(("text", text[pos:match.start()]))
        if match.group(1) is not None:
            tokens.append(("raw", match.group(1).strip()))
        else:
            tokens.append(("tag", match.group(2).strip()))
        pos = match.end()
    if pos < len(text):
        tokens.append(("text", text[pos:]))
    state = {"i": 0}

    def parse_until(stops):
        nodes = []
        while state["i"] < len(tokens):
            kind, value = tokens[state["i"]]
            if kind == "text" or kind == "raw":
                nodes.append((kind, value))
                state["i"] += 1
            elif value in stops:
                return nodes, value
            elif value.startswith("#each"):
                path = value[len("#each"):].strip()
                state["i"] += 1
                children, _ = parse_until({"/each"})
                state["i"] += 1  # lewati /each
                nodes.append(("each", path, children))
            elif value.startswith("#if"):
                path = value[len("#if"):].strip()
                state["i"] += 1
                then_nodes, stop = parse_until({"/if", "else"})
                else_nodes = []
                if stop == "else":
                    state["i"] += 1
                    else_nodes, _ = parse_until({"/if"})
                state["i"] += 1  # lewati /if
                nodes.append(("if", path, then_nodes, else_nodes))
            elif value.startswith("/"):
                return nodes, value
            else:
                nodes.append(("var", value))
                state["i"] += 1
        return nodes, None

    nodes, _ = parse_until(set())
    return nodes


def _lookup(path, contexts):
    if path in ("this", "."):
        return contexts[-1][0] if contexts else _MISSING
    if path == "@index":
        for _ctx, idx in reversed(contexts):
            if idx is not None:
                return idx
        return _MISSING
    parts = path.split(".")
    for ctx, _idx in reversed(contexts):
        current = ctx
        ok = True
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                ok = False
                break
        if ok:
            return current
    return _MISSING


def _render_nodes(nodes, contexts):
    out = []
    for node in nodes:
        kind = node[0]
        if kind == "text":
            out.append(node[1])
        elif kind in ("var", "raw"):
            value = _lookup(node[1], contexts)
            if value is _MISSING or value is None:
                text = ""
            else:
                text = plain_text(value)
            out.append(_html.escape(text, quote=True)
                       if kind == "var" else text)
        elif kind == "each":
            value = _lookup(node[1], contexts)
            if isinstance(value, dict):
                items = list(value.keys())
            elif isinstance(value, list):
                items = value
            else:
                items = []
            for idx, item in enumerate(items):
                out.append(_render_nodes(
                    node[2], contexts + [(item, idx)]))
        elif kind == "if":
            value = _lookup(node[1], contexts)
            cond = False if value is _MISSING else truthy_plain(value)
            out.append(_render_nodes(
                node[2] if cond else node[3], contexts))
    return "".join(out)


def render_template(text, data):
    data = data if isinstance(data, dict) else {}
    return _render_nodes(_parse_template(text), [(data, None)])


# =====================================================================
# Utilitas atribut, font Google, dan variabel CSS modern (v3.1)
# =====================================================================
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

_ATTR_ALIAS = {
    "kelas": "class",
    "gaya": "style",
    "judul": "title",
    "untuk": "for",
    "tipe": "type",
    "sumber": "src",
    "tujuan": "href",
    "peran": "role",
    "lebar": "width",
    "tinggi": "height",
    "petunjuk": "placeholder",
    "baris": "rows",
    "kolom": "cols",
    "labelAria": "aria-label",
}

_BOOL_ATTRS = {
    "required", "wajib", "disabled", "nonaktif", "hidden", "tersembunyi",
    "readonly", "checked", "selected", "multiple", "autoplay", "putarOtomatis",
    "loop", "ulang", "muted", "bisu", "playsinline", "controls", "kontrol", "open",
}

_BOOL_ALIAS = {
    "wajib": "required",
    "nonaktif": "disabled",
    "tersembunyi": "hidden",
    "putarOtomatis": "autoplay",
    "ulang": "loop",
    "bisu": "muted",
    "kontrol": "controls",
}


def _format_attrs(attrs, skip=()):
    if not isinstance(attrs, dict):
        return ""
    out = []
    for raw_key, val in attrs.items():
        if val is None or raw_key in skip:
            continue
        key = str(raw_key)
        if key in ("atribut", "attrs") and isinstance(val, dict):
            out.append(_format_attrs(val))
            continue
        if key in _BOOL_ATTRS:
            if truthy_plain(val):
                out.append(" " + _BOOL_ALIAS.get(key, key))
            continue
        html_key = _ATTR_ALIAS.get(key, key)
        if not re.fullmatch(r"[a-zA-Z_:][a-zA-Z0-9_.:-]*", html_key):
            continue
        out.append(_attr(html_key, plain_text(val)))
    return "".join(out)


def _build_google_fonts_tags(fonts):
    if not fonts:
        return ""
    if isinstance(fonts, str):
        fonts = [fonts]
    if not isinstance(fonts, list):
        return ""
    urls = []
    families = []
    for item in fonts:
        text = plain_text(item).strip()
        if not text:
            continue
        if text.startswith("http://") or text.startswith("https://"):
            urls.append(text)
        else:
            families.append(text.replace(" ", "+"))
    tags = []
    if families:
        tags.append('<link rel="preconnect" href="https://fonts.googleapis.com">\n')
        tags.append('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n')
        query = "&".join(f"family={fam}" for fam in families)
        href = f"https://fonts.googleapis.com/css2?{query}&display=swap"
        tags.append(f'<link rel="stylesheet" href="{_html.escape(href, quote=True)}">\n')
    for url in urls:
        tags.append(f'<link rel="stylesheet" href="{_html.escape(url, quote=True)}">\n')
    return "".join(tags)


def _css_vars_block(mapping, selector=":root"):
    if not isinstance(mapping, dict) or not mapping:
        return ""
    decls = []
    for k, v in mapping.items():
        name = str(k).strip()
        if not name:
            continue
        if not name.startswith("--"):
            name = "--" + name
        decls.append(f"{name}:{plain_text(v)}")
    if not decls:
        return ""
    return f"{selector}{{{';'.join(decls)}}}"


# =====================================================================
# Builder functions (dipanggil dari .mhd)
# =====================================================================
def _fn_halaman(interp, args, node):
    judul = _esc(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    gaya = opsi.get("gaya") or opsi.get("style") or opsi.get("css") or ""
    skrip = opsi.get("skrip") or opsi.get("script") or opsi.get("js") or ""
    lang = opsi.get("lang") or opsi.get("bahasa") or "id"
    deskripsi = opsi.get("deskripsi") or opsi.get("description") or ""
    kepala = opsi.get("kepala") or opsi.get("head") or ""
    fonts = opsi.get("font") or opsi.get("fonts") or None
    tema = opsi.get("tema") or opsi.get("variabel") or opsi.get("cssVars")
    tata_letak = str(opsi.get("tataLetak") or opsi.get("layout") or "").lower()
    full_bleed = (
        tata_letak in ("penuh", "full", "kanvas", "polos")
        or truthy_plain(opsi.get("tanpaHeader"))
        or truthy_plain(opsi.get("tanpaTajuk"))
        or truthy_plain(opsi.get("polos"))
        or truthy_plain(opsi.get("kanvas"))
    )
    skip_default_css = (
        truthy_plain(opsi.get("tanpaGayaBawaan"))
        or truthy_plain(opsi.get("polosGaya"))
        or (full_bleed and not truthy_plain(opsi.get("gayaBawaan")))
    )
    animasi_halus = (
        truthy_plain(opsi.get("animasiHalus"))
        or truthy_plain(opsi.get("reveal"))
    )
    gulir_halus = (
        truthy_plain(opsi.get("gulirHalus"))
        or truthy_plain(opsi.get("smoothScroll"))
    )
    has_panggung = "data-mhd-panggung" in isi
    has_editorial = ("data-mhd-grid-vektor" in isi) or ("data-mhd-kursor" in isi)
    tanpa_runtime = truthy_plain(opsi.get("tanpaRuntime"))
    body_kelas = opsi.get("bodyKelas") or opsi.get("bodyClass") or ""

    parts = [
        "<!DOCTYPE html>\n<html lang=\""
        + _html.escape(str(lang), quote=True) + "\">\n<head>\n",
        "<meta charset=\"utf-8\">\n",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n",
    ]
    if deskripsi:
        parts.append(
            f'<meta name="description" content="{_html.escape(plain_text(deskripsi), quote=True)}">\n'
        )
    parts.append(f"<title>{judul}</title>\n")
    font_tags = _build_google_fonts_tags(fonts)
    if font_tags:
        parts.append(font_tags)
    if kepala:
        parts.append(f"{plain_text(kepala)}\n")
    if skip_default_css:
        parts.append(f"<style>{_BASE_RESET_CSS}</style>\n")
    else:
        parts.append(f"<style>{_CSS}</style>\n")
    vars_css = _css_vars_block(tema)
    if vars_css:
        parts.append(f"<style>{vars_css}</style>\n")
    if has_panggung:
        parts.append(f"<style>{_PANGGUNG_CSS}</style>\n")
    if animasi_halus:
        parts.append(f"<style>{_REVEAL_CSS}</style>\n")
    if gaya:
        parts.append(f"<style>{gaya}</style>\n")
    body_attr = _attr("class", body_kelas) if body_kelas else ""
    parts.append(f"</head>\n<body{body_attr}>\n")
    if full_bleed:
        parts.append(f"{isi}\n")
    else:
        parts.append(f'<header class="mhd-header"><h1>{judul}</h1></header>\n')
        parts.append(f'<main class="mhd-container">\n{isi}\n</main>\n')
    if not tanpa_runtime:
        parts.append(f"<script>{_RUNTIME_JS}</script>\n")
    if animasi_halus:
        parts.append(f"<script>{_REVEAL_JS}</script>\n")
    if has_panggung:
        parts.append(f"<script>{_PANGGUNG_JS}</script>\n")
    if has_editorial:
        parts.append(f"<script>{_EDITORIAL_RUNTIME_JS}</script>\n")
    if gulir_halus:
        parts.append(f"<script>{_SMOOTH_SCROLL_JS}</script>\n")
    if skrip:
        parts.append(f"<script>{skrip}</script>\n")
    parts.append("</body>\n</html>")
    return "".join(parts)


def _fn_kartu(interp, args, node):
    judul = _esc(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    kelas = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-card" + (f" {_html.escape(str(kelas), quote=True)}"
                         if kelas else "")
    return (f'<section class="{cls}"><h3>{judul}</h3>'
            f"<div>{isi}</div></section>")


def _fn_tombol(interp, args, node):
    btn_type = "submit"
    cls = "mhd-button"
    extra = ""
    raw_content = False
    if len(args) > 1:
        if isinstance(args[1], str):
            btn_type = "button"
            extra += _attr("onclick", args[1])
        else:
            opsi = _opts(interp, args[1], node)
            raw_content = truthy_plain(opsi.get("raw") or opsi.get("isiMentah"))
            if opsi.get("onclick") is not None:
                btn_type = "button"
            raw_type = opsi.get("tipe") or opsi.get("type")
            if raw_type in ("button", "submit", "reset"):
                btn_type = raw_type
            extra_cls = opsi.get("kelas") or opsi.get("class")
            if extra_cls:
                if truthy_plain(opsi.get("polos")):
                    cls = str(extra_cls)
                else:
                    cls = f"mhd-button {extra_cls}"
            elif truthy_plain(opsi.get("polos")):
                cls = ""
            extra += _format_attrs(
                opsi,
                skip=("tipe", "type", "kelas", "class", "raw",
                      "isiMentah", "polos"),
            )
    teks = _html_of(interp, args[0], node) if raw_content else _esc(interp, args[0], node)
    attrs = _attr("type", btn_type) + (_attr("class", cls) if cls else "") + extra
    return f"<button{attrs}>{teks}</button>"


def _fn_tombol_aksi(interp, args, node):
    teks = _esc(interp, args[0], node)
    method = _text(interp, args[1], node).upper()
    url = _text(interp, args[2], node)
    cls = "mhd-button"
    extra = (_attr("data-mhd-aksi", method)
             + _attr("data-mhd-url", url))
    if len(args) > 3:
        opsi = _opts(interp, args[3], node)
        konfirmasi = opsi.get("konfirmasi") or opsi.get("confirm")
        if konfirmasi:
            extra += _attr("data-mhd-konfirmasi", konfirmasi)
        extra_cls = opsi.get("kelas") or opsi.get("class")
        if extra_cls:
            cls = f"mhd-button {extra_cls}"
    attrs = ' type="button"' + _attr("class", cls) + extra
    return f"<button{attrs}>{teks}</button>"


def _fn_form_aksi(interp, args, node):
    url = _text(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    method = "post"
    extra = ""
    if len(args) > 2:
        opsi = _opts(interp, args[2], node)
        if opsi.get("metode") or opsi.get("method"):
            method = str(opsi.get("metode") or opsi.get("method")).lower()
        if truthy_plain(opsi.get("async") or opsi.get("tanpaMuatUlang")):
            extra += ' data-mhd-async="true"'
        extra += _format_attrs(
            opsi, skip=("metode", "method", "async", "tanpaMuatUlang"))
    attrs = _attr("action", url) + _attr("method", method) + " data-mhd-form" + extra
    return f"<form{attrs}>{isi}</form>"


def _label(nama, label):
    if not label:
        return ""
    return (f'<label for="{_html.escape(str(nama), quote=True)}">'
            f"{_html.escape(str(label), quote=True)}</label>")


def _fn_input(interp, args, node):
    nama = _text(interp, args[0], node)
    label = _text(interp, args[1], node) if len(args) > 1 else ""
    tipe = _text(interp, args[2], node) if len(args) > 2 else "text"
    nilai = ""
    extra = ""
    if len(args) > 3:
        if isinstance(args[3], dict):
            extra = _format_attrs(_opts(interp, args[3], node))
        else:
            nilai = _text(interp, args[3], node)
    if len(args) > 4:
        extra += _format_attrs(_opts(interp, args[4], node))
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", tipe or "text"):
        tipe = "text"
    return (_label(nama, label)
            + f'<input id="{_html.escape(nama, quote=True)}"'
            + _attr("name", nama) + _attr("type", tipe)
            + _attr("value", nilai) + extra + ">")


def _fn_area(interp, args, node):
    nama = _text(interp, args[0], node)
    label = _text(interp, args[1], node) if len(args) > 1 else ""
    nilai = ""
    rows = "3"
    extra = ""
    if len(args) > 2:
        if isinstance(args[2], dict):
            opsi = _opts(interp, args[2], node)
            if opsi.get("baris") or opsi.get("rows"):
                rows = str(opsi.get("baris") or opsi.get("rows"))
            extra = _format_attrs(opsi, skip=("baris", "rows"))
        else:
            nilai = _text(interp, args[2], node)
    if len(args) > 3:
        opsi = _opts(interp, args[3], node)
        if opsi.get("baris") or opsi.get("rows"):
            rows = str(opsi.get("baris") or opsi.get("rows"))
        extra += _format_attrs(opsi, skip=("baris", "rows"))
    return (_label(nama, label)
            + f'<textarea id="{_html.escape(nama, quote=True)}"'
            + _attr("name", nama) + _attr("rows", rows) + extra + ">"
            + _html.escape(nilai, quote=True) + "</textarea>")


def _fn_pilih(interp, args, node):
    nama = _text(interp, args[0], node)
    opsi_list = ns_to_python(args[1], interp, node) \
        if len(args) > 1 else []
    label = _text(interp, args[2], node) if len(args) > 2 else ""
    extra = _format_attrs(_opts(interp, args[3], node)) if len(args) > 3 else ""
    if not isinstance(opsi_list, list):
        opsi_list = []
    out = [_label(nama, label),
           f'<select id="{_html.escape(nama, quote=True)}"'
           + _attr("name", nama) + extra + ">"]
    for item in opsi_list:
        if isinstance(item, dict):
            teks = item.get("teks") or item.get("label") \
                or item.get("text") or ""
            nilai = item.get("nilai") or item.get("value") or teks
        else:
            teks = nilai = item
        out.append("<option" + _attr("value", nilai) + ">"
                   + _html.escape(plain_text(teks), quote=True)
                   + "</option>")
    out.append("</select>")
    return "".join(out)


def _fn_daftar(interp, args, node):
    items = ns_to_python(args[0], interp, node) \
        if args and isinstance(args[0], list) else []
    lis = "".join(
        "<li>" + _html.escape(plain_text(i)
                              if i is not None else "", quote=True)
        + "</li>" for i in items)
    return f"<ul>{lis}</ul>"


def _fn_tabel(interp, args, node):
    headers = ns_to_python(args[0], interp, node) \
        if isinstance(args[0], list) else []
    rows = ns_to_python(args[1], interp, node) \
        if len(args) > 1 and isinstance(args[1], list) else []
    head = "".join("<th>" + _html.escape(plain_text(h), quote=True)
                   + "</th>" for h in headers)
    body = []
    for row in rows:
        cells = row if isinstance(row, list) else [row]
        body.append("<tr>" + "".join(
            "<td>" + _html.escape(plain_text(c), quote=True) + "</td>"
            for c in cells) + "</tr>")
    return (f"<table><thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>")


def _fn_template(interp, args, node):
    teks = _text(interp, args[0], node)
    data = ns_to_python(args[1], interp, node) \
        if len(args) > 1 else {}
    return render_template(teks, data)


def _fn_gaya(interp, args, node):
    return f"<style>{args[0]}</style>"


def _fn_skrip(interp, args, node):
    return f"<script>{args[0]}</script>"


def _fn_elemen(interp, args, node):
    tag = _text(interp, args[0], node).strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]*", tag):
        tag = "div"
    isi = ""
    opsi = {}
    if len(args) == 2:
        if isinstance(args[1], dict):
            opsi = _opts(interp, args[1], node)
        else:
            isi = _html_of(interp, args[1], node)
    elif len(args) >= 3:
        isi = _html_of(interp, args[1], node)
        opsi = _opts(interp, args[2], node)
    attrs = _format_attrs(opsi)
    if tag in _VOID_TAGS:
        return f"<{tag}{attrs}>"
    return f"<{tag}{attrs}>{isi}</{tag}>"


def _fn_bagian(interp, args, node):
    sec_id = _text(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    attrs = _attr("id", sec_id) if sec_id else ""
    if opsi.get("tema"):
        attrs += _attr("data-tema", opsi["tema"])
    if opsi.get("reveal"):
        val = "" if opsi["reveal"] is True else str(opsi["reveal"])
        attrs += _attr("data-mhd-reveal", val)
    attrs += _format_attrs(opsi, skip=("id", "tema", "reveal"))
    return f"<section{attrs}>{isi}</section>"


def _fn_wadah(interp, args, node):
    isi = _html_of(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    attrs = _format_attrs(opsi)
    return f"<div{attrs}>{isi}</div>"


def _fn_grid(interp, args, node):
    kolom = _text(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    gap = opsi.get("jarak") or opsi.get("gap") or "1.5rem"
    if kolom.isdigit():
        cols_css = f"repeat({kolom}, minmax(0, 1fr))"
    else:
        cols_css = kolom
    base_style = f"display:grid;grid-template-columns:{cols_css};gap:{gap}"
    extra_style = opsi.get("gaya") or opsi.get("style") or ""
    full_style = f"{base_style};{extra_style}" if extra_style else base_style
    attrs = _attr("style", full_style) + _format_attrs(
        opsi, skip=("jarak", "gap", "gaya", "style"))
    return f"<div{attrs}>{isi}</div>"


def _fn_baris(interp, args, node):
    isi = _html_of(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    gap = opsi.get("jarak") or opsi.get("gap") or "1rem"
    align = opsi.get("sejajar") or opsi.get("align") or "center"
    justify = opsi.get("rata") or opsi.get("justify") or "flex-start"
    wrap = opsi.get("bungkus") or opsi.get("wrap") or "nowrap"
    arah = opsi.get("arah") or opsi.get("direction") or "row"
    base_style = (
        f"display:flex;flex-direction:{arah};align-items:{align};"
        f"justify-content:{justify};flex-wrap:{wrap};gap:{gap}"
    )
    extra_style = opsi.get("gaya") or opsi.get("style") or ""
    full_style = f"{base_style};{extra_style}" if extra_style else base_style
    attrs = _attr("style", full_style) + _format_attrs(
        opsi,
        skip=("jarak", "gap", "sejajar", "align", "rata", "justify",
              "bungkus", "wrap", "arah", "direction", "gaya", "style"),
    )
    return f"<div{attrs}>{isi}</div>"


def _fn_tautan(interp, args, node):
    href = _text(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    raw_content = truthy_plain(opsi.get("raw") or opsi.get("isiMentah"))
    teks = _html_of(interp, args[0], node) if raw_content else _esc(interp, args[0], node)
    attrs = _attr("href", href) + _format_attrs(
        opsi, skip=("href", "tujuan", "raw", "isiMentah"))
    return f"<a{attrs}>{teks}</a>"


def _fn_navigasi(interp, args, node):
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    if isinstance(args[0], list):
        items = ns_to_python(args[0], interp, node)
        links = []
        for item in items:
            if isinstance(item, dict):
                teks = _html.escape(plain_text(item.get("teks") or item.get("label") or ""), quote=True)
                href = plain_text(item.get("href") or item.get("tujuan") or "#")
                extra = _format_attrs(item, skip=("teks", "label", "href", "tujuan"))
                links.append(f'<a{_attr("href", href)}{extra}>{teks}</a>')
            else:
                links.append(plain_text(item))
        isi = "".join(links)
    else:
        isi = _html_of(interp, args[0], node)
    attrs = _format_attrs(opsi)
    return f"<nav{attrs}>{isi}</nav>"


def _fn_gambar(interp, args, node):
    src = _text(interp, args[0], node)
    alt = _text(interp, args[1], node) if len(args) > 1 else ""
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    loading = opsi.get("loading") or "lazy"
    attrs = (
        _attr("src", src)
        + _attr("alt", alt)
        + _attr("loading", loading)
        + _format_attrs(opsi, skip=("src", "sumber", "alt", "loading"))
    )
    return f"<img{attrs}>"


def _fn_lencana(interp, args, node):
    teks = _esc(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    extra_cls = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-badge" + (f" {extra_cls}" if extra_cls else "")
    attrs = _attr("class", cls) + _format_attrs(opsi, skip=("kelas", "class"))
    return f"<span{attrs}>{teks}</span>"


def _fn_modal(interp, args, node):
    modal_id = _text(interp, args[0], node)
    judul = _esc(interp, args[1], node)
    isi = _html_of(interp, args[2], node)
    opsi = _opts(interp, args[3], node) if len(args) > 3 else {}
    extra_cls = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-modal" + (f" {extra_cls}" if extra_cls else "")
    tutup_label = _html.escape(str(opsi.get("labelTutup") or "Tutup"), quote=True)
    attrs = (
        _attr("id", modal_id)
        + _attr("class", cls)
        + ' role="dialog" aria-modal="true" aria-hidden="true"'
        + _format_attrs(opsi, skip=("id", "kelas", "class", "labelTutup"))
    )
    return (
        f"<div{attrs}>"
        f'<div class="mhd-modal__backdrop" data-modal-tutup="{_html.escape(modal_id, quote=True)}"></div>'
        f'<div class="mhd-modal__panel">'
        f'<div class="mhd-modal__head">'
        f'<h3 class="mhd-modal__title">{judul}</h3>'
        f'<button type="button" class="mhd-modal__close" '
        f'data-modal-tutup="{_html.escape(modal_id, quote=True)}" '
        f'aria-label="{tutup_label}">&times;</button>'
        f"</div>"
        f'<div class="mhd-modal__body">{isi}</div>'
        f"</div></div>"
    )


def _fn_marquee(interp, args, node):
    items = args[0] if isinstance(args[0], list) else [args[0]]
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    extra_cls = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-marquee" + (f" {extra_cls}" if extra_cls else "")
    track_html = "".join(
        f'<div class="mhd-marquee__item">{_html_of(interp, item, node)}</div>'
        for item in items
    )
    attrs = _attr("class", cls) + _format_attrs(opsi, skip=("kelas", "class"))
    return (
        f"<div{attrs}>"
        f'<div class="mhd-marquee__track">{track_html}{track_html}</div>'
        f"</div>"
    )


def _fn_kanvas(interp, args, node):
    cid = _text(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    attrs = (_attr("id", cid) if cid else "") + _format_attrs(opsi, skip=("id",))
    return f"<canvas{attrs}></canvas>"


def _fn_variabel_css(interp, args, node):
    peta = _opts(interp, args[0], node)
    selector = _text(interp, args[1], node) if len(args) > 1 else ":root"
    return _css_vars_block(peta, selector)


def _fn_font_google(interp, args, node):
    fonts = ns_to_python(args[0], interp, node)
    return _build_google_fonts_tags(fonts)


# =====================================================================
# Komponen Modern v3.1 / v3.2 / v3.3 (Video, SVG Inline, Motion, CSS-in-Nusa)
# =====================================================================
def _fn_video(interp, args, node):
    src = _text(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    preload = opsi.get("preload") or "metadata"
    attrs = (
        _attr("src", src)
        + _attr("preload", preload)
        + _format_attrs(opsi, skip=("src", "sumber", "preload"))
    )
    return f"<video{attrs}></video>"


def _fn_svg_inline(interp, args, node):
    raw_path = _text(interp, args[0], node)
    base_dir = interp._current_dir()
    target = Path(raw_path)
    if not target.is_absolute():
        target = base_dir / target
    root = base_dir.resolve()
    try:
        resolved = target.resolve()
    except OSError as exc:
        interp.error(f"Gagal membaca SVG '{raw_path}': {exc}", node)
    if not Path(raw_path).is_absolute() and root != resolved and root not in resolved.parents:
        interp.error(f"Akses SVG di luar direktori proyek ditolak: '{raw_path}'", node)
    if not resolved.is_file():
        interp.error(f"File SVG tidak ditemukan: '{raw_path}'", node)
    return resolved.read_text(encoding="utf-8")


def _fn_panggung_gulir(interp, args, node):
    sec_id = _text(interp, args[0], node)
    isi = _html_of(interp, args[1], node)
    opsi = _opts(interp, args[2], node) if len(args) > 2 else {}
    tinggi = str(opsi.get("tinggi") or opsi.get("height") or "260vh")
    extra_cls = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-panggung" + (f" {extra_cls}" if extra_cls else "")
    extra_style = opsi.get("gaya") or opsi.get("style") or ""
    full_style = f"height:{tinggi}" + (f";{extra_style}" if extra_style else "")
    sticky_cls = "mhd-panggung__sticky"
    if opsi.get("kelasSticky"):
        sticky_cls += f" {opsi['kelasSticky']}"
    attrs = (
        (_attr("id", sec_id) if sec_id else "")
        + _attr("class", cls)
        + _attr("style", full_style)
        + ' data-mhd-panggung="true"'
        + _format_attrs(opsi, skip=("id", "kelas", "class", "tinggi", "height", "gaya", "style", "kelasSticky"))
    )
    return f'<section{attrs}><div class="{_html.escape(sticky_cls, quote=True)}">{isi}</div></section>'


def _fn_fluid(interp, args, node):
    min_v = float(args[0]) if isinstance(args[0], (int, float)) else float(_text(interp, args[0], node))
    max_v = float(args[1]) if isinstance(args[1], (int, float)) else float(_text(interp, args[1], node))
    vw = float(args[2]) if len(args) > 2 else round((max_v - min_v) * 1.45, 2)
    return f"clamp({min_v:g}rem, {vw:g}vw, {max_v:g}rem)"


def _camel_to_kebab(name):
    if name.startswith("--"):
        return name
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


def _compile_css_map(rules, parent_sel=""):
    out = []
    decls = []
    nested = []
    for k, v in rules.items():
        key = str(k).strip()
        if isinstance(v, dict):
            if key.startswith("@"):
                inner = _compile_css_map(v, parent_sel)
                nested.append(f"{key}{{{inner}}}")
            else:
                if parent_sel:
                    sel = key.replace("&", parent_sel) if "&" in key else f"{parent_sel} {key}"
                else:
                    sel = key
                nested.append(_compile_css_map(v, sel))
        else:
            prop = _camel_to_kebab(key)
            decls.append(f"{prop}:{plain_text(v)}")
    if decls and parent_sel:
        out.append(f"{parent_sel}{{{';'.join(decls)}}}")
    out.extend(nested)
    return "".join(out)


def _fn_gaya_peta(interp, args, node):
    peta = _opts(interp, args[0], node)
    return _compile_css_map(peta)


def _fn_grid_vektor(interp, args, node):
    cid = _text(interp, args[0], node)
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    warna = opsi.get("warna") or opsi.get("color") or "rgba(238,227,209,0.25)"
    kolom = opsi.get("kolom") or opsi.get("cols") or ""
    tebal = opsi.get("tebal") or opsi.get("lineWidth") or ""
    extra = _attr("data-mhd-grid-vektor", warna)
    if kolom:
        extra += _attr("data-mhd-grid-kolom", kolom)
    if tebal:
        extra += _attr("data-mhd-grid-tebal", tebal)
    attrs = (
        (_attr("id", cid) if cid else "")
        + extra
        + _format_attrs(opsi, skip=("id", "warna", "color", "kolom", "cols", "tebal", "lineWidth"))
    )
    return f"<canvas{attrs}></canvas>"


def _fn_kursor_kustom(interp, args, node):
    opsi = _opts(interp, args[0], node) if args else {}
    warna = opsi.get("warna") or opsi.get("color") or "#f8a351"
    bentuk = str(opsi.get("bentuk") or opsi.get("shape") or "oktagon").lower()
    extra_cls = opsi.get("kelas") or opsi.get("class") or "mon-cursor"
    clip = (
        "polygon(28% 2%,72% 0%,98% 26%,100% 72%,74% 98%,28% 100%,2% 74%,0% 28%)"
        if bentuk == "oktagon" else "none"
    )
    style = f"--mhd-kursor-warna:{warna};--mhd-kursor-klip:{clip}"
    attrs = (
        _attr("id", opsi.get("id") or "mhd-kursor")
        + _attr("class", extra_cls)
        + _attr("style", style)
        + ' data-mhd-kursor="true" aria-hidden="true"'
    )
    return f"<div{attrs}></div>"


def _fn_akordeon_pita(interp, args, node):
    daftar = ns_to_python(args[0], interp, node) if isinstance(args[0], list) else []
    opsi = _opts(interp, args[1], node) if len(args) > 1 else {}
    grup = str(opsi.get("grup") or "pita-akordeon")
    extra_cls = opsi.get("kelas") or opsi.get("class") or ""
    cls = "mhd-pita-akordeon" + (f" {extra_cls}" if extra_cls else "")
    arrow_big = (
        '<svg class="band-arrow" viewBox="0 0 116 92" fill="currentColor" aria-hidden="true">'
        '<polygon points="2,36 74,34 52,12 66,1 114,44 64,91 50,79 74,56 3,57"/></svg>'
    )
    arrow_sm = (
        '<svg class="cta-arrow" viewBox="0 0 22 18" fill="currentColor" aria-hidden="true">'
        '<polygon points="0,7 14,7 9,2 12,0 22,9 12,18 9,16 14,11 0,11"/></svg>'
    )
    bands_html = []
    for idx, item in enumerate(daftar):
        if not isinstance(item, dict):
            continue
        bid = str(item.get("id") or f"{grup}-{idx}")
        judul = _html.escape(plain_text(item.get("judul") or ""), quote=True)
        judul_penuh = plain_text(item.get("judulPenuh") or judul)
        desc = _html.escape(plain_text(item.get("deskripsi") or ""), quote=True)
        cta = _html.escape(plain_text(item.get("cta") or "SELENGKAPNYA"), quote=True)
        bg = plain_text(item.get("warnaLatar") or "#760000")
        fg = plain_text(item.get("warnaTeks") or "#eee3d1")
        modal_id = plain_text(item.get("modal") or "")
        aktif = " is-active" if truthy_plain(item.get("aktif")) else ""
        modal_attr = _attr("data-modal-buka", modal_id) if modal_id else ""
        bands_html.append(
            f'<div id="{_html.escape(bid, quote=True)}" class="band-item{aktif}" '
            f'style="background:{_html.escape(bg, quote=True)};color:{_html.escape(fg, quote=True)}" '
            f'data-mhd-hover-aktif="{_html.escape(grup, quote=True)}" data-kursor="arrows">'
            f'<div class="band-collapsed"><h2 class="band-title">{judul}</h2>{arrow_big}</div>'
            f'<div class="band-expanded">'
            f'<div class="band-expanded__top">{arrow_big}<h2 class="band-title">{judul_penuh}</h2></div>'
            f'<div class="band-expanded__bottom"><p class="band-desc">{desc}</p>'
            f'<button type="button" class="rect-bt rect-bt--black"{modal_attr} data-kursor="link">'
            f'<span>{cta}</span>{arrow_sm}</button></div>'
            f"</div></div>"
        )
    attrs = _attr("class", cls) + _format_attrs(opsi, skip=("grup", "kelas", "class"))
    return f'<div{attrs}>{"".join(bands_html)}</div>'


def _fn_potong_organik(interp, args, node):
    clip_id = _text(interp, args[0], node)
    bentuk = _text(interp, args[1], node).lower() if len(args) > 1 else "sidebar"
    paths = {
        "sidebar": "M0,0 L1,0.004 L0.98,0.24 L1,0.52 L0.975,0.78 L1,1 L0.02,0.996 L0,0.70 L0.02,0.35 Z",
        "oktagon": "M0.28,0.02 L0.72,0 L0.98,0.26 L1,0.72 L0.74,0.98 L0.28,1 L0.02,0.74 L0,0.28 Z",
        "bergerigi": "M0,0.05 L0.24,0.01 L0.51,0.045 L0.77,0.005 L1,0.04 L1,1 L0,1 Z",
    }
    d = paths.get(bentuk, paths["sidebar"])
    return (
        '<svg width="0" height="0" style="position:absolute;pointer-events:none" aria-hidden="true">'
        f'<defs><clipPath id="{_html.escape(clip_id, quote=True)}" clipPathUnits="objectBoundingBox">'
        f'<path d="{d}"/></clipPath></defs></svg>'
    )


def _teks_aman(interp, args, node):
    if not isinstance(args[0], str):
        interp.error("teksAman membutuhkan teks", node)
    return _html.escape(args[0])


def _dokumen(interp, args, node):
    judul = _teks_aman(interp, args, node)
    if not isinstance(args[1], str):
        interp.error("isi dokumen harus teks HTML", node)
    return ('<!doctype html><html lang="id"><meta charset="utf-8"><title>'
            + judul + "</title><body>" + args[1] + "</body></html>")


def web_members():
    return {
        "teksAman": (_teks_aman, 1, 1),
        "dokumen": (_dokumen, 2, 2),
        "halaman": (_fn_halaman, 2, 3),
        "page": (_fn_halaman, 2, 3),
        "kartu": (_fn_kartu, 2, 3),
        "card": (_fn_kartu, 2, 3),
        "tombol": (_fn_tombol, 1, 2),
        "button": (_fn_tombol, 1, 2),
        "tombolAksi": (_fn_tombol_aksi, 3, 4),
        "actionButton": (_fn_tombol_aksi, 3, 4),
        "formAksi": (_fn_form_aksi, 2, 3),
        "form": (_fn_form_aksi, 2, 3),
        "input": (_fn_input, 1, 5),
        "masukan": (_fn_input, 1, 5),
        "areaTeks": (_fn_area, 1, 4),
        "textarea": (_fn_area, 1, 4),
        "pilih": (_fn_pilih, 1, 4),
        "select": (_fn_pilih, 1, 4),
        "daftar": (_fn_daftar, 1, 1),
        "list": (_fn_daftar, 1, 1),
        "tabel": (_fn_tabel, 2, 2),
        "table": (_fn_tabel, 2, 2),
        "template": (_fn_template, 1, 2),
        "templat": (_fn_template, 1, 2),
        "gayaKustom": (_fn_gaya, 1, 1),
        "customStyle": (_fn_gaya, 1, 1),
        "skripKustom": (_fn_skrip, 1, 1),
        "customScript": (_fn_skrip, 1, 1),
        "elemen": (_fn_elemen, 1, 3),
        "tag": (_fn_elemen, 1, 3),
        "bagian": (_fn_bagian, 2, 3),
        "section": (_fn_bagian, 2, 3),
        "wadah": (_fn_wadah, 1, 2),
        "container": (_fn_wadah, 1, 2),
        "grid": (_fn_grid, 2, 3),
        "baris": (_fn_baris, 1, 2),
        "flex": (_fn_baris, 1, 2),
        "navigasi": (_fn_navigasi, 1, 2),
        "nav": (_fn_navigasi, 1, 2),
        "tautan": (_fn_tautan, 2, 3),
        "link": (_fn_tautan, 2, 3),
        "gambar": (_fn_gambar, 1, 3),
        "image": (_fn_gambar, 1, 3),
        "lencana": (_fn_lencana, 1, 2),
        "badge": (_fn_lencana, 1, 2),
        "modal": (_fn_modal, 3, 4),
        "dialog": (_fn_modal, 3, 4),
        "marquee": (_fn_marquee, 1, 2),
        "pitaBerjalan": (_fn_marquee, 1, 2),
        "kanvas": (_fn_kanvas, 1, 2),
        "canvas": (_fn_kanvas, 1, 2),
        "variabelCSS": (_fn_variabel_css, 1, 2),
        "cssVars": (_fn_variabel_css, 1, 2),
        "fontGoogle": (_fn_font_google, 1, 1),
        "googleFonts": (_fn_font_google, 1, 1),
        # v3.1 / v3.2 / v3.3
        "video": (_fn_video, 1, 2),
        "svgInline": (_fn_svg_inline, 1, 1),
        "panggungGulir": (_fn_panggung_gulir, 2, 3),
        "scrollStage": (_fn_panggung_gulir, 2, 3),
        "fluid": (_fn_fluid, 2, 3),
        "gayaPeta": (_fn_gaya_peta, 1, 1),
        "cssMap": (_fn_gaya_peta, 1, 1),
        "gridVektor": (_fn_grid_vektor, 1, 2),
        "vectorGrid": (_fn_grid_vektor, 1, 2),
        "kursorKustom": (_fn_kursor_kustom, 0, 1),
        "customCursor": (_fn_kursor_kustom, 0, 1),
        "akordeonPita": (_fn_akordeon_pita, 1, 2),
        "bandAccordion": (_fn_akordeon_pita, 1, 2),
        "potongOrganik": (_fn_potong_organik, 1, 2),
        "organicClip": (_fn_potong_organik, 1, 2),
    }

#!/usr/bin/env python3
"""Vertical (1080x1920) finance explainer engine: Python + Pillow + ffmpeg, no browser.

usage (from the project folder that holds timing.json and audio/):
  python3 engine.py storyboard.py preview          # keyframes -> stills/ + stills/sheet.jpg
  python3 engine.py storyboard.py render [--only 0 3] [--music music.mp3] [--out final.mp4]
  python3 engine.py storyboard.py check            # keyword lookups, timing, sfx count; no drawing

The storyboard is a Python file with `from engine import *` and `def build(P): ...`.
See references/engine-api.md for every element and parameter.
"""
import json, math, os, random, re, subprocess, sys, shutil, glob, importlib.util
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")

# ------------------------------------------------------------------ safe zones (screen px)
SAFE_TOP = 230          # status bar + platform search / top title
CAPTION_Y = 1400        # baseline of the last caption line
SAFE_BOTTOM = 1480      # below this: platform description, buttons -> keep empty
SAFE_RIGHT = 930        # right rail (like / comment icons) from y 900 to 1600
CONTENT_TOP, CONTENT_BOTTOM = 250, 1220   # graphics live here; captions sit below
CONTENT_CY = (CONTENT_TOP + CONTENT_BOTTOM) // 2   # cam(x, y) puts world (x, y) at screen (540, 735)

# ------------------------------------------------------------------ fonts
def _find(paths):
    for p in paths:
        for q in glob.glob(p):
            return q
    return None

FONT_CACHE = os.path.expanduser("~/.cache/fse-fonts")
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONT_URLS = {"Bebas.ttf": GF + "bebasneue/BebasNeue-Regular.ttf", "DDINCond.ttf": GF + "oswald/Oswald%5Bwght%5D.ttf",
             "Quicksand.ttf": GF + "quicksand/Quicksand%5Bwght%5D.ttf", "NotoSansSC.ttf": GF + "notosanssc/NotoSansSC%5Bwght%5D.ttf"}

def _fetch(name):
    """bundled asset -> cache -> download (OFL fonts from google/fonts on GitHub)"""
    for p in (os.path.join(ASSETS, "fonts", name), os.path.join(FONT_CACHE, name)):
        if os.path.exists(p): return p
    url = FONT_URLS.get(name)
    if not url: return None
    os.makedirs(FONT_CACHE, exist_ok=True); p = os.path.join(FONT_CACHE, name)
    if os.system(f'curl -sfL -m 300 -o "{p}" "{url}"') == 0 and os.path.getsize(p) > 1000: return p
    return None

NOTO_BLACK = _find(["/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", "/usr/share/fonts/**/NotoSansCJK-Black.ttc"])
NOTO_BOLD = _find(["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/**/NotoSansCJK-Bold.ttc"]) or NOTO_BLACK
NOTO_MED = _find(["/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", "/usr/share/fonts/**/NotoSansCJK-Medium.ttc"]) or NOTO_BOLD
YOUSHE = _find([os.path.join(ASSETS, "fonts", "YouShe.ttf"), os.path.join(FONT_CACHE, "YouShe.ttf"), "fonts/YouShe.ttf"])
if NOTO_BLACK:
    CJK = {"heavy": (NOTO_BLACK, 2, None), "bold": (NOTO_BOLD, 2, None), "body": (NOTO_MED, 2, None)}
else:   # no system Noto CJK: variable Noto Sans SC at three weights
    _sc = _fetch("NotoSansSC.ttf")
    CJK = {"heavy": (_sc, 0, b"Black"), "bold": (_sc, 0, b"Bold"), "body": (_sc, 0, b"Medium")}
FONT_FILES = {
    "title": (YOUSHE, 0, None) if YOUSHE else CJK["heavy"], **CJK,
    "num": (_fetch("Bebas.ttf"), 0, None), "din": (_fetch("DDINCond.ttf"), 0, b"Bold"), "en": (_fetch("Quicksand.ttf"), 0, b"Bold"),
}
for _k, _v in list(FONT_FILES.items()):
    if not _v[0]: FONT_FILES[_k] = CJK["heavy"]          # last resort: CJK black for everything
_fc = {}
def font(role, size):
    size = max(6, int(round(size)))
    k = (role, size)
    if k not in _fc:
        path, idx, var = FONT_FILES.get(role, FONT_FILES["body"])
        try: fnt = ImageFont.truetype(path, size, index=idx)
        except OSError: fnt = ImageFont.truetype(path, size)
        if var:
            try: fnt.set_variation_by_name(var)
            except Exception: pass
        _fc[k] = fnt
    return _fc[k]

# ------------------------------------------------------------------ colour + easing
THEMES = {
    "dark": dict(bg=(27, 26, 32), ink=(246, 244, 236), sub=(165, 162, 176), card=(20, 26, 46), edge=(217, 220, 160),
                 lit=(246, 240, 220), litink=(27, 26, 32), tag=(227, 236, 152), mark=(255, 226, 77),
                 blocks=[(63, 138, 134), (139, 154, 60), (91, 106, 158), (74, 120, 200)], grad="lime"),
    "paper": dict(bg=(244, 244, 241), ink=(27, 26, 32), sub=(105, 104, 112), card=(255, 255, 255), edge=(27, 26, 32),
                  lit=(255, 248, 205), litink=(27, 26, 32), tag=(227, 236, 152), mark=(255, 240, 106),
                  blocks=None, grad="ink"),
}
GRADS = {"lime": ((253, 254, 232), (217, 228, 126)), "gold": ((255, 238, 176), (240, 178, 50)),
         "red": ((255, 196, 186), (236, 78, 68)), "mint": ((224, 255, 238), (60, 196, 136)),
         "white": ((255, 255, 255), (214, 216, 228)), "sky": ((226, 240, 255), (96, 156, 240)),
         "ink": ((60, 60, 72), (20, 20, 26))}
RED, GREEN, BLUE, GOLD, YELLOW = (238, 86, 74), (52, 190, 128), (96, 150, 240), (240, 178, 50), (255, 226, 77)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def back(k):
    k = clamp(k); c1 = 1.7; c3 = c1 + 1
    return 1 + c3 * (k - 1) ** 3 + c1 * (k - 1) ** 2
def mix(a, b, k): return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))

# ------------------------------------------------------------------ frame context
class Frame:
    def __init__(self, im, theme, t, cam):
        self.im, self.d, self.th, self.t = im, ImageDraw.Draw(im), THEMES[theme], t
        self.cx, self.cy, self.s = cam
    def P(self, x, y, fixed=False):
        if fixed: return (x, y)
        return ((x - self.cx) * self.s + W / 2, (y - self.cy) * self.s + CONTENT_CY)
    def S(self, v, fixed=False): return v if fixed else v * self.s
    def c(self, col, vis, over=None):
        if isinstance(col, str): col = self.th[col]
        return mix(over or self.th["bg"], col, vis)

def text_draw(f, xy, s, size, col, role="title", anchor="mm", stroke=0, stroke_col=(0, 0, 0)):
    f.d.text(xy, s, font=font(role, size), fill=col, anchor=anchor,
             stroke_width=int(stroke), stroke_fill=stroke_col)

_gc = {}
def grad_text(f, xy, s, size, grad, vis, role="num", anchor="mm", glow=True, stroke=0):
    size = int(round(size))
    if size < 6 or vis <= 0: return
    key = (s, size, grad, role, anchor, glow, stroke)
    if key not in _gc:
        fn = font(role, size)
        l, t, r, b = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), s, font=fn, anchor="lt")
        pad = int(size * 0.25) + 4
        m = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
        ImageDraw.Draw(m).text((pad - l, pad - t), s, font=fn, fill=255, anchor="lt", stroke_width=stroke, stroke_fill=255)
        c0, c1 = GRADS[grad]
        h = m.height; g = np.zeros((h, m.width, 3), np.float32)
        for i in range(3): g[:, :, i] = np.linspace(c0[i], c1[i], h)[:, None]
        gl = m.filter(ImageFilter.GaussianBlur(max(2, size * 0.06))) if glow else None
        _gc[key] = (m, g, gl, pad, (l, t, r, b))
        if len(_gc) > 400: _gc.pop(next(iter(_gc)))
    m, g, gl, pad, (l, t, r, b) = _gc[key]
    tw, th_ = r - l, b - t
    ax = {"l": 0, "m": tw / 2, "r": tw}[anchor[0]]; ay = {"t": 0, "m": th_ / 2, "b": th_, "s": th_}[anchor[1]]
    x0, y0 = int(xy[0] - ax - pad), int(xy[1] - ay - pad)
    bg = np.array(f.th["bg"], np.float32)
    if gl is not None:
        gc = mix(f.th["bg"], GRADS[grad][1], 1.0)
        f.im.paste(Image.new("RGB", gl.size, gc), (x0, y0), gl.point(lambda v: int(v * 0.55 * vis)))
    img = Image.fromarray((bg + (g - bg) * vis).clip(0, 255).astype(np.uint8))
    f.im.paste(img, (x0, y0), m)

# ------------------------------------------------------------------ elements
class El:
    kind = "el"; default_sfx = None
    def __init__(self, t=0.0, id=None, enter="up", dur=0.45, until=None, sfx="auto", fixed=False):
        self.t, self.id, self.enter, self.dur, self.until, self.fixed = t, id, enter, dur, until, fixed
        self.sfx = self.default_sfx if sfx == "auto" else sfx
    def xf(self, a):
        """entrance offset (dx, dy, scale) in world units"""
        e = self.enter
        if e == "up": return 0, (1 - back(a)) * 90, 1
        if e == "down": return 0, -(1 - back(a)) * 90, 1
        if e == "left": return -(1 - back(a)) * 160, 0, 1
        if e == "right": return (1 - back(a)) * 160, 0, 1
        if e == "slam": return 0, 0, 1 + 0.55 * (1 - ease(a))
        if e == "pop": return 0, 0, max(0.02, back(a))
        return 0, 0, 1
    def fade(self, a):
        return 1.0 if self.enter in ("draw", "none") else clamp(a / 0.35)
    def draw(self, f, a, vis, spot): pass

class Text(El):
    kind = "text"
    def __init__(self, x, y, s, size=60, col="ink", role="title", anchor="mm", stroke=0, mark=None, grad=None, **k):
        super().__init__(**k); self.x, self.y, self.s, self.size, self.col, self.role = x, y, s, size, col, role
        self.anchor, self.stroke, self.mark, self.grad = anchor, stroke, mark, grad
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a); P = f.P(self.x + dx, self.y + dy, self.fixed); sz = f.S(self.size * sc, self.fixed)
        if self.mark:
            fn = font(self.role, sz); l, t_, r, b = f.d.textbbox(P, self.s, font=fn, anchor=self.anchor)
            k = ease((f.t - self.t - 0.1) / 0.4) if self.enter != "none" else 1
            mc = self.mark if isinstance(self.mark, tuple) else f.th["mark"]
            dark_mark = f.th is THEMES["dark"]
            top_ = t_ - sz * 0.1 if dark_mark else t_ + (b - t_) * 0.45
            if k > 0: f.d.rectangle((l - sz * 0.12, top_, l - sz * 0.12 + (r - l + sz * 0.24) * k, b + sz * 0.08), fill=f.c(mc, vis))
        if self.grad:
            grad_text(f, P, self.s, sz, self.grad, vis, role=self.role, anchor=self.anchor)
        else:
            colr = (27, 26, 32) if (self.mark and f.th is THEMES["dark"]) else self.col
            text_draw(f, P, self.s, sz, f.c(colr, vis), self.role, self.anchor,
                      f.S(self.stroke, self.fixed), f.c((0, 0, 0), vis) if self.stroke else (0, 0, 0))

class Num(El):
    """Big number, gradient + glow. value=float with fmt counts up; or text='...'."""
    kind = "num"; default_sfx = "pop"
    def __init__(self, x, y, value=None, text=None, fmt="{:,.0f}", size=260, grad=None, role="num", count=0.8, start=0, anchor="mm", money=False, **k):
        k.setdefault("enter", "slam"); super().__init__(**k)
        self.x, self.y, self.value, self.text, self.fmt, self.size, self.grad = x, y, value, text, fmt, size, grad
        self.role, self.count, self.start, self.anchor = role, count, start, anchor
        if money and self.sfx == "pop": self.sfx = "kaching"
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a)
        if self.text is not None: s = self.text
        else:
            k = ease((f.t - self.t) / self.count) if self.count else 1
            s = self.fmt.format(self.start + (self.value - self.start) * k)
        grad_text(f, f.P(self.x + dx, self.y + dy, self.fixed), s, f.S(self.size * sc, self.fixed),
                  self.grad or f.th["grad"], vis, role=self.role, anchor=self.anchor)

class Card(El):
    """Rounded card. style: navy (dark data card, gold hairline) | white | cream. Spotlit -> cream."""
    kind = "card"; default_sfx = "swish"
    def __init__(self, box, title="", body="", style=None, tsize=64, bsize=38, tcol=None, align="c", icon=None, r=34, **k):
        super().__init__(**k); self.box, self.title, self.body, self.style = box, title, body, style
        self.tsize, self.bsize, self.tcol, self.align, self.icon, self.r = tsize, bsize, tcol, align, icon, r
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a); x0, y0, x1, y1 = self.box
        cx, cy = (x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy; hw, hh = (x1 - x0) / 2 * sc, (y1 - y0) / 2 * sc
        p0 = f.P(cx - hw, cy - hh, self.fixed); p1 = f.P(cx + hw, cy + hh, self.fixed)
        style = self.style or ("navy" if f.th is THEMES["dark"] else "white")
        fill, line, ink, sub = {"navy": (f.th["card"] if f.th is THEMES["dark"] else (20, 26, 46), (217, 220, 160), (246, 244, 236), (170, 168, 182)),
                                "white": ((255, 255, 255), (27, 26, 32), (27, 26, 32), (105, 104, 112)),
                                "cream": ((246, 240, 220), (27, 26, 32), (27, 26, 32), (95, 92, 90))}[style]
        if spot: fill, line, ink, sub = (246, 240, 220), (27, 26, 32), (27, 26, 32), (95, 92, 90)
        r = f.S(self.r, self.fixed); sh = f.S(14, self.fixed)
        f.d.rounded_rectangle((p0[0] + sh, p0[1] + sh, p1[0] + sh, p1[1] + sh), r, fill=f.c(mix(f.th["bg"], (0, 0, 0), 0.35), vis))
        f.d.rounded_rectangle((*p0, *p1), r, fill=f.c(fill, vis), outline=f.c(line, vis), width=max(2, int(f.S(3, self.fixed))))
        ox = {"c": (p0[0] + p1[0]) / 2, "l": p0[0] + f.S(56, self.fixed)}[self.align]; anc = "mm" if self.align == "c" else "lm"
        midy = (p0[1] + p1[1]) / 2; tcol = self.tcol or ink
        if self.icon:
            self.icon(f, p0, p1, vis, spot)
        if self.title and self.body:
            text_draw(f, (ox, midy - f.S(self.bsize * 0.75, self.fixed)), self.title, f.S(self.tsize * sc, self.fixed), f.c(tcol, vis), "title", anc)
            text_draw(f, (ox, midy + f.S(self.tsize * 0.62, self.fixed)), self.body, f.S(self.bsize * sc, self.fixed), f.c(sub, vis), "body", anc)
        elif self.title:
            text_draw(f, (ox, midy), self.title, f.S(self.tsize * sc, self.fixed), f.c(tcol, vis), "title", anc)

class Tag(El):
    """Lemon label. Max 2 visible per frame."""
    kind = "tag"; default_sfx = "pop"
    def __init__(self, x, y, s, size=42, col=None, **k):
        k.setdefault("enter", "pop"); super().__init__(**k); self.x, self.y, self.s, self.size, self.col = x, y, s, size, col
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a); P = f.P(self.x + dx, self.y + dy, self.fixed); sz = f.S(self.size * sc, self.fixed)
        fn = font("heavy", sz); l, t, r, b = f.d.textbbox(P, self.s, font=fn, anchor="mm")
        px, py = sz * 0.45, sz * 0.28
        f.d.rounded_rectangle((l - px, t - py, r + px, b + py), sz * 0.25, fill=f.c(self.col or f.th["tag"], vis))
        f.d.text(P, self.s, font=fn, fill=f.c((27, 26, 32), vis), anchor="mm")

class Paper(El):
    """White document page with marker highlights: marks=[(line_idx, t, c0, c1)] char range (c1=None: to end)."""
    kind = "paper"; default_sfx = "whoosh"
    def __init__(self, box, lines, size=46, head=None, marks=(), lh=1.75, **k):
        super().__init__(**k); self.box, self.lines, self.size, self.head, self.marks, self.lh = box, lines, size, head, marks, lh
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a); x0, y0, x1, y1 = self.box
        p0 = f.P(x0 + dx, y0 + dy, self.fixed); p1 = f.P(x1 + dx, y1 + dy, self.fixed); S = lambda v: f.S(v, self.fixed)
        f.d.rectangle((p0[0] + S(16), p0[1] + S(20), p1[0] + S(16), p1[1] + S(20)), fill=f.c(mix(f.th["bg"], (0, 0, 0), 0.18), vis))
        f.d.rectangle((*p0, *p1), fill=f.c((252, 252, 249), vis))
        y = p0[1] + S(80); xl = p0[0] + S(70)
        if self.head:
            text_draw(f, (xl, y), self.head, S(self.size * 1.25), f.c((27, 26, 32), vis), "title", "lm")
            f.d.line((xl, y + S(self.size * 0.95), p1[0] - S(70), y + S(self.size * 0.95)), fill=f.c((27, 26, 32), vis), width=max(2, int(S(4))))
            y += S(self.size * 2.1)
        fn = font("body", S(self.size))
        for i, ln in enumerate(self.lines):
            for (li, mt, c0, c1) in self.marks:
                if li != i or f.t < mt: continue
                k = ease((f.t - mt) / 0.45)
                pre = f.d.textlength(ln[:c0], font=fn); seg = f.d.textlength(ln[c0:c1] if c1 else ln[c0:], font=fn)
                f.d.rectangle((xl + pre - S(6), y - S(self.size * 0.45), xl + pre - S(6) + (seg + S(12)) * k, y + S(self.size * 0.55)),
                              fill=f.c(THEMES["paper"]["mark"], vis))
            f.d.text((xl, y), ln, font=fn, fill=f.c((40, 40, 48), vis), anchor="lm")
            y += S(self.size * self.lh)

class Line(El):
    """Polyline drawn on over `dur` seconds. rider(f, x, y, vis) draws a prop on the line head."""
    kind = "line"; default_sfx = "swish"
    def __init__(self, pts, col=BLUE, width=10, dot=True, rider=None, **k):
        k.setdefault("enter", "draw"); k.setdefault("dur", 1.6); super().__init__(**k)
        self.pts, self.col, self.width, self.dot = pts, col, width, dot
        self.rider_spec = None
        if isinstance(rider, (tuple, list)):
            name, args = rider[0], dict(rider[1]) if len(rider) > 1 else {}
            self.rider_spec = {"name": name, "args": args}
            sc_ = args.pop("scale", 0.42); lift = args.pop("lift", 52); g = PROPS[name](**args)
            rider = lambda f, x, y, vis, g=g, sc_=sc_, lift=lift: g(f, x, y - lift * f.s, sc_ * f.s, vis, 0, 1)
        self.rider = rider
        d = [0]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]): d.append(d[-1] + math.hypot(bx - ax, by - ay))
        self.cum = d
    def head(self, k):
        L = self.cum[-1] * k
        for i in range(1, len(self.pts)):
            if self.cum[i] >= L:
                seg = self.cum[i] - self.cum[i - 1] or 1; u = (L - self.cum[i - 1]) / seg
                (ax, ay), (bx, by) = self.pts[i - 1], self.pts[i]
                return i, (ax + (bx - ax) * u, ay + (by - ay) * u)
        return len(self.pts) - 1, self.pts[-1]
    def draw(self, f, a, vis, spot):
        k = a if self.enter == "draw" else 1
        i, hp = self.head(k)
        pts = [f.P(x, y, self.fixed) for x, y in self.pts[:i]] + [f.P(*hp, self.fixed)]
        col = f.c(self.col, vis); w = max(2, int(f.S(self.width, self.fixed)))
        if len(pts) > 1: f.d.line(pts, fill=col, width=w, joint="curve")
        if self.dot:
            r = w * 1.3; x, y = pts[-1]; f.d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        if self.rider: self.rider(f, *f.P(*hp, self.fixed), vis)

class Arrow(El):
    kind = "arrow"
    def __init__(self, p0, p1, col="ink", width=9, headlen=34, **k):
        k.setdefault("enter", "draw"); k.setdefault("dur", 0.35); super().__init__(**k)
        self.p0, self.p1, self.col, self.width, self.hl = p0, p1, col, width, headlen
    def draw(self, f, a, vis, spot):
        k = a if self.enter == "draw" else 1
        (x0, y0), (x1, y1) = self.p0, self.p1; xe, ye = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        A, B = f.P(x0, y0, self.fixed), f.P(xe, ye, self.fixed); col = f.c(self.col, vis); w = max(2, int(f.S(self.width, self.fixed)))
        f.d.line([A, B], fill=col, width=w)
        if k > 0.5:
            ang = math.atan2(B[1] - A[1], B[0] - A[0]); hl = f.S(self.hl, self.fixed)
            f.d.polygon([B, (B[0] - hl * math.cos(ang - 0.45), B[1] - hl * math.sin(ang - 0.45)),
                         (B[0] - hl * math.cos(ang + 0.45), B[1] - hl * math.sin(ang + 0.45))], fill=col)

class Ring(El):
    """Hand-drawn circle annotation, drawn on."""
    kind = "ring"; default_sfx = "marker"
    def __init__(self, x, y, rx, ry=None, col=RED, width=8, **k):
        k.setdefault("enter", "draw"); k.setdefault("dur", 0.5); super().__init__(**k)
        self.x, self.y, self.rx, self.ry, self.col, self.width = x, y, rx, ry or rx * 0.6, col, width
    def draw(self, f, a, vis, spot):
        k = a if self.enter == "draw" else 1; n = int(60 * k * 1.08)
        pts = [f.P(self.x + self.rx * (1 + 0.04 * math.sin(j * 0.3)) * math.cos(-2.0 + j * 0.11),
                   self.y + self.ry * math.sin(-2.0 + j * 0.11), self.fixed) for j in range(n + 1)]
        if len(pts) > 1: f.d.line(pts, fill=f.c(self.col, vis), width=max(2, int(f.S(self.width, self.fixed))), joint="curve")

class Bars(El):
    """Bars growing from a baseline. items=[(label, value, colour)]; values in world px."""
    kind = "bars"; default_sfx = "swish"
    def __init__(self, x0, base, items, bw=150, gap=70, size=40, fmt=None, stagger=0.25, **k):
        k.setdefault("enter", "none"); super().__init__(**k)
        self.x0, self.base, self.items, self.bw, self.gap, self.size, self.fmt, self.st = x0, base, items, bw, gap, size, fmt, stagger
    def draw(self, f, a, vis, spot):
        for j, (lab, v, col) in enumerate(self.items):
            k = back(ease((f.t - self.t - j * self.st) / 0.7))
            if f.t < self.t + j * self.st: continue
            x = self.x0 + j * (self.bw + self.gap)
            p0 = f.P(x, self.base - v * k, self.fixed); p1 = f.P(x + self.bw, self.base, self.fixed)
            f.d.rounded_rectangle((*p0, *p1), f.S(12, self.fixed), fill=f.c(col, vis))
            text_draw(f, f.P(x + self.bw / 2, self.base + 50, self.fixed), lab, f.S(self.size, self.fixed), f.c("sub", vis), "bold")
            if self.fmt: text_draw(f, f.P(x + self.bw / 2, self.base - v * k - 46, self.fixed), self.fmt[j], f.S(self.size * 1.1, self.fixed), f.c("ink", vis), "heavy")

class Check(El):
    """Checklist; item j ticks at times[j]."""
    kind = "check"; default_sfx = None
    def __init__(self, x, y, items, times, size=66, gap=160, col=GREEN, **k):
        super().__init__(**k); self.x, self.y, self.items, self.times, self.size, self.gap, self.col = x, y, items, times, size, gap, col
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a)
        for j, s in enumerate(self.items):
            y = self.y + j * self.gap + dy; tk = ease((f.t - self.times[j]) / 0.3)
            b0 = f.P(self.x + dx, y - 42, self.fixed); b1 = f.P(self.x + dx + 84, y + 42, self.fixed)
            f.d.rounded_rectangle((*b0, *b1), f.S(14, self.fixed), outline=f.c("ink", vis), width=max(2, int(f.S(6, self.fixed))),
                                  fill=f.c(self.col, vis * tk) if tk > 0 else None)
            if tk > 0:
                pts = [f.P(self.x + dx + 18, y, self.fixed), f.P(self.x + dx + 38, y + 22, self.fixed), f.P(self.x + dx + 70, y - 24, self.fixed)]
                f.d.line(pts, fill=f.c((255, 255, 255), vis * tk, f.c(self.col, vis)), width=max(2, int(f.S(10, self.fixed))), joint="curve")
            text_draw(f, f.P(self.x + dx + 130, y, self.fixed), s, f.S(self.size, self.fixed),
                      f.c(mix(f.th["sub"], f.th["ink"], max(0.35, tk)), vis), "title", "lm")

class Prop(El):
    """Named prop from the shared library (PROPS here, src/props.tsx in Remotion): Prop("goldbar", x, y, 1.0, face="happy").
    A Python callable fn(f, x, y, s, vis, t, a) also works, but only with the PIL backend."""
    kind = "prop"; default_sfx = "pop"
    def __init__(self, fn, x, y, scale=1.0, **k):
        args = {a: k.pop(a) for a in list(k) if a not in ("t", "id", "enter", "dur", "until", "sfx", "fixed")}
        k.setdefault("enter", "pop"); super().__init__(**k); self.x, self.y, self.scale = x, y, scale
        if isinstance(fn, str):
            if fn not in PROPS: raise KeyError(f"unknown prop '{fn}'. Known: {sorted(PROPS)}")
            self.name, self.args, self.fn = fn, args, PROPS[fn](**args)
        else:
            self.name, self.args, self.fn = None, {}, fn
    def draw(self, f, a, vis, spot):
        dx, dy, sc = self.xf(a); x, y = f.P(self.x + dx, self.y + dy, self.fixed)
        self.fn(f, x, y, f.S(self.scale * sc, self.fixed), vis, f.t - self.t, a)

class Stamp(El):
    """Rotated boxed word that slams in (结论/警示)."""
    kind = "stamp"; default_sfx = "stamp"
    def __init__(self, x, y, s, size=70, col=RED, rot=-6, fill=None, **k):
        k.setdefault("enter", "slam"); super().__init__(**k); self.x, self.y, self.s, self.size, self.col, self.rot, self.fill = x, y, s, size, col, rot, fill
        self._img = None
    def draw(self, f, a, vis, spot):
        if self._img is None:
            fn = font("title", self.size); l, t, r, b = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), self.s, font=fn)
            p = 40; im = Image.new("RGBA", (r - l + 2 * p + 40, b - t + 2 * p + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle((p, p, im.width - p, im.height - p), 18, outline=self.col + (255,), width=9, fill=(self.fill + (255,)) if self.fill else None)
            d.text((im.width / 2, im.height / 2), self.s, font=fn, fill=self.col + (255,), anchor="mm")
            self._img = im.rotate(self.rot, resample=Image.BICUBIC, expand=True)
        dx, dy, sc = self.xf(a); s = f.S(sc, self.fixed); im = self._img
        if abs(s - 1) > 0.01: im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BICUBIC)
        al = im.getchannel("A").point(lambda v: int(v * vis)); x, y = f.P(self.x + dx, self.y + dy, self.fixed)
        f.im.paste(im.convert("RGB"), (int(x - im.width / 2), int(y - im.height / 2)), al)

# ------------------------------------------------------------------ vector prop library (for Prop)
def p_coins(n, col=GOLD):
    def fn(f, x, y, s, vis, t, a):
        k = min(n, max(1, int(n * clamp(t / 0.8 + 0.05)))) if n > 3 else n
        for j in range(k):
            yy = y - j * 24 * s
            f.d.ellipse((x - 80 * s, yy - 24 * s, x + 80 * s, yy + 24 * s), fill=f.c(mix(col, (0, 0, 0), 0.25), vis))
            f.d.ellipse((x - 80 * s, yy - 30 * s, x + 80 * s, yy + 18 * s), fill=f.c(col, vis), outline=f.c(mix(col, (0, 0, 0), 0.4), vis), width=max(1, int(3 * s)))
    return fn

def p_goldbar(face=None):
    def fn(f, x, y, s, vis, t, a):
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        f.d.polygon([P(-150, 70), P(150, 70), P(108, -70), P(-108, -70)], fill=f.c(GOLD, vis))
        f.d.polygon([P(-108, -70), P(108, -70), P(90, -44), P(-90, -44)], fill=f.c((255, 222, 130), vis))
        f.d.polygon([P(150, 70), P(108, -70), P(90, -44), P(124, 70)], fill=f.c((205, 140, 30), vis))
        if face:
            for sx in (-1, 1): f.d.ellipse((*P(sx * 44 - 9, -2), *P(sx * 44 + 9, 16)), fill=f.c((40, 30, 20), vis))
            if face == "happy": f.d.arc((*P(-26, 10), *P(26, 44)), 20, 160, fill=f.c((40, 30, 20), vis), width=max(2, int(6 * s)))
            else: f.d.arc((*P(-24, 30), *P(24, 58)), 200, 340, fill=f.c((40, 30, 20), vis), width=max(2, int(6 * s)))
        else:
            text_draw(f, P(0, 14), "Au", 64 * s, f.c((120, 80, 10), vis), "heavy")
    return fn

def p_warning():
    def fn(f, x, y, s, vis, t, a):
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        f.d.polygon([P(0, -170), P(-195, 150), P(195, 150)], fill=f.c(YELLOW, vis), outline=f.c((27, 26, 32), vis), width=max(2, int(10 * s)))
        text_draw(f, P(0, 40), "!", 200 * s, f.c((27, 26, 32), vis), "heavy")
    return fn

def p_moon():
    def fn(f, x, y, s, vis, t, a):
        f.d.ellipse((x - 40 * s, y - 40 * s, x + 40 * s, y + 40 * s), fill=f.c(YELLOW, vis))
        f.d.ellipse((x - 12 * s, y - 52 * s, x + 56 * s, y + 18 * s), fill=f.c(f.th["bg"], 1))
    return fn

def p_building(col=(150, 170, 220)):
    def fn(f, x, y, s, vis, t, a):
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        f.d.polygon([P(-140, -90), P(0, -180), P(140, -90)], fill=f.c((200, 205, 220), vis))
        f.d.rectangle((*P(-120, -90), *P(120, 130)), fill=f.c(col, vis))
        for cx_ in (-60, 0, 60):
            f.d.rectangle((*P(cx_ - 16, -50), *P(cx_ + 16, 100)), fill=f.c(mix(col, (255, 255, 255), 0.6), vis))
    return fn

def p_person(col=(255, 214, 120), face="happy"):
    def fn(f, x, y, s, vis, t, a):
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        f.d.rounded_rectangle((*P(-90, 40), *P(90, 200)), 70 * s, fill=f.c(mix(col, (0, 0, 0), 0.15), vis))
        f.d.ellipse((*P(-80, -120), *P(80, 40)), fill=f.c(col, vis))
        for sx in (-1, 1): f.d.ellipse((*P(sx * 30 - 9, -55), *P(sx * 30 + 9, -37)), fill=f.c((40, 30, 20), vis))
        if face == "happy": f.d.arc((*P(-28, -40), *P(28, -2)), 20, 160, fill=f.c((40, 30, 20), vis), width=max(2, int(6 * s)))
        elif face == "worried":
            f.d.arc((*P(-24, -12), *P(24, 14)), 200, 340, fill=f.c((40, 30, 20), vis), width=max(2, int(6 * s)))
            f.d.ellipse((*P(70, -110), *P(96, -76)), fill=f.c(BLUE, vis))
        else: f.d.ellipse((*P(-14, -28), *P(14, 0)), fill=f.c((40, 30, 20), vis))
    return fn


def p_cross():
    def fn(f, x, y, s, vis, t, a):
        k = ease(t / 0.35); w = max(2, int(14 * s)); c = f.c(RED, vis)
        f.d.line([(x - 120 * s, y - 90 * s), (x - 120 * s + 240 * s * k, y - 90 * s + 180 * s * k)], fill=c, width=w)
        if k > 0.5:
            k2 = (k - 0.5) * 2
            f.d.line([(x + 120 * s, y - 90 * s), (x + 120 * s - 240 * s * k2, y - 90 * s + 180 * s * k2)], fill=c, width=w)
    return fn

def p_seesaw(t_drop, t_tilt, small="$1,000", big="$10,000"):
    """lever: long left arm with a small weight lifts a big box on the short right arm (t_drop/t_tilt: scene seconds)"""
    def fn(f, x, y, s, vis, t, a):
        tt = f.t
        dk = ease((tt - t_drop) / 0.45); tk = back(ease((tt - t_tilt) / 0.8)) if tt > t_tilt else 0
        ang = math.radians(-11 + 22 * tk)       # start: box side down; after the drop: weight side down
        def R(dx, dy):
            return (x + (dx * math.cos(ang) + dy * math.sin(ang)) * s, y + (-dx * math.sin(ang) + dy * math.cos(ang)) * s)
        f.d.polygon([(x, y + 6 * s), (x - 95 * s, y + 170 * s), (x + 95 * s, y + 170 * s)], fill=f.c((120, 118, 130), vis))
        f.d.line([(x - 900 * s, y + 172 * s), (x + 600 * s, y + 172 * s)], fill=f.c((90, 88, 100), vis), width=max(2, int(6 * s)))
        f.d.polygon([R(-720, 0), R(330, 0), R(330, -34), R(-720, -34)], fill=f.c((196, 150, 100), vis))
        f.d.polygon([R(110, -34), R(320, -34), R(320, -284), R(110, -284)], fill=f.c(GOLD, vis))
        text_draw(f, R(215, -159), big, 62 * s, f.c((60, 40, 10), vis), "num")
        if tt > t_drop - 0.6:
            lx, ly = R(-620, -34); wy = ly - 95 * s - (1 - dk) * 600 * s
            f.d.ellipse((lx - 95 * s, wy - 95 * s, lx + 95 * s, wy + 95 * s), fill=f.c(BLUE, vis))
            text_draw(f, (lx, wy), small, 52 * s, f.c((255, 255, 255), vis), "num")
    return fn

def p_axes(x0, x1, ys, labels):
    """horizontal grid lines with value labels, in WORLD coordinates (place the Prop at 0, 0)"""
    def fn(f, x, y, s, vis, t, a):
        for yy, lab in zip(ys, labels):
            p0 = f.P(x0, yy); p1 = f.P(x1, yy)
            f.d.line([p0, p1], fill=f.c((210, 210, 214), vis, (255, 255, 255)), width=max(1, int(3 * f.s)))
            text_draw(f, (p0[0] - 18 * f.s, p0[1]), lab, 36 * f.s, f.c((120, 120, 128), vis, (255, 255, 255)), "din", "rm")
    return fn

PROPS = {"coins": p_coins, "goldbar": p_goldbar, "warning": p_warning, "moon": p_moon, "building": p_building,
         "person": p_person, "cross": p_cross, "seesaw": p_seesaw, "axes": p_axes}

# ------------------------------------------------------------------ scene + project
_warned = set()

class Scene:
    def __init__(self, P, idx, name, theme, trans, title):
        self.P, self.idx, self.name, self.theme, self.trans, self.title = P, idx, name, theme, trans, title
        tm = P.timing[idx]; self.dur, self.subs = tm["dur"], build_chunks(tm["subs"])
        self.cap_place = {}
        self.els, self.cams, self.focuses, self.kfs, self.extra_sfx = [], [], [], [], []
        self.seed = idx * 17 + 3
    # keyword time: measured char time from tts.py when available, else proportional to characters
    def k(self, word, off=0.0, n=0, line=None):
        hits = []
        for li, s in enumerate(self.subs):
            if line is not None and li != line: continue
            for field in ("say", "sub"):
                txt = s[field].replace("【", "").replace("】", "")
                j = -1
                while True:
                    j = txt.find(word, j + 1)
                    if j < 0: break
                    ct = s.get("ct") if field == "say" else None
                    if ct and len(ct) == len(txt): hits.append((ct[j], li))          # measured from the audio
                    else: hits.append((s["start"] + (s["end"] - s["start"]) * j / max(1, len(txt)), li))
                if hits: break
        lines_hit = sorted({li for _, li in hits})
        if line is None and len(lines_hit) > 1 and (self.idx, word) not in _warned:
            _warned.add((self.idx, word))
            print(f"warning: scene {self.idx} '{self.name}': keyword '{word}' appears in lines {lines_hit}; using hit {n} "
                  f"(line {hits[min(n, len(hits)-1)][1]}). Pass line= to pick one.")
        if len(hits) <= n:
            raise KeyError(f"scene {self.idx} '{self.name}': keyword '{word}' not found in narration")
        return max(0.0, hits[n][0] + off)
    def line(self, i, off=0.0): return max(0.0, self.subs[i]["start"] + off)
    def end(self, off=0.0): return self.dur + off
    def add(self, el, t=None, **kw):
        if t is not None: el.t = t
        for a, v in kw.items(): setattr(el, a, v)
        self.els.append(el); return el
    def cam(self, t, x, y, s=1.0, dur=0.7):
        self.cams.append((t, x, y, s, dur)); self.cams.sort(key=lambda c: c[0]); return self
    def focus(self, t, ids=None):
        self.focuses.append((t, None if ids is None else set(ids if isinstance(ids, (list, tuple, set)) else [ids])))
        self.focuses.sort(key=lambda c: c[0]); return self
    def kf(self, label, t): self.kfs.append((label, t)); return self
    def cap(self, line, place="top"):
        """move one line's captions (e.g. to the top when a chart fills the lower content area)"""
        self.cap_place[line] = place; return self
    def sfx(self, t, name): self.extra_sfx.append((t, name)); return self
    # ---- evaluation
    def cam_at(self, t):
        if not self.cams: x, y, s = W / 2, CONTENT_CY, 1.0
        else:
            _, x, y, s, _ = self.cams[0]
            for (t0, x1, y1, s1, d) in self.cams[1:]:
                if t < t0: break
                k = ease((t - t0) / d)
                x, y, s = x + (x1 - x) * k, y + (y1 - y) * k, s + (s1 - s) * k
        s *= 1 + 0.012 * min(t, 4) / 4          # slow push-in so a held shot never sits dead still
        if self.trans == "whip" and t < 0.32: x += 950 * (1 - ease(t / 0.32)) / s
        return x, y, s
    def lit_at(self, el, t):
        state = None; t_change = None; prev = None
        for (t0, ids) in self.focuses:
            if t >= t0: prev, state, t_change = state, ids, t0
        def dimmed(st): return 0.0 if (st is None or el.id in st or el.id == "keep") else 1.0
        if t_change is None: return 0.0, False
        dk = dimmed(prev) + (dimmed(state) - dimmed(prev)) * ease((t - t_change) / 0.25)
        return dk, (state is not None and el.id in state)
    def sfx_events(self):
        ev = [(e.t, e.sfx) for e in self.els if e.sfx] + list(self.extra_sfx)
        if self.trans == "whip": ev.append((0.0, "whip"))
        ev.sort(); out = []
        for t, n in ev:
            if out and t - out[-1][0] < 0.12: continue
            out.append((t, n))
        return out

class Project:
    def __init__(self, root="."):
        self.root = root
        self.timing = json.load(open(os.path.join(root, "timing.json")))
        self.scenes = []; self.title = None; self.brand = None; self.ai_label = None       # e.g. "AI 合成配音" to show a corner label
        self.caption_role = "title"
    def scene(self, name=None, theme="dark", trans="cut", title=None):
        i = len(self.scenes)
        if i >= len(self.timing): raise IndexError("more scenes in storyboard than in timing.json")
        sc = Scene(self, i, name or self.timing[i]["id"], theme, trans, title)
        if name and self.timing[i]["id"] not in (name, str(i)):
            print(f"warning: scene {i} named '{name}' but timing.json says '{self.timing[i]['id']}'")
        self.scenes.append(sc); return sc

# ------------------------------------------------------------------ background, captions, chrome
_bgc = {}
def background(theme, seed, cam):
    key = (theme, seed)
    if key not in _bgc:
        th = THEMES[theme]; im = Image.new("RGB", (W, H), th["bg"])
        a = np.array(im, np.float32); r = np.random.default_rng(seed)
        a += r.normal(0, 3.2 if theme == "dark" else 2.2, (H, W, 1)); im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
        _bgc[key] = im
    im = _bgc[key].copy()
    th = THEMES[theme]
    if th["blocks"]:
        d = ImageDraw.Draw(im); rr = random.Random(seed); cx, cy, s = cam
        px, py = -(cx - W / 2) * 0.15, -(cy - CONTENT_CY) * 0.15      # parallax
        cols = th["blocks"][:]; rr.shuffle(cols)
        shapes = [("c", -120, 1520, 260), ("r", 840, 120, 380), ("c", 1120, 980, 200), ("r", -160, 400, 260)]
        for (kind, x, y, sz), col in zip(rr.sample(shapes, 3), cols):
            x += px; y += py; c = mix(th["bg"], col, 0.55)
            if kind == "c": d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=c)
            else: d.polygon([(x, y), (x + sz, y + sz * 0.3), (x + sz * 0.7, y + sz * 1.2), (x - sz * 0.2, y + sz * 0.9)], fill=c)
    return im

def split_caption(segs, maxc=14):
    chars = [(ch, h) for s, h in segs for ch in s]
    while chars and chars[-1][0] in "。；，、":
        chars.pop()
    if len(chars) <= maxc: return [chars]
    best = None; n = len(chars)
    for j in range(2, n - 1):
        if j > maxc + 1 or n - j > maxc + 1: continue
        prev, nxt = chars[j - 1], chars[j]
        if prev[1] and nxt[1]: continue                       # never split inside a highlighted keyword
        score = abs(j - n / 2)
        if prev[0] in "，：；、？！": score -= 8
        elif prev[1] != nxt[1]: score -= 4                    # keyword boundary
        if best is None or score < best[0]: best = (score, j)
    j = best[1] if best else n // 2
    a = chars[:j]
    while a and a[-1][0] in "，、；：": a.pop()
    return [a, chars[j:]]

# ---- karaoke captions: short chunks, the character being spoken lights up (times measured by tts.py)
import difflib as _dl
UNITS = ("美元", "%", "倍", "万", "元", "块", "天", "手", "点", "年", "个")
CLAUSE = "，。？！：；、,"

def sub_char_times(sub, say, ct, start, end):
    """[(char, highlighted, time)] for the caption text: each caption char takes the time of the matching
    spoken char; digits that are read as Chinese numerals get interpolated between their neighbours."""
    chars = []; hl = False
    for ch in sub:
        if ch == "【": hl = True
        elif ch == "】": hl = False
        else: chars.append([ch, hl, None])
    if ct and len(ct) == len(say):
        sm = _dl.SequenceMatcher(None, [c[0] for c in chars], list(say), autojunk=False)
        for a, b, n in sm.get_matching_blocks():
            for k in range(n): chars[a + k][2] = ct[b + k]
    known = [k for k, c in enumerate(chars) if c[2] is not None]
    if not known:
        for k, c in enumerate(chars): c[2] = start + (end - start) * k / max(1, len(chars))
    else:
        for k, c in enumerate(chars):
            if c[2] is not None: continue
            p = max([q for q in known if q < k], default=None); n_ = min([q for q in known if q > k], default=None)
            if p is None: c[2] = max(start, chars[n_][2] - 0.08 * (n_ - k))
            elif n_ is None: c[2] = min(end, chars[p][2] + 0.12 * (k - p))
            else: c[2] = chars[p][2] + (chars[n_][2] - chars[p][2]) * (k - p) / (n_ - p)
    for k in range(1, len(chars)): chars[k][2] = max(chars[k][2], chars[k - 1][2])   # monotonic
    return [tuple(c) for c in chars]

def caption_chunks(sub, say, ct, start, end, maxc=13):
    """split a caption into one-line chunks: break after clause punctuation, never inside a number+unit
    or a highlighted keyword; each chunk shows 0.16 s before its first character is spoken"""
    chars = sub_char_times(sub, say, ct, start, end)
    atoms = []; k = 0
    while k < len(chars):
        ch, h, t = chars[k]
        if ch.isdigit() or ch in "$¥+−-":
            j = k + 1
            while j < len(chars) and (chars[j][0].isdigit() or (chars[j][0] in ",." and j + 1 < len(chars) and chars[j + 1][0].isdigit())): j += 1
            for u in UNITS:
                if "".join(c[0] for c in chars[j:j + len(u)]) == u: j += len(u); break
            atoms.append(chars[k:j]); k = j
        elif h:
            j = k
            while j < len(chars) and chars[j][1]: j += 1
            atoms.append(chars[k:j]); k = j
        elif ch.isascii() and ch.isalpha():                       # keep English words / acronyms whole
            j = k
            while j < len(chars) and chars[j][0].isascii() and chars[j][0].isalnum(): j += 1
            atoms.append(chars[k:j]); k = j
        else:
            atoms.append([chars[k]]); k += 1
    # clauses end at punctuation; a clause longer than maxc is cut into near-equal parts at atom boundaries
    clauses = [[]]
    for at in atoms:
        clauses[-1].append(at)
        if at[-1][0] in CLAUSE and sum(len(x) for x in clauses[-1]) >= 4: clauses.append([])
    chunks = []
    for cl in clauses:
        n = sum(len(x) for x in cl)
        if not n: continue
        parts = -(-n // maxc); target = n / parts; cur = []; size = 0
        for at in cl:
            if cur and parts > 1 and size + len(at) / 2 > target:
                chunks.append(cur); cur = []; size = 0; parts -= 1
            cur += at; size += len(at)
        if cur: chunks.append(cur)
    out = []
    for c in chunks:
        while c and (c[-1][0] in CLAUSE or c[-1][0].isspace()): c = c[:-1]
        while c and (c[0][0] in CLAUSE or c[0][0].isspace()): c = c[1:]
        if c: out.append({"chars": [[ch, h, round(t, 3)] for ch, h, t in c], "t0": round(c[0][2] - 0.16, 3)})
    for n, c in enumerate(out):
        c["t1"] = round(out[n + 1]["t0"] - 0.02, 3) if n + 1 < len(out) else round(max(end, c["chars"][-1][2]) + 0.45, 3)
    return out

def build_chunks(subs):
    for s in subs:
        if "chunks" not in s:
            s["chunks"] = caption_chunks(s["sub"], s.get("say", ""), s.get("ct"), s["start"], s["end"])
    return subs

def caption(f, t, subs, role, place=None):
    cur = None; li = None
    for n, s in enumerate(subs):
        for c in s["chunks"]:
            if c["t0"] <= t < c["t1"]: cur, li = c, n
    if cur is None: return
    fn = font(role, 68); a = clamp((t - cur["t0"]) / 0.12)
    widths = [f.d.textlength(ch, font=fn) for ch, _, _ in cur["chars"]]
    x = (W - sum(widths)) / 2
    y = 330 if (place or {}).get(li) == "top" else CAPTION_Y
    for (ch, h, ts), w in zip(cur["chars"], widths):
        spoken = t >= ts
        base = YELLOW if h else (255, 255, 255)
        wait = (176, 150, 70) if h else (150, 150, 158)
        col = mix((10, 10, 14), base if spoken else wait, a)
        f.d.text((x, y), ch, font=fn, fill=col, anchor="ls", stroke_width=7, stroke_fill=(10, 10, 14))
        x += w

_maskc = {}
def top_band(f, theme):
    """fade graphics out under the top title bar so off-camera leftovers never clash with it"""
    if theme not in _maskc:
        m = np.zeros((CONTENT_TOP + 40, W), np.uint8)
        for y in range(m.shape[0]):
            m[y, :] = 255 if y < CONTENT_TOP - 50 else int(255 * (1 - (y - (CONTENT_TOP - 50)) / 90))
        _maskc[theme] = (Image.fromarray(m, "L"), Image.new("RGB", (W, m.shape[0]), THEMES[theme]["bg"]))
    m, c = _maskc[theme]; f.im.paste(c, (0, 0), m)

def chrome(f, P, sc):
    top_band(f, sc.theme)
    title = sc.title if sc.title is not None else P.title
    if title:
        fn = font("title", 54); w = f.d.textlength(title, font=fn)
        dark = sc.theme == "dark"
        f.d.rounded_rectangle(((W - w) / 2 - 34, 128, (W + w) / 2 + 34, 214), 43, fill=(255, 226, 77) if dark else (27, 26, 32))
        f.d.text((W / 2, 172), title, font=fn, fill=(27, 26, 32) if dark else (255, 226, 77), anchor="mm")
    if P.ai_label:
        f.d.text((W - 40, 70), P.ai_label, font=font("body", 26), fill=mix(f.th["bg"], f.th["sub"], 0.8), anchor="rm")
    if P.brand:
        f.d.text((40, 70), P.brand, font=font("bold", 30), fill=mix(f.th["bg"], f.th["ink"], 0.8), anchor="lm")

def render_frame(P, sc, t):
    cam = sc.cam_at(t)
    im = background(sc.theme, sc.seed, cam)
    f = Frame(im, sc.theme, t, cam)
    for el in sc.els:
        if t < el.t: continue
        if el.until is not None and t > el.until + 0.25: continue
        a = clamp((t - el.t) / el.dur) if el.dur else 1.0
        dk, spot = sc.lit_at(el, t)
        vis = el.fade(a) * (1 - 0.62 * dk)
        if el.until is not None and t > el.until: vis *= 1 - ease((t - el.until) / 0.25)
        if vis <= 0.005: continue
        el.draw(f, a, vis, spot)
    chrome(f, P, sc)
    caption(f, t, sc.subs, P.caption_role, sc.cap_place)
    return im

# ------------------------------------------------------------------ audio: sfx synthesis + mix
SR = 44100
def synth(name):
    r = np.random.default_rng(abs(hash(name)) % 2 ** 32)
    def env(n, a, d): e = np.ones(n); ai = int(a * n); e[:ai] = np.linspace(0, 1, ai) if ai else 1; e[ai:] = np.exp(-np.linspace(0, d, n - ai)); return e
    def noise_sweep(dur, f0, f1, amp):
        n = int(dur * SR); x = r.normal(0, 1, n); out = np.zeros(n); y = 0.0
        for i in range(n):  # one-pole low-pass with moving cutoff
            fc = f0 + (f1 - f0) * (i / n); al = 1 - math.exp(-2 * math.pi * fc / SR); y += al * (x[i] - y); out[i] = y
        return out / (np.abs(out).max() + 1e-9) * amp * env(n, 0.55, 4)
    if name in ("whoosh", "swish", "whip"):
        dur = {"whoosh": 0.42, "swish": 0.26, "whip": 0.3}[name]
        return noise_sweep(dur, 400, 5000, 0.9)
    if name == "pop":
        n = int(0.09 * SR); tt = np.arange(n) / SR; fr = 900 - 500 * tt / 0.09
        return np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(n, 0.02, 7)
    if name == "kaching":
        n = int(0.55 * SR); tt = np.arange(n) / SR
        s = (np.sin(2 * np.pi * 2093 * tt) + 0.6 * np.sin(2 * np.pi * 3136 * tt) + 0.3 * np.sin(2 * np.pi * 4186 * tt)) * np.exp(-tt * 7)
        c = np.zeros(n); c[:int(0.02 * SR)] = r.normal(0, 1, int(0.02 * SR)) * 0.5
        return (s / 1.9 + c) * 0.9
    if name == "marker":
        return noise_sweep(0.32, 2500, 3500, 0.5)
    if name == "stamp":
        n = int(0.25 * SR); tt = np.arange(n) / SR
        return (np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 18) + r.normal(0, 1, n) * np.exp(-tt * 40) * 0.4)
    if name == "tick":
        n = int(0.05 * SR); return r.normal(0, 1, n) * env(n, 0.0, 30) * 0.6
    return np.zeros(10)

def db(x): return 10 ** (x / 20)

def mix_audio(P, out_wav, music=None):
    import soundfile as sf
    voice = []; offs = []; t = 0.0
    for i, tm in enumerate(P.timing):
        a, sr = sf.read(os.path.join(P.root, "audio", f"{i}.wav"), dtype="float32")
        if a.ndim > 1: a = a.mean(1)
        n = round(tm["dur"] * FPS) / FPS
        a = np.pad(a, (0, max(0, int(n * SR) - len(a))))[:int(n * SR)]
        voice.append(a); offs.append(t); t += n
    v = np.concatenate(voice); total = len(v)
    rms = np.sqrt(np.mean(v[np.abs(v) > 0.01] ** 2)) if np.any(np.abs(v) > 0.01) else 0.1
    v = v * (db(-20) / rms)
    fx = np.zeros(total, np.float32); cache = {}
    for sc, o in zip(P.scenes, offs):
        for (te, name) in sc.sfx_events():
            if name not in cache: cache[name] = synth(name).astype(np.float32)
            s = cache[name]; i0 = int((o + te) * SR)
            if i0 >= total: continue
            seg = s[:total - i0]; fx[i0:i0 + len(seg)] += seg
    fx *= db(-31)
    mixd = v + fx
    if music:
        tmp = out_wav + ".music.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", music, "-t", f"{total / SR:.3f}",
                        "-ac", "1", "-ar", str(SR), tmp], check=True)
        m, _ = sf.read(tmp, dtype="float32"); os.remove(tmp); m = np.pad(m, (0, max(0, total - len(m))))[:total]
        mr = np.sqrt(np.mean(m ** 2)) + 1e-9; m = m / mr * db(-20)
        env_ = np.convolve((np.abs(v) > 0.02).astype(np.float32), np.ones(int(0.4 * SR)) / (0.4 * SR), "same")
        gain = db(-30) + (db(-24) - db(-30)) * (1 - np.clip(env_ * 3, 0, 1))      # duck under speech
        fade = np.ones(total); fl = int(1.5 * SR); fade[-fl:] = np.linspace(1, 0, fl); fade[:int(0.3 * SR)] = np.linspace(0, 1, int(0.3 * SR))
        mixd = mixd + m * gain * fade
    sf.write(out_wav + ".raw.wav", mixd.astype(np.float32), SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_wav + ".raw.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ar", str(SR), "-ac", "2", out_wav], check=True)
    os.remove(out_wav + ".raw.wav")


# ------------------------------------------------------------------ quality gates (check) and QC report (render)
def qc_gates(P, root):
    """problems that should block a render: stale narration, unclear takes, unreadable pacing, crowded frames"""
    errs, warns = [], []
    sp = os.path.join(root, "script.json")
    if os.path.exists(sp):
        try:
            sys.path.insert(0, HERE); import lint_script, io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                try: sys.argv = ["lint", sp]; lint_script.main()
                except SystemExit as e: code = e.code
            out = buf.getvalue().strip().splitlines()
            for ln in out[1:]:
                if ln.startswith("错误"): errs.append("文案 " + ln.split(":", 1)[-1].strip())
                elif ln.startswith("提醒"): warns.append("文案 " + ln.split(":", 1)[-1].strip())
        except Exception as e: warns.append(f"文案检查没跑成：{e}")
        sdoc = json.load(open(sp, encoding="utf-8")); script = sdoc["scenes"]
        disc = (sdoc.get("disclaimer") or "").strip()
        if disc and P.scenes:
            def _txt(e): return " ".join(str(x) for x in (getattr(e, "s", None), getattr(e, "title", None), getattr(e, "body", None))
                                          if isinstance(x, str)) + " ".join(map(str, getattr(e, "lines", None) or []))
            shown = [e for e in P.scenes[-1].els if disc in _txt(e)]
            if not shown: errs.append(f"片尾画面没有显示 script.json 的 disclaimer「{disc}」：在最后一个场景加 Text(..., \"{disc}\")")
            elif any(e.t > P.scenes[-1].dur - 2.0 for e in shown):
                warns.append("片尾的 disclaimer 出现时离结束不到 2 秒：提前入场，至少停留 2 秒")
        def cl(x): return re.sub(r"[\s，。？！：；、,.?!:;…·【】—]", "", x)
        for i, (sc, tm) in enumerate(zip(script, P.timing)):
            a = [cl(l.get("say") or l.get("sub", "")) for l in sc["lines"]]; b = [cl(s["say"]) for s in tm["subs"]]
            if a != b: errs.append(f"场景 {i}: timing.json 和 script.json 不一致（文案改过但没重新配音）→ 重跑 tts.py"); break
        if len(script) != len(P.timing): errs.append("script.json 和 timing.json 的场景数不同 → 重跑 tts.py")
    for i, tm in enumerate(P.timing):
        c = tm.get("clarity")
        if c is not None and c < 0.75: warns.append(f"场景 {i}: 配音清晰度 {c:.2f} < 0.75，改短或换词后重配")
    durs = [s["end"] - s["start"] for tm in P.timing for s in tm["subs"]]
    if durs and sum(durs) / len(durs) < 1.8: warns.append(f"平均每句只有 {sum(durs)/len(durs):.1f} 秒，节奏太赶：合并短句或删内容")
    for i, sc in enumerate(P.scenes):
        for s in sc.subs:
            for c in s["chunks"]:
                if c["t1"] - c["t0"] < 0.45: warns.append(f"场景 {i}: 字幕「{''.join(x[0] for x in c['chars'])}」只停留 {c['t1']-c['t0']:.2f} 秒，看不清")
        for lab, t in sc.kfs:
            tags = [e for e in sc.els if isinstance(e, Tag) and e.t <= t and (e.until is None or t < e.until)]
            if len(tags) > 2: warns.append(f"场景 {i} @{lab}: 同屏 {len(tags)} 个标签，最多 2 个")
        if sc.trans == "whip" and not any(e.t <= 0.15 for e in sc.els): warns.append(f"场景 {i}: whip 转场但没有 t=0 入场的元素，会甩出空白")
        late = [e for e in sc.els if e.t > sc.dur]
        if late: errs.append(f"场景 {i}: 有元素在场景结束后才入场：{[e.id or e.kind for e in late]}")
    return errs, warns

def qc_report(P, root, out):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr); TP = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:format=duration", "-of", "json", out], capture_output=True, text=True)
    info = json.loads(pr.stdout or "{}")
    errs, warns = qc_gates(P, root)
    rep = {"file": os.path.basename(out), "duration": float(info.get("format", {}).get("duration", 0)),
           "size": [s.get("width") for s in info.get("streams", []) if s.get("width")][:1] + [s.get("height") for s in info.get("streams", []) if s.get("height")][:1],
           "loudness_lufs": float(I[-1]) if I else None, "true_peak_db": float(TP[-1]) if TP else None,
           "clarity": [tm.get("clarity") for tm in P.timing], "errors": errs, "warnings": warns,
           "human_listen": "pending — listen to the whole film before publishing (numbers, English acronyms, pauses)"}
    if rep["loudness_lufs"] is not None and abs(rep["loudness_lufs"] + 16) > 1.5: rep["warnings"].append(f"响度 {rep['loudness_lufs']} LUFS，目标 -16")
    json.dump(rep, open(os.path.join(root, "qc.json"), "w"), ensure_ascii=False, indent=1)
    print(f"QC: {rep['duration']:.1f}s {rep['size']} {rep['loudness_lufs']} LUFS, peak {rep['true_peak_db']} dB, "
          f"{len(errs)} errors, {len(warns)} warnings -> qc.json. 发布前请完整试听一遍。")

# ------------------------------------------------------------------ Remotion backend: export story.json, render with npx remotion
def _jsonable(v):
    if isinstance(v, set): return sorted(v)
    if isinstance(v, (tuple, list)): return [_jsonable(x) for x in v]
    if isinstance(v, dict): return {k: _jsonable(x) for k, x in v.items()}
    if callable(v): return None
    return v

def export_story(P, path):
    scenes = []; start = 0
    for sc in P.scenes:
        frames = round(sc.dur * FPS); els = []
        for e in sc.els:
            if isinstance(e, Prop) and e.name is None:
                raise ValueError(f"scene {sc.idx}: Prop with a Python function cannot be rendered by Remotion; use a named prop")
            if isinstance(e, Card) and e.icon:
                raise ValueError(f"scene {sc.idx}: Card(icon=...) is PIL-only; place a named Prop on the card instead")
            if isinstance(e, Line) and e.rider and not e.rider_spec:
                raise ValueError(f"scene {sc.idx}: Line rider must be ('propname', {{args}}) for Remotion")
            d = {"type": type(e).__name__}
            for k, v in e.__dict__.items():
                if k in ("fn", "_img", "cum", "rider", "icon"): continue
                d[k] = _jsonable(v)
            els.append(d)
        scenes.append({"name": sc.name, "theme": sc.theme, "trans": sc.trans, "title": sc.title, "dur": sc.dur,
                       "start": start, "frames": frames, "subs": sc.subs, "seed": sc.seed, "cap_place": {str(k): v for k, v in sc.cap_place.items()},
                       "cams": [list(c) for c in sc.cams],
                       "focuses": [[t, sorted(ids) if ids is not None else None] for t, ids in sc.focuses],
                       "els": els, "kfs": [[lab, t] for lab, t in sc.kfs]})
        start += frames
    story = {"fps": FPS, "width": W, "height": H, "frames": start, "title": P.title, "brand": P.brand,
             "ai_label": P.ai_label, "content_cy": CONTENT_CY, "content_top": CONTENT_TOP, "content_bottom": CONTENT_BOTTOM,
             "caption_y": CAPTION_Y, "scenes": scenes}
    json.dump(story, open(path, "w"), ensure_ascii=False)
    return story

def _chrome():
    for p in (os.environ.get("REMOTION_BROWSER"), "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if p and os.path.exists(p): return p
    return None     # let Remotion download its own headless shell

def remotion_cmd(rdir, *args):
    cmd = ["npx", "remotion", *args]
    ch = _chrome()
    if ch: cmd.append(f"--browser-executable={ch}")
    print("$", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=rdir, check=True)

def remotion_preview(P, story, rdir, out_dir, cols, guides):
    frames = []; labels = []
    for sc in story["scenes"]:
        kfs = sc["kfs"] or [["end", sc["dur"] - 0.3]]
        for lab, t in kfs:
            frames.append(sc["start"] + min(sc["frames"] - 1, int(round(t * FPS))))
    shutil.rmtree(out_dir, ignore_errors=True); os.makedirs(out_dir)
    remotion_cmd(rdir, "render", "Explainer", out_dir, f"--frames={','.join(map(str, frames))}", "--image-format=jpeg", "--log=error")
    files = sorted(glob.glob(os.path.join(out_dir, "*.jp*g")), key=lambda p: int("".join(c for c in os.path.basename(p) if c.isdigit()) or 0))
    names = []
    for sc_i, sc in enumerate(story["scenes"]):
        for lab, _ in (sc["kfs"] or [["end", 0]]): names.append(f"{sc_i}·{lab}")
    return list(zip(files, names))

# ------------------------------------------------------------------ rendering
_P = None
def _load(story, root):
    spec = importlib.util.spec_from_file_location("storyboard", story); m = importlib.util.module_from_spec(spec)
    sys.modules["engine"] = sys.modules[__name__]; spec.loader.exec_module(m)
    P = Project(root); m.build(P)
    if len(P.scenes) != len(P.timing): print(f"warning: {len(P.scenes)} scenes vs {len(P.timing)} in timing.json")
    return P

def _render_scene(args):
    story, root, i = args
    P = _load(story, root); sc = P.scenes[i]
    n = round(sc.dur * FPS); os.makedirs(os.path.join(root, "build"), exist_ok=True)
    out = os.path.join(root, "build", f"s{i}.mp4"); tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-g", "60", tmp],
                         stdin=subprocess.PIPE)
    for fr in range(n): p.stdin.write(render_frame(P, sc, fr / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0: raise RuntimeError(f"ffmpeg failed on scene {i}")
    os.replace(tmp, out); print(f"scene {i} done ({n} frames)", flush=True); return out

def _guides(im):
    g = im.copy(); gd = ImageDraw.Draw(g)
    for box in ((0, 0, W, CONTENT_TOP), (0, CONTENT_BOTTOM, W, H), (SAFE_RIGHT, 900, W, 1600)):
        gd.rectangle(box, fill=(255, 0, 80))
    return Image.blend(im, g, 0.22)

def _sheet(shots, out, cols):
    tw, th = 300, 533; rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 34)), (240, 240, 240)); dd = ImageDraw.Draw(sheet)
    for j, (p, lab) in enumerate(shots):
        x, y = (j % cols) * tw, (j // cols) * (th + 34)
        sheet.paste(Image.open(p).convert("RGB").resize((tw - 6, th)), (x + 3, y)); dd.text((x + 8, y + th + 4), lab, font=font("bold", 22), fill=(20, 20, 20))
    sheet.save(out, quality=88); print("wrote", out)

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("story"); ap.add_argument("cmd", choices=["preview", "render", "check", "export"])
    ap.add_argument("--root", default="."); ap.add_argument("--only", type=int, nargs="*")
    ap.add_argument("--music"); ap.add_argument("--out", default="final.mp4"); ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--cols", type=int, default=5); ap.add_argument("--guides", action="store_true")
    ap.add_argument("--backend", choices=["remotion", "pil"], default=None,
                    help="default: remotion when <root>/remotion exists, else pil")
    ap.add_argument("--remotion", default=None, help="Remotion project folder (default <root>/remotion)")
    ap.add_argument("--force", action="store_true", help="render even when check reports errors")
    a = ap.parse_args(); story = os.path.abspath(a.story); root = os.path.abspath(a.root)
    rdir = os.path.abspath(a.remotion or os.path.join(root, "remotion"))
    backend = a.backend or ("remotion" if os.path.exists(os.path.join(rdir, "package.json")) else "pil")
    P = _load(story, root)
    if a.cmd == "check":
        for sc in P.scenes:
            print(f"{sc.idx} {sc.name:<10} {sc.theme:<5} {sc.dur:5.2f}s  els={len(sc.els):2d} kfs={len(sc.kfs)} sfx={len(sc.sfx_events())}"
                  f"  clarity={P.timing[sc.idx].get('clarity')}")
        if backend == "remotion":
            tmpj = os.path.join(root, ".story_check.json"); export_story(P, tmpj); os.remove(tmpj)
        errs, warns = qc_gates(P, root)
        for e in errs: print("错误:", e)
        for w in warns: print("提醒:", w)
        print("backend:", backend, "| total", round(sum(s.dur for s in P.scenes), 2), "s |", "未通过" if errs else "通过（提醒项请逐条确认）")
        sys.exit(1 if errs else 0)
    if a.cmd == "render":
        errs, _ = qc_gates(P, root)
        if errs and not a.force:
            for e in errs: print("错误:", e)
            sys.exit("check 未通过，先修复（或加 --force 强制渲染）")
    d = os.path.join(root, "stills")
    if backend == "remotion":
        story_json = export_story(P, os.path.join(rdir, "public", "story.json"))
        if a.cmd == "export":
            mix_audio(P, os.path.join(rdir, "public", "mix.wav"), a.music); print("exported story.json + mix.wav to", rdir); return
        if a.cmd == "preview":
            if not os.path.exists(os.path.join(rdir, "public", "mix.wav")): mix_audio(P, os.path.join(rdir, "public", "mix.wav"), a.music)
            shots = remotion_preview(P, story_json, rdir, os.path.join(d, "raw"), a.cols, a.guides)
            os.makedirs(d, exist_ok=True); out = []
            for p, lab in shots:
                q = os.path.join(d, lab.replace("·", "_") + (".g" if a.guides else "") + ".jpg")
                im = Image.open(p).convert("RGB"); (_guides(im) if a.guides else im).save(q, quality=88); out.append((q, lab))
            _sheet(out, os.path.join(d, "sheet.jpg"), a.cols); return
        mix_audio(P, os.path.join(rdir, "public", "mix.wav"), a.music)
        out = os.path.join(root, a.out)
        conc = a.jobs or max(1, (os.cpu_count() or 2))
        tmp = out[:-4] + ".video.mp4"
        remotion_cmd(rdir, "render", "Explainer", tmp, f"--concurrency={conc}", "--codec=h264", "--crf=18", "--log=error")
        # put the exact loudness-normalised mix back (the browser mixdown can shift levels)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", os.path.join(rdir, "public", "mix.wav"), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
        os.remove(tmp); print("wrote", out); qc_report(P, root, out); return
    if a.cmd == "export":
        print("export needs the remotion backend"); return
    if a.cmd == "preview":
        os.makedirs(d, exist_ok=True); shots = []
        for sc in P.scenes:
            for lab, t in (sc.kfs or [("end", sc.dur - 0.3)]):
                p = os.path.join(d, f"{sc.idx:02d}_{lab}.jpg"); im = render_frame(P, sc, min(t, sc.dur - 1 / FPS))
                (_guides(im) if a.guides else im).save(p, quality=88); shots.append((p, f"{sc.idx}·{lab}"))
        _sheet(shots, os.path.join(d, "sheet.jpg"), a.cols); return
    idx = a.only if a.only else list(range(len(P.scenes)))
    jobs = a.jobs or max(1, min(len(idx), (os.cpu_count() or 2)))
    with Pool(jobs) as pool: pool.map(_render_scene, [(story, root, i) for i in idx])
    missing = [i for i in range(len(P.scenes)) if not os.path.exists(os.path.join(root, "build", f"s{i}.mp4"))]
    if missing:
        print(f"rendered scenes {idx}; not yet rendered: {missing}. Run render without --only to assemble the film."); return
    lst = os.path.join(root, "build", "list.txt")
    with open(lst, "w") as fh:
        for i in range(len(P.scenes)): fh.write(f"file 's{i}.mp4'\n")
    vid = os.path.join(root, "build", "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
    wav = os.path.join(root, "build", "mix.wav"); mix_audio(P, wav, a.music)
    out = os.path.join(root, a.out)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out); qc_report(P, root, out)

if __name__ == "__main__":
    main()

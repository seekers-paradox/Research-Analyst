"""Drawing core: camera canvas with a grayscale base layer + colour accent layer (heart/string)."""
import math, random
from PIL import Image, ImageDraw, ImageFont
W, H, SS = 1920, 1080, 2
import os
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
LINE = (236, 234, 226); INK = (38, 38, 42)
RED = (255, 84, 72)
_F = {}
def font(name, size):
    k = (name, int(size))
    if k not in _F: _F[k] = ImageFont.truetype(f"{DIR}/{name}.ttf", max(4, int(size)))
    return _F[k]
def mix(a, b, u): return tuple(int(a[i] + (b[i] - a[i])*u) for i in range(len(a)))
def clamp(v, a=0.0, b=1.0): return a if v < a else b if v > b else v
def ease(u): u = clamp(u); return u*u*(3 - 2*u)
def eout(u): u = clamp(u); return 1 - (1 - u)**3
def prog(t, a, b): return clamp((t - a)/(b - a)) if b > a else float(t >= a)

class C:
    def __init__(s, bg=(40, 40, 44)):
        s.base = Image.new("RGB", (W*SS, H*SS), bg); s.acc = Image.new("RGBA", (W*SS, H*SS), (0, 0, 0, 0))
        s.db = ImageDraw.Draw(s.base); s.da = ImageDraw.Draw(s.acc); s.cam = (W/2, H/2, 1.0); s.uim = False
    def tp(s, x, y):
        if s.uim: return (x*SS, y*SS)
        cx, cy, z = s.cam; return (((x - cx)*z + W/2)*SS, ((y - cy)*z + H/2)*SS)
    def z(s): return 1.0 if s.uim else s.cam[2]
    def sw(s, w): return max(1, int(round(w*s.z()*SS)))
    def d(s, acc): return s.da if acc else s.db
    def fill(s, col): s.db.rectangle((0, 0, W*SS, H*SS), fill=col)
    def line(s, pts, col=LINE, w=10, acc=False):
        P = [s.tp(*p) for p in pts]; ww = s.sw(w); dr = s.d(acc)
        if len(P) > 1: dr.line(P, fill=col, width=ww, joint="curve")
        r = ww/2
        for x, y in P: dr.ellipse((x - r, y - r, x + r, y + r), fill=col)
    def circ(s, c, r, fill=None, out=LINE, w=8, acc=False):
        x, y = s.tp(*c); rr = r*s.z()*SS
        if rr < 0.5: return
        s.d(acc).ellipse((x - rr, y - rr, x + rr, y + rr), fill=fill, outline=out, width=s.sw(w) if out else 0)
    def ell(s, b, fill=None, out=LINE, w=8, acc=False):
        x0, y0 = s.tp(b[0], b[1]); x1, y1 = s.tp(b[2], b[3])
        if x1 - x0 < 1 or y1 - y0 < 1: return
        s.d(acc).ellipse((x0, y0, x1, y1), fill=fill, outline=out, width=s.sw(w) if out else 0)
    def rect(s, b, fill=None, out=LINE, w=8, r=0, acc=False):
        x0, y0 = s.tp(b[0], b[1]); x1, y1 = s.tp(b[2], b[3])
        if x1 - x0 < 1 or y1 - y0 < 1: return
        s.d(acc).rounded_rectangle((x0, y0, x1, y1), radius=r*s.z()*SS, fill=fill, outline=out, width=s.sw(w) if out else 0)
    def poly(s, pts, fill=None, out=None, w=8, acc=False):
        P = [s.tp(*p) for p in pts]; dr = s.d(acc)
        if fill is not None: dr.polygon(P, fill=fill)
        if out: dr.line(P + [P[0]], fill=out, width=s.sw(w), joint="curve")
    def arc(s, c, r, a0, a1, col=LINE, w=8, acc=False, n=24):
        s.line([(c[0] + r*math.cos(math.radians(a0 + (a1 - a0)*i/n)), c[1] + r*math.sin(math.radians(a0 + (a1 - a0)*i/n))) for i in range(n + 1)], col, w, acc)
    def text(s, xy, t, name="Anton", size=40, col=LINE, anchor="mm", acc=False, stroke=0, scol=INK):
        x, y = s.tp(*xy); f = font(name, size*s.z()*SS)
        s.d(acc).text((x, y), t, font=f, fill=col, anchor=anchor, stroke_width=int(stroke*s.z()*SS), stroke_fill=scol)
    def ui(s, on=True): s.uim = on

def heart(c, ctr, r, fill, acc=True, out=None, w=4):
    x, y = ctr
    pts = []
    for i in range(41):
        a = 2*math.pi*i/40
        hx = 16*math.sin(a)**3; hy = -(13*math.cos(a) - 5*math.cos(2*a) - 2*math.cos(3*a) - math.cos(4*a))
        pts.append((x + hx*r/16, y + hy*r/16))
    c.poly(pts, fill=fill, out=out, w=w, acc=acc)

def bez(p0, p1, p2, n=28):
    return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1]) for t in (i/n for i in range(n + 1))]

def string(c, a, b, sag=60, t=0.0, wob=0.0, level=0.8, w=4, grow=1.0):
    mid = ((a[0] + b[0])/2, (a[1] + b[1])/2 + sag + wob*math.sin(t*9)*18)
    pts = bez(a, mid, b, 40)
    if grow < 1: pts = pts[:max(2, int(len(pts)*grow))]
    c.line(pts, (255, 110, 92, int(90 + 165*level)), w, acc=True)
    return pts

#!/usr/bin/env python3
"""Bold ink look: hand-drawn stickmen with bendy, curved limbs on fully drawn (inked) sets.

Same acting as the toon character (ToonTimeline poses, IK reaching, walk, gestures); only the drawing differs.
  - every line is a brush stroke: thick black ink, slightly uneven width, a little wobble that "boils"
    (re-draws 10 times a second) like hand-drawn animation
  - limbs are single smooth curves through the elbow / knee (no hinge), and they bend with the motion:
    the middle of a limb lags behind when it moves fast (drag), so arms whip and settle like rubber
  - hands swing on arcs between poses
  - sets are drawn in the same ink with flat colour washes

A project does:
    from color_world import *
    from ink import *
    set_background(lambda t: (key, lambda: ink_living_room(sky=...)))
    ink_character(t_live, keys, x, ground, r, look=INK_MAIN, ...)
"""
import math
from PIL import Image, ImageDraw
from stickman_rig import lerp, clamp
from toon import ToonRig, ToonTimeline, Painter, WHITE, chaikin
import color_world as CW

INK = (24, 22, 28)
PAPER = (250, 245, 232)
R = 2
BOIL_FPS = 10

INK_MAIN = dict(hair='tuft', acc=('scarf',), skin=(255, 252, 244), hair_col=INK, accent=(232, 59, 52),
                shirt=(255, 252, 244), pants=INK, shoes=INK)
INK_FRIEND = dict(hair='spiky', acc=('glasses', 'tie'), skin=(255, 252, 244), hair_col=INK, accent=(255, 196, 0),
                  shirt=(255, 252, 244), pants=INK, shoes=INK)


# ------------------------------------------------------------------ pen
def nz(x, seed):
    """Smooth 1-D noise in about [-1, 1]."""
    return 0.55 * math.sin(x * 0.71 + seed * 1.37) + 0.3 * math.sin(x * 1.63 + seed * 2.91) + 0.15 * math.sin(x * 3.1 + seed * 0.53)


def resample(pts, step):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        n = max(1, int(L / step))
        for k in range(1, n + 1):
            out.append((lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)))
    return out


def wobble(pts, amp, seed, step=6.0, closed=False):
    P = resample(pts, step)
    if amp <= 0 or len(P) < 3:
        return P
    out = []
    for i, p in enumerate(P):
        a, b = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        k = amp * nz(i * 0.55, seed)
        if not closed:
            k *= min(1.0, i / 2, (len(P) - 1 - i) / 2)        # ends stay where they were put
        out.append((p[0] - dy / L * k, p[1] + dx / L * k))
    return out


def stroke(d, pts, w, col=INK, seed=0, amp=0.7, var=0.1, taper=0.7, step=3.0):
    """Brush stroke: wobble, width that breathes along the line, slightly tapered ends."""
    P = wobble(pts, amp, seed, step)
    n = len(P)
    if n == 1:
        x, y = P[0]
        d.ellipse([(x - w / 2) * R, (y - w / 2) * R, (x + w / 2) * R, (y + w / 2) * R], fill=col)
        return
    for i in range(n):
        u = i / (n - 1)
        t = min(1.0, u / 0.18, (1 - u) / 0.18)
        wi = w * (1 + var * nz(i * 0.37, seed + 7.0)) * lerp(taper, 1.0, t)
        x, y = P[i]
        d.ellipse([(x - wi / 2) * R, (y - wi / 2) * R, (x + wi / 2) * R, (y + wi / 2) * R], fill=col)
        if i:
            d.line([(P[i - 1][0] * R, P[i - 1][1] * R), (x * R, y * R)], fill=col, width=max(1, int(wi * R)))


def shape(d, pts, fill, w, seed=0, amp=0.7, col=INK):
    """Closed inked shape: flat fill, then a wobbly brush outline."""
    P = wobble(list(pts) + [pts[0]], amp, seed, 6.0, closed=True)
    if fill is not None:
        d.polygon([(x * R, y * R) for x, y in P], fill=fill)
    if w > 0:
        stroke(d, P, w, col, seed + 3, amp=0.0, var=0.12, taper=1.0)


def rrect_pts(x, y, w, h, rad, n=5):
    rad = min(rad, w / 2, h / 2)
    pts = []
    for cx, cy, a0 in ((x + w - rad, y + rad, -90), (x + w - rad, y + h - rad, 0), (x + rad, y + h - rad, 90), (x + rad, y + rad, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


def ell_pts(cx, cy, rx, ry, n=32, ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + rx * math.cos(2 * math.pi * i / n) * c - ry * math.sin(2 * math.pi * i / n) * s,
             cy + rx * math.cos(2 * math.pi * i / n) * s + ry * math.sin(2 * math.pi * i / n) * c) for i in range(n)]


def through(a, m, b, off=(0.0, 0.0), n=18):
    """Quadratic curve from a to b that passes through m (plus an optional bend offset): one smooth limb."""
    cx = 2 * m[0] - (a[0] + b[0]) / 2 + off[0]
    cy = 2 * m[1] - (a[1] + b[1]) / 2 + off[1]
    return [((1 - u) ** 2 * a[0] + 2 * (1 - u) * u * cx + u * u * b[0],
             (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * cy + u * u * b[1]) for u in (i / (n - 1) for i in range(n))]


def mixc(a, b, u):
    return tuple(int(lerp(x, y, u)) for x, y in zip(a, b))


# ------------------------------------------------------------------ character
class InkRig(ToonRig):
    def __init__(self, r, look, seat_h=None):
        super().__init__(r, look, seat_h=seat_h)
        self.sh_w, self.sh_drop, self.hip_w = 0.07, 0.1, 0.07
        self.torso = 1.5 * r
        self.head_off = 1.42
        self.upper, self.fore = 0.92 * r, 0.86 * r
        self.arc = 0.2
        self.walk_swing, self.splay = 30, 14
        self.tl = None
        self.w = 0.17 * r                       # main line weight

    def drag(self, s, J, ground):
        """Joint velocities (per frame) for the bend-with-motion effect."""
        if self.tl is None:
            return {}
        t = s['_t']
        sp = self.tl.state(t - 1 / 30, self.r)
        Jp = self.joints(sp, sp['x'], ground)
        V = {}
        for k in ('l_el', 'r_el', 'l_kn', 'r_kn', 'chest', 'l_hand', 'r_hand', 'l_foot', 'r_foot', 'pelvis', 'head'):
            V[k] = (J[k][0] - Jp[k][0], J[k][1] - Jp[k][1])
        return V

    def limb(self, d, a, m, b, va, vm, vb, w, seed):
        """Curve a->m->b; the middle trails behind its own motion (relative to the ends) so limbs flex."""
        r = self.r
        rel = (vm[0] - (va[0] + vb[0]) / 2, vm[1] - (va[1] + vb[1]) / 2)
        k = -2.2
        off = (clamp(rel[0] * k, -0.5 * r, 0.5 * r), clamp(rel[1] * k, -0.5 * r, 0.5 * r))
        stroke(d, through(a, m, b, off), w, INK, seed)

    def draw(self, d, s, x, ground, R_=2):
        r, L = self.r, self.L
        pn = Painter(d, R)
        J = self.joints(s, x, ground)
        V = self.drag(s, J, ground)
        z = (0.0, 0.0)
        f = s['face']
        t = s.get('_t', 0.0)
        boil = int(t * BOIL_FPS)
        sd = boil * 13.0 + (7 if L.get('hair') == 'spiky' else 0)
        w = self.w
        ow = 0.075 * r
        # ground shadow: a few ink hatch strokes + soft tone
        px = J['pelvis'][0]
        sw = 0.8 * r * (1 - min(0.5, s['hop'] / (3 * r))) * (1 - 0.8 * clamp(s.get('seat', 0.0)))
        if sw > 0.1 * r and s.get('seat', 0.0) < 0.5:          # seated: the sofa hides the floor shadow
            d.ellipse([(px - sw) * R, (ground - 0.1 * r) * R, (px + sw) * R, (ground + 0.1 * r) * R], fill=(0, 0, 0, 40))
        # legs + feet
        for i, side in enumerate(('l', 'r')):
            hj, kn, ft = J[f'{side}_hipj'], J[f'{side}_kn'], J[f'{side}_foot']
            self.limb(d, hj, kn, ft, V.get('pelvis', z), V.get(f'{side}_kn', z), V.get(f'{side}_foot', z), w, sd + i * 3)
            fx, fy = ft
            stroke(d, [(fx - f * 0.05 * r, fy + 0.04 * r), (fx + f * 0.26 * r, fy + 0.08 * r)], w * 1.15, INK, sd + 11 + i, taper=0.9)
        # spine: a curve from pelvis to neck that bows with the lean and trails when the body moves
        pv, ch = J['pelvis'], J['chest']
        ux, uy = J['up']
        mid = (lerp(pv[0], ch[0], 0.5) - ux * 0.0 + (-uy) * 0.0, lerp(pv[1], ch[1], 0.5))
        bend = (s['lean'] + 6 * s.get('slump', 0.0)) * 0.006 * r
        mid = (mid[0] - f * 0.0 - bend * 1.0 * (1 if s['lean'] >= 0 else 1), mid[1])
        vc, vp = V.get('chest', z), V.get('pelvis', z)
        off = (clamp(-(vc[0] - vp[0]) * 1.5, -0.3 * r, 0.3 * r), 0.0)
        neck = (ch[0], ch[1])
        hd = J['head']
        top = (lerp(ch[0], hd[0], 0.35), lerp(ch[1], hd[1], 0.35))
        stroke(d, through(pv, mid, top, off), w * 1.05, INK, sd + 5)
        # tie / scarf hang from the neck
        if 'tie' in L['acc']:
            a = (lerp(ch[0], pv[0], 0.02), lerp(ch[1], pv[1], 0.02))
            b = (lerp(ch[0], pv[0], 0.55), lerp(ch[1], pv[1], 0.55))
            nx, ny = -uy, ux
            tie = [(a[0] + nx * 0.07 * r, a[1] + ny * 0.07 * r), (a[0] - nx * 0.07 * r, a[1] - ny * 0.07 * r),
                   (b[0] - nx * 0.14 * r + f * 0.08 * r, b[1] - ny * 0.14 * r), (b[0] + ux * 0.12 * r + f * 0.1 * r, b[1] + uy * 0.12 * r + 0.08 * r),
                   (b[0] + nx * 0.14 * r + f * 0.08 * r, b[1] + ny * 0.14 * r)]
            shape(d, tie, L['accent'], ow, sd + 17, amp=0.4)
        # head (behind the arms so hands can touch the face)
        self.ink_head(d, pn, s, J, ow, sd)
        if 'scarf' in L['acc']:
            self.ink_scarf(d, s, J, V, ow, sd)
        # arms
        two_hand_book = ('book' in (s.get('l_prop'), s.get('r_prop')) and s.get('l_to_final') in ('book_l', 'book_r')
                         and s.get('r_to_final') in ('book_l', 'book_r'))
        for i, side in enumerate(('l', 'r')):
            shp, el, hn = J[f'{side}_sh'], J[f'{side}_el'], J[f'{side}_hand']
            self.limb(d, shp, el, hn, V.get('chest', z), V.get(f'{side}_el', z), V.get(f'{side}_hand', z), w * 0.95, sd + 21 + i * 4)
        if two_hand_book:
            m = ((J['l_hand'][0] + J['r_hand'][0]) / 2, (J['l_hand'][1] + J['r_hand'][1]) / 2)
            self.book_open(pn, m, ow)
        for side in ('l', 'r'):
            el, hn = J[f'{side}_el'], J[f'{side}_hand']
            prop = s.get(f'{side}_prop')
            dx, dy = hn[0] - el[0], hn[1] - el[1]
            nn = math.hypot(dx, dy) or 1
            c = (hn[0] + dx / nn * 0.06 * r, hn[1] + dy / nn * 0.06 * r)
            if prop == 'phone':
                self.phone(pn, c, dx / nn, dy / nn, ow)
            elif prop == 'book' and not two_hand_book:
                self.book_closed(pn, c, dx / nn, dy / nn, ow)
            self.ink_hand(d, hn, dx / nn, dy / nn, s.get(f'{side}_hand', 'open'), side, f, sd + 31)
        # expression extras (sweat, !, ?, sparkles)
        cxh, cyh = J['head']
        for pts, c, wd in self._extras.face(s, cxh, cyh, J['head_ang'], extras=True, only_extras=True):
            col = INK if c == (22, 22, 22) else c
            if len(pts) > 1:
                stroke(d, pts, wd * 1.6, col, sd + 41, amp=0.4)
            else:
                pn.ell(pts[0][0], pts[0][1], wd * 1.2, wd * 1.2, col)

    def ink_hand(self, d, hn, ux, uy, kind, side, f, seed):
        r = self.r
        c = (hn[0] + ux * 0.05 * r, hn[1] + uy * 0.05 * r)
        if kind == 'fist':
            shape(d, ell_pts(c[0], c[1], 0.17 * r, 0.15 * r, 16), INK, 0, seed)
        elif kind == 'point':
            shape(d, ell_pts(c[0], c[1], 0.13 * r, 0.12 * r, 14), INK, 0, seed)
            stroke(d, [c, (c[0] + ux * 0.34 * r, c[1] + uy * 0.34 * r)], 0.08 * r, INK, seed + 1, taper=0.8)
        else:                                       # open / hold: round hand with a little thumb
            shape(d, ell_pts(c[0], c[1], 0.14 * r, 0.13 * r, 14), INK, 0, seed)
            sg = (1 if side == 'r' else -1) * f
            tx, ty = -uy * sg, ux * sg
            stroke(d, [(c[0] + tx * 0.08 * r, c[1] + ty * 0.08 * r),
                       (c[0] + tx * 0.2 * r + ux * 0.08 * r, c[1] + ty * 0.2 * r + uy * 0.08 * r)], 0.07 * r, INK, seed + 2)

    def ink_head(self, d, pn, s, J, ow, sd):
        r, L = self.r, self.L
        cx, cy = J['head']
        ang = math.radians(J['head_ang'])
        f = s['face']
        c, sn = math.cos(ang), math.sin(ang)

        def Q(u, v):
            return (cx + u * r * c - v * r * sn, cy + u * r * sn + v * r * c)
        fx = 0.16 * f
        hp = [Q(math.cos(2 * math.pi * i / 36) * 1.0 * (1.0 + 0.04 * max(0.0, math.sin(2 * math.pi * i / 36))),
                math.sin(2 * math.pi * i / 36) * 0.96) for i in range(36)]
        shape(d, hp, L['skin'], self.w * 0.8, sd + 51, amp=0.5)
        pn.ell(*Q(-0.55 + fx, 0.38), 0.16 * r, 0.08 * r, (250, 170, 170))
        pn.ell(*Q(0.55 + fx, 0.38), 0.16 * r, 0.08 * r, (250, 170, 170))
        if L['hair'] == 'tuft':
            for k, (a, b, e) in enumerate((((-0.12, -0.95), (-0.3, -1.45), (-0.05, -1.62)),
                                           ((0.05, -0.97), (0.12, -1.5), (0.42, -1.58)),
                                           ((0.2, -0.93), (0.55, -1.25), (0.62, -1.05)))):
                sw = 0.04 * math.sin(s.get('_t', 0.0) * 3 + k)
                stroke(d, through(Q(*a), Q(b[0] + sw, b[1]), Q(e[0] + sw, e[1]), n=12), 0.11 * r, INK, sd + 61 + k, taper=0.35)
        elif L['hair'] == 'spiky':
            t = s.get('_t', 0.0)
            sw = 0.03 * math.sin(t * 3)
            pts = [Q(-1.0, -0.05), Q(-0.98, -0.55), Q(-0.92, -0.85), Q(-0.72 + sw, -1.32), Q(-0.48, -0.98), Q(-0.2 + sw, -1.46),
                   Q(0.05, -1.02), Q(0.35 + sw, -1.42), Q(0.52, -0.96), Q(0.86 + sw, -1.2), Q(0.92, -0.75), Q(1.0, -0.08),
                   Q(0.84, -0.45), Q(0.5, -0.56), Q(0.15, -0.5), Q(-0.25, -0.56), Q(-0.65, -0.48), Q(-0.86, -0.35)]
            shape(d, pts, INK, 0.05 * r, sd + 71, amp=0.3)
        self.eyes(pn, Q, s, fx, ow)
        self.mouth(pn, Q, s, fx, ow)
        if 'glasses' in L['acc']:
            for su in (-1, 1):
                q = Q(su * 0.36 + fx, -0.02)
                stroke(d, ell_pts(q[0], q[1], 0.28 * r, 0.26 * r, 24) + [ell_pts(q[0], q[1], 0.28 * r, 0.26 * r, 24)[0]],
                       0.075 * r, INK, sd + 81 + su, amp=0.2, taper=1.0)
            stroke(d, [Q(-0.08 + fx, -0.06), Q(0.08 + fx, -0.06)], 0.06 * r, INK, sd + 85)

    def ink_scarf(self, d, s, J, V, ow, sd):
        r, L = self.r, self.L
        f = s['face']
        t = s.get('_t', 0.0)
        ch, hd = J['chest'], J['head']
        nk = (lerp(ch[0], hd[0], 0.3), lerp(ch[1], hd[1], 0.3))
        wrap = ell_pts(nk[0], nk[1], 0.32 * r, 0.13 * r, 20, ang=math.radians(J['head_ang'] * 0.4))
        vx = V.get('chest', (0, 0))[0]
        fl = clamp(abs(vx) / (0.06 * r), 0, 1)
        ph = math.sin(t * 7) * (0.06 + 0.1 * fl) * r
        base = (nk[0] - f * 0.18 * r, nk[1] + 0.05 * r)
        end = (base[0] - f * (0.25 + 0.6 * fl) * r, base[1] + (0.75 - 0.45 * fl) * r + ph)
        midp = (lerp(base[0], end[0], 0.5) - f * 0.12 * r, lerp(base[1], end[1], 0.5) + ph * 0.5)
        c = through(base, midp, end, n=12)
        tail = [(p[0] + 0.1 * r, p[1]) for p in c] + [(p[0] - 0.1 * r, p[1]) for p in c[::-1]]
        shape(d, tail, L['accent'], ow, sd + 91, amp=0.4)
        shape(d, wrap, L['accent'], ow, sd + 93, amp=0.4)


def ink_character(t_live, keys, x, ground, r, look, speech=(), mirror=False, seed=0, t_end=1e9, seat_h=None):
    tl = ToonTimeline(keys, x, seed=seed, mirror=mirror, speech=speech)
    rig = InkRig(r, look, seat_h=seat_h)
    rig.tl = tl
    CW.ACTORS.append(dict(t0=t_live, t1=t_end, tl=tl, rig=rig, ground=ground, r=r, toon=True))
    return tl


# ------------------------------------------------------------------ sets
def ink_living_room(sky=0.0, W=720, H=1280, floor_y=760, door=False):
    """The living room, drawn in ink with flat washes. Same layout as color_world.living_room (sofa seat 756).
    door=True adds the kitchen doorway on the right (the lamp moves next to the sofa)."""
    im = Image.new('RGB', (W * R, H * R), PAPER)
    d = ImageDraw.Draw(im, 'RGBA')
    night = clamp((sky - 0.45) / 0.55)
    tint = lambda c, k=0.42: mixc(c, (60, 66, 128), night * k)     # evening: cool blue cast, colours kept
    lw = 4.2                                            # set line weight (thinner than the characters)
    wall, floor = tint((247, 232, 206)), tint((232, 196, 148))
    d.rectangle([0, 0, W * R, floor_y * R], fill=wall)
    # hand-drawn wallpaper: little ink flowers in a loose grid
    for i in range(42):
        x, y = (i * 97) % (W - 20) + 10 + (i // 7 % 2) * 30, 30 + (i // 7) * 112
        if y < floor_y - 40:
            c = tint((226, 200, 160))
            for k in range(4):
                a = math.pi / 2 * k + 0.4
                stroke(d, [(x, y), (x + 7 * math.cos(a), y + 7 * math.sin(a))], 2.2, c, 300 + i * 4 + k, amp=0)
    d.rectangle([0, floor_y * R, W * R, H * R], fill=floor)
    stroke(d, [(-10, floor_y), (W + 10, floor_y)], lw * 1.2, INK, 1, amp=1.0)
    stroke(d, [(-10, floor_y - 16), (W + 10, floor_y - 16)], lw * 0.7, INK, 2, amp=0.8)     # skirting board
    for k, y in enumerate((806, 862, 930, 1010, 1100, 1200)):
        stroke(d, [(-10, y), (W + 10, y + 3)], 2.2, tint((176, 132, 84)), 10 + k, amp=1.2)
        for j in range(3):
            x = (k * 157 + j * 263) % W
            stroke(d, [(x, y + 3), (x + 2, y + 40 + k * 8)], 2.0, tint((176, 132, 84)), 20 + k * 3 + j, amp=0.4)
    # window with the sky behind it
    wx, wy, ww, wh = 70, 250, 220, 250
    if sky < 0.5:
        s_top, s_bot = mixc((120, 196, 244), (140, 110, 200), sky * 2), mixc((178, 224, 250), (255, 170, 120), sky * 2)
    else:
        s_top, s_bot = mixc((140, 110, 200), (22, 26, 60), (sky - 0.5) * 2), mixc((255, 170, 120), (40, 46, 96), (sky - 0.5) * 2)
    view = Image.new('RGB', (ww * R, wh * R))
    v = ImageDraw.Draw(view, 'RGBA')
    for y in range(wh):
        v.line([(0, y * R), (ww * R, y * R)], fill=mixc(s_top, s_bot, y / wh), width=R)
    if sky < 0.75:
        sy_ = 60 + sky * 240
        sun = mixc((255, 214, 64), (255, 120, 60), clamp(sky * 1.6))
        shape(v, ell_pts(150, sy_, 26, 26, 20), sun, 3.4, 400)
        for k in range(8):
            a = 2 * math.pi * k / 8 + 0.3
            stroke(v, [(150 + math.cos(a) * 34, sy_ + math.sin(a) * 34), (150 + math.cos(a) * 46, sy_ + math.sin(a) * 46)], 3.0, INK, 410 + k)
        if sky < 0.4:
            for cx_, cy_ in ((60, 70), (176, 140)):
                pts = ell_pts(cx_, cy_, 34, 13, 24)
                shape(v, [(p[0], p[1] - 9 * max(0.0, -math.sin(math.atan2(p[1] - cy_, p[0] - cx_)) * 1.0) * abs(math.sin(3 * math.atan2(p[1] - cy_, p[0] - cx_))))
                          for p in pts], (255, 255, 255), 3.0, 420 + cx_)
    if sky > 0.55:
        a = clamp((sky - 0.55) / 0.3)
        moon = mixc(s_top, (255, 244, 200), a)
        shape(v, [(70 + 22 * math.cos(u), 62 + 22 * math.sin(u)) for u in [math.radians(60 + 240 * i / 20) for i in range(21)]] +
              [(82 + 16 * math.cos(u), 56 + 18 * math.sin(u)) for u in [math.radians(270 - 230 * i / 16) for i in range(17)]],
              moon, 3.0 * a, 430)
        for i in range(10):
            sx_, sy2 = 24 + (i * 47) % (ww - 40), 20 + (i * 31) % (wh // 2)
            c = mixc(s_top, (255, 250, 220), a)
            sz = 3.5 + (i % 3) * 1.5
            v.polygon([((sx_ + dx_) * R, (sy2 + dy_) * R) for dx_, dy_ in ((0, -sz), (sz * 0.3, -sz * 0.3), (sz, 0), (sz * 0.3, sz * 0.3),
                                                                          (0, sz), (-sz * 0.3, sz * 0.3), (-sz, 0), (-sz * 0.3, -sz * 0.3))], fill=c)
    hills = mixc((140, 204, 120), (24, 56, 40), sky)
    shape(v, ell_pts(40, wh + 20, 120, 80, 40), hills, 3.4, 460)
    shape(v, ell_pts(200, wh + 34, 130, 82, 40), mixc(hills, (0, 0, 0), 0.12), 3.4, 461)
    im.paste(view, (wx * R, wy * R))
    shape(d, rrect_pts(wx - 12, wy - 12, ww + 24, wh + 24, 6), None, lw * 1.2, 470)
    shape(d, rrect_pts(wx, wy, ww, wh, 2), None, lw * 0.8, 471)
    stroke(d, [(wx + ww / 2, wy), (wx + ww / 2, wy + wh)], lw * 1.2, INK, 472)
    stroke(d, [(wx, wy + wh / 2), (wx + ww, wy + wh / 2)], lw * 1.2, INK, 473)
    shape(d, rrect_pts(wx - 26, wy + wh + 10, ww + 52, 16, 4), tint((255, 250, 240)), lw, 474)
    # curtains
    for side, x0 in ((-1, wx - 40), (1, wx + ww + 8)):
        pts = [(x0, wy - 30), (x0 + 32, wy - 30), (x0 + 30 + side * 4, wy + wh + 6), (x0 + 2 - side * 6, wy + wh + 10)]
        shape(d, pts, tint((120, 170, 210)), lw * 0.8, 480 + side)
        for k in (10, 21):
            stroke(d, [(x0 + k, wy - 26), (x0 + k + side * 3, wy + wh)], 1.8, INK, 485 + k + side, amp=0.9)
    stroke(d, [(wx - 56, wy - 30), (wx + ww + 56, wy - 30)], lw * 1.1, INK, 490)
    # shelf with books, a plant and a clock
    shape(d, rrect_pts(450, 380, 222, 14, 3), tint((170, 112, 70)), lw, 500)
    bx = 462
    for i, (bw, bh, c) in enumerate(((22, 70, (231, 111, 81)), (18, 60, (42, 157, 143)), (26, 76, (244, 162, 97)),
                                    (20, 64, (64, 92, 120)), (24, 54, (233, 196, 106)))):
        shape(d, rrect_pts(bx, 380 - bh, bw, bh, 2), tint(c), lw * 0.75, 510 + i, amp=0.4)
        stroke(d, [(bx + 4, 380 - bh + 12), (bx + bw - 4, 380 - bh + 12)], 1.6, INK, 520 + i, amp=0.2)
        bx += bw + 4
    shape(d, ell_pts(620, 344, 28, 28, 28), tint((255, 250, 236)), lw, 530)
    stroke(d, [(620, 344), (620, 326)], 3.2, INK, 531)
    stroke(d, [(620, 344), (633, 351)], 3.2, INK, 532)
    lx = 520 if door else 640
    if door:                                            # kitchen doorway: warm light, a fridge and a hanging pan inside
        dx0, dx1, dy0 = 566, 704, 430
        d.rectangle([dx0 * R, dy0 * R, dx1 * R, floor_y * R], fill=tint((255, 236, 186), 0.3))
        shape(d, rrect_pts(612, 500, 70, 200, 8), tint((236, 244, 250), 0.3), lw * 0.8, 700)
        stroke(d, [(612, 580), (682, 580)], 2.4, INK, 701)
        stroke(d, [(622, 530), (622, 560)], 3.0, INK, 702)
        stroke(d, [(622, 600), (622, 640)], 3.0, INK, 703)
        stroke(d, [(dx0, floor_y - 2), (dx1, floor_y - 2)], lw, INK, 704)
        shape(d, [(dx0 - 10, dy0 - 12), (dx1 + 10, dy0 - 12), (dx1 + 10, floor_y), (dx1 - 2, floor_y), (dx1 - 2, dy0),
                  (dx0 + 2, dy0), (dx0 + 2, floor_y), (dx0 - 10, floor_y)], tint((255, 250, 240)), lw, 705)
    # floor lamp
    stroke(d, [(lx, floor_y + 120), (lx, 560)], lw * 1.3, INK, 540, amp=0.4)
    shape(d, ell_pts(lx, floor_y + 122, 34, 9, 20), tint((60, 70, 90)), lw * 0.8, 541)
    shape(d, [(lx - 40, 560), (lx + 40, 560), (lx + 24, 500), (lx - 24, 500)], tint((255, 207, 112), 0.2), lw, 542)
    if night > 0:
        d.polygon([((lx - 36) * R, 562 * R), ((lx + 36) * R, 562 * R), ((lx + 80) * R, 760 * R), ((lx - 80) * R, 760 * R)], fill=(255, 232, 150, int(110 * night)))
    # rug
    shape(d, ell_pts(360, floor_y + 230, 300, 55, 48), tint((150, 140, 230)), lw, 550)
    shape(d, ell_pts(360, floor_y + 230, 250, 36, 40), None, 2.4, 551)
    for k in range(12):
        a = 2 * math.pi * k / 12
        x, y = 360 + 272 * math.cos(a), floor_y + 230 + 45 * math.sin(a)
        stroke(d, [(x - 5, y - 3), (x + 5, y + 3)], 2.0, INK, 552 + k, amp=0)
    # sofa
    sofa, sofa_d = tint((240, 128, 98)), tint((214, 96, 70))
    shape(d, rrect_pts(40, 640, 420, 140, 26), sofa_d, lw * 1.2, 600)
    shape(d, rrect_pts(62, 660, 185, 110, 20), sofa, lw, 601)
    shape(d, rrect_pts(253, 660, 185, 110, 20), sofa, lw, 602)
    shape(d, rrect_pts(40, 770, 420, 90, 16), sofa_d, lw * 1.2, 603)
    shape(d, rrect_pts(60, 756, 190, 40, 14), sofa, lw, 604)
    shape(d, rrect_pts(250, 756, 190, 40, 14), sofa, lw, 605)
    shape(d, rrect_pts(14, 712, 56, 150, 22), sofa_d, lw * 1.2, 606)
    shape(d, rrect_pts(430, 712, 56, 150, 22), sofa_d, lw * 1.2, 607)
    for x in (58, 440):
        shape(d, rrect_pts(x, 858, 14, 26, 3), tint((90, 58, 38)), lw * 0.8, 608 + x)
    for k in range(6):                                    # stitching
        x = 80 + k * 62
        stroke(d, [(x, 820), (x + 12, 820)], 1.8, INK, 620 + k, amp=0)
    shape(d, ell_pts(380, 730, 34, 30, 26), tint((255, 209, 102)), lw, 630)
    stroke(d, [(358, 722), (400, 736)], 2.0, INK, 631)
    return im

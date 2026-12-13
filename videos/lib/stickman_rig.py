#!/usr/bin/env python3
"""Expressive stickman rig for B9-look whiteboard videos.

A character is a skeleton driven by joint angles (a *pose*) plus a *face* (eyes, brows, mouth, extras).
Angles are in degrees, measured from straight down: 0 = down, 90 = screen-right, -90 = screen-left, 180 = up.
Elbow/knee angles are relative to their parent limb.  Coordinates are logical canvas units.

    rig = Rig(r=40)
    paths = rig.paths(state, x=640, ground=520)   # -> [(points, color, width), ...]

`state` = dict(pose fields + face fields).  `Timeline` interpolates poses/emotions over time and adds
life: breathing, blinks, wave/flail cycles, hops with squash & stretch.
"""
import math

INK = (22, 22, 22)
RED = (184, 41, 36)
GRAY = (135, 138, 144)
BLUE = (70, 120, 200)

# ---------------------------------------------------------------- poses
BASE = dict(lean=0.0, tilt=0.0, slump=0.0, look=(0.0, 0.0), hop=0.0, squash=0.0,
            l_sh=-20.0, l_el=-6.0, r_sh=20.0, r_el=6.0,
            l_hip=-17.0, l_kn=0.0, r_hip=17.0, r_kn=0.0,
            wave=0.0, flail=0.0, bounce=0.0, shake=0.0)

POSES = {
    'idle':      {},
    'wave':      dict(r_sh=118, r_el=42, wave=1.0, tilt=-6),
    'point':     dict(r_sh=96, r_el=-4, lean=4),
    'think':     dict(r_sh=135, r_el=165, l_sh=-16, l_el=-4, tilt=-10, look=(0.35, -0.45)),
    'shrug':     dict(l_sh=-62, l_el=-88, r_sh=62, r_el=88, tilt=8),
    'celebrate': dict(l_sh=-152, l_el=-12, r_sh=152, r_el=12, l_hip=-24, r_hip=24, bounce=1.0),
    'sad':       dict(l_sh=-12, l_el=-2, r_sh=12, r_el=2, slump=1.0, tilt=10, look=(0.0, 0.55), l_hip=-12, r_hip=12),
    'shock':     dict(l_sh=-128, l_el=-35, r_sh=128, r_el=35, lean=-5, l_hip=-24, r_hip=24, look=(0.0, -0.2)),
    'angry':     dict(l_sh=-50, l_el=78, r_sh=50, r_el=-78, lean=3, l_hip=-24, r_hip=24, shake=1.0),
    'facepalm':  dict(r_sh=130, r_el=101, l_sh=-14, tilt=12, slump=0.6),
    'watch':     dict(l_sh=-30, l_el=126, r_sh=14, look=(-0.35, 0.45), tilt=8),
    'panic':     dict(l_sh=-150, l_el=-40, r_sh=150, r_el=40, flail=1.0, l_hip=-26, r_hip=26, bounce=0.6),
    'proud':     dict(l_sh=-50, l_el=78, r_sh=50, r_el=-78, lean=0, tilt=-8, l_hip=-22, r_hip=22),
    'tired':     dict(l_sh=-10, r_sh=10, l_el=0, r_el=0, slump=1.3, tilt=16, l_hip=-12, r_hip=12),
    'scratch':   dict(r_sh=150, r_el=88, tilt=10, look=(-0.3, -0.35)),
    'shy':       dict(r_sh=150, r_el=92, l_sh=-25, l_el=40, tilt=-12, look=(-0.4, 0.3)),
    'fists':     dict(l_sh=-70, l_el=-105, r_sh=70, r_el=105, shake=1.0, l_hip=-22, r_hip=22),
    'reach':     dict(r_sh=110, r_el=-10, l_sh=-35, lean=8, look=(0.5, 0.0)),
    'hold':      dict(l_sh=-55, l_el=95, r_sh=55, r_el=-95),          # holding something in front
}

# ---------------------------------------------------------------- faces
EMOTIONS = {
    'neutral':     dict(eyes='dot', brows=None, mouth='smile', extras=()),
    'happy':       dict(eyes='happy', brows=None, mouth='grin', extras=()),
    'excited':     dict(eyes='sparkle', brows='raised', mouth='grin', extras=('sparkles',)),
    'proud':       dict(eyes='happy', brows='raised', mouth='smirk', extras=('sparkles',)),
    'sad':         dict(eyes='sad', brows='worried', mouth='frown', extras=('tear',)),
    'angry':       dict(eyes='dot', brows='angry', mouth='teeth', extras=('anger',)),
    'surprised':   dict(eyes='wide', brows='raised', mouth='o', extras=('!',)),
    'scared':      dict(eyes='wide', brows='worried', mouth='wobble', extras=('sweat', 'sweat2')),
    'confused':    dict(eyes='uneven', brows='uneven', mouth='flat', extras=('?',)),
    'embarrassed': dict(eyes='closed', brows='worried', mouth='wobble', extras=('blush', 'sweat')),
    'tired':       dict(eyes='half', brows=None, mouth='flat', extras=('zzz',)),
    'frustrated':  dict(eyes='squint', brows='angry', mouth='frown', extras=('anger', 'steam')),
    'thinking':    dict(eyes='dot', brows='uneven', mouth='flat', extras=('dots',)),
    'bored':       dict(eyes='half', brows=None, mouth='flat', extras=()),
    'determined':  dict(eyes='dot', brows='angry', mouth='smirk', extras=()),
    'love':        dict(eyes='happy', brows=None, mouth='grin', extras=('hearts',)),
}


def D(a):
    a = math.radians(a)
    return math.sin(a), math.cos(a)


def lerp(a, b, u):
    return a + (b - a) * u


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_io(u):
    u = clamp(u)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def ease_back(u, s=1.6):
    """Ease-out with overshoot (cartoon settle)."""
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


def arc(cx, cy, rx, ry, d0, d1, n=12):
    return [(cx + math.cos(math.radians(d0 + (d1 - d0) * i / n)) * rx,
             cy + math.sin(math.radians(d0 + (d1 - d0) * i / n)) * ry) for i in range(n + 1)]


def full_pose(name, **over):
    p = dict(BASE)
    p.update(POSES[name])
    p.update(over)
    return p


class Rig:
    def __init__(self, r=40, ink=INK, width=3.0):
        self.r, self.ink, self.w = r, ink, width
        self.torso, self.neck = 2.45 * r, 0.32 * r
        self.upper, self.fore = 1.18 * r, 1.08 * r
        self.thigh, self.shin = 1.25 * r, 1.25 * r

    # ------------------------------------------------ skeleton
    def joints(self, s, x, ground):
        r = self.r
        sq = s.get('squash', 0.0)                    # +squash = flatten, -squash = stretch
        sy, sx = 1 - 0.18 * sq, 1 + 0.12 * sq
        leg = (self.thigh + self.shin) * math.cos(math.radians((abs(s['l_hip']) + abs(s['r_hip'])) / 2)) * sy
        hip = (x + s.get('shake_dx', 0.0), ground - leg - s['hop'])
        slump = s['slump']
        lean = s['lean'] + 3 * slump
        tl = self.torso * sy * (1 - 0.06 * slump)
        ux, uy = math.sin(math.radians(lean)), -math.cos(math.radians(lean))
        neck = (hip[0] + ux * tl, hip[1] + uy * tl)
        sh = (hip[0] + ux * tl * 0.8, hip[1] + uy * tl * 0.8)
        hd = lean + s['tilt'] + 10 * slump
        hx, hy = math.sin(math.radians(hd)), -math.cos(math.radians(hd))
        head = (neck[0] + hx * (self.neck + r) * (1 - 0.25 * slump), neck[1] + hy * (self.neck + r) * (1 - 0.25 * slump))
        J = dict(hip=hip, neck=neck, sh=sh, head=head, head_ang=hd)
        for side in ('l', 'r'):
            a1 = s[f'{side}_sh']
            a2 = a1 + s[f'{side}_el']
            e = (sh[0] + D(a1)[0] * self.upper * sx, sh[1] + D(a1)[1] * self.upper)
            h = (e[0] + D(a2)[0] * self.fore * sx, e[1] + D(a2)[1] * self.fore)
            J[f'{side}_el'], J[f'{side}_hand'] = e, h
            b1 = s[f'{side}_hip']
            b2 = b1 + s[f'{side}_kn']
            k = (hip[0] + D(b1)[0] * self.thigh * sx, hip[1] + D(b1)[1] * self.thigh * sy)
            f = (k[0] + D(b2)[0] * self.shin * sx, k[1] + D(b2)[1] * self.shin * sy)
            J[f'{side}_kn'], J[f'{side}_foot'] = k, f
        return J

    # ------------------------------------------------ drawing
    def paths(self, s, x, ground, ground_line=True):
        r, ink, w = self.r, self.ink, self.w
        J = self.joints(s, x, ground)
        out = []
        cx, cy = J['head']
        out.append((circle(cx, cy, r, 40), ink, w))
        out.append(([J['neck'], J['hip']], ink, w))
        for side in ('l', 'r'):
            out.append(([J['sh'], J[f'{side}_el'], J[f'{side}_hand']], ink, w))
            out.append(([J['hip'], J[f'{side}_kn'], J[f'{side}_foot']], ink, w))
        if ground_line:
            out.append(([(x - 2.2 * r, ground + 2), (x + 2.2 * r, ground + 2)], GRAY, 2.2))
        out += self.face(s, cx, cy, J['head_ang'])
        return out

    def face(self, s, cx, cy, ang):
        r, ink = self.r, self.ink
        th = math.radians(ang)
        c, sn = math.cos(th), math.sin(th)
        lx, ly = s['look']

        def P(u, v):       # head-local (unit r) -> canvas, rotated with head
            u, v = u * r, v * r
            return cx + u * c - v * sn, cy + u * sn + v * c

        def poly(pts, col=ink, wd=2.6):
            return ([P(u, v) for u, v in pts], col, wd)
        out = []
        ex, ey, sep = lx * 0.18, ly * 0.14, 0.34
        eyes = s['eyes']
        if s.get('blink', 0) > 0.5 and eyes in ('dot', 'wide', 'uneven', 'sparkle'):
            eyes = 'closed'
        for k, sx in enumerate((-1, 1)):
            u0, v0 = sx * sep + ex, -0.12 + ey
            if eyes == 'dot':
                out.append(poly([(u0, v0 - 0.1), (u0, v0 + 0.1)]))
            elif eyes == 'uneven':
                h = 0.14 if k else 0.07
                out.append(poly([(u0, v0 - h), (u0, v0 + h)]))
            elif eyes == 'wide':
                out.append(poly(ellipse(u0, v0, 0.12, 0.15, 14), wd=2.4))
                out.append(poly([(u0 + lx * 0.04, v0 + ly * 0.04 - 0.02), (u0 + lx * 0.04, v0 + ly * 0.04 + 0.03)], wd=3.4))
            elif eyes == 'closed':
                out.append(poly([(u0 - 0.1, v0 + 0.02), (u0 + 0.1, v0 + 0.02)]))
            elif eyes == 'half':
                out.append(poly([(u0 - 0.11, v0), (u0 + 0.11, v0)]))
                out.append(poly(arc(u0, v0, 0.09, 0.08, 20, 160, 8), wd=2.2))
            elif eyes == 'happy':
                out.append(poly(arc(u0, v0 + 0.06, 0.11, 0.11, 200, 340, 8)))
            elif eyes == 'sad':
                out.append(poly(arc(u0, v0 - 0.05, 0.1, 0.09, 30, 150, 8)))
            elif eyes == 'squint':
                out.append(poly([(u0 - 0.11, v0 - 0.04 * sx), (u0 + 0.11, v0 + 0.04 * sx)]))
            elif eyes == 'sparkle':
                for a in (0, 90):
                    dx, dy = math.cos(math.radians(a)) * 0.1, math.sin(math.radians(a)) * 0.1
                    out.append(poly([(u0 - dx, v0 - dy), (u0 + dx, v0 + dy)], wd=2.4))
        b = s['brows']
        for k, sx in enumerate((-1, 1)):
            u0, v0 = sx * sep + ex, -0.42 + ey
            if b == 'raised':
                out.append(poly(arc(u0, v0 + 0.02, 0.12, 0.06, 200, 340, 6), wd=2.3))
            elif b == 'angry':      # inner ends down
                out.append(poly([(u0 + 0.13 * sx, v0 - 0.06), (u0 - 0.11 * sx, v0 + 0.07)], wd=2.5))
            elif b == 'worried':    # inner ends up
                out.append(poly([(u0 + 0.13 * sx, v0 + 0.06), (u0 - 0.11 * sx, v0 - 0.06)], wd=2.3))
            elif b == 'uneven' and k == 1:
                out.append(poly(arc(u0, v0 - 0.04, 0.12, 0.07, 200, 340, 6), wd=2.3))
        m = s['mouth']
        mu, mv = ex * 0.6, 0.36 + ey * 0.5
        o = s.get('talk', 0.0)
        if o > 0.05 and m not in ('o',):
            out.append(poly(ellipse(mu, mv, 0.2, 0.05 + 0.13 * o, 18), wd=2.4))
        elif m == 'smile':
            out.append(poly(arc(mu, mv - 0.1, 0.3, 0.2, 25, 155, 10)))
        elif m == 'grin':
            pts = arc(mu, mv - 0.1, 0.34, 0.3, 10, 170, 14)
            out.append(poly(pts + [pts[0]]))
        elif m == 'smirk':
            out.append(poly([(mu - 0.25, mv + 0.02), (mu + 0.05, mv + 0.06)] + arc(mu + 0.12, mv - 0.06, 0.14, 0.12, 100, -10, 6)))
        elif m == 'frown':
            out.append(poly(arc(mu, mv + 0.18, 0.26, 0.16, 205, 335, 10)))
        elif m == 'o':
            out.append(poly(ellipse(mu, mv + 0.02, 0.11, 0.14, 14)))
        elif m == 'flat':
            out.append(poly([(mu - 0.2, mv), (mu + 0.2, mv)]))
        elif m == 'wobble':
            out.append(poly([(mu - 0.26 + i * 0.052, mv + (0.04 if i % 2 else -0.03)) for i in range(11)], wd=2.3))
        elif m == 'teeth':
            out.append(poly(rect_pts(mu - 0.26, mv - 0.08, 0.52, 0.18)))
            out.append(poly([(mu - 0.26, mv + 0.01), (mu + 0.26, mv + 0.01)], wd=2.0))
        # extras (canvas-space, around the head)
        t = s.get('_t', 0.0)
        for ext in s['extras']:
            out += self.extra(ext, cx, cy, t, P)
        return out

    def extra(self, ext, cx, cy, t, P):
        r = self.r
        if ext == '!':
            return [([(cx + 1.25 * r, cy - 1.55 * r), (cx + 1.18 * r, cy - 0.85 * r)], RED, 3.2),
                    (circle(cx + 1.15 * r, cy - 0.62 * r, 0.05 * r, 6), RED, 3.4)]
        if ext == '?':
            return [(arc(cx + 1.2 * r, cy - 1.3 * r, 0.3 * r, 0.3 * r, 200, 420, 12), INK, 3.0),
                    ([(cx + 1.2 * r, cy - 1.0 * r), (cx + 1.2 * r, cy - 0.72 * r)], INK, 3.0),
                    (circle(cx + 1.2 * r, cy - 0.5 * r, 0.05 * r, 6), INK, 3.4)]
        if ext in ('sweat', 'sweat2'):
            k = 0 if ext == 'sweat' else 1
            u, v = (1.05, -0.55) if k == 0 else (-1.12, -0.25)
            drip = (t * 0.6 + k * 0.5) % 1.0 * 0.25
            x0, y0 = P(u, v + drip)
            return [(drop(x0, y0, 0.16 * r), BLUE, 2.4)]
        if ext == 'tear':
            x0, y0 = P(0.34, 0.1 + (t * 0.8 % 1.0) * 0.5)
            return [(drop(x0, y0, 0.12 * r), BLUE, 2.2)]
        if ext == 'blush':
            out = []
            for sx in (-1, 1):
                for i in range(3):
                    a, b = P(sx * 0.5 - 0.1 + i * 0.09, 0.12), P(sx * 0.5 - 0.15 + i * 0.09, 0.24)
                    out.append(([a, b], RED, 2.0))
            return out
        if ext == 'anger':
            x0, y0 = cx + 0.9 * r, cy - 1.0 * r
            p = 1 + 0.12 * math.sin(t * 14)
            out = []
            for a in (45, 135, 225, 315):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                out.append(([(x0 + ca * 0.08 * r * p, y0 + sa * 0.08 * r * p), (x0 + ca * 0.3 * r * p, y0 + sa * 0.3 * r * p)], RED, 3.0))
            return out
        if ext == 'steam':
            out = []
            for sx in (-1, 1):
                ph = (t * 1.5) % 1.0
                x0, y0 = cx + sx * 1.15 * r, cy - 0.9 * r - ph * 0.4 * r
                out.append(([(x0 + math.sin(i * 1.3 + t * 6) * 0.08 * r, y0 - i * 0.07 * r) for i in range(7)], GRAY, 2.2))
            return out
        if ext == 'zzz':
            out = []
            for i in range(3):
                ph = (t * 0.5 + i * 0.33) % 1.0
                s = (0.18 + 0.1 * i) * r
                x0, y0 = cx + (0.9 + 0.35 * i) * r + ph * 0.2 * r, cy - (1.0 + 0.45 * i) * r - ph * 0.3 * r
                out.append(([(x0, y0), (x0 + s, y0), (x0, y0 + s), (x0 + s, y0 + s)], GRAY, 2.2))
            return out
        if ext == 'sparkles':
            out = []
            for (u, v, k) in ((1.3, -1.1, 0.0), (-1.35, -0.8, 0.4), (1.5, -0.3, 0.8)):
                p = 0.6 + 0.4 * abs(math.sin(t * 4 + k * 5))
                x0, y0 = cx + u * r, cy + v * r
                for a in (0, 90):
                    dx, dy = math.cos(math.radians(a)) * 0.16 * r * p, math.sin(math.radians(a)) * 0.16 * r * p
                    out.append(([(x0 - dx, y0 - dy), (x0 + dx, y0 + dy)], RED, 2.2))
            return out
        if ext == 'hearts':
            out = []
            for i, (u, v) in enumerate(((1.3, -1.1), (-1.3, -1.0))):
                ph = (t * 0.7 + i * 0.5) % 1.0
                out.append((heart(cx + u * r, cy + v * r - ph * 0.3 * r, 0.22 * r), RED, 2.3))
            return out
        if ext == 'dots':
            n = int(t * 3) % 4
            return [(circle(cx + (0.95 + 0.25 * i) * r, cy - 1.25 * r - 0.12 * i * r, 0.05 * r, 6), INK, 3.2) for i in range(n)]
        return []


# ---------------------------------------------------------------- geometry helpers
def circle(cx, cy, rr, n=36):
    return [(cx + math.cos(-1.6 + i / n * math.pi * 2.03) * rr, cy + math.sin(-1.6 + i / n * math.pi * 2.03) * rr) for i in range(n + 1)]


def ellipse(cx, cy, rx, ry, n=16):
    return [(cx + math.cos(i / n * math.pi * 2) * rx, cy + math.sin(i / n * math.pi * 2) * ry) for i in range(n + 1)]


def rect_pts(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


def drop(x, y, s):
    return [(x, y - s * 1.4)] + arc(x, y, s, s, -30, 210, 12) + [(x, y - s * 1.4)]


def heart(cx, cy, s):
    pts = []
    for i in range(29):
        t = math.pi * 2 * i / 28
        pts.append((cx + 16 * math.sin(t) ** 3 * s / 16,
                    cy - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * s / 16))
    return pts


# ---------------------------------------------------------------- acting timeline
ANGLE_KEYS = ('lean', 'tilt', 'slump', 'l_sh', 'l_el', 'r_sh', 'r_el', 'l_hip', 'l_kn', 'r_hip', 'r_kn',
              'wave', 'flail', 'bounce', 'shake')


class Timeline:
    """Keyframed acting.  keys: list of dict(t=, pose=, emotion=, dur=0.35, x=None, **pose_overrides).
    The pose is *reached* at t (transition starts at t - dur), with cartoon overshoot.
    Optional 'hop': True on a key adds a jump with anticipation squash & landing squash at t."""

    def __init__(self, keys, x0, seed=0, mirror=False):
        self.keys = sorted(keys, key=lambda k: k['t'])
        self.x0, self.seed, self.mirror = x0, seed, mirror
        self.blinks = [1.3 + i * 3.1 + ((i * 7 + seed) % 5) * 0.37 for i in range(60)]

    def _pose(self, k):
        p = full_pose(k.get('pose', 'idle'))
        for kk, v in k.items():
            if kk in BASE:
                p[kk] = v
        return p

    def state(self, t):
        ks = self.keys
        prev = ks[0]
        cur_p = self._pose(prev)
        emo = EMOTIONS[prev.get('emotion', 'neutral')]
        x = prev.get('x', self.x0)
        for k in ks[1:]:
            dur = k.get('dur', 0.35)
            if t < k['t'] - dur:
                break
            u = (t - (k['t'] - dur)) / dur
            nxt = self._pose(k)
            e = ease_back(u, 1.2) if u < 1 else 1.0
            mixed = dict(cur_p)
            for a in ANGLE_KEYS:
                mixed[a] = lerp(cur_p[a], nxt[a], e)
            mixed['look'] = (lerp(cur_p['look'][0], nxt['look'][0], clamp(u)), lerp(cur_p['look'][1], nxt['look'][1], clamp(u)))
            if 'x' in k:
                x = lerp(x, k['x'], ease_io(u))
            cur_p = mixed if u < 1 else nxt
            if u >= 0.4:
                emo = EMOTIONS[k.get('emotion', 'neutral')] if 'emotion' in k else emo
        s = dict(cur_p)
        s.update(emo)
        s['_t'] = t
        s['x'] = x
        # --- life layer
        br = math.sin(t * 2 * math.pi / 3.4 + self.seed)
        s['slump'] += 0.06 * br
        s['l_sh'] += 2.0 * br
        s['r_sh'] -= 2.0 * br
        s['blink'] = 1.0 if any(b <= t < b + 0.12 for b in self.blinks) else 0.0
        if s['wave'] > 0.01:
            s['r_el'] += s['wave'] * 28 * math.sin(t * 2 * math.pi * 2.2)
        if s['flail'] > 0.01:
            s['l_sh'] += s['flail'] * 22 * math.sin(t * 2 * math.pi * 3.1)
            s['r_sh'] -= s['flail'] * 22 * math.sin(t * 2 * math.pi * 3.1 + 1.2)
            s['l_el'] += s['flail'] * 25 * math.sin(t * 2 * math.pi * 4.0)
            s['r_el'] -= s['flail'] * 25 * math.sin(t * 2 * math.pi * 4.0 + 0.7)
        if s['bounce'] > 0.01:
            ph = (t * 2.4) % 1.0
            s['hop'] += s['bounce'] * 22 * math.sin(ph * math.pi)
            s['squash'] += s['bounce'] * (0.5 if ph < 0.08 or ph > 0.92 else -0.25 * math.sin(ph * math.pi))
        if s['shake'] > 0.01:
            s['shake_dx'] = s['shake'] * 2.2 * math.sin(t * 2 * math.pi * 9)
        # one-shot hops on keys
        for k in ks:
            if k.get('hop'):
                dt = t - k['t']
                if -0.18 <= dt < 0:
                    s['squash'] += 0.7 * (1 - abs(dt + 0.09) / 0.09)          # anticipation crouch
                elif 0 <= dt < 0.42:
                    s['hop'] += 46 * math.sin(dt / 0.42 * math.pi)
                    s['squash'] -= 0.45 * math.sin(dt / 0.42 * math.pi)     # stretch in the air
                elif 0.42 <= dt < 0.56:
                    s['squash'] += 0.6 * math.sin((dt - 0.42) / 0.14 * math.pi)  # landing squash
        if self.mirror:
            for j in ('sh', 'el', 'hip', 'kn'):
                s[f'l_{j}'], s[f'r_{j}'] = -s[f'r_{j}'], -s[f'l_{j}']
            s['lean'], s['tilt'] = -s['lean'], -s['tilt']
            s['look'] = (-s['look'][0], s['look'][1])
        return s

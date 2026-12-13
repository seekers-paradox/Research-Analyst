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
            wave=0.0, flail=0.0, bounce=0.0, shake=0.0,
            l_ik=0.0, r_ik=0.0, walk=0.0, seat=0.0)

POSES = {
    'idle':      {},
    'wave':      dict(r_sh=118, r_el=42, wave=1.0, tilt=-6),
    'point':     dict(r_sh=96, r_el=-4, lean=4),
    'think':     dict(r_sh=135, r_el=165, l_sh=-16, l_el=-4, tilt=-10, look=(0.35, -0.45)),
    'shrug':     dict(l_sh=-62, l_el=-88, r_sh=62, r_el=88, tilt=8),
    'celebrate': dict(l_sh=-134, l_el=-24, r_sh=134, r_el=24, l_hip=-24, r_hip=24, bounce=1.0),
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
    'sit':       dict(seat=1.0, l_hip=84, l_kn=-86, r_hip=92, r_kn=-90, lean=-6, l_sh=-8, r_sh=24, r_el=10),
    'sit_phone': dict(seat=1.0, l_hip=84, l_kn=-86, r_hip=92, r_kn=-90, lean=4, l_sh=-8, r_sh=40, r_el=122,
                      tilt=8, look=(0.5, 0.4)),
    'sit_slump': dict(seat=1.0, l_hip=80, l_kn=-82, r_hip=88, r_kn=-86, lean=-14, slump=0.8, l_sh=-10, r_sh=12),
    'sit_read':  dict(seat=1.0, l_hip=84, l_kn=-86, r_hip=92, r_kn=-90, lean=2, l_sh=-30, l_el=110, r_sh=36, r_el=-104,
                      tilt=10, look=(0.0, 0.45)),
    'read':      dict(l_sh=-40, l_el=105, r_sh=40, r_el=-100, tilt=10, look=(0.0, 0.45)),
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
    def __init__(self, r=40, ink=INK, width=3.0, look=None):
        self.r, self.ink, self.w = r, ink, width
        self.look = dict(hair='tuft', acc=('scarf',), accent=RED)
        self.look.update(look or {})
        self.torso, self.neck = 2.45 * r, 0.32 * r
        self.upper, self.fore = 1.18 * r, 1.08 * r
        self.thigh, self.shin = 1.25 * r, 1.25 * r

    # ------------------------------------------------ skeleton
    def joints(self, s, x, ground):
        r = self.r
        sq = s.get('squash', 0.0)                    # +squash = flatten, -squash = stretch
        sy, sx = 1 - 0.18 * sq, 1 + 0.12 * sq
        leg = (self.thigh + self.shin) * math.cos(math.radians((abs(s['l_hip']) + abs(s['r_hip'])) / 2)) * sy
        if s.get('seat', 0.0) > 0:               # sitting: hips rest at seat height (= shin length, feet on the floor)
            leg = lerp(leg, self.shin * 1.02, clamp(s['seat']))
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
            ik, tgt = s.get(f'{side}_ik', 0.0), s.get(f'{side}_target')
            if ik > 0.001 and tgt:
                e2, h2 = two_bone(sh, tgt, self.upper * sx, self.fore * sx, bend=s.get(f'{side}_bend') or (-1 if side == 'r' else 1))
                e = (lerp(e[0], e2[0], ik), lerp(e[1], e2[1], ik))
                h = (lerp(h[0], h2[0], ik), lerp(h[1], h2[1], ik))
            J[f'{side}_el'], J[f'{side}_hand'] = e, h
            b1 = s[f'{side}_hip']
            b2 = b1 + s[f'{side}_kn']
            k = (hip[0] + D(b1)[0] * self.thigh * sx, hip[1] + D(b1)[1] * self.thigh * sy)
            f = (k[0] + D(b2)[0] * self.shin * sx, k[1] + D(b2)[1] * self.shin * sy)
            J[f'{side}_kn'], J[f'{side}_foot'] = k, f
        return J

    # ------------------------------------------------ drawing
    def paths(self, s, x, ground, ground_line=True, tagged=False):
        """Drawable paths.  tagged=True returns (tag, pts, color, width) with tags
        head/hair/face/body/arm/leg/ground/acc/prop/extra, in natural drawing order."""
        r, ink, w = self.r, self.ink, self.w
        J = self.joints(s, x, ground)
        cx, cy = J['head']
        ang = J['head_ang']
        P = self._local(cx, cy, ang)
        t = s.get('_t', 0.0)
        out = [('head', circle(cx, cy, r, 40), ink, w)]
        out += [('hair', p, ink, 2.6) for p in self.hair(P, t)]
        out += [('face', p, c, wd) for p, c, wd in self.face(s, cx, cy, ang, extras=False)]
        if 'glasses' in self.look['acc']:
            for sx in (-1, 1):
                out.append(('acc', [P(u, v) for u, v in ellipse(sx * 0.34, -0.12, 0.2, 0.17, 16)], ink, 2.2))
            out.append(('acc', [P(-0.14, -0.14), P(0.14, -0.14)], ink, 2.2))
        if 'cap' in self.look['acc']:
            out.append(('acc', [P(u, v) for u, v in arc(0, -0.45, 1.0, 0.62, 180, 360, 16)], ink, 2.8))
            out.append(('acc', [P(-1.0, -0.45), P(1.55, -0.45)], ink, 2.8))
        out.append(('body', [J['neck'], J['hip']], ink, w))
        for side in ('l', 'r'):
            out.append(('arm', [J['sh'], J[f'{side}_el'], J[f'{side}_hand']], ink, w))
        for side in ('l', 'r'):
            out.append(('leg', [J['hip'], J[f'{side}_kn'], J[f'{side}_foot']], ink, w))
        if ground_line:
            out.append(('ground', [(x - 2.2 * r, ground + 2), (x + 2.2 * r, ground + 2)], GRAY, 2.2))
        if 'tie' in self.look['acc']:
            n, hp = J['neck'], J['hip']
            ux, uy = (hp[0] - n[0]) / 100, (hp[1] - n[1]) / 100
            k = r / 40
            pts = [(n[0], n[1] + 2), (n[0] - 7 * k, n[1] + 10 * k), (n[0] + 0 * k + ux * 45 * k, n[1] + uy * 45 * k + 10 * k),
                   (n[0] + 7 * k, n[1] + 10 * k), (n[0], n[1] + 2)]
            out.append(('acc', pts, self.look['accent'], 2.4))
        if 'scarf' in self.look['acc']:
            out += [('acc', p, self.look['accent'], 4.6 if i else 3.6) for i, p in enumerate(self.scarf(J, s, t))]
        for side in ('l', 'r'):
            pr = s.get(f'{side}_prop')
            if pr:
                out += [('prop', p, c, wd) for p, c, wd in self.prop(pr, J[f'{side}_el'], J[f'{side}_hand'])]
        out += [('extra', p, c, wd) for p, c, wd in self.face(s, cx, cy, ang, extras=True, only_extras=True)]
        return out if tagged else [(p, c, wd) for _, p, c, wd in out]

    def _local(self, cx, cy, ang):
        r = self.r
        c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        return lambda u, v: (cx + u * r * c - v * r * sn, cy + u * r * sn + v * r * c)

    def hair(self, P, t):
        st = self.look['hair']
        sw = 0.05 * math.sin(t * 3.1)
        if st == 'tuft':
            return [[P(-0.12, -0.97), P(-0.22 + sw, -1.2), P(-0.3 + sw, -1.32)],
                    [P(0.0, -1.0), P(0.02 + sw, -1.28), P(0.12 + sw, -1.46), P(0.24 + sw, -1.42)],
                    [P(0.12, -0.98), P(0.26 + sw, -1.18), P(0.38 + sw, -1.24)]]
        if st == 'spiky':
            return [[P(-0.6, -0.8), P(-0.5 + sw, -1.25), P(-0.25, -0.97), P(-0.05 + sw, -1.38), P(0.18, -0.98),
                     P(0.42 + sw, -1.3), P(0.6, -0.8)]]
        if st == 'bun':
            return [[P(u, v) for u, v in ellipse(0.0, -1.22, 0.3, 0.24, 16)]]
        return []

    def scarf(self, J, s, t):
        r = self.r
        n, sh = J['neck'], J['sh']
        mx, my = lerp(n[0], sh[0], 0.45), lerp(n[1], sh[1], 0.45)
        wrap = ellipse(mx, my, 0.36 * r, 0.11 * r, 18)
        face = s.get('face', 1)
        spd = min(1.5, abs(s.get('vx', 0.0)) / 120)
        tails = []
        for k, (ln, ph) in enumerate(((1.05, 0.0), (0.8, 1.3))):
            pts = []
            for i in range(9):
                u = i / 8
                fl = math.sin(t * (5 + 4 * spd) - u * 4 + ph) * (0.05 + 0.12 * spd) * r * u
                back = -face * u * ln * r * (0.35 + 0.65 * spd)
                down = u * ln * r * (0.9 - 0.6 * spd)
                pts.append((mx - face * 0.12 * r + back, my + 0.05 * r + down + fl))
            tails.append(pts)
        return [wrap] + tails

    def prop(self, kind, el, hand):
        r = self.r
        ax, ay = hand[0] - el[0], hand[1] - el[1]
        L = math.hypot(ax, ay) or 1
        ux, uy = ax / L, ay / L
        px, py = -uy, ux

        def box(w, h, off=0.1):
            c = (hand[0] + ux * off * r, hand[1] + uy * off * r)
            return [(c[0] + (px * a * w + ux * b * h) * r, c[1] + (py * a * w + uy * b * h) * r)
                    for a, b in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5), (-0.5, -0.5))]
        if kind == 'phone':
            b = box(0.42, 0.72, 0.18)
            return [(b, INK, 2.4), ([((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2)] * 2, INK, 2.0)]
        if kind == 'cup':
            return [([(hand[0] - 0.22 * r, hand[1] - 0.35 * r), (hand[0] - 0.16 * r, hand[1] + 0.25 * r),
                      (hand[0] + 0.16 * r, hand[1] + 0.25 * r), (hand[0] + 0.22 * r, hand[1] - 0.35 * r)], INK, 2.4),
                    ([(hand[0] - 0.1 * r, hand[1] - 0.55 * r), (hand[0] - 0.05 * r, hand[1] - 0.72 * r)], GRAY, 2.0),
                    ([(hand[0] + 0.08 * r, hand[1] - 0.55 * r), (hand[0] + 0.12 * r, hand[1] - 0.75 * r)], GRAY, 2.0)]
        if kind == 'book':
            b = box(0.9, 0.62, 0.12)
            return [(b, RED, 2.4), ([((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2),
                                     ((b[2][0] + b[3][0]) / 2, (b[2][1] + b[3][1]) / 2)], RED, 2.0)]
        return []

    def face(self, s, cx, cy, ang, extras=True, only_extras=False):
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
        if only_extras:
            return [p for ext in s['extras'] for p in self.extra(ext, cx, cy, s.get('_t', 0.0), P)]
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
        if extras:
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
def two_bone(root, target, a, b, bend=1):
    """Two-bone IK: returns (elbow, hand) reaching toward target; bend=+1/-1 picks the elbow side."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = max(1e-3, min(math.hypot(dx, dy), a + b - 1e-3))
    ux, uy = dx / max(1e-6, math.hypot(dx, dy)), dy / max(1e-6, math.hypot(dx, dy))
    ca = clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1)
    A = math.acos(ca) * bend
    ex = root[0] + a * (ux * math.cos(A) - uy * math.sin(A))
    ey = root[1] + a * (ux * math.sin(A) + uy * math.cos(A))
    return (ex, ey), (root[0] + ux * d, root[1] + uy * d)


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
              'wave', 'flail', 'bounce', 'shake', 'l_ik', 'r_ik', 'seat')
STICKY = ('l_target', 'r_target', 'l_prop', 'r_prop', 'l_bend', 'r_bend')


class Timeline:
    """Keyframed acting.

    keys: list of dict(t=, pose=, emotion=, dur=0.35, **extras).  A pose is *reached* at t
    (transition starts at t - dur) with a small cartoon overshoot.  Extras:
      hop=True            jump at t with anticipation crouch, stretch and landing squash
      x=...               walk to this x, arriving at t (walk cycle + facing are automatic)
      face='left'/'right' turn to face a side
      r_target=(x, y), r_ik=1   right hand reaches a canvas point (two-bone IK); same for l_
      r_prop='phone'|'cup'|'book'|None   prop held in that hand (sticky until changed)
      any pose field (look=, tilt=, ...) overrides the pose
    speech: list of (start, end) word intervals this character speaks (lip sync).
    """

    def __init__(self, keys, x0, seed=0, mirror=False, speech=(), stride=None):
        self.keys = sorted(keys, key=lambda k: k['t'])
        self.x0, self.seed, self.face0 = x0, seed, (-1 if mirror else 1)
        self.speech = list(speech)
        self.stride = stride
        self.blinks = [1.3 + i * 3.1 + ((i * 7 + seed) % 5) * 0.37 for i in range(60)]

    def _pose(self, k):
        p = full_pose(k.get('pose', 'idle'))
        for kk, v in k.items():
            if kk in BASE:
                p[kk] = v
        return p

    def x_at(self, t):
        x = self.keys[0].get('x', self.x0)
        prev_t = self.keys[0]['t']
        for k in self.keys[1:]:
            if 'x' not in k:
                continue
            dur = k.get('walk_dur', max(0.4, abs(k['x'] - x) / 150))
            t0 = k['t'] - dur
            if t < t0:
                break
            u = clamp((t - t0) / dur)
            x = lerp(x, k['x'], u)          # constant-speed walk
            if u < 1:
                break
        return x

    def face_at(self, t):
        f = self.face0
        for k in self.keys:
            if k['t'] - k.get('dur', 0.35) > t:
                break
            if 'face' in k:
                f = -1 if k['face'] == 'left' else 1
        v = (self.x_at(t + 0.04) - self.x_at(t - 0.04)) / 0.08
        if abs(v) > 8:
            f = 1 if v > 0 else -1
        return f, v

    def state(self, t):
        ks = self.keys
        cur_p = self._pose(ks[0])
        emo = EMOTIONS[ks[0].get('emotion', 'neutral')]
        sticky = {k: ks[0][k] for k in STICKY if k in ks[0]}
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
            cur_p = mixed if u < 1 else nxt
            for sk in STICKY:
                if sk in k:
                    if sk.endswith('target') and sticky.get(sk) and u < 1:
                        a0, a1 = sticky[sk], k[sk]
                        sticky[sk + '_next'] = (lerp(a0[0], a1[0], ease_io(u)), lerp(a0[1], a1[1], ease_io(u)))
                    elif u >= 0.5 or sk.endswith('target'):
                        sticky[sk] = k[sk]
            if u >= 0.4 and 'emotion' in k:
                emo = EMOTIONS[k['emotion']]
        s = dict(cur_p)
        for sk in STICKY:
            if sk in sticky:
                s[sk] = sticky.get(sk + '_next', sticky[sk])
        s.update(emo)
        s['_t'] = t
        s['x'] = self.x_at(t)
        face, vx = self.face_at(t)
        s['face'], s['vx'] = face, vx
        # --- walk cycle (automatic while moving)
        wk = clamp(abs(vx) / 70) * (1 - clamp(s.get('seat', 0.0)))
        if wk > 0.01:
            stride = self.stride or 95
            ph = s['x'] / stride * math.pi * 2 * face
            sw = math.sin(ph)
            s['l_hip'] = lerp(s['l_hip'], -26 * sw, wk)
            s['r_hip'] = lerp(s['r_hip'], 26 * sw, wk)
            s['l_kn'] = lerp(s['l_kn'], -38 * max(0.0, sw), wk)
            s['r_kn'] = lerp(s['r_kn'], -38 * max(0.0, -sw), wk)
            if s.get('r_ik', 0) < 0.5 and not s.get('r_prop'):
                s['r_sh'] = lerp(s['r_sh'], -22 * sw, wk)
            if s.get('l_ik', 0) < 0.5 and not s.get('l_prop'):
                s['l_sh'] = lerp(s['l_sh'], 22 * sw, wk)
            s['hop'] += wk * 5 * abs(math.cos(ph))
            s['lean'] += wk * 6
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
        # --- lip sync
        for a, b in self.speech:
            if a <= t < b:
                n = max(1, round((b - a) / 0.17))
                s['talk'] = 0.25 + 0.75 * abs(math.sin(math.pi * n * (t - a) / (b - a)))
                break
        # --- one-shot hops
        for k in ks:
            if k.get('hop'):
                dt = t - k['t']
                if -0.18 <= dt < 0:
                    s['squash'] += 0.7 * (1 - abs(dt + 0.09) / 0.09)
                elif 0 <= dt < 0.42:
                    s['hop'] += 46 * math.sin(dt / 0.42 * math.pi)
                    s['squash'] -= 0.45 * math.sin(dt / 0.42 * math.pi)
                elif 0.42 <= dt < 0.56:
                    s['squash'] += 0.6 * math.sin((dt - 0.42) / 0.14 * math.pi)
        # --- facing: rig poses are authored facing right; mirror when facing left
        if face < 0:
            for j in ('sh', 'el', 'hip', 'kn', 'ik', 'target', 'prop', 'bend'):
                a_, b_ = s.get(f'l_{j}'), s.get(f'r_{j}')
                if j in ('sh', 'el', 'hip', 'kn'):
                    s[f'l_{j}'], s[f'r_{j}'] = -b_, -a_
                else:
                    s[f'l_{j}'], s[f'r_{j}'] = b_, a_
            for j in ('l_bend', 'r_bend'):
                if s.get(j) is not None:
                    s[j] = -s[j]
            s['lean'], s['tilt'] = -s['lean'], -s['tilt']
            s['look'] = (-s['look'][0], s['look'][1])
        return s

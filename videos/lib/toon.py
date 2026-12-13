#!/usr/bin/env python3
"""Toon character: a proper cartoon body for the colour look, with better acting.

Body: bean torso with shoulders, neck, tapered curved limbs (rounded elbows/knees), mitten hands
(open / fist / point / hold), shoes, big eyes with pupils, filled mouth shapes, hair, accessories.
Acting (ToonTimeline):
  - asymmetric pose library; hands can reach body points by IK ('chin', 'cheek_l', 'hip_r', ...)
  - anticipation + overshoot easing, arms trail the body (follow-through)
  - moving holds (weight sway, breathing, head drift) so nobody freezes
  - automatic talk gestures + head nods on stressed words
  - walk cycle with planted feet (no sliding), arm swing, bob
Angles: 0 = down, 90 = screen-right, 180 = up (authored facing right; mirrored automatically).
"""
import math
from PIL import ImageDraw
from stickman_rig import EMOTIONS, Rig, two_bone, lerp, clamp, D

OUTLINE = (34, 30, 44)
WHITE = (255, 255, 255)
MOUTH_IN = (120, 36, 52)
TONGUE = (236, 112, 128)

# ------------------------------------------------------------------ poses
TBASE = dict(lean=0.0, tilt=0.0, slump=0.0, look=(0.0, 0.0), hop=0.0, squash=0.0, shrug=0.0, seat=0.0,
             l_sh=-12.0, l_el=14.0, r_sh=14.0, r_el=-16.0,
             l_hip=-7.0, l_kn=2.0, r_hip=11.0, r_kn=-4.0,
             l_ik=0.0, r_ik=0.0, wave=0.0, flail=0.0, bounce=0.0, shake=0.0, gest=1.0)
TSTR = dict(l_hand='open', r_hand='open', l_to=None, r_to=None)       # discrete fields (switch mid-transition)
ANG = ('lean', 'tilt', 'slump', 'shrug', 'seat', 'l_sh', 'l_el', 'r_sh', 'r_el', 'l_hip', 'l_kn', 'r_hip', 'r_kn',
       'l_ik', 'r_ik', 'wave', 'flail', 'bounce', 'shake', 'gest')
SIT = dict(seat=1.0, l_hip=70, l_kn=-62, r_hip=96, r_kn=-92, gest=1.0)

TPOSES = {
    'idle':      {},
    'relaxed':   dict(l_sh=-8, l_el=10, r_sh=10, r_el=-6, l_hip=-4, r_hip=14, tilt=4),
    'hips':      dict(l_ik=1, r_ik=1, l_to='hip_l', r_to='hip_r', l_hand='fist', r_hand='fist', l_hip=-12, r_hip=14, gest=0),
    'proud':     dict(l_ik=1, r_ik=1, l_to='hip_l', r_to='hip_r', l_hand='fist', r_hand='fist', l_hip=-12, r_hip=14,
                      tilt=-8, lean=-3, look=(0.1, -0.15), gest=0),
    'point':     dict(r_sh=92, r_el=-6, r_hand='point', l_sh=-16, l_el=24, lean=4, tilt=-3, l_hip=-4, r_hip=16, gest=0),
    'point_up':  dict(r_sh=128, r_el=30, r_hand='point', l_sh=-14, l_el=20, tilt=-5, gest=0),
    'present':   dict(r_sh=48, r_el=64, r_hand='open', l_sh=-14, l_el=18, tilt=-4, lean=2, gest=0),
    'think':     dict(r_ik=1, r_to='chin', r_hand='fist', l_ik=1, l_to='elbow_r', l_hand='open', tilt=-9,
                      look=(0.35, -0.45), l_hip=-4, r_hip=12, gest=0),
    'shrug':     dict(l_sh=-52, l_el=-66, r_sh=52, r_el=66, l_hand='open', r_hand='open', shrug=1.0, tilt=9, gest=0),
    'celebrate': dict(r_sh=150, r_el=18, l_sh=-128, l_el=-26, l_hand='fist', r_hand='fist', bounce=1.0,
                      l_hip=-16, r_hip=18, gest=0),
    'yes':       dict(r_sh=28, r_el=124, r_hand='fist', l_sh=-12, l_el=14, lean=3, tilt=-4, gest=0),
    'shock':     dict(l_sh=-112, l_el=-42, r_sh=118, r_el=40, l_hand='open', r_hand='open', lean=-7, shrug=0.6,
                      l_hip=-16, r_hip=10, look=(0.0, -0.2), gest=0),
    'panic':     dict(l_ik=1, r_ik=1, l_to='cheek_l', r_to='cheek_r', l_hand='open', r_hand='open', shrug=0.8,
                      flail=0.25, shake=0.6, l_hip=-14, r_hip=14, gest=0),
    'sad':       dict(l_sh=-4, l_el=4, r_sh=5, r_el=-4, slump=1.0, tilt=10, look=(0.0, 0.55), gest=0),
    'wave':      dict(r_sh=136, r_el=34, r_hand='open', wave=1.0, l_sh=-12, l_el=16, tilt=-6, gest=0),
    'fists':     dict(l_sh=-34, l_el=-104, r_sh=40, r_el=112, l_hand='fist', r_hand='fist', shake=0.5, lean=3,
                      l_hip=-14, r_hip=16, gest=0),
    'facepalm':  dict(r_ik=1, r_to='face', r_hand='open', tilt=12, slump=0.6, gest=0),
    'scratch':   dict(r_ik=1, r_to='head', r_hand='open', tilt=10, look=(-0.3, -0.35), gest=0),
    'reach':     dict(r_sh=96, r_el=-6, r_hand='open', lean=8, look=(0.5, 0.1), gest=0),
    'hold_phone': dict(r_ik=1, r_to='phone_view', r_hand='hold', tilt=8, look=(0.45, 0.45), gest=0),
    'read':      dict(r_ik=1, l_ik=1, r_to='book_r', l_to='book_l', r_hand='hold', l_hand='hold', tilt=8,
                      look=(0.1, 0.55), gest=0),
    'sit':       dict(SIT, lean=-5, l_sh=-10, l_el=30, r_sh=16, r_el=-30),
    'sit_relax': dict(SIT, lean=-8, l_sh=-30, l_el=40, r_sh=30, r_el=-36, tilt=4),
    'sit_phone': dict(SIT, lean=3, r_ik=1, r_to='phone_view', r_hand='hold', l_sh=-10, l_el=34, tilt=8,
                      look=(0.45, 0.45), gest=0),
    'sit_slump': dict(SIT, lean=-12, slump=0.9, r_ik=1, r_to='phone_low', r_hand='hold', l_sh=-6, l_el=10, tilt=12,
                      look=(0.35, 0.5), gest=0),
    'sit_read':  dict(SIT, lean=4, r_ik=1, l_ik=1, r_to='book_r', l_to='book_l', r_hand='hold', l_hand='hold', tilt=9,
                      look=(0.1, 0.6), gest=0),
    'sit_wave':  dict(SIT, lean=-4, r_sh=70, r_el=60, r_hand='open', l_sh=-10, l_el=30, tilt=-5, gest=0),
}


def tpose(name):
    p = dict(TBASE)
    p.update(TSTR)
    p.update(TPOSES[name])
    return p


def ease_io_back(u, s=1.15):
    """Anticipation (small pull-back) then overshoot settle."""
    u = clamp(u)
    c2 = s * 1.525
    if u < 0.5:
        return (2 * u) ** 2 * ((c2 + 1) * 2 * u - c2) / 2
    return ((2 * u - 2) ** 2 * ((c2 + 1) * (u * 2 - 2) + c2) + 2) / 2


def bump(t, a, rise=0.07, fall=0.32):
    if t < a - rise or t > a + fall:
        return 0.0
    if t < a:
        return math.sin((t - a + rise) / rise * math.pi / 2)
    return 0.5 + 0.5 * math.cos((t - a) / fall * math.pi)


# ------------------------------------------------------------------ timeline
def trap(u, a=0.15, b=0.25):
    """Position for a trapezoid speed profile: speed up over the first a, cruise, slow to a stop over the last b."""
    u = clamp(u)
    vmax = 1 / (1 - a / 2 - b / 2)
    if u < a:
        return vmax * u * u / (2 * a)
    if u <= 1 - b:
        return vmax * (a / 2 + (u - a))
    w = 1 - u
    return 1 - vmax * w * w / (2 * b)


def ease_settle(u, s=0.9):
    """Slow-in, then a small overshoot settle.  No backwards wind-up (that read as hands moving the wrong way)."""
    u = clamp(u)
    v = u * u * (3 - 2 * u) * 0.45 + u * 0.55
    v -= 1
    return v * v * ((s + 1) * v + s) + 1


ARM_KEYS = ('sh', 'el', 'ik', 'to', 'target', 'hand')


class ToonTimeline:
    """keys: dict(t=, pose=, emotion=, dur=0.35, x=, walk_dur=, face=, hop=True, r_target=(x,y), r_prop=, **pose overrides).
    A key without `pose` keeps the previous key's pose (only its overrides change).
    Arms are blended in *hand position* space by the rig (hand travels straight to its new place, elbow follows),
    never by interpolating joint angles."""

    def __init__(self, keys, x0, seed=0, mirror=False, speech=(), stride=None):
        self.keys = sorted(keys, key=lambda k: k['t'])
        self.x0, self.seed, self.face0 = x0, seed, (-1 if mirror else 1)
        self.speech = sorted(speech)
        self.stride = stride
        self.blinks = [1.1 + i * 2.9 + ((i * 7 + seed) % 5) * 0.41 for i in range(80)]
        # resolve every key to a full pose (inheriting the previous pose when none is named)
        self.res, prev, props = [], None, {}
        tgt = {'l': None, 'r': None}
        for k in self.keys:
            p = tpose(k['pose']) if ('pose' in k or prev is None) else dict(prev)
            for kk, v in k.items():
                if kk in TBASE or kk in TSTR:
                    p[kk] = v
            for side in 'lr':
                if f'{side}_target' in k:
                    tgt[side] = k[f'{side}_target']
                if 'pose' in k and f'{side}_target' not in k and f'{side}_ik' not in k:
                    tgt[side] = None
                p[f'{side}_target'] = tgt[side] if p[f'{side}_ik'] > 0.5 else None
                if f'{side}_prop' in k:
                    props[side] = k[f'{side}_prop']
                p[f'{side}_prop'] = props.get(side)
            self.res.append(p)
            prev = p

    def _chain(self, t):
        """Base pose + list of (pose, u) transitions in progress at time t (handles overlapping keys)."""
        i0 = 0
        for i, k in enumerate(self.keys):
            if t >= k['t']:
                i0 = i
        chain = []
        for i in range(i0 + 1, len(self.keys)):
            k = self.keys[i]
            dur = k.get('dur', 0.35)
            if t < k['t'] - dur:
                break
            chain.append((self.res[i], (t - (k['t'] - dur)) / dur, k))
        # transitions that started before i0 finished are already complete at t >= k['t']
        return self.res[i0], chain, i0

    def _mix(self, t):
        base, chain, i0 = self._chain(t)
        cur = dict(base)
        emo_key = None
        for k in self.keys[:i0 + 1]:
            if 'emotion' in k:
                emo_key = k['emotion']
        for p, u, k in chain:
            e = ease_settle(u)
            m = dict(cur)
            for a in ANG:
                m[a] = lerp(cur[a], p[a], e)
            m['look'] = (lerp(cur['look'][0], p['look'][0], clamp(u)), lerp(cur['look'][1], p['look'][1], clamp(u)))
            for side in 'lr':
                m[f'{side}_hand'] = p[f'{side}_hand'] if u >= 0.45 else cur[f'{side}_hand']
                m[f'{side}_prop'] = p[f'{side}_prop'] if u >= 0.5 else cur[f'{side}_prop']
                m[f'{side}_to'] = p[f'{side}_to'] if u >= 0.5 else cur[f'{side}_to']
            cur = m
            if u >= 0.4 and 'emotion' in k:
                emo_key = k['emotion']
        return cur, EMOTIONS[emo_key or 'neutral']

    def _arms(self, t):
        base, chain, _ = self._chain(t)
        out = {}
        for side in 'lr':
            arm = [{a: base[f'{side}_{a}'] for a in ARM_KEYS}]
            for p, u, _k in chain:
                arm.append(({a: p[f'{side}_{a}'] for a in ARM_KEYS}, ease_settle(u)))
            out[side] = arm
        return out

    def x_at(self, t):
        x = self.keys[0].get('x', self.x0)
        for k in self.keys[1:]:
            if 'x' not in k:
                continue
            dur = k.get('walk_dur', max(0.5, abs(k['x'] - x) / 170))
            t0 = k['t'] - dur
            if t < t0:
                break
            u = clamp((t - t0) / dur)
            uu = trap(u)
            x = lerp(x, k['x'], uu)
            if u < 1:
                break
        return x

    def state(self, t, r=60):
        s, emo = self._mix(t)
        s.update(emo)
        s['_t'] = t
        s['x'] = self.x_at(t)
        f = self.face0
        for k in self.keys:
            if k['t'] - k.get('dur', 0.35) > t:
                break
            if 'face' in k:
                f = -1 if k['face'] == 'left' else 1
        vx = (self.x_at(t + 0.04) - self.x_at(t - 0.04)) / 0.08
        if abs(vx) > 8:
            f = 1 if vx > 0 else -1
        s['face'], s['vx'] = f, vx
        s['arms'] = self._arms(t - 0.05)                       # arms trail the body slightly (follow-through)
        add = {'l': [0.0, 0.0], 'r': [0.0, 0.0]}               # additive FK offsets (authored space)
        sd = self.seed
        s['sway'] = 0.05 * math.sin(t * 1.7 + sd) * (1 - s['seat'])
        br = math.sin(t * 2 * math.pi / 3.3 + sd)
        s['breath'] = br
        s['tilt'] += 1.8 * math.sin(t * 1.1 + sd * 2)
        add['l'][0] += 2.5 * br
        add['r'][0] -= 2.5 * br
        add['l'][1] += 3 * math.sin(t * 1.3 + sd)
        add['r'][1] -= 3 * math.sin(t * 1.5 + sd + 1)
        wk = clamp(abs(vx) / 60) * (1 - clamp(s['seat']))
        s['walk_w'], s['walk_s'] = wk, s['x'] * f
        if wk > 0.01:
            s['lean'] += 5 * wk
        s['blink'] = 1.0 if any(b <= t < b + 0.11 for b in self.blinks) else 0.0
        s['talk'] = 0.0
        g = 0.0
        for i, (a, b) in enumerate(self.speech):
            if a <= t < b:
                n = max(1, round((b - a) / 0.15))
                s['talk'] = 0.3 + 0.7 * abs(math.sin(math.pi * n * (t - a) / (b - a)))
            if b - a > 0.24 and i % 2 == 0:
                g = max(g, bump(t, a))
        if g > 0:
            s['tilt'] += -4 * g
            s['nod'] = g
            gw = g * clamp(s['gest'])                            # open-palm beat gesture: forearm lifts up and out
            if gw > 0:                                           # (fades with the pose blend: no on/off pops)
                add['r'][0] += 16 * gw
                add['r'][1] += 58 * gw
                add['l'][0] -= 6 * gw
                s['gesture'] = gw
        if s['wave'] > 0.01:
            add['r'][1] += s['wave'] * 26 * math.sin(t * 2 * math.pi * 2.2)
        if s['flail'] > 0.01:
            s['shake_dx'] = s['flail'] * 3 * math.sin(t * 2 * math.pi * 7)
        if s['bounce'] > 0.01:
            ph = (t * 2.3) % 1.0
            s['hop'] += s['bounce'] * 0.38 * r * math.sin(ph * math.pi)
            s['squash'] += s['bounce'] * (0.45 if ph < 0.08 or ph > 0.92 else -0.2 * math.sin(ph * math.pi))
            add['r'][0] += 10 * s['bounce'] * math.sin(ph * 2 * math.pi)
            add['l'][0] -= 10 * s['bounce'] * math.sin(ph * 2 * math.pi)
        if s['shake'] > 0.01:
            s['shake_dx'] = s.get('shake_dx', 0.0) + s['shake'] * 1.6 * math.sin(t * 2 * math.pi * 9)
        for k in self.keys:
            if k.get('hop'):
                dt = t - k['t']
                if -0.16 <= dt < 0:
                    s['squash'] += 0.6 * (1 - abs(dt + 0.08) / 0.08)
                elif 0 <= dt < 0.4:
                    s['hop'] += 0.75 * r * math.sin(dt / 0.4 * math.pi)
                    s['squash'] -= 0.4 * math.sin(dt / 0.4 * math.pi)
                elif 0.4 <= dt < 0.54:
                    s['squash'] += 0.5 * math.sin((dt - 0.4) / 0.14 * math.pi)
        s['add'] = add
        # mirror (authored facing right): swap sides and negate angles
        if f < 0:
            for j in ('hip', 'kn'):
                a_, b_ = s[f'l_{j}'], s[f'r_{j}']
                s[f'l_{j}'], s[f'r_{j}'] = -b_, -a_
            for j in ('hand', 'prop', 'to', 'ik'):
                s[f'l_{j}'], s[f'r_{j}'] = s.get(f'r_{j}'), s.get(f'l_{j}')

            def flip(p):
                q = dict(p)
                q['sh'], q['el'] = -p['sh'], -p['el']
                return q
            arms = s['arms']
            s['arms'] = {'l': [flip(arms['r'][0])] + [(flip(p), u) for p, u in arms['r'][1:]],
                         'r': [flip(arms['l'][0])] + [(flip(p), u) for p, u in arms['l'][1:]]}
            s['add'] = {'l': [-add['r'][0], -add['r'][1]], 'r': [-add['l'][0], -add['l'][1]]}
            s['lean'], s['tilt'] = -s['lean'], -s['tilt']
            s['look'] = (-s['look'][0], s['look'][1])
        # the latest arm targets (for drawing two-handed props)
        for side in 'lr':
            last = s['arms'][side][-1]
            last = last[0] if isinstance(last, tuple) else last
            s[f'{side}_to_final'], s[f'{side}_ik_final'] = last['to'], last['ik']
        return s


# ------------------------------------------------------------------ drawing helpers
def chaikin(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1])
        pts = out
    return pts


def plength(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


class Painter:
    def __init__(self, d, R):
        self.d, self.R = d, R

    def S(self, p):
        return (p[0] * self.R, p[1] * self.R)

    def poly(self, pts, col, ow=0.0):
        P = [self.S(p) for p in pts]
        if ow:
            self.d.line(P + [P[0], P[1]], fill=OUTLINE, width=max(1, int(2 * ow * self.R)), joint='curve')
        self.d.polygon(P, fill=col)

    def ell(self, cx, cy, rx, ry, col, ow=0.0, ang=0.0, n=28):
        pts = []
        c, s = math.cos(ang), math.sin(ang)
        for i in range(n):
            a = 2 * math.pi * i / n
            u, v = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + u * c - v * s, cy + u * s + v * c))
        self.poly(pts, col, ow)

    def line(self, pts, col, w):
        P = [self.S(p) for p in pts]
        if len(P) > 1:
            self.d.line(P, fill=col, width=max(1, int(w * self.R)), joint='curve')
        r = w * self.R / 2
        for x, y in (P[0], P[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def tube(self, pts, w0, w1, col, ow, cap0=True, cap1=True):
        """Tapered tube along a smoothed centreline, with outline."""
        pts = chaikin(pts, 3) if len(pts) > 2 else pts
        L = max(1e-6, plength(pts))
        left, right, acc = [], [], 0.0
        for i, p in enumerate(pts):
            if i:
                acc += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
            a = pts[max(0, i - 1)]
            b = pts[min(len(pts) - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dy) or 1
            nx, ny = -dy / n, dx / n
            w = lerp(w0, w1, acc / L) / 2
            left.append((p[0] + nx * w, p[1] + ny * w))
            right.append((p[0] - nx * w, p[1] - ny * w))
        shape = [self.S(q) for q in left + right[::-1]]
        caps = [(self.S(c), w) for (c, w), on in (((pts[0], w0), cap0), ((pts[-1], w1), cap1)) if on]
        if ow:
            self.d.line(shape + [shape[0]], fill=OUTLINE, width=max(1, int(2 * ow * self.R)), joint='curve')
            for (x, y), w in caps:
                rr = (w / 2 + ow) * self.R
                self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=OUTLINE)
        self.d.polygon(shape, fill=col)
        for (x, y), w in caps:
            rr = w / 2 * self.R
            self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)


def mix(a, b, u):
    return tuple(int(round(lerp(a[i], b[i], u))) for i in range(3))


# ------------------------------------------------------------------ the character
class ToonRig:
    def __init__(self, r, look, seat_h=None):
        self.r = r
        self.L = dict(look)
        self.L.setdefault('acc', ())
        self.thigh, self.shin = 1.02 * r, 1.0 * r
        self.upper, self.fore = 0.98 * r, 0.9 * r
        self.torso = 1.55 * r
        self.foot_h = 0.14 * r
        self.seat_h = seat_h if seat_h is not None else self.shin * 1.0 + self.foot_h
        self._extras = Rig(r=r, look=dict(hair=None, acc=()))

    # ---------------- skeleton
    def joints(self, s, x, ground):
        r = self.r
        f = s['face']
        sq = s.get('squash', 0.0)
        sy, sx = 1 - 0.16 * sq, 1 + 0.1 * sq
        px = x + s.get('shake_dx', 0.0) + s.get('sway', 0.0) * r
        hipw = getattr(self, 'hip_w', 0.27) * r
        # legs (FK) relative to pelvis; pelvis lifted so the lowest foot sits on the floor
        legs = {}
        for side, sgn in (('l', -1), ('r', 1)):
            b1 = s[f'{side}_hip']
            b2 = b1 + s[f'{side}_kn']
            k = (sgn * hipw + D(b1)[0] * self.thigh * sx, D(b1)[1] * self.thigh * sy)
            ft = (k[0] + D(b2)[0] * self.shin * sx, k[1] + D(b2)[1] * self.shin * sy)
            legs[side] = (k, ft)
        stand = max(legs['l'][1][1], legs['r'][1][1])
        seat = clamp(s.get('seat', 0.0))
        py = lerp(ground - self.foot_h - stand, ground - self.seat_h, seat) - s['hop']
        J = dict(pelvis=(px, py))
        for side, sgn in (('l', -1), ('r', 1)):
            hj = (px + sgn * hipw, py)
            k, ft = legs[side]
            J[f'{side}_hipj'] = hj
            J[f'{side}_kn'] = (px + k[0], py + k[1])
            J[f'{side}_foot'] = (px + ft[0], py + ft[1])
        # walk: planted feet via IK (feet stay put on the floor while the body moves over them)
        wk = s.get('walk_w', 0.0)
        if wk > 0.01 and seat < 0.5:
            stride = 1.25 * r
            sh_ = s['walk_s']
            for side, off in (('l', 0.0), ('r', 0.5)):
                c = (sh_ / stride + off) % 1.0
                if c < 0.5:
                    rel, lift = (0.25 - c) * stride, 0.0
                else:
                    u = (c - 0.5) / 0.5
                    u = u * u * (3 - 2 * u)
                    rel, lift = lerp(-0.25, 0.25, u) * stride, math.sin(u * math.pi) * 0.28 * r
                hj = J[f'{side}_hipj']
                tgt = (px + rel * f + (-1 if side == 'l' else 1) * 0.22 * r, ground - self.foot_h - lift)
                kn, ft = two_bone(hj, tgt, self.thigh, self.shin, bend=-f)
                J[f'{side}_kn'] = (lerp(J[f'{side}_kn'][0], kn[0], wk), lerp(J[f'{side}_kn'][1], kn[1], wk))
                J[f'{side}_foot'] = (lerp(J[f'{side}_foot'][0], ft[0], wk), lerp(J[f'{side}_foot'][1], ft[1], wk))
            J['pelvis'] = (px, py + wk * 0.05 * r * abs(math.cos(sh_ / stride * 2 * math.pi)))
            py = J['pelvis'][1]
        # torso
        slump = s['slump']
        lean = s['lean'] + 4 * slump
        tl = self.torso * sy * (1 - 0.07 * slump) * (1 + 0.012 * s.get('breath', 0.0))
        ux, uy = math.sin(math.radians(lean)), -math.cos(math.radians(lean))
        chest = (px + ux * tl, py + uy * tl)
        J['chest'], J['up'] = chest, (ux, uy)
        rx, ry = -uy, ux
        shr = s.get('shrug', 0.0) * 0.16 * r
        for side, sgn in (('l', -1), ('r', 1)):
            shw, shd = getattr(self, 'sh_w', 0.5) * r, getattr(self, 'sh_drop', 0.16) * r
            J[f'{side}_sh'] = (chest[0] + rx * sgn * shw - ux * (shd - shr), chest[1] + ry * sgn * shw - uy * (shd - shr))
        hd = lean + s['tilt'] + 10 * slump
        hx, hy = math.sin(math.radians(hd)), -math.cos(math.radians(hd))
        nod = s.get('nod', 0.0) * 0.05 * r
        ho = getattr(self, 'head_off', 1.18) * r
        J['head'] = (chest[0] + hx * ho, chest[1] + hy * ho + nod)
        J['head_ang'] = hd
        # arms: each pose in the blend chain is resolved to a hand + elbow position (FK or IK);
        # in transitions the hand moves straight between them and the elbow is re-solved (no flinging)
        wk = s.get('walk_w', 0.0)
        ph = 2 * math.pi * s.get('walk_s', 0.0) / (1.25 * r)
        for side, sgn in (('l', -1), ('r', 1)):
            sh_p = J[f'{side}_sh']
            add = list(s.get('add', {}).get(side, (0.0, 0.0)))
            if wk > 0.01:
                # walk: each arm swings opposite to the leg on its own side (world sides; l leg leads at cos(ph) > 0)
                add[0] += wk * getattr(self, 'walk_swing', 11) * f * math.cos(ph) * (1 if side == 'r' else -1)
                add[1] += wk * 10 * (1 if side == 'r' else -1)
            chain = s['arms'][side]
            e0, h0 = self.arm_eval(chain[0], side, sh_p, J, f, add)
            if len(chain) == 1:
                J[f'{side}_el'], J[f'{side}_hand'] = e0, h0
                continue
            he = (h0[0] - sh_p[0], h0[1] - sh_p[1])
            for p, u in chain[1:]:
                e1, h1 = self.arm_eval(p, side, sh_p, J, f, add)
                b = (h1[0] - sh_p[0], h1[1] - sh_p[1])
                nh = (lerp(he[0], b[0], u), lerp(he[1], b[1], u))
                # hands travel on a gentle arc that bows away from the shoulder (a swing, not a slide)
                dx, dy = b[0] - he[0], b[1] - he[1]
                Ld = math.hypot(dx, dy)
                if Ld > 0.3 * r:
                    nx, ny = -dy / Ld, dx / Ld
                    # bow outward (to this arm's own screen side) and a little downward: a fixed preference,
                    # so the arc can never flip sides from one frame to the next
                    ox = (1 if side == 'r' else -1)
                    if nx * ox + ny * 0.35 < 0:
                        nx, ny = -nx, -ny
                    bow = getattr(self, 'arc', 0.0) * Ld * 4 * u * (1 - u)
                    nh = (nh[0] + nx * bow, nh[1] + ny * bow)
                he = nh
            tgt = (sh_p[0] + he[0], sh_p[1] + he[1])
            # elbow direction (from the shoulder) turns at an even angular rate between the start and end elbows,
            # the short way round: continuous by construction, so it can never pop to the other side mid-move
            ang = math.atan2(e0[1] - sh_p[1], e0[0] - sh_p[0])
            for p, u in chain[1:]:
                e1, _h1 = self.arm_eval(p, side, sh_p, J, f, add)
                a1 = math.atan2(e1[1] - sh_p[1], e1[0] - sh_p[0])
                d = (a1 - ang + math.pi) % (2 * math.pi) - math.pi
                ang += d * u
            el = (sh_p[0] + math.cos(ang) * self.upper, sh_p[1] + math.sin(ang) * self.upper)
            J[f'{side}_el'], J[f'{side}_hand'] = el, tgt
        return J

    def solve_natural(self, sh_p, tgt, side, J):
        """Two-bone IK choosing the elbow a person would use: away from the body's centre line, and downward."""
        out = -1 if side == 'l' else 1
        cx = J['chest'][0]
        best = None
        for bend in (-1, 1):
            e, h = two_bone(sh_p, tgt, self.upper, self.fore, bend=bend)
            score = (e[0] - cx) * out + 0.6 * (e[1] - sh_p[1])
            if best is None or score > best[0]:
                best = (score, e, h)
        return best[1], best[2]

    def arm_eval(self, p, side, sh_p, J, f, add):
        """Elbow + hand for one arm pose: IK to a body point / world point, else FK from angles (+ additive layers)."""
        if p.get('ik', 0) > 0.5 and (p.get('to') or p.get('target')):
            def reachable(tp):   # a target almost on the shoulder makes the elbow spin: keep it a forearm away, in front
                dx, dy = tp[0] - sh_p[0], tp[1] - sh_p[1]
                m, lo = math.hypot(dx, dy), 0.55 * (self.upper + self.fore)
                if m >= lo:
                    return tp
                if m < 1e-6:
                    dx, dy, m = f, 0.0, 1.0
                return (sh_p[0] + dx / m * lo, sh_p[1] + dy / m * lo)
            if p.get('to') in ('book_l', 'book_r', 'phone_low'):  # hands in front of the belly: elbows out and down
                return self.solve_natural(sh_p, reachable(self.body_point(p['to'], J, f)), side, J)
            if p.get('to'):                                  # body points: fixed, hand-tuned elbow side (stable in holds)
                tp = reachable(self.body_point(p['to'], J, f))
                bend = (1 if side == 'l' else -1) * self.bend_sign(p['to'], side)
                return two_bone(sh_p, tp, self.upper, self.fore, bend=bend)
            return self.solve_natural(sh_p, reachable(p['target']), side, J)
        a1 = p['sh'] + add[0]
        sp = getattr(self, 'splay', 0.0)              # thin stick arms: keep hanging arms off the body line
        if sp:                                        # each arm towards its own screen side (l is screen-left)
            a1 += sp * (1 if side == 'r' else -1) * clamp(1 - abs(a1) / 60)
        a2 = a1 + p['el'] + add[1]
        e = (sh_p[0] + D(a1)[0] * self.upper, sh_p[1] + D(a1)[1] * self.upper)
        return e, (e[0] + D(a2)[0] * self.fore, e[1] + D(a2)[1] * self.fore)

    def bend_sign(self, to, side):
        return -1 if to in ('chin', 'face', 'phone_view', 'book_l', 'book_r', 'phone_low', 'elbow_r', 'cheek_l', 'cheek_r', 'head') else 1

    def body_point(self, name, J, f):
        r = self.r
        hx, hy = J['head']
        cx, cy = J['chest']
        px, py = J['pelvis']
        P = {
            'chin': (hx + 0.12 * r * f, hy + 0.98 * r),
            'face': (hx + 0.2 * r * f, hy + 0.15 * r),
            'head': (hx + 0.72 * r * f, hy - 0.72 * r),
            'cheek_l': (hx - 0.92 * r * f, hy + 0.32 * r),
            'cheek_r': (hx + 0.92 * r * f, hy + 0.32 * r),
            'hip_l': (px - 0.52 * r * f, py - 0.14 * r),
            'hip_r': (px + 0.52 * r * f, py - 0.14 * r),
            'phone_view': (hx + 0.95 * r * f, hy + 1.12 * r),
            'phone_low': (cx + 0.55 * r * f, cy + 0.85 * r),
            'book_r': (cx + 0.36 * r * f, cy + 0.72 * r),
            'book_l': (cx - 0.18 * r * f, cy + 0.78 * r),
            'elbow_r': (cx + 0.3 * r * f, cy + 0.95 * r),
        }
        return P[name]

    # ---------------- drawing
    def draw(self, d, s, x, ground, R=2):
        r, L = self.r, self.L
        pn = Painter(d, R)
        J = self.joints(s, x, ground)
        f = s['face']
        ow = max(1.8, 0.05 * r)
        # shadow
        hx = J['pelvis'][0]
        sw = 0.95 * r * (1 - min(0.5, s['hop'] / (3 * r))) * (1 - 0.8 * clamp(s.get('seat', 0.0)))
        d.ellipse([(hx - sw) * R, (ground - 0.12 * r) * R, (hx + sw) * R, (ground + 0.12 * r) * R], fill=(0, 0, 0, 45))
        # legs
        for side in ('l', 'r'):
            hj, kn, ft = J[f'{side}_hipj'], J[f'{side}_kn'], J[f'{side}_foot']
            pn.tube([hj, kn, ft], 0.4 * r, 0.3 * r, L['pants'], ow)
        for side in ('l', 'r'):
            fx, fy = J[f'{side}_foot']
            out = (-1 if side == 'l' else 1) * 0.06 * r
            pn.ell(fx + f * 0.13 * r + out, fy + 0.03 * r, 0.27 * r, 0.14 * r, L['shoes'], ow)
            pn.line([(fx + f * 0.0 - 0.2 * r, fy + 0.13 * r), (fx + f * 0.26 * r + 0.0, fy + 0.13 * r)], mix(L['shoes'], WHITE, 0.4), 0.05 * r)
        # pelvis / pants top
        px, py = J['pelvis']
        ux, uy = J['up']
        rx, ry = -uy, ux
        pts = [(px + rx * s_ * 0.44 * r + ux * h * r, py + ry * s_ * 0.44 * r + uy * h * r) for s_, h in ((-1, 0.32), (1, 0.32), (1, -0.08), (-1, -0.08))]
        pn.poly(chaikin(pts + [pts[0]], 2), L['pants'], ow)
        # torso (bean): shoulders wide, slight waist
        cx, cy = J['chest']
        prof = [(-0.58, 1.0), (-0.52, 0.72), (-0.46, 0.45), (-0.47, 0.18), (-0.45, 0.0)]
        def P(u, v):
            return (px + rx * u * r + ux * v * self.torso * (1 if v >= 0 else 1),
                    py + ry * u * r + uy * v * self.torso)
        top = [P(-0.36, 1.08), P(0.0, 1.12), P(0.36, 1.08)]
        right_down = [P(-u, v) for u, v in prof]            # right side, shoulder -> hem
        left_up = [P(u, v) for u, v in prof[::-1]]          # left side, hem -> shoulder
        body = chaikin(top + right_down + left_up + [top[0]], 2)
        sh = L['shirt']
        pn.poly(body, sh, ow)
        # shirt details: hem band + collar
        pn.line([P(-0.44, 0.08), P(0.44, 0.08)], mix(sh, OUTLINE, 0.25), 0.06 * r)
        # accessories on torso
        if 'tie' in L['acc']:
            a = P(0.0, 1.02)
            t1 = P(-0.09, 0.9)
            t2 = P(0.09, 0.9)
            tip = P(0.0, 0.34)
            pn.poly([a, P(-0.07, 0.98), P(0.07, 0.98)], L['accent'], ow * 0.7)
            pn.poly([P(-0.06, 0.95), P(0.06, 0.95), P(0.12, 0.45), tip, P(-0.12, 0.45)], L['accent'], ow * 0.7)
        # neck
        hxp, hyp = J['head']
        pn.tube([P(0, 1.05), (lerp(P(0, 1.05)[0], hxp, 0.45), lerp(P(0, 1.05)[1], hyp, 0.45))], 0.32 * r, 0.3 * r, L['skin'], ow)
        if 'scarf' in L['acc']:
            self.scarf(pn, J, s, P, ow)
        else:
            pn.poly(chaikin([P(-0.22, 1.1), P(0.0, 0.92), P(0.22, 1.1), P(0.0, 1.04)], 1), mix(sh, WHITE, 0.25), ow * 0.6)
        # head (ears, face, hair) BEFORE arms so hands can touch the face
        self.head(pn, d, s, J, ow, R)
        # arms, then props, then hands on top
        for side in ('l', 'r'):
            shp, el, hd = J[f'{side}_sh'], J[f'{side}_el'], J[f'{side}_hand']
            pn.tube([shp, el, hd], 0.3 * r, 0.24 * r, L['skin'], ow)
            sl = chaikin([shp, el, hd], 3)
            n = max(2, int(len(sl) * 0.42))
            pn.tube(sl[:n], 0.38 * r, 0.33 * r, sh, ow)
        two_hand_book = ('book' in (s.get('l_prop'), s.get('r_prop')) and s.get('l_to_final') in ('book_l', 'book_r')
                         and s.get('r_to_final') in ('book_l', 'book_r'))
        if two_hand_book:
            m = ((J['l_hand'][0] + J['r_hand'][0]) / 2, (J['l_hand'][1] + J['r_hand'][1]) / 2)
            self.book_open(pn, m, ow)
        for side in ('l', 'r'):
            el, hd = J[f'{side}_el'], J[f'{side}_hand']
            prop = s.get(f'{side}_prop')
            dx, dy = hd[0] - el[0], hd[1] - el[1]
            nn = math.hypot(dx, dy) or 1
            c = (hd[0] + dx / nn * 0.1 * r, hd[1] + dy / nn * 0.1 * r)
            if prop == 'phone':
                self.phone(pn, c, dx / nn, dy / nn, ow)
            elif prop == 'book' and not two_hand_book:
                self.book_closed(pn, c, dx / nn, dy / nn, ow)
            self.hand(pn, el, hd, s.get(f'{side}_hand', 'open'), side, f, ow)
        # extras (sweat, !, ?, sparkles...) from the classic rig, re-coloured
        cxh, cyh = J['head']
        for pts, c, wd in self._extras.face(s, cxh, cyh, J['head_ang'], extras=True, only_extras=True):
            col = OUTLINE if c == (22, 22, 22) else c
            if len(pts) > 1:
                pn.line(pts, col, wd * 1.4)
            else:
                pn.ell(pts[0][0], pts[0][1], wd, wd, col)

    def scarf(self, pn, J, s, P, ow):
        r, L, t = self.r, self.L, s.get('_t', 0.0)
        f = s['face']
        spd = min(1.5, abs(s.get('vx', 0.0)) / 120)
        base = P(-0.12 * f, 1.02)
        for k, (ln, ph) in enumerate(((0.95, 0.0), (0.75, 1.4))):
            pts = []
            for i in range(7):
                u = i / 6
                fl = math.sin(t * (5 + 4 * spd) - u * 4 + ph) * (0.04 + 0.12 * spd) * r * u
                pts.append((base[0] - f * u * ln * r * (0.25 + 0.7 * spd) + (k - 0.5) * 0.12 * r,
                            base[1] + u * ln * r * (0.95 - 0.6 * spd) + fl))
            pn.tube(pts, 0.24 * r, 0.2 * r, L['accent'], ow)
        a, b = P(-0.42, 1.02), P(0.42, 1.02)
        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        pn.ell(c[0], c[1] - 0.02 * r, 0.5 * r, 0.17 * r, L['accent'], ow, ang=math.radians(J['head_ang'] * 0.3))
        pn.line([(c[0] - 0.3 * r, c[1] - 0.04 * r), (c[0] + 0.3 * r, c[1] - 0.04 * r)], mix(L['accent'], OUTLINE, 0.3), 0.03 * r)

    def hand(self, pn, el, hd, kind, side, f, ow):
        r, skin = self.r, self.L['skin']
        dx, dy = hd[0] - el[0], hd[1] - el[1]
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        ang = math.atan2(uy, ux)
        c = (hd[0] + ux * 0.1 * r, hd[1] + uy * 0.1 * r)
        side_s = (1 if side == 'r' else -1)
        tx, ty = -uy * side_s * f, ux * side_s * f
        if kind in ('fist', 'hold'):
            pn.ell(c[0], c[1], 0.19 * r, 0.17 * r, skin, ow, ang=ang)
            pn.ell(c[0] + tx * 0.13 * r - ux * 0.02 * r, c[1] + ty * 0.13 * r - uy * 0.02 * r, 0.09 * r, 0.07 * r, skin, ow * 0.8, ang=ang)
        elif kind == 'point':
            tip = (c[0] + ux * 0.36 * r, c[1] + uy * 0.36 * r)
            pn.tube([c, tip], 0.11 * r, 0.1 * r, skin, ow)
            pn.ell(c[0], c[1], 0.18 * r, 0.16 * r, skin, ow, ang=ang)
            pn.ell(c[0] + tx * 0.12 * r, c[1] + ty * 0.12 * r, 0.08 * r, 0.065 * r, skin, ow * 0.8, ang=ang)
        else:   # open mitten with thumb
            pn.ell(c[0] + tx * 0.13 * r - ux * 0.03 * r, c[1] + ty * 0.13 * r - uy * 0.03 * r, 0.12 * r, 0.07 * r, skin, ow * 0.8,
                   ang=ang + side_s * f * 0.6)
            pn.ell(c[0] + ux * 0.04 * r, c[1] + uy * 0.04 * r, 0.23 * r, 0.18 * r, skin, ow, ang=ang)

    def phone(self, pn, c, ux, uy, ow):
        r = self.r
        px, py = -uy, ux
        q = (c[0] + ux * 0.18 * r, c[1] + uy * 0.18 * r)
        w, h = 0.22 * r, 0.38 * r
        box = [(q[0] + px * a * w + ux * b * h, q[1] + py * a * w + uy * b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        pn.poly(box, (44, 48, 66), ow)
        scr = [(q[0] + px * a * w * 0.78 + ux * b * h * 0.82, q[1] + py * a * w * 0.78 + uy * b * h * 0.82) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        pn.poly(scr, (126, 205, 255))

    def book_closed(self, pn, c, ux, uy, ow):
        r = self.r
        px, py = -uy, ux
        q = (c[0] + ux * 0.1 * r, c[1] + uy * 0.1 * r)
        w, h = 0.42 * r, 0.3 * r
        box = [(q[0] + px * a * w + ux * b * h, q[1] + py * a * w + uy * b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        pn.poly(box, (230, 70, 80), ow)

    def book_open(self, pn, m, ow):
        r = self.r
        x, y = m
        L_ = [(x, y + 0.1 * r), (x - 0.62 * r, y - 0.05 * r), (x - 0.6 * r, y - 0.55 * r), (x, y - 0.4 * r)]
        R_ = [(x, y + 0.1 * r), (x + 0.62 * r, y - 0.05 * r), (x + 0.6 * r, y - 0.55 * r), (x, y - 0.4 * r)]
        cover = [(x - 0.68 * r, y), (x, y + 0.16 * r), (x + 0.68 * r, y), (x + 0.66 * r, y - 0.5 * r), (x, y - 0.36 * r), (x - 0.66 * r, y - 0.5 * r)]
        pn.poly(cover, (230, 70, 80), ow)
        pn.poly(L_, (255, 250, 236), ow * 0.6)
        pn.poly(R_, (255, 250, 236), ow * 0.6)
        for k in range(3):
            yy = y - 0.36 * r + k * 0.11 * r
            pn.line([(x - 0.5 * r, yy), (x - 0.12 * r, yy + 0.06 * r)], (190, 185, 175), 0.025 * r)
            pn.line([(x + 0.12 * r, yy + 0.06 * r), (x + 0.5 * r, yy)], (190, 185, 175), 0.025 * r)

    # ---------------- head + face
    def head(self, pn, d, s, J, ow, R):
        r, L = self.r, self.L
        cx, cy = J['head']
        ang = math.radians(J['head_ang'])
        f = s['face']
        c, sn = math.cos(ang), math.sin(ang)

        def Q(u, v):
            return (cx + u * r * c - v * r * sn, cy + u * r * sn + v * r * c)
        fx = 0.16 * f                                  # 3/4 turn: features shift towards the facing side
        skin = L['skin']
        # back hair (bun etc.), ears
        if L['hair'] == 'bun':
            q = Q(-0.1 * f, -1.05)
            pn.ell(q[0], q[1], 0.34 * r, 0.3 * r, L['hair_col'], ow)
        for su in (-1, 1):
            if su == -f:
                q = Q(su * 0.98, 0.1)
                pn.ell(q[0], q[1], 0.17 * r, 0.22 * r, skin, ow)
        # head shape: slightly wide at the cheeks
        hp = []
        for i in range(40):
            a = 2 * math.pi * i / 40
            u, v = math.cos(a), math.sin(a)
            k = 1.0 + 0.04 * max(0.0, v)
            hp.append(Q(u * 1.02 * k, v * 0.97))
        pn.poly(hp, skin, ow)
        q = Q(f * 0.98, 0.12)
        pn.ell(q[0], q[1], 0.13 * r, 0.19 * r, skin, ow)            # near ear
        pn.ell(*Q(-0.55 + fx, 0.36), 0.18 * r, 0.1 * r, mix(skin, (240, 110, 120), 0.4))
        pn.ell(*Q(0.55 + fx, 0.36), 0.18 * r, 0.1 * r, mix(skin, (240, 110, 120), 0.4))
        self.hair(pn, Q, s, ow)
        self.eyes(pn, Q, s, fx, ow)
        self.mouth(pn, Q, s, fx, ow)
        if 'glasses' in L['acc']:
            for su in (-1, 1):
                q = Q(su * 0.36 + fx, -0.02)
                d.ellipse([(q[0] - 0.27 * r) * R, (q[1] - 0.25 * r) * R, (q[0] + 0.27 * r) * R, (q[1] + 0.25 * r) * R],
                          outline=OUTLINE, width=int(0.07 * r * R))
            pn.line([Q(-0.1 + fx, -0.06), Q(0.1 + fx, -0.06)], OUTLINE, 0.06 * r)

    def hair(self, pn, Q, s, ow):
        L, r = self.L, self.r
        f = s['face']
        t = s.get('_t', 0.0)
        hc = L['hair_col']
        if L['hair'] == 'spiky':
            sw = 0.03 * math.sin(t * 3)
            pts = [Q(-1.04, 0.0), Q(-1.02, -0.55), Q(-0.95, -0.9), Q(-0.72 + sw, -1.38), Q(-0.48, -1.0), Q(-0.2 + sw, -1.52),
                   Q(0.05, -1.05), Q(0.35 + sw, -1.48), Q(0.52, -0.98), Q(0.88 + sw, -1.25), Q(0.94, -0.75), Q(1.04, -0.05),
                   Q(0.86, -0.45), Q(0.5, -0.55), Q(0.15, -0.5), Q(-0.25, -0.56), Q(-0.65, -0.48), Q(-0.88, -0.35)]
            pn.poly(pts, hc, ow)
            return
        # 'tuft': rounded cap with a side-swept fringe + a springy tuft
        cap = [Q(math.cos(a) * 1.04, math.sin(a) * 1.0) for a in [math.pi * (1.02 + i / 20 * 0.96) for i in range(21)]]
        fringe = [Q(0.98, -0.2), Q(0.7, -0.36), Q(0.45 * f + 0.15, -0.6), Q(0.1, -0.42), Q(-0.35, -0.5), Q(-0.7, -0.32), Q(-0.98, -0.18)]
        pn.poly(chaikin(cap + fringe, 1), hc, ow)
        sw = 0.06 * math.sin(t * 3.4)
        for base, tip, w in (((-0.05, -0.95), (-0.15 + sw, -1.42), 0.2), ((0.15, -0.96), (0.38 + sw, -1.36), 0.17)):
            mid = ((base[0] + tip[0]) / 2 - 0.12, (base[1] + tip[1]) / 2)
            pn.tube([Q(*base), Q(*mid), Q(*tip)], w * r, 0.05 * r, hc, ow)

    def eyes(self, pn, Q, s, fx, ow):
        r = self.r
        kind = 'closed' if s.get('blink', 0) > 0.5 else s.get('eyes', 'dot')
        lx, ly = s.get('look', (0.0, 0.0))
        lx += 0.25 * s['face']
        for su in (-1, 1):
            ex, ey = Q(su * 0.36 + fx, -0.02)
            if kind in ('closed', 'happy'):
                arc = [(ex + math.cos(a) * 0.17 * r, ey + (0.06 if kind == 'happy' else -0.02) * r - math.sin(a) * 0.12 * r *
                        (1 if kind == 'happy' else -0.6)) for a in [math.pi * i / 10 for i in range(11)]]
                pn.line(arc, OUTLINE, 0.07 * r)
                continue
            rx, ry = 0.19 * r, 0.25 * r
            if kind == 'wide':
                rx, ry = 0.23 * r, 0.3 * r
            if kind == 'uneven' and su > 0:
                rx, ry = 0.22 * r, 0.29 * r
            pn.ell(ex, ey, rx, ry, WHITE, ow * 0.9)
            pr = 0.105 * r if kind != 'wide' else 0.085 * r
            px_, py_ = ex + lx * 0.08 * r, ey + ly * 0.09 * r + 0.03 * r
            pn.ell(px_, py_, pr, pr * 1.12, OUTLINE)
            pn.ell(px_ + 0.04 * r, py_ - 0.05 * r, pr * 0.35, pr * 0.35, WHITE)
            if kind == 'sparkle':
                pn.ell(px_ - 0.03 * r, py_ + 0.04 * r, pr * 0.22, pr * 0.22, WHITE)
            lid = {'half': 0.55, 'squint': 0.45, 'sad': 0.35}.get(kind, 0.0)
            if lid:
                top = [(ex + math.cos(a) * (rx + 0.01 * r), ey - math.sin(a) * (ry + 0.01 * r)) for a in [math.pi * i / 12 for i in range(13)]]
                yl = ey - ry + 2 * ry * lid
                tilt = (0.08 * r * su) if kind == 'sad' else (-0.06 * r * su if kind == 'squint' else 0)
                pn.poly(top + [(ex - rx, yl - tilt), (ex + rx, yl + tilt)][::-1], self.L['skin'])
                pn.line([(ex - rx, yl - tilt), (ex + rx, yl + tilt)], OUTLINE, 0.06 * r)
        # brows
        br = s.get('brows')
        for su in (-1, 1):
            bx, by = Q(su * 0.36 + fx, -0.42)
            lift = {'raised': -0.12, 'worried': -0.06, 'angry': 0.02}.get(br, 0.0)
            if br == 'uneven':
                lift = -0.12 if su > 0 else 0.02
            slope = {'angry': 0.14, 'worried': -0.12}.get(br, 0.0) * su
            a = (bx - 0.15 * r, by + lift * r - slope * r)
            b = (bx + 0.15 * r, by + lift * r + slope * r)
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 0.04 * r)
            pn.tube([a, m, b], 0.07 * r, 0.07 * r, OUTLINE, 0)

    def mouth(self, pn, Q, s, fx, ow):
        r = self.r
        kind = s.get('mouth', 'smile')
        talk = s.get('talk', 0.0)
        mx, my = Q(fx * 1.15, 0.5)
        if talk > 0.12 and kind not in ('teeth',):
            h = (0.08 + 0.2 * talk) * r
            w = 0.22 * r if kind != 'grin' else 0.27 * r
            sad = kind in ('frown', 'wobble')
            pts = []
            for i in range(17):
                a = math.pi * i / 16
                pts.append((mx - math.cos(a) * w, my + (math.sin(a) * h if not sad else -math.sin(a) * h * 0.6) - (0 if not sad else -h * 0.4)))
            pts += [(mx + w, my - 0.02 * r), (mx, my - 0.05 * r), (mx - w, my - 0.02 * r)] if not sad else [(mx + w, my + h * 0.45), (mx - w, my + h * 0.45)]
            pn.poly(pts, MOUTH_IN, ow * 0.8)
            if talk > 0.4:
                pn.ell(mx + 0.02 * r, my + h * 0.6, w * 0.5, h * 0.3, TONGUE)
            return
        if kind == 'grin':
            pts = [(mx - math.cos(math.pi * i / 16) * 0.3 * r, my + math.sin(math.pi * i / 16) * 0.24 * r) for i in range(17)]
            pn.poly(pts + [(mx + 0.3 * r, my - 0.02 * r), (mx - 0.3 * r, my - 0.02 * r)], MOUTH_IN, ow * 0.8)
            pn.ell(mx, my + 0.15 * r, 0.14 * r, 0.06 * r, TONGUE)
            pn.poly([(mx - 0.26 * r, my), (mx + 0.26 * r, my), (mx + 0.22 * r, my + 0.06 * r), (mx - 0.22 * r, my + 0.06 * r)], WHITE)
        elif kind == 'o':
            pn.ell(mx, my + 0.04 * r, 0.12 * r, 0.15 * r, MOUTH_IN, ow * 0.8)
        elif kind == 'teeth':
            pts = [(mx - 0.25 * r, my - 0.06 * r), (mx + 0.25 * r, my - 0.06 * r), (mx + 0.22 * r, my + 0.12 * r), (mx - 0.22 * r, my + 0.12 * r)]
            pn.poly(pts, WHITE, ow * 0.8)
            pn.line([(mx - 0.22 * r, my + 0.03 * r), (mx + 0.22 * r, my + 0.03 * r)], OUTLINE, 0.03 * r)
        else:
            curve = {'smile': 0.11, 'smirk': 0.07, 'frown': -0.1, 'flat': 0.0, 'wobble': 0.0}.get(kind, 0.08)
            w = 0.2 * r
            pts = []
            for i in range(11):
                u = i / 10 * 2 - 1
                yy = my + curve * r * (1 - u * u) - (0.05 * r * u if kind == 'smirk' else 0)
                if kind == 'wobble':
                    yy += 0.035 * r * math.sin(u * 3 * math.pi)
                pts.append((mx + u * w, yy))
            pn.line(pts, OUTLINE, 0.07 * r)


def character_look(**kw):
    base = dict(hair='tuft', acc=(), skin=(244, 200, 160), shirt=(255, 138, 61), pants=(59, 74, 107),
                hair_col=(58, 42, 30), shoes=(40, 40, 52), accent=(229, 57, 53))
    base.update(kw)
    return base

#!/usr/bin/env python3
"""Colourful cartoon look: filled characters on painted sets, Shorts-style captions.

Uses the same acting rig (stickman_rig.Timeline / Rig.joints / Rig.face) and the same timing + camera
as b9engine, but draws everything in flat colour with dark outlines instead of single-pen whiteboard ink.

A project does:
    import b9engine as E; from color_world import *
    E.setup(__file__, aspect='9:16')
    set_background(lambda t: bedroom(sky=...))
    character(t_live, keys, x, ground, r, look=MAIN, speech=E.speech_of(speaker='main'))
    title_card(t0, t1, 'TEXT', y, color)
    render()
"""
import math, os, sys, json, argparse, subprocess
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b9engine as E
from stickman_rig import Rig, Timeline, lerp, clamp, ease_back
from b9_sketch_kit import layout_rounded_text, ease_in_out

R = 2                       # supersample
OUTLINE = (34, 30, 44)
WHITE = (255, 255, 255)

# ------------------------------------------------------------------ looks
MAIN = dict(hair='tuft', acc=('scarf',), skin=(244, 200, 160), shirt=(255, 138, 61), pants=(59, 74, 107),
            hair_col=(58, 42, 30), shoes=(40, 40, 52), accent=(229, 57, 53))
FRIEND = dict(hair='spiky', acc=('glasses', 'tie'), skin=(141, 90, 59), shirt=(79, 163, 224), pants=(46, 46, 56),
              hair_col=(24, 22, 26), shoes=(30, 30, 36), accent=(255, 205, 64))

ACTORS, CARDS, OBJECTS, SFX = [], [], [], []
_BG = {'fn': None, 'cache': {}}


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, u):
    return tuple(int(round(lerp(a[i], b[i], u))) for i in range(3))


# ------------------------------------------------------------------ drawing primitives (logical coords, scaled by R)
def S(p):
    return (p[0] * R, p[1] * R)


def limb(d, pts, col, w, ow):
    """Thick round-capped stroke with a dark outline."""
    P = [S(p) for p in pts]
    for c, ww in ((OUTLINE, w + 2 * ow), (col, w)):
        rr = ww * R / 2
        d.line(P, fill=c, width=max(1, int(ww * R)), joint='curve')
        for x, y in (P[0], P[-1]):
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c)


def blob(d, cx, cy, rx, ry, col, ow=0.0):
    if ow:
        d.ellipse([(cx - rx - ow) * R, (cy - ry - ow) * R, (cx + rx + ow) * R, (cy + ry + ow) * R], fill=OUTLINE)
    d.ellipse([(cx - rx) * R, (cy - ry) * R, (cx + rx) * R, (cy + ry) * R], fill=col)


def poly(d, pts, col, ow=0.0):
    P = [S(p) for p in pts]
    if ow:
        d.line(P + [P[0]], fill=OUTLINE, width=int(2 * ow * R), joint='curve')
    d.polygon(P, fill=col)
    if ow:
        d.line(P + [P[0]], fill=OUTLINE, width=max(1, int(ow * R)), joint='curve')


def rrect(d, x, y, w, h, rad, col, ow=0.0):
    if ow:
        d.rounded_rectangle([(x - ow) * R, (y - ow) * R, (x + w + ow) * R, (y + h + ow) * R], radius=(rad + ow) * R, fill=OUTLINE)
    d.rounded_rectangle([x * R, y * R, (x + w) * R, (y + h) * R], radius=rad * R, fill=col)


def text_strokes(d, s, x, y, cap, col, w, outline=0.0, center=True):
    tw, sps = layout_rounded_text(s, 0, 0, cap)
    ox = x - tw / 2 if center else x
    for c, ww in ([(OUTLINE, w + 2 * outline)] if outline else []) + [(col, w)]:
        for sp in sps:
            P = [((ox + px) * R, (y + py) * R) for px, py in sp]
            if len(P) > 1:
                d.line(P, fill=c, width=max(1, int(ww * R)), joint='curve')
            rr = ww * R / 2
            for px, py in (P[0], P[-1]):
                d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=c)
    return tw


# ------------------------------------------------------------------ character
class ColorRig(Rig):
    def __init__(self, r, look):
        super().__init__(r=r, look=look)
        self.L = look

    def draw(self, d, s, x, ground):
        r, L = self.r, self.L
        J = self.joints(s, x, ground)
        ow = max(1.6, 0.055 * r)
        # shadow
        hx = J['hip'][0]
        sh_w = 0.95 * r * (1 - min(0.5, s['hop'] / 160))
        d.ellipse([(hx - sh_w) * R, (ground - 0.13 * r) * R, (hx + sh_w) * R, (ground + 0.13 * r) * R], fill=(0, 0, 0, 40))
        face = s.get('face', 1)
        # legs + shoes
        for side in ('l', 'r'):
            limb(d, [J['hip'], J[f'{side}_kn'], J[f'{side}_foot']], L['pants'], 0.36 * r, ow)
            fx, fy = J[f'{side}_foot']
            blob(d, fx + face * 0.16 * r, fy - 0.06 * r, 0.27 * r, 0.14 * r, L['shoes'], ow)
        # torso (shirt)
        n, hp = J['neck'], J['hip']
        ax, ay = hp[0] - n[0], hp[1] - n[1]
        Ln = math.hypot(ax, ay) or 1
        px, py = -ay / Ln, ax / Ln
        top = (n[0] + ax * 0.06, n[1] + ay * 0.06)
        bot = (hp[0] + ax * 0.06, hp[1] + ay * 0.06)
        tw, bw = 0.42 * r, 0.40 * r
        torso = [(top[0] + px * tw, top[1] + py * tw), (bot[0] + px * bw, bot[1] + py * bw),
                 (bot[0] - px * bw, bot[1] - py * bw), (top[0] - px * tw, top[1] - py * tw)]
        poly(d, torso, L['shirt'], ow)
        # tie / scarf under arms
        if 'tie' in L['acc']:
            k = r / 40
            u = (ax / Ln, ay / Ln)
            a = (n[0] + u[0] * 6 * k, n[1] + u[1] * 6 * k)
            tie = [(a[0] - px * 5 * k, a[1] - py * 5 * k), (a[0] + px * 5 * k, a[1] + py * 5 * k),
                   (a[0] + u[0] * 44 * k + px * 7 * k, a[1] + u[1] * 44 * k + py * 7 * k),
                   (a[0] + u[0] * 54 * k, a[1] + u[1] * 54 * k),
                   (a[0] + u[0] * 44 * k - px * 7 * k, a[1] + u[1] * 44 * k - py * 7 * k)]
            poly(d, tie, L['accent'], ow * 0.7)
        # arms: sleeve (shirt) + forearm (skin) + hand
        for side in ('l', 'r'):
            sh_, el, hd = J['sh'], J[f'{side}_el'], J[f'{side}_hand']
            limb(d, [sh_, el], L['shirt'], 0.3 * r, ow)
            limb(d, [el, hd], L['skin'], 0.22 * r, ow)
            blob(d, hd[0], hd[1], 0.16 * r, 0.16 * r, L['skin'], ow)
        if 'scarf' in L['acc']:
            wrap, *tails = self.scarf(J, s, s.get('_t', 0.0))
            for tl in tails:
                limb(d, tl, L['accent'], 0.2 * r, ow)
            cx_ = sum(p[0] for p in wrap) / len(wrap)
            cy_ = sum(p[1] for p in wrap) / len(wrap)
            blob(d, cx_, cy_, 0.44 * r, 0.15 * r, L['accent'], ow)
        # props
        for side in ('l', 'r'):
            pr = s.get(f'{side}_prop')
            if pr == 'phone':
                el, hd = J[f'{side}_el'], J[f'{side}_hand']
                b = self.prop('phone', el, hd)[0][0][:4]
                poly(d, b, (40, 44, 60), ow * 0.8)
                c = [(lerp(b[i][0], sum(q[0] for q in b) / 4, 0.25), lerp(b[i][1], sum(q[1] for q in b) / 4, 0.25)) for i in range(4)]
                poly(d, c, (120, 200, 255))
                blob(d, hd[0], hd[1], 0.15 * r, 0.15 * r, L['skin'], ow * 0.8)   # thumb over the phone
        # head
        cx, cy = J['head']
        ang = J['head_ang']
        P = self._local(cx, cy, ang)
        self.hair_back(d, P, ow)
        blob(d, cx, cy, r, r, L['skin'], ow)
        blob(d, *P(-0.55, 0.32), 0.17 * r, 0.1 * r, mix(L['skin'], (240, 120, 120), 0.45))
        blob(d, *P(0.55, 0.32), 0.17 * r, 0.1 * r, mix(L['skin'], (240, 120, 120), 0.45))
        self.hair_front(d, P, s.get('_t', 0.0), ow)
        for pts, c, wd in self.face(s, cx, cy, ang, extras=False):
            col = OUTLINE if c == self.ink else c
            limb(d, pts, col, wd * 1.25, 0) if len(pts) > 1 else blob(d, pts[0][0], pts[0][1], wd * 0.9, wd * 0.9, col)
        if 'glasses' in L['acc']:
            for sx in (-1, 1):
                q = P(sx * 0.34, -0.12)
                d.ellipse([(q[0] - 0.22 * r) * R, (q[1] - 0.19 * r) * R, (q[0] + 0.22 * r) * R, (q[1] + 0.19 * r) * R],
                          outline=OUTLINE, width=int(2.6 * R))
            limb(d, [P(-0.12, -0.14), P(0.12, -0.14)], OUTLINE, 2.4, 0)
        for pts, c, wd in self.face(s, cx, cy, ang, extras=True, only_extras=True):
            col = OUTLINE if c == self.ink else c
            limb(d, pts, col, wd * 1.3, 0) if len(pts) > 1 else blob(d, pts[0][0], pts[0][1], wd, wd, col)

    def hair_back(self, d, P, ow):
        if self.L['hair'] == 'bun':
            q = P(0, -1.18)
            blob(d, q[0], q[1], 0.36 * self.r, 0.3 * self.r, self.L['hair_col'], ow)

    def hair_front(self, d, P, t, ow):
        L, r = self.L, self.r
        cap = [P(math.cos(a) * 1.02, math.sin(a) * 1.02) for a in [math.pi + i * math.pi / 14 for i in range(15)]]
        if L['hair'] == 'spiky':
            sw = 0.04 * math.sin(t * 3.1)
            spikes = [P(-1.02, -0.05), P(-0.95, -0.75), P(-0.62 + sw, -1.38), P(-0.38, -0.98), P(-0.1 + sw, -1.5),
                      P(0.15, -1.0), P(0.45 + sw, -1.4), P(0.6, -0.92), P(0.98, -0.7), P(1.02, -0.05),
                      P(0.7, -0.45), P(0.2, -0.55), P(-0.4, -0.5)]
            poly(d, spikes, L['hair_col'], ow)
            return
        # cap of hair + tuft strokes
        band = cap + [P(0.9, -0.3), P(0.4, -0.55), P(-0.2, -0.5), P(-0.8, -0.3)]
        poly(d, band, L['hair_col'], ow)
        for p in self.hair(P, t):
            limb(d, p, L['hair_col'], 0.13 * r, ow * 0.8)


def character(t_live, keys, x, ground, r, look, speech=(), mirror=False, seed=0, t_end=1e9):
    tl = Timeline(keys, x, seed=seed, mirror=mirror, speech=speech)
    ACTORS.append(dict(t0=t_live, t1=t_end, tl=tl, rig=ColorRig(r, look), ground=ground))
    return tl


# ------------------------------------------------------------------ sets
def bedroom(sky=0.0, W=720, H=1280, floor_y=860):
    """Warm bedroom. sky: 0 = midday, 0.5 = sunset, 1 = night (seen through the window)."""
    im = Image.new('RGB', (W * R, H * R))
    d = ImageDraw.Draw(im, 'RGBA')
    wall_top, wall_bot = hexc('fbe3c0'), hexc('f6cf9c')
    dark = clamp(sky - 0.45) * 0.55
    for y in range(0, floor_y * R, 4):
        c = mix(wall_top, wall_bot, y / (floor_y * R))
        d.rectangle([0, y, W * R, y + 4], fill=mix(c, (60, 60, 110), dark))
    # wainscot strip
    d.rectangle([0, (floor_y - 120) * R, W * R, floor_y * R], fill=mix(hexc('e9b980'), (50, 50, 100), dark))
    d.rectangle([0, (floor_y - 126) * R, W * R, (floor_y - 116) * R], fill=mix(hexc('fff4e2'), (80, 80, 120), dark))
    # floor planks
    for i, y in enumerate(range(floor_y, H, 28)):
        c = hexc('c98b5b') if i % 2 else hexc('bf7f50')
        d.rectangle([0, y * R, W * R, (y + 28) * R], fill=mix(c, (40, 40, 80), dark))
    for i in range(14):
        x = (i * 97 + (i % 3) * 31) % W
        y = floor_y + (i % 6) * 28
        d.line([(x * R, y * R), (x * R, (y + 28) * R)], fill=mix(hexc('a8693f'), (30, 30, 60), dark), width=2 * R)
    # window with sky
    wx, wy, ww, wh = 390, 330, 250, 260
    day, sunset, night = hexc('8fd3ff'), hexc('ff9e6b'), hexc('1d2557')
    if sky < 0.5:
        s_top, s_bot = mix(hexc('5fb8f5'), hexc('7a5cc9'), sky * 2), mix(day, sunset, sky * 2)
    else:
        s_top, s_bot = mix(hexc('7a5cc9'), hexc('0e1230'), (sky - 0.5) * 2), mix(sunset, night, (sky - 0.5) * 2)
    rrect(d, wx - 16, wy - 16, ww + 32, wh + 32, 10, hexc('ffffff'), 3)
    for y in range(wy, wy + wh):
        d.line([(wx * R, y * R), ((wx + ww) * R, y * R)], fill=mix(s_top, s_bot, (y - wy) / wh), width=R)
    if sky < 0.75:                                    # sun sinking
        sy_ = wy + 60 + sky * 260
        sc = mix(hexc('ffe066'), hexc('ff7043'), clamp(sky * 1.6))
        d.ellipse([(wx + 160 - 34) * R, (sy_ - 34) * R, (wx + 160 + 34) * R, (sy_ + 34) * R], fill=sc)
    if sky > 0.55:                                    # moon + stars
        a = int(255 * clamp((sky - 0.55) / 0.3))
        d.ellipse([(wx + 60) * R, (wy + 40) * R, (wx + 104) * R, (wy + 84) * R], fill=(255, 248, 220, a))
        d.ellipse([(wx + 74) * R, (wy + 34) * R, (wx + 116) * R, (wy + 76) * R], fill=s_top + (a,))
        for i in range(14):
            sx_, sy2 = wx + 20 + (i * 53) % (ww - 40), wy + 20 + (i * 37) % (wh // 2)
            d.ellipse([(sx_ - 2) * R, (sy2 - 2) * R, (sx_ + 2) * R, (sy2 + 2) * R], fill=(255, 255, 255, a))
    # rooftops silhouette
    roof = mix(hexc('5c7aa8'), hexc('101530'), sky)
    for i, (bx, bh) in enumerate(((0, 70), (60, 110), (120, 55), (170, 95), (215, 70))):
        d.rectangle([(wx + bx) * R, (wy + wh - bh) * R, (wx + min(ww, bx + 58)) * R, (wy + wh) * R], fill=roof)
        if sky > 0.6:
            for j in range(2):
                d.rectangle([(wx + bx + 12 + j * 18) * R, (wy + wh - bh + 14) * R, (wx + bx + 20 + j * 18) * R,
                             (wy + wh - bh + 24) * R], fill=(255, 214, 102))
    d.rectangle([(wx + ww / 2 - 4) * R, wy * R, (wx + ww / 2 + 4) * R, (wy + wh) * R], fill=WHITE)
    d.rectangle([wx * R, (wy + wh / 2 - 4) * R, (wx + ww) * R, (wy + wh / 2 + 4) * R], fill=WHITE)
    # curtains
    for side in (-1, 1):
        x0 = wx - 34 if side < 0 else wx + ww + 4
        poly(d, [(x0, wy - 30), (x0 + 30, wy - 30), (x0 + 30 + side * 8, wy + wh + 40), (x0 - side * 6, wy + wh + 40)],
             mix(hexc('5bbfb5'), (30, 40, 80), dark), 2.5)
    rrect(d, wx - 50, wy - 40, ww + 100, 12, 6, hexc('8a5a3b'), 2)
    # poster
    rrect(d, 80, 300, 150, 190, 6, hexc('ffffff'), 3)
    d.rectangle([92 * R, 312 * R, 218 * R, 478 * R], fill=mix(hexc('ffd27f'), (60, 60, 100), dark))
    poly(d, [(92, 478), (140, 380), (170, 430), (190, 400), (218, 478)], mix(hexc('5aa469'), (30, 50, 60), dark))
    d.ellipse([180 * R, 330 * R, 206 * R, 356 * R], fill=mix(hexc('ff7f50'), (80, 60, 90), dark))
    # rug
    d.ellipse([140 * R, (floor_y + 120) * R, 600 * R, (floor_y + 220) * R], fill=mix(hexc('e2667a'), (60, 40, 80), dark))
    d.ellipse([175 * R, (floor_y + 135) * R, 565 * R, (floor_y + 205) * R], outline=mix(hexc('ffd1dc'), (80, 60, 100), dark), width=3 * R)
    # plant
    poly(d, [(620, floor_y - 2), (690, floor_y - 2), (680, floor_y - 70), (630, floor_y - 70)], hexc('d9774b'), 3)
    for a in (-60, -30, 0, 25, 55):
        ex = 655 + 70 * math.sin(math.radians(a))
        ey = floor_y - 80 - 70 * math.cos(math.radians(a))
        limb(d, [(655, floor_y - 70), (ex, ey)], hexc('3f9d58'), 4, 1.5)
        blob(d, ex, ey, 18, 10, hexc('4caf50'), 2.5)
    # desk
    rrect(d, 22, floor_y - 172, 210, 22, 6, hexc('9b6440'), 3)
    rrect(d, 34, floor_y - 152, 20, 152, 4, hexc('7d4e30'), 3)
    rrect(d, 200, floor_y - 152, 20, 152, 4, hexc('7d4e30'), 3)
    rrect(d, 60, floor_y - 150, 130, 54, 4, hexc('b87a52'), 3)
    blob(d, 125, floor_y - 123, 6, 6, hexc('ffd27f'), 2)
    # desk lamp + mug
    limb(d, [(64, floor_y - 172), (84, floor_y - 236), (120, floor_y - 250)], hexc('2f3e57'), 5, 2)
    poly(d, [(108, floor_y - 262), (148, floor_y - 242), (132, floor_y - 226)], hexc('ffcc4d'), 2.5)
    rrect(d, 50, floor_y - 182, 30, 12, 4, hexc('2f3e57'), 2)
    if sky > 0.55:
        a = int(110 * clamp((sky - 0.55) / 0.3))
        d.polygon([S((132, floor_y - 236)), S((200, floor_y - 172)), S((90, floor_y - 172))], fill=(255, 230, 140, a))
    return im


def set_background(fn, steps=24):
    """fn(t) -> (key, builder) ; images are cached by key so animated skies stay cheap."""
    _BG['fn'] = fn


def background(t):
    key, build = _BG['fn'](t)
    if key not in _BG['cache']:
        _BG['cache'][key] = build()
    return _BG['cache'][key]


# ------------------------------------------------------------------ overlays
def title_card(t0, t1, text, y, color, cap=40, text_col=WHITE, tilt=0.0):
    CARDS.append(dict(t0=t0, t1=t1, text=text, y=y, color=color, cap=cap, text_col=text_col))


def phone_on_desk(t1, x, y):
    OBJECTS.append(dict(kind='phone', t0=0, t1=t1, x=x, y=y))


def draw_card(d, c, t):
    u = clamp((t - c['t0']) / 0.35)
    v = clamp((c['t1'] - t) / 0.2)
    if u <= 0 or v <= 0:
        return
    sc = ease_back(u, 2.2) * v
    tw, _ = layout_rounded_text(c['text'], 0, 0, c['cap'])
    cap = c['cap'] * sc
    w_, h_ = (tw + 56) * sc, (c['cap'] + 40) * sc
    x0, y0 = E.W / 2 - w_ / 2, c['y'] - h_ / 2
    rrect(d, x0 + 6 * sc, y0 + 8 * sc, w_, h_, 22 * sc, (0, 0, 0, 50))
    rrect(d, x0, y0, w_, h_, 22 * sc, c['color'], 3.5 * sc)
    if sc > 0.2:
        text_strokes(d, c['text'], E.W / 2, c['y'] - cap * 0.5, cap, c['text_col'], 4.2 * sc)


def draw_object(d, o, t):
    if o['t0'] <= t < o['t1'] and o['kind'] == 'phone':
        poly(d, [(o['x'], o['y']), (o['x'] + 46, o['y']), (o['x'] + 50, o['y'] + 9), (o['x'] + 4, o['y'] + 9)], (40, 44, 60), 2)


def draw_captions(d, t, scale):
    """Shorts captions: bold white with outline; the word being spoken turns yellow."""
    i = None
    for k, c in enumerate(E.CAPS):
        nxt = E.CAPS[k + 1] if k + 1 < len(E.CAPS) else None
        end = min(nxt['start'], c['end'] + 0.6) if nxt else c['end'] + 0.6
        if c['start'] - 0.05 <= t < end:
            i = k
    if i is None:
        return
    c = E.CAPS[i]
    words = [x for x in E.WORDS if x.get('line') == c['line']]
    text_words = c['text'].split()
    cap = E.CAP['cap_h'] * 1.05
    lines, cur, wsum = [], [], 0
    sp = cap * 0.55
    for wi, tok in enumerate(text_words):
        ww = layout_rounded_text(tok.upper(), 0, 0, cap)[0]
        if cur and wsum + sp + ww > E.W * 0.86:
            lines.append(cur)
            cur, wsum = [], 0
        cur.append((wi, tok.upper(), ww))
        wsum += (sp if len(cur) > 1 else 0) + ww
    lines.append(cur)
    # which caption word is being spoken (map by index; caption may be shorter than the spoken line)
    spoken = -1
    for k, x in enumerate(words):
        if x['s'] <= t:
            spoken = k
    for li, ln in enumerate(lines):
        tot = sum(w_ for _, _, w_ in ln) + sp * (len(ln) - 1)
        x = E.W / 2 - tot / 2
        y = E.CAP['y'] + li * cap * 1.6
        for wi, tok, ww in ln:
            col = (255, 214, 0) if wi == spoken else WHITE
            text_strokes(d, tok, x, y, cap, col, 5.2, outline=3.2, center=False)
            x += ww + sp


# ------------------------------------------------------------------ render loop
def frame(t):
    im = background(t).copy()
    d = ImageDraw.Draw(im, 'RGBA')
    for o in OBJECTS:
        draw_object(d, o, t)
    for a in sorted(ACTORS, key=lambda a: a['ground']):
        if a['t0'] <= t < a['t1']:
            s = a['tl'].state(t)
            a['rig'].draw(d, s, s['x'], a['ground'])
    cx, cy, z = E.cam_at(t)
    W, H = E.W, E.H
    if abs(z - 1.0) > 1e-3 or abs(cx - W / 2) > 0.5 or abs(cy - H / 2) > 0.5:
        vw, vh = W / z, H / z
        x0 = clamp(cx - vw / 2, 0, W - vw)
        y0 = clamp(cy - vh / 2, 0, H - vh)
        im = im.crop((int(x0 * R), int(y0 * R), int((x0 + vw) * R), int((y0 + vh) * R))).resize((W * R, H * R), Image.LANCZOS)
        d = ImageDraw.Draw(im, 'RGBA')
    for c in CARDS:
        draw_card(d, c, t)
    draw_captions(d, t, 1.0)
    return im.resize((E.OUT_W, E.OUT_H), Image.LANCZOS)


def render():
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='t0', type=float, default=0.0)
    ap.add_argument('--to', dest='t1', type=float, default=E.DUR)
    ap.add_argument('--frames', default='')
    ap.add_argument('--out', default=os.path.join(E.HERE, 'out/video_silent.mp4'))
    a = ap.parse_args()
    os.makedirs(os.path.join(E.HERE, 'out'), exist_ok=True)
    json.dump({'sfx': SFX, 'camera': E.CAM}, open(os.path.join(E.HERE, 'events.json'), 'w'), indent=1)
    if a.frames:
        for tt in [float(x) for x in a.frames.split(',')]:
            p = os.path.join(E.HERE, f'out/frame_{tt:05.2f}.png')
            frame(tt).save(p)
            print(p)
        return
    proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{E.OUT_W}x{E.OUT_H}',
                             '-r', str(E.FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', a.out],
                            stdin=subprocess.PIPE)
    for i in range(int(round(a.t0 * E.FPS)), int(round(a.t1 * E.FPS))):
        proc.stdin.write(frame(i / E.FPS).tobytes())
    proc.stdin.close()
    proc.wait()
    print('wrote', a.out)

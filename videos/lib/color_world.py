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
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b9engine as E
from stickman_rig import Rig, Timeline, lerp, clamp, ease_back
from b9_sketch_kit import layout_rounded_text, ease_in_out
from toon import ToonRig, ToonTimeline

R = 2                       # supersample
FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/fonts/Fredoka.ttf')   # SIL OFL
_FONTS = {}
SAFE = dict(top=0.10, bottom=0.21, right=0.12)     # YouTube Shorts UI overlays (fractions of the frame)
HILITE = {'main': (255, 214, 0), 'friend': (120, 225, 255)}
OUTLINE = (34, 30, 44)
WHITE = (255, 255, 255)

# ------------------------------------------------------------------ looks
MAIN = dict(hair='tuft', acc=('scarf',), skin=(244, 200, 160), shirt=(255, 138, 61), pants=(59, 74, 107),
            hair_col=(58, 42, 30), shoes=(40, 40, 52), accent=(229, 57, 53))
FRIEND = dict(hair='spiky', acc=('glasses', 'tie'), skin=(141, 90, 59), shirt=(79, 163, 224), pants=(46, 46, 56),
              hair_col=(24, 22, 26), shoes=(30, 30, 36), accent=(255, 205, 64))

ACTORS, CARDS, OBJECTS, SFX, MUSIC = [], [], [], [], []


def font(size, weight='Bold'):
    key = (max(4, int(round(size * R))), weight)
    if key not in _FONTS:
        f = ImageFont.truetype(FONT_PATH, key[0])
        f.set_variation_by_name(weight)
        _FONTS[key] = f
    return _FONTS[key]


def ftw(text, size, weight='Bold'):
    return font(size, weight).getlength(text) / R


def ftext(d, text, x, y, size, fill, stroke=0.0, stroke_fill=None, anchor='mm', weight='Bold'):
    d.text((x * R, y * R), text, font=font(size, weight), fill=fill, anchor=anchor,
           stroke_width=int(round(stroke * R)), stroke_fill=stroke_fill or OUTLINE)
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
            elif pr == 'book':
                el, hd = J[f'{side}_el'], J[f'{side}_hand']
                b = self.prop('book', el, hd)[0][0][:4]
                poly(d, b, (230, 70, 80), ow * 0.8)
                m0 = ((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2)
                m1 = ((b[2][0] + b[3][0]) / 2, (b[2][1] + b[3][1]) / 2)
                limb(d, [m0, m1], (255, 245, 225), 2.4, 0)
            elif pr == 'cup':
                hd = J[f'{side}_hand']
                poly(d, [(hd[0] - 0.24 * r, hd[1] - 0.4 * r), (hd[0] + 0.24 * r, hd[1] - 0.4 * r),
                         (hd[0] + 0.18 * r, hd[1] + 0.25 * r), (hd[0] - 0.18 * r, hd[1] + 0.25 * r)], (255, 255, 255), ow * 0.8)
                blob(d, hd[0], hd[1], 0.15 * r, 0.15 * r, L['skin'], ow * 0.8)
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


def character(t_live, keys, x, ground, r, look, speech=(), mirror=False, seed=0, t_end=1e9, toon=True, seat_h=None):
    if toon:
        tl = ToonTimeline(keys, x, seed=seed, mirror=mirror, speech=speech)
        rig = ToonRig(r, look, seat_h=seat_h)
    else:                                   # the original stick-figure body
        tl, rig = Timeline(keys, x, seed=seed, mirror=mirror, speech=speech), ColorRig(r, look)
    ACTORS.append(dict(t0=t_live, t1=t_end, tl=tl, rig=rig, ground=ground, r=r, toon=toon))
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


# ------------------------------------------------------------------ more sets
def living_room(sky=0.0, W=720, H=1280, floor_y=760):
    """Living room with a sofa (seat top = SOFA_SEAT for ground 890, r 60), window, shelf and lamp."""
    im = Image.new('RGB', (W * R, H * R))
    d = ImageDraw.Draw(im, 'RGBA')
    dark = clamp(sky - 0.45) * 0.55
    wt, wb = hexc('d8efe9'), hexc('b9dfd6')
    for y in range(0, floor_y * R, 4):
        d.rectangle([0, y, W * R, y + 4], fill=mix(mix(wt, wb, y / (floor_y * R)), (50, 50, 100), dark))
    # wallpaper dots
    for i in range(60):
        x, y = (i * 83) % W + (i // 9 % 2) * 40, 40 + (i // 9) * 100
        if y < floor_y - 30:
            d.ellipse([(x - 4) * R, (y - 4) * R, (x + 4) * R, (y + 4) * R], fill=mix(hexc('a6d4c9'), (50, 50, 100), dark))
    d.rectangle([0, (floor_y - 14) * R, W * R, floor_y * R], fill=mix(hexc('fffaf0'), (80, 80, 120), dark))
    for i, y in enumerate(range(floor_y, H, 30)):
        d.rectangle([0, y * R, W * R, (y + 30) * R], fill=mix(hexc('d9a066') if i % 2 else hexc('cf9459'), (40, 40, 80), dark))
    for i in range(16):
        x, y = (i * 113 + (i % 4) * 29) % W, floor_y + (i % 7) * 30
        d.line([(x * R, y * R), (x * R, (y + 30) * R)], fill=mix(hexc('b5793f'), (30, 30, 60), dark), width=2 * R)
    # window (left)
    wx, wy, ww, wh = 70, 250, 220, 250
    if sky < 0.5:
        s_top, s_bot = mix(hexc('5fb8f5'), hexc('7a5cc9'), sky * 2), mix(hexc('8fd3ff'), hexc('ff9e6b'), sky * 2)
    else:
        s_top, s_bot = mix(hexc('7a5cc9'), hexc('0e1230'), (sky - 0.5) * 2), mix(hexc('ff9e6b'), hexc('1d2557'), (sky - 0.5) * 2)
    rrect(d, wx - 14, wy - 14, ww + 28, wh + 28, 10, WHITE, 3)
    view = Image.new('RGB', (ww * R, wh * R))          # everything outside is clipped by pasting this into the frame
    v = ImageDraw.Draw(view, 'RGBA')
    for y in range(wh):
        v.line([(0, y * R), (ww * R, y * R)], fill=mix(s_top, s_bot, y / wh), width=R)
    if sky < 0.75:
        sy_ = 55 + sky * 250
        v.ellipse([(150 - 30) * R, (sy_ - 30) * R, (150 + 30) * R, (sy_ + 30) * R],
                  fill=mix(hexc('ffe066'), hexc('ff7043'), clamp(sky * 1.6)))
    if sky > 0.55:
        a = int(255 * clamp((sky - 0.55) / 0.3))
        v.ellipse([50 * R, 40 * R, 92 * R, 82 * R], fill=(255, 248, 220, a))
        v.ellipse([63 * R, 34 * R, 103 * R, 74 * R], fill=s_top + (a,))
        for i in range(12):
            sx_, sy2 = 16 + (i * 47) % (ww - 30), 16 + (i * 31) % (wh // 2)
            v.ellipse([(sx_ - 2) * R, (sy2 - 2) * R, (sx_ + 2) * R, (sy2 + 2) * R], fill=(255, 255, 255, a))
    hills = mix(hexc('6fbf73'), hexc('14301f'), sky)
    v.ellipse([-60 * R, (wh - 70) * R, 140 * R, (wh + 90) * R], fill=hills)
    v.ellipse([90 * R, (wh - 50) * R, (ww + 80) * R, (wh + 110) * R], fill=mix(hills, (0, 0, 0), 0.15))
    im.paste(view, (wx * R, wy * R))
    d.rectangle([(wx + ww / 2 - 4) * R, wy * R, (wx + ww / 2 + 4) * R, (wy + wh) * R], fill=WHITE)
    d.rectangle([wx * R, (wy + wh / 2 - 4) * R, (wx + ww) * R, (wy + wh / 2 + 4) * R], fill=WHITE)
    rrect(d, wx - 24, wy + wh + 10, ww + 48, 14, 5, WHITE, 2.5)
    # shelf (right) with books + clock
    rrect(d, 450, 380, 220, 14, 4, hexc('8a5a3b'), 2.5)
    bx = 462
    for i, (bw, bh, c) in enumerate(((22, 70, 'e76f51'), (18, 60, '2a9d8f'), (26, 76, 'f4a261'), (20, 64, '264653'),
                                    (24, 54, 'e9c46a'))):
        rrect(d, bx, 380 - bh, bw, bh, 3, mix(hexc(c), (40, 40, 80), dark), 2)
        bx += bw + 4
    blob(d, 620, 344, 28, 28, mix(hexc('fffaf0'), (80, 80, 120), dark), 3)
    limb(d, [(620, 344), (620, 326)], OUTLINE, 3, 0)
    limb(d, [(620, 344), (634, 350)], OUTLINE, 3, 0)
    # floor lamp (right)
    limb(d, [(640, floor_y + 120), (640, 560)], hexc('2f3e57'), 6, 2)
    blob(d, 640, floor_y + 122, 34, 9, hexc('2f3e57'), 2)
    poly(d, [(600, 560), (680, 560), (664, 500), (616, 500)], hexc('ffcf70'), 3)
    if sky > 0.55:
        a = int(120 * clamp((sky - 0.55) / 0.3))
        d.polygon([S((604, 562)), S((676, 562)), S((720, 760)), S((560, 760))], fill=(255, 230, 140, a))
    # rug
    d.ellipse([60 * R, (floor_y + 175) * R, 660 * R, (floor_y + 285) * R], fill=mix(hexc('7b6fd6'), (40, 40, 80), dark))
    d.ellipse([100 * R, (floor_y + 192) * R, 620 * R, (floor_y + 268) * R], outline=mix(hexc('c9c2ff'), (60, 60, 100), dark), width=3 * R)
    # sofa (back, seat, arms)
    sofa, sofa_d = mix(hexc('ef7b5a'), (50, 40, 80), dark), mix(hexc('d8603f'), (40, 30, 70), dark)
    rrect(d, 40, 640, 420, 140, 26, sofa_d, 3.5)                         # backrest
    rrect(d, 62, 660, 185, 110, 20, sofa, 3)                             # back cushions
    rrect(d, 253, 660, 185, 110, 20, sofa, 3)
    rrect(d, 40, 770, 420, 90, 16, sofa_d, 3.5)                          # seat base
    rrect(d, 60, 756, 190, 40, 14, sofa, 3)                              # seat cushions
    rrect(d, 250, 756, 190, 40, 14, sofa, 3)
    rrect(d, 14, 712, 56, 150, 22, sofa_d, 3.5)                          # arms
    rrect(d, 430, 712, 56, 150, 22, sofa_d, 3.5)
    for x in (58, 440):
        rrect(d, x, 858, 14, 26, 3, hexc('5a3a26'), 2)
    blob(d, 380, 730, 34, 30, mix(hexc('ffd166'), (50, 50, 90), dark), 3)  # pillow
    return im


SOFA = dict(seat_top=756, x0=60, x1=440)


# ------------------------------------------------------------------ overlays
def pop(t, t0, t1, inn=0.32, out=0.18):
    u, v = clamp((t - t0) / inn), clamp((t1 - t) / out)
    if u <= 0 or v <= 0:
        return 0.0
    return ease_back(u, 2.2) * ease_in_out(v)


def title_card(t0, t1, text, y, color, size=44, text_col=WHITE):
    CARDS.append(dict(kind='card', t0=t0, t1=t1, text=text, y=y, color=color, size=size, text_col=text_col))


def timer(t0, t1, x, y, v0, v1, rad=70, color=(32, 191, 107), run=(None, None), full=120):
    """Countdown-style ring showing elapsed v0->v1 seconds while running between run=(ta, tb)."""
    ta, tb = run
    CARDS.append(dict(kind='timer', t0=t0, t1=t1, x=x, y=y, v0=v0, v1=v1, rad=rad, color=color,
                      ta=ta if ta is not None else t0, tb=tb if tb is not None else t1, full=full))


def checklist(t0, t1, x, y, items, ticks, w_=230, title='TO-DO'):
    """Sticky note. ticks: {index: time it gets ticked}."""
    CARDS.append(dict(kind='list', t0=t0, t1=t1, x=x, y=y, items=items, ticks=ticks, w=w_, title=title))
    for i, tt in ticks.items():
        SFX.append(('ding', tt, 0.28))


def end_card(t0, t1, line1, line2='FOLLOW FOR MORE'):
    CARDS.append(dict(kind='end', t0=t0, t1=t1, line1=line1, line2=line2))


def phone_on_desk(t1, x, y):
    OBJECTS.append(dict(kind='phone', t0=0, t1=t1, x=x, y=y))


def obj(kind, t0, t1, x, y):
    OBJECTS.append(dict(kind=kind, t0=t0, t1=t1, x=x, y=y))


def draw_card(d, c, t):
    if c['kind'] == 'fn':                      # custom screen-space drawing (inserts, wipes, effects)
        if c['t0'] <= t < c['t1']:
            c['fn'](d, t)
        return
    sc = pop(t, c['t0'], c['t1'])
    if sc <= 0.01:
        return
    k = c['kind']
    if k == 'card':
        size = c['size'] * sc
        w_, h_ = ftw(c['text'], c['size']) * sc + 60 * sc, (c['size'] + 34) * sc
        x0, y0 = E.W / 2 - w_ / 2, c['y'] - h_ / 2
        rrect(d, x0 + 5 * sc, y0 + 8 * sc, w_, h_, 24 * sc, (0, 0, 0, 55))
        rrect(d, x0, y0, w_, h_, 24 * sc, c['color'], 3.5 * sc)
        ftext(d, c['text'], E.W / 2, c['y'] + 1, size, c['text_col'], stroke=2.2 * sc, stroke_fill=OUTLINE)
    elif k == 'timer':
        x, y, rad = c['x'], c['y'], c['rad'] * sc
        u = clamp((t - c['ta']) / max(1e-6, c['tb'] - c['ta']))
        v = lerp(c['v0'], c['v1'], u)
        blob(d, x + 4, y + 7, rad + 10, rad + 10, (0, 0, 0, 55))
        blob(d, x, y, rad + 10, rad + 10, WHITE, 3.5 * sc)
        frac = (v % c['full']) / c['full'] if v < c['full'] or c['full'] <= 0 else 1.0
        d.arc([(x - rad) * R, (y - rad) * R, (x + rad) * R, (y + rad) * R], -90, -90 + 360 * frac,
              fill=c['color'], width=int(14 * sc * R))
        txt = f'{int(v) // 60}:{int(v) % 60:02d}'
        ftext(d, txt, x, y + 2, 38 * sc, OUTLINE)
    elif k == 'list':
        x, y, w_ = c['x'], c['y'], c['w'] * sc
        h_ = (62 + 42 * len(c['items'])) * sc
        rrect(d, x + 5, y + 8, w_, h_, 8, (0, 0, 0, 50))
        rrect(d, x, y, w_, h_, 8 * sc, (255, 236, 140), 3 * sc)
        rrect(d, x + w_ / 2 - 30 * sc, y - 10 * sc, 60 * sc, 22 * sc, 4, (240, 120, 120, 200))
        ftext(d, c['title'], x + w_ / 2, y + 32 * sc, 28 * sc, OUTLINE)
        for i, it in enumerate(c['items']):
            yy = y + (76 + 42 * i) * sc
            bx = x + 22 * sc
            rrect(d, bx, yy - 13 * sc, 26 * sc, 26 * sc, 5 * sc, WHITE, 2.5 * sc)
            tt = c['ticks'].get(i)
            done = tt is not None and t >= tt
            ftext(d, it, bx + 40 * sc, yy + 1, 25 * sc, (120, 110, 90) if done else OUTLINE, anchor='lm', weight='SemiBold')
            if done:
                q = clamp((t - tt) / 0.18)
                pts = [(bx + 4 * sc, yy), (bx + 11 * sc, yy + 9 * sc), (bx + 30 * sc, yy - 16 * sc)]
                seg = pts[:2] if q < 0.4 else pts
                limb(d, seg, (32, 170, 90), 6 * sc, 0)
                tw = ftw(it, 25 * sc, 'SemiBold')
                limb(d, [(bx + 38 * sc, yy + 1), (bx + 40 * sc + tw * q, yy + 1)], (90, 80, 70), 3 * sc, 0)
    elif k == 'end':
        a = int(150 * clamp((t - c['t0']) / 0.3))
        d.rectangle([0, 0, E.W * R, E.H * R], fill=(25, 20, 45, a))
        y1 = E.H * 0.40
        ftext(d, c['line1'], E.W / 2, y1, 54 * sc, WHITE, stroke=5, stroke_fill=OUTLINE)
        w_ = ftw(c['line2'], 40) * sc + 70 * sc
        rrect(d, E.W / 2 - w_ / 2, y1 + 70 * sc, w_, 74 * sc, 37 * sc, (255, 64, 64), 3.5 * sc)
        ftext(d, c['line2'], E.W / 2, y1 + 108 * sc, 40 * sc, WHITE)


def draw_object(d, o, t):
    if not (o['t0'] <= t < o['t1']):
        return
    if o['kind'] == 'fn':                      # custom world-space drawing (behind actors, or in front with front=True)
        o['fn'](d, t)
        return
    if o['kind'] == 'phone':
        poly(d, [(o['x'], o['y']), (o['x'] + 46, o['y']), (o['x'] + 50, o['y'] + 9), (o['x'] + 4, o['y'] + 9)], (40, 44, 60), 2)
    elif o['kind'] == 'book':
        poly(d, [(o['x'], o['y']), (o['x'] + 60, o['y']), (o['x'] + 64, o['y'] + 14), (o['x'] + 4, o['y'] + 14)], (230, 70, 80), 2.5)
    elif o['kind'] == 'table':
        rrect(d, o['x'], o['y'], 200, 20, 8, hexc('9b6440'), 3)
        rrect(d, o['x'] + 20, o['y'] + 18, 14, 60, 3, hexc('7d4e30'), 2.5)
        rrect(d, o['x'] + 166, o['y'] + 18, 14, 60, 3, hexc('7d4e30'), 2.5)


def caption_lines(c, size):
    lines, cur, wsum = [], [], 0.0
    sp = size * 0.28
    for wi, tok in enumerate(c['text'].upper().split()):
        ww = ftw(tok, size)
        if cur and wsum + sp + ww > E.W * (1 - 2 * 0.09):
            lines.append(cur)
            cur, wsum = [], 0.0
        cur.append((wi, tok, ww))
        wsum += (sp if len(cur) > 1 else 0) + ww
    return lines + [cur], sp


def caption_chunks(c, words, max_words=4, max_w=None):
    """Split a caption into short chunks (break after punctuation or every few words) timed by its words."""
    toks = c['text'].upper().split()
    if len(toks) != len(words):                       # caption differs from speech: show it whole
        return [(0, len(toks), c['start'])]
    max_w = max_w or E.W * 0.80
    size = E.CAP['cap_h']
    chunks, i0 = [], 0
    for i, tok in enumerate(toks):
        cur = toks[i0:i + 1]
        last = i == len(toks) - 1
        nxt_w = ftw(' '.join(toks[i0:i + 2]), size) if not last else 0
        if last or tok[-1] in '.,?!' or len(cur) >= max_words or nxt_w > max_w:
            chunks.append((i0, i + 1, words[i0]['s']))
            i0 = i + 1
    return chunks


def draw_captions(d, t):
    """Shorts captions inside the safe zone: 1-4 chunky words at a time; the spoken word pops in the speaker's colour."""
    i = None
    for k, c in enumerate(E.CAPS):
        nxt = E.CAPS[k + 1] if k + 1 < len(E.CAPS) else None
        end = min(nxt['start'], c['end'] + 0.5) if nxt else c['end'] + 0.5
        if c['start'] - 0.05 <= t < end:
            i = k
    if i is None:
        return
    c = E.CAPS[i]
    words = [x for x in E.WORDS if x.get('line') == c['line']]
    toks = c['text'].upper().split()
    chunks = caption_chunks(c, words)
    j = 0
    for k, (a_, b_, ts_) in enumerate(chunks):
        if ts_ - 0.05 <= t:
            j = k
    a_, b_, t0 = chunks[j]
    size = E.CAP['cap_h']
    spoken, ts = -1, 0.0
    for k, x in enumerate(words):
        if x['s'] <= t:
            spoken, ts = k, x['s']
    hl = HILITE.get(c.get('speaker'), HILITE['main'])
    sc = 0.85 + 0.15 * ease_back(clamp((t - t0 + 0.05) / 0.16), 2.0)
    sz0 = size * sc
    sp = sz0 * 0.28
    ws = [ftw(tok, sz0) for tok in toks[a_:b_]]
    x = E.W / 2 - (sum(ws) + sp * (len(ws) - 1)) / 2
    for k, tok in enumerate(toks[a_:b_]):
        act = a_ + k == spoken
        sz = sz0 * (1 + 0.1 * (1 - clamp((t - ts) / 0.15))) if act else sz0
        ftext(d, tok, x + ws[k] / 2, E.CAP['y'], sz, hl if act else WHITE, stroke=size * 0.12, stroke_fill=OUTLINE)
        x += ws[k] + sp


def draw_safe(d):
    W, H = E.W, E.H
    d.rectangle([0, 0, W * R, SAFE['top'] * H * R], fill=(255, 0, 0, 60))
    d.rectangle([0, (1 - SAFE['bottom']) * H * R, W * R, H * R], fill=(255, 0, 0, 60))
    d.rectangle([(1 - SAFE['right']) * W * R, 0, W * R, H * R], fill=(255, 0, 0, 60))


# ------------------------------------------------------------------ render loop
SHOW_SAFE = False


def frame(t):
    im = background(t).copy()
    d = ImageDraw.Draw(im, 'RGBA')
    for o in OBJECTS:
        if not o.get('front'):
            draw_object(d, o, t)
    for a in sorted(ACTORS, key=lambda a: a['ground']):
        if a['t0'] <= t < a['t1']:
            s = a['tl'].state(t, a['r']) if a.get('toon') else a['tl'].state(t)
            a['rig'].draw(d, s, s['x'], a['ground'])
    for o in OBJECTS:
        if o.get('front'):
            draw_object(d, o, t)
    cx, cy, z = E.cam_at(t)
    W, H = E.W, E.H
    if abs(z - 1.0) > 1e-3 or abs(cx - W / 2) > 0.5 or abs(cy - H / 2) > 0.5:
        vw, vh = W / z, H / z
        x0 = clamp(cx - vw / 2, 0, W - vw)
        y0 = clamp(cy - vh / 2, 0, H - vh)
        im = im.crop((int(x0 * R), int(y0 * R), int((x0 + vw) * R), int((y0 + vh) * R))).resize((W * R, H * R), Image.BICUBIC)
        d = ImageDraw.Draw(im, 'RGBA')
    if not os.environ.get('COVER'):                  # covers are clean frames: no captions / cards
        for c in CARDS:
            draw_card(d, c, t)
        draw_captions(d, t)
    if SHOW_SAFE:
        draw_safe(d)
    return im.resize((E.OUT_W, E.OUT_H), Image.LANCZOS)


def _encode(t0, t1, out):
    proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{E.OUT_W}x{E.OUT_H}',
                             '-r', str(E.FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', out],
                            stdin=subprocess.PIPE)
    for i in range(int(round(t0 * E.FPS)), int(round(t1 * E.FPS))):
        proc.stdin.write(frame(i / E.FPS).tobytes())
    proc.stdin.close()
    proc.wait()


def render():
    global SHOW_SAFE
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='t0', type=float, default=0.0)
    ap.add_argument('--to', dest='t1', type=float, default=E.DUR)
    ap.add_argument('--frames', default='')
    ap.add_argument('--safe', action='store_true', help='overlay the Shorts UI zones on --frames output')
    ap.add_argument('--jobs', type=int, default=1)
    ap.add_argument('--out', default=os.path.join(E.HERE, 'out/video_silent.mp4'))
    a = ap.parse_args()
    SHOW_SAFE = a.safe
    os.makedirs(os.path.join(E.HERE, 'out'), exist_ok=True)
    json.dump({'sfx': SFX, 'camera': E.CAM, 'duration': E.DUR, 'music_cues': MUSIC}, open(os.path.join(E.HERE, 'events.json'), 'w'), indent=1)
    if a.frames:
        for tt in [float(x) for x in a.frames.split(',')]:
            p = os.path.join(E.HERE, f'out/frame_{tt:05.2f}.png')
            frame(tt).save(p)
            print(p)
        return
    if a.jobs <= 1:
        _encode(a.t0, a.t1, a.out)
    else:                                   # split into segments rendered by child processes, then concat
        n0, n1 = int(round(a.t0 * E.FPS)), int(round(a.t1 * E.FPS))
        cuts = [n0 + (n1 - n0) * k // a.jobs for k in range(a.jobs + 1)]
        segs, procs = [], []
        for k in range(a.jobs):
            seg = os.path.join(E.HERE, f'out/_seg{k}.mp4')
            segs.append(seg)
            procs.append(subprocess.Popen([sys.executable, sys.argv[0], '--from', str(cuts[k] / E.FPS),
                                           '--to', str(cuts[k + 1] / E.FPS), '--out', seg]))
        for p_ in procs:
            p_.wait()
        lst = os.path.join(E.HERE, 'out/_segs.txt')
        open(lst, 'w').write(''.join(f"file '{os.path.basename(s_)}'\n" for s_ in segs))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', a.out], check=True)
        for s_ in segs + [lst]:
            os.remove(s_)
    print('wrote', a.out)

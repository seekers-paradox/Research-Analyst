#!/usr/bin/env python3
"""Project-local B9 renderer: 'Three Tricks Your Brain Plays on You' (16:9).
Logical canvas 1280x720, supersampled x2, delivered 1920x1080 @30fps.
Usage: render.py [--from S] [--to S] [--frames t1,t2,...] [--out file.mp4]
"""
import sys, math, json, subprocess, argparse, os
from PIL import Image, ImageDraw

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../stickman-video-director/skills/directing-stickman-videos/scripts')
sys.path.insert(0, KIT)
from b9_sketch_kit import (CANVAS_BG, INK, RED, GRAY, SerialPen, layout_rounded_text, make_circle,
                           arc_pts, ease_pen, ease_in_out, clamp, lerp, draw_handles, draw_cursor, draw_b9_caption)

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, R, FPS = 1280, 720, 2, 30
OUT_W, OUT_H = 1920, 1080
T = json.load(open(os.path.join(HERE, 'audio/chapter_timings.json')))
WORDS, CAPS, DUR = T['words'], T['captions'], T['duration']

CUTS = {1: 0.0, 2: 7.9, 3: 22.1, 4: 35.3, 5: 47.4}
STROKES, XFORM, UI, SFX, LATE = [], {}, [], [], []


def w(shot, token, nth=0):
    """Start time of the nth word in a shot starting with token."""
    hits = [x for x in WORDS if x['shot'] == shot and x['word'].lower().strip(".,:?!'").startswith(token.lower())]
    return hits[nth]['s']


def plen(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


class Pen(SerialPen):
    def at(self, t, label=''):
        if self.t > t + 0.45:
            LATE.append((self.scene, label, round(t, 2), round(self.t, 2)))
        self.advance_to(t)

    def p(self, gid, pts, speed=1150, mind=0.06, lift=0.05, color=INK, width=3.0, wobble=0.6):
        self.add_path(gid, pts, max(mind, plen(pts) / speed), lift=lift, color=color, width=width, wobble=wobble)

    def text(self, gid, s, x, y, cap=24, color=INK, cps=15, center=False, width=2.4):
        tw, _ = layout_rounded_text(s, 0, 0, cap)
        if center:
            x = x - tw / 2
        self.add_label(gid, s, x, y, cap_h=cap, dur=max(0.25, len(s.replace(' ', '')) / cps), color=color, width=width)
        return x, tw


# ---------- shape helpers (all return point lists) ----------
def line(a, b):
    return [a, b]


def circle(cx, cy, r, ry=None, steps=34, seed=1):
    return make_circle(cx, cy, r, ry, steps=steps, seed=seed)


def heart(cx, cy, s):
    pts = []
    for i in range(33):
        t = math.pi * 2 * i / 32
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 16, cy + y * s / 16))
    return pts


def bumpy(cx, cy, rx, ry, bumps=9, amp=0.12, steps=110, spiky=False, phase=0.0):
    pts = []
    for i in range(steps + 1):
        th = -math.pi / 2 + math.pi * 2 * i / steps * 1.01
        k = abs(math.sin(bumps * (th + phase) / 2))
        f = 1 + amp * (k if not spiky else (1 - 2 * abs((bumps * (th + phase) / (2 * math.pi)) % 1 - 0.5)))
        pts.append((cx + math.cos(th) * rx * f, cy + math.sin(th) * ry * f))
    return pts


def wave(x0, y0, x1, y1, amp=6, n=3, steps=30):
    pts = []
    for i in range(steps + 1):
        u = i / steps
        x, y = lerp(x0, x1, u), lerp(y0, y1, u)
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1
        off = math.sin(u * math.pi * 2 * n) * amp
        pts.append((x - dy / L * off, y + dx / L * off))
    return pts


def curve(a, c, b, steps=24):
    return [((1 - u) ** 2 * a[0] + 2 * (1 - u) * u * c[0] + u * u * b[0],
             (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * c[1] + u * u * b[1]) for u in (i / steps for i in range(steps + 1))]


def arrow_head(tip, frm, size=12):
    ang = math.atan2(tip[1] - frm[1], tip[0] - frm[0])
    a1 = (tip[0] - size * math.cos(ang - 0.45), tip[1] - size * math.sin(ang - 0.45))
    a2 = (tip[0] - size * math.cos(ang + 0.45), tip[1] - size * math.sin(ang + 0.45))
    return [a1, tip, a2]


def rect(x, y, w_, h_):
    return [(x, y), (x + w_, y), (x + w_, y + h_), (x, y + h_), (x, y - 1)]


def figure(pen, gid, cx, top, r=40, body=100, eyes=(0, 0), smile=True, larm=None, rarm=None, ground=True, speed=1150, arms=True, lift=0.05):
    hy = top + r
    pen.p(gid, circle(cx, hy, r, steps=36, seed=hash(gid) % 7), speed=speed)
    ex, ey = eyes
    e = r * 0.32
    pen.p(gid, line((cx - e + ex, hy - r * 0.22 + ey), (cx - e + ex, hy - r * 0.02 + ey)), mind=0.05, width=2.6)
    pen.p(gid, line((cx + e + ex, hy - r * 0.22 + ey), (cx + e + ex, hy - r * 0.02 + ey)), mind=0.05, width=2.6)
    if smile:
        pen.p(gid, arc_pts(cx + ex, hy + r * 0.12 + ey, r * 0.36, r * 0.24, 20, 160, 10), mind=0.08, width=2.6)
    neck, hip = hy + r, hy + r + body
    pen.p(gid, line((cx, neck), (cx, hip)), speed=speed)
    sh = neck + body * 0.2
    la = larm or (cx - r * 0.9, sh + body * 0.45)
    ra = rarm or (cx + r * 0.9, sh + body * 0.45)
    if arms:
        pen.p(gid, line((cx, sh), la), speed=speed, lift=lift)
        pen.p(gid, line((cx, sh), ra), speed=speed, lift=lift)
    foot = hip + body * 0.8
    pen.p(gid, line((cx, hip), (cx - r * 0.8, foot)), speed=speed, lift=lift)
    pen.p(gid, line((cx, hip), (cx + r * 0.8, foot)), speed=speed, lift=lift)
    if ground:
        pen.p(gid, line((cx - r * 2.2, foot + 2), (cx + r * 2.2, foot + 2)), speed=1300, color=GRAY, width=2.2)
    return {'head': (cx, hy), 'la': la, 'ra': ra, 'foot': foot, 'neck': neck}


def brain(pen, gid, cx, cy, rx, ry, speed=1200, squiggles=True):
    pen.p(gid, bumpy(cx, cy, rx, ry, bumps=11, amp=0.09), speed=speed)
    pen.p(gid, wave(cx, cy - ry * 0.95, cx, cy + ry * 0.75, amp=5, n=3), speed=speed)
    if not squiggles:
        return
    pen.p(gid, wave(cx - rx * 0.75, cy - ry * 0.25, cx - rx * 0.2, cy - ry * 0.35, amp=7, n=1.5), speed=speed, width=2.6)
    pen.p(gid, wave(cx + rx * 0.2, cy + ry * 0.25, cx + rx * 0.72, cy + ry * 0.15, amp=7, n=1.5), speed=speed, width=2.6)


def percent(pen, gid, x, y, cap, color):
    pen.p(gid, circle(x + cap * 0.17, y + cap * 0.2, cap * 0.16, steps=14), mind=0.06, color=color, width=2.4)
    pen.p(gid, line((x + cap * 0.78, y - cap * 0.02), (x + 0.02 * cap, y + cap * 1.02)), mind=0.06, color=color, width=2.4)
    pen.p(gid, circle(x + cap * 0.63, y + cap * 0.8, cap * 0.16, steps=14), mind=0.06, color=color, width=2.4)


def oval_bubble(pen, gid, cx, cy, rx, ry, tail_to, color=INK):
    pen.p(gid, circle(cx, cy, rx, ry, steps=40), speed=1000, color=color, width=2.6)
    a = (cx - rx * 0.15, cy + ry * 0.95)
    b = (cx + rx * 0.12, cy + ry * 0.97)
    pen.p(gid, [a, tail_to, b], speed=900, color=color, width=2.6)


# ================= SCENES =================
def scene1():
    pen = Pen(STROKES, 1, CUTS[1] + 0.25)
    # brain first: "Your brain is brilliant."
    brain(pen, 'brain', 830, 280, 150, 105, squiggles=False)
    pen.at(w(1, 'brilliant'), 'brilliant')
    for a, b in [((975, 165), (995, 145)), ((985, 190), (1015, 185)), ((955, 150), (960, 125))]:
        pen.p('spark', line(a, b), mind=0.06, width=2.4)
    pen.text('lbl_brilliant', 'brilliant', 760, 115, cap=28)
    # "...running a few old tricks on you" -> the person
    pen.at(w(1, 'running'), 'you')
    f = figure(pen, 'you', 380, 205, r=44, body=105)
    pen.at(w(1, 'tricks'), 'grin')
    pen.p('grin', arc_pts(775, 242, 15, 6, 200, 340, 8), mind=0.07, width=2.6)       # raised brow
    pen.p('grin', line((775, 256), (775, 272)), mind=0.05, width=2.6)
    pen.p('grin', line((885, 258), (885, 272)), mind=0.05, width=2.6)
    pen.p('grin', curve((770, 318), (845, 340), (900, 306)), mind=0.1, width=2.6)      # smirk
    pen.text('lbl_tricks', 'old tricks', 830, 405, cap=26, color=RED, center=True)
    a0, a1 = (670, 235), (445, 215)
    pen.p('trick_arrow', curve(a0, (560, 150), a1), color=RED, width=2.6)
    pen.p('trick_arrow', arrow_head(a1, (470, 190)), mind=0.06, color=RED, width=2.6)
    pen.at(w(1, 'notice') - 0.4, 'q')
    pen.p('q', arc_pts(380, 132, 13, 13, 200, 420, 12), mind=0.12, width=2.8)
    pen.p('q', line((380, 145), (380, 158)), mind=0.05, width=2.8)
    pen.p('q', circle(380, 168, 1.6, steps=6), mind=0.04, width=3.2)


def scene2():
    pen = Pen(STROKES, 2, CUTS[2] + 0.2)
    pen.text('h2', 'Negativity bias', 60, 45, cap=30)
    P, L, HANG, BW = (640, 230), 200, 140, 70
    # scale: post, base, beam, pans
    pen.p('post', line((640, 232), (640, 520)), speed=1100)
    pen.p('post', line((575, 522), (705, 522)), speed=1100)
    pen.p('beam', line((P[0] - L, P[1]), (P[0] + L, P[1])), speed=1200)
    pen.p('beam', circle(P[0], P[1], 7, steps=14), mind=0.06)
    for side, gid in ((-1, 'panL'), (1, 'panR')):
        ex = P[0] + side * L
        pen.p(gid, line((ex, P[1]), (ex - BW, P[1] + HANG)), speed=1300, width=2.4)
        pen.p(gid, line((ex, P[1]), (ex + BW, P[1] + HANG)), speed=1300, width=2.4)
        pen.p(gid, arc_pts(ex, P[1] + HANG, BW + 4, 22, 180, 0, 16), speed=1200)
    # ten compliments: hearts on the left pan
    pen.at(w(2, 'compliments') - 0.3, 'hearts')
    lx, base = P[0] - L, P[1] + HANG
    rows = [(4, base - 14), (3, base - 32), (2, base - 50), (1, base - 68)]
    for n, y in rows:
        for i in range(n):
            pen.p('panL', heart(lx + (i - (n - 1) / 2) * 25, y, 10), mind=0.075, lift=0.025, color=RED, width=2.3)
    # one insult, drawn off to the side
    pen.at(w(2, 'insult') - 0.2, 'insult')
    ic = (1080, 165)
    pen.p('insult', bumpy(ic[0], ic[1], 50, 33, bumps=14, amp=0.22, spiky=True, steps=120), speed=900, color=INK, width=2.8)
    pen.text('insult', 'insult', ic[0], ic[1] - 9, cap=19, color=RED, center=True, cps=14)
    # drag the insult onto the right pan (pen paused)
    t_acq = max(pen.t + 0.1, w(2, 'which') - 0.05)
    dest = (P[0] + L, base - 34)
    off = (dest[0] - ic[0], dest[1] - ic[1])
    t_mv0, t_mv1 = t_acq + 0.3, t_acq + 1.15
    t_rel = t_mv1 + 0.25
    tip0, tip1, TH = t_rel + 0.05, t_rel + 0.75, math.radians(11)

    def drag_off(t):
        u = ease_in_out(clamp((t - t_mv0) / (t_mv1 - t_mv0)))
        return off[0] * u, off[1] * u

    def theta(t):
        return TH * ease_in_out(clamp((t - tip0) / (tip1 - tip0)))

    def rot(t):
        th = theta(t)
        c, s = math.cos(th), math.sin(th)
        return (c, -s, P[0] - c * P[0] + s * P[1], s, c, P[1] - s * P[0] - c * P[1])

    def tr(dx, dy):
        return (1, 0, dx, 0, 1, dy)

    def panL(t):
        th = theta(t)
        return tr(L - L * math.cos(th), -L * math.sin(th))

    def panR(t):
        th = theta(t)
        return tr(L * math.cos(th) - L, L * math.sin(th))

    def insult(t):
        dx, dy = drag_off(t)
        _, _, px, _, _, py = panR(t)
        return tr(dx + px, dy + py)

    XFORM.update({'beam': rot, 'panL': panL, 'panR': panR, 'insult': insult})
    bb = (ic[0] - 62, ic[1] - 45, 124, 90)

    def bounds(t):
        dx, dy = drag_off(t)
        return (bb[0] + dx, bb[1] + dy, bb[2], bb[3])

    def cursor(t):
        x, y, w_, h_ = bounds(t)
        if t < t_mv0:   # glide in from the right to the box corner
            u = ease_in_out(clamp((t - t_acq) / 0.3))
            return (lerp(1230, x + w_ * 0.62, u), lerp(110, y + h_ * 0.28, u))
        return (x + w_ * 0.62, y + h_ * 0.28)

    UI.append({'scene': 2, 'start': t_acq, 'end': t_rel, 'bounds': bounds, 'cursor': cursor, 'sel_from': t_acq + 0.18,
               'record': {'object': 'insult cloud', 'reason': 'put the one insult on the scale against ten compliments',
                          'source': [ic[0], ic[1]], 'dest': [dest[0], dest[1]], 'acquire': round(t_acq, 2),
                          'move': [round(t_mv0, 2), round(t_mv1, 2)], 'release': round(t_rel, 2)}})
    SFX.extend([('select', t_acq + 0.18, 0.35), ('drop', t_mv1, 0.45), ('click', t_rel, 0.35), ('thunk', tip1 - 0.08, 0.5)])
    pen.advance_to(tip1 + 0.15)
    # threat vs reward labels (at final tipped positions)
    dyL, dyR = -L * math.sin(TH), L * math.sin(TH)
    pen.at(w(2, 'ancestors'), 'labels')
    pen.text('lbl_reward', 'reward', lx, base + dyL + 28, cap=24, color=GRAY, center=True)
    pen.text('lbl_threat', 'threat', P[0] + L, base + dyR + 28, cap=24, color=RED, center=True)
    pen.at(w(2, 'weighs') - 0.3, 'weighs')
    pen.p('weighs', line((985, 300), (985, 400)), color=RED, width=2.8)
    pen.p('weighs', arrow_head((985, 400), (985, 300)), mind=0.06, color=RED, width=2.8)
    pen.text('weighs', 'weighs more', 1005, 335, cap=24, color=RED)
    return pen


def scene3():
    pen = Pen(STROKES, 3, CUTS[3] + 0.2)
    pen.text('h3', 'Confirmation bias', 60, 45, cap=30)
    pen.at(w(3, 'once') - 0.9, 'fig')
    f = figure(pen, 'me', 250, 255, r=38, body=95, eyes=(5, -3), rarm=(305, 360))
    pen.p('bubble', circle(292, 238, 5, steps=10), mind=0.05, width=2.4)
    pen.p('bubble', circle(306, 214, 8, steps=14), mind=0.06, width=2.4)
    pen.p('bubble', bumpy(365, 160, 92, 40, bumps=10, amp=0.1), speed=1000, width=2.6)
    pen.text('bubble', "I'm right!", 365, 148, cap=22, center=True, cps=14)
    pen.at(w(3, 'notice') - 0.1, 'mag')
    pen.p('mag', line((305, 360), (338, 334)), mind=0.08, width=3.2)
    pen.p('mag', circle(356, 318, 22, steps=26), mind=0.12)
    xs, y1, y2 = [560, 760, 960], 165, 375

    def card(gid, x, y, ok):
        col = INK if ok else GRAY
        pen.p(gid, rect(x, y, 84, 58), speed=1400, color=col, width=2.4)
        if ok:
            pen.p(gid, [(x + 26, y + 30), (x + 38, y + 43), (x + 60, y + 15)], mind=0.12, color=INK, width=3.0)
        else:
            pen.p(gid, line((x + 30, y + 17), (x + 54, y + 41)), mind=0.07, color=GRAY, width=2.6)
            pen.p(gid, line((x + 54, y + 17), (x + 30, y + 41)), mind=0.07, color=GRAY, width=2.6)
    for i, x in enumerate(xs):
        card(f'agree{i}', x, y1, True)
    pen.at(w(3, 'quietly') - 0.2, 'skip')
    for i, x in enumerate(xs):
        card(f'disagree{i}', x, y2, False)
    pen.text('lbl_skip', 'skipped', 1070, 395, cap=22, color=GRAY)
    pen.at(w(3, 'research') - 0.5, 'research')
    pen.p('bracket', [(555, 150), (555, 140), (1050, 140), (1050, 150)], speed=1500, width=2.4)
    pen.text('lbl_research', 'research?', 805, 100, cap=24, center=True)
    pen.at(w(3, 'agreeing') - 0.2, 'loop')
    a, b = (600, 240), (430, 195)
    pen.p('loop', curve(a, (540, 300), b), color=RED, width=2.8)
    pen.p('loop', arrow_head(b, (470, 250)), mind=0.06, color=RED, width=2.8)
    pen.text('loop', 'agreeing with me', 470, 285, cap=22, color=RED)


def scene4():
    pen = Pen(STROKES, 4, CUTS[4] + 0.2)
    pen.text('h4', 'Spotlight effect', 60, 45, cap=30)
    pen.at(w(4, 'spill') - 0.9, 'fig')
    f = figure(pen, 'me', 640, 245, r=40, body=100, larm=(585, 375), rarm=(690, 330), ground=False)
    pen.at(w(4, 'coffee'), 'coffee')
    pen.p('cup', [(690, 330), (700, 312), (722, 318), (712, 340), (690, 330)], mind=0.12, width=2.6)   # tipped cup
    pen.p('stain', bumpy(648, 372, 14, 16, bumps=7, amp=0.3, steps=40), mind=0.14, color=RED, width=2.6)
    pen.p('stain', circle(662, 395, 3.5, steps=8), mind=0.05, color=RED, width=2.4)
    pen.p('spot', line((605, 30), (500, 520)), speed=1500, color=GRAY, width=2.4)
    pen.p('spot', line((675, 30), (780, 520)), speed=1500, color=GRAY, width=2.4)
    pen.p('spot', circle(640, 522, 142, 18, steps=40), speed=1500, color=GRAY, width=2.4)
    # the crowd: three look away, one notices
    crowd = [(150, (-7, 0), False), (300, (-6, 2), False), (985, (7, 2), False), (1130, (-7, 0), True)]
    for i, (cx, eyes, notices) in enumerate(crowd):
        figure(pen, f'c{i}', cx, 300, r=24, body=62, eyes=eyes, smile=False, ground=False, speed=1700, arms=(i == 1), lift=0.025)
        if i == 1:
            pen.p('c1', rect(268, 370, 13, 20), mind=0.08, width=2.2)   # phone
    pen.at(w(4, 'study') - 0.1, 'stat')
    x, tw = pen.text('stat_g', 'guessed 50', 105, 470, cap=26, color=RED)
    percent(pen, 'stat_g', x + tw + 4, 470, 26, RED)
    pen.at(w(4, 'actually') - 0.6, 'stat2')
    pen.p('noticed', line((1130, 262), (1130, 280)), mind=0.06, color=RED, width=3)
    pen.p('noticed', circle(1130, 288, 1.8, steps=6), mind=0.04, color=RED, width=3.2)
    x, tw = pen.text('stat_a', 'actually 25', 930, 470, cap=26)
    percent(pen, 'stat_a', x + tw + 4, 470, 26, INK)


def scene5():
    pen = Pen(STROKES, 5, CUTS[5] + 0.2)
    brain(pen, 'brain', 560, 275, 125, 88, speed=1000)
    for i, s in enumerate(['negativity', 'confirmation', 'spotlight']):
        y = 175 + i * 100
        x, tw = pen.text(f'name{i}', s, 70, y, cap=24, cps=19)
        pen.p(f'name{i}', line((x + tw + 12, y + 12), (418 + abs(i - 1) * 16, 255 + (i - 1) * 30)), speed=1500, width=2.2)
    pen.at(w(5, 'loses') - 0.1, 'power')
    pen.p('power', line((700, 345), (700, 410)), color=RED, width=2.8)
    pen.p('power', arrow_head((700, 410), (700, 345)), mind=0.06, color=RED, width=2.8)
    pen.text('power', 'less power', 718, 365, cap=22, color=RED, cps=16)
    pen.at(w(5, 'next') - 0.2, 'you')
    figure(pen, 'you', 1020, 250, r=38, body=95, eyes=(-5, 0))
    pen.at(w(5, 'argues') - 0.2, 'b1')
    oval_bubble(pen, 'bub_brain', 560, 100, 92, 34, (585, 180))
    pen.text('bub_brain', 'trust me!', 560, 89, cap=22, center=True, cps=16)
    pen.at(w(5, 'second') - 0.4, 'b2')
    oval_bubble(pen, 'bub_you', 1020, 120, 140, 36, (1010, 245))
    pen.text('bub_you', 'second opinion?', 1020, 108, cap=22, color=RED, center=True, cps=16)
    SFX.append(('pop', pen.t + 0.05, 0.25))


for fn in (scene1, scene2, scene3, scene4, scene5):
    fn()

# ---------- validation ----------
for sid in CUTS:
    last = max(s['end'] for s in STROKES if s['scene'] == sid)
    nxt = CUTS.get(sid + 1, DUR)
    if last > nxt - 0.4:
        LATE.append(('OVERRUN scene', sid, round(last, 2), round(nxt, 2)))
json.dump({'strokes': [{k: s[k] for k in ('id', 'scene', 'gid', 'start', 'end')} for s in STROKES]},
          open(os.path.join(HERE, 'strokes.json'), 'w'), indent=0)
json.dump({'sfx': SFX, 'drags': [u['record'] for u in UI], 'cuts': CUTS, 'late': LATE},
          open(os.path.join(HERE, 'events.json'), 'w'), indent=1)


# ---------- rendering ----------
def apply(A, pts):
    a, b, c, d, e, f = A
    return [(a * x + b * y + c, d * x + e * y + f) for x, y in pts]


def draw_stroke(d, s, t, A=None):
    pts = s['pts']
    if t < s['end']:
        u = ease_pen((t - s['start']) / max(1e-6, s['end'] - s['start']))
        n = len(pts)
        k = u * (n - 1)
        i = int(k)
        pts = pts[:i + 1]
        if i < n - 1:
            fr = k - i
            pts = pts + [(lerp(s['pts'][i][0], s['pts'][i + 1][0], fr), lerp(s['pts'][i][1], s['pts'][i + 1][1], fr))]
    if A:
        pts = apply(A, pts)
    if len(pts) < 2:
        return
    sp = [(x * R, y * R) for x, y in pts]
    wd = max(1, int(round(s['width'] * R)))
    d.line(sp, fill=tuple(s['color']), width=wd, joint='curve')
    r = wd / 2
    for x, y in (sp[0], sp[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(s['color']))


def caption_at(t):
    for i, c in enumerate(CAPS):
        nxt = CAPS[i + 1] if i + 1 < len(CAPS) else None
        end = nxt['start'] if nxt and nxt['shot'] == c['shot'] else c['end'] + 0.5
        if c['start'] - 0.05 <= t < end:
            return c['text']
    return None


def scene_at(t):
    return max(k for k, v in CUTS.items() if v <= t + 1e-9)


def frames(times, sink):
    cur, base, committed = None, None, set()
    dyn = set(XFORM)
    for t in times:
        sid = scene_at(t)
        if sid != cur:
            cur, committed = sid, set()
            base = Image.new('RGB', (W * R, H * R), CANVAS_BG)
            # catch up (when starting mid-scene)
        bd = ImageDraw.Draw(base)
        for s in STROKES:
            if s['scene'] == sid and s['gid'] not in dyn and s['end'] <= t and s['id'] not in committed:
                draw_stroke(bd, s, s['end'])
                committed.add(s['id'])
        im = base.copy()
        d = ImageDraw.Draw(im)
        for s in STROKES:
            if s['scene'] != sid or s['start'] >= t:
                continue
            if s['gid'] in dyn:
                draw_stroke(d, s, t, XFORM[s['gid']](t))
            elif s['end'] > t:
                draw_stroke(d, s, t)
        for u in UI:
            if u['scene'] == sid and u['start'] <= t < u['end']:
                if t >= u['sel_from']:
                    draw_handles(d, u['bounds'](t), ss=R)
                cx, cy = u['cursor'](t)
                draw_cursor(d, cx, cy, ss=R)
        cap = caption_at(t)
        if cap:
            draw_b9_caption(d, cap, center_x=640, y=640, cap_h=25, ss=R)
        sink(t, im.resize((OUT_W, OUT_H), Image.LANCZOS))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='t0', type=float, default=0.0)
    ap.add_argument('--to', dest='t1', type=float, default=DUR)
    ap.add_argument('--frames', default='')
    ap.add_argument('--out', default=os.path.join(HERE, 'out/video_silent.mp4'))
    a = ap.parse_args()
    print('late/overrun:', LATE)
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    if a.frames:
        ts = [float(x) for x in a.frames.split(',')]
        # render from scene start so base layer is complete
        for tt in ts:
            s0 = CUTS[scene_at(tt)]
            seq = [s0 + i / FPS for i in range(int((tt - s0) * FPS))] + [tt]
            keep = {}
            frames(seq, lambda t, im: keep.__setitem__('im', im))
            p = os.path.join(HERE, f'out/frame_{tt:05.2f}.png')
            keep['im'].save(p)
            print(p)
        sys.exit(0)
    n0, n1 = int(round(a.t0 * FPS)), int(round(a.t1 * FPS))
    s0 = CUTS[scene_at(a.t0)]
    pre = [s0 + i / FPS for i in range(int(round(s0 * FPS)), n0)] if False else []
    proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OUT_W}x{OUT_H}',
                             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', a.out],
                            stdin=subprocess.PIPE)
    frames([i / FPS for i in range(n0, n1)], lambda t, im: proc.stdin.write(im.tobytes()))
    proc.stdin.close()
    proc.wait()
    print('wrote', a.out)

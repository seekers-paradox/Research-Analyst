#!/usr/bin/env python3
"""Project-local B9 renderer: 'Where Did My Day Go?' (time management, 16:9).
Logical canvas 1280x720, supersampled x2, delivered 1920x1080 @30fps.
Usage: render.py [--from S] [--to S] [--frames t1,t2,...] [--out file.mp4]
"""
import sys, math, json, subprocess, argparse, os
from PIL import Image, ImageDraw

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../stickman-video-director/skills/directing-stickman-videos/scripts')
sys.path.insert(0, KIT)
from b9_sketch_kit import (CANVAS_BG, INK, RED, GRAY, SerialPen, sample_organic, layout_rounded_text, make_circle,
                           arc_pts, ease_pen, ease_in_out, clamp, lerp, draw_handles, draw_cursor, draw_b9_caption)

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, R, FPS = 1280, 720, 2, 30
OUT_W, OUT_H = 1920, 1080
T = json.load(open(os.path.join(HERE, 'audio/chapter_timings.json')))
WORDS, CAPS, DUR = T['words'], T['captions'], T['duration']

CUTS = {1: 0.0, 2: 7.9, 3: 22.1, 4: 35.3, 5: 47.4}
STROKES, XFORM, UI, SFX, LATE = [], {}, [], [], []
HIDE, ACTORS = {}, []          # gid -> time its draw-on strokes hand over to the live rig; live actors
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
from stickman_rig import Rig, Timeline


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


def hero(pen, gid, keys, x, ground, r=36, mirror=False, speed=2300, seed=0):
    """Draw the main character on stroke by stroke, then hand over to the live acting rig."""
    gid = f'{gid}{pen.scene}'
    tl = Timeline(keys, x, seed=seed, mirror=mirror)
    rig = Rig(r=r)
    st = tl.state(pen.t)
    st.update(eyes='dot', brows=None, mouth='smile', extras=(), blink=0.0)
    ps = rig.paths(st, x, ground)
    head, body, limbs, gl, face = ps[0], ps[1], ps[2:6], ps[6], ps[7:]
    order = [head] + face + [body] + [limbs[0], limbs[2], limbs[1], limbs[3]] + [gl]
    for pts, col, w in order:
        pen.p(gid, pts, speed=speed if len(pts) > 3 else 1400, mind=0.035, color=col, width=w, wobble=0.45, lift=0.022)
    HIDE[gid] = pen.t
    ACTORS.append(dict(scene=pen.scene, t_live=pen.t, tl=tl, rig=rig, ground=ground))
    return tl


def draw_actor(d, a, t):
    st = a['tl'].state(t)
    for i, (pts, col, w) in enumerate(a['rig'].paths(st, st['x'], a['ground'])):
        pts = sample_organic(pts, density=4.5, seed=i + 11, wobble=0.45) if len(pts) > 1 else pts
        draw_stroke(d, dict(pts=pts, start=0, end=0, color=col, width=w), t)


# ================= SCENES: "Where Did My Day Go?" =================
CUTS = {1: 0.0, 2: 8.3, 3: 17.1, 4: 29.6, 5: 39.6, 6: 48.8}


def tr(dx, dy):
    return (1, 0, dx, 0, 1, dy)


def rot_about(cx, cy, th):
    c, s = math.cos(th), math.sin(th)
    return (c, -s, cx - c * cx + s * cy, s, c, cy - s * cx - c * cy)


def drag(pen, gids, bb, off, t_acq, what, why, move=0.75, enter=None):
    """Editor-style drag of completed ink: acquire -> continuous move -> land -> release. Pen paused."""
    t_acq = max(t_acq, pen.t + 0.05)
    t_mv0, t_mv1 = t_acq + 0.28, t_acq + 0.28 + move
    t_rel = t_mv1 + 0.22

    def d(t):
        u = ease_in_out(clamp((t - t_mv0) / move))
        return off[0] * u, off[1] * u
    for g in gids:
        XFORM[g] = (lambda t: tr(*d(t)))

    def bounds(t):
        dx, dy = d(t)
        return (bb[0] + dx, bb[1] + dy, bb[2], bb[3])
    ex, ey = enter or (bb[0] + bb[2] + 70, bb[1] - 50)

    def cursor(t):
        x, y, w_, h_ = bounds(t)
        tx, ty = x + w_ * 0.6, y + h_ * 0.3
        if t < t_mv0:
            u = ease_in_out(clamp((t - t_acq) / 0.26))
            return lerp(ex, tx, u), lerp(ey, ty, u)
        return tx, ty
    UI.append({'scene': pen.scene, 'start': t_acq, 'end': t_rel, 'bounds': bounds, 'cursor': cursor, 'sel_from': t_acq + 0.16,
               'record': {'object': what, 'reason': why, 'source': [bb[0], bb[1]], 'dest': [bb[0] + off[0], bb[1] + off[1]],
                          'acquire': round(t_acq, 2), 'move': [round(t_mv0, 2), round(t_mv1, 2)], 'release': round(t_rel, 2)}})
    SFX.extend([('select', t_acq + 0.16, 0.35), ('drop', t_mv1, 0.42), ('click', t_rel, 0.3)])
    pen.advance_to(t_rel + 0.06)
    return t_rel


def card(pen, gid, x, y, label, w_=150, h_=50, color=INK, cap=19):
    pen.p(gid, rect(x, y, w_, h_), speed=1700, color=color, width=2.5)
    pen.text(gid, label, x + w_ / 2, y + h_ / 2 - cap * 0.55, cap=cap, color=color, center=True, cps=19)


def scene1():
    pen = Pen(STROKES, 1, CUTS[1] + 0.2)
    C, Rr = (760, 285), 120
    pen.p('clock', circle(C[0], C[1], Rr, steps=48), speed=1300)
    for k in range(12):
        a = math.radians(k * 30)
        r0 = Rr - (16 if k % 3 == 0 else 9)
        pen.p('clock', line((C[0] + r0 * math.cos(a), C[1] + r0 * math.sin(a)), (C[0] + (Rr - 3) * math.cos(a), C[1] + (Rr - 3) * math.sin(a))),
              mind=0.035, lift=0.02, width=2.4)
    pen.at(w(1, 'twenty') - 0.1, '24h')
    pen.p('hands', line(C, (C[0], C[1] - 70)), mind=0.1, width=3.4)
    pen.p('hands', line(C, (C[0] + 92, C[1])), mind=0.1, width=2.8)
    pen.p('clock', circle(C[0], C[1], 4, steps=10), mind=0.04, width=3)
    pen.text('lbl24', '24h', 915, 120, cap=40, color=RED)
    pen.at(w(1, 'everyone') - 0.2, 'you')
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(0.55, -0.1)),
                      dict(t=w(1, 'vanish') + 0.05, pose='shock', emotion='surprised', hop=True, dur=0.2, look=(0.6, -0.1)),
                      dict(t=w(1, 'anything'), pose='scratch', emotion='confused', dur=0.35)], 330, 495, r=38)
    # the day vanishes: hands whirl round
    s0, s1 = w(1, 'vanish') - 0.15, w(1, 'vanish') + 1.7
    XFORM['hands'] = lambda t: rot_about(C[0], C[1], math.radians(900) * ease_in_out(clamp((t - s0) / (s1 - s0))))
    SFX.append(('whoosh', s0 + 0.1, 0.35))
    pen.at(s0 + 0.15, 'whirl')
    pen.p('whirl', arc_pts(C[0], C[1], Rr + 22, Rr + 22, -70, -20, 12), mind=0.18, color=RED, width=2.6)
    pen.p('whirl', arc_pts(C[0], C[1], Rr + 22, Rr + 22, 110, 160, 12), mind=0.18, color=RED, width=2.6)


def scene2():
    pen = Pen(STROKES, 2, CUTS[2] + 0.2)
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(-0.4, -0.2)),
                      dict(t=w(2, 'urgent'), pose='shock', emotion='scared', hop=True, dur=0.18, look=(-0.6, -0.3)),
                      dict(t=w(2, 'important'), pose='think', emotion='thinking', dur=0.35, look=(0.6, 0.1)),
                      dict(t=w(2, 'emails'), pose='panic', emotion='scared', dur=0.25),
                      dict(t=w(2, 'eat') + 0.1, pose='reach', emotion='sad', dur=0.3, look=(0.7, 0.2)),
                      dict(t=w(2, 'morning') + 0.7, pose='sad', emotion='sad', dur=0.5)], 640, 495, r=38)
    pen.text('h', 'Urgent vs important', 60, 45, cap=30, cps=20)
    pen.at(w(2, 'urgent') - 0.1, 'urgent')
    pen.p('shout', bumpy(400, 205, 95, 45, bumps=16, amp=0.22, spiky=True, steps=130), speed=1500, color=RED, width=2.6)
    pen.text('shout', 'URGENT!', 400, 192, cap=26, color=RED, center=True, cps=18)
    pen.at(w(2, 'important') - 0.1, 'goal')
    gx, gy = 840, 310
    pen.p('goal', rect(gx, gy, 150, 60), speed=1700, color=GRAY, width=2.3)
    pen.text('goal', 'big goal', gx + 75, gy + 18, cap=21, color=GRAY, center=True)
    pen.text('goal', 'shh...', gx + 75, gy - 30, cap=17, color=GRAY, center=True)
    pen.at(w(2, 'emails') - 0.15, 'noise')
    ex, ey = 370, 330                                                     # email
    pen.p('mail', rect(ex, ey, 80, 52), mind=0.12, width=2.6)
    pen.p('mail', [(ex, ey), (ex + 40, ey + 28), (ex + 80, ey)], mind=0.08, width=2.6)
    pen.p('ping', circle(480, 470, 48, 24, steps=30), mind=0.12, width=2.4)    # ping
    pen.text('ping', 'ping!', 480, 460, cap=20, center=True, cps=20)
    fx, fy = 860, 470                                                     # tiny fire
    pen.p('fire', [(fx - 22, fy + 25), (fx - 26, fy), (fx - 10, fy - 22), (fx - 4, fy - 4), (fx + 6, fy - 34),
                   (fx + 18, fy - 6), (fx + 26, fy + 4), (fx + 22, fy + 25), (fx - 22, fy + 25)], mind=0.18, color=RED, width=2.6)
    # the noise pushes the big goal into a corner
    drag(pen, ['goal'], (gx - 10, gy - 40, 170, 112), (1080 - gx, 505 - gy), w(2, 'eat') - 0.3,
         'big goal box', 'urgent noise pushes the important goal aside', move=0.7)
    pen.text('later', 'later...', 1155, 585, cap=18, color=GRAY, center=True)


def scene3():
    pen = Pen(STROKES, 3, CUTS[3] + 0.2)
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(0.5, 0.0)),
                      dict(t=w(3, 'sort'), pose='think', emotion='thinking', dur=0.35),
                      dict(t=w(3, 'do') + 0.1, pose='point', emotion='determined', dur=0.25),
                      dict(t=w(3, 'schedule'), pose='proud', emotion='happy', dur=0.3),
                      dict(t=w(3, 'delegate'), pose='shrug', emotion='neutral', dur=0.3),
                      dict(t=w(3, 'delete') + 1.0, pose='celebrate', emotion='excited', hop=True, dur=0.22)],
         1135, 470, r=30, mirror=True, seed=2)
    pen.text('h', 'Sort first', 60, 45, cap=30, cps=20)
    X0, X1, XM, Y0, Y1, YM = 470, 970, 720, 120, 480, 300
    pen.p('grid', line((XM, Y0), (XM, Y1)), speed=1500, width=2.8)
    pen.p('grid', line((X0, YM), (X1, YM)), speed=1500, width=2.8)
    pen.text('grid', 'urgent', (X0 + XM) / 2, 82, cap=22, center=True, cps=20)
    pen.text('grid', 'important', X0 - 16 - layout_rounded_text('important', 0, 0, 22)[0], 198, cap=22, cps=20)
    quads = {'do': (X0, Y0), 'schedule': (XM, Y0), 'delegate': (X0, YM), 'delete': (XM, YM)}
    tasks = [('deadline', 'do', w(3, 'do') - 0.9), ('exercise', 'schedule', w(3, 'schedule') - 0.75),
             ('meeting', 'delegate', w(3, 'delegate') - 0.6), ('scrolling', 'delete', w(3, 'delete') - 0.35)]
    sx, sy = 70, 330
    prev = None
    for i, (task, q, t_drop) in enumerate(tasks):
        gid = f'task{i}'
        card(pen, gid, sx, sy, task)
        qx, qy = quads[q]
        dest = (qx + 50, qy + 75)
        drag(pen, [gid], (sx - 8, sy - 8, 166, 66), (dest[0] - sx, dest[1] - sy), t_drop - 0.9,
             f'task card "{task}"', f'sort into {q} quadrant', move=0.55, enter=prev)
        prev = (dest[0] + 100, dest[1] + 15)
        col = RED if q in ('do', 'delete') else GRAY
        pen.text(f'q_{q}', q, qx + 12, qy + 14, cap=20, color=col, cps=22)
        if q == 'delete':
            pen.p('strike', line((dest[0] - 6, dest[1] + 4), (dest[0] + 156, dest[1] + 46)), mind=0.14, color=RED, width=3)
            pen.p('strike', line((dest[0] - 6, dest[1] + 46), (dest[0] + 156, dest[1] + 4)), mind=0.14, color=RED, width=3)


def scene4():
    pen = Pen(STROKES, 4, CUTS[4] + 0.2)
    JX = 640

    def jar(gid, cx, top, wd, ht, speed=1500):
        l, r = cx - wd / 2, cx + wd / 2
        pen.p(gid, circle(cx, top, wd / 2, 12, steps=30), speed=speed, width=2.6)
        pen.p(gid, [(l, top)] + [(l + 6, top + ht * 0.85)] + arc_pts(cx, top + ht * 0.85, wd / 2 - 6, ht * 0.15, 180, 0, 14)[1:] + [(r, top)], speed=speed)
    jar('jar', JX, 160, 200, 320)
    pen.at(w(4, 'rocks') - 0.3, 'rocks')
    rocks = [('rock1', 'deep work', 1000, 215, 62, 44), ('rock2', 'family', 1030, 380, 55, 40)]
    for gid, lab, rx, ry, a, b in rocks:
        pen.p(gid, bumpy(rx, ry, a, b, bumps=7, amp=0.08, steps=60), speed=1400, width=2.8)
        pen.text(gid, lab, rx, ry - 10, cap=19, center=True, cps=22)
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(0.5, 0.0)),
                      dict(t=w(4, 'sand'), pose='think', emotion='thinking', dur=0.35, look=(0.8, 0.2)),
                      dict(t=w(4, 'never'), pose='fists', emotion='frustrated', dur=0.25),
                      dict(t=w(4, 'rocks', 2), pose='point', emotion='determined', dur=0.25),
                      dict(t=w(4, 'flows'), pose='celebrate', emotion='excited', hop=True, dur=0.22),
                      dict(t=w(4, 'them') + 1.0, pose='proud', emotion='proud', dur=0.35)],
         1190, 500, r=30, mirror=True, seed=4)
    # the wrong way: small jar full of sand, rock won't fit
    pen.at(w(4, 'fill') - 0.1, 'sandjar')
    jar('sjar', 240, 240, 130, 220, speed=1700)
    for k in range(4):
        y = 436 - k * 40
        pen.p('sand', wave(185, y, 295, y, amp=3, n=4, steps=24), mind=0.07, lift=0.02, color=GRAY, width=2.0)
    pen.p('srock', bumpy(240, 196, 46, 30, bumps=7, amp=0.08, steps=50), mind=0.14, width=2.6)
    pen.p('srock', line((195, 160), (285, 232)), mind=0.1, color=RED, width=3)
    pen.p('srock', line((285, 160), (195, 232)), mind=0.1, color=RED, width=3)
    # the right way: rocks first
    t = drag(pen, ['rock1'], (1000 - 72, 215 - 54, 144, 108), (JX - 28 - 1000, 405 - 215), w(4, 'rocks', 2) - 0.45,
             'big rock "deep work"', 'big rocks go in first', move=0.65)
    drag(pen, ['rock2'], (1030 - 65, 380 - 50, 130, 100), (JX + 35 - 1030, 300 - 380), t + 0.05,
         'big rock "family"', 'second big rock in', move=0.6, enter=(JX - 20, 410))
    pen.at(w(4, 'small') - 0.1, 'pebbles')
    for (px, py, r) in [(575, 330, 14), (705, 395, 12), (700, 440, 13), (585, 265, 12), (690, 240, 11), (560, 455, 10)]:
        pen.p('pebbles', circle(px, py, r, steps=14), mind=0.08, lift=0.02, width=2.2)
    for k in range(2):
        y = 212 + k * 16
        pen.p('sand2', wave(560, y, 722, y, amp=2.5, n=5, steps=26), mind=0.07, lift=0.02, color=GRAY, width=1.9)
    pen.text('lbl', 'small stuff fits', JX, 512, cap=20, color=GRAY, center=True, cps=22)
    pen.text('h', 'Big rocks first', 60, 45, cap=30, cps=20)


def scene5():
    pen = Pen(STROKES, 5, CUTS[5] + 0.2)
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(0.5, 0.0)),
                      dict(t=w(5, 'time') + 0.1, pose='fists', emotion='determined', dur=0.25),
                      dict(t=w(5, 'block'), pose='point', emotion='determined', dur=0.25),
                      dict(t=w(5, 'silence'), pose='angry', emotion='angry', dur=0.25, look=(0.8, 0.1)),
                      dict(t=w(5, 'work'), pose='hold', emotion='thinking', dur=0.3, look=(0.3, 0.5)),
                      dict(t=w(5, 'rings') + 0.05, pose='celebrate', emotion='excited', hop=True, dur=0.2)],
         215, 495, r=34, seed=6)
    CX, CY, CW, CH = 420, 105, 250, 400
    pen.p('cal', rect(CX, CY, CW, CH), speed=2400, width=2.8)
    pen.p('cal', line((CX, CY + 45), (CX + CW, CY + 45)), speed=2400, width=2.4)
    pen.text('cal', 'today', CX + CW / 2, CY + 12, cap=21, center=True, cps=22)
    for k in range(4):
        y = CY + 110 + k * 75
        pen.p('cal', line((CX, y), (CX + 22, y)), mind=0.04, lift=0.02, color=GRAY, width=2.0)
    pen.at(w(5, 'block') - 1.4, 'block')
    bx, by = 850, 140
    pen.p('blk', rect(bx, by, 200, 120), speed=1700, color=RED, width=2.8)
    cap9 = 28
    tw9, _ = layout_rounded_text('00 min', 0, 0, cap9)
    x9 = bx + 100 - tw9 / 2
    pen.p('blk', circle(x9 + cap9 * 0.26, by + 28 + cap9 * 0.3, cap9 * 0.24, cap9 * 0.28, steps=18), mind=0.1, color=RED, width=2.4)
    pen.p('blk', [(x9 + cap9 * 0.5, by + 28 + cap9 * 0.3), (x9 + cap9 * 0.48, by + 28 + cap9 * 0.75), (x9 + cap9 * 0.3, by + 28 + cap9)], mind=0.08, color=RED, width=2.4)
    adv0, _ = layout_rounded_text('0', 0, 0, cap9)
    pen.text('blk', '0 min', x9 + adv0 + 0.06 * cap9, by + 28, cap=cap9, color=RED, cps=20)
    pen.text('blk', 'focus', bx + 100, by + 70, cap=21, color=RED, center=True, cps=20)
    drag(pen, ['blk'], (bx - 10, by - 10, 220, 140), (CX + 35 - bx, CY + 115 - by), w(5, 'block') - 0.35,
         '90-minute focus block', 'block the time on the calendar', move=0.7)
    pen.at(w(5, 'silence') - 0.1, 'phone')
    px, py = 830, 330
    pen.p('phone', rect(px, py, 62, 108), mind=0.18, width=2.6)
    pen.p('phone', line((px + 24, py + 96), (px + 38, py + 96)), mind=0.04, width=2.6)
    pen.p('phone', line((px - 18, py - 14), (px + 80, py + 122)), mind=0.12, color=RED, width=3)
    pen.p('phone', line((px + 80, py - 14), (px - 18, py + 122)), mind=0.12, color=RED, width=3)
    pen.at(w(5, 'work') - 0.1, 'timer')
    tx, ty = 1060, 395
    pen.p('timer', circle(tx, ty, 50, steps=36), mind=0.2, width=2.8)
    pen.p('timer', rect(tx - 10, ty - 66, 20, 12), mind=0.08, width=2.6)
    pen.p('timer', line((tx, ty), (tx + 26, ty - 26)), mind=0.07, width=3)
    pen.text('timer', '1 thing', tx, ty + 64, cap=20, center=True, cps=20)
    pen.text('h', 'Protect it', 60, 45, cap=30, cps=20)
    pen.at(w(5, 'rings') - 0.05, 'ding')
    SFX.append(('ding', pen.t, 0.4))
    for a in (-60, -35, -10):
        r0, r1 = 62, 80
        ang = math.radians(a)
        pen.p('ding', line((tx + r0 * math.cos(ang), ty - 20 + r0 * math.sin(ang)), (tx + r1 * math.cos(ang), ty - 20 + r1 * math.sin(ang))),
              mind=0.04, lift=0.02, color=RED, width=2.6)
    pen.text('ding', 'ding!', tx + 60, ty - 120, cap=22, color=RED, cps=22)


def scene6():
    pen = Pen(STROKES, 6, CUTS[6] + 0.2)
    hero(pen, 'you', [dict(t=0, pose='idle', emotion='neutral', look=(-0.4, -0.2)),
                      dict(t=w(6, 'doing'), pose='shrug', emotion='bored', dur=0.3),
                      dict(t=w(6, 'what'), pose='proud', emotion='proud', dur=0.3),
                      dict(t=w(6, 'first') + 1.8, pose='wave', emotion='happy', dur=0.35)],
         1170, 520, r=34, mirror=True, seed=8)
    pen.at(w(6, 'doing') - 0.4, 'more')
    x, tw = pen.text('more', 'doing more', 640, 105, cap=34, color=GRAY, center=True, cps=18)
    pen.p('more', line((x - 10, 128), (x + tw + 10, 120)), mind=0.18, color=RED, width=3.2)
    pen.at(w(6, 'what') - 0.3, 'matters')
    x, tw = pen.text('matters', 'what matters, first', 640, 190, cap=40, center=True, cps=18)
    pen.p('matters', wave(x, 248, x + tw, 248, amp=3, n=3), mind=0.25, color=RED, width=2.8)
    # recap chain
    y = 380
    gx = 300
    pen.p('r1', rect(gx - 40, y - 40, 80, 80), mind=0.14, width=2.4)
    pen.p('r1', line((gx, y - 40), (gx, y + 40)), mind=0.06, width=2.2)
    pen.p('r1', line((gx - 40, y), (gx + 40, y)), mind=0.06, width=2.2)
    pen.text('r1', 'sort', gx, y + 58, cap=22, center=True, cps=22)
    pen.p('a1', line((370, y), (540, y)), mind=0.1, color=RED, width=2.6)
    pen.p('a1', arrow_head((540, y), (370, y)), mind=0.05, color=RED, width=2.6)
    pen.p('r2', bumpy(640, y, 52, 36, bumps=7, amp=0.08, steps=50), mind=0.16, width=2.6)
    pen.text('r2', 'rocks first', 640, y + 58, cap=22, center=True, cps=22)
    pen.p('a2', line((740, y), (910, y)), mind=0.1, color=RED, width=2.6)
    pen.p('a2', arrow_head((910, y), (740, y)), mind=0.05, color=RED, width=2.6)
    pen.p('r3', circle(980, y, 40, steps=30), mind=0.16, width=2.6)
    pen.p('r3', line((980, y), (980, y - 26)), mind=0.05, width=2.8)
    pen.p('r3', line((980, y), (1000, y + 8)), mind=0.05, width=2.8)
    pen.text('r3', 'protect', 980, y + 58, cap=22, center=True, cps=22)
    SFX.append(('pop', pen.t + 0.05, 0.25))


for fn in (scene1, scene2, scene3, scene4, scene5, scene6):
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
    dyn = set(XFORM) | set(HIDE)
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
            if s['gid'] in HIDE and t >= HIDE[s['gid']]:
                continue
            if s['gid'] in dyn:
                draw_stroke(d, s, t, XFORM[s['gid']](t) if s['gid'] in XFORM else None)
            elif s['end'] > t:
                draw_stroke(d, s, t)
        for a_ in ACTORS:
            if a_['scene'] == sid and t >= a_['t_live']:
                draw_actor(d, a_, t)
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
            seq = [tt]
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

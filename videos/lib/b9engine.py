#!/usr/bin/env python3
"""Shared B9-look engine: single-pen whiteboard drawing + expressive stickman actors + camera.

A project script does:
    from b9engine import *
    setup(__file__, aspect='9:16')            # or '16:9'
    def scene1(): pen = Pen(STROKES, 1, CUTS[1] + 0.2); ...
    run([scene1, ...], cuts={1: 0.0, ...})
Project folder needs audio/chapter_timings.json (words, captions, duration).
"""
import sys, math, json, subprocess, argparse, os
from PIL import Image, ImageDraw

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../stickman-video-director/skills/directing-stickman-videos/scripts')
sys.path.insert(0, KIT)
from b9_sketch_kit import (CANVAS_BG, INK, RED, GRAY, SerialPen, sample_organic, layout_rounded_text, make_circle,
                           arc_pts, ease_pen, ease_in_out, clamp, lerp, draw_handles, draw_cursor, draw_b9_caption)

HERE = None
W, H, R, FPS = 1280, 720, 2, 30
OUT_W, OUT_H = 1920, 1080
WORDS, CAPS, DUR = [], [], 0.0
CUTS = {1: 0.0}
CAP = dict(x=640, y=640, cap_h=25)
CAM = []                       # camera keys: dict(t, x, y, zoom, dur)


def setup(project_file, aspect='16:9', timings='audio/chapter_timings.json'):
    """Point the engine at a project folder and pick the frame format."""
    global HERE, W, H, OUT_W, OUT_H, WORDS, CAPS, DUR
    HERE = os.path.dirname(os.path.abspath(project_file))
    if aspect == '9:16':
        W, H, OUT_W, OUT_H = 720, 1280, 1080, 1920
        CAP.update(x=360, y=900, cap_h=44)
    else:
        W, H, OUT_W, OUT_H = 1280, 720, 1920, 1080
        CAP.update(x=640, y=640, cap_h=25)
    T = json.load(open(os.path.join(HERE, timings)))
    WORDS[:], CAPS[:] = T['words'], T['captions']
    DUR = T['duration']
    # `from b9engine import *` copied the old values; refresh them in the calling script
    main = sys.modules.get('__main__')
    if main is not None:
        for k in ('W', 'H', 'OUT_W', 'OUT_H', 'DUR'):
            setattr(main, k, globals()[k])


def cam(t, x, y, zoom=1.0, dur=0.6):
    """Camera move that arrives at (x, y, zoom) at time t (eased over dur seconds)."""
    CAM.append(dict(t=t, x=x, y=y, zoom=zoom, dur=dur))


def cam_at(t):
    if not CAM:
        return W / 2, H / 2, 1.0
    ks = sorted(CAM, key=lambda k: k['t'])
    x, y, z = W / 2, H / 2, 1.0
    for k in ks:
        if t < k['t'] - k['dur']:
            break
        u = ease_in_out(clamp((t - (k['t'] - k['dur'])) / k['dur']))
        x, y, z = lerp(x, k['x'], u), lerp(y, k['y'], u), lerp(z, k['zoom'], u)
    return x, y, z
STROKES, XFORM, UI, SFX, LATE = [], {}, [], [], []
HIDE, ACTORS = {}, []          # gid -> time its draw-on strokes hand over to the live rig; live actors
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
from stickman_rig import Rig, Timeline, EMOTIONS, POSES


def w(shot, token, nth=0):
    """Start time of the nth word in a shot starting with token."""
    hits = [x for x in WORDS if x['shot'] == shot and x['word'].lower().strip(".,:?!'").startswith(token.lower())]
    return hits[nth]['s']


def plen(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


class Pen(SerialPen):
    rush = 1.0

    def at(self, t, label=''):
        """Anchor: start the next drawing at t.  If the pen is already late, draw faster until it catches up."""
        late = self.t - t
        if late > 0.45:
            LATE.append((self.scene, label, round(t, 2), round(self.t, 2)))
        self.rush = 1.0 + min(0.9, max(0.0, late) * 0.9)
        self.advance_to(t)

    def p(self, gid, pts, speed=1150, mind=0.06, lift=0.05, color=INK, width=3.0, wobble=0.6):
        self.add_path(gid, pts, max(mind, plen(pts) / speed) / self.rush, lift=lift / self.rush, color=color, width=width, wobble=wobble)

    def text(self, gid, s, x, y, cap=24, color=INK, cps=15, center=False, width=2.4):
        tw, _ = layout_rounded_text(s, 0, 0, cap)
        if center:
            x = x - tw / 2
        self.add_label(gid, s, x, y, cap_h=cap, dur=max(0.2, len(s.replace(' ', '')) / cps / self.rush), color=color, width=width)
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


def hero(pen, gid, keys, x, ground, r=36, mirror=False, speed=2300, seed=0, look=None, speech=(), ground_line=True):
    """Draw a character on stroke by stroke with the single pen, then hand over to the live acting rig."""
    gid = f'{gid}{pen.scene}'
    tl = Timeline(keys, x, seed=seed, mirror=mirror, speech=speech)
    rig = Rig(r=r, look=look)
    st = tl.state(pen.t)
    st.update(eyes='dot', brows=None, mouth='smile', extras=(), blink=0.0, talk=0.0)
    for tag, pts, col, w in rig.paths(st, st['x'], ground, ground_line=ground_line, tagged=True):
        if tag == 'extra':
            continue
        pen.p(gid, pts, speed=speed if len(pts) > 3 else 1400, mind=0.035, color=col, width=w, wobble=0.45, lift=0.022)
    HIDE[gid] = pen.t
    ACTORS.append(dict(scene=pen.scene, t_live=pen.t, tl=tl, rig=rig, ground=ground, ground_line=ground_line))
    return tl


def actor(scene, t_live, keys, x, ground, r=36, mirror=False, seed=0, look=None, speech=(), ground_line=False):
    """A live character with no draw-on (e.g. walks in from off-screen)."""
    tl = Timeline(keys, x, seed=seed, mirror=mirror, speech=speech)
    ACTORS.append(dict(scene=scene, t_live=t_live, tl=tl, rig=Rig(r=r, look=look), ground=ground, ground_line=ground_line))
    return tl


def speech_of(shot=None, speaker=None):
    """Word intervals for lip sync, filtered by shot and/or speaker."""
    return [(x['s'], x['e']) for x in WORDS if (shot is None or x['shot'] == shot) and (speaker is None or x.get('speaker') == speaker)]


def draw_actor(d, a, t):
    st = a['tl'].state(t)
    for i, (pts, col, w) in enumerate(a['rig'].paths(st, st['x'], a['ground'], ground_line=a.get('ground_line', True))):
        pts = sample_organic(pts, density=4.5, seed=i + 11, wobble=0.45) if len(pts) > 1 else pts
        draw_stroke(d, dict(pts=pts, start=0, end=0, color=col, width=w), t)



# ================= generic scene helpers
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


def wrap_caption(text, max_w=None):
    """Greedy word wrap so captions stay inside the frame (matters for 9:16)."""
    max_w = max_w or W * 0.88
    lines, cur = [], ''
    for word in text.split():
        trial = (cur + ' ' + word).strip()
        if cur and layout_rounded_text(trial, 0, 0, CAP['cap_h'])[0] > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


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
        cx, cy, z = cam_at(t)
        if abs(z - 1.0) > 1e-3 or abs(cx - W / 2) > 0.5 or abs(cy - H / 2) > 0.5:
            vw, vh = W / z, H / z
            x0 = clamp(cx - vw / 2, 0, W - vw)
            y0 = clamp(cy - vh / 2, 0, H - vh)
            out = im.resize((OUT_W, OUT_H), Image.LANCZOS, box=(x0 * R, y0 * R, (x0 + vw) * R, (y0 + vh) * R))
        else:
            out = im.resize((OUT_W, OUT_H), Image.LANCZOS)
        cap = caption_at(t)
        if cap:
            for j, ln in enumerate(wrap_caption(cap)):
                draw_b9_caption(ImageDraw.Draw(out), ln, center_x=CAP['x'], y=CAP['y'] + j * CAP['cap_h'] * 1.55,
                                cap_h=CAP['cap_h'], ss=OUT_W / W)
        sink(t, out)



def run(scenes, cuts):
    """Build all scenes, validate, write the stroke ledger, then render per command-line args."""
    CUTS.clear()
    CUTS.update(cuts)
    for fn in scenes:
        fn()
    for sid in CUTS:
        mine = [s['end'] for s in STROKES if s['scene'] == sid]
        nxt = CUTS.get(sid + 1, DUR)
        if mine and max(mine) > nxt - 0.4:
            LATE.append(('OVERRUN scene', sid, round(max(mine), 2), round(nxt, 2)))
    json.dump({'strokes': [{k: s[k] for k in ('id', 'scene', 'gid', 'start', 'end')} for s in STROKES]},
              open(os.path.join(HERE, 'strokes.json'), 'w'), indent=0)
    json.dump({'sfx': SFX, 'drags': [u['record'] for u in UI], 'cuts': CUTS, 'late': LATE, 'camera': CAM},
              open(os.path.join(HERE, 'events.json'), 'w'), indent=1)
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='t0', type=float, default=0.0)
    ap.add_argument('--to', dest='t1', type=float, default=DUR)
    ap.add_argument('--frames', default='')
    ap.add_argument('--out', default=os.path.join(HERE, 'out/video_silent.mp4'))
    a = ap.parse_args()
    print('late/overrun:', LATE)
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    if a.frames:
        for tt in [float(x) for x in a.frames.split(',')]:
            keep = {}
            frames([tt], lambda t, im: keep.__setitem__('im', im))
            p = os.path.join(HERE, f'out/frame_{tt:05.2f}.png')
            keep['im'].save(p)
            print(p)
        return
    n0, n1 = int(round(a.t0 * FPS)), int(round(a.t1 * FPS))
    proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OUT_W}x{OUT_H}',
                             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', a.out],
                            stdin=subprocess.PIPE)
    frames([i / FPS for i in range(n0, n1)], lambda t, im: proc.stdin.write(im.tobytes()))
    proc.stdin.close()
    proc.wait()
    print('wrote', a.out)

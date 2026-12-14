#!/usr/bin/env python3
"""Storyboard sheets drawn with the real ink engine (same sets, characters and props as the final video).

A project's storyboard/make_storyboard.py defines one draw function per panel and a PANELS list, then calls build():

    from storyboard import *
    def p1(d, im):                       # d = ImageDraw on the full 720x1280 set, im = the image
        actor(d, INK_MAIN, 'sit_phone', 250, 'happy', seat=True, r_prop='phone')
        arrow(d, [(560, 300), (590, 560), (560, 820)])          # red notation: motion / camera
    PANELS = [dict(t='0:00', shot='WIDE', sky=0.0, door=False, cam=(360, 640, 1.0), fn=p1, post=None,
                   act='What happens.', say=[('MAIN', 'Line.')], sfx='pop')]
    build(PANELS, HERE, 'SHORT 2: "TITLE"  storyboard', '~40 s')

`post(pd)` (optional) draws on the panel AFTER the camera crop (screen-space inserts: phone, timer, cards).
Panel keys: t (timestamp), shot (shot type + camera), sky (0 day .. 1 night), door (kitchen doorway),
cam (x, y, zoom), fn, post, act (action), say [(speaker, line)], sfx.
"""
import math, os, sys
_LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _LIB)
from PIL import Image, ImageDraw, ImageFont
import color_world as CW
from ink import (InkRig, INK, INK_MAIN, INK_FRIEND, ink_living_room, stroke, shape, rrect_pts, ell_pts, through, R)
from toon import ToonTimeline

W, H, GROUND, RR = 720, 1280, 890, 60
NOTE = (214, 48, 49)                        # storyboard red pencil
PAPER_Y = (255, 238, 150)
FONT = os.path.join(_LIB, '../assets/fonts/Fredoka.ttf')


def F(size, weight='Bold'):
    f = ImageFont.truetype(FONT, int(size))
    f.set_variation_by_name(weight)
    return f


def txt(d, s, x, y, size, col=INK, anchor='mm', weight='Bold', stroke_w=0, stroke_col=(255, 255, 255)):
    """Text in canvas coordinates (the canvas is drawn at R x)."""
    d.text((x * R, y * R), s, font=F(size * R, weight), fill=col, anchor=anchor,
           stroke_width=int(stroke_w * R), stroke_fill=stroke_col)


# ------------------------------------------------------------------ actors
def actor(d, look, pose, x, emotion='happy', mirror=False, seat=False, ground=GROUND, **kw):
    key = dict(t=0.0, pose=pose, emotion=emotion, x=x, **kw)
    tl = ToonTimeline([key], x, mirror=mirror)
    rig = InkRig(RR, look, seat_h=1.6 * RR if seat else None)
    rig.tl = tl
    s = tl.state(4.0, RR)
    rig.draw(d, s, s['x'], ground)
    return rig.joints(s, s['x'], ground)


# ------------------------------------------------------------------ drawn props / notation
def arrow(d, pts, col=NOTE, w=5.0):
    c = through(pts[0], pts[1], pts[2], n=24) if len(pts) == 3 else pts
    stroke(d, c, w, col, 900, amp=0.6)
    (x1, y1), (x2, y2) = c[-3], c[-1]
    a = math.atan2(y2 - y1, x2 - x1)
    for s_ in (-1, 1):
        b = a + math.pi + s_ * 0.5
        stroke(d, [(x2, y2), (x2 + 22 * math.cos(b), y2 + 22 * math.sin(b))], w, col, 901 + s_, amp=0)


def speed_lines(d, cx, cy, r0, r1, n=18, col=INK, w=3.0):
    for k in range(n):
        a = 2 * math.pi * k / n + 0.13 * (k % 3)
        rr0 = r0 + 18 * (k % 2)
        stroke(d, [(cx + rr0 * math.cos(a), cy + rr0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))], w, col, 910 + k)


def todo(d, x, y, w, h, items, ticks=(), title='TO-DO', size=17, seed=0):
    shape(d, rrect_pts(x, y, w, h, 6), PAPER_Y, 4, 920 + seed)
    shape(d, rrect_pts(x + w / 2 - 26, y - 10, 52, 18, 3), (255, 140, 140), 2.5, 921 + seed)
    txt(d, title, x + w / 2, y + 26, size + 3)
    for i, it in enumerate(items):
        yy = y + 58 + i * (size + 15)
        if yy > y + h - 20:
            break
        shape(d, rrect_pts(x + 14, yy - 9, 18, 18, 3), (255, 255, 255), 2.4, 930 + i + seed)
        txt(d, it, x + 42, yy, size, anchor='lm')
        if i in ticks:
            stroke(d, [(x + 15, yy - 2), (x + 23, yy + 8), (x + 38, yy - 16)], 5, (30, 160, 80), 940 + i, amp=0)


def clock_face(d, x, y, rad, spin=True):
    shape(d, ell_pts(x, y, rad, rad, 32), (255, 252, 240), 5, 950)
    stroke(d, [(x, y), (x, y - rad * 0.7)], 5, INK, 951)
    stroke(d, [(x, y), (x + rad * 0.5, y + rad * 0.2)], 5, INK, 952)
    if spin:
        for k in range(3):
            a0 = -1.2 + k * 2.1
            arc = [(x + (rad + 16) * math.cos(a0 + u * 1.3), y + (rad + 16) * math.sin(a0 + u * 1.3)) for u in (i / 10 for i in range(11))]
            arrow(d, arc, NOTE, 4)


def timer_face(d, x, y, rad, label, frac=1.0, col=(32, 191, 107)):
    shape(d, ell_pts(x, y, rad, rad, 40), (255, 255, 255), 5, 960)
    n = max(2, int(40 * frac))
    arc = [(x + rad * 0.82 * math.cos(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1)),
            y + rad * 0.82 * math.sin(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1))) for i in range(n)]
    stroke(d, arc, rad * 0.16, col, 961, amp=0, taper=1.0)
    txt(d, label, x, y + 2, rad * 0.5)


def mug(d, p):
    x, y = p[0], p[1] - 14
    shape(d, rrect_pts(x - 16, y - 18, 32, 36, 6), (120, 200, 230), 3.5, 970)
    shape(d, ell_pts(x + 20, y, 9, 10, 14), None, 3, 971)
    for k in (-6, 6):
        stroke(d, [(x + k, y - 26), (x + k + 4, y - 40), (x + k, y - 52)], 2.5, (150, 150, 150), 972 + k)


def note(d, p, label, ang=0.0):
    x, y = p
    pts = [(x - 34, y - 30), (x + 34, y - 30), (x + 34, y + 30), (x - 34, y + 30)]
    c, s = math.cos(ang), math.sin(ang)
    pts = [(x + (px - x) * c - (py - y) * s, y + (px - x) * s + (py - y) * c) for px, py in pts]
    shape(d, pts, PAPER_Y, 3.5, 980)
    txt(d, label, x, y, 15)


def card(d, text, y, col):
    w = 30 + len(text) * 19
    shape(d, rrect_pts(360 - w / 2, y - 34, w, 68, 16), col, 5, 990)
    txt(d, text, 360, y + 2, 34, (255, 255, 255), stroke_w=0)


def darken(im, a):
    ov = Image.new('RGBA', im.size, (20, 18, 40, int(255 * a)))
    im.paste(ov, (0, 0), ov)


SPEAKER_COL = {'MAIN': (190, 120, 0), 'ROOMMATE': (20, 110, 200), 'FRIEND': (20, 110, 200)}


def bg(sky, door=False):
    return ink_living_room(sky=sky, door=door).convert('RGBA')


def render_panel(P):
    im = bg(P['sky'], P.get('door', False))
    d = ImageDraw.Draw(im, 'RGBA')
    P['fn'](d, im)
    cx, cy, z = P['cam']
    vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw)
    y0 = min(max(cy - vh / 2, 0), H - vh)
    im = im.crop((int(x0 * R), int(y0 * R), int((x0 + vw) * R), int((y0 + vh) * R))).resize((W * R, H * R), Image.LANCZOS)
    if P.get('post'):
        P['post'](ImageDraw.Draw(im, 'RGBA'))
    return im.convert('RGB')


def wrap(d, s, font, width):
    words, lines, cur = s.split(), [], ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    return lines + ([cur] if cur else [])


def sheet(panels, start, page, pages, title='STORYBOARD', length=''):
    PW, PH, NH, G, TOP = 400, 711, 330, 30, 130
    cols = 3
    rows = (len(panels) + cols - 1) // cols
    SW, SH = cols * PW + (cols + 1) * G, TOP + rows * (PH + NH + G) + G
    im = Image.new('RGB', (SW, SH), (250, 247, 240))
    d = ImageDraw.Draw(im)
    d.text((G, 22), title, font=F(44), fill=INK)
    d.text((G, 80), f'page {page}/{pages}   {length}   red marks = camera / motion notes (not in the final picture)', font=F(24, 'Regular'), fill=(110, 110, 110))
    for i, P in enumerate(panels):
        c, r_ = i % cols, i // cols
        x, y = G + c * (PW + G), TOP + r_ * (PH + NH + G)
        pim = render_panel(P).resize((PW, PH), Image.LANCZOS)
        im.paste(pim, (x, y))
        d.rectangle([x - 2, y - 2, x + PW + 1, y + PH + 1], outline=INK, width=4)
        d.rounded_rectangle([x + 10, y + 10, x + 70, y + 56], 10, fill=INK)
        d.text((x + 40, y + 33), str(start + i), font=F(30), fill=(255, 255, 255), anchor='mm')
        ty = y + PH + 14
        d.text((x, ty), f"{P['t']}  {P['shot']}", font=F(22), fill=NOTE)
        ty += 34
        for ln in wrap(d, P['act'], F(20, 'Regular'), PW):
            d.text((x, ty), ln, font=F(20, 'Regular'), fill=INK)
            ty += 26
        ty += 6
        for who, line in P['say']:
            col = SPEAKER_COL.get(who, (190, 120, 0))
            for k, ln in enumerate(wrap(d, f'{who}: "{line}"', F(20, 'SemiBold'), PW)):
                d.text((x, ty), ln, font=F(20, 'SemiBold'), fill=col)
                ty += 26
        ty += 4
        d.text((x, ty), f"SFX: {P['sfx']}", font=F(18, 'Regular'), fill=(120, 120, 120))
    return im


def build(panels, out_dir, title, length='', per_page=6):
    """Render all panels into storyboard_p1.png, storyboard_p2.png, ... in out_dir."""
    pages = (len(panels) + per_page - 1) // per_page
    outs = []
    for pg in range(pages):
        out = os.path.join(out_dir, f'storyboard_p{pg + 1}.png')
        sheet(panels[pg * per_page:(pg + 1) * per_page], pg * per_page + 1, pg + 1, pages, title, length).save(out)
        print(out)
        outs.append(out)
    return outs

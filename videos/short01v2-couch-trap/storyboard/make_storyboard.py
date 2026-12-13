#!/usr/bin/env python3
"""Storyboard sheets for Short 1 v2, drawn with the real ink engine (sets, characters, props).

    python3 videos/short01-two-minute-rule/storyboard/make_storyboard.py
-> storyboard/storyboard_p1.png, storyboard_p2.png (6 panels each), with shot notes under every panel.
Red marks are storyboard notation (motion arrows, camera moves), not part of the final picture.
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../../lib'))
from PIL import Image, ImageDraw, ImageFont
import color_world as CW
from ink import (InkRig, INK, INK_MAIN, INK_FRIEND, ink_living_room, stroke, shape, rrect_pts, ell_pts, through, R)
from toon import ToonTimeline

W, H, GROUND, RR = 720, 1280, 890, 60
MX = 250
NOTE = (214, 48, 49)                        # storyboard red pencil
PAPER_Y = (255, 238, 150)
FONT = os.path.join(HERE, '../../assets/fonts/Fredoka.ttf')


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


# ------------------------------------------------------------------ panels
def bg(sky, door=False):
    return ink_living_room(sky=sky, door=door).convert('RGBA')


TASKS = ['LAUNDRY', 'EMAILS', 'STUDY', 'GYM', 'DISHES']


def p1(d, im):
    todo(d, 360, 250, 170, 610, TASKS + ['TAXES', 'CALL MOM', 'CLEAN', 'BILLS', 'PLANTS', '...'], size=16)
    shape(d, ell_pts(445, 868, 90, 18, 24), PAPER_Y, 4, 9)
    arrow(d, [(560, 300), (590, 560), (560, 820)])
    actor(d, INK_MAIN, 'sit_phone', MX, 'happy', seat=True, r_prop='phone')


def p2(d, im):
    actor(d, INK_MAIN, 'sit_wave', MX, 'happy', seat=True, r_prop='phone')
    arrow(d, [(330, 600), (380, 560), (420, 610)])


def p2_post(pd):
    shape(pd, rrect_pts(470, 120, 210, 380, 26), (40, 44, 60), 5, 1)
    shape(pd, rrect_pts(486, 150, 178, 310, 10), (130, 205, 255), 0, 2)
    pd.polygon([(550 * R, 250 * R), (550 * R, 320 * R), (610 * R, 285 * R)], fill=(255, 255, 255))
    txt(pd, '1 more', 575, 380, 26, (255, 255, 255))
    txt(pd, 'video?', 575, 414, 26, (255, 255, 255))


def p3(d, im):
    actor(d, INK_MAIN, 'sit_slump', MX, 'bored', seat=True, r_prop='phone')
    clock_face(d, 560, 330, 62)
    arrow(d, [(110, 300), (200, 250), (270, 330)])
    txt(d, 'sun sets fast', 200, 545, 30, NOTE, stroke_w=3)
    card(d, '3 HOURS LATER...', 160, (108, 92, 231))


def p4(d, im):
    speed_lines(d, MX, 640, 170, 330)
    actor(d, INK_MAIN, 'shock', MX, 'surprised', hop=True, r_prop='phone')


def p5(d, im):
    darken(im, 0.35)
    mon = [(300, 890), (620, 890), (660, 420), (560, 150), (330, 120), (250, 230)]
    shape(d, mon, PAPER_Y, 6, 11)
    for i, it in enumerate(['LAUNDRY', 'EMAILS', 'STUDY', 'GYM', 'DISHES', 'TAXES']):
        txt(d, it, 470 + (i % 2) * 20, 400 + i * 70, 24, (120, 100, 40))
    for ex in (390, 500):                                  # angry eyes
        shape(d, ell_pts(ex, 260, 34, 26, 20), (255, 255, 255), 5, 12 + ex)
        shape(d, ell_pts(ex + 6, 266, 12, 12, 12), INK, 0, 13 + ex)
    stroke(d, [(350, 218), (420, 240)], 8, INK, 14)
    stroke(d, [(470, 240), (540, 218)], 8, INK, 15)
    arrow(d, [(640, 600), (690, 360), (600, 160)])
    actor(d, INK_MAIN, 'sad', 200, 'scared')


def p6(d, im):
    J = actor(d, INK_MAIN, 'idle', MX, 'sad')
    Jf = actor(d, INK_FRIEND, 'relaxed', 636, 'happy', mirror=True, ground=GROUND + 8)
    mug(d, Jf['l_hand'])
    arrow(d, [(600, 470), (540, 420), (470, 470)])
    txt(d, 'walks in', 520, 380, 30, NOTE, stroke_w=3)


def p7(d, im):
    todo(d, 360, 250, 170, 210, ['LAUNDRY', 'EMAILS', 'GYM', 'DISHES'], size=15)
    arrow(d, [(560, 200), (520, 300), (545, 420)])
    txt(d, 'list shrinks', 580, 170, 30, NOTE, stroke_w=3)
    actor(d, INK_MAIN, 'shrug', 220, 'confused')
    Jf = actor(d, INK_FRIEND, 'reach', 470, 'happy', mirror=True, ground=GROUND + 8)
    note(d, (Jf['r_hand'][0] - 30, Jf['r_hand'][1] - 10), 'STUDY', -0.15)


def p8(d, im):
    actor(d, INK_MAIN, 'sit_read', MX, 'bored', seat=True, l_prop='book', r_prop='book')


def p8_post(pd):
    timer_face(pd, 540, 250, 120, '2:00')
    txt(pd, 'press START', 540, 410, 34, NOTE, stroke_w=3)


def p9(d, im):
    actor(d, INK_MAIN, 'sit_read', MX, 'determined', seat=True, l_prop='book', r_prop='book')
    for k, (x, y, a) in enumerate(((150, 600, -0.4), (380, 560, 0.5), (420, 650, 0.9), (120, 700, -0.8))):
        note(d, (x, y), '', a)
    speed_lines(d, MX, 760, 150, 230, n=12, w=3)


def p9_post(pd):
    timer_face(pd, 590, 150, 80, '0:00', frac=0.0, col=(220, 60, 60))
    txt(pd, 'DING! (ignored)', 560, 268, 32, NOTE, stroke_w=3)


def p10(d, im):
    actor(d, INK_MAIN, 'shock', 220, 'surprised', l_prop='book')
    actor(d, INK_FRIEND, 'point', 470, 'happy', mirror=True, ground=GROUND + 8)
    timer_face(d, 345, 330, 80, '25:00', frac=1.0)


def p11(d, im):
    J = actor(d, INK_MAIN, 'point_up', 270, 'excited')
    Jf = actor(d, INK_FRIEND, 'point_up', 440, 'excited', mirror=True, ground=GROUND + 8, r_hand='open')
    m = ((J['r_hand'][0] + Jf['r_hand'][0]) / 2, min(J['r_hand'][1], Jf['r_hand'][1]) - 10)
    speed_lines(d, m[0], m[1], 30, 70, n=10, w=4)
    txt(d, 'CLAP!', m[0], m[1] - 95, 30, NOTE)
    todo(d, 40, 200, 170, 230, TASKS, ticks=(2,), size=15)


def p12(d, im):
    J = actor(d, INK_MAIN, 'reach', 300, 'determined', l_hand='hold')
    shape(d, rrect_pts(150, 740, 70, 22, 6), (40, 44, 60), 3.5, 31)   # phone face down on the sofa
    for k in range(3):
        stroke(d, [(132 - k * 10, 735 - k * 8), (122 - k * 10, 725 - k * 8)], 3, INK, 32 + k)
    note(d, (J['l_hand'][0] - 10, J['l_hand'][1] - 20), 'LAUNDRY', 0.12)
    card(d, 'START FOR 2 MINUTES.', 200, (32, 191, 107))
    arrow(d, [(120, 640), (60, 520), (150, 430)])
    txt(d, 'loops to shot 1', 190, 395, 30, NOTE, stroke_w=3)


PANELS = [
    dict(t='0:00', shot='WIDE, slow push-in', sky=0.0, cam=(360, 640, 1.0), fn=p1,
         act='On the sofa with his phone. The to-do list unrolls all the way to the floor.',
         say=[('MAIN', 'Five things to do today. Easy.')], sfx='paper "frrrp", music starts'),
    dict(t='0:03', shot='MEDIUM + phone insert', sky=0.05, cam=(300, 700, 1.55), fn=p2, post=p2_post,
         act='Waves the list off. The phone asks "1 more video?"',
         say=[('MAIN', "I'll start in a minute.")], sfx='phone tap'),
    dict(t='0:05', shot='WIDE time-lapse', sky=0.6, cam=(360, 640, 1.0), fn=p3,
         act='Sun sets in the window, clock spins, he sinks into the sofa.',
         say=[], sfx='ticking speeds up, whoosh'),
    dict(t='0:08', shot='PUNCH-IN close-up', sky=1.0, cam=(MX, 620, 1.9), fn=p4,
         act='He jumps up. Speed lines.',
         say=[('MAIN', "Wait... it's NIGHT?!")], sfx='record scratch, music cuts'),
    dict(t='0:10', shot='LOW ANGLE, dark', sky=1.0, cam=(380, 560, 1.12), fn=p5,
         act='The list grows into a monster looming over him.',
         say=[('MAIN', "I can't do all of this.")], sfx='low rumble'),
    dict(t='0:13', shot='WIDE, kitchen door', sky=1.0, door=True, cam=(420, 640, 1.0), fn=p6,
         act='Roommate walks in from the kitchen with a mug.',
         say=[('ROOMMATE', "Then don't. Just do two minutes.")], sfx='footsteps, music back (lighter)'),
    dict(t='0:16', shot='TWO-SHOT', sky=1.0, door=True, cam=(360, 600, 1.15), fn=p7,
         act='He tears ONE note off the monster. The monster shrinks back to a small list.',
         say=[('MAIN', "Two minutes? That's nothing."), ('ROOMMATE', 'Exactly. Pick one. Set a timer. Start.')],
         sfx='paper rip, shrink "fwoop"'),
    dict(t='0:21', shot='TIMER insert -> MEDIUM', sky=1.0, cam=(270, 700, 1.5), fn=p8, post=p8_post,
         act='Timer set to 2:00. He opens the book, unimpressed.',
         say=[], sfx='timer beep'),
    dict(t='0:23', shot='CLOSE montage', sky=1.0, cam=(260, 700, 1.45), fn=p9, post=p9_post,
         act='Pages fly. Timer hits 0:00 and he does not notice.',
         say=[], sfx='music builds, page flips'),
    dict(t='0:28', shot='TWO-SHOT', sky=1.0, door=True, cam=(360, 600, 1.15), fn=p10,
         act='Roommate leans in. The timer reads 25:00.',
         say=[('ROOMMATE', 'Your two minutes ended twenty minutes ago.'), ('MAIN', 'Wait... I did twenty-five minutes?!')],
         sfx='ding'),
    dict(t='0:32', shot='MEDIUM', sky=1.0, door=True, cam=(330, 560, 1.15), fn=p11,
         act='High-five! STUDY gets ticked on the list.',
         say=[('ROOMMATE', 'Starting is the hard part. The rest is momentum.')], sfx='clap, tick, music swell'),
    dict(t='0:36', shot='WIDE (same as shot 1)', sky=1.0, cam=(360, 640, 1.0), fn=p12,
         act='Phone buzzes. He flips it face down and grabs the next note.',
         say=[('MAIN', 'Okay. Next one.')], sfx='buzz, silence, end card'),
]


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


def sheet(panels, start, page, pages):
    PW, PH, NH, G, TOP = 400, 711, 330, 30, 130
    cols = 3
    rows = (len(panels) + cols - 1) // cols
    SW, SH = cols * PW + (cols + 1) * G, TOP + rows * (PH + NH + G) + G
    im = Image.new('RGB', (SW, SH), (250, 247, 240))
    d = ImageDraw.Draw(im)
    d.text((G, 22), 'SHORT 1 v2: "THE COUCH TRAP"  storyboard', font=F(44), fill=INK)
    d.text((G, 80), f'page {page}/{pages}   ~39 s   red marks = camera / motion notes (not in the final picture)', font=F(24, 'Regular'), fill=(110, 110, 110))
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
            col = (20, 110, 200) if who == 'ROOMMATE' else (190, 120, 0)
            for k, ln in enumerate(wrap(d, f'{who}: "{line}"', F(20, 'SemiBold'), PW)):
                d.text((x, ty), ln, font=F(20, 'SemiBold'), fill=col)
                ty += 26
        ty += 4
        d.text((x, ty), f"SFX: {P['sfx']}", font=F(18, 'Regular'), fill=(120, 120, 120))
    return im


if __name__ == '__main__':
    for pg in (0, 1):
        out = os.path.join(HERE, f'storyboard_p{pg + 1}.png')
        sheet(PANELS[pg * 6:(pg + 1) * 6], pg * 6 + 1, pg + 1, 2).save(out)
        print(out)

#!/usr/bin/env python3
"""Storyboard sheets for Short 1 v2, drawn with the real ink engine (helpers: videos/lib/storyboard.py).

    python3 videos/short01v2-couch-trap/storyboard/make_storyboard.py
-> storyboard/storyboard_p1.png, storyboard_p2.png (6 panels each), with shot notes under every panel.
Red marks are storyboard notation (motion arrows, camera moves), not part of the final picture.
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../../lib'))
from storyboard import *

MX = 250


# ------------------------------------------------------------------ panels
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


if __name__ == '__main__':
    build(PANELS, HERE, 'SHORT 1 v2: "THE COUCH TRAP"  storyboard', '~39 s')

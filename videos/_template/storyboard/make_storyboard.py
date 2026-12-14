#!/usr/bin/env python3
"""Storyboard sheets for this Short, drawn with the real ink engine (helpers: videos/lib/storyboard.py).

    python3 videos/<project>/storyboard/make_storyboard.py   ->  storyboard_p1.png (6 panels per page)
One panel per shot. Red marks = storyboard notation (motion arrows, camera), not part of the final picture.
Show these sheets to the user and get approval BEFORE animating.
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../../lib'))
from storyboard import *

MX = 250


def p1(d, im):
    actor(d, INK_MAIN, 'sit_phone', MX, 'happy', seat=True, r_prop='phone')
    card(d, '1 QUICK SCROLL', 190, (226, 64, 64))


def p2(d, im):
    actor(d, INK_MAIN, 'shock', MX, 'surprised')
    speed_lines(d, MX, 560, 200, 420)


def p2_post(pd):
    card(pd, '2 HOURS LATER...', 190, (108, 92, 231))


def p3(d, im):
    actor(d, INK_MAIN, 'think', MX, 'thinking')
    actor(d, INK_FRIEND, 'point', 470, 'happy', mirror=True, ground=GROUND + 8)
    arrow(d, [(690, 700), (600, 660), (520, 700)])               # he walks in from the kitchen door


PANELS = [
    dict(t='0:00', shot='WIDE, slow push-in', sky=0.0, door=True, cam=(360, 640, 1.0), fn=p1,
         act='On the sofa, scrolling. Totally relaxed.', say=[('MAIN', 'Just one quick scroll.')], sfx='pop, phone tap, music'),
    dict(t='0:04', shot='PUNCH-IN after wipe', sky=1.0, door=True, cam=(260, 620, 1.7), fn=p2, post=p2_post,
         act='Clock races, it is night. He jumps up. Speed lines.',
         say=[('MAIN', 'Wait... where did my evening go?!')], sfx='ticking, whoosh, record scratch, music cuts'),
    dict(t='0:07', shot='WIDE, kitchen door', sky=1.0, door=True, cam=(400, 630, 1.0), fn=p3,
         act='Roommate walks in with the fix. He commits. End card.',
         say=[('ROOMMATE', 'Phone in the drawer. Two minutes. Go.'), ('MAIN', 'Okay. Starting now.')],
         sfx='footsteps, ding, new music'),
]

if __name__ == '__main__':
    build(PANELS, HERE, 'TEMPLATE: "WHERE DID MY EVENING GO?"  storyboard', '~17 s')

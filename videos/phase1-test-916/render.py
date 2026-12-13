#!/usr/bin/env python3
"""Phase 1 test Short (9:16): walk-in, IK reach + phone prop, time skip, shock hop + camera punch-in,
second character walks in, two-voice dialogue with lip sync.  Exercises the shared b9engine."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
from b9engine import *
from stickman_rig import BLUE

setup(__file__, aspect='9:16')

GROUND, R_ = 830, 55
MAIN_LOOK = dict(hair='tuft', acc=('scarf',), accent=RED)                 # the channel's signature character
FRIEND_LOOK = dict(hair='spiky', acc=('glasses', 'tie'), accent=BLUE)


def clock(pen, gid, cx, cy, r):
    pen.p(gid, circle(cx, cy, r, steps=30), speed=1500, width=2.6)
    pen.p(gid, [(cx, cy), (cx, cy - r * 0.62)], speed=900, width=2.6)
    pen.p(gid, [(cx, cy), (cx + r * 0.45, cy + r * 0.12)], speed=900, width=2.6)


def scene1():
    pen = Pen(STROKES, 1, 0.15)
    # ground + desk + phone, then the title while the main character walks in
    pen.p('ground', [(28, GROUND), (692, GROUND)], speed=2600, width=2.6)
    pen.p('desk', [(20, 700), (218, 700)], speed=1800, width=3.2)
    pen.p('desk', [(38, 700), (38, GROUND)], speed=1800)
    pen.p('desk', [(200, 700), (200, GROUND)], speed=1800)
    pen.p('phone', rect(160, 686, 46, 13), speed=900, width=2.6)
    pen.at(w(1, 'okay') + 0.1, 'title')
    pen.text('title', 'ONE QUICK LOOK?', 360, 104, cap=42, center=True, cps=17)
    HIDE['phone'] = 3.55                                                     # desk phone -> phone in hand

    main = [
        dict(t=0.0, pose='idle', emotion='neutral', x=860),
        dict(t=1.55, x=282, walk_dur=1.45, emotion='happy'),
        dict(t=3.3, pose='reach', r_ik=1, r_target=(184, 690), dur=0.45, emotion='excited'),
        dict(t=3.65, r_prop='phone', dur=0.2),
        dict(t=4.25, pose='idle', r_ik=0, r_sh=42, r_el=118, look=(0.55, 0.35), emotion='happy', dur=0.45),
        dict(t=5.9, emotion='bored', slump=0.6, dur=0.6),
        dict(t=6.75, pose='shock', hop=True, emotion='surprised', dur=0.22),
        dict(t=7.45, pose='panic', emotion='scared', dur=0.3),
        dict(t=9.0, pose='idle', r_prop=None, face='right', emotion='confused', dur=0.4),
        dict(t=11.3, pose='think', emotion='thinking', dur=0.45),
        dict(t=14.4, pose='shrug', emotion='surprised', dur=0.3),
        dict(t=15.35, pose='celebrate', emotion='excited', hop=True, dur=0.3),
    ]
    actor(1, 0.0, main, 860, GROUND, r=R_, mirror=True, seed=1, look=MAIN_LOOK, speech=speech_of(speaker='main'))

    # time skip, written by the pen while he scrolls
    pen.at(4.7, 'later')
    clock(pen, 'clock', 228, 206, 22)
    pen.text('later', '1 HOUR LATER', 266, 192, cap=28, color=GRAY, cps=16)
    SFX.append(('ding', 6.4, 0.25))

    # shock: punch the camera in on his face, then release when the friend arrives
    cam(6.95, 282, 680, zoom=1.5, dur=0.28)
    cam(8.55, 282, 680, zoom=1.5, dur=0.01)
    cam(9.25, 360, 640, zoom=1.0, dur=0.6)
    SFX.append(('pop', 6.75, 0.5))

    friend = [
        dict(t=8.6, pose='idle', emotion='happy', x=900),
        dict(t=9.75, x=545, walk_dur=1.15),
        dict(t=10.1, pose='point', emotion='happy', dur=0.35),
        dict(t=11.6, pose='idle', emotion='proud', tilt=-6, dur=0.4),
        dict(t=15.5, pose='celebrate', emotion='happy', dur=0.35),
    ]
    actor(1, 8.6, friend, 900, GROUND, r=R_, mirror=True, seed=4, look=FRIEND_LOOK, speech=speech_of(speaker='friend'))
    SFX.append(('whoosh', 8.9, 0.25))

    # the idea, in red
    pen.at(w(3, 'rule') + 0.1, 'rule')
    x0, tw = pen.text('rule', '2 MINUTE RULE', 360, 256, cap=38, color=RED, center=True, cps=18)
    pen.p('rule', wave(x0 - 6, 310, x0 + tw + 6, 310, amp=4, n=5), speed=1300, color=RED, width=3.0)
    SFX.append(('ding', 15.35, 0.3))


run([scene1], cuts={1: 0.0})

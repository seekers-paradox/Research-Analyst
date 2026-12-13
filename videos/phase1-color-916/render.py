#!/usr/bin/env python3
"""Colour cartoon version of the Phase 1 test Short (9:16)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
import b9engine as E
from color_world import *

E.setup(__file__, aspect='9:16')
GROUND, R_ = 1010, 62
E.CAP['y'] = 1098            # feet on the floor, in front of the desk


def sky_at(t):                   # day -> night during the time skip
    return clamp((t - 4.6) / 1.8)


set_background(lambda t: (round(sky_at(t) * 24), lambda: bedroom(sky=round(sky_at(t) * 24) / 24)))

phone_on_desk(3.55, 150, 860 - 182)
main = [
    dict(t=0.0, pose='idle', emotion='neutral', x=860),
    dict(t=1.55, x=290, walk_dur=1.45, emotion='happy'),
    dict(t=3.3, pose='reach', r_ik=1, r_target=(172, 676), dur=0.45, emotion='excited'),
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
character(0.0, main, 860, GROUND, R_, MAIN, speech=E.speech_of(speaker='main'), mirror=True, seed=1)
friend = [
    dict(t=8.6, pose='idle', emotion='happy', x=920),
    dict(t=9.75, x=545, walk_dur=1.15),
    dict(t=10.1, pose='point', emotion='happy', dur=0.35),
    dict(t=11.6, pose='idle', emotion='proud', tilt=-6, dur=0.4),
    dict(t=15.5, pose='celebrate', emotion='happy', dur=0.35),
]
character(8.6, friend, 920, GROUND + 6, R_, FRIEND, speech=E.speech_of(speaker='friend'), mirror=True, seed=4)

title_card(E.w(1, 'okay'), 4.5, 'ONE QUICK LOOK?', 150, hexc('ff6b6b'))
title_card(4.8, 8.4, '1 HOUR LATER...', 150, hexc('6c5ce7'))
title_card(E.w(3, 'rule') + 0.1, 99, '2 MINUTE RULE', 150, hexc('20bf6b'))
E.cam(6.95, 290, 760, zoom=1.45, dur=0.28)
E.cam(8.55, 290, 760, zoom=1.45, dur=0.01)
E.cam(9.25, 360, 640, zoom=1.0, dur=0.6)
SFX += [('pop', 0.9, 0.3), ('whoosh', 4.8, 0.3), ('pop', 6.75, 0.5), ('whoosh', 8.9, 0.25), ('ding', 10.6, 0.3), ('ding', 15.35, 0.3)]
render()

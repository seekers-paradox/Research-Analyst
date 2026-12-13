#!/usr/bin/env python3
"""Short #1: Why you can't start anything (the 2-minute fix).  Colour cartoon look, 9:16."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
import b9engine as E
from color_world import *
from ink import *                                   # bold ink stickman look (default)

E.setup(__file__, aspect='9:16')
E.CAP.update(y=940, cap_h=58)                      # inside the Shorts safe zone
w = E.w
GROUND, R_ = 890, 60
MX = 250                                           # main character's sofa spot


def sky_at(t):
    return clamp((t - 3.7) / 2.6)


set_background(lambda t: (round(sky_at(t) * 30), lambda: ink_living_room(sky=round(sky_at(t) * 30) / 30)))

# ---------------------------------------------------------------- acting
t_wait = w(2, 'wait')
t_two = w(3, 'two', 0)                             # friend's "two minutes"
t_pick = w(3, 'pick')
t_start = w(3, 'starting')
t_wait2 = w(4, 'wait')
t_25 = w(4, 'twenty')
t_trick = w(4, 'that')
t_just = w(4, 'just', 1)
END = t_just + 0.9
BOOK = (352, 744)

main = [
    dict(t=0.0, pose='sit_phone', emotion='happy', r_prop='phone', x=MX),
    dict(t=w(1, 'five'), pose='sit_phone', emotion='excited', dur=0.25),
    dict(t=w(1, 'start'), pose='sit', r_sh=60, r_el=100, emotion='happy', dur=0.3),
    dict(t=3.9, pose='sit_phone', emotion='happy', dur=0.4),
    dict(t=5.2, pose='sit_slump', r_sh=40, r_el=122, emotion='bored', dur=0.8),
    dict(t=t_wait - 0.05, pose='shock', hop=True, emotion='surprised', dur=0.25),
    dict(t=w(2, 'night') - 0.1, pose='panic', emotion='scared', dur=0.3),
    dict(t=9.2, pose='idle', r_prop=None, face='right', emotion='confused', dur=0.4),
    dict(t=w(3, 'two', 1) - 0.05, pose='shrug', emotion='surprised', dur=0.3),
    dict(t=t_pick + 0.4, pose='think', emotion='thinking', dur=0.4),
    dict(t=t_start + 0.3, pose='idle', emotion='determined', tilt=-6, dur=0.35),
    dict(t=21.95, pose='sit', emotion='determined', dur=0.45),
    dict(t=22.45, pose='sit', r_ik=1, r_target=BOOK, dur=0.3),
    dict(t=22.75, r_prop='book', dur=0.15),
    dict(t=23.15, pose='sit_read', r_ik=0, emotion='thinking', dur=0.35),
    dict(t=24.0, pose='sit_read', emotion='determined', dur=0.3),
    dict(t=t_wait2 - 0.05, pose='shock', emotion='surprised', hop=True, dur=0.22),
    dict(t=t_25 - 0.05, pose='celebrate', emotion='excited', dur=0.3),
    dict(t=t_trick + 0.2, pose='proud', emotion='proud', dur=0.35),
    dict(t=END + 0.2, pose='wave', emotion='happy', dur=0.35),
]
ink_character(0.0, main, MX, GROUND, R_, INK_MAIN, speech=E.speech_of(speaker='main'), seed=1)
obj('book', 0, 22.75, BOOK[0] - 30, BOOK[1] - 10)

friend = [
    dict(t=8.4, pose='idle', emotion='happy', x=860),
    dict(t=9.35, x=535, walk_dur=0.95),
    dict(t=w(3, 'motivation'), pose='point', emotion='happy', dur=0.3),
    dict(t=11.3, pose='idle', emotion='proud', tilt=-6, dur=0.4),
    dict(t=w(3, 'one'), pose='point', r_sh=150, r_el=10, emotion='happy', dur=0.3),
    dict(t=w(3, 'minutes', 2), pose='idle', emotion='happy', dur=0.35),
    dict(t=t_start, pose='fists', emotion='determined', dur=0.3),
    dict(t=21.9, pose='idle', emotion='happy', dur=0.4),
    dict(t=t_wait2 + 0.4, pose='idle', emotion='surprised', dur=0.3),
    dict(t=t_trick, pose='proud', emotion='proud', dur=0.35),
    dict(t=t_just, pose='point', r_sh=60, emotion='happy', dur=0.3),
    dict(t=END + 0.35, pose='wave', emotion='happy', dur=0.35),
]
ink_character(8.4, friend, 860, GROUND + 8, R_, INK_FRIEND, speech=E.speech_of(speaker='friend'), mirror=True, seed=4)

# ---------------------------------------------------------------- overlays
TASKS = ['LAUNDRY', 'EMAILS', 'STUDY', 'GYM', 'DISHES']
title_card(0.15, 3.6, '5 TASKS. 0 DONE.', 190, hexc('ff5d5d'))
checklist(0.6, 3.5, 392, 300, TASKS, {})
title_card(3.85, 6.85, '3 HOURS LATER...', 190, hexc('6c5ce7'))
title_card(t_two - 0.05, 22.3, '2 MINUTE RULE', 190, hexc('20bf6b'))
timer(22.7, 27.0, 470, 330, 0, 25 * 60, run=(23.1, 25.9), full=120)
checklist(26.4, END, 392, 270, TASKS, {2: 27.0})
end_card(END, E.DUR + 0.5, 'START FOR 2 MINUTES.')

# ---------------------------------------------------------------- camera
E.cam(3.5, 300, 700, zoom=1.12, dur=3.3)            # slow push-in on the hook
E.cam(6.6, 360, 640, zoom=1.0, dur=0.6)
E.cam(t_wait + 0.08, MX, 660, zoom=1.5, dur=0.22)   # punch-in on the shock
E.cam(8.5, MX, 660, zoom=1.5, dur=0.01)
E.cam(9.1, 360, 640, zoom=1.0, dur=0.55)
E.cam(25.6, 330, 700, zoom=1.15, dur=1.2)
E.cam(END, 360, 640, zoom=1.0, dur=0.4)

# ---------------------------------------------------------------- sound
SFX += [('pop', 0.15, 0.35), ('whoosh', 3.85, 0.3), ('pop', t_wait, 0.5), ('whoosh', 8.6, 0.25),
        ('ding', t_two, 0.3), ('select', 22.75, 0.35), ('pop', 22.7, 0.3), ('ding', 25.9, 0.3),
        ('pop', 26.4, 0.3), ('pop', END, 0.4)]
SFX += [('click', 23.1 + i * 0.2, 0.18) for i in range(14)]
render()

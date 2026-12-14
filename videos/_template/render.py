#!/usr/bin/env python3
"""TEMPLATE Short (3 shots, ~17 s): copy with `python3 videos/make.py new <name>`, then replace the story.
Bold ink look, 9:16. Story + shot list: storyboard/STORY.md. Shared effects: lib/ink_fx.py. Rules: videos/AGENT_GUIDE.md.

Structure (keep this order): story clock -> background -> characters -> props (world space) ->
screen-space effects -> camera -> music -> sound effects -> render().
"""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
import b9engine as E
from color_world import *
from ink import *
import color_world as CW
from ink_fx import *

E.setup(__file__, aspect='9:16')                   # loads audio/chapter_timings.json (run the voice step first)
E.CAP.update(y=940, cap_h=58)                      # captions inside the Shorts safe zone
w = E.w                                            # w(shot, 'word', nth=0) -> start time of that spoken word
GROUND, R_ = 890, 60                               # floor line and character head radius
MX = 250                                           # main character's sofa spot (sofa seat x 60..440)

# ---------------------------------------------------------------- story clock: shot starts, keyed to words
S2 = w(2, 'Wait') - 0.25                           # cut to shot 2 just before he speaks
S3 = w(3, 'Phone') - 0.9                           # friend walks in ~1 s before his line
T_END = w(3, 'now', 0) + 0.5                       # end card after the last word


def sky_at(t):                                     # 0 = day .. 1 = night; the time-lapse happens around the cut
    return clamp((t - (S2 - 1.2)) / 1.2)


set_background(lambda t: (round(sky_at(t) * 30), lambda: ink_living_room(sky=round(sky_at(t) * 30) / 30, door=True)))

# ---------------------------------------------------------------- characters (keys: t = ARRIVAL time, dur = blend)
main = [
    dict(t=0.0, pose='sit_phone', emotion='happy', r_prop='phone', x=MX),
    dict(t=w(1, 'scroll') + 0.1, pose='sit_relax', emotion='happy', dur=0.45, r_prop='phone', r_hand='hold'),
    dict(t=S2 - 0.6, pose='sit_slump', emotion='bored', dur=0.6, r_prop='phone', r_hand='hold'),
    dict(t=w(2, 'Wait') + 0.05, pose='shock', hop=True, emotion='surprised', dur=0.4, r_prop=None, r_hand='open'),
    dict(t=w(2, 'evening') - 0.1, pose='panic', emotion='scared', dur=0.4),
    dict(t=S3 + 0.6, pose='idle', emotion='confused', dur=0.4),
    dict(t=w(3, 'Two') - 0.1, pose='think', emotion='thinking', dur=0.4),
    dict(t=w(3, 'Okay') + 0.05, pose='yes', emotion='determined', dur=0.38),
]
ink_character(0.0, main, MX, GROUND, R_, INK_MAIN, speech=E.speech_of(speaker='main'), seed=1, seat_h=1.6 * R_)
MA = CW.ACTORS[-1]

friend = [
    dict(t=S3 - 0.3, pose='relaxed', emotion='happy', x=700),
    dict(t=S3 + 1.2, x=470, walk_dur=1.5),                         # walks in from the kitchen door
    dict(t=w(3, 'Phone') + 0.2, pose='point', emotion='happy', dur=0.45),
    dict(t=w(3, 'Go') - 0.05, pose='yes', emotion='excited', dur=0.35),
    dict(t=w(3, 'Okay') + 0.3, pose='hips', emotion='proud', dur=0.45),
]
ink_character(S3, friend, 700, GROUND + 8, R_, INK_FRIEND, speech=E.speech_of(speaker='friend'), mirror=True, seed=4)
FR = CW.ACTORS[-1]


# ---------------------------------------------------------------- props in the world (drawn in front of the actors)
def draw_props(d, t):
    if S2 - 0.1 <= t < S3:
        phone_flat(d, 150, 748, face_up=True)                    # the dropped phone on the sofa
    if S2 - 1.2 <= t < S2 + 0.2:
        clock_spin(d, t, S2 - 1.2, S2, 620, 344)                 # wall clock races (time-lapse)


OBJECTS.append(dict(kind='fn', t0=0, t1=99, fn=draw_props, front=True))

# ---------------------------------------------------------------- screen space (after the camera)
card(0.15, S2 - 0.3, '1 QUICK SCROLL', 190, RED)
wipe(S2 - 0.16)                                    # ink wipe hides the cut
card(S2 + 0.05, S2 + 1.4, '2 HOURS LATER...', 190, PURPLE)
speed_lines(360, 600, w(2, 'Wait'), w(2, 'Wait') + 0.7, r0=380, r1=900)
end_card(T_END, 'PHONE AWAY. 2 MINUTES.')

# ---------------------------------------------------------------- camera: cut(t, x, y, zoom) / push(arrive_t, x, y, zoom, dur)
cut(0.0, 360, 640, 1.0)
push(S2 - 0.02, 300, 660, 1.15, 3.0)               # slow push-in on the hook
cut(S2, 260, 620, 1.7)                             # punch-in for the shock
cut(S3, 400, 630, 1.0)                             # wide: the friend arrives
push(T_END - 0.1, 360, 620, 1.12, 2.0)

# ---------------------------------------------------------------- music cues (tracks: stickman-video-director audio library)
MUSIC += [dict(track='bgm-fluffing-a-duck', t0=0.0, t1=S2 + 0.05, vol=1.0, fin=0.2, fout=0.06),     # cut on the shock
          dict(track='bgm-getting-it-done', t0=S3 + 0.2, t1=E.DUR, vol=1.0, fin=0.6, fout=2.0)]

# ---------------------------------------------------------------- sound effects (names: SFXF in make.py)
sfx('pop', 0.15, 0.35)                             # a 'pop' in the first second = hook marker (QA checks it)
sfx('tap', 1.0, 0.5)
ticking(S2 - 1.2, S2 - 0.1)
sfx('whoosh', S2 - 0.16, 0.45)
sfx('scratch', w(2, 'Wait') - 0.05, 0.55)
sfx('boing', w(2, 'Wait') + 0.1, 0.3)
footsteps(S3 + 0.1, n=4, gap=0.33)
sfx('ding', w(3, 'Go'), 0.4)
sfx('pop', T_END, 0.4)

render()

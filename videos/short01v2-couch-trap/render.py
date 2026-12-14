#!/usr/bin/env python3
"""Short 1 v2: "The Couch Trap" (the 2-minute rule). Bold ink stickman look, 9:16, 12 shots.
Story and shot list: storyboard/STORY.md (approved storyboard: storyboard/storyboard_p*.png)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
import b9engine as E
from color_world import *
from ink import *
import color_world as CW
from ink_fx import *          # shared effects: cut, wipe, card, speed_lines, dim, timer_face, countdown, note, ...

E.setup(__file__, aspect='9:16')
E.CAP.update(y=940, cap_h=58)                      # inside the Shorts safe zone
w = E.w
GROUND, R_ = 890, 60
MX = 250                                           # main's sofa spot
PHONE = (150, 748)                                 # where the phone lands on the sofa

# ---------------------------------------------------------------- story clock (shot starts)
S2, S3, S4, S5, S6, S7 = 2.75, 4.9, 7.62, 9.5, 12.3, 16.35
S8, S9, S10, S11, S12 = 22.95, 24.0, 27.8, 35.25, 39.3
T_TEAR = w(7, 'one') - 0.05                        # friend tears the STUDY note off the monster
T_SHRINK = T_TEAR + 0.25
T_GIVE = w(7, 'start') - 0.2                       # main takes the note
T_DING = 26.2                                      # 2-minute timer ends (ignored)
T_WAIT2 = w(10, 'Wait')
T_25 = w(10, 'twenty', 1)
T_HI5 = w(11, 'Starting') + 0.12
T_TICK = 36.45
T_BUZZ, T_FLIP, T_GRAB = 39.45, 39.9, 40.82
T_END = w(12, 'one') + 0.45


def sky_at(t):
    return clamp((t - 5.0) / 2.3)


set_background(lambda t: (round(sky_at(t) * 30), lambda: ink_living_room(sky=round(sky_at(t) * 30) / 30, door=True)))


# ---------------------------------------------------------------- the friend (built first: main reaches for his hand)
M5 = (316, 598)                                    # where the high-five hands meet
friend = [
    dict(t=S6 - 0.5, pose='relaxed', emotion='happy', x=700, l_hand='hold'),
    dict(t=S6 + 1.35, x=470, walk_dur=1.75),                          # already walking in when the shot starts
    dict(t=w(6, 'two') - 0.05, pose='point', emotion='happy', dur=0.5, l_hand='hold'),
    dict(t=w(7, 'Two') + 0.3, pose='relaxed', emotion='happy', dur=0.4, l_hand='hold'),
    dict(t=w(7, 'Exactly') - 0.05, pose='yes', emotion='excited', dur=0.3, l_hand='hold'),
    dict(t=T_TEAR - 0.45, pose='reach', emotion='determined', dur=0.4, l_hand='hold'),
    dict(t=T_TEAR + 0.12, pose='point_up', emotion='happy', dur=0.22, l_hand='hold', r_hand='hold'),
    dict(t=w(7, 'timer') - 0.1, pose='present', emotion='happy', dur=0.4, l_hand='hold', r_hand='hold'),
    dict(t=T_GIVE + 0.35, pose='relaxed', emotion='proud', dur=0.4, l_hand='hold', r_hand='open'),
    dict(t=S8 + 0.4, x=660, walk_dur=0.05),                       # off to the kitchen during the timer insert
    dict(t=S10 - 0.08, x=430, walk_dur=0.05, pose='hips', emotion='happy', l_hand='open'),  # back for shot 10
    dict(t=S11 - 0.04, x=382, walk_dur=0.03),                                               # closer for the high-five
    dict(t=w(10, 'Hey'), pose='point', emotion='happy', dur=0.3),
    dict(t=w(10, 'ended'), pose='hips', emotion='proud', dur=0.4),
    dict(t=T_HI5, pose='point_up', r_ik=1, r_target=M5, r_hand='open', emotion='excited', dur=0.42),
    dict(t=T_HI5 + 0.5, pose='proud', emotion='proud', dur=0.4),
    dict(t=w(11, 'momentum') - 0.1, pose='present', emotion='happy', dur=0.35),
    dict(t=S12 - 0.04, x=530, walk_dur=0.03, pose='hips', emotion='happy', dur=0.05),     # gives him room in shot 12
]
ink_character(S6, friend, 700, GROUND + 8, R_, INK_FRIEND, speech=E.speech_of(speaker='friend'), mirror=True, seed=4)
FR = CW.ACTORS[-1]


NOTE_HAND = hand_at(FR, T_GIVE)                     # the note, held out by the friend

# ---------------------------------------------------------------- main character
main = [
    dict(t=0.0, pose='sit_phone', emotion='happy', r_prop='phone', x=MX),
    dict(t=w(1, 'Easy') - 0.1, pose='sit_relax', emotion='proud', dur=0.45, r_prop='phone', r_hand='hold'),
    dict(t=w(2, 'start') - 0.15, pose='sit_wave', emotion='happy', dur=0.45),
    dict(t=S2 + 1.15, pose='sit_phone', emotion='happy', dur=0.35),
    dict(t=S3 + 0.9, pose='sit_slump', emotion='bored', dur=1.3),
    dict(t=S4 + 0.03, pose='shock', hop=True, emotion='surprised', dur=0.4, r_prop=None, r_hand='open'),
    dict(t=S5 + 0.1, pose='sad', emotion='scared', dur=0.45),
    dict(t=w(5, 'all') - 0.1, pose='panic', emotion='scared', dur=0.35),
    dict(t=S6 + 0.25, pose='idle', emotion='sad', dur=0.4),
    dict(t=S6 + 0.75, pose='idle', emotion='surprised', dur=0.3),
    dict(t=w(6, 'Just'), pose='think', emotion='confused', dur=0.4),
    dict(t=w(7, 'Two') - 0.05, pose='shrug', emotion='confused', dur=0.35),
    dict(t=w(7, 'Exactly') + 0.2, pose='idle', emotion='surprised', dur=0.35),
    dict(t=T_GIVE, pose='idle', r_ik=1, r_target=NOTE_HAND, r_hand='open', emotion='determined', dur=0.32),
    dict(t=T_GIVE + 0.3, r_hand='hold', dur=0.1),
    dict(t=S8 + 0.3, pose='sit_read', emotion='bored', l_prop='book', r_prop='book', dur=0.3),   # hidden by the insert
    dict(t=S9 + 0.9, pose='sit_read', emotion='thinking', dur=0.5),
    dict(t=S9 + 1.8, pose='sit_read', emotion='determined', dur=0.5),
    dict(t=T_DING + 0.4, pose='sit_read', emotion='happy', dur=0.5),
    dict(t=w(10, 'ago') - 0.1, pose='sit_read', emotion='surprised', look=(0.6, -0.3), dur=0.3),
    dict(t=T_WAIT2, pose='shock', hop=True, emotion='surprised', l_prop=None, r_prop='book', dur=0.4),
    dict(t=T_25 + 0.1, pose='celebrate', emotion='excited', dur=0.35),
    dict(t=T_HI5, pose='point_up', r_ik=1, r_target=M5, r_hand='open', r_prop=None, emotion='excited', dur=0.42),
    dict(t=T_HI5 + 0.45, pose='celebrate', emotion='excited', dur=0.4),
    dict(t=w(11, 'rest') - 0.1, pose='proud', emotion='proud', dur=0.45),
    dict(t=S12 + 0.08, pose='idle', emotion='neutral', face='left', dur=0.2),
    dict(t=T_FLIP - 0.05, pose='idle', r_ik=1, r_target=(PHONE[0] + 20, PHONE[1] - 6), r_hand='open', emotion='determined', dur=0.35),
    dict(t=T_FLIP + 0.3, pose='idle', emotion='determined', dur=0.3),
    dict(t=T_FLIP + 0.38, pose='idle', face='right', dur=0.08),
    dict(t=T_GRAB, pose='idle', r_ik=1, r_target=(405, 470), r_hand='open', dur=0.5),
    dict(t=T_GRAB + 0.05, r_hand='hold', dur=0.1),
    dict(t=w(12, 'Next') + 0.3, pose='yes', emotion='determined', r_hand='hold', dur=0.38),
]
ink_character(0.0, main, MX, GROUND, R_, INK_MAIN, speech=E.speech_of(speaker='main'), seed=1, seat_h=1.6 * R_)
MA = CW.ACTORS[-1]


# ---------------------------------------------------------------- the to-do list (and the monster it becomes)
TASKS = ['LAUNDRY', 'EMAILS', 'STUDY', 'GYM', 'DISHES']
MORE = ['TAXES', 'CALL MOM', 'CLEAN', 'BILLS', 'PLANTS', '...']
LIST = [(335, 612), (475, 612), (475, 512), (475, 412), (335, 412), (335, 440)]
MONSTER = [(300, 890), (630, 890), (672, 430), (575, 150), (335, 118), (262, 236)]
T_GROW = (S5 - 0.1, S5 + 0.6)
T_SHR = (T_SHRINK, T_SHRINK + 0.6)


def list_items(t):
    if t < T_SHRINK + 0.3:
        return TASKS
    rest = ['LAUNDRY', 'EMAILS', 'GYM', 'DISHES']
    return rest[1:] if t >= T_GRAB else rest


def draw_list(d, t):
    # unrolled length in shots 1-4
    unroll = ease((t - 0.55) / 0.9) if t < T_GROW[0] else 1.0
    g = ease((t - T_GROW[0]) / (T_GROW[1] - T_GROW[0]))
    sh = ease((t - T_SHR[0]) / (T_SHR[1] - T_SHR[0]))
    m = g * (1 - sh)                                   # 0 = paper list, 1 = monster
    if m > 0.001:
        breathe = 1 + 0.02 * math.sin(t * 5.5) * m
        cx = 460
        pts = [(cx + (lerp(a[0], b[0], m) - cx) * breathe, lerp(a[1], b[1], m)) for a, b in zip(LIST, MONSTER)]
        shape(d, pts, NOTE_Y, lerp(4, 7, m), 11, amp=1.0 * m)
        if m > 0.8:
            k = (m - 0.8) / 0.2
            for i, it in enumerate(TASKS[:4]):
                if it == 'STUDY' and t >= T_TEAR:
                    continue
                ftext(d, it, 480 + (i % 2) * 30, 392 + i * 50, 26 * k, (130, 105, 40))
            look = clamp((hand_at(MA, t)[0] - 450) / 300, -1, 1)
            blink = 1 if (int(t * 10) % 37) != 0 else 0.15
            for ex in (400, 515):                     # angry eyes that follow him
                shape(d, ell_pts(ex, 250, 36 * k, 28 * k * blink, 20), (255, 255, 255), 5 * k, 12 + ex)
                if blink > 0.5:
                    shape(d, ell_pts(ex + 10 * look - 4, 258, 13 * k, 13 * k, 12), INK, 0, 13 + ex)
            stroke(d, [(358, 202), (432, 228)], 9 * k, INK, 14)
            stroke(d, [(483, 228), (557, 202)], 9 * k, INK, 15)
            stroke(d, [(410, 330), (440, 316), (470, 330), (500, 316), (530, 330)], 6 * k, INK, 16)   # zig-zag mouth
            if T_TEAR <= t < T_SHR[0] + 0.3:          # the torn gap
                shape(d, rrect_pts(462, 474, 80, 40, 4), (205, 196, 200), 3, 17)
        return
    # paper list (with tape) -- optionally unrolled to the floor with a curl
    x0, y0, x1 = 335, 412, 475
    y1 = lerp(612, 880, unroll) if t < T_GROW[0] else 612
    shape(d, rrect_pts(x0, y0, x1 - x0, y1 - y0, 6), NOTE_Y, 4, 920)
    shape(d, rrect_pts(380, 402, 50, 18, 3), (255, 140, 140), 2.5, 921)
    ftext(d, 'TO-DO', 405, 436, 19, INK)
    items = list_items(t) + (MORE if (t < T_GROW[0] and unroll > 0) else [])
    for i, it in enumerate(items):
        yy = 466 + i * 34
        if yy > y1 - 16:
            break
        shape(d, rrect_pts(347, yy - 9, 18, 18, 3), (255, 255, 255), 2.4, 930 + i)
        ftext(d, it, 373, yy, 16, INK, anchor='lm')
    if unroll > 0.05 and t < T_GROW[0]:
        shape(d, ell_pts(405, y1 + 4, 74 * unroll, 14 * unroll, 24), NOTE_Y, 4, 9)
    if t >= T_TICK - 0.6 and t < T_GRAB:              # the STUDY note stuck back on, then ticked
        p = out_back((t - (T_TICK - 0.6)) / 0.3)
        note(d, (495, 505), 'STUDY', 0.12, p)
        if t >= T_TICK:
            u = clamp((t - T_TICK) / 0.2)
            tk = [(470, 505), (484, 522), (518, 480)]
            stroke(d, tk[:2] if u < 0.5 else tk, 7, (30, 160, 80), 941, amp=0)


OBJECTS.append(dict(kind='fn', t0=0, t1=99, fn=draw_list))


# ---------------------------------------------------------------- world props: phone on the sofa, clock, pages, notes in hands
def draw_props(d, t):
    if t >= S4 + 0.15:                                 # the phone, dropped on the sofa (face up, then flipped face down)
        phone_flat(d, *PHONE, face_up=t < T_FLIP, buzz=T_BUZZ <= t < min(T_BUZZ + 0.75, T_FLIP), t=t)
    if S3 <= t < S4:                                   # the wall clock spins through the time-lapse
        clock_spin(d, t, S3 + 0.1, S3 + 2.4, 620, 344)
    # pages flying off the book in the montage
    if S9 + 0.9 <= t < S10:
        bx, by = hand_at(MA, t, 'r')
        for k in range(7):
            ph = ((t - S9) * 1.3 + k / 7) % 1.0
            side = 1 if k % 2 else -1                      # pages fly out to the sides, away from his face
            x = bx + side * (50 + 190 * ph + 8 * k)
            y = by - 10 - 170 * ph + 150 * ph * ph
            a = ph * 5 + k
            sz = 1 - ph * 0.5
            pts = [(x + c * 16 * sz * math.cos(a) - s_ * 12 * sz * math.sin(a), y + c * 16 * sz * math.sin(a) + s_ * 12 * sz * math.cos(a))
                   for c, s_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            shape(d, pts, (255, 252, 240), 2.5, 700 + k, amp=0.3)
    # notes in hands
    if T_TEAR <= t < T_GIVE + 0.3:
        note(d, hand_at(FR, t), 'STUDY', -0.15)
    elif T_GIVE + 0.3 <= t < S8:
        note(d, hand_at(MA, t, 'r'), 'STUDY', 0.1)
    if t >= T_GRAB:
        note(d, hand_at(MA, t, 'r'), 'LAUNDRY', 0.1)
    # mug in the friend's hand
    if S6 - 0.1 <= t < S8:
        s = FR['tl'].state(t, FR['r'])
        J = FR['rig'].joints(s, s['x'], FR['ground'])
        hx, hy = max((J['l_hand'], J['r_hand']), key=lambda p: p[0]) if t < T_TEAR - 0.5 else J['r_hand'] if J['r_hand'][0] > J['l_hand'][0] else J['l_hand']
        mug(d, hx, hy)
    impact(d, t, T_HI5, *M5, 'CLAP!')                 # high-five


OBJECTS.append(dict(kind='fn', t0=0, t1=99, fn=draw_props, front=True))


# ---------------------------------------------------------------- screen-space: inserts, cards, effects (helpers in lib/ink_fx.py)
def timer_insert(d, t):
    paper_fill(d)
    sc = out_back((t - S8) / 0.3)
    run = clamp((t - (S8 + 0.55)) / 2.0)
    secs = 120 - int(run * 3)
    timer_face(d, 360, 560, 230, f'{secs // 60}:{secs % 60:02d}', 1 - run * 0.02, GREEN, sc)
    k = clamp((t - (S8 + 0.3)) / 0.2) * (1 - clamp((t - (S8 + 0.6)) / 0.2))   # a stick hand presses START
    press = 6 * k
    shape(d, rrect_pts(250, 836 + press, 220, 78, 22), RED, 6, 412)
    ftext(d, 'START', 360, 876 + press, 40 * sc, (255, 255, 255))
    hy = lerp(1060, 905, k)
    stroke(d, [(470, 1320), (395, hy + 30)], 15, INK, 410)
    shape(d, ell_pts(392, hy, 26, 24, 16), INK, 0, 411)


def big25(d, t):
    timer_face(d, 360, 250, 105, '25:00', 1.0, GREEN, out_back((t - (T_25 - 0.1)) / 0.35))


phone_insert(S2 + 0.95, S3, ('1 more', 'video?'), tap_at=S2 + 1.5)
wipe(S3 - 0.16)
card(S3 + 0.1, S4 - 0.15, '3 HOURS LATER...', 190, PURPLE)
speed_lines(360, 560, S4, S4 + 0.75, r0=430, r1=900)
dim(S5, S6)
wipe(S8 - 0.16)
CARDS.append(dict(kind='fn', t0=S8, t1=S9, fn=timer_insert))
countdown(S9, T_DING, S10)
speed_lines(360, 700, S9 + 1.9, T_DING, r0=330, r1=820, n=16)
CARDS.append(dict(kind='fn', t0=T_25 - 0.1, t1=S11, fn=big25))
end_card(T_END, 'START FOR 2 MINUTES.')

# ---------------------------------------------------------------- camera (cuts = instant moves)
cut(0.0, 360, 640, 1.0)
E.cam(S2 - 0.02, 330, 650, zoom=1.12, dur=2.5)             # slow push-in on the hook
cut(S2, 290, 700, 1.55)                                    # 2 medium
cut(S3, 360, 640, 1.0)                                     # 3 wide time-lapse
cut(S4, 250, 620, 1.9)                                     # 4 punch-in
cut(S5, 390, 560, 1.12)                                    # 5 low angle, the monster
E.cam(S6 - 0.02, 390, 560, zoom=1.22, dur=2.6)             #   creeping push
cut(S6, 420, 640, 1.0)                                     # 6 wide, the kitchen door
cut(S7, 380, 610, 1.15)                                    # 7 two-shot
cut(S9, 270, 700, 1.5)                                     # 9 medium -> montage push-in
E.cam(S10 - 0.02, 255, 720, zoom=1.85, dur=3.2)
cut(S10, 320, 620, 1.2)                                    # 10 two-shot
cut(S11, 320, 590, 1.3)                                    # 11 medium, high-five
cut(S12, 360, 640, 1.0)                                    # 12 wide (same as shot 1)

# ---------------------------------------------------------------- music: cut at the shock, back lighter, new track for momentum
MUSIC += [dict(track='bgm-fluffing-a-duck', t0=0.0, t1=S4 + 0.08, vol=1.0, fin=0.2, fout=0.06),
          dict(track='bgm-fluffing-a-duck', t0=S6 + 0.2, t1=S9 + 0.3, vol=0.75, fin=0.8, fout=0.5, offset=24.0),
          dict(track='bgm-getting-it-done', t0=S9, t1=E.DUR, vol=1.15, fin=0.15, fout=2.2)]

# ---------------------------------------------------------------- sound effects
SFX += [('pop', 0.3, 0.35), ('unroll', 0.55, 0.6), ('unroll', 0.95, 0.45),
        ('pop', S2 + 1.0, 0.3), ('tap', S2 + 1.6, 0.6),
        ('whoosh', S3 - 0.16, 0.45), ('scratch', S4 - 0.05, 0.55), ('boing', S4 + 0.1, 0.3), ('thunk', S4 + 0.45, 0.35),
        ('rumble', S5 - 0.15, 0.9), ('swish', S5, 0.4),
        ('pop', S6 + 0.5, 0.15),
        ('rip', T_TEAR, 0.7), ('shrink', T_SHRINK, 0.45), ('swish', T_GIVE, 0.3),
        ('whoosh', S8 - 0.16, 0.45), ('click', S8 + 0.45, 0.6), ('beep', S8 + 0.55, 0.5), ('book', S9 + 0.1, 0.6),
        ('ding', T_DING, 0.45),
        ('boing', T_WAIT2 + 0.05, 0.25), ('ding', T_25, 0.4), ('pop', T_25 - 0.1, 0.3),
        ('clap', T_HI5, 0.8), ('pop', T_TICK - 0.6, 0.3), ('select', T_TICK, 0.5),
        ('buzz', T_BUZZ, 0.5), ('thunk', T_FLIP, 0.4), ('select', T_GRAB, 0.35), ('pop', T_END, 0.4)]
ticking(S3 + 0.1, S4 - 0.15)                               # time-lapse ticking that speeds up
footsteps(S6 + 0.15)                                       # the friend's entrance
page_flips((S9 + 1.0, S9 + 1.55, S9 + 2.0, S9 + 2.4, S9 + 2.75, S9 + 3.1, S9 + 3.45))   # montage

render()

#!/usr/bin/env python3
"""Short 1 v2: "The Couch Trap" (the 2-minute rule). Bold ink stickman look, 9:16, 12 shots.
Story and shot list: storyboard/STORY.md (approved storyboard: storyboard/storyboard_p*.png)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../lib'))
import b9engine as E
from color_world import *
from ink import *
from ink import PAPER
import color_world as CW

E.setup(__file__, aspect='9:16')
E.CAP.update(y=940, cap_h=58)                      # inside the Shorts safe zone
w = E.w
GROUND, R_ = 890, 60
MX = 250                                           # main's sofa spot
PHONE = (150, 748)                                 # where the phone lands on the sofa
NOTE_Y = (255, 238, 150)
GREEN, RED = (32, 191, 107), (226, 64, 64)


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def out_back(u, s=1.6):
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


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


def hand_at(a, t, which='front'):
    """World position of an actor's hand at time t ('l', 'r', or the front one = the one nearer screen-left)."""
    s = a['tl'].state(t, a['r'])
    J = a['rig'].joints(s, s['x'], a['ground'])
    if which in ('l', 'r'):
        return J[f'{which}_hand']
    return min((J['l_hand'], J['r_hand']), key=lambda p: p[0])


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


def note(d, c, label, ang=0.0, scale=1.0):
    if scale <= 0.02:
        return
    x, y = c
    hw, hh = 40 * scale, 30 * scale
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    shape(d, pts, NOTE_Y, 3.5 * scale, 980)
    ftext(d, label, x, y, 15 * scale, INK)


OBJECTS.append(dict(kind='fn', t0=0, t1=99, fn=draw_list))


# ---------------------------------------------------------------- world props: phone on the sofa, clock, pages, notes in hands
def draw_props(d, t):
    if t >= S4 + 0.15:                                 # the phone, dropped on the sofa (face up, then flipped face down)
        x, y = PHONE
        if t < T_FLIP:
            shape(d, rrect_pts(x - 34, y - 10, 68, 20, 5), (40, 44, 60), 3.5, 31)
            stroke(d, [(x - 24, y - 4), (x + 22, y - 4)], 4, (130, 205, 255), 32, amp=0)
            if T_BUZZ <= t < T_BUZZ + 0.75:            # buzzing
                j = 2 * math.sin(t * 90)
                for k in range(3):
                    for sgn in (-1, 1):
                        stroke(d, [(x + sgn * (46 + k * 9) + j, y - 14 - k * 6), (x + sgn * (50 + k * 9) + j, y + 2 - k * 6)], 3, INK, 33 + k)
        else:
            shape(d, rrect_pts(x - 34, y - 10, 68, 20, 5), (40, 44, 60), 3.5, 34)
    # the wall clock spins through the time-lapse
    if S3 <= t < S4:
        u = ease((t - S3 - 0.1) / 2.3)
        cx, cy, rad = 620, 344, 28
        shape(d, ell_pts(cx, cy, rad, rad, 28), (255, 250, 236), 4.2, 530)
        a1, a2 = -math.pi / 2 + u * 2 * math.pi * 3, -math.pi / 2 + u * 2 * math.pi * 36
        stroke(d, [(cx, cy), (cx + 14 * math.cos(a1), cy + 14 * math.sin(a1))], 3.6, INK, 531, amp=0)
        stroke(d, [(cx, cy), (cx + 22 * math.cos(a2), cy + 22 * math.sin(a2))], 2.6, INK, 532, amp=0)
        for k in range(3):                             # motion arcs
            a0 = t * 9 + k * 2.1
            arc = [(cx + 38 * math.cos(a0 + i * 0.12), cy + 38 * math.sin(a0 + i * 0.12)) for i in range(8)]
            stroke(d, arc, 3, INK, 533 + k, amp=0)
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
        y = hy - 12
        shape(d, rrect_pts(hx - 14, y - 16, 28, 32, 6), (120, 200, 230), 3.2, 970)
        shape(d, ell_pts(hx + 18, y, 8, 9, 14), None, 3, 971)
        for k in (-5, 5):
            stroke(d, [(hx + k, y - 24), (hx + k + 4, y - 36), (hx + k, y - 48)], 2.4, (150, 150, 150), 972 + k)
    # high-five impact
    if T_HI5 <= t < T_HI5 + 0.35:
        u = (t - T_HI5) / 0.35
        for k in range(10):
            a = 2 * math.pi * k / 10
            r0, r1 = 26 + 40 * u, 50 + 60 * u
            stroke(d, [(M5[0] + r0 * math.cos(a), M5[1] + r0 * math.sin(a)), (M5[0] + r1 * math.cos(a), M5[1] + r1 * math.sin(a))],
                   5 * (1 - u) + 1, INK, 990 + k, amp=0)
        ftext(d, 'CLAP!', M5[0], M5[1] - 100 - 20 * u, 34, RED, stroke=3, stroke_fill=(255, 255, 255))


OBJECTS.append(dict(kind='fn', t0=0, t1=99, fn=draw_props, front=True))


# ---------------------------------------------------------------- screen-space: inserts, cards, effects
def ink_card(d, text, y, col, t, t0, t1, size=36):
    sc = CW.pop(t, t0, t1)
    if sc <= 0.01:
        return
    w_ = (30 + len(text) * size * 0.56) * sc
    h_ = size * 2 * sc
    shape(d, rrect_pts(360 - w_ / 2, y - h_ / 2, w_, h_, 16 * sc), col, 5 * sc, 1990)
    ftext(d, text, 360, y + 2, size * sc, (255, 255, 255))


def wipe(t0, dur=0.32):
    def f(d, t):
        u = (t - t0) / dur
        cx = lerp(-520, 1240, ease(u))
        pts = [(cx - 330, -40), (cx + 120, -40), (cx + 330, 1320), (cx - 120, 1320)]
        shape(d, pts, INK, 0, 77, amp=3.0)
    CARDS.append(dict(kind='fn', t0=t0, t1=t0 + dur, fn=f))


def phone_insert(d, t):
    u = out_back((t - (S2 + 1.0)) / 0.3)
    v = ease((S3 - 0.05 - t) / 0.2)
    y = 1400 - (1400 - 560) * u * v
    x = 520
    shape(d, rrect_pts(x - 120, y - 210, 240, 420, 30), (40, 44, 60), 6, 1)
    shape(d, rrect_pts(x - 100, y - 176, 200, 336, 12), (130, 205, 255), 0, 2)
    d.polygon([((x - 26) * CW.R, (y - 90) * CW.R), ((x - 26) * CW.R, (y - 10) * CW.R), ((x + 40) * CW.R, (y - 50) * CW.R)], fill=(255, 255, 255))
    ftext(d, '1 more', x, y + 50, 30, (255, 255, 255))
    ftext(d, 'video?', x, y + 92, 30, (255, 255, 255))
    if t >= S2 + 1.5:                                   # thumb taps it
        k = clamp((t - (S2 + 1.5)) / 0.12)
        shape(d, ell_pts(x + 40, y - 20 + 120 * (1 - k), 30, 36, 18), (255, 252, 244), 6, 3)


def speed_lines(cx, cy, t0, t1, r0=260, r1=760, n=22):
    def f(d, t):
        for k in range(n):
            if (k + int(t * 24)) % 3 == 0:
                continue
            a = 2 * math.pi * k / n + 0.11 * ((k * 7) % 5)
            rr = r0 + 40 * ((k + int(t * 24)) % 2)
            stroke(d, [(cx + rr * math.cos(a), cy + rr * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))], 5, INK, 60 + k, amp=0)
    CARDS.append(dict(kind='fn', t0=t0, t1=t1, fn=f))


def darkness(d, t):
    a = clamp((t - S5) / 0.5) * clamp((S6 - t) / 0.05)
    d.rectangle([0, 0, 720 * CW.R, 1280 * CW.R], fill=(20, 18, 46, int(95 * a)))


def timer_face(d, x, y, rad, label, frac, col=GREEN, sc=1.0):
    rad *= sc
    shape(d, ell_pts(x, y, rad, rad, 40), (255, 255, 255), 6 * sc, 960)
    n = max(2, int(48 * frac))
    if frac > 0.005:
        arc = [(x + rad * 0.8 * math.cos(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1)),
                y + rad * 0.8 * math.sin(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1))) for i in range(n)]
        stroke(d, arc, rad * 0.16, col, 961, amp=0, taper=1.0)
    ftext(d, label, x, y + 2, rad * 0.48, INK)


def timer_insert(d, t):
    d.rectangle([0, 0, 720 * CW.R, 1280 * CW.R], fill=PAPER)
    for i in range(30):                                 # paper texture flecks
        x, y = (i * 211) % 700 + 10, (i * 137) % 1240 + 20
        stroke(d, [(x, y), (x + 9, y + 3)], 2, (226, 210, 180), 400 + i, amp=0)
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


def mini_timer(d, t):
    sc = out_back((t - S9) / 0.3)
    run = clamp((t - S9) / (T_DING - S9))
    secs = int(round(120 * (1 - run)))
    if t < T_DING:
        timer_face(d, 590, 175, 78, f'{secs // 60}:{secs % 60:02d}', 1 - run, GREEN, sc)
    else:
        pulse = 1 + 0.08 * math.sin((t - T_DING) * 18) * clamp(1 - (t - T_DING) / 1.0)
        timer_face(d, 590, 175, 78, '0:00', 0.0, RED, pulse)
        if t < T_DING + 1.2:
            ftext(d, 'DING!', 590, 290, 34, RED, stroke=4, stroke_fill=(255, 255, 255))
        else:
            ftext(d, '(ignored)', 590, 290, 26, (120, 120, 120), stroke=3, stroke_fill=(255, 255, 255))


def big25(d, t):
    timer_face(d, 360, 250, 105, '25:00', 1.0, GREEN, out_back((t - (T_25 - 0.1)) / 0.35))


def end_card(d, t):
    ink_card(d, 'START FOR 2 MINUTES.', 230, GREEN, t, T_END, 99, 38)
    sc = CW.pop(t, T_END + 0.4, 99)
    if sc > 0.01:
        ftext(d, 'follow for more', 360, 318, 28 * sc, INK, stroke=4, stroke_fill=(255, 255, 255))


CARDS.append(dict(kind='fn', t0=S2 + 0.95, t1=S3, fn=phone_insert))
wipe(S3 - 0.16)
CARDS.append(dict(kind='fn', t0=S3, t1=S4, fn=lambda d, t: ink_card(d, '3 HOURS LATER...', 190, (108, 92, 231), t, S3 + 0.1, S4 - 0.15)))
speed_lines(360, 560, S4, S4 + 0.75, r0=430, r1=900)
CARDS.append(dict(kind='fn', t0=S5, t1=S6, fn=darkness))
wipe(S8 - 0.16)
CARDS.append(dict(kind='fn', t0=S8, t1=S9, fn=timer_insert))
CARDS.append(dict(kind='fn', t0=S9, t1=S10, fn=mini_timer))
speed_lines(360, 700, S9 + 1.9, T_DING, r0=330, r1=820, n=16)
CARDS.append(dict(kind='fn', t0=T_25 - 0.1, t1=S11, fn=big25))
CARDS.append(dict(kind='fn', t0=T_END, t1=99, fn=end_card))

# ---------------------------------------------------------------- camera (cuts = instant moves)
def cut(t, x, y, z):
    E.cam(t, x, y, zoom=z, dur=0.001)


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
# time-lapse ticking that speeds up
tt, gap = S3 + 0.1, 0.32
while tt < S4 - 0.15:
    SFX.append(('tick', round(tt, 3), 0.35))
    tt += gap
    gap = max(0.07, gap * 0.82)
# footsteps for the entrance
for i in range(4):
    SFX.append(('step' if i % 2 else 'step2', round(S6 + 0.15 + i * 0.31, 3), 0.35))
# page flips in the montage
for i, tt in enumerate((S9 + 1.0, S9 + 1.55, S9 + 2.0, S9 + 2.4, S9 + 2.75, S9 + 3.1, S9 + 3.45)):
    SFX.append((('flip', 'flip2', 'flip3')[i % 3], round(tt, 3), 0.45))

render()

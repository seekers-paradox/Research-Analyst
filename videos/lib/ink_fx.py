#!/usr/bin/env python3
"""Reusable story effects for the bold-ink look (used by every Short; see videos/AGENT_GUIDE.md).

Import in a project's render.py after color_world and ink:
    from ink_fx import *

Drawing helpers take (d, ...) and draw now. Scheduling helpers (cut, wipe, speed_lines, dim, card, ...)
register something on the timeline (camera / CARDS = screen space after the camera / SFX) and return nothing.
Coordinates are logical 720x1280 pixels; times are seconds.
"""
import math
import b9engine as E
import color_world as CW
from color_world import CARDS, SFX, ftext
from stickman_rig import lerp, clamp
from ink import shape, stroke, rrect_pts, ell_pts, INK, PAPER

NOTE_Y = (255, 238, 150)
GREEN, RED, PURPLE, BLUE = (32, 191, 107), (226, 64, 64), (108, 92, 231), (66, 135, 245)
WHITE = (255, 255, 255)


# ---------------------------------------------------------------- easing
def ease(u):
    """Smoothstep 0..1."""
    u = clamp(u)
    return u * u * (3 - 2 * u)


def out_back(u, s=1.6):
    """Overshoot-and-settle 0..1 (pop-in)."""
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


# ---------------------------------------------------------------- actors
def hand_at(a, t, which='front'):
    """World position of an actor's hand at time t: 'l', 'r', or 'front' (the one nearer screen-left).
    `a` is an entry of color_world.ACTORS (take CW.ACTORS[-1] right after ink_character(...))."""
    s = a['tl'].state(t, a['r'])
    J = a['rig'].joints(s, s['x'], a['ground'])
    if which in ('l', 'r'):
        return J[f'{which}_hand']
    return min((J['l_hand'], J['r_hand']), key=lambda p: p[0])


def held_hand(a, t):
    """The hand further from the actor's centre (useful for 'what is he holding out')."""
    s = a['tl'].state(t, a['r'])
    J = a['rig'].joints(s, s['x'], a['ground'])
    return max((J['l_hand'], J['r_hand']), key=lambda p: abs(p[0] - s['x']))


# ---------------------------------------------------------------- camera
def cut(t, x, y, z=1.0):
    """Hard cut: the camera jumps to (x, y, zoom z) at time t. Motion QA ignores cut frames."""
    E.cam(t, x, y, zoom=z, dur=0.001)


def push(t_arrive, x, y, z, dur):
    """Slow camera move that ARRIVES at t_arrive (starts at t_arrive - dur)."""
    E.cam(t_arrive, x, y, zoom=z, dur=dur)


# ---------------------------------------------------------------- props drawn in hands / world
def note(d, c, label, ang=0.0, scale=1.0, col=NOTE_Y, z=980):
    """A sticky note centred on c, rotated by ang (radians)."""
    if scale <= 0.02:
        return
    x, y = c
    hw, hh = 40 * scale, 30 * scale
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    shape(d, pts, col, 3.5 * scale, z)
    ftext(d, label, x, y, 15 * scale, INK)


def mug(d, hx, hy, z=970):
    """Steaming mug held at a hand point."""
    y = hy - 12
    shape(d, rrect_pts(hx - 14, y - 16, 28, 32, 6), (120, 200, 230), 3.2, z)
    shape(d, ell_pts(hx + 18, y, 8, 9, 14), None, 3, z + 1)
    for k in (-5, 5):
        stroke(d, [(hx + k, y - 24), (hx + k + 4, y - 36), (hx + k, y - 48)], 2.4, (150, 150, 150), z + 2 + k)


def phone_flat(d, x, y, face_up=True, buzz=False, t=0.0, z=31):
    """A phone lying on a surface (side view). buzz=True draws vibration ticks."""
    shape(d, rrect_pts(x - 34, y - 10, 68, 20, 5), (40, 44, 60), 3.5, z if face_up else z + 3)
    if face_up:
        stroke(d, [(x - 24, y - 4), (x + 22, y - 4)], 4, (130, 205, 255), z + 1, amp=0)
    if buzz:
        j = 2 * math.sin(t * 90)
        for k in range(3):
            for sgn in (-1, 1):
                stroke(d, [(x + sgn * (46 + k * 9) + j, y - 14 - k * 6), (x + sgn * (50 + k * 9) + j, y + 2 - k * 6)], 3, INK, z + 2 + k)


def clock_spin(d, t, t0, t1, cx, cy, rad=28, turns=3, z=530):
    """Wall clock whose hands race (time-lapse) between t0 and t1, with motion arcs."""
    u = ease((t - t0) / max(0.01, t1 - t0))
    shape(d, ell_pts(cx, cy, rad, rad, 28), (255, 250, 236), 4.2, z)
    a1, a2 = -math.pi / 2 + u * 2 * math.pi * turns, -math.pi / 2 + u * 2 * math.pi * turns * 12
    stroke(d, [(cx, cy), (cx + rad * 0.5 * math.cos(a1), cy + rad * 0.5 * math.sin(a1))], 3.6, INK, z + 1, amp=0)
    stroke(d, [(cx, cy), (cx + rad * 22 / 28 * math.cos(a2), cy + rad * 22 / 28 * math.sin(a2))], 2.6, INK, z + 2, amp=0)
    for k in range(3):
        a0 = t * 9 + k * 2.1
        arc = [(cx + rad * 38 / 28 * math.cos(a0 + i * 0.12), cy + rad * 38 / 28 * math.sin(a0 + i * 0.12)) for i in range(8)]
        stroke(d, arc, 3, INK, z + 3 + k, amp=0)


def impact(d, t, t0, cx, cy, word='', dur=0.35, col=RED, z=990):
    """Radial burst (high-five, hit, idea) with an optional comic word above it. Call every frame."""
    if not (t0 <= t < t0 + dur):
        return
    u = (t - t0) / dur
    for k in range(10):
        a = 2 * math.pi * k / 10
        r0, r1 = 26 + 40 * u, 50 + 60 * u
        stroke(d, [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
               5 * (1 - u) + 1, INK, z + k, amp=0)
    if word:
        ftext(d, word, cx, cy - 100 - 20 * u, 34, col, stroke=3, stroke_fill=WHITE)


# ---------------------------------------------------------------- screen-space (after the camera)
def ink_card(d, text, y, col, t, t0, t1, size=36):
    """Pop-in ink label card centred horizontally at y (draw function; see card() to schedule)."""
    sc = CW.pop(t, t0, t1)
    if sc <= 0.01:
        return
    w_ = (30 + len(text) * size * 0.56) * sc
    h_ = size * 2 * sc
    shape(d, rrect_pts(360 - w_ / 2, y - h_ / 2, w_, h_, 16 * sc), col, 5 * sc, 1990)
    ftext(d, text, 360, y + 2, size * sc, WHITE)


def card(t0, t1, text, y=190, col=PURPLE, size=36):
    """Schedule a pop-in card: card(S3 + 0.1, S4 - 0.15, '3 HOURS LATER...')."""
    CARDS.append(dict(kind='fn', t0=t0 - 0.1, t1=t1 + 0.15, fn=lambda d, t: ink_card(d, text, y, col, t, t0, t1, size)))


def overlay(t0, t1, fn):
    """Schedule any screen-space draw function fn(d, t) between t0 and t1."""
    CARDS.append(dict(kind='fn', t0=t0, t1=t1, fn=fn))


def wipe(t0, dur=0.32):
    """Slanted ink wipe across the screen; put the cut at t0 + dur/2."""
    def f(d, t):
        u = (t - t0) / dur
        cx = lerp(-520, 1240, ease(u))
        pts = [(cx - 330, -40), (cx + 120, -40), (cx + 330, 1320), (cx - 120, 1320)]
        shape(d, pts, INK, 0, 77, amp=3.0)
    CARDS.append(dict(kind='fn', t0=t0, t1=t0 + dur, fn=f))


def speed_lines(cx, cy, t0, t1, r0=260, r1=760, n=22):
    """Flickering manga speed lines around (cx, cy) in screen space (shock, focus, montage)."""
    def f(d, t):
        for k in range(n):
            if (k + int(t * 24)) % 3 == 0:
                continue
            a = 2 * math.pi * k / n + 0.11 * ((k * 7) % 5)
            rr = r0 + 40 * ((k + int(t * 24)) % 2)
            stroke(d, [(cx + rr * math.cos(a), cy + rr * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))], 5, INK, 60 + k, amp=0)
    CARDS.append(dict(kind='fn', t0=t0, t1=t1, fn=f))


def dim(t0, t1, col=(20, 18, 46), alpha=95, fade_in=0.5, fade_out=0.05):
    """Darken the whole frame (dread / night mood)."""
    def f(d, t):
        a = clamp((t - t0) / fade_in) * clamp((t1 - t) / fade_out)
        d.rectangle([0, 0, 720 * CW.R, 1280 * CW.R], fill=(*col, int(alpha * a)))
    CARDS.append(dict(kind='fn', t0=t0, t1=t1, fn=f))


def paper_fill(d):
    """Full-screen paper background for inserts (timer, phone close-up, diagrams)."""
    d.rectangle([0, 0, 720 * CW.R, 1280 * CW.R], fill=PAPER)
    for i in range(30):
        x, y = (i * 211) % 700 + 10, (i * 137) % 1240 + 20
        stroke(d, [(x, y), (x + 9, y + 3)], 2, (226, 210, 180), 400 + i, amp=0)


def timer_face(d, x, y, rad, label, frac, col=GREEN, sc=1.0):
    """Round timer: ring filled to frac (0..1) with a label in the middle."""
    rad *= sc
    shape(d, ell_pts(x, y, rad, rad, 40), WHITE, 6 * sc, 960)
    n = max(2, int(48 * frac))
    if frac > 0.005:
        arc = [(x + rad * 0.8 * math.cos(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1)),
                y + rad * 0.8 * math.sin(-math.pi / 2 + 2 * math.pi * frac * i / (n - 1))) for i in range(n)]
        stroke(d, arc, rad * 0.16, col, 961, amp=0, taper=1.0)
    ftext(d, label, x, y + 2, rad * 0.48, INK)


def countdown(t0, t_end, t1, x=590, y=175, rad=78, full=120, done='DING!', after='(ignored)'):
    """Corner countdown: shows full..0 seconds from t0 to t_end, then rings (`done`, then `after`) until t1."""
    def f(d, t):
        sc = out_back((t - t0) / 0.3)
        run = clamp((t - t0) / (t_end - t0))
        secs = int(round(full * (1 - run)))
        if t < t_end:
            timer_face(d, x, y, rad, f'{secs // 60}:{secs % 60:02d}', 1 - run, GREEN, sc)
        else:
            pulse = 1 + 0.08 * math.sin((t - t_end) * 18) * clamp(1 - (t - t_end) / 1.0)
            timer_face(d, x, y, rad, '0:00', 0.0, RED, pulse)
            if t < t_end + 1.2:
                ftext(d, done, x, y + 115, 34, RED, stroke=4, stroke_fill=WHITE)
            elif after:
                ftext(d, after, x, y + 115, 26, (120, 120, 120), stroke=3, stroke_fill=WHITE)
    CARDS.append(dict(kind='fn', t0=t0, t1=t1, fn=f))


def phone_insert(t_in, t_out, lines=('1 more', 'video?'), tap_at=None, x=520, y_rest=560):
    """A phone slides up into frame (screen-space close-up), shows a play button + lines, optional thumb tap."""
    def f(d, t):
        u = out_back((t - (t_in + 0.05)) / 0.3)
        v = ease((t_out - 0.05 - t) / 0.2)
        y = 1400 - (1400 - y_rest) * u * v
        shape(d, rrect_pts(x - 120, y - 210, 240, 420, 30), (40, 44, 60), 6, 1)
        shape(d, rrect_pts(x - 100, y - 176, 200, 336, 12), (130, 205, 255), 0, 2)
        d.polygon([((x - 26) * CW.R, (y - 90) * CW.R), ((x - 26) * CW.R, (y - 10) * CW.R), ((x + 40) * CW.R, (y - 50) * CW.R)], fill=WHITE)
        for i, ln in enumerate(lines):
            ftext(d, ln, x, y + 50 + 42 * i, 30, WHITE)
        if tap_at is not None and t >= tap_at:
            k = clamp((t - tap_at) / 0.12)
            shape(d, ell_pts(x + 40, y - 20 + 120 * (1 - k), 30, 36, 18), (255, 252, 244), 6, 3)
    CARDS.append(dict(kind='fn', t0=t_in, t1=t_out, fn=f))


def end_card(t0, text, col=GREEN, sub='follow for more', y=230, size=38):
    """Final takeaway card + small call to action, from t0 to the end."""
    def f(d, t):
        ink_card(d, text, y, col, t, t0, 99, size)
        sc = CW.pop(t, t0 + 0.4, 99)
        if sc > 0.01 and sub:
            ftext(d, sub, 360, y + 88, 28 * sc, INK, stroke=4, stroke_fill=WHITE)
    CARDS.append(dict(kind='fn', t0=t0, t1=99, fn=f))


# ---------------------------------------------------------------- sound-effect patterns (names: see SFXF in make.py)
def sfx(name, t, vol=0.5):
    SFX.append((name, round(t, 3), vol))


def ticking(t0, t1, gap=0.32, accel=0.82, min_gap=0.07, vol=0.35):
    """Clock ticks that speed up (time-lapse)."""
    tt = t0
    while tt < t1:
        sfx('tick', tt, vol)
        tt += gap
        gap = max(min_gap, gap * accel)


def footsteps(t0, n=4, gap=0.31, vol=0.35):
    for i in range(n):
        sfx('step' if i % 2 else 'step2', t0 + i * gap, vol)


def page_flips(times, vol=0.45):
    for i, tt in enumerate(times):
        sfx(('flip', 'flip2', 'flip3')[i % 3], tt, vol)

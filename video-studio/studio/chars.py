import math, random
from .gfx import *
P0 = {
 "stand":   dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(42, -300), rh=(52, -210)),
 "sad":     dict(head=(14, -418), neck=(4, -378), hip=(0, -205), lk=(-20, -105), lf=(-34, 0), rk=(20, -105), rf=(34, 0), le=(-30, -292), lh=(-36, -200), re=(36, -292), rh=(42, -200)),
 "look_down": dict(head=(12, -414), neck=(4, -378), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-34, -296), lh=(-4, -322), re=(42, -296), rh=(52, -206)),
 "realize": dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-28, -105), lf=(-50, 0), rk=(28, -105), rf=(50, 0), le=(-42, -300), lh=(-52, -210), re=(70, -420), rh=(34, -478)),
 "healing": dict(head=(6, -436), neck=(2, -388), hip=(0, -206), lk=(-26, -104), lf=(-48, 0), rk=(26, -106), rf=(46, 0), le=(-40, -302), lh=(-66, -226), re=(40, -300), rh=(64, -222)),
 "reach":   dict(head=(8, -430), neck=(2, -384), hip=(0, -205), lk=(-22, -105), lf=(-44, 0), rk=(26, -105), rf=(44, 0), le=(-42, -300), lh=(-52, -210), re=(70, -350), rh=(140, -345)),
 "reachL":  dict(head=(-8, -430), neck=(-2, -384), hip=(0, -205), lk=(-26, -105), lf=(-44, 0), rk=(22, -105), rf=(44, 0), le=(-70, -350), lh=(-140, -345), re=(42, -300), rh=(52, -210)),
 "pull":    dict(head=(10, -426), neck=(4, -380), hip=(0, -205), lk=(-22, -105), lf=(-44, 0), rk=(26, -105), rf=(44, 0), le=(-42, -300), lh=(-52, -210), re=(60, -300), rh=(120, -262)),
 "tugged":  dict(head=(34, -426), neck=(24, -380), hip=(0, -205), lk=(-14, -105), lf=(-50, 0), rk=(30, -105), rf=(32, 0), le=(-24, -300), lh=(-44, -215), re=(70, -322), rh=(120, -334)),
 "walkA":   dict(head=(6, -430), neck=(3, -384), hip=(0, -205), lk=(30, -108), lf=(62, -4), rk=(-20, -110), rf=(-54, 0), le=(30, -300), lh=(52, -218), re=(-28, -300), rh=(-50, -218)),
 "walkB":   dict(head=(6, -430), neck=(3, -384), hip=(0, -205), lk=(-20, -110), lf=(-54, 0), rk=(30, -108), rf=(62, -4), le=(-28, -300), lh=(-50, -218), re=(30, -300), rh=(52, -218)),
 "untie":   dict(head=(8, -420), neck=(2, -380), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-46, -296), lh=(-6, -326), re=(46, -296), rh=(14, -322)),
 "balloon": dict(head=(4, -436), neck=(0, -386), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(60, -340), rh=(86, -410)),
 "release": dict(head=(4, -438), neck=(0, -386), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(64, -372), rh=(96, -456)),
 "sit_phone": dict(head=(14, -402), neck=(4, -360), hip=(0, -185), lk=(-40, -192), lf=(-46, 0), rk=(40, -192), rf=(46, 0), le=(-40, -280), lh=(-6, -318), re=(40, -280), rh=(8, -318)),
 "lie":     dict(head=(-232, -46), neck=(-186, -34), hip=(0, -26), lk=(100, -30), lf=(205, -26), rk=(100, -34), rf=(205, -32), le=(-120, -20), lh=(-40, -18), re=(-110, -52), rh=(-40, -60)),
 "lie_look": dict(head=(-222, -74), neck=(-184, -44), hip=(0, -26), lk=(100, -30), lf=(205, -26), rk=(100, -34), rf=(205, -32), le=(-120, -20), lh=(-40, -18), re=(-130, -62), rh=(-90, -96)),
 "remember": dict(head=(14, -436), neck=(2, -386), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(48, -312), rh=(10, -340)),
 "hold_up": dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(48, -330), rh=(22, -400)),
 "point":   dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-40, -300), lh=(-20, -230), re=(80, -350), rh=(160, -390)),
 "wave":    dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(72, -400), rh=(92, -490)),
 "think":   dict(head=(6, -430), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-40, -296), lh=(10, -280), re=(44, -300), rh=(22, -392)),
 "shrug":   dict(head=(0, -428), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-80, -330), lh=(-110, -400), re=(80, -330), rh=(110, -400)),
 "cheer":   dict(head=(0, -436), neck=(0, -388), hip=(0, -205), lk=(-30, -105), lf=(-52, 0), rk=(30, -105), rf=(52, 0), le=(-70, -420), lh=(-90, -520), re=(70, -420), rh=(90, -520)),
 "facepalm": dict(head=(10, -420), neck=(2, -380), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -296), lh=(-52, -206), re=(50, -330), rh=(14, -410)),
 "slump":   dict(head=(30, -360), neck=(18, -330), hip=(0, -190), lk=(-24, -100), lf=(-40, 0), rk=(24, -100), rf=(40, 0), le=(36, -250), lh=(46, -160), re=(48, -246), rh=(60, -156)),
 "sit":     dict(head=(0, -402), neck=(0, -356), hip=(0, -185), lk=(70, -190), lf=(74, 0), rk=(84, -186), rf=(90, 0), le=(-30, -270), lh=(40, -240), re=(30, -270), rh=(80, -240)),
 "teddy":   dict(head=(0, -432), neck=(0, -385), hip=(0, -205), lk=(-22, -105), lf=(-38, 0), rk=(22, -105), rf=(38, 0), le=(-42, -300), lh=(-52, -210), re=(48, -300), rh=(84, -236)),
}
def pose(a, b=None, u=0.0):
    A = P0[a] if isinstance(a, str) else a
    if b is None: return A
    B = P0[b] if isinstance(b, str) else b; u = ease(u)
    return {k: (A[k][0] + (B[k][0] - A[k][0])*u, A[k][1] + (B[k][1] - A[k][1])*u) for k in A}
def walk(t, f=1.6):
    return pose("walkA", "walkB", 0.5 + 0.5*math.sin(t*f*math.pi*2))

def face(c, hc, k, expr, col=LINE, flip=False):
    x, y = hc; d = -1 if flip else 1
    ex = [x - 15*k, x + 15*k]; ey = y - 4*k; w = 3.6*k
    if expr in ("lonely", "missing", "sad"):
        for e in ex: c.circ((e, ey + 4*k), 4.6*k, fill=col, out=None)
        c.line([(ex[0] - 9*k, ey - 9*k), (ex[0] + 7*k, ey - 14*k)], col, w); c.line([(ex[1] - 7*k, ey - 14*k), (ex[1] + 9*k, ey - 9*k)], col, w)
        c.arc((x, y + 27*k), 10*k, 210, 330, col, w)
    elif expr == "remember":
        for e in ex: c.arc((e, ey + 2*k), 6*k, 200, 340, col, w)
        c.arc((x, y + 10*k), 9*k, 30, 150, col, w)
    elif expr == "realize":
        for e in ex: c.circ((e, ey), 7*k, out=col, w=3*k); c.circ((e, ey), 2.5*k, fill=col, out=None)
        c.ell((x - 5*k, y + 14*k, x + 5*k, y + 26*k), out=col, w=3*k)
    elif expr in ("healing", "smile"):
        for e in ex: c.circ((e, ey), 4.6*k, fill=col, out=None)
        c.arc((x, y + 8*k), 13*k, 30, 150, col, w)
    elif expr == "closed":
        for e in ex: c.arc((e, ey + 2*k), 6*k, 20, 160, col, w)
        c.arc((x, y + 8*k), 11*k, 30, 150, col, w)
    elif expr == "look":  # eyes to the side
        for e in ex: c.circ((e + 6*k*d, ey), 4.6*k, fill=col, out=None)
        c.line([(x - 7*k, y + 18*k), (x + 7*k, y + 18*k)], col, w)
    else:
        for e in ex: c.circ((e, ey), 4.6*k, fill=col, out=None)
        c.line([(x - 8*k, y + 18*k), (x + 8*k, y + 18*k)], col, w)

def joints(p, x, g, s, flip=False):
    return {k: (x + (-v[0] if flip else v[0])*s, g + v[1]*s) for k, v in p.items()}

def heart_at(P, f=0.3):
    (nx, ny), (hx, hy) = P["neck"], P["hip"]; return (nx + (hx - nx)*f, ny + (hy - ny)*f)

def fig(c, x, g, p="stand", s=1.0, col=LINE, w=12, expr="neutral", flip=False, heart_lv=None, head_r=46, hat=False, pulse=0.0, hr=None):
    if isinstance(p, str): p = P0[p]
    P = joints(p, x, g, s, flip)
    for a, b, cc in (("hip", "lk", "lf"), ("hip", "rk", "rf"), ("neck", "le", "lh"), ("neck", "re", "rh")):
        c.line([P[a], P[b], P[cc]], col, w*s)
    c.line([P["neck"], P["hip"]], col, w*s)
    if head_r != 46:
        hx, hy = P["head"]; nx, ny = P["neck"]; dx, dy = hx - nx, hy - ny; L = math.hypot(dx, dy) or 1
        P["head"] = (nx + dx/L*(head_r*s + 2*s), ny + dy/L*(head_r*s + 2*s))
    c.circ(P["head"], head_r*s, fill=None, out=col, w=w*s)
    if hat: beanie(c, P["head"], head_r*s, col, w*s)
    if expr: face(c, P["head"], s*head_r/46, expr, col, flip)
    P["heart"] = heart_at(P)
    if heart_lv is not None:
        r = (hr or 25)*s*(1 + 0.3*pulse)
        heart(c, P["heart"], r, (255, 84, 72, int(70 + 185*clamp(heart_lv))), acc=True)
    return P

def beanie(c, hc, r, col, w, broken=None):
    x, y = hc
    pts = [(x + r*1.04*math.cos(math.radians(a)), y + r*1.04*math.sin(math.radians(a))) for a in range(190, 351, 10)]
    c.poly(pts + [(x + r*1.02, y - r*0.18), (x - r*1.02, y - r*0.18)], fill=col, out=None)
    c.line([(x - r*1.12, y - r*0.16), (x + r*1.12, y - r*0.16)], col, w*1.3)
    c.circ((x, y - r*1.12), r*0.22, fill=col, out=None)

def echo_fig(c, x, g, p="stand", s=1.0, seed=1, glitch=0.15, col=(222, 222, 216), flip=False, expr="smile"):
    if isinstance(p, str): p = P0[p]
    r = random.Random(seed)
    segs = [("hip", "lk"), ("lk", "lf"), ("hip", "rk"), ("rk", "rf"), ("neck", "le"), ("le", "lh"), ("neck", "re"), ("re", "rh"), ("neck", "hip")]
    for gx, cc in (((12 + 40*glitch)*s, mix(col, (60, 60, 64), 0.55)), (0, col)):
        P = joints(p, x + gx, g, s, flip)
        for a, b in segs:
            (x0, y0), (x1, y1) = P[a], P[b]; n = 6
            for i in range(n):
                if r.random() < 0.18 + 0.45*glitch: continue
                t0, t1 = i/n, (i + 0.75)/n; off = r.uniform(-1, 1)*(4 + 30*glitch)*s
                c.line([(x0 + (x1-x0)*t0 + off, y0 + (y1-y0)*t0), (x0 + (x1-x0)*t1 + off, y0 + (y1-y0)*t1)], cc, 12*s)
        hx, hy = P["head"]
        for i in range(9):
            a0 = i*40 + r.uniform(-8, 8)
            if r.random() < 0.15 + 0.4*glitch: continue
            c.arc((hx + r.uniform(-1, 1)*(3 + 25*glitch)*s, hy), 46*s, a0, a0 + 30, cc, 12*s, n=6)
        if r.random() > glitch*0.8: beanie(c, (hx + r.uniform(-1, 1)*20*glitch*s, hy), 46*s, cc, 12*s)
    if expr and r.random() > glitch: face(c, P["head"], s, expr, col, flip)
    P["heart"] = heart_at(P)
    return P

def little_me(c, x, g, s=0.62, expr="neutral", lv=0.6, teddy=True, col=LINE):
    P = fig(c, x, g, "teddy" if teddy else "stand", s, col, 13, expr, head_r=66, heart_lv=lv, hr=26)
    if teddy:
        tx, ty = P["rh"][0] + 16*s, P["rh"][1] + 50*s
        c.ell((tx - 30*s, ty - 28*s, tx + 30*s, ty + 34*s), fill=(150, 150, 150), out=col, w=5*s)
        c.circ((tx, ty - 46*s), 24*s, fill=(150, 150, 150), out=col, w=5*s)
        for ex in (-18, 18): c.circ((tx + ex*s, ty - 66*s), 9*s, fill=(150, 150, 150), out=col, w=4*s)
    return P

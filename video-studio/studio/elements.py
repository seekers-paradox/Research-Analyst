"""Settings (backgrounds) and elements a storyboard can use. See docs/STORYBOARD.md."""
import math, random
from .gfx import *
from .chars import fig, echo_fig, pose, walk, little_me, P0, heart_at, joints
from .props import (FLOOR, room_bg, window, bedroom, blanket, void, kitchen, note, dawn_room, lab, brain, slot_machine,
                    reel_sym, lever, memframe, thought_cloud)

def pulse_since(t, t0, k=3.0): return math.exp(-max(0, t - t0)*k) if t >= t0 else 0.0
COL = {"line": LINE, "ink": INK, "accent": (255, 84, 72), "dim": (190, 190, 186)}
def colr(v, default=LINE):
    if v is None: return default
    if isinstance(v, str): return COL.get(v, default)
    return tuple(v)

# ------------------------------------------------------------------ extra settings
def office(c, t, dim=0.0):
    k = lambda col: mix(col, (18, 18, 20), dim)
    room_bg(c, k((70, 70, 76)), k((46, 46, 50)))
    window(c, 1300, 140, 1720, 470, sky=k((120, 120, 126)), frame=k((180, 180, 176)))
    for i in range(6): c.rect((1330 + i*64, 320 - (i % 3)*50, 1380 + i*64, 470), fill=k((90, 90, 96)), out=None)
    c.rect((700, 640, 1500, 670), fill=k((140, 136, 128)), out=k((190, 190, 186)), w=5, r=6)
    for x in (740, 1460): c.line([(x, 670), (x, FLOOR)], k((120, 120, 120)), 10)
    c.rect((960, 470, 1240, 630), fill=k((40, 44, 42)), out=k((190, 190, 186)), w=6, r=10)
    c.poly([(930, 630), (1270, 630), (1300, 645), (900, 645)], fill=k((160, 160, 160)))
    c.rect((1320, 590, 1380, 640), fill=k((220, 218, 210)), out=None, r=8)
    for i in range(2): c.line([(1335 + i*20 + 6*math.sin(t*2 + i), 580 - j*14) for j in range(4)], k((200, 200, 200)), 3)

def city(c, t, u=0.0):
    c.fill(mix((24, 24, 30), (90, 90, 100), u)); r = random.Random(5)
    for i in range(14):
        x0 = i*150 - 60; h = r.randint(220, 560)
        c.rect((x0, FLOOR - h, x0 + 140, FLOOR), fill=mix((40, 40, 46), (70, 70, 76), r.random()*0.5), out=None)
        for wy in range(FLOOR - h + 30, FLOOR - 40, 60):
            for wx in range(x0 + 20, x0 + 120, 40):
                if r.random() < 0.35: c.rect((wx, wy, wx + 18, wy + 26), fill=(200, 196, 170), out=None)
    c.rect((-2000, FLOOR, 6000, 3000), fill=(30, 30, 34), out=None)

def casino(c, t, spot=1060):
    void(c, spot, base=(30, 28, 30)); r = random.Random(7)
    for i in range(60):
        sx, sy = r.uniform(0, 1920), r.uniform(0, 700); tw = 0.5 + 0.5*math.sin(t*3 + i)
        c.circ((sx, sy), 3 + 2*tw, fill=mix((30, 28, 30), (160, 156, 140), tw*0.6), out=None)

SETTING_BG = {"bedroom": (44, 44, 50), "void": (26, 26, 30), "kitchen": (92, 92, 96), "lab": (40, 40, 46), "casino": (30, 28, 30),
              "dawn": (90, 90, 90), "office": (70, 70, 76), "city": (24, 24, 30), "dark": (20, 20, 22)}

def draw_setting(c, sc, t, ctx):
    s = sc.d.get("setting", "void"); p = sc.d.get("setting_opts", {})
    ctx["bgc"] = SETTING_BG.get(s, (26, 26, 30))
    if s == "bedroom":
        bedroom(c, t, sc.step(p.get("clock"), t, "3:07"), sc.num(p.get("phone_light"), t, 0), shake=sc.num(p.get("shake"), t, 0), phone=p.get("phone", True))
    elif s == "void":
        base = tuple(p.get("base", (26, 26, 30))); ctx["bgc"] = base
        void(c, sc.num(p.get("spot", 960), t, 960), lit=sc.num(p.get("lit"), t, 1.0), base=base)
    elif s == "kitchen":
        d = sc.num(p.get("dim"), t, 0); kitchen(c, t, d); ctx["bgc"] = mix((92, 92, 96), (18, 18, 20), d)
    elif s == "lab": lab(c)
    elif s == "casino": casino(c, t, sc.num(p.get("spot", 1060), t, 1060))
    elif s == "dawn": dawn_room(c, sc.num(p.get("light", [[0, 0.15], ["end", 1.0]]), t, 0.5))
    elif s == "office":
        d = sc.num(p.get("dim"), t, 0); office(c, t, d); ctx["bgc"] = mix((70, 70, 76), (18, 18, 20), d)
    elif s == "city": city(c, t, sc.num(p.get("light"), t, 0))
    else: c.fill(tuple(p.get("color", (20, 20, 22))))

# ------------------------------------------------------------------ elements
def el_figure(c, sc, e, t, ctx):
    x = sc.num(e.get("x", 960), t, 960); g = e.get("y", FLOOR); s = e.get("scale", 1.0)
    moving = False
    if "walk" in e:
        kf = e["walk"]; x = sc.num(kf, t, x)
        t0, t1 = sc.T(kf[0][0]), sc.T(kf[-1][0]); moving = t0 < t < t1
    prev, cur, u = sc.step_blend(e.get("pose"), t, "stand")
    p = walk(t, e.get("walk_speed", 1.1)) if moving else pose(prev, cur, u)
    if "grab" in e and e["grab"] in ctx:  # attach right hand to a handle (e.g. slot lever)
        hx, hy = ctx[e["grab"]]; p = dict(p); flip = sc.step(e.get("flip"), t, False)
        nx, ny = p["neck"]; rx = (hx - x)/s*(-1 if flip else 1)
        p["rh"] = (rx, (hy - g)/s); p["re"] = ((rx + nx)/2 + 10, ((hy - g)/s + ny)/2 + 40)
    expr = sc.step(e.get("expr"), t, "neutral"); flip = sc.step(e.get("flip"), t, False)
    kind = e.get("kind", "hero")
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    fade = sc.num(e.get("fade"), t, 0.0)
    if e.get("flicker_in") is not None and t < sc.T(e["flicker_in"]) + 0.8 and int(t*30) % 2: return
    col = mix(colr(e.get("color")), ctx["bgc"], fade)
    hv = e.get("heart", 0.6 if kind == "hero" else None)
    lv = None
    if isinstance(hv, str):
        lv = 0.35 + 0.5*abs(math.sin(t*5.1)*math.sin(t*1.7 + 0.4)) if hv == "flicker" else 0.6 + 0.4*abs(math.sin(t*4))
    elif hv is not None: lv = sc.num(hv, t, 0.6)
    pl = sum(pulse_since(t, sc.T(pt), 3) for pt in e.get("pulses", []))
    if lv is not None: lv = clamp(lv + 0.6*pl)
    if fade > 0.5 and lv is not None: lv *= (1 - fade)
    if kind == "echo":
        P = echo_fig(c, x, g, p, s, seed=int(t*12), glitch=sc.num(e.get("glitch"), t, 0.15), col=mix((222, 222, 216), ctx["bgc"], fade), flip=flip, expr=expr if expr != "neutral" else "smile")
    elif kind == "little":
        P = little_me(c, x, g, 0.62*s, expr, lv=lv if lv is not None else 0.6, teddy=e.get("teddy", True), col=col)
    else:
        P = fig(c, x, g, p, s, col, e.get("width", 12), expr, flip, heart_lv=lv, hat=e.get("hat", kind == "ex"), pulse=pl)
    if e.get("hold") == "phone":
        hx, hy = P["rh"]; c.rect((hx - 22, hy - 30, hx + 20, hy + 10), fill=(250, 248, 240), out=(150, 150, 150), w=3, r=5)
    elif e.get("hold") == "mug":
        hx, hy = P["rh"]; c.rect((hx - 4, hy - 40, hx + 40, hy + 6), fill=(220, 218, 210), out=(240, 240, 236), w=3, r=6)
    if e.get("glow"):
        pass
    ctx["fig:" + e["id"]] = P["heart"]; ctx["hand:" + e["id"]] = P["rh"]; ctx["lhand:" + e["id"]] = P["lh"]; ctx["head:" + e["id"]] = P["head"]

def point(ref, ctx, sc, t):
    if isinstance(ref, str): return ctx.get(ref)
    if isinstance(ref, list) and ref and isinstance(ref[0], list): return tuple(sc.num(ref, t, 0))  # unlikely
    return tuple(ref)

def el_string(c, sc, e, t, ctx):
    a = point(e["from_pt"], ctx, sc, t); b = point(e["to_pt"], ctx, sc, t)
    if a is None or b is None: return
    gr = 1.0
    if "grow" in e: gr = prog(t, sc.T(e["grow"][0]), sc.T(e["grow"][1]))
    if gr <= 0: return
    tug = 0.0
    if e.get("tug"):
        t0 = sc.T(e["tug"]) if not isinstance(e["tug"], bool) else 0
        if t > t0: tug = max(0.0, math.sin((t - t0)*2.6))**3
    yank = sum(pulse_since(t, sc.T(y), 2.5) for y in e.get("yanks", []))
    lvl = sc.num(e.get("level"), t, 0.7)
    string(c, a, b, sag=e.get("sag", 60) - 40*tug - 50*yank, t=t, wob=0.3*e.get("wobble", 0) + yank, level=clamp(lvl + 0.3*tug), w=e.get("width", 4), grow=gr)
    ctx["tug:" + e.get("id", "s")] = tug

def el_memory(c, sc, e, t, ctx):
    ap = sc.T(e.get("appear", e.get("from", 0))); u = eout(prog(t, ap, ap + 0.7))
    if u <= 0: return
    x, y = e["at"]; w, h = e.get("size", [300, 210])
    if "origin" in e:
        ox, oy = e["origin"]; x, y = ox + (x - ox)*u, oy + (y - oy)*u
    sc_ = 0.1 + 0.9*u
    if "moves" in e:
        for mv in e["moves"]:
            mu = ease(prog(t, sc.T(mv["at"]), sc.T(mv["at"]) + mv.get("dur", 0.7)))
            if mu > 0: x, y, sc_ = x + (mv["to"][0] - x)*mu, y + (mv["to"][1] - y)*mu, sc_ + (mv.get("scale", sc_) - sc_)*mu
    fade = prog(t, sc.T(e["fade"][0]), sc.T(e["fade"][1])) if "fade" in e else e.get("gray", 0.0)
    gone = prog(t, sc.T(e["gone"][0]), sc.T(e["gone"][1])) if "gone" in e else 0.0
    if e.get("flicker") and t > sc.T(e["flicker"][0]) and t < sc.T(e["flicker"][1]):
        fade = max(fade, 0.25 + 0.5*random.Random(int(t*15)).random())
    if gone >= 1: return
    shake = math.sin(t*80)*10*(1 - prog(t, ap, ap + 0.5)) if e.get("slam") else 0
    memframe(c, x + shake, y, w*sc_, h*sc_, e["kind"], t, fade, ctx["bgc"], gone=gone)
    ctx["mem:" + e.get("id", e["kind"])] = (x, y + h*sc_/2)

def el_text(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    al = eout(prog(t, a, a + 0.35))*(1 - prog(t, b - 0.3, b))
    style = e.get("style", "hand"); name = {"hand": "Caveat", "big": "Anton", "body": "NotoSans"}[style]
    col = mix(ctx["bgc"], colr(e.get("color"), INK if style == "hand" and ctx["bgc"][0] > 80 else LINE), al)
    x, y = e["at"]
    if e.get("ui"): c.ui(True)
    if e.get("glow"): col = (255, 84, 72, int(255*al))
    c.text((x, y + (1 - al)*20), e["text"], name, e.get("size", 80), col, anchor=e.get("anchor", "mm"), acc=bool(e.get("glow")))
    if "strike" in e:
        sw = prog(t, sc.T(e["strike"]), sc.T(e["strike"]) + 0.3)
        if sw > 0:
            f = font(name, e.get("size", 80)); wdt = f.getlength(e["text"])
            c.line([(x - wdt/2 - 10, y + 6), (x - wdt/2 - 10 + (wdt + 20)*sw, y - 4)], (255, 84, 72, int(255*al)), 9, acc=True)
    c.ui(False)

def el_label(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    al = eout(prog(t, a, a + 0.4))*(1 - prog(t, b - 0.4, b))
    if al <= 0: return
    y = e.get("y", 78); sub = e.get("sub"); c.ui(True)
    c.rect((400, y - 46, 1520, y + (64 if sub else 40)), fill=mix((30, 30, 34), (14, 14, 16), al), out=mix((30, 30, 34), (150, 150, 150), al), w=3, r=16)
    c.text((960, y - 4), e["title"], "Anton", 50, mix((30, 30, 34), LINE, al))
    if sub: c.text((960, y + 40), sub, "NotoSans", 26, mix((30, 30, 34), (200, 200, 196), al))
    c.ui(False)

def el_checklist(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    cu = prog(t, a, a + 0.5)*(1 - prog(t, b - 0.4, b))
    if cu <= 0: return
    x, y = e.get("at", [380, 270]); w, h = e.get("size", [560, 330])
    if e.get("bubble_from"):
        bx, by = point(e["bubble_from"], ctx, sc, t) or (x + 260, y + 300)
        for i, f in enumerate((0.25, 0.55)): c.circ((bx + (x - bx)*f, by - 60 + (y + h*0.4 - by + 60)*f), (10 + 6*i)*cu, fill=(220, 218, 210), out=None)
    thought_cloud(c, x, y, w, h, u=cu)
    if cu > 0.8:
        n = len(e["items"])
        for i, txt in enumerate(e["items"]):
            yy = y - (n - 1)*38 + i*76; xx = x - w*0.34
            c.rect((xx, yy - 22, xx + 44, yy + 22), fill=None, out=INK, w=5, r=6)
            c.text((xx + 70, yy), txt, "Caveat", 56, INK, anchor="lm")
            ticks = e.get("ticks", [])
            if i < len(ticks) and t > sc.T(ticks[i]): c.line([(xx + 6, yy), (xx + 20, yy + 16), (xx + 48, yy - 26)], (40, 120, 60), 7)

def el_brain(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    x, y = e.get("at", [1330, 460]); s = e.get("scale", 0.95); col = colr(e.get("color"), (200, 230, 210))
    dr = e.get("draw", [e.get("from", 0), (e.get("from", 0) if isinstance(e.get("from", 0), (int, float)) else 0) + 3])
    u = prog(t, sc.T(dr[0]), sc.T(dr[1]))
    brain(c, x, y, u, col, s=s)
    for r in e.get("regions", []):
        tw = sc.T(r["at"])
        if t > tw:
            al = eout(prog(t, tw, tw + 0.3)); pz = 0.5 + 0.5*math.sin(t*6)
            rx, ry = x + r.get("dx", 0)*s, y + r.get("dy", 0)*s
            c.circ((rx, ry), r.get("r", 30)*al*(1 + 0.15*pz), fill=(255, 84, 72, int(150 + 100*pz)), out=None, acc=True)
            if r.get("label_at"):
                c.line([(rx, ry), tuple(r["label_at"])], col, 2)
                c.text(tuple(r["label_at"]), r["name"].upper(), "NotoSans", 30, col, stroke=4, scol=(26, 30, 28))
    if e.get("header"): c.text((x + 20, y - 230*s), e["header"], "NotoSans", 30, col)
    if e.get("cite"): c.text((x + 20, y + 170*s), e["cite"], "NotoSans", 22, mix(col, (26, 30, 28), 0.3))

def el_phone(c, sc, e, t, ctx):
    a = sc.T(e.get("from", 0)); b = sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    u = eout(prog(t, a, a + 0.7)); px, py = e.get("at", [1400, 520]); px += (1 - u)*800
    c.rect((px - 210, py - 380, px + 210, py + 380), fill=(20, 20, 22), out=(170, 170, 170), w=8, r=46)
    c.rect((px - 186, py - 340, px + 186, py + 340), fill=(226, 224, 216), out=None, r=26)
    c.circ((px - 140, py - 290), 28, fill=(150, 150, 150), out=None)
    c.rect((px - 100, py - 302, px + 40, py - 290), fill=(150, 150, 150), out=None, r=6); c.rect((px - 100, py - 280, px - 10, py - 270), fill=(180, 180, 180), out=None, r=5)
    c.rect((px - 170, py - 240, px + 170, py + 120), fill=(60, 60, 64), out=None, r=8)
    ph = prog(t, sc.T(e.get("photo_at", a + 1.2)), sc.T(e.get("photo_at", a + 1.2)) + 0.8)
    content = e.get("content", "echo")
    if ph <= 0 or content == "feed":
        for i in range(4): c.rect((px - 150, py - 210 + i*80, px + 150 - (i % 2)*80, py - 180 + i*80), fill=(90, 90, 94), out=None, r=8)
    elif content == "echo": echo_fig(c, px, py + 100, "stand", 0.62, seed=int(t*10), glitch=0.12 + 0.5*(1 - ph))
    elif content == "text":
        for i, ln in enumerate(e.get("lines", [])): c.text((px, py - 180 + i*60), ln, "NotoSans", 34, (230, 228, 220))
    heart(c, (px - 140, py + 170), 18, None, acc=False, out=(120, 120, 120), w=4)
    for i in range(3): c.rect((px - 170, py + 210 + i*34, px + 170 - i*90, py + 226 + i*34), fill=(170, 170, 170), out=None, r=6)
    if "thumb_at" in e and t > sc.T(e["thumb_at"]):
        k = eout(prog(t, sc.T(e["thumb_at"]), sc.T(e["thumb_at"]) + 0.6)); bob = math.sin(t*2.2)*14
        tx, ty = px + 60, py + 40 + bob + (1 - k)*300
        c.line([(tx + 260, ty + 420), (tx + 40, ty + 60), (tx, ty)], (200, 196, 186), 70); c.circ((tx, ty), 34, fill=(216, 212, 202), out=None)
    ctx["static"] = max(ctx.get("static", 0), 0.5*(1 - ph) if 0 < ph < 1 else 0)

def el_bubble(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    al = eout(prog(t, a, a + 0.3)); x, y = e["at"]; w = e.get("w", 410)
    bg = ctx["bgc"]; fill = mix(bg, (226, 224, 216), al)
    c.rect((x - w/2, y - 45 + (1 - al)*30, x + w/2, y + 45 + (1 - al)*30), fill=fill, out=None, r=18)
    c.poly([(x - 25, y + 45), (x + 5, y + 45), (x - 5, y + 85)], fill=fill)
    c.text((x, y + (1 - al)*30), sc.step(e["text"], t, "") if isinstance(e["text"], list) else e["text"], "NotoSans", e.get("size", 28), mix(bg, INK, al))

def el_slot(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    x, y = e.get("at", [960, 470]); slot_machine(c, x, y, lights=1, t=t)
    pulls = [(sc.T(p["at"]), p["result"]) for p in e.get("pulls", [])]
    ri = sum(1 for p, _ in pulls if t >= p); pu = 0
    for p, _ in pulls:
        if p <= t < p + 0.75: pu = eout(prog(t, p, p + 0.2))*(1 - prog(t, p + 0.25, p + 0.75))
    start = e.get("start", "HXH")
    for i in range(3):
        cx = x - 125 + i*124
        if ri > 0 and t < pulls[ri - 1][0] + 0.7 + 0.35*i: sym = "spin"
        else: sym = (pulls[ri - 1][1] if ri else start)[i]
        win = ri > 0 and pulls[ri - 1][1] == "HHH" and t > pulls[ri - 1][0] + 1.4
        reel_sym(c, cx, y - 60, {"-": "blank"}.get(sym, sym), 1.0 if win else 0.6)
    ctx["handle:" + e.get("id", "slot")] = lever(c, x + 230, y - 50, pu)

def el_cycle(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if not (a <= t < b): return
    (cx, cy), R = e.get("at", [900, 470]), e.get("r", 230); al = eout(prog(t, a, a + 0.6))
    c.arc((cx, cy), R*al, 200, 340, (180, 180, 176), 8); c.arc((cx, cy), R*al, 20, 160, (180, 180, 176), 8)
    for ang in (340, 160):
        px, py = cx + R*al*math.cos(math.radians(ang)), cy + R*al*math.sin(math.radians(ang)); d = 1 if ang == 340 else -1
        c.poly([(px, py), (px - 30*d, py - 22*d), (px - 6*d, py - 34*d)], fill=(180, 180, 176))
    L, Rt = e.get("left", "HURT"), e.get("right", "AFFECTION")
    c.circ((cx - R*al, cy), 80*al, fill=(60, 60, 64), out=(180, 180, 176), w=5); c.text((cx - R*al, cy), L, "Anton", 40*al*min(1, 6/len(L)) + 1, LINE)
    c.circ((cx + R*al, cy), 80*al, fill=(60, 60, 64), out=(180, 180, 176), w=5)
    heart(c, (cx + R*al, cy - 18), 26*al + 1, (255, 84, 72, 230)); c.text((cx + R*al, cy + 38), Rt, "Anton", 26*al*min(1, 9/len(Rt)) + 1, LINE)
    sp = e.get("speed", 1.5); ang = (t - a)*sp*math.pi + math.pi
    dot = (cx + R*al*math.cos(ang), cy + R*al*math.sin(ang)); c.circ(dot, 16, fill=(255, 120, 100, 255), out=None, acc=True)
    ctx["dot:" + e.get("id", "cycle")] = dot

def el_balloon(c, sc, e, t, ctx):
    a = sc.T(e.get("from", 0)); hand = ctx.get("hand:" + e["holder"])
    if t < a or hand is None: return
    bu = eout(prog(t, a, a + 1.2)); rel = sc.T(e["release"]) if "release" in e else 1e9
    if t < rel: bx, by = hand[0] + 70, hand[1] - 280 - 10*math.sin(t*1.5)
    else: age = t - rel; bx, by = hand[0] + 70 + 30*math.sin(age*1.4) + age*30, hand[1] - 280 - 70*age**1.5
    end = hand if t < rel + 0.3 else (bx + 10, by + 260)
    string(c, end, (bx, by + 78*bu), sag=10, t=t, level=0.8)
    c.ell((bx - 62*bu, by - 78*bu, bx + 62*bu, by + 78*bu), fill=(255, 84, 72, 255), out=None, acc=True)
    c.poly([(bx - 10*bu, by + 76*bu), (bx + 10*bu, by + 76*bu), (bx, by + 92*bu)], fill=(255, 84, 72, 255), acc=True)
    c.arc((bx - 20*bu, by - 22*bu), 34*bu, 200, 260, (255, 220, 210, 255), 7, acc=True)

def el_film(c, sc, e, t, ctx):
    a = sc.T(e.get("from", 0)); ru = ease(prog(t, a, a + 1.0))
    if ru <= 0: return
    y = e.get("y", 345); kinds = e.get("kinds", ["dance", "laugh", "umbrella"])
    c.rect((-100, y - 190*ru, 2100, y + 190*ru), fill=(16, 16, 18), out=None); off = (t - a)*130
    for row in (-1, 1):
        for i in range(40):
            hx = (i*64 - off) % 2240 - 120
            c.rect((hx, y + row*160*ru - 14, hx + 32, y + row*160*ru + 14), fill=(200, 200, 196), out=None, r=5)
    if ru >= 0.6:
        for i in range(8):
            tx = (260 + i*400 - off) % 3200 - 300
            memframe(c, tx, y, 300*ru, 210*ru, kinds[i % len(kinds)], t, 0, ctx["bgc"])

def el_notes(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end"))
    x, y = e.get("at", [1120, 580])
    for i in range(80):
        bt = a + i*0.55; age = t - bt
        if 0 < age < 3.2 and bt < b:
            note(c, x + 50*math.sin(age*2 + i) + (i % 3)*30, y - age*110, 0.9, mix(ctx["bgc"], (240, 240, 236), 1 - age/3.2))

def el_fx(c, sc, e, t, ctx):
    for k in ("static", "glitch"):
        if k in e: ctx[k] = max(ctx.get(k, 0), sc.num(e[k], t, 0))

def el_heart_icon(c, sc, e, t, ctx):
    a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
    if a <= t < b:
        al = eout(prog(t, a, a + 0.4)); beat = pulse_since(t % 1.1, 0, 5)
        heart(c, tuple(e.get("at", [960, 760])), e.get("size", 44)*(1 + 0.18*beat)*al + 1, (255, 84, 72, int(255*al)))

ELEMENTS = {"figure": el_figure, "string": el_string, "memory": el_memory, "text": el_text, "label": el_label, "checklist": el_checklist,
            "brain": el_brain, "phone": el_phone, "bubble": el_bubble, "slot": el_slot, "cycle": el_cycle, "balloon": el_balloon,
            "film": el_film, "notes": el_notes, "fx": el_fx, "heart": el_heart_icon}

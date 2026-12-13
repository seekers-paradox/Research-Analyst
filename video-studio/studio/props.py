import math, random
from .gfx import *
from .chars import fig, echo_fig, pose, little_me

FLOOR = 900
def room_bg(c, wall=(48, 48, 54), floor=(34, 34, 38), fy=FLOOR):
    c.fill(wall); c.rect((-2000, fy, 6000, 3000), fill=floor, out=None); c.line([(-2000, fy), (6000, fy)], mix(wall, LINE, 0.25), 4)

def window(c, x0, y0, x1, y1, sky=(70, 70, 78), frame=(130, 130, 130), moon=None, sun=None):
    c.rect((x0, y0, x1, y1), fill=sky, out=frame, w=10)
    if moon: c.circ(moon, 44, fill=(225, 222, 210), out=None); c.circ((moon[0] + 20, moon[1] - 10), 40, fill=sky, out=None)
    if sun: c.circ(sun[:2], sun[2], fill=(250, 246, 230), out=None)
    c.line([((x0 + x1)/2, y0), ((x0 + x1)/2, y1)], frame, 8); c.line([(x0, (y0 + y1)/2), (x1, (y0 + y1)/2)], frame, 8)

def bedroom(c, t, clock="3:07", phone_on=0.0, shake=0.0, phone=True):
    room_bg(c, (44, 44, 50), (30, 30, 34))
    window(c, 240, 170, 560, 470, moon=(470, 250))
    c.poly([(240, 470), (560, 470), (760, FLOOR), (420, FLOOR)], fill=(52, 52, 58))  # moonlight on wall/floor
    c.rect((700, 700, 1500, 780), fill=(90, 90, 94), out=(150, 150, 150), w=6, r=10)  # mattress
    c.rect((690, 560, 720, FLOOR), fill=(70, 70, 74), out=(150, 150, 150), w=5)  # headboard
    c.rect((1490, 680, 1510, FLOOR), fill=(70, 70, 74), out=(150, 150, 150), w=5)
    c.rect((720, 650, 880, 705), fill=(170, 170, 172), out=(200, 200, 200), w=5, r=24)  # pillow
    # nightstand
    c.rect((1560, 760, 1740, FLOOR), fill=(66, 66, 70), out=(140, 140, 140), w=6, r=6); c.line([(1580, 830), (1720, 830)], (140, 140, 140), 4)
    c.rect((1600, 700, 1700, 758), fill=(30, 30, 32), out=(140, 140, 140), w=5, r=8)
    c.text((1650, 729), clock, "Anton", 34, (230, 226, 210))
    ox = math.sin(t*90)*4*shake
    if not phone: return
    if phone_on > 0:
        c.ell((1640 + ox - 90*phone_on, 744, 1640 + ox + 90*phone_on, 768), fill=mix((66, 66, 70), (150, 150, 146), phone_on*0.7), out=None)
    c.rect((1615 + ox, 748, 1690 + ox, 760), fill=mix((20, 20, 22), (250, 250, 240), phone_on), out=(150, 150, 150), w=3, r=3)

def blanket(c, x):
    pts = [(x - 70, 712), (x + 60, 690), (x + 240, 700), (x + 470, 696), (x + 480, 780), (x - 80, 780)]
    c.poly(pts, fill=(118, 118, 122), out=(180, 180, 180), w=6)
    for i in range(3): c.line([(x + 40 + i*130, 708), (x + 80 + i*130, 770)], (100, 100, 104), 4)

def void(c, sx=960, fy=FLOOR, lit=1.0, base=(26, 26, 30)):
    c.fill(base); c.rect((-3000, fy, 8000, 3000), fill=mix(base, (0, 0, 0), 0.2), out=None)
    if lit > 0:
        c.poly([(sx - 70, -200), (sx + 70, -200), (sx + 300, fy), (sx - 300, fy)], fill=mix(base, (70, 70, 74), 0.55*lit))
        c.ell((sx - 300, fy - 40, sx + 300, fy + 40), fill=mix(base, (96, 96, 100), 0.75*lit), out=None)

def kitchen(c, t, dim=0.0):
    k = lambda col: mix(col, (18, 18, 20), dim)
    room_bg(c, k((92, 92, 96)), k((60, 60, 64)))
    window(c, 1260, 170, 1700, 500, sky=k((180, 180, 178)), frame=k((220, 220, 216)), sun=(1600, 260, 50))
    c.rect((860, 720, 1760, FLOOR), fill=k((112, 112, 116)), out=k((170, 170, 170)), w=6)
    c.rect((840, 700, 1780, 730), fill=k((150, 150, 152)), out=k((190, 190, 190)), w=5, r=6)
    for x in (1060, 1360, 1660): c.line([(x, 750), (x, 880)], k((90, 90, 94)), 4); c.circ((x - 30, 815), 6, fill=k((180, 180, 180)), out=None)
    # radio
    c.rect((1010, 590, 1250, 700), fill=k((140, 136, 128)), out=k((210, 210, 206)), w=6, r=24)
    c.circ((1070, 645), 34, fill=k((90, 90, 92)), out=k((200, 200, 200)), w=4)
    for i in range(5): c.line([(1050, 625 + i*10), (1090, 625 + i*10)], k((150, 150, 150)), 3)
    c.rect((1130, 615, 1230, 650), fill=k((230, 226, 210)), out=None, r=6); c.line([(1150 + (t*20) % 60, 615), (1150 + (t*20) % 60, 650)], k((60, 60, 60)), 3)
    for i, x in enumerate((1150, 1205)): c.circ((x, 675), 10, fill=k((70, 70, 70)), out=None)
    c.line([(1200, 590), (1270, 470)], k((200, 200, 200)), 4)
    # mug
    c.rect((1450, 640, 1510, 700), fill=k((220, 218, 210)), out=k((240, 240, 236)), w=4, r=8); c.arc((1515, 668), 18, -80, 80, k((240, 240, 236)), 5)
    for i in range(2):
        ph = t*1.5 + i*1.7
        c.line([(1470 + i*22 + 8*math.sin(ph + j*0.9), 625 - j*16) for j in range(5)], k((200, 200, 200)), 3)

def note(c, x, y, s=1.0, col=LINE):
    c.ell((x - 14*s, y - 10*s, x + 10*s, y + 10*s), fill=col, out=None); c.line([(x + 8*s, y), (x + 8*s, y - 48*s), (x + 28*s, y - 38*s)], col, 5*s)

def dawn_room(c, u):
    room_bg(c, mix((52, 52, 58), (120, 118, 112), u), mix((36, 36, 40), (80, 78, 74), u))
    window(c, 1160, 150, 1700, 560, sky=mix((80, 80, 88), (230, 226, 210), u), frame=(210, 210, 206), sun=(1430, 520 - 230*u, 70))
    c.poly([(1160, 560), (1700, 560), (1540, FLOOR), (900, FLOOR)], fill=mix((52, 52, 58), (150, 146, 138), u))

def lab(c):
    c.fill((40, 40, 46)); c.rect((-1000, FLOOR, 4000, 3000), fill=(28, 28, 32), out=None)
    c.rect((880, 760, 1820, 790), fill=(100, 100, 104), out=(160, 160, 160), w=5); c.line([(940, 790), (940, FLOOR)], (120, 120, 120), 10); c.line([(1760, 790), (1760, FLOOR)], (120, 120, 120), 10)
    c.rect((960, 150, 1740, 740), fill=(120, 112, 100), out=(190, 190, 186), w=8, r=40)
    c.rect((1000, 190, 1700, 650), fill=(26, 30, 28), out=(80, 80, 80), w=6, r=30)
    for i, x in enumerate((1080, 1160)): c.circ((x, 695), 16, fill=(160, 160, 160), out=None)
    for i in range(6): c.line([(1500, 682 + i*8), (1660, 682 + i*8)], (80, 80, 80), 3)

def brain_pts(cx, cy, s=1.0):
    pts = []
    for i in range(73):
        a = math.radians(180 - i*5 + 0)
        rx, ry = 250*s, 175*s
        bump = 1 + 0.035*math.sin(i*1.05)
        y = cy - ry*math.sin(a)*bump
        if math.sin(a) < 0: y = cy - ry*0.55*math.sin(a)
        pts.append((cx + rx*math.cos(a)*bump, y))
    return pts

def brain(c, cx, cy, u=1.0, col=(200, 230, 210), s=1.0):
    pts = brain_pts(cx, cy, s); n = max(2, int(len(pts)*u))
    c.line(pts[:n], col, 6)
    if u > 0.6:
        k = (u - 0.6)/0.4
        for j, (ox, oy, L) in enumerate(((-120, -80, 140), (20, -110, 160), (-60, -10, 200), (90, -30, 120))):
            seg = [(cx + (ox + i*L/10)*s, cy + (oy + 12*math.sin(i*1.4 + j))*s) for i in range(int(11*k))]
            if len(seg) > 1: c.line(seg, mix((26, 30, 28), col, 0.6), 4)
        c.ell((cx + 120*s, cy + 60*s, cx + 220*s, cy + 120*s), out=mix((26, 30, 28), col, k), w=5)
        c.line([(cx + 60*s, cy + 80*s), (cx + 80*s, cy + 170*s)], mix((26, 30, 28), col, k), 18*s)

def slot_machine(c, x, y, lights=0.0, t=0.0):
    c.rect((x - 230, y - 300, x + 230, y + 330), fill=(110, 104, 96), out=(200, 200, 196), w=8, r=30)
    c.rect((x - 200, y - 380, x + 200, y - 300), fill=(70, 66, 62), out=(200, 200, 196), w=6, r=20)
    for i in range(12):
        lx = x - 180 + i*32.7; on = (int(t*8) + i) % 3 == 0 and lights > 0
        c.circ((lx, y - 395), 8, fill=(250, 246, 220) if on else (100, 100, 100), out=None)
    c.rect((x - 190, y - 160, x + 190, y + 40), fill=(30, 30, 32), out=(220, 220, 216), w=6, r=12)
    for i in range(3): c.rect((x - 180 + i*124, y - 150, x - 70 + i*124, y + 30), fill=(232, 230, 222), out=None, r=6)
    c.rect((x - 150, y + 120, x + 150, y + 220), fill=(80, 76, 72), out=(180, 180, 180), w=5, r=10)
    c.rect((x - 100, y + 240, x + 100, y + 270), fill=(30, 30, 30), out=None, r=8)

def reel_sym(c, cx, cy, sym, lv=1.0):
    if sym == "X": c.line([(cx - 30, cy - 30), (cx + 30, cy + 30)], INK, 14); c.line([(cx - 30, cy + 30), (cx + 30, cy - 30)], INK, 14)
    elif sym == "H": heart(c, (cx, cy), 40, (255, 70, 60, int(120 + 135*lv)), acc=True); heart(c, (cx, cy), 40, (90, 90, 90), acc=False)
    elif sym == "spin":
        for i in range(6): c.line([(cx - 40, cy - 70 + i*28), (cx + 40, cy - 70 + i*28)], (150, 150, 150), 6)

def lever(c, x, y, u):  # u 0 up .. 1 down
    hx, hy = x + 70 - 14*u, y - 40 + 180*u
    c.rect((x, y + 120, x + 50, y + 180), fill=(150, 150, 150), out=(200, 200, 200), w=4, r=8)
    c.line([(x + 40, y + 150), (hx, hy)], (200, 200, 196), 12); c.circ((hx, hy), 26, fill=(220, 218, 210), out=(250, 250, 250), w=4)
    return (hx, hy)

# ---------- memory frames ----------
def memframe(c, cx, cy, w, h, kind, t=0.0, fade=0.0, bgc=(40, 40, 44), hl=0.9, gone=0.0):
    if w < 6 or h < 6: return
    paper = mix((214, 210, 198), (128, 128, 128), fade); ink = mix((40, 40, 44), (150, 150, 150), fade)
    if kind == "door": paper = mix((96, 96, 100), (128, 128, 128), fade)
    if gone > 0: paper = mix(paper, bgc, gone); ink = mix(ink, bgc, gone)
    frame = mix(mix((246, 244, 236), (150, 150, 150), fade), bgc, gone)
    c.rect((cx - w/2 - 14, cy - h/2 - 14, cx + w/2 + 14, cy + h/2 + 40), fill=frame, out=None, r=6)
    c.rect((cx - w/2, cy - h/2, cx + w/2, cy + h/2), fill=paper, out=None)
    s = h/760; g = cy + h*0.4
    lv = None if (fade > 0.3 or gone > 0.3) else hl
    if kind == "dance":
        a = fig(c, cx - 70*s*2.2, g, "reach", s*1.0, ink, 12, "smile", heart_lv=lv)
        fig(c, cx + 70*s*2.2, g, "reachL", s*1.0, ink, 12, "smile", hat=True)
        for i in range(3):
            ph = (t*0.6 + i/3) % 1
            if gone < 0.5 and fade < 0.5: heart(c, (cx - 60 + i*60, cy - h*0.25 - ph*40), 12, (255, 90, 80, int(220*(1 - ph))), acc=True)
    elif kind == "laugh":
        fig(c, cx - 60*s*2.2, g, "healing", s*1.0, ink, 12, "closed", heart_lv=lv)
        fig(c, cx + 60*s*2.2, g, "realize", s*1.0, ink, 12, "closed", hat=True)
        c.text((cx + w*0.3, cy - h*0.3), "ha ha", "Caveat", h*0.13, ink)
    elif kind == "umbrella":
        r = random.Random(3)
        for _ in range(16):
            rx, ry = cx + r.uniform(-w/2 + 10, w/2 - 10), cy - h/2 + ((r.uniform(0, h) + t*160) % (h*0.9))
            c.line([(rx, ry), (rx - 4, ry + 16)], mix(ink, paper, 0.5), 2)
        fig(c, cx - 30*s*2.2, g, "stand", s*1.0, ink, 12, "smile", heart_lv=lv)
        p = fig(c, cx + 30*s*2.2, g, "hold_up" if False else "stand", s*1.0, ink, 12, "smile", hat=True)
        ux, uy = cx, cy - h*0.3
        c.poly([(ux - w*0.33, uy + 26)] + [(ux + w*0.33*math.cos(math.radians(a)), uy + 26 - h*0.2*math.sin(math.radians(a))) for a in range(0, 181, 15)], fill=ink, out=None)
        c.line([(ux, uy), (ux, g - h*0.25)], ink, 4)
    elif kind == "door":
        c.rect((cx + w*0.12, cy - h*0.38, cx + w*0.38, g), fill=mix(paper, (20, 20, 20), 0.5), out=ink, w=4)
        fig(c, cx + w*0.25, g, pose("walkA"), s*1.0, ink, 12, None, hat=True)
        fig(c, cx - w*0.25, g, "sad", s*1.0, ink, 12, "lonely", heart_lv=None if lv is None else 0.25)
    elif kind == "self":
        fig(c, cx, g, "healing", s*1.15, ink, 13, "smile", heart_lv=lv)
        for i in range(5):
            a = t*0.8 + i*1.256; c.line([(cx + math.cos(a)*w*0.32, cy - h*0.1 + math.sin(a)*h*0.3 - 8), (cx + math.cos(a)*w*0.32, cy - h*0.1 + math.sin(a)*h*0.3 + 8)], ink, 3)
    elif kind == "future":
        hx, hy = cx + w*0.18, g
        c.rect((hx - 60*s*3, hy - 110*s*3, hx + 60*s*3, hy), out=ink, w=4); c.poly([(hx - 75*s*3, hy - 110*s*3), (hx + 75*s*3, hy - 110*s*3), (hx, hy - 180*s*3)], out=ink, w=4)
        fig(c, cx - w*0.22, g, "stand", s*0.85, ink, 12, "smile", heart_lv=lv); fig(c, cx - w*0.06, g, "stand", s*0.85, ink, 12, "smile", hat=True)
        c.text((cx, cy - h*0.36), "someday...", "Caveat", h*0.12, ink)
    elif kind == "routine":
        for i, mx in enumerate((cx - w*0.16, cx + w*0.16)):
            c.rect((mx - 26, g - 70, mx + 26, g), out=ink, w=4, r=6); c.arc((mx + 30, g - 38), 14, -80, 80, ink, 4)
            c.line([(mx + 6*math.sin(t*2 + j + i), g - 84 - j*14) for j in range(4)], ink, 3)
        c.line([(cx - w*0.4, g), (cx + w*0.4, g)], ink, 4); c.text((cx, cy - h*0.3), "every morning", "Caveat", h*0.12, ink)

def thought_cloud(c, cx, cy, w, h, col=(220, 218, 210), u=1.0):
    if u <= 0: return
    w, h = w*eout(u), h*eout(u)
    for i in range(12):
        a = i/12*2*math.pi; c.circ((cx + math.cos(a)*w*0.42, cy + math.sin(a)*h*0.38), min(w, h)*0.22, fill=col, out=None)
    c.ell((cx - w*0.45, cy - h*0.4, cx + w*0.45, cy + h*0.4), fill=col, out=None)

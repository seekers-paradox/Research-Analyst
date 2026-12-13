"""Frame drawing + retro-TV post-processing + captions + parallel encode."""
import math, random, subprocess, gc, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from .gfx import W, H, SS, C, font, LINE, INK, mix, prog, eout, heart
from .elements import ELEMENTS, draw_setting
from .story import Story, TVON

FPS = 30
yy = np.linspace(-1, 1, H)[:, None]; xx = np.linspace(-1, 1, W)[None, :]
VS = (np.clip(1.14 - 0.42*(xx**2 + yy**2)**1.4, 0, 1)*(0.86 + 0.14*(np.arange(H) % 4 < 2))[:, None]).astype(np.float32)[:, :, None]
MASK = Image.new("L", (W, H), 0); ImageDraw.Draw(MASK).rounded_rectangle((18, 18, W - 18, H - 18), radius=64, fill=255)
BLACK = Image.new("RGB", (W, H), (14, 11, 8))
GRAIN = [np.random.default_rng(k).integers(-9, 9, (H//2, W//2, 1), dtype=np.int16).repeat(2, 0).repeat(2, 1).astype(np.float32) for k in range(2)]

def draw_card(c, t, num, title):
    c.fill((20, 20, 22)); c.ui(True)
    n = int(len(title)*prog(t, 0.35, 1.0) + 0.999)
    c.text((960, 420), f"CHAPTER {num}", "Anton", 52, (150, 150, 150))
    size = 140 if len(title) <= 18 else int(140*18/len(title))
    c.text((960, 540), title[:n], "Anton", size, LINE)
    w = 600*eout(prog(t, 0.6, 1.3)); c.line([(960 - w, 640), (960 + w, 640)], (255, 84, 72, 220), 5, acc=True)
    c.ui(False)
    return {"static": 1 - prog(t, 0, 0.3), "nocap": True}

def draw_title(c, sc, t):
    c.fill((18, 18, 20)); c.ui(True)
    lines = sc.d.get("title_lines", ["TITLE"]); j = random.Random(int(t*30)).uniform(-8, 8) if t < 0.8 else 0
    a = eout(prog(t, 0.2, 0.7)); n = len(lines); size = sc.d.get("title_size", 130)
    for i, ln in enumerate(lines):
        c.text((960 + (j if i % 2 == 0 else -j), 495 - (n - 1)*75 + i*150), ln, "Anton", size, mix((18, 18, 20), LINE, a))
    beat = math.exp(-((t % 1.1))*5)
    heart(c, (960, 495 + (n - 1)*75 + 190), 44*(1 + 0.18*beat), (255, 84, 72, int(255*a)))
    c.ui(False)
    return {"static": 1.0 - 0.75*prog(t, 0, 0.35) - 0.25*prog(t, 0.35, 1.5)}

def draw_end(c, story, t):
    d = story.d; c.fill((12, 12, 14)); c.ui(True)
    a = eout(prog(t, 0.3, 1.2)); col = mix((12, 12, 14), LINE, a)
    end = d.get("end_card_text", ["Thanks for watching."])
    heart(c, (960, 300), 34, (255, 84, 72, int(230*a)))
    for i, ln in enumerate(end[:2]): c.text((960, 430 + i*85), ln, "Anton", 64, col)
    b = eout(prog(t, 1.2, 2.0))
    if len(end) > 2: c.text((960, 620), end[2], "NotoSans", 34, mix((12, 12, 14), (200, 200, 196), b))
    dd = eout(prog(t, 2.2, 3.0)); col3 = mix((12, 12, 14), (140, 140, 136), dd)
    for i, ln in enumerate(story.credit_lines_short()): c.text((960, 870 + i*40), ln, "NotoSans", 24, col3)
    c.ui(False)
    return {"nocap": True, "dark": prog(t, 5.2, 6.0), "plain": True}

def draw_scene(c, sc, t, story):
    if sc.type == "title": return draw_title(c, sc, t)
    cam = sc.d.get("camera")
    if cam:
        c.cam = (sc.num([[k, v[0]] for k, v in cam], t, 960), sc.num([[k, v[1]] for k, v in cam], t, 540), sc.num([[k, v[2]] for k, v in cam], t, 1.0))
    ctx = {}
    draw_setting(c, sc, t, ctx)
    for e in sc.d.get("elements", []):
        if e["type"] == "figure":
            a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
            if not (a <= t < b): continue
        if e["type"] == "string":
            a, b = sc.T(e.get("from", 0)), sc.T(e.get("to", "end+99"))
            if not (a <= t < b): continue
        ELEMENTS[e["type"]](c, sc, e, t, ctx)
    fx = {"static": ctx.get("static", 0), "glitch": ctx.get("glitch", 0)}
    if sc.d.get("tvoff"): fx["tvoff"] = prog(t, sc.dur - 1.1, sc.dur)
    return fx

def draw(story, T):
    kind, sc, t0, d, n = story.at(T); t = min(T - t0, d - 1e-3); c = C()
    if kind == "card": fx = draw_card(c, t, n, sc.d["chapter"].upper())
    elif kind == "end": fx = draw_end(c, story, t)
    else:
        fx = draw_scene(c, sc, t, story)
        if story.d.get("tv_on", True) and t0 == 0 and t < TVON: fx["tvon"] = prog(t, 0.3, 2.3)
    return c, fx

def eo(u): u = max(0.0, min(1.0, u)); return 1 - (1 - u)**3

def post(c, fx, fi, caption_fn=None, T=0):
    base = c.base.resize((W, H), Image.BILINEAR)
    a = np.asarray(base, dtype=np.float32)
    g = a[:, :, 0]*0.3 + a[:, :, 1]*0.59 + a[:, :, 2]*0.11
    g = np.clip((g - 128)*1.06 + 128, 0, 255)[:, :, None]
    out = np.concatenate([g*1.05, g*0.99, g*0.85], 2)
    acc = c.acc.resize((W, H), Image.BILINEAR)
    if acc.getbbox():
        A = np.asarray(acc, dtype=np.float32); al = A[:, :, 3:4]/255.0
        out = out*(1 - al) + A[:, :, :3]*al
        sm = acc.resize((W//4, H//4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR)
        S = np.asarray(sm, dtype=np.float32); out = out + S[:, :, :3]*(S[:, :, 3:4]/255.0)*0.85
    rng = np.random.default_rng(fi); st = fx.get("static", 0)
    if st > 0:
        n = rng.integers(0, 255, (H//3, W//3), dtype=np.uint8).repeat(3, 0).repeat(3, 1)[:H, :W, None].astype(np.float32)
        out = out*(1 - st*0.85) + n*np.array([1.0, 0.98, 0.9], np.float32)*st*0.85
    gl = fx.get("glitch", 0)
    if gl > 0:
        r = random.Random(fi)
        for _ in range(int(3 + 10*gl)):
            y0 = r.randrange(0, H - 20); hh = r.randrange(6, int(20 + 60*gl)); out[y0:y0+hh] = np.roll(out[y0:y0+hh], r.randint(-int(80*gl), int(80*gl)), 1)
    if not fx.get("plain"):
        out[:, :, 0] = np.roll(out[:, :, 0], 2, 1)
        out = (out + GRAIN[(fi//8) % 2])*VS*(1 + 0.015*math.sin(fi*1.7))
    if fx.get("dark"): out = out*(1 - fx["dark"])
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if "tvon" in fx or fx.get("tvoff"):
        u = fx["tvon"] if "tvon" in fx else 1 - fx["tvoff"]
        m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m)
        if u < 0.25: w, h = W*eo(u/0.25), 4
        else: w, h = W, max(4, H*eo((u - 0.25)/0.75))
        if u > 0: md.rectangle((W/2 - w/2, H/2 - h/2, W/2 + w/2, H/2 + h/2), fill=255)
        mix_ = Image.blend(img, Image.new("RGB", (W, H), (255, 252, 240)), max(0.0, 1 - u*1.6)) if u < 0.6 else img
        img = Image.composite(mix_, Image.new("RGB", (W, H), (0, 0, 0)), m)
    if caption_fn and not fx.get("nocap") and "tvon" not in fx: caption_fn(img, T)
    return Image.composite(img, BLACK, MASK)

# ---------------------------------------------------------------- captions
def chunks(text, maxc=50):
    sents, cur = [], ""
    for wd in text.replace("...", "…").split():
        cur = (cur + " " + wd).strip()
        if cur.endswith((".", "?", ":", "!")): sents.append(cur); cur = ""
    if cur: sents.append(cur)
    merged = []
    for s_ in sents:
        if merged and len(merged[-1]) + 1 + len(s_) <= maxc and len(merged[-1]) < 24: merged[-1] += " " + s_
        else: merged.append(s_)
    out = []
    for s_ in merged:
        n = math.ceil(len(s_)/maxc); target = len(s_)/n; cur = ""
        for wd in s_.split():
            if cur and len(cur) + 1 + len(wd) > target + 6: out.append(cur); cur = wd
            else: cur = (cur + " " + wd).strip()
        if cur: out.append(cur)
    return out

def build_captions(story):
    caps = []
    for kind, sc, t0, d, n in story.tl:
        if kind != "scene": continue
        for l in sc.lines:
            cs = chunks(l["text"]); tot = sum(len(x) for x in cs); st = t0 + l["start"]
            for x in cs:
                dd = l["dur"]*len(x)/tot; caps.append((st, st + dd, x, l["who"])); st += dd
    return caps

def make_caption_fn(story):
    caps = build_captions(story)
    if not story.d.get("burn_captions", True): return None
    def fn(img, T):
        for a, b, txt, who in caps:
            if a <= T < b + (0.15 if who == "narrator" else 0.3):
                d = ImageDraw.Draw(img); f = font("NotoSans", 44)
                if who != "narrator": txt = "“" + txt + "”"
                bb = d.textbbox((960, 990), txt, font=f, anchor="mm")
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).rounded_rectangle((bb[0] - 26, bb[1] - 16, bb[2] + 26, bb[3] + 16), radius=16, fill=(0, 0, 0, 150))
                img.paste(ov, (0, 0), ov)
                d.text((960, 990), txt, font=f, fill=(250, 248, 240) if who == "narrator" else (255, 236, 200), anchor="mm")
                return
    return fn

def frame(story, fi, capfn):
    T = fi/FPS; c, fx = draw(story, T); return post(c, fx, fi, capfn, T)

def render_part(proj, a, b, out):
    story = Story(proj); capfn = make_caption_fn(story)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "faster", "-crf", "20", "-threads", "2", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(a, b):
        p.stdin.write(frame(story, fi, capfn).tobytes())
        if fi % 6 == 0: gc.collect()
        if fi % 150 == 0: print(out, fi, b, flush=True)
    p.stdin.close(); p.wait()

if __name__ == "__main__":
    render_part(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])

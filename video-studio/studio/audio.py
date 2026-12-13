"""Build the soundtrack: narration + music cues (ducked under voice) + sound effects."""
import os, sys, math, subprocess, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
from .library import LIB, music_path
from .story import Story, TVON
SR = 48000
rng = np.random.default_rng(3)

def load(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()
def T(d): return np.arange(int(d*SR))/SR
def env(n, a=0.005, r=0.1):
    e = np.ones(n, np.float32); na, nr = min(n, int(a*SR)), min(n, int(r*SR))
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e
def bp(s, lo, hi): return sosfilt(butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), s).astype(np.float32)
def lp(s, f): return sosfilt(butter(2, f, "lowpass", fs=SR, output="sos"), s).astype(np.float32)
def movavg(x, w):
    c = np.cumsum(np.concatenate([np.zeros(1), x]).astype(np.float64)); h = w//2; i = np.arange(len(x))
    i0, i1 = np.clip(i - h, 0, len(x)), np.clip(i + h, 0, len(x))
    return ((c[i1] - c[i0])/np.maximum(1, i1 - i0)).astype(np.float32)

# ---- synthesized effects
def tone(f, d, dec=4.0, harm=(1, 0.5, 0.25)):
    t = T(d); s = sum(a*np.sin(2*np.pi*f*(i + 1)*t) for i, a in enumerate(harm))
    return (s*np.exp(-t*dec)*env(len(t), 0.004, 0.05)).astype(np.float32)
def heartbeat():
    out = np.zeros(int(0.9*SR), np.float32)
    for off, a in ((0, 1.0), (0.22, 0.7)):
        t = T(0.25); s = np.sin(2*np.pi*(52 + 30*np.exp(-t*30))*t)*np.exp(-t*18)*a; out[int(off*SR):int(off*SR) + len(s)] += s
    return out
def buzz(d=0.7):
    t = T(d); s = np.sign(np.sin(2*np.pi*165*t))*0.3*(np.sin(2*np.pi*4*t) > -0.2)
    return lp(s, 900)*env(len(t), 0.01, 0.05)
def noise(d=0.4, lo=400, hi=9000):
    return bp(rng.normal(0, 0.35, int(d*SR)).astype(np.float32), lo, hi)*env(int(d*SR), 0.01, min(0.2, d/3))
def piano(f, d=4.0): return tone(f, d, 1.1, (1, 0.45, 0.2, 0.1))
def creak(d=0.6):
    t = T(d); f = 110 + 15*np.sin(2*np.pi*7*t); s = np.sign(np.sin(2*np.pi*np.cumsum(f)/SR))*0.15
    return lp(s, 1200)*env(len(t), 0.05, 0.2)
def chime(f=1320): return tone(f, 2.2, 2.5, (1, 0.0, 0.3)) + tone(f*1.5, 2.2, 3.0, (0.4,))
def whoosh(d=1.2):
    s = rng.normal(0, 0.3, int(d*SR)).astype(np.float32); t = T(d); out = np.zeros_like(s)
    for i in range(8):
        a, b = i*len(s)//8, (i + 1)*len(s)//8; f = 300 + 2500*math.sin(math.pi*(i + 0.5)/8); out[a:b] = bp(s[a:b], f*0.6, f*1.4)
    return out*np.sin(np.pi*t/d)**2
def tv_on():
    t = T(1.6); s = 0.15*np.sin(2*np.pi*60*t) + 0.08*np.sin(2*np.pi*120*t) + 0.05*np.sin(2*np.pi*(8000 + 6000*t/1.6)*t)*np.exp(-t*1.2)
    return (s*env(len(t), 0.2, 0.6)).astype(np.float32)
def tv_off():
    t = T(0.9); return (np.sin(2*np.pi*np.cumsum(1800*np.exp(-t*5) + 80)/SR)*np.exp(-t*3)*0.4).astype(np.float32)
def projector(d=4):
    t = T(d); s = (np.sin(2*np.pi*24*t) > 0.92).astype(np.float32)*rng.normal(0, 0.4, len(t))
    return bp(s.astype(np.float32), 800, 5000)*0.5*env(len(t), 0.3, 0.5) + noise(d, 100, 400)*0.15
def whirr(d=1.4):
    t = T(d); s = rng.normal(0, 0.3, len(t))*(0.6 + 0.4*np.sin(2*np.pi*30*t)); return bp(s.astype(np.float32), 600, 3000)*env(len(t), 0.02, 0.15)
def musicbox():
    out = np.zeros(int(3.5*SR), np.float32)
    for i, f in enumerate((1047, 1319, 1568, 1319, 1175, 1047)):
        s = tone(f, 1.4, 4.0, (1, 0, 0.15)); a = int(i*0.42*SR); out[a:a + len(s)] += s*0.6
    return out
def drone(d=20):
    t = T(d); s = 0.3*np.sin(2*np.pi*55*t) + 0.2*np.sin(2*np.pi*82.4*t) + 0.08*np.sin(2*np.pi*110.3*t)
    return (s*(0.75 + 0.25*np.sin(2*np.pi*0.13*t))*env(len(t), 3.0, 3.0)).astype(np.float32)
def jackpot():
    out = np.zeros(int(1.5*SR), np.float32)
    for i, f in enumerate((1047, 1319, 1568, 2093)):
        s = tone(f, 0.8, 4, (1, 0, 0.2)); a = int(i*0.12*SR); out[a:a + len(s)] += s*0.5
    return out
def static_rise(d=3):
    n = noise(d, 1500, 9000); return n*np.linspace(0.2, 1, len(n)).astype(np.float32)

def kenney(folder, name): return lambda: load(os.path.join(LIB, "audio", folder, name + ".ogg"))
SFX = {
    "heartbeat": heartbeat, "buzz": buzz, "static": lambda: noise(0.45), "static_short": lambda: noise(0.25), "static_rise": static_rise,
    "piano_low": lambda: piano(110, 5) + 0.6*piano(55, 5), "piano_note": lambda: piano(523, 4), "creak": creak, "chime": chime,
    "chime_low": lambda: chime(880), "chime_high": lambda: chime(1568), "whoosh": whoosh, "tv_on": tv_on, "tv_off": tv_off,
    "projector": projector, "whirr": whirr, "musicbox": musicbox, "jackpot": jackpot, "drone": drone,
    "beep": lambda: tone(1000, 0.15, 10), "beep_high": lambda: tone(1400, 0.12, 12), "ding_down": lambda: np.concatenate([tone(660, 0.18, 8), tone(440, 0.5, 6)]),
    "click": kenney("kenney-interface", "click_002"), "switch": kenney("kenney-interface", "switch_002"), "tick": kenney("kenney-interface", "tick_001"),
    "glitch": kenney("kenney-interface", "glitch_002"), "glitch2": kenney("kenney-interface", "glitch_004"), "pluck": kenney("kenney-interface", "pluck_001"),
    "scratch": kenney("kenney-interface", "scratch_001"), "tap": kenney("kenney-interface", "select_002"), "pop": kenney("kenney-interface", "drop_002"),
    "error": kenney("kenney-interface", "error_004"), "confirm": kenney("kenney-interface", "confirmation_001"),
    "slam": kenney("kenney-impact", "impactWood_heavy_001"), "lever": kenney("kenney-impact", "impactMetal_medium_002"),
    "stop": kenney("kenney-impact", "impactMetal_light_001"), "bell": kenney("kenney-impact", "impactBell_heavy_001"),
    "step": kenney("kenney-impact", "footstep_wood_001"), "thud": kenney("kenney-impact", "impactSoft_heavy_001"),
    "glass": kenney("kenney-impact", "impactGlass_light_001"),
}
_cache = {}
def sfx(name, dur=None):
    key = (name, dur)
    if key not in _cache:
        f = SFX[name]; _cache[key] = f(dur) if (dur and name in ("projector", "drone", "whirr", "static_rise", "whoosh", "creak")) else f()
    return _cache[key]

def build(proj):
    story = Story(proj); N = int((story.total + 0.5)*SR)
    voice = np.zeros(N, np.float32); music = np.zeros(N, np.float32); fx = np.zeros(N, np.float32)
    def add(buf, t, s, g=1.0):
        i = int(t*SR)
        if i >= N or i + len(s) <= 0: return
        if i < 0: s = s[-i:]; i = 0
        s = s[:N - i]; buf[i:i + len(s)] += s*g
    vg = {k: v.get("gain", 1.0) for k, v in story.d.get("voices", {}).items()}
    for kind, sc, t0, d, n in story.tl:
        if kind == "card": add(fx, t0, sfx("switch"), 0.5); add(fx, t0, sfx("static_short"), 0.3); continue
        if kind != "scene": continue
        for l in sc.lines: add(voice, t0 + l["start"], load(l["file"]), vg.get(l["who"], 1.0))
        for item in sc.d.get("sfx", []):
            when, name = item[0], item[1]; g = item[2] if len(item) > 2 else 0.4; dur = item[3] if len(item) > 3 else None
            add(fx, t0 + sc.T(when), sfx(name, dur), g)
        amb = sc.d.get("ambience")
        if amb == "ticking":
            for i in range(int(d)): add(fx, t0 + i + 0.5, sfx("tick"), 0.12)
        elif amb in ("birds", "rain"):
            path = os.path.join(LIB, "audio", "isaiah-birds", "birds-isaiah658_0.ogg") if amb == "birds" else None
            if path:
                b = load(path); L = int(d*SR); b = np.tile(b, L//len(b) + 1)[:L]*env(L, 1.5, 1.5); add(fx, t0, b, 0.18)
        if sc.d.get("tvoff"): add(fx, t0 + d - 1.1, sfx("tv_off"), 0.4); add(fx, t0 + d - 0.2, sfx("click"), 0.5)
    if story.d.get("tv_on", True): add(fx, 0.25, sfx("tv_on"), 0.6)
    # music cues
    for m in story.d.get("music", []):
        a, b = story.resolve(m["from"]), story.resolve(m.get("to", "end"))
        src = load(music_path(m["track"])); off = int(m.get("offset", 0)*SR); src = src[off:]
        L = int((b - a)*SR); xf = int(3*SR); track = np.zeros(L + xf, np.float32); pos = 0
        while pos < L:
            seg = src.copy(); seg[:xf] *= np.linspace(0, 1, xf); seg[-xf:] *= np.linspace(1, 0, xf)
            e = min(len(track), pos + len(seg)); track[pos:e] += seg[:e - pos]; pos += len(seg) - xf
        track = track[:L]*env(L, m.get("fade_in", 2.0), m.get("fade_out", 2.0))
        if m.get("radio"): track = bp(track, 350, 2800)
        add(music, a, track, m.get("gain", 0.3))
    duck = 1 - 0.55*np.clip(movavg(np.abs(voice), int(0.25*SR))/0.03, 0, 1)
    mix = voice + music*duck + fx*0.9; mix = mix/max(1.0, np.abs(mix).max()/0.95)
    b = os.path.join(proj, "build"); sf.write(os.path.join(b, "soundtrack_raw.wav"), mix.astype(np.float32), SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(b, "soundtrack_raw.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", os.path.join(b, "soundtrack.wav")], check=True)
    print("  soundtrack", round(len(mix)/SR, 1), "s")
if __name__ == "__main__": build(sys.argv[1])

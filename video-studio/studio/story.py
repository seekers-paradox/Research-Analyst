"""Storyboard loading, timeline building and time/keyframe evaluation."""
import json, os, re, math
from .gfx import ease, clamp

CARD = 2.2          # chapter card length (s)
TVON = 2.6          # silent TV power-on at the very start
NUMRE = re.compile(r"^(.*?)([+-]\d+(?:\.\d+)?)?$")

class Scene:
    def __init__(self, d, timing):
        self.d = d; self.id = d["id"]; self.type = d.get("type", "scene")
        tm = timing.get(self.id, {"dur": d.get("duration", 3.0), "lines": []})
        self.dur = tm["dur"]; self.lines = tm["lines"]; self.L = {l["key"]: l for l in self.lines if l.get("key")}
        self._cache = {}
    # --- time expressions -------------------------------------------------
    def T(self, e):
        if e is None: return None
        if isinstance(e, (int, float)): return float(e)
        if e in self._cache: return self._cache[e]
        m = NUMRE.match(e.strip()); base, off = m.group(1).strip(), float(m.group(2) or 0)
        if base in ("", "start"): v = 0.0
        elif base == "end": v = self.dur
        elif "@" in base:
            k, word = base.split("@", 1); l = self.L[k]; i = l["text"].lower().find(word.lower().strip())
            if i < 0: raise KeyError(f"word '{word}' not in line '{k}' of scene {self.id}")
            v = l["start"] + l["dur"]*i/len(l["text"])
        elif base.endswith(".end"):
            l = self.L[base[:-4]]; v = l["start"] + l["dur"]
        else:
            if base not in self.L: raise KeyError(f"unknown cue '{base}' in scene {self.id}")
            v = self.L[base]["start"]
        self._cache[e] = v + off
        return v + off
    def win(self, e, t):
        """element visible window"""
        a = self.T(e.get("from", 0)); b = self.T(e.get("to", "end+99"))
        return a <= t < b, a, b
    # --- keyframes ----------------------------------------------------------
    def num(self, spec, t, default=0.0, smooth=0.5):
        if spec is None: return default
        if isinstance(spec, (int, float)): return float(spec)
        if isinstance(spec, str): return default
        kf = [(self.T(k), v) for k, v in spec]
        if t <= kf[0][0]: return kf[0][1]
        for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
            if t < t1:
                if isinstance(v0, str) or isinstance(v1, str): return v0
                return v0 + (v1 - v0)*ease((t - t0)/(t1 - t0)) if t1 > t0 else v1
        return kf[-1][1]
    def step(self, spec, t, default=None):
        if spec is None: return default
        if not isinstance(spec, list): return spec
        v = default
        for k, val in spec:
            if t >= self.T(k): v = val
        return v
    def step_blend(self, spec, t, default, dur=0.45):
        """returns (prev, cur, u) for blending poses"""
        if not isinstance(spec, list): return spec if spec else default, spec if spec else default, 1.0
        prev, cur, tc = default, default, -1e9
        for k, val in spec:
            tk = self.T(k)
            if t >= tk: prev, cur, tc = cur, val, tk
        return prev, cur, clamp((t - tc)/dur)

class Story:
    def __init__(self, proj):
        self.proj = proj
        self.d = json.load(open(os.path.join(proj, "story.json")))
        tp = os.path.join(proj, "build", "timing.json")
        self.timing = json.load(open(tp)) if os.path.exists(tp) else {}
        self.scenes = [Scene(s, self.timing) for s in self.d["scenes"]]
        self.build_timeline()
    def build_timeline(self):
        self.tl, t0, n = [], 0.0, 0
        for sc in self.scenes:
            if sc.d.get("chapter"):
                n += 1; self.tl.append(("card", sc, t0, CARD, n)); t0 += CARD
            self.tl.append(("scene", sc, t0, sc.dur, None)); t0 += sc.dur
        if self.d.get("end_card", True):
            self.tl.append(("end", None, t0, 6.0, None)); t0 += 6.0
        self.total = t0
    def at(self, T):
        for item in self.tl:
            if T < item[2] + item[3]: return item
        return self.tl[-1]
    def scene_start(self, sid):
        for kind, sc, t0, d, n in self.tl:
            if kind == "scene" and sc.id == sid: return t0
        raise KeyError(sid)
    def card_start(self, sid):
        for kind, sc, t0, d, n in self.tl:
            if kind == "card" and sc.id == sid: return t0
        raise KeyError(sid)
    def resolve(self, ref):
        """global time for refs like 'scene:ch2', 'card:ch2', 'ch2:key+0.5', 'end', 'end_card', number"""
        if isinstance(ref, (int, float)): return float(ref)
        if ref == "end": return self.total
        if ref == "end_card": return self.tl[-1][2]
        if ref.startswith("card:"): return self.card_start(ref[5:])
        if ref.startswith("scene:"): ref = ref[6:]
        sid, _, expr = ref.partition(":")
        sc = next(s for s in self.scenes if s.id == sid)
        return self.scene_start(sid) + (sc.T(expr) if expr else 0.0)
    def credit_lines_short(self):
        from .library import credit_lines_short
        return credit_lines_short(self)
    def chapters(self):
        out = [(0.0, self.d.get("cold_open_title", "Intro"))]
        for kind, sc, t0, d, n in self.tl:
            if kind == "card": out.append((t0, sc.d["chapter"]))
        return out

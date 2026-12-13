"""Generate narration audio for every line with Kokoro TTS and write build/timing.json."""
import json, os, sys, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
from .library import KOKORO
SR = 24000
def trim(s):
    idx = np.where(np.abs(s) > 0.01)[0]
    return s[max(0, idx[0] - 600): idx[-1] + 2400] if len(idx) else s
def tvfilter(s):
    s = sosfilt(butter(4, [320, 3200], "bandpass", fs=SR, output="sos"), s); s = np.tanh(s*2.2)/1.6
    n = np.random.default_rng(1).normal(0, 0.012, len(s))
    return (s + sosfilt(butter(2, 2500, "highpass", fs=SR, output="sos"), n)).astype(np.float32)
def phonefilter(s):
    return (sosfilt(butter(4, [500, 3400], "bandpass", fs=SR, output="sos"), s)*1.4).astype(np.float32)
FILTERS = {"tv": tvfilter, "phone": phonefilter}
def run(proj):
    from kokoro_onnx import Kokoro
    story = json.load(open(os.path.join(proj, "story.json")))
    voices = story.get("voices", {"narrator": {"voice": "af_heart", "speed": 0.92}})
    k = Kokoro(os.path.join(KOKORO, "kokoro-v1.0.onnx"), os.path.join(KOKORO, "voices-v1.0.bin"))
    out_dir = os.path.join(proj, "build", "vo"); os.makedirs(out_dir, exist_ok=True)
    timing, n = {}, 0
    for sc in story["scenes"]:
        t, lines = 0.0, []
        for b in sc.get("lines", []):
            if b[0] == "pause": t += b[1]; continue
            who, text = b[0], b[1]; key = b[2] if len(b) > 2 else f"l{n}"
            v = voices[who]
            s, sr = k.create(text.replace("...", ","), voice=v["voice"], speed=v.get("speed", 0.95), lang=v.get("lang", "en-us")); s = trim(s)
            if v.get("filter"): s = FILTERS[v["filter"]](s)
            fn = os.path.join(out_dir, f"{n:03d}.wav"); sf.write(fn, s, sr); n += 1
            d = len(s)/sr; lines.append(dict(who=who, text=text, key=key, start=round(t, 3), dur=round(d, 3), file=fn)); t += d
        if sc.get("type") == "title" and not lines: t = sc.get("duration", 3.5)
        if not sc.get("lines"): t = sc.get("duration", t or 3.0)
        timing[sc["id"]] = dict(dur=round(max(t, sc.get("min_duration", 0)), 3), lines=lines)
        print(f"  {sc['id']:14s} {t:6.1f}s")
    json.dump(timing, open(os.path.join(proj, "build", "timing.json"), "w"), indent=1)
    print("  narration total", round(sum(v["dur"] for v in timing.values()), 1), "s")
if __name__ == "__main__": run(sys.argv[1])

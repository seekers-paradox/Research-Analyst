#!/usr/bin/env python3
"""Video Studio command line.

  python studio.py new <slug> "<Video title>"   create a project from the template
  python studio.py music                        list available music tracks (mood tags)
  python studio.py voices   projects/<slug>     generate narration + timing
  python studio.py validate projects/<slug>     check every cue/time in the storyboard
  python studio.py stills   projects/<slug>     render check frames -> build/check/*.png
  python studio.py render   projects/<slug>     render the video (parallel)
  python studio.py audio    projects/<slug>     build the soundtrack
  python studio.py final    projects/<slug>     mux video + audio -> output/<slug>.mp4
  python studio.py teaser   projects/<slug>     vertical 9:16 teaser for Shorts/Reels
  python studio.py kit      projects/<slug>     upload kit (description, credits, thumbnail, captions)
  python studio.py build    projects/<slug>     everything above, in order
"""
import os, sys, json, shutil, subprocess, math, glob
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)

def sh(cmd): subprocess.run(cmd, check=True)
def dur(path): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout)

def cmd_new(slug, title):
    p = os.path.join(ROOT, "projects", slug)
    if os.path.exists(p): sys.exit(f"{p} already exists")
    shutil.copytree(os.path.join(ROOT, "templates", "project"), p)
    s = json.load(open(os.path.join(p, "story.json"))); s["slug"] = slug; s["title"] = title
    json.dump(s, open(os.path.join(p, "story.json"), "w"), indent=1); print("created", p)

def cmd_music():
    from studio.library import music_list
    for tid, title, tags, d in sorted(music_list()): print(f"{tid:32s} {d:4d}s  {', '.join(tags)}")

def cmd_validate(proj):
    from studio.story import Story
    st = Story(proj); errs = []
    def chk(sc, v, where):
        if isinstance(v, (int, float)) or v is None: return
        try: sc.T(v)
        except Exception as e: errs.append(f"{sc.id} / {where}: {e}")
    def walk(sc, obj, where):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in ("from", "to", "appear", "at", "release", "photo_at", "thumb_at", "flicker_in", "strike") and (isinstance(v, str) or isinstance(v, (int, float))):
                    if not (k == "at" and isinstance(v, list)): chk(sc, v, f"{where}.{k}")
                elif k in ("pose", "expr", "flip", "x", "walk", "heart", "fade", "glitch", "level", "text", "static") and isinstance(v, list):
                    for kf in v:
                        if isinstance(kf, list) and kf: chk(sc, kf[0], f"{where}.{k}")
                elif k in ("grow", "fade", "gone", "draw", "flicker") and isinstance(v, list):
                    for x in v: chk(sc, x, f"{where}.{k}")
                elif k in ("ticks", "pulses", "yanks"):
                    for x in v: chk(sc, x, f"{where}.{k}")
                elif k == "tug" and isinstance(v, str): chk(sc, v, f"{where}.tug")
                else: walk(sc, v, f"{where}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj): walk(sc, v, f"{where}[{i}]")
    for sc in st.scenes:
        for i, e in enumerate(sc.d.get("elements", [])): walk(sc, e, f"{e.get('type')}#{i}")
        for item in sc.d.get("sfx", []): chk(sc, item[0], "sfx")
        for k in ("camera",):
            for kf in sc.d.get(k, []): chk(sc, kf[0], k)
        if "setting_opts" in sc.d: walk(sc, {"x": [kf for v in sc.d["setting_opts"].values() if isinstance(v, list) for kf in v]}, "setting_opts")
    for m in st.d.get("music", []):
        for k in ("from", "to"):
            try: st.resolve(m.get(k, "end"))
            except Exception as e: errs.append(f"music {m['track']} {k}: {e}")
    from studio.library import catalog
    for m in st.d.get("music", []):
        if m["track"] not in catalog(): errs.append(f"unknown music track {m['track']}")
    print("\n".join(errs) if errs else f"OK: {len(st.scenes)} scenes, total {st.total:.1f}s")
    return not errs

def cmd_stills(proj, times=None):
    from studio.story import Story
    from studio.engine import frame, make_caption_fn, FPS
    from PIL import Image, ImageDraw
    st = Story(proj); cap = make_caption_fn(st); out = os.path.join(proj, "build", "check"); os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(out, "*.png")): os.remove(f)
    if times is None:
        times = []
        for kind, sc, t0, d, n in st.tl:
            if kind != "scene": times.append(t0 + d*0.7); continue
            pts = [0.3] + [l["start"] + l["dur"]*0.6 for l in sc.lines] + [d - 0.3]
            times += [t0 + p for p in pts]
    imgs = []
    for T in times:
        im = frame(st, int(T*FPS), cap).resize((640, 360)); ImageDraw.Draw(im).text((10, 8), f"{T:6.1f}s", fill=(255, 255, 0)); imgs.append(im)
    per = 12
    for k in range(0, len(imgs), per):
        S = Image.new("RGB", (640*3, 360*4), "white")
        for i, im in enumerate(imgs[k:k + per]): S.paste(im, ((i % 3)*640, (i//3)*360))
        S.save(os.path.join(out, f"sheet_{k//per + 1:02d}.png"))
    print("  check sheets ->", out)

def cmd_render(proj):
    from studio.story import Story
    from studio.engine import FPS
    st = Story(proj); N = int(st.total*FPS); W = max(1, min(4, os.cpu_count() or 2))
    parts = os.path.join(proj, "build", "parts"); shutil.rmtree(parts, ignore_errors=True); os.makedirs(parts)
    procs = []
    for i in range(W):
        a, b = i*N//W, (i + 1)*N//W
        procs.append(subprocess.Popen([sys.executable, "-m", "studio.engine", proj, str(a), str(b), os.path.join(parts, f"p{i}.mp4")], cwd=ROOT))
    for p in procs:
        if p.wait() != 0: sys.exit("render failed")
    lst = os.path.join(parts, "list.txt"); open(lst, "w").write("".join(f"file 'p{i}.mp4'\n" for i in range(W)))
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(proj, "build", "video.mp4")])
    print("  video ->", os.path.join(proj, "build", "video.mp4"))

def cmd_final(proj):
    from studio.story import Story
    st = Story(proj); slug = st.d.get("slug", os.path.basename(proj.rstrip("/")))
    b = os.path.join(proj, "build"); o = os.path.join(proj, "output"); os.makedirs(o, exist_ok=True); out = os.path.join(o, f"{slug}.mp4")
    v, a = os.path.join(b, "video.mp4"), os.path.join(b, "soundtrack.wav")
    target_mb = st.d.get("max_file_mb", 95); kbps = int(target_mb*8192/max(1, st.total)) - 170
    if kbps < 6000:   # long video: two-pass to stay under the size cap (GitHub limit 100 MB)
        for p in (1, 2):
            args = ["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-pass", str(p), "-passlogfile", os.path.join(b, "x264")]
            sh(args + (["-an", "-f", "mp4", os.devnull] if p == 1 else ["-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]))
    else:   # short video: quality-based, but capped so files stay small
        sh(["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-maxrate", "4500k", "-bufsize", "9000k", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out])
    print(f"  final -> {out} ({os.path.getsize(out)/1e6:.1f} MB, {dur(out):.1f}s)")

def cmd_teaser(proj):
    from studio.story import Story
    from PIL import Image, ImageDraw, ImageFont
    st = Story(proj); slug = st.d.get("slug", os.path.basename(proj.rstrip("/"))); o = os.path.join(proj, "output"); b = os.path.join(proj, "build")
    src = os.path.join(o, f"{slug}.mp4"); tz = st.d.get("teaser", {})
    segs = [(st.resolve(s["from"]), st.resolve(s["to"])) for s in tz.get("segments", [])]
    if not segs: segs = [(0, min(st.total, 55))]
    F = lambda n, s: ImageFont.truetype(os.path.join(ROOT, "studio", "fonts", n + ".ttf"), s)
    bg = Image.new("RGB", (1080, 1920), (16, 14, 12)); d = ImageDraw.Draw(bg)
    lines = tz.get("title_lines", st.d.get("thumbnail", {}).get("lines", [st.d.get("title", "")]))
    for i, ln in enumerate(lines[:3]):
        size = 118 if len(ln) <= 14 else int(118*14/len(ln))
        d.text((540, 250 + i*135), ln, font=F("Anton", size), fill=(238, 234, 222), anchor="mm")
    d.text((540, 1540), tz.get("tagline", "the psychology, explained"), font=F("Caveat", 72), fill=(200, 196, 186), anchor="mm")
    d.text((540, 1660), tz.get("cta", "Full video on the channel"), font=F("NotoSans", 44), fill=(255, 140, 120), anchor="mm")
    bgp = os.path.join(b, "teaser_bg.png"); bg.save(bgp)
    end = Image.new("RGB", (1080, 1920), (16, 14, 12)); d = ImageDraw.Draw(end)
    for i, ln in enumerate(tz.get("end_lines", ["Want the full story?"])): d.text((540, 860 + i*140), ln, font=F("Anton", 100), fill=(238, 234, 222), anchor="mm")
    d.text((540, 1200), tz.get("cta", "Full video on the channel"), font=F("NotoSans", 46), fill=(255, 140, 120), anchor="mm")
    endp = os.path.join(b, "teaser_end.png"); end.save(endp)
    files = []
    for i, (a, z) in enumerate(segs):
        f = os.path.join(b, f"tz{i}.mp4"); L = z - a; files.append(f)
        sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(a), "-t", str(L), "-i", src, "-i", bgp, "-filter_complex",
            f"[0:v]crop=1440:1080:240:0,scale=1080:810[vv];[1:v][vv]overlay=0:660,format=yuv420p,fps=30[v];[0:a]afade=t=in:d=0.25,afade=t=out:st={max(0, L-0.5)}:d=0.5,aformat=sample_rates=48000:channel_layouts=stereo[a]",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-c:a", "aac", "-b:a", "160k", f])
    f = os.path.join(b, "tz_end.mp4"); files.append(f)
    sh(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "3.5", "-i", endp, "-f", "lavfi", "-t", "3.5", "-i", "anullsrc=r=48000:cl=stereo", "-vf", "fps=30,format=yuv420p,fade=t=in:d=0.4",
        "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-shortest", f])
    lst = os.path.join(b, "tz.txt"); open(lst, "w").write("".join(f"file '{x}'\n" for x in files))
    out = os.path.join(o, f"{slug}-teaser-vertical.mp4")
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    print(f"  teaser -> {out} ({dur(out):.1f}s)")

def main():
    if len(sys.argv) < 2: print(__doc__); return
    c = sys.argv[1]; a = sys.argv[2:]
    if c == "new": return cmd_new(a[0], a[1] if len(a) > 1 else a[0])
    if c == "music": return cmd_music()
    proj = os.path.abspath(a[0])
    if c == "voices":
        from studio import voice; voice.run(proj)
    elif c == "validate": cmd_validate(proj)
    elif c == "stills": cmd_stills(proj, [float(x) for x in a[1:]] or None)
    elif c == "render": cmd_render(proj)
    elif c == "audio":
        from studio import audio; audio.build(proj)
    elif c == "final": cmd_final(proj)
    elif c == "teaser": cmd_teaser(proj)
    elif c == "kit":
        from studio import kit; kit.kit(proj)
    elif c == "build":
        from studio import voice, audio, kit
        print("1/7 voices"); voice.run(proj)
        print("2/7 validate")
        if not cmd_validate(proj): sys.exit("fix the storyboard errors above")
        print("3/7 check frames"); cmd_stills(proj)
        print("4/7 render"); cmd_render(proj)
        print("5/7 audio"); audio.build(proj)
        print("6/7 final + teaser"); cmd_final(proj); cmd_teaser(proj)
        print("7/7 upload kit"); kit.kit(proj)
    else: print(__doc__)

if __name__ == "__main__": main()

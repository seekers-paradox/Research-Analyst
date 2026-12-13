"""Generate the upload kit: UPLOAD-KIT.md, captions.srt, thumbnail.jpg, reel-cover.jpg."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from .story import Story
from .engine import build_captions
from .library import music_credit_full
from .gfx import DIR as FONTS

def F(n, s): return ImageFont.truetype(os.path.join(FONTS, n + ".ttf"), s)
def mmss(t): t = int(t); return f"{t//60}:{t%60:02d}"
def ts(t):
    h, m, s = int(t//3600), int(t % 3600//60), t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{min(999, int(round((s - int(s))*1000))):03d}"

def srt(story, path):
    out = []
    for i, (a, b, txt, who) in enumerate(build_captions(story), 1):
        txt = txt.replace("…", "...")
        if who != "narrator": txt = f"[{who.title()}] {txt}"
        out.append(f"{i}\n{ts(a)} --> {ts(b)}\n{txt}\n")
    open(path, "w").write("\n".join(out))

def thumbnail(story, video, out):
    th = story.d.get("thumbnail", {}); b = os.path.dirname(out)
    t = story.resolve(th.get("at", "end_card")) if th.get("at") else story.total*0.7
    from .engine import frame, FPS
    im = frame(story, int(t*FPS), None).convert("RGB"); cx = th.get("crop_x", 560); cy = th.get("crop_y", 150)
    cr = ImageEnhance.Contrast(im.crop((cx, cy, cx + 1040, cy + 780))).enhance(1.2).resize((960, 720), Image.LANCZOS)
    can = Image.new("RGB", (1280, 720), (12, 10, 8))
    mask = Image.linear_gradient("L").rotate(90).resize((960, 720)).point(lambda v: min(255, int(v*4)))
    can.paste(cr, (380, 0), mask); d = ImageDraw.Draw(can)
    lines = th.get("lines", ["WATCH", "THIS"]); accent = th.get("accent_line", len(lines) - 1)
    y = 360 - len(lines)*65
    for i, ln in enumerate(lines):
        size = 112 if len(ln) <= 7 else int(112*7/len(ln)) + 20
        d.text((40, y), ln, font=F("Anton", size), fill=(255, 84, 72) if i == accent else (240, 236, 224), stroke_width=5, stroke_fill=(12, 10, 8)); y += size + 18
    if th.get("sub"): d.text((44, 620), th["sub"], font=F("Caveat", 52), fill=(225, 220, 205))
    can.save(out, quality=92)

def kit(proj):
    story = Story(proj); d = story.d; b = os.path.join(proj, "output"); up = os.path.join(b, "upload"); os.makedirs(up, exist_ok=True)
    slug = d.get("slug", os.path.basename(proj.rstrip("/")))
    video = os.path.join(b, f"{slug}.mp4"); teaser = os.path.join(b, f"{slug}-teaser-vertical.mp4")
    srt(story, os.path.join(up, "captions.srt"))
    if os.path.exists(video): thumbnail(story, video, os.path.join(up, "thumbnail.jpg"))
    if os.path.exists(teaser):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2", "-i", teaser, "-frames:v", "1", os.path.join(up, "reel-cover.jpg")], check=True)
    yt, ig = d.get("youtube", {}), d.get("instagram", {})
    music = music_credit_full(story)
    chap = story.chapters()
    chapters = "\n".join(f"{mmss(t)} {name}" for t, name in chap) if len(chap) >= 3 else ""
    credit_block = []
    for m in music:
        credit_block.append(m["attribution"].split("\nSource:")[0] if "\nSource:" in m["attribution"] else m["attribution"])
    credit_txt = "\n\n".join(credit_block)
    short_credit = "; ".join(f"\"{m['title']}\" by {m['author']}" for m in music)
    short_credit = f"Music: {short_credit} (incompetech.com), CC BY 4.0" if music else ""
    sources = "\n".join(f"• {s}" for s in d.get("sources", []))
    support = d.get("support_note")
    desc = [yt.get("hook", d.get("topic", "")), "", yt.get("summary", "")]
    if chapters: desc += ["", "⏱ CHAPTERS", chapters]
    if sources: desc += ["", "📚 SOURCES", sources]
    if d.get("disclaimer"): desc += ["", d["disclaimer"]]
    if support: desc += ["", "💛 " + support]
    desc += ["", "🎵 CREDITS", credit_txt, "Sound effects: Kenney (kenney.nl) and isaiah658, CC0", "Narration voice: AI-generated (Kokoro TTS)", "", " ".join(yt.get("hashtags", []))]
    titles = "\n".join(f"{i+1}. {t}" for i, t in enumerate(yt.get("titles", [d.get("title", "")])))
    dur = mmss(story.total)
    md = f"""# Upload Kit: {d.get('title')}

Generated automatically by Video Studio. Copy and paste each box.

| File | Use it for |
|---|---|
| `../{slug}.mp4` | YouTube full video ({dur}, 16:9) |
| `../{slug}-teaser-vertical.mp4` | YouTube Short + Instagram Reel (9:16) |
| `thumbnail.jpg` | YouTube thumbnail (1280×720) |
| `reel-cover.jpg` | Instagram Reel cover |
| `captions.srt` | Optional YouTube subtitle file (captions are already burned into the video) |

---
## 1. YouTube: full video

**Title options**
{titles}

**Description**
```
{chr(10).join(desc).strip()}
```

**Tags**
```
{', '.join(yt.get('tags', []))}
```

**Settings**
| Setting | Choose |
|---|---|
| Audience | {'Yes, made for kids' if d.get('made_for_kids') else "No, it's not made for kids"} |
| Altered or synthetic content | Yes (AI narration voice) |
| Category | {yt.get('category', 'Education')} |
| Language | English |
| Chapters | Created automatically from the timestamps in the description |
| Thumbnail | `thumbnail.jpg` (needs a verified channel) |
| End screen | Last 6 seconds (end card) |

---
## 2. YouTube Short
- File: `{slug}-teaser-vertical.mp4`
- Title: `{yt.get('short_title', d.get('title', '') + ' #shorts')}`
- Description:
```
{yt.get('short_description', yt.get('hook', ''))}
Full video on the channel 👆

{short_credit}
Narration voice: AI-generated

{' '.join(yt.get('hashtags', []))} #shorts
```
- Set **Related video** = the full video (upload the full video first).

---
## 3. Instagram Reel
- File: `{slug}-teaser-vertical.mp4` (Reels can't be longer than 3 minutes)
- Cover: `reel-cover.jpg`
- Caption:
```
{ig.get('caption', yt.get('hook', ''))}

{short_credit}
🎙 AI narration

{' '.join(ig.get('hashtags', yt.get('hashtags', [])[:5]))}
```
- Advanced settings → **AI label: ON** (realistic AI-generated voice)
- Put the YouTube link in your bio.

---
## 4. Credits and licences
| Asset | Licence | Credit needed? |
|---|---|---|
""" + "\n".join(f"| Music: \"{m['title']}\" by {m['author']} | {m['license']} | {'**Yes, required** (in every description and caption)' if m['required'] else 'No'} |" for m in music) + """
| Sound effects (Kenney, isaiah658) | CC0 | No |
| Kokoro TTS voice | Apache 2.0 | No (commercial use allowed). We disclose "AI narration". |
| Fonts (Anton, Caveat, Noto Sans) | SIL OFL | No |
| Animation, script | Yours | n/a |

**If you get a Content ID claim on Kevin MacLeod music:** dispute it, choose "I have a license", and paste the credit line. CC BY music is sometimes claimed by mistake.

---
## 5. Before publishing
- [ ] Watch the full video once with sound
- [ ] Description pasted (credits included)
- [ ] Thumbnail uploaded
- [ ] Audience setting chosen
- [ ] AI label on (YouTube and Instagram)
- [ ] Short linked to the full video
"""
    open(os.path.join(up, "UPLOAD-KIT.md"), "w").write(md)
    print("  upload kit ->", up)

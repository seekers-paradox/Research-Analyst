"""Paths, asset catalog and automatic credit lines."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "vendor")
LIB = os.path.join(VENDOR, "stickman-video-director", "skills", "directing-stickman-videos", "assets", "b-audio-library")
KOKORO = os.path.join(VENDOR, "kokoro")
_cat = None
def catalog():
    global _cat
    if _cat is None:
        _cat = {a["id"]: a for a in json.load(open(os.path.join(LIB, "catalog.json")))["assets"]}
    return _cat
def music_path(track_id): return os.path.join(LIB, catalog()[track_id]["path"])
def music_list():
    return [(a["id"], a["title"], a["tags"], round(a["duration"])) for a in catalog().values() if a["kind"] == "music"]
def music_used(story):
    ids = []
    for m in story.d.get("music", []):
        if m["track"] not in ids: ids.append(m["track"])
    return ids
def music_credit_full(story):
    out = []
    for tid in music_used(story):
        a = catalog()[tid]; lic = a["license"]
        out.append({"title": a["title"], "author": a["author"], "license": lic["id"], "url": lic["url"],
                    "attribution": lic.get("attribution", f"\"{a['title']}\" {a['author']}"), "required": lic.get("attribution_required", False)})
    return out
def credit_lines_short(story):
    ms = music_credit_full(story)
    lines = []
    if ms:
        by = {}
        for m in ms: by.setdefault((m["author"], m["license"]), []).append(m["title"])
        for (author, lic), titles in by.items():
            t = ", ".join(f"“{x}”" for x in titles)
            lines.append(f"Music: {t} by {author}" + (" (incompetech.com)" if author == "Kevin MacLeod" else "") + f" · {lic.replace('-', ' ').replace('CC BY 4.0','CC BY 4.0')}")
    lines.append("Narration: AI voice (Kokoro TTS)")
    return lines

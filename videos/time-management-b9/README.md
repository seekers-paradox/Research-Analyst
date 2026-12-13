# Where Did My Day Go? (B9 whiteboard, 16:9)

A ~60 s whiteboard-animation explainer on time management (urgent vs important, Eisenhower matrix,
big rocks, time blocking), made with style **B9 · Whiteboard Animation** from
[`stickman-video-director`](../../stickman-video-director) (MIT).

| File | Purpose |
|---|---|
| `script.json` | Approved narration, one caption line per entry, grouped into 6 scenes |
| `narrate_chapters.py` | Records each scene with Edge TTS (`en-US-BrianNeural`, +0% rate) and joins them with 2.7 s scene pauses |
| `audio/narration_chapters.wav`, `audio/chapter_timings.json` | Recorded narration and word-level timings everything is synced to |
| `render.py` | Project-local renderer (B9 look + acting): single-pen stroke drawing, 8 editor-style drags (goal box, 4 task cards, 2 rocks, focus block), an expressive main character per scene driven by `../lib/stickman_rig.py` (drawn on, then acts on cue words), captions; 1920×1080 @ 30 fps |
| `mix.py` | Mixes narration, background music and sound effects into the final MP4 |
| `strokes.json`, `stroke-schedule-review.json` | Stroke log and one-pen check result (0 overlapping strokes) |
| `events.json` | Drag record, sound-effect cue times, scene cut times |
| `out/where-did-my-day-go.mp4` | Final video (59.2 s, −17 LUFS) |

## Re-render

Needs Python 3 with Pillow, ffmpeg and (for narration only) `pip install edge-tts`.

```sh
python3 render.py --from 0 --to 59.18 --out out/full_silent.mp4
python3 mix.py out/full_silent.mp4 out/where-did-my-day-go.mp4 59.18
```

`render.py --frames 15.0,33.5` writes single PNG check frames instead.

## Music and sound credits

Music: "Getting it Done" Kevin MacLeod (incompetech.com)
Licensed under Creative Commons: By Attribution 4.0 License
http://creativecommons.org/licenses/by/4.0/
Edits: trimmed to the video length, lowered under narration, faded in/out.

Sound effects (all CC0 1.0, no attribution required): Interface Sounds by Kenney; swish by artisticdude (OpenGameArt);
bubble pop from "40 CC0 water / splash / slime SFX" by rubberduck (OpenGameArt).

The style's usual music (*Tiptoes* by Myuu) wasn't used because it couldn't be downloaded in the production environment.

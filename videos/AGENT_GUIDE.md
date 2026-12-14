# Agent guide: build a new animated Short from a story idea

This repo turns a story idea into an upload-ready YouTube Short (9:16, 1080x1920, 30 fps, ≤ 60 s). It uses a
bold-ink stickman look, two recurring characters, word-synced acting, music, sound effects and automatic QA.
Everything renders locally with Python (Pillow, numpy) and ffmpeg. Follow the steps in order. The approved
reference is `videos/short01v2-couch-trap/`: copy its patterns.

## 0. Setup (once per machine)
```bash
pip install edge-tts numpy pillow        # plus ffmpeg/ffprobe on PATH
cp .env.example .env                     # optional: put ELEVENLABS_API_KEY=... in .env (git-ignored)
```

## 1. Create the project
```bash
python3 videos/make.py new short02-<topic>      # copies videos/_template (a working 3-shot example)
```
Folder layout: `script.json` (dialogue + publishing fields), `render.py` (the animation), `storyboard/STORY.md`,
`storyboard/make_storyboard.py`. Generated: `audio/`, `events.json`, `out/`, `UPLOAD.md`.

## 2. Story first (`storyboard/STORY.md`)
Write the story before any code. A good Short has:
- **Hook (0–2 s):** a relatable pain, said aloud and shown in a text card in the first second.
- **Escalation:** a comic beat, such as a time skip, a shock, or a problem that turns into a monster.
- **Low point:** the character gives up ("I can't do all of this").
- **Turn:** the mentor friend gives ONE simple, named rule.
- **Payoff:** we see the rule work, ideally with a twist such as "you did 25 minutes".
- **Loop ending:** the last shot echoes the first, so a rewatch feels seamless. The end card states the rule.

Constraints: 30–45 s; 8–12 shots; a cut or camera change every 2–4 s; 9–12 short spoken lines (≤ 10 words each).
Characters: `main` (tuft hair, red scarf) learns; `friend` (spiky hair, glasses, yellow tie) is the mentor and
roommate who enters from the kitchen door. The set is the living room (`ink_living_room(sky, door=True)`).

## 3. Storyboard and approval
Edit `storyboard/make_storyboard.py` (one panel function per shot; helpers are in `lib/storyboard.py`: `actor`, `arrow`,
`todo`, `card`, `note`, `mug`, `timer_face`, `clock_face`, `speed_lines`, `darken`). Then run it:
```bash
python3 videos/short02-<topic>/storyboard/make_storyboard.py     # -> storyboard_p1.png, p2.png
```
**Show the sheets to the user and wait for approval before animating.** Changes are cheap here and expensive later.

## 4. Script and voices (`script.json`)
- `lines`: `{shot, speaker: main|friend, voice: <Edge voice>, at: earliest start (s), text}`. Lines never overlap:
  a line starts at `at`, or 0.25 s after the previous one if that is later.
- **Voices:** Edge TTS by default (free): main `en-US-AndrewNeural`, friend `en-US-ChristopherNeural`.
- **ElevenLabs (better quality):** set
  `"tts": {"provider": "elevenlabs", "model": "eleven_multilingual_v2", "voices": {"main": "<voice_id>", "friend": "<voice_id>"}}`.
  - Optional `"settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}`.
  - Per line, `"provider"` or `"eleven_voice"` override the defaults.
  - The key comes ONLY from the environment variable `ELEVENLABS_API_KEY` (or the git-ignored `.env`).
  - Without a key, the Edge `voice` of each line is used, with a warning (`"fallback": "none"` makes this fail instead).
  - Lines are cached by content, so editing one line re-voices only that line.
- Publishing fields:
  - `title` (≤ 60 chars), `description`, `hashtags`, `pinned_comment`, `slug`.
  - Cover: `cover_t` (time of the cover frame), `cover_text` (2 short lines), `cover_y`.
  - `rate` (`"+6%"` speaks a bit faster); `tail` (seconds after the last line, for the end card).

```bash
python3 videos/make.py short02-<topic> --only voice     # -> audio/chapter_timings.json (word timings)
```

## 5. Animate (`render.py`)
Keep the template's order: story clock → background → characters → world props → screen-space effects → camera → music → SFX → `render()`.

**Timing:** anchor everything to spoken words with `w(shot, 'word', nth=0)` (the start of that word). Shot starts are
variables (`S2 = w(2, 'Wait') - 0.25`), so a re-voiced line moves the whole animation with it. Never hard-code seconds
that depend on speech.

**Characters:** `ink_character(t_live, keys, x, ground, r, INK_MAIN|INK_FRIEND, speech=E.speech_of(speaker=...), mirror=True for friend, seat_h=1.6*R_ when sitting)`.
Each key is a dict. `t` is the ARRIVAL time; the move happens during `[t - dur, t]`. A key without `pose` keeps the previous pose.
- **pose:** `idle relaxed hips proud point point_up present think shrug celebrate yes wave reach hold hold_phone read watch facepalm scratch fists angry panic sad shock shy tired`, plus sitting `sit sit_phone sit_relax sit_slump sit_wave sit_read`.
- **emotion:** `neutral happy excited proud determined thinking confused surprised scared sad bored tired frustrated angry embarrassed love`.
- **Moves:**
  - `x=` walks to x, with `walk_dur`; use `walk_dur=0.05` to reposition off-screen or at a cut.
  - `face='left'|'right'` turns the character; `hop=True` adds a jump.
  - `look=(dx, dy)` sets where the eyes look.
  - `r_ik=1, r_target=(x, y)` makes the right hand reach a world point (`l_` for the left hand).
- **Hands and props:** `r_hand='open'|'fist'|'point'|'hold'`; `r_prop='phone'|'book'` (or `None` to drop).
- **Pacing:** big moves need `dur` ≥ 0.35–0.5. Start a reach right after a cut, not across it.
- **Helpers:** `hand_at(actor, t)` gives a hand's world position (to put notes, mugs or a high-five there).
  The actor is `CW.ACTORS[-1]`, taken right after `ink_character`.

**Effects (`lib/ink_fx.py`):**
- **Camera:**
  - `cut(t, x, y, zoom)`: a hard cut.
  - `push(arrive_t, x, y, zoom, dur)`: a slow move.
- **Screen space:**
  - `card(t0, t1, 'TEXT', y, col)` and `end_card(t0, 'THE RULE.')`
  - `wipe(t0)`, with the cut at about t0 + 0.16
  - `speed_lines(cx, cy, t0, t1)`
  - `dim(t0, t1)` (darken the frame)
  - `phone_insert(t_in, t_out, lines, tap_at)`
  - `countdown(t0, t_end, t1)`
  - `overlay(t0, t1, fn)` for any custom `fn(d, t)`
- **World props:** append `OBJECTS.append(dict(kind='fn', t0, t1, fn=draw, front=True))` with `draw(d, t)` using
  `note`, `mug`, `phone_flat`, `clock_spin`, `impact`, `timer_face`, or the ink pen (`shape`, `stroke`, `rrect_pts`, `ell_pts`).
  Coordinates are logical 720x1280; sofa seat y = 756, floor/ground = 890.
- **Colours:** `GREEN` (the rule / success), `RED` (problem), `PURPLE` (time skip), `BLUE`, `NOTE_Y`, `INK`.

**Music:** `MUSIC += [dict(track='bgm-…', t0, t1, vol, fin, fout, offset)]`. Cut the music on the shock and bring in a
new track for the payoff. Tracks are in `stickman-video-director/skills/directing-stickman-videos/assets/b-audio-library/audio/music/`.
- Light / comic: fluffing-a-duck, quirky-dog, monkeys-spinning-monkeys, carefree, easy-lemon.
- Momentum: getting-it-done, jaunty-gumption.
- Tension: sneaky-snitch, investigations.

**Sound effects:** `sfx(name, t, vol)`, `ticking(t0, t1)`, `footsteps(t0, n)`, `page_flips(times)`. Every visible action gets a sound.
Available names: `pop whoosh swish ding select click tap thunk drop unroll tick boing scratch step step2 shrink beep flip flip2 flip3 book clap buzz rip rumble`.
Add `sfx('pop', ~0.2)` for the hook (QA checks for it).

**Iterate on stills:**
```bash
cd videos/short02-<topic> && python3 render.py --frames 1,5.5,12 --safe     # out/frame_*.png; red = Shorts UI zones
python3 videos/lib/motion_qa.py videos/short02-<topic> --sheet               # acting check while blocking
```

## 6. Build and QA
```bash
python3 videos/make.py short02-<topic> --jobs 4     # voice -> render -> mix -> qa -> cover -> UPLOAD.md
```
The command exits non-zero if QA fails. All 9 checks in `out/qa.json` must PASS:
- format: 1080x1920, 30 fps, has audio, ≤ 60 s
- loudness: −14 LUFS ±1.5, true peak ≤ −1 dBFS
- hook in the first second; music credit found
- motion check clean

If the motion check flags something, fix the animation (longer `dur`, an in-between key, start the move after the cut).
Use `out/motion_flags.png` to see the problem. **Never loosen QA thresholds or skip checks.**
Then look at frames from the final mp4 (e.g. a contact sheet) before calling it done.

## 7. Deliver
- Outputs: `out/<slug>.mp4` and `out/cover.png`, plus `UPLOAD.md` (title, description with all music/SFX/voice credits, checklist).
- Commit the project folder (the mp4 and cover are small enough). `video_silent.mp4`, segments and frames are git-ignored.

## Rules
- Story → storyboard → **approval** → animation. Don't skip the approval.
- Keep the characters, set, fonts and caption style consistent (channel identity: `videos/PRODUCTION.md`).
- Original stories only. Don't recreate existing shows or characters.
- Secrets: API keys go in environment variables or the git-ignored `.env`. Never put them in `script.json`, code, commits or chat.
- New reusable effects go into `lib/ink_fx.py` (with a docstring), not copy-pasted between projects. Re-check
  `short01v2-couch-trap` still renders the same after changing shared code (`render.py --frames ...` before/after).
- Synthetic voices: answer "Yes" to YouTube's altered/synthetic content question. With ElevenLabs, follow your plan's
  terms (as far as we know, the free tier requires attribution and does not allow commercial use; check the current ElevenLabs terms).

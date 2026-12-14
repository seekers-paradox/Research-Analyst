# Shorts production guide (free tools only)

> Agents (and people) building a new Short: follow `videos/AGENT_GUIDE.md`. This file holds the channel and production notes.

## Make a new Short
1. `python3 videos/make.py new short02-<topic>` (copies `videos/_template`, a working 3-shot example).
2. Write `script.json`:
   - **Dialogue lines:** `speaker` is `main` or `friend`. `at` is the earliest start time in seconds.
   - **Publishing fields:** `title`, `description`, `hashtags`, `cover_t` / `cover_text`, `music`.
3. Run `python3 videos/make.py short02-<topic> --only voice` to get exact word timings in `audio/chapter_timings.json`.
4. Edit `render.py`:
   - **Acting keys:** pose, emotion, `x` walks, `r_target` reaches, `r_prop`, `hop`.
   - **Effects (`lib/ink_fx.py`):** `card`, `end_card`, `wipe`, `speed_lines`, `dim`, `phone_insert`, `countdown`, `note`, `impact`, ...
   - **Camera:** `cut(t, x, y, zoom)` / `push(t, x, y, zoom, dur)`.
   - **Sound:** `SFX`.
   - **Timing:** anchor every beat to a word with `w(shot, 'word', nth)`, so the acting stays in sync when you change the script.
5. Check stills: `python3 render.py --safe --frames 1,5,10`. The red zones are covered by the YouTube Shorts UI, so keep text out of them.
6. Run `python3 videos/make.py short02-<topic>`. It does voices (if the script changed), render (in parallel), mix, QA, cover and `UPLOAD.md`.
7. Upload `out/<slug>.mp4`, paste from `UPLOAD.md`, and set the cover.

## What `make.py` guarantees (QA in `out/qa.json`)
- 1080x1920, 30 fps, ≤ 60 s, audio present.
- Loudness of −14 LUFS ±1.5 (YouTube's reference) and true peak ≤ −1 dBFS.
- Music ducks automatically under speech (sidechain).
- Credit text for the music is found and written into the description.
- **Motion check** (`lib/motion_qa.py`, run by the QA step): samples every cartoon character at 30 fps and flags hand detours, hands starting the wrong way, hand jumps, elbow pops, crossed forearms, body snaps, walk arms swinging in step, and sliding feet. It writes `out/motion_qa.json`, plus `out/motion_flags.png` (5 frames around each flag) when something is flagged. Run it alone while blocking out poses: `python3 videos/lib/motion_qa.py videos/short02-<topic> --sheet`. Fix flags by lengthening `dur` on big moves, or by adding an in-between key. Don't loosen the thresholds.

## Storytelling workflow (from Short 1 v2 on)
1. **Story first:** write `storyboard/STORY.md` with the arc (hook, problem, low point, turn, payoff, loop ending) and a shot list.
2. **Storyboard:** `storyboard/make_storyboard.py` draws the key frames with the real engine. Get it approved before animating.
3. **Voices:** `make.py <project> --only voice`, then time every acting key to the spoken words with `E.w(shot, word)`.
4. **Animate in shots:** a camera cut is an instant move (`E.cam(t, x, y, zoom, dur=0.001)`). Inserts, wipes, speed lines and cards are screen-space `CARDS.append(dict(kind='fn', t0, t1, fn=lambda d, t: ...))`. Props, monsters and effects in the room are world-space `OBJECTS.append(dict(kind='fn', ..., front=True/False))`.
5. **Music follows the story:** `MUSIC += [dict(track, t0, t1, vol, fin, fout, offset)]`, e.g. cut at the shock and switch track for the momentum part. Credits for every track and every CC BY sound effect go into `UPLOAD.md` automatically.
6. **Sound effects:** `make.py` `SFXF` maps names to library files. `lib/gen_sfx.py` makes the channel's own (buzz, rip, rumble), which need no licence.
7. **QA:** the motion check ignores frames at camera cuts and one-frame turns (both are edits, not motion). Everything else must be clean.

## Building blocks (`videos/lib`)
| file | what |
|---|---|
| `ink.py` | **Bold ink look (default)**: hand-drawn stickmen with thick brush lines that "boil" (re-drawn 10×/s, like hand animation); each limb is one smooth curve through the elbow/knee that flexes with motion (the middle lags behind fast moves); hands swing on arcs; big walk arm swing. `ink_living_room(sky)` is the fully drawn set. Use `ink_character(...)` with `INK_MAIN` / `INK_FRIEND` |
| `color_world.py` | Colour cartoon look: filled characters, sets (`living_room`, `bedroom`, with day/night sky), title cards, timer, checklist, end card, word-by-word captions in the safe zone, parallel render |
| `toon.py` | Posing/acting engine shared by both looks, plus the filled cartoon body (alternative look): bean torso with shoulders, neck, curved tapered limbs, mitten hands (open/fist/point/hold), big eyes and filled mouths. Asymmetric pose library with hands reaching body points (chin, cheeks, hips). Hands travel in straight lines while elbows turn smoothly to their new side (outward and downward for hands in front of the body), follow-through, idle sway, talk gestures, planted-feet walk. See `lib/toon_pose_sheet.png` |
| `stickman_rig.py` | Acting rig: 25+ poses (incl. sit / read), 16 emotions, IK reaching, props, walk cycle, lip sync, hops |
| `ink_fx.py` | Shared story effects for the ink look: cuts/pushes, wipes, cards, end card, speed lines, dimming, phone insert, timers, notes, mug, impact burst, SFX patterns |
| `storyboard.py` | Storyboard sheets drawn with the real engine (panel helpers + page layout) |
| `narrate_dialogue.py` | Multi-voice dialogue: Edge TTS (free) or ElevenLabs (`tts.provider`), word timings tagged by speaker, per-line cache |
| `b9engine.py` | Whiteboard (B9) look and shared timing/camera |

## Channel identity (keep consistent)
- **Main character:** tuft hair, red scarf (ink look; the cartoon look adds an orange shirt). Voice `en-US-AndrewNeural`.
- **Mentor friend:** spiky hair, glasses, yellow tie (the cartoon look adds a blue shirt). Voice `en-US-ChristopherNeural`.
- **Format:** 30–45 s.
  - **Hook:** a relatable problem in the first 1–2 s, with a title card.
  - **Comic beat:** a time skip or shock.
  - **The fix:** one named rule in a green card.
  - **Payoff:** a checklist tick.
  - **End card:** the rule plus "FOLLOW FOR MORE".
- **Captions:** Fredoka Bold, white with a dark outline. Main's spoken word turns yellow; the friend's turns cyan.

## Licensing
- **Code:** yours. The upstream stickman-video-director is MIT.
- **Font:** Fredoka (SIL OFL), license in `assets/fonts`.
- **Music:** Kevin MacLeod, CC BY 4.0. Attribution is required; `UPLOAD.md` includes it.
- **Sound effects:** CC0.
- **Voices:** Microsoft Edge TTS (free online service, no API key), or ElevenLabs (API key in `ELEVENLABS_API_KEY`). Check your ElevenLabs plan's terms; as far as we know, the free tier requires attribution and is non-commercial. `UPLOAD.md` names the voice provider. Disclose synthetic voices when YouTube asks about altered or synthetic content.

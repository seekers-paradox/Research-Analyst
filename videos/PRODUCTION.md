# Shorts production guide (free tools only)

## Make a new Short
1. `cp -r videos/_template videos/short02-<topic>`
2. Write `script.json`:
   - **Dialogue lines:** `speaker` is `main` or `friend`. `at` is the earliest start time in seconds.
   - **Publishing fields:** `title`, `description`, `hashtags`, `cover_t` / `cover_text`, `music`.
3. Run `python3 videos/make.py short02-<topic> --only voice` to get exact word timings in `audio/chapter_timings.json`.
4. Edit `render.py`:
   - **Acting keys:** pose, emotion, `x` walks, `r_target` reaches, `r_prop`, `hop`.
   - **Overlays:** `title_card`, `checklist`, `timer`, `end_card`.
   - **Camera:** `E.cam(...)`.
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

## Building blocks (`videos/lib`)
| file | what |
|---|---|
| `ink.py` | **Bold ink look (default)**: hand-drawn stickmen with thick brush lines that "boil" (re-drawn 10×/s, like hand animation); each limb is one smooth curve through the elbow/knee that flexes with motion (the middle lags behind fast moves); hands swing on arcs; big walk arm swing. `ink_living_room(sky)` is the fully drawn set. Use `ink_character(...)` with `INK_MAIN` / `INK_FRIEND` |
| `color_world.py` | Colour cartoon look: filled characters, sets (`living_room`, `bedroom`, with day/night sky), title cards, timer, checklist, end card, word-by-word captions in the safe zone, parallel render |
| `toon.py` | Posing/acting engine shared by both looks, plus the filled cartoon body (alternative look): bean torso with shoulders, neck, curved tapered limbs, mitten hands (open/fist/point/hold), big eyes and filled mouths. Asymmetric pose library with hands reaching body points (chin, cheeks, hips). Hands travel in straight lines while elbows turn smoothly to their new side (outward and downward for hands in front of the body), follow-through, idle sway, talk gestures, planted-feet walk. See `lib/toon_pose_sheet.png` |
| `stickman_rig.py` | Acting rig: 25+ poses (incl. sit / read), 16 emotions, IK reaching, props, walk cycle, lip sync, hops |
| `narrate_dialogue.py` | Multi-voice dialogue with Edge TTS, with word timings tagged by speaker |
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
- **Voices:** Microsoft Edge TTS (free online service, no API key). Disclose synthetic voices when YouTube asks about altered or synthetic content.

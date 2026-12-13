# Expressive stickman rig

`stickman_rig.py` is a reusable, code-only puppet for whiteboard-style videos (no image or video APIs).

- **Skeleton:** head, neck, torso, shoulders/elbows/hands, hips/knees/feet. A pose is a set of joint angles
  (0° = down, 90° = screen-right, 180° = up; elbows/knees are relative to their parent limb).
- **Poses (19):** idle, wave, point, think, shrug, celebrate, sad, shock, angry, facepalm, watch, panic, proud,
  tired, scratch, shy, fists, reach, hold.
- **Emotions (16):** neutral, happy, excited, proud, sad, angry, surprised, scared, confused, embarrassed, tired,
  frustrated, thinking, bored, determined, love: eyes, brows, mouth and extras (! ? sweat tear blush anger
  steam zzz sparkles hearts dots).
- **Life layer:** breathing, random blinks, wave/flail cycles, bouncing, angry shake, and one-shot hops with
  anticipation crouch, stretch and landing squash. Mouth `talk` (0–1) is available for lip sync.
- **Acting:** `Timeline([dict(t=, pose=, emotion=, dur=, hop=, x=, look=...)], x0, mirror=)` reaches each pose
  at `t` with a small cartoon overshoot; `mirror=True` makes the character face left.

`emotion_sheet.py` renders `emotion_sheet.png` (all emotions on matching poses) for review.

In a video the character is first drawn on stroke by stroke by the B9 single pen, then the live rig takes
over (see `hero()` in `../time-management-b9/render.py`). The continuous acting goes beyond strict B9, where
drawing is the only action, so treat this as a custom "B9 + acting" style.

## Phase 1 additions

- `b9engine.py`: shared whiteboard engine. `setup(__file__, aspect='9:16')`, `Pen`, `hero()` / `actor()`, `cam()` zooms and pans, captions that wrap, `run()`.
- `color_world.py`: colourful cartoon look on the same rig and timing.
  - Characters are filled shapes with skin, clothes and outlines: `MAIN` / `FRIEND` looks, `character()`.
  - Painted sets: `bedroom(sky=0..1)`, where the window goes from day to night.
  - Pop-in `title_card()`s.
  - Shorts captions that highlight each word in yellow as it's spoken.
  - `render()`.
- `narrate_dialogue.py`: multi-voice dialogue (free Edge TTS). Words carry a `speaker`, which drives each character's lip sync via `speech_of(speaker=...)`.
- Rig v2:
  - Two-bone IK hand targets (`r_target`, `r_ik`).
  - Props (`r_prop='phone'|'cup'|'book'`).
  - Automatic walk cycle and facing when keys move `x`.
  - Lip sync.
  - Looks: hair `tuft|spiky|bun`; accessories `scarf|tie|glasses|cap`.

Examples: `../phase1-test-916` (whiteboard) and `../phase1-color-916` (colour).

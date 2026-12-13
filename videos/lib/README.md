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

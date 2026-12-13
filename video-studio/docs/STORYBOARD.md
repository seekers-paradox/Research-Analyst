# Storyboard reference (`story.json`)

Each video is one folder in `projects/<slug>/` with a single `story.json`. The engine turns it into the video, soundtrack, teaser and upload kit. Example: `projects/why-we-procrastinate/story.json`.

Canvas is **1920×1080** (16:9). The floor line is at **y = 900**. A standing figure at scale 1 is about 480 px tall (head top ≈ y 420). Captions sit at the bottom (y ≈ 990): keep important things above y ≈ 930.

## Top level

| Key | Meaning |
|---|---|
| `slug`, `title`, `topic` | Names. `slug` = folder name and output file name. |
| `cold_open_title` | Name of the first YouTube chapter (before chapter 1), e.g. `"3 AM"`. |
| `voices` | `{ "narrator": {"voice": "af_heart", "speed": 0.95}, "echo": {"voice": "am_michael", "speed": 0.9, "filter": "tv"} }`. Speaker names are yours to choose; `narrator` captions plainly, others are captioned in quotes. Filters: `tv`, `phone`. |
| `music` | List of cues: `{"track": "bgm-heartbreaking", "from": "scene:title", "to": "card:ch4", "gain": 0.3, "fade_in": 2, "fade_out": 2, "offset": 0, "radio": false}`. Tracks: `python studio.py music`. Music loops with crossfades and ducks under the voice automatically. |
| `tv_on` | Default `true`: the first 2.6 s are a TV power-on. **Start the first scene's lines with `["pause", 0.6]` or more.** |
| `end_card` / `end_card_text` | End card (6 s) with up to 3 lines; credits are added automatically. |
| `burn_captions` | Default `true`. |
| `sources` | List of strings (shown in the YouTube description). |
| `disclaimer`, `support_note` | Optional description lines. Use `support_note` for sensitive topics. |
| `youtube` | `titles[]`, `hook`, `summary`, `tags[]`, `hashtags[]`, `short_title`, `short_description`, `category`. |
| `instagram` | `caption`, `hashtags[]` (3–5). |
| `made_for_kids` | Default false. |
| `thumbnail` | `{"at": "ch2:bias+0.5", "lines": ["WHY DO WE", "PUT IT", "OFF?"], "accent_line": 2, "sub": "it's not laziness", "crop_x": 560, "crop_y": 150}`. The thumbnail shows a 1040×780 crop of that frame starting at (crop_x, crop_y), with the text on the left. |
| `teaser` | `{"segments": [{"from": "scene:cold", "to": "scene:title"}], "title_lines": [...], "tagline": "...", "cta": "...", "end_lines": [...]}`. Without segments the first 55 s are used. Keep the total under 60 s. |
| `max_file_mb` | Default 95 (GitHub's file limit is 100 MB). |

## Global time references (music, teaser, thumbnail)
`"scene:ch2"` (scene start), `"card:ch2"` (that scene's chapter card), `"ch2:bias+0.5"` (a cue inside a scene), `"end"`, `"end_card"`, or a number of seconds.

## Scenes

```json
{"id": "ch1", "chapter": "It's Not Laziness", "setting": "void", "setting_opts": {"spot": 760},
 "lines": [["pause", 0.4], ["narrator", "Procrastination looks like a time problem.", "mood"], ["pause", 0.5]],
 "camera": [[0, [960, 540, 1.0]], ["end", [1200, 540, 1.1]]],
 "elements": [ ... ], "sfx": [["mood", "chime", 0.2]], "ambience": "ticking", "tvoff": false}
```

- `chapter`: if present, a numbered chapter card (2.2 s) plays before the scene and becomes a YouTube chapter.
- `type: "title"` with `title_lines` and `duration`: the big title card.
- `lines`: `["<speaker>", "<text>", "<cue key>"]` or `["pause", seconds]`. **A scene lasts exactly as long as its lines plus pauses.** Give every line a unique cue key within its scene.
- `camera`: keyframes of `[cx, cy, zoom]` (world point shown at the screen centre).
- `ambience`: `ticking` or `birds`.
- `tvoff: true` on the last scene: TV switch-off in its final 1.1 s (leave a 2–3 s pause at the end).

### Scene time expressions (inside a scene)
| Write | Means |
|---|---|
| `2.5` | 2.5 s after the scene starts |
| `"q1"` | when line `q1` starts |
| `"q1.end"` | when line `q1` ends |
| `"q1@but also"` | estimated moment the words "but also" are spoken (by character position) |
| `"q1+0.5"`, `"end-1.1"`, `"start"`, `"end"` | offsets |

**Keyframes** are lists of `[time, value]`. Numbers ease smoothly between keys; poses blend over 0.45 s; text, expressions and flips switch instantly.

### Settings (`setting` + `setting_opts`)
| Setting | Options |
|---|---|
| `bedroom` | `clock` (text or keyframes), `phone_light` (0–1 kf), `shake` (kf), `phone` (bool: phone on nightstand). The bed mattress top is y 712 (lying figure: `pose: "lie"`, `x` ≈ 1020, `y: 712`). |
| `void` | Dark stage with a spotlight. `spot` (x, kf), `lit` (0–1), `base` (RGB). |
| `kitchen` | Radio at (1130, 645), mug at (1480, 670), window on the right. `dim` (0–1 kf). |
| `office` | Desk with laptop at x 960–1240 (screen centre ≈ (1100, 550)), window with city. `dim` kf. Use `pose: "sit"`, `x` ≈ 760. |
| `lab` | Old CRT monitor (screen centre ≈ (1350, 420)) on a desk. Use with `brain`. |
| `casino` | Dark room with twinkling lights. Use with `slot`. |
| `dawn` | Window with a rising sun; `light` (0–1 kf, default rises over the scene). |
| `city` | Night skyline. |
| `dark` / anything else | Plain colour `setting_opts.color`. |

### Elements (drawn in list order; put `string`/`balloon` after the figures they attach to)

**`figure`**: a stickman.
`id` (required), `kind`: `hero` (red glowing heart, the main character) · `plain` · `ex` (beanie hat) · `echo` (broken, flickering "person from the past", with a beanie) · `little` (younger self with teddy).
`x` (number or kf), `y` (default 900), `scale`, `walk` (kf of x; uses a walk cycle while moving), `pose` (kf), `expr` (kf), `flip` (kf/bool, faces left), `heart` (number/kf 0–1, or `"flicker"`/`"beat"`), `pulses` (times the heart jumps), `fade` (kf 0–1, fades into the background), `glitch` (echo, kf 0–1), `hold`: `phone`/`mug`, `grab`: `"handle:<slot id>"` (hand follows a slot lever), `from`/`to`, `flicker_in` (time).
Poses: `stand sad look_down realize healing reach reachL pull tugged untie balloon release sit sit_phone lie lie_look teddy remember hold_up point wave think shrug cheer facepalm slump`.
Expressions: `neutral sad lonely missing remember realize healing smile closed look`.
Attach points other elements can use: `fig:<id>` (heart), `hand:<id>`, `lhand:<id>`, `head:<id>`.

**`string`**: the glowing red string. `from_pt` / `to_pt`: an attach point or `[x, y]` (also `mem:<id>`, `dot:<cycle id>`). Options: `grow` `[t0, t1]`, `level` (kf), `sag`, `tug` (time it starts periodic tugging), `yanks` (times of a sharp yank), `wobble`, `width`, `from`/`to`.

**`memory`**: a polaroid memory. `kind`: `dance laugh umbrella door self future routine`. Options: `at` `[x, y]`, `size` `[w, h]` (300×210), `appear`, `origin` (blooms out from here), `fade` `[t0, t1]` (drains to gray), `gone` `[t0, t1]`, `gray` (fixed), `flicker` `[t0, t1]`, `slam` (shake on appear), `moves`: `[{"at": t, "to": [x, y], "scale": 2.5, "dur": 0.7}]`.

**`text`**: `text`, `at`, `style`: `hand` (handwriting, default) · `big` (poster font) · `body`. Options: `size`, `color` (`line` `ink` `dim` or RGB), `glow` (red accent), `strike` (time of a red strike-through), `ui` (ignore camera), `from`/`to`.

**`label`**: citation bar at the top: `title`, `sub`, `from`, `to`. **Use one whenever the narration cites research.**

**`checklist`**: thought cloud with ticked items: `items[]`, `ticks[]` (times), `at`, `size`, `bubble_from` (e.g. `head:hero`), `from`, `to`.

**`brain`**: brain on the lab monitor: `at`, `scale`, `draw` `[t0, t1]`, `regions: [{"name": "reward", "at": "q@reward", "dx": 10, "dy": 40, "r": 34, "label_at": [1180, 600]}]`, `header`, `cite`.

**`phone`**: big phone close-up: `at`, `from`, `to`, `content`: `echo` / `feed` / `text` (with `lines[]`), `photo_at`, `thumb_at`.

**`bubble`**: notification bubble: `at`, `text` (string or kf), `w`, `size`, `from`, `to`.

**`slot`**: slot machine with lever: `id`, `at`, `start` (`"HXH"`), `pulls: [{"at": t, "result": "HHH"}]` (H = heart, X = cross, - = blank), `from`, `to`. Figures can `grab: "handle:<id>"`.

**`cycle`**: two-node loop diagram: `left`, `right` (has a heart), `at`, `r`, `speed`, `from`, `to`. The moving dot is `dot:<id>`.

**`balloon`**: red balloon held by `holder` (figure id): `from`, `release` (time it floats away).

**`film`**: scrolling film strip of memories: `from`, `y`, `kinds[]`.

**`notes`**: music notes rising from `at`: `from`, `to`.

**`heart`**: standalone beating heart icon: `at`, `size`, `from`, `to`.

**`fx`**: `static` (kf 0–1), `glitch` (kf 0–1).

### Sound effects (`sfx`: `[time, name, gain, (duration)]`)
`heartbeat buzz static static_short static_rise piano_low piano_note creak chime chime_low chime_high whoosh tv_on tv_off projector whirr musicbox jackpot drone beep beep_high ding_down click switch tick glitch glitch2 pluck scratch tap pop error confirm slam lever stop bell step thud glass`.
Chapter-card swooshes, TV on/off and ambience are added automatically. Long ones (`projector drone whirr static_rise whoosh creak`) take a duration.

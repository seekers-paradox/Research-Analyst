# Video Studio: instructions for Claude

This folder turns a **topic** into a finished, upload-ready faceless video:
- a 16:9 YouTube video
- a 9:16 teaser for Shorts and Reels
- a thumbnail, a captions file and an upload kit (titles, description, chapters, sources, credits, settings)

The look is a retro-TV stickman animation. Narration is free (Kokoro TTS), and the music and sound effects come with licences.

When the user gives a topic (for example "make a video about why we overthink", or `/make-video <topic>`), follow **the workflow below** end to end. The user is not technical:
- Explain in plain words.
- Don't ask them to run commands.
- Ask only for real decisions.

## Setup (once per machine or container)
`bash setup.sh`. It installs the Python packages, downloads the licensed audio library (from the kaomei/stickman-video-director repo) and the Kokoro voice model (from GitHub releases). It needs `ffmpeg`.

## Workflow

### 1. Brief
Confirm with the user in one message, offering defaults they can just accept:
- **length**: default 60–120 s; 3–5 min for "deep dive"
- **tone**: calm/serious or light/funny
- **narrator**: `af_heart` warm female, or `am_michael` calm male; other Kokoro voices exist
- **format**: always both 16:9 and a vertical teaser

If the user says "you decide", decide and move on.

### 2. Research (accuracy rules: non-negotiable)
- Use well-established, citable research. For each claim note author, year and journal in `sources`.
- Mark how strong each claim is. Say "in one study" for single studies.
- **Avoid pop-psych oversimplifications**: "dopamine hit", "X is literally an addiction", fixed personality types, diagnosing people.
- Never invent studies, numbers or quotes. If unsure, leave the claim out.
- Sensitive topics (relationships, mental health, abuse, grief):
  - Add a `support_note` and a gentle end card.
  - Never give medical advice.
  - Add a `disclaimer`.

### 3. Script
- Write `projects/<slug>/SCRIPT.md`: a hook question in the first 5 s, then chapters, with narration, what's on screen and the sound for each beat.
- Spoken pace is about 150 words per minute (Kokoro at speed 0.92–0.95).
- Structure: cold open (a relatable moment) → title card → 2–5 chapters → a takeaway → end card.
- Don't explain everything in the first 30 s; build to a twist or insight.
- **Send the script to the user for approval before animating**, unless they said to go ahead without review.

### 4. Storyboard
- `python studio.py new <slug> "<Title>"`, then write `projects/<slug>/story.json`. Read `docs/STORYBOARD.md` and the example `projects/why-we-procrastinate/story.json`.
- Animate every narration beat: pose and expression changes on the words, handwritten keywords, a `label` with the citation whenever research is mentioned.
- Use the red heart and string as the emotional throughline.
- Reuse the visual metaphors in the engine (memory polaroids, string, slot machine, brain scan, loop diagram, balloon, phone close-up, thought checklist) and the settings (bedroom, office, kitchen, lab, void, dawn, casino, city).
- Choose music with `python studio.py music`: sad/serious → `bgm-heartbreaking`; hopeful ending → `bgm-morning`; warm voiceover → `bgm-easy-lemon`; curious → `bgm-investigations`.
- Only use tracks from the library, so the licence and credit are known.
- Fill in the `youtube`, `instagram`, `thumbnail` and `teaser` blocks.

### 5. Build and check (quality loop)
- `python studio.py voices projects/<slug>` (narration and timing).
- `python studio.py validate projects/<slug>`. It must print OK.
- `python studio.py stills projects/<slug>`, then **look at every `build/check/sheet_*.png`**. Fix:
  - overlaps
  - text covering faces
  - things off screen
  - elements appearing at the wrong moment
  
  Re-run until it's clean.
- `python studio.py render ...`, then `audio`, `final`, `teaser`, `kit`. Or `python studio.py build projects/<slug>` for all of it.
- Rendering takes about 4 s of wall time per second of video on 4 CPUs.
- Check frames from `output/<slug>.mp4` (extract them with ffmpeg) and look at the generated thumbnail.
- You can't hear audio. Say so, and ask the user to watch once with sound.

### 6. Deliver
- Send the user the video, the teaser, the thumbnail and `output/upload/UPLOAD-KIT.md`.
- Summarise in plain words: what's in it, the runtime, and the must-do items (music credit, AI label).
- Commit the project folder (`story.json`, `SCRIPT.md`, `output/`). `build/` is ignored.

## Copyright and platform rules (always)
- **Music**: Kevin MacLeod tracks are CC BY 4.0, so credit is *required* in every description and caption. The kit writes the exact attribution from the library catalogue. Never use music from outside the library without checking its licence.
- **SFX**: Kenney and isaiah658, CC0. **Fonts**: OFL. **Kokoro**: Apache 2.0, commercial use allowed.
- **AI disclosure**: tell the user to tick YouTube's "altered or synthetic content" and Instagram's "AI label", because the voice is a realistic AI voice.
- Only build original stories and characters. Don't recreate existing shows, characters or brands, and don't impersonate real people.
- Instagram Reels are at most 3 minutes, so use the teaser there.
- Keep each output file under 100 MB (`max_file_mb`, default 95).

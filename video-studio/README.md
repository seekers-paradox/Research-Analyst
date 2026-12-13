# 🎬 Video Studio

**Give it a topic, get back a finished faceless video, ready to upload.**

Retro-TV stickman animation · researched script · AI narration · licensed music · captions · thumbnail · vertical teaser · YouTube and Instagram upload kit with credits.

Example output: `projects/why-we-procrastinate/output/`. It was made from the single topic *"Why do we procrastinate?"*.

---

## How to use it (no coding needed)

1. Open **Claude Code** in this folder:
   - in the Claude app: Code → choose this repo, or
   - in a terminal: `cd video-studio && claude`.
2. Type what you want, for example:
   > Make a video about **why we overthink at night**

   or
   > /make-video why people stay in jobs they hate
3. Claude asks 1–2 quick questions (length, tone, voice). Answer, or say *"you decide"*.
4. Claude researches the topic and **sends you the script to approve**.
5. Approve it (or ask for changes). Claude then animates, adds the voice and music, checks the frames, and sends you:
   - 🎞 the full video (16:9, for YouTube)
   - 📱 a teaser under 60 s (9:16, for Shorts and Reels)
   - 🖼 a thumbnail and a Reel cover
   - 📝 `UPLOAD-KIT.md`: titles, a description with chapters and sources, tags, hashtags, the Instagram caption, upload settings, and the **exact credit lines**
   - 💬 a captions file (`captions.srt`)
6. Watch it once with sound, then upload, following the kit.

**Changing things later:** just say it, for example *"make the voice male"*, *"slower"*, *"add a scene about X"* or *"different music"*.

---

## What it costs

| Part | Cost |
|---|---|
| Animation engine, voices (Kokoro), music and sound library | **Free** |
| Claude Code (writes the script and storyboard, runs everything) | Your Claude plan |
| Computer | Any machine with Python 3.10+ and ffmpeg, or a Claude Code cloud session |

## Copyright, in short
- **Music:** Kevin MacLeod (CC BY 4.0). Free, including on monetized videos, **but you must credit it**. The upload kit writes the exact credit line for you; paste it into every description and caption.
- **Sound effects:** Kenney and isaiah658 (CC0). **Fonts:** open licence. **Voice:** Kokoro (Apache 2.0, commercial use allowed).
- **AI label:** tick YouTube's "altered or synthetic content" box and Instagram's "AI label", because the narration is an AI voice.
- If YouTube shows a music claim, dispute it with the credit line. These are usually released.

---

## For the technically curious

```bash
bash setup.sh                                   # one time: packages, music library, voice model
python studio.py new my-topic "My Title"        # new project from the template
python studio.py build projects/my-topic        # voices → check frames → render → audio → final → teaser → kit
```

| Path | What |
|---|---|
| `CLAUDE.md` | The step-by-step playbook Claude follows (research rules, quality checks, copyright rules) |
| `docs/STORYBOARD.md` | Everything a `story.json` can contain: scenes, settings, characters, props, sound effects |
| `studio/` | The engine (drawing, timeline, renderer, audio, upload kit) |
| `projects/<slug>/` | One folder per video: `story.json`, `SCRIPT.md`, `output/` |
| `templates/project/` | Starting point for new projects |

Credits: the audio library comes from [kaomei/stickman-video-director](https://github.com/kaomei/stickman-video-director) (MIT; each asset keeps its own licence, recorded in its catalogue). Voice: [Kokoro](https://github.com/thewh1teagle/kokoro-onnx).

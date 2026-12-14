# Research-Analyst: animated Shorts pipeline

This repo makes faceless YouTube Shorts with an animated bold-ink stickman style, entirely in Python + ffmpeg.

**To build a new Short from a story idea, follow `videos/AGENT_GUIDE.md` step by step.** (Copy-paste prompt for users: `videos/AGENT_PROMPT.md`.)
The reference project is `videos/short01v2-couch-trap/`; the starter is `videos/_template/` (`python3 videos/make.py new <name>`).

Key rules:
- Story (`storyboard/STORY.md`) → storyboard sheets → **user approval** → animation → `python3 videos/make.py <project>`.
- All 9 QA checks (`out/qa.json`, incl. the motion check) must pass; fix the animation, never loosen thresholds.
- Time every action to spoken words with `w(shot, 'word')`; never hard-code speech-dependent seconds.
- Shared effects live in `videos/lib/ink_fx.py`; after changing anything in `videos/lib/`, confirm
  `short01v2-couch-trap` frames still render the same.
- Voices: Edge TTS (free) by default; ElevenLabs when `script.json` has `"tts": {"provider": "elevenlabs", ...}` and
  `ELEVENLABS_API_KEY` is set in the environment or the git-ignored `.env`. Never commit or print API keys.
- Original stories and characters only.

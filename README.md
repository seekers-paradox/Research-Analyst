# Research-Analyst

Animated YouTube Shorts (bold-ink stickman style), built with free tools: Python, Pillow, numpy, ffmpeg, plus Edge TTS
or ElevenLabs voices.

- **Make a Short:** `videos/AGENT_GUIDE.md` (workflow for people and AI agents)
- **Channel/production notes:** `videos/PRODUCTION.md`
- **Example:** `videos/short01v2-couch-trap/out/the-couch-trap.mp4`

```bash
pip install edge-tts numpy pillow
python3 videos/make.py new short02-my-idea     # scaffold from the template
python3 videos/make.py short02-my-idea         # voices -> render -> mix -> QA -> cover -> UPLOAD.md
```
Base engine and audio library: `stickman-video-director/` (MIT).

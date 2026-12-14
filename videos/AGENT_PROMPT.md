# Copy-paste prompt for your agent

Fill in the [brackets], then paste everything below the line into your agent (Claude Code or similar).

---

Use this GitHub repo: https://github.com/seekers-paradox/Research-Analyst
Branch: claude/wonderful-tesla-tn3mbu

Clone it, check out that branch, and read CLAUDE.md and videos/AGENT_GUIDE.md first. Follow the guide exactly.
Use videos/short01v2-couch-trap/ as the quality reference: same characters, set, ink style, captions, pacing.

MY SHORT
- Topic: [e.g. why you procrastinate on the gym]
- The one rule / lesson: [e.g. "Just put your shoes on." or "let the story suggest it"]
- Audience: [e.g. students and young professionals]
- Tone: [funny / relatable / motivational]
- Length: [30-45] seconds
- Project name: short[NN]-[topic-in-dashes]
- Voices: [Edge (free)] or [ElevenLabs: main voice id = ..., friend voice id = ...]
- Anything specific: [jokes, props, a twist, words to avoid]

STEPS
1. Run: python3 videos/make.py new short[NN]-[topic]
2. Write storyboard/STORY.md: hook in the first 2 s, escalation, low point, the friend gives ONE rule,
   payoff with a twist, and an ending that loops back to the first shot. 8-12 shots, a cut every 2-4 s,
   9-12 short spoken lines (max ~10 words each).
3. Draw the storyboard (storyboard/make_storyboard.py), show me the storyboard images, and STOP.
   Wait for my approval or changes before animating.
4. After I approve: write script.json (lines + title, description, hashtags, pinned comment, cover),
   generate voices (make.py --only voice), then animate render.py in shots, timing every action
   to spoken words with w(shot, 'word').
5. Build with: python3 videos/make.py short[NN]-[topic] --jobs 4
   All 9 QA checks must PASS, including the motion check. Fix the animation if something fails;
   never loosen the checks.
6. Look at frames from the final video (a contact sheet) and fix anything that looks wrong.
7. Commit and push the project folder, then send me: the video (out/<slug>.mp4), the cover
   (out/cover.png), and UPLOAD.md (title, description, credits).

RULES
- Original story and characters only.
- Never put API keys in files, commits, or chat. ElevenLabs reads ELEVENLABS_API_KEY from the
  environment or the git-ignored .env file.
- Reusable new effects go in videos/lib/ink_fx.py, not copy-pasted.

#!/usr/bin/env python3
"""One command from script to upload-ready Short.

    python3 videos/make.py short01-two-minute-rule            # voices (if script changed) -> render -> mix -> QA -> cover -> metadata
    python3 videos/make.py short01-two-minute-rule --only mix,qa

    python3 videos/make.py new short02-my-idea                # start a new Short from videos/_template

Project folder needs script.json (dialogue lines + publishing fields) and render.py (scene).
script.json publishing fields: title, music, cover_t, cover_text, description, hashtags, slug.
Outputs in <project>/out/: <slug>.mp4, cover.png, qa.json, and <project>/UPLOAD.md.
"""
import argparse, json, os, re, subprocess, sys, time

VIDEOS = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(VIDEOS, 'lib')
AUDIO = os.path.join(VIDEOS, '../stickman-video-director/skills/directing-stickman-videos/assets/b-audio-library')
SFXF = {'select': 'kenney-interface/select_001.ogg', 'drop': 'kenney-interface/drop_002.ogg',
        'click': 'kenney-interface/click_001.ogg', 'thunk': 'kenney-interface/drop_004.ogg',
        'pop': 'rubberduck-water-40/bubble_02.ogg', 'whoosh': 'artisticdude-swishes/swish-7.wav',
        'ding': 'kenney-interface/confirmation_002.ogg',
        'unroll': 'kenney-interface/scroll_002.ogg', 'tap': 'kenney-interface/click_002.ogg',
        'tick': 'kenney-interface/tick_001.ogg', 'boing': 'aeva-boing/boing.flac',
        'scratch': 'record-scratch/160909__raccoonanimator__scratch-speed.wav',
        'step': 'kenney-impact/footstep_wood_001.ogg', 'step2': 'kenney-impact/footstep_wood_003.ogg',
        'shrink': 'joedeshon-slide-whistle/79671__joedeshon__slide-whistle-down-01.wav',
        'beep': 'kenney-digital/pepSound1.ogg', 'flip': 'kenney-rpg/bookFlip1.ogg', 'flip2': 'kenney-rpg/bookFlip2.ogg',
        'flip3': 'kenney-rpg/bookFlip3.ogg', 'book': 'kenney-rpg/bookOpen.ogg', 'clap': 'kenney-impact/impactPunch_medium_000.ogg',
        'swish': 'artisticdude-swishes/swish-3.wav',
        # made for this channel with ffmpeg (lib/gen_sfx.py): no licence needed
        'buzz': '@buzz.wav', 'rip': '@rip.wav', 'rumble': '@rumble.wav'}
SFX_SRC = {'kenney': 'Kenney (CC0)', 'artisticdude': 'artisticdude (CC0)', 'rubberduck': 'rubberduck (CC0)', 'aeva': 'Aeva (CC0)'}
SFX_BY = {'scratch': 'Scratch Speed by Racche (raccoonanimator), CC BY 3.0, https://opengameart.org/content/scratch-speed',
          'shrink': 'Slide whistle down by Joe DeShon, CC BY 3.0, https://opengameart.org/content/slide-whistle-down'}
OWN_SFX = os.path.join(VIDEOS, 'assets/sfx')
SFX_CREDIT = 'Sound effects: Kenney, artisticdude, rubberduck (CC0).'


def sfx_path(kind):
    f = SFXF[kind]
    return os.path.join(OWN_SFX, f[1:]) if f.startswith('@') else os.path.join(AUDIO, 'audio', f)


def sfx_credits(used):
    cc0 = sorted({v for k in used for key, v in SFX_SRC.items() if SFXF[k].startswith(key)})
    lines = ['Sound effects: ' + ', '.join(cc0) + '.'] if cc0 else []
    lines += [SFX_BY[k] + ' (timing edited).' for k in sorted(set(used)) if k in SFX_BY]
    return '\n'.join(lines)


FONT = os.path.join(VIDEOS, 'assets/fonts/Fredoka.ttf')


def load_dotenv():
    """Read KEY=VALUE lines from <repo>/.env (git-ignored) into the environment, e.g. ELEVENLABS_API_KEY=...
    Variables already set in the environment win."""
    p = os.path.join(VIDEOS, '..', '.env')
    if not os.path.exists(p):
        return
    for ln in open(p, encoding='utf-8'):
        ln = ln.strip()
        if ln and not ln.startswith('#') and '=' in ln:
            k, v = ln.split('=', 1)
            os.environ.setdefault(k.strip().removeprefix('export ').strip(), v.strip().strip('"').strip("'"))


def sh(cmd, **kw):
    print('  $', ' '.join(str(c) for c in cmd)[:160])
    return subprocess.run(cmd, check=True, **kw)


def probe(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height,r_frame_rate',
                                   '-of', 'json', path])
    return json.loads(out)


def loudness(path):
    err = subprocess.run(['ffmpeg', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    summ = err[err.rfind('Summary:'):]
    i = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1))
    tp = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', summ).group(1))
    return i, tp


def music_credit(track_id):
    txt = open(os.path.join(AUDIO, 'CREDITS.md'), encoding='utf-8').read()
    m = re.search(r'### .*`' + re.escape(track_id) + r'`\n\n(.*?)\n(?:Evidence|###)', txt, re.S)
    if not m:
        return None
    keep = [ln for ln in m.group(1).strip().splitlines() if ln.strip() and not ln.startswith(('Library copy', 'License:'))]
    return '\n'.join(keep)


# ---------------------------------------------------------------- steps
def step_voice(P, S, force=False):
    tim = os.path.join(P, 'audio/chapter_timings.json')
    want_eleven = S.get('tts', {}).get('provider') == 'elevenlabs' and os.environ.get('ELEVENLABS_API_KEY')
    have = json.load(open(tim)).get('tts', ['edge']) if os.path.exists(tim) else []
    if (not force and os.path.exists(tim) and os.path.getmtime(tim) > os.path.getmtime(os.path.join(P, 'script.json'))
            and not (want_eleven and 'elevenlabs' not in have)):
        print('  voices up to date')
        return
    env = dict(os.environ, SSL_CERT_FILE=os.environ.get('SSL_CERT_FILE', '/root/.ccr/ca-bundle.crt'))
    sh([sys.executable, os.path.join(LIB, 'narrate_dialogue.py')], cwd=P, env=env)


def step_render(P, S, jobs):
    sh([sys.executable, 'render.py', '--jobs', str(jobs)], cwd=P)


def step_mix(P, S):
    ev = json.load(open(os.path.join(P, 'events.json')))
    T = json.load(open(os.path.join(P, 'audio/chapter_timings.json')))
    dur = T['duration']
    music = os.path.join(AUDIO, 'audio/music', S.get('music', 'bgm-fluffing-a-duck') + '.mp3')
    ins = ['-i', os.path.join(P, 'out/video_silent.mp4'), '-i', os.path.join(P, 'audio/narration_chapters.wav'),
           '-stream_loop', '-1', '-i', music]
    mv = S.get('music_volume', 0.32)
    fl = [f'[1:a]atrim=0:{dur},asetpts=PTS-STARTPTS,aresample=48000,asplit=2[nar][key]']
    cues = ev.get('music_cues')
    if not cues:
        fl.append(f'[2:a]atrim=0:{dur},asetpts=PTS-STARTPTS,aresample=48000,volume={mv},afade=t=in:d=0.5,afade=t=out:st={dur - 1.8}:d=1.8[m0]')
    else:                       # music cues: [{track, t0, t1, vol, fin, fout, offset}] -> cut / switch tracks with the story
        ins = ins[:4]
        lab = []
        for j, c in enumerate(cues):
            ins += ['-stream_loop', '-1', '-i', os.path.join(AUDIO, 'audio/music', c['track'] + '.mp3')]
            L = min(c['t1'], dur) - c['t0']
            fl.append(f"[{2 + j}:a]atrim={c.get('offset', 0)}:{c.get('offset', 0) + L},asetpts=PTS-STARTPTS,aresample=48000,"
                      f"aformat=channel_layouts=stereo,volume={c.get('vol', 1.0) * mv},afade=t=in:d={c.get('fin', 0.3)},"
                      f"afade=t=out:st={max(0.0, L - c.get('fout', 0.3))}:d={c.get('fout', 0.3)},adelay={int(c['t0'] * 1000)}:all=1[mc{j}]")
            lab.append(f'[mc{j}]')
        fl.append(''.join(lab) + f'amix=inputs={len(lab)}:normalize=0:duration=longest,atrim=0:{dur}[m0]')
    base = 2 + (len(cues) if cues else 1)
    fl += [
          # duck the music under speech (sidechain) so dialogue stays clear and music can sit louder between lines
          '[m0][key]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=350[mus]']
    labels = ['[nar]', '[mus]']
    sfx = [s for s in ev.get('sfx', []) if s[1] < dur - 0.2]
    for i, (kind, t, vol) in enumerate(sfx):
        ins += ['-i', sfx_path(kind)]
        fl.append(f'[{base + i}:a]aresample=48000,aformat=channel_layouts=mono,volume={vol},adelay={int(t * 1000)}[s{i}]')
        labels.append(f'[s{i}]')
    fl.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=first[a]')
    raw = os.path.join(P, 'out/_mix.wav')
    sh(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(fl), '-map', '[a]', '-t', str(dur),
        '-ar', '48000', '-ac', '2', raw])
    # two-pass loudness: measure, then apply exact gain + a peak limiter (single-pass loudnorm undershoots on short clips)
    i, _ = loudness(raw)
    gain = S.get('target_lufs', -14.0) - i
    out = os.path.join(P, f"out/{S['slug']}.mp4")
    sh(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(P, 'out/video_silent.mp4'), '-i', raw, '-map', '0:v', '-map', '1:a',
        '-af', f'volume={gain:.2f}dB,alimiter=limit=0.78:level=false', '-dn',
        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out])
    os.remove(raw)


def step_qa(P, S):
    out = os.path.join(P, f"out/{S['slug']}.mp4")
    pr = probe(out)
    v = [s for s in pr['streams'] if s['codec_type'] == 'video'][0]
    dur = float(pr['format']['duration'])
    lufs, tp = loudness(out)
    ev = json.load(open(os.path.join(P, 'events.json')))
    # motion check (lib/motion_qa.py): hand paths, elbow pops, crossed arms, body snaps, walk arms, foot slide
    mq = subprocess.run([sys.executable, os.path.join(VIDEOS, 'lib/motion_qa.py'), P, '--sheet'],
                        capture_output=True, text=True)
    print(mq.stdout.rstrip())
    motion = json.load(open(os.path.join(P, 'out/motion_qa.json')))
    checks = {
        'vertical_1080x1920': (v['width'], v['height']) == (1080, 1920),
        'fps_30': v['r_frame_rate'] == '30/1',
        'has_audio': any(s['codec_type'] == 'audio' for s in pr['streams']),
        'duration_under_60s': dur <= 60.0,
        'loudness_-14_LUFS_±1.5': abs(lufs + 14) <= 1.5,
        'true_peak_below_-1dB': tp <= -1.0,
        'hook_text_in_first_second': any(k in ('pop',) and t < 1.0 for k, t, _ in ev.get('sfx', [])),
        'music_credit_found': all(music_credit(c['track']) for c in ev.get('music_cues', [])) and music_credit(S.get('music', 'bgm-fluffing-a-duck')) is not None,
        'motion_check_clean': motion['passed'],
    }
    rep = dict(file=os.path.basename(out), duration=round(dur, 2), lufs=lufs, true_peak=tp, checks=checks, motion_flags=motion['flags'],
               passed=all(checks.values()))
    json.dump(rep, open(os.path.join(P, 'out/qa.json'), 'w'), indent=1)
    for k, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {k}")
    print(f'  duration {dur:.2f}s  loudness {lufs} LUFS  true peak {tp} dBFS')
    return rep['passed']


def step_cover(P, S):
    """Cover / thumbnail: a strong frame + big title text (use it as the Shorts cover or for other platforms)."""
    from PIL import Image, ImageDraw, ImageFont
    t = S.get('cover_t', 1.0)
    sh([sys.executable, 'render.py', '--frames', str(t)], cwd=P, stdout=subprocess.DEVNULL, env=dict(os.environ, COVER='1'))
    fr = os.path.join(P, f'out/frame_{t:05.2f}.png')
    im = Image.open(fr).convert('RGB')
    d = ImageDraw.Draw(im)
    lines = S.get('cover_text', S['title']).upper().split('\n')
    size = 120
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_name('Bold')
    y = S.get('cover_y', 250)
    for i, ln in enumerate(lines):
        col = (255, 214, 0) if i == len(lines) - 1 else (255, 255, 255)
        d.text((540, y), ln, font=f, fill=col, anchor='mm', stroke_width=14, stroke_fill=(34, 30, 44))
        y += int(size * 1.12)
    im.save(os.path.join(P, 'out/cover.png'))
    os.remove(fr)


def step_meta(P, S):
    evp = os.path.join(P, 'events.json')
    ev = json.load(open(evp)) if os.path.exists(evp) else {}
    tracks = [c['track'] for c in ev.get('music_cues', [])] or [S.get('music', 'bgm-fluffing-a-duck')]
    tracks = list(dict.fromkeys(tracks))
    music_txt = '\n'.join('Music: ' + (music_credit(tr) or tr) for tr in tracks)
    sfx_txt = sfx_credits([k for k, _, _ in ev.get('sfx', [])]) or SFX_CREDIT
    tim = os.path.join(P, 'audio/chapter_timings.json')
    used = json.load(open(tim)).get('tts', ['edge']) if os.path.exists(tim) else ['edge']
    voice_txt = 'Voices: ' + ' and '.join({'elevenlabs': 'ElevenLabs', 'edge': 'Microsoft Edge text-to-speech'}[u] for u in used) + '.'
    tags = ' '.join('#' + h.lstrip('#') for h in S.get('hashtags', []))
    desc = S.get('description', '').strip()
    md = f"""# Upload sheet: {S['title']}

**File:** `out/{S['slug']}.mp4` (9:16, 1080x1920, 30 fps)
**Cover:** `out/cover.png`, or pick the frame at {S.get('cover_t', 1.0)} s in the YouTube app.

## Title
{S['title']}

## Description (paste as is)
{desc}

{tags}

{music_txt}
(Music trimmed and mixed under dialogue.)
{sfx_txt}
{voice_txt}

## Settings checklist
- Made for kids: **No** (unless you decide otherwise)
- Altered or synthetic content: **Yes**. The voices are synthetic, so disclose this when YouTube asks.
- Add to playlist: your series playlist
- Pin a comment asking a question to drive replies, e.g. "{S.get('pinned_comment', 'Which task are you starting for 2 minutes today?')}"
"""
    open(os.path.join(P, 'UPLOAD.md'), 'w').write(md)
    print('  wrote UPLOAD.md')


def new_project(name):
    """Copy videos/_template to videos/<name> (a working 3-shot example to edit)."""
    import shutil
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name):
        sys.exit('name: lowercase letters, digits and dashes, e.g. short02-phone-trap')
    dst = os.path.join(VIDEOS, name)
    if os.path.exists(dst):
        sys.exit(f'{dst} already exists')
    shutil.copytree(os.path.join(VIDEOS, '_template'), dst, ignore=shutil.ignore_patterns('audio', 'out', 'events.json', 'UPLOAD.md', '__pycache__', '*.png'))
    sp = os.path.join(dst, 'script.json')
    S = json.load(open(sp))
    S['slug'] = name
    json.dump(S, open(sp, 'w'), indent=1, ensure_ascii=False)
    print(f'created {dst}\nnext: write storyboard/STORY.md, then edit script.json, storyboard/make_storyboard.py and render.py')


def main():
    if len(sys.argv) == 3 and sys.argv[1] == 'new':
        return new_project(sys.argv[2])
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--only', default='voice,render,mix,qa,cover,meta')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 2)
    ap.add_argument('--force-voice', action='store_true')
    a = ap.parse_args()
    P = os.path.join(VIDEOS, a.project) if not os.path.isabs(a.project) else a.project
    S = json.load(open(os.path.join(P, 'script.json')))
    S.setdefault('slug', os.path.basename(P.rstrip('/')))
    steps = a.only.split(',')
    t0 = time.time()
    qa_ok = True
    for st in ('voice', 'render', 'mix', 'qa', 'cover', 'meta'):
        if st not in steps:
            continue
        print(f'[{st}]')
        if st == 'voice':
            step_voice(P, S, a.force_voice)
        elif st == 'render':
            step_render(P, S, a.jobs)
        elif st == 'mix':
            step_mix(P, S)
        elif st == 'qa':
            ok = qa_ok = step_qa(P, S)
            if not ok:
                print('  QA FAILED: see out/qa.json')
        elif st == 'cover':
            step_cover(P, S)
        elif st == 'meta':
            step_meta(P, S)
    # out/video_silent.mp4 is kept (git-ignored) so the audio can be re-mixed without re-rendering
    print(f'done in {time.time() - t0:.0f}s')
    if not qa_ok:
        sys.exit(1)


if __name__ == '__main__':
    main()

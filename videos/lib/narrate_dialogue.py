#!/usr/bin/env python3
"""Dialogue voice track for character Shorts: ElevenLabs (paid, best quality) or Microsoft Edge TTS (free).

script.json:
{"rate": "+6%", "tail": 2.4,
 "tts": {"provider": "elevenlabs",                      # optional; default "edge"
         "model": "eleven_multilingual_v2",
         "voices": {"main": "<elevenlabs voice_id>", "friend": "<elevenlabs voice_id>"},
         "settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35}},
 "lines": [
  {"shot": 1, "speaker": "main", "voice": "en-US-AndrewNeural", "at": 0.3, "text": "Okay. Two minutes of focus."},
  ...]}

Provider per line: line["provider"] if set, else tts.provider. ElevenLabs voice: line["eleven_voice"] if set, else
tts.voices[speaker]. line["voice"] is the Edge voice (always keep it: it is the fallback).
ElevenLabs needs the API key in the environment variable ELEVENLABS_API_KEY (never in script.json or git).
Without a key the Edge voices are used and a warning is printed (set "fallback": "none" in tts to fail instead).

Each line starts at `at` seconds (or right after the previous line + 0.25 s if later).
Lines are cached in audio/lines/ by (provider, voice, model, settings, rate, text): unchanged lines are not re-voiced,
so editing one line costs one ElevenLabs request.
Writes audio/narration_chapters.wav and audio/chapter_timings.json
(words carry `speaker`, captions = one per line, `tts` = providers used). Run from the project folder.
"""
import asyncio, base64, hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request

SR = 48000
spec = json.load(open('script.json'))
TTS = spec.get('tts', {})
os.makedirs('audio/lines', exist_ok=True)
proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
ELEVEN_KEY = os.environ.get('ELEVENLABS_API_KEY', '').strip()
ELEVEN_URL = 'https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128'
PUNCT = '.,:;?!"()[]{}…—–-*'


# ---------------------------------------------------------------- Edge TTS (free)
async def _edge(text, voice, out):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=spec.get('rate', '+0%'), boundary='WordBoundary', proxy=proxy)
    words = []
    with open(out, 'wb') as f:
        async for ch in c.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'WordBoundary':
                words.append({'word': ch['text'], 's': ch['offset'] / 1e7, 'e': (ch['offset'] + ch['duration']) / 1e7})
    return words


def edge(text, voice, out):
    import edge_tts
    for attempt in range(5):
        try:
            return asyncio.run(_edge(text, voice, out))
        except edge_tts.exceptions.EdgeTTSException:
            if attempt == 4:
                raise
            time.sleep(2 + attempt * 3)


# ---------------------------------------------------------------- ElevenLabs
def rate_to_speed(rate):
    """Edge-style '+6%' -> ElevenLabs speed 1.06 (allowed 0.7..1.2)."""
    m = re.match(r'([+-]?\d+)%', str(rate or '+0%'))
    return max(0.7, min(1.2, 1 + (int(m.group(1)) if m else 0) / 100))


def chars_to_words(al):
    """ElevenLabs character alignment -> [{'word', 's', 'e'}] (punctuation trimmed, inner apostrophes kept)."""
    chars, st, en = al['characters'], al['character_start_times_seconds'], al['character_end_times_seconds']
    words, cur = [], []
    for i, ch in enumerate(chars + [' ']):
        if ch.isspace():
            if cur:
                idx = [j for j in cur if chars[j] not in PUNCT]
                if idx:
                    w = ''.join(chars[j] for j in cur).strip(PUNCT).replace('’', "'")
                    words.append({'word': w, 's': st[idx[0]], 'e': en[idx[-1]]})
            cur = []
        else:
            cur.append(i)
    return words


def eleven(text, voice, out, prev_text='', next_text=''):
    body = {'text': text, 'model_id': TTS.get('model', 'eleven_multilingual_v2'),
            'voice_settings': {'stability': 0.45, 'similarity_boost': 0.8, 'style': 0.3, 'use_speaker_boost': True,
                               'speed': rate_to_speed(spec.get('rate')), **TTS.get('settings', {})}}
    if prev_text:
        body['previous_text'] = prev_text
    if next_text:
        body['next_text'] = next_text
    req = urllib.request.Request(ELEVEN_URL.format(voice=voice), data=json.dumps(body).encode(), method='POST',
                                 headers={'xi-api-key': ELEVEN_KEY, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                res = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors='replace')[:400]
            if e.code in (429, 500, 502, 503) and attempt < 4:
                time.sleep(3 + attempt * 4)
                continue
            hint = {401: 'the API key in ELEVENLABS_API_KEY was refused (wrong key, or it lacks text-to-speech permission)',
                    404: f'voice id "{voice}" not found in this ElevenLabs account',
                    402: 'the ElevenLabs plan has no credits left for this request'}.get(e.code, '')
            sys.exit(f'ElevenLabs error {e.code}: {hint}\n{msg}')
        except urllib.error.URLError as e:
            if attempt < 4 and 'Forbidden' not in str(e.reason):      # a proxy refusal will not change on retry
                time.sleep(3 + attempt * 4)
                continue
            sys.exit(f'ElevenLabs unreachable ({e.reason}). Is api.elevenlabs.io allowed on this network?')
    open(out, 'wb').write(base64.b64decode(res['audio_base64']))
    return chars_to_words(res.get('alignment') or res['normalized_alignment'])


# ---------------------------------------------------------------- per line
def plan(ln):
    prov = ln.get('provider', TTS.get('provider', 'edge'))
    if prov == 'elevenlabs':
        v = ln.get('eleven_voice') or TTS.get('voices', {}).get(ln['speaker'])
        if not v:
            sys.exit(f"No ElevenLabs voice for speaker '{ln['speaker']}': add it to tts.voices in script.json")
        if not ELEVEN_KEY:
            if TTS.get('fallback', 'edge') == 'none':
                sys.exit('ELEVENLABS_API_KEY is not set (and tts.fallback is "none").')
            return 'edge', ln['voice']
        return 'elevenlabs', v
    return 'edge', ln['voice']


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode())


lines = spec['lines']
plans = [plan(ln) for ln in lines]
if any(ln.get('provider', TTS.get('provider')) == 'elevenlabs' for ln in lines) and not ELEVEN_KEY:
    print('WARNING: ELEVENLABS_API_KEY not set: using the free Edge voices instead.')
t, inputs, filt, words, caps, used = 0.0, [], [], [], [], []
for i, ln in enumerate(lines):
    prov, voice = plans[i]
    key = json.dumps([prov, voice, TTS.get('model') if prov == 'elevenlabs' else None, TTS.get('settings') if prov == 'elevenlabs' else None,
                      spec.get('rate'), ln['text']], sort_keys=True)
    h = hashlib.sha1(key.encode()).hexdigest()[:16]
    mp3, wav, meta = f'audio/lines/l{i:02d}.mp3', f'audio/lines/l{i:02d}.wav', f'audio/lines/l{i:02d}.json'
    cached = json.load(open(meta)) if os.path.exists(meta) and os.path.exists(wav) else {}
    if cached.get('hash') == h:
        ws = cached['words']
    else:
        if prov == 'elevenlabs':
            same = [x['text'] for x in lines if x['speaker'] == ln['speaker']]
            k = same.index(ln['text'])
            ws = eleven(ln['text'], voice, mp3, same[k - 1] if k else '', same[k + 1] if k + 1 < len(same) else '')
        else:
            ws = edge(ln['text'], voice, mp3)
        if not ws:
            sys.exit(f'No word timings returned for line {i}: "{ln["text"]}"')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-ar', str(SR), '-ac', '1', wav], check=True)
        json.dump({'hash': h, 'provider': prov, 'voice': voice, 'words': ws}, open(meta, 'w'), indent=1)
    used.append(prov)
    start = max(ln.get('at', t), t + (0.25 if i else 0.0))
    d = dur(wav)
    for x in ws:
        words.append({'word': x['word'], 's': round(x['s'] + start, 3), 'e': round(x['e'] + start, 3),
                      'shot': ln['shot'], 'speaker': ln['speaker'], 'line': i})
    caps.append({'line': i, 'shot': ln['shot'], 'speaker': ln['speaker'], 'text': ln.get('caption', ln['text']),
                 'start': round(ws[0]['s'] + start, 3), 'end': round(ws[-1]['e'] + start, 3)})
    inputs += ['-i', wav]
    filt.append(f'[{i}:a]adelay={int(start * 1000)}[d{i}]')
    t = start + d
total = t + spec.get('tail', 1.5)
filt.append(''.join(f'[d{i}]' for i in range(len(lines))) + f'amix=inputs={len(lines)}:normalize=0,apad=whole_dur={total}[a]')
subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filt), '-map', '[a]', '-t', str(total),
                '-ar', str(SR), '-ac', '1', '-c:a', 'pcm_s16le', 'audio/narration_chapters.wav'], check=True)
json.dump({'duration': round(total, 3), 'tts': sorted(set(used)), 'words': words, 'captions': caps},
          open('audio/chapter_timings.json', 'w'), indent=1)
print('total', round(total, 2), ' voices:', ', '.join(sorted(set(used))))
for c in caps:
    print(c['start'], c['end'], c['speaker'], c['text'])

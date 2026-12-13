#!/usr/bin/env python3
"""Dialogue voice track for character Shorts (free Microsoft Edge TTS).

script.json:
{"tail": 1.5, "lines": [
  {"shot": 1, "speaker": "main", "voice": "en-US-AndrewNeural", "at": 2.2, "text": "Okay. Two minutes of focus."},
  ...]}
Each line starts at `at` seconds (or right after the previous line + 0.25 s if later).
Writes audio/dialogue.wav and audio/chapter_timings.json (words carry `speaker`, captions = one per line).
Run from the project folder.
"""
import asyncio, json, os, subprocess
import edge_tts

SR = 48000
spec = json.load(open('script.json'))
os.makedirs('audio/lines', exist_ok=True)
proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')


async def synth(text, voice, out):
    for attempt in range(4):
        try:
            return await _synth(text, voice, out)
        except edge_tts.exceptions.EdgeTTSException:
            await asyncio.sleep(2 + attempt * 3)
    return await _synth(text, voice, out)


async def _synth(text, voice, out):
    c = edge_tts.Communicate(text, voice, rate=spec.get('rate', '+0%'), boundary='WordBoundary', proxy=proxy)
    words = []
    with open(out, 'wb') as f:
        async for ch in c.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'WordBoundary':
                words.append({'word': ch['text'], 's': ch['offset'] / 1e7, 'e': (ch['offset'] + ch['duration']) / 1e7})
    return words


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode())


t, inputs, filt, words, caps = 0.0, [], [], [], []
for i, ln in enumerate(spec['lines']):
    mp3, wav = f'audio/lines/l{i:02d}.mp3', f'audio/lines/l{i:02d}.wav'
    ws = asyncio.run(synth(ln['text'], ln['voice'], mp3))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-ar', str(SR), '-ac', '1', wav], check=True)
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
filt.append(''.join(f'[d{i}]' for i in range(len(spec['lines']))) + f'amix=inputs={len(spec["lines"])}:normalize=0,apad=whole_dur={total}[a]')
subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filt), '-map', '[a]', '-t', str(total),
                '-ar', str(SR), '-ac', '1', '-c:a', 'pcm_s16le', 'audio/narration_chapters.wav'], check=True)
json.dump({'duration': round(total, 3), 'words': words, 'captions': caps}, open('audio/chapter_timings.json', 'w'), indent=1)
print('total', round(total, 2))
for c in caps:
    print(c['start'], c['end'], c['speaker'], c['text'])

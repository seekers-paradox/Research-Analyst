import asyncio, json, os, subprocess, sys
import edge_tts
spec = json.load(open('script.json'))
VOICE, RATE = spec['voice'], spec['rate']
LEAD, GAP, TAIL = 0.5, 2.7, 4.6
SR = 48000
os.makedirs('audio/ch', exist_ok=True)
shots = {}
for i, l in enumerate(spec['lines']):
    shots.setdefault(l['shot'], []).append((i, l['text']))
proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')

async def synth(text, out):
    c = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary", proxy=proxy)
    words = []
    with open(out, 'wb') as f:
        async for ch in c.stream():
            if ch['type'] == 'audio': f.write(ch['data'])
            elif ch['type'] == 'WordBoundary':
                words.append({'word': ch['text'], 's': ch['offset']/1e7, 'e': (ch['offset']+ch['duration'])/1e7})
    return words

def dur(p):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p]).decode())

t = LEAD
parts = [('silence', LEAD)]
allwords, captions, shotinfo = [], [], []
for sid in sorted(shots):
    text = ' '.join(x for _, x in shots[sid])
    mp3 = f'audio/ch/shot{sid}.mp3'; wav = f'audio/ch/shot{sid}.wav'
    w = asyncio.run(synth(text, mp3))
    subprocess.run(['ffmpeg','-v','error','-y','-i',mp3,'-ar',str(SR),'-ac','1',wav], check=True)
    d = dur(wav)
    for x in w: x['s'] += t; x['e'] += t; x['shot'] = sid
    # map lines to words by token count
    k = 0
    for li, ltext in shots[sid]:
        n = len(ltext.split())
        seg = w[k:k+n]; k += n
        captions.append({'line': li, 'shot': sid, 'text': ltext, 'start': round(seg[0]['s'],3), 'end': round(seg[-1]['e'],3)})
    assert k == len(w), (sid, k, len(w), [x['word'] for x in w])
    shotinfo.append({'shot': sid, 'speech_start': round(t,3), 'speech_end': round(t+d,3)})
    allwords += w
    parts.append(('file', wav)); t += d
    if sid != max(shots): parts.append(('silence', GAP)); t += GAP
parts.append(('silence', TAIL)); t += TAIL
# build concat
lst = []
for i,(k,v) in enumerate(parts):
    if k == 'silence':
        p = f'audio/ch/sil{i}.wav'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'anullsrc=r={SR}:cl=mono','-t',str(v),'-c:a','pcm_s16le',p], check=True)
        lst.append(p)
    else: lst.append(v)
open('audio/ch/list.txt','w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in lst))
subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','audio/ch/list.txt','-c:a','pcm_s16le','audio/narration_chapters.wav'], check=True)
total = dur('audio/narration_chapters.wav')
json.dump({'voice':VOICE,'rate':RATE,'lead':LEAD,'gap':GAP,'tail':TAIL,'duration':total,'shots':shotinfo,'captions':captions,'words':allwords}, open('audio/chapter_timings.json','w'), indent=1)
print('total', total)
for s in shotinfo: print(s)
for c in captions: print(c['start'], c['end'], c['text'])

import json, subprocess, sys, os
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../stickman-video-director/skills/directing-stickman-videos/assets/b-audio-library/audio')
SFXF = {'select': 'kenney-interface/select_001.ogg', 'drop': 'kenney-interface/drop_002.ogg',
        'click': 'kenney-interface/click_001.ogg', 'thunk': 'kenney-interface/drop_004.ogg',
        'pop': 'rubberduck-water-40/bubble_02.ogg', 'whoosh': 'artisticdude-swishes/swish-7.wav', 'ding': 'kenney-interface/confirmation_002.ogg'}
MUSIC = f'{LIB}/music/bgm-getting-it-done.mp3'
video, out, t_end = sys.argv[1], sys.argv[2], float(sys.argv[3])
HERE = os.path.dirname(os.path.abspath(__file__))
ev = json.load(open(os.path.join(HERE, 'events.json')))
sfx = [s for s in ev['sfx'] if s[1] < t_end - 0.3]
ins = ['-i', video, '-i', os.path.join(HERE, 'audio/narration_chapters.wav'), '-i', MUSIC]
fl = [f'[1:a]atrim=0:{t_end},asetpts=PTS-STARTPTS,aresample=48000[nar]',
      f'[2:a]atrim=0:{t_end},asetpts=PTS-STARTPTS,aresample=48000,volume=0.13,afade=t=in:d=0.8,afade=t=out:st={t_end-2.5}:d=2.5[mus]']
labels = ['[nar]', '[mus]']
for i, (kind, t, vol) in enumerate(sfx):
    ins += ['-i', f'{LIB}/{SFXF[kind]}']
    ms = int(t * 1000)
    fl.append(f'[{3+i}:a]aresample=48000,aformat=channel_layouts=mono,volume={vol},adelay={ms}[s{i}]')
    labels.append(f'[s{i}]')
fl.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]')
subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(fl), '-map', '0:v', '-map', '[a]',
                '-dn', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-t', str(t_end), '-movflags', '+faststart', out], check=True)
print('wrote', out, 'sfx', len(sfx))

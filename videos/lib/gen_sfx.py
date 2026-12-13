#!/usr/bin/env python3
"""Synthesise the channel's own sound effects with ffmpeg (no licence needed): assets/sfx/*.wav
    buzz   - phone vibrating on a sofa (2 short buzzes)
    rip    - paper tearing (filtered noise with a crackly envelope)
    rumble - low ominous rumble (sub sine + brown noise swell)
"""
import os, subprocess
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/sfx')
os.makedirs(OUT, exist_ok=True)
S = {
    'buzz.wav': "aevalsrc='0.6*sin(2*PI*165*t)*sin(2*PI*30*t)*(lt(mod(t,0.55),0.32))':d=1.0:s=48000,"
                "highpass=f=90,lowpass=f=2400,afade=t=out:st=0.85:d=0.15",
    'rip.wav': "anoisesrc=d=0.55:c=white:a=0.9:r=48000,bandpass=f=2600:width_type=h:w=3000,"
               "volume='0.25+0.75*abs(sin(2*PI*37*t))*exp(-1.8*t)':eval=frame,afade=t=in:d=0.01,afade=t=out:st=0.35:d=0.2",
    'rumble.wav': "aevalsrc='0.55*sin(2*PI*48*t)+0.35*sin(2*PI*61*t)':d=2.6:s=48000[a];"
                  "anoisesrc=d=2.6:c=brown:a=0.5:r=48000,lowpass=f=180[b];[a][b]amix=inputs=2,"
                  "afade=t=in:d=0.9,afade=t=out:st=1.6:d=1.0",
}
for name, f in S.items():
    if ';' in f:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-filter_complex', f, '-ac', '1', os.path.join(OUT, name)]
    else:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f, '-ac', '1', os.path.join(OUT, name)]
    subprocess.run(cmd, check=True)
    print(name)

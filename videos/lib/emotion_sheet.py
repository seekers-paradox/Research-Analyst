"""Render a 4x4 emotion/pose sheet of the rig for review."""
import sys, os
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stickman_rig import Rig, Timeline
CELLS = [('happy', 'wave'), ('excited', 'celebrate'), ('proud', 'proud'), ('love', 'idle'),
         ('sad', 'sad'), ('angry', 'angry'), ('surprised', 'shock'), ('scared', 'panic'),
         ('confused', 'scratch'), ('embarrassed', 'shy'), ('tired', 'tired'), ('frustrated', 'fists'),
         ('thinking', 'think'), ('bored', 'watch'), ('determined', 'point'), ('neutral', 'facepalm')]
S, CW, CH = 2, 320, 300
img = Image.new('RGB', (CW * 4 * S, CH * 4 * S), (254, 254, 252))
d = ImageDraw.Draw(img)
rig = Rig(r=30)
t = float(sys.argv[1]) if len(sys.argv) > 1 else 0.6
for i, (emo, pose) in enumerate(CELLS):
    cx, cy = (i % 4) * CW + CW / 2, (i // 4) * CH
    st = Timeline([dict(t=0, pose=pose, emotion=emo)], cx).state(t)
    for pts, col, w in rig.paths(st, cx, cy + 240):
        d.line([(x * S, y * S) for x, y in pts], fill=col, width=int(w * S), joint='curve')
    d.text(((cx - 60) * S, (cy + 258) * S), f'{emo} / {pose}', fill=(86, 86, 86), font_size=15 * S)
out = sys.argv[2] if len(sys.argv) > 2 else 'emotion_sheet.png'
img.resize((CW * 4, CH * 4)).save(out)
print(out)

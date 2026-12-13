#!/usr/bin/env python3
"""Automatic motion checks for toon characters (catches what still frames hide).

    python3 videos/lib/motion_qa.py <project_dir> [--sheet]

Samples every character at 30 fps through the whole Short, using the same rig as the renderer, and flags:
  detour       a hand travels much farther than the straight line between two poses (flings / swinging out)
  wrong_way    a hand starts a move in the opposite direction to where it ends up
  hand_jump    a hand teleports (> 0.7 head-radius in one frame; cartoon snaps up to that are fine)
  elbow_flip   an elbow pops (jumps much farther than the hand in one frame)
  arms_cross   the two forearms cross into an X (unless both hands hold a two-handed prop)
  body_snap    the whole body jumps (e.g. a key that snaps to a different pose)
  walk_arms    while walking, both arms swing the same way (should be opposite)
  foot_slide   a planted foot slides along the floor during a walk
Writes <project>/out/motion_qa.json; with --sheet also out/motion_flags.png (frames around each flag).
Exit code 1 when anything is flagged.
"""
import json, math, os, sys

FPS = 30


def load_project(P):
    """Run the project's render.py without rendering; returns its namespace (with color_world loaded)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
    old = os.getcwd()
    os.chdir(P)
    src = open('render.py').read()
    src = src.replace('\nrender()\n', '\n')
    g = {'__file__': os.path.abspath('render.py'), '__name__': 'motion_qa'}
    argv = sys.argv
    sys.argv = ['render.py']
    exec(compile(src, 'render.py', 'exec'), g)
    sys.argv = argv
    os.chdir(old)
    return g


def seg_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)


def analyse(g, dur):
    import color_world as CW
    import b9engine as E
    flags = []
    # camera cuts (instant camera moves): a jump across a cut is an edit, not motion, so frames next to one are skipped
    cuts = [c['t'] for c in E.CAM if c['dur'] < 0.02 and c['t'] > 0.05]

    def at_cut(t0, t1=None):
        t1 = t0 if t1 is None else t1
        return any(t0 - 0.07 <= c <= t1 + 0.07 for c in cuts)
    for ai, a in enumerate(CW.ACTORS):
        if not a.get('toon'):
            continue
        tl, rig, r = a['tl'], a['rig'], a['r']
        name = {'tuft': 'main', 'spiky': 'friend'}.get(rig.L.get('hair'), f'actor{ai}')
        t0, t1 = max(0.0, a['t0']), min(dur, a['t1'])
        T = [t0 + i / FPS for i in range(int((t1 - t0) * FPS))]
        S, Jl = [], []
        for t in T:
            s = tl.state(t, r)
            S.append(s)
            Jl.append(rig.joints(s, s['x'], a['ground']))

        def rel(i, side):
            h, sh = Jl[i][f'{side}_hand'], Jl[i][f'{side}_sh']
            return (h[0] - sh[0], h[1] - sh[1])

        def busy(i):     # deliberate cyclic motion (gesture, wave, flail, bounce) -> not a transition artefact
            s = S[i]
            return s.get('walk_w', 0) > 0.05 or s.get('gesture', 0) > 0.05 or s.get('wave', 0) > 0.05 or s.get('flail', 0) > 0.05 or s.get('bounce', 0) > 0.05

        # ---- per-transition hand path checks
        for k in tl.keys[1:]:
            d = k.get('dur', 0.35)
            ws, we = k['t'] - d, k['t'] + 0.12
            idx = [i for i, t in enumerate(T) if ws <= t <= we]
            turns = any(S[i]['face'] != S[i - 1]['face'] for i in idx if i > 0)
            if len(idx) < 4 or any(busy(i) for i in idx) or at_cut(ws, we) or turns:
                continue
            for side in 'lr':
                P = [rel(i, side) for i in idx]
                path = sum(math.dist(P[j], P[j + 1]) for j in range(len(P) - 1))
                straight = math.dist(P[0], P[-1])
                if path > 0.6 * r and path > 1.6 * max(straight, 0.25 * r):
                    flags.append(dict(kind='detour', who=name, side=side, t=round(k['t'], 2),
                                      detail=f'hand path {path / r:.2f}r vs straight {straight / r:.2f}r'))
                if straight > 0.5 * r:
                    q = max(2, len(P) // 4)
                    v0 = (P[q][0] - P[0][0], P[q][1] - P[0][1])
                    vt = (P[-1][0] - P[0][0], P[-1][1] - P[0][1])
                    m0 = math.hypot(*v0)
                    if m0 > 0.12 * r and (v0[0] * vt[0] + v0[1] * vt[1]) / (m0 * straight) < -0.3:
                        flags.append(dict(kind='wrong_way', who=name, side=side, t=round(ws, 2),
                                          detail=f'starts {m0 / r:.2f}r the opposite way'))
        # ---- per-frame checks
        last = {}
        for i in range(1, len(T)):
            t, s, J, Jp = T[i], S[i], Jl[i], Jl[i - 1]
            if at_cut(T[i - 1], t) or s['face'] != S[i - 1]['face']:   # an edit, or a deliberate one-frame turn
                continue
            hop = s['hop'] > 0.05 * r or S[i - 1]['hop'] > 0.05 * r
            for side in 'lr':
                h, hp = rel(i, side), rel(i - 1, side)
                if math.dist(h, hp) > 0.7 * r and not busy(i):
                    flags.append(dict(kind='hand_jump', who=name, side=side, t=round(t, 2),
                                      detail=f'{math.dist(h, hp) / r:.2f}r in one frame'))
                sh, e = J[f'{side}_sh'], J[f'{side}_el']
                shp, ep = Jp[f'{side}_sh'], Jp[f'{side}_el']
                de = math.dist((e[0] - sh[0], e[1] - sh[1]), (ep[0] - shp[0], ep[1] - shp[1]))
                dh = math.dist(h, hp)
                if de > 0.45 * r and de > 2.2 * dh and not busy(i):
                    flags.append(dict(kind='elbow_flip', who=name, side=side, t=round(t, 2),
                                      detail=f'elbow jumped {de / r:.2f}r while the hand moved {dh / r:.2f}r'))
            walking = s.get('walk_w', 0) > 0.05      # arms swinging past each other mid-stride is a normal walk
            if not walking and seg_cross(J['l_el'], J['l_hand'], J['r_el'], J['r_hand']):
                if t - last.get('arms_cross', -9) > 0.5:
                    flags.append(dict(kind='arms_cross', who=name, side='both', t=round(t, 2), detail='forearms cross'))
                last['arms_cross'] = t
            dp = math.dist(J['pelvis'], Jp['pelvis'])
            walking = s.get('walk_w', 0) > 0.05
            if dp > 0.3 * r and not hop and not walking and s['bounce'] < 0.05:
                flags.append(dict(kind='body_snap', who=name, side='-', t=round(t, 2), detail=f'pelvis moved {dp / r:.2f}r in one frame'))
        # ---- walk checks
        wi = [i for i in range(1, len(T)) if S[i].get('walk_w', 0) > 0.6]
        if len(wi) > 8:
            vl = [rel(i, 'l')[0] - rel(i - 1, 'l')[0] for i in wi]
            vr = [rel(i, 'r')[0] - rel(i - 1, 'r')[0] for i in wi]
            ml, mr = sum(vl) / len(vl), sum(vr) / len(vr)
            cov = sum((a_ - ml) * (b_ - mr) for a_, b_ in zip(vl, vr))
            nl = math.sqrt(sum((a_ - ml) ** 2 for a_ in vl)) or 1
            nr = math.sqrt(sum((b_ - mr) ** 2 for b_ in vr)) or 1
            corr = cov / (nl * nr)
            if corr > 0.3:
                flags.append(dict(kind='walk_arms', who=name, side='both', t=round(T[wi[0]], 2),
                                  detail=f'arms swing together (corr {corr:+.2f})'))
            g_ = a['ground'] - rig.foot_h
            for side in 'lr':
                slide = [abs(Jl[i][f'{side}_foot'][0] - Jl[i - 1][f'{side}_foot'][0]) for i in wi
                         if abs(Jl[i][f'{side}_foot'][1] - g_) < 0.02 * r and abs(Jl[i - 1][f'{side}_foot'][1] - g_) < 0.02 * r]
                med = sorted(slide)[len(slide) // 2] if slide else 0.0   # median: a swing foot skimming the floor is not a slide
                if slide and med > 0.04 * r:
                    flags.append(dict(kind='foot_slide', who=name, side=side, t=round(T[wi[0]], 2),
                                      detail=f'planted foot slides {med / r:.3f}r/frame'))
    flags.sort(key=lambda f: f['t'])
    return flags


def sheet(g, flags, out, P):
    from PIL import Image, ImageDraw
    import b9engine as E
    os.environ['COVER'] = '1'
    E.CAM.clear()
    rows = flags[:10]
    if not rows:
        return
    W, Hh = 216, 240
    im = Image.new('RGB', (W * 5, Hh * len(rows)), 'white')
    for ri, f in enumerate(rows):
        for ci, dt in enumerate((-0.2, -0.1, 0.0, 0.1, 0.2)):
            fr = g['frame'](max(0.0, f['t'] + dt)).crop((0, 420, 1080, 1620)).resize((W, Hh - 20))
            im.paste(fr, (ci * W, ri * Hh + 20))
        ImageDraw.Draw(im).text((4, ri * Hh + 4), f"{f['t']}s {f['who']} {f['side']} {f['kind']}: {f['detail']}", fill=(200, 0, 0))
    im.save(out)


def main():
    P = os.path.abspath(sys.argv[1])
    g = load_project(P)
    import b9engine as E
    flags = analyse(g, E.DUR)
    os.makedirs(os.path.join(P, 'out'), exist_ok=True)
    json.dump(dict(passed=not flags, count=len(flags), flags=flags), open(os.path.join(P, 'out/motion_qa.json'), 'w'), indent=1)
    for f in flags:
        print(f"  FLAG {f['t']:6.2f}s  {f['who']:7s} {f['side']:4s} {f['kind']:11s} {f['detail']}")
    print(f'  motion check: {len(flags)} flag(s)')
    if '--sheet' in sys.argv and flags:
        sheet(g, flags, os.path.join(P, 'out/motion_flags.png'), P)
    sys.exit(1 if flags else 0)


if __name__ == '__main__':
    main()

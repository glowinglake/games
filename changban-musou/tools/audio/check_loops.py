"""Checks the engine recordings of tests/audio_loops.gd: does the loop wrap without a glitch?  run.sh check_loops.py <godot log> """
import os, re, sys, json
import numpy as np
import soundfile as sf
from scipy import signal as sg
HERE = os.path.dirname(os.path.abspath(__file__))
SFX = os.path.abspath(os.path.join(HERE, '..', '..', 'next', 'game', 'assets', 'audio', 'sfx'))


def main(log):
    rows = []
    for line in open(log):
        m = re.match(r'LOOP (\S+) (\S+) len ([\d.]+) start ([\d.]+)', line.strip())
        if m:
            rows.append((m.group(1), m.group(2), float(m.group(3)), float(m.group(4))))
    worst = []
    for key, fn, ln, st in rows:
        rp = f'/tmp/sfxwork/loop_{key}.wav'
        if not os.path.exists(rp):
            continue
        rec, sr = sf.read(rp, dtype='float64', always_2d=True)
        src, ssr = sf.read(os.path.join(SFX, fn), dtype='float64', always_2d=True)
        if ssr != sr:
            src = sg.resample_poly(src, sr, ssr, axis=0)
        if src.shape[1] == 1:
            src = np.repeat(src, 2, axis=1)
        n = len(src)
        # ideal signal from `start`, as a long loop
        tile = np.concatenate([src, src, src])
        s0 = int(st * sr)
        ideal = tile[s0:s0 + int(2.2 * sr)]
        # latency and gain from the part before the wrap
        pre = int((ln - st - 0.1) * sr)
        a = rec[:, 0][:int(0.5 * sr)]
        best, lag = -1, 0
        c = sg.correlate(rec[:int(0.9 * sr), 0], ideal[:int(0.35 * sr), 0], mode='valid')
        lag = int(np.argmax(np.abs(c)))
        seg = rec[lag:lag + len(ideal)]
        L = min(len(seg), len(ideal))
        seg, idl = seg[:L], ideal[:L]
        g = float((seg * idl).sum() / ((idl * idl).sum() + 1e-12))
        res = seg - g * idl
        w = int(0.005 * sr)
        r = np.sqrt(sg.lfilter(np.ones(w) / w, [1], (res[:, 0] ** 2 + res[:, 1] ** 2) / 2))
        tw = int((ln - st) * sr)          # wrap position inside seg
        around = r[max(0, tw - w):tw + 3 * w].max()
        base = np.median(r[int(0.05 * sr):max(int(0.06 * sr), tw - int(0.1 * sr))]) + 1e-9
        sig = np.sqrt((idl ** 2).mean())
        worstres = float(around / base)
        worst.append((worstres, key, round(g, 3), round(20 * np.log10(around / (sig * abs(g) + 1e-9) + 1e-9), 1)))
    worst.sort(reverse=True)
    print('loops checked:', len(worst))
    print('residual at the wrap / residual elsewhere (1 = nothing special), and residual at the wrap vs signal level (dB):')
    for x in worst[:12]:
        print('  %-24s ratio %6.2f  gain %.3f  wrap residual %6.1f dB re signal' % (x[1], x[0], x[2], x[3]))
    bad = [x for x in worst if x[0] > 4.0 and x[3] > -28]
    print('GLITCHES:', [x[1] for x in bad] if bad else 'none')


if __name__ == '__main__':
    main(sys.argv[1])

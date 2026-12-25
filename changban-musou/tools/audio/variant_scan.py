"""Do the variants of a key differ from each other?  run.sh variant_scan.py  -> prints keys whose variants are too alike (waveform correlation or spectral distance)."""
import glob, os, sys, json
import numpy as np, soundfile as sf
from scipy import signal as sg
import keys as K
D = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'next', 'game', 'assets', 'audio', 'sfx'))

def feat(x, sr):
    f, t, S = sg.spectrogram(x, sr, nperseg=1024, noverlap=512)
    b = np.array_split(np.arange(len(f)), 24)
    M = np.stack([S[i].sum(0) for i in b])
    M = 10 * np.log10(M + 1e-12)
    # time-normalise to 40 frames
    idx = np.linspace(0, M.shape[1] - 1, 40).astype(int)
    return M[:, idx]

bad = []
rows = []
for key, m in K.K.items():
    if m['n'] < 2 or m['loop']:
        continue
    xs, srs = [], []
    for v in range(m['n']):
        p = os.path.join(D, f'{key}_{v:02d}.wav')
        if not os.path.exists(p):
            continue
        x, sr = sf.read(p, dtype='float32', always_2d=True)
        xs.append(x.mean(1)); srs.append(sr)
    if len(xs) < 2:
        continue
    F = [feat(x, srs[0]) for x in xs]
    ds = []
    cs = []
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            ds.append(float(np.sqrt(((F[i] - F[j]) ** 2).mean())))
            n = min(len(xs[i]), len(xs[j]), 8000)
            a, b = xs[i][:n], xs[j][:n]
            cs.append(float(np.abs(np.corrcoef(a, b)[0, 1])) if n > 10 else 0.0)
    rows.append((key, min(ds), max(cs)))
rows.sort(key=lambda r: r[1])
print('keys', len(rows), ' median min-distance %.1f dB' % np.median([r[1] for r in rows]))
print('most alike (spectral rms dist dB, max |corr| of first 0.18 s):')
for r in rows[:25]:
    print(f'  {r[0]:28s} dist {r[1]:5.2f}  corr {r[2]:.2f}')
print('highest waveform correlation:')
for r in sorted(rows, key=lambda r: -r[2])[:10]:
    print(f'  {r[0]:28s} dist {r[1]:5.2f}  corr {r[2]:.2f}')

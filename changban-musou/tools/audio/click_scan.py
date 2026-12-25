"""Finds clicks (single-sample discontinuities) inside SFX files: places where the sample-to-sample jump is far larger than the
local signal activity. run.sh click_scan.py [glob]   prints the worst files."""
import glob, os, sys, fnmatch
import numpy as np
import soundfile as sf

D = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'next', 'game', 'assets', 'audio', 'sfx'))


def scan(path):
    x, sr = sf.read(path, dtype='float32', always_2d=True)
    x = x.mean(1)
    if len(x) < 400:
        return []
    d = np.abs(np.diff(x))
    k = max(8, int(sr * 0.004))
    # local activity: max of |diff| excluding the point itself, over +-4 ms, smoothed with rms
    pad = np.pad(d, k, mode='edge')
    win = np.lib.stride_tricks.sliding_window_view(pad, 2 * k + 1)
    rms = np.sqrt((win ** 2).mean(1))
    ratio = d / (rms + 1e-5)
    # a click: jump 6x the local rms and at least 0.02 absolute, not in the first 15 ms (attack)
    idx = np.where((ratio > 6.0) & (d > 0.02))[0]
    idx = idx[idx > int(sr * 0.015)]
    out = []
    for i in idx:
        if not out or i - out[-1][0] > sr * 0.01:
            out.append((int(i), float(d[i]), float(ratio[i])))
    return [(i / sr, round(a, 3), round(r, 1)) for i, a, r in out]


if __name__ == '__main__':
    pat = sys.argv[1] if len(sys.argv) > 1 else '*.wav'
    res = []
    for p in sorted(glob.glob(os.path.join(D, pat))):
        c = scan(p)
        if c:
            res.append((os.path.basename(p), c))
    print(len(res), 'files with clicks')
    res.sort(key=lambda r: -max(c[1] for c in r[1]))
    for f, c in res[:40]:
        print(f, c[:4])

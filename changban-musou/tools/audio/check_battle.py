"""Level check of one minute of battle from tests/audio_battle.gd (real mixer, per bus recordings).  run.sh check_battle.py"""
import os, sys
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy import signal as sg
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PH = [('walk 0-12', 3, 12), ('fight 12-30', 14, 30), ('officer 30-34', 30, 34), ('musou 34-46', 35, 46), ('calm 46-60', 48, 60)]


def load(b):
    p = f'/tmp/sfxwork/battle_{b}.wav'
    if not os.path.exists(p):
        return None, None
    x, sr = sf.read(p, dtype='float64', always_2d=True)
    return x, sr


def lufs(x, sr):
    if len(x) < sr * 0.5 or np.abs(x).max() < 1e-6:
        return -90.0
    v = pyln.Meter(sr).integrated_loudness(x)
    return -90.0 if not np.isfinite(v) else v


def series(x, sr, win=3.0, hop=1.0):
    m = pyln.Meter(sr)
    out = []
    for t in np.arange(0, len(x) / sr - win + 1e-6, hop):
        seg = x[int(t * sr):int((t + win) * sr)]
        out.append(lufs(seg, sr))
    return np.array(out)


def main():
    scale = 1.0
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        for line in open(sys.argv[1]):
            if line.startswith('SCALE '):
                scale = float(line.split()[1])
    print('time scale audio/wall: %.3f' % scale)
    ph = [(n, a * scale, b * scale) for n, a, b in PH]
    stems = {}
    for b in ('Master', 'Music', 'SFX', 'Voice', 'Ambience'):
        x, sr = load(b)
        if x is not None:
            stems[b] = (x, sr)
    if 'Master' not in stems:
        print('no recordings'); return
    # The stems are recorded before the bus volume (trim + settings slider), the master before the master slider: make them comparable.
    import re
    trim = dict(re.findall(r'"(\w+)": (-?[\d.]+)', re.search(r'const TRIM := \{(.*?)\}', open('/Users/yinyi/changban-musou/next/game/scripts/audio/audio_bus.gd').read()).group(1)))
    slider = {'Music': 0.7, 'SFX': 0.9, 'Voice': 0.9, 'Ambience': 0.8}
    gain = {k: float(trim[k]) + 20 * np.log10(slider[k]) for k in slider}
    print('bus gain applied after the recording (dB):', {k: round(v, 1) for k, v in gain.items()})
    sr = stems['Master'][1]
    n = len(stems['Master'][0]) / sr
    print(f'recorded {n:.1f} s')
    print('phase table: LUFS with the bus gain included (Master as recorded)')
    print('%-14s' % 'phase (LUFS)', *['%9s' % b for b in stems], '   music-vs-sfx  ambience-vs-music')
    for name, a, b in ph:
        row = {}
        for k, (x, s) in stems.items():
            row[k] = lufs(x[int(a * s):int(b * s)], s) + gain.get(k, 0.0)
        print('%-14s' % name, *['%9.1f' % row[k] for k in stems], '   %8.1f      %8.1f' % (row.get('SFX', -90) - row.get('Music', -90), row.get('Ambience', -90) - row.get('Music', -90)))
    x, s = stems['Master']
    print('master: integrated %.1f LUFS, peak %.2f dBFS, clipped %d' % (lufs(x, s), 20 * np.log10(np.abs(x).max() + 1e-12), int((np.abs(x) >= 0.999).sum())))
    ser = {k: series(v[0], v[1]) + gain.get(k, 0.0) for k, v in stems.items()}
    ms = ser['Master']
    print('master short-term (3 s) LUFS min/median/max: %.1f / %.1f / %.1f   range (p95-p10) %.1f LU' % (ms.min(), np.median(ms), ms.max(), np.percentile(ms, 95) - np.percentile(ms, 10)))
    # the ambience bed alone: level and brightness (a constant hiss would be loud and bright)
    if 'Ambience' in stems:
        xa, sa = stems['Ambience']
        f, p = sg.welch(xa.mean(1), sa, nperseg=8192)
        tot = p.sum()
        print('ambience stem: %.1f LUFS (before its bus gain), energy above 4 kHz %.1f %%, above 8 kHz %.1f %%, below 200 Hz %.1f %%' % (lufs(xa, sa), p[f > 4000].sum() / tot * 100, p[f > 8000].sum() / tot * 100, p[f < 200].sum() / tot * 100))
    # music ducking: 400 ms momentary loudness of the music stem, how far it dips in fights
    if 'Music' in stems:
        xm, sm = stems['Music']
        w = int(0.6 * sm)
        mom = np.array([lufs(xm[i:i + w], sm) for i in range(0, len(xm) - w, int(0.2 * sm))])
        tm = np.arange(len(mom)) * 0.2
        for name, a, b in ph:
            sel = mom[(tm >= a) & (tm < b)]
            print('music 0.6 s loudness in %-14s median %.1f  min %.1f  max %.1f' % (name, np.median(sel), sel.min(), sel.max()))
    fig, ax = plt.subplots(2, 1, figsize=(13, 7), gridspec_kw={'height_ratios': [1, 1]})
    for k, v in ser.items():
        ax[0].plot(np.arange(len(v)) + 1.5, v, label=k, lw=2 if k == 'Master' else 1.2)
    for name, a, b in ph:
        ax[0].axvline(a, color='#999', lw=0.5)
    ax[0].set_ylim(-60, -8); ax[0].set_ylabel('short-term LUFS (3 s), bus gain included'); ax[0].legend(ncol=5, fontsize=8); ax[0].grid(alpha=0.3)
    f_, t_, S = sg.spectrogram(x.mean(1), s, nperseg=2048, noverlap=1536)
    S = 10 * np.log10(S + 1e-14)
    ax[1].pcolormesh(t_, f_[1:], S[1:], shading='auto', vmin=S.max() - 90, vmax=S.max(), cmap='magma'); ax[1].set_yscale('log'); ax[1].set_ylim(30, 20000)
    ax[1].set_xlabel('s (master after the limiter)')
    os.makedirs('/Users/yinyi/changban-musou/docs/reports/sound_previews', exist_ok=True)
    fig.savefig('/Users/yinyi/changban-musou/docs/reports/sound_previews/battle_levels.png', dpi=70, bbox_inches='tight')


if __name__ == '__main__':
    main()

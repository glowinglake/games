"""Spectrogram + waveform montages of sound effects, so that the sounds can be looked at.
   viz_sfx.montages(keys, sfx_dir, out_dir='/tmp/sfxwork', ncol=4, per=12)  -> spec_<n>.png
   run.sh viz_sfx.py hit_flesh_heavy hit_armor_heavy ...   (variant 0 of each key)  [--v N] [--old file.wav ...]"""
import os, sys
import numpy as np
import soundfile as sf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from scipy import signal as sg


def load(path):
    x, sr = sf.read(path, dtype='float32', always_2d=True)
    return x.mean(1), sr


def cell(fig, gs, i, ncol, x, sr, title):
    r, c = divmod(i, ncol)
    sub = gs[r, c].subgridspec(2, 1, height_ratios=[1, 3], hspace=0.05)
    a0 = fig.add_subplot(sub[0])
    t = np.arange(len(x)) / sr
    a0.plot(t, x, lw=0.4, color='#223')
    a0.set_xlim(0, t[-1])
    a0.set_ylim(-1, 1)
    a0.set_xticks([]); a0.set_yticks([])
    a0.set_title(title, fontsize=7, pad=2)
    a1 = fig.add_subplot(sub[1])
    f, tt_, S = sg.spectrogram(x, sr, nperseg=1024, noverlap=896, window='hann')
    S = 10 * np.log10(S + 1e-14)
    a1.pcolormesh(tt_, f[1:], S[1:], shading='auto', vmin=S.max() - 80, vmax=S.max(), cmap='magma')
    a1.set_yscale('log')
    a1.set_ylim(30, 20000)
    a1.set_xlim(0, t[-1])
    a1.set_yticks([60, 250, 1000, 4000, 16000])
    a1.set_yticklabels(['60', '250', '1k', '4k', '16k'], fontsize=5)
    a1.tick_params(axis='x', labelsize=5, pad=1)


def montage_files(items, out, ncol=4):
    """items: [(title, path)]"""
    rows = (len(items) + ncol - 1) // ncol
    fig = plt.figure(figsize=(ncol * 4.6, rows * 2.5))
    gs = GridSpec(rows, ncol, figure=fig, hspace=0.45, wspace=0.18)
    for i, (title, path) in enumerate(items):
        x, sr = load(path)
        cell(fig, gs, i, ncol, x, sr, title)
    fig.savefig(out, dpi=80, bbox_inches='tight')
    plt.close(fig)


def montages(keys, sfx_dir, out_dir='/tmp/sfxwork', ncol=4, per=12, tag='spec'):
    os.makedirs(out_dir, exist_ok=True)
    items = []
    for k in keys:
        p = os.path.join(sfx_dir, f'{k}_00.wav')
        if os.path.exists(p):
            items.append((k, p))
    for n, i in enumerate(range(0, len(items), per)):
        montage_files(items[i:i + per], os.path.join(out_dir, f'{tag}_{n:02d}.png'), ncol)


if __name__ == '__main__':
    args = sys.argv[1:]
    here = os.path.dirname(os.path.abspath(__file__))
    sfx = os.path.abspath(os.path.join(here, '..', '..', 'next', 'game', 'assets', 'audio', 'sfx'))
    items = []
    v = 0
    for a in args:
        if a.startswith('--v='):
            v = int(a[4:]); continue
        if a.endswith('.wav'):
            items.append((os.path.basename(a), a))
        else:
            items.append((f'{a} v{v}', os.path.join(sfx, f'{a}_{v:02d}.wav')))
    montage_files(items, '/tmp/sfxwork/view.png', 3 if len(items) <= 6 else 4)
    print('/tmp/sfxwork/view.png')

"""Piano roll + spectrogram + loudness picture of a track.  Used by build_music.py; can be called alone:  viz.piano_roll(score, layer, png)"""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Rectangle
from scipy import signal

import mixer as MX

FAM = {
    'str': '#4c78a8', 'wood': '#59a14f', 'brass': '#e15759', 'choir': '#b07aa1', 'cn': '#f28e2b', 'perc': '#9c755f',
    'gtr': '#d37295', 'bass': '#76b7b2', 'syn': '#bab0ac',
}


def family(name):
    n = name.split('_')[0]
    if n in ('vn1', 'vn2', 'va', 'vc', 'cb', 'str', 'violin', 'viola', 'cello', 'vn', 'vc', 'cb'):
        return 'str'
    if n in ('flute', 'piccolo', 'oboe', 'eh', 'clarinet', 'bassoon'):
        return 'wood'
    if n in ('horn', 'horn2', 'trumpet', 'trombone', 'tuba', 'brass', 'synbrass', 'synbrass2'):
        return 'brass'
    if n in ('choir', 'solo', 'synth'):
        return 'choir'
    if n in ('erhu', 'gaohu', 'pipa', 'pipa2', 'ruan', 'guzheng', 'guzheng2', 'yangqin', 'harp', 'dizi', 'dizi2', 'xiao', 'suona', 'sheng', 'bells'):
        return 'cn'
    if n in ('gtr',):
        return 'gtr'
    if n in ('bass',):
        return 'bass'
    if n in ('taiko', 'timp', 'cbd', 'tanggu', 'tanggu2', 'kit', 'woodblock', 'temple', 'agogo', 'revcym', 'marimba', 'vibes', 'glock', 'celesta'):
        return 'perc'
    return 'syn'


def piano_roll(score, layer, png, secs=None):
    parts = [p for p in score.layer_parts(layer) if p.notes]
    fig = plt.figure(figsize=(22, 9))
    ax = fig.add_axes([0.05, 0.12, 0.93, 0.80])
    rects, cols = [], []
    drum_rows = {}
    lo, hi = 127, 0
    for p in parts:
        fam = FAM[family(p.inst_name)]
        for t, d, pitch, v in p.notes:
            t0, t1 = score.seconds(t), score.seconds(t + d)
            if p.inst['drum'] or p.inst_name in ('taiko', 'timp', 'cbd', 'tanggu', 'tanggu2'):
                y = 12 + (pitch % 24) * 0.5 if p.inst['drum'] else pitch
            else:
                y = pitch
            if not p.inst['drum']:
                lo, hi = min(lo, y), max(hi, y)
            rects.append(Rectangle((t0, y - 0.4), max(t1 - t0, 0.05), 0.8))
            cols.append((*matplotlib_color(fam), 0.35 + 0.65 * v / 127))
    ax.add_collection(PatchCollection(rects, facecolors=cols, edgecolors='none'))
    dur = score.duration()
    ax.set_xlim(0, dur)
    ax.set_ylim(max(0, lo - 3), min(127, hi + 3))
    ax.set_xlabel('seconds')
    ax.set_ylabel('MIDI pitch (drums folded in)')
    for name, b0, bars in score.sections:
        x = score.seconds(score.at(b0))
        ax.axvline(x, color='k', lw=0.8, alpha=0.5)
        ax.text(x + 0.3, ax.get_ylim()[1] - 1.5, name, fontsize=8, va='top')
    handles = [Rectangle((0, 0), 1, 1, color=c) for c in FAM.values()]
    ax.legend(handles, list(FAM), ncol=9, loc='lower center', bbox_to_anchor=(0.5, -0.17), fontsize=8)
    ax.set_title(f'{score.id} [{layer}]  {score.key}  {score.bpm} bpm  {len(parts)} parts  {dur:.0f} s')
    fig.savefig(png, dpi=70)
    plt.close(fig)


def matplotlib_color(h):
    return matplotlib.colors.to_rgb(h)


def spectrogram(y, png, title='', sections=None, loop_seam=True):
    m = y.mean(1)
    f, t, S = signal.spectrogram(m, MX.SR, nperseg=4096, noverlap=3072)
    fig, axs = plt.subplots(2, 1, figsize=(22, 9), gridspec_kw={'height_ratios': [3, 1]})
    sel = f < 16000
    axs[0].pcolormesh(t, f[sel], 10 * np.log10(S[sel] + 1e-14), shading='auto', vmin=-110, vmax=-40, cmap='magma')
    axs[0].set_yscale('symlog', linthresh=200)
    axs[0].set_ylim(30, 16000)
    axs[0].set_xlim(0, len(y) / MX.SR)
    axs[0].set_title(title)
    if sections:
        for nm, t0, t1 in sections:
            axs[0].axvline(t0, color='w', lw=0.5, alpha=0.6)
            axs[0].text(t0 + 0.3, 12000, nm, color='w', fontsize=8)
    st = []
    import pyloudnorm as pyln
    meter = pyln.Meter(MX.SR)
    k = int(3 * MX.SR)
    tt = []
    for i in range(0, len(y) - k, MX.SR // 2):
        try:
            st.append(meter.integrated_loudness(y[i:i + k].astype(np.float64)))
        except Exception:
            st.append(-70)
        tt.append((i + k / 2) / MX.SR)
    axs[1].plot(tt, st)
    axs[1].axhline(-14, color='g', lw=0.6)
    axs[1].set_ylim(-34, -6)
    axs[1].set_ylabel('short-term LUFS')
    axs[1].set_xlim(0, len(y) / MX.SR)
    axs[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(png, dpi=60)
    plt.close(fig)

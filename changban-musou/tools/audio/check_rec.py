"""Analysis of the recordings made by next/game/tests/audio_record.gd (real engine output after the master limiter).
   run.sh check_rec.py   -> numbers and /tmp/sfxwork/rec_*.png"""
import os, sys
import numpy as np
import soundfile as sf
from scipy import signal as sg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyloudnorm as pyln
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def win_db(x, w):
    n = len(x) // w
    return 20 * np.log10(np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1)) + 1e-9)


def clicks(x, sr):
    """Isolated sample-level spikes: the 2nd difference far above its own local level (not the sharp start of a hit)."""
    d = np.abs(np.diff(x, 2))
    loc = np.sqrt(sg.lfilter(np.ones(96) / 96, [1], d ** 2)) + 1e-6          # local rms of the 2nd difference (past)
    loc_f = np.roll(loc, -96)                                                  # and the following 96 samples
    spike = (d > 0.06) & (d > 12 * loc) & (d > 12 * loc_f)
    idx = np.nonzero(spike)[0]
    # merge neighbours
    out = []
    for i in idx:
        if not out or i - out[-1] > 200:
            out.append(i)
    return out


def main():
    meter = None
    for name in ('stress', 'single', 'musou'):
        p = f'/tmp/sfxwork/rec_{name}.wav'
        if not os.path.exists(p):
            continue
        x, sr = sf.read(p, dtype='float64', always_2d=True)
        m = x.mean(1)
        meter = pyln.Meter(sr)
        L = meter.integrated_loudness(x)
        pk = 20 * np.log10(np.abs(x).max() + 1e-12)
        clip = int((np.abs(x) >= 0.999).sum())
        w = win_db(m, int(sr * 0.1))
        ck = clicks(m, sr)
        print(f'{name}: {len(x) / sr:.1f} s  peak {pk:.2f} dBFS  clipped samples {clip}  integrated {L:.1f} LUFS  100 ms rms min/max {w.min():.1f}/{w.max():.1f} dB  click candidates {len(ck)}')
        if name == 'single':
            print('   100 ms rms dB:', [round(v) for v in w])
        fig, ax = plt.subplots(2, 1, figsize=(14, 6), gridspec_kw={'height_ratios': [1, 2]})
        t = np.arange(len(m)) / sr
        ax[0].plot(t, m, lw=0.3); ax[0].set_ylim(-1, 1); ax[0].set_xlim(0, t[-1])
        for c in ck[:60]:
            ax[0].axvline(c / sr, color='r', lw=0.4)
        f, tt_, S = sg.spectrogram(m, sr, nperseg=1024, noverlap=768)
        S = 10 * np.log10(S + 1e-14)
        ax[1].pcolormesh(tt_, f[1:], S[1:], shading='auto', vmin=S.max() - 90, vmax=S.max(), cmap='magma'); ax[1].set_yscale('log'); ax[1].set_ylim(30, 20000)
        fig.savefig(f'/tmp/sfxwork/rec_{name}.png', dpi=70, bbox_inches='tight'); plt.close(fig)


if __name__ == '__main__':
    main()

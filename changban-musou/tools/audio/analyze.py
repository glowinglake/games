"""Measurements for finished audio and for scores.   python3 analyze.py <file.ogg|wav|flac> [...]   (prints JSON-ish report)"""
import json, os, sys
import numpy as np
import soundfile as sf
from scipy import signal
import pyloudnorm as pyln

import mixer as MX

SR = MX.SR


def load(path):
    x, sr = sf.read(path, dtype='float32', always_2d=True)
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0).astype(np.float32)
    return x


def short_term(x, win=3.0, hop=1.0):
    meter = pyln.Meter(SR)
    out = []
    k, h = int(win * SR), int(hop * SR)
    for i in range(0, max(1, len(x) - k + 1), h):
        seg = x[i:i + k]
        if len(seg) < k:
            break
        try:
            out.append(meter.integrated_loudness(seg.astype(np.float64)))
        except Exception:
            out.append(-70.0)
    return np.array(out)


def report(x, name='', loop=False, sections=None):
    meter = pyln.Meter(SR)
    r = {'name': name, 'dur_s': round(len(x) / SR, 2)}
    r['lufs'] = round(float(meter.integrated_loudness(x.astype(np.float64))), 2)
    st = short_term(x)
    if len(st):
        st = st[st > -60]
        r['st_lufs_min'] = round(float(st.min()), 1)
        r['st_lufs_max'] = round(float(st.max()), 1)
        r['lra'] = round(float(np.percentile(st, 95) - np.percentile(st, 10)), 1)
    r['sample_peak_db'] = round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 2)
    r['true_peak_db'] = round(float(20 * np.log10(MX.true_peak(x) + 1e-12)), 2)
    r['clipped_samples'] = int((np.abs(x) >= 0.999).sum())
    r['dc'] = round(float(np.abs(x.mean(0)).max()), 5)
    l, rr = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    r['stereo_corr'] = round(float(np.corrcoef(l, rr)[0, 1]), 3)
    mid, side = (l + rr) / 2, (l - rr) / 2
    r['side_over_mid_db'] = round(float(10 * np.log10((side ** 2).mean() / ((mid ** 2).mean() + 1e-20) + 1e-20)), 1)
    lv = MX.third_octave_levels(x)
    tg = MX.target_curve()
    i125, i4k = MX.BAND_CENTERS.index(125), MX.BAND_CENTERS.index(4000)
    off = np.median((lv - tg)[i125:i4k])
    dev = lv - (tg + off)
    r['spectrum_dev_db'] = {str(c): round(float(d), 1) for c, d in zip(MX.BAND_CENTERS, dev)}
    sm = np.convolve(np.pad(dev, 1, mode='edge'), np.ones(3) / 3, 'valid')      # smooth over 3 neighbouring 1/3-octave bands
    r['spectrum_max_dev_db'] = round(float(np.abs(sm[MX.BAND_CENTERS.index(50):MX.BAND_CENTERS.index(10000)]).max()), 1)
    # band energy shares
    f, p = signal.welch(mid, SR, nperseg=8192)
    tot = p.sum()
    sh = lambda a, b: round(float(p[(f >= a) & (f < b)].sum() / tot * 100), 1)
    r['energy_pct'] = {'sub<60': sh(0, 60), 'bass60-250': sh(60, 250), 'lowmid250-1k': sh(250, 1000), 'mid1-4k': sh(1000, 4000), 'high>4k': sh(4000, 22050)}
    cen = (f * p).sum() / tot
    r['centroid_hz'] = int(cen)
    # silence gaps (>1.5 s below -60 dB RMS in 100 ms windows)
    k = int(0.1 * SR)
    w = np.sqrt((x[:len(x) // k * k].reshape(-1, k, 2) ** 2).mean((1, 2)))
    quiet = w < 10 ** (-60 / 20)
    run = best = 0
    for q in quiet:
        run = run + 1 if q else 0
        best = max(best, run)
    r['longest_silence_s'] = round(best * 0.1, 1)
    if loop:
        seam = np.concatenate([x[-4:], x[:4]])
        d = np.abs(np.diff(seam, axis=0)).max()
        ref = np.percentile(np.abs(np.diff(x, axis=0)).max(1), 99.9)
        r['loop_seam_jump_ratio'] = round(float(d / (ref + 1e-9)), 2)   # < ~1.5 = clean
        a = np.sqrt((x[-int(.25 * SR):] ** 2).mean()); b = np.sqrt((x[:int(.25 * SR)] ** 2).mean())
        r['loop_edge_rms_db'] = [round(float(20 * np.log10(a + 1e-9)), 1), round(float(20 * np.log10(b + 1e-9)), 1)]
    if sections:
        rows = []
        for nm, t0, t1 in sections:
            seg = x[int(t0 * SR):int(t1 * SR)]
            if len(seg) > SR:
                rows.append((nm, round(t0, 1), round(float(meter.integrated_loudness(seg.astype(np.float64))), 1)))
        r['section_lufs'] = rows
        if rows:
            v = [q[2] for q in rows if q[2] > -60]
            r['section_range_db'] = round(max(v) - min(v), 1)
    return r


def verdict(r, kind='int', loop=True):
    """list of problems against the shared standard."""
    prob = []
    tgt = MX.LUFS_TARGET[kind]
    if abs(r['lufs'] - tgt) > 0.5:
        prob.append(f"loudness {r['lufs']} LUFS, target {tgt}")
    if r['true_peak_db'] > -0.9:
        prob.append(f"true peak {r['true_peak_db']} dBTP above -1")
    if r['clipped_samples'] > 0:
        prob.append(f"{r['clipped_samples']} clipped samples")
    if r['spectrum_max_dev_db'] > (5 if r['dur_s'] >= 60 else 7):
        prob.append(f"spectrum deviates {r['spectrum_max_dev_db']} dB from target in 50 Hz..10 kHz")
    if r['dc'] > 0.01:
        prob.append('DC offset')
    if r['longest_silence_s'] > 1.5:
        prob.append(f"silence of {r['longest_silence_s']} s")
    if loop and r.get('loop_seam_jump_ratio', 0) > 2.0:
        prob.append(f"loop seam jump ratio {r['loop_seam_jump_ratio']}")
    if r['stereo_corr'] > 0.97:
        prob.append('nearly mono')
    return prob


if __name__ == '__main__':
    for p in sys.argv[1:]:
        x = load(p)
        r = report(x, os.path.basename(p), loop=True)
        print(json.dumps(r, indent=1))
        print('PROBLEMS:', verdict(r, 'calm' if '_calm' in p else 'int') or 'none')

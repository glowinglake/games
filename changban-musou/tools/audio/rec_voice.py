"""Synthesized voices (no words): hero grunts and shouts, soldiers, officers, crowds.
A glottal source (harmonic series with a tilt, jitter, shimmer, aspiration noise, optional growl) goes through formant resonances
that glide between vowels.  Male and female differ in pitch and in formant scale."""
import numpy as np
from sfxlib import *
from sfxparts import *

# F1, F2, F3 of an adult male, in Hz
VOW = {'a': (730, 1090, 2440), 'o': (570, 840, 2410), 'u': (300, 870, 2240), 'e': (530, 1840, 2480), 'i': (270, 2290, 3010),
       'uh': (520, 1190, 2390), 'ae': (660, 1720, 2410), 'er': (490, 1350, 1690)}


def _track(n, pts, scale=1.0):
    """pts: [(t, value)] -> per sample track."""
    return pw(n, pts, 'lin') * scale


def voice(r, dur, f0_pts, vow_pts, g='m', breath=0.12, rough=0.2, drive=1.5, amp_pts=None, vib=0.0, vib_rate=5.5, tilt=1.1, bw=1.0, jit=0.006,
          noise_onset=0.0, fscale=1.0):
    """f0_pts: [(t, Hz)] (male values; female is scaled here). vow_pts: [(t, vowel)]. amp_pts: [(t, level)]."""
    n = n_(dur)
    t = tt(n)
    fem = (g == 'f')
    fs = 1.18 if fem else 1.0
    f0 = pw(n, f0_pts, 'exp') * (1.78 if fem else 1.0) * fscale
    f0 = f0 * (1 + jit * smooth_noise(r, n, 55.0) + vib * np.sin(TAU * vib_rate * t + r.uniform(0, 6)) * np.minimum(1, t / 0.15))
    ph = phase(f0)
    # formant tracks
    ts = [p[0] for p in vow_pts]
    F = []
    for i in range(3):
        F.append(np.interp(t, ts, [VOW[p[1]][i] * fs for p in vow_pts]))
    B = [90.0 * bw * fs, 120.0 * bw * fs, 180.0 * bw * fs]
    W = [1.0, 0.75, 0.45]
    amp = pw(n, amp_pts or [(0, 0), (0.012, 1), (dur * 0.8, 0.7), (dur, 0)], 'lin')
    kmax = int(min(70, 7500.0 / max(f0.min(), 60.0)))
    y = np.zeros(n)
    for k in range(1, kmax + 1):
        fk = f0 * k
        g_ = 0.05 + sum(W[i] / (1.0 + ((fk - F[i]) / (0.5 * B[i])) ** 2) for i in range(3))
        a = g_ * k ** (-tilt) * (fk < 9000)
        y += a * np.sin(k * ph + 0.3 * k)
    # shimmer, growl (sub-harmonic amplitude modulation), aspiration
    y = y * (1 + 0.05 * smooth_noise(r, n, 40.0))
    if rough > 0:
        gr = 0.5 + 0.5 * np.sin(TAU * (f0 * 0.5) * t / 1.0 * 0 + phase(f0 * 0.5))
        y = y * (1 - rough * 0.6 + rough * 0.6 * gr) + rough * 0.15 * y * smooth_noise(r, n, 90.0)
    y = y / (np.max(np.abs(y)) + 1e-9)
    asp = vfilter(white(r, n), F[0] * 1.0, 1.2, 'bp') + 0.9 * vfilter(white(r, n), F[1] * 1.0, 1.4, 'bp') + 0.5 * vfilter(white(r, n), F[2], 1.6, 'bp')
    asp = asp / (np.max(np.abs(asp)) + 1e-9)
    y = y * (1.0 - 0.3 * breath) + breath * asp
    if noise_onset > 0:
        add_at(y, vfilter(white(r, n_(0.06)), 1400 * fs, 1.0, 'bp') * edec(n_(0.06), 0.02), 0, noise_onset)
    if drive > 1.0:
        drive = 1.0 + (drive - 1.0) * 0.7           # shouts are rough, not square waves
    if drive > 0:
        y = sat(y / (peak(y) + 1e-9), drive)       # distort the source at constant level, then shape it with the envelope
    return lp(y, 7000.0, 2) * amp


def _base(r, g, lo=100.0, hi=122.0):
    return r.uniform(lo, hi)


def rec_vox(P, v, r):
    g, k = P['g'], P['kind']
    b = _base(r, g)
    fem = g == 'f'
    d = 0.0
    if k == 'grunt_light':
        y = voice(r, 0.2, [(0, b * 1.1), (0.05, b * 1.25), (0.2, b * 0.85)], [(0, 'uh'), (0.2, 'o')], g, 0.35, 0.3, 1.6, [(0, 0), (0.015, 1), (0.1, 0.8), (0.2, 0)], noise_onset=0.5)
    elif k == 'grunt_heavy':
        y = voice(r, 0.3, [(0, b * 1.0), (0.07, b * 1.35), (0.3, b * 0.8)], [(0, 'o'), (0.09, 'a'), (0.3, 'o')], g, 0.22, 0.4, 1.9, [(0, 0), (0.015, 1), (0.15, 0.85), (0.3, 0)], noise_onset=0.6)
    elif k == 'kiai':
        y = voice(r, 0.42, [(0, b * 1.3), (0.06, b * 1.95), (0.22, b * 1.7), (0.42, b * 1.25)], [(0, 'ae'), (0.08, 'a'), (0.42, 'o')], g, 0.18, 0.35, 2.2, [(0, 0), (0.01, 1), (0.25, 0.9), (0.42, 0)], bw=1.4, noise_onset=0.8, tilt=1.0)
    elif k == 'musou_cry':
        y = voice(r, 1.7, [(0, b * 1.0), (0.3, b * 1.55), (1.2, b * 1.4), (1.7, b * 0.95)], [(0, 'o'), (0.25, 'a'), (1.3, 'a'), (1.7, 'o')], g, 0.15, 0.55, 3.0, [(0, 0), (0.05, 1), (1.3, 0.95), (1.7, 0)], vib=0.03, bw=1.5, noise_onset=0.5, tilt=0.95)
    elif k == 'hurt_light':
        y = voice(r, 0.34, [(0, b * 1.5), (0.1, b * 1.4), (0.34, b * 1.05)], [(0, 'uh'), (0.12, 'a'), (0.34, 'uh')], g, 0.25, 0.3, 1.5, [(0, 0), (0.015, 1), (0.15, 0.8), (0.34, 0)])
    elif k == 'hurt_heavy':
        y = voice(r, 0.5, [(0, b * 1.7), (0.1, b * 1.9), (0.5, b * 1.2)], [(0, 'a'), (0.2, 'ae'), (0.5, 'o')], g, 0.2, 0.45, 2.0, [(0, 0), (0.012, 1), (0.28, 0.9), (0.5, 0)], vib=0.02, bw=1.3)
    elif k == 'death':
        y = voice(r, 1.4, [(0, b * 1.6), (0.25, b * 1.5), (1.4, b * 0.6)], [(0, 'a'), (0.5, 'o'), (1.4, 'u')], g, 0.3, 0.55, 2.0, [(0, 0), (0.02, 1), (0.5, 0.85), (1.4, 0)], vib=0.025, vib_rate=6.5, noise_onset=0.3)
        y = y + 0.4 * pad(pk(bp(white(r, n_(1.0)), 400, 2500, 1) * env_ad(n_(1.0), 0.3, 0.5)), len(y)) * 0.3
    elif k == 'taunt':
        y = np.zeros(n_(1.1))
        for i in range(3):
            s = voice(r, 0.2, [(0, b * (1.5 - 0.12 * i)), (0.2, b * (1.15 - 0.1 * i))], [(0, 'a'), (0.2, 'o')], g, 0.3, 0.3, 1.8, [(0, 0), (0.01, 1), (0.1, 0.7), (0.2, 0)], noise_onset=0.5)
            add_at(y, s, n_(0.0 + 0.24 * i), 1.0 - 0.15 * i)
    elif k == 'win':
        y = voice(r, 1.5, [(0, b * 1.1), (0.3, b * 1.5), (0.9, b * 1.95), (1.5, b * 1.6)], [(0, 'u'), (0.3, 'o'), (0.9, 'a'), (1.5, 'o')], g, 0.12, 0.2, 1.6, [(0, 0), (0.06, 1), (1.1, 0.95), (1.5, 0)], vib=0.02, bw=1.3)
    elif k == 'jump':
        y = voice(r, 0.22, [(0, b * 1.3), (0.06, b * 1.55), (0.22, b * 1.3)], [(0, 'uh'), (0.08, 'a'), (0.22, 'o')], g, 0.3, 0.2, 1.4, [(0, 0), (0.02, 1), (0.1, 0.7), (0.22, 0)], noise_onset=0.4)
    elif k == 'dodge':
        n = n_(0.26)
        asp = vfilter(white(r, n), fsweep(1500, 2600, n), 1.1, 'bp') * env_ad(n, 0.04, 0.08)
        y = 0.8 * pk(asp) + 0.3 * pad(voice(r, 0.18, [(0, b * 1.4), (0.18, b * 1.2)], [(0, 'uh'), (0.18, 'a')], g, 0.5, 0.2, 1.2, [(0, 0), (0.05, 1), (0.18, 0)]), n)
    elif k == 'charge':
        y = voice(r, 1.3, [(0, b * 1.0), (0.5, b * 1.3), (1.3, b * 1.75)], [(0, 'o'), (0.6, 'a'), (1.3, 'ae')], g, 0.18, 0.5, 2.6, [(0, 0), (0.1, 0.4), (1.1, 1), (1.3, 0)], vib=0.02, bw=1.4, noise_onset=0.3, tilt=0.95)
    else:
        raise KeyError(k)
    return punch(reverb(y, 0.35, 0.12, seed=v + 1, tail=0.2), par=0.12, drive=1.0)


def _group(r, dur, n, f_lo, f_hi, spread, vow, shape, g='m', drive=2.0, rough=0.5, level=1.0, bw=1.4):
    """n men shouting at about the same time."""
    out = np.zeros(n_(dur + 0.5))
    for i in range(n):
        rr = R(r.integers(1 << 30))
        b = rr.uniform(f_lo, f_hi)
        d = dur * rr.uniform(0.6, 0.95) - spread
        d = max(0.25, d)
        s = voice(rr, d, [(0, b * shape[0]), (d * 0.25, b * shape[1]), (d, b * shape[2])], [(0, rr.choice(vow)), (d * 0.5, rr.choice(vow)), (d, rr.choice(vow))], g, 0.2, rough, drive,
                  [(0, 0), (0.03, 1), (d * 0.7, 0.8), (d, 0)], vib=0.012, vib_rate=rr.uniform(4.5, 6.5), bw=bw, noise_onset=0.3)
        add_at(out, s, n_(rr.uniform(0, spread)), level * rr.uniform(0.5, 1.0) / np.sqrt(n))
    return out


def rec_soldier(P, v, r):
    k = P['kind']
    if k == 'shout':
        b = r.uniform(95, 135)
        y = voice(r, 0.45, [(0, b * 1.3), (0.08, b * 1.65), (0.45, b * 1.2)], [(0, 'ae'), (0.1, 'a'), (0.45, 'o')], 'm', 0.2, 0.55, 2.4, [(0, 0), (0.015, 1), (0.25, 0.8), (0.45, 0)], bw=1.5, noise_onset=0.7, tilt=0.95)
    elif k == 'charge':
        y = _group(r, 1.6, 8, 90, 140, 0.35, ['a', 'o', 'ae'], (1.0, 1.4, 1.15), 'm', 2.4, 0.6, 1.0)
        y = y + 0.4 * pad(pk(cheer_bed(r, 1.6)) * bell_env(n_(1.6), 1.6, 0.4, 1.0) * 0.5, len(y))
    elif k == 'pain':
        b = r.uniform(100, 140)
        y = voice(r, 0.38, [(0, b * 1.6), (0.12, b * 1.45), (0.38, b * 1.0)], [(0, 'a'), (0.15, 'ae'), (0.38, 'uh')], 'm', 0.25, 0.5, 2.0, [(0, 0), (0.012, 1), (0.2, 0.8), (0.38, 0)], bw=1.4)
    elif k == 'death':
        b = r.uniform(100, 135)
        y = voice(r, 1.0, [(0, b * 1.7), (0.15, b * 1.55), (1.0, b * 0.7)], [(0, 'a'), (0.4, 'o'), (1.0, 'u')], 'm', 0.35, 0.55, 2.0, [(0, 0), (0.015, 1), (0.35, 0.8), (1.0, 0)], vib=0.025, vib_rate=6.0, bw=1.4)
    elif k == 'grunt':
        b = r.uniform(95, 130)
        y = voice(r, 0.22, [(0, b * 1.1), (0.06, b * 1.25), (0.22, b * 0.9)], [(0, 'uh'), (0.22, 'o')], 'm', 0.4, 0.5, 2.0, [(0, 0), (0.012, 1), (0.1, 0.7), (0.22, 0)], bw=1.4, noise_onset=0.5)
    elif k == 'alert':
        b = r.uniform(105, 140)
        y = voice(r, 0.7, [(0, b * 1.4), (0.12, b * 1.9), (0.7, b * 1.6)], [(0, 'o'), (0.15, 'ae'), (0.7, 'e')], 'm', 0.15, 0.45, 2.4, [(0, 0), (0.012, 1), (0.45, 0.9), (0.7, 0)], bw=1.5, noise_onset=0.6, tilt=0.95)
    elif k == 'flee':
        b = r.uniform(130, 180)
        y = voice(r, 0.9, [(0, b * 1.4), (0.2, b * 2.0), (0.9, b * 1.7)], [(0, 'a'), (0.3, 'i'), (0.9, 'e')], 'm', 0.25, 0.5, 2.0, [(0, 0), (0.02, 1), (0.6, 0.85), (0.9, 0)], vib=0.04, vib_rate=7.5, bw=1.4)
    elif k == 'taunt':
        b = r.uniform(78, 96)
        y = voice(r, 1.1, [(0, b * 1.3), (0.2, b * 1.6), (0.55, b * 1.3), (1.1, b * 1.0)], [(0, 'o'), (0.3, 'a'), (0.7, 'o'), (1.1, 'o')], 'm', 0.15, 0.6, 2.4, [(0, 0), (0.04, 1), (0.8, 0.9), (1.1, 0)], vib=0.015, bw=1.4, noise_onset=0.4)
    elif k == 'roar':
        b = r.uniform(70, 88)
        y = voice(r, 1.5, [(0, b * 1.0), (0.2, b * 1.5), (0.9, b * 1.4), (1.5, b * 0.9)], [(0, 'o'), (0.3, 'a'), (1.0, 'a'), (1.5, 'o')], 'm', 0.12, 0.7, 3.2, [(0, 0), (0.04, 1), (1.0, 0.95), (1.5, 0)], vib=0.02, bw=1.6, noise_onset=0.5, tilt=0.9)
    elif k == 'laugh':
        b = r.uniform(80, 96)
        y = np.zeros(n_(1.8))
        for i in range(5):
            s = voice(r, 0.2, [(0, b * (1.7 - 0.08 * i)), (0.2, b * (1.2 - 0.06 * i))], [(0, 'a'), (0.2, 'o')], 'm', 0.35, 0.4, 1.8, [(0, 0), (0.01, 1), (0.1, 0.6), (0.2, 0)], noise_onset=0.6)
            add_at(y, s, n_(0.0 + 0.27 * i), 1.0 - 0.1 * i)
    elif k == 'opain':
        b = r.uniform(78, 95)
        y = voice(r, 0.5, [(0, b * 1.6), (0.15, b * 1.4), (0.5, b * 0.95)], [(0, 'a'), (0.2, 'o'), (0.5, 'uh')], 'm', 0.2, 0.6, 2.4, [(0, 0), (0.015, 1), (0.25, 0.85), (0.5, 0)], bw=1.5)
    else:
        raise KeyError(k)
    return punch(reverb(y, 0.5 if k in ('charge', 'roar', 'taunt') else 0.3, 0.14, seed=v + 5), par=0.12, drive=1.0)


def rec_crowd(P, v, r):
    size = P['size']
    if size == 0:
        y = _group(r, 1.4, 10, 95, 190, 0.3, ['a', 'o', 'ae'], (1.0, 1.4, 1.1), 'm', 2.2, 0.6, 1.0)
        y = y + 0.3 * pad(pk(cheer_bed(r, 1.3) * bell_env(n_(1.3), 1.3, 0.4, 1.0)), len(y)) * 0.5
        return punch(reverb(y, 0.9, 0.2, seed=v), par=0.3, drive=1.1)
    if size == 1:
        y = _group(r, 2.0, 30, 90, 200, 0.5, ['a', 'o', 'ae'], (1.0, 1.45, 1.1), 'm', 2.4, 0.6, 1.2)
        y2 = _group(r, 2.0, 12, 160, 240, 0.4, ['a', 'ae'], (1.0, 1.4, 1.2), 'f', 2.0, 0.5, 0.35)
        y = mix(y, y2, 0.6 * pad(pk(cheer_bed(r, 2.0) * bell_env(n_(2.0), 2.0, 0.35, 1.0)), len(y)))
        return punch(reverb2(y, 1.4, 0.25, seed=v), par=0.3, drive=1.1)
    if size == 2:
        y = _group(r, 3.0, 34, 100, 220, 1.0, ['o', 'a', 'u'], (1.0, 1.5, 1.35), 'm', 1.8, 0.35, 1.0, 1.2)
        y2 = _group(r, 3.0, 14, 170, 260, 0.9, ['a', 'o'], (1.0, 1.5, 1.3), 'f', 1.6, 0.3, 0.45, 1.2)
        cl = np.zeros(n_(3.2))
        for t0 in r.uniform(0.4, 2.8, 70):
            add_at(cl, burst(r, 0.025, 800, 6000, 0.005), n_(t0), r.uniform(0.2, 0.8))
        y = mix(y, y2, 0.5 * pad(pk(cheer_bed(r, 3.0) * pw(n_(3.0), [(0, 0), (0.5, 1), (2.5, 0.8), (3.0, 0)])), len(y)), 0.25 * pk(cl))
        return punch(reverb2(y, 1.6, 0.3, seed=v), par=0.3, drive=1.1)
    if size == 3:
        n = n_(1.8)
        inh = vfilter(white(r, n), fsweep(600, 2400, n, 0.6), 1.3, 'bp') * pw(n, [(0, 0), (0.12, 1), (0.5, 0.5), (1.0, 0.1), (1.8, 0)])
        y = pk(inh) * 0.8 + 0.5 * pad(_group(r, 1.2, 16, 110, 220, 0.2, ['o', 'u'], (1.0, 1.2, 1.0), 'm', 1.3, 0.3, 0.7) * pw(n_(1.7), [(0, 0), (0.15, 1), (1.7, 0)])[:n_(1.7)], n)
        return reverb2(y, 1.4, 0.3, seed=v)
    if size == 4:
        y = _group(r, 2.6, 24, 140, 280, 0.8, ['a', 'i', 'e'], (1.0, 1.5, 1.2), 'm', 2.0, 0.55, 1.0)
        y2 = _group(r, 2.6, 16, 230, 420, 0.8, ['a', 'i', 'e'], (1.0, 1.4, 1.1), 'f', 1.8, 0.5, 0.8)
        y = mix(y, y2, 0.4 * pad(pk(cheer_bed(r, 2.5)), len(y)))
        return punch(reverb2(y, 1.2, 0.25, seed=v), par=0.3, drive=1.15)
    if size == 6:        # a column on the march: boots on the beat (about 2.4 steps a second), armor, a low murmur
        dur = P.get('dur', 6.0)
        n = n_(dur)
        B = np.zeros((n + n_(1.0), 2))
        for c in range(2):
            mm = circ_filter_noise(r, n, lambda x: vfilter(x, 450 + 150 * smooth_noise(r, len(x), 2.0), 1.8, 'bp') * (0.6 + 0.4 * smooth_noise(r, len(x), 3.0)))
            B[:n, c] += 0.1 * mm / (rms(mm) + 1e-9) * 0.25
        steps = int(dur * 2.4)
        for i in range(steps):
            for m_ in range(7):               # many boots, never exactly together
                tt0 = (i + 0.5 * (i % 2)) / 2.4 * 0 + i / 2.4 + r.uniform(-0.04, 0.04)
                step = mix(pk(thump(n_(0.18), 130 * r.uniform(0.9, 1.15), 70, 0.02, 0.035, 1.6)), 0.6 * pk(bp(white(r, n_(0.1)), 300, 2500, 2) * edec(n_(0.1), 0.025)))
                a = (r.uniform(-1, 1) + 1) * np.pi / 4
                add_at(B, np.stack([step * np.cos(a), step * np.sin(a)], axis=1), n_(tt0), 0.11 * r.uniform(0.5, 1.0))
            add_at(B, np.stack([rattle(r, 0.25, 50, 0.1, 1.0)] * 2, axis=1), n_(i / 2.4), 0.09)
        y = B[:n].copy()
        over = B[n:]
        y[:len(over)] += over[:len(y)]
        return y
    if size == 5:
        dur = P.get('dur', 12.0)
        n = n_(dur)
        B = np.zeros((n + n_(3.0), 2))
        for c in range(2):
            m1 = circ_filter_noise(r, n, lambda x: vfilter(x, 520 + 180 * smooth_noise(r, len(x), 2.0), 2.0, 'bp') * (0.6 + 0.4 * smooth_noise(r, len(x), 3.0)))
            m2 = circ_filter_noise(r, n, lambda x: vfilter(x, 1500 + 400 * smooth_noise(r, len(x), 3.0), 1.8, 'bp') * (0.3 + 0.7 * smooth_noise(r, len(x), 5.0) ** 2))
            m3 = circ_filter_noise(r, n, lambda x: lp(x, 160, 2))
            B[:n, c] += 0.1 * (0.9 * m1 / (rms(m1) + 1e-9) + 0.45 * m2 / (rms(m2) + 1e-9) + 0.5 * m3 / (rms(m3) + 1e-9)) * 0.1
        for t0 in np.sort(r.uniform(0, dur - 2.0, 7)):
            s = _group(r, 1.8, 8, 90, 200, 0.5, ['a', 'o', 'ae'], (1.0, 1.4, 1.1), 'm', 2.0, 0.6, 1.0)
            s = lp(s, 3200, 2)
            a = (r.uniform(-0.7, 0.7) + 1) * np.pi / 4
            add_at(B, np.stack([s * np.cos(a), s * np.sin(a)], axis=1), n_(t0), 0.16 * r.uniform(0.6, 1.0))
        for t0 in np.sort(r.uniform(0, dur, 30)):
            a = (r.uniform(-1, 1) + 1) * np.pi / 4
            sn = metal_modes(r, r.uniform(900, 2600), 'bar', 0.15) if r.random() < 0.6 else pk(burst(r, 0.05, 300, 2500, 0.01))
            sn = lp(sn, 3500, 2)
            add_at(B, np.stack([sn * np.cos(a), sn * np.sin(a)], axis=1), n_(t0), 0.05 * r.uniform(0.3, 1.0))
        y = B[:n].copy()
        over = B[n:]
        y[:len(over)] += over[:len(y)]
        return y
    raise KeyError(size)


RECIPES = {'vox': rec_vox, 'soldier': rec_soldier, 'crowd': rec_crowd}

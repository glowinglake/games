"""Recipes for elements, explosions, footsteps, movement, horses and the map ambience loops."""
import numpy as np
from sfxlib import *
from sfxparts import *
from rec_signal import tone, seq, _shimmer, D5, E5, F5s, A5, B5, D6


# ------------------------------------------------------------------ shared textures
def fire_roar(r, dur, f=1400.0, flutter=9.0, low=0.5):
    n = n_(dur)
    x = lp(white(r, n), f, 2) * (0.55 + 0.45 * smooth_noise(r, n, flutter))
    return pk(x) + low * pk(lp(brown(r, n), 220, 1))


def thunder(r, dur, crack=True, level=1.0):
    """Rolling thunder: dark noise with several swells, an initial crack for a close strike."""
    n = n_(dur)
    rum = bp(brown(r, n), 28, 340, 2)
    env = np.zeros(n)
    t = tt(n)
    for i in range(r.integers(4, 8)):
        t0 = (0.0 if i == 0 else r.uniform(0.1, dur * 0.7))
        a = r.uniform(0.15, 0.5)
        env += r.uniform(0.3, 1.0) * (1.0 if i == 0 else 0.7) * np.where(t >= t0, (1 - np.exp(-(t - t0) / 0.06)) * np.exp(-(t - t0) / a), 0)
    y = pk(rum * env)
    if crack:
        add_at(y, mix(burst(r, 0.05, 700, 12000, 0.008), 0.6 * burst(r, 0.6, 200, 3000, 0.12)), 0, 1.3)
    return level * y


def zap(r, dur=0.3, buzz_f=120.0):
    n = n_(dur)
    t = tt(n)
    cr = burst(r, dur * 0.5, 1200, 14000, 0.006)
    chirp = vfilter(white(r, n), fsweep(r.uniform(7000, 11000), r.uniform(1200, 2200), n, 3.0), 5.0, 'bp') * edec(n, 0.06)
    saw = sum(np.sin(TAU * buzz_f * k * t + k) / k for k in range(1, 22))
    buzz = lp(saw, 4500, 2) * np.where(np.mod(t * 60 * r.uniform(0.8, 1.3), 1.0) < 0.55, 1.0, 0.25) * edec(n, dur * 0.35)
    return mix(1.0 * pk(pad(cr, n)), 0.9 * pk(chirp), 0.55 * pk(buzz))


def splash(r, big=0.0, dur=None):
    dur = dur or (0.5 + 0.9 * big)
    n = n_(dur + 0.2)
    wash = bp(white(r, n), 500, 6000 - 2000 * big, 2) * env_ad(n, 0.004, 0.05 + 0.2 * big)
    top = hp(white(r, n), 5000, 2) * env_ad(n, 0.002, 0.025 + 0.04 * big)
    body = thump(n, 220 - 80 * big, 70 - 20 * big, 0.04, 0.05 + 0.12 * big, 1.5) * (0.3 + 0.7 * big)
    y = 1.0 * pk(wash) + 0.6 * pk(top) + 0.8 * pk(body)
    for i in range(int(4 + 8 * big)):
        f = r.uniform(300, 1400)
        m = n_(r.uniform(0.03, 0.07))
        add_at(y, sinef(np.linspace(f, f * r.uniform(1.6, 2.4), m)) * edec(m, 0.018), n_(r.uniform(0.02, 0.15 + 0.5 * big)), r.uniform(0.1, 0.5))
    return y


def bubbles(r, dur, count, lo=200.0, hi=1100.0, level=1.0):
    n = n_(dur)
    y = np.zeros(n)
    for _ in range(count):
        f = r.uniform(lo, hi)
        m = n_(r.uniform(0.04, 0.09))
        add_at(y, sinef(np.linspace(f, f * r.uniform(1.7, 2.6), m)) * edec(m, 0.02), n_(r.uniform(0, dur - 0.1)), level * r.uniform(0.2, 1.0))
    return y


def gust(r, dur, f0=350.0, f1=1600.0, q=1.6, peak_at=0.5):
    n = n_(dur)
    x = vfilter(white(r, n), fsweep(f0, f1, n, 1.0) * (1 + 0.15 * smooth_noise(r, n, 5)), q, 'bp') * bell_env(n, dur, peak_at, 1.3)
    return pk(x) + 0.35 * pk(lp(white(r, n), 300, 2) * bell_env(n, dur * 1.1, peak_at, 1.4))


def sparkle(r, dur, count, lo=3000.0, hi=10000.0, level=1.0, decay=0.15):
    n = n_(dur)
    y = np.zeros(n)
    for _ in range(count):
        add_at(y, tone(r.uniform(lo, hi), r.uniform(0.04, 0.2) * (decay / 0.15), 'glass', r), n_(r.uniform(0, dur * 0.8)), level * r.uniform(0.2, 1.0))
    return y


def reverse(x):
    return x[::-1].copy()


# ------------------------------------------------------------------ elements
def rec_elem(P, v, r):
    el, part = P['el'], P['part']
    k = r.uniform(0.94, 1.06)
    if part == 'cast':
        T = 1.1
        n = n_(T + 0.9)
        rel = n_(T * 0.78)
        y = np.zeros(n)
        if el == 'fire':
            add_at(y, fire_roar(r, T, 900 * k, 14, 0.4) * pw(n_(T), [(0, 0.05), (T * 0.78, 1), (T, 0.3)]), 0, 0.8)
            add_at(y, crackle(r, T, 40, 600, 5000, 1.0, n_(T)) * pw(n_(T), [(0, 0), (T * 0.8, 1), (T, 0.4)]), 0, 0.5)
            add_at(y, whoosh(r, 0.6, 700, 2600, 0.9, 0.35, 1.5, low=0.4), rel, 0.9)
            add_at(y, pk(thump(n_(0.4), 120, 55, 0.05, 0.12, 2.0)), rel, 0.9)
        elif el == 'ice':
            add_at(y, sparkle(r, T, 26, 2500, 9000, 1.0, 0.18) * pw(n_(T), [(0, 0.2), (T * 0.8, 1), (T, 0.4)]), 0, 0.7)
            add_at(y, pk(bp(white(r, n_(T)), 3500, 9000, 2) * bell_env(n_(T), T, 0.75, 1.2)), 0, 0.35)
            add_at(y, mix(pk(burst(r, 0.03, 2500, 14000, 0.004)), 0.5 * glass_shards(r, 0.5, 8, 3000, 9000, 1.0)), rel, 0.9)
            add_at(y, whoosh(r, 0.5, 6000, 1800, 1.2, 0.3, 1.6), rel, 0.5)
        elif el == 'lightning':
            f = fsweep(55, 190, n_(T), 0.6)
            saw = sum(np.sin(phase(f * kk) + kk) / kk for kk in range(1, 16))
            add_at(y, pk(lp(saw, 4000, 2)) * pw(n_(T), [(0, 0.05), (T * 0.8, 1), (T, 0.3)]), 0, 0.6)
            add_at(y, crackle(r, T, 90, 1500, 12000, 1.0, n_(T), 0.002) * pw(n_(T), [(0, 0), (T * 0.8, 1), (T, 0.4)]), 0, 0.8)
            add_at(y, zap(r, 0.35), rel, 1.2)
        elif el == 'wind':
            add_at(y, gust(r, T, 250, 1900, 2.2, 0.8), 0, 1.0)
            add_at(y, pk(vfilter(white(r, n_(T)), fsweep(900, 3000, n_(T), 0.7), 9.0, 'bp') * bell_env(n_(T), T, 0.8, 1.5)), 0, 0.3)
            add_at(y, pk(thump(n_(0.4), 100, 50, 0.06, 0.12, 1.6)), rel, 0.7)
            add_at(y, gust(r, 0.5, 1400, 500, 1.2, 0.3), rel, 0.8)
        elif el == 'water':
            add_at(y, pk(lp(white(r, n_(T)), 1500, 2) * bell_env(n_(T), T, 0.8, 1.4)), 0, 0.7)
            add_at(y, bubbles(r, T, 18, 250, 1000, 1.0) * pw(n_(T), [(0, 0.2), (T, 1)]), 0, 0.6)
            add_at(y, splash(r, 0.5), rel, 1.0)
        elif el == 'poison':
            add_at(y, pk(hp(white(r, n_(T)), 3500, 2) * pw(n_(T), [(0, 0), (T * 0.8, 1), (T, 0.3)]) * (0.6 + 0.4 * smooth_noise(r, n_(T), 12))), 0, 0.5)
            add_at(y, bubbles(r, T, 24, 180, 700, 1.0) * pw(n_(T), [(0, 0.2), (T, 1)]), 0, 0.8)
            add_at(y, mix(pk(thump(n_(0.3), 130, 70, 0.04, 0.08)), 0.7 * bubbles(r, 0.3, 4, 200, 500)), rel, 0.9)
        elif el == 'light':
            add_at(y, _shimmer(r, n_(T), [293.66 * j for j in (1, 2, 3, 4, 5, 6)], 1.0, 1.5) * pw(n_(T), [(0, 0), (T * 0.78, 1), (T, 0.3)]), 0, 0.8)
            add_at(y, seq([D5, A5, D6], 'chime', 0.5, 0.2, r, 1.0, 1.2), 0, 0.5)
            add_at(y, mix(pk(hp(white(r, n_(0.5)), 5000, 2) * env_ad(n_(0.5), 0.01, 0.12)), 0.8 * tone(mtof(D6 + 12), 0.5, 'chime', r)), rel, 0.8)
        else:   # dark
            f = fsweep(110, 48, n_(T), 0.8)
            dr = sum(np.sin(phase(f * 2 ** (d / 12.0)) + d) for d in (0, 0.2, -0.3)) / 3
            add_at(y, pk(lp(dr, 400, 2)) * pw(n_(T), [(0, 0.05), (T * 0.8, 1), (T, 0.4)]), 0, 0.8)
            add_at(y, reverse(pk(burst(r, T * 0.7, 80, 3000, 0.3))) * pw(n_(T * 0.7), [(0, 0), (T * 0.7, 1)]), n_(0.1), 0.5)
            add_at(y, pk(vfilter(white(r, n_(T)), fsweep(500, 260, n_(T), 0.6), 7.0, 'bp') * bell_env(n_(T), T, 0.7, 1.2)), 0, 0.25)
            add_at(y, mix(pk(boom(n_(0.8), 100, 36, 0.1, 0.3)), 0.6 * pk(burst(r, 0.2, 200, 2500, 0.05))), rel, 1.0)
        return punch(reverb(y, 0.8, 0.2, seed=v + 3), par=0.3, drive=1.15)
    if part == 'proj':
        T = 0.7
        n = n_(T)
        if el == 'fire':
            y = 0.9 * fire_roar(r, T, 1100 * k, 16, 0.2) * bell_env(n, T, 0.45, 0.8) + 0.6 * crackle(r, T, 120, 600, 6000, 1.0, n) * bell_env(n, T, 0.5, 0.8) + 0.4 * whoosh(r, T, 1500, 600, 0.9, 0.45, 1.3, n=n)
        elif el == 'ice':
            y = 0.8 * pk(vfilter(white(r, n), fsweep(4800, 3300, n, 1.0), 10.0, 'bp') * bell_env(n, T, 0.45, 1.2)) + 0.6 * sparkle(r, T, 16, 3500, 11000, 1.0, 0.08) * bell_env(n, T, 0.5, 0.7) + 0.35 * whoosh(r, T, 3000, 1400, 1.0, 0.45, 1.5, n=n)
        elif el == 'lightning':
            y = 0.8 * crackle(r, T, 220, 1500, 12000, 1.0, n, 0.0015) * bell_env(n, T, 0.5, 0.8) + 0.4 * pk(lp(sum(np.sin(TAU * 110 * kk * tt(n) + kk) / kk for kk in range(1, 14)), 3500, 2)) * bell_env(n, T, 0.5, 0.8) + 0.4 * pk(hp(white(r, n), 6000, 2)) * bell_env(n, T, 0.5, 0.8)
        elif el == 'wind':
            y = gust(r, T, 700, 1800, 1.6, 0.45) + 0.4 * pk(vfilter(white(r, n), fsweep(2200, 1500, n), 8.0, 'bp') * bell_env(n, T, 0.45, 1.2))
        elif el == 'water':
            y = 0.9 * pk(bp(white(r, n), 700, 5000, 2) * bell_env(n, T, 0.45, 1.0)) + 0.5 * bubbles(r, T, 10, 400, 1500, 1.0) + 0.3 * whoosh(r, T, 2500, 900, 1.0, 0.45, 1.5, n=n)
        elif el == 'poison':
            y = 0.8 * pk(hp(white(r, n), 3500, 2) * bell_env(n, T, 0.45, 1.0) * (0.6 + 0.4 * smooth_noise(r, n, 16))) + 0.7 * bubbles(r, T, 12, 180, 700, 1.0) * bell_env(n, T, 0.5, 0.7)
        elif el == 'light':
            y = 0.8 * sparkle(r, T, 22, 3500, 11000, 1.0, 0.12) * bell_env(n, T, 0.5, 0.7) + 0.5 * pk(sinef(fsweep(900, 3400, n, 1.0)) * bell_env(n, T, 0.55, 1.2)) + 0.3 * whoosh(r, T, 6000, 2500, 1.2, 0.5, 1.5, n=n)
        else:
            y = 0.9 * pk(lp(white(r, n), 700, 2) * bell_env(n, T, 0.45, 1.0)) + 0.6 * pk(sinef(fsweep(120, 70, n, 0.5)) * bell_env(n, T, 0.5, 1.0)) + 0.4 * pk(vfilter(white(r, n), fsweep(700, 350, n), 6.0, 'bp') * bell_env(n, T, 0.5, 1.2))
        return reverb(pk(y), 0.3, 0.1, seed=v + 5, tail=0.15)
    # burst
    n = n_(2.2)
    y = np.zeros(n)
    if el == 'fire':
        add_at(y, rec_explosion({'size': 1}, v, r), 0, 0.9)
        add_at(y, whoosh(r, 0.7, 2600, 500, 0.9, 0.3, 1.4, low=0.5), 0, 0.8)
        add_at(y, crackle(r, 1.4, 120, 500, 6000, 1.0, n_(1.4)), n_(0.1), 0.7)
    elif el == 'ice':
        add_at(y, pk(burst(r, 0.04, 2500, 14000, 0.004)), 0, 1.0)
        add_at(y, glass_shards(r, 1.5, 34, 2500, 12000, 1.0, 0.1, 0.0, 0.3), 0, 1.0)
        add_at(y, pk(thump(n_(0.4), 200, 80, 0.03, 0.09)), 0, 0.8)
        add_at(y, tone(mtof(A5 + 12), 0.5, 'glass', r), n_(0.05), 0.5)
    elif el == 'lightning':
        add_at(y, zap(r, 0.4), 0, 1.2)
        add_at(y, mix(pk(burst(r, 0.06, 800, 13000, 0.01)), 0.7 * pk(burst(r, 0.4, 150, 3000, 0.1))), n_(0.02), 1.0)
        add_at(y, crackle(r, 1.2, 140, 1500, 12000, 1.0, n_(1.2), 0.002) * edec(n_(1.2), 0.4), n_(0.05), 0.8)
        add_at(y, thunder(r, 1.6, False, 1.0), n_(0.03), 0.5)
        add_at(y, pk(thump(n_(0.4), 150, 55, 0.04, 0.1, 2.0)), 0, 0.9)
    elif el == 'wind':
        add_at(y, gust(r, 0.9, 2500, 500, 1.0, 0.2), 0, 1.0)
        add_at(y, pk(thump(n_(0.4), 130, 55, 0.05, 0.12, 1.8)), 0, 0.9)
        add_at(y, debris(r, 0.8, 140, 0.25, 500, 6000, 0.7), n_(0.05), 0.6)
    elif el == 'water':
        add_at(y, splash(r, 0.9), 0, 1.0)
        add_at(y, bubbles(r, 1.0, 14, 250, 1200, 1.0), n_(0.1), 0.5)
    elif el == 'poison':
        add_at(y, mix(pk(thump(n_(0.3), 150, 70, 0.04, 0.08)), 0.8 * pk(burst(r, 0.08, 400, 5000, 0.015))), 0, 0.9)
        add_at(y, pk(hp(white(r, n_(1.5)), 3000, 2) * env_ad(n_(1.5), 0.03, 0.5)), 0, 0.5)
        add_at(y, bubbles(r, 1.2, 18, 180, 700, 1.0), n_(0.05), 0.6)
    elif el == 'light':
        add_at(y, mix(pk(hp(white(r, n_(0.8)), 4500, 2) * env_ad(n_(0.8), 0.004, 0.18)), pk(thump(n_(0.4), 160, 70, 0.04, 0.1))), 0, 0.9)
        add_at(y, seq([D5, A5, D6, F5s + 12], 'bell', 0.5, 0.05, r, 1.0, 1.5), 0, 0.7)
        add_at(y, sparkle(r, 1.6, 20, 3500, 12000, 1.0, 0.15), n_(0.05), 0.5)
    else:   # dark
        add_at(y, mix(pk(boom(n_(1.6), 90, 30, 0.12, 0.45)), 0.9 * pk(thump(n_(0.5), 150, 50, 0.05, 0.12, 2.0)), 0.6 * pk(burst(r, 0.3, 150, 3000, 0.06))), 0, 1.0)
        add_at(y, reverse(pk(burst(r, 0.5, 80, 2500, 0.2))), 0, 0.4)
        add_at(y, pk(vfilter(white(r, n_(1.4)), fsweep(600, 200, n_(1.4), 0.6), 6.0, 'bp') * env_ad(n_(1.4), 0.05, 0.45)), n_(0.05), 0.35)
    return punch(reverb(y, 1.0, 0.22, seed=v + 7), par=0.4, drive=1.2)


# ------------------------------------------------------------------ explosion, fire, ice, lightning, wind, water, poison
def rec_explosion(P, v, r):
    S = P['size']
    L = [0.8, 1.2, 2.0, 3.2][S]
    n = n_(L + 1.5 + 0.8 * S)
    k = r.uniform(0.94, 1.06)
    sub = boom(n, (110 - 12 * S) * k, 28, 0.08 + 0.07 * S, 0.3 + 0.3 * S, 1.4)
    body = thump(n, 190 * k, 52 - 4 * S, 0.04, 0.1 + 0.06 * S, 2.2)
    blast = vfilter(white(r, n), fdecay(5200, 180, n, 0.12 + 0.05 * S), 0.9, 'lp') * env_ad(n, 0.003, 0.15 + 0.12 * S)
    crack = burst(r, 0.03 + 0.01 * S, 800, 11000, 0.004 + 0.002 * S)
    rumble = bp(brown(r, n), 30, 300, 2) * env_ad(n, 0.04, 0.3 + 0.35 * S)
    y = 1.0 * pk(sub) * (0.55 + 0.15 * S) + 1.0 * pk(body) + 0.9 * pk(blast) + 0.8 * pad(pk(crack), n) + 0.5 * pk(rumble)
    y = y + 0.5 * pk(pad(debris(r, 1.0 + 0.7 * S, 180 + 60 * S, 0.35 + 0.1 * S, 400, 7000, 1.0, 0.35), n))
    if S >= 2:    # echoes from the surroundings
        for dt, g in ((0.32, 0.35), (0.65, 0.25)):
            add_at(y, lp(mix(pk(boom(n_(1.5), 80, 30, 0.1, 0.4)) * 0.8, pk(blast[:n_(1.2)]) * 0.4), 700, 2), n_(dt * (0.8 + 0.3 * S / 3)), g)
    y = eq(y, lo_shelf=(100, 3.0))
    y = reverb(y, 0.9 + 0.5 * S, 0.2, seed=v + 3)
    return punch(y, par=0.5, drive=1.3)


def rec_fire(P, v, r):
    part = P['part']
    if part == 'ignite':
        n = n_(1.3)
        y = np.zeros(n)
        add_at(y, mix(pk(thump(n_(0.5), 120, 50, 0.05, 0.12, 2.0)), pk(bp(white(r, n_(0.5)), 200, 2500, 2) * env_ad(n_(0.5), 0.04, 0.12))), 0, 1.0)
        add_at(y, crackle(r, 1.0, 70, 500, 6000, 1.0, n_(1.0)) * pw(n_(1.0), [(0, 0.3), (0.2, 1), (1.0, 0)]), n_(0.05), 0.6)
        add_at(y, fire_roar(r, 1.0, 1000, 12, 0.2) * pw(n_(1.0), [(0, 0), (0.15, 1), (1.0, 0)]), 0, 0.6)
        return punch(reverb(y, 0.5, 0.14, seed=v), par=0.3, drive=1.2)
    if part == 'sweep':
        n = n_(2.0)
        y = np.zeros(n)
        add_at(y, whoosh(r, 1.5, 3000, 350, 0.8, 0.35, 1.3, low=0.9), 0, 1.0)
        add_at(y, fire_roar(r, 1.8, 1200, 14, 0.2) * bell_env(n_(1.8), 1.8, 0.35, 1.0), 0, 0.8)
        add_at(y, crackle(r, 1.6, 150, 500, 6000, 1.0, n_(1.6)), n_(0.1), 0.5)
        return punch(reverb(y, 0.8, 0.18, seed=v), par=0.3, drive=1.2)
    if part == 'loop':
        dur = P.get('dur', 6.0)
        n = n_(dur)
        f = n_(0.4)
        base = circ_filter_noise(r, n, lambda x: lp(x, 1100, 2) * (0.6 + 0.4 * smooth_noise(r, len(x), 8)))
        low = circ_filter_noise(r, n, lambda x: lp(x, 160, 2))
        cr = np.zeros(n + n_(0.3))
        for t0 in np.sort(r.uniform(0, dur, int(55 * dur))):
            ff = r.uniform(600, 5000)
            add_at(cr, burst(r, 0.02, ff * 0.6, ff * 1.5, 0.003), n_(t0), r.uniform(0.1, 1.0) ** 1.5)
        c2 = cr[:n].copy()
        c2[:len(cr) - n] += cr[n:]
        return 0.8 * pk(base) + 0.5 * pk(low) + 0.6 * pk(c2)
    raise KeyError(part)


def rec_ice(P, v, r):
    part = P['part']
    if part == 'shatter':
        n = n_(1.8)
        y = np.zeros(n)
        add_at(y, pk(burst(r, 0.03, 2500, 14000, 0.004)), 0, 1.0)
        add_at(y, glass_shards(r, 1.4, 36, 2200, 12000, 1.0, 0.12, 0.0, 0.25), 0, 1.0)
        add_at(y, pk(thump(n_(0.4), 210, 85, 0.03, 0.08, 1.8)), 0, 0.7)
        add_at(y, pk(bp(white(r, n_(0.4)), 800, 5000, 2) * env_ad(n_(0.4), 0.002, 0.06)), 0, 0.5)
        return punch(reverb(y, 0.7, 0.2, seed=v), par=0.4, drive=1.2)
    if part == 'freeze':
        n = n_(1.5)
        y = np.zeros(n)
        add_at(y, crackle(r, 1.2, 140, 2000, 9000, 1.0, n_(1.2), 0.0015) * pw(n_(1.2), [(0, 0.3), (0.4, 1), (1.2, 0)]), 0, 0.8)
        add_at(y, seq([A5 + 12, D6 + 12, F5s + 24], 'glass', 0.4, 0.09, r, 1.0, 1.0), n_(0.05), 0.6)
        add_at(y, pk(thump(n_(0.3), 150, 70, 0.03, 0.07)), 0, 0.5)
        add_at(y, pk(bp(white(r, n_(0.6)), 4000, 10000, 2) * env_ad(n_(0.6), 0.01, 0.2)), 0, 0.4)
        return reverb(y, 0.6, 0.15, seed=v)
    if part == 'spike':
        n = n_(1.6)
        y = np.zeros(n)
        add_at(y, pk(creak(r, 0.5, 40, 90, 200, 600, 0.5, 4.0, level_env=pw(n_(0.5), [(0, 0), (0.4, 1), (0.5, 0)]))), 0, 0.4)
        for i, t0 in enumerate((0.0, 0.05, 0.1, 0.16)):
            add_at(y, mix(pk(burst(r, 0.04, 1800, 12000, 0.005)), 0.6 * tone(r.uniform(3000, 7000), 0.08, 'glass', r)), n_(0.12 + t0), 0.9 - 0.15 * i)
        add_at(y, pk(thump(n_(0.5), 120, 50, 0.05, 0.14, 2.0)), n_(0.1), 0.9)
        add_at(y, glass_shards(r, 1.0, 14, 3000, 11000, 1.0, 0.1, 0.0, 0.2), n_(0.15), 0.5)
        return punch(reverb(y, 0.7, 0.18, seed=v), par=0.35, drive=1.2)
    raise KeyError(part)


def rec_lightning(P, v, r):
    part = P['part']
    if part == 'strike':
        n = n_(3.4)
        y = np.zeros(n)
        add_at(y, zap(r, 0.4), 0, 1.0)
        add_at(y, mix(pk(burst(r, 0.08, 600, 14000, 0.012)), 0.8 * pk(burst(r, 0.5, 120, 3500, 0.1))), n_(0.01), 1.4)
        add_at(y, pk(thump(n_(0.6), 140, 45, 0.05, 0.18, 2.2)), 0, 1.0)
        add_at(y, thunder(r, 3.0, False, 1.0), n_(0.1), 0.9)
        add_at(y, crackle(r, 1.2, 150, 2000, 12000, 1.0, n_(1.2), 0.002) * edec(n_(1.2), 0.4), n_(0.05), 0.6)
        return punch(reverb(y, 1.5, 0.25, seed=v), par=0.45, drive=1.3)
    if part == 'zap':
        y = zap(r, 0.35 + 0.05 * v)
        return punch(reverb(y, 0.3, 0.1, seed=v), par=0.4, drive=1.3)
    if part == 'crackle':
        n = n_(1.3)
        y = crackle(r, 1.2, 130, 1500, 12000, 1.0, n, 0.002) * pw(n, [(0, 0.5), (0.3, 1), (1.3, 0)])
        y = y + 0.3 * pk(lp(sum(np.sin(TAU * (90 + 10 * v) * kk * tt(n) + kk) / kk for kk in range(1, 14)), 3000, 2)) * pw(n, [(0, 0.2), (0.3, 1), (1.3, 0)]) * 0.5
        return y
    if part == 'crack':
        n = n_(3.0)
        y = thunder(r, 2.8, True, 1.0)
        y = y + 0.8 * pad(pk(thump(n_(0.5), 160, 50, 0.04, 0.12, 2.0)), len(y))
        return punch(reverb(y, 1.0, 0.2, seed=v), par=0.4, drive=1.3)
    if part == 'roll':
        y = thunder(r, 4.5, False, 1.0)
        y = lp(y, 500, 2)
        return punch(reverb(y, 1.2, 0.2, seed=v), par=0.3, drive=1.1)
    raise KeyError(part)


def rec_wind(P, v, r):
    part = P['part']
    if part == 'gust':
        y = gust(r, r.uniform(1.0, 1.5), 250, 1500, 1.4, 0.5)
        return reverb(y, 0.4, 0.1, seed=v)
    if part == 'slash':
        n = n_(0.4)
        cut = vfilter(white(r, n), fsweep(r.uniform(6500, 9500), 2200, n, 2.5), 2.0, 'bp') * env_ad(n, 0.01, 0.07)
        whs = vfilter(white(r, n), fsweep(3200, 2600, n), 12.0, 'bp') * env_ad(n, 0.02, 0.1)
        y = 1.0 * pk(cut) + 0.5 * pk(whs) + 0.5 * pad(pk(thump(n_(0.15), 200, 100, 0.02, 0.03)), n)
        return reverb(y, 0.3, 0.1, seed=v)
    if part == 'tornado':
        dur = P.get('dur', 6.0)
        n = n_(dur)
        ph = lambda L: np.arange(L) / SR
        roar = circ_filter_noise(r, n, lambda x: vfilter(x, 450 + 200 * np.sin(TAU * (3 / dur) * ph(len(x))), 1.6, 'bp'))
        whirl = circ_filter_noise(r, n, lambda x: vfilter(x, 1400 + 600 * np.sin(TAU * (5 / dur) * ph(len(x)) + 1), 5.0, 'bp'))
        high = circ_filter_noise(r, n, lambda x: vfilter(x, 2600 + 500 * np.sin(TAU * (4 / dur) * ph(len(x)) + 2), 12.0, 'bp'))
        low = circ_filter_noise(r, n, lambda x: lp(x, 120, 2))
        return 0.9 * pk(roar) + 0.5 * pk(whirl) + 0.2 * pk(high) + 0.5 * pk(low)
    raise KeyError(part)


def rec_water(P, v, r):
    part = P['part']
    if part == 'small':
        return reverb(splash(r, 0.0), 0.3, 0.1, seed=v)
    if part == 'big':
        return punch(reverb(splash(r, 1.0), 0.6, 0.15, seed=v), par=0.3, drive=1.15)
    if part == 'wave':
        n = n_(3.0)
        sw = bp(white(r, n), 150, 5000, 2) * pw(n, [(0, 0.05), (0.7, 1), (1.2, 0.9), (3.0, 0)])
        foam = hp(white(r, n), 4000, 2) * pw(n, [(0, 0), (0.8, 0.8), (3.0, 0)]) * (0.6 + 0.4 * smooth_noise(r, n, 25))
        y = 1.0 * pk(sw) + 0.5 * pk(foam) + 0.9 * pk(thump(n, 120, 48, 0.08, 0.25, 2.0)) * pw(n, [(0, 0), (0.7, 0), (0.72, 1), (3.0, 0)]) * 0.0
        y = y + 0.7 * pad(pk(thump(n_(1.2), 110, 45, 0.08, 0.3, 2.0)), n) * 0.8
        y = y + 0.4 * pad(bubbles(r, 2.0, 24, 200, 1200, 1.0), n)
        return punch(reverb(y, 1.0, 0.2, seed=v), par=0.4, drive=1.2)
    raise KeyError(part)


def rec_poison(P, v, r):
    if P['part'] == 'hiss':
        n = n_(1.3)
        h = hp(white(r, n), 3200, 2) * (0.55 + 0.45 * smooth_noise(r, n, 18)) * bell_env(n, 1.2, 0.35, 1.2)
        y = pk(h) + 0.4 * pad(bubbles(r, 1.0, 8, 200, 600), n) + 0.3 * pk(lp(white(r, n), 600, 2) * bell_env(n, 1.2, 0.4, 1.0))
        return reverb(y, 0.4, 0.1, seed=v)
    n = n_(1.3)
    y = bubbles(r, 1.2, 9 + v * 2, 150, 750, 1.0)
    y = y + 0.3 * pad(pk(lp(white(r, n), 400, 2) * (0.6 + 0.4 * smooth_noise(r, n, 14))) * 0.4, len(y))
    return reverb(y, 0.4, 0.1, seed=v)


# ------------------------------------------------------------------ footsteps and movement
def _grit(r, dur, rate, lo, hi, tau=0.002, shape=None):
    n = n_(dur)
    y = np.zeros(n)
    for t0 in r.uniform(0, dur, int(rate * dur)):
        f = r.uniform(lo, hi)
        add_at(y, burst(r, tau * 6, f * 0.7, min(f * 1.5, 20000), tau * r.uniform(0.5, 1.5)), n_(t0), r.uniform(0.2, 1.0) * (shape(t0) if shape else 1.0))
    return y


def rec_step(P, v, r):
    s, land = P['surf'], P.get('land', False)
    S = 1.5 if land else 1.0
    n = n_(0.5 if not land else 0.7)
    k = r.uniform(0.9, 1.1)
    heel = thump(n, 150 * k, 85 * k, 0.02, 0.03 * S, 1.8)
    y = np.zeros(n)
    wt = {'dirt': 1.0, 'grass': 0.7, 'stone': 0.8, 'wood': 0.8, 'water': 0.4, 'snow': 0.6, 'mud': 0.9, 'gravel': 0.8}[s]
    y += 0.5 * wt * pk(heel) * S
    if s == 'dirt':
        y += 0.7 * pad(pk(bp(white(r, n_(0.15)), 250, 2800, 2) * edec(n_(0.15), 0.04)), n) + 0.5 * pad(_grit(r, 0.2, 90, 1200, 6000, 0.0015, lambda t: np.exp(-t / 0.06)), n)
    elif s == 'grass':
        sw = hp(white(r, n_(0.25)), 1500, 2) * bell_env(n_(0.25), 0.22, 0.3, 1.5)
        y += 0.9 * pad(pk(sw), n) + 0.3 * pad(pk(bp(white(r, n_(0.1)), 200, 1200, 2) * edec(n_(0.1), 0.03)), n)
    elif s == 'stone':
        y += 0.9 * pad(pk(burst(r, 0.01, 2000, 8000, 0.0012)), n) + 0.5 * pad(pk(modal(n_(0.12), np.array([900.0, 1650.0, 2900.0]) * k, np.array([.03, .02, .012]), np.array([1, .5, .3]), r)), n)
        y += 0.35 * pad(pk(bp(white(r, n_(0.12)), 300, 2500, 2) * edec(n_(0.12), 0.025)), n)
    elif s == 'wood':
        y += 0.9 * pad(pk(modal(n_(0.3), np.array([180.0, 340.0, 620.0, 1100.0]) * k, np.array([.09, .06, .04, .025]), np.array([1, .7, .5, .3]), r)), n) + 0.6 * pad(pk(burst(r, 0.01, 1200, 6000, 0.0015)), n)
    elif s == 'water':
        y += 0.9 * pad(pk(bp(white(r, n_(0.35)), 500, 5000, 2) * env_ad(n_(0.35), 0.004, 0.07)), n) + 0.6 * pad(bubbles(r, 0.3, 4, 300, 1300), n) + 0.5 * pad(pk(hp(white(r, n_(0.2)), 4500, 2) * edec(n_(0.2), 0.03)), n)
    elif s == 'snow':
        y += 0.9 * pad(_grit(r, 0.22, 700, 1500, 5500, 0.001, lambda t: np.sin(np.clip(t / 0.05, 0, 1) * np.pi / 2) * np.exp(-t / 0.08)), n)
    elif s == 'mud':
        sq = vfilter(white(r, n_(0.3)), fsweep(260, 700, n_(0.3), 0.8), 4.0, 'bp') * bell_env(n_(0.3), 0.28, 0.45, 1.5)
        pop = sinef(fsweep(300, 900, n_(0.05), 1.0)) * edec(n_(0.05), 0.02)
        y += 0.9 * pad(pk(sq), n)
        add_at(y, pop, n_(0.24), 0.5)
    elif s == 'gravel':
        y += 0.9 * pad(_grit(r, 0.3, 300, 800, 6500, 0.0012, lambda t: np.exp(-t / 0.09)), n) + 0.4 * pad(pk(bp(white(r, n_(0.1)), 250, 1500, 2) * edec(n_(0.1), 0.03)), n)
    if land:
        y += 0.6 * pad(delay(pk(thump(n_(0.2), 110 * k, 56, 0.03, 0.06)), 0.06), n)           # the second foot
        y += 0.3 * pad(rattle(r, 0.3, 40, 0.1, 1.0), n)
    # a leather boot is never mono-tonal: a faint scuff before the strike
    add_at(y, pk(bp(white(r, n_(0.05)), 700, 3500, 1)) * 0.15, 0, 1.0)
    return reverb(y, 0.25, 0.08, seed=v + 1, tail=0.1)


def rec_move(P, v, r):
    k = P['kind']
    if k == 'dodge':
        n = n_(0.5)
        y = 1.0 * whoosh(r, 0.3, 4500, 1400, 1.1, 0.4, 1.6, low=0.2, n=n) + 0.6 * pad(cloth(r, 0.3, 700, 3800, 0.4), n) + 0.5 * pad(pk(bp(white(r, n_(0.1)), 300, 2500, 2) * edec(n_(0.1), 0.03)), n)
        return reverb(y, 0.25, 0.08, seed=v)
    if k == 'roll':
        n = n_(0.9)
        y = np.zeros(n)
        add_at(y, cloth(r, 0.6, 600, 3500, 0.4, 0.3), 0, 0.8)
        add_at(y, rattle(r, 0.7, 50, 0.25, 1.0), n_(0.05), 0.5)
        for t0 in (0.0, 0.18, 0.4):
            add_at(y, pk(thump(n_(0.2), 120, 60, 0.03, 0.05)), n_(t0), 0.75 - t0)
        add_at(y, pk(bp(white(r, n_(0.7)), 300, 3000, 2) * bell_env(n_(0.7), 0.7, 0.4, 1.0)), 0, 0.5)
        return reverb(y, 0.3, 0.1, seed=v)
    if k == 'dash':
        n = n_(0.55)
        y = 1.0 * whoosh(r, 0.35, 6000, 1500, 1.2, 0.3, 1.8, low=0.1, n=n) + 0.7 * pad(pk(bp(white(r, n_(0.3)), 1500, 5000, 2) * env_ad(n_(0.3), 0.004, 0.07)), n)
        add_at(y, mix(pk(thump(n_(0.15), 170, 80, 0.02, 0.04)), 0.7 * pk(bp(white(r, n_(0.1)), 400, 2500, 2) * edec(n_(0.1), 0.02))), 0, 0.8)
        return reverb(y, 0.25, 0.08, seed=v)
    if k == 'perfect':
        n = n_(1.6)
        rev = reverse(pk(bp(white(r, n_(0.5)), 800, 8000, 1) * env_ad(n_(0.5), 0.2, 0.15)))
        ring = tone(mtof(D6 + 12), 0.6, 'bell', r)
        y = np.zeros(n)
        add_at(y, rev, 0, 0.6)
        add_at(y, ring, n_(0.45), 0.9)
        add_at(y, pk(sinef(fsweep(500, 1800, n_(0.4), 1.0)) * bell_env(n_(0.4), 0.4, 0.8, 1.2)), 0, 0.3)
        add_at(y, pk(thump(n_(0.4), 120, 55, 0.05, 0.12, 2.0)), n_(0.45), 0.7)
        return punch(reverb2(y, 1.0, 0.25, seed=v), par=0.3, drive=1.1)
    if k == 'jump':
        n = n_(0.4)
        y = 0.9 * pk(thump(n, 150, 75, 0.03, 0.05, 1.8)) + 0.6 * pad(cloth(r, 0.25, 700, 3500, 0.3), n) + 0.5 * pad(pk(bp(white(r, n_(0.1)), 300, 2000, 2) * edec(n_(0.1), 0.03)), n)
        return reverb(y, 0.25, 0.08, seed=v)
    if k == 'airjump':
        n = n_(0.6)
        y = whoosh(r, 0.4, 900, 4200, 1.1, 0.6, 1.5, n=n) + 0.5 * pad(cloth(r, 0.3, 800, 4000, 0.5), n) + 0.4 * pad(sparkle(r, 0.4, 5, 4000, 9000, 1.0, 0.06), n)
        return reverb(y, 0.3, 0.1, seed=v)
    if k == 'slide':
        n = n_(0.7)
        sc = bp(white(r, n), 500, 3200, 2) * (0.6 + 0.4 * np.abs(smooth_noise(r, n, 30))) * bell_env(n, 0.65, 0.35, 1.2)
        y = pk(sc) + 0.6 * pk(lp(brown(r, n), 200, 2) * bell_env(n, 0.65, 0.3, 1.2)) + 0.4 * pad(rattle(r, 0.5, 25, 0.3), n)
        return reverb(y, 0.25, 0.08, seed=v)
    if k == 'cloth_l':
        return cloth(r, r.uniform(0.18, 0.3), 700, 4500, 0.45)
    if k == 'cloth_h':
        c = cloth(r, r.uniform(0.35, 0.55), 400, 3500, 0.4, 0.2)
        return c + 0.4 * pad(pk(thump(n_(0.2), 150, 80, 0.03, 0.05)), len(c)) * 0.0
    if k == 'flap':
        n = n_(0.5)
        fl = vfilter(white(r, n), 1200 + 400 * smooth_noise(r, n, 6), 0.9, 'bp') * np.abs(np.sin(TAU * r.uniform(8, 12) * tt(n))) ** 4 * bell_env(n, 0.5, 0.3, 1.0)
        return pk(fl)
    raise KeyError(k)


def rec_horse(P, v, r):
    part = P['part']
    if part == 'gallop':
        dur = P.get('dur', 1.6)
        n = n_(dur)
        y = np.zeros(n + n_(0.6))
        # three-beat gallop, two strides per 1.6 s
        pat = [0.0, 0.11, 0.2, 0.31]
        stride = dur / 2
        for s in range(2):
            for i, t0 in enumerate(pat):
                rr = R(r.integers(1 << 30))
                hoof = mix(pk(thump(n_(0.12), 190, 95, 0.015, 0.03, 1.8)), 0.8 * pk(burst(rr, 0.02, 1500, 7000, 0.003)), 0.5 * ping(rr.uniform(900, 1400), 0.012), 0.5 * pk(bp(white(rr, n_(0.12)), 200, 1500, 2) * edec(n_(0.12), 0.03)))
                add_at(y, hoof, n_(s * stride + t0 * stride / 0.4), (0.7 + 0.3 * (i == 0)) * rr.uniform(0.85, 1.0))
        add_at(y, rattle(r, dur, 12, 0.5, 0.4, 1200, 4500), 0, 0.2)
        out = y[:n].copy()
        over = y[n:]
        out[:len(over)] += over
        return reverb(out, 0.3, 0.1, seed=v, tail=0.0)[:n]
    if part == 'snort':
        n = n_(0.6)
        x = vfilter(white(r, n), 600 + 500 * np.sin(np.linspace(0, np.pi, n)), 2.0, 'bp') * (0.5 + 0.5 * np.abs(np.sin(TAU * r.uniform(24, 34) * tt(n)))) * bell_env(n, 0.5, 0.3, 1.3)
        y = pk(x) + 0.5 * pk(lp(white(r, n), 400, 2) * bell_env(n, 0.5, 0.3, 1.3))
        return reverb(y, 0.4, 0.12, seed=v)
    if part == 'neigh':
        dur = r.uniform(1.0, 1.3)
        n = n_(dur)
        t = tt(n)
        f0 = pw(n, [(0, 420), (0.12 * dur, 980), (0.4 * dur, 760), (0.75 * dur, 560), (dur, 380)]) * (1 + 0.025 * np.sin(TAU * 22 * t) * np.minimum(1, t / 0.2))
        f0 = f0 * (1 + 0.01 * smooth_noise(r, n, 30))
        ph = phase(f0)
        y = np.zeros(n)
        for kk in range(1, 30):
            fk = f0 * kk
            a = kk ** -1.0 * (1 + 2.5 * np.exp(-((fk - 1500) / 700) ** 2) + 1.5 * np.exp(-((fk - 3200) / 900) ** 2)) * (fk < 11000)
            y += a * np.sin(kk * ph)
        y += 0.5 * vfilter(white(r, n), 2400 + 600 * smooth_noise(r, n, 5), 1.5, 'bp') * 0.6
        y = y * pw(n, [(0, 0), (0.04, 1), (dur * 0.7, 0.9), (dur, 0)])
        return punch(reverb(y, 0.6, 0.15, seed=v), par=0.3, drive=1.1)
    raise KeyError(part)


# ------------------------------------------------------------------ ambience loops (20 s, stereo, seamless)
AMB_N = n_(20.0)


class Bed:
    """A stereo loop under construction: noise beds (made periodic by cross-fading) and events that wrap around the loop end."""

    def __init__(self, r, dur=20.0):
        self.r, self.dur, self.n = r, dur, n_(dur)
        self.buf = np.zeros((self.n + n_(6.0), 2))

    def noise(self, fn, lvl=1.0, stereo=True, rms_norm=True):
        for c in range(2 if stereo else 1):
            x = circ_filter_noise(self.r, self.n, fn)
            x = x / (rms(x) + 1e-9) * 0.1 if rms_norm else x
            self.buf[:self.n, c] += lvl * x
            if not stereo:
                self.buf[:self.n, 1] += lvl * x

    def ev(self, snip, t, g=1.0, p=0.0):
        a = (p + 1) * np.pi / 4
        add_at(self.buf, np.stack([snip * np.cos(a), snip * np.sin(a)], axis=1), n_(t), g)

    def out(self):
        y = self.buf[:self.n].copy()
        over = self.buf[self.n:]
        y[:len(over)] += over[:len(y)]
        return y


def caw(r, level=1.0):
    d = r.uniform(0.28, 0.45)
    n = n_(d)
    f0 = pw(n, [(0, 520), (0.2 * d, 600), (d, 330)])
    ph = phase(f0)
    y = np.zeros(n)
    for k in range(1, 22):
        fk = f0 * k
        y += k ** -1.1 * (1 + 3 * np.exp(-((fk - 1100) / 400) ** 2) + 2 * np.exp(-((fk - 2300) / 500) ** 2)) * np.sin(k * ph)
    y = y * (0.55 + 0.45 * np.sign(np.sin(TAU * 62 * tt(n)))) * pw(n, [(0, 0), (0.03, 1), (d * 0.8, 0.6), (d, 0)])
    return level * pk(y)


def bird(r):
    d = r.uniform(0.15, 0.4)
    n = n_(d)
    t = tt(n)
    f = r.uniform(2200, 4200) * (1 + 0.25 * np.sin(TAU * r.uniform(4, 14) * t + r.uniform(0, 6)) + r.uniform(-0.2, 0.3) * t / d)
    return pk(np.sin(phase(f)) * pw(n, [(0, 0), (0.02, 1), (d * 0.7, 0.7), (d, 0)]) * (0.7 + 0.3 * np.sin(TAU * 40 * t)))


def cricket(r, dur, f=4300.0, pulse=33.0, gate=3.2):
    n = n_(dur)
    t = tt(n)
    g = (np.sin(TAU * gate * t + r.uniform(0, 6)) > 0.2) * 1.0
    g = lp(g, 40, 1)
    p = (np.mod(t * pulse * r.uniform(0.9, 1.1), 1.0) < 0.45) * 1.0
    return np.sin(TAU * f * t) * g * lp(p, 400, 1)


def frog(r):
    d = r.uniform(0.25, 0.5)
    n = n_(d)
    t = tt(n)
    f = r.uniform(280, 520)
    y = np.sin(TAU * f * t * (1 + 0.05 * np.sin(TAU * 10 * t))) * (np.mod(t * r.uniform(24, 36), 1.0) < 0.6) * pw(n, [(0, 0), (0.03, 1), (d * 0.8, 0.8), (d, 0)])
    return lp(y, 1800, 2) * 1.0


def eagle(r):
    d = r.uniform(0.9, 1.3)
    n = n_(d)
    t = tt(n)
    f = pw(n, [(0, 3100), (0.1 * d, 3500), (d, 2100)]) * (1 + 0.03 * np.sin(TAU * 28 * t))
    return pk(np.sin(phase(f)) * pw(n, [(0, 0), (0.05, 1), (d * 0.6, 0.8), (d, 0)]) + 0.3 * np.sin(2 * phase(f)) * 0.5)


def owl(r):
    n = n_(1.4)
    y = np.zeros(n)
    for t0, f, d in ((0.0, 370, 0.35), (0.5, 330, 0.7)):
        m = n_(d)
        add_at(y, np.sin(phase(np.full(m, f) * (1 - 0.04 * np.linspace(0, 1, m)))) * pw(m, [(0, 0), (0.08, 1), (d * 0.7, 0.7), (d, 0)]), n_(t0))
    return lp(y, 900, 2)


def amb_far(snip, r, depth=1.0):
    """Muffle and push back a snippet: low-pass and a touch of room."""
    y = lp(snip, 2800 / depth, 2)
    return reverb(y, 1.6, 0.35, seed=int(r.integers(1000)), tail=0.5)


def rec_amb(P, v, r):
    k = P['kind']
    B = Bed(r)
    ph = lambda L: np.arange(L) / SR
    per = 20.0
    wind = lambda lo, hi, q, rate: (lambda x: vfilter(x, lo + (hi - lo) * (0.5 + 0.5 * smooth_noise(r, len(x), rate)), q, 'bp') * (0.5 + 0.5 * (0.5 + 0.5 * smooth_noise(r, len(x), rate * 0.5)) ** 1.5))
    if k == 'plains':
        B.noise(wind(350, 1800, 1.0, 0.35), 1.0)
        B.noise(lambda x: hp(x, 3000, 2) * (0.5 + 0.5 * smooth_noise(r, len(x), 3.0) ** 2), 0.22)
        B.noise(lambda x: lp(x, 140, 2), 0.35)
        for t0 in (3.3, 3.9, 4.4, 12.1, 12.8):
            B.ev(amb_far(caw(r, 1.0), r, 1.2), t0, 0.22, r.uniform(-0.8, 0.8))
        for t0 in (2.0, 6.5, 11.0, 15.5):                       # far drums
            B.ev(amb_far(pk(thump(n_(0.7), 90, 45, 0.04, 0.25, 1.8)), r, 2.5), t0, 0.35, 0.3)
            B.ev(amb_far(pk(thump(n_(0.7), 85, 42, 0.04, 0.2, 1.8)), r, 2.5), t0 + 0.38, 0.25, 0.3)
    elif k == 'fortress':
        B.noise(lambda x: lp(x, 500, 2), 0.5)
        B.noise(wind(400, 900, 7.0, 0.2), 0.20)
        B.noise(lambda x: hp(lp(x, 4000, 1), 1200, 1) * (0.4 + 0.6 * smooth_noise(r, len(x), 12) ** 2), 0.10)
        for t0 in np.sort(r.uniform(0, per, 7)):
            B.ev(banner_snip(r), t0, 0.3, r.uniform(-1, 1))
        for t0 in np.sort(r.uniform(0.5, per - 1, 4)):
            B.ev(amb_far(clink(r, r.uniform(1500, 3200), 0.1, 1.0) + 0.0, r, 1.0), t0, 0.18, r.uniform(-1, 1))
        torch = crackle(r, per, 7, 400, 4500, 1.0, n_(per), 0.003)
        B.buf[:B.n, 0] += 0.04 * torch[:B.n]
        B.buf[:B.n, 1] += 0.04 * torch[:B.n][::-1]
    elif k == 'river_night':
        B.noise(lambda x: bp(x, 250, 1300, 2) * (0.7 + 0.3 * smooth_noise(r, len(x), 12)), 1.0)
        B.noise(lambda x: bp(x, 1500, 6000, 1) * (0.6 + 0.4 * smooth_noise(r, len(x), 20) ** 2), 0.35)
        B.noise(lambda x: lp(x, 120, 2), 0.3)
        for i in range(4):
            B.buf[:B.n, 0] += 0.012 * cricket(r, per, 4100 + 220 * i, 31 + 2 * i, 2.7 + 0.3 * i)[:B.n]
            B.buf[:B.n, 1] += 0.012 * cricket(r, per, 4350 + 180 * i, 33 + 3 * i, 3.1 + 0.2 * i)[:B.n]
        for t0 in (5.5, 15.0):
            B.ev(amb_far(pk(brass(r, 98.0, 1.8, 0.9, 0.3, 0.8, 0.004, 4.8, 0.0, formant=600)), r, 2.0), t0, 0.12, r.uniform(-0.6, 0.6))
        for t0 in (8.0, 8.6, 17.0):
            B.ev(frog(r), t0, 0.07, r.uniform(-1, 1))
    elif k == 'forest_fire':
        B.noise(lambda x: lp(x, 1300, 2) * (0.6 + 0.4 * smooth_noise(r, len(x), 7)), 1.0)
        B.noise(lambda x: lp(x, 160, 2), 0.7)
        cr = crackle(r, per, 70, 500, 6000, 1.0, n_(per), 0.003)
        B.buf[:B.n, 0] += 0.5 * cr[:B.n] * 0.25
        B.buf[:B.n, 1] += 0.5 * crackle(r, per, 70, 500, 6000, 1.0, n_(per), 0.003)[:B.n] * 0.25
        for t0 in (4.2, 11.7, 16.9):
            B.ev(mix(pk(burst(r, 0.4, 150, 2500, 0.09)), 0.6 * pk(boom(n_(1.0), 80, 38, 0.1, 0.3)), debris(r, 1.2, 80, 0.4, 400, 5000, 0.8, 0.0, n_(1.2))), t0, 0.5, r.uniform(-0.8, 0.8))
        B.noise(wind(300, 1200, 1.2, 0.3), 0.25)
    elif k == 'mountain':
        B.noise(wind(700, 2600, 6.0, 0.18), 0.55)
        B.noise(wind(200, 700, 1.5, 0.25), 0.5)
        for t0 in np.sort(r.uniform(0, per - 0.5, 9)):
            B.ev(pk(burst(r, 0.02, 800, 5000, 0.003)) * 0.6, t0, 0.14, r.uniform(-1, 1))
        B.ev(amb_far(eagle(r), r, 1.0), 9.0, 0.22, 0.4)
    elif k == 'snow':
        B.noise(wind(1000, 3500, 1.4, 0.3), 0.9)
        B.noise(lambda x: vfilter(x, 450 + 150 * np.sin(TAU * (3 / per) * ph(len(x))), 9.0, 'bp'), 0.25)
        B.noise(lambda x: hp(x, 6000, 2), 0.08)
        for t0 in (6.0, 14.5):
            B.ev(pk(thump(n_(0.5), 80, 50, 0.05, 0.12)) * 0.8, t0, 0.08, 0.0)
    elif k == 'castle_town':
        B.noise(lambda x: vfilter(x, 480 + 150 * smooth_noise(r, len(x), 2), 2.2, 'bp') * (0.6 + 0.4 * smooth_noise(r, len(x), 3.5)), 0.7)
        B.noise(lambda x: vfilter(x, 1400 + 300 * smooth_noise(r, len(x), 3), 2.0, 'bp') * (0.4 + 0.6 * smooth_noise(r, len(x), 5) ** 2), 0.35)
        B.noise(lambda x: lp(x, 160, 2), 0.3)
        B.ev(amb_far(bell(r, 164.8, 6.0, 0.9, True, 1.0, 0.8), r, 1.5), 7.0, 0.28, -0.3)
        for t0 in (2.3, 2.75, 3.2, 13.0, 13.45, 13.9, 14.35):
            B.ev(amb_far(metal_modes(r, r.uniform(820, 980), 'bar', 0.25), r, 1.2), t0, 0.22, 0.6)
        B.noise(wind(300, 900, 2.0, 0.2), 0.1)
    elif k == 'marsh':
        B.noise(lambda x: lp(x, 300, 2) * (0.7 + 0.3 * smooth_noise(r, len(x), 5)), 0.35)
        for i in range(4):
            B.buf[:B.n, 0] += 0.01 * cricket(r, per, 3900 + 250 * i, 28 + 3 * i, 2.5 + 0.4 * i)[:B.n]
            B.buf[:B.n, 1] += 0.01 * cricket(r, per, 4150 + 200 * i, 30 + 2 * i, 2.9 + 0.3 * i)[:B.n]
        for t0 in np.sort(r.uniform(0, per - 1, 16)):
            B.ev(frog(r) * r.uniform(0.5, 1.0), t0, 0.14, r.uniform(-1, 1))
        b = bubbles(r, per, 22, 120, 700, 1.0)
        B.buf[:B.n, 0] += 0.14 * b[:B.n]
        B.buf[:B.n, 1] += 0.14 * b[:B.n][::-1]
        B.noise(wind(250, 900, 1.2, 0.2), 0.2)
    elif k == 'canyon':
        B.noise(wind(150, 800, 1.2, 0.18), 1.0)
        B.noise(lambda x: lp(x, 120, 2), 0.7)
        B.noise(lambda x: hp(x, 4000, 2) * (0.3 + 0.7 * smooth_noise(r, len(x), 4) ** 2), 0.1)
        B.ev(amb_far(eagle(r), r, 1.2), 5.5, 0.18, -0.5)
        B.ev(amb_far(eagle(r), r, 1.2), 15.5, 0.12, 0.6)
        for t0 in (3.0, 11.0):
            B.ev(reverb(pk(burst(r, 0.03, 600, 4000, 0.005)), 3.0, 0.9, seed=3, tail=2.0), t0, 0.1, r.uniform(-1, 1))
    elif k == 'plateau':
        B.noise(lambda x: bp(x, 1800, 6500, 1) * (0.3 + 0.7 * smooth_noise(r, len(x), 7) ** 2) * (0.6 + 0.4 * np.abs(smooth_noise(r, len(x), 22))), 0.6)
        B.noise(wind(300, 1500, 1.2, 0.3), 0.7)
        for t0 in np.sort(r.uniform(0, per - 0.5, 10)):
            B.ev(bird(r), t0, 0.1, r.uniform(-1, 1))
        for t0 in np.sort(r.uniform(0, per - 0.5, 14)):
            B.ev(pk(burst(r, 0.02, 2000, 8000, 0.003)), t0, 0.05, r.uniform(-1, 1))
    elif k == 'battle_far':
        B.noise(lambda x: lp(x, 700, 2) * (0.5 + 0.5 * smooth_noise(r, len(x), 3)), 0.5)
        B.noise(lambda x: vfilter(x, 600 + 300 * smooth_noise(r, len(x), 4), 1.6, 'bp') * (0.3 + 0.7 * smooth_noise(r, len(x), 6) ** 2), 0.5)
        for t0 in np.sort(r.uniform(0, per - 0.5, 46)):
            kind = r.integers(0, 3)
            sn = (metal_modes(r, r.uniform(900, 2600), 'bar', 0.2) if kind == 0 else
                  (pk(thump(n_(0.3), 150, 70, 0.03, 0.06)) if kind == 1 else pk(burst(r, 0.2, 400, 3000, 0.05))))
            B.ev(amb_far(sn, r, 1.4), t0, 0.14 * r.uniform(0.4, 1.0), r.uniform(-1, 1))
        for t0 in (4.0, 11.0, 17.0):
            B.ev(amb_far(cheer_bed(r, 2.0) * pw(n_(2.0), [(0, 0), (0.4, 1), (2.0, 0)]), r, 1.2), t0, 0.35, r.uniform(-0.7, 0.7))
        B.ev(amb_far(pk(brass(r, 110, 1.5, 1.0, 0.1, 0.5, 0.004, 5, 0.04, formant=800)), r, 2.0), 9.0, 0.12, 0.0)
    elif k == 'rain':
        B.noise(lambda x: bp(x, 2500, 9000, 1), 1.0)
        B.noise(lambda x: bp(x, 400, 2200, 1) * (0.7 + 0.3 * smooth_noise(r, len(x), 8)), 0.5)
        B.noise(lambda x: lp(x, 200, 2), 0.25)
        dr = np.zeros(B.n + n_(0.5))
        for t0 in np.sort(r.uniform(0, per, 1300)):
            ff = r.uniform(2500, 8000)
            add_at(dr, burst(r, 0.008, ff * 0.7, min(ff * 1.4, 20000), 0.0012), n_(t0), r.uniform(0.1, 1.0))
        d2 = dr[:B.n].copy()
        d2[:len(dr) - B.n] += dr[B.n:]
        B.buf[:B.n, 0] += 0.5 * d2
        B.buf[:B.n, 1] += 0.5 * np.roll(d2, n_(0.17))
        B.noise(lambda x: hp(x, 700, 2) * (0.2 + 0.8 * (smooth_noise(r, len(x), 18) > 0.4)), 0.06)
    elif k == 'night':
        B.noise(lambda x: lp(x, 350, 2) * (0.7 + 0.3 * smooth_noise(r, len(x), 4)), 0.3)
        for i in range(5):
            B.buf[:B.n, 0] += 0.012 * cricket(r, per, 4000 + 260 * i, 29 + 3 * i, 2.4 + 0.35 * i)[:B.n]
            B.buf[:B.n, 1] += 0.012 * cricket(r, per, 4220 + 210 * i, 31 + 2 * i, 2.8 + 0.3 * i)[:B.n]
        B.ev(amb_far(owl(r), r, 1.0), 12.0, 0.15, -0.5)
        B.noise(wind(250, 900, 1.3, 0.2), 0.18)
    elif k == 'fire_roar':
        B.noise(lambda x: lp(x, 1200, 2) * (0.6 + 0.4 * smooth_noise(r, len(x), 8)), 1.0)
        B.noise(lambda x: lp(x, 150, 2), 0.9)
        B.noise(lambda x: bp(x, 400, 2500, 1) * (0.3 + 0.7 * smooth_noise(r, len(x), 10) ** 2), 0.4)
        for c in range(2):
            cr = crackle(r, per, 60, 500, 6000, 1.0, n_(per), 0.003)
            B.buf[:B.n, c] += 0.3 * cr[:B.n] * 0.3
    elif k == 'crowd_far':
        B.noise(lambda x: vfilter(x, 520 + 160 * smooth_noise(r, len(x), 2), 2.0, 'bp') * (0.6 + 0.4 * smooth_noise(r, len(x), 3)), 0.8)
        B.noise(lambda x: vfilter(x, 1500 + 400 * smooth_noise(r, len(x), 3), 1.8, 'bp') * (0.3 + 0.7 * smooth_noise(r, len(x), 4) ** 2), 0.4)
        B.noise(lambda x: lp(x, 150, 2), 0.4)
        for t0 in (3.0, 9.5, 16.0):
            B.ev(amb_far(cheer_bed(r, 2.5) * pw(n_(2.5), [(0, 0), (0.6, 1), (2.5, 0)]), r, 1.2), t0, 0.35, r.uniform(-0.6, 0.6))
        for t0 in (6.0, 14.0):
            B.ev(amb_far(pk(brass(r, 116.5, 1.4, 1.0, 0.1, 0.5, 0.004, 5, 0.05, formant=800)), r, 2.0), t0, 0.16, r.uniform(-0.7, 0.7))
    else:
        raise KeyError(k)
    return B.out()


def banner_snip(r):
    d = r.uniform(0.5, 1.0)
    n = n_(d)
    fl = vfilter(white(r, n), 1100 + 300 * smooth_noise(r, n, 6), 0.9, 'bp') * np.abs(np.sin(TAU * r.uniform(5, 8) * tt(n))) ** 4 * bell_env(n, d, 0.4, 1.0)
    return pk(fl)


RECIPES = {'elem': rec_elem, 'explosion': rec_explosion, 'fire': rec_fire, 'ice': rec_ice, 'lightning': rec_lightning, 'wind': rec_wind,
           'water': rec_water, 'poison': rec_poison, 'step': rec_step, 'move': rec_move, 'horse': rec_horse, 'amb': rec_amb}

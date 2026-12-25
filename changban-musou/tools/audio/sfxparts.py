"""Reusable sound building blocks (thumps, whooshes, metal, creaks, crackle, brass, gong, drums) used by the rec_*.py recipes."""
import numpy as np
from sfxlib import *


def pk(x, w=1.0):
    m = peak(x)
    return x * (w / m) if m > 1e-12 else x


# ------------------------------------------------------------------ body and air
def thump(n, f0, f1, tau_sweep, tau, drive=1.6, attack=0.0015):
    """Pitched body of an impact: sine falling from f0 to f1, saturated for harmonics."""
    return sat(sinef(fdecay(f0, f1, n, tau_sweep)) * env_ad(n, attack, tau), drive)


def boom(n, f0, f1, tau_sweep, tau, drive=1.3):
    return sat(sinef(fdecay(f0, f1, n, tau_sweep)) * env_ad(n, 0.006, tau, 0.7), drive)


def bell_env(n, dur, peak_at=0.45, power=2.0):
    """Smooth hump over dur seconds with its maximum at peak_at (fraction)."""
    u = np.clip(tt(n) / dur, 0, 1) ** (np.log(0.5) / np.log(peak_at))
    return np.sin(u * np.pi) ** power


def whoosh(r, dur, f0, f1, q=1.5, peak_at=0.45, power=2.0, low=0.0, lowcut=0.0, n=None, curve=2.0):
    """Air passing a moving object: noise through a resonant band that glides f0 -> f1, with a hump envelope."""
    nn = n_(dur)
    x = vfilter(white(r, nn), fsweep(f0, f1, nn, curve), q, 'bp')
    if lowcut:
        x = hp(x, lowcut, 1)
    x = x * bell_env(nn, dur, peak_at, power)
    if low > 0:
        x = x / (peak(x) + 1e-9) + low * pk(lp(white(r, nn), 380.0, 2) * bell_env(nn, dur * 1.05, peak_at + 0.05, 1.5))
    x = pk(x)
    return pad(x, n) if n else x


def metal_modes(r, f0, kind='plate', scale=1.0, n=None, amp=1.0, spread=0.03):
    """Inharmonic metal ring. kind: plate (armor), bar (blade), bronze (bell/clang), gong, disc (cymbal)."""
    tab = {
        'plate': ([1, 1.59, 2.14, 2.65, 3.52, 4.81, 6.23, 8.1], [.12, .09, .07, .05, .04, .03, .022, .016], [1, .8, .7, .55, .45, .35, .25, .2]),
        'bar': ([1, 2.76, 5.4, 8.93, 13.3], [.5, .26, .14, .08, .05], [1, .7, .5, .35, .25]),
        'bronze': ([1, 2.0, 2.76, 4.07, 5.4, 6.8, 8.9], [.9, .6, .45, .3, .2, .14, .1], [1, .6, .8, .5, .4, .3, .2]),
        'gong': ([1, 1.5, 2.04, 2.52, 3.18, 3.8, 4.6, 5.3, 6.4, 7.9], [3, 2.4, 2.0, 1.6, 1.3, 1.0, .8, .6, .5, .4], [1, .7, .8, .6, .55, .5, .4, .3, .3, .25]),
        'disc': ([1, 1.34, 1.83, 2.31, 3.02, 3.77, 4.9, 6.1, 7.4], [.9, .7, .6, .5, .4, .32, .26, .2, .15], [1, .8, .8, .7, .6, .5, .4, .35, .3]),
    }
    ratios, taus, amps = tab[kind]
    nn = n or n_(max(taus) * scale * 4.5)
    ratios = np.array(ratios) * (1 + r.uniform(-spread, spread, len(ratios)))
    return amp * modal(nn, f0 * ratios, np.array(taus) * scale, np.array(amps) * r.uniform(0.7, 1.0, len(ratios)), r)


def clink(r, f=None, tau=None, amp=1.0):
    """Tiny metal tick (a buckle, a plate edge)."""
    f = f or r.uniform(2400, 6200)
    tau = tau or r.uniform(0.008, 0.03)
    return amp * mix(ping(f, tau, 1.0, r.uniform(0, 6.28)), 0.4 * ping(f * 1.52, tau * 0.6), 0.5 * burst(r, 0.004, 3000, 9000, 0.0008))


def rattle(r, dur, rate0=40.0, tau_rate=0.15, level=1.0, lo=1800.0, hi=6500.0):
    """Armor plates and loose metal settling: many clinks whose rate and level decay."""
    n = n_(dur)
    out = np.zeros(n)
    for t0 in poisson_times(r, dur, lambda t: rate0 * np.exp(-t / tau_rate), rate0):
        add_at(out, clink(r, r.uniform(lo, hi), r.uniform(0.006, 0.02), 1.0), n_(t0), level * np.exp(-t0 / (tau_rate * 1.5)) * r.uniform(0.15, 1.0))
    return out


def cloth(r, dur, lo=700.0, hi=4500.0, peak_at=0.5, flutter=0.0, q=0.8):
    n = n_(dur)
    x = vfilter(white(r, n), fsweep(hi, lo, n, 1.5), q, 'bp')
    e = bell_env(n, dur, peak_at, 1.5)
    if flutter:
        e = e * (1 - flutter * 0.5 * (1 + np.sin(TAU * r.uniform(18, 34) * tt(n) + r.uniform(0, 6))))
    return pk(x * e)


def creak(r, dur, f_lo=25.0, f_hi=70.0, res_lo=300.0, res_hi=900.0, rough=0.35, q=7.0, level_env=None):
    """Stick-slip friction: irregular pulse train through a moving resonance (wood, hinge, leather, rope)."""
    n = n_(dur)
    f = f_lo + (f_hi - f_lo) * (0.5 + 0.5 * smooth_noise(r, n, 3.0))
    ph = np.cumsum(f * (1 + rough * smooth_noise(r, n, 30.0))) / SR
    pulse = np.where(np.mod(ph, 1.0) < 0.12, 1.0, 0.0) * (1 - np.mod(ph, 1.0) * 6)
    pulse = np.clip(pulse, 0, 1) - 0.1
    x = pulse * (0.6 + 0.4 * r.random(n))
    res = res_lo + (res_hi - res_lo) * (0.5 + 0.5 * smooth_noise(r, n, 2.0))
    y = vfilter(x, res, q, 'bp')
    y += 0.4 * vfilter(x, res * 2.1, q, 'bp')
    e = level_env if level_env is not None else bell_env(n, dur, 0.5, 0.8)
    return pk(y * e)


def crackle(r, dur, rate=60.0, lo=500.0, hi=5000.0, level=1.0, n=None, tau=0.003):
    """Fire / electric crackle: random ticks with random brightness."""
    n = n or n_(dur)
    out = np.zeros(n)
    for t0 in np.sort(r.uniform(0, dur, int(rate * dur))):
        f = r.uniform(lo, hi)
        s = burst(r, tau * 6, f * 0.6, min(f * 1.6, 20000), tau * r.uniform(0.4, 1.8))
        add_at(out, s, n_(t0), level * r.uniform(0.1, 1.0) ** 1.6)
    return out


def glass_shards(r, dur, count=14, f_lo=2200.0, f_hi=9500.0, level=1.0, tau_hi=0.05, start=0.0, decay=0.18):
    n = n_(dur)
    out = np.zeros(n)
    for _ in range(count):
        t0 = start + r.exponential(decay)
        f = r.uniform(f_lo, f_hi)
        s = mix(ping(f, r.uniform(0.008, tau_hi), 1.0, r.uniform(0, 6)), 0.5 * ping(f * 1.47, 0.02))
        add_at(out, s, n_(t0), level * r.uniform(0.2, 1.0) * np.exp(-t0 / (decay * 3)))
    return out


# ------------------------------------------------------------------ tonal instruments
def brass(r, f0, dur, bright=1.0, attack=0.09, release=0.25, vib=0.006, vib_rate=5.2, scoop=0.0, glide=None, nharm=40, level_env=None,
          buzz=0.04, formant=900.0):
    """Horn / trumpet: harmonic additive tone whose upper partials open up with loudness. glide: per-sample f0 track."""
    n = n_(dur + release)
    t = tt(n)
    f = (np.full(n, float(f0)) if glide is None else np.asarray(glide, float).copy())
    if scoop:
        f = f * (1 - scoop * np.exp(-t / 0.06))
    f = f * (1 + vib * np.sin(TAU * vib_rate * t) * np.minimum(1, t / 0.4))
    f = f * (1 + 0.0035 * smooth_noise(r, n, 9.0))
    amp = np.minimum(1, t / attack) ** 1.5 * np.where(t < dur, 1.0, np.exp(-(t - dur) / (release / 3)))
    if level_env is not None:
        amp = amp * pad(level_env, n)
    ph = phase(f)
    y = np.zeros(n)
    br = (0.5 + 0.5 * amp) * bright
    for k in range(1, nharm + 1):
        fk = f * k
        # spectral tilt grows brighter with loudness, plus a broad formant bump around `formant`
        a = k ** (-1.25 / np.maximum(br, 0.25)) * (1 + 1.6 * np.exp(-((fk - formant) / 500.0) ** 2))
        a = a * (fk < SR * 0.45)
        y += a * np.sin(k * ph + r.uniform(0, TAU) * 0.2)
    y = y * amp
    y += buzz * lp(white(r, n), 2500, 2) * amp
    return y


def gong(r, f0, dur, scale=1.0, strike=1.0, bloom=0.35, wash=0.3, brightness=1.0):
    """Tam-tam / gong: many inharmonic beating partials; the highs bloom slowly after the strike."""
    n = n_(dur)
    ratios = np.array([1, 1.5, 2.04, 2.52, 3.18, 3.8, 4.6, 5.3, 6.4, 7.9, 9.7, 11.6])
    ratios = ratios * (1 + r.uniform(-0.02, 0.02, len(ratios)))
    taus = np.array([5.0, 4.2, 3.4, 2.8, 2.3, 1.9, 1.5, 1.2, 1.0, .8, .6, .5]) * scale
    amps = np.array([1, .8, .9, .7, .6, .55, .5, .4, .35, .3, .22, .16]) * np.linspace(1.0, brightness, 12)
    rises = np.concatenate([[0.02, 0.03], np.linspace(0.05, bloom, 10)])
    fr, tau, am, rs = [], [], [], []
    for i, rr in enumerate(ratios):
        for beat in (0.0, r.uniform(0.6, 3.2) / max(f0 * rr, 1)):   # a beating twin of each partial
            fr.append(f0 * rr * (1 + beat)); tau.append(taus[i] * (1 if beat == 0 else 0.9)); am.append(amps[i] * (1 if beat == 0 else 0.7)); rs.append(rises[i])
    y = modal(n, np.array(fr), np.array(tau), np.array(am), r, rise=np.array(rs))
    add_at(y, burst(r, 0.08, 400, 6000, 0.012), 0, strike * 1.2)
    if wash > 0:
        w = bp(white(r, n), 1500, 9000, 1) * env_ad(n, 0.25, 1.6 * scale) * (1 - np.exp(-tt(n) / 0.15))
        y += wash * 0.4 * pk(w, 1.0) * peak(y) * 0.5
    y += 0.8 * np.sin(TAU * f0 * 0.5 * tt(n) + 0.3) * env_ad(n, 0.05, 2.5 * scale) * 0.5   # sub octave bloom
    return y


def drum(r, kind='don', n=None, hard=1.0):
    """War drums. don: big taiko centre. ka: rim. tanggu: flat tight skin drum. boom: huge low drum."""
    P = {
        'don':    dict(f0=150, f1=62, ts=0.03, tau=0.20, shell=(170, 262, 380), slap=1.0, click=1.0, dur=1.2),
        'ka':     dict(f0=300, f1=190, ts=0.012, tau=0.05, shell=(420, 700, 980), slap=1.2, click=1.4, dur=0.5),
        'tanggu': dict(f0=210, f1=120, ts=0.018, tau=0.09, shell=(250, 420, 640), slap=1.6, click=1.2, dur=0.7),
        'boom':   dict(f0=110, f1=42, ts=0.06, tau=0.45, shell=(90, 140, 210), slap=0.5, click=0.6, dur=2.0),
    }[kind]
    nn = n or n_(P['dur'])
    k = r.uniform(0.95, 1.05)
    body = thump(nn, P['f0'] * k, P['f1'] * k, P['ts'], P['tau'], 1.5, 0.0012)
    shell = modal(nn, np.array(P['shell']) * k, np.array([0.11, 0.08, 0.05]) * (0.7 + P['tau'] * 3), np.array([0.5, 0.35, 0.22]), r)
    slap = burst(r, 0.05, 700, 3200, 0.012 if kind != 'ka' else 0.006) * P['slap']
    stick = burst(r, 0.006, 2500, 8000, 0.0012) * P['click']
    y = pad(mix(1.0 * pk(body, 1.0), 0.35 * pk(shell, 1.0), 0.32 * pk(slap), 0.22 * pk(stick)), nn)
    return y * hard


def bell(r, f0, dur, scale=1.0, hum=True, amp=1.0, strike=0.6):
    """Bronze bell (temple bell): hum, prime, minor-third tierce, quint, nominal and higher modes, with slow beating."""
    n = n_(dur)
    ratios = np.array([0.5, 1.0, 1.19, 1.5, 2.0, 2.5, 2.97, 4.07, 5.4])
    taus = np.array([6.0, 4.5, 3.2, 2.6, 2.2, 1.4, 1.0, 0.6, 0.35]) * scale
    amps = np.array([0.7 if hum else 0.0, 1.0, 0.65, 0.5, 0.6, 0.3, 0.22, 0.18, 0.12])
    fr, tau, am = [], [], []
    for i, rr in enumerate(ratios):
        fr += [f0 * rr, f0 * rr * (1 + r.uniform(0.0008, 0.003))]
        tau += [taus[i], taus[i] * 0.9]
        am += [amps[i], amps[i] * 0.6]
    y = modal(n, np.array(fr), np.array(tau), np.array(am), r)
    add_at(y, burst(r, 0.03, 800, 7000, 0.005), 0, strike)
    return amp * y


# ------------------------------------------------------------------ crowd texture used by several groups
def cheer_bed(r, dur, lo=350.0, hi=3200.0, rough=0.4):
    """Un-voiced crowd noise: formant-ish band noise with slow swells."""
    n = n_(dur)
    x = white(r, n)
    y = vfilter(x, 500 + 200 * smooth_noise(r, n, 2.5), 2.2, 'bp') + 0.8 * vfilter(x, 1500 + 400 * smooth_noise(r, n, 3.0), 2.0, 'bp') + 0.4 * bp(x, hi * 0.8, hi * 1.6, 1)
    y *= 0.6 + 0.4 * smooth_noise(r, n, 4.0) ** 2 + rough * 0.2 * smooth_noise(r, n, 14.0)
    return y

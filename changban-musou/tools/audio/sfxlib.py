"""DSP primitives for the Changban sound-effect builder (numpy, scipy, pedalboard).  Run through tools/audio/run.sh.
All signals are float64 numpy arrays at SR = 44100 Hz: mono (n,) or stereo (n, 2).  Nothing here uses a recorded sample:
every effect is synthesized, layered and shaped (transient + body + material + debris + space).
"""
import numpy as np
from scipy import signal as sg
from scipy.signal import sosfilt, butter, fftconvolve

SR = 44100
TAU = 2.0 * np.pi
TRUNC = []          # audible parts cut off by the end of a buffer (the builder reports them)


# ------------------------------------------------------------------ basics
def R(seed):
    return np.random.default_rng(int(seed) & 0xFFFFFFFF)


def n_(sec):
    return max(1, int(round(sec * SR)))


def tt(n):
    return np.arange(n) / SR


def dbl(d):
    return 10.0 ** (d / 20.0)


def ldb(x):
    return 20.0 * np.log10(max(float(abs(x)), 1e-12))


def mtof(m):
    return 440.0 * 2.0 ** ((np.asarray(m, float) - 69.0) / 12.0)


def peak(x):
    return float(np.max(np.abs(x))) if len(x) else 0.0


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0


PAD_FADE = True      # build_sfx switches this off while it renders loops (a fade inside a loop would be a dip)


def pad(x, n):
    """Pad or cut a signal to length n (time axis first). A layer that ends while it is still loud gets a 3 ms fade-out,
    so that no step (click) is left where a layer stops."""
    m = min(len(x), n)
    if PAD_FADE and m > 24 and (len(x) != n):
        f = min(int(0.003 * SR), m // 3)
        end = abs(x[m - 1]) if x.ndim == 1 else float(np.abs(x[m - 1]).max())
        if end > 0.002 * (np.abs(x[:m]).max() + 1e-12):
            x = np.array(x[:m], dtype=float, copy=True)
            w = np.cos(np.linspace(0, np.pi / 2, f)) ** 2
            x[m - f:m] *= w if x.ndim == 1 else w[:, None]
    if len(x) >= n:
        return x[:n]
    shp = (n - len(x),) + x.shape[1:]
    return np.concatenate([x, np.zeros(shp)])


def mix(*parts):
    """Sum signals of different lengths (mono or stereo; a mono part is copied to both channels of a stereo sum)."""
    n = max(len(p) for p in parts)
    st = any(p.ndim == 2 for p in parts)
    out = np.zeros((n, 2) if st else n)
    for p in parts:
        q = pad(p, n)
        if st and q.ndim == 1:
            q = q[:, None]
        out += q
    return out


def add_at(buf, snip, i, g=1.0):
    """Add a snippet into buf at sample i (bounds safe)."""
    i = int(i)
    if i >= len(buf) or i + len(snip) <= 0:
        return
    if buf.ndim == 1 and snip.ndim == 2:
        snip = snip.mean(axis=1)
    elif buf.ndim == 2 and snip.ndim == 1:
        snip = snip[:, None]
    if len(snip) > 64:                         # a part that ends while it is still audible would click: 10 ms cosine at its end
        m = min(int(0.010 * SR), len(snip) // 5)
        snip = snip.copy()
        w = np.cos(np.linspace(0, np.pi / 2, m)) ** 2
        snip[-m:] *= w if snip.ndim == 1 else w[:, None]
    a = max(0, -i)
    b = min(len(snip), len(buf) - i)
    if b < len(snip) and b > a:                # the snippet runs past the end of the buffer: fade the part that stays (no click)
        e_all = float(np.sum(snip[a:] ** 2)) + 1e-30
        e_cut = float(np.sum(snip[b:] ** 2))
        if e_cut / e_all > 2e-2:               # more than 2 % of its energy is lost: the buffer is too short, the builder reports it
            TRUNC.append(round(e_cut / e_all, 3))
        seg = snip[a:b].copy()
        m = min(int(0.02 * SR), len(seg) // 3)
        w = np.cos(np.linspace(0, np.pi / 2, m)) ** 2
        seg[-m:] *= w if seg.ndim == 1 else w[:, None]
        buf[i + a:i + b] += g * seg
        return
    if b > a:
        buf[i + a:i + b] += g * snip[a:b]


def delay(x, sec):
    return np.concatenate([np.zeros((n_(sec),) + x.shape[1:]), x]) if sec > 0 else x


def gain(x, d):
    return x * dbl(d)


def norm(x, p=1.0):
    m = peak(x)
    return x * (p / m) if m > 1e-12 else x


# ------------------------------------------------------------------ noise
def white(r, n):
    return r.standard_normal(n)


def colored(r, n, slope):
    """Noise with power ~ f^slope (-1 pink, -2 brown, +1 blue), unit std."""
    X = np.fft.rfft(r.standard_normal(n))
    f = np.arange(len(X), dtype=float)
    f[0] = 1.0
    X *= f ** (slope / 2.0)
    X[0] = 0
    y = np.fft.irfft(X, n)
    return y / (y.std() + 1e-12)


def pink(r, n):
    return colored(r, n, -1.0)


def brown(r, n):
    return colored(r, n, -2.0)


# ------------------------------------------------------------------ filters
def _fc(f):
    return float(np.clip(f, 8.0, SR * 0.485))


def lp(x, f, o=2):
    return sosfilt(butter(o, _fc(f), 'low', fs=SR, output='sos'), x, axis=0)


def hp(x, f, o=2):
    return sosfilt(butter(o, _fc(f), 'high', fs=SR, output='sos'), x, axis=0)


def bp(x, lo, hi, o=2):
    lo, hi = _fc(lo), _fc(max(hi, lo * 1.05))
    return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x, axis=0)


def notch_dc(x):
    return hp(x, 18.0, 2)


def _bq(kind, f, q):
    w = TAU * _fc(f) / SR
    c, s = np.cos(w), np.sin(w)
    al = s / (2.0 * max(q, 0.05))
    if kind == 'bp':
        b = (al, 0.0, -al)
    elif kind == 'lp':
        b = ((1 - c) / 2, 1 - c, (1 - c) / 2)
    elif kind == 'hp':
        b = ((1 + c) / 2, -(1 + c), (1 + c) / 2)
    else:
        raise ValueError(kind)
    a0 = 1 + al
    return np.array([[b[0] / a0, b[1] / a0, b[2] / a0, 1.0, -2 * c / a0, (1 - al) / a0]])


def vfilter(x, freqs, q=2.0, kind='bp', blk=96):
    """Resonant biquad whose centre frequency (and Q) move in time. freqs/q: scalar or per-sample arrays."""
    x = np.asarray(x, float)
    n = len(x)
    fa = np.broadcast_to(np.asarray(freqs, float), (n,))
    qa = np.broadcast_to(np.asarray(q, float), (n,))
    out = np.empty(n)
    zi = np.zeros((1, 2))
    for i in range(0, n, blk):
        j = min(n, i + blk)
        m = (i + j) // 2
        y, zi = sosfilt(_bq(kind, fa[m], qa[m]), x[i:j], zi=zi)
        out[i:j] = y
    return out


def fsweep(f0, f1, n, curve=2.5):
    """Frequency track from f0 to f1 with an exponential-ish curve (curve > 0: fast first); length n."""
    t = np.linspace(0.0, 1.0, n)
    k = 1.0 - np.exp(-curve * t)
    k = k / k[-1] if k[-1] else t
    return f0 * (f1 / f0) ** k


def fdecay(f0, f1, n, tau):
    """f(t) = f1 + (f0-f1) exp(-t/tau)."""
    return f1 + (f0 - f1) * np.exp(-tt(n) / tau)


# ------------------------------------------------------------------ oscillators, envelopes
def phase(freq):
    return TAU * np.cumsum(freq) / SR


def sinef(freq, ph0=0.0):
    return np.sin(phase(freq) + ph0)


def env_ad(n, a, tau, shape=1.0):
    """Attack a seconds (sine ramp) then exponential decay with time constant tau."""
    t = tt(n)
    up = np.sin(np.clip(t / max(a, 1e-5), 0, 1) * np.pi / 2) ** shape
    return up * np.exp(-np.maximum(t - a, 0.0) / tau)


def edec(n, tau):
    return np.exp(-tt(n) / tau)


def pw(n, pts, kind='lin'):
    """Piecewise envelope through points [(t, v), ...]; kind 'exp' interpolates in the log domain (v > 0)."""
    ts = [p[0] for p in pts]
    vs = [p[1] for p in pts]
    t = tt(n)
    if kind == 'exp':
        return np.exp(np.interp(t, ts, np.log(np.maximum(vs, 1e-6))))
    return np.interp(t, ts, vs)


def smooth_noise(r, n, rate):
    """Slowly varying random signal in [-1, 1], about `rate` changes per second (cubic-ish interpolation)."""
    k = max(4, int(n / SR * rate) + 4)
    pts = r.uniform(-1, 1, k)
    x = np.interp(np.linspace(0, k - 3, n), np.arange(k), pts)
    return sosfilt(butter(1, max(rate * 0.8, 0.5), 'low', fs=SR, output='sos'), x)


def modal(n, freqs, taus, amps, r=None, rise=None, jit=0.0):
    """Sum of damped sinusoids. rise: seconds of the slow onset of each partial (bloom), scalar or list."""
    t = tt(n)
    y = np.zeros(n)
    freqs = np.atleast_1d(freqs)
    taus = np.broadcast_to(np.atleast_1d(taus), freqs.shape)
    amps = np.broadcast_to(np.atleast_1d(amps), freqs.shape)
    rises = np.broadcast_to(np.atleast_1d(rise if rise is not None else 0.0), freqs.shape)
    for f, tau, a, rs in zip(freqs, taus, amps, rises):
        if f >= SR * 0.48 or a == 0:
            continue
        m = min(n, int(tau * 7.0 * SR) + 8)
        ph = r.uniform(0, TAU) if r is not None else 0.0
        ff = f * (1 + (r.uniform(-jit, jit) if r is not None else 0.0))
        e = np.exp(-t[:m] / tau)
        if m >= n and tau * 7.0 * SR > n:            # a long ring cut by the end of the buffer: let it die smoothly instead
            L = min(m // 4, int(0.6 * SR))
            e[-L:] *= np.cos(np.linspace(0, np.pi / 2, L)) ** 2
        if rs > 0:
            e = e * (1 - np.exp(-t[:m] / rs))
        y[:m] += a * np.sin(TAU * ff * t[:m] + ph) * e
    return y


def ping(f, tau, amp=1.0, ph=0.0, dur=None):
    n = n_(dur if dur else tau * 7.0)
    t = tt(n)
    return amp * np.sin(TAU * f * t + ph) * np.exp(-t / tau)


def burst(r, dur, lo=0.0, hi=0.0, tau=None, o=2, shape=1.0):
    """Noise burst with exponential decay, optionally band limited."""
    n = n_(dur)
    x = r.standard_normal(n)
    if lo > 0 and hi > 0:
        x = bp(x, lo, hi, o)
    elif hi > 0:
        x = lp(x, hi, o)
    elif lo > 0:
        x = hp(x, lo, o)
    return x * np.exp(-(tt(n) / (tau if tau else dur / 4.0)) ** shape)


# ------------------------------------------------------------------ nonlinear
def sat(x, d=2.0):
    return np.tanh(x * d) / np.tanh(d)


def asym(x, d=2.0, bias=0.25):
    y = np.tanh(d * (x + bias)) - np.tanh(d * bias)
    return y / (np.max(np.abs(y)) + 1e-12) * (np.max(np.abs(x)) + 1e-12)


# ------------------------------------------------------------------ space
_IRC = {}


def make_ir(rt60, damp=7000.0, pre=0.0, seed=1, early=1.0):
    key = (round(rt60, 2), round(damp), round(pre, 3), seed, round(early, 2))
    if key in _IRC:
        return _IRC[key]
    n = n_(min(rt60 * 1.15, 5.0))
    r = R(seed * 7919 + 17)
    t = tt(n)
    nz = r.standard_normal(n)
    lo = lp(nz, 700.0, 1)
    hi = nz - lo
    e_lo = 10 ** (-3.0 * t / (rt60 * 1.25))
    e_hi = 10 ** (-3.0 * t / (rt60 * 0.5))
    ir = lo * e_lo + lp(hi, damp, 1) * e_hi * 0.8
    # slow onset, then early reflections (sparse, decaying)
    ir *= 1 - np.exp(-t / 0.004)
    if early > 0:
        for k in range(9):
            i = n_(r.uniform(0.004, 0.07))
            if i < n:
                ir[i] += early * r.choice([-1, 1]) * r.uniform(0.6, 1.4) * np.exp(-i / SR / 0.05) * 1.6
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    if pre > 0:
        ir = np.concatenate([np.zeros(n_(pre)), ir])
    _IRC[key] = ir
    return ir


def end_fade(x, sec=0.03):
    """Cosine fade on the last `sec` of a buffer: a part that was cut by the end of its buffer must not click."""
    m = min(int(sec * SR), len(x) // 4)
    if m < 4:
        return x
    x = x.copy()
    w = np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    x[-m:] *= w if x.ndim == 1 else w[:, None]
    return x


def reverb(x, rt60=0.5, wet=0.25, damp=7000.0, pre=0.0, seed=1, tail=None, early=1.0):
    """Convolution reverb (noise IR). mono in -> mono out; stereo in -> stereo out. wet = energy share of the wet part."""
    x = end_fade(x)
    ir = make_ir(rt60, damp, pre, seed, early)
    extra = n_(rt60 * 0.9 if tail is None else tail)
    n = len(x) + extra
    if x.ndim == 1:
        w = hp(fftconvolve(x, ir)[:n], 90.0, 1)
        return pad(x, n) + wet * w * (rms(x) / (rms(w[:len(x)]) + 1e-12) if wet > 0 else 0) * 0.55
    out = np.zeros((n, 2))
    for c in range(2):
        irc = make_ir(rt60, damp, pre, seed + 31 * c + 1, early)
        w = hp(fftconvolve(x[:, c], irc)[:n], 90.0, 1)
        out[:, c] = pad(x[:, c], n) + wet * w * (rms(x[:, c]) / (rms(w[:len(x)]) + 1e-12)) * 0.55
    return out


def reverb2(x, rt60=0.6, wet=0.3, damp=6500.0, pre=0.0, seed=1, tail=None):
    """Mono in -> decorrelated stereo out (wide, for events that are not placed in the world)."""
    x = end_fade(x)
    extra = n_(rt60 * 0.9 if tail is None else tail)
    n = len(x) + extra
    out = np.zeros((n, 2))
    for c in range(2):
        ir = make_ir(rt60, damp, pre + 0.004 * c, seed + 13 * c, 1.0)
        w = hp(fftconvolve(x, ir)[:n], 90.0, 1)
        out[:, c] = pad(x, n) + wet * w * (rms(x) / (rms(w[:len(x)]) + 1e-12)) * 0.55
    return out


def pan(x, p):
    """Constant power pan, p in [-1, 1]. Mono in, stereo out."""
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def width(x, seed=3, amount=0.5, ms=9.0):
    """Mono -> stereo with Haas-like decorrelation (all-pass-ish: tiny delays + opposite tilt)."""
    d = n_(ms / 1000.0 * (0.6 + 0.4 * (seed % 3) / 2.0))
    l = x + amount * 0.5 * np.concatenate([np.zeros(d), x[:-d]]) if d < len(x) else x
    r_ = x - amount * 0.5 * np.concatenate([np.zeros(d), x[:-d]]) if d < len(x) else x
    return np.stack([l, r_], axis=1) / (1.0 + amount * 0.3)


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


# ------------------------------------------------------------------ dynamics through pedalboard
def pb(x, plugins):
    from pedalboard import Pedalboard
    a = np.asarray(x, np.float32)
    a = a[None, :] if a.ndim == 1 else a.T
    y = Pedalboard(plugins)(np.ascontiguousarray(a), SR)
    y = y[0] if x.ndim == 1 else y.T
    return y.astype(np.float64)


def punch(x, thresh=-26.0, ratio=6.0, att=14.0, rel=80.0, drive=1.15, par=0.45, ceil=-1.0, makeup=0.0, **_):
    """Density without crushing the shape: parallel compression (a slow attack lets the click through and thickens the
    body and tail), light tanh saturation for harmonics, then a peak limiter."""
    from pedalboard import Compressor, Limiter, Gain
    m0 = peak(x) + 1e-9
    xn = x / m0
    c = pb(xn, [Compressor(threshold_db=thresh + 6.0, ratio=ratio * 0.6, attack_ms=att, release_ms=rel), Gain(makeup)])
    y = xn + 0.45 * par * c
    drive = 1.0 + (drive - 1.0) * 0.55 if drive > 1.0 else drive
    if drive > 0:
        m = peak(y) + 1e-9
        y = sat(y / m, drive) * m
    return limit(y, ceil, 30.0) * m0


def limit(x, ceil=-1.0, rel=40.0, look=2.5):
    """Look-ahead peak limiter (offline, vectorized): the gain reaches the needed reduction before the peak (look ms ahead),
    then recovers with the release time. Sample peak never exceeds ceil. (pedalboard's Limiter changes levels of quiet parts: not used.)"""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    c = dbl(ceil)
    a = np.abs(x) if x.ndim == 1 else np.abs(x).max(axis=1)
    r = np.maximum(0.0, 1.0 - c / (a + 1e-12))
    if r.max() <= 0:
        return x
    L = max(2, int(look * 0.001 * SR))
    rs = uniform_filter1d(maximum_filter1d(r, size=2 * L + 1, mode='nearest'), size=2 * L + 1, mode='nearest')
    # release: r_rel[i] = max(rs[i], a * r_rel[i-1]), done in blocks with the closed form a^i * max_j(rs[j] a^-j)
    al = np.exp(-1.0 / (rel * 0.001 * SR))
    out = np.empty_like(rs)
    prev = 0.0
    B = 2048
    k = np.arange(B)
    pw_ = al ** k
    ipw = al ** -k
    for i in range(0, len(rs), B):
        blk = rs[i:i + B]
        m = len(blk)
        v = np.maximum.accumulate(blk * ipw[:m]) * pw_[:m]
        v = np.maximum(v, prev * al ** (k[:m] + 1))
        out[i:i + m] = v
        prev = v[-1]
    g = 1.0 - out
    y = x * (g if x.ndim == 1 else g[:, None])
    over = np.abs(y).max()
    if over > c * 1.0005:
        y = y * (c / over)
    return y


def softclip(x, ceil=-1.0, knee=-5.0):
    """Smooth saturation of the top: below the knee untouched, above it tanh-compressed towards the ceiling (adds density, not clicks)."""
    c = dbl(ceil)
    T = c * dbl(knee)
    a = np.abs(x)
    over = a > T
    y = x.copy()
    if over.any():
        r_ = c - T
        y[over] = np.sign(x[over]) * (T + r_ * np.tanh((a[over] - T) / r_))
    return y


def eq(x, lo_shelf=None, hi_shelf=None, peaks=()):
    """lo_shelf/hi_shelf: (freq, dB); peaks: [(freq, dB, q)]."""
    from pedalboard import LowShelfFilter, HighShelfFilter, PeakFilter
    pl = []
    if lo_shelf:
        pl.append(LowShelfFilter(cutoff_frequency_hz=lo_shelf[0], gain_db=lo_shelf[1]))
    for f, g, q in peaks:
        pl.append(PeakFilter(cutoff_frequency_hz=f, gain_db=g, q=q))
    if hi_shelf:
        pl.append(HighShelfFilter(cutoff_frequency_hz=hi_shelf[0], gain_db=hi_shelf[1]))
    return pb(x, pl) if pl else x


# ------------------------------------------------------------------ events and textures
def clicks(r, n, times, lo=1500.0, hi=6000.0, tau=0.004, amps=None):
    """Short filtered noise ticks at the given times (seconds)."""
    out = np.zeros(n)
    for i, t0 in enumerate(times):
        a = 1.0 if amps is None else amps[i]
        s = burst(r, tau * 5, lo, hi, tau)
        add_at(out, s, n_(t0), a)
    return out


def poisson_times(r, dur, rate_fn, rmax):
    """Event times of an inhomogeneous Poisson process (thinning). rate_fn(t) -> events/s."""
    k = r.poisson(rmax * dur)
    ts = np.sort(r.uniform(0, dur, k))
    keep = r.uniform(0, rmax, k) < np.array([rate_fn(t) for t in ts]) if k else np.array([], bool)
    return ts[keep] if k else ts


def debris(r, dur, rate0=120.0, tau_rate=0.18, lo=900.0, hi=7000.0, level=1.0, pitched=0.0, n=None):
    """Falling stones, gravel, splinters: many small ticks whose rate and level decay."""
    n = n or n_(dur)
    out = np.zeros(n)
    ts = poisson_times(r, dur, lambda t: rate0 * np.exp(-t / tau_rate), rate0)
    for t0 in ts:
        a = level * np.exp(-t0 / (tau_rate * 1.4)) * r.uniform(0.2, 1.0)
        f = r.uniform(lo, hi)
        if r.random() < pitched:
            s = ping(f * 0.5, r.uniform(0.004, 0.02), 1.0)
        else:
            s = burst(r, 0.012, f * 0.6, min(f * 1.5, SR * 0.45), r.uniform(0.0015, 0.005))
        add_at(out, s, n_(t0), a)
    return out


def loop_xfade(x, n, fade):
    """x has length >= n + fade. Returns n samples whose end flows into the beginning (equal-power crossfade of the overrun)."""
    body = x[:n].copy()
    over = x[n:n + fade]
    m = len(over)
    w = np.linspace(0, np.pi / 2, m)
    sh = (m,) + (1,) * (x.ndim - 1)
    body[:m] = body[:m] * np.sin(w).reshape(sh) + over * np.cos(w).reshape(sh)
    return body


def circ_filter_noise(r, n, fn):
    """Generate noise of length n, filtered by fn, made periodic by crossfading (for loops)."""
    f = n_(0.25)
    x = fn(r.standard_normal(n + f))
    return loop_xfade(x, n, f)


# ------------------------------------------------------------------ measurement
def _meter():
    import pyloudnorm as pyln
    return pyln.Meter(SR)


def lufs(x):
    """Integrated loudness of a (short) clip, padded to 1 s; gating keeps only the loud part."""
    y = x if x.ndim == 2 else np.stack([x, x], axis=1)
    if len(y) < SR:
        y = np.concatenate([y, np.zeros((SR - len(y), 2))])
    try:
        v = _meter().integrated_loudness(y)
    except Exception:
        v = -70.0
    return -70.0 if not np.isfinite(v) else float(v)

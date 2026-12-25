"""Shared mixing standard for all Changban music: render stems with FluidSynth, calibrate, pan, EQ, reverb, master, export.
Every track and layer goes through the same chain, so levels, loudness (-14 LUFS integrated for intense/single layers,
-16 for calm layers) and spectrum are consistent.  Loops are processed circularly (3x tiling), so the seam is clean.
"""
import concurrent.futures as cf
import hashlib, json, os, shutil, subprocess, sys, time
import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
import pyloudnorm as pyln
from pedalboard import (Pedalboard, HighpassFilter, LowpassFilter, LowShelfFilter, HighShelfFilter, PeakFilter, Compressor,
                        Limiter, Distortion, Gain)

import instruments as I
import musiclib as M
import enhance as EN

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
WORK = os.path.join(HERE, 'work')
CALIB = os.path.join(HERE, 'calib.json')
LUFS_TARGET = {'calm': -16.0, 'int': -14.0, 'both': -14.0}
TP_CEIL = -1.0          # dBTP ceiling
REF_RMS = -24.0         # calibration: active RMS of a sustained reference at full expression
PERC_PEAK = -13.0       # calibration: peak of a percussive reference hit


# ---------------------------------------------------------------- rendering
def fluid(midi, wav, sfpath):
    cmd = ['fluidsynth', '-ni', '-T', 'wav', '-O', 'float', '-F', wav, '-r', str(SR), '-g', '1.0', '-R', '0', '-C', '0',
           '-o', 'synth.polyphony=1024', '-o', 'synth.cpu-cores=2', sfpath, midi]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(wav):
        raise RuntimeError('fluidsynth failed: ' + r.stderr[-600:])


def read_stem(path):
    x, sr = sf.read(path, dtype='float32', always_2d=True)
    assert sr == SR
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x


def active_db(x, win=0.1):
    m = np.sqrt((x ** 2).mean(1)) if x.ndim == 2 else np.abs(x)
    k = int(SR * win)
    nw = len(m) // k
    if nw == 0:
        return -120.0
    w = (m[:nw * k].reshape(nw, k) ** 2).mean(1)
    if w.max() <= 0:
        return -120.0
    a = w[w > w.max() * 10 ** (-3.5)]
    return 10 * np.log10(a.mean() + 1e-20)


def calibrate(force=False):
    """per-instrument trim (dB) and attack lead (s); cached in calib.json keyed by name + signature."""
    cal = json.load(open(CALIB)) if os.path.exists(CALIB) and not force else {}
    todo = []
    for name, c in I.CAT.items():
        sig = f"{c['sf']}:{c['bank']}:{c['prog']}:{c['drum']}:{c['lo']}:{c['hi']}:{c['perc']}:{c.get('cal')}"
        if cal.get(name, {}).get('sig') != sig:
            todo.append((name, sig))
    if not todo:
        return cal
    d = os.path.join(WORK, 'calib')
    os.makedirs(d, exist_ok=True)

    def one(item):
        name, sig = item
        c = I.CAT[name]
        sc = M.Score('calib', 'C', 120)
        sc.section('x', 8)
        p = sc.part(name, name)
        p.inst['jit'] = 0
        if c['drum']:
            for i, k in enumerate(c.get('cal') or [36, 38, 45, 49, 51]):
                p.add(i * 4, 2, k, 100)
        else:
            lo, hi = c['lo'], c['hi']
            for i, f in enumerate([.3, .45, .6, .75]):
                p.add(i * 4, 3.6, int(lo + (hi - lo) * f), 100)
        p.cc(0, 11, 127)
        mid = os.path.join(d, f'{name}.mid')
        wav = os.path.join(d, f'{name}.wav')
        sc.tail_s = 3
        sc.write_part_midi(p, 'int', mid)
        fluid(mid, wav, I.SF[c['sf']])
        x = read_stem(wav)
        env = np.convolve(np.abs(x).max(1), np.ones(240) / 240, 'same')[:int(1.9 * SR)]
        pk = env.max()
        t10 = np.argmax(env > 0.1 * pk) / SR
        t80 = np.argmax(env > 0.8 * pk) / SR
        lead = 0.0 if (c['perc'] or c['drum']) else float(min(0.2, max(0.0, t10 + 0.4 * (t80 - t10))))
        if c['perc'] or c['drum']:
            trim = PERC_PEAK - 20 * np.log10(np.abs(x).max() + 1e-9)
        else:
            trim = REF_RMS - active_db(x)
        os.remove(wav)
        return name, dict(sig=sig, trim=float(trim), lead=lead, peak=float(20 * np.log10(np.abs(x).max() + 1e-9)))

    with cf.ThreadPoolExecutor(4) as ex:
        for name, v in ex.map(one, todo):
            cal[name] = v
    json.dump(cal, open(CALIB, 'w'), indent=1, sort_keys=True)
    return cal


def pre_seconds(score):
    return 2.0 * 60.0 / score.bpm        # two beats of silence in front of every stem so slow attacks can be moved earlier


def render_stems(score, layer, outdir, jobs=4, log=print):
    """render every part of the layer to float wav stems. returns {part_name: path}"""
    os.makedirs(outdir, exist_ok=True)
    pre = 2.0
    # shift all tempo points and parts by 2 beats at render time by wrapping a shifted copy of the score
    paths, todo = {}, []
    for p in score.layer_parts(layer):
        mid = os.path.join(outdir, f'{p.name}.mid')
        wav = os.path.join(outdir, f'{p.name}.wav')
        write_shifted(score, p, layer, mid, pre)
        paths[p.name] = wav
        todo.append((mid, wav, I.SF[p.inst['sf']], p.name))
    t0 = time.time()
    with cf.ThreadPoolExecutor(jobs) as ex:
        futs = {ex.submit(fluid, m, w, s): nm for m, w, s, nm in todo if not os.path.exists(w)}
        for f in cf.as_completed(futs):
            f.result()
    log(f'  rendered {len(todo)} stems ({layer}) in {time.time() - t0:.0f}s')
    return paths


def write_shifted(score, part, layer, path, pre):
    """write the part midi with `pre` beats of silence in front (tempo map shifted equally)."""
    import copy, mido
    tm = score.tempo
    sc2 = copy.copy(score)
    sc2.tempo = M.TempoMap()
    sc2.tempo.set(0, sorted(tm.pts)[0][1])
    for b, v in sorted(tm.pts):
        sc2.tempo.set(b + pre, v)
    p2 = copy.copy(part)
    p2.notes = [[t + pre, d, p, v] for t, d, p, v in part.notes]
    p2.ccs = [(t + pre, num, v) for t, num, v in part.ccs]
    p2.bends = [(t + pre, s) for t, s in part.bends]
    sc2.macro = {k: [(t + pre, s) for t, s in v] for k, v in score.macro.items()}
    if sc2.macro:
        for k in sc2.macro:
            sc2.macro[k].insert(0, (0.0, sc2.macro[k][0][1]))
    mid = mido.MidiFile(type=1, ticks_per_beat=M.PPQ)
    mid.tracks.append(sc2._tempo_track())
    mid.tracks.append(sc2.part_track(p2, 9 if part.inst['drum'] else 0, layer, end_beat=score.total_beats() + pre))
    mid.save(path)


# ---------------------------------------------------------------- mixing
def place(x, pan, width):
    """x stereo. mid/side width, then constant-power pan of the mid. pan -1..1"""
    m = (x[:, 0] + x[:, 1]) * 0.5
    s = (x[:, 0] - x[:, 1]) * 0.5 * width
    a = (pan + 1) * np.pi / 4
    gl, gr = np.cos(a) * np.sqrt(2), np.sin(a) * np.sqrt(2)
    return np.stack([m * gl + s, m * gr - s], 1).astype(np.float32)


def make_ir(rt60, seed=3, predelay=0.018, hf=0.55, size=1.0):
    rng = np.random.default_rng(seed)
    n = int(rt60 * 1.25 * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for ch in range(2):
        noise = rng.standard_normal(n)
        low = signal.sosfilt(signal.butter(2, 500, 'low', fs=SR, output='sos'), noise) * 1.0
        mid = signal.sosfilt(signal.butter(2, [500, 3500], 'band', fs=SR, output='sos'), noise)
        high = signal.sosfilt(signal.butter(2, 3500, 'high', fs=SR, output='sos'), noise)
        dec = lambda k: np.exp(-6.9 * t / (rt60 * k))
        y = low * dec(1.15) * 1.2 + mid * dec(1.0) + high * dec(hf) * 0.7
        # early reflections (32 decorrelated stereo reflections for rich cinematic hall depth)
        for k in range(32):
            d = rng.uniform(0.004, 0.11) * size
            i = int(d * SR)
            if i < n:
                y[i] += rng.choice([-1, 1]) * rng.uniform(0.35, 1.0) * 2.8 * np.exp(-d * 10.5)
        pre = int(predelay * SR)
        out[pre:, ch] = y[:n - pre]
    out /= np.sqrt((out ** 2).sum())
    return out.astype(np.float32)


ROOMS = {'hall': dict(rt60=2.2), 'cathedral': dict(rt60=3.4, predelay=0.03), 'chamber': dict(rt60=1.3, size=0.6),
         'tight': dict(rt60=0.8, size=0.4), 'temple': dict(rt60=2.8, predelay=0.025, hf=0.45)}


def eq_board(c):
    fx = []
    if c['hp']:
        fx.append(HighpassFilter(c['hp']))
    if c['lp']:
        fx.append(LowpassFilter(c['lp']))
    for kind, f, g, q in c['eq']:
        fx.append({'low': LowShelfFilter, 'high': HighShelfFilter}[kind](f, gain_db=g) if kind in ('low', 'high') else PeakFilter(f, gain_db=g, q=q))
    if c['drive']:
        fx.append(Distortion(drive_db=6 + 24 * c['drive']))
        fx.append(Gain(-3 - 5 * c['drive']))
    if c['comp']:
        fx.append(Compressor(threshold_db=c['comp'][0], ratio=c['comp'][1], attack_ms=8, release_ms=120))
    return Pedalboard(fx) if fx else None


def mix_layer(score, layer, paths, cal, wet_db=None, log=print):
    loop = getattr(score, 'loop', True)
    """returns (stereo float buffer of length N+tail, N, contrib) before mastering. N = loop length in samples."""
    pre = 2.0 * 60.0 / sorted(score.tempo.pts)[0][1]
    pre_sr = int(round(pre * SR))
    dur = score.duration()
    N = int(round(dur * SR))
    tail = int(score.tail_s * SR)
    total = N + tail
    dry = np.zeros((total, 2), np.float32)
    wet = np.zeros((total, 2), np.float32)
    contrib = {}
    bounds = [(s[0], score.seconds(score.at(s[1]))) for s in score.sections] + [('end', dur)]
    for p in score.layer_parts(layer):
        c = p.inst
        x = read_stem(paths[p.name])
        cl = cal[p.inst_name]
        start = pre_sr - int(cl['lead'] * SR)
        x = x[start:start + total]
        if len(x) < total:
            x = np.concatenate([x, np.zeros((total - len(x), 2), np.float32)])
        x = x * 10 ** ((cl['trim'] + c['role'] + p.gain) / 20)
        x = place(x, c['pan'], c['width'])
        board = eq_board(c)
        if board is not None:
            x = board(x.T, SR).T.astype(np.float32)
        x = EN.process_stem(x, p.inst_name, SR)
        dry += x
        wet += x * c['send']
        for (a, ta), (b, tb) in zip(bounds, bounds[1:]):
            seg = x[int(ta * SR):min(int(tb * SR), len(x))]
            contrib.setdefault(a, {})[p.name] = float(10 * np.log10((seg.astype(np.float64) ** 2).mean() + 1e-12)) if len(seg) else -120.0
        del x
    room = ROOMS[getattr(score, 'room', 'hall')]
    ir = make_ir(**room)
    wet_f = np.stack([signal.oaconvolve(wet[:, ch], ir[:, ch]) for ch in range(2)], 1)
    wet_f = np.concatenate([wet_f, np.zeros((max(0, total - len(wet_f)), 2))])  # keep length
    # circular fold: everything after N (tail plus reverb ring) wraps to the start
    def fold(b):
        out = b[:N].astype(np.float64).copy()
        rest = b[N:]
        k = 0
        while len(rest) > k:
            seg = rest[k:k + N]
            out[:len(seg)] += seg
            k += N
        return out
    sos = signal.butter(2, [150, 9500], 'band', fs=SR, output='sos')
    if loop:
        wet_c = fold(signal.sosfilt(sos, wet_f, axis=0))
        dry_c = fold(dry)
    else:   # one-shot: keep the tail
        wet_c = signal.sosfilt(sos, wet_f, axis=0)[:total].astype(np.float64)
        dry_c = dry.astype(np.float64)
    rms = lambda a: np.sqrt((a ** 2).mean() + 1e-20)
    wdb_def = -9.5 if layer == 'int' else -7.5
    wdb = getattr(score, 'wet_db', wdb_def) if wet_db is None else wet_db
    if wet_db is None and layer == 'int':
        wdb = min(wdb, -9.0)
    cur = 20 * np.log10(rms(wet_c) / rms(dry_c))
    mixed = dry_c + wet_c * 10 ** ((wdb - cur) / 20)
    log(f'  mix {layer}: wet/dry {cur:.1f} -> {wdb:.1f} dB, length {N / SR:.2f}s{" (loop)" if loop else ""}')
    return mixed.astype(np.float32), N, contrib


# ---------------------------------------------------------------- mastering
BAND_CENTERS = [31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000]


def third_octave_levels(x):
    """long-term 1/3-octave band levels (dB, relative to full scale) of a stereo signal (mid channel)."""
    m = x.mean(1) if x.ndim == 2 else x
    f, p = signal.welch(m, SR, nperseg=8192)
    out = []
    for c in BAND_CENTERS:
        lo, hi = c / 2 ** (1 / 6), c * 2 ** (1 / 6)
        sel = (f >= lo) & (f < hi)
        out.append(10 * np.log10(p[sel].sum() * (f[1] - f[0]) + 1e-20) if sel.any() else -120.0)
    return np.array(out)


def target_curve():
    """Modern cinematic orchestral-rock 1/3-octave target curve: punchy low end, vibrant presence (-2.9 dB/oct above 160 Hz)."""
    lv = []
    for c in BAND_CENTERS:
        if c < 50:
            lv.append(-3.0 * np.log2(50 / c) * 2.0)      # clean sub roll-off
        elif c <= 160:
            lv.append(0.35)
        else:
            lv.append(-2.9 * np.log2(c / 160))
    return np.array(lv)


def auto_eq_board(x, max_db=5.5, strength=0.85):
    """gentle matching EQ toward target_curve(): measure the mix, build up to 6 peak/shelf corrections."""
    lv = third_octave_levels(x)
    tg = target_curve()
    off = np.median((lv - tg)[BAND_CENTERS.index(125):BAND_CENTERS.index(4000)])
    dev = (tg + off) - lv                           # +: need boost
    dev = np.clip(dev * strength, -max_db, max_db)
    # smooth deviation over neighbouring bands then fit with peak filters at spaced centres
    sm = np.convolve(np.pad(dev, 2, mode='edge'), np.ones(5) / 5, 'valid')
    fx = []
    for c in (60, 120, 250, 500, 1000, 2000, 4000, 8000, 12500):
        g = float(np.interp(np.log(c), np.log(BAND_CENTERS), sm))
        if abs(g) >= 0.4:
            fx.append(PeakFilter(c, gain_db=g, q=0.9))
    return (Pedalboard(fx) if fx else None), dev, lv


def lookahead_limit(x, thr_db, w_ms=20.0):
    W = int(w_ms / 1000 * SR)
    thr = 10 ** (thr_db / 20)
    g = np.minimum(1.0, thr / np.maximum(np.abs(x).max(1), 1e-9))
    gs = uniform_filter1d(minimum_filter1d(g, 2 * W + 1, mode='wrap'), 2 * W + 1, mode='wrap')
    return x * gs[:, None], gs


def true_peak(x):
    return float(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max())


def master(mixed, N, lufs, loop=True, log=print):
    """circular master: 3 tiled copies are processed and the middle copy is kept, so the loop seam is seamless."""
    meter = pyln.Meter(SR)
    x = mixed.astype(np.float64)
    x = x * 10 ** ((-20.0 - meter.integrated_loudness(x)) / 20)
    tile = lambda a: np.concatenate([a, a, a]) if loop else a
    mid_ = (lambda a: a[N:2 * N]) if loop else (lambda a: a)
    eqb, dev, lv = auto_eq_board(x)
    chain = [HighpassFilter(26), LowShelfFilter(100, gain_db=0.5)]
    pre = Pedalboard(chain + ([] if eqb is None else list(eqb)))
    y = mid_(pre(tile(x).T.astype(np.float32), SR).T).astype(np.float64)
    glue = Pedalboard([Compressor(threshold_db=-20, ratio=1.7, attack_ms=35, release_ms=300)])
    y = mid_(glue(tile(y).T.astype(np.float32), SR).T).astype(np.float64)
    g = lufs - meter.integrated_loudness(y)
    for _ in range(8):
        z, gs = lookahead_limit(y * 10 ** (g / 20), TP_CEIL - 0.6)
        got = meter.integrated_loudness(z)
        err = lufs - got
        if abs(err) < 0.1:
            break
        g += err
    tp = true_peak(z)
    if tp > 10 ** (TP_CEIL / 20):
        z = z * 10 ** (TP_CEIL / 20) / tp
    gr = -20 * np.log10(gs.min() + 1e-9)
    log(f'  master: gain {g:+.1f} dB -> {meter.integrated_loudness(z):.2f} LUFS, TP {20 * np.log10(true_peak(z)):.2f} dBTP, max limiter GR {gr:.1f} dB, '
        f'limited {(gs < 0.98).mean() * 100:.1f}% of samples')
    return z.astype(np.float32)


def export(y, path_base, ogg_q=0.55):
    """write 24-bit FLAC (reference) and OGG Vorbis (game). libsndfile's Vorbis encoder crashes on one huge write, so write 1 s chunks."""
    sf.write(path_base + '.flac', y, SR, subtype='PCM_24')
    ogg = path_base + '.ogg'
    with sf.SoundFile(ogg, 'w', SR, 2, format='OGG', subtype='VORBIS', compression_level=ogg_q) as f:
        for i in range(0, len(y), SR):
            f.write(y[i:i + SR])
    return os.path.getsize(ogg)

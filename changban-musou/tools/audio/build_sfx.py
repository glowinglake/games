"""Builds every sound effect of the game from keys.py and the rec_*.py recipes.
   tools/audio/run.sh build_sfx.py [--keys a,b] [--glob 'hit_*'] [--group hit] [--jobs 12] [--spec] [--check]
Output: next/game/assets/audio/sfx/<key>_<NN>.wav  (16 bit PCM; mono when the key is positional, loops 32 kHz stereo for ambience)
        next/game/assets/audio/sfx/manifest.json   (read by scripts/audio/sfx.gd)
        tools/audio/out/sfx_measure.json            (peak, loudness, crest, attack, spectrum, clipping, checks for every file)
Leveling: the file of a key is made as loud as   target = LUFS0 + key db   (gated loudness of the active part), but never above PEAK_CEIL.
"""
import argparse, concurrent.futures as cf, fnmatch, importlib, json, multiprocessing as mp, os, sys, time, zlib
import numpy as np
import soundfile as sf
from scipy import signal as sg

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import keys as KEYS
from sfxlib import *

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'next', 'game', 'assets', 'audio', 'sfx')
MEAS = os.path.join(HERE, 'out', 'sfx_measure.json')
LUFS0 = -13.0          # loudness of a key with db 0
PEAK_CEIL = -0.9       # dBFS sample peak ceiling of every file
AMB_SR = 32000
OGG_MIN = 2.0          # seconds: sounds longer than this are stored as Ogg Vorbis (loops stay gapless, see the engine test)
MODULES = ['rec_combat', 'rec_world', 'rec_voice', 'rec_signal']


def load_recipes():
    rec = {}
    for m in MODULES:
        try:
            rec.update(importlib.import_module(m).RECIPES)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
    return rec


LIM = {'hit': 3.5, 'stomp': 3.5, 'guard': 3.5, 'clash': 3.5, 'siege': 4.0, 'explosion': 4.0, 'launch': 3.5, 'bodyfall': 3.5, 'musou': 3.5, 'debris': 3.5}


# ------------------------------------------------------------------ finishing
def trim(y, tail_db=-58.0, lead_db=-46.0):
    m = np.abs(y if y.ndim == 1 else y.max(axis=1))
    pkv = m.max()
    if pkv <= 0:
        return y
    idx = np.nonzero(m > pkv * 10 ** (lead_db / 20))[0]
    i0 = max(0, idx[0] - 6)
    # smooth the envelope a little so a single late tick does not hold the tail open
    env = sg.lfilter([1 / 64] * 64, [1], m)
    jdx = np.nonzero(env > pkv * 10 ** (tail_db / 20))[0]
    i1 = min(len(y), (jdx[-1] if len(jdx) else len(y)) + n_(0.03))
    y = y[i0:i1]
    f = min(n_(0.08), len(y) // 4)
    w = np.cos(np.linspace(0, np.pi / 2, f)) ** 2
    y = y.copy()
    y[-f:] *= w if y.ndim == 1 else w[:, None]
    return y


def active_len(y, sr=SR):
    """Seconds of the clip that are within 20 dB of its loudest 10 ms window."""
    x = y if y.ndim == 1 else y.mean(axis=1)
    k = int(sr * 0.01)
    nw = len(x) // k
    if nw == 0:
        return 0.0
    w = np.sqrt((x[:nw * k].reshape(nw, k) ** 2).mean(1))
    return float((w > w.max() * 0.1).sum() * 0.01)


PEAK0 = -1.0           # short sounds (under 0.3 s of body) may also be leveled by their peak: peak = PEAK0 + key db (the louder of the two rules)


def level(y, db, loop, lim=3.0):
    """Gain to the loudness target. Where the peak ceiling stops us, the limiter may work up to `lim` dB harder (density)."""
    L = lufs(y)
    g_l = (LUFS0 + db) - L
    g_p = PEAK_CEIL - ldb(peak(y))
    if not loop and active_len(y) < 0.3:
        g_l = max(g_l, (PEAK0 + db) - ldb(peak(y)))
    if g_l <= g_p or loop:
        return y * dbl(min(g_l, g_p)), L, min(g_l, g_p)
    g = min(g_l, g_p + lim)
    y = softclip(y * dbl(g), PEAK_CEIL - 0.3, -5.0)
    y = limit(y, PEAK_CEIL - 0.3, 45.0)
    if peak(y) > dbl(PEAK_CEIL):
        y = y * dbl(PEAK_CEIL) / peak(y)
    return y, L, g


def finalize(y, meta, v):
    loop = meta['loop']
    if not np.all(np.isfinite(y)):
        raise ValueError('NaN in output')
    if meta['spatial'] and y.ndim == 2:
        y = y.mean(axis=1)
    if not loop:
        y = notch_dc(y)
        y = trim(y)
    else:
        y = y - y.mean(axis=0)
    y, L0, g = level(y, meta['db'], loop, LIM.get(meta['recipe'], 3.0))
    if not loop and peak(y) > dbl(PEAK_CEIL):
        y = y * dbl(PEAK_CEIL) / peak(y)
    return y


def to_wav(path, y, sr):
    sf.write(path, np.clip(y, -1, 1), sr, subtype='PCM_16')


def to_ogg(path, y, sr, q=0.6):
    y2 = np.clip(y, -1, 1)
    ch = 1 if y2.ndim == 1 else y2.shape[1]
    with sf.SoundFile(path, 'w', sr, ch, format='OGG', subtype='VORBIS', compression_level=q) as f:
        for i in range(0, len(y2), 16384):          # chunks: one big write segfaults in libvorbis
            f.write(y2[i:i + 16384])


def save(base, y, sr, loop):
    """Writes base.wav (short sounds) or base.ogg (longer than OGG_MIN s: loops, ambience, long events). Returns (file name, decoded data).
    The Ogg is decoded again: Vorbis may overshoot a little, so the file is re-encoded lower if its peak passes -0.5 dBFS."""
    ogg = len(y) / sr > OGG_MIN
    for ext in ('wav', 'ogg'):
        old = f'{base}.{ext}'
        if ext != ('ogg' if ogg else 'wav') and os.path.exists(old):
            os.remove(old)
    if not ogg:
        to_wav(base + '.wav', y, sr)
        return os.path.basename(base) + '.wav', y
    to_ogg(base + '.ogg', y, sr)
    z, _ = sf.read(base + '.ogg', dtype='float64', always_2d=y.ndim == 2)
    for _ in range(4):
        if peak(z) <= dbl(-0.5):
            break
        y = y * (dbl(-0.8) / peak(z))
        to_ogg(base + '.ogg', y, sr)
        z, _ = sf.read(base + '.ogg', dtype='float64', always_2d=y.ndim == 2)
    return os.path.basename(base) + '.ogg', z


# ------------------------------------------------------------------ analysis
def analyse(y, sr, loop):
    x = y if y.ndim == 1 else y.mean(axis=1)
    pk_db = ldb(peak(y))
    r = {'dur': round(len(x) / sr, 3), 'ch': 1 if y.ndim == 1 else 2, 'peak_db': round(pk_db, 2), 'clipped': int((np.abs(y) >= 0.999).sum()),
         'lufs': round(lufs(y), 2), 'dc': round(float(np.abs(x.mean())), 5)}
    # activity: 10 ms rms windows above -30 dB of peak
    k = max(1, int(sr * 0.01))
    nw = len(x) // k
    if nw:
        w = np.sqrt((x[:nw * k].reshape(nw, k) ** 2).mean(1))
        act = w > w.max() * 10 ** (-30 / 20)
        r['active_rms_db'] = round(ldb(np.sqrt((w[act] ** 2).mean())) if act.any() else -99, 2)
        r['crest_db'] = round(pk_db - r['active_rms_db'], 2)
    m = np.abs(x)
    i0 = int(np.argmax(m > m.max() * 10 ** (-40 / 20)))
    i9 = int(np.argmax(m > m.max() * 0.9))
    r['lead_ms'] = round(i0 / sr * 1000, 2)
    r['attack_ms'] = round(max(0, i9 - i0) / sr * 1000, 2)
    f, p = sg.welch(x, sr, nperseg=min(4096, len(x)))
    tot = p.sum() + 1e-30
    sh = lambda a, b: round(float(p[(f >= a) & (f < b)].sum() / tot * 100), 1)
    r['bands'] = {'<60': sh(0, 60), '60-250': sh(60, 250), '250-1k': sh(250, 1000), '1-4k': sh(1000, 4000), '>4k': sh(4000, sr / 2)}
    fa = np.maximum(f, 10.0)
    ra = (12194.0 ** 2 * fa ** 4) / ((fa ** 2 + 20.6 ** 2) * np.sqrt((fa ** 2 + 107.7 ** 2) * (fa ** 2 + 737.9 ** 2)) * (fa ** 2 + 12194.0 ** 2))
    pa = p * ra ** 2
    ta = pa.sum() + 1e-30
    sha = lambda a, b: round(float(pa[(f >= a) & (f < b)].sum() / ta * 100), 1)
    r['bandsA'] = {'<60': sha(0, 60), '60-250': sha(60, 250), '250-1k': sha(250, 1000), '1-4k': sha(1000, 4000), '>4k': sha(4000, sr / 2)}
    r['centroid'] = int((f * p).sum() / tot)
    r['low_pct'] = sh(20, 120)
    tail = x[-max(1, int(sr * 0.01)):]
    r['end_db'] = round(ldb(np.abs(tail).max()) - pk_db, 1)
    if loop:
        d = abs(float(x[0] - x[-1]))
        ref = float(np.percentile(np.abs(np.diff(x)), 99.5)) + 1e-9
        r['seam_ratio'] = round(d / ref, 2)
    return r


def checks(meta, r):
    bad = []
    if r['clipped']:
        bad.append('clipped')
    if r['peak_db'] > (-0.3 if r.get('file', '').endswith('.ogg') else -0.8):
        bad.append('peak too high')
    if r['dc'] > 0.003:
        bad.append('dc')
    if not meta['loop'] and r['lead_ms'] > 6 and r['attack_ms'] < 25:
        bad.append('lead %.1f ms' % r['lead_ms'])
    if not meta['loop'] and r['end_db'] > -35:
        bad.append('abrupt end %.0f dB' % r['end_db'])
    if meta['loop'] and r.get('seam_ratio', 0) > 1.5:
        bad.append('loop seam %.1f' % r['seam_ratio'])
    if r['dur'] < 0.03:
        bad.append('too short')
    if r['lufs'] < -45:
        bad.append('silent')
    return bad


# ------------------------------------------------------------------ rendering
def render_key(key, only_variants=None):
    recipes = load_recipes()
    meta = KEYS.K[key]
    fn = recipes[meta['recipe']]
    P = dict(meta['params'])
    P['key'] = key
    P['loop'] = meta['loop']
    files, rows = [], []
    os.makedirs(OUT, exist_ok=True)
    for v in range(meta['n']):
        if only_variants is not None and v not in only_variants:
            continue
        r = R(zlib.crc32(f'{key}:{v}'.encode()))
        import sfxlib
        sfxlib.PAD_FADE = not meta['loop']
        del sfxlib.TRUNC[:]
        y = fn(P, v, r)
        trunc = len(sfxlib.TRUNC)
        y = finalize(y, meta, v)
        sr = SR
        if meta['bus'] == 'Ambience' or (meta['loop'] and meta['group'] == 'ambience'):
            x3 = np.concatenate([y, y, y])
            x3 = sg.resample_poly(x3, AMB_SR, SR, axis=0)
            n1 = len(x3) // 3
            y = x3[n1:2 * n1]
            sr = AMB_SR
        name, y = save(os.path.join(OUT, f'{key}_{v:02d}'), y, sr, meta['loop'])
        a = analyse(y, sr, meta['loop'])
        a['file'] = name
        a['sr'] = sr
        a['checks'] = checks(meta, a)
        if trunc:
            a['checks'].append('buffer cut %d part(s)' % trunc)
        rows.append(a)
    return key, rows


def write_manifest():
    man = {'version': 1, 'lufs0': LUFS0, 'keys': {}, 'alias': dict(KEYS.ALIAS)}
    for key, m in KEYS.K.items():
        fs = sorted(f for f in os.listdir(OUT) if f.startswith(key + '_') and f[len(key) + 1:len(key) + 3].isdigit() and f.endswith(('.wav', '.ogg')) and len(f) == len(key) + 7)
        if not fs:
            continue
        man['keys'][key] = {'files': fs, 'prio': m['prio'], 'voices': m['voices'], 'gap': m['gap'], 'loop': m['loop'], 'pv': m['pv'], 'vv': m['vv'],
                            'bus': ('Voice' if m['group'] == 'voice' else m['bus']), 'spatial': m['spatial'], 'group': m['group'], 'trim': float(TRIM.get(key, 0.0)), 'duck': float(DUCK.get(key, 0.0))}
    json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=0, sort_keys=False)
    return len(man['keys'])


# per-key playback trims in dB (edit after listening to measurements) and music ducking depth (dB) for big hits
TRIM = {}
DUCK = {k: d for k, d in {
    'hit_finisher': -4.0, 'hit_crit': -2.0, 'ground_slam': -3.0, 'stomp_big': -2.0, 'explosion_large': -5.0, 'explosion_huge': -7.0,
    'musou_start': -5.0, 'catapult_impact': -4.0, 'guard_break': -2.0, 'officer_defeated': -4.0, 'thunder_crack': -3.0, 'lightning_strike': -3.0,
    'wall_break': -4.0, 'gate_break': -4.0, 'gate_slam': -2.0, 'shockwave': -2.0, 'launch_heavy': -1.5, 'burst_fire': -1.5, 'burst_lightning': -2.0,
    'burst_dark': -1.5, 'burst_ice': -1.5, 'ko_milestone_huge': -4.0, 'base_captured': -3.0,
}.items()}
for f in KEYS.FLAVORS:
    DUCK[f'musou_finisher_{f}'] = -7.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keys', default='')
    ap.add_argument('--glob', default='')
    ap.add_argument('--group', default='')
    ap.add_argument('--jobs', type=int, default=12)
    ap.add_argument('--spec', action='store_true', help='write spectrogram montages to /tmp/sfxwork')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    recipes = load_recipes()
    sel = list(KEYS.K)
    if a.keys:
        sel = [k for k in a.keys.split(',') if k in KEYS.K]
    if a.glob:
        sel = [k for k in sel if any(fnmatch.fnmatch(k, g) for g in a.glob.split(','))]
    if a.group:
        sel = [k for k in sel if KEYS.K[k]['group'] in a.group.split(',')]
    missing = [k for k in sel if KEYS.K[k]['recipe'] not in recipes]
    sel = [k for k in sel if KEYS.K[k]['recipe'] in recipes]
    if a.list:
        print(len(sel), 'keys; no recipe yet for', len(missing)); return
    t0 = time.time()
    os.makedirs(os.path.dirname(MEAS), exist_ok=True)
    meas = json.load(open(MEAS)) if os.path.exists(MEAS) else {}
    nfail = 0
    with cf.ProcessPoolExecutor(max_workers=a.jobs, mp_context=mp.get_context('spawn')) as ex:
        futs = {ex.submit(render_key, k): k for k in sel}
        for i, fu in enumerate(cf.as_completed(futs)):
            k = futs[fu]
            try:
                key, rows = fu.result()
            except Exception as e:
                import traceback
                print('FAILED', k, repr(e)); traceback.print_exc(limit=4)
                nfail += 1
                continue
            meas[key] = rows
            for rw in rows:
                if rw['checks']:
                    print('CHECK', rw['file'], rw['checks'])
    json.dump(meas, open(MEAS, 'w'), indent=0)
    nk = write_manifest()
    print(f'{len(sel)} keys rendered ({sum(len(meas[k]) for k in sel if k in meas)} files), {nfail} failed, manifest has {nk} keys, {time.time() - t0:.0f} s; no recipe yet: {len(missing)}')
    if a.spec:
        import viz_sfx
        viz_sfx.montages(sel, OUT)


if __name__ == '__main__':
    main()

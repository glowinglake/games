"""battle_09  YILING, 222. A burning forest; Lu Xun's fire against the linked camps.  F aeolian (doom) -> F major / mixolydian (final) -> back to F minor ash.  88 -> 104 bpm, 4/4.
Wu motif.  Themes: D 'doom' (low brass, F aeolian), LX 'Lu Xun's cunning theme' (erhu + pizzicato, F dorian), the 'chain of fire' ostinato that accelerates section by section
(quarters, 8ths, triplets, 16ths, sextuplets, tremolo).  See s.notes['form'] and s.notes['development']."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

WU = motifs.WU


# ====================================================================== toolkit (degree text, pads, bass, drums, riffs, cuts)
_T = re.compile(r"^([~^]*)([b#]?)([1-9])([',]*)([t%.>]*)(?:/([0-9.]+))?(?:@(\d+))?$")


def dparse(text):
    ev = []
    for tok in text.split():
        if tok == '|':
            continue
        m = _T.match(tok)
        if m:
            pre, acc, d, octs, mods, dur, vel = m.groups()
            ev.append(dict(k='n', pre=pre, acc=acc, d=int(d) - 1 + 7 * (octs.count("'") - octs.count(',')), mods=mods, dur=float(dur or 1), vel=vel))
        else:
            m2 = re.match(r"^(r|-)(?:/([0-9.]+))?$", tok)
            ev.append(dict(k=m2.group(1), dur=float(m2.group(2) or 1)))
    return ev


def dfmt(ev):
    out = []
    for e in ev:
        if e['k'] != 'n':
            out.append(f"{e['k']}/{e['dur']:g}")
        else:
            o, d = divmod(e['d'], 7)
            out.append(f"{e['pre']}{e['acc']}{d + 1}{(chr(39) * o) if o > 0 else (',' * -o)}{e['mods']}/{e['dur']:g}" + (f"@{e['vel']}" if e['vel'] else ''))
    return ' '.join(out)


def _each(text, f):
    ev = dparse(text)
    for e in ev:
        if e['k'] == 'n':
            f(e)
    return dfmt(ev)


def aug(text, k=2.0):
    ev = dparse(text)
    for e in ev:
        e['dur'] *= k
    return dfmt(ev)


def seq(text, k):
    return _each(text, lambda e: e.__setitem__('d', e['d'] + k))


def inv(text, pivot=0):
    def f(e):
        e['d'] = 2 * pivot - e['d']
        e['acc'] = {'': '', 'b': '#', '#': 'b'}[e['acc']]
    return _each(text, f)


def retro(text):
    return dfmt(dparse(text)[::-1])


def frag(text, beats, start=0.0):
    out, t = [], 0.0
    for e in dparse(text):
        e0, e1 = t, t + e['dur']
        t = e1
        if e1 <= start + 1e-6 or e0 >= start + beats - 1e-6:
            continue
        e2 = dict(e)
        e2['dur'] = min(e1, start + beats) - max(e0, start)
        out.append(e2)
    return dfmt(out)


def beats_of(text):
    return sum(e['dur'] for e in dparse(text))


def slides(text, leap=2):
    ev, prev = dparse(text), None
    for e in ev:
        if e['k'] == 'n':
            if prev is not None and abs(e['d'] - prev) >= leap and '~' not in e['pre']:
                e['pre'] += '~'
            prev = e['d']
    return dfmt(ev)


def trills(text, min_dur=1.5):
    def f(e):
        if e['dur'] >= min_dur and not e['mods']:
            e['mods'] = 't'
    return _each(text, f)


def put(p, s, bar, text, sc, vel=90, beat=0.0, shift=0, steps=0, **kw):
    return p.line(s.at(bar, beat), sc.mn(text, shift, steps), vel, **kw)


def segs(s, b0, b1):
    out = []
    for t0, t1, c in s.harmony.span(s.at(b0), s.at(b1)):
        if out and out[-1][2].name == c.name and abs(out[-1][1] - t0) < 1e-6:
            out[-1] = (out[-1][0], t1, c)
        else:
            out.append((t0, t1, c))
    return out


def pads(p, s, b0, b1, lo, hi, nv=3, vel=64, gap=0.0, shift=0):
    prev = None
    for t0, t1, c in segs(s, b0, b1):
        prev = p.pad(t0, t1 - t0 - gap, c, lo, hi, nv, vel, prev)


def _root(c, lo):
    """lowest pitch >= lo of the chord's bass note (slash bass for inversions)"""
    return c.root_in(lo, lo + 11)[0]


def _rootc(c, lo):
    """lowest pitch >= lo of the chord ROOT (power chords and fifths must not be built on a slash bass)"""
    return next(p for p in range(lo, lo + 12) if p % 12 == c.root)


def _above(c, r, pc):
    """lowest pitch above r with pitch class pc"""
    return next(p for p in range(r + 1, r + 13) if p % 12 == pc % 12)


def pent(c, lo, hi):
    iv = [0, 3, 5, 7, 10] if 3 in c.iv else [0, 2, 4, 7, 9]
    pcs = {(c.root + i) % 12 for i in iv}
    return [p for p in range(lo, hi + 1) if p % 12 in pcs]


def gliss(p, t, c, lo, n=10, step=0.125, up=True, v0=50, v1=96, dur=0.8):
    dur = min(dur, 0.85)
    ps = pent(c, lo, lo + 40)[:n]
    if not up:
        ps = ps[::-1]
    return p.run(t, ps, step, v0, v1, dur)


def ostinato(p, s, b0, b1, grid, lo, hi, kind='root', vel=80, dur=0.22, acc=14, shift_fifth=True):
    pat = grid if isinstance(grid, list) else [grid]
    for b in range(b0, b1):
        g = pat[(b - b0) % len(pat)]
        for i, ch in enumerate(g.replace('|', '')):
            if ch == '.':
                continue
            t = s.at(b, i * 0.25)
            c = s.harmony.at(t + 0.01)
            if c is None:
                continue
            r = _root(c, lo)
            f5, o = _above(c, r, c.root + 7), r + 12
            if kind == 'root':
                pp = r
            elif kind == 'fifth':
                pp = f5 if (i // 4) % 2 == 1 else r
            elif kind == 'zig':
                pp = [r, r, f5, r, o, f5, r, f5][i % 8]
            else:  # arp over chord tones, ascending per quarter
                tones = c.tones_in(lo, hi)
                k = tones.index(r) if r in tones else 0
                pp = tones[(k + (i % 4)) % len(tones)]
            if pp > hi:
                pp -= 12
            v = vel + (acc if ch == 'X' else 0) - (14 if ch == 'o' else 0)
            p.add(t, dur, pp, v)


def riff(p, s, b0, b1, grid, lo=40, kind='5', vel=92, sus=False, dur=0.2):
    """guitar/brass stabs. kind '5' = root+fifth+octave, 'r' = root only, 'o' = root+octave"""
    pat = grid if isinstance(grid, list) else [grid]
    for b in range(b0, b1):
        g = pat[(b - b0) % len(pat)].replace('|', '')
        ons = [i for i, ch in enumerate(g) if ch != '.']
        for j, i in enumerate(ons):
            ch = g[i]
            t = s.at(b, i * 0.25)
            c = s.harmony.at(t + 0.01)
            if c is None:
                continue
            r = _rootc(c, lo)
            ps = {'5': [r, r + 7, r + 12], 'r': [r], 'o': [r, r + 12]}[kind]
            d = dur
            if sus:
                nxt = (ons[j + 1] if j + 1 < len(ons) else len(g)) * 0.25
                d = max(dur, nxt - i * 0.25 - 0.05)
            v = vel + (16 if ch == 'X' else 0) - (22 if ch == 'o' else 0)
            for q in ps:
                p.add(t, d, q, v)


BASS = {
    'half': [(0, 2, 'r', 0), (2, 1.5, 'f', -8), (3.5, .5, 'a', -8)],
    'pump8': [(0, .5, 'r', 0), (.5, .5, 'r', -12), (1, .5, 'o', -4), (1.5, .5, 'r', -12), (2, .5, 'r', 0), (2.5, .5, 'r', -12), (3, .5, 'o', -4), (3.5, .5, 'a', -6)],
    'drive16': [(i * .25, .22, 'o' if i % 4 == 3 else 'r', 0 if i % 4 == 0 else -12) for i in range(16)],
    'walk': [(0, 1, 'r', 0), (1, 1, 't', -6), (2, 1, 'f', -4), (3, 1, 'a', -4)],
    'sync': [(0, .75, 'r', 0), (.75, .75, 'r', -8), (1.5, .5, 'o', -4), (2, .75, 'r', 0), (2.75, .5, 'f', -6), (3.25, .75, 'a', -6)],
    'gallop': [(0, .5, 'r', 0), (.5, .25, 'r', -10), (.75, .25, 'r', -10), (1, .5, 'r', -3), (1.5, .25, 'o', -8), (1.75, .25, 'r', -10),
               (2, .5, 'r', 0), (2.5, .25, 'r', -10), (2.75, .25, 'r', -10), (3, .5, 'f', -3), (3.5, .25, 'o', -8), (3.75, .25, 'a', -8)],
    'long': [(0, 4, 'r', 0)],
    'five': [(0, .75, 'r', 0), (.75, .75, 'r', -8), (1.5, .5, 'o', -4), (2, 1, 'f', -4), (3, 1, 'r', 0), (4, .5, 'f', -6), (4.5, .5, 'a', -6)],
}


def bassline(p, s, b0, b1, style, lo=29, hi=55, vel=92):
    st = BASS[style]
    for b in range(b0, b1):
        for beat, d, tone, dv in st:
            t = s.at(b, beat)
            c = s.harmony.at(t + 0.01)
            if c is None:
                continue
            r = _root(c, lo)
            if tone == 'r':
                pp = r
            elif tone == 'o':
                pp = r + 12
            elif tone == 'f':
                pp = _above(c, r, c.root + 7)
            elif tone == 't':
                pp = _above(c, r, c.root + (3 if 3 in c.iv else 4))
            else:                                   # approach: chromatic neighbour below/above next bar's root
                nc = s.harmony.at(s.at(b + 1) + 0.01) or c
                nr = _root(nc, lo)
                al = getattr(s, 'allowed_pcs', None)
                cands = [nr - 1, nr - 2, nr + 1, nr + 2] if nr >= r else [nr + 1, nr + 2, nr - 1, nr - 2]
                pp = next((x for x in cands if al is None or x % 12 in al), cands[0])
            if pp > hi:
                pp -= 12
            p.add(t, d, pp, vel + dv)


D = dict(K=36, S=38, H=42, O=46, CR=49, RD=51, CH=52, T1=50, T2=48, T3=47, T4=45, T5=43, T6=41, CL=39, SS=37, SP=55)
VS = dict(K=1.0, S=1.0, H=0.62, O=0.7, RD=0.7, CR=1.0, CL=0.9, SS=0.8)
PAT = {
    'tick':   dict(H='x...x...x...x...'),
    'wall':   dict(K='X.....x.X.......', S='....X.......X...', H='x.x.x.x.x.x.x.x.'),
    'wall2':  dict(K='X.....x.X...x.x.', S='....X.......X..o', H='x.x.x.x.x.x.x.xx', O='..............x.'),
    'wallb':  dict(K='X..x..x.X..x..x.', S='....X.......X..x', H='XoxoXoxoXoxoXoxo'),
    'push':   dict(K='X.x.X.x.X.x.X.xx', S='....X.......X...', H='XoxoXoxoXoxoXoxo'),
    'charge': dict(K='X.x.X.x.X.x.X.x.', S='....X..o....X..o', RD='x.x.x.x.x.x.x.x.'),
    'gallop': dict(K='X.xxX.xxX.xxX.xx', S='....X.......X...', RD='x.x.x.x.x.x.x.x.'),
    'dbl':    dict(K='XxxxXxxxXxxxXxxx', S='....X.......X...', RD='x.x.x.x.x.x.x.x.'),
    'half':   dict(K='X.......X..x....', S='........X.......', RD='x.x.x.x.x.x.x.x.', CR='X...............'),
    'ash':    dict(K='................', S='................', H='x...x...x...x...'),
}
TK = {
    'heart':  {38: 'X...............'},
    'beat':   {38: 'X.......x.......'},
    'march':  {38: 'X...x...X...x.x.', 62: '..x...x...x...x.'},
    'drive':  {38: 'X.x.X.x.X.x.X.xx', 62: '.x.x.x.x.x.x.x...'},
    'gallop': {38: 'X..xX..xX..xX..x', 62: '..x...x...x...x.'},
    'epic':   {38: 'X...x...X...x...', 43: '..x...x...x...x.'},
}


def drum(p, s, bar, pat, vel=92, beat=0.0, rows=None):
    t = s.at(bar, beat)
    for k, g in (rows or PAT[pat]).items():
        p.hits(t, g, D[k], 0.25, int(vel * VS.get(k, 1.0)))


def taiko(p, s, bar, pat, vel=90):
    t = s.at(bar)
    for pitch, g in TK[pat].items():
        p.hits(t, g, pitch, 0.25, vel)


def fill(p, s, bar, kind='snare', beat=2.0, vel=100):
    t0 = s.at(bar, beat)
    left = s.bar_len(bar) - beat
    n_ = int(left / 0.25)
    if kind == 'snare':
        p.roll(t0, t0 + left, D['S'], 50, 118, 0.25)
    elif kind == 'snare8':
        p.roll(t0, t0 + left, D['S'], 60, 112, 0.5)
    elif kind == 'tom':
        order = ['S', 'T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'K']
        for i in range(n_):
            p.add(t0 + i * 0.25, 0.22, D[order[int(i * len(order) / n_)]], int(vel * (0.8 + 0.25 * i / n_)))
    elif kind == 'kick':
        for i in range(n_):
            p.add(t0 + i * 0.25, 0.2, D['K'], int(vel * (0.7 + 0.35 * i / n_)))


def arches(s, p, win=2, lo=90, hi=122):
    """dynamic arch (CC11 swell) over every `win` bars in which the part plays"""
    nb = s.total_bars
    for b in range(0, nb, win):
        t0, t1 = s.at(b), s.at(min(nb, b + win))
        if any(t0 <= n[0] < t1 for n in p.notes):
            p.dyn([(t0, lo), (t0 + (t1 - t0) * 0.55, hi), (t1 - 0.01, lo + 4)], step=0.5)


def cut(s, bar0, beat0, bar1, beat1, keep=()):
    """sudden drop-out: every note that sounds inside [t0, t1) is shortened to t0, notes that start inside are removed"""
    t0, t1 = s.at(bar0, beat0), s.at(bar1, beat1)
    for p in s.parts.values():
        if p.name in keep:
            continue
        nn = []
        for t, d, pitch, v in p.notes:
            if t >= t1 or t + d <= t0:
                nn.append([t, d, pitch, v])
            elif t < t0:
                nn.append([t, max(0.05, t0 - t), pitch, v])
        p.notes = nn


_UNPITCHED = ('taiko', 'timp', 'cbd', 'tanggu', 'revcym', 'fx_', 'woodblock', 'temple', 'agogo')


def fit_range(s):
    """move every note that lies outside its instrument range by octaves (safety net for harmonised lines)"""
    for p in s.parts.values():
        if p.inst['drum'] or p.inst['name'].startswith(_UNPITCHED):
            continue
        lo, hi = p.inst['lo'], p.inst['hi']
        for nt in p.notes:
            while nt[2] > hi:
                nt[2] -= 12
            while nt[2] < lo:
                nt[2] += 12


def declash(s, layer, yielders, rounds=2):
    """Accompaniment parts (`yielders`) step aside from long melodic notes: a sustained note that forms a minor 2nd, major 7th or minor 9th with a
    long note of another part is moved by octaves, or dropped when no octave is free. Same test as check_score (notes >= 0.9 beat)."""
    import math
    parts = [p for p in s.layer_parts(layer) if p.notes and not p.inst['drum'] and not p.inst['name'].startswith(_UNPITCHED)]
    tot = int(s.total_beats() * 2) + 4
    arr = [[] for _ in range(tot)]

    def grid(t, d):
        i, out = int(math.ceil(t * 2 - 1e-6)), []
        while i < tot and i / 2 + 0.12 < t + d:
            out.append(i)
            i += 1
        return out

    for p in parts:
        for nt in p.notes:
            if nt[1] >= 0.9 and nt[3] >= 30:
                for i in grid(nt[0], nt[1]):
                    arr[i].append((nt[2], p.name, id(nt)))

    def bad(q, name, g):
        return any(n2 != name and abs(q - p2) in (1, 11, 13) and min(q, p2) > 40 for i in g for p2, n2, _ in arr[i])

    for _ in range(rounds):
        for p in parts:
            if p.name not in yielders:
                continue
            lo, hi = p.inst['lo'], p.inst['hi']
            for nt in p.notes:
                if nt[1] < 0.9 or nt[3] < 30 or nt[3] == 0:
                    continue
                g = grid(nt[0], nt[1])
                if not bad(nt[2], p.name, g):
                    continue
                for i in g:
                    arr[i] = [e for e in arr[i] if e[2] != id(nt)]
                for cand in (nt[2] - 12, nt[2] + 12, nt[2] - 24, nt[2] + 24):
                    if lo <= cand <= hi and not bad(cand, p.name, g):
                        nt[2] = cand
                        break
                else:
                    nt[3] = 0
                if nt[3]:
                    for i in g:
                        arr[i].append((nt[2], p.name, id(nt)))
            p.notes = [n for n in p.notes if n[3] > 0]


def echo(p, s, bar, text, sc, vel=70, delays=((2.0, -22), (4.0, -34)), beat=0.0, shift=0, steps=0):
    """echo of a phrase into another (polyphonic) part: the same notes, later and softer"""
    for dl, dv in delays:
        put(p, s, bar, text, sc, vel=vel + dv, beat=beat + dl, shift=shift, steps=steps)


def chain(p, s, b0, b1, rate, lo, vel=70, k0=0, acc=10, dur=None, oct_cap=None):
    """the 'chain of fire' ostinato: a 7-note link figure (root fifth octave fifth third octave fifth) on the chord of the moment, `rate` beats per note.
    The figure runs on across bars, so no two bars are the same. returns the running note index."""
    k = k0
    for b in range(b0, b1):
        n_ = int(round(s.bar_len(b) / rate))
        for i in range(n_):
            t = s.at(b, i * rate)
            c = s.harmony.at(t + 0.01)
            if c is None:
                continue
            r = _rootc(c, lo)
            f5 = _above(c, r, c.root + 7)
            t3 = _above(c, r, c.root + (3 if 3 in c.iv else 4))
            cyc = [r, f5, r + 12, f5, t3, r + 12, f5]
            q = cyc[k % 7]
            if oct_cap and q > oct_cap:
                q -= 12
            p.add(t, dur or min(0.5, rate * 0.9), q, vel + (acc if k % 4 == 0 else 0))
            k += 1
    return k


# ====================================================================== theme material (scale degrees)
D1 = "1/1.5 1/.5 3/1 5/1  6/1.5 5/.5 3/2  4/1.5 4/.5 6/1 4/1  5/1 #7/1 1'/2  3/1.5 3/.5 5/1 6/1  1'/2 7/1 6/1  2/1.5 4/.5 2/1 7,/1  7,/1 #7,/1 5,/2"      # doom theme (F aeolian)
D1_MAJ = D1.replace('#7', '7')                                                                                                                  # the same in F major (E natural is degree 7)
E9 = "5/4  3/4  4/4  #7/2 2'/2  1'/4  6/2 1'/2  7/2 2'/2  #7/4"                                                                               # erhu counter to D1 (long notes)
LX = ("r/.5 5/.5 5/.5 6/.5 5/.5 3/.5 1/1  2/1.5 4/.5 6/.5 4/.5 2/1  r/.5 5/.5 5/.5 6/.5 7/.5 5/.5 3/1  4/1 b6/1 1'/2  "
      "5/1.5 3/.5 1/1 5,/1  b6/1 1'/.5 7/.5 b6/1 5/1  4/1 5/.5 4/.5 2/1 1/1  #7/.5 1'/.5 #7/1 5/2")                                           # Lu Xun's theme (F dorian), 8 bars
LX2 = "r/.5 5/.5 5/.5 6/.5 5/.5 3/.5 1/1  2/1.5 4/.5 6/.5 4/.5 2/1  4/1 b6/.5 4/.5 1'/2  5/1 #7/1 1'/.5 #7/.5 5/1"                          # answer, 4 bars
CODA = "4/2 6/2  4/2 b6/2  5/2 1'/2  1'/4"                                                                                                      # final coda over Bb Bbm F/C F


def build():
    s = Score('battle_09', 'F aeolian', 88, title='Yiling: the fire on the linked camps', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 'wu', 2, True, 'hall', -7.0, 7.0
    plan = [('embers', 8), ('doom', 16), ('luxun', 12), ('chain_c', 12), ('bridge', 6), ('inferno', 16), ('final', 12), ('ash', 8)]
    for n_, b_ in plan:
        s.section(n_, b_)
    Fa = {o: Scale('F', 'aeolian', o) for o in (1, 2, 3, 4, 5)}
    Fd = {o: Scale('F', 'dorian', o) for o in (2, 3, 4, 5)}
    Fi = {o: Scale('F', 'ionian', o) for o in (2, 3, 4, 5)}
    s.allowed_pcs = Fa[4].pcs() | Fd[4].pcs() | Fi[4].pcs()
    PAT['doom'] = dict(K='X.......X..x....', S='........X.......', RD='x.......x.......')
    PAT['doom2'] = dict(K='X.....x.X.......', S='....X.......X...', H='x.x.x.x.x.x.x.x.')
    PAT['fire'] = dict(K='X.x.X.x.X.x.X.x.', S='....X.......X.x.', H='XoxoXoxoXoxoXoxo')

    # ------------------------------------------------------------------ harmony
    h = s.harmony
    D1H = ['Fm', 'Db', 'Bbm', [(0, 'C'), (2, 'Csus4')], 'Fm', 'Db', 'Eb', 'C']
    D1H2 = ['Fm', 'Dbmaj7', 'Bbm', [(0, 'C7'), (2, 'C7sus4')], 'Fm', 'Db', 'Eb', 'C']
    h.add(0, ['Fm', 'Fm', 'Dbmaj7/F', 'Dbmaj7/F', 'Fm', 'Bbm/F', 'Fm', 'C'])                                       # embers: F pedal
    h.add(8, D1H + D1H2)                                                                                           # doom
    h.add(24, ['Fm', 'Gm7', 'Fm', 'Bbm', 'Fm/C', 'Db', 'C7sus4', 'C7', 'Fm', 'Gm7', 'Bbm', 'C7'])                   # Lu Xun (dorian colour)
    h.add(36, D1H + ['Fm', 'Gm7', 'Bbm', 'C7sus4'])                                                                # chain ignites
    h.add(48, ['Fm', 'Fm', 'Db', 'Db', 'C', 'C'])                                                                  # bridge
    h.add(54, D1H + D1H2)                                                                                          # inferno
    h.add(70, ['F', 'Dm', 'Bb', [(0, 'C'), (2, 'Csus4')], 'F', 'Dm', 'Gm7', 'C', 'Bb', 'Bbm', 'F/C', 'F'])                              # final: F major, coda with the minor iv
    h.add(82, ['F', 'Fm', 'Dbmaj7/F', 'Fm', 'Bbm/F', 'Fm', 'C', 'C'])                         # ash

    # ------------------------------------------------------------------ tempo: 88 rising to 104
    s.tempo.ramp(s.at(8), s.at(24), 88, 92)
    s.tempo.set(s.at(24), 92)
    s.tempo.ramp(s.at(36), s.at(48), 92, 100)
    s.tempo.ramp(s.at(48), s.at(51), 100, 94)
    s.tempo.ramp(s.at(51), s.at(54), 94, 104)
    s.tempo.set(s.at(54), 104)
    s.tempo.ramp(s.at(80), s.at(88), 104, 88)
    s.tempo.set(s.at(88), 88)

    # ------------------------------------------------------------------ parts
    I_ = lambda name, inst, **kw: s.part(name, inst, 'int', **kw)
    Cp = lambda name, inst, **kw: s.part(name, inst, 'calm', **kw)
    Bo = lambda name, inst, **kw: s.part(name, inst, 'both', **kw)
    cb, bass, sub = I_('cb_low', 'cb_fast', gain=6), I_('bass_pick', 'bass_pick', gain=9), I_('bass_syn', 'bass_syn', gain=7)
    pad, choir, chlo = I_('pad_str', 'str_ens'), I_('choir_aah', 'choir'), I_('choir_chant', 'choir_low')
    gm, gd, gd2 = I_('gtr_mute', 'gtr_mute', gain=-1), I_('gtr_dist', 'gtr_dist', gain=-9), I_('gtr_dist2', 'gtr_dist2', gain=-9)
    vao, vco, vn2o = I_('va_ost', 'va_fast'), I_('vc_ost', 'vc_fast'), I_('vn2_ost', 'vn2_fast')
    vtrem, vctrem = I_('vn_trem', 'vn_trem'), I_('vc_trem', 'vc_trem')
    bst, bstl = I_('brass_stab', 'brass'), I_('brass_low_stab', 'brass_low')
    horn, hsec, trp = I_('lead_horn', 'horn_solo'), I_('lead_hornsec', 'horn'), I_('lead_trumpet', 'trumpet', gain=-2)
    vn1, vn2, pic = I_('lead_vn1', 'vn1', gain=-2), I_('lead_vn2', 'vn2'), I_('lead_piccolo', 'piccolo', gain=-4)
    trb, tub = I_('lead_trombone', 'trombone'), I_('lead_tuba', 'tuba', gain=3)
    erh, suo, pip, guz = I_('lead_erhu', 'erhu', gain=-3), I_('lead_suona', 'suona', gain=-4), I_('pipa_i', 'pipa'), I_('guzheng_i', 'guzheng')
    dzi, xio = I_('lead_dizi', 'dizi', gain=-2), I_('lead_xiao', 'xiao')
    cel = I_('solo_cello', 'cello_solo')
    cpipa, charp, cvn_ = I_('chain_pipa', 'pipa', gain=1), I_('chain_harp', 'harp', gain=2), I_('chain_vn', 'vn1_fast', gain=-3)
    pzv, pzc = I_('pizz_vn', 'vn_pizz', gain=3), I_('pizz_vc', 'vc_pizz', gain=3)
    kit, tk, tg, tmp, rv = I_('kit', 'kit_power'), I_('taiko_low', 'taiko', gain=0), I_('tanggu', 'tanggu'), I_('timp', 'timp'), I_('riser', 'revcym')
    oh = I_('orch_hit', 'orch_hit')
    cxi, ceh, cdz = Cp('xiao_c', 'xiao'), Cp('lead_erhu_c', 'erhu', gain=-5), Cp('lead_dizi_c', 'dizi', gain=-4)
    ccn, cvl = Cp('counter_erhu_c', 'erhu_v', gain=-2), Cp('lead_violin_c', 'violin_solo')
    cgz, chp, cpp = Cp('guzheng_c', 'guzheng', gain=2), Cp('harp_c', 'harp', gain=3), Cp('pipa_c', 'pipa')
    cvn, cva, cvc = Cp('pad_vn_c', 'vn1'), Cp('pad_va_c', 'va'), Cp('pad_vc_c', 'vc', gain=4)
    cch, cpz, cbp = Cp('choir_ooh_c', 'choir_ooh'), Cp('vn_pizz_c', 'vn_pizz', gain=3), Cp('cb_pizz_c', 'cb_pizz', gain=6)
    ctk, cvt, chn = Cp('taiko_soft', 'taiko', gain=-3), Cp('vn_trem_c', 'vn_trem'), Cp('horn_soft', 'horn_solo')
    cba, csub, cshm = Cp('cb_arco_c', 'cb', gain=4), Cp('sub_c', 'bass_syn', gain=6), Cp('shimmer_c', 'kit_power', gain=5)
    cchn, cchp = Cp('chain_harp_c', 'harp', gain=3), Cp('chain_pizz_c', 'vn_pizz', gain=3)
    bells, wb, crk = Bo('bells', 'bells', gain=4), Bo('woodblock', 'woodblock', gain=3), Bo('crackle', 'temple', gain=0)

    def calm_bed(b0, b1, pv=50, arp=0.25, av=48, pz='x.xxx.xxx.xxx.xx', pzv=46, tkp='beat', tkv=62, wbp='x.xxx.xxx.xxx.xx', wbv=44):
        pads(cvn, s, b0, b1, 53, 76, 3, pv); pads(cva, s, b0, b1, 48, 66, 2, pv); pads(cvc, s, b0, b1, 38, 57, 2, pv + 4)
        for b in range(b0, b1):
            for t0_, t1_, c in segs(s, b, b + 1):
                if arp:
                    chp.arp(t0_, t1_, c, 47, 90, rate=arp, vel=av, pattern='updown')
            for beat, v in ((0, 64), (1.5, 54), (2, 62), (3.5, 52)):
                t = s.at(b, beat)
                cbp.add(t, 0.5, _root(h.at(t + 0.01), 35), v)
            if pz:
                ostinato(cpz, s, b, b + 1, pz, 59, 71, 'fifth', vel=pzv, dur=0.12, acc=8)
            if tkp:
                taiko(ctk, s, b, tkp, tkv)
            if wbp:
                wb.hits(s.at(b), wbp, 72, 0.25, wbv)

    def tremchord(p, b, vel, durs=(2, 2), lo=52, hi=64):
        t = s.at(b)
        for d in durs:
            tn = h.at(t + 0.01).tones_in(lo, hi)
            p.line(t, '[%s,%s]%%/%g' % (name_of(tn[0]), name_of(tn[-1]), d), vel=vel)
            t += d

    CRK = ['x..o.x...o..x.o.', '.x.o..x..o.x..o.', 'x.o..x.o.x..o.x.', 'o.x.x..o..xo.x..']
    def crackle(b0, b1, v0, v1):
        for b in range(b0, b1):
            v = int(v0 + (v1 - v0) * (b - b0) / max(1, b1 - b0 - 1))
            crk.hits(s.at(b), CRK[(b * 3) % 4], 61, 0.25, v)

    # ================================================================== 1 EMBERS (0-8)  F pedal, bell, heartbeat drum, the Wu cell in the dark
    cb.add(s.at(0), 32, 29, 84); sub.add(s.at(0), 32, 29, 74)
    vctrem.add(s.at(0), 32, 41, 66); vctrem.dyn([(s.at(0), 40), (s.at(8), 100)])
    for q in (41, 48):
        chlo.add(s.at(2), 24, q, 56)
    chlo.dyn([(s.at(2), 40), (s.at(8), 100)])
    put(horn, s, 0, WU['A1'], Fd[3], vel=92); put(horn, s, 4, WU['A2'], Fx3 := Scale('F', 'mixolydian', 3), vel=94)
    put(xio, s, 2, WU['cell'], Fd[4], vel=82); put(xio, s, 6, seq(WU['cell'], 2), Fd[4], vel=84)
    put(dzi, s, 5, trills("5/2", 1.0), Fd[4], vel=70)
    tmp.add(s.at(4), 3, 29, 84); tmp.add(s.at(6), 3, 29, 90)
    for b in range(1, 8):
        taiko(tk, s, b, 'heart', 90 + 2 * b)
    chain(cpipa, s, 2, 8, 1.0, 53, vel=46)
    for b in (0, 3, 6):
        bells.add(s.at(b), 4, 65 if b != 3 else 72, 56)
    pads(pad, s, 0, 8, 41, 65, 3, vel=76); pad.dyn([(s.at(0), 55), (s.at(7), 100), (s.at(8), 90)])
    rv.add(s.at(6), 8, 60, 66)
    fill(kit, s, 7, 'snare8', beat=2.0, vel=80)
    crackle(2, 8, 30, 50)
    put(cxi, s, 0, WU['A1'], Fd[4], vel=76); put(cxi, s, 4, WU['A2'], Scale('F', 'mixolydian', 4), vel=78)
    put(cdz, s, 2, WU['cell'], Fd[4], vel=70)
    chain(cchn, s, 0, 8, 1.0, 41, vel=50)
    calm_bed(0, 8, pv=60, arp=0.5, av=52, pz=None, tkp='heart', tkv=68, wbp=None)
    for q in (53, 60, 65):
        cch.add(s.at(2), 24, q, 54)
    cch.dyn([(s.at(2), 40), (s.at(8), 100)])
    for p_ in (cvn, cva, cvc):
        p_.dyn([(s.at(0), 55), (s.at(7), 95), (s.at(8), 85)])

    # ================================================================== 2 DOOM (8-24)  theme D in the low brass (guitars join in the second statement), chain of fire: 8ths
    d0 = 8
    put(trb, s, d0, D1, Fa[3], vel=100); put(hsec, s, d0, D1, Fa[3], vel=92); put(tub, s, d0, D1, Fa[2], vel=96)
    put(trp, s, d0 + 8, D1, Fa[4], vel=106); put(vn1, s, d0 + 8, D1, Fa[4], vel=92)
    put(trb, s, d0 + 8, D1, Fa[3], vel=100); put(hsec, s, d0 + 8, D1, Fa[3], vel=96); put(tub, s, d0 + 8, D1, Fa[2], vel=100)
    put(erh, s, d0 + 8, slides(E9, 2), Fa[4], vel=94)
    put(dzi, s, d0 + 4, WU['A1'], Fd[5], vel=84) if False else None
    put(suo, s, d0 + 4, slides(WU['A1'], 2), Fd[4], vel=84)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(d0 + 8), t1=s.at(d0 + 16))
    chain(cpipa, s, d0, d0 + 16, 0.5, 53, vel=58)
    chain(charp, s, d0, d0 + 16, 0.5, 41, vel=48)
    bassline(bass, s, d0, d0 + 8, 'half', vel=90); bassline(bass, s, d0 + 8, d0 + 16, 'pump8', vel=94)
    ostinato(chlo, s, d0, d0 + 16, ['X...x...X...x...'], 41, 64, 'root', vel=86, dur=0.5)
    for b in range(d0, d0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 86); cb.add(s.at(b, 2), 2, r_, 80)
        taiko(tk, s, b, 'epic' if b < d0 + 8 else 'beat', 92)
        drum(kit, s, b, 'doom' if b < d0 + 8 else 'doom2', 92)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 80)
    riff(gd, s, d0 + 8, d0 + 16, ['X.......X.......', 'X...............'], 41, '5', vel=88, sus=True)
    riff(gd2, s, d0 + 8, d0 + 16, ['X.......X.......', 'X...............'], 41, '5', vel=88, sus=True)
    riff(gm, s, d0 + 8, d0 + 16, ['x.x.x.x.x.x.x.x.'], 41, 'r', vel=86)
    pads(pad, s, d0, d0 + 16, 41, 65, 3, vel=70); pad.dyn([(s.at(d0), 70), (s.at(d0 + 8), 90), (s.at(d0 + 16), 110)])
    for t0_, t1_, c in segs(s, d0 + 8, d0 + 16):
        for q in c.tones_in(48, 64)[:3]:
            choir.add(t0_, t1_ - t0_, q, 74)
    choir.dyn([(s.at(d0 + 8), 60), (s.at(d0 + 16), 100)])
    tmp.roll(s.at(d0 + 7, 2), s.at(d0 + 8), 29, 40, 100, 0.125); tmp.roll(s.at(d0 + 14), s.at(d0 + 16), 29, 50, 112, 0.125)
    kit.add(s.at(d0), 3, D['CR'], 100); kit.add(s.at(d0 + 8), 3, D['CR'], 108)
    for b in (d0 + 7, d0 + 15):
        fill(kit, s, b, 'tom', beat=2.0, vel=100)
    for b in (d0, d0 + 4, d0 + 8, d0 + 12):
        for q in (41, 48, 53, 56):
            bstl.add(s.at(b), 1.5, q, 100)
    for b in (d0 + 3, d0 + 11):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 12, 0.125, True, 50, 96, 0.85)
    crackle(d0, d0 + 16, 46, 60)
    bells.add(s.at(d0), 4, 65, 60); bells.add(s.at(d0 + 8), 4, 72, 62)
    rv.add(s.at(d0 + 12), 16, 60, 70)
    # calm doom
    put(ceh, s, d0, slides(D1, 2), Fa[4], vel=80); put(chn, s, d0, D1, Fa[3], vel=70)
    put(cvl, s, d0 + 8, D1, Fa[4], vel=78); put(ccn, s, d0 + 8, slides(E9, 2), Fa[4], vel=72)
    put(cxi, s, d0 + 4, WU['A1'], Fd[4], vel=70)
    chain(cchn, s, d0, d0 + 16, 0.5, 41, vel=52)
    chain(cchp, s, d0 + 8, d0 + 16, 0.5, 53, vel=44)
    calm_bed(d0, d0 + 16, pv=62, arp=0.5, av=54, pz=None, tkp='epic', tkv=76, wbp='x.......x.......', wbv=40)
    for t0_, t1_, c in segs(s, d0 + 4, d0 + 16):
        for q in c.tones_in(48, 64)[:3]:
            cch.add(t0_, t1_ - t0_, q, 58)

    # ================================================================== 3 LU XUN (24-36)  the quiet part: the cunning theme on erhu over pizzicato, chain: triplets
    l0 = 24
    put(erh, s, l0, slides(LX, 2), Fd[4], vel=96); put(erh, s, l0 + 8, slides(LX2, 2), Fd[4], vel=98)
    put(cel, s, l0 + 8, "1/4 3/4 b6/2 4/2 5/4", Fd[3], vel=88)
    put(dzi, s, l0 + 6, trills("5/2", 1.0), Fd[4], vel=70)
    for b in range(l0, l0 + 12):
        g = ['..x...x..x..x...', '.x...x..x...x.x.', '..x..x...x..x.x.'][b % 3]
        ostinato(pzv, s, b, b + 1, g, 59, 71, 'fifth', vel=70, dur=0.12, acc=10)
        ostinato(pzc, s, b, b + 1, 'x.......x.......' if b % 2 == 0 else 'x...x...x.......', 36, 55, 'root', vel=70, dur=0.12)
        taiko(tk, s, b, 'heart', 84)
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 4, r_, 74)
    chain(charp, s, l0, l0 + 12, 1 / 3, 41, vel=50, dur=0.25)
    chain(cpipa, s, l0 + 4, l0 + 12, 1 / 3, 53, vel=46, dur=0.25)
    pads(pad, s, l0, l0 + 12, 41, 65, 3, vel=64)
    tmp.roll(s.at(l0 + 10), s.at(l0 + 12), 29, 40, 100, 0.125)
    rv.add(s.at(l0 + 9), 12, 60, 64)
    crackle(l0, l0 + 12, 40, 50)
    bells.add(s.at(l0), 4, 72, 56); bells.add(s.at(l0 + 8), 4, 65, 56)
    gliss(guz, s.at(l0 + 7, 2.5), h.at(s.at(l0 + 7, 2) + 0.01), 48, 10, 0.25, True, 40, 80, 0.85)
    # calm
    put(cdz, s, l0, trills(LX, 1.8), Fd[4], vel=80); put(cdz, s, l0 + 8, LX2, Fd[4], vel=82)
    put(cxi, s, l0 + 8, "1/4 3/4 b6/2 4/2 5/4", Fd[3], vel=70)
    put(cvl, s, l0 + 4, frag(LX, 16, 16), Fd[4], vel=66) if False else None
    chain(cchn, s, l0, l0 + 12, 1 / 3, 41, vel=48, dur=0.25)
    chain(cchp, s, l0, l0 + 12, 1 / 3, 53, vel=44, dur=0.2)
    calm_bed(l0, l0 + 12, pv=58, arp=0.5, av=46, pz=None, tkp='heart', tkv=66, wbp='x.......x.......', wbv=40)
    for b in range(l0, l0 + 12):
        g = ['..x...x..x..x...', '.x...x..x...x.x.', '..x..x...x..x.x.'][b % 3]
        ostinato(cpz, s, b, b + 1, g, 59, 71, 'fifth', vel=62, dur=0.12, acc=10)

    # ================================================================== 4 CHAIN IGNITES (36-48)  D returns in trumpets and horns, guitars chug the chain in 16ths
    c0 = 36
    put(trp, s, c0, D1, Fa[4], vel=106); put(hsec, s, c0, D1, Fa[3], vel=98); put(horn, s, c0, D1, Fa[3], vel=100)
    put(trb, s, c0, D1, Fa[3], vel=100); put(tub, s, c0, D1, Fa[2], vel=100)
    put(trp, s, c0 + 8, "1'/2 b3'/2  2'/2 1'/2  b6/2 4/2  5/4", Fa[4], vel=108)
    put(erh, s, c0, slides(frag(LX, 8), 2), Fd[5], vel=90); put(erh, s, c0 + 8, slides(frag(LX2, 8, 8), 2), Fd[5], vel=92)
    put(suo, s, c0 + 8, slides(WU['A2'], 2), Scale('F', 'mixolydian', 4), vel=90)
    vn1.harmonize(trp, h, below=False, lo_gap=0, hi_gap=0) if False else None
    put(vn1, s, c0, D1, Fa[4], vel=94)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(c0), t1=s.at(c0 + 8))
    chain(cpipa, s, c0, c0 + 12, 0.25, 53, vel=64)
    chain(cvn_, s, c0 + 4, c0 + 12, 0.25, 65, vel=60)
    ostinato(vco, s, c0, c0 + 12, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=74)
    ostinato(vao, s, c0, c0 + 12, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=68)
    bassline(bass, s, c0, c0 + 6, 'sync', vel=96); bassline(bass, s, c0 + 6, c0 + 12, 'drive16', vel=96)
    for b in range(c0, c0 + 12):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 90); cb.add(s.at(b, 2), 2, r_, 86)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 84)
        taiko(tk, s, b, 'drive', 94)
        drum(kit, s, b, 'fire', 98)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 62)
    riff(gm, s, c0, c0 + 12, ['XxxXxxXxXxxXxxXx', 'X.xxX.xxX.xxX.xx'], 41, 'r', vel=92)
    riff(gd, s, c0, c0 + 12, ['X.......X.......', 'X...X...X...X...'], 41, '5', vel=90, sus=True)
    riff(gd2, s, c0, c0 + 12, ['X.......X.......', 'X...X...X...X...'], 41, '5', vel=90, sus=True)
    pads(pad, s, c0, c0 + 12, 41, 65, 3, vel=72)
    for t0_, t1_, c in segs(s, c0, c0 + 12):
        for q in c.tones_in(48, 64)[:3]:
            choir.add(t0_, t1_ - t0_, q, 80)
    choir.dyn([(s.at(c0), 76), (s.at(c0 + 12), 112)])
    ostinato(chlo, s, c0, c0 + 12, ['X...x...X...x...'], 41, 64, 'root', vel=90, dur=0.5)
    for b in (c0 + 3, c0 + 7, c0 + 10):
        fill(kit, s, b, 'tom', beat=2.0, vel=104)
    for b in (c0, c0 + 4, c0 + 8):
        kit.add(s.at(b), 3, D['CR'], 112)
    tmp.roll(s.at(c0 + 7, 2), s.at(c0 + 8), 29, 50, 106, 0.125)
    for b in (c0 + 3, c0 + 7, c0 + 11):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 12, 0.125, True, 50, 100, 0.85)
    crackle(c0, c0 + 12, 54, 72)
    rv.add(s.at(c0 + 8), 16, 60, 70)
    # calm
    put(ceh, s, c0, slides(D1, 2), Fa[4], vel=84); put(cvl, s, c0, D1, Fa[4], vel=76); put(chn, s, c0, D1, Fa[3], vel=72)
    put(cdz, s, c0, trills(frag(LX, 8), 1.8), Fd[5], vel=76); put(cdz, s, c0 + 8, frag(LX2, 8, 8), Fd[5], vel=78)
    chain(cchn, s, c0, c0 + 12, 0.25, 41, vel=56)
    chain(cchp, s, c0, c0 + 12, 0.25, 53, vel=50, dur=0.15)
    calm_bed(c0, c0 + 12, pv=64, arp=0.5, av=54, pz=None, tkp='drive', tkv=78, wbp='xxxxxxxxxxxxxxxx', wbv=44)
    for t0_, t1_, c in segs(s, c0, c0 + 12):
        for q in c.tones_in(48, 64)[:3]:
            cch.add(t0_, t1_ - t0_, q, 62)

    # ================================================================== 5 BRIDGE (48-54)  the wall of fire: all but a choir and one ticking link drop out, then the build
    k0 = 48
    for q in (41, 48, 53, 56):
        chlo.add(s.at(k0), 8, q, 66)
    chlo.dyn([(s.at(k0), 70), (s.at(k0 + 2), 100)])
    cb.add(s.at(k0), 12, 29, 80)
    for b in range(k0, k0 + 2):
        taiko(tk, s, b, 'heart', 100)
    chain(cpipa, s, k0, k0 + 2, 0.25, 53, vel=56)
    chain(cpipa, s, k0 + 2, k0 + 6, 1 / 6, 53, vel=60)
    chain(charp, s, k0 + 2, k0 + 6, 1 / 6, 41, vel=54)
    for q in (53, 60, 65):
        vtrem.add(s.at(k0 + 2), 16, q + 12, 60)
    vtrem.dyn([(s.at(k0 + 2), 40), (s.at(k0 + 6), 120)])
    put(horn, s, k0 + 2, WU['A1'], Fd[3], vel=100); put(trp, s, k0 + 4, WU['A2'], Scale('F', 'mixolydian', 4), vel=104)
    put(suo, s, k0 + 4, slides(WU['cell'], 2), Fd[4], vel=100) if False else None
    for b in range(k0 + 2, k0 + 6):
        taiko(tk, s, b, 'march' if b < k0 + 4 else 'gallop', 90 + 3 * (b - k0))
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 88); cb.add(s.at(b, 2), 2, r_, 88)
    bassline(bass, s, k0 + 2, k0 + 6, 'drive16', vel=94)
    riff(gm, s, k0 + 4, k0 + 6, ['XxxXxxXxXxxXxxXx'], 41, 'r', vel=90)
    pads(pad, s, k0, k0 + 6, 41, 65, 3, vel=66); pad.dyn([(s.at(k0), 60), (s.at(k0 + 6), 118)])
    kit.roll(s.at(k0 + 4), s.at(k0 + 5), D['S'], 60, 100, 0.25); kit.roll(s.at(k0 + 5), s.at(k0 + 6), D['S'], 80, 118, 0.125)
    drum(kit, s, k0 + 2, 'doom2', 90); drum(kit, s, k0 + 3, 'doom2', 94)
    tmp.roll(s.at(k0 + 2), s.at(k0 + 6), 29, 50, 118, 0.125)
    tg.roll(s.at(k0 + 2), s.at(k0 + 6), 60, 40, 112, 0.25)
    rv.add(s.at(k0 + 2), 16, 60, 80)
    crackle(k0, k0 + 6, 60, 80)
    for b in range(k0 + 2, k0 + 6):
        gliss(guz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 48, 10 + (b - k0), 0.0625, True, 50, 100, 0.8)
    # calm
    for q in (53, 60, 65):
        cch.add(s.at(k0), 8, q, 60)
    cch.dyn([(s.at(k0), 50), (s.at(k0 + 2), 80), (s.at(k0 + 6), 110)])
    chain(cchn, s, k0, k0 + 2, 0.25, 41, vel=52); chain(cchn, s, k0 + 2, k0 + 6, 1 / 6, 41, vel=54)
    chain(cchp, s, k0 + 2, k0 + 6, 1 / 6, 53, vel=50, dur=0.12)
    put(cxi, s, k0 + 2, WU['A1'], Fd[4], vel=76); put(cdz, s, k0 + 4, WU['A2'], Scale('F', 'mixolydian', 4), vel=84)
    calm_bed(k0 + 2, k0 + 6, pv=60, arp=0.25, av=52, pz=None, tkp='march', tkv=70, wbp='xxxxxxxxxxxxxxxx', wbv=44)
    for q in (53, 60, 65):
        cvt.add(s.at(k0 + 2), 16, q + 12, 56)
    cvt.dyn([(s.at(k0 + 2), 40), (s.at(k0 + 6), 120)])
    for b in range(k0 + 2, k0 + 6):
        tremchord(cpp, b, 62 + 3 * (b - k0))
        gliss(cgz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 48, 11, 0.0625, True, 40, 95, 0.8)

    # ================================================================== 6 INFERNO (54-70)  D in full, Wu motif and Lu Xun's theme against it, chain: sextuplets
    n0 = 54
    put(trp, s, n0, D1, Fa[4], vel=110); put(vn1, s, n0, D1, Fa[4], vel=100); put(horn, s, n0, D1, Fa[3], vel=104)
    put(trb, s, n0, D1, Fa[3], vel=104); put(tub, s, n0, D1, Fa[2], vel=102)
    put(trp, s, n0 + 8, D1, Fa[4], vel=112); put(vn1, s, n0 + 8, D1, Fa[5], vel=104); put(pic, s, n0 + 8, D1, Fa[5], vel=90)
    put(horn, s, n0 + 8, D1, Fa[3], vel=106); put(trb, s, n0 + 8, D1, Fa[3], vel=106); put(tub, s, n0 + 8, D1, Fa[2], vel=104)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(n0), t1=s.at(n0 + 16))
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(n0), t1=s.at(n0 + 16))
    put(suo, s, n0, slides(WU['A1'], 2), Fd[4], vel=96); put(suo, s, n0 + 4, slides(WU['A1'], 2), seq_scale := Fd[4], vel=96, steps=2) if False else None
    put(suo, s, n0 + 4, slides(WU['cell'] + ' ' + seq(WU['cell'], 2) + ' ' + seq(WU['cell'], 4) + ' ' + seq(WU['cell'], 2), 2), Fd[4], vel=98)
    put(suo, s, n0 + 8, slides(WU['A1'], 2), Fd[5], vel=98)
    put(erh, s, n0, slides(LX, 2), Fd[5], vel=94); put(erh, s, n0 + 8, slides(E9, 2), Fa[5], vel=94)
    put(dzi, s, n0 + 12, trills(WU['A1'], 1.2), Fd[5], vel=94) if False else None
    chain(cpipa, s, n0, n0 + 16, 1 / 6, 53, vel=64)
    chain(charp, s, n0, n0 + 16, 1 / 6, 41, vel=56)
    chain(cvn_, s, n0, n0 + 16, 0.25, 65, vel=62)
    ostinato(vco, s, n0, n0 + 16, ['X.xX.xX.X.xX.xXx', 'XxxXxxX.XxxXxxXx'], 36, 55, 'fifth', vel=78)
    ostinato(vao, s, n0, n0 + 16, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=72)
    ostinato(vn2o, s, n0 + 8, n0 + 16, ['XxxXxxXxXxxXxxXx'], 55, 76, 'fifth', vel=68)
    bassline(bass, s, n0, n0 + 8, 'gallop', vel=100); bassline(bass, s, n0 + 8, n0 + 16, 'drive16', vel=98)
    bassline(tub, s, n0, n0 + 16, 'half', lo=28, hi=50, vel=60) if False else None
    for b in range(n0, n0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 92); cb.add(s.at(b, 2), 2, r_, 88)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 86)
        taiko(tk, s, b, 'gallop' if b < n0 + 8 else 'drive', 98)
        drum(kit, s, b, 'gallop' if b < n0 + 8 else 'dbl', 102)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    riff(gm, s, n0, n0 + 8, ['X..xX..xX..xX.xx', 'X..xX..xX..xXxxx'], 41, 'r', vel=94)
    riff(gm, s, n0 + 8, n0 + 16, ['XxxXxxXxXxxXxxXx'], 41, 'r', vel=96)
    riff(gd, s, n0, n0 + 16, ['X.......X.......', 'X...X...X...X...'], 41, '5', vel=94, sus=True)
    riff(gd2, s, n0, n0 + 16, ['X.......X.......', 'X...X...X...X...'], 41, '5', vel=94, sus=True)
    pads(pad, s, n0, n0 + 16, 41, 65, 3, vel=74)
    for t0_, t1_, c in segs(s, n0, n0 + 16):
        for q in c.tones_in(48, 70)[:3]:
            choir.add(t0_, t1_ - t0_, q, 86)
    ostinato(chlo, s, n0, n0 + 16, ['X...x...X...x...'], 41, 64, 'root', vel=94, dur=0.5)
    for b in (n0 + 3, n0 + 7, n0 + 11, n0 + 14):
        fill(kit, s, b, 'tom', beat=2.0, vel=108)
    for b in (n0, n0 + 4, n0 + 8, n0 + 12):
        kit.add(s.at(b), 3, D['CR'], 116)
    tmp.roll(s.at(n0 + 7, 2), s.at(n0 + 8), 29, 60, 112, 0.125)
    for b in (n0, n0 + 8):
        for q in (41, 48, 53, 56):
            bst.add(s.at(b), 1.5, q + 12, 112)
    for b in (n0 + 3, n0 + 7, n0 + 11, n0 + 15):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 13, 0.125, True, 55, 104, 0.85)
    oh.add(s.at(n0), 1.0, 29, 118); oh.add(s.at(n0), 1.0, 41, 118); oh.add(s.at(n0), 1.0, 48, 118)
    crackle(n0, n0 + 16, 74, 90)
    rv.add(s.at(n0 + 12), 16, 60, 80)
    # calm
    put(ceh, s, n0, slides(D1, 2), Fa[4], vel=86); put(cvl, s, n0, D1, Fa[4], vel=80); put(cdz, s, n0 + 8, trills(D1, 1.8), Fa[5], vel=76)
    put(chn, s, n0, D1, Fa[3], vel=72)
    put(ccn, s, n0, slides(LX, 2), Fd[5], vel=72); put(ccn, s, n0 + 8, slides(E9, 2), Fa[5], vel=74)
    put(cxi, s, n0, WU['A1'], Fd[4], vel=72)
    chain(cchn, s, n0, n0 + 16, 1 / 6, 41, vel=58)
    chain(cchp, s, n0, n0 + 16, 0.25, 53, vel=54, dur=0.15)
    calm_bed(n0, n0 + 16, pv=66, arp=0.5, av=56, pz=None, tkp='drive', tkv=80, wbp='xxxxxxxxxxxxxxxx', wbv=48)
    for t0_, t1_, c in segs(s, n0, n0 + 16):
        for q in c.tones_in(48, 70)[:3]:
            cch.add(t0_, t1_ - t0_, q, 66)
    for b in (n0 + 3, n0 + 7, n0 + 11, n0 + 15):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 13, 0.125, True, 50, 98, 0.85)
    bells.add(s.at(n0), 4, 77, 62); bells.add(s.at(n0 + 8), 4, 77, 64)

    # ================================================================== 7 FINAL (70-82)  F major: D in the major, the Wu motif in the major, tremolo chain
    f0 = 70
    put(trp, s, f0, D1_MAJ, Fi[4], vel=114); put(vn1, s, f0, D1_MAJ, Fi[5], vel=108); put(horn, s, f0, D1_MAJ, Fi[3], vel=108)
    put(pic, s, f0, D1_MAJ, Fi[5], vel=92); put(trb, s, f0, D1_MAJ, Fi[3], vel=104); put(tub, s, f0, D1_MAJ, Fi[2], vel=104)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 12))
    put(suo, s, f0, slides(WU['A1'] + ' ' + WU['A2'], 2), Fi[4], vel=100)
    put(suo, s, f0 + 4, slides(WU['B'], 2), Fi[4], vel=100) if False else None
    put(erh, s, f0, slides(WU['B'] + ' ' + WU['B'], 2), Fi[5], vel=96) if False else None
    put(erh, s, f0, slides(WU['B'], 2), Fi[4], vel=96); put(erh, s, f0 + 4, slides(WU['B'], 2), Fi[4], vel=98, steps=0) if False else None
    put(dzi, s, f0 + 4, trills(WU['A2'], 1.0), Fi[5], vel=96)
    put(trp, s, f0 + 8, CODA, Fi[4], vel=116); put(vn1, s, f0 + 8, CODA, Fi[5], vel=110); put(horn, s, f0 + 8, CODA, Fi[3], vel=112)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 12))
    for q in (53, 60, 65, 69):
        pip.line(s.at(f0), '[%s,%s]%%/4' % (name_of(q), name_of(q + 7)), vel=86) if False else None
    for b in range(f0, f0 + 11):
        tremchord(pip, b, 80, (2, 2), 53, 69)
    chain(charp, s, f0, f0 + 11, 0.125, 41, vel=60, dur=0.12)
    chain(cvn_, s, f0, f0 + 11, 0.25, 65, vel=64)
    ostinato(vco, s, f0, f0 + 11, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=80)
    ostinato(vao, s, f0, f0 + 11, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=74)
    bassline(bass, s, f0, f0 + 8, 'pump8', lo=28, vel=100); bassline(bass, s, f0 + 8, f0 + 11, 'half', lo=28, vel=100)
    for b in range(f0, f0 + 12):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 94); cb.add(s.at(b, 2), 2, r_, 90)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 88)
    riff(gm, s, f0, f0 + 8, ['XxxXxxXxXxxXxxXx'], 41, 'r', vel=96)
    riff(gd, s, f0, f0 + 11, ['X.......X.......', 'X...............'], 41, '5', vel=94, sus=True)
    riff(gd2, s, f0, f0 + 11, ['X.......X.......', 'X...............'], 41, '5', vel=94, sus=True)
    pads(pad, s, f0, f0 + 12, 41, 69, 3, vel=76)
    for t0_, t1_, c in segs(s, f0, f0 + 12):
        for q in c.tones_in(48, 72)[:4]:
            choir.add(t0_, t1_ - t0_, q, 92)
    ostinato(chlo, s, f0, f0 + 8, ['X...x...X...x...'], 41, 64, 'root', vel=94, dur=0.5)
    for b in range(f0, f0 + 11):
        drum(kit, s, b, 'half' if b < f0 + 4 else 'charge', 106)
        taiko(tk, s, b, 'epic' if b < f0 + 4 else 'drive', 102)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    for b in (f0 + 3, f0 + 7, f0 + 10):
        fill(kit, s, b, 'tom', beat=2.0, vel=108)
    for b in (f0, f0 + 4, f0 + 8, f0 + 10):
        kit.add(s.at(b), 3, D['CR'], 118)
    kit.add(s.at(f0 + 11), 4, D['CR'], 120)
    tmp.roll(s.at(f0 + 10), s.at(f0 + 11), 29, 60, 118, 0.125)
    for b in (f0, f0 + 8, f0 + 11):
        for q in (41, 48, 53, 57, 60):
            bst.add(s.at(b), 3.5 if b == f0 + 11 else 1.5, q + 12 if q < 45 else q, 114)
    for b in (f0 + 3, f0 + 7):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 14, 0.125, True, 55, 104, 0.85)
    oh.add(s.at(f0), 1.5, 29, 120); oh.add(s.at(f0), 1.5, 41, 120); oh.add(s.at(f0), 1.5, 48, 120)
    crackle(f0, f0 + 11, 80, 60)
    # calm
    put(cvl, s, f0, D1_MAJ, Fi[5], vel=78); put(ceh, s, f0, slides(D1_MAJ, 2), Fi[4], vel=84); put(chn, s, f0, D1_MAJ, Fi[3], vel=74)
    put(cdz, s, f0, trills(WU['A1'] + ' ' + WU['A2'], 1.2), Fi[5], vel=76)
    put(ccn, s, f0, slides(WU['B'], 2), Fi[4], vel=72)
    put(ceh, s, f0 + 8, CODA, Fi[4], vel=88)
    chain(cchn, s, f0, f0 + 11, 0.125, 41, vel=54, dur=0.12)
    chain(cchp, s, f0, f0 + 11, 0.25, 53, vel=52, dur=0.15)
    calm_bed(f0, f0 + 12, pv=68, arp=0.5, av=58, pz=None, tkp='epic', tkv=82, wbp='x.x.x.x.x.x.x.x.', wbv=46)
    for t0_, t1_, c in segs(s, f0, f0 + 12):
        for q in c.tones_in(48, 72)[:4]:
            cch.add(t0_, t1_ - t0_, q, 68)
    for b in (f0 + 3, f0 + 7):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 48, 14, 0.125, True, 50, 100, 1.0)
    for b in range(f0, f0 + 11):
        tremchord(cpp, b, 68, (2, 2), 53, 69)
    bells.add(s.at(f0), 8, 77, 64); bells.add(s.at(f0 + 11), 8, 77, 66)

    # ================================================================== 8 ASH (82-92)  F major turns to F minor, embers glow, the quarter-note chain returns, back to the F pedal
    a0 = 82
    put(horn, s, a0 + 1, aug(WU['cell'], 2.0), Fd[3], vel=80); put(horn, s, a0 + 4, WU['A1'], Fd[3], vel=78)
    put(xio, s, a0 + 3, WU['cell'], Fd[4], vel=74); put(xio, s, a0 + 6, seq(WU['cell'], 2), Fd[4], vel=72)
    for b in range(a0, a0 + 8):
        taiko(tk, s, b, 'heart', 96 - 2 * (b - a0)); taiko(ctk, s, b, 'heart', 72)
    pads(pad, s, a0, a0 + 8, 41, 65, 3, vel=78); pad.dyn([(s.at(a0), 100), (s.at(a0 + 8), 70)])
    chain(cpipa, s, a0 + 3, a0 + 8, 1.0, 53, vel=50)
    chain(cchn, s, a0 + 2, a0 + 8, 1.0, 41, vel=50)
    sub.add(s.at(a0 + 4), 16, 29, 72); cb.add(s.at(a0 + 4), 16, 29, 76)
    vctrem.add(s.at(a0 + 4), 16, 41, 60); vctrem.dyn([(s.at(a0 + 4), 40), (s.at(a0 + 8), 100)])
    for q in (41, 48):
        chlo.add(s.at(a0 + 2), 24, q, 54)
    chlo.dyn([(s.at(a0 + 2), 90), (s.at(a0 + 8), 50)])
    for b in range(a0, a0 + 4):
        drum(kit, s, b, 'ash', 70 - 8 * (b - a0))
    crackle(a0, a0 + 8, 56, 34)
    bells.add(s.at(a0), 8, 65, 58); bells.add(s.at(a0 + 5), 4, 72, 52)
    rv.add(s.at(a0 + 6), 8, 60, 60)
    fill(kit, s, a0 + 7, 'snare8', beat=2.0, vel=70)
    put(cxi, s, a0 + 3, WU['cell'], Fd[4], vel=70); put(cdz, s, a0 + 6, seq(WU['cell'], 2), Fd[4], vel=66)
    calm_bed(a0 + 1, a0 + 8, pv=58, arp=0.5, av=50, pz=None, tkp=None, wbp='x.......x.......', wbv=44)
    pads(cvn, s, a0, a0 + 1, 53, 76, 3, 58); pads(cva, s, a0, a0 + 1, 48, 66, 2, 58); pads(cvc, s, a0, a0 + 1, 38, 57, 2, 60)
    for q in (53, 60, 65):
        cch.add(s.at(a0), 8, q, 52)

    # ------------------------------------------------------------------ calm bass/sub/air, drop-outs, hits, vibrato, macros
    for t0_, t1_, c in segs(s, 8, 90):
        cba.add(t0_, t1_ - t0_ - 0.1, _root(c, 28), 78)
        csub.add(t0_, t1_ - t0_ - 0.1, _root(c, 24), 74)
    for b in range(0, 90):
        n_ = int(s.bar_len(b) * 2)
        for i in range(n_):
            if (i % 2 == 1) or b >= 36:
                cshm.add(s.at(b, i * 0.5), 0.2, 54, (30 if b < 36 or b >= 82 else 44) + (8 if i % 4 == 2 else 0))
    cut(s, 47, 3.0, 48, 0.0, keep=('taiko_low', 'taiko_soft'))
    cut(s, 53, 2.5, 54, 0.0)
    cut(s, 61, 3.0, 62, 0.0, keep=('kit',))
    cut(s, 69, 3.0, 70, 0.0)
    kit.add(s.at(54), 3, D['CR'], 122); kit.add(s.at(62), 3, D['CR'], 118); kit.add(s.at(70), 3, D['CR'], 122)
    oh.add(s.at(62), 1.0, 29, 118); oh.add(s.at(62), 1.0, 41, 118); oh.add(s.at(62), 1.0, 48, 118)
    for p_ in (erh, ceh, ccn, cvl, cel):
        p_.auto_vib(1.2, 64)
    for p_ in (horn, trp, xio, cxi, cdz, dzi, suo, chn, pic):
        p_.auto_vib(2.0, 40, delay=0.6)
    for p_ in (trp, horn, vn1, vn2, hsec, erh, suo, pic, trb, ceh, cdz, cvl, cxi, ccn, chn, dzi, xio, tub):
        arches(s, p_)
    s.set_macro('int', [(0, .60), (7.5, .70), (8, .78), (15.5, .84), (16, .88), (23.5, .92), (24, .64), (35.5, .70), (36, .92), (47.5, .98),
                        (48, .66), (50, .70), (53.5, 1.0), (54, .96), (69.5, 1.0), (70, 1.0), (81.5, 1.0), (82, .90), (89, .68), (90, .60)])
    s.set_macro('calm', [(0, .58), (7.5, .68), (8, .74), (15.5, .80), (16, .84), (23.5, .88), (24, .62), (35.5, .68), (36, .86), (47.5, .92),
                         (48, .64), (50, .68), (53.5, .96), (54, .92), (69.5, .94), (70, 1.0), (81.5, 1.0), (82, .88), (89, .66), (90, .58)])
    fit_range(s)
    for _ in range(2):
        declash(s, 'int', ('pad_str', 'choir_aah', 'choir_chant', 'gtr_dist', 'gtr_dist2', 'gtr_mute', 'lead_hornsec', 'lead_vn2', 'bells', 'brass_stab', 'brass_low_stab',
                           'lead_tuba', 'guzheng_i', 'pipa_i', 'vn_trem', 'vc_trem', 'solo_cello'))
        declash(s, 'calm', ('pad_vn_c', 'pad_va_c', 'pad_vc_c', 'choir_ooh_c', 'harp_c', 'guzheng_c', 'pipa_c', 'bells', 'vn_trem_c', 'cb_pizz_c', 'xiao_c', 'horn_soft'))
    s.parts = type(s.parts)((k, v) for k, v in s.parts.items() if v.notes)
    s.notes['form'] = ("embers 0-8 (F pedal, bell, heartbeat drum, Wu cell; chain = quarter notes) | doom 8-24 (theme D in low brass, guitars + trumpet/violins + erhu counter in the second "
                       "statement; chain = 8ths) | luxun 24-36 (quiet part: Lu Xun's cunning theme on erhu over pizzicato, cello counter; chain = triplets) | chain_c 36-48 "
                       "(D in trumpets+horns, guitar chain in 16ths, LX fragments on erhu, accel 92-100) | bridge 48-54 (wall of fire: choir and one ticking link, then sextuplet build, GP) | "
                       "inferno 54-70 (D in full, Wu motif on suona, LX/E9 on erhu, chain = sextuplets, 104 bpm) | final 70-82 (F major: D in the major, Wu A1/A2/B in the major, "
                       "tremolo chain, coda with minor iv) | ash 82-92 (F->Fm, embers, quarter-note chain returns, back to the F pedal, 104->88)")
    s.notes['development'] = ("chain of fire accelerates by section: 1 beat (embers) -> 1/2 (doom) -> 1/3 (luxun) -> 1/4 (chain_c) -> 1/6 (bridge, inferno) -> 1/8 + tremolo (final) -> 1 beat (ash); "
                              "tempo 88->92->100->104; theme D: statement 1 low brass (8), statement 2 with guitars/trumpet/violins (16), trumpets+horns (36), full (54, 62), F major (70); "
                              "countermelodies: erhu E9 against D (16, 62), LX fragments against D (36, 44, 54), Wu A1 on suona against D (12, 54); "
                              "mode: F aeolian -> F dorian (Lu Xun, 24-35) -> F mixolydian (Wu A2, 4, 40) -> F major (70) -> F minor (83); "
                              "sequence: Wu cell on 0,2,4,2 (58-61); pedal F (0-7), dominant pedal C (48-53); modal mixture Db/Bb/Eb/C7, minor iv in the major coda; "
                              "drop-outs at 47, 53, 61, 69; hit-and-silence before inferno and final")
    return s

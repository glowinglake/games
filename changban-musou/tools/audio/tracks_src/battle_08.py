"""battle_08  DINGJUN, 219. A mountain; the veteran Huang Zhong's ambush from the heights.  A ionian / lydian, 112 bpm (100-138), 4/4 with an 8-bar 5/4 'volley' section.
Shu motif.  Themes: H 'the old general' (noble solo horn), V 'volley' (5/4 pentatonic), R 'avalanche' (descending cascades), Shu motif in diminution (archery) and as counter-line.
See s.notes['form'] and s.notes['development']."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

SH = motifs.SHU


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
                pp = nr - 1 if nr >= r else nr + 1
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


# ====================================================================== theme material (scale degrees of A ionian unless noted)
H_ = "1/2 5/1.5 1'/.5  7/2 6/1 5/1  3/2 6/1 3/1  2/1.5 3/.5 5/2  4/2 6/1 1'/1  1'/1.5 7/.5 5/1 3/1  2'/2 1'/1 7/1  1'/4"          # the old general, 8 bars
H2_ = H_.replace("4/2 6/1 1'/1", "#4/2 6/1 1'/1")                                                                               # lydian colour in the answer
E_C = "3/4  7/4  6/2 5/2  7/4  #4/2 6/2  3/2 5/2  7/2 5/2  1'/4"                                                               # erhu counter to H2
R1 = ("5'/.5 4'/.5 3'/.5 2'/.5 1'/1 5/1  7'/.5 6'/.5 5'/.5 4'/.5 3'/1 7/1  6'/.5 5'/.5 4'/.5 3'/.5 2'/1 6/1  4'/.5 3'/.5 2'/.5 1'/1.5 4/1")  # avalanche cascades A E F#m D
R_BAR = R1.split('  ')                                                                                                           # one cascade per bar: A, E, F#m, D
V1 = "6/1.5 5/.5 3/1  5/1 6/1  1'/1.5 6/.5 5/1  3/1 5/1  3'/1.5 1'/.5 6/1  5/1 3/1  2'/1 3'/.5 2'/.5 1'/1  7/1 5/1"                # volley theme, 5/4 bars (3+2)
V2 = "7/1.5 6/.5 4/1  6/1 7/1  2'/1.5 7/.5 6/1  4/1 6/1  4'/1.5 2'/.5 1'/1  6/1 4/1  3'/1 4'/.5 3'/.5 2'/1  7/1 5/1"
ARCH_DIM = [aug(SH['A1'], .5), aug(SH['A2'], .5), aug(SH['B'], .5)]                                                             # Shu motif in diminution


def build():
    s = Score('battle_08', 'A ionian', 112, title='Dingjun: the old general on the heights', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 'shu', 2, True, 'hall', -7.0, 7.0
    plan = [('dusk', 8), ('stillness', 8), ('archery', 16), ('general', 16), ('signal', 6), ('avalanche', 20), ('final', 12), ('echo', 8)]
    for n_, b_ in plan:
        s.section(n_, b_)
    s.set_meters([4] * 24 + [5] * 8 + [4] * 62)
    Ai = {o: Scale('A', 'ionian', o) for o in (2, 3, 4, 5)}
    Ci = {o: Scale('C', 'ionian', o) for o in (2, 3, 4, 5)}
    Aa = {o: Scale('A', 'aeolian', o) for o in (2, 3, 4)}
    s.allowed_pcs = Ai[4].pcs() | Ci[4].pcs() | {3, 8}

    # ------------------------------------------------------------------ harmony
    h = s.harmony
    h.add(0, ['Asus2', 'Asus2', 'Aadd9', 'Asus2', 'Amaj7', 'Asus2', 'B', 'E'])                                          # dusk: A pedal, lydian II
    h.add(8, ['F#m7', 'Dmaj7', 'Amaj7', 'E', 'F#m7', 'Dmaj7', 'B7', [(0, 'Esus4'), (3, 'E')]])                        # stillness
    h.add(16, ['A', 'F#m/A', 'A', 'F#m7/A', 'D/A', 'A', 'E/A', 'Esus4'])                                              # archery 4/4 over an A pedal
    h.add(24, ['F#m', 'D', 'A', 'E', 'E7', 'Bm', 'D', [(0, 'F#m'), (3, 'E')]])                                        # archery 5/4
    h.add(32, ['A', 'Amaj7', 'F#m', 'E', 'D', 'A/C#', 'E', 'A'])                                                      # general, statement 1
    h.add(40, ['A', 'Amaj7', 'F#m7', 'E', 'B7', 'A/C#', 'E', 'A'])                                                    # statement 2 (lydian II7)
    h.add(48, ['Esus4', 'E', 'Esus4', 'E', 'Esus4', 'E'])                                                             # signal: dominant pedal
    h.add(54, ['A', 'E', 'F#m', 'Dadd9', 'A', 'E', 'F#m', 'Dadd9', 'Esus4', 'E'])                                     # avalanche 1
    h.add(64, ['A', 'Amaj7', 'F#m', 'E', 'D', 'A/C#', 'E', 'A', 'D', 'E'])                                            # avalanche 2 (general's theme)
    h.add(74, ['C', 'Cmaj7', 'Am', 'G', 'F', 'C/E', 'G', 'C', 'F', 'Fm', 'C/G', 'C'])                                 # final: C major
    h.add(86, ['C', 'Am', 'F', 'Am/E', 'Dm7', 'Am', 'E', [(0, 'E'), (2, 'Esus4')]])                                   # echo: back to A

    # ------------------------------------------------------------------ tempo
    s.tempo.ramp(s.at(22), s.at(24), 112, 120)
    s.tempo.ramp(s.at(31), s.at(32), 120, 100)
    s.tempo.ramp(s.at(48), s.at(53, 2), 100, 130)
    s.tempo.set(s.at(54), 130)
    s.tempo.ramp(s.at(70), s.at(74), 130, 134)
    s.tempo.set(s.at(74), 134)
    s.tempo.ramp(s.at(82), s.at(86), 134, 118)
    s.tempo.set(s.at(86), 118)
    s.tempo.ramp(s.at(88), s.at(94), 118, 112)

    # ------------------------------------------------------------------ parts
    I_ = lambda name, inst, **kw: s.part(name, inst, 'int', **kw)
    Cp = lambda name, inst, **kw: s.part(name, inst, 'calm', **kw)
    Bo = lambda name, inst, **kw: s.part(name, inst, 'both', **kw)
    cb, bass, sub = I_('cb_low', 'cb_fast', gain=4), I_('bass_pick', 'bass_pick', gain=8), I_('bass_syn', 'bass_syn', gain=5)
    tuba = I_('tuba_bass', 'tuba', gain=5)
    pad, choir = I_('pad_str', 'str_ens'), I_('choir_aah', 'choir')
    gm, gd, gd2 = I_('gtr_mute', 'gtr_mute', gain=-1), I_('gtr_dist', 'gtr_dist', gain=-9), I_('gtr_dist2', 'gtr_dist2', gain=-9)
    vao, vco, vn2o, vsp = I_('va_ost', 'va_fast'), I_('vc_ost', 'vc_fast'), I_('vn2_ost', 'vn2_fast'), I_('vn_spic', 'vn1_fast')
    vtrem, vctrem = I_('vn_trem', 'vn_trem'), I_('vc_trem', 'vc_trem')
    bst, bstl = I_('brass_stab', 'brass'), I_('brass_low_stab', 'brass_low')
    horn, hecho, hsec, trp = I_('lead_horn', 'horn_solo'), I_('horn_echo', 'horn2'), I_('lead_hornsec', 'horn'), I_('lead_trumpet', 'trumpet', gain=-2)
    vn1, vn2, pic = I_('lead_vn1', 'vn1', gain=-2), I_('lead_vn2', 'vn2'), I_('lead_piccolo', 'piccolo', gain=-4)
    trb, cva = I_('counter_trombone', 'trombone'), I_('counter_viola', 'va')
    erh, suo, pip, guz = I_('lead_erhu', 'erhu', gain=-3), I_('lead_suona', 'suona', gain=-4), I_('pipa_i', 'pipa'), I_('guzheng_i', 'guzheng')
    dzi, xio = I_('lead_dizi', 'dizi', gain=-2), I_('lead_xiao', 'xiao')
    cel = I_('solo_cello', 'cello_solo')
    kit, tk, tg, tmp, rv = I_('kit', 'kit_power'), I_('taiko_low', 'taiko', gain=0), I_('tanggu', 'tanggu'), I_('timp', 'timp'), I_('riser', 'revcym')
    oh = I_('orch_hit', 'orch_hit')
    cxi, ceh, cdz = Cp('xiao_c', 'xiao'), Cp('lead_erhu_c', 'erhu', gain=-5), Cp('lead_dizi_c', 'dizi', gain=-4)
    ccn, cvl = Cp('counter_erhu_c', 'erhu_v', gain=-2), Cp('lead_violin_c', 'violin_solo')
    cgz, chp, cpp = Cp('guzheng_c', 'guzheng', gain=2), Cp('harp_c', 'harp', gain=3), Cp('pipa_c', 'pipa')
    cvn, cva, cvc = Cp('pad_vn_c', 'vn1'), Cp('pad_va_c', 'va'), Cp('pad_vc_c', 'vc', gain=4)
    cch, cpz, cbp = Cp('choir_ooh_c', 'choir_ooh'), Cp('vn_pizz_c', 'vn_pizz', gain=3), Cp('cb_pizz_c', 'cb_pizz', gain=6)
    ctk, cvt, chn = Cp('taiko_soft', 'taiko', gain=-3), Cp('vn_trem_c', 'vn_trem'), Cp('horn_soft', 'horn_solo')
    chs = Cp('horn_echo_c', 'horn2')
    cba = Cp('cb_arco_c', 'cb', gain=4)
    csub, cshm = Cp('sub_c', 'bass_syn', gain=3), Cp('shimmer_c', 'kit_power', gain=0)
    bells, wb = Bo('bells', 'bells', gain=3), Bo('woodblock', 'woodblock', gain=2)

    def calm_bed(b0, b1, pv=50, arp=0.25, av=48, pz='x.xxx.xxx.xxx.xx', pzv=46, tkp='beat', tkv=62, wbp='x.xxx.xxx.xxx.xx', wbv=44):
        pads(cvn, s, b0, b1, 59, 76, 3, pv); pads(cva, s, b0, b1, 48, 66, 2, pv); pads(cvc, s, b0, b1, 38, 57, 2, pv + 4)
        for b in range(b0, b1):
            for t0_, t1_, c in segs(s, b, b + 1):
                if arp:
                    chp.arp(t0_, t1_, c, 47, 90, rate=arp, vel=av, pattern='updown')
            for beat, v in ((0, 64), (1.5, 54), (2, 62), (3.5, 52)):
                t = s.at(b, beat)
                cbp.add(t, 0.5, _root(h.at(t + 0.01), 35), v)
            ostinato(cpz, s, b, b + 1, pz, 59, 71, 'fifth', vel=pzv, dur=0.12, acc=8)
            taiko(ctk, s, b, tkp, tkv)
            wb.hits(s.at(b), wbp, 72, 0.25, wbv)

    def strum(p, b, vel, pat=(0, 1, 2, 3), lo=50, hi=66, dur=0.4):
        for beat in pat:
            t = s.at(b, beat)
            tn = h.at(t + 0.01).tones_in(lo, hi)
            for q in (tn[0], tn[-1]):
                p.add(t, dur, q, vel)

    def tremchord(p, b, vel, durs=(2, 2), lo=52, hi=64):
        t = s.at(b)
        for d in durs:
            tn = h.at(t + 0.01).tones_in(lo, hi)
            p.line(t, '[%s,%s]%%/%g' % (name_of(tn[0]), name_of(tn[-1]), d), vel=vel)
            t += d

    TK5 = {38: 'X.....x.....X...x...', 62: '..x...x...x...x...x.'}
    K5 = dict(K='X.....x.....X...x...', S='........x.......X...', H='x.x.x.x.x.x.x.x.x.x.')

    # ================================================================== 1 DUSK (0-8)  A pedal, echoing horns, xiao, distant drums
    cb.add(s.at(0), 32, 33, 84); sub.add(s.at(0), 32, 33, 74)
    vctrem.add(s.at(0), 32, 45, 66); vctrem.dyn([(s.at(0), 40), (s.at(8), 100)])
    put(horn, s, 0, SH['cell'], Ai[3], vel=92); echo(hecho, s, 0, SH['cell'], Ai[3], vel=92)
    put(horn, s, 2, SH['A1'], Ai[3], vel=94); echo(hecho, s, 2, SH['A1'], Ai[3], vel=94, delays=((4.0, -24), (8.0, -36)))
    put(horn, s, 6, SH['A2'], Ai[3], vel=96); echo(hecho, s, 6, SH['A2'], Ai[3], vel=96, delays=((4.0, -24), (8.0, -36)))
    put(xio, s, 1, seq(SH['cell'], 2), Ai[4], vel=84)
    put(xio, s, 4, SH['A2'], Ai[4], vel=84)
    tmp.add(s.at(4), 3, 33, 84); tmp.add(s.at(6), 3, 33, 90)
    for b in range(2, 8):
        taiko(tk, s, b, 'heart', 86 + 2 * b)
        wb.hits(s.at(b), 'x...............' if b < 5 else 'x.......x.......', 72, 0.25, 46)
    for b in (4, 5, 6, 7):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 70)
        pip.add(s.at(b, 1), 0.6, tn[-1], 62); pip.add(s.at(b, 3), 0.6, tn[0], 56)
    gliss(guz, s.at(6, 2), h.at(s.at(6, 2) + 0.01), 52, 10, 0.25, True, 40, 80, 0.85)
    for b in (0, 4):
        bells.add(s.at(b), 4, 69 if b == 0 else 76, 56)
    pads(pad, s, 0, 8, 47, 69, 3, vel=76); pad.dyn([(s.at(0), 55), (s.at(7), 100), (s.at(8), 90)])
    rv.add(s.at(6), 8, 60, 66)
    fill(kit, s, 7, 'snare', beat=2.0, vel=80)
    put(cxi, s, 0, SH['cell'], Ai[4], vel=76); put(cxi, s, 2, SH['A1'], Ai[4], vel=78); put(cxi, s, 6, SH['A2'], Ai[4], vel=80)
    put(cdz, s, 1, seq(SH['cell'], 2), Ai[4], vel=70); put(cdz, s, 4, SH['A2'], Ai[4], vel=74)
    echo(chs, s, 0, SH['cell'], Ai[3], vel=70)
    calm_bed(0, 8, pv=60, arp=0.5, av=54, pz='x.x.x.x.x.x.x.x.', pzv=48, tkp='heart', tkv=66, wbp='x...............', wbv=1)
    for q in (57, 61, 64):
        cch.add(s.at(4), 16, q, 54)
    cch.dyn([(s.at(4), 40), (s.at(8), 100)])
    for p_ in (cvn, cva, cvc):
        p_.dyn([(s.at(0), 55), (s.at(7), 95), (s.at(8), 85)])

    # ================================================================== 2 STILLNESS (8-16)  the Shu motif in dialogue, ticking, tension grows
    q0 = 8
    put(dzi, s, q0, SH['A1'], Ai[4], vel=84); put(erh, s, q0 + 2, SH['A2'], Ai[4], vel=84)
    put(dzi, s, q0 + 4, frag(SH['B'], 8), Ai[4], vel=86); put(erh, s, q0 + 6, frag(SH['B'], 8, 8), Ai[4], vel=88)
    put(horn, s, q0 + 4, "1/4", Ai[3], vel=80, steps=0) if False else None
    put(horn, s, q0 + 6, SH['cell'], Ai[3], vel=92); echo(hecho, s, q0 + 6, SH['cell'], Ai[3], vel=92, beat=0)
    put(trb, s, q0, "1/8 6,/8", Ai[2], vel=64)
    for b in range(q0, q0 + 8):
        taiko(tk, s, b, 'beat', 80 + b - q0)
        ostinato(vn2o, s, b, b + 1, 'x...x...x...x...' if b < q0 + 4 else 'x.x.x.x.x.x.x.x.', 59, 71, 'fifth', vel=52 + 2 * (b - q0), dur=0.12, acc=8)
        wb.hits(s.at(b), 'x.x.x.x.x.x.x.x.', 72, 0.25, 48)
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 78); cb.add(s.at(b, 2), 2, r_, 70)
    pads(pad, s, q0, q0 + 8, 47, 69, 3, vel=70); pad.dyn([(s.at(q0), 70), (s.at(q0 + 8), 108)])
    for t0_, t1_, c in segs(s, q0 + 4, q0 + 8):
        for q in c.tones_in(40, 62)[:2]:
            choir.add(t0_, t1_ - t0_, q, 64)
    choir.dyn([(s.at(q0 + 4), 60), (s.at(q0 + 8), 100)])
    tmp.roll(s.at(q0 + 6), s.at(q0 + 8), 33, 40, 100, 0.125)
    for b in (q0 + 2, q0 + 5):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 70)
        pip.add(s.at(b, 1), 0.6, tn[-1], 62); pip.add(s.at(b, 3), 0.6, tn[1], 56)
    gliss(guz, s.at(q0 + 7, 2), h.at(s.at(q0 + 7, 2) + 0.01), 50, 12, 0.125, True, 45, 95, 0.85)
    fill(kit, s, q0 + 7, 'snare', beat=1.0, vel=84)
    rv.add(s.at(q0 + 5), 12, 60, 70)
    bells.add(s.at(q0), 4, 76, 58); bells.add(s.at(q0 + 4), 4, 69, 58)
    put(cdz, s, q0, SH['A1'], Ai[4], vel=76); put(ceh, s, q0 + 2, SH['A2'], Ai[4], vel=76)
    put(cdz, s, q0 + 4, frag(SH['B'], 8), Ai[4], vel=78); put(ceh, s, q0 + 6, frag(SH['B'], 8, 8), Ai[4], vel=80)
    put(cxi, s, q0 + 6, SH['cell'], Ai[4], vel=76); echo(chs, s, q0 + 6, SH['cell'], Ai[3], vel=70)
    calm_bed(q0, q0 + 8, pv=58, arp=0.5, av=52, pz='x...x...x...x...', pzv=48, tkp='beat', tkv=70, wbp='x.x.x.x.x.x.x.x.', wbv=44)
    for q in (57, 61, 64):
        cch.add(s.at(q0 + 4), 16, q, 56)
    cvt.add(s.at(q0 + 6), 8, 69, 56); cvt.dyn([(s.at(q0 + 6), 40), (s.at(q0 + 8), 100)])

    # ================================================================== 3 ARCHERY (16-32)  4/4: the Shu motif in diminution over an A pedal, pipa/guzheng arrows; 5/4: the volley theme
    a0 = 16
    dim = ARCH_DIM
    put(dzi, s, a0, dim[0], Ai[4], vel=94); put(dzi, s, a0 + 1, dim[1], Ai[4], vel=94); put(dzi, s, a0 + 2, trills(dim[2], 0.9), Ai[4], vel=96)
    put(erh, s, a0 + 4, slides(dim[0], 2), Ai[4], vel=94); put(dzi, s, a0 + 5, dim[1], Ai[4], vel=94)
    put(suo, s, a0 + 6, slides(dim[2], 2), Ai[4], vel=96)
    put(erh, s, a0, "1/4 3/4 5/4 3/4  6/4 5/4 3/4 2/4", Ai[4], vel=80, steps=0) if False else None
    put(trb, s, a0 + 4, aug(SH['A1'], 2.0), Ai[3], vel=82) if False else None
    put(cva, s, a0 + 4, aug(SH['A1'], 2.0), Ai[3], vel=84)
    ostinato(vsp, s, a0, a0 + 8, ['x.xxx.xxx.xxx.xx'], 57, 76, 'zig', vel=70, dur=0.14, acc=12)
    ostinato(vao, s, a0 + 4, a0 + 8, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=64)
    for b in range(a0, a0 + 8):
        c = h.at(s.at(b) + 0.01)
        strum(pip, b, 74, (0, 1, 2), 52, 66)
        gliss(pip, s.at(b, 3), c, 57, 9, 0.125, True, 55, 100, 0.5)
        gliss(guz, s.at(b, 2.5), c, 52 + 12 * (b % 2), 11, 0.125, b % 3 == 0, 55, 96, 0.85)
        tg.hits(s.at(b), 'x.xo.xx.x.xo.xxx', 60, 0.25, 62 if b < a0 + 4 else 70)
        taiko(tk, s, b, 'march', 84)
        drum(kit, s, b, None, 86, rows=dict(K='X.......X.......', S='............X...', H='xxxxxxxxxxxxxxxx'))
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, 33, 80); cb.add(s.at(b, 2), 2, 33, 74)
    bassline(bass, s, a0, a0 + 4, 'half', vel=86); bassline(bass, s, a0 + 4, a0 + 8, 'pump8', vel=92)
    pads(pad, s, a0, a0 + 8, 47, 69, 3, vel=64)
    kit.add(s.at(a0), 3, D['CR'], 100); fill(kit, s, a0 + 3, 'tom', beat=3.0, vel=90); fill(kit, s, a0 + 7, 'snare', beat=2.0, vel=100)
    # 5/4 volleys
    v0 = 24
    put(dzi, s, v0, trills(V1, 1.4), Ai[4], vel=90); put(erh, s, v0, slides(V1, 3), Ai[4], vel=92)
    put(dzi, s, v0 + 4, trills(V2, 1.4), Ai[4], vel=94); put(erh, s, v0 + 4, slides(V2, 3), Ai[4], vel=94); put(suo, s, v0 + 4, slides(V2, 3), Ai[4], vel=94)
    put(cva, s, v0, aug(SH['A2'], 2.0), Ai[3], vel=84); put(cva, s, v0 + 4, aug(SH['A1'], 2.0), Ai[3], vel=88)
    ostinato(vsp, s, v0, v0 + 8, ['XxxXxxXxxXxxXxxxXxxx'], 57, 76, 'zig', vel=72, dur=0.14, acc=12)
    ostinato(vao, s, v0, v0 + 8, ['x.xxx.xxx.xxx.xxx.xx'], 48, 66, 'zig', vel=66)
    for b in range(v0, v0 + 8):
        c = h.at(s.at(b) + 0.01)
        tremchord(pip, b, 78 + (4 if b >= v0 + 4 else 0), (3, 2))
        gliss(guz, s.at(b, 3.5), c, 52 + 12 * (b % 2), 11, 0.125, b % 2 == 0, 55, 100, 0.85)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxoXoxo', 60, 0.25, 66)
        for pitch, g in TK5.items():
            tk.hits(s.at(b), g, pitch, 0.25, 92)
        for k_, g in K5.items():
            kit.hits(s.at(b), g, D[k_], 0.25, int(94 * VS.get(k_, 1.0)))
    bassline(bass, s, v0, v0 + 8, 'five', vel=94)
    for b in range(v0, v0 + 8):
        for beat in (0, 3):
            t = s.at(b, beat)
            cb.add(t, 2.5 if beat == 0 else 2, _root(h.at(t + 0.01), 28), 88)
    pads(pad, s, v0, v0 + 8, 47, 69, 3, vel=68)
    riff(gm, s, v0 + 4, v0 + 8, ['X.....x.....X...x...'], 45, 'r', vel=90)
    kit.add(s.at(v0), 3, D['CR'], 108); kit.add(s.at(v0 + 4), 3, D['CR'], 108)
    fill(kit, s, v0 + 3, 'tom', beat=3.0, vel=96); fill(kit, s, v0 + 7, 'snare', beat=2.0, vel=104)
    tmp.roll(s.at(v0 + 6), s.at(v0 + 8), 33, 50, 106, 0.125)
    # calm archery
    put(cdz, s, a0, dim[0], Ai[4], vel=80); put(cdz, s, a0 + 1, dim[1], Ai[4], vel=80); put(cdz, s, a0 + 2, trills(dim[2], 0.9), Ai[4], vel=82)
    put(ceh, s, a0 + 4, slides(dim[0], 2), Ai[4], vel=82); put(cdz, s, a0 + 5, dim[1], Ai[4], vel=82); put(ceh, s, a0 + 6, slides(dim[2], 2), Ai[4], vel=84)
    put(cdz, s, v0, trills(V1, 1.4), Ai[4], vel=82); put(ceh, s, v0, slides(V1, 3), Ai[4], vel=84)
    put(cdz, s, v0 + 4, trills(V2, 1.4), Ai[4], vel=84); put(ceh, s, v0 + 4, slides(V2, 3), Ai[4], vel=86); put(cvl, s, v0 + 4, V2, Ai[4], vel=76)
    calm_bed(a0, a0 + 8, pv=58, av=54, pz='x.xxx.xxx.xxx.xx', pzv=52, tkp='march', tkv=70, wbp='xxxxxxxxxxxxxxxx', wbv=44)
    calm_bed(v0, v0 + 8, pv=60, av=54, pz='XxxXxxXxxXxxXxxxXxxx', pzv=52, tkp='beat', tkv=0, wbp='x.x.x.x.x.x.x.x.x.x.', wbv=46)
    for b in range(v0, v0 + 8):
        for pitch, g in TK5.items():
            ctk.hits(s.at(b), g, pitch, 0.25, 72)
    for b in range(a0, a0 + 8):
        c = h.at(s.at(b) + 0.01)
        gliss(cpp, s.at(b, 3), c, 57, 9, 0.125, True, 50, 92, 0.5)
        strum(cpp, b, 68, (0, 1, 2), 52, 66)
        gliss(cgz, s.at(b, 2.5), c, 52 + 12 * (b % 2), 11, 0.125, b % 3 == 0, 50, 90, 0.85)
    for b in range(v0, v0 + 8):
        tremchord(cpp, b, 70, (3, 2))
        gliss(cgz, s.at(b, 3.5), h.at(s.at(b, 3.5) + 0.01), 52 + 12 * (b % 2), 11, 0.125, b % 2 == 0, 50, 92, 0.85)
    bells.add(s.at(a0), 4, 81, 60); bells.add(s.at(v0), 5, 78, 62)

    # ================================================================== 4 GENERAL (32-48)  the old general: solo horn, then horn + violins with the erhu above; Shu motif augmented in the violas
    g0 = 32
    put(horn, s, g0, H_, Ai[3], vel=100)
    put(cva, s, g0 + 4, aug(SH['A1'], 2.0), Ai[3], vel=76)
    put(horn, s, g0 + 8, H2_, Ai[3], vel=104)
    put(vn1, s, g0 + 8, H2_, Ai[4], vel=86)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(g0 + 8), t1=s.at(g0 + 16))
    put(erh, s, g0 + 8, slides(E_C, 2), Ai[4], vel=90)
    put(cva, s, g0 + 12, aug(SH['A2'], 2.0), Ai[3], vel=80)
    put(cel, s, g0 + 8, "1/8 5,/8", Ai[2], vel=84) if False else None
    pads(pad, s, g0, g0 + 16, 47, 69, 3, vel=72)
    pad.dyn([(s.at(g0), 64), (s.at(g0 + 8), 90), (s.at(g0 + 15), 118), (s.at(g0 + 16), 100)])
    for t0_, t1_, c in segs(s, g0 + 8, g0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            choir.add(t0_, t1_ - t0_, q, 72)
    choir.dyn([(s.at(g0 + 8), 60), (s.at(g0 + 16), 108)])
    for b in range(g0, g0 + 16):
        taiko(tk, s, b, 'heart' if b < g0 + 8 else 'beat', 84)
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 4, r_, 80 if b < g0 + 8 else 88)
        for t0_, t1_, c in segs(s, b, b + 1):
            guz.arp(t0_, t1_, c, 48, 80, rate=1.0, vel=56, pattern='updown') if b >= g0 + 4 else None
    bassline(bass, s, g0 + 8, g0 + 16, 'half', vel=84)
    tmp.roll(s.at(g0 + 7, 2), s.at(g0 + 8), 33, 40, 96, 0.125); tmp.roll(s.at(g0 + 14), s.at(g0 + 16), 33, 50, 110, 0.125)
    bells.add(s.at(g0), 4, 81, 58); bells.add(s.at(g0 + 8), 4, 81, 62)
    for b in (g0 + 3, g0 + 7, g0 + 11):
        tn = h.at(s.at(b, 2) + 0.01).tones_in(52, 70)
        pip.add(s.at(b, 2), 0.6, tn[-1], 66); pip.add(s.at(b, 3), 0.6, tn[0], 60)
    # calm general
    put(ceh, s, g0, slides(H_, 3), Ai[4], vel=82); put(cxi, s, g0 + 4, aug(SH['A1'], 2.0), Ai[3], vel=74)
    put(cvl, s, g0 + 8, H2_, Ai[4], vel=78); put(cdz, s, g0 + 8, trills(H2_, 1.8), Ai[5], vel=70); put(ccn, s, g0 + 8, slides(E_C, 2), Ai[4], vel=70)
    put(chn, s, g0 + 8, H2_, Ai[3], vel=70)
    put(cxi, s, g0 + 12, aug(SH['A2'], 2.0), Ai[3], vel=76)
    calm_bed(g0, g0 + 16, pv=64, arp=0.5, av=54, pz='x...x...x...x...', pzv=46, tkp='heart', tkv=70, wbp='x.......x.......', wbv=40)
    for t0_, t1_, c in segs(s, g0 + 8, g0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            cch.add(t0_, t1_ - t0_, q, 60)

    # ================================================================== 5 SIGNAL (48-54)  the horn calls, drums gather, accelerando on an E pedal, general pause
    n0 = 48
    put(trp, s, n0, frag(H_, 8), Ai[3], vel=100)
    put(horn, s, n0 + 2, frag(H_, 8, 8), Ai[3], vel=100)
    for b in range(n0 + 2, n0 + 6):
        put(trb, s, b, SH['cell'], Ai[3], vel=96) if b != n0 + 5 else put(trb, s, b, seq(SH['cell'], 2), Ai[3], vel=104)
    put(erh, s, n0 + 4, slides("5/4 6/2 7/2  1'/4", 2), Ai[4], vel=96)
    ostinato(vao, s, n0, n0 + 6, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=66)
    ostinato(vn2o, s, n0 + 2, n0 + 6, ['XxxXxxXxXxxXxxXx'], 55, 74, 'arp', vel=68)
    ostinato(vco, s, n0, n0 + 6, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=72)
    for b in range(n0, n0 + 6):
        taiko(tk, s, b, 'march' if b < n0 + 2 else 'gallop', 86 + 3 * (b - n0))
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 84); cb.add(s.at(b, 2), 2, r_, 84)
        tn = h.at(s.at(b) + 0.01).tones_in(52, 64)
        pip.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=66 + 4 * (b - n0))
    bassline(bass, s, n0, n0 + 2, 'half', vel=88); bassline(bass, s, n0 + 2, n0 + 6, 'drive16', vel=94)
    riff(gm, s, n0 + 2, n0 + 6, ['XxxXxxXxXxxXxxXx'], 45, 'r', vel=88)
    pads(pad, s, n0, n0 + 6, 47, 69, 3, vel=66); pad.dyn([(s.at(n0), 70), (s.at(n0 + 6), 115)])
    drum(kit, s, n0 + 2, 'wall', 86); drum(kit, s, n0 + 3, 'wall', 90)
    kit.roll(s.at(n0 + 4), s.at(n0 + 5), D['S'], 60, 100, 0.25); kit.roll(s.at(n0 + 5), s.at(n0 + 6), D['S'], 80, 118, 0.125)
    tmp.roll(s.at(n0 + 3), s.at(n0 + 6), 33, 50, 118, 0.125)
    tg.roll(s.at(n0), s.at(n0 + 6), 60, 40, 112, 0.25)
    rv.add(s.at(n0), 24, 60, 80)
    for b in range(n0, n0 + 6):
        gliss(guz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 52, 10 + (b - n0), 0.0625, True, 50, 100, 0.8)
    kit.add(s.at(n0 + 2), 3, D['CR'], 100)
    put(cxi, s, n0, frag(H_, 8), Ai[4], vel=76); put(ceh, s, n0 + 2, frag(H_, 8, 8), Ai[4], vel=80)
    put(cdz, s, n0 + 4, "5/4 6/2 7/2  1'/4", Ai[4], vel=84)
    calm_bed(n0, n0 + 6, pv=54, av=54, pz='xxxxxxxxxxxxxxxx', pzv=50, tkp='march', tkv=68, wbp='xxxxxxxxxxxxxxxx', wbv=44)
    for q in (64, 69, 73):
        cvt.add(s.at(n0), 24, q, 52)
    cvt.dyn([(s.at(n0), 40), (s.at(n0 + 6), 120)])
    for b in range(n0, n0 + 6):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 64)
        cpp.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=60 + 4 * (b - n0))
        gliss(cgz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 52, 11, 0.0625, True, 40, 95, 0.8)

    # ================================================================== 6 AVALANCHE (54-74)  pass 1: cascades (violins) against the Shu motif (trumpet); pass 2: the general's theme in brass over the cascades
    r0 = 54
    for k in range(2):
        for i in range(4):
            put(vn1, s, r0 + 4 * k + i, R_BAR[i], Ai[3], vel=100 + 2 * k)
            put(pic, s, r0 + 4 * k + i, R_BAR[i], Ai[4], vel=84) if k == 1 else None
    put(vn1, s, r0 + 8, "1/.5 2/.5 3/.5 4/.5 5/.5 6/.5 7/.5 1'/.5  2'/4", Ai[3], vel=104)
    put(trp, s, r0, SH['A1'], Ai[4], vel=104); put(trp, s, r0 + 2, SH['A2'], Ai[4], vel=106); put(trp, s, r0 + 4, SH['B'], Ai[4], vel=108)
    put(hsec, s, r0, SH['A1'], Ai[3], vel=94); put(hsec, s, r0 + 2, SH['A2'], Ai[3], vel=96); put(hsec, s, r0 + 4, SH['B'], Ai[3], vel=98)
    put(suo, s, r0 + 8, slides("r/2 5/.5 6/.5 7/1  1'/4", 2), Ai[4], vel=96)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(r0), t1=s.at(r0 + 10))
    # pass 2
    p0 = r0 + 10
    put(trp, s, p0, H_, Ai[3], vel=110); put(hsec, s, p0, H_, Ai[3], vel=100)
    put(horn, s, p0, H_, Ai[2], vel=104)
    put(trp, s, p0 + 8, "2'/2 1'/2  7/4", Ai[3], vel=112)
    put(hsec, s, p0 + 8, "2'/2 1'/2  7/4", Ai[3], vel=104)
    seqbars = [0, 0, 2, 1, 3, 0, 1, 0, 3, 1]          # cascade bar per bar of pass 2 (A A F#m E D A/C# E A D E)
    seqbars = [0, 0, 2, 1, 3, 0, 1, 0]
    for i, k in enumerate(seqbars):
        put(vn1, s, p0 + i, R_BAR[k], Ai[3], vel=104)
        put(pic, s, p0 + i, R_BAR[k], Ai[4], vel=88)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(p0), t1=s.at(p0 + 8))
    put(erh, s, p0, slides("5'/4 3'/4  6'/2 5'/2  7'/4  4'/2 3'/2  1'/4 3'/4 7/4 ", 2), Ai[4], vel=94) if False else None
    put(erh, s, p0, slides(seq(E_C, 7), 2), Ai[4], vel=94) if False else None
    put(erh, s, p0, slides(E_C.replace('#4', '4'), 2), Ai[5], vel=94)
    put(trb, s, p0, aug(SH['A1'], 2.0), Ai[3], vel=100); put(trb, s, p0 + 4, aug(SH['A2'], 2.0), Ai[3], vel=102)
    # rhythm: drum driven
    ostinato(vao, s, r0, r0 + 20, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=76)
    ostinato(vn2o, s, r0, r0 + 20, ['XxxXxxXxXxxXxxXx'], 55, 74, 'fifth', vel=70)
    ostinato(vco, s, r0, r0 + 20, ['X.xX.xX.X.xX.xXx', 'XxxXxxX.XxxXxxXx'], 36, 55, 'fifth', vel=76)
    bassline(bass, s, r0, r0 + 10, 'gallop', vel=98); bassline(bass, s, r0 + 10, r0 + 20, 'sync', vel=98)
    bassline(tuba, s, r0, r0 + 20, 'half', lo=30, hi=50, vel=88)
    for b in range(r0, r0 + 20):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 90); cb.add(s.at(b, 2), 2, r_, 86)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 84)
    riff(gm, s, r0, r0 + 10, ['X..xX..xX..xX.xx', 'X..xX..xX..xXxxx'], 45, 'r', vel=92)
    riff(gm, s, r0 + 10, r0 + 20, ['XxxXxxXxXxxXxxXx'], 45, 'r', vel=92)
    riff(gd, s, r0, r0 + 20, ['X.......X.......', 'X...X...X...X...'], 45, '5', vel=90, sus=True)
    riff(gd2, s, r0, r0 + 20, ['X.......X.......', 'X...X...X...X...'], 45, '5', vel=90, sus=True)
    pads(pad, s, r0, r0 + 20, 47, 69, 3, vel=68)
    for t0_, t1_, c in segs(s, r0 + 4, r0 + 20):
        for q in c.tones_in(52, 72)[:3]:
            choir.add(t0_, t1_ - t0_, q, 82)
    choir.dyn([(s.at(r0 + 4), 80), (s.at(r0 + 20), 114)])
    for b in range(r0, r0 + 20):
        drum(kit, s, b, 'gallop' if b < r0 + 10 else 'charge', 98)
        taiko(tk, s, b, 'gallop' if b < r0 + 10 else 'drive', 94)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    for b in (r0 + 3, r0 + 7, r0 + 9, r0 + 13, r0 + 17, r0 + 19):
        fill(kit, s, b, 'tom', beat=2.0, vel=106)
    for b in (r0, r0 + 4, r0 + 8, r0 + 10, r0 + 14, r0 + 18):
        kit.add(s.at(b), 3, D['CR'], 114)
    tmp.roll(s.at(r0 + 8, 2), s.at(r0 + 10), 33, 50, 112, 0.125)
    for b in (r0, r0 + 10):
        for q in (45, 52, 57, 61):
            bst.add(s.at(b), 1.5, q, 110)
    for b in range(r0, r0 + 20):
        if b % 2 == 0:
            tn = h.at(s.at(b) + 0.01).tones_in(52, 66)
            pip.line(s.at(b), '[%s,%s]%%/4' % (name_of(tn[0]), name_of(tn[-1])), vel=76)
    for b in (r0 + 3, r0 + 7, r0 + 11, r0 + 15):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 55, 100, 0.85)
    oh.add(s.at(r0), 1.0, 33, 118); oh.add(s.at(r0), 1.0, 45, 118); oh.add(s.at(r0), 1.0, 52, 118)
    rv.add(s.at(r0 + 6), 16, 60, 80)
    # calm avalanche
    for k in range(2):
        for i in range(4):
            put(cvl, s, r0 + 4 * k + i, R_BAR[i], Ai[3], vel=78)
    put(cdz, s, r0, SH['A1'], Ai[4], vel=80); put(cdz, s, r0 + 2, SH['A2'], Ai[4], vel=82); put(ceh, s, r0 + 4, slides(SH['B'], 2), Ai[4], vel=84)
    put(chn, s, r0, SH['A1'], Ai[3], vel=70); put(chn, s, r0 + 2, SH['A2'], Ai[3], vel=72); put(chn, s, r0 + 4, SH['B'], Ai[3], vel=74)
    put(ceh, s, p0, slides(H_, 3), Ai[4], vel=88); put(cdz, s, p0, trills(H_, 1.8), Ai[5], vel=74)
    for i, k in enumerate(seqbars):
        put(cvl, s, p0 + i, R_BAR[k], Ai[3], vel=80)
    put(ccn, s, p0, slides(E_C.replace('#4', '4'), 2), Ai[5], vel=74)
    calm_bed(r0, r0 + 20, pv=62, av=58, pz='xxxxxxxxxxxxxxxx', pzv=54, tkp='drive', tkv=78, wbp='xxxxxxxxxxxxxxxx', wbv=48)
    for t0_, t1_, c in segs(s, r0, r0 + 20):
        for q in c.tones_in(52, 72)[:3]:
            cch.add(t0_, t1_ - t0_, q, 60)
    for b in (r0 + 3, r0 + 7, r0 + 11, r0 + 15):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 50, 96, 0.85)
    bells.add(s.at(r0), 4, 81, 62); bells.add(s.at(p0), 4, 81, 62)

    # ================================================================== 7 FINAL (74-86)  C major: the general's theme in full orchestra, Shu motif in the trombone, coda on the final chord
    f0 = 74
    put(trp, s, f0, H_, Ci[4], vel=112); put(vn1, s, f0, H_, Ci[4], vel=106); put(horn, s, f0, H_, Ci[3], vel=108)
    put(pic, s, f0, H_, Ci[5], vel=88); put(suo, s, f0, slides(H_, 3), Ci[4], vel=100)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 8))
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 8))
    put(trb, s, f0, aug(SH['A1'], 2.0), Ci[3], vel=104); put(trb, s, f0 + 4, aug(SH['A2'], 2.0), Ci[3], vel=106)
    put(erh, s, f0, slides("3'/4 5'/4  6'/2 5'/2  5'/4  4'/2 3'/2  3'/2 5'/2  7/2 5/2  1'/4", 2), Ci[4], vel=96) if False else None
    put(erh, s, f0, slides(E_C.replace('#4', '4'), 2), Ci[5], vel=96)
    # coda: F, Fm, C/G, C : the head of H climbs, then the final chord
    put(trp, s, f0 + 8, "4/2 6/2", Ci[4], vel=114); put(trp, s, f0 + 9, "4/2 b6/2", Ci[4], vel=114)
    put(trp, s, f0 + 10, "5/2 1'/2", Ci[4], vel=116); put(trp, s, f0 + 11, "1'/4", Ci[4], vel=116)
    put(vn1, s, f0 + 8, "4/2 6/2", Ci[5], vel=108); put(vn1, s, f0 + 9, "4/2 b6/2", Ci[5], vel=108)
    put(vn1, s, f0 + 10, "5/2 1'/2", Ci[5], vel=110); put(vn1, s, f0 + 11, "1'/4", Ci[5], vel=110)
    put(horn, s, f0 + 8, "4/2 6/2", Ci[3], vel=108); put(horn, s, f0 + 9, "4/2 b6/2", Ci[3], vel=108)
    put(horn, s, f0 + 10, "5/2 1'/2", Ci[3], vel=110); put(horn, s, f0 + 11, "1'/4", Ci[3], vel=110)
    ostinato(vao, s, f0, f0 + 11, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=78)
    ostinato(vn2o, s, f0, f0 + 11, ['XxxXxxXxXxxXxxXx'], 55, 76, 'fifth', vel=72)
    ostinato(vco, s, f0, f0 + 11, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=78)
    bassline(bass, s, f0, f0 + 8, 'pump8', lo=28, vel=100); bassline(bass, s, f0 + 8, f0 + 11, 'half', lo=28, vel=100)
    bassline(tuba, s, f0, f0 + 12, 'half', lo=28, hi=50, vel=90)
    for b in range(f0, f0 + 12):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 92); cb.add(s.at(b, 2), 2, r_, 88)
        for beat in (0, 2):
            t = s.at(b, beat)
            sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 86)
    riff(gm, s, f0, f0 + 8, ['XxxXxxXxXxxXxxXx'], 40, 'r', vel=94)
    riff(gd, s, f0, f0 + 11, ['X.......X.......', 'X...............'], 40, '5', vel=92, sus=True)
    riff(gd2, s, f0, f0 + 11, ['X.......X.......', 'X...............'], 40, '5', vel=92, sus=True)
    pads(pad, s, f0, f0 + 12, 47, 71, 3, vel=72)
    for t0_, t1_, c in segs(s, f0, f0 + 12):
        for q in c.tones_in(52, 76)[:4]:
            choir.add(t0_, t1_ - t0_, q, 90)
    for b in range(f0, f0 + 11):
        drum(kit, s, b, 'half' if b < f0 + 4 else 'charge', 104)
        taiko(tk, s, b, 'epic' if b < f0 + 4 else 'drive', 100)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    for b in (f0 + 3, f0 + 7, f0 + 10):
        fill(kit, s, b, 'tom', beat=2.0, vel=108)
    for b in (f0, f0 + 4, f0 + 8, f0 + 10):
        kit.add(s.at(b), 3, D['CR'], 118)
    kit.add(s.at(f0 + 11), 4, D['CR'], 120)
    tmp.roll(s.at(f0 + 10), s.at(f0 + 11), 36, 60, 118, 0.125)
    for b in (f0, f0 + 8, f0 + 11):
        for q in (36, 43, 48, 52, 55):
            bst.add(s.at(b), 3.5 if b == f0 + 11 else 1.5, q + 12 if q < 45 else q, 112)
    for b in range(f0, f0 + 10):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 68)
        pip.line(s.at(b), '[%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5' % ((name_of(tn[0]), name_of(tn[-1])) * 4), vel=78)
    for b in (f0 + 3, f0 + 7):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 14, 0.125, True, 55, 104, 0.85)
    oh.add(s.at(f0), 1.5, 36, 120); oh.add(s.at(f0), 1.5, 48, 120); oh.add(s.at(f0), 1.5, 55, 120)
    # calm final
    put(cvl, s, f0, H_, Ci[5], vel=76); put(ceh, s, f0, slides(H_, 3), Ci[4], vel=82); put(cdz, s, f0, trills(H_, 1.8), Ci[5], vel=72)
    put(chn, s, f0, aug(SH['A1'], 2.0), Ci[3], vel=72); put(chn, s, f0 + 4, aug(SH['A2'], 2.0), Ci[3], vel=74)
    put(ccn, s, f0, slides(E_C.replace('#4', '4'), 2), Ci[5], vel=74)
    put(ceh, s, f0 + 8, "4/2 6/2", Ci[4], vel=86); put(ceh, s, f0 + 9, "4/2 b6/2", Ci[4], vel=86); put(ceh, s, f0 + 10, "5/2 1'/2", Ci[4], vel=88); put(ceh, s, f0 + 11, "1'/4", Ci[4], vel=88)
    calm_bed(f0, f0 + 12, pv=66, av=58, pz='x.x.x.x.x.x.x.x.', pzv=54, tkp='epic', tkv=80, wbp='x.x.x.x.x.x.x.x.', wbv=46)
    for t0_, t1_, c in segs(s, f0, f0 + 12):
        for q in c.tones_in(52, 76)[:4]:
            cch.add(t0_, t1_ - t0_, q, 66)
    for b in (f0 + 3, f0 + 7):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 14, 0.125, True, 50, 100, 1.0)
    bells.add(s.at(f0), 8, 79, 64); bells.add(s.at(f0 + 11), 8, 79, 66)

    # ================================================================== 8 ECHO (86-94)  the great chord thins out; C -> Am; the echoing horns return in A minor and open into the A pedal
    e0 = 86
    put(horn, s, e0 + 1, SH['cell'], Aa[3], vel=84); echo(hecho, s, e0 + 1, SH['cell'], Aa[3], vel=84)
    put(horn, s, e0 + 4, SH['A2'], Aa[3], vel=82); echo(hecho, s, e0 + 4, SH['A2'], Aa[3], vel=82, delays=((4.0, -24), (8.0, -36)))
    put(erh, s, e0 + 2, frag(slides(H_, 3), 8), Ai[4], vel=70) if False else None
    put(xio, s, e0 + 2, frag(H_, 8), Aa[4], vel=72)
    for b in range(e0, e0 + 8):
        taiko(tk, s, b, 'heart', 92 - 2 * (b - e0)); taiko(ctk, s, b, 'heart', 72)
    pads(pad, s, e0, e0 + 8, 47, 69, 3, vel=76); pad.dyn([(s.at(e0), 100), (s.at(e0 + 8), 72)])
    sub.add(s.at(e0 + 4), 16, 33, 72); cb.add(s.at(e0 + 4), 16, 33, 76)
    vctrem.add(s.at(e0 + 4), 16, 45, 60); vctrem.dyn([(s.at(e0 + 4), 40), (s.at(e0 + 8), 100)])
    for b in range(e0 + 4, e0 + 8):
        tg.hits(s.at(b), ['x...x...x...x...', 'x.x.x.x.x.x.x.x.', 'xoxoxoxoxoxoxoxo', 'xxxxxxxxxxxxxxxx'][b - e0 - 4], 60, 0.25, 40 + 7 * (b - e0 - 4))
    for b in range(e0, e0 + 4):
        drum(kit, s, b, 'ash', 70 - 8 * (b - e0))
    for b in range(e0 + 2, e0 + 8):
        wb.hits(s.at(b), 'x.......x.......', 72, 0.25, 46)
    bells.add(s.at(e0), 8, 79, 56); bells.add(s.at(e0 + 4), 4, 69, 50)
    rv.add(s.at(e0 + 6), 8, 60, 60)
    fill(kit, s, e0 + 7, 'snare', beat=2.0, vel=70)
    put(cxi, s, e0 + 1, SH['cell'], Aa[4], vel=70); put(cdz, s, e0 + 2, frag(H_, 8), Aa[4], vel=64); echo(chs, s, e0 + 4, SH['A2'], Aa[3], vel=68)
    calm_bed(e0 + 1, e0 + 8, pv=58, arp=0.5, av=52, pz='x...x...x...x...', pzv=48, tkp='heart', tkv=70, wbp='x.......x.......', wbv=48)
    pads(cvn, s, e0, e0 + 1, 59, 76, 3, 58); pads(cva, s, e0, e0 + 1, 48, 66, 2, 58); pads(cvc, s, e0, e0 + 1, 38, 57, 2, 60)
    for q in (60, 64, 67):
        cch.add(s.at(e0), 8, q, 50)

    for t0_, t1_, c in segs(s, 8, 94):
        cba.add(t0_, t1_ - t0_ - 0.1, _root(c, 28), 78)
        csub.add(t0_, t1_ - t0_ - 0.1, _root(c, 24), 74)
    for b in range(0, 94):                                   # soft tambourine shimmer: air in the calm layer
        n_ = int(s.bar_len(b) * 2)
        for i in range(n_):
            if (i % 2 == 1) or b >= 16:
                cshm.add(s.at(b, i * 0.5), 0.2, 54, (30 if b < 16 or b >= 86 else 44) + (8 if i % 4 == 2 else 0))
    for b in range(16, 32):
        for beat in (0, 2):
            t = s.at(b, beat)
            if beat == 0 or b < 24:
                sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 82)
    # ------------------------------------------------------------------ drop-outs, hits, vibrato, macros
    cut(s, 23, 3.0, 24, 0.0)
    cut(s, 53, 2.5, 54, 0.0)
    cut(s, 63, 3.0, 64, 0.0, keep=('kit',))
    kit.add(s.at(24), 3, D['CR'], 112); kit.add(s.at(54), 3, D['CR'], 122); kit.add(s.at(64), 3, D['CR'], 118)
    oh.add(s.at(64), 1.0, 33, 118); oh.add(s.at(64), 1.0, 45, 118); oh.add(s.at(64), 1.0, 52, 118)
    fill(kit, s, 31, 'snare', beat=2.0, vel=100)
    for p_ in (erh, ceh, ccn, cvl, cel):
        p_.auto_vib(1.2, 64)
    for p_ in (horn, trp, xio, cxi, cdz, dzi, suo, chn, pic):
        p_.auto_vib(2.0, 40, delay=0.6)
    for p_ in (trp, horn, vn1, vn2, hsec, erh, suo, pic, trb, ceh, cdz, cvl, cxi, ccn, chn, dzi, xio, cva):
        arches(s, p_)
    s.set_macro('int', [(0, .60), (7.5, .70), (8, .70), (15.5, .84), (16, .86), (23.5, .90), (24, .92), (31.5, .94), (32, .70), (45, .80), (47.5, .88),
                        (48, .78), (53.5, 1.0), (54, .96), (73.5, 1.0), (74, 1.0), (85.5, 1.0), (86, .88), (93, .70), (94, .66)])
    s.set_macro('calm', [(0, .62), (7.5, .72), (8, .70), (15.5, .80), (16, .82), (23.5, .86), (24, .88), (31.5, .90), (32, .68), (45, .78), (47.5, .84),
                         (48, .74), (53.5, .96), (54, .92), (73.5, .94), (74, 1.0), (85.5, 1.0), (86, .86), (93, .66), (94, .62)])
    fit_range(s)
    for _ in range(2):
        declash(s, 'int', ('pad_str', 'choir_aah', 'gtr_dist', 'gtr_dist2', 'gtr_mute', 'lead_hornsec', 'lead_vn2', 'bells', 'brass_stab', 'brass_low_stab', 'tuba_bass',
                           'guzheng_i', 'pipa_i', 'vn_trem', 'vc_trem', 'solo_cello', 'horn_echo', 'counter_viola'))
        declash(s, 'calm', ('pad_vn_c', 'pad_va_c', 'pad_vc_c', 'choir_ooh_c', 'harp_c', 'guzheng_c', 'pipa_c', 'bells', 'vn_trem_c', 'cb_pizz_c', 'horn_echo_c', 'xiao_c'))
    s.parts = type(s.parts)((k, v) for k, v in s.parts.items() if v.notes)
    s.notes['form'] = ("dusk 0-8 (A pedal, echoing horns, xiao, distant drums) | stillness 8-16 (Shu motif in dialogue dizi/erhu, ticking, timpani roll) | "
                       "archery 16-32 (16-24: motif in diminution over an A pedal, pipa/guzheng arrows; 24-32: 5/4 volley theme V, 3+2) | "
                       "general 32-48 (H solo horn, then horn+violins with erhu counter; lydian II7) | signal 48-54 (trumpet/horn call, accel on E pedal, GP) | "
                       "avalanche 54-74 (cascades R vs Shu motif; then H in brass over the cascades) | final 74-86 (C major, H in full orchestra, Shu motif augmented, coda) | "
                       "echo 86-94 (C->Am, echoing horns, back to the A pedal)")
    s.notes['development'] = ("diminution of the Shu motif (16-23), augmentation (bars 20-21, 24-31 violas, 66-73, 74-81 trombone), fragmentation/dialogue (8-15, 48-53), "
                              "sequence (cell on 0,+2 in 48-53; V2 = V1 +1 degree at 28-31), countermelody (erhu E_C against H2 at 40-47, 64-71; Shu motif against cascades 54-63), "
                              "mode: A ionian -> lydian II7 (bars 6, 14, 44) -> C major final (74) -> A aeolian echo (86); meter: 5/4 volleys 24-31; "
                              "main theme H carried by horn, erhu+violins, trumpet+horns+low horn, full orchestra with piccolo+suona; pedal points (A 0-7, 16-23, E 48-53); "
                              "moving bass: half, pump8, five (5/4), drive16, gallop, sync; drop-outs at 23, 53, 63")
    return s

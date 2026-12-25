"""battle_07  HEFEI, 215. Misty dawn, Zhang Liao with 800 men against 100,000.  B aeolian (wall) -> D major (sortie) -> E major (final) -> B aeolian.
Wei motif.  126 bpm, 4/4, two layers (calm / int).  Themes: A 'the wall' (B aeolian, driven 8ths), B 'the sortie' (D major, heroic arpeggio), C 'the long hour' (erhu lament),
Wei motif as countersubject.  See s.notes['form'] and s.notes['development']."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

W = motifs.WEI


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
                nxt = (ons[j + 1] if j + 1 < len(ons) else 16) * 0.25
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
    n_ = int((4 - beat) / 0.25)
    if kind == 'snare':
        p.roll(t0, t0 + (4 - beat), D['S'], 50, 118, 0.25)
    elif kind == 'snare8':
        p.roll(t0, t0 + (4 - beat), D['S'], 60, 112, 0.5)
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


# ====================================================================== theme material (scale degrees)
A_ = dict(
    a1="1/.5 1/.5 1/1 5/1 3/.5 5/.5  5/1 3/.5 5/.5 6/.5 5/.5 3/1",
    a2="6/1 1'/1.5 7/.5 6/1  4/1 2/.5 4/.5 5/1.5 4/.5",
    b1="4/1.5 5/.5 6/1 7/1  1'/2 7/.5 6/.5 5/1",
    b2="6/1.5 5/.5 4/1 3/1  7/.5 1'/.5 7/.5 6/.5 5/2",
    b2h="6/1.5 5/.5 4/1 3/1  #7/.5 1'/.5 #7/.5 6/.5 5/2",
)
THEME_A = ' '.join([A_['a1'], A_['a2'], A_['b1'], A_['b2']])
THEME_A_H = ' '.join([A_['a1'], A_['a2'], A_['b1'], A_['b2h']])
BH = "1/1 3/.5 5/.5 1'/2"                      # the 'head' of theme B: root-third-fifth-octave
B_ = dict(
    p1="1/1 3/.5 5/.5 1'/2  7/1.5 6/.5 5/1 3/1  4/1 6/.5 1'/.5 2'/2  2'/1 3'/.5 2'/.5 1'/.5 7/.5 5/1",
    p2="6/1.5 6/.5 1'/1 3'/1  2'/1.5 1'/.5 6/1 4/1  1'/1 b3'/.5 1'/.5 b6/2  b7/2 5/1 b7/.5 1'/.5",
)
C_ = "5/2 1'/1.5 7/.5  6/1.5 5/.5 4/1 3/1  5/2 3/1 5/1  4/1.5 5/.5 6/1 5/1  1'/2 2'/1 1'/1  1'/1 7/.5 6/.5 5/1 6/1  5/1 4/1 2/1 7,/1  1/4"
# counter line to theme A (long notes, one 8-bar pass)
A_COUNTER = "5/4 3/4  1/2 3/2  2/2 4/2  4/2 6/2  5/2 3/2  6/2 4/2  5/4"
# melee: theme B arpeggio head adapted to the A harmony (B aeolian)
M1_TOP = "1/1 3/.5 5/.5 1'/2  7/1.5 6/.5 5/1 3/1  4/1 6/.5 1'/.5 3'/2  2'/1 3'/.5 2'/.5 1'/.5 7/.5 5/1  6/1.5 6/.5 1'/1 3'/1  3'/1.5 1'/.5 6/1 4/1  1'/1 3'/.5 1'/.5 6/2  5/3 r/1"


def build():
    s = Score('battle_07', 'B aeolian', 126, title='Hefei: eight hundred against a hundred thousand', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 'wei', 2, True, 'hall', -8.0, 7.0
    plan = [('mist', 8), ('wall_a', 16), ('wall_b', 16), ('lament', 12), ('resolve', 6), ('sortie', 16), ('melee', 16), ('final', 14), ('ash', 8)]
    for n_, b_ in plan:
        s.section(n_, b_)
    Am = {o: Scale('B', 'aeolian', o) for o in (2, 3, 4, 5)}
    Dm = {o: Scale('D', 'ionian', o) for o in (2, 3, 4, 5)}
    Em = {o: Scale('E', 'ionian', o) for o in (2, 3, 4, 5)}
    s.allowed_pcs = Am[4].pcs() | Em[4].pcs() | {10, 0, 5}

    # ------------------------------------------------------------------ harmony
    h = s.harmony
    A_p1 = ['Bm', 'Bm', 'G', 'A6', 'Em', 'Bm/D', 'G', 'F#m']
    A_p2 = ['Bm', 'Bmadd9', 'G', 'A6', 'Em7', 'Bm/D', 'G', [(0, 'F#'), (2, 'F#sus4'), (3, 'F#')]]
    h.add(0, ['Bm', 'Bm', 'Bm', 'Bm', 'Bq4', 'Bm', 'G/B', [(0, 'F#sus4'), (3, 'F#')]])                    # mist
    h.add(8, A_p1); h.add(16, A_p2)                                                                          # wall_a
    h.add(24, A_p2)                                                                                          # wall_b pass 3
    h.add(32, ['Bm', 'Bm', 'D', 'D', 'Em', 'Em', 'F#m', [(0, 'F#m'), (2, 'F#')]])                            # wall_b pass 4: a1 rises Bm D Em F#m
    h.add(40, ['Bm', 'Bm', 'Bm', 'G', 'D/F#', 'Em', 'Bm/D', 'G', 'F#m7', 'Bm', 'Em', 'F#sus4'])              # lament
    h.add(52, ['Bm', 'G', 'A', 'Bm', 'G', 'A'])                                                              # resolve: i VI VII i VI VII
    h.add(58, ['D', 'A/C#', 'G6', 'A', 'Bm', 'G6', 'Bb', 'C'])                                                 # sortie 1 (bVI bVII I mixture)
    h.add(66, ['D', 'A/C#', 'G6', [(0, 'A'), (2, 'A7')], 'Bm', 'G6', 'Bb', 'C'])
    h.add(74, ['Bm', 'Bm', 'G', 'A', 'Em', 'Bm/D', 'G', 'F#'])                                               # melee 1
    h.add(82, ['Bm', 'D', 'Em', 'F#m', 'G', 'A', 'Bsus4', 'B'])                                              # melee 2: bass climbs B D E F# G A B
    h.add(90, ['E', 'B/D#', 'A6', 'B', 'C#m', 'A6', 'C', 'D'])                                                 # final, E major
    h.add(98, ['E', 'B/D#', 'C#m', 'A', [(0, 'B'), (2, 'B7')], 'E'])
    h.add(104, ['E', 'Em', 'Bm/D', 'G', 'Em7', 'Bm/F#', 'F#sus4', [(0, 'F#sus4'), (2, 'F#')]])               # ash: E -> Em -> back to Bm

    # ------------------------------------------------------------------ tempo
    s.tempo.ramp(s.at(34), s.at(38), 126, 136)
    s.tempo.ramp(s.at(38), s.at(40), 136, 108)
    s.tempo.ramp(s.at(52), s.at(57, 2), 108, 134)
    s.tempo.set(s.at(58), 136)
    s.tempo.ramp(s.at(82), s.at(90), 136, 140)
    s.tempo.set(s.at(90), 140)
    s.tempo.ramp(s.at(102), s.at(110), 140, 126)
    s.tempo.set(s.at(110), 126)

    # ------------------------------------------------------------------ parts
    I_ = lambda name, inst, **kw: s.part(name, inst, 'int', **kw)
    Cp = lambda name, inst, **kw: s.part(name, inst, 'calm', **kw)
    Bo = lambda name, inst, **kw: s.part(name, inst, 'both', **kw)
    cb, bass, sub = I_('cb_low', 'cb_fast', gain=4), I_('bass_pick', 'bass_pick', gain=6), I_('bass_syn', 'bass_syn', gain=3)
    tuba = I_('tuba_bass', 'tuba', gain=3)
    pad, choir = I_('pad_str', 'str_ens'), I_('choir_aah', 'choir')
    gm, gd, gd2 = I_('gtr_mute', 'gtr_mute', gain=-1), I_('gtr_dist', 'gtr_dist', gain=-9), I_('gtr_dist2', 'gtr_dist2', gain=-9)
    vco, vao, vn2o = I_('vc_ost', 'vc_fast'), I_('va_ost', 'va_fast'), I_('vn2_ost', 'vn2_fast')
    vtrem, vctrem = I_('vn_trem', 'vn_trem'), I_('vc_trem', 'vc_trem')
    bst, bstl = I_('brass_stab', 'brass'), I_('brass_low_stab', 'brass_low')
    horn, hsec, trp = I_('lead_horn', 'horn_solo'), I_('lead_hornsec', 'horn'), I_('lead_trumpet', 'trumpet', gain=-2)
    vn1, vn2, pic = I_('lead_vn1', 'vn1', gain=-2), I_('lead_vn2', 'vn2'), I_('lead_piccolo', 'piccolo', gain=-4)
    trb = I_('counter_trombone', 'trombone')
    erh, suo, pip, guz = I_('lead_erhu', 'erhu', gain=-3), I_('lead_suona', 'suona', gain=-4), I_('pipa_i', 'pipa'), I_('guzheng_i', 'guzheng')
    cel = I_('solo_cello', 'cello_solo')
    kit, tk, tg, tmp, rv = I_('kit', 'kit_power'), I_('taiko_low', 'taiko', gain=-2), I_('tanggu', 'tanggu'), I_('timp', 'timp'), I_('riser', 'revcym')
    oh = I_('orch_hit', 'orch_hit')
    xiao, ceh, cdz = Cp('xiao_c', 'xiao'), Cp('lead_erhu_c', 'erhu', gain=-4), Cp('lead_dizi_c', 'dizi', gain=-3)
    ccn, cvl = Cp('counter_erhu_c', 'erhu_v'), Cp('lead_violin_c', 'violin_solo')
    cgz, chp, cpp = Cp('guzheng_c', 'guzheng'), Cp('harp_c', 'harp'), Cp('pipa_c', 'pipa', gain=-2)
    cvn, cva, cvc = Cp('pad_vn_c', 'vn1'), Cp('pad_va_c', 'va'), Cp('pad_vc_c', 'vc', gain=4)
    cch, cpz, cbp = Cp('choir_ooh_c', 'choir_ooh'), Cp('vn_pizz_c', 'vn_pizz'), Cp('cb_pizz_c', 'cb_pizz', gain=6)
    ctk, cvt, chn = Cp('taiko_soft', 'taiko', gain=-3), Cp('vn_trem_c', 'vn_trem'), Cp('horn_soft', 'horn_solo')
    bells, wb = Bo('bells', 'bells'), Bo('woodblock', 'woodblock')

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

    # ================================================================== 1 MIST (0-8)  B pedal, ticking, the distant Wei call
    cb.add(s.at(0), 32, 35, 84); sub.add(s.at(0), 32, 35, 74)
    vctrem.add(s.at(0), 32, 47, 70); vctrem.dyn([(s.at(0), 40), (s.at(8), 100)])
    put(horn, s, 0, W['A1'], Am[3], vel=96)
    put(horn, s, 4, W['A2'], Am[3], vel=100)
    put(erh, s, 6, frag(A_['a1'], 4), Am[4], vel=72)
    for b in range(2, 8):
        taiko(tk, s, b, 'heart', 86 + 2 * b)
        wb.hits(s.at(b), 'x.......x.......' if b < 5 else 'x...x...x...x...', 72, 0.25, 46)
    for i, b in enumerate(range(4, 8)):
        tg.hits(s.at(b), ['x...x...x...x...', 'x.x.x.x.x.x.x.x.', 'xoxoxoxoxoxoxoxo', 'xxxxxxxxxxxxxxxx'][i], 60, 0.25, 46 + 8 * i)
    for b in (0, 2, 4, 6):
        bells.add(s.at(b), 4, h.at(s.at(b) + 0.01).tones_in(66, 78)[b // 2 % 2], 56)
    pads(pad, s, 0, 8, 47, 69, 3, vel=78)
    pad.dyn([(s.at(0), 55), (s.at(7), 100), (s.at(8), 90)])
    rv.add(s.at(6), 8, 60, 70)
    fill(kit, s, 7, 'snare', beat=2.0, vel=84)
    put(xiao, s, 0, W['A1'], Am[3], vel=76); put(xiao, s, 4, W['A2'], Am[3], vel=80)
    put(cdz, s, 6, frag(A_['a1'], 4), Am[4], vel=68)
    calm_bed(0, 8, pv=58, arp=0.5, av=54, pz='x.x.x.x.x.x.x.x.', pzv=50, tkp='heart', tkv=66, wbp='x...............', wbv=1)
    pads  # (kept for readability)
    cch.add(s.at(4), 16, 59, 40); cch.add(s.at(4), 16, 62, 40); cch.add(s.at(4), 16, 66, 40)
    cch.dyn([(s.at(4), 40), (s.at(8), 100)])
    for p_ in (cvn, cva, cvc):
        p_.dyn([(s.at(0), 55), (s.at(7), 95), (s.at(8), 85)])

    # ================================================================== 2 WALL A (8-24)  theme A twice: horn, then erhu with slides; relentless 16ths
    w0 = 8
    put(horn, s, w0, THEME_A, Am[3], vel=92)
    put(erh, s, w0 + 8, slides(THEME_A_H, 3), Am[4], vel=92)
    put(vn1, s, w0 + 12, ' '.join([A_['b1'], A_['b2h']]), Am[4], vel=84)
    put(hsec, s, w0 + 8, A_COUNTER, Am[3], vel=74)
    ostinato(vao, s, w0, w0 + 16, ['XxxXxxXxXxxXxxXx'] * 3 + ['XxxXxxXxXxxXoxxx'], 48, 66, 'zig', vel=62)
    ostinato(vco, s, w0 + 8, w0 + 16, ['X.xX.xX.X.xX.xX.', 'X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=66)
    bassline(bass, s, w0, w0 + 8, 'half', vel=86)
    bassline(bass, s, w0 + 8, w0 + 16, 'pump8', vel=90)
    for b in range(w0, w0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2.0, r_, 80); cb.add(s.at(b, 2), 2.0, r_, 70)
    pads(pad, s, w0, w0 + 16, 47, 69, 3, vel=58)
    for b in range(w0, w0 + 16):
        last = (b - w0) % 4 == 3
        taiko(tk, s, b, 'drive' if last else 'march', 84 + (6 if b >= w0 + 8 else 0))
        drum(kit, s, b, 'wall2' if last else 'wall', 88 + (6 if b >= w0 + 8 else 0))
        tg.hits(s.at(b), 'x.xo.xx.x.xo.xxx', 60, 0.25, 56 if b < w0 + 8 else 66)
    for b in (w0 + 3, w0 + 7, w0 + 11):
        fill(kit, s, b, 'tom', beat=3.0, vel=96)
    fill(kit, s, w0 + 15, 'snare', beat=2.0, vel=104)
    kit.add(s.at(w0), 3, D['CR'], 108); kit.add(s.at(w0 + 8), 3, D['CR'], 100)
    for b in (w0 + 3, w0 + 7, w0 + 11, w0 + 15):
        c = h.at(s.at(b, 2) + 0.01)
        gliss(pip, s.at(b, 2.5), c, 57, 9, 0.125, True, 55, 100, 0.5)
        gliss(guz, s.at(b, 3), c, 52, 11, 0.125, b % 8 != 3, 50, 92, 0.9)
    for b in (w0 + 8, w0 + 12):
        pip.line(s.at(b), '[F#3,B3]%/1 [F#3,B3]%/1 [D3,A3]%/2', vel=70)
    for b in (w0, w0 + 8):
        bstl.add(s.at(b), 1.5, 47, 100); bstl.add(s.at(b), 1.5, 54, 100)
    bells.add(s.at(w0), 4, 71, 58); bells.add(s.at(w0 + 8), 4, 78, 58)
    # calm
    put(ceh, s, w0, slides(THEME_A, 3), Am[4], vel=70)
    put(cdz, s, w0 + 8, trills(THEME_A_H, 1.4), Am[4], vel=70)
    put(xiao, s, w0 + 8, A_COUNTER, Am[3], vel=64)
    calm_bed(w0, w0 + 16, pv=50)
    for b in (w0 + 3, w0 + 7, w0 + 11, w0 + 15):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 12, 0.125, True, 40, 85, 1.0)
    cch.add(s.at(w0 + 8), 16, 59, 44); cch.add(s.at(w0 + 8), 16, 62, 44); cch.add(s.at(w0 + 8), 16, 66, 44)

    # ================================================================== 3 WALL B (24-40)  pass 3: trumpet + violins, Wei motif in trombone; pass 4: a1 climbs
    x0 = 24
    ER_C = "1'/3 7/1  6/2 5/2  5/4  4/2 5/2  3/3 4/1  2/2 3/2  4/4  5/4"
    put(trp, s, x0, THEME_A_H, Am[4], vel=100)
    put(vn1, s, x0, THEME_A_H, Am[5], vel=88)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(x0), t1=s.at(x0 + 8))
    put(erh, s, x0, slides(ER_C, 2), Am[4], vel=88)
    put(trb, s, x0, W['A1'], Am[3], vel=96); put(trb, s, x0 + 2, W['A2'], Am[3], vel=100)
    put(trb, s, x0 + 4, W['B'], Am[2], vel=100)
    put(suo, s, x0 + 4, slides("r/2 3'/.5 2'/.5 1'/1  r/4  r/2 5/.5 6/.5 7/1  1'/2 7/1 6/1", 2), Am[4], vel=92)
    sqs = [0, 2, 3, 4]
    for i, k in enumerate(sqs):
        b = x0 + 8 + 2 * i
        put(trp, s, b, seq(A_['a1'], k), Am[4], vel=98 + 3 * i)
        put(vn1, s, b, seq(A_['a1'], k), Am[5], vel=88 + 4 * i)
        put(hsec, s, b, seq(A_['a1'], k), Am[3], vel=84 + 4 * i)
        put(trb, s, b, frag(seq(aug(W['A1'], 2.0), k), 8), Am[2], vel=96)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(x0 + 8), t1=s.at(x0 + 16))
    ostinato(vao, s, x0, x0 + 16, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=72)
    ostinato(vn2o, s, x0 + 8, x0 + 16, ['XxxXxxXxXxxXxxXx'], 55, 74, 'fifth', vel=70)
    ostinato(vco, s, x0, x0 + 16, ['X.xX.xX.X.xX.xXx', 'XxxXxxX.XxxXxxXx'], 36, 55, 'fifth', vel=74)
    bassline(bass, s, x0, x0 + 8, 'pump8', vel=94)
    bassline(bass, s, x0 + 8, x0 + 16, 'drive16', vel=92)
    for b in range(x0, x0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 86); cb.add(s.at(b, 2), 2, r_, 80)
    riff(gm, s, x0, x0 + 8, ['X.xxx.xxx.xxx.xx'] * 3 + ['X.xxx.xxX.xxx.xx'], 47, 'r', vel=88)
    riff(gm, s, x0 + 8, x0 + 16, ['XxxXxxXxXxxXxxXx'], 47, 'r', vel=92)
    riff(gd, s, x0 + 2, x0 + 16, ['X...............', '....X...X......x'], 47, '5', vel=88, sus=True)
    riff(gd2, s, x0 + 2, x0 + 16, ['X...............', '....X...X......x'], 47, '5', vel=88, sus=True)
    pads(pad, s, x0, x0 + 16, 47, 69, 3, vel=64)
    for t0_, t1_, c in segs(s, x0 + 8, x0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            choir.add(t0_, t1_ - t0_, q, 78)
    choir.dyn([(s.at(x0 + 8), 70), (s.at(x0 + 16), 110)])
    for b in range(x0, x0 + 16):
        drum(kit, s, b, 'wallb' if b < x0 + 8 else 'push', 92 + (6 if b >= x0 + 8 else 0))
        taiko(tk, s, b, 'drive' if b < x0 + 8 else 'gallop', 90)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 62)
    for b in (x0 + 3, x0 + 7, x0 + 11):
        fill(kit, s, b, 'tom', beat=2.0, vel=100)
    kit.add(s.at(x0), 3, D['CR'], 112); kit.add(s.at(x0 + 8), 3, D['CR'], 114); kit.add(s.at(x0 + 4), 2, D['CR'], 100)
    tmp.roll(s.at(x0 + 7, 2), s.at(x0 + 8), 35, 50, 100, 0.125)
    tmp.roll(s.at(x0 + 14), s.at(x0 + 15, 2), 35, 60, 112, 0.125)
    for b in (x0, x0 + 4, x0 + 8, x0 + 12):
        for q in (47, 54, 59):
            bst.add(s.at(b), 0.75, q, 100)
    for b in range(x0 + 8, x0 + 16, 2):
        c = h.at(s.at(b) + 0.01)
        tn = c.tones_in(52, 64)
        pip.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=78)
    for b in (x0 + 3, x0 + 7):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 54, 12, 0.125, True, 55, 100, 0.9)
    rv.add(s.at(x0 + 12), 16, 60, 70)
    # calm
    put(cdz, s, x0, trills(THEME_A_H, 1.4), Am[5], vel=76)
    put(ceh, s, x0, slides(THEME_A_H, 3), Am[4], vel=78)
    put(ccn, s, x0, slides(ER_C, 2), Am[4], vel=70)
    for i, k in enumerate(sqs):
        b = x0 + 8 + 2 * i
        put(cdz, s, b, seq(A_['a1'], k), Am[5 if k <= 2 else 4], vel=74 + 4 * i)
        put(ceh, s, b, slides(seq(A_['a1'], k), 3), Am[4], vel=76 + 4 * i)
    calm_bed(x0, x0 + 16, pv=58, av=52, pzv=52, tkp='march', tkv=72, wbv=48)
    for b in range(x0 + 8, x0 + 16, 2):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 64)
        cpp.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=70)
    for b in (x0 + 3, x0 + 7, x0 + 11):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 12, 0.125, True, 45, 95, 1.0)
    for q in (59, 62, 66):
        cch.add(s.at(x0 + 8), 32, q, 50)
    cvt.add(s.at(x0 + 12), 16, 71, 60); cvt.add(s.at(x0 + 12), 16, 66, 60)
    bells.add(s.at(x0), 4, 78, 60); bells.add(s.at(x0 + 8), 4, 78, 62)

    # ================================================================== 4 LAMENT (40-52)  everything drops but one drum, then theme C on erhu (int: erhu + cello)
    l0 = 40
    for b in range(l0, l0 + 12):
        taiko(tk, s, b, 'heart' if b < l0 + 8 else 'beat', 96 if b < l0 + 2 else 84)
    for b in (l0, l0 + 2):
        bells.add(s.at(b), 4, 71, 62)
    put(erh, s, l0 + 2, slides(C_, 2), Am[4], vel=104)
    put(cel, s, l0 + 6, frag(C_, 16, 16), Am[3], vel=98)
    put(horn, s, l0 + 10, W['cell'], Am[3], vel=60); put(horn, s, l0 + 11, seq(W['cell'], 1), Am[3], vel=66)
    sub.add(s.at(l0 + 2), 32, 35, 74)
    pads(pad, s, l0 + 2, l0 + 12, 47, 69, 3, vel=78); pad.dyn([(s.at(l0 + 2), 50), (s.at(l0 + 6), 70), (s.at(l0 + 12), 110)])
    for t0_, t1_, c in segs(s, l0 + 6, l0 + 12):
        hsec.add(t0_, t1_ - t0_, c.tones_in(52, 64)[0], 80); hsec.add(t0_, t1_ - t0_, c.tones_in(52, 66)[-1], 80)
    for b in range(l0 + 2, l0 + 10):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 66)
        pip.add(s.at(b), 0.6, tn[0], 76); pip.add(s.at(b, 2), 0.6, tn[-1], 70)
        if b >= l0 + 6:
            gliss(guz, s.at(b, 3), h.at(s.at(b, 3) + 0.01), 50, 8, 0.25, False, 40, 70, 1.2)
    tmp.roll(s.at(l0 + 10), s.at(l0 + 12), 35, 40, 96, 0.125)
    vtrem.add(s.at(l0 + 10), 8, 71, 50); vtrem.add(s.at(l0 + 10), 8, 66, 50)
    vtrem.dyn([(s.at(l0 + 10), 40), (s.at(l0 + 12), 100)])
    tn = None
    # calm lament: violin solo + erhu answer, harp, soft strings
    put(cvl, s, l0 + 2, C_, Am[4], vel=64) if False else None
    put(ceh, s, l0 + 2, slides(C_, 2), Am[4], vel=82)
    put(cdz, s, l0 + 6, frag(C_, 16, 16), Am[4], vel=70)
    put(xiao, s, l0 + 10, W['cell'], Am[3], vel=58); put(xiao, s, l0 + 11, seq(W['cell'], 1), Am[3], vel=62)
    pads(cvn, s, l0 + 2, l0 + 12, 59, 76, 3, 58); pads(cva, s, l0 + 2, l0 + 12, 48, 66, 2, 58); pads(cvc, s, l0 + 2, l0 + 12, 38, 57, 2, 62)
    for b in range(l0 + 2, l0 + 12):
        for t0_, t1_, c in segs(s, b, b + 1):
            chp.arp(t0_, t1_, c, 47, 90, rate=0.5, vel=54 + (8 if b >= l0 + 6 else 0), pattern='updown')
    for q in (59, 62, 66):
        cch.add(s.at(l0 + 6), 24, q, 54)
    cch.dyn([(s.at(l0 + 6), 36), (s.at(l0 + 12), 100)])
    for b in range(l0, l0 + 12):
        taiko(ctk, s, b, 'heart', 76)
    cvt.add(s.at(l0 + 10), 8, 71, 44); cvt.add(s.at(l0 + 10), 8, 66, 44); cvt.dyn([(s.at(l0 + 10), 36), (s.at(l0 + 12), 100)])

    # ================================================================== 5 RESOLVE (52-58)  the call (horn, trumpet), accelerating ostinato, general pause
    r0 = 52
    put(horn, s, r0, W['A1'], Am[3], vel=96)
    put(trp, s, r0 + 2, W['A2'], Am[4], vel=100)
    put(horn, s, r0 + 4, W['cell'], Am[3], vel=104); put(trp, s, r0 + 5, seq(W['cell'], 2), Am[4], vel=108)
    ostinato(vao, s, r0, r0 + 6, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=70)
    ostinato(vn2o, s, r0 + 2, r0 + 6, ['XxxXxxXxXxxXxxXx'], 55, 74, 'arp', vel=70)
    ostinato(vco, s, r0, r0 + 6, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=74)
    bassline(bass, s, r0, r0 + 2, 'pump8', vel=90); bassline(bass, s, r0 + 2, r0 + 6, 'drive16', vel=94)
    for b in range(r0, r0 + 6):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 88); cb.add(s.at(b, 2), 2, r_, 84)
    riff(gm, s, r0 + 2, r0 + 6, ['XxxXxxXxXxxXxxXx'], 47, 'r', vel=90)
    pads(pad, s, r0, r0 + 6, 47, 69, 3, vel=62); pad.dyn([(s.at(r0), 70), (s.at(r0 + 6), 115)])
    for b in range(r0, r0 + 6):
        taiko(tk, s, b, 'march' if b < r0 + 2 else 'gallop', 86 + 3 * (b - r0))
    drum(kit, s, r0, 'wall', 84); drum(kit, s, r0 + 1, 'wall', 88)
    drum(kit, s, r0 + 2, 'wallb', 92); drum(kit, s, r0 + 3, 'wallb', 96)
    kit.roll(s.at(r0 + 4), s.at(r0 + 5), D['S'], 60, 100, 0.25); kit.roll(s.at(r0 + 5), s.at(r0 + 6), D['S'], 80, 118, 0.125)
    tmp.roll(s.at(r0 + 3), s.at(r0 + 6), 35, 50, 118, 0.125)
    tg.roll(s.at(r0), s.at(r0 + 6), 60, 40, 112, 0.25)
    rv.add(s.at(r0), 24, 60, 80)
    for b in range(r0, r0 + 6):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 64)
        pip.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=70 + 4 * (b - r0))
        gliss(guz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 52, 10 + (b - r0), 0.0625 + 0.0 * b, True, 50, 100, 0.8)
    kit.add(s.at(r0), 3, D['CR'], 100)
    # calm
    put(xiao, s, r0, W['A1'], Am[3], vel=66)
    put(cdz, s, r0 + 2, W['A2'], Am[4], vel=70)
    put(ceh, s, r0 + 4, W['cell'], Am[4], vel=80); put(cdz, s, r0 + 5, seq(W['cell'], 2), Am[4], vel=84)
    calm_bed(r0, r0 + 6, pv=52, av=52, pz='xxxxxxxxxxxxxxxx', pzv=50, tkp='march', tkv=68, wbp='xxxxxxxxxxxxxxxx', wbv=44)
    for q in (59, 62, 66):
        cvt.add(s.at(r0), 24, q + 12, 50)
    cvt.dyn([(s.at(r0), 40), (s.at(r0 + 6), 120)])
    for b in range(r0, r0 + 6):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 64)
        cpp.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % ((name_of(tn[0]), name_of(tn[-1])) * 2), vel=60 + 4 * (b - r0))
        gliss(cgz, s.at(b, 2), h.at(s.at(b, 2) + 0.01), 52, 11, 0.0625, True, 40, 95, 0.8)
    for q in (59, 62, 66):
        cch.add(s.at(r0), 24, q, 52)
    cch.dyn([(s.at(r0), 44), (s.at(r0 + 6), 110)])

    # ================================================================== 6 SORTIE (58-74)  D major: theme B in trumpet + violins; Wei motif against it
    z0 = 58
    D_ER = "5/2 6/1 5/1  5/2 7/2  6/2 5/1 4/1  5/2 3/2  3/2 1'/2  2'/2 1'/1 6/1  1'/2 b6/2  b7/4"
    put(trp, s, z0, B_['p1'], Dm[4], vel=102); put(trp, s, z0 + 4, B_['p2'], Dm[4], vel=104)
    put(trp, s, z0 + 8, B_['p1'], Dm[4], vel=106); put(trp, s, z0 + 12, B_['p2'], Dm[4], vel=108)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(z0), t1=s.at(z0 + 16))
    put(horn, s, z0, B_['p1'], Dm[3], vel=96); put(horn, s, z0 + 4, B_['p2'], Dm[3], vel=98)
    put(vn1, s, z0, B_['p1'], Dm[4], vel=84); put(vn1, s, z0 + 4, B_['p2'], Dm[4], vel=86)
    put(vn1, s, z0 + 8, B_['p1'], Dm[5], vel=100); put(vn1, s, z0 + 12, B_['p2'], Dm[5], vel=102)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(z0), t1=s.at(z0 + 16))
    put(pic, s, z0 + 8, B_['p1'], Dm[5], vel=90); put(pic, s, z0 + 12, B_['p2'], Dm[5], vel=92)
    put(suo, s, z0 + 8, slides(B_['p1'], 3), Dm[4], vel=96); put(suo, s, z0 + 12, slides(B_['p2'], 3), Dm[4], vel=98)
    put(erh, s, z0, slides(D_ER, 2), Dm[5], vel=92)
    # Wei motif in D major as countersubject: trombone (A1, A2, B), tuba answers in the second pass with the cell
    put(trb, s, z0, W['A1'], Dm[3], vel=100); put(trb, s, z0 + 2, W['A2'], Dm[3], vel=102); put(trb, s, z0 + 4, W['B'], Dm[3], vel=104)
    put(trb, s, z0 + 8, aug(W['A1'], 2.0), Dm[3], vel=100); put(trb, s, z0 + 12, W['B'], Dm[3], vel=104)
    ostinato(vao, s, z0, z0 + 16, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=70)
    ostinato(vn2o, s, z0 + 8, z0 + 16, ['XxxXxxXxXxxXxxXx'], 55, 74, 'fifth', vel=64)
    ostinato(vco, s, z0, z0 + 16, ['X.xX.xX.X.xX.xXx', 'XxxXxxX.XxxXxxXx'], 36, 55, 'fifth', vel=72)
    bassline(bass, s, z0, z0 + 8, 'sync', vel=94); bassline(bass, s, z0 + 8, z0 + 16, 'gallop', vel=94)
    bassline(tuba, s, z0, z0 + 16, 'half', lo=30, hi=50, vel=84)
    for b in range(z0, z0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 88); cb.add(s.at(b, 2), 2, r_, 84)
    riff(gm, s, z0, z0 + 16, ['X..xX..xX..xX.xx', 'X..xX..xX..xXxxx'], 40, 'r', vel=90)
    riff(gd, s, z0, z0 + 16, ['X.......X.......', 'X...X...X...X...'], 40, '5', vel=88, sus=True)
    riff(gd2, s, z0, z0 + 16, ['X.......X.......', 'X...X...X...X...'], 40, '5', vel=88, sus=True)
    pads(pad, s, z0, z0 + 16, 47, 69, 3, vel=66)
    for t0_, t1_, c in segs(s, z0 + 4, z0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            choir.add(t0_, t1_ - t0_, q, 80)
    choir.dyn([(s.at(z0 + 4), 80), (s.at(z0 + 16), 112)])
    for b in range(z0, z0 + 16):
        drum(kit, s, b, 'charge' if b < z0 + 8 else 'gallop', 96)
        taiko(tk, s, b, 'gallop' if b < z0 + 8 else 'drive', 92)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 64)
    for b in (z0 + 3, z0 + 7, z0 + 11, z0 + 14):
        fill(kit, s, b, 'tom', beat=2.0, vel=104)
    for b in (z0, z0 + 4, z0 + 8, z0 + 12):
        kit.add(s.at(b), 3, D['CR'], 112)
    tmp.roll(s.at(z0 + 6, 2), s.at(z0 + 7, 2), 35, 60, 110, 0.125)
    for b in (z0, z0 + 8):
        for q in (50, 57, 62, 66):
            bst.add(s.at(b), 1.5, q, 108)
    for b in (z0 + 1, z0 + 5, z0 + 9, z0 + 13):
        pip.line(s.at(b), '[%s,%s]%%/2 [%s,%s]%%/2' % (('F#3', 'D4') * 2 if b % 2 else ('A3', 'F#4') * 2), vel=76) if False else None
    for b in range(z0, z0 + 16):
        tn = h.at(s.at(b) + 0.01).tones_in(50, 66)
        pip.line(s.at(b), '[%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5' % ((name_of(tn[0]), name_of(tn[-1])) * 4), vel=74 + (6 if b >= z0 + 8 else 0))
    for b in (z0 + 3, z0 + 7, z0 + 11, z0 + 15):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 55, 100, 0.9)
    oh.add(s.at(z0), 1.0, 38, 118); oh.add(s.at(z0), 1.0, 50, 118); oh.add(s.at(z0), 1.0, 57, 118)
    # calm
    put(ceh, s, z0, slides(B_['p1'] + ' ' + B_['p2'], 3), Dm[4], vel=76)
    put(cvl, s, z0 + 8, B_['p1'] + ' ' + B_['p2'], Dm[4], vel=70)
    put(cdz, s, z0 + 8, trills(B_['p1'] + ' ' + B_['p2'], 1.8), Dm[5], vel=70)
    put(ccn, s, z0, slides(D_ER, 2), Dm[5], vel=64) if False else None
    put(chn, s, z0, W['A1'], Dm[3], vel=70); put(chn, s, z0 + 2, W['A2'], Dm[3], vel=72); put(chn, s, z0 + 4, W['B'], Dm[3], vel=74)
    put(chn, s, z0 + 8, aug(W['A1'], 2.0), Dm[3], vel=70)
    calm_bed(z0, z0 + 16, pv=60, av=54, pzv=54, tkp='drive', tkv=74, wbv=48, pz='x.xxx.xxx.xxx.xx')
    for b in (z0 + 3, z0 + 7, z0 + 11, z0 + 15):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 45, 95, 1.0)
    for t0_, t1_, c in segs(s, z0, z0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            cch.add(t0_, t1_ - t0_, q, 58)
    for b in range(z0, z0 + 16):
        tn = h.at(s.at(b) + 0.01).tones_in(50, 66)
        cpp.line(s.at(b), '[%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5' % ((name_of(tn[0]), name_of(tn[-1])) * 4), vel=64)
    bells.add(s.at(z0), 4, 74, 62); bells.add(s.at(z0 + 8), 4, 81, 62)

    # ================================================================== 7 MELEE (74-90)  A (augmented, low) against B-head (high); then B-head climbs over a rising bass
    m0 = 74
    L1 = aug(A_['a1'], 2.0) + ' ' + aug(A_['b1'], 2.0)
    put(trp, s, m0, M1_TOP, Am[4], vel=104)
    put(vn1, s, m0, M1_TOP, Am[4], vel=92)
    put(pic, s, m0, M1_TOP, Am[5], vel=84)
    put(trb, s, m0, L1, Am[3], vel=100)
    put(horn, s, m0, L1, Am[2], vel=100)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(m0), t1=s.at(m0 + 8))
    put(suo, s, m0, slides("r/4 r/4  r/2 5/.5 6/.5 7/1  1'/4  r/2 4'/1 3'/.5 2'/.5  r/4  1'/2 7/1 6/1  5/3 r/1", 2), Am[4], vel=96) if False else None
    put(suo, s, m0, slides("r/8  r/2 5/.5 6/.5 7/1  1'/4  r/2 3'/1 2'/.5 1'/.5  r/4  1'/2 7/1 6/1  5/3 r/1", 2), Am[4], vel=96)
    mk = [0, 2, 3, 4, 5, 6]
    for i, k in enumerate(mk):
        b = m0 + 8 + i
        put(trp, s, b, seq(BH, k), Am[3], vel=104 + i)
        put(vn1, s, b, seq(BH, k), Am[4], vel=94 + 2 * i)
        put(hsec, s, b, seq(BH, k), Am[3], vel=88 + 2 * i, beat=2) if False else None
        put(trb, s, b, "1/1.5 1/.5 4/2", Am[3], vel=100, steps=k)
    put(trp, s, m0 + 14, "1'/4", Am[3], vel=112); put(trp, s, m0 + 15, "1'/2", Am[3], vel=112)
    put(vn1, s, m0 + 14, "1'/4", Am[4], vel=104); put(vn1, s, m0 + 15, "1'/2", Am[4], vel=104)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(m0), t1=s.at(m0 + 16))
    put(erh, s, m0 + 8, "~5/4 ~7/4 ~1'/4 ~2'/4 ~3'/4 ~4'/4 ~5'/4 ~5'/2", Am[4], vel=92)
    ostinato(vao, s, m0, m0 + 16, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=74)
    ostinato(vn2o, s, m0, m0 + 16, ['XxxXxxXxXxxXxxXx'], 55, 74, 'fifth', vel=68)
    ostinato(vco, s, m0, m0 + 16, ['X.xX.xX.X.xX.xXx', 'XxxXxxX.XxxXxxXx'], 36, 55, 'fifth', vel=76)
    bassline(bass, s, m0, m0 + 8, 'sync', vel=96); bassline(bass, s, m0 + 8, m0 + 16, 'walk', vel=100)
    bassline(tuba, s, m0, m0 + 16, 'half', lo=30, hi=50, vel=86)
    for b in range(m0, m0 + 16):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 90); cb.add(s.at(b, 2), 2, r_, 86)
    riff(gm, s, m0, m0 + 8, ['XxxXxxXxXxxXxxXx'], 47, 'r', vel=94)
    riff(gm, s, m0 + 8, m0 + 16, ['X.xxX.xxX.xxX.xx'], 47, 'r', vel=94)
    riff(gd, s, m0, m0 + 16, ['X.......X.......', 'X...X...X...X...'], 47, '5', vel=92, sus=True)
    riff(gd2, s, m0, m0 + 16, ['X.......X.......', 'X...X...X...X...'], 47, '5', vel=92, sus=True)
    pads(pad, s, m0, m0 + 16, 47, 69, 3, vel=68)
    for t0_, t1_, c in segs(s, m0, m0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            choir.add(t0_, t1_ - t0_, q, 82)
    for b in range(m0, m0 + 16):
        drum(kit, s, b, 'dbl' if b < m0 + 8 else 'gallop', 100)
        taiko(tk, s, b, 'drive', 94)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    for b in (m0 + 3, m0 + 7, m0 + 11, m0 + 13):
        fill(kit, s, b, 'tom', beat=2.0, vel=106)
    for b in (m0, m0 + 4, m0 + 8, m0 + 10, m0 + 12):
        kit.add(s.at(b), 3, D['CR'], 114)
    tmp.roll(s.at(m0 + 7, 2), s.at(m0 + 8), 35, 60, 112, 0.125)
    for b in range(m0, m0 + 16):
        tn = h.at(s.at(b) + 0.01).tones_in(50, 66)
        pip.line(s.at(b), '[%s,%s]%%/4' % (name_of(tn[0]), name_of(tn[-1])), vel=74) if b % 2 == 0 else None
    for b in (m0 + 3, m0 + 7, m0 + 11, m0 + 13):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 55, 100, 0.9)
    rv.add(s.at(m0 + 11), 20, 60, 80)
    # calm
    put(cdz, s, m0, M1_TOP, Am[4], vel=74)
    put(cvl, s, m0, M1_TOP, Am[4], vel=66)
    put(ceh, s, m0 + 8, "~5/4 ~7/4 ~1'/4 ~2'/4 ~3'/4 ~4'/4 ~5'/4 ~5'/2", Am[4], vel=74)
    put(chn, s, m0, L1, Am[3], vel=66) if False else None
    for i, k in enumerate(mk):
        put(cdz, s, m0 + 8 + i, seq(BH, k), Am[4], vel=80 + i) if False else None
        put(cvl, s, m0 + 8 + i, seq(BH, k), Am[4], vel=70 + 2 * i)
    calm_bed(m0, m0 + 16, pv=62, av=56, pzv=56, tkp='drive', tkv=76, wbv=50, pz='xxxxxxxxxxxxxxxx')
    for t0_, t1_, c in segs(s, m0, m0 + 16):
        for q in c.tones_in(52, 72)[:3]:
            cch.add(t0_, t1_ - t0_, q, 56)
    for b in (m0 + 3, m0 + 7, m0 + 11, m0 + 13):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 13, 0.125, True, 45, 95, 1.0)
    cvt.add(s.at(m0 + 12), 16, 71, 60)
    put(chn, s, m0, L1, Am[3], vel=62)

    # ================================================================== 8 FINAL (90-104)  E major, the biggest statement; Wei motif augmented in the bass; coda sequence
    f0 = 90
    D_ER2 = "5/2 6/1 5/1  5/2 7/2  6/2 5/1 4/1  5/2 3/2  3/2 1'/2  2'/2 1'/1 6/1  1'/2 b6/2  b7/4"
    put(trp, s, f0, B_['p1'], Em[4], vel=108); put(trp, s, f0 + 4, B_['p2'], Em[4], vel=110)
    put(vn1, s, f0, B_['p1'], Em[5], vel=104); put(vn1, s, f0 + 4, B_['p2'], Em[5], vel=106)
    put(pic, s, f0, B_['p1'], Em[5], vel=88); put(pic, s, f0 + 4, B_['p2'], Em[5], vel=90)
    put(horn, s, f0, B_['p1'], Em[3], vel=104); put(horn, s, f0 + 4, B_['p2'], Em[3], vel=106)
    put(suo, s, f0, slides(B_['p1'], 3), Em[4], vel=100); put(suo, s, f0 + 4, slides(B_['p2'], 3), Em[4], vel=102)
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 8))
    put(erh, s, f0, slides(D_ER2, 2), Em[5], vel=96)
    put(trb, s, f0, aug(W['A1'], 2.0), Em[2], vel=104); put(trb, s, f0 + 4, aug(W['A2'], 2.0), Em[2], vel=106)
    # coda: B head climbs over E B/D# C#m A B7 E; Wei cell in the brass
    ck = [0, 4, 5, 3, 4]
    for i, k in enumerate(ck):
        b = f0 + 8 + i
        put(trp, s, b, seq(BH, k), Em[4], vel=112)
        put(vn1, s, b, seq(BH, k), Em[5], vel=108) if k <= 4 else put(vn1, s, b, seq(BH, k), Em[4], vel=108)
        put(horn, s, b, seq(BH, k), Em[3], vel=108)
        put(trb, s, b, "1/1.5 1/.5 4/2", Em[3], vel=104, steps=k)
    put(trp, s, f0 + 13, "1'/4", Em[4], vel=116); put(vn1, s, f0 + 13, "1'/4", Em[5], vel=110); put(horn, s, f0 + 13, "1'/4", Em[3], vel=112)
    put(erh, s, f0 + 8, "~5/2 ~7/2 ~1'/4 ~3'/2 ~2'/2 ~1'/2 ~3'/2 ~5'/4", Em[4], vel=96) if False else None
    put(erh, s, f0 + 8, "~3'/2 ~5'/2 ~6'/4 ~5'/2 ~3'/2 ~2'/2 ~3'/2 ~5'/4", Em[4], vel=96)
    vn2.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8, t0=s.at(f0), t1=s.at(f0 + 14))
    hsec.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=s.at(f0 + 8), t1=s.at(f0 + 14))
    ostinato(vao, s, f0, f0 + 14, ['XxxXxxXxXxxXxxXx'], 48, 66, 'zig', vel=76)
    ostinato(vn2o, s, f0 + 8, f0 + 14, ['XxxXxxXxXxxXxxXx'], 55, 76, 'arp', vel=70)
    ostinato(vco, s, f0, f0 + 14, ['X.xX.xX.X.xX.xXx'], 36, 55, 'fifth', vel=78)
    bassline(bass, s, f0, f0 + 8, 'pump8', lo=28, vel=98); bassline(bass, s, f0 + 8, f0 + 13, 'gallop', lo=28, vel=100)
    bassline(tuba, s, f0, f0 + 14, 'half', lo=28, hi=50, vel=88)
    for b in range(f0, f0 + 14):
        r_ = _root(h.at(s.at(b) + 0.01), 28)
        cb.add(s.at(b), 2, r_, 92); cb.add(s.at(b, 2), 2, r_, 88)
    riff(gm, s, f0 + 8, f0 + 13, ['XxxXxxXxXxxXxxXx'], 40, 'r', vel=96)
    riff(gd, s, f0, f0 + 13, ['X.......X.......', 'X...............'], 40, '5', vel=94, sus=True)
    riff(gd2, s, f0, f0 + 13, ['X.......X.......', 'X...............'], 40, '5', vel=94, sus=True)
    pads(pad, s, f0, f0 + 14, 47, 71, 3, vel=70)
    for t0_, t1_, c in segs(s, f0, f0 + 14):
        for q in c.tones_in(52, 76)[:4]:
            choir.add(t0_, t1_ - t0_, q, 88)
    for t0_, t1_, c in segs(s, f0, f0 + 14):
        for q in c.tones_in(36, 55)[:2]:
            choir_low_ = None
    for b in range(f0, f0 + 14):
        drum(kit, s, b, 'half' if b < f0 + 8 else 'charge', 102)
        taiko(tk, s, b, 'epic' if b < f0 + 8 else 'drive', 98)
        tg.hits(s.at(b), 'XoxoXoxoXoxoXoxo', 60, 0.25, 66)
    for b in (f0 + 3, f0 + 7, f0 + 10):
        fill(kit, s, b, 'tom', beat=2.0, vel=108)
    for b in (f0, f0 + 4, f0 + 8, f0 + 10, f0 + 12):
        kit.add(s.at(b), 3, D['CR'], 118)
    tmp.roll(s.at(f0 + 12), s.at(f0 + 13), 40, 60, 118, 0.125)
    for b in (f0, f0 + 8, f0 + 13):
        for q in (40, 47, 52, 56, 59):
            bst.add(s.at(b), 3.5 if b == f0 + 13 else 1.5, q + 12 if q < 45 else q, 112)
    for b in range(f0, f0 + 13):
        tn = h.at(s.at(b) + 0.01).tones_in(52, 68)
        pip.line(s.at(b), '[%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5 [%s,%s]/.5 r/.5' % ((name_of(tn[0]), name_of(tn[-1])) * 4), vel=78)
    for b in (f0 + 3, f0 + 7, f0 + 11):
        gliss(guz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 14, 0.125, True, 55, 104, 0.9)
    oh.add(s.at(f0), 1.5, 40, 120); oh.add(s.at(f0), 1.5, 52, 120); oh.add(s.at(f0), 1.5, 59, 120)
    # calm final
    put(cvl, s, f0, B_['p1'] + ' ' + B_['p2'], Em[4], vel=78) if False else None
    put(cvl, s, f0, B_['p1'] + ' ' + B_['p2'], Em[5], vel=74)
    put(ceh, s, f0, slides(B_['p1'] + ' ' + B_['p2'], 3), Em[4], vel=80)
    put(cdz, s, f0, trills(B_['p1'] + ' ' + B_['p2'], 1.8), Em[5], vel=72)
    put(chn, s, f0, aug(W['A1'], 2.0), Em[3], vel=72); put(chn, s, f0 + 4, aug(W['A2'], 2.0), Em[3], vel=74)
    for i, k in enumerate(ck):
        b = f0 + 8 + i
        put(ceh, s, b, seq(BH, k), Em[4], vel=84)
    put(ceh, s, f0 + 13, "1'/4", Em[4], vel=86)
    put(ccn, s, f0 + 8, "~3'/2 ~5'/2 ~6'/4 ~5'/2 ~3'/2 ~2'/2 ~3'/2 ~5'/4", Em[4], vel=74)
    calm_bed(f0, f0 + 14, pv=64, av=58, pzv=56, tkp='epic', tkv=78, wbv=48, pz='x.x.x.x.x.x.x.x.')
    for t0_, t1_, c in segs(s, f0, f0 + 14):
        for q in c.tones_in(52, 76)[:4]:
            cch.add(t0_, t1_ - t0_, q, 64)
    for b in (f0 + 3, f0 + 7, f0 + 11):
        gliss(cgz, s.at(b, 2.5), h.at(s.at(b, 2) + 0.01), 52, 14, 0.125, True, 50, 100, 1.0)
    bells.add(s.at(f0), 8, 76, 64); bells.add(s.at(f0 + 13), 8, 76, 66)

    # ================================================================== 9 ASH (104-112)  the great chord thins out, E major turns to E minor, back to the B pedal
    a0 = 104
    for b in range(a0, a0 + 8):
        taiko(tk, s, b, 'heart', 94 - 2 * (b - a0))
        taiko(ctk, s, b, 'heart', 72)
    put(horn, s, a0 + 1, aug(W['cell'], 1.5), Am[3], vel=70); put(horn, s, a0 + 3, W['cell'], Am[3], vel=64); put(horn, s, a0 + 5, W['cell'], Am[3], vel=60)
    put(erh, s, a0 + 3, frag(slides(A_['a1'], 3), 8), Am[4], vel=64)
    put(xiao, s, a0 + 1, aug(W['cell'], 1.5), Am[3], vel=54); put(xiao, s, a0 + 3, W['cell'], Am[3], vel=52)
    put(ceh, s, a0 + 3, frag(slides(A_['a1'], 3), 8), Am[4], vel=60)
    pads(pad, s, a0, a0 + 8, 47, 69, 3, vel=80); pad.dyn([(s.at(a0), 100), (s.at(a0 + 8), 70)])
    calm_bed(a0 + 1, a0 + 8, pv=58, arp=0.5, av=52, pz='x...x...x...x...', pzv=50, tkp='heart', tkv=70, wbp='x.......x.......', wbv=50)
    pads(cvn, s, a0, a0 + 1, 59, 76, 3, 58); pads(cva, s, a0, a0 + 1, 48, 66, 2, 58); pads(cvc, s, a0, a0 + 1, 38, 57, 2, 60)
    for q in (59, 62, 66):
        cch.add(s.at(a0), 8, q, 50)
    for b in range(a0 + 4, a0 + 8):
        tg.hits(s.at(b), ['x...x...x...x...', 'x.x.x.x.x.x.x.x.', 'xoxoxoxoxoxoxoxo', 'xxxxxxxxxxxxxxxx'][b - a0 - 4], 60, 0.25, 34 + 7 * (b - a0 - 4))
    for b in range(a0, a0 + 4):
        drum(kit, s, b, 'ash', 70 - 8 * (b - a0))
    sub.add(s.at(a0 + 4), 16, 35, 70)
    vctrem.add(s.at(a0 + 4), 16, 47, 40); vctrem.dyn([(s.at(a0 + 4), 40), (s.at(a0 + 8), 100)])
    cb.add(s.at(a0 + 4), 16, 35, 76)
    rv.add(s.at(a0 + 6), 8, 60, 60)
    fill(kit, s, a0 + 7, 'snare', beat=2.0, vel=70)
    bells.add(s.at(a0), 8, 71, 56); bells.add(s.at(a0 + 4), 4, 66, 50)

    for b0_, b1_ in ((24, 40), (52, 58), (58, 74), (74, 90), (90, 104)):
        for b in range(b0_, b1_):
            for beat in (0, 2):
                t = s.at(b, beat)
                sub.add(t, 1.9, _root(h.at(t + 0.01), 24), 84)
    fill(kit, s, 73, 'tom', beat=2.0, vel=106); fill(kit, s, 88, 'snare', beat=1.0, vel=100); fill(kit, s, 103, 'tom', beat=1.0, vel=104)
    # ------------------------------------------------------------------ drop-outs (general pauses) and hits
    cut(s, 39, 2.0, 40, 0.0, keep=('taiko_low', 'taiko_soft'))
    cut(s, 57, 2.5, 58, 0.0)
    cut(s, 65, 3.0, 66, 0.0, keep=('kit',))
    cut(s, 81, 3.0, 82, 0.0)
    cut(s, 89, 2.0, 90, 0.0)
    kit.add(s.at(58), 3, D['CR'], 120)
    oh.add(s.at(66), 1.0, 38, 118); oh.add(s.at(66), 1.0, 50, 118); oh.add(s.at(66), 1.0, 57, 118)
    for b_ in (82, 90):
        kit.add(s.at(b_), 3, D['CR'], 120)

    # ------------------------------------------------------------------ vibrato, macros, cleanup, notes
    for p_ in (erh, ceh, ccn, cvl, cel):
        p_.auto_vib(1.2, 64)
    for p_ in (horn, trp, xiao, cdz, suo, chn, pic):
        p_.auto_vib(2.0, 40, delay=0.6)
    s.set_macro('int', [(0, .66), (7.5, .76), (8, .80), (23.5, .88), (24, .90), (38, 1.0), (40, .66), (49, .68), (51.5, .72), (52, .80), (57.5, 1.0),
                        (58, .94), (73.5, .95), (74, .97), (89.5, .98), (90, 1.0), (103.5, 1.0), (104, .90), (111, .70), (112, .66)])
    s.set_macro('calm', [(0, .62), (7.5, .72), (8, .76), (23.5, .84), (24, .86), (38, .96), (40, .62), (49, .66), (51.5, .70), (52, .76),
                         (57.5, .96), (58, .92), (73.5, .92), (74, .90), (89.5, .94), (90, 1.0), (103.5, 1.0), (104, .88), (111, .66), (112, .62)])
    for p_ in (trp, horn, vn1, vn2, hsec, erh, suo, pic, trb, ceh, cdz, cvl, xiao, ccn, chn):
        arches(s, p_)
    fit_range(s)
    for _ in range(2):
        declash(s, 'int', ('pad_str', 'choir_aah', 'gtr_dist', 'gtr_dist2', 'gtr_mute', 'lead_hornsec', 'lead_vn2', 'bells', 'brass_stab', 'brass_low_stab',
                           'tuba_bass', 'guzheng_i', 'pipa_i', 'vn_trem', 'vc_trem', 'solo_cello'))
        declash(s, 'calm', ('pad_vn_c', 'pad_va_c', 'pad_vc_c', 'choir_ooh_c', 'harp_c', 'guzheng_c', 'pipa_c', 'bells', 'vn_trem_c', 'cb_pizz_c', 'xiao_c'))
    s.parts = type(s.parts)((k, v) for k, v in s.parts.items() if v.notes)
    s.notes['form'] = ("mist 0-8 (B pedal, tick, distant Wei call) | wall_a 8-24 (theme A: horn, then erhu; 16th ostinato, taiko march) | "
                       "wall_b 24-40 (A in trumpet+violins, Wei motif in trombone, guitars; a1 climbs Bm-D-Em-F#m, accel, drop-out) | "
                       "lament 40-52 (one drum, then theme C on erhu+cello, 108 bpm) | resolve 52-58 (horn and trumpet call, accel 108-134, GP) | "
                       "sortie 58-74 (D major, theme B in trumpet+violins, Wei motif in the trombone, 136 bpm) | melee 74-90 (A augmented low against B head high; "
                       "B head climbs over a rising bass B-D-E-F#-G-A-B) | final 90-104 (E major, theme B, Wei augmented in trombone, coda) | ash 104-112 (E->Em, back to B pedal)")
    s.notes['development'] = ("sequence: a1 on 1,3,4,5 (bars 32-39) and B head on 1,3,4,5,6,7 (82-87); augmentation: A in low brass (74-81), Wei motif x2 (66, 90-97); "
                              "mode change: B aeolian -> D major (58) -> E major (90) -> E minor (105); countermelody: erhu long notes against A (24-31) and B (58-65); "
                              "fragmentation: Wei cell calls (50-57, 105-109); dialogue: horn/trumpet (52-57), trombone/suona (28-31); "
                              "instrument rotation for the main theme: horn, erhu, trumpet+violins, low brass+guitars, piccolo+suona; "
                              "moving bass: half, pump8, drive16, sync, gallop, walk (rising roots 82-89); drop-outs at 39, 57, 65, 81, 89")
    return s

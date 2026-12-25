"""battle_10: Wuzhang (234). Zhuge Liang's last campaign against the patient Sima Yi.  Shu motif, Bb ionian <-> G aeolian, 72-92 bpm, 4/4.
Original music. Themes: A = Zhuge's theme (noble, falling sighs), B = the dizi dance in the yu pentatonic (3+3+2), SHU = the kingdom motif (motifs.py).
The same degrees played in Bb ionian (heroic) and in G aeolian (tragic) give different intervals: that modal rotation is the main development device."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

SHU = motifs.SHU

# ------------------------------------------------------------------ diatonic transformations on scale-degree mini-notation
_NOTE = re.compile(r"^([~^]*)([b#]?)([1-9])([',]*)([t%.>]*)(?:/([0-9.]+))?(?:@(\d+))?$")
_REST = re.compile(r"^([r-])(?:/([0-9.]+))?$")


def _parse(text):
    out = []
    for tok in text.split():
        if tok == '|':
            continue
        m = _REST.match(tok)
        if m:
            out.append([m.group(1), None, '', float(m.group(2) or 1), '', None, ''])
            continue
        m = _NOTE.match(tok)
        if not m:
            raise ValueError('bad token ' + tok)
        pre, acc, d, octs, mods, dur, vel = m.groups()
        out.append(['n', int(d) - 1 + 7 * (octs.count("'") - octs.count(',')), acc, float(dur or 1), mods, vel, pre])
    return out


def _emit(items):
    toks = []
    for k, pos, acc, dur, mods, vel, pre in items:
        if k != 'n':
            toks.append(f"{k}/{dur:g}")
            continue
        o, dd = divmod(pos, 7)
        toks.append(f"{pre}{acc}{dd + 1}{chr(39) * o if o > 0 else ',' * (-o)}{mods}/{dur:g}" + (f"@{vel}" if vel else ''))
    return ' '.join(toks)


def seq(text, k):
    """diatonic sequence: every note k scale steps up (negative = down)"""
    it = _parse(text)
    for x in it:
        if x[0] == 'n':
            x[1] += k
    return _emit(it)


def inv(text, pivot=None):
    """diatonic inversion around the first note (or `pivot`, a scale position)"""
    it = _parse(text)
    ns = [x for x in it if x[0] == 'n']
    p = ns[0][1] if pivot is None else pivot
    for x in ns:
        x[1] = 2 * p - x[1]
    return _emit(it)


def stretch(text, f):
    it = _parse(text)
    for x in it:
        x[3] *= f
    return _emit(it)


def frag(text, a, b):
    return _emit(_parse(text)[a:b])


def slides(text, min_step=2):
    """erhu portamento: '~' on every note that is entered by a leap of at least min_step scale steps"""
    it, prev = _parse(text), None
    for x in it:
        if x[0] != 'n':
            prev = None if x[0] == 'r' else prev
            continue
        if prev is not None and abs(x[1] - prev) >= min_step and '~' not in x[6]:
            x[6] = '~' + x[6]
        prev = x[1]
    return _emit(it)


def length(text):
    return sum(x[3] for x in _parse(text) if '^' not in x[6])


# ------------------------------------------------------------------ material (degrees; 1 = tonic of the scale it is played in)
A1 = "1'/1.5 7/.5 6/2 5/1.5 6/.5 5/1 4/1 3/2 2/1 1/1 7,/1.5 1/.5 2/1 3/1"                               # a1  4 bars, ends open on the dominant
A2 = "1'/1.5 7/.5 6/1 5/1 5/1.5 6/.5 7/1 1'/1 2'/1.5 3'/.5 2'/1 1'/1 3'/1 2'/1 1'/1.5 r/.5"            # a2  4 bars, climbs, closes on the tonic
SIGH = "6/1.5 5/.5 4/2"                                                                                  # a3: A falling in sequence
A3 = ' '.join([seq(SIGH, 0), seq(SIGH, -1), seq(SIGH, -2), "7,/3 r/1"])
B1 = "5/1.5 7/1.5 1'/1 7/1.5 5/1.5 3/1 4'/1.5 3'/1.5 1'/1 5/1.5 2'/1.5 5/1"                            # B: yu pentatonic, 3+3+2 lilt (G aeolian)
B2 = "5/1.5 7/1.5 3'/1 1'/1.5 7/.5 6/1 5/1 4'/1.5 5'/.5 4'/1 3'/1 2'/2 4'/1 2'/1"
BC = "5/1.5 6/1.5 1'/1 6/1.5 5/1.5 3/1 3'/1.5 2'/1.5 1'/1 5/1.5 2'/1.5 5/1"                           # B in major (C ionian), against the Shu motif
HEAD = "1'/1.5 7/.5 6/2"                                                                                 # A's first bar, the fragment used in dialogue
CELL_D = stretch(SHU['cell'], 0.5)                                                                       # the Shu cell in diminution (2 beats)

for _t, _n in ((A1, 4), (A2, 4), (A3, 4), (B1, 4), (B2, 4), (BC, 4), (stretch(SHU['A1'], 2), 4), (SHU['A2'], 2)):
    assert abs(length(_t) - 4 * _n) < 1e-6, (_t, length(_t))


def build():
    s = Score('battle_10', 'Bb ionian <-> G aeolian', 72, title='Wuzhang: the last campaign', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'shu', 2, True, 8.0, 'hall', -8.0
    S = {}
    for nm, nb in (('dawn', 6), ('theme_a', 12), ('theme_b', 8), ('siege', 10), ('lamps', 6), ('build', 8), ('grand', 16), ('elegy', 4), ('coda', 4)):
        S[nm] = s.section(nm, nb)
    T, h = s.at, s.harmony
    sB4, sB3, sB2 = (Scale('Bb', 'ionian', o) for o in (4, 3, 2))
    sG4, sG3, sG2 = (Scale('G', 'aeolian', o) for o in (4, 3, 2))
    sC5, sC4 = (Scale('C', 'ionian', o) for o in (5, 4))
    s.allowed_pcs = sB4.pcs() | {4, 6, 11}      # + E and B for the C major lift (grand bars 12-15), F# for the D dominant

    # ================================================================== harmony
    h.add(S['dawn'], ['Gm', [(0, 'Gm'), (1, 'Gsus2'), (2, 'Gm')], 'Gm7', [(0, 'Eb/G'), (2, 'Cm/G')], [(0, 'Gm'), (3, 'Eb')], [(0, 'D7sus4'), (2, 'D7')]])
    h.add(S['theme_a'], [[(0, 'Bb'), (2, 'Gm7')], 'Ebadd9', 'Cm7', 'F',                       # a1
                         'Bb', 'Gm7', 'Cm7', [(0, 'F'), (2, 'Bb')],                           # a2
                         'Eb', [(0, 'F7/A'), (2, 'Gm/Bb')], 'Gm', [(0, 'D7sus4'), (2, 'D7')]])                     # a3: falling sequence, dominant of G
    h.add(S['theme_b'], ['Gm', 'Bb', 'Cm7', 'D', 'Gm', [(0, 'Eb'), (3, 'Bb/D')], 'Cm7', [(0, 'D7sus4'), (2, 'D7')]])
    h.add(S['siege'], [[(0, 'Gm7'), (2, 'Eb')], 'Cm7', 'Gm', 'F',
                       'Gm', 'Gm7', [(0, 'Gm'), (2, 'Eb')], 'D7',
                       'Eb', 'F'])
    h.add(S['lamps'], ['Gm7', 'Ebadd9', 'Gm/D', 'Gq4', 'Cq4', 'Gm7'])
    h.add(S['build'], ['Bb/F', 'Eb/F', 'Gm7/F', 'Cm7/F', 'Bb/F', 'F7sus4', 'F7sus4', 'F7'])
    h.add(S['grand'], [[(0, 'Bb'), (2, 'Gm7')], 'Ebadd9', 'Cm7', 'F',                         # a1
                       'Bb', 'Gm7', 'Cm7', [(0, 'F'), (2, 'Gm')],                             # a2, deceptive close on Gm
                       'Bb', [(0, 'Bb'), (2, 'Gm7'), (3, 'Cm7')], [(0, 'Bb'), (2, 'Gm')], [(0, 'F7sus4'), (2, 'F')],      # Shu A1+A2 in Bb, pivot F
                       'C', [(0, 'C'), (2, 'Am7'), (3, 'G')], [(0, 'C'), (3, 'F')], 'Cadd9'])   # the lift to C major
    h.add(S['elegy'], ['Gm', 'Eb', 'Gm', 'D7sus4'])
    h.add(S['coda'], ['Gm', [(0, 'Gm'), (1, 'Gsus2'), (2, 'Gm')], 'Cm/G', [(0, 'D7sus4'), (2, 'D')]])

    # ================================================================== tempo
    s.tempo.ramp(T(S['dawn'] + 4), T(S['theme_a']), 72, 80)
    s.tempo.ramp(T(S['siege'] + 6), T(S['siege'] + 8), 80, 84)
    s.tempo.ramp(T(S['siege'] + 8), T(S['siege'] + 9), 84, 86)
    s.tempo.ramp(T(S['siege'] + 9), T(S['lamps']), 86, 66)
    s.tempo.ramp(T(S['build']), T(S['grand']), 66, 88)
    s.tempo.ramp(T(S['grand'] + 11, 2), T(S['grand'] + 12), 88, 92)
    s.tempo.ramp(T(S['grand'] + 12), T(S['grand'] + 14), 92, 92)
    s.tempo.ramp(T(S['grand'] + 14), T(S['elegy']), 92, 66)
    s.tempo.ramp(T(S['elegy']), T(S['coda']), 66, 60)
    s.tempo.ramp(T(S['coda']), T(S['coda'] + 3), 60, 60)
    s.tempo.ramp(T(S['coda'] + 3), T(S['coda'] + 4), 60, 72)

    # ================================================================== helpers
    def L(p, bar, text, sc, vel=80, beat=0.0, o=0, st=0, sl=0.4, bars=None):
        if bars is not None:
            assert abs(length(text) - 4 * bars) < 1e-6, (p.name, bar, length(text), bars)
        return p.line(T(bar, beat), sc.mn(text, octave_shift=o, steps=st), vel=vel, slide_len=sl)

    def arc(p, b0, *vals, step=1.0):
        """expression shape per bar; values 50..127 are compressed into 78..120 so the quiet parts stay audible (the macro does the big arc)"""
        p.dyn([(T(b0 + i * step), 78 + (v - 50) * 0.55) for i, v in enumerate(vals)])

    def sounding(parts, t0, t1, dmin=0.5):
        out = set()
        for q in parts:
            for t, d, pitch, v in q.notes:
                if d >= dmin and t < t1 - 1e-6 and t + d > t0 + 1e-6 and pitch > 40:
                    out.add(pitch)
        return out

    def wgt(ch, p):
        d = (p - ch.root) % 12
        if p % 12 == ch.bass:
            return 1.6
        if d in (3, 4):
            return 3.0
        if d in (2, 5):
            return 2.2
        if d in (9, 10, 11):
            return 2.4
        return 0.8 if d == 7 else 1.0

    def vc(ch, nv, lo, hi, prev=None, avoid=()):
        """nv chord tones in [lo, hi]: no m2 / M7 / m9 inside the voicing nor against `avoid` (sounding melody notes), guide tones preferred, small motion"""
        cands = [c for c in ch.tones_in(lo, hi) if not any(abs(c - m) in (1, 11, 13) for m in avoid)]
        for k in range(nv, 0, -1):
            best, bc = None, -1e9
            for combo in itertools.combinations(cands, min(k, len(cands))):
                ps = {x % 12 for x in combo}
                if len(ps) < min(k, len(ch.pcs)):
                    continue
                if any(abs(a - b) in (1, 11, 13) for a, b in itertools.combinations(combo, 2)) or any(b - a > 12 for a, b in zip(combo, combo[1:])):
                    continue
                cost = sum(abs(a - b) for a, b in zip(combo, prev)) if prev is not None and len(prev) == len(combo) else 0.6 * abs(sum(combo) / len(combo) - (lo + hi) / 2)
                sc = sum(wgt(ch, x) for x in ps) - 0.12 * cost
                if sc > bc:
                    best, bc = combo, sc
            if best:
                return best
        return tuple(ch.tones_in(lo, hi)[:1])

    def pads(p, b0, b1, lo, hi, nv, vel, ov=0.05, vs=None):
        vs = vs if vs is not None else (MEL_C if p.layer == 'calm' else MEL_I)
        prev = None
        for t0, t1, ch in h.span(T(b0), T(b1)):
            prev = vc(ch, nv, lo, hi, prev, sounding(vs, t0, t1))
            for x in prev:
                p.add(t0, t1 - t0 + ov, x, vel)

    def arps(p, b0, b1, lo, hi, rate=0.5, vel=50, pattern='updown'):
        for t0, t1, ch in h.span(T(b0), T(b1)):
            ps = ch.tones_in(lo, hi)
            seq_ = ps + ps[-2:0:-1] if pattern == 'updown' else (ps[::-1] if pattern == 'down' else ps)
            t, i = t0, 0
            while t < t1 - 1e-6 and seq_:
                p.add(t, 0.8, seq_[i % len(seq_)], vel + (3 if i % len(seq_) == 0 else 0))
                t += rate
                i += 1

    def root(ch, lo):
        return ch.root_in(lo, lo + 11)[0]

    def pedal(p, b0, b1, lo, vel=80, dmax=8.0):
        for t0, t1, ch in h.span(T(b0), T(b1)):
            p.add(t0, min(t1 - t0, dmax), root(ch, lo), vel)

    def walk(p, b0, b1, lo, vel=85, dur=0.9):
        for bar in range(b0, b1):
            segs = h.span(T(bar), T(bar + 1))
            nxt = h.at(T(bar + 1) + 0.01) or segs[-1][2]
            if len(segs) != 1:
                for t0, t1, ch in segs:
                    p.add(t0, t1 - t0, root(ch, lo), vel)
                continue
            t0, t1, ch = segs[0]
            r = root(ch, lo)
            tones = sorted(x for x in range(r + 1, r + 13) if x % 12 in ch.pcs)
            a, b = tones[0], (tones[1] if len(tones) > 1 else r + 7)
            nr = root(nxt, lo)
            app = nr - 1
            for d in (2, 1):
                if (nr - d) % 12 in s.allowed_pcs:
                    app = nr - d
                    break
            top = tones[2] if len(tones) > 2 else r + 12
            for k, pitch in enumerate([r, a, b]):
                p.add(t0 + k, dur, pitch, vel - (8 if k else 0))
            p.add(t0 + 3, 0.45, top, vel - 10)
            p.add(t0 + 3.5, 0.45, app, vel - 4)

    def rhy(p, bar, grid, pitch, step=0.25, vel=90, beat=0.0, dur=0.9):
        """grid: one char per step (X accent, x normal, o ghost); pitch: int | list | fn(chord)->int|list"""
        t = T(bar, beat)
        for i, c in enumerate(grid.replace('|', '').replace(' ', '')):
            if c not in 'Xxo':
                continue
            tt = t + i * step
            v = min(127, vel + 22 if c == 'X' else (vel if c == 'x' else int(vel * 0.55)))
            pp = pitch(h.at(tt + 0.01)) if callable(pitch) else pitch
            for q in (pp if isinstance(pp, (list, tuple)) else [pp]):
                p.add(tt, step * dur, q, v)

    def bars_of(p, b0, b1, grids, pitch, **kw):
        """grids: list of one-bar patterns, cycled"""
        for i, bar in enumerate(range(b0, b1)):
            rhy(p, bar, grids[i % len(grids)], pitch, **kw)

    def gliss(p, bar, beat, lo, hi, up=True, v0=40, v1=75, step=0.125, tonic='G', mode='yu'):
        ps = Scale(tonic, mode).notes_between(lo, min(hi, 96))
        if not up:
            ps = ps[::-1]
        return p.run(T(bar, beat), ps, step=step, v0=v0, v1=v1, dur=0.8)

    def tomfill(p, bar, beat, n_beats=1.0, notes=(50, 48, 47, 45, 43, 41), v0=70, v1=112, step=0.125):
        k = max(2, int(n_beats / step))
        for i in range(k):
            p.add(T(bar, beat) + i * step, step * 0.9, notes[min(len(notes) - 1, i * len(notes) // k)], v0 + (v1 - v0) * i / (k - 1))

    def power(ch):
        r = root(ch, 40)
        return [r, r + 7, r + 12]

    def kroot(ch, lo=36):
        return root(ch, lo)

    # ================================================================== parts
    erhu = s.part('lead_erhu', 'erhu', 'both')
    erhu_c = s.part('lead_erhu_c', 'erhu', 'calm')
    dizi = s.part('lead_dizi', 'dizi', 'both')
    xiao = s.part('lead_xiao', 'xiao', 'calm')
    cello = s.part('counter_cello', 'cello_solo', 'both')
    pipa = s.part('counter_pipa', 'pipa', 'both')
    gz = s.part('guzheng', 'guzheng', 'both')
    harp = s.part('harp', 'harp', 'both')
    bells = s.part('bells', 'bells', 'both')
    wblock = s.part('woodblock', 'woodblock', 'both')
    pizz = s.part('pizz_cb', 'cb_pizz', 'both')
    bvc = s.part('bass_vc', 'vc', 'both', gain=2)
    cbass = s.part('bass_cb', 'cb', 'both', gain=7)
    pad_c = s.part('pad_str_c', 'str_ens', 'calm')
    choir_c = s.part('pad_choir_c', 'choir_ooh', 'calm')
    taiko_c = s.part('taiko_c', 'taiko', 'calm', gain=-2)
    # intense only
    vn1 = s.part('lead_vn1', 'vn1', 'int')
    suona = s.part('lead_suona', 'suona', 'int', gain=-2)
    trump = s.part('lead_trumpet', 'trumpet', 'int')
    hornS = s.part('lead_horn', 'horn_solo', 'int')
    hornE = s.part('lead_horns', 'horn', 'int')
    choir_l = s.part('lead_choir', 'choir', 'int')
    oboe = s.part('lead_oboe', 'oboe', 'int')
    erhu_k = s.part('counter_erhu', 'erhu', 'int', gain=-2)
    vn2_k = s.part('harm_vn2', 'vn2', 'int')
    tromb = s.part('counter_trombone', 'trombone', 'int')
    pad_i = s.part('pad_str_i', 'str_ens', 'int')
    pad_h = s.part('pad_horn', 'horn2', 'int')
    pad_ch = s.part('pad_choir_i', 'choir', 'int')
    ost_va = s.part('ost_va', 'va_fast', 'int')
    ost_vc = s.part('ost_vc', 'vc_fast', 'int')
    ost_vn = s.part('ost_vn', 'vn1_fast', 'int')
    trem = s.part('trem_vn', 'vn_trem', 'int')
    stab = s.part('brass_stab', 'brass', 'int')
    tuba = s.part('tuba_bass', 'tuba', 'int', gain=6)
    bpick = s.part('bass_pick', 'bass_pick', 'int', gain=4)
    bsyn = s.part('bass_syn', 'bass_syn', 'both', gain=7)
    gmute = s.part('gtr_chug', 'gtr_mute', 'int', gain=-2)
    gd1 = s.part('gtr_power_l', 'gtr_dist', 'int', gain=-4)
    gd2 = s.part('gtr_power_r', 'gtr_dist2', 'int', gain=-4)
    taiko = s.part('taiko_i', 'taiko', 'int')
    tanggu = s.part('tanggu', 'tanggu', 'int')
    timp = s.part('timp', 'timp', 'int')
    kit = s.part('kit_power', 'kit_power', 'int')
    rv = s.part('riser', 'revcym', 'int')
    hit = s.part('orch_hit', 'orch_hit', 'int')
    MEL_C = [erhu, erhu_c, dizi, xiao, cello]
    MEL_I = [erhu, dizi, cello, vn1, suona, trump, hornS, choir_l, oboe, erhu_k, vn2_k, tromb]

    # ================================================================== 1. DAWN  (G aeolian, erhu alone with the Shu motif as a lament)
    b = S['dawn']
    L(erhu, b, slides(stretch(SHU['A1'], 2), 1), sG4, vel=70, bars=4, sl=0.6)      # SHU A1 in augmentation x2, G aeolian
    L(erhu, b + 4, slides(SHU['A2'], 2), sG4, vel=74, bars=2, sl=0.5)               # SHU A2, falls to the dominant D
    arc(erhu, b, 60, 82, 95, 85, 78, 55, step=1)
    pedal(cbass, b, b + 6, 31, vel=62, dmax=12)
    pads(pad_c, b, b + 6, 50, 72, 3, 38)
    arc(pad_c, b, 70, 80, 90, 95, 100, 100)
    pads(choir_c, b + 2, b + 6, 50, 70, 3, 36)
    arc(choir_c, b + 2, 60, 80, 100, 100)
    arps(harp, b, b + 6, 43, 86, rate=0.75, vel=34)
    gliss(gz, b + 1, 2.0, 55, 91, True, 30, 52)
    gliss(gz, b + 3, 2.0, 55, 91, False, 50, 28)
    bells.add(T(b), 4, 79, 44); bells.add(T(b + 2), 4, 86, 40); bells.add(T(b + 4), 4, 79, 44); bells.add(T(b + 5), 3, 74, 38)
    wblock.hits(T(b + 2), 'x.......x.......' * 4, 72, step=0.25, vel=38)
    taiko_c.hits(T(b), 'X.......o.......' * 6, 38, vel=34)
    # intense: the same dawn with a deeper bed
    pads(pad_i, b, b + 6, 48, 72, 4, 42)
    arc(pad_i, b, 60, 75, 90, 100, 100, 100)
    pads(pad_h, b + 2, b + 6, 46, 66, 3, 38)
    arc(pad_h, b + 2, 60, 80, 100, 100)
    pads(pad_ch, b + 4, b + 6, 50, 70, 3, 44)
    pedal(tuba, b + 2, b + 6, 31, vel=50, dmax=12)
    taiko.hits(T(b), 'X.......o.......' * 6, 38, vel=44)
    timp.roll(T(b + 4, 2), T(b + 6), 43, 28, 85, 0.125)
    rv.add(T(b + 5), 5, 60, 58)

    # ================================================================== 2. THEME A  (Bb ionian; erhu, then violins and the cello quoting the Shu motif in the bass)
    b = S['theme_a']
    L(erhu, b, A1, sB4, vel=80, bars=4, sl=0.5)
    L(erhu, b + 4, A2, sB4, vel=90, bars=4, sl=0.5)
    L(erhu, b + 8, A3, sB4, vel=86, bars=4, sl=0.5)
    arc(erhu, b, 78, 95, 85, 100, 95, 110, 98, 112, 100, 88, 80, 60, step=1)
    # a2 doubled: violins (int) / xiao an octave below (calm)
    L(vn1, b + 4, A2, sB4, vel=70, bars=4)
    L(vn1, b + 8, A3, sB4, vel=70, bars=4)
    arc(vn1, b + 4, 70, 90, 100, 112, 95, 85, 75, 60, step=1)
    vn2_k.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=T(b + 4), t1=T(b + 12))
    L(xiao, b + 4, A2, sB3, vel=62, bars=4, sl=0.5)
    L(xiao, b + 8, A3, sB3, vel=58, bars=4, sl=0.5)
    # the Shu motif A1 + A2 in the bass voice (cello), bars 5-8 of the theme: quote 2
    L(cello, b + 4, SHU['A1'] + ' ' + SHU['A2'], sB3, vel=72, bars=4, sl=0.3)
    arc(cello, b + 4, 62, 80, 92, 78, step=1)
    pads(pad_c, b, b + 12, 50, 74, 3, 44)
    arc(pad_c, b, 90, 95, 100, 105, 100, 105, 110, 110, 100, 95, 90, 85)
    pads(choir_c, b + 4, b + 12, 50, 70, 3, 38)
    arc(choir_c, b + 4, 70, 85, 90, 85, 70, 80, 85, 80)
    pads(pad_i, b, b + 12, 48, 74, 4, 52)
    arc(pad_i, b, 78, 88, 95, 105, 100, 105, 110, 115, 105, 100, 95, 90)
    pads(pad_h, b + 4, b + 12, 46, 68, 3, 50)
    arc(pad_h, b + 4, 70, 85, 95, 90, 75, 90, 100, 85)
    pads(pad_ch, b + 8, b + 12, 50, 72, 3, 56)
    arc(pad_ch, b + 8, 70, 90, 100, 90)
    arps(harp, b, b + 12, 43, 86, rate=0.5, vel=42)
    for i, (bb_, up) in enumerate(((b + 3, True), (b + 7, True), (b + 10, False))):
        gliss(gz, bb_, 2.0, 55, 91, up, 38 if up else 70, 80 if up else 36, 0.125)
    walk(pizz, b + 4, b + 12, 31, vel=62)
    pedal(cbass, b, b + 4, 31, vel=70, dmax=8)
    pedal(cbass, b + 4, b + 12, 31, vel=76, dmax=8)
    bells.add(T(b), 4, 82, 40); bells.add(T(b + 8), 4, 82, 42); bells.add(T(b + 11, 2), 1.5, 81, 46)
    taiko_c.hits(T(b), 'X.......o.......' * 4 + 'X.....o.X.....o.' * 8, 46, vel=38)
    taiko.hits(T(b), 'X.......o.......' * 4 + 'X.....o.X.....o.' * 4 + 'X...x...X...x.o.' * 4, 46, vel=52)
    tanggu.hits(T(b + 8), '....x.......x...' * 4, 62, vel=44)
    timp.roll(T(b + 11, 2), T(b + 12), 41, 30, 92, 0.125)
    timp.add(T(b + 4), 3, 46, 70); timp.add(T(b + 8), 3, 46, 76)
    wblock.hits(T(b + 8), 'x.......x.......' * 4, 72, vel=36)

    # ================================================================== 3. THEME B  (G aeolian; dizi, the 3+3+2 dance)
    b = S['theme_b']
    dz1 = B1.replace("1'/1 7/1.5", "1't/1 7/1.5", 1).replace("5/1.5 2'/1.5 5/1", "5/1.5 2'/1.5 ^6 5t/1")
    L(dizi, b, dz1, sG4, vel=82, bars=4, sl=0.3)
    dz2 = B2.replace("2'/2 4'/1 2'/1", "2't/2 4'/1 2'/1")
    L(dizi, b + 4, dz2, sG4, vel=92, bars=4, sl=0.3)
    arc(dizi, b, 80, 95, 85, 100, 100, 112, 100, 90, step=1)
    L(oboe, b + 4, B2, sG4, vel=64, bars=4)
    # pipa: 3+3+2 strums and a tremolo at the cadences
    for bar in range(b, b + 8):
        rhy(pipa, bar, 'x.....o.....x.o.', lambda ch: [x for x in ch.tones_in(55, 74)][:3], vel=58, dur=1.4)
    for bar in (b + 3, b + 7):
        pipa.line(T(bar, 2), 'A4%/2' if bar == b + 3 else 'D5%/2', vel=60)
    pads(pad_c, b, b + 8, 50, 72, 3, 42)
    arc(pad_c, b, 90, 95, 100, 100, 100, 105, 110, 100)
    pads(choir_c, b, b + 8, 50, 70, 3, 36)
    arc(choir_c, b, 70, 75, 80, 80, 80, 90, 95, 70)
    pads(pad_i, b, b + 8, 48, 72, 4, 50)
    arc(pad_i, b, 85, 90, 95, 95, 95, 105, 110, 100)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=44, pattern='up')
    gliss(gz, b + 3, 2.0, 55, 91, True, 40, 78); gliss(gz, b + 7, 2.0, 55, 91, False, 78, 36)
    walk(pizz, b, b + 8, 31, vel=66)
    pedal(cbass, b, b + 8, 31, vel=74, dmax=4)
    L(xiao, b, "1,/4 3,/4 4,/4 5,/4", sG4, vel=48, o=1, bars=4, sl=0.4)
    taiko_c.hits(T(b), 'X.....x.....X.x.' * 8, 43, vel=36)
    taiko.hits(T(b), 'X.....x.....X...' * 8, 43, vel=64)
    tanggu.hits(T(b), '..x...x...x.x.x.' * 8, 62, vel=54)
    for bar in range(b, b + 8):
        rhy(ost_vc, bar, 'x.....x.....x.x.', lambda ch: root(ch, 43), vel=64, dur=1.2)
    walk(bpick, b + 4, b + 8, 36, vel=78)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=34)
    tomfill(taiko, b + 3, 3.0, 1.0, notes=(55, 57, 59, 62), v0=60, v1=96, step=0.25)
    timp.roll(T(b + 7, 1), T(b + 8), 38, 30, 100, 0.125)
    tomfill(kit, b + 7, 3.0, 1.0, v0=60, v1=100)

    # ================================================================== 4. SIEGE  (G aeolian; the siege machine; A as call, the Shu motif as dialogue, rising sequence)
    b = S['siege']
    # S1: A in G aeolian (suona + erhu), S2: Shu motif dialogue, S3: rising sequence of A's head
    L(suona, b, A1.replace('6/2', '~6/2').replace('3/2', '~3/2'), sG4, vel=96, bars=4, sl=0.3)      # portamento into the long notes
    L(erhu, b, A1, sG4, vel=78, bars=4, sl=0.4)
    L(trump, b + 4, SHU['cell'], sG4, vel=100, bars=1)                                   # SHU cell: trumpet calls
    L(suona, b + 5, "5/2 3/1 2/1", sG4, vel=98, bars=1, sl=0.3)                          # suona answers a fourth up
    L(erhu, b + 4, SHU['cell'] + " 5/2 3/1 2/1", sG4, vel=70, bars=2, sl=0.4)
    L(trump, b + 6, SHU['A2'], sG4, vel=104, bars=2)                                     # SHU A2 in unison, trumpet + suona + erhu
    L(suona, b + 6, SHU['A2'], sG4, vel=100, bars=2, sl=0.3)
    L(erhu, b + 6, SHU['A2'], sG4, vel=82, bars=2, sl=0.4)
    s3 = seq(HEAD, 0) + ' ' + seq(HEAD, 1)
    L(trump, b + 8, s3, sG4, vel=104, bars=2)
    L(suona, b + 8, s3, sG4, vel=100, bars=2, sl=0.3)
    L(erhu, b + 8, s3, sG4, vel=84, bars=2, sl=0.4)
    arc(erhu, b, 80, 95, 100, 100, 85, 85, 95, 100, 105, 110, step=1)
    # counter: dizi sixteenth flutter over the dialogue, pipa runs
    L(dizi, b, "r/2 5't/2 r/2 3't/2 r/2 2't/2 r/2 1't/2", sG4, vel=70, bars=4, sl=0.3)
    L(dizi, b + 4, "r/3 7/1 r/3 5/1", sG4, vel=64, o=1, bars=2)
    L(dizi, b + 6, "r/2 1'/.5 7/.5 5/.5 3/.5 r/2 5/.5 3/.5 2/.5 1/.5", sG4, vel=66, o=1, bars=2)
    L(dizi, b + 8, "3'/2 1'/2 4'/2 2'/2", sG4, vel=84, bars=2, sl=0.3)
    for t_, notes_ in ((T(b + 1, 2), [55, 58, 60, 62, 65, 67, 70, 72]), (T(b + 3, 2), [74, 72, 70, 67, 65, 62, 60, 58]), (T(b + 7, 2), [58, 62, 65, 67, 70, 74, 77, 79])):
        pipa.run(t_, notes_, step=0.125, v0=55, v1=90, dur=0.4)
    pipa.line(T(b + 4), 'G4%/4', vel=48)
    gliss(gz, b + 3, 2.0, 55, 91, False, 80, 40); gliss(gz, b + 9, 2.0, 55, 91, True, 60, 100)
    pads(pad_c, b, b + 10, 50, 72, 3, 48)
    arc(pad_c, b, 100, 105, 110, 110, 90, 90, 105, 110, 115, 115)
    pads(choir_c, b, b + 10, 50, 70, 3, 40)
    arc(choir_c, b, 80, 85, 90, 90, 60, 60, 85, 90, 95, 95)
    arps(harp, b, b + 10, 43, 91, rate=0.25, vel=40, pattern='updown')
    walk(pizz, b, b + 10, 31, vel=70)
    pedal(cbass, b, b + 10, 31, vel=78, dmax=4)
    taiko_c.hits(T(b), 'X.....x.X.......' * 4 + 'X...............' * 2 + 'X.....x.X...x.o.' * 4, 43, vel=42)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 4 + 'x...............' * 2 + 'xoxoxoxoxoxoxoxo' * 4, 72, vel=40)
    xiao_l = "1,/3 r/1 3,/3 r/1 1,/3 r/1 7,,/3 r/1"
    L(xiao, b, xiao_l, sG4, vel=52, o=1, bars=4, sl=0.5)
    # intense: strings machine, guitars, drums
    pads(pad_i, b, b + 10, 48, 74, 4, 56)
    arc(pad_i, b, 95, 100, 105, 105, 60, 60, 100, 105, 112, 112)
    pads(pad_h, b, b + 10, 46, 68, 3, 58)
    arc(pad_h, b, 90, 95, 100, 100, 55, 55, 100, 105, 112, 112)
    pads(pad_ch, b, b + 10, 50, 72, 3, 56)
    arc(pad_ch, b, 70, 80, 90, 90, 40, 40, 90, 100, 110, 110)
    for bar in range(b, b + 10):
        rhy(ost_vc, bar, 'x.xox.xox.xox.xo' if bar < b + 4 else 'x.......x.xox.x.', lambda ch: root(ch, 43), vel=74, dur=0.8)
        rhy(ost_va, bar, 'x.xox.xox.xox.xo' if bar < b + 4 else 'x.......x.xox.x.', lambda ch: root(ch, 55), vel=66, dur=0.8)
    walk(bpick, b, b + 10, 36, vel=88)
    pedal(tuba, b, b + 10, 31, vel=78, dmax=4)
    bars_of(gmute, b + 2, b + 4, ['x.xx.xx.x.xx.xx.'], lambda ch: root(ch, 43), vel=88, dur=0.7)
    bars_of(gmute, b + 6, b + 10, ['x.xx.xx.x.xx.xx.', 'x.xx.x.xx.xx.xx.'[:16]], lambda ch: root(ch, 43), vel=92, dur=0.7)
    bars_of(gd1, b + 8, b + 10, ['X.......x.....x.'], power, vel=84, dur=2.0)
    bars_of(gd2, b + 8, b + 10, ['X.......x.....x.'], power, vel=84, dur=2.0)
    # drums: kit enters bar 2, breakdown (taiko + tanggu alone) bars 4-5, then full with fill into S3
    bars_of(taiko, b, b + 4, ['X.......X.......', 'X.....x.X.x.....'], 43, vel=82, dur=2.0)
    bars_of(taiko, b + 4, b + 6, ['X...............', 'X.......X.......'], 43, vel=92, dur=2.0)
    bars_of(taiko, b + 6, b + 10, ['X.....x.X..x....', 'X.x...x.X.x.x...'], 43, vel=88, dur=2.0)
    bars_of(tanggu, b, b + 10, ['..x...x...x.x.x.', 'x.xox.xox.xox.x.'], 62, vel=62)
    bars_of(tanggu, b + 4, b + 6, ['x.x.x.x.x.x.x.x.'], 62, vel=70)
    for bar in list(range(b + 2, b + 4)) + list(range(b + 6, b + 10)):
        rhy(kit, bar, 'X..x..x.X..x....', 36, vel=96)
        rhy(kit, bar, '....X.......X...', 38, vel=96)
        rhy(kit, bar, 'x.x.x.x.x.x.x.x.', 42, vel=60)
    rhy(kit, b + 6, 'X...............', 49, vel=100, dur=3)
    rhy(kit, b + 8, 'X...............', 49, vel=100, dur=3)
    tomfill(kit, b + 3, 3.0, 1.0, v0=70, v1=108)
    tomfill(kit, b + 9, 2.0, 2.0, v0=70, v1=118)
    timp.roll(T(b + 9, 0), T(b + 10), 38, 60, 118, 0.125)
    stab.add(T(b), 1.5, 55, 90); stab.add(T(b), 1.5, 62, 90)
    for bar in (b + 6, b + 8):
        for p_ in (43, 50, 55, 58):
            stab.add(T(bar), 1.5, p_, 100)
    ch_l = s.part('choir_shout', 'choir_low', 'int')
    for bar in (b + 2, b + 6, b + 8):
        for beat, d_ in ((0, 0.75), (1.5, 0.5), (2.5, 0.5)):
            for p_ in (43, 50, 55):
                ch_l.add(T(bar, beat), d_, p_, 88)
    rv.add(T(b + 8, 2), 6, 60, 70)

    # ================================================================== 5. LAMPS  (the 49 lamps; erhu with the Shu motif inverted; hit and silence)
    b = S['lamps']
    L(erhu, b, slides(stretch(inv("5/1 1'/1.5 2'/.5 3'/1 5'/2 3'/1 2'/1"), 2), 1), sG4, vel=64, bars=4, sl=0.7)   # SHU A1 inverted, augmented: quote 4
    L(erhu, b + 4, "5/3 ~3/1 ~2/1 ~1/1.5 r/1.5", sG4, vel=60, bars=2, sl=0.7)
    arc(erhu, b, 50, 70, 80, 65, 60, 40, step=1)
    L(dizi, b + 2, "r/2 5/2 r/3 3/1", sG4, vel=38, o=1, bars=2)
    L(xiao, b + 2, "1/4 7,/4", sG4, vel=48, bars=2, sl=0.6)
    # 49 lamp bells that go out one by one (14, 11, 9, 7, 5, 3)
    import random
    rng = random.Random(49)
    yu = Scale('G', 'yu').notes_between(79, 91)
    for k, cnt in enumerate((14, 11, 9, 7, 5, 3)):
        slots = sorted(rng.sample(range(16), cnt))
        for sl_ in slots:
            bells.add(T(b + k, sl_ * 0.25), 0.8, rng.choice(yu), max(30, 74 - 7 * k + rng.randint(-6, 6)))
    arps(harp, b, b + 6, 43, 91, rate=1.0, vel=34, pattern='up')
    gliss(gz, b + 1, 3.0, 55, 91, True, 30, 50); gliss(gz, b + 3, 3.0, 55, 91, False, 46, 24)
    pads(pad_c, b, b + 5, 50, 72, 3, 36)
    arc(pad_c, b, 70, 70, 75, 80, 60, 40, step=1)
    pads(choir_c, b, b + 5, 50, 70, 3, 36)
    arc(choir_c, b, 80, 90, 95, 90, 70, 40)
    pedal(cbass, b, b + 6, 31, vel=56, dmax=8)
    taiko_c.hits(T(b + 2), 'X...............' * 3, 38, vel=40)
    L(cello, b, "1/4 6,/4 3,/8 4,/4", sG3, vel=50, bars=5, sl=0.3)
    arc(cello, b, 55, 75, 85, 90, 55, step=1)
    wblock.hits(T(b), 'x...............' * 5, 72, vel=34)
    pads(pad_i, b, b + 5, 46, 70, 3, 36)
    arc(pad_i, b, 60, 65, 70, 75, 60, 40)
    pads(pad_ch, b + 1, b + 5, 50, 70, 3, 34)
    arc(pad_ch, b + 1, 60, 80, 85, 70, 40)
    pedal(tuba, b + 2, b + 5, 31, vel=44, dmax=8)
    taiko.hits(T(b + 2), 'X...............' * 3, 38, vel=44)
    timp.roll(T(b + 4, 2), T(b + 5, 2), 43, 24, 80, 0.125)
    # the lamp is kicked over: one huge hit on beat 3 of the last bar, then silence
    ht = T(b + 5, 2)
    for p_ in (43, 50, 55, 58, 62):
        hit.add(ht, 0.9, p_, 120)
    for p_ in (43, 55, 58, 62):
        stab.add(ht, 0.9, p_, 118)
    timp.add(ht, 1.0, 38, 127)
    kit.add(ht, 1.0, 49, 118)
    taiko.add(ht, 1.0, 36, 127)
    bells.add(ht, 1.5, 67, 90)
    taiko_c.add(ht, 1.0, 36, 100)

    # ================================================================== 6. BUILD  (dominant pedal on F, accelerando 66 -> 88, the Shu cell in diminution climbing in sequence)
    b = S['build']
    cells = ' '.join(seq(CELL_D + ' ' + CELL_D, k) for k in range(6))     # 6 bars, each one step higher: quote 5
    L(trump, b + 2, cells, sB4, vel=84, bars=6, sl=0.2)
    arc(trump, b + 2, 70, 82, 92, 100, 108, 116, step=1)
    L(ost_vn, b + 2, cells, sB4, vel=70, o=1, bars=6)
    L(dizi, b + 2, cells, sB4, vel=60, o=1, bars=6, sl=0.2)
    arc(dizi, b + 2, 60, 70, 80, 90, 100, 108, step=1)
    L(erhu, b, "5/4 ~6/4 ~7/4 ~1'/4 ~2'/4 ~3'/4 ~5'/4 ~6'/3.5 r/.5", sB4, vel=62, bars=8, sl=0.8)
    arc(erhu, b, 55, 65, 75, 85, 95, 105, 112, 118, step=1)
    pedal(cbass, b, b + 8, 29, vel=84, dmax=16)
    pedal(tuba, b, b + 8, 29, vel=70, dmax=16)
    pads(pad_c, b, b + 8, 50, 74, 4, 50)
    arc(pad_c, b, 60, 70, 80, 90, 100, 108, 115, 120)
    pads(choir_c, b + 2, b + 8, 50, 72, 3, 42)
    arc(choir_c, b + 2, 60, 70, 80, 90, 100, 115)
    pads(pad_i, b, b + 8, 48, 74, 4, 62)
    arc(pad_i, b, 62, 72, 82, 92, 100, 108, 116, 122)
    pads(pad_h, b + 1, b + 8, 46, 68, 3, 62)
    arc(pad_h, b + 1, 60, 70, 80, 90, 100, 112, 120)
    pads(pad_ch, b + 3, b + 8, 50, 72, 3, 62)
    arc(pad_ch, b + 3, 60, 75, 90, 100, 115)
    pads(trem, b + 2, b + 8, 62, 86, 3, 66)
    arc(trem, b + 2, 50, 62, 74, 88, 100, 112, step=1)
    # accelerating pulse: crotchets -> quavers -> semiquavers; the strings follow with the F pedal chugged
    for bar in range(b, b + 8):
        g_ = ['X...x...X...x...'] * 2 + ['X.x.X.x.X.x.X.x.'] * 2 + ['XxxxXxxxXxxxXxxx'] * 2 + ['XxxxxxxxXxxxxxxx'] * 2
        rhy(taiko, bar, g_[bar - b], 41, vel=48 + 7 * (bar - b), dur=0.8)
    for bar in range(b + 2, b + 8):
        rhy(ost_vc, bar, 'x.x.x.x.x.x.x.x.' if bar < b + 4 else 'xxxxxxxxxxxxxxxx', 41, vel=56 + 6 * (bar - b), dur=0.7)
        rhy(ost_va, bar, 'x.x.x.x.x.x.x.x.' if bar < b + 4 else 'xxxxxxxxxxxxxxxx', 53, vel=52 + 6 * (bar - b), dur=0.7)
    for bar in range(b + 4, b + 8):
        rhy(tanggu, bar, 'x.x.x.x.x.x.x.x.' if bar < b + 6 else 'xxxxxxxxxxxxxxxx', 62, vel=60 + 6 * (bar - b - 4))
    timp.roll(T(b, 0), T(b + 4), 41, 28, 80, 0.25)
    timp.roll(T(b + 4), T(b + 7, 3.5), 41, 70, 125, 0.125)
    for bar in (b + 3, b + 5):
        kit.add(T(bar, 3), 1.0, 51, 70)
    rhy(kit, b + 6, 'X...x...X...x...', 38, vel=70)
    rhy(kit, b + 7, 'X.x.X.x.XxXxXxXx', 38, vel=84)
    rv.add(T(b + 6, 2), 5, 60, 84)
    taiko_c.hits(T(b), 'X.......X.......' * 2 + 'X...x...X...x...' * 2 + 'X.x.X.x.X.x.X.x.' * 2 + 'XxxxXxxxXxxxXxxx' * 1, 41, vel=44)
    pipa.line(T(b + 4), 'F4%/4 Bb4%/4 C5%/4 D5%/3.5', vel=58)
    for k, (t_, ps_) in enumerate(((T(b + 3, 2), [53, 58, 60, 62, 65, 70, 72, 74]), (T(b + 5, 2), [58, 62, 65, 70, 74, 77, 82, 86]), (T(b + 7, 0), [58, 62, 65, 70, 74, 77, 82, 86, 89, 94]))):
        gz.run(t_, ps_, step=0.125, v0=50, v1=105, dur=0.8)
    arps(harp, b, b + 8, 53, 94, rate=0.5, vel=50)

    # ================================================================== 7. GRAND  (the climax: A in the horns, counterpoint, Shu motif in Bb, then the lift to C with both themes together)
    b = S['grand']
    # --- a1 (4 bars): horn solo + horns + choir + violins carry A; cello 8ths and the erhu descant against it
    for p_, sc_, v_ in ((hornS, sB3, 100), (choir_l, sB3, 84), (vn1, sB4, 96)):
        L(p_, b, A1, sc_, vel=v_, bars=4)
        L(p_, b + 4, A2.replace("3'/1 2'/1 1'/1.5 r/.5", "3'/1 2'/1 1'/2"), sc_, vel=v_ + 6, bars=4)
    hornE.harmonize(hornS, h, below=True, lo_gap=3, hi_gap=9, t0=T(b), t1=T(b + 8))
    vn2_k.harmonize(vn1, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=T(b), t1=T(b + 8))
    arc(hornS, b, 96, 104, 100, 108, 104, 112, 112, 116, step=1)
    arc(vn1, b, 92, 100, 96, 104, 100, 110, 110, 116, step=1)
    # a2 (bars 4-7): suona and trumpet take the tune up, horns answer
    L(suona, b + 4, A2.replace("3'/1 2'/1 1'/1.5 r/.5", "3'/1 2'/1 ~1'/2"), sB4, vel=96, bars=4, sl=0.3)
    L(trump, b + 4, A2.replace("3'/1 2'/1 1'/1.5 r/.5", "3'/1 2'/1 1'/2"), sB3, vel=104, bars=4)
    # calm layer: erhu carries A and the Shu motif, the xiao an octave below
    a2g = A2.replace("3'/1 2'/1 1'/1.5 r/.5", "3'/1 2'/1 1'/2")
    shu_bb = SHU['A1'] + ' ' + SHU['A2']
    shu_c = shu_bb
    L(erhu_c, b, A1, sB4, vel=96, bars=4, sl=0.5)
    L(erhu_c, b + 4, a2g, sB4, vel=102, bars=4, sl=0.5)
    L(erhu_c, b + 8, shu_bb, sB4, vel=104, bars=4, sl=0.5)
    L(erhu_c, b + 12, shu_c, sC5, vel=108, bars=4, sl=0.5)
    arc(erhu_c, b, 90, 100, 95, 105, 100, 110, 105, 115, 108, 112, 108, 112, 115, 118, 118, 105)
    L(xiao, b, A1, sB3, vel=70, bars=4, sl=0.5)
    L(xiao, b + 4, a2g, sB3, vel=74, bars=4, sl=0.5)
    L(xiao, b + 8, shu_bb, sB4, vel=70, bars=4, sl=0.5)
    L(xiao, b + 12, shu_c, sC4, vel=80, bars=4, sl=0.5)
    # counter 1: cello, a flowing eighth-note line (independent rhythm), bars 0-7 (degrees of Bb ionian, octave 2)
    cc1 = ("3/.5 5/.5 4/.5 3/.5 2/.5 3/.5 5/.5 6/.5 "  # b0 Bb Gm7
           "5/.5 4/.5 3/.5 2/.5 3/.5 4/.5 5/.5 4/.5 "  # b1 Ebmaj7
           "3/.5 2/.5 1/.5 7,/.5 1/.5 2/.5 3/.5 5/.5 "  # b2 Cm7
           "4/.5 5/.5 6/.5 5/.5 4/.5 3/.5 2/.5 1/.5 "  # b3 F
           "1/.5 3/.5 5/.5 3/.5 1/.5 3/.5 5/.5 3/.5 "  # b4 Bb
           "7,/.5 2/.5 5/.5 2/.5 7,/.5 2/.5 4/.5 2/.5 "  # b5 Gm7
           "1/.5 2/.5 3/.5 4/.5 5/.5 4/.5 3/.5 2/.5 "  # b6 Cm7
           "1/.5 2/.5 3/.5 4/.5 5/.5 4/.5 2/.5 1/.5")  # b7 F | Gm
    L(cello, b, cc1, sB3, vel=78, bars=8, sl=0.2)
    # counter 2: erhu descant, long notes with slides in the high register (sB5), different rhythm again
    ec = ("3/3 ~5/1 "           # b0
          "r/1 ~4/1.5 ~5/.5 ~6/1 "   # b1
          "~5/2 ~3/1 ~2/1 "     # b2
          "~2/3 ~3/1 "          # b3
          "~5/1.5 ~3/.5 ~5/2 "  # b4
          "~6/2 ~5/1 ~3/1 "     # b5
          "~4/3 ~2/1 "          # b6
          "~3/2 ~5/1.5 r/.5")   # b7
    L(erhu_k, b, ec, Scale('Bb', 'ionian', 5), vel=88, bars=8, sl=0.6)
    arc(erhu_k, b, 80, 95, 90, 100, 95, 108, 100, 112, step=1)
    # trombone counter-line: the Shu cell in the bass register at bars 4-7 (quote 6), horns hold
    L(tromb, b + 4, SHU['A1'] + ' ' + SHU['A2'], sB3, vel=84, bars=4, sl=0.3)
    # --- Shu A1 + A2 in Bb (bars 8-11): trumpets + horns + choir + violins; A fragments in canon above
    for p_, sc_, v_, o_ in ((trump, sB4, 108, 0), (hornS, sB3, 104, 0), (choir_l, sB3, 92, 0), (vn1, sB4, 100, 0)):
        L(p_, b + 8, shu_bb, sc_, vel=v_, bars=4, o=o_)
    L(suona, b + 8, shu_bb.replace('5/2', '~5/2'), sB4, vel=98, bars=4, sl=0.3)
    hornE.harmonize(hornS, h, below=True, lo_gap=3, hi_gap=9, t0=T(b + 8), t1=T(b + 12))
    # A's head in canon above (erhu counter), a bar later
    L(erhu_k, b + 8, "r/4 3'/2 2'/1 1'/1 5'/3 ~3'/1 ~5'/4", sB4, vel=96, bars=4, sl=0.5)
    # --- the lift to C (bars 12-15): Shu A1 + A2 in C in the trumpets, A's head in the violins and B in major (dizi) against it
    L(trump, b + 12, shu_c, sC5, vel=112, bars=4)
    L(hornS, b + 12, shu_c, sC4, vel=108, bars=4)
    L(choir_l, b + 12, shu_c, sC4, vel=96, bars=4)
    L(vn1, b + 12, HEAD + " 5/1.5 6/.5 5/1 3/1 2/1.5 3/.5 2/1 1/1 1/4", Scale('C', 'ionian', 5), vel=104, bars=4)
    hornE.harmonize(hornS, h, below=True, lo_gap=3, hi_gap=9, t0=T(b + 12), t1=T(b + 16))
    L(dizi, b + 12, BC, sC5, vel=96, bars=4, sl=0.3)
    L(erhu_k, b + 12, "~5/2 ~6/2 ~6/2 ~5/1 ~7/1 ~1'/3 ~6/1 ~3'/4", sC5, vel=100, bars=4, sl=0.6)
    arc(erhu_k, b + 12, 100, 112, 118, 100, step=1)
    arc(trump, b, 100, 100, 100, 100, 110, 118, 118, 118, 108, 114, 112, 116, 118, 122, 124, 110, step=1)
    # --- bed
    pads(pad_c, b, b + 16, 50, 76, 4, 60)
    arc(pad_c, b, 105, 110, 108, 112, 108, 112, 112, 116, 112, 118, 112, 118, 122, 122, 122, 110)
    pads(choir_c, b, b + 16, 50, 72, 3, 56)
    arc(choir_c, b, 90, 95, 92, 98, 95, 100, 100, 105, 100, 108, 100, 108, 112, 112, 112, 100)
    pads(pad_i, b, b + 16, 46, 76, 4, 72)
    arc(pad_i, b, 110, 112, 108, 112, 108, 114, 114, 118, 114, 118, 114, 118, 122, 124, 124, 112)
    pads(pad_h, b, b + 16, 44, 68, 3, 72)
    arc(pad_h, b, 105, 108, 106, 110, 108, 112, 112, 116, 112, 116, 112, 116, 120, 122, 122, 110)
    pads(pad_ch, b, b + 16, 50, 74, 4, 70)
    arc(pad_ch, b, 100, 104, 102, 106, 104, 108, 108, 112, 108, 112, 108, 112, 118, 120, 120, 106)
    org = s.part('pad_organ', 'organ', 'int')
    pads(org, b, b + 16, 36, 60, 3, 56)
    arps(harp, b, b + 16, 55, 98, rate=0.25, vel=56)
    for bar in range(b, b + 16):
        rhy(pipa, bar, 'x.xox.xox.xox.xo' if (bar - b) % 2 == 0 else 'x.x.xox.x.x.xox.', lambda ch: [x for x in ch.tones_in(62, 79)][:2], vel=54, dur=0.5)
    for bar in (b + 3, b + 7, b + 11):
        gliss(gz, bar, 2.0, 55, 100, True, 55, 112, 0.0625, tonic='Bb', mode='gong')
    gliss(gz, b + 15, 0.0, 55, 100, False, 100, 60, 0.0625, tonic='C', mode='gong')
    bells.add(T(b), 4, 82, 56); bells.add(T(b + 8), 4, 86, 60); bells.add(T(b + 12), 4, 91, 70)
    # --- rhythm section
    bars_of(taiko, b, b + 8, ['X.....x.X..x....', 'X.....x.X.x.x...'], 46, vel=96, dur=2.0)
    bars_of(taiko, b + 8, b + 12, ['X..x..x.X..x..x.', 'X.xxX.xxX.xxX.xx'], 46, vel=100, dur=1.5)
    bars_of(taiko, b + 12, b + 14, ['X.xxX.xxX.xxX.xx'], 48, vel=104, dur=1.5)
    bars_of(taiko, b + 14, b + 16, ['X...X...X...X...', 'X...............'], 48, vel=104, dur=2.0)
    bars_of(tanggu, b, b + 14, ['x.xox.xox.xox.xo', 'x.xox.xox.xox.xo'], 62, vel=62)
    for bar in range(b, b + 12):
        rhy(kit, bar, 'X..x..x.X..x....' if bar % 4 else 'X..x..x.X..x..x.', 36, vel=100)
        rhy(kit, bar, '....X.......X...', 38, vel=104)
        rhy(kit, bar, 'x.x.x.x.x.x.x.x.', 42, vel=64)
        if (bar - b) % 4 == 0:
            rhy(kit, bar, 'X...............', 49, vel=104, dur=3.0)
    for bar in range(b + 12, b + 14):
        rhy(kit, bar, 'X.x.X.x.X.x.X.x.', 36, vel=104)
        rhy(kit, bar, '....X.......X..x', 38, vel=108)
        rhy(kit, bar, 'xxxxxxxxxxxxxxxx', 42, vel=62)
    rhy(kit, b + 12, 'X...............', 49, vel=112, dur=3.0)
    rhy(kit, b + 14, 'X...............', 49, vel=112, dur=3.0)
    rhy(kit, b + 14, 'X...X...X...X...', 38, vel=96)
    rhy(kit, b + 14, 'X.......X...X...', 36, vel=108)
    rhy(kit, b + 15, 'X.......X.......', 36, vel=104)
    rhy(kit, b + 15, 'X...............', 57, vel=112, dur=4.0)
    for bar in (b + 3, b + 7, b + 11):
        tomfill(kit, bar, 3.0, 1.0, v0=70, v1=118)
    tomfill(kit, b + 13, 3.0, 1.0, v0=80, v1=122)
    for bar in (b + 3, b + 7, b + 11):
        timp.roll(T(bar, 2), T(bar + 1), 41, 60, 118, 0.125)
    timp.roll(T(b + 15, 0), T(b + 16), 46, 100, 127, 0.25)
    walk(bpick, b, b + 14, 36, vel=96)
    pedal(tuba, b, b + 16, 31, vel=92, dmax=4)
    pedal(cbass, b, b + 16, 31, vel=90, dmax=4)
    bars_of(gmute, b + 4, b + 8, ['x.xx.xx.x.xx.xx.'], lambda ch: root(ch, 43), vel=96, dur=0.7)
    bars_of(gmute, b + 8, b + 12, ['x.x.x.x.x.x.x.x.'], lambda ch: root(ch, 43), vel=96, dur=0.8)
    bars_of(gd1, b, b + 16, ['X.......x.....x.'], power, vel=92, dur=2.5)
    bars_of(gd2, b, b + 16, ['X.......x.....x.'], power, vel=92, dur=2.5)
    for bar in (b, b + 4, b + 8, b + 12):
        for p_ in vc(h.at(T(bar) + 0.01), 5, 46, 76):
            stab.add(T(bar), 2.0, p_, 118)
    for t_, ps_ in ((T(b + 11, 3), (41, 48, 53, 57, 60, 65)), (T(b + 15, 0), (36, 48, 55, 60, 64, 67))):
        for p_ in ps_:
            hit.add(t_, 1.0, p_, 122)
    for bar in range(b, b + 16):
        rhy(ost_vc, bar, 'x.x.x.x.x.x.x.x.', lambda ch: root(ch, 43), vel=70, dur=0.7)
    rv.add(T(b + 11), 5, 60, 80)
    ch2 = s.part('choir_chant', 'choir_low', 'int')
    for bar in (b + 8, b + 10, b + 12, b + 14):
        for beat, d_ in ((0, 1.5), (2, 1.5)):
            for p_ in (46 if bar < b + 12 else 48, 53 if bar < b + 12 else 55, 58 if bar < b + 12 else 60):
                ch2.add(T(bar, beat), d_, p_, 96)
    taiko_c.hits(T(b), 'X.....x.X..x....' * 16, 46, vel=50)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 14, 72, vel=40)
    walk(pizz, b, b + 14, 31, vel=74)

    # ================================================================== 8. ELEGY  (G aeolian; A's head in augmentation in cello and horn, erhu fragment of the Shu cell)
    b = S['elegy']
    aug = stretch(HEAD + " 5/1.5 6/.5 5/1 4/1", 2)        # 16 beats: A's first two bars at half speed (quote of A in augmentation)
    L(cello, b, aug, sG3, vel=76, bars=4, sl=0.3)
    L(hornS, b, aug, sG3, vel=64, bars=4)
    L(erhu, b, slides(seq(aug, 2), 2), sG4, vel=62, bars=4, sl=0.7)         # the same line in parallel tenths above the cello
    arc(erhu, b, 60, 70, 85, 75, 40, step=1)
    arc(cello, b, 70, 85, 90, 75, 55, step=1)
    arc(hornS, b, 50, 70, 80, 65, 40, step=1)
    pads(pad_c, b, b + 4, 50, 72, 3, 44)
    arc(pad_c, b, 95, 105, 100, 85, 60)
    pads(choir_c, b, b + 4, 50, 70, 3, 40)
    arc(choir_c, b, 80, 95, 90, 70, 50)
    pads(pad_i, b, b + 4, 46, 72, 4, 54)
    arc(pad_i, b, 95, 105, 100, 85, 60)
    pads(pad_ch, b, b + 4, 50, 72, 3, 54)
    arc(pad_ch, b, 90, 100, 95, 80, 50)
    pads(pad_h, b, b + 4, 44, 66, 3, 52)
    pedal(cbass, b, b + 4, 31, vel=66, dmax=12)
    pedal(tuba, b, b + 4, 31, vel=58, dmax=12)
    arps(harp, b, b + 4, 43, 91, rate=1.0, vel=42, pattern='down')
    L(dizi, b + 2, "5/1.5 7/1.5 1'/1 7/2 5/2", sG4, vel=42, o=0, bars=2, sl=0.4)     # B's head as a ghost
    bells.add(T(b), 4, 79, 56); bells.add(T(b + 2), 4, 77, 50)
    taiko.hits(T(b), 'X.......X.......' * 4, 38, vel=70)
    taiko_c.hits(T(b), 'X.......o.......' * 4, 38, vel=44)
    timp.roll(T(b), T(b + 1), 38, 90, 40, 0.25)
    timp.add(T(b + 2), 3, 43, 64)
    kit.add(T(b), 4.0, 57, 70)
    gliss(gz, b + 1, 2.0, 55, 91, False, 70, 30)
    wblock.hits(T(b + 2), 'x...............' * 2, 72, vel=34)

    # ================================================================== 9. CODA  (back to the opening: erhu with the Shu cell, drone on G, D chord leads into bar 1)
    b = S['coda']
    L(erhu, b, "r/2 " + slides(stretch(SHU['cell'], 2), 1), sG4, vel=56, sl=0.7)
    arc(erhu, b, 50, 65, 70, 60, step=1)
    L(xiao, b + 2, "5/4", sG4, vel=40, o=1, bars=1, sl=0.5)
    pedal(cbass, b, b + 4, 31, vel=56, dmax=12)
    pads(pad_c, b, b + 4, 50, 70, 3, 34)
    arc(pad_c, b, 80, 85, 80, 60)
    pads(choir_c, b + 1, b + 4, 50, 68, 3, 30)
    arc(choir_c, b + 1, 70, 70, 50)
    arps(harp, b, b + 4, 43, 86, rate=1.0, vel=30, pattern='up')
    pads(pad_i, b, b + 4, 48, 70, 3, 36)
    arc(pad_i, b, 80, 85, 80, 55)
    pedal(tuba, b, b + 3, 31, vel=44, dmax=12)
    taiko.hits(T(b), 'X.......o.......' * 3 + 'X...x...X...x...', 38, vel=46)
    taiko_c.hits(T(b), 'X.......o.......' * 3 + 'X...x...X...x...', 38, vel=34)
    wblock.hits(T(b), 'x.......x.......' * 4, 72, vel=36)
    bells.add(T(b + 1), 4, 79, 40)
    timp.roll(T(b + 3, 0), T(b + 4), 38, 30, 80, 0.125)
    rv.add(T(b + 3), 4, 60, 50)

    pedal(bsyn, 0, s.total_bars, 28, vel=76, dmax=6.0)           # synth sub on the chord roots, both layers (low end of the spectrum)
    # low celli on the chord roots (fills the 50-100 Hz band in both layers; the arco double bass drone sits below)
    for t0_, t1_, ch_ in h.seg:
        bvc.add(t0_, min(t1_ - t0_, 6.0), root(ch_, 36), 70)

    # ================================================================== general pauses (hit and silence)
    def gp(t0, t1, shift=False):
        for q in s.parts.values():
            keep = []
            for nn in q.notes:
                if t0 - 1e-6 <= nn[0] < t1 - 1e-6:
                    if shift and nn[1] >= 2.0 and nn[0] + nn[1] > t1 + 0.1:
                        nn[1] -= t1 - nn[0]
                        nn[0] = t1
                        keep.append(nn)
                    continue
                if nn[0] < t0 < nn[0] + nn[1]:
                    nn[1] = t0 - nn[0]
                keep.append(nn)
            q.notes = keep
    gp(T(S['lamps'] + 5, 3.0), T(S['build'], 1.0), shift=True)        # after the lamp is kicked over
    gp(T(S['build'] + 7, 3.0), T(S['grand']))                         # one beat of silence before the climax

    # ================================================================== dynamic arcs
    s.set_macro('int', [(0, .78), (3, .80), (5.5, .84), (6, .84), (12, .88), (17.5, .91), (18, .88), (22, .91), (25.8, .92), (26, .94), (30, .96), (32, .92),
                        (33.5, .97), (35, .99), (35.9, .84), (36, .68), (38, .70), (41, .66), (41.9, .62), (42, .76), (46, .84), (49.9, .93),
                        (50, .93), (54, .95), (58, .98), (62, 1.0), (65, 1.0), (65.9, .94), (66, .76), (68, .72), (70, .64), (73.9, .62)])
    s.set_macro('calm', [(0, .76), (3, .78), (5.5, .82), (6, .82), (12, .87), (17.5, .90), (18, .88), (22, .92), (25.8, .94), (26, .95), (30, .96), (32, .92),
                         (33.5, .98), (35.9, .90), (36, .68), (38, .70), (41.9, .66), (42, .74), (46, .86), (49.9, .94), (50, .94), (54, .95), (58, .97), (62, 1.0), (65.9, .96),
                         (66, .74), (68, .70), (70, .66), (73.9, .62)])

    # ================================================================== notes for the lead
    s.notes['form'] = ("bar numbers are 0-based | dawn 0-5 (G aeolian lament, erhu alone, ends on D7) | theme_a 6-17 (Bb ionian: a1 erhu 6-9, a2 erhu+violins+xiao 10-13, a3 falling sequence 14-17) | "
                       "theme_b 18-25 (G aeolian: dizi dance, 3+3+2, yu pentatonic) | siege 26-35 (A in G aeolian 26-29, Shu dialogue 30-33, kit and guitars drop out 30-31, rising sequence 34-35) | "
                       "lamps 36-41 (49 bells go out, Shu motif inverted and augmented, one hit on beat 3 of bar 41, then silence) | build 42-49 (F pedal, accelerando 66-88, Shu cell in diminution climbing, silence on the last beat) | "
                       "grand 50-65 (a1 50-53, a2 54-57, Shu A1+A2 in Bb 58-61, lift to C with both themes 62-65) | elegy 66-69 (A in augmentation, G aeolian) | coda 70-73 (erhu cell, D chord into bar 0)")
    s.notes['development'] = ("modal rotation: the same degrees in Bb ionian (theme_a, grand) and in G aeolian (siege, elegy) | Shu motif: A1 augmented x2 (erhu 0-3), A1+A2 in the bass voice (cello 10-13), "
                              "dialogue and unison (suona/trumpet/erhu 30-33), inversion + augmentation (erhu 36-39), cell in diminution climbing in sequence (trumpet, violins, dizi 44-49), "
                              "A1+A2 against theme A (trombone 54-57), erhu descant (58-61), full statement in Bb (58-61) and in C (62-65), cell augmented (erhu 70-72) | "
                              "A: falling sequence (14-17), rising sequence of its head (34-35), augmentation (66-69), against the Shu motif in C (violins 62-65) | "
                              "B: minor on dizi (18-25), major in C against the Shu motif (62-65), ghost (66-69) | counter-melodies: cello eighths + erhu descant against A (50-57) | "
                              "moving bass (walk) in every section, G pedal (dawn), F pedal (build) | deceptive moves D7 -> Bb (5-6), F -> Gm (57) | quartal chords (lamps) | "
                              "lift Bb -> C through the pivot chord F (61-62), fall back to G aeolian | fills into every section, accelerating pulse (build), general pauses (lamps 41, build 49)")
    return s

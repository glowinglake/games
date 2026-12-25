"""boss: boss and duel music. D phrygian dominant -> Eb phrygian dominant for the last third, 144-160 bpm, 4/4 with 7/8 (2+2+3 and 3+2+2) sections.
Original music. Two fighters: A = suona / trumpet (and erhu), B = lead guitar / violins (and dizi). They trade the CALL (A) and its diatonic inversion RESP (B),
shorter and shorter, then fight together in contrary motion over the boss theme TH (low brass, men's choir) in the finale."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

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
    it = _parse(text)
    for x in it:
        if x[0] == 'n':
            x[1] += k
    return _emit(it)


def inv(text, pivot=None):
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


# ------------------------------------------------------------------ material (degrees of the phrygian dominant: 1 D, 2 Eb, 3 F#, 4 G, 5 A, 6 Bb, 7 C)
CALL = "1/.5 2/.5 3/1 2/.5 1/.5 7,/1 1/.5 2/.5 3/.5 4/.5 5/2"          # fighter A, 2 bars (the augmented second Eb-F# is the colour)
RESP = inv(CALL)                                                       # fighter B: the mirror image, 2 bars
CALL7 = "1/.5 2/.5 3/1 2/.5 1/.5 7,/.5"                                 # one 7/8 bar (3.5 beats)
RESP7 = inv(CALL7)
FRAG = frag(CALL, 0, 3)                                                # "1/.5 2/.5 3/1" the head, 2 beats
TH_A = "1/1.5 1/1.5 2/1 3/1.5 2/1.5 1/1 6,/1.5 7,/1.5 1/1 7,/1.5 6,/1.5 5,/1"        # boss theme, bars 0-3, 3+3+2 motto
TH_B = "3/1.5 3/1.5 4/1 5/1.5 4/1.5 3/1 2/1.5 1/1.5 7,/1 5,/3 r/1"                    # bars 4-7
TH = TH_A + ' ' + TH_B
TH_A7 = "1/1.5 1/1.5 2/1 3/1.5 2/1.5 1/1 6,/1.5 7,/1.5 1/1 7,/1.5 6,/1 5,/1"          # the same with the last bar in 7/8
TH_B7 = "3/1.5 3/1.5 4/1 5/1.5 4/1.5 3/1 2/1.5 1/1.5 7,/1 5,/3 r/.5"
CALL_S = CALL.replace('5/2', '~5/2')                                   # suona: portamento into the long A
RESP_S = RESP.replace('4,/2', '~4,/2')
TAUNT = stretch(CALL, 2)                                               # 4 bars
BRUTE = "1/1 1/.5 2/.5 1/1 b5/1 b5/1.5 4/.5 b5/1 2/1"                  # boss motto: minor seconds D-Eb, G-Ab and the tritone D-Ab (2 bars)
BRUTE_AUG = stretch(BRUTE, 2)                                          # 4 bars
for _t, _b in ((CALL, 8), (RESP, 8), (CALL7, 3.5), (RESP7, 3.5), (FRAG, 2), (TH, 32), (TH_A7, 15.5), (TH_B7, 15.5), (TAUNT, 16), (BRUTE, 8), (BRUTE_AUG, 16)):
    assert abs(length(_t) - _b) < 1e-6, (_t, length(_t), _b)

M, S7 = 4.0, 3.5
PLAN = [('intro', [M] * 6), ('clash_a', [M] * 8), ('odd_a', [S7] * 8), ('clash_b', [M] * 8), ('duel', [M, M, M, S7] * 2), ('breakdown', [M] * 4),
        ('theme', [M] * 8), ('chant', [M] * 8), ('odd_b', [S7] * 8), ('stalk', [M] * 7 + [S7]), ('rise', [M] * 4),
        ('finale_d', [M, M, M, S7] * 2), ('finale_e', [M, M, M, S7, M, M, M, S7, M, M, M, M]), ('out', [M] * 6)]


def build():
    s = Score('boss', 'D phrygian dominant', 144, title='Boss and duel', mode='phrygian_dom')
    s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 2, True, 6.0, 'hall', -9.0
    s.set_meters([m for _, ms in PLAN for m in ms])
    S = {}
    for nm, ms in PLAN:
        S[nm] = s.section(nm, len(ms))
    T, h = s.at, s.harmony
    sD5, sD4, sD3, sD2 = (Scale('D', 'phrygian_dom', o) for o in (5, 4, 3, 2))
    sG5 = Scale('G', 'phrygian_dom', 5)
    sE5, sE4, sE3, sE2 = (Scale('Eb', 'phrygian_dom', o) for o in (5, 4, 3, 2))
    s.allowed_pcs = sD4.pcs() | sE4.pcs() | sG5.pcs() | {1}      # D, Eb (finale) and G (odd_b) phrygian dominant + C# of the A major dominant: every pitch class is used somewhere

    # ================================================================== harmony
    h.add(S['intro'], ['D5', 'Ab5', 'D5', 'D5', 'D5', 'A7sus4'])                                     # tritone D - Ab under the motto
    h.add(S['clash_a'], ['D', 'D', 'Eb', 'D', 'D', 'Gm', 'Eb', 'A'])
    h.add(S['odd_a'], ['D', [(0, 'D'), (2, 'C5')], 'Eb', [(0, 'Eb'), (2, 'Dsus4')], 'Gm', [(0, 'Gm'), (2, 'A')], 'Bb5', [(0, 'A'), (2, 'A7sus4')]])
    h.add(S['clash_b'], ['Gm', 'Gm/Bb', 'D', 'D/F#', 'Bb5', 'C5', 'Eb', 'A'])                      # moving bass: G, Bb, D, F#
    h.add(S['duel'], ['D', 'Eb', 'D/F#', 'A', 'D', 'Eb', 'F#dim', 'E7sus4'])                         # secondary dominant E7sus4 on the last 7/8 bar
    h.add(S['breakdown'], ['D5', 'D5', 'Eb5', 'Ab5'])                                                # pedal slides D -> Ab (tritone)
    h.add(S['theme'], ['D', 'D', 'Bb5', 'C5', 'D', 'D', 'Eb', 'A'])
    h.add(S['chant'], ['D5', 'Eb5', 'D5', 'Eb5', 'Gm', 'Cm', 'D7sus4', 'D7'])                        # D7 = V of G: the key moves to G
    h.add(S['odd_b'], ['G', 'G', 'Ab', 'Bdim', 'Cm', 'Ab', 'G', 'D7'])                              # G phrygian dominant
    h.add(S['stalk'], ['Dq4', 'Gq4', 'Cq4', 'Fq4', 'Bbq4', 'Ebq4', 'Eb7', 'A7sus4'])                 # quartal chords down the circle of fifths, Eb7 = tritone substitute of A7
    h.add(S['rise'], ['A', 'A7', 'A7sus4', 'A'])
    h.add(S['finale_d'], ['D', 'D', 'Gm', 'Gm', 'D', 'D', 'Eb', 'A'])
    h.add(S['finale_e'], ['Eb', 'Eb', 'Abm', 'Abm', 'Eb', 'Eb', 'E', 'Bb', 'Eb', 'E', 'Eb', 'Bb'])
    h.add(S['out'], ['Eb5', 'A5', 'D5', 'D5', 'Ab5', 'Ab7'])                                         # Ab7 -> D5 (bar 0) is a tritone substitute dominant

    # ================================================================== tempo (push into the rise, lift, stalking drop, rit. in the out)
    s.tempo.ramp(T(S['odd_b'] + 7), T(S['stalk']), 144, 132)
    s.tempo.ramp(T(S['stalk'] + 6), T(S['rise']), 132, 144)
    s.tempo.ramp(T(S['rise']), T(S['finale_d']), 144, 156)
    s.tempo.ramp(T(S['finale_e']), T(S['finale_e'] + 2), 156, 160)
    s.tempo.ramp(T(S['out']), T(S['out'] + 3), 160, 144)

    # ================================================================== helpers
    def L(p, bar, text, sc, vel=80, beat=0.0, o=0, st=0, sl=0.4, beats=None):
        if beats is not None:
            assert abs(length(text) - beats) < 1e-6, (p.name, bar, length(text), beats)
        return p.line(T(bar, beat), sc.mn(text, octave_shift=o, steps=st), vel=vel, slide_len=sl)

    def arc(p, b0, *vals, step=1.0):
        pts = []
        for i, v in enumerate(vals):
            k = int(i * step)
            pts.append((T(b0 + k, (i * step - k) * s.bar_len(b0 + k)), 78 + (v - 50) * 0.55))
        p.dyn(pts)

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
        return ()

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

    def stab_at(t, d, vel, nv=5, lo=46, hi=76):
        ch = h.at(t + 0.1)
        ps = vc(ch, nv, lo, hi, None, sounding(MEL_I, t, t + d))
        if len(ps) < 2:
            r = root(ch, 40)
            ps = (r, r + 7, r + 12)
        for x in ps:
            stab.add(t, d, x, vel)

    def pedal(p, b0, b1, lo, vel=80, dmax=8.0):
        for t0, t1, ch in h.span(T(b0), T(b1)):
            p.add(t0, min(t1 - t0, dmax), root(ch, lo), vel)

    def rhy(p, bar, grid, pitch, vel=90, beat=0.0, dur=0.9):
        """grid: str, or (4/4 grid, 7/8 grid); one char per step (X accent, x normal, o ghost); the step is bar length / grid length.
        pitch: int | list | fn(chord) -> int | list"""
        bl = s.bar_len(bar)
        if isinstance(grid, tuple):
            grid = grid[0] if bl == 4.0 else grid[1]
        grid = grid.replace('|', '').replace(' ', '')
        step = (bl - beat) / len(grid)
        t = T(bar, beat)
        for i, c in enumerate(grid):
            if c not in 'Xxo':
                continue
            tt = t + i * step
            v = min(127, vel + 22 if c == 'X' else (vel if c == 'x' else int(vel * 0.55)))
            pp = pitch(h.at(tt + 0.01)) if callable(pitch) else pitch
            for q in (pp if isinstance(pp, (list, tuple)) else [pp]):
                p.add(tt, step * dur, q, v)

    def each(p, b0, b1, grids, pitch, **kw):
        for i, bar in enumerate(range(b0, b1)):
            rhy(p, bar, grids[i % len(grids)] if isinstance(grids, list) else grids, pitch, **kw)

    def gliss(p, bar, beat, lo, hi, up=True, v0=40, v1=75, step=0.125, tonic='D', mode='phrygian_dom'):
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

    def kroot(ch):
        return root(ch, 38)

    def nbr(ch):
        """neighbour tone under the bass riff: the flat second (the phrygian colour) or the note a tone below"""
        r = root(ch, 31)
        return r + 1 if (r + 1) % 12 in s.allowed_pcs else r - 2

    # grids: (4/4 sixteenths, 7/8 eighths)
    CHUG = ('X.xxX.xxX.xxX.xx', 'XxXxXxx')
    CHUG2 = ('X.xxX.xxX.xxX.xx', 'XxxXxXx')           # 3+2+2
    STAB = ('X.......x.......', 'X...x..')
    KICK = ('X..x..x.X...x...', 'X...X..')
    SNARE = ('....X.......X...', '..X...x')
    HAT = ('x.x.x.x.x.x.x.x.', 'xxxxxxx')
    TAIKO = ('X.....x.X..x....', 'X.x.X..')
    TANGGU = ('x.xox.xox.xox.xo', 'xoxoxox')
    HALF_K = ('X.....x.........', 'X.....x')
    HALF_S = ('........X.......', '....X..')

    # ================================================================== parts
    erhu = s.part('lead_erhu', 'erhu', 'both')
    dizi = s.part('lead_dizi', 'dizi', 'both')
    xiao = s.part('lead_xiao', 'xiao', 'calm')
    pipa = s.part('counter_pipa', 'pipa', 'both')
    gz = s.part('guzheng', 'guzheng', 'both')
    harp = s.part('harp', 'harp', 'both')
    bells = s.part('bells', 'bells', 'both')
    wblock = s.part('woodblock', 'woodblock', 'both')
    pizz = s.part('pizz_cb', 'cb_pizz', 'both')
    pizz_v = s.part('pizz_vc', 'vc_pizz', 'calm')
    cbass = s.part('bass_cb', 'cb', 'both', gain=7)
    bsyn = s.part('bass_syn', 'bass_syn', 'both', gain=7)
    bvc = s.part('bass_vc', 'vc', 'both', gain=2)
    pad_c = s.part('pad_str_c', 'str_ens', 'calm')
    choir_c = s.part('pad_choir_c', 'choir_ooh', 'calm')
    taiko_c = s.part('taiko_c', 'taiko', 'calm', gain=-2)
    suona = s.part('lead_suona', 'suona', 'int', gain=-4)
    trump = s.part('lead_trumpet', 'trumpet', 'int', gain=-3)
    gtr = s.part('lead_gtr', 'gtr_lead', 'int', gain=-7)
    vn1 = s.part('lead_vn1', 'vn1_fast', 'int')
    hornS = s.part('lead_horn', 'horn_solo', 'int')
    tromb = s.part('lead_trombone', 'trombone', 'int')
    ch_l = s.part('lead_choir_low', 'choir_low', 'int')
    choir_i = s.part('pad_choir_i', 'choir', 'int')
    shout = s.part('choir_shout', 'choir_low', 'int')
    pad_i = s.part('pad_str_i', 'str_ens', 'int')
    pad_h = s.part('pad_horn', 'horn2', 'int')
    ost_vc = s.part('ost_vc', 'vc_fast', 'int')
    ost_va = s.part('ost_va', 'va_fast', 'int')
    ost_vn = s.part('ost_vn', 'vn2_fast', 'int')
    stab = s.part('brass_stab', 'brass', 'int')
    tuba = s.part('tuba_bass', 'tuba', 'int', gain=6)
    bpick = s.part('bass_pick', 'bass_pick', 'int', gain=4)
    gmute = s.part('gtr_chug', 'gtr_mute', 'int', gain=-2)
    gd1 = s.part('gtr_power_l', 'gtr_dist', 'int', gain=-7)
    gd2 = s.part('gtr_power_r', 'gtr_dist2', 'int', gain=-7)
    taiko = s.part('taiko_i', 'taiko', 'int')
    tanggu = s.part('tanggu', 'tanggu', 'int')
    timp = s.part('timp', 'timp', 'int')
    kit = s.part('kit_power', 'kit_power', 'int')
    rv = s.part('riser', 'revcym', 'int')
    cbd = s.part('cbd', 'cbd', 'int')
    organ = s.part('pad_organ', 'organ', 'both', gain=2)
    vc_m = s.part('lead_vc_motto', 'vc', 'calm')
    hit = s.part('orch_hit', 'orch_hit', 'int')
    MEL_C = [erhu, dizi, xiao, vc_m]
    MEL_I = [erhu, dizi, suona, trump, gtr, vn1, hornS, tromb, ch_l]

    # low end in both layers: arco bass drone, synth sub and low celli on the chord roots
    def low_end(b0, b1, dmax=4.0, vel=(78, 76, 70)):
        pedal(cbass, b0, b1, 31, vel=vel[0], dmax=dmax)
        pedal(bsyn, b0, b1, 28, vel=vel[1], dmax=dmax)
        pedal(bvc, b0, b1, 36, vel=vel[2], dmax=dmax)

    # ================================================================== 1. INTRO  (the boss motto BRUTE in low brass over an organ pedal, one huge pause, the CALL alone, a swell into the clash)
    b = S['intro']
    for L_, sc_, v_, kw_ in ((tromb, sD3, 112, dict(sl=0.2)), (ch_l, sD3, 104, {}), (tuba, sD2, 108, {}), (hornS, sD4, 100, {}), (vc_m, sD3, 100, dict(sl=0.2))):
        L(L_, b, BRUTE, sc_, vel=v_, beats=8, **kw_)
    L(erhu, b, slides(BRUTE, 4), sD4, vel=90, beats=8, sl=0.3)
    for beat, v in ((0, 127), (1, 100), (1.5, 100), (2, 108), (3, 122), (4, 127), (5.5, 100), (6, 100), (7, 118)):
        tt = T(b) + beat
        pit = 38 if beat < 4 else 44
        cbd.add(tt, 0.9, pit, v)
        taiko.add(tt, 0.9, pit, v - 6)
        timp.add(tt, 0.9, pit, v - 4)
        taiko_c.add(tt, 0.9, pit, v - 30)
    kit.add(T(b), 3.0, 49, 118)
    stab_at(T(b), 1.2, 124, nv=4, hi=74)
    stab_at(T(b + 1), 1.2, 120, nv=4, hi=74)
    bells.add(T(b), 3, 74, 70)
    cbd.add(T(b + 2), 0.45, 38, 127)
    timp.add(T(b + 2), 0.45, 38, 127)
    taiko_c.add(T(b + 2), 0.45, 38, 100)
    pedal(organ, b, b + 2, 36, vel=70, dmax=4.0)
    low_end(b, b + 2, dmax=4.0, vel=(90, 88, 82))
    # b3-4: the first CALL alone over the D pedal, b5: a swell into the clash
    L(suona, b + 3, CALL, sD5, vel=104, beats=8, sl=0.35)
    L(erhu, b + 3, CALL, sD5, vel=90, beats=8, sl=0.5)
    arc(erhu, b + 3, 70, 100, 90)
    L(xiao, b + 3, CALL, sD4, vel=70, beats=8, sl=0.5)
    pads(pad_c, b + 3, b + 6, 50, 74, 3, 44)
    arc(pad_c, b + 3, 60, 75, 120)
    pads(choir_c, b + 3, b + 6, 50, 70, 3, 38)
    arc(choir_c, b + 3, 55, 70, 120)
    pads(pad_i, b + 3, b + 6, 48, 72, 3, 50)
    pads(pad_h, b + 3, b + 6, 46, 68, 3, 52)
    low_end(b + 3, b + 6, dmax=6.0)
    pedal(tuba, b + 3, b + 6, 28, vel=84, dmax=6.0)
    pedal(organ, b + 3, b + 6, 36, vel=62, dmax=6.0)
    wblock.hits(T(b + 3), 'x...' * 6, 72, step=1.0, vel=44)
    taiko_c.hits(T(b + 3), 'X.......o.......' * 2, 38, vel=40)
    taiko_c.roll(T(b + 4, 2), T(b + 6), 38, 25, 105, 0.25)
    taiko.hits(T(b + 3), 'X.......o.......' * 2, 38, vel=60)
    timp.roll(T(b + 5), T(b + 6), 38, 40, 118, 0.125)
    taiko.roll(T(b + 5, 2), T(b + 6), 43, 60, 120, 0.125)
    rv.add(T(b + 4, 2), 5.5, 60, 70)
    arps(harp, b + 3, b + 6, 50, 86, rate=0.5, vel=36)
    gliss(gz, b + 4, 2.0, 55, 91, False, 60, 36)
    gliss(gz, b + 5, 2.0, 55, 96, True, 40, 100, 0.0625)
    tomfill(kit, b + 5, 3.0, 1.0, v0=60, v1=116)

    # ================================================================== 2. CLASH A  (call: suona, trumpet; response: lead guitar, violins; the first stretto)
    b = S['clash_a']
    for bar in (b, b + 4):
        low_end(bar, bar + 2)
    for bar in (b + 2, b + 6):
        low_end(bar, bar + 2, vel=(88, 86, 80))
    L(suona, b, CALL_S, sD5, vel=104, beats=8, sl=0.35)                # call 1
    L(erhu, b, CALL, sD5, vel=86, beats=8, sl=0.5)
    L(gtr, b + 2, RESP, sD5, vel=104, beats=8, sl=0.3)                 # response 1: the mirror image
    L(vn1, b + 2, RESP, sD5, vel=88, o=1, beats=8)
    L(dizi, b + 2, RESP, sD5, vel=80, beats=8, sl=0.3)
    L(trump, b + 4, CALL, sD5, vel=108, st=3, beats=8)                 # call 2, a fourth higher
    L(erhu, b + 4, CALL, sD5, vel=90, st=3, beats=8, sl=0.5)
    L(suona, b + 6, frag(CALL, 0, 6), sD5, vel=104, beats=4, sl=0.3)  # stretto: both at once, contrary motion
    L(gtr, b + 6, frag(RESP, 0, 6), sD5, vel=106, beats=4, sl=0.3)
    L(vn1, b + 6, frag(RESP, 0, 6), sD5, vel=90, o=1, beats=4)
    L(dizi, b + 6, frag(RESP, 0, 6), sD5, vel=82, beats=4, sl=0.3)
    L(suona, b + 7, "5/3 ~5/1", sD5, vel=108, beats=4, sl=0.3)
    L(gtr, b + 7, "5/3 ~7/1", sD5, vel=106, beats=4, sl=0.3)
    L(erhu, b + 7, "5/3.5 r/.5", sD5, vel=90, beats=4)
    for bar in range(b, b + 8):
        sparse = bar in (b, b + 1, b + 4, b + 5)
        rhy(gmute, bar, STAB if sparse else CHUG, kroot, vel=88)
        rhy(taiko, bar, ('X.......X.......', 'X...X..') if sparse else TAIKO, 38, vel=92, dur=2.0)
        rhy(bpick, bar, ('X...............', 'X......') if sparse else ('X.xxX.xxX.xxX.xx', 'XxXxXxx'), lambda ch: root(ch, 31), vel=92, dur=0.8)
        if not sparse:
            rhy(bpick, bar, ('.....x.......x..', '.......'), nbr, vel=84, dur=0.8)
        if not sparse:
            rhy(kit, bar, KICK, 36, vel=100)
            rhy(kit, bar, SNARE, 38, vel=104)
            rhy(kit, bar, HAT, 42, vel=62)
            rhy(tanggu, bar, TANGGU, 62, vel=60)
            rhy(ost_vc, bar, ('x.x.x.x.x.x.x.x.', 'xxxxxxx'), lambda ch: root(ch, 43), vel=70, dur=0.7)
        else:
            rhy(kit, bar, ('X...............', 'X......'), 36, vel=96)
            rhy(kit, bar, ('........X.......', '..X....'), 38, vel=70)
    for bar in (b + 2, b + 6):
        rhy(kit, bar, 'X...............', 49, vel=106, dur=3.0)
    each(gd1, b + 2, b + 4, [('X.......x.......', 'X..x...')], power, vel=88, dur=3.0)
    each(gd2, b + 2, b + 4, [('X.......x.......', 'X..x...')], power, vel=88, dur=3.0)
    each(gd1, b + 6, b + 8, [('X.......x.......', 'X..x...')], power, vel=88, dur=3.0)
    each(gd2, b + 6, b + 8, [('X.......x.......', 'X..x...')], power, vel=88, dur=3.0)
    tomfill(kit, b + 3, 3.0, 1.0)
    tomfill(kit, b + 7, 2.0, 2.0, v0=70, v1=120)
    timp.roll(T(b + 7, 2), T(b + 8), 45, 60, 120, 0.125)
    for bar in (b + 2, b + 6):
        rhy(shout, bar, ('X.....x.........', 'X..x...'), lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=92, dur=3.0)
    pads(pad_i, b, b + 8, 48, 72, 3, 52)
    pads(pad_h, b, b + 8, 46, 68, 3, 54)
    pads(pad_c, b, b + 8, 50, 74, 3, 46)
    pads(choir_c, b, b + 8, 50, 70, 3, 40)
    for bar in (b, b + 4):
        stab_at(T(bar), 1.2, 118, nv=4, hi=74)
    # calm: pipa riff, pizzicato and soft taiko take the place of the guitars and kit
    each(pipa, b, b + 8, [('x.xox.xox.xox.xo', 'xoxoxox')], lambda ch: root(ch, 50), vel=60, dur=0.7)
    each(pizz_v, b, b + 8, [('x...x...x...x...', 'x..x..x')], lambda ch: root(ch, 36), vel=70, dur=1.2)
    each(taiko_c, b, b + 8, [('X.....x.X..x....', 'X.x.X..')], 38, vel=60, dur=2.0)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=42)
    gliss(gz, b + 3, 2.0, 55, 91, True, 40, 90)
    gliss(gz, b + 7, 1.0, 55, 91, False, 90, 50)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=40)
    pipa.run(T(b + 7, 2.0), Scale('D', 'phrygian_dom').notes_between(62, 86), step=0.125, v0=55, v1=100, dur=0.4)       # pipa run into the next section

    # ================================================================== 3. ODD A  (7/8, 2+2+3: one-bar call and response; each call a step higher)
    b = S['odd_a']
    low_end(b, b + 8, dmax=3.5)
    for k in range(4):
        L(trump, b + 2 * k, CALL7, sD5, vel=104 + 2 * k, st=k, beats=3.5)
        L(erhu, b + 2 * k, CALL7, sD5, vel=86, st=k, beats=3.5, sl=0.4)
        L(gtr, b + 2 * k + 1, RESP7, sD5, vel=104 + 2 * k, st=k, beats=3.5, sl=0.3)
        L(dizi, b + 2 * k + 1, RESP7, sD5, vel=80, st=k, beats=3.5, sl=0.3)
        L(vn1, b + 2 * k + 1, RESP7, sD5, vel=90, st=k, o=1, beats=3.5)
    each(gmute, b, b + 8, [CHUG], kroot, vel=92, dur=0.7)
    each(taiko, b, b + 8, [TAIKO], 38, vel=92, dur=1.5)
    each(tanggu, b, b + 8, [TANGGU], 62, vel=62)
    each(kit, b, b + 8, [KICK], 36, vel=100)
    each(kit, b, b + 8, [SNARE], 38, vel=104)
    each(kit, b, b + 8, [HAT], 42, vel=64)
    each(bpick, b, b + 8, [('XxXxXxx', 'XxXxXxx')], lambda ch: root(ch, 31), vel=94, dur=0.8)
    each(ost_vc, b, b + 8, [('xxxxxxxxxxxxxx', 'xxxxxxxxxxxxxx')], lambda ch: root(ch, 43), vel=64, dur=0.6)
    each(ost_va, b + 4, b + 8, [('xxxxxxxxxxxxxx', 'xxxxxxxxxxxxxx')], lambda ch: root(ch, 55), vel=62, dur=0.6)
    each(gd1, b + 4, b + 8, [('X..x...', 'X..x...')], power, vel=88, dur=2.0)
    each(gd2, b + 4, b + 8, [('X..x...', 'X..x...')], power, vel=88, dur=2.0)
    rhy(kit, b, 'X......', 49, vel=106, dur=4.0)
    rhy(kit, b + 4, 'X......', 49, vel=106, dur=4.0)
    tomfill(kit, b + 7, 2.0, 1.5, v0=70, v1=118)
    timp.roll(T(b + 7, 1.5), T(b + 8), 43, 70, 120, 0.125)
    for bar in range(b, b + 8, 2):
        stab_at(T(bar), 0.9, 112, nv=4, hi=74)
    pads(pad_i, b, b + 8, 48, 72, 3, 54)
    pads(pad_h, b, b + 8, 46, 68, 3, 56)
    pads(pad_c, b, b + 8, 50, 74, 3, 46)
    pads(choir_c, b, b + 8, 50, 70, 3, 40)
    each(pipa, b, b + 8, [('x.x.x.xxx.x.xx', 'x.x.x.xxx.x.xx')], lambda ch: root(ch, 50), vel=62, dur=0.3)
    each(pizz_v, b, b + 8, [('x.x.x.x', 'x.x.x.x')], lambda ch: root(ch, 36), vel=72, dur=0.8)
    each(taiko_c, b, b + 8, [('X.x.X..', 'X.x.X..')], 38, vel=60, dur=1.5)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=42)
    gliss(gz, b + 3, 1.0, 55, 91, True, 40, 90)
    gliss(gz, b + 7, 1.0, 55, 91, False, 90, 50)
    wblock.hits(T(b), 'x.x.x.x.' * 8, 72, step=0.5, vel=42)

    # ================================================================== 4. CLASH B  (roles swapped: the guitar calls, the suona answers; heavier)
    b = S['clash_b']
    low_end(b, b + 8, dmax=2.0, vel=(86, 84, 78))
    L(gtr, b, CALL, sD4, vel=108, beats=8, sl=0.3, o=0)
    L(vn1, b, CALL, sD4, vel=86, beats=8, o=1)
    L(dizi, b, CALL, sD4, vel=76, beats=8, sl=0.3, o=1)
    L(suona, b + 2, RESP_S, sD5, vel=106, beats=8, sl=0.3)
    L(erhu, b + 2, RESP, sD5, vel=88, beats=8, sl=0.5)
    L(gtr, b + 4, CALL, sD4, vel=108, st=3, beats=8, sl=0.3)
    L(vn1, b + 4, CALL, sD4, vel=88, st=3, o=1, beats=8)
    L(trump, b + 6, RESP, sD5, vel=108, st=3, beats=8)
    L(suona, b + 6, RESP_S, sD5, vel=100, st=3, beats=8, sl=0.3)
    L(hornS, b + 6, RESP, sD4, vel=90, st=3, beats=8)
    L(erhu, b + 6, RESP, sD5, vel=84, st=3, beats=8, sl=0.5)
    for bar in range(b, b + 8):
        rhy(gmute, bar, ('XxxxXxxxXxxxXxxx', 'XxxXxXx'), lambda ch: root(ch, 40), vel=94, dur=0.7)
        rhy(kit, bar, ('X.xxX.xxX.xxX.xx', 'XxXxXxx'), 36, vel=100)
        rhy(kit, bar, SNARE, 38, vel=106)
        rhy(kit, bar, ('x.x.x.x.x.x.x.x.', 'xxxxxxx'), 46, vel=58, dur=0.5)
        rhy(taiko, bar, ('X..x..x.X..x..x.', 'X.x.X..'), 38, vel=96, dur=1.5)
        rhy(tanggu, bar, TANGGU, 62, vel=64)
        rhy(bpick, bar, ('X.xxX.xxX.xxX.xx', 'XxXxXxx'), lambda ch: root(ch, 31), vel=96, dur=0.8)
        rhy(bpick, bar, ('.....x.......x..', '.......'), nbr, vel=86, dur=0.8)
        rhy(ost_vc, bar, ('xxxxxxxxxxxxxxxx', 'xxxxxxx'), lambda ch: root(ch, 43), vel=66, dur=0.6)
    each(gd1, b + 4, b + 8, [('X.......X.......', 'X..X...')], power, vel=92, dur=3.0)
    each(gd2, b + 4, b + 8, [('X.......X.......', 'X..X...')], power, vel=92, dur=3.0)
    for bar in (b, b + 4):
        rhy(kit, bar, 'X...............', 49, vel=108, dur=3.0)
    each(shout, b + 2, b + 8, [('X.....x.........', 'X..x...')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=90, dur=3.0)
    tomfill(kit, b + 3, 3.0, 1.0)
    tomfill(kit, b + 7, 2.0, 2.0, v0=70, v1=122)
    timp.roll(T(b + 7, 2), T(b + 8), 45, 60, 122, 0.125)
    pads(pad_i, b, b + 8, 48, 72, 3, 56)
    pads(pad_h, b, b + 8, 46, 68, 3, 58)
    pads(choir_i, b + 4, b + 8, 50, 72, 3, 60)
    pads(pad_c, b, b + 8, 50, 74, 3, 48)
    pads(choir_c, b, b + 8, 50, 70, 3, 42)
    for bar in (b, b + 4):
        stab_at(T(bar), 1.2, 118, nv=4, hi=74)
    each(pipa, b, b + 8, [('xxoxxoxxoxxoxxox', 'xoxxoxx')], lambda ch: root(ch, 50), vel=62, dur=0.5)
    each(pizz_v, b, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 36), vel=72, dur=0.9)
    each(taiko_c, b, b + 8, [('X..x..x.X..x..x.', 'X.x.X..')], 38, vel=64, dur=1.5)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=44)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=42)
    gliss(gz, b + 3, 2.0, 55, 91, True, 40, 90)
    gliss(gz, b + 7, 2.0, 55, 91, False, 90, 50)
    pipa.run(T(b + 7, 2.0), Scale('D', 'phrygian_dom').notes_between(55, 91)[::-1][:16], step=0.125, v0=100, v1=60, dur=0.4)

    # ================================================================== 5. DUEL  (3 bars of 4/4 + one of 7/8, twice: the exchange shrinks to half a bar; each bar a step higher)
    b = S['duel']
    low_end(b, b + 8, dmax=2.0, vel=(86, 84, 78))
    for k in range(8):
        bar = b + k
        a_ = seq(FRAG, k % 4 + (2 if k >= 4 else 0))
        b_ = seq(inv(FRAG), -(k % 4) - (2 if k >= 4 else 0))
        if s.bar_len(bar) == 4.0:
            for p_, sc_, v_, o_ in ((suona, sD5, 104, 0), (trump, sD5, 108, 0), (erhu, sD5, 86, 0)):
                L(p_, bar, a_, sc_, vel=v_, o=o_, beats=2, sl=0.3)
            for p_, sc_, v_, o_ in ((gtr, sD5, 106, 0), (vn1, sD5, 90, 1), (dizi, sD5, 80, 0)):
                L(p_, bar, b_, sc_, vel=v_, o=o_, beat=2.0, sl=0.3)
        else:
            for p_, sc_, v_, o_ in ((suona, sD5, 104, 0), (trump, sD5, 108, 0), (erhu, sD5, 86, 0)):
                L(p_, bar, a_, sc_, vel=v_, o=o_, beats=2, sl=0.3)
            for p_, sc_, v_, o_ in ((gtr, sD5, 106, 0), (vn1, sD5, 90, 1), (dizi, sD5, 80, 0)):
                L(p_, bar, "1/.5 7,/.5 6,/.5", sc_, vel=v_, o=o_, beat=2.0, st=-(k // 4), sl=0.3)
        rhy(gmute, bar, ('XxxxXxxxXxxxXxxx', 'XxxXxXx'), lambda ch: root(ch, 40), vel=94, dur=0.7)
        rhy(kit, bar, ('X.xxX.xxX.xxX.xx', 'XxXxXxx'), 36, vel=102)
        rhy(kit, bar, SNARE, 38, vel=106)
        rhy(kit, bar, HAT, 42, vel=64)
        rhy(taiko, bar, TAIKO, 38, vel=98, dur=1.5)
        rhy(tanggu, bar, ('xxxxxxxxxxxxxxxx', 'xoxoxox'), 62, vel=62)
        rhy(bpick, bar, ('X.xxX.xxX.xxX.xx', 'XxXxXxx'), lambda ch: root(ch, 31), vel=98, dur=0.8)
        rhy(bpick, bar, ('.....x.......x..', '.......'), nbr, vel=86, dur=0.8)
        rhy(ost_va, bar, ('xxxxxxxxxxxxxxxx', 'xxxxxxx'), lambda ch: root(ch, 55), vel=64, dur=0.6)
        rhy(gd1, bar, ('X...x...X...x...', 'X.x.X..'), power, vel=88, dur=1.2)
        rhy(gd2, bar, ('X...x...X...x...', 'X.x.X..'), power, vel=88, dur=1.2)
        rhy(pipa, bar, ('xxoxxoxxoxxoxxox', 'xoxxoxx'), lambda ch: root(ch, 50), vel=62, dur=0.5)
        rhy(pizz_v, bar, ('x.x.x.x.x.x.x.x.', 'x.x.x.x'), lambda ch: root(ch, 36), vel=72, dur=0.9)
        rhy(taiko_c, bar, ('X..x..x.X..x..x.', 'X.x.X..'), 38, vel=64, dur=1.5)
    for bar in (b, b + 4):
        rhy(kit, bar, 'X...............', 49, vel=108, dur=3.0)
    tomfill(kit, b + 3, 1.5, 2.0, v0=70, v1=118)
    tomfill(kit, b + 7, 1.5, 2.0, v0=80, v1=124)
    timp.roll(T(b + 7, 1.5), T(b + 8), 45, 70, 124, 0.125)
    each(shout, b, b + 8, [('X.....x.....X.x.', 'X..x...')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=88, dur=2.0)
    pads(pad_i, b, b + 8, 48, 72, 3, 56)
    pads(pad_h, b, b + 8, 46, 68, 3, 58)
    pads(choir_i, b, b + 8, 50, 72, 3, 56)
    pads(pad_c, b, b + 8, 50, 74, 3, 50)
    pads(choir_c, b, b + 8, 50, 70, 3, 44)
    arps(harp, b, b + 8, 55, 91, rate=0.25, vel=44)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=46)
    gliss(gz, b + 3, 2.0, 55, 91, True, 40, 95)
    gliss(gz, b + 7, 2.0, 55, 91, False, 95, 50)

    # ================================================================== 6. BREAKDOWN  (one drum, the erhu taunts with the CALL in augmentation; hit and silence)
    b = S['breakdown']
    L(erhu, b, slides(TAUNT, 1), sD5, vel=96, beats=16, sl=0.7)
    arc(erhu, b, 70, 95, 105, 90, 60)
    # the three kingdoms glimpsed over the taunt: the cells of WEI (horn / xiao), SHU (dizi), WU (guzheng) from motifs.py, played in the phrygian dominant
    wc, sc_, uc = motifs.WEI['cell'], motifs.SHU['cell'], motifs.WU['cell']
    L(hornS, b + 1, wc + " " + wc, sD3, vel=86, beats=6, sl=0.2)
    L(xiao, b + 1, wc + " " + wc, sD4, vel=64, beats=6, sl=0.3)
    L(dizi, b + 2, sc_, sD5, vel=80, beats=4, sl=0.3)
    L(gz, b + 3, uc + " " + uc, sD4, vel=84, beats=4)
    pedal(cbass, b, b + 4, 31, vel=84, dmax=8.0)
    pedal(bsyn, b, b + 4, 28, vel=80, dmax=8.0)
    pedal(bvc, b, b + 4, 36, vel=74, dmax=8.0)
    pedal(tuba, b, b + 4, 28, vel=80, dmax=8.0)
    each(taiko, b, b + 4, [('X.......X...X.x.', 'X.x.X..')], 38, vel=100, dur=2.0)
    each(taiko_c, b, b + 4, [('X.......X...X.x.', 'X.x.X..')], 38, vel=70, dur=2.0)
    each(tanggu, b + 1, b + 4, [('..x...x...x.x.x.', 'xoxoxox')], 62, vel=62)
    wblock.hits(T(b), 'x.......' * 8, 72, step=0.5, vel=44)
    pads(pad_c, b, b + 4, 50, 74, 3, 42)
    pads(choir_c, b + 1, b + 4, 50, 70, 3, 36)
    pads(pad_i, b + 1, b + 4, 48, 72, 3, 50)
    pads(pad_h, b + 2, b + 4, 46, 68, 3, 52)
    arc(pad_i, b + 1, 60, 80, 100)
    pipa.line(T(b + 1), 'D4%/4 D4%/4 Eb4%/4', vel=56)
    timp.roll(T(b + 3), T(b + 3, 2.5), 38, 40, 120, 0.125)
    rv.add(T(b + 2, 2), 5, 60, 72)
    bells.add(T(b + 2), 4, 86, 60)
    arps(harp, b, b + 4, 50, 86, rate=1.0, vel=34, pattern='down')

    # ================================================================== 7. THEME  (half time: the boss theme TH in trombone, tuba, men's choir and horns; the CALL shouts back in the trumpets)
    b = S['theme']
    low_end(b, b + 8, dmax=4.0, vel=(88, 86, 80))
    L(tromb, b, TH, sD3, vel=108, beats=32, sl=0.2)
    L(ch_l, b, TH, sD3, vel=100, beats=32)
    L(hornS, b, TH, sD4, vel=96, beats=32)
    L(tuba, b, TH, sD2, vel=96, beats=32)
    L(erhu, b, TH, sD5, vel=80, beats=32, sl=0.5)
    for bar in (b + 3, b + 7):
        L(trump, bar, "r/2 " + FRAG, sD5, vel=112, st=2 if bar == b + 7 else 0, beats=4, sl=0.3)
        L(suona, bar, "r/2 " + FRAG, sD5, vel=104, st=2 if bar == b + 7 else 0, beats=4, sl=0.3)
    each(taiko, b, b + 8, [('X.....x.X.......', 'X.....x')], 38, vel=104, dur=2.0)
    each(kit, b, b + 8, [HALF_K], 36, vel=104)
    each(kit, b, b + 8, [HALF_S], 38, vel=108)
    each(kit, b, b + 8, [('x...x...x...x...', 'x.x.x.x')], 42, vel=64)
    each(kit, b, b + 8, [('X...............', 'X......')], 49, vel=100, dur=3.0)
    each(gmute, b, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], kroot, vel=96, dur=0.8)
    each(gd1, b, b + 8, [('X...............', 'X......')], power, vel=94, dur=4.0)
    each(gd2, b, b + 8, [('X...............', 'X......')], power, vel=94, dur=4.0)
    each(bpick, b, b + 8, [('X.x.x.x.X.x.x.x.', 'XxXxXxx')], lambda ch: root(ch, 31), vel=98, dur=1.4)
    each(bpick, b, b + 8, [('..............x.', '.......')], nbr, vel=86, dur=0.8)
    each(tanggu, b + 4, b + 8, [('..x...x...x.x.x.', 'xoxoxox')], 62, vel=58)
    each(shout, b, b + 8, [('X.....x.........', 'X......')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=92, dur=3.0)
    for bar in (b + 3, b + 7):
        tomfill(kit, bar, 3.0, 1.0, v0=70, v1=118)
        timp.roll(T(bar, 2.5), T(bar + 1), 43, 70, 120, 0.125)
    pads(pad_i, b, b + 8, 48, 72, 3, 56)
    pads(pad_h, b + 4, b + 8, 46, 68, 3, 62)
    pads(choir_i, b, b + 8, 50, 72, 3, 58)
    pads(pad_c, b, b + 8, 50, 74, 3, 48)
    pads(choir_c, b, b + 8, 50, 70, 3, 44)
    each(pipa, b, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 50), vel=64, dur=0.6)
    each(pizz_v, b, b + 8, [('X...x...X...x...', 'X..x...')], lambda ch: root(ch, 36), vel=76, dur=1.5)
    each(taiko_c, b, b + 8, [('X.....x.X.......', 'X.....x')], 38, vel=66, dur=2.0)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=40)
    wblock.hits(T(b), 'x...' * 16, 72, step=1.0, vel=44)

    # ================================================================== 8. CHANT  (shouts on 3+3+2, taiko against the chugs; the suona taunts between)
    b = S['chant']
    low_end(b, b + 8, dmax=4.0, vel=(88, 86, 80))
    each(shout, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 38), root(ch, 38) + 7, root(ch, 38) + 12], vel=100, dur=2.4)
    each(ch_l, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 50)], vel=96, dur=2.4)
    each(choir_i, b + 4, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 50), root(ch, 50) + 7], vel=94, dur=2.4)
    each(taiko, b, b + 8, [('X.....x.....X.x.', 'X.x.X..'), ('x.x.X.x.x.X.X.x.', 'X.x.X..')], 38, vel=104, dur=1.5)
    each(taiko, b, b + 8, [('..x.............', 'x......')], 62, vel=70, dur=1.0)
    each(tanggu, b, b + 8, [TANGGU], 62, vel=64)
    each(gmute, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], kroot, vel=100, dur=1.8)
    each(gd1, b + 4, b + 8, [('X.....X.....X.X.', 'X.x.X..')], power, vel=96, dur=1.8)
    each(gd2, b + 4, b + 8, [('X.....X.....X.X.', 'X.x.X..')], power, vel=96, dur=1.8)
    each(kit, b, b + 8, [('X.....x.....X.x.', 'X.x.X..')], 36, vel=104)
    each(kit, b, b + 8, [('........X.......', '..X....')], 38, vel=104)
    each(kit, b + 4, b + 8, [('x.x.x.x.x.x.x.x.', 'xxxxxxx')], 42, vel=66)
    each(bpick, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: root(ch, 31), vel=100, dur=1.2)
    for bar, k in ((b + 3, 1), (b + 7, 3)):
        L(suona, bar, "r/2 " + seq(FRAG, k), sD5, vel=106, beats=4, sl=0.3)
        L(erhu, bar, "r/2 " + seq(FRAG, k), sD5, vel=84, beats=4, sl=0.4)
    pads(pad_i, b, b + 8, 48, 72, 3, 56)
    pads(pad_h, b, b + 8, 46, 68, 3, 60)
    pads(pad_c, b, b + 8, 50, 74, 3, 48)
    pads(choir_c, b, b + 8, 50, 70, 3, 44)
    each(pipa, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: root(ch, 50), vel=70, dur=1.0)
    each(taiko_c, b, b + 8, [('X.....x.....X.x.', 'X.x.X..')], 38, vel=66, dur=1.5)
    each(pizz_v, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: root(ch, 36), vel=76, dur=1.2)
    for bar in (b + 3, b + 7):
        tomfill(kit, bar, 3.0, 1.0, v0=70, v1=120)
        timp.roll(T(bar, 2.5), T(bar + 1), 43, 70, 122, 0.125)
    rhy(kit, b, 'X...............', 49, vel=106, dur=3.0)
    rhy(kit, b + 4, 'X...............', 49, vel=106, dur=3.0)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=40)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=44)

    # ================================================================== 9. ODD B  (7/8 in 3+2+2 on G; the call and response in G; violins in sixteenths)
    b = S['odd_b']
    low_end(b, b + 8, dmax=3.5, vel=(88, 86, 80))
    for k in range(4):
        L(trump, b + 2 * k, CALL7, sG5, vel=106 + 2 * k, st=k, beats=3.5)
        L(suona, b + 2 * k, CALL7, sG5, vel=98, st=k, beats=3.5, sl=0.3)
        L(erhu, b + 2 * k, CALL7, sG5, vel=84, st=k, beats=3.5, sl=0.4)
        L(gtr, b + 2 * k + 1, RESP7, sG5, vel=108, st=k, beats=3.5, sl=0.3)
        L(dizi, b + 2 * k + 1, RESP7, sG5, vel=80, st=k, beats=3.5, sl=0.3)
        L(vn1, b + 2 * k + 1, RESP7, sG5, vel=92, st=k, o=1, beats=3.5)
    each(gmute, b, b + 8, [CHUG2], kroot, vel=96, dur=0.7)
    each(kit, b, b + 8, [('X..X.X.', 'X..X.X.')], 36, vel=102)
    each(kit, b, b + 8, [('...X...', '...X...')], 38, vel=106)
    each(kit, b, b + 8, [('xxxxxxx', 'xxxxxxx')], 42, vel=64)
    each(taiko, b, b + 8, [('X..x.x.', 'X..x.x.')], lambda ch: root(ch, 38), vel=100, dur=1.5)
    each(tanggu, b, b + 8, [('xoxxoxx', 'xoxxoxx')], 62, vel=64)
    each(bpick, b, b + 8, [('XxxXxXx', 'XxxXxXx')], lambda ch: root(ch, 31), vel=98, dur=0.8)
    each(ost_vn, b, b + 8, [('xxxxxxxxxxxxxx', 'xxxxxxxxxxxxxx')], lambda ch: ch.tones_in(62, 74)[:1], vel=66, dur=0.6)
    each(ost_vc, b, b + 8, [('xxxxxxxxxxxxxx', 'xxxxxxxxxxxxxx')], lambda ch: root(ch, 43), vel=68, dur=0.6)
    each(gd1, b + 4, b + 8, [('X..X.X.', 'X..X.X.')], power, vel=92, dur=1.4)
    each(gd2, b + 4, b + 8, [('X..X.X.', 'X..X.X.')], power, vel=92, dur=1.4)
    each(shout, b, b + 8, [('X......', 'X......')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=92, dur=3.0)
    rhy(kit, b, 'X......', 49, vel=106, dur=4.0)
    rhy(kit, b + 4, 'X......', 49, vel=106, dur=4.0)
    tomfill(kit, b + 7, 1.5, 2.0, v0=70, v1=122)
    pads(pad_i, b, b + 8, 48, 72, 3, 56)
    pads(pad_h, b, b + 8, 46, 68, 3, 60)
    pads(choir_i, b + 2, b + 8, 50, 72, 3, 58)
    pads(pad_c, b, b + 8, 50, 74, 3, 48)
    pads(choir_c, b, b + 8, 50, 70, 3, 44)
    each(pipa, b, b + 8, [('XxxXxXx', 'XxxXxXx')], lambda ch: root(ch, 50), vel=64, dur=0.6)
    each(pizz_v, b, b + 8, [('XxxXxXx', 'XxxXxXx')], lambda ch: root(ch, 36), vel=74, dur=0.8)
    each(taiko_c, b, b + 8, [('X..x.x.', 'X..x.x.')], 38, vel=64, dur=1.5)
    arps(harp, b, b + 8, 55, 91, rate=0.5, vel=42)
    gliss(gz, b + 3, 1.0, 55, 91, True, 40, 90)
    gliss(gz, b + 7, 1.0, 55, 91, False, 90, 50)
    wblock.hits(T(b), 'x.x.x.x.' * 8, 72, step=0.5, vel=42)

    # ================================================================== 10. STALK  (slower, quiet: the CALL in half-speed on the erhu, dizi answers; low drone, heartbeat, tension)
    b = S['stalk']
    low_end(b, b + 8, dmax=6.0, vel=(74, 72, 66))
    L(erhu, b, slides(stretch(CALL, 1.5), 2), sD5, vel=84, beats=12, sl=0.6)
    L(dizi, b + 3, stretch(RESP, 1.5), sD5, vel=70, beats=12, sl=0.5)
    L(xiao, b + 6, "5/2 r/1.5", sD4, vel=56, o=0, beats=3.5, sl=0.5)
    arc(erhu, b, 60, 85, 80, 100)
    pads(pad_c, b, b + 8, 50, 74, 3, 40)
    pads(choir_c, b, b + 8, 50, 70, 3, 36)
    pads(pad_i, b, b + 8, 48, 72, 3, 46)
    pads(pad_h, b, b + 8, 46, 68, 3, 46)
    arc(pad_i, b, 55, 65, 75, 85, 95, 100, 105, 110)
    pads(choir_i, b + 2, b + 8, 50, 72, 3, 44)
    arc(choir_i, b + 2, 60, 70, 80, 90, 100, 110)
    each(pizz, b, b + 8, [('x...x...x...x...', 'x..x..x')], lambda ch: root(ch, 31), vel=64, dur=1.2)
    each(pizz_v, b, b + 8, [('..x...x...x...x.', '.x..x..')], lambda ch: root(ch, 43), vel=62, dur=0.8)
    each(pipa, b, b + 8, [('X...............', 'X......')], lambda ch: root(ch, 50), vel=50, dur=3.5)
    each(taiko, b, b + 8, [('X.......o.......', 'X..o...')], lambda ch: root(ch, 38), vel=64, dur=2.0)
    each(taiko_c, b, b + 8, [('X.......o.......', 'X..o...')], lambda ch: root(ch, 38), vel=52, dur=2.0)
    each(wblock, b, b + 8, [('x...x...x...x...', 'x..x..x')], 72, vel=50, dur=0.5)
    timp.roll(T(b + 5), T(b + 6), 38, 30, 70, 0.25)
    timp.roll(T(b + 7), T(b + 7, 3.5), 38, 40, 110, 0.125)
    arps(harp, b, b + 8, 50, 91, rate=1.0, vel=32, pattern='up')
    gliss(gz, b + 3, 2.0, 55, 91, False, 50, 26)
    for k_, bar in enumerate((b, b + 2, b + 4, b + 6)):
        bells.add(T(bar), 2.0, [79, 77, 87, 79][k_], 56)
    each(ost_vc, b + 4, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 43), vel=56, dur=0.6)
    each(ost_va, b + 6, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 55), vel=56, dur=0.6)

    # ================================================================== 11. RISE  (A pedal, accelerando 144 -> 156, the CALL's head in sequence, accelerating pulse, riser, general pause)
    b = S['rise']
    low_end(b, b + 4, dmax=8.0, vel=(92, 90, 84))
    heads = ' '.join(seq(FRAG, k) for k in range(8))              # 8 x 2 beats = 4 bars, each head a step higher
    L(trump, b, heads, sD5, vel=96, beats=16, sl=0.2)
    arc(trump, b, 80, 95, 110, 120)
    L(vn1, b, heads, sD5, vel=84, beats=16)
    L(erhu, b, heads, sD5, vel=84, beats=16, sl=0.2)
    L(dizi, b, heads, sD5, vel=76, beats=16, sl=0.2)
    for bar in range(b, b + 4):
        g_ = ['X...x...X...x...', 'X.x.X.x.X.x.X.x.', 'XxxxXxxxXxxxXxxx', 'XxxxxxxxXxxxxxxx'][bar - b]
        rhy(taiko, bar, g_, 38, vel=76 + 8 * (bar - b), dur=0.8)
        rhy(tanggu, bar, g_.replace('X', 'x'), 62, vel=62 + 6 * (bar - b))
        rhy(ost_vc, bar, g_.replace('X', 'x') if bar > b else 'x.x.x.x.x.x.x.x.', lambda ch: root(ch, 43), vel=64 + 6 * (bar - b), dur=0.6)
        rhy(ost_va, bar, g_.replace('X', 'x') if bar > b + 1 else 'x.x.x.x.x.x.x.x.', lambda ch: root(ch, 55), vel=60 + 6 * (bar - b), dur=0.6)
        rhy(gmute, bar, g_.replace('X', 'x') if bar > b else 'x.x.x.x.x.x.x.x.', kroot, vel=84 + 4 * (bar - b), dur=0.7)
        rhy(pipa, bar, g_.replace('X', 'x'), lambda ch: root(ch, 50), vel=62 + 4 * (bar - b), dur=0.4)
        rhy(taiko_c, bar, g_, 38, vel=56 + 6 * (bar - b), dur=0.8)
    for bar in (b + 2, b + 3):
        rhy(kit, bar, ('X.x.X.x.X.x.X.x.'), 38, vel=84 + 6 * (bar - b))
        rhy(kit, bar, ('X...X...X...X...'), 36, vel=100)
    timp.roll(T(b), T(b + 4, 3.0), 45, 40, 124, 0.25)
    rv.add(T(b + 1), 11, 60, 80)
    pads(pad_i, b, b + 4, 48, 72, 3, 60)
    pads(pad_h, b, b + 4, 46, 68, 3, 62)
    pads(choir_i, b, b + 4, 50, 72, 3, 62)
    arc(pad_i, b, 70, 85, 100, 120)
    arc(choir_i, b, 70, 85, 100, 120)
    pads(pad_c, b, b + 4, 50, 74, 3, 50)
    pads(choir_c, b, b + 4, 50, 70, 3, 44)
    arps(harp, b, b + 4, 55, 91, rate=0.25, vel=46)
    gliss(gz, b + 3, 1.0, 55, 100, True, 50, 115, 0.0625)
    each(shout, b + 2, b + 4, [('X...X...X...X...')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=96, dur=0.9)

    # ================================================================== 12. FINALE D  (both fighters at once in contrary motion, TH underneath; guitars, choir, everything)
    b = S['finale_d']
    low_end(b, b + 8, dmax=2.0, vel=(94, 92, 86))
    for k in range(2):
        bar = b + 4 * k
        L(suona, bar, CALL_S, sD5, vel=106, beats=8, sl=0.3)
        L(trump, bar, CALL, sD5, vel=110, beats=8)
        L(erhu, bar, CALL, sD5, vel=88, beats=8, sl=0.4)
        L(gtr, bar, RESP, sD5, vel=106, beats=8, sl=0.3)
        L(vn1, bar, RESP, sD5, vel=92, o=1, beats=8)
        L(dizi, bar, RESP, sD5, vel=82, beats=8, sl=0.3)
    # bars 2-3 and 6-7: the heads in the 3rd/4th bar, the 7/8 bar closes on A
    for k in range(2):
        bar = b + 4 * k + 2
        L(suona, bar, FRAG + " " + seq(FRAG, 1), sD5, vel=106, beats=4, st=2 * k, sl=0.3)
        L(trump, bar, FRAG + " " + seq(FRAG, 1), sD5, vel=110, beats=4, st=2 * k)
        L(gtr, bar, inv(FRAG) + " " + seq(inv(FRAG), -1), sD5, vel=106, beats=4, st=-2 * k, sl=0.3)
        L(vn1, bar, inv(FRAG) + " " + seq(inv(FRAG), -1), sD5, vel=92, o=1, beats=4, st=-2 * k)
    L(dizi, b + 3, "5t/3.5", sD5, vel=86, beats=3.5, sl=0.3)
    L(dizi, b + 7, "5t/3.5", sD5, vel=86, beats=3.5, sl=0.3)
    L(suona, b + 3, "5/2 ~4/.5 ~5/1", sD5, vel=108, beats=3.5, sl=0.3)
    L(trump, b + 3, "5/2 ~5/1.5", sD5, vel=110, beats=3.5)
    L(gtr, b + 3, "5/2 ~7/1.5", sD5, vel=106, beats=3.5, sl=0.3)
    L(suona, b + 7, "5/2 ~4/.5 ~5/1", sD5, vel=108, beats=3.5, sl=0.3)
    L(trump, b + 7, "5/2 ~5/1.5", sD5, vel=110, beats=3.5)
    L(gtr, b + 7, "5/2 ~7/1.5", sD5, vel=106, beats=3.5, sl=0.3)
    # theme in the bass: trombone + men's choir + tuba (first 4 bars of TH, twice)
    L(tromb, b, TH_A7, sD3, vel=106, beats=15.5, sl=0.2)
    L(ch_l, b, TH_A7, sD3, vel=100, beats=15.5)
    L(tuba, b, TH_A7, sD2, vel=100, beats=15.5)
    L(tromb, b + 4, TH_B7, sD3, vel=106, beats=15.5, sl=0.2)
    L(ch_l, b + 4, TH_B7, sD3, vel=100, beats=15.5)
    L(tuba, b + 4, TH_B7, sD2, vel=100, beats=15.5)
    arc(tromb, b, 100, 110, 110, 105, 110, 115, 115, 110)
    each(taiko, b, b + 8, [('X..x..x.X..x..x.', 'X.x.X..'), ('XxxxXxxxXxxxXxxx', 'X.x.X..')], 38, vel=104, dur=1.2)
    each(kit, b, b + 8, [('X.xxX.xxX.xxX.xx', 'XxXxXxx')], 36, vel=104)
    each(kit, b, b + 8, [SNARE], 38, vel=108)
    each(kit, b, b + 8, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], 42, vel=64)
    each(tanggu, b, b + 8, [('xxxxxxxxxxxxxxxx', 'xoxoxox')], 62, vel=64)
    each(gmute, b, b + 8, [('XxxxXxxxXxxxXxxx', 'XxxXxXx')], lambda ch: root(ch, 40), vel=96, dur=0.7)
    each(gd1, b, b + 8, [('X.......X.......', 'X..X...')], power, vel=94, dur=3.0)
    each(gd2, b, b + 8, [('X.......X.......', 'X..X...')], power, vel=94, dur=3.0)
    each(bpick, b, b + 8, [('X.xxX.xxX.xxX.xx', 'XxXxXxx')], lambda ch: root(ch, 31), vel=100, dur=0.8)
    each(bpick, b, b + 8, [('.....x.......x..', '.......')], nbr, vel=88, dur=0.8)
    each(ost_vc, b, b + 8, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], lambda ch: root(ch, 43), vel=68, dur=0.6)
    each(ost_va, b, b + 8, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], lambda ch: root(ch, 55), vel=64, dur=0.6)
    each(shout, b, b + 8, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=98, dur=2.0)
    for bar in (b, b + 4):
        rhy(kit, bar, 'X...............', 49, vel=110, dur=3.0)
        stab_at(T(bar), 1.5, 120, nv=5, hi=76)
    tomfill(kit, b + 3, 1.5, 2.0, v0=80, v1=124)
    tomfill(kit, b + 7, 1.5, 2.0, v0=80, v1=126)
    timp.roll(T(b + 7, 1.5), T(b + 8), 45, 70, 124, 0.125)
    pads(pad_i, b, b + 8, 46, 76, 4, 70)
    pads(pad_h, b, b + 8, 44, 68, 3, 70)
    pads(choir_i, b, b + 8, 50, 74, 4, 70)
    pads(pad_c, b, b + 8, 50, 76, 3, 58)
    pads(choir_c, b, b + 8, 50, 72, 3, 52)
    arps(harp, b, b + 8, 55, 96, rate=0.25, vel=52)
    each(pipa, b, b + 8, [('xxoxxoxxoxxoxxox', 'xoxxoxx')], lambda ch: root(ch, 50), vel=64, dur=0.5)
    each(pizz_v, b, b + 8, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 36), vel=76, dur=0.9)
    each(taiko_c, b, b + 8, [('X..x..x.X..x..x.', 'X.x.X..')], 38, vel=66, dur=1.5)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 8, 72, vel=46)
    gliss(gz, b + 3, 1.0, 55, 96, True, 50, 105, 0.0625)
    gliss(gz, b + 7, 1.0, 55, 96, True, 50, 105, 0.0625)
    bells.add(T(b), 4, 86, 66); bells.add(T(b + 4), 4, 89, 66)

    # ================================================================== 13. FINALE E  (up a semitone: Eb phrygian dominant; the same fight, higher, plus the choir; TH in horns)
    b = S['finale_e']
    low_end(b, b + 12, dmax=2.0, vel=(96, 94, 88))
    for k, bar in enumerate((b, b + 4, b + 8)):
        L(suona, bar, CALL_S, sE5, vel=108, beats=8, sl=0.3, st=0 if k < 2 else 3)
        L(trump, bar, CALL, sE5, vel=112, beats=8, st=0 if k < 2 else 3)
        L(erhu, bar, CALL, sE5, vel=90, beats=8, sl=0.4, st=0 if k < 2 else 3)
        L(gtr, bar, RESP, sE5, vel=108, beats=8, sl=0.3, st=0 if k < 2 else -3)
        L(vn1, bar, RESP, sE5, vel=94, o=1, beats=8, st=0 if k < 2 else -3)
        L(dizi, bar, RESP, sE5, vel=84, beats=8, sl=0.3, st=0 if k < 2 else -3)
    for bar, k in ((b + 2, 0), (b + 6, 2), (b + 10, 3)):
        L(suona, bar, FRAG + " " + seq(FRAG, 1), sE5, vel=108, beats=4, st=k, sl=0.3)
        L(trump, bar, FRAG + " " + seq(FRAG, 1), sE5, vel=112, beats=4, st=k)
        L(gtr, bar, inv(FRAG) + " " + seq(inv(FRAG), -1), sE5, vel=108, beats=4, st=-k, sl=0.3)
        L(vn1, bar, inv(FRAG) + " " + seq(inv(FRAG), -1), sE5, vel=94, o=1, beats=4, st=-k)
    for bar in (b + 3, b + 7):
        L(suona, bar, "5/2 ~4/.5 ~5/1", sE5, vel=110, beats=3.5, sl=0.3)
        L(trump, bar, "5/2 ~5/1.5", sE5, vel=112, beats=3.5)
        L(gtr, bar, "5/2 ~7/1.5", sE5, vel=108, beats=3.5, sl=0.3)
    for bar in (b + 3, b + 7):
        L(dizi, bar, "5t/3.5", sE5, vel=88, beats=3.5, sl=0.3)
    L(dizi, b + 11, "5t/4", sE5, vel=88, beats=4, sl=0.3)
    L(suona, b + 11, "5/4", sE5, vel=112, beats=4, sl=0.3)
    L(trump, b + 11, "5/4", sE5, vel=114, beats=4)
    L(gtr, b + 11, "5/4", sE5, vel=110, beats=4)
    for k_ in range(2):
        th_ = TH_A7 if k_ == 0 else TH_B7
        L(hornS, b + 4 * k_, th_, sE4, vel=104, beats=15.5)
        L(tromb, b + 4 * k_, th_, sE3, vel=108, beats=15.5, sl=0.2)
        L(ch_l, b + 4 * k_, th_, sE3, vel=102, beats=15.5)
        L(tuba, b + 4 * k_, th_, sE2, vel=104, beats=15.5)
    L(hornS, b + 8, "3/4 6/4 3/4 5/4", sE4, vel=108, beats=16)
    L(tromb, b + 8, "1/4 2/4 1/4 5,/4", sE3, vel=110, beats=16, sl=0.2)
    arc(tromb, b, 108, 112, 112, 108, 112, 116, 116, 112)
    each(taiko, b, b + 12, [('XxxxXxxxXxxxXxxx', 'X.x.X..'), ('X..x..x.X..x..x.', 'X.x.X..')], 38, vel=106, dur=1.2)
    each(kit, b, b + 12, [('X.xxX.xxX.xxX.xx', 'XxXxXxx')], 36, vel=106)
    each(kit, b, b + 12, [SNARE], 38, vel=110)
    each(kit, b, b + 12, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], 42, vel=66)
    each(tanggu, b, b + 12, [('xxxxxxxxxxxxxxxx', 'xoxoxox')], 62, vel=66)
    each(gmute, b, b + 12, [('XxxxXxxxXxxxXxxx', 'XxxXxXx')], lambda ch: root(ch, 40), vel=98, dur=0.7)
    each(gd1, b, b + 12, [('X.......X.......', 'X..X...')], power, vel=96, dur=3.0)
    each(gd2, b, b + 12, [('X.......X.......', 'X..X...')], power, vel=96, dur=3.0)
    each(bpick, b, b + 12, [('X.xxX.xxX.xxX.xx', 'XxXxXxx')], lambda ch: root(ch, 31), vel=102, dur=0.8)
    each(bpick, b, b + 12, [('.....x.......x..', '.......')], nbr, vel=88, dur=0.8)
    each(ost_vc, b, b + 12, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], lambda ch: root(ch, 43), vel=70, dur=0.6)
    each(ost_va, b, b + 12, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], lambda ch: root(ch, 55), vel=66, dur=0.6)
    each(ost_vn, b, b + 12, [('xxxxxxxxxxxxxxxx', 'xxxxxxx')], lambda ch: ch.tones_in(62, 74)[:1], vel=64, dur=0.6)
    each(shout, b, b + 12, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 38), root(ch, 38) + 7], vel=100, dur=2.0)
    each(ch_l, b + 8, b + 12, [('X.....X.....X.X.', 'X.x.X..')], lambda ch: [root(ch, 50)], vel=100, dur=2.0)
    for bar in (b, b + 4, b + 8):
        rhy(kit, bar, 'X...............', 49, vel=112, dur=3.0)
        stab_at(T(bar), 1.5, 122, nv=5, hi=76)
    tomfill(kit, b + 3, 1.5, 2.0, v0=80, v1=126)
    tomfill(kit, b + 7, 1.5, 2.0, v0=80, v1=126)
    tomfill(kit, b + 10, 2.0, 2.0, v0=80, v1=127)
    pads(pad_i, b, b + 12, 46, 78, 4, 74)
    pads(pad_h, b, b + 12, 44, 70, 3, 74)
    pads(choir_i, b, b + 12, 50, 76, 4, 76)
    pads(pad_c, b, b + 12, 50, 78, 3, 62)
    pads(choir_c, b, b + 12, 50, 74, 3, 56)
    arps(harp, b, b + 12, 55, 96, rate=0.25, vel=54)
    each(pipa, b, b + 12, [('xxoxxoxxoxxoxxox', 'xoxxoxx')], lambda ch: root(ch, 50), vel=66, dur=0.5)
    each(pizz_v, b, b + 12, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], lambda ch: root(ch, 36), vel=78, dur=0.9)
    each(taiko_c, b, b + 12, [('XxxxXxxxXxxxXxxx', 'X.x.X..'), ('X..x..x.X..x..x.', 'X.x.X..')], 38, vel=68, dur=1.2)
    wblock.hits(T(b), 'x.x.x.x.x.x.x.x.' * 12, 72, vel=48)
    gliss(gz, b + 3, 1.0, 55, 96, True, 50, 108, 0.0625)
    gliss(gz, b + 7, 1.0, 55, 96, True, 50, 108, 0.0625)
    gliss(gz, b + 11, 0.0, 55, 96, False, 108, 60, 0.0625)
    bells.add(T(b), 4, 91, 68); bells.add(T(b + 4), 4, 94, 68); bells.add(T(b + 8), 4, 91, 70)
    timp.roll(T(b + 11, 1.0), T(b + 12), 46, 80, 127, 0.125)

    # ================================================================== 14. OUT  (the fight ends, rit. 160 -> 144; then the boss motto BRUTE in augmentation over the tritone, Ab7 -> D5 is the loop point)
    b = S['out']
    low_end(b, b + 6, dmax=8.0, vel=(88, 86, 80))
    pedal(organ, b + 2, b + 6, 36, vel=66, dmax=8.0)
    L(trump, b, FRAG + " r/2 " + seq(FRAG, 1) + " r/2", sD5, vel=100, beats=8, sl=0.3)
    L(erhu, b, FRAG + " r/2 " + seq(FRAG, 1) + " r/2", sD5, vel=84, beats=8, sl=0.4)
    L(gtr, b + 1, "r/2 " + inv(FRAG), sD5, vel=96, beats=4, sl=0.3)
    L(dizi, b + 1, "r/2 " + inv(FRAG), sD5, vel=76, beats=4, sl=0.3)
    each(taiko, b, b + 2, [('X...x...X...x...', 'X.x.X..')], 38, vel=96, dur=2.0)
    each(taiko_c, b, b + 2, [('X...x...X...x...', 'X.x.X..')], 38, vel=60, dur=2.0)
    each(kit, b, b + 2, [('X..x..x.X...x...', 'X...X..')], 36, vel=98)
    each(kit, b, b + 2, [SNARE], 38, vel=100)
    each(gmute, b, b + 2, [('x.x.x.x.x.x.x.x.', 'x.x.x.x')], kroot, vel=90, dur=0.7)
    each(gd1, b, b + 2, [('X...............', 'X......')], power, vel=90, dur=4.0)
    each(gd2, b, b + 2, [('X...............', 'X......')], power, vel=90, dur=4.0)
    rhy(kit, b, 'X...............', 49, vel=104, dur=3.0)
    pads(pad_i, b, b + 2, 48, 72, 3, 56)
    pads(pad_h, b, b + 2, 46, 68, 3, 56)
    pads(pad_c, b, b + 2, 50, 74, 3, 46)
    pads(choir_c, b, b + 2, 50, 70, 3, 40)
    arps(harp, b, b + 2, 55, 91, rate=0.5, vel=38)
    # b2-5: BRUTE x2 in the low brass, men's choir, celli and erhu over D5 / Ab5 / Ab7; cbd, timpani and one crash on the long notes
    for L_, sc_, v_, kw_ in ((tromb, sD3, 112, dict(sl=0.2)), (ch_l, sD3, 104, {}), (tuba, sD2, 108, {}), (hornS, sD4, 96, {}), (vc_m, sD3, 100, dict(sl=0.2))):
        L(L_, b + 2, BRUTE_AUG, sc_, vel=v_, beats=16, **kw_)
    L(erhu, b + 2, slides(BRUTE_AUG, 4), sD4, vel=86, beats=16, sl=0.6)
    arc(tromb, b + 2, 108, 112, 112, 100)
    for beat in (0, 2, 3, 4, 8, 11, 12, 14):
        tt = T(b + 2) + beat
        pit = 38 if beat < 8 else 44
        cbd.add(tt, 1.0, pit, 120)
        timp.add(tt, 1.0, pit, 112)
        taiko_c.add(tt, 1.0, pit, 80)
    kit.add(T(b + 2), 4.0, 49, 110)
    kit.add(T(b + 4), 4.0, 57, 106)
    pads(pad_h, b + 2, b + 6, 44, 66, 3, 62)
    pads(choir_i, b + 2, b + 6, 50, 72, 3, 60)
    pads(pad_c, b + 2, b + 6, 50, 74, 3, 44)
    pads(choir_c, b + 2, b + 6, 50, 70, 3, 40)
    arc(choir_i, b + 2, 80, 100, 110, 90)
    timp.roll(T(b + 5, 1.0), T(b + 6), 44, 40, 122, 0.125)
    taiko_c.roll(T(b + 5, 1.0), T(b + 6), 44, 30, 100, 0.125)
    rv.add(T(b + 5), 4, 60, 66)

    # ================================================================== general pauses (hit and silence)
    def gp(t0, t1):
        for q in s.parts.values():
            keep = []
            for nn in q.notes:
                if t0 - 1e-6 <= nn[0] < t1 - 1e-6:
                    continue
                if nn[0] < t0 < nn[0] + nn[1]:
                    nn[1] = t0 - nn[0]
                keep.append(nn)
            q.notes = keep
    gp(T(S['intro'] + 2, 0.5), T(S['intro'] + 3))                     # after the motto: silence, then the call alone
    gp(T(S['breakdown'] + 3, 2.5), T(S['theme']))                     # after the taunt
    gp(T(S['rise'] + 3, 3.0), T(S['finale_d']))                       # before the finale

    # ================================================================== dynamic arcs
    def Mac(pts):
        return [(S[k] + off, v) for k, off, v in pts]
    s.set_macro('int', Mac([('intro', 0, .96), ('intro', 1.9, .94), ('intro', 2.5, .70), ('intro', 3, .74), ('intro', 5.9, .92), ('clash_a', 0, .86), ('clash_a', 7.9, .92),
                            ('odd_a', 0, .88), ('odd_a', 7.9, .93), ('clash_b', 0, .90), ('clash_b', 7.9, .95), ('duel', 0, .92), ('duel', 7.9, .97), ('breakdown', 0, .62),
                            ('breakdown', 3, .68), ('theme', 0, .88), ('theme', 7.9, .93), ('chant', 0, .91), ('chant', 7.9, .97), ('odd_b', 0, .93), ('odd_b', 6, .97),
                            ('odd_b', 7.9, .90), ('stalk', 0, .60), ('stalk', 6, .72), ('rise', 0, .80), ('rise', 3.9, 1.0), ('finale_d', 0, 1.0), ('finale_e', 0, 1.0),
                            ('finale_e', 11.5, 1.0), ('out', 0, .94), ('out', 1.9, .90), ('out', 2, .96), ('out', 5.9, .86)]))
    s.set_macro('calm', Mac([('intro', 0, .90), ('intro', 1.9, .88), ('intro', 2.5, .50), ('intro', 3.5, .56), ('intro', 5.9, .90), ('clash_a', 0, .84), ('clash_a', 7.9, .90),
                             ('odd_a', 0, .86), ('odd_a', 7.9, .91), ('clash_b', 0, .88), ('clash_b', 7.9, .93), ('duel', 0, .90), ('duel', 7.9, .95), ('breakdown', 0, .60),
                             ('breakdown', 3, .66), ('theme', 0, .86), ('theme', 7.9, .91), ('chant', 0, .89), ('chant', 7.9, .95), ('odd_b', 0, .91), ('odd_b', 6, .95),
                             ('odd_b', 7.9, .88), ('stalk', 0, .42), ('stalk', 6, .50), ('rise', 0, .70), ('rise', 3.9, .98), ('finale_d', 0, 1.0), ('finale_e', 0, 1.0),
                             ('finale_e', 11.5, 1.0), ('out', 0, .92), ('out', 1.9, .88), ('out', 2, .92), ('out', 5.9, .80)]))

    s.notes['form'] = ("intro 0-5 (BRUTE motto in low brass + choir, hit and silence, CALL alone, swell) | clash_a 6-13 (call/response, stretto 12-13) | odd_a 14-21 (7/8 2+2+3, one-bar exchange climbing) | "
                       "clash_b 22-29 (roles swapped) | duel 30-37 (exchange every half bar, 4/4+7/8) | breakdown 38-41 (taiko + erhu taunt, WEI/SHU/WU cells, general pause) | theme 42-49 (half time, boss theme TH) | "
                       "chant 50-57 (3+3+2 shouts, D7 turns the key to G) | odd_b 58-65 (7/8 3+2+2 in G phrygian dominant) | stalk 66-73 (132 bpm, quartal circle of fifths, very quiet) | "
                       "rise 74-77 (accelerando 144-156, general pause) | finale_d 78-85 (both fighters at once + TH) | finale_e 86-97 (Eb phrygian dominant, 160 bpm) | "
                       "out 98-103 (fight ends, rit., BRUTE in augmentation, Ab7 -> D5 into bar 0)")
    s.notes['development'] = ("CALL (fighter A: suona, trumpet, erhu) and RESP = its diatonic inversion (fighter B: lead guitar, violins, dizi): call/response 2 bars, 1 bar in 7/8, half bar, stretto, "
                              "simultaneous contrary motion in the finales | sequence: calls a step or a fourth higher | fragmentation: head FRAG | augmentation: CALL x2 (erhu taunt), x1.5 (stalk), BRUTE x2 (out) | "
                              "compression of the call into 7/8 (CALL7) | TH boss theme: 3+3+2 motto, low brass + choir (theme), under the duel (finales) | BRUTE boss motto (minor seconds + tritone) in the intro and the out | "
                              "kingdom cells WEI/SHU/WU in the breakdown | key movement: D -> G phrygian dominant (chant/odd_b), circle of fifths in quartal chords (stalk), tritone substitute Eb7 for A7, D -> Eb lift (finale_e), Ab7 -> D5 at the loop | "
                              "rhythm: 4/4 gallop, 7/8 in 2+2+3 and 3+2+2, half time, 3+3+2 chant, breakdown, accelerating pulse, fills into every section")
    return s

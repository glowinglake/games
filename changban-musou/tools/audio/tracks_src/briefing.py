"""BRIEFING: briefing and loading screen. E phrygian, 76 bpm (a push to 84 in the decision), 4/4, 32 bars (~1:44), single layer, loop.
War council tension. An original restless motif R (the phrygian second E-F, a rising leap, a falling answer) lives in the pipa, is answered by erhu and dizi in the
debate (R inverted, R in sixths), breaks down to a tremolo, and returns in unison (trombone, cello, pipa) over a bass that climbs E F G A B C D while the drums gather.
Low drone (cb, male choir, breath), distant timpani heartbeat, temple-block clock.  The last bar (F/E) is the phrygian bII that falls back onto the drone.
Form (0-based bars): drone 0-3 | council 4-11 | debate 12-19 (18-19 breakdown) | decision 20-27 | settle 28-31
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *

R = dict(r1="1/.5 2/.5 1/1 3/.5 2/.5 1/1 5/1.5 4/.5 3/1 2/1",                  # E phrygian degrees (E F G A B C D): oscillation E-F, a leap up to B, a fall to F
         r2="1/.5 2/.5 1/1 4/.5 3/.5 2/1 1/2 r/.5 5,/.5 1/1",                    # the answer: ends with a pick-up from B below
         r3="1/.5 2/.5 1/1 3/.5 2/.5 1/1 6/1.5 5/.5 4/1 3/1",                    # variation: climbs to C
         cry="6/2 5/1 4/1 3/2 2/2")                                              # long-note lament line (counter)
PC = re.compile(r"[A-G][#b]*-?\d+")
NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
TRI = {'m7': 'm', 'maj7': '', '7': '', '7sus4': 'sus4', 'dim7': 'dim'}
PH = {4, 5, 7, 9, 11, 0, 2}                                                     # pitch classes of E phrygian


def tri(ch):
    """triad of a chord WITHOUT the slash bass (the basses play that), so that pads never rub against the E pedal of the melody."""
    return Chord(NAMES[ch.root] + TRI.get(ch.q, ch.q))


def xform(text, fn=None, dur=1.0):
    toks = text.split()
    idx = [i for i, t in enumerate(toks) if t[0] != 'r' and PC.search(t)]
    ps = [n(PC.search(toks[i]).group(0)) for i in idx]
    qs = fn(ps) if fn else ps
    out = list(toks)
    for i, q in zip(idx, qs):
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)(.*)", toks[i])
        out[i] = m.group(1) + name_of(q) + m.group(3)
    if dur != 1.0:
        out = [re.sub(r"/([0-9.]+)", lambda mm: "/%g" % (float(mm.group(1)) * dur), t) for t in out]
    return ' '.join(out)


def fit(txt, lo, hi, centre=None, dur=1.0, tonic='E', mode='phrygian'):
    cen = (lo + hi) / 2 if centre is None else centre
    best = None
    for o in range(0, 7):
        t = Scale(tonic, mode, o).mn(txt)
        ps = [n(PC.search(x).group(0)) for x in t.split() if x[0] != 'r' and PC.search(x)]
        key = (sum(1 for p in ps if p < lo or p > hi), abs(sum(ps) / len(ps) - cen))
        if best is None or key < best[0]:
            best = (key, t)
    return xform(best[1], None, dur) if dur != 1.0 else best[1]


def invert(text, lo, hi, centre):
    def fn(ps):
        p0, out = ps[0], []
        for p in ps:
            q = 2 * p0 - p
            out.append(min((x for x in range(q - 2, q + 3) if x % 12 in PH), key=lambda x: abs(x - q)))
        best = min(range(-48, 49, 12), key=lambda k: (sum(1 for x in out if x + k < lo or x + k > hi), abs(sum(out) / len(out) + k - centre)))
        return [x + best for x in out]
    return xform(text, fn)


def slid(text, lo=3, hi=9):
    out, prev = [], None
    for tok in text.split():
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)(.*)", tok)
        if not m:
            out.append(tok)
            prev = None if tok[0] == 'r' else prev
            continue
        p = n(m.group(2))
        if prev is not None and not m.group(1) and lo <= abs(p - prev) <= hi:
            tok = '~' + tok
        out.append(tok)
        prev = p
    return ' '.join(out)


def trills(text, min_d=1.0):
    out = []
    for i, tok in enumerate(text.split()):
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)/([0-9.]+)", tok)
        if m and float(m.group(3)) >= min_d and n(m.group(2)) % 12 in (4, 7, 9, 0, 2) and n(m.group(2)) + 2 <= 96 and i > 0:
            tok = f"{m.group(1)}{m.group(2)}t/{m.group(3)}"
        out.append(tok)
    return ' '.join(out)


def P(s, name, inst, layer='both', **kw):
    return s.parts[name] if name in s.parts else s.part(name, inst, layer, **kw)


GAINS = {'choir_low': -4, 'timp': 0.5, 'lead_pipa': 4.5, 'lead_erhu': -0.5, 'lead_dizi': -2.0, 'lead_cello': -1.0, 'lead_trombone': -2.0, 'lead_suona': -2.0, 'taiko': 1.5, 'tanggu': 1.5, 'kit_orch': -0.5, 'pad_vc': 1.0, 'counter_dizi': 0.5, 'cb_leg': 8.0, 'tuba': 0.5, 'horn_pad': -2.0, 'riser': -0.5, 'cb_drone': -2, 'cb_pz': 3}
CRASH = 57


def build():
    s = Score('briefing', 'E phrygian', 76, title='Briefing: the war council', mode='phrygian')
    s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 1, True, 'chamber', -10.0, 6.0
    for nm, bars in (('drone', 4), ('council', 8), ('debate', 8), ('decision', 8), ('settle', 4)):
        s.section(nm, bars)
    at, h, T = s.at, s.harmony, s.tempo
    T.ramp(at(20), at(28), 76, 84, step=1.0)                            # the decision pushes
    T.ramp(at(28), at(32), 84, 70, step=1.0)                            # and drains away

    h.add(0, ['E5', 'E5', 'F/E', 'E5'])
    h.add(4, ['Em', 'F/E', 'Em', 'Dm/E', 'Am/E', 'F/E', 'Em', 'Bdim/E'])                                           # council: pedal E, colours above
    h.add(12, ['Em', 'G', 'Am7', 'Fmaj7', 'Dm7', 'C', 'Bdim', [(0, 'Bdim'), (2, 'F/E')]])                            # debate: the bass leaves the pedal
    h.add(20, ['Em', 'Em/F', 'Em/G', 'Em/A', 'Em/B', 'Em/C', 'Em7/D', [(0, 'Em/B'), (2, 'B5')]])                                # decision: bass climbs E F G A B C D
    h.add(28, ['Em', 'Am/E', 'Em', 'F/E'])                                                                         # settle: bII falls back on the drone

    def seg(b0, b1):
        return h.span(at(b0), at(b1))

    def pads(name, inst, b0, b1, lo, hi, nv=3, vel=50, gain=0.0):
        p = P(s, name, inst, gain=gain)
        prev = None
        for t0, t1, ch in seg(b0, b1):
            prev = p.pad(t0, t1 - t0, tri(ch), lo, hi, nv, vel=vel, prev=prev)
        return p

    def bass(name, inst, b0, b1, lo, hi, vel=70, style='root5', gain=0.0):
        p = P(s, name, inst, gain=gain)
        segs = seg(b0, b1)
        last = None
        for i, (t0, t1, ch) in enumerate(segs):
            L = t1 - t0
            rs = ch.root_in(lo, hi)
            if not rs:
                continue
            r = min(rs, key=lambda x: abs(x - last)) if last else rs[0]
            fifth = r + 7 if r + 7 <= hi else r - 5
            appr = None
            if i + 1 < len(segs):
                nr = segs[i + 1][2].root_in(lo, hi)
                nxt = min(nr, key=lambda x: abs(x - r)) if nr else None
                if nxt is not None and nxt != r:
                    c = [x for x in (nxt - 2, nxt - 1, nxt + 1, nxt + 2) if x % 12 in PH and lo <= x <= hi]
                    appr = min(c, key=lambda x: abs(x - r)) if c else None
            if style == 'long' or L < 2:
                p.add(t0, L - (0.5 if appr and L >= 1 else 0.0), r, vel)
                if appr and L >= 1:
                    p.add(t1 - 0.5, 0.5, appr, vel - 8)
            else:
                p.add(t0, max(0.75, L - 1.0), r, vel)
                p.add(t1 - 1.0, 0.5, fifth, vel - 6)
                p.add(t1 - 0.5, 0.5, appr if appr else fifth, vel - 10)
            last = appr if (appr and L >= 2) else r
        return p

    def hitsp(name, b0, b1, grid, pitch, vel, inst, gain=0.0):
        p = P(s, name, inst, gain=gain)
        for b in range(b0, b1):
            p.hits(at(b), grid, pitch, 0.25, vel)
        return p

    def syn(p, b0, b1, lo, hi, vel, offs=(0, 0.75, 1.5, 2.5, 3.0)):
        """a syncopated plucked figure from the chord that sounds at each attack."""
        for b in range(b0, b1):
            for k, off in enumerate(offs):
                ch = h.at(at(b, off) + 0.01)
                tones = ch.tones_in(lo, hi)
                if len(tones) < 2:
                    continue
                p.add(at(b, off), 0.4, tones[(k * 2 + b) % len(tones)], vel + (8 if k == 0 else 0))

    # shared parts
    bell = P(s, 'bell', 'bells', gain=-2)
    air = P(s, 'air', 'fx_breath')
    cbd = P(s, 'cb_drone', 'cb')
    chl = P(s, 'choir_low', 'choir_low')
    tm = P(s, 'timp', 'timp')
    wb = P(s, 'temple', 'woodblock')
    xi = P(s, 'lead_xiao', 'xiao')
    pp = P(s, 'lead_pipa', 'pipa')
    er = P(s, 'lead_erhu', 'erhu')
    dz = P(s, 'lead_dizi', 'dizi')
    ce = P(s, 'lead_cello', 'cello_solo')
    tb = P(s, 'lead_trombone', 'trombone')
    su = P(s, 'lead_suona', 'suona')
    tk = P(s, 'taiko', 'taiko')
    tg = P(s, 'tanggu', 'tanggu')
    kit = P(s, 'kit_orch', 'kit_orch')

    # ---------------------------------------------------------------- DRONE, bars 0-3
    cbd.add(at(0), 16, 28, 62)
    cbd.add(at(28), 16, 28, 54)
    air.add(at(0), 16, 52, 38)
    air.add(at(28), 16, 52, 36)
    pads('choir_low', 'choir_low', 0, 4, 36, 50, 2, 40)
    xi.line(at(0), fit("1/3 2/.5 1/.5 3/2 2/.5 1/1.5 5,/2 1/2 3/2 1/2", 55, 91, 64), vel=54)
    bell.add(at(0), 8, 64, 60)
    bell.add(at(0), 8, 76, 48)
    bell.add(at(2), 2, 65, 40)
    for b in range(1, 4):
        tm.hits(at(b), 'X...............' if b != 3 else 'X.......x.......', 40, 0.25, 44)
    for b in range(2, 4):
        for k in range(4):
            wb.add(at(b, k), 0.2, 62 if k % 2 == 0 else 60, 34)

    # ---------------------------------------------------------------- COUNCIL, bars 4-11: the restless motif in the pipa over the pedal; the drums begin to gather
    pp.line(at(4), fit(R['r1'], 45, 91, 66), vel=64)
    pp.line(at(6), fit(R['r2'], 45, 91, 66), vel=66)
    pp.line(at(8), fit(R['r1'], 45, 91, 72), vel=72)
    pp.line(at(10), fit(R['r3'], 45, 91, 72), vel=74)
    for b in (7, 11):
        pp.line(at(b, 3), "E5%/1", vel=56)
    er.line(at(8), slid(fit(R['cry'], 62, 96, 70)), vel=58)
    er.dyn([(at(8), 70), (at(10), 100), (at(12), 74)])
    cbd.add(at(4), 32, 28, 64)
    pads('choir_low', 'choir_low', 4, 12, 36, 50, 2, 44)
    pads('pad_vc', 'vc', 8, 12, 40, 52, 3, 40)
    vco = P(s, 'vc_ost', 'vc_fast', gain=-2)
    for b in range(4, 12):
        vco.hits(at(b), 'X.x.x.x.X.x.x.x.' if b >= 8 else 'X...x...X...x...', 40, 0.25, 52 if b >= 8 else 44)
        tg.hits(at(b), 'o.o.o.o.o.o.o.o.' if b < 8 else 'x.o.x.o.x.o.x.o.', 62, 0.25, 34 if b < 8 else 42)
        tk.hits(at(b), 'X...............' if b < 8 else 'X.......x.......', 40, 0.25, 54)
        wb.add(at(b), 0.2, 62, 34)
        wb.add(at(b, 2), 0.2, 60, 30)
    bass('cb_pz', 'cb_pizz', 8, 12, 28, 46, 60, style='long')
    tm.roll(at(11, 2), at(12), 40, 36, 74, 0.125)

    # ---------------------------------------------------------------- DEBATE, bars 12-19: erhu and dizi answer each other; the bass leaves the pedal; a breakdown at 18-19
    er.line(at(12), slid(fit(R['r1'], 62, 96, 68)), vel=72)
    dz.line(at(14), trills(invert(fit(R['r1'], 62, 96, 84), 62, 96, 84)), vel=68)               # R inverted, high
    ce.line(at(14), fit(R['cry'], 36, 81, 52), vel=64)
    er.line(at(16), slid(fit(R['r3'], 62, 96, 70)), vel=78)
    dz2 = P(s, 'counter_dizi', 'dizi')
    dz2.harmonize(er, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-14, t0=at(16), t1=at(18))
    er.dyn([(at(12), 84), (at(13, 2), 104), (at(14), 80), (at(16), 90), (at(17, 2), 112), (at(18), 70)])
    dz.dyn([(at(14), 84), (at(15, 2), 104), (at(16), 80)])
    pp.line(at(18), "E5%/4", vel=70)
    pp.line(at(19), "F5%/2 E5%/2", vel=76)
    syn(pp, 12, 18, 52, 79, 58)
    bass('cb_leg', 'cb', 12, 20, 28, 50, 66)
    pads('choir_low', 'choir_low', 12, 18, 36, 50, 2, 46)
    pads('pad_vc', 'vc', 12, 18, 40, 52, 3, 46)
    hitsp('taiko', 12, 18, 'X.....x.X...x.o.', 40, 58, 'taiko')
    hitsp('tanggu', 12, 18, 'x.o.x.o.x.o.x.o.', 62, 44, 'tanggu')
    hitsp('vc_ost', 12, 18, 'X.x.x.x.X.x.x.x.', 40, 52, 'vc_fast')
    for b in range(12, 18):
        wb.add(at(b), 0.2, 62, 34)
        wb.add(at(b, 2), 0.2, 60, 30)
    tk.hits(at(18), 'X...............', 40, 0.25, 50)                                          # the breakdown: only the pipa tremolo and single drum hits
    tk.hits(at(19), 'X.......X.......', 40, 0.25, 56)
    tg.run(at(19, 2.5), [72, 70, 67, 65, 64, 62], 0.25, 40, 90, 0.3)
    bell.add(at(18), 6, 71, 46)
    tm.roll(at(19, 2), at(20), 40, 40, 90, 0.125)
    air.add(at(18), 8, 52, 40)

    # ---------------------------------------------------------------- DECISION, bars 20-27: unison motif, the bass climbs E F G A B C D, drums gather, brass and choir swell
    for b, ph, c in ((20, 'r1', 50), (22, 'r2', 50), (24, 'r3', 52), (26, 'r1', 56)):
        tb.line(at(b), fit(R[ph], 40, 75, c), vel=88 + (b - 20) * 2)
        ce.line(at(b), fit(R[ph], 36, 81, c + 2), vel=80 + (b - 20))
        pp.line(at(b), fit(R[ph], 45, 91, c + 16), vel=80 + (b - 20))
    su.line(at(26), slid(fit("5/1 6/1 5/1 3/.5 2/.5 1/1 r/1", 55, 91, 74)), vel=84)               # call over the last two bars
    tb.dyn([(at(20), 90), (at(24), 108), (at(27), 118)])
    bass('cb_leg', 'cb', 20, 28, 28, 52, 76)
    bass('tuba', 'tuba', 24, 28, 28, 46, 80, style='long')
    pads('choir_low', 'choir_low', 20, 28, 36, 50, 3, 54)
    pads('pad_vc', 'vc', 20, 28, 40, 52, 3, 54)
    vt = P(s, 'vc_trem', 'vc_trem')
    for t0, t1, ch in seg(22, 28):
        vt.pad(t0, t1 - t0, tri(ch), 40, 55, 3, vel=50)
    vt.dyn([(at(22), 50), (at(27), 112)])
    pads('horn_pad', 'horn', 24, 28, 36, 50, 3, 66)
    hitsp('taiko', 20, 24, 'X.....x.X...x.o.', 40, 74, 'taiko')
    hitsp('taiko', 24, 28, 'X..x..x.X..x..x.', 40, 80, 'taiko')
    hitsp('tanggu', 20, 28, 'xoxoxoxoxoxoxoxo', 62, 48, 'tanggu')
    hitsp('vc_ost', 20, 28, 'X.x.x.x.X.x.x.x.', 40, 60, 'vc_fast')
    for b in range(20, 28):
        tm.hits(at(b), 'X.......X.......', 40, 0.25, 62)
    for b, d, v in ((20, 3, 70), (24, 4, 84), (26, 6, 92)):
        kit.add(at(b), d, CRASH, v)
    tm.roll(at(26, 2), at(28), 40, 50, 112, 0.125)
    rv = P(s, 'riser', 'revcym')
    rv.add(at(25), 12.0, 60, 70)
    tg.run(at(27, 2.5), [72, 70, 67, 65, 64, 62, 60, 57], 0.1875, 50, 100, 0.25)

    # ---------------------------------------------------------------- SETTLE, bars 28-31: the heat drains; the bII chord falls back onto the drone
    xi.line(at(28), fit("1/3 2/.5 1/.5 3/2 2/.5 1/1.5 5,/2 1/2 3/2 1/2", 55, 91, 64), vel=48)
    pp.line(at(28), fit("1/1 2/.5 1/.5 3/2 r/4", 45, 91, 66), vel=50)
    pp.line(at(30, 2), "E5%/2", vel=44)
    pads('choir_low', 'choir_low', 28, 32, 36, 50, 2, 40)
    pads('pad_vc', 'vc', 28, 32, 40, 52, 3, 34)
    bell.add(at(28), 8, 64, 54)
    bell.add(at(30), 6, 71, 42)
    for b in range(28, 32):
        tm.hits(at(b), 'X.......x.......' if b < 31 else 'X...............', 40, 0.25, 54 - (b - 28) * 3)
    for b in range(30, 32):
        for k in range(4):
            wb.add(at(b, k), 0.2, 62 if k % 2 == 0 else 60, 30)

    for nm, g in GAINS.items():
        s.parts[nm].gain += g
    for nm in ('lead_erhu', 'lead_xiao', 'lead_cello'):
        s.parts[nm].auto_vib(1.0, 66)
    s.set_macro('all', [(0, .64), (3.5, .68), (4, .72), (8, .78), (12, .8), (17.5, .84), (18, .66), (19.5, .7), (20, .8), (24, .9), (27.5, 1.0), (28, .72), (32, .64)])
    s.notes['form'] = ("drone 0-3 (cb, male choir, breath, xiao E-F, bell, timpani heartbeat) | council 4-11 (pipa motif R1 R2 R1 R3 over the E pedal, tanggu and taiko gather, erhu lament from 8) | "
                       "debate 12-19 (erhu R1 and R3, dizi answers with R inverted and in sixths, cello lament, bass leaves the pedal; breakdown 18-19: pipa tremolo + single drum hits) | "
                       "decision 20-27 (R in unison: trombone + cello + pipa, bass climbs E F G A B C D, drums 332, brass + choir swell, suona call 26-27) | settle 28-31 (xiao, pipa, bell; F/E falls back on the drone).")
    s.notes['development'] = ("motif R: statement, answer, variation (climb to C), inversion (dizi 14-15), harmonised in sixths (16-17), unison (20-27); lament counter-line (erhu 8-11, cello 14-15); "
                              "phrygian bII (F/E) as the recurring rub; bass: pedal -> moving -> climbing line; drum build: single hits -> march -> 3+3+2 + tanggu 16ths + timpani roll; "
                              "breakdown at 18-19; macro .5 -> 1.0 -> .5.")
    return s

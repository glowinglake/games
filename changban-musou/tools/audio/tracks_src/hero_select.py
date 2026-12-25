"""HERO SELECT: hero and weapon select. G major / E minor, 92 bpm, 4/4, 48 bars (~2:05), single layer, loop.
Noble anticipation: a horn call, then the three kingdoms in turn (Wei in E aeolian: cello + horns, Shu in G ionian: erhu + violins, Wu in D mixolydian over a D pedal:
guzheng + dizi + pipa), then all three together in gentle counterpoint, then a turnaround on the dominant back into the call.
The three modes share one pitch collection (G major), so the motifs stack without a wrong note (same trick as the title, a fourth higher).
Form (0-based bars): call 0-3 | wei 4-13 | shu 14-23 | wu 24-33 | unite 34-43 | turn 44-47
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

W, S, WU = motifs.WEI, motifs.SHU, motifs.WU
PC = re.compile(r"[A-G][#b]*-?\d+")
NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
TRI = {'m7': 'm', 'm9': 'm', 'maj7': '', 'maj9': '', '7': '', '9': '', 'add9': '', '6': '', '7sus4': 'sus4', 'sus24': 'sus4'}
CALL = "5,/1.5 1/.5 3/1 5/1 1'/3 7/1 6/1.5 5/.5 3/1 2/1 1/3 r/1"           # G ionian degrees: the horn call (4 bars)


def tri(ch):
    return Chord(NAMES[ch.root] + TRI.get(ch.q, ch.q) + ('/' + NAMES[ch.bass] if ch.bass != ch.root else ''))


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


def fit(tonic, mode, txt, lo, hi, centre=None, dur=1.0):
    cen = (lo + hi) / 2 if centre is None else centre
    best = None
    for o in range(0, 7):
        t = Scale(tonic, mode, o).mn(txt)
        ps = [n(PC.search(x).group(0)) for x in t.split() if x[0] != 'r' and PC.search(x)]
        key = (sum(1 for p in ps if p < lo or p > hi), abs(sum(ps) / len(ps) - cen))
        if best is None or key < best[0]:
            best = (key, t)
    return xform(best[1], None, dur) if dur != 1.0 else best[1]


def wei(ph, lo, hi, c=None, dur=1.0):
    return fit('E', 'aeolian', W[ph], lo, hi, c, dur)


def shu(ph, lo, hi, c=None, dur=1.0):
    return fit('G', 'ionian', S[ph], lo, hi, c, dur)


def wu(ph, lo, hi, c=None, dur=1.0):
    return fit('D', 'mixolydian', WU[ph], lo, hi, c, dur)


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


def trills(text, min_d=1.0, pcs=(7, 9, 11, 0, 4, 2)):
    out = []
    for i, tok in enumerate(text.split()):
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)/([0-9.]+)", tok)
        if m and float(m.group(3)) >= min_d and n(m.group(2)) % 12 in pcs and n(m.group(2)) + 2 <= 96 and i > 0:
            tok = f"{m.group(1)}{m.group(2)}t/{m.group(3)}"
        out.append(tok)
    return ' '.join(out)


def P(s, name, inst, layer='both', **kw):
    return s.parts[name] if name in s.parts else s.part(name, inst, layer, **kw)


GAINS = {'lead_horn': 1.5, 'lead_cello': 5.5, 'lead_horn_w': -2.0, 'lead_vn1': -1.5, 'lead_erhu': -2, 'lead_dizi': -2, 'lead_guzheng': 6.0, 'pipa': -3.0, 'harp': 4.0, 'taiko': 6, 'timp': 3.5, 'pad_str': -2.0, 'cb_leg': 6.5, 'lead_horn_b': 0.0, 'choir_low': -2.5, 'counter_dizi': 0.0, 'choir_ooh': -2.5, 'cb_pizz': 6.5, 'pad_va': -1.5, 'horn_pad': -3.0, 'tuba': 1.5, 'tanggu': 1.0, 'kit_orch': -2}
CRASH = 57                                                              # kit_orch cymbal


def build():
    s = Score('hero_select', 'G major / E minor', 92, title='Hero select: three banners, one hall', mode='gong')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 'all', 1, True, 'hall', -9.0, 8.0
    for nm, bars in (('call', 4), ('wei', 10), ('shu', 10), ('wu', 10), ('unite', 10), ('turn', 4)):
        s.section(nm, bars)
    at, h, T = s.at, s.harmony, s.tempo
    for b in (13, 23, 33, 43):                                          # a small breath at the end of each kingdom
        T.ramp(at(b, 2), at(b, 3.75), 92, 84)
        T.set(at(b + 1), 92)
    T.ramp(at(45), at(48), 92, 74)

    h.add(0, ['G', [(0, 'G'), (3, 'D/F#')], [(0, 'Em7'), (2, 'D/A')], [(0, 'G'), (2, 'D7sus4/G')]])                               # call
    h.add(4, [[(0, 'Em'), (2, 'Am')], [(0, 'Cmaj7'), (2, 'Am7')], [(0, 'Em'), (2, 'Am')], [(0, 'D'), (2, 'Em7')],                  # wei, E aeolian
              [(0, 'Bm7'), (2, 'G'), (3, 'D/F#')], [(0, 'Em'), (2, 'C'), (3, 'G/B')], [(0, 'Am7'), (2, 'D/F#'), (3, 'G')], [(0, 'Em'), (3, 'D')],
              [(0, 'Em'), (2, 'Cmaj7')], [(0, 'Am7'), (2, 'D7sus4')]])
    h.add(14, ['G', [(0, 'G'), (2, 'Em7')], [(0, 'G'), (2, 'C')], [(0, 'D7sus4'), (2, 'D7')],                                    # shu, G major
               [(0, 'G'), (2, 'Em7')], [(0, 'Em7'), (2, 'G/B')], [(0, 'G'), (2, 'C')], [(0, 'G/D'), (3, 'D')],
               [(0, 'G'), (2, 'Em7')], [(0, 'D'), (2, 'D7')]])
    h.add(24, [[(0, 'D'), (2, 'C/D')], [(0, 'D'), (2, 'G/D')], [(0, 'D'), (2, 'G/D')], [(0, 'D'), (2, 'A7sus4/D')],                 # wu, D pedal (mixolydian)
               'D', 'Dadd9', [(0, 'D'), (3, 'G/D')], [(0, 'D'), (2, 'D7')],
               [(0, 'Am7'), (2, 'D7sus4')], 'D7'])
    h.add(34, [[(0, 'Em9'), (2, 'Am9')], [(0, 'Cadd9'), (2, 'Gadd9')], [(0, 'Em9'), (2, 'Am9')], [(0, 'D'), (2, 'Bm7')],            # unite: the three at once
               [(0, 'Bm7'), (2, 'Em'), (3, 'D/F#')], [(0, 'Em'), (2, 'Cmaj7')], [(0, 'D/A'), (2, 'G')], [(0, 'Em7'), (3, 'Am7')],
               [(0, 'Am7'), (2, 'D7sus4')], [(0, 'G'), (2, 'Gadd9')]])
    h.add(44, ['Em7', 'Cmaj7', 'Am7', [(0, 'D7sus4'), (2, 'D7')]])                                                                 # turn: dominant back to the call

    def seg(b0, b1):
        return h.span(at(b0), at(b1))

    def pads(name, inst, b0, b1, lo, hi, nv=3, vel=50, gain=0.0):
        p = P(s, name, inst, gain=gain)
        prev = None
        for t0, t1, ch in seg(b0, b1):
            prev = p.pad(t0, t1 - t0, tri(ch), lo, hi, nv, vel=vel, prev=prev)
        return p

    def arps(name, inst, b0, b1, lo, hi, rate, vel, pattern='updown', gain=0.0):
        p = P(s, name, inst, gain=gain)
        for t0, t1, ch in seg(b0, b1):
            p.arp(t0, t1, tri(ch) if rate >= 0.75 else ch, lo, hi, rate, vel, pattern)
        return p

    def bass(name, inst, b0, b1, lo, hi, vel=70, style='root5', gain=0.0):
        p = P(s, name, inst, gain=gain)
        segs = seg(b0, b1)
        dpc = {7, 9, 11, 0, 2, 4, 6}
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
                    c = [x for x in (nxt - 2, nxt - 1, nxt + 1, nxt + 2) if x % 12 in dpc and lo <= x <= hi]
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

    def taiko(name, b0, b1, grid, pitch, vel, inst='taiko', gain=0.0):
        p = P(s, name, inst, gain=gain)
        for b in range(b0, b1):
            p.hits(at(b), grid, pitch, 0.25, vel)
        return p

    def synco(p, b0, b1, lo, hi, vel, offs=(0, 1.5, 3.0)):
        for b in range(b0, b1):
            for k, off in enumerate(offs):
                ch = h.at(at(b, off) + 0.01)
                tones = ch.tones_in(lo, hi)
                if len(tones) < 3:
                    continue
                p.add(at(b, off), 0.5, tones[(k * 2 + b) % len(tones)], vel)
                p.add(at(b, off), 0.5, tones[(k * 2 + b + 2) % len(tones)], vel - 10)

    PENT = Scale('G', 'gong')
    PENT_D = Scale('D', 'gong')                                         # the Wu bars sit on a D chord: its glissandi use D E F# A B

    def gliss(p, bar, beat, lo, hi, up=True, step=0.0625, v0=36, v1=75, skip=1, sc=None):
        ps = (sc or PENT).notes_between(lo, hi)[::skip]
        p.run(at(bar, beat), ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.8)

    # shared parts
    bell = P(s, 'bell', 'bells', gain=-2)
    hc = P(s, 'lead_horn', 'horn_solo')
    ce = P(s, 'lead_cello', 'cello_solo')
    bsn = P(s, 'lead_bassoon', 'bassoon')
    hw = P(s, 'lead_horn_w', 'horn_solo')
    v1 = P(s, 'lead_vn1', 'vn1')
    er = P(s, 'lead_erhu', 'erhu')
    dz = P(s, 'lead_dizi', 'dizi')
    gz = P(s, 'lead_guzheng', 'guzheng')
    gh = P(s, 'guz_hi', 'guzheng', gain=-3)
    pi = P(s, 'pipa', 'pipa')
    hp = P(s, 'harp', 'harp')
    tk = P(s, 'taiko', 'taiko')
    tm = P(s, 'timp', 'timp')
    wb = P(s, 'temple', 'woodblock')

    # ---------------------------------------------------------------- CALL, bars 0-3: horn call over a G pedal
    hc.line(at(0), fit('G', 'ionian', CALL, 34, 82, 62), vel=72)
    hc.dyn([(at(0), 80), (at(1), 104), (at(2), 92), (at(3, 2), 80)])
    dz.line(at(3, 2), fit('G', 'ionian', "5/1 3/1 1/2", 62, 96, 80), vel=48)
    for b, beat, q, v in ((0, 2, 91, 40), (1, 0, 86, 38), (1, 3, 95, 36), (2, 2, 91, 38)):
        gh.add(at(b, beat), 2.5, q, v)
    bell.add(at(0), 8, 62, 70)
    bell.add(at(0), 8, 74, 60)
    pads('pad_str', 'str_ens', 0, 4, 45, 64, 3, 44)
    arps('harp', 'harp', 1, 4, 50, 86, 0.5, 44, 'up')
    bass('cb_leg', 'cb', 0, 4, 28, 50, 62, style='long')
    tm.roll(at(2, 2), at(4), 43, 36, 90, 0.25)
    tk.hits(at(3), 'X...............', 43, 0.25, 70)

    # ---------------------------------------------------------------- WEI, bars 4-13: E aeolian, cello and horns, a soft iron march
    ce.line(at(4), wei('A1', 36, 81, 52), vel=74)
    ce.line(at(6), wei('A2', 36, 81, 52), vel=82)
    ce.dyn([(at(4), 82), (at(6), 106), (at(8), 86)])
    hw.line(at(6), wei('A2', 34, 82, 62), vel=72)
    bsn.line(at(4), wei('A1', 34, 75, 44), vel=58)
    v1.line(at(8), wei('B', 55, 100, 76), vel=66)
    v1.dyn([(at(8), 84), (at(10), 108), (at(12), 80)])
    hb = P(s, 'lead_horn_b', 'horn_solo')
    hb.line(at(8), wei('B', 34, 82, 58), vel=70)
    hb.line(at(12), wei('A1', 34, 82, 60, dur=0.5), vel=60)                                          # the cell in diminution answers, then fades
    pads('pad_str', 'str_ens', 4, 14, 45, 64, 3, 46)
    pads('choir_low', 'choir_low', 8, 12, 43, 62, 3, 46)
    bass('cb_leg', 'cb', 4, 14, 28, 50, 70)
    for b in range(4, 14):
        for k in range(4):
            ch = h.at(at(b, k) + 0.01)
            r = ch.root_in(36, 52)[0]
            P(s, 'vc_march', 'vc_fast', gain=-2).add(at(b, k), 0.8, r + 12, 60 if k in (0, 2) else 48)
        tk.hits(at(b), 'X.....x.X...x.o.', 43, 0.25, 62)
    tm.roll(at(7, 2), at(8), 43, 36, 80, 0.125)
    tm.roll(at(13, 1), at(14), 43, 36, 84, 0.125)
    bell.add(at(4), 8, 64, 62)
    arps('harp', 'harp', 8, 14, 47, 79, 0.5, 40)

    # ---------------------------------------------------------------- SHU, bars 14-23: G major, erhu and violins, harp
    er.line(at(14), slid(shu('A1', 62, 96, 76)), vel=76)
    er.line(at(16), slid(shu('A2', 62, 96, 76)), vel=82)
    er.line(at(18), slid(shu('B', 62, 96, 78)), vel=90)
    er.dyn([(at(14), 86), (at(15, 2), 108), (at(16), 90), (at(17), 100), (at(18), 90), (at(20, 2), 112), (at(22), 80)])
    v1.line(at(18), shu('B', 55, 100, 74), vel=62)
    dz2 = P(s, 'counter_dizi', 'dizi')
    dz2.harmonize(er, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-18, t0=at(18), t1=at(22))
    xi = P(s, 'lead_xiao', 'xiao')
    xi.line(at(22), fit('G', 'ionian', "3/2 2/2 5/4", 55, 91, 70), vel=50)                           # xiao answers the cadence
    dz.line(at(22, 2), fit('G', 'ionian', "5/1 3/1 2/2", 62, 96, 82), vel=54)
    pads('pad_str', 'str_ens', 14, 24, 45, 64, 3, 50)
    pads('choir_ooh', 'choir_ooh', 18, 22, 55, 74, 3, 48)
    arps('harp', 'harp', 14, 24, 47, 88, 0.5, 44)
    bass('cb_leg', 'cb', 14, 24, 28, 50, 66, style='long')
    for b in range(14, 24):
        tk.hits(at(b), 'X.......x.......' if b % 2 == 0 else 'X...............', 43, 0.25, 56)
    gliss(gz, 17, 0, 55, 91, True, 0.0625, 36, 72)
    gliss(gz, 21, 1.0, 62, 95, False, 0.0625, 70, 36, 2)
    bell.add(at(14), 8, 67, 56)
    bell.add(at(18), 8, 71, 52)

    # ---------------------------------------------------------------- WU, bars 24-33: D mixolydian over a D pedal, guzheng, dizi, pipa 3+3+2
    gz.line(at(24), wu('A1', 62, 94, 78), vel=74)
    gz.line(at(28), wu('B', 62, 94, 78), vel=80)
    dz.line(at(26), trills(wu('A2', 62, 96, 80)), vel=66)
    dz.line(at(28), trills(wu('B', 62, 96, 84)), vel=72)
    synco(pi, 24, 34, 55, 79, 66)
    pi.line(at(27, 2), "D5%/2", vel=62)
    pi.line(at(31, 2), "A4%/2", vel=66)
    pi.run(at(33, 0.5), [n(x) for x in ('D4', 'E4', 'F#4', 'A4', 'B4', 'D5', 'E5', 'F#5')], 0.125, 50, 90, 0.4)
    arps('yangqin', 'yangqin', 28, 34, 62, 88, 0.25, 40)
    pads('pad_str', 'str_ens', 24, 34, 45, 64, 3, 48)
    pads('choir_ooh', 'choir_ooh', 28, 34, 55, 74, 3, 44)
    v1.line(at(32), fit('D', 'mixolydian', "5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 7/.5 1'/.5", 55, 100, 76), vel=56)   # the ripple, leading to the union
    cpz = P(s, 'cb_pizz', 'cb_pizz')
    for b in range(24, 34):
        cpz.hits(at(b), 'X..x..x.x.......', 38, 0.25, 62)
        tk.hits(at(b), 'X..x..x.X..x..x.', 43, 0.25, 58)
        wb.hits(at(b), 'x..x..x.x..x..x.', 62, 0.25, 40)
    bass('cb_leg', 'cb', 24, 34, 28, 50, 58, style='long')
    gliss(gz, 27, 2.5, 55, 95, True, 0.0625, 40, 80, 2, PENT_D)
    tm.roll(at(32, 2), at(34), 43, 36, 90, 0.125)
    bell.add(at(24), 8, 74, 54)

    # ---------------------------------------------------------------- UNITE, bars 34-41 (+ cadence 42-43): the three at once, gently
    ucal = ((34, 'A1'), (36, 'A2'), (38, 'B'))
    for b, ph in ucal:
        k = (b - 34) // 2
        ce.line(at(b), wei(ph, 36, 81, 52), vel=78 + 2 * k)
        hw.line(at(b), wei(ph, 34, 82, 56), vel=64 + 2 * k)
        er.line(at(b), slid(shu(ph, 62, 96, 74 if ph != 'B' else 78)), vel=84 + 4 * k)
        v1.line(at(b), shu(ph, 55, 100, 74 if ph != 'B' else 78), vel=70 + 3 * k)
        gz.line(at(b), wu(ph, 62, 96, 84), vel=76 + 2 * k)
        dz.line(at(b), trills(wu(ph, 62, 96, 88)) if ph != 'A1' else wu(ph, 62, 96, 88), vel=66 + 4 * k)
    er.dyn([(at(34), 94), (at(37), 106), (at(38), 100), (at(40, 2), 114), (at(42), 96), (at(44), 70)])
    ce.line(at(42), fit('G', 'ionian', "1/4", 36, 81, 52), vel=60)
    hw.line(at(42), fit('G', 'ionian', "5/2 1/2", 34, 82, 58), vel=62)
    er.line(at(42), slid(fit('G', 'ionian', "3/2 2/1 1/1 1/4", 62, 96, 76)), vel=76)
    v1.line(at(42), fit('G', 'ionian', "5/2 3/2 1/4", 55, 100, 74), vel=62)
    gz.line(at(42, 2), fit('G', 'ionian', "5/.5 6/.5 5/.5 3/.5 1'/3", 62, 96, 82), vel=62)
    pads('pad_str', 'str_ens', 34, 44, 45, 64, 3, 54)
    pads('pad_va', 'va', 34, 44, 48, 66, 3, 52)
    pads('choir_ooh', 'choir_ooh', 34, 44, 55, 74, 3, 54)
    pads('choir_low', 'choir_low', 34, 44, 43, 62, 3, 52)
    pads('horn_pad', 'horn', 38, 44, 46, 68, 3, 56)
    arps('harp', 'harp', 34, 44, 47, 91, 0.25, 46)
    arps('pipa', 'pipa', 34, 42, 55, 79, 0.25, 50)
    bass('cb_leg', 'cb', 34, 44, 28, 50, 76)
    bass('tuba', 'tuba', 38, 44, 28, 46, 70, style='long')
    taiko('taiko', 34, 44, 'X.....x.X..xx.o.', 43, 72)
    taiko('tanggu', 34, 42, 'x..x..x.x..x..x.', 62, 46, inst='tanggu')
    for b in range(34, 42):
        tm.hits(at(b), 'X.......X.......', 43, 0.25, 70)
    tm.roll(at(41, 2), at(42), 43, 40, 100, 0.125)
    kit = P(s, 'kit_orch', 'kit_orch')
    kit.add(at(34), 4, CRASH, 74)
    kit.add(at(38), 4, CRASH, 80)
    kit.add(at(42), 6, CRASH, 84)
    bell.add(at(34), 8, 74, 60)
    bell.add(at(42), 10, 67, 64)
    bell.add(at(42), 10, 74, 56)

    # ---------------------------------------------------------------- TURN, bars 44-47: the call returns as an echo; the dominant waits for the loop
    hc.line(at(44), fit('G', 'ionian', "5,/1.5 1/.5 3/1 5/1 1'/3 r/1", 34, 82, 62), vel=58)
    xi.line(at(46), fit('G', 'ionian', "6/1.5 5/.5 4/1 2/1 5/3 r/1", 55, 91, 70), vel=48)
    pads('pad_str', 'str_ens', 44, 48, 45, 64, 3, 40)
    arps('harp', 'harp', 44, 48, 50, 86, 0.5, 38, 'up')
    bass('cb_leg', 'cb', 44, 48, 28, 50, 58, style='long')
    for b in range(44, 48):
        tm.hits(at(b), 'X.......x.......', 43, 0.25, 54 - (b - 44) * 4)
    tm.add(at(47, 2), 2.0, 38, 58)
    bell.add(at(44), 8, 69, 50)
    gliss(gz, 47, 0.5, 50, 95, False, 0.125, 50, 28, 3)

    for nm, g in GAINS.items():
        s.parts[nm].gain += g
    for nm in ('lead_erhu', 'lead_cello', 'lead_horn', 'lead_xiao'):
        s.parts[nm].auto_vib(1.0, 64)
    s.set_macro('all', [(0, .5), (3.5, .56), (4, .6), (8, .66), (14, .66), (18, .72), (24, .72), (28, .78), (34, .86), (38, .9), (42, .9), (44, .62), (48, .5)])
    s.notes['form'] = ("call 0-3 (horn call over a G pedal, dizi echo) | wei 4-13 (E aeolian: cello A1 4-5, cello+horn A2 6-7, violins+horn B 8-11, diminished cell 12-13; soft march) | "
                       "shu 14-23 (G major: erhu A1 14-15, A2 16-17, B 18-21 with violins, dizi in sixths; xiao and dizi answer 22-23) | wu 24-33 (D pedal, mixolydian: guzheng A1, dizi A2, "
                       "guzheng+dizi B 28-31, pipa 3+3+2, ripple into the union) | unite 34-43 (Wei bass, Shu middle, Wu top at once, 34-41; cadence 42-43) | turn 44-47 (call echoed, dominant).")
    s.notes['development'] = ("three modes of one collection stacked in counterpoint (34-41); diminution of the Wei cell (12-13); instrument rotation per kingdom (cello/horn, erhu/violins, guzheng/dizi/pipa); "
                              "V-I links (D7sus4 -> G at 13/14, D7 -> G at 33/34, 47 -> 0); build by macro .5 -> .9 and by density; Wu ripple as a bridge (32-33).")
    return s

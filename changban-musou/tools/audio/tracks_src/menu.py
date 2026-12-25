"""MENU: main menu, campaign map, settings. A yu pentatonic (A C D E G, the same notes as C gong), 68 bpm, 4/4, 40 bars (~2:24), single layer, loop.
Contemplative but not static: theme A (erhu, A yu), a brighter theme B (dizi, then cello, in C gong colour over the same notes), a development in
canon over a lament bass A-G-F-E-D-C that moves into the Phrygian colour of Bb, a return with a descant and a counter-line, and a coda that thins out
into the dawn.  The peak expression is kept low (macro <= 0.8, soft velocities, little 2-4 kHz) so that UI sounds stay audible.
Form (0-based bars): dawn 0-3 | theme 4-11 | answer 12-19 | develop 20-27 | return 28-35 | coda 36-39
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *

THEME_A = dict(p1="1/2 3/1 4/1 5/2 4/1 3/1 2/1.5 3/.5 4/1 2/1 4/3 r/1",                       # A yu degrees: A C D E G (bars 1-4, ends on the dominant E)
               p2="1/2 3/1 4/1 5/1 1'/2 5/1 4/1.5 3/.5 2/1 3/1 1/4")                          # bars 5-8, climbs to A and closes
THEME_B = dict(b1="3/2 4/1 1'/1 2'/2 1'/1 4/1 3/1.5 4/.5 3/1 2/1 1/3 r/1",                    # C gong degrees: C D E G A (brighter, wider leaps)
               b2="4/2 1'/1 2'/1 3'/2 2'/1 1'/1 4/1.5 3/.5 2/1 3/1 2/3 r/1")
PC = re.compile(r"[A-G][#b]*-?\d+")
NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
TRI = {'m7': 'm', 'm9': 'm', 'maj7': '', 'maj9': '', '7': '', 'add9': '', '6': '', '7sus4': 'sus4'}


def tri(ch):
    return Chord(NAMES[ch.root] + TRI.get(ch.q, ch.q) + ('/' + NAMES[ch.bass] if ch.bass != ch.root else ''))


def xform(text, fn=None, dur=1.0):
    toks = text.split()
    idx = [i for i, t in enumerate(toks) if t[0] != 'r' and PC.search(t)]
    qs = fn([n(PC.search(toks[i]).group(0)) for i in idx]) if fn else [n(PC.search(toks[i]).group(0)) for i in idx]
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


def aa(ph, lo, hi, c=None, dur=1.0):
    return fit('A', 'yu', THEME_A[ph], lo, hi, c, dur)


def bb(ph, lo, hi, c=None, dur=1.0):
    return fit('C', 'gong', THEME_B[ph], lo, hi, c, dur)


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


def trills(text, min_d=1.0, pcs=(0, 2, 4, 9, 7)):
    out = []
    for i, tok in enumerate(text.split()):
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)/([0-9.]+)", tok)
        if m and float(m.group(3)) >= min_d and n(m.group(2)) % 12 in pcs and i > 0:
            tok = f"{m.group(1)}{m.group(2)}t/{m.group(3)}"
        out.append(tok)
    return ' '.join(out)


def invert(text, pcs, lo, hi, centre):
    def fn(ps):
        p0, out = ps[0], []
        for p in ps:
            q = 2 * p0 - p
            out.append(min((x for x in range(q - 2, q + 3) if x % 12 in pcs), key=lambda x: abs(x - q)))
        best = min(range(-48, 49, 12), key=lambda k: (sum(1 for x in out if x + k < lo or x + k > hi), abs(sum(out) / len(out) + k - centre)))
        return [x + best for x in out]
    return xform(text, fn)


def P(s, name, inst, layer='both', **kw):
    return s.parts[name] if name in s.parts else s.part(name, inst, layer, **kw)


# level corrections in dB, solved from the stem spectra (see report)
GAINS = {'lead_erhu': -1.5, 'lead_xiao': 1.5, 'lead_dizi': -2, 'lead_cello': -1, 'guz_hi': 2.0, 'harp': -1.5, 'taiko': 6, 'choir_low': -7.5, 'pad_bsn': -6.0, 'pad_str': -3, 'cb_leg': 5.5, 'pad_vc': -4.5, 'counter_dizi': -2, 'choir_ooh': 4.0, 'yangqin': 4.0, 'lead_vn1': -2, 'twinkle': -0.5, 'chimes': 4.0, 'guz_arp': 2.0}


def build():
    s = Score('menu', 'A minor (yu)', 68, title='Menu: the quiet before the campaign', mode='yu')
    s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 1, True, 'hall', -9.0, 8.0
    for nm, bars in (('dawn', 4), ('theme', 8), ('answer', 8), ('develop', 8), ('return', 8), ('coda', 4)):
        s.section(nm, bars)
    at, h, T = s.at, s.harmony, s.tempo
    # breathing tempo: a small ritardando into each phrase end, and a long one into the loop
    for b in (11, 19, 27, 35):
        T.ramp(at(b, 2), at(b, 3.75), 68, 63)
        T.set(at(b + 1), 68)
    T.ramp(at(38), at(40), 68, 56)

    h.add(0, ['Am', 'Asus2', 'C/E', 'E7sus4'])
    h.add(4, ['Am', 'Am7', 'Dm9', 'E7sus4', 'Am9', 'Am7', 'Fmaj9', 'Am9'])                                  # theme: A yu
    h.add(12, ['C', 'G', 'Am7', 'Cmaj7', 'C/G', 'Cadd9', 'Em7', 'Dm7'])                                      # answer: C gong colour, the relative major
    h.add(20, ['Am', 'Am7/G', 'Fmaj7', 'Am/E', 'Dm9', 'C', [(0, 'Dm7/A'), (2, 'Bbmaj7')], 'E7sus4'])          # develop: lament bass A G F E D C, then Bb (phrygian colour)
    h.add(28, ['Am', 'Am7', 'Dm9', 'E7sus4', 'Am9', 'Fmaj9', 'Dm9', 'Am9'])                                  # return
    h.add(36, ['Am9', 'Am7/E', 'Asus2', [(0, 'E7sus4'), (2, 'Asus2')]])                                    # coda: back to the dawn

    def seg(b0, b1):
        return h.span(at(b0), at(b1))

    def pads(name, inst, b0, b1, lo, hi, nv=3, vel=50, gain=0.0):
        p = P(s, name, inst, gain=gain)
        prev = None
        for t0, t1, ch in seg(b0, b1):
            prev = p.pad(t0, t1 - t0, tri(ch), lo, hi, nv, vel=vel, prev=prev)
        return p

    def arps(name, inst, b0, b1, lo, hi, rate, vel, pattern='updown', gain=0.0, accent=3):
        p = P(s, name, inst, gain=gain)
        for t0, t1, ch in seg(b0, b1):
            p.arp(t0, t1, tri(ch) if rate >= 0.75 else ch, lo, hi, rate, vel, pattern, accent)
        return p

    def bassline(name, inst, b0, b1, lo, hi, vel=70, gain=0.0, style='root5'):
        p = P(s, name, inst, gain=gain)
        segs = seg(b0, b1)
        dpc = {9, 0, 2, 4, 7, 11, 5}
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

    PENT = Scale('A', 'yu')

    def gliss(p, bar, beat, lo, hi, up=True, step=0.0625, v0=36, v1=70, skip=1):
        ps = PENT.notes_between(lo, hi)[::skip]
        p.run(at(bar, beat), ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.9)

    # parts shared by several sections (creation order = legend order)
    bell = P(s, 'bell', 'bells', gain=-2)
    er = P(s, 'lead_erhu', 'erhu')
    xi = P(s, 'lead_xiao', 'xiao')
    dz = P(s, 'lead_dizi', 'dizi')
    ce = P(s, 'lead_cello', 'cello_solo')
    gz = P(s, 'guz_arp', 'guzheng')
    gh = P(s, 'guz_hi', 'guzheng', gain=-3)
    hp = P(s, 'harp', 'harp')
    tk = P(s, 'taiko', 'taiko')
    wb = P(s, 'temple', 'woodblock')

    for b0, b1, v in ((4, 12, 36), (12, 20, 38), (20, 28, 42), (28, 36, 42)):
        pads('choir_low', 'choir_low', b0, b1, 40, 60, 3, v)                                      # warm male-register ooh under everything
    for b0, b1, v in ((12, 20, 44), (20, 28, 48), (28, 36, 48)):
        pads('pad_bsn', 'bassoon', b0, b1, 40, 62, 2, v)

    # ---------------------------------------------------------------- DAWN, bars 0-3: bell, harmonics, a xiao call from the theme's first notes
    bell.add(at(0), 8, 69, 62)
    bell.add(at(0), 8, 76, 52)
    bell.add(at(36), 8, 69, 52)
    for b, beat, q, v in ((0, 2, 88, 40), (1, 0, 83, 38), (1, 2, 91, 36), (2, 1, 88, 38), (3, 0, 83, 36), (3, 2, 79, 38)):
        gh.add(at(b, beat), 2.5, q, v)
    xi.line(at(0), fit('A', 'yu', "1/2 3/2 4/4 5/2 4/2 3/4", 55, 91, 64), vel=52)            # the head of the theme, slowly
    pads('pad_str', 'str_ens', 1, 4, 45, 62, 3, 36)
    arps('harp', 'harp', 2, 4, 50, 86, 1.0, 40, 'up')
    bassline('cb_leg', 'cb', 0, 4, 28, 50, 56, style='long')
    for b in range(0, 4):
        wb.add(at(b), 0.2, 62, 38)
    tk.hits(at(3), 'X...............', 38, 0.25, 44)

    # ---------------------------------------------------------------- THEME, bars 4-11: the erhu sings A yu over a rolling guzheng
    er.line(at(4), slid(aa('p1', 62, 96, 74)), vel=64)
    er.line(at(8), slid(aa('p2', 62, 96, 76)), vel=70)
    er.dyn([(at(4), 80), (at(5, 2), 100), (at(7), 84), (at(8), 84), (at(9, 2), 106), (at(11), 90), (at(12), 70)])
    arps('guz_arp', 'guzheng', 4, 12, 43, 76, 0.5, 44)
    pads('pad_str', 'str_ens', 4, 12, 45, 62, 3, 40)
    pads('pad_vc', 'vc', 4, 12, 40, 58, 3, 42)
    bassline('cb_leg', 'cb', 4, 12, 28, 50, 60)
    for b in range(4, 12):
        tk.hits(at(b), 'X.......x.......' if b % 2 == 0 else 'X...............', 38, 0.25, 46)
        wb.add(at(b, 1.5), 0.2, 60, 34)
        wb.add(at(b, 3), 0.2, 62, 34)
    xi.line(at(11, 3), fit('A', 'yu', "4/1 3/1 1/3", 55, 91, 64), vel=48)                      # echo of the cadence
    gliss(gh, 7, 3, 62, 91, True, 0.0625, 34, 60, 2)

    # ---------------------------------------------------------------- ANSWER, bars 12-19: brighter theme B (C gong colour): dizi, then cello with the dizi in sixths
    dz.line(at(12), trills(bb('b1', 62, 96, 78)), vel=62)
    dz.dyn([(at(12), 80), (at(14), 100), (at(16), 80)])
    ce.line(at(16), bb('b2', 58, 81, 68), vel=66)
    ce.dyn([(at(16), 80), (at(18), 104), (at(20), 80)])
    dz2 = P(s, 'counter_dizi', 'dizi')
    dz2.harmonize(ce, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-16)
    arps('harp', 'harp', 12, 20, 40, 88, 0.5, 44)
    arps('guz_arp', 'guzheng', 12, 16, 48, 79, 0.5, 40, 'down')
    pads('pad_str', 'str_ens', 12, 20, 45, 62, 3, 44)
    pads('pad_vc', 'vc', 12, 20, 40, 58, 3, 44)
    pads('choir_ooh', 'choir_ooh', 16, 20, 55, 72, 3, 40)
    bassline('cb_leg', 'cb', 12, 20, 28, 50, 62)
    for b in range(12, 20):
        tk.hits(at(b), 'X.......x...o...', 38, 0.25, 48)
    for b in (12, 16):
        bell.add(at(b), 6, 72, 48)
    gliss(gz, 15, 2.5, 55, 91, True, 0.0625, 36, 68, 1)

    # ---------------------------------------------------------------- DEVELOP, bars 20-27: canon (erhu, xiao two bars later), lament bass A G F E D C, 16th guzheng, then Bb
    dev = "1/2 3/1 4/1 5/2 4/2 2/2 1/2 4/3 3/1 3/2 2/1 1/1 2/1 4/1 5/2 3/4 4/3 r/1"
    er.line(at(20), slid(fit('A', 'yu', dev, 62, 96, 74)), vel=68)
    er.dyn([(at(20), 84), (at(22), 100), (at(24), 92), (at(26), 108), (at(28), 80)])
    xi.line(at(22), fit('A', 'yu', dev.split(' 3/2 ')[0] + " 3/2", 55, 91, 62), vel=56)          # canon at two bars, an octave lower
    ga = P(s, 'guz_arp', 'guzheng')
    for t0, t1, ch in seg(20, 28):
        ga.arp(t0, t1, ch, 43, 79, 0.25, 40, 'updown', 6)
    pp = P(s, 'pipa', 'pipa', gain=-2)
    for b in range(20, 28):
        for off in (1.5, 3.5):
            ch = h.at(at(b, off) + 0.01)
            tones = ch.tones_in(57, 76)
            pp.add(at(b, off), 0.5, tones[(b + int(off)) % len(tones)], 54)
    arps('yangqin', 'yangqin', 24, 28, 62, 91, 0.5, 40, 'down')
    pads('pad_str', 'str_ens', 20, 28, 45, 62, 3, 48)
    pads('pad_vc', 'vc', 20, 28, 40, 58, 3, 46)
    bassline('cb_leg', 'cb', 20, 28, 28, 50, 66)
    for b in range(20, 28):
        tk.hits(at(b), 'X..x....X.......' if b < 24 else 'X..x....X..x..o.', 38, 0.25, 50)
        wb.hits(at(b), '..x...x...x...x.', 62, 0.25, 36)
    tk.run(at(27, 3), [67, 64, 62, 60], 0.25, 44, 70, 0.3)
    bell.add(at(26, 2), 1.9, 70, 50)                                                              # Bb: the phrygian colour

    # ---------------------------------------------------------------- RETURN, bars 28-35: theme A again, erhu with violins, a dizi descant and a cello counter-line
    er.line(at(28), slid(aa('p1', 62, 96, 76)), vel=70)
    er.line(at(32), slid(aa('p2', 62, 96, 82)), vel=76)                                          # phrase 2 an octave higher
    er.dyn([(at(28), 88), (at(29, 2), 104), (at(31), 90), (at(32), 94), (at(33, 2), 112), (at(35), 90), (at(36), 70)])
    v1 = P(s, 'lead_vn1', 'vn1')
    v1.line(at(32), aa('p2', 55, 100, 70), vel=52)
    dz.line(at(28), fit('A', 'yu', "4/4 3/1 4/1 5/2 1/4 3/4 4/4 3/1 2/1 1/2 2/4 4/4 5/2 4/2", 62, 96, 90), vel=48)   # descant, contrary to the theme
    ce.line(at(28), fit('A', 'yu', "1/4 2/4 3/4 4/4 5/2 4/2 3/4 2/4 1/4 3/4", 36, 81, 52), vel=56)
    arps('guz_arp', 'guzheng', 28, 36, 43, 79, 0.5, 46)
    arps('harp', 'harp', 28, 36, 40, 91, 0.25, 40)
    pads('pad_str', 'str_ens', 28, 36, 45, 62, 3, 46)
    pads('pad_vc', 'vc', 28, 36, 40, 58, 3, 46)
    pads('choir_ooh', 'choir_ooh', 28, 36, 55, 72, 3, 46)
    bassline('cb_leg', 'cb', 28, 36, 28, 50, 66)
    for b in range(28, 36):
        tk.hits(at(b), 'X.......x...o...' if b % 2 == 0 else 'X..x....x.......', 38, 0.25, 50)
        wb.add(at(b, 1.5), 0.2, 60, 34)
        wb.add(at(b, 3), 0.2, 62, 34)
    bell.add(at(28), 6, 69, 50)
    gliss(gz, 35, 2, 50, 91, False, 0.0625, 60, 34, 1)

    # ---------------------------------------------------------------- CODA, bars 36-39: thins out into the dawn
    xi.line(at(36), fit('A', 'yu', "1/4 4/2 3/2 1/4 4/4", 55, 91, 62), vel=46)
    pads('pad_str', 'str_ens', 36, 40, 45, 62, 3, 36)
    arps('harp', 'harp', 36, 40, 50, 86, 1.0, 34, 'up')
    bassline('cb_leg', 'cb', 36, 40, 28, 50, 52, style='long')
    for b in range(36, 40):
        tk.hits(at(b), 'X...............', 38, 0.25, 40)
    for b, beat, q, v in ((36, 2, 88, 34), (37, 1, 83, 32), (38, 0, 91, 32), (38, 3, 79, 30)):
        gh.add(at(b, beat), 2.5, q, v)

    tw = P(s, 'twinkle', 'celesta', gain=-2)                                                      # sparse high sparkle on the pentatonic, never the same bar twice
    hi_notes = PENT.notes_between(84, 105)
    for b in range(4, 36):
        for k, off in enumerate((0.5, 2.5) if b % 2 == 0 else (1.5, 3.0)):
            if (b * 7 + k * 3) % 5 == 0:
                continue
            tw.add(at(b, off), 1.5, hi_notes[(b * 3 + k * 5) % len(hi_notes)], 34 + (b + k) % 4 * 4)
    ch_ = P(s, 'chimes', 'kit_std', gain=0)                                                         # temple chimes: a bell tree on phrase starts, a soft triangle between
    for b in range(4, 40, 4):
        ch_.add(at(b), 2.0, 84, 58 if b in (4, 28) else 48)
    for b in range(5, 36, 2):
        ch_.add(at(b, 2), 0.5, 81, 30 + (b % 3) * 4)
    air = P(s, 'air', 'fx_breath')                                                                 # a soft breath bed: wind over the pass
    for b0 in range(4, 36, 8):
        air.add(at(b0), 32, 57, 38)
    for nm, g in GAINS.items():
        s.parts[nm].gain += g
    for nm in ('lead_erhu', 'lead_xiao', 'lead_cello'):
        s.parts[nm].auto_vib(1.0, 66)
    s.set_macro('all', [(0, .55), (3.5, .6), (4, .66), (8, .68), (12, .72), (16, .74), (20, .72), (24, .78), (28, .8), (32, .82), (35.5, .74), (36, .6), (40, .5)])
    s.notes['form'] = ("dawn 0-3 (bell, harmonics, xiao calls theme head) | theme 4-11 (erhu: A1 4-7 half close on E, A2 8-11 climbs to A, rolling guzheng, taiko heartbeat) | "
                       "answer 12-19 (theme B in C gong colour: dizi 12-15, cello 16-19 with dizi in sixths) | develop 20-27 (canon erhu/xiao at 2 bars, lament bass A G F E D C, "
                       "16th guzheng, Bb phrygian colour at 26) | return 28-35 (theme A: erhu, phrase 2 an octave up with violins, dizi descant, cello counter-line, choir) | coda 36-39 (thins to the dawn).")
    s.notes['development'] = ("theme B contrast (C gong over the same notes); canon at two bars; descending bass line; Bb borrowed chord (bII); octave lift of phrase 2; "
                              "descant and counter-line in contrary motion; instrument rotation erhu -> dizi -> cello -> erhu+violins; harmony Am9 Am7 Dm9 E7sus4 Fmaj9 Cmaj7 Em7 Bbmaj7.")
    return s

"""TITLE: the grand theme of the game. D major, 60-100 bpm (72 at rest), 4/4, 60 bars, two layers (calm = ceremonial, int = epic with taiko).

Idea: the three kingdom motifs live in three modes of ONE pitch collection (D major): Wei in B aeolian, Shu in D ionian, Wu in A mixolydian.
So they can be stacked in counterpoint without a wrong note.  An original fourth theme, UNITY, grows out of them (Wei's dotted rise of a
fourth, Shu's climb of a sixth, Wu's ripple turn) and is heard whole only in the final lift (E major).  Its head is the bell/erhu question of the
intro (in augmentation) and the echo of the coda.
Form (bars, 0-based): bell 0-3 | wei 4-11 | shu 12-19 | wu 20-27 | conflict 28-35 | build 36-39 | union 40-47 | lift 48-55 | coda 56-59
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

W, S, WU = motifs.WEI, motifs.SHU, motifs.WU
UNITY = dict(
    a1="1/1.5 1/.5 4/1 5/1 6/2 5/1 3/1",                                   # bars 1-2: dotted start, fourth up, sixth
    a2="4/1.5 6/.5 5/1 4/.5 3/.5 2/2.5 1/.5 7,/1",                         # bars 3-4: answer, half close on the dominant
    b1="1/1.5 1/.5 4/1 5/1 6/1 1'/1.5 2'/.5 3'/1",                         # bars 5-6: the hook again, climbing
    b2="5'/2 3'/1 2'/.5 1'/.5 5/.5 6/.5 5/.5 3/.5 1'/4",                   # bars 7-8: peak, Wu turn, high tonic (rings 2 beats into the next bar)
)
PC = re.compile(r"[A-G][#b]*-?\d+")
NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
DMAJ = {1, 2, 4, 6, 7, 9, 11}


# ------------------------------------------------------------------ text helpers
def xform(text, fn=None, dur=1.0):
    """rewrite a mini-notation phrase: fn maps the list of pitches to a new list; dur scales every duration."""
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
    """degree phrase -> pitch phrase in the octave of `tonic` that sits best inside [lo, hi] (fewest notes outside, then nearest the centre)."""
    cen = (lo + hi) / 2 if centre is None else centre
    best = None
    for o in range(0, 7):
        t = Scale(tonic, mode, o).mn(txt)
        ps = [n(PC.search(x).group(0)) for x in t.split() if x[0] != 'r' and PC.search(x)]
        key = (sum(1 for p in ps if p < lo or p > hi), abs(sum(ps) / len(ps) - cen))
        if best is None or key < best[0]:
            best = (key, t)
    return xform(best[1], None, dur) if dur != 1.0 else best[1]


def wei(ph, lo, hi, c=None, tonic='B', mode='aeolian', dur=1.0):
    return fit(tonic, mode, W[ph], lo, hi, c, dur)


def shu(ph, lo, hi, c=None, tonic='D', mode='ionian', dur=1.0):
    return fit(tonic, mode, S[ph], lo, hi, c, dur)


def wu(ph, lo, hi, c=None, tonic='A', mode='mixolydian', dur=1.0):
    return fit(tonic, mode, WU[ph], lo, hi, c, dur)


def uni(ph, lo, hi, c=None, tonic='D', dur=1.0):
    return fit(tonic, 'ionian', UNITY[ph], lo, hi, c, dur)


def slid(text, lo=3, hi=9):
    """erhu style: slide into every leap of lo..hi semitones that follows a sounding note."""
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


def trills(text, min_d=1.0, pcs=(2, 4, 7, 9, 11)):
    """dizi style: trill on notes of >= min_d beats whose whole-tone neighbour is in the key (pcs = notes that may trill)."""
    out = []
    for i, tok in enumerate(text.split()):
        m = re.fullmatch(r"([~^]*)([A-G][#b]*-?\d+)/([0-9.]+)", tok)
        if m and float(m.group(3)) >= min_d and n(m.group(2)) % 12 in pcs and i > 0:
            tok = f"{m.group(1)}{m.group(2)}t/{m.group(3)}"
        out.append(tok)
    return ' '.join(out)


def invert(text, pcs, lo, hi, centre):
    """melodic inversion around the first note, snapped to the pitch classes `pcs`, then moved by octaves into [lo, hi]."""
    def fn(ps):
        p0, out = ps[0], []
        for p in ps:
            q = 2 * p0 - p
            out.append(min((x for x in range(q - 2, q + 3) if x % 12 in pcs), key=lambda x: abs(x - q)))
        best = min(range(-48, 49, 12), key=lambda k: (sum(1 for x in out if x + k < lo or x + k > hi), abs(sum(out) / len(out) + k - centre)))
        return [x + best for x in out]
    return xform(text, fn)


TRI = {'m7': 'm', 'm9': 'm', 'm11': 'm', 'maj7': '', 'maj9': '', '7': '', '9': '', 'add9': '', 'madd9': 'm', 'm6': 'm', '6': '', '7sus4': 'sus4', 'sus24': 'sus4'}


def tri(ch):
    """the triad (or sus chord) of a chord, same bass: pads use it so that several pad parts never stack a 7th or 9th into a minor second."""
    return Chord(NAMES[ch.root] + TRI.get(ch.q, ch.q) + ('/' + NAMES[ch.bass] if ch.bass != ch.root else ''))


def P(s, name, inst, layer, **kw):
    return s.parts[name] if name in s.parts else s.part(name, inst, layer, **kw)


# ------------------------------------------------------------------ patterns (16 steps = one bar)
TAIKO_MARCH = 'X.....x.X...x.o.'
TAIKO_HEART = 'X.......x.......'
TAIKO_332 = 'X..x..x.X..x..x.'
TAIKO_EPIC = 'X.....x.X..xx.o.'
TAIKO_LIFT = 'X...x.x.X..xx.xX'
TANGGU_332 = 'x..x..x.x..x..x.'
TANGGU_16 = 'xoxoxoxoxoxoxoxo'
TANGGU_MARCH = 'x.xo.xx.x.xo.xxx'
# level corrections in dB (from the measured spectrum: the first mix was mid-heavy, bass 6-12 dB under the target curve, Wei bass 10 dB under the erhu)
GAINS = {'lead_cello': 5, 'lead_bassoon': 3, 'lead_vn1_c': -2, 'lead_guzheng': 0, 'lead_dizi_c': -4, 'lead_erhu': -2, 'taiko_c': 8, 'cb_pizz': 6,
         'cb_leg_c': 6, 'choir_low_c': 5, 'pad_str': -2, 'choir_ooh': -3, 'harp': -2, 'guz_hi': -2, 'yangqin': -2, 'bell': -1, 'orn_ripple_c': -1,
         'vn_trem_c': -1, 'lead_erhu_i': -6, 'lead_trombone': 3, 'lead_guzheng_i': 5.5, 'lead_dizi_i': -4, 'pipa_i': 1, 'pic': -0.5, 'brass': -5.5,
         'timp': 6, 'cbd': 2.5, 'tuba': 6, 'lead_tuba': 5, 'cb_leg': 6.5, 'cb_march': 4.5, 'vc_march': 2, 'taiko': 6, 'horn_pad': -3.5,
         'choir_aah': -7.5, 'pad_vn2': -7, 'pipa_u': -1.5, 'pad_va': 2.5, 'choir_low': 1.5, 'cb_i': 2, 'vc_low': 3.5, 'lead_horn_w': 2,
         'lead_horn_s': 2, 'lead_horn_u': 0, 'counter_horn': -2, 'lead_vn1_i': -1, 'harp_i': -2, 'lead_suona': -2, 'lead_trumpet': -3,
         'lead_choir_u_i': -2, 'lead_vn1_u_i': -2, 'lead_erhu_u_i': -4, 'kit_orch': 3.5, 'riser': 3.5, 'lead_horn_b': 0, 'tanggu': 3.5,
         'fill_tanggu': 0.5, 'fill_taiko': 3, 'cb_pz': 1.5, 'orn_vn1_fast': -1.5, 'snare_roll': 1, 'flute': -2}
CRASH = 57                                                      # kit_orch: 57 is a cymbal (49 is a tuned drum)
TOMS = (72, 70, 67, 65, 64, 62, 60, 57)


def build():
    s = Score('title', 'D major', 60, title='Title theme: three kingdoms, one banner', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db, s.tail_s = 'all', 2, True, 'temple', -9.0, 8.0
    for nm, bars in (('bell', 4), ('wei', 8), ('shu', 8), ('wu', 8), ('conflict', 8), ('build', 4), ('union', 8), ('lift', 8), ('coda', 4)):
        s.section(nm, bars)
    at, h, T = s.at, s.harmony, s.tempo
    GP = at(39, 2)                                              # the general pause: everything stops here except the single hit

    # ---------------------------------------------------------------- tempo: gathers, breathes, storms, then holds and broadens
    T.ramp(at(2), at(4), 60, 72)
    T.ramp(at(11, 2), at(11, 3.5), 72, 67)
    T.set(at(12), 72)
    T.ramp(at(19, 2), at(19, 3.5), 72, 76)
    T.ramp(at(28), at(36), 76, 90, step=1.0)
    T.ramp(at(36), GP, 90, 100, step=1.0)
    T.ramp(GP, at(40), 100, 66, step=0.25)
    T.set(at(40), 72)
    T.ramp(at(53), at(55), 72, 66, step=1.0)
    T.ramp(at(56), at(59), 66, 60, step=1.0)
    T.ramp(at(59, 2), at(60), 60, 54, step=0.5)

    # ---------------------------------------------------------------- harmony (checker and pads read this)
    h.add(0, ['D5', 'Dsus24', 'Gmaj7/D', [(0, 'Bm7'), (2, 'F#7sus4')]])                                   # bell: D pedal, then to the dominant of B
    h.add(4, [[(0, 'Bm'), (2, 'Em/B')], [(0, 'G'), (2, 'Em7')], [(0, 'Bm'), (2, 'Em/B')], [(0, 'D'), (2, 'F#m7')],
              [(0, 'F#m7'), (2, 'D'), (3, 'A/C#')], [(0, 'Bm'), (2, 'G'), (3, 'D/F#')], [(0, 'Em7'), (2, 'A/C#'), (3, 'D')],
              [(0, 'Bm'), (3, 'D/A')]])                                                                                  # wei, B aeolian (the B answer walks the bass down)
    h.add(12, ['D', [(0, 'D'), (2, 'Bm7')], [(0, 'D'), (2, 'G')], [(0, 'A7sus4'), (2, 'A7')],
               [(0, 'D'), (2, 'Bm7')], [(0, 'Bm7'), (2, 'D/F#')], [(0, 'D'), (2, 'G')], [(0, 'D/A'), (3, 'A')]])     # shu, D major
    h.add(20, [[(0, 'A'), (2, 'G/A')], [(0, 'A'), (2, 'D/A')], [(0, 'A'), (2, 'D/A')], [(0, 'A'), (2, 'E7sus4/A')],
               'A', 'Aadd9', [(0, 'A'), (3, 'D/A')], [(0, 'A'), (2, 'A7')]])                                            # wu, A pedal (mixolydian)
    h.add(28, ['Bm', 'F#m', 'G', [(0, 'Em7'), (2, 'A7')],                                                           # conflict a: B minor, the cell climbs
               'Dm', [(0, 'Dm/A'), (2, 'Bb'), (3, 'Gm')], 'Gm7', [(0, 'A7sus4'), (3, 'A7')]])                                                     # conflict b: D minor mixture; A7 -> Dm is deceptive
    h.add(36, ['D/A', [(0, 'D/A'), (2, 'Bm7/A')], [(0, 'G/A'), (2, 'D/A')], [(0, 'A7sus4'), (2, 'A7')]])                               # build: A pedal
    h.add(40, [[(0, 'Bm9'), (2, 'Em9')], [(0, 'Gadd9'), (2, 'Dadd9')], [(0, 'Bm9'), (2, 'Em9')], [(0, 'A'), (2, 'F#m7')],
               [(0, 'F#m7'), (2, 'Bm'), (3, 'A/C#')], [(0, 'Bm'), (2, 'Gmaj7')], [(0, 'A/E'), (2, 'D')], [(0, 'Bm7'), (3, 'B7sus4')]])  # union: deceptive arrival on Bm
    h.add(48, [[(0, 'E'), (2, 'Esus4')], [(0, 'A'), (2, 'E/G#')], [(0, 'F#m7'), (2, 'E')], [(0, 'B7sus4'), (2.5, 'B7')],
               [(0, 'E'), (2, 'Esus4')], [(0, 'C#m7'), (2, 'Amaj7')], [(0, 'E'), (2, 'Amaj7')], [(0, 'E/G#'), (1.5, 'B7'), (2, 'E')]])      # lift: E major
    h.add(56, [[(0, 'D/E'), (2, 'D')], [(0, 'D'), (2, 'Dsus4')], [(0, 'G'), (2, 'D/F#')], [(0, 'Em7'), (2, 'A7sus4')]])                   # coda: E falls to D, turnaround on the dominant

    # ---------------------------------------------------------------- helpers bound to this score
    def seg(b0, b1):
        return h.span(at(b0), at(b1))

    def pads(name, inst, layer, b0, b1, lo, hi, nv=3, vel=60, gain=0.0, t_end=None):
        p = P(s, name, inst, layer, gain=gain)
        prev = None
        for t0, t1, ch in seg(b0, b1):
            if t_end is not None:
                if t0 >= t_end - 1e-6:
                    continue
                t1 = min(t1, t_end)
            prev = p.pad(t0, t1 - t0, tri(ch), lo, hi, nv, vel=vel, prev=prev)
        return p

    def arps(name, inst, layer, b0, b1, lo, hi, rate, vel, gain=0.0, t_end=None):
        p = P(s, name, inst, layer, gain=gain)
        for t0, t1, ch in seg(b0, b1):
            if t_end is not None:
                t1 = min(t1, t_end)
                if t0 >= t1:
                    continue
            p.arp(t0, t1, ch, lo, hi, rate, vel)
        return p

    def walk(name, inst, layer, b0, b1, lo, hi, vel=88, style='root5', gain=0.0, t_end=None):
        """a moving bass: root, fifth, and a step of approach to the next chord root."""
        p = P(s, name, inst, layer, gain=gain)
        segs = seg(b0, b1)
        last = None
        for i, (t0, t1, ch) in enumerate(segs):
            if t_end is not None:
                if t0 >= t_end - 1e-6:
                    continue
                t1 = min(t1, t_end)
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
                    cands = [x for x in (nxt - 2, nxt - 1, nxt + 1, nxt + 2) if x % 12 in DMAJ and lo <= x <= hi]
                    appr = min(cands, key=lambda x: abs(x - r)) if cands else None
            if style == 'long' or L < 2:
                p.add(t0, L - (0.5 if appr and L >= 1 else 0.0), r, vel)
                if appr and L >= 1:
                    p.add(t1 - 0.5, 0.5, appr, vel - 10)
            elif style == 'drive':
                pat = [r, r, fifth, r, r, fifth, r, appr or r]
                tt, k = t0, 0
                while tt < t1 - 1e-6:
                    p.add(tt, 0.45, pat[k % len(pat)], vel + (8 if k % 4 == 0 else 0))
                    tt += 0.5
                    k += 1
            else:                                       # root5
                p.add(t0, max(0.75, L - 1.0), r, vel)
                p.add(t1 - 1.0, 0.5, fifth, vel - 8)
                p.add(t1 - 0.5, 0.5, appr if appr else fifth, vel - 12)
            last = appr if (appr and L >= 2) else r
        return p

    def taiko(name, b0, b1, grid, pitch, vel, layer='int', inst='taiko', step=0.25, gain=0.0):
        p = P(s, name, inst, layer, gain=gain)
        for b in range(b0, b1):
            p.hits(at(b), grid, pitch, step, vel)
        return p

    def fill(name, bar_end, v0=60, v1=112, layer='int', inst='taiko', pitches=(67, 65, 64, 62, 60, 57, 55, 52), step=0.125, gain=0.0):
        p = P(s, name, inst, layer, gain=gain)
        p.run(at(bar_end) - len(pitches) * step, list(pitches), step=step, v0=v0, v1=v1, dur=step * 1.2)
        return p

    def ripple(p, bar, lo, hi, vel, beats=4):
        """Wu's turn 5-6-5-3 in sixteenths, on the root of the chord of that bar (aeolian over minor chords, ionian otherwise)."""
        ch = h.at(at(bar) + 0.01)
        mode = 'aeolian' if ch.q.startswith('m') and not ch.q.startswith('maj') else 'ionian'
        p.line(at(bar), fit(NAMES[ch.root], mode, ' '.join(["5/.25 6/.25 5/.25 3/.25"] * beats), lo, hi), vel=vel)

    def march(p_hi, p_lo, b0, b1, vh, vl):
        for b in range(b0, b1):
            for k in range(4):
                ch = h.at(at(b, k) + 0.01)
                r = ch.root_in(36, 52)[0]
                p_hi.add(at(b, k), 0.8, r + 12, vh if k in (0, 2) else vh - 14)
                p_lo.add(at(b, k), 0.8, r, vl if k in (0, 2) else vl - 14)

    def synco(p, b0, b1, lo, hi, vel, offs=(0, 1.5, 3.0), second=True):
        """3+3+2 plucked dyads from the chord that sounds at each attack."""
        for b in range(b0, b1):
            for k, off in enumerate(offs):
                ch = h.at(at(b, off) + 0.01)
                tones = ch.tones_in(lo, hi)
                if len(tones) < 3:
                    continue
                p.add(at(b, off), 0.5, tones[(k * 2 + b) % len(tones)], vel)
                if second:
                    p.add(at(b, off), 0.5, tones[(k * 2 + b + 2) % len(tones)], vel - 10)

    PENT = Scale('D', 'gong')                                   # D E F# A B: shared by every mode used here

    def gliss(p, bar, beat, lo, hi, up=True, step=0.0625, v0=40, v1=85, skip=1):
        ps = PENT.notes_between(lo, hi)[::skip]
        p.run(at(bar, beat), ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.9)

    # ---------------------------------------------------------------- all parts that several sections share are created here (order = legend order)
    bell = P(s, 'bell', 'bells', 'both', gain=-1)
    gz = P(s, 'guz_hi', 'guzheng', 'both', gain=-2)
    er = P(s, 'lead_erhu', 'erhu', 'calm')
    ce = P(s, 'lead_cello', 'cello_solo', 'calm')
    bs = P(s, 'lead_bassoon', 'bassoon', 'calm')
    v1c = P(s, 'lead_vn1_c', 'vn1', 'calm')
    gz_c = P(s, 'lead_guzheng', 'guzheng', 'calm', gain=1.5)
    dz = P(s, 'lead_dizi_c', 'dizi', 'calm')
    xi = P(s, 'counter_xiao', 'xiao', 'calm')
    hp = P(s, 'harp', 'harp', 'calm')
    wb = P(s, 'temple', 'woodblock', 'calm', gain=1.0)
    tkc = P(s, 'taiko_c', 'taiko', 'calm')
    ei = P(s, 'lead_erhu_i', 'erhu', 'int')
    tb = P(s, 'lead_trombone', 'trombone', 'int')
    hw = P(s, 'lead_horn_w', 'horn_solo', 'int')
    v1 = P(s, 'lead_vn1_i', 'vn1', 'int')
    hs = P(s, 'lead_horn_s', 'horn_solo', 'int')
    gz_i = P(s, 'lead_guzheng_i', 'guzheng', 'int', gain=1.5)
    dz_i = P(s, 'lead_dizi_i', 'dizi', 'int')
    su = P(s, 'lead_suona', 'suona', 'int')
    pi = P(s, 'pipa_i', 'pipa', 'int')
    br = P(s, 'brass', 'brass', 'int')
    tm = P(s, 'timp', 'timp', 'int')
    cbd = P(s, 'cbd', 'cbd', 'int')
    kit = P(s, 'kit_orch', 'kit_orch', 'int')
    rv = P(s, 'riser', 'revcym', 'int')

    # ================================================================ BELL, bars 0-3: the question (UNITY head in augmentation, over a D pedal)
    for b, ps, v in ((0, (62, 74), 84), (2, (71, 74), 52), (4, (71, 78), 70), (12, (62, 69), 66), (20, (69, 76), 62), (28, (71, 66), 62),
                     (40, (71, 74), 88), (48, (76, 83), 90), (56, (62, 74), 60)):
        for q in ps:
            bell.add(at(b), 7.0, q, v)
    for b, beat, q, v in ((0, 2, 86, 50), (1, 0, 81, 46), (1, 2, 90, 44), (2, 0, 86, 46), (2, 2, 81, 44), (3, 2, 78, 48)):
        gz.add(at(b, beat), 2.5, q, v)
    gliss(gz, 3, 0, 62, 86, True, 0.25, 30, 60)
    # calm
    er.line(at(0), slid(uni('a1', 62, 84, 66, dur=2.0)), vel=70)
    xi.line(at(0), "A3/8 B3/8", vel=52)
    pads('pad_str', 'str_ens', 'calm', 1, 4, 48, 72, 3, 50)
    arps('harp', 'harp', 'calm', 2, 4, 50, 84, 0.5, 52)
    taiko('taiko_c', 2, 4, TAIKO_HEART, 38, 50, 'calm')
    for b in range(0, 4):
        wb.add(at(b), 0.2, 62, 40)
        wb.add(at(b, 2), 0.2, 60, 32)
    # int
    hn = P(s, 'lead_horn_i', 'horn_solo', 'int')
    hn.line(at(0), uni('a1', 40, 70, 52, dur=2.0), vel=70)
    hn.dyn([(at(0), 80), (at(2), 100), (at(4), 85)])
    cbd.add(at(0), 3, 38, 88)
    cbd.add(at(2), 2, 38, 60)
    cbd.add(at(3), 1, 38, 64)
    tm.roll(at(2), at(4), 38, 44, 96, 0.25)
    pads('pad_va', 'va', 'int', 0, 4, 48, 70, 3, 52)
    cbi = P(s, 'cb_i', 'cb', 'int')
    cbi.add(at(0), 12, 38, 70)
    cbi.add(at(3), 4, 35, 74)
    ei.line(at(3), slid("B4/1 A4/1 F#4/2"), vel=66)
    kit.add(at(4), 4, CRASH, 78)

    # ================================================================ WEI, bars 4-11: B aeolian, iron march (low brass in int, cello and bassoon in calm)
    # calm
    ce.line(at(4), wei('A1', 36, 81, 52), vel=72)
    ce.line(at(6), wei('A2', 36, 81, 52), vel=82)
    ce.dyn([(at(4), 80), (at(6), 105), (at(8), 85)])
    bs.line(at(6), wei('A2', 34, 75, 62), vel=60)
    v1c.line(at(8), wei('B', 55, 96, 74), vel=64)
    v1c.dyn([(at(8), 80), (at(10), 108), (at(12), 80)])
    pads('pad_str', 'str_ens', 'calm', 4, 12, 46, 70, 3, 46)
    pads('choir_ooh', 'choir_ooh', 'calm', 8, 12, 55, 74, 4, 52)
    walk('cb_pizz', 'cb_pizz', 'calm', 4, 12, 31, 50, 62, 'root5')
    taiko('taiko_c', 4, 12, TAIKO_HEART, 38, 50, 'calm')
    xi.line(at(10), "B4/2 A4/2 F#4/4", vel=46)
    arps('harp', 'harp', 'calm', 8, 12, 47, 79, 0.5, 40)
    for b in range(4, 12):
        wb.add(at(b), 0.2, 62, 42)
        wb.add(at(b, 1.5), 0.2, 60, 34)
        wb.add(at(b, 3), 0.2, 60, 34)
    # int
    tb.line(at(4), wei('A1', 40, 75, 50), vel=88)
    tb.line(at(6), wei('A2', 40, 75, 50), vel=100)
    hw.line(at(6), wei('A2', 34, 82, 62), vel=88)
    hb = P(s, 'lead_horn_b', 'horn_solo', 'int')
    hb.line(at(8), wei('B', 34, 82, 60), vel=90)
    v1.line(at(8), wei('B', 55, 100, 76), vel=84)
    v1.dyn([(at(8), 85), (at(10), 110), (at(12), 85)])
    walk('tuba', 'tuba', 'int', 4, 12, 28, 52, 92, 'root5')
    march(P(s, 'vc_march', 'vc_fast', 'int'), P(s, 'cb_march', 'cb_fast', 'int'), 4, 11, 82, 84)
    taiko('taiko', 4, 12, TAIKO_MARCH, 38, 92)
    taiko('tanggu', 8, 12, TANGGU_MARCH, 60, 62, inst='tanggu')
    tm.roll(at(7, 2), at(8), 38, 40, 100, 0.125)
    tm.roll(at(11, 1), at(12), 38, 40, 104, 0.125)
    for b, beat, d, v in ((6, 0, 1.5, 92), (7, 2, 2.0, 100), (8, 0, 2.0, 96)):
        ch = h.at(at(b, beat) + 0.01)
        for q in voicing(tri(ch), 4, 50, 70):
            br.add(at(b, beat), d, q, v)
    pads('choir_low', 'choir_low', 'int', 8, 12, 43, 62, 3, 66)
    pads('pad_va', 'va', 'int', 4, 12, 48, 70, 3, 46)
    kit.add(at(8), 4, CRASH, 92)
    fill('fill_tanggu', 8, 50, 100, 'int', 'tanggu', TOMS)
    fill('fill_taiko', 12, 60, 112)

    # ================================================================ SHU, bars 12-19: D major, the singing line (erhu), strings and horn
    # calm
    er.line(at(12), slid(shu('A1', 62, 96, 76)), vel=76)
    er.line(at(14), slid(shu('A2', 62, 96, 76)), vel=80)
    er.line(at(16), slid(shu('B', 62, 96, 78)), vel=88)
    er.dyn([(at(12), 85), (at(13, 2), 108), (at(14), 90), (at(15), 100), (at(16), 90), (at(18, 2), 112), (at(20), 80)])
    cdz = P(s, 'counter_dizi', 'dizi', 'calm')
    cdz.harmonize(er, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-18, t0=at(16), t1=at(20))
    v1c.line(at(16), shu('B', 55, 100, 72), vel=62)
    v1c.dyn([(at(16), 80), (at(18, 2), 108), (at(20), 80)])
    pads('pad_str', 'str_ens', 'calm', 12, 20, 46, 72, 3, 52)
    pads('choir_ooh', 'choir_ooh', 'calm', 16, 20, 55, 74, 4, 58)
    arps('harp', 'harp', 'calm', 12, 20, 50, 88, 0.5, 42)
    gliss(gz, 15, 0, 62, 90, True, 0.0625, 40, 80)
    gliss(gz, 19, 1.5, 74, 96, False, 0.0625, 70, 40)
    walk('cb_pizz', 'cb_pizz', 'calm', 12, 20, 31, 52, 58, 'long')
    taiko('taiko_c', 12, 20, 'X...............', 38, 46, 'calm')
    # int
    ei.line(at(12), slid(shu('A1', 62, 96, 76)), vel=82)
    ei.line(at(14), slid(shu('A2', 62, 96, 76)), vel=88)
    vcs = P(s, 'lead_vc_s', 'cello_solo', 'int')
    vcs.line(at(14), shu('A2', 36, 81, 58), vel=70)
    hs.line(at(16), shu('B', 34, 82, 62), vel=88)
    hs.dyn([(at(16), 85), (at(18, 2), 112), (at(20), 85)])
    v1.line(at(16), shu('B', 55, 100, 78), vel=80)
    v2 = P(s, 'vn2_i', 'vn2', 'int')
    v2.harmonize(v1, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8, t0=at(16), t1=at(20))
    ei.line(at(16), slid("D6/4 B5/1 A5/1 F#5/2 A5/2 G5/2 F#5/1 E5/1 D5/1 C#5/1"), vel=74)        # obbligato: moves where the horn holds
    ei.dyn([(at(16), 80), (at(18), 100), (at(20), 80)])
    pads('choir_aah', 'choir', 'int', 16, 20, 55, 74, 4, 62)
    pads('pad_va', 'va', 'int', 12, 20, 48, 70, 3, 50)
    walk('cb_leg', 'cb', 'int', 12, 20, 28, 52, 70, 'long')
    arps('harp_i', 'harp', 'int', 12, 20, 47, 91, 0.5, 44)
    taiko('taiko', 12, 20, TAIKO_HEART, 38, 70)
    taiko('tanggu', 16, 20, 'o...o...o...o.o.', 60, 56, inst='tanggu')
    tm.roll(at(15, 1), at(16), 38, 30, 84, 0.125)
    kit.add(at(12), 3, CRASH, 66)
    kit.add(at(16), 4, CRASH, 90)
    fill('fill_taiko', 20, 50, 108)

    # ================================================================ WU, bars 20-27: A mixolydian over an A pedal, the rippling syncopated line
    # calm
    gz_c.line(at(20), wu('A1', 62, 94, 78), vel=76)
    gz_c.line(at(22), wu('A2', 62, 94, 78), vel=78)
    gz_c.line(at(24), wu('B', 62, 94, 78), vel=82)
    dz.line(at(22), trills(wu('A2', 62, 96, 80)), vel=66)
    dz.line(at(24), trills(wu('B', 62, 96, 82)), vel=74)
    pp = P(s, 'pipa_c', 'pipa', 'calm')
    synco(pp, 20, 28, 55, 76, 60)
    arps('yangqin', 'yangqin', 'calm', 24, 28, 62, 88, 0.25, 38)
    pads('pad_str', 'str_ens', 'calm', 20, 28, 46, 72, 3, 50)
    pads('choir_ooh', 'choir_ooh', 'calm', 24, 28, 55, 74, 4, 52)
    xi.line(at(20), "A3/16", vel=40)
    for b in range(20, 28):
        wb.hits(at(b), TANGGU_332, 62, 0.25, 40)
    taiko('taiko_c', 20, 28, 'X.....x.........', 38, 48, 'calm')
    cpz = P(s, 'cb_pizz', 'cb_pizz', 'calm')
    for b in range(20, 28):
        cpz.hits(at(b), 'X..x..x.x.......', 33, 0.25, 52)
    pp.line(at(23, 2), "A4%/2", vel=58)
    pp.line(at(27, 2), "E5%/2", vel=60)
    gliss(gz, 23, 1.5, 62, 94, True, 0.0625, 40, 85)
    # int
    gz_i.line(at(20), wu('A1', 62, 94, 78), vel=84)
    gz_i.line(at(24), wu('B', 62, 94, 78), vel=88)
    dz_i.line(at(22), trills(wu('A2', 62, 96, 80)), vel=80)
    dz_i.line(at(24), trills(wu('B', 62, 96, 82)), vel=84)
    su.line(at(26), slid(' '.join(wu('B', 55, 91, 70).split()[-7:])), vel=88)               # last two bars of the B phrase, suona with slides
    synco(pi, 20, 24, 55, 79, 78)
    synco(pi, 24, 28, 55, 79, 80, offs=(0, 1.5, 3.0, 3.5))
    pi.line(at(23, 2), "A4%/2", vel=68)
    pi.run(at(27, 1), [n(x) for x in ('A4', 'B4', 'C#5', 'E5', 'F#5', 'A5', 'B5', 'C#6')], 0.125, 60, 100, 0.4)
    pi.line(at(27, 2.5), "E5%/1.5", vel=72)
    taiko('taiko', 20, 28, TAIKO_332, 38, 84)
    taiko('tanggu', 20, 28, TANGGU_332, 62, 66, inst='tanggu')
    walk('cb_pz', 'cb_pizz', 'int', 20, 28, 31, 50, 78, 'drive')
    pads('pad_va', 'va', 'int', 20, 28, 48, 70, 3, 52)
    pads('pad_vn2', 'vn2', 'int', 24, 28, 56, 78, 3, 56)
    pads('choir_aah', 'choir', 'int', 24, 28, 55, 74, 4, 60)
    vst = P(s, 'vn_stac', 'vn2_fast', 'int', gain=-2)
    for b in range(22, 28):
        for k in range(1, 8, 2):
            ch = h.at(at(b, k * 0.5) + 0.01)
            vst.add(at(b, k * 0.5), 0.3, ch.tones_in(62, 76)[(k // 2 + b) % 3], 58 + (8 if k % 4 == 1 else 0))
    arps('yangqin_i', 'yangqin', 'int', 24, 28, 62, 88, 0.25, 44)
    kit.add(at(20), 3, CRASH, 74)
    kit.add(at(24), 4, CRASH, 88)
    fill('fill_tanggu', 24, 50, 100, 'int', 'tanggu', TOMS)
    fill('fill_taiko', 28, 60, 115)
    tm.roll(at(26, 2), at(28), 38, 40, 110, 0.125)

    # ================================================================ CONFLICT, bars 28-35: the motifs fight.
    #   a (28-31): Wei's cell climbs B C# D E in the brass, Shu is inverted in the erhu, Wu's ripple runs underneath
    #   b (32-35): D minor mixture (Dm Bb Gm7), Shu becomes a lament, Wei's cell is stabbed in fifths, the dominant arrives
    cell_txt = ' '.join(f"{d}/1.5 {d}/.5 {d + 3}/1 r/1" for d in (1, 2, 3, 4))
    inv_a1 = invert(shu('A1', 62, 96, 80), DMAJ, 62, 96, 76)
    inv_a2 = invert(shu('A2', 62, 96, 80), DMAJ, 62, 96, 76)
    lam = fit('D', 'aeolian', S['A1'] + ' ' + S['A2'], 62, 96, 76)
    # calm
    ce.line(at(28), fit('B', 'aeolian', cell_txt, 36, 81, 52), vel=70)
    ce.dyn([(at(28), 80), (at(31), 108), (at(32), 80)])
    er.line(at(28), slid(inv_a1), vel=78)
    er.line(at(30), slid(inv_a2), vel=82)
    er.line(at(32), slid(lam), vel=86)
    er.dyn([(at(28), 80), (at(30), 100), (at(32), 88), (at(34), 112), (at(36), 90)])
    rp_c = P(s, 'orn_ripple_c', 'guzheng', 'calm', gain=-1)
    pc2 = P(s, 'orn_pipa_c', 'pipa', 'calm', gain=-1)
    for b in range(28, 35):
        ripple(rp_c if b % 2 == 0 else pc2, b, 62, 90, 54 + (b - 28) * 3)
    vt = P(s, 'vn_trem_c', 'vn_trem', 'calm')
    for t0, t1, ch in seg(28, 36):
        vt.pad(t0, t1 - t0, tri(ch), 55, 76, 3, vel=50)
    vt.dyn([(at(28), 50), (at(36), 100)])
    pads('pad_str', 'str_ens', 'calm', 28, 36, 46, 70, 3, 56)
    pads('choir_ooh', 'choir_ooh', 'calm', 32, 36, 55, 72, 4, 60)
    taiko('taiko_c', 28, 36, 'X..x....X.......', 38, 52, 'calm')
    walk('cb_pizz', 'cb_pizz', 'calm', 28, 36, 31, 52, 64, 'root5')
    # int
    tb.line(at(28), fit('B', 'aeolian', cell_txt, 40, 75, 52), vel=100)
    hw.line(at(28), fit('B', 'aeolian', cell_txt, 34, 82, 64), vel=92)
    ei.line(at(28), slid(inv_a1), vel=88)
    ei.line(at(30), slid(inv_a2), vel=90)
    ei.line(at(32), slid(lam), vel=96)
    ei.dyn([(at(28), 85), (at(30), 105), (at(32), 95), (at(34), 118), (at(36), 100)])
    for b in range(32, 35):                                     # Wei's cell in fifths on each chord root: stabs on the offbeats
        ch = h.at(at(b) + 0.01)
        r = ch.root_in(46, 62)[0]
        for off, d, q in ((0, 0.75, r), (0.75, 0.25, r), (1.0, 0.5, r + 7), (2.0, 0.75, r), (2.75, 0.25, r), (3.0, 0.5, r + 7)):
            tb.add(at(b, off), d, q, 98)
            hw.add(at(b, off), d, q + 12, 90)
    tb.add(at(35), 3.0, 45, 100)
    tb.add(at(35, 3), 0.5, 45, 90)
    rp_a = P(s, 'orn_vn1_fast', 'vn1_fast', 'int')
    pc3 = P(s, 'orn_pipa_i', 'pipa', 'int')
    for b in range(28, 35):
        ripple(rp_a, b, 64, 92, 74 + (b - 28) * 2)
        if b % 2 == 1:
            ripple(pc3, b, 62, 86, 80)
    walk('tuba', 'tuba', 'int', 28, 36, 28, 52, 94, 'drive')
    taiko('taiko', 28, 36, 'X..x..x.X..x.x..', 38, 92)
    taiko('tanggu', 28, 36, TANGGU_16, 60, 64, inst='tanggu')
    pads('pad_va', 'va', 'int', 28, 36, 48, 72, 3, 60)
    pads('pad_vn2', 'vn2', 'int', 32, 36, 55, 76, 3, 62)
    pads('choir_aah', 'choir', 'int', 32, 36, 55, 72, 4, 68)
    for q in (50, 57, 62, 65):
        br.add(at(32), 1.5, q, 100)
    kit.add(at(28), 3, CRASH, 90)
    kit.add(at(32), 3, CRASH, 100)
    fill('fill_taiko', 32, 70, 116)
    tm.roll(at(34, 2), at(36), 33, 50, 118, 0.125)

    # ================================================================ BUILD, bars 36-39: stretto of the three cells over the A pedal, then the general pause (beat 3 of bar 39)
    wc = "1/1.5 1/.5 4/1 r/1"                                   # Wei's cell
    shc = "5,/1 1/1.5 2/.5 3/1"                                 # Shu's cell
    rip = "5/.25 6/.25 5/.25 3/.25"                             # Wu's ripple
    rip_up = "5/.25 6/.25 5/.25 3/.25 5/.25 6/.25 5/.25 3/.25 5/.25 6/.25 5/.25 3/.25 5/.25 6/.25 7/.25 1'/.25"
    # calm
    ce.line(at(36), fit('A', 'mixolydian', wc, 36, 81, 52), vel=80)
    er.line(at(37), slid(fit('D', 'ionian', shc, 62, 96, 76)), vel=88)
    gz_c.line(at(38), fit('A', 'mixolydian', rip_up, 62, 96, 78), vel=76)
    ce.line(at(39), fit('A', 'mixolydian', wc, 36, 81, 52), vel=90)
    er.line(at(39), slid(fit('D', 'ionian', shc, 62, 96, 80, dur=0.5)), vel=96)
    gz_c.line(at(39), fit('A', 'mixolydian', ' '.join([rip] * 2), 62, 96, 80), vel=88)
    tkc.roll(at(37, 2), GP, 38, 40, 100, 0.25)
    walk('cb_pizz', 'cb_pizz', 'calm', 36, 40, 31, 52, 66, 'root5', t_end=GP)
    pads('pad_str', 'str_ens', 'calm', 36, 40, 46, 72, 3, 62, t_end=GP)
    for t0, t1, ch in seg(36, 40):
        if t0 < GP:
            vt.pad(t0, min(t1, GP) - t0, tri(ch), 55, 76, 3, vel=70)
    vt.dyn([(at(36), 100), (GP, 122), (GP + 0.1, 0)])
    pads('choir_ooh', 'choir_ooh', 'calm', 36, 40, 55, 74, 4, 62, t_end=GP)
    # int
    tb.line(at(36), fit('A', 'mixolydian', wc, 40, 75, 50), vel=104)
    hw.line(at(37), fit('D', 'ionian', shc, 34, 82, 62), vel=100)
    for k in range(4):
        rp_a.line(at(38, k), fit('A', 'mixolydian', rip, 64, 92, 78), vel=84 + k * 4)
    tb.line(at(39), fit('A', 'mixolydian', wc, 40, 75, 50), vel=110)
    ei.line(at(39), slid(fit('D', 'ionian', shc, 62, 96, 80, dur=0.5)), vel=104)
    for k in range(2):
        rp_a.line(at(39, k), fit('A', 'mixolydian', rip, 64, 92, 78), vel=104 + k * 6)
    kmt = P(s, 'snare_roll', 'kit_march', 'int', gain=2)
    kmt.roll(at(36), GP, 55, 40, 118, 0.25)
    tm.roll(at(36), GP, 33, 40, 120, 0.125)
    tg = P(s, 'tanggu', 'tanggu', 'int')
    tg.roll(at(37), GP, 62, 50, 110, 0.25)
    walk('tuba', 'tuba', 'int', 36, 40, 28, 52, 96, 'drive', t_end=GP)
    for b in (36, 37, 38):
        P(s, 'taiko', 'taiko', 'int').hits(at(b), 'X.x.X.x.X.x.X.x.', 38, 0.25, 90)
    P(s, 'taiko', 'taiko', 'int').hits(at(39), 'X.x.X.x.X.......', 38, 0.25, 96)
    rv.add(at(36), GP - at(36), 60, 100)
    pads('pad_va', 'va', 'int', 36, 40, 48, 72, 3, 66, t_end=GP)
    pads('pad_vn2', 'vn2', 'int', 36, 40, 55, 80, 3, 70, t_end=GP)
    pads('choir_aah', 'choir', 'int', 36, 40, 55, 74, 4, 74, t_end=GP)
    arps('harp_i', 'harp', 'int', 36, 40, 55, 96, 0.25, 60, t_end=GP)
    # the pause: one hit of the whole orchestra on beat 3 of bar 39 (an open A chord: the dominant), then air
    oh = P(s, 'orch_hit', 'orch_hit', 'int')
    for q in (45, 52, 57, 61, 64, 69, 73):
        oh.add(GP, 0.7, q, 122)
    kit.add(GP, 2.0, CRASH, 122)
    cbd.add(GP, 1.0, 38, 120)
    bell.add(GP, 4.0, 69, 82)
    bell.add(GP, 4.0, 76, 80)
    gz.add(GP, 2.0, 86, 60)
    tkc.add(GP, 1.0, 38, 100)

    # ================================================================ UNION, bars 40-47: all three motifs at once in D major, with the choir
    #   Wei (bass, B aeolian)  Shu (middle, D ionian)  Wu (top, A mixolydian) -- the same notes, three rhythms
    # calm: cello + bassoon / erhu + violins / guzheng + dizi
    for b, ph in ((40, 'A1'), (42, 'A2'), (44, 'B')):
        ce.line(at(b), wei(ph, 36, 81, 52), vel=88 + (b - 40) // 2)
        er.line(at(b), slid(shu(ph, 62, 96, 74 if ph != 'B' else 78)), vel=92 + (b - 40) // 2 * 2)
        v1c.line(at(b), shu(ph, 55, 100, 74 if ph != 'B' else 78), vel=80 + (b - 40) // 2 * 2)
        gz_c.line(at(b), wu(ph, 62, 96, 84), vel=88 + (b - 40) // 2)
        dz.line(at(b), trills(wu(ph, 62, 96, 88)) if ph != 'A1' else wu(ph, 62, 96, 88), vel=74 + (b - 40) // 2 * 2)
    bs.line(at(40), wei('A1', 34, 75, 40), vel=80)
    bs.line(at(42), wei('A2', 34, 75, 40), vel=84)
    er.dyn([(at(40), 100), (at(43), 112), (at(44), 105), (at(46, 2), 118), (at(48), 95)])
    pads('pad_str', 'str_ens', 'calm', 40, 48, 44, 70, 4, 66)
    pads('choir_ooh', 'choir_ooh', 'calm', 40, 48, 55, 76, 4, 66)
    pads('choir_low_c', 'choir_low', 'calm', 40, 48, 43, 62, 3, 56)
    walk('cb_pizz', 'cb_pizz', 'calm', 40, 48, 31, 52, 70, 'root5')
    taiko('taiko_c', 40, 48, TAIKO_EPIC, 38, 58, 'calm')
    arps('harp', 'harp', 'calm', 40, 48, 50, 96, 0.25, 48)
    # int: trombone + tuba + horn / erhu + violins + horn / guzheng + dizi + piccolo + pipa
    tuba = P(s, 'lead_tuba', 'tuba', 'int')
    pc_ = P(s, 'pic', 'piccolo', 'int')
    for b, ph in ((40, 'A1'), (42, 'A2'), (44, 'B')):
        k = (b - 40) // 2
        tb.line(at(b), wei(ph, 40, 75, 50 if ph != 'B' else 54), vel=104 + k)
        tuba.line(at(b), wei(ph, 26, 58, 38 if ph != 'B' else 42), vel=100)
        if ph != 'B':
            hw.line(at(b), wei(ph, 34, 82, 52), vel=96 + k)
        ei.line(at(b), slid(shu(ph, 62, 96, 74 if ph != 'B' else 78)), vel=96 + 4 * k)
        v1.line(at(b), shu(ph, 55, 100, 74 if ph != 'B' else 78), vel=96 + 3 * k)
        hs.line(at(b), shu(ph, 34, 82, 58 if ph != 'B' else 62), vel=92 + 3 * k)
        gz_i.line(at(b), wu(ph, 62, 96, 84), vel=96 + 2 * k)
        dz_i.line(at(b), trills(wu(ph, 62, 96, 88)) if ph != 'A1' else wu(ph, 62, 96, 88), vel=86 + 4 * k)
    pc_.line(at(44), wu('B', 74, 108, 90), vel=72)
    ei.dyn([(at(40), 105), (at(43), 118), (at(44), 108), (at(46, 2), 124), (at(48), 100)])
    arps('pipa_u', 'pipa', 'int', 40, 48, 57, 81, 0.25, 62)
    pads('pad_va', 'va', 'int', 40, 48, 48, 72, 3, 66)
    pads('pad_vn2', 'vn2', 'int', 40, 48, 55, 80, 3, 70)
    pads('choir_aah', 'choir', 'int', 40, 48, 55, 76, 4, 78)
    pads('choir_low', 'choir_low', 'int', 40, 48, 43, 62, 3, 72)
    pads('horn_pad', 'horn', 'int', 40, 48, 46, 70, 3, 78)
    for b in range(40, 48, 2):
        for q in voicing(tri(h.at(at(b) + 0.01)), 4, 50, 74):
            br.add(at(b), 1.0, q, 100)
    walk('cb_leg', 'cb', 'int', 40, 48, 28, 52, 86, 'root5')
    taiko('taiko', 40, 48, TAIKO_EPIC, 38, 100)
    taiko('tanggu', 40, 48, TANGGU_16, 62, 70, inst='tanggu')
    for b in range(40, 48):
        tm.hits(at(b), 'X.......X.......', 38, 0.25, 90)
    for b, d, v in ((40, 4, 118), (44, 4, 108)):
        kit.add(at(b), d, CRASH, v)
    kit.add(at(46, 2), 3, CRASH, 112)
    for b, beat, d, v in ((40, 0, 2, 110), (44, 0, 2, 100), (46, 2, 2, 100)):
        cbd.add(at(b, beat), d, 38, v)
    fill('fill_taiko', 44, 60, 108)
    fill('fill_taiko', 48, 70, 120)
    fill('fill_tanggu', 48, 70, 120, 'int', 'tanggu', TOMS)
    tm.roll(at(47, 1), at(48), 38, 50, 120, 0.125)
    rv.add(at(46), 8.0, 62, 96)
    su.line(at(46), slid(fit('A', 'mixolydian', "1'/.5 2'/.5 3'/1 5'/2 3'/1 2'/.5 1'/.5 6/2", 55, 91, 76)), vel=96)

    # ================================================================ LIFT, bars 48-55: E major. UNITY whole, over Wei in augmentation and Wu in diminution
    ECHO = (4, 6, 9, 11, 1)                                     # pitch classes of E major that may trill upward by a whole tone
    eu_c = P(s, 'lead_erhu_u', 'erhu', 'calm')
    vu_c = P(s, 'lead_vn1_u', 'vn1', 'calm')
    ch_u = P(s, 'lead_choir_u', 'choir_ooh', 'calm')
    for k, ph in enumerate(('a1', 'a2', 'b1', 'b2')):
        b = 48 + 2 * k
        eu_c.line(at(b), slid(uni(ph, 62, 96, 76, tonic='E')), vel=90 + 3 * k)
        vu_c.line(at(b), uni(ph, 55, 100, 76, tonic='E'), vel=84 + 3 * k)
        ch_u.line(at(b), uni(ph, 55, 84, 68, tonic='E'), vel=70)
    eu_c.dyn([(at(48), 92), (at(51), 110), (at(52), 100), (at(54), 118), (at(56), 90)])
    # Wei augmented in the bass (C# aeolian): A1 over bars 48-51, A2 over 52-55
    ce.line(at(48), wei('A1', 36, 81, 50, tonic='C#', dur=2.0), vel=86)
    ce.line(at(52), wei('A2', 36, 81, 50, tonic='C#', dur=2.0), vel=88)
    # Wu in diminution (one bar per A phrase, two bars per B phrase): A1 A2 A1 A2 B B
    flu = P(s, 'flute', 'flute', 'int')
    for nm_, p_, v_ in (('gz', gz_c, 84), ('dz', dz, 72), ('gzi', gz_i, 94), ('dzi', dz_i, 86), ('fl', flu, 76)):
        for ph, b in zip(('A1', 'A2', 'A1', 'A2', 'B', 'B'), (48, 49, 50, 51, 52, 54)):
            txt = wu(ph, 64 if nm_ == 'fl' else 62, 96, 88 if nm_ == 'fl' else 86, tonic='B', dur=0.5)
            p_.line(at(b), trills(txt, 0.5, ECHO) if nm_.startswith('dz') else txt, vel=v_)
    pads('pad_str', 'str_ens', 'calm', 48, 56, 44, 72, 4, 70)
    pads('choir_low_c', 'choir_low', 'calm', 48, 56, 43, 62, 3, 60)
    walk('cb_pizz', 'cb_pizz', 'calm', 48, 56, 31, 52, 70, 'root5')
    taiko('taiko_c', 48, 56, TAIKO_LIFT, 38, 54, 'calm')
    arps('harp', 'harp', 'calm', 48, 56, 52, 100, 0.25, 50)
    # int
    tr = P(s, 'lead_trumpet', 'trumpet', 'int')
    hu = P(s, 'lead_horn_u', 'horn_solo', 'int')
    eu = P(s, 'lead_erhu_u_i', 'erhu', 'int')
    vu = P(s, 'lead_vn1_u_i', 'vn1', 'int')
    cu = P(s, 'lead_choir_u_i', 'choir', 'int')
    vcl = P(s, 'vc_low', 'vc', 'int')
    for k, ph in enumerate(('a1', 'a2', 'b1', 'b2')):
        b = 48 + 2 * k
        tr.line(at(b), uni(ph, 55, 88, 72, tonic='E'), vel=92 + 3 * k)
        hu.line(at(b), uni(ph, 34, 82, 62, tonic='E'), vel=90 + 3 * k)
        eu.line(at(b), slid(uni(ph, 62, 96, 76, tonic='E')), vel=88 + 3 * k)
        vu.line(at(b), uni(ph, 55, 100, 82, tonic='E'), vel=92 + 3 * k)
        cu.line(at(b), uni(ph, 55, 84, 68, tonic='E'), vel=84 + 3 * k)
    tr.dyn([(at(48), 100), (at(51), 116), (at(52), 106), (at(54), 125), (at(56), 95)])
    for b, ph in ((48, 'A1'), (52, 'A2')):
        tuba.line(at(b), wei(ph, 26, 58, 38, tonic='C#', dur=2.0), vel=104)
        tb.line(at(b), wei(ph, 40, 75, 52, tonic='C#', dur=2.0), vel=100)
        vcl.line(at(b), wei(ph, 36, 81, 50, tonic='C#', dur=2.0), vel=90)
    arps('pipa_u', 'pipa', 'int', 48, 56, 57, 83, 0.25, 70)
    # horns answer in a canon at two beats, snapped to the chords (a counter-melody with its own rhythm)
    tmp = Part(s, 'tmp_canon', 'horn')
    for k, ph in enumerate(('a1', 'a2', 'b1', 'b2')):
        tmp.line(at(48 + 2 * k, 2), uni(ph, 46, 78, 60, tonic='E'), vel=84)
    cn = P(s, 'counter_horn', 'horn', 'int')
    cn.harmonize(tmp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-4, t0=at(48), t1=at(56))
    pads('pad_va', 'va', 'int', 48, 56, 48, 72, 3, 70)
    pads('pad_vn2', 'vn2', 'int', 48, 56, 56, 82, 3, 72)
    pads('choir_aah', 'choir', 'int', 48, 56, 55, 76, 4, 72)
    pads('choir_low', 'choir_low', 'int', 48, 56, 43, 62, 3, 70)
    for b in range(48, 56, 2):
        for q in voicing(tri(h.at(at(b) + 0.01)), 4, 52, 76):
            br.add(at(b), 1.0, q, 98)
    walk('cb_leg', 'cb', 'int', 48, 56, 28, 52, 88, 'root5')
    taiko('taiko', 48, 56, TAIKO_LIFT, 38, 102)
    taiko('tanggu', 48, 56, TANGGU_332, 62, 70, inst='tanggu')
    for b in range(48, 56):
        tm.hits(at(b), 'X.......X..X....', 40, 0.25, 90)
    kit.add(at(48), 4, CRASH, 118)
    kit.add(at(52), 4, CRASH, 110)
    kit.add(at(54), 2, 59, 100)
    cbd.add(at(48), 2, 40, 110)
    cbd.add(at(52), 2, 40, 100)
    rv.add(at(53), 6.0, 62, 90)
    fill('fill_taiko', 52, 60, 112)
    fill('fill_tanggu', 52, 60, 112, 'int', 'tanggu', TOMS)
    bell.add(at(51, 2), 4, 71, 70)

    # ================================================================ CODA, bars 56-59: E falls to D, UNITY's head is an echo, the turnaround stands on A
    # (the high E of the lift rings until bar 56 beat 2, then falls to D)
    # calm
    er.line(at(56, 2), slid(fit('D', 'ionian', "1'/2", 62, 96, 74)), vel=60)
    er.line(at(57), slid(uni('a1', 62, 96, 72)), vel=50)
    er.line(at(59), slid(fit('D', 'ionian', "5/.5 6/.5 5/.5 3/.5 2/2", 62, 96, 72)), vel=46)
    xi.line(at(56), "D4/8 B3/8", vel=42)
    arps('harp', 'harp', 'calm', 56, 60, 50, 88, 0.5, 38)
    pads('pad_str', 'str_ens', 'calm', 56, 60, 46, 72, 3, 44)
    pads('choir_ooh', 'choir_ooh', 'calm', 56, 60, 55, 74, 4, 46)
    ce.line(at(57), fit('B', 'aeolian', "1/4", 36, 81, 52), vel=50)
    taiko('taiko_c', 56, 60, TAIKO_HEART, 38, 40, 'calm')
    for b in range(56, 60):
        wb.add(at(b), 0.2, 62, 36)
        wb.add(at(b, 2), 0.2, 60, 30)
    gliss(gz, 59, 1, 62, 96, False, 0.125, 55, 28, 2)
    # int
    hu.line(at(56, 2), fit('D', 'ionian', "1'/2", 34, 82, 64), vel=74)
    hu.line(at(57), uni('a1', 34, 82, 60), vel=62)
    hu.line(at(59), fit('D', 'ionian', "5/.5 6/.5 5/.5 3/.5 2/2", 34, 82, 60), vel=56)
    pads('pad_va', 'va', 'int', 56, 60, 48, 70, 3, 50)
    pads('pad_vn2', 'vn2', 'int', 56, 60, 56, 78, 3, 48)
    pads('choir_aah', 'choir', 'int', 56, 60, 55, 74, 4, 52)
    walk('cb_leg', 'cb', 'int', 56, 60, 28, 50, 70, 'long')
    walk('tuba', 'tuba', 'int', 56, 60, 28, 46, 70, 'long')
    for b in range(56, 60):
        tm.hits(at(b), TAIKO_HEART, 38, 0.25, 60 - (b - 56) * 4)
    tm.add(at(59, 2), 2.0, 33, 56)
    arps('harp_i', 'harp', 'int', 56, 60, 50, 91, 0.5, 40)
    cbd.add(at(56), 3, 38, 80)
    kit.add(at(56), 4, CRASH, 74)

    for b0, b1, te in ((0, 4, None), (4, 12, None), (12, 20, None), (20, 28, None), (28, 36, None), (36, 40, GP), (40, 48, None), (48, 56, None), (56, 60, None)):
        walk('cb_leg_c', 'cb', 'calm', b0, b1, 28, 50, 66, 'long', t_end=te)          # a legato bass line under the whole calm layer
    for nm, g in GAINS.items():
        s.parts[nm].gain += g

    # ---------------------------------------------------------------- vibrato for the mono solo voices
    for nm in ('lead_erhu', 'lead_erhu_i', 'lead_erhu_u', 'lead_erhu_u_i'):
        s.parts[nm].auto_vib(1.0, 70)
    for nm in ('lead_horn_i', 'lead_cello', 'counter_xiao'):
        s.parts[nm].auto_vib(1.5, 48)

    # ---------------------------------------------------------------- dynamics: quiet bell, march, bloom, storm, pause, union, lift, release
    s.set_macro('calm', [(0, .76), (3.5, .78), (4, .76), (8, .76), (12, .76), (16, .8), (20, .78), (24, .82), (28, .8), (32, .86), (36, .86),
                         (39, .94), (40, .96), (44, .98), (48, 1.0), (52, 1.0), (55.5, .92), (56, .68), (59, .62), (60, .62)])
    s.set_macro('int', [(0, .84), (3, .86), (4, .84), (8, .84), (12, .76), (16, .84), (20, .82), (24, .88), (28, .88), (32, .92), (36, .92),
                        (39, 1.0), (40, .98), (44, 1.0), (48, 1.0), (54, 1.0), (55.8, .94), (56, .64), (59, .58), (60, .58)])
    s.notes['form'] = ("bell 0-3 (UNITY head in augmentation: erhu/horn over a D pedal, tempo 60->72) | wei 4-11 (B aeolian: A1 A2 in low brass / cello, B answer in horns + violins) | "
                       "shu 12-19 (D major: erhu A1 A2, B in horn + violins, erhu obbligato) | wu 20-27 (A pedal, mixolydian: guzheng, dizi, suona, pipa 3+3+2) | "
                       "conflict 28-35 (Wei's cell climbs in B minor, Shu inverted, then D minor mixture with Shu as lament, Wu ripple everywhere) | "
                       "build 36-39 (stretto of the three cells over an A pedal, general pause on beat 3 of bar 39) | "
                       "union 40-47 (Wei bass + Shu middle + Wu top in counterpoint, choir) | lift 48-55 (E major: UNITY whole, Wei in augmentation, Wu in diminution) | "
                       "coda 56-59 (E falls to D, UNITY head echoed, turnaround on A7sus4 into the bell).")
    s.notes['development'] = ("sequence (Wei cell on B C# D E, bars 28-31); inversion (Shu A1 A2, bars 28-31); mode mixture (Dm Bb Gm7, bars 32-35, Shu as D minor lament); "
                              "fragmentation + stretto (cells, bars 36-39); augmentation (UNITY in the intro, Wei in the lift); diminution (Wu in the lift); "
                              "counterpoint of three motifs (bars 40-47); countermelody (erhu obbligato 16-19, canon at two beats in the horns 48-55); "
                              "modulation D -> E for the final statement, back to D by a whole-tone fall in the coda; deceptive moves (A7 -> Dm at 31-32, A7sus4 -> Bm9 at 39-40); "
                              "pedals (D, A, B), sus and slash chords.")
    return s

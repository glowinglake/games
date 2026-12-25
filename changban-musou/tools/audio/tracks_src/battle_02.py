"""battle_02  hulao_gate (190): the fortress gate, three brothers against the invincible Lu Bu.  C aeolian (C# aeolian for the last climax statement), 4/4 with a 12/8 gallop, 88-100 bpm.
Themes (original except the Shu motif of motifs.py):
  LB  the Lu Bu theme (8 bars): stomping minor seconds and tritones on C (C-Db, F#-G), low brass + men's choir + tuba; LB12 = the same theme compressed into 12/8 (gallop)
  B   the brothers' oath (8 bars): noble minor-key line (horn, violins, erhu), contrast to LB
  SHU the kingdom motif in minor: gate cell (xiao/horn), A1/A2 on erhu (lament), suona call (duel), augmented on erhu (bridge), cell climbing (build), A1/A2 vs LB (climax)
Form: gate 8 | lubu 8 | lament 12 | duel 8 | gallop 8 (12/8) | bridge 8 | build 4 | climax 16 (C aeolian 8 + C# aeolian 8) | coda 8 = 80 bars."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

SH = motifs.SHU
_TT = re.compile(r"^([~^]*)([b#]?)([1-7])([',]*)([t%.>]*)(?:/([0-9.]+))?(?:@(\d+))?$")


class Th:
    """A theme in scale-degree steps (heptatonic). Development operations return new themes: tr (sequence), inv, aug, dim, rev, sl, cat."""
    def __init__(self, text='', items=None):
        self.it = [list(x) for x in items] if items is not None else []
        for tok in text.split():
            if tok == '|':
                continue
            nm, _, dd = tok.partition('/')
            if nm[0] == 'r':
                self.it.append(['r', 0, 0, float(dd or 1), '', '', None])
            elif nm[0] == '-':
                self.it[-1][3] += float(dd or 1)
            else:
                pre, acc, dg, octs, mods, dur, vel = _TT.match(tok).groups()
                self.it.append(['n', int(dg) - 1 + 7 * (octs.count("'") - octs.count(',')), {'': 0, 'b': -1, '#': 1}[acc],
                                float(dur or 1), mods, pre, vel])

    def _new(self, f):
        return Th(items=[f(list(x)) for x in self.it])

    def dur(self):
        return sum(x[3] for x in self.it)

    def tr(self, k):                       # diatonic sequence by k steps
        return self._new(lambda x: [x[0], x[1] + k if x[0] == 'n' else 0] + x[2:])

    def inv(self, axis=0):                 # diatonic inversion around scale step `axis`
        return self._new(lambda x: [x[0], 2 * axis - x[1] if x[0] == 'n' else 0, 0] + x[3:])

    def aug(self, f=2.0):
        return self._new(lambda x: x[:3] + [x[3] * f] + x[4:])

    def dim(self, f=2.0):
        return self.aug(1.0 / f)

    def rev(self):
        return Th(items=self.it[::-1])

    def sl(self, i, j=None):               # fragment: items i..j
        return Th(items=self.it[i:j])

    def __add__(self, o):
        return Th(items=self.it + o.it)

    def mod(self, mods='', pre=''):
        return self._new(lambda x: x[:4] + [mods, pre] + x[6:] if x[0] == 'n' else x)

    def orn(self, slide_min=1.0):          # erhu portamento on long notes reached by step or small leap
        out, prev = [], None
        for x in self.it:
            x = list(x)
            if x[0] == 'n' and prev is not None and x[3] >= slide_min and abs(x[1] - prev) <= 2 and x[1] != prev and '~' not in x[5]:
                x[5] += '~'
            prev = x[1] if x[0] == 'n' else None
            out.append(x)
        return Th(items=out)

    def gr(self, *idx):                    # grace note (upper neighbour) in front of notes number idx
        out = []
        for i, x in enumerate(self.it):
            x = list(x)
            if i in idx and x[0] == 'n':
                x[5] += '^'
            out.append(x)
        return Th(items=out)

    def sm(self, idx, mods='', pre=''):    # set modifiers (t trill, % tremolo, > accent) / prefix (~ slide) on notes number idx
        out = []
        for i, x in enumerate(self.it):
            x = list(x)
            if i in idx and x[0] == 'n':
                x[4] += mods
                x[5] += pre
            out.append(x)
        return Th(items=out)

    def text(self, sc, steps=0, o=0):
        out = []
        for k, idx, alt, d, mods, pre, vel in self.it:
            if k == 'r':
                out.append(f'r/{d:g}')
                continue
            p = sc.pitch(idx + steps + 7 * o, alt)
            if '^' in pre:
                out.append('^' + name_of(sc.pitch(idx + steps + 7 * o + 1)))
                pre = pre.replace('^', '')
            out.append(f"{pre}{name_of(p)}{mods}/{d:g}" + (f"@{vel}" if vel else ''))
        return ' '.join(out)


def dsum(text):
    t = 0.0
    for tok in text.split():
        if tok == '|' or tok.startswith('^'):
            continue
        t += float(tok.split('/')[1].split('@')[0]) if '/' in tok else 1.0
    return t



# ------------------------------------------------------------------ themes (scale degrees of C aeolian; b2 = Db, #4 = F#)
LB = Th("1/1.5 b2/.5 1/1 r/1 | #4/1.5 5/.5 #4/1 r/1 | 1/.5 b2/.5 1/.5 b2/.5 5/2 | #4/1 4/1 3/1 b2/1 | "
        "5/1.5 6/.5 5/1 r/1 | b2'/1.5 1'/.5 b2'/1 r/1 | 5/.5 6/.5 5/.5 6/.5 b2'/2 | 1'/1 7/1 6/1 5/1")
LB12 = Th("1/1.5 b2/.5 1/1 #4/1.5 5/.5 #4/1 | 1/.5 b2/.5 1/.5 b2/.5 5/2 #4/.5 4/.5 3/.5 b2/.5 | "
          "5/1.5 6/.5 5/1 b2'/1.5 1'/.5 b2'/1 | 5/.5 6/.5 5/.5 6/.5 b2'/2 1'/.5 7/.5 6/.5 5/.5")
B_TH = Th("3/2 5/1 6/1 | 7/3 5/1 | 1'/2 7/1 6/1 | 5/4 | 1'/2 3'/1 2'/1 | 1'/3 7/1 | 6/2 5/1 4/1 | 5/4")
CELL = Th(SH['cell'])
A1 = Th(SH['A1'])
A2 = Th(SH['A2'])
OFF = {'1': 0, '2': 2, '4': 5, '5': 7, '6': 9, '8': 12, '9': 14, 'o': -12, 'u': 19, 'f': -5, 'w': 10, 'm': 1, 't': 6}
TK1 = 'X.......X..x....'
TG2 = 'xoxxxoxxxoxxxoxx'
OA, OB = '1.1.m.1.1.1.m.1.', '1.1.1.1.m.1.1.t.'          # low brass ostinato: root with the minor second / the tritone
RA, RB, RG = '1.1.1.m.1.1.1.t.', '1..1..1.m..1..1.', '1.11.11.1.11.11.'
GM12, BG = '111111111111', '1.11.11.11.1'               # 12/8 palm mute / gallop bass (3 eighths per pulse)


def build():
    s = Score('battle_02', 'C aeolian', 88, title='Hulao Gate: the invincible Lu Bu', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'shu', 2, True, 8.0, 'cathedral', -9.0
    s.set_meters([4.0] * 36 + [6.0] * 8 + [4.0] * 36)           # bars 36-43 are 12/8 (6 quarter units)
    for nm, nb in [('gate', 8), ('lubu', 8), ('lament', 12), ('duel', 8), ('gallop', 8), ('bridge', 8), ('build', 4), ('climax', 16), ('coda', 8)]:
        s.section(nm, nb)
    h = s.harmony
    st = lambda c1, c2: [(0, c1), (3, c2)]
    chords = (['C5', 'C5', 'Db/C', 'C5', 'Fm/C', 'C5', 'Db/C', 'G7sus4'] +                                         # gate 0-7: C pedal, bII colour
              ['C5', 'F#dim/C', 'C5', 'F#dim/C', 'C5', 'Db/C', 'C5', 'G7sus4'] +                                   # lubu 8-15 (tritone chord under LB)
              ['Cm', 'C5', 'Fm', 'Cm/G'] + [[(0, 'Cm'), (3, 'Ab')], 'Bb', [(0, 'Cm'), (3, 'Ab')], 'Cm/G',
                                              [(0, 'Cm'), (3, 'G')], 'Fm', [(0, 'Fm'), (2, 'Cm')], 'Cm/G'] +        # lament 16-27: Shu A1/A2, then B
              ['C5', 'Db/C', 'C5', 'F#dim/C', 'Fm', 'Ab', 'G', 'G7sus4'] +                                         # duel 28-35
              [st('C5', 'Db/C'), st('C5', 'F#dim/C'), st('Cm', 'Ab'), st('Fm', 'G'), st('C5', 'Db/C'), st('Fm', 'F#dim/C'),
               st('Ab', 'Bb'), st('G7sus4', 'G')] +                                                                # gallop 36-43 (12/8)
              ['C5', 'C5', 'Cm', 'C5', 'Fm', 'Fm', 'Cm/G', 'G7sus4'] +                                             # bridge 44-51
              ['Gsus4', 'G7sus4', 'Gsus4', 'G7sus4'] +                                                             # build 52-55: dominant pedal
              ['C5', 'F#dim/C', 'C5', 'F#dim/C', 'Fm/C', 'Db/C', 'Cm', 'G7sus4'] +                                 # climax 56-63 C aeolian
              ['C#5', 'Gdim/C#', 'C#5', 'Gdim/C#', 'F#m/C#', 'D/C#', 'C#m', 'G#7sus4'] +                           # climax 64-71 C# aeolian (up a minor second)
              ['Ab', 'Cm/G', 'Fm', 'Cm/G', 'C5', 'C5', 'Db/C', 'G7sus4'])                                          # coda 72-79 (Ab = G# of the climax)
    assert len(chords) == s.total_bars, len(chords)
    h.add(0, chords)
    sc, sk = Scale('C', 'aeolian', 4), Scale('C#', 'aeolian', 4)
    P = s.part
    at = s.at
    T = s.tempo
    T.ramp(at(6), at(8), 88, 92); T.set(at(8), 92)
    T.ramp(at(14), at(16), 92, 84); T.set(at(16), 84)
    T.ramp(at(28), at(36), 84, 92); T.set(at(36), 138)                    # 12/8: the dotted quarter of the gallop = the quarter of the duel (92 x 1.5)
    T.set(at(44), 72)
    T.ramp(at(50), at(56), 72, 100); T.set(at(56), 96)
    T.ramp(at(64), at(72), 96, 102); T.set(at(72), 90)
    T.ramp(at(72), at(78), 90, 76); T.ramp(at(78), at(80), 76, 88)
    s.set_macro('int', [(0, .60), (6, .70), (8, .86), (15, .90), (16, .62), (27, .74), (28, .92), (35, .96), (36, .98), (43, .98), (44, .62), (51, .70),
                        (52, .80), (55, 1.0), (56, 1.0), (71, 1.0), (72, .84), (76, .66), (79, .60), (80, .60)])
    s.set_macro('calm', [(0, .60), (7, .68), (8, .80), (15, .84), (16, .64), (27, .78), (28, .84), (43, .90), (44, .60), (51, .68), (52, .80), (55, .92),
                         (56, 1.0), (71, 1.0), (72, .80), (79, .58), (80, .58)])

    # ---------------------------------------------------------------- helpers
    def put(part, sc, bar, th, nb=None, vel=84, steps=0, o=0, beat=0.0, **kw):
        txt = th.text(sc, steps, o) if isinstance(th, Th) else sc.mn(th, o, steps)
        if nb is not None:
            exp = sum(s.bar_len(bar + i) for i in range(nb))
            assert abs(dsum(txt) - exp) < 1e-6, f'{part.name} bar {bar}: {dsum(txt)} beats, expected {exp}'
        return part.line(at(bar, beat), txt, vel=vel, **kw)

    def bch(b):
        return h.at(at(b % s.total_bars) + 0.01)

    def segs(b0, b1):
        out = []
        for t0, t1, c in h.span(at(b0), at(b1)):
            if out and out[-1][2].name == c.name and abs(out[-1][1] - t0) < 1e-6:
                out[-1] = (out[-1][0], t1, c)
            else:
                out.append((t0, t1, c))
        return out

    def pad(part, b0, b1, lo, hi, nv=3, vel=64, merge=True):
        prev = None
        for t0, t1, c in (segs(b0, b1) if merge else h.span(at(b0), at(b1))):
            prev = part.pad(t0, t1 - t0, c, lo, hi, nv, vel, prev)

    def swell(part, b0, b1, v0, v1):
        part.dyn([(at(b0), v0), (at(b1), v1)])

    def rootp(c, lo, hi, use_bass=True):
        pc = c.bass if use_bass else c.root
        return [p for p in range(lo, hi + 1) if p % 12 == pc][0]

    def third(c):
        for x in (3, 4, 5, 2):
            if x in c.iv:
                return x
        return 7

    def rf(part, b0, b1, pat, lo, hi, vel=88, step=0.25, dur=None, chord=False, use_bass=True, accent=8, pats=None, acc_n=4):
        """riff grid, one root per bar. chars: 1 root 2 4 5 6 8 9 (intervals) 3 third 7 seventh o octave below u 12th a/b chromatic approach from below/above to the next root"""
        for b in range(b0, b1):
            pt = (pats[(b - b0) % len(pats)] if pats else pat).replace(' ', '')
            assert abs(len(pt) * step - s.bar_len(b)) < 1e-6, (part.name, b, len(pt))
            c, nx = bch(b), bch(b + 1)
            r = rootp(c, lo, hi, use_bass)
            nr = min([p for p in range(lo - 12, hi + 13) if p % 12 == nx.bass], key=lambda p: abs(p - r))
            for i, ch in enumerate(pt):
                if ch == '.':
                    continue
                p = nr - 1 if ch == 'a' else nr + 1 if ch == 'b' else r + third(c) if ch == '3' else r + (11 if 11 in c.iv else 10) if ch == '7' else r + OFF[ch]
                while p < part.inst['lo']:
                    p += 12
                v = vel + (accent if i % acc_n == 0 else 0)
                for q in ((p, p + 12) if chord == 'oct' else (p, p + 7, p + 12) if chord else (p,)):
                    part.add(at(b) + i * step, dur or step * 0.9, q, v)

    def ost(part, b0, b1, pat, lo, hi, vel=70, step=0.25, dur=0.3):
        for b in range(b0, b1):
            c = bch(b)
            r = rootp(c, lo, hi)
            tones = [p for p in c.tones_in(r, hi)]
            for i, k in enumerate(pat):
                if k is not None:
                    part.add(at(b) + i * step, dur, tones[k % len(tones)], vel + (8 if i % 4 == 0 else 0) + (3 if i % 2 == 0 else 0))

    def stab(part, b0, b1, grid, lo, hi, nv=3, vel=96, dur=0.4, step=0.25):
        prev = None
        for b in range(b0, b1):
            vc = voicing(bch(b), nv, lo, hi, prev)
            prev = vc
            for i, ch in enumerate(grid):
                if ch in 'xX':
                    for p in vc:
                        part.add(at(b) + i * step, dur, p, vel + (12 if ch == 'X' else 0))

    def trem(part, b0, b1, lo, hi, nv=3, vel=60):
        for b in range(b0, b1):
            vc = voicing(bch(b), nv, lo, hi)
            part.line(at(b), '[' + ','.join(name_of(p) for p in vc) + ']%/' + f'{s.bar_len(b):g}', vel=vel)

    def dr(part, b0, b1, pat, pitch, vel=90, step=0.25):
        for b in range(b0, b1):
            part.hits(at(b), pat, pitch, step=step, vel=vel)

    def fill(part, bar, beat, pitches, step, v0, v1):
        for i, p in enumerate(pitches):
            part.add(at(bar, beat) + i * step, step * 1.3, p, v0 + (v1 - v0) * i / max(1, len(pitches) - 1))

    def chant(part, b0, b1, offs, lo, hi, vel=86, dur=0.5):
        for b in range(b0, b1):
            r = rootp(bch(b), lo, hi, False)
            for o_ in offs:
                part.add(at(b, o_), dur, r, vel)

    def pluck(part, b0, b1, lo, hi, rate=1.0, vel=46, pattern='updown', dur=0.8, pcs=None, i0=0):
        """arpeggio that follows the chord at each note, short notes (plucked strings decay by themselves)"""
        t, i, t1 = at(b0), i0, at(b1)
        while t < t1 - 1e-6:
            ps = [q for q in range(lo, hi + 1) if q % 12 in pcs] if pcs else h.at(t + 0.01).tones_in(lo, hi)
            seq = ps + ps[-2:0:-1] if pattern == 'updown' else ps
            part.add(t, dur, seq[i % len(seq)], vel + (3 if i % len(seq) == 0 else 0))
            t += rate
            i += 1

    def gliss(part, t, lo, hi, step=0.125, v0=50, v1=96, pcs=(4, 7, 9, 11, 2)):
        part.run(t, [p for p in range(lo, hi + 1) if p % 12 in pcs], step, v0, v1)

    PEN = {0: (0, 3, 5, 7, 10), 1: (1, 4, 6, 8, 11)}                      # plucked arpeggios (short notes) use the pentatonic (yu) of the key
    PC = {0: (10,), 1: (11,)}                                             # pedal pitch class Bb (B in the last statement): no semitone neighbour in the Lu Bu line or the Shu line

    def ppad(part, b0, b1, lo, hi, nv=3, vel=64, k=0):
        for p in [q for q in range(lo, hi + 1) if q % 12 in PC[k]][:nv]:
            part.add(at(b0), at(b1) - at(b0) + 0.05, p, vel)

    def parp(part, b0, b1, lo, hi, rate=0.5, vel=44, k=0, pattern='updown'):
        for b in range(b0, b1):                                            # alternate up-down / up so that no two neighbouring bars are identical
            pluck(part, b, b + 1, lo, hi, rate, vel + (b % 3) * 2, 'updown' if b % 2 == 0 else 'up', dur=min(0.8, rate * 1.6), pcs=PEN[k], i0=b * 3)

    def powerline(part, th, scl, bar, o, vel):
        """power chords (root, fifth, octave) on every note of a theme: the guitars play the Lu Bu line"""
        t = at(bar)
        for k, idx, alt, d, mods, pre, v in th.it:
            if k == 'n':
                p = scl.pitch(idx + 7 * o, alt)
                part.add(t, d * 0.92, p, vel)
            t += d

    def stomps(part, src, pitch, b0, b1, mind=1.0, vel=100):
        for t, d, p, v in sorted(src.notes):
            if d >= mind and at(b0) <= t < at(b1):
                part.add(t, 1.0, pitch, vel)

    # ================================================================ 1. GATE (0-7): C pedal, bass drum + low brass ostinato, tolling bell, the Shu cell far away
    dc_ = P('drone_cb', 'cb', 'both'); dc_.add(at(0), 32, 36, 66); dc_.dyn([(at(0), 85), (at(8), 112)])
    bsy = P('bass_syn', 'bass_syn', 'int'); bsy.add(at(0), 32, 24, 70)
    org = P('pad_organ', 'organ', 'int')
    for p_ in (36, 43, 48):
        org.add(at(0), 32, p_, 52)
    swell(org, 0, 8, 80, 105)
    chm = P('choir_men', 'choir_low', 'int')
    for p_ in (48, 55):
        chm.add(at(2), 24, p_, 50)
    swell(chm, 2, 8, 70, 105)
    coo = P('choir_oo', 'choir_ooh', 'calm')
    for p_ in (48, 55):
        coo.add(at(2), 24, p_, 44)
    vcd = P('vc_drone', 'vc', 'calm'); vcd.add(at(0), 32, 48, 52); vcd.add(at(0), 32, 55, 46); swell(vcd, 0, 8, 80, 105)
    bl = P('bells', 'bells', 'both')
    for b, p_ in ((0, 60), (2, 60), (4, 60), (6, 60), (3, 67), (7, 67)):
        bl.add(at(b), 6, p_, 58)
    cbdp = P('cbd', 'cbd', 'int'); cbdp.add(at(0), 3, 36, 96); cbdp.add(at(1), 3, 36, 90); dr(cbdp, 2, 8, 'X..x....X.x.....', 36, 88)
    tk = P('taiko', 'taiko', 'int'); dr(tk, 4, 8, 'X.......X..x....', 36, 80)
    tg = P('tanggu', 'tanggu', 'int'); dr(tg, 4, 7, 'o...o...o...o.o.', 60, 50); tg.roll(at(7, 2), at(8), 60, 40, 100, 0.125)
    tm = P('timp', 'timp', 'int'); tm.roll(at(7), at(8), 36, 40, 100, 0.125)
    bo = P('brass_ost', 'brass_low', 'int'); rf(bo, 4, 8, None, 36, 47, vel=78, dur=0.4, pats=[OA, OB])
    tkc = P('taiko_c', 'taiko', 'calm'); dr(tkc, 2, 8, 'X...............', 36, 50)
    wb = P('woodblock', 'woodblock', 'both'); dr(wb, 4, 8, 'x...............', 72, 36)
    xi = P('lead_xiao', 'xiao', 'calm'); hn = P('lead_horn_i', 'horn_solo', 'int')
    for k, b in enumerate((4, 5, 6)):
        put(xi, sc, b, CELL.tr(2 * k), 1, vel=54 + 4 * k)
        put(hn, sc, b, CELL.tr(2 * k), 1, vel=54 + 4 * k)
    rv = P('revcym', 'revcym', 'int'); rv.add(at(6), 8, 60, 60)

    # ================================================================ 2. LUBU (8-15): the Lu Bu theme in low brass + men's choir, stomps on the long notes
    tbn = P('lead_tbn', 'trombone', 'int'); tub = P('lead_tuba', 'tuba', 'int'); hlo = P('lead_horn_lo', 'horn', 'int')
    lchm = P('lead_choir_men', 'choir_low', 'int')
    put(tbn, sc, 8, LB, 8, o=-1, vel=100); put(tub, sc, 8, LB, 8, o=-2, vel=104); put(hlo, sc, 8, LB, 8, o=-1, vel=92); put(lchm, sc, 8, LB, 8, o=-1, vel=88)
    stomps(cbdp, tub, 36, 8, 16, 1.0, 100)
    dr(tk, 8, 16, TK1, 36, 84)
    tm.roll(at(11, 2), at(12), 36, 50, 100, 0.125); tm.roll(at(15), at(16), 36, 40, 110, 0.125)
    tg.roll(at(15, 2), at(16), 60, 50, 110, 0.125)
    ko = P('kit_orch', 'kit_orch', 'int'); ko.add(at(8), 3, 49, 100); ko.add(at(16), 3, 49, 90)
    vcf = P('vc_fast', 'vc_fast', 'int'); rf(vcf, 12, 16, '1.1.1.1.1.1.1.1.', 36, 47, vel=66, dur=0.22)
    vtr = P('vn_trem', 'vn_trem', 'int'); trem(vtr, 12, 16, 62, 84, 2, 46); swell(vtr, 12, 16, 70, 100)
    lvc = P('lead_vc_c', 'vc', 'calm'); lcb = P('lead_cb_c', 'cb', 'calm'); lco = P('lead_choir_oo', 'choir_ooh', 'calm')
    put(lvc, sc, 8, LB, 8, o=-1, vel=80); put(lcb, sc, 8, LB, 8, o=-2, vel=84); put(lco, sc, 8, LB, 8, o=-1, vel=70)
    cbp = P('cb_pizz_c', 'cb_pizz', 'calm')
    for t_, d_, p_, v_ in sorted(tub.notes):
        if d_ >= 1.0:
            cbp.add(t_, 1.0, p_, 84)
    dr(tkc, 8, 16, 'X.......x.......', 36, 56)
    dr(wb, 8, 16, 'x...x...x...x...', 72, 38)

    # ================================================================ 3. LAMENT (16-27): Shu A1/A2 in minor on erhu, then the oath theme B
    ec = P('lead_erhu_c', 'erhu', 'calm'); ei = P('lead_erhu_i', 'erhu_v', 'int')
    put(ec, sc, 16, A1, 2, o=1, vel=80); put(ec, sc, 18, A2, 2, o=1, vel=82); put(ec, sc, 20, B_TH.orn(), 8, vel=84)
    put(ei, sc, 16, A1, 2, o=1, vel=84); put(ei, sc, 18, A2, 2, o=1, vel=86); put(ei, sc, 24, B_TH.sl(9).orn(), 4, vel=84)
    put(hn, sc, 20, B_TH, 8, vel=84)
    lv = P('lead_vn1_i', 'vn1', 'int'); put(lv, sc, 24, B_TH.sl(9), 4, o=1, vel=72)
    dcz = P('counter_dizi_c', 'dizi', 'calm'); put(dcz, sc, 23, CELL.dim(2), None, o=1, vel=60, beat=2); put(dcz, sc, 27, CELL.dim(2).tr(2), None, o=1, vel=62, beat=2)
    sp = P('str_pad', 'str_ens', 'calm'); pad(sp, 16, 28, 48, 76, 3, 50); swell(sp, 16, 28, 80, 105)
    pad(coo, 20, 28, 52, 79, 3, 44)
    hc = P('harp_c', 'harp', 'calm'); gz = P('guz_c', 'guzheng', 'calm')
    for b in range(16, 28):
        hc.arp(at(b), at(b + 1), bch(b), 60, 91, rate=0.5, vel=38)
    pluck(gz, 16, 28, 52, 79, 1.0, 40)
    pz = P('vc_pizz_c', 'vc_pizz', 'calm'); rf(pz, 16, 28, '1.......5.......', 36, 47, vel=60, dur=0.5)
    dr(tkc, 16, 28, 'X.......X.......', 36, 52)
    v2 = P('vn2_pad', 'vn2', 'int'); pad(v2, 16, 28, 55, 79, 3, 52)
    vap = P('va_pad', 'va', 'int'); pad(vap, 16, 28, 48, 67, 3, 50)
    vp = P('vc_pad', 'vc', 'int'); pad(vp, 16, 28, 36, 60, 2, 50)
    pp = P('pipa_ost', 'pipa', 'int'); trem(pp, 16, 28, 55, 76, 3, 44)
    tb_ = P('tuba_bass', 'tuba', 'int'); rf(tb_, 16, 28, '1...............', 30, 41, vel=62, dur=3.8)
    dr(tk, 16, 28, 'X.......X.......', 36, 62); dr(tg, 18, 28, 'o...o...o...o...', 60, 38)
    tm.roll(at(19, 2), at(20), 36, 40, 80, 0.125); tm.roll(at(27, 0), at(28), 36, 40, 110, 0.125)
    cbdp.add(at(16), 3, 36, 84); cbdp.add(at(20), 3, 36, 84)
    tg.roll(at(27, 2), at(28), 60, 50, 110, 0.125)

    # ================================================================ 4. DUEL (28-35): call and response; Lu Bu (brass + guitars) against the Shu call on suona
    TG1 = 'x.ox.xo.x.ox.xox'
    for part, o_, v_ in ((tbn, -1, 104), (tub, -2, 106), (hlo, -1, 96), (lchm, -1, 92)):
        put(part, sc, 28, LB.sl(0, 8), 2, o=o_, vel=v_); put(part, sc, 32, LB.sl(8, 17), 2, o=o_, vel=v_ + 2)
    su = P('lead_suona', 'suona', 'int')
    put(su, sc, 30, A1.orn().sm([4], 't'), 2, o=1, vel=104); put(su, sc, 34, A2.orn().sm([4], 't'), 2, o=1, vel=106)
    put(ei, sc, 34, A2, 2, o=1, vel=92)
    gm = P('gtr_mute', 'gtr_mute', 'int'); gd = P('gtr_dist', 'gtr_dist', 'int'); gd2 = P('gtr_dist2', 'gtr_dist2', 'int')
    rf(gm, 28, 36, None, 36, 47, vel=88, use_bass=False, pats=[RA, RA, RB, RB, RA, RG, RB, RG])
    for g_ in (gd, gd2):
        powerline(g_, LB.sl(0, 8), sc, 28, -1, 100); powerline(g_, LB.sl(8, 17), sc, 32, -1, 102)
        rf(g_, 30, 32, '1...............', 48, 59, vel=96, dur=1.8, chord=False, use_bass=False)
        rf(g_, 34, 36, '1.......1.......', 48, 59, vel=96, dur=1.8, chord=False, use_bass=False)
    bp = P('bass_pick', 'bass_pick', 'int'); BR1, BR2 = '1.1.3.m.1.1.t.f.', '1..1..1.m..1.f.a'
    rf(bp, 28, 36, None, 32, 43, vel=92, dur=0.4, pats=[BR1, BR2])
    kp = P('kit_power', 'kit_power', 'int')
    for b in range(28, 36):
        if b < 32:
            kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=60); kp.hits(at(b), 'X.......X.....x.', 36, vel=100); kp.hits(at(b), '........X.......', 38, vel=104)
        elif b < 35:
            kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=64); kp.hits(at(b), 'X.xxX..xX.xxX.x.', 36, vel=100); kp.hits(at(b), '....X.......X...', 38, vel=104)
        else:
            kp.hits(at(b), 'x.x.x.x.', 42, vel=64); kp.hits(at(b), 'X.xxX...', 36, vel=100); kp.hits(at(b), '....X...', 38, vel=104)
            fill(kp, b, 2, [38, 38, 50, 48, 47, 45, 43, 41], 0.25, 90, 118)
    kp.add(at(28), 3, 49, 110); ko.add(at(32), 3, 49, 100); ko.add(at(36), 3, 49, 110)
    dr(tk, 28, 36, 'X.......X.......', 36, 92); dr(tg, 28, 35, TG1, 60, 72)
    stomps(cbdp, tub, 36, 28, 36, 1.0, 100)
    cch = P('choir_ch', 'choir_low', 'int'); chant(cch, 28, 36, (0, 2), 48, 59, 90)
    tm.roll(at(31, 2), at(32), 36, 50, 100, 0.125); tm.roll(at(35, 2), at(36), 36, 60, 118, 0.125)
    gi = P('guz_i', 'guzheng', 'int'); gliss(gi, at(31, 2), 52, 90, pcs=(0, 3, 5, 7, 10)); gliss(gi, at(35, 2), 52, 92, pcs=(0, 3, 5, 7, 10))
    rf(vcf, 28, 36, '1.1.1.1.1.1.1.1.', 36, 47, vel=66, dur=0.22)
    ppad(vp, 28, 36, 36, 60, 2, 56)
    # calm: Lu Bu in cello + basses, the Shu call on erhu and dizi
    put(lvc, sc, 28, LB.sl(0, 8), 2, o=-1, vel=84); put(lvc, sc, 32, LB.sl(8, 17), 2, o=-1, vel=86)
    put(lcb, sc, 28, LB.sl(0, 8), 2, o=-2, vel=88); put(lcb, sc, 32, LB.sl(8, 17), 2, o=-2, vel=90)
    put(lco, sc, 28, LB.sl(0, 8), 2, o=-1, vel=74); put(lco, sc, 32, LB.sl(8, 17), 2, o=-1, vel=76)
    put(ec, sc, 30, A1.orn(), 2, o=1, vel=90); put(ec, sc, 34, A2.orn(), 2, o=1, vel=92)
    put(dcz, sc, 34, A2.sm([4], 't'), 2, o=1, vel=70)
    for t_, d_, p_, v_ in sorted(tub.notes):
        if d_ >= 1.0 and at(28) <= t_ < at(36):
            cbp.add(t_, 1.0, p_, 88)
    ppad(sp, 28, 36, 48, 76, 3, 54); ppad(coo, 28, 36, 52, 79, 3, 46)
    parp(hc, 28, 36, 60, 91, 0.5, 40); parp(gz, 28, 36, 52, 79, 1.0, 44)
    dr(tkc, 28, 36, 'X.......X.......', 36, 62); dr(wb, 28, 36, 'x...x...x...x...', 72, 40)

    # ================================================================ 5. GALLOP (36-43) in 12/8: the Lu Bu theme compressed, trumpets + trombones + tuba, then horns and violins; cell on the suona
    trp = P('lead_trumpet', 'trumpet', 'int'); vf1 = P('lead_vn1_fast', 'vn1_fast', 'int')
    for b0, vv in ((36, 100), (40, 104)):
        put(trp, sc, b0, LB12, 4, o=0, vel=vv); put(tbn, sc, b0, LB12, 4, o=-1, vel=vv + 2); put(tub, sc, b0, LB12, 4, o=-2, vel=vv + 4)
    put(hlo, sc, 40, LB12, 4, o=0, vel=96); put(vf1, sc, 40, LB12, 4, o=0, vel=90)
    for k in range(4):
        put(su, sc, 40 + k, CELL.tr(k), None, o=1, vel=100 + 2 * k)
    dr(tk, 36, 44, 'X.xX.xX.xX.x', 36, 96, step=0.5); dr(tg, 36, 44, 'xxXxxXxxXxxX', 60, 78, step=0.5)
    dr(cbdp, 36, 44, 'X.....X.....', 36, 100, step=0.5)
    for b in range(36, 44):
        kp.hits(at(b), 'xxxxxxxxxxxx', 42, step=0.5, vel=62); kp.hits(at(b), 'X..X..X..X..', 36, step=0.5, vel=100); kp.hits(at(b), '...X.....X..', 38, step=0.5, vel=106)
    fill(kp, 43, 4, [38, 38, 50, 48, 47, 45, 43, 41], 0.25, 92, 120)
    kp.add(at(36), 3, 49, 112); kp.add(at(40), 3, 49, 112); ko.add(at(40), 3, 49, 104)
    rf(gm, 36, 44, GM12, 36, 47, vel=88, step=0.5, use_bass=False, acc_n=3)
    for g_ in (gd, gd2):
        rf(g_, 36, 44, '1.....1.....', 48, 59, vel=98, step=0.5, dur=0.85, chord=False, use_bass=False, acc_n=6)
    rf(bp, 36, 44, BG, 32, 43, vel=94, step=0.5, dur=0.4, acc_n=3)
    chant(cch, 36, 44, (0, 3), 48, 59, 92)
    tm.roll(at(43, 4), at(44), 36, 60, 118, 0.125)
    gliss(gi, at(39, 3), 52, 92, pcs=(0, 3, 5, 7, 10)); gliss(gi, at(43, 3.5), 52, 92, pcs=(0, 3, 5, 7, 10))
    trem(pp, 40, 44, 55, 76, 3, 60); trem(vtr, 36, 44, 62, 84, 2, 56)
    ppad(v2, 40, 44, 55, 79, 3, 60); ppad(vap, 36, 44, 48, 67, 3, 58); rf(vcf, 36, 44, '111111111111', 36, 47, vel=70, step=0.5, dur=0.25, acc_n=3)
    # calm: the compressed theme on cello and bass, pizzicato gallop, dizi cell
    put(lvc, sc, 36, LB12, 4, o=-1, vel=84); put(lcb, sc, 36, LB12, 4, o=-2, vel=88)
    put(lvc, sc, 40, LB12, 4, o=-1, vel=88); put(lcb, sc, 40, LB12, 4, o=-2, vel=92)
    for k in range(4):
        put(dcz, sc, 40 + k, CELL.tr(k), None, o=1, vel=66)
    rf(pz, 36, 44, BG, 36, 47, vel=70, step=0.5, dur=0.4, acc_n=3)
    dr(tkc, 36, 44, 'X.xX.xX.xX.x', 36, 56, step=0.5)
    ppad(sp, 36, 44, 48, 76, 3, 56); ppad(coo, 36, 44, 52, 79, 3, 48)
    parp(hc, 36, 44, 60, 91, 0.5, 42)
    dr(wb, 36, 44, 'x.x.x.x.x.x.', 72, 40, step=0.5)

    # ================================================================ 6. BRIDGE (44-51): breakdown; Shu A1/A2 augmented on erhu, theme B inverted, one slow drum
    put(ec, sc, 44, A1.aug(2), 4, o=1, vel=76); put(ec, sc, 48, A2.aug(2), 4, o=1, vel=76)
    put(ei, sc, 44, A1.aug(2), 4, o=1, vel=80); put(ei, sc, 48, A2.aug(2), 4, o=1, vel=80)
    put(xi, sc, 44, B_TH.inv(3).sl(0, 9), 4, o=1, vel=56); put(xi, sc, 48, B_TH.inv(3).sl(9), 4, o=1, vel=58)
    dz = P('counter_dizi_i', 'dizi', 'int'); put(dz, sc, 44, B_TH.inv(3).sl(0, 9).sm([8], 't'), 4, o=1, vel=56); put(dz, sc, 48, B_TH.inv(3).sl(9).sm([8], 't'), 4, o=1, vel=58)
    pad(sp, 44, 52, 48, 72, 2, 44); swell(sp, 44, 52, 85, 105)
    pad(vp, 44, 52, 36, 60, 2, 50)
    for p_ in (48, 60):
        chm.add(at(44), 32, p_, 44)
    swell(chm, 44, 52, 80, 105)
    dr(tk, 44, 51, 'X...............', 36, 72); dr(tkc, 44, 52, 'X...............', 36, 48)
    dr(tg, 46, 51, 'o...............', 60, 44); tm.roll(at(50), at(51), 36, 30, 80, 0.125); tg.roll(at(51, 2), at(52), 60, 40, 100, 0.125)
    pluck(hc, 44, 52, 52, 88, 2.0, 34); bl.add(at(46), 6, 67, 52); bl.add(at(50), 6, 60, 54)

    # ================================================================ 7. BUILD (52-55): G pedal; cell climbing; accelerating rolls; general pause bar 55
    for k, kk in enumerate((0, 1, 4)):
        put(trp, sc, 52 + k, CELL.tr(kk), 1, vel=92 + 4 * k)
        put(ec, sc, 52 + k, CELL.tr(kk), 1, o=1, vel=84 + 4 * k)
    vf2 = P('vn1_fast', 'vn1_fast', 'int')
    for b in range(52, 55):
        vf2.arp(at(b), at(b + 1), bch(b), 64, 96, rate=0.5 if b < 54 else 0.25, vel=64 + 4 * (b - 52), pattern='up')
    trem(vtr, 52, 55, 62, 84, 2, 60); swell(vtr, 52, 55, 70, 105)
    km = P('kit_march', 'kit_march', 'int'); km.roll(at(53), at(55), 55, 40, 118, 0.125)
    dr(tg, 52, 55, TG2, 60, 80); dr(tk, 52, 55, 'X...x...X...x...', 36, 96)
    tm.roll(at(53), at(55), 43, 50, 118, 0.125); rv.add(at(52), 12, 60, 80)
    rf(bp, 52, 55, '1.1.1.1.1.1.1.1.', 28, 39, vel=92, dur=0.3)
    rf(gm, 52, 55, '1111111111111111', 36, 47, vel=86, use_bass=False)
    pad(cah := P('choir_ah', 'choir', 'int'), 52, 55, 52, 79, 3, 64); swell(cah, 52, 55, 70, 110)
    vtc = P('vn_trem_c', 'vn_trem', 'calm'); trem(vtc, 52, 55, 62, 84, 2, 50); swell(vtc, 52, 55, 70, 100)
    for b in range(52, 55):
        hc.arp(at(b), at(b + 1), bch(b), 64, 100, rate=0.5 if b < 54 else 0.25, vel=44 + 4 * (b - 52), pattern='up')
    dr(tkc, 52, 55, 'X...X...X...X...', 36, 56)
    hit = P('orch_hit', 'orch_hit', 'int')
    for p_ in (36, 48, 55, 60):
        hit.add(at(55), 1.5, p_, 122)
    tk.add(at(55), 1.5, 36, 122); ko.add(at(55), 3, 49, 120); cbdp.add(at(55), 3, 36, 122); kp.add(at(55), 3, 49, 118)
    tg.add(at(55, 3.0), 0.4, 67, 80); tg.add(at(55, 3.5), 0.4, 67, 96); tg.add(at(55, 3.75), 0.3, 67, 110)
    bl.add(at(55), 4, 72, 60)

    # ================================================================ 8. CLIMAX (56-71): Lu Bu (brass, choir, guitars) against the Shu motif and the oath theme; the last statement a minor second higher
    lvi = lv
    lvc_ = P('lead_vn1_c', 'vn1', 'calm')
    v2f = P('vn2_fast', 'vn2_fast', 'int'); br = P('brass', 'brass', 'int')
    BC1 = '1.1.f.1.3.1.f.a.'
    cr_g = lambda b: kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=68)

    def climax(b0, scl, part2):
        for part, o_, v_ in ((tbn, -1, 106), (tub, -2, 108), (hlo, -1, 100), (lchm, -1, 98)):
            put(part, scl, b0, LB, 8, o=o_, vel=v_)
        for g_ in (gd, gd2):
            powerline(g_, LB, scl, b0, -1, 104)
        # the Shu motif above, the oath theme B in the middle
        if not part2:
            for part in (ei, lvi):
                put(part, scl, b0, A1, 2, o=1, vel=100); put(part, scl, b0 + 2, A2, 2, o=1, vel=100)
                put(part, scl, b0 + 4, A1.tr(2), 2, o=1, vel=104); put(part, scl, b0 + 6, A2.tr(2), 2, o=1, vel=104)
            put(ec, scl, b0, A1, 2, o=1, vel=96); put(ec, scl, b0 + 2, A2, 2, o=1, vel=98)
            put(ec, scl, b0 + 4, A1.tr(2), 2, o=1, vel=100); put(ec, scl, b0 + 6, A2.tr(2), 2, o=1, vel=100)
        else:
            for part, o_ in ((trp, 0), (lvi, 1), (ei, 1)):
                put(part, scl, b0, A1, 2, o=o_, vel=106); put(part, scl, b0 + 2, A2, 2, o=o_, vel=106)
                put(part, scl, b0 + 4, A1.aug(2), 4, o=o_, vel=108)
            put(ec, scl, b0, A1, 2, o=1, vel=98); put(ec, scl, b0 + 2, A2, 2, o=1, vel=98); put(ec, scl, b0 + 4, A1.aug(2), 4, o=1, vel=100)
        put(lvc, scl, b0, LB, 8, o=-1, vel=88); put(lcb, scl, b0, LB, 8, o=-2, vel=92); put(lco, scl, b0, LB, 8, o=-1, vel=78)
        put(lvc_, scl, b0, A1, 2, o=1, vel=84); put(lvc_, scl, b0 + 2, A2, 2, o=1, vel=84)
        put(lvc_, scl, b0 + 4, A1.tr(2) if not part2 else A1.aug(2), 2 if not part2 else 4, o=1, vel=88)
        if not part2:
            put(lvc_, scl, b0 + 6, A2.tr(2), 2, o=1, vel=88)
        # rhythm section
        rf(gm, b0, b0 + 8, '1111111111111111', 36, 47, vel=92, use_bass=False)
        rf(bp, b0, b0 + 8, None, 32, 43, vel=96, dur=0.4, pats=[BC1, BR1, BC1, BR2])
        rf(bsy, b0, b0 + 8, '1.......f.......', 24, 35, vel=84, dur=1.9)
        for b in range(b0, b0 + 8):
            fl_ = (b - b0) % 4 == 3
            if fl_:
                kp.hits(at(b), 'x.x.x.x.', 42, vel=68); kp.hits(at(b), 'X.xxX...', 36, vel=104); kp.hits(at(b), '....X...', 38, vel=108)
                fill(kp, b, 2, [38, 38, 50, 50, 48, 47, 45, 43], 0.25, 94, 122)
            else:
                cr_g(b); kp.hits(at(b), 'X.x.X..xX.x.X..x', 36, vel=104); kp.hits(at(b), '....X.......X...', 38, vel=108)
            if b % 2 == 0:
                ko.add(at(b), 2, 49, 98)
        kp.add(at(b0), 3, 49, 116); kp.add(at(b0 + 4), 3, 49, 112); cbdp.add(at(b0), 3, 36, 118)
        dr(tk, b0, b0 + 8, 'X..oX..oX..oX.xx', 36 if not part2 else 37, 100); dr(tg, b0, b0 + 8, TG2, 60, 86)
        stomps(cbdp, tub, 36 if not part2 else 37, b0, b0 + 8, 1.0, 104)
        chant(cch, b0, b0 + 8, (0, 1.5, 2, 3.5), 48, 59, 94)
        kk = 1 if part2 else 0
        ppad(cah, b0, b0 + 8, 54, 81, 3, 86, kk); swell(cah, b0, b0 + 8, 92, 110)
        ppad(v2, b0, b0 + 8, 55, 79, 3, 72, kk); ppad(vap, b0, b0 + 8, 48, 67, 3, 72, kk)
        rf(v2f, b0, b0 + 8, '1.5.1.5.1.5.1.5.', 62, 73, vel=78, dur=0.22, use_bass=False)
        rf(vcf, b0, b0 + 8, '1.1.1.1.1.1.1.1.', 36, 47, vel=74, dur=0.22, use_bass=False)
        stab(br, b0, b0 + 8, 'X.....x.X.....x.', 48, 72, 3, 94, 0.4)
        if not part2:
            ost(pp, b0, b0 + 8, [0, 3, 4, 3, 0, 3, 4, 3, 0, 3, 5, 3, 4, 3, 2, 3], 52, 79, 76)
        else:
            trem(pp, b0, b0 + 8, 56, 81, 3, 72)
        for b in (b0 + 3, b0 + 7):
            tm.roll(at(b, 2), at(b + 1), 36 if not part2 else 37, 60, 120, 0.125)
            gliss(gi, at(b, 2), 54, 94, pcs=(0, 3, 5, 7, 10) if not part2 else (1, 4, 6, 8, 11))
        # calm bed
        ppad(sp, b0, b0 + 8, 48, 76, 3, 68, kk); swell(sp, b0, b0 + 8, 92, 110); ppad(coo, b0, b0 + 8, 52, 79, 3, 62, kk)
        parp(hc, b0, b0 + 8, 66, 96, 0.5, 50, kk); parp(gz, b0, b0 + 8, 54, 81, 0.5, 52, kk)
        dr(tkc, b0, b0 + 8, 'X..oX..oX..oX.xx', 36 if not part2 else 37, 66)
        rf(pz, b0, b0 + 8, '1...5...1...5...', 36, 47, vel=76, dur=0.4, use_bass=False)

    climax(56, sc, False)
    climax(64, sk, True)
    dr(wb, 52, 72, 'x.o.x.o.x.o.x.o.', 72, 44)

    # ================================================================ 9. CODA (72-79): after the duel; A2 in canon on erhu and horn/cello, Lu Bu head far away, back to the C pedal
    for p_ in (44, 56, 63, 68):
        hit.add(at(72), 2.5, p_, 118)
    ko.add(at(72), 4, 49, 104); cbdp.add(at(72), 4, 36, 110); tk.add(at(72), 2, 36, 110)
    put(ei, sc, 72, A2, 2, o=1, vel=84); put(ec, sc, 72, A2, 2, o=1, vel=80)
    put(hn, sc, 74, A2, 2, o=0, vel=78)
    cs = P('counter_cello_c2', 'cello_solo', 'calm'); put(cs, sc, 74, A2, 2, o=0, vel=70)
    put(tub, sc, 76, LB.sl(0, 4), 1, o=-2, vel=70); put(tub, sc, 77, LB.sl(4, 8), 1, o=-2, vel=70)
    for t_, d_, p_, v_ in sorted(tub.notes):
        if at(76) <= t_ < at(78) and d_ >= 1.0:
            cbp.add(t_, 1.0, p_, 76)
    put(xi, sc, 78, CELL, 1, vel=54)
    pad(vp, 72, 76, 36, 60, 2, 50); ppad(vp, 76, 80, 36, 60, 2, 50); swell(vp, 72, 80, 95, 70)
    pad(v2, 72, 78, 55, 79, 3, 52); swell(v2, 72, 78, 95, 60)
    pad(sp, 72, 80, 48, 76, 3, 48); swell(sp, 72, 80, 95, 70)
    pad(coo, 72, 78, 52, 79, 3, 44)
    for p_ in (36, 48):
        org.add(at(76), 16, p_, 50)
    swell(org, 76, 80, 90, 105)
    dc2 = P('drone_cb2', 'cb', 'both'); dc2.add(at(76), 16, 36, 60)
    dr(tk, 72, 80, 'X.......o.......', 36, 66); dr(tkc, 72, 80, 'X...............', 36, 50)
    dr(tg, 76, 79, 'o...o...o...o...', 60, 38)
    tm.roll(at(79), at(80), 36, 30, 96, 0.125)
    dr(wb, 76, 80, 'x...x...x...x...', 72, 34)
    bl.add(at(72), 6, 60, 56); bl.add(at(75), 6, 60, 54); bl.add(at(78), 6, 60, 50)
    for b in range(72, 80):
        pluck(gz, b, b + 1, 52, 79, 2.0, 34)
    cbc = P('cb_c', 'cb', 'calm'); rf(cbc, 8, 36, None, 28, 39, vel=72, dur=1.9, pats=['1.......f.......'])
    rf(cbc, 44, 56, None, 28, 39, vel=68, dur=1.9, pats=['1.......f.......']); rf(cbc, 72, 80, None, 28, 39, vel=64, dur=1.9, pats=['1.......f.......'])
    rf(cbc, 56, 72, None, 28, 39, vel=76, dur=1.9, pats=['1.......f.......'])

    # low register fill: Eb2 / G1 (E2 / G#1 in the last statement) under the Lu Bu passages: no semitone neighbour in the theme
    sub_i = P('bass_sub', 'bass_syn', 'int'); sub_c = P('bass_sub_c', 'cb', 'calm')
    for b0_, b1_, kk_ in ((8, 16, 0), (28, 36, 0), (36, 44, 0), (56, 64, 0), (64, 72, 1)):
        for b in range(b0_, b1_):
            half = s.bar_len(b) / 2
            for pt_, off_, d_ in ((39 + kk_, 0.0, half - 0.1), (31 + kk_, half, half - 0.1)):
                sub_i.add(at(b, off_), d_, pt_, 80); sub_c.add(at(b, off_), d_, pt_, 70)
    def prun(b, beat, up, k):                                     # pipa scale run (16 sixteenths) replaces the ostinato / tremolo for two beats
        t0 = at(b, beat)
        pp.notes = [x for x in pp.notes if not (t0 - 1e-6 <= x[0] < t0 + 2.0)]
        pool = [q for q in range(52, 92) if q % 12 in PEN[k]][:16]
        pp.run(t0, pool if up else pool[::-1], 0.125, 60, 104, 0.35)
    for b, up, k in ((59, True, 0), (63, False, 0), (67, True, 1), (71, False, 1)):
        prun(b, 2, up, k)

    shk = P('shaker_c', 'kit_std', 'calm')                   # calm layer: a soft shaker (maracas) for the top octaves; the layer is dull above 5 kHz without it
    for b in range(16, 72):
        st_ = 0.5 if 36 <= b < 44 else 0.25
        shk.hits(at(b), 'x.o.x.o.x.o.' if st_ == 0.5 else 'x.o.x.o.x.o.x.o.', 70, step=st_, vel=44)
    for p_, g_ in {'shaker_c': 8, 'woodblock': 4, 'bass_sub': 2, 'bass_sub_c': 7, 'harp_c': 4, 'guz_c': 4, 'counter_dizi_c': 3, 'lead_vn1_c': 2, 'gtr_dist': -4, 'gtr_dist2': -4, 'gtr_mute': -2, 'lead_erhu_i': -3, 'lead_suona': -3, 'pipa_ost': -2, 'brass': -1, 'lead_tbn': 2, 'lead_tuba': 4,
                   'lead_horn_lo': 1, 'lead_choir_men': 2, 'bass_pick': 4, 'bass_syn': 4, 'lead_erhu_c': -3, 'lead_vc_c': 2, 'lead_cb_c': 3, 'lead_choir_oo': 2, 'cb_c': 6}.items():
        s.parts[p_].gain = g_
    for p_, d_, dp in ((ec, 1.0, 64), (ei, 1.0, 60), (su, 1.5, 40), (dz, 1.5, 38), (dcz, 1.5, 36), (hn, 2.0, 50), (xi, 2.0, 55)):
        p_.auto_vib(d_, dp)
    s.notes['form'] = ('gate 0-7 (C pedal, cbd + low brass ostinato with the minor second/tritone, bell, Shu cell on xiao/horn 4-6) | lubu 8-15 (LB in trombone+tuba+horn+men, stomps) | '
                       'lament 16-27 (Shu A1/A2 on erhu 16-19, oath theme B 20-27) | duel 28-35 (LB 28-29, 32-33 against the Shu call on suona 30-31, 34-35) | gallop 36-43 (12/8, LB12 on '
                       'trumpet+trombone+tuba, then horns+violins, cell on suona) | bridge 44-51 (A1/A2 augmented on erhu, B inverted on dizi/xiao, one drum) | build 52-55 (G pedal, cell climbing, '
                       'rolls, general pause bar 55) | climax 56-71 (LB vs Shu A1/A2 + B; 64-71 a minor second higher, A1 augmented) | coda 72-79 (A2 canon, LB head far away, C pedal)')
    s.notes['development'] = ('LB: compression into 12/8 (36-43), instrument rotation tbn/tuba/horn/choir -> guitars+bass -> trumpet -> violins, key shift up a minor second (64-71); B: inversion '
                              '(bridge, 64-71); Shu: sequence (A1/A2 up a third 60-63), augmentation (44-51, 68-71), cell climbing (52-54), canon (72-75), cell vs LB; '
                              'harmony: C pedal with Db/C and F#dim/C (bII, tritone), Ab/Bb in the oath theme, G dominant pedal 52-55, C aeolian -> C# aeolian, Ab pivot back (G# = Ab); '
                              'rhythm: cbd+taiko stomps, half-time kit, double-time kit, 12/8 gallop, one-drum bridge, accelerating rolls, general pause bar 55')
    return s

"""battle_01  yellow_turban (184): Fire at Changshe. Cao Cao (Wei) burns the reed camps of the Yellow Turbans at night, then storms their altars.
E dorian, 120 bpm, 4/4, about 3:32.  Themes (all original except the Wei motif of motifs.py):
  M   main folk-march theme (8 bars, E dorian, 'i III IV6 i | III IV v i'): the enemy march, then taken over by Wei horns, trumpet, violins
  B   lyrical second theme 'ambition' (8 bars, E ionian = the parallel major), erhu = Cao Cao's ambition, violins, last time on the coda
  C1  countermelody against M (dizi / suona / flute), C2 long-breathed countermelody built on the contour of B (fire)
  WEI the kingdom motif: A1/A2 on far horn + xiao (marsh), A1/A2 in E major on dizi (ambition), cell in diminution in the low brass (gale, storm, fire),
      A1 augmented on erhu (storm), A2 inverted + A1/A2 augmented in the trombones under the fire, A1/A2 full band + A1 in the tuba + inversions (surge), cell on the B pedal (coda)
Form: marsh 8 | march 16 | ambition 12 | gale 16 | storm 12 | fuse 8 | fire 16 (F# dorian) | surge 8 | coda 12 (E major, then B pedal) = 108 bars."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

W = motifs.WEI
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


# ------------------------------------------------------------------ themes (scale degrees; 1 = tonic, ' = octave up)
M_A = Th("5/.5 5/.5 1'/1 7/.5 6/.5 5/1 | 3/1 5/1.5 3/.5 2/1 | 6/.5 6/.5 2'/1 1'/.5 7/.5 6/1 | 5/1.5 3/.5 1/2")
M_B = Th("5/1 3/.5 5/.5 7/1 5/1 | 6/1.5 5/.5 4/1 6/1 | 7/.5 5/.5 2'/1 1'/.5 7/.5 5/1 | 1'/1.5 5/.5 1/2")
M_Bh = Th("5/1 3/.5 5/.5 7/1 5/1 | 6/1.5 5/.5 4/1 6/1 | 7/.5 5/.5 2'/1 1'/.5 7/.5 5/1 | 1'/1.5 5/.5 5/2")     # half close on the dominant
HEAD = Th("5/.5 5/.5 1'/1")                                   # head cell of M
B_TH = Th("3/2 5/1 6/1 | 7/1.5 6/.5 5/2 | 6/1 1'/1.5 7/.5 6/1 | 4/1 6/1 1'/2 | "
          "3'/1.5 2'/.5 1'/1 7/1 | 6/1 2'/1.5 1'/.5 7/1 | 1'/1 7/1 5/1 7/1 | 7/4")      # E ionian (hope)
B_END = Th("3/2 5/1 6/1 | 7/1.5 6/.5 5/2 | 6/1 1'/1.5 7/.5 6/1 | 4/1 6/1 1'/2 | "
           "3'/1.5 2'/.5 1'/1 7/1 | 6/1 2'/1.5 1'/.5 1'/1")                                # 6 bars used in the coda, lands on E
C1A = Th("3'/2 5'/2 | 5'/1 3'/.5 2'/.5 3'/1 5'/1 | 6'/2 5'/1 4'/1 | 3'/1 5'/1 3'/2")
C1B = Th("r/1 5'/1 4'/1 3'/1 | 4'/1 6'/.5 5'/.5 4'/1 6'/1 | 5'/.5 4'/.5 5'/1 4'/1 5'/1 | 5'/2 3'/1 5'/1")
C1 = C1A + C1B
C1T = C1.sm([12, 27], 't')                     # same line with cadence trills (dizi, suona)
C2 = Th("3/2 5/2 | 7/2 5/1 3/1 | 6/2 1'/2 | 5/4 | 7/1 5/1 3/2 | 1'/2 6/1 4/1 | 5/4 | 5/2 4/2")      # slow horn line (render with o=-1) against M in the climax
CELL = Th(W['cell'] + ' r/1')                       # Wei call cell (dotted long-short + rising fourth) plus a beat of rest = 1 bar
A1 = Th(W['A1'])
A2 = Th(W['A2'])


# ------------------------------------------------------------------ drum / ostinato grids (16 steps = 1 bar of 4/4)
TK1 = 'X...x...X...x.o.'          # odaiko: march
TK2 = 'X..oX..oX..oX.xx'          # odaiko: driving (climax)
TG1 = 'x.ox.xo.x.ox.xox'          # tanggu: folk march
TG2 = 'xoxxxoxxxoxxxoxx'          # tanggu: 16th drive
SN1 = '....x.......x.oo'          # march snare
O1 = [0, 3, 4, 3, 0, 3, 4, 3, 0, 3, 5, 3, 4, 3, 2, 3]      # pipa 16th ostinato (indices into the chord tones above the root)
O2 = [0, 2, 3, 2, 4, 2, 3, 2, 0, 2, 3, 2, 5, 4, 3, 2]
O3 = [0, 3, 0, 3, 4, 3, 0, 3, 0, 3, 0, 3, 5, 3, 4, 3]
O4 = [0, 0, 3, 0, 4, 0, 3, 0, 0, 0, 3, 0, 5, 4, 3, 0]
OFF = {'1': 0, '2': 2, '4': 5, '5': 7, '6': 9, '8': 12, '9': 14, 'o': -12, 'u': 19, 'f': -5, 'w': 10}


def build():
    s = Score('battle_01', 'E dorian', 120, title='Yellow Turbans: fire at Changshe', mode='dorian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'wei', 2, True, 7.0, 'hall', -8.0
    for nm, nb in [('marsh', 8), ('march', 16), ('ambition', 12), ('gale', 16), ('storm', 12), ('fuse', 8), ('fire', 16), ('surge', 8), ('coda', 12)]:
        s.section(nm, nb)
    s.allowed_pcs = {0, 1, 2, 3, 4, 6, 7, 8, 9, 11}            # E dorian + E ionian + F# dorian colours (no F, no A#)
    h = s.harmony
    BS = [(0, 'Bsus4'), (2, 'B')]                                                  # E over the half-close B: sus4 first
    GA, EA, FB = [(0, 'G'), (3, 'A6')], [(0, 'Em/G'), (3, 'A6')], [(0, 'A'), (3, 'B6')]      # F# / G# on beat 4 of M bar 2 is covered by the next chord
    chords = (['E5'] * 7 + ['Bsus4'] +                                                                                   # dawn: open-fifth E pedal
              ['Em', GA, 'A6', 'Em', 'G', 'A', 'Bm', 'Em'] + ['Em', EA, 'A6', 'Em/B', 'G', 'A', 'Bm', BS] +          # march
              ['E', 'B/D#', 'C#m7', 'A', [(0, 'E/G#'), (3, 'B/D#')], [(0, 'F#m7'), (3, 'B')], [(0, 'Bsus4'), (1, 'B')], 'B'] +
              [[(0, 'E'), (2, 'A/E')], [(0, 'A'), (3, 'E')], [(0, 'E'), (2, 'A/E')], 'B'] +                                  # ambition (E major); Wei A1/A2 fit i-IV chords
              ['Em', GA, 'A6', 'Em', 'G', 'A', 'Bm', 'Em'] + ['Em', EA, 'A6', 'Em/B', 'G', 'A', 'Bm', BS] +          # gale
              ['C', 'D', 'Em7', 'F#m7'] + ['Em', 'Em', 'C/E', 'Bsus4'] + ['Eq4', 'C', 'D', 'Bsus4'] +                     # storm
              ['Bsus4', 'B7sus4', 'Bsus4', 'B7sus4', 'C#sus4', 'C#7sus4', 'C#sus4', 'C#7sus4'] +                         # fuse: B pedal, C# pedal
              ['F#m', FB, 'B6', 'F#m', 'A', 'B', 'C#m', 'F#m'] + ['F#m', FB, 'B6', 'F#m/C#', 'A', 'B', 'C#m7', 'C#7sus4'] +  # fire
              ['D', 'Em', 'A', 'Em', 'G', 'Bm', [(0, 'Bsus4'), (2, 'B')], 'B'] +                                         # surge (E dorian again, V at the end)
              ['E', 'Bsus4', 'E', 'B/D#', 'C#m7', 'A', 'E/G#', 'F#m7', 'Bsus4', 'B', 'B7sus4', 'B7'])           # coda -> B pedal
    assert len(chords) == s.total_bars, len(chords)
    h.add(0, chords)
    E3, E4, I4, F4 = (Scale('E', 'dorian', 3), Scale('E', 'dorian', 4), Scale('E', 'ionian', 4), Scale('F#', 'dorian', 4))
    P = s.part
    at = s.at

    # ---- tempo: rit. into the hope, a tempo, push through the bridge and build, climax at 134, ritardando in the coda, accel. back to 120
    T = s.tempo
    T.ramp(at(22, 2), at(24), 120, 108); T.set(at(24), 108)
    T.ramp(at(31), at(36), 108, 120); T.set(at(36), 120)
    T.ramp(at(58), at(64), 120, 126)
    T.ramp(at(64), at(71), 126, 134); T.set(at(71), 134)
    T.ramp(at(96), at(104), 134, 112)
    T.ramp(at(104), at(108), 112, 120)
    s.set_macro('int', [(0, .62), (2, .66), (6, .74), (8, .84), (15, .86), (16, .90), (23, .92), (24, .72), (28, .78), (34, .84), (36, .88), (44, .92), (47, .94), (48, .98),
                        (51, .98), (52, .92), (55, .94), (56, .72), (59, .76), (60, .84), (64, .88), (70, 1.0), (87, 1.0), (88, .94), (92, .98), (95, 1.0), (96, .86), (98, .74), (103, .68), (107, .64), (108, .62)])
    s.set_macro('calm', [(0, .62), (6, .72), (8, .82), (16, .88), (23, .90), (24, .70), (30, .78), (34, .84), (36, .90), (52, .90), (56, .70), (60, .80),
                         (64, .88), (71, .94), (72, 1.0), (87, 1.0), (88, .92), (92, .96), (95, .98), (96, .84), (98, .72), (107, .64), (108, .62)])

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

    def rf(part, b0, b1, pat, lo, hi, vel=88, step=0.25, dur=None, chord=False, use_bass=True, accent=8, pats=None):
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
                v = vel + (accent if i % 4 == 0 else 0)
                for q in ((p, p + 7, p + 12) if chord else (p,)):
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

    def pluck(part, b0, b1, lo, hi, rate=1.0, vel=46, pattern='updown', dur=0.8):
        """arpeggio that follows the chord at each note, short notes (plucked strings decay by themselves)"""
        t, i, t1 = at(b0), 0, at(b1)
        while t < t1 - 1e-6:
            ps = h.at(t + 0.01).tones_in(lo, hi)
            seq = ps + ps[-2:0:-1] if pattern == 'updown' else ps
            part.add(t, dur, seq[i % len(seq)], vel + (3 if i % len(seq) == 0 else 0))
            t += rate
            i += 1

    def gliss(part, t, lo, hi, step=0.125, v0=50, v1=96, pcs=(4, 7, 9, 11, 2)):
        part.run(t, [p for p in range(lo, hi + 1) if p % 12 in pcs], step, v0, v1)

    # ================================================================ 1. MARSH (bars 0-7): night in the reeds. E pedal, wind in the reeds, muted drums, a far horn call (Wei A1/A2)
    xi = P('lead_xiao', 'xiao', 'calm')
    put(xi, E4, 1, A1, 2, vel=46); put(xi, E4, 3, A2, 2, vel=48)
    for k, b in enumerate((5, 6, 7)):
        put(xi, E4, b, CELL.tr(2 * k), 1, vel=52 + 4 * k)
    xi.auto_vib(1.0, 60)
    hn = P('lead_horn_i', 'horn_solo', 'int')                                   # the far horn call: the Wei motif
    put(hn, E4, 1, A1, 2, o=-1, vel=54); put(hn, E4, 3, A2, 2, o=-1, vel=56)
    dz = P('counter_dizi_i', 'dizi', 'int')
    for k, b in enumerate((5, 6, 7)):
        put(dz, E4, b, CELL.tr(2 * k), 1, o=1, vel=52 + 5 * k)
    rd = P('reeds', 'fx_breath', 'both')                                        # wind in the reeds; it comes back as the storm in the bridge
    rd.add(at(0), 32, 64, 60); rd.add(at(2), 24, 71, 52); rd.add(at(4), 16, 76, 48)
    swell(rd, 0, 8, 70, 105)
    sp = P('str_pad', 'str_ens', 'calm'); pad(sp, 0, 8, 48, 76, 3, 40); swell(sp, 0, 8, 82, 105)
    vp = P('vc_pad', 'vc', 'int'); pad(vp, 0, 8, 40, 64, 2, 44); swell(vp, 0, 8, 82, 105)
    dc_ = P('drone_cb', 'cb', 'both'); dc_.add(at(0), 32, 28, 64); dc_.dyn([(at(0), 90), (at(8), 112)])
    gz = P('guz_c', 'guzheng', 'calm')
    pluck(gz, 2, 8, 52, 79, 2.0, 32)                                            # a drop now and then
    bl = P('bells', 'bells', 'both')
    for b, p in ((3, 71), (7, 64)):
        bl.add(at(b), 4, p, 40)
    wb = P('woodblock', 'woodblock', 'both')
    dr(wb, 2, 8, 'x.......x.......', 72, 30)
    tkc = P('taiko_c', 'taiko', 'calm'); tkc.add(at(0), 2, 40, 58)
    dr(tkc, 2, 8, 'X...............', 40, 44)
    tk = P('taiko', 'taiko', 'int'); tk.add(at(0), 2, 40, 66)
    dr(tk, 2, 6, 'X.......o.......', 40, 48); dr(tk, 6, 8, 'X...x...X.x.x.x.', 40, 56)
    tg = P('tanggu', 'tanggu', 'int')
    dr(tg, 4, 7, 'o...o...o...o.o.', 60, 46); tg.roll(at(7, 2), at(8), 60, 40, 100, 0.125)
    tm = P('timp', 'timp', 'int'); tm.roll(at(7), at(8), 40, 40, 100, 0.125)
    rv = P('revcym', 'revcym', 'int'); rv.add(at(6), 8, 60, 60)
    # ================================================================ 2. MARCH (8-23): main theme M (enemy folk colours), pipa 16ths, tanggu, Wei horns from bar 16
    ec = P('lead_erhu_c', 'erhu', 'calm')
    put(ec, E4, 8, M_A, 4, vel=82); put(ec, E4, 12, M_B, 4, vel=86)
    put(ec, E4, 16, M_A.orn(), 4, vel=88); put(ec, E4, 20, M_Bh.orn().gr(5, 15), 4, vel=90)
    dcz = P('counter_dizi_c', 'dizi', 'calm'); put(dcz, E4, 16, C1T, 8, vel=62)
    ei = P('lead_erhu_i', 'erhu_v', 'int'); put(ei, E4, 8, M_A.orn(), 4, vel=88)
    su = P('lead_suona', 'suona', 'int')
    put(su, E4, 12, M_B.orn().sm([17], 't'), 4, vel=92)
    put(su, E4, 16, M_A.orn().sm([18], 't'), 4, vel=96)
    put(su, E4, 20, M_Bh.orn().sm([17], 't'), 4, vel=98)
    hv = P('lead_erhu_h', 'erhu_v', 'int'); hv.harmonize(su, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-12, t0=at(16), t1=at(24))
    lh = P('lead_horn', 'horn', 'int')                                          # the Wei colour: horns take M an octave down
    put(lh, E4, 16, M_A, 4, o=-1, vel=84); put(lh, E4, 20, M_Bh, 4, o=-1, vel=88)
    hv.notes = [[t_, d_, p_ + 12 if p_ < 62 else p_, v_] for t_, d_, p_, v_ in hv.notes]
    pp = P('pipa_ost', 'pipa', 'int')
    ost(pp, 8, 12, O1, 52, 79, 66); ost(pp, 12, 16, O1, 52, 79, 70); ost(pp, 16, 24, O2, 52, 79, 74)
    for b in range(8, 24):
        gz.arp(at(b), at(b + 1), bch(b), 52, 79, rate=1.0, vel=46 if b < 16 else 52)
    hc = P('harp_c', 'harp', 'calm')
    for b in range(16, 24):
        hc.arp(at(b), at(b + 1), bch(b), 64, 91, rate=0.5, vel=44, pattern='up')
    pz = P('vc_pizz_c', 'vc_pizz', 'calm'); rf(pz, 8, 24, '1...5...1...5...', 40, 51, vel=66, dur=0.4)
    swell(sp, 8, 16, 70, 95)
    pad(sp, 8, 24, 48, 76, 3, 50)
    co = P('choir_oo', 'choir_ooh', 'calm'); pad(co, 16, 24, 52, 79, 3, 48); swell(co, 16, 24, 70, 100)
    dr(tkc, 8, 24, 'X.......x.......', 40, 58)
    dr(wb, 8, 24, 'x.o.x.o.x.o.x.o.', 72, 44)
    dr(tk, 8, 24, TK1, 40, 86)
    dr(tg, 8, 15, TG1, 60, 68); dr(tg, 16, 23, TG1, 60, 74)
    tg.roll(at(15, 2), at(16), 60, 50, 100, 0.125); tg.roll(at(23, 2), at(24), 60, 60, 110, 0.125)
    km = P('kit_march', 'kit_march', 'int'); dr(km, 12, 24, SN1, 55, 70)
    km.roll(at(15, 2), at(16), 55, 50, 100, 0.125)
    cbdp = P('cbd', 'cbd', 'int')
    for b in (16, 20):
        cbdp.add(at(b), 2, 36, 100)
    cbdp.add(at(24), 3, 36, 112)
    ko = P('kit_orch', 'kit_orch', 'int')
    ko.add(at(16), 3, 49, 96); ko.add(at(24), 4, 49, 104)
    tb_ = P('tuba_bass', 'tuba', 'int'); rf(tb_, 16, 24, '1.......1.......', 36, 47, vel=82, dur=1.9)
    hp = P('horn_pad', 'horn', 'int'); pad(hp, 16, 24, 48, 72, 3, 54); swell(hp, 16, 24, 70, 100)
    vcf = P('vc_fast', 'vc_fast', 'int'); rf(vcf, 12, 24, '1.1.1.1.1.1.1.1.', 40, 51, vel=64, dur=0.22)
    gi = P('guz_i', 'guzheng', 'int')
    gliss(gi, at(15, 2), 52, 88); gliss(gi, at(23, 1.5), 52, 92)
    cch = P('choir_ch', 'choir_low', 'int'); chant(cch, 20, 24, (0, 2, 3), 48, 59, 84)

    # ================================================================ 3. AMBITION (24-35): theme B in E major on erhu (Cao Cao), the Wei motif in the major mode
    put(ec, I4, 24, B_TH.orn(), 8, vel=80)
    put(dcz, I4, 32, A1, 2, o=1, vel=60); put(dcz, I4, 34, A2, 2, o=1, vel=62)
    vc1 = P('lead_vn1_c', 'vn1', 'calm'); vc1.harmonize(ec, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-16, t0=at(28), t1=at(32))
    pad(sp, 24, 36, 48, 76, 3, 46); swell(sp, 24, 36, 85, 105)
    pad(co, 28, 36, 52, 79, 3, 46)
    for b in range(24, 36):
        pluck(gz, b, b + 1, 52, 79, 1.0, 40)
        hc.arp(at(b), at(b + 1), bch(b), 60, 91, rate=0.5, vel=40)
    dr(tkc, 24, 36, 'X..o............', 40, 42)
    rf(pz, 24, 36, '1.......5.......', 40, 51, vel=54, dur=0.5)
    put(ei, I4, 24, B_TH.orn(), 8, vel=84)
    lv = P('lead_vn1_i', 'vn1', 'int'); put(lv, I4, 28, B_TH.sl(13), 4, vel=70)
    hci = P('counter_horn_i', 'horn_solo', 'int'); put(hci, I4, 28, Th("5/2 3/2 | 4/2 6/2 | 5/2 7/2 | 5/4"), 4, o=-1, vel=70)
    put(dz, I4, 32, A1, 2, o=1, vel=66); put(dz, I4, 34, A2, 2, o=1, vel=68)
    v2 = P('vn2_pad', 'vn2', 'int'); pad(v2, 24, 36, 55, 79, 3, 52)
    vap = P('va_pad', 'va', 'int'); pad(vap, 24, 36, 48, 67, 3, 50)
    pad(vp, 24, 36, 40, 64, 2, 46)
    pad(hp, 28, 36, 48, 70, 3, 52)
    cah = P('choir_ah', 'choir', 'int'); pad(cah, 30, 36, 52, 79, 3, 54); swell(cah, 30, 36, 60, 105)
    dr(tk, 24, 36, 'X.......o.......', 40, 56)
    tm.roll(at(30, 2), at(32), 40, 30, 70, 0.125)
    ko.add(at(32), 3, 49, 70)
    dr(tg, 32, 35, 'o...o...o...o...', 60, 40); tg.roll(at(35, 2), at(36), 60, 40, 100, 0.125)
    trem(pp, 32, 36, 55, 76, 3, 48)
    rf(tb_, 24, 36, '1...............', 36, 47, vel=60, dur=3.8)
    dr(wb, 24, 36, 'x...x...x...x...', 72, 34)

    # ================================================================ 4. GALE (36-51): the Wei horns carry M with the suona + erhu, then violins with C1 on the suona; the rhythm section arrives at 48
    tbn = P('counter_tbn', 'trombone', 'int')
    put(su, E4, 36, M_A.orn().sm([18], 't'), 4, vel=98); put(su, E4, 40, M_B.orn().sm([17], 't'), 4, vel=100)
    put(lh, E4, 36, M_A, 4, o=-1, vel=92); put(lh, E4, 40, M_B, 4, o=-1, vel=94)
    hv.harmonize(su, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-12, t0=at(36), t1=at(44))
    hv.notes = [[t_, d_, p_ + 12 if p_ < 62 else p_, v_] for t_, d_, p_, v_ in hv.notes]
    put(dz, E4, 36, C1T, 8, vel=70)
    put(lv, E4, 44, M_A, 4, vel=100); put(lv, E4, 48, M_Bh, 4, vel=102)
    fl = P('lead_flute', 'flute', 'int'); put(fl, E4, 44, M_A, 4, o=1, vel=74); put(fl, E4, 48, M_Bh, 4, o=1, vel=76)
    csu = P('counter_suona', 'suona', 'int'); put(csu, E4, 44, C1T, 8, vel=88)
    for k, b in zip((0, 4, 4, 8), (39, 43, 47, 51)):                                # the Wei call in diminution answers each cadence, climbing
        put(tbn, E3, b, CELL.dim(2).tr(k), None, vel=96, beat=2)
    R8, RG, RS, RJ = '1.1.1.1.1.1.1.1.', '1.11.11.1.11.11.', '1..1..1.1..1..1.', '1.1.8.1.1.1.8.1.'
    # the modern rhythm section (guitars, picked bass, drum kit) enters at bar 48 = the half-way point of the piece (98 s); before that the march is folk + orchestra
    gm = P('gtr_mute', 'gtr_mute', 'int')
    rf(gm, 48, 52, None, 40, 51, vel=88, use_bass=False, pats=[RG, RJ, RG, RS])
    gd = P('gtr_dist', 'gtr_dist', 'int'); gd2 = P('gtr_dist2', 'gtr_dist2', 'int')
    for g_ in (gd, gd2):
        rf(g_, 48, 52, '1.....1.1.....1.', 40, 51, vel=90, dur=0.45, chord=True, use_bass=False)
    bp = P('bass_pick', 'bass_pick', 'int')
    BA, BB, BC = '1...1.1.1...5.a.', '1.1.5.1.8.1.5.a.', '1..1..1.1..1.5a.'
    rf(bp, 48, 52, None, 28, 39, vel=90, dur=0.4, pats=[BB, BC])
    kp = P('kit_power', 'kit_power', 'int')
    for b in range(48, 52):
        fl_ = (b % 4 == 3)
        kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=62)
        kp.hits(at(b), 'X.....x.X.....x.' if fl_ else 'X.....x.X..x....', 36, vel=96)
        kp.hits(at(b), '....X...' if fl_ else '....X.......X...', 38, vel=100)
        if fl_:
            fill(kp, b, 2, [38, 38, 50, 48, 47, 45, 43, 41], 0.25, 88, 114)
    kp.add(at(48), 3, 49, 112)
    ko.add(at(36), 3, 49, 90); ko.add(at(44), 3, 49, 100); ko.add(at(48), 3, 49, 104)
    dr(km, 36, 48, SN1, 55, 78)
    for b in (39, 43, 47):
        km.roll(at(b, 2), at(b + 1), 55, 60, 112, 0.125)
    tg.roll(at(47, 2), at(48), 60, 60, 114, 0.125)
    cbdp.add(at(36), 2, 36, 96); cbdp.add(at(44), 2, 36, 100); cbdp.add(at(48), 3, 36, 112)
    rf(vcf, 36, 48, '1.1.1.1.1.1.1.1.', 40, 51, vel=68, dur=0.22)
    rf(tb_, 36, 52, '1.......1.......', 36, 47, vel=84, dur=1.9)
    dr(tk, 36, 52, TK1, 40, 88)
    dr(tg, 36, 44, TG1, 60, 70); dr(tg, 44, 52, TG2, 60, 76)
    for b in (43, 47, 51):
        tm.roll(at(b, 2), at(b + 1), 40, 50, 100, 0.125)
        gliss(gi, at(b, 2), 52, 92)
    ost(pp, 36, 44, O3, 52, 79, 72); ost(pp, 44, 52, O4, 52, 79, 76)
    v2f = P('vn2_fast', 'vn2_fast', 'int'); rf(v2f, 44, 52, '1.5.1.5.1.5.1.5.', 62, 73, vel=70, dur=0.22, use_bass=False)
    br = P('brass', 'brass', 'int'); stab(br, 44, 52, 'X.....x.X.....x.', 48, 72, 3, 84, 0.4)
    chant(cch, 44, 52, (0, 2), 48, 59, 86)
    pad(cah, 48, 52, 52, 79, 3, 60); swell(cah, 48, 52, 50, 105)
    pad(hp, 44, 52, 48, 72, 3, 60)
    pad(v2, 36, 52, 55, 79, 3, 54); pad(vap, 36, 52, 48, 67, 3, 54)
    # calm
    put(ec, E4, 36, M_A.orn(), 4, vel=86); put(ec, E4, 40, M_B.orn(), 4, vel=90)
    put(dcz, E4, 36, C1T, 8, vel=62)
    lvc = P('lead_vn1_c2', 'vn1', 'calm'); put(lvc, E4, 44, M_A, 4, vel=78); put(lvc, E4, 48, M_Bh, 4, vel=80)
    put(ec, E4, 44, C1, 8, vel=78)
    pad(sp, 36, 52, 48, 76, 3, 54); pad(co, 40, 52, 52, 79, 3, 52); swell(co, 40, 52, 70, 100)
    for b in range(36, 52):
        gz.arp(at(b), at(b + 1), bch(b), 52, 79, rate=0.5, vel=50)
        hc.arp(at(b), at(b + 1), bch(b), 64, 91, rate=0.5, vel=42, pattern='updown')
    rf(pz, 36, 52, '1...5...1...5...', 40, 51, vel=66, dur=0.4)
    dr(tkc, 36, 52, 'X.......x.......', 40, 60)
    dr(wb, 36, 52, 'x.o.x.o.x.o.x.o.', 72, 44)

    # ================================================================ 5. STORM (52-63): thunder-stroke dialogue (head cell vs Wei cell in diminution), E-pedal lull with wind and rain, re-gathering
    cs = P('counter_cello_c', 'cello_solo', 'calm')
    for k in range(4):
        put(su, E4, 52 + k, HEAD.tr(k), None, vel=104)
        put(tbn, E3, 52 + k, CELL.dim(2).tr(k), None, vel=98, beat=2)
        put(ec, E4, 52 + k, HEAD.tr(k), None, vel=90)
        put(cs, E3, 52 + k, CELL.dim(2).tr(k), None, vel=80, beat=2)
    for g_ in (gd, gd2):
        rf(g_, 52, 56, '1...............', 40, 51, vel=98, dur=1.9, chord=True, use_bass=False)
    rf(bp, 52, 56, '1.......', 33, 44, vel=96, step=0.5, dur=1.9)
    ko.add(at(52), 3, 49, 108); cbdp.add(at(52), 3, 36, 108); kp.add(at(52), 3, 49, 104)
    for b in range(52, 56):
        kp.hits(at(b), 'X.......', 36, step=0.5, vel=104); kp.hits(at(b), '..X.....', 43, step=0.5, vel=96)
    dr(tk, 52, 56, 'X.......X.......', 40, 100)
    dr(tg, 52, 56, '........x.x.xxxx', 60, 84)
    dr(tkc, 52, 56, 'X...............', 40, 70)
    pad(sp, 52, 56, 48, 76, 3, 56); pad(v2, 52, 56, 55, 79, 3, 58); pad(hp, 52, 56, 48, 72, 3, 62)
    for b in range(52, 56):
        gz.arp(at(b), at(b + 1), bch(b), 52, 79, rate=0.5, vel=52)
    # lull 56-59: only the tanggu, the E pedal, the Wei A1 augmented on erhu, theme B inverted; wind, rain and a far thunder
    put(ei, E4, 56, A1.aug(2), 4, o=1, vel=78)
    put(xi, E4, 56, B_TH.inv(4).sl(0, 13), 4, vel=56)
    put(dz, E4, 56, B_TH.inv(4).sl(0, 13), 4, vel=60)
    put(ec, E4, 56, A1.aug(2), 4, o=1, vel=72)
    ped = P('pad_ped', 'vc', 'int')
    for p_ in (40, 47, 52):
        ped.add(at(56), 16, p_, 54)
    swell(ped, 56, 60, 85, 105)
    for p_ in (52, 59):
        sp.add(at(56), 16, p_, 46)
    swell(sp, 56, 60, 88, 105)
    dr(tg, 56, 59, 'x...x...x...x...', 60, 58)
    tg.roll(at(59, 2), at(60), 60, 50, 105, 0.125)
    bl.add(at(57, 2), 4, 76, 50)
    for b in range(56, 60):
        hc.arp(at(b), at(b + 1), Chord('E5'), 52, 88, rate=1.0, vel=36)
    for p_, b0, nbeat in ((64, 52, 40), (71, 54, 32), (76, 56, 20)):                # wind: the reeds of the marsh, now a gale
        rd.add(at(b0), nbeat, p_, 72)
    swell(rd, 52, 56, 80, 108); swell(rd, 56, 60, 108, 100); swell(rd, 60, 64, 100, 70)
    rn = P('rain', 'kit_std', 'both')                                               # rain: maracas, and drops on the harp
    for b in range(54, 62):
        rn.hits(at(b), 'x.xxx.xxx.xx.xxx' if b < 56 else 'xoxxxoxxxoxxxoxx', 70, step=0.25, vel=34 if b < 56 or b > 59 else 46)
    dp = P('drops', 'harp', 'both')
    for b, bt, p_ in ((56, .5, 83), (56, 2.75, 76), (56, 3.5, 88), (57, 1.25, 79), (57, 2., 91), (57, 3.25, 81), (58, .75, 86), (58, 1.5, 76), (58, 2.5, 83), (58, 3.75, 79),
                      (59, .25, 88), (59, 1.75, 81), (59, 3., 76)):
        dp.add(at(b, bt), 0.4, p_, 36)
    tm.roll(at(56), at(56, 3), 29, 30, 80, 0.125); tkc.add(at(56), 4, 30, 72); cbdp.add(at(56), 4, 36, 84)
    # re-gather 60-63: climbing head cell in diminution, trill, 16th tanggu, pedal chug
    for k in range(2):
        for j in range(4):
            put(su, E4, 60 + k, HEAD.dim(2).tr(4 * k + j), None, vel=94 + 3 * k + j, beat=j)
            put(ec, E4, 60 + k, HEAD.dim(2).tr(4 * k + j), None, vel=84 + 3 * k + j, beat=j)
    put(su, E4, 62, Th("1''t/8"), 2, vel=104)
    put(ec, E4, 62, Th("1''/8"), 2, vel=96)
    dr(tg, 60, 64, TG2, 60, 70)
    dr(tk, 60, 64, 'X...x...X...x...', 40, 82)
    rf(bp, 60, 64, '1.1.1.1.1.1.1.1.', 28, 39, vel=84, dur=0.3)
    rf(gm, 60, 64, '1.1.1.1.1.1.1.1.', 40, 51, vel=82, use_bass=False)
    ost(pp, 60, 64, O4, 52, 79, 64)
    stab(br, 62, 64, 'X.....x.X.....x.', 48, 72, 3, 90, 0.4)
    pad(sp, 60, 64, 48, 76, 3, 56); pad(v2, 60, 64, 55, 79, 3, 56)
    swell(sp, 60, 64, 70, 100)
    km.roll(at(62), at(64), 55, 40, 90, 0.125)

    # ================================================================ 6. FUSE (64-71): B pedal then C# pedal (a whole tone higher); Wei cell climbing; accelerating rolls; general pause at bar 71
    trp = P('lead_trumpet', 'trumpet', 'int')
    for k, kk in enumerate((1, 4, 7, 8)):                                  # long note of the cell = a chord tone of the B pedal
        put(trp, E4, 64 + k, CELL.tr(kk), 1, vel=88 + 4 * k)
    for k, kk in enumerate((4, 7, 8, 11)):
        put(ec, E4, 64 + k, CELL.tr(kk), 1, vel=84 + 4 * k)
    for k, kk in enumerate((1, 4, 7)):                                     # and of the C# pedal (F# dorian)
        put(trp, F4, 68 + k, CELL.tr(kk), 1, vel=98 + 3 * k)
        put(ec, F4, 68 + k, CELL.tr(kk), 1, vel=92 + 3 * k)
    vtr = P('vn_trem', 'vn_trem', 'int'); trem(vtr, 64, 71, 62, 84, 3, 56); swell(vtr, 64, 71, 70, 105)
    vf1 = P('vn1_fast', 'vn1_fast', 'int')
    for b in range(64, 71):
        vf1.arp(at(b), at(b + 1), bch(b), 64, 96, rate=0.5 if b < 68 else 0.25, vel=64 + 3 * (b - 64), pattern='up')
    trem(pp, 64, 71, 55, 79, 3, 62); swell(pp, 64, 71, 80, 110)
    km.roll(at(66), at(68), 55, 40, 80, 0.25); km.roll(at(68), at(70), 55, 70, 100, 0.125); km.roll(at(70), at(71), 55, 90, 118, 0.0625)
    dr(tg, 64, 68, TG1, 60, 76); dr(tg, 68, 71, TG2, 60, 84)
    dr(tk, 64, 68, TK1, 40, 90); dr(tk, 68, 71, TK2, 40, 100)
    tm.roll(at(66), at(68), 35, 40, 80, 0.125); tm.roll(at(68), at(71), 37, 70, 118, 0.125)
    rv.add(at(64), 28, 60, 80)
    rf(bp, 64, 71, '1.1.1.1.1.1.1.1.', 33, 44, vel=90, dur=0.3)
    rf(gm, 64, 71, '1111111111111111', 40, 51, vel=84, use_bass=False)
    stab(br, 68, 71, 'X.......X.......', 48, 72, 3, 96, 0.8)
    pad(cah, 64, 71, 52, 79, 3, 62); swell(cah, 64, 71, 70, 110)
    vtc = P('vn_trem_c', 'vn_trem', 'calm'); trem(vtc, 64, 71, 62, 84, 3, 50); swell(vtc, 64, 71, 70, 100)
    for b in range(64, 71):
        hc.arp(at(b), at(b + 1), bch(b), 64, 100, rate=0.5 if b < 68 else 0.25, vel=44 + 3 * (b - 64), pattern='up')
    gliss(gz, at(67, 2), 52, 92); gliss(gz, at(70, 1), 52, 96, step=0.0625)
    dr(tkc, 64, 71, 'X...X...X...X...', 40, 56)
    pad(sp, 64, 71, 48, 76, 3, 56); swell(sp, 64, 71, 75, 105)
    hit = P('orch_hit', 'orch_hit', 'int')
    for p_ in (37, 49, 56, 61):
        hit.add(at(71), 1.5, p_, 122)
    tk.add(at(71), 1.5, 42, 122); ko.add(at(71), 3, 49, 120); cbdp.add(at(71), 3, 36, 120); kp.add(at(71), 3, 49, 118)
    for p_ in voicing(bch(71), 3, 54, 70):
        br.add(at(71), 1.0, p_, 120)
    tg.add(at(71, 3.0), 0.4, 67, 80); tg.add(at(71, 3.5), 0.4, 67, 96); tg.add(at(71, 3.75), 0.3, 67, 110)
    bl.add(at(71), 4, 85, 60)

    # ================================================================ 7. FIRE (72-87), F# dorian: M in horns + suona + violins, then trumpet + violins; Wei A2/A2 inverted/A1/A2 in the trombones; C1 then C2 against M
    put(lh, F4, 72, M_A, 4, o=-1, vel=100); put(lh, F4, 76, M_B, 4, o=-1, vel=102)
    put(lv, F4, 72, M_A, 4, o=1, vel=96); put(lv, F4, 76, M_B, 4, o=1, vel=100)
    put(su, F4, 72, M_A.orn().sm([18], 't'), 4, vel=100); put(su, F4, 76, M_B.orn().sm([17], 't'), 4, vel=102)
    put(dz, F4, 72, C1T, 8, vel=84)
    put(tbn, F4, 72, A2, 2, o=-1, vel=104); put(tbn, F4, 74, A2.inv(0), 2, o=-1, vel=104)
    for j, ks in enumerate(((0, 1), (2, 3), (4, 3), (2, 0))):
        for q, k in enumerate(ks):
            put(tbn, F4, 76 + j, CELL.dim(2).tr(k), None, o=-1, vel=102, beat=2 * q)
    put(trp, F4, 80, M_A, 4, vel=104); put(trp, F4, 84, M_Bh, 4, vel=106)
    put(lv, F4, 80, M_A, 4, o=1, vel=100); put(lv, F4, 84, M_Bh, 4, o=1, vel=104)
    put(ei, F4, 80, M_A.orn(), 4, vel=92); put(ei, F4, 84, M_Bh.orn(), 4, vel=94)
    put(lh, F4, 80, C2, 8, o=-1, vel=96)
    put(csu, F4, 80, C1T, 8, vel=90)
    put(tbn, F4, 80, A1.aug(2), 4, o=-1, vel=106); put(tbn, F4, 84, A2.aug(2), 4, o=-1, vel=106)
    gm_pats = [RG, RG, RJ, RG, RG, RG, RJ, RS]
    rf(gm, 72, 88, None, 42, 53, vel=92, use_bass=False, pats=gm_pats)
    for g_ in (gd, gd2):
        rf(g_, 72, 88, '1..1..1.1..1..1.', 42, 53, vel=100, dur=0.45, chord=True, use_bass=False)
    rf(bp, 72, 88, None, 30, 41, vel=92, dur=0.4, pats=[BB, BC, BB, BA])
    bs = P('bass_syn', 'bass_syn', 'int'); rf(bs, 72, 88, '1...............', 30, 41, vel=84, dur=3.8)
    rf(tb_, 72, 88, '1.......8.......', 30, 41, vel=84, dur=1.9)
    for b in range(72, 88):
        fl_ = (b % 4 == 3)
        kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=66)
        kp.hits(at(b), 'X.....x.X..x....' if fl_ else 'X.x.X..xX.x.X..x', 36, vel=100)
        kp.hits(at(b), '....X...' if fl_ else '....X.......X..o', 38, vel=104)
        if fl_:
            fill(kp, b, 2, [38, 38, 50, 50, 48, 47, 45, 43], 0.25, 90, 118)
        if b % 2 == 0:
            ko.add(at(b), 2, 49, 96)
    kp.add(at(72), 3, 49, 112); kp.add(at(80), 3, 49, 116)
    cbdp.add(at(72), 3, 36, 116); cbdp.add(at(80), 3, 36, 116)
    dr(tk, 72, 88, TK2, 42, 98); dr(tg, 72, 88, TG2, 60, 84)
    for b in (75, 79, 83, 87):
        tm.roll(at(b, 2), at(b + 1), 42, 60, 118, 0.125)
        gliss(gi, at(b, 2), 54, 94, pcs=(6, 8, 9, 11, 1))
    km.roll(at(79, 2), at(80), 55, 70, 118, 0.125)
    ost(pp, 72, 80, O2, 54, 81, 74); trem(pp, 80, 88, 56, 81, 3, 70)
    chant(cch, 72, 88, (0, 1.5, 2, 3.5), 54, 65, 92)
    pad(cah, 72, 88, 54, 81, 3, 84); swell(cah, 72, 88, 90, 108)
    pad(v2, 72, 88, 55, 79, 3, 70); pad(vap, 72, 88, 48, 67, 3, 70); pad(hp, 72, 80, 48, 72, 3, 66)
    rf(v2f, 72, 88, '1.5.1.5.1.5.1.5.', 62, 73, vel=76, dur=0.22, use_bass=False)
    rf(vcf, 72, 88, '1.1.1.1.1.1.1.1.', 42, 53, vel=72, dur=0.22, use_bass=False)
    stab(br, 76, 88, 'X.....x.X.....x.', 48, 72, 3, 94, 0.4)
    # calm layer of the climax: erhu with strings, choir oohs, harp and guzheng
    put(ec, F4, 72, M_A.orn(), 4, vel=94); put(ec, F4, 76, M_B.orn(), 4, vel=96)
    put(lvc, F4, 72, M_A, 4, o=1, vel=84); put(lvc, F4, 76, M_B, 4, o=1, vel=86)
    put(dcz, F4, 72, C1T, 8, vel=70)
    put(ec, F4, 80, M_A.orn(), 4, vel=96); put(ec, F4, 84, M_Bh.orn(), 4, vel=98)
    put(lvc, F4, 80, M_A, 4, o=1, vel=88); put(lvc, F4, 84, M_Bh, 4, o=1, vel=90)
    put(cs, F4, 80, C2, 8, o=-1, vel=84)
    cvc = P('counter_vc_c', 'vc', 'calm'); put(cvc, F4, 80, A1.aug(2), 4, o=-1, vel=88); put(cvc, F4, 84, A2.aug(2), 4, o=-1, vel=88)
    pad(sp, 72, 88, 48, 76, 3, 66); swell(sp, 72, 88, 90, 110); pad(co, 72, 88, 52, 79, 3, 62)
    for b in range(72, 88):
        gz.arp(at(b), at(b + 1), bch(b), 54, 81, rate=0.5, vel=58)
        hc.arp(at(b), at(b + 1), bch(b), 66, 96, rate=0.25 if b >= 80 else 0.5, vel=50, pattern='updown')
    dr(tkc, 72, 88, 'X..oX..oX..oX.xx', 42, 62)
    rf(pz, 72, 88, '1...5...1...5...', 42, 53, vel=72, dur=0.4, use_bass=False)
    dr(wb, 64, 88, 'x.o.x.o.x.o.x.o.', 72, 44)

    # ================================================================ 8. SURGE (88-95), E dorian again: the Wei motif in the full band (the storm altars fall); V at the end
    for p_ in (38, 50, 57, 62):
        hit.add(at(88), 2.5, p_, 116)
    ko.add(at(88), 3, 49, 112); cbdp.add(at(88), 3, 36, 116); kp.add(at(88), 3, 49, 112); tk.add(at(88), 2, 38, 112)
    for pt, oo, v_ in ((trp, 0, 110), (lh, -1, 108), (lv, 1, 104)):
        put(pt, E4, 88, CELL, 1, o=oo, vel=v_)
    put(tbn, E3, 88, CELL, 1, vel=108)
    for b0, th, thi in ((89, A1, A1.inv(3)), (91, A2, A2.inv(3))):
        for pt, oo, v_ in ((trp, 0, 108), (lh, -1, 104), (lv, 1, 104), (ec, 0, 98), (lvc, 1, 90), (cvc, -1, 88), (tb_, -2, 98)):
            put(pt, E4, b0, th, 2, o=oo, vel=v_)
        put(su, E4, b0, thi, 2, vel=100)                                          # inverted answer on the suona (the enemy voice, turned round)
        put(cs, E4, b0, thi, 2, o=-1, vel=84)
    for b, k in zip(range(89, 93), (4, 7, 4, 7)):
        put(tbn, E3, b, CELL.dim(2).tr(k), None, vel=104, beat=2)
    for b, ks in ((93, (1, 1)), (94, (4, 4)), (95, (4,))):                       # head cell rising to the dominant
        for j, k in enumerate(ks):
            for pt, oo, v_ in ((trp, 0, 106), (lh, -1, 100), (lv, 1, 104), (su, 0, 100), (ec, 0, 94), (lvc, 1, 88)):
                put(pt, E4, b, HEAD.tr(k), None, o=oo, vel=v_, beat=2 * j)
    for pt, oo, v_ in ((trp, 0, 108), (lh, -1, 102), (lv, 1, 106), (ec, 0, 94), (lvc, 1, 90)):
        put(pt, E4, 95, Th("5'/2"), None, o=oo, vel=v_, beat=2)
    for g_ in (gd, gd2):
        rf(g_, 88, 96, '1..1..1.1..1..1.', 40, 51, vel=100, dur=0.45, chord=True, use_bass=False)
    rf(gm, 88, 96, None, 40, 51, vel=92, use_bass=False, pats=[RG, RG, RJ, RS, RG, RG, RJ, RS])
    rf(bp, 88, 96, None, 28, 39, vel=92, dur=0.4, pats=[BB, BC, BB, BA])
    rf(bs, 88, 96, '1...............', 28, 39, vel=84, dur=3.8)
    rf(tb_, 88, 89, '1.......8.......', 28, 39, vel=84, dur=1.9); rf(tb_, 93, 96, '1.......8.......', 28, 39, vel=84, dur=1.9)
    for b in range(88, 96):
        fl_ = (b % 4 == 3)
        kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=66)
        kp.hits(at(b), 'X.....x.X..x....' if fl_ else 'X.x.X..xX.x.X..x', 36, vel=100)
        kp.hits(at(b), '....X...' if fl_ else '....X.......X..o', 38, vel=104)
        if fl_:
            fill(kp, b, 2, [38, 38, 50, 50, 48, 47, 45, 43], 0.25, 90, 118)
    dr(tk, 88, 96, TK2, 40, 98); dr(tg, 88, 96, TG2, 60, 84)
    for b in (91, 95):
        tm.roll(at(b, 2), at(b + 1), 40, 60, 118, 0.125)
        gliss(gi, at(b, 2), 52, 92)
    km.roll(at(95, 2), at(96), 55, 70, 118, 0.125)
    ost(pp, 88, 96, O2, 52, 79, 74)
    chant(cch, 88, 96, (0, 1.5, 2, 3.5), 52, 63, 92)
    pad(cah, 88, 96, 52, 79, 3, 84); swell(cah, 88, 96, 92, 108)
    pad(v2, 88, 96, 55, 79, 3, 70); pad(vap, 88, 96, 48, 67, 3, 70); pad(hp, 88, 96, 48, 72, 3, 66)
    rf(v2f, 88, 96, '1.5.1.5.1.5.1.5.', 62, 73, vel=76, dur=0.22, use_bass=False)
    rf(vcf, 88, 96, '1.1.1.1.1.1.1.1.', 40, 51, vel=72, dur=0.22, use_bass=False)
    stab(br, 88, 96, 'X.....x.X.....x.', 48, 72, 3, 94, 0.4)
    pad(sp, 88, 96, 48, 76, 3, 66); swell(sp, 88, 96, 92, 110); pad(co, 88, 96, 52, 79, 3, 62)
    for b in range(88, 96):
        gz.arp(at(b), at(b + 1), bch(b), 52, 79, rate=0.5, vel=58)
        hc.arp(at(b), at(b + 1), bch(b), 64, 96, rate=0.25, vel=50, pattern='updown')
    dr(tkc, 88, 96, 'X..oX..oX..oX.xx', 40, 62)
    rf(pz, 88, 96, '1...5...1...5...', 40, 51, vel=72, dur=0.4, use_bass=False)
    dr(wb, 88, 96, 'x.o.x.o.x.o.x.o.', 72, 44)

    # ================================================================ 9. CODA (96-107): the glow after the fire; theme B in E major; B pedal and the Wei cell, turnaround into the E drone
    for p_ in (40, 52, 59, 64):
        hit.add(at(96), 2.5, p_, 118)
    ko.add(at(96), 4, 49, 104); cbdp.add(at(96), 4, 36, 110); tk.add(at(96), 2, 40, 110)
    put(ei, I4, 96, Th("3'/2 1'/2 | 2'/2 5/2"), 2, vel=86); put(ec, I4, 96, Th("3'/2 1'/2 | 2'/2 5/2"), 2, vel=80)
    put(ei, I4, 98, B_END.orn(), 6, vel=76); put(ec, I4, 98, B_END.orn(), 6, vel=74)
    lv.harmonize(ei, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-24, t0=at(98), t1=at(104))
    vc1.harmonize(ec, h, below=False, lo_gap=3, hi_gap=9, vel_delta=-18, t0=at(98), t1=at(104))
    put(hn, E4, 104, CELL, 1, o=-1, vel=60); hn.add(at(105), 12, 47, 56)
    put(xi, E4, 104, CELL, 1, vel=58); xi.add(at(105), 12, 59, 50)
    pad(vp, 96, 108, 40, 64, 2, 46); swell(vp, 96, 108, 95, 75)
    pad(hp, 96, 104, 48, 70, 3, 50); swell(hp, 96, 104, 95, 70)
    pad(v2, 96, 104, 55, 79, 3, 50); swell(v2, 96, 104, 95, 70)
    pad(sp, 96, 108, 48, 76, 3, 48); swell(sp, 96, 108, 95, 75)
    pad(co, 96, 104, 52, 79, 3, 44)
    dr(tk, 98, 104, 'X.......o.......', 40, 66); dr(tk, 104, 108, 'X...............', 35, 58)
    dr(tkc, 98, 108, 'X..o............', 40, 44)
    dr(tg, 104, 107, 'o...o...o...o...', 60, 40)
    tm.roll(at(107, 0), at(108), 35, 30, 92, 0.125)
    tkc.add(at(107, 3), 1, 35, 70)
    rf(tb_, 96, 108, '1...............', 30, 41, vel=56, dur=3.8)
    dr(wb, 102, 108, 'x...x...x...x...', 72, 34)
    for b in range(96, 108):
        pluck(gz, b, b + 1, 52, 79, 1.0, 36)
        hc.arp(at(b), at(b + 1), bch(b), 60, 91, rate=0.5, vel=34)
    bl.add(at(98), 4, 83, 46); bl.add(at(102), 4, 76, 42); bl.add(at(106), 4, 71, 40)
    def prun(b, beat, up, pcs):                                   # pipa scale run (16 sixteenths) replaces the ostinato for two beats
        t0 = at(b, beat)
        pp.notes = [x for x in pp.notes if not (t0 - 1e-6 <= x[0] < t0 + 2.0)]
        pool = [q for q in range(52, 92) if q % 12 in pcs][:16]
        pp.run(t0, pool if up else pool[::-1], 0.125, 60, 104, 0.35)
    for b, up in ((19, True), (47, True)):
        prun(b, 2, up, (4, 7, 9, 11, 2))
    for b, up in ((77, False), (85, True)):
        prun(b, 2, up, (6, 9, 11, 1, 4))
    cbc = P('cb_c', 'cb', 'calm')                     # calm layer: a low string line so the layer has a floor
    rf(cbc, 8, 108, None, 28, 39, vel=70, dur=3.8, pats=['1...............'])
    for p_, g_ in {'gtr_dist': -4, 'gtr_dist2': -4, 'gtr_mute': -2, 'pipa_ost': -3, 'lead_suona': -2, 'counter_suona': -2, 'bass_pick': 4, 'bass_syn': 4, 'tuba_bass': 3,
                   'reeds': 16, 'rain': 14, 'drops': 18, 'counter_dizi_i': -2, 'lead_erhu_h': -2, 'lead_erhu_c': -2, 'counter_dizi_c': -2, 'cb_c': 8, 'drone_cb': 4, 'lead_flute': -2, 'lead_trumpet': -1}.items():
        s.parts[p_].gain = g_

    # ---- vibrato on the solo lines
    for p_, d_, dp in ((ec, 1.0, 64), (ei, 1.0, 60), (hv, 1.0, 50), (su, 1.5, 40), (csu, 1.5, 40), (dz, 1.5, 38), (dcz, 1.5, 36), (hn, 2.0, 50), (hci, 2.0, 50)):
        p_.auto_vib(d_, dp)
    s.notes['form'] = ('marsh 0-7 (night: E pedal, wind in the reeds, muted taiko, far horn call A1/A2 on horn + xiao, rising Wei cell, riser into the march) | march 8-23 (M on erhu, then suona '
                       'with erhu thirds; pipa 16ths, tanggu rolls, taiko; Wei horns double M from 16; chant 20-23) | ambition 24-35 (rit. to 108; theme B in E major on erhu/violins = Cao Cao, '
                       'Wei A1+A2 in major on dizi 32-35) | gale 36-51 (horns + suona + erhu carry M, then violins+flute with C1 on the suona; rhythm section: chug, bass, kit from 48) | '
                       'storm 52-63 (thunder-stroke dialogue: head cell vs Wei cell in diminution 52-55; E-pedal lull 56-59 with wind, rain, drops, far thunder, A1 augmented on erhu and B inverted; '
                       'regather 60-63) | fuse 64-71 (B pedal then C# pedal, accelerating rolls, push 126->134, general pause bar 71) | fire 72-87 (F# dorian; M on horn+suona+violins, '
                       'then trumpet+violins; C1 then C2; Wei A2, A2 inverted, cell, A1/A2 augmented in trombones; driving 16ths, brass, guitars) | surge 88-95 (E dorian; Wei A1/A2 on trumpet+horn+violins, '
                       'A1/A2 in the tuba, inverted answers on suona + cello, head cell rising to V) | coda 96-107 (theme B in E major, B pedal, Wei cell, timpani roll into the E drone)')
    s.notes['development'] = ('M: sequence (head cell 52-55, 60-61, 93-95), fragmentation (head, bars 52-63), diminution (head 60-61), key change (E dorian -> F# dorian fire 72-87, back to E dorian in the surge), '
                              'instrument rotation (erhu 8, suona 12/36/72, horns 16/36/72, violins+flute 44, trumpet 80); C1 countermelody (16-23 dizi calm, 36-43 dizi, 44-51 suona, 72-79 dizi); '
                              'C2 slow horn line vs M (80-87); B: inversion (56-59), mode change to E major (24-31, 98-103); Wei motif: A1/A2 horn+xiao (1-4), cell rising (5-7), A1/A2 major on dizi (32-35), '
                              'cell in diminution in trombone (39,43,47,51,52-55,76-79,89-92), A1 augmented on erhu (56-59), cell sequence trumpet (64-71), A2 + A2 inverted trombones (72-75), '
                              'A1/A2 augmented (80-87), full-band A1/A2 + tuba statement + inverted answers (89-92), cell on the B pedal (104); '
                              'harmony: E pedal over moving upper chords (0-7, 56-59), E major mixture (24-35, 96-103), deceptive B-C (51-52) and C#7sus4-D (87-88), quartal Eq4 (60), '
                              'B then C# dominant pedals (64-71), F# dorian modulation, V of E at the end of the surge; rhythm: tanggu/taiko march, kit_power rock march, stop-time dialogue 52-55, '
                              'single-drum lull 56-58, snare/timp rolls accelerating 66-70, double-time fire and surge; tempo 120/108/120/126/134/112/120')
    return s

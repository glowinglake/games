"""battle_03  guandu (200): night raid on the Wuchao granary, fire and ash.  F# aeolian (A major for the last statement), 4/4, 104-124 bpm, about 3:10.
Themes (original except the Wei motif of motifs.py):
  FR  the fire theme (8 bars, 'i VI VII i | i iv v i'): driving dotted-sixteenth figure, trumpets + violins -> horns + suona -> violins/horns/trumpets (F# aeolian) -> A major
  B   'ash': slow lament (8 bars), erhu, in the bridge, the coda and under the second climax statement
  C3  countermelody to FR (dizi, then violins)
  WEI the kingdom motif: cell on pizzicato basses (stealth, bridge, coda), A1/A2 on horns (creep), trombones under FR (raid), sequence/inversion (middle), B in the low brass (middle),
      augmented/inverted in the climax, A1 in A major in the last statement
Form: stealth 12 | creep 8 | raid 16 | middle 16 | bridge 8 | build 4 | climax 16 | ash 8 = 88 bars."""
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



W = motifs.WEI
# ------------------------------------------------------------------ themes (scale degrees of F# aeolian; 1 = F#)
FR = Th("1/.75 1/.25 5/.5 5/.5 1'/1 7/.5 5/.5 | 6/.75 6/.25 1'/.5 1'/.5 3'/1 2'/.5 1'/.5 | 7/.75 7/.25 2'/.5 2'/.5 4'/1 3'/.5 2'/.5 | 1'/1.5 7/.5 5/2 | "
        "1/.75 1/.25 5/.5 5/.5 1'/1 7/.5 5/.5 | 4/.75 4/.25 6/.5 6/.5 1'/1 7/.5 6/.5 | 5/.75 5/.25 7/.5 7/.5 2'/1 1'/.5 7/.5 | 1/4")
HEAD = FR.sl(0, 7)                                           # head figure of FR (one bar)
B_ASH = Th("3/2 5/1 6/1 | 5/3 3/1 | 4/2 3/1 2/1 | 1/4 | 6/2 5/1 3/1 | 2/3 3/1 | 4/1 3/1 2/1 7,/1 | 1/4")
C3 = Th("3'/2 5'/1 3'/1 | 4'/2 6'/1 4'/1 | 5'/2 7'/1 5'/1 | 3'/4 | 3'/2 5'/1 7'/1 | 6'/2 4'/2 | 7'/2 5'/1 7'/1 | 5'/4")
C3T, C3T4 = C3.sm([9, 18], 't'), C3.sl(0, 10).sm([9], 't')        # same countermelody with a cadence trill (dizi)
WA1, WA2, WB = Th(W['A1']), Th(W['A2']), Th(W['B'])
WCELL = Th(W['cell'] + ' r/1')                               # the dotted fanfare cell, one bar
WCELL_I = Th(W['cell'])                                       # 3 beats
TICK = ['1.5.1.5.1.5.1.5.', '1.5.1.5.1.8.1.5.', '1.5.1.5.1.5.4.5.', '1.5.1.8.1.5.1.5.']
RIFF_A, RIFF_B, RIFF_C = '1111111111111111', '1.11.11.1.11.11.', '1..1..1.1..1..1.'
TK2 = 'X..oX..oX..oX.xx'
TG2 = 'xoxxxoxxxoxxxoxx'
TG1 = 'x.ox.xo.x.ox.xox'
OFF = {'1': 0, '2': 2, '4': 5, '5': 7, '6': 9, '8': 12, '9': 14, 'o': -12, 'u': 19, 'f': -5, 'w': 10, 'm': 1, 't': 6, 'v': -2, 'l': -1}


def build():
    s = Score('battle_03', 'F# aeolian', 104, title='Guandu: the fire at Wuchao', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'wei', 2, True, 7.0, 'hall', -8.0
    for nm, nb in [('stealth', 12), ('creep', 8), ('raid', 16), ('middle', 16), ('bridge', 8), ('build', 4), ('climax', 16), ('ash', 8)]:
        s.section(nm, nb)
    s.allowed_pcs = {1, 2, 3, 4, 6, 8, 9, 11}                          # F# aeolian + A major (G#, C#, D#?) : F# G# A B C# D E, plus D# (A major seventh colour, E7)
    h = s.harmony
    FRC = ['F#m', 'D', 'E', 'F#m', 'F#m', 'Bm', 'C#m', 'F#m']
    chords = (['F#5'] * 7 + ['E/F#', 'F#m', 'D/F#', 'F#m', 'C#m/F#'] +                                          # stealth 0-11
              ['F#m', 'D/F#', 'F#m', 'C#m/F#', 'Bm/F#', 'E/F#', 'C#sus4/F#', 'C#7sus4'] +                           # creep 12-19
              FRC + FRC +                                                                                         # raid 20-35
              ['F#m', 'G#dim', 'A', 'Bm', 'C#m', 'D', 'E', 'F#m'] + ['F#m', 'D', 'F#m', 'C#m'] +                  # middle 36-47: rising triads, then Wei A1/A2
              [[(0, 'F#m'), (3, 'E')], [(0, 'D'), (3, 'F#m')], [(0, 'Bm'), (2, 'E'), (3, 'D')], 'F#m'] +          # middle 48-51: Wei B
              [[(0, 'F#m'), (3, 'D')], 'F#m', 'Bm', 'F#m', [(0, 'D'), (2, 'F#m')], [(0, 'E'), (3, 'F#m')], [(0, 'Bm'), (2, 'E')], 'F#m'] +   # bridge 52-59 (B ash)
              ['C#sus4', 'C#7sus4', 'C#sus4', 'C#7sus4'] +                                                         # build 60-63
              FRC + ['A', 'F#m', 'E7', 'A', 'A', 'D', 'E', 'A'] +                                                  # climax 64-79 (F# aeolian, then A major)
              [[(0, 'F#m'), (3, 'D')], 'F#m', 'Bm', 'F#m', [(0, 'D'), (2, 'F#m')], [(0, 'E'), (3, 'F#m')], 'Bm/F#', 'C#7sus4'])   # ash 80-87 (B ash bars 1-6, then back to the dominant)
    assert len(chords) == s.total_bars, len(chords)
    h.add(0, chords)
    sc4, sc3, sa = Scale('F#', 'aeolian', 4), Scale('F#', 'aeolian', 3), Scale('A', 'ionian', 4)
    P = s.part
    at = s.at
    T = s.tempo
    T.ramp(at(12), at(20), 104, 114); T.ramp(at(20), at(36), 114, 118); T.set(at(36), 118)
    T.ramp(at(50), at(54), 118, 100); T.set(at(54), 100)
    T.ramp(at(60), at(64), 100, 122); T.set(at(64), 120)
    T.ramp(at(72), at(80), 120, 126); T.set(at(80), 112)
    T.ramp(at(80), at(86), 112, 92); T.ramp(at(86), at(88), 92, 104)
    s.set_macro('int', [(0, .62), (6, .68), (11, .76), (12, .80), (19, .92), (20, .96), (35, .98), (36, 1.0), (50, 1.0), (52, .70), (59, .74), (60, .84), (63, 1.0),
                        (64, 1.0), (79, 1.0), (80, .80), (84, .68), (88, .62)])
    s.set_macro('calm', [(0, .62), (6, .68), (11, .76), (12, .80), (19, .90), (20, .93), (35, .95), (36, .97), (50, .97), (52, .70), (59, .74), (60, .84), (63, .95),
                         (64, 1.0), (79, 1.0), (80, .82), (84, .68), (88, .62)])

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
                p = nr - 1 if ch == 'a' else nr + 1 if ch == 'b' else (r - 2 if (r - 2) % 12 in s.allowed_pcs else r - 1) if ch == 's' else (r + 5 if (r + 5) % 12 in s.allowed_pcs else r + 7) if ch == 'd' else r + third(c) if ch == '3' else r + (11 if 11 in c.iv else 10) if ch == '7' else r + OFF[ch]
                while p < part.inst['lo']:
                    p += 12
                v = vel + (accent if i % acc_n == 0 else 0)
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

    def pluck(part, b0, b1, lo, hi, rate=1.0, vel=46, pattern='updown', dur=0.8, i0=0):
        """arpeggio that follows the chord at each note, short notes (plucked strings decay by themselves)"""
        t, i, t1 = at(b0), i0, at(b1)
        while t < t1 - 1e-6:
            ps = h.at(t + 0.01).tones_in(lo, hi)
            seq = ps + ps[-2:0:-1] if pattern == 'updown' else ps
            part.add(t, dur, seq[i % len(seq)], vel + (3 if i % len(seq) == 0 else 0))
            t += rate
            i += 1

    def gliss(part, t, lo, hi, step=0.125, v0=50, v1=96, pcs=(4, 7, 9, 11, 2)):
        part.run(t, [p for p in range(lo, hi + 1) if p % 12 in pcs], step, v0, v1)


    # ================================================================ 1. STEALTH (0-11): drone, ticking woodblock and muted pipa, pizzicato Wei cell, bells
    dc_ = P('drone_cb', 'cb', 'both'); dc_.add(at(0), 48, 30, 64); dc_.dyn([(at(0), 80), (at(12), 105)])
    bsy = P('bass_syn', 'bass_syn', 'int'); bsy.add(at(0), 48, 30, 62)
    wb = P('woodblock', 'woodblock', 'both'); dr(wb, 2, 12, 'x.x.x.x.x.x.x.x.', 72, 34)
    tp = P('temple', 'temple', 'both'); dr(tp, 4, 12, '..o...o...o...o.', 61, 44)
    bl = P('bells', 'bells', 'both')
    for b, p_ in ((0, 66), (4, 73), (8, 78), (10, 66)):
        bl.add(at(b), 6, p_, 52)
    vcp = P('vc_pizz_c', 'vc_pizz', 'calm'); cbp = P('cb_pizz', 'cb_pizz', 'int')
    for b in (4, 6, 8, 10):
        put(vcp, sc3, b, WCELL, 1, o=-1, vel=70); put(cbp, sc3, b, WCELL, 1, o=-1, vel=74)
    for b, k in ((5, 3), (7, 4), (9, 1), (11, 3)):
        put(vcp, sc3, b, WCELL.tr(k), 1, o=-1, vel=64); put(cbp, sc3, b, WCELL.tr(k), 1, o=-1, vel=68)
    xi = P('lead_xiao', 'xiao', 'calm'); put(xi, sc4, 8, WA1, 2, vel=50); put(xi, sc4, 10, WA2, 2, vel=52)
    hn = P('lead_horn_i', 'horn_solo', 'int'); put(hn, sc4, 8, WA1, 2, o=-1, vel=54); put(hn, sc4, 10, WA2, 2, o=-1, vel=56)
    sp = P('str_pad', 'str_ens', 'calm'); pad(sp, 0, 12, 42, 70, 3, 38); swell(sp, 0, 12, 80, 105)
    vp = P('vc_pad', 'vc', 'int'); pad(vp, 0, 12, 36, 60, 2, 40); swell(vp, 0, 12, 80, 105)
    gz = P('guz_c', 'guzheng', 'calm')
    for b in range(2, 12):
        pluck(gz, b, b + 1, 72, 96, 2.0, 38, i0=b * 2)
    pp = P('pipa_ost', 'pipa', 'int'); rf(pp, 4, 12, None, 54, 65, vel=30, dur=0.2, pats=TICK)
    chm = P('choir_men', 'choir_low', 'int')
    for p_ in (42, 54):
        chm.add(at(4), 32, p_, 40)
    swell(chm, 4, 12, 70, 100)
    tkc = P('taiko_c', 'taiko', 'calm'); tk = P('taiko', 'taiko', 'int'); tg = P('tanggu', 'tanggu', 'int'); tm = P('timp', 'timp', 'int')
    dr(tkc, 8, 12, 'X...............', 42, 36); dr(tk, 8, 12, 'X...............', 42, 40); dr(tg, 8, 11, 'o...............', 60, 34)
    tm.roll(at(11, 2), at(12), 42, 30, 80, 0.125)
    cbc = P('cb_c', 'cb', 'calm'); rf(cbc, 4, 12, None, 30, 41, vel=60, dur=3.8, pats=['1...............'])

    # ================================================================ 2. CREEP (12-19): Wei A1/A2 on horns/erhu, then the cell climbing; tremolo, heartbeat, rolls
    ec = P('lead_erhu_c', 'erhu', 'calm'); ei = P('lead_erhu_i', 'erhu_v', 'int')
    put(ec, sc4, 12, WA1, 2, vel=54); put(ec, sc4, 14, WA2, 2, vel=62)
    put(hn, sc4, 12, WA1, 2, o=-1, vel=62); put(hn, sc4, 14, WA2, 2, o=-1, vel=70)
    tbn = P('lead_tbn', 'trombone', 'int'); tub = P('lead_tuba', 'tuba', 'int'); trp = P('lead_trumpet', 'trumpet', 'int')
    for k, kk in enumerate((0, 1, 4, 7)):                                  # long note of the cell = a chord tone of Bm/F#, E/F#, C#sus4/F#, C#7sus4
        put(ec, sc4, 16 + k, WCELL.tr(kk), 1, vel=70 + 4 * k)
        put(tbn, sc4, 16 + k, WCELL.tr(kk), 1, o=-1, vel=78 + 5 * k)
    vct = P('vc_trem', 'vc_trem', 'int'); trem(vct, 12, 20, 42, 66, 2, 44); swell(vct, 12, 20, 60, 105)
    vtc = P('vn_trem_c', 'vn_trem', 'calm'); trem(vtc, 12, 20, 55, 78, 2, 40); swell(vtc, 12, 20, 60, 100)
    pad(sp, 12, 20, 42, 70, 3, 44); swell(sp, 12, 20, 80, 105)
    pad(vp, 12, 20, 36, 60, 2, 46)
    hc = P('harp_c', 'harp', 'calm')
    for b in range(12, 20):
        hc.arp(at(b), at(b + 1), bch(b), 54, 90, rate=0.5, vel=36 + 2 * (b - 12), pattern='up')
    dr(wb, 12, 18, 'x.x.x.x.x.x.x.x.', 72, 38); dr(wb, 18, 20, 'xxxxxxxxxxxxxxxx', 72, 44)
    dr(tkc, 12, 16, 'X.......X.......', 42, 40); dr(tkc, 16, 20, 'X...X...X...X...', 42, 48)
    dr(tk, 12, 16, 'X.......X.......', 42, 50); dr(tk, 16, 20, 'X...X...X...X...', 42, 62)
    dr(tg, 14, 20, 'o...o...o...o.o.', 60, 40)
    km = P('kit_march', 'kit_march', 'int'); km.roll(at(18), at(20), 55, 36, 100, 0.125)
    tm.roll(at(14, 2), at(15), 42, 30, 70, 0.125); tm.roll(at(17, 2), at(18), 42, 40, 90, 0.125); tm.roll(at(19), at(20), 42, 50, 118, 0.125)
    rv = P('revcym', 'revcym', 'int'); rv.add(at(16), 16, 60, 70)
    rf(cbc, 12, 20, None, 30, 41, vel=64, dur=1.9, pats=['1.......5.......'])
    rf(pp, 12, 20, None, 54, 65, vel=34, dur=0.2, pats=TICK)
    hp = P('horn_pad', 'horn', 'int'); pad(hp, 16, 20, 42, 66, 3, 50); swell(hp, 16, 20, 70, 105)

    # ================================================================ 3. RAID (20-35): the eruption; FR on trumpets + violins, then horns + suona; Wei A1/A2 in trombone + tuba under it; C3 on the dizi
    hit = P('orch_hit', 'orch_hit', 'int')
    for p_ in (42, 54, 61, 66):
        hit.add(at(20), 2.5, p_, 122)
    cbdp = P('cbd', 'cbd', 'int'); ko = P('kit_orch', 'kit_orch', 'int'); kp = P('kit_power', 'kit_power', 'int')
    cbdp.add(at(20), 3, 36, 120); ko.add(at(20), 4, 49, 114); kp.add(at(20), 3, 49, 118); tk.add(at(20), 2, 42, 118)
    lv = P('lead_vn1_i', 'vn1', 'int'); lh = P('lead_horn', 'horn', 'int'); su = P('lead_suona', 'suona', 'int'); dz = P('counter_dizi_i', 'dizi', 'int')
    put(trp, sc4, 20, FR, 8, vel=100); put(lv, sc4, 20, FR, 8, o=1, vel=96)
    put(lh, sc4, 28, FR, 8, o=-1, vel=100); put(su, sc4, 28, FR.orn(), 8, vel=100); put(trp, sc4, 28, C3, 8, o=-1, vel=84)
    put(dz, sc4, 28, C3T, 8, vel=80)
    for b0 in (20, 24):
        put(tbn, sc4, b0, WA1, 2, o=-1, vel=104); put(tbn, sc4, b0 + 2, WA2, 2, o=-1, vel=104)
        put(tub, sc4, b0, WA1, 2, o=-2, vel=106); put(tub, sc4, b0 + 2, WA2, 2, o=-2, vel=106)
    for b0 in (28, 32):
        put(tbn, sc4, b0, WA1, 2, o=-1, vel=104); put(tbn, sc4, b0 + 2, WA2, 2, o=-1, vel=104)
        put(tub, sc4, b0, WA1, 2, o=-2, vel=106); put(tub, sc4, b0 + 2, WA2, 2, o=-2, vel=106)
    # calm: erhu carries FR, violins the Wei motif
    put(ec, sc4, 20, FR.orn(), 8, vel=92); lvc = P('lead_vn1_c', 'vn1', 'calm'); put(lvc, sc4, 28, FR, 8, o=1, vel=84)
    cvc = P('counter_vc_c', 'vc', 'calm')
    for b0 in (20, 24, 28, 32):
        put(cvc, sc4, b0, WA1, 2, o=-1, vel=82); put(cvc, sc4, b0 + 2, WA2, 2, o=-1, vel=82)
    dcz = P('counter_dizi_c', 'dizi', 'calm'); put(dcz, sc4, 28, C3T, 8, vel=66)
    gm = P('gtr_mute', 'gtr_mute', 'int'); gd = P('gtr_dist', 'gtr_dist', 'int'); gd2 = P('gtr_dist2', 'gtr_dist2', 'int')
    rf(gm, 20, 36, None, 36, 47, vel=88, use_bass=False, pats=[RIFF_A, RIFF_A, RIFF_B, RIFF_A, RIFF_A, RIFF_B, RIFF_A, RIFF_B])
    for g_ in (gd, gd2):
        rf(g_, 20, 36, RIFF_C, 42, 53, vel=98, dur=0.45, chord=True, use_bass=False)
    bp = P('bass_pick', 'bass_pick', 'int'); BA, BB = '1.1.s.1.8.1.5.a.', '1..1..1.m..1.5a.'
    rf(bp, 20, 36, None, 30, 41, vel=94, dur=0.4, pats=[BA, BB])
    for b in range(20, 36):
        fl_ = (b % 4 == 3)
        kp.hits(at(b), 'x.x.x.x.x.x.x.x.' if not fl_ else 'x.x.x.x.', 42, vel=66)
        kp.hits(at(b), 'X..xX..xX..xX.x.' if not fl_ else 'X..xX...', 36, vel=102)
        kp.hits(at(b), '....X.......X...' if not fl_ else '....X...', 38, vel=106)
        if fl_:
            fill(kp, b, 2, [38, 38, 50, 48, 47, 45, 43, 41], 0.25, 90, 118)
    kp.add(at(28), 3, 49, 112); ko.add(at(28), 3, 49, 104)
    dr(tk, 20, 36, TK2, 42, 98); dr(tg, 20, 36, TG2, 60, 80)
    for b in (23, 27, 31, 35):
        tm.roll(at(b, 2), at(b + 1), 42, 60, 118, 0.125)
    gi = P('guz_i', 'guzheng', 'int')
    for b in (23, 27, 31, 35):
        gliss(gi, at(b, 2), 54, 92, pcs=(6, 9, 11, 1, 4))
    ost(pp, 20, 28, [0, 3, 4, 3, 0, 3, 4, 3, 0, 3, 5, 3, 4, 3, 2, 3], 54, 79, 70); ost(pp, 28, 36, [0, 2, 3, 2, 4, 2, 3, 2, 0, 2, 3, 2, 5, 4, 3, 2], 54, 79, 74)
    v2 = P('vn2_pad', 'vn2', 'int'); vap = P('va_pad', 'va', 'int'); cah = P('choir_ah', 'choir', 'int'); cch = P('choir_ch', 'choir_low', 'int')
    pad(v2, 20, 36, 55, 79, 3, 66); pad(vap, 20, 36, 48, 67, 3, 66); pad(hp, 20, 36, 42, 66, 3, 62); pad(vp, 20, 36, 36, 60, 2, 60)
    pad(cah, 28, 36, 54, 79, 3, 70)
    chant(cch, 20, 36, (0, 2), 42, 59, 92)
    vcf = P('vc_fast', 'vc_fast', 'int'); rf(vcf, 20, 36, '1.1.1.1.1.1.1.1.', 42, 53, vel=70, dur=0.22, use_bass=False)
    br = P('brass', 'brass', 'int'); stab(br, 28, 36, 'X.....x.X.....x.', 48, 72, 3, 90, 0.4)
    # calm bed of the raid
    pad(sp, 20, 36, 42, 70, 3, 58); swell(sp, 20, 36, 90, 105)
    coo = P('choir_oo', 'choir_ooh', 'calm'); pad(coo, 24, 36, 54, 79, 3, 54)
    for b in range(20, 36):
        hc.arp(at(b), at(b + 1), bch(b), 54, 91, rate=0.5, vel=48, pattern='updown')
        pluck(gz, b, b + 1, 54, 82, 1.0, 50, i0=b * 3)
    pz = P('vc_pizz_c2', 'vc_pizz', 'calm'); rf(pz, 20, 36, '1...5...1...5...', 42, 53, vel=72, dur=0.4)
    dr(tkc, 20, 36, TK2, 42, 62); dr(wb, 20, 36, 'x.o.x.o.x.o.x.o.', 72, 44)
    rf(cbc, 20, 36, None, 30, 41, vel=72, dur=0.95, pats=['1...5...s...5...', '1...d...s...d...'])

    # ================================================================ 4. MIDDLE (36-51): relentless; the head of FR climbs the scale (rising triads, moving bass), then Wei A1/A2 and B in the low brass with drop-outs
    for k in range(8):
        put(lv, sc4, 36 + k, HEAD.tr(k), 1, vel=100 + k)
        put(su, sc4, 36 + k, HEAD.tr(k), 1, vel=100 + k)
        put(trp, sc4, 36 + k, HEAD.tr(k), 1, o=(0 if k < 7 else -1), vel=102)
        put(ec, sc4, 36 + k, HEAD.tr(k), 1, vel=88 + k)
    put(lvc, sc4, 36, HEAD.tr(0), 1, o=1, vel=80)
    for part, o_ in ((lh, 0), (tbn, -1), (tub, -2)):
        put(part, sc4, 44, WA1, 2, o=o_, vel=104); put(part, sc4, 46, WA2, 2, o=o_, vel=104)
        put(part, sc4, 48, WB, 4, o=o_ - 1 if o_ == 0 else o_ - 1 if o_ == -2 else o_, vel=106)
    put(lv, sc4, 44, HEAD.inv(4), 1, vel=96); put(lv, sc4, 46, HEAD.inv(4).tr(-1), 1, vel=96)
    put(lv, sc4, 48, C3.sl(0, 10), 4, vel=92); put(dz, sc4, 48, C3T4, 4, vel=84)
    put(ec, sc4, 44, WA1, 2, vel=84); put(ec, sc4, 46, WA2, 2, vel=84); put(dcz, sc4, 48, C3T4, 4, vel=70)
    put(cvc, sc4, 44, WA1, 2, o=-1, vel=84); put(cvc, sc4, 46, WA2, 2, o=-1, vel=84); put(cvc, sc4, 48, WB, 4, o=-1, vel=84)

    def half(part, b, lo, hi, vel, bass=False):                 # two beats of 16ths, then silence (drop-out)
        part.hits(at(b), 'xxxxxxxx', rootp(bch(b), lo, hi, bass), vel=vel)
    rf(gm, 36, 47, None, 36, 47, vel=92, use_bass=False, pats=[RIFF_A, RIFF_B] * 6)
    rf(gm, 48, 51, None, 36, 47, vel=90, use_bass=False, pats=[RIFF_C, RIFF_B, RIFF_C])
    half(gm, 47, 36, 47, 96); half(gm, 51, 36, 47, 96)
    for g_ in (gd, gd2):
        rf(g_, 36, 47, RIFF_C, 42, 53, vel=98, dur=0.45, chord=True, use_bass=False); rf(g_, 48, 51, '1.......1.......', 42, 53, vel=98, dur=0.9, chord=True, use_bass=False)
    rf(bp, 36, 44, None, 30, 41, vel=98, dur=0.4, pats=['1.1.1.1.1.1.1.1.'])
    rf(bp, 44, 47, None, 30, 41, vel=94, dur=0.4, pats=[BA, BB]); rf(bp, 48, 51, None, 30, 41, vel=94, dur=0.4, pats=[BA, BB, BA])
    half(bp, 47, 30, 41, 100, True); half(bp, 51, 30, 41, 100, True)
    for b in range(36, 52):
        if b in (47, 51):
            kp.hits(at(b), 'x.x.x.x.', 42, vel=66); kp.hits(at(b), 'X.xxX...', 36, vel=104); kp.hits(at(b), '....X...', 38, vel=108)
            fill(kp, b, 2, [38, 38, 50, 48], 0.25, 96, 120)
        elif b < 44:
            kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=68); kp.hits(at(b), 'X..xX..xX..xX.x.', 36, vel=104); kp.hits(at(b), '....X.......X...', 38, vel=108)
        else:
            kp.hits(at(b), 'x.x.x.x.x.x.x.x.', 42, vel=62); kp.hits(at(b), 'X.......X.....x.', 36, vel=100); kp.hits(at(b), '........X.......', 38, vel=104)
    kp.add(at(36), 3, 49, 110); kp.add(at(44), 3, 49, 112); kp.add(at(48), 3, 49, 110); ko.add(at(44), 3, 49, 104)
    dr(tk, 36, 44, TK2, 42, 100); dr(tk, 44, 47, 'X.......X.......', 42, 96); dr(tk, 48, 51, 'X.......X.......', 42, 96)
    dr(tg, 36, 44, TG2, 60, 82); dr(tg, 44, 47, TG1, 60, 76); dr(tg, 48, 51, TG1, 60, 76)
    for b in (43, 47, 51):
        tm.roll(at(b, 2), at(b + 1), 42, 60, 118, 0.125)
        gliss(gi, at(b, 2), 54, 94, pcs=(6, 9, 11, 1, 4))
    ost(pp, 36, 44, [0, 0, 3, 0, 4, 0, 3, 0, 0, 0, 3, 0, 5, 4, 3, 0], 54, 79, 76); ost(pp, 44, 52, [0, 3, 4, 3, 0, 3, 4, 3, 0, 3, 5, 3, 4, 3, 2, 3], 54, 79, 72)
    pad(v2, 36, 52, 55, 79, 3, 66); pad(vap, 36, 52, 48, 67, 3, 66); pad(hp, 36, 52, 42, 66, 3, 62); pad(vp, 36, 52, 36, 60, 2, 60)
    pad(cah, 44, 52, 54, 79, 3, 66)
    chant(cch, 36, 52, (0, 2), 42, 59, 92)
    rf(vcf, 36, 52, '1.1.1.1.1.1.1.1.', 42, 53, vel=72, dur=0.22, use_bass=False)
    stab(br, 36, 44, 'X.....x.X.....x.', 48, 72, 3, 88, 0.4)
    # calm
    pad(sp, 36, 52, 42, 70, 3, 58); pad(coo, 36, 52, 54, 79, 3, 54); swell(sp, 36, 52, 95, 105)
    for b in range(36, 52):
        hc.arp(at(b), at(b + 1), bch(b), 54, 91, rate=0.5, vel=48, pattern='updown'); pluck(gz, b, b + 1, 54, 82, 1.0, 50, i0=b * 3)
    rf(pz, 36, 52, '1...5...1...5...', 42, 53, vel=72, dur=0.4)
    dr(tkc, 36, 52, TK2, 42, 62); dr(wb, 36, 52, 'x.o.x.o.x.o.x.o.', 72, 44)
    rf(cbc, 36, 52, None, 30, 41, vel=72, dur=0.95, pats=['1...5...s...5...', '1...d...s...d...'])

    # ================================================================ 5. BRIDGE (52-59): smoke; the lament B on erhu, one drum, ticking and the pizzicato cell return
    put(ec, sc4, 52, B_ASH, 8, vel=84); put(ei, sc4, 52, B_ASH.orn(), 8, vel=80)
    put(xi, sc4, 56, B_ASH.sl(0, 9), 4, o=1, vel=54)
    put(dz, sc4, 56, B_ASH.sl(0, 9), 4, o=1, vel=54)
    for b in (56, 58):
        put(vcp, sc3, b, WCELL, 1, o=-1, vel=64); put(cbp, sc3, b, WCELL, 1, o=-1, vel=68)
    pad(sp, 52, 60, 42, 70, 3, 46); swell(sp, 52, 60, 88, 105); pad(vp, 52, 60, 36, 60, 2, 48)
    pad(v2, 52, 60, 55, 79, 3, 48); pad(hp, 52, 60, 42, 66, 3, 44)
    dr(tg, 52, 59, 'x...x...x...x...', 60, 60); dr(tkc, 52, 60, 'X...............', 42, 44)
    dr(wb, 56, 60, 'x.x.x.x.x.x.x.x.', 72, 36); tg.roll(at(59, 2), at(60), 60, 40, 100, 0.125)
    dc2 = P('drone_cb2', 'cb', 'both'); dc2.add(at(52), 32, 30, 60)
    pluck(hc, 52, 60, 54, 90, 2.0, 34, i0=0)
    bl.add(at(53), 6, 78, 52); bl.add(at(57), 6, 66, 52)

    # ================================================================ 6. BUILD (60-63): C# pedal; the cell climbing; rolls; general pause bar 63
    for k, kk in enumerate((1, 4, 7)):
        put(trp, sc4, 60 + k, WCELL.tr(kk), 1, vel=90 + 4 * k); put(ec, sc4, 60 + k, WCELL.tr(kk), 1, vel=84 + 4 * k)
    vf1 = P('vn1_fast', 'vn1_fast', 'int')
    for b in range(60, 63):
        vf1.arp(at(b), at(b + 1), bch(b), 64, 96, rate=0.5 if b < 62 else 0.25, vel=64 + 4 * (b - 60), pattern='up')
    trem(vct, 60, 63, 42, 66, 2, 56); swell(vct, 60, 63, 70, 105); trem(vtc, 60, 63, 55, 78, 2, 50); swell(vtc, 60, 63, 70, 100)
    km.roll(at(61), at(63), 55, 40, 118, 0.125)
    dr(tg, 60, 63, TG2, 60, 80); dr(tk, 60, 63, 'X...X...X...X...', 42, 96)
    tm.roll(at(61), at(63), 37, 50, 118, 0.125); rv.add(at(60), 12, 60, 80)
    rf(bp, 60, 63, '1.1.1.1.1.1.1.1.', 30, 41, vel=94, dur=0.3); rf(gm, 60, 63, RIFF_A, 36, 47, vel=88, use_bass=False)
    pad(cah, 60, 63, 54, 79, 3, 64); swell(cah, 60, 63, 70, 110)
    for b in range(60, 63):
        hc.arp(at(b), at(b + 1), bch(b), 64, 100, rate=0.5 if b < 62 else 0.25, vel=44 + 4 * (b - 60), pattern='up')
    dr(tkc, 60, 63, 'X...X...X...X...', 42, 56); pad(sp, 60, 63, 42, 70, 3, 56); swell(sp, 60, 63, 75, 105)
    for p_ in (37, 49, 56, 61):
        hit.add(at(63), 1.5, p_, 122)
    tk.add(at(63), 1.5, 37, 122); ko.add(at(63), 3, 49, 120); cbdp.add(at(63), 3, 36, 122); kp.add(at(63), 3, 49, 118)
    tg.add(at(63, 3.0), 0.4, 67, 80); tg.add(at(63, 3.5), 0.4, 67, 96); tg.add(at(63, 3.75), 0.3, 67, 110)
    bl.add(at(63), 4, 85, 60)

    # ================================================================ 7. CLIMAX (64-79): F# aeolian statement (horns, violins, suona; trumpet + dizi countermelody C3; Wei A1/A2/A1 augmented in trombone + tuba), then A major
    put(lh, sc4, 64, FR, 8, o=-1, vel=102); put(lv, sc4, 64, FR, 8, o=1, vel=100); put(su, sc4, 64, FR.orn(), 8, vel=98)
    put(trp, sc4, 64, C3, 8, o=-1, vel=88); put(dz, sc4, 64, C3T, 8, vel=82)
    for part, o_ in ((tbn, -1), (tub, -2)):
        put(part, sc4, 64, WA1, 2, o=o_, vel=106); put(part, sc4, 66, WA2, 2, o=o_, vel=106); put(part, sc4, 68, WA2.aug(2), 4, o=o_, vel=108)
        put(part, sa, 72, WA1, 2, o=o_, vel=108); put(part, sa, 74, WCELL.tr(1), 1, o=o_, vel=108); put(part, sa, 75, WCELL.tr(2), 1, o=o_, vel=108); put(part, sa, 76, WA2.aug(2), 4, o=o_, vel=110)
    put(trp, sa, 72, FR, 8, vel=104); put(lv, sa, 72, FR, 8, o=1, vel=102); put(su, sa, 72, FR.orn(), 8, vel=100); put(lh, sa, 72, FR, 8, o=-1, vel=102)
    put(dz, sa, 72, C3T, 8, vel=84)
    put(ec, sc4, 64, FR.orn(), 8, vel=96); put(ec, sa, 72, FR.orn(), 8, vel=98)
    put(lvc, sc4, 64, FR, 8, o=1, vel=88); put(lvc, sa, 72, FR, 8, o=1, vel=90)
    put(dcz, sc4, 64, C3T, 8, vel=72); put(dcz, sa, 72, C3T, 8, vel=74)
    for b0, scl in ((64, sc4), (72, sa)):
        put(cvc, scl, b0, WA1, 2, o=-1, vel=88); put(cvc, scl, b0 + 2, WA2 if scl is sc4 else WCELL.tr(1) + WCELL.tr(2), 2, o=-1, vel=88); put(cvc, scl, b0 + 4, WA2.aug(2), 4, o=-1, vel=90)
    rf(gm, 64, 80, None, 36, 47, vel=94, use_bass=False, pats=[RIFF_A, RIFF_A, RIFF_B, RIFF_A, RIFF_A, RIFF_B, RIFF_A, RIFF_B])
    for g_ in (gd, gd2):
        rf(g_, 64, 80, RIFF_C, 42, 53, vel=102, dur=0.45, chord=True, use_bass=False)
    rf(bp, 64, 72, None, 30, 41, vel=96, dur=0.4, pats=[BA, BB]); rf(bp, 72, 80, None, 30, 41, vel=96, dur=0.4, pats=['1.1.s.1.8.1.5.a.', BB])
    rf(bsy, 64, 72, '1...5...s...5...', 30, 41, vel=84, dur=0.95); rf(bsy, 72, 80, '1...5...s...5...', 30, 41, vel=84, dur=0.95)
    rf(bsy, 20, 52, '1...5...s...5...', 30, 41, vel=82, dur=0.95)
    for b in range(64, 80):
        fl_ = (b % 4 == 3)
        kp.hits(at(b), 'x.x.x.x.x.x.x.x.' if not fl_ else 'x.x.x.x.', 42, vel=68)
        kp.hits(at(b), 'X.x.X..xX.x.X..x' if not fl_ else 'X.xxX...', 36, vel=106)
        kp.hits(at(b), '....X.......X...' if not fl_ else '....X...', 38, vel=110)
        if fl_:
            fill(kp, b, 2, [38, 38, 50, 50, 48, 47, 45, 43], 0.25, 94, 122)
        if b % 2 == 0:
            ko.add(at(b), 2, 49, 98)
    kp.add(at(64), 3, 49, 118); kp.add(at(72), 3, 49, 118); cbdp.add(at(64), 3, 36, 118); cbdp.add(at(72), 3, 36, 118)
    for p_ in (42, 54, 61, 66):
        hit.add(at(64), 2.5, p_, 122)
    for p_ in (45, 57, 64, 69):
        hit.add(at(72), 2.5, p_, 120)
    dr(tk, 64, 80, TK2, 42, 102); dr(tg, 64, 80, TG2, 60, 86)
    for b in (67, 71, 75, 79):
        tm.roll(at(b, 2), at(b + 1), 42, 60, 120, 0.125)
        gliss(gi, at(b, 2), 54, 94, pcs=(6, 9, 11, 1, 4))
    ost(pp, 64, 72, [0, 3, 4, 3, 0, 3, 4, 3, 0, 3, 5, 3, 4, 3, 2, 3], 54, 79, 76); trem(pp, 72, 80, 57, 81, 3, 72)
    pad(v2, 64, 80, 55, 79, 3, 72); pad(vap, 64, 80, 48, 67, 3, 72); pad(hp, 64, 80, 42, 66, 3, 66); pad(vp, 64, 80, 36, 60, 2, 62)
    pad(cah, 64, 80, 54, 81, 3, 86); swell(cah, 64, 80, 92, 110)
    chant(cch, 64, 80, (0, 1.5, 2, 3.5), 42, 59, 94)
    rf(vcf, 64, 80, '1.1.1.1.1.1.1.1.', 42, 53, vel=76, dur=0.22, use_bass=False)
    stab(br, 64, 80, 'X.....x.X.....x.', 48, 72, 3, 94, 0.4)
    # calm bed of the climax
    pad(sp, 64, 80, 42, 70, 3, 68); swell(sp, 64, 80, 95, 110); pad(coo, 64, 80, 54, 79, 3, 62)
    for b in range(64, 80):
        hc.arp(at(b), at(b + 1), bch(b), 60, 96, rate=0.5, vel=50, pattern='updown'); pluck(gz, b, b + 1, 54, 84, 1.0, 54, i0=b * 3)
    rf(pz, 64, 80, '1...5...1...5...', 42, 53, vel=76, dur=0.4); dr(tkc, 64, 80, TK2, 42, 66); dr(wb, 60, 80, 'x.o.x.o.x.o.x.o.', 72, 44)
    rf(cbc, 64, 72, None, 30, 41, vel=78, dur=0.95, pats=['1...5...s...5...', '1...d...s...d...']); rf(cbc, 72, 80, None, 30, 41, vel=78, dur=0.95, pats=['1...5...s...5...', '1...d...s...d...'])

    # ================================================================ 8. ASH (80-87): the burnt quiet; lament B in the erhu, ticking and the pizzicato cell return, dominant pedal back to the drone
    put(ec, sc4, 80, B_ASH.sl(0, 14), 6, vel=74); put(ei, sc4, 80, B_ASH.sl(0, 14).orn(), 6, vel=70)
    put(lvc, sc4, 80, B_ASH.sl(0, 14), 6, o=1, vel=56)
    for b in (84, 86):
        put(vcp, sc3, b, WCELL, 1, o=-1, vel=60); put(cbp, sc3, b, WCELL, 1, o=-1, vel=64)
    for p_ in (36, 43):
        pass
    pad(sp, 80, 88, 42, 70, 3, 46); swell(sp, 80, 88, 100, 70); pad(vp, 80, 88, 36, 60, 2, 46); swell(vp, 80, 88, 100, 70)
    pad(v2, 80, 86, 55, 79, 3, 48); swell(v2, 80, 86, 100, 60); pad(hp, 80, 86, 42, 66, 3, 44)
    dr(wb, 82, 88, 'x.x.x.x.x.x.x.x.', 72, 34); dr(tp, 84, 88, '..o...o...o...o.', 61, 40)
    dr(tk, 80, 88, 'X.......o.......', 42, 60); dr(tkc, 80, 88, 'X...............', 42, 42)
    dr(tg, 84, 87, 'o...............', 60, 34)
    tm.roll(at(87), at(88), 42, 30, 96, 0.125)
    rf(pp, 84, 88, None, 54, 65, vel=30, dur=0.2, pats=TICK)
    rf(tb_ := P('tuba_bass', 'tuba', 'int'), 80, 88, None, 30, 41, vel=58, dur=3.8, pats=['1...............'])
    rf(cbc, 80, 88, None, 30, 41, vel=60, dur=3.8, pats=['1...............'])
    for b in range(80, 88):
        pluck(gz, b, b + 1, 72, 96, 2.0, 36, i0=b * 2); pluck(hc, b, b + 1, 54, 90, 2.0, 34, i0=b)
    bl.add(at(80), 6, 66, 50); bl.add(at(84), 6, 78, 46); bl.add(at(86), 6, 66, 44)

    def prun(b, beat, up):                                        # pipa scale run (16 sixteenths) replaces the ostinato for two beats
        t0 = at(b, beat)
        pp.notes = [x for x in pp.notes if not (t0 - 1e-6 <= x[0] < t0 + 2.0)]
        pool = [q for q in range(54, 92) if q % 12 in (6, 9, 11, 1, 4)][:16]
        pp.run(t0, pool if up else pool[::-1], 0.125, 60, 104, 0.35)
    for b, up in ((41, True), (45, False), (69, True), (77, False)):
        prun(b, 2, up)

    for p_, g_ in {'gtr_dist': -6, 'gtr_dist2': -6, 'gtr_mute': -3, 'pipa_ost': -3, 'lead_suona': -4, 'lead_erhu_c': -3, 'lead_tuba': 3, 'lead_tbn': 2, 'bass_pick': 5,
                   'bass_syn': 3, 'cb_c': 6, 'drone_cb': 2, 'cb_pizz': 3, 'vc_pizz_c': 3, 'woodblock': 3, 'temple': 3, 'lead_xiao': 3, 'lead_horn_i': 2, 'bells': 3}.items():
        s.parts[p_].gain = g_
    for p_, d_, dp in ((ec, 1.0, 64), (ei, 1.0, 60), (su, 1.5, 40), (dz, 1.5, 38), (dcz, 1.5, 36), (hn, 2.0, 50), (xi, 2.0, 55)):
        p_.auto_vib(d_, dp)
    s.notes['form'] = ('stealth 0-11 (F# drone, ticking woodblock + muted pipa, pizzicato Wei cell 4-11, bells, Wei A1/A2 on xiao/horn 8-11) | creep 12-19 (A1/A2 pp on erhu/horn, cell climbing on '
                       'trombone/erhu, tremolo, heartbeat, rolls, riser, tempo 104->114) | raid 20-35 (eruption; FR on trumpet+violins then horns+suona; Wei A1/A2 in trombone+tuba; C3 on dizi) | '
                       'middle 36-51 (FR head climbs the scale over rising triads 36-43; Wei A1/A2 44-47 and B 48-51 in low brass; drop-outs 47, 51) | bridge 52-59 (lament B on erhu, one drum, '
                       'pizzicato cell + ticking return) | build 60-63 (C# pedal, cell climbing, rolls, general pause bar 63) | climax 64-79 (F# aeolian FR + C3 + Wei, then A major from bar 72) | '
                       'ash 80-87 (B lament, ticking, pizzicato cell, dominant pedal into the F# drone)')
    s.notes['development'] = ('FR: sequence (head up the scale 36-43), inversion (head 44-47), mode change to A major (72-79), instrument rotation (trumpet+violins, horns+suona, erhu, horns+violins+suona, trumpet); '
                              'C3 countermelody (28-35 dizi/trumpet, 48-51, 64-79); Wei: cell pizzicato (4-11, 56-59, 84-87), A1/A2 pp (12-15), cell sequence (16-19, 60-62), A1/A2 under FR (20-35), '
                              'B in low brass (48-51), A1 augmented (68-71, 76-79), A1/A2 in A major (72-75); harmony: F# pedal, G#dim-A-Bm-C#m-D-E rising triads, C# dominant pedals (11, 19, 60-63), '
                              'relative major for the last statement and the return via F#m; rhythm: ticking, heartbeat, rolls, kit rock drive, 16th ostinato sequence, stop-time drop-outs, one-drum bridge, general pause')
    return s

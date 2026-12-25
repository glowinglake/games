"""Composition framework for the Changban music. A track module builds a Score out of Parts.

Mini-notation (Part.line / Scale.mn):  whitespace separated tokens
    D4/1  F#4/.5@90  Bb3/2     note / duration in beats / velocity
    r/1                        rest
    -/1                        tie: lengthen the previous note by 1 beat
    [D3,A3,D4]/2               chord
    ~A4/1.5                    slide into the note from the previous pitch (mono parts, uses pitch bend)
    ^E4 D4/1                   grace note (E4, very short) in front of D4
    D4t/2                      trill with the upper neighbour (rate 0.125 beat)
    D4%/2                      tremolo: repeated note every 0.125 beat (pipa lunzhi, mandolin, strings)
    D4./1                      staccato (half length)     D4>/1  accent (+16 velocity)
Scale-degree notation (Scale.mn): digits 1..7 (1..5 for pentatonic), "'" = octave up, "," = octave down, b/# before the digit
    "1/1 2/.5 b3/.5 5'/2"   ->  D4/1 E4/.5 F4/.5 A5/2   in D dorian
"""
import itertools, math, os, random, re
from collections import OrderedDict
import mido

import instruments as I

PPQ = 480
_PC = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def pcn(name):
    return (_PC[name[0]] + sum(1 if c == '#' else -1 for c in name[1:] if c in '#b')) % 12


def n(name):
    """MIDI number of a name like 'F#4' or 'Bb2'. Middle C = C4 = 60."""
    if isinstance(name, int):
        return name
    m = re.fullmatch(r'([A-G][#b]*)(-?\d+)', name)
    return pcn(m.group(1)) + 12 * (int(m.group(2)) + 1)


def name_of(p):
    return ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'][p % 12] + str(p // 12 - 1)


# ---------------------------------------------------------------- scales
MODES = {
    'ionian': [0, 2, 4, 5, 7, 9, 11], 'dorian': [0, 2, 3, 5, 7, 9, 10], 'phrygian': [0, 1, 3, 5, 7, 8, 10],
    'lydian': [0, 2, 4, 6, 7, 9, 11], 'mixolydian': [0, 2, 4, 5, 7, 9, 10], 'aeolian': [0, 2, 3, 5, 7, 8, 10],
    'locrian': [0, 1, 3, 5, 6, 8, 10], 'harmonic_minor': [0, 2, 3, 5, 7, 8, 11], 'melodic_minor': [0, 2, 3, 5, 7, 9, 11],
    'phrygian_dom': [0, 1, 4, 5, 7, 8, 10],
    # Chinese pentatonic modes (wu sheng): gong shang jue zhi yu
    'gong': [0, 2, 4, 7, 9], 'shang': [0, 2, 5, 7, 10], 'jue': [0, 3, 5, 8, 10], 'zhi': [0, 2, 5, 7, 9], 'yu': [0, 3, 5, 7, 10],
    # heptatonic Chinese modes: pentatonic + bian tones (qingjue / biangong / run)
    'yanyue_gong': [0, 2, 4, 5, 7, 9, 11], 'qingshang': [0, 2, 4, 5, 7, 9, 10], 'qingyu': [0, 2, 3, 5, 7, 8, 10],
}


class Scale:
    """tonic: name like 'D' (octave 4 default, set octave=3 etc.). Degrees count from 0 at the tonic in `octave`."""
    def __init__(self, tonic, mode, octave=4):
        self.tonic = pcn(tonic)
        self.mode = mode
        self.iv = MODES[mode]
        self.base = self.tonic + 12 * (octave + 1)
        self.n = len(self.iv)

    def pitch(self, deg, alt=0):
        o, d = divmod(deg, self.n)
        return self.base + 12 * o + self.iv[d] + alt

    def pcs(self):
        return {(self.tonic + i) % 12 for i in self.iv}

    def mn(self, text, octave_shift=0, steps=0):
        """convert scale degree mini-notation into pitch mini-notation (see module docstring).
        steps: move every note this many scale degrees (diatonic harmony: steps=-2 is a third below, -3 a fourth below, 2 a third above)."""
        out = []
        for tok in text.split():
            if tok == '|':
                continue
            m = re.fullmatch(r"([~^\[]*)([b#]?)([1-9])([',]*)(.*)", tok)
            if tok[0] in 'r-' or tok[0] == '[':
                if tok[0] == '[':
                    out.append(self._chord_tok(tok, steps))
                else:
                    out.append(tok)
                continue
            if not m:
                raise ValueError('bad degree token: ' + tok)
            pre, acc, d, octs, rest = m.groups()
            oct_ = octs.count("'") - octs.count(',')
            alt = {'': 0, 'b': -1, '#': 1}[acc]
            p = self.pitch(int(d) - 1 + steps + self.n * (oct_ + octave_shift), alt)
            out.append(f"{pre}{name_of(p)}{rest}")
        return ' '.join(out)

    def _chord_tok(self, tok, steps=0):
        m = re.fullmatch(r"\[([^\]]*)\](.*)", tok)
        ps = []
        for t in m.group(1).split(','):
            mm = re.fullmatch(r"([b#]?)([1-9])([',]*)", t.strip())
            acc, d, octs = mm.groups()
            ps.append(name_of(self.pitch(int(d) - 1 + steps + self.n * (octs.count("'") - octs.count(',')), {'': 0, 'b': -1, '#': 1}[acc])))
        return '[' + ','.join(ps) + ']' + m.group(2)

    def notes_between(self, lo, hi):
        return [p for p in range(lo, hi + 1) if p % 12 in self.pcs()]

    def run(self, deg_from, deg_to):
        step = 1 if deg_to >= deg_from else -1
        return [self.pitch(d) for d in range(deg_from, deg_to + step, step)]


# ---------------------------------------------------------------- chords and harmony
Q = {'': [0, 4, 7], 'm': [0, 3, 7], 'm7': [0, 3, 7, 10], 'maj7': [0, 4, 7, 11], '7': [0, 4, 7, 10], 'sus4': [0, 5, 7], 'sus2': [0, 2, 7],
     'add9': [0, 4, 7, 14], 'madd9': [0, 3, 7, 14], '7sus4': [0, 5, 7, 10], 'dim': [0, 3, 6], '5': [0, 7], 'm6': [0, 3, 7, 9],
     '6': [0, 4, 7, 9], 'dim7': [0, 3, 6, 9], 'aug': [0, 4, 8], 'm7b5': [0, 3, 6, 10], 'sus24': [0, 2, 5, 7], 'q4': [0, 5, 10],
     'q5': [0, 7, 14], 'm9': [0, 3, 7, 10, 14], 'maj9': [0, 4, 7, 11, 14], '9': [0, 4, 7, 10, 14], 'm11': [0, 3, 7, 10, 17]}


class Chord:
    def __init__(self, s):
        main, _, bass = s.partition('/')
        m = re.fullmatch(r'([A-G][#b]?)(.*)', main)
        self.root = pcn(m.group(1))
        self.q = m.group(2)
        self.iv = Q[self.q]
        self.bass = pcn(bass) if bass else self.root
        self.pcs = sorted({(self.root + i) % 12 for i in self.iv} | {self.bass})
        self.name = s

    def tones_in(self, lo, hi):
        return [p for p in range(lo, hi + 1) if p % 12 in self.pcs]

    def root_in(self, lo, hi):
        return [p for p in range(lo, hi + 1) if p % 12 == self.bass]

    def __repr__(self):
        return self.name


def voicing(chord, nv, lo, hi, prev=None):
    """nv distinct chord tones in [lo, hi] with minimal motion from prev."""
    cands = chord.tones_in(lo, hi)
    best, bc = None, 1e9
    pcs = set(chord.pcs)
    need = pcs if nv >= len(pcs) else pcs - ({(chord.root + 7) % 12} if len(pcs) > 2 else set())
    for combo in itertools.combinations(cands, min(nv, len(cands))):
        if not need <= {p % 12 for p in combo}:
            continue
        if any(b - a > 12 for a, b in zip(combo, combo[1:])):
            continue
        if prev is not None and len(prev) == len(combo):
            cost = sum(abs(a - b) for a, b in zip(combo, prev))
        else:
            cost = abs(sum(combo) / len(combo) - (lo + hi) / 2) + 0.3 * (combo[-1] - combo[0])
        if cost < bc:
            best, bc = combo, cost
    return best if best is not None else tuple(cands[:nv])


class Harmony:
    """Chord timeline in absolute beats. add(bar0, ['Dm', [(0,'A7sus4'),(2,'A7')], ...]) needs the Score for bar positions."""
    def __init__(self, score):
        self.score = score
        self.seg = []

    def add(self, bar0, bars):
        for i, b in enumerate(bars):
            t0 = self.score.at(bar0 + i)
            blen = self.score.bar_len(bar0 + i)
            if isinstance(b, str):
                self.seg.append((t0, t0 + blen, Chord(b)))
            else:
                for j, (off, c) in enumerate(b):
                    end = t0 + b[j + 1][0] if j + 1 < len(b) else t0 + blen
                    self.seg.append((t0 + off, end, Chord(c)))
        self.seg.sort(key=lambda s: s[0])

    def at(self, t):
        for t0, t1, c in self.seg:
            if t0 <= t + 1e-6 < t1:
                return c
        return None

    def span(self, t0, t1):
        return [(max(a, t0), min(b, t1), c) for a, b, c in self.seg if b > t0 and a < t1]


# ---------------------------------------------------------------- tempo
class TempoMap:
    def __init__(self):
        self.pts = []

    def set(self, beat, bpm):
        self.pts.append((beat, bpm))

    def ramp(self, b0, b1, bpm0, bpm1, step=0.5):
        k = max(1, int((b1 - b0) / step))
        for i in range(k + 1):
            self.pts.append((b0 + (b1 - b0) * i / k, bpm0 + (bpm1 - bpm0) * i / k))

    def seconds(self, beat):
        pts = sorted(self.pts)
        s, pb, pv = 0.0, 0.0, pts[0][1]
        for b, v in pts:
            if b >= beat:
                break
            s += (b - pb) * 60.0 / pv
            pb, pv = b, v
        return s + (beat - pb) * 60.0 / pv

    def bpm_at(self, beat):
        cur = sorted(self.pts)[0][1]
        for b, v in sorted(self.pts):
            if b <= beat + 1e-9:
                cur = v
        return cur


# ---------------------------------------------------------------- parts
TOK = re.compile(r"^(?P<pre>[~^]*)(?P<body>\[[^\]]*\]|[A-Ga-g][#b]*-?\d+|r|-)(?P<mods>[t%.>]*)(?:/(?P<dur>[0-9.]+))?(?:@(?P<vel>\d+))?$")


class Part:
    def __init__(self, score, name, inst, layer='both', gain=0.0, pan=None, send=None, rng=None):
        assert inst in I.CAT, f'unknown instrument {inst}'
        self.score, self.name, self.inst_name, self.inst = score, name, inst, dict(I.CAT[inst])
        if pan is not None:
            self.inst['pan'] = pan
        if send is not None:
            self.inst['send'] = send
        self.layer, self.gain = layer, gain
        self.notes = []   # [t, d, pitch, vel]
        self.ccs = []     # (t, num, val)
        self.bends = []   # (t, semitones)
        self._last = None
        self.rng = rng or random.Random(hash(name) & 0xffff)

    # -- raw
    def add(self, t, d, p, v=80):
        p = n(p)
        v = int(max(1, min(127, v)))
        self.notes.append([float(t), float(d), p, v])
        self._last = self.notes[-1]
        return t + d

    def cc(self, t, num, val):
        self.ccs.append((float(t), num, int(max(0, min(127, val)))))

    def dyn(self, pts, num=11, step=0.25):
        """piecewise linear controller curve (default CC11 expression 0..127) through (t, value) points."""
        pts = sorted(pts)
        last = None
        for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
            k = max(1, int(round((t1 - t0) / step)))
            for i in range(k):
                v = int(round(v0 + (v1 - v0) * i / k))
                if v != last:
                    self.cc(t0 + (t1 - t0) * i / k, num, v)
                    last = v
        t, v = pts[-1]
        if int(round(v)) != last:
            self.cc(t, num, v)

    def vib(self, pts):
        self.dyn(pts, num=1)

    def auto_vib(self, min_dur=1.0, depth=64, delay=0.35, rest=14):
        """add a vibrato (CC1) swell on each long note; for monophonic parts."""
        for t, d, p, v in sorted(self.notes):
            if d >= min_dur:
                self.cc(t, 1, rest)
                self.dyn([(t + delay, rest), (t + min(d, delay + 0.6), depth), (t + d, depth)], num=1, step=0.125)
                self.cc(t + d + 0.01, 1, rest)

    def bend(self, t, semis):
        self.bends.append((float(t), float(semis)))

    def slide(self, t0, t1, a, b, step=0.04):
        """smooth pitch bend from a to b semitones between beats t0 and t1."""
        k = max(2, int((t1 - t0) / step))
        for i in range(k + 1):
            x = i / k
            x = x * x * (3 - 2 * x)
            self.bend(t0 + (t1 - t0) * i / k, a + (b - a) * x)

    # -- mini-notation
    def line(self, t0, text, vel=80, shift=0, leg=0.02, slide_len=0.22):
        """write a phrase. returns the end beat."""
        t = float(t0)
        prev_pitch = None
        grace = None
        for tok in text.split():
            if tok == '|':
                continue
            m = TOK.match(tok)
            if not m:
                raise ValueError(f'{self.name}: bad token "{tok}"')
            pre, body, mods = m.group('pre'), m.group('body'), m.group('mods')
            d = float(m.group('dur') or 1.0)
            v = int(m.group('vel') or vel)
            if '>' in mods:
                v += 16
            if body == 'r':
                t += d
                prev_pitch = None
                continue
            if body == '-':
                if self._last is not None:
                    self._last[1] += d
                t += d
                continue
            if '^' in pre:
                grace = (n(body), v)
                continue
            pitches = [n(x.strip()) + shift for x in body[1:-1].split(',')] if body[0] == '[' else [n(body) + shift]
            dd = d * (0.5 if '.' in mods else 1.0)
            if grace is not None:
                gp, gv = grace
                gl = min(0.12, d * 0.3)
                self.add(t - gl * 0 , gl, gp + shift, gv - 10)  # grace sounds first, main note delayed by gl
                t_main = t + gl
                dd -= gl
                grace = None
            else:
                t_main = t
            if '~' in pre and prev_pitch is not None and len(pitches) == 1:
                semi = prev_pitch - pitches[0]
                if abs(semi) <= self.inst['bend'] and semi != 0:
                    self.bend(t_main - 0.001, semi)
                    self.slide(t_main, t_main + min(slide_len, d * 0.6), semi, 0.0)
            if 't' in mods and len(pitches) == 1:
                k = int(dd / 0.125)
                for i in range(max(1, k)):
                    self.add(t_main + i * 0.125, 0.125 + leg, pitches[0] + (2 if i % 2 else 0), v - (4 if i % 2 else 0))
            elif '%' in mods:
                k = max(1, int(dd / 0.125))
                for p in pitches:
                    for i in range(k):
                        self.add(t_main + i * 0.125, 0.125 + 0.03, p, v - 8 + (6 if i % 4 == 0 else 0))
            else:
                for p in pitches:
                    self.add(t_main, dd + leg, p, v)
            prev_pitch = pitches[-1]
            t += d
        return t

    def phrase(self, t0, items, vel=80, shift=0):
        """items: list of (dur, pitch|None[, vel]) -> notes back to back."""
        t = t0
        for it in items:
            d, p = it[0], it[1]
            v = it[2] if len(it) > 2 else vel
            if p is not None:
                self.add(t, d + 0.02, n(p) + shift, v)
            t += d
        return t

    def pad(self, t0, d, chord, lo, hi, nv=3, vel=70, prev=None, overlap=0.05):
        vc = voicing(chord, nv, lo, hi, prev)
        for p in vc:
            self.add(t0, d + overlap, p, vel)
        return vc

    def arp(self, t0, t1, chord, lo, hi, rate=0.5, vel=60, pattern='updown', accent=3):
        ps = chord.tones_in(lo, hi)
        if not ps:
            return
        seq = ps + ps[-2:0:-1] if pattern == 'updown' else (ps[::-1] if pattern == 'down' else ps)
        t, i = t0, 0
        while t < t1 - 1e-6:
            self.add(t, rate * 1.6, seq[i % len(seq)], vel + (accent if i % len(seq) == 0 else 0))
            t += rate
            i += 1

    def roll(self, t0, t1, pitch, v0=40, v1=100, rate=0.25):
        k = max(1, int(round((t1 - t0) / rate)))
        for i in range(k):
            self.add(t0 + i * rate, rate * 1.1, pitch, v0 + (v1 - v0) * i / max(1, k - 1))

    def run(self, t0, pitches, step=0.125, v0=50, v1=95, dur=0.6):
        """fast run through the given pitches (guzheng glissando, harp sweep, flute run)."""
        for i, p in enumerate(pitches):
            self.add(t0 + i * step, dur, p, v0 + (v1 - v0) * i / max(1, len(pitches) - 1))
        return t0 + len(pitches) * step

    def hits(self, t0, grid, pitch=None, step=0.25, vel=90, soft=None, name=None):
        """drum or ostinato grid. grid: string, one char per step: X = accent, x = normal, o = ghost, . or space = rest.
        pitch: MIDI pitch (or drum note) used for all hits."""
        t = t0
        for ch in grid.replace('|', ''):
            if ch == 'X':
                self.add(t, step * 0.9, pitch, min(127, vel + 22))
            elif ch == 'x':
                self.add(t, step * 0.9, pitch, vel)
            elif ch == 'o':
                self.add(t, step * 0.9, pitch, int(vel * 0.55))
            t += step
        return t

    def harmonize(self, src, harmony, below=True, lo_gap=3, hi_gap=9, vel_delta=-6, t0=None, t1=None):
        """copy the notes of part `src` as a harmony line: each note is replaced by the nearest chord tone (of the harmony at that time)
        between lo_gap and hi_gap semitones below (or above) it. Falls back to the octave. Gives clean parallel-ish thirds/sixths/fourths."""
        for t, d, p, v in src.notes:
            if (t0 is not None and t < t0) or (t1 is not None and t >= t1):
                continue
            ch = harmony.at(t + 0.01)
            cands = []
            if ch is not None:
                rng = range(p - hi_gap, p - lo_gap + 1) if below else range(p + lo_gap, p + hi_gap + 1)
                cands = [q for q in rng if q % 12 in ch.pcs]
            q = (max(cands) if below else min(cands)) if cands else (p - 12 if below else p + 12)
            self.add(t, d, q, v + vel_delta)

    def span(self):
        return max((t + d for t, d, _, _ in self.notes), default=0.0)

    def transposed(self, semis):
        for x in self.notes:
            x[2] += semis


# ---------------------------------------------------------------- score
class Score:
    """One track. bar_beats: beats per bar (4.0 = 4/4, 3.0 = 3/4, 3.5 = 7/8 ...). meters: optional list of per-bar lengths overriding it."""
    def __init__(self, id, key, bpm, bar_beats=4.0, title='', mode=None):
        self.id, self.key, self.title, self.mode = id, key, title, mode
        self.bar_beats = bar_beats
        self.meters = None
        self.tempo = TempoMap()
        self.tempo.set(0, bpm)
        self.bpm = bpm
        self.parts = OrderedDict()
        self.sections = []        # (name, bar0, bars)
        self.harmony = Harmony(self)
        self.total_bars = 0
        self.macro = {}           # layer -> [(beat, 0..1)] global dynamic scale applied to CC11 of that layer's parts
        self.notes = {}           # free text notes
        self.tail_s = 8.0

    # timing
    def set_meters(self, meters):
        self.meters = list(meters)

    def bar_len(self, bar):
        if self.meters:
            return self.meters[bar] if bar < len(self.meters) else self.meters[-1]
        return self.bar_beats

    def at(self, bar, beat=0.0):
        if self.meters:
            start = sum(self.bar_len(b) for b in range(bar))
            return start + beat
        return bar * self.bar_beats + beat

    def section(self, name, bars):
        b0 = sum(s[2] for s in self.sections)
        self.sections.append((name, b0, bars))
        self.total_bars = b0 + bars
        return b0

    def sec(self, name):
        for s in self.sections:
            if s[0] == name:
                return s
        raise KeyError(name)

    def total_beats(self):
        return self.at(self.total_bars)

    def seconds(self, beat):
        return self.tempo.seconds(beat)

    def duration(self):
        return self.seconds(self.total_beats())

    def part(self, name, inst, layer='both', **kw):
        p = Part(self, name, inst, layer, **kw)
        assert name not in self.parts, f'duplicate part {name}'
        self.parts[name] = p
        return p

    def layer_parts(self, layer):
        return [p for p in self.parts.values() if p.layer in ('both', layer)]

    # dynamics
    def set_macro(self, layer, pts):
        """pts: [(bar, scale 0..1)] with bars possibly fractional; scale multiplies the CC11 of all parts of the layer."""
        self.macro[layer] = [(self.at(int(b), (b - int(b)) * self.bar_len(int(b))), s) for b, s in pts]

    def macro_at(self, layer, t):
        pts = self.macro.get(layer) or self.macro.get('all')
        if not pts:
            return 1.0
        if t <= pts[0][0]:
            return pts[0][1]
        for (t0, s0), (t1, s1) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                return s0 + (s1 - s0) * (t - t0) / max(1e-9, t1 - t0)
        return pts[-1][1]

    # midi
    def _tempo_track(self):
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage('track_name', name='Conductor', time=0))
        tr.append(mido.MetaMessage('time_signature', numerator=int(round(self.bar_beats)) if self.bar_beats == int(self.bar_beats) else 4,
                                   denominator=4, time=0))
        last = 0
        for b, bpm in sorted(self.tempo.pts):
            tk = int(round(b * PPQ))
            tr.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(bpm), time=max(0, tk - last)))
            last = max(last, tk)
        return tr

    def part_track(self, part, ch, layer, humanize=True, end_beat=None):
        inst = part.inst
        rng = random.Random(f'{self.id}/{part.name}')
        ev = []
        bank = inst['bank']
        ev.append((0, 0, mido.Message('control_change', channel=ch, control=0, value=0 if inst['drum'] else bank)))
        ev.append((0, 1, mido.Message('program_change', channel=ch, program=inst['prog'])))
        ev.append((0, 1, mido.Message('control_change', channel=ch, control=7, value=100)))
        ev.append((0, 1, mido.Message('control_change', channel=ch, control=10, value=64)))
        # pitch bend range RPN
        bsemi = int(inst['bend'])
        for num, val in ((101, 0), (100, 0), (6, bsemi), (38, 0), (101, 127), (100, 127)):
            ev.append((0, 1, mido.Message('control_change', channel=ch, control=num, value=val)))
        # expression: part curve * macro
        ccs = sorted(part.ccs)
        expr = [(t, v) for t, num, v in ccs if num == 11]
        others = [(t, num, v) for t, num, v in ccs if num != 11]
        end = end_beat if end_beat is not None else self.total_beats()
        # expression events: explicit ones, plus macro sampling
        times = {t for t, _ in expr}
        mac = self.macro.get(layer) or self.macro.get('all')
        if mac:
            k = 0.0
            while k < end:
                times.add(round(k, 3))
                k += 0.5
        times = sorted(times)
        cur = 110
        pe = sorted(expr)
        j = 0
        last_v = None
        for t in times:
            while j < len(pe) and pe[j][0] <= t + 1e-9:
                cur = pe[j][1]
                j += 1
            v = int(max(0, min(127, round(cur * self.macro_at(layer, t)))))
            if v != last_v:
                ev.append((int(round(max(0, t) * PPQ)), 2, mido.Message('control_change', channel=ch, control=11, value=v)))
                last_v = v
        if not times:
            ev.append((0, 2, mido.Message('control_change', channel=ch, control=11, value=110)))
        for t, num, v in others:
            ev.append((int(round(max(0, t) * PPQ)), 2, mido.Message('control_change', channel=ch, control=num, value=v)))
        for t, semis in part.bends:
            val = int(max(0, min(16383, 8192 + semis / max(1, bsemi) * 8192)))
            ev.append((int(round(max(0, t) * PPQ)), 2, mido.Message('pitchwheel', channel=ch, pitch=val - 8192)))
        if part.bends:
            ev.append((int(round((end + 1) * PPQ)), 2, mido.Message('pitchwheel', channel=ch, pitch=0)))
        for t, d, p, v in part.notes:
            if p < 0 or p > 127:
                continue
            jt = rng.uniform(-inst['jit'], inst['jit']) if humanize else 0.0
            vv = max(1, min(127, v + (rng.randint(-4, 4) if humanize else 0)))
            # jitter in seconds -> beats at local tempo
            bpm = self.tempo.bpm_at(t)
            t0 = max(0.0, t + jt * bpm / 60.0)
            t1 = t0 + max(0.04, d)
            ev.append((int(round(t0 * PPQ)), 3, mido.Message('note_on', channel=ch, note=p, velocity=vv)))
            ev.append((int(round(t1 * PPQ)), 0, mido.Message('note_off', channel=ch, note=p, velocity=0)))
        ev.sort(key=lambda e: (e[0], e[1]))
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage('track_name', name=part.name, time=0))
        last = 0
        for tk, _, msg in ev:
            tr.append(msg.copy(time=tk - last))
            last = tk
        # keep the file open long enough for the release tail
        tail_tk = int(round((end + self.tail_s * self.bpm / 60.0) * PPQ))
        tr.append(mido.Message('control_change', channel=ch, control=7, value=100, time=max(0, tail_tk - last)))
        tr.append(mido.MetaMessage('end_of_track', time=0))
        return tr

    def write_part_midi(self, part, layer, path):
        mid = mido.MidiFile(type=1, ticks_per_beat=PPQ)
        mid.tracks.append(self._tempo_track())
        mid.tracks.append(self.part_track(part, 9 if part.inst['drum'] else 0, layer))
        mid.save(path)

    def write_combined(self, path, layer=None):
        mid = mido.MidiFile(type=1, ticks_per_beat=PPQ)
        mid.tracks.append(self._tempo_track())
        free = [c for c in range(16) if c != 9]
        k = 0
        for p in self.parts.values():
            if layer and p.layer not in ('both', layer):
                continue
            ch = 9 if p.inst['drum'] else free[k % len(free)]
            k += 0 if p.inst['drum'] else 1
            mid.tracks.append(self.part_track(p, ch, layer or 'int'))
        mid.save(path)

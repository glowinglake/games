"""battle_04 - Changban (208). Zhao Yun rides alone through Cao Cao's army to save the infant heir.
D ionian (mixolydian touches), 6/8 gallop (bar_beats=3.0: beat = quarter, eighth = 0.5), B minor lament, E major lift, loop back to D.
Themes (all original, written in scale degrees):  Z = the Zhao Yun horn call (long-short arpeggio, 8 bars),
B = the heir's lullaby (lyrical, 8 bars), S = the Shu motif of motifs.py in 6/8 rhythm."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs  # noqa: F401  (Shu motif contour is quoted below)

# ---- themes (scale degrees; "'" octave up, "," octave down; durations in quarter beats, one bar = 3.0)
ZA1 = "5,/1 1/.5 3/1 5/.5 1'/1.5 7/.5 6/.5 5/.5"                       # bars 1-2: rising horn call, falling tail
ZA2 = "3/1 6/.5 1'/1 3'/.5 2'/1.5 1'/.5 7/.5 6/.5"                      # bars 3-4: call on vi, tail a step higher (sequence)
ZB_HALF = "6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 5/2 r/1"  # bars 5-8, half close on the dominant
ZB_FULL = "6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 3'/.5 2'/1 7/.5 1'/3"   # bars 5-8, full close
BT1 = "3/1.5 5/1 6/.5 1'/1.5 7/.5 6/.5 5/.5 6/1.5 5/1 3/.5 2/1.5 3/1.5"   # lullaby, 4 bars
BT2 = "5/1.5 6/1 7/.5 2'/1.5 1'/.5 7/.5 6/.5 7/1 6/.5 5/1 3/.5 1/3"       # lullaby, 4 bars (close)
BT2_PIVOT = "5/1.5 6/1 7/.5 2'/1.5 1'/.5 7/.5 6/.5 7/1 6/.5 5/1 3/.5 5/1.5 6/1 r/.5"   # same, last bar rises toward the key change
# lament versions (B minor): same opening contour, long notes on chord tones
LM1 = "3/1.5 5/1 6/.5 1'/1.5 7/.5 6/.5 5/.5 6/1.5 5/.5 4/.5 3/.5 2/1 3/.5 1/1.5"
LM2 = "4/1.5 6/1 5/.5 1'/1.5 7/.5 6/.5 5/.5 6/1 5/.5 4/1 2/.5 2/3"
LM4 = "4/1 r/.5 6/1.5 2'/1.5 r/.5 2'/1 1'/1 5/.5 3/1.5 2/3"
SA1 = "5,/1 1/1 2/.5 3/.5 5/1.5 3/.5 2/.5 1/.5"                         # Shu motif A1 (contour 5, 1 2 3 5 3 2)
SA2 = "3/1.5 2/.5 1/1 6,/1.5 5,/1.5"                                    # Shu motif A2
SA1AUG = "5,/2 1/2 2/1 3/1 5/3 3/.75 2/2.25"                            # Shu motif A1 in augmentation (twice as slow), 4 bars

SECS = [('intro', 8), ('ride', 16), ('heir', 16), ('break', 20), ('lament', 20), ('build', 8), ('pause', 1), ('surge', 24), ('coda', 8)]
KD = ('D', 'D/F#', 'Bm7', 'A7sus4', 'A7', 'G', 'F#m7', 'Em7')
KE = ('E', 'E/G#', 'C#m7', 'B7sus4', 'B7', 'A', 'G#m7', 'F#m7')


def slur(text, min_dur=1.0):
    """put a slide (~) in front of every note of at least min_dur beats (erhu portamento), except the first"""
    out = []
    for i, tok in enumerate(text.split()):
        d = float(tok.split('/')[1].split('@')[0]) if '/' in tok else 1.0
        out.append(('~' + tok) if (i > 0 and d >= min_dur and tok[0] not in 'r-~') else tok)
    return ' '.join(out)


def aug(text, k=2.0):
    """augmentation: every duration times k"""
    out = []
    for tok in text.split():
        head, d = tok.split('/')
        out.append(f"{head}/{float(d) * k:g}")
    return ' '.join(out)


def trill(text, min_dur=1.5, every=2):
    """dizi trill (t) on every `every`-th long note"""
    out, k = [], 0
    for tok in text.split():
        if '/' in tok and tok[0] not in 'r-~^[':
            if float(tok.split('/')[1].split('@')[0]) >= min_dur:
                k += 1
                if k % every == 0:
                    head, tl = tok.split('/', 1)
                    tok = head + 't/' + tl
        out.append(tok)
    return ' '.join(out)


def build():
    s = Score('battle_04', 'D ionian', 112, bar_beats=3.0, title='Changban: the lone rider', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db = 'shu', 2, True, 'hall', -9.0
    S = {nm: s.section(nm, nb) for nm, nb in SECS}
    T, h = s.at, s.harmony
    sc, scE, scB = Scale('D', 'ionian', 4), Scale('E', 'ionian', 4), Scale('B', 'aeolian', 4)
    s.allowed_pcs = sc.pcs() | {0}

    # ============================================================ harmony
    def zharm(k, full):
        I, I3, vi, Vs, V7, IV, iii, ii = k
        return [I, I3, vi, [(0, Vs), (1.5, V7)], IV, [(0, iii), (2, V7)],
                [(0, vi), (1.5, V7)] if full else vi, I if full else [(0, Vs), (2, V7)]]

    def bharm(k):
        I, I3, vi, Vs, V7, IV, iii, ii = k
        return [I + '6', [(0, IV), (1.5, I3)], vi, [(0, ii), (1.5, I3)], V7, [(0, I), (1.5, vi)], [(0, V7), (1.5, I)], I]

    h.add(S['intro'], ['D5', 'D5', 'Dsus2', 'Dadd9', 'Bm7/D', 'A7sus4/D', [(0, 'Em7/D'), (1.5, 'A7sus4/D')], [(0, 'A7sus4'), (1.5, 'A7')]])
    h.add(S['ride'], zharm(KD, False) + zharm(KD, True))
    h.add(S['heir'], ['D', 'D', [(0, 'D'), (1.5, 'Em7')], [(0, 'Bm7'), (1.5, 'A7')]] + bharm(KD)
          + ['G', [(0, 'Em7'), (1.5, 'A7sus4')], 'D/F#', [(0, 'A7sus4'), (1.5, 'A7')]])
    h.add(S['break'], ['D', 'C', 'G', 'D', 'Bm', 'A', 'G', [(0, 'A7sus4'), (1.5, 'A7')],
                       'Em', 'F#m', 'G', 'A', 'Bb', 'C', 'Gm', 'A7', 'G', 'A', 'D/F#', 'F#7'])
    h.add(S['lament'], ['Bm', 'Bm/A', 'G', 'F#7sus4', 'Em', 'Bm/D', 'C#m7b5', 'F#7']
          + bharm(KD)[:4]
          + ['Em', 'A#dim7', 'Bm/F#', 'F#7sus4', 'Bm', 'G', [(0, 'D/F#'), (1.5, 'Em7')], [(0, 'A7sus4'), (1.5, 'A7')]])
    h.add(S['build'], ['A7sus4', 'A7sus4', 'Bm/A', 'G/A', 'D/A', 'Bm7/A', 'A7sus4', [(0, 'A7sus4'), (2, 'A7')]])
    h.add(S['pause'], ['A7'])
    sg = S['surge']
    h.add(sg, zharm(KD, True) + bharm(KD)[:7] + [[(0, 'A'), (1.5, 'B7sus4')]] + zharm(KE, True))
    h.add(S['coda'], ['E', [(0, 'E7'), (1.5, 'A7sus4')], 'A7sus4', 'Bm7/A', 'G/A', 'A7sus4', 'A7sus4', [(0, 'A7sus4'), (2, 'A7')]])

    # ============================================================ tempo (quarter-note bpm; dotted quarter = bpm / 1.5)
    tp = s.tempo
    tp.ramp(T(S['intro'] + 5), T(S['ride']), 112, 120)
    tp.set(T(S['ride']), 120)
    tp.ramp(T(S['break'] + 10), T(S['break'] + 15), 120, 128)
    tp.set(T(S['break'] + 15), 128)
    tp.ramp(T(S['break'] + 17), T(S['lament']), 128, 100)           # rit. into the lament
    tp.set(T(S['lament']), 100)
    tp.ramp(T(S['lament'] + 8), T(S['lament'] + 12), 100, 104)
    tp.ramp(T(S['lament'] + 12), T(S['lament'] + 18), 104, 96)
    tp.set(T(S['lament'] + 18), 96)
    tp.ramp(T(S['build']), T(S['pause']), 96, 132)                  # accelerando through the build
    tp.set(T(S['pause']), 132)
    tp.ramp(T(sg), T(sg + 1), 132, 128)
    tp.set(T(sg + 1), 128)
    tp.ramp(T(sg + 16), T(sg + 17), 128, 134)                       # the lift to E major pushes on
    tp.set(T(sg + 17), 134)
    tp.ramp(T(S['coda']), T(S['coda'] + 8), 134, 112)               # fall back to the opening tempo

    # ============================================================ helpers
    def runs(b0, b1):
        out = []
        for t0, t1, c in h.span(T(b0), T(b1)):
            if out and out[-1][2].name == c.name and abs(out[-1][1] - t0) < 1e-6:
                out[-1] = (out[-1][0], t1, c)
            else:
                out.append((t0, t1, c))
        return out

    def tone(c, lo, hi, k):
        ts = c.tones_in(lo, hi)
        return ts[k % len(ts)]

    def pads(p, b0, b1, lo, hi, nv=3, vel=64, over=0.05):
        prev = None
        for t0, t1, c in runs(b0, b1):
            prev = p.pad(t0, t1 - t0, c, lo, hi, nv, vel, prev, over)

    def grid(p, b0, b1, pat, pick, vel=80, step=0.5, dur=0.9):
        for b in range(b0, b1):
            for i, ch in enumerate(pat):
                if ch in '. ':
                    continue
                t = T(b) + i * step
                c = h.at(t + 0.01)
                p.add(t, step * dur, pick(c, i, b), vel + (14 if ch == 'X' else (-22 if ch == 'o' else 0)))

    def chord_end(t):
        for a, e, c in h.seg:
            if a <= t + 1e-6 < e:
                return e
        return t + 1

    def rt(c, lo, hi):
        """lowest pitch of the chord ROOT (not the slash bass) in lo..hi: for power chords"""
        return [q for q in range(lo, hi + 1) if q % 12 == c.root][0]

    def arps(p, b0, b1, lo, hi, order, vel=50, step=0.5, dur=1.4):
        for b in range(b0, b1):
            for i in range(int(round(3.0 / step))):
                t = T(b) + i * step
                c = h.at(t + 0.01)
                p.add(t, min(dur, chord_end(t) - t), tone(c, lo, hi, order[i % len(order)]), vel + (6 if i == 0 else 0))

    def bassline(p, b0, b1, pat, lo, hi, vel=90):
        for b in range(b0, b1):
            for i, ch in enumerate(pat):
                if ch in '. ':
                    continue
                t = T(b) + i * 0.5
                c = h.at(t + 0.01)
                root = c.root_in(lo, hi)[0]
                if ch in 'Rr':
                    pit = root
                elif ch == 'F':
                    pit = root + 7 if root + 7 <= hi else root - 5
                elif ch == '8':
                    pit = root + 12 if root + 12 <= hi else root
                elif ch == '3':
                    pit = root + c.iv[1]
                else:   # 'A': approach the next bar's root from a half step below (even bars) or a whole step above (odd bars)
                    nc = h.at(T(b + 1) + 0.01) or h.at(0.01)
                    nr = min(nc.root_in(lo, hi), key=lambda q: abs(q - root))
                    pit = nr - 1 if b % 2 == 0 else nr + 2
                p.add(t, 0.45, pit, vel + (12 if ch == 'R' else (-10 if ch == 'r' else 0)))

    def dr(p, b0, b1, pats, vel=90, step=0.5):
        for b in range(b0, b1):
            for note, pat in pats.items():
                p.hits(T(b), pat, note, step=step, vel=vel)

    def tomfill(p, bar_end, beats=1.5, notes=(50, 48, 47, 45, 43, 41), v0=64, v1=112, step=0.25):
        k = int(beats / step)
        for i in range(k):
            p.add(T(bar_end) - beats + i * step, step * 1.1, notes[min(len(notes) - 1, i * len(notes) // k)], v0 + (v1 - v0) * i / max(1, k - 1))

    def gliss(p, t, lo, hi, v0=48, v1=92, up=True, step=0.125, pcs=(2, 4, 6, 9, 11)):
        ps = [q for q in range(lo, hi + 1) if q % 12 in pcs]
        p.run(t, ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.8)

    def L(p, bar, deg, scale=None, vel=90, octv=0, steps=0, beat=0.0, **kw):
        return p.line(T(bar, beat), (scale or sc).mn(deg, octv, steps), vel=vel, **kw)

    def cell(p, bar, beat, r, minor=False, vel=92, inv=False, third=None):
        third = third if third is not None else (3 if minor else 4)
        ps = [r - 5, r, r + third, r + 7]
        if inv:
            ps = ps[::-1]
        t = T(bar, beat)
        for d_, q, k in zip((1, .5, 1, .5), ps, range(4)):
            p.add(t, d_ + 0.02, q, vel + (6 if k == 0 else 0))
            t += d_

    def tail(p, bar, beat, pitches, vel=92):
        t = T(bar, beat)
        for d_, q in zip((1.5, .5, .5, .5), pitches):
            p.add(t, d_ + 0.02, q, vel)
            t += d_

    def down(top_deg, scale=None):
        scale = scale or sc
        return [scale.pitch(top_deg - i) for i in range(4)]

    def flow(p, b0, b1, lead, lo, hi, vel=84, scale=None):
        """eighth-note countermelody: per bar a stepwise path between chord tones, moving against the direction of `lead`"""
        scale = scale or sc
        cur = None
        for b in range(b0, b1):
            t0 = T(b)
            c0, c1 = h.at(t0 + 0.01), (h.at(T(b + 1) + 0.01) or h.at(0.01))
            ln = [x for x in lead.notes if t0 <= x[0] < T(b + 1)]
            dirn = (1 if ln[-1][2] > ln[0][2] else -1) if len(ln) >= 2 else (1 if b % 2 else -1)
            nl = sorted({q for q in range(lo, hi + 1) if q % 12 in scale.pcs()} | set(c0.tones_in(lo, hi)) | set(c1.tones_in(lo, hi)))
            if cur is None:
                cur = min(c0.tones_in(lo, hi), key=lambda q: abs(q - (lo + hi) / 2))
            start = min(c0.tones_in(lo, hi), key=lambda q: abs(q - cur))
            goal = min(c1.tones_in(lo, hi), key=lambda q: abs(q - (start - 5 * dirn)))
            i0, i1 = nl.index(start), nl.index(goal)
            wig = [0, 1, 0, -1, 0, 1] if abs(i1 - i0) <= 1 else [0] * 6
            for k in range(6):
                idx = max(0, min(len(nl) - 1, i0 + round((i1 - i0) * k / 6) + wig[k] * (1 if k % 2 else 0)))
                p.add(t0 + k * 0.5, 0.45, nl[idx], vel + (8 if k == 0 else (-6 if k % 3 else 0)))
                cur = nl[idx]

    def inner(p, b0, b1, lo, hi, vel=64, dur=2.85):
        """slow inner voice: one chord tone per bar, the nearest one that is not the previous pitch (smooth, no clashes by construction)"""
        prev = None
        for b in range(b0, b1):
            c = h.at(T(b) + 0.01)
            ts = c.tones_in(lo, hi)
            cand = [q for q in ts if q != prev] or ts
            q = min(cand, key=lambda x: abs(x - (prev if prev is not None else (lo + hi) / 2)))
            p.add(T(b), min(dur, chord_end(T(b)) - T(b)), q, vel)
            prev = q

    # ============================================================ parts
    def mk(name, inst, layer, **kw):
        return s.part(name, inst, layer, **kw)
    # ---- int
    horn, trp, suo, erh, diz, vn1 = (mk('lead_horn', 'horn_solo', 'int'), mk('lead_trumpet', 'trumpet', 'int'), mk('lead_suona', 'suona', 'int'),
                                      mk('lead_erhu', 'erhu', 'int'), mk('lead_dizi', 'dizi', 'int'), mk('lead_vn1', 'vn1', 'int'))
    hrns = mk('lead_horns', 'horn', 'int', gain=-1)
    cer, ctb, ccl = mk('counter_erhu', 'erhu', 'int', gain=-2), mk('counter_trombone', 'trombone', 'int'), mk('counter_cello', 'cello_solo', 'int')
    padS, choir, brass = mk('pad_strings', 'str_ens', 'int'), mk('choir', 'choir', 'int'), mk('brass_hits', 'brass', 'int')
    ov2, ova, ovc = mk('ost_vn2', 'vn2_fast', 'int'), mk('ost_va', 'va_fast', 'int'), mk('ost_vc', 'vc_fast', 'int')
    vtr, pipa, guz, harp = mk('vn_trem', 'vn_trem', 'int'), mk('pipa', 'pipa', 'int'), mk('guzheng', 'guzheng', 'int'), mk('harp', 'harp', 'int')
    gm, gd1, gd2 = mk('gtr_mute', 'gtr_mute', 'int'), mk('gtr_dist', 'gtr_dist', 'int'), mk('gtr_dist2', 'gtr_dist2', 'int')
    bp, tuba, cbb = mk('bass_pick', 'bass_pick', 'int'), mk('tuba', 'tuba', 'int'), mk('cb_fast', 'cb_fast', 'int')
    tk, tg, kit, tim = mk('taiko_low', 'taiko', 'int', gain=1.5), mk('tanggu', 'tanggu', 'int'), mk('kit_power', 'kit_power', 'int'), mk('timp', 'timp', 'int')
    cym, wb, riser, hit = mk('kit_orch', 'kit_orch', 'int'), mk('woodblock', 'woodblock', 'int'), mk('riser', 'revcym', 'int'), mk('orch_hit', 'orch_hit', 'int')
    bells = mk('bells', 'bells', 'int')
    # ---- calm
    dzc, erc, hnc = mk('lead_dizi_c', 'dizi', 'calm'), mk('lead_erhu_c', 'erhu', 'calm'), mk('lead_horn_c', 'horn_solo', 'calm', gain=-2)
    xic, cec = mk('counter_xiao_c', 'xiao', 'calm'), mk('counter_erhu_c', 'erhu_v', 'calm', gain=-2)
    hpc, gzc, psc = mk('harp_c', 'harp', 'calm'), mk('guzheng_c', 'guzheng', 'calm'), mk('pad_strings_c', 'str_ens', 'calm')
    chc, vpc, cpc, bpc = mk('choir_c', 'choir_ooh', 'calm'), mk('vn_pizz_c', 'vn_pizz', 'calm'), mk('vc_pizz_c', 'vc_pizz', 'calm'), mk('cb_pizz_c', 'cb_pizz', 'calm')
    tkc, wbc, blc, vcc = mk('taiko_c', 'taiko', 'calm', gain=1.0), mk('woodblock_c', 'woodblock', 'calm'), mk('bells_c', 'bells', 'calm'), mk('vc_c', 'vc', 'calm')

    I0, R0, H0, K0, L0, B0, P0, G0, C0 = (S[k] for k in ('intro', 'ride', 'heir', 'break', 'lament', 'build', 'pause', 'surge', 'coda'))

    # ============================================================ 1. INTRO: dusk, the call from far away (bars 0-7)
    L(horn, I0, ZA1, vel=66); horn.dyn([(T(I0), 70), (T(I0 + 2), 96)])
    L(horn, I0 + 4, ZA2, vel=76)
    L(hnc, I0, ZA1, vel=58, octv=0)
    L(hnc, I0 + 4, ZA2, vel=62)
    L(xic, I0 + 2, "5,/1 1/.5 3/1 5/.5 1'/3", vel=54, octv=0)           # xiao answers from the hills
    L(diz, I0 + 6, "5/.5 6/.5 1'/.5 3'/.5 2'/.5 1'/.5 7/1.5 5/1.5", vel=64, octv=1)
    L(dzc, I0 + 6, "5/.5 6/.5 1'/.5 3'/.5 2'/.5 1'/.5 7/1.5 5/1.5", vel=56, octv=1)
    pads(padS, I0, I0 + 8, 45, 69, 3, vel=50); padS.dyn([(T(I0), 55), (T(I0 + 7), 90)])
    pads(psc, I0, I0 + 8, 45, 69, 3, vel=46); psc.dyn([(T(I0), 55), (T(I0 + 7), 85)])
    pads(vtr, I0 + 3, I0 + 8, 55, 74, 3, vel=40); vtr.dyn([(T(I0 + 3), 30), (T(I0 + 8), 100)])
    for b in range(I0, I0 + 4):
        cbb.add(T(b), 2.8, 38, 70)
    for t0, t1, c in runs(I0 + 4, I0 + 8):
        cbb.add(t0, min(2.9, t1 - t0), c.root_in(26, 50)[0], 74)
    bells.add(T(I0), 2.8, 62, 58); bells.add(T(I0 + 3), 2.8, 69, 50); bells.add(T(I0 + 6, 1.5), 1.4, 62, 54)
    blc.add(T(I0), 2.8, 62, 50); blc.add(T(I0 + 4), 2.8, 69, 44)
    for b in range(I0, I0 + 8):
        tkc.hits(T(b), 'X..x..', 41, vel=44)
        if b >= I0 + 2:
            tim.hits(T(b), 'X..x..', 38, vel=52 + 3 * (b - I0))
    tim.roll(T(I0 + 7, 1.5), T(I0 + 8), 38, 60, 104, 0.125)
    for b in range(I0 + 4, I0 + 8):
        wbc.hits(T(b), '..x..x', 72, vel=44); wb.hits(T(b), '..x..x', 72, vel=48)
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 60)
    for b in range(I0 + 5, I0 + 8):
        tg.hits(T(b), 'o.xo.x', 60, vel=46)
    gliss(gzc, T(I0 + 7, 1.5), 50, 86, 40, 80); gliss(guz, T(I0 + 7, 1.5), 50, 86, 44, 86)
    arps(hpc, I0 + 1, I0 + 8, 50, 86, [0, 1, 2, 3, 2, 1], vel=44)
    arps(harp, I0 + 2, I0 + 8, 50, 86, [0, 1, 2, 3, 2, 1], vel=40)
    tomfill(kit, R0, beats=1.5); cym.add(T(R0), 4, 49, 104)

    # ============================================================ 2. RIDE: the gallop, theme Z twice (bars 8-23)
    ra, rb = R0, R0 + 8
    # statement 1 (half close): trumpet + horns, dizi + soft horn in calm
    L(trp, ra, ZA1 + ' ' + ZA2 + ' ' + ZB_HALF, vel=100)
    L(horn, ra, ZA1 + ' ' + ZA2 + ' ' + ZB_HALF, vel=92, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-12, t0=T(ra), t1=T(ra + 8))
    L(dzc, ra, ZA1 + ' ' + ZA2 + ' ' + ZB_HALF, vel=66, octv=1)
    L(hnc, ra, ZA1 + ' ' + ZA2 + ' ' + ZB_HALF, vel=62)
    # statement 2 (full close): suona calls, trumpet answers, all join on the close; violins + erhu in octaves
    L(suo, rb, "5,/1 ^2 1/.5 3/1 ^4 5/.5 ^2' 1'/1.5 7/.5 6/.5 5/.5", vel=96, octv=1)
    L(trp, rb + 2, ZA2 + ' ' + ZB_FULL, vel=104)
    L(suo, rb + 4, ZB_FULL, vel=94, octv=1)
    L(horn, rb, ZA1 + ' ' + ZA2 + ' ' + ZB_FULL, vel=90, octv=-1)
    L(vn1, rb + 4, ZB_FULL, vel=96, octv=1)
    L(erc, rb, ZA1 + ' ' + ZA2, vel=70, octv=1); L(erc, rb + 4, slur(ZB_FULL), vel=74, octv=1)
    L(erh, rb + 4, slur(ZB_FULL), vel=84, octv=1)
    # inner counterline (slow, against the dotted call): violas / calm cello, a 3-beat note per bar
    inner(ccl, rb, rb + 8, 43, 64, 66)
    pads(padS, ra, rb + 8, 48, 72, 3, vel=52)
    pads(psc, ra, rb + 8, 48, 72, 3, vel=48)
    pads(brass, rb + 4, rb + 8, 50, 74, 4, vel=72)
    # gallop bed (int): spiccato pairs, taiko, tanggu, bass; kit and guitar join on statement 2
    grid(ov2, ra, rb + 8, 'Xx.xx.', lambda c, i, b: tone(c, 62, 81, (i // 3) * 2 + b % 2), vel=70)
    grid(ova, ra, rb + 8, 'Xx.xx.', lambda c, i, b: tone(c, 50, 69, (i // 3) + (b % 3)), vel=66)
    grid(ovc, ra, rb + 8, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=76, step=0.5)
    dr(tk, ra, rb + 8, {38: 'X.xX.x'}, vel=92)
    dr(tg, ra, rb + 8, {60: 'o.xo.x'}, vel=56)
    bassline(bp, ra, rb + 8, 'R.rR.A', 34, 60, vel=86)
    bassline(tuba, rb + 4, rb + 8, 'R..F..', 30, 54, vel=84)
    dr(kit, rb, rb + 8, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=84)
    grid(gm, rb, rb + 8, 'XxxXxx', lambda c, i, b: c.root_in(40, 55)[0], vel=70)
    grid(pipa, ra, rb + 8, 'o.xo.x', lambda c, i, b: tone(c, 57, 80, (i // 3) + 1 + b % 2), vel=60)
    for b in (ra + 4, rb, rb + 4):
        cym.add(T(b), 3, 49, 96)
    tomfill(kit, rb); tomfill(kit, rb + 8)
    # calm gallop: pizzicato, woodblock, soft taiko, harp
    grid(vpc, ra, rb + 8, 'Xx.xx.', lambda c, i, b: tone(c, 62, 81, (i // 3) * 2 + b % 2), vel=54)
    grid(cpc, ra, rb + 8, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=62)
    dr(tkc, ra, rb + 8, {41: 'X..x..'}, vel=50)
    dr(wbc, ra, rb + 8, {72: 'o.xo.x'}, vel=40)
    arps(hpc, ra, rb + 8, 50, 86, [0, 2, 1, 3, 2, 1], vel=48)
    arps(guz, ra, ra + 8, 50, 86, [0, 2, 1, 3, 2, 1], vel=46, dur=2.4)
    gliss(gzc, T(rb), 50, 90, 44, 92); gliss(guz, T(rb + 4), 50, 90, 50, 98)
    gliss(guz, T(rb), 50, 90, 50, 98, up=True)
    for b in range(ra, rb + 8):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 60)

    # ============================================================ 3. HEIR: the Shu motif, then the lullaby (bars 24-39)
    hb0 = H0
    # Shu motif A1/A2 (erhu, dizi octave above in int); calm: erhu + soft horn
    L(erh, hb0, slur(SA1 + ' ' + SA2), vel=92, octv=1)
    L(erc, hb0, slur(SA1 + ' ' + SA2), vel=76, octv=1)
    L(diz, hb0, SA1 + ' ' + SA2, vel=70, octv=1)
    # lullaby: dizi sings it (octave up), erhu answers below with the counterline; violins join the repeat
    bt = BT1 + ' ' + BT2
    L(diz, hb0 + 4, trill(bt), vel=84, octv=1)
    L(dzc, hb0 + 4, trill(bt), vel=76, octv=1)
    flow(cer, hb0 + 4, hb0 + 12, diz, 62, 84, vel=72)
    flow(cec, hb0 + 4, hb0 + 12, dzc, 62, 84, vel=64)
    L(vn1, hb0 + 8, bt, vel=82, octv=1)
    # transition (bars 12-15): cells passed up the chords, the gallop wakes
    for k_, (r_, mn_) in enumerate([(67, False), (64, True), (62, False)]):
        cell(trp, hb0 + 12 + k_, 0, r_, mn_, vel=76 + 6 * k_)
        cell(hnc, hb0 + 12 + k_, 0, r_, mn_, vel=60 + 4 * k_)
    tail(trp, hb0 + 15, 0, [76, 74, 73, 71], vel=96); tail(hnc, hb0 + 15, 0, [76, 74, 73, 71], vel=72)
    pads(padS, hb0, hb0 + 16, 45, 69, 4, vel=54); padS.dyn([(T(hb0), 80), (T(hb0 + 8), 100), (T(hb0 + 16), 110)])
    pads(psc, hb0, hb0 + 16, 45, 69, 4, vel=50)
    pads(chc, hb0 + 4, hb0 + 16, 55, 76, 3, vel=46); chc.dyn([(T(hb0 + 4), 60), (T(hb0 + 12), 100)])
    arps(hpc, hb0, hb0 + 16, 50, 86, [0, 1, 2, 3, 2, 1], vel=50); arps(harp, hb0, hb0 + 16, 50, 86, [0, 2, 1, 3, 2, 1], vel=46)
    arps(guz, hb0 + 4, hb0 + 16, 43, 79, [0, 1, 2, 1], vel=48, step=0.75, dur=1.6)
    arps(gzc, hb0 + 4, hb0 + 12, 43, 79, [0, 1, 2, 1], vel=46, step=0.75, dur=1.6)
    for b in range(hb0, hb0 + 16):
        r_ = h.at(T(b) + 0.01).root_in(33, 50)[0]
        bpc.add(T(b), 0.6, r_, 58); bpc.add(T(b, 1.5), 0.6, r_ + 7 if r_ + 7 < 55 else r_, 52)
        vpc.add(T(b), 0.4, tone(h.at(T(b) + 0.01), 62, 76, b), 50)
    grid(vpc, hb0 + 4, hb0 + 16, '.x.x.x', lambda c, i, b: tone(c, 60, 80, i // 2 + b % 2), vel=44)
    grid(cpc, hb0, hb0 + 16, 'X..x..', lambda c, i, b: c.root_in(36, 55)[0], vel=56)
    dr(tkc, hb0, hb0 + 16, {41: 'X..x..'}, vel=44)
    dr(tk, hb0, hb0 + 16, {38: 'X..x..'}, vel=70)
    dr(tg, hb0 + 8, hb0 + 16, {60: 'o.xo.x'}, vel=50)
    dr(wbc, hb0 + 8, hb0 + 16, {72: '..x..x'}, vel=36); dr(wb, hb0 + 8, hb0 + 16, {72: '..x..x'}, vel=40)
    bassline(bp, hb0 + 4, hb0 + 16, 'R..r..', 34, 60, vel=72)
    bassline(cbb, hb0, hb0 + 4, 'R.....', 28, 50, vel=64)
    grid(ov2, hb0 + 8, hb0 + 16, 'xx.xx.', lambda c, i, b: tone(c, 62, 81, (i // 3) * 2 + b % 2), vel=52)
    grid(ova, hb0 + 12, hb0 + 16, 'Xx.xx.', lambda c, i, b: tone(c, 50, 69, (i // 3) + (b % 3)), vel=60)
    grid(ovc, hb0 + 12, hb0 + 16, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=70)
    dr(kit, hb0 + 12, hb0 + 16, {36: 'X..X..', 42: 'x.x.x.'}, vel=70)
    kit.roll(T(hb0 + 15, 1.5), T(hb0 + 16), 38, 50, 100, 0.25); tomfill(kit, hb0 + 16, beats=0.5)
    gliss(gzc, T(hb0 + 4), 55, 90, 40, 86); gliss(guz, T(hb0 + 4), 55, 90, 44, 92)
    gliss(guz, T(hb0 + 12), 55, 90, 50, 100)
    cym.add(T(hb0 + 16), 3, 49, 100)

    # ============================================================ 4. BREAK THROUGH: development of Z (bars 40-59)
    k0 = K0
    # P1 (D C G D): trumpet calls (cells down a step), suona answers
    cell(trp, k0, 0, 62, vel=96); cell(trp, k0 + 1, 0, 60, vel=98)
    cell(suo, k0 + 2, 0, 79, vel=94); tail(suo, k0 + 3, 0, [86, 85, 83, 81], vel=96)
    cell(horn, k0, 0, 50, vel=88); cell(horn, k0 + 1, 0, 48, vel=90); cell(horn, k0 + 2, 0, 55, vel=90); tail(horn, k0 + 3, 0, [62, 61, 59, 57], vel=92)
    # P2 (Bm A G A7): horn + trombone call, trumpet answers (sequence)
    cell(horn, k0 + 4, 0, 59, True, vel=94); cell(horn, k0 + 5, 0, 57, vel=96)
    cell(ctb, k0 + 4, 0, 47, True, vel=90); cell(ctb, k0 + 5, 0, 45, vel=90)
    cell(trp, k0 + 6, 0, 67, vel=100); tail(trp, k0 + 7, 0, [76, 74, 73, 71], vel=102)
    cell(suo, k0 + 6, 0, 79, vel=90); tail(suo, k0 + 7, 0, [88, 86, 85, 83], vel=92)
    cell(ctb, k0 + 6, 0, 55, vel=90); tail(ctb, k0 + 7, 0, [57, 55, 54, 52], vel=94)
    # P3 (Em F#m G A): all together, the cell sequenced up a step each bar
    for k_, (r_, mn_) in enumerate([(64, True), (66, True), (67, False), (69, False)]):
        cell(trp, k0 + 8 + k_, 0, r_, mn_, vel=98 + 3 * k_)
        cell(suo, k0 + 8 + k_, 0, r_ + 12, mn_, vel=92 + 3 * k_)
        cell(hrns, k0 + 8 + k_, 0, r_ - 12, mn_, vel=88 + 3 * k_)
        ctb.add(T(k0 + 8 + k_), 2.9, r_ - 24, 94)
    # P4 (Bb C Gm A7): the call turned upside down (descending arpeggios), the enemy closes in
    for k_, (r_, mn_) in enumerate([(70, False), (72, False), (67, True), (69, False)]):
        cell(trp, k0 + 12 + k_, 0, r_, mn_, vel=100, inv=True)
        cell(hrns, k0 + 12 + k_, 0, r_ - 12, mn_, vel=96, inv=True)
        cell(ctb, k0 + 12 + k_, 0, r_ - 24 if r_ - 24 >= 45 else r_ - 12, mn_, vel=98, inv=True)
        cell(suo, k0 + 12 + k_, 0, r_, mn_, vel=88, inv=True)
    # P5 (G A D/F# F#7): the second half of Z, slowing toward the lament
    L(trp, k0 + 16, "6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 7/3", vel=104)
    L(vn1, k0 + 16, "6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 7/3", vel=96, octv=1)
    L(horn, k0 + 16, "6,/1.5 1/1 2/.5 3/1.5 2/1 7,/.5 1/1 6,/.5 5,/1 3,/.5 7,/3", vel=94)
    L(erh, k0 + 16, slur("6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 7/3"), vel=86, octv=1)
    # calm layer carries the same development with dizi and erhu
    for k_, r_ in enumerate([62, 60, 67]):
        cell(dzc, k0 + k_, 0, r_ + 12, vel=76)
    tail(dzc, k0 + 3, 0, [86, 85, 83, 81], vel=80)
    for k_, (r_, mn_) in enumerate([(71, True), (69, False), (67, False)]):
        cell(erc, k0 + 4 + k_, 0, r_, mn_, vel=78)
    tail(erc, k0 + 7, 0, [76, 74, 73, 71], vel=82)
    for k_, (r_, mn_) in enumerate([(64, True), (66, True), (67, False), (69, False)]):
        cell(dzc, k0 + 8 + k_, 0, r_ + 12, mn_, vel=80 + 2 * k_)
        cell(hnc, k0 + 8 + k_, 0, r_ - 12, mn_, vel=64)
    for k_, (r_, mn_) in enumerate([(70, False), (72, False), (67, True), (69, False)]):
        cell(erc, k0 + 12 + k_, 0, r_, mn_, vel=82, inv=True)
        cell(hnc, k0 + 12 + k_, 0, r_ - 12, mn_, vel=66, inv=True)
    L(erc, k0 + 16, slur("6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 7/3"), vel=84, octv=1)
    L(dzc, k0 + 16, "6/1.5 1'/1 2'/.5 3'/1.5 2'/1 7/.5 1'/1 6/.5 5/1 3/.5 7/3", vel=74, octv=1)
    # Shu motif inverted in the low strings against P3 (the line the hero holds on to)
    # bed
    pads(padS, k0, k0 + 20, 45, 72, 3, vel=56)
    pads(psc, k0, k0 + 20, 45, 72, 3, vel=50)
    pads(brass, k0 + 8, k0 + 20, 48, 74, 4, vel=78)
    pads(choir, k0 + 12, k0 + 20, 53, 76, 3, vel=66); choir.dyn([(T(k0 + 12), 60), (T(k0 + 16), 105), (T(k0 + 20), 80)])
    pads(chc, k0 + 12, k0 + 20, 55, 76, 3, vel=54)
    grid(ov2, k0, k0 + 20, 'XxxXxx', lambda c, i, b: tone(c, 62, 84, (i // 3) * 2 + b % 3), vel=70)
    grid(ova, k0, k0 + 20, 'Xx.xx.', lambda c, i, b: tone(c, 50, 69, (i // 3) + (b % 3)), vel=68)
    grid(ovc, k0, k0 + 20, 'XxxXxx', lambda c, i, b: c.root_in(36, 55)[0], vel=76)
    grid(pipa, k0, k0 + 20, 'xxxxxx', lambda c, i, b: tone(c, 57, 84, i + b), vel=60)
    grid(gm, k0 + 4, k0 + 20, 'XxxXxx', lambda c, i, b: rt(c, 38, 55), vel=76)
    grid(gd1, k0 + 12, k0 + 20, 'X..X..', lambda c, i, b: rt(c, 40, 52), vel=84, dur=2.6)
    grid(gd2, k0 + 12, k0 + 20, 'X..X..', lambda c, i, b: rt(c, 40, 52) + 7, vel=82, dur=2.6)
    bassline(bp, k0, k0 + 20, 'RrRrFA', 34, 60, vel=88)
    bassline(tuba, k0 + 8, k0 + 20, 'R..R..', 28, 52, vel=88)
    bassline(cbb, k0, k0 + 20, 'R..R..', 28, 50, vel=70)
    dr(tk, k0, k0 + 20, {38: 'XxxXxx'}, vel=90)
    dr(tg, k0, k0 + 20, {60: 'xoxxox'}, vel=62)
    dr(kit, k0, k0 + 8, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=88)
    dr(kit, k0 + 8, k0 + 12, {36: 'XxxXxx', 38: '..X..X', 42: 'xxxxxx'}, vel=92)
    dr(kit, k0 + 12, k0 + 16, {36: 'X..X..', 38: 'o..X.o', 46: 'x.x.x.'}, vel=92)
    dr(kit, k0 + 16, k0 + 20, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=90)
    for b in (k0 + 3, k0 + 7, k0 + 11, k0 + 15):
        tomfill(kit, b + 1, beats=0.75)
    for b in (k0, k0 + 4, k0 + 8, k0 + 12, k0 + 16):
        cym.add(T(b), 3, 49, 98)
    # calm bed
    grid(vpc, k0, k0 + 20, 'Xx.xx.', lambda c, i, b: tone(c, 62, 81, (i // 3) * 2 + b % 3), vel=56)
    grid(cpc, k0, k0 + 20, 'X.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=62)
    dr(tkc, k0, k0 + 20, {41: 'X.xX.x'}, vel=54); dr(wbc, k0, k0 + 20, {72: 'xoxxox'}, vel=40)
    arps(hpc, k0, k0 + 20, 50, 90, [0, 1, 2, 3, 2, 1], vel=52)
    arps(gzc, k0 + 8, k0 + 20, 43, 83, [0, 2, 1, 3, 2, 1], vel=50)
    for b_, up_ in ((k0 + 4, True), (k0 + 8, True), (k0 + 12, False), (k0 + 16, True)):
        gliss(gzc, T(b_), 50, 90, 44, 94, up=up_); gliss(guz, T(b_), 50, 90, 50, 100, up=up_)
    for b in range(k0, k0 + 20):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 62)
        bpc.add(T(b, 1.5), 0.5, h.at(T(b, 1.5) + 0.01).root_in(33, 50)[0] + 7, 56)

    # ============================================================ 5. LAMENT: B minor, the erhu (bars 60-79)
    l0 = L0
    # L1/L2: the lullaby theme turned to B minor (his pain); the violin joins the erhu for the second phrase
    L(erh, l0, slur(LM1), scB, vel=84); L(erc, l0, slur(LM1), scB, vel=78)
    L(erh, l0 + 4, slur(LM2), scB, vel=88); L(erc, l0 + 4, slur(LM2), scB, vel=82)
    L(vn1, l0 + 4, LM2, scB, vel=58)
    # L3: the hopeful turn, the lullaby in D major, high (the child stirs)
    L(erh, l0 + 8, slur(BT1), sc, vel=82, octv=1); L(erc, l0 + 8, slur(BT1), sc, vel=76, octv=1)
    # L4: fear, broken fragments with rests and a cry on the dim7 chord; strings tremolo, timpani roll
    L(erh, l0 + 12, slur(LM4), scB, vel=92); L(erc, l0 + 12, slur(LM4), scB, vel=86)
    L(vn1, l0 + 12, LM4, scB, vel=66, octv=0)
    # L5: recovery, the Shu motif returns on the dizi (hope); the Z call in augmentation (double length) on the horn
    L(diz, l0 + 16, SA1 + ' ' + SA2, vel=70, octv=1); L(dzc, l0 + 16, SA1 + ' ' + SA2, vel=66, octv=1)
    L(horn, l0 + 16, "5,/2 1/1 3/2 4/1 1/3 r/3", scB, vel=70, octv=-1); L(hnc, l0 + 16, "5,/2 1/1 3/2 4/1 1/3 r/3", scB, vel=56, octv=-1)
    inner(ccl, l0, l0 + 20, 43, 64, 66)
    pads(padS, l0, l0 + 20, 45, 69, 4, vel=48); padS.dyn([(T(l0), 70), (T(l0 + 8), 90), (T(l0 + 14), 110), (T(l0 + 20), 80)])
    pads(psc, l0, l0 + 20, 45, 69, 4, vel=46); psc.dyn([(T(l0), 70), (T(l0 + 14), 100), (T(l0 + 20), 80)])
    pads(choir, l0 + 8, l0 + 20, 53, 74, 3, vel=52); choir.dyn([(T(l0 + 8), 50), (T(l0 + 14), 100), (T(l0 + 20), 70)])
    pads(chc, l0 + 4, l0 + 20, 53, 74, 3, vel=44)
    pads(vtr, l0 + 12, l0 + 16, 55, 76, 3, vel=50); vtr.dyn([(T(l0 + 12), 30), (T(l0 + 15), 100), (T(l0 + 16), 40)])
    arps(harp, l0, l0 + 20, 45, 84, [0, 1, 2, 3, 2, 1], vel=44, dur=1.8)
    arps(hpc, l0, l0 + 20, 45, 84, [0, 1, 2, 3, 2, 1], vel=46, dur=1.8)
    for b in range(l0, l0 + 20):
        c_ = h.at(T(b) + 0.01)
        bpc.add(T(b), 2.8, c_.root_in(33, 50)[0], 58)
        vcc.add(T(b), 2.9, c_.root_in(36, 55)[0], 54)
    bassline(cbb, l0, l0 + 20, 'R.....', 28, 50, vel=62)
    for b in range(l0, l0 + 20, 2):
        tk.add(T(b), 1.0, 38, 66 if b < l0 + 12 else 74); tkc.add(T(b), 1.0, 41, 44)
    tim.roll(T(l0 + 14), T(l0 + 16), 38, 40, 100, 0.125)
    tim.add(T(l0 + 16), 2, 38, 70)
    cym.add(T(l0 + 14), 4, 49, 70)
    bells.add(T(l0), 2.8, 71, 56); bells.add(T(l0 + 8), 2.8, 62, 56); blc.add(T(l0), 2.8, 71, 48); blc.add(T(l0 + 12), 2.8, 66, 44)
    gliss(guz, T(l0 + 8), 55, 86, 36, 70, up=False); gliss(gzc, T(l0 + 8), 55, 86, 36, 70, up=False)
    arps(guz, l0 + 16, l0 + 20, 43, 79, [0, 1, 2, 1], vel=44, step=0.75, dur=1.6)
    # ============================================================ 6. BUILD (bars 80-87): accelerating ostinato over an A pedal
    b0 = B0
    L(horn, b0 + 4, "5,/1 1/.5 3/1 5/.5 1'/3", vel=90)
    cell(trp, b0 + 6, 0, 69, third=5, vel=100); trp.add(T(b0 + 7), 3, 76, 106)
    L(hnc, b0 + 4, "5,/1 1/.5 3/1 5/.5 1'/3", vel=70); cell(dzc, b0 + 6, 0, 81, third=5, vel=78); dzc.add(T(b0 + 7), 3, 88, 82)
    for b in range(b0, b0 + 8):
        rate = 0.5 if b < b0 + 4 else 0.25
        for pr, (lo_, hi_, ofs, vel_) in ((ov2, (62, 86, 0, 62)), (ova, (50, 74, 1, 60))):
            k = int(3.0 / rate)
            for i in range(k):
                t = T(b) + i * rate
                c = h.at(t + 0.01)
                pr.add(t, rate * 0.9, tone(c, lo_, hi_, i + ofs), vel_ + int(34 * (b - b0) / 8) + (10 if i % (k // 2) == 0 else 0))
    for b in range(b0, b0 + 8):
        pipa.line(T(b), f"{name_of(tone(h.at(T(b) + 0.01), 64, 84, b))}%/3", vel=52 + 6 * (b - b0))
    pads(padS, b0, b0 + 8, 45, 73, 4, vel=58); padS.dyn([(T(b0), 70), (T(b0 + 8), 120)])
    pads(psc, b0, b0 + 8, 45, 73, 4, vel=52); psc.dyn([(T(b0), 70), (T(b0 + 8), 110)])
    pads(hrns, b0 + 2, b0 + 8, 46, 72, 4, vel=68); hrns.dyn([(T(b0 + 2), 50), (T(b0 + 8), 118)])
    pads(brass, b0 + 4, b0 + 8, 50, 76, 4, vel=74)
    pads(choir, b0 + 4, b0 + 8, 55, 79, 3, vel=64); choir.dyn([(T(b0 + 4), 50), (T(b0 + 8), 112)])
    pads(chc, b0 + 4, b0 + 8, 55, 79, 3, vel=52)
    bassline(bp, b0, b0 + 8, 'R.rR.r', 34, 60, vel=80)
    bassline(tuba, b0 + 4, b0 + 8, 'R.....', 28, 52, vel=86)
    for b in range(b0, b0 + 4):
        tk.hits(T(b), 'X.xX.x', 38, vel=84 + 3 * (b - b0))
    for b in range(b0 + 4, b0 + 8):
        tk.hits(T(b), 'XxxXxx', 38, vel=96)
        tg.hits(T(b), 'xxxxxx', 60, vel=58 + 8 * (b - b0 - 4))
    kit.roll(T(b0 + 4), T(b0 + 6), 38, 50, 96, 0.25); kit.roll(T(b0 + 6), T(b0 + 8), 38, 70, 118, 0.125)
    tim.roll(T(b0), T(b0 + 4), 38, 40, 90, 0.25); tim.roll(T(b0 + 4), T(b0 + 8), 38, 70, 118, 0.125)
    riser.add(T(b0 + 2), 3 * 6, 60, 100)
    cym.add(T(b0 + 4), 3, 49, 90)
    for b in range(b0, b0 + 8):
        tkc.hits(T(b), 'X.xX.x', 41, vel=48 + 3 * (b - b0)); grid(vpc, b, b + 1, 'xxxxxx', lambda c, i, bb: tone(c, 62, 84, i), vel=48 + 5 * (b - b0))
        bpc.add(T(b), 2.8, 45, 60 + 2 * (b - b0))
    arps(hpc, b0, b0 + 8, 50, 90, [0, 1, 2, 3, 2, 1], vel=56, step=0.25, dur=0.9)
    gliss(gzc, T(b0 + 6), 50, 92, 40, 100); gliss(guz, T(b0 + 6), 50, 92, 50, 104)
    # ============================================================ 7. PAUSE: one hit, silence, the drum pickup (bar 88)
    hit.add(T(P0), 1.2, 38, 126); hit.add(T(P0), 1.2, 50, 126); hit.add(T(P0), 1.2, 57, 126)
    tk.add(T(P0), 1.5, 38, 127); cym.add(T(P0), 3, 49, 118); tkc.add(T(P0), 1.5, 41, 90)
    tg.add(T(P0, 2.0), 0.4, 60, 70); tg.add(T(P0, 2.5), 0.4, 60, 96)
    wbc.add(T(P0, 2.0), 0.4, 72, 60); wbc.add(T(P0, 2.5), 0.4, 72, 70)
    # ============================================================ 8. SURGE: the full theme in D major, then the lullaby against the call, then E major (bars 89-112)
    g0 = G0
    # --- S1 (bars 0-7): Z in D major. trumpet + horns + violins carry it; erhu flows against it; trombone holds the Shu motif
    zfull = ZA1 + ' ' + ZA2 + ' ' + ZB_FULL
    L(trp, g0, zfull, vel=112)
    L(vn1, g0, zfull, vel=102, octv=1)
    L(horn, g0, zfull, vel=100, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-14, t0=T(g0), t1=T(g0 + 8))
    L(suo, g0 + 4, ZB_FULL, vel=100, octv=1)
    flow(cer, g0, g0 + 8, trp, 62, 88, vel=90)
    L(ctb, g0, SA1AUG, vel=94)
    inner(ctb, g0 + 4, g0 + 8, 48, 64, 94)
    # calm: erhu carries Z, dizi flows against it
    L(erc, g0, slur(zfull), vel=86, octv=1)
    L(hnc, g0, zfull, vel=70)
    flow(cec, g0, g0 + 8, erc, 62, 88, vel=68)
    # --- S2 (bars 8-15): lullaby in the trumpet + violins, the call as a rhythmic ostinato in horns
    g2 = g0 + 8
    bt2 = BT1 + ' ' + BT2_PIVOT
    L(trp, g2, bt2, vel=108); L(vn1, g2, bt2, vel=100, octv=1)
    L(suo, g2, slur(bt2, 1.5), vel=84, octv=1)
    for b in range(g2, g2 + 8):
        c_ = h.at(T(b) + 0.01)
        r_ = rt(c_, 55, 66)
        cell(hrns, b, 0, r_, c_.iv[1] == 3, vel=96)
        cell(ctb, b, 0, rt(c_, 48, 62), c_.iv[1] == 3, vel=92)
    flow(cer, g2, g2 + 8, trp, 62, 90, vel=88)
    L(erc, g2, slur(bt2), vel=88, octv=1); L(dzc, g2, bt2, vel=76, octv=1)
    flow(cec, g2, g2 + 8, erc, 62, 88, vel=66)
    # --- S3 (bars 16-23): lifted a whole step to E major; the full theme in every voice
    g3 = g0 + 16
    zE = ZA1 + ' ' + ZA2 + ' ' + ZB_FULL
    L(trp, g3, zE, scE, vel=118)
    L(vn1, g3, zE, scE, vel=108, octv=1)
    L(suo, g3, zE, scE, vel=104)
    L(horn, g3, zE, scE, vel=104, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-12, t0=T(g3), t1=T(g3 + 8))
    flow(cer, g3, g3 + 8, trp, 64, 91, vel=94, scale=scE)
    L(diz, g3, trill(zE), scE, vel=80, octv=1)
    L(ctb, g3, SA1AUG, scE, vel=98)
    inner(ctb, g3 + 4, g3 + 8, 50, 66, 98)
    L(erc, g3, slur(zE), scE, vel=90, octv=1); L(hnc, g3, zE, scE, vel=72)
    flow(cec, g3, g3 + 8, erc, 64, 91, vel=70, scale=scE)
    # shared bed of the surge
    pads(padS, g0, g0 + 24, 45, 76, 4, vel=62); pads(psc, g0, g0 + 24, 45, 76, 4, vel=56)
    pads(brass, g0, g0 + 24, 48, 79, 4, vel=84)
    pads(choir, g0, g0 + 8, 53, 79, 3, vel=70); pads(choir, g0 + 8, g0 + 24, 53, 79, 3, vel=78)
    pads(chc, g0, g0 + 24, 55, 79, 3, vel=58)
    grid(ov2, g0, g0 + 24, 'Xx.xx.', lambda c, i, b: tone(c, 62, 86, (i // 3) * 2 + b % 3), vel=76)
    grid(ova, g0, g0 + 24, 'Xx.xx.', lambda c, i, b: tone(c, 50, 74, (i // 3) + (b % 3)), vel=72)
    grid(ovc, g0, g0 + 24, 'X.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=82)
    grid(pipa, g0, g0 + 24, 'xxxxxx', lambda c, i, b: tone(c, 57, 86, i + b), vel=62)
    grid(gm, g0, g0 + 24, 'XxxXxx', lambda c, i, b: rt(c, 38, 55), vel=80)
    grid(gd1, g0 + 8, g0 + 24, 'X..X..', lambda c, i, b: rt(c, 40, 52), vel=88, dur=2.7)
    grid(gd2, g0 + 8, g0 + 24, 'X..X..', lambda c, i, b: rt(c, 40, 52) + 7, vel=86, dur=2.7)
    grid(gd1, g0, g0 + 8, 'X.xX.x', lambda c, i, b: rt(c, 40, 52), vel=84, dur=1.2)
    bassline(bp, g0, g0 + 8, 'RrRrFA', 34, 60, vel=92)
    bassline(bp, g0 + 8, g0 + 16, 'R.r3.A', 34, 60, vel=90)
    bassline(bp, g0 + 16, g0 + 24, 'R8rR.A', 34, 60, vel=94)
    bassline(tuba, g0, g0 + 24, 'R..R..', 28, 54, vel=92)
    bassline(cbb, g0, g0 + 24, 'RrRRrR', 28, 52, vel=80)
    dr(tk, g0, g0 + 24, {38: 'X.xX.x'}, vel=100)
    dr(tg, g0, g0 + 24, {60: 'xoxxox'}, vel=70)
    dr(kit, g0, g0 + 8, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=96)
    dr(kit, g0 + 8, g0 + 16, {36: 'X..X..', 38: '..oX.o', 46: 'x.x.x.', 41: '.....x'}, vel=98)
    dr(kit, g0 + 16, g0 + 24, {36: 'X.xX.x', 38: '..XX.X', 42: 'xxxxxx'}, vel=100)
    for b in (g0, g0 + 4, g0 + 8, g0 + 12, g0 + 16, g0 + 20):
        cym.add(T(b), 3, 49, 104)
    for b in (g0 + 7, g0 + 15, g0 + 23):
        tomfill(kit, b + 1, beats=1.0, v0=80, v1=118)
    for k_ in range(4):
        pipa.line(T(g3 + 4 + k_), f"{name_of(tone(h.at(T(g3 + 4 + k_) + 0.01), 66, 88, k_))}%/3", vel=70)
    for b_, up_ in ((K0, True), (K0 + 8, True), (G0, True), (G0 + 16, True)):
        gliss(pipa, T(b_) - 1.5, 52, 90, 50, 100, up=up_)
    # the lift: a rising riser and a timpani roll into E major
    riser.add(T(g0 + 14), 3 * 2, 60, 96); tim.roll(T(g0 + 14), T(g0 + 16), 40, 60, 118, 0.125)
    tim.add(T(g0), 2, 38, 100)
    # calm bed
    grid(vpc, g0, g0 + 24, 'Xx.xx.', lambda c, i, b: tone(c, 62, 84, (i // 3) * 2 + b % 3), vel=58)
    grid(cpc, g0, g0 + 24, 'X.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=66)
    dr(tkc, g0, g0 + 24, {41: 'X.xX.x'}, vel=58); dr(wbc, g0, g0 + 24, {72: 'xoxxox'}, vel=44)
    arps(hpc, g0, g0 + 24, 50, 90, [0, 1, 2, 3, 2, 1], vel=54, dur=1.2)
    arps(gzc, g0, g0 + 24, 43, 83, [0, 2, 1, 3, 2, 1], vel=52)
    for b_ in (g0, g0 + 4, g0 + 8, g0 + 12, g0 + 16, g0 + 20):
        gliss(gzc, T(b_), 50, 92 if b_ < g0 + 16 else 96, 46, 100, pcs=(2, 4, 6, 9, 11) if b_ < g0 + 16 else (4, 6, 8, 11, 1))
        gliss(guz, T(b_), 50, 92 if b_ < g0 + 16 else 96, 52, 104, pcs=(2, 4, 6, 9, 11) if b_ < g0 + 16 else (4, 6, 8, 11, 1))
    for b in range(g0, g0 + 24):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 64)
        bpc.add(T(b, 1.5), 0.5, h.at(T(b, 1.5) + 0.01).root_in(33, 50)[0] + 7, 58)
    # ============================================================ 9. CODA: the gallop thins, the call returns from far, A pedal (bars 113-120)
    c0 = C0
    L(trp, c0, "6/1.5 1'/1 2'/.5 3'/1.5 1'/1.5", scE, vel=96)
    L(erh, c0, slur("1'/1.5 7/.5 6/.5 5/.5"), scE, vel=76); L(erh, c0 + 1, "6/1.5 5/1.5", sc, vel=74)
    L(erc, c0, slur("1'/1.5 7/.5 6/.5 5/.5"), scE, vel=70); L(erc, c0 + 1, "6/1.5 5/1.5", sc, vel=68)
    cell(horn, c0 + 2, 0, 69, third=5, vel=82); L(horn, c0 + 3, "1'/1.5 7/.5 6/.5 5/.5", sc, vel=80)
    cell(hnc, c0 + 2, 0, 69, third=5, vel=64); L(hnc, c0 + 3, "1'/1.5 7/.5 6/.5 5/.5", sc, vel=62)
    cell(horn, c0 + 5, 0, 69, third=5, vel=64); horn.add(T(c0 + 6), 3, 76, 58)
    cell(xic, c0 + 5, 0, 69, third=5, vel=50); xic.add(T(c0 + 6), 3, 76, 46)
    pads(padS, c0, c0 + 8, 45, 73, 4, vel=56); padS.dyn([(T(c0), 100), (T(c0 + 8), 60)])
    pads(psc, c0, c0 + 8, 45, 73, 4, vel=52); psc.dyn([(T(c0), 95), (T(c0 + 8), 60)])
    pads(hrns, c0 + 1, c0 + 6, 46, 70, 3, vel=60); hrns.dyn([(T(c0 + 1), 90), (T(c0 + 6), 50)])
    pads(chc, c0, c0 + 6, 55, 76, 3, vel=50); chc.dyn([(T(c0), 90), (T(c0 + 6), 50)])
    pads(choir, c0, c0 + 4, 53, 76, 3, vel=62); choir.dyn([(T(c0), 90), (T(c0 + 4), 40)])
    pads(vtr, c0 + 5, c0 + 8, 55, 76, 3, vel=44); vtr.dyn([(T(c0 + 5), 30), (T(c0 + 8), 100)])
    grid(ov2, c0, c0 + 3, 'Xx.xx.', lambda c, i, b: tone(c, 62, 86, (i // 3) * 2 + b % 3), vel=66)
    grid(ovc, c0, c0 + 5, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=70)
    grid(vpc, c0, c0 + 8, 'Xx.xx.', lambda c, i, b: tone(c, 62, 84, (i // 3) * 2 + b % 3), vel=52)
    grid(cpc, c0, c0 + 8, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=58)
    bassline(bp, c0, c0 + 5, 'R.rR.A', 34, 60, vel=80)
    bassline(cbb, c0 + 5, c0 + 8, 'R.....', 28, 50, vel=70)
    dr(tk, c0, c0 + 8, {38: 'X.xX.x'}, vel=80); dr(tkc, c0, c0 + 8, {41: 'X.xX.x'}, vel=50)
    dr(tg, c0, c0 + 5, {60: 'o.xo.x'}, vel=52)
    dr(kit, c0, c0 + 3, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=80)
    grid(gm, c0, c0 + 3, 'XxxXxx', lambda c, i, b: rt(c, 38, 55), vel=70)
    dr(wb, c0 + 3, c0 + 8, {72: '..x..x'}, vel=44); dr(wbc, c0 + 3, c0 + 8, {72: '..x..x'}, vel=40)
    for b in range(c0 + 5, c0 + 8):
        tim.hits(T(b), 'X..x..', 38, vel=60 + 6 * (b - c0 - 5))
    tim.roll(T(c0 + 7, 1.5), T(c0 + 8), 38, 60, 112, 0.125)
    tomfill(kit, c0 + 8, beats=1.0, v0=60, v1=104)
    arps(hpc, c0, c0 + 8, 50, 86, [0, 1, 2, 3, 2, 1], vel=48); arps(harp, c0, c0 + 8, 50, 86, [0, 1, 2, 3, 2, 1], vel=44)
    gliss(gzc, T(c0), 50, 92, 60, 40, up=False, pcs=(4, 6, 8, 11, 1)); gliss(guz, T(c0), 50, 92, 70, 40, up=False, pcs=(4, 6, 8, 11, 1))
    gliss(gzc, T(c0 + 7, 1.5), 50, 86, 40, 80); gliss(guz, T(c0 + 7, 1.5), 50, 86, 44, 86)
    bells.add(T(c0 + 4), 2.8, 69, 50); blc.add(T(c0 + 4), 2.8, 69, 44)

    # ============================================================ dynamics (global arc of each layer; bars)
    arc_i = [(0, 0.58), (4, 0.66), (7.9, 0.80), (8, 0.84), (24, 0.80), (24.1, 0.78), (32, 0.84), (39.5, 0.90), (40, 0.92), (52, 0.96), (56, 1.0), (59, 0.94),
             (60, 0.62), (70, 0.68), (74, 0.74), (79.9, 0.68), (80, 0.74), (87, 0.96), (88, 0.90), (89, 1.0), (112, 1.0), (113, 0.95), (120, 0.65)]
    arc_c = [(0, 0.60), (4, 0.68), (7.9, 0.80), (8, 0.82), (24, 0.78), (24.1, 0.72), (32, 0.76), (39.5, 0.84), (40, 0.88), (56, 0.96), (59, 0.92),
             (60, 0.64), (70, 0.70), (74, 0.76), (79.9, 0.70), (80, 0.74), (87, 0.94), (88, 0.88), (89, 1.0), (112, 1.0), (113, 0.94), (120, 0.66)]
    # mix balance (dB, applied at mix time): bass and body up, bright upper-mid parts down (keeps the spectrum near the shared target curve)
    GAINS = {'ost_vn2': -5, 'ost_va': -1, 'pipa': -5, 'guzheng': -2, 'lead_vn1': -1, 'lead_suona': -2, 'lead_dizi': -3, 'lead_erhu': -2, 'counter_erhu': -2,
             'lead_trumpet': -1.5, 'gtr_dist': -2, 'gtr_dist2': -2, 'gtr_mute': -1, 'vn_trem': -1,
             'bass_pick': 5, 'tuba': 4, 'cb_fast': 3, 'ost_vc': 2, 'lead_horns': 2, 'pad_strings': 2.5, 'choir': 1, 'timp': 1,
             'lead_dizi_c': -2, 'lead_erhu_c': -1.5, 'counter_erhu_c': -2, 'guzheng_c': -1.5, 'vc_c': 3, 'cb_pizz_c': 3, 'vc_pizz_c': 2,
             'pad_strings_c': 2, 'taiko_c': 1,
             'kit_orch': 6, 'kit_power': 3, 'riser': 4, 'bells': 4, 'harp': 3, 'woodblock': 2, 'bells_c': 3, 'harp_c': 2}
    for nm_, g_ in GAINS.items():
        s.parts[nm_].gain += g_
    s.set_macro('int', arc_i)
    s.set_macro('calm', arc_c)
    for p in (erh, erc, erc, cer, cec, ccl):
        p.auto_vib(1.0, 70)

    s.notes['form'] = ("intro 0-7 dusk, D pedal, horn call from afar | ride 8-23 gallop, theme Z twice (half close, full close) | heir 24-39 Shu motif then lullaby B "
                       "| break 40-59 development of Z in five 4-bar phrases | lament 60-79 B minor erhu | build 80-87 accelerating ostinato on A pedal | pause 88 "
                       "| surge 89-112 D major full theme, lullaby against the call, E major lift | coda 113-120 fall back to the opening")
    s.notes['development'] = ("sequence (break P3, cell up a step per bar), inversion (break P4 descending cells), augmentation (lament horn, surge trombone S), diminution (build ostinato), "
                              "fragmentation + dialogue (break P1/P2 trumpet-suona-horn), countermelody (flow lines of erhu), mode change (B minor lament, C natural touches), "
                              "key lift to E major (surge S3), moving bass with approach notes")
    return s

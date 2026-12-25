"""battle_05 - Red Cliffs (208). River at night, the allied fleets, fire ships, the east wind.
A aeolian (A dorian colour in the motif), A mixolydian in the finale. 4/4 with 6/8 passages (set_meters; a 6/8 bar = 3 quarter beats).
Stages: calm river (6/8 barcarolle) -> fleets -> war council -> plan (6/8) -> inferno (ignite, swirl 6/8, inferno) -> east wind (A mixolydian) -> ashes (6/8) back to the river.
Themes (original): R = the river song (6/8, xiao/erhu), F = the fire theme (4/4, syncopated, pipa then brass), E = the east wind (new rising line, finale),
W = the Wu motif of motifs.py (ripple cell), quoted in A dorian (disguised) and in A mixolydian (exact)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs  # noqa: F401

# ---- themes (scale degrees of the scale given at the call; beat = quarter)
R1 = "1/1.5 3/1 2/.5 5/1.5 3/1.5 6/1.5 3/1 1/.5 2/1.5 1/1.5"                     # river song, 4 bars of 6/8, over Am | C | F | G Am
R2 = "3/1.5 5/1 6/.5 1'/1.5 7/1.5 6/1.5 5/.5 4/1 3/1.5 2/.5 1/1"                  # river song answer, over C | Am | Dm | Am
F1, F2, F3, F4 = "1/.5 r/.5 1/.5 3/.5 5/1 4/.5 3/.5", "2/.5 r/.5 2/.5 4/.5 6/1 5/.5 4/.5", "3/.5 r/.5 3/.5 5/.5 7/1 6/.5 5/.5", "5/1.5 4/.5 3/.5 2/.5 1/1"
F5, F6, F7 = "6/.5 r/.5 6/.5 1'/.5 3'/1 2'/.5 1'/.5", "7/.5 r/.5 7/.5 2'/.5 4'/1 3'/.5 2'/.5", "4'/1.5 3'/.5 2'/1 1'/1"
F8, F8E = "1'/2.5 r/.5 5/.5 5/.5", "1'/3 r/1"
FT = ' '.join([F1, F2, F3, F4, F5, F6, F7, F8])                                    # fire theme, 8 bars of 4/4 (chords Am Dm C E7sus4 | F G Dm-E7sus4 Am)
FT_END = ' '.join([F1, F2, F3, F4, F5, F6, F7, F8E])
E1, E2, E3, E4 = "1/1 3/1 5/1 1'/1", "4/1 6/1 1'/1 4'/1", "5/1 7/1 2'/1 5'/1", "1'/1 3'/1 5'/2"      # east wind, rising arpeggio ladder (A D Em A)
E5, E6, E7, E8 = "2/1 4/1 6/1 2'/1", "7,/1 2/1 4/1 7/1", "4/1 6/1 5/1 7/1", "1'/3 r/1"                # second half (Bm G D-E7sus4 A)
ET = ' '.join([E1, E2, E3, E4, E5, E6, E7, E8])
WA1 = "5/.5 6/.5 5/.5 3/.5 2/1 3/1 2/.5 3/.5 2/.5 1/.5 6,/2"                          # Wu motif A1 (motifs.WU) in 4/4
WA2 = "1/.5 2/.5 3/.5 5/.5 6/1 5/1 3/1.5 2/.5 1/1.5 2/.5"                              # Wu motif A2 (last durations adapted)

SECS = [('river', 14, 3.0), ('fleets', 8, 4.0), ('council', 16, 4.0), ('plan', 12, 3.0), ('ignite', 12, 4.0),
        ('swirl', 12, 3.0), ('inferno', 12, 4.0), ('wind', 16, 4.0), ('ashes', 8, 3.0)]


def slur(text, min_dur=1.0):
    out = []
    for i, tok in enumerate(text.split()):
        d = float(tok.split('/')[1].split('@')[0]) if '/' in tok else 1.0
        out.append(('~' + tok) if (i > 0 and d >= min_dur and tok[0] not in 'r-~') else tok)
    return ' '.join(out)


def trill(text, min_dur=1.5, every=2):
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


def trem(text, min_dur=1.0):
    """pipa lunzhi: tremolo (%) on every note of at least min_dur beats"""
    out = []
    for tok in text.split():
        if '/' in tok and tok[0] not in 'r-~^[' and float(tok.split('/')[1].split('@')[0]) >= min_dur:
            head, tl = tok.split('/', 1)
            tok = head + '%/' + tl
        out.append(tok)
    return ' '.join(out)


def build():
    s = Score('battle_05', 'A aeolian', 92, bar_beats=4.0, title='Red Cliffs: fire on the river', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db = 'wu', 2, True, 'hall', -9.0
    S = {nm: s.section(nm, nb) for nm, nb, _ in SECS}
    s.set_meters([bl for _, nb, bl in SECS for _ in range(nb)])
    T, h = s.at, s.harmony
    sc, scD, scM = Scale('A', 'aeolian', 4), Scale('A', 'dorian', 4), Scale('A', 'mixolydian', 4)
    s.allowed_pcs = sc.pcs() | {6, 8}                      # F# (dorian/mixolydian colour) and G# (E major dominant)

    # ============================================================ harmony
    FH = ['Am', 'Dm', 'C', 'E7sus4', 'F', 'G', [(0, 'Dm'), (2, 'E7sus4')], 'Am']
    FHA = ['Am7', 'Dm7', 'C6', 'E7sus4', 'Fadd9', 'G7', [(0, 'Dm7'), (2, 'E7sus4')], 'Am']                 # council, 1st statement: 7ths and added sixths
    FHB = ['Am', 'Bb', 'C', 'E7sus4', 'F', 'G', [(0, 'Dm'), (2, 'E7sus4')], [(0, 'Am'), (2, 'E7sus4')]]    # 2nd statement: Neapolitan Bb (modal mixture)
    FHC = ['Am', 'Dm', 'C7', 'E7sus4', 'F', 'G7', [(0, 'Dm'), (2, 'E7sus4')], 'Am']                        # inferno: C7 is the secondary dominant of F
    h.add(S['river'], ['Asus2', 'Am9', 'Fadd9', 'Aq4', 'Am', 'C', 'F', [(0, 'G'), (1.5, 'Am')], 'C', 'Am', 'Dm7', 'Am', 'F', [(0, 'E7sus4'), (1.5, 'E7')]])
    h.add(S['fleets'], ['Am', 'Am', 'D', 'Am', 'D', 'D', 'Am', [(0, 'E7sus4'), (2, 'E7')]])
    h.add(S['council'], FHA + FHB)
    h.add(S['plan'], ['Am', 'Am', 'F', 'Dm', 'Am', 'C', 'F', [(0, 'G'), (1.5, 'Am')], 'E7sus4', 'Am/E', 'E7sus4', [(0, 'E7sus4'), (1.5, 'E7')]])
    h.add(S['ignite'], FHB[:7] + ['Am'] + ['Dsus2', 'Dsus2', 'Dm7', [(0, 'E7sus4'), (2, 'E7')]])
    h.add(S['swirl'], ['Am', 'C', 'F', [(0, 'G'), (1.5, 'Am')], 'C', 'Am', 'Dm', 'Am', 'F', 'G', 'Am', 'Am/E'])
    h.add(S['inferno'], FHC + ['F', 'G7', 'E7sus4', 'E7'])
    WH = ['A', 'D', 'Em', 'A', 'Bm', 'G', [(0, 'D'), (2, 'E7sus4')], 'A']
    h.add(S['wind'], WH + WH)
    h.add(S['ashes'], ['A', 'Am', 'F', 'C', 'Dm', 'Am', 'E7sus4', [(0, 'E7sus4'), (1.5, 'E7')]])

    # ============================================================ tempo
    tp = s.tempo
    tp.ramp(T(S['river'] + 8), T(S['fleets']), 92, 100)
    tp.ramp(T(S['fleets']), T(S['council']), 100, 104)
    tp.set(T(S['council']), 104)
    tp.set(T(S['plan']), 104)
    tp.ramp(T(S['plan'] + 8), T(S['ignite']), 104, 112)                 # accelerando through the plan's build
    tp.ramp(T(S['ignite']), T(S['ignite'] + 12), 112, 116)
    tp.set(T(S['swirl']), 116)
    tp.ramp(T(S['inferno']), T(S['inferno'] + 12), 116, 128)           # the fire accelerates
    tp.ramp(T(S['wind']), T(S['wind'] + 1), 128, 118)                   # the wind turns: broader
    tp.set(T(S['wind'] + 1), 118)
    tp.ramp(T(S['wind'] + 8), T(S['wind'] + 10), 118, 124)
    tp.set(T(S['wind'] + 10), 124)
    tp.ramp(T(S['ashes']), T(S['ashes'] + 8), 124, 92)                  # embers: back to the river tempo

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

    def chord_end(t):
        for a, e, c in h.seg:
            if a <= t + 1e-6 < e:
                return e
        return t + 1

    def rt(c, lo, hi):
        return [q for q in range(lo, hi + 1) if q % 12 == c.root][0]

    def grid(p, b0, b1, pat, pick, vel=80, step=0.5, dur=0.9):
        for b in range(b0, b1):
            for i, ch in enumerate(pat):
                if ch in '. ':
                    continue
                t = T(b) + i * step
                if t >= T(b + 1) - 1e-6:
                    break
                c = h.at(t + 0.01)
                p.add(t, step * dur, pick(c, i, b), vel + (14 if ch == 'X' else (-22 if ch == 'o' else 0)))

    def arps(p, b0, b1, lo, hi, order, vel=50, step=0.5, dur=1.4):
        for b in range(b0, b1):
            for i in range(int(round(s.bar_len(b) / step))):
                t = T(b) + i * step
                c = h.at(t + 0.01)
                p.add(t, min(dur, chord_end(t) - t), tone(c, lo, hi, order[i % len(order)]), vel + (6 if i == 0 else 0))

    def bassline(p, b0, b1, pat, lo, hi, vel=90):
        for b in range(b0, b1):
            for i, ch in enumerate(pat):
                if ch in '. ':
                    continue
                t = T(b) + i * 0.5
                if t >= T(b + 1) - 1e-6:
                    break
                c = h.at(t + 0.01)
                root = c.root_in(lo, hi)[0]
                if ch in 'Rr':
                    pit = root
                elif ch == 'F':
                    pit = root + 7 if root + 7 <= hi else root - 5
                elif ch == '8':
                    pit = root + 12 if root + 12 <= hi else root
                else:   # approach note to the next bar's root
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

    def gliss(p, t, lo, hi, v0=48, v1=92, up=True, step=0.125, pcs=(9, 0, 2, 4, 7)):
        ps = [q for q in range(lo, hi + 1) if q % 12 in pcs]
        p.run(t, ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.8)

    def L(p, bar, deg, scale=None, vel=90, octv=0, beat=0.0, **kw):
        return p.line(T(bar, beat), (scale or sc).mn(deg, octv), vel=vel, **kw)

    def inner(p, b0, b1, lo, hi, vel=64, dur=2.85):
        prev = None
        for b in range(b0, b1):
            c = h.at(T(b) + 0.01)
            ts = c.tones_in(lo, hi)
            cand = [q for q in ts if q != prev] or ts
            q = min(cand, key=lambda x: abs(x - (prev if prev is not None else (lo + hi) / 2)))
            p.add(T(b), min(dur, chord_end(T(b)) - T(b), s.bar_len(b) - 0.05), q, vel)
            prev = q

    def flow(p, b0, b1, lead, lo, hi, vel=84, scale=None):
        scale = scale or sc
        cur = None
        for b in range(b0, b1):
            t0 = T(b)
            n_ = int(round(s.bar_len(b) / 0.5))
            c0, c1 = h.at(t0 + 0.01), (h.at(T(b + 1) + 0.01) or h.at(0.01))
            ln = [x for x in lead.notes if t0 <= x[0] < T(b + 1)]
            dirn = (1 if ln[-1][2] > ln[0][2] else -1) if len(ln) >= 2 else (1 if b % 2 else -1)
            nl = sorted({q for q in range(lo, hi + 1) if q % 12 in scale.pcs()} | set(c0.tones_in(lo, hi)) | set(c1.tones_in(lo, hi)))
            if cur is None:
                cur = min(c0.tones_in(lo, hi), key=lambda q: abs(q - (lo + hi) / 2))
            start = min(c0.tones_in(lo, hi), key=lambda q: abs(q - cur))
            goal = min(c1.tones_in(lo, hi), key=lambda q: abs(q - (start - 5 * dirn)))
            i0, i1 = nl.index(start), nl.index(goal)
            wig = [0, 1, 0, -1, 0, 1, 0, -1][:n_] + [0] * 8
            for k in range(n_):
                idx = max(0, min(len(nl) - 1, i0 + round((i1 - i0) * k / n_) + (wig[k] if abs(i1 - i0) <= 1 and k % 2 else 0)))
                p.add(t0 + k * 0.5, 0.45, nl[idx], vel + (8 if k == 0 else (-6 if k % 3 else 0)))
                cur = nl[idx]

    def clamp_oct(p):
        for x in p.notes:
            while x[2] > p.inst['hi']:
                x[2] -= 12

    # ============================================================ parts
    def mk(name, inst, layer, **kw):
        return s.part(name, inst, layer, **kw)
    # ---- int
    xia, erh, diz, suo, pip, vn1 = (mk('lead_xiao', 'xiao', 'int'), mk('lead_erhu', 'erhu', 'int'), mk('lead_dizi', 'dizi', 'int'),
                                    mk('lead_suona', 'suona', 'int'), mk('lead_pipa', 'pipa', 'int'), mk('lead_vn1', 'vn1', 'int'))
    trp, horn, hrns = mk('lead_trumpet', 'trumpet', 'int'), mk('lead_horn', 'horn_solo', 'int'), mk('lead_horns', 'horn', 'int')
    cer, ctb, cvn = mk('counter_erhu', 'erhu', 'int'), mk('counter_trombone', 'trombone', 'int'), mk('counter_vn2', 'vn2', 'int')
    padS, choir, chl, brass = mk('pad_strings', 'str_ens', 'int'), mk('choir', 'choir', 'int'), mk('choir_low', 'choir_low', 'int'), mk('brass_hits', 'brass', 'int')
    ov, ova, ovc, vtr = mk('ost_vn', 'vn1_fast', 'int'), mk('ost_va', 'va_fast', 'int'), mk('ost_vc', 'vc_fast', 'int'), mk('vn_trem', 'vn_trem', 'int')
    pipo, guz, harp = mk('pipa_ost', 'pipa', 'int'), mk('guzheng', 'guzheng', 'int'), mk('harp', 'harp', 'int')
    gm, gd1, gd2 = mk('gtr_mute', 'gtr_mute', 'int'), mk('gtr_dist', 'gtr_dist', 'int'), mk('gtr_dist2', 'gtr_dist2', 'int')
    bp, tuba, cbb = mk('bass_pick', 'bass_pick', 'int'), mk('tuba', 'tuba', 'int'), mk('cb_fast', 'cb_fast', 'int')
    tk, tg, kit, tim = mk('taiko_low', 'taiko', 'int', gain=1.5), mk('tanggu', 'tanggu', 'int'), mk('kit_power', 'kit_power', 'int'), mk('timp', 'timp', 'int')
    cym, wb, riser, hit = mk('kit_orch', 'kit_orch', 'int'), mk('woodblock', 'woodblock', 'int'), mk('riser', 'revcym', 'int'), mk('orch_hit', 'orch_hit', 'int')
    bells = mk('bells', 'bells', 'int')
    bsub = mk('bass_sub', 'bass_syn', 'int')
    # ---- calm
    xic, erc, dzc, pic = mk('lead_xiao_c', 'xiao', 'calm'), mk('lead_erhu_c', 'erhu', 'calm'), mk('lead_dizi_c', 'dizi', 'calm'), mk('lead_pipa_c', 'pipa', 'calm')
    cec, hnc = mk('counter_erhu_c', 'erhu_v', 'calm', gain=-2), mk('lead_horn_c', 'horn_solo', 'calm', gain=-2)
    hpc, gzc, psc, chc = mk('harp_c', 'harp', 'calm'), mk('guzheng_c', 'guzheng', 'calm'), mk('pad_strings_c', 'str_ens', 'calm'), mk('choir_c', 'choir_ooh', 'calm')
    vpc, cpc, bpc, vcc = mk('vn_pizz_c', 'vn_pizz', 'calm'), mk('vc_pizz_c', 'vc_pizz', 'calm'), mk('cb_pizz_c', 'cb_pizz', 'calm'), mk('vc_c', 'vc', 'calm')
    tkc, wbc, blc, tgc = mk('taiko_c', 'taiko', 'calm', gain=1.0), mk('woodblock_c', 'woodblock', 'calm'), mk('bells_c', 'bells', 'calm'), mk('tanggu_c', 'tanggu', 'calm')

    RV, FL, CO, PL, IG, SW, IN, WD, AS = (S[k] for k in ('river', 'fleets', 'council', 'plan', 'ignite', 'swirl', 'inferno', 'wind', 'ashes'))

    # ============================================================ 1. RIVER (6/8, bars 0-13): water, xiao, the river song
    inner(xia, RV, RV + 4, 64, 84, 50); inner(xic, RV, RV + 4, 64, 84, 46)
    L(xia, RV + 4, R1, vel=76); L(xic, RV + 4, R1, vel=70); L(vn1, RV + 4, R1, vel=56)
    L(xia, RV + 8, R2, vel=74); L(erh, RV + 8, slur(R2), vel=80); L(erc, RV + 8, slur(R2), vel=74)
    L(xia, RV + 12, "6/3", vel=66); L(xia, RV + 13, "5/3", vel=70); L(xic, RV + 12, "6/3", vel=62); L(xic, RV + 13, "5/3", vel=64)
    arps(guz, RV, RV + 14, 45, 86, [0, 1, 2, 3, 2, 1], vel=52, dur=1.2); arps(gzc, RV, RV + 14, 45, 86, [0, 1, 2, 3, 2, 1], vel=50, dur=1.2)
    arps(harp, RV + 2, RV + 14, 45, 90, [1, 3, 2, 0, 2, 3], vel=44, dur=1.2); arps(hpc, RV + 2, RV + 14, 45, 90, [1, 3, 2, 0, 2, 3], vel=46, dur=1.2)
    pads(padS, RV, RV + 14, 45, 69, 3, vel=46); padS.dyn([(T(RV), 55), (T(RV + 8), 90), (T(RV + 14), 100)])
    pads(psc, RV, RV + 14, 45, 69, 3, vel=44); psc.dyn([(T(RV), 55), (T(RV + 8), 90)])
    pads(chc, RV + 4, RV + 14, 57, 76, 3, vel=44); chc.dyn([(T(RV + 4), 50), (T(RV + 12), 100)])
    pads(choir, RV + 8, RV + 14, 57, 76, 3, vel=46)
    for b in range(RV, RV + 14):
        c_ = h.at(T(b) + 0.01)
        cbb.add(T(b), 2.85, c_.root_in(28, 50)[0], 62); vcc.add(T(b), 2.85, c_.root_in(36, 55)[0], 52)
    bells.add(T(RV), 2.8, 69, 52); bells.add(T(RV + 4), 2.8, 76, 46); bells.add(T(RV + 8), 2.8, 72, 46)
    blc.add(T(RV), 2.8, 69, 46); blc.add(T(RV + 4), 2.8, 76, 42); blc.add(T(RV + 8), 2.8, 72, 42)
    for b in range(RV + 8, RV + 14):
        tkc.add(T(b), 1.0, 41, 44); tim.add(T(b), 1.0, 38, 52)
    for b in range(RV + 4, RV + 14):
        wbc.add(T(b, 1.5), 0.3, 72, 36 + 2 * (b % 2)); wb.add(T(b, 1.5), 0.3, 72, 40)
    gliss(gzc, T(RV + 12, 1.5), 50, 90, 40, 86); gliss(guz, T(RV + 12, 1.5), 50, 90, 44, 90)

    # ============================================================ 2. FLEETS (4/4, bars 14-21): the Wu ripple on the dizi, drums wake
    f0 = FL
    L(diz, f0, WA1, scD, vel=74); L(dzc, f0, WA1, scD, vel=68)
    L(diz, f0 + 2, WA2, scD, vel=76); L(dzc, f0 + 2, WA2, scD, vel=70)
    L(erh, f0 + 4, slur(WA1), scD, vel=78, octv=0); L(erc, f0 + 4, slur(WA1), scD, vel=72)
    L(diz, f0 + 4, trill(WA1), scD, vel=70, octv=1); L(dzc, f0 + 4, trill(WA1), scD, vel=66, octv=1)
    L(xia, f0 + 6, "5/2 3/2 5/2 r/2", vel=64); L(xic, f0 + 6, "5/2 3/2 5/2 r/2", vel=60)
    pads(padS, f0, f0 + 8, 45, 69, 3, vel=50); pads(psc, f0, f0 + 8, 45, 69, 3, vel=46)
    pads(choir, f0 + 4, f0 + 8, 57, 76, 3, vel=50); pads(chc, f0, f0 + 8, 57, 76, 3, vel=44)
    arps(guz, f0, f0 + 8, 45, 86, [0, 2, 1, 3, 2, 1, 3, 2], vel=48, dur=1.2); arps(gzc, f0, f0 + 8, 45, 86, [0, 2, 1, 3, 2, 1, 3, 2], vel=46, dur=1.2)
    arps(harp, f0, f0 + 8, 45, 90, [3, 1, 2, 0], vel=42, dur=1.2); arps(hpc, f0, f0 + 8, 45, 90, [3, 1, 2, 0], vel=44, dur=1.2)
    for b in range(f0, f0 + 8):
        c_ = h.at(T(b) + 0.01)
        pipo.line(T(b), f"{name_of(tone(c_, 57, 79, b))}%/4", vel=40 + 3 * (b - f0)) if b >= f0 + 2 else None
        pic.line(T(b), f"{name_of(tone(c_, 57, 79, b))}%/4", vel=38 + 3 * (b - f0)) if b >= f0 + 2 else None
        bpc.add(T(b), 0.5, c_.root_in(33, 50)[0], 60); bpc.add(T(b, 2), 0.5, c_.root_in(33, 50)[0], 54)
        tkc.hits(T(b), 'X...x...', 41, vel=46)
    dr(tk, f0, f0 + 8, {38: 'X...x...'}, vel=70); dr(tim, f0, f0 + 8, {38: 'X.......'}, vel=54)
    grid(tg, f0 + 4, f0 + 8, '.x.x.x.x', lambda c, i, b: 60, vel=44); grid(tgc, f0 + 4, f0 + 8, '.x.x.x.x', lambda c, i, b: 60, vel=40)
    bassline(cbb, f0, f0 + 8, 'R.......', 28, 50, vel=66)
    grid(ovc, f0 + 4, f0 + 8, 'x.x.x.x.', lambda c, i, b: c.root_in(36, 55)[0], vel=52)
    tomfill(kit, CO, beats=1.0, v0=50, v1=96); cym.add(T(CO), 4, 49, 98)

    # ============================================================ 3. COUNCIL (4/4, bars 22-37): the fire theme, pipa first, then suona and horns
    c0 = CO
    L(pip, c0, trem(FT, 1.0), vel=86)                               # pipa: theme with lunzhi on the long notes
    L(pic, c0, trem(FT, 1.0), vel=70)
    inner(cer, c0, c0 + 8, 62, 80, 62); inner(cec, c0, c0 + 8, 62, 80, 60)
    L(suo, c0 + 8, FT, vel=94); L(erc, c0 + 8, slur(FT), vel=74)
    L(pip, c0 + 8, FT, vel=78, octv=0); L(hnc, c0 + 8, FT, vel=60, octv=-1)
    L(horn, c0 + 8, FT, vel=88, octv=-1)
    hrns.harmonize(suo, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-14, t0=T(c0 + 8), t1=T(c0 + 15))
    flow(cer, c0 + 8, c0 + 15, suo, 62, 88, vel=78)
    pads(padS, c0, c0 + 16, 45, 71, 3, vel=52); pads(psc, c0, c0 + 16, 45, 71, 3, vel=48)
    pads(brass, c0 + 8, c0 + 16, 50, 74, 4, vel=70); pads(choir, c0 + 8, c0 + 16, 55, 76, 3, vel=56); pads(chc, c0 + 8, c0 + 16, 55, 76, 3, vel=48)
    grid(ovc, c0, c0 + 8, 'x.x.x.x.', lambda c, i, b: c.root_in(36, 55)[0], vel=60)
    grid(ovc, c0 + 8, c0 + 16, 'xxxxxxxx', lambda c, i, b: c.root_in(36, 55)[0], vel=66)
    grid(ova, c0 + 4, c0 + 16, 'x.x.x.x.', lambda c, i, b: tone(c, 50, 69, i // 2 + b), vel=56)
    grid(ov, c0 + 8, c0 + 16, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 84, i + b), vel=60)
    dr(tk, c0, c0 + 8, {38: 'X..x..x.'}, vel=84); dr(tk, c0 + 8, c0 + 16, {38: 'X.xxX.xx'}, vel=92)
    dr(tg, c0, c0 + 16, {60: '.xxx.xxx'}, vel=52); dr(tgc, c0, c0 + 16, {60: '.xxx.xxx'}, vel=44)
    dr(tkc, c0, c0 + 16, {41: 'X..x..x.'}, vel=52)
    dr(kit, c0 + 8, c0 + 16, {36: 'X..x..x.', 38: '....X...', 42: 'x.x.x.x.'}, vel=86)
    bassline(bp, c0, c0 + 16, 'R.rR.rAr', 34, 60, vel=84)
    bassline(tuba, c0 + 8, c0 + 16, 'R...R...', 28, 52, vel=84)
    grid(gm, c0 + 12, c0 + 16, 'XxxxXxxx', lambda c, i, b: rt(c, 38, 55), vel=74)
    for b in range(c0, c0 + 16):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 60); bpc.add(T(b, 2.5), 0.5, h.at(T(b, 2.5) + 0.01).root_in(33, 50)[0] + 7, 54)
    arps(hpc, c0, c0 + 16, 50, 88, [0, 1, 2, 3, 2, 1, 2, 3], vel=48, dur=1.0); arps(gzc, c0, c0 + 16, 43, 83, [0, 2, 1, 3, 2, 1, 3, 2], vel=46, dur=1.0)
    for b_ in (c0 + 4, c0 + 8, c0 + 12):
        gliss(gzc, T(b_) - 1, 50, 92, 40, 92); gliss(guz, T(b_) - 1, 50, 92, 46, 98)
    for b_ in (c0 + 8, c0 + 12):
        cym.add(T(b_), 4, 49, 98)
    tomfill(kit, c0 + 8, beats=1.0, v0=50, v1=96); tomfill(kit, c0 + 16, beats=1.0, v0=60, v1=100)

    # ============================================================ 4. PLAN (6/8, bars 38-49): pipa solo, the river song in the dark, then the build
    p0 = PL
    gliss(pip, T(p0), 52, 88, 50, 96); gliss(pic, T(p0), 52, 88, 44, 88)
    for b in range(p0, p0 + 8):
        c_ = h.at(T(b) + 0.01)
        pip.line(T(b, 1.5), f"{name_of(tone(c_, 60, 84, b))}%/1.5", vel=56 + 2 * (b - p0)); pic.line(T(b, 1.5), f"{name_of(tone(c_, 60, 84, b))}%/1.5", vel=46 + 2 * (b - p0))
    L(erh, p0 + 4, slur(R1), vel=70); L(erc, p0 + 4, slur(R1), vel=66)
    inner(horn, p0, p0 + 8, 45, 62, 58); inner(hnc, p0, p0 + 8, 45, 62, 52)
    pads(padS, p0, p0 + 12, 45, 69, 3, vel=48); padS.dyn([(T(p0), 70), (T(p0 + 8), 70), (T(p0 + 12), 125)])
    pads(psc, p0, p0 + 12, 45, 69, 3, vel=46); psc.dyn([(T(p0), 70), (T(p0 + 12), 120)])
    pads(choir, p0 + 8, p0 + 12, 55, 76, 3, vel=58); choir.dyn([(T(p0 + 8), 40), (T(p0 + 12), 120)])
    pads(chc, p0 + 8, p0 + 12, 55, 76, 3, vel=50); pads(brass, p0 + 9, p0 + 12, 48, 72, 4, vel=70); brass.dyn([(T(p0 + 9), 50), (T(p0 + 12), 120)])
    arps(harp, p0, p0 + 12, 45, 90, [0, 1, 2, 3, 2, 1], vel=42, dur=1.0); arps(hpc, p0, p0 + 12, 45, 90, [0, 1, 2, 3, 2, 1], vel=44, dur=1.0)
    for b in range(p0, p0 + 12):
        c_ = h.at(T(b) + 0.01)
        cbb.add(T(b), 2.85, c_.root_in(28, 50)[0], 66); vcc.add(T(b), 2.85, c_.root_in(36, 55)[0], 54)
    dr(tim, p0, p0 + 8, {38: 'X..X..'}, vel=60); dr(tkc, p0, p0 + 8, {41: 'X..X..'}, vel=46)
    dr(tk, p0 + 4, p0 + 8, {38: 'X..x..'}, vel=70); dr(tg, p0 + 4, p0 + 8, {60: '.x.x.x'}, vel=46)
    for b in range(p0 + 8, p0 + 12):                                 # build: accelerating ostinato (8ths, 16ths), rolls, riser
        rate = 0.5 if b < p0 + 10 else 0.25
        for pr, (lo_, hi_, ofs, v_) in ((ov, (62, 86, 0, 58)), (ova, (50, 74, 1, 56))):
            for i in range(int(3.0 / rate)):
                t = T(b) + i * rate
                pr.add(t, rate * 0.9, tone(h.at(t + 0.01), lo_, hi_, i + ofs), v_ + 6 * (b - p0 - 8) + (8 if i % 6 == 0 else 0))
        tk.hits(T(b), 'X.xX.x', 38, vel=84 + 3 * (b - p0 - 8)); tkc.hits(T(b), 'X.xX.x', 41, vel=50 + 3 * (b - p0 - 8))
        bpc.add(T(b), 2.85, h.at(T(b) + 0.01).root_in(33, 50)[0], 58)
    bassline(bp, p0 + 8, p0 + 12, 'R.rR.r', 34, 60, vel=80)
    kit.roll(T(p0 + 10), T(p0 + 11), 38, 50, 96, 0.25); kit.roll(T(p0 + 11), T(p0 + 12), 38, 70, 118, 0.125)
    tim.roll(T(p0 + 8), T(p0 + 12), 38, 40, 118, 0.25)
    riser.add(T(p0 + 8), 3 * 4, 60, 100); cym.add(T(p0 + 10), 3, 49, 88)
    gliss(gzc, T(p0 + 11), 50, 92, 40, 100); gliss(guz, T(p0 + 11), 50, 92, 50, 104)

    # ============================================================ 5. IGNITE (4/4, bars 50-61): fire ships, full orchestra, the fire theme in brass
    g0 = IG
    L(trp, g0, FT, vel=108); L(vn1, g0, FT, vel=98); L(horn, g0, FT, vel=96, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-14, t0=T(g0), t1=T(g0 + 8))
    L(suo, g0 + 4, ' '.join([F5, F6, F7, F8]), vel=92, octv=0)
    flow(cer, g0, g0 + 7, trp, 62, 90, vel=86)
    # bars 8-11: the dominant drive; the Wu ripple cell in the brass answers itself, rising
    for k_, r_ in enumerate((0, 1, 2, 3)):
        trp.line(T(g0 + 8 + k_), scD.mn("5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5", 0), vel=100 + 2 * k_)
        vn1.line(T(g0 + 8 + k_), scD.mn("5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5", 1 if k_ >= 2 else 0), vel=90 + 2 * k_)
        c_ = h.at(T(g0 + 8 + k_) + 0.01)
        hrns.add(T(g0 + 8 + k_), 3.9, rt(c_, 43, 55), 96); hrns.add(T(g0 + 8 + k_), 3.9, rt(c_, 43, 55) + 7, 90)
    pads(padS, g0, g0 + 12, 45, 73, 4, vel=62); pads(psc, g0, g0 + 12, 45, 73, 4, vel=54)
    pads(brass, g0, g0 + 12, 48, 76, 4, vel=84); pads(choir, g0, g0 + 12, 55, 79, 3, vel=70); pads(chl, g0, g0 + 12, 43, 62, 3, vel=64); pads(chc, g0, g0 + 12, 55, 79, 3, vel=56)
    grid(ov, g0, g0 + 12, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 86, i + b), vel=72, step=0.5)
    grid(ova, g0, g0 + 12, 'xxxxxxxx', lambda c, i, b: tone(c, 50, 74, i + 2 * b), vel=68)
    grid(ovc, g0, g0 + 12, 'XxxxXxxx', lambda c, i, b: c.root_in(36, 55)[0], vel=80)
    grid(pipo, g0, g0 + 12, 'xxxxxxxx', lambda c, i, b: tone(c, 57, 86, i + b), vel=62, step=0.5)
    grid(gm, g0, g0 + 12, 'XxxxXxxxXxxxXxxx', lambda c, i, b: rt(c, 38, 55), vel=80, step=0.25)
    grid(gd1, g0 + 4, g0 + 12, 'X...X...', lambda c, i, b: rt(c, 40, 52), vel=88, step=0.5, dur=3.4)
    grid(gd2, g0 + 4, g0 + 12, 'X...X...', lambda c, i, b: rt(c, 40, 52) + 7, vel=86, step=0.5, dur=3.4)
    bassline(bp, g0, g0 + 12, 'RrRrRrAr', 34, 60, vel=92); bassline(tuba, g0, g0 + 12, 'R...R...', 28, 54, vel=90); bassline(cbb, g0, g0 + 12, 'RrRRrRRr', 28, 52, vel=80)
    dr(tk, g0, g0 + 12, {38: 'X..x..x.'}, vel=100); dr(tg, g0, g0 + 12, {60: 'xxoxxxox'}, vel=66)
    dr(kit, g0, g0 + 8, {36: 'X..x..x.', 38: '....X..x', 42: 'xxxxxxxx'}, vel=96)
    dr(kit, g0 + 8, g0 + 12, {36: 'XxxxXxxx', 38: '..X...X.', 46: 'x.x.x.x.'}, vel=98)
    for b_ in (g0, g0 + 4, g0 + 8):
        cym.add(T(b_), 4, 49, 104)
    for b_ in (g0 + 7, g0 + 11):
        tomfill(kit, b_ + 1, beats=1.0, v0=80, v1=118)
    riser.add(T(g0 + 9), 4 * 3, 60, 100)
    # calm bed of the inferno stage
    grid(vpc, g0, g0 + 12, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 84, i + b), vel=52)
    grid(cpc, g0, g0 + 12, 'X...X...', lambda c, i, b: c.root_in(36, 55)[0], vel=62)
    dr(tkc, g0, g0 + 12, {41: 'X..x..x.'}, vel=58); dr(tgc, g0, g0 + 12, {60: 'xxoxxxox'}, vel=46); dr(wbc, g0, g0 + 12, {72: 'x.x.x.x.'}, vel=40)
    arps(hpc, g0, g0 + 12, 50, 90, [0, 1, 2, 3, 2, 1, 2, 3], vel=52, dur=1.0); arps(gzc, g0, g0 + 12, 43, 83, [0, 2, 1, 3, 2, 1, 3, 2], vel=50, dur=1.0)
    L(pic, g0, trem(FT, 1.0), vel=72)
    for b in range(g0, g0 + 12):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 62); bpc.add(T(b, 2.5), 0.5, h.at(T(b, 2.5) + 0.01).root_in(33, 50)[0] + 7, 56)
    gliss(gzc, T(g0 + 8) - 1, 50, 92, 44, 98); gliss(guz, T(g0 + 8) - 1, 50, 92, 52, 104)

    # ============================================================ 6. SWIRL (6/8, bars 62-73): the river song turned to fire
    w0 = SW
    L(horn, w0, R1 + ' ' + R2, vel=94, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-14, t0=T(w0), t1=T(w0 + 8))
    L(vn1, w0 + 4, R2, vel=92, octv=1)
    L(erh, w0, slur(R1 + ' ' + R2), vel=86, octv=1); L(erc, w0, slur(R1 + ' ' + R2), vel=78, octv=1)
    L(suo, w0 + 8, "6/1.5 1'/1.5 7/1.5 2'/1.5 3'/1.5 1'/1.5 5'/1.5 3'/1.5", vel=94)
    L(diz, w0 + 8, trill("1'/1.5 3'/1.5 5'/1.5 3'/1.5 1'/3 6/3"), vel=80, octv=0)
    L(dzc, w0 + 8, trill("1'/1.5 3'/1.5 5'/1.5 3'/1.5 1'/3 6/3"), vel=72, octv=0)
    flow(cer, w0, w0 + 12, trp, 62, 90, vel=82)
    pads(padS, w0, w0 + 12, 45, 73, 4, vel=62); pads(psc, w0, w0 + 12, 45, 73, 4, vel=54); pads(brass, w0, w0 + 12, 48, 76, 4, vel=82)
    pads(choir, w0, w0 + 12, 55, 79, 3, vel=70); pads(chl, w0, w0 + 12, 43, 62, 3, vel=62); pads(chc, w0, w0 + 12, 55, 79, 3, vel=56)
    grid(ov, w0, w0 + 12, 'XxxXxx', lambda c, i, b: tone(c, 62, 86, (i // 3) * 2 + i + b), vel=74)
    grid(ova, w0, w0 + 12, 'XxxXxx', lambda c, i, b: tone(c, 50, 74, i + b), vel=70)
    grid(ovc, w0, w0 + 12, 'X.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=82)
    grid(pipo, w0, w0 + 12, 'xxxxxx', lambda c, i, b: tone(c, 57, 86, i + b), vel=62)
    grid(gm, w0, w0 + 12, 'XxxXxx', lambda c, i, b: rt(c, 38, 55), vel=82)
    grid(gd1, w0 + 4, w0 + 12, 'X..X..', lambda c, i, b: rt(c, 40, 52), vel=88, dur=2.6); grid(gd2, w0 + 4, w0 + 12, 'X..X..', lambda c, i, b: rt(c, 40, 52) + 7, vel=86, dur=2.6)
    bassline(bp, w0, w0 + 12, 'RrRrFA', 34, 60, vel=92); bassline(tuba, w0, w0 + 12, 'R..R..', 28, 54, vel=90); bassline(cbb, w0, w0 + 12, 'R.rR.r', 28, 52, vel=80)
    dr(tk, w0, w0 + 12, {38: 'X.xX.x'}, vel=100); dr(tg, w0, w0 + 12, {60: 'xoxxox'}, vel=68)
    dr(kit, w0, w0 + 12, {36: 'X.xX.x', 38: '...X.o', 42: 'xxxxxx'}, vel=94)
    for b_ in (w0, w0 + 4, w0 + 8):
        cym.add(T(b_), 3, 49, 102)
    tomfill(kit, w0 + 12, beats=1.0, v0=84, v1=118); tomfill(kit, w0 + 4, beats=0.75, v0=70, v1=104); tomfill(kit, w0 + 8, beats=0.75, v0=70, v1=104)
    grid(vpc, w0, w0 + 12, 'Xx.xx.', lambda c, i, b: tone(c, 62, 84, (i // 3) * 2 + b), vel=54); grid(cpc, w0, w0 + 12, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=62)
    dr(tkc, w0, w0 + 12, {41: 'X.xX.x'}, vel=56); dr(tgc, w0, w0 + 12, {60: 'xoxxox'}, vel=44)
    arps(hpc, w0, w0 + 12, 50, 90, [0, 1, 2, 3, 2, 1], vel=52, dur=1.0); arps(gzc, w0, w0 + 12, 43, 83, [0, 2, 1, 3, 2, 1], vel=50, dur=1.0)
    for b_ in (w0, w0 + 4, w0 + 8):
        gliss(gzc, T(b_) - 1, 50, 92, 44, 98); gliss(guz, T(b_) - 1, 50, 92, 50, 102); gliss(pip, T(b_) - 1.5, 52, 90, 50, 100)
    L(pic, w0, trem(R1 + ' ' + R2, 1.0), vel=64)
    for b in range(w0, w0 + 12):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 62); bpc.add(T(b, 1.5), 0.5, h.at(T(b, 1.5) + 0.01).root_in(33, 50)[0] + 7, 56)

    # ============================================================ 7. INFERNO (4/4, bars 74-85): fire theme, ff, accelerating; Wu ripple in the bass; GP on the last bar
    n0 = IN
    L(trp, n0, FT, vel=114); L(vn1, n0, FT, vel=104, octv=1); L(suo, n0, FT, vel=100, octv=0)
    L(horn, n0, FT, vel=100, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-12, t0=T(n0), t1=T(n0 + 7))
    flow(cer, n0, n0 + 7, trp, 62, 90, vel=92)
    ctb.line(T(n0), scD.mn("5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5", -1), vel=96)
    for k_ in range(1, 8):
        c_ = h.at(T(n0 + k_) + 0.01)
        ctb.add(T(n0 + k_), 3.8, rt(c_, 40, 55), 96)
    L(erc, n0, slur(FT), vel=84); L(dzc, n0, trill(FT, 1.0), vel=74, octv=0)
    L(pic, n0, trem(FT, 1.0), vel=70)
    # bars 8-10: dominant pedal, fast; last bar: general pause
    for k_ in range(8, 11):
        trp.line(T(n0 + k_), scD.mn("5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5", 0), vel=104); vn1.line(T(n0 + k_), scD.mn("5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5", 1), vel=96)
    pads(padS, n0, n0 + 11, 45, 73, 4, vel=64); pads(psc, n0, n0 + 11, 45, 73, 4, vel=56); pads(brass, n0, n0 + 11, 48, 76, 4, vel=86)
    pads(choir, n0, n0 + 11, 55, 79, 3, vel=74); pads(chl, n0, n0 + 11, 43, 62, 3, vel=66); pads(chc, n0, n0 + 11, 55, 79, 3, vel=58)
    grid(ov, n0, n0 + 11, 'xxxxxxxxxxxxxxxx', lambda c, i, b: tone(c, 62, 86, i + b), vel=74, step=0.25, dur=0.85)
    grid(ova, n0, n0 + 11, 'xxxxxxxx', lambda c, i, b: tone(c, 50, 74, i + 2 * b), vel=70)
    grid(ovc, n0, n0 + 11, 'XxxxXxxx', lambda c, i, b: c.root_in(36, 55)[0], vel=84)
    grid(pipo, n0, n0 + 11, 'xxxxxxxxxxxxxxxx', lambda c, i, b: tone(c, 57, 86, i + b), vel=60, step=0.25, dur=0.85)
    grid(gm, n0, n0 + 11, 'XxxxXxxxXxxxXxxx', lambda c, i, b: rt(c, 38, 55), vel=84, step=0.25)
    grid(gd1, n0, n0 + 11, 'X...X...', lambda c, i, b: rt(c, 40, 52), vel=90, dur=3.4); grid(gd2, n0, n0 + 11, 'X...X...', lambda c, i, b: rt(c, 40, 52) + 7, vel=88, dur=3.4)
    bassline(bp, n0, n0 + 11, 'RrRrRrAr', 34, 60, vel=94); bassline(tuba, n0, n0 + 11, 'R...R...', 28, 54, vel=92); bassline(cbb, n0, n0 + 11, 'RrRRrRRr', 28, 52, vel=82)
    dr(tk, n0, n0 + 11, {38: 'XxxxXxxx'}, vel=102); dr(tg, n0, n0 + 11, {60: 'xxxxxxxx'}, vel=70)
    dr(kit, n0, n0 + 8, {36: 'X.xxX.xx', 38: '....X...', 42: 'xxxxxxxx'}, vel=100)
    dr(kit, n0 + 8, n0 + 11, {36: 'XxxxXxxx', 38: 'x.x.x.x.', 46: 'x.x.x.x.'}, vel=100)
    for b_ in (n0, n0 + 4, n0 + 8):
        cym.add(T(b_), 4, 49, 106)
    tomfill(kit, n0 + 4, beats=0.75, v0=70, v1=108)
    kit.roll(T(n0 + 10), T(n0 + 11), 38, 70, 120, 0.125); tim.roll(T(n0 + 8), T(n0 + 11), 38, 50, 120, 0.125)
    riser.add(T(n0 + 8), 4 * 3, 60, 100)
    hit.add(T(n0 + 11), 1.5, 45, 126); hit.add(T(n0 + 11), 1.5, 57, 126); hit.add(T(n0 + 11), 1.5, 64, 126)
    tk.add(T(n0 + 11), 1.5, 38, 127); cym.add(T(n0 + 11), 4, 49, 118); tkc.add(T(n0 + 11), 1.5, 41, 90)
    grid(vpc, n0, n0 + 11, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 84, i + b), vel=54); grid(cpc, n0, n0 + 11, 'X...X...', lambda c, i, b: c.root_in(36, 55)[0], vel=64)
    dr(tkc, n0, n0 + 11, {41: 'XxxxXxxx'}, vel=58); dr(tgc, n0, n0 + 11, {60: 'xxxxxxxx'}, vel=46)
    arps(hpc, n0, n0 + 11, 50, 90, [0, 1, 2, 3, 2, 1, 2, 3], vel=54, step=0.25, dur=0.85); arps(gzc, n0, n0 + 11, 43, 83, [0, 2, 1, 3, 2, 1, 3, 2], vel=52, dur=1.0)
    L(hnc, n0, FT, vel=64, octv=-1)
    for b in range(n0, n0 + 11):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 64)
    gliss(gzc, T(n0 + 8), 50, 94, 44, 104); gliss(guz, T(n0 + 8), 50, 94, 52, 108)
    for b_ in (n0 + 4, n0 + 8):
        gliss(pip, T(b_) - 1.5, 52, 90, 50, 100, up=False)

    # ============================================================ 8. WIND (4/4, bars 86-101): the east wind, A mixolydian; the Wu motif in full, in counterpoint
    d0 = WD
    L(trp, d0, ET, scM, vel=112); L(vn1, d0, ET, scM, vel=100); L(horn, d0, ET, scM, vel=98, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-12, t0=T(d0), t1=T(d0 + 7))
    L(ctb, d0, WA1, scM, vel=98, octv=-1); inner(ctb, d0 + 2, d0 + 8, 45, 62, 96)   # Wu motif A1, exact contour (A mixolydian), in the low brass
    flow(cer, d0, d0 + 8, trp, 62, 90, vel=90, scale=scM)
    L(erc, d0, slur(ET), scM, vel=82); L(dzc, d0, trill(ET, 1.0, 1), scM, vel=72, octv=0)
    # second statement: everything up an octave, suona sings it, Wu motif B in the horns
    d2 = d0 + 8
    L(trp, d2, ET, scM, vel=116, octv=0); L(vn1, d2, ET, scM, vel=106, octv=1); L(suo, d2, ET, scM, vel=100, octv=0)
    L(diz, d2, trill(ET, 1.0, 1), scM, vel=84, octv=0)
    L(ctb, d2, WA1, scM, vel=100, octv=-1); inner(ctb, d2 + 2, d2 + 8, 45, 62, 98)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-12, t0=T(d2), t1=T(d2 + 7))
    flow(cer, d2, d2 + 8, trp, 62, 90, vel=92, scale=scM)
    L(erc, d2, slur(ET), scM, vel=86, octv=0); L(hnc, d0, ET, scM, vel=64, octv=-1)
    pads(padS, d0, d0 + 16, 45, 73, 4, vel=64); pads(psc, d0, d0 + 16, 45, 73, 4, vel=58); pads(brass, d0, d0 + 16, 48, 76, 4, vel=88)
    pads(choir, d0, d0 + 16, 55, 79, 3, vel=76); pads(chl, d0, d0 + 16, 43, 62, 3, vel=68); pads(chc, d0, d0 + 16, 55, 79, 3, vel=60)
    grid(ov, d0, d0 + 16, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 86, i + b), vel=74)
    grid(ova, d0, d0 + 16, 'xxxxxxxx', lambda c, i, b: tone(c, 50, 74, i + 2 * b), vel=70)
    grid(ovc, d0, d0 + 16, 'XxxxXxxx', lambda c, i, b: c.root_in(36, 55)[0], vel=84)
    grid(pipo, d0, d0 + 16, 'xxxxxxxx', lambda c, i, b: tone(c, 57, 86, i + b), vel=62)
    grid(gm, d0 + 8, d0 + 16, 'XxxxXxxxXxxxXxxx', lambda c, i, b: rt(c, 38, 55), vel=82, step=0.25)
    grid(gd1, d0, d0 + 16, 'X...X...', lambda c, i, b: rt(c, 40, 52), vel=90, dur=3.4); grid(gd2, d0, d0 + 16, 'X...X...', lambda c, i, b: rt(c, 40, 52) + 7, vel=88, dur=3.4)
    bassline(bp, d0, d0 + 8, 'R.rR.rAr', 34, 60, vel=92); bassline(bp, d0 + 8, d0 + 16, 'R8rR8rAr', 34, 60, vel=94)
    bassline(tuba, d0, d0 + 16, 'R...R...', 28, 54, vel=92); bassline(cbb, d0, d0 + 16, 'RrRRrRRr', 28, 52, vel=82)
    dr(tk, d0, d0 + 16, {38: 'X..x..x.'}, vel=102); dr(tg, d0, d0 + 16, {60: 'xoxxoxxo'}, vel=70)
    dr(kit, d0, d0 + 8, {36: 'X..x..x.', 38: '....X..x', 42: 'xxxxxxxx'}, vel=98)
    dr(kit, d0 + 8, d0 + 16, {36: 'X.xxX.xx', 38: '..X...X.', 42: 'xxxxxxxx', 46: '.x.x.x.x'}, vel=102)
    for b_ in (d0, d0 + 4, d0 + 8, d0 + 12):
        cym.add(T(b_), 4, 49, 106)
    tomfill(kit, d0 + 7, beats=0.75, v0=70, v1=108); tomfill(kit, d0 + 15, beats=1.0, v0=84, v1=118)
    tim.add(T(d0), 2, 38, 110)
    grid(vpc, d0, d0 + 16, 'xxxxxxxx', lambda c, i, b: tone(c, 62, 84, i + b), vel=54); grid(cpc, d0, d0 + 16, 'X...X...', lambda c, i, b: c.root_in(36, 55)[0], vel=66)
    dr(tkc, d0, d0 + 16, {41: 'X..x..x.'}, vel=60); dr(tgc, d0, d0 + 16, {60: 'xoxxoxxo'}, vel=46)
    arps(hpc, d0, d0 + 16, 50, 90, [0, 1, 2, 3, 2, 1, 2, 3], vel=54, dur=1.0); arps(gzc, d0, d0 + 16, 43, 83, [0, 2, 1, 3, 2, 1, 3, 2], vel=52, dur=1.0)
    for b_ in (d0, d0 + 4, d0 + 8, d0 + 12):
        gliss(gzc, T(b_) - 1, 50, 94, 46, 104, pcs=(9, 11, 1, 4, 6)); gliss(guz, T(b_) - 1, 50, 94, 52, 108, pcs=(9, 11, 1, 4, 6)); gliss(pip, T(b_) - 1.5, 52, 90, 50, 100, pcs=(9, 11, 1, 4, 6))
    for b in range(d0, d0 + 16):
        bpc.add(T(b), 0.5, h.at(T(b) + 0.01).root_in(33, 50)[0], 64); bpc.add(T(b, 2), 0.5, h.at(T(b, 2) + 0.01).root_in(33, 50)[0] + 7, 58)
    hit.add(T(d0 + 15, 3.5), 2.5, 57, 100)

    # ============================================================ 9. ASHES (6/8, bars 102-109): embers; the river returns
    a0 = AS
    inner(xia, a0 + 1, a0 + 8, 69, 84, 58); inner(xic, a0 + 1, a0 + 8, 69, 84, 54)
    inner(erc, a0, a0 + 7, 62, 76, 58)
    horn.line(T(a0 + 3), scD.mn("5,/1.5 1/1 3/.5 1/3", 0), vel=60); hnc.line(T(a0 + 3), scD.mn("5,/1.5 1/1 3/.5 1/3", 0), vel=48)
    pads(padS, a0, a0 + 8, 45, 71, 3, vel=52); padS.dyn([(T(a0), 100), (T(a0 + 8), 55)]); pads(psc, a0, a0 + 8, 45, 71, 3, vel=48); psc.dyn([(T(a0), 90), (T(a0 + 8), 55)])
    pads(choir, a0, a0 + 5, 57, 76, 3, vel=58); choir.dyn([(T(a0), 90), (T(a0 + 5), 40)]); pads(chc, a0, a0 + 8, 57, 76, 3, vel=46); chc.dyn([(T(a0), 90), (T(a0 + 8), 60)])
    pads(vtr, a0 + 5, a0 + 8, 55, 76, 3, vel=40); vtr.dyn([(T(a0 + 5), 30), (T(a0 + 8), 90)])
    arps(guz, a0, a0 + 8, 45, 86, [0, 1, 2, 3, 2, 1], vel=50, dur=1.2); arps(gzc, a0, a0 + 8, 45, 86, [0, 1, 2, 3, 2, 1], vel=48, dur=1.2)
    arps(harp, a0, a0 + 8, 45, 90, [1, 3, 2, 0, 2, 3], vel=44, dur=1.2); arps(hpc, a0, a0 + 8, 45, 90, [1, 3, 2, 0, 2, 3], vel=46, dur=1.2)
    for b in range(a0, a0 + 8):
        c_ = h.at(T(b) + 0.01)
        cbb.add(T(b), 2.85, c_.root_in(28, 50)[0], 62); vcc.add(T(b), 2.85, c_.root_in(36, 55)[0], 52); bpc.add(T(b), 0.5, c_.root_in(33, 50)[0], 56)
        tkc.add(T(b), 1.0, 41, 44); tim.add(T(b), 1.0, 38, 54 + 2 * (b - a0))
    grid(ovc, a0, a0 + 4, 'X..X..', lambda c, i, b: c.root_in(36, 55)[0], vel=60)
    dr(tk, a0, a0 + 4, {38: 'X..x..'}, vel=70)
    bells.add(T(a0 + 4), 2.8, 69, 50); blc.add(T(a0 + 4), 2.8, 69, 44)
    tim.roll(T(a0 + 7, 1.5), T(a0 + 8), 38, 50, 100, 0.125)
    gliss(gzc, T(a0 + 7, 1.5), 50, 90, 40, 84); gliss(guz, T(a0 + 7, 1.5), 50, 90, 44, 88)

    # sub layer: chord roots an octave below the bass in the loud stages and as a drone elsewhere
    for b in range(0, s.total_bars):
        c_ = h.at(T(b) + 0.01)
        r_ = [q for q in range(28, 46) if q % 12 == c_.root][0]
        loud = b >= IG and b < AS
        bsub.add(T(b), min(chord_end(T(b)) - T(b), s.bar_len(b)) - 0.1, r_, 78 if loud else 58)
        if loud and s.bar_len(b) == 4.0:
            bsub.add(T(b, 2), 1.9, r_, 70)

    # ============================================================ dynamics
    arc_i = [(0, 0.60), (8, 0.66), (14, 0.72), (22, 0.80), (30, 0.86), (37.9, 0.90), (38, 0.66), (46, 0.68), (49.9, 0.90), (50, 0.88), (62, 0.88), (62.1, 0.90), (74, 0.92), (84.9, 1.0), (85, 0.8),
             (86, 1.0), (102, 1.0), (102.1, 0.70), (110, 0.58)]
    # calm layer breathes: a very quiet river, a swell through the plan and the fire stages, a near-silent lull before the east wind (bars 83.5-86), then the full finale
    arc_c = [(0, 0.44), (8, 0.50), (14, 0.56), (22, 0.62), (30, 0.72), (37.9, 0.80), (38, 0.50), (46, 0.52), (49.9, 0.90), (50, 0.86), (62, 0.90), (74, 0.94), (82, 1.0),
             (83.5, 0.80), (84.6, 0.16), (85.9, 0.16), (86, 1.0), (102, 1.0), (102.1, 0.60), (110, 0.42)]
    # quiet stages get a velocity lift (louder, rounder playing) so that the low macro does not make them inaudible
    for a_, b_, k_ in ((T(RV), T(CO), 1.25), (T(PL), T(PL + 8), 1.2), (T(AS), s.total_beats(), 1.25)):
        for p_ in s.parts.values():
            if p_.layer == 'calm':
                continue
            for x_ in p_.notes:
                if a_ <= x_[0] < b_:
                    x_[3] = min(127, int(x_[3] * k_))
    s.set_macro('int', arc_i)
    s.set_macro('calm', arc_c)
    GAINS = {'ost_vn': -4, 'ost_va': -1, 'pipa_ost': -5, 'guzheng': -2, 'lead_vn1': -1, 'lead_suona': -2, 'lead_dizi': -3, 'lead_erhu': -2, 'counter_erhu': -2,
             'lead_trumpet': -1.5, 'gtr_dist': 0, 'gtr_dist2': 0, 'gtr_mute': 1, 'vn_trem': -1, 'lead_pipa': -2,
             'bass_sub': 7, 'bass_pick': 9, 'tuba': 9, 'cb_fast': 7, 'taiko_low': 4, 'ost_vc': 7, 'lead_horns': 2, 'pad_strings': 3, 'choir': 1, 'choir_low': 5, 'timp': 2,
             'lead_dizi_c': -2, 'lead_erhu_c': -1.5, 'counter_erhu_c': -2, 'guzheng_c': -1.5, 'vc_c': 5, 'cb_pizz_c': 5, 'vc_pizz_c': 3, 'lead_pipa_c': -2,
             'pad_strings_c': 3, 'taiko_c': 3, 'kit_orch': 8, 'kit_power': 6, 'riser': 5, 'bells': 5, 'harp': 4, 'woodblock': 2, 'bells_c': 3, 'harp_c': 2}
    for nm_, g_ in GAINS.items():
        s.parts[nm_].gain += g_
    clamp_oct(hrns)
    for p in (erh, erc, cer, cec):
        p.auto_vib(1.0, 70)
    s.notes['form'] = ("river 1-14 (6/8) water arps, xiao, river song R | fleets 15-22 Wu ripple on dizi, drums wake | council 23-38 fire theme F on pipa then suona+horns | "
                       "plan 39-50 (6/8) pipa solo, R in the dark, accelerating build | ignite 51-62 F in brass, choir, guitars | swirl 63-74 (6/8) R turned to fire | "
                       "inferno 75-86 F ff, accelerating tempo, GP on bar 86 | wind 87-102 A mixolydian, east wind E + full Wu motif | ashes 103-110 (6/8) embers, back to the river")
    s.notes['development'] = ("R: river (xiao) -> plan (erhu, dark) -> swirl (brass, fire): changes of instrument and character; F: pipa -> suona+horns -> brass+violins -> inferno ff; "
                              "E: new rising line over mixolydian, 2nd statement an octave up with trills; Wu motif cell in dorian (fleets), brass (ignite, inferno), exact in mixolydian as low-brass counterpoint (wind); "
                              "mode change aeolian -> mixolydian (C->C#, F->F#) at the wind; meter changes 6/8 <-> 4/4; accelerando; countermelody flow lines; moving bass with approach notes; GP before the finale")
    return s

"""battle_06 - Tong Gate (211), v2. Snow on the south bank of the Wei, overcast noon, first frost, grey. Xu Chu builds and holds a frozen sand fort,
fights Ma Chao bare-handed in the ring, and covers Cao Cao's escape by boat while the western cavalry charges.
G phrygian dominant / G aeolian; 4/4 (triplet gallop in the charges, 3+3+2 in the duel). Cold stillness against sudden hot eruptions.
Themes (original): W = the Wei motif of motifs.py (the fort: low brass, strings, bass, in canon, inversion, augmentation, cell fragments),
M = the Ma Chao theme (wild, west-Liang colour, augmented second Ab-B, triplet gallop), R = the rowing line (rising, boat escape), F = the frost call (xiao).
Form: frost - fort - charge - fort - charge - duel - lull - boat (rowing pulse, two cavalry eruptions, rising line) - rout (falls back to the cold opening)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs  # noqa: F401


def T3(text):
    """triplet durations: L = 2/3 beat, S = 1/3 beat"""
    return text.replace('/L', '/.666667').replace('/S', '/.333333')


M1 = T3("1'/L 1'/S 2'/L 3'/S 2'/L 1'/S 7/L 6/S")
M2 = T3("5/L 6/S 7/L 1'/S 3'/1.5 2'/.5")
M3 = T3("2'/L 2'/S 3'/L 4'/S 3'/L 2'/S 1'/L 7/S")
M4 = T3("6/1 4/1 7/L 6/S 4/1")
M5 = T3("3'/L 3'/S 4'/L 5'/S 4'/L 3'/S 2'/L 1'/S")
M6 = T3("4'/1.5 3'/.5 2'/L 1'/S 7/1")
M7 = "5/1 7/1 1'/1 5/1"
M8 = "1'/2.5 r/1.5"
MT = ' '.join([M1, M2, M3, M4, M5, M6, M7, M8])
WA1 = "1/1.5 1/.5 4/1 4/.5 5/.5 6/1.5 5/.5 4/1 3/1"          # Wei motif A1 (motifs.WEI), 2 bars of 4/4
WA2 = "1/1.5 1/.5 4/1 4/.5 5/.5 7/1.5 6/.5 5/2"              # Wei motif A2
WCELL = "1/1.5 1/.5 4/1"                                     # the dotted fanfare cell
WCELLS = "1/1.5 1/.5 4/.75 r/1.25"                           # short form (4 beats)
WCAD = "1/1.5 1/.5 4/1 5/1 1/3 r/1"                          # cadence built on the cell
INV1 = "G4/1.5 G4/.5 D4/1 D4/.5 C4/.5 B3/1.5 C4/.5 D4/1 F4/1"      # A1 inverted (every interval mirrored; B natural = the Ma Chao colour)
INV2 = "G4/1.5 G4/.5 D4/1 D4/.5 C4/.5 A3/1.5 B3/.5 C4/2"            # A2 inverted
FRX = "5/3 3/1 1/2 3/2 5/4 3/2 1/2 4/3 3/1 5/2 3/2 2/4 5/4"       # frost call on the xiao (8 bars, over bare fifths)
BOAT_A = "1/1 3/1 5/2 3/1 6/1 1'/2 4/1 6/1 1'/2 5/1 7/1 2'/2"       # rowing line, rising (G aeolian: Gm Eb Cm Dm)
BOAT_B = "3/1 5/1 7/2 5/1 7/1 2'/2 6/1 1'/1 3'/2 7/1 2'/1 4'/2"     # continues up (Bb Dm Eb F)
BOAT_C = "1/1 3/1 5/2 3/1 6/1 1'/2 4/1 6/1 1'/2 5/1 7/1 5'/2"       # same degrees in phrygian dominant (B natural): G Ebaug Cm Dm
BOAT_D = "3/1 5/1 7/2 5/1 7/1 5'/2 6/1 1'/1 3'/2 7/1 2'/1 4'/2"     # final climb in phrygian dominant: G7 Dm Ebaug F

SECS = [('frost', 8), ('fort1', 10), ('charge1', 6), ('fort2', 10), ('charge2', 8), ('duel', 14), ('lull', 4), ('boat', 20), ('rout', 10)]


def aug(text, k=2.0):
    out = []
    for tok in text.split():
        head, d = tok.split('/')
        out.append(f"{head}/{float(d) * k:g}")
    return ' '.join(out)


def slur(text, min_dur=1.0):
    out = []
    for i, tok in enumerate(text.split()):
        d = float(tok.split('/')[1].split('@')[0]) if '/' in tok else 1.0
        out.append(('~' + tok) if (i > 0 and d >= min_dur and tok[0] not in 'r-~^') else tok)
    return ' '.join(out)


def trill(text, min_dur=1.0, every=1):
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
    out = []
    for tok in text.split():
        if '/' in tok and tok[0] not in 'r-~^[' and float(tok.split('/')[1].split('@')[0]) >= min_dur:
            head, tl = tok.split('/', 1)
            tok = head + '%/' + tl
        out.append(tok)
    return ' '.join(out)


def build():
    s = Score('battle_06', 'G phrygian_dom', 84, bar_beats=4.0, title='Tong Gate: frost, fort and ferry', mode='phrygian_dom')
    s.kingdom, s.layers_n, s.loop, s.room, s.wet_db = 'wei', 2, True, 'hall', -9.0
    S = {nm: s.section(nm, nb) for nm, nb in SECS}
    T, h = s.at, s.harmony
    sc, scG, scW = Scale('G', 'phrygian_dom', 4), Scale('G', 'aeolian', 4), Scale('G', 'aeolian', 3)
    s.allowed_pcs = sc.pcs() | scG.pcs()
    TP = 1.0 / 3.0

    # ============================================================ harmony
    MH = ['G', 'G', 'Ab', 'Cm', 'G', [(0, 'Cm'), (3, 'Dm')], 'Dm', 'G']
    h.add(S['frost'], ['G5', 'G5', 'D5', 'G5', 'C5', 'G5', 'D5', 'Dsus4'])
    h.add(S['fort1'], ['G5', 'C5', 'G5', 'Bb5', 'Eb5', 'Eb5', 'D5', 'G5', 'C5', 'D5'])
    h.add(S['charge1'], ['G', 'G', 'Ab', 'Cm', 'G', 'G5'])
    h.add(S['fort2'], ['Gm', 'Cm', 'Gm', 'Bb', 'Eb5', 'Eb5', 'Dm', 'Gm', 'C5', 'D5'])
    h.add(S['charge2'], MH)
    h.add(S['duel'], ['G5', 'G5', 'Ab', 'G5', 'G5', 'G5', 'Cm', 'D5', 'G5', 'G5', 'Ab', 'Cm', 'Dm', 'D5'])
    h.add(S['lull'], ['G5', 'G5', 'G5', 'D5'])
    h.add(S['boat'], ['Gm', 'Eb', 'Cm', 'Dm', 'Bb', 'Dm', 'Eb', 'F', 'G', 'G', 'G', 'Ebaug', 'Cm', 'Dm', 'Ab', 'Cm', 'G7', 'Dm', 'Ebaug', 'Fm'])
    h.add(S['rout'], ['Ab', 'G', 'Gb', 'F', 'Eb5', 'D', 'G5', 'G5', 'D5', 'D5'])

    # ============================================================ tempo: cold and slow, hot and fast; the changes at the charges are abrupt
    tp = s.tempo
    tp.set(T(S['frost']), 84)
    tp.ramp(T(S['frost'] + 6), T(S['fort1']), 84, 92)
    tp.set(T(S['fort1']), 92)
    tp.set(T(S['charge1']), 138)
    tp.set(T(S['fort2']), 92)
    tp.set(T(S['charge2']), 142)
    tp.set(T(S['duel']), 108)
    tp.ramp(T(S['duel'] + 12), T(S['lull']), 108, 76)
    tp.set(T(S['lull']), 76)
    tp.ramp(T(S['lull'] + 3), T(S['boat']), 76, 112)
    tp.ramp(T(S['boat']), T(S['boat'] + 20), 112, 126)
    tp.ramp(T(S['rout']), T(S['rout'] + 5), 126, 104)
    tp.ramp(T(S['rout'] + 5), T(S['rout'] + 10), 104, 84)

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

    def bassline(p, b0, b1, pat, lo, hi, vel=90, step=0.5):
        for b in range(b0, b1):
            for i, ch in enumerate(pat):
                if ch in '. ':
                    continue
                t = T(b) + i * step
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
                else:
                    nc = h.at(T(b + 1) + 0.01) or h.at(0.01)
                    nr = min(nc.root_in(lo, hi), key=lambda q: abs(q - root))
                    pit = nr - 1 if b % 2 == 0 else nr + 2
                p.add(t, step * 0.9, pit, vel + (12 if ch == 'R' else (-10 if ch == 'r' else 0)))

    def dr(p, b0, b1, pats, vel=90, step=0.5):
        for b in range(b0, b1):
            for note, pat in pats.items():
                p.hits(T(b), pat, note, step=step, vel=vel)

    def tomfill(p, bar_end, beats=1.5, notes=(50, 48, 47, 45, 43, 41), v0=64, v1=112, step=0.25):
        k = int(beats / step)
        for i in range(k):
            p.add(T(bar_end) - beats + i * step, step * 1.1, notes[min(len(notes) - 1, i * len(notes) // k)], v0 + (v1 - v0) * i / max(1, k - 1))

    def gliss(p, t, lo, hi, v0=48, v1=92, up=True, step=0.125, pcs=(7, 8, 11, 0, 2)):
        ps = [q for q in range(lo, hi + 1) if q % 12 in pcs]
        p.run(t, ps if up else ps[::-1], step=step, v0=v0, v1=v1, dur=0.8)

    def L(p, bar, deg, scale=None, vel=90, octv=0, beat=0.0, **kw):
        return p.line(T(bar, beat), (scale or sc).mn(deg, octv), vel=vel, **kw)

    def inner(p, b0, b1, lo, hi, vel=64, dur=3.8):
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
            wig = [0, 1, 0, -1, 0, 1, 0, -1, 0, 1][:n_] + [0] * 8
            for k in range(n_):
                idx = max(0, min(len(nl) - 1, i0 + round((i1 - i0) * k / n_) + (wig[k] if abs(i1 - i0) <= 1 and k % 2 else 0)))
                p.add(t0 + k * 0.5, 0.45, nl[idx], vel + (8 if k == 0 else (-6 if k % 3 else 0)))
                cur = nl[idx]

    def clamp_oct(p):
        for x in p.notes:
            while x[2] > p.inst['hi']:
                x[2] -= 12

    def shout(b, beat, vel=112):
        c_ = h.at(T(b, beat) + 0.01)
        chs.add(T(b, beat), 0.3, rt(c_, 43, 55), vel); chs.add(T(b, beat), 0.3, rt(c_, 43, 55) + 7, vel - 6)

    # ============================================================ parts
    def mk(name, inst, layer, **kw):
        return s.part(name, inst, layer, **kw)

    def marcato(p, n0):
        """detached articulation for the iron march: notes written since n0 never sound longer than 0.85 beat (and the checker sees no long non-chord holds)"""
        for x in p.notes[n0:]:
            x[1] = min(x[1], 0.85)

    def wei(p, bar, kind, vel=96, octv=0, steps=0):
        n0 = len(p.notes)
        p.line(T(bar), scW.mn({'A1': WA1, 'A2': WA2, 'CAD': WCAD, 'CELL': WCELLS}[kind], octv, steps), vel=vel)
        marcato(p, n0)

    def weinv(p, bar, kind, vel=96, octv=0):
        n0 = len(p.notes)
        p.line(T(bar), {'A1': INV1, 'A2': INV2}[kind], vel=vel, shift=12 * octv)
        marcato(p, n0)

    def weiaug(p, bar, kind, vel=80, octv=0):
        n0 = len(p.notes)
        p.line(T(bar), scW.mn(aug(WA1 if kind == 'A1' else WA2), octv), vel=vel)
        marcato(p, n0)

    def snow(p, b0, b1, vel=40, pcs=(7, 10, 0, 2, 5)):
        ps = [q for q in range(84, 104) if q % 12 in pcs]
        k = 0
        for b in range(b0, b1):
            for off in (0.5 + (b * 5) % 3, 2.25 + (b * 3) % 2):
                if off < s.bar_len(b) - 0.3:
                    p.add(T(b) + off, 0.3, ps[(b * 3 + k) % len(ps)], vel + (k % 3) * 4)
                    k += 1

    xia, diz, suo, pip, erh, vn1 = (mk('lead_xiao', 'xiao', 'int'), mk('lead_dizi', 'dizi', 'int'), mk('lead_suona', 'suona', 'int'), mk('lead_pipa', 'pipa', 'int'),
                                    mk('lead_erhu', 'erhu', 'int'), mk('lead_vn1', 'vn1', 'int'))
    trp, horn, hrns = mk('lead_trumpet', 'trumpet', 'int'), mk('lead_horn', 'horn_solo', 'int'), mk('lead_horns', 'horn', 'int')
    ctb, ccl, cer = mk('counter_trombone', 'trombone', 'int'), mk('counter_cello', 'vc_pizz', 'int'), mk('counter_erhu', 'erhu', 'int')
    padS, choir, chl, brass, chs = mk('pad_strings', 'str_ens', 'int'), mk('choir', 'choir', 'int'), mk('choir_low', 'choir_low', 'int'), mk('brass_hits', 'brass', 'int'), mk('choir_shout', 'choir_low', 'int')
    ov, ova, ovc, vtr = mk('ost_vn', 'vn1_fast', 'int'), mk('ost_va', 'va_fast', 'int'), mk('ost_vc', 'vc_fast', 'int'), mk('vn_trem', 'vn_trem', 'int')
    pipo, guz = mk('pipa_ost', 'pipa', 'int'), mk('guzheng', 'guzheng', 'int')
    gm, gd1, gd2 = mk('gtr_mute', 'gtr_mute', 'int'), mk('gtr_dist', 'gtr_dist', 'int'), mk('gtr_dist2', 'gtr_dist2', 'int')
    bp, tuba, cbb, bsub = mk('bass_pick', 'bass_pick', 'int'), mk('tuba', 'tuba', 'int'), mk('cb_fast', 'cb_fast', 'int'), mk('bass_sub', 'bass_syn', 'int')
    tk, tg, kit, tim = mk('taiko_low', 'taiko', 'int', gain=1.5), mk('tanggu', 'tanggu', 'int'), mk('kit_power', 'kit_power', 'int'), mk('timp', 'timp', 'int')
    cym, wb, riser, hit, bells = mk('kit_orch', 'kit_orch', 'int'), mk('woodblock', 'woodblock', 'int'), mk('riser', 'revcym', 'int'), mk('orch_hit', 'orch_hit', 'int'), mk('bells', 'bells', 'int')
    wind, snw = mk('wind', 'fx_breath', 'int'), mk('snow', 'celesta', 'int')
    dzc, erc, pic, hnc = mk('lead_dizi_c', 'dizi', 'calm'), mk('lead_erhu_c', 'erhu', 'calm'), mk('lead_pipa_c', 'pipa', 'calm'), mk('lead_horn_c', 'horn_solo', 'calm', gain=-2)
    xic, cec, cvc = mk('lead_xiao_c', 'xiao', 'calm'), mk('counter_erhu_c', 'erhu_v', 'calm', gain=-2), mk('counter_cello_c', 'vc_pizz', 'calm')
    hpc, gzc, psc, chc = mk('harp_c', 'harp', 'calm'), mk('guzheng_c', 'guzheng', 'calm'), mk('pad_strings_c', 'str_ens', 'calm'), mk('choir_c', 'choir_ooh', 'calm')
    vpc, cpc, bpc, vcc = mk('vn_pizz_c', 'vn_pizz', 'calm'), mk('vc_pizz_c', 'vc_pizz', 'calm'), mk('cb_pizz_c', 'cb_pizz', 'calm'), mk('vc_c', 'vc', 'calm')
    tkc, wbc, blc, tgc = mk('taiko_c', 'taiko', 'calm', gain=1.0), mk('woodblock_c', 'woodblock', 'calm'), mk('bells_c', 'bells', 'calm'), mk('tanggu_c', 'tanggu', 'calm')
    windc, snc = mk('wind_c', 'fx_breath', 'calm'), mk('snow_c', 'celesta', 'calm')

    FR, F1, C1, F2, C2, DU, LU, BO, RO = (S[k] for k in ('frost', 'fort1', 'charge1', 'fort2', 'charge2', 'duel', 'lull', 'boat', 'rout'))

    def gallop(b0, b1, kit_on=True, gtr=True, calm=True):
        """the triplet cavalry bed: spiccato triplets, taiko gallop, tanggu, bass, guitar chug, kit; calm gets pizzicato and soft drums"""
        gtp = 'x.xx.xx.xx.x'
        grid(ov, b0, b1, gtp, lambda c, i, b: tone(c, 62, 84, i // 3 + b), vel=70, step=TP); grid(ova, b0, b1, gtp, lambda c, i, b: tone(c, 50, 69, i // 3 + 2 * b), vel=66, step=TP)
        grid(ovc, b0, b1, 'X.xX.xX.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=78, step=TP)
        grid(pipo, b0, b1, 'xxxxxxxxxxxx', lambda c, i, b: tone(c, 57, 84, i + b), vel=58, step=TP, dur=0.8)
        bassline(bp, b0, b1, 'R.rR.rR.rR.r', 34, 60, vel=90, step=TP); bassline(tuba, b0, b1, 'R.....R.....', 28, 54, vel=88, step=TP)
        dr(tk, b0, b1, {38: 'X.xX.xX.xX.x'}, vel=104, step=TP); dr(tg, b0, b1, {60: 'xxoxxoxxoxxo'}, vel=68, step=TP)
        if gtr:
            grid(gm, b0, b1, 'X.xX.xX.xX.x', lambda c, i, b: rt(c, 38, 55), vel=84, step=TP)
        if kit_on:
            dr(kit, b0, b1, {36: 'X.xX.xX.xX.x', 38: '...X.....X..', 42: 'xxxxxxxxxxxx'}, vel=96, step=TP)
        if calm:
            grid(vpc, b0, b1, gtp, lambda c, i, b: tone(c, 62, 84, i // 3 + b), vel=56, step=TP); grid(cpc, b0, b1, 'X.xX.xX.xX.x', lambda c, i, b: c.root_in(36, 55)[0], vel=62, step=TP)
            dr(tkc, b0, b1, {41: 'X.xX.xX.xX.x'}, vel=62, step=TP); dr(tgc, b0, b1, {60: 'xxoxxoxxoxxo'}, vel=46, step=TP)
            arps(hpc, b0, b1, 50, 90, [0, 1, 2, 3, 2, 1], vel=50, step=TP * 2, dur=0.9)
        for b in range(b0, b1):
            c_ = h.at(T(b) + 0.01)
            bpc.add(T(b), 0.5, c_.root_in(33, 50)[0], 64); bpc.add(T(b, 2), 0.5, c_.root_in(33, 50)[0] + 7, 58)

    # ============================================================ 1. FROST (bars 0-7): wind, bare fifths, low xiao, a few taiko, the Wei cell far away
    f = FR
    L(xia, f, FRX, scW, vel=62); L(xic, f, FRX, scW, vel=56)
    L(diz, f + 4, trill("5/4 3/2 1/2 2/4 5/4", 1.5), scG, vel=60); L(dzc, f + 4, trill("5/4 3/2 1/2 2/4 5/4", 1.5), scG, vel=54)
    for b_ in (f + 2, f + 6):
        horn.line(T(b_), scW.mn(WCELL + " r/1", -1), vel=58); hnc.line(T(b_), scW.mn(WCELL + " r/1", -1), vel=48)
    pads(padS, f, f + 8, 43, 67, 2, vel=46); pads(psc, f, f + 8, 43, 67, 2, vel=44); pads(chl, f + 2, f + 8, 43, 62, 2, vel=40); pads(chc, f + 2, f + 8, 55, 74, 2, vel=36)
    wind.add(T(f), 15.5, 55, 80); wind.add(T(f + 4), 15.5, 62, 80); windc.add(T(f), 15.5, 55, 80); windc.add(T(f + 4), 15.5, 62, 80)
    for b in range(f, f + 8):
        c_ = h.at(T(b) + 0.01)
        cbb.add(T(b), 3.8, c_.root_in(28, 50)[0], 60); vcc.add(T(b), 3.8, c_.root_in(36, 55)[0], 50)
    for b_ in (f + 2, f + 4, f + 6):
        tk.add(T(b_), 1.0, 38, 62); tkc.add(T(b_), 1.0, 41, 46); tim.add(T(b_, 2), 1.0, 38, 52)
    tim.roll(T(f + 7, 2), T(f + 8), 38, 40, 90, 0.125)
    bells.add(T(f), 3.8, 67, 52); blc.add(T(f), 3.8, 67, 46); bells.add(T(f + 4), 3.8, 74, 46); blc.add(T(f + 4), 3.8, 74, 42)
    snow(snw, f, f + 8, 40); snow(snc, f, f + 8, 38)
    tomfill(kit, F1, beats=0.75, v0=40, v1=70)

    # ============================================================ 2. FORT 1 (bars 8-17): the Wei motif holds the frozen fort (canon, augmentation, bass, inversion, cell fragments)
    a = F1
    wei(ctb, a, 'A1', 98); wei(ctb, a + 2, 'A2', 98); wei(ctb, a + 4, 'A1', 100, steps=2); wei(ctb, a + 6, 'CAD', 98); weinv(ctb, a + 8, 'A1', 98)
    wei(horn, a + 1, 'A1', 90); wei(horn, a + 3, 'A2', 90); wei(horn, a + 5, 'A1', 92, steps=2)
    for k_ in (7, 8, 9):
        wei(horn, a + k_, 'CELL', 84)
    weiaug(ccl, a, 'A1', 80); weiaug(ccl, a + 4, 'A2', 82)
    wei(bp, a + 2, 'A1', 86, octv=-1); wei(tuba, a + 6, 'A1', 88, octv=-1)
    wei(erc, a, 'A1', 72, octv=1); wei(erc, a + 2, 'A2', 72, octv=1); wei(erc, a + 4, 'A1', 74, octv=1, steps=2); weinv(erc, a + 8, 'A1', 72, 1)
    wei(hnc, a + 1, 'A1', 62); wei(hnc, a + 3, 'A2', 62); wei(hnc, a + 5, 'A1', 64, steps=2)
    weiaug(cvc, a, 'A1', 70); weiaug(cvc, a + 4, 'A2', 72)
    pads(padS, a, a + 10, 43, 67, 2, vel=52); pads(psc, a, a + 10, 43, 67, 2, vel=48); pads(brass, a + 4, a + 10, 46, 70, 2, vel=68); pads(chl, a, a + 10, 43, 62, 2, vel=54)
    grid(ova, a + 4, a + 10, 'x.x.x.x.', lambda c, i, b: tone(c, 50, 69, i // 2 + b), vel=56); grid(ovc, a, a + 10, 'X...X...', lambda c, i, b: c.root_in(36, 55)[0], vel=70, dur=3.5)
    dr(tk, a, a + 10, {38: 'X...X...'}, vel=82); dr(tim, a, a + 10, {38: 'X.......'}, vel=56); dr(tkc, a, a + 10, {41: 'X...X...'}, vel=54)
    bassline(cbb, a, a + 10, 'R...R...', 28, 50, vel=70); bassline(bp, a + 4, a + 10, 'R.......', 34, 60, vel=76)
    wind.add(T(a), 39.5, 55, 76); windc.add(T(a), 39.5, 55, 76)
    for b in range(a, a + 10):
        c_ = h.at(T(b) + 0.01)
        bpc.add(T(b), 0.6, c_.root_in(33, 50)[0], 62); bpc.add(T(b, 2), 0.6, c_.root_in(33, 50)[0] + 7, 56)
    grid(vpc, a + 4, a + 10, 'x.x.x.x.', lambda c, i, b: tone(c, 62, 84, i + b), vel=46)
    bells.add(T(a), 3.8, 67, 50); bells.add(T(a + 5), 3.8, tone(h.at(T(a + 5) + 0.01), 64, 80, 1), 48); blc.add(T(a), 3.8, 67, 44); blc.add(T(a + 5), 3.8, tone(h.at(T(a + 5) + 0.01), 64, 80, 1), 42)
    snow(snw, a, a + 10, 38); snow(snc, a, a + 10, 36)
    tomfill(kit, C1, beats=1.0, v0=40, v1=96); riser.add(T(a + 8), 4 * 2, 60, 80)

    # ============================================================ 3. CHARGE 1 (bars 18-23): a sudden eruption, the Ma Chao theme on the triplet gallop, then a cut
    c = C1
    M15 = ' '.join([M1, M2, M3, M4, M5])
    L(diz, c, trill(M15, 1.4), vel=90); L(dzc, c, trill(M15, 1.4), vel=76); L(suo, c, slur(M15, 1.4), vel=98); L(erc, c, slur(M15, 1.4), vel=74); L(horn, c, M15, vel=88, octv=-1)
    L(pip, c, trem(M15, 1.4), vel=68, octv=-1); L(pic, c, trem(M15, 1.4), vel=58, octv=-1)
    trp.line(T(c + 3), sc.mn(' '.join([M4, M5]), 0), vel=100)
    pads(padS, c, c + 6, 43, 69, 3, vel=58); pads(brass, c, c + 5, 48, 72, 4, vel=74); pads(chl, c, c + 5, 43, 62, 3, vel=60); pads(psc, c, c + 6, 43, 69, 3, vel=52)
    gallop(c, c + 5)
    shout(c, 0, 118); shout(c + 2, 0); shout(c + 4, 0, 120); cym.add(T(c), 4, 49, 106)
    hit.add(T(c + 5), 1.0, 43, 120); hit.add(T(c + 5), 1.0, 50, 120); tk.add(T(c + 5), 1.5, 38, 127); cym.add(T(c + 5), 4, 49, 118); tkc.add(T(c + 5), 1.5, 41, 96)
    hrns.add(T(c + 5), 1.2, 55, 112); hrns.add(T(c + 5), 1.2, 62, 108)

    # ============================================================ 4. FORT 2 (bars 24-33): the fort holds; the motif upside down, in canon, a third higher and lower
    d = F2
    wei(horn, d, 'A1', 94); wei(horn, d + 2, 'A2', 94); wei(horn, d + 4, 'A1', 96, steps=2); wei(horn, d + 6, 'CAD', 94)
    weinv(ctb, d + 1, 'A1', 98); weinv(ctb, d + 3, 'A2', 98); wei(ctb, d + 5, 'A1', 100, steps=-2)
    for k_ in (7, 8, 9):
        wei(ctb, d + k_, 'CELL', 98)
    wei(vn1, d + 2, 'A1', 84, octv=1); wei(vn1, d + 4, 'A2', 86, octv=1); weinv(vn1, d + 6, 'A1', 84, 1)
    wei(trp, d + 5, 'A2', 96, octv=1); weinv(trp, d + 8, 'A2', 96, 1)
    weiaug(ccl, d, 'A1', 84); weiaug(ccl, d + 4, 'A2', 84)
    wei(tuba, d + 3, 'A1', 90, octv=-1); wei(bp, d + 7, 'A1', 88, octv=-1)
    wei(erc, d, 'A1', 74, octv=1); weinv(erc, d + 3, 'A1', 74, 1); wei(erc, d + 6, 'A2', 74, octv=1)
    wei(hnc, d + 1, 'A1', 64); wei(hnc, d + 4, 'A2', 64); weiaug(cvc, d, 'A1', 72); weiaug(cvc, d + 4, 'A2', 74)
    pads(padS, d, d + 10, 43, 67, 3, vel=56); pads(psc, d, d + 10, 43, 67, 3, vel=50); pads(brass, d, d + 10, 46, 70, 3, vel=76); pads(chl, d, d + 10, 43, 62, 3, vel=60); pads(chc, d + 4, d + 10, 55, 74, 3, vel=42)
    pads(choir, d + 4, d + 10, 55, 74, 3, vel=58)
    grid(ova, d, d + 10, 'x.x.x.x.', lambda c_, i, b: tone(c_, 50, 69, i // 2 + b), vel=60); grid(ov, d + 4, d + 10, 'xxxxxxxx', lambda c_, i, b: tone(c_, 62, 84, i + b), vel=58)
    grid(ovc, d, d + 10, 'X...X.x.', lambda c_, i, b: c_.root_in(36, 55)[0], vel=76)
    dr(tk, d, d + 10, {38: 'X...X.x.'}, vel=92); dr(tg, d + 4, d + 10, {60: '.x.x.x.x'}, vel=52); dr(tkc, d, d + 10, {41: 'X...X.x.'}, vel=58)
    dr(kit, d + 4, d + 10, {36: 'X...X.x.', 38: '....X...', 42: 'x.x.x.x.'}, vel=86)
    bassline(bp, d, d + 6, 'R.rR.rAr', 34, 60, vel=84); bassline(tuba, d + 4, d + 10, 'R...R...', 28, 54, vel=86); bassline(cbb, d, d + 10, 'RrRRrRRr', 28, 52, vel=72)
    grid(gm, d + 6, d + 10, 'XxxxXxxx', lambda c_, i, b: rt(c_, 38, 55), vel=78)
    wind.add(T(d), 39.5, 62, 70); windc.add(T(d), 39.5, 62, 70)
    for b in range(d, d + 10):
        c_ = h.at(T(b) + 0.01)
        bpc.add(T(b), 0.5, c_.root_in(33, 50)[0], 62); bpc.add(T(b, 2), 0.5, c_.root_in(33, 50)[0] + 7, 58)
    grid(vpc, d + 4, d + 10, 'x.x.x.x.', lambda c_, i, b: tone(c_, 62, 84, i + b), vel=48); grid(cpc, d, d + 10, 'X...X.x.', lambda c_, i, b: c_.root_in(36, 55)[0], vel=60)
    arps(hpc, d, d + 10, 50, 88, [0, 1, 2, 3, 2, 1, 2, 3], vel=42, dur=0.9)
    bells.add(T(d), 3.8, 74, 52); bells.add(T(d + 4), 3.8, 67, 50); blc.add(T(d), 3.8, 74, 46); blc.add(T(d + 4), 3.8, 67, 44)
    snow(snw, d, d + 10, 36); snow(snc, d, d + 10, 34)
    cym.add(T(d + 4), 4, 49, 90); tomfill(kit, C2, beats=1.0, v0=60, v1=110); riser.add(T(d + 7), 4 * 3, 60, 90); tim.roll(T(d + 8), T(d + 10), 38, 40, 104, 0.125)

    # ============================================================ 5. CHARGE 2 (bars 34-41): the full Ma Chao theme, the Wei cell as the answering counter-rhythm
    g = C2
    L(trp, g, MT, vel=110); L(vn1, g, MT, vel=98); L(suo, g, slur(MT, 1.4), vel=98); L(diz, g, trill(MT, 1.4), vel=84); L(horn, g, MT, vel=96, octv=-1)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-14, t0=T(g), t1=T(g + 8))
    for b in range(g, g + 8, 2):
        wei(ctb, b, 'CELL', 100)
    flow(cer, g, g + 7, trp, 62, 90, vel=86)
    L(erc, g, slur(MT, 1.4), vel=82); L(hnc, g, MT, vel=64, octv=-1); L(dzc, g, trill(MT, 1.4), vel=74)
    pads(padS, g, g + 8, 43, 73, 3, vel=62); pads(psc, g, g + 8, 43, 73, 3, vel=56); pads(brass, g, g + 8, 46, 76, 4, vel=84); pads(choir, g, g + 8, 55, 79, 3, vel=72); pads(chl, g, g + 8, 43, 62, 3, vel=66); pads(chc, g, g + 8, 55, 79, 3, vel=56)
    gallop(g, g + 8)
    grid(gd1, g, g + 8, 'X.....X.....', lambda c_, i, b: rt(c_, 40, 52), vel=90, step=TP, dur=5.5); grid(gd2, g, g + 8, 'X.....X.....', lambda c_, i, b: rt(c_, 40, 52) + 7, vel=88, step=TP, dur=5.5)
    for b_ in (g, g + 4):
        shout(b_, 0, 118); cym.add(T(b_), 4, 49, 106)
    tomfill(kit, g + 7, beats=0.75, v0=80, v1=116); tim.add(T(g), 2, 38, 100)
    gliss(pip, T(g) - 1.5, 52, 90, 50, 104)
    hit.add(T(g + 7, 3), 0.5, 43, 100)

    # ============================================================ 6. DUEL (bars 42-55): Xu Chu against Ma Chao, 3+3+2 heavy taiko, wild M against the Wei cell
    u = DU
    for k_, mtxt in ((0, M1), (2, M3), (4, M1), (6, M4), (8, M5), (10, M3), (12, M7)):
        oc_ = 1 if k_ == 4 else 0
        L(suo, u + k_, slur(mtxt, 1.4), sc, vel=100); L(diz, u + k_, trill(mtxt, 1.4), sc, vel=86, octv=oc_)
        L(dzc, u + k_, trill(mtxt, 1.4), sc, vel=76); L(erc, u + k_, slur(mtxt, 1.4), sc, vel=74)
    for k_ in (1, 3, 5, 7, 9, 11, 13):
        wei(ctb, u + k_, 'CELL', 102); wei(trp, u + k_, 'CELL', 98, octv=1); wei(horn, u + k_, 'CELL', 94, octv=0); wei(hnc, u + k_, 'CELL', 66)
    weiaug(ccl, u + 6, 'A1', 84); wei(tuba, u + 8, 'A1', 90, octv=-1); weiaug(cvc, u + 6, 'A1', 72)
    pads(padS, u, u + 14, 43, 67, 2, vel=60); pads(psc, u, u + 14, 43, 67, 2, vel=54); pads(chl, u, u + 14, 43, 62, 2, vel=64); pads(chc, u, u + 14, 55, 74, 2, vel=44)
    bt = 'X..X..X.'
    dr(tk, u, u + 14, {38: bt}, vel=106); dr(kit, u, u + 14, {36: bt, 38: '....X...', 42: 'x.x.x.x.'}, vel=98); dr(tg, u, u + 14, {60: '..x..x.x'}, vel=64)
    bassline(bp, u, u + 14, 'R..R..R.', 34, 60, vel=92); bassline(tuba, u, u + 14, 'R..R..R.', 28, 54, vel=92); bassline(cbb, u, u + 14, 'R..R..R.', 28, 52, vel=80)
    grid(gm, u, u + 14, bt, lambda c_, i, b: rt(c_, 38, 55), vel=88); grid(gd1, u, u + 14, bt, lambda c_, i, b: rt(c_, 40, 52), vel=90, dur=1.2); grid(gd2, u, u + 14, bt, lambda c_, i, b: rt(c_, 40, 52) + 7, vel=88, dur=1.2)
    grid(brass, u, u + 14, bt, lambda c_, i, b: rt(c_, 52, 64), vel=96, dur=1.0); grid(brass, u, u + 14, bt, lambda c_, i, b: rt(c_, 52, 64) + 7, vel=92, dur=1.0)
    grid(ovc, u, u + 14, bt, lambda c_, i, b: c_.root_in(36, 55)[0], vel=84, dur=1.0); grid(ova, u, u + 14, 'xxxxxxxx', lambda c_, i, b: tone(c_, 50, 69, i + b), vel=62)
    dr(tkc, u, u + 14, {41: bt}, vel=66); dr(tgc, u, u + 14, {60: '..x..x.x'}, vel=46); grid(cpc, u, u + 14, bt, lambda c_, i, b: c_.root_in(36, 55)[0], vel=66)
    grid(vpc, u, u + 14, 'x.x.x.x.', lambda c_, i, b: tone(c_, 62, 84, i + b), vel=50); arps(hpc, u, u + 14, 50, 88, [0, 1, 2, 3, 2, 1, 2, 3], vel=46, dur=0.9)
    for b_ in (u, u + 4, u + 8, u + 12):
        cym.add(T(b_), 4, 49, 104); shout(b_, 0, 118); shout(b_, 3, 108)
    for b_ in (u + 3, u + 7, u + 11):
        tomfill(kit, b_ + 1, beats=1.0, v0=76, v1=112)
    flow(cer, u + 1, u + 14, suo, 62, 88, vel=76)
    gliss(guz, T(u + 8) - 1, 50, 92, 50, 100); gliss(gzc, T(u + 8) - 1, 50, 92, 44, 94); gliss(pip, T(u + 4) - 1.5, 52, 90, 50, 100)
    hit.add(T(u + 13, 3), 0.5, 43, 112); tim.roll(T(u + 12), T(u + 14), 38, 50, 116, 0.125)

    # ============================================================ 7. LULL (bars 56-59): near silence, wind, bare fifths; Xu Chu stands
    z = LU
    L(xia, z, "5/4 3/2 1/2 2/4 5/4", scW, vel=52); L(xic, z, "5/4 3/2 1/2 2/4 5/4", scW, vel=48)
    pads(padS, z, z + 4, 43, 67, 2, vel=40); pads(psc, z, z + 4, 43, 67, 2, vel=38); pads(chc, z, z + 4, 55, 74, 2, vel=34)
    wind.add(T(z), 15.5, 55, 84); windc.add(T(z), 15.5, 55, 84)
    bells.add(T(z), 3.8, 67, 50); blc.add(T(z), 3.8, 67, 44); bells.add(T(z + 2), 3.8, 74, 44); blc.add(T(z + 2), 3.8, 74, 40)
    horn.line(T(z + 1), scW.mn(WCELL + " r/1", -1), vel=52); hnc.line(T(z + 1), scW.mn(WCELL + " r/1", -1), vel=44)
    snow(snw, z, z + 4, 34); snow(snc, z, z + 4, 32)
    for b in range(z, z + 4):
        cbb.add(T(b), 3.8, 31, 56); vcc.add(T(b), 3.8, 43, 48)
    tk.add(T(z + 3), 1.0, 38, 56); tkc.add(T(z + 3), 1.0, 41, 44)
    riser.add(T(z + 2), 4 * 2, 60, 66)

    # ============================================================ 8. BOAT (bars 60-79): rowing pulse, the rising line, two cavalry eruptions on the bank, the final climb
    o = BO
    dr(tk, o, o + 8, {38: 'X...X...'}, vel=88); dr(tk, o + 10, o + 14, {38: 'X...X...'}, vel=90); dr(tk, o + 16, o + 20, {38: 'X...X...'}, vel=96)
    dr(wb, o, o + 20, {72: '..x...x.'}, vel=50); dr(tg, o, o + 8, {60: '.x.x.x.x'}, vel=50); dr(tg, o + 10, o + 20, {60: '.x.x.x.x'}, vel=56)
    for (b0_, b1_, v_) in ((o, o + 8, 80), (o + 10, o + 14, 84), (o + 16, o + 20, 92)):
        bassline(bp, b0_, b1_, 'R.R.R.R.', 34, 60, vel=v_); bassline(tuba, b0_, b1_, 'R...R...', 28, 54, vel=v_ + 2); bassline(cbb, b0_, b1_, 'R.R.R.R.', 28, 52, vel=v_ - 10)
        grid(ovc, b0_, b1_, 'X.x.X.x.', lambda c_, i, b: c_.root_in(36, 55)[0], vel=v_ - 4); grid(ova, b0_, b1_, 'x.x.x.x.', lambda c_, i, b: tone(c_, 50, 69, i // 2 + b), vel=v_ - 20)
        dr(tkc, b0_, b1_, {41: 'X...X...'}, vel=66); dr(wbc, b0_, b1_, {72: '..x...x.'}, vel=44); grid(cpc, b0_, b1_, 'X.X.X.X.', lambda c_, i, b: c_.root_in(36, 55)[0], vel=64)
        grid(vpc, b0_, b1_, 'x.x.x.x.', lambda c_, i, b: tone(c_, 62, 84, i + b), vel=48)
    dr(kit, o + 4, o + 8, {36: 'X...X...', 38: '....X...', 42: 'x.x.x.x.'}, vel=84); dr(kit, o + 10, o + 14, {36: 'X...X...', 38: '....X...', 42: 'x.x.x.x.'}, vel=90)
    dr(kit, o + 16, o + 20, {36: 'X.x.X.x.', 38: '....X..x', 42: 'xxxxxxxx'}, vel=96)
    L(erh, o, slur(BOAT_A), scG, vel=82); L(vn1, o, BOAT_A, scG, vel=84); L(erc, o, slur(BOAT_A), scG, vel=76); L(dzc, o, trill(BOAT_A, 1.5), scG, vel=68, octv=0)
    L(trp, o + 4, BOAT_B, scG, vel=100); L(hnc, o + 4, BOAT_B, scG, vel=64, octv=-1); L(horn, o + 4, BOAT_B, scG, vel=94, octv=-1); L(erh, o + 4, slur(BOAT_B), scG, vel=82); L(erc, o + 4, slur(BOAT_B), scG, vel=78)
    L(vn1, o + 4, BOAT_B, scG, vel=88, octv=1); L(dzc, o + 4, trill(BOAT_B, 1.5), scG, vel=70, octv=0)
    wei(ctb, o, 'A1', 96); wei(ctb, o + 2, 'A2', 96); wei(ctb, o + 4, 'A1', 98, steps=2); weinv(ctb, o + 6, 'A2', 96)
    weiaug(ccl, o, 'A1', 80); weiaug(ccl, o + 4, 'A2', 82); weiaug(cvc, o, 'A1', 70); weiaug(cvc, o + 4, 'A2', 72)
    wei(tuba, o + 10, 'A1', 90, octv=-1); wei(bp, o + 12, 'A2', 88, octv=-1)
    e1 = o + 8
    L(diz, e1, trill(M1 + ' ' + M2, 1.4), vel=90); L(suo, e1, slur(M1 + ' ' + M2, 1.4), vel=98); L(dzc, e1, trill(M1 + ' ' + M2, 1.4), vel=76); L(erc, e1, slur(M1 + ' ' + M2, 1.4), vel=74)
    L(trp, e1, M1 + ' ' + M2, vel=104)
    pads(padS, o + 8, o + 10, 43, 69, 3, vel=58); pads(brass, o + 8, o + 10, 48, 72, 4, vel=78)
    gallop(e1, e1 + 2); shout(e1, 0, 118); shout(e1 + 1, 2, 110); cym.add(T(e1), 4, 49, 104)
    L(trp, o + 10, BOAT_C, sc, vel=104); L(vn1, o + 10, BOAT_C, sc, vel=92); L(horn, o + 10, BOAT_C, sc, vel=94, octv=-1); L(erh, o + 10, slur(BOAT_C), sc, vel=84)
    L(erc, o + 10, slur(BOAT_C), sc, vel=78); L(dzc, o + 10, trill(BOAT_C, 1.5), sc, vel=72, octv=0)
    wei(ctb, o + 10, 'A1', 98); wei(ctb, o + 12, 'A2', 98)
    e2 = o + 14
    L(diz, e2, trill(M3 + ' ' + M4, 1.4), vel=90); L(suo, e2, slur(M3 + ' ' + M4, 1.4), vel=98); L(dzc, e2, trill(M3 + ' ' + M4, 1.4), vel=76); L(trp, e2, M3 + ' ' + M4, vel=106)
    L(erc, e2, slur(M3 + ' ' + M4, 1.4), vel=74)
    pads(padS, e2, e2 + 2, 43, 69, 3, vel=60); pads(brass, e2, e2 + 2, 48, 72, 4, vel=80)
    gallop(e2, e2 + 2); shout(e2, 0, 118); cym.add(T(e2), 4, 49, 106)
    L(trp, o + 16, BOAT_D, sc, vel=112); L(vn1, o + 16, BOAT_D, sc, vel=100, octv=1); L(suo, o + 16, slur(BOAT_D, 1.4), sc, vel=94); L(horn, o + 16, BOAT_D, sc, vel=98, octv=-1)
    L(erh, o + 16, slur(BOAT_D), sc, vel=84); L(erc, o + 16, slur(BOAT_D), sc, vel=80); L(dzc, o + 16, trill(BOAT_D, 1.5), sc, vel=72, octv=0)
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-14, t0=T(o + 4), t1=T(o + 8)); hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-12, t0=T(o + 10), t1=T(o + 14))
    hrns.harmonize(trp, h, below=True, lo_gap=4, hi_gap=10, vel_delta=-12, t0=T(o + 16), t1=T(o + 20))
    wei(ctb, o + 16, 'A1', 100); weinv(ctb, o + 18, 'A1', 100)
    flow(cer, o + 4, o + 8, trp, 62, 88, vel=76); flow(cer, o + 16, o + 20, trp, 62, 90, vel=86, scale=sc)
    for (b0_, b1_) in ((o, o + 8), (o + 10, o + 14), (o + 16, o + 20)):
        pads(padS, b0_, b1_, 43, 71, 3, vel=58); pads(psc, b0_, b1_, 43, 71, 3, vel=52); pads(chl, b0_, b1_, 43, 62, 3, vel=58); pads(chc, b0_, b1_, 55, 76, 3, vel=46)
    pads(brass, o + 4, o + 8, 46, 72, 4, vel=76); pads(brass, o + 10, o + 14, 46, 72, 4, vel=80); pads(brass, o + 16, o + 20, 46, 74, 4, vel=86); pads(choir, o + 16, o + 20, 55, 79, 4, vel=74)
    gliss(guz, T(o + 4) - 1, 50, 92, 44, 90); gliss(gzc, T(o + 4) - 1, 50, 92, 40, 86); gliss(guz, T(o + 16) - 1, 50, 94, 52, 106); gliss(gzc, T(o + 16) - 1, 50, 94, 46, 100)
    arps(hpc, o, o + 8, 50, 88, [0, 1, 2, 3, 2, 1, 2, 3], vel=44, dur=0.9); arps(hpc, o + 10, o + 14, 50, 88, [0, 1, 2, 3, 2, 1, 2, 3], vel=48, dur=0.9); arps(hpc, o + 16, o + 20, 50, 90, [0, 1, 2, 3, 2, 1, 2, 3], vel=52, dur=0.9)
    wind.add(T(o), 31.5, 55, 60); windc.add(T(o), 31.5, 55, 60)
    snow(snw, o, o + 8, 34); snow(snc, o, o + 8, 32)
    riser.add(T(o + 12), 4 * 4, 60, 94); tim.roll(T(o + 18), T(o + 20), 38, 50, 116, 0.125); gliss(pip, T(o + 16) - 1.5, 52, 90, 50, 104)
    for b_ in (o + 4, o + 10, o + 16):
        cym.add(T(b_), 4, 49, 100)

    # ============================================================ 9. ROUT (bars 80-89): the retreat sinks, riders fragment, the cold returns
    r = RO
    for k_ in range(6):
        c_ = h.at(T(r + k_) + 0.01)
        for pr, v_, lo_, hi_ in ((diz, 82, max(62, 76 - 2 * k_), 94), (suo, 78, 55, max(67, 80 - 2 * k_)), (dzc, 72, max(62, 76 - 2 * k_), 94)):
            for i in range(12):
                if i % 3 == 1 or (k_ >= 4 and i > 5):
                    continue
                pr.add(T(r + k_) + i * TP, TP * 0.9, tone(c_, lo_, hi_, i // 3 + k_), v_ - 4 * k_)
    weinv(trp, r, 'A1', 96, 1); wei(trp, r + 2, 'A2', 88, octv=1)
    wei(horn, r + 1, 'A1', 84); weinv(horn, r + 3, 'A2', 80); wei(horn, r + 5, 'A1', 74)
    wei(ctb, r, 'A1', 96); wei(ctb, r + 2, 'A2', 90); weinv(ctb, r + 4, 'A1', 84); wei(ctb, r + 6, 'CELL', 74); wei(ctb, r + 8, 'CELL', 60)
    weiaug(ccl, r, 'A1', 82); weiaug(ccl, r + 4, 'A2', 66); wei(tuba, r + 1, 'A1', 88, octv=-1); wei(bp, r + 4, 'A2', 80, octv=-1)
    wei(hnc, r + 1, 'A1', 64); wei(hnc, r + 6, 'CELL', 54); weiaug(cvc, r, 'A1', 70)
    L(xia, r + 6, "5/4 3/2 1/2 2/4 5/4", scW, vel=60); L(xic, r + 6, "5/4 3/2 1/2 2/4 5/4", scW, vel=54)
    for b in range(r, r + 10):
        c_ = h.at(T(b) + 0.01)
        cbb.add(T(b), 3.8, c_.root_in(28, 50)[0], 72 if b < r + 6 else 60); vcc.add(T(b), 3.8, c_.root_in(36, 55)[0], 54)
        bpc.add(T(b), 0.5, c_.root_in(33, 50)[0], 60)
    pads(padS, r, r + 10, 43, 69, 3, vel=56); padS.dyn([(T(r), 100), (T(r + 10), 50)]); pads(psc, r, r + 10, 43, 69, 3, vel=50); psc.dyn([(T(r), 95), (T(r + 10), 50)])
    pads(brass, r, r + 5, 46, 72, 3, vel=76); brass.dyn([(T(r), 100), (T(r + 5), 40)]); pads(choir, r, r + 5, 55, 77, 3, vel=62); choir.dyn([(T(r), 100), (T(r + 5), 40)])
    pads(chc, r, r + 10, 55, 77, 3, vel=44); chc.dyn([(T(r), 90), (T(r + 10), 40)]); pads(chl, r, r + 6, 43, 62, 3, vel=56)
    for k_ in range(4):
        tk.hits(T(r + k_), 'X.xX.xX.xX.x', 38, step=TP, vel=100 - 12 * k_); tkc.hits(T(r + k_), 'X.xX.xX.xX.x', 41, step=TP, vel=62 - 6 * k_)
    tk.hits(T(r + 4), 'X..x....X...', 38, step=TP, vel=82); tk.hits(T(r + 5), 'X.xX......x.', 38, step=TP, vel=78); tkc.hits(T(r + 4), 'X..x....X...', 41, step=TP, vel=52)
    for k_ in (6, 8):
        tk.add(T(r + k_), 1.0, 38, 66); tkc.add(T(r + k_), 1.0, 41, 48)
    for k_ in (0, 2):
        kit.hits(T(r + k_), 'X.xX.xX.xX.x', 36, step=TP, vel=92)
    for k_ in (0, 1, 3):
        shout(r + k_, 1.5 if k_ % 2 else 0, 112 - 4 * k_)
    for b_, v_ in ((r, 100), (r + 3, 88)):
        cym.add(T(b_), 3, 49, v_)
    bassline(bp, r, r + 5, 'R.rR.rR.rR.r', 34, 60, vel=84, step=TP)
    gliss(guz, T(r), 50, 94, 100, 50, up=False); gliss(gzc, T(r), 50, 94, 94, 44, up=False); gliss(pip, T(r + 4), 52, 90, 90, 44, up=False)
    wind.add(T(r + 4), 23.5, 55, 84); windc.add(T(r + 4), 23.5, 55, 84)
    bells.add(T(r + 6), 3.8, 67, 52); blc.add(T(r + 6), 3.8, 67, 46); bells.add(T(r + 8), 3.8, 74, 46); blc.add(T(r + 8), 3.8, 74, 42)
    snow(snw, r + 5, r + 10, 38); snow(snc, r + 5, r + 10, 36)
    tim.roll(T(r + 9, 2), T(r + 10), 38, 40, 96, 0.125)
    riser.add(T(r + 4), 4 * 3, 48, 56)

    # ============================================================ dynamics
    arc_i = [(0, 0.64), (4, 0.70), (7.9, 0.76), (8, 0.74), (17.9, 0.84), (18, 1.0), (23.5, 1.0), (24, 0.78), (33.9, 0.90), (34, 1.0), (41.9, 1.0), (42, 0.92), (55.9, 0.98), (56, 0.50),
             (59.9, 0.56), (60, 0.78), (68, 0.82), (74, 0.92), (79.9, 1.0), (80, 0.92), (85, 0.66), (89.9, 0.56)]
    arc_c = [(0, 0.64), (4, 0.70), (7.9, 0.76), (8, 0.74), (17.9, 0.82), (18, 0.98), (23.5, 0.98), (24, 0.78), (33.9, 0.88), (34, 0.98), (41.9, 0.98), (42, 0.90), (55.9, 0.96), (56, 0.48),
             (59.9, 0.54), (60, 0.76), (68, 0.80), (74, 0.90), (79.9, 0.98), (80, 0.90), (85, 0.66), (89.9, 0.54)]
    s.set_macro('int', arc_i)
    s.set_macro('calm', arc_c)
    for a_, b_, k_ in ((T(FR), T(F1), 1.25), (T(LU), T(BO), 1.4), (T(RO + 6), s.total_beats(), 1.25)):
        for p_ in s.parts.values():
            for x_ in p_.notes:
                if a_ <= x_[0] < b_:
                    x_[3] = min(127, int(x_[3] * k_))
    GAINS = {'ost_vn': -4, 'ost_va': -1, 'pipa_ost': -5, 'guzheng': -2, 'lead_vn1': -1, 'lead_suona': -2, 'lead_dizi': -3, 'lead_erhu': -2, 'counter_erhu': -2,
             'lead_trumpet': -1.5, 'gtr_dist': 0, 'gtr_dist2': 0, 'gtr_mute': 1, 'vn_trem': -1, 'lead_pipa': -2, 'wind': 10, 'wind_c': 10, 'snow': 3, 'snow_c': 3,
             'bass_sub': 7, 'bass_pick': 9, 'tuba': 8, 'cb_fast': 7, 'taiko_low': 4, 'ost_vc': 7, 'lead_horns': 2, 'pad_strings': 3, 'choir': 1, 'choir_low': 5, 'choir_shout': 2, 'timp': 2,
             'lead_dizi_c': -2, 'lead_erhu_c': -1.5, 'counter_erhu_c': -2, 'guzheng_c': -1.5, 'vc_c': 5, 'cb_pizz_c': 5, 'vc_pizz_c': 3, 'lead_pipa_c': -2, 'counter_cello': 2, 'counter_cello_c': 2,
             'pad_strings_c': 3, 'taiko_c': 3, 'kit_orch': 8, 'kit_power': 6, 'riser': 5, 'bells': 5, 'harp': 4, 'woodblock': 2, 'bells_c': 3, 'harp_c': 2}
    for nm_, g_ in GAINS.items():
        if nm_ in s.parts:
            s.parts[nm_].gain += g_
    for b in range(S['frost'], S['rout']):
        c_ = h.at(T(b) + 0.01)
        r_ = [q for q in range(28, 46) if q % 12 == c_.root][0]
        bsub.add(T(b), min(chord_end(T(b)) - T(b), 4.0) - 0.1, r_, 74 if (b >= S['charge2'] and b < S['lull']) or b >= S['boat'] or (S['charge1'] <= b < S['fort2']) else 56)
    clamp_oct(hrns)
    for p in (erh, erc, cer, cec):
        p.auto_vib(1.0, 70)
    s.notes['form'] = ("frost 1-8 wind, bare fifths, low xiao, far Wei cell | fort1 9-18 Wei motif holds the fort (canon, augmentation, bass, inversion) | charge1 19-24 sudden eruption, M on the triplet gallop, cut | "
                       "fort2 25-34 motif upside down, in canon, a third higher | charge2 35-42 full M, Wei cell as counter-rhythm | duel 43-56 3+3+2 taiko, wild M vs Wei cell | lull 57-60 near silence | "
                       "boat 61-80 rowing pulse, rising line, two eruptions, final climb in phrygian dominant | rout 81-90 retreat sinks, back to the cold opening")
    s.notes['development'] = ("Wei motif: A1/A2 in trombone, horn (canon one bar later), bass, strings (augmentation x2), erhu, violins; inversion (mirrored intervals, B natural); diatonic sequence (+2, -2 steps); "
                              "cadence on the cell; cell fragments and counter-rhythm; M: dizi trills, suona slides, violins, trumpet, pipa tremolo; rowing line in aeolian then phrygian dominant; "
                              "mode change aeolian/phrygian dominant; abrupt tempo contrasts 84-92 vs 138-142; 3+3+2 duel; moving bass; flow countermelodies; sub bass")
    return s

"""Wei motif, 8 bars, D aeolian, 92 bpm. EXEMPLAR for the framework: read this file before you write a track.
Shows: Scale degree notation, Harmony for the checker, layered parts, drum grids, dynamics macro, slides, a one-shot (loop = False)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

W = motifs.WEI


def build():
    s = Score('motif_wei', 'D aeolian', 92, title='Wei motif (the iron march)', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'wei', 1, False, 6.0, 'hall', -9.0
    s.section('call', 2); s.section('answer_brass', 2); s.section('descent', 4)      # 8 bars
    sc4 = Scale('D', 'aeolian', octave=4)
    sc3 = Scale('D', 'aeolian', octave=3)
    s.allowed_pcs = sc4.pcs() | {9}                       # + the A major dominant colour is not used, A minor is
    h = s.harmony
    # melody notes that pass over a chord are covered by open fifths ('D5' = D A) so the pads do not clash with them
    h.add(0, ['Dm', 'Bb', 'Dm', [(0, 'C'), (2, 'Dm/A')],
              [(0, 'Dm'), (3, 'Am')], [(0, 'Dm'), (2, 'Bb'), (3, 'D5')], [(0, 'Gm'), (1.5, 'D5')], 'Dm'])
    # tempo: a small push into the descent, a broad ritardando at the very end
    s.tempo.ramp(s.at(3, 2), s.at(4), 92, 96)
    s.tempo.set(s.at(4), 96)
    s.tempo.ramp(s.at(7), s.at(8), 96, 80)

    # ---- the tune ------------------------------------------------------------------
    hn = s.part('lead_horn', 'horn_solo')
    hn.line(s.at(0), sc4.mn(W['A1']), vel=96)
    hn.dyn([(s.at(0), 80), (s.at(2), 100)])
    tb = s.part('lead_trombone', 'trombone')
    tb.line(s.at(0), sc3.mn(W['A1']), vel=88)
    tb.line(s.at(2), sc3.mn(W['A2']), vel=100)
    tp = s.part('lead_trumpet', 'trumpet')
    tp.line(s.at(2), sc4.mn(W['A2']), vel=104)
    hn2 = s.part('lead_horn2', 'horn')
    hn2.harmonize(tp, h, below=True, lo_gap=3, hi_gap=9)          # chord-tone harmony below the trumpet: Wei brass chorus
    # descent: violins carry B, flute doubles an octave up, horns an octave down
    vn = s.part('lead_vn1', 'vn1')
    vn.line(s.at(4), sc4.mn(W['B']), vel=100)
    vn.dyn([(s.at(4), 90), (s.at(6), 112), (s.at(8), 100)])
    fl = s.part('lead_flute', 'flute')
    fl.line(s.at(4), sc4.mn(W['B'], 1), vel=84)
    hb = s.part('lead_horn_b', 'horn_solo')
    hb.line(s.at(4), sc4.mn(W['B'], -1), vel=98)
    # counter-melody: erhu answers the horn with slides, bars 7-8
    er = s.part('counter_erhu', 'erhu')
    er.line(s.at(6), '~F5/1 ~E5/.5 ~F5/.5 ~G5/1 ~E5/1 ~D5/3 r/1', vel=92)
    er.auto_vib(1.5, 70)

    # ---- the bed ---------------------------------------------------------------------
    vc = s.part('vc_march', 'vc_fast'); cb = s.part('cb_march', 'cb_fast')
    for b in range(0, 4):
        root = [38, 34, 38, 36][b] - 12 + 12                      # D2, Bb1, D2, C2 (bass of the harmony)
        for k in range(4):
            vc.add(s.at(b, k), 0.8, root + 12, 90 if k in (0, 2) else 76)
            cb.add(s.at(b, k), 0.8, root, 92 if k in (0, 2) else 78)
    pad = s.part('pad_strings', 'str_ens')
    prev = None
    for t0, t1, ch in h.seg:
        prev = pad.pad(t0, t1 - t0, ch, 48, 72, 3, vel=62, prev=prev)
    pad.dyn([(s.at(0), 70), (s.at(4), 105), (s.at(8), 90)])
    ch = s.part('choir_b', 'choir_low')
    for t0, t1, c in h.span(s.at(4), s.at(8)):
        ch.pad(t0, t1 - t0, c, 50, 67, 3, vel=70)
    ch.dyn([(s.at(4), 60), (s.at(6), 100), (s.at(8), 80)])
    tu = s.part('tuba_bass', 'tuba')
    for t0, t1, c in h.seg:
        tu.add(t0, min(2.0, t1 - t0), c.root_in(28, 46)[0], 96)
    # percussion
    tk = s.part('taiko_low', 'taiko', gain=1.5)
    for b in range(8):
        tk.hits(s.at(b), 'X.....x.X...x.o.', 38, vel=96)
    tg = s.part('tanggu', 'tanggu')
    for b in range(4, 8):
        tg.hits(s.at(b), 'x.xo.xx.x.xo.xxx', 60, vel=70)
    tm_ = s.part('timp', 'timp')
    tm_.roll(s.at(3, 2), s.at(4), 38, 50, 100, 0.125)
    tm_.roll(s.at(7, 0), s.at(8), 38, 70, 110, 0.125)
    kit = s.part('kit_orch', 'kit_orch')
    kit.add(s.at(4), 3, DN_CRASH, 100)
    kit.add(s.at(7, 2), 3, DN_CRASH, 112)
    rv = s.part('riser', 'revcym'); rv.add(s.at(3, 0), 4.0, 60, 90)
    hit = s.part('orch_hit', 'orch_hit')
    for p_ in (38, 50, 57, 62):
        hit.add(s.at(7, 3.5), 0.5, p_, 120)
    # final chord, open fifths
    fin = s.part('final_brass', 'brass')
    for p_ in (38, 45, 50, 57, 62):
        fin.add(s.at(7, 3), 4.0, p_, 112)
    s.set_macro('all', [(0, 0.80), (2, 0.90), (3.5, 0.95), (4, 0.92), (6, 1.0), (7.5, 1.0), (8, 0.9)])
    return s


DN_CRASH = 49

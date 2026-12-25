"""Base captured stinger, about 5 s, one-shot, D major, 132 bpm, two bars + ring-out.
Bar 1: horns and trumpet climb the D major triad (A-D-F#-A) over taiko and tanggu, a rising violin run. Bar 2: G - A - D, the line rises G-A-B, falls to F#, and leaps to D6
on the last beat while timpani and taiko roll and then hit together with a crash; choir, horns, strings, bells and harp hold the final D major chord."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *

CRASH = 49


def build():
    s = Score('stinger_base', 'D ionian', 132, title='Base captured stinger', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, False, 1.4, 'hall', -8.5
    s.section('fanfare', 2)
    sc3, sc4 = Scale('D', 'ionian', 3), Scale('D', 'ionian', 4)
    s.allowed_pcs = sc4.pcs()
    h = s.harmony
    h.add(0, ['D', [(0, 'G'), (2, 'A'), (3, 'D')]])
    s.tempo.ramp(s.at(1, 3), s.at(2), 132, 112)                      # a small broadening on the last beat

    # ---- the fanfare ---------------------------------------------------------------------------------
    tp = s.part('lead_trumpet', 'trumpet', gain=-1.0)
    tp.line(0, 'A4/.5 D5/.5 F#5/1 A5/1.5 F#5/.5', vel=106)
    tp.line(4, 'G5/.5 A5/.5 B5/1 A5/.5 F#5/.5 D6/5', vel=112)
    hs = s.part('lead_horn_solo', 'horn_solo')
    hs.line(0, 'A3/.5 D4/.5 F#4/1 A4/1.5 F#4/.5', vel=100)
    hs.line(4, 'G4/.5 A4/.5 B4/1 A4/.5 F#4/.5 D5/5', vel=108)
    hh = s.part('horn_third', 'horn', gain=-2.0)
    hh.harmonize(tp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8)
    tb = s.part('counter_trombone', 'trombone', gain=4.0)
    tb.line(0, 'D3/1.5 D3/.5 A3/1 D4/1  G3/1.5 G3/.5 A3/1 D3/5', vel=100)
    br = s.part('brass_stabs', 'brass', gain=0.0)
    for t0, ps, d, v in ((0, (50, 57, 62, 66), 1.0, 108), (2, (50, 57, 62, 66), 0.5, 96), (4, (55, 59, 62, 67), 1.0, 108), (6, (57, 61, 64, 69), 1.0, 112),
                         (7, (50, 57, 62, 66, 69, 74), 6.0, 118)):
        for p_ in ps:
            br.add(t0, d, p_, v)
    vf = s.part('vn_run', 'vn1_fast')                                 # rising scale of 16ths from the last beat of bar 1 up into bar 2
    vf.run(3.0, sc4.run(0, 9), step=0.125, v0=62, v1=108, dur=0.25)
    v1 = s.part('vn1_pad', 'vn1', gain=-3.0)
    for p_ in (62, 66, 69, 74):
        v1.add(0, 3.9, p_, 84)
    for p_ in (62, 67, 71, 74):
        v1.add(4, 1.9, p_, 92)
    for p_ in (61, 64, 69, 73):
        v1.add(6, 0.9, p_, 96)
    for p_ in (69, 74, 78, 81, 86):
        v1.add(7, 6.0, p_, 100)
    v1.dyn([(0, 80), (3.5, 100), (7, 120)])

    # ---- percussion ------------------------------------------------------------------------------------
    tk = s.part('taiko_low', 'taiko', gain=9.0)
    tk.hits(0, 'X..x..x.X.x.xoxo', 38, vel=104)
    tk.hits(4, 'X..x..x.X.......', 38, vel=108)
    tk.roll(6.0, 7.0, 43, 52, 118, 0.125)
    tk.add(7.0, 3.0, 38, 127); tk.add(7.0, 1.0, 50, 118)
    tg = s.part('tanggu', 'tanggu')
    tg.hits(0, 'x.xox.xox.xoxxxx', 62, vel=78)
    tg.hits(4, 'x.xox.xox.xo....', 62, vel=84)
    tm = s.part('timp', 'timp', gain=8.0)
    tm.add(0, 1.0, 38, 112); tm.add(2, 1.0, 38, 100); tm.add(4, 1.0, 43, 108)
    tm.roll(5.0, 6.95, 38, 50, 118, 0.125)
    tm.add(7.0, 3.0, 38, 124)
    bd = s.part('cbd', 'cbd', gain=8.0)
    bd.add(0, 1.5, 38, 116); bd.add(4, 1.5, 43, 110); bd.add(7.0, 3.0, 38, 127)
    kit = s.part('kit_power', 'kit_power')
    kit.add(0, 2, CRASH, 96)
    kit.add(7.0, 4, CRASH, 124)

    # ---- final D major chord: choir, horns, strings, bells and harp -------------------------------------
    ch = s.part('choir', 'choir')
    for p_ in (62, 69, 74, 78):
        ch.add(7.0, 6.0, p_, 112)
    cl = s.part('choir_low', 'choir_low')
    for p_ in (50, 57, 62):
        cl.add(7.0, 6.0, p_, 112)
    cl.dyn([(7.0, 90), (9.5, 110), (13, 50)])
    fh = s.part('final_horns', 'horn2')
    for p_ in (50, 57, 62, 66, 74):
        fh.add(7.0, 6.0, p_, 106)
    tu = s.part('tuba_bass', 'tuba', gain=8.0)
    tu.add(0, 3.5, 38, 104); tu.add(4, 1.9, 43, 104); tu.add(6, 0.9, 45, 108); tu.add(7.0, 6.0, 38, 116)
    sub = s.part('sub_bass', 'bass_syn', gain=10.0)
    sub.add(0, 3.9, 26, 84); sub.add(4, 1.9, 31, 84); sub.add(6, 0.9, 33, 88); sub.add(7.0, 6.0, 26, 100)
    vc = s.part('vc_pad', 'vc', gain=6.0)                          # low-mid body (200-320 Hz) under the fanfare
    for t0, ps, d, v in ((0, (50, 57, 62), 3.9, 90), (4, (55, 59, 62), 1.9, 92), (6, (57, 61, 64), 0.9, 94), (7, (50, 57, 62), 6.0, 104)):
        for p_ in ps:
            vc.add(t0, d, p_, v)
    va = s.part('va_pad', 'va', gain=3.0)
    for t0, ps, d, v in ((0, (57, 62, 66), 3.9, 88), (4, (59, 62, 67), 1.9, 90), (6, (61, 64, 69), 0.9, 92), (7, (57, 62, 66), 6.0, 100)):
        for p_ in ps:
            va.add(t0, d, p_, v)
    bl = s.part('bells', 'bells')
    for i, p_ in enumerate((74, 81, 86)):
        bl.add(7.0 + i * 0.1, 4.0, p_, 84)
    hp = s.part('harp', 'harp')
    hp.run(6.4, Scale('D', 'gong', 3).run(2, 14), step=0.08, v0=54, v1=104, dur=0.6)
    gk = s.part('glock', 'glock', gain=2.0)
    gk.run(7.0, [86, 90, 93, 98, 102, 105], step=0.1, v0=80, v1=100, dur=1.0)
    for p_ in (bl, hp, gk, v1):
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]

    s.set_macro('all', [(0, 0.88), (1, 0.94), (1.75, 1.0), (2, 1.0)])
    s.notes['form'] = ('bar 1 (0-1.8 s): trumpet + horns climb the D triad over taiko/tanggu; bar 2: G A D with a rising violin run, timpani + taiko roll, then all hit together on the last beat '
                       'with a crash while choir, horns, strings, bells, harp and glockenspiel hold D major and ring out')
    s.notes['development'] = ('motif is a rising triad (call) answered by a stepwise lift G-A-B and a leap to D6 (answer); harmony D | G A D; dynamics climb to the tutti hit; '
                              'rhythm: syncopated 16th taiko pattern, then roll and accent')
    return s

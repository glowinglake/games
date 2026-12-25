"""Officer appears stinger, about 4 s, one-shot, key neutral (open fifth on D plus a tritone Ab). 80 bpm, one bar (3 s) + ring-out.
0.0 s: gong-like strike (low tubular bells in a D-Ab tritone cluster, crash, timpani, big drum, bass drum). 0.2-2.25 s: low brass swell on D2-A2-D3 (pp to ff),
horns and trombones joining. 0.4-2.25 s: tension rise (tremolo violins climb chromatically D4 to Ab5, tremolo violas a fifth below, reverse cymbal, timpani roll).
2.25 s: the stab (orchestra hit with the tritone, second bell strike, crash) and a shimmering high tritone that rings out."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *

CRASH2 = 57


def build():
    s = Score('stinger_officer', 'D open fifth / tritone', 80, title='Officer appears stinger')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, False, 1.0, 'hall', -8.0
    s.section('appear', 1)
    s.allowed_pcs = {2, 9, 8, 3}                                   # D A Ab Eb
    s.harmony.add(0, [[(0, 'D5'), (3, 'D5')]])

    # ---- the strike ------------------------------------------------------------------------------
    bl = s.part('bells_gong', 'bells', gain=-7.0)
    for p_ in (62, 68, 74, 80):                                    # D4 Ab4 D5 Ab5: stacked tritones, no semitone against the brass
        bl.add(0, 4.0, p_, 112)
    for p_ in (74, 80, 86):
        bl.add(3.0, 4.0, p_, 88)
    kit = s.part('kit_power', 'kit_power', gain=3.0)
    kit.add(0, 3, CRASH2, 96); kit.add(3.0, 3, CRASH2, 124)
    bd = s.part('cbd', 'cbd', gain=4.0)
    bd.add(0, 2.5, 38, 120); bd.add(3.0, 2.5, 38, 127)
    tk = s.part('taiko_big', 'taiko', gain=4.0)
    tk.add(0, 1.5, 38, 110); tk.add(3.0, 1.5, 38, 124); tk.add(3.0, 1.0, 50, 112)
    tm = s.part('timp', 'timp', gain=3.0)
    tm.add(0, 2.0, 38, 112)
    tm.roll(1.5, 2.95, 38, 36, 118, 0.125)
    tm.add(3.0, 2.5, 38, 124); tm.add(3.0, 2.5, 33, 112)

    # ---- low brass swell: open fifth D-A, trombones and horns join, ff at the stab -----------------------
    bl_ = s.part('brass_low', 'brass_low', gain=3.0)
    for p_ in (38, 45, 50):
        bl_.add(0.25, 2.75, p_, 100)
    bl_.dyn([(0.25, 20), (1.5, 62), (2.9, 127)])
    for p_ in (38, 50, 56, 62):                                    # the stab adds the tritone Ab3
        bl_.add(3.0, 1.5, p_, 120)
    tb = s.part('trombone', 'trombone')
    for p_ in (50, 62):
        tb.add(0.6, 2.4, p_, 96)
    tb.dyn([(0.6, 20), (2.0, 75), (2.9, 127)])
    for p_ in (50, 56, 62):
        tb.add(3.0, 1.5, p_, 118)
    tu = s.part('tuba', 'tuba', gain=3.0)
    tu.add(0.25, 2.75, 38, 100); tu.add(3.0, 2.0, 38, 124)
    tu.dyn([(0.25, 25), (2.9, 127)])
    hn = s.part('horn', 'horn')
    for p_ in (50, 62, 74):
        hn.add(1.0, 2.0, p_, 90)
    hn.dyn([(1.0, 20), (2.9, 120)])
    for p_ in (45 + 5, 56, 62):
        hn.add(3.0, 1.5, p_, 118)

    # ---- tension rise: chromatic climb in tremolo strings + riser -----------------------------------------
    vt = s.part('vn_trem', 'vn_trem', gain=-3.0)
    va = s.part('va_trem', 'va_trem', gain=-3.0)
    vcx = s.part('vc_trem', 'vc_trem', gain=3.0)
    for i, p_ in enumerate(range(62, 81)):
        t = 0.4 + i * 0.138
        vt.add(t, 0.3, p_, 50 + int(i * 2.6))
        va.add(t, 0.3, p_ - 7, 44 + int(i * 2.4))
        vcx.add(t, 0.3, p_ - 12, 50 + int(i * 2.4))
    for p_ in (80, 86):
        vt.add(3.0, 3.5, p_, 70)
    vt.dyn([(0.4, 40), (3.0, 118), (6.0, 50)])
    rv = s.part('riser', 'revcym', gain=3.0)
    nz = s.part('breath_noise', 'fx_breath', gain=4.0)
    nz.add(0.4, 2.6, 60, 90)
    nz.add(3.0, 3.0, 60, 100)
    rv.add(0.4, 2.6, 60, 100)
    oh = s.part('orch_hit', 'orch_hit')
    for p_ in (38, 50, 56, 62):
        oh.add(3.0, 0.5, p_, 124)
    sub = s.part('sub_bass', 'bass_syn', gain=6.0)
    sub.add(0, 3.0, 33, 100)
    sub.add(3.0, 3.0, 33, 112)
    sub.add(0, 3.0, 38, 80)
    for p_ in (bl, vt, va):
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]

    s.set_macro('all', [(0, 0.95), (0.5, 0.88), (0.74, 1.0), (1.0, 0.95)])
    s.notes['form'] = ('0.0 s strike (bell cluster D-Ab, crash, timpani, drums); 0.2-2.25 s low brass swell pp to ff on open fifths while tremolo violins and violas climb chromatically, '
                       'riser and timpani roll; 2.25 s stab (brass, orchestra hit with the tritone, second bell strike), high tritone shimmer rings out')
    s.notes['development'] = 'one rising gesture: dynamics pp to ff, register climbs D4 to Ab5 (chromatic line in two parallel voices a fifth apart), harmony from open fifth to tritone'
    return s

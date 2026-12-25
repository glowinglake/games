"""Musou start stinger, about 3 s, one-shot, key neutral (open fifths on D, no third). 120 bpm, one bar.
0.0 s: taiko + concert bass drum + timpani + orchestra hit + brass stab + choir shout (men and mixed) + crash, on open fifths D-A.
0.0-0.7 s: sub drop (synth bass falling two octaves from D3 to D1, held). 0.25 s onward: shimmer (tremolo violins swelling on D-A, bells and celesta running up the fifths).
0.75 s: second, smaller shout and taiko accent. 1.0-1.5 s: accelerating taiko roll into a last accent with a sustained choir fifth that rings out."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *

CRASH = 49


def build():
    s = Score('stinger_musou', 'D open fifths', 120, title='Musou start stinger')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, False, 1.0, 'chamber', -9.0
    s.section('hit', 1)
    s.allowed_pcs = {2, 9}                                        # D and A only
    s.harmony.add(0, [[(0, 'D5'), (3, 'D5')]])

    # ---- the impact ------------------------------------------------------------------------
    tk = s.part('taiko_big', 'taiko', gain=5.0)
    tk.add(0, 1.2, 38, 127); tk.add(0, 1.0, 50, 112)
    tk.add(1.5, 0.8, 38, 112); tk.add(1.75, 0.5, 50, 96)
    tk.roll(2.0, 2.95, 43, 46, 112, 0.125)
    tk.add(3.0, 1.5, 38, 127); tk.add(3.0, 1.0, 50, 118)
    tg = s.part('tanggu', 'tanggu')
    tg.hits(0.5, 'x.x.xo', 62, vel=84, step=0.25)
    tg.hits(2.0, 'xoxoxoxoxxxx', 62, vel=70, step=0.125)
    bd = s.part('cbd', 'cbd', gain=4.0)
    bd.add(0, 2.0, 38, 127); bd.add(3.0, 2.0, 38, 120)
    tm = s.part('timp', 'timp', gain=3.0)
    tm.add(0, 1.5, 38, 120); tm.add(0, 1.5, 33, 110)
    tm.roll(2.0, 2.95, 38, 50, 115, 0.125)
    tm.add(3.0, 2.0, 38, 120)
    kit = s.part('kit_power', 'kit_power')
    kit.add(0, 3, CRASH, 127)
    kit.add(3.0, 3, CRASH, 112)
    oh = s.part('orch_hit', 'orch_hit')
    for p_ in (38, 45, 50, 57, 62, 69):
        oh.add(0, 0.5, p_, 124)
    for p_ in (50, 57, 62):
        oh.add(1.5, 0.4, p_, 96)
    br = s.part('brass_stab', 'brass')
    for p_ in (38, 45, 50, 57, 62, 69):
        br.add(0, 0.9, p_, 124)
    for p_ in (50, 57, 62, 69):
        br.add(3.0, 1.5, p_, 118)
    ch = s.part('choir_shout', 'choir')
    for p_ in (62, 69, 74):
        ch.add(0, 0.9, p_, 126); ch.add(1.5, 0.5, p_, 108)
    ch.add(3.0, 3.0, 62, 118); ch.add(3.0, 3.0, 69, 118); ch.add(3.0, 3.0, 74, 112)
    cl = s.part('choir_low', 'choir_low', gain=2.0)                       # men: low fifths
    for p_ in (50, 57, 62):
        cl.add(0, 1.0, p_, 127); cl.add(1.5, 0.5, p_, 110)
    cl.add(3.0, 3.0, 50, 120); cl.add(3.0, 3.0, 57, 120)
    tb = s.part('tuba', 'tuba', gain=3.0)
    tb.add(0, 1.5, 38, 120); tb.add(3.0, 2.0, 38, 116)

    # ---- sub drop: two octaves down in 0.7 s, then held on D1 ------------------------------------------------
    sd = s.part('sub_drop', 'bass_syn', gain=6.0)
    for i, p_ in enumerate(range(50, 26, -1)):
        sd.add(0.02 + i * 0.058, 0.12, p_, 112)
    sd.add(1.45, 2.5, 26, 112)
    sd.add(3.0, 2.0, 38, 112)
    # ---- shimmer: tremolo violins swell on the open fifth, bells and celesta ripple up the fifths --------------
    vt = s.part('vn_trem', 'vn_trem')
    for p_ in (74, 81, 86, 93):
        vt.add(0.25, 4.5, p_, 90)
    vt.dyn([(0.25, 30), (1.4, 80), (3.0, 125), (4.3, 60)])
    bl = s.part('bells', 'bells')
    for i, p_ in enumerate((74, 81, 86, 93)):
        bl.add(0.5 + i * 0.12, 2.5, p_, 92 - 6 * i)
    for i, p_ in enumerate((81, 86, 93)):
        bl.add(3.0 + i * 0.05, 3.0, p_, 100)
    ce = s.part('celesta', 'celesta', gain=4.0)
    ce.run(0.6, [74, 81, 86, 93, 98, 105], step=0.1, v0=70, v1=100, dur=1.2)
    ce.run(2.6, [86, 93, 98, 105], step=0.07, v0=60, v1=100, dur=1.5)
    ce.run(3.0, [93, 98, 105], step=0.06, v0=90, v1=100, dur=2.0)
    for p_ in (vt, bl, ce):
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]

    s.set_macro('all', [(0, 1.0), (0.4, 0.92), (0.75, 1.0), (0.9, 0.86), (1.0, 0.96)])
    s.notes['form'] = ('0.0 s impact (taiko, bass drum, timpani, brass, choir shout, crash on open fifths D-A); sub drop D3->D1 during the first 0.7 s; shimmer (tremolo violins, bells, celesta) '
                       'from 0.25 s; 0.75 s second shout; 1.0-1.5 s accelerating taiko + timpani roll to the last accent, choir fifth rings out')
    s.notes['development'] = 'single gesture in three stages (hit, second hit, roll + final accent); dynamics are the shape: loud hit, release into the shimmer, push to a bigger last accent'
    return s

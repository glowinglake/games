"""Shu motif, 8 bars, G ionian, 84 bpm, one-shot (the benevolent kingdom: a singing line that climbs a fourth and then a sixth, pentatonic).
Form: call (0-1) erhu A1 | answer (2-3) dizi A2 over an erhu counter-line, a brass answer (the cell in diminution) at the end of bar 3 |
song (4-7) the B phrase: erhu + violins, trumpet and horns join for the rise to G5, closing on G with a ritardando."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

SH = motifs.SHU
CRASH = 49          # kit_power crash cymbal


def build():
    s = Score('motif_shu', 'G ionian', 84, title='Shu motif (the singing line)', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'shu', 1, False, 5.0, 'hall', -9.0
    s.section('call', 2); s.section('answer', 2); s.section('song', 4)
    sc3, sc4, sc5 = Scale('G', 'ionian', 3), Scale('G', 'ionian', 4), Scale('G', 'ionian', 5)
    s.allowed_pcs = sc4.pcs()
    h = s.harmony
    h.add(0, ['G', [(0, 'Em7'), (2, 'Cmaj7')],                                        # A1: G | Em7 Cmaj7
              [(0, 'G'), (2, 'Em')], [(0, 'D'), (2, 'Dsus4')],                        # A2 and the half close on D
              [(0, 'G'), (2, 'Em')], [(0, 'Em7'), (2, 'G/B')], [(0, 'C'), (2, 'G')], [(0, 'D'), (1, 'G/B'), (2, 'G')]])
    s.tempo.ramp(s.at(3, 2), s.at(4), 84, 88)
    s.tempo.ramp(s.at(7), s.at(8), 88, 62)

    # ---- the tune ------------------------------------------------------------------------------
    er = s.part('lead_erhu', 'erhu')
    er.line(s.at(0), sc4.mn('5,/1 ~1/1.5 ~2/.5 ~3/1 5/2 ~3/1 ~2/1'), vel=84)         # A1: D4 G4 A4 B4 | D5 B4 A4
    er.line(s.at(2), sc4.mn('1/4 7,/2 5,/2'), vel=74)                                 # counter-line under the dizi
    er.line(s.at(4), sc4.mn('3/1 ~5/1 ~6/1.5 ~5/.5  3/1 ~2/1 ~3/2  5/1 ~6/1 ~1\'/1.5 ~6/.5  ~5/1 ~3/1 1/2'), vel=92)    # B phrase (closes on G)
    er.auto_vib(1.5, 74)
    dz = s.part('lead_dizi', 'dizi')
    dz.line(s.at(2), sc5.mn('3/1.5 2/.5 1/1 6,/1 5,t/4'), vel=86)                     # A2: B5 A5 G5 E5 D5 (trill on the half close)
    dz.line(s.at(7), 'D6/1 B5/1 G5t/2', vel=84)                                       # last bar: the dizi flies above the closing G
    # brass answer: the Shu cell in diminution, horns + trumpet, at the end of the half close
    ba = s.part('lead_horn_answer', 'horn')
    ba.line(s.at(3, 2), sc3.mn('5,/.5 1/.75 2/.25 3/.5'), vel=104)
    ta = s.part('lead_trumpet_answer', 'trumpet')
    ta.line(s.at(3, 2), sc4.mn('5,/.5 1/.75 2/.25 3/.5'), vel=106)
    # B phrase in the violins (an octave above the erhu), trumpet + horns for the rise
    v1 = s.part('lead_vn1', 'vn1')
    v1.line(s.at(4), sc5.mn('3/1 5/1 6/1.5 5/.5  3/1 2/1 3/2  5/1 6/1 1\'/1.5 6/.5  5/1 3/1 1/2'), vel=82)
    v1.dyn([(s.at(4), 70), (s.at(6), 105), (s.at(8), 95)])
    tp = s.part('lead_trumpet', 'trumpet')
    tp.line(s.at(6), sc4.mn('5/1 6/1 1\'/1.5 6/.5  5/1 3/1 1/2'), vel=100)
    hn = s.part('horn_third', 'horn')
    hn.harmonize(tp, h, below=True, lo_gap=3, hi_gap=9, vel_delta=-8)
    hs = s.part('lead_horn_solo', 'horn_solo')
    hs.line(s.at(0), sc3.mn('1/2 5,/2 6,/2 1/2'), vel=60)                              # a quiet horn line under A1
    hs.dyn([(s.at(0), 60), (s.at(2), 80)])
    # cello counter-line against the B phrase (contrary motion, different rhythm)
    cv = s.part('counter_vc', 'vc')
    cv.line(s.at(4), sc3.mn('5/1.5 3/.5 1/1 3/1  1/2 6,/1 5,/1  6,/1.5 1/.5 1/1 5/1  5/1 3/1 1\'/2'), vel=74)

    # ---- the bed -------------------------------------------------------------------------------
    pad = s.part('pad_strings', 'str_ens')
    prev = None
    for t0, t1, ch in h.seg:
        prev = pad.pad(t0, t1 - t0, ch, 48, 68, 4, vel=60, prev=prev)
    pad.dyn([(s.at(0), 55), (s.at(3), 85), (s.at(4), 80), (s.at(7), 112), (s.at(8), 95)])
    cp = s.part('choir_ooh', 'choir_ooh')
    for t0, t1, c in h.span(s.at(4), s.at(8)):
        cp.pad(t0, t1 - t0, c, 55, 74, 3, vel=62)
    cp.dyn([(s.at(4), 60), (s.at(7), 100), (s.at(8), 80)])
    hp = s.part('harp', 'harp')
    for t0, t1, c in h.span(s.at(0), s.at(8)):
        hp.arp(t0, t1, c, 47, 86, rate=0.5, vel=52, pattern='updown')
    gz = s.part('guzheng', 'guzheng')
    gz.run(s.at(1, 3), Scale('G', 'gong', 3).run(3, 12), step=0.11, v0=50, v1=84, dur=0.6)
    gz.run(s.at(5, 3), Scale('G', 'gong', 3).run(3, 14), step=0.1, v0=50, v1=92, dur=0.6)
    cb = s.part('cb_bass', 'cb', gain=6.0)
    for t0, t1, c in h.seg:
        cb.add(t0, min(t1 - t0, 3.5), c.root_in(28, 43)[0], 80)
    cb.add(s.at(7, 2), 6.0, 31, 90)
    sub = s.part('sub_bass', 'bass_syn', gain=6.0)
    for t0, t1, c in h.seg:
        sub.add(t0, t1 - t0 - 0.05, c.root_in(24, 35)[0], 66)
    sub.add(s.at(7, 2), 5.0, 31, 80)
    tk = s.part('taiko_low', 'taiko', gain=4.0)
    for b_ in range(2, 4):
        tk.hits(s.at(b_), 'X.......x.......', 43, vel=64)
    for b_ in range(4, 7):
        tk.hits(s.at(b_), 'X.....x.X...x.o.', 43, vel=86)
    tk.hits(s.at(7), 'X.....x.X.......', 43, vel=96)
    tk.add(s.at(7, 2), 5.0, 31, 112)
    tm = s.part('timp', 'timp', gain=3.0)
    tm.roll(s.at(3, 2), s.at(4), 38, 40, 96, 0.125)
    tm.roll(s.at(6, 2), s.at(7), 31, 50, 108, 0.125)
    tm.add(s.at(7, 2), 5.0, 31, 108)
    kit = s.part('kit_power', 'kit_power')
    kit.add(s.at(4), 3, CRASH, 74)
    kit.add(s.at(7, 2), 5, CRASH, 100)
    # final G major chord, held through the ritardando
    fin = s.part('final_strings', 'str_ens')
    for p_ in (43, 55, 62, 67, 71, 74):
        fin.add(s.at(7, 2), 5.0, p_, 98)
    fb = s.part('final_horns', 'horn2')
    for p_ in (43, 55, 62, 67):
        fb.add(s.at(7, 2), 5.0, p_, 96)
    bl = s.part('bells', 'bells')
    for p_ in (79, 86):
        bl.add(s.at(7, 2), 4.0, p_, 60)

    for p_ in (hp, gz, pad, bl):                                   # dull samples: private high shelf on this track's copy of the patch
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]
    s.set_macro('all', [(0, 0.74), (2, 0.80), (3.5, 0.90), (4, 0.84), (6, 0.98), (7.5, 1.0), (8, 0.9)])
    s.notes['form'] = ('call bars 1-2 (erhu A1, quiet horn line, harp); answer bars 3-4 (dizi A2 over an erhu counter-line, half close on D, brass answer = the cell in '
                       'diminution on horns + trumpet at bar 4 beat 3); song bars 5-8 (phrase B: erhu + violins, cello counter-line in contrary motion, trumpet + horn thirds join at bar 7, '
                       'closes on G with a ritardando and a held G major chord)')
    s.notes['development'] = ('A1 -> A2 (inversion of direction: rising becomes falling) -> B; the rising cell returns in diminution as a brass call; B is restated in a higher '
                              'octave and orchestration (erhu -> violins + trumpet); harmony G Em7 Cmaj7 | G Em D Dsus4 | G Em7 G/B C G D G/B G')
    return s

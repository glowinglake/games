"""Victory jingle, D major, 120 bpm, 12 bars (~25 s) one-shot. Original; quotes all three kingdom motifs from motifs.py.
Form: fanfare (0-3) Wei cell calls, Shu cell answers | song (4-7) Shu theme, horn + erhu, soft | triumph (8-11) Shu theme in full brass
against the Wei cell in the trombone and the Wu ripple in the dizi, then a broad cadence and a long final D major chord."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

WE, SH, WU = motifs.WEI, motifs.SHU, motifs.WU
CRASH, CRASH2 = 49, 57          # kit_power crash cymbals (kit_orch 49 is a timpani note, not a cymbal)


def build():
    s = Score('victory', 'D ionian', 120, title='Victory fanfare', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, False, 3.5, 'hall', -8.0
    s.section('fanfare', 4); s.section('song', 4); s.section('triumph', 4)
    sc3, sc4, sc5 = Scale('D', 'ionian', 3), Scale('D', 'ionian', 4), Scale('D', 'ionian', 5)
    s.allowed_pcs = sc4.pcs()
    h = s.harmony
    h.add(0, [[(0, 'D'), (2, 'G/D')], [(0, 'G'), (3, 'D/F#')], 'Em7', [(0, 'A'), (2, 'A7')],          # fanfare
              'D', [(0, 'D'), (2, 'Bm7')], [(0, 'Bm7'), (2, 'G/B')], [(0, 'A'), (2, 'A7')],               # song
              [(0, 'D'), (2, 'G'), (3, 'D/F#')], [(0, 'D'), (2, 'Bm7')], [(0, 'G'), (2, 'A')], 'D'])       # triumph
    # tempo: a broad ritardando through the cadence, the last chord is held
    s.tempo.ramp(s.at(10), s.at(11), 120, 100)
    s.tempo.ramp(s.at(11, 1.5), s.at(12), 100, 66)

    # ================= fanfare: Wei cell calls (trumpet + horns), Shu cell answers one step up ===============
    tp = s.part('lead_trumpet', 'trumpet')
    tp.line(s.at(0), sc5.mn(WE['A1']), vel=104)                                  # D5 D5 G5 G5 A5 | B5 A5 G5 F#5
    tp.line(s.at(2), 'B4/1 E5/1.5 F#5/.5 G5/1 E5/1 A5/1 C#6/2', vel=108)         # Shu cell on E (rising fourth + climb), then up the A triad
    hn = s.part('lead_horn', 'horn')
    hn.line(s.at(0), sc4.mn(WE['A1']), vel=96)
    hn.line(s.at(2), 'B3/1 E4/1.5 F#4/.5 G4/1 E4/1 A4/1 C#5/2', vel=100)
    br = s.part('brass_stabs', 'brass')
    prev = None
    for t0, t1, ch in h.span(s.at(0), s.at(4)):
        prev = br.pad(t0, min(t1 - t0, 1.5), ch, 48, 72, 4, vel=92, prev=prev)
    vt = s.part('vn_trem', 'vn_trem')
    prev = None
    for t0, t1, ch in h.span(s.at(0), s.at(4)):
        prev = vt.pad(t0, t1 - t0, ch, 66, 90, 3, vel=70, prev=prev)
    vt.dyn([(s.at(0), 70), (s.at(3), 118)])
    vf = s.part('vn_run', 'vn1_fast')                                              # ascending D major run into the song
    vf.run(s.at(3, 2), sc4.run(0, 8), step=0.2, v0=60, v1=104, dur=0.3)
    tm = s.part('timp', 'timp', gain=4.0)
    for t0, t1, ch in h.span(s.at(0), s.at(3)):
        tm.add(t0, 0.9, ch.root_in(33, 45)[0], 100)
    tm.roll(s.at(3, 0), s.at(4), 33, 46, 108, 0.125)
    tk = s.part('taiko_low', 'taiko', gain=5.0)
    tk.hits(s.at(0), 'X.....x.X...x.o.', 38, vel=100)
    tk.hits(s.at(1), 'X.....x.X...x.o.', 38, vel=100)
    tk.hits(s.at(2), 'X..x..x.X.x.xoxo', 38, vel=100)
    tg = s.part('tanggu', 'tanggu')
    tg.hits(s.at(2), '..x.o.x...x.o.x.', 62, vel=72)
    tg.hits(s.at(3), 'x.xox.xox.xoxxxx', 62, vel=76)

    # ================= song: Shu theme, horn solo + erhu; strings, choir ooh, harp, cello counterline =========
    hs = s.part('lead_horn_solo', 'horn_solo')
    hs.line(s.at(4), sc4.mn(SH['A1']), vel=82)
    hs.line(s.at(6), sc4.mn(SH['A2']), vel=86)
    er = s.part('lead_erhu', 'erhu')
    er.line(s.at(4), sc5.mn('5,/1 ~1/1.5 ~2/.5 ~3/1 5/2 ~3/1 ~2/1'), vel=88)       # A1 an octave above the horn, with slides
    er.line(s.at(6), sc5.mn('~3/1.5 ~2/.5 ~1/1 ~6,/1 5,/4'), vel=92)
    er.auto_vib(1.5, 72)
    vn = s.part('lead_vn1', 'vn1')
    vn.line(s.at(6), sc5.mn(SH['A2']), vel=70)                                      # violins join the erhu for the half close
    cv = s.part('counter_vc', 'vc', gain=3.0)
    cv.line(s.at(4), 'D3/1.5 E3/.5 F#3/1 A3/1 B3/2 A3/1 F#3/1 D3/1.5 E3/.5 F#3/1 G3/1 C#4/2 A3/1 E3/1', vel=72)
    pd = s.part('pad_strings', 'str_ens')
    prev = None
    for t0, t1, ch in h.seg:
        prev = pd.pad(t0, t1 - t0, ch, 48, 74, 4, vel=62, prev=prev)
    pd.dyn([(s.at(0), 55), (s.at(3), 85), (s.at(4), 75), (s.at(7), 95), (s.at(8), 110), (s.at(12), 100)])
    co = s.part('choir_ooh', 'choir_ooh')
    for t0, t1, ch in h.span(s.at(4), s.at(8)):
        co.pad(t0, t1 - t0, ch, 55, 76, 3, vel=62)
    co.dyn([(s.at(4), 70), (s.at(7), 105), (s.at(8), 60)])
    hp = s.part('harp', 'harp')
    for t0, t1, ch in h.span(s.at(4), s.at(8)):
        hp.arp(t0, t1, ch, 50, 88, rate=0.5, vel=56)
    cb = s.part('cb_bass', 'cb', gain=8.0)
    for t0, t1, ch in h.seg:
        cb.add(t0, min(t1 - t0, 3.8), ch.root_in(28, 48)[0], 84 if s.at(4) <= t0 < s.at(8) else 96)
    tk.hits(s.at(4), 'X.......x.....o.', 38, vel=62)
    tk.hits(s.at(5), 'X.......x.....o.', 38, vel=62)
    tk.hits(s.at(6), 'X.......x...x.o.', 38, vel=70)
    tk.hits(s.at(7), 'X...x...X.x.xoxo', 38, vel=82)
    tm.roll(s.at(7, 2), s.at(8), 33, 40, 100, 0.125)
    gz = s.part('guzheng', 'guzheng')
    gz.run(s.at(7, 2), Scale('D', 'gong', 3).run(5, 15), step=0.125, v0=55, v1=100, dur=0.7)    # glissando up two octaves into the triumph
    fl = s.part('lead_flute', 'flute')
    fl.line(s.at(7, 3), 'A5/.25 B5/.25 C#6/.25 D6/.25', vel=80)

    # ================= triumph: Shu A1 in full brass + violins, Wei cell below, Wu ripple above, cadence, final chord =========
    tp.line(s.at(8), sc5.mn(SH['A1']), vel=110)
    tp.line(s.at(10), 'B5/1.5 A5/.5 G5/1 A5/1 D6/4', vel=112)
    v1 = s.part('lead_vn1_b', 'vn1')
    v1.line(s.at(8), sc5.mn(SH['A1']), vel=100)
    v1.line(s.at(10), 'B5/1.5 A5/.5 G5/1 A5/1 D6/4', vel=104)
    v2 = s.part('vn2_third', 'vn2')
    v2.harmonize(v1, h, below=True, lo_gap=3, hi_gap=5, vel_delta=-8)
    hb = s.part('horn_sixth', 'horn', gain=2.0)
    hb.harmonize(tp, h, below=True, lo_gap=5, hi_gap=9, vel_delta=-6, t0=s.at(8))
    tb = s.part('counter_trombone', 'trombone', gain=2.0)
    tb.line(s.at(8), sc3.mn(WE['A1']), vel=100)                                     # Wei cell in the bass of the Shu theme
    tb.line(s.at(10), 'G3/2 A3/2 D3/5', vel=106)
    dz = s.part('counter_dizi', 'dizi')
    dz.line(s.at(8), sc5.mn('5/.5 6/.5 5/.5 3/.5 5/.5 6/.5 5/.5 3/.5 6/.5 5/.5 3/.5 2/.5 3/.5 5/.5 3/.5 2/.5'), vel=84)    # Wu ripple
    dz.line(s.at(10), 'B5/1 A5/1 G5/1 A5/1 D6t/4', vel=90)
    # chorus of voices, held through the final chord
    ch = s.part('choir', 'choir')
    for t0, t1, c in h.span(s.at(8), s.at(11)):
        ch.pad(t0, t1 - t0, c, 52, 79, 4, vel=86)
    ch.pad(s.at(11), 5.5, Chord('D'), 50, 81, 5, vel=96)
    ch.dyn([(s.at(8), 80), (s.at(11), 118), (s.at(12), 100)])
    ft = s.part('final_brass', 'brass')
    for p_ in (38, 45, 50, 57, 62, 66, 69):
        ft.add(s.at(11), 5.5, p_, 108)
    ft2 = s.part('final_horns', 'horn2')
    for p_ in (50, 57, 62, 66, 74):
        ft2.add(s.at(11), 5.5, p_, 100)
    fs = s.part('final_strings', 'str_ens')
    for p_ in (50, 57, 62, 66, 69, 74):
        fs.add(s.at(11), 5.5, p_, 96)
    tu = s.part('tuba_bass', 'tuba', gain=8.0)
    for t0, t1, c in h.span(s.at(0), s.at(4)) + h.span(s.at(8), s.at(11)):
        tu.add(t0, min(t1 - t0, 1.9), c.root_in(28, 46)[0], 96)
    tu.add(s.at(11), 5.0, 38, 108)
    bl = s.part('bells', 'bells')
    for p_ in (74, 81, 86):
        bl.add(s.at(11), 5.0, p_, 78)
    for p_ in (69, 74):
        bl.add(s.at(8), 2.0, p_, 70)
    hp.run(s.at(10, 3), Scale('D', 'gong', 3).run(0, 10), step=0.09, v0=50, v1=96, dur=0.6)
    tk.hits(s.at(8), 'X..xX..xX..xX.xx', 38, vel=104)
    tk.hits(s.at(9), 'X..xX..xX.x.xxxx', 38, vel=104)
    tk.hits(s.at(10), 'X..xX..xX.x.X.X.', 38, vel=110)
    tk.add(s.at(11), 5.0, 38, 125)
    tg.hits(s.at(8), 'x.xox.xox.xoxxxo', 62, vel=84)
    tg.hits(s.at(9), 'x.xox.xox.xoxxxx', 62, vel=88)
    tm.roll(s.at(10, 2), s.at(11), 38, 70, 112, 0.125)
    tm.add(s.at(11), 4.0, 38, 120)
    bd = s.part('cbd', 'cbd', gain=3.0)                                              # bass drum: weight at 50-80 Hz
    for b_ in (0, 1, 2, 3, 8, 9, 10):
        bd.add(s.at(b_), 1.0, 38, 104); bd.add(s.at(b_, 2), 1.0, 38, 92)
    for b_ in (4, 6):
        bd.add(s.at(b_), 1.0, 38, 70)
    bd.add(s.at(11), 4.0, 38, 120)
    sub = s.part('sub_bass', 'bass_syn', gain=2.0)                                   # sub layer: roots at 45-80 Hz
    for t0, t1, c in h.seg:
        sub.add(t0, t1 - t0 - 0.05, c.root_in(31, 43)[0], 80)
    sub.add(s.at(11), 5.0, 38, 100)
    kit = s.part('kit_power', 'kit_power')
    kit.add(s.at(0), 3, CRASH, 100)
    kit.add(s.at(4), 3, CRASH, 62)
    kit.add(s.at(8), 3, CRASH, 112)
    kit.add(s.at(10), 1.5, CRASH2, 104)
    kit.add(s.at(11), 5, CRASH, 120)
    oh = s.part('orch_hit', 'orch_hit')
    for p_ in (50, 57, 62, 66):
        oh.add(s.at(0), 0.6, p_, 112)
    for p_ in (50, 57, 62, 66, 69):
        oh.add(s.at(8), 0.6, p_, 112)

    s.set_macro('all', [(0, 0.84), (2, 0.92), (3.5, 0.97), (4, 0.74), (6, 0.80), (7.5, 0.92), (8, 1.0), (10, 1.0), (11, 0.97), (12, 0.90)])
    s.notes['form'] = ('fanfare bars 1-4 (Wei cell call in trumpet + horns, Shu cell answer a step up, run into the song); '
                       'song bars 5-8 (Shu A1/A2 horn solo + erhu, violins join at 7, cello counterline, harp arps, guzheng gliss into 9); '
                       'triumph bars 9-12 (Shu A1 in trumpet + violins + horn sixths, Wei A1 in the trombone, Wu ripple in the dizi, '
                       'broad cadence G-A-D, final D major chord held with ritardando)')
    s.notes['development'] = ('Wei A1 as fanfare (bars 1-2) and again in the bass (bars 9-10); Shu cell sequenced up a step (bar 3), '
                              'Shu A1/A2 sung quietly then stated in full brass an octave higher (bars 9-10); Wu cell as a countering ripple (bars 9-10); '
                              'dynamics: fanfare f, song p, triumph ff; harmony D G Em7 A | D Bm G A | D G6 Bm7 G A D')
    return s

"""Wu motif, 8 bars, A mixolydian, 104 bpm, one-shot (the southern kingdom: rippling turn figure around 5-6-5-3 and a syncopated answer, like waves).
Form: call (0-1) guzheng plays A1 over off-beat pipa stabs | answer (2-3) dizi plays A2, pipa tremolo, koto arpeggios, a pentatonic glissando into bar 5 |
song (4-7) the B phrase in the violins (an octave and a tenth in range) doubled by the pipa an octave lower, syncopated bass and drums, closes on A with a ritardando."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *
import motifs

WU = motifs.WU
CRASH = 49          # kit_power crash cymbal


def build():
    s = Score('motif_wu', 'A mixolydian', 104, title='Wu motif (the ripple)', mode='mixolydian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = 'wu', 1, False, 4.5, 'hall', -9.0
    s.section('call', 2); s.section('answer', 2); s.section('song', 4)
    sc3, sc4 = Scale('A', 'mixolydian', 3), Scale('A', 'mixolydian', 4)
    s.allowed_pcs = sc4.pcs()
    h = s.harmony
    h.add(0, [[(0, 'A'), (2, 'Bm7')], [(0, 'A'), (2, 'F#m')],                         # A1
              [(0, 'A'), (2, 'Dmaj7')], [(0, 'A'), (2, 'G')],                         # A2 (the flat seventh colour of mixolydian)
              'A', 'Bm7', [(0, 'A'), (3, 'F#m')], 'Aadd9'])                           # B
    s.tempo.ramp(s.at(3, 2), s.at(4), 104, 108)
    s.tempo.ramp(s.at(7), s.at(8), 108, 80)

    # ---- the tune --------------------------------------------------------------------------------------
    gz = s.part('lead_guzheng', 'guzheng')
    gz.line(s.at(0), sc4.mn(WU['A1']), vel=88)                                        # E5 F#5 E5 C#5 B4 C#5 | B4 C#5 B4 A4 F#4
    dz = s.part('lead_dizi', 'dizi')
    dz.line(s.at(2), sc4.mn(WU['A2']), vel=88)                                        # A4 B4 C#5 E5 F#5 E5 | C#5 B4 A4 B4
    dz.line(s.at(6), 'A5/.5 B5/.5 C#6/.5 E6/.5 C#6/1 A5t/2', vel=78)                  # a rippling flourish over the close
    v1 = s.part('lead_vn1', 'vn1')
    v1.line(s.at(4), sc4.mn(WU['B']), vel=96)                                         # B phrase, E6 down to A4
    v1.dyn([(s.at(4), 80), (s.at(6), 108), (s.at(8), 100)])
    pp = s.part('pipa_double', 'pipa', gain=2.0)
    pp.line(s.at(4), sc3.mn('5\'/1 5\'%/.5 6/.5 5/1 3/1  2/.5 3/.5 5/.5 3/.5 2%/2  1/.5 2/.5 3/1 2/.5 1/.5 6,/1  1%/4'), vel=84)     # B an octave lower, tremolo on the long notes
    # the second voice: koto arpeggios from bar 3, a counter-line in the violas (contrary motion to the violins)
    ga = s.part('guzheng_arp', 'guzheng2')
    for t0, t1, c in h.span(s.at(2), s.at(8)):
        ga.arp(t0, t1, c, 55, 83, rate=0.5, vel=52, pattern='updown')
    va = s.part('counter_va', 'va')
    va.line(s.at(4), sc3.mn('1/2 3/2  6/2 2/2  3/1.5 1/.5 5/1 6/1  1/4'), vel=72)

    # ---- syncopated bed ----------------------------------------------------------------------------------
    pip = s.part('pipa_stabs', 'pipa')
    for b in range(0, 4):
        for off, v in ((0.5, 74), (1.5, 62), (2.5, 76), (3.5, 66)):
            t = s.at(b, off)
            c = h.at(t)
            for p_ in voicing(c, 3, 55, 76):
                pip.add(t, 0.4, p_, v)
    pad = s.part('pad_strings', 'str_ens')
    prev = None
    for t0, t1, ch in h.seg:
        prev = pad.pad(t0, t1 - t0, ch, 48, 70, 4, vel=58, prev=prev)
    pad.dyn([(s.at(0), 50), (s.at(3), 80), (s.at(4), 85), (s.at(7), 110), (s.at(8), 95)])
    hn = s.part('horn_pad', 'horn')
    for t0, t1, ch in h.span(s.at(4), s.at(8)):
        hn.pad(t0, t1 - t0, ch, 50, 69, 3, vel=70)
    hn.dyn([(s.at(4), 60), (s.at(7), 100), (s.at(8), 80)])
    cp = s.part('choir_ooh', 'choir_ooh')
    for t0, t1, ch in h.span(s.at(4), s.at(8)):
        cp.pad(t0, t1 - t0, ch, 57, 74, 3, vel=58)
    cp.dyn([(s.at(4), 50), (s.at(7), 95), (s.at(8), 70)])
    hp = s.part('harp', 'harp')
    for t0, t1, c in h.span(s.at(0), s.at(2)):
        hp.arp(t0, t1, c, 52, 88, rate=0.5, vel=46, pattern='updown')
    # Wu bass pattern (motifs.WU['bass']) every bar, then the held root
    bs = s.part('bass_pizz', 'cb_pizz', gain=7.0)
    for b in range(0, 7):
        bs.line(s.at(b), sc3.mn(WU['bass']), vel=84)
    bs.add(s.at(7), 1.9, 45, 84)
    bs.add(s.at(7, 2), 5.0, 33, 90)
    cba = s.part('cb_arco', 'cb', gain=6.0)
    for t0, t1, c in h.seg:
        cba.add(t0, t1 - t0 + 0.05, c.root_in(28, 43)[0], 60)
    sub = s.part('sub_bass', 'bass_syn', gain=6.0)
    for t0, t1, c in h.seg:
        sub.add(t0, t1 - t0 - 0.05, c.root_in(24, 36)[0], 66)
    # drums: syncopated taiko + tanggu, woodblock off-beats; a roll and crash into the song
    tk = s.part('taiko_low', 'taiko', gain=4.0)
    for b in range(0, 4):
        tk.hits(s.at(b), 'X.......x..x....', 45, vel=66 + 4 * b)
    for b in range(4, 7):
        tk.hits(s.at(b), 'X..x..x.X..x.x..', 45, vel=92)
    tk.hits(s.at(7), 'X..x..x.', 45, vel=96)
    tk.add(s.at(7, 2), 5.0, 33, 112)
    tg = s.part('tanggu', 'tanggu')
    for b in range(2, 4):
        tg.hits(s.at(b), '..x..o.x..o...x.', 62, vel=62)
    for b in range(4, 7):
        tg.hits(s.at(b), 'x.o.x..ox.o.x.xo', 62, vel=76)
    wb = s.part('woodblock', 'woodblock')
    for b in range(0, 7):
        wb.hits(s.at(b), '..x...x...x...x.', 72, vel=44)
    tm = s.part('timp', 'timp', gain=3.0)
    tm.roll(s.at(3, 2), s.at(4), 45, 40, 96, 0.125)
    tm.roll(s.at(6, 2), s.at(7), 33, 50, 108, 0.125)
    tm.add(s.at(7, 2), 5.0, 33, 104)
    kit = s.part('kit_power', 'kit_power')
    kit.add(s.at(4), 3, CRASH, 76)
    kit.add(s.at(7, 2), 5, CRASH, 96)
    gl = s.part('guzheng_gliss', 'guzheng')
    gl.run(s.at(3, 2), Scale('A', 'gong', 3).run(2, 13), step=0.09, v0=50, v1=92, dur=0.6)      # pentatonic glissando into the song
    gl.run(s.at(7, 1.5), Scale('A', 'gong', 4).run(0, 7), step=0.12, v0=60, v1=88, dur=0.9)
    fin = s.part('final_strings', 'str_ens')
    for p_ in (45, 57, 64, 69, 73, 76):
        fin.add(s.at(7, 2), 5.0, p_, 96)
    bl = s.part('bells', 'bells')
    for p_ in (81, 88):
        bl.add(s.at(7, 2), 4.0, p_, 58)
    for p_ in (gl, hp, pad, bl, ga):
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]

    s.set_macro('all', [(0, 0.72), (2, 0.82), (3.5, 0.90), (4, 0.88), (6, 1.0), (7.5, 1.0), (8, 0.92)])
    s.notes['form'] = ('call bars 1-2 (guzheng A1 over off-beat pipa stabs, harp); answer bars 3-4 (dizi A2, koto arpeggios, pipa stabs, pentatonic glissando at bar 4 beat 3 into the song); '
                       'song bars 5-8 (B phrase in violins E6->A4, pipa doubling an octave lower with tremolo, viola counter-line, Wu bass pattern, syncopated taiko + tanggu, '
                       'dizi flourish at bar 7, final A add9 chord with ritardando)')
    s.notes['development'] = ('A1 (rising ripple) -> A2 (the answer climbs then falls) -> B (wide descending phrase from E6, the cell inverted in the viola line); '
                              'instrument rotation guzheng -> dizi -> violins + pipa; syncopation from the 16th-note taiko/tanggu grid and the WU bass cell; '
                              'harmony A Bm7 | A F#m | A Dmaj7 | A G (bVII, mixolydian) | A Bm7 A-F#m Aadd9')
    return s

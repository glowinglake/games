"""Results screen, G major pentatonic (gong), 88 bpm, 32 bars (87 s) loop. Original, warm and quiet (peak expression stays low so UI sounds remain audible).
Form: intro (0-3) xiao call over guzheng + harp | A (4-11) erhu sings the tune | B (12-19) contrasting tune on the dizi, erhu descant, harp |
A' (20-27) the tune returns low in the horn + violins with an erhu descant | outro (28-31) xiao and erhu echo, the last bar leans on the dominant (F# leading tone) into bar 1."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *


# pad voicings chosen by hand: the strings and choir never double the root C or the 7th B of Cmaj7 and never sound a semitone against the
# pentatonic tune (no 4th or 7th degree in the melody); the roots live in the plucked bass.
VS = {'G': [55, 59, 62, 67], 'Em7': [52, 55, 59, 62], 'Cmaj7': [52, 55, 62, 67], 'Dsus4': [50, 57, 62, 67], 'D': [50, 57, 62, 66],
      'Dsus2': [50, 57, 62, 64], 'G/B': [59, 62, 67], 'Am7': [57, 64, 67], 'Bm7': [59, 62, 66, 69], 'D7': [50, 57, 66]}
VH = {'G': [62, 67, 71], 'Em7': [64, 67, 71], 'Cmaj7': [64, 67, 74], 'Dsus4': [62, 67, 69], 'D': [62, 66, 69], 'Dsus2': [62, 64, 69],
      'G/B': [62, 67, 71], 'Am7': [64, 67, 69], 'Bm7': [62, 66, 69, 71], 'D7': [62, 66, 69]}


def wide(name):
    return sorted(set(VS[name] + [p + 12 for p in VS[name]]))


def arp_p(part, t0, t1, ps, rate, vel, pattern='updown'):
    """arpeggio over an explicit pitch list; notes shorter than 0.9 beat (plucked sounds die away anyway)."""
    seq = sorted(ps)
    seq = seq + seq[-2:0:-1] if pattern == 'updown' else (seq[::-1] if pattern == 'down' else seq)
    t, i = t0, 0
    while t < t1 - 1e-6:
        part.add(t, min(0.85, rate * 1.6), seq[i % len(seq)], vel + (3 if i % len(seq) == 0 else 0))
        t += rate
        i += 1


def build():
    s = Score('results', 'G ionian', 88, title='Results (warm, pentatonic)', mode='ionian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, True, 5.0, 'hall', -9.0
    for nm, b in (('intro', 4), ('A', 8), ('B', 8), ('A_return', 8), ('outro', 4)):
        s.section(nm, b)
    sc3, sc4 = Scale('G', 'ionian', 3), Scale('G', 'ionian', 4)
    s.allowed_pcs = sc4.pcs()
    h = s.harmony
    h.add(0, ['G', 'Em7', 'Cmaj7', [(0, 'Dsus4'), (2, 'D')]])                                           # intro
    A_CH = ['G', 'Em7', 'Cmaj7', [(0, 'Dsus2'), (2, 'D')], 'G/B', 'Am7', [(0, 'Cmaj7'), (2, 'D')], 'G']
    h.add(4, A_CH)
    h.add(12, ['Em7', 'Bm7', 'Cmaj7', 'Am7', 'Em7', 'Bm7', [(0, 'Cmaj7'), (2, 'D')], [(0, 'Dsus4'), (2, 'D')]])
    h.add(20, A_CH)
    h.add(28, ['G', 'Em7', 'Cmaj7', [(0, 'Am7'), (2, 'D7')]])
    # a small breath at the joins of the sections
    s.tempo.ramp(s.at(11, 2), s.at(12), 88, 86); s.tempo.ramp(s.at(12), s.at(12, 2), 86, 88)
    s.tempo.ramp(s.at(27, 2), s.at(28), 88, 85); s.tempo.set(s.at(30), 85); s.tempo.ramp(s.at(31), s.at(32), 85, 88)

    # ---------------- melodies ----------------
    xi = s.part('lead_xiao', 'xiao')
    xi.line(s.at(0), sc4.mn("5/3 r/1 3/2 5/2 6/2 5/1 3/1 2/3 r/1"), vel=62)           # intro call
    xi.line(s.at(28), sc4.mn("5/2 3/2 2/1 3/1 5/2 6/3 5/1 r/4"), vel=58)               # outro echo
    xi.auto_vib(1.5, 55, delay=0.4)
    er = s.part('lead_erhu', 'erhu', gain=-1.5)
    er.line(s.at(4), sc4.mn("3/1 ~5/1.5 ~6/.5 ~5/1  3/2 ~2/1 ~1/1  2/1.5 3/.5 ~5/1 ~3/1  ~6/1.5 5/.5 3/2"), vel=70)         # tune A, phrase 1
    er.line(s.at(8), sc4.mn("~5/1.5 ~6/.5 ~5/1 ~3/1  2/1.5 3/.5 ~5/2  ~6/1 ~5/1 ~3/1 ~2/1  1/3 r/1"), vel=72)                 # phrase 2, closes on G
    # B: erhu descant of long chord tones under the dizi
    er.line(s.at(12), sc4.mn("3/4 2/2 7,/2 5/2 3/2 2/4 1/2 3/2 5/4 3/2 2/2 2/4"), vel=62)
    # A return: descant above the horn tune
    er.line(s.at(20), sc4.mn("5/2 1'/2 3'/2 1'/2 6/2 5/2 2'/2 6/2 5/2 3'/2 1'/2 6/2 5/2 3'/2 1'/2 6/2"), vel=58)
    er.line(s.at(28), sc4.mn("3/3 r/1 2/1.5 3/.5 5/2 6/2 3/2 r/2 7,/2"), vel=56)
    er.auto_vib(1.5, 68, delay=0.4)
    dz = s.part('lead_dizi', 'dizi')
    dz.line(s.at(12), sc4.mn("5/1 6/1 1'/1.5 6/.5  5/2 3/1 5/1  6/1 1'/1 6/1 5/1  3/1.5 2/.5 1/2  "
                              "5/1 6/1 1'/1 2'/1  3'/2 2'/1 1'/1  6/1.5 5/.5 3/1 5/1  5/2.5 6/.5 5/1"), vel=74)
    dz.line(s.at(26), sc4.mn("6/1 1'/1 6t/2"), vel=58)                           # small trill ornament before the outro
    hn = s.part('lead_horn', 'horn_solo')
    hn.line(s.at(20), sc3.mn("3/1 5/1.5 6/.5 5/1  3/2 2/1 1/1  2/1.5 3/.5 5/1 3/1  6/1.5 5/.5 3/2  "
                              "5/1.5 6/.5 5/1 3/1  2/1.5 3/.5 5/2  6/1 5/1 3/1 2/1  1/3 r/1"), vel=64)
    vn = s.part('lead_vn1', 'vn1')
    vn.line(s.at(20), sc4.mn("3/1 5/1.5 6/.5 5/1  3/2 2/1 1/1  2/1.5 3/.5 5/1 3/1  6/1.5 5/.5 3/2  "
                              "5/1.5 6/.5 5/1 3/1  2/1.5 3/.5 5/2  6/1 5/1 3/1 2/1  1/3 r/1"), vel=50)

    # ---------------- accompaniment ----------------
    gz = s.part('guzheng', 'guzheng', gain=-3.0)
    hp = s.part('harp', 'harp')
    segs = lambda a, b: h.span(s.at(a), s.at(b))
    for t0, t1, c in segs(0, 4):
        arp_p(gz, t0, t1, wide(c.name), 0.5, 56, 'up'); arp_p(hp, t0, t1, VS[c.name], 1.0, 52, 'up')
    for t0, t1, c in segs(4, 12):
        arp_p(gz, t0, t1, wide(c.name), 0.5, 44, 'updown')
    for t0, t1, c in segs(12, 20):                                                  # B: sparse root/fifth plucks (guzheng) + harp ripples
        r = c.root_in(43, 57)[0]
        gz.add(t0, 0.8, r, 54)
        if t1 - t0 >= 2:
            gz.add(t0 + 1.5, 0.8, r + 7, 46)
        arp_p(hp, t0, t1, wide(c.name), 0.5, 50, 'updown')
    for t0, t1, c in segs(20, 28):
        arp_p(gz, t0, t1, wide(c.name), 0.5, 46, 'updown'); arp_p(hp, t0, t1, VS[c.name], 1.0, 48, 'up')
    for t0, t1, c in segs(28, 32):
        arp_p(gz, t0, t1, wide(c.name), 0.5, 42, 'down'); arp_p(hp, t0, t1, VS[c.name], 1.0, 44, 'down')
    gz.run(s.at(3, 3), Scale('G', 'gong', 3).run(5, 14), step=0.1, v0=44, v1=70, dur=0.6)    # glissando into the first A
    gz.run(s.at(11, 3), Scale('G', 'gong', 3).run(5, 14), step=0.1, v0=44, v1=70, dur=0.6)
    gz.run(s.at(19, 3), Scale('G', 'gong', 4).run(0, 9)[::-1], step=0.1, v0=70, v1=44, dur=0.6)   # falling gliss into the return
    pad = s.part('pad_strings', 'str_ens')
    for t0, t1, c in h.seg:
        for p_ in VS[c.name]:
            pad.add(t0, t1 - t0 + 0.05, p_, 52)
    pad.dyn([(s.at(0), 62), (s.at(4), 78), (s.at(12), 95), (s.at(20), 100), (s.at(28), 85), (s.at(32), 62)])
    ch_ = s.part('choir_ooh', 'choir_ooh')
    for t0, t1, c in segs(12, 28):
        for p_ in VH[c.name]:
            ch_.add(t0, t1 - t0 + 0.05, p_, 46)
    ch_.dyn([(s.at(12), 40), (s.at(16), 85), (s.at(20), 100), (s.at(27), 85), (s.at(28), 20)])
    cb = s.part('cb_pizz', 'cb_pizz', gain=7.0)
    vc = s.part('vc_long', 'vc', gain=5.0)
    for t0, t1, c in h.seg:
        if t0 < s.at(4):
            continue
        r = c.root_in(31, 50)[0]
        cb.add(t0, 0.8, r, 64)
        if t1 - t0 >= 2:
            cb.add(t0 + 2, 0.8, r + 7, 52)
        if t0 < s.at(28):
            vc.add(t0, t1 - t0 + 0.05, r if r >= 36 else r + 12, 50)
    sub = s.part('sub_bass', 'bass_syn', gain=8.0)
    for t0, t1, c in h.seg:
        sub.add(t0, t1 - t0 - 0.05, c.root_in(24, 35)[0], 64)
    cba = s.part('cb_arco', 'cb', gain=6.0)                                         # long bowed roots under everything
    for t0, t1, c in h.seg:
        cba.add(t0, t1 - t0 + 0.05, c.root_in(28, 43)[0], 56)
    cba.dyn([(s.at(0), 70), (s.at(12), 100), (s.at(28), 90), (s.at(32), 70)])
    wb = s.part('woodblock', 'woodblock')
    for b in list(range(12, 20)) + list(range(22, 28)):
        wb.hits(s.at(b), '....x.o.....x.o.', 72, vel=34)
    hat = s.part('kit_hat', 'kit_std', gain=6.0)                                     # soft hats: the only air above 6 kHz
    for b in list(range(12, 20)) + list(range(20, 28)):
        hat.hits(s.at(b), 'x.o.x.o.x.o.x.o.', 42, vel=52 if b < 20 else 58)
        hat.hits(s.at(b), '....x.......x...', 54, vel=34)
    ce = s.part('celesta', 'celesta', gain=6.0)                                     # glints on the section joins and on the tune's long notes
    for b_, pp in ((4, (91, 86)), (12, (98, 91)), (20, (98, 91, 86)), (28, (91, 86))):
        for k, p_ in enumerate(pp):
            ce.add(s.at(b_, 0.5 * k), 1.5, p_, 44 - 4 * k)
    vb = s.part('vibes', 'vibes')
    for b_ in (4, 12, 20, 28):
        vb.add(s.at(b_), 3.0, 79, 56); vb.add(s.at(b_, 0.5), 3.0, 86, 44)
    vb.add(s.at(0), 3.0, 74, 44)

    for p_ in (gz, hp, pad, ce, vb, hat):                      # these samples are dull above 6 kHz: a private high shelf on this track's copy of the patch
        p_.inst['eq'] = list(p_.inst['eq']) + [('high', 5500, 5.0, 0.7)]
    s.set_macro('all', [(0, 0.72), (4, 0.74), (8, 0.78), (11.5, 0.76), (12, 0.84), (16, 0.90), (19.5, 0.86), (20, 0.92), (24, 0.96), (27.5, 0.88),
                        (28, 0.80), (31, 0.74), (32, 0.72)])
    s.notes['form'] = ('intro bars 1-4 (xiao call, guzheng + harp arpeggios); A bars 5-12 (erhu tune, 2 phrases, half then full close); B bars 13-20 (dizi, new contrasting tune '
                       'in Em/Bm/C/Am, erhu long-note descant, harp); A_return bars 21-28 (horn tune an octave low + violins, erhu descant, choir ooh); '
                       'outro bars 29-32 (xiao + erhu echo, last bar G -> D7 leading tone F# so bar 1 lands home)')
    s.notes['development'] = ('tune A returns with new orchestration (erhu -> horn + violins) and a new countermelody; B contrasts in register (G5-B5), mode colour (relative minor chords) '
                              'and rhythm; glissandi mark the joins; harmony G Em7 Cmaj7 D | G/B Am7 C-D G | Em7 Bm7 Cmaj7 Am7; peak expression kept low (macro <= 0.96)')
    return s

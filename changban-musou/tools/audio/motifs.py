"""The three kingdom motifs (original). They are written in SCALE DEGREES of a heptatonic scale, so they work in any mode and key:
    sc = Scale('D', 'aeolian', octave=4);  mel = sc.mn(motifs.WEI['A1'])
Every battle track of a Wei, Shu or Wu campaign must quote its motif at least three times, changed each time
(transposed, in another voice, inverted or fragmented, augmented, in counterpoint with the main theme, in minor or major, in the bass).
Degrees: 1..7 of the mode; "'" = octave up, "," = octave down; a 4-bar phrase is 16 beats (4/4).

WEI  (north, cold discipline, iron march): dotted fanfare cell, rising fourth, stern descending answer.  Home mode: dorian or aeolian (yu / qingyu), brass + taiko + low strings.
SHU  (west, loyalty, benevolence, hope): singing rising line that climbs by a fourth and then a sixth, pentatonic (1 2 3 5 6 only).  Home mode: ionian / gong pentatonic, erhu + dizi + strings; works in minor as lament.
WU   (south, rivers, fire, youth): rippling turn figure around 5-6-5-3 and a syncopated answer, like waves.  Home mode: mixolydian / zhi, guzheng + pipa + dizi.
"""
WEI = dict(
    cell="1/1.5 1/.5 4/1",                                                    # the 'call': long-short then a fourth up (3 beats)
    A1="1/1.5 1/.5 4/1 4/.5 5/.5 6/1.5 5/.5 4/1 3/1",                         # bars 1-2
    A2="1/1.5 1/.5 4/1 4/.5 5/.5 7/1.5 6/.5 5/2",                             # bars 3-4, half close
    B="5'/1.5 4'/.5 3'/1 2'/1 1'/1.5 7/.5 6/1 5/1 4/1.5 3/.5 2/1 3/1 1/3 r/1",  # bars 5-8, descending answer, full close
    bass="1,/1.5 1,/.5 1,/1 5,,/1",                                           # march bass bar
    mode_hint="aeolian or dorian, 76-100 bpm, brass and taiko",
)
SHU = dict(
    cell="5,/1 1/1.5 2/.5 3/1",                                               # rising fourth then climb (4 beats)
    A1="5,/1 1/1.5 2/.5 3/1 5/2 3/1 2/1",
    A2="3/1.5 2/.5 1/1 6,/1 5,/4",
    B="3/1 5/1 6/1.5 5/.5 3/1 2/1 3/2 5/1 6/1 1'/1.5 6/.5 5/3 r/1",
    bass="1,/2 5,,/2",
    mode_hint="ionian or gong, 72-96 bpm, erhu, dizi, strings, brass in the climax",
)
WU = dict(
    cell="5/.5 6/.5 5/.5 3/.5",                                               # the ripple turn (2 beats)
    A1="5/.5 6/.5 5/.5 3/.5 2/1 3/1 2/.5 3/.5 2/.5 1/.5 6,/2",
    A2="1/.5 2/.5 3/.5 5/.5 6/1 5/1 3/1.5 2/.5 1/1 2/1",
    B="5'/1 5'/.5 6/.5 5/1 3/1 2/.5 3/.5 5/.5 3/.5 2/2 1/.5 2/.5 3/1 2/.5 1/.5 6,/1 1/4",
    bass="1,/.5 r/.5 1,/.5 5,,/.5 r/.5 1,/.5 5,,/1",
    mode_hint="mixolydian or zhi, 88-112 bpm, guzheng, pipa, dizi, syncopation",
)
KINGDOM = {'wei': WEI, 'shu': SHU, 'wu': WU}

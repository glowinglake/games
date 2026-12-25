"""Defeat jingle, D minor, 60 bpm, 5 bars (~21 s + ring-out) one-shot. Original lament.
Form: toll (0) bell + drum, erhu rises A-D | sigh (1) F-E-D over Bb, cello answers | cry (2-3) erhu climbs Bb-D-G to A, then falls stepwise
A-G-F-E against a rising cello line over A7sus4 / A7 | end (4) D minor, bare fifth, erhu D, bell, xiao echo, last drum."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from musiclib import *


def build():
    s = Score('defeat', 'D aeolian', 60, title='Defeat lament', mode='aeolian')
    s.kingdom, s.layers_n, s.loop, s.tail_s, s.room, s.wet_db = '', 1, False, 3.2, 'cathedral', -8.5
    s.section('toll', 1); s.section('sigh', 1); s.section('cry', 2); s.section('end', 1)
    sc3, sc4 = Scale('D', 'aeolian', 3), Scale('D', 'aeolian', 4)
    s.allowed_pcs = sc4.pcs() | {1}                          # C# of the dominant
    h = s.harmony
    h.add(0, ['Dm', 'Bb', [(0, 'Gm7'), (2, 'Gm/D')], [(0, 'A7sus4'), (2, 'A7')], 'Dm'])
    s.tempo.ramp(s.at(3, 2), s.at(4), 60, 50)
    s.tempo.set(s.at(5), 50)

    # ---- the lament: erhu ---------------------------------------------------------------
    er = s.part('lead_erhu', 'erhu')
    er.line(s.at(0), 'r/1 A4/1.5 ~D5/1.5', vel=70)
    er.line(s.at(1), 'F5/2.25 ~E5/.75 ~D5/1', vel=80)
    er.line(s.at(2), 'Bb4/1.5 ~D5/.5 ~G5/2', vel=90)
    er.line(s.at(3), 'A5/1.5 ~G5/.5 ~F5/.75 ~E5/1.25', vel=96)
    er.line(s.at(4), '~D5/4', vel=74)
    er.auto_vib(1.0, 80, delay=0.4)
    er.dyn([(s.at(0), 70), (s.at(2), 100), (s.at(3), 120), (s.at(4), 95), (s.at(5), 55)])
    # cello answers and then rises against the falling erhu
    cs = s.part('counter_cello', 'cello_solo')
    cs.line(s.at(1), 'F3/1.5 D3/.5 Bb2/1 D3/1', vel=68)
    cs.line(s.at(2), 'G3/2 Bb3/1 D4/1', vel=76)
    cs.line(s.at(3), 'E3/1 G3/1 A3/1 C#4/1', vel=86)
    cs.line(s.at(4), 'D3/4', vel=70)
    cs.auto_vib(1.0, 60, delay=0.4)
    # xiao echoes the fall at the very end
    xi = s.part('lead_xiao', 'xiao')
    xi.line(s.at(4), 'r/1 A4/1 F4/.5 E4/.5 D4/3', vel=62)
    xi.auto_vib(1.0, 50, delay=0.3)

    # ---- the bed ------------------------------------------------------------------------
    pad = s.part('pad_strings', 'str_ens')
    prev = None
    for t0, t1, ch in h.seg:
        prev = pad.pad(t0, t1 - t0, ch, 46, 70, 4, vel=56, prev=prev)
    pad.dyn([(s.at(0), 0), (s.at(0, 3), 60), (s.at(2), 90), (s.at(3), 118), (s.at(4), 90), (s.at(5), 55)])
    vc = s.part('vc_low', 'vc')
    for t0, t1, ch in h.seg:
        vc.add(t0, t1 - t0, ch.root_in(36, 52)[0], 70)
    cb = s.part('cb_low', 'cb', gain=6.0)
    for t0, t1, ch in h.seg:
        cb.add(t0, t1 - t0 + 0.4, ch.root_in(26, 40)[0], 84)
    cb.add(s.at(4), 6.0, 26, 90)
    # men's choir: oohs from bar 1, the final chord is a bare fifth
    ch_ = s.part('choir_low', 'choir_low')
    for t0, t1, c in h.span(s.at(1), s.at(4)):
        ch_.pad(t0, t1 - t0, c, 45, 62, 3, vel=70)
    for p_ in (50, 57, 62):
        ch_.add(s.at(4), 6.0, p_, 76)
    ch_.dyn([(s.at(1), 55), (s.at(3), 118), (s.at(4), 95), (s.at(5), 60)])
    co = s.part('choir_ooh', 'choir_ooh')
    for t0, t1, c in h.span(s.at(2), s.at(4)):
        co.pad(t0, t1 - t0, c, 58, 74, 3, vel=58)
    for p_ in (62, 69, 74):
        co.add(s.at(4), 5.0, p_, 60)
    co.dyn([(s.at(2), 50), (s.at(3), 105), (s.at(4), 80), (s.at(5), 40)])
    # bell: three tolls, each one softer in attack and longer
    bl = s.part('bells', 'bells', gain=1.0)
    bl.add(s.at(0), 4.0, 62, 98); bl.add(s.at(0), 4.0, 69, 80)
    bl.add(s.at(2), 4.0, 62, 76)
    bl.add(s.at(4), 6.0, 62, 100); bl.add(s.at(4), 6.0, 69, 84)
    # drums: one big don, a slow heartbeat, a roll into the cry, one last don
    tk = s.part('taiko_low', 'taiko', gain=4.0)
    tk.add(s.at(0), 3.0, 38, 112)
    for b_, vv in ((1, 70), (2, 78), (3, 90)):
        tk.add(s.at(b_), 2.0, 38, vv); tk.add(s.at(b_, 2), 2.0, 38, vv - 10)
    tk.add(s.at(3, 3.5), 1.0, 38, 100)
    tk.add(s.at(4), 5.0, 38, 122)
    tm = s.part('timp', 'timp', gain=3.0)
    tm.roll(s.at(2, 2), s.at(3), 33, 30, 80, 0.125)
    tm.roll(s.at(3, 0), s.at(3, 3.4), 33, 60, 118, 0.125)
    tm.add(s.at(4), 5.0, 26 + 12, 110)
    # guzheng: sparse tears (a falling arpeggio before each tutti moment) and a last descending pluck
    gz = s.part('guzheng', 'guzheng')
    gz.run(s.at(0, 3), [74, 69, 65, 62], step=0.18, v0=70, v1=50, dur=0.6)
    gz.run(s.at(1, 3), [77, 72, 69, 65], step=0.18, v0=70, v1=48, dur=0.6)
    gz.run(s.at(4, 2), [81, 74, 69, 62], step=0.5, v0=64, v1=40, dur=2.0)
    sub = s.part('sub_bass', 'bass_syn', gain=2.0)
    for t0, t1, c in h.seg:
        sub.add(t0, t1 - t0 - 0.05, c.root_in(31, 43)[0], 70)
    sub.add(s.at(4), 4.5, 38, 80)

    s.set_macro('all', [(0, 0.72), (1, 0.78), (2, 0.86), (3, 0.97), (3.9, 1.0), (4, 0.88), (5, 0.62)])
    s.notes['form'] = ('toll bar 1 (bell, big drum, erhu rises A-D); sigh bar 2 (F-E-D over Bb, cello answers); cry bars 3-4 (erhu climbs Bb-D-G, then A-G-F-E '
                       'falling against the cello rising E-G-A-C#, drum roll); end bar 5 (Dm bare fifth, erhu D, bell, xiao echo, last drum)')
    s.notes['development'] = ('opening rise A-D is answered by an inverted, falling A-G-F-E-D arch at the end; contrary motion erhu vs cello in bar 4; '
                              'harmony Dm Bb Gm7 A7sus4-A7 Dm; dynamics climb to a cry in bar 4 and fall away to a bare fifth')
    return s

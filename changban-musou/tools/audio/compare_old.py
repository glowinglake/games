"""Old (code-synthesized) sounds vs the new set. The old ones are dumped by a one-off Godot script to /tmp/old_sfx/<key>_<v>.wav.
   run.sh compare_old.py   -> table. The old SFX bus added +5 dB (and the compressor +3 dB make-up); the new bus adds +2 dB trim and +2 dB make-up,
   so 'through the bus' columns add those."""
import json, os, sys
import numpy as np
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sfx as B
from sfxlib import *

OLD = '/tmp/old_sfx'
PAIRS = [('hit', 'hit_flesh_mid'), ('hit', 'hit_armor_mid'), ('hit_heavy', 'hit_armor_heavy'), ('hit_heavy', 'hit_flesh_heavy'), ('clang', 'clash_light'), ('block', 'guard_block_light'),
         ('armor', 'armor_absorb'), ('boom', 'ground_slam'), ('boom', 'stomp_mid'), ('swing', 'swing_lblade_light'), ('heavy', 'swing_hblade_heavy'), ('step', 'step_dirt'),
         ('land', 'land_dirt'), ('dodge', 'dodge'), ('launch', 'launch'), ('gong', 'gong'), ('musou', 'musou_start'), ('musou_burst', 'musou_finisher_earth'), ('hurt', 'vox_m_hurt_light')]


def stats(path, bus_db):
    x, sr = sf.read(path, dtype='float64', always_2d=True)
    x = x.mean(1)
    if sr != SR:
        from scipy import signal as sg
        x = sg.resample_poly(x, SR, sr)
    a = B.analyse(x, SR, False)
    return a, bus_db


def main():
    rows = []
    for o, n in PAIRS:
        po = os.path.join(OLD, f'{o}_0.wav')
        pn = os.path.join(B.OUT, f'{n}_00.wav')
        if not (os.path.exists(po) and os.path.exists(pn)):
            continue
        ao, _ = stats(po, 5.0)
        an, _ = stats(pn, 4.0)
        rows.append((o, n, ao, an))
    print(f"{'old':12s} {'new':22s} | {'peak':>13s} | {'LUFS':>13s} | {'LUFS via bus':>14s} | {'20-120Hz %':>11s} | {'<250Hz A-wtd %':>14s} | {'attack ms':>11s} | {'dur s':>9s}")
    for o, n, a, b in rows:
        low_o = a['bandsA']['<60'] + a['bandsA']['60-250']
        low_n = b['bandsA']['<60'] + b['bandsA']['60-250']
        print(f"{o:12s} {n:22s} | {a['peak_db']:6.1f}{b['peak_db']:7.1f} | {a['lufs']:6.1f}{b['lufs']:7.1f} | {a['lufs'] + 5 + 1.5:7.1f}{b['lufs'] + 4:7.1f} | {a['low_pct']:5.0f}{b['low_pct']:6.0f} | {low_o:7.0f}{low_n:7.0f} | {a['attack_ms']:5.1f}{b['attack_ms']:6.1f} | {a['dur']:4.2f}{b['dur']:5.2f}")


if __name__ == '__main__':
    main()

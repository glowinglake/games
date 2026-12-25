"""Refreshes the exact fields (samples, sr, dur, loop_start, loop_end) and the measured loudness of every entry of music/manifest.json from the delivered OGG files.
   run.sh finalize_manifest.py        (build_music.py does the same for a track it builds)"""
import json, os, sys
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
import mixer as MX, tracks as TR, analyze as AN
from build_music import OUT_MUSIC, MANIFEST

man = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
for tid, (use, layers, loop) in TR.TRACKS.items():
    lay = ['calm', 'int'] if layers == 2 else ['both']
    e = man.get(tid, {})
    fr, lufs, tp = {}, {}, {}
    for l in lay:
        p = os.path.join(OUT_MUSIC, f'{tid}_{l}.ogg' if l != 'both' else f'{tid}.ogg')
        x, sr = sf.read(p, dtype='float64', always_2d=True)
        fr[l] = len(x)
        lufs[l] = round(float(pyln.Meter(sr).integrated_loudness(x)), 2)
        tp[l] = round(float(20 * np.log10(MX.true_peak(x))), 2)
    n = max(fr.values())
    e.update({'layers': lay, 'loop': loop, 'samples': fr, 'sr': sr, 'dur': round(n / sr, 4), 'loop_start': 0.0, 'loop_end': round(n / sr, 6) if loop else 0.0,
              'lufs': lufs, 'true_peak': tp, 'use': use})
    man[tid] = e
json.dump(man, open(MANIFEST, 'w'), indent=1, sort_keys=True)
print('manifest refreshed:', len(man), 'tracks')

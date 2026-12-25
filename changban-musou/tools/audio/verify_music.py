"""Independent check of every delivered music file: decode the OGG with libsndfile and ffmpeg, compare layers, loudness, peaks.
   run.sh verify_music.py [ids...]"""
import json, os, subprocess, sys
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
import mixer as MX, tracks as TR, analyze as AN

OUT = os.path.join(os.path.dirname(MX.HERE), '..', 'next', 'game', 'assets', 'audio', 'music')
OUT = os.path.abspath(os.path.join(MX.HERE, '..', '..', 'next', 'game', 'assets', 'audio', 'music'))


def main(ids):
    rows, bad = [], []
    for tid, (use, layers, loop) in TR.TRACKS.items():
        if ids and tid not in ids:
            continue
        files = [f'{tid}_calm.ogg', f'{tid}_int.ogg'] if layers == 2 else [f'{tid}.ogg']
        lens = []
        for f in files:
            p = os.path.join(OUT, f)
            if not os.path.exists(p):
                bad.append(f'{f}: MISSING'); continue
            x, sr = sf.read(p, dtype='float32', always_2d=True)
            lens.append(len(x))
            kind = 'calm' if '_calm' in f else 'int'
            r = AN.report(x, f, loop=loop)
            prob = AN.verdict(r, kind, loop)
            # ffmpeg decode as a second opinion on length
            ff = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=sample_rate,channels,duration', '-of', 'csv=p=0', p], capture_output=True, text=True).stdout.strip()
            rows.append((f, sr, round(len(x) / sr, 2), r['lufs'], r['true_peak_db'], r['clipped_samples'], r['spectrum_max_dev_db'], r.get('loop_seam_jump_ratio'), r['longest_silence_s'], ff))
            if prob:
                bad.append(f'{f}: ' + '; '.join(prob))
            if sr != 44100:
                bad.append(f'{f}: sample rate {sr}')
        if len(lens) == 2 and lens[0] != lens[1]:
            bad.append(f'{tid}: layer length mismatch {lens}')
    print(f'{"file":26s} {"sr":>6s} {"sec":>7s} {"LUFS":>6s} {"TP":>6s} {"clip":>4s} {"dev":>4s} {"seam":>5s} {"sil":>4s}  ffprobe')
    for r in rows:
        print(f'{r[0]:26s} {r[1]:6d} {r[2]:7.2f} {r[3]:6.2f} {r[4]:6.2f} {r[5]:4d} {r[6]:4.1f} {str(r[7]):>5s} {r[8]:4.1f}  {r[9]}')
    print('PROBLEMS:' if bad else 'no problems', *bad, sep='\n  ')


if __name__ == '__main__':
    main(sys.argv[1:])

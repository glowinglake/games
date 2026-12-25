"""Render every note of an instrument (one per 1.0 s) and print peak, decay time and spectral centroid.  run.sh probe.py <inst> [lo hi]
Used to learn which keys of a drum kit are mapped and what each one sounds like."""
import sys, os, subprocess
import numpy as np
import instruments as I, musiclib as M, mixer as MX

def probe(name, lo=None, hi=None, step=1.0):
    c = I.CAT[name]
    lo = lo if lo is not None else (27 if c['drum'] else c['lo'])
    hi = hi if hi is not None else (87 if c['drum'] else c['hi'])
    sc = M.Score('probe', 'C', 60)
    sc.section('x', 1)
    p = sc.part(name, name)
    p.inst['jit'] = 0
    notes = list(range(lo, hi + 1))
    for i, k in enumerate(notes):
        p.add(i * step, 0.6, k, 100)
    p.cc(0, 11, 127)
    d = os.path.join(MX.WORK, 'probe'); os.makedirs(d, exist_ok=True)
    mid, wav = f'{d}/{name}.mid', f'{d}/{name}.wav'
    sc.tail_s = 3
    sc.write_part_midi(p, 'int', mid)
    MX.fluid(mid, wav, I.SF[c['sf']])
    x = MX.read_stem(wav).mean(1)
    out = []
    for i, k in enumerate(notes):
        seg = x[int(i * step * MX.SR):int((i + 1) * step * MX.SR)]
        pk = np.abs(seg).max()
        if pk < 1e-4:
            out.append((k, None)); continue
        env = np.convolve(np.abs(seg), np.ones(441) / 441, 'same')
        dec = np.argmax(env[np.argmax(env):] < 0.1 * env.max()) / MX.SR if (env[np.argmax(env):] < 0.1 * env.max()).any() else step
        F = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))); fr = np.fft.rfftfreq(len(seg), 1 / MX.SR)
        cen = (F * fr).sum() / (F.sum() + 1e-12)
        out.append((k, (20 * np.log10(pk), dec, cen)))
    os.remove(wav)
    return out

if __name__ == '__main__':
    name = sys.argv[1]
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else None
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else None
    for k, v in probe(name, lo, hi):
        if v is None:
            continue
        print(f'{k:3d} {M.name_of(k):4s} peak {v[0]:6.1f} dB  decay {v[1]:.2f}s  centroid {v[2]:6.0f} Hz')

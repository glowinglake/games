"""Analysis of the engine recordings made by tests/mix_balance.gd: how music and sound effects sit together at the default volumes.
   run.sh mix_balance.py"""
import json, os, sys
import numpy as np
import soundfile as sf
import pyloudnorm as pyln

D = (sys.argv[1] if len(sys.argv) > 1 else '/tmp/mixbal').rstrip('/') + '/'
BUS = ['Music', 'SFX', 'Voice', 'Ambience', 'UI', 'Master']
HIT = ('hit_', 'clash_', 'guard_', 'launch', 'body_fall', 'ground_slam', 'musou_', 'soldier_death', 'arrow_hit')


def load(scene, bus):
    p = f'{D}{scene}_{bus}.wav'
    x, sr = sf.read(p, dtype='float64', always_2d=True)
    return x, sr


def lufs(x, sr):
    return pyln.Meter(sr).integrated_loudness(x) if len(x) > sr * 0.5 and np.abs(x).max() > 1e-6 else -99.0


def rms_db(x):
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)


def main():
    music_vol = float(sys.argv[2]) if len(sys.argv) > 2 else 0.7
    # the recordings are taken after the bus effects and BEFORE the bus faders: apply the faders (AudioBus.TRIM and the settings)
    FAD = {'Music': 20 * np.log10(music_vol) + 0.0, 'SFX': 20 * np.log10(0.9) + 2.0, 'Voice': 20 * np.log10(0.9) + 1.0,
           'Ambience': 20 * np.log10(0.8), 'UI': 20 * np.log10(0.9) - 3.0, 'Master': 0.0}
    ev = json.load(open(D + 'events.json'))
    fd = [e for e in ev if e['tag'] == 'faders']
    if fd:     # the real bus faders of the engine at the end of the run (no duck active then)
        FAD = {b: float(fd[0]['db'][b]) for b in BUS}
        FAD['Master'] = 0.0
        print('bus faders (dB):', {k: round(v, 1) for k, v in FAD.items()})
    out = {}
    for scene in ('music', 'busy', 'frantic'):
        L = {}
        n = min(len(load(scene, b)[0]) for b in BUS)
        sr = load(scene, 'Music')[1]
        X = {b: load(scene, b)[0][:n] * 10 ** (FAD[b] / 20) for b in BUS}
        print(f'== {scene}: {n / sr:.1f} s')
        for b in BUS:
            pk = 20 * np.log10(np.abs(X[b]).max() + 1e-12)
            print(f'   {b:9s} {lufs(X[b], sr):6.1f} LUFS  peak {pk:6.1f} dBFS')
        # does the recording come before or after the bus fader? compare master with the sum of the buses
        s = sum(X[b] for b in BUS[:-1])
        print(f'   sum of buses {lufs(s, sr):6.1f} LUFS  vs Master {lufs(X["Master"], sr):6.1f} LUFS (difference = master fader + limiter)')
        L['lufs'] = {b: lufs(X[b], sr) for b in BUS}
        if scene != 'music':
            sfx = X['SFX'] + X['Voice']
            mus = X['Music']
            w = int(0.1 * sr)
            nw = n // w
            sfx_r = np.array([rms_db(sfx[i * w:(i + 1) * w]) for i in range(nw)])
            mus_r = np.array([rms_db(mus[i * w:(i + 1) * w]) for i in range(nw)])
            print(f'   100 ms rms: sfx median {np.median(sfx_r):.1f} dB, music median {np.median(mus_r):.1f} dB, sfx 90th pct {np.percentile(sfx_r, 90):.1f}')
            # cut-through of hits: sfx peak in the 150 ms after the call against the music rms around it
            ratios = []
            for e in ev:
                if e['tag'] != scene or 'key' not in e or not e['key'].startswith(HIT):
                    continue
                t = e['t']
                i0, i1 = int(t * sr), int((t + 0.15) * sr)
                if i1 >= n:
                    continue
                pk = np.abs(sfx[i0:i1]).max()
                mr = np.sqrt((mus[max(0, i0 - int(0.2 * sr)):i1 + int(0.2 * sr)] ** 2).mean())
                ratios.append(20 * np.log10((pk + 1e-9) / (mr + 1e-9)))
            r = np.array(ratios)
            print(f'   hit peak over music rms (150 ms after each hit): median {np.median(r):.1f} dB, 10th pct {np.percentile(r, 10):.1f}, 90th {np.percentile(r, 90):.1f}  ({len(r)} hits)')
            L['cut_median'] = float(np.median(r)); L['cut_p10'] = float(np.percentile(r, 10))
            # music while the fight runs vs without (ducking)
            dk = [e for e in ev if e['tag'] == scene and 'duck_mean' in e]
            if dk:
                print(f"   music duck (AudioBus.duck_db per frame): mean {dk[0]['duck_mean']:.1f} dB, deepest {dk[0]['duck_min']:.1f} dB, {dk[0]['duck_below3'] * 100:.0f}% of the time below -3 dB")
            m_all = rms_db(mus[:int(9 * sr)])
            m_ref = rms_db(X_music[:int(9 * sr)]) if 'X_music' in globals() else None
            L['music_rms'] = m_all
            if m_ref is not None:
                print(f'   music content, first 9 s: {m_all:.1f} dB in the fight vs {m_ref:.1f} dB alone (same track position, bus recording is before the fader/duck)')
        else:
            globals()['X_music'] = X['Music']
        out[scene] = L
    json.dump(out, open(D + 'summary.json', 'w'), indent=1)

if __name__ == '__main__':
    main()

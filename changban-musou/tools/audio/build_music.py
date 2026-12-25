#!/usr/bin/env python3
"""Build one track: compose -> check -> render stems -> mix -> master -> OGG + FLAC + pictures + manifest.
   tools/audio/run.sh build_music.py battle_01                 # both layers, everything
   tools/audio/run.sh build_music.py battle_01 --check         # score checks and piano roll only (fast, no rendering)
   tools/audio/run.sh build_music.py battle_01 --layer int     # one layer
   options: --no-render (reuse stems kept with --keep), --keep (keep stems), --jobs N, --q 0.55 (ogg quality), --no-ogg
Track source: tools/audio/tracks_src/<id>.py with build() -> musiclib.Score. Set score.layers_n = 1 for single-layer tracks, score.loop = False for one-shots."""
import argparse, importlib.util, json, os, shutil, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import soundfile as sf

import instruments as I, musiclib as M, mixer as MX, analyze as AN, viz as VZ, check_score as CS, tracks as TR

OUT_MUSIC = os.path.abspath(os.path.join(HERE, '..', '..', 'next', 'game', 'assets', 'audio', 'music'))
MANIFEST = os.path.join(OUT_MUSIC, 'manifest.json')
LAYER_LUFS = MX.LUFS_TARGET


def load_track(tid):
    path = os.path.join(HERE, 'tracks_src', f'{tid}.py')
    spec = importlib.util.spec_from_file_location(f'trk_{tid}', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def exact_fields(tid, layers, loop):
    """exact loop data read back from the delivered OGG files: sample count, rate, loop start and end in seconds, real duration."""
    fr = {}
    for layer in layers:
        p = os.path.join(OUT_MUSIC, f'{tid}_{layer}.ogg' if layer != 'both' else f'{tid}.ogg')
        i = sf.info(p)
        fr[layer] = i.frames
        sr = i.samplerate
    n = max(fr.values())
    return {'samples': fr, 'sr': sr, 'dur': round(n / sr, 4), 'loop_start': 0.0, 'loop_end': round(n / sr, 6) if loop else 0.0}


def update_manifest(tid, entry):
    os.makedirs(OUT_MUSIC, exist_ok=True)
    m = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
    m[tid] = entry
    json.dump(m, open(MANIFEST, 'w'), indent=1, sort_keys=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('id')
    ap.add_argument('--layer', default='all')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--no-render', action='store_true')
    ap.add_argument('--keep', action='store_true')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--q', type=float, default=0.55)
    ap.add_argument('--wet', type=float, default=None)
    a = ap.parse_args()
    t_start = time.time()
    mod = load_track(a.id)
    score = mod.build()
    spec = TR.TRACKS.get(a.id)
    nlayers = getattr(score, 'layers_n', spec[1] if spec else 1)
    loop = getattr(score, 'loop', spec[2] if spec else True)
    score.loop = loop
    layers = ['calm', 'int'] if nlayers == 2 else ['both']
    if a.layer != 'all':
        layers = [a.layer]
    out = os.path.join(HERE, 'out', a.id)
    work = os.path.join(WORK := MX.WORK, a.id)
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    print(f'== {a.id}: {score.key}, {score.bpm} bpm, {score.total_bars} bars, {score.duration():.1f} s, layers {layers}, loop {loop}')
    score.write_combined(os.path.join(out, f'{a.id}.mid'))
    for layer in layers:
        lk = 'int' if layer == 'both' else layer
        CS.print_report(score, lk)
        VZ.piano_roll(score, lk, os.path.join(out, f'{a.id}_{layer}_roll.png'))
    if a.check:
        return
    cal = MX.calibrate()
    meta = dict(key=score.key, bpm=score.bpm, dur=round(score.duration(), 2), layers=layers, loop=loop, title=score.title, kingdom=getattr(score, 'kingdom', ''))
    res = {}
    for layer in layers:
        stems_dir = os.path.join(work, layer)
        paths = {p.name: os.path.join(stems_dir, p.name + '.wav') for p in score.layer_parts(layer)}
        if not a.no_render:
            if os.path.isdir(stems_dir):
                shutil.rmtree(stems_dir)
            MX.render_stems(score, layer, stems_dir, jobs=a.jobs)
        mixed, N, contrib = MX.mix_layer(score, layer, paths, cal, wet_db=a.wet)
        y = MX.master(mixed, N, LAYER_LUFS[layer], loop=loop)
        if not loop:
            e = np.abs(y).max(1)
            idx = np.where(e > 10 ** (-66 / 20))[0]
            y = y[:idx[-1] + int(0.2 * MX.SR)]
            nf = min(len(y), int(0.35 * MX.SR))
            y = y.copy()
            y[-nf:] *= np.linspace(1, 0, nf)[:, None]
        base = os.path.join(out, f'{a.id}_{layer}' if layer != 'both' else a.id)
        size = MX.export(y, base, a.q)
        sections = [(s[0], score.seconds(score.at(s[1])), score.seconds(score.at(s[1] + s[2]))) for s in score.sections]
        rep = AN.report(y, os.path.basename(base), loop=loop, sections=sections)
        prob = AN.verdict(rep, layer, loop)
        VZ.spectrogram(y, base + '_spec.png', f'{a.id} [{layer}] {rep["lufs"]} LUFS', sections)
        json.dump(dict(report=rep, problems=prob, contrib=contrib), open(base + '_report.json', 'w'), indent=1)
        os.makedirs(OUT_MUSIC, exist_ok=True)
        shutil.copy(base + '.ogg', os.path.join(OUT_MUSIC, os.path.basename(base) + '.ogg'))
        print(f'  {layer}: {rep["lufs"]} LUFS, TP {rep["true_peak_db"]} dB, LRA {rep.get("lra")}, section range {rep.get("section_range_db")} dB, '
              f'spectrum dev {rep["spectrum_max_dev_db"]} dB, seam {rep.get("loop_seam_jump_ratio")}, ogg {size / 1e6:.1f} MB')
        print('  problems:', prob or 'none')
        res[layer] = dict(lufs=rep['lufs'], problems=prob)
        if not a.keep and not a.no_render:
            shutil.rmtree(stems_dir, ignore_errors=True)
    if a.layer == 'all' or len(layers) == nlayers:
        meta['lufs'] = {k: v['lufs'] for k, v in res.items()}
        meta.update(exact_fields(a.id, layers, loop))
        update_manifest(a.id, meta)
    print(f'== done in {time.time() - t_start:.0f}s -> {out}')


if __name__ == '__main__':
    main()

# tools/audio: how the game's music and sound are made

Run every script with `tools/audio/run.sh <script.py> ...` (it uses the Python with numpy, scipy, pedalboard, mido, pyloudnorm, soundfile). No Godot is needed to build.

## Music (24 tracks, `next/game/assets/audio/music/*.ogg` + `manifest.json`)
- Source: `tracks_src/<id>.py` (`build() -> musiclib.Score`). Framework: `musiclib.py` (mini-notation, scales, motifs, harmony, parts), `instruments.py` (soundfont palette, mix settings), `motifs.py` (the Wei, Shu, Wu themes the battle tracks quote).
- Build one track: `run.sh build_music.py battle_04` (`--check` = score checks and piano roll only). Pipeline: FluidSynth stems per part (MuseScore General) -> calibration (`calib.json`) -> pan, EQ, reverb -> circular master (3x tiling, so loops are seamless) -> OGG Vorbis. Standard: calm layer -16 LUFS, intense and single layers -14 LUFS, true peak <= -1 dBTP, no clipping, spectrum within 5 dB of a fixed tilt.
- Checks: `check_score.py` (range, clashes, repetition, motif quotes, form), `analyze.py`, `viz.py` (piano roll, spectrogram), `verify_music.py` (decodes every delivered OGG and compares layers, loudness, peaks, seam). Specs and briefs: `TRACK_SPECS.md`, `MUSIC_BRIEF.md`.
- Layers: `<id>_calm.ogg` + `<id>_int.ogg` have the same length to the sample; `scripts/audio/music.gd` plays both in one `AudioStreamSynchronized` and cross-fades with `set_intensity()` (equal power).

## Sound effects (359 keys, 1291 wav files in `next/game/assets/audio/sfx/` + `manifest.json`)
- Registry (single source of truth): `keys.py` (key names are final; add, never rename). Recipes: `rec_combat.py`, `rec_world.py`, `rec_voice.py`, `rec_signal.py` on top of `sfxlib.py` / `sfxparts.py`. Everything is synthesized, deterministic (seeded by key and variant).
- Build: `run.sh build_sfx.py [--keys a,b] [--glob 'hit_*'] [--group hit] [--jobs 10]` (all keys: about 1 minute). Measurements per file: `out/sfx_measure.json`. Look at sounds: `run.sh viz_sfx.py key1 key2 ...` (spectrograms in /tmp/sfxwork/view.png). `click_scan.py` lists impulsive spots.
- Docs for authors: `docs/SOUND_KEYS.md` is generated: `run.sh gen_docs.py` (the data validator reads it).

## Game side
`scripts/audio/audio_bus.gd` (buses, settings), `sfx.gd` (voices, priorities, 3D, ducking, loops, ambience), `music.gd` (tracks, layers, cross-fades, stingers). Test without a window: `tools/godot.sh next/game --headless --quit-after 40000 --script /Users/yinyi/changban-musou/tools/audio/tests/audio_smoke.gd`.

# Report: sound (sound effects, Sfx, Music, AudioBus), 2026-12-23

## What exists
| Part | Where | Size |
|---|---|---|
| Sound effects | `next/game/assets/audio/sfx/` + `manifest.json` (+ `.gdignore`: Godot does not import them, the scripts read them from disk). Sounds up to 2 s are 16 bit WAV (1072 files, 77 MB), longer ones (loops, ambience, long events) are Ogg Vorbis (256 files, 13 MB) | 361 keys, 1328 files, 1977 s, 90 MB |
| `Sfx` | `next/game/scripts/audio/sfx.gd` | voice pool 40 flat + 56 3D, priorities, ducking, loops, ambience |
| `Music` | `next/game/scripts/audio/music.gd` | shared node, layers in one `AudioStreamSynchronized`, async load |
| `AudioBus` | `next/game/scripts/audio/audio_bus.gd` | bus layout in code + `apply_settings` (Profile calls it) |
| Builder | `tools/audio/{keys,build_sfx,sfxlib,sfxparts,rec_combat,rec_world,rec_voice,rec_signal}.py` | all sounds are synthesized; no sample, no download; `tools/audio/run.sh build_sfx.py` rebuilds all in about 40 s |
| Tools | `viz_sfx.py` (spectrogram sheets), `compare_old.py` (old vs new), `check_rec.py` (engine recording), `gen_docs.py` -> `docs/SOUND_KEYS.md` | |
| Tests | `next/game/tests/audio_test.gd` (function), `audio_record.gd` (stress recording), `audio_loops.gd` (loop wrap in the engine), `audio_battle.gd` (one minute of battle, per bus); analysis `check_rec.py`, `check_loops.py`, `check_battle.py` | |
| Previews | `docs/reports/sound_previews/*.png` (waveform + spectrogram of 16 keys per sheet) | |

The old `scripts/sfx.gd` and its `.uid` are deleted. Key names are the ones of `docs/SOUND_KEYS.md` (final). New keys: `musou_charge`, `crowd_march_loop`, `bell_jingle`, `bell_great` (the last two were added by `audio`).

## How the sounds are made
Every effect is layered: transient click, pitched body (sine sweep, saturated), material layer (flesh squelch, armor/bronze/plate ring from inharmonic modes, wood crack, stone grit), debris tail, then a short room. Swings are resonant noise gliding in pitch (Doppler), per weapon class. Voices are a glottal harmonic source through gliding vowel formants (male/female, jitter, breath, growl). Gongs, bells, horns, drums are modal or additive. Ambience loops (20 s) are noise beds made periodic by cross-fading, plus events that wrap around the loop end. Levels: each file is leveled by gated loudness (LUFS0 -13 + key db), short sounds by peak (-1 dBFS + key db), with a soft clip and a look-ahead limiter for density (peak never above -0.9 dBFS).

## Measured (tool in brackets)
- Every file: peak at most -0.9 dBFS, 0 clipped samples, DC under 0.003, no silent start, no abrupt end, loop seams under 1.1 (jump / local activity, limit 1.5) [build_sfx.py checks, `tools/audio/out/sfx_measure.json`; `docs/reports/sound_measure.csv` has one row per file; 1328 files, 0 failures].
- Old (code-made) vs new, same use [compare_old.py; old SFX bus had +5 dB, new +2 dB trim and +2 dB make-up]:
  | | old LUFS (through bus) | new LUFS (through bus) | share of energy 20-120 Hz old / new | attack ms old / new |
  |---|---|---|---|---|
  | hit (mid) | -12.2 | -9.6 | 39 % / 85 % | 1.8 / 0.5 |
  | heavy hit | -14.3 | -8.3 to -9.0 | 83 % / 87 % (more mids too) | 2.1 / 0.5 |
  | clash | -15.4 | -9.0 | n/a (metal) | 2.5 / 0.2 |
  | block | -15.6 | -11.7 | 8 % / 65 % | 1.4 / 0.2 |
  | ground slam | -12.9 | -10.8 | 98 % / 91 % | 1.0 / 0.9 |
  | musou finisher | -13.5 | -8.8 | 84 % / 88 % | 1.6 / 10.9 |
  | swing | -10.7 | -11.0 | 0 / 0 | 84 / 67 |
  Impacts are 2.6 to 6 LU louder, sharper, with clearly more low and mid body. Swings are equal in loudness.
- Spectrograms of all groups were looked at (`docs/reports/sound_previews/`): harmonic lines of voices follow the designed pitch tracks (autocorrelation of 8 voices agrees), no clipped waveforms, ambience events where designed.
- Real engine output [tests/audio_record.gd with `AudioEffectRecord` after the master limiter, Dummy driver; analysis check_rec.py]: music (battle_01, intensity 0.7) + 240 hits per second for 4 s: peak -1.0 dBFS, 0 clipped samples, 0 click candidates, integrated -15.8 LUFS; one heavy hit + slam over music; musou_start + loop + finisher: same result.
- [tests/audio_test.gd through tools/godot.sh, PASS]: all 1328 files load without import; aliases; unknown key counted, no crash; 240 hits/s for 2 s -> at most 85 voices in use (pool 96), rate limits and stealing keep it there; ducking attack/release; musou loop and ambience start/stop; 3D players; Music: two layers in sync (muting each layer on the running stream changes the Music bus: -94 dB both off, -20 / -18 dB one layer, -12.5 dB both), cross-fade to a second track ends with one deck, stinger, pause muffle (low-pass 900 Hz) and release, missing track falls back, stop().
- gdcheck: scripts/audio and the two tests are clean. validate_data.py: no sound key error. All 216 sound keys used by code and hero data exist; all ambience ids and music ids of the campaigns exist.

## Behaviour of the code (what callers can use)
`play(key, db, vary, pitch)`, `play_at(key, pos, db, vary, pitch)` (70 m range, volume and dullness with distance), `play_voice`, `musou_loop_start(flavor)/stop(fade)`, `ambience(id, fade)` (also starts a crowd roar bed that follows the music intensity), `loop_start/loop_stop/loop_set_db`, `duck_music`, `low_health(frac)` (call each frame: heartbeat below 30 %), `stop_all`. Big hits duck the music by themselves (key list in `build_sfx.DUCK`, written to the manifest). Per key: gap (rate limit), max voices, priority; a crowded pool drops quiet low-priority sounds first and fades stolen voices over 12 ms. Music: `play_track(id, fade)`, `stop`, `set_intensity`, `stinger`, `Music.shared(tree)`, `Music.peek()`; loop = whole file (manifest `loop_start` is honored); missing `battle_NN` falls back to the nearest battle track.
Bus layout: Master (hard limiter -1 dB) > Music (+2 dB trim, low-pass for pause), SFX (+2 dB, compressor 3:1, soft limiter), Voice (-5 dB, compressor), UI (-3 dB), Ambience (-9 dB), Bed (0 dB, clean, musou loop only).

## Follow-ups of the lead (round 2)
- **Voices quieter and fewer:** Voice bus trim is now -5 dB (was +1: 6 dB lower; Settings `voice_volume` raises it). Soldier keys: at most 2 at once per key, 0.25 to 0.5 s between starts. The Voice bus has a cap: above 4 voices only hero and officer voices start, above 7 only critical ones, and 80 ms between two unimportant voice starts. Hero grunts are short now: light 0.2 s, heavy 0.3 s, kiai 0.42 s, hurt heavy 0.5 s; shouts use less distortion and a 7 kHz low-pass.
- **Long sounds as Ogg:** every file longer than 2 s is Ogg Vorbis now (226 MB -> 90 MB). The decoded peak is checked (at most -0.5 dBFS, re-encoded lower if not). Loops in the engine [tests/audio_loops.gd + check_loops.py: each of the 30 loops is started 0.6 s before its end and recorded over the wrap, compared with the ideal wrapped signal]: no glitch at any wrap (residual at the wrap 47 to 67 dB below the signal for the 44.1 kHz loops, nothing special at the wrap for the 32 kHz ambience).
- **One minute of battle in the engine** [tests/audio_battle.gd: same keys and db trims as battle_core, music battle_04, ambience amb_plains + crowd bed, walking, fighting, an officer, a musou cast, calm; per-bus recordings; check_battle.py; picture `docs/reports/sound_previews/battle_levels.png`]. Loudness in LUFS (3 s), bus gains included:
  | phase | master | music | sfx | voice | ambience |
  |---|---|---|---|---|---|
  | walk | -17.0 | -22.6 | -17.8 | -34.9 | -30.2 |
  | fight | -13.0 | -17.2 | -14.7 | -24.3 | -29.7 |
  | officer | -12.3 | -15.4 | -14.6 | -23.5 | -33.0 |
  | musou | -12.9 | -19.0 | -17.2 | -23.8 | -30.1 |
  | calm | -18.1 | -20.1 | -24.0 | -27.7 | -30.5 |
  Master: integrated -14.3 LUFS, short-term median -13.4 (range 6.3 LU), peak -1.0 dBFS, 0 clipped samples. Hits sit 2 to 3 dB over the music in a fight; the ambience bed is 11 to 17 dB under the music; voices 7 dB under it.
  Found and fixed with this test: (1) the ambience was as loud as the music (constant roar): Ambience bus trim -9 dB (bed now about -30 LUFS), crowd bed quieter; (2) a musou cast was 4 dB quieter than a normal fight: the long musou loop held the SFX compressor down and took the punch out of the hits on top, and the music was ducked too much. The loop has its own clean `Bed` bus now, music duck is capped at -8 dB (bed -3 dB, stinger -4.5 dB), the crowd-density attenuation of unimportant sounds is smaller (counts starts in the last 0.3 s, at most -5 dB).
  Music: its loudness follows the track (the intro of battle_04 is quiet, about -23 LUFS); the engine does not change it except ducking.

## Round 3: campaign flow and final battle test
- **Flow test** `tests/audio_flow.gd` (headless, Dummy driver): for all 10 campaigns it checks briefing music, battle track plus ambience plus crowd bed, boss track and back, pause (low-pass muffle, ambience and music keep running), resume (duck released), musou loop start/stop, victory and defeat music with the Battle freed (Ambience and Bed buses silent), results music alone (1 deck), retry (briefing, battle music, ambience again, no musou loop left), node count before/after (8 -> 8, no leak). Result: **AUDIO FLOW PASS** for changban, dingjun, guandu, hefei, hulao_gate, red_cliffs, tong_gate, wuzhang, yellow_turban, yiling.
- The test found one real bug: freeing the Battle during a musou cast left the music duck stuck at -3 dB. Fixed in `Sfx._exit_tree` (reset of `_bed_target`/`_bed_owner`). New helpers: `Music.current_id()`, `Music.deck_count()`, `Sfx.weather(kind, fade)` (rain loop + thunder; engine calls it for rain maps).
- `tests/audio_test.gd`: PASS again (includes weather, low_health, stop_all, 240 hits/s).
- **Battle test again** (`tests/audio_battle.gd`, 55 s, now with objective_new/done, combo_milestone, base_captured + stinger, musou_ready, low_health every 1.2 s): master integrated -13.7 LUFS (before -14.3), short-term median -13.3, range 5.4 LU, peak -1.00 dBFS, 0 clipped. Phases (master LUFS): walk -16.2, fight -12.7, officer -11.2, musou -12.9, calm -15.5. Fight: music -16.7, SFX -14.5, voice -24.1, ambience -30.5. The new event sounds are inside the limiter; no clipping.

- **Music trim 3 -> 2 dB** (proposal of `audio`, real-engine mix test: light hits only +2.6 dB over the loudest music, limiter reduction up to -4 dB in frantic fights). Re-run: audio_test PASS; battle test master -13.9 LUFS, peak -1.00, 0 clipped, range 4.5 LU, music-vs-sfx in fight 3.3 LU (was 2.2).

## Not verified / limits (be honest)
- **Nobody listened.** The user sleeps and no sound was played on the speakers. Everything above is measurement and pictures. Taste is open: levels between groups, how natural the voices are, how the horns and gongs sound.
- **Voices are the weakest part.** Synthesized formant voices (grunts, kiai, death, soldier and crowd shouts) have correct pitch tracks and formants, but not been heard. If they sound bad, set `voice_volume` to 0 in Settings or lower `Voice` in `AudioBus.TRIM`; the hero grunts are one bus.
- Positional sound uses `AudioStreamPlayer3D` and the camera as the listener: tested headless only (no camera, no real panning check). Looping positional sound is not supported (loops play flat).
- Crackle with real speakers is not tested; the recorded engine output (after the limiter) has no clipping or click.
- Music: the file loop seam, layer alignment inside the engine and the cross-fade are tested by measurement; the music itself is the composers' work (not judged).
- Short sounds stay WAV on purpose (no decode cost, instant start). Warm-up loads only the often used groups (hit, swing, guard, body, ranged, move, voice, ui), the rest loads at first use.
- Some recipes lose a quiet tail to the end of their buffer (faded smoothly, no click); the builder lists them as `buffer cut` in the measure file.

## Requests to others
- engine: `battle.gd _sfx(e)` should pass `e["pitch"]` (last argument of `play`/`play_at`). Sent by message.
- ui or lead: default `music_volume` 0.7 is fine now that the Music bus has +2 dB; nothing else needed. Battle could call `sfx.low_health(core.player.hp / core.player.hp_max)` each frame.
- Rebuild: `tools/audio/run.sh build_sfx.py [--keys a,b] [--glob 'hit_*'] [--group hit]`, then `python3 tools/audio/gen_docs.py`. Do not run two builds at once.

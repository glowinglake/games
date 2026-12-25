# Audio report (lead: audio), 2026-12-23 02:55

Pipeline and file map: `tools/audio/README.md`. Author doc: `docs/SOUND_KEYS.md` (generated, key names final). Per-track detail: `docs/reports/audio_music_comp1..6.md`.

## Delivered
- **Music**: 24 original tracks = 36 OGG files, 91 min, 87 MB, `next/game/assets/audio/music/` + `manifest.json`. title (2 layers), menu, hero_select, briefing, battle_01..10 (2 layers each, 3:05-3:51), boss (2 layers), victory, results, defeat, motif_wei/shu/wu, stinger_musou/officer/base. FluidSynth + MuseScore General, six composer subagents, one shared mixing standard (`tools/audio/mixer.py`). Chinese colour by stand-in patches + EQ (erhu, pipa, guzheng, dizi, xiao, suona) over orchestra, taiko/tanggu, choir, guitars and bass. Wei, Shu, Wu motifs (`motifs.py`) are quoted and developed in every battle track; the title combines all three.
- **Sound effects**: 361 keys, 1328 files (wav, long ones ogg), 88 MB, all synthesized in Python (no recordings): 9 weapon classes x 4 swing kinds, hits by 7 materials x 3 weights and 3 weapon types, guard/armor/shield, arrows/siege, 8 elements (cast/proj/burst), explosions, stomps, structures, 8 footstep surfaces, 24 hero voices (m/f), soldiers, officers, crowds, horns, gongs, taiko/tanggu, bells, 34 UI sounds, 10 musou flavors (loop + finisher), K.O. milestones, officer, base, pickups, 15 ambience loops. Old keys work as aliases. New on request: `bell_jingle`, `bell_great`.
- **Code**: `scripts/audio/audio_bus.gd` (buses, settings, limiter), `sfx.gd` (voice pool, priorities, per-key limits, pitch/level variation, 3D `play_at`, loops, ambience, ducking), `music.gd` (shared persistent node, gapless layered loops in one AudioStreamSynchronized, equal-power intensity cross-fade, track cross-fades, stingers, pause muffle, worker-thread loading).

## Verified by tool
- Music (decoded OGG, `verify_music.py`): calm layers -16.0 LUFS (+-0.06), intense/single -14.0 to -14.2, true peak -1.0 to -3.1 dBTP, 0 clipped samples, no silence > 1.1 s, spectrum within 5.0 dB of the target tilt, loop seam jump ratio 0.01-0.35, both layers equal to the sample. `check_score`: 0 warnings on all 24 (range, clashes 0.3-5.2%, repetition, parallels, form, motif quotes). Battle tracks: 8-9 sections, 35-47 parts (27-45 sounding at the climax), 14-39 chords, section loudness range 12.5-18.8 dB, tempo changes in all.
- SFX (`out/sfx_measure.json`): 0 files flagged, 0 clipped, peak <= -0.9 dBFS, loops seam-checked. Found and fixed with a 3 ms layer fade: steps (clicks) where a layer ended (guard_break jump 0.053 -> 0.0006). Variant diversity scan: only tonal UI/stinger keys share content (bell_alarm fixed).
- Godot 4.8 headless, Dummy driver (tools/godot.sh): `tools/audio/tests/audio_smoke.gd` 0 failures (all 24 tracks load via `AudioStreamOggVorbis.load_from_file`, play, cross-fade; all 361 keys play flat and 3D; aliases; unknown key warns once; pause; teardown) and `tests/audio_test.gd` PASS (buses, limiter, stress 242 starts/s, ducking, layers, stinger, pause muffle). `gdcheck`: 0 findings in scripts/audio. `validate_data`: every sfx key, `map.music` and `map.ambience` of all heroes and campaigns exists.
- Looked at: piano rolls and spectrograms of all tracks (composers) and of title, boss, battle_07 (lead); SFX spectrogram montages of about 40 keys.

## Only read, not verified
- Nobody listened. Timbre of the stand-in instruments (erhu = fiddle patch, suona = shenai, koto, banjo), groove feel, balance of calm vs intense during a cross-fade, how music sits under real combat SFX (only the Music bus peak and the master limiter were measured in the engine), realism of synthesized voices and crowds.
- Not wired by engine yet (message sent): base captured/lost, objective, reinforcement, combo milestone, musou_ready, low_health, pickups (keys exist).

## Notes
- battle_01 was recomposed at 02:45 for the real campaign (Fire at Changshe: Wei, night marsh, fire climax). tong_gate is a snow map but its track is a cavalry-charge piece (hot, not icy).
- A second audio instance edited SFX files and sfx.gd while I was blocked (since ~01:10); the SFX build and the GD scripts were tested together after both sets of changes.
- Disk: stems are deleted after each build; `tools/audio/out/` (1 GB) holds FLAC masters, pictures, MIDI for re-encoding.

# Motion lead report (2026-12-23, second pass)

## What exists
- 161 clips in `next/game/data/motions/*.json` + `index.json`. Guide: `docs/MOTIONS.md` (judgement per clip: good / ok / weak, hit time, "starts in the wind-up" notes). Previews: `docs/motions_previews/<name>.png` (stick figure, polearm shaft drawn) and `hero_<name>.jpg` (32 clips on real zhao_yun / guan_yu meshes).
- Pipeline: `extract_blender.py` -> `solve.py` -> `post.py` -> `retarget.py`; specs `tools/motion/clips/{loco,react,strike,emote}.json` (gen_strike.py kept as history only).
- Tools: `retarget.py`, `validate.py`, `preview.py`, `to_keys.py` (`--face hit`), `hero_sheet.py` (any clip on a real hero mesh, Blender background), `make_docs.py`. README lists every spec key.

## Done after the lead's limits
- KayKit removed: hit_heavy_f (now UAL1 Hit_Chest + recoil; UAL2 Hit_Knockback is a full fall, not a hit) and stagger_2 (ACCAD E6 QuickRetreat steps + recoil) rebuilt; t_kay_stab, cache files, code paths and the CREDITS line deleted (CREDITS edit = my own line only).
- itch.io: the one flagged POST returned a download address that was never fetched; UAL1/UAL2 zips came from OpenGameArt by plain GET (License.txt CC0 inside each zip). Named in MOTIONS.md ("Sources that are NOT used"). No itch.io request since.
- ACCAD: page text saved (`assets-src/scout/accad/LICENSE_STATEMENT.txt` + `license_page_2026-12-23.html`): "licensed under a Creative Commons Attribution 3.0 Unported License". Allows game use with credit.
- CMU: license text NOT on disk and the site did not answer (curl, WebFetch); "free for commercial use" is unverified. 23 clips use CMU. Written in MOTIONS.md and `assets-src/scout/cmu/LICENSE_STATEMENT.txt`. Needs a user decision.
- Spear: strike_spear_thrust_1/_2/_lunge = ACCAD advance footwork + IK hands, shaft within 14 deg of forward. Boxing-based thrusts got `polearm.lateral` (20 deg).
- Light hits doubled (`react_add`, `react_gain`): hit_f, hit_head, hit_l/r/b, stagger_1/2, hit_heavy_f.

## Tool fixes (all by validate.py run: 161 clips, 0 warnings; looked at by eye on real meshes)
- rigmath/preview now solve polearm arms from the `ik` grips (port of rig.gd grip branch); polearm arm joints are baked to match (worst wrist error 4 cm).
- Floor clamp for horizontal-torso frames (lying pelvis lifted 6-12 cm); auto ground for clips without planted foot; validate.py warns on floating and sinking bodies.
- react_dir refuses falls (it twists limbs there). Plant ramp no longer applied at clip start/end (foot slide at held ends gone). `in_place` for cheer_3. speed_factor print: verified equal to spec speed (not inverted).

## Not verified / known limits
- Nothing was loaded in Godot (never started). Contact with PoseMath is by reading only.
- About 130 clips were not viewed on a real mesh (stick sheets only; emote and loco helpers judged theirs).
- Weak: run_female, jump_air, air_fall, strafe_run (1.4 m/s), victory_4, taunt_4, command_1, laugh, strike_elbow/cross_cut/palm/slash_dl/slash_hr.
- Spear clips: upper body stays boxer-bowed; stagger_2 arms near the face; Female1 floating claim: the Female1 clips on disk have contacts and ankle 0.102 (not re-measured in the game).
- hit_f/hit_b: runtime must drop the extra lean in fighter_body.gd (told them).

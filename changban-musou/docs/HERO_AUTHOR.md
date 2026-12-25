# Hero author guide
You turn one brief from docs/HEROES.md into a finished, shippable hero. Read docs/ARCHITECTURE.md (all rules; Godot only through tools/godot.sh from 01:00), docs/HERO_FACTORY.md, docs/FX_CATALOG.md, docs/SOUND_KEYS.md, and data/heroes/zhao_yun.json as the reference for format and quality.
Files you own: `next/game/data/heroes/<id>.json`, `next/game/data/weapons/<id>.json`, the generated files in `assets/heroes/<id>*`, `assets/weapons/<id>*`, `assets/ui/portraits/<id>*`. If the factory or an effect lacks an option that the design needs, ask its owner (factory, fx) and continue with the rest.

Steps
1. Appearance: build the hero, render the hero card, LOOK, and iterate at least three times. Ask: can I recognize the hero from the black silhouette alone? Is it clearly different from every other hero in docs/HEROES.md? No clipping, no floating parts, natural face.
2. Weapon: build, render alone and in the hand, iterate. Four tiers.
3. Moves: write all required moves. For each: anticipation, fast strike, follow-through, recovery; hips and spine lead the arm; feet plant; the weapon tip draws a clean, readable arc; the hit time is at the moment of greatest tip speed. Render every move with pose_sheet.py, LOOK, and correct. Most first versions look stiff: exaggerate the wind-up, lower the stance, twist the spine, and use the free arm.
4. Rhythm: follow the TIME identity of the brief. Durations and hit spacing must differ from other heroes. The light chain must flow: each pose starts near the end of the move before it.
5. Effects and sounds: follow the EFFECT identity. MF is the biggest moment of the hero, different from all other heroes.
6. AI use: the same moves serve as an enemy officer, so H moves need a readable wind-up of 0.25 s or more.
7. Checks: validate_data.py must be clean for your files; simulate all moves with gdsim against a crowd; after 01:00, one engine run with screenshots of the hero, if the run queue allows it.
Report at most 15 lines: ids, what is special, checks passed, known weak points.

## Start now: phase A (moves), then phase B (look and weapon)
The armor and weapon factories are still being finished. Work in this order:
**Phase A, now.** Write `next/game/data/heroes/<id>.json` with all moves, stances, and stats, and tune the animation with the preview tool on a stand-in body.
- Make a private preview root for yourself: copy `tools/preview/testdata` to `/tmp/hero_<id>/`, put your hero JSON in `/tmp/hero_<id>/data/heroes/<id>.json`, and copy `assets/heroes/zhao_yun_legacy.*` to `assets/heroes/<id>.*` (use `cp -L`). For the weapon, do the same with the sword, or with a better stand-in of the correct length when one exists. The master copy of your JSON is always the one in `next/game/data/heroes/`.
- Preview: `tools/slot.sh blender --background --factory-startup --python tools/preview/pose_sheet.py -- <id> L1 L2 --data /tmp/hero_<id> --out /tmp/hero_<id>/sheets --views quarter,front`. It takes about 2 seconds for each move. Put many moves into one call. LOOK at every sheet.
- Read `docs/factory/POSE.md` (pose keys, stances, two-handed grips) and the header of `tools/preview/pose_sheet.py`. When `docs/MOTIONS.md` exists, use its strike library for hips and footwork.
- Validate: `python3 tools/check/validate_data.py` (run it for your own files).
**Phase B, when agent `factory` or `main` announces it.** Write the `appearance` block and `data/weapons/<id>.json`, build, render the hero card, and check all moves again with the real mesh and weapon. If phase A is finished and the announcement has not come, check whether `docs/HERO_FACTORY.md` exists; if not, write the appearance block as well as you can from the brief, finish your turn with a short report, and you will be woken again.
Order of heroes: finish phase A for all your heroes before phase B.

## Strike library (ready)
48 clips of real body mechanics in `next/game/data/motions/strike_*.json` (each has `meta.peak` = hit time, and a `note`; previews in `/tmp/motion_prev_strike`). Use them for hips, spine, footwork, and timing, then exaggerate and add your own weapon path. When `tools/motion/to_keys.py` exists, it prints move keys from a clip.
Best: slash_hl, slash_up, slash_dr, slash_overhead, lunge_slash, thrust_sword, combo_3, heavy_overhead, pole_thrust_3, pole_overhead, pole_spin, pole_stab_low, kick_front, kick_side, kick_round, kick_spin_back, kick_axe, kick_jump, air_slam, ground_slam, leap_attack, throw. Weak: elbow, cross_cut, palm, slash_dl, slash_hr.
Two heroes must not use the same clip for the same move, and a clip alone is never a finished move.

## Quality review by the lead (00:25)
The first sheets look excellent: low stances, clean arcs, clear difference between heroes. Keep that level. Common fault: the weapon goes through the ground (yan_liang L5: about 0.5 m). Rule: the weapon tip stays above y = -0.05 m in every pose; a smash stops at the ground, with the effect and the dust there. Also check that the weapon never passes through the own body or head.

## Data check is ready
`python3 tools/check/validate_data.py --partial --hero <id>` checks only your hero. Zero errors before you finish.

## Weapon factory is ready (00:52)
`docs/factory/WEAPONS.md`: 80 presets, all options, sheets in `docs/factory/img/weapons_*.jpg`. Write `next/game/data/weapons/<id>.json` (stats, lore, 4 tiers, `model`), then build:
`tools/slot.sh blender --background --factory-startup --python tools/blend/weapon_factory.py -- <id>`
It writes `next/game/assets/weapons/<id>.*`. Copy these files into your private preview root and check all moves with the real weapon (length, grip, ground, own body). Presets are only a start: your hero's weapon must be unique in shape, ornament, and color.

## New engine fields are built (01:42)
The forms here are taken from move_set.gd and fighter.gd; docs/INTERFACES.md is not updated yet (line 68 still says "not built"). None of these fields was tested with real hero data in the engine yet. Move: `lunge_t: [t0, t1]` (push only inside the window: no glide in the crouch phase), `freeze: [{"t", "dur", "fx"}]` (world stops), `armor_win`, `invuln`, `charge`. Hit: `yaw` (degrees, turns the shape), `delay`, `mark`. Hero: `guard_counter`. Negative `knock` pulls. If your data uses a fallback for one of these, change it now, validate, and look at the sheet again. Use `freeze` at most once for each finisher.

## Phase B is open (01:57)
docs/HERO_FACTORY.md exists (first version, 22 styles). Build: `tools/slot.sh blender --background --factory-startup --python tools/blend/hero_factory.py -- <id>` (about 5 s). Order of work:
1. Now: choose the body (docs/factory/img/bodies_*.jpg), age, build, skin, palette; finish `appearance` with the names that you want (unknown names give a warning and the default style; the style teams read your blocks and build what you ask for). Finish weapons.
2. New styles arrive every 20 minutes until 04:30: rebuild, make the hero card and the sheets with the real body and the real weapon, LOOK, fix.
3. Done means: validate 0 errors, no modern hair or shoes, no gaps, no clipping in idle, run, L1, H1, MU, MF; the silhouette is different from all other heroes; hero card saved. Report in 10 lines to your lead or `main`.

## Look rules after the first hero cards (02:35, lead)
1. **Faces:** these are Han Chinese heroes of the third century. Use only East Asian base faces from the body list. If only a few fit, vary them with face shape (jaw, cheek, nose, brow, eye scale), age, skin tone, beard, scars, and brows. Never light eyes, never another ethnicity by accident. Zhurong and Meng Huo: southern, tanned, still East Asian.
2. **Women:** a woman's body and the dress of the brief, no armored man's cuirass, no heels. Beautiful, dignified, fully dressed.
3. **Beauty and dignity:** heroic proportions (about 7.5 to 8 heads), no comic items. Bad examples of tonight: top hat of Cao Cao (must be a low black official's cap or a general's helmet), toy tiger on Meng Huo's shoulder (must be a real tiger pelt), the mace head of Lu Xun (his weapon is a giant writing brush with a tuft of hair).
4. **Color:** the kingdom color plus one own color; dark metal, gold only on edges. No pink belts, no plain grey aprons: every large cloth needs pattern or embroidery.
5. **Hair:** full hair with volume that touches the head; hair strands must not float beside the face like boards.
6. Look at the card, the portrait, and the turntable, and compare them with the brief. Ask: would a fan of the Three Kingdoms know at once who this is?

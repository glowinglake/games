# tools/motion: capture to our 22-bone pose format

Owner: motion lead. Never starts Godot (ARCHITECTURE.md rule 1). Python runs as `python3 -I`; Blender only through `tools/slot.sh blender ...`.

## Pipeline
`retarget.py` reads clip specs (`tools/motion/clips/*.json`), asks background Blender (`extract_blender.py`) for the landmarks of each source clip
(cached in `tools/motion/cache/`), then `solve.py` (pure python) retargets by DIRECTIONS and ORIENTATIONS of the source bones onto our rig
(`rigmath.py` is a python port of `scripts/rig.gd`, same Euler math), `post.py` applies optional edits, `validate.py` checks the result.
Output: `next/game/data/motions/<name>.json` (30 fps). Preview sheets show OUR rig (colored, L = blue, R = red, green dot = planted foot) over the
source skeleton (gray, scaled to our body).

```
python3 -I tools/motion/retarget.py tools/motion/clips/<area>.json --preview /tmp/motion_prev_<area> [--only a,b] [--n 12]
python3 -I tools/motion/validate.py next/game/data/motions/<name>.json ...       # prints WARN lines; no arguments = all clips + rebuild index.json
python3 -I tools/motion/preview.py --stack /tmp/x.png /tmp/motion_prev_<area>/a.png /tmp/motion_prev_<area>/b.png   # several sheets in one image
python3 -I tools/motion/retarget.py --list-sources    # every usable source clip with its length
python3 -I tools/motion/hero_sheet.py <clip> ... --hero guan_yu [--face hit]   # the clips on the real skinned hero (Blender background) -> /tmp/motion_hero_sheets/*.jpg
python3 -I tools/motion/to_keys.py <clip> <t0> <t1> <n> [--speed S|--dur D] [--ik] [--feet] [--hands] [--face hit]   # move keys for hero authors
```
`--face hit` (to_keys, hero_sheet): `spin` counts from the body heading at the hand peak, not from the first key (boxing and dash clips turn the body 40-110 degrees).
Hero meshes that exist: see `next/game/assets/heroes/` (guan_yu has a polearm, zhao_yun a sword).

LOOK at the preview PNGs with the Read tool. Check: does the motion look like what its name says, is the gray source followed by the colored body,
do feet slide (green dots must stay put), does a loop wrap without a jump (validate.py `seam_excess`).

## Spec file = JSON list of clips
```
{"name": "walk", "src": "ual1:Walk_Loop", "loop": true, "tags": ["loco"], "note": "what it is", "use": "best use"}
```
| key | meaning |
|---|---|
| `src` | `ual1:<action>`, `ual2:<action>`, `accad:<file stem>` (Male2_*, Male1_*, Female1_*), `cmu:<id>` (e.g. `cmu:02_08`), `s100:<file stem>` |
| `frames` | `[first, last]` SOURCE frame numbers, inclusive. GLB packs: action frames (24 fps, from 0). ACCAD: 30 fps from 1. CMU: 120 fps, frame 1 is an added T-pose, start at 2 or later. 100STYLE: 60 fps. Default: whole clip |
| `loop` | `false` (default), `true` (the frame range is exactly one period), or `"auto"`: search the best seamless cycle inside `frames` near `period` seconds (use a full gait cycle = two steps, about 0.9 to 1.3 s for walks and runs) |
| `speed` | time scale, 1.3 = 30 percent faster. Root travel in metres stays, so m/s grows too. Use it to speed up slow capture |
| `mirror` | swap left and right |
| `root` | `smooth` (default for one-shot clips: root path = Gaussian-smoothed pelvis, `sigma` seconds, default 0.2), `uniform` (default for loops: constant velocity and heading; planted feet are locked to it), `exact` (root = pelvis exactly) |
| `plant` | `false` turns off foot locking (use for rolls, falls, anything where feet slide on purpose) |
| `reverse` | play backwards (e.g. get-up from a lie-down capture) |
| `hold_start`, `hold_end` | freeze the first/last pose for that many seconds (loop becomes false) |
| `react_dir` | degrees: turn the direction of a reaction (lean, recoil, steps) about the vertical axis while the body keeps facing forward. 0 = as captured, +90 = recoil toward the body's left. Makes side/back variants from one capture |
| `polearm` | `{"rear": "r"|"l", "pitch": 4, "reach_min": 0.38, "reach_max": 0.72}`: adds `ik` arrays (grip_r, grip_l, aim, reach per frame) for two-handed polearms, from the arm capture. The torso and legs stay the capture |
| `polearm.lateral` | degrees: keep the shaft within this yaw of the body's forward (thrusts: 20; boxing hand lines point 40-55 degrees across the body) |
| `spear` | `{"t_hit": s, "rear": "r", "t_in", "t_hold", "t_out", "lat", "reach_guard", "reach_hit", ...}`: SYNTHETIC spear thrust. Legs, pelvis and torso stay the capture (use ACCAD advance steps); the hands are placed by IK: rear hand from the hip to in front of the chest, front hand slides along a shaft that points where the chest faces (within `lat` degrees of forward), hit at `t_hit` of the output clip |
| `bake` | default true for clips with `ik`: writes ua/la/hand joint arrays that reproduce the IK wrists with plain FK (worst error in `meta.bake_err_cm`) |
| `react_gain` | number or `{"spine": [gx,gy,gz], "head", "pelvis_rot", "arms", "dip"}`: scale the deviation of a reaction from its start-to-end pose (light hits that do not read from the game camera) |
| `react_add` | `{"peak": 0.25, "spine": [-24,0,0], "head": [-17,0,0], "ua_l": [-30,0,45], "dip": 0.05}`: add a recoil (degrees, metres) that rises fast to `peak` (0..1 of the clip) and falls slowly. Needed when the capture itself barely moves |
| `settle` | `{"hold_s": 0.1, "back_s": 0.4}`: hold the last pose, then ease everything back to the first pose |
| `in_place` | remove root travel and turn (cheer that walks away) |
| `speed_mps` | in-place sources (UAL walk/run): force the travel speed instead of estimating it from the stance feet |
| `contact_h`, `contact_v` | planted-foot thresholds in metres and m/s (defaults 0.045, 0.55) |
| `ground` | source-unit height of the floor if a clip is offset (rare). Automatic: a clip with no planted foot that floats more than 2 cm is lowered (not for tags air/jump/fall/launch/roll/dodge/leap); `false` turns this off |
| `floor` | `false` turns off the floor clamp: frames with a horizontal torso (lying, getting up) lift the whole body until pelvis, spine and head do not sink into the floor (`meta.floor_lift_cm`) |
| `tags`, `note`, `use`, `arms` | free text copied into the clip (`arms`: "free" = the arms are the capture's, a hero may override them with its weapon pose) |

## Output clip (what Godot code reads)
`n` frames at `fps` 30, `loop` (n frames = one period, wrap to 0), `dur`. All per-frame arrays have length n.
`j`: {pelvis_rot, spine, head, ua_l, la_l, hand_l, ua_r, la_r, hand_r, ul_l, ll_l, ul_r, ll_r} = `[x,y,z]` degrees, keys of `Rig.solve`, rig level (NOT hero level).
`pelvis` = offset added to the neutral pelvis (0, 0.895, 0), root space, metres; `foot_l/foot_r` = ankle IK targets (planted ankle y = 0.102), `foot_rot_l/r`;
`contact_l/r` 0/1; `travel` = `[[x_left, z_forward]]` cumulative root path in the start-heading frame; `yaw` = degrees cumulative (left = positive);
`meta`: scale, root_mps, speed_factor, `peak` = {hand_l, hand_r, foot_l, foot_r, head: [time s, speed m/s]} (when the fastest point is: the hit time of a strike);
optional `ik` (polearm grips), `feet_ik` (false = the foot targets are not reachable by leg IK, e.g. lying or falling: use the FK leg angles `ul_*`, `ll_*` and ignore `foot_*`). `license`, `credit`, `src`, `tags`, `note`, `use` come with it.

## Rules for people adding clips
Add only your own spec file and the clips named in it. Do not edit the python files (ask the motion lead). Every clip must be judged by eye on its preview sheet; discard or fix clips that look wrong.
Names: lowercase, underscores. A spec file may be re-run at any time (it overwrites its own outputs).

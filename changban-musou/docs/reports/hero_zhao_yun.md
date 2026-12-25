# zhao_yun, phase A (moves), details

Base: the master as it stood at 00:04 (converted moves plus brief names/values applied by the lead). Result: `next/game/data/heroes/zhao_yun.json`.
Authoring helpers (not durable, in /tmp): `/tmp/hero_zhao_yun/work/{gen.py,kit.py,zy.py}`; baselines in `/tmp/hero_zhao_yun/sheets_base`, final sheets in `/tmp/hero_zhao_yun/sheets`.

## Unchanged (verified by diff against the 00:04 master)
dur, cancel, light/heavy links, lunge, armor, turn and every hit of L1-L4, L5, H1-H5, JL, JH, DA and MU, and the first hit of MF.

## Changed on purpose
- MU: loop [0.8, 2.25] -> [0.85, 2.25]. Hits then repeat exactly 0.20 s apart (the old seam had a 0.05 s double hit). Constant spin 1542.86 deg/s, so the seam pose, lift and IK are equal and spin differs by 2160 (checked by script).
- MF: second ring hit added as in the brief (t 0.67, ring r 11 / inner 8, dmg 15, knock 8, launch 6): total 75.

## Body mechanics (all moves)
- Hips lead: `pelvis_rot` and `spine` are derived from a torso yaw Y and a hip yaw H per key (the torso yaw of the old keys is kept; hips are less coiled than shoulders in the wind-up and fire first).
- Free hand: counterweight opposite the sword arm (aims at the target in wind-ups, swings back in cuts).
- Head looks at the target (counter-rotates the torso yaw).
- Sword roll `sword.z` = 84-92 on horizontal cuts: the edge leads (edge alignment at the hit 0.94-0.99, was 0.13-0.28 = flat leading).
- Foot IK (root space): stepping foot lands about 0.05 s after the hit, planted foot trails; after the last hit the feet do not move until the recovery. Pelvis height comes from FK knee bend (negative `lift` does nothing in PoseMath), so every IK key has legs bent enough to reach the targets (checked: IK error < 3 cm).
- Anticipation 0.075-0.085 s before the cuts (dip + coil + foot lift); follow-through key 0.07 s after the strike.
- Slams (H5, JH, MF): the pose is reached 0.02-0.03 s after the hit time (overdrive key), so the tip is still at 57-64 m/s at the hit instead of stopped; blade ends planted about 1.2 m ahead at 50 degrees.

## Per move: dur / first hit / hits (hit speed = tip speed at the hit, root space)
L1 0.46/0.16/1, L2 0.46/0.15/1, L3 0.52/0.20/1, L4 0.62/0.18/2, L5 0.40/0.14/1, H1 0.66/0.26/1, H2 0.64/0.24/1, H3 0.90/0.16/4, H4 0.80/0.34/1,
H5 1.05/0.52/1, JL 0.42/0.14/1, JH 0.95/0.42/1, DA 0.55/0.14/1, MU 2.25 (loop 0.85-2.25)/0.25/11, MF 1.05/0.55/2.
L5 Needle Thread: line hit from the master (r 4.6, w 0.9, dmg 14); draw to the right hip, long right step, straight arm.
Needle/ghost/gold effects: see `fx` lists (thrust_light L5 H1, crescent_light L3 L4 H4, crescent_up H2, crescent_diag DA, slash_ring L4 H3 MU, afterimage H1 H5 DA,
shock_ring crack_line dust_wave H5 JH, finisher finish_slam + quake + shock_ring in MF, power_up + charge_light in MU). Existing `sweep` and `slam` entries are kept.

## Checks
- `python3 tools/check/validate_data.py --hero zhao_yun`: 0 errors, 3 warnings (hero mesh/portrait/weapon mesh and empty appearance = phase B). No roster uniqueness or balance warning for zhao_yun.
- Pose sheets (pose_sheet.py) of all 15 moves, quarter + front, looked at. Numeric checks with rigpy (tip speed, edge alignment, floor penetration, IK reach, chain continuity).
- Not run: gdsim.py (does not exist), Godot (not needed).

## Weak points
- Lunge is metres per second of root motion, so feet slide in the world during the 0.15-0.2 s before the last hit (root-space IK cannot plant them).
- Spins (L4, H3, MU) keep the feet near the axis and pivot; no world planting.
- Chain pops: L5 -> L1 and heavy -> L1 switch the foot stance in about 0.05 s (0.3-0.6 m).
- Blade ends 0.2-0.33 m inside the ground on H5, JH, MF after the hit (intended as buried), no two-hand grip for the slams.
- `sword.z` roll assumes the weapon mesh has its flat on local X (the stand-in does); the phase-B mesh must keep that.
- H2 hit lands with the blade high (tip 3 m), as in the converted version.

# Pose contract (factory: rig.gd, pose_math.gd, fighter_body.gd, tools/preview/rigpy.py)

Reference implementation to start from: `next/game/scripts/hero.gd` (`_animate`, `_pose`, `POSES`, `GUARD`) and `rig.gd`.
`PoseMath` (scripts/battle/pose_math.gd, RefCounted, static functions, NO nodes, so gdsim can run it) and `tools/preview/rigpy.py`
(numpy) must give the same numbers. `tools/check/gdsim.py` compares them.

## Joints (degrees, `[x, y, z]`, Godot Euler default order YXZ, `Rig.eul`)
`spine head ua_r la_r ua_l la_l ul_r ll_r ul_l ll_l` as in hero.gd, plus
`sword` (x = wrist-and-weapon pitch, z = roll of the right hand weapon), `sword_l` (same for the left weapon), `hand_r`, `hand_l` (extra wrist rotation added to the wrist derived from `sword`),
`pelvis_rot` (added to the pelvis rotation that `spine` already drives), `toe_l`, `toe_r`.
Arm X negative = arm forward and up. Knee X positive = bend. Spine X positive = bend forward.
Optional IK (metres, root space, authored for a height 1.0 body and multiplied by `body.scale`): `grip_r`, `grip_l` (palm centres),
`aim` (unit direction of the held shaft, default `[0,0,1]`), `reach` (distance of the left palm from `grip_r` along `aim`, makes `grip_l`),
`pole_r`, `pole_l` (elbow hint), `foot_l`, `foot_r` (ankle targets), `foot_rot_l`, `foot_rot_r`.

## Interpolation: `PoseMath.joints(keys, t, base) -> Dictionary`
`keys`: move `keys` array sorted by `t`: `{"t","spin","lift","pose":{joint:[...]}}`. `base`: guard_pose (hero json). A joint missing in a key takes the `base` value.
`i` = last key with `key.t <= t` (clamped to size-2); `f = clamp((t - t_i) / (t_i+1 - t_i), 0, 1)`; `spin` is linear in `f`; everything else uses `f' = smoothstep(f)`.
IK joints (`grip_*`, `foot_*`, `aim`, `reach`): IK weight `w` = 1 when both keys (after merge with base) have it, `f'` when only the next key has it, `1 - f'` when only this key has it.
The FK pose is solved first; the IK target is `lerp(FK result, target, w)` per limb.
Returns `{"j": {joint: Vector3 or float...}, "spin": float, "lift": float, "ik": {name: w}}`. `t` past the last key holds the last key.

## Solve: `PoseMath.solve(rig, j, opts) -> void` fills `rig.g` (bone transforms in root space)
1. Map joints exactly as hero.gd `_pose()` (`pelvis_rot` = spine.x*0.16, spine.y*0.30; spine = x*0.84, y*0.70, z; wrist from `sword.x`; etc.).
2. First `rig.solve` (FK), measure feet, ground the lower foot (`rig.ground`), apply `lift` as pelvis height (feet stay planted unless lift > 0.35 releases them, as hero.gd `_ground`).
3. IK pass as above, second `rig.solve`.
`opts`: `{"gait": 0..1, "phase": radians, "lift": m, "grounded": bool}`; the run cycle overlay is the one in hero.gd `_pose` (uses `CrowdAnim.steps`).
`Rig._init(bones: Array = [], ankle := 0.102)` takes the hero's own `bones` from its json so every body works; `Rig.new()` without arguments keeps the old hero (crowd_anim.gd relies on it).

## Weapons
Weapon mesh origin = right palm grip point, blade/shaft along +Z. The weapon transform in FK = `hand_r * Transform3D(eul(sword.x - wrist, 0, sword.z), (0.022, -0.088, 0.004))`; in IK (`grip_r` set) the weapon basis follows the hand basis (hand Z = `aim`).
Second weapon (`dual`, `weapon.model.left`): same with `hand_l`, `sword_l`, mirrored x offset (-0.022). Two-hand stance: `grip_l = grip_r + aim * reach`, left hand basis Z = `aim`.
Stances (hero json `stance`): `one two dual bow fist fan caster`. They set defaults for hand styles (`grip`, `fist`, `open`, `pinch`) baked into the mesh by the factory (`body.hands`).
Bow: the bow is held by the LEFT hand (palm at `grip_l`, `aim` = bow axis, usually up), right hand pulls the string: `pull` joint (0..1) moves the right palm from the bow grip toward the cheek; arrows are the engine's.

## State -> pose (fighter_body.gd), same priority as hero.gd `_animate`
dead > down/getup > react (hit, launch, break, stun) > dodge > airborne (not in a move) > guard > move > locomotion (idle/run). The defaults for guard, react, dodge, air, run and idle poses come from
`PoseMath.DEFAULTS` (hero.gd values) and are overridden by the hero json `guard_pose`, `run_pose`, `idle_pose`.

## Added by runtime (2026-12-23)
* IK joints may stand in `key.pose` or in `key.ik` (both are read, `pose` wins). Same for `guard_pose`.
* New scalar joint `wlen` (1 = full): the weapon is scaled along its shaft from the palm (0.3 to 1.0). A key that does not name it means 1.
* Negative `lift` is NOT used (as in hero.gd: only `lift > 0` raises the pelvis, `lift > 0.35` releases the feet). Hero authors: use deep FK knees with wide `foot_l/foot_r` IK for a squat.
* `pelvis_rot` is blended on the nearest equivalent angle (a flip that ends at 360 does not unroll). Other joints blend as given.
* Joint blending between two states (guard -> run, move -> idle): the FK joints lerp, IK joints fade in and out with a weight (`PoseMath.mix`), so a move with IK blends to an FK pose without a jump.
* State -> pose, who draws what: `move` = the hero keys; `free` = idle pose and run overlay (gait) of hero.gd; `guard`, `dodge`, `air` = the hero.gd procedural poses (two-handed stances block with `grip_r aim reach` across the body); `react`, `launch`, `down`, `getup`, `stun`, `dead`, `win`, `intro` = captured clips
  `hit_f/b/l/r`, `knockback` -> `air_fall`, `knockdown_back/front/side`, `getup_back/roll`, `guard_break` -> `stun_loop`, `death_1..8`, `victory_1..4`, `taunt_1..4` of `data/motions`; the weapon keeps the grip angle of `guard_pose.sword`. Falling clips move the body by the clip `travel` and `yaw`.
* Walk and run (`free`, speed > 0.4, on the ground): the captured clips `walk` (speed below 3.2, cycle by distance) and `run` (cycle by the engine `phase`) drive legs, pelvis, spine and head with foot IK; arms and weapon stay with the hero pose. `USE_CLIP_LOCO` / `USE_CLIP_DODGE` at the top of fighter_body.gd switch back to the hero.gd procedural run and dodge. Dodge uses `dodge_f` stretched to the engine dodge time.
* Level of detail (`FighterBody.lod` = the larger of two levels): by camera distance (`LOD_DIST` 14 m, 35 m) and by rank among all bodies (`RANK_LIMIT` 2, 6: only the 2 nearest may be level 0, only the 6 nearest level 1 or better, the rest is level 2; re-ranked every 0.2 s); 3 = not in the camera frustum (nothing solved, only the trail ages).
  Level 0: cape 7 x 9, 32 Hz solver drawn interpolated, all small cloth; level 1: cape 5 x 7, 32 Hz; level 2: cape 4 x 5 at 21 Hz, ribbons and tassels hidden, pose solved every 3rd frame (level 1: every 2nd). Constants `CAPE_GRID CLOTH_STEP CLOTH_ITER POSE_STRIDE` at the top of fighter_body.gd. The cape shader (`cape.gdshader`) draws a 7 x 9 grid from the solver points.
* Hit front (`hit_f`) gets an additive lean on spine and head (the captured flinch alone is too weak to read).

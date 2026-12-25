# MOTIONS: captured and keyframed body motion on our 22-bone rig

Owner: motion lead (`tools/motion/**`, `next/game/data/motions/**`). Pipeline details and every spec key: `tools/motion/README.md`.
161 clips, 30 fps, all retargeted by `tools/motion/retarget.py` from CC0 / CC BY captures (credits at the end, also in `assets/CREDITS.md`).
Index with durations, hit times and speeds: `next/game/data/motions/index.json`. Preview sheets (our rig in colour over the gray source skeleton, green dot = planted foot):
`docs/motions_previews/<name>.png` (stick figure rig). A sample of 32 clips is also rendered on the real skinned hero (zhao_yun with sword; the polearm and spear clips on guan_yu with his glaive, thrust_1 and sweep with `--face hit`; via `tools/preview/pose_sheet.py`): `docs/motions_previews/hero_<name>.jpg`, listed in the tables. Render more with `tools/motion/hero_sheet.py` (see below).

## Using a clip in code (already implemented in `PoseMath.clip` and `PoseMath.clip_pose`)
Every array has `n` entries, `fps` = 30. Pose keys are exactly the keys of `Rig.solve`:
`j` = {pelvis_rot, spine, head, ua_l, la_l, hand_l, ua_r, la_r, hand_r, ul_l, ll_l, ul_r, ll_r} (degrees, rig level: `spine` is the whole spine, `pelvis_rot` separate), `pelvis` = offset
added to the neutral pelvis (0, 0.895, 0), `foot_l/foot_r` = ankle IK targets with `foot_rot_l/r` (root space, planted ankle y = 0.102), `contact_l/r` (0/1, planted),
`travel` = [x_left, z_forward] cumulative root path and `yaw` = degrees cumulative (left = positive), both relative to the clip start; `loop` = the n frames are one period;
`dur` = n/30 for loops and (n-1)/30 otherwise. With `foot_*` present the Rig does leg IK: do not call `ground()`, the pelvis height is already absolute (jumps and crouches included).
`feet_ik: false` (3 clips: panic_run, panic_run_b, run_female) = the foot targets are 8 to 12 cm off what the legs can reach; use the FK leg angles of the clip instead.
Joint angles are Godot YXZ Euler triples chosen for continuity: values beyond +-180 appear when an arm keeps turning (victory, cheer, spins); that is the same rotation, not an error.
`ik` (polearm clips only) = per-frame `grip_r`, `grip_l`, `aim`, `reach` in the same keys and units as move data. `meta.peak` = {hand_l, hand_r, foot_l, foot_r, head: [time s, speed m/s]}: the fastest moment, i.e. the hit time of a strike.
Root motion: loops have a constant velocity (`meta.root_mps`), so a fighter moving at that speed has planted feet that do not slide. If your gameplay speed differs, scale the playback rate by v / `root_mps`.
Foot sliding is solved against the clip's own `travel` and `yaw`: a hit reaction or fall that is played without applying them will slide its feet by design.

## Hero authors: `tools/motion/to_keys.py`
`python3 -I tools/motion/to_keys.py <clip> <t0> <t1> <n> [--speed S | --dur D] [--ik] [--feet] [--hands] [--face hit]` prints `n` move keys (ARCHITECTURE 4.1 format: `t, spin, lift, pose`)
for the clip range, at hero level (spine split inverted), with time scaling. Example: `to_keys.py strike_slash_hr 0.05 0.5 5 --dur 0.4`. Then exaggerate (bigger angles, shorter times) and add the weapon path (`sword`, `hand_r`).
`--ik` adds `grip_r grip_l aim reach` of polearm clips, `--feet` adds foot IK targets. `--face hit` measures `spin` from the body heading at the strongest hand peak instead of the first key: boxing-derived strikes (`strike_pole_thrust_1`, `strike_pole_sweep`, `strike_punch_*`) turn the body 40-60 degrees during the blow and `strike_pole_stab_low`/`strike_thrust_sword` start with a 110-degree wind-up twist, so without it the strike goes sideways. The first key then has a non-zero spin (the hero starts turned).
The note of each strike says where its hit is; the helper prints the hand peak times to stderr.
Check a clip on a real hero mesh (Blender background, no Godot): `python3 -I tools/motion/hero_sheet.py <clip> ... --hero guan_yu [--face hit]` writes jpg sheets to /tmp/motion_hero_sheets.

## Naming and mapping
Locomotion `idle_* walk run run_fast run_b run_back strafe_* march start_run stop_* turn_* combat_step_*`, air `jump_start jump_air jump_land air_fall roll dodge_*`, reactions `hit_* stagger_* stun_loop knockback knockdown_* lying_* getup_*`,
`death_1..8`, `block_raise block_hold block_hit guard_break`, `strike_*`, emotes `victory_* taunt_* cheer_* command_* panic_* defeat_kneel surrender salute bow_greet laugh`. A suffix `_b`, `_c` = another variant, `_l` or `_m` = mirrored.
Hits from the four sides: `hit_f` front, `hit_b` back, `hit_l` left, `hit_r` right (the body jerks away from the blow). Several are made with `react_dir`, which turns the recoil of one capture while the body keeps facing forward.



## Locomotion and idles (49)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| carry_walk | 1.33 | yes | 0.9 |  | ual2:Walk_Carry_Loop [0-48] x1.50 | **good**. walk with something held against the chest | docs/motions_previews/carry_walk.png |
| combat_step_b | 0.47 |  | 2.8 |  | accad:Male2_E6_QuickRetreat [62-100] x2.71 | Boxer retreat step **Use:** combat step back | docs/motions_previews/combat_step_b.png |
| combat_step_f | 0.50 |  | 2.0 |  | accad:Male2_E4_QuickAdvance [18-50] x2.13 | Boxer advance step **Use:** combat step forward | docs/motions_previews/combat_step_f.png |
| combat_step_l | 0.50 |  | 0.9 |  | accad:Male2_E9_SideStepLeft [12-50] x2.53 | Boxer side step left **Use:** combat step left | docs/motions_previews/combat_step_l.png |
| combat_step_r | 0.50 |  | 0.9 |  | accad:Male2_E9_SideStepLeft [12-50] x2.53 | Boxer side step left, mirrored to the right **Use:** combat step right | docs/motions_previews/combat_step_r.png |
| crouch_walk | 1.33 | yes | 0.9 |  | ual1:Crouch_Fwd_Loop [0-48] x1.50 | Crouched walk **Use:** sneak | docs/motions_previews/crouch_walk.png |
| idle_1h | 1.67 | yes | 0.0 |  | ual1:Sword_Idle [0-40] x1.00 | **good**. One-handed sword combat idle, low stance with weight bob **Use:** 1h sword idle | docs/motions_previews/idle_1h.png , on the real hero: docs/motions_previews/hero_idle_1h.jpg |
| idle_2h | 2.27 | yes | 0.1 |  | accad:Male2_D16_SwitchStanceMore [72-140] x1.00 | Staggered wide fighting stance, low weight, for two-handed weapons **Use:** 2h / polearm idle (hero overrides arms) | docs/motions_previews/idle_2h.png |
| idle_alert | 3.33 | yes | 0.0 |  | accad:Male2_A2_Sway [1-400] x1.00 | Soldier waiting, weight shifts **Use:** soldier / officer waiting idle | docs/motions_previews/idle_alert.png |
| idle_bored | 2.80 | yes | 0.0 |  | accad:Female1_D2_Wait [300-700] x1.00 | waiting, hunched, arm fidgets | docs/motions_previews/idle_bored.png |
| idle_female | 1.73 | yes | 0.0 |  | accad:Female1_D2_Wait [1-600] x1.00 | Female weight-shift idle **Use:** female hero idle | docs/motions_previews/idle_female.png |
| idle_fold_arms | 2.50 | yes | 0.0 |  | ual2:Idle_FoldArms_Loop [0-60] x1.00 | arms folded | docs/motions_previews/idle_fold_arms.png |
| idle_guard_spear | 2.60 | yes | 0.0 |  | s100:March_ID [1-1805] x1.00 | upright at attention, arms at the sides | docs/motions_previews/idle_guard_spear.png |
| idle_lantern | 2.50 | yes | 0.0 |  | ual2:Idle_Lantern_Loop [0-60] x1.00 | right arm held out holding a lantern | docs/motions_previews/idle_lantern.png |
| idle_lean | 2.50 | yes | 0.0 |  | ual2:Idle_Rail_Loop [0-60] x1.00 | leans forward on a rail, elbows resting (needs a rail at hip height) | docs/motions_previews/idle_lean.png |
| idle_look | 3.33 | yes | 0.0 |  | accad:Male2_A4_LookAround [100-500] x1.00 | **good**. Wary standing look-around loop (ACCAD CC BY 3.0). **Use:** guard looking around | docs/motions_previews/idle_look.png |
| idle_proud | 1.80 | yes | 0.0 |  | s100:Proud_ID [1-1559] x1.00 | upright, chest out, breathing | docs/motions_previews/idle_proud.png |
| idle_relaxed | 3.13 | yes | 0.0 |  | s100:Neutral_ID [1-2103] x1.00 | neutral relaxed stand | docs/motions_previews/idle_relaxed.png |
| idle_sit_down | 1.67 | yes | 0.0 |  | ual1:Sitting_Idle_Loop [0-40] x1.00 | **good**. seated, hands on the thighs (needs a seat at about 0.5 m) | docs/motions_previews/idle_sit_down.png |
| idle_sit_talk | 2.93 | yes | 0.0 |  | ual1:Sitting_Talking_Loop [0-70] x0.99 | **good**. seated, talking with the hands (needs a seat) | docs/motions_previews/idle_sit_talk.png |
| idle_slump | 2.13 | yes | 0.0 |  | s100:Depressed_ID [1-2320] x1.00 | slumped, head forward | docs/motions_previews/idle_slump.png |
| idle_stretch | 2.67 | yes | 0.0 |  | accad:Male2_A3_SwingArms [1-320] x1.00 | arm swing stretch | docs/motions_previews/idle_stretch.png |
| idle_talk | 2.93 | yes | 0.0 |  | ual1:Idle_Talking_Loop [0-70] x0.99 | small talking gestures, forearms forward | docs/motions_previews/idle_talk.png |
| idle_talk_b | 3.00 | yes | 0.0 |  | accad:Female1_D3_ConversationGestures [300-480] x1.00 | Animated conversation gestures loop (ACCAD CC BY 3.0). **Use:** talking officer or villager | docs/motions_previews/idle_talk_b.png |
| idle_torch | 1.27 | yes | 0.0 |  | ual1:Idle_Torch_Loop [0-30] x0.99 | left arm holds a torch out to the side | docs/motions_previews/idle_torch.png |
| idle_unarmed | 1.60 | yes | 0.0 |  | accad:Male2_E8_Bounce [20-215] x1.00 | Boxer ready bounce, fists up, wide planted stance **Use:** unarmed / fist heroes idle | docs/motions_previews/idle_unarmed.png |
| idle_wide | 1.40 | yes | 0.0 |  | s100:Heavyset_ID [1-1933] x1.00 | arms held away from the body, heavy stance | docs/motions_previews/idle_wide.png |
| march | 0.70 | yes | 1.3 |  | s100:March_FW [600-1800] x1.52 | Soldier march **Use:** soldier march | docs/motions_previews/march.png |
| panic_idle | 1.33 | yes | 0.0 |  | ual2:Zombie_Idle_Loop [0-32] x1.00 | **good**. Hunched agitated sway loop (UAL2 CC0). **Use:** panicking soldier | docs/motions_previews/panic_idle.png |
| panic_run | 0.47 | yes | 2.7 |  | s100:Rushed_FR [1500-2300] x1.36 | **weak**: moves only 1.7-2.8 m/s: scale playback by v / `root_mps` when soldiers flee faster. `feet_ik` false: skip foot IK. hunched hurried run, arms bent and pumping **Use:** fleeing soldier | docs/motions_previews/panic_run.png |
| panic_run_b | 0.50 | yes | 2.8 |  | s100:Angry_FR [1500-2300] x1.27 | `feet_ik` false: skip foot IK. angry-style hunched hurried run, torso twisting **Use:** fleeing soldier, variant | docs/motions_previews/panic_run_b.png |
| panic_run_c | 0.70 | yes | 1.7 |  | s100:Heavyset_FR [2300-2950] x1.24 | heavy stooped run, arms held out from the body **Use:** fleeing soldier, variant | docs/motions_previews/panic_run_c.png |
| run | 0.93 | yes | 5.0 |  | ual1:Jog_Fwd_Loop [0-22] x0.98 | Athletic run loop, forward lean **Use:** run 5 m/s | docs/motions_previews/run.png |
| run_b | 0.60 | yes | 4.4 |  | accad:Male2_C3_Run [1-58] x1.28 | Male2 mocap run, sped up **Use:** run variant | docs/motions_previews/run_b.png |
| run_back | 0.53 | yes | 3.7 |  | accad:Male2_C7_RunBackwards [1-78] x1.25 | Backwards run **Use:** run backwards | docs/motions_previews/run_back.png |
| run_fast | 0.73 | yes | 6.5 |  | ual1:Jog_Fwd_Loop [0-22] x1.25 | **good**. Athletic run loop at 1.3x speed (no foot skating at 6.5 m/s) **Use:** sprint 6.5 m/s | docs/motions_previews/run_fast.png , on the real hero: docs/motions_previews/hero_run_fast.jpg |
| run_female | 0.67 | yes | 4.7 |  | accad:Female1_C27_CrouchToRun1 [58-82] x1.20 | **weak**: weak: moves little and has no usable foot targets (`feet_ik` false). `feet_ik` false: skip foot IK. Female run (steady part of crouch-to-run) **Use:** female run variant | docs/motions_previews/run_female.png |
| start_run | 0.60 |  | 2.3 |  | accad:Male1_C01_StandToRun [38-72] x1.89 | Stand to run acceleration **Use:** start sprint | docs/motions_previews/start_run.png |
| stop_run | 0.57 |  | 1.7 |  | accad:Male2_C2_RunToStand [20-62] x2.47 | Run to stand **Use:** stop from run | docs/motions_previews/stop_run.png |
| stop_walk | 0.57 |  | 0.7 |  | accad:Male2_B2_WalkToStand [265-401] x2.00 | Walk to stand **Use:** stop from walk | docs/motions_previews/stop_walk.png |
| strafe_run_l | 0.50 | yes | 1.4 |  | s100:Neutral_SR [600-1500] x1.40 | **weak**: weak: moves only 1.4 m/s. Side step run to the left **Use:** strafe left run | docs/motions_previews/strafe_run_l.png |
| strafe_run_r | 0.50 | yes | 1.4 |  | s100:Neutral_SR [600-1500] x1.40 | **weak**: weak: moves only 1.4 m/s. Side step run to the right (mirror) **Use:** strafe right run | docs/motions_previews/strafe_run_r.png |
| strafe_walk_l | 0.63 | yes | 1.0 |  | s100:Neutral_SW [600-1500] x2.00 | Side step walk to the left **Use:** strafe left walk | docs/motions_previews/strafe_walk_l.png |
| strafe_walk_r | 0.63 | yes | 1.0 |  | s100:Neutral_SW [600-1500] x2.00 | Side step walk to the right (mirror) **Use:** strafe right walk | docs/motions_previews/strafe_walk_r.png |
| turn_l_90 | 0.63 |  | 2.4 |  | accad:Male2_B9_WalkTurnLeft90 [66-122] x2.95 | Walking turn 90 left **Use:** turn left | docs/motions_previews/turn_l_90.png |
| turn_r_90 | 0.63 |  | 2.7 |  | accad:Male2_B12_WalkTurnRight90 [62-116] x2.84 | Walking turn 90 right **Use:** turn right | docs/motions_previews/turn_r_90.png |
| walk | 0.77 | yes | 2.1 |  | accad:Male2_B3_Walk [1-531] x1.30 | **good**. Natural male walk, sped up **Use:** walk 2 m/s | docs/motions_previews/walk.png , on the real hero: docs/motions_previews/hero_walk.jpg |
| walk_back | 0.80 | yes | 1.7 |  | accad:Male2_B5_WalkBackwards [1-190] x1.29 | Backwards walk **Use:** walk backwards | docs/motions_previews/walk_back.png |
| walk_female | 0.73 | yes | 1.8 |  | accad:Female1_B03_Walk1 [1-230] x1.73 | Female walk **Use:** female walk | docs/motions_previews/walk_female.png |

## Air and dodges (9)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| air_fall | 2.00 | yes | 0.0 |  | ual2:NinjaJump_Idle_Loop [0-48] x1.00 | **weak**: weak: nearly static pose. Tucked fall pose **Use:** falling | docs/motions_previews/air_fall.png |
| dodge_b | 0.47 |  | 2.6 |  | accad:Male2_E6_QuickRetreat [62-98] x2.57 | Quick retreat **Use:** dodge back | docs/motions_previews/dodge_b.png |
| dodge_f | 0.47 |  | 5.1 |  | ual2:Sword_Dash_RM [2-26] x2.14 | **good**. Low forward dash **Use:** dodge forward | docs/motions_previews/dodge_f.png |
| dodge_l | 0.50 |  | 1.3 |  | accad:Male2_C24_QuickSidestepLeft [3-36] x2.20 | Quick side step left **Use:** dodge left | docs/motions_previews/dodge_l.png |
| dodge_r | 0.50 |  | 1.2 |  | accad:Male2_C25_QuickSidestepRight [3-36] x2.20 | Quick side step right **Use:** dodge right | docs/motions_previews/dodge_r.png |
| jump_air | 2.50 | yes | 0.0 |  | ual1:Jump_Loop [0-60] x1.00 | **weak**: weak: nearly static pose. Held air pose, one knee tucked **Use:** jump hold | docs/motions_previews/jump_air.png |
| jump_land | 0.53 |  | 0.1 |  | ual1:Jump_Land [0-16] x1.25 | Landing absorb **Use:** land | docs/motions_previews/jump_land.png |
| jump_start | 0.47 |  | 0.2 |  | ual1:Jump_Start [0-12] x1.07 | Take-off crouch and push **Use:** jump | docs/motions_previews/jump_start.png |
| roll | 0.80 |  | 5.2 |  | ual1:Roll_RM [0-35] x1.82 | **good**. Forward dodge roll **Use:** dodge roll | docs/motions_previews/roll.png , on the real hero: docs/motions_previews/hero_roll.jpg |

## Hits, stagger, falls, lying, get-up (18)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| getup_back | 1.53 |  | 0.1 |  | ual2:LayToIdle [0-37] x1.00 | **good**.  | docs/motions_previews/getup_back.png , on the real hero: docs/motions_previews/hero_getup_back.jpg |
| getup_front | 1.40 |  | 0.1 |  | ual2:LayToIdle [0-37] x1.10 | Push up from the ground to standing (UAL2 CC0). **Use:** get up | docs/motions_previews/getup_front.png |
| getup_roll | 0.87 |  | 0.2 |  | ual1:Roll [12-44] x1.11 |  | docs/motions_previews/getup_roll.png |
| hit_b | 0.60 |  | 0.7 |  | accad:Male2_E22_DuckRight [22-54] x1.78 | `feet_ik` false: skip foot IK. pitches forward and bends the knees, from a hit behind Recoil doubled (react_gain 2). **Use:** hit from behind | docs/motions_previews/hit_b.png |
| hit_f | 0.37 |  | 0.0 |  | ual1:Hit_Chest [0-8] x0.91 | **good**. Hit_Chest flinch plus an added recoil: chest and head rock back about 24 / 17 degrees, free arm thrown out, 5 cm dip (the capture alone moved 4 degrees). **Use:** light hit front | docs/motions_previews/hit_f.png , on the real hero: docs/motions_previews/hero_hit_f.jpg |
| hit_head | 0.40 |  | 0.0 |  | ual1:Hit_Head [0-10] x1.04 | **good**. Hit_Head flick plus an added recoil: head snaps back about 26 degrees, chest 14 degrees. **Use:** hit to the head | docs/motions_previews/hit_head.png , on the real hero: docs/motions_previews/hero_hit_head.jpg |
| hit_heavy_f | 0.60 |  | 0.0 |  | ual1:Hit_Chest [0-8] x0.71 | **good**. UAL1 Hit_Chest slowed to x0.7 with a large added recoil: chest back about 40 degrees, head 28, both arms thrown out, 10 cm dip; recovers to the guard pose. (The first plan, UAL2 Hit_Knockback, is a full fall: it lies down by 0.3 s.) **Use:** heavy hit from the front | docs/motions_previews/hit_heavy_f.png , on the real hero: docs/motions_previews/hero_hit_heavy_f.jpg |
| hit_l | 0.60 |  | 0.8 |  | accad:Male2_E22_DuckRight [20-52] x1.78 | body jerks to its right (boxer lean), from a left hit Recoil doubled (react_gain 2). **Use:** hit from the left | docs/motions_previews/hit_l.png , on the real hero: docs/motions_previews/hero_hit_l.jpg |
| hit_r | 0.60 |  | 0.4 |  | accad:Male2_E21_DuckLeft [14-46] x1.78 | body jerks to its left, from a right hit Recoil doubled (react_gain 2). **Use:** hit from the right | docs/motions_previews/hit_r.png |
| knockback | 0.97 |  | 2.7 |  | ual2:Hit_Knockback_RM [0-20] x0.86 |  | docs/motions_previews/knockback.png |
| knockdown_back | 0.83 |  | 0.1 |  | ual2:Hit_Knockback [0-20] x1.00 | **good**.  | docs/motions_previews/knockdown_back.png , on the real hero: docs/motions_previews/hero_knockdown_back.jpg |
| knockdown_front | 0.93 |  | 0.1 |  | ual2:Hit_Knockback [0-20] x0.89 | Hit knockback falling forward/down (UAL2 CC0). **Use:** knockdown | docs/motions_previews/knockdown_front.png |
| knockdown_side | 0.97 |  | 0.1 |  | ual2:Hit_Knockback [0-20] x0.86 | Sideways hit knockback fall (UAL2 CC0). **Use:** knockdown side | docs/motions_previews/knockdown_side.png , on the real hero: docs/motions_previews/hero_knockdown_side.jpg |
| lying_back | 1.80 | yes | 0.0 |  | ual2:Hit_Knockback [17-20] x0.07 |  | docs/motions_previews/lying_back.png , on the real hero: docs/motions_previews/hero_lying_back.jpg |
| lying_front | 1.03 | yes | 0.0 |  | accad:Male2_A9_Lie [10-90] x1.00 | Lying prone breathing loop (ACCAD CC BY 3.0). **Use:** lying loop | docs/motions_previews/lying_front.png |
| stagger_1 | 1.07 |  | 0.0 |  | ual2:Idle_Shield_Break [0-26] x1.02 | **good**. Shield-break stagger: torso twists about 60 degrees and the head follows; bend and arms boosted (react_gain). | docs/motions_previews/stagger_1.png , on the real hero: docs/motions_previews/hero_stagger_1.jpg |
| stagger_2 | 0.83 |  | 1.4 |  | accad:Male2_E6_QuickRetreat [58-92] x1.36 | **ok**: backward stumble, arms thrown out, reads from far away. Two retreat steps of a boxer (ACCAD E6 QuickRetreat) with an added strong backward lean, head up and arms thrown out. **Use:** stumble back | docs/motions_previews/stagger_2.png , on the real hero: docs/motions_previews/hero_stagger_2.jpg |
| stun_loop | 1.33 | yes | 0.0 |  | ual2:Zombie_Idle_Loop [0-32] x1.00 | **good**.  | docs/motions_previews/stun_loop.png |

## Deaths (8)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| death_1 | 2.40 |  | 0.2 |  | ual1:Death01 [0-58] x1.01 |  | docs/motions_previews/death_1.png |
| death_2 | 2.40 |  | 0.2 |  | ual1:Death01 [0-58] x1.01 | **good**. Stagger and collapse death (UAL1 CC0, mirrored). **Use:** death | docs/motions_previews/death_2.png , on the real hero: docs/motions_previews/hero_death_2.jpg |
| death_3 | 2.40 |  | 0.5 |  | accad:Male1_A8_CrouchToLie [25-190] x2.29 | Drop down and collapse to the ground (ACCAD CC BY 3.0). **Use:** death | docs/motions_previews/death_3.png , on the real hero: docs/motions_previews/hero_death_3.jpg |
| death_4 | 2.20 |  | 0.1 |  | accad:Male2_A8_CrouchToLie [20-165] x2.20 | Drop to crouch then collapse flat (ACCAD CC BY 3.0). **Use:** death | docs/motions_previews/death_4.png |
| death_5 | 1.20 |  | 2.2 |  | ual2:Hit_Knockback_RM [0-20] x0.69 | **good**.  | docs/motions_previews/death_5.png , on the real hero: docs/motions_previews/hero_death_5.jpg |
| death_6 | 1.93 |  | 0.2 |  | ual1:Death01 [0-58] x1.25 |  | docs/motions_previews/death_6.png |
| death_7 | 1.30 |  | 0.1 |  | ual2:LayToIdle [0-37] x1.19 |  | docs/motions_previews/death_7.png , on the real hero: docs/motions_previews/hero_death_7.jpg |
| death_8 | 2.43 |  | 0.1 |  | accad:Female1_A08_CrouchToLie [25-185] x2.19 | Fold down and collapse to the ground (ACCAD CC BY 3.0). **Use:** death | docs/motions_previews/death_8.png |

## Blocks (4)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| block_hit | 0.40 |  | 0.8 |  | accad:Male2_E18_BlockMiddleLow [22-44] x1.83 |  | docs/motions_previews/block_hit.png |
| block_hold | 0.87 | yes | 0.1 |  | accad:Male2_E17_BlockMiddleHigh [22-48] x1.00 | **good**.  | docs/motions_previews/block_hold.png |
| block_raise | 0.27 |  | 0.5 |  | accad:Male2_E17_BlockMiddleHigh [8-22] x1.75 |  | docs/motions_previews/block_raise.png |
| guard_break | 0.90 |  | 0.0 |  | ual2:Idle_Shield_Break [0-26] x1.20 |  | docs/motions_previews/guard_break.png |

## Strikes: sword (17)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| strike_air_slash | 1.40 |  | 0.7 | 0.50 | ual2:Sword_Regular_C [4-38] x1.01 | Jump with a turn, downward diagonal cut at the top of the jump, lands in a lunge. Hit at 0.50 s (right hand, 30.7 m/s). **Use:** jump slash | docs/motions_previews/strike_air_slash.png |
| strike_combo_3 | 1.57 |  | 1.2 | 1.00 | ual2:Sword_Regular_Combo [0-58] x1.54 | **good**. Three-cut chain: rising cut, horizontal back cut, leaping spin cut. Sped up from 3 s. Cuts land at 0.17 s (R hand), 0.47 s (R hand), 1.00 s (R hand). **Use:** three-cut light chain | docs/motions_previews/strike_combo_3.png |
| strike_cross_cut | 0.93 |  | 0.0 | 0.27 | ual1:Sword_Attack [3-28] x1.12 | **weak**: not for main strikes. Both hands cross: right hand cuts diagonally down to the left while the left hand rises across it (X of two blades, for dual-blade heroes). Same capture as slash_dr family, faster. Hit at 0.27 s (right hand, 26.5 m/s). **Use:** X cut with two blades | docs/motions_previews/strike_cross_cut.png |
| strike_heavy_overhead | 1.50 |  | 0.0 | 0.47 | ual1:Sword_Attack [3-30] x0.80 | Slow, big wind-up (arms wide and high), then a two-handed overhead chop with the shaft; same capture as strike_pole_overhead, slowed down. Hit at 0.47 s (right hand, 19.6 m/s). **Use:** heavy two-handed chop | docs/motions_previews/strike_heavy_overhead.png |
| strike_lunge_slash | 1.37 |  | 1.1 | 0.27 | ual1:Sword_Attack_RM [3-36] x1.01 | Wide wind-up, long forward lunge (about 1.4 m) with a downward diagonal cut, then recover. Hit at 0.27 s (right hand, 28.2 m/s). **Use:** long lunge cut | docs/motions_previews/strike_lunge_slash.png |
| strike_slash_dl | 0.53 |  | 1.2 | 0.20 | ual2:Sword_Regular_A [0-10] x1.04 | **weak**: not for main strikes. starts already in the wind-up of another move (pelvis 33 cm low at frame 0): blend in from the guard pose. Diagonal downward cut from high on the left to low right. Capture of the rising cut played backwards. Hit at 0.20 s (right hand, 30.8 m/s). **Use:** diagonal cut from the left | docs/motions_previews/strike_slash_dl.png |
| strike_slash_dr | 0.47 |  | 0.4 | 0.27 | ual2:Melee_Hook [0-11] x0.98 | Diagonal downward cut from high on the right, forward lunge, ends low. Hit at 0.27 s (right hand, 27.5 m/s). **Use:** diagonal cut from the right | docs/motions_previews/strike_slash_dr.png |
| strike_slash_dr_m | 0.47 |  | 0.4 | 0.27 | ual2:Melee_Hook [0-11] x0.98 | Mirror of strike_slash_dr: the LEFT hand cuts diagonally down from high left, lunge. Hit at 0.27 s (left hand, 27.5 m/s). **Use:** left-hand diagonal cut | docs/motions_previews/strike_slash_dr_m.png |
| strike_slash_hl | 0.73 |  | 0.1 | 0.23 | ual2:Sword_Regular_B [0-13] x1.02 | starts already in the wind-up of another move (pelvis 33 cm low at frame 0): blend in from the guard pose. Horizontal backhand cut: starts at the left, sweeps across to the right side, big follow-through turn to the right. Hit at 0.23 s (right hand, 25.0 m/s). **Use:** light sword cut from the left | docs/motions_previews/strike_slash_hl.png |
| strike_slash_hl_m | 0.73 |  | 0.1 | 0.23 | ual2:Sword_Regular_B [0-13] x1.02 | starts already in the wind-up of another move (pelvis 33 cm low at frame 0): blend in from the guard pose. Mirror of strike_slash_hl: the LEFT hand cuts from the right across to the left (forehand for the left hand). For left-hand or dual-blade heroes. Hit at 0.23 s (left hand, 25.0 m/s). **Use:** left-hand horizontal cut | docs/motions_previews/strike_slash_hl_m.png |
| strike_slash_hr | 0.67 |  | 0.1 | 0.33 | ual2:Sword_Regular_B [0-13] x1.02 | **weak**: not for main strikes: very deep lunge and a wide sweep. starts already in the wind-up of another move (pelvis 35 cm low at frame 0): blend in from the guard pose. Horizontal forehand cut from the right across to the left. Capture played backwards (follow-through becomes the wind-up). Hit at 0.33 s (right hand, 25.0 m/s). **Use:** light sword cut from the right | docs/motions_previews/strike_slash_hr.png , on the real hero: docs/motions_previews/hero_strike_slash_hr.jpg |
| strike_slash_overhead | 1.00 |  | 0.1 | 0.37 | ual2:OverhandThrow [0-24] x1.00 | One-hand overhead chop: arm goes up and back, then chops down in front with a big step. Hit at 0.37 s (right hand, 22.2 m/s). **Use:** single overhead chop | docs/motions_previews/strike_slash_overhead.png |
| strike_slash_up | 0.60 |  | 1.2 | 0.23 | ual2:Sword_Regular_A [0-10] x1.04 | Rising diagonal cut from low right up to high left, body turns left. Hit at 0.23 s (right hand, 30.8 m/s). **Use:** rising cut | docs/motions_previews/strike_slash_up.png |
| strike_slash_up_m | 0.60 |  | 1.2 | 0.23 | ual2:Sword_Regular_A [0-10] x1.04 | Mirror of strike_slash_up: the LEFT hand cuts a rising diagonal from low left to high right. Hit at 0.23 s (left hand, 30.8 m/s). **Use:** left-hand rising cut | docs/motions_previews/strike_slash_up_m.png |
| strike_spear_lunge | 1.23 |  | 1.7 | 0.67 | accad:Male2_E4_QuickAdvance [30-64] x1.10 | **ok**: as thrust_1, deeper step. ACCAD quick advance (second, longer step; no body turn) with an added forward lean and 8 cm dip for a lunge, and synthetic IK hands: the thrust arrives as the front foot lands, reach 0.78 m. **Use:** long lunging spear thrust | docs/motions_previews/strike_spear_lunge.png , on the real hero: docs/motions_previews/hero_strike_spear_lunge.jpg |
| strike_spin_slash | 1.60 |  | 0.9 | 0.53 | ual2:Sword_Regular_Combo [24-62] x0.99 | starts already in the wind-up of another move (pelvis 35 cm low at frame 0): blend in from the guard pose. Leap and full turn (yaw shows about 340 deg) ending in a low lunge cut. Third cut of the UAL combo. Hit at 0.53 s (right hand, 29.9 m/s). **Use:** spinning cut | docs/motions_previews/strike_spin_slash.png , on the real hero: docs/motions_previews/hero_strike_spin_slash.jpg |
| strike_thrust_sword | 1.40 |  | 2.6 | 0.27 | ual2:Sword_Dash_RM [0-34] x1.01 | **ok**: starts with a 110 degree wind-up twist, then a dash and lunge. Dash into a deep lunge with the sword arm fully extended forward (thrust). Root travels about 3 m. Hit at 0.27 s (right hand, 34.1 m/s). Starts with a 110 degree wind-up twist of the body (spin 0 -> 117 -> 0 in 0.5 s, genuine in the source), then dash and lunge. **Use:** lunging thrust | docs/motions_previews/strike_thrust_sword.png |

## Strikes: polearm (with `ik` grips) (7)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| strike_pole_overhead | 1.20 |  | 0.0 | 0.23 | ual1:Sword_Attack [3-32] x1.01 | **good**. Shaft raised high behind, then brought down diagonally in front with a lunge. Hit at 0.30 s (right hand, 22.8 m/s). **Use:** overhead smash | docs/motions_previews/strike_pole_overhead.png , on the real hero: docs/motions_previews/hero_strike_pole_overhead.jpg |
| strike_pole_spin | 1.60 |  | 0.9 | 0.53 | ual2:Sword_Regular_Combo [24-62] x0.99 | starts already in the wind-up of another move (pelvis 35 cm low at frame 0): blend in from the guard pose. Leap and full body turn with the shaft swung around (yaw shows the turn). Hit at 0.53 s (right hand, 29.9 m/s). **Use:** spinning polearm attack | docs/motions_previews/strike_pole_spin.png |
| strike_pole_stab_low | 1.40 |  | 2.6 | 0.27 | ual2:Sword_Dash_RM [0-34] x1.01 | **ok**: starts with a 110 degree wind-up twist, then a deep lunge, shaft forward and down. Dash into a deep lunge, shaft tip pointing forward and down (low stab). Root travels about 3 m. Hit at 0.27 s (right hand, 34.1 m/s). Starts with a 110 degree wind-up twist of the body (spin 0 -> 105 -> 0 in 0.5 s), then dash and deep lunge; the shaft points forward and down. Checked on the guan_yu mesh. **Use:** low stab / lunge | docs/motions_previews/strike_pole_stab_low.png , on the real hero: docs/motions_previews/hero_strike_pole_stab_low.jpg |
| strike_pole_sweep | 0.80 |  | 0.2 | 0.40 | accad:Male2_E5_HookLeft [16-46] x1.25 | **ok**: turns about 50 degrees; use `--face hit`. Horizontal shaft sweep from a hook punch: shaft swings across the front at chest height. Hit at 0.37 s (left hand, 11.3 m/s). Body turns about 50 degrees: use --face hit. **Use:** horizontal sweep | docs/motions_previews/strike_pole_sweep.png , on the real hero: docs/motions_previews/hero_strike_pole_sweep.jpg |
| strike_pole_thrust_1 | 0.90 |  | 0.2 | 0.40 | accad:Male2_E3_CrossLeft [8-40] x1.19 | **ok**: reads as a diagonal poke; use `--face hit`. Straight shaft thrust from a boxing cross (real mocap), small step, shaft angled forward-left. Hit at 0.43 s (left hand, 7.2 m/s). Body turns about 57 degrees during the blow and the extension is held to the end: use to_keys with --face hit and a range such as 0.15..0.6 s. Checked on the guan_yu mesh: reads as a diagonal poke. **Use:** spear thrust | docs/motions_previews/strike_pole_thrust_1.png , on the real hero: docs/motions_previews/hero_strike_pole_thrust_1.jpg |
| strike_pole_thrust_2 | 0.67 |  | 0.0 | 0.17 | ual1:Punch_Jab [0-16] x1.00 | **good**. Very quick shaft jab (game-style), almost no body motion. Hit at 0.17 s (left hand, 9.7 m/s). **Use:** fast spear poke | docs/motions_previews/strike_pole_thrust_2.png , on the real hero: docs/motions_previews/hero_strike_pole_thrust_2.jpg |
| strike_pole_thrust_3 | 1.00 |  | 0.0 | 0.27 | ual1:Punch_Cross [0-24] x1.00 | **good**. Shaft thrust with hip turn from a cross punch, right hand leads. Hit at 0.20 s (right hand, 9.4 m/s). **Use:** spear thrust with turn | docs/motions_previews/strike_pole_thrust_3.png , on the real hero: docs/motions_previews/hero_strike_pole_thrust_3.jpg |

## Strikes: unarmed (punches, elbow, palm, kicks) (19)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| strike_elbow | 0.73 |  | 0.1 | 0.27 | accad:Male2_Extended_1 [60-86] x1.18 | **weak**: not for main strikes. Bent-arm horizontal swing of the right elbow after a quick left jab (low amplitude: exaggerate). Hit at 0.27 s (right hand, 10.5 m/s). **Use:** elbow strike | docs/motions_previews/strike_elbow.png |
| strike_kick_axe | 1.07 |  | 0.6 | 0.50 | accad:Male2_G6_AxeKick [28-70] x1.31 | Right leg raised straight up, then chopped down (axe kick). Hit at 0.50 s (right foot, 12.6 m/s). **Use:** axe kick | docs/motions_previews/strike_kick_axe.png |
| strike_kick_combo | 1.47 |  | 0.0 | 0.30 | accad:Male2_Extended_3 [779-840] x1.39 | Kick, kick, and a turning kick in sequence (real mocap, sped up). Yaw shows the turn. Kicks land at 0.30 s (R foot), 0.60 s (R foot), 1.30 s (R foot). **Use:** kick chain | docs/motions_previews/strike_kick_combo.png |
| strike_kick_front | 0.87 |  | 0.4 | 0.37 | accad:Male2_G2_FrontKick [8-42] x1.31 | Front kick with the right leg to hip height. Hit at 0.37 s (right foot, 11.2 m/s). **Use:** front kick | docs/motions_previews/strike_kick_front.png |
| strike_kick_front_l | 0.87 |  | 0.4 | 0.37 | accad:Male2_G2_FrontKick [8-42] x1.31 | Front kick with the left leg (mirror of strike_kick_front). Hit at 0.37 s (left foot, 11.2 m/s). **Use:** left front kick | docs/motions_previews/strike_kick_front_l.png |
| strike_kick_jump | 1.33 |  | 0.5 | 0.33 | accad:Male2_Form_1 [366-406] x1.00 | Standing jump with a high right front kick (taekwondo form), lands on both feet. Hit at 0.33 s (right foot, 10.1 m/s). **Use:** jump kick | docs/motions_previews/strike_kick_jump.png |
| strike_kick_round | 0.87 |  | 0.1 | 0.30 | accad:Male2_G15_RoundhouseBodyRight [6-40] x1.31 | **good**. Roundhouse kick with the right leg. Hit at 0.30 s (right foot, 10.9 m/s). **Use:** roundhouse kick | docs/motions_previews/strike_kick_round.png , on the real hero: docs/motions_previews/hero_strike_kick_round.jpg |
| strike_kick_round_l | 0.87 |  | 0.1 | 0.33 | accad:Male2_G14_RoundhouseBodyLeft [4-38] x1.31 | Roundhouse kick with the left leg. Hit at 0.33 s (left foot, 9.4 m/s). **Use:** left roundhouse kick | docs/motions_previews/strike_kick_round_l.png |
| strike_kick_side | 0.87 |  | 0.4 | 0.37 | accad:Male2_G3_SidekickLeadingRight [4-38] x1.31 | Side kick with the right leg, body leans away. Hit at 0.37 s (right foot, 8.8 m/s). **Use:** side kick | docs/motions_previews/strike_kick_side.png |
| strike_kick_side_l | 0.87 |  | 0.5 | 0.43 | accad:Male2_G1_SidekickLeadingLeft [14-48] x1.31 | Side kick with the left leg. Hit at 0.43 s (left foot, 8.8 m/s). **Use:** left side kick | docs/motions_previews/strike_kick_side_l.png |
| strike_kick_spin_back | 1.13 |  | 0.3 | 0.57 | accad:Male2_G4_SpinningBackKick [12-56] x1.29 | Spinning back kick, full turn (yaw about 330 deg) ending in the kick with the left leg. Hit at 0.57 s (left foot, 9.8 m/s). **Use:** spin kick | docs/motions_previews/strike_kick_spin_back.png |
| strike_palm | 1.23 |  | 0.0 | 0.23 | ual1:Punch_Cross [0-24] x0.91 | **weak**: not for main strikes. Driving forward palm/cross strike (UAL1 CC0). **Use:** palm strike | docs/motions_previews/strike_palm.png |
| strike_punch_combo | 1.57 |  | 0.3 | 0.30 | accad:Male2_Extended_1 [271-349] x1.66 | Alternating punch string (jab, cross, hooks; the first one is cut by the window start), real boxing mocap sped up. Punches land at 0.07 s (L hand), 0.30 s (R hand), 0.63 s (L hand), 0.80 s (R hand), 1.03 s (L hand), 1.30 s (R hand). **Use:** punch string | docs/motions_previews/strike_punch_combo.png |
| strike_punch_cross | 1.00 |  | 0.0 | 0.20 | ual1:Punch_Cross [0-24] x1.00 | Straight right cross with hip turn. Hit at 0.20 s (right hand, 9.4 m/s). **Use:** cross | docs/motions_previews/strike_punch_cross.png |
| strike_punch_hook | 0.83 |  | 0.3 | 0.33 | accad:Male2_E6_HookRight [20-52] x1.28 | Right hook swinging in from the side (real mocap, sped up). Hit at 0.33 s (right hand, 9.5 m/s). **Use:** hook punch | docs/motions_previews/strike_punch_hook.png |
| strike_punch_hook_l | 0.77 |  | 0.2 | 0.33 | accad:Male2_E5_HookLeft [16-46] x1.30 | Left hook swinging in from the side (real mocap, sped up). Hit at 0.33 s (left hand, 11.6 m/s). **Use:** left hook | docs/motions_previews/strike_punch_hook_l.png |
| strike_punch_jab | 0.73 |  | 0.0 | 0.17 | ual1:Punch_Jab [0-18] x1.02 | Quick straight jab with the left hand, guard stays up. Hit at 0.17 s (left hand, 9.2 m/s). **Use:** jab | docs/motions_previews/strike_punch_jab.png |
| strike_punch_upper | 0.83 |  | 0.4 | 0.33 | accad:Male2_E8_UppercutRight [6-38] x1.28 | Right uppercut: dip, then drive up. Hit at 0.33 s (right hand, 11.1 m/s). **Use:** uppercut | docs/motions_previews/strike_punch_upper.png |
| strike_punch_upper_l | 0.77 |  | 0.2 | 0.30 | accad:Male2_E7_UppercutLeft [15-45] x1.30 | Left uppercut: dip, then drive up. Hit at 0.30 s (left hand, 10.8 m/s). **Use:** left uppercut | docs/motions_previews/strike_punch_upper_l.png |

## Strikes: air, ground, ranged (8)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| strike_air_slam | 1.33 |  | 0.7 | 0.50 | ual2:Sword_Regular_C [4-36] x1.00 | Jump, then plunge with the shaft raised overhead and brought down; lands in a lunge, shaft tip near the ground. Hit at 0.50 s (right hand, 33.6 m/s). **Use:** plunging two-handed slam | docs/motions_previews/strike_air_slam.png |
| strike_bow_draw | 1.27 |  | 0.0 | 0.50 | ual1:Spell_Simple_Enter [0-13] x0.54 | Raise arms into aimed draw posture (UAL1 CC0). **Use:** bow draw | docs/motions_previews/strike_bow_draw.png |
| strike_bow_shoot | 0.97 |  | 0.0 | 0.07 | ual1:Spell_Simple_Shoot [0-12] x0.65 | Release snap and follow-through (UAL1 CC0). **Use:** bow release | docs/motions_previews/strike_bow_shoot.png |
| strike_ground_slam | 0.87 |  | 0.3 | 0.37 | ual2:OverhandThrow [0-21] x1.01 | Shaft raised straight up, then slammed down in front with a big step; the body ends crouched forward with the tip near the ground. Hit at 0.37 s (right hand, 22.5 m/s). **Use:** ground slam | docs/motions_previews/strike_ground_slam.png |
| strike_leap_attack | 1.40 |  | 2.5 | 0.07 | accad:Male2_C19_RunToJumpToWalk [10-52] x1.00 | Run-up, jump forward (about 3.4 m), land low. Arms are the capture's (free): the hero adds its weapon pose. Take-off at 0.17 s, apex at 0.43 s, touchdown (the impact) at 0.87 s; travels 3.5 m. **Use:** leaping attack body | docs/motions_previews/strike_leap_attack.png |
| strike_spear_thrust_1 | 0.93 |  | 0.9 | 0.73 | accad:Male2_E4_QuickAdvance [14-42] x1.17 | **ok**: shaft forward, synthetic hands, body stays boxer-bowed. Real ACCAD advance footwork (a quick boxing step forward, left foot leads) with synthetic IK hands: the rear (right) hand drives from the hip, the front hand slides along the shaft, shaft pointing forward within 14 degrees. Hit at the landing of the step. **Use:** spear thrust with an advance step | docs/motions_previews/strike_spear_thrust_1.png , on the real hero: docs/motions_previews/hero_strike_spear_thrust_1.jpg |
| strike_spear_thrust_2 | 1.17 |  | 0.7 | 0.40 | accad:Male2_E3_Advance [30-70] x1.29 | **ok**: as thrust_1, slower step. ACCAD advance step (slower, planted) with synthetic IK hands. **Use:** heavier spear thrust with a slower step | docs/motions_previews/strike_spear_thrust_2.png , on the real hero: docs/motions_previews/hero_strike_spear_thrust_2.jpg |
| strike_throw | 1.17 |  | 0.0 | 0.37 | ual2:OverhandThrow [0-28] x1.00 | Overhand throw: wind-up with arm back, step, release in front. Hit at 0.37 s (right hand, 22.2 m/s). **Use:** throw | docs/motions_previews/strike_throw.png |

## Emotes and gestures (22)

| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |
|---|---|---|---|---|---|---|---|
| bow_greet | 3.17 |  | 0.1 |  | accad:Male2_D7_WalkToBow [60-183] x1.29 | **good**. hands together, bow, rise, arms down **Use:** polite greeting | docs/motions_previews/bow_greet.png |
| cheer_1 | 3.33 |  | 0.0 |  | accad:Female1_D2_Wait [780-880] x1.00 | **good**. both arms rise straight up to a V overhead, held, then lowered **Use:** soldiers cheer, hands up | docs/motions_previews/cheer_1.png |
| cheer_2 | 2.83 |  | 0.1 |  | accad:Male2_D10_Victory2 [20-105] x1.00 | Raised-arm triumph cheer, mirrored (ACCAD CC BY 3.0). **Use:** soldiers cheer | docs/motions_previews/cheer_2.png |
| cheer_3 | 1.30 |  | 0.0 |  | ual1:Jump_Start [0-28] x0.90 | **ok**: plays in place (root travel and turn removed). Crouch and leap upward in place (UAL1 CC0). **Use:** soldiers cheer, jump | docs/motions_previews/cheer_3.png |
| cheer_4 | 1.60 |  | 0.0 |  | accad:Female1_D4_RandomStuff [36-98] x1.29 | mirrored, faster variant of the V-arms hurrah **Use:** soldiers cheer, quick | docs/motions_previews/cheer_4.png |
| command_1 | 2.40 |  | 0.0 |  | ual2:Idle_Rail_Call [0-58] x1.01 | **weak**: judged weak by the emote helper. Beckoning and rallying arm call (UAL2 CC0). **Use:** officer orders | docs/motions_previews/command_1.png |
| command_2 | 2.50 |  | 0.0 |  | ual1:Idle_Talking_Loop [0-60] x1.00 | Commanding speech gesture loop (UAL1 CC0). **Use:** officer orders advance | docs/motions_previews/command_2.png |
| command_3 | 2.30 |  | 0.0 |  | ual2:Yes [0-55] x1.00 | Affirmative nod and pointing sweep (UAL2 CC0). **Use:** officer orders flank | docs/motions_previews/command_3.png |
| command_4 | 2.00 |  | 0.0 |  | ual1:Interact [0-48] x1.00 | **good**. one arm reaches forward at shoulder height and returns **Use:** officer points ahead | docs/motions_previews/command_4.png |
| defeat_kneel | 3.17 |  | 0.0 |  | ual1:Fixing_Kneeling [0-40] x1.00 | **good**. sinks onto one knee, torso bent, head down; held **Use:** defeated officer | docs/motions_previews/defeat_kneel.png |
| laugh | 4.00 |  | 0.0 |  | accad:Female1_D3_ConversationGestures [120-240] x1.00 | **weak**: judged weak by the emote helper. Animated expressive torso gesture (ACCAD CC BY 3.0). **Use:** laugh / reaction | docs/motions_previews/laugh.png |
| salute | 2.23 |  | 0.1 |  | accad:Male2_D8_BowToReady [8-75] x1.00 | **good**. fists come together at the chest with a short bow **Use:** salute to a superior | docs/motions_previews/salute.png |
| surrender | 3.20 |  | 0.0 |  | accad:Female1_D2_Wait [790-850] x1.00 | **good**. both hands thrown straight up and held up (hold baked in); no kneel **Use:** enemy gives up | docs/motions_previews/surrender.png |
| surrender_b | 2.83 |  | 0.0 |  | ual1:Crouch_Idle_Loop [0-68] x1.00 | Deep crouched surrender posture (UAL1 CC0). **Use:** enemy cowers and gives up | docs/motions_previews/surrender_b.png |
| taunt_1 | 2.83 |  | 0.0 |  | accad:Male2_D11_ReadyToTaunt1ToReady [35-120] x1.00 | right arm extended out toward the enemy, left fist at chest **Use:** challenge the enemy | docs/motions_previews/taunt_1.png , on the real hero: docs/motions_previews/hero_taunt_1.jpg |
| taunt_2 | 2.83 |  | 0.1 |  | accad:Male2_D12_ReadyToTaunt1ToReady [35-120] x1.00 | **good**. both arms spread wide, come-at-me **Use:** challenge the enemy | docs/motions_previews/taunt_2.png |
| taunt_3 | 2.70 |  | 0.0 |  | ual2:Idle_No_Loop [0-58] x0.90 | Dismissive challenge head-shake and gesture (UAL2 CC0). **Use:** challenge the enemy | docs/motions_previews/taunt_3.png |
| taunt_4 | 2.67 |  | 0.1 |  | accad:Male2_D16_SwitchStanceMore [20-100] x1.00 | **weak**: judged weak by the emote helper. lead hand beckons forward, other fist guards, loose wide stance **Use:** challenge the enemy | docs/motions_previews/taunt_4.png |
| victory_1 | 1.87 |  | 0.1 |  | accad:Male2_D9_Victory1 [8-64] x1.00 | **good**. both arms swing wide, then the right fist goes high and the arms open out; no hold baked in (the engine should hold the last pose) **Use:** hero wins | docs/motions_previews/victory_1.png , on the real hero: docs/motions_previews/hero_victory_1.jpg |
| victory_2 | 2.33 |  | 0.0 |  | accad:Female1_D4_RandomStuff [30-100] x1.00 | **good**. arms spread, swing up overhead to a V, drop **Use:** hero wins, triumphant | docs/motions_previews/victory_2.png |
| victory_3 | 2.83 |  | 0.1 |  | accad:Male2_D10_Victory2 [25-110] x1.00 | fist to head, arm sweep, ends with arms thrown wide in a wide stance **Use:** hero wins, proud roar | docs/motions_previews/victory_3.png |
| victory_4 | 1.87 |  | 0.1 |  | accad:Male2_D9_Victory1 [8-64] x1.00 | **weak**: judged weak by the emote helper. Victory salute hold, mirrored (ACCAD CC BY 3.0). **Use:** hero wins, hold pose | docs/motions_previews/victory_4.png |

## What is real capture and what is not (be honest about it)
* Real optical motion capture: ACCAD (boxing, taekwondo, walks, runs, stances, taunts, victories, lies, falls, gestures), 100STYLE (walking and running styles).
* Hand-keyed game animation (CC0, Quaternius Universal Animation Library 1 and 2): all sword slashes and combos, shield blocks, hit/knockback/death, jump, roll. These are fast and punchy.
* Synthetic parts: `strike_spear_*` use real ACCAD footwork and torso with the hands placed by IK on a shaft that points forward (no capture of a spear exists); `react_add` / `react_gain` recoils on light hits are added by our code on top of a small capture.
* There is NO real sword or spear capture with a free commercial license. Sword and polearm clips use a keyframed sword, or the arm and torso of unarmed capture (punch, lunge) with hands placed on a shaft by IK.
* Retargeting solves the limb directions and torso/head orientation of the source on our proportions (scale by pelvis height). The result is judged only on the stick-figure rig; check the skinned hero with `tools/preview/pose_sheet.py` before shipping a move.

## Credits and licenses
* Open Motion Project by ACCAD / The Ohio State University, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/). Credit: "Open Motion Project by ACCAD/The Ohio State University". Proof on disk: `assets-src/scout/accad/LICENSE_STATEMENT.txt` and the saved source page `license_page_2026-12-23.html` (the page states: "Open Motion Project by ACCAD/The Ohio State University is licensed under a Creative Commons Attribution 3.0 Unported License"). CC BY 3.0 allows use in a game, also commercial, with credit; the statement is on the web page, not inside the zip files.
* All 23 former CMU clips were replaced on 2026-12-23 with verified CC0 (Quaternius UAL1/UAL2) and CC BY 3.0 (ACCAD) clips; zero CMU clips remain in `data/motions/`.
* The 100STYLE Dataset by Ian Mason, Sebastian Starke, Taku Komura, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), zenodo record 8127870. Note on disk: `assets-src/scout/100style/LICENSE.txt`.
* Universal Animation Library and Universal Animation Library 2 (Standard) by Quaternius, CC0 1.0. Proof on disk: the `License.txt` inside each pack (`assets-src/scout/quaternius-ual/ual1/Animation Library[Standard]/License.txt`, `.../ual2/Universal Animation Library 2 [Standard]/License.txt`). Both zips came from the OpenGameArt pages of the author by plain GET.

## Sources that are NOT used
* KayKit Character Animations (Kay Lousberg): the GLB files came from a third-party GitHub mirror without a license file, so the CC0 claim cannot be proven. All KayKit clips were removed on 2026-12-23 (`hit_heavy_f` and `stagger_2` were rebuilt from UAL1 and ACCAD), the KayKit extraction cache and code were deleted, and the credit line was removed. The GLBs stay under `assets-src/scout/kaykit-animations/` marked NOT USED.
* itch.io: one anonymous POST was sent to `quaternius.itch.io/universal-animation-library-2/download_url` while looking for the UAL2 download. Agent Guard flagged it. The answer was a one-time download address that I did NOT fetch, and I made no further itch.io request. No file used in this project came through that request: UAL1 and UAL2 come from OpenGameArt (plain GET), ACCAD from accad.osu.edu, 100STYLE from zenodo (range requests).
Each clip file carries `src`, `license` and `credit`.

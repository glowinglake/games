# runtime (factory takeover): MeshBin, PoseMath, Rig, ClothSim, FighterBody (2026-12-23)

Files (all in next/game): `scripts/core/mesh_bin.gd` (MeshBin), `scripts/battle/pose_math.gd` (PoseMath, new), `scripts/battle/fighter_body.gd` (FighterBody),
`scripts/rig.gd`, `scripts/char_kit.gd`, `scripts/cloth_sim.gd`, `shaders/char.gdshader` (+ `fx_glow`, `emission`), `shaders/char_cut.gdshader` (new, alpha scissor), `shaders/char.gdshaderinc` (`Surf.al`).
Check tools: `tools/preview/runtime_check.py` (engine-free, runs the real GDScript through gdsim), `next/game/tools/body_test.gd` (Godot run, written, NOT run).
Docs: `docs/factory/FORMAT.md` (runtime conventions), `docs/factory/POSE.md` (added section).

## What is there
* **MeshBin**: `load_mesh(path, crowd)`, `header`, `materials(path, mesh)`, `make_material(descriptor)`, `texture(rel)`, `socket(head, name)`, `exists`, `prewarm(paths, textures)` (worker threads), `is_real`. FighterBody adds `prewarm(heroes, weapons)` and `warm(parent, hero, weapon, tier)` (preload, see Performance).
  No Godot import needed; imported textures use `load()`, others `Image` + mipmaps. Missing or cut-off files: one warning, a small cube.
* **Rig**: `Rig.new(bones := [], ankle, scale)` (hero's own bones; no arguments = legacy hero, crowd_anim unchanged). Same math as before, split into `_trunk/_arm/_leg`, bone-number constants, `solve_legs`, `low()`.
* **PoseMath**: `joints(keys, t, base)`, `mix(a, b, f)`, `solve(rig, j, opts)`, `steps`, `weapon_transform`, clips `clip(name)` / `clip_pose(clip, t)`. `key.ik` is read as well as `key.pose`. New joint `wlen` (weapon length).
* **FighterBody**: serves `pose(v, dt)` (engine's Fighter view dictionary, fighter.gd 01:17) and `tick(dt, s)` (INTERFACES section 6 as written), `setup`, `set_tier`, `bone_pos`, `weapon_tip(i)`, `weapon_base(i)`, `hand_pos(side)`, `tip/base/hand/chest`, `fx_trails`, `fx_ghost_mesh`.
  Hero mesh from `assets/heroes/<id>` else legacy hero tinted by palette; weapons (one or two, left twin `_l` or mirrored, bows in the left hand, none for `fist` without a mesh), tier tint/glow, `tier_min`; cloth from the header (cape GPU sheet, ribbons, skirt panels, tassels) or the hero.gd set for the legacy hero;
  wind and body capsules; sword trails per weapon (hero colours from `palette.fx`, `apply_entry` for move entries), tip light, hurt flash, armor/status/telegraph/rage/musou glow, fade sink;
  poses: hero keys, hero.gd procedural guard/air/idle, captured clips for walk, run, dodge (`dodge_f`), react, launch, down, getup, stun, dead, win, intro (`USE_CLIP_LOCO`, `USE_CLIP_DODGE` switch the first two back to hero.gd). Level of detail 0-3 (see POSE.md).
  Header-driven: `sockets` + `carry` (back-carried weapon in chosen modes), `model.states` + pose scalar `open` (parasol), left and right weapons, `hand` styles, `pelvis_rot` nearest-angle blend, IK keys from `pose` and `ik`.

## Performance (engine measured 7.8 ms per frame for 5 fighters, ~1.5 ms each, before this work)
* Tiers by distance AND rank (only the 2 nearest bodies may be level 0, the 6 nearest level 1, the rest level 2; not in frustum = level 3, nothing solved). Constants at the top of fighter_body.gd: `LOD_DIST RANK_LIMIT CAPE_GRID CLOTH_STEP CLOTH_ITER POSE_STRIDE`.
* Cape: grid 7 x 9 (was 11 x 15) at level 0, 3 solver iterations, 32 Hz solver drawn interpolated (looks like 60 Hz), 3 capsules; level 1: 5 x 7; level 2: 4 x 5 at 21 Hz. Ribbons and tassels only at levels 0 and 1; skirt panels with 4 leg capsules only at level 0.
* Pose solve every 2nd frame at level 1 and every 3rd at level 2 (the old pose stays, the trail still ages every frame); cloth only builds capsules when a sheet is due; ClothSim in flat packed loops, no per-step allocations.
* Cost proxy (python function calls per FighterBody.tick through gdsim; before = about 128k = the engine's 1.5 ms): level 0 run 17.7k, level 1 8.2k, level 2 4.1k. Linear estimate: about 0.2 ms player class, 0.09 ms level 1, 0.045 ms level 2; 12 fighters (2 + 4 + 6) about 1 ms. An ESTIMATE from call counts, not a Godot measurement.
* `fx_ghost_mesh`: only when in the tree, skinned, not headless or dummy renderer, with a skeleton node (this removes the `bake_mesh_from_current_skeleton_pose` error); result cached per frame.
* Profile split for `engine`: `FighterBody.timing` (static Dictionary, microseconds summed over all bodies; `timing.clear()` to reset): `view fx pose ik skin trail cloth` plus counters `calls solved`. `timing_on = false` stops it (cost about 1 us per part).
* Player rim: view keys `player` and `team` -> `rim_col` (team colour from `Profile.team_color`, strength `RIM_STRENGTH` 0.45, fresnel power 3) on `char` and `char_cut` materials only (not hair, not cape). Not looked at (shader needs Godot).
* Hitches: the loads in setup (mesh bytes, texture decode, mipmaps, materials, tier meshes) are the likely source when an officer joins mid-battle. Fix: in prepare call `FighterBody.prewarm(heroes, weapons)` (threads, no wait) and `FighterBody.warm(parent, hero, weapon, tier)` for every hero that can appear (events too), keep the warm body in the tree two drawn frames, then `queue_free()`.

## Verified (tool, what)
* `python3 tools/check/gdcheck.py --errors-only` on my files: 0 errors. `python3 tools/check/shadercheck.py next/game`: 0 errors, 87 files.
* `python3 -I tools/preview/runtime_check.py` (gdsim, real GDScript): PASS.
  - pose: 60 move poses of 5 heroes and 96 blended poses (partial IK weights, run cycle, lift, air) equal `rigpy.py` within 4e-14.
  - mesh: all 20 surfaces of the legacy hero cbm2 file: positions, tangents, colours, bone ids and indices equal the file bytes; crowd layout; missing file gives the box; one material per surface.
  - body: FighterBody on a cbm2 hero with cape, ribbon, skirt panel, tassel and the real weapon `cao_cao`: setup, 15 modes x 40 frames (free run move guard react dodge air launch down getup stun dead win intro), the engine view dictionary, levels of detail 0-3, tiers. No script error, no NaN, no bone below the ground, lowest bone y 0.003 on the ground.
    Also dual weapons (`xiao_qiao` + `_l`: 2 trails, left hand weapon), bow stance (weapon in the left hand), `lu_bu` (`tier_min`, pennant) over tiers 0-3, `zhou_yu` banner (cloth surface of the mesh sways in the shader, only tassels are simulated).
  - legacy: FighterBody without hero and weapon meshes (zhao_yun, zhang_fei, huang_zhong): legacy hero + sword (served from cbm2 copies, gdsim cannot read `.res`), hero.gd cloth set (6 sheets), free / move / guard / dead.
  - fighters: two real engine `Fighter` nodes with a FighterBody each, random input, a launch and a guard break, 40 simulated seconds: the real view dictionary reaches `pose()`, modes seen free guard move dodge air launch down getup react, no script error.
  - cloth: collision against a capsule, 0 of 165 points inside (the optimised loop equals the old loop within 1e-10; the cape with the reduced grid and interpolation is qualitatively the same, not pointwise).
  - preload: `FighterBody.prewarm` and `warm` run; the warm body is in the tree, builds weapons, and leaves the rank registry when freed (gdsim does not run real worker threads).
  - carry (weapon stowed on the socket vs in the hand), parasol states picked by `open`: PASS.
  - bugs this found and I fixed: `float(null)` on an unset shader parameter, `Array` appended to a packed array, the fallback cube used `BoxMesh.get_mesh_arrays`.
* cbm2 byte layout: sizes of 5 real files (`legacy_*`, 2 weapons) match `verts * 72 (+32 skinned) + tris * 12` exactly.
* Hero json audit: all 35 heroes, every joint name is known, all values are 3-lists or floats, keys sorted by `t`.

## Looked at (pictures)
`docs/reports/runtime_previews/body_<state>_side.jpg`: 16 contact sheets of the real GDScript FighterBody (frames taken through gdsim) drawn on the real skinned test hero with Blender
(`python3 -I tools/preview/state_dump.py OUT.json` then `tools/slot.sh blender --background --factory-startup --python tools/preview/state_sheet.py -- OUT.json DIR`).
Looked at: run, walk, move L1, guard, react (front and left), dodge, launch, down, getup, dead, stun, win. They read right: falls and get-ups from the clips lie on the ground, guard holds the sword up.
Walk and run now come from the captured clips (`walk`, `run`), dodge from `dodge_f` (a low forward dash; the engine turns the fighter toward the dodge direction). Found from the walk sheet: the clip chain pelvis -29 / spine +44 must be taken whole (first try leaned the body back); fixed.
Found and fixed from the pictures: the captured front hit `hit_f` was too weak, so a lean of hero.gd's reaction is added. Known looks: lying poses keep the sword pointing up through the body (grip angle of the guard pose), the skirt mesh sinks through the floor when lying on the back (rigid skinning).

## NOT verified
* Anything that runs in Godot: shader compile of the changed shaders (`shadercheck` only), rendering, the look, the legacy `.res` mesh path (gdsim cannot read `.res`), `bake_mesh_from_current_skeleton_pose`, `Camera3D.is_position_in_frustum`, worker threads in `prewarm`, real frame times.
  My command `tools/godot.sh next/game --headless --script res://tools/body_test.gd --quit-after 2000` was denied by auto mode; nothing else was tried. The script prints the cost per tick per mode.
* Cost: call-count proxy only (see Performance). The targets (player 0.25 ms, others 0.10 ms, 12 fighters 2 ms, cape below 0.5 ms) are NOT shown by a measurement; `engine` must measure. The first real Godot look at cape 7 x 9 and the walk/run/dodge clips is also open.
* `MeshBin.prewarm` worker threads, `FighterBody.warm` shader compile, the hitch source itself (a guess from the code).
* The effect catalog `afterimage` with `fx_ghost_mesh` (CPU skinning, 5-10 ms per call): the error is guarded, the cost is not measured.

## Decisions and open points
* Negative `lift` stays without effect (as in hero.gd). Meng Huo's request would change every hero that has negative lifts (Zhao Yun L1..H1); needs the lead's decision.
* `dead`: the body sinks by `fade` (no dissolve shader yet). `face` expressions: none (only red glow for `rage`).
* Bow string pull is not drawn (the string is part of the mesh). `pull` is read and blended, nothing uses it yet.
* Soldier meshes for the 5 armies: ai's crowd_view must try `assets/armies/` first (I told ai); `MeshBin.load_mesh(path, true)` is ready.
* Hero factory writes `sockets` unscaled while cloth pins are scaled by `body.scale`: set header `socket_unit` or multiply in build.py (the runtime reads `head.socket_unit`, default 1.0).
* INTERFACES.md section 6 still describes `tick(dt, s)`; engine now calls `pose(v, dt)`. Both work.

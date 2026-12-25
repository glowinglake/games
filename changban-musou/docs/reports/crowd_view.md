# crowd_anim.gd and crowd_view.gd (owner: ai, 2026-12-22)

Files: `scripts/battle/crowd_anim.gd` (class CrowdAnim), `scripts/battle/crowd_view.gd` (class CrowdView), `shaders/crowd.gdshaderinc` (used by crowd.gdshader and crowd_far.gdshader).
Tests: `tools/check/tests/ai_anim_map.gd` (tables and state to clip mapping), `ai_anim_bake.gd` (texture), `ai_anim_dump.gd` (pose JSON for the preview).

## What the sim must provide (beyond ai.md section 7)
- `CrowdSim.S` order: OFF IDLE MOVE ENGAGE WINDUP STRIKE RECOVER BLOCK DRAW SHOOT HIT STAGGER AIR DOWN GETUP DEAD PANIC CHEER. WINDUP, STRIKE, RECOVER must stay consecutive.
- `sim.pitch` is NOT used (`CrowdView.USE_SIM_PITCH = false`). Falls, tumbles and lying poses are inside the clips (the body turns around the pelvis), so the sim should leave `pitch` at 0 for AIR, DOWN, GETUP, DEAD or ignore it. Set the const to true to use `sim.write_transform` again.
- AIR: give `dur` = planned flight time when you know it, the clip is scaled to it (the lying pose is reached at the end). `act` picks the variant 0..3 for AIR, DOWN and DEAD.
- DEAD after AIR, DOWN or GETUP shows the lying pose at once (no second fall). DEAD from any other state plays the fall at the natural speed (`timer`), `dur` is not used.
- GETUP: `act` 1 = push up from face down, anything else = roll and sit up. Variants should match the DOWN act.
- BLOCK impact: the view plays `blade_shield_impact` for 0.5 s when `flash[i]` jumps up by more than 0.25 while the state is BLOCK (set flash on a blocked hit).
- Locomotion clip time is driven by the distance walked (`vel` length), not by `sim.phase`. Metres per cycle: walk 1.2, run 2.86, side step 0.9, small combat steps 0.55, shield walk 0.55, crouch 0.83 (stride / duty in CrowdAnim.GAIT).
- MOVE act: 1 shield wall (SWORD), 2 crouch (ARCHER), 3 charge (CAPTAIN); other combinations fall back to the normal clips. ENGAGE uses the combat-step clips below 1.3 m/s.
- Archer DRAW: `dur` longer than 1.3 x the clip (0.9 s, volley 1.1 s) means draw at natural speed, then hold; shorter `dur` scales the draw to `dur`.

## Clips (123 baked, 2198 rows of 8192, 66 x 2198 texels RGBAF = 2.3 MB)
Texture width 3 texels per bone. Rows are sampled at 6 to 48 frames per second of clip time (`CrowdAnim.RATE`); the vertex shader blends the two rows next to a fractional row, so slow clips need few rows. Lower `RATE` entries to shorten the bake.
Families: spear (23 clips), blade (33, sword and shield), blade_cap (26, captain: own locomotion, charge, five attack triples), bow (26), any (15 shared: air 4, down 4, getup 2, death 4, panic). `has("spear_death_0")` is true: shared clips answer to every family prefix.
Hits and cheers of the captain reuse the blade clips.

## Look table and meshes
`CrowdView.LOOKS[look] = {mesh, set, legacy, accent}`. The view tries `res://assets/soldier/<mesh>_<kind>[_mid|_far].bin` (MeshBin.load_mesh(path, true)), then the present `assets/char/<legacy>[_mid|_far].res`. Kind names: spear, sword, archer, captain.
Team colour: `TEAM_ACCENT` per team (blue for team 0, orange red for team 1) unless a look has its own accent. The shader uniform `team_rim` (rgb colour, a strength 0.55) draws a rim light and a band across the shoulders and collar (rest height 1.28 to 1.54 m, not on skin).
Budget: groups x 3 MultiMeshInstance3D, then two shadow sets for the biggest groups while the total stays at 60. Eight groups give 40.

## Not verified (no engine, rule 1)
Nothing here ran in Godot. Checked: shader compile model (shadercheck), pose math with numpy ports of rig.gd, GDScript only read. See the final report of the ai crowd animation task for the list.

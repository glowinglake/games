# Soldiers: the meshes of the five armies (owner: soldiers, 2026-12-23)

## What is delivered
`next/game/assets/armies/<look>_<kind>.bin/.json` and the same with `_mid` and `_far`, for looks `shu wei wu yellow other` and kinds `spear sword archer captain`: 60 meshes.
Format cbm2 (docs/factory/FORMAT.md), `skinned: true`, `crowd: true` (bone ids as f32), the 22 bones of `assets/char/bones.json` (the skeleton of soldier_a / soldier_b / hero, joint positions identical). One surface per material, surface name = material name, the descriptors are in the header (`materials`), made with `tools/blend/factory/materials.py` (shared tiling sets of `assets/char/tex`, shader `char`; no `cut` materials, the crowd shader has no alpha scissor).

| level | triangles | surfaces |
|---|---|---|
| near (< 8.5 m) | 5.7k to 9.4k (yellow smallest, wei and other largest; table below) | 14 to 20 |
| mid (8.5 to 17 m) | 1.5k | same as near (decimated copy) |
| far (> 17 m) | 326 to 368 (head, neck, shoulder bar, trunk, skirt, cloak, arms, legs, weapon) | 7 to 11 (own proxy: tubes, rings, cone skirt, flat cloak, weapon sticks) |

Triangles near / mid / far:
```
          spear              sword              archer             captain
shu       8332/1499/346      8612/1500/368      7092/1499/330      8400/1499/346
wei       9148/1500/346      9360/1500/368      7552/1500/330      9212/1498/346
wu        8080/1500/346      8360/1499/368      6840/1499/330      8148/1499/346
yellow    5896/1499/326      6184/1500/348      5632/1500/330      5908/1499/326
other     9116/1500/346      9428/1500/368      7300/1500/330      9176/1500/346
```

## The armies (readable from 30 m by colour first, then silhouette)
| look | colour | head | body | cloth | weapons |
|---|---|---|---|---|---|
| shu | green and cream, brass | round steel helm, brass band, brass finial with green tassel, cheek flaps, short curtain | small-lamellar vest, green tabard front and back, steel lames on the shoulders | green knee-length cloak (two layers, rolled hem), green skirt | leaf spear with green pennant and tassel; jian-like sword and round green lacquer shield |
| wei | blue and steel, silver | tall conical helm with ridge, long aventail, long blue plume | fish-scale cuirass, large-lamellar tassets, 3-lame pauldrons, steel greaves | long blue cloak to the calves (wide, heavy folds) | halberd (leaf blade and crescent), broad dao and tall blue rectangular shield |
| wu | red and bronze | bronze skull cap with red head cloth, two red tails, red tuft | red brigandine with brass rivets, bronze shoulder discs, red sash with tails, bare calves | short red cape | spear with wavy blade; curved dao and round red shield |
| yellow | yellow and hemp | low wrapped yellow head scarf: skull cap, three wraps above the eyes, a knot at the back, a long and a short loose tail | quilted ochre vest, bare arms, yellow sash, ragged hemp tunic, leg wraps | ragged yellow shawl | plain spear; cleaver and wicker buckler |
| other | black, dark red, iron | horned black helm with fur band | black iron plates with orange inlay, spiked pauldrons, fur mantle, studded tassets | long ragged black cloak, dark red lining | heavy spear; broad cleaver and black studded shield with a spike |

Kinds: spear (two hands on the shaft), sword (one hand dao or jian, shield on the left forearm; wei has a rectangular shield), archer (bow in the left hand, quiver and strap on the back, no cloak and no pauldrons so the draw is free), captain (bigger blade, free left hand, gold trim, bigger plume, back banner on a pole with a gold emblem and a sway flag; captain sword is longer).

## How the weapons sit (clip contract of CrowdAnim)
- spear: shaft along hand_r Z through the palm centre (hand_r origin + 0.088 along the fingers + 0.022 X), 0.95 m behind the palm, head 1.05 m ahead; same numbers as soldier_a.
- sword / captain: blade along hand_r Z; shield skinned to hand_l (85 %) and la_l (15 %), face normal = hand Z, centre 0.12 m ahead of the palm.
- archer: bow limbs along hand_l Z, string side +Y, arrows fly along -Y (docs/factory/WEAPONS.md); quiver on spine2 / chest.
- cloth: cloak, plume, pennant, turban tails, sash tails and back banner are real geometry. They use `sway` materials, so the crowd shader moves them with `wind_field` and the lag texture. Parts that hang free (plume, tails, pennant, banner) carry a **virtual height** in vertex colour g (1.40 at the fixing point down to 0.5 at the tip), so the shader treats them like the lower part of a cloak. The only shader change is the colour drift below.

## Variation between single soldiers
`shaders/crowd.gdshaderinc` (ai's file, 3 lines added after the albedo line): a colour drift from `v_seed` (the per-soldier seed that already gave brightness): cloth materials (`cloth` = 1 or `sway` > 0) change by about +-13 % red and blue and +-9 % green, skin by +-7 %. Same seed, same man, so nothing flickers. Leather, metal and wood are not touched.

## Loader changes (small, told to the owners)
- `scripts/core/mesh_bin.gd`: `make_material(d, surface_name := "", shader_path := "")`: new optional argument, the material uses the crowd shader when given.
- `scripts/battle/crowd_view.gd`: `ARMY_DIR`, five LOOKS in `_looks()` order (shu 0, wei 1, wu 2, other 3, yellow 4), `_base()` (army folder first, then the old soldier folder), materials from the header descriptors, per-look `rim` 0.08 (the armies carry their own colours; 0.55 turned green armour blue or orange, 0.2 still made blue Wei purple under the orange enemy rim).

## Verified by tool
- Blender contact sheets with the real clip poses (rigpy = rig.gd, poses dumped from CrowdAnim): rest, idle, run, thrust, sweep, cuts, shield hold and bash, bow draw and hold, captain charge, lunge, spin, command, air, death, panic. LOOKed at near, mid and far of every look.
- `python3 tools/check/gdcheck.py next/game`: no message for crowd_view.gd, mesh_bin.gd, tests/armies_row.gd.
- Real engine (`tools/godot.sh`, window mode): `tests/armies_row.gd -- row` renders 5 looks x 4 kinds x (idle, action) with the real CrowdView at near, back, mid and far distance, with wind; screenshots in `docs/reports/soldiers_previews/` (engine_* = real engine, blender_* = contact sheets with clip poses). `-- cost 700` draw cost below.

## Draw cost, 702 soldiers (2 teams x 4 kinds, shu against wei), 1920x1080 window, Metal, M3 Max, sun shadows on, no MetalFX
| camera | draw calls | primitives | GPU | render CPU | view.sync (GDScript) |
|---|---|---|---|---|---|
| wide (34 m behind the block) | 1463 | 1.24 M | 4.9 ms | 0.5 ms | 2.8 ms |
| behind the hero (8 m) | 1709 | 1.94 M | 5.6 ms | 1.0 ms | 3.3 ms |
| inside the crowd | 1709 | 1.79 M | 5.6 ms | 0.8 ms | 2.4 ms |
The draw calls include the shadow cascades; they grow with groups x surfaces, not with soldiers.

## Not verified / known limits
- Only the face of Business_Male_02 (sa textures) is used in the shipped meshes. `--variant b` (Male_Adult_10, sb textures) builds `<look>_b_<kind>`; the sim and view would need a second look index per army to use it.
- Hair is not built (helmets, head scarf); the face texture has the avatar's own hair painted on the forehead only where the helmet leaves it free.
- Run, strike and death poses were checked in Blender, not frame by frame in the engine; shields and cloaks can touch the arm in extreme poses (cheer with arms up).
- MetalFX and 2560x1440 were not measured.

## Rebuild
`tools/slot.sh blender --background --factory-startup --python tools/blend/army_factory.py -- <look> <kind> [--out DIR] [--lods 012] [--variant a|b] [--no-ao] [--count]`
`tools/slot.sh blender --background --factory-startup --python tools/blend/army_sheet.py -- <mesh path no ext>[,more] <out.png> [--poses rest,spear_run@0.25,...] [--view three_quarter|side|back|front]` (poses from the clip dump JSON of `tools/check/tests/ai_anim_dump.gd`, default folder tools/blend/army_clips).

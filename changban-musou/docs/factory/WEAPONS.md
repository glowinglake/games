# Weapon factory (`tools/blend/weapon_factory.py`)

Owner: factory / weapons.  Builds static weapon meshes (cbm2, see FORMAT.md) from the `model` block of `data/weapons/<id>.json`.
Code: `tools/blend/weapon_factory.py` (entry), `tools/blend/factory/weapons/*.py` (geometry), `tools/blend/factory/weapons/presets.py` (89 named looks).

```
tools/slot.sh blender --background --factory-startup --python tools/blend/weapon_factory.py -- <weapon id> \
      [<more ids>] [--data next/game/data] [--out next/game/assets/weapons] [--model-json '<json>'] [--no-ao] [--list] [--list-presets] [--all-presets [--only text]]
```
* Reads `<data>/weapons/<id>.json`, writes `<out>/<id>.bin/.json`, and `<out>/<id>_l.bin/.json` (mirrored, for the left hand) when `dual` is true.
* `--model-json` takes a bare model block or a whole weapon json; `<weapon id>` then only names the output.  Example: `... -- test --out /tmp/w --model-json '{"type":"jian","blade":{"style":"leaf"},"guard":{"type":"cloud"}}'`.
* `--all-presets` builds every preset (about 12 s for 104 meshes); `--only dao_` filters by name.  `--no-ao` skips the AO bake (not needed, it costs 0.1 s).
* Typical time: 0.3 s of work per weapon plus 1 s Blender start (measured, see the end).  A model with an unknown key prints `WARN <id> unused option <path>`; a typo is never silent.
* Picture sheets: `docs/factory/img/weapons_1.jpg` ... `weapons_10.jpg` (every preset, name, length and triangles under each cell) and `weapons_examples.jpg` (the 12 examples).  Make your own:
  `tools/slot.sh blender --background --factory-startup --python tools/blend/factory/weapons/sheet.py -- OUT.jpg --dir <folder with .bin/.json> --cols 2 --rows 6 name1 name2 ...`
  (`name@top` lays a weapon on its side, for banners, crossbows and fans.  `--aspect 0.2 --cols 1` gives wide cells for polearms.)

## Frame and conventions (everything below is in Godot axes of the weapon file)
* Origin = the right palm.  The blade, shaft or barrel runs along **+Z**; **+Y is up**; +X is the weapon's left (the wearer's left when held neutral).  Distances in metres.
* One-edged weapons (dao, guandao, axe, sickle) have the cutting edge on **-Y** (down) and the spine on +Y.  Sabres bend towards the spine (positive `curve`).  Roll a weapon with `"roll": 180` or with `sword.z` in a pose.
* Two hands: the rear hand is at the origin, the front hand at `sockets.grip_l` = `(0, 0, reach_default)` on the shaft.  A hand fits where the shaft radius is 0.012-0.018 m.  Every pole, hammer, staff, chain and club has wrapped hand zones of 0.17 m at both palms.
* Bows are held by the **left** hand at the bow grip: the mesh origin is the grip, limbs along +-Z, the string side faces **+Y**, arrows fly towards -Y (header `fire_dir` [0,-1,0]).  `sockets.arrow_nock` = string centre at rest, `arrow_rest` = shelf, `draw_length` 0.62 is a suggestion.  The crossbow shoots along +Z (`fire_dir` [0,0,1]), `sockets.muzzle`.
* `dual: true` (top-level of the weapon json or in `model`) builds `<id>` for the right hand and `<id>_l` mirrored in X for the left hand.  `model.left` is a block that is merged over the model for the left weapon only (other colours, another blade length).
* Fans lie in the Y-Z plane (flat face towards +-X).  Chakram rings and banners lie flat as well (banner cloth hangs in the Z-X plane: see `flag`).
* `tips` {base, tip}: two points for the sword trail along the cutting part.  Blades: 14% of the blade and the point.  Fans, chakram: two points on the rim.  Hammers, mace, club: across the head.
* Triangles: 960 to 7400 per weapon (the 2k-12k budget is an upper bound; plain sticks and flutes are smaller).  Materials per weapon: 3 to 9 surfaces.

## Header json (what the game reads)
`format cbm2, skinned false, tris, aabb, surfaces` as in FORMAT.md, plus:

| key | meaning |
|---|---|
| `kind` | the model type (`jian`, `bow`...), `weapon` true, `left` true for the `_l` mesh |
| `tips` | `{"base":[x,y,z],"tip":[x,y,z]}` trail points |
| `sockets` | `grip_r` (origin), `grip_l`, `tip`, plus per type: `head`, `butt`, `guard`, `pommel`, `tassel` (list of points), `arrow_nock`, `arrow_rest`, `muzzle`, `mouth`, `fan_centre`, `centre`, `hold_pinch` |
| `length` | extent along Z (butt to tip); `reach_default` = distance between the hands for two-hand use, `two_hand` bool; `grip_radius` |
| `tier_roles` | material name -> `tint` (blade steel: tier tint), `glow` (emission = tint * glow: inlays, gems) or `none` |
| `tier_min` | optional `{material: first tier index (0-3) where the surface is drawn}` from `model.tier_min`, so a gem or an inlay can appear only on a high tier |
| `materials` | descriptors (FORMAT.md) of the used surfaces; surface name = role name (`blade`, `trim`, `wood`...) |
| `cloth` | optional list for the engine's cloth sim: `{"kind":"tassel|pennant|banner","pins":[[x,y,z]..],"len","width":[top,bottom],"material"}`; weapons carry the knot and cord in the mesh, the long tassel is cloth.  `tassel.mode:"static"` also bakes hanging strands into the mesh |
| `fire_dir`, `hit_center`, `hit_radius` | bows and crossbows / heavy heads (fx and hit placement) |

## Model block: keys valid for every type
| key | default | meaning |
|---|---|---|
| `type` | - | one of the types below |
| `preset` | - | start from a preset in `presets.py`; the block's own keys override it (deep merge, lists are replaced) |
| `seed`, `scale`, `roll` | 1, 1.0, 0 | random seed for small variation; uniform scale (the grip radius scales with it); degrees about the shaft |
| `dual`, `left` | false | see above |
| `colors` | role defaults | `{"wrap":"#1c3f7a","trim":"#c8923a",...}` retints a material role |
| `materials` | - | `{"role": {"preset":"mirror","tint":"#..","rough":0.4,"metal":1,"tex":"steel", any descriptor key}}`; `preset` may be a role name (`silver`, `bronze`) or a materials.py preset |
| `tier_roles`, `tier_min` | see header | override the tier roles; hide surfaces on low tiers |

Material roles (surface names): `blade` (tier tint), `steel`, `iron`, `trim` (gold), `bronze`, `silver`, `wood`, `lacquer`, `bamboo`, `wrap` (cord), `leather`, `cloth`, `cloth_trim`, `tassel`, `jade`, `bone`, `horn`, `feather`, `feather_dark`, `glow` (tier glow), `gem` (tier glow), `string`, `hair`.
All tiling roles use the shared sets of `assets/char/tex` (steel, trim, leather, linen, jacquard); `dirt` is kept low because the shader's dirt uses the vertex height.
Any option that takes a material name accepts one of the roles above.

## Parts shared by the types
**`grip`** (swords, rods, whips, fans, claws, chakram bar): `length`, `radius` (clamped to 0.012-0.018), `shape` straight|swell|taper|flare|hourglass, `wrap` none|rings|ribs|spiral|bands, `wrap_material` (`wrap`), `material` (body, `lacquer` for jian, `wood` otherwise), `pitch`, `depth`, `reverse`, `bands`, `band_width`, `wrap_inset`, `ends` trim|none, `end_material`, `end_width`, `palm_at` (distance from the pommel end to the palm), `oval` (section squash, 0.85), `reach` (left hand).  A grip of 0.30 m or more is two-hand capable (`two_hand` true, `grip_l` ahead of the right hand).
**`guard`**: `type` wings|bar|cross|disc|tsuba|cloud|dragon|lotus|crescent|ring|leaf|none; `material` trim, `span` 0.13, `depth` 0.014, `thick` 0.0085, `boss` lens|ball|none, `boss_size`, `curve` (ends sweep forward when positive, 0.026), `ends` none|ball|lotus|spike|dragon (bar, wings, cross), `radius` (disc 0.048, lotus 0.05, crescent 0.075, ring 0.042), `lobes` + `lobe_depth` (disc), `squash`, `rim`, `turns` (cloud scrolls, 1.1), `petals` (lotus, 8), `sweep` (crescent, degrees), `jaw_material` (dragon).
**`pommel`**: `type` disc|ball|ring|lotus|dragon|cap|pear|spike|knob|gem|pagoda|coin|none; `material`, `size` 0.026, `ring_radius`, `jaw_material`, `gem_material`.
**`tassel`** (swords, rods, whips, fans, flutes, bows, claws): `at` pommel|guard|none (swords; others: anything but `none`), `material` tassel, `size`, `mode` socket|static, `length`, `width` [top, bottom].  Poles: the block hangs from under the collar; present when `length` is given.
**collars** (poles): `collar.type` plain|rings|bell|lotus|flange|pagoda|dragon|none, `material` trim, `size`, `jaw_material`, `open` (dragon mouth, radians 0.4).
**butts** (poles, staffs use `top`/`bottom`): `butt.type` cap|spike|ball|ferrule|dragon|blade|none, `material`, `size`, `blade{}` (a small spear blade at the rear).
**`shaft`** (all poles, hammers, maces, axes, banners, staffs): `length` (butt to collar), `grip_at` (butt to right palm), `reach` (palm to palm), `radius` (0.012-0.018 at the palms, thinner towards the head by `taper`), `taper`, `swell`, `section` round|octagon|hex|square, `material`, `wrap {type rings|spiral|plain|bands|none, length 0.17, material, pitch, depth, extra:[{from,to,type}]}`, `bands:[{at,width,material,bulge}]`, `hoops{every,from,to,width,material,bulge}`.

## Types
All sizes in metres.  Defaults in brackets.  Pictures: the sheets named in the last column of the preset table.

### `jian` (straight double-edged sword), `dao` (single edge), `dagger`, `sickle`
Same builder (`sword.py`).  Blocks: `blade`, `guard`, `grip`, `pommel`, `tassel`, `collar` (dao: `habaki`), `spine_rings`.
`blade.style` picks a base set, your other keys override it:
* jian styles: `jian` (diamond with fuller, 0.86 long), `slim` (needle), `leaf`, `broad` (double fuller), `flame` (waved), `short`, `ridge` (high ridge, no fuller), `hexa` (flat hex, round tip)
* dao styles: `willow` (curved leaf), `dadao` (broad, angled tip), `saber` (strong curve), `ox` (heavy tip, scalloped back), `tang` (long, nearly straight), `great` (1.0 m two-hand), `ring` (nine-ring base), `hook` (hooked tip), `cleaver` (square tip), `saw` (toothed back); `dagger`, `sickle` (concave edge).
Blade keys: `length`, `width` (half width at the base), `back` (share of the width on the spine side; 0.5 symmetric), `thick` (half thickness), `edge` double|single, `shape` straight|parallel|leaf|willow|broad|heavy|waist|reverse|flare or a list `[[k,rel width],...]`, `taper`, `tip` point|round|needle|leaf|clip|angle|hatchet, `tip_len`, `curve` (sagitta; + bends towards the spine, - towards the edge), `curve_at`, `hook` (tip hooks to the spine), `wave {n, amp, phase}`, `teeth {n, depth, from, to, shape saw|rsaw|scallop|square|fin, side back|edge}`, `ridge` (position of the ridge line, 0 edge ... 1 spine), `flat` (flat plateau around the ridge: 0 = diamond), `spine` (spine thickness as a share of `thick`, single edge), `fullers:[{from, to, width, depth, at, glow}]` (`glow: true` fills the groove with the `glow` material: a tier-lit inlay with no extra triangles).
Real bevels: every facet of the blade section is its own surface patch, so the ridge, the fuller shoulders and the edge bevels stay crisp.

### `spear`, `ji` (halberd)
`shaft`, `butt`, `collar`, `head`, `side`, `tassel`, `pennant`.
`head.style`: `leaf`, `willow`, `pike`, `serpent` (waved), `flame`, `broad`, `spade`, `tri` (three-edged), `trident` (leaf plus two curved prongs: `spread`, `prong_length`, `prong_width`, `prong_thick`), `fire` (leaf plus flame fins: `flames`, `flame_length`, `flame_width`).  All blade keys of the sword apply (`length`, `width`...).  Also `socket_len`, `socket_r`, `socket_material`, `rolled` (turn the head about the shaft, degrees).
`side.type` (ji; `count` 1 or 2): `crescent` (moon blades: `radius`, `width`, `thick`, `sweep` degrees, `reach`, `at_forward`, `edge` outer|inner), `crescent_fwd` (bull horns), `axe` (`length`, `edge_width`), `hook`, `fork` (`length`), `none`.
`pennant {length, width, material, wave, taper}`: cloth strip under the collar (also written to `cloth`).

### `guandao`
`shaft`, `collar` (`dragon` gives a dragon head biting the blade root: `size`), `head` (blade keys; default is a broad crescent blade 0.68 long with a toothed back: `teeth`, `curve` etc., `socket_len`), `head.tail {type hook|ring|spike|none, material}`, `butt`, `tassel`, `pennant`.

### `axe`
`head.style` bearded|broad|crescent|tomahawk|halfmoon|executioner, `double` (two blades), `material`, `socket_material`, `edge_len`, `neck`, `edge_w`, `bulge`, `horn`, `beard`, `hollow`, `thick`, `flare_power`, `shift`, `back` spike|hammer|hook|none, `back_material`, `spike` (length of the top spike), `spike_material`; `shaft` (1.0 m default), `butt`, `tassel`.

### `staff`
`top` and `bottom` ends: `type` cap|ball|spike|ferrule|spade (`width`)|crescent (`radius`)|rings (`loops`)|dragon|lotus (`bud_material`)|hook|gourd (`gourd_material`)|none, plus `size`, `material`.  `shaft` (1.75 m), wraps at both palms.

### `banner`
`shaft`, `butt`, `collar`, `head` (a spear head, `style: none` removes it), and `flag {mode hang|flag, shape rect|swallow|pennon|scallop|triple, width, height, notch, drop, border, wave, material cloth, trim_material, emblem disc|ring|diamond|stripes|none, emblem_size, emblem_material, bar_material}`.  `hang` = cross bar and a cloth hanging along the pole; `flag` = streaming flag on the pole.  The cloth is its own surface (`cloth`, `cloth_trim`) and a `cloth` entry of kind `banner`.

### `hammer`, `mace`, `club`, `rod`, `whip`, `chain`, `sticks`
* `hammer` (twin hammers: `dual`): `head.style` round|melon (`ribs`, `rib_depth`)|octagon|spiked (`spikes`, `spike_radius`, `spike_length`)|war (hammer and spike)|meteor (handle, chain and ball: `chain {type chain|rope, length, link}`), `radius`, `length`, `material` iron, `band_material`, `socket_material`, `inset`; `shaft`, `butt`, `tassel`.  Sockets `head`; header `hit_center`, `hit_radius`.
* `mace`: `head.style` flanged (`flanges`, `length`)|ball|star (`spikes`)|pear (`ribs`), `radius`.
* `club` (wolf-tooth): `club {length, radius, grip_radius, grip_at, reach, material, facets, faceted, spikes, spike_length, spike_material, bands, band_material, cap_material, tip_spike}`.
* `rod` (square iron jian): `rod {length, section square|hex|octagon|round, radius, tip_radius, material, ridges, ridge_material, tip pyramid|spike|ball}`, plus `grip`, `guard` (ring default), `pommel`, `tassel`.
* `whip` (jointed iron whip): `whip {length, segments, radius, tip_radius, section, bend (degrees of total curl), curl, material, joint_material}`, plus `grip`, `guard`, `pommel`, `tassel`.
* `chain` (sectional staff, nunchaku): `sections {count 2-5, length, radius, joint_length, bend (degrees per joint), material, cap_material, section, wrap, wrap_material, grip_at, reach}`.
* `sticks` (war drum sticks, `dual`): `stick {length, radius, grip_at, material}`, `head {style ball|mushroom|spiked|drum|lotus, radius, material}`, `grip`.

### `bow`, `crossbow`
* `bow {style long|recurve|composite|war, length, depth (limb bend, brace height), recurve (tip reflex), width, tip_width, thick, tip_thick, material, belly_material, laminate, nock_material, bindings:[0..1 along the limb], binding_material, string_material, string_radius, serving_material, riser_material}`, `grip`, `tassel`, `arrow {on, length, material, head_material, fletch_material}` (a nocked arrow).
* `crossbow {stock_length, span, stock_material, rail_material, lock_material, limb_material, bolt, bolt_material}`, `grip`.  The right hand holds the tiller, the left hand the fore-end (`grip_l`).

### `feather_fan`, `iron_fan`
* `feather_fan`: `fan {feathers, spread (degrees), length, feather_width, shape long|round|pointed, dark_tip (share of the feather in `feather_dark`), curl, barbs, material, tip_material, centre_angle}`, `handle {length, material, hub_material}`, `grip`, `pommel`, `tassel`.  Sockets `fan_centre`, `hold_pinch`.
* `iron_fan`: `fan {ribs, open (0 folded baton ... 1 spread), spread (max degrees), length, rib_width, tip_width, rib_thick, material, guard_material (outer ribs), end round|point|square, panel silk|none, panel_material, rivet_material}`, `grip`, `tassel`.

### `chakram`, `claw`, `flute`
* `chakram` (wheel blade, `dual`): `ring {radius, width, thick, material, teeth, tooth_depth, tooth_shape hook|round, rings (1-2), spokes, inner_material, boss}`, `grip`, `tassel`.  The hand holds the bar through the centre.
* `claw` (tiger claws, knuckle blades, `dual`): `claw {style tiger|hook|knuckle, blades, length, blade_width, blade_thick, curve, fan, plate_width, plate_material, material}`, `grip`, `tassel`.
* `flute` (dizi, xiao): `flute {style dizi|xiao, length, radius, material bamboo|jade|lacquer, nodes, node_material, bindings:[0..1], binding_material, cap_material, mouth_at, holes, palm_at}`, `tassel`.  Socket `mouth` = embouchure, for the lips.

## Presets (`"preset": "<name>"`)
89 looks.  Sheets: 1 jian and four daos, 2 more daos, daggers, rods, whips, 3 axes, staffs, banner flag, 4 hammers, maces, drum sticks, 5 spiked sticks, clubs, chains, bows, crossbow, war hammer, 6 fans, chakram, claws, 7-9 spears, ji, guandao, war banner (wide cells), 10 flutes.
`jian_plain jian_phoenix jian_dragon jian_slim jian_flame jian_ceremonial jian_two_hand jian_twin` / `dao_willow dao_broad dao_saber dao_ox dao_nine_ring dao_ghost dao_great dao_cleaver dao_saw dao_hook` / `dagger_twin sickle_pair` /
`spear_leaf spear_serpent spear_trident spear_fire spear_pike spear_tri spear_hook` / `ji_fangtian ji_single ji_axe ji_fork` / `guandao_dragon guandao_black guandao_moon` / `axe_bearded axe_double axe_great axe_tomahawk axe_halfmoon` /
`staff_bo staff_monk staff_khakkhara staff_taoist staff_dragon staff_lotus` / `banner_war banner_flag` / `hammer_round hammer_melon hammer_octagon hammer_spiked hammer_meteor hammer_war` / `mace_flanged mace_star mace_pear mace_ball` / `rod_jian rod_hex` / `whip_iron whip_square` /
`chain_three chain_two chain_five` / `sticks_drum sticks_mushroom sticks_spiked` / `club_wolf club_iron` / `bow_long bow_recurve bow_composite bow_war crossbow_prod` / `fan_crane fan_goose fan_round fan_iron_open fan_iron_folded fan_iron_half` /
`chakram_plain chakram_flame chakram_double` / `claw_tiger claw_hook claw_knuckle` / `flute_dizi flute_jade flute_xiao`.
Use a preset and change what you need: `"model": {"preset": "jian_phoenix", "colors": {"wrap": "#1c3f7a"}, "blade": {"length": 0.9}}`.

## Examples (copy-ready, `docs/factory/examples/weapons/`)
Twelve complete weapon files in the ARCHITECTURE section 5 shape, each with four tiers:
`ex_jian_phoenix` (cloud guard, glowing fuller) `ex_dao_nine_ring` `ex_twin_jian` (dual, `left` override) `ex_guandao_dragon` `ex_spear_serpent` `ex_ji_fangtian` `ex_hammer_melon_twin` (dual) `ex_axe_great` `ex_bow_composite` `ex_fan_crane` `ex_chakram_flame` (dual) `ex_staff_monk`.
Build one: `tools/slot.sh blender --background --factory-startup --python tools/blend/weapon_factory.py -- ex_jian_phoenix --data docs/factory/examples --out /tmp/w`.

## Hero author checklist
1. `data/weapons/<hero id>.json` with a `model` block (start from a preset, then change colours, blade, guard, pommel).  `type` of the model and the `grip` of the weapon json must agree (`one two dual bow fist fan staff`).
2. Build with the command above.  The tool prints `WEAPON <id> type ... tris ... length ...` and warnings; the header json has everything the game needs.  Several ids can follow each other in one call.
3. Pose with `grip_r = [0,0,0]`-style IK: palm at the origin, `aim` along +Z, `reach` = header `reach_default` (or `sockets.grip_l`).  For the bow use `sockets.arrow_nock`; the right hand pulls the string from there.
4. The game applies tier tints to roles in `tier_roles` and `glow` to the `glow` and `gem` surfaces.

## Checks the tool runs on every mesh it writes
Every mesh is re-read after writing: no degenerate triangle, no NaN, 900-12000 tris, grip radius 0.0105-0.0215 within 4 cm of the axis at both palms, required sockets present.

## Known limits
* The game-side use is not tested (no engine run was allowed): `tier_roles`, `tier_min`, `cloth` entries, `fire_dir`, `hit_center` are written to the header; the engine has to read them.
* Textures are the stand-in sets from the first materials.py (steel, trim, leather, linen, jacquard).  The newer sets (wood_*, lacquer_*, rope_cord, flag_cloth, satin_*, jade, bone_horn...) are not used yet: map them in `factory/weapons/mats.py` (`ROLES`).
* Feather and banner cloth have no painted texture; banner emblems are geometry.  Round axe edges and dragon heads are modest detail.

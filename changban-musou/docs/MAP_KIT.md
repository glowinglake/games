# MAP KIT: how to describe a battlefield (v1, owner: world)

For campaign authors. The `"map"` block of a campaign JSON is turned into a 3D world by `World.setup(map)` and into walls and obstacles for the AI by
`WorldObstacles.compute(map)`. **Both read the same JSON and the same code**, so nobody walks through anything that you can see.
Everything is optional except `theme` and `size`; themes fill in sky, light, fog, ground, plants, weather and props. Coordinates are metres, `[x, z]`, +Y up.
Angles in this file are **degrees** (code converts). Yaw 0 faces +Z; yaw 90 faces +X. `azim` of the sun is `atan2(x, z)` of the direction TO the sun (0 = +Z, 90 = +X).
Detailed per-kit parameters are in the sections that each kit owner appended (sections 8-11). Check the preview tool (section 12) before you hand in a map.

## 1. Walkable area and scale
- `size: [W, D]` = the walkable rectangle centred on the origin, x in [-W/2, W/2], z in [-D/2, D/2], flat at y = 0. 120..300 m per side. Hero and soldiers stay inside.
- Outside the rectangle the world continues as scenery (hills, mountains, cliffs, sea), shaped by `terrain` features and the theme.
- Scale guide: hero 1.8 m; soldier column 1.2 m wide; a big fight needs an open circle of 18 m radius; run time between main places 25-60 s (hero speed about 7 m/s).
- Camp tents 3-5 m, houses 6-12 m, a gate tower 14-22 m high, a wall 6-9 m high and 2.5-4 m thick, a warship 30-45 m long.

## 2. The map block
```json
"map": {
  "theme": "plains", "size": [220, 170], "seed": 7, "time": "dusk",
  "sky": "plains",
  "sun": {"elev": 13, "azim": -35, "color": "#ffc794", "energy": 2.7},
  "fog": {"density": 0.001, "color": "#5c6b94"},
  "weather": "clear",
  "ground": {"base": "dry", "trample": "mud", "patch": "leaf", "wet": 0.0, "snow": 0.0, "tint": "#ffffff"},
  "terrain": [{"type": "hills", "amp": 1.0}, {"type": "ridge", "side": "all", "height": 150, "dist": 120}],
  "roads": [{"path": [[-110, -40], [0, -3], [110, 30]], "width": 4, "ruts": true, "paved": false}],
  "water": [{"kind": "river", "path": [[-150, 20], [0, 30], [150, 10]], "width": 26, "depth": 1.5, "flow": [1, 0], "ways": []}],
  "walls": [{"path": [[-60, 50], [60, 50]], "style": "rammed", "height": 7, "thick": 3, "towers": {"every": 36, "kind": "watch"},
             "gates": [{"id": "gate_n", "at": 0.5, "kind": "great", "open": false}], "broken": [[0.2, 0.27]]}],
  "landmarks": [{"id": "hall", "type": "hall", "pos": [0, 80], "yaw": 180, "scale": 1.0, "params": {}}],
  "props": [{"type": "tent", "pos": [-30, 20], "yaw": 15}, {"type": "scatter", "kind": "pine", "count": 80, "in": {"rect": [-100, 40, 100, 85]}, "avoid": ["roads", "water", "walls"]}],
  "fires": [{"pos": [10, 5], "radius": 2.5, "kind": "camp"}],
  "music": "<track id>", "ambience": "<id>"
}
```
- `sky`: the id of a file in `assets/world/hdri/` (default = theme id). `sun` and `fog` override the theme values field by field.
- `weather`: `clear rain snow ash leaves embers fog`. `ground.wet` 0..1 (rain makes it wet by itself), `ground.snow` 0..1 snow cover.
- `terrain` features (all outside the walkable rectangle unless said): `hills {amp}`; `ridge {side n|s|e|w|all, height, dist}` mountain range at `dist` m outside the edge;
  `cliffs {side, height, inset, terraces}` a steep wall that starts `inset` m INSIDE the edge (the rectangle is then narrower there; the AI gets it as a wall segment);
  `mound {pos, radius, height}` a round hill inside the map: **blocks walking** (obstacle circle) and carries a landmark on top if you put one at its centre;
  `sea {side, depth}` open water beyond one edge. Features can be repeated.
- `roads`: trampled earth or paved strips, with wheel ruts. They only change the ground look and where props avoid. `paved: true` = stone paving (castle_town).
- `water`: `kind` = `river` (path + width), `lake` / `marsh` (`poly: [[x,z]...]`), `sea`. Water is NOT walkable, except `shallow: true` (marsh, fords: walkable, slow) and the `ways`
  (capsules `[x0, z0, x1, z1, half_width]` that re-open a crossing; bridges add their own ways). `flow: [x, z]` current direction. `level` (default -0.35) water height.
- `walls` (section 3), `landmarks` (section 4), `props` (section 5), `fires`: start burning at load (`kind`: `camp`, `burn` (big fire), `torch`).
- Props and walls are placed in the order of the file; scatter uses `seed`. The result is the same every run.

## 3. Walls, gates, towers
A wall is a polyline built from modular pieces. `style`: `rammed` (Han earth wall, plinth + crenellated top), `brick` (grey town wall with parapet), `stone` (mountain pass wall),
`palisade` (log wall, 3.6 m), `fence` (low wooden fence), `ruin` (broken rammed wall). `height` and `thick` default per style.
- `towers: {"every": 36, "kind": "watch|corner"}`: towers on the path every N metres (corners always get one if `kind` is `corner`).
- `gates`: `{"id", "at": t, "kind": "great|town|small|postern", "open": false}`; `at` = fraction along the path (0..1) or a vertex index as an int >= 2 (use floats for fractions).
  `great` = monumental gate tower (passage 10 m wide, tower 18-22 m), `town` = arch gate with tower (7 m), `small` = 4 m door, `postern` = 2.5 m side door.
  A closed gate blocks walking. `open_gate(id)` swings the leaves open and frees the passage.
- `broken: [[t0, t1], ...]` breach in the wall between two fractions (rubble pile; walkable gap). `ladders: [[t, count]]` siege ladders leaning on the wall (decoration).
- `burning: [t, ...]` flames on the wall at fractions.

## 4. Landmarks (single structures with an id)
`{"id": "hall_1", "type": "...", "pos": [x, z], "yaw": 0, "scale": 1.0, "params": {...}}` The id lets events and the Director find it. Types (details in sections 8-10):
- Buildings: `hall` `palace` `house` `house_big` `shop` `shrine` `pagoda` `paifang` `altar` `stone_lion` `stele` `well` `stall` `gate_tower` `watchtower` `beacon` `corner_tower`
- Water and ships: `bridge_stone` `bridge_wood` `boat_bridge` `warship` `warship_small` `boat` `pier`
- War: `siege_ladder` `catapult` `ram` `siege_tower` `camp` (a whole camp: tents, fires, banners; params `size`, `tents`) `tent` `tent_big` `tent_round` `barricade` `cart` `wagon` `haystack` `wreck`
- `bases` (campaign level) are drawn automatically: a flag pole and a ground ring in the colour of the owner. `"style": "flag|camp|gate"` in a base entry; `"gate": "<gate id>"` hangs its flag on that gate.

## 5. Props and scatter
Single prop: `{"type": "<id>", "pos": [x, z], "yaw": 0, "scale": 1}`. Scatter: `{"type": "scatter", "kind": "<id>", "count": 60, "in": AREA, "avoid": [...], "scale": [0.8, 1.3], "min_dist": 2.0, "seed": 1}`.
AREA is one of `{"rect": [x0, z0, x1, z1]}`, `{"circle": [x, z, r]}`, `{"ring": [x, z, r0, r1]}`, `{"poly": [[x, z], ...]}`. `avoid` any of `roads water walls landmarks center` (`center` = 22 m around the origin and around bases and the start).
Trees and rocks inside the walkable area are obstacles (circles); small things (grass tufts, arrows, shields) are not.
Prop ids (section 11): trees `pine pine_snow fir cypress broadleaf maple willow bamboo dead burnt`, rocks `boulder rock_cluster rock_spire`, `bush`, `crops` (field patch), `reeds`, `stump`, `log`,
`barrel`, `crate`, `lantern_post`, `brazier`, `banner_pole`, `arrows`, `spears`, `shields`, `corpses_pile` (props only; no gore).

## 5b. Weather, water, fire and bases (owner: weather; code `WorldWeather`, `WorldWater`, `WorldFx`, `WorldBanners`)
**Weather.** `map.weather` (theme default) = `clear rain snow ash leaves embers fog`; `set_weather(kind)` (Director event) cross-fades in 6 s. Each kind is one or two particle
emitters in a box around the camera (cost does not grow with the map) plus a change of light, fog and ground. At weight 1: rain sun x0.55, fog x1.8, sky x0.6, 2400 streaks + ground splashes, ground
wet in 12 s (dry in 45 s); snow 3000 flakes, ground white in 20 s (melts in 90 s); ash 1800 grey flakes + orange fog; leaves 650 tumbling leaves (red, gold, brown) blown along the wind; embers 600 rising sparks;
fog density x3 and the fog covers 65 percent of the sky. The ground shader reads `global uniform float world_wet` and `world_snow` (0..1, only the part that the weather adds; the shader adds `ground.wet` / `ground.snow` itself).
`WorldWeather.register_globals()` adds them; call it before any ground material exists. Rain also draws rings on water. `fx` has its own `weather` effect for single moves: the map weather is this one.
**Water** (`map.water`, one entry per body; `WorldWater.polygons(water, map.size)` is the single outline for visuals, terrain and navigation):
| key | kinds | default | meaning |
|---|---|---|---|
| `kind` | all | river | `river` (ribbon), `lake`, `marsh` (polygon), `sea` (rectangle beyond one edge) |
| `path`, `width` | river | -, 20 | polyline (Catmull-Rom smoothed, 2 m samples), width in m. Keep bends wider than the river (radius > 1.1 x width/2): the banks are pulled in at tighter bends so they never cross. The ends fade out over 18 m: let the path start and end outside the map |
| `poly` | lake, marsh | - | `[[x, z]...]`, simple polygon |
| `side`, `reach`, `inset` | sea | s, 800, 0 | `n` = -z, `s` = +z, `e` = +x, `w` = -x; metres outwards from the edge of the walkable rectangle; metres inside the edge. A terrain feature `{"type": "sea", "side"}` makes a sea entry by itself |
| `level` | all | -0.35 | water height. **The ground must be lower than `level` inside the polygon** (terrain: dip = `WorldWater.shore_factor(polys, x, z, 3.0) * depth`), else the plane is hidden under the flat ground |
| `flow` | all | along the path | `[x, z]`: direction and speed (m/s) of the current; a river current follows the bends, the vector only picks forward or backward. Lakes have no current without it |
| `color`, `shallow_color` | all | by kind | hex deep colour, hex shallow colour. Defaults: river teal, lake dark blue, marsh murky green (clarity 0.35 m), sea blue-green (clarity 2.5 m) |
| `shallow`, `ways` | all | marsh true | walkable water, crossings: used by `WorldObstacles` through `polygons()` |
Look: two flowing normal maps, Fresnel sky reflection (roughness 0.05, no planar reflection), colour and transparency from the depth under each pixel, foam on every contact line (shore, hull, pile) and on sea crests (waves 0.35 m, rivers and lakes none), glints of sun and fires.
Draw order: `render_priority` -8, no depth write: flames, smoke and glow sprites draw after it, hulls and bridges hide it by depth. `is_water(x, z)`, `is_deep(x, z)`, `level()` on the node.
**Fire** (`map.fires`: `{pos: [x, z], radius, kind}` or legacy `[x, z]`): `camp` the Changban camp fire (logs, soot, 4 tongues, haze, 22 sparks, smoke, light 13 m), `burn` a big fire (size 1.6 x radius, 3.5-7 m flames), `torch` a flame on a pole.
Kits use `fx.fire_at(parent, pos, size)` (size = flame height in m: 1 small, 3 big), `fx.smoke_at(parent, pos, size[, "smoke"|"dust"])` (size = puff width; "dust" = one burst of 3.5 s for collapses). Both return a handle: `queue_free()` stops it, `handle.stop()` fades it out.
Director: `start_fire(pos, radius, opts := {})` grows over 8 s (flame tongues, smoke, light up to 7, scorched ground), `stop_fire(pos, radius)` fades in 4 s, `stop_fire_id(id)`. `opts`: `id`, `ash: true` (the scorch turns into black ash after `time` s, the fire then stops by itself; with `time` 0 the ash comes when the fire is stopped; the ash stays for good), `time`, `kind: "field"`. At most 12 full areas burn; more fires are cheap cells (no light, no smoke) drawn from one shared MultiMesh, up to 160 cells and ash patches (reed fields). The scorch only darkens the ground (multiply, no light). At most 16 point lights shine at once (the fires nearest to the camera), at night they are x1.5 stronger, x1.3 wider and redder. The 6 largest fires (camp, burn, areas, `smoke_at` of burning pieces) get a tall thin smoke column (camp about 32 m, burn 60-120 m).
`far_smoke`: `true`, or `[[x, z]...]` of distant columns (default on for forest_fire, river_night and Changban; 5 columns on a ring beyond the map). `theme.mist` (density 0.05 = light) is the ground mist.
**Water at night:** the 4 nearest fires within 40 m of water are reflected as broken orange streaks (`WorldFx.fire_sources()`, shader `fire_pos`), glints of the fire lights come on top.
**Night glow:** `fx.glow_points(points, color, size)` = one draw call of soft sprites for lanterns, braziers, fleets (no real light, flicker, fades into walls).
**Bases** (campaign `bases`): `{id, name, pos, radius, owner: "player"|"enemy"|"neutral", style: "flag"|"camp"|"gate", gate: "<gate id>", glyph: "cao"|"wei"|"ally"|"none"}`.
A 9.6 m pole with a cloth (player: blue-teal with a white allied mark, enemy: red with the gold 曹, neutral: grey) and a thin ring on the ground at `radius` (pulses slowly). `gate` hangs the flag on the roof of that piece.
`set_base_owner(id, team)` blends the colours in 1.2 s with a flash; `set_base_contested(id, true)` shows a faint light column.
**Flags:** `WorldBanners.flag(color, glyph, size := Vector2(1.15, 3.1), seed := 0.0) -> MeshInstance3D` (static; for `banner_pole` and kits). `color` = `blue red black gold green white` or `#rrggbb` (the mark is gold, dark red on light cloth); `glyph` = name of `tex/glyph_<name>.png`: cao wei liu shu zhao guan zhang ma zhuge sun wu zhou huang tian dong yuan lu han xu xiahou, `ally` = the allied mark, empty = none. The cloth starts at the pole (origin), runs along +X and hangs down; turn the node about Y to the wind (`atan2(-wind.z, wind.x)`). Glyph PNGs are made by `tools/world/bake_glyphs.py`.

## 6. Themes
Defaults are in `assets/world/themes.json` (one source for the game and for the bake tools). Pick one and override what you need.
| theme | sky and light | ground | plants | weather | special |
|---|---|---|---|---|---|
| plains | dusk, long warm sun | dry grass, mud, leaves | straw grass, reeds, dead trees | clear | Changban look; wide, camp props |
| fortress | hazy morning pass | gravel, rock, dust | scrub, few pines | clear | cliffs both sides; huge gate fortress |
| river_night | moon night, stars | wet sand, mud | reeds | embers | river with fleets, burning ships, fire light on water |
| forest_fire | smoky orange afternoon | forest floor, ash | dense summer forest | ash, embers | spreading fires, heavy smoke |
| mountain | cold bright morning | rock, grass | pines, boulders | fog | big peaks, stone camp |
| snow | overcast, blue white | snow, rock | snow pines | snow | snow cover, breath mist |
| castle_town | clear noon, blue sky | cobble, packed earth | willows, gardens | leaves | walled town, tiled roofs, market |
| marsh | grey wet dusk | wet mud, shallow water | reeds, willows | rain | flooded land, castle on a mound |
| canyon | dusty late afternoon | yellow loess, rock | sparse scrub | clear + dust haze | terraced loess cliffs |
| autumn_plateau | golden low sun | golden grass, leaves | maples, tall grass | leaves | red and gold trees |

## 7. Events from the Director (all on `World`)
`open_gate(id)`, `close_gate(id)`, `set_base_owner(id, team)` (flag colour: 0 player side blue, 1 enemy red, -1 neutral grey), `start_fire(pos: Vector2, radius: float)` (grows, smokes, lights),
`stop_fire(pos, radius)`, `set_weather(kind: String)` (fades over 6 s), `break_wall(id_or_pos)` (a wall piece or landmark collapses to rubble), `ignite(landmark id)` (ships, tents, houses burn),
`height_at(x, z)`. The AI side must also update its obstacles: see section 13.

## 8. Buildings kit (class `KitBuildings`, file `scripts/world/kit_buildings.gd`)
Landmark or prop entry: `{"id": "hall_1", "type": "hall", "pos": [x, z], "yaw": 180, "scale": 1.0, "seed": 0, "params": {...}}`. Yaw in degrees; at yaw 0 the front (doors, stairs, shop front) faces +Z, yaw 90 faces +X.
`pos` = centre of the plan at ground level (hall, palace, shrine, pagoda: centre of the platform; the stairs reach beyond it). `scale` scales model and collision together (0.6..1.6 is sensible; budgets are for 1.0).
Sizes below are metres at scale 1.0: outline = collision rectangle, h = highest point.
| type | params (default) | outline, h | notes |
|---|---|---|---|
| `hall` | `bays` 5 or 7 (5; 6 becomes 7); `depth` 3 or 4 bays (3) | 5x3: 25.8x19.9, h 12.6; 7x4: 33.0x23.4, h 13.4 | hip roof on a 1.7 m stone platform, 3 front stairs (centre + 2 side), red columns, brackets, doors in the centre bay, lattice windows. Platform rim blocks; stairs do not |
| `palace` | none | 39.6x29.4, h 20.4 | 2 tiers of platform (3 m), wide stairs with carved ramp, 2 storeys with double eaves, dark tiles, gold ridge ornaments and a gold bird on the ridge, red lanterns |
| `house` | `variant` 0..2 (from `seed`; seed 0 uses the position) | a 8.3x6.1, b 10.3x6.9, c 7.7x7.5 (porch); h 6.4..7.1 | hip-and-gable roof, plinth, timber frame; a = plaster, b = rammed earth + dark tiles, c = open porch |
| `house_big` | none | 20.4x17.4, h 7.4 | walled courtyard: gate house (red doors), main hall, two wings; the whole compound is one blocked outline |
| `shop` | `variant` 0..2 | a 6.8x7.4, b 7.6x6.6 (thatch), c 6.4x7.8 (2 storeys); h 5.9..8.6 | open front with counter, hanging sign, cloth awning 2 m over the street (the awning does not block) |
| `shrine` | none | 10.4x9.6, h 9.6 | small temple on a 0.95 m platform, curved gable-hip roof, bronze incense burner 9 m in front (round obstacle r 0.95) |
| `pagoda` | `tiers` 3..5 (4) | 10.4x10.4, h 18.7 / 22.4 / 26.1 | square tower, one eave per tier, stone base with stairs, bronze mast on top |
| `paifang` | none | 12.4 wide, 4 posts (the 3 arches are open), h 9.5 | stone memorial gateway with small tiled roofs; walk through the arches |
| `altar` | none | round, obstacle circle r 8.7, h 9.5 | 3 stepped tiers (stone, stone, rammed earth), 4 stairs per tier, 8 banner poles (blue, red, white, black) |
| `stone_lion` | `pair` false; `gap` 6.0 (centre to centre, 2.5..30); `face` "front" or "in" | circle r 0.92 each, h 3.0 | guardian lion on a plinth; pair = male (ball) and female (cub), side by side across the local x axis, `in` turns them to face each other |
| `stele` | none | 2.3x4.1, h 4.7 | inscribed tablet on a turtle base; the turtle head points to the front |
| `well` | none | circle r 1.25, h 3.6 | octagonal stone well, windlass, bucket, small tiled roof |
| `stall` | `variant` 0..2 | about 3.2x2.3, h 3.8 | market stall: table with goods, cloth or thatch awning; a = canvas with red hem, b = blue cloth, c = thatch and barrels |
Damage and events (all types that have a roof, a few others partly; stone lion and stele ignore them):
- `"ruined": true` = part of the roof has fallen in; the rafters are charred and the tiles sooty. Altar: poles broken. Stall: awning charred.
- `"burning": true` = calls `ignite` as soon as the piece is in the scene. `ignite(id)` (Director event) lights 3 or 4 flames on the roof one after another, adds smoke, and swaps materials in two stages (roof and cloth after 1 s, timber after 3.5 s) to `charred`. Stone stays. It stops on `extinguish` or `break`.
- `break_wall(id)` = the superstructure sinks (0.5 s), a rubble heap grows in its place, dust rises. Houses, shops, stalls, house_big, paifang, altar, lion, well, stele lose their collision; platform buildings (hall, palace, shrine, pagoda) keep the blocked platform (rubble lies on it).
- Variants: houses, shops and stalls pick `variant` or `seed % 3`. Give each its own `seed` (or `variant`) so a town is not cloned.
- Poly counts (intact): house 2.1-2.3k, shop 0.8-1.3k, stall 0.2-0.3k, hall 7.5-9.9k, palace 17.2k, house_big 3.8k, shrine 4.4k, pagoda 5.1-7.6k, paifang 2.7k, altar 1.8k, lion 0.7k, stele 0.7k, well 0.4k.
- Files: `assets/world/kits/bld_*.wkm.*`, made by `tools/world/kits/buildings/build_all.py` (needs Blender). Preview sheets: `docs/reports/world_previews/buildings/`.

## 9. Walls, gates, bridges kit (owner: walls; code `KitWalls`, Blender scripts `tools/world/kits/walls/`, previews `docs/reports/world_previews/walls/`)
Units: metres, degrees only in JSON. Nothing is walked on top of walls or towers (walkway and parapet are decoration). All sizes below are what the footprint (AI) uses too.
### 9.1 Walls: one entry of `map.walls`
```json
{"id": "wall_n", "path": [[-60, 50], [60, 50]], "style": "rammed", "height": 7, "thick": 3,
 "towers": {"every": 36, "kind": "watch", "ids": ["t1", "t2"], "height": 12},
 "gates": [{"id": "gate_n", "at": 0.5, "kind": "great", "open": false}],
 "broken": [[0.2, 0.27]], "breakable": [{"id": "breach_1", "at": 0.8, "len": 10}],
 "stairs": [0.3], "ladders": [[0.65, 3]], "burning": [0.4], "start": "up", "seed": 1}
```
- `path`: polyline `[x, z]`, at least 2 points. **The battlements and ladders face the LEFT of the path direction** on the top-down map (x east, z south); stairs and gates open towards the right side. Draw a loop clockwise and the wall faces outwards. A vertex with a turn above 8 degrees gets a corner pier (any angle works, 90 degrees looks best).
- `style` (default `rammed`), `height` and `thick` (defaults and limits per style; values outside the limits are clamped, the modules stretch to the exact value; the footprint uses the same numbers):

| style | look | height (default, limits) | thick (default, limits) | extras |
|---|---|---|---|---|
| `rammed` | rammed earth, stepped layers, stone plinth, merlons, wooden spouts | 7 (3.5-12) | 3.0 (2-4.5) | stairs |
| `brick` | grey brick town wall, string courses, corbelled cornice, parapet with crenel notches and slits | 8 (4-13) | 3.2 (2.2-4.8) | stairs |
| `stone` | mountain-pass dry stone wall, rough blocks, irregular parapet | 6 (3-10) | 2.6 (1.8-4) | stairs |
| `palisade` | sharpened logs, rails, walkway behind | 3.6 (2.2-5.5) | 0.6 (fixed) | none |
| `fence` | low wooden fence | 1.4 (0.8-2.2) | 0.3 (fixed) | none |
| `ruin` | eroded rammed wall, uneven top, rubble at the foot | 4.4 (2.5-7) | 3.0 (2-4.5) | none |
- Modules (kit files `wall_<style>`): straight segments of about 4 m (the three height variants are chosen by height, the exact height is stretched), corner pier, end cap (path ends), broken ends and a rubble heap (breaches), stairs. Everything of one wall is merged per material (about 6 draw calls). The footprint is one capsule per path edge piece, half thickness `thick / 2`.
- `towers`: `every` m (default 36; the path gets evenly spaced towers from start to end), `kind`: `watch` (wooden watchtower that straddles the wall, platform above the wall top, the wall runs through; default) or `corner` (square rammed-earth tower 7.2 m wide, the wall is cut for it; also placed at every vertex with a turn above 20 degrees). `ids` names them in order (so `break_wall(id)` and `ignite(id)` work), `height` overrides the tower height. A tower within 3 m of a gate or a breach is left out.
- `gates`: `{id, at, kind, open}`. `at`: fraction of the path length (0..1) or, when >= 2, the index of a path vertex. `kind` (default `great`) and size (mass width x depth, passage width, tower height):

| kind | mass | passage | leaves | tower |
|---|---|---|---|---|
| `great` | 26 x 12 | 10 wide, 9 high | 2 x 4.8 m studded | 3 storeys incl. double roof, about 22 m |
| `town` | 15 x 8 | 7 wide, 5.6 high | 2 x 3.3 m | single pavilion, about 12.6 m |
| `small` | 9 x 4.4 | 4 wide, 3.5 high | 2 x 1.9 m | gatehouse roof, about 8.6 m |
| `postern` | 5.2 x 3.4 | 2.5 wide | 2 x 1.1 m | none, as high as the wall |
  The wall is cut by the mass width; a **closed gate blocks** (two leaf capsules, listed in `gates[id]`), `open: true` frees the passage and lists no leaves. The leaves swing 100 degrees to the inside in 2.2 s (`open_gate(id)` / `close_gate(id)`); `break_wall(gate id)` splinters the leaves and leaves the passage open.
- `broken: [[t0, t1], ...]`: a breach between two path fractions (a gap in the footprint, broken wall ends, rubble heap in the middle; two small rubble circles at the gap ends when the gap is 5 m or longer; a gap under 5 m is simply open).
- `breakable: [{id, at, len}]`: sections that collapse on `break_wall(id)` (default `len` 10 m, at least 3): the wall pieces vanish from the footprint (`breaks[id]`), rubble and dust appear. A wall that has an `id` and no `breakable` gets one section of 10 m (at most a quarter of the length) in its middle named after the wall id.
- `stairs: [t, ...]`: a 12 m stair run on the inside, centred at t (rammed, brick, stone only). The stair block is solid for the AI.
- `start`: `"up"` (default) or `"down"`. A `start: "down"` wall (sand walls that the Director raises, for example in `tong_gate`) is built hidden below the ground: everything of the wall (modules, gates, towers, ladders) hangs under one node that starts at y = -(tallest part + 0.6 m); `burning` is ignored. `wall_footprint` has the same segments as for an up wall (no rubble circles) and lists **all** of its segment indices in the extra result key `"raise"` (an empty array for every other wall); world-core starts those segments disabled. The Director raises it with `ctx.pieces[id].raise(secs)` (default 3 s, ease-out; found with `has_method("raise")`; the wall needs an `id`): the wall grows out of the ground, shudders 0.03 m in x at the start, and `ctx.fx.smoke_at(parent, pos, size, "dust")` clouds appear every 6 m along it (at most 8, freed after 3 s). The AI side must enable the `raise` segments when the wall has risen.
- `ladders: [[t, count]]`: siege ladders (decoration, no footprint) leaning on the outside, 1.6 m apart. `burning: [t, ...]`: flames on the wall top (through the fx hooks) from the start; `ignite(wall id)` lights them, `extinguish` stops them.
### 9.2 Landmark types (`landmarks` entries, `pos`, `yaw`, `scale` as usual; yaw 0: the front, ladder side, gate outside or bridge end A looks along +z)
| type | params (default, unit) | notes |
|---|---|---|
| `gate_tower` | `kind` great (great, town, small, postern), `open` false | the gates of 9.1 as a free-standing structure; passage along local z; `open_gate(id)`; footprint blocks the mass, closed leaves are in `gates[id]` |
| `watchtower` | `height` 10 (8-14) | wooden 4-legged platform with ladder and tiled hip roof; footprint = 4 leg capsules (r 0.55) at +-2.3 m, one can walk under it |
| `corner_tower` | `height` 14 (10-20) | rammed-earth square tower 7.2 m wide, two-tier tiled roof, door and arrow slits; footprint 3 bands covering the square |
| `beacon` | `height` 10.4 (8-14) | Han fenghuo tower: tapering earth tower with fire cage and ladder, footprint 8 x 8; `ignite(id)` lights fire and a smoke column |
| `bridge_stone` | `length` 24 (14-40 m), `width` 6 (2-12 m) | arched stone bridge with balustrade, lions on the end posts; spans of 8 m are repeated, ends are abutments |
| `bridge_wood` | `length` 18 (8-40 m), `width` 3.6 (2-12 m) | plank deck on timber piles with rails |
- Bridges run along local z, centred on `pos`. Footprint: one `ways` capsule over the whole length (plus 0.6 m on each bank, half width = width / 2 - 0.4 m) so that water can be crossed, and two rail segments. The walkable plane is flat, so **the deck is at ground level (+0.05 m)**: put the bridge where the bank edges are, with the river path across its middle. The arches of `bridge_stone` are under the deck: use a river `level` of -1.2 or lower (default -0.35) if you want them to show above the water.
- Towers and gates: `break_wall(id)` swaps the structure for a rubble heap and dust, `breaks[id]` lists all its segments; `ignite(id)` lights fires on towers (`beacon`: signal fire and smoke). Give `id` to everything the Director talks to.
- Poly budgets (tris): great gate 18k, town 9.7k, small 6.4k, postern 2.9k, corner tower 7k, watchtower 2.1k, beacon 1.5k, bridge spans 0.4-0.8k, wall styles 2-4k per kit file (one wall costs about 700 tris per 4 m).

## 10. Ships, siege and camp kit (class `KitSiege`, file `scripts/world/kit_siege.gd`)
Entry: `{"id": "fleet_1", "type": "warship", "pos": [x, z], "yaw": 90, "scale": 1.0, "team": 1, "params": {...}}`. Yaw in degrees, **+Z is the front** (bow, tent door, assault face) at yaw 0. `team`: 0 blue, 1 red, -1 neutral
(flags, pennants, banners, tent cloth). Every type has `params.seed` (or the entry `seed`) for small random choices. All sizes are metres at scale 1.0; `scale` scales model and footprint together.
Events (Director): `ignite(id)`, `extinguish(id)`, `break_wall(id)`; `"burning": true` in params = ignite at load. Fires use `ctx.fx.fire_at`, smoke `ctx.fx.smoke_at`.
**Water things float.** The model's waterline is at world y = `params.level` (default -0.35), whatever the ground height under it is. Ships bob and roll gently (`bob` = amplitude factor, default 1).
| type | params (default) | size, footprint | events |
|---|---|---|---|
| `warship` | `sail` "up" / "furled" / "lowered" (up); `burning` false; `bob` 1; `level` -0.35 | lou chuan 40 x 9 m, mast 21 m, 25k tris. Two sides as capsules (x = +-3.7, half thickness 0.8) + bow taper + end circles | ignite: 11 flames (deck, tower, pavilion, sails) + 3 smoke columns, wood turns `charred`, sails burn through in 40 s, lists 4 deg in 20 s. break: sinks 3 m in 12 s, lists to 12+ deg, flames die |
| `warship_small` | `burning`, `bob`, `level` | mengchong 20 x 5.4 m, hide-covered casemate with oar ports, 4.7k tris. Capsule sides x = +-2.0 | as warship |
| `boat` | `bob`, `level` | sampan 6.2 x 1.5 m with a pole and a mat cover, 2.1k tris. Capsule sides x = +-0.45 | break: capsizes, sinks 1 m |
| `boat_bridge` | `from`, `to` = WORLD points [x, z] of the two bank ends (ramps included); `count` boats (10..14, from the length; 12 without from/to); `level` | boats side by side, 3.5 m deck, rope rails, 3 m ramps. Without from/to it runs along local z, 42 m. Footprint: one `ways` capsule from to (half width 1.75) + 2 rail segments | break: sinks 1.2 m |
| `pier` | `length` 10 (min 4) | jetty 3.1 m wide, deck 0.96 m high, on piles; starts at local z = 0 over water, a ramp down to the bank at z -3..0. Footprint: one `ways` capsule (half width 1.55) | ignite: charred + flames; break: tilts |
| `siege_ladder` | `variant` 0..2 = lean 12 / 18 / 24 deg from vertical (from seed) | 6.5 m, hooks lean toward +Z (the wall). Footprint: a segment (half thickness 0.3) | none |
| `catapult` | `loaded` true | traction stone thrower 3.8 x 5.6 m, h 3.8; loaded = arm back, stone in the sling; false = arm forward, empty sling. 4 segments | ignite; break: arm falls, frame tilts |
| `ram` | `burning` | covered ram carriage 4 x 7.6 m (+1.9 m of beam in front), h 3.6. 4 segments | ignite; break: collapses |
| `siege_tower` | `ramp` "up" / "down" (up); `burning` | 5.4 x 5.4 m at the base, 10 m high (12.7 m with the raised ramp), hide covered, flag on top. 4 segments | piece open / close (`open_gate(id)` / `close_gate(id)`) lower / raise the assault ramp in 1.4 s; ignite; break |
| `tent` | `color` "canvas" / "red" / "blue" / "black" (team decides: -1 canvas, 0 blue, 1 red) | ridge army tent 3.6 x 4.8 m, h 2.45, door +Z. Circle r 2.4 | ignite: charred + fire; break: flattens |
| `tent_big` | `color` (trim colour, default red or team) | command tent 6.4 x 9 m + porch, h 4.2, 4 pennant poles. Circle r 4.4 | as tent |
| `tent_round` | `color` | felt tent 5.8 m across, h 3.3. Circle r 3.0 | as tent |
| `camp` | `size` 36 (16..120); `tents` size^2/110 (min 4); `round` tents/5; `palisade` false; `lit` true; `color`; `seed` | street along z, tents in rows (two columns per side, the second back to back with the first), command tent at +Z (door to -Z), camp fires, 4 banner poles, barrels, crates, carts, haystack. Palisade ring radius size/2+5 with a 7 m gate gap toward -Z. Circles: tents + fires; palisade = segments (half thickness 0.25) | extinguish: fires out; ignite: big fires; break: tents flatten |
| `barricade` | `length` 8; `style` "cheval" / "stakes" | runs along local x, front +Z. One segment (half thickness 0.6) | none |
| `cart` / `wagon` | `broken` false (one wheel gone, tilted); `loaded` true (cart sacks); `color` (wagon cover) | cart 1.6 x 2.2 m, wagon 2.2 x 3.8 m, shafts rest on a prop. 4 segments | ignite; break |
| `haystack` | none | r 1.7, h 2.6. Circle r 1.5 | ignite: big fire; break |
| `wreck` | `kind` "ship" / "wagon" (ship); `burning` false; `level` | burnt hull 14 x 4.4 m, sits 0.45 m low, snapped mast; or a smashed wagon | break: sinks |
| `brazier` | `lit` "auto" / true / false (auto = lit when `map.time` is night, dusk, dawn or theme river_night); `size` 0.9 | iron fire basket on a tripod, h 1.15. Circle r 0.45 | ignite lights, extinguish puts out |
| `lantern_post` | `light` false (true adds an OmniLight3D) | red post, hanging paper lantern (emissive), h 2.7. Circle r 0.25 | none |
| `banner_pole` | `team` (colours and glyph of the side); `color` blue/red/black/gold/green/white or `#rrggbb`; `glyph` name of `tex/glyph_<name>.png` (cao wei liu shu zhao guan zhang ma zhuge sun wu zhou huang tian dong yuan lu han xu xiahou), `ally` = allied mark, `""` = none; `height` 7 (pole top, max 9); `size_scale` 1 (or `width` 1.15 = cloth width; the flag is 1.15 x 3.1 at scale 1) | army standard: generated pole on a stone plinth with bronze finial; the flag is `WorldBanners.flag(color, glyph, size, seed)` hung at the pole top and turned downwind (`atan2(-wind.z, wind.x)`), so it flutters like every other flag. Without `color` the cloth follows the team: 0 blue-teal + allied mark (`ally`), 1 red + gold `cao`, else grey without mark; `set_team` swaps flag (a given `color` or `glyph` stays). Circle r 0.3 | break: topples |
| `arrows` / `spears` / `shields` | `count` 8 / 6 / 5; `radius` 1.2 / 1.8 / 1.6 | stuck arrows; lying spears, dao, halberds, bows; round and tall shields. No obstacle | none |
| `barrel` / `crate` | `count` 1..3 (1) | h 0.95 / 0.62. Circle r 0.4 / 0.55 (+ per extra item) | ignite; break |
| `stump` / `log` | `log`: `length` 3 | stump r 0.4; log r 0.27, segment | none |
| `corpses_pile` | `size` 1 (0.4..3); `extra` 6 (loose items around) | **no gore**: a heap of dropped lamellar armour, helmets, shields, spears and daos, 2.4 m across at size 1. No obstacle | none |
| `deck` | `rect` [x0, z0, x1, z1] in WORLD coordinates (default 12 x 24 around `pos`; `pos` = rect centre, yaw 0); `hulls` 3..5 (from the width; 3 m per hull); `stumps` 1..3 (length/9); `cargo` 0..24 (barrels, crates, sacks; area/50); `name`; `level` -0.35; `state` / `burning` | landmark for the chained Red Cliffs fleet: planks on lashed pontoon hulls, plank surface at y = level + 0.40 = **0.05 at level -0.35 exactly, flat**; `wood_plank` boards 0.28 m wide and 3.2 m long across the deck, `wood_weathered` edge boards, cross beams, mast stumps, cleats and rope lines, coils, cargo. 12 x 24 m about 5.9k tris. Footprint: ONE `ways` capsule along the long axis (half width = short side / 2), no circles, no segments | `set_state("intact" / "burning" / "burnt" / "sunk")` (below). ignite = up to 6 flames (length/5) + 2 smoke columns, wood turns `charred`; extinguish = flames out (stays charred); break = sinks 3.5 m and lists 3 deg in 8 s, flames die |
| `link` | `a` [x, z], `b` [x, z] centres of the two decks; `rect` [x0, z0, x1, z1] of the walkway (world); `winch` false; `level`; `state` | 6 m wide plank walkway at y 0.05 between two decks, two halves on small lashed boats (hinged at the decks), posts and iron chains on both sides (tubes, sag 0.4 m), optional chain winch at deck A. 4.8k tris for 28 m with winch. Footprint: ONE `ways` capsule from end to end (half width 3), nothing else | `set_state("intact" / "heating" / "cut")`. heating (= ignite) = chains glow `ember` + smoke; cut (= break) = the two halves tilt down about their deck ends into the water in 2 s, the chains hang from the posts; `intact` mends it |
- Poly counts (kit files, all pieces of a camp or bridge are merged to one mesh per trim): warship 24.7k, warship_small 4.7k, boat 2.1k, bridge module 1.2k, pier 1.0k, ladder 0.7k, catapult 1.9k, ram 1.8k, siege tower 4.2k, camp items 8.0k (all together), wreck 2.1k, props 6.5k (all together), deck kit 1.1k (a 12 x 24 m deck about 6k, a 28 m link 4.8k). The default 36 m camp (11 tents, 2 round tents, 2 carts) is about 13k, 20k with the palisade ring (44 segments of 170).
- **Chained fleet (`deck`, `link`)**: `set_state(state)` exists on the pieces `deck` and `link` only (the base `WorldPiece` has none: call `if piece.has_method("set_state")`). A deck takes `intact | burning | burnt | sunk`, a link `intact | heating | cut`; the handlers (`ignite`, `extinguish`, `break_down`) do the same, so the Director and `World.deck_state / link_state` can use either. The plank top of both lies at `level + 0.40` (DECK_TOP) above the piece waterline: keep `level` -0.35 and the walkable surface is at y = 0.05, the same height for decks and links, so nobody steps. A deck does not bob (the fleet is chained). Both types have no obstacles: only `ways` (walkable over water).
- **Batches**: `KitSiege.has_batch(type)` is true for `barrel crate cart haystack stump log arrows spears shields`. `KitSiege.build_batch(type, placements, ctx, opts := {}) -> Node3D` takes ALL placements of one type (the same dictionaries as `build`: pos, yaw, scale, params, seed) and returns ONE node with one `MultiMeshInstance3D` per cell (default 48 m, 64 m for cart and haystack) and kit part (2 to 15 draw calls per cell and type, depending on the parts of the item, instead of one per piece and material), hidden beyond the view distance (barrel 140 m, cart 200 m, haystack 220 m, arrows 80 m; `opts.far_scale` multiplies it, `opts.cell` sets the cell). It draws exactly what `build` draws (tested: same triangles, same world bounds). It is static: no `id`, no ignite, break or team colour; pieces that must burn or break are built with `build`. Node meta `instances`, `multimeshes`.
- Files: `assets/world/kits/sg_*.wkm.*` (`sg_props` and `sg_camp` hold many items as parts named `<item>-<trim>`), shader `shaders/world_sail.gdshader`, Blender scripts `tools/world/kits/siege/` (`build_all.py` builds all kits and the previews, `verify.py` checks the files without Blender). Previews: `docs/reports/world_previews/siege/`.

## 11. Plants and props kit (owner: flora; classes `KitFlora`, `WorldFlora`, `WorldFloraGen`)
Entry: `{"type": "pine", "pos": [x, z], "yaw": 0, "scale": 1.0, "seed": 0, "params": {...}}`, or a scatter of 400 trees `{"type": "scatter", "kind": "pine", ...}` (the world hands ALL placements of one type to `KitFlora.build_batch`: one node, MultiMeshes per 32 m cell, 3 levels of detail switched by camera distance).
`seed` (0 = from the position) picks one of 8 shapes of a type; every tree also gets its own scale (+-6 %), lean (2 degrees) and colour (from its position). Footprint circles scale with `scale` and turn with `yaw`.
| type | params (default) | size at scale 1, footprint | notes |
|---|---|---|---|
| `pine` | `snow` (theme) | 9.5-13.5 m, crown r 2.3-3.0. Trunk circle r 0.40 | tiers of needle cards, trunk visible, flat top |
| `pine_snow` | none | as `pine`. r 0.40 | white caps on every branch, always |
| `fir` | `snow` | 8-10.5 m, crown r 1.8-2.3. r 0.34 | dense Christmas-tree shape, 12 tiers |
| `cypress` | `snow` | 8.5-12.5 m, crown r about 1.1. r 0.30 | dark narrow flame |
| `broadleaf` | `color` "dry" turns it olive; `snow` | 9-11 m, crown r 3.6-4.8. r 0.52 | round crown of leaf plates on 3-5 limbs |
| `maple` | `color` red / orange / gold (default: each tree red, orange or gold by position) | 7-8 m, crown r 3.2-4.2. r 0.42 | dense round crown, autumn colours |
| `willow` | `color` | 6.5-9 m, crown r 3.4-4.4. r 0.58 | dome and 40 hanging curtains down to about 1 m above the ground |
| `bamboo` | `radius` 1.0 (clump footprint) | clump of 11 canes, 5.5-9 m. One circle r = `radius` | segmented canes sway strongly, leaf plumes in the upper half |
| `dead` | none | 4.6-7.2 m bare tree. r 0.30 | weathered grey wood, 3 levels of branches |
| `burnt` | `burning` false: smouldering cracks glow (55 %); true: bright embers and 2 small fires (`ctx.fx.fire_at`) | 3-5 m charred stump with stubs. r 0.40 | `ignite` / `extinguish` (Director) light 2 fires on ANY tree |
| `boulder` | `style` "mixed" / "plain" (2 big boulders) / "moss" (6 mossy rocks); `tint` "#rrggbb" (default from the theme far rock colour); `snow` (theme) | about 2 m long, 8 shapes from the Poly Haven GLBs. Circle r 0.6-1.0 | snow dusting on the upward surfaces (shader `world_tree_rock`) |
| `rock_cluster` | `count` 4 (2-8), `style`, `spread` 1.0, `tint`, `snow` | 3-6 rocks of different size, one merged mesh. One circle per rock | |
| `rock_spire` | `height` 8-25 (default 9 / 13 / 17 / 22 from the seed), `tint`, `variant` 0-7 | main column + 2 smaller ones, faceted, strata colours, trim `stone`. 3 circles, main r = 0.085 h + 1.0 | for canyon and mountain edges |
| `bush` | `color` "dry"; `snow` | 1.2 m high, 1.0-1.4 m radius. No obstacle | low leaf plates |
| `crops` | `size` [20, 16] (3-80 m), `kind` wheat / rice / millet, `seed` | a field patch centred on `pos`, rows 0.6 m apart, a clump every 0.85 m: wheat 0.85 m, rice 0.7 m, millet 1.2 m. No obstacle | crossed card quads that sway and bend away from the hero; about 700 instances for 20 x 16 m |
| `reeds` | `radius` 4 (0.8-20), `density` 1.1 clumps per m2, `hscale` 1.0 (0.2-1.5, height factor; the world sets 0.55 inside the walkable rectangle) | a reed bed with a ragged edge, at most 320 clumps (batches: 0.8 x density, at most 140, clumps of 30 / 12 triangles, switch at 24 m). No obstacle | same reeds as the plains grass (cattails); never higher than 1.2 m inside the walkable rectangle and 6 m beyond it, up to 2 m further out |
- **Height caps and near fade**: reeds and tall grass blades stay under 1.2 m, tall grass cards under 0.9 m, inside the walkable rectangle and 6 m beyond it (soft cap in the shader, uniforms `play_half`, `cap_in`, `cap_out`); further out they may reach 2 m. Tall plants also shrink to 35 % right at the camera and at the hero and are full height from 6 m (`near_min`). The theme `tint` of `dry_gold` and `snow_dead` is warmed toward #e0c890 / #f0e4cc.
- **Themes and ground cover** (`themes.json` `grass`): `card` straw / green / dry_gold / snow_dead / none, `density` (short grass and cards), `tall` (tall grass), `reeds` (multipliers: 1.0 = the Changban plains look, 0 = none, 1.3 = denser), `tint` (colour multiplier). The density map decides WHERE (R grass, G reed band, B road, A puddle). Grass is built from 16 m chunks over the walkable rectangle + 12 m. Candidate points of cards and blades sit on a jittered grid of 0.4 m cells (even cover, no clumps, no visible lattice); a density map coarser than 0.45 m per pixel is smoothed (bilinear) when loaded; short grass has a floor of 0.25 outside puddles and paving, so trampled mud is not bare. Wind comes from the global `wind_field`; `WorldFlora.snow` (0..1) whitens grass tips; `set_density_scale(0..1)` is the quality switch.
- **Scenery** (`themes.json` `scenery`, or `map.scenery` of the same form): `{"kind": "pine", "per_km2": 300, "band": [30, 260]}` = trees and rocks OUTSIDE the walkable rectangle, between `band[0]` and `band[1]` metres from its edge, on the real height (hills, ridges, terrain features; trees skip slopes above 3.4 m rise per 2.5 m and heights above 190 m). Kinds: any tree, `boulder`, `rock_spire`, `bush`, `reeds` (a bed per placement). Positions are seeded by cell and kind: the same every run.
- **Triangles** (one tree, level of detail 0 / 1 / 2): pine 681 / 223 / 116, fir 865 / 257 / 116, cypress 204 / 108 / 66, broadleaf 341 / 199 / 83, maple 401 / 211 / 83, willow 407 / 287 / 119, bamboo 1067 / 420 / 280, dead up to 1098 / 509 / 148, burnt up to 334 / 334 / 120, bush 40, rock_spire 627 / 264 / 88, boulder 700-5000 (GLB) / 80. Batches switch level at 50 and 125 m (trees), 55 m (boulder), 95 m (spire); scenery uses 1.7 times these distances and 64 m cells.
- Files: `scripts/world/kit_flora.gd`, `world_flora.gd`, `world_flora_gen.gd` (pure mesh generators), shaders `world_grass`, `world_grass_card`, `world_tree`, `world_tree_bark`, `world_tree_rock` (+ `world_tree.gdshaderinc`), cards `assets/world/tex/card_*.png` (`tools/world/bake_cards.py`). Previews and checks: `tools/world/flora_view.py` (Blender renders of the real generators, run without Godot by `tools/world/gdrun.py`), `tools/world/flora_verify.py`; images in `docs/reports/world_previews/flora/`.

## 12. Preview tool, check and baker (owner: maps; all `python3 -I`, none starts Godot)
- **Look:** `python3 -I tools/world/map_preview.py <campaign id | json path> out.png [--scale 5] [--exact auto|off]` draws the top-down plan at 5 px per metre (x east = right, z south = down): walkable rectangle, cliff bands, roads
  (paved = grey), water (river ribbon from path and width, lakes, marsh, sea, `ways`), walls with tick marks on the battlement side, gate mass outlines (red closed, green open), towers, every footprint
  (circles, capsules), scatter trees and rocks, fires, bases with radius and owner colour, the start with its facing, and the path and run time (distance / 7 m/s) from the start to each base.
  A 1.8 m figure, a 1.2 m soldier column and a 20 m scale bar are drawn; the legend says what is exact. Do it for every map and LOOK. Ten finished examples: `docs/reports/world_previews/maps/<theme>.png`.
- **Check:** `python3 -I tools/world/check_map.py [--all | <id> ...]` rasterises the obstacles at 1 m (body 0.6 m), floods from `start` and reports the walkable fraction, free pockets, unreachable bases, the clearance and the free
  share of an 18 m arena around each base, run times start to base and base to nearest base (goal 25-60 s between main places), structures that overlap, and which bases need an `open_gate` (it also runs with every gate closed).
  Exit code 1 when the start or a base cannot be reached. The obstacles are the engine's own `WorldObstacles.compute`, run through `tools/check/gdsim.py` (about 4 s); without gdsim it falls back to the Python kit ports (`tools/world/mapgeo.py`, scatter positions then approximate).
  The main block treats every gate as open; a `note:` line says whether the bases are also reachable with every gate closed. `validate_data.py` is stricter about gates (it counts only the
  gates an event opens), so give every base a way in with all gates closed (a breach, an open gate, a second way) unless an event opens it.
- **Demo maps:** `data/maps_demo/<theme>.json` = `{"map": {...}, "bases": [...], "start": {...}}`, one per theme (plains with `"legacy": "changban"`). Copy a block and change it. Drawn by `tools/world/gen_demo_maps.py`. WorldObstacles reads `map.bases` / `map.start` for the `center` avoid rule: put them into the map block when you load a demo file by itself.
- **Ground maps:** `python3 -I tools/world/bake_maps.py [--all] [--demos] [id ...] [--force]` (`--all` = every campaign, `--demos` = the maps_demo files, which the game does not use) bakes `assets/world/maps/<id>/ctrl.png` (2048, R trample 0..1, G puddle potential, B rut profile, A grass density), `zone.png` (512, R macro tint, G mid tint,
  B layer zone 0 base / 0.5 trample / 1 patch, A wet-edge band), `cpu.png` (256, R grass, G reed band, B road/trample, A puddle; read with Image or FileAccess, no `.import`) and `rect.json`
  (`{"origin": [x0, z0], "size": [w, d]}` = walkable rectangle + 16 m each side; pixel (i, j) = origin + ((i + .5) / N * w, (j + .5) / N * d); the textures are square, so uv = (xz - origin) / size). Inputs: theme `ground` (puddles, ruts, zone style
  mixed / patches / town / none), `map.ground.wet`, roads (paved: trample 1, no ruts), bases, start, fires, camp / tent / building landmarks, walls (dirt strip), water (no puddles under water, wet shore band, reeds), cliffs and mounds.
  `map.decks` / `map.links` rectangles (`{"id", "rect": [x0, z0, x1, z1]}`) get no puddles, grass, trample or reeds, and the preview and check draw and walk them. Deterministic from `map.seed`, 1-9 s per map, about 3 MB per ctrl.
  `changban` is baked like the others (the old `assets/world/tex/ground_*.png` stay as a fallback). A map whose JSON did not change is not baked again (hash in `rect.json`).

## 13. Obstacles for NavMap (shared contract with ai and engine)
`WorldObstacles.compute(map: Dictionary) -> Dictionary`, a static, pure function (no scene access), deterministic for a map (the seed is inside it). Result:
```
{ "bounds": [minx, minz, maxx, maxz],                    # walkable rectangle
  "circles": [[x, z, r], ...],                           # trees, rocks, tents, small buildings, mounds, cart bodies
  "segments": [[x0, z0, x1, z1, half_thick], ...],       # walls, gate leaves, fences, building sides (capsules: blocked if the distance to the segment < half_thick + body radius)
  "water": [ {"poly": [[x,z],...], "shallow": false, "ways": [[x0,z0,x1,z1,hw],...]}, ... ],
  "gates": { "<gate id>": {"segments": [indices into "segments"], "pos": [x, z]} },   # these segments disappear on open_gate
  "breaks": { "<id>": [indices] },                       # pieces removed by break_wall(id)
  "raises": { "<wall id>": [indices] },                  # walls with "start": "down": these segments must start OFF; raise_wall(id) switches them on
  "ids": { "<landmark id>": {"pos": [x, z], "circles": [indices], "segments": [indices]} } }
```
`NavMap.build(map)` calls it. When the Director opens a gate, `NavMap` calls `World`-independent `nav.disable_segments(gates[id].segments)`. The visuals are built from the same list of placements, so the two always agree.
Walls with `"start": "down"` (tong_gate): their segments are in `raises` under the wall id, and also in `gates` under the same id, so that `nav.set_gate(id, true)` at the start switches them off and the existing `nav.set_gate(id, false)` of the `raise_wall` command switches them on. The wall piece lies under the ground until `World.raise_wall(id, secs)`.
`map.decks` and `map.links` (red_cliffs, chained fleet) are expanded by the plan into items of type `deck` and `link` (`items[].p.params`: `rect`, deck `name`, `sink_after`; link `a`, `b` = the deck centres, `winch`, `cut_after`). Decks and links are walkable: they add `ways` to `water` and no circles or segments.

## 14. As built: loading, API and ground maps (owner: world; details in docs/reports/world_core.md)
- Loading: `var w := World.new(); w.begin_build(map, campaign.id); while w.build_step() < 1.0: <draw loading bar, yield a frame>; add_child(w); w.set_bases(campaign.bases)`. Each `build_step()` takes about 6 ms; a map builds in 2-5 s. `w.setup(map, id)` does it all at once (tools, tests). Signal `ready_built`. Per frame: `World.update_wind(dt)`, `w.set_focus(player_pos)` (grass bends, weather follows).
- Director events on World: `open_gate(id)`, `close_gate(id)`, `set_base_owner(id, team)`, `start_fire(pos, radius, opts := {})` (opts: `id`, `ash`, `time`, `kind`, see WorldFx.start_fire; at most 12 full fire areas, more become cheap cells), `stop_fire(pos, radius)`, `stop_fire_id(id)` (stops the fire that was started with opts.id), `set_weather(kind)`, `break_wall(id_or_pos)`, `ignite(id)`, `extinguish(id)`, `set_look(effect)` (time of day, wind, fog changes), `height_at(x, z)`, `raise_wall(id, secs := 2.5)` (a wall with `"start": "down"` grows out of the ground), `deck_state(id, state)` (intact, burning, burnt, sunk), `link_state(id, state)` (intact, heating, cut), `fire_node({id, state, pos, radius})` (state of a deck or link by its id; a burning node without a piece starts a ground fire), `warm_list()` (materials for shader warm-up). Base flags (`set_bases`) are 0.75 scale, at most 9 m tall, and stand on the edge of the base circle away from the player start.
- `map.time` (`dawn day noon dusk evening night`) gives sun, fog and exposure presets when `sun` / `fog` are not set.
- Ground maps: campaign `<id>` uses `assets/world/maps/<id>/{ctrl,zone,cpu}.png + rect.json`, made by `python3 -I tools/world/bake_maps.py <id>` (or `--all`; run it after you change roads, water, walls, bases or fires of a map; the images are 1-3 MB each). `changban` uses the hand-baked `assets/world/tex/ground_*.png`. A map without baked images gets small procedural ones (no ruts, no roads).
- Shader globals set at runtime: `wind_field` (project.godot), `world_wet`, `world_snow` (registered by WorldWeather).
- Obstacle plan: `WorldObstacles.compute(map)` also returns `items`, `scatter`, `cliffs`, `water_list`; the AI uses the section 13 keys only.
- Budget notes: 80 % of the world's draw calls are structures; very large scatters (reeds, bushes) are thinned in the visuals only, not in the obstacles. Put `fires` sparingly (each fire has a light; the world keeps at most 16 lights).

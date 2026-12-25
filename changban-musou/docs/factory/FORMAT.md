# Factory file formats (cbm2)

Owner: factory. Everything under `tools/blend/factory/` runs inside Blender (`tools/slot.sh blender --background --factory-startup --python <script> -- <args>`).
Blender axes: +X = wearer's left, -Y = front, +Z = up. Files use Godot axes: `(x, z, -y)`; a character faces +Z, left side is +X, feet on y = 0.

## Mesh: `<name>.bin` + `<name>.json`
One surface per material (surface name = material name). Per surface block (offset `off` in the json), little endian, tightly packed:

| array | type | notes |
|---|---|---|
| pos | f32 x3 | `PackedByteArray.to_vector3_array()` |
| normal | f32 x3 | unit |
| tangent | f32 x4 | Godot convention (w = +1 unless the UV map is mirrored). Computed from UV1 or UV2 (`surface.uv`) |
| uv1 | f32 x2 | unique map: face, skin, hair cards |
| uv2 | f32 x2 | metric map in metres: tiling materials multiply it by the material's `uv` |
| color | f32 x4 | r = baked ambient occlusion, g = height (y * 0.5, clamped 0..1), b = aux (0..1, free use), a = 1 |
| bones | i32 x4 (f32 x4 when `crowd`) | only when `skinned` |
| weights | f32 x4 | only when `skinned`, sum = 1 |
| index | i32 x3 per triangle | Godot winding (clockwise front) |

Header json (`<name>.json`):
```
{"format":"cbm2","name":"zhao_yun","skinned":true,"crowd":false,"tris":48123,"aabb":[x0,y0,z0,x1,y1,z1],
 "surfaces":[{"name":"plate_main","mat":"plate_main","verts":8123,"tris":14000,"off":0,"uv":2}],
 "materials":{"plate_main":{material descriptor}},
 "bones":[{"name":"pelvis","parent":-1,"basis":[9 floats, columns of the rest basis],"pos":[x,y,z]}],     # heroes only
 "body":{"scale":1.0,"height":1.82,"ankle":0.102,"hands":{"r":"grip","l":"grip"}},                       # heroes only
 "sockets":{"name":[x,y,z] or {"bone":"head","pos":[x,y,z],"dir":[x,y,z]}},
 "cloth":[{"kind":"cape|ribbon|tassel|skirt_panel","bone":"chest","pins":[[x,y,z],...],"len":0.9,"width":[top,bottom],"material":"cape","drag":0.98,"air":3.0,"gpu":true}],
 "tips":{"base":[x,y,z],"tip":[x,y,z]}                                                                  # weapons only: blade base and tip for the trail
}
```
Skeleton (heroes and crowd soldiers): 22 bones in this fixed order, names and parents never change, only `pos`/`basis` (body proportions):
`pelvis spine1 spine2 chest neck head clav_l ua_l la_l hand_l clav_r ua_r la_r hand_r ul_l ll_l foot_l toe_l ul_r ll_r foot_r toe_r`. `pos` is the rest position (root space, feet on y = 0). `basis` is the rest basis. Skin bind = `rest.affine_inverse()`.

## Material descriptor
Paths are relative to `res://assets/`. `col` is sRGB, `nrm` is an OpenGL normal map, `orm` is R = AO, G = roughness, B = metal.
```
{"shader":"char"|"hair", "col":"char/tex/steel_col.png", "nrm":"...", "orm":"...",
 "uv":[sx,sy], "use_uv1":false, "tint":[r,g,b], "gray":0..1, "metal_mul":1, "rough_mul":1, "nrm_depth":1,
 "dirt":0..1, "cloth":0|1, "sway":0..1, "skin":0|1, "has_cord":0|1, "cord_tint":[r,g,b],
 "fold":"path", "fold_depth":1.3, "emission":[r,g,b,energy], "cut":0.0}
```
`tint` may exceed 1 (metals). They map one to one to `shaders/char.gdshaderinc` uniforms (`uv` -> `uv_scale`). `cut` > 0 turns on alpha scissor for hair cards and feathers.
Texture files live in `assets/char/tex/` (shared tiling sets, 1024 px unless stated) and `assets/heroes/tex/<hero>_*.png` (unique face/body).

## Material presets
`tools/blend/factory/materials.py`: `PRESETS[name] -> descriptor`, `mat(name, tint=None, **overrides)`; a hero's `appearance.materials` block overrides any preset per part.

## Runtime conventions (scripts/core/mesh_bin.gd, scripts/battle/fighter_body.gd; written by runtime, 2026-12-23)
* `MeshBin.load_mesh(path_no_ext, crowd := false)` reads `<path>.bin/.json` from `res://` with FileAccess (no Godot import). Surface name = `name` of the surface entry; the material descriptor is `materials[mat]`. A missing file gives one warning and a small cube.
  `crowd` (soldiers): bone ids and weights go to `CUSTOM0` / `CUSTOM1` (RGBA float) for the crowd shader. Heroes and weapons: `ARRAY_BONES` / `ARRAY_WEIGHTS`.
* Textures: `col nrm orm fold` are paths below `res://assets/`. Imported files (`.import` next to them) go through `load()`, others through `Image.load_from_file` + `generate_mipmaps()`.
* Descriptor `shader`: `char` (default), `char_cut` is chosen when `cut` > 0 (alpha scissor on the colour texture alpha), `hair` (`col`, `tint`, `solid`), `cape` (`tint` = outer, `lining`, `col`, `nrm`). `emission` [r, g, b, energy] maps to the char shader uniform `emission`.
* Hero `cloth[].pins`: positions in the REST space of the mesh (the same space as the vertices, feet on y = 0). The body turns them into the local space of `bone` once (`rest[bone].affine_inverse() * pin`) and follows that bone. One pin gives a two pin ribbon of the given width.
  `kind`: `cape` with `gpu: true` is drawn by the cape shader (7 x 9 grid; the solver may run on a smaller grid and is resampled, whatever `width` and `len` are), every other kind is a mesh sheet with the descriptor `material`; `skirt_panel` and `ribbon` get more columns with more pins (2 to 8). `len` in metres, `width` [top, bottom].
* Weapon `cloth[].pins`: weapon space (the mesh origin is the palm), `bone` is empty. A single pin is a tassel.
* Weapon trail points: `tips.base` and `tips.tip` in weapon space. Held weapon: right hand unless `kind` is `bow` or the stance is `bow` (left hand). `dual: true`: the second weapon is `<id>_l` (or the same mesh mirrored in X when the file is missing).
* A hero without `assets/heroes/<id>.bin` draws as the legacy hero mesh tinted with `palette` (main: robe, sleeves; accent: sash and cord; metal: plates; trim: gold). A weapon without a mesh is the legacy sword, except in the `fist` stance.
* Sockets: header `sockets` = `{name: {"pos": [x,y,z], "bone": "...", "dir": [x,y,z]}}`; `head.socket_unit` (default 1.0) scales `pos` into metres when the factory writes them unscaled. Cloth pins are scaled by `body.scale`, `len` and `width` by `body.height / 1.87`.
* Back-carried weapon: hero or weapon json `carry = {"socket": "back_mount", "modes": ["free", "win"], "anchor": "..."}`. In these modes the weapon sits on the socket (mesh origin on `pos`, mesh +Z along `dir`), in all other modes it is in the hand.
* Weapon `model.states` (`{"closed": 0.0, "open": 1.0}`, parasol): extra meshes `<weapon>_<state>`; the pose scalar `open` (0..1) picks the nearest state. `model.open` is the value of the base mesh.
* Preload: `FighterBody.prewarm(heroes, weapons)` (worker threads read and decode, no waiting) then `FighterBody.warm(parent, hero, weapon, tier)` (one throw-away body, free it after two drawn frames). Call both in prepare.

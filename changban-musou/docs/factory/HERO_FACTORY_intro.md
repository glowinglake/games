# Hero factory

Makes the skinned mesh of every hero (and soldier) from the `appearance` block of `data/heroes/<id>.json`: a real Rocketbox body (MIT) is dressed in fitted armor, cloth, hair and headgear
by ray casts against the body, so any body works. Output: `assets/heroes/<id>.bin/.json` (format: docs/factory/FORMAT.md) and unique skin textures in `assets/heroes/tex/`.
A build takes 5 to 15 seconds. Hero total size: 30k to 60k triangles.

## Build and look (always LOOK at the result, then iterate)
```
# 1. build (writes next/game/assets/heroes/<id>.*)
tools/slot.sh blender --background --factory-startup --python tools/blend/hero_factory.py -- <id> [--fast] [--app-json '{...}']
# 2. look: turntable and portrait card, quick catalog of any meshes, move sheets with the real weapon
tools/slot.sh blender --background --factory-startup --python tools/preview/hero_card.py -- <id>          # card, icon, shots/heroes/<id>_turn.jpg
tools/slot.sh blender --background --factory-startup --python tools/preview/catalog.py -- /tmp/c.jpg --view three_quarter a=next/game/assets/heroes/<id> b=...
tools/slot.sh blender --background --factory-startup --python tools/preview/pose_sheet.py -- <id> L1 H3 MU
# 3. try one slot style on a standard body (all styles of the slot, or your own variants)
tools/blend/slot_sheet.sh <slot> [--body Male_Adult_09] [--view head|three_quarter|torso|back] [--variants v.json]
# 4. remove scratch builds (ids starting zz_ or t_)
tools/blend/clean_tmp.sh
```
`--fast` bakes ambient occlusion with 8 instead of 48 samples (final builds must not use it).

## The appearance block
```json
"appearance": {
  "body": "Male_Adult_09",                       // avatar, or {"avatar": "...", "bulk": 1.1, "belly": 0.3, "sleeves": "cloth|bare", "trousers": "cloth|bare", "boots": "boot|bare"}
  "face": {"expression": "stern", "skin": "ruddy", "shape_keys": {"AU_04_BrowLowerer": 0.5}},
  "hair": {"style": "avatar", "color": "#2a2420"},
  "beard": {"style": "...", "color": "#..."},
  "headgear": {"style": "band_topknot", "band": "#1c3f7a"},          // alias: helmet
  "torso": {"style": "scale_cuirass", "color": "#c9d2de", "trim": "#c8923a", "cord": "#1c3f7a"},
  "skirt": {"style": "tassets", "length": 0.42},
  "shoulders": {"style": "lames"}, "arms": {"style": "bracers"}, "legs": {"style": "greaves"},
  "cloak": {"style": "cape", "color": "#e8e8e4", "lining": "#1c3f7a"},
  "extras": [{"style": "sash_tails"}],
  "hands": {"r": "grip", "l": "relaxed"},                                   // default from the stance
  "materials": {"torso": {"tint": "#aa2222", "metal": 0.6, "rough": 0.5, "tex": "lamellar_rhino_red"}}
}
```
* Every slot value is a string (the style), a dict with `style` (alias `type`), or `false` to leave the slot out. A slot you leave out gets the default of the Zhao Yun preset (`tools/blend/factory/presets.py`), so write `false` for a bare slot.
* Colors are `"#rrggbb"` or a key of the hero's `palette` (`main accent metal trim`). Options that a style does not know are ignored (a warning is printed for unknown STYLES, the slot default is built instead).
* `materials` overrides per slot name (`torso`, `cloak`, ...) or per surface name (`torso_plate`): `tint`, `metal`, `rough`, `tex` (a texture set of docs/factory/TEXTURES.md).
* The hero's `height` (hero json, 1.0 = 1.82 m) scales the whole figure; the avatar only decides the face, hands and proportions. Female heroes: use a Female_ avatar.
* Hand shapes baked into the mesh: `grip` `relaxed` `fist` `open` `pinch` `claw`. By stance: one = grip/relaxed, two and dual = grip/grip, bow = pinch (right) + grip (left), fist = fist/fist, fan = grip/open.
* Cloth that the game simulates (cape, ribbons, sash tails, tassels) is written to the header (`cloth`), pinned to rest-pose points.
* Bodies: docs/factory/img/bodies_*.jpg (name under each figure). The bare-body catalog is also `tools/blend/bodies_sheet.py`.

## Weapons
`docs/factory/WEAPONS.md` (separate factory, `tools/blend/weapon_factory.py`). Textures and materials: `docs/factory/TEXTURES.md`.

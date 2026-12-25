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


# Slots and styles
Order of building: body, face, hair, beard, legs, torso, skirt, shoulders, arms, cloak, headgear, extras.


## body

| style | what | options |
|---|---|---|
| `default` (default) | Rocketbox body: sleeves, trousers, boots, hands and face from the avatar. |  |

## face

Picture sheet: `docs/factory/img/slot_face.jpg`

# face slot (`appearance.face`)

Source: `slots/face.py` (structure, expressions, skin maps), `slots/face_paint.py` (texture painters, eye patch geometry).
Every word below may be written free-form (`"jaw": "heavy_square"`, `"eyes": "long_narrow_upturned"`): the text is split at `_`, space and `-` and every known word counts, unknown words are ignored.

## Expression (facial shape keys, baked into the mesh)
`calm stern rage smile pain haughty sneer grin smirk sad surprised bored determined worried` (aliases: wide_grin, half_smile, cold_half_smile, playful_half_smile, stern_no_smile, calm_sickly ...). `shape_keys: {"AU_04_BrowLowerer": 0.6}` adds any of the 176 Rocketbox keys.

## Structure (procedural head deformation, baked before the body is read)
| key | words |
|---|---|
| `shape` | oval round square long oblong narrow heart gaunt lean broad heavy melon seed leopard |
| `jaw` (`chin`) | square heavy strong firm angular narrow sharp pointed jowls weak wide |
| `eyes` | narrow wide large big round small shrewd upturned phoenix sharp almond deep(set) droopy downturned hooded half(lidded) heavy(lidded) |
| `nose` | big small hawk hooked aquiline broken flat straight thin high strong |
| `mouth` | small wide full thin grin |
| `cheeks` (`cheekbones`) | gaunt hollow high sharp full round chubby |
| `ears` | big large huge small |
| `age` | 20..80: above 45 hollows the cheeks and widens the jaw, and drives the wrinkle painter |
Direct control: `struct: {"width": .05, "length": .04, "jaw_w": .1, "chin_len": .004, "chin_fwd": .004, "hollow": .5, "brow": .003, "eye_size": .15, "eye_tilt": .005, "nose_size": .2, "nose_hump": .005, "nose_width": .1, "nose_flat": .5, "mouth_w": .1, "lips": .002, "ear_size": .2, "ear_out": .01, "forehead": .003}`.

## Skin
`skin`: a word (`fair pale tan ruddy dark bronze red sallow honey olive ash weathered_brown sunburnt sun_bronzed ruddy_tan ruddy_greasy ...`) or `'#rrggbb'` = the TARGET average skin colour of the face. The texture of any avatar is rescaled per channel to reach it, so dark, red, pale and bronze skins look the same on every avatar. Eyeballs and teeth keep their colour, lips keep 65 % of theirs. `skin_k` 0..1 weakens the tone. The tone is baked into the texture (the material tint stays white).
`pallor` 0..1, `powder` 0..1 (white face), `flush` 0..1 (rosy cheeks; `cheeks: rosy` too), `weathered` true|0..1 (sun mottling, creases), `wrinkles` 0..1, `age`.

## Painting
| option | example |
|---|---|
| `brows` words: thick thin heavy bushy upswept up straight arched silkworm none; `brow_color`, `brow_len` | `"brows": "silkworm_thick", "brow_color": "#0a0806"` |
| `eye_color` hex, `pupil: "gold_ring"` | `"eye_color": "#3f8a4a"` |
| makeup (top level or inside `makeup`): `eye_shadow`, `eyeliner`, `kohl`, `eye_corner_line`, `lips`, `rouge` | `"makeup": {"eye_corner_line": "#b32030"}` |
| `scar` / `scars`: `{at, kind: slash\|claw\|burn, length, angle, color, from: "eye_patch"}` | `{"at": "left_brow", "length": 0.04, "angle": 80}` |
| `war_paint`: `{style: stripes\|nose_stripe\|bars\|dots\|king\|half\|ring, color, stripes}` | `{"style": "stripes nose_stripe dots", "color": "#a8261f"}` |
| `marks` list / `mark` / `brow_mark`: `{type: mole\|blossom\|snowflake\|glyph\|smudge\|teardrop\|stripe, at, size, color, ground}` | `{"type": "snowflake", "at": "under_left_eye", "color": "#7fe3ff", "size": 0.012}` |
| `mole`, `freckles` 0..1, `tattoo` | |
| `eye_patch`: `{side: left\|right, color, cord}` (geometry: patch + cord around the head) | |
| bald / shaved scalp | automatic from `hair: none` or `shaved_braids` (painted hair on the scalp is replaced by skin); stubble from `beard: stubble` |
`at` places: forehead brow left_brow right_brow temple cheek(_l/_r, left_cheek) under_left_eye jaw left_jaw chin nose lip neck.


| style | what | options |
|---|---|---|
| `default` (default) | Skin maps of the chosen Rocketbox avatar with structure, tone, expression and painting (see the module docstring). | `expression`: calm stern rage smile pain haughty sneer grin smirk sad surprised bored determined worried<br>`shape`: oval round square long narrow heart gaunt lean broad heavy<br>`jaw`: square heavy strong angular narrow sharp pointed jowls weak<br>`eyes`: narrow wide large small upturned phoenix deep_set hooded<br>`brows`: thick thin upswept straight arched<br>`nose`: big small hawk broken flat<br>`mouth`: small wide full thin<br>`cheeks`: gaunt full<br>`ears`: big<br>`age`: 20..80<br>`skin`: word or #hex target colour<br>`weathered`: bool|0..1<br>`scar`: {at, kind, color}<br>`war_paint`: {style, color}<br>`marks`: [{type, at, color, size}]<br>`eye_color`: hex<br>`eye_patch`: {side, color, cord}<br>`makeup`: {...} |

## hair

Picture sheet: `docs/factory/img/slot_hair.jpg`

Picture sheet: `docs/factory/img/slot_hair_back.jpg`

Picture sheet: `docs/factory/img/slot_hair_q.jpg`

# hair slot (`appearance.hair`)

Source: `tools/blend/factory/slots/hair.py` (avatar, none, COVERS table), `hair_styles.py` (all geometry styles), `headlib.py` (shared helpers), `head_alias.py` (free words).
Hair is solid geometry (no alpha cards): a scalp shell fitted to the head by rays from the skull centre plus knots, buns and locks. Locks are integrated under gravity and pushed out of the body, skinned head -> neck -> chest -> spine, so they follow the body. Strand maps: `hair_straight`, `hair_wavy`, `hair_coarse_white` (chosen by colour), `hair_braided`, `beard_curly`.

## Styles
| style | what | main options |
|---|---|---|
| `avatar` | the avatar's own cards (old default) | color |
| `none` | bald (the face painter paints the scalp skin) | |
| `crop` | tight short crop | color, grey, hairline |
| `bristle` | very short stiff veteran crop | color, grey |
| `topknot` | shell + knot on the crown | knot_h, knot_r, wrap, crown, pin, tail, loose, ribbon |
| `ponytail` | tied at the back, pos high/mid/low | length, cord, flame_tips, locks, side_locks |
| `long_loose` | long hair down the back with face-framing locks | length, topknot, crown, spread, locks, side_locks |
| `braids` | count 1 (back), 2 (over the chest), 3 | length, ties, front |
| `twin_buns` | two round buns, pos high/mid/low | bun_r, pin, ribbon, fall, flowers |
| `court_bun` | tall chignon with sticks, flowers, comb, beads, droop | side, pin, pin_count, flowers, comb, beads, fall |
| `low_bun` | fallen-horse bun at the nape or side | side, fall, pin, flowers |
| `snake_bun` | spiral coil bun + loose fall | turns, fall, pin |
| `mane` | wild barbarian mane + big knot | curl, wild, knot, length |
| `shaved_braids` | shaved sides, braids behind the ears (Xiongnu, Qiang) | count, length, ties, knot |
| `messy_knot` | high messy knot, loose wisps, wrap band | band, locks |
| `side_swept` | hairline sloping over one side | side, length |
| `bangs` | fringe + bob / long hair | fringe, length |
| `hair_sticks` | knot with crossed hair sticks (scholar, Daoist) | pin, count |

## Common options
`color` (hex, palette key or word), `grey` 0..1, `sheen` hex, `volume` 0.5..2, `hairline` normal|low|high|top|back|tight, `length` (word: nape shoulder chest mid_back waist hip, or 0..1 = nape..hip), `texture` straight|wavy|white|curly, `seed`.
Ornaments: `pin`/`pins` (hex or gold, silver, bronze, jade), `pin_count`, `ribbon`/`ties`/`cord` (cloth ribbon with cloth sim), `wrap`, `crown` (gold guan), `flowers`, `comb`, `beads`.

## Headgear contract
* `hair.COVERS` (plain dict): headgear style -> `'none'` (bare or band only), `'cap'` (cloth cap over the hair: thin shell), `'full'` (closed helmet: no scalp shell, only the hair that hangs out below). The headgear agent adds entries. `hair.OWNS_KNOT` (set): headgear styles that build their own topknot (`band_topknot`): the hair builds no knot then.
* Options `headgear_covers` ('full'|'cap'|'none') and `under_headgear: true` override the table.
* Hair reads `appearance.headgear` / `helmet` / `head` / `hat`. If none is written the Zhao Yun default headgear is built later: write `headgear` explicitly.
* Shared values for headgear and cloaks: `c.shared['hair_top']` (hair thickness above the scalp, m), `['hair_knot']` (z of the top of the knot or bun, or None), `['hair_tail']` (lowest hair z), `['hair_back']` (max y behind the head), `['hair_covered']`.

## Free words
Any style name is resolved by tokens (`head_alias.py`): `twin_chest_braids`, `fallen_horse_bun`, `topknot_crown_long_loose`, `curly_big_topknot_wild_to_shoulders`, `spirit_snake_bun`, `high_messy_knot`, `cropped_short_topknot`, `topknot_long_tail`, `topknot_high_scholar`, `twin_buns_high`, `long_loose_mid_back` ... The options written beside the style win over the defaults derived from the words.


| style | what | options |
|---|---|---|
| `avatar` (default) | The avatar's own hair cards, recolored. | `color`: tint hex |
| `none` | No hair (bald, or covered by headgear). |  |
| `crop` | Short cropped hair: a tight scalp shell, hairline normal (soldier, scholar under a cap, helmet-friendly). | `color`: hex<br>`grey`: 0..1<br>`volume`: 0.5..2<br>`hairline`: normal|low|high|top|back|tight |
| `bristle` | Very short stiff bristle crop for veterans (cap only, thin, strand map coarse). | `color`: hex<br>`grey`: 0..1 |
| `topknot` | Scalp shell with a topknot on the crown: options knot_h, knot_r, tilt, wrap (band colour), crown (gold guan cup), pin, tail (length of a loose tail down the back), loose (stiff loose strands). | `color`: hex<br>`knot_h`: m<br>`knot_r`: m<br>`wrap`: hex<br>`crown`: bool|hex<br>`pin`: hex|gold|silver<br>`tail`: 0..1 or word<br>`loose`: count of stiff strands<br>`ribbon`: hex<br>`grey`: 0..1 |
| `ponytail` | Ponytail tied at the back (pos: high | mid | low), falls to `length`; options cord, flame_tips (jagged tips), side_locks count. | `color`: hex<br>`pos`: high|mid|low<br>`length`: 0..1 or word<br>`cord`: hex<br>`flame_tips`: bool<br>`side_locks`: 0..3<br>`wrap`: hex<br>`locks`: strand count |
| `long_loose` | Long loose hair to the back (length), centre or side parting, two side locks in front of the ears; grey/white colours switch the strand map. | `color`: hex<br>`grey`: 0..1<br>`length`: 0..1 or word (default mid_back)<br>`side_locks`: count<br>`volume`: 0.5..2<br>`hairline`: normal|low|high<br>`topknot`: bool (small knot on the crown)<br>`crown`: bool|hex<br>`pin`: hex<br>`spread`: 0..1 sideways flare |
| `braids` | Scalp shell and braids: `count` 1 (down the back), 2 (twin braids over the chest, steppe style) or 3; options ties (colour of the cord), length, beads. | `color`: hex<br>`count`: 1|2|3<br>`length`: 0..1 or word<br>`ties`: hex<br>`pin`: hex<br>`front`: bool braids hang in front (default for count 2) |
| `twin_buns` | Two high round buns on the sides of the crown (height `high`/`mid`/`low`), pins and ribbons, side locks and an optional loose fall to the back. | `color`: hex<br>`bun_r`: m<br>`pos`: high|mid|low<br>`pin`: hex<br>`ribbon`: hex<br>`side_locks`: bool<br>`fall`: 0..1 or word loose hair behind (default none)<br>`flowers`: hex |
| `court_bun` | Elaborate court hair: a tall chignon on the crown (swept to the `side` if set), hair sticks, flowers, a comb, ribbons, drooping side strands and an optional fall of loose hair. | `color`: hex<br>`side`: none|left|right<br>`pin`: hex (hair sticks)<br>`pin_count`: 1..4<br>`flowers`: hex<br>`comb`: hex<br>`ribbon`: hex<br>`fall`: 0..1 or word<br>`bun_r`: m<br>`droop`: bool (default true)<br>`beads`: hex |
| `low_bun` | Low fallen-horse bun at the nape or to one `side`, the rest of the hair falls down the back to `fall`; hair sticks and ribbon optional. | `color`: hex<br>`side`: left|right|none<br>`fall`: 0..1 or word<br>`pin`: hex<br>`ribbon`: hex<br>`flowers`: hex<br>`bun_r`: m |
| `snake_bun` | Spirit-snake bun: a high spiral coil on the crown (three turns) and the rest loose to `fall` (waist); optional pins, flowers. | `color`: hex<br>`fall`: 0..1 or word<br>`pin`: hex<br>`flowers`: hex<br>`turns`: 2..4 |
| `mane` | Wild mane (barbarians): thick scalp shell, a big knot on top and heavy curly locks falling to the shoulders in all directions; `curl` 0..1, `knot` bool. | `color`: hex<br>`length`: 0..1 or word (default shoulder)<br>`curl`: 0..1<br>`knot`: bool (default true)<br>`crown`: bool|hex<br>`wild`: 0..1 stray locks<br>`grey`: 0..1 |
| `shaved_braids` | Steppe / Qiang style: shaved sides, a hair patch on the top, two or three braids behind the ears and a short forelock; options count, length, ties, beads. | `color`: hex<br>`count`: 2|3<br>`length`: 0..1 or word<br>`ties`: hex<br>`forelock`: bool<br>`knot`: bool small knot |
| `messy_knot` | High messy knot with several loose strands and a wrap band (pirates, brawlers); options locks (count of loose strands), band, wrap. | `color`: hex<br>`locks`: count<br>`band`: hex (cloth band under the knot)<br>`wrap`: hex<br>`grey`: 0..1 |
| `side_swept` | Side-swept hair: the hairline slopes down over one side of the forehead (`side` left|right) and hair falls to the nape or to `length`. | `color`: hex<br>`side`: left|right<br>`length`: 0..1 or word<br>`grey`: 0..1 |
| `bangs` | Straight fringe over the forehead and loose hair to `length` (bob: chin length, long: to the back) with two side locks; `bob` bool. | `color`: hex<br>`length`: 0..1 or word<br>`fringe`: m height of the fringe (0.03..0.06) |
| `hair_sticks` | Bare scalp shell with two or three crossed hair sticks (scholar / Daoist style): options pin (colour), count. | `color`: hex<br>`pin`: hex<br>`count`: 2|3 |

## beard

Picture sheet: `docs/factory/img/slot_beard.jpg`

# beard slot (`appearance.beard`)

Source: `slots/beard.py`, helpers in `headlib.py`, free words in `head_alias.py`. Beards are geometry: a shell fitted to the jaw by rays from the mouth, a hanging sheet in front of neck and chest (two layers, tapering) and moustaches as flattened tubes on the lip. Hanging parts are skinned head -> neck -> chest. Strand maps `beard_straight`, `beard_curly`, `hair_coarse_white` (by colour).

| style | what | options |
|---|---|---|
| `none` | clean shaven | |
| `stubble` | texture only: the face painter darkens the jaw | color, density, moustache |
| `trimmed` | neat short full beard | length, texture, moustache |
| `short_bristle` | coarse stiff bristle at the jaw line | thick, grey |
| `full_square` | full beard cut square at `length` (default 0.22 m below the chin) | length, width, tip |
| `long_flowing` | one silky mass to belt / waist (Guan Yu) | length, width, tip |
| `forked` | full beard with a fork at the tip | split, length |
| `tiger` | wide stiff whiskers that flare sideways | flare, thick, length |
| `goatee` | chin tuft | length, width |
| `thin_goatee` | long thin sage's goatee | length, width |
| `three_tufts` | three separate locks, middle longest | length, spacing |
| `braided` | 1..3 braids with ties | count, ties, length |
| `patchy_old` | sparse tufts, grey | density |
| `sideburns` | mutton chops | length |
| `chin_strap` | thin line along the jaw | |
| `moustache` | moustache only: `kind` thin thick drooping upturned fu_manchu handlebar pencil bushy | kind |

Every style accepts `moustache` (kind above or `none`), `mcolor`, `color`, `grey` 0..1, `texture`, `thick`, `length` (metres below the chin, or chest / mid_chest / belt / waist / collar).
Shared: `c.shared['beard_tail']` (lowest z), `['beard_front']` (most forward y of the hanging part) for armor and cloak slots.
Free words work (`thin_moustache_chin_tuft`, `full_square_mid_chest`, `short_coarse_bristle`, `stubble_moustache`, `short_thick_curly_jaw`, `fine_trimmed` ...).


| style | what | options |
|---|---|---|
| `none` | Clean shaven. |  |
| `stubble` | Stubble: no geometry, the face painter darkens the jaw in the head texture (colour, density, stubble 0..1); optional moustache geometry. | `color`: hex<br>`density`: 0.3..1<br>`moustache`: ... |
| `full_square` (default) | Full square-cut beard from sideburn to sideburn, hanging `length` below the chin (default 0.22), cut straight at the bottom; moustache optional. | `color`: hex<br>`length`: m or word<br>`width`: 0.7..1.4<br>`thick`: factor<br>`moustache`: thin|thick|drooping|...<br>`grey`: 0..1<br>`tip`: 0..1 (0 square) |
| `long_flowing` | Guan Yu beard: one silky mass to the belt or waist, rounded point; `wind` lifts the tail; moustache optional. | `color`: hex<br>`length`: m or word (default belt 0.42)<br>`width`: 0.7..1.4<br>`grey`: 0..1<br>`moustache`: ...<br>`tip`: 0..1 |
| `forked` | Full beard to mid chest with a fork at the tip (two points); option split 0..1. | `color`: hex<br>`length`: m or word<br>`split`: 0..1<br>`grey`: 0..1<br>`moustache`: ... |
| `tiger` | Tiger whiskers (Zhang Fei): wide stiff beard that flares sideways and out, to the collarbone; `flare` 0..1.5. | `color`: hex<br>`length`: m<br>`flare`: 0..1.5<br>`width`: factor<br>`moustache`: ...<br>`thick`: factor |
| `short_bristle` | Short coarse stiff bristle cut along the jaw line (veterans): shell 5 to 10 mm, tiny hanging part; texture curly when coarse. | `color`: hex<br>`grey`: 0..1<br>`length`: m (0..0.05)<br>`thick`: factor<br>`moustache`: ... |
| `trimmed` | Neat short trimmed full beard hugging the jaw (4 to 6 mm), cheek line high, optional length of 0.05. | `color`: hex<br>`grey`: 0..1<br>`length`: m<br>`moustache`: ...<br>`texture`: straight|curly |
| `goatee` | Chin tuft below the lower lip, hanging `length` (default 0.05), narrow; optional moustache: the classic goatee. | `color`: hex<br>`length`: m<br>`width`: 0.6..1.5<br>`moustache`: ...<br>`grey`: 0..1 |
| `thin_goatee` | Long thin sage's goatee (Zhang Jiao, Sima Yi): narrow chin beard hanging 0.12 to 0.45 m, pointed. | `color`: hex<br>`length`: m or word (default 0.3)<br>`moustache`: ...<br>`grey`: 0..1<br>`width`: factor |
| `three_tufts` | Three tufts (opera laosheng, Zhuge Liang): three separate silky locks from the chin, the middle longest; options length, moustache. | `color`: hex<br>`length`: m (default 0.2)<br>`moustache`: ...<br>`spacing`: m |
| `moustache` | Moustache only. `kind`: thin | thick | drooping | upturned | fu_manchu | handlebar | pencil | bushy (or o.moustache). | `color`: hex<br>`kind`: moustache shape<br>`grey`: 0..1 |
| `sideburns` | Sideburns / mutton chops from the ears down the cheeks to the jaw corner; option length (how far toward the chin, 0.3..1), moustache optional. | `color`: hex<br>`length`: 0..1 (default 0.55)<br>`width`: factor<br>`moustache`: ...<br>`grey`: 0..1 |
| `patchy_old` | Sparse patchy old man's beard: short irregular tufts on the chin and jaw, grey by default; options density 0..1. | `color`: hex<br>`grey`: 0..1<br>`density`: 0.3..1<br>`moustache`: thin|... |
| `braided` | Beard braided into `count` (1..3) braids that hang from the chin; option ties (cord colour), length, beads. | `color`: hex<br>`count`: 1..3<br>`length`: m<br>`ties`: hex<br>`moustache`: ... |
| `chin_strap` | Thin line of beard along the jaw (chin strap), 8 mm wide; option moustache. | `color`: hex<br>`grey`: 0..1<br>`moustache`: ... |

## legs

# legs styles

`boots` accepts a kind word (soft riding tall knee fur upturned hawk iron rope platform steel_edged) or a dict {type, color, toe_cap, ankle_bells, fur, height, thick, sole}.  `greaves`, `knee`, `cuisses`, `wraps` and trouser `fit` work in the composite styles.  Bare feet: `legs.feet: bare` or style `barefoot`; bare legs: style `bare_legs`.

| style | what | options | module |
|---|---|---|---|
| `greaves` (default) | Steel greaves with gold edges and knee caps (Zhao Yun). | `color`: hex<br>`trim`: hex<br>`knee_caps`: bool<br>`boot`: hex | legs |
| `soldier_greaves` | Lamellar shin guards over leather boots (soldiers). | `color`: hex<br>`boot`: hex | legs |
| `boots` | Boots only (the avatar's trousers stay): kind soft|riding|tall|knee|fur|upturned|hawk|iron|rope|platform|steel_edged, optional toe cap, ankle bells, fur cuff, sole. | `boots`: kind word or dict {type,color,toe_cap,ankle_bells,fur,height,thick,sole}<br>`boot`: colour hex<br>`toe_cap`: hex or iron<br>`ankle_bells`: bool<br>`fur`: hex cuff<br>`sole`: plain|steel|platform|thick<br>`side`: both|left|right | limbs_legs |
| `boots_tall` | Tall black official boots to the knee (add greaves or knee caps by option). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `boots_riding` | Riding boots with a turned leather top. | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `boots_soft` | Soft shoes: cloth or leather, embroidered toe cap; kind platform = court shoes with a thick sole, cloth_shoes = flat cloth shoes. | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `boots_fur` | Felt boots with a thick fur cuff (and optional steel-edged sole: sole: steel). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `boots_upturned` | Boots with an upturned toe (black official) or hawk-beak toe (boots: hawk). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `boots_heavy` | Heavy iron-toed boots with a thick sole and optional bronze ankle bells (ankle_bells: true). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `armored_legs` | Armored legs: shin greaves, optional knee caps (beast|round|plain), cuisses (thigh plates), boots and trousers fit in one block. | `greaves`: metal word or hex<br>`knee`: beast|round|plain<br>`cuisses`: bool<br>`boots`: kind word or dict<br>`fit`: fitted|baggy|wide|tucked|rolled<br>`color`: plate hex<br>`trim`: hex<br>`side`: both|left|right | limbs_legs |
| `wraps` | Leg wraps: puttees (cloth), rope, leather calf wraps spiralling from knee to ankle over any boots; optional shin plates. | `wraps`: puttee|rope|leather|white<br>`wrap_color`: hex<br>`turns`: count (12)<br>`boots`: kind word<br>`shin_plates`: hex or metal<br>`side`: both|left|right | limbs_legs |
| `wide_trousers` | Trouser shapes over the avatar's legs: baggy, wide (bell), tucked into boots (blousing) or rolled at the knee, with boots. | `fit`: baggy|wide|tucked|rolled<br>`trousers`: colour hex<br>`boots`: kind word or dict<br>`side`: both|left|right | limbs_legs |
| `sandals` | Sandals: straw or leather soles with cross straps over bare feet, optional wrapped ankles (wrapped: true). | `material`: straw|leather<br>`color`: hex<br>`wrapped`: bool<br>`side`: both|left|right | limbs_legs |
| `thigh_high` | Thigh-high stockings (fitted silk/cotton tubes over thigh and shin) with a lace/band top and optional boots or shoes. | `color`: stocking hex<br>`band`: top band hex<br>`boots`: kind word or dict<br>`side`: both|left|right | limbs_legs |
| `bare_legs` | Bare legs (the body slot drops the trousers): for barbarians with loincloths or shorts; add wraps, greaves, knee caps or boots by option. | `boots`: kind word or dict (default: bare feet)<br>`wraps`: kind<br>`greaves`: hex or metal<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `cuisses` | Thigh armor: cuisse plates over the thigh with gold bands, shin greaves and boots. | `color`: plate hex<br>`trim`: hex<br>`greaves`: metal<br>`boots`: kind<br>`knee`: beast|round|plain<br>`side`: both|left|right | limbs_legs |
| `knee_guards` | Knee caps only: beast head (tiger), round dome or plain cap over the avatar's legs and boots. | `knee`: beast|round|plain (round)<br>`knee_color`: hex<br>`trim`: hex<br>`side`: both|left|right | limbs_legs |
| `women_soft_shoes` | Flat cloth shoes with a turned-up toe and a thin sole; trousers show above. | `boot`: shoe hex<br>`toe_cap`: hex<br>`sole`: hex<br>`color`: trousers hex | female_shoes |
| `women_soft_boots` | Soft ankle to mid-calf boots with a flat sole, toe cap and a silk cuff. | `boot`: hex<br>`toe_cap`: hex<br>`height`: 0.2..0.7<br>`cuff`: hex<br>`color`: trousers hex | female_shoes |
| `women_felt_boots` | Thick felt boots to the knee with a fur cuff and a turned toe. | `boot`: felt hex<br>`fur_cuff`: hex<br>`height`: 0.4..0.9<br>`color`: trousers hex | female_shoes |
| `women_fur_boots` | Fur cuffed winter boots with a steel edged sole. | `boot`: hex<br>`fur`: hex<br>`sole`: hex | female_shoes |
| `women_riding_boots` | Knee high leather riding boots with a flat sole. | `boot`: hex<br>`toe_cap`: hex<br>`height`: 0.5..1.0 | female_shoes |

## Aliases (words the hero authors used; built as the style with these default options)

| word | style | defaults |
|---|---|---|
| `baggy` | `wide_trousers` |  |
| `barefoot` | `bare_legs` |  |
| `beast_knees` | `knee_guards` | knee=beast |
| `cloth_shoes` | `boots_soft` | boots=cloth_shoes |
| `court_shoes` | `boots_soft` | boots=platform |
| `felt_boots` | `boots_fur` |  |
| `fur_cuffed` | `boots_fur` |  |
| `hawk_beak` | `boots_upturned` | boots=hawk |
| `iron_boots` | `boots_heavy` |  |
| `knee_caps` | `knee_guards` |  |
| `leather_sandals` | `sandals` | material=leather |
| `leg_wraps` | `wraps` |  |
| `official_boots` | `boots_tall` |  |
| `platform_shoes` | `boots_soft` | boots=platform |
| `puttees` | `wraps` |  |
| `riding_boots` | `boots_riding` |  |
| `riding_trousers` | `boots_tall` |  |
| `rope_wrapped` | `wraps` | wraps=rope |
| `soft_boots` | `boots_soft` | boots=soft |
| `soft_shoes` | `boots_soft` |  |
| `stockings` | `thigh_high` |  |
| `straw_sandals` | `sandals` |  |
| `tall_boots` | `boots_tall` |  |
| `thigh_armor` | `cuisses` |  |
| `upturned_toes` | `boots_upturned` |  |
| `women_ankle_boots` | `women_soft_boots` | height=0.22 |

## Requests of the hero authors and the style that builds them

| hero (brief) | wish | built as |
|---|---|---|
| cao_cao, guan_yu | black boots with upturned toes | `boots_upturned` |
| meng_huo | leather calf wraps, green hawk-beak upturned boots | `wraps` + hawk boots (`boots_upturned`) |
| zhang_jiao | cloth shoes | `boots_soft` cloth_shoes |
| da_qiao, zhen_ji | soft embroidered shoes / boots with toe caps | `boots_soft` |
| xiao_qiao, cai_wenji | fur-cuffed boots, steel-edged sole / felt boots | `boots_fur` |
| gan_ning | baggy trousers rolled at the knee, iron-toed boots with bronze ankle bells | `wide_trousers` fit rolled + boots iron ankle_bells |
| huang_gai | rope-wrapped heavy boots, shin plates | `wraps` rope + shin_plates |
| lu_xun | white-wrapped shins, soft boots | `wraps` puttee |
| dong_zhuo | heavy iron boots, iron greaves | `armored_legs` boots iron |
| sun_shangxiang | knee-high dark boots with gold toe caps | `boots_tall` |
| sun_quan, ma_chao | riding greaves, soft/white boots | `armored_legs` / `boots_riding` |
| zhang_fei | iron-plated shins, tiger-head boots | `armored_legs` knee beast |
| xu_chu | wrapped leggings with iron shin guards | `wraps` + shin_plates |
| (barbarians) | bare legs, straw sandals | `bare_legs`, `sandals` |
| (women) | thigh-high stockings | `thigh_high` |
| (knights) | thigh plates and beast knee caps | `cuisses`, `knee_guards` |

Sheet: `docs/factory/img/slot_legs.jpg`  (`tools/blend/slot_sheet.sh legs --view torso --cols 6`)


| style | what | options |
|---|---|---|
| `greaves` (default) | Steel greaves with gold edges and knee caps (Zhao Yun). | `color`: hex<br>`trim`: hex<br>`knee_caps`: bool<br>`boot`: hex |
| `soldier_greaves` | Lamellar shin guards over leather boots (soldiers). | `color`: hex<br>`boot`: hex |
| `boots` | Boots only (the avatar's trousers stay): kind soft|riding|tall|knee|fur|upturned|hawk|iron|rope|platform|steel_edged, optional toe cap, ankle bells, fur cuff, sole. | `boots`: kind word or dict {type,color,toe_cap,ankle_bells,fur,height,thick,sole}<br>`boot`: colour hex<br>`toe_cap`: hex or iron<br>`ankle_bells`: bool<br>`fur`: hex cuff<br>`sole`: plain|steel|platform|thick<br>`side`: both|left|right |
| `boots_tall`<br>also: `official_boots`, `tall_boots`, `riding_trousers` | Tall black official boots to the knee (add greaves or knee caps by option). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `boots_riding`<br>also: `riding_boots` | Riding boots with a turned leather top. | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `boots_soft`<br>also: `soft_shoes`, `soft_boots`, `cloth_shoes`, `court_shoes`, `platform_shoes` | Soft shoes: cloth or leather, embroidered toe cap; kind platform = court shoes with a thick sole, cloth_shoes = flat cloth shoes. | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `boots_fur`<br>also: `felt_boots`, `fur_cuffed` | Felt boots with a thick fur cuff (and optional steel-edged sole: sole: steel). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `boots_upturned`<br>also: `hawk_beak`, `upturned_toes` | Boots with an upturned toe (black official) or hawk-beak toe (boots: hawk). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `boots_heavy`<br>also: `iron_boots` | Heavy iron-toed boots with a thick sole and optional bronze ankle bells (ankle_bells: true). | `color/boot`: hex<br>`toe_cap`: hex or iron<br>`greaves`: metal word or hex (adds shin plates)<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `armored_legs` | Armored legs: shin greaves, optional knee caps (beast|round|plain), cuisses (thigh plates), boots and trousers fit in one block. | `greaves`: metal word or hex<br>`knee`: beast|round|plain<br>`cuisses`: bool<br>`boots`: kind word or dict<br>`fit`: fitted|baggy|wide|tucked|rolled<br>`color`: plate hex<br>`trim`: hex<br>`side`: both|left|right |
| `wraps`<br>also: `puttees`, `leg_wraps`, `rope_wrapped` | Leg wraps: puttees (cloth), rope, leather calf wraps spiralling from knee to ankle over any boots; optional shin plates. | `wraps`: puttee|rope|leather|white<br>`wrap_color`: hex<br>`turns`: count (12)<br>`boots`: kind word<br>`shin_plates`: hex or metal<br>`side`: both|left|right |
| `wide_trousers`<br>also: `baggy` | Trouser shapes over the avatar's legs: baggy, wide (bell), tucked into boots (blousing) or rolled at the knee, with boots. | `fit`: baggy|wide|tucked|rolled<br>`trousers`: colour hex<br>`boots`: kind word or dict<br>`side`: both|left|right |
| `sandals`<br>also: `straw_sandals`, `leather_sandals` | Sandals: straw or leather soles with cross straps over bare feet, optional wrapped ankles (wrapped: true). | `material`: straw|leather<br>`color`: hex<br>`wrapped`: bool<br>`side`: both|left|right |
| `thigh_high`<br>also: `stockings` | Thigh-high stockings (fitted silk/cotton tubes over thigh and shin) with a lace/band top and optional boots or shoes. | `color`: stocking hex<br>`band`: top band hex<br>`boots`: kind word or dict<br>`side`: both|left|right |
| `bare_legs`<br>also: `barefoot` | Bare legs (the body slot drops the trousers): for barbarians with loincloths or shorts; add wraps, greaves, knee caps or boots by option. | `boots`: kind word or dict (default: bare feet)<br>`wraps`: kind<br>`greaves`: hex or metal<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `cuisses`<br>also: `thigh_armor` | Thigh armor: cuisse plates over the thigh with gold bands, shin greaves and boots. | `color`: plate hex<br>`trim`: hex<br>`greaves`: metal<br>`boots`: kind<br>`knee`: beast|round|plain<br>`side`: both|left|right |
| `knee_guards`<br>also: `knee_caps`, `beast_knees` | Knee caps only: beast head (tiger), round dome or plain cap over the avatar's legs and boots. | `knee`: beast|round|plain (round)<br>`knee_color`: hex<br>`trim`: hex<br>`side`: both|left|right |
| `women_soft_shoes` | Flat cloth shoes with a turned-up toe and a thin sole; trousers show above. | `boot`: shoe hex<br>`toe_cap`: hex<br>`sole`: hex<br>`color`: trousers hex |
| `women_soft_boots`<br>also: `women_ankle_boots` | Soft ankle to mid-calf boots with a flat sole, toe cap and a silk cuff. | `boot`: hex<br>`toe_cap`: hex<br>`height`: 0.2..0.7<br>`cuff`: hex<br>`color`: trousers hex |
| `women_felt_boots` | Thick felt boots to the knee with a fur cuff and a turned toe. | `boot`: felt hex<br>`fur_cuff`: hex<br>`height`: 0.4..0.9<br>`color`: trousers hex |
| `women_fur_boots` | Fur cuffed winter boots with a steel edged sole. | `boot`: hex<br>`fur`: hex<br>`sole`: hex |
| `women_riding_boots` | Knee high leather riding boots with a flat sole. | `boot`: hex<br>`toe_cap`: hex<br>`height`: 0.5..1.0 |

## torso

Picture sheet: `docs/factory/img/slot_torso_armor_1.jpg`

Picture sheet: `docs/factory/img/slot_torso_armor_2.jpg`

Picture sheet: `docs/factory/img/slot_torso_cloth.jpg`

# Slot `torso` (owner: torso agent)

Everything between the neck and the belt: armor, robes, dresses, wraps, belts. Every style is fitted to the body by ray casts (`c.torso_point`, `c.Rt`), so male, female, bulky (`body.bulk`) and belly (`body.belly`) bodies work. Skinned with the nearest body vertices (`wfn`, KD tree copy of the skin weights).
Code: `tools/blend/factory/slots/torso.py` (2 original styles), `torso_kit.py` (shared builders, no styles), `torso_armor.py` (17 styles), `torso_cloth.py` (8 styles). Sheets: `docs/factory/img/slot_torso_*.jpg`.

```
tools/blend/slot_sheet.sh torso --view torso --cols 6 --body Male_Adult_09 [--variants v.json] [--out x.jpg]     # all styles with default options (preset zhao_yun around it)
# one variant = {"label": "...", "preset": "bare", "opts": {"style": "beast_belly", "beast": "lion"}}   ("bare" leaves skirt / shoulders out)
tools/blend/pose_check.sh me '{"torso": {"style": "beast_belly"}}' L1 H3 JH                                  # clipping in real poses
```

## Styles (27)

Options common to every style: `color` (plate / outer cloth), `trim` (gold edge), `cord` (lacing, accent), `belt` (sash colour), `under` (under-robe or inner layer), `collar` (collar cloth), `strap` (leather), `tex` (texture set override), `cross` (`left` = the wearer's left panel lies on top, historical; `right`), `neck_cloth` (bool).
Belts (armor styles): `belt_type` = `sash | leather | jade | rope | plate | none`; `buckle` = `round | plain | beast | tiger | lion | dragon | ox | none`; `hang` = list of `pouch gourd jade tassel bell` (tassels are cloth-sim entries). `robe_tex` = a preset name for the under robe (e.g. `brocade_dragon`); `mantle` = `tiger|bear|wolf|leopard` adds a fur mantle over the left shoulder to any armor (`mantle_side`, `mantle_head`).

| style | what | own options |
|---|---|---|
| `scale_cuirass` (default) | Fish-scale cuirass, round mirrors, cord harness, sash belt (Zhao Yun). | `mirrors buttons waist_cord` |
| `lamellar_cuirass` | Small-plate lamellar cuirass with leather belt (soldiers). | |
| `lamellar_heavy` | Large laced plates in stepped rows (silhouette: plate edges stand proud), straps. | `studs` (true = Big Dipper studs on the chest) |
| `mirror_plate` | Polished round or square mirror plates over breast and belly, cross straps. | `shape: round|square` |
| `brigandine` | Cloth-covered riveted panels, vertical seams, stud rows, flared peplum. | `peplum`, `studs` (colour) |
| `beast_belly` | Lacquer cuirass + gilt belly plate with a real beast-head boss (lathe domes, brows, eyes, fangs, mane / horns / whiskers) and chest heads. | `beast: tiger|lion|dragon|ox`, `chest_beast`, `relief` (beast_relief atlas under the boss), `finish` |
| `mirror_chest` | Cuirass with one big polished mirror on the chest, cross harness. | `size` (radius m), `finish` |
| `muscle_cuirass` | Sculpted pectoral plates, sternum groove, six abdominal plates, wide armholes, bare shoulders (Lu Bu). | `finish: lacquer_lines|bronze_hammered|steel_cloud` |
| `chainmail` | Hip-length mail shirt with short mail sleeves, flared hem. | `sleeves: short|none` |
| `banded_ribs` | Overlapping curved bands, two leather straps, rivet look (laminar). | |
| `leather_jerkin` | Studded leather, laced front; `open` widens the front to a bare-chest vest. | `open` (rad, 0.22 laced, 0.7 bare), `black` |
| `fur_pelt` | Pelt over both shoulders or one shoulder with the animal head on the chest. | `fur: bear|tiger|wolf|leopard|white`, `side: both|left|right`, `head`, `length` |
| `black_iron` | Big riveted plates with orange-gold trim lines (baked colours). | `finish: iron_orange|iron_gold|steel_cloud` |
| `red_lacquer` | Lacquer plate-and-lamellar with gold lace lines; any lacquer colour via `color`. | `finish: lacquer_plain|lacquer_lines` |
| `dragon_plate` | Gold dragon-scale breastplate, dragon boss, jewel studs, plate belt with lion buckle. | `beast` |
| `double_cuirass` | Brigandine coat under a lamellar vest, tasseled cross harness (Dian Wei). | `inner` (brigandine colour) |
| `half_armor` | Asymmetric: plate half on one side, cloth tunic on the other. | `side: left|right`, `finish` |
| `harness_bare` | Bare muscular torso (the avatar's skin), cross harness with iron ring, belt (strongman). | `rings`, `belt_type` |
| `bandolier` | Crossed straps with pouches or chain links over a tunic or bare chest. | `items: pouch|chain`, `tunic` |
| `scholar_robe` | Loose long robe, crossed collar left over right, 2 collar layers, side-knot sash. | `layers`, `pattern`, `thread` |
| `daoist_robe` | 3 collar layers, cloud brocade, wide sash, taiji disc or bronze mirror on the chest. | `emblem: taiji|mirror|none`, `pattern` |
| `court_robe` | Stiff round collar, big embroidered badge front and back, jade belt plaques. | `badge` (brocade name), `badge_color` |
| `layered_robes` | Open outer robe over two inner layers, flares at the hem; inner layers show at the chest. | `gap`, `inner`, `pattern` |
| `dress_bodice` | Fitted bodice (bust-fitting), neckline, pearl plate band, wide sash with bow. | `neckline: round|low|sweetheart|high|crossed`, `plates`, `bow: front|back|side|none` |
| `quilted_coat` | Diamond-quilted hip coat, crossed closing with frog buttons, stand collar or fur collar and hem. | `fur: sheepskin|white|grey|wolf`, `yoke`, `length` |
| `barbarian_wrap` | Bare chest, diagonal cloth wrap over one shoulder, sash, claw or bead necklace. | `necklace: claws|beads|none`, `side`, `wrap` |
| `peasant_tunic` | Plain hemp tunic, V neck, patches, ragged hem, rope belt (rebels, peasants). | `patches`, `tattered`, `color` |

Female styles by another module (`female_dress.py`, owner: female pass) share the slot: `dance_corselet silk_bodice padded_coat quilted_jacket court_dress scholar_hanfu archer_cuirass inventor_coat southern_queen`. Their names are not aliased here.

## Words of the hero authors (aliases; options of the author win)

`lamellar` / `lamellar_plate_cuirass` / `lamellar_vest` / `lamellar_breastplate` / `rattan_breastplate` / `studded_vest` / `half_cuirass` / `lacquer_breastplate_slim` / `cuirass` -> see `alias(...)` lines at the end of `torso_armor.py` (e.g. `studded_vest` = `leather_jerkin` open 0.7 black; `lamellar_plate_cuirass` = `beast_belly` tiger with relief; `rattan_breastplate` = `banded_ribs` bamboo weave + tiger mantle; `lamellar_breastplate` = `red_lacquer` with lion buckle).
Free-form option values are normalised by `torso_kit.norm`: `belt: {"buckle": "lion_face"}`, `belt_buckle: "tiger_head"`, `under: {"color": ...}`, `undershirt`, `under_jerkin`, `lining` (colour or `sheepskin`), `laces`, `rivets`, `robe: flowery_brocade` + `robe_color`, `necklace: {"type": "tiger_claws"}`, `plate: {"type": "bronze_mirror", "size": 0.09, "metal": ...}`; non-colour words (`crossed`, `closed_high`) are dropped. Ignored build words: `build waist width coverage cut collar_height`.

## Notes for hero authors

* Bare-chest styles (`harness_bare`, `barbarian_wrap`, `leather_jerkin open>=0.5`, `muscle_cuirass`, `fur_pelt`) draw the avatar's own torso skin (kept by the body slot in `c.shared["torso_faces"]`, `# fix(torso)` in `body.py`). Set `body.sleeves: "bare"` for bare arms; the cloth sleeve boundary at the shoulder is covered by the shoulders slot or a robe.
* Robes set the body sleeve colour to their own colour (`sleeves_match: false` to keep it). Wide sleeves are the arms slot.
* The shoulder lobe (`torso_kit.rs_fn`) lets robes, wraps and pelts wrap over the shoulder caps.

## Triangle budget (torso_* surfaces only)

After the trim (seg 60, edge tubes 6 sides), measured 03:14 on Male_Adult_09 (preset bare): brigandine 15.4k, beast_belly lion + relief + chest heads 17.2k, muscle_cuirass 14.9k, tiger_skin 6.0k, black_iron 16.0k, dragon_plate 17.1k, double_cuirass 16.4k, daoist_robe 8.9k, court_robe 12.2k, layered_robes 13.4k; Male_Adult_03 bulk 1.15 belly 0.4: beast_belly 15.3k, scholar_robe 8.2k, lamellar_heavy 12.4k; Female_Adult_05: dress_bodice 7.7k, red_lacquer 13.7k, scholar_robe 8.2k, layered_robes 13.4k, chainmail 11.7k, half_armor 13.1k.
Measured at 02:58 before the trim (so now 10 to 20 percent lower): scale_cuirass 13.8k, lamellar_cuirass 6.1k, lamellar_heavy 13.7k, mirror_plate 12.9k, mirror_chest 14.3k, chainmail 11.9k, banded_ribs 14.2k, leather_jerkin 13.3k / 10.2k (bare chest), red_lacquer 15.6k, harness_bare 4.5k, bandolier 7.8k, scholar_robe 12.1k, dress_bodice 8.6k, quilted_coat 11.7k, barbarian_wrap 4.8k, peasant_tunic 7.6k, half_armor 12.9k.
Still above the 15k budget: beast_belly (lion with relief and chest heads, tiger), dragon_plate, double_cuirass, black_iron. Lower `seg` / `nv` in the style function, or drop `hang`, `chest_beast`, `relief`, if a hero needs them lighter.

## Known limits (2026-12-23 night build)

* Collar bands of the robes (`under_robe` with `rad=rs`) still produce small spikes at the neck front in the sheets; the bodies look right from the front and three quarter views, the neck line needs a look per hero.
* Sashes and thin cloth look blotchy in `--fast` builds (8 AO samples); final builds use 48.
* Overhead and guard clipping were only checked as far as noted in the report of the torso agent; plates are skinned to chest / spine / pelvis, robes also to clavicle and upper arm near the shoulder.


| style | what | options |
|---|---|---|
| `scale_cuirass` (default)<br>also: `scale` | Fish-scale cuirass with straps, round mirrors, buttons, cord and a sash belt (the Zhao Yun look). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: accent hex<br>`mirrors`: bool<br>`buttons`: bool<br>`waist_cord`: bool |
| `lamellar_cuirass` | Laced lamellar cuirass with a leather belt and studs (the soldier look). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing hex |
| `lamellar_heavy`<br>also: `lamellar` | Heavy lamellar cuirass of large laced plates in stepped rows, shoulder straps, belt (officers). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool |
| `mirror_plate`<br>also: `mirror`, `mirror_armor` | Mirror armor (hujing jia): polished round or square plates laced with straps over breast and belly. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`shape`: round|square |
| `brigandine`<br>also: `brigandine_coat` | Brigandine: cloth-covered riveted plate panels with seams, stud rows and a flared peplum. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`peplum`: bool |
| `beast_belly`<br>also: `lamellar_plate_cuirass`, `beast_cuirass`, `belly_plate` | Lacquer cuirass with a gilt belly plate carrying a real beast-head boss (tiger, lion, dragon or ox) and optional chest heads. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`beast`: tiger|lion|dragon|ox<br>`chest_beast`: bool<br>`relief`: bool: flat relief atlas under the boss<br>`finish`: preset |
| `mirror_chest` | Cuirass with one big polished mirror on the chest, cross harness straps and a short belt (huxinjing). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`size`: mirror radius m |
| `muscle_cuirass`<br>also: `muscle` | Sculpted muscle cuirass: pectoral plates, sternum groove, six abdominal plates, wide armholes, bare shoulders (Lu Bu). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`finish`: bronze_hammered|steel_cloud|lacquer_plain|lacquer_lines |
| `chainmail`<br>also: `mail` | Knee-high-hip chainmail shirt with short mail sleeves, leather belt (mail hauberk). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`sleeves`: short|none |
| `banded_ribs`<br>also: `rattan_breastplate` | Laminar rib armor: overlapping curved steel bands joined by two leather straps, rivet rows, steel collar. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool |
| `leather_jerkin`<br>also: `lamellar_vest`, `studded_vest`, `jerkin`, `studded_leather` | Studded leather jerkin, laced at the front; `open` = half width (rad) of the open chest (bare-chest vest). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`open`: half gap angle rad (0.2 laced, 0.7 bare chest)<br>`studs`: stud colour |
| `fur_pelt`<br>also: `pelt`, `tiger_skin`, `bear_skin` | Fur pelt over the shoulders and chest (bear, tiger, wolf, leopard); side=left puts it on one shoulder with the head on the chest. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`fur`: bear|tiger|wolf|leopard|white<br>`side`: both|left|right<br>`head`: bool: animal head on the chest<br>`length`: m the pelt hangs below the neck (0.26) |
| `black_iron`<br>also: `iron`, `plate` | Black iron plate armor: big riveted plates with orange-gold trim lines (villain / officer). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`finish`: iron_orange|iron_gold|steel_cloud |
| `red_lacquer`<br>also: `lamellar_breastplate`, `lacquer_breastplate_slim`, `half_cuirass`, `cuirass`, `lacquer` | Red lacquer plate-and-lamellar armor with gold lace lines (also any lacquer colour). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`finish`: lacquer_plain|lacquer_lines |
| `dragon_plate`<br>also: `dragon_cuirass` | Ornate gold dragon-scale breastplate with a dragon-head boss, scale trim bands and jewel studs. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`beast`: dragon|lion|tiger|ox |
| `double_cuirass`<br>also: `double_armor`, `double_armour` | Double armor: brigandine coat under a lamellar vest with a tasseled cross harness (Dian Wei, officers). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`inner`: brigandine colour |
| `half_armor` | Asymmetric half armor: a lamellar plate half on one side (side=left|right), cloth tunic on the other, open at the flank. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`side`: left|right<br>`finish`: preset |
| `harness_bare`<br>also: `harness`, `strongman`, `bare` | Bare muscular torso with a leather cross harness, iron ring, belt and straps (strongman, wrestler). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`rings`: bool<br>`plates`: bool: studded chest straps |
| `bandolier` | Crossed bandolier straps with pouches / chain links over a tunic or bare chest (pirate, archer, engineer). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`items`: pouch|chain|studs<br>`tunic`: cloth hex or false |
| `scholar_robe`<br>also: `robe`, `scholar` | Scholar robe: loose long robe, collar crossed left over right with a second inner layer, wide sash, optional brocade (wide sleeves are the arms slot). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`layers`: 1-3 collar layers |
| `daoist_robe`<br>also: `robe_with_mirror_plate`, `daoist`, `taoist_robe` | Daoist robe: three collar layers, cloud brocade, wide sash, taiji disc or bronze mirror plate on the chest (emblem=taiji|mirror|none). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`emblem`: taiji|mirror|none<br>`layers`: 1-3 |
| `court_robe`<br>also: `officer_robe`, `official_robe` | Official court robe: stiff round collar, big square embroidered badge on chest and back, jade belt plaques. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`badge`: brocade preset name<br>`badge_color`: hex |
| `layered_robes`<br>also: `outer_robe`, `open_robe` | Open outer robe over two inner layers of different colours: the outer panels part at the front and flare; inner layers show at collar and chest. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`gap`: front opening 0.1..0.6 rad |
| `dress_bodice`<br>also: `bodice`, `dress`, `corselet` | Court-lady / dancer bodice: fitted to the bust and waist, neckline round|low|sweetheart|high, wide sash with a bow, optional pearl lacquer plates. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`neckline`: round|low|sweetheart|high|crossed<br>`plates`: bool<br>`collar_height`: high|normal<br>`bow`: front|back|side|none |
| `quilted_coat`<br>also: `padded_jacket`, `quilted`, `winter_coat` | Quilted padded jacket with high crossed collar, frog buttons, hip length with flare; fur=sheepskin|white|grey adds a fur collar and hem. | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`fur`: fur preset<br>`length`: hip|short<br>`quilt`: bool<br>`yoke`: hex |
| `barbarian_wrap`<br>also: `wrap` | Bare chest with a diagonal cloth wrap over one shoulder, wide sash and optional claw / bead necklace (south-western chieftain). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`necklace`: claws|beads|none<br>`side`: left|right<br>`wrap`: hex |
| `peasant_tunic`<br>also: `tunic`, `cloth_tunic`, `rebel_tunic` | Plain cloth tunic with a V neck, patches, hip length and a rope belt (peasants, Yellow Turban rebels; colour is free). | `color`: plate hex<br>`trim`: edge hex<br>`cord`: lacing / accent hex<br>`belt`: sash hex<br>`under`: under-robe hex<br>`collar`: neck cloth hex<br>`belt_type`: sash|leather|jade|rope|plate|none<br>`buckle`: round|plain|beast|tiger|lion|dragon|ox|none<br>`hang`: list: pouch gourd jade tassel bell<br>`robe_tex`: preset for the under robe<br>`cross`: left|right<br>`neck_cloth`: bool<br>`pattern`: brocade name<br>`thread`: brocade thread hex<br>`sleeves_match`: bool<br>`patches`: bool<br>`tattered`: bool |
| `dance_corselet` | Crossed white robe, overlapping pearl lacquer plate rows over the waist and bust, high stand collar, wide sash with a bow (dancer's corselet). | `color`: plate hex<br>`under`: robe hex<br>`collar`: hex<br>`trim`: hex<br>`cord`: hex<br>`belt`: sash hex<br>`collar_height`: low|mid|high |
| `silk_bodice` | Silk bodice with a crossed collar (right over left), a lacquered lamellar rib band at the waist and a narrow belt. | `color`: hex<br>`under`: robe hex<br>`collar`: hex<br>`trim`: hex<br>`cord`: hex<br>`belt`: hex<br>`band`: rib band hex |
| `padded_coat`<br>also: `quilted_jacket` | Thick quilted coat with sheepskin fur lapels, a high fur collar, a leather yoke and belt (northern winter coat). | `color`: coat hex<br>`under`: hex<br>`collar`: hex<br>`trim`: hex<br>`cord`: stitch hex<br>`belt`: hex<br>`yoke`: hex<br>`fur`: fur hex<br>`length`: hip|knee |
| `court_dress`<br>also: `scholar_hanfu` | Layered court dress: three crossed collars in graded colours, a wide high sash under the bust and a long front panel. | `color`: outer hex<br>`under`: inner hex<br>`collar`: hex<br>`trim`: hex<br>`belt`: hex<br>`cord`: hex |
| `archer_cuirass` | Fitted light cuirass (lacquered leather) with a shaped waist over a long sleeved undershirt; no chest mirrors. | `color`: plate hex<br>`under`: shirt hex<br>`trim`: hex<br>`cord`: hex<br>`belt`: hex |
| `inventor_coat` | Long work coat with a wide collar, button row, pockets, a tool belt and a diagonal strap. | `color`: coat hex<br>`under`: hex<br>`trim`: hex<br>`belt`: hex |
| `southern_queen` | Fur and leather bodice with a feather collar, bone studs and a woven sash (southern warrior queen). | `color`: bodice hex<br>`under`: hex<br>`fur`: hex<br>`feather`: hex<br>`trim`: bone hex<br>`belt`: hex |

## skirt

# skirt styles

Length is the hem height as a fraction of the reference male (ankle 0.16, calf 0.30, knee 0.44, mid_thigh 0.62, short 0.70) or one of those words.  `robe_only` is extended: with layers / slit / fur_hem / inner / hem / veil it builds the layered women's skirt.

| style | what | options | module |
|---|---|---|---|
| `tassets` (default) | Cloth robe to the knee with hanging plate tassets and a front apron (Zhao Yun). | `length`: hem height 0.3..0.6<br>`robe`: hex<br>`plate`: hex<br>`trim`: hex<br>`apron`: hex or false | skirt |
| `soldier_tassets` | Plain cloth skirt with five leather-trimmed lamellar tassets (soldiers). | `length`: hem height<br>`robe`: hex<br>`plate`: hex | skirt |
| `robe_only` | Cloth robe only (to the knee by default).  With layers / slit / fur_hem / inner / hem / veil it builds a layered women's skirt or a long robe instead. | `length`: hem height<br>`robe`: hex<br>`layers`: count or 'veil_5_panels'<br>`slit`: front|to_knee|side<br>`fur_hem`: hex<br>`inner`: hex<br>`hem`: hex | limbs_skirt |
| `long_robe` | Long robe skirt to the ankle with a front slit or open front (trousers show), lining and gold edge; length ankle..calf. | `length`: 0.12..0.4 or ankle|calf|knee<br>`robe/color`: hex<br>`lining`: hex<br>`trim`: hex<br>`slit`: front|to_knee|side|none<br>`open_front`: bool or gap in radians<br>`pleats`: fold amplitude | limbs_skirt |
| `dress_layers` | Layered women's skirt: 1..4 layers of shrinking length, scalloped or pointed hems with a snowflake/petal trim pattern, optional side slit and fur hem. | `length`: outer hem (0.3..0.5)<br>`layers`: count (3)<br>`robe/color`: hex<br>`inner`: under layer hex<br>`hem`: hem/trim hex<br>`scallops`: count (14)<br>`motif`: scallop|snowflake|petal|point|plain<br>`slit`: to_knee|front|side|none<br>`fur_hem`: hex (fur band)<br>`flare`: 1.0 (0.8 slim .. 1.2 wide) | limbs_skirt |
| `veil_panels` | Short inner skirt plus floating veil panels: two cloth-simulated sheets (front and back, 6 pins each) over a rigid layered under-skirt (silk veil, dancer). | `robe`: veil hex<br>`inner`: under skirt hex<br>`hem`: hem hex<br>`length`: under skirt hem (0.5)<br>`veil_length`: m (0.7)<br>`panels`: veil count (5) | limbs_skirt |
| `kilt_straps` | Kilt of leather straps (pteruges): 6..16 hanging flaps with hem trim and rivets, over an optional short under-skirt; materials leather|lacquer|studded. | `count`: straps (10)<br>`length`: hem height (0.58)<br>`color`: strap hex<br>`hem`: hem trim hex<br>`under`: under-skirt hex or false<br>`material`: leather|lacquer|studded|brigandine<br>`layers`: 1|2 rows | limbs_skirt |
| `short_skirt` | Plain short skirt with pleats: flared, mid-thigh to above the knee; hem plain|scallop|zigzag|fringe. | `length`: 0.55..0.75 (0.66)<br>`robe/color`: hex<br>`flare`: 1.0..1.4<br>`pleats`: amplitude<br>`hem`: hex trim<br>`hem_style`: plain|scallop|zigzag|fringe | limbs_skirt |
| `loincloth` | Barbarian loincloth: front and back pelt/cloth flaps from a thick belt, optional hanging tail, no cover on the sides. | `fur`: tiger|leopard|bear|wolf|cloth<br>`length`: 0.55 (hem height)<br>`belt`: hex<br>`width`: m (0.22)<br>`tail`: bool<br>`trim`: hex | limbs_skirt |
| `fauld` | Armored fauld: 2..4 tiers of overlapping lamellar plates around the waist, optional gap at front/back for striding (split), width scales the flare (heavy tassets). | `tiers`: count (3)<br>`length`: hem height (0.5)<br>`color`: plate hex<br>`trim`: hex<br>`split`: front|back|both|none<br>`width`: flare 1.0..1.5<br>`lining`: cloth hex | limbs_skirt |
| `beast_apron` | Front apron with a beast face (tiger, lion, dragon) at the belt and on the apron plate, over a short cloth skirt with side tassets. | `kind`: tiger|lion|dragon|ox<br>`color`: cloth hex<br>`plate`: apron plate hex<br>`metal`: gold|bronze|steel<br>`length`: apron hem (0.5) | limbs_skirt |
| `split_skirt` | Split skirt over trousers: front and back panels (and optional side flaps) from the belt to the knee, open at the sides, lined, gold edge. | `length`: 0.4<br>`color`: hex<br>`lining`: hex<br>`trim`: hex<br>`side_flaps`: bool<br>`panel_width`: radians (1.05) | limbs_skirt |
| `belt_fringe` | Fringe of hanging cords with bronze bells around the belt, plus an optional short brocade apron (apron: hex) with hem band. | `count`: cords (44)<br>`length`: m (0.14)<br>`cord`: hex<br>`bell`: bronze|gold<br>`apron`: hex or false<br>`hem`: hex<br>`bells`: bool | limbs_skirt |
| `none` | No skirt: trousers only (the body slot makes the trousers). |  | limbs_skirt |

## Aliases (words the hero authors used; built as the style with these default options)

| word | style | defaults |
|---|---|---|
| `apron` | `belt_fringe` | bells=False |
| `bare` | `none` |  |
| `false` | `none` |  |
| `fur_loincloth` | `loincloth` |  |
| `heavy_tassets` | `fauld` | width=1.3, tiers=3, length=0.44, metal=iron, color=#1b1722 |
| `kilt` | `kilt_straps` |  |
| `lamellar_fauld` | `fauld` |  |
| `leather_strips` | `kilt_straps` |  |
| `long_robe_open` | `long_robe` | open_front=True |
| `plates_knee` | `fauld` | length=0.44, tiers=3, split=front |
| `pteruges` | `kilt_straps` |  |
| `rattan_strips_layered` | `kilt_straps` | material=brigandine, count=12, color=#8a5a2b, hem=#c9a13a, under=#5a3a22 |
| `robe_skirt` | `long_robe` |  |
| `robe_split` | `long_robe` | length=0.3, slit=front, open_front=0.18 |
| `short_apron` | `belt_fringe` |  |
| `tasset` | `tassets` |  |

## Requests of the hero authors and the style that builds them

| hero (brief) | wish | built as |
|---|---|---|
| sun_ce | six leather pteruges with gold hems | `kilt_straps` count 6 |
| meng_huo | layered rattan strips and a tiger-skin panel | `kilt_straps` material brigandine |
| xu_chu | ox-hide kilt studded to the knee | `kilt_straps` material studded |
| xiao_qiao | layered scalloped skirt with snowflake hem | `dress_layers` motif snowflake |
| da_qiao | long layered Han skirt, side slits | `robe_only` layers 3 slit to_knee (-> `dress_layers`) |
| zhen_ji | layered veil-silk panels | `veil_panels` (2 cloth sheets) |
| cai_wenji | long coat hem with fur and front slit | `robe_only` fur_hem slit (-> `dress_layers`) |
| zhang_jiao, sima_yi | robe skirt to the ankle | `long_robe` |
| lu_xun | long robe skirt split to the knee | `long_robe` open_front |
| dong_zhuo, xu_huang | heavy straight tassets | `fauld` (width 1.3) |
| cao_cao, zhang_liao | knee plates with front slit / split front and back | `fauld` split front/back |
| gan_ning | short brocade apron with bell fringe | `belt_fringe` |
| zhurong, huang_zhong | short layered leather tassets | `kilt_straps` |
| lu_bu, ma_chao | tassets with brocade, split | `split_skirt` / `tassets` |
| (beast apron wishes) | apron with beast face | `beast_apron` |
| (barbarians) | loincloth with fur pelt | `loincloth` |
| (trousers only) | no skirt | `none` |

Sheet: `docs/factory/img/slot_skirt.jpg`  (`tools/blend/slot_sheet.sh skirt --view torso --cols 6`)


| style | what | options |
|---|---|---|
| `tassets` (default)<br>also: `tasset` | Cloth robe to the knee with hanging plate tassets and a front apron (Zhao Yun). | `length`: hem height 0.3..0.6<br>`robe`: hex<br>`plate`: hex<br>`trim`: hex<br>`apron`: hex or false |
| `soldier_tassets` | Plain cloth skirt with five leather-trimmed lamellar tassets (soldiers). | `length`: hem height<br>`robe`: hex<br>`plate`: hex |
| `robe_only` | Cloth robe only (to the knee by default).  With layers / slit / fur_hem / inner / hem / veil it builds a layered women's skirt or a long robe instead. | `length`: hem height<br>`robe`: hex<br>`layers`: count or 'veil_5_panels'<br>`slit`: front|to_knee|side<br>`fur_hem`: hex<br>`inner`: hex<br>`hem`: hex |
| `long_robe`<br>also: `robe_skirt`, `robe_split`, `long_robe_open` | Long robe skirt to the ankle with a front slit or open front (trousers show), lining and gold edge; length ankle..calf. | `length`: 0.12..0.4 or ankle|calf|knee<br>`robe/color`: hex<br>`lining`: hex<br>`trim`: hex<br>`slit`: front|to_knee|side|none<br>`open_front`: bool or gap in radians<br>`pleats`: fold amplitude |
| `dress_layers` | Layered women's skirt: 1..4 layers of shrinking length, scalloped or pointed hems with a snowflake/petal trim pattern, optional side slit and fur hem. | `length`: outer hem (0.3..0.5)<br>`layers`: count (3)<br>`robe/color`: hex<br>`inner`: under layer hex<br>`hem`: hem/trim hex<br>`scallops`: count (14)<br>`motif`: scallop|snowflake|petal|point|plain<br>`slit`: to_knee|front|side|none<br>`fur_hem`: hex (fur band)<br>`flare`: 1.0 (0.8 slim .. 1.2 wide) |
| `veil_panels` | Short inner skirt plus floating veil panels: two cloth-simulated sheets (front and back, 6 pins each) over a rigid layered under-skirt (silk veil, dancer). | `robe`: veil hex<br>`inner`: under skirt hex<br>`hem`: hem hex<br>`length`: under skirt hem (0.5)<br>`veil_length`: m (0.7)<br>`panels`: veil count (5) |
| `kilt_straps`<br>also: `pteruges`, `kilt`, `rattan_strips_layered`, `leather_strips` | Kilt of leather straps (pteruges): 6..16 hanging flaps with hem trim and rivets, over an optional short under-skirt; materials leather|lacquer|studded. | `count`: straps (10)<br>`length`: hem height (0.58)<br>`color`: strap hex<br>`hem`: hem trim hex<br>`under`: under-skirt hex or false<br>`material`: leather|lacquer|studded|brigandine<br>`layers`: 1|2 rows |
| `short_skirt` | Plain short skirt with pleats: flared, mid-thigh to above the knee; hem plain|scallop|zigzag|fringe. | `length`: 0.55..0.75 (0.66)<br>`robe/color`: hex<br>`flare`: 1.0..1.4<br>`pleats`: amplitude<br>`hem`: hex trim<br>`hem_style`: plain|scallop|zigzag|fringe |
| `loincloth`<br>also: `fur_loincloth` | Barbarian loincloth: front and back pelt/cloth flaps from a thick belt, optional hanging tail, no cover on the sides. | `fur`: tiger|leopard|bear|wolf|cloth<br>`length`: 0.55 (hem height)<br>`belt`: hex<br>`width`: m (0.22)<br>`tail`: bool<br>`trim`: hex |
| `fauld`<br>also: `heavy_tassets`, `lamellar_fauld`, `plates_knee` | Armored fauld: 2..4 tiers of overlapping lamellar plates around the waist, optional gap at front/back for striding (split), width scales the flare (heavy tassets). | `tiers`: count (3)<br>`length`: hem height (0.5)<br>`color`: plate hex<br>`trim`: hex<br>`split`: front|back|both|none<br>`width`: flare 1.0..1.5<br>`lining`: cloth hex |
| `beast_apron` | Front apron with a beast face (tiger, lion, dragon) at the belt and on the apron plate, over a short cloth skirt with side tassets. | `kind`: tiger|lion|dragon|ox<br>`color`: cloth hex<br>`plate`: apron plate hex<br>`metal`: gold|bronze|steel<br>`length`: apron hem (0.5) |
| `split_skirt` | Split skirt over trousers: front and back panels (and optional side flaps) from the belt to the knee, open at the sides, lined, gold edge. | `length`: 0.4<br>`color`: hex<br>`lining`: hex<br>`trim`: hex<br>`side_flaps`: bool<br>`panel_width`: radians (1.05) |
| `belt_fringe`<br>also: `short_apron`, `apron` | Fringe of hanging cords with bronze bells around the belt, plus an optional short brocade apron (apron: hex) with hem band. | `count`: cords (44)<br>`length`: m (0.14)<br>`cord`: hex<br>`bell`: bronze|gold<br>`apron`: hex or false<br>`hem`: hex<br>`bells`: bool |
| `none`<br>also: `bare`, `false` | No skirt: trousers only (the body slot makes the trousers). |  |

## shoulders

Picture sheet: `docs/factory/img/slot_shoulders.jpg`

Picture sheet: `docs/factory/img/slot_shoulders_closeup.jpg`

# shoulders styles

Silhouette first: beast heads, plates, spikes, flares, flaps, mantles, collars.  Every style takes `side: both|left|right`; for different gear on each side use `mixed` with `left` / `right` dicts (or just write `left` / `right` and no style: it is inferred).

| style | what | options | module |
|---|---|---|---|
| `lames` (default) | Five layered curved lames with a steel cap and gold edges (Zhao Yun). | `lames`: count<br>`length`: m<br>`color`: hex<br>`trim`: hex<br>`studs`: bool | shoulders |
| `soldier_lames` | Four small lames with leather edges (soldiers). | `lames`: count<br>`color`: hex | shoulders |
| `beast_head` | Beast-head pauldrons (tiger, lion, dragon, ox, wolf): modelled head with ears or horns, fangs and open jaws over a plate cap. | `kind`: tiger|lion|dragon|ox|wolf<br>`size`: 1.0<br>`jaws`: open angle 0..1 (0.45)<br>`metal`: gold|bronze|brass|steel|iron<br>`color`: cap hex<br>`head`: head metal hex<br>`trim`: hex<br>`lining`: hex<br>`mane`: lion mane hex<br>`side`: both|left|right<br>`lames`: plate rows under the head (2) | limbs_shoulders |
| `round_plates` | Rounded (or square) plate pauldrons with inlay ring, rivets, optional spikes, emblem and lining; also big discs (shape: disc). | `size`: 1.0 (1.3 big, 1.7 huge)<br>`shape`: round|square|disc<br>`color`: hex<br>`trim`: hex<br>`inlay`: hex<br>`studs`: bool/hex<br>`spikes`: count<br>`spike_len`: m<br>`emblem`: none|tiger|lion|sun<br>`lining`: hex<br>`metal`: steel|iron|lacquer|bronze|gold<br>`rise`: upturned rim m<br>`side`: both|left|right | limbs_shoulders |
| `spiked` | Heavy spiked pauldrons: a thick cap with a ridge of long spikes (use side/left/right and spikes for lopsided designs). | `size`: 1.0 (1.5 oversized)<br>`spikes`: count (3)<br>`spike_len`: m (0.11)<br>`color`: hex<br>`trim`: hex<br>`metal`: iron|steel|lacquer|bronze<br>`side`: both|left|right | limbs_shoulders |
| `scale_flare` | Big flared dragon-scale shoulders: stacked upturned scale layers with a gold rim, wider than the torso (use side for one-sided flares). | `size`: 1.0 (0.8 small)<br>`layers`: count (3)<br>`color`: scale tint hex<br>`trim`: hex<br>`scale`: dragon|scale|steel|lacquer<br>`side`: both|left|right | limbs_shoulders |
| `cloth_flaps` | Draped cloth or silk flaps over the shoulders: outer cloth, contrasting lining, scalloped or straight hem, edge trim, optional hanging tail. | `color`: outer hex<br>`lining`: hex<br>`edge`: trim hex<br>`size`: 1.0<br>`length`: m (0.2)<br>`tail`: bool<br>`silk`: bool (silk sheen)<br>`hem`: straight|scallop|point<br>`side`: both|left|right | limbs_shoulders |
| `fur_mantle` | Thick fur collar-mantle that puffs over both shoulders (wolf, bear, white fur, tiger); ring of fur tufts. | `fur`: tiger|leopard|bear|wolf|fur(white)|sheep<br>`color`: tint hex<br>`size`: 1.0<br>`drop`: m of drape (0.12)<br>`tufts`: bool | limbs_shoulders |
| `pelt_mantle` | Animal pelt over one (or both) shoulder(s): snarling head on the shoulder top, paws hanging at the front, fur drape. | `fur`: tiger|leopard|bear|wolf<br>`head`: tiger|lion|wolf (head kind) or false<br>`paws`: bool<br>`side`: left|right|both (default left)<br>`color`: tint hex<br>`size`: 1.0 | limbs_shoulders |
| `scallop_plates` | Small pauldrons of overlapping petal plates (rows of scallops) with optional fur trim; motif scallop|leaf|snowflake|petal. | `motif`: scallop|leaf|snowflake|petal<br>`size`: 0.8..1.0<br>`rows`: count (3)<br>`color`: hex<br>`metal`: hex (alias of color)<br>`trim`: hex<br>`fur`: hex or true (fur trim)<br>`side`: both|left|right | limbs_shoulders |
| `wing_epaulets` | Feather epaulets: fans of long feathers sweeping up and back from a small shoulder cap (wings). | `feather`: crane|pheasant<br>`count`: feathers per side (9)<br>`size`: 1.0<br>`color`: cap hex<br>`trim`: hex<br>`tint`: feather tint hex<br>`side`: both|left|right | limbs_shoulders |
| `chain_mail` | Chain-mail shoulder cowl: a ring-mail drape over each shoulder to the upper arm, leather edge, mail collar ring. | `size`: 1.0<br>`color`: mail tint hex<br>`trim`: edge hex<br>`collar`: bool<br>`side`: both|left|right | limbs_shoulders |
| `bell_tassel` | Small leather strap pad with a bronze bell and a cloth-simulated tassel (usually one side only). | `side`: right (default)|left|both<br>`color`: pad hex<br>`tassel`: hex<br>`bell`: bronze|brass|gold|hex<br>`size`: 1.0<br>`len`: tassel m (0.34) | limbs_shoulders |
| `fan_collar` | Tall fan-shaped collar of stiff plates standing behind the head and shoulders (peacock fan), gold-edged. | `plates`: count (11)<br>`height`: m (0.34)<br>`color`: outer hex<br>`trim`: hex<br>`lining`: hex<br>`spread`: radians (2.5) | limbs_shoulders |
| `cloud_collar` | Soft cloud collar / rank mantle laid over the shoulders: scalloped cloud edge, fringe, optional pattern and petal plates; size wide = rank mantle. | `size`: 1.0 (1.4 wide mantle)<br>`color`: cloth hex<br>`edge`: trim hex<br>`fringe`: hex<br>`pattern_color`: hex<br>`plate_color`: hex<br>`petal_plates`: count per side (0..5)<br>`scallops`: count (10)<br>`tex`: brocade preset: cloud|crane|lotus|dragon | limbs_shoulders |
| `bare` | No plates. Optional strap pad (strap: hex), bandage (bandage: hex, stain: hex) or bare skin; nothing is built for `none`. | `strap`: hex: leather strap across the shoulder<br>`pad`: bool strap pad<br>`bandage`: hex<br>`stain`: hex<br>`trim`: hex<br>`side`: both|left|right | limbs_shoulders |
| `mixed` | Different style per side: `left` and `right` are option dicts with their own `style`/`type` (or `bare`/`none`). Common options (color, trim...) are shared. | `left`: dict with style + options, or 'bare'<br>`right`: dict with style + options, or 'bare' | limbs_shoulders |

## Aliases (words the hero authors used; built as the style with these default options)

| word | style | defaults |
|---|---|---|
| `bare_bandaged` | `bare` | bandage=#b8a98a, stain=#6a2a1a |
| `bear_pelt` | `pelt_mantle` | fur=bear, head=wolf |
| `beast_head_pauldrons` | `beast_head` |  |
| `bell_tassel_right_only` | `bell_tassel` |  |
| `cloth_epaulets` | `cloth_flaps` | size=0.8, length=0.12, silk=False |
| `dragon_head` | `beast_head` | kind=dragon |
| `dragon_scale` | `scale_flare` |  |
| `epaulets` | `cloth_flaps` | size=0.8, length=0.12 |
| `feather_epaulets` | `wing_epaulets` |  |
| `flare` | `scale_flare` |  |
| `flare_left_only` | `scale_flare` | side=left, size=0.78, scale=lacquer, layers=2 |
| `flared` | `scale_flare` |  |
| `floral_plates` | `scallop_plates` | motif=petal |
| `fur_collar` | `fur_mantle` |  |
| `fur_trim` | `fur_mantle` | size=0.8 |
| `high_collar` | `fan_collar` | height=0.22, plates=9 |
| `leaf_plates` | `scallop_plates` | motif=leaf, size=0.8, rows=3 |
| `leather_caps` | `round_plates` | size=0.7, metal=leather, emblem=sun, studs=False, leather=True |
| `leopard_skin_mantle` | `pelt_mantle` | fur=leopard, head=tiger |
| `lion_head` | `beast_head` | kind=lion |
| `lion_head_pauldrons` | `beast_head` | kind=lion |
| `mail_cowl` | `chain_mail` |  |
| `mail_shoulders` | `chain_mail` |  |
| `mantle` | `cloud_collar` | size=1.2 |
| `none` | `bare` |  |
| `ox_head` | `beast_head` | kind=ox |
| `pauldron_short_raised` | `round_plates` | size=0.85, rise=0.012, lining=#9e1b2a |
| `peacock_collar` | `fan_collar` |  |
| `petal_plates` | `scallop_plates` | motif=petal |
| `rank_mantle` | `cloud_collar` | size=wide, petal_plates=0 |
| `round_disc` | `round_plates` | shape=disc |
| `round_pauldrons` | `round_plates` |  |
| `scalloped_plates` | `scallop_plates` |  |
| `silk_epaulets` | `cloth_flaps` | size=0.8, length=0.12 |
| `silk_flaps` | `cloth_flaps` | silk=True |
| `snowflake_plates` | `scallop_plates` | motif=snowflake |
| `spike_pauldrons` | `spiked` |  |
| `spiked_pauldron` | `spiked` |  |
| `square_pauldrons` | `round_plates` | shape=square, size=1.1 |
| `square_plates` | `round_plates` | shape=square |
| `strap_bare` | `bare` |  |
| `strap_pad` | `bare` |  |
| `studded_pauldron` | `round_plates` | size=1.0, metal=leather, studs=True, leather=True |
| `tall_collar` | `fan_collar` | height=0.26, plates=9 |
| `tassel` | `bell_tassel` |  |
| `tiger_head` | `beast_head` | kind=tiger |
| `tiger_head_discs` | `round_plates` | shape=disc, emblem=tiger, size=1.2 |
| `tiger_skin_mantle` | `pelt_mantle` | fur=tiger, head=tiger |
| `wings` | `wing_epaulets` |  |
| `yunjian` | `cloud_collar` |  |

## Requests of the hero authors and the style that builds them

| hero (brief) | wish | built as |
|---|---|---|
| lu_bu | beast_head_pauldrons, gold head, red cap | `beast_head` (alias) |
| ma_chao, yuan_shao (gold lion) | lion-head pauldrons | `beast_head` kind lion; yuan_shao also `fan_collar` |
| dong_zhuo | tiger_head_discs, round disc size 1.7 | `round_plates` shape disc emblem tiger |
| meng_huo | left tiger_skin_mantle with head and paws, right bare | `mixed`: `pelt_mantle` + `bare` |
| huang_gai | right studded pauldron, left bare bandaged | `mixed`: `round_plates` (leather, studs) + `bare` bandage/stain |
| hua_xiong | one oversized spiked left pauldron, small plain right | `mixed`: `spiked` size 1.5 + `round_plates` small |
| sun_ce | small flare on the left shoulder only | `scale_flare` side left |
| zhou_yu, lu_xun | silk flaps with lining / cloth epaulets | `cloth_flaps` |
| xiao_qiao | small scalloped silver plates with white fur | `scallop_plates` fur |
| taishi_ci | small leaf-shaped steel plates | `scallop_plates` motif leaf |
| cai_wenji | leather strap pad on one side | `bare` strap (alias strap_pad) |
| gan_ning | bronze bell tassel, right only | `bell_tassel` |
| da_qiao / zhang_jiao | cloud collar with petal plates / yellow rank mantle | `cloud_collar` / `cloud_collar` size wide |
| zhen_ji, xu_chu | none | `bare` |
| xiahou_dun, zhang_fei, cao_ren, sun_quan, liu_bei | round pauldrons (studs, inlay, bigger) | `round_plates` |
| dian_wei, xu_huang | huge square plates | `round_plates` shape square |
| cao_cao | short raised pauldrons with lining | `round_plates` rise + lining |
| sun_shangxiang | leather caps with sun disc | `round_plates` leather emblem sun |
| zhurong, huang_zhong | bronze guard on the left only | `round_plates` side left (or `mixed`) |
| (feather / wing wishes) | feather epaulets | `wing_epaulets` |
| (mail wishes) | chain mail shoulders | `chain_mail` |

Sheet: `docs/factory/img/slot_shoulders.jpg`  (`tools/blend/slot_sheet.sh shoulders --view torso --cols 6`)


| style | what | options |
|---|---|---|
| `lames` (default) | Five layered curved lames with a steel cap and gold edges (Zhao Yun). | `lames`: count<br>`length`: m<br>`color`: hex<br>`trim`: hex<br>`studs`: bool |
| `soldier_lames` | Four small lames with leather edges (soldiers). | `lames`: count<br>`color`: hex |
| `beast_head`<br>also: `beast_head_pauldrons`, `lion_head`, `lion_head_pauldrons`, `tiger_head`, `dragon_head`, `ox_head` | Beast-head pauldrons (tiger, lion, dragon, ox, wolf): modelled head with ears or horns, fangs and open jaws over a plate cap. | `kind`: tiger|lion|dragon|ox|wolf<br>`size`: 1.0<br>`jaws`: open angle 0..1 (0.45)<br>`metal`: gold|bronze|brass|steel|iron<br>`color`: cap hex<br>`head`: head metal hex<br>`trim`: hex<br>`lining`: hex<br>`mane`: lion mane hex<br>`side`: both|left|right<br>`lames`: plate rows under the head (2) |
| `round_plates`<br>also: `round_pauldrons`, `round_disc`, `tiger_head_discs`, `pauldron_short_raised`, `square_plates`, `square_pauldrons`, `leather_caps`, `studded_pauldron` | Rounded (or square) plate pauldrons with inlay ring, rivets, optional spikes, emblem and lining; also big discs (shape: disc). | `size`: 1.0 (1.3 big, 1.7 huge)<br>`shape`: round|square|disc<br>`color`: hex<br>`trim`: hex<br>`inlay`: hex<br>`studs`: bool/hex<br>`spikes`: count<br>`spike_len`: m<br>`emblem`: none|tiger|lion|sun<br>`lining`: hex<br>`metal`: steel|iron|lacquer|bronze|gold<br>`rise`: upturned rim m<br>`side`: both|left|right |
| `spiked`<br>also: `spiked_pauldron`, `spike_pauldrons` | Heavy spiked pauldrons: a thick cap with a ridge of long spikes (use side/left/right and spikes for lopsided designs). | `size`: 1.0 (1.5 oversized)<br>`spikes`: count (3)<br>`spike_len`: m (0.11)<br>`color`: hex<br>`trim`: hex<br>`metal`: iron|steel|lacquer|bronze<br>`side`: both|left|right |
| `scale_flare`<br>also: `dragon_scale`, `flare_left_only`, `flared`, `flare` | Big flared dragon-scale shoulders: stacked upturned scale layers with a gold rim, wider than the torso (use side for one-sided flares). | `size`: 1.0 (0.8 small)<br>`layers`: count (3)<br>`color`: scale tint hex<br>`trim`: hex<br>`scale`: dragon|scale|steel|lacquer<br>`side`: both|left|right |
| `cloth_flaps`<br>also: `silk_flaps`, `cloth_epaulets`, `epaulets`, `silk_epaulets` | Draped cloth or silk flaps over the shoulders: outer cloth, contrasting lining, scalloped or straight hem, edge trim, optional hanging tail. | `color`: outer hex<br>`lining`: hex<br>`edge`: trim hex<br>`size`: 1.0<br>`length`: m (0.2)<br>`tail`: bool<br>`silk`: bool (silk sheen)<br>`hem`: straight|scallop|point<br>`side`: both|left|right |
| `fur_mantle`<br>also: `fur_collar`, `fur_trim` | Thick fur collar-mantle that puffs over both shoulders (wolf, bear, white fur, tiger); ring of fur tufts. | `fur`: tiger|leopard|bear|wolf|fur(white)|sheep<br>`color`: tint hex<br>`size`: 1.0<br>`drop`: m of drape (0.12)<br>`tufts`: bool |
| `pelt_mantle`<br>also: `tiger_skin_mantle`, `leopard_skin_mantle`, `bear_pelt` | Animal pelt over one (or both) shoulder(s): snarling head on the shoulder top, paws hanging at the front, fur drape. | `fur`: tiger|leopard|bear|wolf<br>`head`: tiger|lion|wolf (head kind) or false<br>`paws`: bool<br>`side`: left|right|both (default left)<br>`color`: tint hex<br>`size`: 1.0 |
| `scallop_plates`<br>also: `scalloped_plates`, `leaf_plates`, `snowflake_plates`, `floral_plates`, `petal_plates` | Small pauldrons of overlapping petal plates (rows of scallops) with optional fur trim; motif scallop|leaf|snowflake|petal. | `motif`: scallop|leaf|snowflake|petal<br>`size`: 0.8..1.0<br>`rows`: count (3)<br>`color`: hex<br>`metal`: hex (alias of color)<br>`trim`: hex<br>`fur`: hex or true (fur trim)<br>`side`: both|left|right |
| `wing_epaulets`<br>also: `feather_epaulets`, `wings` | Feather epaulets: fans of long feathers sweeping up and back from a small shoulder cap (wings). | `feather`: crane|pheasant<br>`count`: feathers per side (9)<br>`size`: 1.0<br>`color`: cap hex<br>`trim`: hex<br>`tint`: feather tint hex<br>`side`: both|left|right |
| `chain_mail`<br>also: `mail_cowl`, `mail_shoulders` | Chain-mail shoulder cowl: a ring-mail drape over each shoulder to the upper arm, leather edge, mail collar ring. | `size`: 1.0<br>`color`: mail tint hex<br>`trim`: edge hex<br>`collar`: bool<br>`side`: both|left|right |
| `bell_tassel`<br>also: `bell_tassel_right_only`, `tassel` | Small leather strap pad with a bronze bell and a cloth-simulated tassel (usually one side only). | `side`: right (default)|left|both<br>`color`: pad hex<br>`tassel`: hex<br>`bell`: bronze|brass|gold|hex<br>`size`: 1.0<br>`len`: tassel m (0.34) |
| `fan_collar`<br>also: `peacock_collar`, `high_collar`, `tall_collar` | Tall fan-shaped collar of stiff plates standing behind the head and shoulders (peacock fan), gold-edged. | `plates`: count (11)<br>`height`: m (0.34)<br>`color`: outer hex<br>`trim`: hex<br>`lining`: hex<br>`spread`: radians (2.5) |
| `cloud_collar`<br>also: `rank_mantle`, `yunjian`, `mantle` | Soft cloud collar / rank mantle laid over the shoulders: scalloped cloud edge, fringe, optional pattern and petal plates; size wide = rank mantle. | `size`: 1.0 (1.4 wide mantle)<br>`color`: cloth hex<br>`edge`: trim hex<br>`fringe`: hex<br>`pattern_color`: hex<br>`plate_color`: hex<br>`petal_plates`: count per side (0..5)<br>`scallops`: count (10)<br>`tex`: brocade preset: cloud|crane|lotus|dragon |
| `bare`<br>also: `bare_bandaged`, `strap_pad`, `strap_bare`, `none` | No plates. Optional strap pad (strap: hex), bandage (bandage: hex, stain: hex) or bare skin; nothing is built for `none`. | `strap`: hex: leather strap across the shoulder<br>`pad`: bool strap pad<br>`bandage`: hex<br>`stain`: hex<br>`trim`: hex<br>`side`: both|left|right |
| `mixed` | Different style per side: `left` and `right` are option dicts with their own `style`/`type` (or `bare`/`none`). Common options (color, trim...) are shared. | `left`: dict with style + options, or 'bare'<br>`right`: dict with style + options, or 'bare' |

## arms

# arms styles

Bracers, gauntlets, sleeves, gloves, wraps and jewelry.  Add-ons that work in every style: `gloves`, `rings`, `bangles`, `finger_ring`, `thumb_ring`, `wrist_bells`, `cuff_fur`.  Bare arms: `arms.bare: true` or `arms.sleeve: none` (also per side with `left` / `right`): the body slot then shows skin.

| style | what | options | module |
|---|---|---|---|
| `bracers` (default) | Steel bracers with a laced plate band (Zhao Yun). | `color`: hex<br>`trim`: hex<br>`plates`: bool | arms |
| `leather_bracers` | Leather bracers (soldiers). | `color`: hex | arms |
| `vambraces` | Plain forearm vambraces in any metal (steel, iron, silver, gold, bronze), gold rims and optional rivets or bands; length up to 1.08 of the forearm. | `metal`: steel|iron|bronze|gold|brass or hex<br>`color`: hex<br>`trim`: hex<br>`length`: 0.3..1.08 (0.78)<br>`rivets`: bool<br>`bands`: count<br>`flare`: m elbow flare (0)<br>`side`: both|left|right | limbs_arms |
| `heavy_vambraces` | Thick oversized iron/bronze vambraces with a flared elbow guard, bands and rivets (brutes, generals). | `metal`: iron|bronze|gold|steel<br>`color`: hex<br>`trim`: hex<br>`length`: (0.9)<br>`side`: both|left|right | limbs_arms |
| `lacquer_vambraces` | Lacquered vambraces with a flared elbow cup, gold rivets and rim (generals in black or red lacquer). | `color`: lacquer hex<br>`rivets`: gold rivet hex<br>`trim`: hex<br>`length`: (0.85)<br>`side`: both|left|right | limbs_arms |
| `spiked_bracers` | Vambraces with a row of cone spikes along the outer edge. | `metal`: iron|steel<br>`color`: hex<br>`spikes`: count (4)<br>`length`: (0.8)<br>`side`: both|left|right | limbs_arms |
| `banded_bracers` | Leather bracers with iron bands and rivets (leather_iron_bands, iron-banded wrist guard). | `color`: leather hex<br>`band_color`: iron hex<br>`bands`: count (3)<br>`length`: (0.82; 0.35 = wrist guard)<br>`side`: both|left|right | limbs_arms |
| `chain_bracers` | Chain-linked iron bracers: ring-mail tube with linked iron rings and optional wrist bells (wrist_bells). | `color`: mail tint hex<br>`link_color`: hex<br>`wrist_bells`: bool<br>`side`: both|left|right | limbs_arms |
| `ringed_bracers` | Long leather bracers ringed with iron hoops that make the arms look longer (length up to 1.08); thumb_ring adds an archer's jade ring. | `color`: leather hex<br>`bracer_metal`: ring hex<br>`rings`: count (6)<br>`length`: (1.0..1.08)<br>`thumb_ring`: true|left|right<br>`side`: both|left|right | limbs_arms |
| `gauntlets` | Elbow-length ox-hide gauntlets bound with iron hoops and a fist block with studs (fist_size makes oversized fists). | `color`: hide hex<br>`metal`: iron hex<br>`hoops`: count (4)<br>`fist_size`: 1.0..1.8<br>`side`: both|left|right | limbs_arms |
| `wide_sleeves` | Wide flared scholar/priest sleeves: trumpet cuff at the wrist and a lobe that hangs toward the knee (sleeve_width 1.2..1.8), lined, with gold hem; sim: true uses a cloth sheet. | `sleeve`: cloth hex<br>`lining`: hex<br>`trim`: hex<br>`sleeve_width`: 1.0..1.8<br>`hang`: m of hanging lobe<br>`sim`: bool (cloth sim sheet)<br>`side`: both|left|right | limbs_arms |
| `scale_sleeves` | Armored sleeves: scale or lamellar plates over upper arm and forearm with gold rims. | `color`: tint hex<br>`scale`: scale|dragon|plate|mail<br>`side`: both|left|right | limbs_arms |
| `gloves` | Leather gloves with flared cuffs (kind or hex via `gloves`); bracers can be added with `bracers`. | `gloves`: leather|hide|hex<br>`glove_color`: hex<br>`bracers`: kind word (adds vambraces)<br>`side`: both|left|right | limbs_arms |
| `wraps` | Bandage / cloth wraps spiralling round the forearm and knuckles (optional stains), for rough fighters; add `bracers` for iron over them. | `bandage`: cloth hex<br>`stain`: hex<br>`turns`: count (9)<br>`bracers`: kind word (adds an iron vambrace over the wrap)<br>`side`: both|left|right | limbs_arms |
| `jewelry` | Bare arms with metal rings: upper-arm rings (rings), wrist bangles (bangles), finger rings, thumb ring, optional wrist guard (guard: bronze|iron|gold). | `rings`: arm rings per arm (3)<br>`bangles`: count<br>`ring_metal`: hex<br>`ring_metal_kind`: bronze|gold|silver|brass<br>`finger_ring`: middle|index|ring|pinky<br>`thumb_ring`: bool<br>`guard`: bronze|iron|gold (wrist guard)<br>`side`: both|left|right | limbs_arms |
| `forearm_shield` | Small round buckler strapped to the outer forearm with a gold boss (add vambraces with `bracers`). | `size`: 1.0<br>`metal`: steel|bronze|iron<br>`color`: hex<br>`trim`: hex<br>`side`: left (default)|right|both | limbs_arms |
| `bare_arms` | Nothing is built; the body slot shows skin (arms.sleeve: none/bare, per side with left/right). Add-ons (rings, gloves, finger_ring...) still apply. | `rings`: count<br>`bangles`: count<br>`gloves`: kind | limbs_arms |
| `mixed` | Different arm gear per side: `left` / `right` are dicts of options (own style or inferred from keys such as bracer/guard/rattan_rings/bare). | `left`: dict<br>`right`: dict | limbs_arms |

## Aliases (words the hero authors used; built as the style with these default options)

| word | style | defaults |
|---|---|---|
| `arm_rings` | `jewelry` |  |
| `arm_wraps` | `wraps` |  |
| `armored_sleeve` | `scale_sleeves` |  |
| `bandages` | `wraps` |  |
| `bangles` | `jewelry` | bangles=3, rings=0 |
| `bracers_steel` | `vambraces` |  |
| `bronze_wrist` | `jewelry` | guard=bronze, rings=0 |
| `buckler` | `forearm_shield` |  |
| `chain_linked_iron` | `chain_bracers` |  |
| `gauntlet` | `gauntlets` |  |
| `iron_banded_wrist` | `banded_bracers` | length=0.38, bands=2 |
| `iron_ringed` | `ringed_bracers` |  |
| `lacquer_vambraces_gold` | `lacquer_vambraces` |  |
| `leather_bracers_banded` | `banded_bracers` |  |
| `leather_guards` | `banded_bracers` | bands=2, length=0.7 |
| `leather_iron_bands` | `banded_bracers` |  |
| `rattan_rings` | `jewelry` |  |
| `sleeve_bracers` | `wide_sleeves` | sleeve_width=1.9, hang=0.5 |
| `thick_iron` | `heavy_vambraces` |  |
| `wide_taoist` | `wide_sleeves` | sleeve_width=1.3 |
| `wrapped_cloth` | `wraps` |  |

## Requests of the hero authors and the style that builds them

| hero (brief) | wish | built as |
|---|---|---|
| dong_zhuo | thick iron vambraces | `heavy_vambraces` |
| lu_bu | lacquer vambraces with gold rivets | `lacquer_vambraces` |
| sun_quan | leather bracers with iron bands, leather gloves | `banded_bracers` + gloves |
| gan_ning | wrapped forearms, chain-linked iron bracers, wrist bells | `chain_bracers` wrist_bells |
| taishi_ci | long (1.08) iron-ringed bracers, thumb ring | `ringed_bracers` length 1.08 thumb_ring |
| xu_chu | ox-hide gauntlets with iron hoops, huge fists | `gauntlets` fist_size |
| zhuge_liang, zhang_jiao, da_qiao | wide flared sleeves to the knee | `wide_sleeves` (sleeve_width 1.2..1.8, sim: true for cloth sheet) |
| zhen_ji | long sleeves stitched to silver bracers | `wide_sleeves` width 1.9 |
| meng_huo | right arm bare with rattan rings and bronze wrist guard, left rattan-leather bracer | `mixed`: `jewelry` (rings 3, guard bronze) + `banded_bracers` |
| sun_ce | right arm bare with iron-banded wrist guard, left black sleeve with leather bracer | `mixed` |
| huang_gai | no sleeve, iron bracers, heavy forearms | `heavy_vambraces` |
| xiao_qiao | silver bracers, rings on the middle fingers | `vambraces` + finger_ring middle |
| zhou_yu | wide sleeve 1.15 with silver-gilt vambrace | `wide_sleeves` |
| lu_xun | sleeves to the knuckles with cloud leather vambrace | `wide_sleeves` width 1.5 |
| cao_ren | left forearm strapped to the shield | `forearm_shield` |
| huang_yueying | canvas and leather gauntlets | `gloves` + bracers |
| cai_wenji | leather forearm guards with fur cuff | `banded_bracers` + cuff_fur |

Sheet: `docs/factory/img/slot_arms.jpg`  (`tools/blend/slot_sheet.sh arms --view torso --cols 6`)


| style | what | options |
|---|---|---|
| `bracers` (default) | Steel bracers with a laced plate band (Zhao Yun). | `color`: hex<br>`trim`: hex<br>`plates`: bool |
| `leather_bracers` | Leather bracers (soldiers). | `color`: hex |
| `vambraces`<br>also: `bracers_steel` | Plain forearm vambraces in any metal (steel, iron, silver, gold, bronze), gold rims and optional rivets or bands; length up to 1.08 of the forearm. | `metal`: steel|iron|bronze|gold|brass or hex<br>`color`: hex<br>`trim`: hex<br>`length`: 0.3..1.08 (0.78)<br>`rivets`: bool<br>`bands`: count<br>`flare`: m elbow flare (0)<br>`side`: both|left|right |
| `heavy_vambraces`<br>also: `thick_iron` | Thick oversized iron/bronze vambraces with a flared elbow guard, bands and rivets (brutes, generals). | `metal`: iron|bronze|gold|steel<br>`color`: hex<br>`trim`: hex<br>`length`: (0.9)<br>`side`: both|left|right |
| `lacquer_vambraces`<br>also: `lacquer_vambraces_gold` | Lacquered vambraces with a flared elbow cup, gold rivets and rim (generals in black or red lacquer). | `color`: lacquer hex<br>`rivets`: gold rivet hex<br>`trim`: hex<br>`length`: (0.85)<br>`side`: both|left|right |
| `spiked_bracers` | Vambraces with a row of cone spikes along the outer edge. | `metal`: iron|steel<br>`color`: hex<br>`spikes`: count (4)<br>`length`: (0.8)<br>`side`: both|left|right |
| `banded_bracers`<br>also: `leather_iron_bands`, `leather_guards`, `iron_banded_wrist`, `leather_bracers_banded` | Leather bracers with iron bands and rivets (leather_iron_bands, iron-banded wrist guard). | `color`: leather hex<br>`band_color`: iron hex<br>`bands`: count (3)<br>`length`: (0.82; 0.35 = wrist guard)<br>`side`: both|left|right |
| `chain_bracers`<br>also: `chain_linked_iron` | Chain-linked iron bracers: ring-mail tube with linked iron rings and optional wrist bells (wrist_bells). | `color`: mail tint hex<br>`link_color`: hex<br>`wrist_bells`: bool<br>`side`: both|left|right |
| `ringed_bracers`<br>also: `iron_ringed` | Long leather bracers ringed with iron hoops that make the arms look longer (length up to 1.08); thumb_ring adds an archer's jade ring. | `color`: leather hex<br>`bracer_metal`: ring hex<br>`rings`: count (6)<br>`length`: (1.0..1.08)<br>`thumb_ring`: true|left|right<br>`side`: both|left|right |
| `gauntlets`<br>also: `gauntlet` | Elbow-length ox-hide gauntlets bound with iron hoops and a fist block with studs (fist_size makes oversized fists). | `color`: hide hex<br>`metal`: iron hex<br>`hoops`: count (4)<br>`fist_size`: 1.0..1.8<br>`side`: both|left|right |
| `wide_sleeves`<br>also: `sleeve_bracers`, `wide_taoist` | Wide flared scholar/priest sleeves: trumpet cuff at the wrist and a lobe that hangs toward the knee (sleeve_width 1.2..1.8), lined, with gold hem; sim: true uses a cloth sheet. | `sleeve`: cloth hex<br>`lining`: hex<br>`trim`: hex<br>`sleeve_width`: 1.0..1.8<br>`hang`: m of hanging lobe<br>`sim`: bool (cloth sim sheet)<br>`side`: both|left|right |
| `scale_sleeves`<br>also: `armored_sleeve` | Armored sleeves: scale or lamellar plates over upper arm and forearm with gold rims. | `color`: tint hex<br>`scale`: scale|dragon|plate|mail<br>`side`: both|left|right |
| `gloves` | Leather gloves with flared cuffs (kind or hex via `gloves`); bracers can be added with `bracers`. | `gloves`: leather|hide|hex<br>`glove_color`: hex<br>`bracers`: kind word (adds vambraces)<br>`side`: both|left|right |
| `wraps`<br>also: `wrapped_cloth`, `arm_wraps`, `bandages` | Bandage / cloth wraps spiralling round the forearm and knuckles (optional stains), for rough fighters; add `bracers` for iron over them. | `bandage`: cloth hex<br>`stain`: hex<br>`turns`: count (9)<br>`bracers`: kind word (adds an iron vambrace over the wrap)<br>`side`: both|left|right |
| `jewelry`<br>also: `rattan_rings`, `arm_rings`, `bangles`, `bronze_wrist` | Bare arms with metal rings: upper-arm rings (rings), wrist bangles (bangles), finger rings, thumb ring, optional wrist guard (guard: bronze|iron|gold). | `rings`: arm rings per arm (3)<br>`bangles`: count<br>`ring_metal`: hex<br>`ring_metal_kind`: bronze|gold|silver|brass<br>`finger_ring`: middle|index|ring|pinky<br>`thumb_ring`: bool<br>`guard`: bronze|iron|gold (wrist guard)<br>`side`: both|left|right |
| `forearm_shield`<br>also: `buckler` | Small round buckler strapped to the outer forearm with a gold boss (add vambraces with `bracers`). | `size`: 1.0<br>`metal`: steel|bronze|iron<br>`color`: hex<br>`trim`: hex<br>`side`: left (default)|right|both |
| `bare_arms` | Nothing is built; the body slot shows skin (arms.sleeve: none/bare, per side with left/right). Add-ons (rings, gloves, finger_ring...) still apply. | `rings`: count<br>`bangles`: count<br>`gloves`: kind |
| `mixed` | Different arm gear per side: `left` / `right` are dicts of options (own style or inferred from keys such as bracer/guard/rattan_rings/bare). | `left`: dict<br>`right`: dict |

## cloak

# cloak styles (generated from the style registry, 2026-12-23)

Try one on a standard body: `tools/blend/slot_sheet.sh cloak --view back --cols 6 --tag _x`. Author words are aliases (below each style).

| style | what | options | author words (aliases) | file |
|---|---|---|---|---|
| `cape` | Long cloth-simulated cape pinned across the shoulders (cape shader: outer cloth, lining, embroidered border). | `color`: outer hex (alias outer)<br>`lining`: hex<br>`length`: m or word waist|hip|thigh|knee|calf|ankle (default 1.2)<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word for the weave / embroidery (brocade_cloud, gold_clouds ...; alias embroidery)<br>`trim`: hex hint for the border colour<br>`clasp`: jade|bronze|gold|beast|#hex clasp at the throat<br>`collar`: stand | fur (rigid collar at the neck)<br>`fur`: white|wolf|grey|bear|cream (collar fur) | cape_long, cloak, great_cape, long_cape, long_cloak, mantle_long | cloak.py |
| `soldier_cloak` | Pleated cloak mesh gathered at the shoulders (game shader sways it). | `color`: hex |  | cloak.py |
| `none` | No cloak. |  |  | cloak.py |
| `short_cape` | Short cloth-simulated cape (mantle) from the shoulders to the waist, hip or knee; flares with `flare`. Cao Cao's short cloak. | `color`: outer hex (alias outer)<br>`lining`: hex<br>`length`: m or waist|hip|thigh|knee|calf (default .6)<br>`flare`: hem width factor (1.0)<br>`width_top`: m<br>`width_bottom`: m<br>`clasp`: jade|bronze|gold|beast|#hex at the throat<br>`pattern`: texture set or word (brocade_cloud, cloud ...)<br>`trim`: hex (border colour hint)<br>`collar`: stand | fur | false | cape_short, mantle, short_cloak, short_mantle, shoulder_cape, shoulder_mantle | cloak_mantle.py |
| `half_cloak` | Half cloak: a cloth-simulated cape hanging from ONE shoulder only (side left|right) with a clasp at that shoulder. | `side`: left | right (default left)<br>`color`: outer hex<br>`lining`: hex<br>`length`: m or hip|thigh|knee|calf (default .85)<br>`clasp`: bronze|gold|jade|beast|#hex (default bronze)<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word<br>`flare`: hem width factor | cloak_left, cloak_right, half_cloak_left, half_cloak_right, left_half_cloak, right_half_cloak | cloak_mantle.py |
| `fur_cloak` | Wool cape with a heavy fur collar lying on the shoulders (Cai Wenji's grey wool cloak with white fur). hood 'down_on_shoulders' adds a rolled hood behind the neck. | `color`: wool hex<br>`lining`: hex<br>`trim`: fur hex tint (default natural)<br>`fur`: white|wolf|grey|bear|cream|sheepskin<br>`length`: m or word (default 1.0)<br>`hood`: down | down_on_shoulders | false<br>`clasp`: jade|bronze|gold|beast<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word (default wool) | fur_cape, fur_collar, fur_collar_cloak, fur_trimmed_cloak, winter_cloak, wool_cloak, wool_cloak_fur | cloak_mantle.py |
| `banner_cape` | Wide rectangular banner cape: a brocade-patterned sim cape with the embroidered border of the cape shader, hung from a stiff gilt rod with finials. | `color`: outer hex<br>`lining`: hex<br>`pattern`: texture set or word (default brocade_cloud)<br>`trim`: rod / finial hex<br>`length`: m or word (default 1.25)<br>`width`: m top (default .78)<br>`width_bottom`: m (default 1.0)<br>`rod`: bool (default true)<br>`clasp`: jade|bronze|gold|beast | banner_cloak, border_cape, brocade_cape, embroidered_cape | cloak_mantle.py |
| `split_cape` | Armor cape in two panels hanging from the shoulders with a gap down the spine, joined by a leather yoke strap. | `color`: outer hex<br>`lining`: hex<br>`length`: m or word (default .95)<br>`gap`: m between the panels (default .1)<br>`width`: m top of one panel<br>`pattern`: texture set or word<br>`trim`: yoke hex<br>`clasp`: jade|bronze|gold|beast | armor_cape, armour_cape, back_panels, split_armor_cape, twin_cape, two_panel_cape | cloak_mantle.py |
| `hood_shawl` | Shoulder shawl / cowl draped over the neck and shoulders to mid back and chest (rigid, follows the chest). The hood itself is left to headgear: sets c.shared['hood_ok']; hood 'down' adds a rolled hood. | `color`: hex<br>`trim`: edge hex<br>`length`: m below the shoulder line (default .26)<br>`hood`: down | false (rolled hood behind the neck)<br>`pattern`: texture set (default linen)<br>`clasp`: jade|bronze|gold|beast | hood, hooded_cape, hooded_cloak, hooded_shawl, shawl | cloak_mantle.py |
| `scarf_tails` | Long scarf: a rigid neck loop with a knot at the back of the left shoulder and two long cloth-simulated tails (ribbon cloth). | `color`: hex<br>`trim`: end stripe hex<br>`length`: m of the tails (default 1.05)<br>`width`: m (default .13)<br>`tails`: 1..3 (default 2)<br>`side`: back | left | right (knot position)<br>`pattern`: texture preset (default ribbon_stripe) | long_scarf, scarf, scarf_long, scarf_tails | cloak_mantle.py |
| `sail_cape` | Gan Ning's stiff rectangular sail cape: a brocade panel standing off the back, two (or three) bamboo battens, rope ties at the neck, embroidered border (rigid, skinned to chest / spine1 / pelvis). | `color`: brocade tint hex<br>`lining`: inner face hex<br>`trim`: border + cord hex<br>`width`: m (0.9)<br>`height`: m (1.1)<br>`battens`: count 2..3<br>`stiff`: bool (true = flat panel, false = billowing)<br>`pattern`: preset of the brocade (brocade_wave default, any brocade_* / satin)<br>`border`: border preset (border_wave default) or false<br>`rope`: cord hex | batten_cape, board_cape, rectangular_cape, sail, sail_cloak, stiff_cape | cloak_robes.py |
| `open_robe` | Long outer robe open at the front and split at the sides (Zhou Yu, Zhuge Liang): rigid back yoke, collar, lapels and hip yoke, three swinging skirt_panel sheets (front left, front right, back) and optional wide hanging sleeves (cloth sim). | `color`: robe hex<br>`lining`: lapel / hem accent hex<br>`trim`: edge hex<br>`length`: hem height: calf|ankle|knee|floor or 0.1..0.7 (fraction of the male height, 0.30 = calf)<br>`split_sides`: bool (true)<br>`sleeves`: bool, wide hanging sleeves (true)<br>`pattern`: brocade preset for the cloth (default silk jacquard)<br>`open`: half width of the front opening in radians (.62)<br>`ease`: extra hip width in m (.0) | coat, dahuan, long_open_robe, open_coat, open_robe_calf, outer_robe, outer_robe_open, robe_open, surcoat | cloak_robes.py |
| `tattered_cloak` | Ragged travelling cloak: cloth-sim sheets with the alpha-cut `tattered` texture (holes and frayed edge) over a short shoulder drape, rope tie at the throat. | `color`: tint hex (default the texture's dust brown)<br>`dark`: bool, darker weave<br>`length`: m (1.15)<br>`layers`: 1..2 (2 = long cloak over a short shoulder drape)<br>`clasp`: round clasp kind bronze|gold|jade|none (rope tie default)<br>`width`: bottom width m (1.5) | beggar_cloak, ragged_cape, ragged_cloak, tattered, tattered_cape, torn_cloak | cloak_robes.py |
| `feather_cloak` | Cloak of overlapping feather cards (pheasant barred tan, or crane white with black tips), rows from the shoulders to the hem, wider and flared toward the hem; rigid, skinned to chest / spine1 / pelvis. | `kind`: pheasant | crane (default crane)<br>`color`: tint hex (default natural)<br>`length`: hem height fraction (.55)<br>`feather`: feather length m (.24)<br>`width`: feather width m (.075)<br>`collar`: bool, short collar of small feathers (true) | crane_cloak, crane_down_robe, crane_robe, feather_cape, feather_mantle, feather_robe, pheasant_cloak | cloak_robes.py |
| `brocade_wrap` | Meng Huo: a brocade robe worn with the sleeves knotted at the waist so the body of the robe hangs behind like a torn cape (rolled waist band and knot, torn-edge cloth sheets, tassels). | `color`: robe hex<br>`pattern`: gold_scroll (default) or any brocade_* preset<br>`torn_edge`: bool (true)<br>`tassels`: bool (true)<br>`trim`: knot / tassel gold hex<br>`length`: m (.85) | brocade_robe_knotted_at_waist_hanging_behind, brocade_wrap, knotted_robe, robe_knotted, tied_robe, waist_robe | cloak_robes.py |
| `pelt_cloak` | Animal pelt mantle over the shoulder(s): a draped hide from the back over the shoulder to the chest, snarling head with fangs on the chest, paws on the shoulder front and back, tail (Meng Huo: tiger over the LEFT shoulder). Rigid, skinned to chest. | `kind`: tiger | leopard | bear | wolf | white (default tiger)<br>`side`: left | right | both (default left)<br>`scale`: size factor (1.0)<br>`head`: bool (true)<br>`claw`: claw / fang material hex (bone) | animal_pelt, bear_pelt_cloak, beast_mantle, fur_pelt, pelt, tiger_mantle, tiger_pelt_cloak, tiger_skin_mantle | cloak_robes.py |

16 styles registered.


| style | what | options |
|---|---|---|
| `cape` (default)<br>also: `long_cape`, `cloak`, `long_cloak`, `cape_long`, `mantle_long`, `great_cape` | Long cloth-simulated cape pinned across the shoulders (cape shader: outer cloth, lining, embroidered border). | `color`: outer hex (alias outer)<br>`lining`: hex<br>`length`: m or word waist|hip|thigh|knee|calf|ankle (default 1.2)<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word for the weave / embroidery (brocade_cloud, gold_clouds ...; alias embroidery)<br>`trim`: hex hint for the border colour<br>`clasp`: jade|bronze|gold|beast|#hex clasp at the throat<br>`collar`: stand | fur (rigid collar at the neck)<br>`fur`: white|wolf|grey|bear|cream (collar fur) |
| `soldier_cloak` | Pleated cloak mesh gathered at the shoulders (game shader sways it). | `color`: hex |
| `none` | No cloak. |  |
| `short_cape`<br>also: `short_cloak`, `short_mantle`, `mantle`, `cape_short`, `shoulder_cape`, `shoulder_mantle` | Short cloth-simulated cape (mantle) from the shoulders to the waist, hip or knee; flares with `flare`. Cao Cao's short cloak. | `color`: outer hex (alias outer)<br>`lining`: hex<br>`length`: m or waist|hip|thigh|knee|calf (default .6)<br>`flare`: hem width factor (1.0)<br>`width_top`: m<br>`width_bottom`: m<br>`clasp`: jade|bronze|gold|beast|#hex at the throat<br>`pattern`: texture set or word (brocade_cloud, cloud ...)<br>`trim`: hex (border colour hint)<br>`collar`: stand | fur | false |
| `half_cloak`<br>also: `half_cloak_left`, `cloak_left`, `left_half_cloak`, `half_cloak_right`, `cloak_right`, `right_half_cloak` | Half cloak: a cloth-simulated cape hanging from ONE shoulder only (side left|right) with a clasp at that shoulder. | `side`: left | right (default left)<br>`color`: outer hex<br>`lining`: hex<br>`length`: m or hip|thigh|knee|calf (default .85)<br>`clasp`: bronze|gold|jade|beast|#hex (default bronze)<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word<br>`flare`: hem width factor |
| `fur_cloak`<br>also: `wool_cloak_fur`, `wool_cloak`, `fur_collar_cloak`, `fur_collar`, `fur_cape`, `fur_trimmed_cloak`, `winter_cloak` | Wool cape with a heavy fur collar lying on the shoulders (Cai Wenji's grey wool cloak with white fur). hood 'down_on_shoulders' adds a rolled hood behind the neck. | `color`: wool hex<br>`lining`: hex<br>`trim`: fur hex tint (default natural)<br>`fur`: white|wolf|grey|bear|cream|sheepskin<br>`length`: m or word (default 1.0)<br>`hood`: down | down_on_shoulders | false<br>`clasp`: jade|bronze|gold|beast<br>`width_top`: m<br>`width_bottom`: m<br>`pattern`: texture set or word (default wool) |
| `banner_cape`<br>also: `banner_cloak`, `embroidered_cape`, `border_cape`, `brocade_cape` | Wide rectangular banner cape: a brocade-patterned sim cape with the embroidered border of the cape shader, hung from a stiff gilt rod with finials. | `color`: outer hex<br>`lining`: hex<br>`pattern`: texture set or word (default brocade_cloud)<br>`trim`: rod / finial hex<br>`length`: m or word (default 1.25)<br>`width`: m top (default .78)<br>`width_bottom`: m (default 1.0)<br>`rod`: bool (default true)<br>`clasp`: jade|bronze|gold|beast |
| `split_cape`<br>also: `armor_cape`, `armour_cape`, `split_armor_cape`, `two_panel_cape`, `twin_cape`, `back_panels` | Armor cape in two panels hanging from the shoulders with a gap down the spine, joined by a leather yoke strap. | `color`: outer hex<br>`lining`: hex<br>`length`: m or word (default .95)<br>`gap`: m between the panels (default .1)<br>`width`: m top of one panel<br>`pattern`: texture set or word<br>`trim`: yoke hex<br>`clasp`: jade|bronze|gold|beast |
| `hood_shawl`<br>also: `hooded_cloak`, `hood`, `shawl`, `hooded_shawl`, `hooded_cape` | Shoulder shawl / cowl draped over the neck and shoulders to mid back and chest (rigid, follows the chest). The hood itself is left to headgear: sets c.shared['hood_ok']; hood 'down' adds a rolled hood. | `color`: hex<br>`trim`: edge hex<br>`length`: m below the shoulder line (default .26)<br>`hood`: down | false (rolled hood behind the neck)<br>`pattern`: texture set (default linen)<br>`clasp`: jade|bronze|gold|beast |
| `scarf_tails`<br>also: `scarf`, `scarf_long`, `long_scarf`, `scarf_tails` | Long scarf: a rigid neck loop with a knot at the back of the left shoulder and two long cloth-simulated tails (ribbon cloth). | `color`: hex<br>`trim`: end stripe hex<br>`length`: m of the tails (default 1.05)<br>`width`: m (default .13)<br>`tails`: 1..3 (default 2)<br>`side`: back | left | right (knot position)<br>`pattern`: texture preset (default ribbon_stripe) |
| `sail_cape`<br>also: `sail`, `sail_cloak`, `stiff_cape`, `rectangular_cape`, `batten_cape`, `board_cape` | Gan Ning's stiff rectangular sail cape: a brocade panel standing off the back, two (or three) bamboo battens, rope ties at the neck, embroidered border (rigid, skinned to chest / spine1 / pelvis). | `color`: brocade tint hex<br>`lining`: inner face hex<br>`trim`: border + cord hex<br>`width`: m (0.9)<br>`height`: m (1.1)<br>`battens`: count 2..3<br>`stiff`: bool (true = flat panel, false = billowing)<br>`pattern`: preset of the brocade (brocade_wave default, any brocade_* / satin)<br>`border`: border preset (border_wave default) or false<br>`rope`: cord hex |
| `open_robe`<br>also: `outer_robe_open`, `robe_open`, `outer_robe`, `open_robe_calf`, `long_open_robe`, `coat`, `open_coat`, `surcoat`, `dahuan` | Long outer robe open at the front and split at the sides (Zhou Yu, Zhuge Liang): rigid back yoke, collar, lapels and hip yoke, three swinging skirt_panel sheets (front left, front right, back) and optional wide hanging sleeves (cloth sim). | `color`: robe hex<br>`lining`: lapel / hem accent hex<br>`trim`: edge hex<br>`length`: hem height: calf|ankle|knee|floor or 0.1..0.7 (fraction of the male height, 0.30 = calf)<br>`split_sides`: bool (true)<br>`sleeves`: bool, wide hanging sleeves (true)<br>`pattern`: brocade preset for the cloth (default silk jacquard)<br>`open`: half width of the front opening in radians (.62)<br>`ease`: extra hip width in m (.0) |
| `tattered_cloak`<br>also: `ragged_cloak`, `torn_cloak`, `tattered`, `ragged_cape`, `tattered_cape`, `beggar_cloak` | Ragged travelling cloak: cloth-sim sheets with the alpha-cut `tattered` texture (holes and frayed edge) over a short shoulder drape, rope tie at the throat. | `color`: tint hex (default the texture's dust brown)<br>`dark`: bool, darker weave<br>`length`: m (1.15)<br>`layers`: 1..2 (2 = long cloak over a short shoulder drape)<br>`clasp`: round clasp kind bronze|gold|jade|none (rope tie default)<br>`width`: bottom width m (1.5) |
| `feather_cloak`<br>also: `feather_robe`, `crane_down_robe`, `crane_robe`, `crane_cloak`, `feather_cape`, `feather_mantle`, `pheasant_cloak` | Cloak of overlapping feather cards (pheasant barred tan, or crane white with black tips), rows from the shoulders to the hem, wider and flared toward the hem; rigid, skinned to chest / spine1 / pelvis. | `kind`: pheasant | crane (default crane)<br>`color`: tint hex (default natural)<br>`length`: hem height fraction (.55)<br>`feather`: feather length m (.24)<br>`width`: feather width m (.075)<br>`collar`: bool, short collar of small feathers (true) |
| `brocade_wrap`<br>also: `brocade_robe_knotted_at_waist_hanging_behind`, `brocade_wrap`, `knotted_robe`, `waist_robe`, `robe_knotted`, `tied_robe` | Meng Huo: a brocade robe worn with the sleeves knotted at the waist so the body of the robe hangs behind like a torn cape (rolled waist band and knot, torn-edge cloth sheets, tassels). | `color`: robe hex<br>`pattern`: gold_scroll (default) or any brocade_* preset<br>`torn_edge`: bool (true)<br>`tassels`: bool (true)<br>`trim`: knot / tassel gold hex<br>`length`: m (.85) |
| `pelt_cloak`<br>also: `pelt`, `tiger_mantle`, `tiger_pelt_cloak`, `animal_pelt`, `fur_pelt`, `tiger_skin_mantle`, `beast_mantle`, `bear_pelt_cloak` | Animal pelt mantle over the shoulder(s): a draped hide from the back over the shoulder to the chest, snarling head with fangs on the chest, paws on the shoulder front and back, tail (Meng Huo: tiger over the LEFT shoulder). Rigid, skinned to chest. | `kind`: tiger | leopard | bear | wolf | white (default tiger)<br>`side`: left | right | both (default left)<br>`scale`: size factor (1.0)<br>`head`: bool (true)<br>`claw`: claw / fang material hex (bone) |

## headgear

Picture sheet: `docs/factory/img/slot_headgear_hats.jpg`

Picture sheet: `docs/factory/img/slot_headgear_helmets.jpg`

# Slot `headgear` (owner: headgear)

Tables are generated from the registry (the `doc=` and `options=` of each `@style` in `tools/blend/factory/slots/headgear*.py`). Sheets: `docs/factory/img/slot_headgear_*.jpg`.

Files: `hgkit.py` (fit kit: `K`, `norm`, `covers`), `headgear.py` (band_topknot, iron_helmet, none), `headgear_helmets.py`, `headgear_hats.py`, `headgear_women.py`, `headgear_alias.py` (the authors' words).

## Canonical vocabulary

| option | meaning | used by |
|---|---|---|
| `color` | main metal / cloth / lacquer tint (hex or palette key) | helmets, caps, bands |
| `metal` | gold or bronze trim colour (crowns, hairpins); for helmets it is read as `color` when `color` is absent | crowns, women, helmets |
| `trim` (alias `rim`) | edge band, rim ring, crest metal | helmets |
| `plume` | plume colour or `none`; `plume_kind` = `fall` (rises, falls back) / `flow` (streams back) / `brush` (square vertical brush) / `spike` (short stiff tuft) / `none`; `plume_len` metres | helmets |
| `wings` | `none` / `up` / `back`: fins at the sides of the bowl | general_helm |
| `flaps` (alias `ear_flaps`, `ear_guards`) | `down` / `up` / `none`: ear and cheek flaps | helmets, fur_hat |
| `curtain` | bool, lamellar neck curtain | helmets |
| `crest` | `none` / `plate` / `flame` front crest | general_helm, horned_helm, mask_helm |
| `horn` | `ox` / `ram` / `dragon` / `deer` | horned_helm |
| `beast` | `tiger` / `lion` / `wolf` | tiger_helm |
| `tails` / `tail_len` / `tail_color` / `swallow` | flying cloth tails (count, metres, colour, swallow-tail cut) | headband, yellow_turban |
| `ribbons` / `ribbon_len` | tails of caps | gauze_cap |
| `plaque` | `none` / `disc` / `gem` / `glyph` / `gold` | headband, gauze_cap |
| `plumes` / `plume_color` / `plume_len` | fan of feathers at the back of a band | headband |
| `size` | 0.8 to 1.5, scales a crown or a shell (a value below 0.5 is read as metres and converted) | crowns |
| `height` | metres of a cap or crest | gauze_cap, lunjin, official_crown, bamboo_hat |

`hgkit.norm(o)` turns the free-form words of the hero authors into these options (dict-valued `plume`, `feathers`, `tails`, `ribbons`, `pendants`, `gems`, `bells`, `plaque`, `crown`, `silk_tail`; words such as `pushed_back`, `folded_up`, `one_short_back`, `peach_blossom`, `front_plate`).

## Hair interplay

* Every style registers a class in `hair.COVERS` (and its aliases do too): `full` = helmets, hair shell and knot are not built (tails and braids still hang out); `cap` = cloth caps and crowns: thin hair shell, back hair stays; `none` = bands and ornaments.
* `guan_crown`, `gold_crown`, `pheasant_crown` (and `band_topknot`) build their own topknot and are in `hair.OWNS_KNOT`, so the hair slot builds no second knot.
* Fit: every shell is fitted by ray casts of `c.R_head` at the brow line (`K.rb`), the apex is raised by `c.shared["hair_top"]` (value from the hair slot).

## Motion

* Rigid parts (helmet, horns, plume locks, feathers, bead rows) are skinned 100 % to `head`. Neck curtains and the hood blend `head` to `neck`.
* Cloth entries (`c.cloth`, simulated in the game): flying tails of bands, wraps and caps (kind `ribbon`), the bead curtains of `mian_crown` (front and back, 7 pins each, `pearls` material), pearl strings of `phoenix_crown`, dangles of `hairpins` (kind `tassel`), the silk tail of `tiara`, rag strips of `rag_wrap`.


## Helmets (hide the hair: COVERS full)

| style | what | options | hair |
|---|---|---|---|
| `general_helm` | General's helmet: iron bowl with a brass rim, ridge, front crest (plate or flame), optional wings, ear or cheek flaps, neck curtain and plume. | `color`: metal hex<br>`trim`: hex<br>`plume`: hex or none<br>`plume_kind`: fall / flow / brush / spike / none<br>`plume_len`: m<br>`wings`: none / up / back<br>`flaps`: none / down / up<br>`curtain`: bool<br>`crest`: none / plate / flame<br>`visor`: bool<br>`size`: 0.9..1.2 | full |
| `flat_helm` | Flat-topped square iron cap with ear guards and straight neck flaps; short plume or brush (Xu Huang, Xiahou Dun). | `color`: hex<br>`trim`: hex (rim)<br>`plume`: hex<br>`plume_kind`: brush / spike / fall<br>`plume_len`: m<br>`flaps`: down / none<br>`size`:  | full |
| `peaked_cap` | Peaked iron cap: pointed bowl with a spike, brow peak and rolled cheek flaps; plain soldier-officer look. | `color`: hex<br>`trim`: hex<br>`plume`: hex or none<br>`plume_kind`: <br>`flaps`: down / up / none<br>`visor`: bool | full |
| `horned_helm` | Horned helmet: iron bowl with a pair of horns (ox, ram, dragon or deer), brow plate, cheek flaps and optional plume. | `horn`: ox / ram / dragon / deer<br>`color`: hex<br>`trim`: hex<br>`horn_color`: bone / dark / hex<br>`plume`: hex or none<br>`flaps`: down / up / none<br>`curtain`: bool | full |
| `tiger_helm` | Beast helmet: tiger (default), lion or wolf head; brow plate with the wang mark, ears, open-jaw cheek guards with fangs. | `beast`: tiger / lion / wolf<br>`color`: base hex<br>`trim`: gold hex<br>`ears`: 2<br>`jaws`: bool<br>`plume`: hex or none | full |
| `mask_helm` | Helmet with a face guard (menpo): iron bowl, cheek guards and a full face mask with eye slits and moustache lines, neck curtain. | `color`: hex<br>`trim`: hex<br>`mask`: iron / gold / bronze<br>`plume`: hex or none<br>`curtain`: bool<br>`crest`: none / plate / flame | full |
| `soldier_cone` | Soldier helmet: conical iron cap with a rim, short spike and a red tassel on top. | `color`: hex<br>`tassel`: hex or none<br>`flaps`: bool | full |
| `soldier_round` | Soldier helmet: round iron kettle cap with a brim ring, brow peak and a nape guard of leather. | `color`: hex<br>`tassel`: hex or none | full |
| `soldier_brim` | Soldier helmet: broad-brimmed iron hat (kettle hat) with a low crown, chin strap. | `color`: hex<br>`brim`: m extra width | full |
| `soldier_tassel` | Soldier helmet: rounded iron cap with a nape guard, cheek flaps and a big red tassel hanging from a spike. | `color`: hex<br>`tassel`: hex | full |
| `iron_helmet` | Round iron cap with brim ring, peak, neck curtain of plates and horsehair plume. | `color`: hex<br>`plume`: hex<br>`trim`: hex | full |

## Crowns on the topknot and plume crowns (own topknot: OWNS_KNOT)

| style | what | options | hair |
|---|---|---|---|
| `pheasant_crown` | Three-prong purple-gold hair crown (topknot through it) with two long banded pheasant-tail feathers arching up and curling forward (Lu Bu). | `metal`: hex<br>`base`: hex (cap)<br>`cords`: hex<br>`feather`: hex<br>`count`: feathers (2)<br>`length`: m (1.2)<br>`curl`: forward / back / out<br>`kind`: pheasant / crane | cap + own knot |
| `guan_crown` | Small gold guan crown on the topknot with a hairpin; optional tall front plate (flame, lotus), chin cord. | `metal`: hex<br>`plate`: none / flame / lotus / tall<br>`plate_height`: m<br>`size`: 0.8..1.4<br>`cord`: hex or none<br>`band`: hex or none<br>`gem`: hex | cap + own knot |
| `gold_crown` | Gem-inlaid crown on the topknot: a cup with pointed prongs and gems, a purple cap band (Meng Huo, kings). | `metal`: hex<br>`base`: hex<br>`gems`: count<br>`gem_color`: hex<br>`height`: m<br>`size`:  | cap + own knot |
| `band_topknot` | Forehead band, topknot with a gold crown and hairpin; two ribbon tails fly from the back. | `band`: hex<br>`trim`: hex<br>`hair`: hex<br>`tails`: bool | none + own knot |

## Court and cloth caps

| style | what | options | hair |
|---|---|---|---|
| `official_crown` | Court official crown: lacquered cap with a tall rising gold front crest, pendant jade beads at the ears, chin ties (Han official crown, Yuan Shao, Dong Zhuo). | `color`: lacquer hex<br>`metal`: gold hex<br>`height`: m crest<br>`front`: plain / chased / flame<br>`pendants`: count of jade beads<br>`plume`: bool<br>`size`:  | cap |
| `mian_crown` | Imperial mian crown: a flat rectangular board on a drum crown, tilted forward, with hanging bead strings front and back (cloth sim), side ties. | `color`: board hex<br>`metal`: hex<br>`strings`: count per side (7)<br>`string_len`: m<br>`bead`: hex<br>`board`: m length | cap |
| `gauze_cap` | Gauze cap (wusha) of officials and scholars: soft square cap, flat or slanted forward, optional front plaque, jade pin and ribbon tails (cloth). | `color`: hex (black)<br>`height`: m<br>`slant`: 0..0.8 forward lean<br>`top`: flat / round / stepped<br>`plaque`: hex or none<br>`pin`: jade / gold / none<br>`ribbons`: count<br>`ribbon_len`: m<br>`rim`: hex<br>`size`:  | cap |
| `lunjin` | Lunjin scarf (Zhuge Liang): soft square-topped high scarf with a gold-thread edge and two long tails behind the neck (cloth). | `color`: hex (off white)<br>`edge`: hex (gold)<br>`height`: m<br>`tails`: count<br>`tail_len`: m<br>`size`:  | cap |
| `skull_cap` | Tight skull cap (felt, leather or cloth) with a seam, rim and optional button or tuft. | `color`: hex<br>`rim`: hex or none<br>`button`: hex or none<br>`material`: cloth / leather / iron | cap |
| `turban` | Head wrap: layered cloth wound round the head with a knot (back, side or front) and a flying tail (cloth); optional iron brow band and clasp. | `color`: hex<br>`knot`: back / side / front / none<br>`tail`: none / short / flying / long<br>`brow_band`: none / iron / bronze<br>`clasp`: hex or none<br>`layers`: 3..6<br>`size`:  | cap |
| `hood` | Hood or cowl: cloth hood over the head falling to the collar, open face; optional point at the back. | `color`: hex<br>`lining`: hex<br>`point`: bool<br>`drop`: m below the chin | full |
| `fur_hat` | Fur hat or felt cap with a fur band and ear flaps (folded up or down), worn level or pushed back (Cai Wenji, northern look). | `color`: felt hex<br>`fur`: white / grey / wolf / bear / hex<br>`flaps`: up / down<br>`worn`: level / back<br>`size`:  | cap |

## Headbands and wraps

| style | what | options | hair |
|---|---|---|---|
| `headband` | Cloth headband: plain, brocade or white mourning band; optional plaque, studs, bells, a fan of plumes at the back, and flying tails (cloth). | `color`: hex<br>`width`: m<br>`thread`: hex<br>`plaque`: none / disc / gem / glyph<br>`plaque_color`: hex<br>`tails`: count<br>`tail_len`: m<br>`swallow`: bool<br>`studs`: count<br>`bells`: count<br>`plumes`: count of feathers<br>`plume_color`: hex<br>`plume_len`: m<br>`kind`: cloth / leather / iron / brocade<br>`glyph`: hex | none |
| `yellow_turban` | Yellow Turban headband with a black glyph and two long tails; optional small Taoist crown on the topknot (Zhang Jiao). | `color`: hex<br>`glyph`: hex<br>`tails`: count<br>`tail_len`: m<br>`crown`: bool<br>`crown_metal`: hex<br>`crown_trim`: hex | none |
| `rag_wrap` | Bandit's rags: an untidy cloth wrap with torn strips hanging at the back and one over the brow. | `color`: hex<br>`strips`: count | cap |

## Straw and bamboo

| style | what | options | hair |
|---|---|---|---|
| `bamboo_hat` | Conical bamboo hat (douli) with a chin strap. | `color`: tint hex<br>`brim`: m radius<br>`height`: m | cap |
| `straw_hat` | Wide straw hat: round low crown with a broad flat brim and a cloth band. | `color`: tint hex<br>`brim`: m radius<br>`band`: hex | cap |

## Women and ornament sets

| style | what | options | hair |
|---|---|---|---|
| `phoenix_crown` | Phoenix crown for noble women: gold circlet with a rising phoenix (wings, tail plumes), flower plates and pearl strings hanging at the temples (cloth sim). | `metal`: hex<br>`feather`: hex<br>`gem`: hex<br>`pearls`: count of strings<br>`size`: 0.8..1.3 | cap |
| `hairpins` | Hairpin set: long pins fanned through the bun, with dangling pearls or petals, optional jade bead, comb (peach blossom) and crescent pins. | `metal`: hex<br>`jade`: hex<br>`dangles`: hex<br>`pins`: count<br>`comb`: none / peach / plain / crescent<br>`size`: m (crescent)<br>`pearls`: count<br>`length`: m | none |
| `tiara` | Circlet: slim gold band with a raised front and studs (stars, beads), optional silk tail from the ponytail knot (cloth) and feathers. | `metal`: hex<br>`studs`: count<br>`stud_shape`: star / bead / gem<br>`silk`: hex or none<br>`silk_len`: m<br>`peak`: m | none |
| `floral_crown` | Wreath of flowers (peach, lotus, plum) round the head with leaves and a few hanging petals. | `flower`: hex<br>`leaf`: hex<br>`count`: flowers<br>`kind`: peach / lotus / plum<br>`metal`: hex | none |
| `feather_band` | Hammered bronze brow band with a small flame crest in front and tall feathers swept back from one side (Nanman warriors, Zhurong). | `metal`: hex<br>`feathers`: hex list<br>`count`: 3<br>`length`: m<br>`side`: left / right / both<br>`bead`: hex | none |

## Bare

| style | what | options | hair |
|---|---|---|---|
| `none` | Bare head. |  | none |

## Aliases: the authors' words

A hero block may use any of these words as `headgear.style` (or `helmet.type`); the options after the arrow are defaults, the author's own options win. The hair slot looks up the raw word in `hair.COVERS`, so every alias has the class of its target.

| word | builds | default options |
|---|---|---|
| `bandana` | `headband` | - |
| `bandit_rags` | `rag_wrap` | - |
| `bare` | `none` | - |
| `bare_head` | `none` | - |
| `beast_helm` | `tiger_helm` | - |
| `black_gauze_cap` | `gauze_cap` | height=0.12, slant=0.4, plaque=gold |
| `brimmed_helm` | `soldier_brim` | - |
| `brocade_headband` | `headband` | kind=brocade |
| `bronze_helm` | `general_helm` | color=#a8793a, wings=none, crest=none, plume=#6a1a14, plume_kind=brush, plume_len=0.1 |
| `brow_band_feathers` | `feather_band` | - |
| `brush_helm` | `flat_helm` | plume_kind=brush |
| `cap` | `skull_cap` | - |
| `circlet` | `tiara` | - |
| `conical_hat` | `bamboo_hat` | - |
| `conical_helm` | `soldier_cone` | - |
| `court_cap` | `gauze_cap` | height=0.1, slant=0.3 |
| `cowl` | `hood` | - |
| `crescent_hairpins` | `hairpins` | comb=crescent, pins=0 |
| `daoist_crown` | `yellow_turban` | crown=True, tails=0 |
| `daoist_hat` | `yellow_turban` | crown=True, tails=0, color=#1a1a1e |
| `deer_horn_helm` | `horned_helm` | horn=deer |
| `dented_iron_cap` | `skull_cap` | material=iron, color=#6a6a70 |
| `douli` | `bamboo_hat` | - |
| `dragon_horn_helm` | `horned_helm` | horn=dragon |
| `face_guard_helm` | `mask_helm` | - |
| `fan_jin` | `lunjin` | - |
| `feathered_brow_band` | `feather_band` | - |
| `felt_cap_fur` | `fur_hat` | - |
| `fenghuan_crown` | `phoenix_crown` | - |
| `flame_crest_helm` | `general_helm` | crest=flame, wings=none |
| `flat_cap` | `flat_helm` | - |
| `flat_topped_helm` | `flat_helm` | - |
| `flower_crown` | `floral_crown` | - |
| `fur_cap` | `fur_hat` | - |
| `fur_hat_northern` | `fur_hat` | fur=wolf, flaps=down |
| `fuzi_cap` | `gauze_cap` | height=0.15, top=flat, color=#2f5a3a, plaque=gold, ribbons=2, ribbon_len=0.2, slant=0.1 |
| `gauze_cap` | `gauze_cap` | - |
| `gem_crown_on_topknot` | `gold_crown` | - |
| `general_helmet` | `general_helm` | - |
| `gold_crown_flame` | `guan_crown` | plate=flame, plate_height=0.09 |
| `guan` | `guan_crown` | - |
| `guan_crown` | `guan_crown` | - |
| `hair_crown` | `guan_crown` | plate=none |
| `hair_ornaments` | `hairpins` | - |
| `hairpin_comb` | `hairpins` | comb=peach |
| `hairpin_set` | `hairpins` | comb=none, jade=#cfe8dc |
| `hairpins_pearls` | `hairpins` | dangles=#f6f0e8 |
| `han_civil_cap` | `gauze_cap` | height=0.055, top=round, pin=jade, ribbons=0, rim=#c8923a |
| `han_official_crown` | `official_crown` | - |
| `hat_bamboo` | `bamboo_hat` | - |
| `head_cloth` | `turban` | - |
| `head_wrap` | `turban` | - |
| `headband_crown` | `yellow_turban` | crown=True |
| `headscarf` | `turban` | - |
| `hood_cowl` | `hood` | - |
| `horned_helmet` | `horned_helm` | - |
| `imperial_crown` | `mian_crown` | - |
| `iron_brow_band` | `headband` | kind=iron, color=#8d96a4, width=0.03, tails=0 |
| `iron_cap` | `peaked_cap` | flaps=none, neck=False |
| `iron_helm` | `general_helm` | wings=none, crest=none |
| `jinxian_guan` | `gauze_cap` | height=0.16, slant=0.45, top=stepped, ribbons=0 |
| `kerchief` | `turban` | tail=short |
| `kettle_hat` | `soldier_brim` | - |
| `king_crown` | `gold_crown` | - |
| `lingzi_crown` | `pheasant_crown` | - |
| `lion_head_helm` | `tiger_helm` | beast=lion, plume=#f2f2ee |
| `lion_helm` | `tiger_helm` | beast=lion, plume=#f2f2ee |
| `lunjin_scarf` | `lunjin` | - |
| `masked_helm` | `mask_helm` | - |
| `mian` | `mian_crown` | - |
| `mourning_band` | `headband` | color=#e8e6de, tails=2, tail_len=0.5 |
| `no_helmet` | `none` | - |
| `official_cap` | `gauze_cap` | height=0.1, slant=0.3 |
| `opera_fuzi_cap` | `fuzi_cap` | - |
| `ox_horn_helm` | `horned_helm` | horn=ox |
| `peaked_iron_cap` | `peaked_cap` | - |
| `pheasant_tail_crown` | `pheasant_crown` | - |
| `phoenix` | `phoenix_crown` | - |
| `rags` | `rag_wrap` | - |
| `ram_horn_helm` | `horned_helm` | horn=ram |
| `red_headband` | `headband` | color=#b8321f |
| `red_plume_helm` | `general_helm` | wings=none, crest=none, plume=#c02018, plume_kind=flow, plume_len=0.3 |
| `round_helm` | `soldier_round` | - |
| `royal_crown` | `official_crown` | metal=#d4a82c |
| `scholar_cap_gauze` | `gauze_cap` | height=0.05, top=round, pin=jade, ribbons=2, ribbon_len=0.16 |
| `scholar_guan` | `guan_crown` | - |
| `silk_scarf` | `lunjin` | - |
| `skullcap` | `skull_cap` | - |
| `straw` | `straw_hat` | - |
| `studded_band` | `headband` | kind=leather, studs=9, tails=0 |
| `taoist_crown` | `yellow_turban` | crown=True, tails=0 |
| `tassel_helm` | `soldier_tassel` | - |
| `three_prong_crown` | `pheasant_crown` | - |
| `tiger_head` | `tiger_helm` | beast=tiger |
| `turban_wrap` | `turban` | - |
| `white_band` | `headband` | color=#e8e6de |
| `winged_helm` | `general_helm` | wings=up |
| `wolf_helm` | `tiger_helm` | beast=wolf |
| `wreath` | `floral_crown` | - |
| `yellow_turban_band` | `yellow_turban` | - |
| `zhou_yu_crown` | `guan_crown` | plate=flame, plate_height=0.09, cord=#8c1c2b |
| `zhuge_scarf` | `lunjin` | - |

## Author words found in the hero files (23 male and 6 female blocks, build test 2026-12-23)

`cao_cao` gauze_cap-like block (`type: gauze_cap`, shape slanted forward, plaque, ribbons dict), `dong_zhuo` han_official_crown, `gan_ning` brocade_headband (plumes dict, bells dict), `huang_gai` / `taishi_ci` head_wrap, `lu_bu` three_prong_crown (feathers dict), `lu_xun` scholar_cap_gauze, `meng_huo` gem_crown_on_topknot, `sun_ce` headband (plaque dict, tails dict), `sun_quan` tiger_head, `sun_shangxiang` circlet, `xiahou_dun` flat_cap, `zhang_jiao` headband_crown, `zhou_yu` guan_crown, `cai_wenji` felt_cap_fur, `da_qiao` hairpin_comb, `xiao_qiao` crescent_hairpins, `zhen_ji` hairpin_set. The later blocks (cao_ren general_helm, guan_yu flat_helm with plaque and ribbons, ma_chao tiger_helm lion, xu_huang flat_helm, zhuge_liang lunjin, huang_yueying headband, huang_zhong skull_cap, dian_wei dented_iron_cap) use canonical styles.

## Fit and clearance

* Brow ring radii come from 40 ray casts of `c.R_head` at the brow line, clamped to 0.08 to 0.125 m (scaled by the head size), then smoothed; the shells use `ellipse_prof` (dome), `band`, `flap` and `curtain` on that ring, so any avatar fits.
* Shell offsets (m): helmets 0.013 to 0.017 over the skull, cloth caps 0.008 + hair volume (`c.shared["hair_top"]`), hats and brims further out.
* Triangle cost (measured): helmets 1.5k to 4k, hats 0.5k to 3k, bead rows of mian_crown about 1k.

## Limits and known gaps

* Cloth sim entries (tails, bead curtains, dangles, strips) are written to the header only. The preview tools do not draw them, so only the game shows how they hang.
* The hair slot places its own knot for styles that are not in OWNS_KNOT; `hairpins` uses `c.shared["hair_knot"]` (z of the knot top) when it exists and the back of the crown otherwise.
* `mask_helm` covers the nose, cheeks and mouth with an eye slit; it is not a full demon mask.
* `iron_helmet` and `band_topknot` (first versions) are unchanged except for `COVERS` entries.

## Tests (2026-12-23, 02:00 to 03:20) and status

Verified by running (Blender, `tools/blend/slot_sheet.sh` pipeline with private copies of the script):
* All 34 styles (40 variants: horn types, beasts, plume kinds, band kinds) build without error on Male_Adult_09; head views at 3/4 were looked at: `docs/factory/img/slot_headgear_helmets.jpg` (17 helmets and plume crown) and `slot_headgear_hats.jpg` (23 crowns, caps, hats, headbands and the women's styles, all on a male head).
* The same 40 variants build without error on Male_Adult_03 and Female_Adult_05 (builds finished, 40 meshes each). Their renders were lost: another agent's `clean_tmp.sh` wiped `/tmp/slot_sheet` while the catalog was reading the meshes (SIGBUS), so these two bodies were NOT looked at. Use a private `SLOT_SHEET_ROOT` with `slot_sheet.py --tag` to avoid this.
* The 23 male and 5 of 6 female hero blocks of `data/heroes/*.json` (words as written by the authors) build without error. `sun_shangxiang` (`metal: "gold"`, a word instead of a hex) failed; fixed with `hgkit.WORDS`, not rebuilt afterwards.
* Head triangles measured on 7 helmets (Male_Adult_03): 2.4k to 3.9k, within the 8k budget.
* `tools/blend/pose_check.sh` with general_helm (wings up, flame crest, flowing plume) on the Guan Yu rig, move H3: the H3 side sheet and the JH front sheet were looked at; the helmet stays on the head and the plume streams back without visible clipping (L1 sheets written, not looked at; the neck curtain was not visible from these angles).

Not verified: cloth entries (tails, bead curtains, dangles) in motion; all styles with the real hair styles of `hair_styles.py` (the tests used the avatar hair); styles on Female_Adult_05 and Male_Adult_03 by eye; the plumes and women's sheets (no render finished in time).


| style | what | options |
|---|---|---|
| `band_topknot` (default) | Forehead band, topknot with a gold crown and hairpin; two ribbon tails fly from the back. | `band`: hex<br>`trim`: hex<br>`hair`: hex<br>`tails`: bool |
| `iron_helmet` | Round iron cap with brim ring, peak, neck curtain of plates and horsehair plume. | `color`: hex<br>`plume`: hex<br>`trim`: hex |
| `none`<br>also: `bare`, `bare_head`, `no_helmet` | Bare head. |  |
| `general_helm`<br>also: `iron_helm`, `red_plume_helm`, `winged_helm`, `general_helmet`, `flame_crest_helm`, `bronze_helm` | General's helmet: iron bowl with a brass rim, ridge, front crest (plate or flame), optional wings, ear or cheek flaps, neck curtain and plume. | `color`: metal hex<br>`trim`: hex<br>`plume`: hex or none<br>`plume_kind`: fall|flow|brush|spike|none<br>`plume_len`: m<br>`wings`: none|up|back<br>`flaps`: none|down|up<br>`curtain`: bool<br>`crest`: none|plate|flame<br>`visor`: bool<br>`size`: 0.9..1.2 |
| `flat_helm`<br>also: `flat_cap`, `flat_topped_helm`, `brush_helm` | Flat-topped square iron cap with ear guards and straight neck flaps; short plume or brush (Xu Huang, Xiahou Dun). | `color`: hex<br>`trim`: hex (rim)<br>`plume`: hex<br>`plume_kind`: brush|spike|fall<br>`plume_len`: m<br>`flaps`: down|none<br>`size`:  |
| `peaked_cap`<br>also: `peaked_iron_cap`, `iron_cap` | Peaked iron cap: pointed bowl with a spike, brow peak and rolled cheek flaps; plain soldier-officer look. | `color`: hex<br>`trim`: hex<br>`plume`: hex or none<br>`plume_kind`: <br>`flaps`: down|up|none<br>`visor`: bool |
| `horned_helm`<br>also: `ox_horn_helm`, `ram_horn_helm`, `dragon_horn_helm`, `deer_horn_helm`, `horned_helmet` | Horned helmet: iron bowl with a pair of horns (ox, ram, dragon or deer), brow plate, cheek flaps and optional plume. | `horn`: ox|ram|dragon|deer<br>`color`: hex<br>`trim`: hex<br>`horn_color`: bone|dark|hex<br>`plume`: hex or none<br>`flaps`: down|up|none<br>`curtain`: bool |
| `tiger_helm`<br>also: `tiger_head`, `lion_helm`, `lion_head_helm`, `wolf_helm`, `beast_helm` | Beast helmet: tiger (default), lion or wolf head; brow plate with the wang mark, ears, open-jaw cheek guards with fangs. | `beast`: tiger|lion|wolf<br>`color`: base hex<br>`trim`: gold hex<br>`ears`: 2<br>`jaws`: bool<br>`plume`: hex or none |
| `pheasant_crown`<br>also: `three_prong_crown`, `pheasant_tail_crown`, `lingzi_crown` | Three-prong purple-gold hair crown (topknot through it) with two long banded pheasant-tail feathers arching up and curling forward (Lu Bu). | `metal`: hex<br>`base`: hex (cap)<br>`cords`: hex<br>`feather`: hex<br>`count`: feathers (2)<br>`length`: m (1.2)<br>`curl`: forward|back|out<br>`kind`: pheasant|crane |
| `mask_helm`<br>also: `masked_helm`, `face_guard_helm` | Helmet with a face guard (menpo): iron bowl, cheek guards and a full face mask with eye slits and moustache lines, neck curtain. | `color`: hex<br>`trim`: hex<br>`mask`: iron|gold|bronze<br>`plume`: hex or none<br>`curtain`: bool<br>`crest`: none|plate|flame |
| `soldier_cone`<br>also: `conical_helm` | Soldier helmet: conical iron cap with a rim, short spike and a red tassel on top. | `color`: hex<br>`tassel`: hex or none<br>`flaps`: bool |
| `soldier_round`<br>also: `round_helm` | Soldier helmet: round iron kettle cap with a brim ring, brow peak and a nape guard of leather. | `color`: hex<br>`tassel`: hex or none |
| `soldier_brim`<br>also: `brimmed_helm`, `kettle_hat` | Soldier helmet: broad-brimmed iron hat (kettle hat) with a low crown, chin strap. | `color`: hex<br>`brim`: m extra width |
| `soldier_tassel`<br>also: `tassel_helm` | Soldier helmet: rounded iron cap with a nape guard, cheek flaps and a big red tassel hanging from a spike. | `color`: hex<br>`tassel`: hex |
| `guan_crown`<br>also: `guan_crown`, `zhou_yu_crown`, `scholar_guan`, `guan`, `hair_crown`, `gold_crown_flame` | Small gold guan crown on the topknot with a hairpin; optional tall front plate (flame, lotus), chin cord. | `metal`: hex<br>`plate`: none|flame|lotus|tall<br>`plate_height`: m<br>`size`: 0.8..1.4<br>`cord`: hex or none<br>`band`: hex or none<br>`gem`: hex |
| `gold_crown`<br>also: `gem_crown_on_topknot`, `king_crown` | Gem-inlaid crown on the topknot: a cup with pointed prongs and gems, a purple cap band (Meng Huo, kings). | `metal`: hex<br>`base`: hex<br>`gems`: count<br>`gem_color`: hex<br>`height`: m<br>`size`:  |
| `official_crown`<br>also: `han_official_crown`, `royal_crown` | Court official crown: lacquered cap with a tall rising gold front crest, pendant jade beads at the ears, chin ties (Han official crown, Yuan Shao, Dong Zhuo). | `color`: lacquer hex<br>`metal`: gold hex<br>`height`: m crest<br>`front`: plain|chased|flame<br>`pendants`: count of jade beads<br>`plume`: bool<br>`size`:  |
| `mian_crown`<br>also: `imperial_crown`, `mian` | Imperial mian crown: a flat rectangular board on a drum crown, tilted forward, with hanging bead strings front and back (cloth sim), side ties. | `color`: board hex<br>`metal`: hex<br>`strings`: count per side (7)<br>`string_len`: m<br>`bead`: hex<br>`board`: m length |
| `gauze_cap`<br>also: `gauze_cap`, `scholar_cap_gauze`, `fuzi_cap`, `official_cap`, `court_cap`, `black_gauze_cap`, `jinxian_guan`, `han_civil_cap` | Gauze cap (wusha) of officials and scholars: soft square cap, flat or slanted forward, optional front plaque, jade pin and ribbon tails (cloth). | `color`: hex (black)<br>`height`: m<br>`slant`: 0..0.8 forward lean<br>`top`: flat|round|stepped<br>`plaque`: hex or none<br>`pin`: jade|gold|none<br>`ribbons`: count<br>`ribbon_len`: m<br>`rim`: hex<br>`size`:  |
| `lunjin`<br>also: `lunjin_scarf`, `silk_scarf`, `zhuge_scarf`, `fan_jin` | Lunjin scarf (Zhuge Liang): soft square-topped high scarf with a gold-thread edge and two long tails behind the neck (cloth). | `color`: hex (off white)<br>`edge`: hex (gold)<br>`height`: m<br>`tails`: count<br>`tail_len`: m<br>`size`:  |
| `skull_cap`<br>also: `dented_iron_cap`, `skullcap`, `cap` | Tight skull cap (felt, leather or cloth) with a seam, rim and optional button or tuft. | `color`: hex<br>`rim`: hex or none<br>`button`: hex or none<br>`material`: cloth|leather|iron |
| `turban`<br>also: `head_wrap`, `kerchief`, `headscarf`, `head_cloth`, `turban_wrap` | Head wrap: layered cloth wound round the head with a knot (back, side or front) and a flying tail (cloth); optional iron brow band and clasp. | `color`: hex<br>`knot`: back|side|front|none<br>`tail`: none|short|flying|long<br>`brow_band`: none|iron|bronze<br>`clasp`: hex or none<br>`layers`: 3..6<br>`size`:  |
| `headband`<br>also: `brocade_headband`, `bandana`, `red_headband`, `mourning_band`, `white_band`, `studded_band`, `iron_brow_band` | Cloth headband: plain, brocade or white mourning band; optional plaque, studs, bells, a fan of plumes at the back, and flying tails (cloth). | `color`: hex<br>`width`: m<br>`thread`: hex<br>`plaque`: none|disc|gem|glyph<br>`plaque_color`: hex<br>`tails`: count<br>`tail_len`: m<br>`swallow`: bool<br>`studs`: count<br>`bells`: count<br>`plumes`: count of feathers<br>`plume_color`: hex<br>`plume_len`: m<br>`kind`: cloth|leather|iron|brocade<br>`glyph`: hex |
| `yellow_turban`<br>also: `headband_crown`, `taoist_crown`, `daoist_crown`, `daoist_hat`, `yellow_turban_band` | Yellow Turban headband with a black glyph and two long tails; optional small Taoist crown on the topknot (Zhang Jiao). | `color`: hex<br>`glyph`: hex<br>`tails`: count<br>`tail_len`: m<br>`crown`: bool<br>`crown_metal`: hex<br>`crown_trim`: hex |
| `hood`<br>also: `hood_cowl`, `cowl` | Hood or cowl: cloth hood over the head falling to the collar, open face; optional point at the back. | `color`: hex<br>`lining`: hex<br>`point`: bool<br>`drop`: m below the chin |
| `fur_hat`<br>also: `felt_cap_fur`, `fur_cap`, `fur_hat_northern` | Fur hat or felt cap with a fur band and ear flaps (folded up or down), worn level or pushed back (Cai Wenji, northern look). | `color`: felt hex<br>`fur`: white|grey|wolf|bear|hex<br>`flaps`: up|down<br>`worn`: level|back<br>`size`:  |
| `bamboo_hat`<br>also: `hat_bamboo`, `douli`, `conical_hat` | Conical bamboo hat (douli) with a chin strap. | `color`: tint hex<br>`brim`: m radius<br>`height`: m |
| `straw_hat`<br>also: `straw` | Wide straw hat: round low crown with a broad flat brim and a cloth band. | `color`: tint hex<br>`brim`: m radius<br>`band`: hex |
| `rag_wrap`<br>also: `bandit_rags`, `rags` | Bandit's rags: an untidy cloth wrap with torn strips hanging at the back and one over the brow. | `color`: hex<br>`strips`: count |
| `hairpins`<br>also: `hairpin_comb`, `hairpin_set`, `crescent_hairpins`, `hair_ornaments`, `hairpins_pearls` | Hairpin set: long pins fanned through the bun, with dangling pearls or petals, optional jade bead, comb (peach blossom) and crescent pins. | `metal`: hex<br>`jade`: hex<br>`dangles`: hex<br>`pins`: count<br>`comb`: none|peach|plain|crescent<br>`size`: m (crescent)<br>`pearls`: count<br>`length`: m |
| `phoenix_crown`<br>also: `phoenix`, `fenghuan_crown` | Phoenix crown for noble women: gold circlet with a rising phoenix (wings, tail plumes), flower plates and pearl strings hanging at the temples (cloth sim). | `metal`: hex<br>`feather`: hex<br>`gem`: hex<br>`pearls`: count of strings<br>`size`: 0.8..1.3 |
| `tiara`<br>also: `circlet` | Circlet: slim gold band with a raised front and studs (stars, beads), optional silk tail from the ponytail knot (cloth) and feathers. | `metal`: hex<br>`studs`: count<br>`stud_shape`: star|bead|gem<br>`silk`: hex or none<br>`silk_len`: m<br>`peak`: m |
| `floral_crown`<br>also: `flower_crown`, `wreath` | Wreath of flowers (peach, lotus, plum) round the head with leaves and a few hanging petals. | `flower`: hex<br>`leaf`: hex<br>`count`: flowers<br>`kind`: peach|lotus|plum<br>`metal`: hex |
| `feather_band`<br>also: `feathered_brow_band`, `brow_band_feathers` | Hammered bronze brow band with a small flame crest in front and tall feathers swept back from one side (Nanman warriors, Zhurong). | `metal`: hex<br>`feathers`: hex list<br>`count`: 3<br>`length`: m<br>`side`: left|right|both<br>`bead`: hex |

## extras

# extras styles (generated from the style registry, 2026-12-23)

Try one on a standard body: `tools/blend/slot_sheet.sh extras --view back --cols 6 --tag _x`. Author words are aliases (below each style).

| style | what | options | author words (aliases) | file |
|---|---|---|---|---|
| `sash_tails` | Sash tails at the hip that flutter (cloth sim): two by default, at the wearer's left hip (the Zhao Yun look). | `color`: hex<br>`length`: m of the shortest tail (.52)<br>`side`: left (default) | right (mirrored)<br>`count`: number of tails (2)<br>`ragged`: bool: torn cloth (tattered preset) | sash_tail, tails | extras.py |
| `none` | Nothing (effects that are done by the engine: breath cloud, orbiting talismans, breeze lift ...). |  | breath_cloud, breeze_lift, fuse_coil, hair_pin, no_extra, orbiting_talismans, pin, tunic | extras_alias.py |
| `quiver_back` | Leather quiver on the back with bronze mouth ring and bands, arrows with feather fletching sticking out over the right shoulder, strap over the left shoulder across the chest. | `color`: leather hex<br>`count`: number of arrows (7)<br>`fletching`: feather hex<br>`side`: right|left shoulder the arrows rise over (right)<br>`length`: m (0.55)<br>`strap`: bool (true) | arrow_quiver, quiver | extras_back.py |
| `quiver_hip` | Small leather quiver hanging at the right hip from the belt, tilted forward, arrows with fletching. | `color`: leather hex<br>`count`: number of arrows (5)<br>`fletching`: feather hex<br>`side`: right|left (right) |  | extras_back.py |
| `bow_back` | Recurve bow carried diagonally on the back, upper limb above the left shoulder, string, grip wrap and bone tips; optional small quiver. | `color`: bow hex (#4a3828)<br>`string`: string hex<br>`quiver`: small|true|false: small quiver low on the back<br>`length`: m (1.3)<br>`diagonal`: left_shoulder (default) | right_shoulder<br>`upper_limb_above_shoulder`: bool | bow, bow_on_back, longbow, quiver_bow, recurve | extras_back.py |
| `sheath` | Sword or saber scabbard (lacquer, bronze mouth, chape and bands) with a wrapped grip, guard and tassel, at the left hip, right hip or across the back (adds sockets hip_sheath / back_mount). | `at`: hip_l | hip_r | back (hip_l)<br>`length`: scabbard+hilt m (0.95)<br>`color`: lacquer hex (#1c1816)<br>`metal`: fittings hex<br>`cord`: grip wrap hex<br>`tassel`: tassel hex (#8c1c2b) or false | saber_sheath, scabbard, sword_back, sword_sheath | extras_back.py |
| `sheath_pair` | Two sheathed swords at the hips, pine-pattern gold fittings and jeweled scabbards (Meng Huo), tassel cords. | `color`: lacquer hex (#2a1410)<br>`metal`: fittings hex (#c9a13a)<br>`tassel`: hex<br>`length`: m (0.92)<br>`count`: 2 | pine_pattern_jeweled_swords, swords_hips, twin_sheaths, two_swords | extras_back.py |
| `back_flag` | One or two small banners on poles behind the shoulders, flag-colour cloth with gold trim and the hero's character `text` (one CJK glyph, from a macOS system font; falls back to a disc emblem). | `count`: 1 | 2 (2)<br>`color`: cloth hex or flag preset (#a82a1c)<br>`text`: single CJK character<br>`height`: panel height m (0.42)<br>`width`: m (0.3)<br>`pole`: pole hex<br>`trim`: edge hex<br>`glyph`: glyph hex | back_flags, banner_back, command_flag, flag, flag_back, flags, flags_back | extras_back.py |
| `war_drum_back` | War drum carried on the back: red lacquer barrel with studded rims, hide heads, two shoulder straps and crossed sticks. | `color`: lacquer hex (#9a2018)<br>`size`: drum diameter m (0.40)<br>`stick`: bool (true)<br>`metal`: rivet hex | drum, drum_back, war_drum | extras_back.py |
| `pelt` | Animal pelt (tiger, bear, leopard, wolf) hanging from the shoulders down the back with four paws, ragged hem and tail, or as an apron at the hip; fur texture presets. | `kind`: tiger | bear | leopard | wolf (tiger)<br>`at`: back | hip (back)<br>`side`: left | right: hip side (right)<br>`length`: m (0.85 back, 0.5 hip)<br>`tint`: hex multiplier for fur | bear_pelt, hide, pelt_back, pelt_hip, tiger_pelt | extras_back.py |
| `banner_frame` | Back-banner frame (kabuki style): a lacquered back plate with four poles fanning out behind the shoulders, each with a small swallow-tail flag (flag cloth, gold trim). | `color`: flag hex (#a82a1c)<br>`frame`: lacquer hex (#1c1816)<br>`trim`: hex<br>`count`: flags 4 (2 | 4 | 6)<br>`height`: m of the tallest pole above the shoulders (0.7)<br>`text`: optional glyph on every flag | back_banner_frame, flag_frame, lamellar_banner_frame | extras_back.py |
| `oil_cask_back` | Iron-hooped oil cask strapped behind the right shoulder, high on the back (Huang Gai): staved barrel, four hoops, bung, rope and leather straps over the shoulders; big silhouette that leaves the head free. | `size`: barrel length m (0.36; radius = 0.4 of it plus a 25 % boost)<br>`wood`: stave hex (#6a4a30)<br>`hoops`: hoop hex (#3c4046)<br>`straps`: strap hex (#2a211c)<br>`at`: behind_right_shoulder_high (default) | behind_left_shoulder_high | center<br>`silhouette`: true: enlarge by 25 % | barrel_back, cask_back, oil_barrel, oil_cask | extras_back.py |
| `flying_knives_back` | Five throwing knives in a fan on a leather rack at the back (Zhurong): leaf blades, wrapped grips with red cord tails, ring pommels; straps over the right shoulder. | `count`: knives (5)<br>`color`: grip cord hex (#8a1c18)<br>`blade`: blade tint hex<br>`spread`: fan half angle degrees (62)<br>`length`: knife length m (0.34) | flying_knives, knife_rack, knives_back, throwing_knives | extras_back.py |
| `chain_coil` | Iron chain coiled in several loops over one shoulder and across the chest down to the opposite hip (Gan Ning), optional bronze bells, a heavy ring at the shoulder. | `color`: chain hex (#c9ced4)<br>`metal`: chain hex (alias of color)<br>`side`: left | right shoulder (left); `at` left_shoulder / right_shoulder also read<br>`loops`: turns (3)<br>`bells`: bronze bells count (5) |  | extras_back.py |
| `chain_bandolier` | Heavy chain bandolier from the left shoulder to the right hip (Xiahou Dun): two parallel chains with a leather backing and a ring buckle. | `color`: chain hex (#5f656e)<br>`side`: left | right shoulder (left) | bandolier, chain_sash | extras_back.py |
| `sash` | Waist sash: a wrapped band with a side knot, cloth-simulated tails, optional jade pendant on a cord and a small buckle (tiger_head, lion_face, sun_disc, round). | `color`: hex or palette key<br>`edge`: hex trim line along the band<br>`side`: left | right | center (position of the knot and tails; also left_hip ...)<br>`tails`: int, or {count, side, length, trailing, flutter}<br>`count`: number of tails<br>`length`: m of the longest tail (default .55)<br>`width`: band height m (.075)<br>`ragged`: bool: torn tails (tattered cloth)<br>`scorched`: bool: dark burnt tails<br>`pendant`: jade | jade_seal | seal | ring | drop | none: rigid piece on a cord at the knot<br>`buckle`: tiger_head | lion_face | sun_disc | round, or {motif, color}<br>`off`: m clearance over the armor (.05)<br>`at`: waist (default) | hip | belt_sash, girdle, sash_knot, sash_with_pendant, waist_sash, waistband | extras_cloth.py |
| `cross_sash` | Diagonal strap across the chest (left shoulder to right hip, or mirrored), rigid band that follows the torso; optional studs (zither strap, baldric). | `color`: hex (strap)<br>`studs`: hex or true: round studs along the front<br>`across`: chest_diagonal (default)<br>`side`: left_shoulder_to_right_hip (default) | right_shoulder_to_left_hip<br>`width`: m (.07)<br>`off`: m clearance over the armor (.045)<br>`back`: bool: strap continues over the back (default true) | baldric, diagonal_sash, shoulder_strap, strap_diagonal, zither_strap | extras_cloth.py |
| `waist_ribbons` | Long ribbons that fly from the waist (cloth simulation), tied with small bows at the back hips. | `color`: hex<br>`count`: number of ribbons (2)<br>`length`: m (.9)<br>`width`: m (.05)<br>`side`: both (default) | left | right | belt_ribbons, girdle_ribbons, ribbons_waist | extras_cloth.py |
| `hair_ribbons` | Ribbons that fly from the back of the head (cloth simulation on the head bone), tied with a small bow. | `color`: hex<br>`count`: number of ribbons (2)<br>`length`: m (.95)<br>`width`: m (.04)<br>`height`: 0..1 where on the back of the head (.6)<br>`cords`: bool: thin cords instead of ribbons | crown_cords, head_ribbons, headband_tails, ribbons_hair | extras_cloth.py |
| `neck_scarf` | Short scarf wrapped round the neck with a side knot and one or two short cloth tails. | `color`: hex<br>`length`: m of the tails (.3 to .45)<br>`tails`: 1 or 2 (default 2)<br>`side`: left | right | center (knot position)<br>`thick`: m (.026) | scarf, scarf_short, short | extras_cloth.py |
| `pibo_scarf` | Long silk pibo scarf: wrapped neck ring, a stole falling over the chest from both sides of the neck and two long cloth tails behind the arms. | `color`: hex<br>`length`: m, total scarf length (1.9)<br>`width`: m (.12)<br>`tails`: cloth tail count behind (2) | scarf_long, shawl_scarf, silk_scarf | extras_cloth.py |
| `tassel` | Tassel (cord, knot and cloth-simulated fringe) hanging at the hips, belt, chest or back: sword cords, belt tassels. | `color`: hex<br>`count`: number (2: both hips)<br>`length`: m (.28)<br>`at`: hips (default) | belt | chest | back<br>`side`: left | right | both<br>`tassels`: same as count<br>`cord`: m of plain cord above the tassel (.07) | cords, hip_tassels, sword_cords, tassels | extras_cloth.py |
| `jade_pendant` | Jade pendants on cords with tassels, hanging from the belt (default; count 1 to 3) or round the neck over the chest. | `color`: jade tint hex (default natural green)<br>`count`: 1..3 pieces<br>`shape`: bi (disc) | ring | seal | drop | lion<br>`at`: belt (default) | neck | hip<br>`tassel`: tassel hex<br>`length`: m of the cord (.2)<br>`side`: left (default) | right | center | jade, jade_belt_pendants, jade_pendants, jade_seal, pendant, pendants | extras_cloth.py |
| `bell_string` | Bronze bells on a cord round the wrists (default), ankles, waist or one shoulder (with a tassel); rigid bells on the limb bone. | `at`: wrists (default) | ankles | waist | shoulder (a string or a list like ['wrists','ankles'])<br>`metal`: bronze (default) | silver | gold | hex<br>`count`: bells per ring (5)<br>`size`: bell radius m (.014)<br>`tassel`: hex tassel colour (shoulder bell-tassel)<br>`side`: right | left | both (shoulder only: right) | ankle_bells, bell, bell_tassel, bells, wrist_bells | extras_cloth.py |
| `wrist_lanyard` | Cord loop round one wrist with a knot and a short cloth tail (weapon lanyard). | `hand`: right (default) | left | both<br>`color`: hex<br>`length`: m of the tail (.25) | lanyard, wrist_cord, wrist_strap | extras_cloth.py |
| `talisman_strips` | Paper talisman strips (yellow paper, red seal cap and stroke marks) that hang from the belt and/or the forearms and flutter (cloth simulation). | `color`: paper hex (#f2d063)<br>`glyph`: seal hex (#9a1a10)<br>`count`: strips (6)<br>`length`: m (.4)<br>`at`: belt (default) | sleeves | belt_and_sleeves<br>`width`: m (.05)<br>`flutter`: bool (always on) | paper_talismans, talisman_strips_belt, talismans | extras_cloth.py |
| `prayer_beads` | Prayer beads: a long mala of 108 beads draped round the neck down to the belly with a large guru bead and a tassel, and/or a double wrap of beads on the wrists. | `at`: neck | wrist | both | waist<br>`count`: beads on the neck or waist string (default 108)<br>`color`: bead hex (default dark wood)<br>`tassel`: tassel hex (default red)<br>`drop`: m the string hangs below the neck at the chest (default .42)<br>`wrist_beads`: beads per wrist turn (default 10)<br>`wraps`: wrist turns (default 2) | beads, buddhist_beads, necklace_beads, rosary, wrist_beads | extras_wear.py |
| `belt_pouch` | Leather belt pouch with a flap, toggle and cord (kind pouch), a round herb pouch with a hanging root keepsake (herb) or a lacquered inkstone box with a lid (inkstone). | `kind`: pouch | herb | inkstone (default pouch)<br>`color`: hex<br>`at`: left | right | back | front (default left)<br>`keepsake`: danggui (herb pouch: a bunch of dried roots)<br>`trim`: hex studs and corner brass | coin_pouch, herb_pouch, inkstone_pouch, pouch, pouch_belt | extras_wear.py |
| `money_bag` | Drawstring money bag of cloth hanging from the belt by a cord, with tie ends. | `color`: hex (default dull red)<br>`at`: left | right | back | front (default right_back)<br>`size`: scale (1 = .15 m tall) | coin_bag, money_pouch, purse | extras_wear.py |
| `wine_gourd` | Calabash wine gourd (two bulbs, waist cord, wooden stopper, tassel) hanging at the hip on a cord. | `color`: gourd hex (default amber)<br>`at`: left | right | back | front_left ... (default left, slightly back)<br>`size`: scale (1 = .22 m tall)<br>`tassel`: tassel hex | calabash, gourd, hulu, water_gourd, wine_flask | extras_wear.py |
| `scroll` | Rolled scroll with wooden rollers and two cord ties: tied diagonally across the back with a body strap (lu_xun) or tucked at the belt; a command scroll has a red cord. | `at`: back | belt (default back)<br>`color`: cord / ribbon hex (default red)<br>`length`: m (default .46)<br>`diagonal`: bool: slanted on the back (default true)<br>`paper`: hex tint of the paper<br>`strap`: hex strap, back only (default dark leather) | command_scroll, rolled_scroll, scroll_back, scroll_belt, scroll_rolled | extras_wear.py |
| `bamboo_book` | Bamboo-slip book (jiance): twenty-odd bamboo slats rolled into a bundle, bound with two hemp cords and a hanging tie; at the belt or diagonally on the back. | `at`: belt | back (default belt)<br>`length`: slat length m (default .30)<br>`slats`: count (default 24)<br>`color`: cord hex | bamboo_slip_book, bamboo_slips, book, slip_book | extras_wear.py |
| `flute` | Bamboo xiao flute tucked diagonally behind the belt: node rings, finger holes, red lacquered ends and a hanging tassel. | `length`: m (default .35)<br>`tassel`: tassel hex<br>`at`: belt side: left | right | front (default right front)<br>`color`: hex tint of the bamboo (optional) | bamboo_flute, dizi, xiao | extras_wear.py |
| `belt_fan` | Fan tucked in the belt: a closed folding fan (bamboo ribs, silk tassel) or a round silk fan on a short handle (kind round). | `kind`: folding | round (default folding)<br>`color`: silk / paper hex<br>`at`: left | right | back (default right back)<br>`tassel`: hex | fan, feather_fan_belt, folding_fan | extras_wear.py |
| `belt_kegs` | Small iron-hooped kegs (powder or oil) hung from the belt on cords, in a row along the hip. | `count`: kegs (default 3)<br>`size`: keg height m (default .14)<br>`wood`: stave hex<br>`hoops`: hoop hex (default dark iron)<br>`side`: left | right | both (default left) | kegs, powder_kegs | extras_wear.py |
| `rope_belt` | Thick twisted rope belt wound twice round the waist, knotted at the front with two hanging ends; optional coil of fuse rope hanging at the hip. | `color`: rope hex (default hemp)<br>`fuse_coil`: hex of the coiled fuse rope (any value switches the coil on)<br>`turns`: 2<br>`coil_at`: left | right (default left) | belt_rope, fuse_rope, rope | extras_wear.py |
| `belt_buckle` | Large belt buckle plate on the front of the belt with a cast beast face (lion, tiger, dragon, ox: beast_relief atlas), or a sun disc with rays; with `metal` plus a jade colour it is a jade lion set in a gold frame. | `motif`: lion_face | tiger_head | dragon | ox | sun_disc | round (default lion_face)<br>`color`: plate hex (jade or metal tint)<br>`metal`: gold | bronze | jade | steel | hex (frame and relief)<br>`size`: half width m (default .048)<br>`side`: front | left | right | buckle, jade_lion_belt_buckle, lion_belt_buckle, lion_face, sun_disc, tiger_buckle, tiger_head | extras_wear.py |
| `bone_necklace` | Cord necklace hung with curved fangs, claws and bone pieces (a big central fang), tied with dark knots. | `count`: pieces (default 11)<br>`color`: bone hex tint (default ivory)<br>`cord`: cord hex (default black leather)<br>`drop`: m the centre piece hangs below the cord line (default .11)<br>`kind`: fang | claw | mixed (default mixed) | bone_beads, fang_necklace, tooth_necklace | extras_wear.py |
| `medallion` | Round medallion on a cord round the neck (hanging on the chest) or on the belt; rim, domed boss, eyelet and an optional tassel. | `metal`: gold | bronze | jade | steel | hex (default gold)<br>`at`: chest | belt (default chest)<br>`size`: radius m (default .045)<br>`cord`: cord hex (default red silk)<br>`tassel`: hex (optional) | amulet, chest_medallion, medal | extras_wear.py |
| `skull_trophy` | Small skull trophies (cranium, cheek bones, dark eye sockets, jaw with teeth) tied to the belt on short cords. | `count`: 1..3 (default 1)<br>`color`: bone hex tint<br>`at`: left | right | back_left ... (default left, slightly front)<br>`size`: scale (1 = .075 m high, default 1.3) | skull, skulls, trophy_skull | extras_wear.py |
| `feather_bundle` | Fan of tail feathers (pheasant) or crane flight feathers bound in a leather wrap and cord, at the back of the shoulders, over a shoulder or at the belt. | `kind`: pheasant | crane (default pheasant)<br>`at`: back | shoulder | belt (default back)<br>`side`: left | right (default right)<br>`count`: feathers (default 7)<br>`length`: m (default .42)<br>`color`: tint hex of the feather cards<br>`cord`: wrap cord hex | feather_tuft, feathers, plume_bundle | extras_wear.py |
| `fur_trim` | Fur trim pieces: a thick fur collar round the neck base, cuffs at the wrists, a hem ring round the skirt and/or fur pads over the shoulders. | `where`: collar | cuffs | hem | shoulders | list of these | all (default collar)<br>`fur`: white | wolf | bear | grey | cream | tiger | leopard | sheepskin (default white)<br>`tint`: hex multiplied on the fur (optional)<br>`thick`: scale (default 1)<br>`hem`: hem height of the reference male m (default .52) | fur_collar, fur_cuffs, fur_edge | extras_wear.py |

42 styles registered.


| style | what | options |
|---|---|---|
| `sash_tails` (default)<br>also: `sash_tail`, `tails` | Sash tails at the hip that flutter (cloth sim): two by default, at the wearer's left hip (the Zhao Yun look). | `color`: hex<br>`length`: m of the shortest tail (.52)<br>`side`: left (default) | right (mirrored)<br>`count`: number of tails (2)<br>`ragged`: bool: torn cloth (tattered preset) |
| `prayer_beads`<br>also: `beads`, `rosary`, `wrist_beads`, `buddhist_beads`, `necklace_beads` | Prayer beads: a long mala of 108 beads draped round the neck down to the belly with a large guru bead and a tassel, and/or a double wrap of beads on the wrists. | `at`: neck | wrist | both | waist<br>`count`: beads on the neck or waist string (default 108)<br>`color`: bead hex (default dark wood)<br>`tassel`: tassel hex (default red)<br>`drop`: m the string hangs below the neck at the chest (default .42)<br>`wrist_beads`: beads per wrist turn (default 10)<br>`wraps`: wrist turns (default 2) |
| `belt_pouch`<br>also: `pouch`, `pouch_belt`, `coin_pouch`, `herb_pouch`, `inkstone_pouch` | Leather belt pouch with a flap, toggle and cord (kind pouch), a round herb pouch with a hanging root keepsake (herb) or a lacquered inkstone box with a lid (inkstone). | `kind`: pouch | herb | inkstone (default pouch)<br>`color`: hex<br>`at`: left | right | back | front (default left)<br>`keepsake`: danggui (herb pouch: a bunch of dried roots)<br>`trim`: hex studs and corner brass |
| `money_bag`<br>also: `purse`, `coin_bag`, `money_pouch` | Drawstring money bag of cloth hanging from the belt by a cord, with tie ends. | `color`: hex (default dull red)<br>`at`: left | right | back | front (default right_back)<br>`size`: scale (1 = .15 m tall) |
| `wine_gourd`<br>also: `water_gourd`, `gourd`, `calabash`, `hulu`, `wine_flask` | Calabash wine gourd (two bulbs, waist cord, wooden stopper, tassel) hanging at the hip on a cord. | `color`: gourd hex (default amber)<br>`at`: left | right | back | front_left ... (default left, slightly back)<br>`size`: scale (1 = .22 m tall)<br>`tassel`: tassel hex |
| `scroll`<br>also: `scroll_back`, `command_scroll`, `scroll_belt`, `scroll_rolled`, `rolled_scroll` | Rolled scroll with wooden rollers and two cord ties: tied diagonally across the back with a body strap (lu_xun) or tucked at the belt; a command scroll has a red cord. | `at`: back | belt (default back)<br>`color`: cord / ribbon hex (default red)<br>`length`: m (default .46)<br>`diagonal`: bool: slanted on the back (default true)<br>`paper`: hex tint of the paper<br>`strap`: hex strap, back only (default dark leather) |
| `bamboo_book`<br>also: `bamboo_slips`, `slip_book`, `bamboo_slip_book`, `book` | Bamboo-slip book (jiance): twenty-odd bamboo slats rolled into a bundle, bound with two hemp cords and a hanging tie; at the belt or diagonally on the back. | `at`: belt | back (default belt)<br>`length`: slat length m (default .30)<br>`slats`: count (default 24)<br>`color`: cord hex |
| `flute`<br>also: `xiao`, `dizi`, `bamboo_flute` | Bamboo xiao flute tucked diagonally behind the belt: node rings, finger holes, red lacquered ends and a hanging tassel. | `length`: m (default .35)<br>`tassel`: tassel hex<br>`at`: belt side: left | right | front (default right front)<br>`color`: hex tint of the bamboo (optional) |
| `belt_fan`<br>also: `fan`, `folding_fan`, `feather_fan_belt` | Fan tucked in the belt: a closed folding fan (bamboo ribs, silk tassel) or a round silk fan on a short handle (kind round). | `kind`: folding | round (default folding)<br>`color`: silk / paper hex<br>`at`: left | right | back (default right back)<br>`tassel`: hex |
| `belt_kegs`<br>also: `kegs`, `powder_kegs` | Small iron-hooped kegs (powder or oil) hung from the belt on cords, in a row along the hip. | `count`: kegs (default 3)<br>`size`: keg height m (default .14)<br>`wood`: stave hex<br>`hoops`: hoop hex (default dark iron)<br>`side`: left | right | both (default left) |
| `rope_belt`<br>also: `rope`, `fuse_rope`, `belt_rope` | Thick twisted rope belt wound twice round the waist, knotted at the front with two hanging ends; optional coil of fuse rope hanging at the hip. | `color`: rope hex (default hemp)<br>`fuse_coil`: hex of the coiled fuse rope (any value switches the coil on)<br>`turns`: 2<br>`coil_at`: left | right (default left) |
| `belt_buckle`<br>also: `jade_lion_belt_buckle`, `lion_belt_buckle`, `buckle`, `lion_face`, `tiger_head`, `tiger_buckle`, `sun_disc` | Large belt buckle plate on the front of the belt with a cast beast face (lion, tiger, dragon, ox: beast_relief atlas), or a sun disc with rays; with `metal` plus a jade colour it is a jade lion set in a gold frame. | `motif`: lion_face | tiger_head | dragon | ox | sun_disc | round (default lion_face)<br>`color`: plate hex (jade or metal tint)<br>`metal`: gold | bronze | jade | steel | hex (frame and relief)<br>`size`: half width m (default .048)<br>`side`: front | left | right |
| `bone_necklace`<br>also: `tooth_necklace`, `fang_necklace`, `bone_beads` | Cord necklace hung with curved fangs, claws and bone pieces (a big central fang), tied with dark knots. | `count`: pieces (default 11)<br>`color`: bone hex tint (default ivory)<br>`cord`: cord hex (default black leather)<br>`drop`: m the centre piece hangs below the cord line (default .11)<br>`kind`: fang | claw | mixed (default mixed) |
| `medallion`<br>also: `medal`, `chest_medallion`, `amulet` | Round medallion on a cord round the neck (hanging on the chest) or on the belt; rim, domed boss, eyelet and an optional tassel. | `metal`: gold | bronze | jade | steel | hex (default gold)<br>`at`: chest | belt (default chest)<br>`size`: radius m (default .045)<br>`cord`: cord hex (default red silk)<br>`tassel`: hex (optional) |
| `skull_trophy`<br>also: `skull`, `trophy_skull`, `skulls` | Small skull trophies (cranium, cheek bones, dark eye sockets, jaw with teeth) tied to the belt on short cords. | `count`: 1..3 (default 1)<br>`color`: bone hex tint<br>`at`: left | right | back_left ... (default left, slightly front)<br>`size`: scale (1 = .075 m high, default 1.3) |
| `feather_bundle`<br>also: `feathers`, `feather_tuft`, `plume_bundle` | Fan of tail feathers (pheasant) or crane flight feathers bound in a leather wrap and cord, at the back of the shoulders, over a shoulder or at the belt. | `kind`: pheasant | crane (default pheasant)<br>`at`: back | shoulder | belt (default back)<br>`side`: left | right (default right)<br>`count`: feathers (default 7)<br>`length`: m (default .42)<br>`color`: tint hex of the feather cards<br>`cord`: wrap cord hex |
| `fur_trim`<br>also: `fur_collar`, `fur_cuffs`, `fur_edge` | Fur trim pieces: a thick fur collar round the neck base, cuffs at the wrists, a hem ring round the skirt and/or fur pads over the shoulders. | `where`: collar | cuffs | hem | shoulders | list of these | all (default collar)<br>`fur`: white | wolf | bear | grey | cream | tiger | leopard | sheepskin (default white)<br>`tint`: hex multiplied on the fur (optional)<br>`thick`: scale (default 1)<br>`hem`: hem height of the reference male m (default .52) |
| `sash`<br>also: `girdle`, `waist_sash`, `belt_sash`, `waistband`, `sash_with_pendant`, `sash_knot` | Waist sash: a wrapped band with a side knot, cloth-simulated tails, optional jade pendant on a cord and a small buckle (tiger_head, lion_face, sun_disc, round). | `color`: hex or palette key<br>`edge`: hex trim line along the band<br>`side`: left | right | center (position of the knot and tails; also left_hip ...)<br>`tails`: int, or {count, side, length, trailing, flutter}<br>`count`: number of tails<br>`length`: m of the longest tail (default .55)<br>`width`: band height m (.075)<br>`ragged`: bool: torn tails (tattered cloth)<br>`scorched`: bool: dark burnt tails<br>`pendant`: jade | jade_seal | seal | ring | drop | none: rigid piece on a cord at the knot<br>`buckle`: tiger_head | lion_face | sun_disc | round, or {motif, color}<br>`off`: m clearance over the armor (.05)<br>`at`: waist (default) | hip |
| `cross_sash`<br>also: `zither_strap`, `diagonal_sash`, `strap_diagonal`, `shoulder_strap`, `baldric` | Diagonal strap across the chest (left shoulder to right hip, or mirrored), rigid band that follows the torso; optional studs (zither strap, baldric). | `color`: hex (strap)<br>`studs`: hex or true: round studs along the front<br>`across`: chest_diagonal (default)<br>`side`: left_shoulder_to_right_hip (default) | right_shoulder_to_left_hip<br>`width`: m (.07)<br>`off`: m clearance over the armor (.045)<br>`back`: bool: strap continues over the back (default true) |
| `waist_ribbons`<br>also: `girdle_ribbons`, `belt_ribbons`, `ribbons_waist` | Long ribbons that fly from the waist (cloth simulation), tied with small bows at the back hips. | `color`: hex<br>`count`: number of ribbons (2)<br>`length`: m (.9)<br>`width`: m (.05)<br>`side`: both (default) | left | right |
| `hair_ribbons`<br>also: `crown_cords`, `head_ribbons`, `ribbons_hair`, `headband_tails` | Ribbons that fly from the back of the head (cloth simulation on the head bone), tied with a small bow. | `color`: hex<br>`count`: number of ribbons (2)<br>`length`: m (.95)<br>`width`: m (.04)<br>`height`: 0..1 where on the back of the head (.6)<br>`cords`: bool: thin cords instead of ribbons |
| `neck_scarf`<br>also: `short`, `scarf`, `scarf_short` | Short scarf wrapped round the neck with a side knot and one or two short cloth tails. | `color`: hex<br>`length`: m of the tails (.3 to .45)<br>`tails`: 1 or 2 (default 2)<br>`side`: left | right | center (knot position)<br>`thick`: m (.026) |
| `pibo_scarf`<br>also: `scarf_long`, `silk_scarf`, `shawl_scarf` | Long silk pibo scarf: wrapped neck ring, a stole falling over the chest from both sides of the neck and two long cloth tails behind the arms. | `color`: hex<br>`length`: m, total scarf length (1.9)<br>`width`: m (.12)<br>`tails`: cloth tail count behind (2) |
| `tassel`<br>also: `sword_cords`, `cords`, `hip_tassels`, `tassels` | Tassel (cord, knot and cloth-simulated fringe) hanging at the hips, belt, chest or back: sword cords, belt tassels. | `color`: hex<br>`count`: number (2: both hips)<br>`length`: m (.28)<br>`at`: hips (default) | belt | chest | back<br>`side`: left | right | both<br>`tassels`: same as count<br>`cord`: m of plain cord above the tassel (.07) |
| `jade_pendant`<br>also: `jade_belt_pendants`, `jade_pendants`, `pendants`, `jade_seal`, `pendant`, `jade` | Jade pendants on cords with tassels, hanging from the belt (default; count 1 to 3) or round the neck over the chest. | `color`: jade tint hex (default natural green)<br>`count`: 1..3 pieces<br>`shape`: bi (disc) | ring | seal | drop | lion<br>`at`: belt (default) | neck | hip<br>`tassel`: tassel hex<br>`length`: m of the cord (.2)<br>`side`: left (default) | right | center |
| `bell_string`<br>also: `bells`, `bell`, `wrist_bells`, `ankle_bells`, `bell_tassel` | Bronze bells on a cord round the wrists (default), ankles, waist or one shoulder (with a tassel); rigid bells on the limb bone. | `at`: wrists (default) | ankles | waist | shoulder (a string or a list like ['wrists','ankles'])<br>`metal`: bronze (default) | silver | gold | hex<br>`count`: bells per ring (5)<br>`size`: bell radius m (.014)<br>`tassel`: hex tassel colour (shoulder bell-tassel)<br>`side`: right | left | both (shoulder only: right) |
| `wrist_lanyard`<br>also: `lanyard`, `wrist_cord`, `wrist_strap` | Cord loop round one wrist with a knot and a short cloth tail (weapon lanyard). | `hand`: right (default) | left | both<br>`color`: hex<br>`length`: m of the tail (.25) |
| `talisman_strips`<br>also: `talismans`, `talisman_strips_belt`, `paper_talismans` | Paper talisman strips (yellow paper, red seal cap and stroke marks) that hang from the belt and/or the forearms and flutter (cloth simulation). | `color`: paper hex (#f2d063)<br>`glyph`: seal hex (#9a1a10)<br>`count`: strips (6)<br>`length`: m (.4)<br>`at`: belt (default) | sleeves | belt_and_sleeves<br>`width`: m (.05)<br>`flutter`: bool (always on) |
| `quiver_back`<br>also: `arrow_quiver`, `quiver` | Leather quiver on the back with bronze mouth ring and bands, arrows with feather fletching sticking out over the right shoulder, strap over the left shoulder across the chest. | `color`: leather hex<br>`count`: number of arrows (7)<br>`fletching`: feather hex<br>`side`: right|left shoulder the arrows rise over (right)<br>`length`: m (0.55)<br>`strap`: bool (true) |
| `quiver_hip` | Small leather quiver hanging at the right hip from the belt, tilted forward, arrows with fletching. | `color`: leather hex<br>`count`: number of arrows (5)<br>`fletching`: feather hex<br>`side`: right|left (right) |
| `bow_back`<br>also: `recurve`, `bow`, `quiver_bow`, `bow_on_back`, `longbow` | Recurve bow carried diagonally on the back, upper limb above the left shoulder, string, grip wrap and bone tips; optional small quiver. | `color`: bow hex (#4a3828)<br>`string`: string hex<br>`quiver`: small|true|false: small quiver low on the back<br>`length`: m (1.3)<br>`diagonal`: left_shoulder (default) | right_shoulder<br>`upper_limb_above_shoulder`: bool |
| `sheath`<br>also: `scabbard`, `sword_sheath`, `saber_sheath`, `sword_back` | Sword or saber scabbard (lacquer, bronze mouth, chape and bands) with a wrapped grip, guard and tassel, at the left hip, right hip or across the back (adds sockets hip_sheath / back_mount). | `at`: hip_l | hip_r | back (hip_l)<br>`length`: scabbard+hilt m (0.95)<br>`color`: lacquer hex (#1c1816)<br>`metal`: fittings hex<br>`cord`: grip wrap hex<br>`tassel`: tassel hex (#8c1c2b) or false |
| `sheath_pair`<br>also: `pine_pattern_jeweled_swords`, `two_swords`, `twin_sheaths`, `swords_hips` | Two sheathed swords at the hips, pine-pattern gold fittings and jeweled scabbards (Meng Huo), tassel cords. | `color`: lacquer hex (#2a1410)<br>`metal`: fittings hex (#c9a13a)<br>`tassel`: hex<br>`length`: m (0.92)<br>`count`: 2 |
| `back_flag`<br>also: `flag`, `flags`, `flag_back`, `command_flag`, `back_flags`, `flags_back`, `banner_back` | One or two small banners on poles behind the shoulders, flag-colour cloth with gold trim and the hero's character `text` (one CJK glyph, from a macOS system font; falls back to a disc emblem). | `count`: 1 | 2 (2)<br>`color`: cloth hex or flag preset (#a82a1c)<br>`text`: single CJK character<br>`height`: panel height m (0.42)<br>`width`: m (0.3)<br>`pole`: pole hex<br>`trim`: edge hex<br>`glyph`: glyph hex |
| `war_drum_back`<br>also: `drum`, `war_drum`, `drum_back` | War drum carried on the back: red lacquer barrel with studded rims, hide heads, two shoulder straps and crossed sticks. | `color`: lacquer hex (#9a2018)<br>`size`: drum diameter m (0.40)<br>`stick`: bool (true)<br>`metal`: rivet hex |
| `pelt`<br>also: `tiger_pelt`, `bear_pelt`, `pelt_back`, `pelt_hip`, `hide` | Animal pelt (tiger, bear, leopard, wolf) hanging from the shoulders down the back with four paws, ragged hem and tail, or as an apron at the hip; fur texture presets. | `kind`: tiger | bear | leopard | wolf (tiger)<br>`at`: back | hip (back)<br>`side`: left | right: hip side (right)<br>`length`: m (0.85 back, 0.5 hip)<br>`tint`: hex multiplier for fur |
| `banner_frame`<br>also: `lamellar_banner_frame`, `back_banner_frame`, `flag_frame` | Back-banner frame (kabuki style): a lacquered back plate with four poles fanning out behind the shoulders, each with a small swallow-tail flag (flag cloth, gold trim). | `color`: flag hex (#a82a1c)<br>`frame`: lacquer hex (#1c1816)<br>`trim`: hex<br>`count`: flags 4 (2 | 4 | 6)<br>`height`: m of the tallest pole above the shoulders (0.7)<br>`text`: optional glyph on every flag |
| `oil_cask_back`<br>also: `oil_cask`, `cask_back`, `barrel_back`, `oil_barrel` | Iron-hooped oil cask strapped behind the right shoulder, high on the back (Huang Gai): staved barrel, four hoops, bung, rope and leather straps over the shoulders; big silhouette that leaves the head free. | `size`: barrel length m (0.36; radius = 0.4 of it plus a 25 % boost)<br>`wood`: stave hex (#6a4a30)<br>`hoops`: hoop hex (#3c4046)<br>`straps`: strap hex (#2a211c)<br>`at`: behind_right_shoulder_high (default) | behind_left_shoulder_high | center<br>`silhouette`: true: enlarge by 25 % |
| `flying_knives_back`<br>also: `throwing_knives`, `knives_back`, `flying_knives`, `knife_rack` | Five throwing knives in a fan on a leather rack at the back (Zhurong): leaf blades, wrapped grips with red cord tails, ring pommels; straps over the right shoulder. | `count`: knives (5)<br>`color`: grip cord hex (#8a1c18)<br>`blade`: blade tint hex<br>`spread`: fan half angle degrees (62)<br>`length`: knife length m (0.34) |
| `chain_coil` | Iron chain coiled in several loops over one shoulder and across the chest down to the opposite hip (Gan Ning), optional bronze bells, a heavy ring at the shoulder. | `color`: chain hex (#c9ced4)<br>`metal`: chain hex (alias of color)<br>`side`: left | right shoulder (left); `at` left_shoulder / right_shoulder also read<br>`loops`: turns (3)<br>`bells`: bronze bells count (5) |
| `chain_bandolier`<br>also: `bandolier`, `chain_sash` | Heavy chain bandolier from the left shoulder to the right hip (Xiahou Dun): two parallel chains with a leather backing and a ring buckle. | `color`: chain hex (#5f656e)<br>`side`: left | right shoulder (left) |
| `none`<br>also: `breath_cloud`, `breeze_lift`, `orbiting_talismans`, `pin`, `hair_pin`, `fuse_coil`, `tunic`, `no_extra` | Nothing (effects that are done by the engine: breath cloud, orbiting talismans, breeze lift ...). |  |

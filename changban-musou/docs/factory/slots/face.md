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

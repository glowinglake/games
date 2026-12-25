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

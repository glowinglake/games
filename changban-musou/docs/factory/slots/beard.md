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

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

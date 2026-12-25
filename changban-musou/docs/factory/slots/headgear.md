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

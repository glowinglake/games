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

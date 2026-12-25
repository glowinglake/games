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

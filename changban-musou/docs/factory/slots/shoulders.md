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

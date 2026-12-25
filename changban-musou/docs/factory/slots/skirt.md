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

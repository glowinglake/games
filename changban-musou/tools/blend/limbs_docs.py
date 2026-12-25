"""Writes docs/factory/slots/{shoulders,arms,skirt,legs}.md from the style registry (docstrings, options, aliases).  Run in Blender:
  tools/slot.sh blender --background --factory-startup --python tools/blend/limbs_docs.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import bpy                                  # inside Blender
except ImportError:                             # plain python3: stub the Blender modules (the registry only needs the decorators)
    from unittest import mock
    for m in ("bpy", "mathutils", "mathutils.bvhtree", "mathutils.kdtree", "bmesh", "mathutils.geometry", "mathutils.noise", "bpy_extras", "bpy_extras.object_utils"): sys.modules[m] = mock.MagicMock()
from factory import slots                                                   # noqa: E402
slots.load_all()
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
INTRO = {
    "shoulders": "Silhouette first: beast heads, plates, spikes, flares, flaps, mantles, collars.  Every style takes `side: both|left|right`; for different gear on each side use `mixed` with `left` / `right` dicts (or just write `left` / `right` and no style: it is inferred).",
    "arms": "Bracers, gauntlets, sleeves, gloves, wraps and jewelry.  Add-ons that work in every style: `gloves`, `rings`, `bangles`, `finger_ring`, `thumb_ring`, `wrist_bells`, `cuff_fur`.  Bare arms: `arms.bare: true` or `arms.sleeve: none` (also per side with `left` / `right`): the body slot then shows skin.",
    "skirt": "Length is the hem height as a fraction of the reference male (ankle 0.16, calf 0.30, knee 0.44, mid_thigh 0.62, short 0.70) or one of those words.  `robe_only` is extended: with layers / slit / fur_hem / inner / hem / veil it builds the layered women's skirt.",
    "legs": "`boots` accepts a kind word (soft riding tall knee fur upturned hawk iron rope platform steel_edged) or a dict {type, color, toe_cap, ankle_bells, fur, height, thick, sole}.  `greaves`, `knee`, `cuisses`, `wraps` and trouser `fit` work in the composite styles.  Bare feet: `legs.feet: bare` or style `barefoot`; bare legs: style `bare_legs`.",
}
WISH = {
 "shoulders": """| hero (brief) | wish | built as |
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
""",
 "arms": """| hero (brief) | wish | built as |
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
""",
 "skirt": """| hero (brief) | wish | built as |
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
""",
 "legs": """| hero (brief) | wish | built as |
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
""",
}
for slot in ("shoulders", "arms", "skirt", "legs"):
    reg = slots.REG[slot]; al = slots.ALIAS.get(slot, {})
    L = [f"# {slot} styles", "", INTRO[slot], "", "| style | what | options | module |", "|---|---|---|---|"]
    for k, v_ in reg.items():
        if k == "_default": continue
        fn, doc, opts = v_
        o = "<br>".join(f"`{a}`: {b}" for a, b in opts.items())
        L.append(f"| `{k}`{' (default)' if reg.get('_default') == k else ''} | {doc} | {o} | {fn.__module__.split('.')[-1]} |")
    L += ["", "## Aliases (words the hero authors used; built as the style with these default options)", "", "| word | style | defaults |", "|---|---|---|"]
    for k, v in sorted(al.items()):
        L.append(f"| `{k}` | `{v['style']}` | {', '.join(f'{a}={b}' for a, b in v.items() if a != 'style')} |")
    L += ["", "## Requests of the hero authors and the style that builds them", "", WISH[slot]]
    L += [f"Sheet: `docs/factory/img/slot_{slot}.jpg`  (`tools/blend/slot_sheet.sh {slot} --view torso --cols 6`)", ""]
    open(os.path.join(ROOT, "docs", "factory", "slots", f"{slot}.md"), "w").write("\n".join(L))
    print("DOC", slot, len([k for k in reg if k != "_default"]), "styles", len(al), "aliases")

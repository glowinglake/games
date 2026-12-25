# Art director report (art), 2026-12-23

Scope: look of all 36 heroes (cards, turntables, silhouettes). Marks 1 to 10: S silhouette, F face, C costume, K color, D dignity. Goal: every mark at least 7.

## Shared fixes (done 03:35)
| defect | fix | files |
|---|---|---|
| fat pink/cream belt tubes | flat woven belt: sash (ribbon/brocade texture, gilt edge lines, folded knot with two tails) or leather (black/brown, gilt plaques, framed buckle) | tools/blend/factory/slots/belts.py, torso_kit.py belt(), torso.py _belt() |
| plain grey apron / skirt / undershirt | brocade apron (gold thread) + embroidered hem strip; tone-on-tone brocade robe; hem strip on robes; sleeves and trousers woven (not plain linen) | slots/art_cloth.py, skirt.py, limbs_skirt.py, body.py |
| same grey slippers | real boots (turned cuff, toe, sole) from limbs_legs for the `greaves` style; default boot leather darker | legs.py, body.py |
| capes and sash tails missing in card/turntable | static hanging cloth (cape cone with lining, ribbons, sash tails fan sideways) drawn from the posed pins | tools/preview/card_cloth.py, hero_card.py |
| overexposed skin | larger softer key, rims 40 % weaker, AgX base contrast | hero_card.py |
| same pose everywhere | 8 presets (stride lunge proud advance look_back horse crouch mirror); polearm heroes get a preset aim | tools/preview/card_poses.py |
| two round mirrors = bra | one central breast mirror (option `mirrors: "two"` brings the old look back) | torso.py |
| non East Asian faces | male bodies only Male_Adult_09, Male_Adult_10, Business_Male_02; female Female_Adult_03/05/11/12/02 | hero json `body.avatar` |
| scarce Blender slots | `tools/preview/art_batch.py` builds + renders many heroes in one Blender process | art_batch.py |

## Marks (updated often)
| id | S | F | C | K | D | open points |
|---|---|---|---|---|---|---|
| zhao_yun | | | | | | |

## Open points (global)
- only 3 male East Asian base faces: vary by age, shape, brows, beard

# Female looks (hero factory)

Files (new, self contained; nothing of the other slot modules was edited except one word each in `slots/__init__.py` MODULES: `female_dress`, `female_shoes`):

| file | what |
|---|---|
| `tools/blend/factory/slots/female_dress.py` | torso styles fitted to the female contour (fine radius field: bust, waist and hips are followed, nothing pokes through; neck ring blends in above the shoulder line) |
| `tools/blend/factory/slots/female_shoes.py` | flat women's footwear + `flatten_feet` (hooked into `body.shape`): Rocketbox women stand in a high-heel pose, the foot is rotated flat about the ankle (mesh, toe joint and foot/toe rest bases together) |
| `tools/blend/female_sheet.py` | one Blender process builds several appearance blocks and renders them side by side (look at every style before release) |

```
tools/slot.sh blender --background --factory-startup --python tools/blend/female_sheet.py -- /tmp/out.jpg --view three_quarter|front|side|torso --size 650 a=spec.json b=hero:zhen_ji
# spec.json = {"app": {appearance block}, "height": 0.97}; slots left out are built bare (face skipped), --full uses the zhao_yun defaults
```

## Torso styles (slot `torso`)
Common options: `color` (outer cloth or plate), `under` (robe), `collar`, `trim`, `cord`, `belt`, `fur`, `collar_height` low|mid|high, `quilting`, `length` hip|knee. `coverage` and other free words are ignored.

| style | for | what |
|---|---|---|
| `dance_corselet` | zhen_ji | white crossed robe, five overlapping pearl lacquer plate rows over waist and bust, stand collar, wide sash with bow and tails |
| `silk_bodice` | da_qiao | crossed collar (right over left), lacquered rib band (option `band`), narrow belt with bow |
| `padded_coat` | cai_wenji | quilted coat (diamond), fur lapels and thick fur collar, leather belt with buckle; alias `quilted_jacket` (hip length, xiao_qiao) |
| `court_dress` | queens, court ladies | three graded crossed collars, high sash under the bust, long front panel; alias `scholar_hanfu` |
| `archer_cuirass` | sun_shangxiang, huang_yueying | fitted lacquered light cuirass over a long-sleeved shirt, shoulder straps, no chest mirrors |
| `inventor_coat` | huang_yueying | long work coat, wide collar, button row, pockets, strap, tool belt |
| `southern_queen` | zhurong | leather bodice with fur edges, feather collar, bone studs, sash |

## Footwear (slot `legs`, prefix `women_` because `limbs_legs.py` owns the plain names as aliases)
`women_soft_shoes`, `women_soft_boots` (option `height`, `cuff`), `women_felt_boots` (option `fur_cuff`), `women_fur_boots`, `women_riding_boots`, alias `women_ankle_boots`.
Options: `boot` (colour), `toe_cap`, `sole`. All have a flat sole. `body.heels: true` keeps the original high-heel pose.

## Status (03:15, 2026-12-23)
* Looked at in renders (bare body, three quarter, torso, side): dance_corselet, silk_bodice, padded_coat (shape fits bust and waist; plates, fur collar and rib band still plain), women_soft_shoes (flat, Female_Adult_03).
* Written but NEVER run (not even built; the Blender queue was full for 25 minutes): court_dress, scholar_hanfu, archer_cuirass, inventor_coat, southern_queen, quilted_jacket.
* Not good yet (torn shaft/toe on Female_Adult_12): women_soft_boots, women_felt_boots, women_fur_boots, women_riding_boots. Use the limbs team `boots` style or women_soft_shoes until fixed.
* flatten_feet: found -44.4 degrees on Female_Adult_03, _09 and _12 (same rig). Foot and toe REST bases are rotated with it; a boot style fitted to the old pose has to be re-checked.

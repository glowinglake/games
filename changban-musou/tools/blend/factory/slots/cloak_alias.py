"""Author words for cloaks (hero JSON briefs) -> canonical styles.  slots.alias(slot, free-form name, canonical style, **default options)."""
from . import alias

_A = lambda names, style, **kw: [alias("cloak", n, style, **kw) for n in names.split()]
_A("long_cape cloak long_cloak cape_long mantle_long great_cape", "cape")
_A("short_cloak short_mantle mantle cape_short shoulder_cape shoulder_mantle", "short_cape")
_A("half_cloak_left cloak_left left_half_cloak", "half_cloak", side="left")
_A("half_cloak_right cloak_right right_half_cloak", "half_cloak", side="right")
_A("wool_cloak_fur wool_cloak fur_collar_cloak fur_collar fur_cape fur_trimmed_cloak winter_cloak", "fur_cloak")
_A("ragged_cloak torn_cloak tattered ragged_cape tattered_cape beggar_cloak", "tattered_cloak")
_A("feather_robe crane_down_robe crane_robe crane_cloak feather_cape feather_mantle", "feather_cloak", kind="crane")
_A("pheasant_cloak", "feather_cloak", kind="pheasant")
_A("outer_robe_open robe_open outer_robe open_robe_calf long_open_robe coat open_coat surcoat dahuan", "open_robe")
_A("sail sail_cloak stiff_cape rectangular_cape batten_cape board_cape", "sail_cape")
_A("banner_cloak embroidered_cape border_cape brocade_cape", "banner_cape")
_A("hooded_cloak hood shawl hooded_shawl hooded_cape", "hood_shawl")
_A("scarf scarf_long long_scarf scarf_tails", "scarf_tails")
_A("pelt tiger_mantle tiger_pelt_cloak animal_pelt fur_pelt tiger_skin_mantle beast_mantle", "pelt_cloak")
_A("bear_pelt_cloak", "pelt_cloak", kind="bear")
_A("armor_cape armour_cape split_armor_cape two_panel_cape twin_cape back_panels", "split_cape")
_A("brocade_robe_knotted_at_waist_hanging_behind brocade_wrap knotted_robe waist_robe robe_knotted tied_robe", "brocade_wrap")

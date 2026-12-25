"""Author words for extras (hero JSON briefs) -> canonical styles.  Also registers `none` for effects that are not geometry (breath clouds, orbiting talismans ...).
NOTE: build.normalise keeps `style` over `type`: an entry {"type": "bow_on_back", "style": "recurve"} arrives as style "recurve"; such sub-styles are aliased too."""
from . import style, alias


@style("extras", "none", doc="Nothing (effects that are done by the engine: breath cloud, orbiting talismans, breeze lift ...).")
def no_extra(c, o): pass


def _A(names, st, **kw):
    for n in names.split(): alias("extras", n, st, **kw)


_A("breath_cloud breeze_lift orbiting_talismans pin hair_pin fuse_coil tunic no_extra", "none")
# waist and sashes
_A("girdle waist_sash belt_sash waistband sash_with_pendant sash_knot", "sash")
_A("zither_strap diagonal_sash strap_diagonal shoulder_strap baldric", "cross_sash")
_A("sword_cords cords hip_tassels tassels", "tassel", count=2)
_A("jade_belt_pendants jade_pendants pendants jade_seal pendant jade", "jade_pendant")
_A("beads rosary wrist_beads buddhist_beads necklace_beads", "prayer_beads")
_A("pouch pouch_belt coin_pouch", "belt_pouch")
_A("herb_pouch", "belt_pouch", kind="herb")
_A("inkstone_pouch", "belt_pouch", kind="inkstone")
_A("purse coin_bag money_pouch", "money_bag")
_A("water_gourd gourd calabash hulu wine_flask", "wine_gourd")
_A("scroll_back command_scroll scroll_belt scroll_rolled rolled_scroll", "scroll")
_A("bamboo_slips slip_book bamboo_slip_book book", "bamboo_book")
_A("xiao dizi bamboo_flute", "flute")
_A("fan folding_fan feather_fan_belt", "belt_fan")
_A("kegs powder_kegs", "belt_kegs")
_A("rope fuse_rope belt_rope", "rope_belt")
_A("jade_lion_belt_buckle lion_belt_buckle buckle lion_face", "belt_buckle")
_A("tiger_head tiger_buckle", "belt_buckle", motif="tiger_head")
_A("sun_disc", "belt_buckle", motif="sun_disc")
_A("tooth_necklace fang_necklace bone_beads", "bone_necklace")
_A("medal chest_medallion amulet", "medallion")
_A("skull trophy_skull skulls", "skull_trophy")
_A("feathers feather_tuft plume_bundle", "feather_bundle")
_A("bandolier chain_sash", "chain_bandolier")
_A("talismans talisman_strips_belt paper_talismans", "talisman_strips")
_A("lanyard wrist_cord wrist_strap", "wrist_lanyard")
_A("fur_collar fur_cuffs fur_edge", "fur_trim")
# cloth-simulated
_A("scarf_long silk_scarf shawl_scarf", "pibo_scarf")
_A("short scarf scarf_short", "neck_scarf")
_A("crown_cords head_ribbons ribbons_hair headband_tails", "hair_ribbons")
_A("girdle_ribbons belt_ribbons ribbons_waist", "waist_ribbons")
_A("bells bell wrist_bells ankle_bells bell_tassel", "bell_string")
_A("sash_tail tails", "sash_tails")
# back and weapons
_A("recurve bow quiver_bow bow_on_back longbow", "bow_back")
_A("arrow_quiver quiver", "quiver_back")
_A("scabbard sword_sheath saber_sheath sword_back", "sheath")
_A("pine_pattern_jeweled_swords two_swords twin_sheaths swords_hips", "sheath_pair")
_A("flag flags flag_back command_flag back_flags flags_back banner_back", "back_flag")
_A("drum war_drum drum_back", "war_drum_back")
_A("tiger_pelt bear_pelt pelt_back pelt_hip hide", "pelt")
_A("lamellar_banner_frame back_banner_frame flag_frame", "banner_frame")
_A("oil_cask cask_back barrel_back oil_barrel", "oil_cask_back")
_A("throwing_knives knives_back flying_knives knife_rack", "flying_knives_back")

"""Named presets: `"preset": "<name>"` in a model block starts from one of these; the block's own keys override them (deep merge).
Every preset is a complete model block.  `python weapon_factory.py -- --list-presets` prints the names.  See docs/factory/WEAPONS.md."""

# colour sets (role -> hex), reused below
RED = {"wrap": "#8e1b17", "tassel": "#c02a1c", "lacquer": "#4a0b08", "cloth": "#b01c14"}
BLUE = {"wrap": "#1c3f7a", "tassel": "#2a56b0", "lacquer": "#0f2548", "cloth": "#1f4aa0"}
GREEN = {"wrap": "#1f5a3a", "tassel": "#2c8a50", "lacquer": "#0e2d1c", "cloth": "#2a7a48"}
BLACK = {"wrap": "#202024", "tassel": "#3a3a44", "lacquer": "#101014", "cloth": "#2a2a32"}
WHITE = {"wrap": "#e8e4d8", "tassel": "#f0ede4", "lacquer": "#d8d2c0", "cloth": "#ece8dc"}
PURPLE = {"wrap": "#4a2468", "tassel": "#7a3aa8", "lacquer": "#2a1040", "cloth": "#6a30a0"}
GOLD = {"wrap": "#8a6a20", "tassel": "#d8a830", "lacquer": "#5a3a10", "cloth": "#d8a830"}


def C(base, **kw):
    d = dict(base); d.update(kw); return d


PRESETS = {
    # ------------------------------------------------------------------ jian
    "jian_plain": {"type": "jian", "blade": {"style": "jian"}, "guard": {"type": "wings"}, "pommel": {"type": "disc"}, "grip": {"wrap": "rings"}, "colors": BLUE},
    "jian_phoenix": {"type": "jian", "blade": {"style": "leaf", "fullers": [{"from": 0.06, "to": 0.66, "width": 0.14, "depth": 0.45, "glow": True}]},
                     "guard": {"type": "cloud", "span": 0.15, "turns": 1.2}, "pommel": {"type": "lotus", "size": 0.024}, "grip": {"wrap": "spiral", "length": 0.2},
                     "tassel": {"length": 0.34, "size": 1.2}, "colors": C(RED, trim="#e0b040")},
    "jian_dragon": {"type": "jian", "blade": {"style": "broad"}, "guard": {"type": "dragon", "span": 0.15}, "pommel": {"type": "ring", "size": 0.02},
                    "grip": {"wrap": "bands", "bands": 4}, "colors": C(GREEN, jade="#6fe0a0"), "tassel": {"at": "none"}},
    "jian_slim": {"type": "jian", "blade": {"style": "slim"}, "guard": {"type": "ring", "radius": 0.034}, "pommel": {"type": "pear", "size": 0.016},
                  "grip": {"wrap": "spiral", "length": 0.17, "radius": 0.0135}, "colors": C(WHITE, trim="#c8ccd6", blade="#f0f4ff"), "tassel": {"at": "none"}},
    "jian_flame": {"type": "jian", "blade": {"style": "flame", "fullers": [{"from": 0.05, "to": 0.7, "width": 0.16, "depth": 0.5, "glow": True}]},
                   "guard": {"type": "crescent", "radius": 0.06}, "pommel": {"type": "spike", "size": 0.017}, "grip": {"wrap": "rings", "length": 0.19},
                   "colors": C(BLACK, trim="#c84a20"), "materials": {"trim": {"preset": "bronze"}}, "tassel": {"at": "none"}},
    "jian_ceremonial": {"type": "jian", "blade": {"style": "short"}, "guard": {"type": "lotus", "radius": 0.042}, "pommel": {"type": "pagoda", "size": 0.02},
                        "grip": {"wrap": "none", "material": "jade", "length": 0.17, "ends": "trim"}, "colors": C(WHITE, jade="#9fe8c0")},
    "jian_two_hand": {"type": "jian", "blade": {"style": "hexa", "length": 0.98}, "guard": {"type": "disc", "radius": 0.05, "lobes": 4}, "pommel": {"type": "ball", "size": 0.02},
                      "grip": {"wrap": "rings", "length": 0.38, "palm_at": 0.085}, "colors": C(BLACK, trim="#b8b0a0"), "tassel": {"at": "none"}},
    "jian_twin": {"type": "jian", "dual": True, "blade": {"style": "ridge", "length": 0.72, "width": 0.0185}, "guard": {"type": "leaf", "span": 0.1}, "pommel": {"type": "knob", "size": 0.017},
                  "grip": {"wrap": "rings", "length": 0.17}, "colors": C(PURPLE, trim="#d8c070"), "tassel": {"length": 0.3}, "left": {"colors": {"wrap": "#8a5ac0", "tassel": "#b070e8"}}},
    # ------------------------------------------------------------------ dao
    "dao_willow": {"type": "dao", "blade": {"style": "willow"}, "guard": {"type": "disc", "radius": 0.042, "lobes": 0}, "pommel": {"type": "ring", "size": 0.018}, "grip": {"wrap": "rings"}, "colors": RED},
    "dao_broad": {"type": "dao", "blade": {"style": "dadao"}, "guard": {"type": "disc", "radius": 0.05}, "pommel": {"type": "cap", "size": 0.022}, "grip": {"wrap": "spiral", "length": 0.23}, "colors": C(BLACK, trim="#d8b040")},
    "dao_saber": {"type": "dao", "blade": {"style": "saber"}, "guard": {"type": "crescent", "radius": 0.05, "sweep": 55}, "pommel": {"type": "knob"}, "grip": {"wrap": "bands", "bands": 4}, "colors": C(BLUE, trim="#c8cdd8")},
    "dao_ox": {"type": "dao", "blade": {"style": "ox"}, "guard": {"type": "wings", "span": 0.1, "curve": 0.012}, "pommel": {"type": "ball", "size": 0.02}, "grip": {"wrap": "rings", "length": 0.24}, "colors": C(GREEN, trim="#b8903a")},
    "dao_nine_ring": {"type": "dao", "blade": {"style": "ring"}, "guard": {"type": "disc", "radius": 0.045}, "pommel": {"type": "disc", "size": 0.022}, "grip": {"wrap": "rings"},
                      "spine_rings": {"n": 5, "radius": 0.016}, "colors": C(RED, trim="#d0a030")},
    "dao_ghost": {"type": "dao", "blade": {"style": "tang"}, "guard": {"type": "ring", "radius": 0.036}, "pommel": {"type": "ring", "size": 0.024, "ring_radius": 0.03}, "grip": {"wrap": "spiral", "length": 0.24},
                  "colors": C(PURPLE, trim="#a8a8b4"), "materials": {"trim": {"preset": "silver"}}},
    "dao_great": {"type": "dao", "blade": {"style": "great"}, "guard": {"type": "disc", "radius": 0.058, "lobes": 6, "lobe_depth": 0.1}, "pommel": {"type": "dragon", "size": 0.02},
                  "grip": {"wrap": "rings", "length": 0.42, "palm_at": 0.09}, "colors": C(BLACK, trim="#c08a30"), "tassel": {"at": "guard", "length": 0.3}},
    "dao_cleaver": {"type": "dao", "blade": {"style": "cleaver"}, "guard": {"type": "none"}, "pommel": {"type": "cap", "size": 0.02}, "grip": {"wrap": "rings", "length": 0.2}, "colors": C(BLACK, trim="#8a7a60")},
    "dao_saw": {"type": "dao", "blade": {"style": "saw"}, "guard": {"type": "leaf", "span": 0.09}, "pommel": {"type": "spike", "size": 0.016}, "grip": {"wrap": "bands"}, "colors": C(GREEN, trim="#9a8050")},
    "dao_hook": {"type": "dao", "dual": True, "blade": {"style": "hook"}, "guard": {"type": "crescent", "radius": 0.045, "sweep": 70}, "pommel": {"type": "knob"}, "grip": {"wrap": "rings", "length": 0.19},
                 "colors": C(BLUE, trim="#c0c4cc"), "left": {"colors": {"wrap": "#2a56b0"}}},
    # ------------------------------------------------------------------ small blades
    "dagger_twin": {"type": "dagger", "dual": True, "blade": {"style": "dagger", "length": 0.34}, "guard": {"type": "bar", "span": 0.07, "depth": 0.011, "boss": "none"}, "pommel": {"type": "ball", "size": 0.014},
                    "grip": {"wrap": "spiral", "length": 0.12, "radius": 0.0135}, "colors": C(PURPLE, trim="#b0b0c0")},
    "sickle_pair": {"type": "sickle", "dual": True, "guard": {"type": "ring", "radius": 0.03}, "pommel": {"type": "knob"}, "grip": {"wrap": "rings", "length": 0.17}, "colors": C(GREEN, trim="#c0a050")},
    # ------------------------------------------------------------------ spears
    "spear_leaf": {"type": "spear", "head": {"style": "leaf", "length": 0.36}, "collar": {"type": "bell"}, "tassel": {"length": 0.34, "size": 1.4}, "shaft": {"length": 1.95}, "colors": RED},
    "spear_serpent": {"type": "spear", "head": {"style": "serpent", "length": 0.52}, "collar": {"type": "plain"}, "shaft": {"length": 1.9, "material": "lacquer", "hoops": {"every": 0.3, "from": 0.2, "to": 1.6}},
                      "butt": {"type": "ferrule"}, "tassel": {"length": 0.3}, "colors": C(BLACK, tassel="#601010")},
    "spear_trident": {"type": "spear", "head": {"style": "trident", "length": 0.3, "spread": 0.07}, "collar": {"type": "rings"}, "shaft": {"length": 1.8}, "butt": {"type": "spike"},
                      "tassel": {"length": 0.3}, "colors": C(GREEN, trim="#9a8040")},
    "spear_fire": {"type": "spear", "head": {"style": "fire", "length": 0.34, "flames": 2}, "collar": {"type": "flange"}, "pennant": {"length": 0.55, "width": 0.14}, "shaft": {"length": 1.9},
                   "butt": {"type": "cap"}, "colors": C(RED, cloth="#d03018")},
    "spear_pike": {"type": "spear", "head": {"style": "pike", "length": 0.5}, "collar": {"type": "pagoda"}, "shaft": {"length": 2.5, "radius": 0.0165, "section": "octagon", "taper": 0.2}, "butt": {"type": "ball"},
                   "tassel": {"length": 0.25}, "colors": C(BLUE, trim="#b8a070")},
    "spear_tri": {"type": "spear", "head": {"style": "tri", "length": 0.4}, "collar": {"type": "plain"}, "shaft": {"length": 1.7, "material": "bamboo"}, "butt": {"type": "dragon", "size": 0.9},
                  "colors": C(WHITE, trim="#c8c8d0"), "materials": {"trim": {"preset": "silver"}}},
    "spear_hook": {"type": "spear", "head": {"style": "willow", "length": 0.38}, "side": {"type": "hook", "count": 2}, "collar": {"type": "bell"}, "shaft": {"length": 1.9}, "butt": {"type": "spike"}, "colors": C(PURPLE, trim="#c0a040")},
    # ------------------------------------------------------------------ ji
    "ji_fangtian": {"type": "ji", "head": {"style": "leaf", "length": 0.38}, "side": {"type": "crescent", "count": 2}, "collar": {"type": "flange"}, "shaft": {"length": 2.1, "material": "lacquer", "hoops": {"every": 0.38, "from": 0.25, "to": 1.7}},
                    "butt": {"type": "dragon", "size": 0.8}, "tassel": {"length": 0.4, "size": 1.5}, "colors": C(RED, trim="#e0b040")},
    "ji_single": {"type": "ji", "head": {"style": "leaf", "length": 0.34}, "side": {"type": "crescent", "count": 1}, "collar": {"type": "plain"}, "shaft": {"length": 1.95}, "butt": {"type": "ferrule"},
                  "tassel": {"length": 0.3}, "colors": C(BLACK, tassel="#7a1a10")},
    "ji_axe": {"type": "ji", "head": {"style": "pike", "length": 0.42}, "side": {"type": "axe", "count": 1, "edge_width": 0.1, "length": 0.12}, "collar": {"type": "bell"}, "shaft": {"length": 1.9},
               "butt": {"type": "cap"}, "colors": C(GREEN, trim="#a88838")},
    "ji_fork": {"type": "ji", "head": {"style": "willow", "length": 0.4}, "side": {"type": "fork", "count": 2, "length": 0.2}, "collar": {"type": "rings"}, "shaft": {"length": 1.85}, "butt": {"type": "ball"}, "colors": C(BLUE, trim="#b0a060")},
    # ------------------------------------------------------------------ guandao
    "guandao_dragon": {"type": "guandao", "collar": {"type": "dragon", "size": 0.16}, "head": {"tail": {"type": "hook"}}, "butt": {"type": "ball", "size": 1.4}, "tassel": {"length": 0.4, "size": 1.6},
                       "shaft": {"length": 1.85, "material": "lacquer", "hoops": {"every": 0.4, "from": 0.3, "to": 1.6}}, "colors": C(GREEN, trim="#d0a838")},
    "guandao_black": {"type": "guandao", "collar": {"type": "plain"}, "head": {"width": 0.06, "length": 0.7, "teeth": {"n": 4, "depth": 0.02, "shape": "fin", "from": 0.2, "to": 0.85}, "tail": {"type": "ring"}},
                      "butt": {"type": "spike"}, "shaft": {"length": 1.9, "section": "octagon"}, "colors": C(BLACK, tassel="#400808")},
    "guandao_moon": {"type": "guandao", "collar": {"type": "lotus"}, "head": {"length": 0.55, "width": 0.058, "curve": 0.09, "tip": "round", "tip_len": 0.2, "tail": {"type": "spike"},
                     "teeth": {"n": 0}}, "butt": {"type": "cap"}, "shaft": {"length": 1.75}, "tassel": {"length": 0.35}, "colors": C(WHITE, trim="#d8d0a8")},
    # ------------------------------------------------------------------ axes
    "axe_bearded": {"type": "axe", "head": {"style": "bearded", "back": "spike"}, "shaft": {"length": 1.0}, "butt": {"type": "spike"}, "colors": C(BLACK, wrap="#5a3a1a")},
    "axe_double": {"type": "axe", "head": {"style": "crescent", "double": True}, "shaft": {"length": 1.35, "grip_at": 0.3}, "butt": {"type": "ball"}, "colors": C(RED, trim="#c8a030")},
    "axe_great": {"type": "axe", "head": {"style": "executioner", "back": "hammer"}, "shaft": {"length": 1.55, "grip_at": 0.4, "reach": 0.6, "radius": 0.0175}, "butt": {"type": "cap"}, "colors": C(BLACK, wrap="#2a2a30")},
    "axe_tomahawk": {"type": "axe", "head": {"style": "tomahawk", "back": "hook"}, "shaft": {"length": 0.85, "grip_at": 0.15, "reach": 0.3}, "butt": {"type": "none"}, "colors": C(GREEN, wrap="#6a3a1a")},
    "axe_halfmoon": {"type": "axe", "head": {"style": "halfmoon", "back": "none", "spike": 0.14}, "shaft": {"length": 1.25, "section": "hex"}, "butt": {"type": "ferrule"}, "colors": C(BLUE, wrap="#3a3a50")},
    # ------------------------------------------------------------------ staffs
    "staff_bo": {"type": "staff", "top": {"type": "cap"}, "bottom": {"type": "cap"}, "shaft": {"length": 1.8, "material": "bamboo", "radius": 0.016}, "colors": C(WHITE, wrap="#9a7a40")},
    "staff_monk": {"type": "staff", "top": {"type": "crescent"}, "bottom": {"type": "spade"}, "shaft": {"length": 1.7}, "colors": C(GOLD, wrap="#7a2a10")},
    "staff_khakkhara": {"type": "staff", "top": {"type": "rings"}, "bottom": {"type": "spike"}, "shaft": {"length": 1.75, "material": "lacquer"}, "colors": C(BLACK, trim="#d0b050", wrap="#7a2010")},
    "staff_taoist": {"type": "staff", "top": {"type": "gourd"}, "bottom": {"type": "ferrule"}, "shaft": {"length": 1.6, "material": "wood", "radius": 0.0155}, "tassel": {"length": 0.35}, "colors": C(PURPLE, trim="#c8b060")},
    "staff_dragon": {"type": "staff", "top": {"type": "dragon", "size": 1.0}, "bottom": {"type": "ball"}, "shaft": {"length": 1.85, "material": "lacquer", "hoops": {"every": 0.45, "from": 0.3, "to": 1.5}}, "colors": C(GREEN, trim="#d8b040")},
    "staff_lotus": {"type": "staff", "top": {"type": "lotus", "bud_material": "jade"}, "bottom": {"type": "cap"}, "shaft": {"length": 1.7, "material": "bamboo"}, "colors": C(WHITE, trim="#d8d4b0")},
    # ------------------------------------------------------------------ banners
    "banner_war": {"type": "banner", "flag": {"mode": "hang", "shape": "swallow", "emblem": "ring", "width": 0.52, "height": 0.8}, "head": {"style": "leaf", "length": 0.28}, "collar": {"type": "bell"}, "colors": C(RED, cloth="#b01c14")},
    "banner_flag": {"type": "banner", "flag": {"mode": "flag", "shape": "pennon", "emblem": "diamond", "width": 0.7, "height": 0.45}, "head": {"style": "pike", "length": 0.3}, "collar": {"type": "plain"}, "colors": C(BLUE, cloth="#1f4aa0")},
    # ------------------------------------------------------------------ hammers
    "hammer_round": {"type": "hammer", "dual": True, "head": {"style": "round", "radius": 0.065, "length": 0.15}, "shaft": {"length": 0.62}, "butt": {"type": "ball", "size": 0.7}, "colors": C(BLACK, wrap="#6a2a10")},
    "hammer_melon": {"type": "hammer", "dual": True, "head": {"style": "melon", "radius": 0.07, "length": 0.17}, "shaft": {"length": 0.66}, "butt": {"type": "cap"}, "colors": C(GOLD, wrap="#5a3010"), "materials": {"iron": {"tint": "#6a5020"}}},
    "hammer_octagon": {"type": "hammer", "head": {"style": "octagon", "radius": 0.06, "length": 0.22}, "shaft": {"length": 1.05, "grip_at": 0.25, "reach": 0.45, "section": "octagon"}, "butt": {"type": "spike"}, "colors": C(RED, trim="#c0a040")},
    "hammer_spiked": {"type": "hammer", "head": {"style": "spiked", "radius": 0.07, "spikes": 24}, "shaft": {"length": 0.95, "grip_at": 0.22, "reach": 0.4}, "butt": {"type": "ball"}, "colors": C(GREEN, wrap="#3a2a1a")},
    "hammer_meteor": {"type": "hammer", "head": {"style": "meteor", "radius": 0.075, "spikes": 14}, "chain": {"length": 0.6}, "colors": C(PURPLE, wrap="#2a2a3a")},
    "hammer_war": {"type": "hammer", "head": {"style": "war", "radius": 0.05}, "shaft": {"length": 1.2, "grip_at": 0.3, "reach": 0.5}, "butt": {"type": "spike"}, "colors": C(BLUE, wrap="#4a3a2a")},
    # ------------------------------------------------------------------ maces, rods, whips, chain
    "mace_flanged": {"type": "mace", "head": {"style": "flanged", "flanges": 7, "radius": 0.055, "length": 0.2}, "shaft": {"length": 0.72}, "butt": {"type": "cap"}, "colors": C(BLACK, wrap="#8a2a1a")},
    "mace_star": {"type": "mace", "head": {"style": "star", "radius": 0.048, "spikes": 20}, "shaft": {"length": 0.7}, "butt": {"type": "ball", "size": 0.7}, "colors": C(GREEN, wrap="#2a2a2a")},
    "mace_pear": {"type": "mace", "head": {"style": "pear", "radius": 0.045, "ribs": 10}, "shaft": {"length": 0.75}, "butt": {"type": "spike"}, "colors": C(RED, wrap="#c0a040")},
    "mace_ball": {"type": "mace", "head": {"style": "ball", "radius": 0.055}, "shaft": {"length": 0.68, "section": "hex"}, "butt": {"type": "cap"}, "colors": C(BLUE, wrap="#d0d0d8")},
    "rod_jian": {"type": "rod", "dual": True, "rod": {"section": "square", "length": 0.8, "ridges": 4}, "guard": {"type": "ring", "radius": 0.032}, "pommel": {"type": "ball", "size": 0.016}, "colors": C(BLACK, trim="#b0903a")},
    "rod_hex": {"type": "rod", "rod": {"section": "hex", "length": 0.9, "radius": 0.02, "tip": "spike", "ridges": 6}, "guard": {"type": "disc", "radius": 0.04}, "pommel": {"type": "disc", "size": 0.02}, "colors": C(BLUE, trim="#c0c0cc")},
    "whip_iron": {"type": "whip", "whip": {"length": 1.0, "segments": 12, "bend": 22, "section": "round"}, "guard": {"type": "disc", "radius": 0.04}, "pommel": {"type": "ball", "size": 0.018}, "colors": C(RED, trim="#c09030")},
    "whip_square": {"type": "whip", "whip": {"length": 0.9, "segments": 9, "bend": 10, "section": "square", "radius": 0.022}, "guard": {"type": "ring", "radius": 0.03}, "pommel": {"type": "cap", "size": 0.018}, "colors": C(BLACK, trim="#9a8a70")},
    "chain_three": {"type": "chain", "sections": {"count": 3, "length": 0.62, "bend": 0.0}, "colors": C(BLUE, wrap="#c0a030")},
    "chain_two": {"type": "chain", "sections": {"count": 2, "length": 0.55, "joint_length": 0.1, "reach": 0.4, "material": "lacquer"}, "colors": C(RED, wrap="#d8b040")},
    "chain_five": {"type": "chain", "sections": {"count": 5, "length": 0.42, "radius": 0.0145, "bend": 12, "material": "bamboo", "joint_length": 0.1}, "colors": C(GREEN, wrap="#3a4a2a")},
    "sticks_drum": {"type": "sticks", "dual": True, "head": {"style": "ball", "radius": 0.034}, "stick": {"length": 0.42}, "colors": C(RED, trim="#d8b040")},
    "sticks_mushroom": {"type": "sticks", "dual": True, "head": {"style": "drum", "radius": 0.03}, "stick": {"length": 0.5, "material": "wood"}, "colors": C(BLACK, trim="#c8a030")},
    "sticks_spiked": {"type": "sticks", "dual": True, "head": {"style": "spiked", "radius": 0.032, "material": "iron"}, "stick": {"length": 0.46}, "colors": C(GREEN, wrap="#2a2a2a")},
    "club_wolf": {"type": "club", "club": {"length": 1.0, "radius": 0.055, "spikes": 26}, "colors": C(BLACK, wrap="#7a3010")},
    "club_iron": {"type": "club", "club": {"length": 0.9, "radius": 0.048, "material": "iron", "faceted": True, "facets": 6, "spikes": 12, "bands": 2}, "colors": C(BLUE, wrap="#5a5a6a")},
    # ------------------------------------------------------------------ bows
    "bow_long": {"type": "bow", "bow": {"style": "long", "length": 1.6, "depth": 0.2, "material": "wood", "belly_material": "bamboo", "bindings": [0.4]}, "colors": C(BLACK, wrap="#5a3a1a")},
    "bow_recurve": {"type": "bow", "bow": {"style": "recurve", "length": 1.45, "depth": 0.25}, "colors": C(BLUE, wrap="#2a56b0")},
    "bow_composite": {"type": "bow", "bow": {"style": "composite", "length": 1.35, "depth": 0.3, "recurve": 0.13, "material": "lacquer", "belly_material": "bone"}, "tassel": {"at": "grip", "length": 0.25}, "colors": C(RED, trim="#d0a838")},
    "bow_war": {"type": "bow", "bow": {"style": "war", "length": 1.7, "depth": 0.26, "width": 0.04, "thick": 0.024, "material": "wood", "belly_material": "horn", "bindings": [0.3, 0.55, 0.78]}, "arrow": {"on": True}, "colors": C(GREEN, wrap="#2a2a1a")},
    "crossbow_prod": {"type": "crossbow", "colors": C(BLACK, wrap="#4a2a14")},
    # ------------------------------------------------------------------ fans
    "fan_crane": {"type": "feather_fan", "fan": {"feathers": 11, "spread": 150, "dark_tip": 0.28, "length": 0.34}, "colors": C(WHITE, trim="#d8b040")},
    "fan_goose": {"type": "feather_fan", "fan": {"feathers": 9, "spread": 125, "dark_tip": 0.0, "shape": "round", "length": 0.3, "feather_width": 0.04}, "handle": {"length": 0.28, "material": "bamboo"},
                  "colors": C(PURPLE, trim="#c0c0cc", feather="#e6e0f0")},
    "fan_round": {"type": "feather_fan", "fan": {"feathers": 15, "spread": 220, "dark_tip": 0.18, "shape": "pointed", "length": 0.26, "feather_width": 0.04}, "handle": {"length": 0.22}, "colors": C(RED, trim="#e0b840", feather="#f6e6d8")},
    "fan_iron_open": {"type": "iron_fan", "fan": {"ribs": 11, "spread": 175, "open": 1.0, "length": 0.32, "panel": "silk"}, "colors": C(BLACK, cloth="#b01c14", trim="#c8a030")},
    "fan_iron_folded": {"type": "iron_fan", "fan": {"ribs": 12, "open": 0.0, "length": 0.34, "rib_width": 0.02, "tip_width": 0.03}, "colors": C(BLUE, trim="#c0c0d0")},
    "fan_iron_half": {"type": "iron_fan", "dual": True, "fan": {"ribs": 9, "spread": 150, "open": 0.55, "length": 0.28, "end": "point", "panel": "none"}, "colors": C(GREEN, trim="#b09850")},
    # ------------------------------------------------------------------ misc
    "chakram_plain": {"type": "chakram", "dual": True, "ring": {"radius": 0.16, "width": 0.032}, "colors": C(RED, trim="#d0a838")},
    "chakram_flame": {"type": "chakram", "ring": {"radius": 0.18, "width": 0.036, "teeth": 12, "tooth_depth": 0.035, "tooth_shape": "hook"}, "colors": C(BLACK, trim="#e05020")},
    "chakram_double": {"type": "chakram", "ring": {"radius": 0.2, "width": 0.034, "rings": 2, "teeth": 8, "tooth_shape": "round", "spokes": 3}, "colors": C(BLUE, trim="#d0c060")},
    "claw_tiger": {"type": "claw", "dual": True, "claw": {"style": "tiger", "blades": 4}, "colors": C(GREEN, trim="#c8a040"), "tassel": {"at": "grip"}},
    "claw_hook": {"type": "claw", "dual": True, "claw": {"style": "hook", "blades": 3, "length": 0.26, "curve": 0.12}, "colors": C(PURPLE, trim="#b8b8c8")},
    "claw_knuckle": {"type": "claw", "dual": True, "claw": {"style": "knuckle", "blades": 4, "length": 0.1, "plate_width": 0.09}, "colors": C(RED, trim="#c09030")},
    "flute_dizi": {"type": "flute", "flute": {"style": "dizi", "material": "bamboo"}, "tassel": {"length": 0.25}, "colors": C(GREEN, wrap="#8a2a1a", tassel="#c02a1c")},
    "flute_jade": {"type": "flute", "flute": {"style": "dizi", "length": 0.5, "material": "jade", "nodes": 0, "bindings": [0.05, 0.95], "cap_material": "trim"}, "tassel": {"length": 0.3}, "colors": C(WHITE, jade="#a8f0c8", tassel="#e8e0c8")},
    "flute_xiao": {"type": "flute", "flute": {"style": "xiao", "length": 0.62, "material": "lacquer", "radius": 0.014, "holes": 5, "mouth_at": 0.06}, "colors": C(PURPLE, wrap="#c0a040")},
}


def names():
    return sorted(PRESETS)

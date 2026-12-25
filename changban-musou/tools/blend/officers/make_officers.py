"""make_officers: writes the hero json files of the 12 generic officer bodies into tools/blend/officers/root/data/heroes/.
    python3 tools/blend/officers/make_officers.py            (then build with build_officers.sh)
The json has the `appearance` block for tools/blend/hero_factory.py and the card fields (stance, weapon, guard_pose, palette) for tools/preview/hero_card.py.
Bodies are for generic officers: the MOVES and the WEAPON model stay with the donor hero of the officer (docs/reports/officers.md)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROOT = os.path.join(HERE, "root"); os.makedirs(ROOT + "/data/heroes", exist_ok=True)
for link, target in (("assets", REPO + "/next/game/assets"), ("data/weapons", REPO + "/next/game/data/weapons")):
    p = os.path.join(ROOT, link)
    if not os.path.lexists(p): os.symlink(target, p)
DONOR = {"heavy": "xu_huang", "light": "zhang_liao", "strategist": "zhuge_liang", "archer": "huang_zhong", "rebel": "zhang_fei"}

def donor_fields(t):
    d = json.load(open(f"{REPO}/next/game/data/heroes/{DONOR[t]}.json"))
    return {"stance": d.get("stance", "one"), "weapon": d.get("weapon", DONOR[t]), "guard_pose": d.get("guard_pose", {}), "idle_pose": d.get("idle_pose", {}), "run_pose": d.get("run_pose", {})}

PAL = {
    "shu": {"main": "#2f8a3c", "accent": "#e6e0cc", "metal": "#c8d0d4", "trim": "#c8a24a", "fx": "#7fe08a", "fx2": "#ffffff"},
    "wei": {"main": "#2a4fc0", "accent": "#cfd6e8", "metal": "#b8c4d8", "trim": "#c0c8d8", "fx": "#8ab4ff", "fx2": "#ffffff"},
    "wu": {"main": "#c02a1c", "accent": "#e8d8c0", "metal": "#b8793a", "trim": "#d8a84a", "fx": "#ff8a6a", "fx2": "#ffe0a0"},
    "yellow": {"main": "#d9ae1c", "accent": "#8a6a3a", "metal": "#8a8a88", "trim": "#a08050", "fx": "#ffd84a", "fx2": "#fff0a0"},
    "other": {"main": "#26221f", "accent": "#7a1a12", "metal": "#505256", "trim": "#c8883a", "fx": "#ff6a3a", "fx2": "#ffb070"},
}
O = {}
def retint(app):
    """The styles keep some default blue Zhao Yun colours (collar, cord, patterned sleeves). Force the colours that the appearance names."""
    t = app.get("torso") or {}; sk = app.get("skirt") or {}; b = app.get("body") or {}
    m = dict(app.get("materials") or {})
    def tint(h, k=1.0): return {"tint": h}
    if t.get("collar"): m["torso_collar"] = {"tint": t["collar"]}
    if t.get("cord"): m["torso_cord"] = {"tint": t["cord"]}
    if t.get("under") and t.get("style") not in ("scholar_robe",): m["torso_robe"] = {"tint": t["under"]}
    if b.get("sleeve_color"): m["sleeve"] = {"tex": "cotton_fine", "tint": b["sleeve_color"]}
    rb = sk.get("robe") or sk.get("color")
    if rb: m["skirt_robe"] = {"tex": "cotton_fine", "tint": rb}
    if sk.get("apron"): m["skirt_apron_lotus"] = {"tint": sk["apron"]}; m["skirt_hem_lotus"] = {"tint": sk["apron"]}
    app["materials"] = m
    return app

def off(look, typ, height, name, app):
    app = retint(app)
    O[f"officer_{look}_{typ}"] = dict(id=f"officer_{look}_{typ}", name=name, kingdom=look, gender="m", height=height, palette=PAL[look], appearance=app, type=typ, **donor_fields("rebel" if typ == "rebel" else typ))

# ------------------------------------------------------------------------------------------------ SHU
G, C, K, S = "#2f8a3c", "#e6e0cc", "#c8a24a", "#c0c8cc"
off("shu", "heavy", 1.08, "Shu heavy officer", {
    "body": {"avatar": "Male_Adult_07", "bulk": 1.2, "belly": 0.1, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#d8d2bc", "trousers_color": "#b8b09a", "boot_color": "#2a2018"},
    "face": {"expression": "stern", "shape": "square broad", "jaw": "square heavy", "eyes": "narrow", "brows": "thick straight", "nose": "strong", "age": 42, "weathered": 0.5, "skin": "#b98a60"},
    "hair": {"style": "topknot", "color": "#16120f"}, "beard": {"style": "full_square", "color": "#16120f", "length": 0.18, "moustache": "thick"},
    "headgear": {"style": "general_helm", "color": "#b8c4c8", "trim": K, "plume": "#2f9a3a", "plume_kind": "fall", "plume_len": 0.4, "wings": "none", "flaps": "down", "curtain": True, "crest": "plate"},
    "torso": {"style": "lamellar_heavy", "color": S, "trim": K, "cord": G, "belt": "#3a2a1a", "under": G, "collar": C},
    "skirt": {"style": "soldier_tassets", "length": 0.42, "robe": G, "plate": "#b0bcc0", "trim": K},
    "shoulders": {"style": "lames", "lames": 3, "length": 0.15, "color": "#b8c4c8", "trim": K},
    "arms": {"style": "heavy_vambraces", "metal": "steel", "color": "#b8c4c8", "trim": K},
    "legs": {"style": "greaves", "color": "#b0bcc0", "trim": K, "boot": "#2a2018"},
    "cloak": {"style": "cape", "color": G, "lining": C, "length": "knee"},
    "extras": [{"style": "sash_tails", "color": G}]})
off("shu", "light", 0.99, "Shu light officer", {
    "body": {"avatar": "Male_Adult_01", "bulk": 0.93, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": C, "trousers_color": "#cfc8b0", "boot_color": "#2a2018"},
    "face": {"expression": "determined", "shape": "oval long", "jaw": "narrow", "eyes": "upturned", "brows": "upswept", "nose": "straight", "age": 28, "skin": "#d3ac80"},
    "hair": {"style": "ponytail", "color": "#14110e", "pos": "high", "length": 0.45},
    "beard": {"style": "none"},
    "headgear": {"style": "headband", "color": G, "plaque": "gem", "plumes": 2, "plume_color": "#e8f0e0", "tails": 2, "tail_len": 0.5},
    "torso": {"style": "lamellar_cuirass", "color": "#cfd6d8", "trim": K, "cord": G, "belt": "#4a3624", "under": C, "collar": G},
    "skirt": {"style": "split_skirt", "length": 0.40, "color": G, "lining": C, "trim": K},
    "shoulders": {"style": "cloth_flaps", "color": G, "lining": C},
    "arms": {"style": "leather_bracers", "color": "#5a4636"},
    "legs": {"style": "boots_tall", "color": "#2a2018", "greaves": "steel"},
    "cloak": {"style": "short_cape", "color": G, "lining": C, "length": "hip"},
    "extras": [{"style": "sash_tails", "color": G}]})
off("shu", "strategist", 1.0, "Shu strategist", {
    "body": {"avatar": "Male_Adult_02", "bulk": 0.9, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": C, "trousers_color": "#d8d2bc", "boot_color": "#1c1814"},
    "face": {"expression": "calm", "shape": "oval", "jaw": "narrow", "eyes": "half_lidded", "brows": "straight thin", "age": 40, "skin": "#d8b690"},
    "hair": {"style": "topknot", "color": "#15120f", "grey": 0.1},
    "beard": {"style": "thin_goatee", "color": "#15120f", "length": 0.22, "moustache": "thin"},
    "headgear": {"style": "gauze_cap", "color": "#16140f", "height": 0.11, "plaque": "gem", "ribbons": 2},
    "torso": {"style": "scholar_robe", "color": C, "trim": K, "under": G, "collar": G, "belt": G, "layers": 1},
    "skirt": {"style": "long_robe", "length": "calf", "color": C, "lining": G, "trim": K},
    "shoulders": {"style": "bare"},
    "arms": {"style": "wide_sleeves", "color": C, "lining": G, "trim": K, "sleeve_width": 1.4},
    "legs": {"style": "boots_soft", "color": "#d8d2bc", "boot": "#1c1814"},
    "cloak": {"style": "none"},
    "extras": [{"style": "belt_fan"}, {"style": "jade_pendant"}, {"style": "scroll"}]})
# ------------------------------------------------------------------------------------------------ WEI
B, SB, SV = "#2a4fc0", "#b8c4d8", "#c0c8d8"
off("wei", "heavy", 1.08, "Wei heavy officer", {
    "body": {"avatar": "Male_Adult_05", "bulk": 1.2, "belly": 0.15, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#243a8c", "trousers_color": "#202a4e", "boot_color": "#1a1a1e"},
    "face": {"expression": "stern", "shape": "heavy square", "jaw": "square heavy", "eyes": "small deep_set", "brows": "thick heavy", "nose": "big", "age": 50, "weathered": 0.6, "skin": "#b08a64"},
    "hair": {"style": "bristle", "color": "#2a2826", "grey": 0.4}, "beard": {"style": "short_bristle", "color": "#2a2826", "grey": 0.5},
    "headgear": {"style": "general_helm", "color": SB, "trim": SV, "plume": "#2a56d8", "plume_kind": "flow", "plume_len": 0.45, "wings": "back", "flaps": "down", "curtain": True, "crest": "none"},
    "torso": {"style": "scale_cuirass", "color": "#a8b4cc", "trim": SV, "cord": B, "belt": "#2a2a30", "under": "#243a8c", "collar": "#cfd6e8", "mirrors": True},
    "skirt": {"style": "fauld", "tiers": 3, "color": "#98a4c0", "trim": SV, "robe": "#1f3aa0"},
    "shoulders": {"style": "round_plates", "size": 1.35, "shape": "round", "metal": "steel", "color": "#a8b4cc", "trim": SV, "studs": True},
    "arms": {"style": "heavy_vambraces", "metal": "steel", "color": SB, "trim": SV},
    "legs": {"style": "armored_legs", "greaves": "steel", "cuisses": True, "boots": "iron"},
    "cloak": {"style": "cape", "color": B, "lining": "#8e9cc8", "length": "calf"},
    "extras": [{"style": "sash_tails", "color": B}]})
off("wei", "light", 0.99, "Wei light officer", {
    "body": {"avatar": "Male_Adult_08", "bulk": 0.95, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#2a3f9e", "trousers_color": "#222c4e", "boot_color": "#1a1a1e"},
    "face": {"expression": "calm", "shape": "long", "jaw": "sharp", "eyes": "narrow upturned", "brows": "straight thin", "age": 33, "skin": "#cfa880"},
    "hair": {"style": "topknot", "color": "#15130f"}, "beard": {"style": "chin_strap", "color": "#15130f", "moustache": "thin"},
    "headgear": {"style": "flat_helm", "color": SB, "trim": SV, "plume": "#2a56d8", "plume_kind": "brush", "plume_len": 0.1, "flaps": "down"},
    "torso": {"style": "lamellar_cuirass", "color": "#a8b4cc", "trim": SV, "cord": B, "belt": "#2a2a30", "under": "#2a3f9e", "collar": "#cfd6e8"},
    "skirt": {"style": "soldier_tassets", "length": 0.42, "robe": "#1f3aa0", "plate": "#98a4c0"},
    "shoulders": {"style": "soldier_lames", "lames": 4, "color": "#a8b4cc"},
    "arms": {"style": "banded_bracers", "color": "#3a342e", "band_color": SB, "bands": 3},
    "legs": {"style": "soldier_greaves", "color": "#98a4c0", "boot": "#1a1a1e"},
    "cloak": {"style": "short_cape", "color": B, "lining": "#8e9cc8", "length": "hip"},
    "extras": [{"style": "sash_tails", "color": B}]})
off("wei", "archer", 1.01, "Wei archer officer", {
    "body": {"avatar": "Male_Adult_06", "bulk": 1.0, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#243a8c", "trousers_color": "#202a4e", "boot_color": "#2a2018"},
    "face": {"expression": "determined", "shape": "oval", "jaw": "sharp", "eyes": "narrow phoenix", "brows": "arched thin", "age": 36, "skin": "#c8a47c"},
    "hair": {"style": "ponytail", "color": "#14110e", "pos": "mid", "length": 0.5}, "beard": {"style": "goatee", "color": "#14110e", "length": 0.05, "moustache": "thin"},
    "headgear": {"style": "headband", "color": B, "plaque": "disc", "tails": 2, "tail_len": 0.45},
    "torso": {"style": "lamellar_cuirass", "color": "#a8b4cc", "trim": SV, "cord": B, "belt": "#3a2a1a", "under": "#243a8c", "collar": B},
    "skirt": {"style": "soldier_tassets", "length": 0.46, "robe": "#1f3aa0", "plate": "#98a4c0"},
    "shoulders": {"style": "soldier_lames", "lames": 3, "color": "#a8b4cc", "side": "left"},
    "arms": {"style": "ringed_bracers", "color": "#4a3a2a", "thumb_ring": True},
    "legs": {"style": "boots_riding", "color": "#2a2018"},
    "cloak": {"style": "half_cloak", "side": "left", "color": B, "lining": "#8e9cc8"},
    "extras": [{"style": "quiver_back", "color": "#4a3a2a"}, {"style": "sash_tails", "color": B}]})
# ------------------------------------------------------------------------------------------------ WU
R, RD, BR, GD = "#c02a1c", "#6a1008", "#b8793a", "#d8a84a"
off("wu", "heavy", 1.08, "Wu heavy officer", {
    "body": {"avatar": "Male_Adult_07", "bulk": 1.2, "belly": 0.05, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#c42a1c", "trousers_color": "#3a2a24", "boot_color": "#2a1a14"},
    "face": {"expression": "rage", "shape": "broad square", "jaw": "heavy", "eyes": "wide", "brows": "thick upswept", "nose": "big", "age": 38, "weathered": 0.7, "skin": "#b07c58"},
    "hair": {"style": "messy_knot", "color": "#16120f", "band": R}, "beard": {"style": "tiger", "color": "#16120f", "length": 0.16},
    "headgear": {"style": "headband", "color": R, "plaque": "gem", "plumes": 3, "plume_color": "#e02818", "tails": 2, "tail_len": 0.5},
    "torso": {"style": "brigandine", "color": "#a01a10", "trim": GD, "cord": GD, "belt": "#3a2a1a", "under": R, "collar": R, "studs": GD},
    "skirt": {"style": "kilt_straps", "count": 12, "length": 0.46, "color": "#a01a10", "robe": R},
    "shoulders": {"style": "round_plates", "size": 1.3, "shape": "disc", "metal": "bronze", "color": BR, "trim": GD, "studs": True, "lining": R},
    "arms": {"style": "banded_bracers", "color": "#5a3426", "band_color": BR, "bands": 3},
    "legs": {"style": "armored_legs", "greaves": "bronze", "cuisses": False, "boots": "riding"},
    "cloak": {"style": "short_cape", "color": R, "lining": RD, "length": "waist"},
    "extras": [{"style": "sash_tails", "color": R}]})
off("wu", "light", 0.99, "Wu light officer", {
    "body": {"avatar": "Male_Adult_10", "bulk": 0.95, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#c42a1c", "trousers_color": "#3a2a24", "boot_color": "#2a1a14"},
    "face": {"expression": "smirk", "shape": "oval", "jaw": "pointed", "eyes": "almond upturned", "brows": "upswept thin", "age": 26, "skin": "#c89a70"},
    "hair": {"style": "ponytail", "color": "#14110e", "pos": "high", "length": 0.5, "cord": R}, "beard": {"style": "none"},
    "headgear": {"style": "skull_cap", "color": BR, "rim": R, "button": GD, "material": "iron"},
    "torso": {"style": "brigandine", "color": "#a01a10", "trim": GD, "cord": GD, "belt": R, "under": R, "peplum": False},
    "skirt": {"style": "short_skirt", "length": 0.66, "color": R, "hem": "zigzag"},
    "shoulders": {"style": "scallop_plates", "motif": "scallop", "size": 0.9, "color": BR},
    "arms": {"style": "leather_bracers", "color": "#5a3426"},
    "legs": {"style": "wraps", "wraps": "puttee", "wrap_color": "#e8d8c0", "boots": "soft"},
    "cloak": {"style": "short_cape", "color": R, "lining": RD, "length": "hip"},
    "extras": [{"style": "sash_tails", "color": R}, {"style": "neck_scarf", "color": R}]})
off("wu", "strategist", 1.0, "Wu strategist", {
    "body": {"avatar": "Male_Adult_02", "bulk": 0.92, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#e8d8c0", "trousers_color": "#d8c8b0", "boot_color": "#1c1814"},
    "face": {"expression": "calm", "shape": "round", "jaw": "weak", "eyes": "shrewd", "brows": "thin arched", "age": 44, "skin": "#d2ae88"},
    "hair": {"style": "topknot", "color": "#15120f", "grey": 0.15},
    "beard": {"style": "three_tufts", "color": "#15120f", "length": 0.18, "moustache": "thin"},
    "headgear": {"style": "guan_crown", "metal": GD, "plate": "flame", "cord": R},
    "torso": {"style": "scholar_robe", "color": "#e8d8c0", "trim": GD, "under": R, "collar": R, "belt": R, "layers": 2},
    "skirt": {"style": "long_robe", "length": "calf", "color": "#e8d8c0", "lining": R, "trim": GD},
    "shoulders": {"style": "cloud_collar", "color": R, "trim": GD},
    "arms": {"style": "wide_sleeves", "color": "#e8d8c0", "lining": R, "trim": GD, "sleeve_width": 1.4},
    "legs": {"style": "boots_upturned", "color": "#1c1814"},
    "cloak": {"style": "none"},
    "extras": [{"style": "belt_fan"}, {"style": "jade_pendant"}]})
# ------------------------------------------------------------------------------------------------ YELLOW
Y = "#d9ae1c"
off("yellow", "rebel", 1.03, "Yellow Turban officer", {
    "body": {"avatar": "Male_Adult_05", "bulk": 1.1, "sleeves": "bare", "trousers": "cloth", "boots": "boot", "trousers_color": "#8a7448", "boot_color": "#3a2a1c"},
    "face": {"expression": "grin", "shape": "round", "jaw": "jowls", "eyes": "wide", "brows": "thick", "age": 40, "weathered": 0.8, "skin": "#a8794f", "scar": {"at": "left_cheek", "kind": "slash", "length": 0.04, "angle": -30}},
    "hair": {"style": "messy_knot", "color": "#1a1410", "band": Y}, "beard": {"style": "patchy_old", "color": "#1a1410", "grey": 0.3, "moustache": "drooping"},
    "headgear": {"style": "yellow_turban", "color": Y, "glyph": "#2a1a0a", "tails": 2, "tail_len": 0.5},
    "torso": {"style": "leather_jerkin", "color": "#9a7a3a", "open": 0.5, "strap": "#4a3624", "belt": "#e0b820"},
    "skirt": {"style": "short_skirt", "length": 0.62, "color": "#8a7040", "hem": "zigzag"},
    "shoulders": {"style": "bare", "strap": "#4a3624"},
    "arms": {"style": "wraps", "bandage": "#d8c898", "turns": 7},
    "legs": {"style": "wraps", "wraps": "rope", "wrap_color": "#8a7a58", "boots": "soft"},
    "cloak": {"style": "tattered_cloak", "color": "#d8aa20"},
    "extras": [{"style": "sash", "color": Y}, {"style": "talisman_strips"}]})
# ------------------------------------------------------------------------------------------------ OTHER
BK, DR = "#26221f", "#7a1a12"
off("other", "heavy", 1.1, "Warlord heavy officer", {
    "body": {"avatar": "Male_Adult_06", "bulk": 1.25, "belly": 0.2, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#1c1a18", "trousers_color": "#141210", "boot_color": "#14110f"},
    "face": {"expression": "sneer", "shape": "heavy broad", "jaw": "square heavy", "eyes": "small deep_set", "brows": "thick heavy", "nose": "broken", "age": 48, "weathered": 0.8, "skin": "#9a6a48", "scar": {"at": "forehead", "kind": "slash", "length": 0.05, "angle": 60}},
    "hair": {"style": "none"}, "beard": {"style": "tiger", "color": "#1a1614", "length": 0.18, "flare": 0.9},
    "headgear": {"style": "horned_helm", "horn": "ox", "color": "#34302c", "trim": "#c8883a", "horn_color": "dark", "plume": DR, "plume_kind": "spike", "plume_len": 0.1, "flaps": "down"},
    "torso": {"style": "black_iron", "finish": "iron_orange", "belt": "#2a2622", "under": "#1c1a18", "collar": DR},
    "skirt": {"style": "fauld", "tiers": 3, "color": "#34302c", "trim": "#c8883a", "robe": "#161412"},
    "shoulders": {"style": "spiked", "size": 1.4, "spikes": 4, "color": "#34302c", "trim": "#c8883a"},
    "arms": {"style": "spiked_bracers", "metal": "iron", "color": "#34302c"},
    "legs": {"style": "armored_legs", "greaves": "iron", "cuisses": True, "boots": "iron"},
    "cloak": {"style": "tattered_cloak", "color": "#2a2420"},
    "extras": [{"style": "sash_tails", "color": DR}, {"style": "fur_trim", "where": "collar"}]})
off("other", "light", 1.0, "Warlord light officer", {
    "body": {"avatar": "Male_Adult_10", "bulk": 0.96, "sleeves": "cloth", "trousers": "cloth", "boots": "boot", "sleeve_color": "#1c1a18", "trousers_color": "#141210", "boot_color": "#14110f"},
    "face": {"expression": "sneer", "shape": "gaunt", "jaw": "sharp", "eyes": "narrow", "brows": "upswept thin", "age": 32, "skin": "#b8906a", "scar": {"at": "right_brow", "kind": "slash", "length": 0.035, "angle": 80}},
    "hair": {"style": "ponytail", "color": "#120f0d", "pos": "high", "length": 0.5, "cord": DR}, "beard": {"style": "none"},
    "headgear": {"style": "rag_wrap", "color": DR, "strips": 4},
    "torso": {"style": "leather_jerkin", "color": "#262220", "black": True, "open": 0.35, "strap": "#14110f", "belt": DR},
    "skirt": {"style": "kilt_straps", "count": 10, "length": 0.5, "color": "#262220", "robe": "#161412"},
    "shoulders": {"style": "fur_mantle", "fur": "bear", "side": "left"},
    "arms": {"style": "spiked_bracers", "metal": "iron", "color": "#34302c", "side": "right"},
    "legs": {"style": "wraps", "wraps": "leather", "wrap_color": "#262220", "boots": "tall"},
    "cloak": {"style": "half_cloak", "side": "right", "color": "#2a2420", "lining": DR},
    "extras": [{"style": "sash_tails", "color": DR}, {"style": "bandolier", "items": "pouch"}]})

def game_json(v):
    """What the game needs for a body id (battle_core._officer_body, fighter.body_data): look fields only, the moves stay with the donor hero."""
    return {k: v[k] for k in ("id", "name", "kingdom", "gender", "height", "palette", "appearance", "type")} | {"body_only": True}

if __name__ == "__main__":
    for k, v in O.items():
        json.dump(v, open(f"{ROOT}/data/heroes/{k}.json", "w"), indent=1)
    print("wrote", len(O), "officers to", ROOT)
    if "--install" in sys.argv:       # copy the game json to next/game/data/heroes/
        for k, v in O.items():
            json.dump(game_json(v), open(f"{REPO}/next/game/data/heroes/{k}.json", "w"), indent=1)
        print("installed", len(O), "game json files")

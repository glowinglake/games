"""Builds the test layout used by pose_sheet.py / hero_card.py when no real hero exists yet.  Plain python3 (no Blender):
    python3 -I tools/preview/make_testdata.py

Reads   tools/preview/testdata/legacy_hero.*, legacy_sword.* (old Zhao Yun converted to cbm2), next/game/scripts/hero.gd (POSES, GUARD) and
        next/game/scripts/combo.gd (ATTACKS).
Writes  tools/preview/testdata/data/heroes/zhao_yun_legacy.json      hero json in the docs/ARCHITECTURE.md 4.1 move format (guard_pose, moves)
        tools/preview/testdata/data/weapons/zhao_yun_legacy.json     weapon json
        tools/preview/testdata/assets/heroes/zhao_yun_legacy.{bin,json}   the legacy hero mesh (bin = symlink) with the "hero" material look of char_kit.gd
        tools/preview/testdata/assets/weapons/zhao_yun_legacy.{bin,json}  the legacy sword (bin = symlink)
Use it with:  pose_sheet.py -- zhao_yun_legacy --data tools/preview/testdata
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
TD = os.path.join(HERE, "testdata")
GAME = os.path.join(REPO, "next", "game")
ID = "zhao_yun_legacy"


def gd_block(text, const):
    """Text of `const NAME := { ... }` (balanced braces)."""
    i = text.index(f"const {const} := ") + len(f"const {const} := ")
    depth, j = 0, i
    while True:
        c = text[j]
        depth += c == "{"
        depth -= c == "}"
        j += 1
        if depth == 0:
            return text[i:j]


def to_json(block):
    block = re.sub(r"#[^\n]*", "", block)
    block = block.replace("Vector3(", "[").replace(")", "]")
    block = re.sub(r",\s*([}\]])", r"\1", block)
    return json.loads(block)


# ---------------------------------------------------------------------------- materials: the "hero" look of char_kit.gd pick("hero")
def tx(name):
    return {"lam": ("lamellar_col.png", "lamellar_nrm.png", "lamellar_orm.png"), "sca": ("scale_col.png", "scale_nrm.png", "scale_orm.png"),
            "stl": ("steel_col.png", "steel_nrm.png", "steel_orm.png"), "trm": ("trim_col.png", "trim_nrm.png", "trim_orm.png"),
            "lea": ("brown_leather_Diffuse.jpg", "brown_leather_nor_gl.jpg", "brown_leather_arm.jpg"),
            "lin": ("rough_linen_Diffuse.jpg", "rough_linen_nor_gl.jpg", "rough_linen_arm.jpg"),
            "jac": ("quatrefoil_jacquard_fabric_Diffuse.jpg", "quatrefoil_jacquard_fabric_nor_gl.jpg", "quatrefoil_jacquard_fabric_arm.jpg")}[name]


def desc(tex, uv, tint, **kw):
    c, n, o = tx(tex)
    d = {"shader": "char", "col": "char/tex/" + c, "nrm": "char/tex/" + n, "orm": "char/tex/" + o, "uv": list(uv), "tint": list(tint)}
    d.update(kw)
    return d


def hero_materials():
    silver, gold, white, blue = (1.12, 1.17, 1.26), (1.75, 1.12, 0.42), (0.98, 0.97, 0.93), (0.10, 0.23, 0.50)
    L = (1 / 0.24, 1 / 0.235)
    cord = (0.05, 0.16, 0.42)
    mul = lambda c, k: tuple(round(x * k, 4) for x in c)
    cloth = {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0}
    m = {
        "plate_main": desc("sca", (1 / 0.24, 1 / 0.24), silver, gray=0.85, rough_mul=0.72, dirt=0.22),
        "plate_skirt": desc("lam", L, silver, gray=0.85, rough_mul=0.75, has_cord=1, cord_tint=cord, dirt=0.4),
        "plate_arm": desc("lam", (L[0] * 1.1, L[1] * 1.1), silver, gray=0.85, rough_mul=0.72, has_cord=1, cord_tint=cord, dirt=0.2),
        "steel": desc("stl", (4, 4), (1.45, 1.5, 1.6), gray=0.8, rough_mul=0.7, nrm_depth=0.45, dirt=0.25),
        "mirror": desc("stl", (5, 5), (1.7, 1.72, 1.78), gray=0.95, rough_mul=0.35, nrm_depth=0.25, dirt=0.08),
        "trim": desc("trm", (9, 9), gold, rough_mul=0.75, nrm_depth=0.8, dirt=0.2),
        "leather": desc("lea", (3, 3), (0.55, 0.5, 0.5), dirt=0.3),
        "boot": desc("lea", (3, 3), (0.4, 0.36, 0.36), dirt=0.8),
        "boot2": desc("lea", (3, 3), (0.4, 0.36, 0.36), dirt=0.7),
        "sash": desc("jac", (6, 6), blue, dirt=0.15, **cloth),
        "cord": desc("lin", (20, 20), blue, gray=1.0, metal_mul=0.0, dirt=0.1),
        "scarf": desc("lin", (5, 5), mul(blue, 1.2), dirt=0.1, **cloth),
        "brocade": desc("jac", (5, 5), mul(blue, 1.1), sway=0.8, dirt=0.5, **cloth),
        "robe": desc("jac", (4, 4), white, sway=0.8, dirt=0.75, **cloth),
        "sleeve": desc("lin", (5, 5), white, dirt=0.3, fold="hero_body_normal.png", **cloth),
        "trousers": desc("lin", (5, 5), mul(white, 0.85), dirt=0.9, fold="hero_body_normal.png", **cloth),
        "blade": desc("stl", (5, 5), (1.6, 1.65, 1.75), gray=0.95, rough_mul=0.42, nrm_depth=0.18, dirt=0.0),
        "face": {"shader": "char", "col": "char/tex/hero_head_color.png", "nrm": "char/tex/hero_head_normal.png", "use_uv1": True, "skin": 1.0,
                 "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.0, "tint": [0.86, 0.76, 0.71]},
        "skin": {"shader": "char", "col": "char/tex/hero_body_color.png", "nrm": "char/tex/hero_body_normal.png", "use_uv1": True, "skin": 1.0,
                 "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.0, "tint": [0.86, 0.76, 0.71]},
        "hair": {"shader": "hair", "col": "char/tex/hero_hair.png", "tint": [0.6, 0.55, 0.55]},
        "hair_solid": {"shader": "hair", "solid": 1, "col": "char/tex/hero_hair.png", "uv": [3, 4], "tint": [0.6, 0.55, 0.55]},
    }
    return m


def link(src, dst):
    if os.path.lexists(dst):
        os.remove(dst)
    os.symlink(os.path.relpath(src, os.path.dirname(dst)), dst)


def main():
    for sub in ("data/heroes", "data/weapons", "assets/heroes", "assets/weapons"):
        os.makedirs(os.path.join(TD, sub), exist_ok=True)
    # --- meshes
    h = json.load(open(f"{TD}/legacy_hero.json"))
    mats = hero_materials()
    h["name"] = ID
    h["materials"] = {k: mats.get(k, v) for k, v in h["materials"].items()}
    json.dump(h, open(f"{TD}/assets/heroes/{ID}.json", "w"), separators=(",", ":"))
    link(f"{TD}/legacy_hero.bin", f"{TD}/assets/heroes/{ID}.bin")
    w = json.load(open(f"{TD}/legacy_sword.json"))
    w["name"] = ID
    w["materials"] = {k: mats.get(k, v) for k, v in w["materials"].items()}
    w["tips"] = {"base": [0.0, 0.0, 0.5], "tip": [0.0, 0.0, 1.065]}
    # (the legacy sword file still carries bone indices and weights, so "skinned" stays true: the byte layout depends on it)
    json.dump(w, open(f"{TD}/assets/weapons/{ID}.json", "w"), separators=(",", ":"))
    link(f"{TD}/legacy_sword.bin", f"{TD}/assets/weapons/{ID}.bin")
    # --- hero json from hero.gd + combo.gd
    hero_gd = open(f"{GAME}/scripts/hero.gd").read()
    combo_gd = open(f"{GAME}/scripts/combo.gd").read()
    guard = to_json(gd_block(hero_gd, "GUARD"))
    poses = to_json(gd_block(hero_gd, "POSES"))
    attacks = to_json(gd_block(combo_gd, "ATTACKS"))
    moves = {}
    for mid in ("L1", "L2", "L3", "L4", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "MU"):
        a, ks = attacks[mid], poses[mid]
        hit = {"shape": "arc", "range": a["range"], "arc": a["arc"], "dmg": a["dmg"], "knock": a["knock"], "launch": a["launch"], "stun": 0.4,
               "stop": a["stop"], "ground": bool(a.get("ground", False)), "break": 0}
        mv = {"name": mid, "dur": a["dur"], "cancel": a["cancel"], "light": a["light"], "heavy": a["heavy"], "lunge": a["lunge"], "armor": mid[0] == "H",
              "turn": False, "hits": [dict(hit, t=t) for t in a["hits"]],
              "keys": [{"t": k[0], "spin": k[1], "lift": k[2], "pose": k[3]} for k in ks]}
        if mid == "MU":
            mv["loop"] = [0.8, 2.25]
        moves[mid] = mv
    hero = {"id": ID, "name": "Zhao Yun (legacy test)", "name_cn": "趙雲", "kingdom": "shu", "gender": "m", "height": 1.0, "weapon": ID, "stance": "one",
            "palette": {"main": "#e8e8e4", "accent": "#1c3f7a", "metal": "#c9d2de", "trim": "#c8923a", "fx": "#9fc4ff", "fx2": "#ffffff"},
            "guard_pose": guard, "moves": moves}
    json.dump(hero, open(f"{TD}/data/heroes/{ID}.json", "w"), indent=1)
    weapon = {"id": ID, "hero": ID, "name": "Legacy sword", "type": "sword", "grip": "one", "length": 1.2, "dual": False,
              "tiers": [{"name": "Legacy", "atk": 1.0, "reach": 1.0, "speed": 1.0, "element": "none", "skill": "none", "glow": 0.0, "cost": 0, "tint": "#c9d2de"}]}
    json.dump(weapon, open(f"{TD}/data/weapons/{ID}.json", "w"), indent=1)
    print("wrote", ID, "moves:", " ".join(moves))


if __name__ == "__main__":
    main()

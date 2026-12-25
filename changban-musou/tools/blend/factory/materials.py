"""Material descriptors for the factory.  Pure python (no bpy), so the preview tools can import it too.

A descriptor is a dict (see docs/factory/FORMAT.md).  Slots ask for one by role:

    m = materials.make("steel", tint="#c8d2e0")      # preset + overrides -> descriptor
    ctx.use("plate_main", "scale_plate", tint=...)   # registers a material name for this hero (Ctx.use calls make)

Tints are the values you would pass to Godot's Color(r, g, b): sRGB encoded, may exceed 1.0 for metals.
Shared tiling textures live in assets/char/tex.  Add new sets with `add_set` or by editing TEXSETS; the texture author
(tools/blend/texgen*.py) writes `<set>_col.png`, `<set>_nrm.png`, `<set>_orm.png`.
"""
import copy

# name -> (col, nrm, orm) relative to res://assets/ .   Files marked * are produced by texgen; the others are CC0 photos.
def _set(stem, ext="png", col="col", nrm="nrm", orm="orm"):
    return {"col": f"char/tex/{stem}_{col}.{ext}", "nrm": f"char/tex/{stem}_{nrm}.{ext}", "orm": f"char/tex/{stem}_{orm}.{ext}"}


TEXSETS = {
    "lamellar": _set("lamellar"),                                   # *  laced plates in rows
    "scale": _set("scale"),                                         # *  overlapping fish scales
    "steel": _set("steel"),                                         # *  hammered steel
    "trim": _set("trim"),                                           # *  cloud scroll relief (gold, bronze)
    "leather": {"col": "char/tex/brown_leather_Diffuse.jpg", "nrm": "char/tex/brown_leather_nor_gl.jpg", "orm": "char/tex/brown_leather_arm.jpg"},
    "linen": {"col": "char/tex/rough_linen_Diffuse.jpg", "nrm": "char/tex/rough_linen_nor_gl.jpg", "orm": "char/tex/rough_linen_arm.jpg"},
    "jacquard": {"col": "char/tex/quatrefoil_jacquard_fabric_Diffuse.jpg", "nrm": "char/tex/quatrefoil_jacquard_fabric_nor_gl.jpg", "orm": "char/tex/quatrefoil_jacquard_fabric_arm.jpg"},
}


def add_set(name, stem=None, ext="png", **kw):
    """Registers a new texture set `char/tex/<stem>_col.png` ... (stem defaults to name)."""
    TEXSETS[name] = _set(stem or name, ext, **kw)


def hexc(s, k=1.0):
    """'#rrggbb' -> [r, g, b] floats (sRGB encoded) times k."""
    if isinstance(s, (list, tuple)): return [float(x) * k for x in s[:3]]
    s = s.lstrip("#"); return [int(s[i:i + 2], 16) / 255.0 * k for i in (0, 2, 4)]


def _p(tex, uv, tint, **kw):
    d = {"shader": "char", **TEXSETS[tex], "uv": list(uv), "tint": list(tint)}
    d.update(kw); return d


L = (1 / .24, 1 / .235)
CLOTH = {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0}

# Base presets. Colors here are neutral; slots and the hero's `materials` block set the tint.
PRESETS = {
    # armor plates
    "lamellar":   _p("lamellar", L, (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.75, has_cord=1.0, cord_tint=[0.05, 0.16, 0.42], dirt=0.4),
    "scale_plate": _p("scale", (1 / .24, 1 / .24), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.72, dirt=0.22),
    "steel":      _p("steel", (4, 4), (1.45, 1.5, 1.6), gray=0.8, rough_mul=0.7, nrm_depth=0.45, dirt=0.25),
    "mirror":     _p("steel", (5, 5), (1.7, 1.72, 1.78), gray=0.95, rough_mul=0.35, nrm_depth=0.25, dirt=0.08),
    "blade":      _p("steel", (5, 5), (1.6, 1.65, 1.75), gray=0.95, rough_mul=0.42, nrm_depth=0.18, dirt=0.0),
    "trim":       _p("trim", (9, 9), (1.75, 1.12, 0.42), rough_mul=0.75, nrm_depth=0.8, dirt=0.2),
    "bronze":     _p("trim", (9, 9), (0.95, 0.62, 0.30), rough_mul=0.95, nrm_depth=0.8, dirt=0.4),
    # leather and wood
    "leather":    _p("leather", (3, 3), (0.55, 0.5, 0.5), dirt=0.3),
    "boot":       _p("leather", (3, 3), (0.4, 0.36, 0.36), dirt=0.8),
    "wood":       _p("leather", (2, 12), (0.55, 0.36, 0.22), dirt=0.2),
    # cloth
    "linen":      _p("linen", (5, 5), (0.95, 0.94, 0.9), dirt=0.3, **CLOTH),
    "silk":       _p("jacquard", (5, 5), (0.9, 0.9, 0.9), dirt=0.15, **CLOTH),
    "robe":       _p("linen", (5, 5), (0.085, 0.115, 0.215), sway=0.85, dirt=0.85, **CLOTH),
    "cord":       _p("linen", (20, 20), (0.1, 0.23, 0.5), gray=1.0, metal_mul=0.0, dirt=0.1),
    "tassel":     _p("linen", (20, 20), (0.5, 0.04, 0.03), dirt=0.0, **CLOTH),
    "plume":      _p("linen", (20, 20), (0.46, 0.04, 0.03), dirt=0.1, **CLOTH),
}


def make(preset, tint=None, **kw):
    """Descriptor from a preset. tint: '#rrggbb', [r,g,b] or None. Extra kwargs override descriptor keys
    (rough, metal and tex are accepted as shortcuts for rough_mul, metal_mul and a texture set name)."""
    d = copy.deepcopy(PRESETS[preset])
    if "tex" in kw:
        d.update(TEXSETS[kw.pop("tex")])
    if "rough" in kw: d["rough_mul"] = kw.pop("rough")
    if "metal" in kw: d["metal_mul"] = kw.pop("metal")
    if tint is not None: d["tint"] = hexc(tint)
    if "tint_mul" in kw:
        k = kw.pop("tint_mul"); d["tint"] = [x * k for x in d["tint"]]
    if "uv_mul" in kw:
        k = kw.pop("uv_mul"); d["uv"] = [x * k for x in d["uv"]]
    d.update(kw)
    return d


def skin_descriptor(hero, tint=(0.86, 0.76, 0.71), dirt=0.0):
    """Unique face and body skin maps written by the factory (assets/heroes/tex/<hero>_*)."""
    face = {"shader": "char", "col": f"heroes/tex/{hero}_head_col.png", "nrm": f"heroes/tex/{hero}_head_nrm.png", "use_uv1": True, "skin": 1.0,
            "metal_mul": 0.0, "rough_mul": 0.52, "dirt": dirt, "tint": list(tint)}
    body = dict(face, col=f"heroes/tex/{hero}_body_col.png", nrm=f"heroes/tex/{hero}_body_nrm.png")
    return {"face": face, "skin": body}


# --- textures ---  (generated by tools/blend/texreg.py from the texgen2 registry; edit the generators, not this block)
# Each set: files char/tex/<name>_{col,nrm,orm}.png.  Preset names equal the set names; extra colour variants follow their set.
DECALS = {}   # face decals: name -> RGBA png (neutral light on transparent; tint at use)
add_set("lamellar_small")
PRESETS["lamellar_small"] = _p("lamellar_small", (5.0, 5.0), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.75, has_cord=1.0, cord_tint=[0.05, 0.16, 0.42], dirt=0.35)
PRESETS["lamellar_small_red"] = _p("lamellar_small", (5.0, 5.0), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.75, has_cord=1.0, cord_tint=[0.5, 0.04, 0.03], dirt=0.35)
add_set("lamellar_large")
PRESETS["lamellar_large"] = _p("lamellar_large", (2.0, 2.0), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.7, has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.35)
PRESETS["lamellar_large_blue"] = _p("lamellar_large", (2.0, 2.0), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.7, has_cord=1.0, cord_tint=[0.05, 0.16, 0.42], dirt=0.35)
add_set("lamellar_rhino_red")
PRESETS["lamellar_rhino_red"] = _p("lamellar_rhino_red", (2.222, 2.222), (1.0, 1.0, 1.0), gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.15)
add_set("lamellar_rhino_black")
PRESETS["lamellar_rhino_black"] = _p("lamellar_rhino_black", (2.222, 2.222), (1.0, 1.0, 1.0), gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.15)
add_set("scale_fish")
PRESETS["scale_fish"] = _p("scale_fish", (4.167, 4.167), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.72, dirt=0.22)
add_set("scale_dragon")
PRESETS["scale_dragon"] = _p("scale_dragon", (1.667, 1.667), (1.1, 1.15, 1.25), gray=0.85, rough_mul=0.7, dirt=0.25)
PRESETS["scale_dragon_gold"] = _p("scale_dragon", (1.667, 1.667), (1.75, 1.12, 0.42), gray=0.85, rough_mul=0.55, dirt=0.25)
add_set("scale_pangolin")
PRESETS["scale_pangolin"] = _p("scale_pangolin", (2.5, 2.5), (0.95, 0.9, 0.85), gray=0.8, rough_mul=0.85, dirt=0.35)
add_set("chainmail")
PRESETS["chainmail"] = _p("chainmail", (3.333, 3.333), (1.2, 1.25, 1.35), gray=0.85, rough_mul=0.8, dirt=0.3)
add_set("brigandine")
PRESETS["brigandine"] = _p("brigandine", (2.5, 2.5), (0.5, 0.12, 0.1), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1.0, cord_tint=[0.8, 0.62, 0.25], dirt=0.5)
PRESETS["brigandine_blue"] = _p("brigandine", (2.5, 2.5), (0.1, 0.17, 0.38), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1.0, cord_tint=[0.8, 0.62, 0.25], dirt=0.5)
PRESETS["brigandine_leather"] = _p("brigandine", (2.5, 2.5), (0.42, 0.26, 0.15), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1.0, cord_tint=[0.8, 0.62, 0.25], dirt=0.5)
add_set("mirror_round")
PRESETS["mirror_round"] = _p("mirror_round", (2.778, 2.778), (1.3, 1.32, 1.38), gray=0.95, rough_mul=0.5, nrm_depth=0.7, has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.08)
PRESETS["mirror_round_gold"] = _p("mirror_round", (2.778, 2.778), (1.75, 1.12, 0.42), gray=0.95, rough_mul=0.5, nrm_depth=0.7, has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.08)
add_set("mirror_square")
PRESETS["mirror_square"] = _p("mirror_square", (3.333, 3.333), (1.3, 1.32, 1.38), gray=0.95, rough_mul=0.5, nrm_depth=0.7, has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.08)
add_set("banded_ribs")
PRESETS["banded_ribs"] = _p("banded_ribs", (2.222, 2.222), (1.45, 1.5, 1.6), gray=0.85, rough_mul=0.7, dirt=0.3)
add_set("studded_leather")
PRESETS["studded_leather"] = _p("studded_leather", (3.333, 3.333), (0.62, 0.45, 0.33), gray=0.9, rough_mul=0.9, dirt=0.45)
PRESETS["studded_leather_black"] = _p("studded_leather", (3.333, 3.333), (0.2, 0.18, 0.18), gray=0.9, rough_mul=0.9, dirt=0.45)
add_set("bone_horn")
PRESETS["bone_horn"] = _p("bone_horn", (2.0, 2.0), (0.95, 0.86, 0.66), gray=1.0, metal_mul=0.0, rough_mul=0.9, dirt=0.35)
PRESETS["horn_dark"] = _p("bone_horn", (2.0, 2.0), (0.3, 0.2, 0.13), gray=1.0, metal_mul=0.0, rough_mul=0.9, dirt=0.35)
add_set("bronze_hammered")
PRESETS["bronze_hammered"] = _p("bronze_hammered", (2.0, 2.0), (0.95, 0.62, 0.3), gray=0.9, rough_mul=0.9, nrm_depth=0.9, dirt=0.4)
PRESETS["brass_hammered"] = _p("bronze_hammered", (2.0, 2.0), (1.2, 0.95, 0.4), gray=0.9, rough_mul=0.9, nrm_depth=0.9, dirt=0.4)
add_set("steel_cloud")
PRESETS["steel_cloud"] = _p("steel_cloud", (2.222, 2.222), (1.45, 1.5, 1.6), gray=0.8, rough_mul=0.7, nrm_depth=0.9, dirt=0.2)
PRESETS["steel_cloud_gold"] = _p("steel_cloud", (2.222, 2.222), (1.75, 1.12, 0.42), gray=0.8, rough_mul=0.55, nrm_depth=0.9, dirt=0.2)
add_set("lacquer_lines")
PRESETS["lacquer_lines"] = _p("lacquer_lines", (2.0, 2.0), (0.035, 0.03, 0.03), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
PRESETS["lacquer_black"] = _p("lacquer_lines", (2.0, 2.0), (0.035, 0.03, 0.03), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
PRESETS["lacquer_red"] = _p("lacquer_lines", (2.0, 2.0), (0.55, 0.04, 0.03), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
PRESETS["lacquer_green"] = _p("lacquer_lines", (2.0, 2.0), (0.05, 0.22, 0.12), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
add_set("lacquer_plain")
PRESETS["lacquer_plain"] = _p("lacquer_plain", (2.0, 2.0), (0.2, 0.06, 0.04), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
PRESETS["lacquer_cinnabar"] = _p("lacquer_plain", (2.0, 2.0), (0.62, 0.05, 0.03), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
PRESETS["lacquer_umber"] = _p("lacquer_plain", (2.0, 2.0), (0.2, 0.07, 0.03), gray=1.0, metal_mul=0.0, rough_mul=1.0, has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1)
add_set("jade")
PRESETS["jade"] = _p("jade", (2.5, 2.5), (1.0, 1.0, 1.0), gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.0)
PRESETS["jade_white"] = _p("jade", (2.5, 2.5), (1.0, 0.98, 0.9), gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.0)
add_set("bronze_patina")
PRESETS["bronze_patina"] = _p("bronze_patina", (2.222, 2.222), (1.0, 1.0, 1.0), gray=0.0, rough_mul=1.0, dirt=0.3)
add_set("gold_filigree")
PRESETS["gold_filigree"] = _p("gold_filigree", (2.5, 2.5), (1.75, 1.12, 0.42), gray=0.9, rough_mul=0.8, nrm_depth=1.0, dirt=0.25)
PRESETS["silver_filigree"] = _p("gold_filigree", (2.5, 2.5), (1.5, 1.55, 1.65), gray=0.9, rough_mul=0.8, nrm_depth=1.0, dirt=0.25)
add_set("iron_orange")
PRESETS["iron_orange"] = _p("iron_orange", (1.818, 1.818), (1.0, 1.0, 1.0), gray=0.0, rough_mul=1.0, dirt=0.25)
PRESETS["iron_gold"] = _p("iron_orange", (1.818, 1.818), (1.0, 1.0, 1.0), gray=0.0, rough_mul=1.0, dirt=0.25)
add_set("pearls")
PRESETS["pearls"] = _p("pearls", (3.333, 3.333), (1.0, 1.0, 1.0), gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.0)
add_set("gems")
PRESETS["gems"] = _p("gems", (3.333, 3.333), (1.0, 1.0, 1.0), gray=0.0, rough_mul=1.0, dirt=0.0)
add_set("border_dragon")
PRESETS["border_dragon"] = _p("border_dragon", (2.5, 8.0), (0.941, 0.094, 0.157), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("border_wave")
PRESETS["border_wave"] = _p("border_wave", (2.5, 8.0), (0.102, 0.565, 0.91), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("border_keyfret")
PRESETS["border_keyfret"] = _p("border_keyfret", (2.5, 8.0), (0.227, 0.345, 0.847), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("border_lotus")
PRESETS["border_lotus"] = _p("border_lotus", (2.5, 8.0), (0.063, 0.69, 0.471), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("border_cloud")
PRESETS["border_cloud"] = _p("border_cloud", (2.5, 8.0), (0.416, 0.173, 0.941), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_dragon")
PRESETS["brocade_dragon"] = _p("brocade_dragon", (5.0, 5.0), (0.941, 0.094, 0.157), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_dragon_blue"] = _p("brocade_dragon", (5.0, 5.0), (0.165, 0.314, 0.941), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_cloud")
PRESETS["brocade_cloud"] = _p("brocade_cloud", (5.0, 5.0), (0.416, 0.173, 0.941), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_cloud_green"] = _p("brocade_cloud", (5.0, 5.0), (0.063, 0.69, 0.471), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_lotus")
PRESETS["brocade_lotus"] = _p("brocade_lotus", (5.0, 5.0), (0.063, 0.69, 0.471), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_lotus_rose"] = _p("brocade_lotus", (5.0, 5.0), (0.878, 0.314, 0.478), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_phoenix")
PRESETS["brocade_phoenix"] = _p("brocade_phoenix", (5.0, 5.0), (0.847, 0.102, 0.627), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_crane")
PRESETS["brocade_crane"] = _p("brocade_crane", (5.0, 5.0), (0.102, 0.604, 0.847), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_crane_white"] = _p("brocade_crane", (5.0, 5.0), (1.5, 1.5, 1.65), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.55, 0.6, 0.75], dirt=0.35)
add_set("brocade_diamond")
PRESETS["brocade_diamond"] = _p("brocade_diamond", (6.0, 6.0), (0.847, 0.29, 0.118), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_coin")
PRESETS["brocade_coin"] = _p("brocade_coin", (5.0, 5.0), (0.094, 0.722, 0.22), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_wave")
PRESETS["brocade_wave"] = _p("brocade_wave", (4.5, 4.5), (0.063, 0.659, 0.69), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_wave_navy"] = _p("brocade_wave", (4.5, 4.5), (0.165, 0.314, 0.941), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_plum")
PRESETS["brocade_plum"] = _p("brocade_plum", (5.0, 5.0), (0.91, 0.165, 0.408), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_bamboo")
PRESETS["brocade_bamboo"] = _p("brocade_bamboo", (4.0, 4.0), (0.188, 0.69, 0.188), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_tiger")
PRESETS["brocade_tiger"] = _p("brocade_tiger", (4.0, 4.0), (1.0, 0.541, 0.063), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.055, 0.028, 0.012], dirt=0.45)
add_set("brocade_keyfret")
PRESETS["brocade_keyfret"] = _p("brocade_keyfret", (5.0, 5.0), (0.227, 0.345, 0.847), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
PRESETS["brocade_keyfret_red"] = _p("brocade_keyfret", (5.0, 5.0), (0.878, 0.125, 0.165), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("brocade_pheasant")
PRESETS["brocade_pheasant"] = _p("brocade_pheasant", (5.0, 5.0), (0.604, 0.235, 0.063), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.35)
add_set("ribbon_stripe")
PRESETS["ribbon_stripe"] = _p("ribbon_stripe", (12.0, 12.0), (0.878, 0.094, 0.22), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.3)
PRESETS["ribbon_stripe_blue"] = _p("ribbon_stripe", (12.0, 12.0), (0.125, 0.251, 0.784), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.3)
add_set("ribbon_chevron")
PRESETS["ribbon_chevron"] = _p("ribbon_chevron", (12.0, 12.0), (0.165, 0.345, 0.878), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.3)
PRESETS["ribbon_chevron_green"] = _p("ribbon_chevron", (12.0, 12.0), (0.122, 0.627, 0.353), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.3)
add_set("ribbon_cloud")
PRESETS["ribbon_cloud"] = _p("ribbon_cloud", (12.0, 12.0), (0.416, 0.173, 0.941), gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=[0.95, 0.68, 0.2], dirt=0.3)
add_set("satin")
PRESETS["satin"] = _p("satin", (3.0, 3.0), (0.659, 0.69, 0.769), gray=1.0, cloth=1.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=1.0)
PRESETS["satin_red"] = _p("satin", (3.0, 3.0), (0.604, 0.102, 0.11), gray=1.0, cloth=1.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=1.0)
PRESETS["satin_gold"] = _p("satin", (3.0, 3.0), (0.847, 0.69, 0.251), gray=1.0, cloth=1.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=1.0)
add_set("hemp_coarse")
PRESETS["hemp_coarse"] = _p("hemp_coarse", (4.0, 4.0), (0.69, 0.58, 0.408), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.0)
PRESETS["hemp_dark"] = _p("hemp_coarse", (4.0, 4.0), (0.416, 0.333, 0.22), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.0)
add_set("cotton_fine")
PRESETS["cotton_fine"] = _p("cotton_fine", (5.0, 5.0), (0.847, 0.824, 0.769), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=0.8)
PRESETS["cotton_dark"] = _p("cotton_fine", (5.0, 5.0), (0.235, 0.259, 0.345), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=0.8)
add_set("quilted")
PRESETS["quilted"] = _p("quilted", (4.0, 4.0), (0.478, 0.416, 0.345), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.2)
PRESETS["quilted_red"] = _p("quilted", (4.0, 4.0), (0.541, 0.133, 0.125), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.2)
PRESETS["quilted_blue"] = _p("quilted", (4.0, 4.0), (0.173, 0.247, 0.416), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.2)
add_set("tattered")
PRESETS["tattered"] = _p("tattered", (3.0, 3.0), (0.549, 0.486, 0.392), gray=1.0, cloth=1.0, metal_mul=0.0, cut=0.5, has_cord=0, dirt=0.7, nrm_depth=1.0)
PRESETS["tattered_dark"] = _p("tattered", (3.0, 3.0), (0.227, 0.208, 0.188), gray=1.0, cloth=1.0, metal_mul=0.0, cut=0.5, has_cord=0, dirt=0.7, nrm_depth=1.0)
add_set("flag_cloth")
PRESETS["flag_cloth"] = _p("flag_cloth", (2.0, 2.0), (0.722, 0.659, 0.565), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
PRESETS["flag_red"] = _p("flag_cloth", (2.0, 2.0), (0.659, 0.157, 0.11), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
PRESETS["flag_blue"] = _p("flag_cloth", (2.0, 2.0), (0.141, 0.251, 0.478), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
PRESETS["flag_yellow"] = _p("flag_cloth", (2.0, 2.0), (0.784, 0.627, 0.173), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
add_set("fur_wolf")
PRESETS["fur_wolf"] = _p("fur_wolf", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.12, nrm_depth=1.0)
add_set("fur_tiger")
PRESETS["fur_tiger"] = _p("fur_tiger", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=1.0)
add_set("fur_leopard")
PRESETS["fur_leopard"] = _p("fur_leopard", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=1.0)
add_set("fur_bear")
PRESETS["fur_bear"] = _p("fur_bear", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.15, nrm_depth=1.0)
add_set("fur_white")
PRESETS["fur_white"] = _p("fur_white", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=0.9)
PRESETS["fur_grey"] = _p("fur_white", (2.0, 2.0), (0.541, 0.541, 0.565), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=0.9)
PRESETS["fur_cream"] = _p("fur_white", (2.0, 2.0), (0.941, 0.863, 0.706), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=0.9)
add_set("sheepskin")
PRESETS["sheepskin"] = _p("sheepskin", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.2, nrm_depth=1.0)
PRESETS["sheepskin_dark"] = _p("sheepskin", (2.0, 2.0), (0.416, 0.353, 0.29), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.2, nrm_depth=1.0)
add_set("reptile_scale")
PRESETS["reptile_scale"] = _p("reptile_scale", (4.0, 4.0), (0.361, 0.416, 0.235), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.3, nrm_depth=1.0)
PRESETS["reptile_brown"] = _p("reptile_scale", (4.0, 4.0), (0.416, 0.29, 0.188), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.3, nrm_depth=1.0)
PRESETS["reptile_dark"] = _p("reptile_scale", (4.0, 4.0), (0.173, 0.227, 0.188), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.3, nrm_depth=1.0)
add_set("leather_dark")
PRESETS["leather_dark"] = _p("leather_dark", (3.0, 3.0), (0.478, 0.353, 0.267), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.35, nrm_depth=1.0)
PRESETS["leather_black"] = _p("leather_dark", (3.0, 3.0), (0.165, 0.149, 0.141), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.35, nrm_depth=1.0)
PRESETS["leather_red"] = _p("leather_dark", (3.0, 3.0), (0.478, 0.18, 0.133), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.35, nrm_depth=1.0)
add_set("leather_cracked")
PRESETS["leather_cracked"] = _p("leather_cracked", (3.0, 3.0), (0.431, 0.322, 0.251), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.5, nrm_depth=1.1)
PRESETS["leather_cracked_black"] = _p("leather_cracked", (3.0, 3.0), (0.227, 0.196, 0.173), gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.5, nrm_depth=1.1)
add_set("straw_weave")
PRESETS["straw_weave"] = _p("straw_weave", (6.0, 6.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.25, nrm_depth=1.0)
add_set("bamboo_weave")
PRESETS["bamboo_weave"] = _p("bamboo_weave", (4.0, 4.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.25, nrm_depth=1.0)
add_set("wood_dark")
PRESETS["wood_dark"] = _p("wood_dark", (2.0, 6.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=0.8)
PRESETS["wood_red_lacquer"] = _p("wood_dark", (2.0, 6.0), (0.878, 0.314, 0.173), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=0.8)
PRESETS["wood_black_lacquer"] = _p("wood_dark", (2.0, 6.0), (0.29, 0.267, 0.259), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=0.8)
add_set("wood_light")
PRESETS["wood_light"] = _p("wood_light", (2.0, 6.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.2, nrm_depth=1.0)
PRESETS["wood_mid"] = _p("wood_light", (2.0, 6.0), (0.784, 0.604, 0.408), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.2, nrm_depth=1.0)
PRESETS["wood_weathered"] = _p("wood_light", (2.0, 6.0), (0.604, 0.565, 0.518), gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.2, nrm_depth=1.0)
add_set("paper_scroll")
PRESETS["paper_scroll"] = _p("paper_scroll", (2.0, 2.0), (1.0, 1.0, 1.0), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.05, nrm_depth=0.9)
PRESETS["paper_old"] = _p("paper_scroll", (2.0, 2.0), (0.847, 0.722, 0.502), gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.05, nrm_depth=0.9)
add_set("rope_cord")
PRESETS["rope_cord"] = _p("rope_cord", (4.0, 4.0), (0.659, 0.565, 0.376), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
PRESETS["rope_red"] = _p("rope_cord", (4.0, 4.0), (0.541, 0.11, 0.078), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
PRESETS["rope_dark"] = _p("rope_cord", (4.0, 4.0), (0.29, 0.235, 0.165), gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0)
add_set("hair_straight")
PRESETS["hair_straight"] = _p("hair_straight", (3.0, 3.0), (0.29, 0.227, 0.188), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("hair_wavy")
PRESETS["hair_wavy"] = _p("hair_wavy", (3.0, 3.0), (0.353, 0.263, 0.2), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("hair_coarse_white")
PRESETS["hair_coarse_white"] = _p("hair_coarse_white", (2.5, 2.5), (0.949, 0.937, 0.91), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("beard_straight")
PRESETS["beard_straight"] = _p("beard_straight", (4.0, 4.0), (0.251, 0.188, 0.165), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("beard_curly")
PRESETS["beard_curly"] = _p("beard_curly", (4.0, 4.0), (0.227, 0.165, 0.133), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("hair_braided")
PRESETS["hair_braided"] = _p("hair_braided", (5.0, 5.0), (0.29, 0.227, 0.188), gray=1.0, metal_mul=0.0, rough_mul=1.0)
add_set("feather_pheasant")
PRESETS["feather_pheasant"] = _p("feather_pheasant", (1.0, 1.0), (0.827, 0.675, 0.424), gray=1.0, metal_mul=0.0, rough_mul=1.0, cut=0.5, use_uv1=True)
add_set("feather_crane")
PRESETS["feather_crane"] = _p("feather_crane", (1.0, 1.0), (0.957, 0.945, 0.918), gray=1.0, metal_mul=0.0, rough_mul=1.0, cut=0.5, use_uv1=True)
add_set("beast_relief")
PRESETS["beast_relief"] = _p("beast_relief", (1.0, 1.0), (0.878, 0.69, 0.314), gray=1.0, metal_mul=1.0, rough_mul=1.0, cut=0.5, use_uv1=True)
DECALS["scar_1"] = {"png": "char/tex/decals/scar_1.png", "tint": (0.761, 0.486, 0.455)}
DECALS["scar_2"] = {"png": "char/tex/decals/scar_2.png", "tint": (0.722, 0.439, 0.416)}
DECALS["scar_3"] = {"png": "char/tex/decals/scar_3.png", "tint": (0.788, 0.553, 0.518)}
DECALS["warpaint_1"] = {"png": "char/tex/decals/warpaint_1.png", "tint": (0.702, 0.149, 0.118)}
DECALS["warpaint_2"] = {"png": "char/tex/decals/warpaint_2.png", "tint": (0.941, 0.925, 0.878)}
DECALS["brow_thin"] = {"png": "char/tex/decals/brow_thin.png", "tint": (0.165, 0.114, 0.086)}
DECALS["brow_thick"] = {"png": "char/tex/decals/brow_thick.png", "tint": (0.145, 0.098, 0.071)}
DECALS["brow_upswept"] = {"png": "char/tex/decals/brow_upswept.png", "tint": (0.137, 0.09, 0.063)}
DECALS["wrinkle_1"] = {"png": "char/tex/decals/wrinkle_1.png", "tint": (0.42, 0.29, 0.235)}
DECALS["wrinkle_2"] = {"png": "char/tex/decals/wrinkle_2.png", "tint": (0.42, 0.29, 0.235)}
# --- end textures ---

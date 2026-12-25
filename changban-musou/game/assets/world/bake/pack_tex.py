"""Packs CC0 PBR sets (Poly Haven, ambientCG) into 2 RGBA PNGs per ground layer, for the ground shader.
    python3 -I pack_tex.py <out dir> [id ...]      default ids = all NEW layers (grass gravel rock snow loess cobble needles ash sand marsh)
    python3 -I pack_tex.py <out dir> mud dry leaf  the three old layers (sources in assets-src/polyhaven/tex, unchanged recipe)
  ground_<id>_a.png = sRGB diffuse (rgb) + height (a, 1..99 percentile stretched to 0..1)
  ground_<id>_n.png = normal GL x,y (rg) + roughness (b) + ambient occlusion (a)
Sources are fetched by tools/world/fetch_world.py into assets-src/world_dl/{ph_tex,acg}/<name>/ (never executed, only read as images).
Recolour: "grade" = global HSV edit {"h": degrees shift, "s": multiplier, "v": multiplier, "gamma": g}  (e.g. burnt ash, dead autumn grass)
          "remap" = selective, turns one hue band into another {"from": hue, "width": hue, "to": hue, "s": mult, "v": mult}, hue in PIL units 0..255  (old dead-leaf recipe)
Size: the third field of SETS. 1024 for all new layers: with MetalFX 0.67 the screen shows about 300 px per metre near the hero, so a 1k tile of 2-4 m already out-resolves it,
      and 10 layers at 2k would be 250 MB (a 2k pair is 25 MB, a 1k pair 6 MB). Change one number to get 2048 again.
Also prints a seam value per layer (difference across the wrap-around edge / difference between neighbouring pixels; about 1 = tiles without a visible seam)."""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.realpath(os.path.join(HERE, "..", "..", "..", "..", "..", "assets-src", "world_dl"))
OLD = os.path.realpath(os.path.join(HERE, "..", "..", "..", "..", "..", "assets-src", "polyhaven", "tex"))

# id: (kind, source set, size, grade, remap)     kind: ph | acg | old
SETS = {
    "grass":   ("acg", "Grass004",        1024, {"s": 1.12, "v": 1.0}, None),
    "gravel":  ("acg", "Gravel033",       1024, None, None),
    "rock":    ("ph",  "gray_rocks",      1024, {"s": 0.6, "v": 1.0}, None),
    "snow":    ("acg", "Snow004",         1024, None, None),
    "loess":   ("acg", "Ground087",       1024, {"h": 3, "s": 0.62, "v": 1.02}, None),
    "cobble":  ("acg", "PavingStones046", 1024, {"s": 0.55, "v": 0.92}, None),
    "needles": ("ph",  "forest_leaves_04", 1024, None, None),
    "ash":     ("ph",  "burned_ground_01", 1024, {"s": 0.25, "v": 0.42, "gamma": 1.1}, None),
    "sand":    ("ph",  "dense_sand",      1024, None, None),
    "marsh":   ("ph",  "mud_forest",      1024, None, None),
    # old layers (already shipped; only run when named)
    "mud":     ("old", "brown_mud_03",    2048, None, None),
    "dry":     ("old", "withered_grass",  2048, None, None),
    "leaf":    ("old", "brown_mud_leaves_01", 2048, None, {"from": 80, "width": 45, "to": 24, "s": 0.35, "v": 0.30}),
}
ROUGH = {"marsh": 0.6}   # wet mud: roughness multiplier
NEW = ["grass", "gravel", "rock", "snow", "loess", "cobble", "needles", "ash", "sand", "marsh"]


def ld(p, mode):
    return Image.open(p).convert(mode)


def paths(kind, name):
    """diffuse, normal GL, rough, ao, height  (rough/ao may come from one packed 'arm' map)"""
    if kind == "acg":
        b = f"{DL}/acg/{name}/{name}_2K-JPG_"
        ao = b + "AmbientOcclusion.jpg"
        return dict(diff=b + "Color.jpg", nor=b + "NormalGL.jpg", rough=b + "Roughness.jpg", ao=ao if os.path.exists(ao) else None, disp=b + "Displacement.jpg")
    if kind == "ph":
        b = f"{DL}/ph_tex/{name}/{name}_"
    else:
        b = f"{OLD}/{name}/{name}_"
    return dict(diff=b + "Diffuse.jpg", nor=b + "nor_gl.jpg", arm=b + "arm.jpg", disp=b + "Displacement.jpg")


def hsv_edit(img, grade=None, remap=None):
    hsv = np.asarray(img.convert("HSV")).astype(np.float32)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    if remap:   # hue band -> other hue (dead leaves)
        # hue numbers here are PIL units (0..255): 80 = green, 24 = brown gold (the old dead-leaf recipe, unchanged)
        band = np.clip(1.0 - np.abs(h - remap["from"]) / remap["width"], 0, 1)
        h = h * (1 - band) + remap["to"] * band
        s = s * (1 - (1 - remap["s"]) * band)
        v = v * (1 - (1 - remap["v"]) * band)
    if grade:
        h = (h + grade.get("h", 0) * 255.0 / 360.0) % 256
        s = s * grade.get("s", 1.0)
        v = v * grade.get("v", 1.0)
    out = np.dstack([h, s, v]).clip(0, 255).astype(np.uint8)
    res = Image.fromarray(out, "HSV").convert("RGB")
    if grade and grade.get("gamma", 1.0) != 1.0:
        a = (np.asarray(res).astype(np.float32) / 255.0) ** grade["gamma"]
        res = Image.fromarray((a * 255).astype(np.uint8), "RGB")
    return res


def seam(rgb):
    a = rgb.astype(np.float32)
    wrap = np.abs(a[:, 0] - a[:, -1]).mean() + np.abs(a[0] - a[-1]).mean()
    inner = np.abs(a[:, 1:] - a[:, :-1]).mean() + np.abs(a[1:] - a[:-1]).mean()
    return wrap / max(inner, 1e-6)


def pack(out, lid):
    kind, name, size, grade, remap = SETS[lid]
    p = paths(kind, name)
    sz = (size, size)
    diff = ld(p["diff"], "RGB")
    if grade or remap:
        diff = hsv_edit(diff, grade, remap)
    disp = ld(p["disp"], "L").resize(sz, Image.LANCZOS)
    nor = ld(p["nor"], "RGB").resize(sz, Image.LANCZOS)
    diff = diff.resize(sz, Image.LANCZOS)
    if "arm" in p:
        arm = np.asarray(ld(p["arm"], "RGB").resize(sz, Image.LANCZOS))
        ao, rough = arm[..., 0], arm[..., 1]
    else:
        rough = np.asarray(ld(p["rough"], "L").resize(sz, Image.LANCZOS))
        ao = np.asarray(ld(p["ao"], "L").resize(sz, Image.LANCZOS)) if p["ao"] else np.full((size, size), 255, np.uint8)
    if lid in ROUGH:
        rough = np.clip(rough.astype(np.float32) * ROUGH[lid], 0, 255).astype(np.uint8)
    d = np.asarray(disp).astype(np.float32)
    lo, hi = np.percentile(d, 1), np.percentile(d, 99)
    d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    dn = np.asarray(diff)
    a = np.dstack([dn, (d * 255).astype(np.uint8)])
    n = np.asarray(nor)
    nr = np.dstack([n[..., 0], n[..., 1], rough, ao])
    Image.fromarray(a, "RGBA").save(f"{out}/ground_{lid}_a.png", optimize=False, compress_level=9)
    Image.fromarray(nr, "RGBA").save(f"{out}/ground_{lid}_n.png", optimize=False, compress_level=9)
    sa = os.path.getsize(f"{out}/ground_{lid}_a.png") / 1e6
    sn = os.path.getsize(f"{out}/ground_{lid}_n.png") / 1e6
    print(f"ground_{lid}: {name} {size}px  a {sa:.1f} MB  n {sn:.1f} MB  seam {seam(dn):.2f}  rough mean {rough.mean():.0f}")


if __name__ == "__main__":
    out = sys.argv[1]
    ids = sys.argv[2:] or NEW
    os.makedirs(out, exist_ok=True)
    for i in ids:
        pack(out, i)

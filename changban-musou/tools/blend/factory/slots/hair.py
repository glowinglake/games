"""Hair.  `avatar` keeps the hair cards of the Rocketbox avatar (alpha textured), recolored by `color`.
Styles that build their own hair (topknot, long, braids ...) are added by the head modules (hair_styles.py).

Options: color (hex tint of the hair), cards (bool, default true for `avatar`)
"""
import os
import numpy as np
from . import style
from .. import core, materials as M
from . import face as F


# Headgear style -> how much of the head it covers: 'none' (bare head or only a band), 'cap' (cloth cap or headband over the hair: hair keeps a thin shell),
# 'full' (closed helmet: no scalp shell; only tails, braids and locks that hang out below).  The headgear agent adds its own entries (plain dict).
COVERS = {"band_topknot": "none", "iron_helmet": "full", "none": "none"}
# Headgear styles that build their own topknot (the hair slot then builds no knot of its own)
OWNS_KNOT = {"band_topknot"}


def _hair_texture(c):
    d = os.path.join(core.AV, c.avatar)
    m = [f for f in os.listdir(d) if f.endswith("opacity_color.tga")]
    out = os.path.join(core.ROOT, "next", "game", "assets", "heroes", "tex"); os.makedirs(out, exist_ok=True)
    dst = f"{out}/{c.id}_hair.png"
    if m:
        a = F._img(os.path.join(d, m[0]), 1024); F.save_png(dst, a)
        return f"heroes/tex/{c.id}_hair.png"
    return "char/tex/hero_hair.png" if c.avatar == "Male_Adult_09" else None


@style("hair", "avatar", default=True, doc="The avatar's own hair cards, recolored.", options={"color": "tint hex"})
def avatar_hair(c, o):
    fl = (getattr(c, "region_groups", {}) or {}).get("hair")
    if not fl or c.soldier: return
    tex = _hair_texture(c)
    if not tex: return
    c.mats["hair"] = {"shader": "hair", "col": tex, "tint": M.hexc(o.get("color", "#8a7c78"), 1.0) if o.get("color") else [0.6, 0.55, 0.55], "use_uv1": True}
    c.slot_of["hair"] = "hair"
    bv = c.bv; used = sorted({i for f, _ in fl for i in f}); mp = {i: n for n, i in enumerate(used)}
    c.b.push_faces([bv[i] for i in used], [[mp[i] for i in f] for f, _ in fl], [c.W[i] for i in used], [u for _, u in fl], [u for _, u in fl], "hair")


@style("hair", "none", doc="No hair (bald, or covered by headgear).")
def no_hair(c, o):
    pass

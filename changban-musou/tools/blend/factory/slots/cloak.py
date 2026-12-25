"""Cloak.  cape: the flowing cloth-sim cape of Zhao Yun (GPU cape shader).  soldier_cloak: fixed pleated mesh cloak (soldiers).  none.

Options: color (outer hex), lining (hex), length (m), width_top, width_bottom
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .. import core, materials as M
from ..core import hexc, IDX, BONES
from ..geo import ss


@style("cloak", "cape", default=True, doc="Long cloth-simulated cape pinned across the shoulders (cape shader: outer cloth, lining, embroidered border).",
       options={"color": "outer hex (alias outer)", "lining": "hex", "length": "m or word waist|hip|thigh|knee|calf|ankle (default 1.2)", "width_top": "m", "width_bottom": "m",
                "pattern": "texture set or word for the weave / embroidery (brocade_cloud, gold_clouds ...; alias embroidery)", "trim": "hex hint for the border colour",
                "clasp": "jade|bronze|gold|beast|#hex clasp at the throat", "collar": "stand | fur (rigid collar at the neck)", "fur": "white|wolf|grey|bear|cream (collar fur)"})
def cape(c, o):
    outer = c.color(o.get("color", o.get("outer")), c.palette.get("main", "#e8e8e4")); lining = c.color(o.get("lining"), c.palette.get("accent", "#1c3f7a"))
    c.mats["cape"] = {"shader": "cape", "col": "char/tex/quatrefoil_jacquard_fabric_Diffuse.jpg", "nrm": "char/tex/quatrefoil_jacquard_fabric_nor_gl.jpg", "tint": hexc(outer, 1.0), "lining": hexc(lining, .8)}
    c.slot_of["cape"] = "cloak"
    if any(k in o for k in ("pattern", "embroidery", "trim", "clasp", "collar")) or isinstance(o.get("length"), str):       # new options (cloak_mantle helpers); defaults above stay identical
        from . import cloak_mantle as CM
        ts = CM.pattern_set(o.get("pattern") or o.get("embroidery"))
        if ts: c.mats["cape"].update({k: v for k, v in ts.items() if k in ("col", "nrm")})
        if o.get("trim"): c.mats["cape"]["trim"] = hexc(c.color(o.get("trim"), "#c8923a"))
        CM._collar(c, o, outer); CM.clasp_of(c, o)
    chest = c.P["chest"]; pins = []
    for i in range(11):
        u = i / 5.0 - 1.0
        pins.append(chest + V((-math.sin(u * 1.25) * .225, -(-math.cos(u * 1.25) * .178 + .004), .128 - abs(u) * .022)))     # chest-local offsets of the legacy cape, in Blender axes
    if isinstance(o.get("length"), str):
        from . import cloak_mantle as CM
        L = CM.cloak_len(c, o.get("length"), 1.20, pins[5].z)
    else: L = float(o.get("length", 1.20))
    wt = float(o.get("width_top", .66)); wb = float(o.get("width_bottom", 1.62))
    from . import cloak_lib as CL, cloak_mantle as CM          # same cloth entry as c.cloth(...); CL.sheet only adds the static preview proxy when FACTORY_CLOTH_PROXY=1
    CL.sheet(c, "cape", "chest", pins, L, [wt, wb], "cape", gpu=True, proxy_desc=CM.proxy_of(c.mats["cape"], outer, CM.pattern_set(o.get("pattern") or o.get("embroidery"))), drag=.988, weight=9.8, air=4.2)


@style("cloak", "soldier_cloak", doc="Pleated cloak mesh gathered at the shoulders (game shader sways it).", options={"color": "hex"})
def soldier_cloak(c, o):
    b = c.b; Z = c.Z
    mat = c.use("cloak_cloth", "linen", tint=hexc(c.color(o.get("color"), "#2a3a5a")), sway=1.0, dirt=.8, gray=1.0, cloth=1.0, metal_mul=0.0)
    trim = c.use("cloak_trim", "linen", tint=hexc(c.color(o.get("color"), "#2a3a5a"), .8))
    def cloak_w(p, *_):
        z = V(p).z; a = ss(Z(1.36), Z(1.05), z); w = np.zeros(len(BONES)); w[IDX["chest"]] = (1 - a); w[IDX["spine1"]] = a * .45; w[IDX["pelvis"]] = a * .55; return w
    ph = c.rng.random(6) * 6.28; ct = np.linspace(-1, 1, 33); rows = []; NC = 13; hem = Z(.44); cyz = c.cy(Z(1.0))
    def skirt_r(t, k):
        return c.Rt(Z(1.0), t) + .012 + (.3 - c.Rt(Z(1.0), t)) * k ** .8
    for a in range(NC + 1):
        k = a / NC; z = Z(1.452) - (Z(1.452) - Z(.50)) * k; row = []
        for u in ct:
            t = math.pi + u * (1.02 + .34 * k)
            base = (.165 + .030 * k if a < 2 else max(c.Rt(min(max(z, Z(.97)), Z(1.43)), t) + .050, .17))
            if z < Z(1.02): base = max(base, skirt_r(t, (Z(1.02) - z) / (Z(1.02) - hem)) + .050)
            pl = (math.sin(u * 17 + ph[0]) + .55 * math.sin(u * 29 + ph[1]) + .3 * math.sin(u * 9 + ph[2])); r = base + .018 + .10 * k ** 1.5 + pl * (.006 + .030 * k ** .8)
            row.append(V((math.sin(t) * r * (1.02 if a else 1.0), c.cy(Z(1.2)) - math.cos(t) * r, z + .020 * (1 - abs(u)) * (1 - k) - .012 * math.sin(u * 7) * k)))
        rows.append(row)
    rows = rows[::-1]; b.grid(rows, b.metric(rows), cloak_w, mat, ref=lambda p: V((0, c.cy(Z(1.2)), p[2])))
    b.tube(rows[-1], .010, trim, cloak_w, 6)


@style("cloak", "none", doc="No cloak.")
def no_cloak(c, o): pass

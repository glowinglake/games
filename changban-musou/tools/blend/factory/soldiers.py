"""Crowd soldiers: 5 armies x 4 types, built by the hero factory (real Rocketbox bodies), weapons baked into the mesh.
Entry: tools/blend/soldier_factory.py.  Docs: docs/factory/SOLDIERS.md.

  appearance(army, kind, variant) -> hero dict (appearance block for build.run style slots)
  run(army, kind, variant, out_dir)  builds LOD 0, mid, far  (skinned, crowd = true, 22 bones as the heroes)

Weapon axis convention (same as the old soldier_a): the weapon lies along the grip axis of the hand (hand rest basis column Z), the palm is
`hand_frame()[0]`.  Everything here works in Blender axes (front -Y, left +X, up +Z), see geo.py.
"""
import math
import os
import time
import json
import numpy as np
import bpy
from mathutils import Vector as V

from . import core, export, materials as M, slots
from .core import IDX, BONES, REF_HEIGHT, hexc
from .geo import ss
from .slots import style
from .slots import face as F
from .slots import torso as T
from .slots.headgear import iron_helmet

ROOT = core.ROOT
OUT = os.path.join(ROOT, "next", "game", "assets", "soldiers")
ARMIES = ["wei", "shu", "wu", "yellow", "other"]
KINDS = ["spear", "sword", "archer", "captain"]
LOD_TARGET = {"spear": (10500, 3100, 1000), "sword": (11500, 3200, 1050), "archer": (9500, 2900, 950), "captain": (13000, 3500, 1200)}

# ------------------------------------------------------------------------------------------------ army looks
# main: cloak/cloth, dark: shadow cloth, plume, metal: armor plate tint, trim: edge/fitting, leather, cord: lacing, emblem: painted shield/banner mark
ARMY = {
    "wei": dict(name="Wei", main="#1d3d8f", dark="#13275c", plume="#2a5bd4", metal="#2c2f3a", trim="#aeb6c6", trim_preset="steel", leather="#2b2830", cord="#2a5bd4", wood="#3a3a44",
                emblem="#e8ecf6", shield="#1d3d8f", plate="lamellar", helm="#2c2f3a", head="ji", sword="dao", shield_kind="rect", emblem_shape="compass",
                skin="default", av=["Male_Adult_05", "Male_Adult_14"], motif="blue plume, black lamellar"),
    "shu": dict(name="Shu", main="#2f8a3c", dark="#1d5a28", plume="#35a84a", metal="#7a5a3a", trim="#b0803c", trim_preset="bronze", leather="#6b4a2c", cord="#2f8a3c", wood="#6a4a2a",
                emblem="#f0e6c0", shield="#3a7a3a", plate="studded_leather", helm="#8a6a3a", head="leaf", sword="jian", shield_kind="round", emblem_shape="stripes",
                skin="tan", av=["Male_Adult_03", "Male_Adult_11"], motif="green, leather and bronze"),
    "wu": dict(name="Wu", main="#b32622", dark="#6e1412", plume="#d8352c", metal="#a3231c", trim="#d8a040", trim_preset="trim", leather="#5a2a1c", cord="#d8a040", wood="#5a3220",
               emblem="#f2d27a", shield="#b32622", plate="lacquer_cinnabar", helm="#a3231c", head="wide", sword="dao", shield_kind="round", emblem_shape="sun",
               skin="ruddy", av=["Male_Adult_07", "Male_Adult_16"], motif="red lacquer"),
    "yellow": dict(name="Yellow Turbans", main="#d4aa28", dark="#8a6a1a", plume="#e6c038", metal="#8a7a50", trim="#6a5a3a", trim_preset="leather", leather="#6a5538", cord="#e6c038", wood="#8a7040",
                   emblem="#e8c030", shield="#7a6238", plate="linen", helm="#8a7a50", head="pole", sword="cleaver", shield_kind="round", emblem_shape="disc",
                   skin="tan", av=["Male_Adult_01", "Male_Adult_12"], motif="yellow wrap and hemp"),
    "other": dict(name="Dong Zhuo", main="#1c1a1e", dark="#0e0d10", plume="#8a1020", metal="#232226", trim="#8a1a22", trim_preset="bronze", leather="#2a2022", cord="#8a1a22", wood="#2a2220",
                  emblem="#b01c2a", shield="#1c1a1e", plate="lamellar_rhino_black", helm="#232226", head="fork", sword="cleaver", shield_kind="rect", emblem_shape="fangs",
                  skin="dark", av=["Male_Adult_10", "Male_Adult_13"], motif="black and crimson, horns and fur"),
}
GOLD = "#c8923a"


def appearance(army, kind, variant="a"):
    """Hero json (id, stance, height, appearance block) of one soldier."""
    A = ARMY[army]; v = 0 if variant == "a" else 1
    seed = sum(map(ord, army + kind + variant)); rng = np.random.default_rng(seed)       # stable per name (python hash() is salted)
    height = {"spear": 1.0, "sword": 0.99, "archer": 0.97, "captain": 1.05}[kind] + (rng.random() - .5) * .06 + (0.02 if v else -0.01)
    bulk = {"spear": 1.0, "sword": 1.04, "archer": .94, "captain": 1.08}[kind] + (rng.random() - .5) * .05
    avatar = A["av"][v]
    app = {"body": {"avatar": avatar, "bulk": round(bulk, 3), "belly": .0, "sleeves": "cloth", "trousers": "cloth", "boots": "boot",
                    "sleeve_color": A["dark"], "trousers_color": A["dark"], "boot_color": "#4a4038"},
           "face": {"style": "soldier_face", "expression": "stern", "skin": A["skin"]},
           "hair": None, "height": round(height, 3), "materials": {}}
    heavy = army in ("wei", "wu", "other", "shu")
    pl = dict(color=A["metal"], trim=A["trim"], cord=A["cord"])
    app["torso"] = dict(style="lamellar_cuirass", **pl)
    app["skirt"] = dict(style="soldier_tassets", robe=A["main"], plate=A["metal"], length=.44)
    app["shoulders"] = dict(style="soldier_lames", color=A["metal"])
    app["arms"] = dict(style="leather_bracers", color=A["leather"])
    app["legs"] = dict(style="soldier_greaves", color=A["metal"], boot="#4a4038")
    app["cloak"] = dict(style="soldier_cloak", color=A["main"])
    app["headgear"] = dict(style="sol_helm", color=A["helm"], plume=A["plume"], trim=A["trim"], crest="horns" if army == "other" else "plain", fur=(army == "other"))
    stance = "two"
    if army == "yellow":
        app["torso"] = dict(style="sol_tunic", color=A["main"], cord=A["main"], belt=A["leather"], under=A["leather"])
        app["shoulders"] = False; app["arms"] = False; app["legs"] = False
        app["skirt"] = dict(style="robe_only", robe=A["leather"], length=.46); app["cloak"] = False
        app["headgear"] = dict(style="sol_turban", color=A["main"], tail=A["dark"])
        app["body"]["sleeve_color"] = A["leather"]; app["body"]["trousers_color"] = A["leather"]
    if kind == "sword":
        stance = "one"; app["hands"] = {"r": "grip", "l": "grip"}
        if army != "yellow": app["cloak"] = False
        else: app["cloak"] = False
    elif kind == "archer":
        stance = "bow"; app["cloak"] = False; app["shoulders"] = False
        app["skirt"] = dict(style="robe_only", robe=A["main"], length=.46)
        app["legs"] = False if army == "yellow" else dict(style="soldier_greaves", color=A["leather"], boot="#4a4038")
        app["headgear"] = dict(style="sol_cap", color=A["main"], band=A["leather"], fur=(army == "other"), plume=A["plume"])
        if army == "yellow": app["headgear"] = dict(style="sol_turban", color=A["main"], tail=A["dark"])
        if army != "yellow": app["torso"] = dict(style="lamellar_cuirass", **dict(pl, color=A["leather"], cord=A["main"]))
        app["body"]["sleeve_color"] = A["main"]; app["body"]["trousers_color"] = A["dark"]
        app["arms"] = dict(style="leather_bracers", color=A["leather"])
    elif kind == "captain":
        stance = "one"; app["hands"] = {"r": "grip", "l": "relaxed"}
        app["torso"] = dict(style="scale_cuirass", color=A["metal"], trim=GOLD if army != "yellow" else A["trim"], cord=A["cord"], mirrors=True, buttons=True, waist_cord=True)
        app["shoulders"] = dict(style="lames", color=A["metal"], trim=GOLD if army != "yellow" else A["trim"], lames=4)
        app["arms"] = dict(style="bracers", color=A["metal"], trim=GOLD if army != "yellow" else A["trim"])
        app["legs"] = dict(style="soldier_greaves", color=A["metal"], boot="#4a4038")
        app["skirt"] = dict(style="soldier_tassets", robe=A["main"], plate=A["metal"], length=.40)
        app["cloak"] = dict(style="soldier_cloak", color=A["main"])
        app["headgear"] = dict(style="sol_helm", color=A["helm"], plume=A["plume"], trim=GOLD, crest="fan" if army != "other" else "horns", fur=(army == "other"), big=True)
        if army == "yellow":
            app["torso"] = dict(style="lamellar_cuirass", color=A["metal"], trim=A["trim"], cord=A["main"])
            app["shoulders"] = dict(style="soldier_lames", color=A["leather"]); app["arms"] = dict(style="leather_bracers", color=A["leather"])
            app["legs"] = dict(style="soldier_greaves", color=A["leather"], boot="#4a4038"); app["headgear"] = dict(style="sol_turban", color=A["main"], tail=A["dark"], big=True)
            app["cloak"] = dict(style="soldier_cloak", color=A["dark"])
    return {"id": f"{army}_{kind}" + ("" if variant == "a" else "_" + variant), "stance": stance, "height": app["height"], "gender": "m", "appearance": app,
            "palette": {"main": A["main"], "accent": A["cord"], "metal": A["metal"], "trim": A["trim"]}}


# ------------------------------------------------------------------------------------------------ face textures (512 px, shared per avatar)
@style("face", "soldier_face", doc="Skin maps of the avatar at 512 px, shared by every soldier of that avatar (assets/soldiers/tex).")
def soldier_face(c, o):
    d = os.path.join(core.AV, c.avatar); files = os.listdir(d)
    find = lambda sub: next((os.path.join(d, f) for f in files if f.endswith(".tga") and sub in f), None)
    tex = os.path.join(OUT, "tex"); os.makedirs(tex, exist_ok=True)
    hc, hn, bc = find("head_color"), find("head_normal"), find("body_color")
    pre = f"{tex}/{c.avatar}"
    if not os.path.exists(pre + "_head_col.png"):
        F.save_png(pre + "_head_col.png", F._img(hc, 512)[..., :3]); F.save_png(pre + "_body_col.png", F._img(bc, 256)[..., :3])
        F.save_png(pre + "_head_nrm.png", F._img(hn, 512)[..., :3] if hn else np.broadcast_to(np.array([.5, .5, 1.], np.float32), (4, 4, 3)).copy())
    t = F.tone(o)
    face = {"shader": "char", "col": f"soldiers/tex/{c.avatar}_head_col.png", "nrm": f"soldiers/tex/{c.avatar}_head_nrm.png", "use_uv1": True, "skin": 1.0,
            "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.0, "tint": list(t)}
    c.mats["face"] = face; c.mats["skin"] = dict(face, col=f"soldiers/tex/{c.avatar}_body_col.png"); c.slot_of["face"] = c.slot_of["skin"] = "face"


# ------------------------------------------------------------------------------------------------ helpers
def hand_frame(c, side):
    """(palm point, X, Y, D) of a hand in Blender axes. D = grip axis (hand Z): weapons lie along it. Y runs back along the arm."""
    R, o = c.REST["hand_" + side]; toB = lambda q: V((q[0], -q[2], q[1]))
    X, Y, D = (toB(R[:, i]).normalized() for i in range(3))
    sg = 1 if side == "l" else -1
    return toB(o) - Y * .088 + X * (-sg * .022), X, Y, D


def ortho(D):
    u = D.orthogonal().normalized(); return u, D.cross(u)


def wmix(c, **kw):
    def f(p, *_):
        w = np.zeros(len(BONES))
        for k, v in kw.items(): w[IDX[k]] = v
        return w
    return f


def ribbon(c, path, widths, m, weight, up, ref):
    b = c.b; path = [V(p) for p in path]; n = len(path); rows = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized(); u = V(up); u = (u - t * u.dot(t)).normalized()
        w = widths[i] if hasattr(widths, "__len__") else widths
        rows.append([p - u * w, p, p + u * w])
    b.grid(rows, b.metric(rows), lambda p, *_: weight(p), m, ref=ref)


def polygon(c, pts, m, weight, ref):
    """Flat painted shape: fan of triangles over a convex or star polygon around its centroid."""
    b = c.b; pts = [V(p) for p in pts]; cen = sum(pts, V((0, 0, 0))) / len(pts)
    b.cap_fan(pts, cen, lambda p, *_: weight(p), m, ref=ref)


# ------------------------------------------------------------------------------------------------ headgear styles
def _ring_r(c, z):
    return float(np.mean([c.R_head(z, t) for t in np.linspace(-math.pi, math.pi, 25)[:-1]]))


@style("headgear", "sol_helm", doc="Iron helmet of the soldiers with a crest option: plain, horns (ox), fan (captain); fur: fur band.",
       options={"color": "hex", "plume": "hex", "trim": "hex", "crest": "plain|horns|fan", "fur": "bool", "big": "bool"})
def sol_helm(c, o):
    iron_helmet(c, o)
    b = c.b; Z = c.Z; hc = c.head_c; hw = lambda p, *_: c.one("head"); rb = _ring_r(c, Z(1.72))
    crest = o.get("crest", "plain")
    if o.get("fur"):
        fur = c.use("fur", "leather", tint=hexc("#2a1c18"), tex="linen", dirt=.6, sway=0, gray=1.0)
        for k, z in enumerate((Z(1.712), Z(1.728))):
            b.tube([V((hc[0] + math.sin(t) * (rb + .030), hc[1] - math.cos(t) * (rb + .030), z + .008 * math.sin(7 * t + k))) for t in np.linspace(-math.pi, math.pi, 25)[:-1]], .017 - k * .004, fur, hw, 5, closed=True)
    if crest == "horns":
        horn = c.use("horn", "bone_horn", tint=hexc("#d8caa0"), gray=1.0, metal_mul=0.0)
        for s in (1, -1):
            pts = [V((hc[0] + s * (rb + .012 + .11 * k ** .8), hc[1] + .02 * k, Z(1.78) + .03 * k + .20 * k ** 2.2)) for k in np.linspace(0, 1, 7)]
            b.tube(pts, [.020, .018, .016, .013, .010, .006, .0015], horn, hw, 7)
    elif crest == "fan":
        fan = c.use("crest", "plume", tint=hexc(o.get("plume", "#d02020")), sway=0, dirt=.05)
        for k in range(5):
            a = -.7 + .35 * k
            ps = [V((hc[0] + (k - 2) * .004, hc[1] + .04 * (1 - j / 4.0) - .065 * math.sin(a), Z(1.875) + .005 + .13 * math.cos(a) * (j / 4.0) ** .9)) for j in range(5)]
            ribbon(c, ps, [.007, .016, .026, .030, .020], fan, hw, V((1, 0, 0)), V((hc[0], hc[1], Z(1.7))))
        for s in (1, -1):    # cheek-side wings
            ribbon(c, [V((hc[0] + s * (rb + .018), hc[1] - .01, Z(1.80))), V((hc[0] + s * (rb + .070), hc[1] + .02, Z(1.84))), V((hc[0] + s * (rb + .115), hc[1] + .04, Z(1.93)))], [.012, .016, .004], fan, hw, V((0, 1, 0)), V((hc[0], hc[1], Z(1.7))))


@style("headgear", "sol_cap", doc="Soft cloth cap with a brim band (archers), optional fur band.", options={"color": "hex", "band": "hex", "fur": "bool", "plume": "hex"})
def sol_cap(c, o):
    b = c.b; Z = c.Z; hc = c.head_c; hw = lambda p, *_: c.one("head")
    cloth = c.use("cap_cloth", "linen", tint=hexc(o.get("color", "#2a3a5a")), sway=0, dirt=.5)
    band = c.use("cap_band", "leather", tint=hexc(o.get("band", "#5a4a3a")))
    rb = max(_ring_r(c, Z(1.71)), .085) + .012; c0 = V((hc[0], hc[1], 0))
    b.lathe([(rb + .004, Z(1.690)), (rb + .016, Z(1.715)), (rb + .020, Z(1.745)), (rb + .014, Z(1.790)), (rb - .004, Z(1.835)), (rb * .45, Z(1.866)), (.0005, Z(1.874))], c0, V((0, 0, 1)), V((1, 0, 0)), cloth, hw, 22)
    b.tube([V((hc[0] + math.sin(t) * (rb + .026), hc[1] - math.cos(t) * (rb + .026), Z(1.700))) for t in np.linspace(-math.pi, math.pi, 25)[:-1]], .0075, band, hw, 5, closed=True)
    if o.get("fur"):
        fur = c.use("fur", "leather", tint=hexc("#2a1c18"), tex="linen", dirt=.6, sway=0, gray=1.0)
        b.tube([V((hc[0] + math.sin(t) * (rb + .034), hc[1] - math.cos(t) * (rb + .034), Z(1.716) + .006 * math.sin(9 * t))) for t in np.linspace(-math.pi, math.pi, 25)[:-1]], .022, fur, hw, 5, closed=True)


@style("headgear", "sol_turban", doc="Yellow cloth head wrap with a knot and two tails (Yellow Turbans).", options={"color": "hex", "tail": "hex", "big": "bool"})
def sol_turban(c, o):
    b = c.b; Z = c.Z; hc = c.head_c; hw = lambda p, *_: c.one("head")
    cl = c.use("wrap", "linen", tint=hexc(o.get("color", "#d4aa28")), sway=0, dirt=.45)
    dk = c.use("wrap_dark", "linen", tint=hexc(o.get("tail", "#8a6a1a")), sway=0, dirt=.5)
    rb = max(_ring_r(c, Z(1.73)), .085) + .012; c0 = V((hc[0], hc[1], 0)); big = 1.0 + .12 * bool(o.get("big"))
    b.lathe([(rb + .002, Z(1.700)), (rb + .018 * big, Z(1.722)), (rb + .028 * big, Z(1.760)), (rb + .022 * big, Z(1.812)), (rb * .62, Z(1.868)), (.0005, Z(1.895 + .015 * big))], c0, V((0, 0, 1)), V((1, 0, 0)), cl, hw, 22)
    for k, z in enumerate((1.718, 1.750, 1.790)):       # wrap bands
        ph = k * 1.7; b.tube([V((hc[0] + math.sin(t) * (rb + .026 * big + .004 * k), hc[1] - math.cos(t) * (rb + .026 * big + .004 * k), Z(z) + .012 * math.sin(t + ph))) for t in np.linspace(-math.pi, math.pi, 27)[:-1]], .0125, cl if k != 1 else dk, hw, 5, closed=True)
    kn = V((hc[0] + .035, hc[1] + rb + .02, Z(1.735)))        # knot at the back, tails down
    b.lathe([(.001, -.02), (.026, 0), (.030, .02), (.018, .042), (.001, .05)], kn, V((.4, 1, .3)), V((0, 0, 1)), dk, hw, 8)
    for s, L in ((1, .44), (-1, .34)):
        ps = [kn + V((s * .012 * k, .018 * k, -L * k * .62)) for k in np.linspace(0, 1, 5)]
        ribbon(c, ps, [.016, .021, .024, .026, .020], dk, wmix(c, head=.6, neck=.25, chest=.15), V((1, 0, 0)), V((hc[0], hc[1], Z(1.7))))


@style("torso", "sol_tunic", doc="Patched hemp tunic with a belt and a chest sash (Yellow Turbans, no armor).", options={"color": "sash hex", "belt": "hex", "under": "tunic hex"})
def sol_tunic(c, o):
    m = T._setup(c, o, "linen", False)
    on_up = T._under_robe(c, m, o)
    T._belt(c, o, m, False, c.torso_point, .017)
    T._neck_cloth(c, o, m, on_up)
    b = c.b; Z = c.Z; tw = lambda p, *_: c.near_weights(p, c.sets("pelvis", "spine1", "spine2", "chest"))
    patch = c.use("tunic_patch", "linen", tint=hexc("#8a7a52"), sway=0, dirt=.6)
    sash = c.use("tunic_sash", "linen", tint=hexc(o.get("color", "#d4aa28")), sway=0, dirt=.3)
    ref = lambda p: V((0, c.cy(p[2]), p[2]))
    for (z0, z1, t0, t1) in ((1.18, 1.30, .35, .85), (1.28, 1.38, -.95, -.45), (1.10, 1.20, -.7, -.3), (1.22, 1.32, 2.2, 2.7)):    # patches
        rows = [[c.torso_point(Z(z0 + (z1 - z0) * i / 2), t0 + (t1 - t0) * j / 3, .0185 + .001 * (i == 1)) for j in range(4)] for i in range(3)]
        b.grid(rows, b.metric(rows), tw, patch, ref=ref)
    bd = [[c.torso_point(Z(1.47 - (1.47 - 1.04) * k + dz), -.85 + 1.5 * k * 0 + (2.35 * k - .0) * .0 + (-.85 + 1.9 * k) + 0 * dz, .021 + e) for k in np.linspace(0, 1, 14)] for dz, e in ((-.03, 0), (0, .004), (.03, 0))]
    b.grid(bd, b.metric(bd), tw, sash, ref=ref)


# ------------------------------------------------------------------------------------------------ weapons
def _emblem(c, A, shape, ctr, X, Y, D, scale, mat, weight, ref):
    """Painted mark in the plane (X, Y) around ctr, facing D.  scale = radius in metres."""
    P = lambda u, v, h=.0: ctr + X * (u * scale) + Y * (v * scale) + D * h
    def poly(pts): polygon(c, [P(u, v) for u, v in pts], mat, weight, ref)
    ring = lambda r0, r1, n=14: [[P(math.cos(a) * r, math.sin(a) * r) for a in np.linspace(0, 2 * math.pi, n + 1)] for r in (r0, r1)]
    if shape == "compass":
        for k in range(4):
            a = k * math.pi / 2; poly([(math.cos(a) * 1.0, math.sin(a) * 1.0), (math.cos(a + .35) * .28, math.sin(a + .35) * .28), (math.cos(a - .35) * .28, math.sin(a - .35) * .28)])
        r = ring(.30, .42, 16); c.b.grid(r, c.b.metric(r), lambda p, *_: weight(p), mat, ref=ref)
    elif shape == "stripes":
        for k in (-1, 0, 1):
            poly([(-.9, k * .5 - .08), (.9, k * .5 - .22), (.9, k * .5 - .08), (-.9, k * .5 + .08)])
    elif shape == "sun":
        r = ring(.0005, .42, 14); c.b.grid(r, c.b.metric(r), lambda p, *_: weight(p), mat, ref=ref)
        for k in range(8):
            a = k * math.pi / 4; poly([(math.cos(a - .14) * .52, math.sin(a - .14) * .52), (math.cos(a) * .95, math.sin(a) * .95), (math.cos(a + .14) * .52, math.sin(a + .14) * .52)])
    elif shape == "disc":
        r = ring(.0005, .62, 14); c.b.grid(r, c.b.metric(r), lambda p, *_: weight(p), mat, ref=ref)
    elif shape == "fangs":
        for s in (1, -1):
            poly([(s * .85, .9), (s * .15, .9), (s * .45, -.95)])
        poly([(-.12, .15), (.12, .15), (0, -.55)])


def spear(c, A, army, cap=False):
    b = c.b; rw = lambda p, *_: c.one("hand_r"); g0, X, Y, D = hand_frame(c, "r"); up, sd = ortho(D)
    wood = c.use("wood", "wood", tint=hexc(A["wood"])); blade = c.use("blade", "blade"); trim = c.use("trim", A["trim_preset"], tint=hexc(A["trim"]) if A["trim_preset"] != "bronze" else None)
    cloth = c.use("cloth", "linen", tint=hexc(A["main"]), sway=0, dirt=.2, gray=1.0, cloth=1.0, metal_mul=0.0); plume = c.use("plume", "plume", tint=hexc(A["plume"]), sway=0)
    kind = A["head"]; L0, L1 = -.90, 1.08 if kind != "pole" else 1.02
    b.tube([g0 + D * L0, g0 + D * .1, g0 + D * L1], .0145 if kind != "pole" else .016, wood, rw, 6)
    b.lathe([(.0005, 0), (.019, .002), (.021, .035), (.015, .07)], g0 + D * L0, D, up, trim, rw, 8)
    h0 = g0 + D * L1
    if kind == "pole":                                  # sharpened pole with a small iron blade
        L = [(.0, .010, .007), (.05, .015, .007), (.12, .011, .005), (.17, .0006, .0006)]
    elif kind == "wide":
        L = [(.0, .010, .006), (.03, .016, .006), (.09, .036, .0055), (.17, .028, .005), (.25, .012, .004), (.31, .0006, .0006)]
    elif kind == "ji":
        L = [(.0, .010, .006), (.04, .018, .006), (.10, .024, .0055), (.17, .016, .0045), (.25, .0006, .0006)]
    else:
        L = [(.0, .010, .006), (.03, .013, .006), (.07, .030, .0055), (.12, .026, .005), (.20, .014, .004), (.265, .0006, .0006)]
    if kind != "pole": b.lathe([(.0175, -.05), (.0185, .03), (.014, .07), (.011, .085)], h0, D, up, trim, rw, 8)
    off = .085 if kind != "pole" else .0
    rr = [[h0 + D * (off + t) + up * w, h0 + D * (off + t) + sd * th, h0 + D * (off + t) - up * w, h0 + D * (off + t) - sd * th, h0 + D * (off + t) + up * w] for t, w, th in L]
    b.grid(rr, [[(j * .02, .1 * i) for j in range(5)] for i in range(len(rr))], rw, blade, ref=lambda p: h0 + D * (V(p) - h0).dot(D))
    if kind in ("ji", "fork"):                          # crescent blades beside the socket
        for sgn in ((1,) if kind == "ji" else (1, -1)):
            pi_, po_ = [], []
            for k in np.linspace(0, 1, 7):
                a = -.5 + 2.2 * k; ci = h0 + D * .10
                pi_.append(ci + up * (sgn * (.012 + .075 * math.sin(a * .95 + .1))) + D * (.015 * math.cos(a * 1.4) + .012 * k))
                po_.append(ci + up * (sgn * (.012 + .075 * math.sin(a * .95 + .1) + .030 * math.sin(k * math.pi))) + D * (.015 * math.cos(a * 1.4) + .012 * k + .05 * math.sin(k * math.pi) - .01))
            r3 = [[pi_[i] + sd * .004, po_[i], pi_[i] - sd * .004] for i in range(7)]
            b.grid(r3, b.metric(r3), rw, blade, ref=lambda p: h0 + D * .10)
    # tassel under the head and a pennant
    for q in range(10 if kind != "pole" else 6):
        a = c.rng.random() * 6.28; u = up * math.cos(a) + sd * math.sin(a); Lg = c.rng.uniform(.10, .16); base = h0 - D * (.0 if kind == "pole" else .02); dn = V((0, 0, -1))
        b.tube([base + u * .012, base + u * .030 - D * .02, base + u * .034 - D * .06 + dn * .02, base + u * .030 - D * Lg * .7 + dn * .06], [.0045, .0055, .0055, .0025], plume, rw, 4)
    fl = (X - D * X.dot(D)).normalized(); base = h0 - D * (.075 if kind != "pole" else .02)
    rows = [[base + fl * (.012 + .24 * k) + D * .05 * (1 - k * .7), base + fl * (.012 + .24 * k), base + fl * (.012 + .24 * k) - D * .05 * (1 - k * .7) + D * (.03 if k > .85 else 0)] for k in np.linspace(0, 1, 5)]
    b.grid(rows, b.metric(rows), rw, cloth, ref=lambda p: base + up * .1)
    if kind != "pole" and A["emblem_shape"] in ("sun", "disc", "fangs", "stripes", "compass"):
        em = c.use("paint", "linen", tint=hexc(A["emblem"]), sway=0, dirt=.1, gray=1.0, cloth=1.0, metal_mul=0.0)
        k = .62; ctr = base + fl * (.012 + .24 * k) + sd * .0015
        _emblem(c, A, "disc", ctr, fl, D, sd, .022, em, rw, lambda p: base + up * .1)


SWORD = {"jian": dict(wd=.028, curve=.0, L=.86), "dao": dict(wd=.036, curve=.05, L=.84), "cleaver": dict(wd=.046, curve=.03, L=.66, cleaver=True)}


def sword(c, A, big=False):
    b = c.b; rw = lambda p, *_: c.one("hand_r"); g0, X, Y, D = hand_frame(c, "r"); up, sd = ortho(D)
    blade = c.use("blade", "blade"); trim = c.use("trim", A["trim_preset"], tint=hexc(A["trim"]) if A["trim_preset"] != "bronze" else None); leather = c.use("leather", "leather", tint=hexc(A["leather"]))
    S_ = SWORD[A["sword"]]; edge = Y.normalized(); flat = D.cross(edge).normalized()
    L = S_["L"] * (1.15 if big else 1.0); wd = S_["wd"] * (1.12 if big else 1.0); cv = S_["curve"]
    b.tube([g0 - D * .10, g0 + D * .06], .0135, leather, rw, 6)
    b.lathe([(.0005, -.108), (.016, -.104), (.020, -.094), (.015, -.085)], g0, D, up, trim, rw, 8)
    b.lathe([(.012, .056), (.016, .062), (.012, .068)], g0, D, up, trim, rw, 8)
    rows = []
    for k in np.linspace(0, 1, 8):
        cc = g0 + D * (.07 + L * k) - edge * (cv * k * k)
        w_ = wd * (1 + .25 * k) if S_.get("cleaver") else wd * (1 - .45 * k ** 1.5) * (1 if k < .9 else max(.04, 1 - (k - .9) * 9.6))
        th = .0050 * (1 - .4 * k)
        rows.append([cc + edge * (-w_ * .35), cc + flat * th, cc + edge * w_, cc - flat * th, cc + edge * (-w_ * .35)])
    if S_.get("cleaver"):
        cc = g0 + D * (.07 + L * 1.01) - edge * cv; rows.append([cc + edge * (-.012), cc + flat * .001, cc + edge * .012, cc - flat * .001, cc + edge * (-.012)])
    b.grid(rows, [[(j * .02, .1 * i) for j in range(5)] for i in range(len(rows))], rw, blade, ref=lambda p: g0 + D * ((V(p) - g0).dot(D)))
    b.tube([g0 + D * .066 + flat * -.058, g0 + D * .066 + flat * .058], .009, trim, rw, 6)
    plume = c.use("plume", "plume", tint=hexc(A["plume"]), sway=0)
    b.tube([g0 - D * .10 + Y * -.01, g0 - D * .12 + V((0, 0, -.06)) + sd * .02, g0 - D * .12 + V((0, 0, -.17)) + sd * .03], [.007, .009, .004], plume, rw, 4)


def shield(c, A, big=False):
    b = c.b; hw_ = wmix(c, hand_l=.85, la_l=.15); pal, X, Y, D = hand_frame(c, "l"); cc = pal + D * .12 + Y * .02
    sh = c.use("shield", "wood", tint=hexc(A["shield"]), uv_mul=.8, rough_mul=.8); rim = c.use("shield_rim", A["trim_preset"], tint=hexc(A["trim"]) if A["trim_preset"] != "bronze" else None)
    lea = c.use("leather", "leather", tint=hexc(A["leather"])); em = c.use("paint", "linen", tint=hexc(A["emblem"]), sway=0, dirt=.1, gray=1.0, cloth=1.0, metal_mul=0.0)
    ref = lambda p: cc - D * .3
    rows = []
    if A["shield_kind"] == "round":
        R_ = .255 if not big else .27
        for r_ in np.linspace(0, 1, 5):
            rows.append([cc + (X * math.cos(a) + Y * math.sin(a)) * (R_ * r_) + D * (.040 * (1 - r_ ** 2)) for a in np.linspace(0, 2 * math.pi, 19)])
        b.grid(rows, [[(math.cos(a) * r * .5, math.sin(a) * r * .5) for a in np.linspace(0, 2 * math.pi, 19)] for r in np.linspace(0, 1, 5)], hw_, sh, ref=ref)
        b.tube([cc + (X * math.cos(a) + Y * math.sin(a)) * R_ for a in np.linspace(0, 2 * math.pi, 19)[:-1]], .012, rim, hw_, 5, closed=True)
        b.lathe([(.045, 0), (.047, .012), (.036, .028), (.0005, .036)], cc + D * .038, D, X, rim, hw_, 10)
        _emblem(c, A, A["emblem_shape"], cc + D * .030, X, Y, D, R_ * .78, em, hw_, ref)
    else:
        w_, h_ = .22, .34
        for yy in np.linspace(-1, 1, 6):
            rows.append([cc + X * (xx * w_) + Y * (yy * h_) + D * (.05 * (1 - xx ** 2) - .02 * yy * yy) for xx in np.linspace(-1, 1, 5)])
        b.grid(rows, [[(xx * w_, yy * h_) for xx in np.linspace(-1, 1, 5)] for yy in np.linspace(-1, 1, 6)], hw_, sh, ref=ref)
        b.tube(rows[0] + [r_[-1] for r_ in rows[1:]] + rows[-1][::-1][1:] + [r_[0] for r_ in rows[::-1]][1:], .010, rim, hw_, 5, closed=False)
        b.lathe([(.05, 0), (.052, .012), (.038, .030), (.0005, .040)], cc + D * .05, D, X, rim, hw_, 10)
        _emblem(c, A, A["emblem_shape"], cc + D * .042, X, Y, D, .27, em, hw_, ref)
    b.tube([cc - D * .02 - X * .06, cc - D * .02 + X * .06], .011, lea, hw_, 5)
    b.tube([cc - D * .02 - Y * .14, cc - D * .02 + Y * .16], .014, lea, hw_, 5)


def bow(c, A):
    b = c.b; hw_ = wmix(c, hand_l=1.0); pal, X, Y, D = hand_frame(c, "l")
    wood = c.use("wood", "wood", tint=hexc(A["wood"])); lea = c.use("leather", "leather", tint=hexc(A["leather"])); trim = c.use("trim", A["trim_preset"], tint=hexc(A["trim"]) if A["trim_preset"] != "bronze" else None)
    string = c.use("cloth", "linen", tint=hexc("#d8d0b8"), sway=0, gray=1.0, cloth=1.0, metal_mul=0.0)
    Lb = .92; cur = .13; path = []
    for k in np.linspace(-1, 1, 11):
        path.append(pal + D * (k * Lb / 2) + Y * (-cur * (1 - abs(k) ** 2.0) + .04 * abs(k) ** 4))
    b.tube(path, [.0075 + .010 * (1 - abs(k)) for k in np.linspace(-1, 1, 11)], wood, hw_, 6)
    b.tube([path[0], pal + Y * .07, path[-1]], .0022, string, hw_, 3)
    b.tube([pal - D * .07, pal + D * .07], .0185, lea, hw_, 6)
    for e, s in ((path[0], -1), (path[-1], 1)): b.lathe([(.009, 0), (.006, .012), (.0005, .02)], e, D * s, X, trim, hw_, 6)


def quiver(c, A, n=6):
    b = c.b; qw = lambda p, *_: c.near_weights(p, c.sets("chest", "spine2", "spine1"))
    lea = c.use("leather", "leather", tint=hexc(A["leather"])); wood = c.use("wood", "wood", tint=hexc(A["wood"])); plume = c.use("plume", "plume", tint=hexc(A["plume"]), sway=0)
    Z = c.Z; c0 = V((.10, c.cy(Z(1.2)) + .15, Z(1.02))); c1 = V((.16, c.cy(Z(1.2)) + .19, Z(1.46))); ax = (c1 - c0).normalized(); u, v = ortho(ax)
    b.lathe([(.050, 0), (.058, .05), (.060, .20), (.054, .36), (.058, .43)], c0, ax, u, lea, qw, 10)
    for q in range(n):
        a = q / n * 6.28; off = (u * math.cos(a) + v * math.sin(a)) * .026
        b.tube([c1 - ax * .03 + off, c1 + ax * .13 + off * 1.3], .0038, wood, qw, 4)
        b.lathe([(.0005, 0), (.011, .01), (.0005, .05)], c1 + ax * .11 + off * 1.3, ax, u, plume, qw, 4)
    path = [c1 - ax * .03 + V((-.02, -.03, 0))] + [c.torso_point(Z(1.42) - .40 * k, 2.35 - 2.55 * k, .026) for k in np.linspace(0, 1, 7)]
    b.tube(path, .014, lea, qw, 5)


def banner(c, A, army):
    """Captain: a pole on the back with a hanging flag that shows the army's mark."""
    b = c.b; qw = lambda p, *_: c.near_weights(p, c.sets("chest", "spine2", "spine1"))
    wood = c.use("wood", "wood", tint=hexc(A["wood"])); trim = c.use("trim", A["trim_preset"], tint=hexc(A["trim"]) if A["trim_preset"] != "bronze" else None); blade = c.use("blade", "blade")
    cloth = c.use("cloth", "linen", tint=hexc(A["main"]), sway=0, dirt=.15, gray=1.0, cloth=1.0, metal_mul=0.0)
    em = c.use("paint", "linen", tint=hexc(A["emblem"]), sway=0, dirt=.1, gray=1.0, cloth=1.0, metal_mul=0.0)
    Z = c.Z; cy = c.cy(Z(1.25)); base = V((.04, cy + .17, Z(1.00))); top = V((.04, cy + .21, Z(1.62) + .95)); ref = lambda p: V((0, cy + .1, p[2]))
    b.tube([base, base + (top - base) * .5, top], .0135, wood, qw, 6)
    b.lathe([(.0005, 0), (.016, .004), (.012, .075), (.0005, .15)], top, V((0, 0, 1)), V((1, 0, 0)), blade, qw, 6)
    b.lathe([(.020, -.03), (.022, .0), (.016, .02)], top - V((0, 0, .004)), V((0, 0, 1)), V((1, 0, 0)), trim, qw, 8)
    cb = top - V((0, 0, .09)); b.tube([cb + V((-.02, 0, 0)), cb + V((.50, 0, 0))], .009, wood, qw, 5)
    fw, fh = .44, .88; z0 = cb.z - .02; rows = [[V((.05 + fw * j / 3, cb.y + .012 * (j % 2), z0 - fh * i / 4 - (.03 * j if i == 4 else 0))) for j in range(4)] for i in range(5)]
    b.grid(rows, b.metric(rows), qw, cloth, ref=ref)
    for e in (rows[0], rows[-1]): b.tube(e, .006, trim, qw, 4)
    ctr = V((.05 + fw * .5, cb.y + .014, z0 - fh * .42)); _emblem(c, A, A["emblem_shape"], ctr, V((1, 0, 0)), V((0, 0, 1)), V((0, 1, 0)), .15, em, qw, ref)
    plume = c.use("plume", "plume", tint=hexc(A["plume"]), sway=0)
    for q in range(8):
        a = q * .8; b.tube([top + V((0, 0, .0)) + V((math.cos(a) * .012, math.sin(a) * .012, 0)), top + V((math.cos(a) * .03, .02 + math.sin(a) * .03, -.06)), top + V((math.cos(a) * .035, .03 + math.sin(a) * .03, -.14))], [.004, .0055, .002], plume, qw, 4)


# ------------------------------------------------------------------------------------------------ material tweaks per army (after the slots built their surfaces)
def tweak_materials(c, army, kind, A):
    mats = c.mats
    def swap(name, preset, tint=None, **kw):
        if name in mats:
            old = mats[name]; d = M.make(preset, tint=tint, **kw)
            for k in ("cord_tint",):
                if k in old and k not in d: d[k] = old[k]
            if "cord_tint" in old and "has_cord" in d: d["cord_tint"] = old["cord_tint"]
            mats[name] = d
    if army == "shu":
        swap("torso_plate", "studded_leather", A["metal"], uv_mul=.7); swap("helm_plate", "studded_leather", A["leather"]); swap("shoulder_plate", "studded_leather", A["leather"]); swap("leg_plate", "studded_leather", A["leather"])
        swap("skirt_plate", "studded_leather", A["leather"]); swap("helm_steel", "bronze_hammered", "#b08a4a"); swap("helm_trim", "bronze", None)
    elif army == "wu":
        swap("torso_plate", "lacquer_cinnabar", None); swap("helm_steel", "lacquer_cinnabar", None); swap("helm_plate", "lacquer_cinnabar", None); swap("shoulder_plate", "lacquer_cinnabar", None); swap("shoulder_top", "lacquer_cinnabar", None)
        swap("skirt_plate", "lacquer_cinnabar", None); swap("leg_plate", "lacquer_cinnabar", None)
    elif army == "other":
        swap("torso_plate", "lamellar_rhino_black", None); swap("helm_plate", "lamellar_rhino_black", None); swap("shoulder_plate", "lamellar_rhino_black", None); swap("skirt_plate", "lamellar_rhino_black", None)
        swap("leg_plate", "lamellar_rhino_black", None)
        if "helm_steel" in mats: mats["helm_steel"]["tint"] = hexc("#3a3a40", 1.0)
    elif army == "wei":
        for n in ("torso_plate", "helm_plate", "shoulder_plate", "skirt_plate", "leg_plate"):
            if n in mats: mats[n]["tint"] = hexc("#3c4050", 1.0)
        if "helm_steel" in mats: mats["helm_steel"]["tint"] = hexc("#40444f", 1.0)
    elif army == "yellow":
        for n in ("helm_plate", "shoulder_plate", "skirt_plate", "leg_plate", "torso_plate"):
            if n in mats: mats[n] = M.make("studded_leather", tint=A["leather"]) if kind == "captain" else mats[n]
    if kind == "archer" and "torso_plate" in mats and army != "yellow":
        swap("torso_plate", "studded_leather", A["leather"] if army != "wu" else "#7a2a1c", uv_mul=.8)
    for n, d in mats.items():
        if "plume" in n and "tint" in d: d["tint"] = hexc(A["plume"])
    for n in ("cloak_cloth", "cloak_trim"):
        if n in mats: mats[n]["tint"] = hexc(A["main"], 1.0 if n == "cloak_cloth" else .75)


# ------------------------------------------------------------------------------------------------ LOD and material merge
class _WB:
    def __init__(self, WS, aux): self.WS = WS; self.AUX = aux; self.nb = len(BONES)


def _tint_dist(a, b):
    ta, tb = np.array(a.get("tint", [1, 1, 1])[:3]), np.array(b.get("tint", [1, 1, 1])[:3]); return float(np.abs(ta - tb).max() / max(ta.max(), tb.max(), .2))


def merge_plan(mats, area, tol, same_tex=True, keep=("face", "skin")):
    """Maps every surface name to a representative surface: same texture set (or any) and a close tint."""
    names = sorted(mats, key=lambda n: -area.get(n, 0)); rep = {}; reps = []
    for n in names:
        d = mats[n]
        if n in keep or d.get("shader") in ("hair", "cape"): rep[n] = n; reps.append(n); continue
        for r in reps:
            e = mats[r]
            if r in keep or e.get("shader") in ("hair", "cape"): continue
            if same_tex and e.get("col") != d.get("col"): continue
            if bool(e.get("cloth")) != bool(d.get("cloth")) or abs(e.get("metal_mul", 1) - d.get("metal_mul", 1)) > .6 or abs(e.get("sway", 0) - d.get("sway", 0)) > .4: continue
            if _tint_dist(d, e) <= tol: rep[n] = r; break
        else:
            rep[n] = n; reps.append(n)
    return rep


def lod_mesh(ob, bones_w, target, rep, mats):
    """Decimates a copy of ob to ~target triangles (collapse, vertex groups carry the weights) and merges surfaces by `rep`.  Returns (object, builder-like)."""
    me0 = ob.data; me0.calc_loop_triangles(); full = len(me0.loop_triangles)
    o2 = ob.copy(); o2.data = ob.data.copy(); bpy.context.collection.objects.link(o2)
    if target < full:
        md = o2.modifiers.new("d", "DECIMATE"); md.ratio = max(target / full, .02); md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); m2 = bpy.data.meshes.new_from_object(o2.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o3 = bpy.data.objects.new("lod", m2); bpy.context.collection.objects.link(o3)
    names = [x.name for x in me0.materials]; keepn = sorted({rep[n] for n in names if rep.get(n)}, key=names.index)
    if len(keepn) < len(names) or True:
        mi = np.zeros(len(m2.polygons), int); m2.polygons.foreach_get("material_index", mi)
        remap = np.array([keepn.index(rep[n]) for n in names])
        m2.materials.clear()
        for n in keepn: m2.materials.append(bpy.data.materials[n])
        m2.polygons.foreach_set("material_index", remap[mi])       # after the slots are rebuilt: clear() resets the indices
    nv = len(m2.vertices); Wm = np.zeros((nv, len(BONES))); gi = {g.index: IDX[g.name] for g in o2.vertex_groups}
    for v in m2.vertices:
        for g in v.groups: Wm[v.index, gi[g.group]] = g.weight
    return o3, _WB(Wm, np.zeros(nv)), keepn


def run(army, kind, variant="a", out_dir=None, lods=(0, 1, 2), fast=False, hero_override=None):
    from . import build
    t0 = time.time(); out_dir = out_dir or OUT
    hero = hero_override or appearance(army, kind, variant); A = ARMY[army]; name = hero["id"]
    app = hero["appearance"]
    c = core.Ctx(name, hero, out_dir, soldier=True, crowd=True)
    c.app = dict(app, body=app["body"]["avatar"])
    c.load_body()
    spec = build.normalise(app, {})
    stance = hero.get("stance", "one"); hr, hl = build.STANCE_HANDS[stance]; hov = app.get("hands") or {}
    c.hands = {"r": hov.get("r", hr), "l": hov.get("l", hl)}
    build.face_slot.apply_face_shapes(c); c.curl("r", c.hands["r"]); c.curl("l", c.hands["l"]); c.read_body()
    build.body_slot.shape(c, spec.get("body") or {})
    c.make_trees(); c.measure(); c.build_fields()
    for s in build.ORDER:
        o = spec.get(s)
        if s == "extras": continue
        if o is None: continue
        slots.build_slot(c, s, o)
    c.cur_slot = "weapon"
    if kind == "spear": spear(c, A, army)
    elif kind == "sword": sword(c, A); shield(c, A)
    elif kind == "archer": bow(c, A); quiver(c, A)
    elif kind == "captain": sword(c, A, big=True); banner(c, A, army)
    if army == "yellow" and kind != "captain": pass
    tweak_materials(c, army, kind, A)
    hh = float(hero.get("height", 1.0)); S = REF_HEIGHT * hh / c.head_top
    for n in c.b.MATS:
        if n not in c.mats: print("WARN material without descriptor:", n); c.mats[n] = M.make("linen")
    ob = c.b.to_blender(name)
    for o_ in bpy.data.objects: o_.hide_render = True
    export.bake_ao(ob, samples=(8 if fast else 40))
    full_tris = len(ob.data.polygons)
    bones = [{"name": n, "parent": IDX[p] if p else -1, "basis": c.REST[n][0].T.ravel().tolist(), "pos": (c.REST[n][1] * S).tolist()} for n, p, _ in BONES]
    # triangle area per surface (for the merge plan)
    me = ob.data; area = {}
    for p in me.polygons: area[me.materials[p.material_index].name] = area.get(me.materials[p.material_index].name, 0) + p.area
    # vertex groups for the decimator
    Wfull = np.array(c.b.WS).reshape(len(me.vertices), -1)
    for i, b_ in enumerate(BONES):
        vg = ob.vertex_groups.new(name=b_[0])
        for v in np.nonzero(Wfull[:, i] > 1e-4)[0]: vg.add([int(v)], float(Wfull[v, i]), "REPLACE")
    results = {}
    tt = LOD_TARGET[kind]
    for lod in lods:
        tol = (.05, .10, .22)[lod]; rep = merge_plan(c.mats, area, tol, same_tex=(lod < 2))
        o3, wb, keepn = lod_mesh(ob, Wfull, tt[lod], rep, c.mats)
        mats = {n: c.mats[n] for n in keepn}
        uv_of = lambda n, mats=mats: 1 if (mats.get(n, {}).get("use_uv1") or (mats.get(n, {}).get("shader") == "hair" and not mats[n].get("solid"))) else 2
        suffix = ("", "_mid", "_far")[lod]
        header = {"kind": "soldier", "type": kind, "army": army, "variant": variant, "weapon": {"spear": "spear", "sword": "sword_shield", "archer": "bow", "captain": "sword_banner"}[kind],
                  "lod": lod, "materials": mats, "bones": bones, "tint_slots": {n: c.slot_of.get(n, "") for n in keepn},
                  "body": {"scale": hh, "height": round(c.head_top * S, 4), "ankle": round(float(c.P["foot_l"].z) * S, 4), "hands": c.hands, "avatar": c.avatar, "stance": stance},
                  "sockets": c.sockets, "scale": S, "build_seconds": round(time.time() - t0, 1)}
        head = export.write_mesh(o3, f"{out_dir}/{name}{suffix}", builder=wb, header=header, uv_set=uv_of, crowd=True, scale=S)
        results[lod] = (head["tris"], len(head["surfaces"]))
    print("SOLDIER", name, "full", full_tris, "tris/surfaces", results, "seconds", round(time.time() - t0, 1))
    return results

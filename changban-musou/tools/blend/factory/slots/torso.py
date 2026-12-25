"""Torso: undergarment robe with crossed collar, cuirass, straps, belt.  Styles are fitted to the body by ray casts, so every body works.

Common options (all styles):  color (plate/main tint hex), trim (gold edge hex), cord (lacing / accent hex), belt (belt cloth hex),
  under (under-robe color hex), collar (collar cloth hex), mirrors (bool, round chest mirrors), buttons (bool), waist_cord (bool), neck_cloth (bool).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .. import core
from ..core import hexc
from ..geo import ss


def _setup(c, o, plate_preset, hero):
    pal = c.palette
    col = c.color(o.get("color"), pal.get("metal", "#c9d2de"))
    trim = c.color(o.get("trim"), pal.get("trim", "#c8923a"))
    cord = c.color(o.get("cord"), pal.get("accent", "#1c3f7a"))
    under = c.color(o.get("under"), pal.get("main", "#e8e8e4"))
    k = 1.4 if o.get("metallic", True) else 1.0
    m = {}
    m["plate"] = c.use("torso_plate", plate_preset, tint=hexc(col, k), cord_tint=hexc(cord, .9))
    m["trim"] = c.use("torso_trim", "trim", tint=hexc(trim, 1.0) if o.get("trim_raw") else hexc(trim, 1.0), rough_mul=.75)
    m["strap"] = c.use("torso_strap", "leather", tint=hexc(o.get("strap", "#8c7d7d"), 1.0))
    m["sash"] = c.use("torso_sash", "silk", tint=hexc(c.color(o.get("belt"), cord), 1.1), tex="jacquard" if hero else "linen")
    m["cord"] = c.use("torso_cord", "cord", tint=hexc(cord))
    m["robe"] = c.use("torso_robe", "silk", tint=hexc(under), sway=0.0, dirt=.5)
    m["collar"] = c.use("torso_collar", "linen", tint=hexc(c.color(o.get("collar"), cord), 1.2), tex="linen")
    m["mirror"] = c.use("torso_mirror", "mirror")
    return m


def _under_robe(c, m, o):
    """Under-robe around the upper body with a crossed collar."""
    b = c.b; Z = c.Z
    uz = np.linspace(Z(1.24), Z(1.535), 16); ut = np.linspace(-math.pi, math.pi, 49)
    def on_up(z, t, off):
        r = c.Rt(min(z, Z(1.53)), t) + off; return V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z))
    cwt = lambda p, *_: c.near_weights(p, c.TORSO)
    rows = [[on_up(z, t, .013) for t in ut] for z in uz]
    b.grid(rows, [[(t * .13, z) for t in ut] for z in uz], cwt, m["robe"], ref=lambda p: V((0, c.cy(p[2]), p[2])))
    for s, off in ((1, .020), (-1, .026)):                 # the wearer's left side lies on top
        cl = []
        for k in np.linspace(0, 1, 22):
            t = s * (2.9 * (1 - k) ** 1.15 - .30 * k ** 2); z = Z(1.522) - .012 * math.cos(t) - .125 * ss(.38, 1, k) * k; cl.append((t, z))
        band = [[on_up(z + dz, t + dt_ * s, off + e) for t, z in cl] for dz, dt_, e in ((-.020, -.05, -.004), (-.012, -.03, .003), (.004, .02, .004), (.014, .05, -.003))]
        b.grid(band, b.metric(band), cwt, m["collar"], ref=lambda p: V((0, c.cy(p[2]), p[2])))
    return on_up


def _cuirass(c, o, m, hero, seg, nv, edge):
    b = c.b; Z = c.Z; Rt = c.Rt
    tw = c.sets("pelvis", "spine1", "spine2", "chest")
    torso_w = lambda p, *_: c.near_weights(p, tw)
    ths = np.linspace(-math.pi, math.pi, seg + 1)
    OFF = .020 if hero else .017
    def on_torso(z, t, off): return c.torso_point(z, t, off)
    def ztop(t):
        s = abs(math.sin(t)); return Z(1.405) - .085 * ss(.55, 1.0, s)
    rows = []; uv = []; circ = .96
    for a in range(nv + 1):
        k = a / nv; z0 = Z(1.0)
        rows.append([on_torso(z0 + (ztop(t) - z0) * k, t, OFF + .010 * math.sin(k * math.pi) * max(math.cos(t), 0)) for t in ths]); uv.append([((t + math.pi) / (2 * math.pi) * circ, rows[-1][j].z) for j, t in enumerate(ths)])
    b.grid(rows, uv, torso_w, m["plate"])
    cy0 = c.cy(Z(1.2))
    b.tube([p + (p - V((0, c.cy(p.z), p.z))).normalized() * .002 for p in rows[-1][:-1]], edge, m["trim"], torso_w, 8, (1, .75), True)
    # shoulder straps join the front and the back
    for s in (1, -1):
        path = []
        for k in np.linspace(0, 1, 15):
            x = s * (.118 + .012 * math.sin(k * math.pi)); y = c.cy(Z(1.4)) - .14 + .27 * k
            h = c.T_all.ray_cast(V((x, y, Z(1.75))), V((0, 0, -1)), .6)
            z = h[0].z if h[0] else Z(1.42); path.append(V((x, y, max(z, Z(1.36)) + .022)))
        f = on_torso(ztop(s * .72) - .02, s * .72, OFF + .012); bk = on_torso(ztop(s * 2.42) - .02, s * 2.42, OFF + .012); path[0] = f; path[-1] = bk
        q = np.array(path)
        for _ in range(3): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        rr = [[V(p) + V((d, 0, 0)) + V((0, 0, -abs(d) * .12)) for d in np.linspace(-.032, .032, 5)] for p in q]
        b.grid(rr, b.metric(rr), lambda p, *_: c.near_weights(p, c.sets("chest", "clav_l", "clav_r")), m["strap"], ref=(0, c.cy(Z(1.25)), Z(1.25)))
        for d in (-.032, .032): b.tube([V(p) + V((d, 0, .001)) for p in q], .0045, m["trim"], lambda p: c.near_weights(p, c.sets("chest", "clav_l", "clav_r")), 6)
    if hero and o.get("mirrors", True):
        two = o.get("mirrors") == "two"               # art 2026-12-23: ONE central breast mirror (two round plates on the chest read as a bra)
        for t, kk in (((.60, 1.0), (-.60, 1.0)) if two else ((0.0, 1.45),)):
            z0 = 1.285 if two else 1.30
            cc = on_torso(Z(z0), t, OFF + .012); n = (on_torso(Z(z0), t, .1) - V((0, c.cy(Z(z0)), Z(z0)))).normalized(); n = (n + V((0, 0, .05))).normalized()
            b.lathe([(.071 * kk, -.008), (.074 * kk, .004), (.070 * kk, .010), (.063 * kk, .009), (.060 * kk, .004)], cc, n, V((0, 0, 1)), m["trim"], torso_w, 36)
            b.lathe([(.060 * kk, .005), (.050 * kk, .012), (.030 * kk, .019), (.012 * kk, .022), (.0005, .0225)], cc, n, V((0, 0, 1)), m["mirror"], torso_w, 36)
            for q in range(12):
                a = q / 12 * 2 * math.pi; u = n.cross(V((0, 0, 1))).normalized(); w = n.cross(u)
                b.lathe([(.0052, 0), (.0045, .003), (.0004, .005)], cc + n * .010 + (u * math.cos(a) + w * math.sin(a)) * .067 * kk, n, u, m["trim"], torso_w, 8)
    if hero and o.get("buttons", True):
        for z, t in ((1.36, 0), (1.2, 0), (1.10, 0)): b.lathe([(.017, 0), (.018, .005), (.013, .009), (.0005, .011)], on_torso(Z(z), t, OFF + .008), V((0, -1, .05)), V((0, 0, 1)), m["trim"], torso_w, 16)
    if hero and o.get("waist_cord", True):
        b.tube([on_torso(z, 0, OFF + .012) for z in np.linspace(Z(1.385), Z(1.04), 16)], .007, m["cord"], torso_w, 8)
        for s in (1, -1): b.tube([on_torso(Z(1.25) - (Z(1.25) - Z(1.12)) * k, s * (.45 - .45 * k), OFF + .012) for k in np.linspace(0, 1, 12)], .0065, m["cord"], torso_w, 8)
    return on_torso, OFF


def _belt(c, o, m, hero, on_torso, OFF):
    """art 2026-12-23: the old fat sash tube is replaced by the flat woven belt of belts.py (sash with knot for the hero style, leather for soldiers)."""
    from .torso_kit import belt as _kit_belt
    _kit_belt(c, o, dict(m, jade=m["trim"]), o.get("belt_type", "sash" if hero else "leather"), 1.0, h=.060, buckle=o.get("buckle", "none" if hero else "round"), off=.030)


def _neck_cloth(c, o, m, on_up):
    b = c.b; Z = c.Z
    nw = lambda p, *_: c.near_weights(p, c.sets("chest", "neck"))
    nt = np.linspace(-math.pi, math.pi, 57); rows = []
    for a, (z, off) in enumerate([(1.452, .016), (1.462, .034), (1.482, .041), (1.500, .036), (1.506, .026), (1.512, .036), (1.527, .036), (1.538, .024), (1.536, .012)]):
        zz = Z(z); zc = min(zz, Z(1.533))
        rows.append([on_up(zc, t, off * (1 + .22 * math.sin(5 * t + a * .8) + .14 * math.sin(11 * t - a))) + V((0, 0, zz - zc - .030 * max(math.cos(t), 0) + .004 * math.sin(7 * t + a))) for t in nt])
    b.grid(rows, [[(t * .1, r_[0].z) for t in nt] for r_ in rows], nw, m["collar"], ref=lambda p: V((0, c.cy(p[2]), p[2])))


@style("torso", "scale_cuirass", default=True, doc="Fish-scale cuirass with straps, round mirrors, buttons, cord and a sash belt (the Zhao Yun look).",
       options={"color": "plate hex", "trim": "edge hex", "cord": "accent hex", "mirrors": "bool", "buttons": "bool", "waist_cord": "bool"})
def scale_cuirass(c, o):
    m = _setup(c, o, "scale_plate", True)
    on_up = _under_robe(c, m, o)
    on_torso, OFF = _cuirass(c, o, m, True, 72, 22, .0085)
    _belt(c, o, m, True, on_torso, OFF)
    if o.get("neck_cloth", True): _neck_cloth(c, o, m, on_up)


@style("torso", "lamellar_cuirass", doc="Laced lamellar cuirass with a leather belt and studs (the soldier look).",
       options={"color": "plate hex", "trim": "edge hex", "cord": "lacing hex"})
def lamellar_cuirass(c, o):
    m = _setup(c, o, "lamellar", False)
    on_up = _under_robe(c, m, o)
    on_torso, OFF = _cuirass(c, o, m, False, 40, 12, .007)
    _belt(c, o, m, False, on_torso, OFF)
    if o.get("neck_cloth", True): _neck_cloth(c, o, m, on_up)


# normalise author words for the two original styles (torso kit): dict values, synonyms (owner: torso)
from . import REG as _REG
from .torso_kit import norm as _norm
for _n in ("scale_cuirass", "lamellar_cuirass"):
    _fn, _doc, _op = _REG["torso"][_n]
    _REG["torso"][_n] = ((lambda c, o, _fn=_fn: _fn(c, _norm(c, o))), _doc, _op)

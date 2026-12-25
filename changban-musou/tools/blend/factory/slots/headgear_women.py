"""Headgear for women and ornament sets: phoenix crown, hairpin sets with dangles and combs, circlets (tiaras), floral crowns, feathered brow band.  Kit: hgkit.py."""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .hgkit import K, covers
from .headgear_helmets import arc_path
from .headgear_hats import cl


def knot_center(k):
    """Where hair ornaments go: the hair slot's knot (c.shared['hair_knot'] = z of its top) or the back of the crown."""
    z = k.c.shared.get("hair_knot")
    top = k.top_point()
    return V((top.x, top.y + .03, (z - .03) if z else top.z - .012))


def pin_stick(k, a, b, mat, r=.0022, head=None, hm=None):
    k.tube([a, b], r, mat, 5)
    if head: k.sphere(a, head, hm or mat, 6)


def dangle(k, p, n, color, length=.05, gm=None):
    c = k.c; pm = k.m("pearl", "pearls")
    k.tube([p, p + V((0, 0, -.004))], .0012, gm or k.m("metal", "trim"), 3)
    c.cloth("tassel", "head", [p + V((0, 0, -.004))], length * k.sc, [.012, .01], pm)
    for q in range(2): k.sphere(p + V((0, 0, -.012 - q * .01)), .0055, pm, 6)


@style("headgear", "hairpins", doc="Hairpin set: long pins fanned through the bun, with dangling pearls or petals, optional jade bead, comb (peach blossom) and crescent pins.",
       options={"metal": "hex", "jade": "hex", "dangles": "hex", "pins": "count", "comb": "none|peach|plain|crescent", "size": "m (crescent)", "pearls": "count", "length": "m"})
def hairpins(c, o):
    k = K(c, o); gold = k.m("metal", "gold_filigree", o.get("metal")); jade = k.m("jade", "jade"); P = knot_center(k)
    n = int(o.get("pins", 2)); L = float(o.get("length", .13)) * k.sc; dg = k.m("dang", "satin", o.get("dangles", "#ffb7c9"), 1.0)
    for q in range(n):
        a = (q - (n - 1) / 2) * .55; d = V((math.sin(a), .25, .85)).normalized(); head = P + d * L
        pin_stick(k, P - d * .02, head, gold, .0024, .007, jade if q % 2 == 0 and o.get("jade") else gold)
        for e in range(3):                                           # petals of the pin head
            ang = e * 2.09; k.lock([head, head + V((math.cos(ang) * .012, math.sin(ang) * .01, .008))], .007, .003, .002, dg, normal=V((0, 1, 0)))
        dp = P + d * (L * .8) + V((0, 0, -.004)); dangle(k, dp, 2, dg, float(o.get("dangle_len", .06)), gold)
    cb = o.get("comb", "none")
    if cb == "crescent":
        for sd in (1, -1):
            p0 = P + V((sd * .06, -.01, .005)); path = arc_path(p0, V((sd * .4, .2, .9)), V((-sd * .8, 0, -.2)), 3.0, .12 * k.sc, 12)
            k.lock(path, .006 * k.sc, .001, .003, k.m("silver", "silver_filigree", o.get("metal")), normal=None)
    elif cb != "none":
        base = P + V((0, -.04, .02)); fm = dg
        for q in range(7):
            a = (q - 3) * .28; k.lock([base, base + V((math.sin(a) * .03, -.004, math.cos(a) * .045))], .008, .004, .002, fm if cb == "peach" else gold, normal=V((math.cos(a), 0, -math.sin(a))))
        k.lathe(base + V((0, 0, -.004)), V((0, 0, 1)), [(.012, 0), (.014, .006), (.0005, .012)], gold, seg=10)


@style("headgear", "phoenix_crown", doc="Phoenix crown for noble women: gold circlet with a rising phoenix (wings, tail plumes), flower plates and pearl strings hanging at the temples (cloth sim).",
       options={"metal": "hex", "feather": "hex", "gem": "hex", "pearls": "count of strings", "size": "0.8..1.3"})
def phoenix_crown(c, o):
    k = K(c, o); gold = k.m("metal", "gold_filigree", o.get("metal")); cc = cl(k, .004); gem = k.m("gem", "gems"); sz = float(o.get("size", 1.0))
    k.band(.01, .03, cc + .004, .006, gold)
    P = V((0, k.hc[1] - k.r_at(0) * k.size - cc - .006, k.hz(.044)))
    k.lathe(P, V((0, -1, .2)), [(.0005, 0), (.018, .002), (.02, .006), (.012, .012), (.0005, .014)], gold, seg=14)
    k.sphere(P + V((0, -.012, 0)), .008, gem, 8)
    fm = k.m("feather", "feather_pheasant", o.get("feather"))
    B = k.top_point(.006)
    # phoenix: body on top, head toward the front, wings swept back and up, three tail plumes streaming back
    k.lathe(B + V((0, -.005, .0)), V((0, -1, .35)), [(.0005, -.012), (.014, -.004), (.018, .01), (.012, .028), (.006, .036), (.0005, .044)], gold, seg=12, sx=.9)
    k.sphere(B + V((0, -.052 * sz, .026 * sz)), .008, gold, 8)
    k.lock([B + V((0, -.052 * sz, .024)), B + V((0, -.07 * sz, .016))], .004, .0008, .004, gold, normal=V((1, 0, 0)))
    for sd in (1, -1):
        path = arc_path(B + V((sd * .01, .0, .01)), V((sd * .7, .4, .4)), V((-sd * .2, 0, 1)), 1.1, .12 * sz * k.sc, 8)
        k.lock(path, .03 * sz, .004, .004, gold)
        for q in range(3):
            pth = arc_path(B + V((sd * .008, .024, .002)), V((sd * (.15 + .18 * q), 1, .25 - .12 * q)), V((0, 0, -1)), 1.0 + .25 * q, (.16 + .05 * q) * k.sc, 9)
            k.lock(pth, .01, .003, .003, fm if q != 1 else gold, normal=None)
    n = int(o.get("pearls", 3)); pm = k.m("curtain", "pearls")
    for sd in (1, -1):
        for q in range(n):
            t = sd * (1.2 + .22 * q); p = k.pt(k.hz(.0), t, k.r_at(t) * k.size + cc + .014)
            for e in range(3): k.sphere(p + V((0, 0, -.012 * e)), .006, pm, 6)
            c.cloth("tassel", "head", [p + V((0, 0, -.034))], (.09 + .015 * q) * k.sc, [.012, .01], pm)
    for sd in (1, -1):
        p = k.pt(k.hz(.04), sd * 1.0, k.r_at(1.0) * k.size + cc + .016)
        k.lathe(p, V((sd * .8, -.5, 0.1)), [(.0005, 0), (.014, 0), (.012, .006), (.0005, .01)], gold, seg=12); k.sphere(p + V((sd * .008, -.006, 0)), .006, gem, 6)


@style("headgear", "tiara", doc="Circlet: slim gold band with a raised front and studs (stars, beads), optional silk tail from the ponytail knot (cloth) and feathers.",
       options={"metal": "hex", "studs": "count", "stud_shape": "star|bead|gem", "silk": "hex or none", "silk_len": "m", "peak": "m"})
def tiara(c, o):
    k = K(c, o); gold = k.m("metal", "trim", o.get("metal", o.get("color"))); cc = cl(k, .003); pk = float(o.get("peak", .03)) * k.sc
    rows = []
    for dz, e in ((-.011, 0), (-.011, .004), (-.008, .0055), (.008, .0055), (.011, .004), (.011, 0)):
        rows.append([V(p.x, p.y, p.z + .001) if False else p for p in k.ring(.012 + dz / k.sc, cc + e - .002, 1.0)])
    # raised front: a centre gable
    for r in rows[2:4]:
        for i, p in enumerate(r):
            t = -math.pi + 2 * math.pi * i / (len(r) - 1); f = max(0, 1 - abs(t) / .5) ** 1.5
            p.z += pk * f
    k.b.grid(rows, k.b.metric(rows), k.hw, gold, ref=k.axis_ref())
    n = int(o.get("studs", 7)); sh = o.get("stud_shape", "star"); sm = k.m("stud", "trim", o.get("stud_color"))
    for q in range(n):
        t = (q - (n - 1) / 2) / max(n - 1, 1) * 1.9; z = k.hz(.012) + pk * max(0, 1 - abs(t) / .5) ** 1.5 + .002
        p = k.pt(z, t, k.r_at(t) * k.size + cc + .0075)
        if sh == "star":
            for a in range(5): k.lock([p, p + V((math.sin(a * 1.2566) * .009 * math.cos(t), 0, math.cos(a * 1.2566) * .009)) + V((math.sin(t) * 0, math.sin(a * 1.2566) * .009 * math.sin(t) * -1 * 0, 0))], .003, .0008, .0015, sm, normal=V((math.sin(t), -math.cos(t), 0)))
            k.sphere(p, .004, sm, 6)
        else: k.sphere(p, .0062, k.m("gem", "gems") if sh == "gem" else sm, 6)
    if o.get("silk", "none") not in ("none", None, False):
        t = math.pi; p = k.pt(k.hz(.012), t, k.r_at(t) * k.size + cc + .012)
        c.cloth("ribbon", "head", [p], float(o.get("silk_len", .45)) * k.sc, [.03, .05], k.m("silk", "satin", o["silk"], 1.2, sway=0))
    if o.get("feathers"):
        fm = k.m("feather", "feather_pheasant", o.get("feather_color"))
        for sd in (1, -1):
            b0 = k.pt(k.hz(.02), sd * 1.1, k.r_at(1.1) * k.size + cc + .01); path = arc_path(b0, V((sd * .3, .3, 1)), V((0, 1, 0)), .8, .22 * k.sc, 7)
            k.feather(path, .06 * k.sc, fm, "pheasant", plane=(1, 0, 0))


@style("headgear", "floral_crown", doc="Wreath of flowers (peach, lotus, plum) round the head with leaves and a few hanging petals.",
       options={"flower": "hex", "leaf": "hex", "count": "flowers", "kind": "peach|lotus|plum", "metal": "hex"})
def floral_crown(c, o):
    k = K(c, o); fl = k.m("flower", "satin", o.get("flower", "#f2a0b8"), 1.1); lf = k.m("leaf", "satin", o.get("leaf", "#3f7a4a"), 1.0); gold = k.m("metal", "trim", o.get("metal")); cc = cl(k, .003)
    n = int(o.get("count", 9)); kind = o.get("kind", "peach")
    k.tube(k.ring(.012, cc + .006, 1.0, n=40), .004, k.m("vine", "rope_dark"), 5)
    for q in range(n):
        t = -1.55 + 3.1 * q / (n - 1) if q < n else 0; z = k.hz(.014) + .006 * math.sin(q * 2.1)
        p = k.pt(z, t, k.r_at(t) * k.size + cc + .014); nrm = V((math.sin(t), -math.cos(t), .1)).normalized()
        for a in range(5 if kind != "lotus" else 8):
            ang = a / (5 if kind != "lotus" else 8) * 6.283; side = nrm.cross(V((0, 0, 1))).normalized(); upv = nrm.cross(side)
            tip = p + nrm * .008 + (side * math.cos(ang) + upv * math.sin(ang)) * (.017 if kind != "lotus" else .024)
            k.lock([p, p + nrm * .006 + (side * math.cos(ang) + upv * math.sin(ang)) * .008, tip], .0075, .004, .002, fl)
        k.sphere(p + nrm * .006, .0055, gold, 6)
        for sd in (-1, 1):
            tl = p + nrm.cross(V((0, 0, 1))).normalized() * sd * .022 + nrm * .002
            k.lock([p, tl], .007, .001, .002, lf, normal=nrm)
    for sd in (1, -1):
        for q in range(2):
            t = sd * (1.7 + .3 * q); p = k.pt(k.hz(.0), t, k.r_at(t) * k.size + cc + .012)
            k.lock([p, p + V((0, .004, -.025)), p + V((0, .008, -.05))], .008, .0015, .002, fl)


@style("headgear", "feather_band", doc="Hammered bronze brow band with a small flame crest in front and tall feathers swept back from one side (Nanman warriors, Zhurong).",
       options={"metal": "hex", "feathers": "hex list", "count": "3", "length": "m", "side": "left|right|both", "bead": "hex"})
def feather_band(c, o):
    k = K(c, o); br = k.m("metal", "bronze_hammered", o.get("metal")); cc = cl(k, .003)
    k.band(.004, .03, cc + .004, .006, br)
    r0 = k.r_at(0) * k.size + cc + .008
    for i, (dx, hm) in enumerate(((0, 1.0), (-.014, .66), (.014, .66))):
        p0 = V((dx, k.hc[1] - r0 + .002 + abs(dx) * .2, k.hz(.018)))
        path = [p0 + V((dx * q / 6 * .7, -.003 * math.sin(q / 6 * math.pi), .05 * k.sc * hm * q / 6)) for q in range(7)]
        k.lock(path, .015, .0015, .004, br)
    cols = o.get("feathers") or ["#b82020", "#b82020", "#1fa09a"]
    if isinstance(cols, str): cols = [cols]
    n = int(o.get("count", 3)); L = float(o.get("length", .38)) * k.sc; side = o.get("side", "right")
    sds = {"left": (1,), "right": (-1,), "both": (1, -1)}[side]
    for sd in sds:
        for q in range(n):
            fm = k.m(f"feather{q}", "feather_pheasant", cols[q % len(cols)], 1.1 if cols[q % len(cols)] != "#1fa09a" else 1.0)
            b0 = k.pt(k.hz(.03), sd * 1.1, k.r_at(1.1) * k.size + cc + .008)
            d = V((sd * (.5 + .1 * q), .75, .7 - .15 * q)); path = arc_path(b0, d, V((0, -.3, 1)), .5 + .15 * q, L * (1 - .1 * q), 9)
            k.feather(path, L * .2, fm, "pheasant", plane=(0, 0, 1) if False else (V((sd, 0, 0))).cross(V((0, 1, 0))).cross(V((0, 0, 1))) if False else (0.2, 0, 1))
    if o.get("bead"): k.sphere(V((0, k.hc[1] - r0 - .004, k.hz(.004)), ) if False else k.pt(k.hz(.004), .0, r0 + .006), .008, k.m("bead", "gems"), 8)


covers({"hairpins": "none", "phoenix_crown": "cap", "tiara": "none", "floral_crown": "none", "feather_band": "none"})

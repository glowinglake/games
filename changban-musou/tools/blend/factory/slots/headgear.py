"""Headgear.  band_topknot: headband, topknot with hairpin and crown (Zhao Yun).  iron_helmet: round iron cap with brim, neck curtain and plume (soldiers).

Options: color (metal hex), trim, band (hex), plume (hex), tails (bool ribbons that fly, band_topknot only)
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from ..core import hexc, IDX
from ..geo import smooth2


def _ringfit(c, z, off, n=48):
    tt = np.linspace(-math.pi, math.pi, n + 1)
    return tt, np.array([c.R_head(z, t) for t in tt[:-1]])


@style("headgear", "band_topknot", default=True, doc="Forehead band, topknot with a gold crown and hairpin; two ribbon tails fly from the back.",
       options={"band": "hex", "trim": "hex", "hair": "hex", "tails": "bool"})
def band_topknot(c, o):
    b = c.b; Z = c.Z; hw = lambda p, *_: c.one("head")
    band = c.use("head_band", "silk", tint=hexc(c.color(o.get("band"), c.palette.get("accent", "#1c3f7a")), 1.0), tex="jacquard", dirt=.15)
    trim = c.use("head_trim", "trim", tint=hexc(c.color(o.get("trim"), c.palette.get("trim", "#c8923a"))))
    c.mats["hair_solid"] = {"shader": "hair", "col": "char/tex/hero_hair.png", "tint": hexc(o.get("hair", "#3a3434")), "solid": True}; c.slot_of["hair_solid"] = "headgear"
    tt = np.linspace(-math.pi, math.pi, 49); zb = lambda t: Z(1.752) + .012 * (-math.cos(t))
    Rb = np.array([[c.R_head(zb(t), t) for t in tt[:-1]]]); Rb = smooth2(np.repeat(Rb, 3, 0), 1)[1]
    def bp(t, off, dz):
        r = np.interp(t, tt[:-1], Rb, period=2 * math.pi) + off
        return V((c.head_c[0] + math.sin(t) * r, c.head_c[1] - math.cos(t) * r, zb(t) + dz))
    rows = [[bp(t, off, dz) for t in tt] for off, dz in ((.002, -.013), (.006, -.011), (.0075, 0), (.006, .011), (.002, .013))]
    b.grid(rows, [[(t * .1, r[0].z) for t in tt] for r in rows], hw, band)
    b.lathe([(.0165, 0), (.017, .003), (.012, .006), (.0005, .008)], bp(0, .006, 0), V((0, -1, .12)), V((0, 0, 1)), trim, hw, 20)
    h = c.T_head.ray_cast(V((0, c.head_c[1] + .053, c.head_top + .3)), V((0, 0, -1)), .6)[0]; top = h if h else V((0, c.head_c[1] + .053, c.head_top)); ax = V((0, .42, 1)).normalized()
    b.lathe([(.030, -.012), (.026, .004), (.030, .018), (.034, .034), (.031, .052), (.020, .066), (.0005, .071)], top, ax, V((1, 0, 0)), "hair_solid", hw, 28)
    b.lathe([(.033, .002), (.0345, .006), (.036, .018), (.037, .030), (.0385, .034), (.036, .036)], top, ax, V((1, 0, 0)), trim, hw, 32)
    for q in range(7):
        a = (q - 3) / 3 * 1.1 - math.pi / 2; u = V((math.cos(a), math.sin(a), 0)); u = (u - ax * u.dot(ax)).normalized(); bb = top + ax * .034 + u * .036; hgt = .034 - .006 * abs(q - 3)
        b.tube([bb, bb + ax * hgt * .5 + u * .004, bb + ax * hgt + u * .001], [.0062, .0045, .0006], trim, hw, 6, (1, .6))
    b.tube([top + ax * .024 + V((-.075, 0, 0)), top + ax * .024 + V((.075, 0, 0))], [.0028, .0028], trim, hw, 8)
    for s in (1, -1): b.lathe([(.0005, -.006), (.006, 0), (.0005, .007)], top + ax * .024 + V((s * .076, 0, 0)), V((s, 0, 0)), V((0, 0, 1)), trim, hw, 10)
    if o.get("tails", True):
        for i, off in enumerate((.012, -.012)):
            p0 = bp(math.pi, .004, 0) + V((off, 0, 0.0)); p1 = p0 + V((-.024, .002, -.008))
            c.cloth("ribbon", "head", [p0, p1], .58 - i * .09, [.03, .045], c.use("head_tail", "silk", tint=hexc(c.color(o.get("band"), c.palette.get("accent", "#1c3f7a")), 1.2), tex="linen", sway=0))


@style("headgear", "iron_helmet", doc="Round iron cap with brim ring, peak, neck curtain of plates and horsehair plume.",
       options={"color": "hex", "plume": "hex", "trim": "hex"})
def iron_helmet(c, o):
    b = c.b; Z = c.Z; hw = lambda p, *_: c.one("head")
    steel = c.use("helm_steel", "steel", tint=hexc(c.color(o.get("color"), "#b8b8bc"), 1.0) if o.get("color") else None)
    trim = c.use("helm_trim", "trim", tint=hexc(o.get("trim"), 1.0) if o.get("trim") else hexc("#b88a4a", .7))
    plate = c.use("helm_plate", "lamellar", tint=hexc(c.color(o.get("color"), "#9a9a9e"), 1.1), gray=.25, uv_mul=1.1)
    leather = c.use("helm_leather", "leather", tint=hexc("#7a6a5c"))
    plume = c.use("helm_plume", "plume", tint=hexc(o.get("plume", c.palette.get("accent", "#8a1a14")), 1.0))
    zz = [Z(z) for z in (1.700, 1.715, 1.735, 1.760, 1.785, 1.808, 1.828, 1.846, 1.858, 1.864)]; tt = np.linspace(-math.pi, math.pi, 33); rows = []
    hc = c.head_c
    rb = np.array([[max(c.R_head(Z(1.715), t), .082) for t in tt[:-1]]]); rb = smooth2(np.repeat(rb, 3, 0), 4)[1]; rb = np.append(rb, rb[0])
    for a, z in enumerate(zz):
        k = (z - zz[0]) / (zz[-1] - zz[0]); sc = math.sqrt(max(1 - k ** 2.3, 0))
        rows.append([V((hc[0] + math.sin(t) * (rb[j] + .017 + .0022 * (j % 4 == 0)) * sc, hc[1] - math.cos(t) * (rb[j] + .017 + .0022 * (j % 4 == 0)) * sc, z)) for j, t in enumerate(tt)])
    b.grid(rows, [[(t * .11, r[0].z) for t in tt] for r in rows], hw, steel)
    ring = lambda z, off: [V((hc[0] + math.sin(t) * (rb[j] + off), hc[1] - math.cos(t) * (rb[j] + off), z)) for j, t in enumerate(tt)]
    band = [ring(Z(1.698), .017), ring(Z(1.700), .022), ring(Z(1.722), .022), ring(Z(1.726), .017)]; b.grid(band, [[(t * .11, r[0].z) for t in tt] for r in band], hw, trim)
    pk = [[V((hc[0] + math.sin(t) * (np.interp(t, tt, rb) + .018 + e), hc[1] - math.cos(t) * (np.interp(t, tt, rb) + .018 + e * 1.3), Z(1.704) - e * .45)) for t in np.linspace(-.85, .85, 13)] for e in (0, .012, .024)]
    b.grid(pk[::-1], b.metric(pk[::-1]), hw, steel)
    cur = []
    for a in range(7):
        k = a / 6; z = Z(1.708) - .205 * k
        cur.append([V((hc[0] + math.sin(t) * (np.interp(t, tt, rb, period=2 * math.pi) + .016 + .052 * k ** 1.3), hc[1] + .010 * k - math.cos(t) * (np.interp(t, tt, rb, period=2 * math.pi) + .016 + .045 * k ** 1.3), z)) for t in np.linspace(.86, 2 * math.pi - .86, 25)])
    cw = lambda p, *_: (lambda k: c.one("head") * (1 - k) + c.one("neck") * k)(.35 * (1 - min(max((V(p).z - Z(1.50)) / (Z(1.62) - Z(1.50)), 0), 1)))
    cur = cur[::-1]; b.grid(cur, b.metric(cur), cw, plate)
    b.tube([r[0] for r in cur], .004, leather, cw, 6); b.tube([r[-1] for r in cur], .004, leather, cw, 6); b.tube(cur[0], .0045, leather, cw, 6)
    b.lathe([(.017, -.004), (.015, .006), (.008, .012), (.0065, .034), (.009, .038), (.0005, .042)], V((hc[0], hc[1], Z(1.862))), V((0, 0, 1)), V((1, 0, 0)), trim, hw, 14)
    for q in range(26):
        a = c.rng.random() * 6.28; r = c.rng.uniform(.3, 1); u = V((math.cos(a), math.sin(a), 0)); bb = V((hc[0], hc[1], Z(1.897))); L = c.rng.uniform(.07, .115)
        b.tube([bb + u * .004, bb + u * .022 * r + V((0, 0, .022)), bb + u * .045 * r + V((0, .012, .010)), bb + u * .058 * r + V((0, .024, -L * .6)), bb + u * .056 * r + V((0, .030, -L))], [.004, .0055, .0055, .004, .0008], plume, hw, 4)


@style("headgear", "none", doc="Bare head.")
def bare(c, o): pass

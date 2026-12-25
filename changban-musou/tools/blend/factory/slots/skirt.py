"""Skirt: the cloth robe that hangs from the waist over the legs, and armored tassets (hanging plate panels) on top of it.

Options: length (hem height as a fraction of the reference male: 0.42 = knee-calf, 0.60 = thigh, 0.30 = ankle), robe (hex), plate (hex), trim (hex), panels (bool)
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from ..core import hexc, IDX, BONES
from ..geo import ss


_WORDS = {"ankle": .16, "floor": .12, "calf": .30, "knee": .44, "knee_length": .44, "mid_thigh": .62, "thigh": .66, "short": .70, "mini": .78}


def _len(o, d):
    """length option: number or word (ankle, calf, knee, mid_thigh, short)   # fix(limbs): hero authors wrote words"""
    v = o.get("length", d)
    return float(v) if isinstance(v, (int, float)) else _WORDS.get(str(v), d)


def _legw(c):
    def leg_w(p, *_):
        p = V(p); Z = c.Z
        back = ss(-.02, .10, p.y); k = ss(Z(1.0), Z(.60), p.z) * (.92 - .42 * back); s = ss(-.085, .085, p.x)
        w = np.zeros(len(BONES)); w[IDX["ul_l"]] = k * s; w[IDX["ul_r"]] = k * (1 - s); w[IDX["pelvis"]] = 1 - k; return w
    return leg_w


def _robe(c, o, hero, hem_k):
    b = c.b; Z = c.Z; leg_w = _legw(c)
    if hero:        # art 2026-12-23: tone-on-tone brocade instead of a plain grey sheet
        from . import art_cloth as AC
        mat = AC.robe_mat(c, o, "skirt_robe", c.color(o.get("robe"), c.palette.get("main", "#e8e8e4")), 1.15, sway=.8, dirt=.7)
    else:
        mat = c.use("robe" if False else "skirt_robe", "robe", tint=hexc(c.color(o.get("robe"), c.palette.get("main", "#e8e8e4")), 1.0), sway=.8, dirt=.85)
    hem = Z(hem_k); NR = 22 if hero else 13; US = 132 if hero else 84; tr = np.linspace(-math.pi, math.pi, US + 1)
    ph = c.rng.random(6) * 6.28; z0 = Z(1.02)
    def skirt_r(t, k, extra=0):
        fold = sum(a * math.sin(n * t + q) for a, n, q in ((.35, 9, ph[0]), (.3, 14, ph[1]), (.2, 23, ph[2]), (.15, 5, ph[3])))
        base = c.Rt(Z(1.0), t) + .012; tgt = 1 / math.sqrt((math.sin(t) / .300) ** 2 + (math.cos(t) / .272) ** 2); e = k ** .8
        return base * (1 - e) + tgt * e + extra + fold * .034 * k ** .7 * (0 if extra else 1)
    rows = []; uv = []
    for a in range(NR + 1):
        k = a / NR; z = z0 + (hem - z0) * k; cyz = c.cy(Z(1.0))
        rows.append([V((math.sin(t) * skirt_r(t, k), cyz - math.cos(t) * skirt_r(t, k), z + .012 * math.sin(3 * t + 1) * k)) for t in tr]); uv.append([(t * .25, z) for t in tr])
    b.grid(rows[::-1], uv[::-1], leg_w, mat)
    if hero:        # embroidered hem strip (art 2026-12-23)
        from . import art_cloth as AC
        AC.hem_strip(c, rows, leg_w, o, c.color(o.get("robe"), c.palette.get("main", "#e8e8e4")), h=.085)
    return skirt_r, leg_w, hem, z0


def _panels(c, o, hero, skirt_r, leg_w, hem, z0):
    b = c.b; Z = c.Z
    plate = c.use("skirt_plate", "lamellar", tint=hexc(c.color(o.get("plate"), c.palette.get("metal", "#c9d2de")), 1.4 if hero else 1.2), gray=.85 if hero else .25,
                  cord_tint=hexc(c.color(o.get("cord"), c.palette.get("accent", "#1c3f7a")), .9))
    trim = c.use("skirt_trim", "trim", tint=hexc(c.color(o.get("trim"), c.palette.get("trim", "#c8923a"))) if hero else None) if hero else c.use("skirt_trim", "leather", tint=hexc("#6b5a47"))
    if hero:        # art 2026-12-23: embroidered apron (brocade with gold thread) and an embroidered hem strip
        from . import art_cloth as AC
        brocade, apron_hem = AC.apron_mats(c, o, c.color(o.get("apron") if isinstance(o.get("apron"), str) else None, c.palette.get("accent", "#1c3f7a")))
    else:
        brocade = c.use("skirt_brocade", "silk", tint=hexc(c.color(o.get("apron"), c.palette.get("accent", "#1c3f7a")), 1.1), sway=.8, dirt=.5, tex="jacquard")
    cyz = c.cy(Z(1.0))
    def panel(t0, t1, za, zb, ex, mat, rowsn, cols):
        rr = []
        for a in range(rowsn + 1):
            k = a / rowsn; z = za + (zb - za) * k; kk = (z0 - z) / (z0 - hem)
            rr.append([V((math.sin(t) * skirt_r(t, kk, ex), cyz - math.cos(t) * skirt_r(t, kk, ex), z)) for t in np.linspace(t0, t1, cols + 1)])
        rr = rr[::-1]; b.grid(rr, b.metric(rr), leg_w, mat)
        e = [p for p in rr[0]]; L = [r[0] for r in rr]; Rr = [r[-1] for r in rr]
        b.tube(L[::-1] + e[1:] + Rr[1:], .0065 if hero else .005, trim, leg_w, 6)
    if hero:
        for a, bb, z in ((.10, .92, .60), (-.92, -.10, .60), (.98, 2.05, .63), (-2.05, -.98, .63), (2.12, 3.10, .64), (-3.10, -2.12, .64)): panel(a, bb, Z(1.015), Z(z), .030, plate, 10, 14)
        if o.get("apron", True):
            panel(-.30, .30, Z(1.01), Z(.60), .046, brocade, 10, 8)
            panel(-.30, .30, Z(.60), Z(.50), .046, apron_hem, 3, 8)
    else:
        for a, bb, z in ((.06, 1.05, .70), (-1.05, -.06, .70), (1.10, 2.15, .72), (-2.15, -1.10, .72), (2.2, 4.08, .74)): panel(a, bb, Z(1.01), Z(z), .028, plate, 6, 8)


@style("skirt", "tassets", default=True, doc="Cloth robe to the knee with hanging plate tassets and a front apron (Zhao Yun).",
       options={"length": "hem height 0.3..0.6", "robe": "hex", "plate": "hex", "trim": "hex", "apron": "hex or false"})
def tassets(c, o):
    skirt_r, leg_w, hem, z0 = _robe(c, o, True, _len(o, .42))
    _panels(c, o, True, skirt_r, leg_w, hem, z0)


@style("skirt", "soldier_tassets", doc="Plain cloth skirt with five leather-trimmed lamellar tassets (soldiers).", options={"length": "hem height", "robe": "hex", "plate": "hex"})
def soldier_tassets(c, o):
    skirt_r, leg_w, hem, z0 = _robe(c, o, False, _len(o, .44))
    _panels(c, o, False, skirt_r, leg_w, hem, z0)


@style("skirt", "robe_only", doc="Cloth robe only.", options={"length": "hem height", "robe": "hex"})
def robe_only(c, o):
    _robe(c, o, True, _len(o, .42))

"""Legs: boots, greaves, knee caps.  (Trousers and boot base colors are in the body slot.)

Options: color (greave plate), trim, knee_caps (bool), boot (hex)
"""
from mathutils import Vector as V
from . import style
from . import _util as U
from ..core import hexc, IDX


def _greaves(c, o, hero):
    col = c.color(o.get("color"), c.palette.get("metal", "#c9d2de"))
    boot2 = c.use("leg_boot", "boot", tint=hexc(o.get("boot", "#66605c")) if o.get("boot") else None)
    steel = c.use("leg_steel", "steel", tint=hexc(col, 1.9) if hero else None, rough_mul=.7) if hero else c.use("leg_plate", "lamellar", tint=hexc(col, 1.2), uv_mul=1.1, gray=.25)
    trim = c.use("leg_trim", "trim", tint=hexc(c.color(o.get("trim"), c.palette.get("trim", "#c8923a")))) if hero else None
    from . import limbs_legs as LL                  # art 2026-12-23: real boots (turned cuff, toe, sole) instead of the grey slipper cover
    spec = LL.boot_spec(o, "riding") if o.get("boots") is not False else None
    for s in ("l", "r"):
        K = c.P["ll_" + s]; F = c.P["foot_" + s]; llw = lambda p, s=s: c.one("ll_" + s)
        if spec: LL.boots_build(c, s, dict(spec), o)
        else: U.limb(c, K, F, .16, 1.02, .014, boot2, llw, trim=False, nv=8)
        U.limb(c, K, F, .08, .86, .024, steel, llw, arc=1.45, ridge=.010 if hero else .004, nu=16 if hero else 9, trim=trim if hero else False)
        if hero and o.get("knee_caps", True):
            kc = K + V((0, -.068, .012)); b = c.b
            b.lathe([(.058, -.012), (.056, .004), (.040, .020), (.016, .029), (.0005, .031)], kc, V((0, -1, .12)), V((0, 0, 1)), steel, llw, 24)
            b.lathe([(.060, -.012), (.062, -.004), (.057, .004)], kc, V((0, -1, .12)), V((0, 0, 1)), trim, llw, 24)
            b.lathe([(.016, .028), (.012, .036), (.0005, .040)], kc, V((0, -1, .12)), V((0, 0, 1)), trim, llw, 12)


@style("legs", "greaves", default=True, doc="Steel greaves with gold edges and knee caps (Zhao Yun).", options={"color": "hex", "trim": "hex", "knee_caps": "bool", "boot": "hex"})
def greaves(c, o): _greaves(c, o, True)


@style("legs", "soldier_greaves", doc="Lamellar shin guards over leather boots (soldiers).", options={"color": "hex", "boot": "hex"})
def soldier_greaves(c, o): _greaves(c, o, False)

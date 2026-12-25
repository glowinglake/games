"""Shoulders: layered lames (overlapping curved plates) over each upper arm.

Options: lames (count), length (m along the arm), flare (radius growth), color, trim, studs (bool: boss studs on the top lame), side: both|left|right
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from . import _util as U
from ..core import hexc


def _lames(c, o, hero, n, LEN, A):
    b = c.b
    col = c.color(o.get("color"), c.palette.get("metal", "#c9d2de"))
    mm = c.use("shoulder_plate", "lamellar", tint=hexc(col, 1.4 if hero else 1.2), uv_mul=1.1, gray=.85 if hero else .25, rough_mul=.72, dirt=.2 if hero else .5,
               cord_tint=hexc(c.color(o.get("cord"), c.palette.get("accent", "#1c3f7a")), .9))
    top = c.use("shoulder_top", "steel", tint=hexc(col, 1.9) if hero else None, rough_mul=.7)
    trim = c.use("shoulder_trim", "trim", tint=hexc(c.color(o.get("trim"), c.palette.get("trim", "#c8923a")))) if hero else c.use("shoulder_trim", "leather", tint=hexc("#6b5a47"))
    n = int(o.get("lames", n)); LEN = float(o.get("length", LEN))
    for s, sg in (("l", 1), ("r", -1)):
        side = o.get("side", "both")
        if side not in ("both", s == "l" and "left" or "right"): continue
        S, E_, H, d, f, oo = U.arm_frame(c, s); aw = U.arm_weight_fn(c, s)
        for q in range(n):
            t0 = -.075 + q * LEN / n; h = LEN / n * 1.42; r0 = .084 + .0035 * q - (.022 if q == 0 else 0); rr = []
            for a in range(5):
                k = a / 4; rad = r0 + .012 * k + (.022 * math.sin(k * 1.57) if q == 0 else 0)
                rr.append([S + d * (t0 + h * k) + (oo * math.cos(x) * 1.0 + f * math.sin(x) * 1.04) * rad for x in np.linspace(-A, A, (29 if hero else 15))])
            b.grid(rr[::-1], b.metric(rr[::-1]), lambda p, *_: aw(p), top if q == 0 else mm, ref=lambda p, S=S, d=d: S + d * (V(p) - S).dot(d))
            b.tube(rr[-1], .0062 if hero else .0045, trim, aw, 6)
        if hero and o.get("studs", True):
            for x in (-.75, 0, .75): b.lathe([(.013, 0), (.013, .004), (.008, .008), (.0005, .009)], S + d * (-.03) + (oo * math.cos(x) + f * math.sin(x)) * .092, oo * math.cos(x) + f * math.sin(x), d, trim, aw, 12)


@style("shoulders", "lames", default=True, doc="Five layered curved lames with a steel cap and gold edges (Zhao Yun).", options={"lames": "count", "length": "m", "color": "hex", "trim": "hex", "studs": "bool"})
def lames(c, o): _lames(c, o, True, 5, .21, 2.05)


@style("shoulders", "soldier_lames", doc="Four small lames with leather edges (soldiers).", options={"lames": "count", "color": "hex"})
def soldier_lames(c, o): _lames(c, o, False, 4, .18, 1.8)

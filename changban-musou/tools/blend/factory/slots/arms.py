"""Arms: bracers over the forearm.

Options: color (plate), trim, length (fraction of the forearm covered, 0.71 default), plates (bool: extra plate band)
"""
import numpy as np
from mathutils import Vector as V
from . import style
from . import _util as U
from ..core import hexc, IDX


def _bracers(c, o, hero):
    col = c.color(o.get("color"), c.palette.get("metal", "#c9d2de"))
    steel = c.use("arm_steel", "steel", tint=hexc(col, 1.9) if hero else None, rough_mul=.7) if hero else c.use("arm_leather", "leather", tint=hexc("#806b61"))
    plate = c.use("arm_plate", "lamellar", tint=hexc(col, 1.4 if hero else 1.2), uv_mul=1.1, gray=.85 if hero else .25, cord_tint=hexc(c.color(o.get("cord"), c.palette.get("accent", "#1c3f7a")), .9))
    trim = c.use("arm_trim", "trim", tint=hexc(c.color(o.get("trim"), c.palette.get("trim", "#c8923a")))) if hero else c.use("arm_trimleather", "leather", tint=hexc("#6b5a47"))
    for s in ("l", "r"):
        S, E_, H, d, f, oo = U.arm_frame(c, s); law = lambda p, s=s: c.one("la_" + s)
        U.limb(c, E_, H, .22, .93, .019, steel, law, ridge=.006 if hero else 0, trim=trim, nu=28 if hero else 14)
        if hero and o.get("plates", True): U.limb(c, E_, H, .40, .72, .0235, plate, law, arc=1.25, nu=14, trim=False)


@style("arms", "bracers", default=True, doc="Steel bracers with a laced plate band (Zhao Yun).", options={"color": "hex", "trim": "hex", "plates": "bool"})
def bracers(c, o): _bracers(c, o, True)


@style("arms", "leather_bracers", doc="Leather bracers (soldiers).", options={"color": "hex"})
def leather_bracers(c, o): _bracers(c, o, False)

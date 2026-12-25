"""Extras: small add-ons.  appearance.extras is a list; every entry is a string (style) or a dict {"style"|"type"|"kind": ..., options}.

Styles: sash_tails (two cloth tails hanging from the belt, cloth sim).   Options: color, length, side, count, ragged
"""
import math
from mathutils import Vector as V
from . import style
from ..core import hexc


@style("extras", "sash_tails", default=True, doc="Sash tails at the hip that flutter (cloth sim): two by default, at the wearer's left hip (the Zhao Yun look).",
       options={"color": "hex", "length": "m of the shortest tail (.52)", "side": "left (default) | right (mirrored)", "count": "number of tails (2)", "ragged": "bool: torn cloth (tattered preset)"})
def sash_tails(c, o):
    pel = c.P["pelvis"]; n = int(o.get("count", 2)); sg = -1 if "right" in str(o.get("side", "")).lower() else 1
    col = c.color(o.get("color"), c.palette.get("accent", "#1c3f7a")); ragged = bool(o.get("ragged"))
    name = "extra_sash" if (o.get("color") is None and not ragged) else "extra_sash_%s%s" % (str(col).lstrip("#"), "_r" if ragged else "")
    mat = c.use(name, "tattered" if ragged else "silk", tint=hexc(col, 1.6 if ragged else 1.2), **({} if ragged else {"tex": "linen", "sway": 0}))
    for i in range(n):
        x = .155 + i * .03; pins = []
        for k in range(3):
            lx = x + (k - 1) * .022; ly = .125; lz = .150 - (k - 1) * .018 - i * .03
            pins.append(pel + V((sg * lx, -lz, ly)))
        L = float(o.get("length", .52)) + i * .1
        c.cloth("skirt_panel", "pelvis", pins, L, [.05, .085], mat)
        from .extras_cloth import hang; hang(c, "pelvis", pins, L, .05, .085, mat)        # static preview proxy, only in slot sheets

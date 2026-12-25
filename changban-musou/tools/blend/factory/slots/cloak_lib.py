"""Shared helpers of the cloak modules (cloak.py, cloak_mantle.py, cloak_robes.py).  Not a slot module: it registers no style.

  back_pins(c, n, span, u0, u1)      pins on the back arc of the shoulders (Blender axes), same arc as the Zhao Yun cape
  sheet(c, kind, bone, pins, L, width, mat, desc, ...)
        = c.cloth(...) (the sim entry the game moves) PLUS, only when env FACTORY_CLOTH_PROXY=1 (slot_sheet.py sets it), a static proxy mesh of
          the sheet hanging straight down from the pins, so that sheets and catalogs show where a sim cloak hangs.  Real builds never get the proxy.
  drape(c, pins, L, wt, wb, ...)     rows of points of a sheet hanging from `pins` and kept outside the torso (used by proxies and rigid cloaks)
  chest_w(c, z_hi, z_lo)             skin weights for a rigid cloak: chest at z_hi blending down to spine1 / pelvis at z_lo
  rigid(c, rows, mat, w, ...)        b.grid with outward winding
  clasp(c, kind, at)                 round jade / bronze / gold / beast clasp at the throat or shoulder (rigid, chest bone)
  trim_edge(c, row, mat, w, r)       thin tube along an edge row
All sizes in metres of the reference male; call c.Z(z) for heights that depend on the body.
"""
import math
import os
import numpy as np
from mathutils import Vector as V
from ..core import IDX, BONES, hexc
from ..geo import ss
from .. import materials as M


def proxy_on():
    return os.environ.get("FACTORY_CLOTH_PROXY") == "1"


def back_pins(c, n=11, span=1.25, u0=-1.0, u1=1.0, depth=.178, half=.225, rise=.128, dz=.022):
    """Pins across the back of the shoulders (arc around the chest bone).  u runs -1 (wearer's left, +X) .. +1 (right).
    A half cloak uses u0..u1 on one side only, e.g. u0=-1.0, u1=0.1 for the left shoulder."""
    chest = c.P["chest"]
    return [chest + V((-math.sin(u * span) * half, math.cos(u * span) * depth - .004, rise - abs(u) * dz)) for u in np.linspace(u0, u1, n)]


def chest_w(c, z_hi, z_lo, spine=.45):
    """Weight function of a rigid cloak hanging from the shoulders: chest at z_hi, blended to spine1 + pelvis at z_lo."""
    def w(p, *_):
        z = V(p).z; a = ss(z_hi, z_lo, z); r = np.zeros(len(BONES)); r[IDX["chest"]] = 1 - a; r[IDX["spine1"]] = a * spine; r[IDX["pelvis"]] = a * (1 - spine); return r
    return w


def drape(c, pins, L, wt, wb, rows=12, flare=.10, pleat=.012, clear=.03, seed=1, center=None):
    """Rows (top to hem) of points: a sheet hanging down from `pins` (at least 2), widening to width wb at the hem (wt is unused for the top: the
    top follows the pins), pushed radially out of the torso so it never cuts the body."""
    P = [V(p) for p in pins]; n = len(P); xs = [p.x for p in P]; cx = (max(xs) + min(xs)) / 2 if center is None else center; span = max(max(xs) - min(xs), .1)
    ph = np.random.default_rng(seed).random(4) * 6.28; out = []
    for a in range(rows + 1):
        k = a / rows; row = []; s = 1 + (wb / span - 1) * k ** .8
        for i, p in enumerate(P):
            x = cx + (p.x - cx) * s; z = p.z - L * k; y = p.y + flare * k
            cyz = c.cy(min(max(z, c.Z(.9)), c.Z(1.5))); t = math.atan2(x, cyz - y); r = math.hypot(x, y - cyz)
            if abs(t) > 1.0:
                rm = c.Rt(min(max(z, c.Z(.9)), c.Z(1.5)), t) + clear
                if r < rm: x *= rm / r; y = cyz + (y - cyz) * rm / r
            y += pleat * k * math.sin(i * 1.9 + ph[0]) + pleat * .5 * k * math.sin(i * 3.1 + ph[1])
            row.append(V((x, y, z)))
        out.append(row)
    return out


def rigid(c, rows, mat, w, ref=None, uvs=1.0):
    b = c.b
    b.grid(rows, b.metric(rows, uvs, uvs), w, mat, ref=ref if ref is not None else (lambda p: V((0, c.cy(p[2]), p[2]))))


def trim_edge(c, row, mat, w, r=.008, seg=6):
    c.b.tube([V(p) for p in row], r, mat, w, seg)


def sheet(c, kind, bone, pins, L, width, mat, desc=None, gpu=False, proxy=True, rows=12, flare=.10, proxy_desc=None, proxy_center=None, **kw):
    """Cloth sim entry + (preview only) static proxy.  `mat` = name of the material descriptor in c.mats (register it before, or pass `desc`)."""
    if desc is not None: c.mats[mat] = desc; c.slot_of[mat] = c.cur_slot
    w = list(width) if hasattr(width, "__len__") else [width, width]
    c.cloth(kind, bone, pins, L, w, mat, gpu=gpu, **kw) if gpu else c.cloth(kind, bone, pins, L, w, mat, **kw)
    if proxy and proxy_on():
        d = proxy_desc or c.mats[mat]
        pm = mat + "_proxy"
        if d.get("shader") == "cape":
            d = M.make("silk", tint=d["tint"]); d["sway"] = 0.0
        if pm not in c.mats: c.mats[pm] = d; c.slot_of[pm] = c.cur_slot
        pr = drape(c, pins, L, w[0], w[1], rows=rows, flare=flare, center=proxy_center)
        rigid(c, pr, pm, lambda p, *_: c.one(bone))


def clasp(c, kind="bronze", at="front", color=None, size=.03):
    """Round clasp (rigid, chest bone) at the throat (`front`) or on the `left` / `right` shoulder front.  kind: jade | bronze | gold | beast."""
    b = c.b
    pre = {"jade": ("jade", None), "bronze": ("bronze", None), "gold": ("trim", None), "beast": ("beast_relief", None)}.get(kind, ("bronze", None))
    mat = c.use("clasp_" + kind, pre[0], tint=(hexc(color) if color else None)) if pre[0] != "jade" else c.use("clasp_jade", "jade")
    z = c.P["neck"].z - .035; t = {"front": 0.0, "left": .95, "right": -.95}.get(at, 0.0)
    p = c.torso_point(z, t, .028); n = V((math.sin(t), -math.cos(t), .18)).normalized()
    w = lambda q, *_: c.one("chest")
    b.lathe([(size, 0), (size, .006), (size * .72, .010), (size * .35, .013), (.0005, .014)], p, n, V((0, 0, 1)), mat, w, seg=20)
    b.lathe([(size * 1.18, -.001), (size * 1.18, .003), (size * 1.0, .004)], p, n, V((0, 0, 1)), c.use("clasp_rim", "trim"), w, seg=20)

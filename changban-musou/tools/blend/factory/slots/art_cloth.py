"""Embroidered cloth helpers (art, 2026-12-23): aprons, robe hems, tone-on-tone robes.  Not a slot module.

    apron_mats(c, o, color)    -> (main material, border material) of a front apron: brocade with gold thread + an embroidered hem strip
    robe_mat(c, o, name, color, tint_k)   tone-on-tone brocade robe material (pattern luminance only, no gold thread)
    hem_ring(c, o, rowfn, ...)           embroidered strip around a robe hem (see skirt.py)
Options (skirt option dict): apron_pattern, robe_pattern, hem (border pattern), pattern (all).  Pattern words:
    cloud wave dragon keyfret phoenix crane lotus plum diamond coin bamboo pheasant tiger    border words: cloud wave dragon keyfret lotus
Default pattern: stable pick from the hero id, so that neighbours differ.
"""
import math
import zlib
import numpy as np
from mathutils import Vector as V
from ..core import hexc

BROCADE = {"cloud": "brocade_cloud", "wave": "brocade_wave", "dragon": "brocade_dragon", "keyfret": "brocade_keyfret", "phoenix": "brocade_phoenix", "crane": "brocade_crane",
           "lotus": "brocade_lotus", "plum": "brocade_plum", "diamond": "brocade_diamond", "coin": "brocade_coin", "bamboo": "brocade_bamboo", "pheasant": "brocade_pheasant", "tiger": "brocade_tiger"}
BORDER = {"cloud": "border_cloud", "wave": "border_wave", "dragon": "border_dragon", "keyfret": "border_keyfret", "lotus": "border_lotus"}
BORDER_OF = {"phoenix": "cloud", "crane": "cloud", "plum": "lotus", "diamond": "keyfret", "coin": "keyfret", "bamboo": "lotus", "pheasant": "wave", "tiger": "keyfret"}
APRON_DEFAULTS = ("cloud", "wave", "dragon", "keyfret", "phoenix", "crane", "lotus", "coin")
ROBE_DEFAULTS = ("diamond", "keyfret", "cloud", "coin", "wave", "lotus")


def _h(c, salt):
    return zlib.crc32((str(c.id) + salt).encode())


def pick(c, o, role, defaults):
    w = o.get(role + "_pattern") or o.get("pattern")
    if isinstance(w, str) and w in BROCADE:
        return w
    return defaults[_h(c, role) % len(defaults)]


def border_of(word):
    return word if word in BORDER else BORDER_OF.get(word, "cloud")


def apron_mats(c, o, color, thread=None):
    word = pick(c, o, "apron", APRON_DEFAULTS)
    thr = c.color(thread or o.get("thread") or o.get("trim"), c.palette.get("trim", "#c8923a"))
    main = c.use("skirt_apron_" + word, BROCADE[word], tint=hexc(color, 1.2), sway=.8, dirt=.45, has_cord=1, cord_tint=hexc(thr, .95))
    bw = border_of(o.get("hem") if isinstance(o.get("hem"), str) and o.get("hem") in BORDER else word)
    bord = c.use("skirt_hem_" + bw, BORDER[bw], tint=hexc(color, 1.25), sway=.8, dirt=.4, has_cord=1, cord_tint=hexc(thr, 1.0))
    return main, bord


def robe_mat(c, o, name, color, k=1.15, role="robe", defaults=None, **kw):
    word = pick(c, o, role, defaults or ROBE_DEFAULTS)
    return c.use(name, BROCADE[word], tint=hexc(color, k), has_cord=0, **kw)


def hem_ring(c, o, rowfn, w, color, h=.085, thread=None, name="skirt_ring"):
    """Strip of embroidery around a skirt hem.  rowfn(k) -> list of points of the ring at fraction k of the strip (0 top, 1 hem)."""
    b = c.b
    word = pick(c, o, "apron", APRON_DEFAULTS)
    bw = border_of(o.get("hem") if isinstance(o.get("hem"), str) and o.get("hem") in BORDER else word)
    thr = c.color(thread or o.get("thread") or o.get("trim"), c.palette.get("trim", "#c8923a"))
    mat = c.use(name + "_" + bw, BORDER[bw], tint=hexc(color, 1.25), sway=.8, dirt=.4, has_cord=1, cord_tint=hexc(thr, 1.0))
    rows = [rowfn(k) for k in np.linspace(0, 1, 4)]
    b.grid(rows[::-1], b.metric(rows[::-1]), w, mat)
    return mat


def hem_strip(c, rows, w, o, color, h=.09, off=.003, name="skirt_hemstrip"):
    """Embroidered border strip on the lower `h` metres of a skirt given as rows of points (top -> hem)."""
    b = c.b
    cyz = c.cy(c.Z(1.0))
    zh = min(p.z for p in rows[-1])
    sel = [r for r in rows if max(p.z for p in r) <= zh + h + .02]
    if len(sel) < 2:
        sel = list(rows[-2:])
    word = pick(c, o, "apron", APRON_DEFAULTS)
    bw = border_of(o.get("hem") if isinstance(o.get("hem"), str) and o.get("hem") in BORDER else word)
    thr = c.color(o.get("thread") or o.get("trim"), c.palette.get("trim", "#c8923a"))
    mat = c.use(name + "_" + bw, BORDER[bw], tint=hexc(color, 1.25), sway=.8, dirt=.4, has_cord=1, cord_tint=hexc(thr, 1.0))
    out = []
    for r in sel:
        out.append([V(p) + V((p.x, p.y - cyz, 0)).normalized() * off for p in r])
    b.grid(out[::-1], b.metric(out[::-1]), w, mat)
    return mat

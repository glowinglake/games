"""Shared geometry helpers of the head slots (hair, beard, face paint).  Not a slot: no styles are registered here.

All points are Blender axes (+X wearer's left, -Y front, +Z up).  The head is measured with rays from the skull centre `sk(c)`.

  sk(c)                          skull centre
  ray_out(c, th, ph)             distance skull centre -> head surface in azimuth th (0 = front, +th = left) and elevation ph
  hit_front(c, x, z) / hit_back  y of the first body surface seen from the front / back at (x, z) (None when nothing is there)
  hang_w(c)                      weight function for things that hang from the head down the back or chest (head -> neck -> chest -> spine)
  lock(c, mat, path, rad, ...)   flattened tube along a path (hair lock, braid, ponytail), strands run along the path (UV v)
  blob(c, mat, base, axis, prof) surface of revolution (knots, buns)
  color(c, v, default)           hex / palette key / colour word (gold, silver, jade ...) -> '#rrggbb'
  hair_mat(c, o, kind)           registers the strand material of a hair or beard, tinted by o.color (+ grey, sheen)
"""
import math
import numpy as np
from mathutils import Vector as V
from ..core import hexc, IDX, BONES
from ..geo import ss

NAMED = {"gold": "#c8923a", "bronze": "#a8743a", "silver": "#c4d2e0", "steel": "#b8c0c8", "jade": "#6fb08a", "white": "#eeeeea", "black": "#1a1816", "red": "#b32030",
         "crimson": "#9a1822", "scarlet": "#c4241c", "blue": "#2a50a0", "teal": "#1f7a8c", "green": "#2f7a4a", "purple": "#5a2a7a", "pink": "#e87a9c", "yellow": "#d9b72a",
         "brown": "#5a3a24", "grey": "#8a8d90", "gray": "#8a8d90", "pearl": "#e8e4dc", "ivory": "#e8dcc0", "peach": "#f0a0a0", "bone": "#d8ccb0"}


def color(c, v, default="#1a1512"):
    """hex, palette key (main accent metal trim) or colour word -> '#rrggbb'."""
    if v is None or v is False or v == "": return default
    if isinstance(v, (list, tuple)): return "#%02x%02x%02x" % tuple(int(max(0, min(1, x)) * 255) for x in v[:3])
    v = str(v)
    if v.startswith("#"): return v
    if v in c.palette: return c.palette[v]
    return NAMED.get(v, default)


def mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def hair_mat(c, o, kind="straight", name="hair_main", base="#1a1512", k=1.15, key="color"):
    """Strand material.  kind: straight | wavy | white | braid | curly | beard | beard_curly.  o.<key> hex tint, o.grey 0..1 mixes toward grey, o.sheen tints a little."""
    col = hexc(color(c, o.get(key), base))
    grey = o.get("grey", o.get("grey_temples", 0)) or 0
    if isinstance(grey, (int, float)) and grey > 0: col = mix(col, [.62, .62, .6], min(float(grey), 1) * .8)
    sh = o.get("sheen")
    if sh: col = mix(col, hexc(color(c, sh)), .22)
    luma = .3 * col[0] + .59 * col[1] + .11 * col[2]
    preset = {"straight": "hair_straight", "wavy": "hair_wavy", "white": "hair_coarse_white", "braid": "hair_braided", "curly": "beard_curly",
              "beard": "beard_straight", "beard_curly": "beard_curly"}[kind]
    if kind in ("straight", "wavy", "beard", "braid") and luma > .62: preset = "hair_coarse_white" if kind != "braid" else preset
    tint = [x * k for x in col] if luma < .62 else [x * 1.0 for x in col]
    uvm = {"straight": 1.0, "wavy": 1.0, "white": 1.0, "braid": 1.0, "curly": 1.0, "beard": 1.0, "beard_curly": 1.0}[kind]
    return c.use(name, preset, tint=tint, uv_mul=uvm)


def sk(c):
    return V((c.head_c[0], c.head_c[1], c.eye_z + .015))


def ray_out(c, th, ph, far=.5, origin=None, default=.1):
    d = V((math.sin(th) * math.cos(ph), -math.cos(th) * math.cos(ph), math.sin(ph)))
    o = origin if origin is not None else sk(c)
    h = c.T_head.ray_cast(o, d, far)
    return (h[0] - o).length if h[0] else default


def sph(c, th, ph, r, origin=None):
    o = origin if origin is not None else sk(c)
    return o + V((math.sin(th) * math.cos(ph), -math.cos(th) * math.cos(ph), math.sin(ph))) * r


def hit_front(c, x, z, tree=None):
    h = (tree or c.T_all).ray_cast(V((x, -.7, z)), V((0, 1, 0)), 1.4)
    return h[0].y if h[0] else None


def hit_back(c, x, z, tree=None):
    h = (tree or c.T_all).ray_cast(V((x, .7, z)), V((0, -1, 0)), 1.4)
    return h[0].y if h[0] else None


def head_w(c):
    return lambda p, *_: c.one("head")


def hang_w(c):
    zh = c.P["head"].z; zn = c.P["neck"].z; zc = c.P["chest"].z; zs = c.P["spine2"].z; zp = c.P["spine1"].z
    nb = len(BONES)
    def w(p, *_):
        z = p[2]; r = np.zeros(nb)
        def two(a, b, t): r[IDX[a]] = 1 - t; r[IDX[b]] = t
        if z >= zh: r[IDX["head"]] = 1
        elif z >= zn: two("head", "neck", (zh - z) / max(zh - zn, 1e-4))
        elif z >= zc: two("neck", "chest", (zn - z) / max(zn - zc, 1e-4))
        elif z >= zs: two("chest", "spine2", (zc - z) / max(zc - zs, 1e-4))
        elif z >= zp: two("spine2", "spine1", (zs - z) / max(zs - zp, 1e-4))
        else: r[IDX["spine1"]] = 1
        return r
    return w


def hair_w_below(c, z_free=None):
    """Head weights above the neck joint, then hang_w."""
    return hang_w(c)


def frames(path, side=None):
    """Parallel-transport frames along a path -> list of (tangent, n, bnormal)."""
    P = [V(p) for p in path]; n = len(P); out = []
    side = V(side) if side is not None else V((1, 0, 0))
    prev = None
    for i in range(n):
        a = P[max(i - 1, 0)]; b = P[min(i + 1, n - 1)]
        t = (b - a)
        t = t.normalized() if t.length > 1e-7 else V((0, 0, -1))
        s = side - t * side.dot(t)
        if s.length < 1e-4: s = t.orthogonal()
        s = s.normalized(); nrm = t.cross(s).normalized()
        out.append((t, s, nrm))
    return out


def lock(c, mat, path, rad, flat=.45, weight=None, seg=6, side=(1, 0, 0), uvs=1.0, twist=None, ref_in=None):
    """Flattened tube along `path` (list of points).  rad: number or list per point (width = rad along `side`, thickness = rad*flat).
    twist: optional per point radius multiplier (braids).  Strands run along the path (UV v)."""
    P = [V(p) for p in path]; n = len(P); fr = frames(P, side)
    rows = []
    for i in range(n):
        r = rad[i] if hasattr(rad, "__len__") else rad
        if twist is not None: r *= twist[i]
        t, s, nm = fr[i]
        rows.append([P[i] + (s * math.cos(q) * r + nm * math.sin(q) * r * flat) for q in np.linspace(0, 2 * math.pi, seg + 1)])
    L = np.concatenate([[0], np.cumsum([(P[i + 1] - P[i]).length for i in range(n - 1)])])
    rr = float(np.mean(rad)) if hasattr(rad, "__len__") else rad
    uv = [[(j / seg * 2 * math.pi * max(rr, .006) * uvs, L[i] * uvs) for j in range(seg + 1)] for i in range(n)]
    cen = np.array([tuple(p) for p in P])
    c.b.grid(rows, uv, weight or head_w(c), mat, ref=lambda p: V(cen[np.argmin(np.linalg.norm(cen - np.array(tuple(p)), axis=1))]))


def blob(c, mat, base, axis, prof, weight=None, seg=20, xdir=(1, 0, 0), sx=1.0):
    """Surface of revolution; prof = [(radius, height)] from base to tip."""
    c.b.lathe(prof, base, axis, V(xdir), mat, weight or head_w(c), seg, sx)


def tube_sheet(c, mat, rows_pts, weight, ref, closed_back=True, uv_scale=1.0):
    """A grid of points [rows][cols] (rows = along the hair, cols = across) rendered as a double layer (outer face and a slightly smaller inner face)."""
    rows = rows_pts
    L = [0.0]
    for i in range(1, len(rows)):
        L.append(L[-1] + (V(rows[i][len(rows[i]) // 2]) - V(rows[i - 1][len(rows[i]) // 2])).length)
    ncol = len(rows[0])
    uv = []
    for i, r in enumerate(rows):
        u = np.concatenate([[0], np.cumsum([(V(r[j + 1]) - V(r[j])).length for j in range(ncol - 1)])])
        uv.append([(u[j] * uv_scale, L[i] * uv_scale) for j in range(ncol)])
    c.b.grid(rows, uv, weight, mat, ref=ref)


def pin(c, a, b, rad=.0028, mat=None, bead=True):
    mat = mat or c.use("hair_pin", "trim")
    c.b.tube([a, b], [rad, rad * .8], mat, head_w(c), 6)
    if bead:
        d = (V(b) - V(a)).normalized()
        c.b.lathe([(.0005, -.004), (rad * 2.2, 0), (rad * 1.4, .005), (.0005, .009)], V(b), d, d.orthogonal(), mat, head_w(c), 8)


def flower(c, center, normal, r=.012, col="#e87a9c", petals=5):
    """Small flower: petals as flattened blobs around a centre bead."""
    mat = c.use("hair_flower", "satin", tint=col); heart = c.use("hair_flower_c", "trim")
    n = V(normal).normalized(); u = n.orthogonal().normalized(); v = n.cross(u)
    for k in range(petals):
        a = 2 * math.pi * k / petals; d = u * math.cos(a) + v * math.sin(a)
        c.b.lathe([(.0004, 0), (r * .38, r * .45), (r * .3, r * .9), (.0004, r * 1.1)], V(center) + n * .002 + d * r * .6, d, n, mat, head_w(c), 8, .45)
    c.b.lathe([(.0004, 0), (r * .3, r * .06), (r * .2, r * .3), (.0004, r * .34)], V(center) + n * .004, n, u, heart, head_w(c), 8)


def parse_len(c, v, default_z):
    """Hair length: metres below the nape if > 1.5 is not meaningful; accepts words and 0..1 fractions.  Returns the z of the lowest hair point."""
    words = {"nape": 1.50, "ear": 1.55, "chin": 1.55, "shoulder": 1.43, "shoulders": 1.43, "chest": 1.32, "mid_chest": 1.25, "mid_back": 1.22, "back": 1.20, "waist": 1.0, "hip": .90, "knee": .6}
    if v is None: return default_z
    if isinstance(v, str):
        if v in words: return c.Z(words[v])
        try: v = float(v)
        except ValueError: return default_z
    v = float(v)
    if v > 1.5: return default_z
    return c.Z(1.52 - .64 * max(0.0, min(v, 1.1)))

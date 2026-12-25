"""Procedural rigged Han Dynasty warhorse factory for Banners of Han (v2: smooth organic anatomy & curved barding).

Run via:
  tools/slot.sh blender --background --factory-startup --python tools/blend/horse_factory.py -- [--preview <png>]

Exports:
  next/game/assets/mounts/warhorse.bin
  next/game/assets/mounts/warhorse.json

Coordinate convention:
  Blender X = right, Y = back (-Y is forward, maps to Godot +Z), Z = up (maps to Godot +Y).
  At yaw = 0 in Godot, the warhorse faces +Z, matching Fighter.
"""
import argparse
import math
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "factory"))

import bpy
from mathutils import Vector, Matrix
import export as EXP

OUT_PATH = os.path.join(ROOT, "next", "game", "assets", "mounts", "warhorse")

BONES = [
    ("root",   "",       (0.0,  0.00, 0.00)),
    ("pelvis", "root",   (0.0,  0.46, 1.24)),
    ("spine",  "pelvis", (0.0,  0.02, 1.28)),
    ("chest",  "spine",  (0.0, -0.44, 1.26)),
    ("neck",   "chest",  (0.0, -0.68, 1.42)),
    ("head",   "neck",   (0.0, -0.94, 1.88)),
    ("jaw",    "head",   (0.0, -1.04, 1.76)),
    ("tail_0", "pelvis", (0.0,  0.80, 1.32)),
    ("tail_1", "tail_0", (0.0,  1.06, 0.94)),
    ("fl_u",   "chest",  ( 0.21, -0.52, 1.16)),
    ("fl_l",   "fl_u",   ( 0.20, -0.50, 0.56)),
    ("fl_h",   "fl_l",   ( 0.20, -0.52, 0.14)),
    ("fr_u",   "chest",  (-0.21, -0.52, 1.16)),
    ("fr_l",   "fr_u",   (-0.20, -0.50, 0.56)),
    ("fr_h",   "fr_l",   (-0.20, -0.52, 0.14)),
    ("bl_u",   "pelvis", ( 0.22,  0.54, 1.18)),
    ("bl_l",   "bl_u",   ( 0.21,  0.64, 0.56)),
    ("bl_h",   "bl_l",   ( 0.21,  0.58, 0.14)),
    ("br_u",   "pelvis", (-0.22,  0.54, 1.18)),
    ("br_l",   "br_u",   (-0.21,  0.64, 0.56)),
    ("br_h",   "br_l",   (-0.21,  0.58, 0.14)),
]
BID = {b[0]: i for i, b in enumerate(BONES)}

MATS = ["coat", "mane", "hoof", "leather", "barding", "cloth", "metal", "eye"]
MID = {m: i for i, m in enumerate(MATS)}

MAT_DESC = {
    "coat": {
        "shader": "char", "col": "char/tex/rough_linen_Diffuse.jpg", "nrm": "char/tex/brown_leather_nor_gl.jpg",
        "orm": "char/tex/brown_leather_arm.jpg", "uv_scale": [3.5, 3.5], "gray": 0.95, "tint": [1.0, 0.34, 0.20],
        "metal_mul": 0.0, "rough_mul": 0.48, "nrm_depth": 0.16, "dirt": 0.10,
    },
    "mane": {
        "shader": "char", "col": "char/tex/rough_linen_Diffuse.jpg", "nrm": "char/tex/rough_linen_nor_gl.jpg",
        "orm": "char/tex/rough_linen_arm.jpg", "uv_scale": [10.0, 4.0], "gray": 0.95, "tint": [0.10, 0.06, 0.05],
        "metal_mul": 0.0, "rough_mul": 0.68, "nrm_depth": 0.65, "dirt": 0.06,
    },
    "hoof": {
        "shader": "char", "col": "char/tex/steel_col.png", "nrm": "char/tex/steel_nrm.png",
        "orm": "char/tex/steel_orm.png", "uv_scale": [3.0, 3.0], "gray": 0.9, "tint": [0.12, 0.11, 0.10],
        "metal_mul": 0.06, "rough_mul": 0.44, "nrm_depth": 0.30, "dirt": 0.35,
    },
    "leather": {
        "shader": "char", "col": "char/tex/brown_leather_Diffuse.jpg", "nrm": "char/tex/brown_leather_nor_gl.jpg",
        "orm": "char/tex/brown_leather_arm.jpg", "uv_scale": [5.0, 5.0], "gray": 0.15, "tint": [0.42, 0.24, 0.13],
        "metal_mul": 0.0, "rough_mul": 0.52, "nrm_depth": 0.55, "dirt": 0.12,
    },
    "barding": {
        "shader": "char", "col": "char/tex/lamellar_col.png", "nrm": "char/tex/lamellar_nrm.png",
        "orm": "char/tex/lamellar_orm.png", "uv_scale": [4.5, 4.5], "gray": 0.82, "tint": [0.95, 0.78, 0.46],
        "metal_mul": 0.96, "rough_mul": 0.38, "nrm_depth": 0.90, "has_cord": 1.0, "cord_tint": [0.55, 0.12, 0.08], "dirt": 0.12,
    },
    "cloth": {
        "shader": "char", "col": "char/tex/quatrefoil_jacquard_fabric_Diffuse.jpg", "nrm": "char/tex/quatrefoil_jacquard_fabric_nor_gl.jpg",
        "orm": "char/tex/quatrefoil_jacquard_fabric_arm.jpg", "uv_scale": [4.5, 4.5], "gray": 0.95, "tint": [0.68, 0.12, 0.10],
        "cloth": 1.0, "metal_mul": 0.0, "rough_mul": 0.82, "nrm_depth": 0.65, "dirt": 0.10,
    },
    "metal": {
        "shader": "char", "col": "char/tex/trim_col.png", "nrm": "char/tex/trim_nrm.png",
        "orm": "char/tex/trim_orm.png", "uv_scale": [6.0, 6.0], "gray": 0.75, "tint": [1.38, 1.05, 0.50],
        "metal_mul": 1.0, "rough_mul": 0.28, "nrm_depth": 0.60, "dirt": 0.06,
    },
    "eye": {
        "shader": "char", "col": "char/tex/steel_col.png", "nrm": "char/tex/steel_nrm.png",
        "orm": "char/tex/steel_orm.png", "uv_scale": [2.0, 2.0], "gray": 1.0, "tint": [0.03, 0.025, 0.025],
        "metal_mul": 0.15, "rough_mul": 0.10, "nrm_depth": 0.05, "dirt": 0.0,
    },
}


def catmull_rom(pts, samples_per_seg=3):
    """Smoothly subdivide a list of Vectors using Catmull-Rom interpolation."""
    if len(pts) < 3 or samples_per_seg <= 1:
        return list(pts)
    ext = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            v = 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)
            out.append(v)
    out.append(pts[-1].copy())
    return out


def interp_rads(rads, samples_per_seg=3):
    """Linearly/smoothly interpolate radius list matching catmull_rom."""
    n = len(rads)
    if n < 3 or samples_per_seg <= 1:
        return list(rads)
    pairs = [r if isinstance(r, tuple) else (r, r) for r in rads]
    out = []
    for i in range(n - 1):
        a0, a1 = pairs[i]
        b0, b1 = pairs[i + 1]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            u = t * t * (3.0 - 2.0 * t)
            out.append((a0 + (b0 - a0) * u, a1 + (b1 - a1) * u))
    out.append(pairs[-1])
    return out


class HorseBuilder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.uvs = []
        self.ws = []
        self.WS = self.ws
        self.aux = []
        self.AUX = self.aux
        self.nb = len(BONES)

    def _wdict(self, wd):
        arr = [0.0] * self.nb
        tot = 0.0
        for k, v in wd.items():
            if v > 0:
                arr[BID[k]] += v
                tot += v
        if tot <= 1e-8:
            arr[BID["spine"]] = 1.0
        else:
            for i in range(self.nb):
                arr[i] /= tot
        return arr

    def add_loft(self, rings, mat, wfunc, closed_u=False, closed_v=False, cap_start=True, cap_end=True, uv_scale=(1.0, 1.0)):
        nr = len(rings)
        ns = len(rings[0])
        mi = MID[mat]
        base = len(self.verts)
        vlen = [0.0]
        for i in range(1, nr):
            c0 = sum(rings[i - 1], Vector()) / ns
            c1 = sum(rings[i], Vector()) / ns
            vlen.append(vlen[-1] + (c1 - c0).length)
        for i, ring in enumerate(rings):
            for j, p in enumerate(ring):
                self.verts.append(p.copy())
                self.ws.append(self._wdict(wfunc(i, j, p, i / max(1, nr - 1))))
                self.aux.append(0.0)
        ns_lim = ns if closed_u else ns - 1
        for i in range(nr - (0 if closed_v else 1)):
            i2 = (i + 1) % nr
            v0 = vlen[i] * uv_scale[1]
            v1 = (vlen[-1] + 0.1 if i2 == 0 else vlen[i2]) * uv_scale[1]
            for j in range(ns_lim):
                j2 = (j + 1) % ns
                a = base + i * ns + j
                b = base + i * ns + j2
                c = base + i2 * ns + j2
                d = base + i2 * ns + j
                u0 = (j / max(1, ns_lim)) * uv_scale[0]
                u1 = ((j + 1) / max(1, ns_lim)) * uv_scale[0]
                self.faces.append(((a, b, c, d), mi))
                self.uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        if closed_u and not closed_v and cap_start:
            cpos = sum(rings[0], Vector()) / ns
            ci = len(self.verts)
            self.verts.append(cpos)
            self.ws.append(self._wdict(wfunc(0, 0, cpos, 0.0)))
            self.aux.append(0.0)
            for j in range(ns):
                j2 = (j + 1) % ns
                self.faces.append(((ci, base + j2, base + j), mi))
                self.uvs.append([(0.5, 0.5), (1.0, 0.0), (0.0, 0.0)])
        if closed_u and not closed_v and cap_end:
            cpos = sum(rings[-1], Vector()) / ns
            ci = len(self.verts)
            self.verts.append(cpos)
            self.ws.append(self._wdict(wfunc(nr - 1, 0, cpos, 1.0)))
            self.aux.append(0.0)
            off = base + (nr - 1) * ns
            for j in range(ns):
                j2 = (j + 1) % ns
                self.faces.append(((ci, off + j, off + j2), mi))
                self.uvs.append([(0.5, 0.5), (0.0, 0.0), (1.0, 0.0)])

    def tube(self, pts, rads, mat, wfunc, seg=18, smooth=2, cap_start=True, cap_end=True, uv_scale=(1.0, 1.0), cross_fn=None):
        spts = catmull_rom(pts, smooth) if smooth > 1 else pts
        srads = interp_rads(rads, smooth) if smooth > 1 else [r if isinstance(r, tuple) else (r, r) for r in rads]
        rings = []
        n = len(spts)
        prev_up = None
        for i, p in enumerate(spts):
            t = ((spts[1] - spts[0]) if i == 0 else (spts[-1] - spts[-2]) if i == n - 1 else (spts[i + 1] - spts[i - 1])).normalized()
            ref = Vector((1, 0, 0)) if abs(t.x) < 0.85 else Vector((0, 0, 1))
            side = (ref - t * ref.dot(t)).normalized()
            up = side.cross(t).normalized()
            if prev_up is not None and up.dot(prev_up) < 0:
                up = -up
                side = -side
            prev_up = up
            rx, rz = srads[i]
            ring = []
            for j in range(seg):
                a = (j / seg) * 2.0 * math.pi
                ca, sa = math.cos(a), math.sin(a)
                if cross_fn is not None:
                    ca, sa = cross_fn(ca, sa, i / max(1, n - 1))
                ring.append(p + side * (ca * rx) + up * (sa * rz))
            rings.append(ring)
        self.add_loft(rings, mat, wfunc, closed_u=True, closed_v=False, cap_start=cap_start, cap_end=cap_end, uv_scale=uv_scale)

    def sphere(self, center, rx, ry, rz, mat, wdict, seg=16, ring_n=10):
        c = Vector(center)
        rings = []
        for i in range(1, ring_n):
            phi = math.pi * i / ring_n
            sp, cp = math.sin(phi), math.cos(phi)
            rings.append([c + Vector((math.cos(2.0 * math.pi * j / seg) * sp * rx,
                                      math.sin(2.0 * math.pi * j / seg) * sp * ry,
                                      cp * rz)) for j in range(seg)])
        self.add_loft(rings, mat, lambda *_: wdict, closed_u=True, closed_v=False, cap_start=True, cap_end=True)

    def arc_shell(self, rings_outer, mat, wfunc, thick=0.024, uv_scale=(1.6, 1.6)):
        """Build a solid curved armor shell by offsetting an arc grid inward by `thick`."""
        nr = len(rings_outer)
        ns = len(rings_outer[0])
        normals = []
        for i in range(nr):
            row = []
            for j in range(ns):
                p = rings_outer[i][j]
                du = rings_outer[i][min(ns - 1, j + 1)] - rings_outer[i][max(0, j - 1)]
                dv = rings_outer[min(nr - 1, i + 1)][j] - rings_outer[max(0, i - 1)][j]
                n = du.cross(dv)
                if n.length < 1e-6:
                    n = Vector((p.x, p.y, 0.0))
                row.append(n.normalized())
            normals.append(row)
        # Ensure normals point away from spine center (0, p.y, 1.25)
        for i in range(nr):
            for j in range(ns):
                p = rings_outer[i][j]
                out_dir = (p - Vector((0.0, 0.0 if abs(p.y) < 0.2 else (0.55 if p.y > 0 else -0.55), 1.25)))
                if normals[i][j].dot(out_dir) < 0:
                    normals[i][j] = -normals[i][j]
        inner = [[rings_outer[i][j] - normals[i][j] * thick for j in range(ns)] for i in range(nr)]
        self.add_loft(rings_outer, mat, wfunc, closed_u=False, cap_start=False, cap_end=False, uv_scale=uv_scale)
        self.add_loft(list(reversed(inner)), mat, wfunc, closed_u=False, cap_start=False, cap_end=False, uv_scale=uv_scale)
        # Stitch left/right/top/bottom edges
        self.add_loft([rings_outer[0], inner[0]], mat, wfunc, closed_u=False, cap_start=False, cap_end=False)
        self.add_loft([inner[-1], rings_outer[-1]], mat, wfunc, closed_u=False, cap_start=False, cap_end=False)


def body_weights(p):
    y = p.y
    if y < -0.25:
        k = float(np.clip((-0.25 - y) / 0.35, 0.0, 1.0))
        return {"chest": 0.45 + 0.55 * k, "spine": 0.55 - 0.55 * k}
    if y < 0.28:
        return {"spine": 0.72, "pelvis": 0.14, "chest": 0.14}
    k = float(np.clip((y - 0.28) / 0.35, 0.0, 1.0))
    return {"pelvis": 0.45 + 0.55 * k, "spine": 0.55 - 0.55 * k}


def build_warhorse():
    b = HorseBuilder()

    # 1. Muscular organic torso (with slight belly fullness & sculpted withers/croup)
    torso_pts = [
        Vector((0.0, -0.82, 1.24)),
        Vector((0.0, -0.66, 1.24)),
        Vector((0.0, -0.44, 1.26)),
        Vector((0.0, -0.16, 1.21)),
        Vector((0.0,  0.12, 1.21)),
        Vector((0.0,  0.40, 1.26)),
        Vector((0.0,  0.64, 1.27)),
        Vector((0.0,  0.84, 1.20)),
        Vector((0.0,  0.91, 1.15)),
    ]
    torso_rads = [
        (0.11, 0.13), (0.26, 0.30), (0.31, 0.36), (0.31, 0.33),
        (0.30, 0.31), (0.32, 0.34), (0.31, 0.32), (0.21, 0.23), (0.09, 0.11),
    ]
    b.tube(torso_pts, torso_rads, "coat", lambda i, j, p, t: body_weights(p), seg=24, smooth=2, uv_scale=(2.2, 1.8))

    # Muscular shoulders and haunches blending the legs cleanly into the torso
    for sgn in (-1.0, 1.0):
        b.sphere((sgn * 0.21, -0.50, 1.22), 0.16, 0.22, 0.26, "coat", {"chest": 0.65, ("fl_u" if sgn > 0 else "fr_u"): 0.35}, seg=14, ring_n=10)
        b.sphere((sgn * 0.22,  0.52, 1.22), 0.18, 0.26, 0.28, "coat", {"pelvis": 0.60, ("bl_u" if sgn > 0 else "br_u"): 0.40}, seg=14, ring_n=10)

    # 2. Arched proud neck
    neck_pts = [
        Vector((0.0, -0.50, 1.28)),
        Vector((0.0, -0.66, 1.48)),
        Vector((0.0, -0.78, 1.68)),
        Vector((0.0, -0.89, 1.84)),
        Vector((0.0, -0.97, 1.91)),
    ]
    neck_rads = [(0.24, 0.30), (0.20, 0.25), (0.16, 0.21), (0.13, 0.16), (0.105, 0.135)]
    def neck_w(i, j, p, t):
        if t < 0.32:
            return {"chest": 1.0 - t * 2.2, "neck": t * 2.2}
        if t > 0.72:
            k = (t - 0.72) / 0.28
            return {"neck": 1.0 - k * 0.7, "head": k * 0.7}
        return {"neck": 1.0}
    b.tube(neck_pts, neck_rads, "coat", neck_w, seg=20, smooth=2, uv_scale=(1.5, 1.2))

    # 3. Expressive sculpted horse head
    head_pts = [
        Vector((0.0, -0.91, 1.95)),
        Vector((0.0, -1.01, 1.90)),
        Vector((0.0, -1.13, 1.78)),
        Vector((0.0, -1.25, 1.65)),
        Vector((0.0, -1.32, 1.59)),
    ]
    head_rads = [(0.118, 0.138), (0.126, 0.145), (0.088, 0.110), (0.072, 0.086), (0.056, 0.062)]
    b.tube(head_pts, head_rads, "coat", lambda i, j, p, t: {"head": 0.9 if t < 0.7 else 0.7, "jaw": 0.1 if t < 0.7 else 0.3}, seg=18, smooth=2)
    b.sphere((0.0, -0.99, 1.81), 0.12, 0.13, 0.11, "coat", {"head": 0.65, "jaw": 0.35}, seg=14, ring_n=8)
    for sgn in (-1.0, 1.0):
        # Alert ears
        b.tube([Vector((sgn * 0.072, -0.90, 2.02)), Vector((sgn * 0.088, -0.93, 2.11)), Vector((sgn * 0.084, -0.96, 2.19))],
               [(0.030, 0.024), (0.021, 0.015), (0.006, 0.005)], "coat", lambda *_: {"head": 1.0}, seg=10, smooth=2)
        # Glossy eyes
        b.sphere((sgn * 0.106, -1.01, 1.92), 0.021, 0.025, 0.020, "eye", {"head": 1.0}, seg=10, ring_n=6)
        # Nostril flare
        b.sphere((sgn * 0.044, -1.28, 1.61), 0.018, 0.020, 0.016, "hoof", {"head": 0.8, "jaw": 0.2}, seg=8, ring_n=6)

    # 4. Rich flowing mane, forelock & sweeping tail
    for k in range(11):
        t = k / 10.0
        bp = Vector((0.0, -0.52 - t * 0.40, 1.48 + t * 0.50))
        dr = 0.065 if k % 2 == 0 else -0.055
        pts = [
            bp,
            bp + Vector((dr * 1.1, 0.08, -0.04)),
            bp + Vector((dr * 1.9, 0.17, -0.18 - 0.06 * (1 - t))),
            bp + Vector((dr * 2.1, 0.22, -0.32 - 0.06 * (1 - t))),
        ]
        b.tube(pts, [(0.044, 0.062), (0.038, 0.052), (0.025, 0.036), (0.010, 0.015)], "mane",
               lambda *_, t=t: {"neck": 1.0 - t * 0.5, "head": t * 0.5}, seg=10, smooth=2)
    b.tube([Vector((0.0, -0.94, 2.04)), Vector((0.015, -1.03, 1.98)), Vector((0.025, -1.10, 1.87))],
           [(0.036, 0.026), (0.028, 0.018), (0.009, 0.007)], "mane", lambda *_: {"head": 1.0}, seg=10, smooth=2)

    # Full flowing multi-strand tail
    for si, xo in enumerate((0.0, -0.045, 0.045)):
        sc = 1.0 if si == 0 else 0.72
        tpts = [
            Vector((xo * 0.4, 0.80, 1.32)),
            Vector((xo * 0.8, 0.99, 1.19)),
            Vector((xo * 1.2, 1.13, 0.92)),
            Vector((xo * 1.4, 1.22, 0.62)),
            Vector((xo * 1.1, 1.28, 0.34)),
        ]
        trads = [(0.068 * sc, 0.075 * sc), (0.092 * sc, 0.096 * sc), (0.108 * sc, 0.104 * sc), (0.078 * sc, 0.072 * sc), (0.020 * sc, 0.018 * sc)]
        def tail_w(i, j, p, t):
            if t < 0.35:
                return {"pelvis": 0.4, "tail_0": 0.6}
            if t < 0.7:
                return {"tail_0": 0.5, "tail_1": 0.5}
            return {"tail_1": 1.0}
        b.tube(tpts, trads, "mane", tail_w, seg=12, smooth=2)

    # 5. Four smooth muscular legs with hooves
    def make_leg(sx, is_front):
        if is_front:
            u, l, h = ("fl_u", "fl_l", "fl_h") if sx > 0 else ("fr_u", "fr_l", "fr_h")
            pts = [
                Vector((sx * 0.21, -0.52, 1.18)),
                Vector((sx * 0.21, -0.52, 0.90)),
                Vector((sx * 0.20, -0.50, 0.58)),
                Vector((sx * 0.20, -0.50, 0.32)),
                Vector((sx * 0.20, -0.51, 0.18)),
                Vector((sx * 0.20, -0.55, 0.09)),
            ]
            rads = [0.125, 0.096, 0.070, 0.049, 0.054, 0.046]
            parent_b = "chest"
        else:
            u, l, h = ("bl_u", "bl_l", "bl_h") if sx > 0 else ("br_u", "br_l", "br_h")
            pts = [
                Vector((sx * 0.22, 0.50, 1.20)),
                Vector((sx * 0.23, 0.52, 0.90)),
                Vector((sx * 0.21, 0.68, 0.60)),
                Vector((sx * 0.21, 0.63, 0.32)),
                Vector((sx * 0.21, 0.60, 0.18)),
                Vector((sx * 0.21, 0.56, 0.09)),
            ]
            rads = [0.165, 0.122, 0.074, 0.051, 0.054, 0.046]
            parent_b = "pelvis"

        def leg_w(i, j, p, t):
            if t < 0.18:
                return {parent_b: 0.4, u: 0.6}
            if t < 0.42:
                return {u: 1.0}
            if t < 0.58:
                return {u: 0.5, l: 0.5}
            if t < 0.78:
                return {l: 1.0}
            return {l: 0.4, h: 0.6}
        b.tube(pts, rads, "coat", leg_w, seg=16, smooth=2)
        fp = pts[4]
        b.tube([fp + Vector((0, 0.02, 0.02)), fp + Vector((0, 0.055, -0.055))], [(0.050, 0.038), (0.032, 0.024)], "mane", lambda *_: {h: 1.0}, seg=10, smooth=2)
        hp = pts[5]
        b.tube([Vector((hp.x, hp.y, 0.10)), Vector((hp.x, hp.y - 0.015, 0.050)), Vector((hp.x, hp.y - 0.028, 0.002))],
               [(0.054, 0.056), (0.064, 0.068), (0.072, 0.076)], "hoof", lambda *_: {h: 1.0}, seg=14, smooth=2)

    make_leg( 1.0, True)
    make_leg(-1.0, True)
    make_leg( 1.0, False)
    make_leg(-1.0, False)

    # 6. Curved Han Dynasty Warhorse Barding & Sculpted Tack
    # Chamfron forehead plate + central gold ridge
    b.tube([Vector((0.0, -0.96, 1.99)), Vector((0.0, -1.07, 1.89)), Vector((0.0, -1.17, 1.74))],
           [(0.095, 0.045), (0.090, 0.046), (0.060, 0.034)], "barding", lambda *_: {"head": 1.0}, seg=14, smooth=2)
    b.tube([Vector((0.0, -0.98, 2.02)), Vector((0.0, -1.09, 1.92)), Vector((0.0, -1.19, 1.77))],
           [(0.016, 0.022), (0.018, 0.024), (0.012, 0.016)], "metal", lambda *_: {"head": 1.0}, seg=10, smooth=2)

    # Curved bridle cheek straps, browband, noseband, bit, and smooth reins
    for sgn in (-1.0, 1.0):
        b.tube([Vector((sgn * 0.088, -0.95, 1.98)), Vector((sgn * 0.098, -1.10, 1.80)), Vector((sgn * 0.080, -1.24, 1.63))],
               [0.013, 0.013, 0.013], "leather", lambda *_: {"head": 1.0}, seg=8, smooth=2)
        b.sphere((sgn * 0.082, -1.24, 1.63), 0.028, 0.028, 0.028, "metal", {"head": 1.0}, seg=10, ring_n=6)
        b.tube([Vector((sgn * 0.082, -1.24, 1.63)), Vector((sgn * 0.165, -0.95, 1.50)), Vector((sgn * 0.215, -0.60, 1.48)), Vector((sgn * 0.130, -0.22, 1.57))],
               [0.012, 0.012, 0.012, 0.012], "leather", lambda i, j, p, t: {"head": 1.0 - t, "chest": t}, seg=8, smooth=2)
    b.tube([Vector((-0.09, -1.23, 1.63)), Vector((0.09, -1.23, 1.63))], [0.014, 0.014], "metal", lambda *_: {"head": 1.0}, seg=8, smooth=1)
    # Noseband flush around snout
    b.tube([Vector((0.0, -1.19, 1.71)), Vector((0.0, -1.21, 1.68))], [(0.082, 0.098), (0.082, 0.098)], "leather", lambda *_: {"head": 1.0}, seg=16, smooth=1, cap_start=False, cap_end=False)

    # Curved chest lamellar barding (peytral) hugging the muscular chest
    chest_rings = []
    for zoff, rr in ((0.0, 0.34), (-0.12, 0.35), (-0.24, 0.33)):
        row = []
        for j in range(17):
            ang = math.pi * (0.08 + 0.84 * (j / 16.0))
            row.append(Vector((math.cos(ang) * rr * 0.98, -0.50 - math.sin(ang) * 0.35, 1.32 + zoff)))
        chest_rings.append(row)
    b.arc_shell(chest_rings, "barding", lambda *_: {"chest": 1.0}, thick=0.025)
    # Gold pectoral collar trim & medallion
    b.tube([Vector((math.cos(math.pi * (0.08 + 0.84 * j / 14.0)) * 0.345, -0.50 - math.sin(math.pi * (0.08 + 0.84 * j / 14.0)) * 0.362, 1.33)) for j in range(15)],
           [0.019] * 15, "metal", lambda *_: {"chest": 1.0}, seg=8, smooth=1)
    b.tube([Vector((math.cos(math.pi * (0.08 + 0.84 * j / 14.0)) * 0.335, -0.50 - math.sin(math.pi * (0.08 + 0.84 * j / 14.0)) * 0.342, 1.08)) for j in range(15)],
           [0.016] * 15, "metal", lambda *_: {"chest": 1.0}, seg=8, smooth=1)
    b.sphere((0.0, -0.86, 1.24), 0.052, 0.026, 0.052, "metal", {"chest": 1.0}, seg=12, ring_n=8)

    # Curved crupper flank armor wrapping cleanly over hindquarters
    crup_rings = []
    for zoff, rr in ((0.0, 0.345), (-0.13, 0.352), (-0.26, 0.338)):
        row = []
        for j in range(17):
            ang = math.pi * (0.12 + 0.76 * (j / 16.0))
            row.append(Vector((math.cos(ang) * rr * 0.99, 0.56 + math.sin(ang) * 0.35, 1.31 + zoff)))
        crup_rings.append(row)
    b.arc_shell(crup_rings, "barding", lambda *_: {"pelvis": 1.0}, thick=0.022)
    b.tube([Vector((math.cos(math.pi * (0.12 + 0.76 * j / 14.0)) * 0.355, 0.56 + math.sin(math.pi * (0.12 + 0.76 * j / 14.0)) * 0.362, 1.32)) for j in range(15)],
           [0.017] * 15, "metal", lambda *_: {"pelvis": 1.0}, seg=8, smooth=1)

    # Smooth draped embroidered saddlecloth blanket
    cloth_rings = []
    for yy in (-0.36, -0.18, 0.0, 0.18, 0.36):
        row = []
        for j in range(21):
            ang = math.pi * (-0.15 + 1.30 * (j / 20.0))
            x = math.cos(ang) * 0.335
            z = 1.24 + math.sin(ang) * 0.345
            if abs(x) > 0.25 and z < 1.20:
                z = max(z, 0.90)
            row.append(Vector((x, yy, z)))
        cloth_rings.append(row)
    b.arc_shell(cloth_rings, "cloth", lambda i, j, p, t: body_weights(p), thick=0.022, uv_scale=(2.0, 1.8))

    # Sculpted curved leather saddle seat + arched pommel & cantle + gold rim
    b.tube([Vector((0.0, -0.24, 1.56)), Vector((0.0, 0.0, 1.53)), Vector((0.0, 0.24, 1.57))],
           [(0.18, 0.065), (0.21, 0.055), (0.20, 0.068)], "leather", lambda *_: {"spine": 1.0}, seg=16, smooth=2)
    # Arched pommel (front)
    b.tube([Vector((-0.17, -0.23, 1.54)), Vector((-0.10, -0.24, 1.66)), Vector((0.0, -0.24, 1.70)), Vector((0.10, -0.24, 1.66)), Vector((0.17, -0.23, 1.54))],
           [(0.036, 0.044), (0.042, 0.050), (0.044, 0.052), (0.042, 0.050), (0.036, 0.044)], "leather", lambda *_: {"spine": 0.75, "chest": 0.25}, seg=12, smooth=2)
    b.tube([Vector((-0.12, -0.24, 1.65)), Vector((0.0, -0.24, 1.72)), Vector((0.12, -0.24, 1.65))],
           [0.018, 0.022, 0.018], "metal", lambda *_: {"spine": 0.75, "chest": 0.25}, seg=10, smooth=2)
    # Arched cantle (rear backrest)
    b.tube([Vector((-0.19, 0.24, 1.54)), Vector((-0.12, 0.26, 1.68)), Vector((0.0, 0.27, 1.74)), Vector((0.12, 0.26, 1.68)), Vector((0.19, 0.24, 1.54))],
           [(0.038, 0.046), (0.044, 0.054), (0.046, 0.056), (0.044, 0.054), (0.038, 0.046)], "leather", lambda *_: {"spine": 0.75, "pelvis": 0.25}, seg=12, smooth=2)
    b.tube([Vector((-0.14, 0.26, 1.69)), Vector((0.0, 0.27, 1.76)), Vector((0.14, 0.26, 1.69))],
           [0.018, 0.022, 0.018], "metal", lambda *_: {"spine": 0.75, "pelvis": 0.25}, seg=10, smooth=2)

    # Smooth stirrup leather straps & rounded bronze stirrup arches
    for sgn in (-1.0, 1.0):
        b.tube([Vector((sgn * 0.25, -0.02, 1.52)), Vector((sgn * 0.34, -0.02, 1.32)), Vector((sgn * 0.345, -0.02, 1.02))],
               [(0.014, 0.026), (0.014, 0.026), (0.014, 0.026)], "leather", lambda *_: {"spine": 1.0}, seg=8, smooth=2)
        b.tube([Vector((sgn * 0.345, -0.02, 1.06)), Vector((sgn * 0.345, -0.08, 0.96)), Vector((sgn * 0.345, 0.0, 0.93)), Vector((sgn * 0.345, 0.08, 0.96)), Vector((sgn * 0.345, -0.02, 1.06))],
               [0.016, 0.016, 0.022, 0.016, 0.016], "metal", lambda *_: {"spine": 1.0}, seg=8, smooth=2)

    # Girth strap hugging barrel
    b.tube([Vector((0.0, -0.04, 1.21)), Vector((0.0, 0.0, 1.21))], [(0.328, 0.348), (0.328, 0.348)], "leather", lambda *_: {"spine": 1.0}, seg=24, smooth=1, cap_start=False, cap_end=False)
    return b


def to_blender_obj(b):
    mesh = bpy.data.meshes.new("Warhorse")
    mesh.from_pydata([tuple(v) for v in b.verts], [], [f[0] for f in b.faces])
    for mname in MATS:
        mat = bpy.data.materials.new(mname)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf and mname in MAT_DESC:
            tc = MAT_DESC[mname].get("tint", [0.7, 0.7, 0.7])
            bsdf.inputs["Base Color"].default_value = (min(1.0, tc[0]), min(1.0, tc[1]), min(1.0, tc[2]), 1.0)
            bsdf.inputs["Metallic"].default_value = float(MAT_DESC[mname].get("metal_mul", 0.0))
            bsdf.inputs["Roughness"].default_value = float(MAT_DESC[mname].get("rough_mul", 0.6))
        mesh.materials.append(mat)
    for poly, (_, mi) in zip(mesh.polygons, b.faces):
        poly.material_index = mi
        poly.use_smooth = True
    uv_a = mesh.uv_layers.new(name="a")
    uv_b = mesh.uv_layers.new(name="b")
    for poly, uv_list in zip(mesh.polygons, b.uvs):
        for li, (u, v) in zip(poly.loop_indices, uv_list):
            uv_a.data[li].uv = (u, v)
            uv_b.data[li].uv = (u, v)
    mesh.update()
    ob = bpy.data.objects.new("Warhorse", mesh)
    bpy.context.collection.objects.link(ob)
    return ob


def bone_header():
    out = []
    for name, parent, pos in BONES:
        out.append({"name": name, "parent": BID[parent] if parent else -1, "basis": [1, 0, 0, 0, 1, 0, 0, 0, 1],
                    "pos": [round(float(pos[0]), 4), round(float(pos[2]), 4), round(float(-pos[1]), 4)]})
    return out


def render_preview(ob, out_png):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "CYCLES"
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 24
        sc.cycles.device = "CPU"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    world = bpy.data.worlds.new("PrevWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.16, 0.14, 1.0)
        bg.inputs["Strength"].default_value = 1.2
    sc.world = world
    for loc, e, col in [((-3, -4, 4), 4.2, (1.0, 0.92, 0.80)), ((3.5, 3, 2.5), 2.2, (0.75, 0.85, 1.0))]:
        ld = bpy.data.lights.new("L", "SUN")
        ld.energy = e
        ld.color = col
        lo = bpy.data.objects.new("L", ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, -0.1, 1.1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(lo)
    cd = bpy.data.cameras.new("Cam")
    cd.lens = 38
    co = bpy.data.objects.new("Cam", cd)
    co.location = Vector((3.9, -2.7, 1.85))
    co.rotation_euler = (Vector((0.0, -0.10, 1.12)) - co.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(co)
    sc.camera = co
    ob.hide_render = False
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", out_png)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default="")
    args = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b = build_warhorse()
    ob = to_blender_obj(b)
    EXP.bake_ao(ob, samples=24, distance=0.45)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    header = {"bones": bone_header(), "materials": MAT_DESC, "saddle": [0.0, 1.56, 0.0], "withers": [0.0, 1.58, 0.44]}
    EXP.write_mesh(ob, OUT_PATH, builder=b, header=header, uv_set=lambda _: 2, crowd=False, skinned=True)
    if args.preview:
        render_preview(ob, args.preview)


if __name__ == "__main__":
    main()

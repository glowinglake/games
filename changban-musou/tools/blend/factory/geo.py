"""Geometry builder shared by the hero factory and the weapon factory.  Runs inside Blender (bpy, mathutils, numpy).

Everything here works in BLENDER axes: +X is the wearer's left, -Y is front, +Z is up.  export.py converts to Godot axes (x, z, -y).

A `Builder` collects triangles, quads, UVs, material slots and per-vertex bone weights.

  b = Builder(nbones)                       # nbones = 0 for static meshes (weapons)
  b.grid(rows, uv, weight, "steel")         # [rows][cols] points -> quads
  b.tube(path, radius, "trim", weight)      # round tube along a polyline
  b.lathe(profile, centre, axis, xdir, "trim", weight)   # surface of revolution from (radius, height) pairs
  b.push_faces(...)                         # raw faces

`weight` is a function  f(point, row, col) -> numpy vector of length nbones  (or None for static meshes).
UV1 is the 'unique' map (face, skin, hair cards). UV2 is metric: metres * uv_scale in the material (tiling textures).
Winding: grid() makes the normal point AWAY from `ref` (a point or a function of the point), so pass ref=...
for every closed or nearly closed surface.
"""
import math
import numpy as np
from mathutils import Vector as V


def ss(a, b, x):
    """smoothstep"""
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def smooth2(a, k, wrap=True):
    """Blur a 2D array of radii: wraps in columns when wrap=True (a ring)."""
    for _ in range(k):
        a = (a * 2 + (np.roll(a, 1, 1) + np.roll(a, -1, 1) if wrap else np.pad(a, ((0, 0), (1, 1)), "edge")[:, :-2] + np.pad(a, ((0, 0), (1, 1)), "edge")[:, 2:])) / 4
        q = np.pad(a, ((1, 1), (0, 0)), "edge")
        a = (a * 2 + q[:-2] + q[2:]) / 4
    return a


def ray(tree, c, th, z, default):
    """Distance from the vertical axis through c=(x,y) to the surface in direction th (0 = front), at height z."""
    d = V((math.sin(th), -math.cos(th), 0))
    o = V((c[0], c[1], z)) + d * .6
    h = tree.ray_cast(o, -d, .6)
    return (V((h[0].x - c[0], h[0].y - c[1], 0))).length if h[0] else default


class Builder:
    def __init__(self, nbones=0):
        self.nb = nbones
        self.VS = []; self.FS = []; self.WS = []; self.UV1 = []; self.UV2 = []; self.MT = []; self.MATS = []
        self.AUX = []          # optional per-vertex extra scalar (0..1), exported in the color blue channel

    def clear(self):
        for q in (self.VS, self.FS, self.WS, self.UV1, self.UV2, self.MT, self.MATS, self.AUX): q.clear()

    def mat(self, n):
        if n not in self.MATS: self.MATS.append(n)
        return self.MATS.index(n)

    def _w(self, weight, p, i, j):
        if self.nb == 0 or weight is None: return None
        return weight(p, i, j)

    # ---- primitives -------------------------------------------------------------------------------------
    def push_faces(self, vs, fs, ws, fuv, fuv2, m, aux=0.0):
        """Raw faces. vs: points, fs: index lists, ws: per-vertex weights (or None), fuv/fuv2: per face lists of (u,v)."""
        o = len(self.VS)
        self.VS.extend(tuple(p) for p in vs)
        if self.nb:
            self.WS.extend(ws)
        self.FS.extend([[o + i for i in f] for f in fs])
        self.MT.extend([self.mat(m)] * len(fs))
        self.UV1.extend(fuv); self.UV2.extend(fuv2)
        self.AUX.extend([aux] * len(vs))

    def grid(self, Pt, uv, weight, m, flip=False, ref=None, uv1=None, aux=0.0):
        """Pt: [rows][cols] points, uv: [rows][cols] (u,v) metric UVs (UV2). uv1: optional unique UVs (default = uv)."""
        nv, nu = len(Pt), len(Pt[0])
        vs = [p for r in Pt for p in r]
        if ref is not None:
            s = 0.
            for a in range(0, nv - 1):
                for b in range(0, nu - 1, 2):
                    p = V(Pt[a][b]); n_ = (V(Pt[a][b + 1]) - p).cross(V(Pt[a + 1][b]) - p)
                    s += n_.dot(p - (ref(p) if callable(ref) else V(ref)))
            flip = s < 0
        ws = [self._w(weight, p, i // nu, i % nu) for i, p in enumerate(vs)]
        fs = []
        for a in range(nv - 1):
            for b in range(nu - 1):
                q = [a * nu + b, a * nu + b + 1, (a + 1) * nu + b + 1, (a + 1) * nu + b]
                fs.append(q[::-1] if flip else q)
        o = len(self.VS)
        self.VS.extend(tuple(p) for p in vs)
        if self.nb: self.WS.extend(ws)
        self.MT.extend([self.mat(m)] * len(fs))
        self.FS.extend([[o + i for i in f] for f in fs])
        self.AUX.extend([aux] * len(vs))
        fl = [u for r in uv for u in r]
        f1 = [u for r in (uv1 if uv1 is not None else uv) for u in r]
        for f in fs:
            self.UV1.append([f1[i] for i in f]); self.UV2.append([fl[i] for i in f])

    @staticmethod
    def metric(Pt, su=1, sv=1):
        """Metric UVs for a grid: u along rows (middle row length), v along columns (middle column length), in metres."""
        P_ = np.array(Pt); nv, nu = P_.shape[:2]
        mid = P_[nv // 2]
        u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
        c = P_[:, nu // 2]
        v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        return [[(u[j] * su, v[i] * sv) for j in range(nu)] for i in range(nv)]

    def tube(self, path, rad, m, weight, seg=8, flat=(1, 1), closed=False, up=None, uvs=1., ref_cap=False):
        """Round tube along `path`. rad: number or list per point. flat=(a,b): cross-section scale in the up/binormal directions."""
        path = [V(p) for p in path]; n = len(path); rows = []
        for i, p in enumerate(path):
            a = path[(i - 1) % n] if closed or i else path[0]
            b = path[(i + 1) % n] if closed or i < n - 1 else path[-1]
            t = (b - a).normalized()
            nn = (V(up[i]) if up else V((0, 0, 1))); nn = (nn - t * nn.dot(t))
            nn = nn.normalized() if nn.length > 1e-5 else t.orthogonal().normalized()
            bb = t.cross(nn)
            r = rad[i] if hasattr(rad, "__len__") else rad
            rows.append([p + (nn * math.cos(q) * flat[0] + bb * math.sin(q) * flat[1]) * r for q in np.linspace(0, 2 * math.pi, seg + 1)])
        if closed: rows.append(rows[0])
        L = np.concatenate([[0], np.cumsum([(V(rows[i + 1][0]) - V(rows[i][0])).length for i in range(len(rows) - 1)])])
        rr = (rad if not hasattr(rad, "__len__") else np.mean(rad))
        uv = [[(L[i] * uvs, j / seg * 2 * math.pi * rr * uvs) for j in range(seg + 1)] for i in range(len(rows))]
        self.grid(rows, uv, lambda p, i, j: weight(p) if weight else None, m)

    def lathe(self, prof, c, axis, xd, m, weight, seg=24, sx=1, uvs=1.):
        """Surface of revolution. prof: list of (radius, height along axis). sx stretches the section along xd."""
        axis = V(axis).normalized(); xd = V(xd); xd = (xd - axis * xd.dot(axis)).normalized(); yd = axis.cross(xd); rows = []
        for r, h in prof:
            rows.append([V(c) + axis * h + (xd * math.cos(q) * sx + yd * math.sin(q)) * r for q in np.linspace(0, 2 * math.pi, seg + 1)])
        R = max(p[0] for p in prof)
        L = np.concatenate([[0], np.cumsum([math.dist(prof[i], prof[i + 1]) for i in range(len(prof) - 1)])])
        self.grid(rows, [[(j / seg * 2 * math.pi * R * uvs, L[i] * uvs) for j in range(seg + 1)] for i in range(len(prof))], lambda p, i, j: weight(p) if weight else None, m)

    def sweep(self, spine, sections, m, weight, up=None, uvs=1., ref=None, closed_section=True, uv_v=None):
        """General extrusion. spine: list of points; sections: per point a list of (a, b) offsets in the (normal, binormal)
        frame of the spine, or a single list used everywhere (same length).  Useful for blades, ribbons, horns."""
        spine = [V(p) for p in spine]; n = len(spine); rows = []
        for i, p in enumerate(spine):
            a = spine[max(i - 1, 0)]; b = spine[min(i + 1, n - 1)]
            t = (b - a).normalized()
            nn = V(up[i]) if up is not None and hasattr(up, "__len__") else (V(up) if up is not None else V((0, 0, 1)))
            nn = nn - t * nn.dot(t)
            nn = nn.normalized() if nn.length > 1e-5 else t.orthogonal().normalized()
            bb = t.cross(nn)
            sec = sections[i] if isinstance(sections[0][0], (list, tuple)) else sections
            rows.append([p + nn * x + bb * y for x, y in sec])
        L = np.concatenate([[0], np.cumsum([(spine[i + 1] - spine[i]).length for i in range(n - 1)])])
        uv = []
        for i, r in enumerate(rows):
            c = np.concatenate([[0], np.cumsum([(V(r[j + 1]) - V(r[j])).length for j in range(len(r) - 1)])])
            uv.append([(c[j] * uvs, L[i] * uvs) for j in range(len(r))])
        self.grid(rows, uv, lambda p, i, j: weight(p) if weight else None, m, ref=ref)

    def cap_fan(self, ring, centre, weight, m, uvs=1.0, flip=False, ref=None):
        """Closes a ring of points (list of points, not repeated) with a triangle fan to `centre`."""
        ring = [V(p) for p in ring]; centre = V(centre); n = len(ring)
        vs = [centre] + ring; fs = []
        for i in range(n):
            f = [0, 1 + i, 1 + (i + 1) % n]
            fs.append(f[::-1] if flip else f)
        if ref is not None:
            s = 0.
            for f in fs:
                a, b, c = vs[f[0]], vs[f[1]], vs[f[2]]
                s += (b - a).cross(c - a).dot(a - (ref(a) if callable(ref) else V(ref)))
            if s < 0: fs = [f[::-1] for f in fs]
        ws = [self._w(weight, p, 0, i) for i, p in enumerate(vs)]
        fuv = [[(vs[i].x * uvs, vs[i].y * uvs) for i in f] for f in fs]
        self.push_faces(vs, fs, ws, fuv, fuv, m)

    # ---- output to Blender --------------------------------------------------------------------------------
    def to_blender(self, name):
        import bpy
        m = bpy.data.meshes.new(name); m.from_pydata(self.VS, [], self.FS)
        u1 = m.uv_layers.new(name="a"); u2 = m.uv_layers.new(name="b")
        for p, a, b in zip(m.polygons, self.UV1, self.UV2):
            for l, x, y in zip(p.loop_indices, a, b): u1.data[l].uv = x; u2.data[l].uv = y
        m.polygons.foreach_set("material_index", self.MT)
        for n in self.MATS: m.materials.append(bpy.data.materials.new(n))
        ob = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(ob)
        return ob

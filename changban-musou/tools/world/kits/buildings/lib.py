"""Buildings kit: Blender helpers (run inside Blender, Z up, front of every building faces -Y = Godot +Z).
Kit = collection of bmeshes keyed by (group, trim). Groups: b base (stays after break), s superstructure, i intact roof,
r ruined roof, k rubble. Object names are  <group>_<trim>__<trim>  so every part name is unique (WorldKitMesh keys parts by name)."""
import bpy, bmesh, math, os, sys, json, random
import numpy as np
from contextlib import contextmanager
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "world"))
import wkm_export

KITDIR = os.path.join(REPO, "next", "game", "assets", "world", "kits")
TRIMDIR = os.path.join(REPO, "next", "game", "assets", "world", "trim")
PREVDIR = os.path.join(REPO, "docs", "reports", "world_previews", "buildings")

TRIM_COLOR = {
    "roof_tile": (0.30, 0.31, 0.33), "roof_tile_dark": (0.16, 0.17, 0.18), "wall_rammed": (0.50, 0.38, 0.26),
    "wall_brick": (0.42, 0.42, 0.40), "wall_plaster": (0.82, 0.78, 0.70), "stone": (0.55, 0.54, 0.50),
    "stone_dark": (0.30, 0.30, 0.29), "stone_paving": (0.48, 0.46, 0.42), "wood_dark": (0.18, 0.11, 0.07),
    "wood_red": (0.50, 0.07, 0.05), "wood_plank": (0.48, 0.34, 0.20), "wood_bark": (0.30, 0.22, 0.14),
    "wood_weathered": (0.40, 0.35, 0.30), "cloth_canvas": (0.76, 0.70, 0.56), "cloth_red": (0.62, 0.08, 0.06),
    "cloth_blue": (0.10, 0.20, 0.48), "cloth_black": (0.05, 0.05, 0.06), "iron": (0.24, 0.25, 0.27),
    "bronze": (0.48, 0.32, 0.14), "gold": (0.85, 0.62, 0.16), "rope": (0.55, 0.45, 0.30), "thatch": (0.58, 0.48, 0.24),
    "charred": (0.05, 0.045, 0.04), "leather": (0.30, 0.18, 0.10), "sail": (0.8, 0.75, 0.62), "hull": (0.35, 0.22, 0.12),
    "bamboo": (0.58, 0.62, 0.28), "lantern_paper": (0.95, 0.28, 0.08), "ember": (1.0, 0.4, 0.05),
}

def lerp(a, b, t): return a + (b - a) * t
def sstep(e0, e1, x):
    if e1 <= e0: return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)
def V(x=0.0, y=0.0, z=0.0): return Vector((x, y, z))
def G(x, y, z=0.0): return [round(x, 3), round(z, 3), round(-y, 3)]   # Blender -> Godot

def newell(pts):
    n = Vector((0, 0, 0))
    for i in range(len(pts)):
        a = pts[i]; b = pts[(i + 1) % len(pts)]
        n.x += (a.y - b.y) * (a.z + b.z); n.y += (a.z - b.z) * (a.x + b.x); n.z += (a.x - b.x) * (a.y + b.y)
    return n


class Kit:
    def __init__(self, name):
        self.name = name
        self.geo = {}
        self.M = Matrix.Identity(4)
        self.stack = []
        self.objs = {}

    # ---------- plumbing ----------
    def _bm(self, grp, trim):
        key = (grp, trim)
        if key not in self.geo:
            bm = bmesh.new()
            bm.loops.layers.uv.new("UVMap")
            bm.faces.layers.int.new("uvset")
            self.geo[key] = bm
        return self.geo[key]

    @contextmanager
    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0, rx=0.0, ry=0.0, s=1.0, sx=None, sy=None, sz=None):
        self.stack.append(self.M)
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
        m = m @ Matrix.Diagonal((sx if sx is not None else s, sy if sy is not None else s, sz if sz is not None else s, 1.0))
        self.M = self.M @ m
        try:
            yield
        finally:
            self.M = self.stack.pop()

    def face(self, grp, trim, pts, uv=None, out=None, facing=None):
        P = [self.M @ Vector(p) for p in pts]
        n = newell(P)
        if n.length < 1e-9:
            return None
        flip = False
        if out is not None:
            c = sum(P, Vector()) / len(P)
            flip = n.dot(c - self.M @ Vector(out)) < 0
        elif facing is not None:
            flip = n.dot(Vector(facing)) < 0
        bm = self._bm(grp, trim)
        vs = [bm.verts.new(p) for p in P]
        if flip:
            vs.reverse()
            if uv is not None:
                uv = list(reversed(uv))
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return None
        if uv is not None:
            ul = bm.loops.layers.uv.active
            for l, u in zip(f.loops, uv):
                l[ul].uv = u
            f[bm.faces.layers.int.get("uvset")] = 1
        return f

    # ---------- primitives (coordinates are local to the current transform) ----------
    def box(self, grp, trim, p0, p1, top=True, bottom=False, sides="fbwe", top_trim=None, taper=0.0, sink=0.0):
        x0, y0, z0 = p0; x1, y1, z1 = p1
        t = taper
        A = (x0, y0, z0); B = (x1, y0, z0); C = (x1, y1, z0); D = (x0, y1, z0)
        a = (x0 + t, y0 + t, z1); b = (x1 - t, y0 + t, z1); c = (x1 - t, y1 - t, z1); d = (x0 + t, y1 - t, z1)
        ctr = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        if "f" in sides: self.face(grp, trim, [A, B, b, a], out=ctr)
        if "b" in sides: self.face(grp, trim, [C, D, d, c], out=ctr)
        if "w" in sides: self.face(grp, trim, [D, A, a, d], out=ctr)
        if "e" in sides: self.face(grp, trim, [B, C, c, b], out=ctr)
        if top: self.face(grp, top_trim or trim, [a, b, c, d], out=ctr)
        if bottom: self.face(grp, trim, [D, C, B, A], out=ctr)

    def cyl(self, grp, trim, cx, cy, z0, z1, r0, r1=None, seg=10, top=True, bottom=False, top_trim=None, a0=0.0):
        r1 = r0 if r1 is None else r1
        ctr = (cx, cy, (z0 + z1) / 2)
        circ0 = 2 * math.pi * (r0 + r1) / 2
        top_pts, bot_pts = [], []
        for i in range(seg):
            a = a0 + 2 * math.pi * i / seg; b = a0 + 2 * math.pi * (i + 1) / seg
            p0 = (cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0); p1 = (cx + r0 * math.cos(b), cy + r0 * math.sin(b), z0)
            q1 = (cx + r1 * math.cos(b), cy + r1 * math.sin(b), z1); q0 = (cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1)
            u0 = circ0 * i / seg; u1 = circ0 * (i + 1) / seg
            self.face(grp, trim, [p0, p1, q1, q0], uv=[(u0, z0), (u1, z0), (u1, z1), (u0, z1)], out=ctr)
            top_pts.append(q0); bot_pts.append(p0)
        if top and r1 > 1e-4: self.face(grp, top_trim or trim, top_pts, out=ctr)
        if bottom and r0 > 1e-4: self.face(grp, trim, bot_pts, out=ctr)

    def ell(self, grp, trim, c, r, nu=8, nv=6):
        cx, cy, cz = c; rx, ry, rz = r
        rings = []
        for v in range(nv + 1):
            ph = math.pi * v / nv
            rr = math.sin(ph)
            row = []
            for u in range(nu):
                th = 2 * math.pi * u / nu
                row.append((cx + rx * rr * math.cos(th), cy + ry * rr * math.sin(th), cz + rz * math.cos(ph)))
            rings.append(row)
        for v in range(nv):
            for u in range(nu):
                a = rings[v][u]; b = rings[v][(u + 1) % nu]; c2 = rings[v + 1][(u + 1) % nu]; d = rings[v + 1][u]
                if v == 0: self.face(grp, trim, [a, c2, d], out=c)
                elif v == nv - 1: self.face(grp, trim, [a, b, d], out=c)
                else: self.face(grp, trim, [a, b, c2, d], out=c)

    def grid(self, grp, trim, P, UV=None, facing=None, skip=None, out=None):
        for j in range(len(P) - 1):
            for i in range(len(P[0]) - 1):
                if skip and skip(i, j):
                    continue
                pts = [P[j][i], P[j][i + 1], P[j + 1][i + 1], P[j + 1][i]]
                uv = [UV[j][i], UV[j][i + 1], UV[j + 1][i + 1], UV[j + 1][i]] if UV else None
                self.face(grp, trim, pts, uv=uv, facing=facing, out=out)

    def tube(self, grp, trim, pts, w, h, up=(0, 0, 1), taper=None, caps=True):
        pts = [Vector(p) for p in pts]; n = len(pts)
        rings = []
        for k in range(n):
            T = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)])
            if T.length < 1e-9: T = Vector((1, 0, 0))
            T.normalize()
            upv = Vector(up)
            if abs(T.dot(upv)) > 0.95: upv = Vector((1, 0, 0))
            S = T.cross(upv).normalized(); U = S.cross(T).normalized()
            f = taper(k / max(1, n - 1)) if taper else 1.0
            ww = w * f / 2; hh = h * f / 2
            rings.append([pts[k] - S * ww - U * hh, pts[k] + S * ww - U * hh, pts[k] + S * ww + U * hh, pts[k] - S * ww + U * hh])
        for k in range(n - 1):
            mid = (pts[k] + pts[k + 1]) / 2
            for e in range(4):
                self.face(grp, trim, [rings[k][e], rings[k][(e + 1) % 4], rings[k + 1][(e + 1) % 4], rings[k + 1][e]], out=mid)
        if caps and n > 1:
            self.face(grp, trim, rings[0], out=pts[1])
            if rings[-1][0] != rings[-1][1]: self.face(grp, trim, rings[-1], out=pts[-2])

    def extrude(self, grp, trim, poly, vec, caps=True, cap_trim=None):
        poly = [Vector(p) for p in poly]; vec = Vector(vec)
        c = sum(poly, Vector()) / len(poly) + vec / 2
        n = len(poly)
        for i in range(n):
            a = poly[i]; b = poly[(i + 1) % n]
            self.face(grp, trim, [a, b, b + vec, a + vec], out=c)
        if caps:
            self.face(grp, cap_trim or trim, poly, out=c)
            self.face(grp, cap_trim or trim, [p + vec for p in poly], out=c)

    def prism(self, grp, trim, poly2d, z0, z1, top=True, bottom=False, top_trim=None):
        pts = [(x, y, z0) for x, y in poly2d]
        n = len(pts)
        cx = sum(p[0] for p in poly2d) / n; cy = sum(p[1] for p in poly2d) / n
        c = (cx, cy, (z0 + z1) / 2)
        for i in range(n):
            a = poly2d[i]; b = poly2d[(i + 1) % n]
            self.face(grp, trim, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], out=c)
        if top: self.face(grp, top_trim or trim, [(x, y, z1) for x, y in poly2d], out=c)
        if bottom: self.face(grp, trim, pts, out=c)

    def pyramid(self, grp, trim, x0, y0, x1, y1, z0, apex, top_trim=None):
        a = (x0, y0, z0); b = (x1, y0, z0); c = (x1, y1, z0); d = (x0, y1, z0)
        ctr = ((x0 + x1) / 2, (y0 + y1) / 2, z0 + 0.01)
        for p, q in ((a, b), (b, c), (c, d), (d, a)):
            self.face(grp, trim, [p, q, apex], out=ctr)

    def stairs(self, grp, trim, x0, x1, y0, z_top, n, run, dirn=-1, riser_trim=None):
        rise = z_top / n
        rt = riser_trim or trim
        for i in range(1, n + 1):
            za = z_top - (i - 1) * rise; zb = z_top - i * rise
            ya = y0 + dirn * (i - 1) * run; yb = y0 + dirn * i * run
            self.face(grp, rt, [(x0, ya, za), (x1, ya, za), (x1, ya, zb), (x0, ya, zb)], facing=(0, dirn, 0))
            self.face(grp, trim, [(x0, ya, zb), (x1, ya, zb), (x1, yb, zb), (x0, yb, zb)], facing=(0, 0, 1),
                      uv=[(x0, ya), (x1, ya), (x1, yb), (x0, yb)])

    # ---------- finalize ----------
    def finalize(self, ao_strength=1.0, ao_sets=None):
        sc = bpy.context.scene
        self.objs = {}
        for key, bm in self.geo.items():
            if len(bm.faces) == 0:
                continue
            grp, trim = key
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
            bm.normal_update()
            ul = bm.loops.layers.uv.active; fx = bm.faces.layers.int.get("uvset")
            for f in bm.faces:
                if f[fx]:
                    continue
                n = f.normal
                if abs(n.z) > 0.93:
                    for l in f.loops: l[ul].uv = (l.vert.co.x, l.vert.co.y)
                else:
                    h = Vector((-n.y, n.x, 0.0))
                    if h.length < 1e-6: h = Vector((1, 0, 0))
                    h.normalize(); s = n.cross(h)
                    for l in f.loops: l[ul].uv = (l.vert.co.dot(h), l.vert.co.dot(s))
            for f in bm.faces: f.smooth = True
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    e.smooth = e.calc_face_angle(0.0) < math.radians(38)
                else:
                    e.smooth = False
            bm.loops.layers.float_color.new("Col")
            name = "%s_%s__%s" % (grp, trim, trim)
            me = bpy.data.meshes.new(name)
            bm.to_mesh(me)
            ob = bpy.data.objects.new(name, me)
            sc.collection.objects.link(ob)
            self.objs[key] = ob
        self._ao(ao_strength)

    def _ao(self, strength):
        data = {}
        for key, ob in self.objs.items():
            me = ob.data
            co = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            me.calc_loop_triangles()
            tv = np.empty(len(me.loop_triangles) * 3, dtype=np.int32); me.loop_triangles.foreach_get("vertices", tv)
            data[key] = (co, tv.reshape(-1, 3))
        sets = {"A": ("b", "s", "i"), "B": ("b", "s", "r"), "C": ("b", "k")}
        owner = {"b": "A", "s": "A", "i": "A", "r": "B", "k": "C"}
        trees = {}
        for sn, grps in sets.items():
            verts, tris, off = [], [], 0
            for key, (co, tv) in data.items():
                if key[0] in grps:
                    verts += co.tolist(); tris += (tv + off).tolist(); off += len(co)
            trees[sn] = BVHTree.FromPolygons(verts, [tuple(t) for t in tris], all_triangles=True) if tris else None
        K = 14
        dirs = []
        for k in range(K):
            z = math.sqrt((k + 0.5) / K); ph = k * 2.399963
            r = math.sqrt(max(0.0, 1 - z * z)); dirs.append((r * math.cos(ph), r * math.sin(ph), z))
        MAXD = 3.2
        for key, ob in self.objs.items():
            me = ob.data
            tree = trees[owner[key[0]]]
            nl = len(me.loops)
            lv = np.empty(nl, dtype=np.int32); me.loops.foreach_get("vertex_index", lv)
            cn = np.empty(nl * 3, dtype=np.float32); me.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3)
            co = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            cache = {}
            out = np.ones((nl, 4), dtype=np.float32)
            for li in range(nl):
                p = co[lv[li]]; n = cn[li]
                ck = (int(round(p[0] * 400)), int(round(p[1] * 400)), int(round(p[2] * 400)), int(round(n[0] * 60)), int(round(n[1] * 60)), int(round(n[2] * 60)))
                v = cache.get(ck)
                if v is None:
                    nv_ = Vector((float(n[0]), float(n[1]), float(n[2])))
                    pv = Vector((float(p[0]), float(p[1]), float(p[2])))
                    t = nv_.cross(Vector((0, 0, 1)) if abs(nv_.z) < 0.9 else Vector((1, 0, 0))).normalized(); b = nv_.cross(t)
                    org = pv + nv_ * 0.04
                    acc = 0.0
                    for d in dirs:
                        dv = t * d[0] + b * d[1] + nv_ * d[2]
                        best = MAXD
                        if tree is not None:
                            hit = tree.ray_cast(org, dv, MAXD)
                            if hit[0] is not None: best = min(best, hit[3])
                        if dv.z < -1e-4:
                            tg = org.z / (-dv.z)
                            if tg < best: best = max(tg, 0.0)
                        if best < MAXD: acc += 1.0 - best / MAXD
                    ao = 1.0 - strength * 0.85 * acc / K
                    if abs(nv_.z) < 0.7:
                        ao *= 0.78 + 0.22 * sstep(0.0, 1.3, pv.z)
                    v = max(0.28, min(1.0, ao))
                    cache[ck] = v
                out[li] = (v, v, v, 1.0)
            me.color_attributes["Col"].data.foreach_set("color", out.reshape(-1))
            me.update()

    def export(self):
        wkm_export.export(self.name, KITDIR)

    def tris(self, groups="bsi"):
        n = 0
        for key, ob in self.objs.items():
            if key[0] in groups:
                n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
        return n


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)

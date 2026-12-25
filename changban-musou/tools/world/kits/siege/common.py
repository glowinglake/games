"""Siege kit: shared Blender helpers (run inside Blender: tools/slot.sh blender --background --factory-startup --python build_all.py).

All model code uses GODOT axes: x = left/right, y = up, z = forward (bow). Points are mathutils Vectors in that space.
They are converted to Blender (x, -z, y) when a vertex is created; wkm_export converts back, so what you model is what Godot shows.
Every MB (mesh builder) becomes ONE object named <part>__<trim id>. UVs are in metres (world-aligned box projection, or direct metric UVs
for cylinders and strips). The vertex colour layer "Col" holds baked ambient occlusion times an optional tint.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "world"))
import wkm_export  # noqa: E402

KIT_DIR = os.path.join(REPO, "next", "game", "assets", "world", "kits")
PREVIEW_DIR = os.path.join(REPO, "docs", "reports", "world_previews", "siege")
TRIM_DIR = os.path.join(REPO, "next", "game", "assets", "world", "trim")

V = Vector


def G(p):
    """Godot-space point -> Blender-space vector."""
    return Vector((p[0], -p[2], p[1]))


def B2G(p):
    return Vector((p[0], p[2], -p[1]))


def xf(pos=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    """Transform in Godot space; angles in degrees. Order: translate, yaw (about Y), pitch (about X), roll (about Z), scale."""
    m = Matrix.Translation(Vector(pos))
    if yaw:
        m = m @ Matrix.Rotation(math.radians(yaw), 4, "Y")
    if pitch:
        m = m @ Matrix.Rotation(math.radians(pitch), 4, "X")
    if roll:
        m = m @ Matrix.Rotation(math.radians(roll), 4, "Z")
    if scale != 1.0:
        if isinstance(scale, (tuple, list)):
            m = m @ Matrix.Diagonal(Vector((scale[0], scale[1], scale[2], 1.0)))
        else:
            m = m @ Matrix.Scale(scale, 4)
    return m


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def frame(axis):
    """Two unit vectors perpendicular to axis (Godot space)."""
    a = Vector(axis).normalized()
    ref = Vector((0, 1, 0)) if abs(a.y) < 0.95 else Vector((1, 0, 0))
    u = a.cross(ref).normalized()
    v = a.cross(u).normalized()
    return u, v


def _grainable(fn):
    def w(self, *a, **kw):
        g = kw.pop("grain", None)
        if g is None:
            return fn(self, *a, **kw)
        old = self.grain
        self.grain = g
        try:
            return fn(self, *a, **kw)
        finally:
            self.grain = old
    w.__name__ = fn.__name__
    return w


class MB:
    """Mesh builder for one part (one trim)."""

    def __init__(self, kit, part, trim, grain="z", angle=50.0, pivot=None, ao=True, occ=True, tint=None, flat=False):
        self.kit, self.part, self.trim = kit, part, trim
        self.grain = grain
        self.angle = math.radians(angle)
        self.pivot = Vector(pivot) if pivot is not None else None
        self.ao, self.occ, self.tint, self.flat = ao, occ, tint, flat
        self.bm = bmesh.new()
        self.uvl = self.bm.loops.layers.uv.new("UV")
        self.T = Matrix.Identity(4)
        self.stack = []
        self.manual = {}
        self.fgr = {}
        self.alpha_fn = None
        self.obj = None

    # ---- transform stack
    def push(self, m=None, **kw):
        self.stack.append(self.T)
        self.T = self.T @ (m if m is not None else xf(**kw))
        return self

    def pop(self):
        self.T = self.stack.pop()
        return self

    def vert(self, p):
        return self.bm.verts.new(G(self.kit.T @ self.T @ Vector(p)))

    @_grainable
    def face(self, pts, uv=None, hint=None):
        """A face from Godot points. hint = outward direction (Godot space, local) to orient the face; else as given."""
        if hint is not None:
            a, b, c = [Vector(q) for q in pts[:3]]
            n = (b - a).cross(c - a)
            if n.dot(Vector(hint)) < 0:
                pts = list(reversed(pts))
                if uv:
                    uv = list(reversed(uv))
        vs = [self.vert(p) for p in pts]
        return self.fv(vs, uv)

    def fv(self, vs, uv=None):
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        self.fgr[f] = self.grain
        if uv:
            self.manual[f] = {v: u for v, u in zip(vs, uv)}
        return f

    def _closed(self, faces):
        faces = [f for f in faces if f is not None]
        if faces:
            bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    # ---- primitives
    @_grainable
    def box(self, c, size, taper=None, **kw):
        """Axis aligned box at centre c (use push for rotation). taper=(tx, tz): top face scaled."""
        sx, sy, sz = [s * 0.5 for s in size]
        tx, tz = taper if taper else (1.0, 1.0)
        vs = {}
        for iy, y in enumerate((-sy, sy)):
            for iz, z in enumerate((-sz, sz)):
                for ix, x in enumerate((-sx, sx)):
                    k = tx if iy else 1.0
                    m = tz if iy else 1.0
                    vs[(ix, iy, iz)] = self.vert((c[0] + x * k, c[1] + y, c[2] + z * m))
        f = []
        for quad in ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
                     [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
                     [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]):
            f.append(self.fv([vs[q] for q in quad]))
        self._closed(f)
        return f

    @_grainable
    def beam(self, a, b, w, h=None, up=(0, 1, 0), taper=None):
        """Box between points a and b (w across, h along the 'up' axis)."""
        a, b = Vector(a), Vector(b)
        d = b - a
        L = d.length
        if L < 1e-6:
            return []
        z = d / L
        u = Vector(up) - z * Vector(up).dot(z)
        if u.length < 1e-4:
            u = frame(z)[0]
        y = u.normalized()
        x = y.cross(z).normalized()
        m = Matrix(((x.x, y.x, z.x, a.x + d.x * 0.5), (x.y, y.y, z.y, a.y + d.y * 0.5), (x.z, y.z, z.z, a.z + d.z * 0.5), (0, 0, 0, 1)))
        self.push(m)
        f = self.box((0, 0, 0), (w, h if h is not None else w, L), taper=taper)
        self.pop()
        return f

    @_grainable
    def cyl(self, a, b, r0, r1=None, seg=8, caps=(True, True), twist=0.0):
        """Cylinder or cone frustum from a to b. r1=0 gives a point. Direct metric UVs (u along axis)."""
        a, b = Vector(a), Vector(b)
        r1 = r0 if r1 is None else r1
        d = b - a
        L = d.length
        if L < 1e-6:
            return []
        u, v = frame(d)
        r_av = max(0.005, (r0 + r1) * 0.5)
        arc = 2 * math.pi * r_av / seg
        ring0 = [self.vert(a + (u * math.cos(2 * math.pi * k / seg + twist) + v * math.sin(2 * math.pi * k / seg + twist)) * r0) for k in range(seg)]
        apex = r1 <= 1e-5
        if apex:
            ring1 = [self.vert(b)] * seg
        else:
            ring1 = [self.vert(b + (u * math.cos(2 * math.pi * k / seg + twist) + v * math.sin(2 * math.pi * k / seg + twist)) * r1) for k in range(seg)]
        fs = []
        for k in range(seg):
            k2 = (k + 1) % seg
            if apex:
                f = self.fv([ring0[k], ring0[k2], ring1[0]], [(0, k * arc), (0, (k + 1) * arc), (L, (k + 0.5) * arc)])
            else:
                f = self.fv([ring0[k], ring0[k2], ring1[k2], ring1[k]], [(0, k * arc), (0, (k + 1) * arc), (L, (k + 1) * arc), (L, k * arc)])
            fs.append(f)
        if caps[0] and r0 > 1e-5:
            cu = [(math.cos(2 * math.pi * k / seg) * r0, math.sin(2 * math.pi * k / seg) * r0) for k in range(seg)]
            fs.append(self.fv(list(ring0), cu))
        if caps[1] and not apex:
            cu = [(math.cos(2 * math.pi * k / seg) * r1, math.sin(2 * math.pi * k / seg) * r1) for k in range(seg)]
            fs.append(self.fv(list(ring1), cu))
        self._closed(fs)
        return fs

    @_grainable
    def ball(self, c, r, seg=8, rings=4, squash=(1, 1, 1)):
        """UV sphere / ellipsoid (smooth)."""
        c = Vector(c)
        pts = []
        top = self.vert(c + Vector((0, r * squash[1], 0)))
        bot = self.vert(c - Vector((0, r * squash[1], 0)))
        rv = []
        for j in range(1, rings):
            ph = math.pi * j / rings
            rv.append([self.vert(c + Vector((math.sin(ph) * math.cos(2 * math.pi * k / seg) * r * squash[0], math.cos(ph) * r * squash[1],
                                              math.sin(ph) * math.sin(2 * math.pi * k / seg) * r * squash[2]))) for k in range(seg)])
        fs = []
        for k in range(seg):
            k2 = (k + 1) % seg
            fs.append(self.fv([top, rv[0][k2], rv[0][k]]))
            fs.append(self.fv([bot, rv[-1][k], rv[-1][k2]]))
            for j in range(len(rv) - 1):
                fs.append(self.fv([rv[j][k], rv[j][k2], rv[j + 1][k2], rv[j + 1][k]]))
        self._closed(fs)
        return fs

    @_grainable
    def loft(self, rings, closed=True, caps=(False, False), hint=None, orient=None):
        """Surface through rings (lists of Godot points, equal length). closed: every ring is a loop and faces are oriented
        away from the ring centroid. Open lofts need orient(face_centre)->outward vector (Godot space). caps: flat end polygons."""
        rings = [[Vector(p) for p in ring] for ring in rings]
        vr = [[self.vert(p) for p in ring] for ring in rings]
        n = len(rings[0])
        cen = [sum(r, Vector((0, 0, 0))) / len(r) for r in rings]
        fs = []
        for j in range(len(rings) - 1):
            for k in range(n if closed else n - 1):
                k2 = (k + 1) % n
                ids = [(j, k), (j, k2), (j + 1, k2), (j + 1, k)]
                pts = [rings[a][b] for a, b in ids]
                c = sum(pts, Vector((0, 0, 0))) / 4
                nrm = (pts[2] - pts[0]).cross(pts[3] - pts[1])
                if nrm.length < 1e-12:
                    continue
                ref = None
                if orient is not None:
                    ref = orient(c)
                elif closed:
                    ref = c - (cen[j] + cen[j + 1]) * 0.5
                flip = ref is not None and nrm.dot(ref) < 0
                vs = [vr[a][b] for a, b in ids]
                if flip:
                    vs = vs[::-1]
                fs.append(self.fv(vs))
        if caps[0]:
            ring = vr[0]
            ax = cen[0] - cen[1]
            nrm = (rings[0][1] - rings[0][0]).cross(rings[0][-1] - rings[0][0])
            fs.append(self.fv(ring if nrm.dot(ax) > 0 else ring[::-1]))
        if caps[1]:
            ring = vr[-1]
            ax = cen[-1] - cen[-2]
            nrm = (rings[-1][1] - rings[-1][0]).cross(rings[-1][-1] - rings[-1][0])
            fs.append(self.fv(ring if nrm.dot(ax) > 0 else ring[::-1]))
        return fs, vr

    @_grainable
    def grid(self, fn, nu, nv, flip=False, uvfn=None):
        """Parametric surface fn(u, v) -> Godot point, u,v in 0..1, (nu x nv) quads. Normal = dP/du x dP/dv (flip to reverse)."""
        vs = [[self.vert(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
        fs = []
        for i in range(nu):
            for j in range(nv):
                q = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                if flip:
                    q = q[::-1]
                uv = None
                if uvfn:
                    uv = [uvfn(i / nu, j / nv), uvfn((i + 1) / nu, j / nv), uvfn((i + 1) / nu, (j + 1) / nv), uvfn(i / nu, (j + 1) / nv)]
                    if flip:
                        uv = uv[::-1]
                fs.append(self.fv(q, uv))
        return fs, vs

    @_grainable
    def quad(self, a, b, c, d, hint=None, uv=None):
        return self.face([a, b, c, d], uv=uv, hint=hint)

    @_grainable
    def tri(self, a, b, c, hint=None):
        return self.face([a, b, c], hint=hint)

    @_grainable
    def rope(self, pts, r=0.02, seg=4, sag=0.0):
        """Thin cylinder chain through points (optionally a sagging catenary-ish between the first and last)."""
        pts = [Vector(p) for p in pts]
        out = []
        if sag and len(pts) == 2:
            a, b = pts
            n = 6
            pts = [a.lerp(b, i / n) - Vector((0, 4 * sag * (i / n) * (1 - i / n), 0)) for i in range(n + 1)]
        for i in range(len(pts) - 1):
            out += self.cyl(pts[i], pts[i + 1], r, r, seg=seg, caps=(False, False))
        return out

    def finish_uv(self):
        bm = self.bm
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        for f in bm.faces:
            man = self.manual.get(f)
            n = f.normal
            # Godot-space normal
            gn = Vector((n.x, n.z, -n.y))
            ax = max(range(3), key=lambda i: abs(gn[i]))
            gi = "xyz".index(self.fgr.get(f, self.grain))
            for lp in f.loops:
                if man and lp.vert in man:
                    lp[self.uvl].uv = man[lp.vert]
                    continue
                co = lp.vert.co
                g = (co.x, co.z, -co.y)
                axes = [i for i in range(3) if i != ax]
                if gi in axes:
                    u = g[gi]
                    v = g[[i for i in axes if i != gi][0]]
                else:
                    u, v = g[axes[0]], g[axes[1]]
                lp[self.uvl].uv = (u, v)

    def finalize(self):
        """Create the Blender object. Returns it."""
        bm = self.bm
        self.finish_uv()
        # smooth faces, sharp creases above the angle
        bm.normal_update()
        for f in bm.faces:
            f.smooth = not self.flat
        if not self.flat:
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    if e.calc_face_angle(0.0) > self.angle:
                        e.smooth = False
        # triangulate here so that counts are exact and normals stable
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        me = bpy.data.meshes.new(self.part + "_me")
        if self.pivot is not None:
            pb = G(self.pivot)
            for v in bm.verts:
                v.co -= pb
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("%s__%s" % (self.part, self.trim), me)
        if self.pivot is not None:
            ob.location = G(self.pivot)
        bpy.context.scene.collection.objects.link(ob)
        self.obj = ob
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        return ob


class Kit:
    def __init__(self, name, ground="grass", ref=(2.5, 0, 0)):
        self.name = name
        self.mbs = []
        self.anchors = {}
        self.ground = ground
        self.ref = ref
        self.parts = set()
        self.T = Matrix.Identity(4)
        self.stack = []
        self.shared = {}
        self.layout = False
        self.cursor = 0.0

    def mb(self, part, trim, **kw):
        if part in self.parts:
            raise ValueError("duplicate part name " + part)
        self.parts.add(part)
        m = MB(self, part, trim, **kw)
        self.mbs.append(m)
        return m

    def item_slot(self, width):
        """In layout (preview) mode, returns a transform that moves the next item along +x; identity otherwise."""
        if not self.layout:
            return Matrix.Identity(4)
        m = Matrix.Translation(Vector((self.cursor + width * 0.5, 0, 0)))
        self.cursor += width
        return m

    def t(self, trim, ao=True, occ=True, tint=None):
        """Shared default builder for a trim (part name 'p_<trim>'), so small helper objects can add to it."""
        key = (trim, ao, occ, tint)
        if key not in self.shared:
            suffix = "" if (ao, occ, tint) == (True, True, None) else "_%d" % len(self.shared)
            self.shared[key] = self.mb("p_" + trim + suffix, trim, ao=ao, occ=occ, tint=tint)
        return self.shared[key]

    def push(self, m=None, **kw):
        self.stack.append(self.T)
        self.T = self.T @ (m if m is not None else xf(**kw))

    def pop(self):
        self.T = self.stack.pop()

    def anchor(self, name, p):
        self.anchors[name] = Vector(self.T @ Vector(p))

    # ---------------------------------------------------------------- finishing
    def finish(self, preview=True, export=True, rays=10, dist=2.2, strength=0.6):
        objs = [m.finalize() for m in self.mbs]
        for name, p in self.anchors.items():
            e = bpy.data.objects.new("anchor_" + name, None)
            e.location = G(p)
            bpy.context.scene.collection.objects.link(e)
        bpy.context.view_layer.update()
        self.bake_ao(rays, dist, strength)
        if export:
            wkm_export.export(self.name, KIT_DIR)
        info = self.stats()
        if preview:
            from preview import render_kit
            render_kit(self)
        return info

    def stats(self):
        tris = sum(len(m.obj.data.polygons) for m in self.mbs)
        return {"name": self.name, "tris": tris, "parts": len(self.mbs)}

    def bake_ao(self, rays, dist, strength):
        verts, polys = [], []
        for m in self.mbs:
            if not m.occ:
                continue
            me = m.obj.data
            off = len(verts)
            pv = m.obj.location
            verts += [v.co + pv for v in me.vertices]
            polys += [tuple(off + i for i in p.vertices) for p in me.polygons]
        bvh = BVHTree.FromPolygons(verts, polys, all_triangles=True) if polys else None
        rnd = random.Random(7)
        table = []
        for i in range(rays):
            # cosine-weighted hemisphere, stratified in the azimuth
            u = (i + rnd.random()) / rays
            r = math.sqrt((i + 0.5) / rays)
            ph = 2 * math.pi * ((i * 0.618034) % 1.0)
            table.append((r * math.cos(ph), r * math.sin(ph), math.sqrt(max(0.0, 1 - r * r))))
        for m in self.mbs:
            me = m.obj.data
            col = me.color_attributes["Col"]
            tint = m.tint or (1.0, 1.0, 1.0)
            pv = m.obj.location
            vals = []
            cache = {}
            for li, lp in enumerate(me.loops):
                co = me.vertices[lp.vertex_index].co + pv
                n = lp.normal.copy()
                if m.ao and bvh is not None:
                    key = (round(co.x, 3), round(co.y, 3), round(co.z, 3), round(n.x, 2), round(n.y, 2), round(n.z, 2))
                    ao = cache.get(key)
                    if ao is None:
                        t = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
                        b = n.cross(t)
                        occ = 0.0
                        org = co + n * 0.03
                        for (sx, sy, sz) in table:
                            d = t * sx + b * sy + n * sz
                            h = bvh.ray_cast(org, d, dist)
                            if h[0] is not None:
                                occ += 1.0 - h[3] / dist
                        ao = 1.0 - occ / len(table)
                        cache[key] = ao
                    k = (1.0 - strength) + strength * ao
                else:
                    k = 1.0
                al = 1.0
                if m.alpha_fn is not None:
                    al = m.alpha_fn(Vector((co.x, co.z, -co.y)))
                vals.append((tint[0] * k, tint[1] * k, tint[2] * k, al))
            flat = [c for v in vals for c in v]
            col.data.foreach_set("color", flat)


def reset():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)

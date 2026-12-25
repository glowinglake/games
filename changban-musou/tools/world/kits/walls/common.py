"""Shared Blender helpers of the walls kit (run inside Blender: tools/slot.sh blender --background --factory-startup --python <script>).

Coordinates inside the kit scripts are BLENDER coordinates: x = along the wall, y = depth (+y = OUTSIDE / front, -y = inside), z = up.
wkm_export maps them to Godot (x, z, -y): outside = Godot -Z, inside = Godot +Z, wall direction = Godot +X.
UV are authored in metres (1 UV unit = 1 m of surface), planar per face, world aligned, so that every trim tiles with the same texel density.
"""
import bpy, bmesh, math, os, sys, random
from contextlib import contextmanager
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
OUT = os.path.join(REPO, "next/game/assets/world/kits")
PREV = os.path.join(REPO, "docs/reports/world_previews/walls")
TRIMDIR = os.path.join(REPO, "next/game/assets/world/trim")
sys.path.insert(0, os.path.join(REPO, "tools/world"))
import wkm_export  # noqa: E402

# flat preview colours (sRGB) until the real trim textures exist
TRIM_COL = {
    "roof_tile": (0.27, 0.30, 0.33), "roof_tile_dark": (0.15, 0.16, 0.17), "wall_rammed": (0.60, 0.47, 0.32),
    "wall_brick": (0.46, 0.47, 0.48), "wall_plaster": (0.80, 0.75, 0.64), "stone": (0.58, 0.56, 0.52),
    "stone_dark": (0.34, 0.33, 0.33), "stone_paving": (0.48, 0.46, 0.42), "wood_dark": (0.18, 0.11, 0.08),
    "wood_red": (0.55, 0.09, 0.06), "wood_plank": (0.52, 0.38, 0.22), "wood_bark": (0.28, 0.20, 0.13),
    "wood_weathered": (0.44, 0.38, 0.31), "cloth_canvas": (0.75, 0.70, 0.58), "cloth_red": (0.62, 0.10, 0.08),
    "cloth_blue": (0.12, 0.20, 0.45), "cloth_black": (0.06, 0.06, 0.07), "iron": (0.17, 0.17, 0.18),
    "bronze": (0.55, 0.38, 0.18), "gold": (0.85, 0.66, 0.20), "rope": (0.60, 0.50, 0.34), "thatch": (0.65, 0.55, 0.30),
    "charred": (0.06, 0.055, 0.05), "leather": (0.30, 0.18, 0.10), "sail": (0.8, 0.75, 0.6), "hull": (0.3, 0.2, 0.12),
    "bamboo": (0.55, 0.60, 0.30), "lantern_paper": (1.0, 0.70, 0.30), "ember": (1.0, 0.35, 0.05),
}
EMISSIVE = ("lantern_paper", "ember")


# ---------------------------------------------------------------------------------------------- small math helpers
def V(x=0.0, y=0.0, z=0.0):
    return Vector((x, y, z))


def T(x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z))


def Rz(a):
    return Matrix.Rotation(a, 4, "Z")


def Rx(a):
    return Matrix.Rotation(a, 4, "X")


def Ry(a):
    return Matrix.Rotation(a, 4, "Y")


def S(x=1.0, y=None, z=None):
    y = x if y is None else y
    z = x if z is None else z
    return Matrix.Diagonal((x, y, z, 1.0))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def newell(P):
    n = Vector((0.0, 0.0, 0.0))
    k = len(P)
    for i in range(k):
        a, b = P[i], P[(i + 1) % k]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


def planar_uv(P, n):
    """World-aligned planar UV in metres. Horizontal-ish faces: (x, y). Others: (horizontal tangent, up-slope) so rows stay level."""
    if abs(n.z) > 0.9:
        return [(p.x, p.y) for p in P]
    t = Vector((0.0, 0.0, 1.0)).cross(n)
    t.normalize()
    w = n.cross(t)
    return [(p.dot(t), p.dot(w)) for p in P]


# ---------------------------------------------------------------------------------------------- Part (one object = one trim)
class Part:
    def __init__(self, name, trim, pivot=None):
        self.name, self.trim = name, trim
        self.pivot = Vector(pivot) if pivot is not None else None
        self.bm = bmesh.new()
        self.uvl = self.bm.loops.layers.uv.new("UVMap")
        self.m = Matrix.Identity(4)
        self.vc = {}

    # -- transform stack
    @contextmanager
    def at(self, *mats):
        old = self.m
        for m in mats:
            self.m = self.m @ m
        try:
            yield self
        finally:
            self.m = old

    def _vert(self, p, share):
        if not share:
            return self.bm.verts.new(p)
        k = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        v = self.vc.get(k)
        if v is None:
            v = self.vc[k] = self.bm.verts.new(p)
        return v

    # -- generic polygon
    def face(self, pts, hint=None, smooth=False, uv=None, swap=False, share=False, uvs=1.0, uvo=(0.0, 0.0)):
        P = [self.m @ Vector(p) for p in pts]
        n = newell(P)
        if n.length < 1e-9:
            return None
        uvl = list(uv) if uv is not None else None
        if hint is not None and n.dot(self.m.to_3x3() @ Vector(hint)) < 0.0:
            P.reverse()
            n = -n
            if uvl is not None:
                uvl.reverse()
        n.normalize()
        if uvl is None:
            uvl = planar_uv(P, n)
        if swap:
            uvl = [(b, a) for a, b in uvl]
        verts = []
        keep = []
        for i, p in enumerate(P):
            v = self._vert(p, share)
            if verts and verts[-1] is v:
                continue
            verts.append(v)
            keep.append(i)
        if len(verts) > 1 and verts[0] is verts[-1]:
            verts.pop()
            keep.pop()
        if len(verts) < 3 or len(set(verts)) < len(verts):
            return None
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.smooth = smooth
        for lp, i in zip(f.loops, keep):
            u, v = uvl[i]
            lp[self.uvl].uv = (u * uvs + uvo[0], v * uvs + uvo[1])
        return f

    def quad(self, a, b, c, d, **kw):
        return self.face([a, b, c, d], **kw)

    def tri(self, a, b, c, **kw):
        return self.face([a, b, c], **kw)

    # -- solids
    def box(self, x0, y0, z0, x1, y1, z1, skip=(), swap=False, uvs=1.0):
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        if z0 > z1:
            z0, z1 = z1, z0
        F = {
            "pz": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
            "nz": ([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], (0, 0, -1)),
            "py": ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], (0, 1, 0)),
            "ny": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
            "px": ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
            "nx": ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], (-1, 0, 0)),
        }
        for k, (pts, h) in F.items():
            if k not in skip:
                self.face(pts, hint=h, swap=swap, uvs=uvs)

    def solid(self, faces, center, **kw):
        """Convex solid from a list of polygons (lists of points); each face is oriented away from `center`."""
        c = Vector(center)
        for pts in faces:
            P = [Vector(p) for p in pts]
            cen = sum(P, Vector()) / len(P)
            self.face(P, hint=cen - c, **kw)

    def hexa(self, bot, top, skip=(), swap=False, uvs=1.0):
        """Hexahedron from 4 bottom and 4 top points (same order, CCW seen from above). Works for battered boxes."""
        b = [Vector(p) for p in bot]
        t = [Vector(p) for p in top]
        c = sum(b + t, Vector()) / 8.0
        for i in range(4):
            j = (i + 1) % 4
            if ("s%d" % i) in skip:
                continue
            P = [b[i], b[j], t[j], t[i]]
            cen = sum(P, Vector()) / 4.0
            self.face(P, hint=cen - c, swap=swap, uvs=uvs)
        if "pz" not in skip:
            self.face(t, hint=(0, 0, 1), swap=swap, uvs=uvs)
        if "nz" not in skip:
            self.face(b, hint=(0, 0, -1), swap=swap, uvs=uvs)

    def extrude(self, pts2, z0, z1, caps=("pz", "nz"), swap=False, uvs=1.0, scale1=1.0):
        """Prism from a 2D polygon [(x, y)] (any orientation, may be concave for caps) between z0 and z1."""
        n = len(pts2)
        cx = sum(p[0] for p in pts2) / n
        cy = sum(p[1] for p in pts2) / n
        for i in range(n):
            a, b = pts2[i], pts2[(i + 1) % n]
            a1 = (cx + (a[0] - cx) * scale1, cy + (a[1] - cy) * scale1)
            b1 = (cx + (b[0] - cx) * scale1, cy + (b[1] - cy) * scale1)
            P = [(a[0], a[1], z0), (b[0], b[1], z0), (b1[0], b1[1], z1), (a1[0], a1[1], z1)]
            mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
            self.face(P, hint=(mx, my, 0), swap=swap, uvs=uvs)
        if "pz" in caps:
            self.face([(p[0] * scale1 + cx * (1 - scale1), p[1] * scale1 + cy * (1 - scale1), z1) for p in pts2], hint=(0, 0, 1), swap=swap, uvs=uvs)
        if "nz" in caps:
            self.face([(p[0], p[1], z0) for p in pts2], hint=(0, 0, -1), swap=swap, uvs=uvs)

    def grid(self, P, UV=None, smooth=True, flip=False, hint=None, swap=False, uvs=1.0):
        """Quad grid. P[i][j] points. Face (i,j),(i,j+1),(i+1,j+1),(i+1,j); flip reverses. hint: function(centroid)->outward vector."""
        V_ = [[self.bm.verts.new(self.m @ Vector(p)) for p in row] for row in P]
        faces = []
        for i in range(len(P) - 1):
            for j in range(len(P[0]) - 1):
                vs = [V_[i][j], V_[i][j + 1], V_[i + 1][j + 1], V_[i + 1][j]]
                idx = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                if len(set(vs)) < 4:
                    continue
                pts = [self.m @ Vector(P[a][b]) for a, b in idx]
                n = newell(pts)
                if n.length < 1e-10:
                    continue
                order = list(range(4))
                if flip:
                    order.reverse()
                if hint is not None:
                    cen = sum(pts, Vector()) / 4.0
                    d = Vector(hint(cen))
                    if (n if not flip else -n).dot(d) < 0:
                        order.reverse()
                try:
                    f = self.bm.faces.new([vs[k] for k in order])
                except ValueError:
                    continue
                f.smooth = smooth
                if UV is None:
                    nn = newell([pts[k] for k in order]).normalized()
                    uvl = planar_uv([pts[k] for k in order], nn)
                else:
                    uvl = [UV[idx[k][0]][idx[k][1]] for k in order]
                if swap:
                    uvl = [(b, a) for a, b in uvl]
                for lp, (u, v) in zip(f.loops, uvl):
                    lp[self.uvl].uv = (u * uvs, v * uvs)
                faces.append(f)
        return faces

    def cyl(self, cx, cy, z0, z1, r0, r1=None, n=8, caps=(), rot=0.0, smooth=True, swap=False, ex=1.0):
        """Round or tapered column along +z (r0 at z0, r1 at z1). UV = (circumference, height)."""
        r1 = r0 if r1 is None else r1
        ring0 = [(cx + math.cos(rot + 2 * math.pi * i / n) * r0 * ex, cy + math.sin(rot + 2 * math.pi * i / n) * r0, z0) for i in range(n)]
        ring1 = [(cx + math.cos(rot + 2 * math.pi * i / n) * r1 * ex, cy + math.sin(rot + 2 * math.pi * i / n) * r1, z1) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            a0 = 2 * math.pi * i / n
            a1 = 2 * math.pi * (i + 1) / n
            u0, u1 = a0 * max(r0, 0.02), a1 * max(r0, 0.02)
            uv = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
            mid = rot + (a0 + a1) / 2
            self.face([ring0[i], ring0[j], ring1[j], ring1[i]], hint=(math.cos(mid), math.sin(mid), 0), smooth=smooth, uv=uv, swap=swap, share=smooth)
        if "pz" in caps:
            self.face(ring1, hint=(0, 0, 1), swap=swap)
        if "nz" in caps:
            self.face(ring0, hint=(0, 0, -1), swap=swap)

    def sweep(self, path, section, closed=True, cap_end=True, cap_start=False, smooth=True, up=(0, 0, 1), swap=False):
        """Tube along a polyline. section(i, s) -> list of (a, b) points (a = 'up' normal axis, b = lateral axis); CCW is not required."""
        pts = [Vector(p) for p in path]
        k = len(pts)
        up = Vector(up)
        rings = []
        lengths = [0.0]
        for i in range(1, k):
            lengths.append(lengths[-1] + (pts[i] - pts[i - 1]).length)
        for i in range(k):
            t = (pts[min(i + 1, k - 1)] - pts[max(i - 1, 0)]).normalized()
            u = up
            if abs(t.dot(u)) > 0.97:
                u = Vector((1.0, 0.0, 0.0))
            nrm = (u - t * t.dot(u)).normalized()
            lat = t.cross(nrm).normalized()
            sec = section(i, lengths[i] / max(lengths[-1], 1e-6))
            rings.append([pts[i] + nrm * a + lat * b for a, b in sec])
        m = len(rings[0])
        centers = [sum(r, Vector()) / m for r in rings]
        for i in range(k - 1):
            for j in range(m if closed else m - 1):
                j2 = (j + 1) % m
                quad = [rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]]
                cen = sum(quad, Vector()) / 4.0
                c0 = (centers[i] + centers[i + 1]) / 2.0
                per = 0.0
                u0 = lengths[i]
                u1 = lengths[i + 1]
                du = (rings[i][j2] - rings[i][j]).length
                uu = [(j * du, u0), ((j + 1) * du, u0), ((j + 1) * du, u1), (j * du, u1)]
                self.face(quad, hint=cen - c0, smooth=smooth, uv=uu, share=smooth, swap=swap)
        if cap_end:
            self.face(rings[-1], hint=pts[-1] - pts[-2], swap=swap)
        if cap_start:
            self.face(rings[0], hint=pts[0] - pts[1], swap=swap)
        return rings

    def finish(self):
        return self.bm


def circle_section(r, n=6, ex=1.0, ey=1.0):
    return [(math.cos(2 * math.pi * i / n) * r * ex, math.sin(2 * math.pi * i / n) * r * ey) for i in range(n)]


# ---------------------------------------------------------------------------------------------- Kit (one .wkm file)
class Kit:
    def __init__(self, name):
        self.name = name
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.parts = {}
        self.anchors = []
        self.objs = []
        self.default_m = Matrix.Identity(4)   # applied to parts created while it is set (e.g. S(-1,1,1) to build a mirrored module)

    def part(self, name, trim, pivot=None):
        k = (name, trim)
        if k not in self.parts:
            self.parts[k] = Part(name, trim, pivot)
            self.parts[k].m = self.default_m.copy()
        return self.parts[k]

    def anchor(self, name, pos):
        e = bpy.data.objects.new("anchor_" + name, None)
        e.location = Vector(pos)
        e.empty_display_type = "PLAIN_AXES"
        bpy.context.scene.collection.objects.link(e)

    def build_objects(self):
        sc = bpy.context.scene
        for (name, trim), p in self.parts.items():
            if len(p.bm.faces) == 0:
                continue
            piv = p.pivot if p.pivot is not None else Vector()
            if p.pivot is not None:
                for v in p.bm.verts:
                    v.co -= piv
            me = bpy.data.meshes.new(name + "__" + trim)
            p.bm.to_mesh(me)
            p.bm.free()
            ob = bpy.data.objects.new(name + "__" + trim, me)
            ob.location = piv
            sc.collection.objects.link(ob)
            self.objs.append(ob)
        bpy.context.view_layer.update()
        return self.objs

    def tris(self):
        return sum(len(o.data.loop_triangles) if o.data.loop_triangles else 0 for o in self.objs)

    def bake_ao(self, rays=14, maxd=2.6, strength=0.7, ground=True, tile=0.0):
        verts, polys = [], []
        for ob in self.objs:
            me = ob.data
            me.calc_loop_triangles()
            mw = ob.matrix_world
            base = len(verts)
            verts += [mw @ v.co for v in me.vertices]
            polys += [tuple(base + i for i in t.vertices) for t in me.loop_triangles]
        if tile:  # occluders only: the same geometry shifted by +-tile along x (so that modules that butt together shade alike)
            nv, np_ = len(verts), len(polys)
            for sx in (-tile, tile):
                base = len(verts)
                verts += [v + Vector((sx, 0, 0)) for v in verts[:nv]]
                polys += [tuple(base + i for i in poly) for poly in polys[:np_]]
        if ground:
            b = len(verts)
            verts += [Vector((-80, -80, 0)), Vector((80, -80, 0)), Vector((80, 80, 0)), Vector((-80, 80, 0))]
            polys += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        bvh = BVHTree.FromPolygons(verts, polys, all_triangles=True)
        dirs = []
        for i in range(rays):
            u = (i + 0.5) / rays
            phi = i * 2.399963
            r = math.sqrt(u)
            dirs.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(1.0 - u)))
        for ob in self.objs:
            me = ob.data
            mw = ob.matrix_world
            nm = mw.to_3x3().inverted().transposed()
            col = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
            vals = []
            cache = {}
            for lp in me.loops:
                co = mw @ me.vertices[lp.vertex_index].co
                n = (nm @ lp.normal).normalized()
                key = (round(co.x, 3), round(co.y, 3), round(co.z, 3), round(n.x, 2), round(n.y, 2), round(n.z, 2))
                ao = cache.get(key)
                if ao is None:
                    t = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
                    t = n.cross(t).normalized()
                    b = n.cross(t)
                    o = co + n * 0.03
                    occ = 0.0
                    for dx, dy, dz in dirs:
                        d = t * dx + b * dy + n * dz
                        hit = bvh.ray_cast(o, d, maxd)
                        if hit[0] is not None:
                            occ += 1.0 - (hit[3] / maxd) ** 0.8
                    ao = 1.0 - strength * occ / rays
                    # soil dirt on the lowest metre and a little cool-down below the eaves is already caught by the rays
                    ao *= 0.86 + 0.14 * smooth01((co.z + 0.1) / 1.6)
                    ao = max(0.12, min(1.0, ao))
                    cache[key] = ao
                vals += [ao, ao, ao, 1.0]
            col.data.foreach_set("color", vals)

    def export(self, outdir=OUT):
        wkm_export.export(self.name, outdir)


# ---------------------------------------------------------------------------------------------- preview rendering
def _material(trim, checker=False):
    name = "m_" + trim
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    col = TRIM_COL.get(trim, (0.5, 0.5, 0.5))
    lin = tuple(c ** 2.2 for c in col)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    tex = None
    for ext in (".jpg", ".png"):
        for suf in ("_d", "", "_a", "_albedo", "_diff"):
            f = os.path.join(TRIMDIR, trim + suf + ext)
            if os.path.exists(f):
                tex = f
                break
        if tex:
            break
    if checker:
        im = bpy.data.images.get("uvgrid") or bpy.data.images.new("uvgrid", 1024, 1024, generated_type="UV_GRID")
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        nt.links.new(tn.outputs["Color"], mix.inputs[6])
    elif tex:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(tex, check_existing=True)
        tn.image.colorspace_settings.name = "sRGB"
        nt.links.new(tn.outputs["Color"], mix.inputs[6])
    else:
        mix.inputs[6].default_value = lin + (1.0,)
    nt.links.new(attr.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.35 if trim in ("iron", "bronze", "gold") else 0.88
    if trim in ("iron", "bronze", "gold"):
        bsdf.inputs["Metallic"].default_value = 0.8
    if trim in EMISSIVE:
        bsdf.inputs["Emission Color"].default_value = lin + (1.0,)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    return mat


def human(sc, x, y, z=0.0, h=1.8):
    """1.8 m reference figure: capsule body + sphere head."""
    me = bpy.data.meshes.new("human")
    bm = bmesh.new()
    r = 0.21
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r, radius2=r * 0.9, depth=h - 0.45, matrix=T(0, 0, (h - 0.45) / 2 + 0.05))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.12, matrix=T(0, 0, h - 0.13))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("human", me)
    ob.location = (x, y, z)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("m_human")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.12, 0.30, 1)
    ob.data.materials.append(mat)
    return ob


def place_copies(kit, prefix, off=(0, 0, 0), rot=0.0, flip_y=False):
    """Preview only: duplicates all objects whose part name starts with prefix+'.' (or equals prefix) with a transform. Returns the copies."""
    out = []
    M = T(*off) @ Rz(rot) @ (S(1, -1, 1) if flip_y else Matrix.Identity(4))
    for ob in kit.objs:
        pn = ob.name.split("__")[0]
        if pn == prefix or pn.startswith(prefix + "."):
            c = ob.copy()
            c.data = ob.data
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = M @ ob.matrix_world
            out.append(c)
    return out


def render_views(kit, tag, views, target, radius, figure=None, res=(1280, 720), samples=28, checker=False, hide_originals=False, sun=(40, 38), ground=(0.30, 0.27, 0.16), lens=38):
    """views: list of (suffix, azimuth deg, elevation deg, distance factor). Writes PREV/<tag>_<suffix>.png"""
    sc = bpy.context.scene
    os.makedirs(PREV, exist_ok=True)
    for ob in list(sc.objects):
        if ob.type == "MESH" and "__" in ob.name:
            if hide_originals and ob in kit.objs:
                ob.hide_render = True
            else:
                ob.hide_render = False
            ob.data.materials.clear()
            ob.data.materials.append(_material(ob.name.split("__", 1)[1].split(".")[0], checker))
    if figure is not None:
        for f in (figure if isinstance(figure, list) else [figure]):
            human(sc, f[0], f[1])
    # ground
    g = bpy.data.objects.get("ground")
    if g is None:
        me = bpy.data.meshes.new("ground")
        me.from_pydata([(-150, -150, -0.02), (150, -150, -0.02), (150, 150, -0.02), (-150, 150, -0.02)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new("ground", me)
        sc.collection.objects.link(g)
        gm = bpy.data.materials.new("m_ground")
        gm.use_nodes = True
        gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = tuple(c ** 2.2 for c in ground) + (1,)
        gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
        g.data.materials.append(gm)
    # world + sun
    w = bpy.data.worlds.new("w") if sc.world is None else sc.world
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.55, 0.68, 0.90, 1)
    bg.inputs[1].default_value = 1.1
    if bpy.data.objects.get("sun") is None:
        ld = bpy.data.lights.new("sun", "SUN")
        ld.energy = 4.2
        ld.color = (1.0, 0.93, 0.82)
        ld.angle = math.radians(2.5)
        so = bpy.data.objects.new("sun", ld)
        sc.collection.objects.link(so)
    so = bpy.data.objects["sun"]
    elev, azim = math.radians(sun[0]), math.radians(sun[1])
    d = Vector((math.cos(elev) * math.sin(azim), math.cos(elev) * math.cos(azim), math.sin(elev)))  # direction TO the sun
    so.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = samples
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cd = bpy.data.cameras.new("cam")
        cd.lens = lens
        cd.clip_end = 600
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
    sc.camera = cam
    tgt = Vector(target)
    for suffix, az, el, df in views:
        a, e = math.radians(az), math.radians(el)
        dist = radius * df * 2.2
        cam.location = tgt + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(PREV, "%s_%s.png" % (tag, suffix))
        bpy.ops.render.render(write_still=True)
        print("PREVIEW", sc.render.filepath)


def kit_bounds(kit):
    """(centre, radius) of all kit objects in world space (for preview cameras)."""
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for ob in kit.objs:
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    c = (lo + hi) / 2
    return c, (hi - lo).length / 2


def rng(seed):
    return random.Random(seed)

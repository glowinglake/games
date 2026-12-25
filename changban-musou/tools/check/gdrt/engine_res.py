"""Hand-written engine classes: meshes, SurfaceTool, MultiMesh, materials, shaders, images, textures, gradients, curves, audio,
PackedScene, FastNoiseLite, Skeleton3D, Mutex/Thread/Semaphore, WorkerThreadPool."""
import math
import os
import struct

from . import config
from .errors import GDError
from . import obj as _obj
from .obj import Callable, Signal
from . import engine as E
from .engine import cls, register, API
from .singletons import err, tick_hooks, _instances as _sing_instances


def _vec():
    from . import vec
    return vec


def _xf():
    from . import xform
    return xform


def _cont():
    from . import containers
    return containers


def _col():
    from . import color
    return color


_Resource = cls("Resource")
_RefCounted = cls("RefCounted")
_Object = cls("Object")

# ----------------------------------------------------------------------------------------------------------------
# Meshes
# ----------------------------------------------------------------------------------------------------------------
ARRAY_VERTEX, ARRAY_NORMAL, ARRAY_TANGENT, ARRAY_COLOR, ARRAY_TEX_UV, ARRAY_TEX_UV2 = 0, 1, 2, 3, 4, 5
ARRAY_CUSTOM0, ARRAY_CUSTOM1, ARRAY_CUSTOM2, ARRAY_CUSTOM3 = 6, 7, 8, 9
ARRAY_BONES, ARRAY_WEIGHTS, ARRAY_INDEX, ARRAY_MAX = 10, 11, 12, 13


class Mesh(_Resource):
    _gd_native = "Mesh"

    def get_surface_count(self):
        return 0

    def get_aabb(self):
        return _vec().AABB()

    def surface_get_material(self, surf_idx):
        return None

    def surface_set_material(self, surf_idx, material):
        pass

    def get_faces(self):
        return _cont().PackedVector3Array()

    def create_outline(self, margin):
        return None

    def generate_triangle_mesh(self):
        return None


register("Mesh", Mesh)
_Mesh = Mesh


def _aabb_of(points):
    V = _vec()
    if not points:
        return V.AABB()
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    return V.AABB(V.Vector3(min(xs), min(ys), min(zs)), V.Vector3(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)))


class ArrayMesh(_Mesh):
    _gd_native = "ArrayMesh"

    def _gd_construct(self):
        _Mesh._gd_construct(self)
        d = self.__dict__
        d["_surfaces"] = []
        d["_custom_aabb"] = None
        d["blend_shape_mode"] = 1

    @property
    def custom_aabb(self):
        c = self.__dict__["_custom_aabb"]
        return c if c is not None else _vec().AABB()

    @custom_aabb.setter
    def custom_aabb(self, v):
        self.__dict__["_custom_aabb"] = v

    def get_custom_aabb(self):
        return self.custom_aabb

    def set_custom_aabb(self, v):
        self.custom_aabb = v

    def add_surface_from_arrays(self, primitive, arrays, blend_shapes=None, lods=None, flags=0):
        if len(arrays) != ARRAY_MAX:
            err("Invalid arrays: ARRAY_MAX elements are required (got %d)." % len(arrays))
            return
        verts = arrays[ARRAY_VERTEX]
        if verts is None or len(verts) == 0:
            err("Invalid array format for surface: the vertex array is empty or missing.")
            return
        n = len(verts)
        for idx, nm in ((ARRAY_NORMAL, "normal"), (ARRAY_COLOR, "color"), (ARRAY_TEX_UV, "uv"), (ARRAY_TEX_UV2, "uv2")):
            a = arrays[idx]
            if a is not None and len(a) != 0 and len(a) != n:
                err("Invalid array length for %s array (%d, expected %d)." % (nm, len(a), n))
                return
        t = arrays[ARRAY_TANGENT]
        if t is not None and len(t) != 0 and len(t) != n * 4:
            err("Invalid array length for the tangent array (%d, expected %d)." % (len(t), n * 4))
            return
        idx = arrays[ARRAY_INDEX]
        if idx is not None and len(idx) != 0:
            m = max(idx)
            if m >= n or min(idx) < 0:
                err("Index array contains an index (%d) out of bounds for %d vertices." % (m, n))
                return
        if primitive == 3 and (len(idx) if idx is not None and len(idx) else n) % 3 != 0:
            err("Invalid array: the triangle surface has a vertex/index count (%d) that is not a multiple of 3." % (len(idx) if idx is not None and len(idx) else n))
            return
        self.__dict__["_surfaces"].append({"prim": int(primitive), "arrays": arrays, "material": None, "name": "", "flags": flags})
        self.changed.emit()

    def get_surface_count(self):
        return len(self.__dict__["_surfaces"])

    def _s(self, i):
        s = self.__dict__["_surfaces"]
        if i < 0 or i >= len(s):
            err("Index surface = %d is out of bounds (surfaces.size() = %d)." % (i, len(s)))
            return None
        return s[i]

    def surface_get_arrays(self, surf_idx):
        s = self._s(surf_idx)
        return _cont().Array(s["arrays"]) if s is not None else _cont().Array()

    def surface_get_array_len(self, surf_idx):
        s = self._s(surf_idx)
        return len(s["arrays"][ARRAY_VERTEX]) if s is not None else 0

    def surface_get_array_index_len(self, surf_idx):
        s = self._s(surf_idx)
        if s is None:
            return 0
        i = s["arrays"][ARRAY_INDEX]
        return len(i) if i is not None else 0

    def surface_get_primitive_type(self, surf_idx):
        s = self._s(surf_idx)
        return s["prim"] if s is not None else 0

    def surface_set_material(self, surf_idx, material):
        s = self._s(surf_idx)
        if s is not None:
            s["material"] = material

    def surface_get_material(self, surf_idx):
        s = self._s(surf_idx)
        return s["material"] if s is not None else None

    def surface_set_name(self, surf_idx, name):
        s = self._s(surf_idx)
        if s is not None:
            s["name"] = str(name)

    def surface_get_name(self, surf_idx):
        s = self._s(surf_idx)
        return s["name"] if s is not None else ""

    def surface_find_by_name(self, name):
        for i, s in enumerate(self.__dict__["_surfaces"]):
            if s["name"] == str(name):
                return i
        return -1

    def surface_remove(self, surf_idx):
        s = self.__dict__["_surfaces"]
        if 0 <= surf_idx < len(s):
            del s[surf_idx]

    def clear_surfaces(self):
        del self.__dict__["_surfaces"][:]

    def get_blend_shape_count(self):
        return 0

    def get_aabb(self):
        c = self.__dict__["_custom_aabb"]
        if c is not None:
            return c
        pts = []
        for s in self.__dict__["_surfaces"]:
            pts.extend(s["arrays"][ARRAY_VERTEX])
        return _aabb_of(pts)

    def get_faces(self):
        out = _cont().PackedVector3Array()
        for s in self.__dict__["_surfaces"]:
            if s["prim"] != 3:
                continue
            v = s["arrays"][ARRAY_VERTEX]
            idx = s["arrays"][ARRAY_INDEX]
            if idx is not None and len(idx):
                for i in idx:
                    out.append(v[i])
            else:
                out.extend(v)
        return out

    def regen_normal_maps(self):
        pass

    def lightmap_unwrap(self, transform, texel_size):
        return 0

    def add_blend_shape(self, name):
        pass

    def clear_blend_shapes(self):
        pass


register("ArrayMesh", ArrayMesh)

_PrimMesh = Mesh


class PrimitiveMesh(_PrimMesh):
    _gd_native = "PrimitiveMesh"

    def get_surface_count(self):
        return 1

    def surface_get_material(self, surf_idx):
        return self.__dict__.get("material")

    def surface_set_material(self, surf_idx, material):
        self.__dict__["material"] = material

    def get_aabb(self):
        return self._gd_aabb()

    def _gd_native_name(self):
        for k in type(self).__mro__:
            n = k.__dict__.get("_gd_native")
            if n and n != "PrimitiveMesh":
                return n
        return None

    def _gd_geometry(self):
        from . import engine_prims
        return engine_prims.build(self, self._gd_native_name())

    def _gd_aabb(self):
        g = self._gd_geometry()
        V = _vec()
        if g is None or not g.p:
            return V.AABB()
        lo = [min(p[k] for p in g.p) for k in range(3)]
        hi = [max(p[k] for p in g.p) for k in range(3)]
        return V.AABB(V.Vector3(*lo), V.Vector3(*(hi[k] - lo[k] for k in range(3))))

    def get_mesh_arrays(self):
        C = _cont()
        V = _vec()
        g = self._gd_geometry()
        arrays = C.Array()
        for _ in range(13):
            arrays.append(None)
        if g is None:
            return arrays
        arrays[0] = C.PackedVector3Array([V.Vector3(*p) for p in g.p])
        arrays[1] = C.PackedVector3Array([V.Vector3(*n) for n in g.n])
        tang = C.PackedFloat32Array()
        for t in g.t:
            tang.extend([t[0], t[1], t[2], t[3]]) if hasattr(tang, "extend") else None
        arrays[2] = tang
        arrays[4] = C.PackedVector2Array([V.Vector2(*u) for u in g.uv])
        arrays[12] = C.PackedInt32Array(g.idx)
        return arrays

    def get_faces(self):
        C = _cont()
        V = _vec()
        g = self._gd_geometry()
        out = C.PackedVector3Array()
        if g is None:
            return out
        for k in g.idx:
            out.append(V.Vector3(*g.p[k]))
        return out


register("PrimitiveMesh", PrimitiveMesh)


def _V3(x, y, z):
    return _vec().Vector3(x, y, z)


def _prim(name, fn):
    base = cls(API.cls(name).parent)
    c = type(name, (base,), {"_gd_native": name, "_gd_aabb": fn, "__module__": "gdrt.engine"})
    return register(name, c)


def _gd_box(self):
    s = self.size
    return _vec().AABB(_V3(-s.x / 2, -s.y / 2, -s.z / 2), s)


def _gd_sphere(self):
    r = self.radius
    return _vec().AABB(_V3(-r, -self.height / 2, -r), _V3(2 * r, self.height, 2 * r))


def _gd_cyl(self):
    r = max(self.top_radius, self.bottom_radius)
    return _vec().AABB(_V3(-r, -self.height / 2, -r), _V3(2 * r, self.height, 2 * r))


def _gd_plane(self):
    s = self.size
    o = self.orientation
    off = self.center_offset
    if o == 0:      # FACE_X
        return _vec().AABB(_V3(off.x, -s.x / 2 + off.y, -s.y / 2 + off.z), _V3(0, s.x, s.y))
    if o == 1:      # FACE_Y
        return _vec().AABB(_V3(-s.x / 2 + off.x, off.y, -s.y / 2 + off.z), _V3(s.x, 0, s.y))
    return _vec().AABB(_V3(-s.x / 2 + off.x, -s.y / 2 + off.y, off.z), _V3(s.x, s.y, 0))


def _gd_quad(self):
    s = self.size
    off = self.center_offset
    return _vec().AABB(_V3(-s.x / 2 + off.x, -s.y / 2 + off.y, off.z), _V3(s.x, s.y, 0))


def _gd_capsule(self):
    r = self.radius
    return _vec().AABB(_V3(-r, -self.height / 2, -r), _V3(2 * r, self.height, 2 * r))


def _gd_torus(self):
    r = self.outer_radius
    return _vec().AABB(_V3(-r, -(r - self.inner_radius) / 2, -r), _V3(2 * r, r - self.inner_radius, 2 * r))


def _gd_prism(self):
    s = self.size
    return _vec().AABB(_V3(-s.x / 2, -s.y / 2, -s.z / 2), s)


for _n, _f in (("BoxMesh", _gd_box), ("SphereMesh", _gd_sphere), ("CylinderMesh", _gd_cyl), ("PlaneMesh", _gd_plane), ("QuadMesh", _gd_quad),
               ("CapsuleMesh", _gd_capsule), ("TorusMesh", _gd_torus), ("PrismMesh", _gd_prism)):
    if API.cls(_n) is not None:
        _prim(_n, _f)


# ----------------------------------------------------------------------------------------------------------------
# SurfaceTool
# ----------------------------------------------------------------------------------------------------------------
class SurfaceTool(_RefCounted):
    _gd_native = "SurfaceTool"

    def _gd_construct(self):
        _RefCounted._gd_construct(self)
        self._reset()

    def _reset(self):
        V = _vec()
        d = self.__dict__
        d["_prim"] = None
        d["_verts"] = []         # dicts
        d["_index"] = []
        d["_fmt"] = set()
        d["_cur"] = {"normal": V.Vector3(), "color": _col().Color(1.0, 1.0, 1.0, 1.0), "uv": V.Vector2(), "uv2": V.Vector2(),
                     "tangent": None, "sg": 0, "bones": None, "weights": None, "custom": [None] * 4}
        d["_material"] = None
        d["_skin_w"] = 4
        d["_custom_fmt"] = [None] * 4

    def begin(self, primitive):
        self._reset()
        self.__dict__["_prim"] = int(primitive)

    def clear(self):
        self._reset()

    def _need(self):
        if self.__dict__["_prim"] is None:
            err("Surface already begun/never begun: call begin() first.")
            return False
        return True

    def set_color(self, color):
        self.__dict__["_fmt"].add("color")
        self.__dict__["_cur"]["color"] = color

    def set_normal(self, normal):
        self.__dict__["_fmt"].add("normal")
        self.__dict__["_cur"]["normal"] = normal

    def set_tangent(self, tangent):
        self.__dict__["_fmt"].add("tangent")
        self.__dict__["_cur"]["tangent"] = tangent

    def set_uv(self, uv):
        self.__dict__["_fmt"].add("uv")
        self.__dict__["_cur"]["uv"] = uv

    def set_uv2(self, uv2):
        self.__dict__["_fmt"].add("uv2")
        self.__dict__["_cur"]["uv2"] = uv2

    def set_custom_format(self, channel_index, format):
        self.__dict__["_custom_fmt"][int(channel_index)] = int(format)

    def set_custom(self, channel_index, custom_color):
        self.__dict__["_fmt"].add("custom%d" % channel_index)
        self.__dict__["_cur"]["custom"][int(channel_index)] = custom_color

    def set_bones(self, bones):
        self.__dict__["_fmt"].add("bones")
        self.__dict__["_cur"]["bones"] = bones

    def set_weights(self, weights):
        self.__dict__["_fmt"].add("weights")
        self.__dict__["_cur"]["weights"] = weights

    def set_smooth_group(self, index):
        self.__dict__["_cur"]["sg"] = int(index)

    def set_skin_weight_count(self, count):
        self.__dict__["_skin_w"] = 8 if int(count) else 4

    def get_skin_weight_count(self):
        return self.__dict__["_skin_w"]

    def set_material(self, material):
        self.__dict__["_material"] = material

    def add_vertex(self, vertex):
        if not self._need():
            return
        d = self.__dict__
        c = d["_cur"]
        d["_verts"].append({"v": vertex, "normal": c["normal"], "color": c["color"], "uv": c["uv"], "uv2": c["uv2"], "tangent": c["tangent"],
                            "sg": c["sg"], "bones": c["bones"], "weights": c["weights"], "custom": list(c["custom"])})

    def add_index(self, index):
        if not self._need():
            return
        self.__dict__["_index"].append(int(index))

    def add_triangle_fan(self, vertices, uvs=None, colors=None, uv2s=None, normals=None, tangents=None):
        if not self._need():
            return
        if self.__dict__["_prim"] != 3:
            err("Primitive type must be PRIMITIVE_TRIANGLES.")
            return
        for i in range(1, len(vertices) - 1):
            for k in (0, i, i + 1):
                if uvs is not None and len(uvs) > k:
                    self.set_uv(uvs[k])
                if colors is not None and len(colors) > k:
                    self.set_color(colors[k])
                if uv2s is not None and len(uv2s) > k:
                    self.set_uv2(uv2s[k])
                if normals is not None and len(normals) > k:
                    self.set_normal(normals[k])
                self.add_vertex(vertices[k])

    def _tris(self):
        d = self.__dict__
        n = len(d["_index"]) if d["_index"] else len(d["_verts"])
        ids = d["_index"] if d["_index"] else list(range(len(d["_verts"])))
        return [(ids[i], ids[i + 1], ids[i + 2]) for i in range(0, n - n % 3, 3)]

    def generate_normals(self, flip=False):
        d = self.__dict__
        if d["_prim"] != 3:
            err("Generating normals is only supported for PRIMITIVE_TRIANGLES.")
            return
        V = _vec()
        verts = d["_verts"]
        d["_fmt"].add("normal")
        acc = {}
        faces = []
        for (a, b, c) in self._tris():
            p1, p2, p3 = verts[a]["v"], verts[b]["v"], verts[c]["v"]
            n = (p1 - p3).cross(p1 - p2)
            if n.length_squared() > 0:
                n = n.normalized()
            if flip:
                n = -n
            faces.append(((a, b, c), n))
            for i in (a, b, c):
                sg = verts[i]["sg"]
                if sg != -1:
                    k = (verts[i]["v"].x, verts[i]["v"].y, verts[i]["v"].z, sg)
                    acc[k] = acc.get(k, V.Vector3()) + n
        for (ids, n) in faces:
            for i in ids:
                sg = verts[i]["sg"]
                if sg == -1:
                    verts[i]["normal"] = n
                else:
                    k = (verts[i]["v"].x, verts[i]["v"].y, verts[i]["v"].z, sg)
                    s = acc[k]
                    verts[i]["normal"] = s.normalized() if s.length_squared() > 0 else n

    def generate_tangents(self):
        d = self.__dict__
        if d["_prim"] != 3:
            err("Generating tangents is only supported for PRIMITIVE_TRIANGLES.")
            return
        if "uv" not in d["_fmt"] or "normal" not in d["_fmt"]:
            err("Generating tangents requires normals and UVs.")
            return
        d["_fmt"].add("tangent")
        V = _vec()
        for v in d["_verts"]:
            v["tangent"] = V.Plane(1.0, 0.0, 0.0, 1.0)

    def index(self):
        d = self.__dict__
        seen = {}
        new_v = []
        ids = d["_index"] if d["_index"] else range(len(d["_verts"]))
        new_i = []

        def key(v):
            return (v["v"], v["normal"], v["color"], v["uv"], v["uv2"])
        for i in ids:
            v = d["_verts"][i]
            k = key(v)
            j = seen.get(k)
            if j is None:
                j = len(new_v)
                seen[k] = j
                new_v.append(v)
            new_i.append(j)
        d["_verts"] = new_v
        d["_index"] = new_i

    def deindex(self):
        d = self.__dict__
        if d["_index"]:
            d["_verts"] = [d["_verts"][i] for i in d["_index"]]
            d["_index"] = []

    def optimize_indices_for_cache(self):
        pass

    def get_aabb(self):
        return _aabb_of([v["v"] for v in self.__dict__["_verts"]])

    def create_from(self, existing, surface):
        self._reset()
        d = self.__dict__
        arrays = existing.surface_get_arrays(surface)
        d["_prim"] = existing.surface_get_primitive_type(surface)
        self._load_arrays(arrays)
        d["_material"] = existing.surface_get_material(surface)

    def create_from_arrays(self, arrays, primitive_type=3):
        self._reset()
        if len(arrays) <= ARRAY_VERTEX or arrays[ARRAY_VERTEX] is None:
            err("Invalid arrays: the vertex array is missing.")
            return
        self.__dict__["_prim"] = int(primitive_type)
        self._load_arrays(arrays)

    def _load_arrays(self, arrays):
        d = self.__dict__
        V = _vec()
        verts = arrays[ARRAY_VERTEX]
        for i, p in enumerate(verts):
            rec = {"v": p, "normal": V.Vector3(), "color": _col().Color(1.0, 1.0, 1.0, 1.0), "uv": V.Vector2(), "uv2": V.Vector2(), "tangent": None, "sg": 0,
                   "bones": None, "weights": None, "custom": [None] * 4}
            for idx, key, nm in ((ARRAY_NORMAL, "normal", "normal"), (ARRAY_COLOR, "color", "color"), (ARRAY_TEX_UV, "uv", "uv"), (ARRAY_TEX_UV2, "uv2", "uv2")):
                a = arrays[idx]
                if a is not None and len(a):
                    rec[key] = a[i]
                    d["_fmt"].add(nm)
            d["_verts"].append(rec)
        idx = arrays[ARRAY_INDEX]
        if idx is not None and len(idx):
            d["_index"] = list(idx)

    def append_from(self, existing, surface, transform):
        d = self.__dict__
        arrays = existing.surface_get_arrays(surface)
        base = len(d["_verts"])
        tmp = SurfaceTool()
        tmp.__dict__["_prim"] = existing.surface_get_primitive_type(surface)
        tmp._load_arrays(arrays)
        for v in tmp.__dict__["_verts"]:
            v = dict(v)
            v["v"] = transform.xform(v["v"])
            v["normal"] = transform.basis.xform(v["normal"]).normalized() if v["normal"].length_squared() > 0 else v["normal"]
            d["_verts"].append(v)
        d["_fmt"] |= tmp.__dict__["_fmt"]
        if d["_prim"] is None:
            d["_prim"] = tmp.__dict__["_prim"]
        if tmp.__dict__["_index"]:
            if not d["_index"] and base:
                d["_index"] = list(range(base))
            d["_index"].extend(base + i for i in tmp.__dict__["_index"])
        elif d["_index"]:
            d["_index"].extend(range(base, len(d["_verts"])))

    def commit_to_arrays(self):
        d = self.__dict__
        C = _cont()
        V = _vec()
        arr = C.Array([None] * ARRAY_MAX)
        verts = d["_verts"]
        if not verts:
            return arr
        arr[ARRAY_VERTEX] = C.PackedVector3Array([v["v"] for v in verts])
        if "normal" in d["_fmt"]:
            arr[ARRAY_NORMAL] = C.PackedVector3Array([v["normal"] for v in verts])
        if "tangent" in d["_fmt"]:
            t = C.PackedFloat32Array()
            for v in verts:
                p = v["tangent"]
                if p is None:
                    t.extend((0.0, 0.0, 0.0, 1.0))
                else:
                    t.extend((p.x, p.y, p.z, getattr(p, "d", 1.0)))
            arr[ARRAY_TANGENT] = t
        if "color" in d["_fmt"]:
            arr[ARRAY_COLOR] = C.PackedColorArray([v["color"] for v in verts])
        if "uv" in d["_fmt"]:
            arr[ARRAY_TEX_UV] = C.PackedVector2Array([v["uv"] for v in verts])
        if "uv2" in d["_fmt"]:
            arr[ARRAY_TEX_UV2] = C.PackedVector2Array([v["uv2"] for v in verts])
        if d["_index"]:
            arr[ARRAY_INDEX] = C.PackedInt32Array(d["_index"])
        return arr

    def commit(self, existing=None, flags=0):
        d = self.__dict__
        if d["_prim"] is None:
            err("Condition \"!begun\" is true.")
            return None
        mesh = existing if existing is not None else ArrayMesh()
        arr = self.commit_to_arrays()
        if arr[ARRAY_VERTEX] is None:
            return mesh if existing is not None else mesh
        before = mesh.get_surface_count()
        mesh.add_surface_from_arrays(d["_prim"], arr, None, None, flags)
        if d["_material"] is not None and mesh.get_surface_count() > before:
            mesh.surface_set_material(mesh.get_surface_count() - 1, d["_material"])
        self._reset()
        return mesh


register("SurfaceTool", SurfaceTool)


# ----------------------------------------------------------------------------------------------------------------
# MultiMesh
# ----------------------------------------------------------------------------------------------------------------
class MultiMesh(_Resource):
    _gd_native = "MultiMesh"

    def _gd_construct(self):
        _Resource._gd_construct(self)
        d = self.__dict__
        d["_count"] = 0
        d["_fmt3d"] = 1
        d["_colors"] = False
        d["_custom"] = False
        d["_buf"] = _cont().PackedFloat32Array()
        d["_vis"] = -1
        d["mesh"] = None
        d["_aabb"] = None

    def _stride(self):
        d = self.__dict__
        return (12 if d["_fmt3d"] == 1 else 8) + (4 if d["_colors"] else 0) + (4 if d["_custom"] else 0)

    def _realloc(self):
        d = self.__dict__
        d["_buf"] = _cont().PackedFloat32Array([0.0] * (d["_count"] * self._stride()))
        # identity transforms like Godot's default (zero scale until set): Godot leaves them zero-initialised
        s = self._stride()
        for i in range(d["_count"]):
            o = i * s
            if d["_fmt3d"] == 1:
                d["_buf"][o + 0] = 1.0
                d["_buf"][o + 5] = 1.0
                d["_buf"][o + 10] = 1.0
            else:
                d["_buf"][o + 0] = 1.0
                d["_buf"][o + 5] = 1.0
        if d["_colors"]:
            tb = 12 if d["_fmt3d"] == 1 else 8
            for i in range(d["_count"]):
                for k in range(4):
                    d["_buf"][i * s + tb + k] = 1.0

    @property
    def instance_count(self):
        return self.__dict__["_count"]

    @instance_count.setter
    def instance_count(self, n):
        self.set_instance_count(n)

    def set_instance_count(self, count):
        count = int(count)
        if count < 0:
            raise GDError("Instance count must be 0 or greater.")
        self.__dict__["_count"] = count
        if self.__dict__["_vis"] > count:
            self.__dict__["_vis"] = -1
        self._realloc()

    def get_instance_count(self):
        return self.__dict__["_count"]

    @property
    def transform_format(self):
        return 1 if self.__dict__["_fmt3d"] == 1 else 0

    @transform_format.setter
    def transform_format(self, v):
        self.set_transform_format(v)

    def set_transform_format(self, f):
        d = self.__dict__
        if d["_count"] != 0:
            raise GDError("Instance count must be 0 to change the transform format.")
        d["_fmt3d"] = 1 if int(f) == 1 else 0

    def get_transform_format(self):
        return self.transform_format

    @property
    def use_colors(self):
        return self.__dict__["_colors"]

    @use_colors.setter
    def use_colors(self, v):
        self.set_use_colors(v)

    def set_use_colors(self, e):
        d = self.__dict__
        if d["_count"] != 0:
            raise GDError("Instance count must be 0 to change whether colors are used.")
        d["_colors"] = bool(e)

    def is_using_colors(self):
        return self.__dict__["_colors"]

    @property
    def use_custom_data(self):
        return self.__dict__["_custom"]

    @use_custom_data.setter
    def use_custom_data(self, v):
        self.set_use_custom_data(v)

    def set_use_custom_data(self, e):
        d = self.__dict__
        if d["_count"] != 0:
            raise GDError("Instance count must be 0 to change whether custom data is used.")
        d["_custom"] = bool(e)

    def is_using_custom_data(self):
        return self.__dict__["_custom"]

    @property
    def visible_instance_count(self):
        return self.__dict__["_vis"]

    @visible_instance_count.setter
    def visible_instance_count(self, v):
        self.__dict__["_vis"] = int(v)

    def set_visible_instance_count(self, c):
        self.__dict__["_vis"] = int(c)

    def get_visible_instance_count(self):
        return self.__dict__["_vis"]

    @property
    def buffer(self):
        return self.__dict__["_buf"]

    @buffer.setter
    def buffer(self, v):
        self.set_buffer(v)

    def set_buffer(self, buffer):
        d = self.__dict__
        if len(buffer) != d["_count"] * self._stride():
            raise GDError("Condition \"p_buffer.size() != (multimesh->instances * (int)multimesh->stride_cache)\" is true.")
        d["_buf"] = _cont().PackedFloat32Array(buffer)

    def get_buffer(self):
        return self.__dict__["_buf"]

    def _chk(self, i):
        c = self.__dict__["_count"]
        if i < 0 or i >= c:
            err("Index p_index = %d is out of bounds (multimesh->instances = %d)." % (i, c))
            return False
        return True

    def set_instance_transform(self, instance, transform):
        d = self.__dict__
        if not self._chk(instance):
            return
        if d["_fmt3d"] != 1:
            err("Condition \"multimesh->transform_format != RS::MULTIMESH_TRANSFORM_3D\" is true.")
            return
        o = instance * self._stride()
        b = d["_buf"]
        bs = transform.basis
        og = transform.origin
        b[o + 0], b[o + 1], b[o + 2], b[o + 3] = bs.x.x, bs.y.x, bs.z.x, og.x
        b[o + 4], b[o + 5], b[o + 6], b[o + 7] = bs.x.y, bs.y.y, bs.z.y, og.y
        b[o + 8], b[o + 9], b[o + 10], b[o + 11] = bs.x.z, bs.y.z, bs.z.z, og.z

    def get_instance_transform(self, instance):
        d = self.__dict__
        V = _vec()
        if not self._chk(instance) or d["_fmt3d"] != 1:
            return _xf().Transform3D()
        o = instance * self._stride()
        b = d["_buf"]
        bas = _xf().Basis(V.Vector3(b[o], b[o + 4], b[o + 8]), V.Vector3(b[o + 1], b[o + 5], b[o + 9]), V.Vector3(b[o + 2], b[o + 6], b[o + 10]))
        return _xf().Transform3D(bas, V.Vector3(b[o + 3], b[o + 7], b[o + 11]))

    def set_instance_transform_2d(self, instance, transform):
        d = self.__dict__
        if not self._chk(instance):
            return
        o = instance * self._stride()
        b = d["_buf"]
        c = transform.columns if hasattr(transform, "columns") else (transform.x, transform.y, transform.origin)
        b[o + 0], b[o + 1], b[o + 3] = c[0].x, c[1].x, c[2].x
        b[o + 4], b[o + 5], b[o + 7] = c[0].y, c[1].y, c[2].y

    def get_instance_transform_2d(self, instance):
        return _xf().Transform2D()

    def set_instance_color(self, instance, color):
        d = self.__dict__
        if not self._chk(instance):
            return
        if not d["_colors"]:
            err("Instance colors are not enabled: set use_colors = true before instance_count.")
            return
        o = instance * self._stride() + (12 if d["_fmt3d"] == 1 else 8)
        d["_buf"][o:o + 4] = [color.r, color.g, color.b, color.a]

    def get_instance_color(self, instance):
        d = self.__dict__
        if not self._chk(instance) or not d["_colors"]:
            return _col().Color()
        o = instance * self._stride() + (12 if d["_fmt3d"] == 1 else 8)
        b = d["_buf"]
        return _col().Color(b[o], b[o + 1], b[o + 2], b[o + 3])

    def set_instance_custom_data(self, instance, custom_data):
        d = self.__dict__
        if not self._chk(instance):
            return
        if not d["_custom"]:
            err("Instance custom data is not enabled: set use_custom_data = true before instance_count.")
            return
        o = instance * self._stride() + (12 if d["_fmt3d"] == 1 else 8) + (4 if d["_colors"] else 0)
        d["_buf"][o:o + 4] = [custom_data.r, custom_data.g, custom_data.b, custom_data.a]

    def get_instance_custom_data(self, instance):
        d = self.__dict__
        if not self._chk(instance) or not d["_custom"]:
            return _col().Color()
        o = instance * self._stride() + (12 if d["_fmt3d"] == 1 else 8) + (4 if d["_colors"] else 0)
        b = d["_buf"]
        return _col().Color(b[o], b[o + 1], b[o + 2], b[o + 3])

    def get_aabb(self):
        d = self.__dict__
        m = d.get("mesh")
        if m is None or d["_count"] == 0:
            return _vec().AABB()
        pts = []
        base = m.get_aabb()
        for i in range(d["_count"]):
            t = self.get_instance_transform(i)
            pts.append(t.xform(base.position))
            pts.append(t.xform(base.position + base.size))
        return _aabb_of(pts)

    def reset_instance_physics_interpolation(self, instance):
        pass


register("MultiMesh", MultiMesh)

# ----------------------------------------------------------------------------------------------------------------
# Shader, ShaderMaterial
# ----------------------------------------------------------------------------------------------------------------


class Shader(_Resource):
    _gd_native = "Shader"

    def _gd_construct(self):
        _Resource._gd_construct(self)
        self.__dict__["code"] = ""
        self.__dict__["_defaults"] = {}

    @property
    def code(self):
        return self.__dict__["code"]

    @code.setter
    def code(self, v):
        self.__dict__["code"] = str(v)
        self.changed.emit()

    def set_code(self, code):
        self.code = code

    def get_code(self):
        return self.code

    def get_mode(self):
        import re
        m = re.search(r"shader_type\s+(\w+)", self.__dict__["code"])
        return {"spatial": 0, "canvas_item": 1, "particles": 2, "sky": 3, "fog": 4}.get(m.group(1) if m else "", 0)

    def uniform_names(self):
        import re
        return re.findall(r"^\s*(?:global\s+|instance\s+)?uniform\s+\w+\s+(\w+)", self.__dict__["code"], re.M)

    def get_shader_uniform_list(self, get_groups=False):
        from .containers import Array, Dictionary
        return Array([Dictionary({"name": n, "type": 0}) for n in self.uniform_names()])

    def set_default_texture_parameter(self, name, texture, index=0):
        self.__dict__["_defaults"][str(name)] = texture

    def get_default_texture_parameter(self, name, index=0):
        return self.__dict__["_defaults"].get(str(name))


register("Shader", Shader)
_Material = cls("Material")


class ShaderMaterial(_Material):
    _gd_native = "ShaderMaterial"

    def _gd_construct(self):
        _Material._gd_construct(self)
        self.__dict__["_params"] = {}
        self.__dict__["shader"] = None

    def set_shader_parameter(self, param, value):
        d = self.__dict__
        n = str(param)
        d["_params"][n] = value
        sh = d.get("shader")
        if sh is not None and hasattr(sh, "uniform_names"):
            names = sh.uniform_names()
            if names and n not in names:
                E.warnings.append("ShaderMaterial.set_shader_parameter: shader %s has no uniform '%s'" % (sh.resource_path or "<inline>", n))

    def get_shader_parameter(self, param):
        d = self.__dict__
        n = str(param)
        if n in d["_params"]:
            return d["_params"][n]
        return None

    def property_can_revert(self, name):
        return False

    def property_get_revert(self, name):
        return None

    def _gd_has_property(self, name):
        return str(name).startswith("shader_parameter/")

    def get(self, property):
        p = str(property)
        if p.startswith("shader_parameter/"):
            return self.__dict__["_params"].get(p[17:])
        return _Material.get(self, property)

    def set(self, property, value):
        p = str(property)
        if p.startswith("shader_parameter/"):
            self.set_shader_parameter(p[17:], value)
            return None
        return _Material.set(self, property, value)


register("ShaderMaterial", ShaderMaterial)


# ----------------------------------------------------------------------------------------------------------------
# Images and textures
# ----------------------------------------------------------------------------------------------------------------
FORMAT_L8, FORMAT_LA8, FORMAT_R8, FORMAT_RG8, FORMAT_RGB8, FORMAT_RGBA8 = 0, 1, 2, 3, 4, 5
FORMAT_RF, FORMAT_RGF, FORMAT_RGBF, FORMAT_RGBAF = 9, 10, 11, 12
_CH = {0: 1, 1: 2, 2: 1, 3: 2, 4: 3, 5: 4, 6: 4, 7: 3, 8: 1, 9: 1, 10: 2, 11: 3, 12: 4, 13: 1, 14: 2, 15: 3, 16: 4, 17: 3}
_BYTES_PER_CH = {FORMAT_RF: 4, FORMAT_RGF: 4, FORMAT_RGBF: 4, FORMAT_RGBAF: 4}


def _np():
    import numpy
    return numpy


class Image(_Resource):
    _gd_native = "Image"

    def _gd_construct(self):
        _Resource._gd_construct(self)
        d = self.__dict__
        d["_w"] = 0
        d["_h"] = 0
        d["_fmt"] = 5
        d["_px"] = None

    def _alloc(self, w, h, fmt):
        d = self.__dict__
        np = _np()
        d["_w"], d["_h"], d["_fmt"] = int(w), int(h), int(fmt)
        d["_px"] = np.zeros((int(h), int(w), 4), dtype=np.float32)
        if _CH.get(int(fmt), 4) < 4:
            d["_px"][..., 3] = 1.0

    @staticmethod
    def create(width, height, use_mipmaps, format):
        im = Image()
        if width <= 0 or height <= 0:
            err("Condition \"p_width <= 0\" is true.") if width <= 0 else err("Condition \"p_height <= 0\" is true.")
            return im
        im._alloc(width, height, format)
        return im

    @staticmethod
    def create_empty(width, height, use_mipmaps, format):
        return Image.create(width, height, use_mipmaps, format)

    @staticmethod
    def create_from_data(width, height, use_mipmaps, format, data):
        im = Image()
        im._alloc(width, height, format)
        im._load_bytes(bytes(data))
        return im

    def _load_bytes(self, raw):
        d = self.__dict__
        np = _np()
        fmt = d["_fmt"]
        ch = _CH.get(fmt, 4)
        if fmt in _BYTES_PER_CH:
            need = d["_w"] * d["_h"] * ch * 4
            arr = np.frombuffer(raw[:need], dtype=np.float32)
        else:
            need = d["_w"] * d["_h"] * ch
            arr = np.frombuffer(raw[:need], dtype=np.uint8).astype(np.float32) / 255.0
        if arr.size != d["_h"] * d["_w"] * ch:
            err("Image data size mismatch: expected %d values, got %d." % (d["_h"] * d["_w"] * ch, arr.size))
            return
        arr = arr.reshape(d["_h"], d["_w"], ch)
        px = d["_px"]
        if ch == 1:
            if fmt in (FORMAT_L8,):
                px[..., 0] = px[..., 1] = px[..., 2] = arr[..., 0]
            else:
                px[..., 0] = arr[..., 0]
        elif ch == 2:
            if fmt == FORMAT_LA8:
                px[..., 0] = px[..., 1] = px[..., 2] = arr[..., 0]
                px[..., 3] = arr[..., 1]
            else:
                px[..., 0:2] = arr
        else:
            px[..., 0:ch] = arr

    @staticmethod
    def load_from_file(path):
        loader = _obj.loader_module()
        im = loader.load_image(str(path))
        return im

    def load(self, path):
        loader = _obj.loader_module()
        im = loader.load_image(str(path))
        if im is None:
            return 7
        d = self.__dict__
        d.update({k: v for k, v in im.__dict__.items() if k in ("_w", "_h", "_fmt", "_px")})
        return 0

    def get_width(self):
        return self.__dict__["_w"]

    def get_height(self):
        return self.__dict__["_h"]

    def get_size(self):
        return _vec().Vector2i(self.__dict__["_w"], self.__dict__["_h"])

    def get_format(self):
        return self.__dict__["_fmt"]

    def is_empty(self):
        return self.__dict__["_px"] is None or self.__dict__["_w"] == 0

    def has_mipmaps(self):
        return False

    def generate_mipmaps(self, renormalize=False):
        return 0

    def get_mipmap_count(self):
        return 0

    def _check_xy(self, x, y):
        d = self.__dict__
        if not (0 <= x < d["_w"] and 0 <= y < d["_h"]):
            err("Index x = %d is out of bounds (width = %d)." % (x, d["_w"]) if not (0 <= x < d["_w"]) else
                "Index y = %d is out of bounds (height = %d)." % (y, d["_h"]))
            return False
        return True

    def set_pixel(self, x, y, color):
        d = self.__dict__
        if d["_px"] is None or not self._check_xy(x, y):
            return
        d["_px"][y, x] = (color.r, color.g, color.b, color.a)

    def set_pixelv(self, point, color):
        self.set_pixel(point.x, point.y, color)

    def get_pixel(self, x, y):
        d = self.__dict__
        if d["_px"] is None or not self._check_xy(x, y):
            return _col().Color(0.0, 0.0, 0.0, 1.0)
        p = d["_px"][y, x]
        return _col().Color(float(p[0]), float(p[1]), float(p[2]), float(p[3]))

    def get_pixelv(self, point):
        return self.get_pixel(point.x, point.y)

    def fill(self, color):
        d = self.__dict__
        if d["_px"] is not None:
            d["_px"][...] = (color.r, color.g, color.b, color.a)

    def fill_rect(self, rect, color):
        d = self.__dict__
        if d["_px"] is None:
            return
        x0, y0 = max(0, int(rect.position.x)), max(0, int(rect.position.y))
        x1, y1 = min(d["_w"], int(rect.position.x + rect.size.x)), min(d["_h"], int(rect.position.y + rect.size.y))
        if x1 > x0 and y1 > y0:
            d["_px"][y0:y1, x0:x1] = (color.r, color.g, color.b, color.a)

    def blit_rect(self, src, src_rect, dst):
        d = self.__dict__
        s = src.__dict__
        x0, y0 = int(src_rect.position.x), int(src_rect.position.y)
        w, h = int(src_rect.size.x), int(src_rect.size.y)
        dx, dy = int(dst.x), int(dst.y)
        for yy in range(h):
            for xx in range(w):
                if 0 <= x0 + xx < s["_w"] and 0 <= y0 + yy < s["_h"] and 0 <= dx + xx < d["_w"] and 0 <= dy + yy < d["_h"]:
                    d["_px"][dy + yy, dx + xx] = s["_px"][y0 + yy, x0 + xx]

    def resize(self, width, height, interpolation=1):
        d = self.__dict__
        np = _np()
        if d["_px"] is None:
            return
        ys = (np.arange(int(height)) * d["_h"] / int(height)).astype(int)
        xs = (np.arange(int(width)) * d["_w"] / int(width)).astype(int)
        d["_px"] = d["_px"][ys][:, xs].copy()
        d["_w"], d["_h"] = int(width), int(height)

    def get_region(self, region):
        im = Image()
        if self.__dict__["_px"] is None or region.size.x <= 0 or region.size.y <= 0:
            err("Condition \"region.size.x <= 0 || region.size.y <= 0\" is true." if self.__dict__["_px"] is not None else "The image is empty.")
            return im
        x0, y0 = int(region.position.x), int(region.position.y)
        w, h = int(region.size.x), int(region.size.y)
        im._alloc(w, h, self.__dict__["_fmt"])
        im.__dict__["_px"][...] = self.__dict__["_px"][y0:y0 + h, x0:x0 + w]
        return im

    def duplicate(self, subresources=False):
        im = Image()
        d = self.__dict__
        im.__dict__.update({"_w": d["_w"], "_h": d["_h"], "_fmt": d["_fmt"], "_px": None if d["_px"] is None else d["_px"].copy()})
        return im

    def convert(self, format):
        self.__dict__["_fmt"] = int(format)

    def flip_x(self):
        d = self.__dict__
        if d["_px"] is not None:
            d["_px"] = d["_px"][:, ::-1].copy()

    def flip_y(self):
        d = self.__dict__
        if d["_px"] is not None:
            d["_px"] = d["_px"][::-1].copy()

    def get_data(self):
        d = self.__dict__
        np = _np()
        C = _cont()
        if d["_px"] is None:
            return C.PackedByteArray()
        fmt = d["_fmt"]
        ch = _CH.get(fmt, 4)
        px = d["_px"]
        if fmt in _BYTES_PER_CH:
            return C.PackedByteArray(px[..., :ch].astype(np.float32).tobytes())
        if fmt == FORMAT_LA8:
            a = np.stack([px[..., 0], px[..., 3]], axis=-1)
        elif fmt == FORMAT_L8:
            a = px[..., 0:1]
        else:
            a = px[..., :ch]
        return C.PackedByteArray(np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8).tobytes())

    @property
    def data(self):
        from .containers import Dictionary
        d = self.__dict__
        return Dictionary({"width": d["_w"], "height": d["_h"], "mipmaps": False, "format": "RGBA8", "data": self.get_data()})

    def save_png(self, path):
        self.__dict__.setdefault("_saved", []).append(str(path))
        return 0

    def save_jpg(self, path, quality=0.75):
        return self.save_png(path)

    def save_exr(self, path, grayscale=False):
        return self.save_png(path)

    def save_webp(self, path, lossy=False, quality=0.75):
        return self.save_png(path)

    def get_used_rect(self):
        return _vec().Rect2i(0, 0, self.__dict__["_w"], self.__dict__["_h"])

    def srgb_to_linear(self):
        pass

    def linear_to_srgb(self):
        pass

    def bump_map_to_normal_map(self, bump_scale=1.0):
        pass

    def rotate_90(self, direction):
        pass

    def compress(self, mode, source=0, astc_format=0):
        return 0

    def decompress(self):
        return 0

    def is_compressed(self):
        return False

    def adjust_bcs(self, brightness, contrast, saturation):
        pass

    def premultiply_alpha(self):
        pass

    def fix_alpha_edges(self):
        pass

    def is_invisible(self):
        px = self.__dict__["_px"]
        return px is None or float(px[..., 3].max()) == 0.0

    def detect_alpha(self):
        px = self.__dict__["_px"]
        if px is None:
            return 0
        a = px[..., 3]
        if float(a.min()) >= 1.0:
            return 0
        return 2 if float(a.max()) <= 0.0 or bool(((a > 0) & (a < 1)).any()) else 1


register("Image", Image)
_Texture2D = cls("Texture")


class Texture2D(_Texture2D):
    _gd_native = "Texture2D"

    def get_width(self):
        return int(self.__dict__.get("_tw", 0))

    def get_height(self):
        return int(self.__dict__.get("_th", 0))

    def get_size(self):
        V = _vec()
        return V.Vector2(float(self.get_width()), float(self.get_height()))

    def has_alpha(self):
        return True

    def get_image(self):
        return self.__dict__.get("_image")

    def get_rid(self):
        return _Resource.get_rid(self)

    def draw(self, canvas_item, pos, modulate=None, transpose=False):
        pass

    def draw_rect(self, canvas_item, rect, tile, modulate=None, transpose=False):
        pass

    def is_pixel_opaque(self, x, y):
        return True

    def create_placeholder(self):
        return self


register("Texture2D", Texture2D)
_T2 = Texture2D


class ImageTexture(_T2):
    _gd_native = "ImageTexture"

    @staticmethod
    def create_from_image(image):
        if image is None or image.is_empty():
            err("Condition \"p_image.is_null()\" is true.") if image is None else err("Invalid image: the image is empty.")
            return None
        t = ImageTexture()
        d = t.__dict__
        d["_image"] = image
        d["_tw"], d["_th"] = image.get_width(), image.get_height()
        return t

    def set_image(self, image):
        d = self.__dict__
        d["_image"] = image
        d["_tw"], d["_th"] = image.get_width(), image.get_height()

    def update(self, image):
        self.set_image(image)

    def get_format(self):
        im = self.__dict__.get("_image")
        return im.get_format() if im is not None else 0

    def set_size_override(self, size):
        pass


register("ImageTexture", ImageTexture)


def _tex_subclass(name, w=64, h=64):
    info = API.cls(name)
    base = cls(info.parent) if info is not None else None
    if base is None:
        return None
    c = type(name, (base,), {"_gd_native": name, "__module__": "gdrt.engine"})
    c.get_width = lambda self: int(self.__dict__.get("_tw", w) or w) if name not in ("NoiseTexture2D",) else int(self.__dict__.get("width", 512))
    c.get_height = lambda self: int(self.__dict__.get("_th", h) or h) if name not in ("NoiseTexture2D",) else int(self.__dict__.get("height", 512))
    return register(name, c)


for _tn in ("CompressedTexture2D", "PortableCompressedTexture2D", "AtlasTexture", "CanvasTexture", "PlaceholderTexture2D"):
    if API.cls(_tn) is not None:
        _tex_subclass(_tn)

def _gt_size(name, wkey, hkey, wdef, hdef):
    base = cls(API.cls(name).parent)

    def gw(self):
        return int(self.__dict__.get(wkey, wdef))

    def gh(self):
        return int(self.__dict__.get(hkey, hdef)) if hkey else 1
    c = type(name, (base,), {"_gd_native": name, "get_width": gw, "get_height": gh, "__module__": "gdrt.engine"})
    return register(name, c)


for _spec in (("GradientTexture1D", "width", None, 256, 1), ("GradientTexture2D", "width", "height", 64, 64),
              ("NoiseTexture2D", "width", "height", 512, 512), ("CurveTexture", "width", None, 256, 1)):
    if API.cls(_spec[0]) is not None:
        _gt_size(*_spec)


# ----------------------------------------------------------------------------------------------------------------
# Gradient, Curve
# ----------------------------------------------------------------------------------------------------------------
class Gradient(_Resource):
    _gd_native = "Gradient"

    def _gd_construct(self):
        _Resource._gd_construct(self)
        C = _cont()
        d = self.__dict__
        d["_offs"] = [0.0, 1.0]
        d["_cols"] = [_col().Color(0.0, 0.0, 0.0, 1.0), _col().Color(1.0, 1.0, 1.0, 1.0)]
        d["interpolation_mode"] = 0
        d["interpolation_color_space"] = 0

    @property
    def offsets(self):
        return _cont().PackedFloat32Array(self.__dict__["_offs"])

    @offsets.setter
    def offsets(self, v):
        d = self.__dict__
        d["_offs"] = [float(x) for x in v]
        while len(d["_cols"]) < len(d["_offs"]):
            d["_cols"].append(_col().Color(0.0, 0.0, 0.0, 1.0))
        del d["_cols"][len(d["_offs"]):]

    @property
    def colors(self):
        return _cont().PackedColorArray(self.__dict__["_cols"])

    @colors.setter
    def colors(self, v):
        d = self.__dict__
        d["_cols"] = list(v)
        while len(d["_offs"]) < len(d["_cols"]):
            d["_offs"].append(1.0)
        del d["_offs"][len(d["_cols"]):]

    def get_offsets(self):
        return self.offsets

    def set_offsets(self, v):
        self.offsets = v

    def get_colors(self):
        return self.colors

    def set_colors(self, v):
        self.colors = v

    def add_point(self, offset, color):
        d = self.__dict__
        offset = float(offset)
        i = 0
        while i < len(d["_offs"]) and d["_offs"][i] <= offset:
            i += 1
        d["_offs"].insert(i, offset)
        d["_cols"].insert(i, color)

    def remove_point(self, point):
        d = self.__dict__
        if len(d["_offs"]) <= 1 or not (0 <= point < len(d["_offs"])):
            err("Gradient must keep at least one point.")
            return
        del d["_offs"][point]
        del d["_cols"][point]

    def get_point_count(self):
        return len(self.__dict__["_offs"])

    def set_offset(self, point, offset):
        d = self.__dict__
        if not (0 <= point < len(d["_offs"])):
            err("Index point = %d is out of bounds." % point)
            return
        d["_offs"][point] = float(offset)

    def get_offset(self, point):
        d = self.__dict__
        if not (0 <= point < len(d["_offs"])):
            err("Index point = %d is out of bounds." % point)
            return 0.0
        return d["_offs"][point]

    def set_color(self, point, color):
        d = self.__dict__
        if not (0 <= point < len(d["_cols"])):
            err("Index point = %d is out of bounds." % point)
            return
        d["_cols"][point] = color

    def get_color(self, point):
        d = self.__dict__
        if not (0 <= point < len(d["_cols"])):
            err("Index point = %d is out of bounds." % point)
            return _col().Color()
        return d["_cols"][point]

    def reverse(self):
        d = self.__dict__
        d["_offs"] = [1.0 - o for o in reversed(d["_offs"])]
        d["_cols"] = list(reversed(d["_cols"]))

    def sample(self, offset):
        d = self.__dict__
        offs, cols = d["_offs"], d["_cols"]
        offset = float(offset)
        if not offs:
            return _col().Color()
        if offset <= offs[0]:
            return cols[0]
        if offset >= offs[-1]:
            return cols[-1]
        i = 0
        while i + 1 < len(offs) and offs[i + 1] < offset:
            i += 1
        if d["interpolation_mode"] == 1:
            return cols[i] if offset < offs[i + 1] else cols[i + 1]
        a, b = offs[i], offs[i + 1]
        t = (offset - a) / (b - a) if b != a else 0.0
        return cols[i].lerp(cols[i + 1], t)


register("Gradient", Gradient)


class Curve(_Resource):
    _gd_native = "Curve"
    _gd_signals = {"range_changed": 0, "domain_changed": 0}

    def _gd_construct(self):
        _Resource._gd_construct(self)
        d = self.__dict__
        d["_pts"] = []     # [x, y, left_tangent, right_tangent, left_mode, right_mode]
        d["min_value"] = 0.0
        d["max_value"] = 1.0
        d["min_domain"] = 0.0
        d["max_domain"] = 1.0
        d["bake_resolution"] = 100

    @property
    def point_count(self):
        return len(self.__dict__["_pts"])

    @point_count.setter
    def point_count(self, n):
        self.set_point_count(n)

    def set_point_count(self, count):
        p = self.__dict__["_pts"]
        while len(p) < count:
            p.append([1.0, 0.0, 0.0, 0.0, 0, 0])
        del p[count:]

    def get_point_count(self):
        return len(self.__dict__["_pts"])

    def add_point(self, position, left_tangent=0.0, right_tangent=0.0, left_mode=0, right_mode=0):
        p = self.__dict__["_pts"]
        i = 0
        while i < len(p) and p[i][0] <= position.x:
            i += 1
        p.insert(i, [position.x, position.y, float(left_tangent), float(right_tangent), int(left_mode), int(right_mode)])
        return i

    def remove_point(self, index):
        p = self.__dict__["_pts"]
        if 0 <= index < len(p):
            del p[index]

    def clear_points(self):
        del self.__dict__["_pts"][:]

    def get_point_position(self, index):
        p = self.__dict__["_pts"]
        if not (0 <= index < len(p)):
            err("Index index = %d is out of bounds (points.size() = %d)." % (index, len(p)))
            return _vec().Vector2()
        return _vec().Vector2(p[index][0], p[index][1])

    def set_point_value(self, index, y):
        p = self._pt(index)
        if p is not None:
            p[1] = float(y)

    def set_point_offset(self, index, offset):
        p = self._pt(index)
        if p is not None:
            p[0] = float(offset)
        return index

    def _pt(self, index):
        p = self.__dict__["_pts"]
        if not (0 <= index < len(p)):
            err("Index index = %d is out of bounds (points.size() = %d)." % (index, len(p)))
            return None
        return p[index]

    def get_point_left_tangent(self, index):
        p = self._pt(index)
        return p[2] if p is not None else 0.0

    def get_point_right_tangent(self, index):
        p = self._pt(index)
        return p[3] if p is not None else 0.0

    def set_point_left_tangent(self, index, tangent):
        p = self._pt(index)
        if p is not None:
            p[2] = float(tangent)

    def set_point_right_tangent(self, index, tangent):
        p = self._pt(index)
        if p is not None:
            p[3] = float(tangent)

    def sample(self, offset):
        p = self.__dict__["_pts"]
        if not p:
            return 0.0
        offset = float(offset)
        if len(p) == 1 or offset <= p[0][0]:
            return p[0][1]
        if offset >= p[-1][0]:
            return p[-1][1]
        i = 0
        while i + 1 < len(p) and p[i + 1][0] < offset:
            i += 1
        a, b = p[i], p[i + 1]
        d = b[0] - a[0]
        if d == 0:
            return b[1]
        t = (offset - a[0]) / d
        m0 = a[3] * d
        m1 = b[2] * d
        t2, t3 = t * t, t * t * t
        h00 = 2 * t3 - 3 * t2 + 1
        h10 = t3 - 2 * t2 + t
        h01 = -2 * t3 + 3 * t2
        h11 = t3 - t2
        return h00 * a[1] + h10 * m0 + h01 * b[1] + h11 * m1

    def sample_baked(self, offset):
        return self.sample(offset)

    def bake(self):
        pass

    def clean_dupes(self):
        pass


register("Curve", Curve)


# ----------------------------------------------------------------------------------------------------------------
# Audio
# ----------------------------------------------------------------------------------------------------------------
_AudioStream = cls("AudioStream")


class AudioStreamWAV(cls("AudioStream")):
    _gd_native = "AudioStreamWAV"

    def _gd_construct(self):
        cls("AudioStream")._gd_construct(self)
        d = self.__dict__
        d["data"] = _cont().PackedByteArray()
        d["format"] = 0
        d["mix_rate"] = 44100
        d["stereo"] = False
        d["loop_mode"] = 0
        d["loop_begin"] = 0
        d["loop_end"] = 0

    def get_length(self):
        d = self.__dict__
        fmt = d["format"]
        bps = 1 if fmt == 0 else 2 if fmt == 1 else 0.5
        frames = len(d["data"]) / (bps * (2 if d["stereo"] else 1))
        return frames / float(d["mix_rate"]) if d["mix_rate"] else 0.0

    def is_monophonic(self):
        return False

    def save_to_wav(self, path):
        return 0


register("AudioStreamWAV", AudioStreamWAV)


def _ogg_info(data):
    """(length in seconds, sample rate, channels) of an Ogg Vorbis byte string; (0.0, 44100, 2) when it cannot be read."""
    try:
        i = data.find(b"\x01vorbis")
        ch = data[i + 11]
        rate = struct.unpack_from("<I", data, i + 12)[0]
        j = data.rfind(b"OggS")
        gran = struct.unpack_from("<q", data, j + 6)[0]
        return (gran / float(rate) if rate and gran > 0 else 0.0), rate, ch
    except Exception:
        return 0.0, 44100, 2


class AudioStreamOggVorbis(cls("AudioStream")):
    _gd_native = "AudioStreamOggVorbis"

    def _gd_construct(self):
        cls("AudioStream")._gd_construct(self)
        d = self.__dict__
        d.setdefault("loop", False)
        d.setdefault("loop_offset", 0.0)
        d.setdefault("bpm", 0.0)
        d.setdefault("beat_count", 0)
        d.setdefault("bar_beats", 4)
        d.setdefault("_len", 0.0)
        d.setdefault("packet_sequence", None)

    @staticmethod
    def load_from_file(path):
        loader = _obj.loader_module()
        fs = loader._fs(str(path))
        if not os.path.isfile(fs):
            err("Cannot open file '%s'." % path)
            return None
        with open(fs, "rb") as fh:
            data = fh.read()
        s = AudioStreamOggVorbis()
        s.__dict__["_len"] = _ogg_info(data)[0]
        s.__dict__["_bytes"] = len(data)
        return s

    @staticmethod
    def load_from_buffer(stream_data):
        data = bytes(stream_data)
        s = AudioStreamOggVorbis()
        s.__dict__["_len"] = _ogg_info(data)[0]
        return s

    def get_length(self):
        return float(self.__dict__.get("_len", 0.0))

    def is_monophonic(self):
        return False


register("AudioStreamOggVorbis", AudioStreamOggVorbis)


def _stream_len(stream):
    if stream is None:
        return 0.0
    f = getattr(stream, "get_length", None)
    try:
        v = float(f()) if f is not None else 1.0
    except Exception:
        v = 1.0
    return v


def _player_class(name, base_name):
    base = cls(base_name)

    class _Player(base):
        _gd_native = name

        def _gd_construct(self):
            base._gd_construct(self)
            d = self.__dict__
            d["_playing"] = False
            d["_pos"] = 0.0
            d["_paused"] = False
            d["_hook"] = None

        @property
        def playing(self):
            return self.__dict__["_playing"]

        @playing.setter
        def playing(self, v):
            if v:
                self.play()
            else:
                self.stop()

        def is_playing(self):
            return self.__dict__["_playing"]

        @property
        def stream_paused(self):
            return self.__dict__["_paused"]

        @stream_paused.setter
        def stream_paused(self, v):
            self.__dict__["_paused"] = bool(v)

        def set_stream_paused(self, p):
            self.__dict__["_paused"] = bool(p)

        def get_stream_paused(self):
            return self.__dict__["_paused"]

        def play(self, from_position=0.0):
            d = self.__dict__
            if d.get("stream") is None:
                return
            d["_playing"] = True
            d["_pos"] = float(from_position)
            if d["_hook"] is None:
                me = self

                def hook(dt):
                    return me._gd_adv(dt)
                d["_hook"] = hook
                tick_hooks.append(hook)

        def _gd_adv(self, dt):
            d = self.__dict__
            if getattr(self, "_freed", False) or not d["_playing"]:
                d["_hook"] = None
                return False
            if d["_paused"]:
                return True
            d["_pos"] += dt * float(d.get("pitch_scale", 1.0))
            ln = _stream_len(d.get("stream"))
            loop = getattr(d.get("stream"), "loop_mode", 0) not in (0, None) if d.get("stream") is not None else False
            if ln > 0 and d["_pos"] >= ln:
                if loop:
                    d["_pos"] %= ln
                    return True
                d["_playing"] = False
                d["_hook"] = None
                self.finished.emit()
                return False
            return True

        def stop(self):
            d = self.__dict__
            d["_playing"] = False
            d["_pos"] = 0.0
            h = d["_hook"]
            if h is not None:
                d["_hook"] = None
                try:
                    tick_hooks.remove(h)
                except ValueError:
                    pass

        def seek(self, to_position):
            self.__dict__["_pos"] = float(to_position)

        def get_playback_position(self):
            return self.__dict__["_pos"]

        def get_stream_playback(self):
            return None

        def has_stream_playback(self):
            return self.__dict__["_playing"]

        def _gd_propagate_ready(self):
            base._gd_propagate_ready(self)
            if self.__dict__.get("autoplay"):
                self.play()

    _Player.__name__ = name
    return register(name, _Player)


for _pn in ("AudioStreamPlayer", "AudioStreamPlayer2D", "AudioStreamPlayer3D"):
    if API.cls(_pn) is not None:
        _player_class(_pn, "Node" if _pn == "AudioStreamPlayer" else ("Node2D" if _pn.endswith("2D") else "Node3D"))


# ----------------------------------------------------------------------------------------------------------------
# PackedScene
# ----------------------------------------------------------------------------------------------------------------
class PackedScene(_Resource):
    _gd_native = "PackedScene"

    def _gd_construct(self):
        _Resource._gd_construct(self)
        self.__dict__["_tmpl"] = None
        self.__dict__["_text"] = None

    def pack(self, path):
        if path is None:
            return 31
        self.__dict__["_tmpl"] = path.duplicate()
        return 0

    def can_instantiate(self):
        return self.__dict__["_tmpl"] is not None or self.__dict__["_text"] is not None

    def instantiate(self, edit_state=0):
        d = self.__dict__
        if d["_tmpl"] is not None:
            return d["_tmpl"].duplicate()
        if d["_text"] is not None:
            loader = _obj.loader_module()
            return loader.instantiate_tscn(d["_text"], self.resource_path)
        err("Cannot instantiate an empty PackedScene.")
        return None

    def get_state(self):
        return None


register("PackedScene", PackedScene)


# ----------------------------------------------------------------------------------------------------------------
# FastNoiseLite (deterministic value noise; not Godot's exact values)
# ----------------------------------------------------------------------------------------------------------------
def _hash3(seed, x, y, z):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    h ^= h >> 16
    return h / 4294967295.0 * 2.0 - 1.0


def _smooth(t):
    return t * t * (3 - 2 * t)


class FastNoiseLite(cls("Noise")):
    _gd_native = "FastNoiseLite"

    def _noise(self, x, y, z):
        d = self.__dict__
        f = float(d.get("frequency", 0.01))
        seed = int(d.get("seed", 0))
        x, y, z = x * f, y * f, z * f
        x0, y0, z0 = math.floor(x), math.floor(y), math.floor(z)
        tx, ty, tz = _smooth(x - x0), _smooth(y - y0), _smooth(z - z0)
        acc = 0.0
        for dz in (0, 1):
            for dy in (0, 1):
                for dx in (0, 1):
                    w = (tx if dx else 1 - tx) * (ty if dy else 1 - ty) * (tz if dz else 1 - tz)
                    acc += w * _hash3(seed, x0 + dx, y0 + dy, z0 + dz)
        return max(-1.0, min(1.0, acc))

    def get_noise_1d(self, x):
        return self._noise(float(x), 0.0, 0.0)

    def get_noise_2d(self, x, y):
        return self._noise(float(x), float(y), 0.0)

    def get_noise_2dv(self, v):
        return self._noise(v.x, v.y, 0.0)

    def get_noise_3d(self, x, y, z):
        return self._noise(float(x), float(y), float(z))

    def get_noise_3dv(self, v):
        return self._noise(v.x, v.y, v.z)

    def _grid(self, w, h, ox=0.0, oy=0.0):
        np = _np()
        d = self.__dict__
        f = float(d.get("frequency", 0.01))
        seed = int(d.get("seed", 0))
        xs = (np.arange(w, dtype=np.float64) + ox) * f
        ys = (np.arange(h, dtype=np.float64) + oy) * f
        X, Y = np.meshgrid(xs, ys)
        x0, y0 = np.floor(X), np.floor(Y)
        tx, ty = X - x0, Y - y0
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        x0 = x0.astype(np.int64)
        y0 = y0.astype(np.int64)

        def hv(ix, iy):
            hh = (ix * 374761393 + iy * 668265263 + seed * 1274126177) & 0xFFFFFFFF
            hh = ((hh ^ (hh >> 13)) * 1274126177) & 0xFFFFFFFF
            hh ^= hh >> 16
            return hh / 4294967295.0 * 2.0 - 1.0
        n = (hv(x0, y0) * (1 - tx) * (1 - ty) + hv(x0 + 1, y0) * tx * (1 - ty) + hv(x0, y0 + 1) * (1 - tx) * ty + hv(x0 + 1, y0 + 1) * tx * ty)
        return np.clip(n, -1.0, 1.0)

    def _to_image(self, n, invert, normalize):
        np = _np()
        h, w = n.shape
        v = (n + 1.0) / 2.0
        if not normalize:
            v = np.clip(v, 0.0, 1.0)
        if invert:
            v = 1.0 - v
        im = Image.create(w, h, False, FORMAT_L8)
        px = im.__dict__["_px"]
        px[..., 0] = px[..., 1] = px[..., 2] = v.astype(np.float32)
        px[..., 3] = 1.0
        return im

    def get_image(self, width, height, invert=False, in_3d_space=False, normalize=True):
        if width <= 0 or height <= 0:
            err("Condition \"p_width <= 0 || p_height <= 0\" is true.")
            return None
        return self._to_image(self._grid(int(width), int(height)), invert, normalize)

    def get_seamless_image(self, width, height, invert=False, in_3d_space=False, skirt=0.1, normalize=True):
        if width <= 0 or height <= 0:
            err("Condition \"p_width <= 0 || p_height <= 0\" is true.")
            return None
        np = _np()
        w, h = int(width), int(height)
        n00 = self._grid(w, h)
        n10 = self._grid(w, h, -float(w), 0.0)
        n01 = self._grid(w, h, 0.0, -float(h))
        n11 = self._grid(w, h, -float(w), -float(h))
        X, Y = np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64))
        n = ((w - X) * (h - Y) * n00 + X * (h - Y) * n10 + (w - X) * Y * n01 + X * Y * n11) / (w * h)
        return self._to_image(n, invert, normalize)


if API.cls("FastNoiseLite") is not None:
    register("FastNoiseLite", FastNoiseLite)


# ----------------------------------------------------------------------------------------------------------------
# Skeleton3D
# ----------------------------------------------------------------------------------------------------------------
class Skeleton3D(cls("Node3D")):
    _gd_native = "Skeleton3D"

    def _gd_construct(self):
        cls("Node3D")._gd_construct(self)
        self.__dict__["_bones"] = []

    def _b(self, i):
        b = self.__dict__["_bones"]
        if i < 0 or i >= len(b):
            err("Index bone_idx = %d is out of bounds (bones.size() = %d)." % (i, len(b)))
            return None
        return b[i]

    def add_bone(self, name):
        X = _xf()
        b = self.__dict__["_bones"]
        if any(x["name"] == str(name) for x in b):
            err("Bone with name '%s' already exists." % name)
            return -1
        b.append({"name": str(name), "parent": -1, "rest": X.Transform3D(), "pos": _vec().Vector3(), "rot": X.Quaternion(),
                  "scale": _vec().Vector3(1.0, 1.0, 1.0), "enabled": True, "override": None})
        self.skeleton_updated.emit()
        return len(b) - 1

    def get_bone_count(self):
        return len(self.__dict__["_bones"])

    def clear_bones(self):
        del self.__dict__["_bones"][:]

    def find_bone(self, name):
        for i, x in enumerate(self.__dict__["_bones"]):
            if x["name"] == str(name):
                return i
        return -1

    def get_bone_name(self, bone_idx):
        b = self._b(bone_idx)
        return b["name"] if b is not None else ""

    def set_bone_name(self, bone_idx, name):
        b = self._b(bone_idx)
        if b is not None:
            b["name"] = str(name)

    def get_bone_parent(self, bone_idx):
        b = self._b(bone_idx)
        return b["parent"] if b is not None else -1

    def set_bone_parent(self, bone_idx, parent_idx):
        b = self._b(bone_idx)
        if b is not None:
            b["parent"] = int(parent_idx)

    def get_bone_children(self, bone_idx):
        return _cont().PackedInt32Array([i for i, x in enumerate(self.__dict__["_bones"]) if x["parent"] == bone_idx])

    def get_parentless_bones(self):
        return _cont().PackedInt32Array([i for i, x in enumerate(self.__dict__["_bones"]) if x["parent"] == -1])

    def set_bone_rest(self, bone_idx, rest):
        b = self._b(bone_idx)
        if b is not None:
            b["rest"] = rest

    def get_bone_rest(self, bone_idx):
        b = self._b(bone_idx)
        return b["rest"] if b is not None else _xf().Transform3D()

    def get_bone_global_rest(self, bone_idx):
        b = self._b(bone_idx)
        if b is None:
            return _xf().Transform3D()
        t = b["rest"]
        p = b["parent"]
        while p != -1:
            pb = self.__dict__["_bones"][p]
            t = pb["rest"] * t
            p = pb["parent"]
        return t

    def set_bone_pose_position(self, bone_idx, position):
        b = self._b(bone_idx)
        if b is not None:
            b["pos"] = position

    def set_bone_pose_rotation(self, bone_idx, rotation):
        b = self._b(bone_idx)
        if b is not None:
            b["rot"] = rotation

    def set_bone_pose_scale(self, bone_idx, scale):
        b = self._b(bone_idx)
        if b is not None:
            b["scale"] = scale

    def get_bone_pose_position(self, bone_idx):
        b = self._b(bone_idx)
        return b["pos"] if b is not None else _vec().Vector3()

    def get_bone_pose_rotation(self, bone_idx):
        b = self._b(bone_idx)
        return b["rot"] if b is not None else _xf().Quaternion()

    def get_bone_pose_scale(self, bone_idx):
        b = self._b(bone_idx)
        return b["scale"] if b is not None else _vec().Vector3(1.0, 1.0, 1.0)

    def get_bone_pose(self, bone_idx):
        X = _xf()
        b = self._b(bone_idx)
        if b is None:
            return X.Transform3D()
        return X.Transform3D(X.Basis(b["rot"]) * X.Basis.from_scale(b["scale"]), b["pos"])

    def get_bone_global_pose(self, bone_idx):
        b = self._b(bone_idx)
        if b is None:
            return _xf().Transform3D()
        t = self.get_bone_pose(bone_idx)
        p = b["parent"]
        while p != -1:
            pb = self.__dict__["_bones"][p]
            t = self.get_bone_pose(p) * t
            p = pb["parent"]
        return t

    def reset_bone_pose(self, bone_idx):
        b = self._b(bone_idx)
        if b is not None:
            r = b["rest"]
            b["pos"] = r.origin
            b["rot"] = r.basis.get_rotation_quaternion()
            b["scale"] = r.basis.get_scale()

    def reset_bone_poses(self):
        for i in range(len(self.__dict__["_bones"])):
            self.reset_bone_pose(i)

    def set_bone_enabled(self, bone_idx, enabled=True):
        b = self._b(bone_idx)
        if b is not None:
            b["enabled"] = bool(enabled)

    def is_bone_enabled(self, bone_idx):
        b = self._b(bone_idx)
        return b["enabled"] if b is not None else False

    def set_bone_global_pose_override(self, bone_idx, pose, amount, persistent=False):
        b = self._b(bone_idx)
        if b is not None:
            b["override"] = (pose, amount)

    def get_bone_global_pose_override(self, bone_idx):
        b = self._b(bone_idx)
        return b["override"][0] if b is not None and b["override"] else _xf().Transform3D()

    def force_update_all_bone_transforms(self):
        pass

    def force_update_bone_child_transform(self, bone_idx):
        pass

    def create_skin_from_rest_transforms(self):
        return None

    def register_skin(self, skin):
        return None

    def get_bone_meta(self, bone_idx, key):
        return None

    def set_bone_meta(self, bone_idx, key, value):
        pass

    def physical_bones_start_simulation(self, bones=None):
        pass

    def physical_bones_stop_simulation(self):
        pass


if API.cls("Skeleton3D") is not None:
    register("Skeleton3D", Skeleton3D)


# ----------------------------------------------------------------------------------------------------------------
# Threads
# ----------------------------------------------------------------------------------------------------------------
# ---------------------------------------------------------------- Font (metric model, no real glyphs)

font_config = {"cjk": True}  # has_char() for CJK code points (a Mac has Kaiti SC; set False to test the English-only path)


def _char_w(ch, size):
    o = ord(ch)
    if o < 0x20:
        return 0.0
    if ch == " ":
        return 0.28 * size
    if ch in "il.,:;'|!`":
        return 0.27 * size
    if ch in "mwMW@":
        return 0.82 * size
    if o >= 0x2E80:
        return float(size)
    if ch.isupper() or ch.isdigit():
        return 0.62 * size
    return 0.52 * size


def _text_w(text, size):
    return sum(_char_w(c, size) for c in str(text))


class Font(_Resource):
    """Metric model: width per character class (narrow/normal/capital/wide/CJK), ascent 0.92 em, descent 0.28 em.
    Values are plausible but are NOT the metrics of a real font."""
    _gd_native = "Font"

    def get_ascent(self, font_size=16):
        return 0.92 * font_size

    def get_descent(self, font_size=16):
        return 0.28 * font_size

    def get_height(self, font_size=16):
        return 1.2 * font_size

    def get_underline_position(self, font_size=16):
        return 0.1 * font_size

    def get_underline_thickness(self, font_size=16):
        return 0.05 * font_size

    def has_char(self, char):
        char = int(char)
        if char >= 0x2E80:
            return bool(font_config["cjk"])
        return char >= 0x20

    def get_char_size(self, char, font_size):
        V = _vec()
        return V.Vector2(_char_w(chr(int(char)), font_size), self.get_height(font_size))

    def get_string_size(self, text, alignment=0, width=-1, font_size=16, justification_flags=3, direction=0, orientation=0):
        V = _vec()
        return V.Vector2(_text_w(str(text).replace("\n", ""), font_size), self.get_height(font_size))

    def get_multiline_string_size(self, text, alignment=0, width=-1, font_size=16, max_lines=-1, brk_flags=3,
                                  justification_flags=3, direction=0, orientation=0):
        V = _vec()
        lines = self._wrap(str(text), float(width), font_size)
        if max_lines > 0:
            lines = lines[:max_lines]
        w = max((_text_w(ln, font_size) for ln in lines), default=0.0)
        return V.Vector2(w, len(lines) * self.get_height(font_size))

    def get_string_size_lines(self, text, width, font_size):
        """Test helper: the wrapped lines of the multiline measure."""
        return self._wrap(str(text), float(width), font_size)

    @staticmethod
    def _wrap(text, width, size):
        out = []
        for para in text.split("\n"):
            if width <= 0:
                out.append(para)
                continue
            line = ""
            for word in para.split(" "):
                cand = word if line == "" else line + " " + word
                if _text_w(cand, size) <= width:
                    line = cand
                    continue
                if line != "":
                    out.append(line)
                    line = ""
                if _text_w(word, size) <= width:
                    line = word
                    continue
                for ch in word:  # a word wider than the line breaks between characters
                    if line != "" and _text_w(line + ch, size) > width:
                        out.append(line)
                        line = ""
                    line += ch
            out.append(line)
        return out


register("Font", Font)


class Mutex(_RefCounted):
    _gd_native = "Mutex"

    def _gd_construct(self):
        _RefCounted._gd_construct(self)
        self.__dict__["_n"] = 0

    def lock(self):
        self.__dict__["_n"] += 1

    def try_lock(self):
        self.__dict__["_n"] += 1
        return True

    def unlock(self):
        d = self.__dict__
        if d["_n"] <= 0:
            err("Mutex unlocked more often than it was locked.")
            return
        d["_n"] -= 1


register("Mutex", Mutex)


class Semaphore(_RefCounted):
    _gd_native = "Semaphore"

    def _gd_construct(self):
        _RefCounted._gd_construct(self)
        self.__dict__["_n"] = 0

    def wait(self):
        d = self.__dict__
        if d["_n"] <= 0:
            err("Semaphore.wait() would block forever in the single-threaded simulator.")
            return
        d["_n"] -= 1

    def try_wait(self):
        d = self.__dict__
        if d["_n"] > 0:
            d["_n"] -= 1
            return True
        return False

    def post(self, count=1):
        self.__dict__["_n"] += int(count)


register("Semaphore", Semaphore)


class Thread(_RefCounted):
    """Runs the callable synchronously inside start() (the simulator has no real threads)."""
    _gd_native = "Thread"

    def _gd_construct(self):
        _RefCounted._gd_construct(self)
        self.__dict__["_started"] = False
        self.__dict__["_result"] = None

    def start(self, callable, priority=1):
        d = self.__dict__
        if d["_started"]:
            err("Thread already started.")
            return 31
        d["_started"] = True
        d["_result"] = callable.call()
        return 0

    def is_started(self):
        return self.__dict__["_started"]

    def is_alive(self):
        return False

    def wait_to_finish(self):
        d = self.__dict__
        if not d["_started"]:
            err("Thread must have been started to wait for its completion.")
            return None
        d["_started"] = False
        return d["_result"]

    def get_id(self):
        return str(self.__dict__["_gd_id"])

    @staticmethod
    def set_thread_safety_checks_enabled(enabled):
        pass


register("Thread", Thread)


class WorkerThreadPool(_Object):
    _gd_native = "WorkerThreadPool"

    def _gd_construct(self):
        _Object._gd_construct(self)
        self.__dict__["_tasks"] = {}
        self.__dict__["_next"] = 1

    def add_task(self, action, high_priority=False, description=""):
        d = self.__dict__
        tid = d["_next"]
        d["_next"] += 1
        action.call()
        d["_tasks"][tid] = True
        return tid

    def is_task_completed(self, task_id):
        return self.__dict__["_tasks"].get(int(task_id), False)

    def wait_for_task_completion(self, task_id):
        if int(task_id) not in self.__dict__["_tasks"]:
            return 31
        return 0

    def get_caller_task_id(self):
        return -1

    def add_group_task(self, action, elements, tasks_needed=-1, high_priority=False, description=""):
        d = self.__dict__
        gid = d["_next"]
        d["_next"] += 1
        for i in range(int(elements)):
            action.call(i)
        d["_tasks"][gid] = True
        return gid

    def is_group_task_completed(self, group_id):
        return self.__dict__["_tasks"].get(int(group_id), False)

    def get_group_processed_element_count(self, group_id):
        return 0

    def wait_for_group_task_completion(self, group_id):
        pass

    def get_caller_group_id(self):
        return -1


register("WorkerThreadPool", WorkerThreadPool)

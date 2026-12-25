"""Geometry of Godot's primitive meshes (BoxMesh, SphereMesh, CylinderMesh, CapsuleMesh, PlaneMesh, QuadMesh, TorusMesh, PrismMesh)
as the ARRAY_* surface arrays that PrimitiveMesh.get_mesh_arrays() returns. The loops follow servers' scene/resources/3d/primitive_meshes.cpp
(vertex counts, index order); normals and tangents are the analytic ones. Used by engine_res.PrimitiveMesh."""
import math

TAU = math.tau
PI = math.pi

ARRAY_MAX = 13


def _fl(m, name, default):
    try:
        return float(getattr(m, name))
    except Exception:
        return default


def _int(m, name, default):
    try:
        return int(getattr(m, name))
    except Exception:
        return default


def _bool(m, name, default):
    try:
        return bool(getattr(m, name))
    except Exception:
        return default


def _vec3(m, name, default):
    try:
        v = getattr(m, name)
        return (float(v.x), float(v.y), float(v.z))
    except Exception:
        return default


def _vec2(m, name, default):
    try:
        v = getattr(m, name)
        return (float(v.x), float(v.y))
    except Exception:
        return default


class _Acc:
    def __init__(self):
        self.p = []
        self.n = []
        self.t = []
        self.uv = []
        self.idx = []

    def add(self, p, n, t, uv):
        self.p.append(p)
        self.n.append(n)
        self.t.append(t)
        self.uv.append(uv)
        return len(self.p) - 1


def _norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-12 else (0.0, 0.0, 0.0)


def _cylinder(top_radius, bottom_radius, height, radial_segments, rings, cap_top=True, cap_bottom=True):
    a = _Acc()
    prevrow = thisrow = 0
    side_ny = (bottom_radius - top_radius) / height if height else 0.0
    for j in range(rings + 2):
        v = j / (rings + 1)
        radius = top_radius + (bottom_radius - top_radius) * v
        y = height * 0.5 - height * v
        for i in range(radial_segments + 1):
            u = i / radial_segments
            x = math.sin(u * TAU)
            z = math.cos(u * TAU)
            a.add((x * radius, y, z * radius), _norm((x, side_ny, z)), (z, 0.0, -x, 1.0), (u, v * 0.5))
            if i > 0 and j > 0:
                pt = len(a.p) - 1
                a.idx += [prevrow + i - 1, prevrow + i, thisrow + i - 1, prevrow + i, thisrow + i, thisrow + i - 1]
        prevrow, thisrow = thisrow, len(a.p)
    for top in (True, False):
        if (top and cap_top and top_radius > 0.0) or (not top and cap_bottom and bottom_radius > 0.0):
            y = height * (0.5 if top else -0.5)
            r = top_radius if top else bottom_radius
            ny = 1.0 if top else -1.0
            base = len(a.p)
            a.add((0.0, y, 0.0), (0.0, ny, 0.0), (1.0, 0.0, 0.0, 1.0), (0.25 if top else 0.75, 0.75 if top else 0.75))
            for i in range(radial_segments + 1):
                rr = i / radial_segments
                x = math.sin(rr * TAU)
                z = math.cos(rr * TAU)
                u = (x + 1.0) * 0.25 if top else 0.5 + (x + 1.0) * 0.25
                v = 0.5 + (z + 1.0) * 0.25 if top else 1.0 - (z + 1.0) * 0.25
                a.add((x * r, y, z * r), (0.0, ny, 0.0), (1.0, 0.0, 0.0, 1.0), (u, v))
                if i > 0:
                    pt = len(a.p)
                    if top:
                        a.idx += [base, pt - 1, pt - 2]
                    else:
                        a.idx += [base, pt - 2, pt - 1]
    return a


def _sphere(radius, height, radial_segments, rings, hemisphere=False):
    a = _Acc()
    prevrow = thisrow = 0
    scale = height * (1.0 if hemisphere else 0.5)
    for j in range(rings + 2):
        v = j / (rings + 1)
        w = math.sin(PI * v)
        y = scale * math.cos(PI * v)
        for i in range(radial_segments + 1):
            u = i / radial_segments
            x = math.sin(u * TAU)
            z = math.cos(u * TAU)
            if hemisphere and y < 0.0:
                a.add((x * radius * w, 0.0, z * radius * w), (0.0, -1.0, 0.0), (z, 0.0, -x, 1.0), (u, v))
            else:
                p = (x * radius * w, y, z * radius * w)
                nn = _norm((x * w * scale, radius * (y / scale if scale else 0.0), z * w * scale)) if scale else (0.0, 1.0, 0.0)
                a.add(p, nn, (z, 0.0, -x, 1.0), (u, v))
            if i > 0 and j > 0:
                a.idx += [prevrow + i - 1, prevrow + i, thisrow + i - 1, prevrow + i, thisrow + i, thisrow + i - 1]
        prevrow, thisrow = thisrow, len(a.p)
    return a


def _box(size, sw, sh, sd):
    a = _Acc()
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    faces = [
        # axis u, axis v, normal, steps (u, v), origin
        ((1, 0, 0), (0, 1, 0), (0, 0, 1), sw, sh, (-sx, -sy, sz), (2 * sx, 2 * sy)),
        ((-1, 0, 0), (0, 1, 0), (0, 0, -1), sw, sh, (sx, -sy, -sz), (2 * sx, 2 * sy)),
        ((0, 0, -1), (0, 1, 0), (1, 0, 0), sd, sh, (sx, -sy, sz), (2 * sz, 2 * sy)),
        ((0, 0, 1), (0, 1, 0), (-1, 0, 0), sd, sh, (-sx, -sy, -sz), (2 * sz, 2 * sy)),
        ((1, 0, 0), (0, 0, -1), (0, 1, 0), sw, sd, (-sx, sy, sz), (2 * sx, 2 * sz)),
        ((1, 0, 0), (0, 0, 1), (0, -1, 0), sw, sd, (-sx, -sy, -sz), (2 * sx, 2 * sz)),
    ]
    for au, av, nrm, nu, nv, org, ext in faces:
        base = len(a.p)
        cu, cv = nu + 2, nv + 2
        for j in range(cv):
            for i in range(cu):
                fu = i / (cu - 1)
                fv = j / (cv - 1)
                p = tuple(org[k] + au[k] * ext[0] * fu + av[k] * ext[1] * fv for k in range(3))
                a.add(p, nrm, (au[0], au[1], au[2], 1.0), (fu, fv))
        for j in range(cv - 1):
            for i in range(cu - 1):
                i0 = base + j * cu + i
                a.idx += [i0, i0 + 1, i0 + cu, i0 + 1, i0 + cu + 1, i0 + cu]
    return a


def _plane(size, sw, sd, orient, offset):
    a = _Acc()
    cu, cv = sw + 2, sd + 2
    for j in range(cv):
        for i in range(cu):
            u = i / (cu - 1)
            v = j / (cv - 1)
            x = -size[0] / 2 + u * size[0]
            z = -size[1] / 2 + v * size[1]
            if orient == 0:
                p, n = (x, 0.0, z), (0.0, 1.0, 0.0)
            elif orient == 1:
                p, n = (0.0, z, x), (1.0, 0.0, 0.0)
            else:
                p, n = (x, -z, 0.0), (0.0, 0.0, 1.0)
            p = (p[0] + offset[0], p[1] + offset[1], p[2] + offset[2])
            a.add(p, n, (1.0, 0.0, 0.0, 1.0), (u, v))
    for j in range(cv - 1):
        for i in range(cu - 1):
            i0 = j * cu + i
            a.idx += [i0, i0 + 1, i0 + cu, i0 + 1, i0 + cu + 1, i0 + cu]
    return a


def _torus(inner, outer, rings, ring_segments):
    a = _Acc()
    minor = (outer - inner) * 0.5
    major = inner + minor
    for i in range(rings + 1):
        u = i / rings
        ang = u * TAU
        cx, cz = math.sin(ang), math.cos(ang)
        for j in range(ring_segments + 1):
            v = j / ring_segments
            ang2 = v * TAU
            r = major + minor * math.cos(ang2)
            p = (cx * r, minor * math.sin(ang2), cz * r)
            n = (cx * math.cos(ang2), math.sin(ang2), cz * math.cos(ang2))
            a.add(p, n, (cz, 0.0, -cx, 1.0), (u, v))
            if i > 0 and j > 0:
                row, prev = i * (ring_segments + 1), (i - 1) * (ring_segments + 1)
                a.idx += [prev + j - 1, prev + j, row + j - 1, prev + j, row + j, row + j - 1]
    return a


def _prism(left_to_right, size, sw, sh, sd):
    a = _Acc()
    sx, sy, sz = size
    hx, hz = sx * 0.5, sz * 0.5
    apex = -hx + sx * left_to_right
    y0, y1 = -sy * 0.5, sy * 0.5
    tri = [
        # front, back (triangular), bottom, left slope, right slope as simple quads/triangles
        [((-hx, y0, hz), (hx, y0, hz), (apex, y1, hz)), (0.0, 0.0, 1.0)],
        [((hx, y0, -hz), (-hx, y0, -hz), (apex, y1, -hz)), (0.0, 0.0, -1.0)],
    ]
    for pts, n in tri:
        base = len(a.p)
        for k, p in enumerate(pts):
            a.add(p, n, (1.0, 0.0, 0.0, 1.0), (float(k == 1), float(k == 2)))
        a.idx += [base, base + 1, base + 2]
    quads = [
        ((-hx, y0, -hz), (hx, y0, -hz), (hx, y0, hz), (-hx, y0, hz), (0.0, -1.0, 0.0)),
        ((-hx, y0, hz), (apex, y1, hz), (apex, y1, -hz), (-hx, y0, -hz), _norm((-sy, apex + hx, 0.0))),
        ((hx, y0, hz), (hx, y0, -hz), (apex, y1, -hz), (apex, y1, hz), _norm((sy, hx - apex, 0.0))),
    ]
    for q in quads:
        base = len(a.p)
        for k in range(4):
            a.add(q[k], q[4], (1.0, 0.0, 0.0, 1.0), (float(k in (1, 2)), float(k in (2, 3))))
        a.idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return a


def build(mesh, native):
    """Return the accumulator for the primitive mesh `mesh` of engine class `native` (None when unknown)."""
    if native == "CylinderMesh":
        return _cylinder(_fl(mesh, "top_radius", 0.5), _fl(mesh, "bottom_radius", 0.5), _fl(mesh, "height", 2.0),
                         max(_int(mesh, "radial_segments", 64), 3), max(_int(mesh, "rings", 4), 0),
                         _bool(mesh, "cap_top", True), _bool(mesh, "cap_bottom", True))
    if native == "SphereMesh":
        return _sphere(_fl(mesh, "radius", 0.5), _fl(mesh, "height", 1.0), max(_int(mesh, "radial_segments", 64), 4),
                       max(_int(mesh, "rings", 32), 1), _bool(mesh, "is_hemisphere", False))
    if native == "CapsuleMesh":
        r = _fl(mesh, "radius", 0.5)
        h = _fl(mesh, "height", 2.0)
        rs = max(_int(mesh, "radial_segments", 64), 4)
        rings = max(_int(mesh, "rings", 8), 1)
        cyl = _cylinder(r, r, max(h - 2 * r, 0.0), rs, 0, False, False)
        top = _sphere(r, r * 2.0, rs, rings, True)
        a = _Acc()
        for src, off, flip in ((cyl, 0.0, False), (top, max(h - 2 * r, 0.0) * 0.5, False)):
            base = len(a.p)
            for p, n, t, uv in zip(src.p, src.n, src.t, src.uv):
                a.add((p[0], p[1] + off, p[2]), n, t, uv)
            a.idx += [base + k for k in src.idx]
        bot = _sphere(r, r * 2.0, rs, rings, True)
        base = len(a.p)
        off = -max(h - 2 * r, 0.0) * 0.5
        for p, n, t, uv in zip(bot.p, bot.n, bot.t, bot.uv):
            a.add((p[0], -p[1] + off, p[2]), (n[0], -n[1], n[2]), t, uv)
        for i in range(0, len(bot.idx), 3):
            a.idx += [base + bot.idx[i], base + bot.idx[i + 2], base + bot.idx[i + 1]]
        return a
    if native == "BoxMesh":
        return _box(_vec3(mesh, "size", (1.0, 1.0, 1.0)), _int(mesh, "subdivide_width", 0), _int(mesh, "subdivide_height", 0),
                    _int(mesh, "subdivide_depth", 0))
    if native in ("PlaneMesh", "QuadMesh"):
        sz = _vec2(mesh, "size", (2.0, 2.0) if native == "PlaneMesh" else (1.0, 1.0))
        orient = _int(mesh, "orientation", 0 if native == "PlaneMesh" else 2)
        return _plane(sz, _int(mesh, "subdivide_width", 0), _int(mesh, "subdivide_depth", 0), orient, _vec3(mesh, "center_offset", (0.0, 0.0, 0.0)))
    if native == "TorusMesh":
        return _torus(_fl(mesh, "inner_radius", 0.5), _fl(mesh, "outer_radius", 1.0), max(_int(mesh, "rings", 64), 3),
                      max(_int(mesh, "ring_segments", 32), 3))
    if native == "PrismMesh":
        return _prism(_fl(mesh, "left_to_right", 0.5), _vec3(mesh, "size", (1.0, 1.0, 1.0)), 0, 0, 0)
    return None

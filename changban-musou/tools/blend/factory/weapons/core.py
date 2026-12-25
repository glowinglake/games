"""Weapon factory core (runs inside Blender).

WEAPON FRAME.  All weapon code works in one frame and never thinks about Blender axes:
    a = along the shaft / blade (Godot +Z, the tip side is +a),   s = side (Godot +X),   u = up (Godot +Y).
A point is a numpy vector np.array([a, s, u]) (helper `A(a, s, u)`).  `Ctx.to_b` converts to Blender axes (s, -a, u), applies the
global `scale`, `roll` (rotation about the shaft) and the left-hand mirror.  Origin: the right palm.  Edge-side convention: the
cutting edge of a one-edged weapon faces -u (down in the neutral grip), its spine / back faces +u.
Parts are written as   rows = [stations along the part][points around / across]   and go through `Ctx.grid`.
"""
import math
import random
from contextlib import contextmanager
import numpy as np
from .. import geo
from . import mats


# ------------------------------------------------------------------------------------------------ small math
def A(a=0.0, s=0.0, u=0.0):
    return np.array([a, s, u], float)


EA, ES, EU = A(1, 0, 0), A(0, 1, 0), A(0, 0, 1)


def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def curve(pts, x):
    """Piecewise linear lookup through [(x, y), ...]."""
    p = np.asarray(pts, float)
    return np.interp(x, p[:, 0], p[:, 1])


def smooth(arr, n=1):
    a = np.asarray(arr, float)
    for _ in range(n):
        q = np.pad(a, (1, 1), "edge"); a = (q[:-2] + 2 * a + q[2:]) / 4
    return a


def perp(v, ref=EU):
    """A unit vector perpendicular to v, as close to ref as possible."""
    v = unit(v); r = np.asarray(ref, float)
    if abs(np.dot(v, unit(r))) > 0.97: r = ES if abs(v[1]) < 0.9 else EU
    return unit(r - v * np.dot(r, v))


def rot_about(v, axis, ang):
    """Rodrigues rotation of vector v about unit axis."""
    axis = unit(axis); c, s = math.cos(ang), math.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1 - c)


def arc_pts(c, r, a0, a1, n, plane=(EA, EU)):
    """Points on an arc around c in the plane spanned by (p, q): c + r*(p cos t + q sin t)."""
    p, q = plane
    return [c + (p * math.cos(t) + q * math.sin(t)) * r for t in np.linspace(a0, a1, n)]


def bezier(p0, p1, p2, p3, n):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = [np.asarray(p, float) for p in (p0, p1, p2, p3)]
    return list((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)


# ------------------------------------------------------------------------------------------------ options
class Opts:
    """Nested option reader that remembers which keys were read, so typos in a model block can be reported."""

    def __init__(self, d, root=None, path=""):
        self.d = d if isinstance(d, dict) else {}
        self.root = root or self
        if root is None: self.seen = set()
        self.path = path

    def _mark(self, key):
        self.root.seen.add(self.path + key)

    def get(self, key, default=None):
        self._mark(key)
        v = self.d.get(key, default)
        if isinstance(default, float) and isinstance(v, int) and not isinstance(v, bool): v = float(v)
        return v

    __call__ = get

    def has(self, key):
        self._mark(key); return key in self.d and self.d[key] is not None

    def sub(self, key, short="type"):
        """Sub block. A bare string `"guard": "cloud"` means {"type": "cloud"}; false means {"type": "none"}."""
        self._mark(key)
        v = self.d.get(key)
        if v is None or v is True: v = {}
        elif v is False: v = {short: "none"}
        elif not isinstance(v, dict): v = {short: v}
        return Opts(v, self.root, self.path + key + ".")

    def sub_style(self, key, styles, default=None):
        """Like sub(), but `style` picks a base dict from `styles` that the user's keys override."""
        self._mark(key)
        v = self.d.get(key)
        if v is None or v is True: v = {}
        elif v is False: v = {"type": "none"}
        elif not isinstance(v, dict): v = {"style": v}
        self.root.seen.add(self.path + key + ".style")
        st = v.get("style", default)
        if st is not None and st not in styles: raise ValueError(f"unknown {key} style '{st}', choose from {sorted(styles)}")
        merged = merge(styles.get(st, {}), {k: x for k, x in v.items() if k != "style"})
        return Opts(merged, self.root, self.path + key + ".")

    def items(self, key):
        """A list of option blocks (for example fuller or tassel lists)."""
        self._mark(key)
        v = self.d.get(key) or []
        if isinstance(v, dict): v = [v]
        return [Opts(x if isinstance(x, dict) else {}, self.root, f"{self.path}{key}[{i}].") for i, x in enumerate(v)]

    def unused(self, d=None, path=""):
        d = self.d if d is None else d; out = []
        for k, v in d.items():
            if k.startswith("_") or k == "doc": continue
            p = path + k
            if isinstance(v, dict):
                if p in self.seen:
                    out += self.unused(v, p + ".")
                else:
                    out.append(p)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                if p not in self.seen: out.append(p)
                else:
                    for i, it in enumerate(v): out += self.unused(it, f"{p}[{i}].")
            elif p not in self.seen: out.append(p)
        return out


def merge(base, over):
    """Deep merge of two option dicts (over wins; lists are replaced)."""
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict): out[k] = merge(out[k], v)
        else: out[k] = v
    return out


# ------------------------------------------------------------------------------------------------ context
class Ctx:
    def __init__(self, model, mirror=False):
        self.model = model
        self.o = Opts(model)
        self.mir = -1.0 if mirror else 1.0
        self.b = geo.Builder(0)
        self.A0 = 0.0                       # weapon-frame offset: point (a) is stored at a - A0 so that the palm is the origin
        self.scale = float(self.o("scale", 1.0))
        self.base_roll = math.radians(self.o("roll", 0.0)); self.cr, self.sr = math.cos(self.base_roll), math.sin(self.base_roll)
        self.refl = None                    # reflect a about this value (builds a part pointing backwards)
        self.sockets = {}; self.cloth = []; self.zones = []; self.tips = None
        self.tier_min = {}
        self.rng = random.Random(int(self.o("seed", 1)))
        self.info = {}

    # ---- frame
    def to_b(self, R):
        """weapon frame (...,3) -> Blender (...,3)"""
        R = np.asarray(R, float)
        a, s, u = R[..., 0], R[..., 1], R[..., 2]
        if self.refl is not None: a = 2 * self.refl - a
        a = a - self.A0
        out = np.stack([(s * self.cr - u * self.sr) * self.mir, -a, s * self.sr + u * self.cr], -1)
        return out * self.scale

    @contextmanager
    def reflected(self, centre):
        """Mirror everything built inside the block about the plane a = centre (for parts that point backwards)."""
        old = self.refl; self.refl = centre
        try: yield
        finally: self.refl = old

    @contextmanager
    def rolled(self, deg):
        """Rotate everything built inside the block about the shaft axis by deg degrees."""
        old = (self.cr, self.sr); r = self.base_roll + math.radians(deg)
        self.cr, self.sr = math.cos(r), math.sin(r)
        try: yield
        finally: self.cr, self.sr = old

    def G(self, p):
        """weapon frame point -> Godot axes list (for sockets and tips)."""
        b = self.to_b(np.asarray(p, float))
        return [round(float(b[0]), 4), round(float(b[2]), 4), round(float(-b[1]), 4)]

    def Gdir(self, d):
        b = self.to_b(np.asarray(d, float) + self.A0 * EA) - self.to_b(self.A0 * EA)
        return [round(float(b[0]), 4), round(float(b[2]), 4), round(float(-b[1]), 4)]

    def mat(self, name): return self.b.mat(name)

    # ---- raw emission
    def grid(self, rows, mat, orient="row", uvs=1.0, aux=0.0, uv=None, crisp=False):
        """rows: [stations][points] in the weapon frame (list or array (nv,nu,3)).  Quads between neighbours; collapsed rows
        (blade tips, lathe poles) become triangles; rings that return to their first column / row are welded so that smooth
        shading runs over the seam.  orient: 'row' (normal points away from each row's centroid), a weapon-frame point, an
        array of per-row points, ('dir', vector) (normal points along vector), or None (keep the winding)."""
        R = np.asarray(rows, float)
        nv, nu = R.shape[:2]
        if nv < 2 or nu < 2: return
        if crisp and nu > 2:
            for j in range(nu - 1): self.grid(R[:, j:j + 2], mat, orient, uvs, aux, None, False)
            return
        Bp = self.to_b(R)
        flip = False
        if orient is not None:
            P0 = Bp[:-1, :-1]; n = np.cross(Bp[:-1, 1:] - P0, Bp[1:, :-1] - P0)
            c = (Bp[:-1, :-1] + Bp[1:, 1:]) * 0.5
            if isinstance(orient, tuple) and orient[0] == "dir":
                dvec = self.to_b(np.asarray(orient[1], float) + self.A0 * EA) - self.to_b(self.A0 * EA)
                sgn = (n * dvec).sum()
            else:
                if isinstance(orient, str): ref = Bp.mean(1)[:-1, None, :]
                else:
                    o = np.asarray(orient, float)
                    ref = self.to_b(o)[None, None, :] if o.ndim == 1 else self.to_b(o)[:-1, None, :]
                sgn = (n * (c - ref)).sum()
            flip = sgn < 0
        # metric uv: u along rows (middle column), v along columns (middle row)
        mid_c = Bp[:, nu // 2]; mid_r = Bp[nv // 2]
        U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid_c, axis=0), axis=1))]) * uvs
        Vv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid_r, axis=0), axis=1))]) * uvs
        if uv is not None: U, Vv = np.asarray(uv[0], float), np.asarray(uv[1], float)
        # vertex indices with welding
        eps = 1e-6
        wrap_c = np.abs(Bp[:, -1] - Bp[:, 0]).max() < eps and nu > 2
        wrap_r = np.abs(Bp[-1] - Bp[0]).max() < eps and nv > 2
        idx = -np.ones((nv, nu), int); vs = []
        for i in range(nv):
            if wrap_r and i == nv - 1: idx[i] = idx[0]; continue
            row = Bp[i]
            if np.abs(row - row[0]).max() < eps:
                vs.append(tuple(row[0])); idx[i, :] = len(vs) - 1; continue
            for j in range(nu):
                if wrap_c and j == nu - 1: idx[i, j] = idx[i, 0]; continue
                vs.append(tuple(row[j])); idx[i, j] = len(vs) - 1
        fs, f1 = [], []
        for i in range(nv - 1):
            for j in range(nu - 1):
                cs = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                if flip: cs = cs[::-1]
                ids = [int(idx[c]) for c in cs]
                keep = [k for k in range(4) if ids[k] != ids[k - 1]]
                # drop corners that sit on the same point as the previous kept corner (collapsed ends, zero length quads)
                pk = [Bp[cs[k]] for k in keep]
                keep2 = [k for n_, k in enumerate(keep) if np.abs(pk[n_] - pk[n_ - 1]).max() > 3e-5]
                if len(keep2) < 3: continue
                p3 = [Bp[cs[k]] for k in keep2]
                if len(keep2) == 3: area = np.linalg.norm(np.cross(p3[1] - p3[0], p3[2] - p3[0]))
                else: area = np.linalg.norm(np.cross(p3[2] - p3[0], p3[3] - p3[1]))
                if area < 2e-9: continue
                keep = keep2
                fs.append([ids[k] for k in keep]); f1.append([(float(U[cs[k][0]]), float(Vv[cs[k][1]])) for k in keep])
        if fs: self.b.push_faces(vs, fs, None, f1, f1, mat, aux)

    # ---- primitives
    def tube(self, path, rad, mat, seg=8, flat=(1.0, 1.0), closed=False, up=None, cap=(False, False), uvs=1.0, crisp=False, phase=0.0):
        """Round (or elliptic: flat=(f_up, f_side)) tube along a polyline in the weapon frame.  rad: number or list.
        up: reference direction of the section's first axis (vector or one per point).  cap=(start, end)."""
        path = [np.asarray(p, float) for p in path]; n = len(path)
        if n < 2: return
        rad = [float(rad)] * n if not hasattr(rad, "__len__") else list(rad)
        Ts = []
        for i in range(n):
            a = path[(i - 1) % n] if closed else path[max(i - 1, 0)]
            b = path[(i + 1) % n] if closed else path[min(i + 1, n - 1)]
            Ts.append(unit(b - a))
        rows = []; N = None
        for i in range(n):
            ref = EU if up is None else (np.asarray(up[i], float) if np.ndim(up) == 2 else np.asarray(up, float))
            Ni = ref - Ts[i] * np.dot(ref, Ts[i])
            if np.linalg.norm(Ni) < 0.2:
                Ni = (N - Ts[i] * np.dot(N, Ts[i])) if N is not None else perp(Ts[i], ES)
                if np.linalg.norm(Ni) < 1e-6: Ni = perp(Ts[i], ES)
            Ni = unit(Ni); N = Ni; B = np.cross(Ts[i], Ni)
            rows.append([path[i] + (Ni * math.cos(q) * flat[0] + B * math.sin(q) * flat[1]) * rad[i] for q in np.linspace(phase, phase + 2 * math.pi, seg + 1)])
        if closed: rows.append(rows[0])
        self.grid(rows, mat, "row", uvs, crisp=crisp)
        if cap[0]: self.cap(rows[0][:-1], -Ts[0], mat)
        if cap[1]: self.cap(rows[-1][:-1], Ts[-1], mat)

    def cap(self, ring, outward, mat):
        """Closes a ring (list of points, not repeated) with a fan; the normal faces `outward`."""
        ring = [np.asarray(p, float) for p in ring]; c = sum(ring) / len(ring)
        rows = [[c] * (len(ring) + 1), ring + [ring[0]]]
        self.grid(rows, mat, ("dir", outward))

    def lathe(self, prof, mat, at=(0, 0, 0), axis=EA, xd=EU, seg=20, sx=1.0, sy=1.0, ang=(0.0, 2 * math.pi), uvs=1.0, orient="row", lobes=None, crisp=False):
        """Surface of revolution. prof: [(radius, height along axis), ...]. sx / sy stretch the section along xd / (axis x xd).
        lobes = (n, depth[, 'soft']): radius is multiplied by 1 - depth*|sin(n q / 2)| (crisp petal ridges) or a soft cosine."""
        at = np.asarray(at, float); axis = unit(axis); xd = perp(axis, xd); yd = np.cross(axis, xd)
        qs = np.linspace(ang[0], ang[1], seg + 1)
        if lobes:
            m = (1 - lobes[1] * np.abs(np.sin(lobes[0] * qs / 2))) if len(lobes) < 3 else (1 - lobes[1] * (0.5 + 0.5 * np.cos(lobes[0] * qs)))
        else: m = np.ones(len(qs))
        rows = [[at + axis * h + (xd * math.cos(q) * sx + yd * math.sin(q) * sy) * r * mq for q, mq in zip(qs, m)] for r, h in prof]
        self.grid(rows, mat, orient, uvs, crisp=crisp)

    def ring(self, c, normal, R, r, mat, seg=24, tseg=6, flat=(1.0, 1.0), ang=None):
        """Torus: major radius R around normal at c, tube radius r."""
        c = np.asarray(c, float); nrm = unit(normal); p = perp(nrm, EU); q = np.cross(nrm, p)
        if ang is None:
            pts = [c + (p * math.cos(t) + q * math.sin(t)) * R for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)]
            self.tube(pts, r, mat, tseg, flat, closed=True, up=nrm)
        else:
            pts = [c + (p * math.cos(t) + q * math.sin(t)) * R for t in np.linspace(ang[0], ang[1], seg)]
            self.tube(pts, r, mat, tseg, flat, up=nrm, cap=(True, True))

    def ball(self, c, r, mat, seg=12, rings=8, st=(1.0, 1.0, 1.0)):
        """Ellipsoid centred at c with semi axes r*st along (a, s, u)."""
        c = np.asarray(c, float); rows = []
        for t in np.linspace(0, math.pi, rings + 1):
            rows.append([c + EA * (-math.cos(t)) * r * st[0] + (ES * math.cos(q) * st[1] + EU * math.sin(q) * st[2]) * math.sin(t) * r for q in np.linspace(0, 2 * math.pi, seg + 1)])
        self.grid(rows, mat, "row")

    def plate(self, outline, plane, mat, thick, bevel=0.7, centre=None, rim=0.4, axes=None):
        """Lens-shaped solid plate from a 2D outline (list of (x, y), star-shaped around its centroid).  plane = ('a','u','s'):
        outline coordinates go to the first two axes, thickness along the third.  thick = half thickness at the centre,
        bevel = how far the flat top reaches (0 = knife-edge lens, 1 = flat slab), rim = half thickness left at the rim."""
        ax = {"a": EA, "s": ES, "u": EU}; X, Y, Z = (ax[c] for c in plane)
        O = np.asarray(outline, float); c = O.mean(0) if centre is None else np.asarray(centre, float)
        rows = []
        for k, (sc, z) in enumerate([(0.0, 1.0), (bevel * 0.6, 0.99), (bevel, 0.96), (0.95, rim), (1.0, 0.0), (0.95, -rim), (bevel, -0.96), (bevel * 0.6, -0.99), (0.0, -1.0)]):
            rows.append([X * (c[0] + (p[0] - c[0]) * sc) + Y * (c[1] + (p[1] - c[1]) * sc) + Z * thick * z for p in list(O) + [O[0]]])
        ctr = X * c[0] + Y * c[1]
        self.grid(rows, mat, ctr)

    # ---- sockets, zones, cloth
    def socket(self, name, p): self.sockets[name] = self.G(p)

    def grip_zone(self, a0, a1, radius): self.zones.append((a0, a1, radius))

    def tassel(self, p, length, width, mat="tassel", n=1, kind="tassel", pins=None):
        """Registers a cloth attachment for the engine (header `cloth`) and a socket."""
        pts = [self.G(p)] if pins is None else [self.G(q) for q in pins]
        self.cloth.append({"kind": kind, "bone": "", "pins": pts, "len": round(float(length) * self.scale, 3),
                           "width": [round(float(width[0]) * self.scale, 3), round(float(width[1]) * self.scale, 3)], "material": mat, "drag": 0.97, "air": 3.0, "gpu": False})
        self.sockets.setdefault("tassel", []).append(self.G(p))

    # ---- output
    def tri_count(self):
        return sum(1 if len(f) == 3 else 2 for f in self.b.FS)

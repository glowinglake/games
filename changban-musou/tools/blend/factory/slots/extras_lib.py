"""Shared helpers of the extras modules (extras.py, extras_wear.py, extras_cloth.py, extras_back.py).  Not a slot module: registers no style.

Everything is Blender axes (+X wearer's left, -Y front, +Z up), metres of the reference male; heights through c.Z(z) when they depend on the body.
Weights: every helper takes `w`, a function (point, row, col) -> weight vector; use W(c, "chest") for a rigid item on one bone,
or Wh(c, {...}) to blend by height.

  W(c, bone)                  weight function: 100 % one bone
  box(c, ctr, ax, ay, az, hx, hy, hz, mat, w)     oriented box (ax, ay, az unit axes; half sizes hx, hy, hz); `taper` shrinks the +az end
  cyl(c, p0, p1, r0, r1, mat, w, seg=12, caps=True)   straight (tapered) cylinder, closed
  ball(c, ctr, r, mat, w, seg=12, sy=1.0)             sphere / ellipsoid
  ring(c, ctr, axis, R, r, mat, w, seg=20, tseg=6)    torus
  band(c, pts, width, thick, mat, w, up=None)         flat strap along a polyline (round edges not needed): ribbon of constant width with thickness
  card(c, p, u, v, mat, w, uv=((0,0),(1,0),(1,1),(0,1)), two_sided=True)   one quad p, p+u, p+u+v, p+v (cards of feathers, flags, paper)
  back_point(c, z, x=0, off=.03)   point behind the torso at height z (z is a body height, not scaled), x sideways; hip_point(c, side, z, off)
  torso_at(c, z, t, off)           = c.torso_point
  attach(c, name, pos, bone, dir)  c.socket
Budget: at most 4000 triangles per extra.  UV2 is metric (metres) for tiling presets; unique-UV presets (feather cards, beast_relief, flags) need uv1:
card() writes (0..1) unique UVs as uv1 and metric as uv2.
"""
import math
import numpy as np
from mathutils import Vector as V
from ..core import IDX, BONES, hexc
from ..geo import ss


def W(c, bone):
    return lambda p, *_: c.one(bone)


def Wh(c, pairs):
    """Blend by height: pairs = [(z, bone), ...] ascending z; weights interpolate between neighbours."""
    zs = [p[0] for p in pairs]
    def w(p, *_):
        z = V(p).z; r = np.zeros(len(BONES))
        if z <= zs[0]: r[IDX[pairs[0][1]]] = 1; return r
        if z >= zs[-1]: r[IDX[pairs[-1][1]]] = 1; return r
        for i in range(len(zs) - 1):
            if zs[i] <= z <= zs[i + 1]:
                a = (z - zs[i]) / (zs[i + 1] - zs[i]); r[IDX[pairs[i][1]]] += 1 - a; r[IDX[pairs[i + 1][1]]] += a; return r
    return w


def _uv(P, su=1.0):
    return Builder_metric(P, su)


def Builder_metric(P, su=1.0):
    P_ = np.array(P); nv, nu = P_.shape[:2]
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P_[nv // 2], axis=0), axis=1))])
    v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P_[:, nu // 2], axis=0), axis=1))])
    return [[(u[j] * su, v[i] * su) for j in range(nu)] for i in range(nv)]


def box(c, ctr, ax, ay, az, hx, hy, hz, mat, w, taper=1.0, seg=1):
    """Closed oriented box; taper < 1 shrinks the +az end (a wedge or a tapered block)."""
    b = c.b; ctr = V(ctr); A = [V(ax).normalized() * hx, V(ay).normalized() * hy, V(az).normalized() * hz]; g = np.linspace(-1, 1, seg + 1)
    def pt(q):
        k = 1 + (taper - 1) * (q[2] + 1) / 2
        return ctr + A[0] * q[0] * k + A[1] * q[1] * k + A[2] * q[2]
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for sg in (-1, 1):
            P = []
            for u in g:
                row = []
                for v in g:
                    q = [0, 0, 0]; q[i] = sg; q[j] = u; q[k] = v; row.append(pt(q))
                P.append(row)
            b.grid(P, Builder_metric(P), w, mat, ref=ctr)


def cyl(c, p0, p1, r0, r1, mat, w, seg=12, caps=True, rows=1, bulge=0.0):
    """Closed (tapered) cylinder from p0 to p1.  bulge: barrel swell of the radius at the middle (fraction of the radius)."""
    b = c.b; p0 = V(p0); p1 = V(p1); ax = (p1 - p0).normalized(); up = ax.orthogonal().normalized(); bb = ax.cross(up)
    path = [p0 + (p1 - p0) * (i / rows) for i in range(rows + 1)]
    rad = [(r0 + (r1 - r0) * i / rows) * (1 + bulge * math.sin(math.pi * i / rows)) for i in range(rows + 1)]
    b.tube(path, rad, mat, w, seg, up=[up] * len(path), ref_cap=False)
    if caps:
        for p, r, o in ((p0, r0, p1), (p1, r1, p0)):
            b.cap_fan([p + (up * math.cos(q) + bb * math.sin(q)) * r for q in np.linspace(0, 2 * math.pi, seg, endpoint=False)], p, w, mat, ref=o)


def ball(c, ctr, r, mat, w, seg=12, sy=1.0, axis=(0, 0, 1)):
    prof = [(r * math.sin(a) , r * sy * math.cos(a)) for a in np.linspace(0, math.pi, 9)]
    prof = [(max(x, .0004), h) for x, h in prof]
    c.b.lathe(prof, V(ctr), V(axis), V(axis).orthogonal(), mat, w, seg=seg)


def ring(c, ctr, axis, R, r, mat, w, seg=20, tseg=6):
    ctr = V(ctr); axis = V(axis).normalized(); xd = axis.orthogonal().normalized(); yd = axis.cross(xd)
    path = [ctr + (xd * math.cos(q) + yd * math.sin(q)) * R for q in np.linspace(0, 2 * math.pi, seg, endpoint=False)]
    c.b.tube(path, r, mat, w, tseg, closed=True, up=[axis] * seg)


def band(c, pts, width, thick, mat, w, up=None, ref=None):
    """Flat strap along `pts`: a two-sided ribbon of `width` (across `up`, default the surface normal away from the body axis) with a thin edge."""
    b = c.b; pts = [V(p) for p in pts]; n = len(pts); rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        nn = V(up[i]) if up is not None and hasattr(up, "__len__") else V((p.x, p.y - c.cy(p.z), 0)); nn = (nn - t * nn.dot(t)); nn = nn.normalized() if nn.length > 1e-5 else t.orthogonal()
        s = t.cross(nn).normalized()
        rows.append([p + s * width / 2 + nn * thick / 2, p - s * width / 2 + nn * thick / 2, p - s * width / 2 - nn * thick / 2, p + s * width / 2 - nn * thick / 2, p + s * width / 2 + nn * thick / 2])
    b.grid(rows, Builder_metric(rows), w, mat, ref=ref if ref is not None else (lambda p: V((0, c.cy(p[2]), p[2]))))


def card(c, p, u, v, mat, w, uv=((0, 0), (1, 0), (1, 1), (0, 1)), two_sided=True, aux=0.0):
    """One quad p, p+u, p+u+v, p+v with unique UV1 `uv` and metric UV2 (for tiling presets)."""
    p = V(p); u = V(u); v = V(v); pts = [p, p + u, p + u + v, p + v]
    lu, lv = u.length, v.length; m2 = [(0, 0), (lu, 0), (lu, lv), (0, lv)]
    fs = [[0, 1, 2], [0, 2, 3]]; vs = pts; ws = [w(q, 0, i) for i, q in enumerate(vs)]
    fuv1 = [[uv[i] for i in f] for f in fs]; fuv2 = [[m2[i] for i in f] for f in fs]
    c.b.push_faces(vs, fs, ws, fuv1, fuv2, mat, aux)
    if two_sided:
        fs2 = [f[::-1] for f in fs]
        c.b.push_faces(vs, fs2, ws, [[uv[i] for i in f] for f in fs2], [[m2[i] for i in f] for f in fs2], mat, aux)


def torso_at(c, z, t, off):
    return c.torso_point(z, t, off)


def back_point(c, z, x=0.0, off=.03):
    """Point behind the torso at height z (metres, already body-scaled) and sideways offset x."""
    t = math.pi + math.asin(max(-.9, min(.9, x / max(c.Rt(z, math.pi) + off, .1))))
    return c.torso_point(z, t, off)


def hip_point(c, side, z, off=.03):
    """Point at the hip on side 'l' or 'r' (pure sideways, t = +-90 degrees)."""
    return c.torso_point(z, (1 if side == "l" else -1) * math.pi / 2, off)


def attach(c, name, pos, bone=None, dir=None):
    c.socket(name, pos, bone, dir)

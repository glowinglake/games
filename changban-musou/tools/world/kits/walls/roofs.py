"""Han-style tiled roofs for the walls kit: curved hip roofs with up-turned eaves, skirt roofs, ridge tubes, chiwei, finials, eave discs."""
import math
from common import *


def _profile(d, dmax, rise, pwr, curl, dc):
    s = d / dmax
    y = rise * (s ** pwr)
    if d < dc:
        y += curl * (1.0 - d / dc) ** 2
    return y


def chiwei(kit, x, y, z, dirx, size=1.0, rot=0.0, trim="roof_tile_dark"):
    """Upturned ridge-end ornament (Han chiwei) at ridge end (x,y,z) curling outwards along dirx (+1/-1) in the local x axis of the roof."""
    p = kit.part("roofdeco", trim)
    R = 0.62 * size
    path = []
    n = 9
    for i in range(n + 1):
        ph = 2.35 * i / n
        path.append(V(dirx * R * 0.95 * math.sin(ph), 0.0, R * (1.0 - math.cos(ph)) - 0.05 * size))
    def sec(i, s):
        a = 0.30 * size * (1.0 - 0.78 * s)
        b = 0.20 * size * (1.0 - 0.55 * s)
        return circle_section(1.0, 8, b, a)
    with p.at(T(x, y, z), Rz(rot)):
        p.sweep(path, sec, cap_end=True, cap_start=False, up=(0, 1, 0))
        # back fin (tooth row) so that the silhouette reads as a tail
        for k in range(3):
            ph = 0.5 + 0.55 * k
            cx = dirx * R * 0.95 * math.sin(ph)
            cz = R * (1.0 - math.cos(ph)) - 0.05 * size
            with p.at(T(cx - dirx * 0.12 * size, 0, cz + 0.06 * size), Ry(-dirx * (ph - 0.2))):
                p.box(-0.04 * size, -0.05 * size, 0, 0.04 * size, 0.05 * size, 0.30 * size * (1 - 0.15 * k))


def finial(kit, x, y, z, size=1.0, trim="bronze"):
    p = kit.part("roofdeco", trim)
    with p.at(T(x, y, z)):
        p.cyl(0, 0, 0, 0.35 * size, 0.30 * size, 0.2 * size, n=8, caps=("nz",))
        p.cyl(0, 0, 0.35 * size, 0.55 * size, 0.2 * size, 0.38 * size, n=8)
        p.cyl(0, 0, 0.55 * size, 0.95 * size, 0.38 * size, 0.0, n=8)
        p.cyl(0, 0, 0.95 * size, 1.15 * size, 0.07 * size, 0.0, n=6)


def hip_roof(kit, cx, cy, z0, a, b, rise, rot=0.0, curl=0.30, lift=None, ext=None, thick=0.26, dx=None, dy=None, pwr=1.5, rs=1.0,
             tile="roof_tile", ridge_trim="roof_tile_dark", under="wood_dark", discs=True, ornaments=True, oh=None, prefix="roof", seg=None, fascia="wood_dark"):
    """Curved hip roof. Plan: eave rectangle 2a x 2b centred (cx, cy), ridge along local x (a >= b). z0 = eave line height (before curl/lift),
    rise = height of the ridge (or of the cut line when dx/dy are given) above z0. dx, dy = horizontal run of the slopes (default b: full roof with ridge).
    With dx < a and dy < b the roof is a skirt (waist) roof that stops at the inner rectangle (a - dx, b - dy). Returns dict(top=ridge z)."""
    if a < b:
        a, b = b, a
        dx, dy = dy, dx
        rot += math.pi / 2
    full = dx is None and dy is None
    dx = b if dx is None else dx
    dy = b if dy is None else dy
    lift = 0.04 * a + 0.1 if lift is None else lift
    ext = 0.03 * a + 0.05 if ext is None else ext
    oh = 0.9 if oh is None else oh
    top = kit.part(prefix + ".tile", tile)
    und = kit.part(prefix + ".under", under)
    fas = kit.part(prefix + ".fascia", fascia)
    rid = kit.part(prefix + ".ridge", ridge_trim)
    dsc = kit.part(prefix + ".disc", ridge_trim)

    def tsamples(run):
        dc = min(1.2, run * 0.4)
        tc = dc / run
        ts = [0.0, 0.14 * tc, 0.4 * tc, 0.75 * tc, tc]
        nrest = max(3, int(round((run - dc) / 1.1)))
        ts += [tc + (1.0 - tc) * i / nrest for i in range(1, nrest + 1)]
        return sorted(set(round(min(1.0, t), 5) for t in ts)), dc

    def pt(kind, u, t, run, dc):
        t = min(1.0, max(0.0, t))
        A = a if kind in (0, 2) else b
        Bd = b if kind in (0, 2) else a
        tx, ty = (dx, dy) if kind in (0, 2) else (dy, dx)   # run along the eave axis / along the depth axis
        e = ext * (abs(u) ** 3) * (1.0 - t) ** 1.2
        along = u * (A - t * tx) + (e if u > 0 else -e if u < 0 else 0.0)
        depth = Bd - t * ty + e
        d = t * run
        z = z0 + rise * (t ** pwr) + (curl * (1.0 - d / dc) ** 2 if d < dc else 0.0) + lift * (abs(u) ** 2.5) * (1.0 - t) ** 1.5
        if kind == 0:
            return V(along, -depth, z)
        if kind == 1:
            return V(depth, along, z)
        if kind == 2:
            return V(-along, depth, z)
        return V(-depth, -along, z)

    M = T(cx, cy, 0) @ Rz(rot)
    edges, grids = [], []
    for kind in range(4):
        A = a if kind in (0, 2) else b
        run = dy if kind in (0, 2) else dx
        ts, dc = tsamples(run)
        nu = seg if seg else max(6, min(14, int(A * 0.9)))
        us = [-1.0 + 2.0 * i / nu for i in range(nu + 1)]
        P = [[pt(kind, u, t, run, dc) for u in us] for t in ts]
        vcum = [0.0] * len(us)
        UV = []
        tx = dx if kind in (0, 2) else dy
        for ri, t in enumerate(ts):
            if ri > 0:
                for ci in range(len(us)):
                    vcum[ci] += (P[ri][ci] - P[ri - 1][ci]).length
            UV.append([(us[ci] * (A - t * tx) + (0.0 if kind < 2 else 0.5), vcum[ci]) for ci in range(len(us))])
        with top.at(M):
            top.grid(P, UV, smooth=True, hint=lambda c: V(c.x - cx, c.y - cy, 3.0))
        edges.append(P[0])
        grids.append((ts, run, dc))
    ring = []
    for kind in range(4):
        ring += edges[kind][:-1]
    ring.append(ring[0])
    inner = lambda q: V(q.x * (a - oh) / a, q.y * (b - oh) / b, z0 - thick)
    with fas.at(M):
        for i in range(len(ring) - 1):
            q0, q1 = ring[i], ring[i + 1]
            cen = (q0 + q1) / 2
            ln = (q1 - q0).length
            fas.face([q0 - V(0, 0, thick), q1 - V(0, 0, thick), q1, q0], hint=V(cen.x, cen.y, 0), uv=[(0, 0), (ln, 0), (ln, thick), (0, thick)])
    with und.at(M):
        for i in range(len(ring) - 1):
            q0, q1 = ring[i], ring[i + 1]
            und.face([q0 - V(0, 0, thick), inner(q0), inner(q1), q1 - V(0, 0, thick)], hint=(0, 0, -1))
        und.face([inner(V(-a, -b, 0)), inner(V(a, -b, 0)), inner(V(a, b, 0)), inner(V(-a, b, 0))], hint=(0, 0, -1))
    if discs:
        with dsc.at(M):
            for i in range(len(ring) - 1):
                q0, q1 = ring[i], ring[i + 1]
                Ls = (q1 - q0).length
                k = max(1, int(Ls / 0.27))
                t_ = (q1 - q0).normalized()
                out = V(t_.y, -t_.x, 0)
                n = (out + V(0, 0, 0.25)).normalized()
                up = t_.cross(n)
                r = 0.095 * rs
                for j in range(k):
                    c = q0 + (q1 - q0) * ((j + 0.5) / k) + out * 0.015 - V(0, 0, 0.02)
                    P6 = [c + t_ * math.cos(2 * math.pi * m / 6) * r + up * math.sin(2 * math.pi * m / 6) * r for m in range(6)]
                    dsc.face(P6, hint=n, uv=[(0.5 + 3 * math.cos(2 * math.pi * m / 6), 0.5 + 3 * math.sin(2 * math.pi * m / 6)) for m in range(6)])
    info = {"top": z0 + rise}
    if ornaments:
        r0 = 0.17 * rs
        with rid.at(M):
            for kind, u in ((0, -1.0), (0, 1.0), (2, -1.0), (2, 1.0)):
                ts, run, dc = grids[kind]
                path = [pt(kind, u, t, run, dc) + V(0, 0, r0 * 0.35) for t in ts]
                rid.sweep(path, lambda i, s, r0=r0: circle_section(r0 * (1.15 - 0.25 * s), 6, 1.0, 0.8), cap_end=True, cap_start=True)
            if full and a > b:
                ts, run, dc = grids[0]
                p0, p1 = pt(0, -1.0, 1.0, run, dc) + V(0, 0, r0 * 0.5), pt(0, 1.0, 1.0, run, dc) + V(0, 0, r0 * 0.5)
                path = [p0 + (p1 - p0) * (i / 6.0) for i in range(7)]
                rid.sweep(path, lambda i, s, r0=r0: circle_section(r0 * 1.25, 6, 1.0, 0.9), cap_end=True, cap_start=True)
        if full:
            if a > b:
                ts, run, dc = grids[0]
                for sgn in (-1, 1):
                    e0 = pt(0, sgn, 1.0, run, dc)
                    q = M @ V(e0.x, e0.y, e0.z + 0.05)
                    chiwei(kit, q.x, q.y, q.z, sgn, size=rs * min(1.6, 0.55 + 0.045 * a), rot=rot)
            else:
                q = M @ V(0, 0, z0 + rise)
                finial(kit, q.x, q.y, q.z, size=rs * min(1.6, 0.6 + 0.05 * a))
    return info


def skirt_roof(kit, cx, cy, z0, a, b, ia, ib, rise, **kw):
    """Lower 'waist' roof of a multi-storey tower: eave rectangle (a, b); it joins the upper storey wall at the inner rectangle (ia, ib) at z0 + rise."""
    return hip_roof(kit, cx, cy, z0, a, b, rise, dx=a - ia, dy=b - ib, **kw)

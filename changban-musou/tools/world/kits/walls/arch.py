"""Timber-frame architecture helpers: columns, dougong brackets, colonnade storeys, studded door leaves, crenellated decks, arched openings."""
import math
from common import *
from roofs import *


def column(kit, x, y, z0, z1, r=0.28, n=10, trim="wood_red"):
    p = kit.part("cols", trim)
    p.cyl(x, y, z0 + 0.2, z1, r, r * 0.88, n=n, caps=("pz",))
    b = kit.part("colbase", "stone")
    b.cyl(x, y, z0, z0 + 0.2, r * 1.5, r * 1.35, n=n, caps=("pz",))


def dougong(kit, x, y, z, rot, s=1.0, tiers=2):
    """Bracket cluster on a column top at (x, y, z). rot = yaw (radians) of the outward direction (0 = outward is +y). Reach ~1.4 s."""
    p = kit.part("dougong", "wood_dark")
    q = kit.part("dougong2", "wood_red")
    with p.at(T(x, y, z), Rz(rot), S(s)):
        p.box(-0.26, -0.26, 0.0, 0.26, 0.26, 0.2)                    # ludou
        with q.at(T(x, y, z), Rz(rot), S(s)):
            q.box(-0.11, -0.3, 0.2, 0.11, 1.0, 0.38)                 # outward arm
            q.box(-0.75, -0.11, 0.2, 0.75, 0.11, 0.38)               # facade arm
        p.box(-0.15, 0.8, 0.38, 0.15, 1.1, 0.56)                     # dou at the arm tip
        p.box(-0.7, -0.15, 0.38, -0.4, 0.15, 0.56)
        p.box(0.4, -0.15, 0.38, 0.7, 0.15, 0.56)
        if tiers > 1:
            with q.at(T(x, y, z), Rz(rot), S(s)):
                q.box(-0.1, -0.3, 0.56, 0.1, 1.45, 0.74)
                q.box(-1.1, -0.1, 0.56, 1.1, 0.1, 0.74)
            p.box(-0.14, 1.25, 0.74, 0.14, 1.55, 0.92)
            p.box(-1.1, -0.14, 0.74, -0.8, 0.14, 0.92)
            p.box(0.8, -0.14, 0.74, 1.1, 0.14, 0.92)


def beam_ring(kit, cx, cy, hx, hy, z, h=0.34, t=0.28, trim="wood_red"):
    """Horizontal lintel beams around a rectangle (outer half sizes hx, hy)."""
    p = kit.part("beams", trim)
    p.box(cx - hx, cy - hy, z, cx + hx, cy - hy + t, z + h)
    p.box(cx - hx, cy + hy - t, z, cx + hx, cy + hy, z + h)
    p.box(cx - hx, cy - hy + t, z, cx - hx + t, cy + hy - t, z + h)
    p.box(cx + hx - t, cy - hy + t, z, cx + hx, cy + hy - t, z + h)


def window(kit, x, y, z, w, h, facing, rot_ok=True):
    """Lattice window on a plaster wall; facing = yaw of the outward direction (0: outward +y)."""
    f = kit.part("frames", "wood_red")
    d = kit.part("lattice", "wood_dark")
    with f.at(T(x, y, z), Rz(facing)):
        f.box(-w / 2 - 0.08, -0.04, -h / 2 - 0.08, w / 2 + 0.08, 0.10, -h / 2)
        f.box(-w / 2 - 0.08, -0.04, h / 2, w / 2 + 0.08, 0.10, h / 2 + 0.08)
        f.box(-w / 2 - 0.08, -0.04, -h / 2, -w / 2, 0.10, h / 2)
        f.box(w / 2, -0.04, -h / 2, w / 2 + 0.08, 0.10, h / 2)
    with d.at(T(x, y, z), Rz(facing)):
        d.box(-w / 2, -0.02, -h / 2, w / 2, 0.04, h / 2, skip=("nz", "pz", "px", "nx", "ny"))
        n = max(3, int(w / 0.22))
        for i in range(1, n):
            xx = -w / 2 + w * i / n
            d.box(xx - 0.025, 0.0, -h / 2, xx + 0.025, 0.07, h / 2, skip=("nz", "pz", "ny"))
        for zz in (-h / 6, h / 6):
            d.box(-w / 2, 0.0, zz - 0.025, w / 2, 0.07, zz + 0.025, skip=("nz", "pz", "ny", "px", "nx"))


def storey(kit, cx, cy, z0, nx, ny, bx, by, h, r=0.3, infill="wall", windows=True, bracket=True, door_side=None, rot=0.0, deck=True, wall_in=0.12, fascia_trim="wood_red"):
    """Colonnade storey: columns on the rectangle (nx x ny bays), plaster infill with lattice windows, lintel beams, floor deck, dougong on columns.
    Returns dict(top=z of the lintel top, hx, hy). rot rotates the whole storey around (cx, cy)."""
    hx, hy = nx * bx / 2, ny * by / 2
    M = T(cx, cy, 0) @ Rz(rot)
    out = {"hx": hx, "hy": hy}

    def P(x, y):
        v = M @ V(x, y, 0)
        return v.x, v.y
    if deck:
        d = kit.part("floor", "wood_plank")
        with d.at(M):
            d.box(-hx - 0.6, -hy - 0.6, z0 - 0.3, hx + 0.6, hy + 0.6, z0)
        f = kit.part("floorfascia", "wood_dark")
        with f.at(M):
            for (a, b, c, e) in ((-hx - 0.62, -hy - 0.62, hx + 0.62, -hy - 0.5), (-hx - 0.62, hy + 0.5, hx + 0.62, hy + 0.62), (-hx - 0.62, -hy - 0.5, -hx - 0.5, hy + 0.5), (hx + 0.5, -hy - 0.5, hx + 0.62, hy + 0.5)):
                f.box(a, b, z0 - 0.34, c, e, z0 - 0.02)
    zc = z0 + h
    for i in range(nx + 1):
        for j in range(ny + 1):
            if 0 < i < nx and 0 < j < ny:
                continue
            x, y = -hx + i * bx, -hy + j * by
            px, py = P(x, y)
            column(kit, px, py, z0, zc, r)
    bm = kit.part("beams", "wood_red")
    with bm.at(M):
        for (a, b, c, e) in ((-hx - r, -hy - r, hx + r, -hy + r), (-hx - r, hy - r, hx + r, hy + r), (-hx - r, -hy + r, -hx + r, hy - r), (hx - r, -hy + r, hx + r, hy - r)):
            bm.box(a, b, zc, c, e, zc + 0.36)
    # infill walls set back from the column line
    wl = kit.part("plaster", "wall_plaster")
    fr = kit.part("frames", "wood_red")
    if infill:
        sides = [(0, -1, nx, bx, hy), (0, 1, nx, bx, hy), (-1, 0, ny, by, hx), (1, 0, ny, by, hx)]
        for sx, sy, nb, bw, half in sides:
            if door_side is not None and (sx, sy) == door_side:
                pass
            for k in range(nb):
                if sy != 0:
                    xa = -hx + k * bx + r
                    xb = -hx + (k + 1) * bx - r
                    yy = sy * (hy - wall_in)
                    with wl.at(M):
                        wl.box(xa, yy - 0.08, z0 + 0.05, xb, yy + 0.08, zc - 0.05)
                    if windows and h > 2.2 and (k % 1 == 0):
                        wx, wy = P((xa + xb) / 2, yy + sy * 0.1)
                        window(kit, wx, wy, z0 + h * 0.56, min(1.2, (xb - xa) * 0.55), h * 0.42, rot + (0.0 if sy > 0 else math.pi))
                else:
                    ya = -hy + k * by + r
                    yb = -hy + (k + 1) * by - r
                    xx = sx * (hx - wall_in)
                    with wl.at(M):
                        wl.box(xx - 0.08, ya, z0 + 0.05, xx + 0.08, yb, zc - 0.05)
                    if windows and h > 2.2:
                        wx, wy = P(xx + sx * 0.1, (ya + yb) / 2)
                        window(kit, wx, wy, z0 + h * 0.56, min(1.2, (yb - ya) * 0.55), h * 0.42, rot - math.pi / 2 * sx)
    if bracket:
        for i in range(nx + 1):
            for j in range(ny + 1):
                if 0 < i < nx and 0 < j < ny:
                    continue
                x, y = -hx + i * bx, -hy + j * by
                px, py = P(x, y)
                # outward direction: corners diagonal, edges perpendicular
                ox = -1 if i == 0 else (1 if i == nx else 0)
                oy = -1 if j == 0 else (1 if j == ny else 0)
                ang = math.atan2(-ox, oy)  # yaw so that local +y points along (ox, oy)
                dougong(kit, px, py, zc + 0.36, rot + ang, s=1.0)
        for k in range(nx):  # intermediate clusters between columns
            for sy in (-1, 1):
                px, py = P(-hx + (k + 0.5) * bx, sy * hy)
                dougong(kit, px, py, zc + 0.36, rot + (0.0 if sy > 0 else math.pi), s=0.85, tiers=1)
        for k in range(ny):
            for sx in (-1, 1):
                px, py = P(sx * hx, -hy + (k + 0.5) * by)
                dougong(kit, px, py, zc + 0.36, rot - math.pi / 2 * sx, s=0.85, tiers=1)
    out["top"] = zc + 0.36
    out["eave_z"] = zc + 0.36 + 0.95
    return out


def arch_pts(a, b, zs, n, x_from=-1.0, x_to=1.0):
    """Points of the elliptical arch (half width a, rise b above spring zs) for t in [x_from, x_to] (fractions of a)."""
    out = []
    for i in range(n + 1):
        t = x_from + (x_to - x_from) * i / n
        out.append((t * a, zs + b * math.sqrt(max(0.0, 1.0 - t * t))))
    return out


def merlon_ring(kit, hx, hy, z, sx=0.0, sy=0.0, trim="wall_rammed", cap_trim="roof_tile_dark", period=2.0, low=0.85, high=1.5, t=0.55, skip_rect=None):
    """Crenellated parapet around a rectangle (outer half sizes hx, hy) on a deck at height z; skip_rect = (x0,y0,x1,y1) where nothing is built."""
    par = kit.part("par", trim)
    cap = kit.part("cap", cap_trim)

    def inside_skip(x, y):
        return skip_rect and skip_rect[0] < x < skip_rect[2] and skip_rect[1] < y < skip_rect[3]
    for side in range(4):
        L_ = 2 * (hx if side in (0, 1) else hy)
        n = max(1, int(round(L_ / period)))
        d = L_ / n
        for k in range(n):
            u0 = -L_ / 2 + k * d
            # low wall piece + merlon
            for (a, b, top, is_m) in ((u0, u0 + d, z + low, False), (u0 + d * 0.2, u0 + d * 0.8, z + high, True)):
                if side == 0:
                    box = (a, hy - t, b, hy)
                elif side == 1:
                    box = (a, -hy, b, -hy + t)
                elif side == 2:
                    box = (hx - t, a, hx, b)
                else:
                    box = (-hx, a, -hx + t, b)
                mx, my = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if inside_skip(mx, my):
                    continue
                if is_m:
                    par.box(box[0], box[1], z + low, box[2], box[3], top - 0.1, skip=("nz",))
                    cap.box(box[0] - 0.05, box[1] - 0.05, top - 0.1, box[2] + 0.05, box[3] + 0.05, top, skip=("nz",))
                else:
                    par.box(box[0], box[1], z, box[2], box[3], top, skip=("nz",))
    # low wall top cap along the sides
    for (b0, b1) in (((-hx, hy - t), (hx, hy)), ((-hx, -hy), (hx, -hy + t)), ((-hx, -hy), (-hx + t, hy)), ((hx - t, -hy), (hx, hy))):
        cap.box(b0[0] - 0.04, b0[1] - 0.04, z + low, b1[0] + 0.04, b1[1] + 0.04, z + low + 0.08, skip=("nz",))


def door_leaf(kit, name, x_hinge, y_door, side, P_half, zs, zc, width, thick=0.30, nstud=(5, 6)):
    """One arched door leaf. side = -1 (left leaf: hinge at -P_half, free edge towards 0) or +1. Parts: <name> (wood), <name>.stud (iron), <name>.strap (iron), <name>.ring (bronze); all pivot at the hinge."""
    piv = (x_hinge, y_door, 0.0)
    wood = kit.part(name, "wood_dark", pivot=piv)
    stud = kit.part(name + ".stud", "iron", pivot=piv)
    strap = kit.part(name + ".strap", "iron", pivot=piv)
    ring = kit.part(name + ".ring", "bronze", pivot=piv)
    a = P_half
    b = zc - zs

    def ztop(x):
        return zs + b * math.sqrt(max(0.0, 1.0 - (x / a) ** 2)) - 0.04
    n = 8
    xh = x_hinge
    xe = x_hinge - side * width  # free edge (towards the centre: for the left leaf side=-1 -> xe = xh + width)
    pts = [xh + (xe - xh) * i / n for i in range(n + 1)]
    y0, y1 = y_door - thick / 2, y_door + thick / 2
    z_lo = 0.06
    for i in range(n):
        xa, xb = pts[i], pts[i + 1]
        wood.face([(xa, y1, z_lo), (xb, y1, z_lo), (xb, y1, ztop(xb)), (xa, y1, ztop(xa))], hint=(0, 1, 0))
        wood.face([(xa, y0, z_lo), (xb, y0, z_lo), (xb, y0, ztop(xb)), (xa, y0, ztop(xa))], hint=(0, -1, 0))
        wood.face([(xa, y0, ztop(xa)), (xb, y0, ztop(xb)), (xb, y1, ztop(xb)), (xa, y1, ztop(xa))], hint=(0, 0, 1))
    for xx, hnt in ((xh, (xh - xe, 0, 0)), (xe, (xe - xh, 0, 0))):
        wood.face([(xx, y0, z_lo), (xx, y1, z_lo), (xx, y1, ztop(xx)), (xx, y0, ztop(xx))], hint=hnt)
    # straps (horizontal) and studs
    for zz in (0.9, 2.5, zs - 0.6):
        xa, xb = (xh, xe) if xe > xh else (xe, xh)
        top = min(zz + 0.22, ztop(xa if abs(xa) > abs(xb) else xb) - 0.1)
        strap.box(xa, y0 - 0.03, zz, xb, y1 + 0.03, top, skip=("nz", "pz", "nx", "px"))
    cols, rows = nstud
    for c in range(cols):
        xx = xh + (xe - xh) * (0.12 + 0.76 * c / max(1, cols - 1))
        for r in range(rows):
            zz = 0.55 + r * (zs - 0.9) / max(1, rows - 1)
            if zz + 0.25 > ztop(xx) - 0.1:
                continue
            for yy, sg in ((y1 + 0.03, 1), (y0 - 0.03, -1)):
                with stud.at(T(xx, yy, zz), Rx(-math.pi / 2 * sg)):
                    stud.cyl(0, 0, 0, 0.1, 0.12, 0.05, n=6, caps=("pz",))
    # bronze ring handle near the free edge, outer face
    xr = xh + (xe - xh) * 0.9
    with ring.at(T(xr, y1 + 0.07, 2.2), Rx(math.pi / 2)):
        ring.sweep([(0.25 * math.cos(2 * math.pi * i / 12), 0.25 * math.sin(2 * math.pi * i / 12), 0.0) for i in range(13)], lambda i, s: circle_section(0.035, 5), cap_end=False, closed=True, up=(0, 0, 1))
        ring.cyl(0, 0, -0.04, 0.0, 0.12, 0.12, n=8, caps=("pz",))


def beam(p, A, B, w=0.16, h=None, up=(0, 0, 1)):
    """Oriented timber box between points A and B (cross-section w x h)."""
    A, B = Vector(A), Vector(B)
    h = w if h is None else h
    d = B - A
    ln = d.length
    if ln < 1e-6:
        return
    z = d.normalized()
    u = Vector(up)
    if abs(z.dot(u)) > 0.95:
        u = Vector((1, 0, 0))
    x = u.cross(z).normalized()
    y = z.cross(x)
    M = Matrix(((x.x, y.x, z.x, A.x), (x.y, y.y, z.y, A.y), (x.z, y.z, z.z, A.z), (0, 0, 0, 1)))
    with p.at(M):
        p.box(-w / 2, -h / 2, 0, w / 2, h / 2, ln)


def square_layers(p, hb, ht, z0, z1, n, lip=0.04, step=0.05, seed=0):
    """Square battered tower body with stepped rammed layers (half size hb at z0, ht at z1)."""
    R = rng(seed)
    for k in range(n):
        za, zb = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        ha, hz = lerp(hb, ht, k / n) + lip, lerp(hb, ht, (k + 1) / n) + lip - step
        hn = lerp(hb, ht, (k + 1) / n) + lip
        for side in range(4):
            c, s = math.cos(side * math.pi / 2), math.sin(side * math.pi / 2)

            def P(u, h, z):
                # u along the face, h = distance from the axis
                return (c * h - s * u, s * h + c * u, z)
            p.face([P(-ha, ha, za), P(ha, ha, za), P(hz, hz, zb), P(-hz, hz, zb)], hint=(c, s, 0.05))
            if k < n - 1:
                p.face([P(-hz, hz, zb), P(hz, hz, zb), P(hn, hn, zb), P(-hn, hn, zb)], hint=(0, 0, 1))

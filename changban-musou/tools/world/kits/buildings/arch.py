"""Buildings kit: Han-style architecture helpers (roofs with up-curved eaves, columns, brackets, walls, platforms, rubble)."""
import math, random
from mathutils import Vector
from lib import *

# ---------------------------------------------------------------- roofs
class Shape:
    """Roof slope profile. t = 0 at the ridge, t = 1 at the eave. a > 1 makes the slope concave (steep at the ridge, flat at the eave),
    up = lift of the eave tip at the middle of the eave, corner = lift at the corners (flying eaves), thick = tile slab thickness."""
    def __init__(self, a=1.35, up=0.08, corner=0.42, t_up=0.68, pw=1.7, thick=0.28):
        self.a, self.up, self.corner, self.t_up, self.pw, self.thick = a, up, corner, t_up, pw, thick
    def z(self, zr, ze, s, t):
        g = 1.0 - (1.0 - t) ** self.a
        L = self.up + (self.corner - self.up) * abs(2 * s - 1) ** 3
        return zr + (ze - zr) * g + L * sstep(self.t_up, 1.0, t) ** self.pw

class Hole:
    """Collapsed part of a roof (plan ellipse with a ragged edge)."""
    def __init__(self, cx, cy, rx, ry, seed=1.0):
        self.cx, self.cy, self.rx, self.ry, self.seed = cx, cy, rx, ry, seed
    def __call__(self, x, y):
        d = ((x - self.cx) / self.rx) ** 2 + ((y - self.cy) / self.ry) ** 2
        j = 0.28 * math.sin(x * 2.3 + self.seed) * math.cos(y * 3.1 - self.seed) + 0.16 * math.sin(x * 5.7 + y * 4.3)
        return d < 1.0 + j

def slope(k, grp, R0, R1, E0, E1, zr, ze, sh, nu, nv, hole=None, t_in=0.4, trim="roof_tile", under="wood_dark", rafter="charred", seed=0):
    R0 = Vector(R0); R1 = Vector(R1); E0 = Vector(E0); E1 = Vector(E1)
    dE = E1 - E0
    d = dE.normalized() if dE.length > 1e-6 else Vector((1, 0))
    P, UV, plan = [], [], []
    for j in range(nv + 1):
        t = j / nv
        row, pr = [], []
        for i in range(nu + 1):
            s = i / nu
            p2 = (R0 + (R1 - R0) * s) * (1 - t) + (E0 + (E1 - E0) * s) * t
            row.append(Vector((p2.x, p2.y, sh.z(zr, ze, s, t)))); pr.append(p2)
        P.append(row); plan.append(pr)
    for j in range(nv + 1):
        UV.append([None] * (nu + 1))
    for i in range(nu + 1):
        acc = 0.0
        for j in range(nv + 1):
            if j > 0: acc += (P[j][i] - P[j - 1][i]).length
            UV[j][i] = ((plan[j][i] - E0).dot(d), acc)
    def cell_hole(i, j):
        if hole is None: return False
        cx = sum(plan[jj][ii].x for jj in (j, j + 1) for ii in (i, i + 1)) / 4
        cy = sum(plan[jj][ii].y for jj in (j, j + 1) for ii in (i, i + 1)) / 4
        return hole(cx, cy)
    k.grid(grp, trim, P, UV=UV, facing=(0, 0, 1), skip=cell_hole)
    if under:
        m = 3
        U = []
        for jj in range(m):
            t = t_in + (1.0 - t_in) * jj / (m - 1)
            row = []
            for i in range(nu + 1):
                s = i / nu
                p2 = (R0 + (R1 - R0) * s) * (1 - t) + (E0 + (E1 - E0) * s) * t
                row.append(Vector((p2.x, p2.y, sh.z(zr, ze, s, t) - sh.thick)))
            U.append(row)
        def ucell(i, j):
            if hole is None: return False
            ts = [t_in + (1.0 - t_in) * jj / (m - 1) for jj in (j, j + 1)]
            tm = sum(ts) / 2; sm = (i + 0.5) / nu
            p2 = (R0 + (R1 - R0) * sm) * (1 - tm) + (E0 + (E1 - E0) * sm) * tm
            return hole(p2.x, p2.y)
        k.grid(grp, under, U, facing=(0, 0, -1), skip=ucell)
    if hole is not None and rafter:
        rnd = random.Random(seed + 7)
        for i in range(nu + 1):
            js = [j for j in range(nv) if cell_hole(min(i, nu - 1), j) or (i > 0 and cell_hole(i - 1, j))]
            if not js: continue
            j0, j1 = min(js), max(js) + 1
            if rnd.random() < 0.25: continue
            cut = rnd.uniform(0.35, 1.0)
            pts = [P[j][i] - Vector((0, 0, sh.thick + 0.1)) for j in range(j0, j1 + 1)]
            if len(pts) >= 2:
                m = max(2, int(round(1 + cut * (len(pts) - 1))))
                k.tube(grp, rafter, pts[:m], 0.20, 0.26)
    return P

def fascia(k, grp, row, drop, trim="roof_tile_dark", cx=0.0, cy=0.0):
    for a, b in zip(row[:-1], row[1:]):
        k.face(grp, trim, [a, b, b - Vector((0, 0, drop)), a - Vector((0, 0, drop))], out=((cx, cy, (a.z + b.z) / 2 - drop / 2)))

def finial(k, grp, base, dirn, height=0.75, curl=0.8, trim="roof_tile_dark", w0=0.42, tip=None):
    """Upturned ridge-end ornament. height/w0 in metres."""
    pts = []
    for n in range(9):
        u = n / 8
        pts.append((base[0] + dirn[0] * 0.55 * curl * u ** 2.2, base[1] + dirn[1] * 0.55 * curl * u ** 2.2, base[2] + height * u))
    k.tube(grp, trim, pts, w0, w0 * 0.9, taper=lambda u: 1.0 - 0.75 * u)
    if tip:
        p = pts[-1]
        k.ell(grp, tip, (p[0], p[1], p[2] + 0.04), (0.17, 0.17, 0.17), 6, 4)

def ridge_line(k, grp, a, b, w=0.52, h=0.42, trim="roof_tile_dark", hole=None, gap_seed=0):
    a = Vector(a); b = Vector(b)
    n = max(2, int((b - a).length / 1.2))
    pts = [a + (b - a) * (i / n) for i in range(n + 1)]
    if hole is None:
        k.tube(grp, trim, pts, w, h)
        return
    run = []
    for p in pts + [None]:
        if p is not None and not hole(p.x, p.y):
            run.append(p)
        else:
            if len(run) >= 2: k.tube(grp, trim, run, w, h)
            run = []

def gable_fill(k, grp, trim, fx, hy, ey, ze, zr, sh, sw, sgn, m=6):
    """Vertical gable triangle at x = sgn*fx that follows the curved underside of the two slopes (ridge on y = 0)."""
    front = []
    for i in range(m + 1):
        y = -hy * i / m
        front.append(Vector((sgn * fx, y, sh.z(zr, ze, sw, min(1.0, (hy * i / m) / ey)) - sh.thick - 0.03)))
    back = [Vector((p.x, -p.y, p.z)) for p in reversed(front[1:])]
    k.face(grp, trim, front + back, facing=(sgn, 0, 0))

def hip_roof(k, grp, hx, hy, ze, zr, ov, sh, rl=None, nu=12, nv=7, hole=None, trim="roof_tile", under="wood_dark", ridge_trim="roof_tile_dark",
             fin=True, fin_tip=None, seed=0):
    """Four-sided hip roof (Wudian). Origin = plan centre, ridge along x, hx/hy = half size of the wall line, ov = eave overhang."""
    ex, ey = hx + ov, hy + ov
    if rl is None: rl = max(0.0, 2 * (ex - ey))
    r = rl / 2
    tin_f = min(0.95, hy / ey)
    tin_s = min(0.95, max(0.0, (hx - r) / (ex - r))) if ex - r > 1e-6 else 0.5
    kw = dict(hole=hole, trim=trim, under=under, seed=seed)
    Pf = slope(k, grp, (-r, 0), (r, 0), (-ex, -ey), (ex, -ey), zr, ze, sh, nu, nv, t_in=tin_f, **kw)
    Pb = slope(k, grp, (r, 0), (-r, 0), (ex, ey), (-ex, ey), zr, ze, sh, nu, nv, t_in=tin_f, **kw)
    ns = max(6, int(round(nu * ey / max(ex, 0.1))))
    Pl = slope(k, grp, (-r, 0), (-r, 0), (-ex, ey), (-ex, -ey), zr, ze, sh, ns, nv, t_in=tin_s, **kw)
    Pr = slope(k, grp, (r, 0), (r, 0), (ex, -ey), (ex, ey), zr, ze, sh, ns, nv, t_in=tin_s, **kw)
    for P in (Pf, Pb, Pl, Pr):
        fascia(k, grp, P[-1], sh.thick)
    for P in (Pf, Pb):
        for col in (0, nu):
            k.tube(grp, ridge_trim, [P[j][col] + Vector((0, 0, 0.14)) for j in range(len(P))], min(0.5, 0.2 + 0.03 * ex), min(0.38, 0.16 + 0.02 * ex), taper=lambda u: 1.0 - 0.35 * u)
    if rl > 0.05:
        ridge_line(k, grp, (-r, 0, zr + 0.16), (r, 0, zr + 0.16), w=0.7, h=0.55, hole=hole, trim=ridge_trim)
        if fin:
            fh = min(1.3, 0.5 + 0.045 * ex); fw = min(0.7, 0.3 + 0.025 * ex)
            finial(k, grp, (r, 0, zr + 0.25), (1, 0, 0), height=fh, curl=1.1, w0=fw, tip=fin_tip)
            finial(k, grp, (-r, 0, zr + 0.25), (-1, 0, 0), height=fh, curl=1.1, w0=fw, tip=fin_tip)
    else:
        k.ell(grp, ridge_trim, (0, 0, zr + 0.18), (0.45, 0.45, 0.4), 8, 5)
        if fin_tip:
            k.cyl(grp, fin_tip, 0, 0, zr + 0.45, zr + 1.9, 0.12, 0.04, seg=6)
            k.ell(grp, fin_tip, (0, 0, zr + 1.95), (0.18, 0.18, 0.26), 6, 4)
    return (Pf, Pb, Pl, Pr)

def gable_roof(k, grp, hx, hy, ze, zr, ov_side, ov_gable, sh, nu=10, nv=6, hole=None, trim="roof_tile", under="wood_dark", ridge_trim="roof_tile_dark",
               fin=True, fin_tip=None, fill=None, seed=0):
    """Overhanging-gable roof (Xuanshan): ridge along x, hx/hy = half size of the wall line. fill = trim of the gable triangles."""
    eg = hx + ov_gable; ey = hy + ov_side
    kw = dict(hole=hole, trim=trim, under=under, seed=seed)
    tin = min(0.95, hy / ey)
    Pf = slope(k, grp, (-eg, 0), (eg, 0), (-eg, -ey), (eg, -ey), zr, ze, sh, nu, nv, t_in=tin, **kw)
    Pb = slope(k, grp, (eg, 0), (-eg, 0), (eg, ey), (-eg, ey), zr, ze, sh, nu, nv, t_in=tin, **kw)
    for P in (Pf, Pb):
        fascia(k, grp, P[-1], sh.thick)
        for col in (0, nu):
            fascia(k, grp, [P[j][col] for j in range(len(P))], sh.thick * 0.9, trim="wood_dark")
    ridge_line(k, grp, (-eg, 0, zr + 0.14), (eg, 0, zr + 0.14), hole=hole, trim=ridge_trim)
    if fin:
        fh = min(0.9, 0.4 + 0.045 * eg); fw = min(0.5, 0.25 + 0.025 * eg)
        finial(k, grp, (eg, 0, zr + 0.2), (1, 0, 0), height=fh, w0=fw, tip=fin_tip)
        finial(k, grp, (-eg, 0, zr + 0.2), (-1, 0, 0), height=fh, w0=fw, tip=fin_tip)
    if fill:
        sw = ov_gable / (2 * eg)
        for sgn in (-1, 1):
            gable_fill(k, grp, fill, hx, hy, ey, ze, zr, sh, sw, sgn)
    return (Pf, Pb)

def skirt(k, grp, mx, my, zm, ex, ey, ze, sh, nu=12, nv=5, hole=None, trim="roof_tile", under="wood_dark", ridge_trim="roof_tile_dark", seed=0):
    """Four-sided pent roof from the rectangle (mx,my) at height zm down to the eave rectangle (ex,ey) at ze."""
    kw = dict(hole=hole, trim=trim, under=under, seed=seed, t_in=0.0)
    Pf = slope(k, grp, (-mx, -my), (mx, -my), (-ex, -ey), (ex, -ey), zm, ze, sh, nu, nv, **kw)
    Pb = slope(k, grp, (mx, my), (-mx, my), (ex, ey), (-ex, ey), zm, ze, sh, nu, nv, **kw)
    ns = max(6, int(round(nu * ey / max(ex, 0.1))))
    Pl = slope(k, grp, (-mx, my), (-mx, -my), (-ex, ey), (-ex, -ey), zm, ze, sh, ns, nv, **kw)
    Pr = slope(k, grp, (mx, -my), (mx, my), (ex, -ey), (ex, ey), zm, ze, sh, ns, nv, **kw)
    for P in (Pf, Pb, Pl, Pr):
        fascia(k, grp, P[-1], sh.thick)
    for P, n_ in ((Pf, nu), (Pb, nu)):
        for col in (0, n_):
            k.tube(grp, ridge_trim, [P[j][col] + Vector((0, 0, 0.1)) for j in range(len(P))], 0.34, 0.26)
    return (Pf, Pb, Pl, Pr)

def xieshan(k, grp, hx, hy, ze, zm, zr, ov, shl, shu, mx, my, gable_trim="wall_plaster", nu=12, hole=None, seed=0, fin_tip=None, nv=5):
    """Hip-and-gable roof (Xieshan): hip skirt all round, gable roof on top. (hx,hy) = wall line, (mx,my) = rectangle where the skirt meets the gable roof."""
    ex, ey = hx + ov, hy + ov
    skirt(k, grp, mx, my, zm, ex, ey, ze, shl, nu=nu, nv=nv, hole=hole, seed=seed)
    og = 0.35
    gable_roof(k, grp, mx, my, zm, zr, 0.0, og, shu, nu=max(8, nu - 2), nv=6, hole=hole, fill=gable_trim, fin_tip=fin_tip, seed=seed)

# ---------------------------------------------------------------- structure
def column(k, grp, x, y, z0, h, r=0.26, trim="wood_red", seg=10, base=True, cap=True):
    zb = z0
    if base:
        k.cyl(grp, "stone", x, y, z0, z0 + 0.22, r * 1.6, r * 1.45, seg=seg, top=True)
        zb = z0 + 0.22
    k.cyl(grp, trim, x, y, zb, z0 + h, r * 1.04, r * 0.88, seg=seg, top=False)
    if cap:
        k.box(grp, "wood_dark", (x - r * 1.25, y - r * 1.25, z0 + h - 0.05), (x + r * 1.25, y + r * 1.25, z0 + h + 0.2), top=True)

def beam(k, grp, a, b, w=0.34, h=0.38, trim="wood_red"):
    k.tube(grp, trim, [a, b], w, h, caps=True)

def dougong(k, grp, x, y, z, axis="x", out=-1.0, s=1.0, trim="wood_dark", lite=False):
    """Bracket cluster on a column head. axis = direction of the wall (x or y); out = +/-1 direction away from the building (in the other axis)."""
    rot = 0.0 if axis == "x" else math.pi / 2
    with k.at(x, y, z, yaw=rot):
        o = out if axis == "x" else -out
        k.box(grp, trim, (-0.30 * s, -0.30 * s, 0.0), (0.30 * s, 0.30 * s, 0.24 * s))
        k.box(grp, trim, (-1.05 * s, -0.13 * s, 0.24 * s), (1.05 * s, 0.13 * s, 0.42 * s))
        k.box(grp, trim, (-0.13 * s, min(0, 1.0 * o * s), 0.24 * s), (0.13 * s, max(0, 1.0 * o * s), 0.42 * s))
        if lite:
            k.box(grp, trim, (-1.25 * s, -0.14 * s, 0.42 * s), (1.25 * s, 0.14 * s, 0.58 * s))
            return
        for dx in (-0.85, 0.85):
            k.box(grp, trim, ((dx - 0.17) * s, -0.17 * s, 0.42 * s), ((dx + 0.17) * s, 0.17 * s, 0.60 * s))
        k.box(grp, trim, (-0.17 * s, 0.95 * o * s - 0.17 * s, 0.42 * s), (0.17 * s, 0.95 * o * s + 0.17 * s, 0.60 * s))
        k.box(grp, trim, (-1.25 * s, -0.12 * s, 0.60 * s), (1.25 * s, 0.12 * s, 0.72 * s))

def wall_x(k, grp, trim, xa, xb, yc, z0, z1, th, ops=(), top=False, top_trim=None):
    """Wall along x with rectangular openings ops = [(x0,x1,zb,zt)]; every piece has its own reveal faces."""
    x = xa
    for (o0, o1, zb, zt) in sorted(ops):
        if o0 > x + 1e-3: k.box(grp, trim, (x, yc - th / 2, z0), (o0, yc + th / 2, z1), top=top)
        if zb > z0 + 1e-3: k.box(grp, trim, (o0, yc - th / 2, z0), (o1, yc + th / 2, zb), top=True)
        if zt < z1 - 1e-3: k.box(grp, trim, (o0, yc - th / 2, zt), (o1, yc + th / 2, z1), top=top)
        x = o1
    if xb > x + 1e-3: k.box(grp, trim, (x, yc - th / 2, z0), (xb, yc + th / 2, z1), top=top)

def door(k, grp, x0, x1, z0, z1, y, th=0.14, leaf="wood_red", frame="wood_dark", bands=True, studs=False, stud_trim="bronze"):
    xm = (x0 + x1) / 2
    k.box(grp, frame, (x0 - 0.02, y - th, z0), (x0 + 0.14, y + th, z1), top=False)
    k.box(grp, frame, (x1 - 0.14, y - th, z0), (x1 + 0.02, y + th, z1), top=False)
    k.box(grp, frame, (x0 - 0.02, y - th, z1 - 0.2), (x1 + 0.02, y + th, z1 + 0.05), top=True)
    for a, b in ((x0 + 0.14, xm - 0.015), (xm + 0.015, x1 - 0.14)):
        k.box(grp, leaf, (a, y - th * 0.5, z0), (b, y + th * 0.3, z1 - 0.2), top=False)
        if bands:
            for zz in (z0 + (z1 - z0) * 0.28, z0 + (z1 - z0) * 0.68):
                k.box(grp, stud_trim if studs else "wood_dark", (a, y - th * 0.5 - 0.03, zz), (b, y - th * 0.5, zz + 0.1), top=False, sides="f")
    for xx in (xm - 0.22, xm + 0.22):
        k.box(grp, "bronze", (xx - 0.05, y - th * 0.5 - 0.06, z0 + (z1 - z0) * 0.48), (xx + 0.05, y - th * 0.5, z0 + (z1 - z0) * 0.48 + 0.12), top=False, sides="f")

def window(k, grp, x0, x1, z0, z1, y, th=0.3, lattice=3, frame="wood_dark", bar="wood_dark", back="charred"):
    k.box(grp, frame, (x0 - 0.06, y - th / 2, z0 - 0.08), (x1 + 0.06, y + th / 2 - 0.1, z0 + 0.04), top=True, sides="f")
    k.box(grp, frame, (x0 - 0.06, y - th / 2, z1 - 0.04), (x1 + 0.06, y + th / 2 - 0.1, z1 + 0.08), top=False, sides="f")
    k.face(grp, back, [(x0, y + th / 2 - 0.05, z0), (x1, y + th / 2 - 0.05, z0), (x1, y + th / 2 - 0.05, z1), (x0, y + th / 2 - 0.05, z1)], facing=(0, -1, 0))
    yy = y - th / 2 + 0.03
    for i in range(lattice + 1):
        xx = x0 + (x1 - x0) * i / lattice
        k.box(grp, bar, (xx - 0.03, yy, z0), (xx + 0.03, yy + 0.05, z1), top=False, sides="fbwe")
    nz = max(2, int((z1 - z0) / 0.4))
    for i in range(nz + 1):
        zz = z0 + (z1 - z0) * i / nz
        k.box(grp, bar, (x0, yy, zz - 0.03), (x1, yy + 0.05, zz + 0.03), top=False, sides="fbwe")

def platform(k, grp, x0, y0, x1, y1, h, taper=0.10, top_trim="stone_paving", body="stone", cap="stone_dark"):
    k.box(grp, cap, (x0 - 0.14, y0 - 0.14, 0.0), (x1 + 0.14, y1 + 0.14, 0.30))
    k.box(grp, body, (x0, y0, 0.30), (x1, y1, h - 0.16), taper=taper)
    k.box(grp, cap, (x0 - 0.05, y0 - 0.05, h - 0.16), (x1 + 0.05, y1 + 0.05, h), top_trim=top_trim)

def balus(k, grp, pts, z, spacing=1.9, ph=0.95, trim="stone", closed=False, skip_pts=()):
    pts = [Vector((p[0], p[1], 0)) for p in pts]
    segs = list(zip(pts[:-1], pts[1:])) + ([(pts[-1], pts[0])] if closed else [])
    for a, b in segs:
        L = (b - a).length
        n = max(1, int(math.ceil(L / spacing)))
        post = [a + (b - a) * (i / n) for i in range(n + 1)]
        for p in post:
            k.box(grp, trim, (p.x - 0.12, p.y - 0.12, z), (p.x + 0.12, p.y + 0.12, z + ph), top=False)
            k.box(grp, trim, (p.x - 0.16, p.y - 0.16, z + ph), (p.x + 0.16, p.y + 0.16, z + ph + 0.12), top=True, taper=0.03)
        for p, q in zip(post[:-1], post[1:]):
            k.tube(grp, trim, [Vector((p.x, p.y, z + ph * 0.86)), Vector((q.x, q.y, z + ph * 0.86))], 0.13, 0.15, caps=False)
            k.tube(grp, trim, [Vector((p.x, p.y, z + ph * 0.38)), Vector((q.x, q.y, z + ph * 0.38))], 0.10, 0.34, caps=False)

def lantern(k, grp, x, y, z, r=0.3, cord=0.5):
    k.tube(grp, "rope", [(x, y, z), (x, y, z + cord)], 0.04, 0.04, caps=False)
    k.ell(grp, "lantern_paper", (x, y, z - r * 1.1), (r, r, r * 1.2), 8, 5)
    k.cyl(grp, "wood_dark", x, y, z - r * 0.05, z + 0.03, r * 0.42, r * 0.42, seg=6)
    k.cyl(grp, "wood_dark", x, y, z - r * 2.35, z - r * 2.18, r * 0.35, r * 0.35, seg=6)
    k.tube(grp, "cloth_red", [(x, y, z - r * 2.3), (x, y, z - r * 3.4)], 0.07, 0.03, caps=False)

def rubble(k, cx, cy, hx, hy, h, n, seed, trims=("stone", "stone_dark", "roof_tile_dark", "wall_rammed", "charred", "roof_tile"), beams=6, base_z=0.0):
    rnd = random.Random(seed)
    placed = 0; tries = 0
    while placed < n and tries < n * 6:
        tries += 1
        x = cx + rnd.uniform(-hx, hx); y = cy + rnd.uniform(-hy, hy)
        r = ((x - cx) / hx) ** 2 + ((y - cy) / hy) ** 2
        if r > 1: continue
        zc = base_z + h * (1 - r) ** 0.8 * rnd.uniform(0.35, 1.0)
        sx, sy, sz = rnd.uniform(0.35, 1.3), rnd.uniform(0.3, 1.0), rnd.uniform(0.2, 0.55)
        tr = rnd.choice(trims)
        with k.at(x, y, zc, yaw=rnd.uniform(0, 6.28), rx=rnd.uniform(-0.45, 0.45), ry=rnd.uniform(-0.45, 0.45)):
            k.box("k", tr, (-sx / 2, -sy / 2, -sz / 2), (sx / 2, sy / 2, sz / 2), sides="fbwe")
        placed += 1
    for i in range(beams):
        x = cx + rnd.uniform(-hx, hx) * 0.8; y = cy + rnd.uniform(-hy, hy) * 0.8
        r = ((x - cx) / hx) ** 2 + ((y - cy) / hy) ** 2
        z = base_z + h * max(0.0, 1 - r) * 0.8
        a = rnd.uniform(0, 6.28); L = rnd.uniform(1.8, 4.2); up = rnd.uniform(0.2, 0.8)
        k.tube("k", "charred", [(x, y, z), (x + math.cos(a) * L, y + math.sin(a) * L, z + up * L * 0.5)], 0.28, 0.24)

def fp_rect(x0, y0, x1, y1, ht):
    """Four wall capsules (Godot coordinates, closed ring, outer edge = rectangle) from a Blender-coordinate rectangle."""
    a, b, c, d = x0 + ht, y0 + ht, x1 - ht, y1 - ht
    pts = [(a, b), (c, b), (c, d), (a, d)]
    segs = []
    for i in range(4):
        p = pts[i]; q = pts[(i + 1) % 4]
        segs.append([round(p[0], 3), round(-p[1], 3), round(q[0], 3), round(-q[1], 3), ht])
    return segs


def ring(k, grp, trim, hx, hy, z0, z1, th, openings=None, frame=None, frame_trim="wood_dark", door_kw=None, win_kw=None, top=False):
    """Closed wall ring with outer faces on the rectangle (+-hx, +-hy). openings = {"f"|"r"|"b"|"l": [(x0, x1, zb, zt, "door"|"win")]} in the wall's own
    x (front/back: global x; right/left: global y seen from outside: front wall looks at -y, so for the right wall x runs towards +y... see ring_local).
    frame = {side: [x positions]} adds an exposed timber frame (posts, tie beam, mid rail) on the outer face."""
    openings = openings or {}; frame = frame or {}
    door_kw = door_kw or {}; win_kw = win_kw or {}
    for name, a, Ls, hs in (("f", 0.0, hx, hy), ("r", math.pi / 2, hy, hx), ("b", math.pi, hx, hy), ("l", -math.pi / 2, hy, hx)):
        ops = openings.get(name, [])
        with k.at(yaw=a):
            L = Ls if name in "fb" else Ls - th
            wall_x(k, grp, trim, -L, L, -hs + th / 2, z0, z1, th, [(o[0], o[1], o[2], o[3]) for o in ops], top=top)
            for o in ops:
                if o[4] == "door": door(k, grp, o[0], o[1], o[2], o[3], -hs + 0.16, **door_kw)
                else: window(k, grp, o[0], o[1], o[2], o[3], -hs + th / 2, th=th, **win_kw)
            if name in frame:
                d = 0.10; w = 0.22
                for x in frame[name]:
                    k.box(grp, frame_trim, (x - w / 2, -hs - d, z0), (x + w / 2, -hs + 0.02, z1), top=False)
                k.box(grp, frame_trim, (-L - 0.02, -hs - d, z1 - 0.28), (L + 0.02, -hs + 0.02, z1), top=False)
                k.box(grp, frame_trim, (-L - 0.02, -hs - d * 0.7, z0 + (z1 - z0) * 0.38), (L + 0.02, -hs + 0.02, z0 + (z1 - z0) * 0.38 + 0.14), top=False)


def stair_flight(k, grp, xc, w, y_edge, H, run=0.42, trim="stone", cheek=0.55, dirn=-1, n=None):
    n = n or max(2, int(round(H / 0.19)))
    k.stairs(grp, trim, xc - w / 2, xc + w / 2, y_edge, H, n, run, dirn=dirn, riser_trim=trim)
    L = n * run
    for sx in (-1, 1):
        xi = xc + sx * w / 2
        poly = [(xi, y_edge, 0.0), (xi, y_edge, H + 0.35), (xi, y_edge + dirn * L, 0.35), (xi, y_edge + dirn * L, 0.0)]
        k.extrude(grp, trim, poly, (sx * cheek, 0, 0), cap_trim="stone_dark")
    return L

def rim_balus(k, grp, x0, y0, x1, y1, z, gaps_front=(), gaps_back=(), inset=0.25, spacing=1.9):
    """Balustrade round a rectangular platform top, with gaps in the front (y0) and back (y1) rails given as (xa, xb)."""
    a, b, c, d = x0 + inset, y0 + inset, x1 - inset, y1 - inset
    def runs(xa, xb, gaps):
        out, x = [], xa
        for g0, g1 in sorted(gaps):
            if g0 > x + 0.1: out.append((x, g0))
            x = max(x, g1)
        if xb > x + 0.1: out.append((x, xb))
        return out
    for (p, q) in runs(a, c, gaps_front): balus(k, grp, [(p, b), (q, b)], z, spacing=spacing)
    for (p, q) in runs(a, c, gaps_back): balus(k, grp, [(p, d), (q, d)], z, spacing=spacing)
    balus(k, grp, [(a, b), (a, d)], z, spacing=spacing); balus(k, grp, [(c, b), (c, d)], z, spacing=spacing)


def phoenix(k, grp, x, y, z, s=1.0, trim="gold"):
    """Stylised vermilion bird (Han palace roof ornament) facing -y."""
    with k.at(x, y, z, s=s):
        k.cyl(grp, "bronze", 0, 0, 0, 0.5, 0.35, 0.28, seg=8)
        k.ell(grp, trim, (0, 0, 1.1), (0.42, 0.85, 0.5), 8, 6)
        k.tube(grp, trim, [(0, -0.6, 1.25), (0, -0.95, 1.75), (0, -1.0, 2.3)], 0.22, 0.22, taper=lambda u: 1.0 - 0.3 * u)
        k.ell(grp, trim, (0, -1.1, 2.4), (0.2, 0.32, 0.2), 6, 4)
        for sg in (-1, 1):
            k.tube(grp, trim, [(sg * 0.3, -0.1, 1.2), (sg * 1.1, 0.1, 1.8), (sg * 1.9, 0.6, 2.5)], 0.7, 0.07, taper=lambda u: 1.0 - 0.7 * u)
        for i, a in enumerate((-0.5, 0.0, 0.5)):
            k.tube(grp, trim, [(0, 0.7, 1.1), (a * 0.9, 1.5, 1.6 + 0.2 * (1 - abs(a))), (a * 1.7, 2.5, 1.5 + 0.5 * (1 - abs(a)))], 0.16, 0.06, taper=lambda u: 1.0 - 0.5 * u)

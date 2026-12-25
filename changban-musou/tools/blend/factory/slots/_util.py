"""Helpers shared by armor slots: limb sleeves fitted by ray casts, arm frames."""
import math
import numpy as np
from mathutils import Vector as V
from ..core import IDX, BONES
from ..geo import ss, smooth2


def arm_frame(c, s):
    """Returns S (shoulder), E (elbow), H (hand), d (unit shoulder->elbow), f (forward-ish), o (side) for side 'l' or 'r'."""
    S = c.P["ua_" + s]; E_ = c.P["la_" + s]; H = c.P["hand_" + s]; d = (E_ - S).normalized(); f = V((0, -1, 0)); f = (f - d * f.dot(d)).normalized()
    o = (d.cross(f)) * (1 if (d.cross(f)).z > 0 else -1)
    return S, E_, H, d, f, o


def arm_weight_fn(c, s):
    S, E_, H, d, f, o = arm_frame(c, s)
    def arm_w(p, *_):
        t = (V(p) - S).dot(d); k = ss(-.09, .05, t); w = np.zeros(len(BONES)); w[IDX["ua_" + s]] = k; w[IDX["clav_" + s]] = 1 - k; return w
    return arm_w


def limb(c, A_, B_, t0, t1, off, m, w, arc=math.pi, nv=8, nu=14, ridge=0., trim=True, trim_mat="trim", closed_ends=False):
    """Tube that follows a limb between joints A_ and B_ (t0, t1 = fractions along it); radius comes from rays toward the bone axis."""
    b = c.b
    ax = (B_ - A_).normalized(); ff = V((0, -1, 0)); ff = (ff - ax * ff.dot(ax)).normalized(); oo = ax.cross(ff); rr = []; L = (B_ - A_).length
    for a in range(nv + 1):
        cc = A_ + ax * L * (t0 + (t1 - t0) * a / nv); row = []
        for x in np.linspace(-arc, arc, nu + 1):
            dd = ff * math.cos(x) + oo * math.sin(x); h = c.T_all.ray_cast(cc + dd * .13, -dd, .13); r = (h[0] - cc).length if h[0] else .045; row.append(r)
        rr.append(row)
    rr = smooth2(np.array(rr), 3, arc > 3.1); pts = []
    for a in range(nv + 1):
        cc = A_ + ax * L * (t0 + (t1 - t0) * a / nv)
        pts.append([cc + (ff * math.cos(x) + oo * math.sin(x)) * (rr[a][bb] + off + ridge * max(0, 1 - abs(x) * 2.2)) for bb, x in enumerate(np.linspace(-arc, arc, nu + 1))])
    b.grid(pts[::-1], b.metric(pts[::-1]), lambda p, *_: w(p), m, ref=lambda p: A_ + ax * (V(p) - A_).dot(ax))
    if trim:
        for e in (pts[0], pts[-1]): b.tube(e if arc < 3.1 else e[:-1], .0045, trim_mat if isinstance(trim, bool) else trim, w, 6, closed=arc > 3.1)
    return pts


# ======================================================================== limbs helpers (shoulders, arms, skirt, legs)
SIDE_NAME = {"l": "left", "r": "right"}


def sides(o):
    """Sides to build for `side: both|left|right` (also accepts l/r)."""
    sd = str(o.get("side", "both")).lower()
    return [s for s in ("l", "r") if sd in ("both", "all", "") or sd in (s, SIDE_NAME[s])]


def sg(s): return 1 if s == "l" else -1


def wfix(c, bone_k):
    """Constant weight function {bone: weight}."""
    w = np.zeros(len(BONES))
    for k, v in bone_k.items(): w[IDX[k]] = v
    w /= w.sum()
    return lambda p, *_: w.copy()


def wsh(c, s, k=1.0):
    """Piece that follows the clavicle (1-k) and the upper arm (k)."""
    return wfix(c, {"ua_" + s: k, "clav_" + s: 1 - k}) if 0 < k < 1 else wfix(c, {("ua_" if k >= 1 else "clav_") + s: 1})


def wfrom(c, s, bone, bone2, A, d_, t0, t1):
    """Blend bone -> bone2 along the axis A + d_*t (t from t0 to t1)."""
    def w(p, *_):
        t = (V(p) - A).dot(d_); k = ss(t0, t1, t); r = np.zeros(len(BONES)); r[IDX[bone]] = 1 - k; r[IDX[bone2]] = k; return r
    return w


def ring_pts(cen, axis, xd, r, n=24, rx=None):
    """Points of a circle (or ellipse rx x r) around `cen`, normal `axis`."""
    axis = V(axis).normalized(); xd = (V(xd) - axis * V(xd).dot(axis)).normalized(); yd = axis.cross(xd)
    return [V(cen) + xd * math.cos(q) * (rx or r) + yd * math.sin(q) * r for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def band(c, cen, axis, r, rad, m, w, xd=(0, 0, 1), n=20, seg=6, rx=None):
    """Closed thin tube ring (bands, bangles, hoops)."""
    pts = ring_pts(cen, axis, xd, r, n, rx); c.b.tube(pts, rad, m, w, seg, closed=True)


def cone(c, base, tip, r, m, w, seg=8):
    """Spike from `base` to `tip` with base radius r."""
    d = V(tip) - V(base); L = d.length
    if L < 1e-5: return
    c.b.lathe([(r, 0), (r * .75, L * .35), (r * .38, L * .72), (.0006, L)], base, d, d.orthogonal(), m, w, seg)


def blob(c, cen, axis, r, L, m, w, seg=12, sx=1., prof=None):
    """Egg-shaped lump of length L along `axis`, max radius r."""
    pr = prof or [(.001, 0), (.55, .08), (.9, .3), (1., .55), (.85, .8), (.45, .95), (.001, 1.)]
    c.b.lathe([(r * a, L * (h - .5)) for a, h in pr], cen, axis, V(axis).orthogonal(), m, w, seg, sx=sx)


def disc(c, cen, axis, r, th, m, w, seg=28, dome=0., rim=None, rim_m=None, xd=None):
    """Flat or domed disc facing `axis` (thickness th, extra dome height)."""
    axis = V(axis).normalized(); xd = V(xd) if xd is not None else axis.orthogonal()
    prof = [(.0005, th + dome), (r * .5, th + dome * .8), (r * .9, th + dome * .3), (r, th), (r, 0), (.0005, 0)]
    c.b.lathe(prof, cen, axis, xd, m, w, seg)
    if rim: c.b.tube(ring_pts(V(cen) + axis * th * .5, axis, xd, r, seg), rim, rim_m or m, w, 6, closed=True)


def shell(c, A, d_, up, fw, t0, t1, rad, arc, m, w, nv=7, nu=22, inward=False, ext=None, shift=None, uvs=1., offs=None, a_up=1., a_fw=1.):
    """Curved plate wrapped around the axis through A with direction d_ (arm axis).  Rings at t in t0..t1 (m along the axis), radius rad(k, x)
    (k 0..1 along the axis, x angle from `up` toward `fw`, -arc..arc).  Returns the point rows (top row first).  `shift(k,x)` moves the centre."""
    rows = []
    for a in range(nv + 1):
        k = a / nv; cc = V(A) + d_ * (t0 + (t1 - t0) * k)
        if shift: cc = cc + shift(k)
        rows.append([cc + (up * math.cos(x) * a_up + fw * math.sin(x) * a_fw) * rad(k, x) for x in np.linspace(-arc, arc, nu + 1)])
    ref = (lambda p: V(A) + d_ * (V(p) - V(A)).dot(d_))
    rr = rows[::-1]
    c.b.grid(rr, c.b.metric(rr, uvs, uvs), w, m, ref=(lambda p: 2 * ref(p) - V(p)) if inward else ref)
    return rows


def drape_z(c, x, y, ofs=.0, z0=None):
    """Height of the body top surface at (x, y) (rays from above on the torso tree); None when the ray misses."""
    z0 = z0 or c.Z(1.7)
    h = c.T_torso.ray_cast(V((x, y, z0)), V((0, 0, -1)), z0)
    return (h[0].z + ofs) if h[0] else None


def mantle_rows(c, rfun, zfun_ofs, nr=8, nt=48, t0=0., t1=2 * math.pi, zmin=None, drop=0.9):
    """Cloth laid over the shoulders around the neck axis.  rfun(t) = outer radius (m) at plan angle t (0 = front, +t toward the wearer's left);
    rows go from the neck ring to the hem; heights follow the body (rays) and then fall off with slope `drop`.  Returns rows [nr+1][nt+1]."""
    cx = 0.0; cyy = c.cy(c.Z(1.5)); neck = c.P["neck"]; zn = neck.z
    rows = []
    ts = np.linspace(t0, t1, nt + 1)
    # plan radius of the neck collar at each angle
    for a in range(nr + 1):
        k = a / nr; row = []
        for t in ts:
            r0 = .075 + .02 * abs(math.sin(t)); r = r0 + (rfun(t) - r0) * k
            x = math.sin(t) * r; y = cyy - math.cos(t) * r
            z = drape_z(c, x, y, zfun_ofs)
            if z is None:
                rr = r; z = None
                for st in range(14):                     # walk back toward the neck until the body is hit, then fall away
                    rr -= .012; z = drape_z(c, math.sin(t) * rr, cyy - math.cos(t) * rr, zfun_ofs)
                    if z is not None: break
                z = (z if z is not None else zn) - (r - rr) * drop
            row.append(V((x, y, z)))
        rows.append(row)
    return rows


import re as _re
from ..core import hexc as _hexc
from ..geo import ss as _ss


def col(c, o, keys, default):
    """First valid colour among option keys (hex or palette key), else default."""
    for k in (keys if isinstance(keys, (list, tuple)) else [keys]):
        v = o.get(k)
        if isinstance(v, str):
            v = c.palette.get(v, v)
            if _re.fullmatch(r"#[0-9a-fA-F]{6}", v): return v
    return default


# kind -> (material preset, tint multiplier).  mat() registers `name` with the preset tinted by `color`.
KINDS = {"steel": ("steel", 1.8), "iron": ("steel", .95), "gold": ("trim", 1.0), "bronze": ("bronze_hammered", 1.0), "brass": ("brass_hammered", 1.0),
         "lacquer": ("lacquer_plain", 1.0), "leather": ("leather_dark", 1.0), "plate": ("lamellar", 1.3), "scale": ("scale_fish", 1.3), "dragon": ("scale_dragon", 1.3),
         "mail": ("chainmail", 1.2), "cloth": ("cotton_fine", 1.0), "silk": ("satin", 1.0), "linen": ("linen", 1.0), "studded": ("studded_leather", 1.0),
         "brigandine": ("brigandine_leather", 1.0), "bone": ("bone_horn", 1.0), "rope": ("rope_cord", 1.0), "hemp": ("hemp_coarse", 1.0), "quilt": ("quilted", 1.0), "boot": ("boot", 1.0),
         "fur": ("fur_white", 1.0), "tiger": ("fur_tiger", 1.0), "leopard": ("fur_leopard", 1.0), "bear": ("fur_bear", 1.0), "wolf": ("fur_wolf", 1.0), "sheep": ("sheepskin", 1.0),
         "jade": ("jade", 1.0), "feather": ("feather_crane", 1.0), "pheasant": ("feather_pheasant", 1.0), "straw": ("straw_weave", 1.0), "brocade": ("brocade_cloud", 1.0),
         "tattered": ("tattered", 1.0), "pearl": ("pearls", 1.0), "wood": ("wood_dark", 1.0), "filigree": ("gold_filigree", 1.0), "silver": ("silver_filigree", 1.0),
         "cord": ("cord", 1.0), "tassel": ("tassel", 1.0)}


def mat(c, name, kind, color=None, k=1.0, **kw):
    pre, kk = KINDS[kind]
    return c.use(name, pre, tint=_hexc(color, kk * k) if color else None, **kw)


def lathe_at(c, prof, cen, axis, m, w, seg=16, xd=None, sx=1.):
    axis = V(axis); c.b.lathe(prof, cen, axis, V(xd) if xd is not None else axis.orthogonal(), m, w, seg, sx=sx)


def stud(c, pos, normal, r, m, w, seg=10):
    n = V(normal).normalized(); c.b.lathe([(r, 0), (r, r * .3), (r * .62, r * .62), (.0005, r * .72)], pos, n, n.orthogonal(), m, w, seg)


def helix(c, A, B, r0, r1, turns, width, m, w, up=None, n=60, off=0., nu=2, phase=0.):
    """Strip winding round the axis A->B (bandages, wraps, ropes): a ribbon of `width` (m) along the axis, radius r0 -> r1."""
    A = V(A); B = V(B); ax = (B - A).normalized(); L = (B - A).length
    ff = V(up) if up is not None else V((0, -1, 0)); ff = (ff - ax * ff.dot(ax)).normalized(); oo = ax.cross(ff)
    rows = []
    for i in range(n + 1):
        k = i / n; ang = phase + k * turns * 2 * math.pi; r = r0 + (r1 - r0) * k + off
        cc = A + ax * (L * k)
        rows.append([cc + ax * (width * (j / (nu - 1) - .5)) + (ff * math.cos(ang) + oo * math.sin(ang)) * r for j in range(nu)])
    c.b.grid(rows, c.b.metric(rows), w, m, ref=lambda p: A + ax * (V(p) - A).dot(ax))
    return rows


def collar_rows(c, ofs0=.012, flare=.06, drop=.10, nr=6, nt=48, wide=0., z_top=1.532, gate=1.0):
    """Collar / mantle hugging the upper torso: rows from the neck down by `drop` metres, radius = torso radius + offset that widens over the shoulders
    (|sin t|), so the cloth lies on the shoulder line and never runs down the chest.  Rows [nr+1][nt+1]."""
    rows = []
    for a in range(nr + 1):
        k = a / nr; z = c.Z(z_top) - drop * k; row = []
        for t in np.linspace(-math.pi, math.pi, nt + 1):
            sh = abs(math.sin(t)) ** 1.2
            row.append(c.torso_point(z, t, ofs0 + flare * k * (.3 + .7 * sh) + wide * k * sh))
        rows.append(row)
    return rows

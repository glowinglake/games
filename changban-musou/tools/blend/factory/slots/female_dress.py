"""Female dress (owner: soldiers/female pass): torso styles for the women of the roster, fitted to the body contour by ray casts.
Self contained (uses only core.Ctx and geo.Builder), so other torso modules can change without breaking it.

Styles (slot torso):
  dance_corselet   high stand collar, crossed white robe, overlapping pearl lacquer plates over the waist and bust, wide sash with a bow      (zhen_ji)
  silk_bodice      crossed collar right over left, silk bodice, lacquered lamellar rib band at the waist, narrow belt                           (da_qiao)
  padded_coat      thick quilted coat, fur lapels and high fur collar, yoke, leather belt                                                      (cai_wenji)
  quilted_jacket   hip length quilted jacket with a coloured vest at the collar, gold trim, snowflake hem                                       (xiao_qiao)
  court_dress      layered court dress: three crossed collars, high sash under the bust, long front panel                                      (queens, ladies)
  scholar_hanfu    plain crossed robe with a wide collar and a plain sash                                                                     (scholars)
  archer_cuirass   fitted light cuirass (lacquered leather) over a long sleeved undershirt, no chest mirrors                                    (sun_shangxiang, huang_yueying)
  inventor_coat    long work coat with a wide collar, button row, pockets, tool belt and a strap                                               (huang_yueying)
  southern_queen   fur and leather bodice with a feather collar, bone studs and a woven sash                                                  (zhurong)
Common options: color (outer cloth or plate), under (robe), collar (collar cloth), trim, cord, belt, band, fur, feather, collar_height (low|mid|high), length ('hip'|'knee'),
  quilting ('diamond'|'lines'|false), coverage (ignored: always full).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias
from ..core import hexc, IDX, BONES
from ..geo import ss

PI = math.pi


def field(c):
    """Fine radius field R[z, t] of the torso (raw ray hits, dilated 3x3 then blurred): follows the bust and hips, nothing pokes through a garment fitted with offset >= 0.008."""
    if "fd_field" in c.shared: return c.shared["fd_field"]
    from ..geo import ray
    zs = np.linspace(c.Z(.84), c.Z(1.56), 64); ts = np.linspace(-PI, PI, 145)[:-1]
    R = np.zeros((len(zs), len(ts)))
    for i, z in enumerate(zs):
        cy = c.cy(min(max(z, c.cy_zs[0]), c.cy_zs[-1]))
        for j, t in enumerate(ts):
            r = ray(c.T_torso, (0, cy), t, z, np.nan); R[i, j] = r if (not np.isnan(r) and r < .30) else np.nan
    base = np.array([[c.Rt(min(max(z, c.R_z[0]), c.R_z[-1]), t) for t in ts] for z in zs]); R = np.where(np.isnan(R), base, R)
    D = R.copy()
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            D = np.maximum(D, np.roll(np.roll(R, di, 0), dj, 1))
    for _ in range(2): D = (D * 2 + np.roll(D, 1, 1) + np.roll(D, -1, 1)) / 4
    c.shared["fd_field"] = (zs, ts, D); return c.shared["fd_field"]


def neck_r(c, z, t):
    """Radius of the neck around its own axis (T_torso contains the neck bone)."""
    from ..geo import ray
    N = c.P["neck"]; key = ("fd_neck", round(z, 3), round(t, 3))
    if key in c.shared: return c.shared[key]
    r = ray(c.T_torso, (N.x, N.y + .004), t, max(z, N.z + .012), .055); r = min(max(r, .040), .075); c.shared[key] = r; return r


def tp(c, z, t, off):
    """Point of the garment surface at height z (this body's metres), angle t (0 front, + toward the wearer's left) and distance `off` from the skin.
    Below the shoulder line it follows the torso field; above it blends into the neck ring."""
    zs, ts, D = field(c); zq = min(max(z, zs[0]), zs[-1]); a = (zq - zs[0]) / (zs[-1] - zs[0]) * (len(zs) - 1); i = min(int(a), len(zs) - 2); fa = a - i
    b = ((t + PI) / (2 * PI) * len(ts)) % len(ts); j = int(b) % len(ts); fb = b - int(b); k = (j + 1) % len(ts)
    r = (D[i, j] * (1 - fb) + D[i, k] * fb) * (1 - fa) + (D[i + 1, j] * (1 - fb) + D[i + 1, k] * fb) * fa + off
    cyz = c.cy(min(max(z, c.cy_zs[0]), c.cy_zs[-1]))
    p = V((math.sin(t) * r, cyz - math.cos(t) * r, z))
    w = ss(c.Z(1.455), c.Z(1.535), z)
    if w > 0:
        N = c.P["neck"]; rn = neck_r(c, z, t) + off * .8
        q = V((N.x + math.sin(t) * rn, N.y + .004 - math.cos(t) * rn, z)); p = p * (1 - w) + q * w
    return p


def _tw(c):
    return lambda p, *_: c.near_weights(p, c.sets("pelvis", "spine1", "spine2", "chest"))


def _ref(c):
    return lambda p: V((0, c.cy(p[2]), p[2]))


def _col(c, o, key, default):
    v = o.get(key)
    return c.color(v, default) if isinstance(v, str) else default


def _mats(c, o, robe_preset="silk", plate_preset=None, fur="fur_white"):
    pal = c.palette
    col = _col(c, o, "color", pal.get("main", "#e8e8e4")); under = _col(c, o, "under", col); coll = _col(c, o, "collar", under)
    trim = _col(c, o, "trim", pal.get("trim", "#c8923a")); cord = _col(c, o, "cord", pal.get("accent", "#1c3f7a")); belt = _col(c, o, "belt", cord)
    quilt = o.get("quilting", False)
    M = {"col": col, "under": under, "collar_c": coll, "trim_c": trim, "cord_c": cord, "belt_c": belt}
    M["robe"] = c.use("fd_robe", "quilted" if quilt else robe_preset, tint=hexc(under), sway=0.0, dirt=.4) if not quilt else c.use("fd_robe", "quilted", tint=hexc(under), sway=0.0, dirt=.4)
    M["coat"] = c.use("fd_coat", "quilted" if quilt else robe_preset, tint=hexc(col), sway=0.0, dirt=.4)
    M["collar"] = c.use("fd_collar", "silk", tint=hexc(coll, 1.1), sway=0.0, dirt=.3, tex="linen")
    M["trim"] = c.use("fd_trim", "trim", tint=hexc(trim))
    M["belt"] = c.use("fd_belt", "silk", tint=hexc(belt, 1.05), sway=0.0, tex="linen")
    M["cord"] = c.use("fd_cord", "cord", tint=hexc(cord))
    M["leather"] = c.use("fd_leather", "leather", tint=hexc(_col(c, o, "leather", "#6b5a4a")))
    M["fur"] = c.use("fd_fur", fur, tint=hexc(_col(c, o, "fur", "#f3f6f8")) if o.get("fur") else None)
    if plate_preset: M["plate"] = c.use("fd_plate", plate_preset, tint=hexc(col, 1.25), gray=1.0, rough_mul=.75, metal_mul=float(o.get("metal", .0)))
    return M


def shell(c, mat, za, zb, off, t0=-PI, t1=PI, seg=56, nv=12, tuv=.14, w=None, zl=None):
    """Surface around the torso between reference heights za (low) and zb (high); off(k, t) = distance from the body (k 0 low .. 1 high)."""
    ths = np.linspace(t0, t1, seg + 1); rows = []; uv = []
    ks = list(zl) if zl is not None else [a / nv for a in range(nv + 1)]
    for k in ks:
        z = c.Z(za + (zb - za) * k)
        rows.append([tp(c, z, t, off(k, t)) for t in ths]); uv.append([(t * tuv, z) for t in ths])
    c.b.grid(rows, uv, w or _tw(c), mat, ref=_ref(c))
    return rows


def edge(c, pts, rad, mat, closed=False, w=None, flat=(1, .75)):
    c.b.tube(pts, rad, mat, w or _tw(c), 6, flat, closed)


def ring_pts(row):
    return [p for p in row[:-1]]


def collar_cross(c, mat, trim, drop, width=.05, off=.020, tight=.0, edge_r=.0042, right_over=True):
    """Crossed (y-shaped) collar bands from the nape over both shoulders to a point `drop` (reference heights) under the neck; the wearer's right panel lies on top."""
    b = c.b; Z = c.Z; tw = _tw(c)
    for s, e0 in ((1, off), (-1, off + .007)):
        if not right_over: e0 = off + .007 - (e0 - off)
        cl = []
        for k in np.linspace(0, 1, 22):
            t = s * (2.9 * (1 - k) ** 1.15 - (.30 + tight) * k ** 2); z = Z(1.522) - .012 * math.cos(t) - drop * ss(.30, 1, k) * k; cl.append((t, z))
        band = [[tp(c, z + dz, t + dt_ * s, e0 + e) for t, z in cl] for dz, dt_, e in ((-width * .5, -.05, -.004), (-width * .25, -.03, .003), (width * .2, .02, .004), (width * .5, .05, -.003))]
        b.grid(band, b.metric(band), tw, mat, ref=_ref(c))
        if trim: edge(c, [r[-1] for r in band] if False else band[-1], edge_r, trim)
        if trim: edge(c, band[0], edge_r, trim)


def stand_collar(c, mat, trim, h=.055, off=.020, z0=1.495, lean=.004):
    """Collar band standing around the neck (h metres high)."""
    b = c.b; N = c.P["neck"]; nt = np.linspace(-PI, PI, 37); rows = []
    for k in range(5):
        kk = k / 4; z = N.z + .006 + h * kk
        rows.append([V((N.x + math.sin(t) * (neck_r(c, z, t) + off * .6 + .004 * math.sin(kk * PI) - lean * kk), N.y + .004 - math.cos(t) * (neck_r(c, z, t) + off * .6 + .004 * math.sin(kk * PI) - lean * kk), z)) for t in nt])
    b.grid(rows, [[(t * .08, r[0].z) for t in nt] for r in rows], lambda p, *_: c.near_weights(p, c.sets("chest", "neck")), mat, ref=lambda p: V((N.x, N.y, p[2])))
    if trim: edge(c, rows[-1][:-1], .004, trim, True)


def sash(c, M, z, h, off=.030, mat=None, bow=True, tails=.50, knot_c=None):
    b = c.b; Z = c.Z; tw = _tw(c); mat = mat or M["belt"]
    shell(c, mat, z - h * .5, z + h * .5, lambda k, t: off + .006 * math.sin(k * PI), seg=64, nv=3, tuv=.2)
    if bow:
        bc = tp(c, Z(z), PI, off + .004)
        for s in (1, -1):
            lp = [bc + V((s * .014, .004, 0)), bc + V((s * .06, .030, .022)), bc + V((s * .105, .046, .010)), bc + V((s * .06, .026, -.022)), bc + V((s * .014, .004, -.004))]
            rows = [[p + V((0, 0, -.012)), p, p + V((0, 0, .012))] for p in lp]
            b.grid(rows, b.metric(rows), tw, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
        for s, L in ((1, tails), (-1, tails * .82)):
            ps = [bc + V((s * .010 * k, .012 + .020 * k, -L * k * .9)) for k in np.linspace(0, 1, 5)]
            rows = [[p - V((.017, 0, 0)), p, p + V((.017, 0, 0))] for p in ps]
            b.grid(rows, b.metric(rows), lambda p, *_: c.near_weights(p, c.sets("pelvis", "spine1")), mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))


def base_robe(c, M, zlow=.96, off=.013):
    zl = [k for k in np.linspace(0, .70, 10)] + [k for k in np.linspace(.73, 1.0, 10)]
    return shell(c, M["robe"], zlow, 1.545, lambda k, t: off + .002 * math.sin(k * 9 + 1), seg=60, zl=zl)


def pearl_plates(c, M, za, zb, rows=5, trim=True, lift=.020):
    """Overlapping horizontal plates (lowest first): every row sticks out a little at its lower edge."""
    b = c.b; tw = _tw(c)
    for r in range(rows):
        z0 = za + (zb - za) * r / rows; z1 = za + (zb - za) * (r + 1) / rows + (zb - za) / rows * .45
        rr = shell(c, M["plate"], z0, z1, lambda k, t, r=r: .020 + lift * (1 - k) ** 1.2 + .0045 * r, seg=64, nv=3, tuv=.2)
        if trim: edge(c, rr[0][:-1], .0044, M["trim"], True)


def rib_band(c, M, za, zb, n=26, off=.026):
    b = c.b; tw = _tw(c)
    rr = shell(c, M["plate"], za, zb, lambda k, t: off + .006 * math.sin(k * PI), seg=72, nv=4, tuv=.16)
    for rrow in (rr[0], rr[-1]): edge(c, rrow[:-1], .0052, M["trim"], True)
    for j in range(n):
        t = -PI + 2 * PI * (j + .5) / n; pts = [tp(c, c.Z(za + (zb - za) * k), t, off + .006 * math.sin(k * PI) + .002) for k in np.linspace(0, 1, 5)]
        b.tube(pts, .0024, M["cord"], tw, 4)


def quilt_seams(c, M, za, zb, off, rows=6, cols=18, diamond=True):
    b = c.b; tw = _tw(c)
    for j in range(cols):
        t = -PI + 2 * PI * j / cols
        for sgn in ((1, -1) if diamond else (0,)):
            pts = [tp(c, c.Z(za + (zb - za) * k), t + sgn * k * (2 * PI / cols) * 1.6, off(k, t) + .003) for k in np.linspace(0, 1, 9)]
            b.tube(pts, .0022, M["cord"], tw, 3)
    if not diamond:
        for r in range(1, rows):
            z = za + (zb - za) * r / rows; b.tube([tp(c, c.Z(z), t, off(r / rows, t) + .003) for t in np.linspace(-PI, PI, 49)[:-1]], .0025, M["cord"], tw, 3, closed=True)


def fur_ring(c, mat, z, r_extra, rad, wob=.004, n=36):
    tw = lambda p, *_: c.near_weights(p, c.sets("chest", "neck", "spine2"))
    zc = min(c.Z(z), c.Z(1.532)); pts = []
    for t in np.linspace(-PI, PI, n + 1)[:-1]:
        pts.append(tp(c, zc, t, r_extra + wob * math.sin(7 * t)) + V((0, 0, c.Z(z) - zc + wob * math.sin(5 * t + 1))))
    c.b.tube(pts, rad, mat, tw, 7, closed=True)


def fur_lapel(c, mat, drop, rad, off):
    tw = _tw(c)
    for s in (1, -1):
        pts = []
        for k in np.linspace(0, 1, 16):
            t = s * (2.9 * (1 - k) ** 1.15 - (.30) * k ** 2); z = c.Z(1.522) - .012 * math.cos(t) - drop * ss(.30, 1, k) * k
            pts.append(tp(c, min(z, c.Z(1.532)), t, off + (.007 if s < 0 else 0)) + V((0, 0, max(z - c.Z(1.532), 0))))
        c.b.tube(pts, [rad * (.8 + .4 * math.sin(k * PI)) for k in np.linspace(0, 1, 16)], mat, tw, 6)


# ------------------------------------------------------------------------------------------------ styles
@style("torso", "dance_corselet", doc="Crossed white robe, overlapping pearl lacquer plate rows over the waist and bust, high stand collar, wide sash with a bow (dancer's corselet).",
       options={"color": "plate hex", "under": "robe hex", "collar": "hex", "trim": "hex", "cord": "hex", "belt": "sash hex", "collar_height": "low|mid|high"})
def dance_corselet(c, o):
    M = _mats(c, o, "silk", "lacquer_plain")
    base_robe(c, M, .96)
    collar_cross(c, M["collar"], M["trim"], .135, width=.048, off=.021)
    pearl_plates(c, M, 1.04, 1.37, rows=5)
    ch = {"low": .028, "mid": .045, "high": .065}.get(str(o.get("collar_height", "mid")), .045)
    stand_collar(c, M["collar"], M["trim"], ch, .020)
    sash(c, M, 1.045, .070, off=.034, mat=M["belt"], tails=.55)


@style("torso", "silk_bodice", doc="Silk bodice with a crossed collar (right over left), a lacquered lamellar rib band at the waist and a narrow belt.",
       options={"color": "hex", "under": "robe hex", "collar": "hex", "trim": "hex", "cord": "hex", "belt": "hex", "band": "rib band hex"})
def silk_bodice(c, o):
    o = dict(o); o.setdefault("color", o.get("under", "#f6dfe4"))
    M = _mats(c, o, "silk", "lacquer_plain")
    M["plate"] = c.use("fd_plate", "lacquer_plain", tint=hexc(_col(c, o, "band", M["col"]), 1.25), gray=1.0, rough_mul=.75, metal_mul=.0)
    base_robe(c, M, .96)
    collar_cross(c, M["collar"], M["trim"], .115, width=.055, off=.021)
    rib_band(c, M, 1.03, 1.18)
    stand_collar(c, M["collar"], None, .022, .018)
    sash(c, M, 1.215, .030, off=.036, mat=M["belt"], tails=.42)


@style("torso", "padded_coat", doc="Thick quilted coat with sheepskin fur lapels, a high fur collar, a leather yoke and belt (northern winter coat).",
       options={"color": "coat hex", "under": "hex", "collar": "hex", "trim": "hex", "cord": "stitch hex", "belt": "hex", "yoke": "hex", "fur": "fur hex", "length": "hip|knee"})
def padded_coat(c, o):
    o = dict(o); o.setdefault("quilting", "diamond"); o.setdefault("fur", "#f3f6f8")
    M = _mats(c, o, "silk", None, fur="sheepskin" if o.get("lining") == "sheepskin" else "fur_white")
    off = lambda k, t: .034 + .008 * math.sin(k * 7 + 2 * t) * 0 + .006 * math.sin(k * PI)
    shell(c, M["coat"], .90 if str(o.get("length", "knee")) != "hip" else .98, 1.535, off, seg=64, nv=18)
    collar_cross(c, M["collar"], None, .125, width=.07, off=.039)
    fur_lapel(c, M["fur"], .15, .022, .050)
    fur_ring(c, M["fur"], 1.515, .042, .033, wob=.006)
    yk = _col(c, o, "yoke", "#6b5a4a"); ym = c.use("fd_yoke", "leather", tint=hexc(yk))
    shell(c, ym, 1.43, 1.53, lambda k, t: .043 + .004 * k, t0=-1.9, t1=1.9, seg=28, nv=3, tuv=.2) if False else None
    sash(c, M, 1.045, .060, off=.050, mat=M["leather"], bow=False)
    c.b.lathe([(.030, 0), (.032, .006), (.022, .012), (.0005, .015)], tp(c, c.Z(1.045), 0, .056), V((0, -1, 0)), V((0, 0, 1)), M["trim"], _tw(c), 16)


alias("torso", "quilted_jacket", "padded_coat", length="hip", quilting="diamond", fur="#ffffff")


@style("torso", "court_dress", doc="Layered court dress: three crossed collars in graded colours, a wide high sash under the bust and a long front panel.",
       options={"color": "outer hex", "under": "inner hex", "collar": "hex", "trim": "hex", "belt": "hex", "cord": "hex"})
def court_dress(c, o):
    M = _mats(c, o, "silk", None)
    base_robe(c, M, .94)
    for i, (dr, off, k) in enumerate(((.17, .019, .75), (.145, .027, .9), (.12, .035, 1.0))):
        cm = c.use(f"fd_layer{i}", "silk", tint=hexc([M["under"], M["collar_c"], M["col"]][i], k), sway=0, tex="linen" if i == 0 else "jacquard", dirt=.2)
        collar_cross(c, cm, M["trim"] if i == 2 else None, dr, width=.05, off=off)
    stand_collar(c, M["collar"], M["trim"], .03, .022)
    sash(c, M, 1.235, .080, off=.042, mat=M["belt"], tails=.6)
    fr = [[tp(c, c.Z(1.25 - .30 * k), t, .046 + .01 * k) for t in np.linspace(-.42, .42, 7)] for k in np.linspace(0, 1, 6)]
    c.b.grid(fr, c.b.metric(fr), _tw(c), M["coat"], ref=_ref(c))


alias("torso", "scholar_hanfu", "court_dress", under="#e9e4d8")


@style("torso", "archer_cuirass", doc="Fitted light cuirass (lacquered leather) with a shaped waist over a long sleeved undershirt; no chest mirrors.",
       options={"color": "plate hex", "under": "shirt hex", "trim": "hex", "cord": "hex", "belt": "hex"})
def archer_cuirass(c, o):
    M = _mats(c, o, "linen", "lacquer_plain")
    shell(c, M["robe"], .96, 1.535, lambda k, t: .013, seg=60, nv=14)
    stand_collar(c, M["collar"], None, .03, .016)
    rr = shell(c, M["plate"], 1.03, 1.375, lambda k, t: .024 + .008 * math.sin(k * PI) * max(math.cos(t), 0) * 0 + .003 * math.sin(k * PI), seg=64, nv=8)
    edge(c, rr[-1][:-1], .0052, M["trim"], True); edge(c, rr[0][:-1], .0052, M["trim"], True)
    for s in (1, -1):                           # shoulder straps
        pts = [tp(c, c.Z(1.375), s * .70, .030)] + [tp(c, c.Z(1.50), s * (1.1 + .6 * k), .030) for k in (.0, .5, 1.0)] + [tp(c, c.Z(1.375), s * 2.42, .030)]
        c.b.tube(pts, .012, M["leather"], _tw(c), 5, (1, .5))
    sash(c, M, 1.03, .06, off=.038, mat=M["leather"], bow=False)


@style("torso", "inventor_coat", doc="Long work coat with a wide collar, button row, pockets, a tool belt and a diagonal strap.", options={"color": "coat hex", "under": "hex", "trim": "hex", "belt": "hex"})
def inventor_coat(c, o):
    M = _mats(c, o, "linen", None)
    shell(c, M["coat"], .90, 1.535, lambda k, t: .030 + .006 * math.sin(k * PI), seg=64, nv=16)
    collar_cross(c, M["collar"], M["trim"], .16, width=.075, off=.036)
    stand_collar(c, M["collar"], None, .03, .034)
    for z in (1.40, 1.30, 1.20, 1.10):
        c.b.lathe([(.010, 0), (.0105, .004), (.0005, .006)], tp(c, c.Z(z), -.12, .042), V((0, -1, 0)), V((0, 0, 1)), M["trim"], _tw(c), 8)
    for s in (1, -1):
        rows = [[tp(c, c.Z(1.06 + .1 * i / 2), s * (.9 + .35 * j / 3), .040 + .004) for j in range(4)] for i in range(3)]
        c.b.grid(rows, c.b.metric(rows), _tw(c), M["leather"], ref=_ref(c))
    c.b.tube([tp(c, c.Z(1.46 - .42 * k), 2.3 * 0 - .9 + 1.6 * k, .046) for k in np.linspace(0, 1, 9)], .014, M["leather"], _tw(c), 5, (1, .5))
    sash(c, M, 1.04, .05, off=.045, mat=M["leather"], bow=False)


@style("torso", "southern_queen", doc="Fur and leather bodice with a feather collar, bone studs and a woven sash (southern warrior queen).",
       options={"color": "bodice hex", "under": "hex", "fur": "hex", "feather": "hex", "trim": "bone hex", "belt": "hex"})
def southern_queen(c, o):
    o = dict(o); o.setdefault("fur", "#d8c8a8")
    M = _mats(c, o, "linen", None, fur="fur_leopard")
    shell(c, M["robe"], .96, 1.535, lambda k, t: .013, seg=60, nv=14)
    rr = shell(c, M["leather"], 1.04, 1.40, lambda k, t: .026 + .004 * math.sin(k * PI), seg=64, nv=8)
    edge(c, rr[-1][:-1], .008, M["fur"], True); edge(c, rr[0][:-1], .008, M["fur"], True)
    fur_ring(c, M["fur"], 1.49, .030, .020)
    fe = c.use("fd_feather", "feather_pheasant", tint=hexc(_col(c, o, "feather", "#c8402a")))
    for j in range(15):
        t = -PI + 2 * PI * j / 15; z0 = c.Z(1.50); p0 = tp(c, z0, t, .040); n = (p0 - V((0, c.cy(z0), z0))).normalized(); d = n + V((0, 0, .9 if abs(t) < 2.2 else .5)); d.normalize()
        pr = [p0, p0 + d * .045 + n * .01, p0 + d * .09 + n * .030]; up = n.cross(d)
        rows = [[p - up * .014 * (1 - .15 * i), p, p + up * .014 * (1 - .15 * i)] for i, p in enumerate(pr)]
        c.b.grid(rows, c.b.metric(rows), lambda p, *_: c.near_weights(p, c.sets("chest", "neck")), fe, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    for k in range(7):
        c.b.lathe([(.007, 0), (.0065, .004), (.0005, .010)], tp(c, c.Z(1.33 - .035 * k), 0, .036), V((0, -1, 0)), V((0, 0, 1)), M["collar"], _tw(c), 7)
    sash(c, M, 1.045, .065, off=.036, mat=M["belt"], bow=False)

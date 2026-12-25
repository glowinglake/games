"""Women's footwear (owner: soldiers/female pass): flat shoes and soft boots without heels, fitted to the avatar's foot by ray casts.
Slot legs.  Self contained: only core.Ctx, geo.Builder and slots/_util.limb.

Styles (prefix women_ because limbs_legs.py owns the plain names soft_shoes / soft_boots / felt_boots as aliases):
  women_soft_shoes    flat cloth shoes with a turned-up toe and a thin sole (a slim trouser ankle above)            options color, boot (shoe colour), toe_cap (hex), sole
  soft_boots    soft ankle to mid-calf boots, flat sole, toe cap, a silk cuff                                   options color (trouser), boot, toe_cap, height (0.2..0.6 of the calf), cuff
  felt_boots    thick felt boots to the knee with a fur cuff and a turned toe                                    options color (trouser), boot (felt), fur_cuff, height
  fur_boots     fur cuffed winter boots (xiao_qiao: steel edged sole)                                            options color, boot, fur, sole
  riding_boots  knee high leather riding boots with a plain flat sole                                           options color (trouser), boot, toe_cap
Common: `trousers` colour is the body slot option trousers_color (the legs here only cover the shoe and the lower leg).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias
from . import _util as U
from ..core import hexc, IDX, BONES
from ..geo import smooth2

PI = math.pi


def flatten_feet(c, o=None):
    """Female Rocketbox avatars stand on their toes (high heel pose).  Rotates the foot vertices about the ankle (X axis, blended by the skin weight of the foot and toe bones)
    until the heel and the ball of the foot lie at the same height, then puts the sole on the floor.  Runs before the garments are fitted (hooked into body.shape).
    Option body.heels: true keeps the original pose."""
    if not getattr(c, "female", False) or (o or {}).get("heels"): return
    W = c.W; bv = c.bv.copy()
    for s in ("l", "r"):
        wf = W[:, IDX["foot_" + s]] + W[:, IDX["toe_" + s]]; sel = wf > .5; A = c.P["foot_" + s]
        if sel.sum() < 20: print("flat feet: too few foot vertices", s, int(sel.sum())); continue
        Pv = bv[sel]; y = Pv[:, 1] - A.y; z = Pv[:, 2] - A.z
        print("flat feet probe", s, "n", int(sel.sum()), "y range", round(float(y.min()), 3), round(float(y.max()), 3), "z range", round(float(z.min()), 3), round(float(z.max()), 3))
        best = (9., 0.)
        for th in np.linspace(-.8, .8, 65):
            yy = y * math.cos(th) - z * math.sin(th); zz = y * math.sin(th) + z * math.cos(th)
            heel = zz[yy > .02]; ball = zz[yy < -.09]
            if len(heel) < 3 or len(ball) < 3: continue
            d = abs(heel.min() - ball.min())
            if d < best[0]: best = (d, th)
        th0 = best[1]
        if best[0] > 8 or abs(th0) < .01: print("flat feet: no change", s, best); continue
        ang = th0 * np.clip(wf, 0, 1); yy_all = bv[:, 1] - A.y; zz_all = bv[:, 2] - A.z
        ny = yy_all * np.cos(ang) - zz_all * np.sin(ang); nz = yy_all * np.sin(ang) + zz_all * np.cos(ang)
        moved = wf > 1e-3
        bv[moved, 1] = (A.y + ny)[moved]; bv[moved, 2] = (A.z + nz)[moved]
        # keep the skeleton consistent with the mesh: rotate the toe joint and the rest bases of the foot and toe bones the same way
        def rot(v, a=th0):
            return V((v.x, A.y + (v.y - A.y) * math.cos(a) - (v.z - A.z) * math.sin(a), A.z + (v.y - A.y) * math.sin(a) + (v.z - A.z) * math.cos(a)))
        c.P["toe_" + s] = rot(c.P["toe_" + s])
        for bn in ("foot_" + s, "toe_" + s):
            R, pos = c.REST[bn]; R2 = R.copy()
            for i in range(3):                       # basis columns are Godot-axis directions: (x, z, -y) of the Blender ones
                d = V((R[0, i], -R[2, i], R[1, i])); d2 = V((d.x, d.y * math.cos(th0) - d.z * math.sin(th0), d.y * math.sin(th0) + d.z * math.cos(th0)))
                R2[:, i] = (d2.x, d2.z, -d2.y)
            if bn.startswith("toe"):
                p2 = rot(V((pos[0], -pos[2], pos[1]))); pos = np.array([p2.x, p2.z, -p2.y])
            c.REST[bn] = (R2, pos)
        print("flat feet", s, "angle deg", round(math.degrees(th0), 1))
    # floor: lowest foot vertex to z = 0 (blended)
    fw = np.clip(sum(W[:, IDX[n]] for n in ("foot_l", "foot_r", "toe_l", "toe_r")), 0, 1); zmin = bv[fw > .5][:, 2].min()
    bv[:, 2] -= fw * zmin
    c.bv = bv


from . import body as _body
if not getattr(_body, "_female_hooked", False):
    _orig_shape = _body.shape
    def _shape(c, o):
        flatten_feet(c, o); return _orig_shape(c, o)
    _body.shape = _shape; _body._female_hooked = True


def _foot_rings(c, s, nz=11, na=18, off=.008, toe_up=.0, flat=True, round_toe=.7):
    """Cross sections along the foot (heel to toe tip): returns rows[k][a] points of a shell around the avatar's foot with a flat sole."""
    A = c.P["foot_" + s]; Tt = c.P["toe_" + s]
    y_heel = A.y + .082; y_tip = Tt.y - .105 * round_toe
    ys = np.linspace(y_heel, y_tip, nz); rows = []
    sole = 0.0
    for k, y in enumerate(ys):
        u = (y - A.y) / (Tt.y - A.y) if abs(Tt.y - A.y) > 1e-6 else 0.0
        xc = A.x + (Tt.x - A.x) * max(min(u, 1.0), 0.0)
        # top and bottom of the foot at this y (rays straight down / up at the centre line)
        top = c.T_all.ray_cast(V((xc, y, .40)), V((0, 0, -1)), .45)[0]
        zt = top.z if top else .09
        zb = sole + .002
        zc = (zt + zb) * .5; hz = max((zt - zb) * .5, .018)
        row = []
        for a in range(na):
            th = 2 * PI * a / na          # 0 = up, pi/2 = outward (+x for the left foot)
            dx, dz = math.sin(th), math.cos(th)
            d = V((dx, 0, dz)); h = c.T_all.ray_cast(V((xc, y, zc)) + d * .16, -d, .16)[0]
            r = (h - V((xc, y, zc))).length if h else (.04 if abs(dx) > abs(dz) else hz)
            r = max(r, .012)
            p = V((xc, y, zc)) + d * (r + off)
            if flat and p.z < sole + .010: p.z = sole + .010 * (1 + .0)
            row.append(p)
        # close the toe and heel: shrink the first and last section into a point-ish ring
        e = 1.0
        if k == nz - 1: e = .30
        elif k == nz - 2: e = .70
        elif k == nz - 3: e = .92
        elif k == 0: e = .72
        if e < 1:
            cen = sum(row, V((0, 0, 0))) / na; row = [cen + (p - cen) * e for p in row]
        if toe_up > 0 and k >= nz - 3:
            lift = toe_up * (k - (nz - 4)) / 2; row = [p + V((0, 0, lift)) for p in row]
        rows.append(row)
    return rows, ys


def shoe(c, s, o, kind="shoe"):
    b = c.b; w = U.wfix(c, {"foot_" + s: .85, "toe_" + s: .15})
    boot_c = c.color(o.get("boot"), "#4a3f3a"); toe_c = o.get("toe_cap"); sole_c = o.get("sole", "#2a2420")
    upper = c.use("fs_upper", "boot" if kind in ("boot", "riding") else "linen", tint=hexc(boot_c), sway=0.0) if kind not in ("felt",) else c.use("fs_upper", "quilted", tint=hexc(boot_c), sway=0.0, dirt=.5, gray=1.0)
    sole = c.use("fs_sole", "leather", tint=hexc(sole_c, .6))
    rows, ys = _foot_rings(c, s, toe_up=.012 if kind in ("shoe", "felt") else .004)
    mid = lambda p: V((p[0], (ys[0] + ys[-1]) / 2, .04))
    closed = [r + [r[0]] for r in rows]
    b.grid(closed, b.metric(closed), lambda p, *_: w(p), upper, ref=mid)
    for rr in (rows[0], rows[-1]): b.cap_fan(rr, sum(rr, V((0, 0, 0))) / len(rr), lambda p, *_: w(p), upper, ref=mid)
    b.tube(_sole_outline(rows), .0065, sole, lambda p, *_: w(p), 5, closed=True)
    if toe_c:
        tc = c.use("fs_toe", "satin", tint=hexc(toe_c), sway=0.0) if kind != "riding" else c.use("fs_toe", "leather", tint=hexc(toe_c))
        b.tube(rows[-2] + [rows[-2][0]], .0065, tc, lambda p, *_: w(p), 5)
    return rows


def _sole_outline(rows):
    """Outline of the sole: lowest points of every section, down one side and back up the other (a closed loop)."""
    left = []; right = []
    for r in rows:
        lowest = sorted(r, key=lambda p: p.z)[:3]; xs = sorted(lowest, key=lambda p: p.x)
        left.append(xs[0]); right.append(xs[-1])
    return left + right[::-1]


def shaft(c, s, o, t0, kind, height, fur=None, cuff=None):
    """Boot shaft from the ankle up the calf: t0 fraction from the ankle (0 = ankle .. 1 = knee), height as a fraction of the shin."""
    K = c.P["ll_" + s]; F = c.P["foot_" + s]; w = lambda p, *_: c.one("ll_" + s)
    boot_c = c.color(o.get("boot"), "#4a3f3a")
    m = c.use("fs_shaft", "quilted" if kind == "felt" else ("boot" if kind in ("boot", "riding") else "silk"), tint=hexc(boot_c), sway=0.0, dirt=.5) if kind != "felt" else c.use("fs_shaft", "quilted", tint=hexc(boot_c), sway=0.0, dirt=.5)
    pts = U.limb(c, K, F, 1.0 - height, 1.02, .016 if kind != "felt" else .026, m, w, nv=7, nu=14, trim=False)
    top = pts[-1] if False else pts[0]
    if fur:
        fm = c.use("fs_fur", "fur_white", tint=hexc(fur), sway=0.0)
        c.b.tube(top[:-1], .021, fm, w, 7, closed=True)
    elif cuff:
        cm = c.use("fs_cuff", "silk", tint=hexc(cuff), sway=0.0, tex="linen")
        c.b.tube(top[:-1], .007, cm, w, 5, closed=True)


@style("legs", "women_soft_shoes", doc="Flat cloth shoes with a turned-up toe and a thin sole; trousers show above.", options={"boot": "shoe hex", "toe_cap": "hex", "sole": "hex", "color": "trousers hex"})
def women_soft_shoes(c, o):
    for s in ("l", "r"): shoe(c, s, o, "shoe")


@style("legs", "women_soft_boots", doc="Soft ankle to mid-calf boots with a flat sole, toe cap and a silk cuff.", options={"boot": "hex", "toe_cap": "hex", "height": "0.2..0.7", "cuff": "hex", "color": "trousers hex"})
def women_soft_boots(c, o):
    for s in ("l", "r"):
        shoe(c, s, o, "soft"); shaft(c, s, o, 0, "soft", float(o.get("height", .42)), cuff=o.get("cuff", o.get("toe_cap")))


@style("legs", "women_felt_boots", doc="Thick felt boots to the knee with a fur cuff and a turned toe.", options={"boot": "felt hex", "fur_cuff": "hex", "height": "0.4..0.9", "color": "trousers hex"})
def women_felt_boots(c, o):
    for s in ("l", "r"):
        shoe(c, s, o, "felt"); shaft(c, s, o, 0, "felt", float(o.get("height", .72)), fur=o.get("fur_cuff", "#f3f6f8"))


@style("legs", "women_fur_boots", doc="Fur cuffed winter boots with a steel edged sole.", options={"boot": "hex", "fur": "hex", "sole": "hex"})
def women_fur_boots(c, o):
    o = dict(o); o.setdefault("toe_cap", "#c4d2e0")
    for s in ("l", "r"):
        shoe(c, s, o, "soft"); shaft(c, s, o, 0, "soft", float(o.get("height", .6)), fur=o.get("fur", "#ffffff"))


@style("legs", "women_riding_boots", doc="Knee high leather riding boots with a flat sole.", options={"boot": "hex", "toe_cap": "hex", "height": "0.5..1.0"})
def women_riding_boots(c, o):
    for s in ("l", "r"):
        shoe(c, s, o, "riding"); shaft(c, s, o, 0, "riding", float(o.get("height", .9)), cuff=o.get("toe_cap"))


alias("legs", "women_ankle_boots", "women_soft_boots", height=.22)

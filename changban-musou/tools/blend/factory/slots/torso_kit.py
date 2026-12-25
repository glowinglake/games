"""Torso kit (owner: torso): shared builders for torso_armor.py and torso_cloth.py.  No styles are registered here.

  zr(c, z)                      body height -> reference-male height (inverse of c.Z), so bump functions are body independent
  wfn(c, *bones)                fast skin weights (KD tree) copied from the nearest body vertices of those bones
  mats(c, o, plate, ...)        registers the torso_* materials (plate, trim, strap, sash, cord, robe, collar, mirror, jade, bone, dark ...)
  shell(c, mat, top, bot, off)  surface shell fitted to the body: top(t), bot(t) heights, off(z, t) offset; t0..t1 arc (default full ring)
  band(c, curve, width, ...)    ribbon that follows a curve (t, z) over the body (straps, sashes, bandoliers)
  dome(c, prof, C, N, U, ...)   outward lathe with an interior reference point (always faces out)
  boss(c, C, N, kind, R, ...)   real beast head boss: tiger, lion, dragon, ox
  round_mirror(...), studs(...), belt(...), hang(...), under_robe(...), edge(...)
Everything is in Blender axes (+X wearer's left, -Y front, +Z up).  t = angle around the body, 0 = front, + toward the wearer's left.
"""
import math
import numpy as np
from mathutils import Vector as V
from mathutils.kdtree import KDTree
from ..core import IDX, BONES, REF_PTS, hexc
from ..geo import ss

PI = math.pi
TORSO_BONES = ("pelvis", "spine1", "spine2", "chest")
WS = TORSO_BONES + ("clav_l", "clav_r", "ua_l", "ua_r", "neck")      # shoulder-inclusive weights: shells that wrap the shoulder caps follow the arms


def zr(c, z):
    return float(np.interp(z, c.zpts, REF_PTS))


def gs(x, w):
    return math.exp(-(x / w) ** 2)


def wfn(c, *names):
    names = names or TORSO_BONES
    key = ("kitw",) + tuple(names)
    if key in c.shared: return c.shared[key]
    idx = np.where(np.isin(c.dom, list(c.sets(*names))))[0]
    kd = KDTree(len(idx))
    for j, i in enumerate(idx): kd.insert(V(c.bv[i]), j)
    kd.balance(); Wm = c.W[idx]

    def f(p, *_):
        w = np.zeros(Wm.shape[1])
        for _co, j, d in kd.find_n(V(p), 14): w += Wm[j] / (d + .012) ** 2
        return w / w.sum()
    c.shared[key] = f
    return f


# ---------------------------------------------------------------------------------------------- materials
def mats(c, o, plate="lamellar_small", k=1.4, trim_default=None, **kw):
    """Registers the standard torso materials; returns {role: surface name}.  `plate` is a preset (tinted by o.color unless the preset has baked colours: pass tint=None)."""
    pal = c.palette
    col = c.color(o.get("color"), pal.get("metal", "#c9d2de")); trim = c.color(o.get("trim"), trim_default or pal.get("trim", "#c8923a"))
    cord = c.color(o.get("cord"), pal.get("accent", "#1c3f7a")); under = c.color(o.get("under"), pal.get("main", "#e8e8e4"))
    M = {}
    pk = dict(kw)
    if "tint" not in pk and not o.get("baked"): pk["tint"] = hexc(col, k)
    if pk.get("tint", 0) is None: pk.pop("tint")
    if o.get("tex"): pk["tex"] = o["tex"]
    pk = dict({"cord_tint": hexc(cord, .9)}, **pk)
    M["plate"] = c.use("torso_plate", plate, **pk)
    M["trim"] = c.use("torso_trim", "trim", tint=hexc(trim), rough_mul=.75)
    M["strap"] = c.use("torso_strap", "leather", tint=hexc(c.color(o.get("strap"), "#6b5a4d"), 1.0))
    M["sash"] = c.use("torso_sash", "silk", tint=hexc(c.color(o.get("belt"), cord), 1.1), tex="jacquard")
    M["cord"] = c.use("torso_cord", "cord", tint=hexc(cord))
    M["robe"] = c.use("torso_robe", "silk", tint=hexc(under), sway=0.0, dirt=.5)
    M["collar"] = c.use("torso_collar", "linen", tint=hexc(c.color(o.get("collar"), cord), 1.2), tex="linen")
    M["mirror"] = c.use("torso_mirror", "mirror")
    M["bone"] = c.use("torso_bone", "bone_horn")
    M["dark"] = c.use("torso_dark", "leather", tint=hexc("#16100d"), rough_mul=.6)
    M["jade"] = c.use("torso_jade", "jade")
    M["gold"] = M["trim"]
    return M


# ---------------------------------------------------------------------------------------------- shells and bands
def circ(c):
    return .15


def shell(c, mat, top, bot, off, t0=-PI, t1=PI, seg=72, nv=20, w=None, uv_scale=1.0, flip=None, uv1=None, rad=None, uvf=None, trange=None):
    """Surface shell around the body.  top(t), bot(t): heights; off(z, t): offset from the skin (metres).  Returns the rows of points."""
    b = c.b; w = w or (wfn(c, *WS) if rad else wfn(c)); ths0 = np.linspace(t0, t1, seg + 1); rows = []; TH = []
    for k in range(nv + 1):
        f = k / nv; row = []; ths = np.linspace(*trange(f), seg + 1) if trange else ths0; TH.append(ths)
        for t in ths:
            z = bot(t) + (top(t) - bot(t)) * f
            if rad: r = rad(z, t) + off(z, t); row.append(V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z)))
            else: row.append(c.torso_point(z, t, off(z, t)))
        rows.append(row)
    uv = [[(uvf(t, p.z) if uvf else ((t + PI) * circ(c) * uv_scale, p.z * uv_scale)) for t, p in zip(TH[i], r)] for i, r in enumerate(rows)]
    b.grid(rows, uv, w, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])), uv1=uv1)
    return rows


def edge(c, pts, rad, mat, w=None, closed=False, flat=(1, .75)):
    c.b.tube(pts, rad, mat, w or wfn(c), 6, flat, closed)


def surf(c, t, z, off):
    return c.torso_point(z, t, off)


def band(c, curve, width, off, mat, w=None, cols=3, trim=None, trim_rad=.0045, extra=None, uvs=1.0, rad=None):
    """Ribbon following curve = [(t, z), ...] over the torso.  width in metres.  extra(s, d) -> additional offset."""
    b = c.b; w = w or (wfn(c, *WS) if rad else wfn(c)); R0 = circ(c); n = len(curve); rows = []
    uvals = [(t * R0, z) for t, z in curve]
    for i, (t, z) in enumerate(curve):
        a = uvals[max(i - 1, 0)]; bb = uvals[min(i + 1, n - 1)]
        du, dz = bb[0] - a[0], bb[1] - a[1]; L = math.hypot(du, dz) or 1
        pu, pz = -dz / L, du / L; row = []
        for d in np.linspace(-.5, .5, cols):
            uu = t * R0 + pu * d * width; zz = z + pz * d * width
            tt = uu / R0; oo = off + (extra(i / (n - 1), d) if extra else 0)
            if rad: r = rad(zz, tt) + oo; row.append(V((math.sin(tt) * r, c.cy(zz) - math.cos(tt) * r, zz)))
            else: row.append(c.torso_point(zz, tt, oo))
        rows.append(row)
    b.grid(rows, b.metric(rows, uvs, uvs), w, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    if trim:
        for s in (0, -1): b.tube([r[s] for r in rows], trim_rad, trim, w, 6)
    return rows


def curve(t0, z0, t1, z1, n=14, bow=0.0):
    """Curve in (t, z) from (t0, z0) to (t1, z1) with an optional sideways bow in t."""
    return [(t0 + (t1 - t0) * k + bow * math.sin(k * PI), z0 + (z1 - z0) * k) for k in np.linspace(0, 1, n)]


# ---------------------------------------------------------------------------------------------- lathe helpers
def frame(N, up=V((0, 0, 1))):
    N = V(N).normalized(); Vv = (V(up) - N * V(up).dot(N))
    Vv = Vv.normalized() if Vv.length > 1e-4 else V((1, 0, 0)); U = Vv.cross(N)
    return N, Vv, U


def dome(c, prof, C, N, U, mat, w, seg=20, sx=1.0, inner=None):
    """Lathe whose normals face out: profile (r, h) goes from the outside toward the centre and up."""
    b = c.b; N = V(N).normalized(); U = V(U); U = (U - N * U.dot(N)).normalized(); Y = N.cross(U); rows = []
    for r, h in prof:
        rows.append([V(C) + N * h + (U * math.cos(q) * sx + Y * math.sin(q)) * r for q in np.linspace(0, 2 * PI, seg + 1)])
    R = max(p[0] for p in prof) or .01
    L = np.concatenate([[0], np.cumsum([math.dist(prof[i], prof[i + 1]) for i in range(len(prof) - 1)])])
    ref = V(C) - N * (inner if inner is not None else R * .5)
    b.grid(rows, [[(j / seg * 2 * PI * R, L[i]) for j in range(seg + 1)] for i in range(len(prof))], lambda p, i, j: w(p), mat, ref=ref)


def cone(c, base, d, L, r, mat, w, seg=8):
    d = V(d).normalized(); N, _, U = frame(d)
    dome(c, [(r, 0), (r * .6, L * .4), (.0005, L)], base, d, U, mat, w, seg, inner=L * .5)


def rtube(c, pts, r0, r1, mat, w, seg=8, flat=(1, 1)):
    n = len(pts); rad = [r0 + (r1 - r0) * i / max(n - 1, 1) for i in range(n)]
    c.b.tube(pts, rad, mat, w, seg, flat)


def surf_normal(c, t, z):
    p = c.torso_point(z, t, 0); q = c.torso_point(z, t, .1)
    return p, (q - p).normalized()


# ---------------------------------------------------------------------------------------------- beast head
def boss(c, C, N, kind, R, M, w, up=V((0, 0, 1)), relief=False):
    """Real beast-head boss (lathe domes, tubes, cones) of radius R at C facing N.  kind: tiger | lion | dragon | ox."""
    N, Vv, U = frame(N, up)
    P = lambda u, v, h: V(C) + U * (u * R) + Vv * (v * R) + N * (h * R)
    gold, dark, bone = M["trim"], M["dark"], M["bone"]
    sc = lambda prof: [(r * R, h * R) for r, h in prof]
    if relief:
        # flat relief plate under the boss: beast_relief atlas quarter (tiger, lion / dragon, ox)
        q = {"tiger": (0, .5), "lion": (.5, .5), "dragon": (0, 0), "ox": (.5, 0)}[kind]; rp = c.use("torso_relief", "beast_relief")
        rows = []; uv1 = []
        for a in np.linspace(-1, 1, 9):
            rows.append([P(u * 1.55, a * 1.55, .02) for u in np.linspace(-1, 1, 9)])
            uv1.append([(q[0] + .25 + u * .25, q[1] + .25 + a * .25) for u in np.linspace(-1, 1, 9)])
        c.b.grid(rows[::-1], uv1[::-1], lambda p, i, j: w(p), rp, ref=V(C) - N * R, uv1=uv1[::-1])
    dome(c, sc([(1.14, 0), (1.14, .07), (1.02, .11), (.96, .08)]), C, N, U, gold, w, 20)
    dome(c, sc([(.96, .08), (.88, .13), (.62, .18), (.3, .21), (.0005, .22)]), C, N, U, gold, w, 20)
    eye_y = .16 if kind != "ox" else .0
    for s in (1, -1):
        dome(c, sc([(.15, .17), (.0005, .19)]), P(s * .34, eye_y, 0), N, U, dark, w, 14)
        dome(c, sc([(.10, .19), (.07, .23), (.0005, .26)]), P(s * .34, eye_y, 0), N, U, bone, w, 14)
        dome(c, sc([(.045, .245), (.0005, .27)]), P(s * .34, eye_y, 0), N, U, dark, w, 8)
        rtube(c, [P(s * .12, eye_y + .13, .25), P(s * .36, eye_y + .24, .26), P(s * .62, eye_y + .12, .23)], .065 * R, .04 * R, gold, w, 8, (.8, 1))
    rtube(c, [P(0, eye_y + .1, .24), P(0, -.04, .28)], .07 * R, .09 * R, gold, w, 8)
    dome(c, sc([(.2, .23), (.15, .31), (.0005, .36)]), P(0, -.1, 0), N, U, gold, w, 16, 1.3)
    for s in (1, -1):
        dome(c, sc([(.2, .22), (.12, .3), (.0005, .33)]), P(s * .2, -.3, 0), N, U, gold, w, 14)
    rtube(c, [P(-.5, -.34, .2), P(-.26, -.5, .25), P(0, -.4, .27), P(.26, -.5, .25), P(.5, -.34, .2)], .03 * R, .03 * R, dark, w, 6)
    for s in (1, -1): cone(c, P(s * .2, -.5, .24), -Vv * .9 + N * .15, .26 * R, .05 * R, bone, w, 6)
    if kind == "tiger":
        for s in (1, -1):
            dome(c, sc([(.34, .02), (.3, .12), (.18, .19), (.0005, .22)]), P(s * .86, .86, 0), N, U, gold, w, 14)
            dome(c, sc([(.16, .17), (.0005, .2)]), P(s * .86, .86, 0), N, U, dark, w, 10)
        for q in range(-2, 3):
            rtube(c, [P(q * .09, .5, .22), P(q * .08, .72, .2)], .018 * R, .01 * R, dark, w, 5)
    elif kind == "lion":
        for a in np.linspace(0, 2 * PI, 19)[:-1]:
            d = U * math.cos(a) + Vv * math.sin(a)
            cone(c, V(C) + d * R * 1.08 + N * R * .05, d * .9 + N * .35, .5 * R, .13 * R, gold, w, 7)
        for a in np.linspace(.15, 2 * PI + .15, 15)[:-1]:
            d = U * math.cos(a) + Vv * math.sin(a)
            cone(c, V(C) + d * R * 1.0 + N * R * .1, d * .6 + N * .6, .32 * R, .09 * R, gold, w, 6)
    elif kind == "dragon":
        for s in (1, -1):
            rtube(c, [P(s * .5, .62, .12), P(s * .8, .95, .1), P(s * .75, 1.35, .08), P(s * 1.0, 1.7, .08)], .09 * R, .018 * R, gold, w, 7)
            rtube(c, [P(s * .56, -.3, .12), P(s * 1.15, -.28, .1), P(s * 1.55, -.62, .1), P(s * 1.45, -1.05, .1)], .045 * R, .012 * R, gold, w, 6)
            rtube(c, [P(s * .35, .55, .24), P(s * .6, .62, .2)], .05 * R, .03 * R, gold, w, 6)
    elif kind == "ox":
        for s in (1, -1):
            rtube(c, [P(s * .72, .42, .12), P(s * 1.3, .46, .1), P(s * 1.6, .85, .1), P(s * 1.45, 1.5, .1)], .11 * R, .02 * R, bone, w, 8)
            dome(c, sc([(.26, .02), (.18, .16), (.0005, .2)]), P(s * 1.05, .1, 0), N, U, gold, w, 10, .6)
        ring = [P(math.sin(q) * .17, -.62 + math.cos(q) * .17, .22) for q in np.linspace(0, 2 * PI, 17)[:-1]]
        c.b.tube(ring, .03 * R, gold, w, 6, (1, 1), True)


def round_mirror(c, C, N, R, M, w, up=V((0, 0, 1)), studs_n=12, rim=True):
    """Polished round mirror (hujing) with a raised rim and studs."""
    N, Vv, U = frame(N, up)
    dome(c, [(R * 1.18, -.004), (R * 1.2, .006), (R * 1.08, .014), (R * 1.0, .011)], C, N, U, M["trim"], w, 36)
    dome(c, [(R * 1.0, .011), (R * .86, .016), (R * .55, .025), (R * .2, .030), (.0005, .0305)], C, N, U, M["mirror"], w, 36)
    if rim:
        for q in range(studs_n):
            a = q / studs_n * 2 * PI; d = U * math.cos(a) + Vv * math.sin(a)
            dome(c, [(.0055, 0), (.0048, .003), (.0004, .0055)], V(C) + d * R * 1.1 + N * .012, N, U, M["trim"], w, 8)


def studs(c, pts, nrm, r, M, w, mat=None, h=.006):
    for p, n in zip(pts, nrm):
        N, _, U = frame(n); dome(c, [(r, 0), (r * .85, h * .5), (r * .5, h * .9), (.0004, h)], p, N, U, mat or M["trim"], w, 8)


# ---------------------------------------------------------------------------------------------- belts and hanging items
def belt(c, o, M, kind=None, z=1.0, h=.062, buckle=None, off=.030, w=None):
    """kind: sash | leather | jade | rope | none.   buckle: round | beast | plain | none."""
    b = c.b; Z = c.Z; kind = kind or o.get("belt_type", "leather"); buckle = buckle or o.get("buckle", "round")
    if kind in (None, "none", False): return
    if kind in ("leather", "jade", "plate", "sash") and not o.get("belt_legacy"):          # art 2026-12-23: flat woven bands (belts.py)
        from .belts import woven_belt
        return woven_belt(c, o, M, kind, z, h, buckle, off, w)
    bw = w or wfn(c, "pelvis", "spine1"); ths = np.linspace(-PI, PI, 61); zc = Z(z + h / 2 / .82 * .82)
    onp = lambda zz, t, oo: c.torso_point(zz, t, oo)
    if kind in ("leather", "jade", "plate"):
        mat = M["strap"] if kind != "plate" else M["plate"]
        zs = [(z, off - .004), (z + .004, off), (z + h * .5, off + .003), (z + h - .004, off), (z + h, off - .004)]
        zs = [(Z(a), d) for a, d in zs]
        rows = [[onp(a, t, d) for t in ths] for a, d in zs]
        b.grid(rows, [[((t + PI) * .15 * 2, p.z * 2) for t, p in zip(ths, r)] for r in rows], bw, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
        for a in (z + .002, z + h - .002): edge(c, [onp(Z(a), t, off + .003) for t in ths[:-1]], .0035, M["trim"], bw, True)
        if kind == "jade":
            for q in range(-4, 5):
                t = q * .27
                for dz in (.0,):
                    p = onp(Z(z + h / 2), t, off + .003); n = (onp(Z(z + h / 2), t, .2) - p).normalized(); N, Vv, U = frame(n)
                    dome(c, [(.034, 0), (.032, .006), (.026, .01), (.0005, .011)], p, N, U, M["trim"], bw, 4, sx=1.0)
                    dome(c, [(.026, .009), (.022, .013), (.0005, .016)], p, N, U, M["jade"], bw, 4)
        else:
            for q in range(-5, 6):
                if q == 0: continue
                p = onp(Z(z + h / 2), q * .30, off + .003); n = (onp(Z(z + h / 2), q * .3, .2) - p).normalized(); N, Vv, U = frame(n)
                dome(c, [(.008, 0), (.007, .004), (.0005, .006)], p, N, U, M["trim"], bw, 8)
    elif kind == "sash":
        mat = M["sash"]
        zs = [(z - .012, off - .003), (z + .012, off + .006), (z + h * .6, off + .010), (z + h + .008, off + .004), (z + h + .02, off - .004)]
        rows = []
        for a, d in zs:
            rows.append([onp(Z(a), t, d + .004 * math.sin(7 * t + a * 40) * (1 if a > z else .3)) for t in ths])
        b.grid(rows, [[((t + PI) * .15, p.z) for t, p in zip(ths, r)] for r in rows], bw, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    elif kind == "rope":
        for k_, ph in enumerate((0, 1)):
            pts = [onp(Z(z + .02 + h * .5 + .012 * math.sin(t * 9 + ph * 3.1)), t, off + .003 + .008 * math.cos(t * 9 + ph * 3.1)) for t in ths[:-1]]
            edge(c, pts, .0075, c.use("torso_rope", "rope_cord"), bw, True, (1, 1))
    zc = z + h / 2
    if buckle in (None, "none", False): return
    cc = onp(Z(zc), 0, off + .006); n = V((0, -1, .02))
    N, Vv, U = frame(n)
    if buckle == "round":
        dome(c, [(.04, -.004), (.042, .006), (.034, .012), (.030, .009), (.020, .015), (.0005, .019)], cc, N, U, M["trim"], bw, 28)
    elif buckle == "plain":
        rows = [[cc + U * x + Vv * y + N * (.006 + .008 * (1 - (abs(x) / .045) ** 2) * (1 - (abs(y) / .035) ** 2)) for x in np.linspace(-.045, .045, 7)] for y in np.linspace(-.035, .035, 5)]
        b.grid(rows[::-1], b.metric(rows), bw, M["trim"], ref=cc - N * .02)
        edge(c, [cc + U * x + Vv * y + N * .008 for x, y in ((-.046, -.036), (.046, -.036), (.046, .036), (-.046, .036))], .004, M["trim"], bw, True)
    elif buckle in ("beast", "tiger", "lion", "dragon", "ox"):
        boss(c, cc, N, "tiger" if buckle == "beast" else buckle, .036, M, bw)


def hang(c, o, M, items, z=1.0, off=.04):
    """Hanging items at the belt: pouch, gourd, tassel, jade, bell, fan.  items: list of strings (positions alternate sides)."""
    b = c.b; Z = c.Z; bw = wfn(c, "pelvis", "spine1"); onp = lambda zz, t, oo: c.torso_point(zz, t, oo)
    pos = [.95, -.95, 1.5, -1.5, 2.2, -2.2]
    for i, it in enumerate(items or []):
        t = pos[i % len(pos)]; p = onp(Z(z + .02), t, off); n = (onp(Z(z), t, .3) - onp(Z(z), t, 0)).normalized()
        if it == "pouch":
            q = p + V((0, 0, -.06)); N, Vv, U = frame(n)
            rows = [[q + U * x + Vv * y + N * (.012 + .02 * (1 - (x / .045) ** 2) * (1 - ((y + .02) / .07) ** 2)) for x in np.linspace(-.045, .045, 6)] for y in np.linspace(-.05, .045, 6)]
            b.grid(rows[::-1], b.metric(rows), bw, M["strap"], ref=q - N * .03)
            edge(c, [q + U * x + Vv * y + N * .014 for x, y in ((-.046, -.05), (.046, -.05), (.046, .045), (-.046, .045))], .003, M["trim"], bw, True)
        elif it == "gourd":
            q = p + V((0, 0, -.09)); N, _, U = frame(V((0, 0, 1)), n)
            dome(c, [(.03, -.04), (.04, -.02), (.04, 0), (.022, .02), (.017, .035), (.022, .05), (.032, .07), (.03, .09), (.012, .11), (.0005, .115)], q + N * .0, V((0, 0, 1)), n, M["strap"], bw, 14)
        elif it == "jade":
            q = p + V((0, 0, -.1))
            c.b.tube([p + V((0, 0, -.01)), q + V((0, 0, .04))], .0025, M["cord"], bw, 4)
            N, _, U = frame(n); dome(c, [(.024, -.004), (.022, .004), (.012, .007), (.0005, .008)], q + n * .008, n, V((0, 0, 1)), M["jade"], bw, 18)
        elif it == "tassel":
            pins = [p + V((x, 0, 0)) for x in (-.012, 0, .012)]
            mt = c.use("torso_tassel", "tassel", tint=hexc(c.color(o.get("cord"), c.palette.get("accent", "#1c3f7a")), 1.2))
            c.cloth("ribbon", "pelvis", pins, .34, [.03, .05], mt)
        elif it == "bell":
            q = p + V((0, 0, -.05)); dome(c, [(.016, -.015), (.014, .004), (.01, .014), (.0005, .018)], q, V((0, 0, 1)), n, M["trim"], bw, 10)


# ---------------------------------------------------------------------------------------------- under robe with crossed collars
def under_robe(c, M, o, z_lo=1.24, layers=None, cross="left", depth=.125, flare=0.0, hem=None, body=True, e0=.014, rad=None):
    """Robe around the upper body with crossed collars.  layers: list of materials (inner first); the last layer is the outer collar.
    cross: 'left' = the wearer's left panel lies on top (historical youren), 'right' = the other way.  Returns on_up(z, t, off)."""
    b = c.b; Z = c.Z
    uz = np.linspace(Z(z_lo), Z(1.535), 16); ut = np.linspace(-PI, PI, 49); cwt = wfn(c, "pelvis", "spine1", "spine2", "chest", "clav_l", "clav_r", "neck")
    def on_up(z, t, off):
        r = (rad or c.Rt)(min(max(z, Z(.9)), Z(1.53)), t) + off; return V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z))
    if body:
        rows = [[on_up(z, t, .013) for t in ut] for z in uz]
        b.grid(rows, [[(t * .13, z) for t in ut] for z in uz], cwt, M["robe"], ref=lambda p: V((0, c.cy(p[2]), p[2])))
    layers = layers or [M["collar"]]; top_side = 1 if cross == "left" else -1
    for li, lm in enumerate(layers):
        dep = depth * (.55 + .45 * (li + 1) / len(layers)); e0_ = e0 + li * .0042; wd = .016 + (len(layers) - 1 - li) * .004 + .004
        for s in (1, -1):
            cl = []
            for k in np.linspace(0, 1, 22):
                t = s * (2.9 * (1 - k) ** 1.15 - .30 * k ** 2); z = Z(1.522) - .012 * math.cos(t) - dep * ss(.38, 1, k) * k; cl.append((t, z))
            bump = (.006 if s == top_side else 0.0)
            band_ = [[on_up(z + dz, t + dt_ * s, e0_ + bump + e) for t, z in cl] for dz, dt_, e in ((-wd, -.05, -.004), (-wd * .5, -.03, .003), (wd * .25, .02, .004), (wd * .8, .05, -.003))]
            b.grid(band_, b.metric(band_), cwt, lm, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    return on_up


def neck_cloth(c, M, on_up, mat=None):
    b = c.b; Z = c.Z; nw = wfn(c, "chest", "neck"); nt = np.linspace(-PI, PI, 57); rows = []
    for a, (z, off) in enumerate([(1.452, .016), (1.462, .034), (1.482, .041), (1.500, .036), (1.506, .026), (1.512, .036), (1.527, .036), (1.538, .024), (1.536, .012)]):
        zz = Z(z); zc = min(zz, Z(1.533))
        rows.append([on_up(zc, t, off * (1 + .22 * math.sin(5 * t + a * .8) + .14 * math.sin(11 * t - a))) + V((0, 0, zz - zc - .030 * max(math.cos(t), 0) + .004 * math.sin(7 * t + a))) for t in nt])
    b.grid(rows, [[(t * .1, r_[0].z) for t in nt] for r_ in rows], nw, mat or M["collar"], ref=lambda p: V((0, c.cy(p[2]), p[2])))


# ---------------------------------------------------------------------------------------------- standard profiles
def top_armhole(c, z=1.405, drop=.085, v=0.0, vw=.5, back=0.0):
    """Top edge: armholes at the sides, optional V neckline of depth v (metres) in front."""
    Z = c.Z
    def f(t):
        s = abs(math.sin(t)); zz = Z(z) - drop * ss(.55, 1.0, s)
        if v: zz -= v * gs(t, vw)
        if back: zz -= back * gs(abs(t) - PI, .6)
        return zz
    return f


def flat(z):
    return lambda t: z


# ---------------------------------------------------------------------------------------------------------------------- bare skin and shoulder radius
def skin_torso(c, mat="skin"):
    """The avatar's own torso faces as skin (for bare-chest styles).  The body slot keeps them in c.shared['torso_faces']."""
    fl = c.shared.get("torso_faces") or []
    if not fl: return
    bv = c.bv; W = c.W; dom = c.dom
    used = sorted({i for f, _ in fl for i in f}); mp = {i: n for n, i in enumerate(used)}; fuv2 = []
    for f, _ in fl:
        q = []
        for i in f:
            bb = dom[i]; p = bv[i]; oo = np.array(c.P[BONES[bb][0]]); q.append(((math.atan2(p[0] - oo[0], -(p[1] - oo[1])) * .09), p[2]))
        us = [a[0] for a in q]
        if max(us) - min(us) > .25: q = [(a[0] + (.5655 if a[0] < 0 else 0), a[1]) for a in q]
        fuv2.append(q)
    c.b.push_faces([bv[i] for i in used], [[mp[i] for i in f] for f, _ in fl], [W[i] for i in used], [u for _, u in fl], fuv2, mat)


def rs_fn(c):
    """Radius field that includes the shoulder caps: the torso field plus a smooth lobe around each shoulder joint (rs(z, t))."""
    if "rs" in c.shared: return c.shared["rs"]
    Z = c.Z; PL = c.P["ua_l"]; xs = abs(PL.x); zs = PL.z; ys = PL.y; sc = c.height / 1.82

    def f(z, t):
        base = c.Rt(min(max(z, Z(.9)), Z(1.545)), t)
        dz = (z - zs + .005 * sc) / (.092 * sc)
        if abs(dz) >= 1: return base
        k = 1 - dz * dz; sgn = 1 if math.sin(t) >= 0 else -1
        cx = (xs - .02 * sc) * sgn; cyy = ys - c.cy(z); phi = math.atan2(cx, -cyy)
        rc = math.hypot(cx, cyy) + .075 * sc
        d = (t - phi + PI) % (2 * PI) - PI
        amp = max(0.0, rc - c.Rt(min(max(z, Z(.9)), Z(1.545)), phi)) * k
        return base + amp * math.exp(-(d / .62) ** 2)
    c.shared["rs"] = f
    return f


# ---------------------------------------------------------------------------------------------------------------------- author words
def _ok(c, v):
    return isinstance(v, str) and (v.startswith("#") or v in c.palette)


BUCKLES = {"lion_face": "lion", "lion": "lion", "tiger_head": "tiger", "tiger": "tiger", "dragon": "dragon", "ox": "ox", "beast": "beast", "round": "round", "plain": "plain"}


def norm(c, o):
    """Normalises free-form option values written by hero authors (dicts for belt / under / plate / necklace, words instead of colours, synonyms)."""
    o = dict(o or {}); pal = c.palette
    b = o.get("belt")
    if isinstance(b, dict):
        if b.get("buckle"): o["buckle"] = BUCKLES.get(b["buckle"], "plain")
        if _ok(c, b.get("color")): o["belt"] = b["color"]
        else: o.pop("belt")
    if o.get("belt_buckle"): o["buckle"] = BUCKLES.get(o["belt_buckle"], "plain")
    if isinstance(o.get("buckle"), str): o["buckle"] = BUCKLES.get(o["buckle"], o["buckle"])
    for key in ("under", "undershirt", "under_jerkin"):
        v = o.get(key)
        if isinstance(v, dict): v = v.get("color")
        if _ok(c, v): o.setdefault("under", v) if key != "under" else o.__setitem__("under", v)
        if key != "under": o.pop(key, None)
        elif not _ok(c, o.get("under")): o.pop("under", None)
    lin = o.get("lining")
    if _ok(c, lin): o.setdefault("under", lin)
    elif isinstance(lin, str): o.setdefault("fur", lin)
    o.pop("lining", None)
    if o.get("laces"): o.setdefault("cord", o["laces"])
    if o.get("rivets") and "studs" not in o: o["studs"] = o["rivets"]
    if o.get("robe_color"): o.setdefault("under", o["robe_color"])
    if o.get("robe") == "flowery_brocade": o.setdefault("robe_tex", "brocade_plum")
    nk = o.get("necklace")
    if isinstance(nk, dict):
        o["necklace"] = "claws" if "claw" in str(nk.get("type", "claw")) else "beads"
        if _ok(c, nk.get("cord")): o["cord"] = nk["cord"]
    pl = o.get("plate")
    if isinstance(pl, dict) and "mirror" in str(pl.get("type", "")):
        o["emblem"] = "mirror"; o["mirror_size"] = float(pl.get("size", .05)); o["mirror"] = pl.get("metal") if _ok(c, pl.get("metal")) else None
    for key in ("color", "trim", "cord", "belt", "collar", "strap", "inner", "wrap", "yoke", "thread", "band", "badge_color", "inner", "patch"):
        v = o.get(key)
        if v is not None and not _ok(c, v): o.pop(key)
    return o


def tstyle(name, doc="", options=None):
    """@style('torso', ...) that normalises author words first."""
    import functools
    from . import style

    def deco(fn):
        @functools.wraps(fn)
        def g(c, o): return fn(c, norm(c, o))
        style("torso", name, doc=doc, options=options or {})(g)
        return fn
    return deco

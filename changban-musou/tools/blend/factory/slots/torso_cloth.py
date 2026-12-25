"""Torso cloth styles (owner: torso): robes, dresses, jackets, wraps, tunics.  Fitted to the body by ray casts (shoulder caps included), male and female.

Common options: color (outer cloth), under (inner layer), inner (third layer), collar (collar cloth), trim (edge / thread), belt (sash), cord, strap,
  pattern  cloud | crane | dragon | bamboo | plum | coin | wave | lotus | keyfret | phoenix | pheasant | diamond | tiger  (brocade on the outer cloth)
  thread   hex of the brocade thread (default gold)      cross left | right (the wearer's left panel lies on top = left)
  belt_type sash | leather | jade | rope | plate | none  buckle round | plain | beast | none      hang  list: pouch gourd jade tassel bell
  sleeves_match bool (body sleeves take the robe colour, default true)
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias
from ..core import hexc
from ..geo import ss
from . import torso_kit as K
from .torso_kit import WS, tstyle, norm, PI, gs, zr, wfn, mats, shell, edge, band, curve, boss, round_mirror, belt, hang, under_robe, top_armhole, flat, dome, frame
from .torso_armor import BASE, opts

CL = dict(BASE, pattern="brocade name", thread="brocade thread hex", sleeves_match="bool")


def copts(**kw):
    return dict(CL, **kw)


PATTERNS = ("cloud", "crane", "dragon", "bamboo", "plum", "coin", "wave", "lotus", "keyfret", "phoenix", "pheasant", "diamond", "tiger")


def cloth_mat(c, o, name, color, pattern=None, preset="silk", k=1.0, **kw):
    thread = c.color(o.get("thread") or o.get("trim"), "#d8b050")
    if pattern: pattern = next((q for q in PATTERNS if q in str(pattern)), None)      # author words like "black_cloud" -> cloud
    if pattern:
        return c.use(name, f"brocade_{pattern}", tint=hexc(color, k * 1.5), cord_tint=hexc(thread, 1.0), sway=0.0, dirt=.15, **kw)
    if preset == "silk" and "tex" not in kw: kw["tex"] = "linen"
    return c.use(name, preset, tint=hexc(color, k), sway=0.0, dirt=.15, **kw)


def match_sleeves(c, o, color):
    if o.get("sleeves_match", True) and "sleeve" in c.mats: c.mats["sleeve"]["tint"] = hexc(color, .9)


def sash(c, M, mat, z0, h, off, knot="side", tails=True, folds=.004, trim=True, ph=0.0):
    b = c.b; Z = c.Z; w = wfn(c, "pelvis", "spine1"); ths = np.linspace(-PI, PI, 73)
    prof = [(0, -.006), (.12, .004), (.35, .008 + folds), (.65, .008), (.88, .004), (1.0, -.004)]
    rows = []
    for f, d in prof:
        rows.append([c.torso_point(Z(z0) + h * f, t, off + d + folds * math.sin(6 * t + ph + f * 5) * (.4 + f)) for t in ths])
    b.grid(rows, [[((t + PI) * .15, p.z) for t, p in zip(ths, r)] for r in rows], w, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    if trim:
        for f in (0.0, 1.0): edge(c, [p + (p - V((0, c.cy(p.z), p.z))).normalized() * .002 for p in rows[0 if f == 0 else -1][:-1]], .0035, M["trim"], w, True)
    if knot and knot != "none":
        t = {"side": -.85, "front": 0.0, "back": PI}[knot]; zc = Z(z0) + h * .5
        p = c.torso_point(zc, t, off + .01); n = (c.torso_point(zc, t, .3) - c.torso_point(zc, t, 0)).normalized(); N, Vv, U = frame(n)
        dome(c, [(.034, 0), (.030, .014), (.016, .024), (.0005, .027)], p, N, U, mat, w, 14, 1.2)
        for s in (1, -1):
            dome(c, [(.022, .006), (.02, .016), (.01, .024), (.0005, .026)], p + U * s * .03 + Vv * -.012 + N * .004, N, U, mat, w, 10)
        if tails:
            q = p - Vv * .02
            for i in (0, 1):
                pins = [q + U * (x + (i - .5) * .03) + N * .01 for x in (-.014, 0, .014)]
                c.cloth("ribbon", "pelvis", pins, .50 - i * .08, [.045, .07], M["sash"])


def diag_edge(c, M, rs, off_fn, trimmat, zt=1.40, zb=1.02, tcol=-.28, tend=-1.45):
    """Left-over-right closing line of a robe from the collar crossing to the right flank."""
    Z = c.Z; pts = []
    for k in np.linspace(0, 1, 18):
        z = Z(zt) - (Z(zt) - Z(zb)) * k; t = tcol + (tend - tcol) * k ** 1.1
        r = rs(z, t) + off_fn(z, t) + .004; pts.append(V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z)))
    edge(c, pts, .0055, trimmat, wfn(c, *WS))
    return pts


def robe(c, o, *, layers=1, off0=.034, flare=.016, z_lo=.90, folds=.004, belt_kind="sash", belt_h=.11, belt_z=1.0, default_pattern=None, collar_depth=.13, top_z=1.525, knot="side", quilt=0.0, diag=True,
         main_preset="silk", collar_mat=None):
    Z = c.Z; b = c.b; pal = c.palette; rs = K.rs_fn(c)
    outer = c.color(o.get("color"), pal.get("main", "#e8e8e4")); inner = c.color(o.get("under"), "#efe9dc"); inner2 = c.color(o.get("inner"), "#b04040")
    pattern = o.get("pattern", default_pattern)
    M = mats(c, o, "lamellar_small", tint=None, k=1.0, trim_default="#c8a24a")
    M["robe_main"] = cloth_mat(c, o, "torso_robe_main", outer, pattern, main_preset, 1.0 if pattern else 1.0)
    cols = [inner2, inner][-(layers):] if layers > 1 else [inner]
    layer_mats = []
    for i, col in enumerate(([inner2, inner] if layers > 2 else [inner])[-max(layers - 1, 1):]):
        layer_mats.append(c.use(f"torso_layer{i}", "silk", tint=hexc(col, 1.0), tex="linen", sway=0.0))
    if o.get("collar"): layer_mats.append(c.use("torso_collar_c", "silk", tint=hexc(c.color(o.get("collar"), outer), 1.0), tex="linen", sway=0.0))
    else: layer_mats.append(M["robe_main"])
    if collar_mat: layer_mats[-1] = collar_mat
    K.skin_torso(c)
    match_sleeves(c, o, outer)
    off = lambda z, t: (.012 + (off0 - .012) * ss(Z(1.50), Z(1.30), z) + flare * ss(Z(1.04), Z(z_lo), z)
                        + folds * (math.sin(5 * t + z * 28) * .6 + math.sin(9 * t - z * 17) * .4) * ss(Z(1.45), Z(1.2), z)
                        + quilt * math.sin(z * 150) * math.sin(t * 17) * ss(Z(1.45), Z(1.2), z)
                        + (.007 * ss(-.03, .03, t - (-.28 - 1.17 * (Z(1.40) - z) / (Z(1.40) - Z(1.02)))) * (1 - ss(1.2, 1.8, t)) * ss(Z(1.38), Z(1.34), z) if diag else 0))
    top = lambda t: Z(top_z)
    rows = shell(c, M["robe_main"], top, flat(Z(z_lo)), off, seg=64, nv=32, rad=rs, uv_scale=1.0)
    edge(c, [p for p in rows[0][:-1]], .005, M["trim"], closed=True)
    on_up = under_robe(c, M, o, 1.24, layers=layer_mats, cross=o.get("cross", "left"), depth=collar_depth, body=False, e0=off0 * .42 + .006, rad=rs)
    if diag: diag_edge(c, M, rs, off, layer_mats[-1] if o.get("collar") else M["trim"])
    if belt_kind == "sash":
        sm = c.use("torso_sash2", "silk", tint=hexc(c.color(o.get("belt"), "#7a2a2a"), 1.0), tex="linen", sway=0.0)
        sash(c, M, sm, belt_z, belt_h, off0 + flare * ss(Z(1.04), Z(z_lo), Z(belt_z)) * 0 + .004, knot=knot)
    else:
        belt(c, o, M, belt_kind, belt_z, h=belt_h * .6, buckle=o.get("buckle", "plain"), off=off0 + .004)
    hang(c, o, M, o.get("hang"), belt_z, off0 + .015)
    return M, rs, off, on_up


# ---------------------------------------------------------------------------------------------------------- scholar, Daoist, court, layered
@tstyle("scholar_robe", doc="Scholar robe: loose long robe, collar crossed left over right with a second inner layer, wide sash, optional brocade (wide sleeves are the arms slot).",
       options=copts(layers="1-3 collar layers"))
def scholar_robe(c, o):
    robe(c, o, layers=int(o.get("layers", 2)), off0=.036, flare=.02, default_pattern=o.get("pattern"))


def taiji(c, C, N, R, M, w, light="#f2efe6"):
    N, Vv, U = frame(N)
    ml = c.use("torso_taiji_w", "linen", tint=hexc(light), tex="linen"); md = c.use("torso_taiji_b", "leather", tint=hexc("#0d0b0b"))
    dome(c, [(R * 1.12, 0), (R * 1.12, .008), (R * 1.0, .014), (R * .98, .01)], C, N, U, M["trim"], w, 32)
    dome(c, [(R * .98, .01), (R * .7, .014), (R * .0005, .016)], C, N, U, md, w, 32)
    # light half: polygon fan of the right half minus the upper bulge plus the lower bulge (S curve)
    pts = [(0, R * .98)]
    pts += [(math.sin(a) * R * .98, math.cos(a) * R * .98) for a in np.linspace(0, PI, 17)[1:-1]]
    pts += [(0, -R * .98)]
    pts += [(-math.sin(a) * R * .49, -R * .49 + math.cos(a) * R * .49) for a in np.linspace(PI, 0, 11)[1:-1]]
    pts += [(0, 0)]
    pts += [(math.sin(a) * R * .49, R * .49 - math.cos(a) * R * .49) for a in np.linspace(0, PI, 11)[1:-1]]
    # triangulate: fan from several interior anchors (the polygon is star shaped around (0.0,0) except the bulges; ear clipping)
    P = [V(C) + U * x + Vv * y + N * .0165 for x, y in pts]; idx = list(range(len(P))); tris = []
    def area(a, b, cc): return (b[0] - a[0]) * (cc[1] - a[1]) - (b[1] - a[1]) * (cc[0] - a[0])
    guard = 0
    while len(idx) > 3 and guard < 500:
        guard += 1; ok = False
        for i in range(len(idx)):
            a, bb, cc = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            if area(pts[a], pts[bb], pts[cc]) >= 0: continue          # reflex (polygon runs clockwise)
            inside = False
            for j in idx:
                if j in (a, bb, cc): continue
                q = pts[j]
                if area(pts[a], pts[bb], q) <= 0 and area(pts[bb], pts[cc], q) <= 0 and area(pts[cc], pts[a], q) <= 0: inside = True; break
            if inside: continue
            tris.append((a, bb, cc)); idx.pop(i); ok = True; break
        if not ok: break
    if len(idx) == 3: tris.append(tuple(idx))
    fs = [list(t) for t in tris]
    c.b.push_faces(P, fs, [w(p) for p in P], [[(P[i].x, P[i].z) for i in f] for f in fs], [[(P[i].x, P[i].z) for i in f] for f in fs], ml)
    for sgn, mat in ((1, ml), (-1, md)):
        dome(c, [(R * .12, .013), (R * .09, .02), (R * .0005, .024)], V(C) + Vv * sgn * R * .49, N, U, md if sgn > 0 else ml, w, 10)


@tstyle("daoist_robe", doc="Daoist robe: three collar layers, cloud brocade, wide sash, taiji disc or bronze mirror plate on the chest (emblem=taiji|mirror|none).",
       options=copts(emblem="taiji|mirror|none", layers="1-3"))
def daoist_robe(c, o):
    M, rs, off, on_up = robe(c, o, layers=int(o.get("layers", 3)), off0=.04, flare=.024, default_pattern=o.get("pattern", "cloud"), belt_h=.13, folds=.005)
    em = o.get("emblem", "taiji"); w = wfn(c, *WS); Z = c.Z
    p, n = K.surf_normal(c, 0, Z(1.27)); r = rs(Z(1.27), 0) + off(Z(1.27), 0); C = V((0, c.cy(Z(1.27)) - r, Z(1.27))) + V((0, -.012, 0))
    if em == "taiji": taiji(c, C, V((0, -1, .1)), .06, M, w)
    elif em == "mirror":
        bm = c.use("torso_mirror_b", "bronze_hammered", tint=hexc(c.color(o.get("mirror") or "#9a8040", "#9a8040"), 1.1), rough_mul=.5)
        round_mirror(c, C, V((0, -1, .1)), float(o.get("mirror_size", .05)), dict(M, mirror=bm), w)


@tstyle("court_robe", doc="Official court robe: stiff round collar, big square embroidered badge on chest and back, jade belt plaques.", options=copts(badge="brocade preset name", badge_color="hex"))
def court_robe(c, o):
    Z = c.Z; w = wfn(c, *WS)
    M, rs, off, on_up = robe(c, o, layers=2, off0=.04, flare=.02, default_pattern=o.get("pattern"), belt_kind="jade", belt_h=.1, folds=.003, diag=True)
    badge = o.get("badge", "crane"); bc = c.color(o.get("badge_color"), "#2a5a9a")
    bm = c.use("torso_badge", f"brocade_{badge}", tint=hexc(bc, 1.0), cord_tint=hexc(c.color(o.get("thread"), "#d8b050")), sway=0.0)
    for tc in (0.0, PI):
        rows = shell(c, bm, lambda t: Z(1.38), lambda t: Z(1.17), lambda z, t: off(z, t) + .007, tc - .52, tc + .52, 10, 8, w, rad=rs)
        edge(c, rows[-1] + rows[0][::-1] + [rows[-1][0]], .0045, M["trim"], w, False)
        edge(c, [r[0] for r in rows] + [r[-1] for r in rows[::-1]], .0045, M["trim"], w, False)
    # stiff round collar plate at the shoulders
    cm = c.use("torso_ccol", "silk", tint=hexc(c.color(o.get("collar"), "#1a2a50"), 1.0), tex="jacquard", sway=0.0)
    rows = shell(c, cm, lambda t: Z(1.505), lambda t: Z(1.455), lambda z, t: .030 + .01 * math.sin((z - Z(1.455)) / (Z(1.505) - Z(1.455)) * PI), seg=64, nv=4, w=wfn(c, "chest", "clav_l", "clav_r", "neck"), rad=rs)
    edge(c, rows[0][:-1], .005, M["trim"], closed=True); edge(c, rows[-1][:-1], .005, M["trim"], closed=True)


@tstyle("layered_robes", doc="Open outer robe over two inner layers of different colours: the outer panels part at the front and flare; inner layers show at collar and chest.",
       options=copts(gap="front opening 0.1..0.6 rad"))
def layered_robes(c, o):
    Z = c.Z; w = wfn(c, *WS); rs = K.rs_fn(c)
    pal = c.palette; outer = c.color(o.get("color"), pal.get("main", "#e8e8e4")); under = c.color(o.get("under"), "#efe9dc"); inner = c.color(o.get("inner"), "#b04040")
    M = mats(c, o, "lamellar_small", tint=None, trim_default="#c8a24a"); K.skin_torso(c)
    m_in2 = c.use("torso_layer2", "silk", tint=hexc(inner, 1.0), tex="linen", sway=0.0)
    m_in1 = c.use("torso_layer1", "silk", tint=hexc(under, 1.0), tex="linen", sway=0.0)
    m_out = cloth_mat(c, o, "torso_robe_main", outer, o.get("pattern"), "silk")
    match_sleeves(c, o, under)
    g0 = float(o.get("gap", .2))
    top = lambda t: Z(1.50); hem = Z(.90)
    shell(c, m_in2, top, flat(hem), lambda z, t: .018 + .016 * ss(Z(1.04), hem, z), seg=64, nv=16, rad=rs)
    shell(c, m_in1, top, flat(hem + .02), lambda z, t: .030 + .02 * ss(Z(1.04), hem, z) + .004 * math.sin(7 * t + z * 20) * ss(Z(1.4), Z(1.2), z), seg=64, nv=18, rad=rs)
    gap = lambda f: g0 + .75 * (1 - f) ** 1.3
    for sg in (1, -1):
        tr = (lambda f: (gap(f), PI)) if sg > 0 else (lambda f: (-PI, -gap(f)))
        rows = shell(c, m_out, top, flat(hem - .02), lambda z, t: .046 + .04 * ss(Z(1.04), hem, z) + .006 * math.sin(6 * t + z * 25) * ss(Z(1.4), Z(1.1), z), seg=44, nv=24, rad=rs, trange=tr)
        e = [r[0 if sg > 0 else -1] for r in rows]; edge(c, e, .008, M["trim"], w)
        edge(c, rows[0], .006, M["trim"], w)
    layer = [m_in2, m_in1]
    under_robe(c, M, o, 1.24, layers=layer, cross=o.get("cross", "left"), body=False, e0=.026, rad=rs)
    sm = c.use("torso_sash2", "silk", tint=hexc(c.color(o.get("belt"), inner), 1.0), tex="linen", sway=0.0)
    sash(c, M, sm, 1.0, .09, .056, knot="front")
    hang(c, o, M, o.get("hang"), 1.0, .06)


# ---------------------------------------------------------------------------------------------------------- dress
@tstyle("dress_bodice", doc="Court-lady / dancer bodice: fitted to the bust and waist, neckline round|low|sweetheart|high, wide sash with a bow, optional pearl lacquer plates.",
       options=copts(neckline="round|low|sweetheart|high|crossed", plates="bool", collar_height="high|normal", bow="front|back|side|none"))
def dress_bodice(c, o):
    Z = c.Z; w = wfn(c, *WS); rs = K.rs_fn(c); pal = c.palette
    col = c.color(o.get("color"), pal.get("main", "#f6dfe4")); nk = o.get("neckline", "high" if o.get("collar_height") == "high" else "round"); plates = o.get("plates", bool(o.get("band")))
    M = mats(c, o, "scale_fish", tint=None, k=1.0, trim_default="#d8c0a0"); K.skin_torso(c)
    fab = cloth_mat(c, o, "torso_dress", col, o.get("pattern"), "silk")
    lining = c.use("torso_lining", "silk", tint=hexc(c.color(o.get("under"), col), 1.0), tex="linen", sway=0.0)
    match_sleeves(c, o, c.color(o.get("under"), col))
    v = {"round": 0.0, "low": .05, "sweetheart": .075, "high": 0.0, "crossed": 0.0}.get(nk, 0)
    vw = .45 if nk == "sweetheart" else .9
    top = (lambda t: Z(1.50) - .012 * gs(abs(t) - PI, .4)) if nk in ("high", "crossed") else top_armhole(c, 1.415, .11, v=v, vw=vw)
    off = lambda z, t: .009 + .004 * math.sin(7 * t + z * 30) * ss(Z(1.0), Z(1.2), z) + (.016 * ss(Z(1.0), Z(.93), z))
    rows = shell(c, fab, top, flat(Z(.99)), off, seg=84, nv=24, rad=rs if nk in ("high", "crossed") else None)
    edge(c, rows[-1][:-1], .0055, M["trim"], w, True)
    if nk in ("crossed", "high") and o.get("collar_height", "high") == "high" or nk == "crossed":
        under_robe(c, M, o, 1.24, layers=[lining, fab], cross=o.get("cross", "left"), body=False, e0=.014, rad=rs, depth=.11)
    if plates:
        pm = c.use("torso_pearl", "scale_fish", tint=hexc(c.color(o.get("band"), "#f4eef0"), 1.15), gray=.85, rough_mul=.5)
        sp = lambda z, t: .016 + .006 * (((z - Z(1.07)) / .035) % 1.0) ** 1.5
        rr = shell(c, pm, lambda t: Z(1.30) if abs(t) < 2.9 else Z(1.30), flat(Z(1.07)), sp, seg=84, nv=10)
        edge(c, rr[-1][:-1], .005, M["trim"], w, True); edge(c, rr[0][:-1], .005, M["trim"], w, True)
    sm = c.use("torso_sash2", "silk", tint=hexc(c.color(o.get("belt"), "#8b3a52"), 1.0), tex="linen", sway=0.0)
    sash(c, M, sm, 1.0, .12, .026, knot=o.get("bow", "back") if o.get("bow") != "none" else None)
    hang(c, o, M, o.get("hang"), 1.0, .05)


@tstyle("quilted_coat", doc="Quilted padded jacket with high crossed collar, frog buttons, hip length with flare; fur=sheepskin|white|grey adds a fur collar and hem.",
       options=copts(fur="fur preset", length="hip|short", quilt="bool", yoke="hex"))
def quilted_coat(c, o):
    Z = c.Z; w = wfn(c, *WS); rs = K.rs_fn(c); pal = c.palette
    col = c.color(o.get("color"), pal.get("main", "#dfeff8")); M = mats(c, o, "lamellar_small", tint=None, trim_default="#f0c24b"); K.skin_torso(c)
    qm = c.use("torso_quilt", "quilted", tint=hexc(col, 1.2), nrm_depth=1.2, sway=0.0)
    match_sleeves(c, o, col)
    hem = Z(.88 if o.get("length", "hip") == "hip" else .96)
    off = lambda z, t: (.012 + .034 * ss(Z(1.50), Z(1.30), z) + .028 * ss(Z(1.04), hem, z) + .004 * math.sin(z * 120) * math.sin(t * 14) * ss(Z(1.45), Z(1.0), z)
                        + (.007 * ss(-.03, .03, t - (-.28 - 1.17 * (Z(1.40) - z) / (Z(1.40) - Z(1.02)))) * (1 - ss(1.2, 1.8, t)) * ss(Z(1.38), Z(1.34), z)))
    rows = shell(c, qm, lambda t: Z(1.50), flat(hem), off, seg=96, nv=26, rad=rs)
    edge(c, rows[0][:-1], .006, M["trim"], w, True)
    diag_edge(c, M, rs, off, M["trim"], zt=1.42, zb=.98)
    fur = o.get("fur")
    cm = c.use("torso_ccol", "silk", tint=hexc(c.color(o.get("collar"), col), 1.0), tex="linen", sway=0.0)
    if fur:
        fm = c.use("torso_fur", {"sheepskin": "sheepskin", "white": "fur_white", "grey": "fur_grey", "wolf": "fur_wolf"}.get(fur, "sheepskin"))
        shell(c, fm, lambda t: Z(1.545), lambda t: Z(1.45), lambda z, t: .026 + .014 * math.sin(t * 15 + z * 80), seg=60, nv=5, rad=rs, uv_scale=1.4)
        shell(c, fm, flat(hem + .075), flat(hem - .01), lambda z, t: off(z, t) + .016 + .01 * math.sin(t * 17 + z * 90), seg=84, nv=5, rad=rs, uv_scale=1.4)
    else:
        rows = shell(c, cm, lambda t: Z(1.552), lambda t: Z(1.46), lambda z, t: .018 + .008 * math.sin((z - Z(1.46)) / (Z(1.552) - Z(1.46)) * PI), seg=64, nv=5, rad=rs)
        edge(c, rows[-1][:-1], .005, M["trim"], w, True)
    if o.get("yoke"):
        ym = c.use("torso_yoke", "leather", tint=hexc(o["yoke"], 1.0))
        shell(c, ym, lambda t: Z(1.50), lambda t: Z(1.40) - .05 * gs(t, .5), lambda z, t: off(z, t) + .012, seg=64, nv=6, rad=rs)
    for q in range(4):                                                                       # frog buttons on the closing line
        k = (q + .5) / 4; z = Z(1.40) - (Z(1.40) - Z(1.02)) * k; t = -.28 + (-1.45 + .28) * k ** 1.1
        r = rs(z, t) + off(z, t) + .007; p = V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z)); n = (p - V((0, c.cy(z), z))).normalized(); N, Vv, U = frame(n)
        dome(c, [(.014, 0), (.011, .007), (.0005, .01)], p, N, U, M["trim"], w, 10)
    belt(c, o, M, o.get("belt_type", "leather"), 1.0, h=.05, buckle=o.get("buckle", "plain"), off=.058)
    hang(c, o, M, o.get("hang"), 1.0, .07)


# ---------------------------------------------------------------------------------------------------------- wraps, tunics
@tstyle("barbarian_wrap", doc="Bare chest with a diagonal cloth wrap over one shoulder, wide sash and optional claw / bead necklace (south-western chieftain).",
       options=copts(necklace="claws|beads|none", side="left|right", wrap="hex"))
def barbarian_wrap(c, o):
    Z = c.Z; w = wfn(c, *WS); rs = K.rs_fn(c); K.skin_torso(c); sg = 1 if o.get("side", "left") == "left" else -1
    M = mats(c, o, "lamellar_small", tint=None, trim_default="#c8a24a")
    wm = cloth_mat(c, o, "torso_wrap", c.color(o.get("wrap", o.get("color")), "#8a2a1a"), o.get("pattern"), "silk")
    cv = curve(-sg * .75, Z(1.04), sg * 1.05, Z(1.43), 18, bow=-sg * .15)
    band(c, cv, .13, .020, wm, w, cols=5, trim=M["trim"], rad=rs)
    cb = curve(sg * 1.05, Z(1.46), sg * 2.3, Z(1.40), 8) + curve(sg * 2.3, Z(1.40), -sg * 2.5, Z(1.08), 12)[1:]
    band(c, cb, .12, .020, wm, w, cols=5, trim=M["trim"], rad=rs)
    sm = c.use("torso_sash2", "silk", tint=hexc(c.color(o.get("belt"), "#3a2a20"), 1.0), tex="linen", sway=0.0)
    sash(c, M, sm, .99, .10, .016, knot=o.get("knot", "side"), folds=.006)
    nk = o.get("necklace", "claws")
    if nk != "none":
        n = 17; pts = []; dirs = []
        for k in np.linspace(-1, 1, n):
            t = k * 1.25; z = Z(1.50) - .115 * (1 - k * k) ** .8 - .02; r = rs(z, t) + .022 + .014 * (1 - k * k)
            pts.append(V((math.sin(t) * r, c.cy(z) - math.cos(t) * r, z)))
        cord = c.use("torso_cord2", "cord", tint=hexc(c.color(o.get("cord"), "#3a2a1a")))
        c.b.tube(pts, .0035, cord, w, 6)
        for i in range(1, n - 1, 2 if nk == "claws" else 1):
            p = pts[i]; nrm = (p - V((0, c.cy(p.z), p.z))).normalized()
            if nk == "claws":
                K.cone(c, p, -V((0, 0, 1)) * .8 + nrm * .55, .052 * (1 - abs(i - n / 2) / n * .5), .0085, M["bone"], w, 7)
            else:
                dome(c, [(.011, -.005), (.011, .005), (.005, .011), (.0005, .012)], p, nrm, V((0, 0, 1)), M["bone"], w, 8)
    hang(c, o, M, o.get("hang"), .99, .05)


@tstyle("peasant_tunic", doc="Plain cloth tunic with a V neck, patches, hip length and a rope belt (peasants, Yellow Turban rebels; colour is free).",
       options=copts(patches="bool", tattered="bool"))
def peasant_tunic(c, o):
    Z = c.Z; w = wfn(c, *WS); rs = K.rs_fn(c); pal = c.palette
    col = c.color(o.get("color"), pal.get("main", "#b8a050")); M = mats(c, o, "lamellar_small", tint=None, trim_default="#6b5a40"); K.skin_torso(c)
    tm = c.use("torso_tunic", "hemp_coarse", tint=hexc(col, 1.1))
    match_sleeves(c, o, col)
    hem = Z(.92)
    off = lambda z, t: .012 + .026 * ss(Z(1.50), Z(1.30), z) + .014 * ss(Z(1.04), hem, z) + .008 * math.sin(6 * t + z * 19) * ss(Z(1.45), Z(1.0), z)
    bot = (lambda t: hem + .045 * math.sin(t * 11) ** 2 * (1 if o.get("tattered") else .3))
    top = lambda t: Z(1.50) - .06 * gs(t, .4) * ss(0, 1, 1 - abs(t) / PI)
    rows = shell(c, tm, top, bot, off, seg=84, nv=22, rad=rs)
    edge(c, rows[-1][:-1], .006, c.use("torso_tunic_edge", "hemp_coarse", tint=hexc(col, .7)), w, True)
    if o.get("patches", True):
        pm = c.use("torso_patch", "hemp_coarse", tint=hexc(o.get("patch", "#6a7a8a"), 1.0))
        for tc, zc, ww, hh in ((.5, 1.12, .16, .14), (-1.3, 1.28, .14, .12), (2.1, 1.1, .18, .15)):
            shell(c, pm, lambda t, zc=zc, hh=hh: Z(zc) + hh / 2, lambda t, zc=zc, hh=hh: Z(zc) - hh / 2, lambda z, t: off(z, t) + .005, tc - ww, tc + ww, 8, 6, w, rad=rs)
    belt(c, o, M, o.get("belt_type", "rope"), 1.0, h=.05, buckle="none", off=.052)
    hang(c, o, M, o.get("hang"), 1.0, .06)


# ---------------------------------------------------------------------------------------------------------- aliases (words of the hero authors)
alias("torso", "bodice", "dress_bodice"); alias("torso", "dress", "dress_bodice"); alias("torso", "corselet", "dress_bodice", plates=True)
alias("torso", "padded_jacket", "quilted_coat"); alias("torso", "quilted", "quilted_coat"); alias("torso", "winter_coat", "quilted_coat", fur="sheepskin")
alias("torso", "robe_with_mirror_plate", "daoist_robe", emblem="mirror", pattern="cloud"); alias("torso", "daoist", "daoist_robe"); alias("torso", "taoist_robe", "daoist_robe")
alias("torso", "robe", "scholar_robe"); alias("torso", "scholar", "scholar_robe"); alias("torso", "officer_robe", "court_robe"); alias("torso", "official_robe", "court_robe")
alias("torso", "outer_robe", "layered_robes"); alias("torso", "open_robe", "layered_robes"); alias("torso", "wrap", "barbarian_wrap"); alias("torso", "tunic", "peasant_tunic")
alias("torso", "cloth_tunic", "peasant_tunic"); alias("torso", "rebel_tunic", "peasant_tunic", color="#c8a820")
# names owned by torso/female_dress.py (dance_corselet, silk_bodice, padded_coat, quilted_jacket, court_dress, scholar_hanfu, archer_cuirass, inventor_coat, southern_queen) are NOT aliased here

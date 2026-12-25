"""Pole weapons: spear (qiang), ji (halberd), guandao (great saber on a pole), axe, staff, banner, lance.

Shared shaft system: a = 0 at the butt while building, the right palm sits at shaft.grip_at (metres from the butt) and becomes the origin.
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge, bezier, arc_pts, rot_about, curve
from . import blades, parts, ornaments

SECTIONS = {"round": (14, False, 0.0), "octagon": (8, True, math.pi / 8), "hex": (6, True, math.pi / 6), "square": (4, True, math.pi / 4)}


# ------------------------------------------------------------------------------------------------ shaft
def wrap_zone(ctx, kind, a0, a1, rfun, mat, pitch=0.0135, depth=0.0014, seg=12, bands=0):
    if a1 - a0 < 0.02 or kind == "none": return
    if kind == "rings":
        n = max(int((a1 - a0) / pitch), 1); pr = []
        for i in range(n):
            p0 = a0 + (a1 - a0) * i / n; p1 = a0 + (a1 - a0) * (i + 1) / n; rr = rfun((p0 + p1) / 2) * 1.0
            pr += [(rr, p0), (rr + depth, (p0 + p1) / 2), (rr, p1)]
        ctx.lathe(pr, mat, seg=seg)
    elif kind == "spiral":
        parts.spiral_wrap(ctx, a0, a1, rfun((a0 + a1) / 2) * 0.998, pitch * 1.1, depth * 1.3, mat, 10, 5)
    elif kind == "plain":
        n = 6; pr = [(rfun(a0 + (a1 - a0) * i / n) * 1.07, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        pr = [(pr[0][0] * 0.96, a0)] + pr + [(pr[-1][0] * 0.96, a1)]
        ctx.lathe(pr, mat, seg=seg)
    elif kind == "bands":
        nb = bands or 4; bw = (a1 - a0) / (nb * 2 - 1)
        for i in range(nb):
            parts.band(ctx, a0 + i * 2 * bw, rfun(a0 + i * 2 * bw + bw / 2), bw, mat, bulge=1.1)


def make_shaft(ctx, o, defaults=None):
    """Builds the shaft along +a from the butt (a = 0); sets ctx.A0 so the right palm is the origin.  Returns a dict of positions."""
    s = o.sub("shaft")
    d = defaults or {}
    L = s("length", d.get("length", 1.7)); grip_at = s("grip_at", d.get("grip_at", 0.55)); reach = s("reach", d.get("reach", 0.62))
    r0 = parts.clamp_grip(s("radius", d.get("radius", 0.0155))); taper = s("taper", d.get("taper", 0.12)); swell = s("swell", 0.0)
    sec = s("section", "round"); mat = s("material", d.get("material", "wood"))
    seg, crisp, phase = SECTIONS[sec]
    ctx.A0 = grip_at
    n = 9; ts = np.linspace(0, 1, n)
    rf = lambda a: max(r0 * (1 - taper * a / L) * (1 + swell * math.sin(math.pi * a / L)), 0.0125)
    pts = [A(L * t) for t in ts]; rad = [rf(L * t) for t in ts]
    ctx.tube(pts, rad, mat, seg, up=EU, crisp=crisp, phase=phase, cap=(True, True))
    # hand wraps
    w = s.sub("wrap")
    kind = w("type", d.get("wrap", "rings")); wl = w("length", 0.17); wm = w("material", "wrap")
    pitch = w("pitch", 0.0135); depth = w("depth", 0.0014)
    for ctr in (grip_at, grip_at + reach):
        wrap_zone(ctx, kind, max(ctr - wl / 2, 0.02), min(ctr + wl / 2, L - 0.02), rf, wm, pitch, depth)
    if w("extra", None) is not None:
        for z in w("extra", []):
            wrap_zone(ctx, z.get("type", "spiral"), z["from"], z["to"], rf, z.get("material", wm), z.get("pitch", pitch), depth)
    # bands and hoops
    for b in s.items("bands"):
        a = b("at", 0.3); bw = b("width", 0.02)
        parts.band(ctx, a, rf(a), bw, b("material", "trim"), bulge=b("bulge", 1.14))
    hp = s.sub("hoops")
    if hp.has("every"):
        e = hp("every", 0.3); f = hp("from", 0.2); t = hp("to", L - 0.2); a = f
        while a < t:
            parts.band(ctx, a, rf(a), hp("width", 0.012), hp("material", "trim"), bulge=hp("bulge", 1.12)); a += e
    ctx.zones.append((grip_at - 0.08, grip_at + 0.08, rf(grip_at))); ctx.zones.append((grip_at + reach - 0.08, grip_at + reach + 0.08, rf(grip_at + reach)))
    return {"L": L, "grip_at": grip_at, "reach": reach, "rf": rf, "r0": r0, "mat": mat}


def butt(ctx, o, sh):
    b = o.sub("butt"); kind = b("type", "cap"); m = b("material", "steel"); r = sh["rf"](0.0); s = b("size", 1.0)
    if kind == "none": return 0.0
    if kind == "cap":
        ctx.lathe([(r * 1.2, 0.02 * s), (r * 1.3, 0.0), (r * 1.2, -0.012 * s), (r * 0.8, -0.03 * s), (r * 0.25, -0.05 * s), (0.001, -0.06 * s)], m, at=A(0), seg=14); return 0.06 * s
    if kind == "spike":
        ctx.lathe([(r * 1.3, 0.03 * s), (r * 1.4, 0.0), (r * 1.0, -0.015 * s), (r * 0.7, -0.04 * s), (r * 0.5, -0.07 * s), (0.001, -0.17 * s)], m, seg=12); return 0.17 * s
    if kind == "ball":
        ctx.lathe([(r * 1.2, 0.02 * s), (r * 1.5, 0.0), (r * 0.8, -0.012 * s)], m, seg=14); ctx.ball(A(-0.035 * s), 0.03 * s, m, 14, 8); return 0.065 * s
    if kind == "ferrule":
        ctx.lathe([(r * 1.35, 0.06 * s), (r * 1.5, 0.05 * s), (r * 1.2, 0.0), (r * 1.55, -0.012 * s), (r * 1.25, -0.02 * s), (r * 0.9, -0.045 * s), (r * 0.4, -0.06 * s), (0.001, -0.07 * s)], m, seg=16); return 0.07 * s
    if kind == "dragon":
        parts.collar(ctx, A(0.02), -EA, r, "plain", m, 1.0, 1.0)
        ornaments.dragon_head(ctx, A(-0.01), -EA, EU, 0.12 * s, m, b("jaw_material", "bone"), horns=True); return 0.14 * s
    if kind == "blade":
        with ctx.reflected(0.0):
            bb = o.sub("butt").sub("blade")
            st = {"edge": "double", "length": 0.17 * s, "width": 0.015, "shape": "leaf", "tip": "point", "tip_len": 0.07, "thick": 0.004}
            from .core import Opts
            blades.blade_from_options(ctx, Opts(merge(st, bb.d), bb.root, bb.path), 0.02, "blade")
        parts.collar(ctx, A(0.0), -EA, r, "plain", m, 1.0, 0.7); return 0.19 * s
    raise ValueError(f"unknown butt type {kind}")


# ------------------------------------------------------------------------------------------------ side blades
def moon(ctx, mat, centre, R, arc, width, thick, sgn=1, edge="outer", spine_mat=None, tilt=None):
    """Crescent blade in the (a, u) plane: arc of radius R around centre (a, u) from arc[0] to arc[1] degrees (0 = +a, 90 = +u).
    The cutting edge is on the outer side (edge='outer') or the inner side.  sgn = -1 builds the -u side."""
    ps = np.radians(np.linspace(arc[0], arc[1], 34))
    P = np.stack([centre[0] + R * np.cos(ps), sgn * (centre[1] + R * np.sin(ps))], 1)
    k = np.linspace(0, 1, len(ps)); f = np.sin(math.pi * k) ** 0.75 + 0.0
    f = np.maximum(f, 0.0)
    wt = 0.5 * width * f * (0.9 if edge == "outer" else 1.0); wb = 0.5 * width * f
    th = thick * f ** 0.45; st = th * 0.85
    sign = sgn * (1 if edge == "outer" else -1)
    blades.solid(ctx, mat, P, wt, wb, th, st, ("a", "u", "s"), sign, 0.55, 0.0, (), "glow", spine_mat)


def prong(ctx, mat, p0, p1, p2, p3, width, thick, sgn=1):
    """Curved forked prong (bezier in the (a, u) plane)."""
    pts = bezier(np.array(p0), np.array(p1), np.array(p2), np.array(p3), 22)
    P = np.array([[p[0], sgn * p[1]] for p in pts]); k = np.linspace(0, 1, len(P))
    f = (1 - k ** 1.5) * 0.92 + 0.08 * (1 - k)
    blades.solid(ctx, mat, P, width * f, width * f, thick * (1 - k ** 0.9) + 0.0003, None, ("a", "u", "s"), 1.0, 0.5, 0.0, (), "glow")


# ------------------------------------------------------------------------------------------------ spear heads
HEAD_STYLES = {
    "leaf": {"edge": "double", "length": 0.30, "width": 0.0255, "shape": "leaf", "tip": "point", "tip_len": 0.12, "thick": 0.0056, "flat": 0.0},
    "willow": {"edge": "double", "length": 0.36, "width": 0.021, "shape": "willow", "tip": "needle", "tip_len": 0.14, "thick": 0.005, "flat": 0.0},
    "pike": {"edge": "double", "length": 0.42, "width": 0.0185, "shape": "straight", "taper": 0.18, "tip": "needle", "tip_len": 0.2, "thick": 0.0052, "flat": 0.0},
    "serpent": {"edge": "double", "length": 0.46, "width": 0.0175, "shape": "parallel", "taper": 0.1, "tip": "needle", "tip_len": 0.12, "thick": 0.0046, "wave": {"n": 3, "amp": 0.0125}, "flat": 0.0},
    "flame": {"edge": "double", "length": 0.34, "width": 0.021, "shape": "leaf", "tip": "needle", "tip_len": 0.1, "thick": 0.0048, "wave": {"n": 2, "amp": 0.01}, "flat": 0.0},
    "broad": {"edge": "single", "length": 0.46, "width": 0.032, "back": 0.36, "shape": "broad", "tip": "clip", "tip_len": 0.14, "thick": 0.0058, "curve": 0.03, "curve_at": 0.2, "ridge": 0.6, "flat": 0.12},
    "spade": {"edge": "double", "length": 0.20, "width": 0.034, "shape": "leaf", "tip": "round", "tip_len": 0.09, "thick": 0.005, "flat": 0.2},
    "tri": {"edge": "double", "length": 0.34, "width": 0.017, "shape": "straight", "taper": 0.2, "tip": "needle", "tip_len": 0.2, "thick": 0.0},
}


def spear_head(ctx, o, a_root, hb, kind_tag="spear"):
    """Builds a spear head from option block `hb` starting at a_root (the collar front).  Returns (tip point, info)."""
    style = hb("style", "leaf")
    base = HEAD_STYLES.get(style if style in HEAD_STYLES else "leaf")
    from .core import Opts
    keys = ("style", "prongs", "side", "rolled", "socket", "socket_len", "cloth", "hook", "fire", "tilt")
    hd = merge(base, {k: v for k, v in hb.d.items() if k not in keys or k == "hook"})
    for k in keys: hb._mark(k)
    bo = Opts(hd, hb.root, hb.path)
    info = {}
    sock = hb("socket_len", 0.085)
    a0 = a_root
    # socket cone
    r = 0.0185; rsock = hb("socket_r", 0.0215)
    ctx.lathe([(r * 1.1, a0 - 0.02), (rsock, a0 + 0.0), (rsock * 1.05, a0 + sock * 0.35), (rsock * 0.8, a0 + sock * 0.8), (rsock * 0.62, a0 + sock)], hb("socket_material", "steel"), seg=16, sx=0.9)
    root = a0 + sock - 0.01
    with ctx.rolled(hb("rolled", 0.0)):
        if style == "tri":
            Lh = bo("length", 0.34); rr = bo("width", 0.017)
            path = [A(root + Lh * t) for t in (0, 0.5, 1)]
            ctx.tube(path, [rr, rr * 0.7, 0.0006], "blade", 3, crisp=True, up=EU, phase=math.pi / 2, cap=(False, False))
            tip = A(root + Lh); info["root"] = root
        else:
            inf = blades.blade_from_options(ctx, bo, root, "blade")
            tip = A(inf["tip"][0], 0, inf["tip"][1]); info = inf
    if style in ("trident",):
        pass
    return tip, info, root


def fire_flames(ctx, root, hb):
    """Flame fins at the base of a head (fire-tip spear)."""
    n = hb("flames", 2); L = hb("flame_length", 0.16); w = hb("flame_width", 0.014)
    for sg in (-1, 1):
        for i in range(n):
            a = root + 0.02 + i * 0.045
            prong(ctx, "blade", (a, sg * 0.012), (a + 0.01, sg * (0.05 + 0.02 * i)), (a + 0.09, sg * (0.055 + 0.02 * i)), (a + L - 0.02 * i, sg * (0.02 + 0.012 * i)), w, 0.0035, sgn=1)


def trident_prongs(ctx, root, hb):
    spread = hb("spread", 0.062); L = hb("prong_length", 0.27); w = hb("prong_width", 0.0105); t = hb("prong_thick", 0.0042)
    for sg in (-1, 1):
        prong(ctx, "blade", (root, sg * 0.01), (root + 0.04, sg * spread * 1.1), (root + 0.10, sg * spread * 1.3), (root + L, sg * spread * 0.95), w, t, 1)
    # crossbar
    ctx.tube([A(root + 0.005, 0, -spread * 0.95), A(root + 0.005, 0, spread * 0.95)], [0.008, 0.008], "steel", 8)


# ------------------------------------------------------------------------------------------------ builders
def head_assembly(ctx, o, sh, kind):
    """Collar + head for spear / ji / guandao etc.  Returns dict with tip, root."""
    L = sh["L"]; col = o.sub("collar"); ck = col("type", "plain"); cm = col("material", "trim")
    cl = 0.0
    if ck != "none":
        if ck == "dragon":
            parts.collar(ctx, A(L), EA, sh["rf"](L), "plain", cm, 1.0, 1.0)
            sz = col("size", 0.13)
            ornaments.dragon_head(ctx, A(L + 0.02), EA, EU, sz, cm, col("jaw_material", "bone"), horns=True, open=col("open", 0.4))
            cl = 0.02 + 0.8 * sz
        else:
            cl = parts.collar(ctx, A(L), EA, sh["rf"](L), ck, cm, 1.0, col("size", 1.0))
    return L + cl


def tail_decor(ctx, o, a, r):
    pass


def build_spear(ctx, kind):
    o = ctx.o
    d = {"length": 1.85 if kind == "spear" else 1.8, "grip_at": 0.58, "reach": 0.62}
    sh = make_shaft(ctx, o, d)
    butt(ctx, o, sh)
    a_head = head_assembly(ctx, o, sh, kind)
    hb = o.sub("head")
    style = hb("style", "leaf")
    side = o.sub("side")
    tip, info, root = spear_head(ctx, o, a_head, hb)
    # head extras
    if style == "trident":
        pass
    if hb.has("prongs") or style == "trident":
        pass
    sk = side("type", "none" if kind == "spear" else "crescent")
    if style == "fire" or hb("fire", False): fire_flames(ctx, root, hb)
    if hb("prongs", None) == "trident" or style == "trident": trident_prongs(ctx, root, hb)
    ji_sides(ctx, o, root, side, sk, kind)
    # ornaments at the collar
    tassel_pennant(ctx, o, sh, a_head)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(a_head)); ctx.socket("butt", A(-sh["grip_at"]))
    ctx.socket("tip", tip)
    tb = info["P"][int(np.argmin(abs(info["k"] - 0.1)))] if "P" in info else (root, 0)
    ctx.tips = (A(tb[0], 0, tb[1]) if "P" in info else A(root), tip)
    ctx.info.update({"reach": sh["reach"], "two_hand": True, "grip_r": sh["rf"](sh["grip_at"])})


def ji_sides(ctx, o, root, side, sk, kind):
    if sk == "none": return
    n = side("count", 2); m = side("material", "blade")
    R = side("radius", 0.11); w = side("width", 0.04); t = side("thick", 0.0048); gap = side("gap", 0.02)
    a_c = root + side("at", 0.01)
    if sk == "crescent":
        sweep = side("sweep", 58); reach = side("reach", 0.058); aoff = side("at_forward", 0.07)
        arc = [90 - sweep, 90 + sweep]
        for sg in (-1, 1)[:n] if n > 1 else (1,):
            moon(ctx, m, (a_c + aoff, reach - R + w * 0.5), R, arc, w, t, sg, side("edge", "outer"))
            ctx.tube([A(a_c + aoff - 0.03, 0, sg * 0.004), A(a_c + aoff, 0, sg * 0.02), A(a_c + aoff, 0, sg * (reach - w * 0.3))], 0.0075, "steel", 8)
    elif sk == "crescent_fwd":    # bull horns: tips point forward
        arc = side("arc", [-70, 110])
        for sg in (-1, 1)[:n] if n > 1 else (1,):
            moon(ctx, m, (a_c + R * 0.55, gap + R * 0.95), R, arc, w, t, sg, side("edge", "outer"))
            ctx.tube([A(a_c, 0, sg * 0.01), A(a_c + 0.02, 0, sg * (gap + R * 0.2))], 0.0065, "steel", 8)
    elif sk == "axe":
        for sg in (-1, 1)[:n] if n > 1 else (1,):
            axe_head(ctx, Opts_of(side.d, side), a_c + 0.0, sg, edge_len=side("length", 0.11), neck=0.028, edge_w=side("edge_width", 0.09), thick=t, mat=m, flare=1.0, shaft_r=0.0, bulge=0.012, horn=0.012, plane_shift=0.03)
    elif sk == "hook":
        for sg in (-1, 1)[:n] if n > 1 else (1,):
            prong(ctx, m, (a_c, sg * 0.012), (a_c + 0.0, sg * (0.05)), (a_c + 0.05, sg * 0.09), (a_c + 0.12, sg * 0.07), w * 0.5, t, 1)
    elif sk == "fork":
        for sg in (-1, 1)[:n] if n > 1 else (1,):
            prong(ctx, m, (a_c, sg * 0.012), (a_c + 0.03, sg * 0.055), (a_c + 0.09, sg * 0.06), (a_c + side("length", 0.2), sg * 0.05), w * 0.45, t, 1)
    else:
        raise ValueError(f"unknown side blade {sk}")


def Opts_of(d, parent):
    from .core import Opts
    return Opts(d, parent.root, parent.path)


def tassel_pennant(ctx, o, sh, a_head):
    ta = o.sub("tassel")
    if ta("type", "none") != "none" or ta.has("length"):
        pos = A(a_head - 0.01, 0, -sh["rf"](sh["L"]) * 1.2)
        parts.tassel_knot(ctx, pos, -EU, ta("material", "tassel"), ta("size", 1.4), mode=ta("mode", "socket"), length=ta("length", 0.3), width=tuple(ta("width", [0.02, 0.1])))
        if getattr(ctx, "static_tassels", False) is False and ta("mode", "socket") == "static": pass
    pn = o.sub("pennant")
    if pn.has("length"):
        L = pn("length", 0.45); w = pn("width", 0.12)
        rows = parts.pennant(ctx, A(a_head - 0.03, 0, -sh["rf"](sh["L"]) * 1.1), -EA, L, w, pn("material", "cloth"), pn("wave", 0.02), taper=pn("taper", 0.9))
        ctx.cloth.append({"kind": "pennant", "bone": "", "pins": [ctx.G(A(a_head - 0.03, 0, -0.02)), ctx.G(A(a_head - 0.03 - L * 0.5, 0, -0.02))], "len": round(w, 3), "width": [round(L, 3), round(L * 0.1, 3)], "material": pn("material", "cloth"), "drag": 0.97, "air": 4.0, "gpu": False})


def axe_head(ctx, h, a_c, sgn, edge_len, neck, edge_w, thick, mat, flare=1.0, shaft_r=0.016, bulge=0.01, horn=0.0, plane_shift=0.0, beard=0.0, hollow=0.0, fp=2.0):
    """Axe blade: a plate that leaves the haft towards sgn * u, widens (along a) and ends in a curved edge.
    edge_w = width of the edge along the haft, neck = width at the haft, bulge = outward curve of the edge centre,
    horn = how far the corners (beard and toe) reach beyond the edge centre, beard = extra reach of the lower (-a) corner."""
    n = 18; k = np.linspace(0, 1, n)
    u0 = shaft_r * 0.7; Lh = edge_len
    P = np.stack([(u0 + Lh * k) * sgn, np.full(n, a_c + plane_shift * 0.0)], 1)       # (u, a)
    wid = (neck + (edge_w - neck) * k ** fp * flare) / 2
    # forward (W+) side keeps toe; backward (W-) side may have a beard
    wt = wid; wb = wid * (1.0 + beard)
    th = thick * (1 - 0.94 * ss(0.12, 1.0, k) ** 0.9) + 0.0002
    st = th * 0.7; sb = th * 0.7
    dt = horn * ss(0.55, 1.0, k) ** 2.0; db = (horn + beard * 0.06) * ss(0.55, 1.0, k) ** 2.0
    bu = bulge * ss(0.6, 1.0, k) ** 2.0 - hollow * ss(0.6, 1.0, k) ** 2.0
    blades.solid(ctx, mat, P, wt, wb, th, st, ("u", "a", "s"), -sgn, 0.5, 0.94, (), "glow", mat, sb=sb, dt=dt, db=db, bulge=bu)


def build_guandao(ctx):
    o = ctx.o
    sh = make_shaft(ctx, o, {"length": 1.6, "grip_at": 0.6, "reach": 0.6, "radius": 0.0165, "taper": 0.10})
    butt(ctx, o, sh)
    a_head = head_assembly(ctx, o, sh, "guandao")
    hb = o.sub("head")
    from .core import Opts
    base = {"edge": "single", "length": 0.68, "width": 0.058, "back": 0.30, "shape": "heavy", "tip": "clip", "tip_len": 0.17, "thick": 0.0068, "curve": 0.06, "curve_at": 0.15,
            "ridge": 0.62, "flat": 0.14, "teeth": {"n": 6, "depth": 0.017, "from": 0.18, "to": 0.88, "shape": "fin"},
            "fullers": [{"from": 0.08, "to": 0.72, "width": 0.12, "depth": 0.55, "at": 0.72}]}
    hd = merge(base, {k: v for k, v in hb.d.items() if k not in ("socket_len", "tail")})
    for k in ("socket_len", "tail"): hb._mark(k)
    sock = hb("socket_len", 0.1); rsock = 0.0235
    ctx.lathe([(0.02, a_head - 0.02), (rsock, a_head), (rsock * 1.1, a_head + sock * 0.4), (rsock * 0.9, a_head + sock * 0.85), (rsock * 0.75, a_head + sock)], hb("socket_material", "steel"), seg=16, sx=0.9)
    root = a_head + sock - 0.015
    bo = Opts(hd, hb.root, hb.path)
    # blade plane: edge down (-u); tooth side up
    info = blades.blade_from_options(ctx, bo, root, "blade")
    tip = A(info["tip"][0], 0, info["tip"][1])
    # tail spike / ring on the back of the blade root
    tl = hb.sub("tail")
    tk = tl("type", "hook")
    if tk != "none":
        m = tl("material", "steel"); top = float(info["wt"][int(np.argmin(abs(info["k"] - 0.1)))])
        if tk == "hook":
            pts = bezier(A(root + 0.03, 0, top * 0.8), A(root - 0.04, 0, top + 0.05), A(root - 0.09, 0, top + 0.07), A(root - 0.10, 0, top + 0.015), 10)
            ctx.tube(pts, [0.011 * (1 - 0.8 * t) + 0.003 for t in np.linspace(0, 1, 10)], m, 8, cap=(False, True))
        elif tk == "ring":
            ctx.ring(A(root - 0.01, 0, top + 0.035), ES, 0.032, 0.006, m, 24, 6)
        elif tk == "spike":
            ctx.lathe([(0.012, 0), (0.008, 0.04), (0.001, 0.11)], m, at=A(root, 0, top * 0.9), axis=EU + EA * -0.35, seg=8)
    tassel_pennant(ctx, o, sh, a_head)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(a_head)); ctx.socket("butt", A(-sh["grip_at"])); ctx.socket("tip", tip)
    tb = info["P"][int(np.argmin(abs(info["k"] - 0.12)))]
    ctx.tips = (A(tb[0], 0, tb[1]), tip)
    ctx.info.update({"reach": sh["reach"], "two_hand": True, "grip_r": sh["rf"](sh["grip_at"])})


def build_axe(ctx):
    o = ctx.o
    d = {"length": 1.0, "grip_at": 0.22, "reach": 0.5, "radius": 0.0165, "taper": 0.05}
    sh = make_shaft(ctx, o, d); butt(ctx, o, sh)
    hb = o.sub("head"); L = sh["L"]
    style = hb("style", "bearded"); two = hb("double", False)
    presets = {
        "bearded": dict(edge_len=0.17, neck=0.03, edge_w=0.2, bulge=0.022, horn=0.03, beard=0.55, thick=0.014),
        "broad": dict(edge_len=0.16, neck=0.04, edge_w=0.2, bulge=0.03, horn=0.008, beard=0.1, thick=0.013),
        "crescent": dict(edge_len=0.17, neck=0.035, edge_w=0.22, bulge=0.0, horn=0.04, beard=0.0, hollow=0.04, thick=0.012),
        "tomahawk": dict(edge_len=0.12, neck=0.032, edge_w=0.1, bulge=0.01, horn=0.006, beard=0.0, thick=0.012),
        "halfmoon": dict(edge_len=0.15, neck=0.03, edge_w=0.22, bulge=0.05, horn=-0.03, beard=0.0, thick=0.012),
        "executioner": dict(edge_len=0.19, neck=0.05, edge_w=0.14, bulge=0.0, horn=0.02, beard=0.0, thick=0.012),
    }
    st = presets[style]
    g = lambda k: hb(k, st[k]) if k in st else None
    kw = {k: hb(k, v) for k, v in st.items()}
    kw["fp"] = hb("flare_power", 2.0)
    kw["shaft_r"] = sh["rf"](L)
    mat = hb("material", "blade")
    ac = L - 0.075 + hb("shift", 0.0)
    ctx.lathe([(0.0165, ac - 0.075), (0.026, ac - 0.06), (0.027, ac + 0.06), (0.0165, ac + 0.075)], hb("socket_material", "steel"), seg=18, sx=0.9)
    sides = (-1, 1) if two else (-1,)
    for sg in sides:
        axe_head(ctx, hb, ac, sg, mat=mat, **kw)
    # back: spike / hammer / hook / none
    bk = hb("back", "none" if two else "spike")
    if not two and bk != "none":
        bm = hb("back_material", "steel")
        if bk == "spike": ctx.lathe([(0.016, 0.0), (0.011, 0.05), (0.0008, 0.17)], bm, at=A(ac, 0, 0.02), axis=EU, seg=8)
        elif bk == "hammer": ctx.lathe([(0.026, 0.0), (0.03, 0.03), (0.028, 0.075)], bm, at=A(ac, 0, 0.018), axis=EU, seg=10)
        elif bk == "hook":
            pts = bezier(A(ac, 0, 0.02), A(ac, 0, 0.1), A(ac + 0.06, 0, 0.12), A(ac + 0.09, 0, 0.07), 10)
            ctx.tube(pts, [0.014 * (1 - t) + 0.002 for t in np.linspace(0, 1, 10)], bm, 8, cap=(False, True))
    a_top = L + hb("top_spike", 0.0) if False else L
    sp = hb("spike", 0.09)
    if sp > 0:
        ctx.lathe([(0.02, L), (0.015, L + 0.02), (0.009, L + sp * 0.5), (0.001, L + sp)], hb("spike_material", "steel"), seg=10)
    tassel_pennant(ctx, o, sh, L)
    out = -1 if not two else -1
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(ac)); ctx.socket("butt", A(-sh["grip_at"])); ctx.socket("tip", A(ac, 0, -(kw["edge_len"] + 0.01)))
    ctx.tips = (A(ac - kw["edge_w"] * 0.4, 0, -kw["edge_len"] * 0.95), A(ac + kw["edge_w"] * 0.4, 0, -kw["edge_len"] * 0.95))
    ctx.info.update({"reach": sh["reach"], "two_hand": True, "grip_r": sh["rf"](sh["grip_at"])})


def build_staff(ctx):
    o = ctx.o
    d = {"length": 1.75, "grip_at": 0.6, "reach": 0.6, "radius": 0.0155, "taper": 0.0}
    sh = make_shaft(ctx, o, d)
    L = sh["L"]; r = sh["rf"](0)
    # ends
    for end, a0, dr in (("bottom", 0.0, -1), ("top", L, 1)):
        e = o.sub(end); kind = e("type", "cap"); m = e("material", "steel"); size = e("size", 1.0)
        rr = sh["rf"](a0)
        if kind == "none": continue
        if kind == "cap":
            ctx.lathe([(rr * 1.25, a0 - dr * 0.05 * size), (rr * 1.32, a0), (rr * 1.25, a0 + dr * 0.04 * size), (rr * 1.05, a0 + dr * 0.075 * size)], m, seg=14)
            ctx.lathe([(rr * 1.25, a0 - dr * 0.05 * size), (rr * 0.8, a0 - dr * 0.075 * size), (0.001, a0 - dr * 0.09 * size)], m, seg=14)
        elif kind == "ball":
            ctx.lathe([(rr * 1.3, a0 + dr * 0.01), (rr * 1.4, a0 - dr * 0.01), (rr * 0.9, a0 - dr * 0.025)], m, seg=14)
            ctx.ball(A(a0 - dr * 0.05 * size), 0.034 * size, m, 14, 9)
        elif kind == "spike":
            ctx.lathe([(rr * 1.35, a0 + dr * 0.04), (rr * 1.4, a0), (rr * 1.0, a0 - dr * 0.03 * size), (rr * 0.6, a0 - dr * 0.08 * size), (0.001, a0 - dr * 0.2 * size)], m, seg=12)
        elif kind == "ferrule":
            for q in (0.0, 0.045):
                parts.band(ctx, (a0 + q) if dr < 0 else (a0 - 0.032 - q), rr, 0.032, m, bulge=1.3)
            ctx.lathe([(rr * 1.0, a0), (rr * 0.5, a0 + dr * 0.04 * size), (0.001, a0 + dr * 0.07 * size)], m, seg=12)
        elif kind == "spade":        # monk spade: flat shovel blade
            sw = e("width", 0.07)
            ctx.lathe([(rr * 1.3, a0 + dr * 0.03), (rr * 1.5, a0), (rr * 1.1, a0 - dr * 0.04)], m, seg=14)
            n = 20; k = np.linspace(0, 1, n); a_dir = -dr
            P = np.stack([a0 + a_dir * (0.03 + 0.24 * size * k), np.zeros(n)], 1)
            wid = sw * (0.28 + 0.72 * np.sin(math.pi * np.minimum(k / 0.75, 1) * 0.5) ** 0.8) * (1 - ss(0.82, 1.0, k) ** 1.5)
            blades.solid(ctx, m, P, wid, wid, 0.0045 * (1 - 0.6 * k) + 0.0006, None, ("a", "u", "s"), 1.0, 0.5, 0.35, (), "glow")
        elif kind == "crescent":     # monk spade crescent + central spike
            R = e("radius", 0.1)
            ctx.lathe([(rr * 1.4, a0), (rr * 1.6, a0 + dr * 0.02), (rr * 1.3, a0 + dr * 0.05)], m, seg=14)
            moon(ctx, m, (a0 + dr * (0.06 + R), 0.0), R, [70, 290], 0.046, 0.006, 1)
            ctx.lathe([(rr * 1.0, a0 + dr * 0.02), (0.012, a0 + dr * 0.08), (0.001, a0 + dr * 0.28 * size)], m, seg=10)
        elif kind == "rings":        # khakkhara: tall finial with loops and jingling rings
            ctx.lathe([(rr * 1.4, a0), (rr * 1.6, a0 + dr * 0.03), (rr * 1.2, a0 + dr * 0.05)], m, seg=14)
            nr = e("loops", 3); R0 = 0.07 * size
            ctx.tube([A(a0 + dr * 0.04, 0, 0), A(a0 + dr * 0.18 * size, 0, 0)], rr * 0.55, m, 8)
            for i in range(nr):
                ang = (i - (nr - 1) / 2) * 0.9
                c = A(a0 + dr * (0.18 + 0.0) * size, 0, 0)
                ctx.ring(c + EU * math.sin(ang) * R0 * 0.0, ES, R0 * 0.42 + 0.0, 0.0065, m, 24, 6) if False else None
            ctx.ring(A(a0 + dr * 0.2 * size, 0, 0), ES, R0, 0.0075, m, 32, 6)
            for sg in (-1, 1):
                ctx.ring(A(a0 + dr * 0.2 * size, 0, sg * R0 * 1.0), ES, R0 * 0.28, 0.0045, m, 16, 5)
            ctx.ring(A(a0 + dr * (0.2 + 0.0) * size, 0, R0 * 1.0 + R0 * 0.0), ES, 0.0, 0.0, m, 4, 3) if False else None
            ctx.lathe([(0.012, a0 + dr * 0.2 * size + R0), (0.02, a0 + dr * (0.2 * size + R0 + 0.02)), (0.001, a0 + dr * (0.2 * size + R0 + 0.12))], m, seg=10)
        elif kind == "dragon":
            parts.collar(ctx, A(a0), EA * dr, rr, "plain", m, 1.0, 1.0)
            ornaments.dragon_head(ctx, A(a0 + dr * 0.02), EA * dr, EU, 0.12 * size, m, e("jaw_material", "bone"))
        elif kind == "lotus":
            parts.collar(ctx, A(a0), EA * dr, rr, "lotus", m, 1.0, 1.0)
            ornaments.lotus_bud(ctx, A(a0 + dr * 0.092), EA * dr, 0.032 * size, e("bud_material", "jade"))
        elif kind == "hook":          # shepherd's crook
            pts = bezier(A(a0), A(a0 + dr * 0.1, 0, 0), A(a0 + dr * 0.2, 0, 0.08), A(a0 + dr * 0.1, 0, 0.14), 14)
            ctx.tube(pts, [rr * (1 - 0.3 * t) for t in np.linspace(0, 1, 14)], e("shaft_material", "wood"), 10, cap=(False, True))
        elif kind == "gourd":
            ctx.lathe([(rr * 1.3, a0 - dr * 0.01), (rr * 1.5, a0), (rr * 1.0, a0 + dr * 0.01)], m, seg=14)
            ctx.ball(A(a0 + dr * 0.034 * size), 0.026 * size, e("gourd_material", "lacquer"), 12, 8)
            ctx.ball(A(a0 + dr * 0.092 * size), 0.036 * size, e("gourd_material", "lacquer"), 12, 8)
            ctx.tube([A(a0 + dr * 0.12 * size), A(a0 + dr * 0.16 * size, 0, 0.012)], 0.004, m, 5)
            ctx.ring(A(a0 + dr * 0.066 * size), EA, 0.021 * size, 0.0035, m, 16, 5)
        else:
            raise ValueError(f"unknown staff end {kind}")
    tassel_pennant(ctx, o, sh, L)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(L)); ctx.socket("butt", A(0 - sh["grip_at"]))
    ctx.tips = (A(L - 0.28), A(L + 0.0 if o.sub("top")("type", "cap") != "spade" else L))
    ctx.sockets["tip"] = ctx.G(A(L))
    ctx.tips = (A(0.35), A(L - 0.02))
    ctx.info.update({"reach": sh["reach"], "two_hand": True, "grip_r": sh["rf"](sh["grip_at"])})


def flag_height(shape, t, fh, notch, mode):
    """Hanging height of the cloth at across-position t (0..1); in `flag` mode t runs away from the pole."""
    if mode == "hang":
        c = abs(2 * t - 1)
        if shape == "swallow": return fh * (1 - notch * (1 - c))
        if shape == "pennon": return fh * (0.12 + 0.88 * c) if False else fh * (1 - 0.8 * (1 - c))
        if shape == "scallop": return fh * (1 - 0.10 * (1 - abs(math.sin(math.pi * t * 3))))
        if shape == "triple": return fh * (0.74 + 0.26 * abs(math.sin(math.pi * t * 1.5)) ** 0.6) if False else fh * (1 - 0.3 * (1 - abs(math.cos(math.pi * t * 3))) ** 1.0)
        return fh
    if shape == "pennon": return fh * (1 - 0.88 * t)
    if shape == "swallow": return fh * (1 - notch * ss(0.62, 1.0, t) * 0.0) * (1 - 0.0) if False else fh * (1 - 0.25 * t) - 0.0
    return fh


def build_banner(ctx):
    o = ctx.o
    d = {"length": 2.1, "grip_at": 0.6, "reach": 0.62, "radius": 0.016, "taper": 0.1}
    sh = make_shaft(ctx, o, d); butt(ctx, o, sh)
    L = sh["L"]; hb = o.sub("head"); fl = o.sub("flag")
    a_head = head_assembly(ctx, o, sh, "banner")
    if hb("style", "leaf") != "none":
        tip, info, root = spear_head(ctx, o, a_head, hb)
    else:
        tip = A(a_head)
    fw = fl("width", 0.5); fh = fl("height", 0.75); mode = fl("mode", "hang"); shape = fl("shape", "swallow"); notch = fl("notch", 0.28)
    cm = fl("material", "cloth"); tm = fl("trim_material", "cloth_trim"); bw = fl("border", 0.035); wave = fl("wave", 0.012)
    top = L - fl("drop", 0.14); u0 = sh["rf"](L) * 1.5 if mode == "hang" else 0.0
    nx, ny = 20, 12
    def pos(t, v, lift=0.0):
        hgt = flag_height(shape, t, fh, notch, mode)
        w_ = math.sin(v * 5.0 + t * 3.0) * wave * (0.3 + v)
        if mode == "hang": return A(top - 0.02 - v * hgt, (t - 0.5) * fw, u0 + w_ + lift)
        return A(top - v * hgt, sh["rf"](L) + t * fw, w_ * (0.4 + t) + lift)
    def surf(t0, t1, v0, v1, mat, lift, n1=nx, n2=ny):
        rows = [[pos(t0 + (t1 - t0) * i / n1, v0 + (v1 - v0) * j / n2, lift) for i in range(n1 + 1)] for j in range(n2 + 1)]
        ctx.grid(rows, mat, None)
    surf(0, 1, 0, 1, cm, 0.0)
    if bw > 0:
        bt = bw / fw; bv = bw / fh
        surf(0, bt, 0, 1, tm, 0.0012, 2, ny); surf(1 - bt, 1, 0, 1, tm, 0.0012, 2, ny)
        surf(0, 1, 0, bv, tm, 0.0012, nx, 2)
        if shape in ("rect", "scallop"): surf(0, 1, 1 - bv, 1, tm, 0.0012, nx, 2)
    em = fl("emblem", "disc"); es = fl("emblem_size", fw * 0.2); em_m = fl("emblem_material", tm)
    ec = pos(0.5 if mode == "hang" else 0.4, 0.36, 0.002)
    if em == "disc":
        ctx.lathe([(0.001, 0.0), (es, 0.0), (es * 1.02, 0.002), (es * 0.8, 0.003)], em_m, at=ec, axis=EU, xd=EA, seg=24)
    elif em == "ring":
        ctx.lathe([(es * 0.62, 0.0), (es, 0.0), (es * 1.0, 0.002), (es * 0.62, 0.002)], em_m, at=ec, axis=EU, xd=EA, seg=24)
        ctx.lathe([(0.001, 0.0), (es * 0.28, 0.0), (es * 0.28, 0.002)], em_m, at=ec, axis=EU, xd=EA, seg=16)
    elif em == "diamond":
        ctx.grid([[ec + EA * es * 1.3, ec + ES * es, ec - EA * es * 1.3, ec - ES * es, ec + EA * es * 1.3]] * 2 and [[ec, ec, ec, ec, ec], [ec + EA * es * 1.3, ec + ES * es, ec - EA * es * 1.3, ec - ES * es, ec + EA * es * 1.3]], em_m, ("dir", EU))
    elif em == "stripes":
        for k in (-1, 0, 1):
            surf(0.15, 0.85, 0.30 + 0.12 * (k + 1), 0.34 + 0.12 * (k + 1), em_m, 0.0012, 6, 1)
    # crossbar (hang mode) or nothing (flag mode)
    if mode == "hang":
        ctx.tube([A(top, -fw * 0.55, u0), A(top, fw * 0.55, u0)], 0.0065, fl("bar_material", "steel"), 8, cap=(True, True))
        ctx.tube([A(top, 0, 0), A(top, 0, u0)], 0.007, fl("bar_material", "steel"), 8)
        for sg in (-1, 1): ctx.ball(A(top, sg * fw * 0.55, u0), 0.011, "trim", 8, 6)
    ctx.cloth.append({"kind": "banner", "bone": "", "pins": [ctx.G(pos(t, 0.0)) for t in (0.0, 0.5, 1.0)], "len": round(fh, 3), "width": [round(fw, 3), round(fw * 0.8, 3)], "material": cm, "drag": 0.97, "air": 4.0, "gpu": False})
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(a_head)); ctx.socket("butt", A(-sh["grip_at"])); ctx.socket("tip", tip)
    ctx.tips = (A(L - 0.3), tip)
    ctx.info.update({"reach": sh["reach"], "two_hand": True, "grip_r": sh["rf"](sh["grip_at"])})


TYPES = {
    "spear": lambda c: build_spear(c, "spear"),
    "ji": lambda c: build_spear(c, "ji"),
    "guandao": build_guandao,
    "axe": build_axe,
    "staff": build_staff,
    "banner": build_banner,
}

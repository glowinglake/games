"""Reusable weapon parts in the weapon frame: grips and wraps, guards, pommels, collars, bands, scrolls, tassel knots."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, curve, smooth, perp, bezier, arc_pts, rot_about
from . import ornaments


def clamp_grip(r):
    return float(min(max(r, 0.012), 0.018))


# ------------------------------------------------------------------------------------------------ grips and wraps
def shaft_radius(shape, t, r):
    if shape == "swell": return r * (1 + 0.14 * math.sin(math.pi * t))
    if shape == "taper": return r * (1.12 - 0.24 * t)
    if shape == "flare": return r * (0.92 + 0.22 * t ** 2.2)
    if shape == "hourglass": return r * (1 + 0.10 * math.cos(math.pi * 2 * t) ** 2 - 0.06)
    return r


def spiral_wrap(ctx, a0, a1, r, pitch, h, mat, seg=12, per=5, sx=1.0, inv=False):
    """Helical cord wound around the axis: ridge profile on a surface of revolution (one grid)."""
    nrow = max(int((a1 - a0) / pitch * per), 2)
    qs = np.linspace(0, 2 * math.pi, seg + 1); rows = []
    for i in range(nrow + 1):
        a = a0 + (a1 - a0) * i / nrow
        row = []
        for q in qs:
            ph = (q / (2 * math.pi) * (-1 if inv else 1) - a / pitch) % 1.0
            x = abs(ph - 0.5) * 2                      # 0 at the ridge centre, 1 in the gap
            bump = max(0.0, 1 - x / 0.8) ** 0.7
            e = a - a0; fade = min(1.0, e / 0.006, (a1 - a) / 0.006)
            rr = r + h * bump * max(fade, 0.0)
            row.append(A(a, math.cos(q) * rr * sx, math.sin(q) * rr))
        rows.append(row)
    ctx.grid(rows, mat, "row")


def grip(ctx, g, a0, a1, body="lacquer", sx=0.85, palm_zone=True):
    """Handle between a0 (rear) and a1 (front), options g (`grip` block).  Returns the radius used."""
    r = clamp_grip(g("radius", 0.0145))
    shape = g("shape", "straight"); wrap = g("wrap", "rings"); L = a1 - a0
    bmat = g("material", body); wmat = g("wrap_material", "wrap")
    inset = g("wrap_inset", 0.012)
    ts = np.linspace(0, 1, 14)
    prof = [(shaft_radius(shape, t, r), a0 + L * t) for t in ts]
    prof = [(prof[0][0] * 0.55, a0)] + prof[1:-1] + [(prof[-1][0] * 0.55, a1)] if False else prof
    ctx.lathe(prof, bmat, at=EA * 0, axis=EA, xd=ES, seg=16, sx=sx)
    if wrap in ("rings", "ribs"):
        pitch = g("pitch", 0.0125); h = g("depth", 0.0013)
        aa = a0 + inset; bb = a1 - inset; n = max(int((bb - aa) / pitch), 1); pr = []
        for i in range(n):
            p0 = aa + (bb - aa) * i / n; p1 = aa + (bb - aa) * (i + 1) / n; t = (p0 + p1) / 2 - a0
            rr = shaft_radius(shape, t / L, r) * 0.995
            pr += [(rr, p0), (rr + h, (p0 + p1) / 2), (rr, p1)]
        ctx.lathe(pr, wmat, seg=14, sx=sx)
    elif wrap == "spiral":
        spiral_wrap(ctx, a0 + inset, a1 - inset, r * 0.995, g("pitch", 0.014), g("depth", 0.0016), wmat, 12, 5, sx, g("reverse", False))
    elif wrap == "bands":
        nb = g("bands", 5); bw = g("band_width", 0.018); aa = a0 + inset; bb = a1 - inset
        gap = (bb - aa - nb * bw) / max(nb - 1, 1)
        for i in range(nb):
            p0 = aa + i * (bw + gap); rr = shaft_radius(shape, (p0 + bw / 2 - a0) / L, r)
            ctx.lathe([(rr * 0.99, p0), (rr * 1.07, p0 + bw * 0.12), (rr * 1.08, p0 + bw * 0.5), (rr * 1.07, p0 + bw * 0.88), (rr * 0.99, p0 + bw)], wmat, seg=14, sx=sx)
    if g("ends", "trim") != "none":
        em = g("end_material", "trim"); w = g("end_width", 0.007)
        for a, d in ((a0, 1), (a1, -1)):
            rr = shaft_radius(shape, 0.0 if d == 1 else 1.0, r) * 1.16
            ctx.lathe([(rr * 0.9, a), (rr, a + d * w * 0.25), (rr, a + d * w * 0.8), (rr * 0.88, a + d * w)], em, seg=16, sx=sx)
    ctx.grip_zone(a0, a1, r)
    return r


# ------------------------------------------------------------------------------------------------ guards
def boss(ctx, a, r, mat, kind="lens", sx=1.0):
    if kind == "none": return
    if kind == "ball": ctx.ball(A(a), r, mat, 12, 8, (1.0, sx, 1.0)); return
    prof = [(0.001, a - r * 0.6), (r * 0.8, a - r * 0.45), (r, a - r * 0.1), (r * 0.9, a + r * 0.35), (r * 0.5, a + r * 0.7), (0.001, a + r * 0.85)]
    ctx.lathe(prof, mat, seg=18, sx=sx)


def guard(ctx, g, a_rear, bw, bt):
    """Guard between blade and grip.  a_rear = a of its rear face, bw / bt = blade root half width / half thickness.
    Returns the a coordinate where the blade emerges (front face)."""
    kind = g("type", "wings")
    if kind == "none": return a_rear
    m = g("material", "trim"); span = g("span", 0.13) / 2; depth = g("depth", 0.014); th = g("thick", 0.0085)
    bossk = g("boss", "lens"); bossr = g("boss_size", 0.022)
    curl = g("curve", 0.026)                       # ends sweep forward (+) or back (-)
    af = a_rear + depth
    if kind in ("wings", "bar", "cross"):
        n = 21; path = []; rad = []
        for k in np.linspace(-1, 1, n):
            tpr = 1 - abs(k) ** 3 * (0.55 if kind == "wings" else 0.25)
            path.append(A(a_rear + depth * 0.5 + curl * abs(k) ** 2.2 * (1 if kind != "cross" else 0.2), 0, k * span)); rad.append(max(tpr, 0.3))
        rr = [depth * 0.5 * q for q in rad]
        ctx.tube(path, rr, m, 10, flat=(1.0, th / max(depth * 0.5, 1e-4)), up=ES, cap=(True, True))
        endk = g("ends", "ball" if kind == "cross" else "none")
        for sgn in (-1, 1):
            e = path[0] if sgn < 0 else path[-1]
            if endk == "ball": ctx.ball(e, depth * 0.62, m, 10, 6)
            elif endk == "lotus": ornaments.lotus_bud(ctx, e, EU * sgn, depth * 0.7, m)
            elif endk == "spike": ctx.lathe([(depth * 0.5, 0), (depth * 0.3, depth * 0.8), (0.0008, depth * 2.6)], m, at=e, axis=EU * sgn, seg=8)
            elif endk == "dragon": ornaments.dragon_head(ctx, e, EA, EU * sgn, depth * 2.2, m, "bone")
        boss(ctx, a_rear + depth * 0.5, bossr, m, bossk, 0.75)
        af = a_rear + depth + curl * 0.2 * (kind == "cross")
    elif kind in ("disc", "tsuba"):
        R = g("radius", 0.048); lobes = g("lobes", 0); sy = g("squash", 1.0)
        pr = [(0.001, a_rear), (R * 0.95, a_rear + 0.0004), (R, a_rear + depth * 0.25), (R, a_rear + depth * 0.75), (R * 0.95, a_rear + depth), (R * 0.45, a_rear + depth * 1.05), (0.001, a_rear + depth * 1.05)]
        ctx.lathe(pr, m, seg=max(36, lobes * 6), sy=1.0, sx=sy, lobes=(lobes, g("lobe_depth", 0.14), "soft") if lobes else None, xd=EU)
        if g("rim", True):
            ctx.ring(A(a_rear + depth * 0.5), EA, R * 0.985, depth * 0.45, m, 36, 5, flat=(1, 1))
        boss(ctx, a_rear + depth, bossr * 0.8, m, bossk, 0.8)
        af = a_rear + depth * 1.05
    elif kind == "cloud":
        ornaments.cloud_guard(ctx, a_rear, span, depth, th, m, g("turns", 1.1), bossk, bossr)
        af = a_rear + depth
    elif kind == "dragon":
        n = 15; path = []
        for k in np.linspace(-1, 1, n): path.append(A(a_rear + depth * 0.5 + curl * 0.5 * abs(k) ** 2.0, 0, k * span * 0.86))
        ctx.tube(path, [depth * 0.45 * (1 - 0.4 * abs(k)) for k in np.linspace(-1, 1, n)], m, 8, flat=(1, th / (depth * 0.45)), up=ES, cap=(True, True))
        for sgn in (-1, 1):
            e = path[0] if sgn < 0 else path[-1]
            ornaments.dragon_head(ctx, e + EU * sgn * span * 0.05, EA + EU * (-sgn) * 0.25, EU * sgn * 0.3 + ES * 0.0, span * 0.62, m, g("jaw_material", "bone"), horns=True)
        boss(ctx, a_rear + depth * 0.5, bossr, m, bossk, 0.75)
        af = a_rear + depth
    elif kind == "lotus":
        n = g("petals", 8); R = g("radius", 0.05)
        pr = [(bw * 1.15, a_rear), (R * 0.45, a_rear + depth * 0.4), (R * 0.82, a_rear + depth * 0.9), (R, a_rear + depth * 1.8), (R * 0.93, a_rear + depth * 3.0), (R * 0.55, a_rear + depth * 3.6), (bw * 1.2, a_rear + depth * 3.4)]
        ctx.lathe(pr, m, seg=n * 4, lobes=(n, 0.16), xd=EU, orient="row")
        ctx.lathe([(R * 0.3, a_rear + depth * 0.2), (R * 0.62, a_rear + depth * 1.2), (R * 0.58, a_rear + depth * 2.3), (R * 0.3, a_rear + depth * 2.8)], m, seg=n * 2, lobes=(n, 0.12))
        af = a_rear + depth * 3.4
    elif kind == "crescent":
        R = g("radius", 0.075); sweep = math.radians(g("sweep", 68)); ac = a_rear + depth * 0.5 + R * 0.55
        pts = [A(ac - R * math.cos(t) * 1.0 + 0.0, 0, R * math.sin(t)) for t in np.linspace(-sweep, sweep, 25)]
        rad = [depth * 0.5 * (0.35 + 0.65 * math.cos(t / sweep * math.pi / 2)) for t in np.linspace(-sweep, sweep, 25)]
        ctx.tube(pts, rad, m, 10, flat=(1, th / (depth * 0.5)), up=ES, cap=(True, True))
        boss(ctx, a_rear + depth * 0.5, bossr, m, bossk, 0.75)
        af = a_rear + depth
    elif kind == "ring":
        R = g("radius", 0.042); ctx.ring(A(a_rear + depth * 0.5), ES, R, depth * 0.42, m, 32, 8, flat=(1, 0.85))
        ctx.tube([A(a_rear, 0, -R * 0.9), A(a_rear, 0, R * 0.9)], depth * 0.35, m, 8, cap=(True, True), flat=(1, 0.8))
        boss(ctx, a_rear + depth * 0.5, bossr, m, bossk, 0.75)
        af = a_rear + depth
    elif kind == "leaf":
        for sgn in (-1, 1):
            out = [(0, 0), (0.010, 0.020), (0.040, 0.036), (0.085, 0.030), (0.120, 0.008), (0.14, 0.0)]
            ol = [(a_rear + o[0] * (1 + curl * 4), sgn * (bw + o[1] / 0.036 * max(span - bw, 0.01))) for o in out]
            ol = ol + [(a_rear + 0.01, sgn * bw)]
            ctx.plate([(p[0], p[1]) for p in ol], ("a", "u", "s"), m, th * 0.5, 0.5, rim=0.35)
        boss(ctx, a_rear + depth * 0.5, bossr, m, bossk, 0.75)
        af = a_rear + depth
    else:
        raise ValueError(f"unknown guard type {kind}")
    return af


# ------------------------------------------------------------------------------------------------ pommels
def pommel(ctx, g, a_rear, r_grip):
    """Pommel whose front face sits at a_rear (it extends backwards, to -a).  Returns the rear-most a."""
    kind = g("type", "disc")
    if kind == "none": return a_rear
    m = g("material", "trim"); s = g("size", 0.026)
    if kind == "disc":
        ctx.lathe([(r_grip * 1.0, a_rear), (s * 1.0, a_rear - s * 0.12), (s * 1.05, a_rear - s * 0.4), (s * 0.9, a_rear - s * 0.7), (s * 0.45, a_rear - s * 0.85), (0.001, a_rear - s * 0.9)], m, seg=22, sx=0.8)
        return a_rear - s * 0.9
    if kind == "ball":
        ctx.lathe([(r_grip * 0.9, a_rear), (s * 0.75, a_rear - s * 0.2)], m, seg=18, sx=0.9)
        ctx.ball(A(a_rear - s * 0.95), s * 0.95, m, 16, 10, (1, 0.9, 1)); return a_rear - s * 1.9
    if kind == "ring":
        R = g("ring_radius", s * 1.5); ctx.lathe([(r_grip, a_rear), (s * 0.6, a_rear - s * 0.4), (s * 0.4, a_rear - s * 0.9)], m, seg=14, sx=0.8)
        ctx.ring(A(a_rear - s * 0.7 - R), ES, R, s * 0.22, m, 30, 8); return a_rear - s * 0.7 - 2 * R - s * 0.2
    if kind == "lotus":
        ornaments.lotus_bud(ctx, A(a_rear), -EA, s * 1.15, m); return a_rear - s * 2.2
    if kind == "dragon":
        ornaments.dragon_head(ctx, A(a_rear - s * 0.3), -EA, EU, s * 3.0, m, g("jaw_material", "bone"), horns=True); return a_rear - s * 3.2
    if kind == "cap":
        ctx.lathe([(r_grip * 1.05, a_rear), (s, a_rear - s * 0.2), (s * 0.95, a_rear - s * 0.55), (s * 0.55, a_rear - s * 0.95), (s * 0.12, a_rear - s * 1.15), (0.001, a_rear - s * 1.2)], m, seg=20, sx=0.85)
        return a_rear - s * 1.2
    if kind == "pear":
        ctx.lathe([(r_grip, a_rear), (s * 0.6, a_rear - s * 0.4), (s * 1.0, a_rear - s * 1.1), (s * 0.85, a_rear - s * 1.8), (s * 0.35, a_rear - s * 2.2), (0.001, a_rear - s * 2.3)], m, seg=20, sx=0.9)
        return a_rear - s * 2.3
    if kind == "spike":
        ctx.lathe([(s * 0.9, a_rear), (s * 0.7, a_rear - s * 0.4), (s * 0.36, a_rear - s * 0.6), (s * 0.3, a_rear - s * 2.0), (0.001, a_rear - s * 4.0)], m, seg=12, sx=0.9)
        return a_rear - s * 4.0
    if kind == "knob":
        ctx.lathe([(r_grip, a_rear), (s * 0.5, a_rear - s * 0.3), (s * 0.38, a_rear - s * 0.5)], m, seg=14, sx=0.85)
        ctx.ball(A(a_rear - s * 0.95), s * 0.55, m, 12, 8, (1, 1, 1)); return a_rear - s * 1.5
    if kind == "gem":
        ctx.lathe([(r_grip * 1.05, a_rear), (s * 0.85, a_rear - s * 0.2), (s * 0.7, a_rear - s * 0.5)], m, seg=18, sx=0.9)
        ctx.ball(A(a_rear - s * 0.95), s * 0.62, g("gem_material", "gem"), 12, 8, (1.15, 1, 1)); return a_rear - s * 1.6
    if kind == "pagoda":
        a = a_rear
        for i, rr in enumerate([1.0, 0.85, 0.7]):
            ctx.lathe([(s * rr * 0.5, a), (s * rr * 1.1, a - s * 0.14), (s * rr, a - s * 0.3), (s * rr * 0.6, a - s * 0.42)], m, seg=16, sx=0.9); a -= s * 0.46
        ctx.lathe([(s * 0.3, a), (s * 0.12, a - s * 0.5), (0.001, a - s * 0.8)], m, seg=10); return a - s * 0.8
    if kind == "coin":
        ctx.lathe([(r_grip, a_rear), (s * 0.4, a_rear - s * 0.3)], m, seg=12)
        ctx.ring(A(a_rear - s * 1.15), ES, s * 0.85, s * 0.14, m, 28, 6); ctx.ring(A(a_rear - s * 1.15), ES, s * 0.36, s * 0.1, m, 16, 5)
        ctx.tube([A(a_rear - s * 0.7, 0, 0), A(a_rear - s * 1.15, 0, s * 0.4)], s * 0.12, m, 6)
        return a_rear - s * 2.1
    raise ValueError(f"unknown pommel type {kind}")


# ------------------------------------------------------------------------------------------------ collars, bands
def collar(ctx, at, axis, r, kind, mat, sx=1.0, size=1.0):
    """Metal sleeve / collar around a shaft: returns the length along `axis`."""
    axis = unit(axis); m = mat; s = size
    if kind == "plain":
        pr = [(r * 1.05, 0), (r * 1.35, 0.006 * s), (r * 1.35, 0.026 * s), (r * 1.1, 0.032 * s)]
        ctx.lathe(pr, m, at=at, axis=axis, seg=20, sx=sx); return 0.032 * s
    if kind == "rings":
        a = 0.0
        for i in range(3):
            ctx.lathe([(r * 1.05, a), (r * 1.32, a + 0.004 * s), (r * 1.32, a + 0.012 * s), (r * 1.05, a + 0.016 * s)], m, at=at, axis=axis, seg=20, sx=sx); a += 0.022 * s
        return a
    if kind == "bell":
        pr = [(r * 1.05, 0), (r * 1.4, 0.008 * s), (r * 1.2, 0.02 * s), (r * 1.7, 0.045 * s), (r * 2.1, 0.07 * s), (r * 1.9, 0.078 * s), (r * 1.2, 0.07 * s)]
        ctx.lathe(pr, m, at=at, axis=axis, seg=22, sx=sx); return 0.078 * s
    if kind == "lotus":
        pr = [(r * 1.05, 0), (r * 1.4, 0.008 * s), (r * 2.0, 0.026 * s), (r * 2.5, 0.05 * s), (r * 2.2, 0.075 * s), (r * 1.3, 0.085 * s), (r * 1.15, 0.092 * s)]
        ctx.lathe(pr, m, at=at, axis=axis, seg=32, sx=sx, lobes=(8, 0.15)); return 0.092 * s
    if kind == "flange":
        pr = [(r * 1.05, 0), (r * 1.3, 0.006 * s), (r * 2.6, 0.012 * s), (r * 2.7, 0.020 * s), (r * 1.4, 0.028 * s), (r * 1.2, 0.034 * s)]
        ctx.lathe(pr, m, at=at, axis=axis, seg=48, sx=sx, lobes=(6, 0.18, "soft")); return 0.034 * s
    if kind == "pagoda":
        a = 0.0
        for rr in (1.0, 0.8):
            ctx.lathe([(r * 1.1, a), (r * 2.4 * rr, a + 0.008 * s), (r * 2.6 * rr, a + 0.016 * s), (r * 1.4, a + 0.026 * s)], m, at=at, axis=axis, seg=24, sx=sx); a += 0.03 * s
        return a
    raise ValueError(f"unknown collar {kind}")


def band(ctx, a, r, w, mat, axis=EA, at=(0, 0, 0), sx=1.0, bulge=1.12):
    at = np.asarray(at, float)
    ctx.lathe([(r * 1.0, a), (r * bulge, a + w * 0.18), (r * bulge * 1.01, a + w * 0.5), (r * bulge, a + w * 0.82), (r * 1.0, a + w)], mat, at=at, axis=axis, seg=16, sx=sx)


def tassel_knot(ctx, p, d, mat="tassel", size=1.0, cord="wrap", mode="socket", length=0.22, width=(0.012, 0.05), n=1):
    """Cord loop, knot and head cap at p, hanging along d, plus the cloth attachment.  mode 'static' adds hanging strands to the mesh."""
    p = np.asarray(p, float); d = unit(d); s = size
    ctx.lathe([(0.0035 * s, 0.0), (0.0075 * s, 0.006 * s), (0.0095 * s, 0.014 * s), (0.0075 * s, 0.022 * s), (0.004 * s, 0.027 * s)], mat, at=p, axis=d, seg=10)
    ctx.ball(p + d * 0.036 * s, 0.0105 * s, mat, 10, 6)
    ctx.lathe([(0.0035 * s, 0.045 * s), (0.0105 * s, 0.049 * s), (0.0125 * s, 0.058 * s), (0.008 * s, 0.063 * s)], mat, at=p, axis=d, seg=10)
    base = p + d * 0.06 * s
    ctx.tassel(base, length, width, mat, n)
    if mode == "static":
        for i in range(9):
            q = 2 * math.pi * i / 9; o = perp(d, ES) * math.cos(q) + np.cross(d, perp(d, ES)) * math.sin(q)
            L = length * (0.9 + 0.1 * ctx.rng.random())
            path = [base + o * 0.004 * s, base + o * 0.010 * s + d * L * 0.45 + o * 0.002, base + o * (0.016 + width[1] * 0.35) * s + d * L]
            ctx.tube(path, [0.004 * s, 0.0045 * s, 0.0015 * s], mat, 5)


def pennant(ctx, p, along, length, width, mat="cloth", wave=0.02, trim="cloth_trim", taper=0.15, swallow=0.0, notch=False, trimw=0.008, droop=0.0):
    """Hanging / streaming cloth: a cloth strip from p along `along`, hanging towards -u, with optional border."""
    p = np.asarray(p, float); along = unit(along); sd = unit(np.cross(along, EU)) if abs(along[2]) < 0.95 else ES
    dn = unit(np.cross(sd, along)) * -1 if False else -EU
    nx, ny = 12, 5; rows = []
    for i in range(nx + 1):
        t = i / nx; w = width * (1 - taper * t) * (1.0 if not swallow else 1.0)
        row = []
        for j in range(ny + 1):
            v = j / ny
            wv = math.sin(t * 7.0) * wave * t
            tail = 0.0
            if swallow and t > 1 - swallow: tail = (1 - abs(2 * v - 1)) * 0.0
            sag = droop * t * t
            row.append(p + along * length * t + dn * w * v * (1 - 0.0) + ES * wv * (1 + 0.5 * math.sin(v * 3)) + dn * (-sag))
        rows.append(row)
    ctx.grid(rows, mat, None)
    return rows

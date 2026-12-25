"""Belts and sashes (art, 2026-12-23): flat woven bands instead of fat tubes.  Not a slot module: it registers no style.

    woven_belt(c, o, M, kind, z, h, buckle, off, w)     kind: leather | plate | jade | sash | rope      (called by torso_kit.belt)

Options read from the torso option dict `o`:
    belt        colour of the band (hex or palette key)     belt_pattern  stripe | chevron | cloud | keyfret | coin | plain  (sash; default by hero id)
    belt_type   leather | sash | plate | jade | rope        buckle        round | plain | beast | tiger | lion | dragon | ox | none
    belt_plaques  number of gilt plaques on a leather belt (default 5 each side), 0 = none      belt_knot  false = no knot on a sash
Leather: black or dark brown leather with gilt edge lines, plaques and a framed buckle.  Sash: woven silk (ribbon / brocade texture sets) with a
folded front knot and two short tails.  Bands are flat (1 cm relief), 5 to 7 cm high, so they never read as tubes.
"""
import math
import zlib
import numpy as np
from mathutils import Vector as V
from ..core import hexc

PI = math.pi
SASH_TEX = {"stripe": "ribbon_stripe", "chevron": "ribbon_chevron", "cloud": "ribbon_cloud", "keyfret": "brocade_keyfret", "coin": "brocade_coin", "plain": "satin"}


def _tint(c, o, default, k=1.0):
    col = c.color(o.get("belt"), default)
    return hexc(col, k)


def _frame(n):
    n = V(n).normalized(); u = V((0, 0, 1)); u = (u - n * u.dot(n)); u = u.normalized() if u.length > 1e-4 else V((1, 0, 0)); s = u.cross(n)
    return n, u, s          # normal, up, side


def _plaque(c, b, ctr, n, bw, trim, a=.016, bh=.016, relief=.006):
    """Rectangular gilt plaque with a raised centre and a rim, on the belt at ctr facing n."""
    n, u, s = _frame(n)
    rows = [[ctr + s * x + u * y + n * (.003 + relief * max(0.0, 1 - (x / a) ** 2) * max(0.0, 1 - (y / bh) ** 2)) for x in np.linspace(-a, a, 7)] for y in np.linspace(-bh, bh, 7)]
    b.grid(rows[::-1], b.metric(rows), bw, trim, ref=ctr - n * .02)
    b.tube([ctr + s * x + u * y + n * .0035 for x, y in ((-a, -bh), (a, -bh), (a, bh), (-a, bh))], .0016, trim, bw, 5, (1, .6), True)


def _buckle(c, b, kind, cc, n, bw, M, wide):
    n, u, s = _frame(n)
    t = M["trim"]
    if kind in (None, "none", False):
        return
    if kind == "round":
        R = .036 if wide else .033
        b.lathe([(R + .004, -.003), (R + .004, .004), (R - .002, .007), (R - .004, .004), (R * .62, .006), (R * .55, .011), (R * .28, .015), (.0006, .017)], cc, n, u, t, bw, 32)
        for q in range(8):
            a = q / 8 * 2 * PI
            b.lathe([(.0045, 0), (.004, .003), (.0004, .0045)], cc + n * .007 + (u * math.cos(a) + s * math.sin(a)) * R * .80, n, u, t, bw, 8)
    elif kind == "plain":
        a, bh = .048, .030
        rows = [[cc + s * x + u * y + n * (.005 + .007 * max(0.0, 1 - (x / a) ** 2) * max(0.0, 1 - (y / bh) ** 2)) for x in np.linspace(-a, a, 11)] for y in np.linspace(-bh, bh, 7)]
        b.grid(rows[::-1], b.metric(rows), bw, t, ref=cc - n * .02)
        for k, rr in ((0, .0030), (1, .0022)):
            ia, ib = a - k * .012, bh - k * .009
            b.tube([cc + s * x + u * y + n * (.006 + k * .003) for x, y in ((-ia, -ib), (ia, -ib), (ia, ib), (-ia, ib))], rr, t, bw, 5, (1, .6), True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.lathe([(.0045, 0), (.004, .003), (.0004, .005)], cc + s * sx * (a - .007) + u * sy * (bh - .007) + n * .009, n, u, t, bw, 8)
    else:                       # beast bosses are made by torso_kit.boss in the caller
        return "boss"


def _band(c, b, bw, mat, z, h, off, ths, bevel=.007, fold=0.0, ph=0.0, uvu=1.0, uvv=1.0):
    onp = lambda zz, tt, oo: c.torso_point(zz, tt, oo)
    Zf = c.Z
    prof = [(z, off - bevel), (z + .003, off - bevel * .35), (z + .008, off), (z + h - .008, off), (z + h - .003, off - bevel * .35), (z + h, off - bevel)]
    rows = []
    for a, d in prof:
        row = []
        for t in ths:
            f = fold * math.sin(7 * t + ph + a * 30) * (1 if 0 < (a - z) < h else 0)
            row.append(onp(Zf(a), t, d + f))
        rows.append(row)
    b.grid(rows, [[((t + PI) * .15 * uvu, Zf(a) * uvv) for t, a in zip(ths, [p[0]] * len(ths))] for p in prof], bw, mat, ref=lambda p: V((0, c.cy(p[2]), p[2])))
    return rows


def _knot(c, b, bw, M, z, h, off, t0=.18):
    """Folded knot of a sash on the front, slightly to the wearer's left, with two short tails."""
    Zf = c.Z; onp = lambda zz, tt, oo: c.torso_point(zz, tt, oo)
    zc = z + h * .5
    ctr = onp(Zf(zc), t0, off + .012)
    n = (onp(Zf(zc), t0, .2) - onp(Zf(zc), t0, 0)).normalized()
    n, u, s = _frame(n)
    mat = M["sash"]
    # knot: a rounded squarish lump (two half lobes) with a crossing wrap
    rows = []
    for y in np.linspace(-h * .62, h * .62, 9):
        r = []
        for x in np.linspace(-.036, .036, 13):
            bump = .020 * max(0.0, 1 - (x / .037) ** 2) ** .8 * max(0.0, 1 - (y / (h * .66)) ** 2) ** .7 + .003 * math.sin(x * 140)
            r.append(ctr + s * x + u * y + n * bump)
        rows.append(r)
    b.grid(rows[::-1], b.metric(rows), bw, mat, ref=ctr - n * .03)
    for k in (-1, 1):                       # wrap lines across the knot
        b.tube([ctr + s * x * k * 1.0 + u * (x * .45 * k) + n * (.014 * max(0.0, 1 - (x / .035) ** 2) + .003) for x in np.linspace(-.032, .032, 8)], .0028, M["cord"], bw, 5, (1, .8))
    # two tails: flat strips that fall from the knot, one longer, flaring a little, with a soft S fold
    for side, L, flare, sw in ((1, .17, .020, .8), (-1, .23, -.022, -.7)):
        pts = []
        for k in np.linspace(0, 1, 9):
            pts.append(ctr - u * (h * .35 + L * k) + s * (flare * k + sw * .012 * math.sin(k * PI * 1.4)) + n * (.012 + .018 * k + .006 * math.sin(k * 7 + side)))
        wd = [.022 + .016 * k for k in np.linspace(0, 1, 9)]
        rr = []
        for p, w_ in zip(pts, wd):
            rr.append([p + s * x + n * (.003 * math.sin(x * 160 + side)) for x in np.linspace(-w_, w_, 5)])
        b.grid(rr, b.metric(rr), bw, mat, ref=ctr - n * .03)
        b.tube([V(p) + s * (wd[i] * (-1) ) for i, p in enumerate(pts)], .0016, M["cord"], bw, 4)
        # swallow-tail hem
        b.tube([rr[-1][0], rr[-1][2] - u * .012, rr[-1][4]], .0016, M["cord"], bw, 4)


def woven_belt(c, o, M, kind, z=1.0, h=.062, buckle=None, off=.030, w=None):
    b = c.b; Zf = c.Z
    from .torso_kit import wfn, boss, edge, dome, frame
    bw = w or wfn(c, "pelvis", "spine1")
    ths = np.linspace(-PI, PI, 97)
    pat = o.get("belt_pattern") or ("stripe", "chevron", "keyfret", "cloud")[zlib.crc32(str(c.hero.get("id", "x")).encode()) % 4]
    if kind == "sash":
        pre = SASH_TEX.get(pat, "ribbon_chevron")
        col = _tint(c, o, c.palette.get("accent", "#1c3f7a"), .72)
        M = dict(M)
        M["sash"] = c.use("belt_silk_" + pat, pre, tint=col)
        M["cord"] = c.use("belt_cord", "cord", tint=hexc(c.palette.get("trim", "#c8923a"), .85))
        hh = h * 1.12
        _band(c, b, bw, M["sash"], z - .004, hh, off + .002, ths, bevel=.010, fold=.0035, ph=1.3, uvu=1.0, uvv=1.0)
        for zz in (z - .004 + .006, z - .004 + hh - .006):
            edge(c, [c.torso_point(Zf(zz), t, off + .004) for t in ths[:-1]], .0024, M["trim"], bw, True, (1, .5))
        if o.get("belt_knot", True) not in (False, "false", 0):
            _knot(c, b, bw, M, z - .004, hh, off + .002, t0=.16)
        if buckle in ("beast", "tiger", "lion", "dragon", "ox"):
            pass
        return
    # leather / plate / jade: leather band with gilt edges
    mat_name = M["strap"]
    if kind == "plate":
        mat_name = M["plate"]
    elif kind in ("leather", "jade"):
        # replace the default strap tint (pinkish grey in old heroes) by black or dark brown leather unless the hero names a belt colour
        base = c.color(o.get("belt"), None)
        col = hexc(base, .6) if base else [0.20, 0.14, 0.11]
        mat_name = c.use("belt_leather", "leather_dark", tint=col)
    _band(c, b, bw, mat_name, z, h, off, ths, bevel=.007, uvu=2.0, uvv=2.0)
    for zz in (z + .0105, z + h - .0105):
        edge(c, [c.torso_point(Zf(zz), t, off + .0015) for t in ths[:-1]], .0026, M["trim"], bw, True, (1, .5))
    if kind == "rope":
        return
    npl = int(o.get("belt_plaques", 5))
    if npl and kind != "plate":
        for q in range(-npl, npl + 1):
            if abs(q) < 1:
                continue
            t = q * .31
            p = c.torso_point(Zf(z + h * .5), t, off + .0015)
            n = (c.torso_point(Zf(z + h * .5), t, .2) - c.torso_point(Zf(z + h * .5), t, 0)).normalized()
            if kind == "jade":
                dome(c, [(.020, 0), (.019, .005), (.013, .009), (.0005, .011)], p + n * .002, n, V((0, 0, 1)), M.get("jade", M["trim"]), bw, 12)
            else:
                _plaque(c, b, p, n, bw, M["trim"], a=.0135, bh=min(.017, h * .30), relief=.0045)
    zc = z + h / 2
    cc = c.torso_point(Zf(zc), 0, off + .004)
    n = V((0, -1, .02))
    kd = _buckle(c, b, buckle or "round", cc, n, bw, M, True)
    if kd == "boss":
        N, Vv, U = frame(n)
        boss(c, cc, N, "tiger" if buckle == "beast" else buckle, .036, M, bw)

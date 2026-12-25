"""Ornaments: dragon head, lotus bud, cloud scroll guard, feathers, flames."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, bezier, rot_about


def dragon_head(ctx, base, fwd, up, size, mat, jaw="bone", horns=True, open=0.38, teeth=True, whiskers=True, mane=True):
    """Stylised dragon head: snout along `fwd` from `base`, dorsal direction `up`.  size = head length."""
    base = np.asarray(base, float); fwd = unit(fwd); up = perp(fwd, up); side = np.cross(fwd, up); s = size
    # skull and upper jaw: one lathe along fwd, squashed vertically
    prof = [(0.001, -0.06), (0.17, 0.0), (0.24, 0.10), (0.255, 0.22), (0.20, 0.36), (0.155, 0.50), (0.14, 0.62), (0.165, 0.72), (0.125, 0.84), (0.05, 0.96), (0.001, 1.0)]
    ctx.lathe([(r * s, h * s) for r, h in prof], mat, at=base, axis=fwd, xd=up, seg=12, sx=0.72, sy=1.0)
    # brow ridges and nose
    for sg in (-1, 1):
        p = base + fwd * 0.34 * s + side * sg * 0.17 * s + up * 0.13 * s
        ctx.tube([base + fwd * 0.20 * s + side * sg * 0.13 * s + up * 0.14 * s, p + up * 0.04 * s, base + fwd * 0.52 * s + side * sg * 0.14 * s + up * 0.09 * s], [0.03 * s, 0.04 * s, 0.015 * s], mat, 6)
        ctx.ball(p, 0.052 * s, jaw, 8, 6)
        ctx.ball(base + fwd * 0.92 * s + side * sg * 0.035 * s + up * 0.06 * s, 0.028 * s, mat, 6, 4)
    # lower jaw, opened by `open` radians about the side axis
    jd = rot_about(fwd, side, open); jup = rot_about(up, side, open)
    ctx.lathe([(r * s, h * s) for r, h in [(0.001, 0.02), (0.10, 0.10), (0.125, 0.30), (0.10, 0.52), (0.075, 0.68), (0.001, 0.80)]], mat, at=base + fwd * 0.08 * s - up * 0.1 * s, axis=jd, xd=jup, seg=10, sx=0.6)
    if teeth:
        for sg in (-1, 1):
            for k, h in enumerate((0.64, 0.74, 0.84)):
                p = base + fwd * h * s + side * sg * (0.11 - 0.03 * k) * s - up * 0.045 * s
                ctx.lathe([(0.018 * s, 0), (0.006 * s, -0.05 * s), (0.0005, -0.08 * s)], jaw, at=p, axis=up, seg=5)
            p = base + jd * 0.62 * s + side * sg * 0.075 * s - up * 0.1 * s + (jup * 0.04 * s)
            ctx.lathe([(0.015 * s, 0), (0.005 * s, 0.05 * s), (0.0005, 0.07 * s)], jaw, at=base + fwd * 0.08 * s - up * 0.1 * s + jd * 0.6 * s + side * sg * 0.08 * s + jup * 0.0, axis=jup, seg=5)
    if horns:
        for sg in (-1, 1):
            p0 = base + fwd * 0.10 * s + side * sg * 0.10 * s + up * 0.14 * s
            path = bezier(p0, p0 - fwd * 0.30 * s + up * 0.25 * s + side * sg * 0.10 * s, p0 - fwd * 0.62 * s + up * 0.30 * s + side * sg * 0.26 * s, p0 - fwd * 0.82 * s + up * 0.05 * s + side * sg * 0.30 * s, 7)
            ctx.tube(path, [0.045 * s * (1 - t * 0.85) + 0.004 * s for t in np.linspace(0, 1, 7)], jaw, 6, cap=(False, True))
    if whiskers:
        for sg in (-1, 1):
            p0 = base + fwd * 0.82 * s + side * sg * 0.07 * s - up * 0.02 * s
            path = bezier(p0, p0 - fwd * 0.15 * s + side * sg * 0.25 * s, p0 - fwd * 0.55 * s + side * sg * 0.50 * s - up * 0.15 * s, p0 - fwd * 0.95 * s + side * sg * 0.45 * s - up * 0.45 * s, 7)
            ctx.tube(path, [0.014 * s * (1 - t * 0.7) for t in np.linspace(0, 1, 7)], jaw, 4, cap=(False, True))
    if mane:
        for i in range(5):
            t = 0.12 + i * 0.09; p = base + fwd * t * s + up * (0.15 - 0.012 * i) * s
            ctx.lathe([(0.03 * s, 0), (0.012 * s, 0.05 * s), (0.001, 0.12 * s)], jaw, at=p - up * 0.01 * s, axis=up * 1.0 - fwd * 0.55, seg=5)


def lotus_bud(ctx, at, axis, r, mat):
    """Closed lotus bud: crisp petals (lobed lathe), pointing along `axis` from `at`."""
    ax = unit(axis)
    ctx.lathe([(r * 0.55, 0.0), (r * 0.85, r * 0.18), (r * 1.0, r * 0.55), (r * 0.82, r * 1.05), (r * 0.45, r * 1.55), (r * 0.12, r * 1.9), (0.0008, r * 2.0)], mat, at=at, axis=ax, seg=32, lobes=(8, 0.2))
    ctx.lathe([(r * 0.5, -r * 0.1), (r * 1.05, r * 0.05), (r * 0.98, r * 0.28), (r * 0.6, r * 0.34)], mat, at=at, axis=ax, seg=32, lobes=(8, 0.1, "soft"))


def scroll_path(c, R0, a_start, turns, shrink, p, q, n=18, cw=True):
    """Planar spiral around centre c in the plane (p, q): radius shrinks from R0 by `shrink` (fraction) over the turns."""
    pts = []
    tot = 2 * math.pi * turns
    for i in range(n):
        t = i / (n - 1); th = a_start + (-1 if cw else 1) * tot * t
        R = R0 * (1 - shrink * t)
        pts.append(c + (p * math.cos(th) + q * math.sin(th)) * R)
    return pts


def cloud_guard(ctx, a_rear, span, depth, th, m, turns, bossk, bossr):
    """Ruyi cloud guard: a central bar whose ends curl into scrolls, forward and backward."""
    ag = a_rear + depth * 0.5; rr = depth * 0.5
    ctx.tube([A(ag, 0, -span * 0.62), A(ag, 0, 0), A(ag, 0, span * 0.62)], [rr * 0.9, rr * 1.1, rr * 0.9], m, 8, flat=(1, th / rr), up=ES, cap=(False, False))
    R0 = span * 0.19
    for sg in (-1, 1):
        for fw in (1, -1):
            c = A(ag + fw * R0, 0, sg * span * 0.62)
            # spiral starts at the arm end (angle pi on the a axis side) and curls towards +/-a
            st = math.pi if fw == 1 else 0.0
            pts = scroll_path(c, R0, st, turns, 0.62, EA, EU * sg, 18, cw=(sg * fw < 0))
            rad = [rr * (0.95 - 0.55 * i / 17) for i in range(18)]
            ctx.tube(pts, rad, m, 6, flat=(1, th / rr), up=ES, cap=(False, True))
    if bossk != "none":
        ctx.lathe([(0.001, ag - rr * 1.6), (bossr * 0.8, ag - rr * 1.2), (bossr, ag), (bossr * 0.8, ag + rr * 1.2), (0.001, ag + rr * 1.6)], m, seg=18, sx=0.8)

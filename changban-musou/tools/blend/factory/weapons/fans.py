"""Fans: feather fan (crane / goose / peacock...) and iron fan (folded or spread ribs).  The fan lies in the (a, u) plane; handle along a."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge, bezier, curve
from . import parts, ornaments, pole, blades


def feather(ctx, p0, d, n_dir, L, W, mat, tip_mat, curl, off_s, tip_frac, shape, rows=13, cols=5, notch=0.0, barb=0.16):
    """One feather: quill tube plus a cupped vane grid.  p0 = base point, d = direction (unit, in the a-u plane), n_dir = across direction."""
    ts = np.linspace(0.0, 1.0, rows)
    def prof(t):
        if shape == "round": return math.sin(math.pi * min(t * 1.05, 1.0) ** 0.8) ** 0.7 * (1 - 0.15 * t)
        if shape == "pointed": return math.sin(math.pi * min(t, 1.0) ** 0.75) ** 0.9
        return math.sin(math.pi * min(t, 1.0) ** 0.9) ** 0.8       # "long"
    quill = []; grid = []
    for t in ts:
        w = W * max(prof(t), 0.0) * (0.12 if t < 0.1 else 1.0) * (1 - barb * (ts.tolist().index(t) % 2) * ss(0.15, 0.45, t) * (1 - 0.8 * ss(0.85, 1.0, t)))
        c = p0 + d * L * t + ES * (off_s + curl * (t ** 2)) 
        quill.append(c)
        row = []
        for k in np.linspace(-1, 1, cols):
            cup = 0.004 * (k * k) * ss(0.1, 0.5, t)
            tailer = notch * abs(k) * math.sin(t * 9) * ss(0.5, 1.0, t) if notch else 0.0
            row.append(c + n_dir * (w * k) + ES * (cup + tailer * 0.0) + d * (-w * 0.12 * abs(k) * ss(0.5, 1.0, t)))
        grid.append(row)
    m = max(2, int(rows * (1 - tip_frac)))
    ctx.grid(grid[:m + 1], mat, ("dir", ES))
    if tip_frac > 0: ctx.grid(grid[m:], tip_mat, ("dir", ES))
    ctx.tube(quill[:-1], [0.0020 * (1 - 0.7 * t) for t in ts[:-1]], "bone", 4)


def build_feather_fan(ctx):
    o = ctx.o; fb = o.sub("fan"); hb = o.sub("handle"); g = o.sub("grip")
    n = fb("feathers", 11); spread = math.radians(fb("spread", 150)); Lf = fb("length", 0.34); Wf = fb("feather_width", 0.034)
    shape = fb("shape", "long"); tipf = fb("dark_tip", 0.28); curl = fb("curl", 0.012); mat = fb("material", "feather"); tmat = fb("tip_material", "feather_dark")
    Lh = hb("length", 0.24); r = max(0.012, min(g("radius", 0.0145), 0.018)); a0 = -Lh * 0.5; a1 = Lh * 0.5
    parts.grip(ctx, g, a0, a1 - 0.025, body=hb("material", "lacquer"), sx=1.0)
    # hub where the quills are pinched between two plates
    hub_a = a1
    hm = hb("hub_material", "trim")
    ctx.lathe([(r * 1.0, a1 - 0.03), (r * 1.6, a1 - 0.015), (r * 1.55, a1 + 0.006), (r * 1.1, a1 + 0.018)], hm, seg=16)
    ctx.ring(A(a1 + 0.012), ES, 0.012, 0.0035, hm, 14, 5) if fb("ring", False) else None
    cen = fb("centre_angle", 0.0)
    ang = [cen + spread * (i / (n - 1) - 0.5) for i in range(n)] if n > 1 else [cen]
    for i, ps in enumerate(ang):
        d = EA * math.cos(ps) + EU * math.sin(ps); nd = EA * (-math.sin(ps)) + EU * math.cos(ps)
        off = 0.0034 * ((i % 2) * 2 - 1) + 0.0007 * (i - n / 2)
        # longer feathers in the middle, shorter at the edges
        Li = Lf * (0.80 + 0.20 * math.cos((i / (n - 1) - 0.5) * math.pi * 0.95)) if n > 1 else Lf
        feather(ctx, A(a1 + 0.012) + d * 0.0, d, nd, Li, Wf * (1.0 + 0.0 * i), mat, tmat, curl * (1 if i % 2 else 0.6), off, tipf, shape, barb=fb("barbs", 0.16))
    # plates over the feather bases
    for sgn in (-1, 1):
        ctx.lathe([(0.0001, 0.0), (0.020, 0.004), (0.019, 0.010), (0.0001, 0.012)], hm, at=A(a1 + 0.016, sgn * 0.0095 * (1 + 0.0), 0), axis=ES * sgn, seg=14)
    ctx.ball(A(a1 + 0.016), 0.0055, hm, 8, 6)
    pm = o.sub("pommel")
    parts.pommel(ctx, pm, a0, r) if pm("type", "cap") != "none" else None
    ta = o.sub("tassel")
    if ta("at", "pommel") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.035), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.2), width=tuple(ta("width", [0.012, 0.05])))
    top = A(a1 + 0.012 + Lf)
    ctx.socket("grip_l", A(0.06)); ctx.socket("grip_r", A(0)); ctx.socket("fan_centre", A(a1 + 0.012 + Lf * 0.55)); ctx.sockets["tip"] = ctx.G(top)
    ctx.sockets["hold_pinch"] = ctx.G(A(a1 + 0.02))
    e0 = A(a1 + 0.012) + (EA * math.cos(ang[0]) + EU * math.sin(ang[0])) * Lf * 0.9; e1 = A(a1 + 0.012) + (EA * math.cos(ang[-1]) + EU * math.sin(ang[-1])) * Lf * 0.9
    ctx.tips = (e0, e1)
    ctx.info.update({"reach": 0.06, "two_hand": False, "grip_r": r, "hit_center": ctx.G(A(a1 + 0.012 + Lf * 0.55)), "hit_radius": round(Lf * 0.5, 3)})


def rib_outline(L, w0, w1, end="round", n=5):
    pts = [(0.0, -w0 / 2)]
    pts += [(L * 0.5, -(w0 + (w1 - w0) * 0.5) / 2)]
    pts += [(L - w1 * 0.5, -w1 / 2)]
    if end == "round":
        pts += [(L - w1 * 0.5 + w1 * 0.5 * math.sin(t), w1 * 0.5 * -math.cos(t)) for t in np.linspace(0.3, math.pi - 0.3, n)]
    elif end == "point":
        pts += [(L + w1 * 0.4, 0.0)]
    else:
        pts += [(L, -w1 / 2), (L, w1 / 2)]
    pts += [(L - w1 * 0.5, w1 / 2), (L * 0.5, (w0 + (w1 - w0) * 0.5) / 2), (0.0, w0 / 2)]
    return pts


def build_iron_fan(ctx):
    o = ctx.o; fb = o.sub("fan"); g = o.sub("grip")
    n = fb("ribs", 10); op = fb("open", 1.0); maxs = math.radians(fb("spread", 170)); Lf = fb("length", 0.30); w0 = fb("rib_width", 0.016); w1 = fb("tip_width", 0.030)
    th = fb("rib_thick", 0.0024); mat = fb("material", "steel"); gmat = fb("guard_material", "iron"); end = fb("end", "round")
    spread = maxs * op if n > 1 else 0.0
    Lh = 0.2; r = max(0.012, min(g("radius", 0.0145), 0.018)); a0 = -0.1; a1 = 0.06
    parts.grip(ctx, g, a0, a1, body="lacquer", sx=1.0)
    hub = a1 + 0.02
    ang = [spread * (i / (n - 1) - 0.5) for i in range(n)]
    for i, ps in enumerate(ang):
        d = EA * math.cos(ps) + EU * math.sin(ps)
        guard = i in (0, n - 1)
        wl0 = w0 * (1.25 if guard else 1.0)
        ol = rib_outline(Lf, wl0, w1 * (1.05 if guard else 1.0), end)
        pts = [A(hub) + d * x + (EA * (-math.sin(ps)) + EU * math.cos(ps)) * y for x, y in ol]
        # outline is in the (a, u) plane: use explicit coordinates
        poly = [(p[0], p[2]) for p in pts]
        z = (i - (n - 1) / 2) * (th * 2.2 if op < 0.95 else th * 1.3)
        # shift the plate along s by building through a rolled-in offset: plate centre is the outline centroid
        cen = np.mean(poly, 0)
        ctx.plate(poly, ("a", "u", "s"), gmat if guard else mat, th * (1.6 if guard else 1.0), 0.8, rim=0.5) if False else None
        rows = []
        for sc, zz in [(0.0, 1.0), (0.55, 1.0), (0.9, 0.9), (0.98, 0.45), (1.0, 0.0), (0.98, -0.45), (0.9, -0.9), (0.55, -1.0), (0.0, -1.0)]:
            rows.append([A(cen[0] + (px - cen[0]) * sc, z + zz * th * (1.6 if guard else 1.0), cen[1] + (pz - cen[1]) * sc) for px, pz in poly + [poly[0]]])
        ctx.grid(rows, gmat if guard else mat, A(cen[0], z, cen[1]))
        # ornamental rivet dots in the centre of each rib
    # panel between the ribs (silk / paper) when open
    pm = fb("panel", "none" if op < 0.4 else "silk")
    if pm != "none" and op > 0.4:
        cm = fb("panel_material", "cloth"); rows = []
        for rr in (0.38, 0.55, 0.72, 0.9):
            rows.append([A(hub) + (EA * math.cos(ps) + EU * math.sin(ps)) * Lf * rr + ES * (0.0 + 0.0008 * math.sin(i * 1.9)) for i, ps in enumerate(ang)])
        ctx.grid(rows, cm, None)
    # pivot rivet
    ctx.lathe([(0.0001, -n * th * 1.25), (0.011, -n * th * 1.25), (0.012, -n * th * 1.25 + 0.003), (0.012, n * th * 1.25 - 0.003), (0.011, n * th * 1.25), (0.0001, n * th * 1.25)], fb("rivet_material", "trim"), at=A(hub + 0.012), axis=ES, xd=EA, seg=14)
    ta = o.sub("tassel")
    if ta("at", "pommel") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.01), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.2), width=tuple(ta("width", [0.012, 0.05])))
    ctx.socket("grip_l", A(0.06)); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(A(hub + Lf)); ctx.socket("fan_centre", A(hub + Lf * 0.6))
    e0 = A(hub) + (EA * math.cos(ang[0]) + EU * math.sin(ang[0])) * Lf; e1 = A(hub) + (EA * math.cos(ang[-1]) + EU * math.sin(ang[-1])) * Lf
    ctx.tips = (e0, e1) if n > 1 and spread > 0.3 else (A(hub + 0.05), A(hub + Lf))
    ctx.info.update({"reach": 0.06, "two_hand": False, "grip_r": r, "hit_center": ctx.G(A(hub + Lf * 0.6)), "hit_radius": round(Lf * 0.4, 3)})


TYPES = {"feather_fan": build_feather_fan, "iron_fan": build_iron_fan}

"""Chakram (wheel blades), claws / knuckle blades, flute (dizi / xiao)."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge, bezier, curve, rot_about
from . import parts, ornaments, pole, blades


def build_chakram(ctx):
    """Ring blade held by a bar through its centre.  The ring lies in the (a, u) plane, the bar runs along a."""
    o = ctx.o; cb = o.sub("ring"); g = o.sub("grip")
    R = cb("radius", 0.17); w = cb("width", 0.034); th = cb("thick", 0.0042); m = cb("material", "blade"); nt = cb("teeth", 0); td = cb("tooth_depth", 0.028)
    rings = cb("rings", 1); r = max(0.012, min(g("radius", 0.0145), 0.018))
    n = max(96, nt * 6 + 24) if nt else 72
    for ri in range(rings):
        Rr = R * (1 - 0.46 * ri); wr = w * (1 - 0.25 * ri)
        k = np.linspace(0, 1, n + 1); ps = 2 * math.pi * k
        P = np.stack([Rr * np.cos(ps), Rr * np.sin(ps)], 1)
        wb = np.full(n + 1, wr * 0.55); wt = np.full(n + 1, wr * 0.45)
        if nt and ri == 0:
            ph = (k * nt) % 1.0; sh = cb("tooth_shape", "hook")
            off = (ph if sh == "hook" else np.sin(math.pi * ph)) * td
            wb = wb + off
        tt = np.full(n + 1, th); st = tt * 0.9
        # path runs counter clockwise: W+ is inwards, so the edge (W-) is outside
        blades.solid(ctx, m, P, wt, wb, tt, st, ("a", "u", "s"), 1.0, 0.55, 0.0, (), "glow", cb("inner_material", m), closed=True)
    # spokes between ring and hub
    sp = cb("spokes", 0)
    for i in range(sp):
        q = 2 * math.pi * i / sp + 0.3
        d = EA * math.cos(q) + EU * math.sin(q)
        ctx.tube([d * 0.062, d * (R - w * 0.5)], [0.006, 0.0045], cb("spoke_material", "steel"), 6, flat=(1, 1), cap=(False, False))
    # hand bar through the centre
    ctx.tube([A(-(R - w * 0.3)), A(R - w * 0.3)], r, g("material", "lacquer"), 12, cap=(True, True))
    pole.wrap_zone(ctx, g("wrap", "rings"), -0.065, 0.065, lambda a: r, g("wrap_material", "wrap"), 0.0125, 0.0013)
    for sgn in (-1, 1):
        ctx.lathe([(r * 1.0, sgn * 0.07), (r * 1.4, sgn * 0.078), (r * 1.4, sgn * 0.09), (r * 0.9, sgn * 0.098)], "trim", seg=14) if sgn > 0 else ctx.lathe([(r * 1.0, -0.07), (r * 1.4, -0.078), (r * 1.4, -0.09), (r * 0.9, -0.098)], "trim", seg=14)
        # bar end meets the ring: collar
        ctx.lathe([(r * 0.9, sgn * (R - w * 1.0)), (r * 1.7, sgn * (R - w * 0.7)), (r * 1.8, sgn * (R - w * 0.2)), (r * 1.2, sgn * (R + 0.002))], "trim", seg=14)
    boss = cb("boss", True)
    if boss:
        for sg in (-1, 1): ctx.ring(A(sg * 0.052), ES, 0.021, 0.0055, "trim", 20, 6)
    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.1)); ctx.socket("centre", A(0)); ctx.sockets["tip"] = ctx.G(A(R))
    ctx.tips = (A(R * 0.0, 0, R), A(R * 0.0, 0, -R)) if False else (A(R * 0.71, 0, R * 0.71), A(R * 0.71, 0, -R * 0.71))
    ta = o.sub("tassel")
    if ta("at", "none") != "none":
        parts.tassel_knot(ctx, A(-R - 0.01), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.22), width=tuple(ta("width", [0.012, 0.05])))
    ctx.info.update({"reach": 0.1, "two_hand": False, "grip_r": r, "hit_center": ctx.G(A(0)), "hit_radius": round(R, 3)})


def build_claw(ctx):
    """Blades fanned out from a knuckle plate in front of a gripped bar.  style: tiger | hook | knuckle."""
    o = ctx.o; cb = o.sub("claw"); g = o.sub("grip")
    style = cb("style", "tiger"); r = max(0.012, min(g("radius", 0.0145), 0.018))
    a0 = -0.06; a1 = 0.06
    parts.grip(ctx, g, a0, a1, body="leather", sx=1.0)
    plate_m = cb("plate_material", "trim")
    # knuckle plate: a curved bar across the front of the fist
    W = cb("plate_width", 0.1)
    pts = [A(a1 + 0.012 + 0.018 * (k * k), 0, k * W / 2) for k in np.linspace(-1, 1, 13)]
    ctx.tube(pts, 0.011, plate_m, 10, flat=(1.0, 1.15), up=ES, cap=(True, True))
    # wrist strap rings
    ctx.ring(A(a0 + 0.01), EA, 0.021, 0.004, plate_m, 18, 5)
    n = cb("blades", 4 if style == "tiger" else 3 if style == "knuckle" else 2); Lb = cb("length", 0.30 if style != "knuckle" else 0.11)
    wb = cb("blade_width", 0.020); bt = cb("blade_thick", 0.004); m = cb("material", "blade"); curv = cb("curve", 0.07 if style != "knuckle" else 0.0)
    fan = math.radians(cb("fan", 26 if style == "tiger" else 18))
    for i in range(n):
        f = (i / (n - 1) - 0.5) * 2 if n > 1 else 0.0
        z0 = f * W / 2 * 0.86; ang = f * fan
        base = A(a1 + 0.02 + 0.018 * f * f, 0, z0)
        k = np.linspace(0, 1, 28); d0 = EA * math.cos(ang) + EU * math.sin(ang)
        if style == "hook":
            # forward then hooking down
            P = [base[0] + Lb * kk * 0.85 for kk in k], [base[2] + z0 * 0 + Lb * (-0.35 * kk ** 2.4) * (-1) * 0 - curv * 4 * kk ** 2.5 for kk in k]
        else:
            P = [base[0] + Lb * kk * math.cos(ang) for kk in k], [base[2] + Lb * kk * math.sin(ang) + curv * kk ** 2.2 for kk in k]
        P = np.stack(P, 1)
        tf = 1 - ss(0.55, 1.0, k) ** 1.2
        wid = wb * (1.0 - 0.5 * k) * np.maximum(tf, 0.0)
        blades.solid(ctx, m, P, wid * 0.4, wid * 0.6, bt * np.maximum(tf, 0.0) ** 0.7, bt * 0.7 * np.maximum(tf, 0.0) ** 0.7, ("a", "u", "s"), 1.0, 0.55, 0.0, (), "glow")
        # tang ferrule
        ctx.ball(base + d0 * 0.004, 0.0105, plate_m, 8, 6)
    ta = o.sub("tassel")
    if ta("at", "none") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.02, 0, 0), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.2), width=tuple(ta("width", [0.012, 0.05])))
    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.0)); ctx.sockets["tip"] = ctx.G(A(a1 + 0.02 + Lb))
    ctx.tips = (A(a1 + 0.06, 0, -W / 2 * 0.8), A(a1 + 0.02 + Lb, 0, W / 2 * 0.8))
    ctx.info.update({"reach": 0.0, "two_hand": False, "grip_r": r})


def hole(ctx, p, nrm, rad, mat="iron"):
    ctx.lathe([(0.0001, 0.0011), (rad, 0.0011), (rad * 1.05, 0.0003), (rad * 1.1, 0.0)], mat, at=p, axis=nrm, seg=10)


def build_flute(ctx):
    """Bamboo or jade flute with finger holes, nodes, silk bindings and end caps; held across the palm."""
    o = ctx.o; fb = o.sub("flute"); g = o.sub("grip")
    L = fb("length", 0.54); r = max(0.012, min(fb("radius", 0.0135), 0.018)); mat = fb("material", "bamboo"); style = fb("style", "dizi")
    a0 = -L * fb("palm_at", 0.45); a1 = a0 + L
    path = [A(a0 + L * t) for t in (0.0, 0.5, 1.0)]
    ctx.tube(path, [r * 1.0, r * 1.0, r * 0.97], mat, 28, cap=(True, True))
    # nodes
    nodes = fb("nodes", 4)
    for i in range(nodes):
        t = (i + 1) / (nodes + 1); parts.band(ctx, a0 + L * t - 0.006, r, 0.012, fb("node_material", mat), bulge=1.1)
    # bindings
    for t in fb("bindings", [0.06, 0.2, 0.84, 0.95]):
        parts.band(ctx, a0 + L * t - 0.006, r, 0.012, fb("binding_material", "wrap"), bulge=1.16)
    # end caps
    cm = fb("cap_material", "trim")
    for a, dd in ((a0, 1), (a1, -1)):
        ctx.lathe([(r * 1.02, a), (r * 1.2, a + dd * 0.004), (r * 1.2, a + dd * 0.016), (r * 1.02, a + dd * 0.02)], cm, seg=14)
    # embouchure + membrane + finger holes (on the +u side, facing the player's lips)
    emb = a0 + L * fb("mouth_at", 0.18)
    up = EU
    if style == "dizi":
        hole(ctx, A(emb, 0, r), up, 0.0042); hole(ctx, A(emb + 0.052, 0, r), up, 0.0036, "bone")
    n = fb("holes", 6); h0 = a0 + L * 0.5; sp = 0.026
    for i in range(n):
        hole(ctx, A(h0 + sp * i + (0.014 if i >= 3 else 0.0), 0, r), up, 0.0032)
    ctx.socket("mouth", A(emb, 0, r)); ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.11)); ctx.sockets["tip"] = ctx.G(A(a1))
    ta = o.sub("tassel")
    if ta("at", "end") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.002), -EA, ta("material", "tassel"), 0.9, mode=ta("mode", "socket"), length=ta("length", 0.22), width=tuple(ta("width", [0.012, 0.05])))
    ctx.tips = (A(a0 + L * 0.35), A(a1))
    ctx.info.update({"reach": 0.11, "two_hand": True, "grip_r": r})


TYPES = {"chakram": build_chakram, "claw": build_claw, "flute": build_flute}

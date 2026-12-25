"""Bow (long, recurve, composite, war) and crossbow.

Bow frame: limbs along +-a, origin at the grip; the string side (belly) faces +u, arrows fly towards -u (header `fire_dir` = [0,-1,0] in Godot axes);
the arrow rests on the +s side.  sockets: arrow_nock (string centre at rest), arrow_rest, grip_l (the bow hand holds the grip).
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge, bezier, curve
from . import parts, ornaments, pole, blades


def limb_curve(style, H, depth, rec, ear, n=34):
    """Centre line of one limb: returns arrays a (0..H) and u."""
    t = np.linspace(0, 1, n); a = H * t
    if style == "long": u = depth * t ** 2.1
    elif style == "recurve": u = depth * t ** 2.0 - rec * ss(0.62, 1.0, t) ** 1.6 * 0.0
    elif style == "composite": u = depth * t ** 2.2
    elif style == "war": u = depth * t ** 2.4
    else: u = depth * t ** 2.0
    if style in ("recurve", "composite", "war"):
        u = u - rec * ss(0.6 if style != "composite" else 0.5, 1.0, t) ** 2.2
    return a, u


def build_bow(ctx):
    o = ctx.o; bw = o.sub("bow"); g = o.sub("grip")
    style = bw("style", "recurve"); Lb = bw("length", 1.45); H = Lb / 2 - 0.06
    depth = bw("depth", 0.17); rec = bw("recurve", {"recurve": 0.08, "composite": 0.10, "war": 0.05, "long": 0.0}.get(style, 0.0)); ear = 0.0
    w0 = bw("width", 0.032); w1 = bw("tip_width", 0.011); t0 = bw("thick", 0.018); t1 = bw("tip_thick", 0.008)
    mat = bw("material", "bamboo"); belly = bw("belly_material", "horn"); back_mat = bw("back_material", None)
    ctx.A0 = 0.0
    gl = g("length", 0.14); r = max(0.0145, min(g("radius", 0.0155), 0.018))
    rows_all = {}
    for sgn in (1, -1):
        a, u = limb_curve(style, H, depth, rec, ear)
        a0 = 0.06
        keep = a >= a0 - 1e-9
        pts = [A(sgn * x, 0, y) for x, y in zip(a, u)]
        tt = np.linspace(0, 1, len(a))
        wid = (w0 + (w1 - w0) * tt ** 0.85) / 2; thk = (t0 + (t1 - t0) * tt ** 0.85) / 2
        # elliptic section: radius = half width, flat (thick / width, 1) along (up, side)
        rad = wid; fl = (float(np.mean(thk / wid)), 1.0)
        # build with per-point flat by two passes (width, thickness scale as arrays): use rows by hand
        rows = []
        for i in range(len(a)):
            if not keep[i]: continue
            T = unit((pts[min(i + 1, len(a) - 1)] - pts[max(i - 1, 0)]))
            N = perp(T, EU); B = np.cross(T, N)
            rows.append([pts[i] + N * math.cos(q) * thk[i] + B * math.sin(q) * wid[i] for q in np.linspace(0, 2 * math.pi, 11)])
        ctx.grid(rows, mat, "row")
        ctx.cap(rows[0][:-1], -EA * sgn, mat)
        # belly lamination strip
        if belly and bw("laminate", True):
            srows = []
            for i in range(len(a)):
                if not keep[i] or tt[i] > 0.9 or tt[i] < 0.06: continue
                T = unit((pts[min(i + 1, len(a) - 1)] - pts[max(i - 1, 0)])); N = perp(T, EU); B = np.cross(T, N)
                c = pts[i] + N * thk[i] * 0.97
                srows.append([c + B * wid[i] * k * 0.62 + N * (-abs(k) * thk[i] * 0.12) for k in np.linspace(-1, 1, 5)])
            ctx.grid(srows, belly, ("dir", EU))
        # nock cap
        tipc = pts[-1]; Tt = unit(pts[-1] - pts[-2])
        ctx.lathe([(wid[-1] * 1.0, -0.012), (wid[-1] * 1.45, 0.0), (wid[-1] * 1.35, 0.012), (wid[-1] * 0.85, 0.024), (0.0006, 0.034)], bw("nock_material", "horn"), at=tipc, axis=Tt, seg=10, sx=0.8)
        # bindings
        for bpos in bw("bindings", [0.35, 0.62]):
            j = int(np.argmin(abs(tt - bpos)))
            T = unit(pts[min(j + 1, len(a) - 1)] - pts[j - 1])
            ctx.lathe([(max(wid[j], thk[j]) * 0.95, -0.007), (max(wid[j], thk[j]) * 1.15, 0.0), (max(wid[j], thk[j]) * 1.15, 0.01), (max(wid[j], thk[j]) * 0.95, 0.017)], bw("binding_material", "wrap"), at=pts[j] - T * 0.0085, axis=T, seg=10, sx=0.9)
        if sgn == 1: up_tip = pts[-1]; upper = (a, u, tt, pts)
        else: lo_tip = pts[-1]
    # riser / grip
    ctx.lathe([(0.0140, -gl / 2 - 0.05), (0.0185, -gl / 2 - 0.02), (0.0195, -gl / 2), (0.0185, gl / 2), (0.0155, gl / 2 + 0.03), (0.012, gl / 2 + 0.06)], mat, seg=14, sx=0.8, xd=ES)
    parts.grip(ctx, o.sub("grip") if False else g, -gl / 2, gl / 2, body=bw("riser_material", "leather"), sx=0.95)
    for sgn in (1, -1): parts.band(ctx, sgn * (gl / 2 + 0.004) - (0.006 if sgn < 0 else 0), 0.0165, 0.006, "trim", bulge=1.1)
    # arrow rest
    ctx.tube([A(gl / 2 + 0.012, 0.016, 0.004), A(gl / 2 + 0.036, 0.016, 0.004)], [0.005, 0.0045], "trim", 6, cap=(True, True))
    # string
    unock = float(up_tip[2]) * 0.0 + 0.0
    ut = float(up_tip[2]); ub = float(lo_tip[2])
    sm = bw("string_material", "string"); sr = bw("string_radius", 0.0017)
    sp = [A(float(up_tip[0]), 0, ut + 0.004), A(0.07, 0, ut + 0.003), A(-0.07, 0, ut + 0.003), A(float(lo_tip[0]), 0, ub + 0.004)] if abs(ut - ub) < 1e-3 else [A(float(up_tip[0]), 0, ut + 0.004), A(float(lo_tip[0]), 0, ub + 0.004)]
    ctx.tube(sp, sr, sm, 5)
    nock_u = ut + 0.003
    ctx.tube([A(0.065, 0, nock_u), A(-0.065, 0, nock_u)], sr * 2.2, bw("serving_material", "wrap"), 6, cap=(True, True))
    ctx.ball(A(0.0, 0, nock_u + 0.0), 0.0045, "trim", 8, 6)
    # sockets
    ctx.socket("arrow_nock", A(0.0, 0, nock_u + 0.004)); ctx.socket("arrow_rest", A(gl / 2 + 0.024, 0.016, 0.012)); ctx.socket("grip_l", A(0.0)); ctx.socket("grip_r", A(0.0))
    ctx.sockets["tip"] = ctx.G(up_tip)
    ta = o.sub("tassel")
    if ta("at", "none") != "none":
        parts.tassel_knot(ctx, A(-gl / 2 - 0.045, 0, -0.012), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.2), width=tuple(ta("width", [0.012, 0.04])))
    # optional nocked arrow
    ar = o.sub("arrow")
    if ar.has("length") or ar("on", False):
        La = ar("length", 0.75); sh = ar("material", "bamboo")
        ctx.tube([A(0.0, 0.0, nock_u - 0.003), A(0.0, 0.0, nock_u - La)], 0.0045, sh, 6, cap=(True, False))
        tipp = nock_u - La
        ctx.lathe([(0.006, 0.0), (0.0055, -0.012), (0.0008, -0.05)], ar("head_material", "steel"), at=A(0.0, 0.0, tipp + 0.0), axis=-EU, seg=6)
        for k in range(3):
            q = 2 * math.pi * k / 3; d = ES * math.cos(q) + EA * math.sin(q)
            for z in (0.0,):
                rows = [[A(0, 0, nock_u - 0.02 - 0.0) + d * 0.0045, A(0, 0, nock_u - 0.02) + d * 0.02], [A(0, 0, nock_u - 0.07) + d * 0.0045, A(0, 0, nock_u - 0.07) + d * 0.02]]
                ctx.grid(rows, ar("fletch_material", "feather"), None)
    L = H
    ctx.tips = (A(0.25, 0, float(np.interp(0.25, upper[0], upper[1]))), up_tip)
    ctx.info.update({"reach": 0.0, "two_hand": False, "grip_r": r, "fire_dir": [0.0, -1.0, 0.0], "draw_length": 0.62})


def build_crossbow(ctx):
    o = ctx.o; cb = o.sub("crossbow"); g = o.sub("grip")
    Ls = cb("stock_length", 0.78); span = cb("span", 0.62); sm = cb("stock_material", "wood")
    a_back = -0.34; a_front = a_back + Ls
    # stock: a tiller along a, slightly deeper than wide, thicker at the lock
    n = 12; ts = np.linspace(0, 1, n); pts = [A(a_back + Ls * t) for t in ts]
    wid = [0.0165 + 0.004 * ss(0.0, 0.1, t) - 0.003 * ss(0.5, 0.9, t) for t in ts]
    hgt = [0.020 + 0.012 * math.sin(math.pi * min(max((t - 0.12) / 0.5, 0), 1)) for t in ts]
    rows = []
    for i, p in enumerate(pts):
        rows.append([p + EU * math.cos(q) * hgt[i] + ES * math.sin(q) * wid[i] for q in np.linspace(0, 2 * math.pi, 13)])
    ctx.grid(rows, sm, "row"); ctx.cap(rows[0][:-1], -EA, sm); ctx.cap(rows[-1][:-1], EA, sm)
    pole.wrap_zone(ctx, g("wrap", "rings"), -0.05, 0.11, lambda a: 0.0178, g("wrap_material", "wrap"), 0.0135, 0.0012)
    # rail with a bolt, lock box
    ctx.tube([A(a_back + 0.12, 0, hgt[2] + 0.004), A(a_front + 0.04, 0, 0.026)], [0.011, 0.009], cb("rail_material", "steel"), 8, flat=(0.5, 1.0), up=EU, cap=(True, True))
    ctx.lathe([(0.018, 0.0), (0.022, 0.012), (0.022, 0.05), (0.018, 0.062)], cb("lock_material", "trim"), at=A(-0.07), axis=EA, seg=14, sx=0.8)
    # trigger
    ctx.tube([A(0.05, 0, -0.012), A(0.06, 0, -0.05), A(0.075, 0, -0.065)], [0.004, 0.0035, 0.003], "steel", 5)
    # prod (the bow part): swept limbs across s, drooping back
    a_p = a_front - 0.08; wl = cb("limb_width", 0.026)
    for sgn in (-1, 1):
        ps = [A(a_p + 0.04 * (1 - math.cos(t * 1.2)) * 0 - 0.06 * t ** 2 * 1.0 + (0.0), sgn * span / 2 * t, 0.0) for t in np.linspace(0, 1, 16)]
        # tips bend back (towards the shooter) = -a
        ps = [A(a_p - 0.09 * t ** 2.2 + 0.03 * (1 - t) * 0 + 0.05 * math.sin(math.pi * t) * 0, sgn * span / 2 * t, 0.0) for t in np.linspace(0, 1, 16)]
        ctx.tube(ps, [0.013 * (1 - 0.65 * t) for t in np.linspace(0, 1, 16)], cb("limb_material", "horn"), 8, flat=(0.8, 1.0), up=EU, cap=(False, True))
        ctx.ball(ps[-1], 0.009, "trim", 8, 6)
    ctx.lathe([(0.02, a_p - 0.03), (0.026, a_p - 0.014), (0.026, a_p + 0.014), (0.02, a_p + 0.03)], cb("lock_material", "trim"), seg=14, sx=0.8)
    tip_a = a_p - 0.09
    ctx.tube([A(tip_a, -span / 2, 0.0), A(-0.02, 0, 0.0035), A(tip_a, span / 2, 0.0)], 0.0022, "string", 5)
    # bolt
    if cb("bolt", True):
        zb = hgt[2] + 0.017
        ctx.tube([A(-0.015, 0, 0.034), A(a_front + 0.1, 0, 0.034)], 0.0048, cb("bolt_material", "wood"), 6, cap=(True, False))
        ctx.lathe([(0.007, 0.0), (0.0065, 0.012), (0.0008, 0.06)], "steel", at=A(a_front + 0.1, 0, 0.034), axis=EA, seg=6)
    ctx.socket("muzzle", A(a_front + 0.16, 0, 0.034)); ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.15, 0, -0.002)); ctx.sockets["tip"] = ctx.G(A(a_front + 0.16, 0, 0.034))
    ctx.sockets["arrow_nock"] = ctx.G(A(-0.02, 0, 0.034))
    ctx.tips = (A(a_front - 0.05, -0.2, 0.0), A(a_front - 0.05, 0.2, 0.0))
    ctx.info.update({"reach": 0.15, "two_hand": True, "grip_r": 0.0175, "fire_dir": [0.0, 0.0, 1.0]})


TYPES = {"bow": build_bow, "crossbow": build_crossbow}

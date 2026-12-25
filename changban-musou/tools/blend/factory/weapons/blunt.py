"""Blunt and jointed weapons: hammer (round, melon, octagon, spiked, meteor, war), mace (flanged, ball, pear, star), rod (square iron jian),
whip (iron jointed segments), chain (sectional staff), sticks (drum sticks), club (studded, wolf tooth)."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge, bezier, rot_about, Opts
from . import blades, parts, ornaments, pole


def fib_sphere(n):
    pts = []
    g = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n; r = math.sqrt(1 - y * y); t = g * i
        pts.append(np.array([y, math.cos(t) * r, math.sin(t) * r]))      # (a, s, u) components
    return pts


def studs(ctx, c, R, n, r_stud, h, mat, skip=None, seg=6, pointed=True):
    for p in fib_sphere(n):
        if skip and skip(p): continue
        ctx.lathe([(r_stud, 0.0), (r_stud * (0.7 if pointed else 1.0), h * 0.45), (0.0008, h)], mat, at=c + p * R * 0.97, axis=p, seg=seg)


def chain_links(ctx, a0, a1, mat, r=0.011, tr=0.0034, alt=True, at_s=0.0, at_u=0.0, normal0=ES):
    """Chain links along a from a0 to a1, alternating orientation."""
    pitch = r * 1.55; n = max(int((a1 - a0) / pitch), 1); step = (a1 - a0) / n
    for i in range(n):
        nrm = normal0 if (i % 2 == 0 or not alt) else (EU if normal0 is ES else ES)
        c = A(a0 + step * (i + 0.5), at_s, at_u)
        ctx.tube([c + (EA * math.cos(t) + (EU if (nrm is ES) else ES) * math.sin(t)) * r * np.array([1.0, 1.0, 1.0]) * 1.0 for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)], tr, mat, 5, closed=True, up=nrm)


def head_hammer(ctx, hb, a_c, sh):
    st = hb("style", "round"); R = hb("radius", 0.07); Lh = hb("length", 0.17); m = hb("material", "iron"); bm = hb("band_material", "trim")
    c = A(a_c)
    if st == "round":
        pr = [(0.001, -Lh / 2), (R * 0.8, -Lh / 2), (R * 0.94, -Lh / 2 + 0.012), (R, -Lh / 2 + 0.03), (R, Lh / 2 - 0.03), (R * 0.94, Lh / 2 - 0.012), (R * 0.8, Lh / 2), (0.001, Lh / 2)]
        ctx.lathe(pr, m, at=c, axis=EU, xd=EA, seg=28)
        for sg in (-1, 1): parts.band(ctx, sg * (Lh / 2 - 0.055) - 0.007, R * 1.0, 0.014, bm, axis=EU, at=c, bulge=1.06)
    elif st == "melon":
        pr = [(0.001, -Lh / 2), (R * 0.45, -Lh / 2 + 0.006), (R * 0.88, -Lh * 0.32), (R, -Lh * 0.1), (R, Lh * 0.1), (R * 0.88, Lh * 0.32), (R * 0.45, Lh / 2 - 0.006), (0.001, Lh / 2)]
        ctx.lathe(pr, m, at=c, axis=EU, xd=EA, seg=hb("ribs", 10) * 3, lobes=(hb("ribs", 10), hb("rib_depth", 0.12)))
        for sg in (-1, 1): ctx.lathe([(R * 0.3, sg * Lh / 2), (R * 0.36, sg * (Lh / 2 + 0.014)), (0.001, sg * (Lh / 2 + 0.03))], bm, at=c, axis=EU, seg=10)
    elif st == "octagon":
        ch = 0.026; pts = [A(a_c, 0, -Lh / 2), A(a_c, 0, -Lh / 2 + ch), A(a_c, 0, Lh / 2 - ch), A(a_c, 0, Lh / 2)]
        ctx.tube(pts, [R * 0.72, R, R, R * 0.72], m, 8, crisp=True, up=EA, phase=math.pi / 8, cap=(True, True))
        for sg in (-1, 1): ctx.tube([A(a_c, 0, sg * (Lh / 2 - 0.05)), A(a_c, 0, sg * (Lh / 2 - 0.05) + 0.016)], R * 1.05, bm, 8, crisp=True, up=EA, phase=math.pi / 8, cap=(False, False))
    elif st == "spiked":
        ctx.ball(c, R, m, 20, 12)
        studs(ctx, c, R, hb("spikes", 22), hb("spike_radius", 0.011), hb("spike_length", 0.045), hb("spike_material", "steel"))
        ctx.ring(c, EU, R * 1.0, 0.007, bm, 32, 6)
    elif st == "war":
        pr = [(0.001, -0.05), (R * 0.7, -0.05), (R * 0.9, -0.035), (R, -0.0), (R * 0.9, 0.035), (R * 0.55, 0.05), (0.001, 0.05)]
        ctx.lathe([(r, h - Lh * 0.35) for r, h in pr], m, at=c, axis=EU, xd=EA, seg=22)
        ctx.lathe([(0.026, Lh * 0.0), (0.016, 0.07), (0.0008, 0.19)], m, at=c + EU * Lh * 0.15, axis=EU, seg=8)
    else:
        raise ValueError(f"unknown hammer style {st}")
    return R if st != "round" else Lh / 2


def build_hammer(ctx):
    o = ctx.o
    hb = o.sub("head")
    style = hb("style", "round")
    two = o("two_hand", style in ("war",) and False)
    if style == "meteor":
        return build_meteor(ctx)
    d = {"length": 0.66, "grip_at": 0.17, "reach": 0.30, "radius": 0.0155, "taper": 0.0, "wrap": "rings"}
    sh = pole.make_shaft(ctx, o, d); pole.butt(ctx, o, sh)
    L = sh["L"]; a_c = L - hb("inset", 0.04)
    ctx.lathe([(0.0165, a_c - 0.05), (0.025, a_c - 0.03), (0.026, a_c - 0.012), (0.0165, a_c + 0.0)], hb("socket_material", "steel"), seg=16, sx=1.0)
    ext = head_hammer(ctx, hb, a_c, sh)
    if o.sub("shaft").sub("wrap")("hands", 2) and False: pass
    pole.tassel_pennant(ctx, o, sh, L - 0.1)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(a_c)); ctx.socket("butt", A(-sh["grip_at"]))
    ctx.sockets["tip"] = ctx.G(A(a_c, 0, -hb("length", 0.17) / 2))
    R = hb("radius", 0.07); Lh = hb("length", 0.17)
    ctx.tips = (A(a_c, 0, -Lh * 0.5), A(a_c, 0, Lh * 0.5)) if style != "spiked" else (A(a_c, 0, -R), A(a_c, 0, R))
    ctx.info.update({"reach": sh["reach"], "two_hand": L > 0.9, "grip_r": sh["rf"](sh["grip_at"]), "hit_center": ctx.G(A(a_c)), "hit_radius": round(R, 3)})


def build_meteor(ctx):
    """Handle, rope or chain, and a heavy ball: shown straight."""
    o = ctx.o; hb = o.sub("head"); ch = o.sub("chain")
    d = {"length": 0.46, "grip_at": 0.13, "reach": 0.25, "radius": 0.0145, "taper": 0.0}
    sh = pole.make_shaft(ctx, o, d); pole.butt(ctx, o, sh)
    L = sh["L"]
    ctx.lathe([(0.0145, L - 0.01), (0.024, L + 0.005), (0.026, L + 0.02), (0.012, L + 0.035)], "steel", seg=14)
    ctx.ring(A(L + 0.045, 0, 0), ES, 0.012, 0.0045, "steel", 16, 5)
    cl = ch("length", 0.55)
    if ch("type", "chain") == "chain": chain_links(ctx, L + 0.04, L + 0.04 + cl, "steel", ch("link", 0.0105), 0.0032)
    else: ctx.tube([A(L + 0.04), A(L + 0.04 + cl)], 0.005, ch("material", "wrap"), 6)
    R = hb("radius", 0.075); a_b = L + 0.04 + cl + R * 0.85
    ctx.ball(A(a_b), R, hb("material", "iron"), 22, 14)
    ctx.ring(A(L + 0.04 + cl + 0.002), ES, 0.012, 0.0045, "steel", 16, 5)
    if hb("spikes", 14): studs(ctx, A(a_b), R, hb("spikes", 14), 0.012, hb("spike_length", 0.04), hb("spike_material", "steel"), skip=lambda p: p[0] < -0.7)
    ctx.ring(A(a_b), EU, R * 1.0, 0.006, hb("band_material", "trim"), 32, 6)
    pole.tassel_pennant(ctx, o, sh, L)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(a_b)); ctx.socket("butt", A(-sh["grip_at"])); ctx.sockets["tip"] = ctx.G(A(a_b + R))
    ctx.tips = (A(a_b - R), A(a_b + R)); ctx.tips = (A(L + 0.2), A(a_b + R))
    ctx.info.update({"reach": sh["reach"], "two_hand": False, "grip_r": sh["rf"](sh["grip_at"]), "hit_center": ctx.G(A(a_b)), "hit_radius": round(R, 3)})


def build_mace(ctx):
    o = ctx.o; hb = o.sub("head")
    d = {"length": 0.72, "grip_at": 0.2, "reach": 0.3, "radius": 0.0155, "taper": 0.0}
    sh = pole.make_shaft(ctx, o, d); pole.butt(ctx, o, sh)
    L = sh["L"]; st = hb("style", "flanged"); R = hb("radius", 0.05); m = hb("material", "iron"); a_c = L + R * 0.55
    ctx.lathe([(0.0155, L - 0.03), (0.022, L - 0.012), (0.024, L + 0.01), (0.017, L + 0.025)], hb("socket_material", "steel"), seg=14)
    if st == "flanged":
        n = hb("flanges", 7); Lh = hb("length", 0.2); a0 = L + 0.01
        core = [(0.0001, a0), (0.02, a0 + 0.012), (0.026, a0 + Lh * 0.5), (0.02, a0 + Lh - 0.02), (0.0001, a0 + Lh)]
        ctx.lathe(core, m, seg=12)
        prof = [(a0 + 0.012, 0.018), (a0 + Lh * 0.14, R * 0.7), (a0 + Lh * 0.34, R), (a0 + Lh * 0.62, R * 0.96), (a0 + Lh * 0.86, R * 0.55), (a0 + Lh - 0.012, 0.02)]
        for i in range(n):
            q = 2 * math.pi * i / n; d_ = ES * math.cos(q) + EU * math.sin(q); nrm = np.cross(EA, d_)
            ti = [0.0042 * (0.5 + 0.5 * min(r_ / R, 1.0) ** 0.5) for a, r_ in prof]
            inner = [A(a, 0, 0) + d_ * 0.016 for a, r_ in prof]; outer = [A(a, 0, 0) + d_ * r_ for a, r_ in prof]
            mids = [(x + y) / 2 for x, y in zip(inner, outer)]
            for sg in (1, -1):
                ctx.grid([[inner[k] + nrm * sg * ti[k], outer[k] + nrm * sg * ti[k] * 0.35] for k in range(len(prof))], m, mids)
            ctx.grid([[outer[k] + nrm * ti[k] * 0.35, outer[k] - nrm * ti[k] * 0.35] for k in range(len(prof))], m, mids)
        tipa = a0 + Lh
    elif st == "ball":
        ctx.ball(A(a_c), R, m, 20, 12); parts.band(ctx, a_c - 0.006, R * 0.9, 0.012, hb("band_material", "trim"), bulge=1.05) if False else None
        ctx.ring(A(a_c), EU, R * 1.0, 0.005, hb("band_material", "trim"), 32, 6)
        tipa = a_c + R
    elif st == "star":
        ctx.ball(A(a_c), R, m, 20, 12)
        studs(ctx, A(a_c), R, hb("spikes", 18), 0.012, hb("spike_length", 0.05), hb("spike_material", "steel"), skip=lambda p: p[0] < -0.75)
        tipa = a_c + R + hb("spike_length", 0.05)
    elif st == "pear":
        ctx.lathe([(0.001, L), (0.02, L + 0.01), (R * 0.75, L + R * 0.8), (R, L + R * 1.5), (R * 0.88, L + R * 2.2), (R * 0.45, L + R * 2.7), (0.001, L + R * 2.85)], m, seg=hb("ribs", 8) * 3, lobes=(hb("ribs", 8), 0.1))
        tipa = L + R * 2.85
    else:
        raise ValueError(f"unknown mace style {st}")
    pole.tassel_pennant(ctx, o, sh, L - 0.05)
    ctx.socket("grip_l", A(sh["reach"])); ctx.socket("grip_r", A(0)); ctx.socket("head", A(tipa - R)); ctx.socket("butt", A(-sh["grip_at"])); ctx.sockets["tip"] = ctx.G(A(tipa))
    ctx.tips = (A(L), A(tipa))
    ctx.info.update({"reach": sh["reach"], "two_hand": False, "grip_r": sh["rf"](sh["grip_at"]), "hit_center": ctx.G(A(tipa - R)), "hit_radius": round(R, 3)})


def build_rod(ctx):
    """Square-section iron rod (jian): tapered, with ridges and a hand guard."""
    o = ctx.o; rb = o.sub("rod"); g = o.sub("grip")
    Lr = rb("length", 0.78); sec = rb("section", "square"); r0 = rb("radius", 0.022); r1 = rb("tip_radius", 0.014)
    seg, crisp, phase = pole.SECTIONS[sec]
    Lg = g("length", 0.2); a0 = -0.075; a1 = a0 + Lg
    r = parts.grip(ctx, g, a0, a1, body="wood", sx=1.0)
    parts.pommel(ctx, o.sub("pommel"), a0, r)
    gd = o.sub("guard")
    af = parts.guard(ctx, gd, a1, r, r) if gd("type", "ring") != "none" else a1
    m = rb("material", "iron"); n = 10; ts = np.linspace(0, 1, n)
    path = [A(af - 0.01 + Lr * t) for t in ts]
    rad = [r0 * (1 - (1 - r1 / r0) * t ** 0.9) for t in ts]
    ctx.tube(path, rad, m, seg, crisp=crisp, phase=phase, up=EU, cap=(False, True))
    nr = rb("ridges", 4)
    for i in range(nr):
        t = (i + 1) / (nr + 1); a = af - 0.01 + Lr * t * 0.9; rr = r0 * (1 - (1 - r1 / r0) * t ** 0.9)
        ctx.tube([A(a - 0.006), A(a + 0.006)], rr * 1.25, rb("ridge_material", "steel"), seg, crisp=crisp, phase=phase, up=EU, cap=(True, True))
    if rb("tip", "pyramid") == "spike":
        ctx.lathe([(r1 * 1.1, af - 0.01 + Lr), (r1 * 0.8, af - 0.01 + Lr + 0.03), (0.001, af - 0.01 + Lr + 0.1)], rb("tip_material", "steel"), seg=8)
    if rb("tip", "pyramid") == "ball":
        ctx.ball(A(af - 0.01 + Lr + 0.012), r1 * 1.3, rb("tip_material", "steel"), 10, 6)
    ta = o.sub("tassel")
    if ta("at", "pommel") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.05), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.24), width=tuple(ta("width", [0.012, 0.05])))
    two = False
    reach = 0.1
    ctx.socket("grip_l", A(reach)); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(A(af - 0.01 + Lr))
    ctx.tips = (A(af + Lr * 0.25), A(af + Lr))
    ctx.info.update({"reach": reach, "two_hand": False, "grip_r": r})


def build_whip(ctx):
    o = ctx.o; wb = o.sub("whip"); g = o.sub("grip")
    Lw = wb("length", 0.95); n = wb("segments", 11); r0 = wb("radius", 0.021); r1 = wb("tip_radius", 0.011); sec = wb("section", "round")
    bend = math.radians(wb("bend", 18.0)); m = wb("material", "iron"); jm = wb("joint_material", "steel")
    Lg = g("length", 0.22); a0 = -0.085; a1 = a0 + Lg
    r = parts.grip(ctx, g, a0, a1, body="wood", sx=1.0)
    parts.pommel(ctx, o.sub("pommel"), a0, r)
    gd = o.sub("guard"); af = parts.guard(ctx, gd, a1, r, r) if gd("type", "disc") != "none" else a1
    # centre line: an arc in the a-u plane (bend = total turn), segments are straight bars with ball / collar joints
    seg, crisp, phase = pole.SECTIONS[sec]
    pos = A(af + 0.005); ang = 0.0; pts = [pos.copy()]
    seglen = Lw / n
    for i in range(n):
        t = i / (n - 1); ang_i = bend * (t ** 1.6) * (wb("curl", 1.0)); d = np.array([math.cos(ang_i), 0, -math.sin(ang_i)])
        pos = pos + d * seglen; pts.append(pos.copy())
    for i in range(n):
        t = i / (n - 1); rr = r0 * (1 - (1 - r1 / r0) * t); rr2 = r0 * (1 - (1 - r1 / r0) * (t + 1 / (n - 1)))
        p0, p1 = pts[i], pts[i + 1]; d = unit(p1 - p0)
        ctx.tube([p0 + d * rr * 0.55, p1 - d * rr2 * 0.55], [rr, rr2], m, seg, crisp=crisp, phase=phase, up=EU, cap=(True, True))
        jr = rr2 * 1.18
        ctx.ball(p1, jr, jm, 10, 7, (1, 1, 1))
    ctx.lathe([(r0 * 0.5, 0), (r1 * 0.9, 0.025), (0.001, 0.06)], jm, at=pts[-1], axis=unit(pts[-1] - pts[-2]), seg=8)
    ta = o.sub("tassel")
    if ta("at", "pommel") != "none":
        parts.tassel_knot(ctx, A(a0 - 0.05), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.24), width=tuple(ta("width", [0.012, 0.05])))
    ctx.socket("grip_l", A(0.1)); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(pts[-1])
    ctx.tips = (pts[2], pts[-1] + unit(pts[-1] - pts[-2]) * 0.06)
    ctx.info.update({"reach": 0.1, "two_hand": False, "grip_r": r})


def build_chain(ctx):
    """Sectional staff: n staff sections joined by short chains (shown straight, or bent by `bend` degrees per joint)."""
    o = ctx.o; cb = o.sub("sections")
    n = cb("count", 3); sl = cb("length", 0.62); r0 = parts.clamp_grip(cb("radius", 0.0155)); jl = cb("joint_length", 0.12)
    bend = math.radians(cb("bend", 0.0)); sm = cb("material", "wood"); cm = cb("cap_material", "steel")
    sec = cb("section", "round"); seg, crisp, phase = pole.SECTIONS[sec]
    pos = A(0.0); d = EA.copy(); tot = []
    ctx.A0 = cb("grip_at", 0.3)
    for i in range(n):
        p1 = pos + d * sl
        ctx.tube([pos, p1], r0 * (1.0 if i < n - 1 else 0.92), sm, seg, crisp=crisp, phase=phase, up=EU, cap=(False, False))
        if i == 0 or i == n - 1:
            pass
        # wraps in the grip zone of the first section and the last one
        wz = cb("wrap", "rings")
        if wz != "none" and i in (0, n - 1):
            lo = 0.1; hi = sl - 0.1
            if i == 0: pole.wrap_zone(ctx, wz, lo, hi, lambda a: r0, cb("wrap_material", "wrap"), 0.0135, 0.0014)
        # end caps
        for e, dd in ((pos, 1), (p1, -1)):
            ctx.lathe([(r0 * 1.0, 0.0), (r0 * 1.3, 0.006), (r0 * 1.3, 0.03), (r0 * 1.05, 0.04)], cm, at=e, axis=d * dd, seg=14)
        if i < n - 1:
            q = p1 + d * jl
            # chain between
            c0 = p1 + d * 0.0; links = max(int(jl / 0.0165), 2)
            for k in range(links):
                c = p1 + d * (jl * (k + 0.5) / links); nrm = ES if k % 2 == 0 else EU
                dd = EU if nrm is ES else ES
                ring = [c + (d * math.cos(t) + dd * math.sin(t)) * 0.0105 for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
                ctx.tube(ring, 0.0032, cm, 5, closed=True, up=nrm)
            ctx.ring(p1 + d * 0.012, ES, 0.0105, 0.004, cm, 12, 5)
            d = rot_about(d, ES, bend); pos = p1 + d * 0.0 + (q - p1) * 0 + d * jl
            # the next section starts after the chain: rotate about the joint
            pos = p1 + EA * 0 + d * jl
        tot.append(p1)
    ta = o.sub("tassel")
    ctx.socket("grip_l", A(cb("reach", 0.5))); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(tot[-1])
    ctx.tips = (tot[-2] if n > 1 else A(0), tot[-1])
    ctx.info.update({"reach": cb("reach", 0.5), "two_hand": True, "grip_r": r0})


def build_sticks(ctx):
    o = ctx.o; hb = o.sub("head"); g = o.sub("grip")
    Lh = o.sub("stick")("length", 0.42); r = parts.clamp_grip(o.sub("stick")("radius", 0.0135))
    ctx.A0 = o.sub("stick")("grip_at", 0.1)
    m = o.sub("stick")("material", "lacquer"); L = Lh
    ctx.tube([A(0), A(L * 0.5), A(L)], [r * 0.95, r * 1.05, r * 0.7], m, 24, cap=(True, False))
    pole.wrap_zone(ctx, g("wrap", "rings"), 0.03, 0.15, lambda a: r * 0.97, g("wrap_material", "wrap"), 0.0125, 0.0013)
    # butt cap and wrist loop
    ctx.lathe([(r * 1.2, 0.012), (r * 1.4, 0.0), (r * 0.9, -0.014), (0.001, -0.022)], g("cap_material", "trim"), seg=12)
    ctx.ring(A(-0.012, 0, -0.016), ES, 0.016, 0.0035, g("cord_material", "wrap"), 16, 5)
    st = hb("style", "ball"); hm = hb("material", "trim"); R = hb("radius", 0.032)
    if st == "ball":
        ctx.ball(A(L + R * 0.8), R, hm, 28, 16)
        ctx.lathe([(r * 0.7, L - 0.02), (R * 0.5, L + 0.008), (R * 0.4, L + 0.02)], hb("neck_material", "trim"), seg=20)
    elif st == "mushroom":
        ctx.lathe([(r * 0.7, L - 0.02), (R * 0.6, L + 0.006), (R * 1.02, L + R * 0.5), (R * 0.9, L + R * 1.2), (R * 0.4, L + R * 1.6), (0.001, L + R * 1.7)], hm, seg=20)
    elif st == "spiked":
        ctx.ball(A(L + R * 0.8), R, hm, 14, 9); studs(ctx, A(L + R * 0.8), R, 14, 0.009, 0.026, hb("spike_material", "steel"), skip=lambda p: p[0] < -0.6)
    elif st == "drum":
        ctx.lathe([(r * 0.7, L - 0.02), (R * 0.4, L - 0.0), (R * 1.0, L + 0.014), (R * 1.05, L + 0.03), (R * 1.05, L + R * 1.4), (R * 0.95, L + R * 1.55), (0.001, L + R * 1.6)], hm, seg=20)
    elif st == "lotus":
        ornaments.lotus_bud(ctx, A(L - 0.01), EA, R * 0.9, hm)
    else:
        raise ValueError(f"unknown stick head {st}")
    ctx.socket("grip_l", A(0.12)); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(A(L + R * 1.6))
    ctx.tips = (A(L - 0.05), A(L + R * 1.7))
    ctx.info.update({"reach": 0.12, "two_hand": False, "grip_r": r})


def build_club(ctx):
    """Wolf-tooth club: tapered wooden (or iron) bat with studs / spikes and metal bands."""
    o = ctx.o; cb = o.sub("club"); g = o.sub("grip")
    L = cb("length", 0.95); R = cb("radius", 0.05); m = cb("material", "wood"); r0 = parts.clamp_grip(cb("grip_radius", 0.0155))
    ctx.A0 = cb("grip_at", 0.14)
    ts = np.linspace(0, 1, 16)
    prof = lambda t: r0 * 0.9 + (R - r0 * 0.9) * (ss(0.30, 1.0, t) ** 1.2) * (1 - 0.18 * ss(0.92, 1.0, t))
    path = [A(L * t) for t in ts]
    ctx.tube(path, [prof(t) for t in ts], m, cb("facets", 16), crisp=cb("faceted", False), cap=(True, True), up=EU)
    pole.wrap_zone(ctx, g("wrap", "rings"), 0.03, 0.28, lambda a: prof(a / L), g("wrap_material", "wrap"), 0.0135, 0.0014)
    ctx.lathe([(r0 * 1.3, 0.025), (r0 * 1.5, 0.0), (r0 * 1.0, -0.02), (0.001, -0.05)], cb("cap_material", "steel"), seg=12)
    sp = cb("spikes", 26); sk = cb("spike_length", 0.04); stm = cb("spike_material", "steel")
    rng = ctx.rng
    for i in range(sp):
        t = 0.52 + 0.46 * (i // 6) / max(sp // 6, 1) + 0.02 * ((i % 2) - 0.5)
        q = 2 * math.pi * (i % 6) / 6 + (i // 6) * math.pi / 6
        d = ES * math.cos(q) + EU * math.sin(q); rr = prof(min(t, 0.98)); a = L * min(t, 0.98)
        ctx.lathe([(0.0115, 0), (0.007, sk * 0.45), (0.0008, sk)], stm, at=A(a) + d * rr * 0.92, axis=d, seg=6)
    nb = cb("bands", 3)
    for i in range(nb):
        t = 0.34 + 0.62 * i / max(nb - 1, 1) if nb > 1 else 0.5
        parts.band(ctx, L * min(t, 0.96), prof(min(t, 0.96)), 0.018, cb("band_material", "steel"), bulge=1.06)
    ctx.lathe([(prof(1.0) * 0.92, L - 0.004), (prof(1.0) * 0.6, L + 0.02), (0.001, L + cb("tip_spike", 0.08))], stm, seg=10)
    ta = o.sub("tassel")
    if ta("at", "none") != "none":
        parts.tassel_knot(ctx, A(0.0, 0, -0.012), -EA, ta("material", "tassel"), 1.0, mode=ta("mode", "socket"), length=ta("length", 0.24), width=tuple(ta("width", [0.012, 0.05])))
    ctx.socket("grip_l", A(cb("reach", 0.3))); ctx.socket("grip_r", A(0)); ctx.sockets["tip"] = ctx.G(A(L + 0.08)); ctx.socket("head", A(L * 0.8))
    ctx.tips = (A(L * 0.5), A(L + 0.08))
    ctx.info.update({"reach": cb("reach", 0.3), "two_hand": True, "grip_r": r0, "hit_center": ctx.G(A(L * 0.82)), "hit_radius": round(R, 3)})


TYPES = {"hammer": build_hammer, "mace": build_mace, "rod": build_rod, "whip": build_whip, "chain": build_chain, "sticks": build_sticks, "club": build_club}

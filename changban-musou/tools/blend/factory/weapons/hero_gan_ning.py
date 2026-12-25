"""Gan Ning: Chain Flying Claw (type `flying_claw`).  Picked up by weapons/__init__.py (any hero_*.py with a TYPES dict).

What the mesh shows (the engine draws the rest of the 4 m chain as an fx line): a leather-and-cord wrapped haft with two hand zones (right palm at a = 0,
left palm at a = `reach`), a bronze grip ring between them, a weighted bronze pear pommel with a brocade tassel, an iron eye, a length of flat-bar iron
chain (links alternate in two planes) with small bronze crotal bells hung round it, an iron swivel, and the four-tined iron claw: the tines leave a cast
hub, flare outward and curl back inwards like a grapple.  A big bell hangs behind the hub, a pearl (`glow`) sits in the claw's palm.
Frame (core.py): a = along the weapon (Godot +Z), s = side (+X), u = up (+Y); origin = right palm.  Tines at 45, 135, 225, 315 degrees round the axis.

Model block (every key is read, a typo prints WARN):
  haft    {rear -0.095, front 0.335, reach 0.24, radius 0.0155, ring_at 0.12, ring_radius 0.027}
  pommel  {size 0.034, material bronze}
  tassel  {length 0.27, width [0.012, 0.055], size 1.0, mode socket}
  chain   {from 0.37, length 0.53, link 0.034, width 0.021, strap 0.0052, material steel}
  bells   {count 7, first 0.055 (from the chain start), spacing 0.068, radius 0.0165, material bronze, hub_bell 0.024}
  claw    {tine_length 0.245, spread 0.125, curl 0.040, tine_radius 0.0125, tine_tip 0.0016, hub_radius 0.031, material iron, pearl 0.0125}
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, perp, bezier
from . import parts


def radial(phi):
    return ES * math.cos(phi) + EU * math.sin(phi)


def link(ctx, c, long_h, wide_h, rad, flat, nrm, mat, n=10):
    """One flat-bar oval link centred at c: long axis along a, the loop lies in the plane normal to nrm."""
    side = EU if nrm is ES else ES
    pts = [c + EA * math.cos(t) * long_h + side * math.sin(t) * wide_h for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    ctx.tube(pts, rad, mat, 4, flat=flat, closed=True, up=nrm, crisp=True, phase=math.pi / 4)


def bell(ctx, base, d, r, mat, slit="iron", wire=0.013):
    """Crotal bell hanging at `base` (a point on the chain) in direction d: a wire loop, a round bronze body, a dark slit band."""
    d = unit(d); loop_c = base + d * (wire * 0.5)
    ctx.ring(loop_c, perp(d, ES), wire * 0.5, 0.0019, mat, 8, 4)
    c = base + d * (wire + r * 0.92)
    # body: lathe along d, slightly flattened towards the mouth
    prof = [(0.0035, -r * 0.98), (r * 0.55, -r * 0.84), (r * 0.9, -r * 0.45), (r, 0.0), (r * 0.93, r * 0.45), (r * 0.74, r * 0.82), (r * 0.42, r * 1.02), (0.001, r * 1.05)]
    ctx.lathe(prof, mat, at=c, axis=d, seg=10)
    # slit: a dark band across the lower third and a small dark disc at the mouth
    ctx.lathe([(r * 0.935, r * 0.40), (r * 0.955, r * 0.46), (r * 0.935, r * 0.52)], slit, at=c, axis=d, seg=10)
    ctx.lathe([(0.0, r * 1.045), (r * 0.17, r * 1.03), (r * 0.17, r * 1.0), (0.0, r * 0.99)], slit, at=c, axis=d, seg=8)


def build_flying_claw(ctx):
    o = ctx.o
    hf = o.sub("haft"); pm = o.sub("pommel"); ta = o.sub("tassel"); ch = o.sub("chain"); bl = o.sub("bells"); cl = o.sub("claw")
    # ------------------------------------------------------------------ haft: leather body, cord wraps on both hand zones, grip ring between
    r = parts.clamp_grip(hf("radius", 0.0155)); a0 = hf("rear", -0.095); a1 = hf("front", 0.335); reach = hf("reach", 0.24)
    a_ring = hf("ring_at", 0.12); R_ring = hf("ring_radius", 0.027)
    ctx.lathe([(r * 0.8, a0), (r, a0 + 0.012), (r, a1 - 0.012), (r * 0.8, a1)], "leather", seg=16, sx=0.92)
    for z0, z1 in ((a0 + 0.016, a_ring - 0.022), (a_ring + 0.022, a1 - 0.016)):
        parts.spiral_wrap(ctx, z0, z1, r * 0.995, 0.0135, 0.0017, "wrap", 10, 4, 0.92, False)
    ctx.grip_zone(a0, a_ring, r); ctx.grip_zone(a_ring, a1, r)
    # bronze grip ring: a torus round the haft with two collars
    ctx.ring(A(a_ring), EA, R_ring, 0.0062, "bronze", 22, 6)
    for da in (-0.0135, 0.0135):
        ctx.lathe([(r * 1.0, a_ring + da - 0.006), (r * 1.22, a_ring + da - 0.003), (r * 1.22, a_ring + da + 0.003), (r * 1.0, a_ring + da + 0.006)], "bronze", seg=16, sx=0.92)
    # four small studs join the ring to the haft (spokes)
    for k in range(4):
        d = radial(math.pi / 4 + k * math.pi / 2)
        ctx.tube([A(a_ring) + d * r * 1.1, A(a_ring) + d * (R_ring - 0.004)], 0.0032, "bronze", 6)
    # front cap (iron) and eye
    ctx.lathe([(r * 0.95, a1 - 0.016), (r * 1.3, a1 - 0.010), (r * 1.4, a1 - 0.002), (r * 1.1, a1 + 0.012), (r * 0.7, a1 + 0.020)], "iron", seg=16, sx=0.92)
    eye_a = a1 + 0.036
    ctx.ring(A(eye_a), EU, 0.0165, 0.0042, "iron", 18, 6)
    # ------------------------------------------------------------------ weighted pommel with tassel
    s = pm("size", 0.034); pmat = pm("material", "bronze")
    ctx.lathe([(r * 0.95, a0), (s * 0.62, a0 - s * 0.28), (s * 1.0, a0 - s * 0.95), (s * 1.02, a0 - s * 1.5), (s * 0.78, a0 - s * 2.1), (s * 0.38, a0 - s * 2.55), (0.002, a0 - s * 2.7)], pmat, seg=20, sx=0.95)
    ctx.ring(A(a0 - s * 1.28), EA, s * 1.02, 0.0042, "iron", 24, 6)
    ctx.ring(A(a0 - s * 2.62, 0, -0.004), ES, 0.0105, 0.0026, "iron", 14, 5)
    parts.tassel_knot(ctx, A(a0 - s * 2.62, 0, -0.016), -EU, "tassel", ta("size", 1.0), mode=ta("mode", "socket"), length=ta("length", 0.27), width=tuple(ta("width", [0.012, 0.055])))
    # ------------------------------------------------------------------ chain: flat-bar links alternating in two planes
    c0 = ch("from", 0.37); L = ch("length", 0.53); lk = ch("link", 0.040); wd = ch("width", 0.026); st = ch("strap", 0.0064); cm = ch("material", "steel")
    pitch = lk - 0.0042; n = max(int(L / pitch), 2); step = L / n
    for i in range(n):
        link(ctx, A(c0 + step * (i + 0.5)), lk * 0.5 - 0.002, wd * 0.5 - 0.002, st, (1.0, 0.5), ES if i % 2 == 0 else EU, cm)
    chain_end = c0 + L
    # ------------------------------------------------------------------ bells along the chain
    nb = int(bl("count", 7)); b0 = bl("first", 0.055); bs = bl("spacing", 0.068); br = bl("radius", 0.0205); bm = bl("material", "bronze")
    angs = [-95, -35, -150, -80, 10, -125, -55, -165, -20]
    for i in range(nb):
        a = c0 + b0 + bs * i
        d = radial(math.radians(angs[i % len(angs)]))
        bell(ctx, A(a) + d * (wd * 0.5), d, br, bm)
    # ------------------------------------------------------------------ swivel, hub and the four tines
    hub_r = cl("hub_radius", 0.031); tl = cl("tine_length", 0.245); spread = cl("spread", 0.125); curl = cl("curl", 0.040)
    tr0 = cl("tine_radius", 0.0158); tr1 = cl("tine_tip", 0.0007); im = cl("material", "iron"); pearl = cl("pearl", 0.0125); hub_bell = cl("hub_bell", 0.028)
    sw = chain_end + 0.010
    ctx.ring(A(sw), ES, 0.0165, 0.0042, "steel", 18, 6)
    a_h = sw + 0.046                                                   # centre of the cast hub
    ctx.lathe([(0.009, a_h - 0.038), (0.019, a_h - 0.030), (0.027, a_h - 0.016), (hub_r, a_h - 0.002), (hub_r * 0.98, a_h + 0.014), (hub_r * 0.74, a_h + 0.030), (hub_r * 0.36, a_h + 0.040), (0.004, a_h + 0.044)], im, seg=20)
    ctx.lathe([(hub_r * 0.90, a_h - 0.020), (hub_r * 1.09, a_h - 0.016), (hub_r * 1.10, a_h - 0.008), (hub_r * 0.95, a_h - 0.004)], "bronze", seg=20)
    ctx.lathe([(hub_r * 0.90, a_h + 0.008), (hub_r * 1.05, a_h + 0.012), (hub_r * 1.05, a_h + 0.018), (hub_r * 0.84, a_h + 0.022)], "steel", seg=20)
    for k in range(4):
        phi = math.pi / 4 + k * math.pi / 2; d = radial(phi)
        # tine centre line: out and forward, then curling in; (a, r) bezier
        pa = bezier(np.array([0.0, 0.012]), np.array([0.07 * tl / 0.245, spread * 1.28]), np.array([0.185 * tl / 0.245, spread * 1.02]), np.array([tl, curl]), 12)
        path = [A(a_h - 0.004 + p[0]) + d * p[1] for p in pa]
        rad = [max(tr0 * (1.0 - i / 11.0) ** 0.72, tr1) for i in range(12)]
        ctx.tube(path, rad, im, 6, flat=(1.0, 0.86), cap=(False, True))
        # a bronze rivet on the hub at the root of each tine, a steel binding ring half way up
        ctx.ball(A(a_h + 0.004) + d * (hub_r * 0.92), 0.0058, "bronze", 8, 6)
        q = path[4]; ctx.ball(q, rad[4] * 1.2, "steel", 8, 6)
    # pearl of the claw (tier glow), set in a small cup, and the big hub bell hanging behind the hub from the swivel
    ctx.lathe([(0.0125, a_h + 0.036), (0.016, a_h + 0.044), (0.0125, a_h + 0.052), (0.004, a_h + 0.050)], "bronze", seg=14)
    ctx.ball(A(a_h + 0.062), pearl, "glow", 12, 8)
    bell(ctx, A(sw, 0, -0.0165), -EU, hub_bell, bm, wire=0.016)
    # ------------------------------------------------------------------ sockets, trail points, hit placement
    tip = a_h - 0.004 + tl
    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(reach)); ctx.socket("butt", A(a0 - s * 2.7)); ctx.socket("head", A(a_h + 0.06))
    ctx.sockets["tip"] = ctx.G(A(tip, 0, 0)); ctx.sockets["chain_end"] = ctx.G(A(chain_end)); ctx.sockets["claw"] = ctx.G(A(a_h))
    ctx.tips = (A(c0 + 0.15), A(tip))
    ctx.info.update({"reach": reach, "two_hand": True, "grip_r": r, "hit_center": ctx.G(A(a_h + 0.09)), "hit_radius": 0.14})


TYPES = {"flying_claw": build_flying_claw}

"""Zhen Ji: Long Dance Sleeves (one sleeve per hand).  Registered through the hero_*.py hook of weapons/__init__.py.

What is baked into the mesh: a silver cuff on the wrist, a row of silver weights and three pearls on it, a hand bar wrapped with silk
cord, and a short pleated silk frill that flares over the back of the hand (it sways in the shader like the cloth of a banner).
The long sleeve itself is NOT baked: it is one `cloth` entry of kind "ribbon" (header `cloth`), pinned on the lower rim of the frill.
fighter_body.gd simulates every weapon cloth except kinds "pennant" and "banner", and builds ribbon grids with rows = clamp(len / 0.08 + 1, 4, 7)
and columns = number of pins (2-6), so a long strip needs 4 pins and gets 7 rows.
Frame: origin = right palm, +a (Godot +Z) = direction of the fingers, +u up, +s the weapon's left.  The mesh is about 0.45 m long; the trail
points `tips` run along the hand axis from the frill rim to 0.9 m, so that the water trail sweeps where the sleeve flies.
"""
import math
import numpy as np
from .core import A, EA, ES, EU, ss
from . import parts


def hem_a(q, a1, droop, waves, depth):
    """Length of the frill at angle q (q = -pi/2 is the lower side, which hangs longer)."""
    return a1 + droop * max(0.0, -math.sin(q)) ** 1.4 + depth * math.cos(waves * q + 0.4)


def frill_point(t, q, a0, a1, r0, r1, droop, waves, depth, ripple, sag):
    a = a0 + (hem_a(q, a1, droop, waves, depth) - a0) * t ** 0.95
    r = (r0 + (r1 - r0) * ss(0.0, 1.0, t) ** 0.8) * (1.0 + ripple * math.cos(waves * q + 0.4) * ss(0.15, 1.0, t))
    return A(a, r * math.cos(q), r * math.sin(q) - sag * ss(0.3, 1.0, t))


def build_sleeves(ctx):
    o = ctx.o
    cb = o.sub("cuff"); fb = o.sub("frill"); g = o.sub("grip"); cl = o.sub("cloth"); tp = o.sub("tips")
    # ---- hand bar (the fist closes around it), silver with a spiral of silk cord
    r = parts.clamp_grip(g("radius", 0.0145))
    parts.grip(ctx, g, -0.06, 0.07, body="silver", sx=1.0)
    # ---- silver cuff on the wrist with a front lip, three pearls and a row of weights on the rim
    c0, c1, cr = cb("a0", -0.175), cb("a1", -0.078), cb("radius", 0.056)
    ctx.lathe([(cr * 0.86, c0), (cr * 0.98, c0 + 0.006), (cr, c0 + 0.016), (cr * 0.96, (c0 + c1) * 0.5), (cr, c1 - 0.014), (cr * 1.12, c1 - 0.006),
               (cr * 1.12, c1 + 0.004), (cr * 0.92, c1 + 0.008)], "silver", seg=32)
    for i in range(int(cb("pearls", 3))):
        q = 2 * math.pi * i / max(int(cb("pearls", 3)), 1) + 0.5
        ctx.ball(A((c0 + c1) * 0.5, math.cos(q) * cr * 1.02, math.sin(q) * cr * 1.02), 0.0085, "glow", 10, 7)
    nw = int(cb("weights", 11)); wr = cb("weight_radius", 0.0085)
    for i in range(nw):
        q = 2 * math.pi * (i + 0.5) / nw
        ctx.ball(A(c1 + 0.012, math.cos(q) * cr * 1.12, math.sin(q) * cr * 1.12), wr, "silver", 10, 7)
    # ---- pleated silk frill: grid over (stations along a, angle), lower side longer, wavy hem
    fl = fb("length", 0.30); r0 = fb("r0", 0.064); r1 = fb("r1", 0.150); waves = int(fb("waves", 9)); depth = fb("wave_depth", 0.018)
    droop = fb("droop", 0.10); ripple = fb("ripple", 0.09); sag = fb("sag", 0.03); fm = fb("material", "cloth"); tm = fb("trim", "cloth_trim")
    a0 = c1 + 0.004; a1 = a0 + fl
    qs = np.linspace(-math.pi, math.pi, 4 * waves * 2 + 1); ts = np.linspace(0.0, 1.0, 16)
    rows = [[frill_point(t, q, a0, a1, r0, r1, droop, waves, depth, ripple, sag) for q in qs] for t in ts]
    ctx.grid(rows, fm, "row")
    hem = [frill_point(1.0, q, a0, a1, r0, r1, droop, waves, depth, ripple, sag) for q in qs[:-1]]
    ctx.tube(hem, 0.0042, tm, 6, closed=True)
    # tiny silver weights sewn into the hem (every second wave crest)
    for i in range(0, len(hem), 4):
        p = hem[i] + EA * 0.004
        ctx.ball(p, 0.0065, "silver", 8, 6)
    # ---- the sleeve cloth: 4 pins on the lower rim of the frill, ribbon kind (simulated by the engine)
    n = int(cl("pins", 4)); half = cl("spread", 0.55); L = cl("len", 1.95); wd = cl("width", [0.30, 0.50])
    pins = []
    for k in range(n):
        q = -math.pi / 2 - half + 2 * half * k / max(n - 1, 1)
        p = frill_point(0.97, q, a0, a1, r0, r1, droop, waves, depth, 0.0, sag)
        pins.append(ctx.G(p))
    ctx.cloth.append({"kind": cl("kind", "ribbon"), "bone": "", "pins": pins, "len": round(float(L) * ctx.scale, 3),
                      "width": [round(float(wd[0]) * ctx.scale, 3), round(float(wd[1]) * ctx.scale, 3)], "material": cl("material", "cloth"),
                      "drag": cl("drag", 0.985), "weight": cl("weight", 5.0), "gpu": False})
    # ---- sockets, trail points, hit placement
    t0 = tp("base", 0.28); t1 = tp("tip", 0.92)
    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.0)); ctx.sockets["tip"] = ctx.G(A(t1)); ctx.sockets["cuff"] = ctx.G(A(c1))
    ctx.tips = (A(t0, 0, -0.02), A(t1, 0, -0.02))
    ctx.info.update({"reach": 0.0, "two_hand": False, "grip_r": r, "hit_center": ctx.G(A(0.55)), "hit_radius": 0.6})


TYPES = {"sleeves": build_sleeves}

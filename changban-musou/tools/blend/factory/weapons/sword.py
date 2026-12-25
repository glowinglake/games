"""jian (straight double-edged sword) and dao (single-edged saber) with all their blade styles, guards, pommels and grips."""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp, merge
from . import blades, parts, ornaments

BLADE_STYLES = {
    # ---- jian (double edge)
    "jian": {"edge": "double", "length": 0.86, "width": 0.021, "shape": "straight", "taper": 0.06, "tip": "point", "tip_len": 0.085, "thick": 0.0042,
             "fullers": [{"from": 0.04, "to": 0.74, "width": 0.17, "depth": 0.5}], "flat": 0.0},
    "slim": {"edge": "double", "length": 0.94, "width": 0.0155, "shape": "parallel", "taper": 0.12, "tip": "needle", "tip_len": 0.12, "thick": 0.0036, "flat": 0.0},
    "leaf": {"edge": "double", "length": 0.78, "width": 0.027, "shape": "leaf", "tip": "leaf", "tip_len": 0.10, "thick": 0.0048,
             "fullers": [{"from": 0.06, "to": 0.66, "width": 0.14, "depth": 0.45}], "flat": 0.0},
    "broad": {"edge": "double", "length": 0.80, "width": 0.031, "shape": "broad", "tip": "point", "tip_len": 0.09, "thick": 0.0056, "flat": 0.25,
              "fullers": [{"from": 0.03, "to": 0.7, "width": 0.14, "depth": 0.5, "at": 0.62}, {"from": 0.03, "to": 0.7, "width": 0.14, "depth": 0.5, "at": 0.38}]},
    "flame": {"edge": "double", "length": 0.84, "width": 0.019, "shape": "straight", "taper": 0.1, "tip": "needle", "tip_len": 0.10, "thick": 0.004,
              "wave": {"n": 4, "amp": 0.0085}, "flat": 0.0},
    "short": {"edge": "double", "length": 0.52, "width": 0.021, "shape": "straight", "taper": 0.12, "tip": "point", "tip_len": 0.07, "thick": 0.0042,
              "fullers": [{"from": 0.05, "to": 0.7, "width": 0.16, "depth": 0.45}], "flat": 0.0},
    "ridge": {"edge": "double", "length": 0.88, "width": 0.0195, "shape": "straight", "taper": 0.07, "tip": "point", "tip_len": 0.07, "thick": 0.0046, "flat": 0.0},
    "hexa": {"edge": "double", "length": 0.88, "width": 0.0215, "shape": "parallel", "taper": 0.16, "tip": "round", "tip_len": 0.06, "thick": 0.0052, "flat": 0.32,
             "fullers": [{"from": 0.04, "to": 0.64, "width": 0.12, "depth": 0.5}]},
    # ---- dao (single edge): back (spine) side = W+ (top)
    "willow": {"edge": "single", "length": 0.78, "width": 0.0195, "back": 0.38, "shape": "willow", "curve": 0.045, "curve_at": 0.15, "tip": "clip", "tip_len": 0.12,
               "thick": 0.0048, "ridge": 0.62, "flat": 0.1, "fullers": [{"from": 0.05, "to": 0.58, "width": 0.11, "depth": 0.55, "at": 0.7}]},
    "dadao": {"edge": "single", "length": 0.70, "width": 0.034, "back": 0.34, "shape": "broad", "curve": 0.03, "curve_at": 0.2, "tip": "angle", "tip_len": 0.15,
              "thick": 0.0062, "ridge": 0.6, "flat": 0.14},
    "saber": {"edge": "single", "length": 0.80, "width": 0.0255, "back": 0.4, "shape": "flare", "curve": 0.075, "curve_at": 0.08, "tip": "clip", "tip_len": 0.10,
              "thick": 0.0052, "ridge": 0.64, "flat": 0.08},
    "ox": {"edge": "single", "length": 0.82, "width": 0.0255, "back": 0.36, "shape": "heavy", "curve": 0.04, "curve_at": 0.2, "tip": "round", "tip_len": 0.13,
           "thick": 0.0058, "ridge": 0.6, "flat": 0.12, "teeth": {"n": 5, "depth": 0.006, "from": 0.35, "to": 0.88, "shape": "scallop"}},
    "tang": {"edge": "single", "length": 0.92, "width": 0.0225, "back": 0.42, "shape": "parallel", "curve": 0.012, "curve_at": 0.3, "tip": "clip", "tip_len": 0.07,
             "thick": 0.0052, "ridge": 0.58, "flat": 0.06},
    "great": {"edge": "single", "length": 1.0, "width": 0.0315, "back": 0.33, "shape": "heavy", "curve": 0.055, "curve_at": 0.1, "tip": "clip", "tip_len": 0.16,
              "thick": 0.0068, "ridge": 0.62, "flat": 0.16},
    "ring": {"edge": "single", "length": 0.72, "width": 0.0305, "back": 0.34, "shape": "broad", "curve": 0.02, "curve_at": 0.2, "tip": "angle", "tip_len": 0.14,
             "thick": 0.0062, "ridge": 0.6, "flat": 0.12},
    "hook": {"edge": "single", "length": 0.76, "width": 0.0205, "back": 0.4, "shape": "parallel", "curve": 0.01, "curve_at": 0.3, "tip": "needle", "tip_len": 0.14,
             "thick": 0.0048, "ridge": 0.6, "flat": 0.08, "hook": 0.07},
    "dagger": {"edge": "double", "length": 0.30, "width": 0.0165, "shape": "leaf", "tip": "needle", "tip_len": 0.09, "thick": 0.0034, "flat": 0.0},
    "sickle": {"edge": "single", "length": 0.34, "width": 0.0185, "back": 0.4, "shape": "parallel", "curve": -0.13, "curve_at": 0.0, "tip": "needle", "tip_len": 0.12,
               "thick": 0.0042, "ridge": 0.6, "flat": 0.05},
    "cleaver": {"edge": "single", "length": 0.52, "width": 0.045, "back": 0.25, "shape": "flare", "curve": 0.012, "curve_at": 0.3, "tip": "hatchet", "tip_len": 0.07,
                "thick": 0.0068, "ridge": 0.55, "flat": 0.2},
    "saw": {"edge": "single", "length": 0.78, "width": 0.025, "back": 0.4, "shape": "flare", "curve": 0.05, "curve_at": 0.1, "tip": "clip", "tip_len": 0.11,
            "thick": 0.0052, "ridge": 0.62, "flat": 0.1, "teeth": {"n": 8, "depth": 0.0095, "from": 0.2, "to": 0.88, "shape": "saw"}},
}


def build(ctx, kind):
    o = ctx.o
    b = o.sub_style("blade", BLADE_STYLES, {"jian": "jian", "dao": "willow", "dagger": "dagger", "sickle": "sickle"}[kind])
    g = o.sub("grip"); gd = o.sub("guard"); pm = o.sub("pommel"); ta = o.sub("tassel")
    Lg = g("length", {"jian": 0.19, "dao": 0.21, "dagger": 0.12, "sickle": 0.17}[kind])
    palm_at = g("palm_at", min(0.45 * Lg, 0.085))
    a0 = -palm_at; a1 = a0 + Lg
    r = parts.grip(ctx, g, a0, a1, body="lacquer" if kind == "jian" else "wood", sx=g("oval", 0.85))
    bw = b("width", 0.021); bt = b("thick", 0.0045)
    af = parts.guard(ctx, gd, a1, bw, bt)
    a_rear = parts.pommel(ctx, pm, a0, r)
    root = af - 0.01
    info = blades.blade_from_options(ctx, b, root, "blade")
    L = b("length", 0.85)
    # collar between guard and blade (habaki / ricasso sleeve)
    if o.sub("collar")("type", "habaki" if kind == "dao" else "none") != "none":
        c = o.sub("collar"); cm = c("material", "trim"); cl = c("length", 0.03)
        w0 = float(info["wt"][0] + info["wb"][0]) / 2; t0 = float(info["th"][0])
        ctx.lathe([(w0 * 1.15, af - 0.003), (w0 * 1.28, af + 0.004), (w0 * 1.28, af + cl * 0.82), (w0 * 1.12, af + cl)], cm, seg=20, sx=max(t0 * 2.2 / (w0 * 1.28), 0.22), xd=ES)
    # spine rings (nine-ring dao)
    sr = o.sub("spine_rings")
    if sr.has("n"):
        n = sr("n", 5); R = sr("radius", 0.0115); rm = sr("material", "trim"); k0, k1 = sr("from", 0.25), sr("to", 0.85)
        P = info["P"]; wtop = info["wt"]
        for i in range(n):
            k = k0 + (k1 - k0) * (i / max(n - 1, 1)); j = int(np.argmin(abs(info["k"] - k)))
            ctx.ring(A(P[j, 0], 0, P[j, 1] + wtop[j] + R * 0.45), ES, R, R * 0.2, rm, 20, 6)
    # tassel
    tm = ta("mode", "socket")
    if ta("at", "none" if kind == "dao" else "pommel") != "none":
        pos = A(a_rear - 0.002, 0, 0) if ta("at", "pommel") == "pommel" else A(af - 0.01, 0, -bw * 0.0 - 0.045)
        parts.tassel_knot(ctx, pos, -EA if ta("at", "pommel") == "pommel" else -EU, ta("material", "tassel"), ta("size", 1.0), mode=tm, length=ta("length", 0.26), width=tuple(ta("width", [0.012, 0.055])))
    # sockets
    two = Lg >= 0.30
    reach = g("reach", max(0.095, Lg - palm_at - 0.06) if two else 0.10)
    ctx.socket("grip_l", A(reach)); ctx.socket("grip_r", A(0))
    ctx.socket("guard", A(a1)); ctx.socket("pommel", A(a_rear))
    base = info["P"][int(np.argmin(abs(info["k"] - 0.14)))]; tip = info["P"][-1]
    ctx.tips = (A(base[0], 0, base[1]), A(tip[0], 0, tip[1]))
    ctx.sockets["tip"] = ctx.G(A(tip[0], 0, tip[1]))
    ctx.info.update({"reach": reach, "two_hand": two, "grip_r": r, "a_min": a_rear, "a_max": float(tip[0])})

"""Generic blade solid: a lofted blade with real bevels, ridges, fullers, spine flats, curved or wavy centre line and notched edges.

solid() takes arrays, one entry per station along the blade:
    P  (n,2)  centre line in the plane given by `plane` (first two axes)       wt / wb  half widths towards W+ and W-
    th (n)    half thickness            st (n) spine (W+ side) half thickness, 0 = knife edge on both sides
The section is built from crisp facets (one grid per facet, so every bevel keeps a hard edge): a profile of (q, s) points with
q = 0 at the W- edge and q = 1 at the W+ edge.  `ridge` = q of the ridge / shinogi line, `flat` = width of the flat plateau around it.
Fullers are grooves: dicts {q, w, depth, ramp (n array), glow}.
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, curve, smooth

AX = {"a": EA, "s": ES, "u": EU}

SHAPES = {   # relative half width along the blade body (k = 0 at the base, 1 at the point)
    "straight": [[0, 1.0], [1, 0.74]],
    "parallel": [[0, 1.0], [1, 0.94]],
    "leaf": [[0, 0.78], [0.3, 1.0], [0.62, 1.08], [1, 0.74]],
    "willow": [[0, 0.70], [0.25, 0.92], [0.55, 1.08], [0.8, 1.04], [1, 0.82]],
    "broad": [[0, 0.82], [0.4, 0.92], [0.75, 1.12], [1, 1.22]],
    "heavy": [[0, 0.9], [0.5, 1.05], [0.85, 1.3], [1, 1.35]],
    "waist": [[0, 1.0], [0.35, 0.78], [0.7, 0.86], [1, 0.9]],
    "reverse": [[0, 0.7], [1, 1.1]],
    "flare": [[0, 0.85], [0.6, 0.95], [1, 1.25]],
}


def width_curve(shape, k, taper=0.0):
    pts = SHAPES[shape] if isinstance(shape, str) else shape
    g = curve(pts, k)
    return smooth(g, 1) * (1 - taper * k)


def tip_factors(x, kind):
    """x in 0..1 over the tip region (0 where the taper starts, 1 at the point) -> (factor at W+ edge, factor at W- edge, thickness factor)."""
    x = np.clip(x, 0, 1)
    if kind == "round":
        f = np.sqrt(np.clip(1 - x * x, 0, 1)); return f, f, f ** 0.7
    if kind == "needle":
        f = (1 - x) ** 1.7; return f, f, (1 - x) ** 1.1
    if kind == "leaf":
        f = (1 - x) ** 0.6; return f, f, (1 - x) ** 0.9
    if kind == "clip":
        return (1 - x) ** 2.4, (1 - x) ** 0.7, (1 - x) ** 0.9
    if kind == "angle":
        return (1 - x) ** 3.0, (1 - x) ** 0.55, (1 - x) ** 0.9
    if kind == "hatchet":       # square tip, the end is cut straight: width drops over the last bit only
        f = 1 - ss(0.82, 1.0, x); return f, f, np.maximum(f, 0.0001) ** 0.5
    f = 1 - x; return f, f, (1 - x) ** 0.9     # "point"


def stations(n, tip_start, extra=(), tip_n=8):
    """Station parameters 0..1: uniform on the body, dense in the tip region, plus the given extra knots."""
    body = np.linspace(0, tip_start, max(int(n), 2), endpoint=False)
    tip = tip_start + (1 - tip_start) * (1 - (1 - np.linspace(0, 1, tip_n + 1)) ** 1.35)
    k = np.unique(np.round(np.concatenate([body, tip, np.asarray(extra, float)]), 5))
    return k[(k >= 0) & (k <= 1)]


def teeth_knots(spec, L):
    """Extra station parameters for a notched edge; spec = dict(n, from, to)."""
    n = int(spec.get("n", 6)); k0 = spec.get("from", 0.3); k1 = spec.get("to", 0.9)
    out = []
    for i in range(n):
        a = k0 + (k1 - k0) * i / n; d = (k1 - k0) / n
        out += [a, a + d * 0.5, a + d * 0.93, a + d * 0.995]
    return out


def teeth_offset(k, spec):
    n = int(spec.get("n", 6)); k0 = spec.get("from", 0.3); k1 = spec.get("to", 0.9); depth = spec.get("depth", 0.01)
    shape = spec.get("shape", "saw")
    ph = np.clip((k - k0) / (k1 - k0) * n, 0, n); i = np.floor(np.minimum(ph, n - 1e-6)); f = ph - i
    inside = (k >= k0) & (k <= k1 + 1e-9)
    if shape == "saw": o = f
    elif shape == "rsaw": o = 1 - f
    elif shape == "scallop": o = np.sin(math.pi * f)
    elif shape == "square": o = (f < 0.5) * 1.0
    elif shape == "fin": o = np.sin(math.pi * np.clip(f, 0, 1) ** 0.65) ** 1.2
    else: o = f
    return depth * o * inside


def solid(ctx, mat, P, wt, wb, th, st=None, plane=("a", "u", "s"), sign=1.0, ridge=0.5, flat=0.0, fullers=(), glow="glow", spine_mat=None, sb=None, dt=None, db=None, bulge=None, closed=False):
    ex, ey, ez = (AX[c] for c in plane)
    P = np.asarray(P, float); n = len(P)
    wt = np.asarray(wt, float); wb = np.asarray(wb, float); th = np.asarray(th, float)
    st = np.zeros(n) if st is None else np.asarray(st, float)
    sb = np.zeros(n) if sb is None else np.asarray(sb, float)
    dt = np.zeros(n) if dt is None else np.asarray(dt, float); db = np.zeros(n) if db is None else np.asarray(db, float)
    bulge = np.zeros(n) if bulge is None else np.asarray(bulge, float)
    T = np.zeros((n, 2)); T[1:-1] = P[2:] - P[:-2]; T[0] = P[1] - P[0]; T[-1] = P[-1] - P[-2]
    if closed: T[0] = T[-1] = P[1] - P[-2]
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    Wd = np.stack([-T[:, 1], T[:, 0]], 1) * sign
    centre = ex * P[:, [0]] + ey * P[:, [1]]; wdir = ex * Wd[:, [0]] + ey * Wd[:, [1]]
    bot = centre - wdir * wb[:, None]; W = wt + wb
    mid = bot + wdir * (0.5 * W)[:, None]
    # profile q values and the base profile in units of thickness (relative s)
    base = [(1.0, None), (min(ridge + flat / 2, 0.999), 1.0), (max(ridge - flat / 2, 0.001), 1.0), (0.0, None)]
    if flat <= 1e-6: base = [(1.0, None), (ridge, 1.0), (0.0, None)]
    qs = {1.0, 0.0}
    for q, _ in base: qs.add(round(q, 5))
    gl = []
    for f in fullers:
        qc, qw = f["q"], f["w"]
        for d in (-1, -0.55, 0.55, 1):
            qs.add(round(float(np.clip(qc + qw * d, 0.003, 0.997)), 5))
        gl.append((round(float(np.clip(qc + 0.55 * qw, 0.003, 0.997)), 5), round(float(np.clip(qc - 0.55 * qw, 0.003, 0.997)), 5), f.get("glow", False)))
    Q = sorted(qs, reverse=True)
    stf = np.where(th > 1e-7, st / np.maximum(th, 1e-7), 0.0)           # spine thickness / thickness
    sbf = np.where(th > 1e-7, sb / np.maximum(th, 1e-7), 0.0)
    S = np.zeros((n, len(Q)))
    for i in range(n):
        pts = [(1.0, stf[i])] + [(q, v) for q, v in base[1:-1]] + [(0.0, sbf[i])]
        pq = np.array([p[0] for p in pts]); pv = np.array([p[1] for p in pts]); o = np.argsort(pq)
        for jq, q in enumerate(Q):
            h = np.interp(q, pq[o], pv[o])
            for f in fullers:
                qc, qw = f["q"], f["w"]; dq = abs(q - qc)
                bump = 1.0 if dq <= 0.55 * qw + 1e-6 else (max(0.0, 1 - (dq - 0.55 * qw) / (0.45 * qw)) if dq < qw else 0.0)
                h -= f["depth"] * f["ramp"][i] * bump
            S[i, jq] = max(h, 0.0) * th[i]
    tdir = ex * T[:, [0]] + ey * T[:, [1]]
    Ucum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(centre, axis=0), axis=1))]); Wm = float(np.mean(W[W > 1e-6])) if (W > 1e-6).any() else 0.02
    def pt(i, jq, side):
        q = Q[jq]
        off = (db[i] * (1 - q) + dt[i] * q + bulge[i] * 4 * q * (1 - q))
        return bot[i] + wdir[i] * (q * W[i]) + ez * (side * S[i, jq]) + tdir[i] * off
    for jq in range(len(Q) - 1):
        for side in (1, -1):
            m = mat
            for g0, g1, is_glow in gl:
                if is_glow and abs(Q[jq] - g0) < 1e-4 and abs(Q[jq + 1] - g1) < 1e-4: m = glow
            rows = [[pt(i, jq, side), pt(i, jq + 1, side)] for i in range(n)]
            off = 0.0 if side > 0 else Wm * 1.13
            ctx.grid(rows, m, mid, uv=(Ucum, [Q[jq] * Wm + off, Q[jq + 1] * Wm + off]))
    if st.max() > 1e-6:       # spine flat (W+ side)
        rows = [[bot[i] + wdir[i] * W[i] + ez * st[i] + tdir[i] * dt[i], bot[i] + wdir[i] * W[i] - ez * st[i] + tdir[i] * dt[i]] for i in range(n)]
        ctx.grid(rows, spine_mat or mat, mid)
    if sb.max() > 1e-6:       # flat on the W- side
        rows = [[bot[i] + ez * sb[i] + tdir[i] * db[i], bot[i] - ez * sb[i] + tdir[i] * db[i]] for i in range(n)]
        ctx.grid(rows, spine_mat or mat, mid)
    return {"bot": bot, "wdir": wdir, "centre": centre, "mid": mid}


def ramp_array(k, k0, k1, r=0.06):
    return ss(k0, k0 + r, k) * (1 - ss(k1 - r, k1, k))


def blade_from_options(ctx, b, a0, mat, plane=("a", "u", "s"), extra_wave=None, default_mat_glow="glow"):
    """Builds a sword-like blade from an option block `b` (see WEAPONS.md `blade`), starting at a = a0.  Returns info dict."""
    L = b("length", 0.85)
    w = b("width", 0.022)                  # mean half width at the base
    back = b("back", 0.5)                  # share of the width on the spine side (W+)
    thick = b("thick", 0.0042)             # half thickness
    edge = b("edge", "double")             # double | single
    shape = b("shape", "straight"); taper = b("taper", 0.0)
    tipk = b("tip", "point"); tip_len = b("tip_len", 0.075 if edge == "double" else 0.11)
    curve_s = b("curve", 0.0); curve_at = b("curve_at", 0.25)
    wave = b.sub("wave"); teeth = b.sub("teeth")
    ridge = b("ridge", 0.5 if edge == "double" else 0.62); flat = b("flat", 0.0 if edge == "double" else 0.12)
    spine = b("spine", 1.0 if edge == "single" else 0.0)            # spine half thickness as a share of thickness
    if isinstance(shape, list): pass
    k_tip = max(0.4, 1 - tip_len / L)
    extra = []
    tspec = None
    if teeth.has("n") and teeth("n", 0) > 0:
        tspec = {"n": teeth("n", 6), "depth": teeth("depth", 0.01), "from": teeth("from", 0.3), "to": teeth("to", 0.9), "shape": teeth("shape", "saw")}
        side = teeth("side", "back")
        extra += teeth_knots(tspec, L)
    n_body = int(max(10, L / 0.03))
    if wave.has("n"): n_body = max(n_body, int(wave("n", 3) * 8)); wspec = {"n": wave("n", 3), "amp": wave("amp", 0.012), "phase": wave("phase", 0.0)}
    else: wspec = None
    # fuller list
    fl = []
    f_list = b.items("fullers")
    if not f_list and b.has("fuller"):
        f_list = [b.sub("fuller")]
    for f in f_list:
        if f("on", True) is False: continue
        fl.append(f)
    extra_k = list(extra)
    for f in fl:
        extra_k += [f("from", 0.06), f("from", 0.06) + 0.06, f("to", 0.78) - 0.06, f("to", 0.78)]
    k = stations(n_body, k_tip, extra_k, 9)
    n = len(k)
    g = width_curve(shape, k, taper)
    x_tip = np.clip((k - k_tip) / max(1 - k_tip, 1e-6), 0, 1)
    ft_t, ft_b, ft_k = tip_factors(x_tip, tipk)
    wt = 2 * w * back * g * ft_t
    wb = 2 * w * (1 - back) * g * ft_b
    if tspec:
        off = teeth_offset(k, tspec) * ft_t
        if side == "edge": wb = wb + off
        else: wt = wt + off
    th = thick * ft_k * (1 - 0.18 * k)
    st = thick * spine * ft_k * (1 - 0.18 * k) * (1 - ss(0.85, 1.0, k)) if spine > 0 else np.zeros(n)
    A_ = a0 + L * k; Uo = np.zeros(n)
    if curve_s:
        m = np.clip((k - curve_at) / (1 - curve_at), 0, 1); Uo += curve_s * m ** 2.0      # + bends the tip towards the spine (saber), - towards the edge (sickle)
    if wspec:
        env = ss(0.0, 0.16, k) * (1 - 0.5 * ss(0.8, 1, k))
        Uo += wspec["amp"] * np.sin(2 * math.pi * wspec["n"] * k + wspec["phase"]) * env
    hook = b("hook", 0.0)
    if hook: Uo += hook * ss(0.84, 1.0, k) ** 2
    P = np.stack([A_, Uo], 1)
    fullers = []
    for f in fl:
        k0, k1 = f("from", 0.06), f("to", 0.78)
        qc = f("at", ridge)
        fullers.append({"q": qc, "w": f("width", 0.17), "depth": f("depth", 0.55), "ramp": ramp_array(k, k0, k1, 0.05), "glow": f("glow", False)})
    info = solid(ctx, mat, P, wt, wb, th, st, plane, 1.0, ridge, flat, fullers, "glow")
    info["P"] = P; info["k"] = k; info["a0"] = a0; info["L"] = L; info["tip"] = P[-1]; info["wt"] = wt; info["wb"] = wb; info["th"] = th
    return info

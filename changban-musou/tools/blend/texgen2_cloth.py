"""Silk brocades, embroidered border strips and hair ribbons (group "cloth") for the hero factory.  Plain python3 + numpy + Pillow.

  python3 tools/blend/texgen2.py --group cloth            # all 21 sets -> next/game/assets/char/tex/<name>_{col,nrm,orm}.png

BROCADE ENGINE.  A pattern function draws its motif into a periodic cell with four mask layers (Lay / Sk below):
    F  primary motif (satin float, bright, gets a darker outline thread along its edge)
    G  secondary motif (dimmer satin: clouds, leaves, backgrounds of the motif)
    H  thin bright strokes (whiskers, veins, feather lines), no outline
    D  final carve: lines where the ground weave shows through the motif
The cells are tiled (tile_cell) and brocade() weaves them onto a twill ground:
    col  = neutral grey (ground luma ~0.5, motif ~0.85, outline thread ~0.3): the preset recolours it (gray=1, tint = ground, cord_tint = motif)
    alpha = union of the motif layers = the gold-thread (cord) mask, so has_cord=0 gives tone-on-tone
    nrm/orm = twill relief + satin float ridges + raised outline thread;  AO from thread gaps; ground rough ~0.72, motif ~0.3 with streaks.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import texlib as T
from texlib import *

CORD = [0.95, 0.68, 0.2]                     # default gold thread
CLOTH = dict(gray=1.0, cloth=1.0, metal_mul=0.0, has_cord=1, cord_tint=CORD)


# ============================================================================ drawing helpers
class Lay:
    """Four mask canvases (F, G, H, D) for one periodic cell of w x h pixels.  Sketch coordinates: x in 0..1 (fraction of the width),
    y in 0..h/w (also in units of the width, so shapes are not distorted in a non-square cell)."""

    def __init__(self, w=512, h=None, ss=4, wrap=True, mirror=False):
        self.w = w; self.h = h or w; self.asp = self.w / self.h
        self.c = {k: Cv(w, self.h, ss, wrap, mirror) for k in "FGHDE"}

    def arr(self, inl=(5.0, 10.0)):
        """F, G, H, D arrays; layer E (fills that get the double-line band + gap + core look) is merged into F"""
        F, G, H, D, E = [self.c[k].array() for k in "FGHDE"]
        if E.max() > 0: F = np.maximum(F, inline(E, *inl))
        return [F, G, H, D]


class Sk:
    """Local drawing frame: position (cx, cy), scale s, rotation ang (radians), optional mirror.  Layer string L: 'F','G','H','D' draw
    on that layer; 'x' erases F,G,H; '-F' (minus + letters) erases only the named layers."""

    def __init__(self, lay, cx=0.0, cy=0.0, s=1.0, ang=0.0, flip=False):
        self.lay = lay; self.cx = cx; self.cy = cy; self.s = s; self.a = ang; self.flip = flip
        self.ca = np.cos(ang); self.sa = np.sin(ang)

    def p(self, x, y):
        if self.flip: x = -x
        X = self.cx + self.s * (x * self.ca - y * self.sa)
        Y = self.cy + self.s * (x * self.sa + y * self.ca)
        return (X, Y * self.lay.asp)

    def _t(self, L):
        if L == "x": return [self.lay.c[k] for k in "FGHE"], 0
        if L.startswith("-"): return [self.lay.c[k] for k in L[1:]], 0
        return [self.lay.c[L]], 255

    def poly(self, pts, L="F"):
        P = [self.p(*q) for q in pts]
        cs, v = self._t(L)
        for c in cs: c.poly(P, v)
        return self

    def circ(self, x, y, r, L="F"):
        X, Y = self.p(x, y); cs, v = self._t(L)
        for c in cs: c.ellipse(X, Y, r * self.s, None, v)
        return self

    def ell(self, x, y, rx, ry, rot=0.0, L="F", n=28):
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        ex = rx * np.cos(t); ey = ry * np.sin(t)
        pts = [(x + a * np.cos(rot) - b * np.sin(rot), y + a * np.sin(rot) + b * np.cos(rot)) for a, b in zip(ex, ey)]
        return self.poly(pts, L)

    def ring(self, x, y, r, wd, L="F"):
        self.circ(x, y, r + wd / 2, L)
        self.circ(x, y, r - wd / 2, "-" + (L if len(L) == 1 else L[1:]) if L != "x" else "x")
        return self

    def line(self, pts, wd, L="F"):
        P = [self.p(*q) for q in pts]; cs, v = self._t(L)
        for c in cs: c.line(P, wd * self.s, v)
        return self

    def curve(self, pts, w0, w1=None, L="F", **kw):
        P = [self.p(*q) for q in pts]; cs, v = self._t(L)
        if callable(w0):
            f = w0; w0 = lambda t, f=f: f(t) * self.s; w1 = None
        else:
            w0 = w0 * self.s; w1 = (w1 * self.s) if w1 is not None else None
        for c in cs: c.curve(P, w0, w1, v, **kw)
        return self

    def spiral(self, x, y, r0, r1, turns, w0, w1=None, a0=0.0, cw=1, L="F"):
        pts = []
        for t in np.linspace(0, 1, int(24 * turns) + 3):
            r = r0 + (r1 - r0) * t; a = a0 + cw * t * turns * 2 * np.pi
            pts.append((x + r * np.cos(a), y + r * np.sin(a)))
        return self.curve(pts, w0, w1 if w1 is not None else w0, L)

    def petal(self, x, y, ang, length, width, L="F", p=0.75, q=0.9, n=18):
        """pointed petal / leaf from (x, y) in direction ang"""
        ts = np.linspace(0, 1, n); hw = 0.5 * width * np.sin(np.pi * ts ** p) ** q
        loc = [(t * length, -h) for t, h in zip(ts, hw)] + [(t * length, h) for t, h in zip(ts[::-1], hw[::-1])]
        c, s = np.cos(ang), np.sin(ang)
        return self.poly([(x + a * c - b * s, y + a * s + b * c) for a, b in loc], L)

    def arc(self, x, y, r, a0, a1, wd, L="F", n=24):
        t = np.linspace(a0, a1, n)
        return self.curve([(x + r * np.cos(a), y + r * np.sin(a)) for a in t], wd, wd, L)


def bez(p0, p1, p2, p3, n=10):
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array(p, float) for p in (p0, p1, p2, p3)]
    return [tuple(q) for q in ((1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3])]


def fb(base, octs=4, seed=0, w=N, h=N):
    """isotropic periodic fbm for a w x h image"""
    return fbm(base, octs, seed, w=w, h=h, ky=max(1, int(round(base * h / w))))


def draw_cell(fn, cw, ch=None, ss=None, wrap=True, mirror=False, **kw):
    """runs fn(lay) on a fresh Lay and returns F, G, H, D arrays"""
    ch = ch or cw
    ss = ss or (4 if cw <= 512 else 3)
    lay = Lay(cw, ch, ss, wrap, mirror)
    fn(lay, **kw)
    return lay.arr()


def tiled(layers, nx, ny=None, drop=0.0, dropx=0.0):
    return [tile_cell(a, nx, ny, drop, dropx) for a in layers]


def rim_of(m, r=1.6, thick=4.0):
    """inner outline band of a mask (about 2-3 px wide); thin strokes (thinner than ~5 px) get none"""
    b = gblur(m, r)
    return (m * (1 - ss(0.55, 0.92, b)) * ss(0.30, 0.55, gblur(m, thick))).astype(F32)


# ============================================================================ the weaver
def brocade(name, F, G=None, H=None, D=None, seed=1, w=N, h=N, tx=192, dark=None, band=None, nstr=3.6, ground="twill",
            motif_luma=0.80, sec_luma=0.60, wear=1.0, ground_luma=0.54, extra_rough=None, gweave=None):
    """F, G, H, D: motif masks (h, w) 0..1.  dark: extra darkening mask for the ground (e.g. border band), band: where the ground is
    a plain-weave band (optional).  Writes the three maps."""
    z = np.zeros((h, w), F32)
    G = z if G is None else G; H = z if H is None else H; D = z if D is None else D
    ty = max(4, int(round(tx * h / w)) // 4 * 4)
    txm = int(round(tx / 5.0)) * 5; tym = max(5, int(round(ty / 5.0)) * 5)       # satin repeats every 5 threads: counts must divide by 5
    # --- ground (twill) and motif (5-harness satin, warp float) threads
    g = gweave if gweave is not None else weave(tx, ty, ground, seed, w, h, slub=0.4)
    m = weave(txm, tym, "satin", seed + 7, w, h, slub=0.3, round_=0.7)
    if band is not None:                         # border band: plain weave instead of twill
        g2 = weave(tx, ty, "plain", seed + 3, w, h, slub=0.4)
        for k in ("h", "tv", "cav"): g[k] = g[k] * (1 - band) + g2[k] * band
    mott = fb(3, 5, seed + 11, w, h); fine = fb(max(16, tx // 4), 2, seed + 12, w, h)
    # --- layer weights
    wF = F * (1 - D); wG = G * (1 - F) * (1 - D); wH = H * (1 - D)
    U = np.maximum(np.maximum(F, G), H)
    rim = np.maximum(rim_of(F), rim_of(np.maximum(F, G))) * (1 - D) * (1 - wH)
    alpha = np.clip(wF + wG + wH, 0, 1)
    # --- luma
    Lg = ground_luma * (0.78 + 0.44 * g["tv"]) * (0.90 + 0.20 * mott) * (0.96 + 0.08 * fine) + 0.10 * (g["h"] - 0.55) - 0.11 * g["cav"]
    if dark is not None: Lg = Lg * (1 - 0.22 * dark)
    streak = m["tv"]
    Lm = motif_luma * (0.84 + 0.30 * streak) + 0.10 * (m["h"] - 0.6) - 0.07 * m["cav"]
    Ls = sec_luma * (0.84 + 0.30 * streak) + 0.10 * (m["h"] - 0.6) - 0.07 * m["cav"]
    Lr = 0.30 * (0.8 + 0.4 * streak)
    wearm = ss(0.58, 0.80, fb(5, 4, seed + 21, w, h)) * wear
    L = Lg * (1 - wG - wF - wH) * 0 + Lg
    L = L * (1 - wG) + Ls * wG
    L = L * (1 - wF) + Lm * wF
    L = L * (1 - wH) + Lm * wH
    L = L * (1 - rim * 0.92) + Lr * rim * 0.92
    L = L * (1 - 0.30 * wearm * np.clip(alpha, 0, 1))
    L = L * (0.97 + 0.06 * fine)
    # --- height: twill relief, motif satin ridges, raised outline thread
    Ub = gblur(np.clip(wF + wG + wH, 0, 1), 1.0)
    hm = 0.42 + 0.34 * m["h"] + 0.08 * gblur(rim, 0.7)
    hh = 0.30 * g["h"] * (1 - Ub) + Ub * hm * 0.9 + 0.10 * Ub
    hh = hh + 0.05 * (fb(6, 3, seed + 31, w, h) - 0.5)
    # --- AO / roughness
    cavg = g["cav"] * (1 - Ub) + m["cav"] * Ub
    edge_sh = np.clip(gblur(U, 2.2) - U, 0, 1)
    fold = ss(0.55, 0.85, fb(3, 5, seed + 41, w, h))
    ao = np.clip(1 - 0.55 * cavg - 0.28 * edge_sh - 0.12 * fold - 0.08 * (1 - mott), 0, 1)
    rough = 0.72 + 0.08 * (fine - 0.5) + 0.06 * (1 - g["tv"])
    mrough = 0.30 + 0.12 * (m["tv"] - 0.5) + 0.10 * (m["cav"])
    rough = rough * (1 - Ub) + mrough * Ub
    rough = rough * (1 - rim * 0.8) + 0.5 * rim * 0.8
    rough = rough + 0.22 * wearm * Ub + 0.05 * fold
    if extra_rough is not None: rough = rough + extra_rough
    emit(name, hh, L, rough, ao, alpha, nstr, roll_y=(h == w))


def _seam_profile(a, ax):
    """ratio of the difference across every possible seam position k (between k and k+1) to the 98th percentile of the others"""
    a = np.asarray(a, F32)
    if a.ndim == 3: a = a[..., :3].mean(-1)
    d = np.abs(np.roll(a, -1, ax) - a).mean(1 - ax)
    return d / (np.percentile(d, 98) + 1e-6)


def emit(name, hh, L, rough, ao, alpha, nstr=3.6, roll_y=True, metal=0.0):
    """Writes the maps.  The textures are periodic by construction; the whole set is rolled so the tile edge falls where the picture is
    calm (a tile edge through a busy motif gives a false 'seam' reading), the same roll for all maps."""
    col = gray(np.clip(L, 0, 1)); rough = np.clip(rough, 0.12, 0.95)
    nrm = normal(hh, nstr)
    orm = np.stack([ao, np.broadcast_to(rough, ao.shape), np.zeros_like(ao)], -1)
    pr = {}
    for ax in (0, 1):
        if ax == 0 and not roll_y: continue
        pr[ax] = np.maximum(np.maximum(_seam_profile(col, ax), _seam_profile(nrm, ax)), _seam_profile(orm, ax))
    sh = [0, 0]
    for ax, p in pr.items():
        k = int(np.argmin(p)); sh[ax] = -(k + 1)
    ro = lambda a: np.roll(a, tuple(sh), (0, 1)) if (sh[0] or sh[1]) else a
    col, nrm, rough, ao, alpha, hh = ro(col), ro(nrm), ro(rough), ro(ao), (ro(alpha) if alpha is not None else None), ro(hh)
    finish(name, hh, col, rough, metal, ao, alpha, nstr=nstr, nrm=nrm)


def mixa(*arrs):
    out = arrs[0]
    for a in arrs[1:]: out = np.maximum(out, a)
    return out



# ============================================================================ shared motifs
def shrink(m, e):
    """erodes a mask by about e pixels (blur and threshold: smooth, rounds corners)"""
    sg = max(0.8, e / 0.84)
    b = gblur(m, sg); hw = min(0.2, 0.14 / sg + 0.02)
    return ss(0.8 - hw, 0.8 + hw, b)


def grow(m, e):
    return 1 - shrink(1 - m, e)


def inline(m, a, b):
    """double-line effect: outer band a px wide, a gap down to b px, then the core (features thinner than 2b keep only the band)"""
    sa = shrink(m, a); sb = shrink(m, b)
    return np.maximum(m * (1 - sa), sb).astype(F32)


def ruyi_head(sk, L="F"):
    """ruyi head pointing up: scalloped crown of three lobes narrowing to a neck at y=+0.35 (local height ~0.85)"""
    sk.circ(0, -0.30, 0.21, L); sk.circ(-0.27, -0.12, 0.17, L); sk.circ(0.27, -0.12, 0.17, L)
    sk.poly([(-0.30, -0.16), (0.30, -0.16), (0.30, -0.02), (0.11, 0.36), (-0.11, 0.36), (-0.30, -0.02)], L)
    sk.circ(0, -0.10, 0.28, L)


def curl(sk, x, y, ang, length, w0, w1, cw=1, turns=1.25, r0=0.10, bend=0.55, L="F"):
    """tapered stroke from (x, y) heading ang, bending by bend*cw radians and ending in a spiral curl (smooth: tangent matched)"""
    d_end = ang + bend * cw
    E = (x + length * np.cos(ang + 0.5 * bend * cw), y + length * np.sin(ang + 0.5 * bend * cw))
    mid = (x + 0.5 * length * np.cos(ang), y + 0.5 * length * np.sin(ang))
    a0 = np.arctan2(-cw * np.cos(d_end), cw * np.sin(d_end))
    C = (E[0] - r0 * np.cos(a0), E[1] - r0 * np.sin(a0))
    pts = [(x, y), mid, E]
    for t in np.linspace(0, 1, 30)[1:]:
        a = a0 + cw * t * turns * 2 * np.pi; r = r0 * (1 - 0.85 * t)
        pts.append((C[0] + r * np.cos(a), C[1] + r * np.sin(a)))
    sk.curve(pts, lambda t: w0 + (w1 - w0) * t ** 0.8, None, L)


def cell_cloud(lay):
    for k in range(4):
        th = k * np.pi / 2 - np.pi / 2
        ruyi_head(Sk(lay, 0.5 + 0.29 * np.cos(th), 0.5 + 0.29 * np.sin(th), 0.36, th + np.pi / 2), "E")
    Sk(lay, 0.5, 0.5).circ(0, 0, 0.085, "F")
    for k in range(4):
        th = k * np.pi / 2 + np.pi / 4
        curl(Sk(lay), 0.5 + 0.09 * np.cos(th), 0.5 + 0.09 * np.sin(th), th - 0.22, 0.24, 0.055, 0.022, cw=1, bend=0.4, L="G")
    for k in range(4):                                   # corner quatrefoil
        th = k * np.pi / 2 + np.pi / 4
        Sk(lay).circ(0.07 * np.cos(th), 0.07 * np.sin(th), 0.035, "G")
        Sk(lay).circ(1 + 0.07 * np.cos(th), 0.07 * np.sin(th), 0.035, "G")
    Sk(lay).circ(0, 0, 0.03, "F")


def cr(pts, n=120):
    """Catmull-Rom samples through pts (open curve) -> (n', 2) array"""
    P = [np.array(p, float) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    seg = len(P) - 3; out = []
    for i in range(seg):
        p0, p1, p2, p3 = P[i:i + 4]
        for t in np.linspace(0, 1, max(2, n // seg), endpoint=(i == seg - 1)):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def frames(S):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))]
    T = np.gradient(S, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    return d / d[-1], T, np.stack([-T[:, 1], T[:, 0]], 1)


def crc(pts, n=16):
    """closed Catmull-Rom curve through pts -> list of points (smooth blob outline)"""
    P = [np.array(p, float) for p in pts]; m = len(P); out = []
    for i in range(m):
        p0, p1, p2, p3 = P[(i - 1) % m], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)))
    return out


def dragon_head(sk, mane=True):
    """dragon head in local frame (x forward, y down): skull with brow, long snout with nose bump, open jaws with teeth, antler horns, whiskers; length about 0.37 (0.66 with whiskers)"""
    # manes and beard first (behind)
    if mane:
        for k, y in enumerate((-0.03, 0.03, 0.08)):
            sk.curve([(-0.08, y), (-0.19, y + 0.05 + 0.03 * k), (-0.31, y + 0.01 + 0.06 * k), (-0.42, y + 0.09 + 0.06 * k)], 0.034, 0.004, "G")
    sk.curve([(0.12, 0.09), (0.08, 0.20), (-0.02, 0.26), (-0.10, 0.22)], 0.03, 0.006, "G")
    sk.petal(-0.02, -0.02, np.pi + 0.5, 0.15, 0.07, "G", p=0.6)
    # horns
    sk.curve([(-0.03, -0.11), (-0.11, -0.19), (-0.21, -0.215), (-0.31, -0.165)], 0.042, 0.008, "F")
    sk.curve([(-0.13, -0.20), (-0.15, -0.27), (-0.11, -0.32)], 0.026, 0.005, "F")
    sk.curve([(0.01, -0.115), (-0.04, -0.21), (-0.10, -0.27)], 0.026, 0.006, "G")
    # skull + upper jaw, lower jaw
    sk.poly(crc([(-0.12, 0.0), (-0.10, -0.09), (0.0, -0.13), (0.10, -0.115), (0.18, -0.075), (0.28, -0.072), (0.34, -0.10), (0.375, -0.07),
                 (0.365, -0.03), (0.30, -0.012), (0.20, -0.004), (0.05, 0.0), (-0.08, 0.04)]), "F")
    sk.poly(crc([(0.035, 0.022), (0.22, 0.025), (0.335, 0.03), (0.31, 0.062), (0.18, 0.088), (0.04, 0.097), (-0.06, 0.09), (-0.10, 0.05)]), "F")
    for x in (0.15, 0.22, 0.29):
        sk.poly([(x, -0.006), (x + 0.02, -0.006), (x + 0.008, 0.03)], "H")
    for x in (0.21, 0.28):
        sk.poly([(x, 0.027), (x + 0.018, 0.027), (x + 0.009, -0.006)], "H")
    sk.circ(0.085, -0.058, 0.022, "D"); sk.circ(0.09, -0.058, 0.010, "H")              # eye
    sk.curve([(0.03, -0.092), (0.10, -0.102), (0.165, -0.085)], 0.011, 0.007, "D")     # brow
    sk.circ(0.34, -0.062, 0.008, "D")
    sk.curve([(0.18, -0.015), (0.25, 0.0), (0.30, -0.02)], 0.008, 0.006, "D")
    for sgn in (-1, 1):                                                            # whiskers
        sk.curve([(0.33, -0.02 + 0.07 * (sgn > 0)), (0.45, 0.07 * sgn - 0.03), (0.58, 0.02 * sgn), (0.67, 0.09 * sgn)], 0.014, 0.004, "H")


def dragon(sk, spine, w_neck=0.16, w_tail=0.025, hs=1.3, legs=((0.2, 1), (0.6, -1)), ticks=14, pearl=None, fin=True, lk=1.0, mane=True):
    """stylised Chinese dragon along a spine (head first); sk local units ~ roundel radius; lk scales legs, spikes, pearl"""
    S = cr(spine, 200); u, T, N = frames(S)
    wf = lambda uu: w_tail + (w_neck - w_tail) * (1 - uu) ** 0.8 * (1 + 0.25 * np.sin(np.pi * np.clip(uu * 2.2, 0, 1)))
    at = lambda uq: int(np.searchsorted(u, uq))
    sk.curve([tuple(q) for q in S], lambda t: wf(t), None, "F")
    if ticks:
        for uq in np.linspace(0.14, 0.9, ticks):                                       # belly / back scale chevrons
            i = at(uq); P, t_, n_ = S[i], T[i], N[i]; w = wf(uq)
            sk.curve([tuple(P + n_ * 0.33 * w - t_ * 0.20 * w), tuple(P + t_ * 0.14 * w), tuple(P - n_ * 0.33 * w - t_ * 0.20 * w)], 0.011 * lk, 0.011 * lk, "D")
    if fin:
        for uq in np.linspace(0.10, 0.80, 11):                                      # dorsal spikes
            i = at(uq); P, t_, n_ = S[i], T[i], N[i]; w = wf(uq)
            sk.poly([tuple(P + n_ * w * 0.42 - t_ * 0.045 * lk), tuple(P + n_ * w * 0.42 + t_ * 0.03 * lk), tuple(P + n_ * (w * 0.5 + 0.10 * lk * (1 - uq * 0.6)) + t_ * 0.07 * lk)], "F")
    for uq, sg in legs:                                                            # legs with claws
        i = at(uq); P, t_, n_ = S[i], T[i], N[i]; w = wf(uq); sg = float(sg)
        a = P + n_ * sg * w * 0.4; b = P + n_ * sg * 0.24 * lk - t_ * 0.05 * lk; c = P + n_ * sg * 0.30 * lk + t_ * 0.15 * lk
        sk.curve([tuple(a), tuple(b), tuple(c)], 0.075 * lk, 0.04 * lk, "F")
        for k in (-1, 0, 1):
            dirv = n_ * sg * 0.9 + t_ * (0.5 + 0.5 * k)
            sk.curve([tuple(c), tuple(c + dirv * 0.06 * lk), tuple(c + dirv * 0.11 * lk + t_ * 0.02 * k * lk)], 0.024 * lk, 0.006 * lk, "H")
    hd = -T[0]
    ang = float(np.arctan2(hd[1], hd[0]))
    X, Y = sk.p(*S[0])
    h = Sk(sk.lay, X, Y / sk.lay.asp, sk.s * hs, sk.a + ang, False)
    dragon_head(h, mane=mane)
    if pearl is not None:
        px, py = pearl[:2]; pr = pearl[2] if len(pearl) > 2 else 0.085
        sk.circ(px, py, pr, "F"); sk.circ(px, py, pr * 0.6, "D"); sk.circ(px, py, pr * 0.35, "G")
        for k in range(5):
            a = k * 2 * np.pi / 5 + 0.4
            sk.curve([(px + 1.05 * pr * np.cos(a), py + 1.05 * pr * np.sin(a)), (px + 1.65 * pr * np.cos(a + 0.4), py + 1.65 * pr * np.sin(a + 0.4)),
                      (px + 2.2 * pr * np.cos(a + 0.2), py + 2.2 * pr * np.sin(a + 0.2))], 0.21 * pr, 0.05 * pr, "H")


def cell_dragon(lay):
    sk = Sk(lay, 0.5, 0.5, 0.36)
    sk.ring(0, 0, 1.05, 0.085, "F"); sk.ring(0, 0, 0.94, 0.03, "G")
    spine = [(-0.40, -0.40), (-0.10, -0.62), (0.34, -0.55), (0.60, -0.20), (0.34, 0.10), (-0.14, 0.14), (-0.55, 0.30), (-0.34, 0.66),
             (0.14, 0.72), (0.55, 0.52), (0.72, 0.18)]
    dragon(sk, spine, 0.26, 0.03, 1.65, ((0.24, 1), (0.60, -1)), pearl=(-0.72, 0.08))
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):                                      # corner rosette
        for k in range(8):
            a = k * np.pi / 4
            Sk(lay).petal(x, y, a, 0.115 if k % 2 == 0 else 0.08, 0.06 if k % 2 == 0 else 0.045, "G" if k % 2 else "F", p=0.7)
        Sk(lay).circ(x, y, 0.03, "x"); Sk(lay).circ(x, y, 0.026, "F"); Sk(lay).circ(x, y, 0.011, "D")


def aa(d, px=1.0):
    """anti-aliased step: d = signed distance in pixels (positive inside)"""
    return np.clip(d / px + 0.5, 0, 1).astype(F32)


# ---------------------------------------------------------------- lotus
def ring_petals(sk, n, off, ln, wd, L, base=0.1, halo=0.0, p=0.78, hole=None):
    """n petals around the origin; with halo > 0 first erases a slightly larger copy of all of them (gap line against what is behind)"""
    for k in range(n):
        a = off + 2 * np.pi * k / n
        if halo: sk.petal(base * np.cos(a), base * np.sin(a), a, ln + halo, wd + 2 * halo, "x", p=p)
    for k in range(n):
        a = off + 2 * np.pi * k / n
        sk.petal(base * np.cos(a), base * np.sin(a), a, ln, wd, L, p=p)


def lotus_flower(sk, back="G", front="F"):
    ring_petals(sk, 9, np.pi / 9, 1.0, 0.60, back, 0.1)
    ring_petals(sk, 9, 0.0, 0.80, 0.40, front, 0.08, halo=0.022)
    ring_petals(sk, 9, np.pi / 9, 0.46, 0.27, front, 0.04, halo=0.022)
    for k in range(9):                                   # midribs of the middle ring
        a = 2 * np.pi * k / 9
        sk.curve([(0.22 * np.cos(a), 0.22 * np.sin(a)), (0.70 * np.cos(a), 0.70 * np.sin(a))], 0.026, 0.01, "D")
    sk.circ(0, 0, 0.20, "x"); sk.circ(0, 0, 0.18, front)
    sk.circ(0, 0, 0.135, "D"); sk.circ(0, 0, 0.113, "G")
    for k in range(7):
        a = 2 * np.pi * k / 7
        sk.circ(0.065 * np.cos(a), 0.065 * np.sin(a), 0.018, "D")
    sk.circ(0, 0, 0.022, "D")


def leaf(sk, x, y, ang, length, width, L="G", veins=3):
    sk.petal(x, y, ang, length, width, L, p=0.7, q=0.8)
    c, s_ = np.cos(ang), np.sin(ang)
    sk.curve([(x + 0.06 * length * c, y + 0.06 * length * s_), (x + 0.86 * length * c, y + 0.86 * length * s_)], 0.014 * length / 0.25, 0.006, "D")
    for k in range(veins):
        t = 0.22 + 0.2 * k
        for sg in (-1, 1):
            a2 = ang + sg * 0.75
            bx, by = x + t * length * c, y + t * length * s_
            sk.curve([(bx, by), (bx + 0.2 * length * np.cos(a2), by + 0.2 * length * np.sin(a2))], 0.01 * length / 0.25, 0.004, "D")


def bud(sk, x, y, ang, L="F"):
    for da, ln, wd in ((0, 0.17, 0.085), (-0.55, 0.14, 0.07), (0.55, 0.14, 0.07)):
        sk.petal(x, y, ang + da, ln, wd, L, p=0.8)
        sk.curve([(x + 0.04 * np.cos(ang + da), y + 0.04 * np.sin(ang + da)), (x + 0.12 * np.cos(ang + da), y + 0.12 * np.sin(ang + da))], 0.01, 0.005, "D")


def lotus_leaf(sk, x, y, r, L="G"):
    """round peltate lotus leaf with a scalloped rim and radial veins"""
    pts = []
    for t in np.linspace(0, 2 * np.pi, 96, endpoint=False):
        pts.append((x + r * (1 + 0.05 * np.cos(11 * t)) * np.cos(t), y + r * (1 + 0.05 * np.cos(11 * t)) * np.sin(t)))
    sk.poly(pts, L)
    for k in range(11):
        a = 2 * np.pi * k / 11 + 0.2
        sk.curve([(x + 0.12 * r * np.cos(a), y + 0.12 * r * np.sin(a)), (x + 0.9 * r * np.cos(a + 0.04), y + 0.9 * r * np.sin(a + 0.04))], 0.05 * r, 0.02 * r, "D")
    sk.circ(x, y, 0.1 * r, "F")


def cell_lotus(lay):
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        lotus_leaf(Sk(lay), x, y, 0.19, "G")
    lotus_flower(Sk(lay, 0.5, 0.5, 0.275, 0.2))
    bud(Sk(lay), 0.5, 0.025, -np.pi / 2 + np.pi); bud(Sk(lay), 0.03, 0.5, 0.0)
    bud(Sk(lay), 0.5, 0.975, -np.pi / 2); bud(Sk(lay), 0.97, 0.5, np.pi)


# ---------------------------------------------------------------- diamond lattice
def cell_diamond(lay):
    sk = Sk(lay)
    for cx, cy, flower in ((0.5, 0.5, True), (0.0, 0.0, False), (1.0, 0.0, False), (0.0, 1.0, False), (1.0, 1.0, False)):
        sk.poly([(cx, cy - 0.5), (cx + 0.5, cy), (cx, cy + 0.5), (cx - 0.5, cy)], "F")
        sk.poly([(cx, cy - 0.455), (cx + 0.455, cy), (cx, cy + 0.455), (cx - 0.455, cy)], "-F")
        sk.poly([(cx, cy - 0.37), (cx + 0.37, cy), (cx, cy + 0.37), (cx - 0.37, cy)], "G")
        sk.poly([(cx, cy - 0.34), (cx + 0.34, cy), (cx, cy + 0.34), (cx - 0.34, cy)], "-G")
        if flower:
            for k in range(4):
                a = k * np.pi / 2 + np.pi / 4
                sk.petal(cx, cy, a, 0.215, 0.17, "F", p=0.8)
                sk.curve([(cx + 0.05 * np.cos(a), cy + 0.05 * np.sin(a)), (cx + 0.17 * np.cos(a), cy + 0.17 * np.sin(a))], 0.018, 0.008, "D")
            sk.circ(cx, cy, 0.04, "F"); sk.circ(cx, cy, 0.017, "D")
        else:
            sk.circ(cx, cy, 0.075, "F"); sk.circ(cx, cy, 0.04, "D"); sk.circ(cx, cy, 0.022, "G")
    for x, y in ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):          # lattice nodes
        sk.circ(x, y, 0.045, "F"); sk.circ(x, y, 0.02, "D")


# ---------------------------------------------------------------- coins
def cell_coin(lay):
    sk = Sk(lay)
    for (x, y) in ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):
        sk.circ(x, y, 0.325, "x")
        sk.ring(x, y, 0.285, 0.05, "F")
        sk.ring(x, y, 0.20, 0.016, "G")
        for k in range(4):                               # four small lugs between hole and rim
            a = k * np.pi / 2 + np.pi / 4
            sk.circ(x + 0.205 * np.cos(a), y + 0.205 * np.sin(a), 0.021, "G")
        sk.poly([(x - 0.085, y - 0.085), (x + 0.085, y - 0.085), (x + 0.085, y + 0.085), (x - 0.085, y + 0.085)], "F")
        sk.poly([(x - 0.050, y - 0.050), (x + 0.050, y - 0.050), (x + 0.050, y + 0.050), (x - 0.050, y + 0.050)], "x")
        sk.poly([(x - 0.050, y - 0.050), (x + 0.050, y - 0.050), (x + 0.050, y + 0.050), (x - 0.050, y + 0.050)], "G")
        sk.poly([(x - 0.025, y - 0.025), (x + 0.025, y - 0.025), (x + 0.025, y + 0.025), (x - 0.025, y + 0.025)], "D")


# ---------------------------------------------------------------- key fret (leiwen)
def fret_unit(sk, x0, y0, size, mirror, L="F", wd=0.15):
    P = [(0, 1), (0, 0), (1, 0), (1, 1), (0.2, 1), (0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.4, 0.8), (0.4, 0.4), (0.6, 0.4), (0.6, 0.6)]
    pts = [((1 - px) if mirror else px, py) for px, py in P]
    pts = [(x0 + size * px, y0 + size * py) for px, py in pts]
    sk.line(pts, wd * size * 0.5 * 1.0, L)
    sk.line(pts, wd * size * 0.18, "D")


def cell_keyfret(lay):
    sk = Sk(lay)
    for i in range(2):
        for j in range(2):
            fret_unit(sk, 0.04 + 0.5 * i, 0.04 + 0.5 * j, 0.42, (i + j) % 2 == 1)
    for x, y in ((0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)):
        sk.poly([(x - 0.025, y), (x, y - 0.025), (x + 0.025, y), (x, y + 0.025)], "G")



# ---------------------------------------------------------------- seigaiha (analytic, so overlapping rows tile exactly)
def seigaiha(w=N, h=N, nx=4):
    a = w / nx; R = a / 2.0; dy = R / 2.0
    gx, gy = grid(w, h); X = gx * w; Y = gy * h
    j0 = np.floor(Y / dy).astype(int)
    best = np.full((h, w), -1e9, F32); t = np.full((h, w), 2.0, F32); th = np.zeros((h, w), F32); cov = np.zeros((h, w), F32)
    for dj in range(-1, 3):
        j = j0 + dj
        cy = j * dy; off = (j % 2) * (a / 2)
        i = np.round((X - off) / a); cx = i * a + off
        ddx = X - cx; ddy = Y - cy; d = np.sqrt(ddx * ddx + ddy * ddy)
        c = aa(R - d)
        take = (c > 0) & (cy >= best - 1e-3)
        best = np.where(take, cy, best); t = np.where(take, d / R, t); th = np.where(take, np.arctan2(ddy, ddx), th); cov = np.where(take, c, cov)
    Rp = R
    band = lambda lo, hi: aa((t - lo) * Rp) * aa((hi - t) * Rp)
    F = band(0.915, 1.2) + band(0.40, 0.48)
    G = band(0.65, 0.74)
    # water curl in the middle: Archimedean spiral
    r = t * Rp; pitch = 0.13 * Rp
    ph = r / pitch - th / (2 * np.pi); f = ph - np.floor(ph)
    sp = aa(np.minimum(f, 0.5 - f).clip(-1, 1) * pitch) * (t < 0.26)
    H = (sp * (t > 0.03)).astype(F32)
    return np.clip(F, 0, 1) * cov, G * cov, H * cov, np.zeros((h, w), F32)


# ---------------------------------------------------------------- tiger stripes
def cell_tiger(lay, seed=5):
    rng = np.random.default_rng(seed); sk = Sk(lay)
    cols = 7
    for c in range(cols):
        for r in range(2):
            x = (c + 0.5 + rng.uniform(-0.25, 0.25)) / cols; y = (r * 0.5 + 0.25 + (c % 2) * 0.25 + rng.uniform(-0.07, 0.07)) % 1.0
            L = rng.uniform(0.34, 0.46); tilt = rng.uniform(-0.08, 0.08)
            dx = [rng.uniform(-0.022, 0.022) for _ in range(4)]
            pts = [(x + dx[0] + tilt * -0.5, y - L / 2), (x + dx[1] - tilt * 0.17, y - L / 6), (x + dx[2] + tilt * 0.17, y + L / 6), (x + dx[3] + tilt * 0.5, y + L / 2)]
            wmax = rng.uniform(0.040, 0.058); pk = rng.uniform(0.3, 0.6)
            sk.curve(pts, lambda t, wm=wmax, pk=pk: wm * (np.sin(np.pi * min(0.999, (t / pk * 0.5) if t < pk else 0.5 + (t - pk) / (1 - pk) * 0.5)) ** 0.85 + 0.03), None, "F")
            if rng.random() < 0.7:                                # fork
                t0 = rng.uniform(0.35, 0.6); base = pts[1]; sg = rng.choice([-1, 1])
                sk.curve([(base[0], base[1]), (base[0] + sg * 0.03, base[1] + 0.05), (base[0] + sg * 0.05, base[1] + 0.13)], wmax * 0.55, 0.004, "F")
            # thin companion stripe beside it (secondary thread)
            sg = rng.choice([-1, 1]); Lc = L * rng.uniform(0.4, 0.6); yc = y + rng.uniform(-0.1, 0.1)
            sk.curve([(x + sg * 0.095 + dx[1], yc - Lc / 2), (x + sg * 0.105 + dx[2], yc), (x + sg * 0.09 + dx[3], yc + Lc / 2)],
                     lambda t: 0.024 * np.sin(np.pi * np.clip(t, 0.02, 0.98)) ** 0.8 + 0.004, None, "G")
            if rng.random() < 0.6:                                # short dashes
                sk.curve([(x - sg * 0.07, y + L * 0.6), (x - sg * 0.065, y + L * 0.6 + 0.07)], 0.012, 0.004, "G")


# ---------------------------------------------------------------- pheasant feathers (analytic overlapping feathers)
def pheasant(w=N, h=N, nx=4, rows=10, seed=2):
    a = w / nx; Hf = 1.55 * a; dr = h / rows
    gx, gy = grid(w, h); X = gx * w; Y = gy * h
    j0 = np.floor(Y / dr).astype(int)
    shape = np.zeros((h, w), F32); best = np.full((h, w), 1e9, F32)
    U = np.zeros((h, w), F32); V = np.zeros((h, w), F32); E = np.zeros((h, w), F32); idn = np.zeros((h, w), np.int64)
    for dj in range(-5, 3):
        j = j0 + dj; cy = j * dr + dr / 2; off = (j % 2) * (a / 2)
        i = np.round((X - off) / a); cx = i * a + off
        u = X - cx; v = (Y - cy) / Hf + 0.30                 # feather top at v=0 is 0.30*Hf above its centre
        ph = np.clip((v - 0.3) / 0.7, 0, 1)
        prof = np.where(v < 0.3, 1.0, (1 - ph ** 1.75) ** 0.85)
        hw = (a / 2) * 0.985 * prof
        e = np.minimum(hw - np.abs(u), (1 - v) * Hf * 0.42)
        inside = (e > -1) & (v > 0) & (v < 1)
        take = inside & (cy <= best)
        best = np.where(take, cy, best); U = np.where(take, u, U); V = np.where(take, v, V); E = np.where(take, e, E)
        idn = np.where(take, (j % rows) * 977 + (i % nx).astype(np.int64) * 131, idn)
        shape = np.where(take, 1.0, shape)
    cov = aa(E)
    au = np.abs(U)
    outline = aa(6 - E) * cov                                          # outer thread
    rach = aa(3.0 - au) * aa(V - 0.05) * aa(0.97 - V) * cov
    ph_b = (V * Hf - 0.62 * au) / (0.075 * a); fb_ = ph_b - np.floor(ph_b)
    bars = aa((np.minimum(fb_, 0.5 - fb_) - 0.17) * 0.075 * a) * aa(E - 13)    # herringbone barbs
    # eye spot
    ru = 0.27 * a; rv = 0.20 * Hf
    q = np.sqrt((U / ru) ** 2 + ((V - 0.60) * Hf / rv) ** 2)
    qp = q * min(ru, rv)
    ring = aa((q - 0.74) * ru) * aa((1.0 - q) * ru)
    core = aa((0.5 - q) * ru) ; dot = aa((0.2 - q) * ru)
    eye_zone = aa((1.06 - q) * ru)
    F = np.maximum(outline, rach); F = np.maximum(F * (1 - eye_zone), np.maximum(ring, aa(5 - np.abs(U - 0.0)) * 0)) 
    F = np.maximum(F, np.maximum(outline, rach * (1 - eye_zone)))
    G = bars * (1 - eye_zone) * (1 - rach) + core * (1 - dot)
    H = (aa((0.12 - np.sqrt((U - 0.05 * ru) ** 2 / ru ** 2 + (((V - 0.60) * Hf + 0.1 * rv) / rv) ** 2)) * ru * 0.5)) * 0.0
    Dm = dot * (1 - outline)
    z = np.zeros((h, w), F32)
    return np.clip(F, 0, 1) * cov, np.clip(G, 0, 1) * cov, z, np.clip(Dm, 0, 1)


# ---------------------------------------------------------------- bamboo
def cell_bamboo(lay, seed=4):
    rng = np.random.default_rng(seed); sk = Sk(lay)
    for x, wd, off, L, ln in ((0.16, 0.070, 0.05, "G", 0.20), (0.50, 0.085, 0.16, "F", 0.23), (0.84, 0.072, 0.10, "G", 0.20)):
        for k in range(4):
            y0 = off + k * 0.25; y1 = y0 + 0.25
            left = []; right = []
            for t in np.linspace(0, 1, 9):
                hw = wd / 2 * (1 - 0.10 * np.sin(np.pi * t))
                left.append((x - hw, y0 + t * 0.25)); right.append((x + hw, y0 + t * 0.25))
            sk.poly(left + right[::-1], L)
            sk.ell(x, y0, wd * 0.62, 0.012, 0, L)
            sk.line([(x - wd * 0.7, y0), (x + wd * 0.7, y0)], 0.008, "D")
            sk.line([(x - wd * 0.24, y0 + 0.03), (x - wd * 0.24, y1 - 0.03)], 0.007, "D")
            # leaves from the node
            for sg in ((-1, 1) if (k + int(x * 10)) % 2 == 0 else (1,)):
                n = 3 if (k % 2 == 0) else 2
                for q in range(n):
                    phi = np.radians(rng.uniform(38, 78)) + q * 0.12
                    ang = np.arctan2(np.cos(phi) * 0.9, sg * np.sin(phi))
                    bx, by = x + sg * wd * 0.5, y0 + 0.006
                    sk.curve([(bx, by), (bx + sg * 0.035, by + 0.012 * (q + 1))], 0.012, 0.007, L)
                    leaf_len = ln * rng.uniform(0.85, 1.1)
                    sx, sy = bx + sg * 0.035, by + 0.012 * (q + 1)
                    sk.petal(sx, sy, ang, leaf_len, 0.046, L, p=0.55, q=0.8)
                    sk.curve([(sx + 0.03 * np.cos(ang), sy + 0.03 * np.sin(ang)), (sx + 0.8 * leaf_len * np.cos(ang), sy + 0.8 * leaf_len * np.sin(ang))], 0.008, 0.004, "D")


# ---------------------------------------------------------------- plum blossom
def plum_flower(sk, L="F", rot=0.0):
    for k in range(5):
        a = rot + 2 * np.pi * k / 5
        sk.circ(0.56 * np.cos(a), 0.56 * np.sin(a), 0.44, L)
    sk.circ(0, 0, 0.5, L)
    for k in range(5):                                   # gaps between petals + notch
        a = rot + 2 * np.pi * (k + 0.5) / 5
        sk.curve([(0.32 * np.cos(a), 0.32 * np.sin(a)), (1.05 * np.cos(a), 1.05 * np.sin(a))], 0.05, 0.03, "D")
    sk.circ(0, 0, 0.27, "D"); sk.circ(0, 0, 0.22, "G")
    for k in range(5):
        a = rot + 2 * np.pi * (k + 0.5) / 5
        sk.curve([(0.10 * np.cos(a), 0.10 * np.sin(a)), (0.60 * np.cos(a), 0.60 * np.sin(a))], 0.025, 0.012, "H")
        sk.circ(0.64 * np.cos(a), 0.64 * np.sin(a), 0.05, "H")


def cell_plum(lay):
    sk = Sk(lay)
    xs = np.linspace(-0.2, 1.2, 40)
    trunk = [(x, 0.60 - 0.16 * np.sin(2 * np.pi * (x - 0.05))) for x in xs]
    sk.curve(trunk, 0.06, 0.06, "G")
    def twig(x, up, ln, fl, rot, r):
        y = 0.60 - 0.16 * np.sin(2 * np.pi * (x - 0.05))
        tip = (x + 0.06 * up, y - ln * up)
        mid = (x + 0.01 * up, y - 0.5 * ln * up)
        sk.curve([(x, y), mid, tip], 0.028, 0.012, "G")
        if fl: plum_flower(Sk(lay, tip[0], tip[1], r, rot), "F")
        else:
            sk.circ(tip[0], tip[1], 0.03, "F"); sk.circ(tip[0] + 0.012, tip[1] - 0.01, 0.01, "D")
    twig(0.18, 1, 0.26, True, 0.3, 0.125)
    twig(0.37, -1, 0.20, False, 0, 0)
    twig(0.55, 1, 0.34, True, 0.9, 0.14)
    twig(0.74, -1, 0.26, True, 0.1, 0.12)
    twig(0.90, 1, 0.15, False, 0, 0)
    sk.curve([(0.62, 0.43), (0.70, 0.30), (0.74, 0.20)], 0.016, 0.006, "G")
    sk.circ(0.74, 0.20, 0.028, "F")
    for x, y in ((0.08, 0.16), (0.40, 0.12), (0.86, 0.28), (0.30, 0.90), (0.64, 0.92), (0.95, 0.88)):     # fallen petals
        sk.petal(x, y, x * 20, 0.05, 0.035, "G")



def feather_fan(sk, x, y, angs, lens, wd, L="F", back=None, vein=True):
    """fan of overlapping feathers (petals) from a pivot, drawn in order; each gets a gap line against what is behind it"""
    for a, ln in zip(angs, lens):
        sk.petal(x, y, a, ln + 0.012, wd + 0.016, "x", p=0.62, q=0.8)
        sk.petal(x, y, a, ln, wd, L, p=0.62, q=0.8)
        if vein:
            sk.curve([(x + 0.1 * ln * np.cos(a), y + 0.1 * ln * np.sin(a)), (x + 0.82 * ln * np.cos(a), y + 0.82 * ln * np.sin(a))], 0.012, 0.005, "D")


def peony(sk, L1="G", L2="F"):
    for k in range(7):
        a = 2 * np.pi * k / 7 + 0.2
        sk.circ(0.62 * np.cos(a), 0.62 * np.sin(a), 0.34, L1)
    sk.circ(0, 0, 0.62, L1)
    for k in range(6):
        a = 2 * np.pi * k / 6
        sk.circ(0.42 * np.cos(a), 0.42 * np.sin(a) , 0.3 + 0.03, "x"); sk.circ(0.42 * np.cos(a), 0.42 * np.sin(a), 0.3, L2)
    for k in range(5):
        a = 2 * np.pi * k / 5 + 0.5
        sk.circ(0.2 * np.cos(a), 0.2 * np.sin(a), 0.2 + 0.03, "x"); sk.circ(0.2 * np.cos(a), 0.2 * np.sin(a), 0.2, L2)
        sk.arc(0.2 * np.cos(a), 0.2 * np.sin(a), 0.12, a + 0.3, a + 2.3, 0.025, "D")
    sk.circ(0, 0, 0.1, "x"); sk.circ(0, 0, 0.08, "G")
    for k in range(6):
        sk.circ(0.045 * np.cos(k + 1), 0.045 * np.sin(k + 1), 0.012, "D")


def phoenix(sk):
    """phoenix in flight facing right: wing fan up, three streaming tail feathers with eyes, crest; local unit ~ cell width"""
    for pts, pl in (([(-0.13, 0.07), (-0.27, 0.10), (-0.38, 0.20), (-0.36, 0.33), (-0.43, 0.43)], 1.0),
                    ([(-0.10, 0.09), (-0.19, 0.19), (-0.20, 0.31), (-0.28, 0.42), (-0.25, 0.50)], 1.0),
                    ([(-0.07, 0.09), (-0.10, 0.19), (-0.02, 0.31), (-0.05, 0.42), (0.05, 0.50)], 1.0)):
        sk.curve(pts, 0.026, 0.012, "F")
        P = cr(pts, 80); u_, T_, N_ = frames(P)
        for uq, ln, wd in ((0.45, 0.20, 0.075), (0.62, 0.21, 0.08), (0.80, 0.22, 0.085)):          # leaf plumes along the stem, alternating sides
            q = int(np.searchsorted(u_, uq)); sg = 1 if uq != 0.62 else -1
            a = np.arctan2(T_[q][1], T_[q][0]) + sg * 0.55
            sk.petal(P[q][0], P[q][1], a, ln, wd, "x", p=0.6)
            sk.petal(P[q][0], P[q][1], a, ln - 0.012, wd - 0.012, "F", p=0.6)
            sk.curve([(P[q][0] + 0.03 * np.cos(a), P[q][1] + 0.03 * np.sin(a)), (P[q][0] + 0.7 * ln * np.cos(a), P[q][1] + 0.7 * ln * np.sin(a))], 0.01, 0.004, "D")
        q = int(np.searchsorted(u_, 1.0) - 1); a = np.arctan2(T_[q][1], T_[q][0])
        sk.petal(P[q][0] - 0.02 * np.cos(a), P[q][1] - 0.02 * np.sin(a), a, 0.17, 0.085, "F", p=0.6)
        sk.circ(P[q][0] + 0.045 * np.cos(a), P[q][1] + 0.045 * np.sin(a), 0.018, "D")
    sk.ell(0.0, 0.02, 0.16, 0.078, -0.45, "F")                                              # body
    sk.curve([(0.10, -0.05), (0.21, -0.13), (0.20, -0.25), (0.27, -0.32)], 0.075, 0.042, "F")  # neck
    sk.circ(0.285, -0.345, 0.047, "F")                                                      # head
    sk.poly([(0.325, -0.36), (0.415, -0.337), (0.328, -0.32)], "F")
    sk.circ(0.295, -0.355, 0.012, "D")
    for q, (p0, p1, p2) in enumerate([((0.27, -0.385), (0.22, -0.45), (0.12, -0.47)), ((0.285, -0.39), (0.27, -0.47), (0.19, -0.51)),
                                      ((0.30, -0.385), (0.31, -0.46), (0.27, -0.53))]):
        sk.curve([p0, p1, p2], 0.024, 0.004, "F")
    sk.curve([(0.34, -0.31), (0.34, -0.26), (0.37, -0.22)], 0.016, 0.006, "G")           # wattle
    ang = np.radians(np.linspace(-158, -42, 8))
    feather_fan(sk, 0.02, -0.04, ang, [0.30, 0.34, 0.37, 0.39, 0.39, 0.37, 0.33, 0.28], 0.095, "G")
    feather_fan(sk, 0.02, -0.04, np.radians(np.linspace(-150, -50, 7)), [0.19, 0.22, 0.24, 0.25, 0.25, 0.23, 0.20], 0.085, "F")
    for k in range(5):
        a = np.radians(-150 + k * 25); sk.circ(0.02 + 0.075 * np.cos(a), -0.04 + 0.075 * np.sin(a), 0.026, "x"); sk.circ(0.02 + 0.075 * np.cos(a), -0.04 + 0.075 * np.sin(a), 0.022, "G")
    sk.curve([(0.04, 0.08), (0.10, 0.17), (0.19, 0.19)], 0.024, 0.012, "F")                # leg
    for q in (-1, 0, 1): sk.curve([(0.19, 0.19), (0.23, 0.19 + 0.03 * q), (0.26, 0.19 + 0.045 * q)], 0.012, 0.004, "H")


def cell_phoenix(lay):
    phoenix(Sk(lay, 0.50, 0.46, 0.9, 0.0))
    peony(Sk(lay, 0.80, 0.80, 0.115, 0.1))
    for x, y, a in ((0.69, 0.92, 2.6), (0.93, 0.68, -0.4)):
        leaf(Sk(lay), x, y, a, 0.12, 0.06, "G", veins=1)
    curl(Sk(lay), 0.08, 0.92, -0.35, 0.18, 0.025, 0.012, cw=1, L="G")


def crane(sk):
    """crane in flight facing right: raised wings, long neck and legs"""
    sk.curve([(-0.04, 0.05), (-0.25, 0.09), (-0.46, 0.17)], 0.016, 0.006, "F"); sk.curve([(-0.06, 0.07), (-0.25, 0.14), (-0.44, 0.24)], 0.014, 0.006, "F")  # legs
    for a in (0.5, 0.25): sk.line([(-0.46, 0.17), (-0.50, 0.17 + 0.03 * np.sin(a * 6))], 0.006, "H")
    far = np.radians(np.linspace(-135, -78, 6)); feather_fan(sk, 0.06, -0.02, far, [0.40, 0.42, 0.43, 0.42, 0.38, 0.32], 0.07, "G", vein=False)
    sk.ell(0.0, 0.0, 0.17, 0.062, -0.12, "F")
    sk.curve([(0.13, -0.02), (0.23, -0.09), (0.27, -0.20), (0.33, -0.27), (0.42, -0.29)], 0.045, 0.024, "F")
    sk.ell(0.45, -0.295, 0.036, 0.023, 0.0, "F"); sk.poly([(0.48, -0.30), (0.64, -0.283), (0.48, -0.283)], "F")
    sk.circ(0.455, -0.30, 0.008, "D"); sk.circ(0.44, -0.317, 0.014, "H")
    near = np.radians(np.linspace(-170, -48, 9)); feather_fan(sk, 0.03, -0.03, near, [0.40, 0.45, 0.48, 0.50, 0.50, 0.48, 0.44, 0.38, 0.30], 0.078, "F")
    for k in range(6):
        a = np.radians(-165 + k * 22); cx, cy = 0.03 + 0.10 * np.cos(a), -0.03 + 0.10 * np.sin(a)
        sk.circ(cx, cy, 0.03, "x"); sk.circ(cx, cy, 0.026, "G"); sk.circ(cx, cy, 0.01, "D")
    feather_fan(sk, -0.14, 0.02, np.radians([160, 175, -170]), [0.17, 0.2, 0.17], 0.045, "F", vein=False)  # tail


def pine(sk, L="G"):
    sk.curve([(-0.2, 0.1), (-0.05, 0.0), (0.1, -0.03), (0.22, -0.12)], 0.028, 0.012, L)
    for x, y, r in ((-0.1, 0.07, 0.085), (0.06, -0.01, 0.095), (0.2, -0.11, 0.08), (-0.2, 0.0, 0.06)):
        sk.circ(x, y, r * 0.35, L)
        for k in range(14):
            a = 2 * np.pi * k / 14
            sk.curve([(x + 0.3 * r * np.cos(a), y + 0.3 * r * np.sin(a)), (x + r * np.cos(a), y + r * np.sin(a))], 0.012, 0.004, "H")


def cell_crane(lay):
    crane(Sk(lay, 0.45, 0.55, 0.80, 0.0))
    ruyi_head(Sk(lay, 0.80, 0.86, 0.20, 0.35), "G")
    curl(Sk(lay), 0.74, 0.90, np.pi - 0.1, 0.2, 0.04, 0.016, cw=1, bend=0.5, r0=0.06, L="G"); curl(Sk(lay), 0.84, 0.95, 0.3, 0.1, 0.03, 0.012, cw=-1, bend=0.5, r0=0.04, L="G")
    pine(Sk(lay, 0.24, 0.14, 0.7, 0.0))
    curl(Sk(lay), 0.22, 0.72, -0.4, 0.2, 0.04, 0.016, cw=-1, bend=0.6, r0=0.06, L="G")



# ============================================================================ borders (1024 x 256 strips, tile along u; central 70% in v)
def border_rules(lay, f0=0.20):
    u = 256 / lay.w; H = lay.h / lay.w; sk = Sk(lay)
    for f, sg in ((f0, 1), (1 - f0, -1)):
        sk.line([(-0.1, f * H), (1.1, f * H)], 0.026 * u, "F")
        sk.line([(-0.1, (f + 0.05 * sg) * H), (1.1, (f + 0.05 * sg) * H)], 0.009 * u, "G")
        n = int(round(16 * lay.w / 256))
        for k in range(n):
            sk.circ((k + 0.5) / n, (f + 0.09 * sg) * H, 0.012 * u, "G")


def strip(fn, cw, nrep, seed=1, ss=4, **kw):
    lay = Lay(cw, 256, ss, True, False); fn(lay)
    return tiled(lay.arr(), nrep, 1)


def band_mask(w=N, h=256, y0=0.15, y1=0.85):
    _, gy = grid(w, h)
    return (ss(y0 - 0.012, y0 + 0.012, gy) * (1 - ss(y1 - 0.012, y1 + 0.012, gy))).astype(F32)


def border(name, fn, cw, nrep, seed=1, **kw):
    border_cells = strip(fn, cw, nrep)
    band = band_mask()
    brocade(name, *border_cells, seed=seed, w=N, h=256, band=band, dark=band * 0.8, **kw)


def cell_border_cloud(lay):
    border_rules(lay)
    ruyi_head(Sk(lay, 0.5, 0.50, 0.42, 0.0), "E")
    curl(Sk(lay), 0.40, 0.64, np.pi, 0.22, 0.045, 0.018, cw=1, bend=0.5, L="G")
    curl(Sk(lay), 0.60, 0.64, 0.0, 0.22, 0.045, 0.018, cw=-1, bend=0.5, L="G")
    Sk(lay).circ(0.0, 0.5, 0.03, "F"); Sk(lay).circ(1.0, 0.5, 0.03, "F")


def cell_border_lotus(lay):
    border_rules(lay)
    sk = Sk(lay)
    sk.curve([(-0.2, 0.58), (0.0, 0.50), (0.25, 0.60), (0.5, 0.50), (0.75, 0.60), (1.0, 0.50), (1.2, 0.58)], 0.02, 0.02, "G")
    leaf(sk, 0.02, 0.50, -0.6, 0.20, 0.10, "G", veins=2); leaf(sk, 0.02, 0.52, 0.6, 0.20, 0.10, "G", veins=2)
    leaf(sk, 0.98, 0.50, np.pi + 0.6, 0.20, 0.10, "G", veins=2); leaf(sk, 0.98, 0.52, np.pi - 0.6, 0.20, 0.10, "G", veins=2)
    lotus_flower(Sk(lay, 0.5, 0.5, 0.17, 0.2))
    bud(sk, 0.27, 0.40, -2.2); bud(sk, 0.73, 0.40, -0.95)


def cell_border_keyfret(lay):
    border_rules(lay)
    sk = Sk(lay)
    for i in range(2):
        fret_unit(sk, 0.03 + 0.5 * i, 0.29, 0.44, i % 2 == 1, wd=0.27)
    for x in (0.0, 0.5):
        sk.poly([(x - 0.022, 0.5), (x, 0.478), (x + 0.022, 0.5), (x, 0.522)], "G")


def cell_border_wave(lay):
    border_rules(lay)
    sk = Sk(lay)
    for k in range(4):                                         # small seigaiha row along the bottom
        cx = (k + 0.5) * 0.25
        for r, L in ((0.125, "F"), (0.085, "G"), (0.048, "F")):
            sk.arc(cx, 0.73, r, np.pi, 2 * np.pi, 0.018, L)
        sk.arc(cx + 0.125, 0.73, 0.125, np.pi, 2 * np.pi, 0.018, "F")
    curl(sk, 0.04, 0.60, -1.15, 0.30, 0.07, 0.025, cw=1, bend=1.0, r0=0.095, turns=1.3, L="F")
    curl(sk, 0.52, 0.60, -1.15, 0.30, 0.07, 0.025, cw=1, bend=1.0, r0=0.095, turns=1.3, L="F")
    for x, y in ((0.30, 0.52), (0.36, 0.46), (0.42, 0.55), (0.80, 0.52), (0.86, 0.46), (0.92, 0.55)):
        sk.circ(x, y, 0.016, "G")


def cell_border_dragon(lay):
    border_rules(lay)
    H = lay.h / lay.w
    sk = Sk(lay, 0.40, H / 2, 1.0)
    spine = [(0.34, -0.01), (0.22, -0.075), (0.08, -0.03), (-0.06, 0.06), (-0.20, 0.035), (-0.30, -0.05), (-0.41, 0.02)]
    dragon(sk, spine, 0.052, 0.008, 0.40, ((0.34, 1), (0.64, -1)), ticks=10, pearl=(0.55, -0.02, 0.026), lk=0.27, mane=False)
    curl(sk, 0.12, 0.10, np.pi, 0.12, 0.018, 0.008, cw=1, bend=0.5, r0=0.035, L="G")
    curl(sk, -0.20, -0.10, 0.0, 0.12, 0.018, 0.008, cw=1, bend=0.5, r0=0.035, L="G")
    curl(sk, 0.38, 0.10, 0.2, 0.10, 0.016, 0.008, cw=-1, bend=0.5, r0=0.03, L="G")


@texset("border_dragon", "embroidered border strip, 1024x256: running dragon chasing a pearl between double rules and beads. uv = tiles per metre (u along the border 2.5 = 40 cm per tile, v 8); the pattern is the central 70% of v, the outer 15% on each side is plain ground",
        (2.5, 8), "#f01828", "robe hem, cuff, collar border", size=(1024, 256), group="cloth", **CLOTH, dirt=0.35)
def _border_dragon(name):
    border(name, cell_border_dragon, 512, 2, seed=11)


@texset("border_wave", "embroidered border strip, 1024x256: breaking wave curls over a seigaiha arc row. uv = (2.5, 8) tiles per metre (u along 40 cm); pattern in the central 70% of v, plain ground outside",
        (2.5, 8), "#1a90e8", "robe hem, skirt border", size=(1024, 256), group="cloth", **CLOTH, dirt=0.35)
def _border_wave(name):
    border(name, cell_border_wave, 256, 4, seed=12)


@texset("border_keyfret", "embroidered border strip, 1024x256: row of double-line square spirals (leiwen) between rules. uv = (2.5, 8) tiles per metre; pattern in the central 70% of v, plain ground outside",
        (2.5, 8), "#3a58d8", "collar, cuff, belt border", size=(1024, 256), group="cloth", **CLOTH, dirt=0.35)
def _border_keyfret(name):
    border(name, cell_border_keyfret, 256, 4, seed=13)


@texset("border_lotus", "embroidered border strip, 1024x256: lotus flowers, leaves and buds on a vine between rules. uv = (2.5, 8) tiles per metre; pattern in the central 70% of v, plain ground outside",
        (2.5, 8), "#10b078", "robe hem, sleeve border", size=(1024, 256), group="cloth", **CLOTH, dirt=0.35)
def _border_lotus(name):
    border(name, cell_border_lotus, 256, 4, seed=14)


@texset("border_cloud", "embroidered border strip, 1024x256: row of ruyi cloud heads with spiral tails between rules. uv = (2.5, 8) tiles per metre; pattern in the central 70% of v, plain ground outside",
        (2.5, 8), "#6a2cf0", "robe hem, sash border", size=(1024, 256), group="cloth", **CLOTH, dirt=0.35)
def _border_cloud(name):
    border(name, cell_border_cloud, 256, 4, seed=15)



# ============================================================================ the 13 brocades
def _bro(name, cell_fn, cw, nx, drop=0.0, seed=1, ny=None, **kw):
    F, G, H, D = tiled(draw_cell(cell_fn, cw), nx, ny, drop)
    brocade(name, F, G, H, D, seed=seed, **kw)


@texset("brocade_dragon", "dragon roundels: coiled dragon with pearl in a double ring, ruyi cloud flowers at the corners; 2x2 roundels per tile (uv 5: roundel about 8 cm). gold thread = cord_tint, has_cord=0 for tone-on-tone",
        (5, 5), "#f01828", "robe, surcoat, banner cloth", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_dragon_blue", {"tint": "#2a50f0", "cord_tint": [0.95, 0.68, 0.2]})])
def _brocade_dragon(name): _bro(name, cell_dragon, 512, 2, seed=21)


@texset("brocade_cloud", "yunwen: four ruyi heads and spiral cloud scrolls per medallion, 2x2 medallions per tile (uv 5: about 10 cm)",
        (5, 5), "#6a2cf0", "robe, sash, banner cloth", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_cloud_green", {"tint": "#10b078"})])
def _brocade_cloud(name): _bro(name, cell_cloud, 512, 2, seed=22)


@texset("brocade_lotus", "lotus flowers (two petal rings, seed pod), round peltate leaves and buds, 2x2 flowers per tile (uv 5: flower about 7 cm)",
        (5, 5), "#10b078", "robe, sleeve, drapery", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_lotus_rose", {"tint": "#e0507a"})])
def _brocade_lotus(name): _bro(name, cell_lotus, 512, 2, seed=23)


@texset("brocade_phoenix", "phoenix in flight: raised wing fan, crest, three plume tails, with peony and leaves; half-drop 2x2 per tile (uv 5: about 10 cm)",
        (5, 5), "#d81aa0", "robe, cape", group="cloth", **CLOTH, dirt=0.35)
def _brocade_phoenix(name): _bro(name, cell_phoenix, 512, 2, drop=0.5, seed=24)


@texset("brocade_crane", "cranes in flight over ruyi clouds and pine sprigs; half-drop 2x2 per tile (uv 5: about 10 cm)",
        (5, 5), "#1a9ad8", "robe, sleeve, drapery", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_crane_white", {"tint": [1.5, 1.5, 1.65], "cord_tint": [0.55, 0.6, 0.75]})])
def _brocade_crane(name): _bro(name, cell_crane, 512, 2, drop=0.5, seed=25)


@texset("brocade_diamond", "diamond lattice with a four-petal flower in every second diamond and a rosette in the others, nodes at the crossings; 4x4 per tile (uv 6: diamond about 4 cm)",
        (6, 6), "#d84a1e", "robe lining, trousers, banner", group="cloth", **CLOTH, dirt=0.35)
def _brocade_diamond(name): _bro(name, cell_diamond, 256, 4, seed=26)


@texset("brocade_coin", "overlapping coins (round with square hole) with a ring of lugs, over/under gaps where they cross; 4x4 coins per tile (uv 5: coin about 6.5 cm)",
        (5, 5), "#18b838", "robe, sash, hanging", group="cloth", **CLOTH, dirt=0.35)
def _brocade_coin(name): _bro(name, cell_coin, 512, 2, seed=27)


@texset("brocade_wave", "seigaiha: overlapping concentric arcs with a water-curl spiral in each, 4 units across the tile (uv 4.5: unit about 5.5 cm)",
        (4.5, 4.5), "#10a8b0", "robe, skirt, banner", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_wave_navy", {"tint": "#2a50f0"})])
def _brocade_wave(name):
    F, G, H, D = seigaiha(N, N, 4)
    brocade(name, F, G, H, D, seed=28)


@texset("brocade_plum", "plum blossoms: five-petal flowers, buds and falling petals on a wavy branch; 2x2 per tile (uv 5: about 10 cm)",
        (5, 5), "#e82a68", "robe, lady's garment, drapery", group="cloth", **CLOTH, dirt=0.35)
def _brocade_plum(name): _bro(name, cell_plum, 512, 2, seed=29)


@texset("brocade_bamboo", "bamboo: three stalks with nodes, highlights and hanging leaf sprays; one repeat per tile (uv 4: node spacing about 6 cm)",
        (4, 4), "#30b030", "robe, scholar's garment", group="cloth", **CLOTH, dirt=0.35)
def _brocade_bamboo(name): _bro(name, cell_bamboo, 1024, 1, seed=30)


@texset("brocade_tiger", "tiger-stripe weave: irregular tapered woven bands with forks and companion thin stripes; the stripes are the motif (cord_tint default is dark brown thread). uv 4",
        (4, 4), "#ff8a10", "tiger-skin cloak, trousers, war banner", group="cloth", **{**CLOTH, "cord_tint": [0.055, 0.028, 0.012]}, dirt=0.45)
def _brocade_tiger(name):
    F, G, H, D = draw_cell(cell_tiger, 1024)
    ox = (fb(20, 3, 7) - 0.5) * 16; oy = (fb(20, 3, 8) - 0.5) * 16
    F, G, H, D = [warp(a, ox, oy) for a in (F, G, H, D)]
    brocade(name, F, G, H, D, seed=31, motif_luma=0.8, ground_luma=0.6)


@texset("brocade_keyfret", "leiwen: double-line square spirals, mirrored in a checker, with diamond studs; 4x4 per tile (uv 5: spiral about 5 cm)",
        (5, 5), "#3a58d8", "robe, belt, banner cloth", group="cloth", **CLOTH, dirt=0.35,
        presets=[("brocade_keyfret_red", {"tint": "#e0202a"})])
def _brocade_keyfret(name): _bro(name, cell_keyfret, 512, 2, seed=32)


@texset("brocade_pheasant", "pheasant feathers: overlapping feathers with rachis, herringbone barbs and an eye spot, 4 across the tile (uv 5: feather about 5 cm wide)",
        (5, 5), "#9a3c10", "robe, cloak, military banner", group="cloth", **CLOTH, dirt=0.35)
def _brocade_pheasant(name):
    F, G, H, D = pheasant(N, N, 4)
    brocade(name, F, G, H, D, seed=33)


# ============================================================================ ribbons (1024, uv about 12)
def weave_over(overfn, tx, ty, seed=0, w=N, h=N, slub=0.3, round_=0.8, tone=(0.85, 0.15)):
    """like texlib.weave but with a custom binding: overfn(i, j) -> bool (warp over weft), tone = brightness of the thread on top"""
    gx, gy = grid(w, h); px = gx * tx; py = gy * ty
    i = np.floor(px).astype(int); j = np.floor(py).astype(int); fx = px - i; fy = py - j
    over = overfn(i, j)
    prof_w = np.sqrt(np.clip(1 - (2 * fx - 1) ** 2, 0, 1)) ** round_; prof_f = np.sqrt(np.clip(1 - (2 * fy - 1) ** 2, 0, 1)) ** round_
    hw = np.where(over, 0.62 + 0.38 * prof_w, 0.15 + 0.30 * prof_w * (0.5 + 0.5 * np.sin(np.pi * fy)))
    hf = np.where(~over, 0.62 + 0.38 * prof_f, 0.15 + 0.30 * prof_f * (0.5 + 0.5 * np.sin(np.pi * fx)))
    r = np.random.default_rng(seed); tvw = r.random(tx + 1).astype(F32); tvf = r.random(ty + 1).astype(F32)
    tv = np.where(over, tone[0] + 0.2 * (tvw[i % tx] - 0.5), tone[1] + 0.2 * (tvf[j % ty] - 0.5)).astype(F32)
    cav = np.clip(1 - np.where(over, prof_w, prof_f) * 1.2, 0, 1) * 0.8 + (~over) * 0.2
    return dict(h=np.where(over, hw, hf).astype(F32), warp=over.astype(F32), tv=tv, cav=cav.astype(F32))


@texset("ribbon_stripe", "hair ribbon / sash: warp stripes (twill, plain-weave band, dark rules) with a thin satin gold rule and double fine lines; 2 repeats across (uv 12: about 4 cm per repeat)",
        (12, 12), "#e01838", "hair ribbon, sash, belt, wrist band", group="cloth", **CLOTH, dirt=0.3,
        presets=[("ribbon_stripe_blue", {"tint": "#2040c8"})])
def _ribbon_stripe(name):
    gx, _ = grid(N, N)
    f = (gx * 2) % 1.0
    def rng(a, b, e=0.004): return ss(a - e, a + e, f) * (1 - ss(b - e, b + e, f))
    F = np.zeros((N, N), F32); G = np.zeros((N, N), F32)
    Hh = rng(0.215, 0.235)                                                 # gold rule
    G = np.maximum(rng(0.445, 0.455), rng(0.475, 0.485))                  # double fine lines
    dark = np.maximum(rng(0.0, 0.20) * 0.9, np.maximum(rng(0.20, 0.215) * 1.1, rng(0.235, 0.25) * 1.1))
    band = rng(0.25, 0.42)
    brocade(name, F, G, Hh.astype(F32), np.zeros((N, N), F32), seed=41, tx=160, band=band, dark=np.clip(dark, 0, 1), motif_luma=0.9, nstr=3.2)


@texset("ribbon_chevron", "hair ribbon / sash: herringbone chevron twill (zig-zag boundary, mirrored diagonals) with a thin gold zig-zag line; uv 12",
        (12, 12), "#2a58e0", "hair ribbon, sash, belt", group="cloth", **CLOTH, dirt=0.3,
        presets=[("ribbon_chevron_green", {"tint": "#1fa05a"})])
def _ribbon_chevron(name):
    tx = ty = 192; B = 24; Z = 24
    def over(i, j):
        tri = np.abs(((j + Z) % (2 * Z)) - Z)
        blk = np.floor((i - tri) / B).astype(int)
        sg = np.where(blk % 2 == 0, 1, -1)
        return ((i - sg * j) % 4) < 2
    g = weave_over(over, tx, ty, 5, N, N, tone=(0.92, 0.10))
    # gold zig-zag at every second boundary (in thread units, u = i - tri(j))
    gx, gy = grid(N, N); i_ = gx * tx; j_ = gy * ty
    tri = np.abs(((j_ + Z) % (2 * Z)) - Z); u = (i_ - tri) / B
    near = np.abs(u - np.round(u)) * B * (N / tx)                           # px from the nearest boundary
    on = (np.round(u) % 2 == 0)
    Hm = (aa(2.6 - near) * on).astype(F32)
    z = np.zeros((N, N), F32)
    brocade(name, z, z, Hm, z, seed=42, tx=tx, gweave=g, motif_luma=0.9, nstr=3.4)


def cell_ribbon_cloud(lay):
    ruyi_head(Sk(lay, 0.5, 0.50, 0.46, 0.0), "E")
    curl(Sk(lay), 0.36, 0.66, np.pi, 0.17, 0.05, 0.02, cw=1, bend=0.5, r0=0.07, L="G")
    curl(Sk(lay), 0.64, 0.66, 0.0, 0.17, 0.05, 0.02, cw=-1, bend=0.5, r0=0.07, L="G")
    for x, y in ((0.5, 0.0), (0.5, 1.0), (0.12, 0.5), (0.88, 0.5)):                    # dots inside the cell (half-drop tiling)
        Sk(lay).circ(x, y, 0.04, "F")


@texset("ribbon_cloud", "hair ribbon / sash: small repeating ruyi cloud heads with spiral tails and dots, half-drop 8x8 per tile (uv 12: about 1 cm)",
        (12, 12), "#6a2cf0", "hair ribbon, sash, trim", group="cloth", **CLOTH, dirt=0.3)
def _ribbon_cloud(name):
    F, G, H, D = tiled(draw_cell(cell_ribbon_cloud, 128, ss=6), 8, 8, 0.5)
    brocade(name, F, G, H, D, seed=43, tx=160, nstr=3.2)


# <<<PATTERNS>>>

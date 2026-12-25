"""Armor plate, scale, mail, lacquer, jade and metal sets (group "armor").  Neutral grey metals (tint gives gold, bronze, steel),
baked colours where the colour is part of the look (jade, rhino lacquer, patina, black iron with orange).  See texlib.py for the API."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import texlib as T
from texlib import *

STEEL = (1.45, 1.5, 1.6)
GOLD = (1.75, 1.12, 0.42)


# ------------------------------------------------------------------ shared helpers
def metal_pbr(h, rnd=0.0, seed=0, base=0.46, spread=0.16, rust=0.5, grime=1.0, wear=1.0, rough0=0.40, rustcol=(0.30, 0.15, 0.075), fine=None, big=None):
    """standard worn-metal maps from a height field (same recipe as texgen.py): returns col (HxWx3), rough, metal, ao, wear mask, cavity mask"""
    fine = fbm(16, 6, seed + 1) if fine is None else fine
    big = fbm(4, 5, seed + 2) if big is None else big
    cav, edge = masks(h)
    wearm = ss(0.18, 0.55, edge * (0.55 + fine * 0.9)) * wear
    grimem = np.clip(cav * 1.1 + ss(0.52, 0.75, big) * 0.45, 0, 1) * (1 - wearm * 0.8) * grime
    rustm = ss(0.56, 0.72, fbm(8, 6, seed + 3)) * (0.35 + cav) * (1 - wearm) * rust
    lum = base + rnd * spread + (fine - 0.5) * 0.22 + wearm * 0.38 - grimem * 0.24
    col = gray(lum) * (1 - rustm[..., None] * 0.75) + np.array(rustcol, F32) * rustm[..., None] * 0.75
    rough = np.clip(rough0 + (fine - 0.5) * 0.30 + grimem * 0.36 + rustm * 0.35 - wearm * 0.17 + rnd * 0.07, 0.10, 1)
    metal = np.clip(1 - rustm * 0.75 - grimem * 0.25, 0, 1)
    ao = np.clip(1 - cav * 0.95, 0.12, 1)
    return col, rough, metal, ao, wearm, cav


def scratches(n=200, length=(0.03, 0.16), seed=3, w=N, amp=1.0, vertical=None):
    """thin scratch mask 0..1 (periodic)"""
    r = np.random.default_rng(seed); gx, gy = grid(w)
    sc = np.zeros((w, w), F32)
    for k in range(n):
        cx, cy = r.random(), r.random()
        a = r.random() * np.pi if vertical is None else vertical + (r.random() - 0.5) * 0.4
        l = r.uniform(*length)
        dx = (gx - cx + 0.5) % 1 - 0.5; dy = (gy - cy + 0.5) % 1 - 0.5
        p = dx * np.cos(a) + dy * np.sin(a); q = -dx * np.sin(a) + dy * np.cos(a)
        sc = np.maximum(sc, (1 - ss(0.0003, 0.0010, np.abs(q))) * (1 - ss(0.6, 1, np.abs(p) / l * 2)) * r.uniform(0.3, 1))
    return sc * amp


def dents(n, size, depth, seed, w=N, jitter=0.4, ring=0.0, bowl=False):
    """overlapping round hammer dents (periodic, evaluated on small patches), height field around 0, dents negative.
    ring > 0 adds a raised lip around each dent"""
    r = np.random.default_rng(seed); h = np.zeros((w, w), F32)
    for k in range(n):
        cx, cy = r.random() * w, r.random() * w
        s = size * w * r.uniform(1 - jitter, 1 + jitter); d = depth * r.uniform(0.5, 1)
        R = int(s * 3.2) + 1
        ax = np.arange(-R, R + 1)
        ix = (int(cx) + ax) % w; iy = (int(cy) + ax) % w
        q = (ax[None, :] ** 2 + ax[:, None] ** 2) / s ** 2
        patch = -(np.clip(1 - q / 4.0, 0, 1) ** 2 if bowl else np.exp(-q)) * d
        if ring: patch += ring * d * np.exp(-((np.sqrt(q) - 1.45) ** 2) * 3.0)
        h[np.ix_(iy, ix)] += patch.astype(F32)
    return h


def rrect(u, v, hx, hy, rad):
    """signed distance to a rounded rectangle centred at 0 with half sizes hx, hy and corner radius rad (negative inside)"""
    qx = np.abs(u) - (hx - rad); qy = np.abs(v) - (hy - rad)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad


def metal_set(name, h, rnd, seed, nstr, gap=None, base=0.43, rust=0.6, rough0=0.38, grain=1.0, scr=1.0, spread=0.16, alpha=None, extra=None, wear=1.0, grime=1.0, dent=1.0):
    """adds micro grain and scratches to a plate height field, derives the worn-metal maps and writes the set"""
    h = h + (fbm(100, 3, seed + 9) - 0.5) * 0.045 * grain + dents(int(240 * dent), 0.010, 0.05, seed + 7, ring=0.35)
    sc = scratches(130, seed=seed + 4) * scr
    h = gblur(h - sc * 0.03, 0.7)
    col, rough, metal, ao, wearm, cav = metal_pbr(h, rnd, seed, base=base, rust=rust, rough0=rough0, spread=spread, wear=wear, grime=grime)
    col = col + sc[..., None] * 0.20; rough = np.clip(rough - sc * 0.10, 0.08, 1)
    if gap is not None: ao = ao * np.where(gap, 0.35, 1.0)
    if extra is not None: col, rough, metal, ao, h = extra(col, rough, metal, ao, h)
    finish(name, h, col, rough, metal, ao, alpha=alpha, nstr=nstr)


def cell_hash(idx, seed=8):
    return hash01(idx, seed)


# ------------------------------------------------------------------ overlapping rows of plates / scales
def plates(cols, rows, shape, stagger=0.0, ext=0.3, w=N, profile=None):
    """Rows of plates; an upper row hangs over the row below.  shape(u, vb) -> signed distance (negative inside) with u in -.5..5 across the plate
    and vb = distance above the visible bottom edge (0 at the bottom edge, L = 1 + ext at the top).  Returns dict of H (height, -1 in gaps),
    idx (plate id), U, VB, gap, vl (distance from the top)."""
    gx, gy = grid(w)
    py = gy * rows
    r0 = np.floor(py).astype(int)
    L = 1.0 + ext
    H = np.full((w, w), -1.0, F32); idx = np.zeros((w, w), np.int64); U = np.zeros((w, w), F32); VB = np.zeros((w, w), F32); D = np.zeros((w, w), F32)
    for layer in (0, -1):
        r = r0 + layer
        rr = r % rows
        off = stagger * (rr % 2)
        cx = gx * cols - off; c = np.floor(cx); u = (cx - c - 0.5).astype(F32)
        vl = (py - r).astype(F32)
        vb = L - vl
        d = shape(u, vb).astype(F32)
        inside = (d < 0) & (vb > 0) & (vl > 0)
        dome = 1 - np.clip(1 + d * 3.0, 0, 1) ** 4
        hh = 1.1 - (vb / L) * 0 - (vl / L) * 0.85 * 0
        hh = 0.25 + 0.85 * (1 - vb / L) + dome * 0.12 if profile is None else profile(u, vb, d, L)
        take = inside & (hh > H)
        H = np.where(take, hh, H); idx = np.where(take, rr * 977 + (c.astype(int) % cols) * 131, idx)
        U = np.where(take, u, U); VB = np.where(take, vb, VB); D = np.where(take, d, D)
    gap = H < 0
    return dict(H=np.where(gap, 0.05, H), idx=idx, U=U, VB=VB, gap=gap, D=D, L=L)


def shape_lamellar(u, vb, rad=0.22, hx=0.485):
    bx = np.maximum(np.abs(u) - (hx - rad), 0); by = np.maximum(rad * 0.7 - vb, 0)
    return np.maximum(np.hypot(bx / rad, by / (rad * 0.7)) - 1, np.abs(u) / hx - 1) * 0.35


def shape_fish(u, vb):
    return np.where(vb < 0.55, np.hypot(u / 0.5, (vb - 0.55) / 0.55) - 1, np.abs(u) / 0.5 - 1) * 0.35


def shape_dragon(u, vb):
    hw = 0.5 * np.minimum(1.0, (np.maximum(vb, 0) / 0.8) ** 0.55) + 1e-3
    return (np.abs(u) / hw - 1) * 0.3


def shape_pangolin(u, vb):
    hw = 0.5 * np.minimum(1.0, np.sin(np.clip(np.maximum(vb, 0) / 0.62, 0, 1) * np.pi / 2) ** 0.75) + 1e-3
    return (np.abs(u) / hw - 1) * 0.3


# ------------------------------------------------------------------ lamellar family
def lamellar_maps(name, cols, rows, big_plate=False, seed=8):
    P = plates(cols, rows, shape_lamellar, 0.0, 0.30)
    U, V, gap, idx = P["U"], P["VB"], P["gap"], P["idx"]
    rnd = hash01(idx, seed)
    cord = np.zeros((N, N), F32)
    if not big_plate:
        for u0 in (-0.2, 0.2):                                     # two vertical lace pairs on each plate
            for v0 in (0.50, 0.78):
                d = np.maximum(np.abs(U - u0) / 0.055, np.abs(V - v0) / 0.10); cord = np.maximum(cord, (1 - ss(0.7, 1, d)))
        cord = np.maximum(cord, (1 - ss(0.6, 1, np.abs(V - 0.40) / 0.028)) * (0.75 + 0.25 * np.sin(U * 60)))
    else:
        for u0 in (-0.30, 0.0, 0.30):                              # three lace columns, knots at the holes
            for v0 in (0.45, 0.80):
                d = np.hypot((U - u0) / 0.06, (V - v0) / 0.07); cord = np.maximum(cord, (1 - ss(0.6, 1, d)))
            cord = np.maximum(cord, (1 - ss(0.5, 1, np.abs(U - u0) / 0.03)) * ss(0.45, 0.5, V) * (1 - ss(0.8, 0.85, V)))
        cord = np.maximum(cord, (1 - ss(0.6, 1, np.abs(V - 0.33) / 0.035)) * (0.7 + 0.3 * np.sin(U * 90)))
    cord = cord * (~gap)
    fine = fbm(16, 6, seed + 1); big = fbm(4, 5, seed + 2)
    dnt = (fine - 0.5) * 0.10 + (big - 0.5) * 0.10
    h = P["H"] + rnd * 0.10 + dnt * 0.55 + cord * 0.16
    if big_plate:                                                # a forged central rib on large plates
        h = h + np.exp(-(U / 0.12) ** 2) * 0.08 * (~gap)
    def extra(col, rough, metal, ao, h):
        col = np.where(cord[..., None] > 0.5, np.array([0.62, 0.62, 0.62], F32) * (0.75 + 0.5 * fine[..., None]), col)
        return col, np.where(cord > 0.5, 0.88, rough), np.where(cord > 0.5, 0, metal), ao, h
    metal_set(name, h, rnd, seed, N / cols * 0.028, gap=gap, base=0.42, rust=0.7, alpha=cord, extra=extra)


@texset("lamellar_small", "Small laced steel lamellae, 16 plates across: fine scale armor of light infantry; cord lace in the alpha mask.",
        uv=(1 / 0.20, 1 / 0.20), tint=(1.1, 1.15, 1.25), slot="torso / skirt / shoulder, light armor", group="armor", gray=0.85, rough_mul=0.75,
        has_cord=1.0, cord_tint=[0.05, 0.16, 0.42], dirt=0.35, presets=[("lamellar_small_red", {"cord_tint": [0.5, 0.04, 0.03]})])
def _lam_small(name): lamellar_maps(name, 16, 14, False, seed=11)


@texset("lamellar_large", "Large laced steel lamellae, 5 plates across with a forged rib and three lace columns: heavy officer armor.",
        uv=(1 / 0.5, 1 / 0.5), tint=(1.1, 1.15, 1.25), slot="torso / skirt / shoulder, heavy armor", group="armor", gray=0.85, rough_mul=0.7,
        has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.35, presets=[("lamellar_large_blue", {"cord_tint": [0.05, 0.16, 0.42]})])
def _lam_large(name): lamellar_maps(name, 5, 4, True, seed=12)


def rhino_maps(name, base_rgb, seed, edge_rgb):
    cols, rows = 8, 6
    P = plates(cols, rows, lambda u, v: shape_lamellar(u, v, 0.2, 0.48), 0.0, 0.34)
    U, V, gap, idx = P["U"], P["VB"], P["gap"], P["idx"]
    rnd = hash01(idx, seed)
    # lacing: broad braided gold band across the middle and gold ties at the plate holes
    band = 1 - ss(0.75, 1.0, np.abs(V - 0.30) / 0.05)
    braid = 0.5 + 0.5 * np.sin((U * cols * 4.0 + (V - 0.30) * 22.0) * np.pi)
    ties = np.zeros((N, N), F32)
    for u0 in (-0.22, 0.22):
        for v0 in (0.56, 0.84):
            ties = np.maximum(ties, 1 - ss(0.55, 1, np.hypot((U - u0) / 0.05, (V - v0) / 0.065)))
        ties = np.maximum(ties, (1 - ss(0.5, 1, np.abs(U - u0) / 0.022)) * ss(0.3, 0.36, V) * (1 - ss(0.86, 0.9, V)))
    lace = np.clip(np.maximum(band * (0.85 + 0.15 * braid), ties), 0, 1) * (~gap)
    fine = fbm(18, 5, seed + 1); big = fbm(4, 5, seed + 2)
    cr = worley(46, seed + 5)                                   # fine craquelure in the lacquer
    crack = 1 - ss(0.0, 0.035, cr["f2"] - cr["f1"])
    crack = crack * ss(0.35, 0.6, fbm(5, 3, seed + 6)) * (~gap)
    dish = 0.5 * (1 - np.clip(np.abs(U) / 0.5, 0, 1) ** 2) * (1 - ss(0.0, 0.6, V / P["L"]))   # plate faces slightly dished
    h = P["H"] + rnd * 0.06 + (big - 0.5) * 0.05 + lace * 0.12 - crack * 0.035 - dish * 0.04
    h = gblur(h, 1.5)
    cav, edge = masks(h)
    wear = ss(0.35, 0.8, edge * (0.5 + fine))                      # chipped lacquer shows the dark hide
    base = np.array(base_rgb, F32); edgec = np.array(edge_rgb, F32)
    lum = 0.75 + (fine - 0.5) * 0.25 + rnd[..., None] * 0.0
    col = base[None, None, :] * (0.78 + 0.35 * rnd[..., None] + (fine[..., None] - 0.5) * 0.3)
    col = col * (1 - cav[..., None] * 0.55)
    col = mix(col, edgec, np.clip(wear * 0.6 + crack * 0.4, 0, 1))
    gold = np.array([0.80, 0.58, 0.20], F32) * (0.7 + 0.5 * braid[..., None]) * (0.85 + 0.3 * fine[..., None])
    col = np.where(lace[..., None] > 0.5, gold, col)
    col = np.where(gap[..., None], col * 0.25, col)
    rough = np.clip(0.20 + (fine - 0.5) * 0.12 + wear * 0.35 + crack * 0.3 + cav * 0.2, 0.08, 1)
    rough = np.where(lace > 0.5, 0.55, rough)
    ao = np.clip(1 - cav * 0.9, 0.1, 1) * np.where(gap, 0.3, 1.0)
    finish(name, h, col, rough, 0.0, ao, nstr=N / cols * 0.016)


@texset("lamellar_rhino_red", "Red-lacquered rhinoceros hide lamellae with gold silk lacing: glossy lacquer, craquelure, chipped edges. Colour baked.",
        uv=(1 / 0.45, 1 / 0.45), tint="#ffffff", slot="torso / skirt, officer or imperial armor", group="armor", gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.15)
def _rhino_red(name): rhino_maps(name, (0.50, 0.075, 0.05), 21, (0.10, 0.045, 0.04))


@texset("lamellar_rhino_black", "Black-lacquered rhinoceros hide lamellae with gold silk lacing. Colour baked.",
        uv=(1 / 0.45, 1 / 0.45), tint="#ffffff", slot="torso / skirt, officer or imperial armor", group="armor", gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.15)
def _rhino_black(name): rhino_maps(name, (0.11, 0.105, 0.105), 22, (0.26, 0.15, 0.10))


# ------------------------------------------------------------------ scales
def scale_maps(name, cols, rows, shape, ext, kind, seed, stagger=0.5):
    if kind == "dragon":
        def prof(u, vb, d, L):
            ridge = np.exp(-(u / 0.07) ** 2) * (1 - vb / L) * 0.10
            groove = 0.016 * np.cos(np.clip(np.abs(u) / (0.5 * np.minimum(1, (np.maximum(vb, 0) / 0.8) ** 0.55) + 1e-3), 0, 1) * 9 * np.pi) * (vb > 0.12) * (vb < 0.9)
            return 0.25 + 0.85 * (1 - vb / L) + (1 - np.clip(1 + d * 3.0, 0, 1) ** 4) * 0.14 + ridge + groove
    elif kind == "pangolin":
        def prof(u, vb, d, L):
            keel = np.exp(-(u / 0.06) ** 2) * 0.10 * (1 - vb / L)
            stri = 0.014 * np.cos(u * 26 * np.pi + vb * 3) * (vb > 0.05)
            return 0.25 + 0.85 * (1 - vb / L) + (1 - np.clip(1 + d * 3.0, 0, 1) ** 4) * 0.12 + keel + stri
    else:
        prof = None
    P = plates(cols, rows, shape, stagger, ext, profile=prof)
    H, idx, U, V, gap = P["H"], P["idx"], P["U"], P["VB"], P["gap"]
    rnd = hash01(idx, seed)
    fine = fbm(16, 6, seed + 1); big = fbm(4, 5, seed + 2)
    h = H + rnd * 0.08 + ((fine - 0.5) * 0.08 + (big - 0.5) * 0.08) * 0.55
    if kind == "fish":                                            # a small pin hole and engraved ring on each scale
        ring = np.abs(np.hypot(U / 0.5, (V - 0.22) / 0.3) - 0.55)
        h = h - (1 - ss(0.0, 0.05, ring)) * 0.05 * (~gap)
    nstr = {"fish": 0.55, "dragon": 0.38, "pangolin": 0.5}[kind] * N / cols * 0.028
    metal_set(name, h, rnd, seed, nstr, gap=gap, base=0.43, rust=0.6, rough0=0.38)


@texset("scale_fish", "Small overlapping fish scales (16 x 20), polished steel: light scale coat.", uv=(1 / 0.24, 1 / 0.24), tint=(1.1, 1.15, 1.25),
        slot="torso, skirt, sleeves", group="armor", gray=0.85, rough_mul=0.72, dirt=0.22)
def _scale_fish(name): scale_maps(name, 16, 20, shape_fish, 0.42, "fish", 31)


@texset("scale_dragon", "Large pointed dragon scales (5 x 6) with a central ridge and radial grooves: heavy dragon-scale cuirass or pauldrons.",
        uv=(1 / 0.6, 1 / 0.6), tint=(1.1, 1.15, 1.25), slot="torso, shoulders, helmet crest", group="armor", gray=0.85, rough_mul=0.7, dirt=0.25,
        presets=[("scale_dragon_gold", {"tint": GOLD, "rough_mul": 0.55})])
def _scale_dragon(name): scale_maps(name, 6, 8, shape_dragon, 0.85, "dragon", 32)


@texset("scale_pangolin", "Pangolin armor: overlapping keeled, striated scales (8 x 8) with sharp rounded points; darker and rougher than fish scale.",
        uv=(1 / 0.4, 1 / 0.4), tint=(0.95, 0.9, 0.85), slot="torso, back, arm guards", group="armor", gray=0.8, rough_mul=0.85, dirt=0.35)
def _scale_pangolin(name): scale_maps(name, 8, 10, shape_pangolin, 0.8, "pangolin", 33)


# ------------------------------------------------------------------ chain mail
@texset("chainmail", "Riveted ring mail: interlocked rings in staggered rows, each tilted so neighbours pass over and under, dark padding seen through the holes.",
        uv=(1 / 0.30, 1 / 0.30), tint=(1.2, 1.25, 1.35), slot="torso skirt, sleeves, coif, neck guard", group="armor", gray=0.85, rough_mul=0.8, dirt=0.3)
def _chainmail(name):
    nx, ny = 16, 32
    gx, gy = grid(); px = gx * nx; py = gy * ny
    sxp, syp = N / nx, N / ny
    R, t = 0.47 * sxp, 0.105 * sxp
    j0 = np.floor(py).astype(int)
    H = np.zeros((N, N), F32); ID = np.zeros((N, N), np.int64)
    for dj in (-2, -1, 0, 1, 2):
        j = j0 + dj; off = 0.5 * (j % 2)
        for di in (-1, 0, 1):
            i = np.floor(px - off).astype(int) + di
            cx = i + off + 0.5; cy = j + 0.5
            dx = (px - cx) * sxp; dy = (py - cy) * syp
            r = np.hypot(dx, dy); a = np.arctan2(dy, dx)
            dist = np.abs(r - R)
            tube = np.sqrt(np.clip(1 - (dist / t) ** 2, 0, 1)) * (dist < t)
            ph = ((i % 2) + 2 * (j % 2)) * (np.pi / 2) + 0.7
            hh = tube * (0.66 + 0.34 * np.cos(a - ph)) + (dist < t) * 0.10
            top = hh > H
            H = np.where(top, hh, H); ID = np.where(top, (j % ny) * 31 + (i % nx), ID)
    rnd = hash01(ID, 41)
    ring = H > 0.02
    h = H * 0.9 + (fbm(90, 3, 42) - 0.5) * 0.02 * ring
    cav, edge = masks(h, 4, 24)
    col, rough, metal, ao, wearm, cavv = metal_pbr(h, rnd, 41, base=0.47, rust=0.55, rough0=0.36, spread=0.2)
    pad = ~ring
    col = np.where(pad[..., None], gray(0.10 + 0.04 * fbm(60, 3, 43))[..., :], col)
    rough = np.where(pad, 0.9, rough); metal = np.where(pad, 0.0, metal)
    ao = np.clip(ao * (0.25 + 0.75 * ss(0.0, 0.35, gblur(H, 2.0) * 1.4)), 0.06, 1)
    finish(name, h, col, rough, metal, ao, nstr=3.4)


# ------------------------------------------------------------------ brigandine
def stud(x, y, cx, cy, R):
    """dome with a flat rim: returns height 0..1 and mask (x, y, cx, cy, R in pixels / same unit)"""
    r = np.hypot(x - cx, y - cy) / R
    return np.sqrt(np.clip(1 - np.minimum(r, 1) ** 2, 0, 1)) * (r < 1), (r < 1).astype(F32)


@texset("brigandine", "Brigandine: small plates riveted under cloth, quilted panels with stitched edges and brass rivets (rivets in the alpha cord mask).",
        uv=(1 / 0.40, 1 / 0.40), tint=(0.50, 0.12, 0.10), slot="torso, skirt, thigh guards (cloth-covered armor)", group="armor", gray=1.0, cloth=1.0, metal_mul=0.0,
        has_cord=1.0, cord_tint=[0.80, 0.62, 0.25], dirt=0.5, presets=[("brigandine_blue", {"tint": (0.10, 0.17, 0.38)}), ("brigandine_leather", {"tint": (0.42, 0.26, 0.15)})])
def _brigandine(name):
    cols, rows = 4, 5
    gx, gy = grid(); X = gx * N; Y = gy * N
    pw, ph = N / cols, N / rows
    rr = np.floor(gy * rows).astype(int); off = 0.5 * (rr % 2)
    cxp = gx * cols - off; c = np.floor(cxp); u = (cxp - c - 0.5) * pw; v = (gy * rows - rr - 0.5) * ph      # pixels from the panel centre
    d = rrect(u, v, pw / 2 - 5, ph / 2 - 5, 16)                 # signed distance, negative inside
    inside = d < 0
    pid = rr * 17 + c.astype(int) % cols
    rnd = hash01(pid, 51)
    wv = weave(210, 210, "plain", seed=5)
    dome = np.clip(-d / 22, 0, 1); dome = dome * dome * (3 - 2 * dome)
    quilt = 0.5 + 0.5 * np.cos(u / pw * 2 * np.pi * 2) * 0                      # (panels are flat, plates under the cloth)
    h = np.where(inside, 0.45 + 0.28 * dome + wv["h"] * 0.08, 0.05)
    # stitched border: dashed line 11 px inside the edge
    dash = np.sin((np.arctan2(v, u) * 0 + (u + v * 1.37) * 0.55)) > -0.2
    seam = (np.abs(d + 12) < 1.8) & dash & inside
    h = h - seam * 0.06
    # rivets: eight per panel around the plate, plus two on the long axis
    studmask = np.zeros((N, N), F32); studh = np.zeros((N, N), F32)
    pos = [(-0.36, -0.31), (0.0, -0.31), (0.36, -0.31), (-0.36, 0.31), (0.0, 0.31), (0.36, 0.31), (-0.36, 0.0), (0.36, 0.0)]
    for sx_, sy_ in pos:
        sh_, sm_ = stud(u, v, sx_ * pw, sy_ * ph, 9.5)
        studh = np.maximum(studh, sh_); studmask = np.maximum(studmask, sm_)
        ring_ = ((np.hypot(u - sx_ * pw, v - sy_ * ph) > 9.5) & (np.hypot(u - sx_ * pw, v - sy_ * ph) < 13)).astype(F32)
        h = h - ring_ * 0.05 * inside
    studmask = studmask * inside
    h = h + studh * 0.32 * inside
    h = gblur(h, 0.9) + (fbm(8, 4, 52) - 0.5) * 0.05
    cav, edge = masks(h, 5, 30)
    fine = fbm(40, 3, 53); mott = fbm(5, 4, 54)
    lum = 0.46 + (wv["tv"] - 0.5) * 0.20 + (mott - 0.5) * 0.30 + (rnd - 0.5) * 0.10 + dome * 0.10 - cav * 0.25
    lum = lum + (1 - np.clip(wv["cav"], 0, 1)) * 0.05
    lum = np.where(inside, lum, 0.12 + 0.05 * fine)
    wornedge = ss(0.2, 0.7, edge * (0.5 + fine))
    lum = lum + wornedge * 0.14
    col = gray(np.clip(lum, 0, 1))
    col = np.where(studmask[..., None] > 0.5, gray(0.78 + (fine[..., None] - 0.5)[..., 0] * 0.3), col)
    rough = np.where(studmask > 0.5, 0.35, 0.88 - wv["h"] * 0.06 + cav * 0.08)
    ao = np.clip(1 - cav * 0.9 - (wv["cav"] * 0.25) * inside, 0.1, 1) * np.where(inside, 1, 0.3)
    finish(name, h, col, rough, 0.0, ao, alpha=studmask, nstr=5.0)


# ------------------------------------------------------------------ mirror plates
def mirror_maps(name, n, square, seed):
    gx, gy = grid(); px = gx * n; py = gy * n
    c = np.floor(px); r_ = np.floor(py)
    u = (px - c - 0.5) * (N / n); v = (py - r_ - 0.5) * (N / n)         # pixels from the plate centre
    cell = N / n
    rnd = hash01(r_.astype(int) * 53 + c.astype(int), seed)
    if square: d = rrect(u, v, cell * 0.41, cell * 0.41, cell * 0.07)
    else: d = np.hypot(u, v) - cell * 0.42
    inside = d < 0
    rim = np.clip(-d / (cell * 0.07), 0, 1)
    rim = rim * rim * (3 - 2 * rim)
    pol = np.sin(np.hypot(u, v) * 1.9) * 0.0035 + np.sin((u + v) * 0.5) * 0.002          # polishing lines
    dish = (1 - np.clip(np.hypot(u, v) / (cell * 0.45), 0, 1) ** 2) * 0.05
    h = np.where(inside, 0.55 + rim * 0.18 + dish * 0.0 + dish + pol, 0.12)
    # lacing: horizontal and vertical straps between plates + four holes with ties
    cordm = np.zeros((N, N), F32)
    sw = cell * 0.045
    gapx = np.abs(np.abs(u) - cell * 0.5) ; gapy = np.abs(np.abs(v) - cell * 0.5)
    cordm = np.maximum(cordm, 1 - ss(0.7, 1.0, np.minimum(np.abs(u), cell * 0.5 - np.abs(u)) / (sw * 1.6)) * 0 - ss(0.7, 1.0, np.abs(cell * 0.5 - np.abs(u)) / (sw * 1.6)) * 1)
    cordm = np.maximum(1 - ss(0.7, 1.0, np.abs(cell * 0.5 - np.abs(u)) / (sw * 1.6)), 1 - ss(0.7, 1.0, np.abs(cell * 0.5 - np.abs(v)) / (sw * 1.6)))
    for hx, hy in ((0, -0.5 + 0.40 * 0), ):
        pass
    holes = np.zeros((N, N), F32)
    for hx, hy in ((-0.36, 0), (0.36, 0), (0, -0.36), (0, 0.36)):
        hd = np.hypot(u - hx * cell, v - hy * cell)
        holes = np.maximum(holes, 1 - ss(0.5, 1.0, hd / (cell * 0.028)))
        # tie from the hole out to the strap
        tx = np.sign(hx) if hx else 0; ty = np.sign(hy) if hy else 0
        if hx: cordm = np.maximum(cordm, (1 - ss(0.6, 1, np.abs(v - hy * cell) / (sw * 0.9))) * (np.sign(u) == tx) * (np.abs(u) > cell * 0.36) * (np.abs(u) < cell * 0.5))
        else: cordm = np.maximum(cordm, (1 - ss(0.6, 1, np.abs(u - hx * cell) / (sw * 0.9))) * (np.sign(v) == ty) * (np.abs(v) > cell * 0.36) * (np.abs(v) < cell * 0.5))
    cordm = np.clip(cordm * (1 - inside * (1 - holes)) , 0, 1)     # only visible where there is no plate face (plus the holes)
    cordm = np.maximum(cordm, holes * inside)
    h = h - holes * 0.12 + cordm * 0.12 * (~inside)
    h = h + dents(120, 0.007, 0.012, seed + 3) * inside + (fbm(100, 3, seed + 4) - 0.5) * 0.008
    h = gblur(h, 0.7)
    cav, edge = masks(h, 4, 24)
    sc = scratches(90, (0.02, 0.10), seed + 5)
    fine = fbm(24, 4, seed + 6)
    lum = 0.62 + (rnd - 0.5) * 0.08 + (fine - 0.5) * 0.10 + sc * 0.2 - cav * 0.2 + ss(0.2, 0.6, edge) * 0.1
    lum = np.where(inside, lum, 0.10)
    col = gray(np.clip(lum, 0, 1))
    col = np.where(holes[..., None] > 0.5, gray(0.1), col)
    cordc = gray(0.55 + (fbm(120, 2, seed + 7) - 0.5) * 0.3 + 0.12 * np.sin((u + v) * 1.2))
    col = np.where((cordm[..., None] > 0.5) & ~inside[..., None], cordc, col)
    rough = np.where(inside, np.clip(0.16 + (fine - 0.5) * 0.14 + sc * -0.05 + cav * 0.35 + ss(0.3, 0.7, edge) * 0.0, 0.07, 1), 0.85)
    metal = np.where(inside, 0.97 - cav * 0.3, 0.0)
    ao = np.clip(1 - cav * 0.9 - (~inside) * 0.4, 0.08, 1)
    finish(name, h, col, rough, metal, ao, alpha=cordm * (~inside), nstr=8.0)


@texset("mirror_round", "Mirror armor (hujingjia): polished round plates in a square grid, laced with straps and ties; straps in the alpha cord mask.",
        uv=(1 / 0.36, 1 / 0.36), tint=(1.3, 1.32, 1.38), slot="breast and back plates, shoulder, thigh", group="armor", gray=0.95, rough_mul=0.5, nrm_depth=0.7,
        has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.08, presets=[("mirror_round_gold", {"tint": GOLD})])
def _mirror_round(name): mirror_maps(name, 6, False, 61)


@texset("mirror_square", "Polished square mirror plates with rounded corners in a grid, laced with straps and ties.",
        uv=(1 / 0.30, 1 / 0.30), tint=(1.3, 1.32, 1.38), slot="breast plate, bracers, thigh", group="armor", gray=0.95, rough_mul=0.5, nrm_depth=0.7,
        has_cord=1.0, cord_tint=[0.45, 0.04, 0.03], dirt=0.08)
def _mirror_square(name): mirror_maps(name, 5, True, 62)


# ------------------------------------------------------------------ banded ribs
@texset("banded_ribs", "Banded rib plates: overlapping curved horizontal steel bands joined by two vertical leather straps, with rivet rows.",
        uv=(1 / 0.45, 1 / 0.45), tint=STEEL, slot="torso (laminar cuirass), arm guards, greaves", group="armor", gray=0.85, rough_mul=0.7, dirt=0.3)
def _banded(name):
    nb = 8
    P = plates(1, nb, lambda u, vb: -1.0 + 0 * u, 0.0, 0.16)
    H, VB, gap = P["H"], P["VB"], P["gap"]
    gx, gy = grid(); X = gx * N; Y = gy * N
    L = P["L"]
    vl = L - VB
    curve = np.sin(np.clip(vl / L, 0, 1) * np.pi) * 0.10                      # cross-section of each band
    h = H * 0.8 + curve
    streak = blur_aniso(np.random.default_rng(71).random((N, N)).astype(F32), 22, 0.6)
    h = h + (streak - streak.mean()) * 0.9
    # rivet row on each band, every 1/8 tile; vertical straps at x = 0.25 and 0.75
    cx_ = (gx * 8) % 1.0 - 0.5; cy_ = VB / L
    rv_x = cx_ * (N / 8); rv_y = (VB - 0.46) * (N / nb)
    rivet, rmask = stud(rv_x, rv_y, 0, 0, 10.0)
    rivet = rivet * (~gap)
    strap = np.minimum(np.abs(((gx * 2 + 0.5) % 1.0) - 0.5), 0.5)                  # distance to the strap centre line (0.25, 0.75), in half-tile units
    sm = 1 - ss(0.07, 0.085, np.abs((gx * 2) % 1.0 - 0.5) * 0.5 * 2 / 2 * 1.0) if False else 1 - ss(0.0, 1.0, 0)  # placeholder, replaced below
    sd = np.abs(((gx + 0.25) % 0.5) - 0.25)                                           # distance to nearest strap centre (x = 0.25 + k/2)
    sd = np.abs(((gx - 0.25 + 0.25) % 0.5) - 0.25)
    smask = 1 - ss(0.050, 0.056, sd)
    h = h + smask * 0.16 + rivet * 0.22 * (smask < 0.5) + rivet * 0.22 * (smask >= 0.5) * 0.4
    h = gblur(h, 0.8)
    rnd = hash01(P["idx"], 72)
    def extra(col, rough, metal, ao, h):
        sm_ = smask[..., None]
        leather = gray(0.22 + (fbm(70, 3, 73) - 0.5) * 0.12)
        col = col * (1 - sm_) + leather * sm_
        rough = np.where(smask > 0.5, 0.82, rough); metal = np.where(smask > 0.5, 0.0, metal)
        rv = (rivet > 0.05)
        col = np.where(rv[..., None] & (smask[..., None] < 0.5), col + 0.12, col)
        return col, rough, metal, ao * (1 - 0.0), h
    metal_set(name, h, rnd, 74, 0.9, gap=gap, base=0.45, rust=0.5, extra=extra)


# ------------------------------------------------------------------ studded leather
@texset("studded_leather", "Studded leather: pebbled leather with creases, stitched seams and a staggered lattice of domed metal studs.",
        uv=(1 / 0.30, 1 / 0.30), tint=(0.62, 0.45, 0.33), slot="torso, bracers, belts, skirt", group="armor", gray=0.9, rough_mul=0.9, dirt=0.45,
        presets=[("studded_leather_black", {"tint": (0.20, 0.18, 0.18)})])
def _studded(name):
    gx, gy = grid()
    wl = worley(70, 81, jitter=0.9)
    pebble = ss(0.0, 0.6, wl["f1"]) ; groove = (1 - ss(0.0, 0.26, wl["f2"] - wl["f1"])) * (0.35 + 0.65 * fbm(10, 3, 86))
    crease = ridge(5, 3, 82)
    h = 0.5 + pebble * 0.05 - groove * 0.02 + (crease - 0.5) * 0.08 + (fbm(8, 4, 83) - 0.5) * 0.06
    n = 6
    sx = (gx * n) % 1.0 - 0.5; sy = (gy * n) % 1.0 - 0.5
    X, Y = sx * N / n, sy * N / n
    st1, m1 = stud(X, Y, 0, 0, 26.0)
    X2, Y2 = ((gx * n + 0.5) % 1.0 - 0.5) * N / n, ((gy * n + 0.5) % 1.0 - 0.5) * N / n
    st2, m2 = stud(X2, Y2, 0, 0, 13.0)
    studh = np.maximum(st1, st2 * 0.8)
    studm = np.maximum(m1, m2)
    ring_ = ((np.hypot(X, Y) > 26) & (np.hypot(X, Y) < 32)) | ((np.hypot(X2, Y2) > 13) & (np.hypot(X2, Y2) < 18))
    h = h - ring_ * 0.035 + studh * 0.26
    # stitched seams: two vertical lines of dashes
    dxs = np.minimum(np.abs(gx - 0.5), 0.5) * 0 + np.abs(((gx + 0.0) % 0.5) - 0.25) * 0   # (kept simple: seam every half tile)
    sd = np.abs(((gx * 2) % 1.0) - 0.0); sd = np.minimum(sd, 1 - sd) * N / 2
    stitch = (np.abs(sd - 9) < 1.6) & (np.sin(gy * N * 0.5) > 0.2)
    seamline = (sd < 2.0)
    h = h - seamline * 0.03 - stitch * 0.04
    h = gblur(h, 0.8)
    cav, edge = masks(h, 4, 28)
    big = fbm(4, 5, 84); fine = fbm(30, 4, 85)
    lum = 0.60 + (fine - 0.5) * 0.18 + (big - 0.5) * 0.26 + pebble * 0.07 - groove * 0.07 - cav * 0.22 + ss(0.2, 0.7, edge * (0.4 + fine)) * 0.12
    col = gray(np.clip(lum, 0, 1))
    stl = np.clip(0.80 + (fine - 0.5) * 0.3 - cav * 0.3 + ss(0.2, 0.6, edge) * 0.1, 0, 1)
    col = np.where(studm[..., None] > 0.5, gray(stl), col)
    col = np.where(stitch[..., None], gray(0.70), col)
    rough = np.where(studm > 0.5, np.clip(0.34 + (fine - 0.5) * 0.2 + cav * 0.3, 0.1, 1), np.clip(0.78 + (fine - 0.5) * 0.2 - ss(0.3, 0.7, edge) * 0.2 + groove * 0.1, 0.3, 1))
    metal = np.where(studm > 0.5, 0.9, 0.0)
    ao = np.clip(1 - cav * 0.9 - groove * 0.25, 0.1, 1)
    finish(name, h, col, rough, metal, ao, nstr=5.5)


# ------------------------------------------------------------------ bone and horn
@texset("bone_horn", "Bone and horn plates: irregular ivory plates with wavy sutures, horn growth striations and fine cracks; non-metal.",
        uv=(1 / 0.5, 1 / 0.5), tint=(0.95, 0.86, 0.66), slot="barbarian and beast-themed armor, shoulders, masks", group="armor", gray=1.0, metal_mul=0.0, rough_mul=0.9, dirt=0.35,
        presets=[("horn_dark", {"tint": (0.30, 0.20, 0.13)})])
def _bone(name):
    k = 5
    wl = worley(k, 91, jitter=0.9)
    rnd = hash01(wl["id"], 93)
    f1, gapd = wl["f1"], wl["f2"] - wl["f1"]
    warpn = fbm(10, 3, 94)
    rings = 0.5 + 0.5 * np.sin((f1 * 24 + (warpn - 0.5) * 3.0 + rnd * 6) * np.pi)          # horn / scute growth rings
    ang = np.arctan2(wl["dy"], wl["dx"])
    fibre = 0.5 + 0.5 * np.sin(ang * 46 + fbm(16, 2, 95) * 5)                                # fine radial fibres
    seam = 1 - ss(0.0, 0.045, gapd + (warpn - 0.5) * 0.03)
    dome = ss(0.0, 0.5, gapd)
    h = 0.4 + dome * 0.16 + rings * 0.03 + fibre * 0.008 - seam * 0.07 + (fbm(60, 3, 96) - 0.5) * 0.02
    crackm = ss(0.93, 0.975, ridge(9, 3, 97)) * ss(0.45, 0.65, fbm(4, 3, 98))
    h = gblur(h - crackm * 0.04, 0.8)
    cav, edge = masks(h, 4, 28)
    big = fbm(3, 5, 99); fine = fbm(40, 4, 100)
    lum = 0.72 + (rnd - 0.5) * 0.20 + (rings - 0.5) * 0.09 + (fibre - 0.5) * 0.03 + (big - 0.5) * 0.22 + (fine - 0.5) * 0.06 - (1 - ss(0.0, 0.40, gapd)) * 0.13 - seam * 0.25 - cav * 0.16 - crackm * 0.2
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.52 + (fine - 0.5) * 0.2 + seam * 0.2 + cav * 0.2 - ss(0.3, 0.7, edge) * 0.15 + (1 - rings) * 0.06, 0.25, 1)
    ao = np.clip(1 - cav * 0.8 - seam * 0.3, 0.12, 1)
    finish(name, h, col, rough, 0.0, ao, nstr=5.0)


# ------------------------------------------------------------------ hammered bronze
@texset("bronze_hammered", "Hammered bronze plate: overlapping round hammer dents with polished lips, scratches and dark grime in the hollows.",
        uv=(1 / 0.5, 1 / 0.5), tint=(0.95, 0.62, 0.30), slot="breastplate, greaves, helmets, ancient armor", group="armor", gray=0.9, rough_mul=0.9, nrm_depth=0.9, dirt=0.4,
        presets=[("brass_hammered", {"tint": (1.2, 0.95, 0.40)})])
def _bronze(name):
    h = dents(170, 0.030, 0.10, 111, jitter=0.35, ring=0.6, bowl=True) + dents(300, 0.012, 0.035, 112, ring=0.3, bowl=True)
    h = h + (fbm(4, 4, 113) - 0.5) * 0.06 + (fbm(100, 3, 114) - 0.5) * 0.012
    rnd = (fbm(5, 4, 115))
    sc = scratches(220, (0.03, 0.14), 116)
    h = gblur(h - sc * 0.02, 0.8)
    col, rough, metal, ao, wearm, cav = metal_pbr(h, rnd, 117, base=0.55, rust=0.0, rough0=0.36, spread=0.25, grime=0.45, wear=1.6, fine=fbm(24, 3, 118))
    col = col + sc[..., None] * 0.2
    rough = np.clip(rough - sc * 0.1 + 0.05, 0.1, 1)
    finish(name, h, col, rough, np.clip(metal, 0, 1) * 0.92, ao, nstr=9.0)


# ------------------------------------------------------------------ engraved cloud steel
def cloud_cell(size=256, seed=0):
    """engraving line mask (0..1) of one ruyi cloud with scrolled tail, cell size px (square)"""
    sil = Cv(size, ss=2, wrap=False)
    for cx, cy, r in ((0.50, 0.30, 0.15), (0.32, 0.40, 0.115), (0.68, 0.40, 0.115)):
        sil.ellipse(cx, cy, r)
    sil.poly([(0.30, 0.40), (0.70, 0.40), (0.60, 0.50), (0.40, 0.50)])
    sil.curve([(0.50, 0.44), (0.51, 0.58), (0.58, 0.72), (0.74, 0.80), (0.84, 0.72), (0.78, 0.63)], 0.10, 0.025)
    m = sil.array()
    outline = np.clip(maxfilter(m, 2) - m, 0, 1) + np.clip(m - (-maxfilter(-m, 2)), 0, 1) * 0
    outline = np.maximum(outline, np.clip(m - (-maxfilter(-m, 2)), 0, 1))                       # both sides = a line along the edge
    ln = Cv(size, ss=2)
    ln.spiral(0.5, 0.30, 0.0, 0.085, 1.8, 0.016, 0.016, a0=2.4)
    ln.spiral(0.32, 0.41, 0.0, 0.06, 1.6, 0.014, 0.014, a0=0.4, cw=-1)
    ln.spiral(0.68, 0.41, 0.0, 0.06, 1.6, 0.014, 0.014, a0=2.6)
    ln.curve([(0.50, 0.47), (0.52, 0.60), (0.58, 0.71), (0.72, 0.77), (0.79, 0.70)], 0.014, 0.014)
    return np.clip(np.maximum(outline * 1.2, ln.array()), 0, 1)


def cloud_layout(rep=4, size=256):
    a = cloud_cell(size)
    b = a[:, ::-1]
    cols = []
    for i in range(rep):
        c = a if i % 2 == 0 else np.roll(b, size // 2, 0)
        cols.append(np.concatenate([c] * rep, 0))
    return np.concatenate(cols, 1)


@texset("steel_cloud", "Steel plate with engraved ruyi cloud scrolls (half-drop, mirrored columns) over brushed metal; engraving collects dark grime.",
        uv=(1 / 0.45, 1 / 0.45), tint=STEEL, slot="breastplate, pauldrons, helmet bowl, greaves", group="armor", gray=0.8, rough_mul=0.7, nrm_depth=0.9, dirt=0.2,
        presets=[("steel_cloud_gold", {"tint": GOLD, "rough_mul": 0.55})])
def _steel_cloud(name):
    ln = cloud_layout(4, 256)
    ln = np.clip(gblur(ln, 0.7) * 1.6, 0, 1)
    brush = blur_aniso(np.random.default_rng(121).random((N, N)).astype(F32), 18, 0.5)
    h = 0.5 + (brush - 0.5) * 1.2 - ln * 0.10 + (fbm(5, 4, 122) - 0.5) * 0.10
    rnd = fbm(3, 4, 123)
    def extra(col, rough, metal, ao, h):
        g = gblur(ln, 1.0)
        return col * (1 - g[..., None] * 0.45), np.clip(rough + g * 0.25, 0, 1), metal, ao * (1 - g * 0.5), h
    metal_set(name, h, rnd, 124, 6.0, base=0.50, rust=0.35, rough0=0.34, dent=0.3, grain=0.6, extra=extra)


# ------------------------------------------------------------------ lacquer
def lacquer_base(seed):
    peel = fbm(70, 2, seed) - 0.5
    brush = blur_aniso(np.random.default_rng(seed).random((N, N)).astype(F32), 40, 0.7) - 0.5
    return peel, brush


@texset("lacquer_lines", "Glossy lacquer with a fine gold line pattern: flowing water hairlines broken into dashes plus gold dust (gold in the alpha cord mask); tint = lacquer colour.",
        uv=(1 / 0.5, 1 / 0.5), tint=(0.035, 0.03, 0.03), slot="armor plates, shield, scabbard, helmet", group="armor", gray=1.0, metal_mul=0.0, rough_mul=1.0,
        has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1,
        presets=[("lacquer_black", {"tint": (0.035, 0.03, 0.03)}), ("lacquer_red", {"tint": (0.55, 0.04, 0.03)}), ("lacquer_green", {"tint": (0.05, 0.22, 0.12)})])
def _lacquer_lines(name):
    gx, gy = grid()
    K = 56
    wp = (fbm(3, 3, 131) - 0.5) * 3.2 + (fbm(8, 3, 132) - 0.5) * 0.9 + np.sin(gx * 2 * np.pi * 3) * 0.6
    ph = gy * K + wp
    dist_px = np.abs((ph % 1.0) - 0.5) * (N / K)                   # pixels from the nearest line centre
    line = 1 - ss(0.5, 1.5, dist_px)                               # about 2 px wide
    dash = ss(0.30, 0.40, fbm(24, 3, 133, ky=4))
    taper = 0.55 + 0.45 * fbm(12, 2, 134)
    gold = np.clip(line * dash * 1.4 * taper, 0, 1)
    # gold dust
    r = np.random.default_rng(135); dust = np.zeros((N, N), F32)
    dens = fbm(4, 3, 136)
    for k in range(5200):
        x, y = int(r.random() * N), int(r.random() * N)
        if r.random() < dens[y, x] * 1.1: dust[y, x] = max(dust[y, x], r.uniform(0.6, 1.0))
    dust = np.clip(gblur(dust, 0.7) * 3.0, 0, 1)
    gold = np.clip(np.maximum(gold, dust), 0, 1)
    peel, brush = lacquer_base(137)
    h = 0.5 + peel * 0.03 + brush * 0.02 + gold * 0.03
    h = gblur(h, 0.6)
    lum = 0.78 + (fbm(4, 4, 138) - 0.5) * 0.18 + brush * 0.12 + peel * 0.1
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.13 + peel * 0.10 + (fbm(6, 3, 139) - 0.5) * 0.06 + gold * 0.15, 0.06, 1)
    finish(name, h, col, rough, 0.0, 1.0, alpha=gold, nstr=3.0)


@texset("lacquer_plain", "Deep clouded lacquer: layered mottling, hairline craquelure, a few chipped edges showing the lighter undercoat, gold flecks (alpha cord mask).",
        uv=(1 / 0.5, 1 / 0.5), tint=(0.20, 0.06, 0.04), slot="armor plates, shield, wooden parts, weapon shafts", group="armor", gray=1.0, metal_mul=0.0, rough_mul=1.0,
        has_cord=1.0, cord_tint=[0.95, 0.68, 0.22], dirt=0.1,
        presets=[("lacquer_cinnabar", {"tint": (0.62, 0.05, 0.03)}), ("lacquer_umber", {"tint": (0.20, 0.07, 0.03)})])
def _lacquer_plain(name):
    cl = fbm(3, 6, 141); cl2 = ridge(4, 3, 142)
    cr = worley(64, 143, jitter=0.9); crack = 1 - ss(0.0, 0.03, cr["f2"] - cr["f1"])
    crack = crack * ss(0.55, 0.75, fbm(4, 3, 144)) * 0.8
    chip = ss(0.80, 0.84, fbm(7, 5, 145)) * ss(0.35, 0.6, fbm(3, 2, 146))
    peel, brush = lacquer_base(147)
    h = 0.5 + peel * 0.05 + brush * 0.04 - crack * 0.02 - chip * 0.05 + (fbm(3, 4, 150) - 0.5) * 0.10
    h = gblur(h, 0.6)
    lum = 0.52 + (cl - 0.5) * 0.9 + (cl2 - 0.5) * 0.3 + brush * 0.2
    lum = np.where(chip > 0.5, 0.95, lum) - crack * 0.12
    col = gray(np.clip(lum, 0, 1))
    r = np.random.default_rng(148); fleck = np.zeros((N, N), F32)
    for k in range(1100):
        x, y = int(r.random() * N), int(r.random() * N); fleck[y, x] = r.uniform(0.5, 1)
    fleck = np.clip(gblur(fleck, 0.8) * 3.5, 0, 1) * 0.85
    rough = np.clip(0.14 + peel * 0.1 + crack * 0.25 + chip * 0.35 + (fbm(6, 3, 149) - 0.5) * 0.05, 0.06, 1)
    ao = 1 - crack * 0.4 - chip * 0.2
    finish(name, h, col, rough, 0.0, ao, alpha=fleck, nstr=4.0)


# ------------------------------------------------------------------ jade
@texset("jade", "Polished green jade: soft cloudy colour with pale veins, dark inclusions and a faint translucent glow; very smooth. Colour baked.",
        uv=(1 / 0.4, 1 / 0.4), tint="#ffffff", slot="belt plaques, pendants, helmet inlays, ornaments", group="armor", gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.0,
        presets=[("jade_white", {"tint": (1.0, 0.98, 0.9)})])
def _jade(name):
    c1 = fbm(3, 6, 151); c2 = fbm(6, 5, 152); c3 = fbm(14, 4, 153)
    vein = ridge(4, 4, 154); vein2 = ridge(9, 3, 155)
    vm = ss(0.80, 0.93, vein) * ss(0.35, 0.6, c1)
    vm2 = ss(0.88, 0.97, vein2) * 0.4
    deep = np.array([0.04, 0.30, 0.17], F32); mid = np.array([0.20, 0.55, 0.32], F32); pale = np.array([0.62, 0.84, 0.66], F32)
    t = np.clip(c1 * 0.8 + (c2 - 0.5) * 0.5 + (c3 - 0.5) * 0.15, 0, 1)
    col = mix(deep, mid, ss(0.25, 0.6, t)); col = mix(col, pale, ss(0.55, 0.9, t) * 0.8)
    col = mix(col, np.array([0.78, 0.9, 0.78], F32), np.clip(vm + vm2, 0, 1) * 0.7)
    r = np.random.default_rng(156); sp = np.zeros((N, N), F32)
    for k in range(260):
        x, y = int(r.random() * N), int(r.random() * N); sp[y, x] = r.uniform(0.3, 1)
    sp = np.clip(gblur(sp, 1.1) * 5, 0, 1) * ss(0.3, 0.6, c2) * 0.7
    col = mix(col, np.array([0.03, 0.16, 0.09], F32), sp * 0.7)
    glow = ss(0.4, 0.8, 1 - c1)                                        # fake translucent glow in the thin parts
    col = col + np.array([0.04, 0.10, 0.05], F32) * glow[..., None]
    h = 0.5 + (fbm(2, 4, 157) - 0.5) * 0.12 + (c3 - 0.5) * 0.01 - sp * 0.01
    rough = np.clip(0.16 + (c2 - 0.5) * 0.10 + vm * 0.06 + sp * 0.2, 0.06, 1)
    finish(name, h, col, rough, 0.0, 1.0 - sp * 0.2, nstr=2.5)


# ------------------------------------------------------------------ bronze with patina
def square_spiral(cv, cx, cy, half, turns, wd, flip=1):
    """leiwen: rectangular spiral from the outside to the centre"""
    pts = []; a = half; x, y = cx - half * flip, cy - half
    pts.append((x, y))
    sx, sy = 1 * flip, 0
    step = half * 2
    dirs = [(flip, 0), (0, 1), (-flip, 0), (0, -1)]
    L = half * 2; k = 0
    for t in range(int(turns * 4)):
        dx, dy = dirs[k % 4]
        x += dx * L; y += dy * L; pts.append((x, y))
        k += 1
        if k % 2 == 0: L -= wd * 2.6
        if L <= wd * 1.5: break
    cv.line(pts, wd, 255, round_=False)


def leiwen_cell(size=256, flip=1):
    cv = Cv(size, ss=2, wrap=False)
    square_spiral(cv, 0.5, 0.5, 0.40, 3.2, 0.055, flip)
    return cv.array()


@texset("bronze_patina", "Cast bronze with green verdigris: low-relief leiwen (square spiral) casting pattern, bright bronze on the high spots, turquoise patina in the hollows. Colour baked.",
        uv=(1 / 0.45, 1 / 0.45), tint="#ffffff", slot="ritual-bronze armor, helmets, belt buckles, old weapons, shoulder beasts", group="armor", gray=0.0, rough_mul=1.0, dirt=0.3)
def _bronze_patina(name):
    a = leiwen_cell(256, 1); b = leiwen_cell(256, -1)
    cell = np.concatenate([np.concatenate([a, b], 1), np.concatenate([b, a], 1)], 0)       # 512 px, mirrored neighbours
    pat = np.tile(cell, (2, 2))
    pat = np.clip(gblur(pat, 0.8) * 1.3, 0, 1)
    fine = fbm(40, 4, 161); big = fbm(4, 5, 162)
    h = 0.5 + pat * 0.14 + (big - 0.5) * 0.06 + (fine - 0.5) * 0.03
    h = gblur(h, 0.8)
    cav, edge = masks(h, 4, 24)
    patina = np.clip(ss(0.42, 0.78, big + cav * 0.45 - edge * 0.4 + (fbm(14, 3, 164) - 0.5) * 0.35), 0, 1)
    bronze = mix(np.array([0.34, 0.20, 0.09], F32), np.array([0.72, 0.46, 0.20], F32), np.clip(0.35 + edge * 1.4 + (fine - 0.5) * 0.25, 0, 1))
    pat_c = mix(np.array([0.10, 0.36, 0.30], F32), np.array([0.40, 0.72, 0.60], F32), np.clip(fine * 0.9 + (1 - cav) * 0.2, 0, 1))
    col = mix(bronze, pat_c, patina)
    col = col * (1 - cav[..., None] * 0.3)
    sp = ss(0.66, 0.82, fbm(36, 2, 163)) * patina                      # crusty blooms
    col = mix(col, np.array([0.55, 0.82, 0.72], F32), sp * 0.5)
    rough = np.clip(0.42 + patina * 0.45 + sp * 0.1 + (fine - 0.5) * 0.2, 0.1, 1)
    metal = np.clip(0.9 - patina * 0.85, 0, 1)
    ao = np.clip(1 - cav * 0.9, 0.12, 1)
    finish(name, h + sp * 0.02, col, rough, metal, ao, nstr=7.0)


# ------------------------------------------------------------------ gold filigree
def filigree_cell(size=256):
    cv = Cv(size, ss=3, wrap=False); beads = Cv(size, ss=3, wrap=False)
    w = 0.014
    cv.ring(0.5, 0.5, 0.40, w)
    for k in range(4):                                         # four scrolls, rotated in turn
        ang = k * np.pi / 2 + np.pi / 4
        cx = 0.5 + 0.20 * np.cos(ang); cy = 0.5 + 0.20 * np.sin(ang)
        cv.spiral(cx, cy, 0.012, 0.115, 1.7, w, w, a0=ang + 2.4, cw=1 if k % 2 == 0 else -1)
        ex, ey = 0.5 + 0.40 * np.cos(ang + np.pi / 4 * 0 + 0.0), 0.5 + 0.40 * np.sin(ang)
        beads.ellipse(cx, cy, 0.017)
        # stem from the ring to the outer end of the scroll
        a2 = ang
        cv.curve([(0.5 + 0.40 * np.cos(a2), 0.5 + 0.40 * np.sin(a2)), (0.5 + 0.32 * np.cos(a2 + 0.1), 0.5 + 0.32 * np.sin(a2 + 0.1)),
                  (0.5 + 0.255 * np.cos(a2 + 0.2), 0.5 + 0.255 * np.sin(a2 + 0.2))], w, w)
    for k in range(4):
        ang = k * np.pi / 2
        beads.ellipse(0.5 + 0.40 * np.cos(ang), 0.5 + 0.40 * np.sin(ang), 0.022)
        cv.line([(0.5 + 0.12 * np.cos(ang), 0.5 + 0.12 * np.sin(ang)), (0.5 + 0.38 * np.cos(ang), 0.5 + 0.38 * np.sin(ang))], w * 0.8)
    beads.ellipse(0.5, 0.5, 0.032)
    for cx, cy in ((0, 0), (1, 0), (0, 1), (1, 1)):                     # corner rosettes shared by four cells
        beads.ellipse(cx, cy, 0.04); cv.ring(cx, cy, 0.075, w * 0.8)
    return cv.array(), beads.array()


@texset("gold_filigree", "Gold filigree: twisted-wire scrolls in a ringed rosette (4 x 4 repeats) with granules, on a recessed dark ground; neutral grey, tint gives the gold.",
        uv=(1 / 0.40, 1 / 0.40), tint=GOLD, slot="trim bands, crown, belt, helmet ornaments, shoulder rims", group="armor", gray=0.9, rough_mul=0.8, nrm_depth=1.0, dirt=0.25,
        presets=[("silver_filigree", {"tint": (1.5, 1.55, 1.65)})])
def _filigree(name):
    wire, beads = filigree_cell(256)
    wire = np.tile(wire, (4, 4)); beads = np.tile(beads, (4, 4))
    wmask = np.clip(np.maximum(wire, beads), 0, 1)
    twist = 0.5 + 0.5 * np.sin(gblur(wmask, 1.0) * 0 + (np.arange(N)[None, :] * 0.9 + np.arange(N)[:, None] * 0.9))      # twisted-wire diagonal lay
    prof = gblur(wmask, 1.6) * 1.9
    prof = np.clip(prof, 0, 1) ** 0.8
    ground = (fbm(70, 3, 171) - 0.5) * 0.04
    punch = np.zeros((N, N), F32)
    gx, gy = grid()
    q = np.hypot(((gx * 32) % 1 - 0.5), ((gy * 32) % 1 - 0.5))
    punch = (1 - ss(0.12, 0.2, q)) * (1 - wmask)
    h = 0.30 + ground - punch * 0.05 + prof * 0.5 + beads * 0.12 + wire * (twist - 0.5) * 0.03
    h = gblur(h, 0.6)
    cav, edge = masks(h, 3, 18)
    fine = fbm(40, 4, 172); big = fbm(4, 4, 173)
    m = np.clip(gblur(wmask, 0.8) * 1.6, 0, 1)
    lum = 0.30 + (big - 0.5) * 0.15 + m * (0.42 + (fine - 0.5) * 0.18 + twist * 0.06) + edge * 0.1 - cav * 0.1
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.28 + m * 0.05 + (1 - m) * 0.30 + cav * 0.3 + (fine - 0.5) * 0.15 - edge * 0.08, 0.1, 1)
    metal = np.clip(0.95 - (1 - m) * 0.1 - cav * 0.25, 0, 1)
    ao = np.clip(1 - cav * 0.9 - (1 - m) * 0.15, 0.1, 1)
    finish(name, h, col, rough, metal, ao, nstr=5.5)


# ------------------------------------------------------------------ black iron with orange trim
@texset("iron_orange", "Blackened hammered iron panels with inlaid orange (copper-gold) trim lines: double border, corner brackets and rivets. Colour baked.",
        uv=(1 / 0.55, 1 / 0.55), tint="#ffffff", slot="villain/officer armor, shoulder, breastplate, greaves", group="armor", gray=0.0, rough_mul=1.0, dirt=0.25,
        presets=[("iron_gold", {"tint": (1.0, 1.0, 1.0)})])
def _iron_orange(name):
    cols, rows = 2, 2
    gx, gy = grid()
    pw = N / cols
    u = ((gx * cols) % 1.0 - 0.5) * pw; v = ((gy * rows) % 1.0 - 0.5) * pw
    d = rrect(u, v, pw / 2 - 5, pw / 2 - 5, 26)
    inside = d < 0
    bevel = np.clip(-d / 18, 0, 1); bevel = bevel * bevel * (3 - 2 * bevel)
    ln1 = np.abs(d + 34) < 3.5                                                # outer inlay line
    ln2 = np.abs(d + 52) < 1.8                                                # thin inner line
    # corner brackets: L shapes and dots
    cu = np.abs(u) - (pw / 2 - 90); cv_ = np.abs(v) - (pw / 2 - 90)
    br = ((np.abs(cu) < 3.2) & (cv_ > -34) & (cv_ < 34)) | ((np.abs(cv_) < 3.2) & (cu > -34) & (cu < 34))
    br = br & (np.hypot(np.maximum(np.abs(u) - 0, 0), 0) >= 0)
    dots = np.zeros((N, N), bool)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dots |= np.hypot(u - sx * (pw / 2 - 90), v - sy * (pw / 2 - 90)) < 9
    cen = (np.abs(np.hypot(u, v) - 52) < 3.0) | (np.hypot(u, v) < 9)                   # central roundel
    cen |= (np.abs(u) < 2.6) & (np.abs(v) < 52) & (np.abs(v) > 20) | (np.abs(v) < 2.6) & (np.abs(u) < 52) & (np.abs(u) > 20)
    trim = (ln1 | ln2 | br | dots | cen) & inside
    trim = np.clip(gblur(trim.astype(F32), 0.8) * 1.5, 0, 1)
    rv = np.zeros((N, N), F32)
    for sx in (-1, 1):
        for sy in (-1, 1):
            sh_, sm_ = stud(u, v, sx * (pw / 2 - 34), sy * (pw / 2 - 34), 8.5); rv = np.maximum(rv, sh_)
    dn = dents(260, 0.010, 0.045, 181, ring=0.3) + dents(120, 0.022, 0.03, 182, ring=0.3)
    h = np.where(inside, 0.55 + bevel * 0.16, 0.10) + dn * inside - trim * 0.035 + rv * 0.2
    sc = scratches(110, (0.03, 0.12), 183)
    h = gblur(h - sc * 0.02 + (fbm(100, 3, 184) - 0.5) * 0.02, 0.7)
    col0, rough, metal, ao, wearm, cav = metal_pbr(h, hash01(((gx * cols).astype(int) * 3 + (gy * rows).astype(int)), 185), 186, base=0.07, spread=0.02, rust=0.25, grime=0.6, wear=1.5, rough0=0.45)
    col = col0 * 0.8 + sc[..., None] * 0.10 + wearm[..., None] * 0.10
    orange = np.array([0.88, 0.36, 0.05], F32)
    t = trim * (1 - wearm * 0.4)
    ocol = orange[None, None, :] * (0.8 + (fbm(50, 3, 187) - 0.5)[..., None] * 0.5) * (1 - cav[..., None] * 0.4)
    col = col * (1 - t[..., None]) + ocol * t[..., None]
    rough = np.where(trim > 0.5, 0.32, rough); metal = np.where(trim > 0.5, 0.65, metal)
    col = np.where(inside[..., None], col, col * 0.3)
    finish(name, h, col, rough, metal, ao * np.where(inside, 1, 0.5), nstr=7.0)


# ------------------------------------------------------------------ pearls and gems
@texset("pearls", "Strings of pearls in a hex packing (10 x 12) with iridescent lustre on dark silk; baked cream with pink and green orient.",
        uv=(1 / 0.30, 1 / 0.30), tint="#ffffff", slot="crown, hair ornaments, collars, belt, sash", group="armor", gray=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.0)
def _pearls(name):
    nx, ny = 10, 12
    gx, gy = grid(); px = gx * nx; py = gy * ny
    r_ = np.floor(py).astype(int); off = 0.5 * (r_ % 2)
    cxp = px - off; c = np.floor(cxp)
    u = (cxp - c - 0.5) * (N / nx); v = (py - r_ - 0.5) * (N / ny)
    R = 0.47 * N / nx
    rr = np.hypot(u, v)
    # neighbours overlap a little in the vertical direction (ny spacing 85 vs diameter 96): draw the nearest centre only, which gives a flat cut at the seams
    rnd = hash01(r_ * 31 + c.astype(int), 191)
    sz = 0.88 + 0.12 * rnd
    rr_n = rr / (R * sz)
    inside = rr_n < 1
    z = np.sqrt(np.clip(1 - rr_n ** 2, 0, 1))
    nxl, nyl = u / (R * sz), v / (R * sz)
    # fake lighting baked lightly: orient colours by the surface normal
    pink = np.array([1.0, 0.86, 0.90], F32); aqua = np.array([0.85, 0.97, 0.95], F32); cream = np.array([0.95, 0.92, 0.84], F32)
    orient = 0.5 + 0.5 * np.sin((nxl * 2.2 + nyl * 1.3 + rnd) * 2.6)
    base = mix(cream, mix(pink, aqua, orient), 0.55 * (1 - z ** 2) + 0.15)
    shade = 0.55 + 0.45 * z ** 0.6
    spec = np.exp(-(((nxl + 0.32) ** 2 + (nyl + 0.35) ** 2) / 0.012)) * 0.55
    col = base * shade[..., None] + spec[..., None]
    col = col * (0.95 + (fbm(90, 2, 192) - 0.5)[..., None] * 0.1)
    col = np.where(inside[..., None], col, gray(0.04) + np.array([0.02, 0.0, 0.0], F32))
    h = np.where(inside, 0.2 + z * 0.8, 0.0)
    h = h + (fbm(120, 2, 193) - 0.5) * 0.01
    rough = np.where(inside, 0.18 + (1 - z) * 0.25 + (fbm(60, 3, 194) - 0.5) * 0.08, 0.8)
    ao = np.where(inside, 0.55 + 0.45 * ss(0.0, 0.5, z), 0.2)
    finish(name, h, col, rough, 0.0, ao, nstr=7.0)


GEMCOLS = [(0.62, 0.04, 0.08), (0.07, 0.16, 0.70), (0.04, 0.56, 0.22), (0.88, 0.52, 0.06), (0.46, 0.14, 0.66), (0.86, 0.92, 0.95)]


@texset("gems", "Gems in gold bezels (6 x 6): round cabochons and faceted octagon cuts in ruby, sapphire, emerald, amber, amethyst and crystal. Colours baked.",
        uv=(1 / 0.30, 1 / 0.30), tint="#ffffff", slot="crown, belt buckle, hilt, helmet jewel, breastplate studs", group="armor", gray=0.0, rough_mul=1.0, dirt=0.0)
def _gems(name):
    n = 6
    gx, gy = grid(); px = gx * n; py = gy * n
    ci = np.floor(px).astype(int); cj = np.floor(py).astype(int)
    u = (px - ci - 0.5) * (N / n); v = (py - cj - 0.5) * (N / n)
    cell = N / n
    hs = hash01(cj * n + ci, 201); hc = hash01(cj * n + ci, 202)
    kind = (hs * 3).astype(int)                                   # 0 round cabochon, 1 octagon facets, 2 oval cabochon
    cidx = (hc * len(GEMCOLS)).astype(int) % len(GEMCOLS)
    palette = np.array(GEMCOLS, F32)[cidx]
    rg = np.where(kind == 2, np.hypot(u / 0.80, v / 1.12), np.hypot(u, v)) / (cell * 0.33)
    octd = np.maximum(np.maximum(np.abs(u), np.abs(v)), (np.abs(u) + np.abs(v)) * 0.7071) / (cell * 0.33)
    rg = np.where(kind == 1, octd, rg)
    bez = np.where(kind == 1, np.maximum(np.maximum(np.abs(u), np.abs(v)), (np.abs(u) + np.abs(v)) * 0.7071) / (cell * 0.43), np.hypot(u, v) / (cell * 0.43))
    gem = rg < 1; bezel = (bez < 1) & ~gem
    z = np.sqrt(np.clip(1 - np.minimum(rg, 1) ** 2, 0, 1))
    ang = np.arctan2(v, u)
    facet_i = np.floor((ang / (2 * np.pi) + 0.5) * 8)
    facet_shade = 0.55 + 0.45 * np.cos(facet_i * 2.4 + 0.5)
    ring_f = (rg > 0.62)
    shade_f = np.where(ring_f, facet_shade, 0.9 - 0.25 * (np.abs(((ang / (2 * np.pi) * 8) % 1) - 0.5) < 0.04))
    nxl, nyl = u / (cell * 0.33), v / (cell * 0.33)
    spec = np.exp(-(((nxl + 0.35) ** 2 + (nyl + 0.4) ** 2) / 0.02)) * 0.8
    glow = 0.45 + 0.8 * z ** 1.5
    shade = np.where(kind == 1, shade_f * (0.6 + 0.5 * z), glow)
    gcol = palette * shade[..., None] + spec[..., None] * np.where(kind == 1, 0.5, 1.0)[..., None]
    gcol = np.clip(gcol, 0, 1)
    gold = np.array([0.80, 0.58, 0.20], F32) * (0.7 + 0.5 * (1 - np.clip((bez - 0.76) / 0.24, 0, 1))[..., None]) * (0.9 + (fbm(80, 3, 203) - 0.5)[..., None] * 0.25)
    back = gray(0.11) * (0.8 + (fbm(60, 3, 204) - 0.5)[..., None] * 0.5)
    col = np.where(gem[..., None], gcol, np.where(bezel[..., None], gold, back))
    h = np.where(gem, 0.55 + np.where(kind == 1, (1 - np.minimum(rg, 1)) * 0.4 * (0.6 + 0.4 * (facet_shade)), z * 0.4), np.where(bezel, 0.62, 0.15))
    h = np.where(bezel, 0.62 + 0.12 * np.sin(np.clip((bez - 0.76) / 0.24, 0, 1) * np.pi), h)
    h = gblur(h, 0.7)
    rough = np.where(gem, 0.07 + (1 - z) * 0.08, np.where(bezel, 0.32, 0.75))
    metal = np.where(bezel, 1.0, 0.0)
    ao = np.where(gem, 0.9 + 0.1 * z, np.where(bezel, 0.9, 0.3))
    finish(name, h, col, rough, metal, ao, nstr=6.0)

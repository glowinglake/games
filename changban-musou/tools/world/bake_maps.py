"""bake_maps.py: bakes the ground control maps of every battlefield from its map block (generalises next/game/assets/world/bake/bake_ground.py).

  python3 -I tools/world/bake_maps.py [--all] [--demos] [<campaign id | maps_demo name | json path> ...] [--res 2048] [--force] [--no-import] [--out DIR]
  --all = every campaign; --demos = the maps_demo files (not baked by --all, they are not used in the game); a name bakes just that map.

For each map: next/game/assets/world/maps/<id>/
  ctrl.png  2048^2 RGBA8   R trample/path 0..1, G puddle potential, B wheel rut profile, A grass density     (VRAM compressed, .import written)
  zone.png   512^2 RGBA8   R macro tint noise, G mid tint noise, B layer zone (0 base, .5 trample, 1 patch), A wet-edge band   (.import written)
  cpu.png    256^2 RGBA8   R grass density, G reed band, B road/trample, A puddle      (read by GDScript with Image/FileAccess, no .import)
  rect.json {"origin": [x0, z0], "size": [w, d]}  covered rectangle = walkable rectangle + 16 m on each side. Pixel (i, j) = world x0 + (i + .5) / N * w, z0 + (j + .5) / N * d
`changban` is baked like the others; its old hand-baked assets/world/tex/ground_*.png stay untouched as a fallback.
Decks and links over water (map.decks, map.links: {"id", "rect": [x0, z0, x1, z1]}) get no puddles, no grass, no trample and no reeds.
Inputs: theme `ground` (puddles, ruts, zone style), map.ground (wet), roads (+paved), bases / start / fires / camp, tent and building landmarks, water (no puddles
under water, wet shore band and reeds), walls (dirt strip), terrain (cliff foot, mounds). Deterministic: every random number comes from map.seed.
"""
import json
import math
import os
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mapgeo as G  # noqa: E402

MARGIN = 16.0
N_CTRL, N_ZONE, N_CPU = 2048, 512, 256
VERSION = 4


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Ras:
    """N x N raster over a world rectangle. Arrays are [j (z), i (x)]."""

    def __init__(self, ox, oz, sw, sd, n):
        self.ox, self.oz, self.sw, self.sd, self.n = ox, oz, sw, sd, n
        self.x = (ox + (np.arange(n) + 0.5) / n * sw).astype(np.float32)
        self.z = (oz + (np.arange(n) + 0.5) / n * sd).astype(np.float32)

    def win(self, x0, z0, x1, z1):
        n = self.n
        i0 = max(0, int(math.floor((x0 - self.ox) / self.sw * n)))
        i1 = min(n, int(math.ceil((x1 - self.ox) / self.sw * n)) + 1)
        j0 = max(0, int(math.floor((z0 - self.oz) / self.sd * n)))
        j1 = min(n, int(math.ceil((z1 - self.oz) / self.sd * n)) + 1)
        return i0, i1, j0, j1

    def zeros(self):
        return np.zeros((self.n, self.n), np.float32)

    def full(self, v):
        return np.full((self.n, self.n), v, np.float32)

    def mpp(self):
        return (self.sw / self.n + self.sd / self.n) / 2.0


def fbm(ras, sizes_m, weights, seed):
    """Smooth value noise 0..1 (random grids resized bicubically, as bake_ground.py), feature sizes in metres."""
    r = np.random.default_rng(seed)
    acc = np.zeros((ras.n, ras.n), np.float32)
    for s, w in zip(sizes_m, weights):
        cx = max(3, int(ras.sw / s) + 2)
        cz = max(3, int(ras.sd / s) + 2)
        g = r.random((cz, cx)).astype(np.float32)
        acc += np.asarray(Image.fromarray(g, "F").resize((ras.n, ras.n), Image.BICUBIC)) * w
    acc /= sum(weights)
    sub = acc[::8, ::8]
    lo, hi = np.percentile(sub, 1), np.percentile(sub, 99)
    return np.clip((acc - lo) / max(hi - lo, 1e-6), 0, 1).astype(np.float32)


def dist_segments(ras, pts, cap, out=None):
    """Distance (m, capped near cap) from every pixel to a polyline. pts = [(x, z)...]."""
    d = np.full((ras.n, ras.n), 1e4, np.float32) if out is None else out
    for k in range(len(pts) - 1):
        ax, az = pts[k]
        bx, bz = pts[k + 1]
        i0, i1, j0, j1 = ras.win(min(ax, bx) - cap, min(az, bz) - cap, max(ax, bx) + cap, max(az, bz) + cap)
        if i1 <= i0 or j1 <= j0:
            continue
        X = ras.x[i0:i1][None, :]
        Z = ras.z[j0:j1][:, None]
        dx, dz = bx - ax, bz - az
        l2 = dx * dx + dz * dz
        if l2 < 1e-9:
            t = 0.0
        else:
            t = np.clip(((X - ax) * dx + (Z - az) * dz) / l2, 0.0, 1.0)
        qx = ax + t * dx
        qz = az + t * dz
        dd = np.sqrt((X - qx) ** 2 + (Z - qz) ** 2)
        np.minimum(d[j0:j1, i0:i1], dd, out=d[j0:j1, i0:i1])
    return d


def disc_window(ras, cx, cz, r):
    i0, i1, j0, j1 = ras.win(cx - r, cz - r, cx + r, cz + r)
    if i1 <= i0 or j1 <= j0:
        return None
    X = ras.x[i0:i1][None, :]
    Z = ras.z[j0:j1][:, None]
    return i0, i1, j0, j1, np.sqrt((X - cx) ** 2 + (Z - cz) ** 2)


def poly_mask(ras, poly):
    from PIL import ImageDraw
    im = Image.new("L", (ras.n, ras.n), 0)
    pts = [((x - ras.ox) / ras.sw * ras.n, (z - ras.oz) / ras.sd * ras.n) for x, z in poly]
    ImageDraw.Draw(im).polygon(pts, fill=255)
    return np.asarray(im, np.float32) / 255.0


def up(a, n):
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((n, n), Image.BILINEAR))


def down(a, s):
    k = a.shape[0] // s
    return a.reshape(s, k, s, k).mean(axis=(1, 3)).astype(np.float32)


def u8(a):
    return (np.clip(a, 0, 1) * 255.0 + 0.5).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------------------ inputs
STRUCT_STRENGTH = {"camp": 0.8, "tent": 0.7, "tent_big": 0.75, "tent_round": 0.7, "hall": 0.5, "palace": 0.5, "house": 0.45, "house_big": 0.5, "shop": 0.5, "shrine": 0.5,
                   "pagoda": 0.45, "altar": 0.6, "stall": 0.5, "well": 0.5, "catapult": 0.55, "ram": 0.55, "siege_tower": 0.55, "cart": 0.5, "wagon": 0.5,
                   "haystack": 0.45, "barricade": 0.35, "watchtower": 0.4, "corner_tower": 0.4, "gate_tower": 0.55, "beacon": 0.45, "paifang": 0.4, "stele": 0.3,
                   "stone_lion": 0.3, "siege_ladder": 0.3}
WATER_TYPES = {"warship", "warship_small", "boat", "boat_bridge", "pier", "wreck", "bridge_stone", "bridge_wood", "banner_pole", "brazier", "lantern_post"}


def item_extent(res, it):
    pos = it.get("pos")
    if pos is None:
        return None, 0.0
    r = 0.0
    for ci in it.get("circles", []):
        c = res["circles"][ci]
        r = max(r, math.dist(pos, (c[0], c[1])) + c[2])
    for si in it.get("segments", []):
        s = res["segments"][si]
        r = max(r, math.dist(pos, (s[0], s[1])) + s[4], math.dist(pos, (s[2], s[3])) + s[4])
    return pos, r


def mst_edges(pts):
    """Prim's minimum spanning tree over points -> [(i, j)]."""
    n = len(pts)
    if n < 2:
        return []
    inn = {0}
    edges = []
    while len(inn) < n:
        best = None
        for i in inn:
            for j in range(n):
                if j in inn:
                    continue
                d = math.dist(pts[i], pts[j])
                if best is None or d < best[0]:
                    best = (d, i, j)
        edges.append((best[1], best[2]))
        inn.add(best[2])
    return edges


def bake(name_id, m, extras, outdir, n_ctrl=N_CTRL, verbose=True):
    t0 = time.time()
    themes = G.load_themes()
    th = G.theme_of(m, themes)
    tg = dict(th.get("ground", {}))
    mg = m.get("ground", {})
    seed = int(m.get("seed", 1)) & 0x7FFFFFFF
    W, D = m.get("size", [200, 160])
    ox, oz = -W / 2.0 - MARGIN, -D / 2.0 - MARGIN
    sw, sd = W + 2 * MARGIN, D + 2 * MARGIN
    ras = Ras(ox, oz, sw, sd, n_ctrl)
    rng = np.random.default_rng(seed * 31 + 7)
    wx0, wz0, wx1, wz1 = G.walk_rect(m)

    p_amt = float(tg.get("puddles", 1.0))
    r_amt = float(tg.get("ruts", 1.0))
    zone_style = str(tg.get("zone", "mixed"))
    wet = float(mg.get("wet", tg.get("wet", 0.0)))
    if m.get("weather") == "rain" or th.get("weather") == "rain" and "weather" not in m:
        wet = max(wet, 0.6)
    snow = float(mg.get("snow", tg.get("snow", 0.0)))
    reeds_amt = float(th.get("grass", {}).get("reeds", 1.0))
    a_eff = float(np.clip(p_amt * (1.0 + 0.8 * wet), 0.0, 2.2))
    if snow > 0.5:
        a_eff *= 0.4

    # structures from the exact kit footprints
    res = G.compute_obstacles(m, extras, with_scatter=False)
    items = res["items"]

    # ---- noise
    n_big = fbm(ras, [70, 30], [0.6, 0.4], seed + 1)
    n_mid = fbm(ras, [14, 6, 2.5], [0.4, 0.35, 0.25], seed + 2)
    n_small = fbm(ras, [1.6, 0.6], [0.6, 0.4], seed + 3)

    # ---- water: signed distance (negative inside) from a half-resolution raster, smooth
    n_lo = n_ctrl // 4
    lo = Ras(ox, oz, sw, sd, n_lo)
    wsd_lo = lo.full(1e3)
    shallow_lo = lo.full(1e3)
    for w in G.water_shapes(m, per=6):
        if w["sea"]:
            side = w["sea"]
            e = {"n": wz0 - lo.z[:, None] + 0 * lo.x[None, :], "s": lo.z[:, None] - wz1 + 0 * lo.x[None, :],
                 "w": wx0 - lo.x[None, :] + 0 * lo.z[:, None], "e": lo.x[None, :] - wx1 + 0 * lo.z[:, None]}[side]
            sdf = -e
        elif w["kind"] == "river":
            pts = G.catmull(w["path"], 6)
            cap = w["width"] / 2.0 + 24.0
            dd = dist_segments(lo, pts, cap)
            sdf = dd - w["width"] / 2.0
        else:
            poly = w["poly"]
            ring = list(poly) + [poly[0]]
            cap = 24.0
            dd = dist_segments(lo, ring, cap)
            inside = poly_mask(lo, poly) > 0.5
            sdf = np.where(inside, -dd, dd)
        wsd_lo = np.minimum(wsd_lo, sdf)
        if w["shallow"]:
            shallow_lo = np.minimum(shallow_lo, sdf)
    for sd_ in res["sea"]:
        if not any(w["sea"] == sd_ for w in G.water_shapes(m)):
            e = {"n": wz0 - lo.z[:, None] + 0 * lo.x[None, :], "s": lo.z[:, None] - wz1 + 0 * lo.x[None, :],
                 "w": wx0 - lo.x[None, :] + 0 * lo.z[:, None], "e": lo.x[None, :] - wx1 + 0 * lo.z[:, None]}[sd_]
            wsd_lo = np.minimum(wsd_lo, -e)
    wsd = up(np.clip(wsd_lo, -60, 60), n_ctrl)
    shallow_sd = up(np.clip(shallow_lo, -60, 60), n_ctrl)
    has_water = bool((wsd < 0).any())
    water_in = ss(0.35, -0.35, wsd)
    # decks and links over water (map.decks / map.links, red_cliffs): planks, no puddles, no grass, no trample, no reeds
    deck = ras.zeros()
    for dk in res["deck_rects"]:
        i0, i1, j0, j1 = ras.win(dk["rect"][0] - 1, dk["rect"][1] - 1, dk["rect"][2] + 1, dk["rect"][3] + 1)
        if i1 > i0 and j1 > j0:
            X_ = ras.x[i0:i1][None, :]
            Z_ = ras.z[j0:j1][:, None]
            dd = np.maximum(np.maximum(dk["rect"][0] - X_, X_ - dk["rect"][2]), np.maximum(dk["rect"][1] - Z_, Z_ - dk["rect"][3]))
            deck[j0:j1, i0:i1] = np.maximum(deck[j0:j1, i0:i1], ss(0.5, -0.3, dd))

    # ---- cliff bands (not walkable), mounds
    cliff = ras.zeros()
    for (bx0, bz0, bx1, bz1) in res["blocked_rects"]:
        i0, i1, j0, j1 = ras.win(bx0 - 40, bz0 - 40, bx1 + 40, bz1 + 40)
        X = ras.x[i0:i1][None, :]
        Z = ras.z[j0:j1][:, None]
        # inside the band (or beyond the walkable edge): 1 with a soft foot of 2.5 m on the walkable side
        dx = np.maximum(np.maximum(bx0 - X, X - bx1), 0.0)
        dz = np.maximum(np.maximum(bz0 - Z, Z - bz1), 0.0)
        dd = np.sqrt(dx * dx + dz * dz)
        cliff[j0:j1, i0:i1] = np.maximum(cliff[j0:j1, i0:i1], ss(3.0, 0.0, dd))
    mound = ras.zeros()
    for it in items:
        if it["kind"] == "mound":
            c = disc_window(ras, it["pos"][0], it["pos"][1], it["r"] + 6)
            if c:
                i0, i1, j0, j1, d = c
                mound[j0:j1, i0:i1] = np.maximum(mound[j0:j1, i0:i1], ss(it["r"] + 2.0, it["r"] - 2.0, d))

    # ---- trample
    T = ras.zeros()
    pts_keep = []   # important points for foot paths: start, bases, camps
    st = extras.get("start", {})
    sp = G.v2(st.get("pos"), (0.0, 0.0))
    pts_keep.append(sp)

    def churn(cx, cz, r_in, r_out, strength, jitter):
        c = disc_window(ras, cx, cz, r_out + jitter + 2)
        if not c:
            return
        i0, i1, j0, j1, d = c
        d = d + (n_big[j0:j1, i0:i1] - 0.5) * jitter * 2.0 + (n_mid[j0:j1, i0:i1] - 0.5) * jitter * 0.6
        T[j0:j1, i0:i1] = np.maximum(T[j0:j1, i0:i1], strength * ss(r_out, r_in, d))

    churn(sp[0], sp[1], 3.5, 10.0, 0.7, 2.0)
    for b in extras.get("bases", []):
        pos = G.v2(b.get("pos"))
        r = float(b.get("radius", 8.0))
        churn(pos[0], pos[1], r * 0.8, r * 1.7 + 4.0, 0.85, 0.22 * r + 1.5)
        pts_keep.append(pos)
    paved = ras.zeros()
    for it in items:
        if it["kind"] not in ("landmark",):
            continue
        t = it["type"]
        if t in WATER_TYPES or (t == "wreck" and str(it.get("p", {}).get("params", {}).get("kind", "ship")) == "ship"):
            continue
        pos, ext = item_extent(res, it)
        if pos is None or ext <= 0:
            continue
        if t == "camp":
            prm = it["p"]["params"]
            size = float(prm.get("size", 36.0))
            ext = max(ext, size * 0.5 + (6 if prm.get("palisade") else 0))
            pts_keep.append(pos)
        stn = STRUCT_STRENGTH.get(t, 0.35)
        if t in ("tent_big",):
            pts_keep.append(pos)
        churn(pos[0], pos[1], ext * 0.9, ext * 1.15 + 3.0, stn, 1.2 + 0.05 * ext)
    # fires: ash
    ash = ras.zeros()
    for f in m.get("fires", []):
        pos = G.v2(f.get("pos"))
        r = max(2.0, float(f.get("radius", 2.0)) * 1.3)
        c = disc_window(ras, pos[0], pos[1], r + 3)
        if c:
            i0, i1, j0, j1, d = c
            d = d + (n_mid[j0:j1, i0:i1] - 0.5) * 0.9
            ash[j0:j1, i0:i1] = np.maximum(ash[j0:j1, i0:i1], ss(r + 0.8, r * 0.3, d))
    # roads
    road_t = ras.zeros()
    rut = ras.zeros()
    rut_break = ss(0.28, 0.5, fbm(ras, [9, 3], [0.6, 0.4], seed + 4))
    for r in G.road_lines(m, per=6):
        line = r["line"]
        hw = r["width"] / 2.0
        cap = hw + 4.0
        dd = dist_segments(ras, line, cap)
        dn = dd + (n_mid - 0.5) * 1.2
        core = ss(hw + 1.3, hw - 0.3, dn)
        if r["paved"]:
            core = ss(hw + 0.5, hw - 0.1, dd)
            paved = np.maximum(paved, core)
        road_t = np.maximum(road_t, core * (1.0 if r["width"] >= 3.0 else 0.9))
        if r["ruts"] and not r["paved"]:
            gauge = float(np.clip(0.6 + (r["width"] - 2.6) * 0.117, 0.5, 0.95))
            for sgn in (-1, 1):
                off = [tuple(q) for q in G.offset_line(line, sgn * gauge)]
                dr = dist_segments(ras, off, 2.0)
                rut = np.maximum(rut, ss(0.46, 0.04, dr) * ss(hw + 0.5, hw - 0.5, dd))
    # foot paths between the important points (skip water / cliff crossings)
    paths_t = ras.zeros()
    kp = []
    for q in pts_keep:
        if not any(math.dist(q, w) < 6.0 for w in kp):
            kp.append(q)
    for a, b in mst_edges(kp):
        pa, pb = kp[a], kp[b]
        L = math.dist(pa, pb)
        if L > 170 or L < 4:
            continue
        mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        nx, nz = -(pb[1] - pa[1]) / L, (pb[0] - pa[0]) / L
        j = float(rng.uniform(-0.07, 0.07)) * L
        mid = (mid[0] + nx * j, mid[1] + nz * j)
        line = G.catmull([pa, mid, pb], 10)
        bad = 0
        for q in line:
            ii = int(np.clip((q[0] - ox) / sw * n_ctrl, 0, n_ctrl - 1))
            jj = int(np.clip((q[1] - oz) / sd * n_ctrl, 0, n_ctrl - 1))
            if wsd[jj, ii] < 1.5 or cliff[jj, ii] > 0.3:
                bad += 1
        if bad > 0.15 * len(line):
            continue
        dd = dist_segments(ras, line, 3.0)
        paths_t = np.maximum(paths_t, ss(1.2, 0.5, dd + (n_mid - 0.5) * 0.9) * (0.55 + 0.4 * n_mid))
    # wall strips
    wall_t = ras.zeros()
    wall_mask = ras.zeros()
    for it in items:
        if it["kind"] != "wall":
            continue
        plan = it["plan"]
        thick = plan["t"]
        strip = thick / 2.0 + (0.9 if thick < 1.0 else 1.5)
        for si in it["segments"]:
            s = res["segments"][si]
            if s[4] < 0.5 and s[0] == s[2] and s[1] == s[3]:
                continue
            dd = dist_segments(ras, [(s[0], s[1]), (s[2], s[3])], strip + 2.5)
            wall_t = np.maximum(wall_t, ss(strip + 1.4, strip - 0.2, dd + (n_mid - 0.5) * 0.8) * (0.35 if plan["style"] == "fence" else 0.55))
            wall_mask = np.maximum(wall_mask, ss(s[4] + 0.6, s[4] - 0.1, dd))
    T = np.maximum(T, np.maximum(road_t * 1.1, np.maximum(paths_t, wall_t)))
    T = np.clip(T + (n_mid - 0.5) * 0.3 * (T > 0.05) + ash * 0.8, 0.0, 1.0)
    T = np.maximum(T * (1.0 - 0.7 * mound), paved)
    T *= (1.0 - water_in) * (1.0 - cliff) * (1.0 - deck)
    T = np.clip(T, 0.0, 1.0)

    # ---- ruts
    rut_b = np.clip(rut * (0.35 + 0.65 * rut_break) * (0.8 + 0.4 * n_small), 0, 1)
    rut_b = np.clip(rut_b / max(float(rut_b.max()), 1e-6), 0, 1) * min(1.0, r_amt) if rut_b.max() > 0 else rut_b
    rut_b *= (1.0 - paved)

    # ---- puddle potential
    puddle = ras.zeros()
    if a_eff > 0.01:
        low = fbm(ras, [46, 17, 6], [0.5, 0.35, 0.15], seed + 6)
        lo_thr = 0.48 + (1.0 - min(a_eff, 1.6)) * 0.32
        pot = ss(lo_thr, lo_thr + 0.49, low + T * 0.07) * 0.8
        keep_free = []
        for b in extras.get("bases", []):
            keep_free.append((G.v2(b.get("pos")), float(b.get("radius", 8.0)) * 0.5))
        keep_free.append((sp, 5.0))
        n_pools = int(round(6.0 * a_eff * (W * D) / (192.0 * 192.0)))
        pools = ras.zeros()
        placed = 0
        tries = 0
        while placed < n_pools and tries < n_pools * 40:
            tries += 1
            cx = float(rng.uniform(wx0 + 6, wx1 - 6))
            cz = float(rng.uniform(wz0 + 6, wz1 - 6))
            ax = float(rng.uniform(3.5, 8.0))
            az = float(ax * rng.uniform(0.5, 0.9))
            ii = int(np.clip((cx - ox) / sw * n_ctrl, 0, n_ctrl - 1))
            jj = int(np.clip((cz - oz) / sd * n_ctrl, 0, n_ctrl - 1))
            if wsd[jj, ii] < ax + 2 or cliff[jj, ii] > 0.01 or mound[jj, ii] > 0.01 or paved[jj, ii] > 0.05 or wall_mask[jj, ii] > 0.05:
                continue
            if any(math.dist((cx, cz), q) < ax + r + 1.0 for q, r in keep_free):
                continue
            c = disc_window(ras, cx, cz, max(ax, az) * 1.6 + 2)
            if not c:
                continue
            i0, i1, j0, j1, _ = c
            X = ras.x[i0:i1][None, :]
            Z = ras.z[j0:j1][:, None]
            dxn = (X - cx) / ax
            dzn = (Z - cz) / az
            d = np.sqrt(dxn * dxn + dzn * dzn) + (n_mid[j0:j1, i0:i1] - 0.5) * 0.8
            pools[j0:j1, i0:i1] = np.maximum(pools[j0:j1, i0:i1], 1 - ss(0.35, 1.0, d))
            placed += 1
        puddle = np.clip(pot + pools * 0.9, 0.0, 1.0)
        in_ruts = rut_b * ss(0.3, 0.55, fbm(ras, [20, 7], [0.6, 0.4], seed + 8)) * 0.95 * min(1.0, a_eff)
        puddle = np.maximum(puddle, in_ruts)
        puddle *= ss(0.6, 2.2, wsd) * (1.0 - cliff) * (1.0 - mound) * (1.0 - paved) * (1.0 - wall_mask) * (1.0 - deck)
        # no standing water inside the heavily trampled camp cores and on kit structures is not needed (the shader hides it under the mesh)
    # ---- grass density
    dens = (1 - T * 0.72) * (0.55 + 0.45 * n_mid) * (1 - ss(0.35, 0.6, puddle))
    dens *= 0.65 + 0.35 * n_small
    dens = np.clip(dens * 1.2, 0, 1)
    dens *= (1 - paved) * (1 - wall_mask) * (1 - cliff) * (1 - deck) * ss(0.2, 1.4, wsd)
    dens *= 1.0 - 0.5 * ss(0.4, 1.0, mound)

    # ---- zone
    nz = 512
    zr = Ras(ox, oz, sw, sd, nz)
    macro = down(n_big, nz)
    mid = down(n_mid, nz)
    zone_noise = fbm(zr, [34, 14], [0.6, 0.4], seed + 9)
    tz = down(T, nz)
    zone = np.zeros((nz, nz), np.float32)
    if zone_style == "patches":
        zn2 = fbm(zr, [26, 9], [0.6, 0.4], seed + 10)
        zone = np.where(zn2 > 0.55, 1.0, 0.0).astype(np.float32)
        zone = np.where(tz > 0.35, 0.5, zone)
    elif zone_style == "mixed":
        zone = np.where(tz > 0.35, 0.5, np.where(zone_noise > 0.62, 1.0, 0.0)).astype(np.float32)
    elif zone_style == "town":
        dist_b = np.full((nz, nz), 1e3, np.float32)
        for it in items:
            if it["kind"] == "landmark" and it["type"] in G.BLD_TYPES and it["type"] not in ("stone_lion", "stele", "well"):
                pos, ext = item_extent(res, it)
                if pos is not None:
                    c = disc_window(zr, pos[0], pos[1], ext + 14)
                    if c:
                        i0, i1, j0, j1, d = c
                        dist_b[j0:j1, i0:i1] = np.minimum(dist_b[j0:j1, i0:i1], np.maximum(d - ext, 0))
        zone = np.where(dist_b < 7.0, 0.5, 0.0).astype(np.float32)
        zone = np.where(tz > 0.35, 0.5, zone)
        garden = (zone_noise > 0.6) & (dist_b > 9.0) & (down(paved, nz) < 0.05)
        zone = np.where(garden, 1.0, zone)
    else:   # none
        zone = np.where(tz > 0.35, 0.5, 0.0).astype(np.float32)
    zone_cliff = down(cliff, nz)
    if zone_style != "none":
        zone = np.where(zone_cliff > 0.3, 1.0, zone)
    zimg = Image.fromarray(u8(zone), "L")
    from PIL import ImageFilter
    zimg = zimg.filter(ImageFilter.GaussianBlur(2.2))
    zone_b = np.asarray(zimg, np.float32) / 255.0
    puddle_d = down(puddle, nz)
    wet_edge = ss(0.18, 0.4, puddle_d) * (1 - ss(0.5, 0.8, puddle_d))
    wsd_z = down(wsd, nz)
    shore = np.exp(-(np.maximum(wsd_z, 0.0) / 2.2) ** 2) * (wsd_z > -0.5)
    wet_edge = np.clip(np.maximum(wet_edge, shore), 0, 1)

    # ---- reed band (cpu G)
    reed_w = 1.0 + 0.5 * max(0.0, reeds_amt - 1.0)
    outside = ss(4.5 * reed_w, 0.6, np.maximum(wsd, 0.0)) * (wsd >= 0)
    inside = ss(-2.2, -0.2, wsd) * (wsd < 0) * np.where(shallow_sd < 0, 1.0, 0.45)
    reed = np.clip(np.maximum(outside, inside) * (0.45 + 0.8 * n_mid), 0, 1) * min(1.0, reeds_amt)
    reed = np.maximum(reed, wet_edge_up(wet_edge, n_ctrl) * 0.5 * min(1.0, reeds_amt) * ss(0.2, 0.5, n_mid))
    reed *= (1 - paved) * (1 - cliff) * (1 - deck)

    # ---- calm edge: fade trample/puddle/ruts beyond the walkable rectangle
    X = ras.x[None, :]
    Z = ras.z[:, None]
    dxo = np.maximum(np.maximum(wx0 - X, X - wx1), 0.0)
    dzo = np.maximum(np.maximum(wz0 - Z, Z - wz1), 0.0)
    dout = np.sqrt(dxo * dxo + dzo * dzo)
    edge = 1.0 - ss(5.0, MARGIN - 0.5, dout)
    T *= edge
    puddle *= edge
    rut_b *= edge
    dens = dens * edge + (1 - edge) * 0.7 * ss(-0.5, 2.0, wsd)
    reed *= edge

    ctrl = np.dstack([u8(T), u8(puddle), u8(rut_b), u8(dens)])
    zone_png = np.dstack([u8(macro), u8(mid), u8(zone_b), u8(wet_edge)])
    cpu = np.dstack([u8(down(dens, N_CPU)), u8(down(reed, N_CPU)), u8(down(T, N_CPU)), u8(down(puddle, N_CPU))])

    os.makedirs(outdir, exist_ok=True)
    Image.fromarray(ctrl, "RGBA").save(os.path.join(outdir, "ctrl.png"), compress_level=6)
    Image.fromarray(zone_png, "RGBA").save(os.path.join(outdir, "zone.png"), compress_level=6)
    Image.fromarray(cpu, "RGBA").save(os.path.join(outdir, "cpu.png"), compress_level=6)
    key = G.stable_hash(m, extras, VERSION, n_ctrl)
    with open(os.path.join(outdir, "rect.json"), "w") as f:
        json.dump({"origin": [ox, oz], "size": [sw, sd], "hash": key}, f)
    sizes = {k: os.path.getsize(os.path.join(outdir, k + ".png")) for k in ("ctrl", "zone", "cpu")}
    wm = (X >= wx0) & (X <= wx1) & (Z >= wz0) & (Z <= wz1)
    def pct(a, thr):
        return 100.0 * float((a[wm] > thr).mean())
    stats = "trample %2d%% puddle %2d%% water %2d%% ruts %.1f%% grass %.2f" % (pct(T, 0.4), pct(puddle, 0.5), 100.0 * float((wsd[wm] < 0).mean()), pct(rut_b, 0.3), float(dens[wm].mean()))
    line = "baked %-14s %s %dx%d  ctrl %.2f MB zone %.2f MB cpu %.2f MB  %s  %.1fs" % (
        name_id, m.get("theme"), W, D, sizes["ctrl"] / 1e6, sizes["zone"] / 1e6, sizes["cpu"] / 1e6, stats, time.time() - t0)
    if verbose:
        print(line)
    return {"dir": outdir, "sizes": sizes, "line": line}


def wet_edge_up(a, n):
    return up(a, n)


# ------------------------------------------------------------------------------------------------------------------ .import files
def write_imports(outdir):
    import make_import as MI
    root = MI.project_root(outdir)
    used = MI.used_uids(root)
    import random
    rnd = random.Random()
    wrote = []
    for fn in ("ctrl.png", "zone.png"):
        p = os.path.join(outdir, fn)
        if os.path.exists(p + ".import"):
            continue
        with open(p + ".import", "w") as f:
            f.write(MI.make(root, p, MI.new_uid(used, rnd)))
        wrote.append(fn + ".import")
    return wrote


def main(argv):
    args = list(argv)
    force = "--force" in args
    demos = "--demos" in args
    no_imp = "--no-import" in args
    quiet = "--quiet" in args
    res = N_CTRL
    names = []
    out_root = G.MAPS_OUT
    i = 0
    do_all = False
    while i < len(args):
        a = args[i]
        if a == "--all":
            do_all = True
        elif a == "--res":
            res = int(args[i + 1])
            i += 1
        elif a == "--out":
            out_root = args[i + 1]
            i += 1
        elif not a.startswith("--"):
            names.append(a)
        i += 1
    if do_all or demos:
        names = [x[0] for x in G.list_inputs() if (do_all and x[2] == "campaign") or (demos and x[2] == "demo")]
    if not names:
        print(__doc__)
        return 2
    seen = set()
    rc = 0
    for nm in names:
        if nm in seen:
            continue
        seen.add(nm)
        mid, m, ex, path = G.load_by_name(nm)
        outdir = os.path.join(out_root, mid)
        if not force and os.path.exists(os.path.join(outdir, "rect.json")):
            try:
                old = json.load(open(os.path.join(outdir, "rect.json"))).get("hash")
            except ValueError:
                old = None
            if old == G.stable_hash(m, ex, VERSION, res):
                print("up to date %s (use --force to bake again)" % mid)
                continue
        try:
            bake(mid, m, ex, outdir, res, verbose=not quiet)
            if not no_imp and res == N_CTRL:
                w = write_imports(outdir)
                if w and not quiet:
                    print("   wrote " + ", ".join(w))
        except Exception as e:   # keep going with the other maps
            import traceback
            traceback.print_exc()
            print("FAILED %s: %s" % (mid, e))
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

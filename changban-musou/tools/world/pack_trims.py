"""Builds the building-kit trim textures:  next/game/assets/world/trim/<id>_d.jpg (albedo), <id>_n.jpg (normal, OpenGL / Godot), <id>_m.jpg (ORM: R occlusion, G roughness, B metal).
1024 px, seamless, **1 UV unit = 1 metre of surface**.  python3 -I tools/world/pack_trims.py [id ...] [--out DIR]
Sources: CC0 files in assets-src/world_dl (Poly Haven, ambientCG; fetched by fetch_world.py) and a few made here with numpy (bronze, gold, rope pattern, soot, strata, battens).
Scale: a source that shows more than 1 m (Poly Haven gives its size in mm) is cropped to 1 m. The crop window is searched (size within +-10 percent, position anywhere) so that opposite
edges match best, then a narrow cross fade (8 percent) removes what is left. A source smaller than 1 m is tiled. Grain of wood and bamboo runs along V (up), planks of a hull along U.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageFile

ImageFile.MAXBLOCK = 2 ** 26   # jpeg optimize needs a big block for 1024 px

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
DL = f"{ROOT}/assets-src/world_dl"
SCOUT = f"{ROOT}/assets-src/scout/ambientcg"
N = 1024
SEED = 7


# ---------------------------------------------------------------- loading
def ld(p, mode="RGB"):
    return np.asarray(Image.open(p).convert(mode)).astype(np.float32) / 255.0


def load_src(kind, name):
    if kind in ("acg", "scout"):
        b = (f"{DL}/acg/{name}" if kind == "acg" else f"{SCOUT}/{name}") + f"/{name}_2K-JPG_"
        m = dict(diff=ld(b + "Color.jpg"), nor=ld(b + "NormalGL.jpg"), rough=ld(b + "Roughness.jpg", "L"), disp=ld(b + "Displacement.jpg", "L"))
        m["ao"] = ld(b + "AmbientOcclusion.jpg", "L") if os.path.exists(b + "AmbientOcclusion.jpg") else np.ones_like(m["rough"])
        m["metal"] = ld(b + "Metalness.jpg", "L") if os.path.exists(b + "Metalness.jpg") else np.zeros_like(m["rough"])
        return m
    folder = "ph_tex" if kind == "ph2" else "ph_tex_1k"
    b = f"{DL}/{folder}/{name}/{name}_"
    arm = ld(b + "arm.jpg")
    return dict(diff=ld(b + "Diffuse.jpg"), nor=ld(b + "nor_gl.jpg"), rough=arm[..., 1], ao=arm[..., 0], metal=arm[..., 2], disp=ld(b + "Displacement.jpg", "L"))


def ph_size_m(name):
    t = json.load(open(f"{DL}/api/textures.json"))
    return t[name]["dimensions"][0] / 1000.0


# ---------------------------------------------------------------- tiling and cropping
def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def blur3(g):
    p = np.pad(g, 1, mode="wrap")
    return sum(p[i:i + g.shape[0], j:j + g.shape[1]] for i in range(3) for j in range(3)) / 9.0


def find_crop(g, s0, vary=0.10):
    """window size s (px) and position (oy, ox) with the best matching opposite edges; the source is seamless, so indices wrap."""
    H = g.shape[0]
    g = blur3(g)
    best = (1e9, None)
    step = max(2, int(s0 * 0.012))
    offs = list(range(0, H, max(16, H // 40)))
    for s in range(int(s0 * (1 - vary)), int(s0 * (1 + vary)) + 1, step):
        if s >= H:
            continue
        ar = np.arange(s)
        for oy in offs:
            ys = (oy + ar) % H
            for ox in offs:
                xs = (ox + ar) % H
                m = np.abs(g[oy, xs] - g[(oy + s) % H, xs]).mean() + np.abs(g[ys, ox] - g[ys, (ox + s) % H]).mean()
                m += 0.004 * abs(s - s0) / s0
                if m < best[0]:
                    best = (m, (s, oy, ox))
    return best[1], best[0]


def seam_blend(ext, s):
    """ext is (s+b, s+b, C) cut from a wrapped source; returns (s, s, C) that tiles. b = band of the cross fade."""
    b = ext.shape[0] - s
    t = smoothstep(np.arange(b) / b)
    R = ext[:, :s].copy()
    tx = t[None, :, None]
    R[:, :b] = (1 - tx) * ext[:, s:s + b] + tx * ext[:, :b]
    T = R[:s].copy()
    ty = t[:, None, None]
    T[:b] = (1 - ty) * R[s:s + b] + ty * R[:b]
    return T


def take(a, oy, ox, h, w):
    H, W = a.shape[:2]
    return a[(oy + np.arange(h)) % H][:, (ox + np.arange(w)) % W]


def to_n(a):
    """float 0..1 (any channel count) -> N x N float, Lanczos"""
    a8 = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    if a8.ndim == 2:
        im = Image.fromarray(a8, "L")
    else:
        im = Image.fromarray(a8, "RGB")
    return np.asarray(im.resize((N, N), Image.LANCZOS)).astype(np.float32) / 255.0


def source(kind, name, size_m=None, rot=0, tile=1, vary=0.10, band=0.08):
    """load a source and bring it to N x N for exactly 1 m. size_m = what the source shows (default: Poly Haven metadata)."""
    m = load_src(kind, name)
    h0, w0 = m["diff"].shape[:2]
    if h0 != w0:   # a few ambientCG sets are 1:2: repeat the short side so that it is square (the source is seamless)
        ry, rx = max(1, w0 // h0), max(1, h0 // w0)
        m = {k: np.tile(v, (ry, rx, 1) if v.ndim == 3 else (ry, rx)) for k, v in m.items()}
    if size_m is None and kind.startswith("ph"):
        size_m = ph_size_m(name)
    size_m = size_m or 1.0
    if rot:
        m = {k: np.rot90(v, rot).copy() for k, v in m.items()}
    if tile > 1:
        m = {k: np.tile(v, (tile, tile, 1) if v.ndim == 3 else (tile, tile)) for k, v in m.items()}
        size_m *= tile
    H = m["diff"].shape[0]
    if size_m > 1.05:
        s0 = H / size_m
        # the edge match is judged on albedo and height together
        g = m["diff"].mean(2) * 0.6 + m["disp"] * 0.4
        (s, oy, ox), score = find_crop(g, s0, vary)
        b = int(s * band)
        out = {}
        for k, v in m.items():
            ext = take(v, oy, ox, s + b, s + b)
            ext = ext[..., None] if ext.ndim == 2 else ext
            t = seam_blend(ext, s)
            out[k] = t[..., 0] if v.ndim == 2 else t
        m = out
        print(f"   crop {name}: {size_m:.2f} m source, window {s}px of {H} (target {s0:.0f}), edge mismatch {score:.4f}")
    return {k: to_n(v) for k, v in m.items()}


# ---------------------------------------------------------------- colour
def lum(d):
    return d[..., 0] * 0.2126 + d[..., 1] * 0.7152 + d[..., 2] * 0.0722


def rgb2hsv(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rc = np.where(m, (mx - r) / np.maximum(d, 1e-6), 0); gc = np.where(m, (mx - g) / np.maximum(d, 1e-6), 0); bc = np.where(m, (mx - b) / np.maximum(d, 1e-6), 0)
    h = np.where(mx == r, bc - gc, np.where(mx == g, 2.0 + rc - bc, 4.0 + gc - rc))
    h = (h / 6.0) % 1.0
    h = np.where(m, h, 0)
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return np.stack([h, s, mx], -1)


def hsv2rgb(c):
    h, s, v = c[..., 0], c[..., 1], c[..., 2]
    i = np.floor(h * 6).astype(np.int32) % 6
    f = h * 6 - np.floor(h * 6)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r = np.choose(i, [v, q, p, p, t, v]); g = np.choose(i, [t, v, v, q, p, p]); b = np.choose(i, [p, p, t, v, v, q])
    return np.stack([r, g, b], -1)


def grade(d, h=0.0, s=1.0, v=1.0, gamma=1.0, contrast=1.0):
    c = rgb2hsv(np.clip(d, 0, 1))
    c[..., 0] = (c[..., 0] + h / 360.0) % 1.0
    c[..., 1] = np.clip(c[..., 1] * s, 0, 1)
    c[..., 2] = np.clip(c[..., 2] * v, 0, 1)
    out = hsv2rgb(c)
    if contrast != 1.0:
        out = (out - out.mean()) * contrast + out.mean()
    return np.clip(out, 0, 1) ** gamma


def grey_map(d, lo, hi, tint=(1, 1, 1), keep=0.1):
    """luminance of d stretched to [lo, hi] and tinted; keep = share of the original colour that stays (weathering variety)."""
    L = lum(d)
    p2, p98 = np.percentile(L, 2), np.percentile(L, 98)
    ln = np.clip((L - p2) / max(p98 - p2, 1e-6), 0, 1)
    out = lo + (hi - lo) * ln
    t = np.array(tint, np.float32); t = t / lum(t)
    grey = out[..., None] * t
    orig = d * (out / np.maximum(L, 1e-4))[..., None]
    return np.clip(grey * (1 - keep) + orig * keep, 0, 1)


def gradient_map(x, colours):
    """x in 0..1 -> colour ramp through the given RGB stops"""
    cs = np.array(colours, np.float32)
    k = len(cs) - 1
    xs = np.clip(x, 0, 1) * k
    i = np.clip(np.floor(xs).astype(np.int32), 0, k - 1)
    f = (xs - i)[..., None]
    return cs[i] * (1 - f) + cs[i + 1] * f


def stretch(x, a=2, b=98):
    lo, hi = np.percentile(x, a), np.percentile(x, b)
    return np.clip((x - lo) / max(hi - lo, 1e-6), 0, 1)


# ---------------------------------------------------------------- procedural
def noise(n=N, ax=8.0, ay=8.0, p=2.0, seed=0):
    """periodic noise, zero mean, unit std. ax/ay = cutoff in cycles per tile (small = big features); spectrum falls with power p."""
    rng = np.random.RandomState(SEED + seed)
    f = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(f, f)
    amp = (1.0 + (fx / ax) ** 2 + (fy / ay) ** 2) ** (-p / 2.0)
    amp[0, 0] = 0
    F = (rng.randn(n, n) + 1j * rng.randn(n, n)) * amp
    x = np.real(np.fft.ifft2(F))
    return ((x - x.mean()) / (x.std() + 1e-9)).astype(np.float32)


def normal_from_height(h, k):
    """GL normal (green = up in the image, i.e. towards smaller row numbers); h in 0..1, k = slope scale"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * N * k / 1024.0
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * N * k / 1024.0
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def add_height(nor, h_add, k):
    """add a small extra relief (h_add in 0..1) to an existing normal map (float 0..1 rgb)"""
    n = nor * 2 - 1
    na = normal_from_height(h_add, k)
    n = np.stack([n[..., 0] + na[..., 0], n[..., 1] + na[..., 1], n[..., 2]], -1)
    n = n / np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def lin_check():
    """sanity check of the sign convention: normal_from_height(disp) must agree with the normal map of a real source"""
    m = load_src("acg", "Ground087")
    d = to_n(m["disp"]); n = to_n(m["nor"]) * 2 - 1
    g = normal_from_height(d, 40.0)
    cx = np.corrcoef(g[..., 0].ravel(), n[..., 0].ravel())[0, 1]; cy = np.corrcoef(g[..., 1].ravel(), n[..., 1].ravel())[0, 1]
    return cx, cy


# ---------------------------------------------------------------- recipes: each returns dict diff, nor, rough, ao, metal (float, N x N)
def R_roof(dark):
    m = source("ph2", "roof_tiles_14")
    if dark:
        m["diff"] = grey_map(m["diff"], 0.03, 0.20, (0.95, 1.0, 1.06), keep=0.06)
        m["rough"] = np.clip(m["rough"] * 0.8, 0, 1)
    else:
        m["diff"] = grey_map(m["diff"], 0.07, 0.40, (0.97, 1.0, 1.04), keep=0.08)
    return m


def R_rammed():
    m = source("acg", "Ground087", size_m=1.5, rot=1)
    d = grade(m["diff"], h=2, s=0.80, v=0.78)
    y = np.arange(N)[:, None] / N * np.ones((1, N))
    warp = noise(N, 6, 6, 2.2, 1) * 0.004 + noise(N, 40, 2, 2.0, 2) * 0.0015
    ly = (y + warp) * 8.0                                   # 8 lifts per metre (12.5 cm)
    idx = np.floor(ly).astype(np.int32)
    lf = ly - np.floor(ly)
    rng = np.random.RandomState(SEED + 3)
    tint = rng.uniform(-0.055, 0.055, 8)[idx % 8]
    warmth = rng.uniform(-0.03, 0.03, 8)[idx % 8]
    groove = np.exp(-lf / 0.045)                            # dark seam at the bottom of every lift
    bulge = 0.35 * smoothstep(lf * 1.2) * (1 - smoothstep((lf - 0.7) / 0.3)) + 0.25 * lf
    d = d * (1 + tint)[..., None] * (1 - 0.22 * groove)[..., None]
    d[..., 0] *= 1 + warmth; d[..., 2] *= 1 - warmth
    h = bulge - 0.9 * groove + noise(N, 120, 30, 1.2, 4) * 0.03
    m["diff"] = np.clip(d, 0, 1)
    m["nor"] = add_height(m["nor"], h, 14.0)
    m["ao"] = np.clip(m["ao"] * (1 - 0.35 * groove), 0, 1)
    m["rough"] = np.clip(m["rough"] * 0.5 + 0.55, 0, 1)
    return m


def R_brick():
    m = source("acg", "Bricks061", size_m=1.2)
    L = lum(m["diff"])
    d = grey_map(m["diff"], 0.10, 0.62, (0.95, 1.0, 1.06), keep=0.15)
    mortar = smoothstep((L - 0.55) / 0.3)[..., None]          # light joints stay lighter but not white
    d = d * (1 - 0.0 * mortar)
    m["diff"] = d
    return m


def R_plaster():
    m = source("acg", "Plaster003", size_m=1.5)
    d = grade(m["diff"], h=6, s=0.55, v=0.93)
    d = d * np.array([1.0, 0.965, 0.90])
    # soot: long vertical dark streaks, stronger towards the top of the tile
    st = noise(N, 70, 3.0, 2.2, 5)
    st2 = noise(N, 30, 2.0, 2.0, 6)
    s = smoothstep((st * 0.7 + st2 * 0.5 + 0.2) / 1.6)
    y = np.arange(N)[:, None] / N
    top = 0.72 + 0.28 * np.cos(2 * math.pi * y)
    soot = np.clip(s * top, 0, 1) ** 1.3
    d = d * (1 - 0.30 * soot)[..., None] * np.array([1.0, 0.99, 0.96])
    m["diff"] = np.clip(d, 0, 1)
    m["rough"] = np.clip(m["rough"] * 0.8 + 0.2 * soot, 0, 1)
    return m


def R_stone():
    m = source("ph2", "stone_brick_wall_001")
    m["diff"] = grade(grey_map(m["diff"], 0.12, 0.70, (1.0, 1.0, 1.01), keep=0.18), s=0.9, v=1.0)
    return m


def R_stone_dark():
    m = source("ph2", "rock_wall_08")
    m["diff"] = grey_map(m["diff"], 0.05, 0.38, (0.98, 1.0, 1.04), keep=0.12)
    return m


def R_stone_paving():
    m = source("acg", "PavingStones133", size_m=1.6)
    m["diff"] = grey_map(m["diff"], 0.10, 0.60, (1.0, 1.0, 0.99), keep=0.12)
    return m


def R_wood_dark():
    m = source("acg", "Planks023B", size_m=1.2, rot=1)
    m["diff"] = grade(grey_map(m["diff"], 0.03, 0.24, (1.12, 1.0, 0.82), keep=0.1), s=1.0)
    return m


def R_wood_red():
    m = source("acg", "PaintedWood003", size_m=1.0)
    d = grade(m["diff"], h=3, s=0.95, v=0.62)
    d = d * 0.55 + d.mean((0, 1)) * 0.45                  # the source is a coarse paint: calm it down, keep some wear
    # vertical grain shows through the lacquer
    gr = noise(N, 90, 2.0, 1.8, 8)
    d = d * (1 + 0.08 * gr)[..., None]
    m["diff"] = np.clip(d, 0, 1)
    nn = m["nor"] * 2 - 1
    nn[..., :2] *= 0.30
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    m["nor"] = add_height(nn * 0.5 + 0.5, gr * 0.02 + 0.5, 10.0)
    m["rough"] = np.clip(m["rough"] * 0.55 + 0.1, 0, 1)
    return m


def R_wood_plank():
    m = source("ph2", "old_planks_02")
    m["diff"] = grade(m["diff"], h=2, s=1.25, v=0.95)
    return m


def R_wood_bark():
    m = source("ph2", "pine_bark")
    m["diff"] = grade(m["diff"], h=-4, s=0.55, v=0.72)
    return m


def R_wood_weathered():
    m = source("ph2", "wood_planks_grey")
    m["diff"] = grade(m["diff"], h=14, s=0.9, v=1.25)
    return m


def R_canvas():
    m = source("acg", "Fabric044", size_m=0.6, tile=2)
    m["diff"] = grade(m["diff"], h=4, s=1.5, v=1.0) * np.array([1.0, 0.95, 0.82])
    m["diff"] = np.clip(m["diff"], 0, 1)
    return m


def R_cloth(rgb, v_boost=1.0):
    m = source("acg", "Fabric062", size_m=0.6, tile=2)
    L = lum(m["diff"])
    ratio = np.clip(L / max(L.mean(), 1e-4), 0.55, 1.6)
    t = np.array(rgb, np.float32)
    m["diff"] = np.clip(t * ratio[..., None] * v_boost, 0, 1)
    return m


def R_iron():
    m = source("scout", "Metal047B", size_m=1.0)
    L = lum(m["diff"])
    ln = stretch(L)
    d = grey_map(m["diff"], 0.07, 0.30, (0.92, 0.95, 1.05), keep=0.30)
    m["diff"] = d
    m["metal"] = np.full((N, N), 0.88, np.float32) - 0.25 * stretch(rgb2hsv(m["diff"])[..., 1])
    m["rough"] = np.clip(m["rough"] * 0.5 + 0.30, 0, 1)
    return m


def R_bronze():
    h = noise(N, 14, 14, 2.4, 11) * 0.6 + noise(N, 120, 120, 1.5, 12) * 0.35
    hn = stretch(h)
    patina = 0.8 * smoothstep((noise(N, 8, 8, 2.8, 13) + 0.45 * noise(N, 40, 40, 1.6, 14) - 0.55) * 1.2)
    base = gradient_map(hn, [(0.20, 0.145, 0.085), (0.40, 0.29, 0.16), (0.60, 0.45, 0.26)])
    green = gradient_map(hn, [(0.10, 0.19, 0.16), (0.17, 0.32, 0.27), (0.26, 0.42, 0.35)])
    d = base * (1 - patina[..., None]) + green * patina[..., None]
    sc = np.maximum(noise(N, 400, 3, 1.0, 15), 0)                      # fine scratches (vertical) and (horizontal)
    sc2 = np.maximum(noise(N, 3, 400, 1.0, 16), 0)
    scr = np.clip((sc + sc2 - 2.3) * 0.5, 0, 1)
    d = np.clip(d + scr[..., None] * 0.12, 0, 1)
    nor = normal_from_height(hn * 0.5 + 0.5 * stretch(noise(N, 60, 60, 1.8, 17)) * 0.3, 5.0) * 0.5 + 0.5
    return dict(diff=d, nor=nor, rough=np.clip(0.42 + 0.35 * patina - 0.12 * scr + 0.08 * noise(N, 100, 100, 1.5, 18), 0.15, 1),
                ao=np.clip(0.75 + 0.25 * hn, 0, 1), metal=np.clip(1 - 0.75 * patina, 0, 1))


def R_gold():
    dents = noise(N, 24, 24, 1.3, 21) * 0.5 + noise(N, 90, 90, 1.0, 22) * 0.3
    hn = stretch(dents)
    sc = np.maximum(noise(N, 500, 3, 1.0, 23), 0); sc2 = np.maximum(noise(N, 4, 500, 1.0, 24), 0)
    scr = np.clip((sc + sc2 - 2.4) * 0.5, 0, 1)
    base = gradient_map(hn, [(0.84, 0.60, 0.20), (0.97, 0.74, 0.30), (1.0, 0.82, 0.42)])
    d = np.clip(base * (1 - 0.10 * scr[..., None]), 0, 1)
    nor = normal_from_height(hn, 7.0) * 0.5 + 0.5
    return dict(diff=d, nor=nor, rough=np.clip(0.26 + 0.12 * stretch(noise(N, 60, 60, 1.5, 25)) + 0.2 * scr, 0.1, 1),
                ao=np.clip(0.85 + 0.15 * hn, 0, 1), metal=np.ones((N, N), np.float32))


def R_rope():
    m = source("scout", "Rope001", size_m=1.0 / 8.0)            # tile 8 x 8: 40 strands per metre, a rope of 4 cm shows about 3 of them
    small = {k: np.asarray(Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8)).resize((128, 128), Image.LANCZOS)).astype(np.float32) / 255.0 for k, v in load_src("scout", "Rope001").items()}
    out = {k: (np.tile(v, (8, 8, 1)) if v.ndim == 3 else np.tile(v, (8, 8))) for k, v in small.items()}
    out["diff"] = grade(out["diff"], h=-3, s=0.9, v=0.85)
    return out


def R_thatch():
    m = source("ph1", "thatch_roof_angled", size_m=0.54, tile=2)
    L = lum(m["diff"])
    ln = stretch(L, 2, 99)
    m["diff"] = gradient_map(ln, [(0.12, 0.08, 0.04), (0.38, 0.27, 0.12), (0.70, 0.55, 0.28), (0.88, 0.76, 0.46)])
    m["rough"] = np.clip(m["rough"] * 0.3 + 0.7, 0, 1)
    return m


def R_charred():
    m = source("acg", "Bark001", size_m=1.5)
    ln = stretch(lum(m["diff"]), 2, 99)
    ridge = stretch(m["disp"], 5, 95)
    x = np.clip(ln * 0.5 + ridge * 0.5, 0, 1)
    m["diff"] = gradient_map(x ** 1.4, [(0.012, 0.011, 0.010), (0.045, 0.042, 0.040), (0.16, 0.15, 0.145)])
    m["rough"] = np.clip(0.80 + 0.15 * ridge, 0, 1)
    return m


def R_leather():
    m = source("scout", "Leather014", size_m=0.8, tile=1)
    m["diff"] = grade(m["diff"], h=2, s=0.95, v=1.15)
    return m


def R_sail():
    m = source("acg", "Fabric044", size_m=0.6, tile=2)
    d = grade(m["diff"], h=5, s=1.4, v=0.95) * np.array([1.0, 0.93, 0.76])
    y = (np.arange(N)[:, None] / N) * np.ones((1, N))
    ly = (y * 4.0) % 1.0                                       # 4 battens per metre
    # batten: 3 cm wide bamboo strip, a thin rope seam above it
    c = np.minimum(ly, 1 - ly)
    batten = smoothstep(1 - np.abs(ly - 0.5) / 0.07)
    seam = np.exp(-((ly - 0.5 + 0.10) / 0.012) ** 2) * 0.6
    bamboo = np.array([0.36, 0.25, 0.12]) * (0.85 + 0.15 * noise(N, 300, 2, 1.0, 30))[..., None]
    d = d * (1 - batten[..., None]) + bamboo * batten[..., None]
    d = d * (1 - 0.35 * seam[..., None])
    sag = noise(N, 5, 3, 2.0, 31) * 0.05                       # soft cloth waves between battens
    h = 0.55 * batten + sag + 0.1 * np.sin(ly * math.pi) * (1 - batten)
    m["diff"] = np.clip(d, 0, 1)
    m["nor"] = add_height(m["nor"], h, 8.0)
    m["rough"] = np.clip(m["rough"] * (1 - batten) + 0.55 * batten, 0, 1)
    return m


def R_hull():
    m = source("ph2", "dark_planks")
    m["diff"] = grade(grey_map(m["diff"], 0.025, 0.20, (1.15, 1.0, 0.82), keep=0.15), s=1.0)
    return m


def R_bamboo():
    m = source("ph2", "bamboo_wall")
    m["diff"] = grade(m["diff"], h=10, s=1.0, v=1.12)
    return m


RECIPES = {
    "roof_tile": lambda: R_roof(False), "roof_tile_dark": lambda: R_roof(True),
    "wall_rammed": R_rammed, "wall_brick": R_brick, "wall_plaster": R_plaster,
    "stone": R_stone, "stone_dark": R_stone_dark, "stone_paving": R_stone_paving,
    "wood_dark": R_wood_dark, "wood_red": R_wood_red, "wood_plank": R_wood_plank, "wood_bark": R_wood_bark, "wood_weathered": R_wood_weathered,
    "cloth_canvas": R_canvas,
    "cloth_red": lambda: R_cloth((0.50, 0.075, 0.06)), "cloth_blue": lambda: R_cloth((0.085, 0.17, 0.34)), "cloth_black": lambda: R_cloth((0.075, 0.074, 0.08)),
    "iron": R_iron, "bronze": R_bronze, "gold": R_gold, "rope": R_rope, "thatch": R_thatch, "charred": R_charred, "leather": R_leather,
    "sail": R_sail, "hull": R_hull, "bamboo": R_bamboo,
}
IDS = list(RECIPES)


def write(out, tid, m):
    d = np.clip(m["diff"], 0, 1)
    n = m["nor"]
    nn = n * 2 - 1
    nz = np.sqrt(np.clip(1 - nn[..., 0] ** 2 - nn[..., 1] ** 2, 0, 1))
    n = np.stack([n[..., 0], n[..., 1], nz * 0.5 + 0.5], -1)
    orm = np.stack([np.clip(m["ao"], 0, 1), np.clip(m["rough"], 0, 1), np.clip(m["metal"], 0, 1)], -1)
    def save(a, name, q, sub):
        Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(f"{out}/{tid}_{name}.jpg", quality=q, subsampling=sub, optimize=True)
    # sizes matter (budget): albedo 4:2:0 q86; normal and ORM keep full chroma (their channels are separate data) at q82
    save(d, "d", 86, 2); save(n, "n", 82, 0); save(orm, "m", 82, 0)
    sz = sum(os.path.getsize(f"{out}/{tid}_{k}.jpg") for k in "dnm") / 1e3
    # tiling check: wrap-around difference vs neighbour difference
    a = d.astype(np.float32)
    wrap = np.abs(a[:, 0] - a[:, -1]).mean() + np.abs(a[0] - a[-1]).mean()
    inner = np.abs(a[:, 1:] - a[:, :-1]).mean() + np.abs(a[1:] - a[:-1]).mean()
    print(f"{tid}: {sz:.0f} KB  seam {wrap / max(inner, 1e-6):.2f}  albedo mean {d.mean():.2f}  rough {m['rough'].mean():.2f}  metal {m['metal'].mean():.2f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    out = f"{ROOT}/next/game/assets/world/trim"
    if "--out" in args:
        i = args.index("--out"); out = args[i + 1]; args = args[:i] + args[i + 2:]
    os.makedirs(out, exist_ok=True)
    if "--check" in args:
        print("normal sign check (1.0 = same, -1 = flipped):", lin_check()); sys.exit()
    for tid in (args or IDS):
        m = RECIPES[tid]()
        write(out, tid, m)

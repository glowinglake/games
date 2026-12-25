"""Shared numpy helpers for the tiling texture generators (texgen2*.py).  Plain python3 + numpy + Pillow, no Blender.

Conventions (match next/game/shaders/char.gdshaderinc):
  * images are float32 arrays, row 0 = TOP of the file (Godot UV v = 0).  colors are sRGB encoded 0..1.
  * `<stem>_col.png`  RGB (+ alpha only when the set uses it: cord mask, thread mask or cut-out),
    `<stem>_nrm.png`  OpenGL normal map (green = up in the image),  `<stem>_orm.png`  R = AO, G = roughness, B = metal.
  * every generator must tile: use periodic noise, wrap-drawing and integer cell counts per tile.

A generator is a function registered with @texset(...); it ends with finish(name, ...), which writes the three maps.
"""
import os, sys, json, math, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "next", "game", "assets", "char", "tex")
N = 1024
# stems that already exist in OUT and belong to other people: never written
RESERVED = {"lamellar", "scale", "steel", "trim", "brown_leather", "rough_linen", "quatrefoil_jacquard_fabric", "hero_body", "hero_head",
            "hero_hair", "sa_body", "sa_head", "sb_body", "sb_head"}
REG = {}          # name -> registry entry (see texset)
F32 = np.float32


# ------------------------------------------------------------------ registry
def texset(name, desc, uv, tint="#ffffff", slot="", kind="set", presets=(), size=(N, N), group="", **preset):
    """Registers a generator.  uv = tiles per metre (shader uv_scale), tint = recommended tint (hex or rgb list, may exceed 1),
    slot = where to use it, preset = extra descriptor keys (gray, metal_mul, rough_mul, cloth, has_cord, cord_tint, nrm_depth, dirt, sway...).
    presets = extra named variants [(preset_name, {"tint": ..., "uv": ..., other descriptor keys})].
    kind: "set" (col/nrm/orm), "decal" (single RGBA png in decals/), "atlas" (set that does not tile)."""
    def deco(fn):
        assert name not in REG, "duplicate set " + name
        assert name not in RESERVED, "reserved stem " + name
        REG[name] = dict(name=name, fn=fn, desc=desc, uv=tuple(uv), tint=tint, slot=slot, kind=kind, presets=list(presets),
                         size=tuple(size), group=group, preset=preset)
        return fn
    return deco


# ------------------------------------------------------------------ small math
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return (t * t * (3 - 2 * t)).astype(F32)


def lerp(a, b, t):
    return a + (b - a) * t


def rgb(s, k=1.0):
    """'#rrggbb' -> np array of 3 (sRGB encoded) times k"""
    if isinstance(s, (list, tuple, np.ndarray)): return np.array(s[:3], F32) * k
    s = s.lstrip("#"); return np.array([int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], F32) * k


def mix(c0, c1, t):
    """colors c0, c1 (3,) or HxWx3, t HxW -> HxWx3"""
    t = np.asarray(t, F32)[..., None]
    return np.asarray(c0, F32) * (1 - t) + np.asarray(c1, F32) * t


def gray(l):
    l = np.asarray(l, F32)
    return np.stack([l, l, l], -1)


def hash01(i, seed=0):
    """integer hash (splitmix64 finaliser) -> float in [0,1), vectorised; i any int array"""
    with np.errstate(over="ignore"):
        x = np.asarray(i).astype(np.int64).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15) + np.uint64((seed * 0x632BE59BD9B4E019 + 0x1234567) & 0xFFFFFFFFFFFFFFFF)
        x ^= x >> np.uint64(30); x *= np.uint64(0xBF58476D1CE4E5B9)
        x ^= x >> np.uint64(27); x *= np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return ((x >> np.uint64(40)).astype(np.float64) / 16777216.0).astype(F32)


_grid_cache = {}


def grid(w=N, h=None):
    """xx, yy in [0,1) (float32); y grows downwards like image rows"""
    h = h or w
    k = (w, h)
    if k not in _grid_cache:
        _grid_cache[k] = (np.broadcast_to((np.arange(w, dtype=F32) / w)[None, :], (h, w)).copy(),
                          np.broadcast_to((np.arange(h, dtype=F32) / h)[:, None], (h, w)).copy())
    return _grid_cache[k]


# ------------------------------------------------------------------ noise (all periodic)
def _fade(t): return t * t * t * (t * (t * 6 - 15) + 10)


def pnoise(kx, ky=None, seed=0, w=N, h=None):
    """periodic Perlin gradient noise with kx x ky cells, about -1..1"""
    ky = ky or kx; h = h or w
    r = np.random.default_rng(seed)
    a = r.random((ky, kx)) * (2 * np.pi)
    gx = np.cos(a).astype(F32); gy = np.sin(a).astype(F32)
    x = np.arange(w, dtype=F32) * kx / w; y = np.arange(h, dtype=F32) * ky / h
    xi = np.floor(x).astype(int); yi = np.floor(y).astype(int); fx = x - xi; fy = y - yi
    x1 = (xi + 1) % kx; y1 = (yi + 1) % ky
    def corner(iy, ix, dx, dy):
        return gx[np.ix_(iy, ix)] * dx[None, :] + gy[np.ix_(iy, ix)] * dy[:, None]
    n00 = corner(yi, xi, fx, fy); n10 = corner(yi, x1, fx - 1, fy)
    n01 = corner(y1, xi, fx, fy - 1); n11 = corner(y1, x1, fx - 1, fy - 1)
    u = _fade(fx)[None, :]; v = _fade(fy)[:, None]
    return ((n00 * (1 - u) + n10 * u) * (1 - v) + (n01 * (1 - u) + n11 * u) * v) * 1.4142


def fbm(base, octs=5, seed=0, gain=0.5, w=N, h=None, ky=None, lac=2):
    """periodic fractal noise, roughly 0..1 centred on 0.5.  base = cells across the tile (ky: cells down, default = base)"""
    h = h or w
    tot = 0.0; amp = 1.0; out = 0
    for o in range(octs):
        kx = base * lac ** o
        k2 = (ky or base) * lac ** o
        if kx > w // 2: break
        out = out + amp * pnoise(kx, k2, seed * 131 + o * 17, w, h); tot += amp; amp *= gain
    return np.clip(0.5 + 0.5 * out / tot * 1.5, 0, 1).astype(F32)


def ridge(base, octs=4, seed=0, w=N, h=None, gain=0.5):
    """ridged noise 0..1 (sharp bright creases where the noise crosses zero)"""
    h = h or w; tot = 0.0; amp = 1.0; out = 0
    for o in range(octs):
        k = base * 2 ** o
        if k > w // 2: break
        out = out + amp * (1 - np.abs(pnoise(k, k, seed * 71 + o, w, h))) ** 2; tot += amp; amp *= gain
    return (out / tot).astype(F32)


def worley(kx, seed=0, ky=None, jitter=1.0, w=N, h=None):
    """periodic cellular noise.  Returns dict: f1, f2 (distance to nearest, second nearest feature point, in cell units),
    id (int id of nearest cell), dx, dy (vector pixel -> nearest point in cell units; local coords of the cell are -dx,-dy)."""
    ky = ky or kx; h = h or w
    r = np.random.default_rng(seed)
    jx = (0.5 + (r.random((ky, kx)) - 0.5) * jitter).astype(F32); jy = (0.5 + (r.random((ky, kx)) - 0.5) * jitter).astype(F32)
    gx, gy = grid(w, h)
    px = gx * kx; py = gy * ky
    ci = np.floor(px).astype(int); cj = np.floor(py).astype(int)
    f1 = np.full((h, w), 9.0, F32); f2 = np.full((h, w), 9.0, F32)
    idn = np.zeros((h, w), np.int64); bdx = np.zeros((h, w), F32); bdy = np.zeros((h, w), F32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ii = (ci + ox) % kx; jj = (cj + oy) % ky
            fx = ci + ox + jx[jj, ii]; fy = cj + oy + jy[jj, ii]
            dx = fx - px; dy = fy - py
            d = np.sqrt(dx * dx + dy * dy)
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            f1 = np.where(closer, d, f1)
            idn = np.where(closer, jj * kx + ii, idn)
            bdx = np.where(closer, dx, bdx); bdy = np.where(closer, dy, bdy)
    return dict(f1=f1, f2=f2, id=idn, dx=bdx, dy=bdy)


def gblur(a, sigma):
    """periodic Gaussian blur (FFT), a is HxW or HxWxC; sigma in pixels"""
    if sigma < 0.05: return a
    h, w = a.shape[:2]
    fx = np.fft.rfftfreq(w).astype(F32); fy = np.fft.fftfreq(h).astype(F32)
    k = np.exp(-2 * (np.pi * sigma) ** 2 * (fx[None, :] ** 2 + fy[:, None] ** 2)).astype(F32)
    if a.ndim == 2:
        return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w)).astype(F32)
    return np.stack([gblur(a[..., c], sigma) for c in range(a.shape[2])], -1)


def blur_aniso(a, sx, sy):
    """periodic Gaussian blur with different sigma along x and y"""
    h, w = a.shape[:2]
    fx = np.fft.rfftfreq(w).astype(F32); fy = np.fft.fftfreq(h).astype(F32)
    k = np.exp(-2 * np.pi ** 2 * ((sx * fx[None, :]) ** 2 + (sy * fy[:, None]) ** 2)).astype(F32)
    return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w)).astype(F32)


def warp(a, ox, oy):
    """periodic bilinear lookup of a (HxW or HxWxC) at (x+ox, y+oy); offsets in pixels (arrays)"""
    h, w = a.shape[:2]
    gx = np.arange(w, dtype=F32)[None, :]; gy = np.arange(h, dtype=F32)[:, None]
    sx = (gx + ox) % w; sy = (gy + oy) % h
    x0 = np.floor(sx).astype(int); y0 = np.floor(sy).astype(int)
    fx = (sx - x0).astype(F32); fy = (sy - y0).astype(F32)
    x1 = (x0 + 1) % w; y1 = (y0 + 1) % h
    if a.ndim == 3: fx = fx[..., None]; fy = fy[..., None]
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def dwarp(a, amount, scale=4, seed=0):
    """domain-warp an image with two noise fields (amount in pixels, scale = noise cells per tile)"""
    h, w = a.shape[:2]
    ox = (fbm(scale, 3, seed, w=w, h=h) - 0.5) * 2 * amount; oy = (fbm(scale, 3, seed + 50, w=w, h=h) - 0.5) * 2 * amount
    return warp(a, ox, oy)


def maxfilter(a, r):
    """periodic max filter with a (2r+1) square, separable"""
    o = a
    for ax in (0, 1):
        m = o
        for s in range(1, r + 1): m = np.maximum(m, np.maximum(np.roll(o, s, ax), np.roll(o, -s, ax)))
        o = m
    return o


# ------------------------------------------------------------------ surface helpers
def normal(h, s=6.0, wrap=True):
    """OpenGL tangent-space normal map from a height field (0..1 ish).  s = slope per unit height per pixel."""
    if wrap:
        dxm = np.roll(h, -1, 1) - np.roll(h, 1, 1); dym = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    else:
        p = np.pad(h, 1, mode="edge"); dxm = p[1:-1, 2:] - p[1:-1, :-2]; dym = p[2:, 1:-1] - p[:-2, 1:-1]
    nx = -dxm * 0.5 * s; ny = dym * 0.5 * s     # image rows go down: +y (green) is up in the image
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx * inv, ny * inv, nz * inv], -1) * 0.5 + 0.5


def masks(h, r_small=5, r_big=40):
    """standard wear / dirt masks from a height field: cav (low places, 0..1), edge (raised edges, 0..1)"""
    ref = gblur(h, r_big); ref2 = gblur(h, r_small)
    cav = np.clip((ref - h) * 3.0, 0, 1); edge = np.clip((h - ref2) * 5.0, 0, 1)
    return cav.astype(F32), edge.astype(F32)


def finish(name, h, col, rough, metal=0.0, ao=None, alpha=None, nstr=6.0, size=None, wrap=True, ao_k=0.8, nrm=None):
    """Writes <name>_col/_nrm/_orm.png into OUT.  h: height HxW (or None when nrm is given).  col: HxWx3 sRGB.
    rough/metal: scalar or HxW.  ao: HxW or None (derived from cavities).  alpha: HxW or None (adds the col alpha channel)."""
    if nrm is None:
        nrm = normal(h, nstr, wrap)
    hh, ww = col.shape[:2]
    if ao is None:
        cav, _ = masks(h)
        ao = 1 - cav * ao_k
    rough = np.broadcast_to(np.asarray(rough, F32), (hh, ww)); metal = np.broadcast_to(np.asarray(metal, F32), (hh, ww))
    orm = np.stack([np.broadcast_to(ao, (hh, ww)), rough, metal], -1)
    save_png(name + "_col", col, alpha); save_png(name + "_nrm", nrm); save_png(name + "_orm", orm)


def save_png(stem, rgbf, alpha=None, folder=None):
    base = OUT if folder is None else folder
    path = os.path.join(base, stem + ".png"); os.makedirs(os.path.dirname(path), exist_ok=True)
    s0 = stem.split("/")[-1]
    for r in RESERVED:
        assert not (s0 == r or s0.startswith(r + "_col") or s0.startswith(r + "_nrm") or s0.startswith(r + "_orm")), "refusing to write reserved " + s0
    a = np.clip(np.asarray(rgbf, F32), 0, 1)
    if alpha is not None:
        a = np.concatenate([a, np.clip(np.asarray(alpha, F32), 0, 1)[..., None]], -1)
    im = Image.fromarray((a * 255 + 0.5).astype(np.uint8))
    im.save(path, optimize=True)
    return path


def load_png(stem, folder=None):
    p = os.path.join(OUT if folder is None else folder, stem + ".png")
    return np.asarray(Image.open(p), F32) / 255.0


# ------------------------------------------------------------------ cell drawing with PIL
class Cv:
    """Mask canvas.  Coordinates are fractions of the canvas (x right, y DOWN).  Sizes (radius, width) are fractions of the canvas width.
    wrap=True also draws the 8 neighbours so shapes cross the border and the result tiles.  mirror=True also draws the horizontal mirror image
    about x = 0.5 (symmetric motifs).  Values are 0..255 grey levels; later drawing overwrites (use v=0 to carve)."""

    def __init__(self, w=512, h=None, ss=2, wrap=False, mirror=False):
        self.w = w; self.h = h or w; self.ss = ss; self.wrap = wrap; self.mirror = mirror
        self.W = w * ss; self.H = self.h * ss
        self.im = Image.new("L", (self.W, self.H), 0); self.d = ImageDraw.Draw(self.im)

    def _variants(self, pts):
        base = [list(pts)]
        if self.mirror: base.append([(1 - x, y) for x, y in pts])
        out = []
        offs = [(ox, oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1)] if self.wrap else [(0, 0)]
        for b in base:
            for ox, oy in offs:
                out.append([((x + ox) * self.W, (y + oy) * self.H) for x, y in b])
        return out

    def px(self, v): return v * self.W      # size fraction -> supersampled pixels

    def poly(self, pts, v=255):
        for p in self._variants(pts): self.d.polygon(p, fill=int(v))
        return self

    def ellipse(self, cx, cy, rx, ry=None, v=255):
        ry = rx if ry is None else ry
        for c in self._variants([(cx, cy)]):
            x, y = c[0]
            self.d.ellipse([x - rx * self.W, y - ry * self.W, x + rx * self.W, y + ry * self.W], fill=int(v))
        return self

    def ring(self, cx, cy, r, wd, v=255):
        self.ellipse(cx, cy, r + wd / 2, None, v); self.ellipse(cx, cy, r - wd / 2, None, 0 if v else 255); return self

    def line(self, pts, wd, v=255, round_=True):
        for p in self._variants(pts):
            self.d.line(p, fill=int(v), width=max(1, int(round(wd * self.W))), joint="curve")
            if round_:
                r = wd * self.W / 2
                for x, y in (p[0], p[-1]): self.d.ellipse([x - r, y - r, x + r, y + r], fill=int(v))
        return self

    def curve(self, pts, w0, w1=None, v=255, closed=False, n=0, power=1.0):
        """Catmull-Rom curve through pts with width tapering w0 -> w1 (fractions of the width); w may be a callable t -> width"""
        P = [np.array(p, float) for p in pts]
        if closed: P = [P[-1]] + P + [P[0], P[1]]
        else: P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
        seg = len(P) - 3
        L = sum(np.linalg.norm(P[i + 2] - P[i + 1]) for i in range(seg))
        n = n or max(8, int(L * self.W / 1.2))
        samples = []
        for i in range(seg):
            p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
            m = max(2, n // seg)
            for t in np.linspace(0, 1, m, endpoint=(i == seg - 1)):
                samples.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
        ns = len(samples)
        for k, s in enumerate(samples):
            t = k / max(1, ns - 1)
            wd = w0(t) if callable(w0) else (w0 + ((w1 if w1 is not None else w0) - w0) * t ** power)
            for p in self._variants([tuple(s)]):
                x, y = p[0]; r = max(0.5, wd * self.W / 2)
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=int(v))
        return self

    def spiral(self, cx, cy, r0, r1, turns, wd0, wd1=None, a0=0.0, v=255, cw=1):
        pts = []
        for t in np.linspace(0, 1, int(40 * turns) + 2):
            r = r0 + (r1 - r0) * t; a = a0 + cw * t * turns * 2 * np.pi
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
        return self.curve(pts, wd0, wd1 if wd1 is not None else wd0, v)

    def array(self, w=None, h=None):
        """float32 0..1 at (w, h) (default the canvas size), box-filtered from the supersampled drawing"""
        im = self.im.resize((w or self.w, h or self.h), Image.BOX)
        return np.asarray(im, F32) / 255.0


def tile_cell(cell, nx, ny=None, drop=0.0, dropx=0.0):
    """Repeats a cell array nx x ny times.  drop = fraction of the cell height that odd columns shift down (half drop = 0.5),
    dropx = same for odd rows along x.  Result size = cell size * counts."""
    ny = ny or nx
    ch, cw = cell.shape[:2]
    cols = []
    for i in range(nx):
        c = np.roll(cell, int(round(ch * drop)) * (i % 2), 0) if drop else cell
        cols.append(np.concatenate([c] * ny, 0))
    out = np.concatenate(cols, 1)
    if dropx:
        rows = []
        for j in range(ny):
            r = out[j * ch:(j + 1) * ch]
            rows.append(np.roll(r, int(round(cw * dropx)) * (j % 2), 1))
        out = np.concatenate(rows, 0)
    return out


# ------------------------------------------------------------------ weaves
def weave(tx, ty=None, kind="plain", seed=0, w=N, h=None, slub=0.35, round_=0.8):
    """Woven thread structure.  tx, ty = warp (vertical) and weft (horizontal) threads per tile.
    Returns dict: h (height 0..1), warp (1 where a warp thread is on top), tv (per-thread brightness 0..1), cav (gaps between threads, 0..1).
    kind: plain, twill (2/2 diagonal), satin (5 harness, warp face), basket, rib."""
    ty = ty or tx; h = h or w
    gx, gy = grid(w, h)
    px = gx * tx; py = gy * ty
    i = np.floor(px).astype(int); j = np.floor(py).astype(int)
    fx = px - i; fy = py - j
    if kind == "plain": over = (i + j) % 2 == 0
    elif kind == "twill": over = ((i - j) % 4) < 2
    elif kind == "satin": over = ((i - 2 * j) % 5) != 0
    elif kind == "basket": over = ((i // 2 + j // 2) % 2) == 0
    elif kind == "rib": over = (i % 2 == 0) | (j % 4 != 0)
    else: raise ValueError(kind)
    prof_w = np.sqrt(np.clip(1 - (2 * fx - 1) ** 2, 0, 1)) ** round_           # warp thread cross-section (across x)
    prof_f = np.sqrt(np.clip(1 - (2 * fy - 1) ** 2, 0, 1)) ** round_           # weft thread cross-section (across y)
    hw = np.where(over, 0.62 + 0.38 * prof_w, 0.15 + 0.30 * prof_w * (0.5 + 0.5 * np.sin(np.pi * fy)))
    hf = np.where(~over, 0.62 + 0.38 * prof_f, 0.15 + 0.30 * prof_f * (0.5 + 0.5 * np.sin(np.pi * fx)))
    hh = np.where(over, hw, hf)
    # per-thread variation: warp thread i, weft thread j; slubs vary along the thread
    r = np.random.default_rng(seed)
    tvw = r.random(tx + 1).astype(F32); tvf = r.random(ty + 1).astype(F32)
    slw = fbm(max(2, tx // 16), 2, seed + 3, w=w, h=h, ky=max(2, ty // 64) * 0 + 6)
    slf = fbm(6, 2, seed + 4, w=w, h=h, ky=max(2, ty // 16))
    tv = np.where(over, tvw[i % tx] * (1 - slub) + slub * slw, tvf[j % ty] * (1 - slub) + slub * slf).astype(F32)
    cav = np.clip(1 - np.where(over, prof_w, prof_f) * 1.2, 0, 1) * 0.8 + (~over) * 0.2
    return dict(h=hh.astype(F32), warp=over.astype(F32), tv=tv, cav=cav.astype(F32), fx=fx, fy=fy)


# ------------------------------------------------------------------ checks and previews
def seam_ratio(a):
    """seam difference / 99.5th percentile of the other column (row) differences, for an HxW or HxWxC image.
    ~1 or below = the seam is like any other place, > 1.3 = suspicious (a periodic image gives <= 1)"""
    a = np.asarray(a, F32)
    if a.ndim == 3: a = a[..., :3].mean(-1)
    out = []
    for ax in (0, 1):
        d = np.abs(np.roll(a, -1, ax) - a).mean(1 - ax)          # d[k] = mean |col k+1 - col k| (cyclic); d[-1] is the seam
        out.append(d[-1] / (np.percentile(d[:-1], 99.5) + 1e-6))
    return max(out)


def verify(name, alpha_used=False):
    """reads the written files back and returns a dict of seam ratios, size and flags"""
    res = {}
    for k in ("col", "nrm", "orm"):
        p = os.path.join(OUT, f"{name}_{k}.png")
        if not os.path.exists(p): res[k] = None; continue
        a = np.asarray(Image.open(p), F32) / 255.0
        res[k] = round(float(seam_ratio(a)), 2); res[k + "_size"] = a.shape[1::-1] if a.ndim == 2 else a.shape[1::-1][:2]
        res[k + "_bytes"] = os.path.getsize(p)
    return res


def lit(col, nrm, orm, light=(-0.55, 0.45, 0.70), alpha=None):
    """quick CPU lighting for contact sheets: returns uint8 RGB.  light = direction towards the light in tangent space (x right, y up in image)"""
    L = np.array(light, F32); L /= np.linalg.norm(L)
    n = nrm * 2 - 1; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    ao = orm[..., 0]; ro = orm[..., 1]; me = orm[..., 2]
    lin = col ** 2.2
    nl = np.clip((n * L).sum(-1), 0, 1)
    Hv = L + np.array([0, 0, 1.0], F32); Hv /= np.linalg.norm(Hv)
    nh = np.clip((n * Hv).sum(-1), 0, 1)
    pw = 2.0 / np.maximum(ro ** 2, 0.02) - 2
    spec = nh ** pw * (pw + 2) / 8 * (0.04 + 0.96 * me) * 0.35
    spec = np.minimum(spec, 4) * (1 - ro * 0.5)
    amb = 0.22 * (0.5 + 0.5 * n[..., 2])
    c = lin * (1 - me[..., None] * 0.9) * (nl[..., None] * 0.95 + amb[..., None]) * ao[..., None] ** 1.5
    c = c + (spec[..., None] * (lin * me[..., None] + (1 - me[..., None]) * 0.5)) * ao[..., None]
    c = np.clip(c, 0, 1) ** (1 / 2.2)
    if alpha is not None:
        ii = np.indices(alpha.shape); bg = (((ii[0] // 32 + ii[1] // 32) % 2) * 0.1 + 0.25)[..., None]
        c = c * alpha[..., None] + bg * (1 - alpha[..., None])
    return (c * 255).astype(np.uint8)


def quick_sheet(names, path, cols=4, cell=300, tile2=True):
    """lit 2x2-tiled previews of generated sets in one jpg (fast numpy version for iterating; the Blender sheets are the final ones)"""
    from PIL import ImageFont
    try: font = ImageFont.load_default(size=14)
    except Exception: font = ImageFont.load_default()
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 20)), (30, 30, 30)); d = ImageDraw.Draw(sheet)
    for k, nm in enumerate(names):
        try:
            col = load_png(nm + "_col"); nrm = load_png(nm + "_nrm"); orm = load_png(nm + "_orm")
        except Exception as e:
            d.text(((k % cols) * cell + 4, (k // cols) * (cell + 20) + 4), nm + " MISSING", fill=(255, 80, 80), font=font); continue
        e = REG.get(nm, {}); cutout = e.get('preset', {}).get('cut', 0) > 0 or e.get('kind') == 'atlas'
        al = col[..., 3] if (col.shape[-1] == 4 and cutout) else None
        if tile2:
            col = np.tile(col, (2, 2, 1)); nrm = np.tile(nrm, (2, 2, 1)); orm = np.tile(orm, (2, 2, 1))
            if al is not None: al = np.tile(al, (2, 2))
        img = lit(col[..., :3], nrm[..., :3], orm[..., :3], alpha=al if (al is not None) else None)
        im = Image.fromarray(img).resize((cell, cell), Image.LANCZOS)
        x = (k % cols) * cell; y = (k // cols) * (cell + 20)
        sheet.paste(im, (x, y + 20)); d.text((x + 4, y + 2), nm, fill=(255, 255, 255), font=font)
    sheet.save(path, quality=90)
    return path


# ------------------------------------------------------------------ ordering (preview sheets and TEXTURES.md share it)
GROUP_ORDER = ["armor", "cloth", "fur", "art"]


def ordered_names(kinds=("set", "atlas")):
    """registered names in sheet order: by group (GROUP_ORDER), then registration order"""
    out = []
    for g in GROUP_ORDER + sorted({e["group"] for e in REG.values()} - set(GROUP_ORDER)):
        out += [n for n, e in REG.items() if e["group"] == g and e["kind"] in kinds]
    return out


# ------------------------------------------------------------------ running
def run(names=None, group=None, quiet=False):
    """runs registered generators; returns list of (name, seconds, verify dict)"""
    res = []
    todo = [REG[n] for n in (names or REG) if (group is None or REG[n]["group"] == group)]
    for e in todo:
        t0 = time.time()
        e["fn"](e["name"])
        dt = time.time() - t0
        v = verify(e["name"]) if e["kind"] in ("set", "atlas") else {}
        res.append((e["name"], dt, v))
        if not quiet: print(f"{e['name']:<22} {dt:5.1f}s  seam col/nrm/orm {v.get('col')}/{v.get('nrm')}/{v.get('orm')}  {sum(v.get(k + '_bytes', 0) for k in ('col', 'nrm', 'orm')) // 1024} KB", flush=True)
    return res

#!/usr/bin/env python3
"""bake_fx.py: textures of the weather / water / banner kit (owner: weather). Original work, no third-party content.

  python3 -I tools/world/bake_fx.py [--out next/game/assets/world/tex] [--preview /tmp/fx_preview]

Writes into the tex folder:
  fx_water_nor_gl.png   256x256 tileable water normal map (OpenGL green up; RG carry the slope, B = sqrt(1 - x^2 - y^2)).
                        The name contains "nor_gl", so tools/world/make_import.py marks it as a normal map.
  fx_mark_ally.png      256x256 white emblem (alpha mask) for the flag of the player side.
Then run:  python3 -I tools/world/make_import.py next/game/assets/world/tex --match 'fx_*.png'
The game code makes the same maps itself (FastNoiseLite) when a file is missing.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw


def periodic_height(n, seed, slope, kmin, kmax, ridged):
    """Periodic height field from random phases with a power law spectrum (so it tiles exactly)."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.rfftfreq(n)[None, :] * n
    k = np.sqrt(fx * fx + fy * fy)
    amp = np.where((k >= kmin) & (k <= kmax), np.maximum(k, 1e-6) ** (-slope), 0.0)
    ph = rng.uniform(0, 2 * np.pi, size=amp.shape)
    spec = amp * np.exp(1j * ph) * rng.rayleigh(1.0, size=amp.shape)
    h = np.fft.irfft2(spec, s=(n, n))
    h = (h - h.mean()) / (h.std() + 1e-9)
    if ridged:
        h = 1.0 - np.abs(h)          # sharp crests, round troughs (wave look)
        h = (h - h.mean()) / (h.std() + 1e-9)
    return h


def water_normal(n=256):
    # three bands: long swell, ripples, fine chop; crests are sharpened in the middle band
    h = 1.00 * periodic_height(n, 11, 1.7, 1, 5, False)
    h += 0.55 * periodic_height(n, 23, 1.5, 3, 11, True)
    h += 0.10 * periodic_height(n, 37, 1.2, 9, 26, False)
    # central differences with wrap-around: the map stays tileable
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    s = 1.1                                   # slope gain; the shader scales it again with `normal_strength`
    nx, ny, nz = -gx * s, gy * s, np.ones_like(h)      # +y = up in the image = OpenGL convention flips gy
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), h


def ally_mark(n=256):
    """White emblem on transparent ground: ring, four spear points, centre lozenge (no text, readable from far)."""
    ss = 4
    N = n * ss
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    c = N / 2.0

    def circle(r, fill):
        d.ellipse([c - r, c - r, c + r, c + r], fill=fill)

    circle(N * 0.46, 255)
    circle(N * 0.395, 0)
    # four spear points between ring and centre
    import math
    for i in range(4):
        a = i * math.pi / 2.0
        ux, uy = math.cos(a), math.sin(a)
        px, py = -uy, ux
        tip = (c + ux * N * 0.35, c + uy * N * 0.35)
        base_c = (c + ux * N * 0.13, c + uy * N * 0.13)
        w = N * 0.055
        d.polygon([tip, (base_c[0] + px * w, base_c[1] + py * w), (base_c[0] - px * w, base_c[1] - py * w)], fill=255)
    # centre lozenge with a hole
    r = N * 0.11
    d.polygon([(c, c - r), (c + r, c), (c, c + r), (c - r, c)], fill=255)
    r2 = N * 0.045
    d.polygon([(c, c - r2), (c + r2, c), (c, c + r2), (c - r2, c)], fill=0)
    im = im.resize((n, n), Image.LANCZOS)
    a = np.array(im, dtype=np.uint8)
    rgba = np.zeros((n, n, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = a
    return rgba


def shade_preview(h, n):
    """Quick sun-lit preview of the height field (what the water would look like from above)."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx, ny, nz = -gx * 1.1, -gy * 1.1, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    L = np.array([0.45, 0.45, 0.77])
    L = L / np.linalg.norm(L)
    diff = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    # specular streaks: half vector towards a low camera
    V = np.array([0.0, -0.55, 0.83])
    Hh = L + V
    Hh = Hh / np.linalg.norm(Hh)
    spec = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1) ** 160
    base = np.array([0.05, 0.14, 0.18])
    img = base[None, None, :] * (0.4 + 0.8 * diff[..., None]) + spec[..., None] * np.array([1.0, 0.9, 0.7]) * 0.9
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    tile = (img * 255).astype(np.uint8)
    return np.tile(tile, (2, 2, 1))


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, "..", ".."))
    ap.add_argument("--out", default=os.path.join(root, "next", "game", "assets", "world", "tex"))
    ap.add_argument("--preview", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    nrm, h = water_normal(256)
    Image.fromarray(nrm, "RGB").save(os.path.join(a.out, "fx_water_nor_gl.png"), optimize=True)
    Image.fromarray(ally_mark(256), "RGBA").save(os.path.join(a.out, "fx_mark_ally.png"), optimize=True)
    print("wrote fx_water_nor_gl.png fx_mark_ally.png to", a.out)
    # tileability check: seam difference must be about the same as the difference of two neighbouring columns
    seam = float(np.abs(nrm[:, 0].astype(int) - nrm[:, -1].astype(int)).mean())
    inner = float(np.abs(nrm[:, 100].astype(int) - nrm[:, 101].astype(int)).mean())
    print("seam diff %.2f, neighbour diff %.2f (similar = tileable)" % (seam, inner))
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        Image.fromarray(shade_preview(h, 256), "RGB").save(os.path.join(a.preview, "water_lit_2x2.png"))
        bg = np.full((256, 256, 3), 40, np.uint8)
        m = ally_mark(256)
        al = m[..., 3:4].astype(float) / 255
        Image.fromarray((bg * (1 - al) + m[..., :3] * al).astype(np.uint8), "RGB").save(os.path.join(a.preview, "ally_mark.png"))
        Image.fromarray(np.tile(nrm, (2, 2, 1)), "RGB").save(os.path.join(a.preview, "water_normal_2x2.png"))


if __name__ == "__main__":
    main()

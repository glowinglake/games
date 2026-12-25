"""Draws the alpha cut-out card textures of the flora kit with PIL (original work, no third-party content).

  python3 -I tools/world/bake_cards.py [out_dir] [--only NAME ...] [--sheet sheet.png] [--force]

  out_dir  default next/game/assets/world/tex
  NAME     card file name without .png (card_grass, card_leaf_broad ...). Default: all.
  --sheet  also writes a contact sheet (cards over a blue-grey backdrop, leaf cards tinted) for looking at them.
  --force  overwrite existing .png files (card_grass.png and card_tall.png are only rewritten with --force).

Grass cards are 2:1 (1.0 m x 0.5 m before scaling, RGB = colour, A = cut-out). Leaf, needle, bamboo and willow cards store LUMINANCE in
R=G=B (the tree shader mixes tint_dark and tint_light by it, so one card makes green, red, orange and gold crowns). Crop cards are three
square tiles side by side (wheat, rice, millet). Missing .import files are written in the format of tools/world/make_import.py with
mipmaps/preserve_alpha_test_coverage=true (alpha cut-out cards must keep their coverage in the mip chain).
Every card is deterministic (numpy default_rng with a fixed seed per card).
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
SS = 4


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ---------------------------------------------------------------------------------------------------- grass cards (look approved)
def draw_grass(name, seed, blades, hmin, hmax, wmin, wmax, lean, green_frac, palette, seeds=0, W=1024, Hh=512, green_set=None):
    rng = np.random.default_rng(seed)
    w, h = W * SS, Hh * SS
    rgb = Image.new("RGB", (w, h), (70, 60, 28))
    al = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(rgb)
    da = ImageDraw.Draw(al)
    order = sorted(range(blades), key=lambda i: rng.random())
    gset = green_set or ((26, 30, 12), (60, 78, 26), (112, 124, 46))
    for b in order:
        x0 = w * (0.5 + rng.normal(0, 0.24))
        x0 = min(max(x0, w * 0.04), w * 0.96)
        bh = h * rng.uniform(hmin, hmax)
        dx = w * rng.uniform(-lean, lean) * (bh / h)
        bw = SS * rng.uniform(wmin, wmax)
        kind = rng.random()
        if kind < green_frac:
            c0, c1, c2 = gset
        else:
            p = palette[int(rng.integers(len(palette)))]
            c0, c1, c2 = p
        tint = rng.uniform(0.82, 1.18)
        n = 10
        pts = []
        for i in range(n + 1):
            t = i / n
            x = x0 + dx * t * t + math.sin(t * 3 + b) * bw * 0.4
            y = h - bh * t
            pts.append((x, y, bw * 0.5 * (1 - t ** 0.9)))
        for i in range(n):
            (xa, ya, wa), (xb, yb, wb) = pts[i], pts[i + 1]
            t = (i + 0.5) / n
            col = lerp(c0, c1, min(t * 2, 1)) if t < 0.5 else lerp(c1, c2, (t - 0.5) * 2)
            col = tuple(int(min(255, v * tint)) for v in col)
            poly = [(xa - wa, ya), (xb - wb, yb), (xb + wb, yb), (xa + wa, ya)]
            dr.polygon(poly, fill=col)
            da.polygon(poly, fill=255)
    for s in range(seeds):
        x0 = w * rng.uniform(0.15, 0.85)
        bh = h * rng.uniform(0.7, 0.95)
        dx = w * rng.uniform(-lean, lean) * 0.6
        for i in range(7):
            x = x0 + dx
            y = h - bh - i * SS * 5
            r = SS * (3.2 - i * 0.28)
            dr.ellipse([x - r, y - SS * 3, x + r, y + SS * 3], fill=(150, 120, 60))
            da.ellipse([x - r, y - SS * 3, x + r, y + SS * 3], fill=255)
    rgb = rgb.resize((W, Hh), Image.LANCZOS)
    al = al.resize((W, Hh), Image.LANCZOS)
    return Image.merge("RGBA", (*rgb.split(), al))


STRAW = [((30, 24, 12), (110, 88, 40), (198, 168, 92)), ((28, 24, 12), (96, 78, 36), (170, 140, 74)),
         ((34, 28, 16), (120, 100, 50), (214, 190, 120)), ((30, 22, 12), (82, 62, 30), (140, 108, 56))]
GREEN = [((22, 34, 10), (58, 94, 26), (128, 160, 58)), ((26, 38, 12), (70, 104, 30), (146, 170, 66)),
         ((20, 30, 10), (50, 82, 24), (104, 140, 50)), ((30, 40, 12), (84, 110, 32), (170, 182, 78))]
GOLD = [((56, 42, 16), (150, 118, 52), (232, 198, 116)), ((50, 38, 16), (136, 106, 46), (214, 180, 100)),
        ((62, 46, 20), (166, 132, 62), (242, 212, 132)), ((46, 34, 14), (120, 92, 40), (196, 162, 88))]
DEADSNOW = [((46, 42, 34), (116, 104, 82), (196, 186, 160)), ((40, 36, 30), (98, 88, 70), (170, 160, 136)),
            ((52, 48, 40), (130, 120, 98), (214, 206, 180)), ((44, 38, 32), (88, 78, 62), (150, 138, 112))]


def grass_cards():
    out = {}
    out["card_grass"] = draw_grass("card_grass", 3, 90, 0.35, 0.95, 5, 9, 0.10, 0.18, STRAW)
    out["card_tall"] = draw_grass("card_tall", 4, 55, 0.55, 1.0, 4, 7, 0.14, 0.08, STRAW, seeds=0)
    out["card_grass_green"] = draw_grass("g", 13, 110, 0.35, 0.95, 5, 9, 0.10, 0.0, GREEN)
    out["card_tall_green"] = draw_grass("g", 14, 60, 0.55, 1.0, 4, 7, 0.14, 0.0, GREEN)
    out["card_grass_gold"] = draw_grass("g", 23, 90, 0.35, 0.95, 5, 9, 0.10, 0.03, GOLD)
    out["card_tall_gold"] = draw_grass("g", 24, 55, 0.55, 1.0, 4, 7, 0.14, 0.02, GOLD)
    out["card_grass_snow"] = draw_grass("g", 33, 46, 0.25, 0.8, 4, 7, 0.16, 0.0, DEADSNOW)
    out["card_tall_snow"] = draw_grass("g", 34, 30, 0.45, 0.95, 3, 6, 0.20, 0.0, DEADSNOW)
    return out


# ---------------------------------------------------------------------------------------------------- luminance cards
class Canvas:
    """Supersampled luminance + alpha canvas. lum in 0..255, alpha painted as 255."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.L = Image.new("L", (w * SS, h * SS), 0)
        self.A = Image.new("L", (w * SS, h * SS), 0)
        self.dl = ImageDraw.Draw(self.L)
        self.da = ImageDraw.Draw(self.A)

    def poly(self, pts, lum):
        pts = [(x * SS, y * SS) for x, y in pts]
        self.dl.polygon(pts, fill=int(max(0, min(255, lum))))
        self.da.polygon(pts, fill=255)

    def line(self, pts, lum, width):
        pts = [(x * SS, y * SS) for x, y in pts]
        self.dl.line(pts, fill=int(max(0, min(255, lum))), width=max(1, int(round(width * SS))), joint="curve")
        self.da.line(pts, fill=255, width=max(1, int(round(width * SS))), joint="curve")

    def ellipse(self, cx, cy, rx, ry, lum):
        box = [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS]
        self.dl.ellipse(box, fill=int(lum))
        self.da.ellipse(box, fill=255)

    def image(self, dark_edge=True):
        L = self.L.resize((self.w, self.h), Image.LANCZOS)
        A = self.A.resize((self.w, self.h), Image.LANCZOS)
        # bleed the colour under transparent texels so that filtering never darkens the edge
        la = np.array(L).astype(np.float32)
        aa = np.array(A).astype(np.float32) / 255.0
        la = np.where(aa > 0.02, la, 0.0)
        bl = Image.fromarray(la.astype(np.uint8))
        for _ in range(3):
            bl = bl.filter(ImageFilter.MaxFilter(5))
        bla = np.array(bl).astype(np.float32)
        lum = np.where(aa > 0.5, la, np.maximum(la, bla))
        lum = np.clip(lum, 0, 255).astype(np.uint8)
        return Image.merge("RGBA", (Image.fromarray(lum),) * 3 + (A,))


def leaf_pts(cx, cy, ang, length, width, bend=0.0, n=12):
    """Lens shaped leaf from the base (cx, cy) along angle ang (0 = +x, y down is positive)."""
    ca, sa = math.cos(ang), math.sin(ang)
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        hw = 0.5 * width * (math.sin(math.pi * min(1.0, t ** 0.8)) ** 0.85)
        along = length * t
        off = bend * length * t * t
        px, py = along, off
        nx, ny = -sa, ca
        bx = cx + ca * px + nx * off
        by = cy + sa * px + ny * off
        left.append((bx + nx * hw, by + ny * hw))
        right.append((bx - nx * hw, by - ny * hw))
    return left + right[::-1]


def maple_pts(cx, cy, ang, size):
    """Palmate five-lobed leaf, stem at (cx, cy), tip along ang."""
    pts = []
    lobes = [(0.0, 1.0, 0.30), (-0.85, 0.82, 0.26), (0.85, 0.82, 0.26), (-1.75, 0.5, 0.30), (1.75, 0.5, 0.30)]
    n = 90
    for i in range(n):
        th = -math.pi + 2 * math.pi * i / n
        r = 0.30
        for (c, a, w) in lobes:
            d = (th - c + math.pi) % (2 * math.pi) - math.pi
            r = max(r, a * math.exp(-(d / w) ** 2) * (0.82 + 0.18 * math.cos(16 * d)))
        if abs(abs(th) - math.pi) < 0.28:     # notch at the stem
            r *= 0.35 + 0.65 * abs(abs(th) - math.pi) / 0.28
        x, y = math.cos(th) * r * size * 0.5, math.sin(th) * r * size * 0.5
        # the lobe list uses th = 0 as the tip direction; rotate by ang
        ca, sa = math.cos(ang), math.sin(ang)
        pts.append((cx + ca * (x + size * 0.5) - sa * y, cy + sa * (x + size * 0.5) + ca * y))
    return pts


def card_leaf_broad(seed=101, S=512):
    rng = np.random.default_rng(seed)
    cv = Canvas(S, S)
    c = S / 2
    # twigs
    for _ in range(7):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.18, 0.4) * S
        cv.line([(c, c), (c + math.cos(a) * r * 0.5 + rng.normal(0, 6), c + math.sin(a) * r * 0.5 + rng.normal(0, 6)),
                 (c + math.cos(a) * r, c + math.sin(a) * r)], 70, 3.0)
    n = 165
    for k in range(n):
        rr = (rng.random() ** 0.62) * 0.41 * S
        a = rng.uniform(0, 2 * math.pi)
        x, y = c + math.cos(a) * rr, c + math.sin(a) * rr * 0.95
        ang = a + rng.normal(0, 0.9)
        ln = rng.uniform(52, 88) * (1.0 - 0.25 * rr / (0.41 * S))
        wd = ln * rng.uniform(0.38, 0.52)
        lum = rng.uniform(100, 175) + 80 * (1 - rr / (0.41 * S)) * rng.random() * 0.2 + 55 * max(0.0, -math.sin(a))
        pts = leaf_pts(x, y, ang, ln, wd, bend=rng.uniform(-0.12, 0.12))
        cv.poly(pts, lum * 0.82)
        inner = leaf_pts(x + math.cos(ang) * ln * 0.06, y + math.sin(ang) * ln * 0.06, ang, ln * 0.88, wd * 0.62, bend=0.0)
        cv.poly(inner, min(255, lum * 1.08))
        cv.line([(x, y), (x + math.cos(ang) * ln * 0.9, y + math.sin(ang) * ln * 0.9)], lum * 0.62, 1.2)
    return cv.image()


def card_leaf_maple(seed=102, S=512):
    rng = np.random.default_rng(seed)
    cv = Canvas(S, S)
    c = S / 2
    for _ in range(6):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.2, 0.4) * S
        cv.line([(c, c), (c + math.cos(a) * r * 0.5 + rng.normal(0, 5), c + math.sin(a) * r * 0.5 + rng.normal(0, 5)),
                 (c + math.cos(a) * r, c + math.sin(a) * r)], 66, 3.4)
    n = 96
    for k in range(n):
        rr = (rng.random() ** 0.6) * 0.36 * S
        a = rng.uniform(0, 2 * math.pi)
        x, y = c + math.cos(a) * rr, c + math.sin(a) * rr * 0.95
        ang = a + rng.normal(0, 1.3)
        size = rng.uniform(78, 108) * (1.0 - 0.2 * rr / (0.36 * S))
        lum = rng.uniform(110, 190) + 50 * max(0.0, -math.sin(a))
        pts = maple_pts(x, y, ang, size)
        cv.poly(pts, lum * 0.82)
        pts2 = maple_pts(x + math.cos(ang) * size * 0.06, y + math.sin(ang) * size * 0.06, ang, size * 0.8)
        cv.poly(pts2, min(255, lum * 1.1))
        cv.line([(x - math.cos(ang) * size * 0.1, y - math.sin(ang) * size * 0.1), (x + math.cos(ang) * size * 0.55, y + math.sin(ang) * size * 0.55)], lum * 0.62, 1.4)
    return cv.image()


def card_needles(seed=103, S=512):
    """Needle spray, base at the bottom centre, tip at the top: feather shaped, dense in the middle."""
    rng = np.random.default_rng(seed)
    cv = Canvas(S, S)
    cx = S / 2
    y0, y1 = S * 0.985, S * 0.04

    def twig(t):
        return (cx + math.sin(t * 2.6) * S * 0.012, y0 + (y1 - y0) * t)

    cv.line([twig(i / 24) for i in range(25)], 72, 4.0)
    side = 0
    t = 0.06
    while t < 0.97:
        px, py = twig(t)
        for sg in (-1.0, 1.0):
            reach = S * 0.46 * math.sin(math.pi * min(1.0, 0.18 + 0.82 * (1 - t) ** 0.9 * 1.05)) ** 0.8 * rng.uniform(0.78, 1.05)
            reach *= min(1.0, t * 5.0 + 0.25)
            a = math.radians(rng.uniform(52, 72)) if t < 0.5 else math.radians(rng.uniform(40, 58))
            dxs, dys = sg * math.sin(a), -math.cos(a)
            tx, ty = px + dxs * reach, py + dys * reach * 0.62 + reach * 0.16
            cv.line([(px, py), ((px + tx) / 2, (py + ty) / 2 + reach * 0.05), (tx, ty)], 74, 3.0)
            m = max(5, int(reach / 11))
            for k in range(m):
                u = (k + 0.5) / m
                bx, by = px + (tx - px) * u, py + (ty - py) * u + reach * 0.05 * math.sin(u * math.pi)
                for sgn2 in (-1.0, 1.0):
                    na = math.atan2(dys, dxs) + sgn2 * math.radians(rng.uniform(34, 62)) - sgn2 * 0.0
                    nl = rng.uniform(26, 44) * (0.55 + 0.45 * math.sin(math.pi * min(1.0, u * 0.9 + 0.1)))
                    lum = rng.uniform(120, 215)
                    cv.line([(bx, by), (bx + math.cos(na) * nl, by + math.sin(na) * nl)], lum, 3.4)
                # needle pointing straight on
                nl = rng.uniform(24, 38)
                cv.line([(bx, by), (bx + dxs * nl, by + dys * nl * 0.7)], rng.uniform(130, 220), 3.2)
        t += rng.uniform(0.035, 0.05)
    # tip needles
    for k in range(9):
        a = math.radians(-90 + rng.uniform(-35, 35))
        nl = rng.uniform(30, 55)
        px, py = twig(0.97)
        cv.line([(px, py), (px + math.cos(a) * nl, py + math.sin(a) * nl)], rng.uniform(130, 220), 2.2)
    return cv.image()


def card_bamboo(seed=104, S=512):
    """Bamboo leaf plume: groups of slender leaves hang from small twigs that fan out from the bottom centre."""
    rng = np.random.default_rng(seed)
    cv = Canvas(S, S)
    cx, cy = S / 2, S * 0.98
    cv.line([(cx, cy), (cx, S * 0.86)], 70, 3.2)
    for tw in range(6):
        ta = -math.pi / 2 + (tw - 2.5) * 0.25 + rng.normal(0, 0.05)
        tl = rng.uniform(0.26, 0.36) * S
        sx, sy = cx, S * 0.88 - rng.uniform(0, 0.1) * S
        ex, ey = sx + math.cos(ta) * tl, sy + math.sin(ta) * tl
        cv.line([(sx, sy), ((sx + ex) / 2, (sy + ey) / 2 + 8), (ex, ey)], 68, 2.6)
        for k in range(7):
            u = 0.35 + 0.65 * k / 6.0
            px, py = sx + (ex - sx) * u, sy + (ey - sy) * u + 8 * math.sin(u * math.pi)
            for sg in (-1.0, 1.0):
                a = ta + sg * math.radians(rng.uniform(25, 55))
                a += math.radians(rng.uniform(10, 28)) * (1 if math.cos(a) >= 0 else -1) * 0.0
                ln = rng.uniform(0.17, 0.25) * S
                wd = rng.uniform(0.026, 0.04) * S
                lum = rng.uniform(120, 215)
                bend = sg * rng.uniform(0.0, 0.1)
                pts = leaf_pts(px, py, a, ln, wd, bend=bend + 0.08)
                cv.poly(pts, lum * 0.88)
                cv.line([(px, py), (px + math.cos(a) * ln * 0.92, py + math.sin(a) * ln * 0.92)], lum * 0.6, 1.2)
        # leaf at the twig tip
        a = ta
        pts = leaf_pts(ex, ey, a, rng.uniform(0.2, 0.28) * S, 0.034 * S, bend=0.06)
        cv.poly(pts, 170)
    return cv.image()


def card_willow(seed=105, W=512, H=1024):
    """Hanging curtain. Dense leaves at the top, strands with small narrow leaves below."""
    rng = np.random.default_rng(seed)
    cv = Canvas(W, H)
    # leafy canopy band at the top
    for k in range(70):
        x = rng.uniform(0.08, 0.92) * W
        y = rng.uniform(0.0, 0.12) * H + rng.random() ** 2 * 0.08 * H
        ang = math.pi / 2 + rng.normal(0, 0.5)
        ln = rng.uniform(46, 80)
        lum = rng.uniform(110, 190)
        cv.poly(leaf_pts(x, y, ang, ln, ln * 0.2, bend=rng.uniform(-0.1, 0.1)), lum)
    strands = 15
    for s in range(strands):
        x0 = (0.08 + 0.84 * (s + 0.5 + rng.uniform(-0.3, 0.3)) / strands) * W
        ln = rng.uniform(0.55, 0.98) * H
        sway = rng.uniform(-22, 22)
        pts = []
        n = 24
        for i in range(n + 1):
            t = i / n
            pts.append((x0 + sway * math.sin(t * 3.3 + s) * t + math.sin(t * 9 + s * 2) * 3, t * ln))
        cv.line(pts, 78, 2.6)
        for i in range(2, n + 1):
            t = i / n
            if rng.random() < 0.18:
                continue
            px, py = pts[i]
            for sg in (-1.0, 1.0):
                a = math.pi / 2 + sg * math.radians(rng.uniform(28, 62))
                l2 = rng.uniform(26, 46) * (1.0 - 0.35 * t)
                lum = rng.uniform(120, 205)
                cv.poly(leaf_pts(px, py, a, l2, l2 * 0.2, bend=sg * 0.08), lum)
    return cv.image()


def card_crops(seed=106, S=512):
    """Three square tiles: wheat, rice, millet. Stalks grow from the bottom edge."""
    rng = np.random.default_rng(seed)
    out = Image.new("RGBA", (S * 3, S), (0, 0, 0, 0))

    def new_tile():
        w, h = S * SS, S * SS
        return Image.new("RGB", (w, h), (80, 70, 30)), Image.new("L", (w, h), 0)

    def finish(rgb, al):
        rgb = rgb.resize((S, S), Image.LANCZOS)
        al = al.resize((S, S), Image.LANCZOS)
        return Image.merge("RGBA", (*rgb.split(), al))

    def stalk_pts(x0, h, lean, bend, n=14, base_y=None):
        by = S if base_y is None else base_y
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((x0 + lean * t + bend * t * t, by - h * t))
        return pts

    def tile(kind):
        rgb, al = new_tile()
        dr, da = ImageDraw.Draw(rgb), ImageDraw.Draw(al)

        def seg_line(pts, col, width):
            p = [(x * SS, y * SS) for x, y in pts]
            dr.line(p, fill=col, width=max(1, int(width * SS)), joint="curve")
            da.line(p, fill=255, width=max(1, int(width * SS)), joint="curve")

        def blade(x0, h, lean, bend, w0, c0, c1):
            n = 12
            pts = stalk_pts(x0, h, lean, bend, n)
            for i in range(n):
                t = (i + 0.5) / n
                col = tuple(int(v) for v in lerp(c0, c1, t))
                wa = w0 * (1 - (i / n) ** 1.2)
                wb = w0 * (1 - ((i + 1) / n) ** 1.2)
                (xa, ya), (xb, yb) = pts[i], pts[i + 1]
                poly = [((xa - wa) * SS, ya * SS), ((xb - wb) * SS, yb * SS), ((xb + wb) * SS, yb * SS), ((xa + wa) * SS, ya * SS)]
                dr.polygon(poly, fill=col)
                da.polygon(poly, fill=255)

        if kind == 0:   # wheat: golden stalks with ears
            for k in range(60):
                x0 = rng.uniform(0.04, 0.96) * S
                h = rng.uniform(0.62, 0.9) * S
                lean = rng.uniform(-30, 30)
                bend = rng.uniform(-18, 18)
                blade(x0, h, lean, bend, 2.4, (70, 70, 28), (178, 150, 70))
                tx, ty = stalk_pts(x0, h, lean, bend)[-1]
                # ear: elongated grain cluster with awns
                for j in range(9):
                    ex, ey = tx + bend * 0.02 * j, ty - j * 6.0 + 4
                    e = (196 + rng.integers(-18, 18), 158 + rng.integers(-18, 18), 66 + rng.integers(-10, 10))
                    r = 4.6 - j * 0.22
                    dr.ellipse([(ex - r) * SS, (ey - 3.4) * SS, (ex + r) * SS, (ey + 3.4) * SS], fill=tuple(int(v) for v in e))
                    da.ellipse([(ex - r) * SS, (ey - 3.4) * SS, (ex + r) * SS, (ey + 3.4) * SS], fill=255)
                    if j % 2 == 0:
                        seg_line([(ex, ey), (ex + (j - 4) * 1.4, ey - 20)], (214, 186, 98), 0.9)
            for k in range(18):
                x0 = rng.uniform(0.03, 0.97) * S
                blade(x0, rng.uniform(0.25, 0.5) * S, rng.uniform(-36, 36), rng.uniform(-22, 22), 5.0, (48, 62, 20), (120, 124, 46))
        elif kind == 1:   # rice: arching green leaves and drooping panicles
            for k in range(70):
                x0 = rng.uniform(0.04, 0.96) * S
                h = rng.uniform(0.4, 0.75) * S
                blade(x0, h, rng.uniform(-60, 60), rng.uniform(-50, 50), 3.6, (34, 64, 18), (110, 150, 52))
            for k in range(20):
                x0 = rng.uniform(0.08, 0.92) * S
                h = rng.uniform(0.5, 0.72) * S
                lean = rng.uniform(-14, 14)
                pts = stalk_pts(x0, h, lean, 0, 10)
                seg_line(pts, (110, 140, 52), 1.5)
                tx, ty = pts[-1]
                side = 1 if rng.random() < 0.5 else -1
                cur = []
                for j in range(12):
                    t = j / 11
                    cur.append((tx + side * 40 * math.sin(t * 1.35), ty - 22 * math.cos(t * 1.35) + 22 + t * 30))
                seg_line(cur, (150, 168, 62), 2.0)
                for j in range(4, 12):
                    px, py = cur[j]
                    r = 3.2
                    dr.ellipse([(px - r) * SS, (py - 4.6) * SS, (px + r) * SS, (py + 4.6) * SS], fill=(188, 178, 84))
                    da.ellipse([(px - r) * SS, (py - 4.6) * SS, (px + r) * SS, (py + 4.6) * SS], fill=255)
        else:   # millet: thick tall stalks with nodding heavy heads
            for k in range(30):
                x0 = rng.uniform(0.06, 0.94) * S
                h = rng.uniform(0.6, 0.94) * S
                lean = rng.uniform(-16, 16)
                bend = rng.uniform(-10, 10)
                blade(x0, h, lean, bend, 3.8, (72, 70, 28), (156, 140, 62))
                pts = stalk_pts(x0, h, lean, bend)
                tx, ty = pts[-1]
                side = 1 if rng.random() < 0.5 else -1
                for j in range(14):
                    t = j / 13
                    hx = tx + side * 24 * math.sin(t * 1.5)
                    hy = ty - 8 + t * 74 * math.cos(t * 0.5)
                    r = 9.0 - 3.2 * abs(t - 0.4)
                    col = (168 + int(rng.integers(-14, 14)), 130 + int(rng.integers(-14, 14)), 52)
                    dr.ellipse([(hx - r) * SS, (hy - 6) * SS, (hx + r) * SS, (hy + 6) * SS], fill=col)
                    da.ellipse([(hx - r) * SS, (hy - 6) * SS, (hx + r) * SS, (hy + 6) * SS], fill=255)
                # leaves
                for j in range(3):
                    ly = rng.uniform(0.15, 0.55) * S
                    seg_line([(x0 + lean * (S - ly) / S * 0.3, S - ly), (x0 + (j - 1) * 46, S - ly - 38 + j * 9), (x0 + (j - 1) * 82, S - ly + 16)], (60, 92, 30), 3.2)
        return finish(rgb, al)

    for k in range(3):
        out.paste(tile(k), (k * S, 0))
    return out


# ---------------------------------------------------------------------------------------------------- output
CARDS = {}


def all_cards():
    d = dict(grass_cards())
    d["card_leaf_broad"] = card_leaf_broad()
    d["card_leaf_maple"] = card_leaf_maple()
    d["card_needles"] = card_needles()
    d["card_bamboo"] = card_bamboo()
    d["card_willow"] = card_willow()
    d["card_crops"] = card_crops()
    return d


def write_import(png_path):
    sys.path.insert(0, HERE)
    import make_import as mi
    imp = png_path + ".import"
    if os.path.exists(imp):
        return False
    root = mi.project_root(png_path)
    used = mi.used_uids(root)
    import random
    txt = mi.make(root, png_path, mi.new_uid(used, random.Random()))
    txt = txt.replace("mipmaps/preserve_alpha_test_coverage=false", "mipmaps/preserve_alpha_test_coverage=true")
    open(imp, "w").write(txt)
    return True


def sheet(cards, path):
    tints = {"card_leaf_broad": ((20, 52, 18), (150, 190, 70)), "card_leaf_maple": ((90, 16, 8), (236, 112, 30)),
             "card_needles": ((14, 40, 30), (110, 160, 110)), "card_bamboo": ((36, 70, 20), (168, 200, 72)),
             "card_willow": ((46, 72, 22), (190, 204, 90))}
    tiles = []
    for name, im in cards.items():
        a = np.array(im).astype(np.float32) / 255.0
        if name in tints:
            d, l = (np.array(tints[name][0], np.float32) / 255.0, np.array(tints[name][1], np.float32) / 255.0)
            lum = a[..., :1]
            rgb = d + (l - d) * lum
        else:
            rgb = a[..., :3]
        bg = np.array([0.52, 0.62, 0.74], np.float32)
        out = rgb * a[..., 3:] + bg * (1 - a[..., 3:])
        tile = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
        s = 384.0 / max(tile.size)
        tile = tile.resize((int(tile.width * s), int(tile.height * s)), Image.LANCZOS)
        tiles.append((name, tile))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    cw, ch = 392, 400
    sh = Image.new("RGB", (cols * cw, rows * ch), (40, 44, 52))
    dr = ImageDraw.Draw(sh)
    for i, (name, t) in enumerate(tiles):
        x, y = (i % cols) * cw + 4, (i // cols) * ch + 14
        sh.paste(t, (x, y))
        dr.text((x, y - 12), name, fill=(235, 235, 235))
    sh.save(path)


if __name__ == "__main__":
    args = sys.argv[1:]
    out_dir = os.path.join(ROOT, "next", "game", "assets", "world", "tex")
    only, force, sheet_path = [], False, None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--only":
            i += 1
            while i < len(args) and not args[i].startswith("--"):
                only.append(args[i]); i += 1
            continue
        if a == "--force":
            force = True
        elif a == "--sheet":
            sheet_path = args[i + 1]; i += 1
        else:
            out_dir = a
        i += 1
    cards = all_cards()
    if only:
        cards = {k: v for k, v in cards.items() if k in only}
    os.makedirs(out_dir, exist_ok=True)
    for name, im in cards.items():
        p = os.path.join(out_dir, name + ".png")
        if os.path.exists(p) and not force:
            same = np.array_equal(np.array(Image.open(p).convert("RGBA")), np.array(im))
            print("keep   ", name, "(identical to the existing file)" if same else "(exists, differs; use --force)")
            continue
        im.save(p, compress_level=6)
        print("wrote  ", p, im.size)
        if out_dir.startswith(os.path.join(ROOT, "next")):
            if write_import(p):
                print("import ", p + ".import")
    if sheet_path:
        sheet(cards, sheet_path)
        print("sheet", sheet_path)

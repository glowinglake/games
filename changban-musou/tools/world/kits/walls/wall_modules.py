"""Wall style modules for the walls kit. Every module is built at the origin, wall along +x (x in [-L/2, L/2]), outside = +y, up = +z, ground z = 0.
Part names are '<module>.<sub>' (module: seg_a seg_b seg_c pier end endbk stairs breach).
STYLES is mirrored by kit_walls.gd (STYLES table): keep both in sync."""
import math
from common import *
import rubble

L = 4.0  # module length (m)

# H = heights of the three variants, T = nominal thickness, zp = plinth top, par = parapet height (H - walkway), batter = inward lean of the face
STYLES = {
    "rammed": dict(H=(5.0, 7.0, 9.0), T=3.0, zp=1.0, par=1.5, batter=0.35),
    "brick": dict(H=(6.0, 8.0, 10.0), T=3.2, zp=1.2, par=1.7, batter=0.28),
    "stone": dict(H=(4.5, 6.0, 8.0), T=2.6, zp=0.0, par=1.0, batter=0.55),
    "palisade": dict(H=(2.8, 3.6, 4.4), T=0.6, zp=0.0, par=0.0, batter=0.0),
    "fence": dict(H=(1.0, 1.4, 1.8), T=0.3, zp=0.0, par=0.0, batter=0.0),
    "ruin": dict(H=(3.2, 4.4, 5.6), T=3.0, zp=1.0, par=0.0, batter=0.35),
}
STAIR_L = 12.0


class Sec:
    """Cross section of an earth, brick or stone wall: stone plinth to zp, battered body to the walkway at zw, parapet above (total height H)."""

    def __init__(self, style, H, T=None):
        d = STYLES[style]
        self.style, self.H = style, H
        self.T = d["T"] if T is None else T
        self.zp, self.par = d["zp"], d["par"]
        self.zw = H - self.par
        self.hb = self.T / 2 + (0.25 if style == "stone" else 0.2)
        self.ht = self.T / 2 - d["batter"]
        self.zb = -0.6

    def half(self, z):
        if self.style == "stone":
            return lerp(self.hb, self.ht, max(0.0, min(1.0, z / self.zw)))
        t = (z - self.zp) / max(self.zw - self.zp, 1e-6)
        return lerp(self.hb, self.ht, max(0.0, min(1.0, t)))


def ybox(p, x0, x1, ya, yb, z0, z1, side=1, skip=()):
    """Box between the distances ya < yb from the wall axis on one side (+1 outside, -1 inside)."""
    if side > 0:
        p.box(x0, ya, z0, x1, yb, z1, skip=skip)
    else:
        p.box(x0, -yb, z0, x1, -ya, z1, skip=skip)


def tile_cap(p, x0, x1, ya, yb, z, side=1, h=0.1, pro=0.06):
    ybox(p, x0, x1, ya - pro, yb + pro, z, z + h, side, skip=("nz",))


def layers(p, sec, x0, x1, n, lip=0.035, seed=0, wob=0.012, xsegs=2):
    """Battered body faces with stepped rammed layers, both sides."""
    R = rng(seed)
    zs = [sec.zp + (sec.zw - sec.zp) * k / n for k in range(n + 1)]
    xs = [x0 + (x1 - x0) * i / xsegs for i in range(xsegs + 1)]
    for s in (1, -1):
        for k in range(n):
            za, zb = zs[k], zs[k + 1]
            ha, hb_ = sec.half(za) + lip, sec.half(zb) + lip - 0.045
            offs = [0.0] + [R.uniform(-wob, wob) for _ in range(xsegs - 1)] + [0.0]
            for i in range(xsegs):
                xa, xb, oa, ob = xs[i], xs[i + 1], offs[i], offs[i + 1]
                p.face([(xa, s * (ha + oa), za), (xb, s * (ha + ob), za), (xb, s * (hb_ + ob), zb), (xa, s * (hb_ + oa), zb)], hint=(0, s, 0.05))
                if k < n - 1:
                    hn = sec.half(zb) + lip
                    p.face([(xa, s * (hb_ + oa), zb), (xb, s * (hb_ + ob), zb), (xb, s * (hn + ob), zb), (xa, s * (hn + oa), zb)], hint=(0, 0, 1))


def plinth(kit, name, sec, x0, x1):
    pl = kit.part(name + ".plinth", "stone")
    b, t = sec.hb + 0.42, sec.hb + 0.12
    pl.hexa([(x0, -b, sec.zb), (x1, -b, sec.zb), (x1, b, sec.zb), (x0, b, sec.zb)],
            [(x0, -t, sec.zp), (x1, -t, sec.zp), (x1, t, sec.zp), (x0, t, sec.zp)], skip=("s1", "s3", "nz"))


# ------------------------------------------------------------------------------------------------ rammed and brick
def straight_earth(kit, name, sec, seed=1, x0=-L / 2, x1=L / 2, inner_gap=None, spout=True):
    brick = sec.style == "brick"
    plinth(kit, name, sec, x0, x1)
    body = kit.part(name + ".body", "wall_brick" if brick else "wall_rammed")
    if brick:
        for s in (1, -1):
            body.face([(x0, s * sec.half(sec.zp), sec.zp), (x1, s * sec.half(sec.zp), sec.zp), (x1, s * sec.ht, sec.zw), (x0, s * sec.ht, sec.zw)], hint=(0, s, 0.1))
    else:
        layers(body, sec, x0, x1, max(2, int(round((sec.zw - sec.zp) / 0.5))), seed=seed)
    body.face([(x0, -sec.ht, sec.zw), (x1, -sec.ht, sec.zw), (x1, sec.ht, sec.zw), (x0, sec.ht, sec.zw)], hint=(0, 0, 1))
    walk = kit.part(name + ".walk", "stone_paving")
    walk.box(x0, -sec.ht + 0.42, sec.zw, x1, sec.ht - 0.6, sec.zw + 0.05, skip=("nz", "px", "nx"))
    cap = kit.part(name + ".cap", "roof_tile_dark")
    par = kit.part(name + ".par", "wall_brick" if brick else "wall_rammed")
    zw, ht = sec.zw, sec.ht
    if brick:
        belt = kit.part(name + ".belt", "stone")
        for f in (0.36, 0.70):
            zb = sec.zp + (sec.zw - sec.zp) * f
            h = sec.half(zb)
            for s in (1, -1):
                ybox(belt, x0, x1, h - 0.03, h + 0.10, zb, zb + 0.2, s, skip=("nz", "px", "nx"))
        for dz, ho in ((0.58, 0.05), (0.40, 0.10), (0.22, 0.15)):  # corbelled cornice
            for s in (1, -1):
                ybox(belt, x0, x1, ht - 0.03, ht + ho, zw - dz, zw - dz + 0.2, s, skip=("nz", "px", "nx"))
        ph = sec.par
        cuts = [c for c in (-2.0, 0.0, 2.0) if x0 - 0.5 < c < x1 + 0.5]
        edges = sorted(set([x0, x1] + [min(x1, max(x0, c + d)) for c in cuts for d in (-0.45, 0.45)]))
        for a, b in zip(edges[:-1], edges[1:]):
            if b - a < 1e-3:
                continue
            m = (a + b) / 2
            notch = any(abs(m - c) < 0.45 for c in cuts)
            hh = 0.85 if notch else ph - 0.1
            ybox(par, a, b, ht - 0.6, ht, zw, zw + hh, 1, skip=("nz",))
            tile_cap(cap, a, b, ht - 0.6, ht, zw + hh, 1)
        sl = kit.part(name + ".slit", "charred")
        for cx in (-1.0, 1.0):
            if x0 + 0.1 < cx < x1 - 0.1:
                sl.box(cx - 0.09, ht + 0.004, zw + 0.30, cx + 0.09, ht + 0.012, zw + 0.95, skip=("nz", "pz", "px", "nx", "ny"))
        ia = x0 if inner_gap is None else max(x0, inner_gap)
        if x1 - ia > 0.1:
            ybox(par, ia, x1, ht - 0.4, ht, zw, zw + 0.5, -1, skip=("nz",))
            tile_cap(cap, ia, x1, ht - 0.4, ht, zw + 0.5, -1)
    else:
        be = kit.part(name + ".beams", "wood_weathered")
        for cx in (-1.5, -0.5, 0.5, 1.5):
            if x0 + 0.1 < cx < x1 - 0.1:
                for s_ in (1, -1):
                    with be.at(T(cx, s_ * (ht + 0.01), zw - 0.55), Rx(-math.pi / 2 * s_)):
                        be.cyl(0, 0, 0, 0.07, 0.12, 0.11, n=6, caps=("pz",))
        ybox(kit.part(name + ".course", "wall_rammed"), x0, x1, ht - 0.02, ht + 0.07, zw - 0.28, zw, 1, skip=("nz", "px", "nx"))
        zl = zw + 0.85
        ybox(par, x0, x1, ht - 0.55, ht, zw, zl, 1, skip=("nz",))
        tile_cap(cap, x0, x1, ht - 0.55, ht, zl, 1)
        for cx in (-1.0, 1.0):
            a, b = max(x0, cx - 0.6), min(x1, cx + 0.6)
            if b - a > 0.2:
                ybox(par, a, b, ht - 0.55, ht, zl + 0.1, sec.H - 0.11, 1, skip=("nz",))
                tile_cap(cap, a - 0.04, b + 0.04, ht - 0.55, ht, sec.H - 0.11, 1)
        ia = x0 if inner_gap is None else max(x0, inner_gap)
        if x1 - ia > 0.1:
            ybox(par, ia, x1, ht - 0.4, ht, zw, zw + 0.5, -1, skip=("nz",))
            tile_cap(cap, ia, x1, ht - 0.4, ht, zw + 0.5, -1, h=0.09)
    if spout and x0 < 0 < x1:
        sp = kit.part(name + ".spout", "stone" if brick else "wood_weathered")
        with sp.at(T(0.0, ht, zw + 0.14), Rx(0.10)):
            sp.box(-0.1, -0.9, -0.09, 0.1, 0.62, 0.09)


# ------------------------------------------------------------------------------------------------ dry stone
def straight_stone(kit, name, sec, seed=1, x0=-L / 2, x1=L / 2, inner_gap=None, spout=False):
    R = rng(seed)
    body = kit.part(name + ".body", "stone")
    nx_, nz_ = 10, 8
    zs = [sec.zb + (sec.zw - sec.zb) * k / nz_ for k in range(nz_ + 1)]
    ph = [R.uniform(0, 6.28) for _ in range(3)]

    def disp(x, z):
        u = (x - x0) / (x1 - x0)
        return 0.06 * math.sin(2 * math.pi * 2 * u + ph[0] + z * 1.7) + 0.045 * math.sin(2 * math.pi * 3 * u + ph[1] - z * 2.9) + 0.035 * math.sin(2 * math.pi * 5 * u + ph[2] + z * 4.1)
    for s in (1, -1):
        P = []
        for z in zs:
            h = sec.half(z) if z > 0 else sec.hb
            P.append([(x0 + (x1 - x0) * i / nx_, s * (h + (0.0 if i in (0, nx_) else disp(x0 + (x1 - x0) * i / nx_, z))), z) for i in range(nx_ + 1)])
        body.grid(P, smooth=False, hint=lambda c, s=s: V(0, s, 0.1))
    body.face([(x0, -sec.ht, sec.zw), (x1, -sec.ht, sec.zw), (x1, sec.ht, sec.zw), (x0, sec.ht, sec.zw)], hint=(0, 0, 1))
    for k in range(8):  # projecting through-stones
        s = 1 if k % 2 == 0 else -1
        x = R.uniform(x0 + 0.5, x1 - 0.5)
        z = R.uniform(0.4, sec.zw - 0.6)
        w, hg, d = R.uniform(0.5, 0.9), R.uniform(0.28, 0.5), R.uniform(0.12, 0.28)
        h = sec.half(z)
        with body.at(T(x, s * (h - 0.04), z), Rz(R.uniform(-0.1, 0.1))):
            ybox(body, -w / 2, w / 2, 0, d + 0.04, -hg / 2, hg / 2, s, skip=("ny",) if s < 0 else ("ny",))
    wk = kit.part(name + ".walk", "stone_paving")
    wk.box(x0, -sec.ht + 0.45, sec.zw, x1, sec.ht - 0.65, sec.zw + 0.05, skip=("nz", "px", "nx"))
    top = kit.part(name + ".par", "stone_dark")
    xx = x0
    while xx < x1 - 0.2:
        w = min(R.uniform(0.6, 1.0), x1 - xx)
        hgt = R.uniform(0.55, 1.0)
        ybox(top, xx, xx + w, sec.ht - 0.65, sec.ht + 0.03, sec.zw, sec.zw + hgt, 1, skip=("nz",))
        xx += w + R.choice([0.0, 0.0, 0.4])
    ia = x0 if inner_gap is None else max(x0, inner_gap)
    if x1 - ia > 0.1:
        ybox(top, ia, x1, sec.ht - 0.45, sec.ht, sec.zw, sec.zw + 0.45, -1, skip=("nz",))


# ------------------------------------------------------------------------------------------------ palisade and fence
def straight_palisade(kit, name, H, seed=1, x0=-L / 2, x1=L / 2, inner_gap=None, spout=False):
    R = rng(seed)
    logs = kit.part(name + ".logs", "wood_bark")
    n = int(round((x1 - x0) / 0.36))
    dx = (x1 - x0) / n
    for i in range(n):
        x = x0 + dx * (i + 0.5)
        r = R.uniform(0.155, 0.19)
        h = H + R.uniform(-0.32, 0.25)
        lean = R.uniform(-0.03, 0.03)
        y = R.uniform(-0.04, 0.04)
        with logs.at(T(x, y, 0.0), Rx(lean), Ry(R.uniform(-0.02, 0.02))):
            logs.cyl(0, 0, -0.4, h - 0.5, r, r * 0.95, n=8)
            logs.cyl(0, 0, h - 0.5, h, r * 0.95, 0.025, n=8)
    ropes = kit.part(name + ".rails", "wood_weathered")
    for z in (0.75, H - 0.9):
        ropes.box(x0, -0.36, z, x1, -0.22, z + 0.15)
    lash = kit.part(name + ".lash", "rope")
    for z in (0.75, H - 0.9):
        for i in range(0, n, 2):
            x = x0 + dx * (i + 0.5)
            lash.box(x - 0.17, -0.375, z - 0.03, x + 0.17, -0.205, z + 0.04, skip=("nz", "ny", "nx", "px"))
    # walkway behind
    zd = H * 0.62
    deck = kit.part(name + ".deck", "wood_plank")
    deck.box(x0, -2.1, zd, x1, -0.4, zd + 0.1)
    post = kit.part(name + ".post", "wood_dark")
    for x in (x0 + 0.12, x1 - 0.12) if (x1 - x0) > 1 else ():
        post.box(x - 0.1, -2.0, -0.4, x + 0.1, -1.8, zd)
        with post.at(T(x, -1.9, zd - 0.1), Rx(-0.75)):
            post.box(-0.07, 0, -0.07, 0.07, 1.5, 0.07)
    post.box(x0, -2.1, zd - 0.28, x1, -1.9, zd)
    post.box(x0, -0.55, zd - 0.28, x1, -0.35, zd)
    rail = kit.part(name + ".rail", "wood_weathered")
    for x in (x0 + 0.1, 0.0, x1 - 0.1):
        rail.box(x - 0.05, -2.08, zd + 0.1, x + 0.05, -1.98, zd + 1.0)
    rail.box(x0, -2.1, zd + 0.95, x1, -1.96, zd + 1.05)
    rail.box(x0, -2.08, zd + 0.5, x1, -1.99, zd + 0.57)


def straight_fence(kit, name, H, seed=1, x0=-L / 2, x1=L / 2, inner_gap=None, spout=False):
    R = rng(seed)
    posts = kit.part(name + ".post", "wood_weathered")
    for x in (x0 + 0.06, 0.0, x1 - 0.06) if x1 - x0 > 1 else (x0 + 0.06, x1 - 0.06):
        with posts.at(T(x, 0, 0), Rx(R.uniform(-0.02, 0.02))):
            posts.box(-0.08, -0.08, -0.3, 0.08, 0.08, H + 0.05, skip=("nz",))
            posts.hexa([(-0.08, -0.08, H + 0.05), (0.08, -0.08, H + 0.05), (0.08, 0.08, H + 0.05), (-0.08, 0.08, H + 0.05)],
                       [(-0.03, -0.03, H + 0.16), (0.03, -0.03, H + 0.16), (0.03, 0.03, H + 0.16), (-0.03, 0.03, H + 0.16)], skip=("nz",))
    rails = kit.part(name + ".rail", "wood_dark")
    for z in (H * 0.30, H * 0.72):
        rails.box(x0, 0.08, z, x1, 0.16, z + 0.10)
    pk = kit.part(name + ".picket", "wood_plank")
    n = int(round((x1 - x0) / 0.22))
    dx = (x1 - x0) / n
    for i in range(n):
        x = x0 + dx * (i + 0.5)
        hh = H * (0.9 + R.uniform(-0.04, 0.04))
        pk.box(x - 0.045, -0.02, 0.0, x + 0.045, 0.04, hh - 0.08, skip=("nz",))
        pk.hexa([(x - 0.045, -0.02, hh - 0.08), (x + 0.045, -0.02, hh - 0.08), (x + 0.045, 0.04, hh - 0.08), (x - 0.045, 0.04, hh - 0.08)],
                [(x - 0.0, 0.0, hh + 0.04), (x + 0.0, 0.0, hh + 0.04), (x + 0.0, 0.02, hh + 0.04), (x - 0.0, 0.02, hh + 0.04)], skip=("nz",))


# ------------------------------------------------------------------------------------------------ ruin (broken rammed wall)
def straight_ruin(kit, name, sec, seed=1, x0=-L / 2, x1=L / 2, inner_gap=None, spout=False, mean=0.75):
    """Eroded rammed wall: 8 columns with flat, uneven tops (steps between them), battered faces, rubble at both feet."""
    R = rng(seed)
    n = 8
    dx = (x1 - x0) / n
    body = kit.part(name + ".body", "wall_rammed")
    ph = [R.uniform(0, 6.28) for _ in range(2)]
    hs = []
    for i in range(n):
        u = (i + 0.5) / n
        f = 0.55 * math.sin(2 * math.pi * u * 1.2 + ph[0]) + 0.25 * math.sin(2 * math.pi * u * 2.5 + ph[1]) + R.uniform(-0.22, 0.22)
        hs.append(max(sec.zp + 0.7, min(sec.H, sec.H * (mean + 0.18 * f))))

    offs = [0.0] + [R.uniform(-0.12, 0.03) for _ in range(n - 1)] + [0.0]

    def hf(z, o=0.0):
        return lerp(sec.hb, sec.ht, max(0.0, min(1.0, (z - sec.zp) / (sec.H - sec.zp)))) + o
    for i in range(n):
        xa, xb = x0 + dx * i, x0 + dx * (i + 1)
        z = hs[i]
        tilt = R.uniform(-0.12, 0.12)
        za, zb = z - tilt, z + tilt
        oa, ob = offs[i], offs[i + 1]
        for s in (1, -1):
            body.face([(xa, s * (sec.hb + oa), sec.zb), (xb, s * (sec.hb + ob), sec.zb), (xb, s * hf(zb, ob), zb), (xa, s * hf(za, oa), za)], hint=(0, s, 0.1))
        body.face([(xa, -hf(za, oa), za), (xb, -hf(zb, ob), zb), (xb, hf(zb, ob), zb), (xa, hf(za, oa), za)], hint=(0, 0, 1))
        if i < n - 1:  # vertical step to the next column
            zn = hs[i + 1]
            zlo, zhi = (zb, zn) if zb < zn else (zn, zb)
            sgn = 1 if zb > zn else -1  # the taller column's face points to the lower one
            for s in (None,):
                body.face([(xb, -hf(zlo, ob), zlo), (xb, hf(zlo, ob), zlo), (xb, hf(zhi, ob), zhi), (xb, -hf(zhi, ob), zhi)], hint=(sgn, 0, 0))
    for k in range(3):
        c = R.randrange(n)
        s = 1 if R.random() < 0.7 else -1
        xa = x0 + dx * c
        ybox(body, xa, xa + dx, sec.ht - 0.5, sec.ht, hs[c], hs[c] + R.uniform(0.3, 0.8), s, skip=("nz",))
    rubble.heap(kit, name + ".foot", 0, sec.hb + 0.9, 2.0, 1.1, 0.9, 10, seed + 11, size=(0.35, 0.9), below=0.2)
    rubble.heap(kit, name + ".foot2", 0, -sec.hb - 0.8, 2.0, 1.0, 0.7, 8, seed + 12, size=(0.35, 0.8), below=0.2)


# ------------------------------------------------------------------------------------------------ pier (corner) and end cap
def pier(kit, name, sec, lx=None, ly=None, rise=0.55, broken=False, seed=3):
    """Corner pier (square plan; with lx < ly it is the end cap of a wall run)."""
    brick, stone, ruin = sec.style == "brick", sec.style == "stone", sec.style == "ruin"
    lx = (2 * sec.hb + 0.3) if lx is None else lx
    ly = (2 * sec.hb + 0.3) if ly is None else ly
    hx, hy = lx / 2, ly / 2
    if not stone:
        pl = kit.part(name + ".plinth", "stone")
        pl.hexa([(-hx - 0.3, -hy - 0.3, sec.zb), (hx + 0.3, -hy - 0.3, sec.zb), (hx + 0.3, hy + 0.3, sec.zb), (-hx - 0.3, hy + 0.3, sec.zb)],
                [(-hx - 0.1, -hy - 0.1, sec.zp), (hx + 0.1, -hy - 0.1, sec.zp), (hx + 0.1, hy + 0.1, sec.zp), (-hx - 0.1, hy + 0.1, sec.zp)], skip=("nz",))
    zb0 = sec.zp if not stone else sec.zb
    k = (sec.ht + 0.12) / (sec.hb + 0.15)
    zt = sec.zw + rise if not ruin else sec.H * 0.8
    body = kit.part(name + ".body", "wall_brick" if brick else ("stone" if stone else "wall_rammed"))
    body.hexa([(-hx, -hy, zb0), (hx, -hy, zb0), (hx, hy, zb0), (-hx, hy, zb0)],
              [(-hx * k, -hy * k, zt), (hx * k, -hy * k, zt), (hx * k, hy * k, zt), (-hx * k, hy * k, zt)], skip=("nz",))
    ex, ey = hx * k, hy * k
    par = kit.part(name + ".par", "wall_brick" if brick else ("stone_dark" if stone else "wall_rammed"))
    cap = kit.part(name + ".cap", "roof_tile_dark")
    wk = kit.part(name + ".walk", "stone_paving")
    if ruin:
        return
    wk.box(-ex + 0.4, -ey + 0.4, zt, ex - 0.4, ey - 0.4, zt + 0.04, skip=("nz",))
    zl = zt + 0.7
    t = 0.42
    par.box(-ex, -ey, zt, ex, -ey + t, zl, skip=("nz",))
    par.box(-ex, ey - t, zt, ex, ey, zl, skip=("nz",))
    par.box(-ex, -ey + t, zt, -ex + t, ey - t, zl, skip=("nz",))
    par.box(ex - t, -ey + t, zt, ex, ey - t, zl, skip=("nz",))
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa, xb = sorted((sx * ex, sx * (ex - 0.62)))
            ya, yb = sorted((sy * ey, sy * (ey - 0.62)))
            par.box(xa, ya, zl, xb, yb, zl + 0.6, skip=("nz",))
            cap.box(xa - 0.05, ya - 0.05, zl + 0.6, xb + 0.05, yb + 0.05, zl + 0.72, skip=("nz",))
    tile_cap(cap, -ex, ex, -ey, -ey + t, zl, 1, h=0.1, pro=0.0)
    tile_cap(cap, -ex, ex, ey - t, ey, zl, 1, h=0.1, pro=0.0)
    ex0, ex1 = -ex, ex
    cap.box(-ex, -ey + t, zl, -ex + t, ey - t, zl + 0.1, skip=("nz",))
    cap.box(ex - t, -ey + t, zl, ex, ey - t, zl + 0.1, skip=("nz",))


def endbk(kit, name, sec, seed=5):
    """Broken wall end (3 m long, closed at +x): the top slumps from the full height at -x to a low jagged stump at +x; rubble at the foot."""
    R = rng(seed)
    trim = "wall_brick" if sec.style == "brick" else ("stone" if sec.style == "stone" else "wall_rammed")
    body = kit.part(name + ".body", trim)
    x0, x1, n = -1.5, 1.5, 6
    dx = (x1 - x0) / n
    zt = [sec.H * (1.0 - 0.72 * (i / n) ** 0.8) + (R.uniform(-0.35, 0.3) if 0 < i < n else 0.0) for i in range(n + 1)]
    zt = [max(sec.zp + 0.4, z) for z in zt]
    zt[n] = sec.zp + 0.5

    def hf(z):
        return sec.half(min(z, sec.zw))
    plinth(kit, name, sec, x0, x1)
    for i in range(n):
        xa, xb = x0 + dx * i, x0 + dx * (i + 1)
        for s in (1, -1):
            oa = R.uniform(-0.1, 0.04) if i else 0.0
            ob = R.uniform(-0.1, 0.04) if i < n - 1 else -0.05
            body.face([(xa, s * (sec.hb + oa), sec.zp), (xb, s * (sec.hb + ob), sec.zp), (xb, s * (hf(zt[i + 1]) + ob), zt[i + 1]), (xa, s * (hf(zt[i]) + oa), zt[i])], hint=(0, s, 0.1))
        body.face([(xa, -hf(zt[i]), zt[i]), (xb, -hf(zt[i + 1]), zt[i + 1]), (xb, hf(zt[i + 1]), zt[i + 1]), (xa, hf(zt[i]), zt[i])], hint=(0, 0, 1))
    body.face([(x1, -sec.hb, sec.zp), (x1, sec.hb, sec.zp), (x1, hf(zt[n]), zt[n]), (x1, -hf(zt[n]), zt[n])], hint=(1, 0, 0))
    rubble.heap(kit, name + ".foot", 1.9, 0.0, 1.3, sec.hb + 0.9, 1.1, 14, seed + 2, size=(0.4, 0.9), below=0.2)


# ------------------------------------------------------------------------------------------------ stairs and breach
def stairs(kit, name, sec, seed=7):
    """12 m long run (x in [-6, 6]) with a stone stair rising along +x on the inside, joining the walkway at the +x end."""
    straight = {"rammed": straight_earth, "brick": straight_earth, "stone": straight_stone}[sec.style]
    for i, c in enumerate((-4.0, 0.0, 4.0)):
        straight(kit, name + ".w%d" % i, sec, seed + i, x0=c - 2.0, x1=c + 2.0, inner_gap=(c + 0.0) if i == 2 and False else (4.0 + 1.0 if i == 2 else None), spout=(i == 1))
    n = int(round(sec.zw / 0.30))
    rise = sec.zw / n
    run = (STAIR_L - 0.2) / n
    y0, y1 = sec.ht - 0.2, 0.0
    yi0 = -(sec.hb + 2.8)
    st = kit.part(name + ".steps", "stone")
    for i in range(n):
        xa = -STAIR_L / 2 + 0.1 + run * i
        st.box(xa, yi0, 0.0 if i else sec.zb, xa + run + (0.0 if i < n - 1 else 0.4), -sec.hb + 0.1, rise * (i + 1), skip=("nz", "px") if i < n - 1 else ("nz",))
    side = kit.part(name + ".side", sec.style == "stone" and "stone" or ("wall_brick" if sec.style == "brick" else "wall_rammed"))
    ya, yb = yi0 - 0.55, yi0
    A, B, C = (-STAIR_L / 2 + 0.1, 0.0), (STAIR_L / 2 - 0.1 + 0.4, 0.0), (STAIR_L / 2 - 0.1 + 0.4, sec.zw)
    for (xa, za), (xb, zb), (xc, zc) in ((A, B, C),):
        side.solid([[(xa, ya, za), (xb, ya, zb), (xc, ya, zc)], [(xa, yb, za), (xb, yb, zb), (xc, yb, zc)],
                    [(xa, ya, za), (xb, ya, zb), (xb, yb, zb), (xa, yb, za)], [(xb, ya, zb), (xc, ya, zc), (xc, yb, zc), (xb, yb, zb)],
                    [(xc, ya, zc), (xa, ya, za), (xa, yb, za), (xc, yb, zc)]], center=((xa + xb + xc) / 3, (ya + yb) / 2, (za + zb + zc) / 3))
    rubble_ = None


def breach(kit, name, sec, seed=9):
    rubble.heap(kit, name, 0.0, 0.0, 2.6, sec.hb + 1.8, min(3.0, sec.H * 0.42), 46, seed, size=(0.45, 1.5), timbers=3, below=0.25)

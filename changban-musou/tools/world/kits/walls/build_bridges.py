"""Builds bridge_stone.wkm.* (arched stone bridge, 8 m span + abutment) and bridge_wood.wkm.* (timber plank bridge, 4 m span + abutment) and previews.
Bridge axis = Blender Y (Godot -Z), centred on x = 0, deck top z = +0.05, ground of both banks z = 0, water z = -0.35, river bed about z = -1.8.
Modules are built centred on the origin and butt joint to joint (open ends, no end faces) except the abutments, which close the bridge end:
  span : stone y in [-4, 4] (8 m), wood y in [-2, 2] (4 m)
  abut : y in [-2, 0] (stone) / [-1.5, 0] (wood); y = 0 is the joint with the first span, the far end is free (closing face). The other end of the bridge is the same module rotated 180 deg about Z.
tools/slot.sh blender --background --factory-startup --python tools/world/kits/walls/build_bridges.py -- [stone] [wood] [--nopreview]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

# ---------------------------------------------------------------------------------------------- shared constants
ZD = 0.05            # deck top
ZB = -2.0            # foot of piers and piles
ZW = -0.35           # water surface (preview only)
ZBED = -1.8          # river bed (preview only)

# ---------------------------------------------------------------------------------------------- stone bridge geometry
HW = 3.0             # outer half width of the fascia at deck level (nominal width 6.0)
BAT = 0.10           # batter of the fascia: it leans out by BAT between the deck and the pier foot
COPE = 0.10          # projection of the coping (deck edge stone) beyond the fascia
ZCOPE = -0.12        # underside of the coping
HL = 4.0             # half length of the stone span module
HS = 3.5             # half clear span of the arch
ZS, ZC = -1.5, -0.45  # springing and crown (intrados)
RING = 0.30          # thickness of the arch ring
NV = 13              # voussoirs per face (odd: keystone in the middle)
RAD = (HS ** 2 + (ZC - ZS) ** 2) / (2 * (ZC - ZS))   # segmental arch radius
CZ = ZC - RAD        # centre height of the arch circle
TH = math.asin(HS / RAD)  # half opening angle


def xf(z):
    """x of the (battered) fascia face at height z."""
    return HW + BAT * (ZD - z) / (ZD - ZB)


def arcpt(a, r):
    return (r * math.sin(a), CZ + r * math.cos(a))   # (y, z)


ANG = [-TH + 2 * TH * i / NV for i in range(NV + 1)]
INT = [arcpt(a, RAD) for a in ANG]
EXT = [arcpt(a, RAD + RING) for a in ANG]
PRO = [0.09 if i == NV // 2 else (0.07 if i % 2 == 0 else 0.03) for i in range(NV)]   # relief of the voussoirs (alternating: joints read)


def boxm(p, s, xa, xb, y0, y1, z0, z1, skip=()):
    """Box between the distances xa < xb from the centre line, mirrored to side s (skip px = outer face)."""
    if s > 0:
        p.box(xa, y0, z0, xb, y1, z1, skip=skip)
    else:
        sk = tuple({"px": "nx", "nx": "px"}.get(k, k) for k in skip)
        p.box(-xb, y0, z0, -xa, y1, z1, skip=sk)


def hexa_sq(p, s, cx, cy, hx, hy, z0, hx1, hy1, z1, skip=("nz",)):
    """Truncated pyramid on a square; mirrored to side s."""
    X = lambda x: s * x
    p.hexa([(X(cx - hx), cy - hy, z0), (X(cx + hx), cy - hy, z0), (X(cx + hx), cy + hy, z0), (X(cx - hx), cy + hy, z0)],
           [(X(cx - hx1), cy - hy1, z1), (X(cx + hx1), cy - hy1, z1), (X(cx + hx1), cy + hy1, z1), (X(cx - hx1), cy + hy1, z1)], skip=skip)


def stone_post(p, s, y, ztop=1.05):
    boxm(p, s, HW - 0.34, HW, y - 0.17, y + 0.17, ZD, ztop, skip=("nz", "pz"))
    boxm(p, s, HW - 0.39, HW + 0.05, y - 0.22, y + 0.22, ztop, ztop + 0.07)
    hexa_sq(p, s, HW - 0.17, y, 0.15, 0.15, ztop + 0.07, 0.03, 0.03, ztop + 0.25)


def stone_rails(p, s, y0, y1, skip_ends=("ny", "py")):
    """Continuous base rail, slab and top rail of the balustrade between y0 and y1 (ends open or hidden in a post)."""
    boxm(p, s, HW - 0.32, HW - 0.02, y0, y1, ZD, ZD + 0.20, skip=("nz",) + skip_ends)
    boxm(p, s, HW - 0.25, HW - 0.09, y0, y1, ZD + 0.20, ZD + 0.75, skip=("nz", "pz") + skip_ends)
    boxm(p, s, HW - 0.30, HW - 0.04, y0, y1, ZD + 0.75, ZD + 0.90, skip=skip_ends)


def stone_board(p, s, ya, yb, skip=()):
    """Raised panel boards on both faces of the slab."""
    boxm(p, s, HW - 0.28, HW - 0.25, ya, yb, ZD + 0.28, ZD + 0.67, skip=("px",) + skip)
    boxm(p, s, HW - 0.09, HW - 0.06, ya, yb, ZD + 0.28, ZD + 0.67, skip=("nx",) + skip)


def coping(p, s, y0, y1, skip=()):
    xo = HW + COPE
    xi = xf(ZCOPE)
    p.face([(s * xo, y0, ZCOPE), (s * xo, y1, ZCOPE), (s * xo, y1, ZD), (s * xo, y0, ZD)], hint=(s, 0, 0))
    p.face([(s * HW, y0, ZD), (s * xo, y0, ZD), (s * xo, y1, ZD), (s * HW, y1, ZD)], hint=(0, 0, 1))
    p.face([(s * xi, y0, ZCOPE), (s * xo, y0, ZCOPE), (s * xo, y1, ZCOPE), (s * xi, y1, ZCOPE)], hint=(0, 0, -1))
    if "ny" not in skip:
        p.face([(s * xi, y0, ZCOPE), (s * xo, y0, ZCOPE), (s * xo, y0, ZD), (s * HW, y0, ZD)], hint=(0, -1, 0))
    if "py" not in skip:
        p.face([(s * xi, y1, ZCOPE), (s * xo, y1, ZCOPE), (s * xo, y1, ZD), (s * HW, y1, ZD)], hint=(0, 1, 0))


def fpoly(p, s, pts):
    """Polygon on the battered fascia plane of side s; pts = [(y, z)]."""
    p.face([(s * xf(z), y, z) for y, z in pts], hint=(s, 0, 0))


def cutwater(p, s, e):
    """Half of a pointed cutwater on the pier at y = 4 e (the neighbouring module adds the other half; the joint plane is open)."""
    zt = -0.14
    b0, b1, b2 = (s * xf(ZB), e * HS, ZB), (s * xf(ZB), e * HL, ZB), (s * (xf(ZB) + 0.62), e * HL, ZB)
    t0, t1, t2 = (s * xf(zt), e * HS, zt), (s * xf(zt), e * HL, zt), (s * (xf(zt) + 0.10), e * HL, zt)
    pts = [b0, b1, b2, t0, t1, t2]
    p.solid([[b0, b2, t2, t0], [t0, t1, t2]], center=tuple(sum(q[i] for q in pts) / 6.0 for i in range(3)))


def stone_span(kit):
    deck = kit.part("span.deck", "stone_paving")
    deck.quad((-HW, -HL, ZD), (HW, -HL, ZD), (HW, HL, ZD), (-HW, HL, ZD), hint=(0, 0, 1))

    fas = kit.part("span.fascia", "stone")
    yE, zE = EXT[-1]
    for s in (1, -1):
        for e in (1, -1):
            y0, y1 = (yE, HL) if e > 0 else (-HL, -yE)
            fpoly(fas, s, [(y0, ZB), (y1, ZB), (y1, zE), (y0, zE)])
            fpoly(fas, s, [(y0, zE), (y1, zE), (y1, ZCOPE), (y0, ZCOPE)])
            ya, yb = (HS, yE) if e > 0 else (-yE, -HS)
            fpoly(fas, s, [(ya, ZB), (yb, ZB), (yb, zE), (ya, ZS)] if e > 0 else [(ya, zE), (yb, ZS), (yb, ZB), (ya, ZB)])
            cutwater(fas, s, e)
        for i in range(NV):                       # spandrel strip between the arch ring and the coping
            (y0, z0), (y1, z1) = EXT[i], EXT[i + 1]
            fpoly(fas, s, [(y0, z0), (y1, z1), (y1, ZCOPE), (y0, ZCOPE)])
        coping(fas, s, -HL, HL, skip=("ny", "py"))

    vault = kit.part("span.vault", "stone_dark")
    for i in range(NV):                           # soffit of the barrel vault
        (y0, z0), (y1, z1) = INT[i], INT[i + 1]
        u0, u1 = RAD * (ANG[i] + TH), RAD * (ANG[i + 1] + TH)
        vault.face([(-xf(z0), y0, z0), (xf(z0), y0, z0), (xf(z1), y1, z1), (-xf(z1), y1, z1)], hint=(0, -(y0 + y1) / 2, CZ - (z0 + z1) / 2),
                   uv=[(-xf(z0), u0), (xf(z0), u0), (xf(z1), u1), (-xf(z1), u1)])
    for e in (1, -1):                             # pier faces below the springing
        vault.face([(-xf(ZB), e * HS, ZB), (xf(ZB), e * HS, ZB), (xf(ZS), e * HS, ZS), (-xf(ZS), e * HS, ZS)], hint=(0, -e, 0))
    for s in (1, -1):                             # voussoirs
        for i in range(NV):
            (iy0, iz0), (iy1, iz1) = INT[i], INT[i + 1]
            (oy0, oz0), (oy1, oz1) = EXT[i], EXT[i + 1]
            pr = PRO[i]
            B = lambda y, z: (s * xf(z), y, z)
            F = lambda y, z, pr=pr: (s * (xf(z) + pr), y, z)
            am = (ANG[i] + ANG[i + 1]) / 2
            vault.face([F(iy0, iz0), F(iy1, iz1), F(oy1, oz1), F(oy0, oz0)], hint=(s, 0, 0))                          # front
            vault.face([B(oy0, oz0), B(oy1, oz1), F(oy1, oz1), F(oy0, oz0)], hint=(0, math.sin(am), math.cos(am)))    # extrados step
            vault.face([B(iy0, iz0), B(iy1, iz1), F(iy1, iz1), F(iy0, iz0)], hint=(0, -math.sin(am), -math.cos(am)))  # intrados lip
            if i % 2 == 0:                                                                                               # seams of the high voussoirs
                vault.face([B(iy0, iz0), F(iy0, iz0), F(oy0, oz0), B(oy0, oz0)], hint=(0, -math.cos(ANG[i]), math.sin(ANG[i])))
                vault.face([B(iy1, iz1), F(iy1, iz1), F(oy1, oz1), B(oy1, oz1)], hint=(0, math.cos(ANG[i + 1]), -math.sin(ANG[i + 1])))

    par = kit.part("span.parapet", "stone")
    for s in (1, -1):
        stone_rails(par, s, -HL, HL)
        for yc in (-2.0, 0.0, 2.0):
            stone_board(par, s, yc - 0.62, yc + 0.62)
        stone_board(par, s, -HL, -HL + 0.62, skip=("ny",))
        stone_board(par, s, HL - 0.62, HL, skip=("py",))
        for y in (-3.0, -1.0, 1.0, 3.0):
            stone_post(par, s, y)


def lion(p, x, y, z0, yaw):
    """Seated stone lion (about 0.7 m long, 0.6 m high) on a pedestal top; faces -y before the yaw."""
    def hx(y0, y1, z0_, hw0, hw1, y2, y3, z1_):
        """Tapered block: bottom x +-hw0 over y0..y1 at z0_, top x +-hw1 over y2..y3 at z1_."""
        p.hexa([(-hw0, y0, z0_), (hw0, y0, z0_), (hw0, y1, z0_), (-hw0, y1, z0_)],
               [(-hw1, y2, z1_), (hw1, y2, z1_), (hw1, y3, z1_), (-hw1, y3, z1_)], skip=("nz",))
    with p.at(T(x, y, z0), Rz(yaw)):
        hx(0.02, 0.30, 0.0, 0.16, 0.13, 0.06, 0.28, 0.28)               # haunches
        hx(-0.14, 0.06, 0.0, 0.13, 0.11, -0.14, 0.00, 0.44)             # torso, rising into the chest
        for sx in (-1, 1):
            p.hexa([(sx * 0.04, -0.24, 0.0), (sx * 0.12, -0.24, 0.0), (sx * 0.12, -0.10, 0.0), (sx * 0.04, -0.10, 0.0)],
                   [(sx * 0.05, -0.22, 0.34), (sx * 0.11, -0.22, 0.34), (sx * 0.11, -0.11, 0.34), (sx * 0.05, -0.11, 0.34)], skip=("nz",))   # fore legs
            p.box(min(sx * 0.04, sx * 0.125), -0.33, 0.0, max(sx * 0.04, sx * 0.125), -0.23, 0.07, skip=("nz", "py"))                       # paws
            p.box(min(sx * 0.07, sx * 0.115), -0.21, 0.55, max(sx * 0.07, sx * 0.115), -0.15, 0.62, skip=("nz",))                            # ears
        hx(-0.14, 0.08, 0.24, 0.19, 0.15, -0.13, 0.05, 0.60)            # mane, broad ruff behind the head
        p.hexa([(-0.13, -0.31, 0.36), (0.13, -0.31, 0.36), (0.13, -0.11, 0.36), (-0.13, -0.11, 0.36)],
               [(-0.12, -0.31, 0.57), (0.12, -0.31, 0.57), (0.12, -0.12, 0.57), (-0.12, -0.12, 0.57)], skip=("nz", "py"))                   # head
        p.box(-0.075, -0.40, 0.36, 0.075, -0.30, 0.47, skip=("py",))    # muzzle
        p.box(-0.125, -0.325, 0.50, 0.125, -0.28, 0.55, skip=("py",))   # brow
        p.box(-0.035, 0.29, 0.04, 0.035, 0.35, 0.30, skip=("nz",))      # tail


def stone_abut(kit):
    """y in [-2, 0]; y = -2 is the free end. Deck ramps from +0.05 down to 0 over the last 0.5 m."""
    deck = kit.part("abut.deck", "stone_paving")
    deck.quad((-HW, -1.5, ZD), (HW, -1.5, ZD), (HW, 0, ZD), (-HW, 0, ZD), hint=(0, 0, 1))
    deck.quad((-HW, -2.0, 0.0), (HW, -2.0, 0.0), (HW, -1.5, ZD), (-HW, -1.5, ZD), hint=(0, 0.1, 1))
    fas = kit.part("abut.fascia", "stone")
    for s in (1, -1):
        fpoly(fas, s, [(-2.0, ZB), (0.0, ZB), (0.0, ZCOPE), (-2.0, ZCOPE)])
        coping(fas, s, -2.0, 0.0, skip=("py",))
    fas.face([(-xf(ZB), -2.0, ZB), (xf(ZB), -2.0, ZB), (xf(0.0), -2.0, 0.0), (-xf(0.0), -2.0, 0.0)], hint=(0, -1, 0))   # closing face
    par = kit.part("abut.parapet", "stone")
    li = kit.part("abut.lion", "stone")
    for s in (1, -1):
        stone_rails(par, s, -1.5, 0.0, skip_ends=("py", "ny"))
        stone_board(par, s, -0.62, 0.0, skip=("py",))
        stone_board(par, s, -1.20, -0.80)
        # pedestal centred on the parapet line, flush with the closing face
        boxm(li, s, HW - 0.72, HW + 0.06, -2.0, -1.28, -0.05, 0.12, skip=("nz",))
        boxm(li, s, HW - 0.64, HW - 0.02, -1.94, -1.34, 0.12, 0.56, skip=("nz", "pz"))
        boxm(li, s, HW - 0.70, HW + 0.04, -1.98, -1.30, 0.56, 0.66)
        lion(li, s * (HW - 0.34), -1.64, 0.66, -s * 0.17)


# ---------------------------------------------------------------------------------------------- wood bridge geometry
WH = 1.8             # half width of the deck (nominal width 3.6)
WPX = 1.72           # x of the rail posts


def wood_posts(kit, ys):
    rl = kit.part("span.rail", "wood_weathered")
    lash = kit.part("span.lash", "rope")
    for s in (1, -1):
        for y in ys:
            boxm(rl, s, WPX - 0.075, WPX + 0.075, y - 0.075, y + 0.075, -0.31, 1.06, skip=("nz", "pz"))
            hexa_sq(rl, s, WPX, y, 0.075, 0.075, 1.06, 0.035, 0.035, 1.14)
            for z in (0.88, 0.42):
                boxm(lash, s, WPX - 0.095, WPX + 0.095, y - 0.095, y + 0.095, z, z + 0.09, skip=("nz", "pz"))


def wood_rails(kit, y0, y1, skip=("ny", "py")):
    rl = kit.part("span.rail", "wood_weathered")
    for s in (1, -1):
        boxm(rl, s, WPX - 0.055, WPX + 0.055, y0, y1, 0.88, 0.97, skip=skip)
        boxm(rl, s, WPX - 0.055, WPX + 0.055, y0, y1, 0.42, 0.50, skip=skip)


def wood_beams(kit, y0, y1, skip=("ny", "py")):
    bm = kit.part("span.stringer", "wood_dark")
    for xc, w in ((1.0, 0.22), (-1.0, 0.22), (1.70, 0.16), (-1.70, 0.16)):
        bm.box(xc - w / 2, y0, -0.31, xc + w / 2, y1, -0.01, skip=skip)


def wood_span(kit):
    R = rng(7)
    deck = kit.part("span.deck", "wood_plank")
    for k in range(10):
        ya, yb = -2.0 + 0.4 * k + 0.015, -2.0 + 0.4 * (k + 1) - 0.015
        deck.box(-WH + R.uniform(-0.02, 0.0), ya, -0.01, WH + R.uniform(0.0, 0.02), yb, ZD + R.uniform(-0.004, 0.0))
    wood_beams(kit, -2.0, 2.0)
    pl = kit.part("span.piles", "wood_bark")
    fr = kit.part("span.frame", "wood_weathered")
    for x in (-1.0, 1.0):
        with pl.at(T(x, 0, 0), Ry(-0.025 * (1 if x > 0 else -1))):
            pl.cyl(0, 0, ZB, -0.50, 0.17, 0.15, n=8, caps=("nz",))
    fr.box(-1.78, -0.20, -0.55, 1.78, 0.20, -0.31)                      # cap beam
    for yb_ in (-0.215, 0.215):                                          # X cross brace on both sides of the bent
        for sg in (1, -1):
            with fr.at(T(0, yb_, -1.15), Ry(0.38 * sg)):
                fr.box(-1.0, -0.035, -0.07, 1.0, 0.035, 0.07, skip=("px", "nx"))
    wood_posts(kit, (-1.0, 1.0))
    wood_rails(kit, -2.0, 2.0)


def beam_wedge(p, x0, x1):
    """Stringer under the abutment apron: full height until y = -0.8, then rising to the ground at y = -1.5."""
    p.box(x0, -0.8, -0.31, x1, 0.0, -0.01, skip=("ny", "py"))
    p.hexa([(x0, -1.5, -0.12), (x1, -1.5, -0.12), (x1, -0.8, -0.31), (x0, -0.8, -0.31)],
           [(x0, -1.5, -0.06), (x1, -1.5, -0.06), (x1, -0.8, -0.01), (x0, -0.8, -0.01)], skip=("s2",))


def wood_abut(kit):
    """y in [-1.5, 0]; y = -1.5 is the free end. Plank apron slopes from +0.05 to 0 over the last 0.7 m."""
    R = rng(9)
    deck = kit.part("abut.deck", "wood_plank")
    for k in range(2):                              # flat part, same plank pitch as the span
        yb, ya = -0.4 * k - 0.015, -0.4 * (k + 1) + 0.015
        deck.box(-WH + R.uniform(-0.02, 0.0), ya, -0.01, WH + R.uniform(0.0, 0.02), yb, ZD)
    zt = lambda y: ZD + (y + 0.8) * (ZD / 0.7)      # apron top: 0.05 at y = -0.8, 0 at y = -1.5
    for ya, yb in ((-1.15, -0.815), (-1.5, -1.165)):
        x0, x1 = -WH + R.uniform(-0.02, 0.0), WH + R.uniform(0.0, 0.02)
        deck.hexa([(x0, ya, zt(ya) - 0.06), (x1, ya, zt(ya) - 0.06), (x1, yb, zt(yb) - 0.06), (x0, yb, zt(yb) - 0.06)],
                  [(x0, ya, zt(ya)), (x1, ya, zt(ya)), (x1, yb, zt(yb)), (x0, yb, zt(yb))])
    bm = kit.part("abut.stringer", "wood_dark")
    for xc, w in ((1.0, 0.22), (-1.0, 0.22), (1.70, 0.16), (-1.70, 0.16)):
        beam_wedge(bm, xc - w / 2, xc + w / 2)
    po = kit.part("abut.post", "wood_bark")
    with po.at(T(-WH, -1.44, 0.0), Ry(math.pi / 2)):                    # ground sill log
        po.cyl(0, 0, 0, 2 * WH, 0.13, 0.12, n=8)
    rl = kit.part("abut.rail", "wood_weathered")
    ls = kit.part("abut.lash", "rope")
    for s in (1, -1):
        yp = -1.30
        po.cyl(s * WPX, yp, -0.45, 1.46, 0.185, 0.16, n=8)                  # big end post
        po.cyl(s * WPX, yp, 1.46, 1.74, 0.17, 0.03, n=8)
        ls.cyl(s * WPX, yp, 1.18, 1.27, 0.195, 0.195, n=8)
        ls.cyl(s * WPX, yp, 0.30, 0.39, 0.195, 0.195, n=8)
        boxm(rl, s, WPX - 0.055, WPX + 0.055, yp, 0.0, 0.88, 0.97, skip=("py",))
        boxm(rl, s, WPX - 0.055, WPX + 0.055, yp, 0.0, 0.42, 0.50, skip=("py",))


# ---------------------------------------------------------------------------------------------- ambient occlusion along the bridge axis
def module_of(ob):
    return ob.name.split("__")[0].split(".")[0]


def bake_ao_mod(kit, nbr, rays=14, maxd=2.6, strength=0.7):
    """Like Kit.bake_ao, but per module: occluders = the module itself + the listed neighbours [(module, dy, rotz)] (joined modules shade alike)."""
    mods = {}
    for ob in kit.objs:
        mods.setdefault(module_of(ob), []).append(ob)
    geo = {}
    for m, obs in mods.items():
        vs, ps = [], []
        for ob in obs:
            me = ob.data
            me.calc_loop_triangles()
            mw = ob.matrix_world
            b = len(vs)
            vs += [mw @ v.co for v in me.vertices]
            ps += [tuple(b + i for i in t.vertices) for t in me.loop_triangles]
        geo[m] = (vs, ps)
    dirs = []
    for i in range(rays):
        u = (i + 0.5) / rays
        phi = i * 2.399963
        r = math.sqrt(u)
        dirs.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(1.0 - u)))
    for m, obs in mods.items():
        verts, polys = [], []
        for m2, dy, rz in [(m, 0.0, 0.0)] + nbr.get(m, []):
            M = T(0, dy, 0) @ Rz(rz)
            vs, ps = geo[m2]
            b = len(verts)
            verts += [M @ v for v in vs]
            polys += [tuple(b + i for i in q) for q in ps]
        bvh = BVHTree.FromPolygons(verts, polys, all_triangles=True)
        for ob in obs:
            me = ob.data
            mw = ob.matrix_world
            nm = mw.to_3x3().inverted().transposed()
            col = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
            vals, cache = [], {}
            for lp in me.loops:
                co = mw @ me.vertices[lp.vertex_index].co
                n = (nm @ lp.normal).normalized()
                key = (round(co.x, 3), round(co.y, 3), round(co.z, 3), round(n.x, 2), round(n.y, 2), round(n.z, 2))
                ao = cache.get(key)
                if ao is None:
                    t = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
                    t = n.cross(t).normalized()
                    b2 = n.cross(t)
                    o = co + n * 0.03
                    occ = 0.0
                    for dx, dy_, dz in dirs:
                        hit = bvh.ray_cast(o, t * dx + b2 * dy_ + n * dz, maxd)
                        if hit[0] is not None:
                            occ += 1.0 - (hit[3] / maxd) ** 0.8
                    ao = 1.0 - strength * occ / rays
                    ao *= 0.86 + 0.14 * smooth01((co.z + 0.1) / 1.6)
                    ao = max(0.12, min(1.0, ao))
                    cache[key] = ao
                vals += [ao, ao, ao, 1.0]
            col.data.foreach_set("color", vals)


def module_tris(kit):
    out = {}
    for ob in kit.objs:
        ob.data.calc_loop_triangles()
        out[module_of(ob)] = out.get(module_of(ob), 0) + len(ob.data.loop_triangles)
    return out


# ---------------------------------------------------------------------------------------------- previews
def river(yj):
    """Preview only: banks (z 0), sloped bank, river bed and a translucent water plane. Joints of the abutments are at y = +-yj."""
    sc = bpy.context.scene
    yl, yb = yj + 0.6, yj - 1.0
    W = 150.0
    P = [(-W, -W, 0), (W, -W, 0), (W, -yl, 0), (-W, -yl, 0),
         (-W, -yl, 0), (W, -yl, 0), (W, -yb, ZBED), (-W, -yb, ZBED),
         (-W, -yb, ZBED), (W, -yb, ZBED), (W, yb, ZBED), (-W, yb, ZBED),
         (-W, yb, ZBED), (W, yb, ZBED), (W, yl, 0), (-W, yl, 0),
         (-W, yl, 0), (W, yl, 0), (W, W, 0), (-W, W, 0)]
    me = bpy.data.meshes.new("ground")
    me.from_pydata(P, [], [tuple(range(i, i + 4)) for i in range(0, 20, 4)])
    g = bpy.data.objects.new("ground", me)
    sc.collection.objects.link(g)
    gm = bpy.data.materials.new("m_ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = tuple(c ** 2.2 for c in (0.30, 0.27, 0.16)) + (1,)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    g.data.materials.append(gm)
    wm = bpy.data.meshes.new("water")
    wm.from_pydata([(-W, -yl, ZW), (W, -yl, ZW), (W, yl, ZW), (-W, yl, ZW)], [], [(0, 1, 2, 3)])
    w = bpy.data.objects.new("water", wm)
    sc.collection.objects.link(w)
    mat = bpy.data.materials.new("m_water")
    mat.use_nodes = True
    mat.surface_render_method = "BLENDED"
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.04, 0.17, 0.26, 1)
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Alpha"].default_value = 0.55
    b.inputs["IOR"].default_value = 1.15
    w.data.materials.append(mat)
    return w


def show(kit, tag, yj, span_ys, rad, tgt, views, figs, dry_views=()):
    sc = bpy.context.scene
    created = place_copies(kit, "abut", (0, -yj, 0), 0.0) + place_copies(kit, "abut", (0, yj, 0), math.pi)
    for y in span_ys:
        created += place_copies(kit, "span", (0, y, 0), 0.0)
    water = river(yj)
    hs = [human(sc, x, y, ZD) for x, y in figs]
    render_views(kit, tag, views, tgt, rad, hide_originals=True)
    if dry_views:
        water.hide_render = True
        render_views(kit, tag, dry_views, tgt, rad, hide_originals=True)
    for c in created + hs + [water, bpy.data.objects["ground"]]:
        bpy.data.objects.remove(c)


def preview_stone(kit):
    show(kit, "bridge_stone", 12.0, (-8.0, 0.0, 8.0), 15.0, (0, 0, 0.4),
         [("side", 90, 3, 1.0), ("high", 52, 27, 0.95), ("deck", 0, 5, 0.62)],
         [(0.6, -1.0), (-0.8, -9.5)],
         dry_views=[("side_dry", 90, 3, 1.0), ("high_dry", 38, 12, 0.8)])


def preview_wood(kit):
    show(kit, "bridge_wood", 6.0, (-4.0, 0.0, 4.0), 7.6, (0, 0, 0.3),
         [("side", 90, 3, 1.0), ("high", 52, 27, 0.95), ("deck", 0, 6, 0.62)],
         [(0.3, -0.5), (-0.4, -4.8)],
         dry_views=[("side_dry", 90, 3, 1.0)])


# ---------------------------------------------------------------------------------------------- main
def build(name):
    kit = Kit("bridge_" + name)
    if name == "stone":
        stone_span(kit)
        stone_abut(kit)
        nbr = {"span": [("span", 8.0, 0.0), ("span", -8.0, 0.0)], "abut": [("span", 4.0, 0.0)]}
    else:
        wood_span(kit)
        wood_abut(kit)
        nbr = {"span": [("span", 4.0, 0.0), ("span", -4.0, 0.0)], "abut": [("span", 2.0, 0.0)]}
    kit.build_objects()
    bake_ao_mod(kit, nbr)
    kit.export()
    print("TRIS bridge_" + name, module_tris(kit))
    print("PARTS bridge_" + name, sorted(set(o.name.split("__")[0] for o in kit.objs)))
    return kit


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    prev = "--nopreview" not in args
    names = [a for a in args if not a.startswith("--")] or ["stone", "wood"]
    for nm in names:
        kit = build(nm)
        if prev:
            (preview_stone if nm == "stone" else preview_wood)(kit)


if __name__ == "__main__":
    main()

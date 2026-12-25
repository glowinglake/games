"""Siege engines: ladder, catapult (traction trebuchet), covered ram, siege tower. Z is forward (towards the enemy)."""
import math, random
from common import Kit, xf, V, lerp
import props
from props import Items


def wheel(k, c, r, th=0.1, spokes=10, solid=False):
    """Wheel with its axle along x, centre c."""
    wd, ir = k.t("wood_dark"), k.t("iron")
    x, y, z = c
    if solid:
        wd.cyl((x - th / 2, y, z), (x + th / 2, y, z), r, r, seg=16, grain="y")
        ir.cyl((x - th / 2 - 0.012, y, z), (x + th / 2 + 0.012, y, z), r + 0.02, r + 0.02, seg=16, caps=(False, False), grain="y")
        ir.cyl((x - th / 2 - 0.06, y, z), (x + th / 2 + 0.06, y, z), r * 0.2, r * 0.2, seg=8, grain="y")
        for i in range(6):
            a = 2 * math.pi * i / 6
            ir.beam((x + th / 2 + 0.012, y + math.cos(a) * r * 0.25, z + math.sin(a) * r * 0.25), (x + th / 2 + 0.012, y + math.cos(a) * r * 0.9, z + math.sin(a) * r * 0.9), 0.05, 0.012, up=(1, 0, 0))
        return
    for i in range(spokes):
        a = 2 * math.pi * i / spokes
        wd.beam((x, y + math.cos(a) * 0.1, z + math.sin(a) * 0.1), (x, y + math.cos(a) * r * 0.96, z + math.sin(a) * r * 0.96), 0.055, th * 0.7, up=(1, 0, 0))
        a2 = 2 * math.pi * (i + 1) / spokes
        p0 = (x, y + math.cos(a) * r, z + math.sin(a) * r)
        p1 = (x, y + math.cos(a2) * r, z + math.sin(a2) * r)
        wd.beam(p0, p1, 0.09, th, up=(1, 0, 0))
    ir.cyl((x - th / 2 - 0.01, y, z), (x + th / 2 + 0.01, y, z), r + 0.045, r + 0.045, seg=spokes * 2, caps=(False, False), grain="y")
    wd.cyl((x - th * 0.7, y, z), (x + th * 0.7, y, z), 0.11, 0.11, seg=8, grain="y")
    ir.cyl((x + th * 0.7, y, z), (x + th * 0.7 + 0.05, y, z), 0.07, 0.07, seg=8, grain="y")


def hide_panel(k, a, b, c, d, th=0.06):
    """Quad panel (hide) between four corner points as a thin slab."""
    lt = k.t("leather")
    A, B, C, D = V(a), V(b), V(c), V(d)
    return lt.loft([[A, B, C, D], [A + (B - A).cross(D - A).normalized() * th, B + (B - A).cross(D - A).normalized() * th, C + (B - A).cross(D - A).normalized() * th, D + (B - A).cross(D - A).normalized() * th]], closed=True, caps=(True, True))


# ======================================================================= ladder
def siege_ladder(k):
    """Upright ladder, foot at the origin, 6.5 m, hooks lean towards +z. The kit script tilts it about the foot."""
    wd, ir, rp = k.t("wood_dark"), k.t("iron"), k.t("rope")
    wb = k.t("wood_bark")
    L, W = 6.5, 0.75
    for sx in (-1, 1):
        wb.beam(V((sx * W / 2, 0.0, 0.0)), V((sx * W / 2, L, 0.0)), 0.09, 0.11, up=(0, 0, 1), taper=None)
        ir.cyl((sx * W / 2, 0.0, 0.0), (sx * W / 2, -0.06, 0.0), 0.06, 0.03, seg=6, grain="y")
        # hook: arm forward then a claw down
        ir.beam(V((sx * W / 2, L - 0.15, 0.06)), V((sx * W / 2, L + 0.05, 0.42)), 0.05, 0.08, up=(1, 0, 0))
        ir.beam(V((sx * W / 2, L + 0.05, 0.42)), V((sx * W / 2, L - 0.3, 0.5)), 0.05, 0.08, up=(1, 0, 0))
        ir.cyl((sx * W / 2, L - 0.3, 0.5), (sx * W / 2, L - 0.5, 0.5), 0.03, 0.0, seg=4, grain="y")
        ir.box((sx * W / 2, L - 0.2, 0.0), (0.12, 0.16, 0.16))
    n = 19
    for i in range(n):
        y = 0.35 + i * (L - 0.7) / (n - 1)
        wd.cyl((-W / 2 - 0.03, y, 0.0), (W / 2 + 0.03, y, 0.0), 0.027, 0.027, seg=6, grain="x")
        for sx in (-1, 1):
            if i % 3 == 0:
                rp.cyl((sx * W / 2, y - 0.02, 0.0), (sx * W / 2, y + 0.05, 0.0), 0.075, 0.075, seg=6, caps=(False, False), grain="y")
    # a rope tail hanging from the top
    rp.rope([V((0.0, L - 0.1, 0.0)), V((0.05, L - 1.4, -0.12)), V((-0.03, L - 2.6, -0.22))], r=0.018, seg=4)


# ======================================================================= catapult
def catapult(k):
    """Traction trebuchet on a wheeled frame. Arm parts (separate, pivot at the axle (0, AY, 0)): arm, pull, sling_a + stone (loaded), sling_b (resting)."""
    wd, wb, ir, wp, rp = k.t("wood_dark"), k.t("wood_bark"), k.t("iron"), k.t("wood_plank"), k.t("rope")
    AY = 3.6
    # base: skids, cross beams, deck planks
    for sx in (-1, 1):
        wd.beam(V((sx * 1.35, 0.78, -2.7)), V((sx * 1.35, 0.78, 2.7)), 0.3, 0.32)
    for z in (-2.3, -0.9, 0.9, 2.3):
        wd.beam(V((-1.6, 0.74, z)), V((1.6, 0.74, z)), 0.22, 0.24)
    for i in range(14):
        z = -2.5 + i * 0.385
        wp.box((0, 0.96, z), (2.5, 0.06, 0.34), grain="x")
    # axles and wheels (solid, iron shod)
    for z in (-1.7, 1.7):
        wd.beam(V((-1.75, 0.5, z)), V((1.75, 0.5, z)), 0.2, 0.2)
        for sx in (-1, 1):
            wheel(k, (sx * 1.8, 0.5, z), 0.5, 0.2, solid=True)
    # A-frames
    for sx in (-1, 1):
        for sz in (-1, 1):
            wb.beam(V((sx * 1.3, 0.99, sz * 1.65)), V((sx * 1.0, AY - 0.15, sz * 0.12)), 0.3, 0.3, up=(1, 0, 0))
        wd.beam(V((sx * 1.2, 1.75, -1.2)), V((sx * 1.2, 1.75, 1.2)), 0.16, 0.16)
        wd.beam(V((sx * 1.1, 2.55, -0.62)), V((sx * 1.1, 2.55, 0.62)), 0.14, 0.14)
        ir.box((sx * 1.0, AY - 0.05, 0.0), (0.42, 0.4, 0.48))
    wd.beam(V((-1.4, 1.2, -1.65)), V((1.4, 1.2, -1.65)), 0.18, 0.18)
    wd.beam(V((-1.4, 1.2, 1.65)), V((1.4, 1.2, 1.65)), 0.18, 0.18)
    # axle across the apex
    ir.cyl((-1.25, AY, 0.0), (1.25, AY, 0.0), 0.1, 0.1, seg=8, grain="x")
    for x in (-0.55, 0.55):
        ir.cyl((x, AY, 0.0), (x + 0.07, AY, 0.0), 0.15, 0.15, seg=8, grain="x")
    # ratchet post and windlass at the rear
    wd.cyl((-1.0, 1.0, -2.2), (-1.0, 1.9, -2.2), 0.1, 0.1, seg=6, grain="y")
    wd.cyl((1.0, 1.0, -2.2), (1.0, 1.9, -2.2), 0.1, 0.1, seg=6, grain="y")
    wd.cyl((-1.0, 1.7, -2.2), (1.0, 1.7, -2.2), 0.13, 0.13, seg=8, grain="x")
    for i in range(4):
        a = i * math.pi / 2 + 0.4
        wd.cyl((1.0, 1.7, -2.2), (1.15, 1.7 + math.cos(a) * 0.6, -2.2 + math.sin(a) * 0.6), 0.03, 0.03, seg=5, grain="y")
    # --- arm (pivot at the axle): modelled with the long end forward (+z), horizontal
    pv = (0.0, AY, 0.0)
    arm = k.mb("arm", "wood_dark", pivot=pv, grain="z")
    arm.push(xf(pv))
    LL, SL = 3.4, 1.5
    arm.beam(V((0, 0, -SL)), V((0, 0, 0)), 0.3, 0.3)
    arm.beam(V((0, 0, 0)), V((0, 0, LL)), 0.3, 0.3, taper=(0.5, 0.5))
    arm.box((0, 0, -SL - 0.12), (0.7, 0.2, 0.24))   # crossbar at the short end for the pull ropes
    arm.cyl((0, 0.0, LL), (0, 0.0, LL + 0.12), 0.07, 0.05, seg=6, grain="z")
    arm.pop()
    armi = k.mb("arm_iron", "iron", pivot=pv, grain="z")
    armi.push(xf(pv))
    for z in (-0.7, 0.0, 0.7, 1.6, 2.5):
        armi.box((0, 0, z), (0.34, 0.34, 0.07))
    armi.box((0, 0, LL + 0.02), (0.18, 0.18, 0.12))
    armi.pop()
    # pull ropes hanging from the short end (frame aligned with the world after the kit script counter-rotates)
    pull = k.mb("pull", "rope", pivot=(0, AY, -SL), grain="y")
    pull.push(xf((0, AY, -SL)))
    for i in range(7):
        x = -0.3 + 0.1 * i
        pull.rope([V((x, 0, -0.12)), V((x * 1.3, -0.9, -0.15 + 0.05 * math.sin(i))), V((x * 1.6, -1.8, -0.1))], r=0.022, seg=4)
    pull.pop()
    pullw = k.mb("pull_bar", "wood_dark", pivot=(0, AY, -SL), grain="x")
    pullw.push(xf((0, AY, -SL)))
    pullw.cyl((-0.65, -1.85, -0.1), (0.65, -1.85, -0.1), 0.05, 0.05, seg=6, grain="x")
    pullw.pop()
    # slings (frame aligned with the world, pivot at the arm tip)
    tip = (0.0, AY, LL + 0.1)
    sa = k.mb("sling_a", "leather", pivot=tip, grain="z", ao=False)
    sa.push(xf(tip))
    for sx in (-1, 1):
        sa.rope([V((sx * 0.04, 0, 0)), V((sx * 0.14, -0.2, -1.1)), V((sx * 0.22, -0.3, -2.1))], r=0.02, seg=4)
    sa.loft([[V((-0.24, -0.3, -2.05)), V((0.24, -0.3, -2.05)), V((0.26, -0.3, -2.55)), V((-0.26, -0.3, -2.55))], [V((-0.2, -0.45, -2.1)), V((0.2, -0.45, -2.1)), V((0.2, -0.45, -2.5)), V((-0.2, -0.45, -2.5))]], closed=True, caps=(False, True))
    sa.pop()
    stn = k.mb("stone", "stone_dark", pivot=tip, grain="y")
    stn.push(xf(tip))
    stn.ball((0.0, -0.2, -2.3), 0.3, seg=8, rings=4)
    stn.pop()
    sb = k.mb("sling_b", "leather", pivot=tip, grain="y", ao=False)
    sb.push(xf(tip))
    for sx in (-1, 1):
        sb.rope([V((sx * 0.04, 0, 0)), V((sx * 0.1, -1.0, 0.0)), V((sx * 0.2, -2.0, 0.0))], r=0.02, seg=4)
    sb.loft([[V((-0.22, -2.0, -0.2)), V((0.22, -2.0, -0.2)), V((0.22, -2.0, 0.2)), V((-0.22, -2.0, 0.2))], [V((-0.17, -2.25, -0.15)), V((0.17, -2.25, -0.15)), V((0.17, -2.25, 0.15)), V((-0.17, -2.25, 0.15))]], closed=True, caps=(False, True))
    sb.pop()
    # stone pile and a basket of stones beside it
    for i, (x, z) in enumerate(((-2.8, 1.5), (-2.5, 2.1), (-3.1, 2.0), (-2.7, 1.1))):
        k.t("stone_dark").ball((x, 0.28, z), 0.28, seg=7, rings=3)
    k.t("stone_dark").ball((-2.8, 0.65, 1.7), 0.26, seg=7, rings=3)
    k.anchor("fire", (0, AY, 0))
    k.anchor("fire_base", (0, 1.0, 0))
    k.anchor("axle", (0, AY, 0))
    k.anchor("tip", (0, AY, LL))


# ======================================================================= covered ram
def ram(k):
    wd, wb, ir, wp, lt, rp = k.t("wood_dark"), k.t("wood_bark"), k.t("iron"), k.t("wood_plank"), k.t("leather"), k.t("rope")
    # wheels and axles
    for z in (-2.3, 2.3):
        wd.beam(V((-1.9, 0.5, z)), V((1.9, 0.5, z)), 0.2, 0.2)
        for sx in (-1, 1):
            wheel(k, (sx * 1.78, 0.5, z), 0.5, 0.22, solid=True)
    # chassis
    for sx in (-1, 1):
        wd.beam(V((sx * 1.4, 0.88, -3.5)), V((sx * 1.4, 0.88, 3.5)), 0.3, 0.3)
    for z in (-3.4, -1.7, 0.0, 1.7, 3.4):
        wd.beam(V((-1.4, 0.82, z)), V((1.4, 0.82, z)), 0.24, 0.22)
    wp.box((0, 1.05, 0.0), (2.8, 0.06, 7.0), grain="z")
    # posts and side walls (plank wall + hide above)
    zs = [-3.4 + i * 1.36 for i in range(6)]
    H1, H2 = 2.0, 2.55
    for sx in (-1, 1):
        for z in zs:
            wb.beam(V((sx * 1.45, 1.05, z)), V((sx * 1.45, H2, z)), 0.2, 0.2, up=(1, 0, 0))
        wd.beam(V((sx * 1.45, H2, -3.5)), V((sx * 1.45, H2, 3.5)), 0.22, 0.24)
        wd.beam(V((sx * 1.45, 1.1, -3.5)), V((sx * 1.45, 1.1, 3.5)), 0.18, 0.2)
        wp.box((sx * 1.4, (1.1 + H1) / 2 + 0.05, 0.0), (0.1, H1 - 1.1, 7.0), grain="z")
        lt.box((sx * 1.4, (H1 + H2) / 2 + 0.03, 0.0), (0.12, H2 - H1, 7.0), grain="z")
        for z in zs:
            ir.box((sx * 1.48, H1 - 0.2, z), (0.03, 0.12, 0.12))
    # roof: gabled, hide covered, with rafters and a ridge beam
    ridge = 3.55
    for i in range(8):
        z = -3.5 + i * 1.0
        for sx in (-1, 1):
            wd.beam(V((sx * 1.62, H2, z)), V((0, ridge, z)), 0.14, 0.12)
    wd.beam(V((0, ridge + 0.06, -3.7)), V((0, ridge + 0.06, 3.7)), 0.24, 0.24)
    for sx in (-1, 1):
        # hide slope as a slab
        a0, a1 = V((sx * 1.7, H2 - 0.05, -3.7)), V((sx * 1.7, H2 - 0.05, 3.7))
        b0, b1 = V((0, ridge + 0.03, -3.7)), V((0, ridge + 0.03, 3.7))
        lt.loft([[a0, a1, b1, b0], [a0 + V((0, 0.07, 0)), a1 + V((0, 0.07, 0)), b1 + V((0, 0.07, 0)), b0 + V((0, 0.07, 0))]], closed=True, caps=(True, True))
    # gable rails front and back
    for z in (-3.7, 3.7):
        wd.beam(V((-1.55, H2, z)), V((1.55, H2, z)), 0.2, 0.2)
        wd.beam(V((-1.3, 1.1, z)), V((-1.3, H2, z)), 0.18, 0.18, up=(1, 0, 0))
        wd.beam(V((1.3, 1.1, z)), V((1.3, H2, z)), 0.18, 0.18, up=(1, 0, 0))
    # hanging ram: log with iron head, hung by two pairs of ropes from the ridge
    rb = k.mb("ram_log", "wood_bark", grain="z")
    yr = 1.95
    rb.cyl((0, yr, -3.6), (0, yr, 4.7), 0.3, 0.27, seg=10, grain="z")
    ri = k.mb("ram_iron", "iron", grain="z")
    ri.cyl((0, yr, 4.7), (0, yr, 5.25), 0.34, 0.2, seg=10, grain="z")
    ri.cyl((0, yr, 5.25), (0, yr, 5.6), 0.2, 0.0, seg=10, grain="z")
    for z in (4.0, 4.4, 4.8):
        ri.cyl((0, yr, z), (0, yr, z + 0.08), 0.35, 0.35, seg=10, caps=(False, False))
    for z in (-1.8, 2.2):
        for sx in (-1, 1):
            rp.rope([V((sx * 0.15, ridge, z)), V((sx * 0.3, yr + 0.28, z))], r=0.04, seg=4)
        rp.cyl((0, yr + 0.3, z - 0.05), (0, yr + 0.3, z + 0.05), 0.34, 0.34, seg=10, caps=(False, False))
    # fire-proof mud plaster look: small hide patches on the front posts, shield boards at the front corners
    for sx in (-1, 1):
        wd.beam(V((sx * 1.45, 1.1, 3.55)), V((sx * 0.4, H2, 3.8)), 0.14, 0.08, up=(1, 0, 0))
    k.anchor("fire_0", (0, 3.2, 0))
    k.anchor("fire_1", (0, 2.4, 3.0))
    k.anchor("fire_2", (0, 2.4, -3.0))


# ======================================================================= siege tower
def siege_tower(k):
    wd, wb, ir, wp, lt, rp, wr = k.t("wood_dark"), k.t("wood_bark"), k.t("iron"), k.t("wood_plank"), k.t("leather"), k.t("rope"), k.t("wood_red")
    bx0, bz0 = 2.1, 2.3       # half sizes at the base
    tx0, tz0 = 1.65, 1.75     # half sizes at the top deck
    ytop = 9.3

    def hx(y):
        return lerp(bx0, tx0, (y - 0.9) / (ytop - 0.9))

    def hz(y):
        return lerp(bz0, tz0, (y - 0.9) / (ytop - 0.9))

    # wheels (solid) and axles
    for z in (-1.8, 1.8):
        wd.beam(V((-2.6, 0.7, z)), V((2.6, 0.7, z)), 0.26, 0.26)
        for sx in (-1, 1):
            wheel(k, (sx * 2.5, 0.7, z), 0.7, 0.28, solid=True)
    # base frame
    for sx in (-1, 1):
        wd.beam(V((sx * bx0, 0.95, -bz0 - 0.2)), V((sx * bx0, 0.95, bz0 + 0.2)), 0.36, 0.36)
    for z in (-bz0, -1.1, 0.0, 1.1, bz0):
        wd.beam(V((-bx0, 0.95, z)), V((bx0, 0.95, z)), 0.3, 0.3)
    wp.box((0, 1.17, 0.0), (2 * bx0, 0.08, 2 * bz0), grain="z")
    # corner posts (tapered towards the top)
    for sx in (-1, 1):
        for sz in (-1, 1):
            wb.beam(V((sx * bx0, 1.1, sz * bz0)), V((sx * tx0, ytop, sz * tz0)), 0.38, 0.38, taper=None, up=(0, 0, 1) if sz > 0 else (0, 0, 1))
    # floors and horizontal beams at each level
    levels = [3.4, 5.9, 8.4]
    for y in levels + [ytop]:
        for sz in (-1, 1):
            wd.beam(V((-hx(y), y, sz * hz(y))), V((hx(y), y, sz * hz(y)), ), 0.26, 0.28)
        for sx in (-1, 1):
            wd.beam(V((sx * hx(y), y, -hz(y))), V((sx * hx(y), y, hz(y))), 0.26, 0.28)
    wp.box((0, ytop + 0.08, 0.0), (2 * tx0, 0.16, 2 * tz0), grain="z")
    # hide covers: sides and front/back, leaving a band of arrow slits per level
    bl = k.t("cloth_black", ao=False)
    bands = [(0.95, 3.35), (3.45, 5.85), (5.95, 8.35), (8.45, ytop)]
    for (ya, yb) in bands:
        for sx in (-1, 1):
            xa, xb = hx(ya), hx(yb)
            lt.loft([[V((sx * xa, ya + 0.04, -hz(ya) + 0.2)), V((sx * xa, ya + 0.04, hz(ya) - 0.2)), V((sx * xb, yb - 0.04, hz(yb) - 0.2)), V((sx * xb, yb - 0.04, -hz(yb) + 0.2))],
                     [V((sx * (xa + 0.07), ya + 0.04, -hz(ya) + 0.2)), V((sx * (xa + 0.07), ya + 0.04, hz(ya) - 0.2)), V((sx * (xb + 0.07), yb - 0.04, hz(yb) - 0.2)), V((sx * (xb + 0.07), yb - 0.04, -hz(yb) + 0.2))]], closed=True, caps=(True, True))
        for sz in (-1, 1):
            za, zb = hz(ya), hz(yb)
            lt.loft([[V((-hx(ya) + 0.2, ya + 0.04, sz * za)), V((hx(ya) - 0.2, ya + 0.04, sz * za)), V((hx(yb) - 0.2, yb - 0.04, sz * zb)), V((-hx(yb) + 0.2, yb - 0.04, sz * zb))],
                     [V((-hx(ya) + 0.2, ya + 0.04, sz * (za + 0.07))), V((hx(ya) - 0.2, ya + 0.04, sz * (za + 0.07))), V((hx(yb) - 0.2, yb - 0.04, sz * (zb + 0.07))), V((-hx(yb) + 0.2, yb - 0.04, sz * (zb + 0.07)))]], closed=True, caps=(True, True))
        # studs and slits
        for sx in (-1, 1):
            ym = (ya + yb) / 2
            for z in (-1.0, 0.0, 1.0):
                bl.box((sx * (hx(ym) + 0.08), ym + 0.35, z * 1.0), (0.03, 0.12, 0.5))
            for z in (-1.4, -0.7, 0.0, 0.7, 1.4):
                ir.ball((sx * (hx(ya + 0.3) + 0.1), ya + 0.3, z), 0.045, seg=5, rings=3)
        for sz in (-1, 1):
            ym = (ya + yb) / 2
            for x in (-0.9, 0.9):
                bl.box((x, ym + 0.35, sz * (hz(ym) + 0.08)), (0.5, 0.12, 0.03))
    # diagonal braces on the sides
    for sx in (-1, 1):
        for (ya, yb) in ((1.2, 3.3), (3.5, 5.8), (6.0, 8.3)):
            wd.beam(V((sx * (hx(ya) + 0.1), ya, -hz(ya) + 0.2)), V((sx * (hx(yb) + 0.1), yb, hz(yb) - 0.2)), 0.14, 0.1, up=(1, 0, 0))
            wd.beam(V((sx * (hx(ya) + 0.1), ya, hz(ya) - 0.2)), V((sx * (hx(yb) + 0.1), yb, -hz(yb) + 0.2)), 0.14, 0.1, up=(1, 0, 0))
    # rear ladder on the back face (-z)
    for sx in (-0.5, 0.5):
        wb.beam(V((sx, 0.95, -bz0 - 0.4)), V((sx, ytop + 0.8, -tz0 - 0.4)), 0.08, 0.1, up=(1, 0, 0))
    for i in range(24):
        y = 1.2 + i * 0.35
        z = -hz(y) - 0.4 - 0.0
        wd.cyl((-0.55, y, z), (0.55, y, z), 0.025, 0.025, seg=5, grain="x")
    # top platform parapet with merlons
    from ships import crenel_rect
    crenel_rect(k, -tx0, tx0, -tz0, tz0, ytop + 0.16, h=0.95, merlon=0.55, th=0.2, step=1.3, skip=[1])
    # front (+z) is the assault face: a hide-covered drawbridge ramp, raised
    br = k.mb("bridge", "leather", pivot=(0, ytop + 0.2, tz0 + 0.05), grain="x")
    bw = k.mb("bridge_frame", "wood_dark", pivot=(0, ytop + 0.2, tz0 + 0.05), grain="y")
    pv = (0, ytop + 0.2, tz0 + 0.05)
    br.push(xf(pv)); bw.push(xf(pv))
    BL, BW = 3.2, 2.6
    # modelled raised: stands vertical in front of the top deck, length BL up (+y), thickness along z
    br.loft([[V((-BW / 2, 0.02, 0.0)), V((BW / 2, 0.02, 0.0)), V((BW / 2, BL, 0.0)), V((-BW / 2, BL, 0.0))],
             [V((-BW / 2, 0.02, 0.1)), V((BW / 2, 0.02, 0.1)), V((BW / 2, BL, 0.1)), V((-BW / 2, BL, 0.1))]], closed=True, caps=(True, True))
    for sx in (-1, 1):
        bw.beam(V((sx * BW / 2, 0.0, 0.05)), V((sx * BW / 2, BL, 0.05)), 0.14, 0.2, up=(0, 0, 1))
    for i in range(6):
        y = 0.3 + i * 0.55
        bw.beam(V((-BW / 2, y, 0.16)), V((BW / 2, y, 0.16)), 0.09, 0.07)
    bw.beam(V((-BW / 2, 0.0, 0.05)), V((BW / 2, 0.0, 0.05)), 0.18, 0.2)
    br.pop(); bw.pop()
    # banner staff at the top rear
    wd.cyl((0, ytop + 0.16, -tz0 + 0.3), (0, ytop + 3.0, -tz0 + 0.3), 0.06, 0.04, seg=6, grain="y")
    k.t("bronze").cyl((0, ytop + 3.0, -tz0 + 0.3), (0, ytop + 3.35, -tz0 + 0.3), 0.05, 0.0, seg=6, grain="y")
    # water barrels tied to the side as fire protection
    for sx in (-1, 1):
        k.push(xf((sx * (bx0 - 0.1), 1.2, 1.0)))
        props.barrel(k, h=0.8, r=0.3)
        k.pop()
    k.anchor("fire_0", (0, 2.4, 0))
    k.anchor("fire_1", (0, 5.9, 0))
    k.anchor("fire_2", (0, 8.4, 0))
    k.anchor("flag", (0, ytop + 3.0, -tz0 + 0.3))
    k.anchor("bridge_hinge", pv)


KITS = {}


def run_ladder(layout=False):
    k = Kit("sg_ladder", ref=(1.3, 0, 0.0))
    siege_ladder(k)
    k.views = [("a", 30, 12), ("b", 90, 6), ("c", 215, 22)]
    return k


def run_catapult(layout=False):
    k = Kit("sg_catapult", ref=(3.3, 0, 0.0))
    catapult(k)
    return k


def run_ram(layout=False):
    k = Kit("sg_ram", ref=(3.0, 0, -4.4))
    ram(k)
    return k


def run_tower(layout=False):
    k = Kit("sg_siege_tower", ref=(3.8, 0, 0.0))
    siege_tower(k)
    return k


KITS.update({"ladder": run_ladder, "catapult": run_catapult, "ram": run_ram, "siege_tower": run_tower})

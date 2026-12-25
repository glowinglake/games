"""Camp things: tents (ridge, command, round), cart, wagon, haystack, chevaux-de-frise, stake line, palisade, wrecks."""
import math, random
from common import Kit, xf, V, lerp, smoothstep
import props
from props import Items
from engines import wheel
from ships import Hull, hull_skin, rope_coil, post_rope, stone_pile


def stake(k, x, z, h=0.3, r=0.03, tilt=(0, 0)):
    k.t("wood_dark").cyl((x - tilt[0], -0.05, z - tilt[1]), (x, h, z), r, r * 0.8, seg=5, grain="y")


def tent_profile(W, wh, rh):
    return [(-W / 2, 0.0), (-W / 2, wh), (-W / 4, (wh + rh) / 2 - 0.03), (0.0, rh), (W / 4, (wh + rh) / 2 - 0.03), (W / 2, wh), (W / 2, 0.0)]


def tent_body(m, W, L, wh, rh, z0=None, z1=None, n=8, sag=0.07):
    z0 = -L / 2 if z0 is None else z0
    z1 = L / 2 if z1 is None else z1
    prof = tent_profile(W, wh, rh)
    rings = []
    for j in range(n + 1):
        z = lerp(z0, z1, j / n)
        s = math.sin(math.pi * j / n)
        ring = []
        for i, (x, y) in enumerate(prof):
            yy, xx = y, x
            if i in (1, 5):
                yy -= sag * 0.7 * s
            if i in (2, 4):
                yy -= sag * 1.2 * s
            if i == 3:
                yy -= sag * 0.35 * s
            if i in (0, 6):
                xx += 0.0
            if i in (1, 2, 4, 5):
                xx += math.copysign(0.045 * s, x)
            ring.append(V((xx, yy, z)))
        rings.append(ring)
    m.loft(rings, closed=True, caps=(True, True), grain="x")
    return rings


def tent(it):
    """Ridge army tent: 3.6 x 4.8 m, ridge 2.45 m."""
    W, L, wh, rh = 3.6, 4.8, 1.15, 2.45
    canvas = it.named("canvas", "cloth_canvas", ao=True, grain="x")
    tent_body(canvas, W, L, wh, rh)
    wd, bl, rp = it.t("wood_dark"), it.t("cloth_black", ao=False), it.t("rope")
    # ridge pole and end poles
    wd.cyl((0, rh + 0.01, -L / 2 - 0.4), (0, rh + 0.01, L / 2 + 0.4), 0.045, 0.045, seg=6, grain="z")
    for z in (-L / 2 - 0.02, L / 2 + 0.02):
        wd.cyl((0, 0, z), (0, rh, z), 0.05, 0.045, seg=6, grain="y")
    it.t("bronze").ball((0, rh + 0.05, L / 2 + 0.42), 0.06, seg=6, rings=3)
    # door: dark opening with two tied-back flaps
    bl.box((0, 0.85, L / 2 + 0.015), (0.95, 1.7, 0.03))
    for sx in (-1, 1):
        cf = it.named("flap_%d" % (sx + 1), "cloth_canvas", ao=True, grain="y")
        cf.face([V((sx * 0.48, 0.0, L / 2 + 0.03)), V((sx * 0.48, 1.7, L / 2 + 0.03)), V((sx * 0.95, 1.1, L / 2 + 0.09)), V((sx * 0.95, 0.0, L / 2 + 0.09))], hint=V((0, 0, 1)))
        rp.rope([V((sx * 0.95, 0.9, L / 2 + 0.1)), V((sx * 1.05, 0.9, L / 2 + 0.16))], r=0.012, seg=3)
    # guy ropes and stakes
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = V((sx * W / 2, wh, sz * L / 2))
            b = V((sx * (W / 2 + 1.0), 0.0, sz * (L / 2 + 0.9)))
            rp.rope([a, b], r=0.011, seg=3)
            stake(it, b.x, b.z, 0.25, 0.028, (0.0, 0.0))
    for sz in (-1, 1):
        a = V((0, rh, sz * (L / 2 + 0.4)))
        b = V((0, 0.0, sz * (L / 2 + 1.9)))
        rp.rope([a, b], r=0.011, seg=3)
        stake(it, b.x, b.z, 0.25, 0.028)


def tent_big(it):
    """Command tent: 6.4 x 9 m, ridge 4.2 m, red valance, gold finials, porch with two poles, four pennant poles."""
    W, L, wh, rh = 6.4, 9.0, 1.95, 4.2
    canvas = it.named("canvas", "cloth_canvas", grain="x")
    tent_body(canvas, W, L, wh, rh, n=10, sag=0.12)
    wd, wr, bl, rp, gd = it.t("wood_dark"), it.t("wood_red"), it.t("cloth_black", ao=False), it.t("rope"), it.t("gold")
    rd = it.named("trim", "cloth_red", grain="x")
    # red hem band on the walls, valance teeth under the eaves
    for sx in (-1, 1):
        rd.box((sx * (W / 2 + 0.03), 0.18, 0.0), (0.05, 0.36, L + 0.02), grain="z")
        for i in range(int(L / 0.75)):
            z = -L / 2 + 0.375 + i * 0.75
            rd.face([V((sx * (W / 2 + 0.05), wh, z - 0.35)), V((sx * (W / 2 + 0.05), wh, z + 0.35)), V((sx * (W / 2 + 0.05), wh - 0.5, z))], hint=V((sx, 0, 0)))
    for sz in (-1, 1):
        rd.box((0, 0.18, sz * (L / 2 + 0.03)), (W + 0.02, 0.36, 0.05), grain="x")
    # ridge pole with gold finials
    wd.cyl((0, rh + 0.02, -L / 2 - 0.6), (0, rh + 0.02, L / 2 + 0.1), 0.07, 0.07, seg=8, grain="z")
    for z in (-L / 2 - 0.62, L / 2 + 0.12):
        gd.ball((0, rh + 0.05, z), 0.13, seg=8, rings=4)
    for z in (-L / 2, L / 2):
        wd.cyl((0, 0, z), (0, rh, z), 0.08, 0.07, seg=6, grain="y")
    # porch: two poles and two canvas slopes
    pz = L / 2 + 2.1
    for sx in (-1, 1):
        wr.cyl((sx * (W / 2 - 0.6), 0, pz), (sx * (W / 2 - 0.6), 2.4, pz), 0.08, 0.07, seg=8, grain="y")
        gd.cyl((sx * (W / 2 - 0.6), 2.4, pz), (sx * (W / 2 - 0.6), 2.55, pz), 0.09, 0.0, seg=8, grain="y")
    pc = it.named("porch", "cloth_canvas", grain="z")
    for sx in (-1, 1):
        a0, a1 = V((0, rh - 0.55, L / 2 - 0.1)), V((0, rh - 0.95, pz + 0.1))
        b0, b1 = V((sx * (W / 2 - 0.4), wh + 0.3, L / 2 - 0.1)), V((sx * (W / 2 - 0.6), 2.4, pz + 0.1))
        pc.loft([[a0, a1, b1, b0], [a0 + V((0, 0.06, 0)), a1 + V((0, 0.06, 0)), b1 + V((0, 0.06, 0)), b0 + V((0, 0.06, 0))]], closed=True, caps=(True, True))
    wd.beam(V((0, rh - 0.95, pz + 0.1)), V((0, rh - 0.55, L / 2 - 0.1)), 0.12, 0.12)
    # door opening under the porch
    bl.box((0, 1.1, L / 2 + 0.02), (1.7, 2.2, 0.04))
    for sx in (-1, 1):
        wr.beam(V((sx * 1.0, 0.0, L / 2 + 0.05)), V((sx * 1.0, 2.35, L / 2 + 0.05)), 0.16, 0.14, up=(0, 0, 1))
    wr.beam(V((-1.1, 2.3, L / 2 + 0.05)), V((1.1, 2.3, L / 2 + 0.05)), 0.18, 0.16)
    # carpet at the door
    it.named("carpet", "cloth_red", ao=False, grain="z").box((0, 0.015, L / 2 + 1.2), (1.5, 0.03, 2.4))
    # pennant poles around the tent
    for i, (x, z) in enumerate(((-W / 2 - 1.0, -L / 2 + 0.5), (W / 2 + 1.0, -L / 2 + 0.5), (-W / 2 - 1.0, L / 2 - 0.5), (W / 2 + 1.0, L / 2 - 0.5))):
        wd.cyl((x, 0, z), (x, 5.2, z), 0.055, 0.04, seg=6, grain="y")
        gd.cyl((x, 5.2, z), (x, 5.55, z), 0.05, 0.0, seg=6, grain="y")
        it.anchor("pennant_%d" % i, (x, 5.05, z))
    # guy ropes
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = V((sx * W / 2, wh, sz * L / 2))
            b = V((sx * (W / 2 + 1.7), 0.0, sz * (L / 2 + 1.4)))
            rp.rope([a, b], r=0.016, seg=3)
            stake(it, b.x, b.z, 0.3, 0.035)
    # a low table with a map? two stools outside
    for sx in (-1, 1):
        wd.box((sx * 1.5, 0.22, L / 2 + 1.0), (0.4, 0.44, 0.4))


def tent_round(it):
    """Felt tent (yurt-like), 5.8 m across, 3.3 m high, crown ring, door frame, rope bands."""
    R = 2.9
    seg = 16
    cv = it.named("canvas", "cloth_canvas", grain="y")
    prof = [(R, 0.0), (R, 0.55), (R, 1.45), (R * 1.03, 1.58), (R * 0.82, 1.95), (R * 0.58, 2.55), (R * 0.3, 3.05), (0.25, 3.3)]
    rings = [[V((math.cos(2 * math.pi * i / seg) * r * (1 + 0.01 * math.sin(i * 3.0)), y, math.sin(2 * math.pi * i / seg) * r * (1 + 0.01 * math.sin(i * 3.0)))) for i in range(seg)] for r, y in prof]
    cv.loft(rings, closed=True, caps=(False, True), grain="y")
    wd, wr, rp, bl = it.t("wood_dark"), it.t("wood_red"), it.t("rope"), it.t("cloth_black", ao=False)
    # crown ring and smoke hole spokes
    wd.cyl((0, 3.29, 0), (0, 3.4, 0), 0.34, 0.34, seg=12, caps=(False, False), grain="y")
    wd.cyl((0, 3.38, 0), (0, 3.42, 0), 0.36, 0.36, seg=12, caps=(False, False), grain="y")
    # door: frame and dark opening on +z
    bl.box((0, 0.85, R + 0.02), (1.0, 1.7, 0.05))
    for sx in (-1, 1):
        wr.beam(V((sx * 0.62, 0.0, R + 0.06)), V((sx * 0.62, 1.85, R + 0.06)), 0.16, 0.14, up=(0, 0, 1))
    wr.beam(V((-0.74, 1.82, R + 0.06)), V((0.74, 1.82, R + 0.06)), 0.18, 0.16)
    # rope bands around the wall and radial ropes over the roof
    for y, rr in ((0.45, R + 0.03), (1.0, R + 0.03), (1.5, R * 1.03 + 0.03)):
        rp.cyl((0, y - 0.04, 0), (0, y + 0.04, 0), rr, rr, seg=seg, caps=(False, False), grain="y")
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.2
        pts = [V((math.cos(a) * (r * 1.01 + 0.02), y + 0.02, math.sin(a) * (r * 1.01 + 0.02))) for r, y in prof[3:]]
        rp.rope(pts, r=0.018, seg=3)
    # guy loops and stakes
    for i in range(6):
        a = 2 * math.pi * i / 6 + 0.3
        a0 = V((math.cos(a) * R, 1.5, math.sin(a) * R))
        b = V((math.cos(a) * (R + 1.2), 0.0, math.sin(a) * (R + 1.2)))
        rp.rope([a0, b], r=0.012, seg=3)
        stake(it, b.x, b.z, 0.25, 0.03)
    # pennant on a short pole above the crown
    wd.cyl((0, 3.4, 0), (0, 4.6, 0), 0.04, 0.025, seg=5, grain="y")
    it.t("bronze").cyl((0, 4.6, 0), (0, 4.85, 0), 0.04, 0.0, seg=5, grain="y")
    it.anchor("pennant", (0, 4.4, 0))


# ======================================================================= cart and wagon
def cart(it):
    wd, wp, ir, rp, wb = it.t("wood_dark"), it.t("wood_plank"), it.t("iron"), it.t("rope"), it.t("wood_bark")
    wp.box((0, 0.97, 0.0), (1.5, 0.07, 2.1), grain="z")
    for sx in (-1, 1):
        wd.beam(V((sx * 0.7, 0.88, -1.1)), V((sx * 0.7, 0.88, 1.1)), 0.12, 0.12)
        wp.box((sx * 0.76, 1.25, 0.0), (0.06, 0.45, 2.1), grain="z")
        for z in (-1.0, 0.0, 1.0):
            wb.beam(V((sx * 0.79, 0.95, z)), V((sx * 0.79, 1.55, z)), 0.07, 0.07, up=(1, 0, 0))
        wd.beam(V((sx * 0.78, 1.5, -1.1)), V((sx * 0.78, 1.5, 1.1)), 0.09, 0.07)
    for sz in (-1, 1):
        wp.box((0, 1.22, sz * 1.04), (1.5, 0.4, 0.06), grain="x")
    wd.cyl((-1.05, 0.68, 0.1), (1.05, 0.68, 0.1), 0.06, 0.06, seg=6, grain="x")
    wd.beam(V((-0.78, 0.85, 0.1)), V((0.78, 0.85, 0.1)), 0.16, 0.1)
    # shafts resting on a prop
    for sx in (-1, 1):
        wb.beam(V((sx * 0.4, 0.95, -0.4)), V((sx * 0.4, 0.55, 3.2)), 0.1, 0.1, up=(0, 1, 0))
    wd.beam(V((-0.4, 0.55, 3.15)), V((0.4, 0.55, 3.15)), 0.09, 0.09)
    wb.cyl((0.0, 0.0, 3.0), (0.0, 0.5, 3.1), 0.045, 0.04, seg=5, grain="y")
    for side, name in ((-1, "wheell"), (1, "wheelr")):
        wi = Items(it.k, "%s-%s" % (it.name, name))
        wheel(wi, (side * 0.97, 0.68, 0.1), 0.68, 0.1, spokes=10)
    # load: sacks (own part prefix 'load')
    li = Items(it.k, "%s-load" % it.name)
    rn = random.Random(3)
    for i, (x, z, y) in enumerate(((-0.35, -0.55, 1.0), (0.35, -0.55, 1.0), (-0.35, 0.1, 1.0), (0.35, 0.1, 1.0), (0.0, -0.25, 1.45), (-0.2, 0.55, 1.0), (0.3, 0.7, 1.0))):
        it.push(xf((x, y, z), yaw=rn.uniform(0, 360)))
        props.sack(li, r=0.27, h=0.5)
        it.pop()
    it.anchor("fire", (0, 1.4, 0))


def wagon(it):
    """Covered supply wagon, two wheels, shafts without oxen."""
    wd, wp, ir, rp, wb, bam = it.t("wood_dark"), it.t("wood_plank"), it.t("iron"), it.t("rope"), it.t("wood_bark"), it.t("bamboo")
    wp.box((0, 1.15, 0.0), (1.95, 0.08, 3.6), grain="z")
    for sx in (-1, 1):
        wd.beam(V((sx * 0.9, 1.05, -1.9)), V((sx * 0.9, 1.05, 1.9)), 0.16, 0.14)
        wp.box((sx * 0.97, 1.45, 0.0), (0.06, 0.55, 3.6), grain="z")
        for z in (-1.7, -0.6, 0.6, 1.7):
            wb.beam(V((sx * 0.99, 1.15, z)), V((sx * 0.99, 2.0, z)), 0.08, 0.08, up=(1, 0, 0))
    wp.box((0, 1.45, -1.77), (1.95, 0.55, 0.06), grain="x")
    wd.cyl((-1.25, 0.9, -0.1), (1.25, 0.9, -0.1), 0.07, 0.07, seg=6, grain="x")
    wd.beam(V((-0.95, 1.02, -0.1)), V((0.95, 1.02, -0.1)), 0.2, 0.12)
    # arched hoops and the canvas cover
    cx = 0.0
    R = 0.98
    ycen = 1.75
    arcs = []
    hoop_z = [-1.75, -1.0, -0.25, 0.5, 1.25, 1.8]
    for z in hoop_z:
        arc = [V((math.cos(a) * R, ycen + math.sin(a) * 0.85, z)) for a in [math.pi * i / 10 for i in range(11)]]
        for a, b in zip(arc, arc[1:]):
            bam.beam(a, b, 0.05, 0.05)
    cv = it.named("canvas", "cloth_canvas", grain="z")
    z0, z1 = -1.85, 1.9
    rings = []
    for zz in [z0 + (z1 - z0) * j / 6 for j in range(7)]:
        o = [V((math.cos(a) * (R + 0.06), ycen + math.sin(a) * 0.91, zz)) for a in [math.pi * i / 10 for i in range(11)]]
        i_ = [V((math.cos(a) * (R + 0.02), ycen + math.sin(a) * 0.87, zz)) for a in [math.pi * i / 10 for i in range(11)]][::-1]
        rings.append(o + i_)
    rmid = R + 0.04

    def orient(c):
        d = V((c.x, c.y - ycen, 0))
        return d if V((c.x, (c.y - ycen) / 0.89, 0)).length > rmid else -d
    cv.loft(rings, closed=True, orient=orient, caps=(False, False))
    # shafts, yoke and prop
    for sx in (-1, 1):
        wb.beam(V((sx * 0.5, 1.05, -0.8)), V((sx * 0.5, 0.65, 3.5)), 0.11, 0.11, up=(0, 1, 0))
    wd.beam(V((-0.5, 0.65, 3.45)), V((0.5, 0.65, 3.45)), 0.1, 0.1)
    wb.cyl((0.0, 0.0, 3.2), (0.0, 0.6, 3.3), 0.05, 0.045, seg=5, grain="y")
    for side, name in ((-1, "wheell"), (1, "wheelr")):
        wi = Items(it.k, "%s-%s" % (it.name, name))
        wheel(wi, (side * 1.28, 0.9, -0.1), 0.9, 0.13, spokes=12)
    # water barrel strapped at the back and a rope coil
    it.push(xf((0.0, 1.19, -1.45)))
    props.barrel(it, h=0.8, r=0.3)
    it.pop()
    rope_coil(it, (0.0, 1.19, 1.4), 0.4, 3)
    it.anchor("fire", (0, 2.2, 0))


def haystack(it, seed=2):
    rn = random.Random(seed)
    th = it.t("thatch")
    seg = 12
    prof = [(1.65, 0.0), (1.7, 0.25), (1.55, 0.9), (1.2, 1.55), (0.75, 2.1), (0.3, 2.5), (0.0, 2.65)]
    rings = []
    ph = [rn.uniform(0, 6.28) for _ in range(4)]
    for r, y in prof:
        if r < 0.01:
            rings.append([V((0, y, 0))] * seg)
            continue
        rings.append([V((math.cos(2 * math.pi * i / seg) * r * (1 + 0.07 * math.sin(i * 1.7 + ph[0])), y, math.sin(2 * math.pi * i / seg) * r * (1 + 0.07 * math.sin(i * 2.3 + ph[1])))) for i in range(seg)])
    # last ring is the apex: build the lower rings as a loft, and the cap as a fan
    th.loft(rings[:-1], closed=True, caps=(True, False), grain="y")
    last = rings[-2]
    for i in range(seg):
        th.tri(last[i], last[(i + 1) % seg], V((0, 2.65, 0)), hint=V((last[i].x + last[(i + 1) % seg].x, 1.0, last[i].z + last[(i + 1) % seg].z)))
    it.t("wood_dark").cyl((0, 2.3, 0), (0, 3.1, 0), 0.05, 0.03, seg=5, grain="y")
    rp = it.t("rope")
    for y, r in ((0.7, 1.58), (1.3, 1.28)):
        rp.cyl((0, y - 0.03, 0), (0, y + 0.03, 0), r, r, seg=seg, caps=(False, False), grain="y")
    it.anchor("fire", (0, 1.2, 0))


# ======================================================================= obstacles
def cheval(it):
    """Chevaux-de-frise: central beam 2.4 m with crossed sharpened poles. Runs along x."""
    wb, wd = it.t("wood_bark"), it.t("wood_dark")
    wd.beam(V((-1.2, 0.62, 0.0)), V((1.2, 0.62, 0.0)), 0.15, 0.15)
    for i in range(6):
        x = -1.0 + i * 0.4
        a = i * math.pi / 3
        dy, dz = math.cos(a), math.sin(a)
        wb.cyl((x, 0.62 - dy * 0.95, -dz * 0.95), (x, 0.62 + dy * 0.95, dz * 0.95), 0.045, 0.045, seg=5, caps=(False, False), grain="y")
        for s in (-1, 1):
            tip = V((x, 0.62 + s * dy * 1.25, s * dz * 1.25))
            wd.cyl(V((x, 0.62 + s * dy * 0.95, s * dz * 0.95)), tip, 0.045, 0.0, seg=5, grain="y")
    for x in (-1.2, 1.2):
        it.t("iron").box((x, 0.62, 0.0), (0.04, 0.2, 0.2))


def stakes(it):
    """Staggered row of sharpened stakes leaning outward (+z), 2 m wide, bound by a rope."""
    wb, wd, rp = it.t("wood_bark"), it.t("wood_dark"), it.t("rope")
    for row in range(2):
        for i in range(7):
            x = -0.9 + i * 0.3 + row * 0.15
            z0 = -0.05 - row * 0.28
            wb.cyl((x, -0.05, z0), (x, 1.2, z0 + 0.75), 0.055, 0.04, seg=5, grain="y")
            wd.cyl((x, 1.2, z0 + 0.75), (x, 1.55, z0 + 0.95), 0.04, 0.0, seg=5, grain="y")
    wd.beam(V((-1.1, 0.35, -0.12)), V((1.1, 0.35, -0.12)), 0.1, 0.1)
    wd.beam(V((-1.1, 0.7, 0.04)), V((1.1, 0.7, 0.04)), 0.08, 0.08)
    rp.rope([V((-1.0, 0.6, 0.05)), V((1.0, 0.6, 0.05))], r=0.02, seg=4)


def palisade(it):
    """3 m palisade segment of sharpened logs, two rails, runs along x."""
    wb, wd = it.t("wood_bark"), it.t("wood_dark")
    rn = random.Random(6)
    for i in range(9):
        x = -1.33 + i * 0.333
        h = 3.2 + rn.uniform(-0.15, 0.25)
        r = 0.15 + rn.uniform(-0.01, 0.015)
        wb.cyl((x, -0.3, 0.0), (x + rn.uniform(-0.02, 0.02), h - 0.3, 0.0), r, r * 0.95, seg=5, caps=(False, False), grain="y")
        wd.cyl((x, h - 0.3, 0.0), (x, h + 0.25, 0.0), r * 0.95, 0.0, seg=5, caps=(False, False), grain="y")
    for y in (0.9, 2.1):
        wd.beam(V((-1.5, y, 0.2)), V((1.5, y, 0.2)), 0.12, 0.14)
    it.t("rope").cyl((-1.5, 0.9, 0.2), (-1.45, 0.9, 0.2), 0.1, 0.1, seg=5, caps=(False, False))


def palipost(it):
    """Taller gate or corner post with a rope collar and a bronze cap."""
    wb, wd, br, rp = it.t("wood_bark"), it.t("wood_dark"), it.t("bronze"), it.t("rope")
    wb.cyl((0, -0.4, 0), (0, 4.6, 0), 0.24, 0.2, seg=8, grain="y")
    br.cyl((0, 4.6, 0), (0, 4.9, 0), 0.22, 0.0, seg=8, grain="y")
    for y in (1.0, 3.6):
        rp.cyl((0, y - 0.07, 0), (0, y + 0.07, 0), 0.25, 0.25, seg=8, caps=(False, False), grain="y")
    wd.beam(V((0, 3.9, -0.3)), V((0, 3.9, 0.3)), 0.12, 0.12)


# ======================================================================= wrecks
def wreck_wagon(it):
    wd, wp, ch, rp = it.t("wood_dark"), it.t("wood_plank"), it.t("charred"), it.t("rope")
    # tilted bed on one wheel
    it.push(xf((0, 0.15, 0), pitch=0, roll=-14))
    ch.box((0, 0.55, 0), (1.7, 0.08, 3.0), grain="z")
    for sx in (-1, 1):
        wd.beam(V((sx * 0.8, 0.45, -1.5)), V((sx * 0.8, 0.45, 1.5)), 0.14, 0.14)
    ch.box((-0.84, 0.85, 0.2), (0.06, 0.55, 1.8), grain="z")
    ch.box((0.0, 0.8, -1.5), (1.7, 0.45, 0.06), grain="x")
    it.pop()
    wi = Items(it.k, "%s-wheel" % it.name)
    wheel(wi, (-0.95, 0.68, 0.1), 0.68, 0.1, spokes=10)
    # collapsed wheel on the ground with missing spokes
    wi2 = Items(it.k, "%s-wheelb" % it.name)
    it.push(xf((1.8, 0.04, 1.2), roll=82, yaw=20))
    wheel(wi2, (0, 0, 0), 0.68, 0.1, spokes=7)
    it.pop()
    # scattered planks, shafts, charred sacks
    rn = random.Random(5)
    for i in range(7):
        x, z = rn.uniform(-1.8, 2.2), rn.uniform(-1.8, 2.2)
        it.push(xf((x, 0.03 + 0.04 * (i % 2), z), yaw=rn.uniform(0, 180), roll=rn.uniform(-8, 8)))
        wp.box((0, 0.03, 0), (0.22, 0.05, rn.uniform(0.8, 1.7)), grain="z")
        it.pop()
    for sx in (-1, 1):
        ch.beam(V((sx * 0.4, 0.2, -2.0)), V((sx * 0.5, 0.05, -4.8)), 0.1, 0.1)
    for (x, z) in ((1.2, -0.5), (1.5, -1.1)):
        it.push(xf((x, 0.0, z), yaw=rn.uniform(0, 360)))
        props.sack(it, tint_trim="cloth_black")
        it.pop()
    it.anchor("fire", (0, 0.7, 0))


def wreck_ship(k):
    """Burnt ship on a shoal: keel, ribs, patches of planking, a snapped mast, torn sail rags. Waterline at y=0; built 14 m long."""
    H = Hull(14.0, 4.4, 1.0, 1.7, stern_ratio=0.8, stern_len=3.0, bow_start=2.0, tip=0.5, rise_bow=0.9, rise_stern=0.7, bot=0.6, keel_bow=1.0, keel_stern=0.7)
    rn = random.Random(12)
    ch, wd, rp, bl = k.t("charred"), k.t("wood_dark"), k.t("rope"), k.t("cloth_black")
    zs = H.stations(1.0, 0.7)
    # keel and stem/stern posts
    ch.beam(V((0, -H.draft + 0.1, -H.L / 2 + 0.6)), V((0, -H.draft + 0.05, H.L / 2 - 0.7)), 0.34, 0.3)
    # ribs, broken off at random heights (more at the sides)
    for i, z in enumerate(zs):
        if z in (zs[0], zs[-1]):
            continue
        for side in (-1, 1):
            ch_pts = H.chain(z)
            cut = rn.choice([3, 4, 5, 6, 6])
            pts = [V((side * x, y, z)) for x, y in ch_pts[:cut]]
            for a, b in zip(pts, pts[1:]):
                ch.beam(a, b, 0.2, 0.16)
        # floor beam across the bottom
        c0 = H.chain(z)[0]
        ch.beam(V((-c0[0], c0[1] + 0.05, z)), V((c0[0], c0[1] + 0.05, z)), 0.16, 0.14)
    # planking patches on the lower hull, a few strakes higher
    sk = k.t("hull")
    for side in (-1, 1):
        for lvl in range(1, 4):
            for a in range(len(zs) - 1):
                if rn.random() < (0.95 if lvl == 1 else 0.72 if lvl == 2 else 0.4):
                    z0, z1 = zs[a], zs[a + 1]
                    c0, c1 = H.chain(z0), H.chain(z1)
                    q = [V((side * c0[lvl - 1][0] * 1.01, c0[lvl - 1][1], z0)), V((side * c1[lvl - 1][0] * 1.01, c1[lvl - 1][1], z1)), V((side * c1[lvl][0] * 1.01, c1[lvl][1], z1)), V((side * c0[lvl][0] * 1.01, c0[lvl][1], z0))]
                    sk.face(q, hint=V((side, 0.0, 0.0)))
    # bottom planking
    for a in range(len(zs) - 1):
        c0, c1 = H.chain(zs[a]), H.chain(zs[a + 1])
        sk.face([V((-c0[0][0], c0[0][1], zs[a])), V((c0[0][0], c0[0][1], zs[a])), V((c1[0][0], c1[0][1], zs[a + 1])), V((-c1[0][0], c1[0][1], zs[a + 1]))], hint=V((0, -1, 0)))
    # deck remnants: a few beams and planks at the stern, bulwark stubs
    for i in range(5):
        z = -6.0 + i * 0.5
        ch.box((rn.uniform(-1.5, 1.5), H.deck_y(z) - 0.7, z), (rn.uniform(1.4, 2.6), 0.07, 0.4), grain="x")
    for side in (-1, 1):
        for z in (-5.5, -3.9, 4.5):
            ch.beam(V((side * (H.hb(z) - 0.15), H.deck_y(z) - 0.4, z)), V((side * (H.hb(z) - 0.15), H.deck_y(z) + rn.uniform(0.3, 1.0), z)), 0.16, 0.16)
    # snapped mast leaning, with a yard and rags
    ch.cyl((0.4, 0.2, 2.5), (1.2, 4.8, 2.9), 0.28, 0.2, seg=8, grain="y")
    ch.cyl((0.3, 4.0, 2.9), (-3.6, 3.4, 3.2), 0.1, 0.08, seg=6, grain="x")
    rags = k.t("cloth_black", ao=False)
    for i in range(3):
        x0 = -0.5 - i * 1.0
        rags.face([V((x0, 3.9 - 0.02 * i, 3.0)), V((x0 - 0.9, 3.7, 3.02)), V((x0 - 1.0, 2.2 - 0.3 * i, 3.05)), V((x0 + 0.1, 2.5 - 0.2 * i, 3.0))], hint=V((0, 0, 1)))
        rags.face([V((x0, 3.9 - 0.02 * i, 3.0)), V((x0 + 0.1, 2.5 - 0.2 * i, 3.0)), V((x0 - 1.0, 2.2 - 0.3 * i, 3.05)), V((x0 - 0.9, 3.7, 3.02))], hint=V((0, 0, -1)))
    # stem post stub, oar fragments
    ch.beam(V((0, -0.1, H.L / 2 - 0.6)), V((0.1, 2.0, H.L / 2 - 0.2)), 0.3, 0.3)
    for i in range(4):
        side = -1 if i % 2 else 1
        ch.cyl((side * 2.4, 0.1, -3.0 + i * 1.2), (side * 4.6, -0.5, -3.6 + i * 1.3), 0.045, 0.035, seg=5, grain="x")
    rp.rope([V((1.2, 4.7, 2.9)), V((2.1, 1.1, 1.0)), V((1.4, 0.3, 0.2))], r=0.03, seg=4)
    k.anchor("fire_0", (0.0, 0.6, -3.0))
    k.anchor("fire_1", (0.0, 0.6, 3.0))
    k.anchor("smoke_0", (0.5, 1.5, 0.0))


# ======================================================================= kits
KITS = {}

CAMP_ITEMS = [("tent", tent), ("tentbig", tent_big), ("tentround", tent_round), ("cart", cart), ("wagon", wagon), ("haystack", haystack),
              ("cheval", cheval), ("stakes", stakes), ("palisade", palisade), ("palipost", palipost), ("wreckwagon", wreck_wagon)]
CAMP_GROUPS = [("a", ["tent", "tentbig"]), ("b", ["tentround", "haystack", "cheval", "stakes"]), ("c", ["cart", "wagon", "wreckwagon"]), ("d", ["palisade", "palipost"])]
CAMP_WIDTH = {"tent": 6.0, "tentbig": 13.0, "tentround": 9.0, "cart": 4.5, "wagon": 5.5, "haystack": 5.0, "cheval": 3.5, "stakes": 3.0, "palisade": 4.0, "palipost": 2.0, "wreckwagon": 7.0}


def run_camp(layout=False, group=None):
    name = "sg_camp" if group is None else "sg_camp_" + group[0]
    k = Kit(name, ref=None)
    k.layout = layout
    for nm, fn in CAMP_ITEMS:
        if group is not None and nm not in group[1]:
            continue
        it = Items(k, nm)
        k.push(k.item_slot(CAMP_WIDTH.get(nm, 5.0)))
        fn(it)
        k.pop()
    if layout:
        k.ref = (k.cursor + 0.8, 0, 0.0)
        k.tight = True
        k.views = [("a", 30, 16), ("b", 0, 8), ("c", 160, 30)]
    return k


def run_wreck(layout=False):
    k = Kit("sg_wreck", ground="water", ref=(0.0, 1.0, 5.0))
    wreck_ship(k)
    k.views = [("a", 40, 20), ("b", 90, 6), ("c", 215, 30)]
    return k


KITS["camp"] = run_camp
KITS["wreck"] = run_wreck
PREVIEWS = {"camp": [(lambda g=g: run_camp(True, g)) for g in CAMP_GROUPS]}


# ======================================================================= camp layout preview (a Python copy of KitSiege._camp_layout, for LOOKING only)
def _h(s, i):
    M = (1 << 64) - 1

    def wrap(v):
        v &= M
        return v - (1 << 64) if v >= (1 << 63) else v
    x = wrap(wrap(s * 73856093) ^ wrap(i * 19349663) ^ 0x5bd1e995)
    x = wrap((x ^ (x >> 13)) * 1274126177)
    x = x ^ (x >> 16)
    return float(x & 0xFFFF) / 65535.0


def camp_layout(size=36.0, tents=None, round_=None, sd=1, palisade=False):
    half = size * 0.5
    n_tents = tents if tents is not None else max(4, int(size * size / 110.0))
    n_round = round_ if round_ is not None else int(n_tents / 5.0)
    items = [("tentbig", 0.0, half - 6.5, math.pi)]
    street = 3.4
    rows_max = max(1, int((size - 24.0) / 6.0) + 1)
    rows = min(rows_max, math.ceil(n_tents / 4.0))
    rs = 6.0 if rows <= 1 else min(9.0, max(6.0, (size - 24.0) / (rows - 1)))
    placed = 0
    door = []
    for r in range(rows):
        z = -half + 8.0 + r * rs
        for col in range(2):
            for side in (-1.0, 1.0):
                if placed >= n_tents:
                    break
                x = side * (street + 2.5 + col * 6.6)
                jx = (_h(sd, placed * 3 + 1) - 0.5) * 0.4
                jz = (_h(sd, placed * 3 + 2) - 0.5) * 0.6
                jy = (_h(sd, placed * 3 + 3) - 0.5) * 0.16
                face = -side * math.pi * 0.5 if col == 0 else side * math.pi * 0.5
                items.append(("tent", x + jx, z + jz, face + jy))
                if col == 0:
                    door.append((x + jx, z + jz, side))
                placed += 1
    for i in range(n_round):
        s2 = -1.0 if i % 2 == 0 else 1.0
        items.append(("tentround", s2 * (half - 6.0), half - 6.0 - math.floor(i / 2.0) * 8.0, 0.0))
    fz = -half + 5.0
    while fz < half - 10.0:
        items.append(("fire", 0.0, fz, 0.0))
        fz += 13.0
    items.append(("fire", 0.0, half - 11.5, 0.0))
    for bx, bz in ((-street - 0.8, -half + 2.0), (street + 0.8, -half + 2.0), (-3.4, half - 3.0), (3.4, half - 3.0)):
        items.append(("banner", bx, bz, 0.0))
    if door:
        nb = max(2, int(n_tents / 2.0))
        for i in range(nb):
            dx, dz, dsg = door[i % len(door)]
            items.append(("barrel" if _h(sd, 100 + i) < 0.55 else "crate", dx - dsg * 3.0, dz + 1.7 + _h(sd, 120 + i) * 0.8, _h(sd, 140 + i) * math.tau))
    if size >= 30.0:
        items.append(("cart", -(street + 4.5), half - 4.0, 0.3 + _h(sd, 150) * 0.4))
        items.append(("cart", street + 4.5, half - 4.5, -0.3 - _h(sd, 151) * 0.4))
        items.append(("haystack", half - 3.0, -half + 2.0, 0.0))
    ring = []
    rr = half + 5.0
    if palisade:
        n = max(12, round(math.tau * rr / 3.0))
        for k in range(n):
            a0, a1 = math.tau * k / n, math.tau * (k + 1) / n
            am = (a0 + a1) * 0.5
            d = (am - math.pi + math.pi) % math.tau - math.pi  # angle difference to the gate at pi
            d = ((am - math.pi) + math.pi) % math.tau - math.pi
            if abs(d) < 3.9 / rr:
                continue
            ring.append((rr * math.sin(a0), rr * math.cos(a0), rr * math.sin(a1), rr * math.cos(a1), am))
        for sg in (-1.0, 1.0):
            ga = math.pi + sg * 3.9 / rr
            items.append(("palipost", rr * math.sin(ga), rr * math.cos(ga), ga))
    return items, ring


def run_camp_layout(layout=False):
    k = Kit("sg_camp_layout", ref=(-4.0, 0, -22.0))
    k.layout = False
    items, ring = camp_layout(36.0, sd=5, palisade=True)
    fns = {"tent": tent, "tentbig": tent_big, "tentround": tent_round, "cart": cart, "haystack": haystack, "palipost": palipost}
    for kind, x, z, yaw in items:
        k.push(xf((x, 0, z), yaw=math.degrees(yaw)))
        it = Items(k, "%s_%d" % (kind, len(k.parts)))
        if kind in fns:
            fns[kind](it)
        elif kind == "fire":
            for i in range(3):
                k.push(xf((0, 0, 0), yaw=i * 60))
                props.log(it, L=1.3, r=0.12)
                k.pop()
        elif kind == "banner":
            props.banner_pole(it)
        elif kind == "barrel":
            props.barrel(it)
        elif kind == "crate":
            props.crate(it)
        k.pop()
    for i, (x0, z0, x1, z1, am) in enumerate(ring):
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
        ln = math.hypot(x1 - x0, z1 - z0)
        k.push(xf((mx, 0, mz), yaw=math.degrees(am) + 180, scale=(ln / 3.0, 1, 1)))
        palisade(Items(k, "pal%d" % i))
        k.pop()
    k.views = [("a", 215, 38, (0, 0, 0), 30), ("b", 0, 70, (0, 0, 0), 30), ("c", 90, 20, (0, 0, 0), 30)]
    return k


KITS["camp_layout"] = run_camp_layout

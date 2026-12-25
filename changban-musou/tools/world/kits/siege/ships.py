"""Ships and water things: warship (lou chuan), warship_small (mengchong), boat (sampan), boat_bridge module, pier module."""
import math, random
from mathutils import Vector, Matrix
from common import Kit, xf, V, lerp, smoothstep
import props
from props import Items


# ======================================================================= hull shape
class Hull:
    """Hull described by functions of z (stern -L/2 .. bow +L/2). Waterline at y = 0. Right side x>0."""

    def __init__(s, L, B, draft, free, stern_ratio=0.82, stern_len=7.0, bow_start=6.0, tip=0.9, rise_bow=1.0, rise_stern=1.0,
                 bot=0.62, keel_bow=1.25, keel_stern=1.0, bow_pow=2.4):
        s.L, s.B, s.draft, s.free = L, B, draft, free
        s.stern_ratio, s.stern_len, s.bow_start, s.tip = stern_ratio, stern_len, bow_start, tip
        s.rise_bow, s.rise_stern, s.bot, s.keel_bow, s.keel_stern, s.bow_pow = rise_bow, rise_stern, bot, keel_bow, keel_stern, bow_pow

    def hb(s, z):
        h = s.B / 2
        if z < -s.L / 2 + s.stern_len:
            t = (z + s.L / 2) / s.stern_len
            return lerp(h * s.stern_ratio, h, smoothstep(0, 1, t) ** 0.8)
        if z <= s.bow_start:
            return h
        t = min(1.0, (z - s.bow_start) / (s.L / 2 - s.bow_start))
        return s.tip + (h - s.tip) * math.sqrt(max(0.0, 1 - t ** s.bow_pow))

    def ykeel(s, z):
        u = max(0.0, (abs(z) - 0.25 * s.L) / (0.25 * s.L))
        return -s.draft + (s.keel_bow if z > 0 else s.keel_stern) * u * u

    def ysheer(s, z):
        u = max(0.0, (abs(z) - 0.6 * s.L / 2) / (0.4 * s.L / 2))
        return s.free + (s.rise_bow if z > 0 else s.rise_stern) * u * u

    def deck_y(s, z):
        return s.ysheer(z) - 0.12

    def chain(s, z):
        hb = s.hb(z)
        hbot = max(0.12, hb * s.bot)
        yk, ys = s.ykeel(z), s.ysheer(z)
        fh = [0.0, 0.1, 0.28, 0.5, 0.75, 1.0]
        xw = [0.0, 0.5, 0.82, 0.95, 1.0, 0.985]
        return [(hbot + (hb - hbot) * w, yk + (ys - yk) * f) for f, w in zip(fh, xw)]

    def x_at(s, z, y):
        ch = s.chain(z)
        if y <= ch[0][1]:
            return ch[0][0]
        for (x0, y0), (x1, y1) in zip(ch, ch[1:]):
            if y0 <= y <= y1:
                return lerp(x0, x1, (y - y0) / max(1e-6, y1 - y0))
        return ch[-1][0]

    def stations(s, step_mid=2.0, step_bow=1.0):
        zs = []
        z = -s.L / 2
        while z < s.bow_start - 1e-6:
            zs.append(z)
            z += step_mid
        z = s.bow_start
        while z < s.L / 2 - 1e-6:
            zs.append(z)
            z += step_bow
        zs.append(s.L / 2)
        return zs

    def ring(s, z):
        ch = s.chain(z)
        return [V((-x, y, z)) for x, y in reversed(ch)] + [V((x, y, z)) for x, y in ch]


# ======================================================================= generic ship parts
def hull_skin(k, H, trim="hull", step_mid=2.0, step_bow=1.0, bottom_trim=None):
    m = k.t(trim)
    zs = H.stations(step_mid, step_bow)
    rings = [H.ring(z) for z in zs]
    ymid = 0.5 * (-H.draft + H.free)
    m.loft(rings, closed=False, orient=lambda c: V((c.x, c.y - ymid, 0)), grain="z")
    m.face(list(rings[0]), hint=(0, 0, -1))
    m.face(list(rings[-1]), hint=(0, 0, 1))
    return zs


def deck_surface(k, H, trim="wood_plank", inset=0.14, y_off=0.0, z0=None, z1=None):
    m = k.t(trim)
    zs = [z for z in H.stations(1.0, 1.0) if (z0 is None or z >= z0 - 1e-6) and (z1 is None or z <= z1 + 1e-6)]
    rings = []
    for z in zs:
        w = H.hb(z) - inset
        y = H.deck_y(z) + y_off
        rings.append([V((-w, y, z)), V((w, y, z))])
    m.loft(rings, closed=False, orient=lambda c: V((0, 1, 0)), grain="z")


def wale(k, H, y_of_z, th, off, z0, z1, trim="wood_dark", step=1.0):
    """Raised band along both sides at height y(z), vertical thickness th, standing off the planking by `off`."""
    m = k.t(trim)
    zs = [z for z in H.stations(step, 1.0) if z0 - 1e-6 <= z <= z1 + 1e-6]
    for side in (-1, 1):
        rings = []
        for z in zs:
            y = y_of_z(z)
            xa = H.x_at(z, y - th / 2)
            xb = H.x_at(z, y + th / 2)
            rings.append([V((side * xa, y - th / 2, z)), V((side * (xa + off), y - th / 2, z)), V((side * (xb + off), y + th / 2, z)), V((side * xb, y + th / 2, z))])
        m.loft(rings, closed=True, caps=(True, True), grain="z")


def side_pts(H, z0, z1, step, inset, y_extra=0.0):
    n = max(1, int(round(abs(z1 - z0) / step)))
    out = []
    for i in range(n + 1):
        z = lerp(z0, z1, i / n)
        out.append((H.hb(z) - inset, H.deck_y(z) + y_extra, z))
    return out


def screen(k, H, z0, z1, h=0.95, merlon=0.55, inset=0.16, th=0.16, step=1.4, slits=True, y_extra=0.0):
    """Crenellated arrow screen along both sides: a wall panel h high with a merlon on every segment."""
    w = k.t("wood_plank")
    bl = k.t("cloth_black", ao=False)
    cap = k.t("wood_dark")
    for side in (-1, 1):
        pts = side_pts(H, z0, z1, step, inset, y_extra)
        for (x0, y0, za), (x1, y1, zb) in zip(pts, pts[1:]):
            a = V((side * x0, y0 + h / 2, za))
            b = V((side * x1, y1 + h / 2, zb))
            w.beam(a, b, th, h)
            c = (a + b) * 0.5 + V((0, h / 2 + merlon / 2, 0))
            ln = (b - a).length
            d = (b - a).normalized()
            w.beam(c - d * ln * 0.31, c + d * ln * 0.31, th + 0.03, merlon)
            if slits:
                sc = (a + b) * 0.5 + V((side * (th / 2 + 0.01), -0.02, 0))
                bl.box(sc, (0.03, 0.36, 0.08))
        # rail cap under the merlons
        for (x0, y0, za), (x1, y1, zb) in zip(pts, pts[1:]):
            cap.beam(V((side * x0, y0 + h, za)), V((side * x1, y1 + h, zb)), th + 0.06, 0.06)


def oar(k, base, tip, blade_len=1.3, blade_w=0.28):
    w = k.t("wood_plank")
    d = k.t("wood_dark")
    base, tip = V(base), V(tip)
    ax = (tip - base).normalized()
    shaft_end = tip - ax * blade_len
    w.cyl(base, shaft_end, 0.05, 0.035, seg=5, caps=(True, False), grain="z")
    d.beam(shaft_end, tip, blade_w, 0.03, up=(0, 1, 0))
    k.t("rope").cyl(base + ax * 1.3, base + ax * 1.4, 0.06, 0.06, seg=5, caps=(False, False))


def oar_ports(k, H, zs, y, oars=True, seed=5, reach=3.6):
    d = k.t("wood_dark")
    bl = k.t("cloth_black", ao=False)
    rn = random.Random(seed)
    for side in (-1, 1):
        for z in zs:
            x = H.x_at(z, y)
            fw, fh = 0.5, 0.38
            for (cz, cy, sz, sy) in ((0, fh / 2, fw + 0.12, 0.07), (0, -fh / 2, fw + 0.12, 0.07), (-fw / 2, 0, 0.07, fh), (fw / 2, 0, 0.07, fh)):
                d.box((side * (x + 0.02), y + cy, z + cz), (0.11, sy, sz), grain="z")
            bl.box((side * (x + 0.005), y, z), (0.03, fh - 0.04, fw - 0.04))
            if oars:
                a = math.radians(-20 + rn.uniform(-7, 7))
                back = math.radians(rn.uniform(10, 24))
                tip = V((side * (x + reach * math.cos(a)), y + reach * math.sin(a), z - reach * math.sin(back) * 0.6))
                base = V((side * (x - 0.9), y + 0.4, z + 0.15))
                oar(k, base, tip)


def post_rope(k, a, b, r=0.022, sag=0.0):
    k.t("rope").rope([a, b], r=r, seg=4, sag=sag)


def hip_roof(k, trim, cx, y, cz, hx, hz, rise, curve=1.6, upturn=0.5, ridge_half=None, m=4, n=5, fascia=0.2, fascia_trim="wood_red", cap_trim="roof_tile"):
    """Chinese hip roof: eave rectangle hx x hz (half sizes) at height y, ridge at y+rise, concave slope and upturned corners."""
    rm = ridge_half if ridge_half is not None else max(0.2, hz - hx)
    tm = k.t(trim)
    rings = []
    for j in range(n + 1):
        v = j / n * 0.985
        ex, ez = hx * (1 - v), rm + (hz - rm) * (1 - v)
        ring = []
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for c in range(4):
            (ax, az), (bx, bz) = corners[c], corners[(c + 1) % 4]
            for i in range(m):
                t = i / m
                px, pz = lerp(ax, bx, t), lerp(az, bz, t)
                x, z = px * ex, pz * ez
                prox = (abs(px) * abs(pz)) ** 1.5
                yy = y + rise * v ** curve + upturn * (1 - v) ** 2 * prox
                ring.append(V((cx + x, yy, cz + z)))
        rings.append(ring)
    tm.loft(rings, closed=True, caps=(False, True), grain="x")
    # fascia board under the eave
    fr = k.t(fascia_trim)
    r0 = rings[0]
    lower = [V((p.x, p.y - fascia, p.z)) for p in r0]
    fr.loft([r0, lower], closed=True, grain="x")
    # ridge cap
    cp = k.t(cap_trim)
    yr = y + rise * (0.985 ** curve)
    cp.beam(V((cx, yr + 0.05, cz - rm - 0.15)), V((cx, yr + 0.05, cz + rm + 0.15)), 0.3, 0.2)
    cp.box((cx, yr + 0.2, cz - rm - 0.15), (0.2, 0.3, 0.2))
    cp.box((cx, yr + 0.2, cz + rm + 0.15), (0.2, 0.3, 0.2))


def crenel_rect(k, x0, x1, z0, z1, y, h=0.8, merlon=0.5, th=0.18, step=1.3, skip=None):
    """Crenellated parapet around a rectangle (platform edge)."""
    w = k.t("wood_plank")
    cap = k.t("wood_dark")
    edges = [((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))]
    for ei, ((ax, az), (bx, bz)) in enumerate(edges):
        if skip is not None and ei in skip:
            continue
        L = math.hypot(bx - ax, bz - az)
        nseg = max(1, int(round(L / step)))
        for i in range(nseg):
            a = V((lerp(ax, bx, i / nseg), y + h / 2, lerp(az, bz, i / nseg)))
            b = V((lerp(ax, bx, (i + 1) / nseg), y + h / 2, lerp(az, bz, (i + 1) / nseg)))
            w.beam(a, b, th, h)
            c = (a + b) * 0.5 + V((0, h / 2 + merlon / 2, 0))
            d = (b - a).normalized()
            ln = (b - a).length
            w.beam(c - d * ln * 0.3, c + d * ln * 0.3, th + 0.03, merlon)
        cap.beam(V((ax, y + h, az)), V((bx, y + h, bz)), th + 0.06, 0.06)


def window(k, c, normal_sign, axis, w=1.0, h=0.9):
    """Shuttered window on a wall: c = centre on the wall plane (outer face). axis 'x': wall normal along x; 'z': along z."""
    d = k.t("wood_dark")
    r = k.t("wood_red")
    bl = k.t("cloth_black", ao=False)
    c = V(c)
    if axis == "x":
        n = V((normal_sign, 0, 0))
        t = V((0, 0, 1))
    else:
        n = V((0, 0, normal_sign))
        t = V((1, 0, 0))
    bl.beam(c + n * 0.02 - t * w / 2, c + n * 0.02 + t * w / 2, 0.03, h, up=(0, 1, 0))
    for sgn in (-1, 1):
        d.beam(c + n * 0.05 + t * sgn * (w / 2 + 0.04) - V((0, h / 2, 0)), c + n * 0.05 + t * sgn * (w / 2 + 0.04) + V((0, h / 2, 0)), 0.09, 0.07, up=(0, 0, 1) if axis == "x" else (1, 0, 0))
    for sgn in (-1, 1):
        d.beam(c + n * 0.05 + V((0, sgn * (h / 2 + 0.04), 0)) - t * (w / 2 + 0.08), c + n * 0.05 + V((0, sgn * (h / 2 + 0.04), 0)) + t * (w / 2 + 0.08), 0.09, 0.07, up=(0, 1, 0))
    # open shutter leaves, swung out about 65 degrees
    for sgn in (-1, 1):
        hinge = c + t * sgn * (w / 2 + 0.06) + n * 0.07
        out = (n * math.cos(math.radians(65)) + t * sgn * math.sin(math.radians(65)))
        r.beam(hinge, hinge + out * (w / 2 - 0.02) + V((0, 0, 0)), 0.04, h - 0.06, up=(0, 1, 0))


# ======================================================================= masts and sails
def sail_geometry(k, name, pivot, W, Hs, yaw_deg, lead=0.8, camber=0.5, nbat=11, patches=10, seed=1):
    """Batten sail hung from the yard, local frame x=0 at the mast, yawed about the mast. Vertex alpha = flutter weight.
    Parts: <name> (cloth), <name>_p1 and <name>_p2 (patches, darker and lighter), <name>_b (battens). All share one pivot and one trim."""
    rn = random.Random(seed)
    top = pivot[1]
    sm = k.mb(name, "sail", pivot=pivot, ao=False, occ=False, grain="x")
    p1 = k.mb(name + "_p1", "sail", pivot=pivot, ao=False, occ=False, grain="x", tint=(0.62, 0.50, 0.40))
    p2 = k.mb(name + "_p2", "sail", pivot=pivot, ao=False, occ=False, grain="x", tint=(1.12, 1.08, 1.0))
    bt = k.mb(name + "_b", "sail", pivot=pivot, ao=False, occ=False, grain="x", tint=(0.55, 0.38, 0.22))
    mbs = (sm, p1, p2, bt)
    for m in mbs:
        m.push(xf((pivot[0], 0, pivot[2]), yaw=yaw_deg))

    def pt(u, v, off=0.0):
        return V((-lead + u * W, top - v * Hs, camber * math.sin(math.pi * u) * (0.55 + 0.45 * v) + off))

    sm.grid(lambda u, v: pt(u, v), 14, 12, flip=True, uvfn=lambda u, v: (-lead + u * W, v * Hs))
    for i in range(patches):
        u0, v0 = rn.uniform(0.08, 0.8), rn.uniform(0.05, 0.85)
        du, dv = rn.uniform(0.08, 0.16), rn.uniform(0.06, 0.12)
        tgt = p1 if i % 3 else p2
        tgt.face([pt(u0, v0, -0.02), pt(u0 + du, v0, -0.02), pt(u0 + du, v0 + dv, -0.02), pt(u0, v0 + dv, -0.02)], hint=V((0, 0, -1)),
                 uv=[(u0 * W, v0 * Hs), ((u0 + du) * W, v0 * Hs), ((u0 + du) * W, (v0 + dv) * Hs), (u0 * W, (v0 + dv) * Hs)])
        # stitching border: thin darker frame around some patches
    for i in range(nbat + 1):
        v = i / nbat
        for j in range(6):
            bt.beam(pt(j / 6, v, 0.04), pt((j + 1) / 6, v, 0.04), 0.07, 0.09, up=(0, 1, 0))
    for m in mbs:
        m.pop()
    a = math.radians(yaw_deg)

    def alpha(co):
        x, z = co.x - pivot[0], co.z - pivot[2]
        xl = x * math.cos(a) - z * math.sin(a)
        u = (xl + lead) / W
        v = (top - co.y) / Hs
        return max(0.0, min(1.0, (0.2 + 0.8 * max(0.0, u)) * max(0.0, min(1.0, v * 1.3 + 0.05))))
    for m in mbs:
        m.alpha_fn = alpha
    return sm


def mast(k, x, z, y0, y1, r0=0.34, r1=0.2):
    w = k.t("wood_dark")
    ir = k.t("iron")
    w.cyl((x, y0, z), (x, y1, z), r0, r1, seg=10, grain="y")
    for yy in (y0 + 0.3, y0 + 1.2, y0 + 2.8):
        f = (yy - y0) / (y1 - y0)
        rr = lerp(r0, r1, f) + 0.03
        ir.cyl((x, yy, z), (x, yy + 0.18, z), rr, rr, seg=10, caps=(False, False))
    ir.cyl((x, y1, z), (x, y1 + 0.25, z), r1 + 0.05, r1 + 0.03, seg=10, grain="y")
    w.cyl((x, y1 + 0.25, z), (x, y1 + 1.7, z), 0.04, 0.025, seg=6, grain="y")
    k.t("bronze").cyl((x, y1 + 1.7, z), (x, y1 + 2.0, z), 0.045, 0.0, seg=6, grain="y")


def yard(k, name, pivot, length, r=0.11, yaw_deg=0.0):
    ym = k.mb(name, "wood_dark", pivot=pivot, grain="x")
    ym.push(xf(pivot, yaw=yaw_deg))
    ym.cyl((-length * 0.2, 0, 0), (length * 0.8, 0, 0), r, r * 0.8, seg=7, grain="x")
    ym.pop()
    return ym


def lantern_at(k, p, r=0.2, h=0.34):
    props.lantern(k, p, r=r, h=h)


def hang_shield(k, c, side, r=0.4, trim="wood_red"):
    """Round shield hung on the outside of a screen (axis along x, facing outwards)."""
    seg = 10
    cx, cy, cz = c
    rings = []
    for rho, dome in ((r, 0.0), (r * 0.62, 0.045), (r * 0.26, 0.085)):
        rings.append([V((cx + side * dome, cy + math.cos(2 * math.pi * i / seg) * rho, cz + math.sin(2 * math.pi * i / seg) * rho)) for i in range(seg)])
    k.t(trim).loft(rings, closed=True, caps=(False, True), grain="z")
    k.t("iron").ball((cx + side * 0.1, cy, cz), 0.07, seg=6, rings=3, squash=(0.6, 1, 1))
    k.t("iron").cyl((cx, cy, cz), (cx + side * 0.012, cy, cz), r * 1.0, r * 1.0, seg=seg, caps=(False, False), grain="z")


def hanging_shields(k, H, z0, z1, step=1.4, inset=0.16, h=0.95):
    for side in (-1, 1):
        pts = side_pts(H, z0, z1, step, inset)
        for n, ((x0, y0, za), (x1, y1, zb)) in enumerate(zip(pts, pts[1:])):
            zc = (za + zb) * 0.5
            xc = (x0 + x1) * 0.5 + 0.1
            hang_shield(k, (side * xc, (y0 + y1) * 0.5 + h * 0.5, zc), side, 0.4, "wood_red" if n % 2 == 0 else "wood_dark")


def dougong(k, x, y, z, w=0.4):
    """Stepped bracket set under an eave: block, cross arm, upper block."""
    wr, wd = k.t("wood_red"), k.t("wood_dark")
    wd.box((x, y - 0.07, z), (w * 0.9, 0.14, w * 0.9))
    wr.box((x, y - 0.2, z), (w * 0.5, 0.12, w * 2.2))
    wr.box((x, y - 0.2, z), (w * 2.2, 0.12, w * 0.5))
    wd.box((x, y - 0.32, z), (w * 1.0, 0.12, w * 1.0))


def ratlines(k, a0, b0, a1, b1, n=6):
    """Horizontal ratlines between two shrouds (each a pair of points: top, bottom)."""
    for i in range(1, n + 1):
        t = i / (n + 1)
        post_rope(k, V(a0).lerp(V(b0), t), V(a1).lerp(V(b1), t), r=0.012)


def deck_ladder(k, x, y0, y1, z, side):
    wd = k.t("wood_dark")
    for dz in (-0.3, 0.3):
        wd.beam(V((x, y0, z + dz)), V((x - side * 0.25, y1, z + dz)), 0.07, 0.08, up=(1, 0, 0))
    n = int((y1 - y0) / 0.33)
    for i in range(n):
        t = (i + 0.7) / (n + 0.4)
        wd.cyl((x - side * 0.25 * t, y0 + (y1 - y0) * t, z - 0.3), (x - side * 0.25 * t, y0 + (y1 - y0) * t, z + 0.3), 0.025, 0.025, seg=5, grain="z")


# ======================================================================= warship
def warship(k):
    H = Hull(40.0, 9.0, 1.35, 2.4, stern_ratio=0.82, stern_len=7.0, bow_start=6.0, tip=0.9, rise_bow=1.05, rise_stern=1.0)
    rn = random.Random(11)
    # ---- hull and wales
    hull_skin(k, H, "hull")
    deck_surface(k, H, "wood_plank", inset=0.14)
    wale(k, H, lambda z: -0.55, 0.28, 0.09, -19.2, 18.5, trim="wood_dark")
    wale(k, H, lambda z: 0.55, 0.22, 0.07, -19.2, 18.0, trim="wood_dark")
    wale(k, H, lambda z: H.ysheer(z) - 0.42, 0.34, 0.11, -19.2, 19.2, trim="wood_red")
    for yy in (-1.05, -0.3, 0.2, 1.5, 1.72):
        wale(k, H, lambda z, yy=yy: yy, 0.09, 0.035, -18.6, 17.5, trim="wood_dark", step=2.0)
    # chocks, hawse and eyes at the bow
    for side in (-1, 1):
        z = 15.8
        k.t("bronze").ball((side * (H.x_at(z, 1.4) + 0.03), 1.4, z), 0.2, seg=8, rings=4, squash=(0.35, 1, 1))
        k.t("cloth_black").ball((side * (H.x_at(z, 1.4) + 0.06), 1.4, z + 0.03), 0.09, seg=6, rings=3, squash=(0.3, 1, 1))
    # ---- oar ports and oars
    oar_ports(k, H, [-13.0 + 2.3 * i for i in range(12)], 1.0, oars=True)
    # ---- bulwarks with crenellated screens (open amidships where the tower stands)
    screen(k, H, -19.0, -8.8, h=0.95, merlon=0.5)
    screen(k, H, 5.8, 18.2, h=0.95, merlon=0.5)
    hanging_shields(k, H, -19.0, -8.8)
    hanging_shields(k, H, 5.8, 17.4)
    # low waist rails in the tower reach
    wd = k.t("wood_dark")
    for side in (-1, 1):
        wd.beam(V((side * 4.38, 3.2, -8.6)), V((side * 4.38, 3.2, 5.6)), 0.12, 0.12)
        for z in range(-8, 6, 2):
            wd.beam(V((side * 4.38, 2.35, z)), V((side * 4.38, 3.2, z)), 0.1, 0.1)
    # ---- tower, first storey
    tower(k, H)
    # ---- masts, yards and sails
    zm, ym = 11.0, 19.2
    mast(k, 0.0, zm, 2.2, ym + 0.2, 0.34, 0.2)
    zm2, ym2 = -13.2, 12.6
    mast(k, 0.0, zm2, 3.2, ym2 + 0.2, 0.22, 0.14)
    deck_ladder(k, 3.1, H.deck_y(-5.0), 5.5, -5.2, 1)
    deck_ladder(k, -3.1, H.deck_y(-5.0), 5.5, -5.2, -1)
    yard(k, "yard", (0, ym, zm), 8.0, 0.13, yaw_deg=55)
    sail_geometry(k, "sail", (0, ym, zm), 7.2, 10.6, 55, lead=0.9, camber=0.55, nbat=10, patches=12, seed=3)
    yard(k, "yard_aft", (0, ym2, zm2), 5.0, 0.09, yaw_deg=55)
    sail_geometry(k, "sail_aft", (0, ym2, zm2), 4.4, 6.4, 55, lead=0.6, camber=0.35, nbat=7, patches=6, seed=8)
    # rigging
    for side in (-1, 1):
        sh = []
        for dz in (-1.3, 0.0, 1.3):
            a = V((side * 0.12, ym - 1.2, zm + dz * 0.08))
            b = V((side * 4.1, H.deck_y(zm + dz * 1.6) + 1.1, zm + dz * 1.6))
            post_rope(k, a, b, r=0.024, sag=0.05)
            sh.append((a, b))
        for (a0, b0), (a1, b1) in zip(sh, sh[1:]):
            ratlines(k, a0.lerp(b0, 0.12), b0, a1.lerp(b1, 0.12), b1, 8)
        for dz in (-1.0, 1.0):
            a = V((side * 0.1, ym2 - 0.8, zm2 + dz * 0.05))
            b = V((side * 3.7, H.deck_y(zm2 + dz) + 1.1, zm2 + dz * 1.4))
            post_rope(k, a, b, r=0.02, sag=0.04)
    post_rope(k, V((0, ym + 0.4, zm)), V((0, 3.0, 18.4)), r=0.03, sag=0.1)   # forestay
    post_rope(k, V((0, ym + 0.4, zm)), V((0, 3.2, -18.5)), r=0.03, sag=0.1)  # backstay
    post_rope(k, V((0, ym2 + 0.2, zm2)), V((0, 3.4, -19.6)), r=0.025, sag=0.05)
    # sheets from sail corners
    post_rope(k, V((4.6, 9.4, 3.2)), V((3.6, 2.9, 7.0)), r=0.025, sag=0.2)
    # ---- prow: ram, stem post with a dragon head
    prow(k, H)
    # ---- stern
    stern(k, H)
    # ---- deck gear
    deck_gear(k, H, rn)
    # anchors for fire, smoke and flags
    for i, (x, z) in enumerate(((-2.0, -13.5), (1.8, -11.0), (-2.2, 8.0), (2.0, 14.0), (0.0, 17.0))):
        k.anchor("fire_deck_%d" % i, (x, H.deck_y(z) + 0.3, z))
    for i, (x, z) in enumerate(((-1.5, 3.5), (1.5, -2.0), (0.0, -6.5))):
        k.anchor("fire_tower_%d" % i, (x, 5.5, z))
    k.anchor("fire_pavilion", (0, 8.0, -2.75))
    k.anchor("fire_sail_0", (3.0, 12.0, 6.8))
    k.anchor("fire_sail_1", (1.2, 16.0, 9.6))
    k.anchor("smoke_0", (0, 8.0, -2.0))
    k.anchor("smoke_1", (0, 14.0, 8.0))
    k.anchor("smoke_2", (0, 4.0, -14.0))
    for i, (x, z) in enumerate(((-3.1, -7.5), (3.1, -7.5), (-3.1, 4.5), (3.1, 4.5))):
        k.anchor("flag_%d" % i, (x, 5.45 + 4.6, z))
    k.anchor("flag_top", (0, 9.95 + 3.9, -2.75))
    k.anchor("flag_mast", (0, ym + 1.9, zm))
    k.anchor("flag_aft", (0, ym2 + 1.9, zm2))
    k.anchor("hull_center", (0, 1.0, 0))
    return H


def tower(k, H):
    z0, z1, hw = -8.0, 5.0, 3.0
    yb = H.deck_y(0.0)
    h1 = 2.9
    yt = yb + h1
    zc = (z0 + z1) / 2
    wp, wr, wd = k.t("wood_plank"), k.t("wood_red"), k.t("wood_dark")
    # plinth coaming and walls
    wd.box((0, yb + 0.14, zc), (2 * hw + 0.34, 0.28, z1 - z0 + 0.34))
    for sx in (-1, 1):
        wp.box((sx * hw, yb + 0.28 + (h1 - 0.28) / 2, zc), (0.16, h1 - 0.28, z1 - z0), grain="z")
    for z in (z0, z1):
        wp.box((0, yb + 0.28 + (h1 - 0.28) / 2, z), (2 * hw, h1 - 0.28, 0.16), grain="x")
    # posts: corners and every 3.25 m on the long sides, three on the ends
    for sx in (-1, 1):
        for i in range(5):
            z = z0 + i * (z1 - z0) / 4
            wr.box((sx * (hw + 0.04), yb + h1 / 2, z), (0.3, h1, 0.3), grain="y")
    for z in (z0, z1):
        for x in (-hw / 3, hw / 3):
            wr.box((x, yb + h1 / 2, z + (-0.04 if z < 0 else 0.04)), (0.26, h1, 0.26), grain="y")
    # belts: sill and lintel beams
    for sx in (-1, 1):
        for yy in (yb + 0.7, yb + 2.15):
            wd.beam(V((sx * (hw + 0.1), yy, z0 - 0.1)), V((sx * (hw + 0.1), yy, z1 + 0.1)), 0.14, 0.16)
    for z, sz in ((z0, -1), (z1, 1)):
        for yy in (yb + 0.7, yb + 2.15):
            wd.beam(V((-hw, yy, z + sz * 0.1)), V((hw, yy, z + sz * 0.1)), 0.14, 0.16)
    # windows
    for sx in (-1, 1):
        for i in range(4):
            z = z0 + (i + 0.5) * (z1 - z0) / 4
            window(k, (sx * (hw + 0.09), yb + 1.45, z), sx, "x", 1.05, 0.95)
    for z, sz in ((z0, -1), (z1, 1)):
        window(k, (-hw * 0.66 + 0.0, yb + 1.45, z + sz * 0.09), sz, "z", 0.9, 0.95)
        window(k, (hw * 0.66, yb + 1.45, z + sz * 0.09), sz, "z", 0.9, 0.95)
    # rear door
    bl = k.t("cloth_black", ao=False)
    bl.box((0, yb + 1.0, z0 - 0.09), (0.9, 1.7, 0.04))
    for sgn in (-1, 1):
        wd.beam(V((sgn * 0.52, yb + 0.15, z0 - 0.12)), V((sgn * 0.52, yb + 1.9, z0 - 0.12)), 0.12, 0.1, up=(0, 0, 1))
    wd.beam(V((-0.58, yb + 1.9, z0 - 0.12)), V((0.58, yb + 1.9, z0 - 0.12)), 0.14, 0.12)
    # roof platform
    wp.box((0, yt + 0.12, zc), (2 * hw + 0.8, 0.24, z1 - z0 + 0.8), grain="z")
    wd.box((0, yt - 0.06, zc), (2 * hw + 0.95, 0.12, z1 - z0 + 0.95))
    crenel_rect(k, -hw - 0.3, hw + 0.3, z0 - 0.3, z1 + 0.3, yt + 0.24, h=0.8, merlon=0.5)
    # second storey: open pavilion
    pz0, pz1, phx = -6.05, 0.55, 2.0
    pzc = (pz0 + pz1) / 2
    yp = yt + 0.24
    hp = 2.45
    for sx in (-1, 1):
        for z in (pz0, pzc, pz1):
            wr.box((sx * phx, yp + hp / 2, z), (0.26, hp, 0.26), grain="y")
        for yy in (yp + 0.55, yp + 1.1):
            wd.beam(V((sx * phx, yy, pz0)), V((sx * phx, yy, pz1)), 0.12, 0.1)
    for z in (pz0, pz1):
        for yy in (yp + 0.55, yp + 1.1):
            wd.beam(V((-phx, yy, z)), V((phx, yy, z)), 0.12, 0.1)
    for sx in (-1, 1):
        wd.beam(V((sx * phx, yp + hp, pz0 - 0.1)), V((sx * phx, yp + hp, pz1 + 0.1)), 0.18, 0.2)
    for z in (pz0, pz1):
        wd.beam(V((-phx - 0.1, yp + hp, z)), V((phx + 0.1, yp + hp, z)), 0.18, 0.2)
    # inner floor with a war drum and a table
    wp.box((0, yp + 0.04, pzc), (2 * phx, 0.08, pz1 - pz0), grain="z")
    drum(k, (0.0, yp + 0.08, pz1 - 1.0))
    wd.box((0, yp + 0.55, pz0 + 1.2), (1.5, 0.08, 0.9))
    for sx in (-1, 1):
        for sz in (-1, 1):
            wd.box((sx * 0.65, yp + 0.3, pz0 + 1.2 + sz * 0.35), (0.07, 0.5, 0.07), grain="y")
    for sx in (-1, 1):
        for z in (pz0, pzc, pz1):
            dougong(k, sx * phx, yp + hp, z, 0.36)
    # hip roof
    hip_roof(k, "roof_tile_dark", 0.0, yp + hp + 0.1, pzc, phx + 1.0, (pz1 - pz0) / 2 + 1.0, 1.9, curve=1.5, upturn=0.55, cap_trim="roof_tile")
    # lanterns under the eaves
    for sx in (-1, 1):
        for z in (pz0 - 0.2, pz1 + 0.2):
            lantern_at(k, (sx * (phx + 0.55), yp + hp - 0.5, z))
            post_rope(k, V((sx * (phx + 0.55), yp + hp - 0.04, z)), V((sx * (phx + 0.55), yp + hp - 0.3, z)), r=0.008)
    # flag poles at the corners of the roof platform
    for sx in (-1, 1):
        for z in (z0 - 0.1, z1 + 0.1):
            wd.cyl((sx * (hw + 0.1), yt + 0.24, z), (sx * (hw + 0.1), yt + 0.24 + 4.6, z), 0.055, 0.04, seg=6, grain="y")
            k.t("bronze").cyl((sx * (hw + 0.1), yt + 0.24 + 4.6, z), (sx * (hw + 0.1), yt + 0.24 + 4.95, z), 0.045, 0.0, seg=5, grain="y")
    # big pole on the pavilion
    wd.cyl((0, yp + hp + 1.9 + 0.25, pzc), (0, yp + hp + 1.9 + 4.2, pzc), 0.07, 0.045, seg=6, grain="y")
    k.t("bronze").cyl((0, yp + hp + 1.9 + 4.2, pzc), (0, yp + hp + 1.9 + 4.6, pzc), 0.055, 0.0, seg=6, grain="y")


def drum(k, c, r=0.45, ln=0.9):
    x, y, z = c
    wr = k.t("wood_red")
    lt = k.t("leather")
    wd = k.t("wood_dark")
    cy = y + 0.75
    wr.cyl((x - ln / 2, cy, z), (x + ln / 2, cy, z), r, r, seg=12, caps=(False, False), grain="x")
    for sgn in (-1, 1):
        lt.cyl((x + sgn * (ln / 2 - 0.01), cy, z), (x + sgn * (ln / 2 + 0.02), cy, z), r * 0.96, r * 0.96, seg=12, caps=(True, True), grain="x")
    for sgn in (-1, 1):
        wd.beam(V((x + sgn * 0.3, y, z - 0.45)), V((x + sgn * 0.3, cy, z)), 0.07, 0.07)
        wd.beam(V((x + sgn * 0.3, y, z + 0.45)), V((x + sgn * 0.3, cy, z)), 0.07, 0.07)


def prow(k, H):
    ir, wd, wr, br = k.t("iron"), k.t("wood_dark"), k.t("wood_red"), k.t("bronze")
    zt = H.L / 2
    # ram beam at the waterline
    wd.beam(V((0, -0.1, zt - 2.0)), V((0, -0.2, zt + 2.6)), 0.55, 0.5, taper=(0.7, 0.7))
    ir.cyl((0, -0.2, zt + 3.5), (0, -0.2, zt + 2.2), 0.0, 0.3, seg=6, grain="z")
    for i in range(3):
        ir.cyl((0, -0.2, zt + 2.55 + i * 0.28), (0, -0.2, zt + 2.58 + i * 0.28), 0.33, 0.33, seg=6, caps=(False, False))
    # stem post: curved beam sweeping up and forward
    pts = []
    for i in range(9):
        t = i / 8
        pts.append(V((0, lerp(1.0, 4.9, t ** 0.9), zt - 0.2 + 1.5 * t ** 1.8)))
    for a, b in zip(pts, pts[1:]):
        wr.beam(a, b, 0.34, 0.34, up=(1, 0, 0))
    # dragon head
    hp = pts[-1]
    wr.box((hp.x, hp.y + 0.15, hp.z + 0.3), (0.46, 0.5, 0.9), taper=(0.9, 0.7))
    wd.box((hp.x, hp.y - 0.12, hp.z + 0.45), (0.38, 0.2, 0.6))   # lower jaw
    br.ball((hp.x + 0.21, hp.y + 0.28, hp.z + 0.4), 0.09, seg=6, rings=3)
    br.ball((hp.x - 0.21, hp.y + 0.28, hp.z + 0.4), 0.09, seg=6, rings=3)
    for sx in (-1, 1):
        br.cyl((hp.x + sx * 0.12, hp.y + 0.42, hp.z + 0.05), (hp.x + sx * 0.22, hp.y + 1.0, hp.z - 0.35), 0.05, 0.0, seg=5, grain="y")
        k.t("cloth_red").cyl((hp.x + sx * 0.08, hp.y - 0.1, hp.z + 0.75), (hp.x + sx * 0.1, hp.y - 0.35, hp.z + 0.95), 0.05, 0.0, seg=4, grain="z")
    # cathead beams and anchors
    for side in (-1, 1):
        z = 14.5
        wd.beam(V((side * (H.hb(z) - 0.3), H.deck_y(z) + 0.25, z - 0.6)), V((side * (H.hb(z) + 0.9), H.deck_y(z) + 0.45, z + 0.4)), 0.2, 0.2)
        # stone anchor hanging: stone block with a wooden stock
        ax, ay, az = side * (H.hb(z) + 0.8), H.deck_y(z) - 0.8, z + 0.4
        k.t("stone").box((ax, ay, az), (0.4, 0.9, 0.3))
        wd.beam(V((ax - 0.5, ay + 0.4, az)), V((ax + 0.5, ay + 0.4, az)), 0.12, 0.12)
        post_rope(k, V((ax, ay + 0.45, az)), V((side * (H.hb(z) + 0.9), H.deck_y(z) + 0.4, z + 0.4)), r=0.03)


def stern(k, H):
    wr, wd, wp = k.t("wood_red"), k.t("wood_dark"), k.t("wood_plank")
    zt = -H.L / 2
    # transom: red panel with a gold sun disc, vertical ribs and an upper rail
    wr.box((0, 1.9, zt - 0.05), (5.6, 2.0, 0.08), taper=None)
    k.t("gold").cyl((0, 2.0, zt - 0.1), (0, 2.0, zt - 0.16), 0.55, 0.55, seg=14, grain="z")
    k.t("bronze").cyl((0, 2.0, zt - 0.16), (0, 2.0, zt - 0.2), 0.28, 0.28, seg=10, grain="z")
    for xx in (-2.6, -1.3, 1.3, 2.6):
        wd.box((xx, 1.9, zt - 0.1), (0.14, 2.1, 0.07), grain="y")
    wd.beam(V((-2.9, 2.95, zt - 0.1)), V((2.9, 2.95, zt - 0.1)), 0.2, 0.18)
    # rudder hung off the transom, tiller up to the deck
    wd.box((0, 0.2, zt - 0.5), (0.28, 3.4, 1.4), grain="y")
    wd.beam(V((0, 1.8, zt - 0.2)), V((0, H.deck_y(zt + 2.5) + 0.9, zt + 2.8)), 0.16, 0.14)
    k.t("iron").box((0, 1.9, zt - 0.2), (0.34, 0.12, 0.3))
    # stern rail and two lamp posts
    for sx in (-1, 1):
        x = sx * (H.hb(zt + 0.5) - 0.3)
        wr.cyl((x, H.deck_y(zt + 0.5), zt + 0.5), (x, H.deck_y(zt + 0.5) + 3.2, zt + 0.5), 0.09, 0.07, seg=6, grain="y")
        k.t("bronze").cyl((x, H.deck_y(zt + 0.5) + 3.2, zt + 0.5), (x, H.deck_y(zt + 0.5) + 3.45, zt + 0.5), 0.07, 0.0, seg=6, grain="y")
        wd.beam(V((x, H.deck_y(zt + 0.5) + 3.0, zt + 0.5)), V((x, H.deck_y(zt + 0.5) + 3.0, zt + 1.2)), 0.07, 0.07)
        lantern_at(k, (x, H.deck_y(zt + 0.5) + 2.6, zt + 1.2), r=0.22, h=0.38)
    # canopy over the helmsman: four posts and a canvas awning
    yc = H.deck_y(-16.5)
    for sx in (-1, 1):
        for z in (-18.6, -15.0):
            wd.cyl((sx * 2.4, yc, z), (sx * 2.4, yc + 2.4, z), 0.07, 0.06, seg=6, grain="y")
    cn = k.t("cloth_canvas", ao=False)
    cn.loft([[V((-2.7, yc + 2.35, -18.9)), V((2.7, yc + 2.35, -18.9)), V((2.7, yc + 2.35, -14.7)), V((-2.7, yc + 2.35, -14.7))],
             [V((-2.5, yc + 2.9, -18.7)), V((2.5, yc + 2.9, -18.7)), V((2.5, yc + 2.9, -14.9)), V((-2.5, yc + 2.9, -14.9))]], closed=True, caps=(True, True), grain="x")


def rope_coil(k, c, r=0.45, turns=4, h=0.06, seg=10):
    x, y, z = c
    rp = k.t("rope")
    for t in range(turns):
        rr = r - t * 0.05
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            rp.cyl((x + math.cos(a0) * rr, y + t * h * 0.5, z + math.sin(a0) * rr), (x + math.cos(a1) * rr, y + t * h * 0.5, z + math.sin(a1) * rr), 0.035, 0.035, seg=4, caps=(False, False))


def stone_pile(k, c, n=7, r=0.17, seed=1):
    rn = random.Random(seed)
    st = k.t("stone_dark")
    x, y, z = c
    base = [(0.0, 0.0), (0.33, 0.1), (-0.3, 0.17), (0.12, 0.34), (-0.15, -0.28), (0.34, -0.25), (0.0, 0.0)]
    for i in range(n):
        if i < 6:
            px, pz = base[i]
            py = r * 0.9
        else:
            px, pz, py = 0.05, 0.06, r * 2.4
        st.ball((x + px, y + py, z + pz), r * rn.uniform(0.85, 1.1), seg=6, rings=3)


def deck_gear(k, H, rn):
    wd, wp, ir, wr = k.t("wood_dark"), k.t("wood_plank"), k.t("iron"), k.t("wood_red")
    # windlass forward
    z = 14.6
    y = H.deck_y(z)
    for sx in (-1, 1):
        wd.beam(V((sx * 1.0, y, z)), V((sx * 1.0, y + 0.95, z)), 0.2, 0.2, up=(0, 0, 1))
    wd.cyl((-1.1, y + 0.8, z), (1.1, y + 0.8, z), 0.24, 0.24, seg=8, grain="x")
    for i in range(4):
        a = math.radians(i * 90 + 20)
        wd.cyl((0.8, y + 0.8, z), (0.8, y + 0.8 + math.sin(a) * 0.8, z + math.cos(a) * 0.8), 0.04, 0.035, seg=5)
    rope_coil(k, (0.0, y + 0.0, z - 1.4), 0.5, 5)
    # mid hatch with a grating and cargo
    zh = 7.5
    y = H.deck_y(zh)
    wd.box((0, y + 0.12, zh), (2.4, 0.24, 2.6))
    wp.box((0, y + 0.27, zh), (2.1, 0.08, 2.3))
    for i in range(7):
        wd.beam(V((-1.0, y + 0.34, zh - 1.05 + i * 0.35)), V((1.0, y + 0.34, zh - 1.05 + i * 0.35)), 0.06, 0.04)
    # barrels along both sides
    for sx in (-1, 1):
        for i, z in enumerate((6.4, 7.4, 9.0, 10.0)):
            it = Items(k, "unused")
            k.push(xf((sx * 3.55, H.deck_y(z), z)))
            props.barrel(k, h=0.95, r=0.34)
            k.pop()
    for i, z in enumerate((-9.6, -10.6, -11.6)):
        k.push(xf((3.6, H.deck_y(z), z), yaw=i * 30))
        props.crate(k, (0.8, 0.62, 0.8))
        k.pop()
    k.push(xf((3.6, H.deck_y(-10.6) + 0.62, -10.6), yaw=10))
    props.crate(k, (0.7, 0.55, 0.7))
    k.pop()
    for sx in (-1, 1):
        stone_pile(k, (sx * 3.4, H.deck_y(16.2), 16.2), seed=2 + sx)
        stone_pile(k, (sx * 3.7, H.deck_y(-11.5), -11.5), seed=5 + sx, n=6)
    # spear rack: bundle of spears leaning on the starboard screen
    wd.beam(V((-3.55, H.deck_y(12.4) + 0.3, 12.2)), V((-3.55, H.deck_y(12.4) + 0.3, 13.6)), 0.08, 0.08)
    for i in range(8):
        zz = 12.3 + 0.16 * i
        x = -3.55
        wd.cyl((x - 0.05, H.deck_y(zz), zz), (x + 0.12, H.deck_y(zz) + 2.4, zz), 0.017, 0.014, seg=4, grain="y")
        ir.cyl((x + 0.12, H.deck_y(zz) + 2.4, zz), (x + 0.125, H.deck_y(zz) + 2.62, zz), 0.03, 0.0, seg=4, grain="y")
    # grapnel hooks on ropes at the screens
    for sx in (-1, 1):
        a = V((sx * 4.3, H.deck_y(-6.0) + 1.1, -6.0))
        ir.cyl(a, a + V((0, -0.7, 0)), 0.02, 0.02, seg=4)
        for ang in range(3):
            aa = math.radians(120 * ang)
            ir.cyl(a + V((0, -0.7, 0)), a + V((math.cos(aa) * 0.22, -0.95, math.sin(aa) * 0.22)), 0.02, 0.01, seg=4)


# ======================================================================= open boats
def hull_shell(k, H, th=0.06, outer="hull", inner="wood_plank", rim="wood_dark", step_mid=1.0, step_bow=0.5):
    """Open boat hull with thickness: outer skin, inner skin, rim strip and floor."""
    zs = H.stations(step_mid, step_bow)
    o = k.t(outer)
    ymid = 0.5 * (-H.draft + H.free)
    rings = [H.ring(z) for z in zs]
    o.loft(rings, closed=False, orient=lambda c: V((c.x, c.y - ymid, 0)), grain="z")
    o.face(list(rings[0]), hint=(0, 0, -1))
    o.face(list(rings[-1]), hint=(0, 0, 1))
    inner_rings = []
    for z in zs:
        ch = H.chain(z)
        ins = [(max(0.02, x - th * 1.2), y + th) for x, y in ch[:-1]] + [(max(0.02, ch[-1][0] - th * 1.6), ch[-1][1])]
        inner_rings.append([V((-x, y, z)) for x, y in reversed(ins)] + [V((x, y, z)) for x, y in ins])
    ii = k.t(inner)
    ii.loft(inner_rings, closed=False, orient=lambda c: V((-c.x, -(c.y - ymid), 0)), grain="z")
    ii.face(list(inner_rings[0]), hint=(0, 0, 1))
    ii.face(list(inner_rings[-1]), hint=(0, 0, -1))
    rm = k.t(rim)
    for side in (-1, 1):
        rr = []
        for z, ro, ri in zip(zs, rings, inner_rings):
            po = ro[-1] if side > 0 else ro[0]
            pi = ri[-1] if side > 0 else ri[0]
            rr.append([V((po.x, po.y + 0.015, po.z)), V((pi.x, pi.y + 0.015, pi.z))])
        rm.loft(rr, closed=False, orient=lambda c: V((0, 1, 0)), grain="z")
    return zs


def thwart(k, H, z, y, w=0.18):
    hb = H.x_at(z, y) - 0.03
    k.t("wood_plank").beam(V((-hb, y, z)), V((hb, y, z)), w, 0.05, up=(0, 1, 0))
    k.t("wood_dark").beam(V((-hb, y - 0.06, z)), V((-hb + 0.3, y - 0.2, z)), 0.05, 0.04)
    k.t("wood_dark").beam(V((hb, y - 0.06, z)), V((hb - 0.3, y - 0.2, z)), 0.05, 0.04)


def boat(k, it=None):
    H = Hull(6.2, 1.5, 0.32, 0.5, stern_ratio=0.62, stern_len=1.6, bow_start=1.4, tip=0.1, rise_bow=0.35, rise_stern=0.15, bot=0.45, keel_bow=0.28, keel_stern=0.15, bow_pow=1.8)
    hull_shell(k, H, 0.05, "hull", "wood_plank", "wood_dark")
    for z in (-1.4, 0.0, 1.35):
        thwart(k, H, z, 0.27)
    wd = k.t("wood_dark")
    # ribs inside
    for i in range(7):
        z = -2.3 + i * 0.78
        ch = H.chain(z)
        pts = [V((-x + 0.05, y + 0.07, z)) for x, y in reversed(ch)] + [V((x - 0.05, y + 0.07, z)) for x, y in ch]
        for a, b in zip(pts, pts[1:]):
            wd.beam(a, b, 0.045, 0.045)
    # stern: pole rests across the boat; a paddle; net; basket; small mat canopy over the stern half
    bam = k.t("bamboo")
    bam.cyl((-0.2, 0.62, 2.9), (0.15, 0.58, -3.2), 0.032, 0.026, seg=6, grain="z")
    k.t("iron").cyl((-0.21, 0.62, 2.95), (-0.2, 0.62, 2.9), 0.04, 0.0, seg=5)
    wd.cyl((0.0, 0.45, 1.8), (0.0, 0.62, 2.6), 0.03, 0.03, seg=5)
    rp = k.t("rope")
    rn = random.Random(4)
    for i in range(5):
        rp.ball((0.15 + rn.uniform(-0.1, 0.1), 0.17 + 0.07 * i, 1.0 + rn.uniform(-0.1, 0.1)), 0.14, seg=6, rings=3, squash=(1.2, 0.5, 1.0))
    # reed mat canopy: arched hoops and a thatch cover over the aft half
    th = k.t("thatch", ao=False)
    arcs = []
    for zz in (-2.2, -1.6, -1.0, -0.4):
        arcs.append([V((math.cos(a) * 0.62, 0.38 + math.sin(a) * 0.55, zz)) for a in [math.pi * i / 8 for i in range(9)]])
    th.loft(arcs, closed=False, orient=lambda c: V((c.x, c.y - 0.38, 0)), grain="z")
    for ring in arcs:
        for a, b in zip(ring, ring[1:]):
            bam.beam(a, b, 0.035, 0.035)
    k.anchor("pole", (0, 0.6, 0))


def warship_small(k):
    H = Hull(20.0, 5.4, 0.95, 0.95, stern_ratio=0.8, stern_len=4.0, bow_start=3.0, tip=0.5, rise_bow=0.45, rise_stern=0.3, bot=0.6, keel_bow=0.7, keel_stern=0.5, bow_pow=2.2)
    hull_skin(k, H, "hull", 1.5, 0.75)
    deck_surface(k, H, "wood_plank", inset=0.14)
    wale(k, H, lambda z: -0.2, 0.2, 0.07, -9.6, 9.2, trim="wood_dark")
    wale(k, H, lambda z: H.ysheer(z) - 0.2, 0.26, 0.09, -9.6, 9.6, trim="wood_red")
    oar_ports(k, H, [-6.0 + 1.5 * i for i in range(9)], 0.35, oars=True, seed=9, reach=2.8)
    # casemate: sloping hide-covered roof over the deck
    z0, z1 = -8.0, 7.2
    zs = [z0, z0 + 1.0, z0 + 2.2, (z0 + z1) / 2, z1 - 2.2, z1 - 1.0, z1]
    fs = [0.0, 0.55, 1.0, 1.0, 1.0, 0.55, 0.0]
    hsh = 1.45
    rings = []
    ribs = []
    for z, f in zip(zs, fs):
        w = H.hb(z) - 0.25
        yb = H.deck_y(z)
        r = [V((-w, yb, z)), V((-w * 0.55 - 0.15 * (1 - f), yb + hsh * f * 0.82, z)), V((-1.3 * (0.5 + 0.5 * f), yb + hsh * f, z)),
             V((1.3 * (0.5 + 0.5 * f), yb + hsh * f, z)), V((w * 0.55 + 0.15 * (1 - f), yb + hsh * f * 0.82, z)), V((w, yb, z))]
        rings.append(r)
    hide = k.t("leather")
    hide.loft(rings, closed=False, orient=lambda c: V((c.x * 0.2, 1.0, 0) if abs(c.x) < 1.4 else V((c.x, 0.6, 0))), grain="z")
    # ribs and iron studs
    wd = k.t("wood_dark")
    ir = k.t("iron")
    for i in range(14):
        z = lerp(z0 + 1.2, z1 - 1.2, i / 13)
        w = H.hb(z) - 0.25
        yb = H.deck_y(z)
        pts = [V((-w - 0.03, yb, z)), V((-w * 0.55 - 0.03, yb + hsh * 0.82 + 0.03, z)), V((-1.3, yb + hsh + 0.04, z)), V((1.3, yb + hsh + 0.04, z)), V((w * 0.55 + 0.03, yb + hsh * 0.82 + 0.03, z)), V((w + 0.03, yb, z))]
        for a, b in zip(pts, pts[1:]):
            wd.beam(a, b, 0.11, 0.07)
    # arrow slits along the slopes
    bl = k.t("cloth_black", ao=False)
    for side in (-1, 1):
        for i in range(10):
            z = lerp(z0 + 1.8, z1 - 1.8, i / 9)
            w = H.hb(z) - 0.25
            yb = H.deck_y(z)
            c = V((side * (w * 0.78 + 0.03), yb + hsh * 0.45, z))
            bl.box(c, (0.06, 0.1, 0.34))
    # ridge walkway plank, hatch, lookout
    k.t("wood_plank").box((0, yb + 0.0 + hsh + 0.05, (z0 + z1) / 2), (0.9, 0.06, z1 - z0 - 3.0))
    # prow ram and stem
    zt = H.L / 2
    wd.beam(V((0, -0.1, zt - 1.6)), V((0, -0.15, zt + 2.0)), 0.45, 0.4, taper=(0.7, 0.7))
    ir.cyl((0, -0.15, zt + 2.8), (0, -0.15, zt + 1.7), 0.0, 0.25, seg=6, grain="z")
    wr = k.t("wood_red")
    pts = [V((0, lerp(0.5, 2.5, t ** 0.9), zt - 0.1 + 0.9 * t ** 1.8)) for t in [i / 6 for i in range(7)]]
    for a, b in zip(pts, pts[1:]):
        wr.beam(a, b, 0.26, 0.26, up=(1, 0, 0))
    hp = pts[-1]
    wr.box((hp.x, hp.y + 0.1, hp.z + 0.25), (0.34, 0.38, 0.7), taper=(0.9, 0.7))
    k.t("bronze").ball((hp.x + 0.16, hp.y + 0.2, hp.z + 0.3), 0.07, seg=6, rings=3)
    k.t("bronze").ball((hp.x - 0.16, hp.y + 0.2, hp.z + 0.3), 0.07, seg=6, rings=3)
    # stern steering oar and lookout post
    zs_ = -H.L / 2
    wd.box((0, 0.1, zs_ - 0.35), (0.22, 2.4, 1.0), grain="y")
    wd.beam(V((0, 1.0, zs_ - 0.1)), V((0, H.deck_y(zs_ + 2.0) + 0.8, zs_ + 2.0)), 0.13, 0.12)
    for sx in (-1, 1):
        wr.cyl((sx * 1.0, H.deck_y(-7.8), -7.8), (sx * 1.0, H.deck_y(-7.8) + 3.2, -7.8), 0.06, 0.05, seg=6, grain="y")
    lantern_at(k, (1.0, H.deck_y(-7.8) + 2.7, -7.4), r=0.18, h=0.3)
    lantern_at(k, (-1.0, H.deck_y(-7.8) + 2.7, -7.4), r=0.18, h=0.3)
    # short mast and pennant staff
    mast(k, 0.0, 2.5, H.deck_y(2.5) + hsh, 6.0, 0.2, 0.12)
    # tied-down sail roll along a yard
    k.t("cloth_canvas").cyl((-1.2, 5.5, 2.5), (1.2, 5.5, 2.5), 0.16, 0.16, seg=8, grain="x")
    # fire and flag anchors
    for i, z in enumerate((-4.0, 0.0, 4.0)):
        k.anchor("fire_deck_%d" % i, (0, H.deck_y(z) + hsh + 0.2, z))
    k.anchor("smoke_0", (0, 3.0, -1.0))
    k.anchor("flag_0", (0, 6.0 + 1.9, 2.5))
    k.anchor("flag_1", (0, 6.0, -7.8))
    return H


def pontoon_boat(k):
    """Flat broad boat for the pontoon bridge, long axis along x (the model is built along z and rotated by 90 degrees)."""
    H = Hull(6.4, 2.0, 0.35, 0.72, stern_ratio=0.8, stern_len=1.2, bow_start=2.0, tip=0.35, rise_bow=0.12, rise_stern=0.08, bot=0.7, keel_bow=0.2, keel_stern=0.2, bow_pow=1.8)
    k.push(xf(yaw=90))
    hull_shell(k, H, 0.06, "hull", "wood_plank", "wood_dark", 1.0, 0.5)
    wd = k.t("wood_dark")
    for z in (-2.0, -0.7, 0.7, 2.0):
        thwart(k, H, z, 0.4)
    k.pop()
    return H


def bridge_seg(k):
    """One module of the boat bridge, 3.0 m long (z), deck width 3.4 (x): boat across, two stringers, boards, rails, lashings."""
    pontoon_boat(k)
    wd, wp, rp, wr = k.t("wood_dark"), k.t("wood_plank"), k.t("rope"), k.t("wood_red")
    ytop = 0.72
    for sx in (-1, 1):
        wd.beam(V((sx * 1.2, ytop + 0.09, -1.5)), V((sx * 1.2, ytop + 0.09, 1.5)), 0.24, 0.18)
    n = 10
    for i in range(n):
        z = -1.5 + (i + 0.5) * 3.0 / n
        wp.box((0, ytop + 0.21, z), (3.5, 0.06, 3.0 / n - 0.03), grain="x")
    # lashing ropes around the stringers on the boat
    for sx in (-1, 1):
        for z in (-0.55, 0.55):
            rp.box((sx * 1.2, ytop + 0.1, z), (0.3, 0.26, 0.06))
    # rail posts and ropes
    for sx in (-1, 1):
        for z in (-1.5, 0.0):
            wd.cyl((sx * 1.72, ytop + 0.24, z), (sx * 1.72, ytop + 1.15, z), 0.05, 0.045, seg=6, grain="y")
        for yy in (0.75, 1.1):
            rp.rope([V((sx * 1.72, ytop + yy, -1.5)), V((sx * 1.72, ytop + yy - 0.03, 0.0)), V((sx * 1.72, ytop + yy, 1.5))], r=0.02, seg=4)
    # mooring bollard on the boat end
    wd.cyl((2.4, 0.7, 0.0), (2.4, 1.0, 0.0), 0.08, 0.08, seg=6, grain="y")
    wd.cyl((-2.4, 0.7, 0.0), (-2.4, 1.0, 0.0), 0.08, 0.08, seg=6, grain="y")


def bridge_ramp(k):
    """End ramp: 3 m long, from the deck height (0.94 at z=-3... ) down to the ground at z=+3? built so that z=0 is the deck end."""
    wd, wp, rp = k.t("wood_dark"), k.t("wood_plank"), k.t("rope")
    ytop = 0.72 + 0.24
    L = 3.0
    ang = math.atan2(ytop, L)
    for sx in (-1, 1):
        wd.beam(V((sx * 1.2, ytop - 0.1, 0.0)), V((sx * 1.2, 0.02, L)), 0.24, 0.16)
    n = 10
    for i in range(n):
        z = (i + 0.5) * L / n
        y = ytop - (ytop - 0.02) * z / L
        wp.box((0, y - 0.03, z), (3.5, 0.06, L / n - 0.03), grain="x")
    for sx in (-1, 1):
        wd.cyl((sx * 1.72, ytop - 0.0, 0.1), (sx * 1.72, ytop + 0.9, 0.1), 0.05, 0.045, seg=6, grain="y")
        wd.cyl((sx * 1.72, 0.0, L - 0.1), (sx * 1.72, 0.9, L - 0.1), 0.05, 0.045, seg=6, grain="y")
        rp.rope([V((sx * 1.72, ytop + 0.85, 0.1)), V((sx * 1.72, 0.85, L - 0.1))], r=0.02, seg=4)


def pier_module(k):
    """2 m module of a jetty: 3 m wide deck (top at y=0.96) on piles driven into the bed (down to -2.8)."""
    wd, wp, wb = k.t("wood_dark"), k.t("wood_plank"), k.t("wood_bark")
    for sx in (-1, 1):
        wb.cyl((sx * 1.25, -2.8, 0.0), (sx * 1.25, 0.9, 0.0), 0.17, 0.15, seg=8, grain="y")
    wd.beam(V((-1.55, 0.66, 0.0)), V((1.55, 0.66, 0.0)), 0.2, 0.2)      # cap beam across the piles
    wd.beam(V((-1.25, 0.0, 0.0)), V((1.25, 0.5, 0.0)), 0.1, 0.1)        # cross braces
    wd.beam(V((1.25, 0.0, 0.0)), V((-1.25, 0.5, 0.0)), 0.1, 0.1)
    for sx in (-1, 1):
        wd.beam(V((sx * 1.0, 0.78, -1.0)), V((sx * 1.0, 0.78, 1.0)), 0.16, 0.14)
    n = 8
    for i in range(n):
        z = -1.0 + (i + 0.5) * 2.0 / n
        wp.box((0, 0.925, z), (3.1, 0.07, 2.0 / n - 0.025), grain="x")
    wd.beam(V((-1.6, 0.97, -1.0)), V((-1.6, 0.97, 1.0)), 0.1, 0.1)
    wd.beam(V((1.6, 0.97, -1.0)), V((1.6, 0.97, 1.0)), 0.1, 0.1)


def pier_end(k):
    """Head of the jetty: last 2 m with bollards, a lantern post, a ladder, a rope coil, and a mooring pile pair."""
    pier_module(k)
    wd, wb, rp = k.t("wood_dark"), k.t("wood_bark"), k.t("rope")
    for sx in (-1, 1):
        wb.cyl((sx * 1.25, -2.8, 1.0), (sx * 1.25, 1.0, 1.0), 0.17, 0.15, seg=8, grain="y")
        wb.cyl((sx * 1.45, 0.5, 0.85), (sx * 1.45, 1.45, 0.85), 0.13, 0.11, seg=6, grain="y")
    # ladder down
    for sx in (-1, 1):
        wd.beam(V((sx * 0.3, 0.95, 1.0)), V((sx * 0.3, -1.1, 1.18)), 0.07, 0.05)
    for i in range(7):
        y = 0.75 - i * 0.28
        wd.beam(V((-0.3, y, 1.0 + (0.75 - y) * 0.085)), V((0.3, y, 1.0 + (0.75 - y) * 0.085)), 0.05, 0.05)
    rope_coil(k, (0.9, 0.96, -0.4), 0.35, 4)


def run_warship(layout=False):
    k = Kit("sg_warship", ground="water", ref=(0.0, 2.3, 8.2))
    warship(k)
    k.views = [("a", 40, 14), ("b", 90, 4), ("c", 215, 26), ("d_bow", 35, 12, (0, 3.5, 15), 7.5), ("e_tower", 50, 14, (0, 6.0, -2), 9.0), ("f_stern", 210, 18, (0, 4.0, -15), 7.5)]
    return k


def run_warship_small(layout=False):
    k = Kit("sg_warship_small", ground="water", ref=(0.0, 2.45, 5.0))
    warship_small(k)
    k.views = [("a", 40, 16), ("b", 90, 4), ("c", 215, 28)]
    return k


def run_boat(layout=False):
    k = Kit("sg_boat", ground="water", ref=(2.6, 0.0, 0.0))
    boat(k)
    k.views = [("a", 40, 20), ("b", 90, 6), ("c", 215, 38)]
    return k


def run_bridge(layout=False):
    k = Kit("sg_boat_bridge", ground="water", ref=None)
    k.layout = layout
    if not layout:
        for nm, fn in (("seg", bridge_seg), ("ramp", bridge_ramp)):
            fn(Items(k, nm))
        return k
    # preview: ramp, four modules, ramp (the real kit holds one module and one ramp at the origin)
    for i in range(4):
        k.push(xf((0, 0, 3.0 * i)))
        bridge_seg(Items(k, "seg%d" % i))
        k.pop()
    k.push(xf((0, 0, -1.5), yaw=180))
    bridge_ramp(Items(k, "rampa"))
    k.pop()
    k.push(xf((0, 0, 10.5)))
    bridge_ramp(Items(k, "rampb"))
    k.pop()
    k.ref = (2.6, 0.96, 4.0)
    k.views = [("a", 38, 24), ("b", 90, 8), ("c", 150, 34)]
    return k


def run_pier(layout=False):
    k = Kit("sg_pier", ground="water", ref=None)
    k.layout = layout
    items = [("mod", pier_module), ("end", pier_end)]
    if layout:
        items.insert(1, ("mod2", pier_module))
    for nm, fn in items:
        it = Items(k, nm)
        k.push(k.item_slot(4.0) if layout else xf())
        fn(it)
        k.pop()
    if layout:
        k.ref = (k.cursor + 0.8, 1.04, 0.0)
        k.views = [("a", 38, 22), ("b", 90, 8), ("c", 150, 34)]
        k.tight = True
    return k


KITS = {"warship": run_warship, "warship_small": run_warship_small, "boat": run_boat, "boat_bridge": run_bridge, "pier": run_pier}

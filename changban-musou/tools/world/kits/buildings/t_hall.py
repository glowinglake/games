"""Hall (hip roof on a raised platform, 5 or 7 bays) and palace (two-tier platform, two-storey hall with double eaves)."""
import math, random
from mathutils import Vector
from lib import *
from arch import *

def _bays(nb, bw, cw):
    h = (nb - 1) // 2
    ws = [bw] * h + [cw] + [bw] * h
    xs = [-sum(ws) / 2]
    for w in ws: xs.append(xs[-1] + w)
    return ws, xs

def hall(k, bays=5, depth=3):
    bw, cw, bd = 3.6, 4.6, 3.5
    ws, xs = _bays(bays, bw, cw)
    BW = sum(ws); BD = depth * bd
    ms, mf, mb = 3.4, 6.0, 3.4
    PW = BW + 2 * ms; PD = BD + mf + mb
    H = 1.7
    yf = -PD / 2 + mf; yb = yf + BD; yc = (yf + yb) / 2
    px0, px1, py0, py1 = -PW / 2, PW / 2, -PD / 2, PD / 2
    ch = 5.0
    # ---- base: platform, stairs, balustrade
    platform(k, "b", px0, py0, px1, py1, H)
    sw_c = cw + 1.2
    gaps = [(-sw_c / 2 - 0.55, sw_c / 2 + 0.55)]
    stair_flight(k, "b", 0.0, sw_c, py0, H)
    sx_side = (xs[1] + xs[2]) / 2 if bays == 5 else (xs[1] + xs[2]) / 2
    for sg in (-1, 1):
        xx = sg * abs(sx_side) if bays == 7 else sg * (BW / 2 - bw / 2)
        stair_flight(k, "b", xx, 2.6, py0, H)
        gaps.append((xx - 1.3 - 0.55, xx + 1.3 + 0.55))
    rim_balus(k, "b", px0, py0, px1, py1, H, gaps_front=gaps)
    # ---- superstructure
    for x in xs:
        column(k, "s", x, yf, H, ch, r=0.27); column(k, "s", x, yb, H, ch, r=0.27)
    ys = [yf + i * bd for i in range(depth + 1)]
    for y in ys[1:-1]:
        column(k, "s", xs[0], y, H, ch, r=0.27); column(k, "s", xs[-1], y, H, ch, r=0.27)
    zc = H + ch
    for (a, b) in ((( xs[0], yf), (xs[-1], yf)), ((xs[0], yb), (xs[-1], yb)), ((xs[0], yf), (xs[0], yb)), ((xs[-1], yf), (xs[-1], yb))):
        beam(k, "s", (a[0], a[1], zc - 0.18), (b[0], b[1], zc - 0.18), 0.42, 0.46, "wood_red")
    for i, x in enumerate(xs):
        dougong(k, "s", x, yf, zc + 0.2, "x", -1.0, 1.0); dougong(k, "s", x, yb, zc + 0.2, "x", 1.0, 1.0)
    for i in range(bays):
        xm = (xs[i] + xs[i + 1]) / 2
        dougong(k, "s", xm, yf, zc + 0.2, "x", -1.0, 0.85); dougong(k, "s", xm, yb, zc + 0.2, "x", 1.0, 0.85)
    for j, y in enumerate(ys):
        if j in (0, depth): continue
        dougong(k, "s", xs[0], y, zc + 0.2, "y", -1.0, 0.85); dougong(k, "s", xs[-1], y, zc + 0.2, "y", 1.0, 0.85)
    # walls (recessed behind the columns), doors and lattice windows
    th = 0.55
    wzt = zc - 0.4
    hxw = BW / 2 - 0.15; hyw = BD / 2 - 0.15
    f_ops = []
    for i in range(bays):
        xm = (xs[i] + xs[i + 1]) / 2; w = ws[i]
        c = abs(i - (bays - 1) / 2)
        if c < 0.5: f_ops.append((xm - 1.45, xm + 1.45, H, H + 4.0, "door"))
        elif c < 1.5: f_ops.append((xm - 1.15, xm + 1.15, H + 1.1, H + 3.7, "win"))
        elif c < 2.5 and bays == 7: f_ops.append((xm - 0.9, xm + 0.9, H + 1.3, H + 3.4, "win"))
    b_ops = [(((xs[i] + xs[i + 1]) / 2) - 0.9, ((xs[i] + xs[i + 1]) / 2) + 0.9, H + 1.6, H + 3.5, "win") for i in range(1, bays - 1, 2)]
    s_ops = [(-bd * (depth / 2 - 0.5 - j) - 0.8, -bd * (depth / 2 - 0.5 - j) + 0.8, H + 1.5, H + 3.5, "win") for j in range(depth)]
    with k.at(y=yc):
        ring(k, "s", "wall_plaster", hxw, hyw, H, wzt, th, {"f": f_ops, "b": b_ops, "r": s_ops, "l": s_ops}, door_kw=dict(leaf="wood_red", studs=True),
             win_kw=dict(lattice=4))
    # lower red wainscot band on the walls (visual weight) and inner floor
    # ---- roofs
    ex_wall = BW / 2 + 0.2; ey_wall = BD / 2 + 0.2
    ov = 2.9
    ze = zc + 0.55
    ey = ey_wall + ov
    zr = ze + 0.46 * ey
    sh = Shape(a=1.35, up=0.06, corner=0.45, thick=0.32)
    nu = max(10, int((BW + 2 * ov) / 1.6))
    for grp in ("i", "r"):
        hole = Hole(BW * 0.16, -ey * 0.45, BW * 0.17, ey * 0.38, seed=2.1) if grp == "r" else None
        with k.at(y=yc):
            hip_roof(k, grp, ex_wall, ey_wall, ze, zr, ov, sh, nu=nu, nv=8, hole=hole, trim="roof_tile" if grp == "i" else "roof_tile_dark", fin_tip="bronze", seed=3)
    rubble(k, 0, yc, BW * 0.42, BD * 0.46, 1.6, 120, seed=11, beams=14, base_z=H)
    segs = fp_rect(px0, py0, px1, py1, 0.6)
    return dict(segs=segs, circles=[], h=zr + 1.5, fig=(sw_c / 2 + 2.2, py0 - 5.2),
                fire=[G(BW * 0.1, yc - ey * 0.4, ze + 2.0) + [3.2], G(-BW * 0.28, yc, zr - 1.2) + [3.0], G(BW * 0.3, yc + ey * 0.3, ze + 1.6) + [3.0]],
                smoke=[G(0, yc, zr + 1.0) + [5.0]], dust=G(0, yc, H + 2.5) + [9.0], brk=0)

def _stud(zz): return dict(leaf="wood_red", studs=True, stud_trim="gold")

def palace(k):
    nb, nd = 7, 3
    bw, cw, bd = 3.8, 5.0, 4.0
    ws, xs = _bays(nb, bw, cw)
    BW = sum(ws); BD = nd * bd
    # two-tier platform
    H1, H2 = 1.5, 3.0
    m2 = (3.4, 7.0, 3.4)           # side, front, back margin of the upper tier round the colonnade
    PW2 = BW + 2 * m2[0]; PD2 = BD + m2[1] + m2[2]
    PW1 = PW2 + 5.0; PD1 = PD2 + 4.6 + 2.4
    y_f = -PD2 / 2 + m2[1]; y_b = y_f + BD; yc = (y_f + y_b) / 2
    # lower tier is shifted so that its front steps out further
    x1a, x1b = -PW1 / 2, PW1 / 2
    y1a = -PD2 / 2 - 4.6; y1b = PD2 / 2 + 2.4
    x2a, x2b, y2a, y2b = -PW2 / 2, PW2 / 2, -PD2 / 2, PD2 / 2
    platform(k, "b", x1a, y1a, x1b, y1b, H1)
    k.box("b", "stone", (x2a, y2a, H1 - 0.01), (x2b, y2b, H2 - 0.16), taper=0.08) if False else None
    with k.at(0, 0, H1):
        platform(k, "b", x2a, y2a, x2b, y2b, H2 - H1)
    # stairs: wide central flights with a carved ramp, side flights
    wc = 8.6
    for (yedge, hh, z0, gaps_list) in ((y1a, H1, 0.0, None), (y2a, H2 - H1, H1, None)):
        with k.at(0, 0, z0):
            L = stair_flight(k, "b", 0.0, wc, yedge, hh, run=0.5)
            rp = 1.5
            nstep = max(2, int(round(hh / 0.19)))
            k.face("b", "stone_dark", [(-rp / 2, yedge, hh + 0.02), (rp / 2, yedge, hh + 0.02), (rp / 2, yedge - nstep * 0.5, 0.02), (-rp / 2, yedge - nstep * 0.5, 0.02)], facing=(0, -0.3, 1))
            for sg in (-1, 1):
                xx = sg * (BW / 2 - 1.5)
                stair_flight(k, "b", xx, 2.8, yedge, hh, run=0.5)
    g1 = [(-wc / 2 - 0.6, wc / 2 + 0.6)] + [(sg * (BW / 2 - 1.5) - 1.4 - 0.6, sg * (BW / 2 - 1.5) + 1.4 + 0.6) for sg in (-1, 1)]
    rim_balus(k, "b", x1a, y1a, x1b, y1b, H1, gaps_front=g1, spacing=2.4)
    with k.at(0, 0, H1):
        rim_balus(k, "b", x2a, y2a, x2b, y2b, 0.0, gaps_front=g1, spacing=2.4)
    # ---- storey 1: colonnade + inner cella wall
    ch1 = 5.2
    zc1 = H2 + ch1
    for x in xs:
        for y in (y_f, y_b): column(k, "s", x, y, H2, ch1, r=0.3)
    ys = [y_f + i * bd for i in range(nd + 1)]
    for y in ys[1:-1]:
        for x in (xs[0], xs[-1]): column(k, "s", x, y, H2, ch1, r=0.3)
    for (a_, b_) in (((xs[0], y_f), (xs[-1], y_f)), ((xs[0], y_b), (xs[-1], y_b)), ((xs[0], y_f), (xs[0], y_b)), ((xs[-1], y_f), (xs[-1], y_b))):
        beam(k, "s", (a_[0], a_[1], zc1 - 0.2), (b_[0], b_[1], zc1 - 0.2), 0.46, 0.5, "wood_red")
    for x in xs:
        for y in (y_f, y_b):
            k.cyl("s", "gold", x, y, H2 + ch1 - 0.75, H2 + ch1 - 0.6, 0.34, 0.34, seg=10)
    for i, x in enumerate(xs):
        dougong(k, "s", x, y_f, zc1 + 0.25, "x", -1.0, 1.1); dougong(k, "s", x, y_b, zc1 + 0.25, "x", 1.0, 1.1)
    for i in range(nb):
        xm = (xs[i] + xs[i + 1]) / 2
        dougong(k, "s", xm, y_f, zc1 + 0.25, "x", -1.0, 0.95); dougong(k, "s", xm, y_b, zc1 + 0.25, "x", 1.0, 0.95)
    for j, y in enumerate(ys):
        if j in (0, nd): continue
        dougong(k, "s", xs[0], y, zc1 + 0.25, "y", -1.0, 0.95); dougong(k, "s", xs[-1], y, zc1 + 0.25, "y", 1.0, 0.95)
    inset = 2.5
    hxi = BW / 2 - inset; hyi = BD / 2 - inset
    th = 0.6
    f_ops = [(-1.6, 1.6, H2, H2 + 4.2, "door")] + [(sg * 5.4 - 1.0, sg * 5.4 + 1.0, H2 + 1.2, H2 + 3.8, "win") for sg in (-1, 1)] + \
            [(sg * 9.4 - 1.0, sg * 9.4 + 1.0, H2 + 1.2, H2 + 3.8, "win") for sg in (-1, 1)]
    with k.at(y=yc):
        ring(k, "s", "wall_plaster", hxi, hyi, H2, zc1 - 0.5, th, {"f": f_ops, "b": [(-1.0, 1.0, H2 + 1.3, H2 + 3.6, "win")]},
             door_kw=dict(leaf="wood_red", studs=True, stud_trim="gold"), win_kw=dict(lattice=4))
    # red band along the inner wall top (architrave)
    with k.at(y=yc):
        for (a_, b_) in (((-hxi, -hyi), (hxi, -hyi)), ((-hxi, hyi), (hxi, hyi)), ((-hxi, -hyi), (-hxi, hyi)), ((hxi, -hyi), (hxi, hyi))):
            beam(k, "s", (a_[0], a_[1], zc1 - 0.35), (b_[0], b_[1], zc1 - 0.35), 0.7, 0.6, "wood_red")
    # ---- storey 2: wall ring with lattice windows between red columns
    z2 = zc1 + 1.15
    ch2 = 4.3
    zc2 = z2 + ch2
    hx2 = hxi + 0.1; hy2 = hyi + 0.1
    nbu = 5
    xu = [-hx2 + i * (2 * hx2 / nbu) for i in range(nbu + 1)]
    yu = [-hy2 + i * (2 * hy2 / 2) for i in range(3)]
    ops2 = {"f": [((xu[i] + xu[i + 1]) / 2 - 1.2, (xu[i] + xu[i + 1]) / 2 + 1.2, z2 + 0.9, z2 + 3.7, "win") for i in range(nbu)],
            "b": [((xu[i] + xu[i + 1]) / 2 - 1.0, (xu[i] + xu[i + 1]) / 2 + 1.0, z2 + 1.2, z2 + 3.5, "win") for i in range(nbu)],
            "r": [(-1.2, 1.2, z2 + 0.9, z2 + 3.7, "win")], "l": [(-1.2, 1.2, z2 + 0.9, z2 + 3.7, "win")]}
    with k.at(y=yc):
        ring(k, "s", "wall_plaster", hx2, hy2, z2, zc2 - 0.4, th, ops2, frame={"f": xu, "b": xu}, frame_trim="wood_red", win_kw=dict(lattice=5))
        for x in xu:
            for y in (-hy2 - 0.1, hy2 + 0.1): column(k, "s", x, y, z2, ch2, r=0.24, base=False)
        for y in yu[1:-1]:
            for x in (-hx2 - 0.1, hx2 + 0.1): column(k, "s", x, y, z2, ch2, r=0.24, base=False)
        for (a_, b_) in (((-hx2 - 0.1, -hy2 - 0.1), (hx2 + 0.1, -hy2 - 0.1)), ((-hx2 - 0.1, hy2 + 0.1), (hx2 + 0.1, hy2 + 0.1)), ((-hx2 - 0.1, -hy2 - 0.1), (-hx2 - 0.1, hy2 + 0.1)), ((hx2 + 0.1, -hy2 - 0.1), (hx2 + 0.1, hy2 + 0.1))):
            beam(k, "s", (a_[0], a_[1], zc2 - 0.2), (b_[0], b_[1], zc2 - 0.2), 0.4, 0.45, "wood_red")
        for x in xu:
            dougong(k, "s", x, -hy2 - 0.1, zc2 + 0.2, "x", -1.0, 0.95); dougong(k, "s", x, hy2 + 0.1, zc2 + 0.2, "x", 1.0, 0.95)
        for i in range(nbu):
            xm = (xu[i] + xu[i + 1]) / 2
            dougong(k, "s", xm, -hy2 - 0.1, zc2 + 0.2, "x", -1.0, 0.85); dougong(k, "s", xm, hy2 + 0.1, zc2 + 0.2, "x", 1.0, 0.85)
    # lanterns under the lower eave
    ex1 = BW / 2 + 2.0; ey1 = BD / 2 + 2.0
    for i in range(nb):
        xm = (xs[i] + xs[i + 1]) / 2
        lantern(k, "s", xm, y_f - 1.7, zc1 + 0.55 - 0.2, r=0.34, cord=0.3)
    for j in range(nd):
        ym = (ys[j] + ys[j + 1]) / 2
        for sg in (-1, 1): lantern(k, "s", sg * (BW / 2 + 1.7), ym, zc1 + 0.35, r=0.3, cord=0.3)
    # ---- roofs
    slp = Shape(a=1.2, up=0.04, corner=0.30, thick=0.30)
    sh = Shape(a=1.35, up=0.06, corner=0.55, thick=0.34)
    zm1 = z2 + 1.0
    ze1 = zc1 + 0.25
    ov2 = 3.1
    ze2 = zc2 + 0.6
    ey2 = hy2 + 0.2 + ov2
    zr = ze2 + 0.46 * ey2
    for grp in ("i", "r"):
        hole = Hole(BW * 0.14, -ey2 * 0.4, BW * 0.14, ey2 * 0.38, seed=1.7) if grp == "r" else None
        tr = "roof_tile_dark"
        with k.at(y=yc):
            skirt(k, grp, hx2 + 0.5, hy2 + 0.5, zm1, ex1, ey1, ze1, slp, nu=22, nv=5, trim=tr, under="wood_red")
            hip_roof(k, grp, hx2 + 0.2, hy2 + 0.2, ze2, zr, ov2, sh, nu=18, nv=8, hole=hole, trim=tr, under="wood_red", fin_tip="gold", seed=4)
            if grp == "i":
                phoenix(k, grp, 0, 0, zr + 0.55, s=1.25)
    rubble(k, 0, yc, BW * 0.4, BD * 0.45, 1.8, 140, seed=21, beams=16, base_z=H2)
    segs = fp_rect(x1a, y1a, x1b, y1b, 0.7)
    return dict(segs=segs, circles=[], h=zr + 3.0, fig=(wc / 2 + 3.0, y1a - 4.5),
                fire=[G(BW * 0.1, yc - ey2 * 0.4, ze2 + 2.0) + [3.6], G(-BW * 0.25, yc, zr - 1.0) + [3.4], G(BW * 0.3, yc + ey2 * 0.3, ze2 + 1.5) + [3.2], G(0, yc - ey1, ze1 + 0.6) + [2.4]],
                smoke=[G(0, yc, zr + 1.0) + [6.0]], dust=G(0, yc, H2 + 3.0) + [11.0], brk=0)

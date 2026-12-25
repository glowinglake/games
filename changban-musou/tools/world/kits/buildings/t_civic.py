"""Civic and ritual structures: shrine, pagoda (3-5 tiers), paifang, altar, stone lion (2 mirror variants), stele, well."""
import math, random
from mathutils import Vector
from lib import *
from arch import *

def flag(k, grp, x, y, z, w, h, trim, sgn=1.0, wave=0.25, n=6, phase=0.0):
    """Banner hanging from a pole at (x, y, z) streaming along +x*sgn with a gentle wave (double sided)."""
    P = []
    for j in range(2):
        row = []
        for i in range(n + 1):
            u = i / n
            row.append(Vector((x + sgn * w * u, y + wave * math.sin(u * 5.0 + phase) * u, z - h * j * (1.0 - 0.25 * u))))
        P.append(row)
    k.grid(grp, trim, P, facing=(0, -1, 0)); k.grid(grp, trim, P, facing=(0, 1, 0))

def shrine(k):
    PW, PD = 10.4, 9.6
    H = 0.95
    px0, px1, py0, py1 = -PW / 2, PW / 2, -PD / 2, PD / 2
    bw = 2.5
    xs = [-1.5 * bw, -0.5 * bw, 0.5 * bw, 1.5 * bw]
    yf = py0 + 3.6; yb = yf + 4.2; yc = (yf + yb) / 2
    platform(k, "b", px0, py0, px1, py1, H, taper=0.06)
    stair_flight(k, "b", 0.0, 3.0, py0, H, run=0.45, cheek=0.4)
    rim_balus(k, "b", px0, py0, px1, py1, H, gaps_front=[(-1.9, 1.9)], spacing=1.8)
    ch = 3.7
    zc = H + ch
    for x in xs:
        column(k, "s", x, yf, H, ch, r=0.23); column(k, "s", x, yb, H, ch, r=0.23)
    for x in (xs[0], xs[-1]): column(k, "s", x, yc, H, ch, r=0.23)
    for (a, b) in (((xs[0], yf), (xs[-1], yf)), ((xs[0], yb), (xs[-1], yb)), ((xs[0], yf), (xs[0], yb)), ((xs[-1], yf), (xs[-1], yb))):
        beam(k, "s", (a[0], a[1], zc - 0.15), (b[0], b[1], zc - 0.15), 0.34, 0.38, "wood_red")
    for x in xs:
        dougong(k, "s", x, yf, zc + 0.2, "x", -1.0, 0.85); dougong(k, "s", x, yb, zc + 0.2, "x", 1.0, 0.85)
    for i in range(3):
        xm = (xs[i] + xs[i + 1]) / 2
        dougong(k, "s", xm, yf, zc + 0.2, "x", -1.0, 0.75)
    with k.at(y=yc):
        hh = (yb - yf) / 2
        ring(k, "s", "wall_plaster", 3.6, hh - 0.1, H, zc - 0.35, 0.45,
             {"f": [(-1.0, 1.0, H, H + 3.0, "door"), (-3.1, -1.7, H + 1.0, H + 2.7, "win"), (1.7, 3.1, H + 1.0, H + 2.7, "win")], "r": [], "l": []},
             door_kw=dict(leaf="wood_red", studs=True, stud_trim="bronze"), win_kw=dict(lattice=3))
    ex, ey = 3.75, 2.2
    ov = 2.0
    ze = zc + 0.45
    zm = ze + 1.3; zr = zm + 1.7
    shl = Shape(a=1.2, up=0.05, corner=0.45, thick=0.26); shu = Shape(a=1.35, up=0, corner=0, t_up=1.0, thick=0.26)
    for grp in ("i", "r"):
        hole = Hole(0.4, 0.0, 1.6, 1.4, seed=2.8) if grp == "r" else None
        trm = "roof_tile" if grp == "i" else "roof_tile_dark"
        with k.at(y=yc):
            skirt(k, grp, ex - 0.9, ey - 0.4, zm, ex + ov, ey + ov, ze, shl, nu=14, nv=5, hole=hole, trim=trm)
            gable_roof(k, grp, ex - 0.9, ey - 0.4, zm, zr, 0.0, 0.35, shu, nu=12, nv=6, hole=hole, fill="wall_plaster", fin_tip="bronze", trim=trm)
    # incense burner (bronze tripod ding) on a stone base in front of the stairs
    by = py0 - 4.2
    k.cyl("b", "stone", 0, by, 0, 0.45, 0.95, 0.85, seg=8, top_trim="stone_dark")
    k.cyl("b", "stone_dark", 0, by, 0.45, 0.6, 0.9, 0.9, seg=8)
    for a in (0.0, 2.094, 4.189):
        k.cyl("s", "bronze", 0.42 * math.cos(a + 0.5), by + 0.42 * math.sin(a + 0.5), 0.6, 1.15, 0.1, 0.07, seg=6)
    k.cyl("s", "bronze", 0, by, 1.1, 1.75, 0.58, 0.5, seg=10, top=False)
    k.cyl("s", "stone_dark", 0, by, 1.7, 1.72, 0.5, 0.5, seg=10)
    for sg in (-1, 1):
        k.box("s", "bronze", (sg * 0.54 - 0.05, by - 0.08, 1.55), (sg * 0.54 + 0.05, by + 0.08, 1.95))
    k.cyl("s", "bronze", 0, by, 1.72, 2.0, 0.33, 0.06, seg=10)
    rubble(k, 0, yc, 3.6, 2.1, 1.1, 70, seed=15, beams=8, base_z=H)
    segs = fp_rect(px0, py0, px1, py1, 0.55)
    return dict(segs=segs, circles=[[0.0, round(-by, 3), 0.95]], h=zr + 1.5, fig=(2.6, py0 - 6.4),
                fire=[G(0.5, yc, zr - 0.8) + [2.0], G(-2.0, yc - 1.0, zm + 0.2) + [1.8], G(2.2, yc + 1.0, zm + 0.2) + [1.8]],
                smoke=[G(0, yc, zr + 0.6) + [3.2]], dust=G(0, yc, H + 1.8) + [6.0], brk=0)

def pagoda(k, tiers=3):
    n = tiers
    H = 1.1
    w0 = 3.5
    wi = lambda i: w0 - 0.42 * i
    pb = w0 + 1.7
    platform(k, "b", -pb, -pb, pb, pb, H, taper=0.05)
    stair_flight(k, "b", 0.0, 2.8, -pb, H, run=0.45, cheek=0.4)
    z = H
    tier_info = []
    for i in range(n):
        w = wi(i)
        wh = 3.3 - 0.08 * i
        zt = z + wh
        # columns at corners and mid faces, plaster walls with a lattice window per face, red timber frame
        for sx in (-1, 0, 1):
            for sy in (-1, 1):
                column(k, "s", sx * w, sy * w, z, wh, r=0.2 - 0.01 * i, base=(i == 0), seg=8)
        for sy in (-1, 1):
            column(k, "s", -w, 0, z, wh, r=0.2 - 0.01 * i, base=(i == 0), seg=8) if sy < 0 else column(k, "s", w, 0, z, wh, r=0.2 - 0.01 * i, base=(i == 0), seg=8)
        ops = {"f": [(-0.9, 0.9, z, z + 2.5, "door")] if i == 0 else [(-0.9, 0.9, z + 0.7, z + 2.6, "win")],
               "b": [(-0.8, 0.8, z + 0.8, z + 2.5, "win")], "r": [(-0.8, 0.8, z + 0.8, z + 2.5, "win")] if i < 2 else [], "l": [(-0.8, 0.8, z + 0.8, z + 2.5, "win")] if i < 2 else []}
        ring(k, "s", "wall_plaster", w - 0.08, w - 0.08, z, zt - 0.3, 0.4, ops, door_kw=dict(leaf="wood_red", studs=True), win_kw=dict(lattice=2))
        beam(k, "s", (-w, -w, zt - 0.2), (w, -w, zt - 0.2), 0.34, 0.36, "wood_red"); beam(k, "s", (-w, w, zt - 0.2), (w, w, zt - 0.2), 0.34, 0.36, "wood_red")
        beam(k, "s", (-w, -w, zt - 0.2), (-w, w, zt - 0.2), 0.34, 0.36, "wood_red"); beam(k, "s", (w, -w, zt - 0.2), (w, w, zt - 0.2), 0.34, 0.36, "wood_red")
        for sx in (-1, 1):
            dougong(k, "s", sx * w, -w, zt + 0.1, "x", -1.0, 0.7, lite=True); dougong(k, "s", sx * w, w, zt + 0.1, "x", 1.0, 0.7, lite=True)
        dougong(k, "s", 0, -w, zt + 0.1, "x", -1.0, 0.6, lite=True); dougong(k, "s", 0, w, zt + 0.1, "x", 1.0, 0.6, lite=True)
        dougong(k, "s", -w, 0, zt + 0.1, "y", -1.0, 0.6, lite=True); dougong(k, "s", w, 0, zt + 0.1, "y", 1.0, 0.6, lite=True)
        ov = 1.6 - 0.06 * i
        tier_info.append((w, zt, ov))
        z = zt + 0.95
        if i < n - 1:
            # balcony deck and rail of the next storey
            wn = wi(i + 1)
            k.box("s", "wood_plank", (-w - 0.1, -w - 0.1, zt + 0.55), (w + 0.1, w + 0.1, zt + 0.95), top=True)
            balus(k, "s", [(-w + 0.1, -w + 0.1), (w - 0.1, -w + 0.1), (w - 0.1, w - 0.1), (-w + 0.1, w - 0.1)], zt + 0.95, spacing=1.4, ph=0.7, trim="wood_red", closed=True) if False else None
    sh = Shape(a=1.2, up=0.04, corner=0.40, thick=0.26)
    top_z = 0.0
    for grp in ("i", "r"):
        for i, (w, zt, ov) in enumerate(tier_info):
            last = (i == n - 1)
            trm = "roof_tile" if grp == "i" else "roof_tile_dark"
            hole = Hole(w * 0.2, -w * 0.3, w * 0.7, w * 0.6, seed=1.1 + i) if (grp == "r" and i >= n - 2) else None
            if not last:
                skirt(k, grp, w - 0.1, w - 0.1, zt + 0.95, w + ov, w + ov, zt + 0.25, sh, nu=7, nv=3, hole=hole, trim=trm)
            else:
                rise = 0.55 * (w + ov)
                hip_roof(k, grp, w, w, zt + 0.25, zt + 0.25 + rise, ov, sh, rl=0.0, nu=9, nv=6, hole=hole, trim=trm, fin_tip="gold")
                top_z = zt + 0.25 + rise
                if grp == "i":
                    k.cyl(grp, "bronze", 0, 0, top_z + 0.2, top_z + 3.2, 0.12, 0.07, seg=8)
                    for rr, zz in ((0.5, 1.1), (0.42, 1.7), (0.34, 2.25), (0.26, 2.7)):
                        k.cyl(grp, "bronze", 0, 0, top_z + zz, top_z + zz + 0.16, rr, rr * 0.8, seg=10)
                    k.ell(grp, "gold", (0, 0, top_z + 3.35), (0.2, 0.2, 0.3), 6, 4)
    rubble(k, 0, 0, w0 * 0.95, w0 * 0.95, 1.7, 90, seed=40 + n, beams=10, base_z=H)
    segs = fp_rect(-pb, -pb, pb, pb, 0.6)
    zr = top_z
    return dict(segs=segs, circles=[], h=zr + 3.5, fig=(2.3, -pb - 3.0),
                fire=[G(0, 0, zr - 1.0) + [2.0], G(w0 * 0.5, -w0 * 0.4, tier_info[0][1] + 1.0) + [1.8], G(-w0 * 0.4, w0 * 0.3, tier_info[min(1, n - 1)][1] + 0.8) + [1.6]],
                smoke=[G(0, 0, zr + 1.0) + [3.0]], dust=G(0, 0, 2.5) + [7.0], brk=0)

def paifang(k):
    cw, sw = 4.8, 3.2
    px = [-(cw / 2 + sw), -cw / 2, cw / 2, cw / 2 + sw]
    ph = 6.3
    for i, x in enumerate(px):
        k.box("b", "stone", (x - 0.7, -0.7, 0), (x + 0.7, 0.7, 0.8), top_trim="stone_dark", taper=0.05)
        k.box("s", "stone", (x - 0.38, -0.38, 0.8), (x + 0.38, 0.38, ph), taper=0.03, top_trim="stone_dark")
        if i in (0, 3):
            sg = -1 if i == 0 else 1
            for yy in (-0.62, 0.62):
                with k.at(x + sg * 0.0, yy * 1.0, 0.45, rx=0.0):
                    k.cyl("b", "stone", sg * 0.0, 0.0, -0.45, -0.45, 0.0, 0.0) if False else None
            # drum-stones (hugging the outer posts)
            for sgy in (-1, 1):
                with k.at(x, sgy * 0.95, 0.5, rx=math.pi / 2):
                    k.cyl("b", "stone", 0, 0, -0.14, 0.14, 0.42, 0.42, seg=10, top=True, bottom=True)
    zl1, zl2 = 4.7, 5.55
    for a, b, zz, wd in ((px[0], px[3], zl1, 0.5), (px[1], px[2], zl2, 0.5)):
        for yy in (-0.0,):
            beam(k, "s", (a - 0.6, 0, zz), (b + 0.6, 0, zz), 0.8, wd, "wood_red")
    for (a, b) in ((px[0], px[1]), (px[1], px[2]), (px[2], px[3])):
        beam(k, "s", (a, 0, zl1 - 0.7), (b, 0, zl1 - 0.7), 0.5, 0.32, "wood_dark")
    # plaque between the lintels
    k.box("s", "wood_dark", (-1.3, -0.18, zl1 + 0.4), (1.3, 0.18, zl2 - 0.4), top=True)
    k.box("s", "gold", (-1.22, -0.2, zl1 + 0.46), (1.22, -0.18, zl1 + 0.52), top=False, sides="f")
    k.box("s", "gold", (-1.22, -0.2, zl2 - 0.46), (1.22, -0.18, zl2 - 0.4), top=False, sides="f")
    for x in px:
        dougong(k, "s", x, 0, ph + 0.05, "x", -1.0, 0.8)
    for xm in ((px[0] + px[1]) / 2, 0.0, (px[2] + px[3]) / 2):
        dougong(k, "s", xm, 0, ph + 0.05, "x", -1.0, 0.7)
    sh = Shape(a=1.3, up=0.05, corner=0.35, thick=0.2)
    # three small roofs: high one over the centre span, lower ones over the side spans
    for grp in ("i", "r"):
        trm = "roof_tile" if grp == "i" else "roof_tile_dark"
        hole = Hole(0.0, 0.0, 1.5, 0.9, seed=1.0) if grp == "r" else None
        hip_roof(k, grp, cw / 2 - 0.2, 0.55, ph + 0.75, ph + 0.75 + 1.4, 1.1, sh, nu=10, nv=5, hole=hole, trim=trm, fin_tip="gold")
        for sg in (-1, 1):
            with k.at(sg * (cw / 2 + sw / 2)):
                hip_roof(k, grp, sw / 2 - 0.2, 0.55, ph - 0.15, ph - 0.15 + 1.1, 0.9, sh, nu=7, nv=4, trim=trm, fin=False)
    rubble(k, 0, 0, 5.5, 1.2, 1.0, 60, seed=71, beams=6)
    segs = []
    for x in px:
        segs.append([round(x, 3), -0.35, round(x, 3), 0.35, 0.6])
    return dict(segs=segs, circles=[], h=ph + 3.2, fig=(1.5, -3.0),
                fire=[G(0, 0, ph + 1.6) + [2.0], G(px[0], 0, ph + 0.4) + [1.2], G(px[3], 0, ph + 0.4) + [1.2]],
                smoke=[G(0, 0, ph + 2.6) + [2.8]], dust=G(0, 0, 2.0) + [6.0], brk=1)

def altar(k):
    R = [9.0, 6.4, 3.8]
    hs = [0.8, 0.8, 0.9]
    z = 0.0
    tops = ["stone_paving", "stone_paving", "wall_rammed"]
    for i in range(3):
        k.cyl("b", "stone", 0, 0, z, z + hs[i], R[i], R[i] - 0.08, seg=28, top_trim=tops[i])
        k.cyl("b", "stone_dark", 0, 0, z + hs[i] - 0.14, z + hs[i], R[i] + 0.05, R[i] + 0.05, seg=28, top_trim=tops[i])
        k.cyl("b", "stone_dark", 0, 0, z, z + 0.2, R[i] + 0.1, R[i] + 0.1, seg=28, top=False)
        z += hs[i]
    # four stair flights per tier boundary (N E S W)
    zb = 0.0
    for i in range(3):
        for a in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
            with k.at(0, 0, zb, yaw=a):
                stair_flight(k, "b", 0.0, 2.8, -R[i] + 0.7, hs[i], run=0.5, cheek=0.35, n=4)
        zb += hs[i]
    zt = z
    # offering table and bronze burner on the top tier
    k.box("b", "stone", (-1.2, -0.7, zt), (1.2, 0.7, zt + 0.9), top_trim="stone_dark")
    k.cyl("s", "bronze", 0, 0, zt + 0.9, zt + 1.5, 0.45, 0.38, seg=10, top=False)
    k.cyl("s", "bronze", 0, 0, zt + 1.5, zt + 1.66, 0.52, 0.52, seg=10)
    # eight banner poles on the middle tier
    cols = ["cloth_blue", "cloth_red", "cloth_canvas", "cloth_black"]
    zm = hs[0] + hs[1]
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        px = (R[1] - 0.55) * math.cos(a); py = (R[1] - 0.55) * math.sin(a)
        k.cyl("s", "wood_red", px, py, zm - hs[1] + hs[0] - 0.0 + 0.0 if False else hs[0], hs[0] + hs[1] + 6.2, 0.13, 0.09, seg=6) if False else k.cyl("s", "wood_red", px, py, hs[0] + hs[1], hs[0] + hs[1] + 6.2, 0.14, 0.09, seg=6)
        k.ell("s", "gold", (px, py, hs[0] + hs[1] + 6.35), (0.16, 0.16, 0.2), 6, 4)
        k.box("s", "stone_dark", (px - 0.3, py - 0.3, hs[0] + hs[1]), (px + 0.3, py + 0.3, hs[0] + hs[1] + 0.35))
        flag(k, "i", px + 0.1, py, hs[0] + hs[1] + 6.0, 2.6, 1.7, cols[i % 4], sgn=1.0, phase=i)
    # ruined variant: poles broken and leaning, flags burnt
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        px = (R[1] - 0.55) * math.cos(a); py = (R[1] - 0.55) * math.sin(a)
        L = 1.5 + (i % 3) * 1.3
        k.tube("r", "charred", [(px, py, hs[0] + hs[1] + 0.2), (px + 0.2 * L * math.cos(a), py + 0.2 * L * math.sin(a), hs[0] + hs[1] + L)], 0.26, 0.26, taper=lambda u: 1.0 - 0.3 * u)
        if i % 2 == 0:
            flag(k, "r", px + 0.1, py, hs[0] + hs[1] + 0.7 * L, 1.8, 0.8, "charred", sgn=1.0, phase=i)
    rubble(k, 0, 0, 2.8, 2.8, 0.7, 40, seed=91, beams=6, base_z=z)
    return dict(segs=[], circles=[[0.0, 0.0, 8.7]], h=zt + 7.0, fig=(2.0, -R[0] - 3.2),
                fire=[G(px, py, hs[0] + hs[1] + 3.0) + [1.6] for px, py in ((3.0, 0.0), (-3.0, 0.0), (0.0, 3.0))],
                smoke=[G(0, 0, zt + 4.0) + [3.0]], dust=G(0, 0, zt + 1.0) + [6.0], brk=1)

def lion(k, mirror=False):
    sx = -1.0 if mirror else 1.0
    k.box("b", "stone", (-0.85, -1.0, 0), (0.85, 1.0, 0.55), top_trim="stone_dark", taper=0.05)
    k.box("b", "stone_dark", (-0.92, -1.07, 0.55), (0.92, 1.07, 0.7), top=True)
    with k.at(sx=sx):
        z0 = 0.7
        k.ell("s", "stone", (0, 0.25, z0 + 0.55), (0.5, 0.6, 0.5), 8, 6)            # haunches
        k.ell("s", "stone", (0, -0.3, z0 + 0.8), (0.46, 0.46, 0.7), 8, 6)           # chest
        for dx in (-0.25, 0.25):
            k.box("s", "stone", (dx - 0.1, -0.7, z0), (dx + 0.1, -0.5, z0 + 0.9), top=True)   # front legs
            k.box("s", "stone", (dx - 0.12, -0.84, z0), (dx + 0.12, -0.6, z0 + 0.12), top=True)   # paws
        k.ell("s", "stone", (0, -0.45, z0 + 1.55), (0.36, 0.34, 0.36), 8, 6)         # head
        for a in range(8):                                                           # mane: ring of curls
            ang = a * math.pi / 4
            k.ell("s", "stone", (0.42 * math.cos(ang), -0.28 + 0.12 * math.sin(ang), z0 + 1.52 + 0.4 * math.sin(ang)), (0.17, 0.17, 0.17), 5, 4)
        k.box("s", "stone", (-0.2, -0.85, z0 + 1.38), (0.2, -0.55, z0 + 1.62), top=True)   # muzzle
        k.box("s", "stone_dark", (-0.1, -0.87, z0 + 1.52), (0.1, -0.84, z0 + 1.6), top=False, sides="f")  # nose
        for dx in (-0.27, 0.27):
            k.box("s", "stone", (dx - 0.07, -0.5, z0 + 1.82), (dx + 0.07, -0.4, z0 + 1.98), top=True)  # ears
            k.box("s", "stone_dark", (dx - 0.06, -0.66, z0 + 1.62), (dx + 0.06, -0.62, z0 + 1.7), top=False, sides="f")  # eyes
        k.tube("s", "stone", [(0, 0.75, z0 + 0.4), (0.1, 0.95, z0 + 0.9), (0.0, 0.85, z0 + 1.35)], 0.22, 0.2, taper=lambda u: 1.0 - 0.4 * u)   # tail
        if not mirror:
            k.ell("s", "stone_dark", (0.3, -0.72, z0 + 0.2), (0.2, 0.2, 0.2), 8, 6)  # ball under the right paw
        else:
            k.ell("s", "stone_dark", (0.3, -0.72, z0 + 0.12), (0.17, 0.2, 0.12), 6, 4)  # cub
    rubble(k, 0, 0, 1.0, 1.0, 0.5, 14, seed=5 + int(mirror), beams=0, trims=("stone", "stone_dark"))
    return dict(segs=[], circles=[[0.0, 0.0, 0.92]], h=3.0, fig=(1.5, -1.6), fire=[], smoke=[], dust=G(0, 0, 0.8) + [1.8], brk=1)

def stele(k):
    # turtle base (Bixi)
    k.ell("b", "stone", (0, 0.0, 0.62), (1.0, 1.4, 0.5), 10, 6)
    k.ell("b", "stone_dark", (0, 0.0, 0.98), (0.78, 1.1, 0.16), 10, 4)
    k.tube("b", "stone", [(0, -1.1, 0.6), (0, -1.6, 0.7), (0, -1.9, 0.85)], 0.55, 0.5)
    k.ell("b", "stone", (0, -2.05, 0.82), (0.36, 0.42, 0.34), 8, 6)
    for sgx in (-1, 1):
        for sgy in (-1, 1):
            k.ell("b", "stone", (sgx * 0.95, sgy * 0.85, 0.28), (0.34, 0.5, 0.26), 6, 4)
    k.ell("b", "stone", (0, 1.45, 0.4), (0.2, 0.35, 0.16), 6, 4)
    zb = 1.1
    k.box("s", "stone_dark", (-0.7, -0.35, zb), (0.7, 0.35, zb + 0.18))
    z0 = zb + 0.18
    k.box("s", "stone", (-0.55, -0.2, z0), (0.55, 0.2, z0 + 2.7), taper=0.0, top=False)
    # crown with carved dragons (two bumps) and a name panel
    k.box("s", "stone", (-0.62, -0.26, z0 + 2.7), (0.62, 0.26, z0 + 3.1), taper=0.04)
    for sg in (-1, 1):
        k.ell("s", "stone_dark", (sg * 0.3, -0.27, z0 + 2.9), (0.2, 0.1, 0.16), 6, 4)
    k.cyl("s", "stone", 0, 0, z0 + 3.1, z0 + 3.3, 0.3, 0.12, seg=8)
    k.ell("s", "stone", (0, 0, z0 + 3.35), (0.16, 0.12, 0.12), 6, 4)
    k.box("s", "stone_dark", (-0.28, -0.205, z0 + 2.45), (0.28, -0.2, z0 + 2.62), top=False, sides="f")
    rnd = random.Random(3)
    for c in range(9):
        x = -0.4 + c * 0.1
        zz = z0 + 2.25
        while zz > z0 + 0.35:
            seg = rnd.uniform(0.2, 0.5)
            k.box("s", "stone_dark", (x - 0.025, -0.205, max(zz - seg, z0 + 0.3)), (x + 0.025, -0.2, zz), top=False, sides="f")
            zz -= seg + rnd.uniform(0.05, 0.1)
    rubble(k, 0, 0, 1.2, 1.6, 0.8, 26, seed=61, beams=0, trims=("stone", "stone_dark"))
    segs = fp_rect(-1.15, -2.3, 1.15, 1.8, 0.4)
    return dict(segs=segs, circles=[], h=zb + 0.18 + 3.4, fig=(1.7, -2.8), fire=[], smoke=[], dust=G(0, 0, 1.0) + [2.4], brk=1)

def well(k):
    seg = 8
    k.cyl("b", "stone", 0, 0, 0, 0.9, 0.98, 0.94, seg=seg, top=False)
    ring_pts_o = [(1.08 * math.cos(2 * math.pi * i / seg), 1.08 * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    ring_pts_i = [(0.66 * math.cos(2 * math.pi * i / seg), 0.66 * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        k.face("b", "stone_dark", [(ring_pts_o[i][0], ring_pts_o[i][1], 0.98), (ring_pts_o[j][0], ring_pts_o[j][1], 0.98), (ring_pts_i[j][0], ring_pts_i[j][1], 0.98), (ring_pts_i[i][0], ring_pts_i[i][1], 0.98)], facing=(0, 0, 1))
        k.face("b", "stone_dark", [(ring_pts_o[i][0], ring_pts_o[i][1], 0.9), (ring_pts_o[j][0], ring_pts_o[j][1], 0.9), (ring_pts_o[j][0], ring_pts_o[j][1], 0.98), (ring_pts_o[i][0], ring_pts_o[i][1], 0.98)],
               out=(0, 0, 0.94))
        k.face("b", "stone", [(ring_pts_i[i][0], ring_pts_i[i][1], 0.98), (ring_pts_i[j][0], ring_pts_i[j][1], 0.98), (ring_pts_i[j][0], ring_pts_i[j][1], 0.1), (ring_pts_i[i][0], ring_pts_i[i][1], 0.1)],
               facing=(-(ring_pts_i[i][0] + ring_pts_i[j][0]), -(ring_pts_i[i][1] + ring_pts_i[j][1]), 0))
    k.face("b", "charred", [(ring_pts_i[i][0], ring_pts_i[i][1], 0.1) for i in range(seg)], facing=(0, 0, 1))
    # wooden frame with a windlass, rope and bucket
    for sx in (-1, 1):
        k.box("s", "wood_dark", (sx * 1.2 - 0.09, -0.09, 0), (sx * 1.2 + 0.09, 0.09, 2.5), top=True)
        k.box("s", "wood_dark", (sx * 1.2 - 0.09, -0.4, 0), (sx * 1.2 + 0.09, -0.3, 1.9), top=False) if False else None
    k.tube("s", "wood_weathered", [(-1.5, 0, 2.15), (1.5, 0, 2.15)], 0.28, 0.28)
    k.tube("s", "wood_dark", [(1.3, 0, 2.15), (1.75, 0, 2.15), (1.75, 0, 1.75)], 0.1, 0.1)
    k.tube("s", "rope", [(0.1, 0, 2.1), (0.1, 0, 1.35)], 0.05, 0.05, caps=False)
    k.cyl("s", "wood_plank", 0.1, 0, 0.95, 1.35, 0.2, 0.17, seg=8)
    k.cyl("s", "iron", 0.1, 0, 1.15, 1.2, 0.205, 0.205, seg=8, top=False)
    sh = Shape(a=1.2, up=0.03, corner=0.2, thick=0.16)
    for grp in ("i", "r"):
        hole = Hole(0.3, 0.0, 0.7, 0.5, seed=1.4) if grp == "r" else None
        gable_roof(k, grp, 1.3, 0.8, 2.5, 3.35, 0.4, 0.4, sh, nu=7, nv=4, hole=hole, fill="wood_plank", trim="roof_tile" if grp == "i" else "roof_tile_dark", fin=False)
    rubble(k, 0, 0, 1.5, 1.2, 0.5, 18, seed=81, beams=3)
    return dict(segs=[], circles=[[0.0, 0.0, 1.25]], h=3.6, fig=(1.9, -2.2),
                fire=[G(0, 0, 3.0) + [0.9]], smoke=[G(0, 0, 3.4) + [1.4]], dust=G(0, 0, 1.0) + [2.4], brk=1)

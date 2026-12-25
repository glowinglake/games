"""Town buildings: house (3 variants), house_big, shop (3 variants), stall (3 variants)."""
import math, random
from mathutils import Vector
from lib import *
from arch import *

def house(k, v="a"):
    P = {
        "a": dict(W=7.8, D=5.6, bays=3, door=1, wall="wall_plaster", roof="roof_tile", rise=1.7, ov=1.05, porch=0.0, wh=2.7),
        "b": dict(W=9.8, D=6.4, bays=4, door=1, wall="wall_rammed", roof="roof_tile_dark", rise=1.9, ov=1.15, porch=0.0, wh=2.9),
        "c": dict(W=7.2, D=5.4, bays=3, door=1, wall="wall_plaster", roof="roof_tile", rise=1.5, ov=1.0, porch=1.6, wh=2.6),
    }[v]
    W, D, nb = P["W"], P["D"], P["bays"]
    hx, hy = W / 2, D / 2
    th = 0.42; zp = 0.36; zt = zp + P["wh"]
    bw = W / nb
    xe = [-hx + i * bw for i in range(nb + 1)]
    k.box("b", "stone", (-hx - 0.24, -hy - 0.24 - P["porch"], 0), (hx + 0.24, hy + 0.24, zp), top_trim="stone_dark", taper=0.03)
    door_x = (xe[1] + xe[2]) / 2 if nb == 4 else 0.0
    f_ops = [(door_x - 0.75, door_x + 0.75, zp, zp + 2.25, "door")]
    for i in range(nb):
        cx = (xe[i] + xe[i + 1]) / 2
        if abs(cx - door_x) < bw * 0.6 or (v == "b" and i == 3): continue
        f_ops.append((cx - 0.65, cx + 0.65, zp + 1.0, zp + 1.95, "win"))
    openings = {"f": f_ops, "b": [(-0.6, 0.6, zp + 1.1, zp + 1.9, "win")], "l": [] if v == "c" else [(-0.65, 0.65, zp + 1.0, zp + 1.9, "win")],
                "r": [] if v == "c" else [(-0.65, 0.65, zp + 1.0, zp + 1.9, "win")]}
    ring(k, "s", P["wall"], hx, hy, zp, zt, th, openings, frame={"f": xe, "b": xe}, frame_trim="wood_red" if v == "c" else "wood_dark",
         door_kw=dict(leaf="wood_plank" if v == "b" else "wood_red"))
    k.box("b", "stone", (door_x - 1.0, -hy - 0.62, 0), (door_x + 1.0, -hy - 0.20, 0.2))
    if P["porch"] > 0:
        pz = -hy - P["porch"] + 0.3
        for x in (-hx * 0.5, hx * 0.5):
            column(k, "s", x, pz, zp, P["wh"] - 0.25, r=0.17, seg=8)
        beam(k, "s", (-hx * 0.5 - 0.3, pz, zt - 0.2), (hx * 0.5 + 0.3, pz, zt - 0.2), 0.3, 0.3, "wood_red")
        for x in (-hx * 0.5, hx * 0.5):
            dougong(k, "s", x, pz, zt - 0.05, axis="x", out=-1.0, s=0.6)
    ze = zt - 0.15; zm = zt + 0.75; zr = zm + P["rise"]
    mx = hx - 0.75; my = hy - 0.45
    shl = Shape(a=1.15, up=0.04, corner=0.30, t_up=0.6, thick=0.24)
    shu = Shape(a=1.35, up=0.0, corner=0.0, t_up=1.0, thick=0.24)
    for grp in ("i", "r"):
        hole = Hole(hx * 0.3, -hy * 0.2, hx * 0.42, hy * 0.5, seed=1.3) if grp == "r" else None
        trim = P["roof"] if grp == "i" else "roof_tile_dark"
        ex, ey = hx + P["ov"], hy + P["ov"] + P["porch"] * 0.0
        skirt(k, grp, mx, my, zm, ex, ey, ze, shl, nu=12, nv=5, hole=hole, trim=trim)
        gable_roof(k, grp, mx, my, zm, zr, 0.0, 0.35, shu, nu=10, nv=6, hole=hole, fill=P["wall"], trim=trim)
    rubble(k, 0, 0, hx * 0.9, hy * 0.9, 1.0, 46, seed=5, beams=7, base_z=zp)
    segs = fp_rect(-hx - 0.24, -hy - 0.24 - P["porch"], hx + 0.24, hy + 0.24, 0.45)
    return dict(segs=segs, circles=[], h=zr + 1.2,
                fire=[G(-hx * 0.3, 0, zr - 0.8) + [1.6], G(hx * 0.35, -hy * 0.3, zm + 0.3) + [1.4], G(0, hy * 0.4, zm + 0.5) + [1.3]],
                smoke=[G(0, 0, zr + 0.5) + [2.6]], dust=G(0, 0, 1.5) + [4.0], brk=1)

def _post(k, grp, x, y, z0, z1, w=0.26, trim="wood_red"):
    k.box(grp, trim, (x - w / 2, y - w / 2, z0), (x + w / 2, y + w / 2, z1), top=True)

def _gable_bldg(k, hx, hy, zp, wh, wall, roof, ov_s=0.9, ov_g=0.5, rise=1.6, ops=None, frame=None, hole=None, door_kw=None, ruin_trim="roof_tile_dark", plinth=True):
    """Small rectangular building centred on the current transform: stone plinth (b), wall ring (s), overhanging-gable roof (i / r)."""
    th = 0.42
    zt = zp + wh
    if plinth:
        k.box("b", "stone", (-hx - 0.2, -hy - 0.2, 0), (hx + 0.2, hy + 0.2, zp), top_trim="stone_dark", taper=0.03)
    ring(k, "s", wall, hx, hy, zp, zt, th, ops or {}, frame=frame, door_kw=door_kw or {})
    sh = Shape(a=1.25, up=0.03, corner=0.18, thick=0.24)
    for grp in ("i", "r"):
        h = hole if grp == "r" else None
        gable_roof(k, grp, hx, hy, zt - 0.1, zt + rise, ov_s, ov_g, sh, nu=max(6, int((hx + ov_g) * 1.4)), nv=5, hole=h, fill=wall,
                   trim=roof if grp == "i" else ruin_trim)
    return zt + rise

def shop(k, v="a"):
    P = {"a": dict(W=6.4, D=7.0, wall="wall_plaster", roof="roof_tile", wh=3.3, floors=1, awn=("cloth_canvas", "cloth_canvas", "cloth_red")),
         "b": dict(W=7.2, D=6.2, wall="wall_rammed", roof="thatch", wh=3.1, floors=1, awn=("wood_plank", "wood_plank", "wood_dark")),
         "c": dict(W=6.0, D=7.4, wall="wall_plaster", roof="roof_tile_dark", wh=3.2, floors=2, awn=("cloth_blue", "cloth_blue", "cloth_canvas"))}[v]
    W, D = P["W"], P["D"]
    hx, hy = W / 2, D / 2
    zp = 0.32
    zt1 = zp + P["wh"]
    th = 0.42
    k.box("b", "stone", (-hx - 0.2, -hy - 0.2, 0), (hx + 0.2, hy + 0.2, zp), top_trim="stone_dark", taper=0.03)
    wall_x(k, "s", P["wall"], -hx, hx, hy - th / 2, zp, zt1, th)
    for sgn in (-1, 1):
        with k.at(yaw=sgn * math.pi / 2):
            wall_x(k, "s", P["wall"], -(hy - th), hy - th, -hx + th / 2, zp, zt1, th, [(-0.6, 0.6, zp + 1.5, zp + 2.3)] if v != "b" else [])
    for x in (-hx + 0.15, -hx * 0.33, hx * 0.33, hx - 0.15):
        _post(k, "s", x, -hy + 0.3, zp, zt1 - 0.3, 0.3)
    beam(k, "s", (-hx, -hy + 0.3, zt1 - 0.4), (hx, -hy + 0.3, zt1 - 0.4), 0.4, 0.45, "wood_red")
    wall_x(k, "s", P["wall"], -hx, hx, -hy + th / 2, zt1 - 0.2, zt1, th)
    k.box("s", "wood_plank", (-hx + 0.6, -hy + 0.7, zp), (hx - 0.6, -hy + 1.6, zp + 1.0), top_trim="wood_dark")
    for i, x in enumerate((-hx * 0.55, 0.0, hx * 0.5)):
        k.cyl("s", "bamboo", x, -hy + 1.15, zp + 1.0, zp + 1.35, 0.32, 0.26, seg=8)
        k.box("s", "wood_plank", (x + 0.6, -hy + 0.9, zp + 1.0), (x + 1.2, -hy + 1.4, zp + 1.35))
    for zz in (1.0, 1.9, 2.8):
        k.box("s", "wood_dark", (-hx + 0.5, hy - th - 0.4, zp + zz), (hx - 0.5, hy - th, zp + zz + 0.08))
    ztop = zt1
    if P["floors"] == 2:
        z2 = zt1 + 0.1
        k.box("s", "wood_dark", (-hx - 0.3, -hy - 0.5, zt1 - 0.15), (hx + 0.3, hy + 0.1, z2 + 0.1), top_trim="wood_plank")
        ring(k, "s", P["wall"], hx, hy, z2 + 0.1, z2 + 2.7, th, {"f": [(-2.0, -0.6, z2 + 0.9, z2 + 2.2, "win"), (0.6, 2.0, z2 + 0.9, z2 + 2.2, "win")],
                                                           "r": [(-0.6, 0.6, z2 + 0.9, z2 + 2.1, "win")], "l": [(-0.6, 0.6, z2 + 0.9, z2 + 2.1, "win")]})
        ztop = z2 + 2.7
    sh = Shape(a=1.25, up=0.03, corner=0.2, thick=0.26)
    rise = 1.5 if P["roof"] != "thatch" else 1.9
    for grp in ("i", "r"):
        hole = Hole(0.6, -hy * 0.3, hx * 0.5, hy * 0.45, seed=2.2) if grp == "r" else None
        gable_roof(k, grp, hx, hy, ztop - 0.15, ztop + rise, 1.2, 0.55, sh, nu=9, nv=5, hole=hole, fill=P["wall"],
                   trim=P["roof"] if grp == "i" else "roof_tile_dark", under="wood_dark" if P["roof"] != "thatch" else "wood_weathered")
    c0, c1, cv = P["awn"]
    ay = -hy - 2.0; az0 = zt1 - 0.6; az1 = zt1 - 1.15
    n = 8
    for i in range(n):
        xa = -hx - 0.3 + (W + 0.6) * i / n; xb = -hx - 0.3 + (W + 0.6) * (i + 1) / n
        tr = c0 if i % 2 == 0 else c1
        k.face("s", tr, [(xa, -hy + 0.2, az0), (xb, -hy + 0.2, az0), (xb, ay, az1), (xa, ay, az1)], facing=(0, 0, 1))
        k.face("s", tr, [(xa, ay, az1), (xb, ay, az1), (xb, -hy + 0.2, az0), (xa, -hy + 0.2, az0)], facing=(0, 0, -1))
        k.face("s", cv, [(xa, ay, az1), (xb, ay, az1), (xb, ay + 0.02, az1 - 0.5), (xa, ay + 0.02, az1 - 0.5)], facing=(0, -1, 0))
    for x in (-hx + 0.1, hx - 0.1):
        _post(k, "s", x, ay + 0.1, 0, az1 + 0.1, 0.16, "wood_dark")
    sx = hx + 0.35
    k.tube("s", "wood_dark", [(hx - 0.1, -hy + 0.2, zt1 - 0.6), (sx + 1.2, -hy + 0.2, zt1 - 0.6)], 0.14, 0.14)
    k.box("s", "wood_dark", (sx + 0.3, -hy + 0.1, zt1 - 2.6), (sx + 1.1, -hy + 0.2, zt1 - 0.8), top=True)
    k.box("s", "cloth_red", (sx + 0.38, -hy + 0.05, zt1 - 2.4), (sx + 1.02, -hy + 0.1, zt1 - 1.0), top=False, sides="f")
    segs = fp_rect(-hx - 0.2, -hy - 0.2, hx + 0.2, hy + 0.2, 0.45)
    zr = ztop + rise
    rubble(k, 0, 0, hx * 0.9, hy * 0.9, 1.0, 40, seed=9 + ord(v), beams=6, base_z=zp)
    return dict(segs=segs, circles=[], h=zr + 0.8,
                fire=[G(0, 0, zr - 0.6) + [1.5], G(hx * 0.5, -hy * 0.3, ztop + 0.4) + [1.3], G(0, -hy - 1.0, zt1 - 0.8) + [1.1]],
                smoke=[G(0, 0, zr + 0.4) + [2.4]], dust=G(0, 0, 1.5) + [4.0], brk=1)

def stall(k, v="a"):
    W, D = {"a": (2.9, 2.0), "b": (3.2, 2.2), "c": (2.6, 2.0)}[v]
    hx, hy = W / 2, D / 2
    top = {"a": ("cloth_canvas", "cloth_canvas", "cloth_red"), "b": ("cloth_blue", "cloth_blue", "cloth_canvas"), "c": ("thatch", "thatch", "thatch")}[v]
    ph = 2.5
    for x in (-hx, hx):
        for y in (-hy, hy):
            _post(k, "s", x, y, 0, ph + (0.25 if y < 0 else 0.9), 0.12, "wood_dark")
    k.box("s", "wood_plank", (-hx + 0.15, -hy + 0.1, 0.0), (hx - 0.15, -hy + 0.95, 0.85), top_trim="wood_dark")
    for i in range(5):
        x = -hx + 0.5 + i * (W - 1.0) / 4
        if v == "a":
            k.cyl("s", "bamboo", x, -hy + 0.5, 0.85, 1.12, 0.22, 0.17, seg=8)
        elif v == "b":
            k.box("s", "cloth_red" if i % 2 else "cloth_canvas", (x - 0.25, -hy + 0.2, 0.85), (x + 0.25, -hy + 0.8, 1.0 + 0.05 * (i % 3)))
        else:
            k.cyl("s", "wood_plank", x, -hy + 0.5, 0.85, 1.2, 0.22, 0.22, seg=8)
    if v == "c":
        k.cyl("s", "wood_plank", hx - 0.45, hy - 0.4, 0, 0.9, 0.34, 0.34, seg=10)
        k.cyl("s", "wood_plank", hx - 1.1, hy - 0.45, 0, 0.8, 0.3, 0.3, seg=10)
    for i in range(3):
        k.box("s", "cloth_canvas", (-hx + 0.3 + i * 0.5, hy - 0.5, 0.0), (-hx + 0.7 + i * 0.5, hy - 0.2, 0.5 + 0.12 * i))
    zf = ph + 0.25; zb = ph + 0.9
    n = 6
    for i in range(n):
        xa = -hx - 0.35 + (W + 0.7) * i / n; xb = -hx - 0.35 + (W + 0.7) * (i + 1) / n
        tr = top[0] if i % 2 == 0 else top[1]
        P = [(xa, -hy - 0.5, zf), (xb, -hy - 0.5, zf), (xb, hy + 0.3, zb), (xa, hy + 0.3, zb)]
        k.face("s", tr, P, facing=(0, 0, 1))
        k.face("s", tr if v != "c" else "wood_dark", list(reversed(P)), facing=(0, 0, -1))
        if v != "c":
            k.face("s", top[2], [(xa, -hy - 0.5, zf), (xb, -hy - 0.5, zf), (xb, -hy - 0.48, zf - 0.35), (xa, -hy - 0.48, zf - 0.35)], facing=(0, -1, 0))
    k.tube("s", "wood_dark", [(-hx - 0.3, -hy - 0.5, zf), (hx + 0.3, -hy - 0.5, zf)], 0.1, 0.1, caps=False)
    if v == "b":
        lantern(k, "s", 0.0, -hy - 0.4, zf - 0.5, r=0.2, cord=0.2)
    rubble(k, 0, 0, hx * 0.9, hy * 0.9, 0.6, 22, seed=7 + ord(v), beams=3, trims=("wood_plank", "charred", "cloth_canvas", "stone"))
    segs = fp_rect(-hx - 0.15, -hy - 0.15, hx + 0.15, hy + 0.15, 0.3)
    return dict(segs=segs, circles=[], h=zb + 0.4, fire=[G(0, 0, zb + 0.1) + [1.0], G(hx * 0.5, 0, 1.1) + [0.8]],
                smoke=[G(0, 0, zb + 0.5) + [1.6]], dust=G(0, 0, 0.8) + [2.2], brk=1)

def house_big(k):
    hx, hy = 10.0, 8.5
    th = 0.55
    zw = 3.1
    k.box("b", "stone", (-hx - 0.2, -hy - 0.2, 0), (hx + 0.2, hy + 0.2, 0.25), top=False)
    k.face("b", "stone_paving", [(-hx + th, -hy + th, 0.26), (hx - th, -hy + th, 0.26), (hx - th, hy - th, 0.26), (-hx + th, hy - th, 0.26)], facing=(0, 0, 1))
    gw = 2.8
    wall_x(k, "s", "wall_rammed", -hx, -gw / 2 - 1.3, -hy + th / 2, 0.25, zw, th)
    wall_x(k, "s", "wall_rammed", gw / 2 + 1.3, hx, -hy + th / 2, 0.25, zw, th)
    wall_x(k, "s", "wall_rammed", -hx, hx, hy - th / 2, 0.25, zw, th)
    for sgn in (-1, 1):
        with k.at(yaw=sgn * math.pi / 2):
            wall_x(k, "s", "wall_rammed", -(hy - th), hy - th, -hx + th / 2, 0.25, zw, th)
    for (x0, x1, y0, y1) in ((-hx - 0.2, -gw / 2 - 1.1, -hy - 0.2, -hy + th + 0.2), (gw / 2 + 1.1, hx + 0.2, -hy - 0.2, -hy + th + 0.2), (-hx - 0.2, hx + 0.2, hy - th - 0.2, hy + 0.2),
                             (-hx - 0.2, -hx + th + 0.2, -hy, hy), (hx - th - 0.2, hx + 0.2, -hy, hy)):
        k.box("s", "roof_tile_dark", (x0, y0, zw), (x1, y1, zw + 0.3), taper=0.05)
    gz = 0.25; gh = 3.5
    ghx, ghy = gw / 2 + 1.3, 2.0
    with k.at(0, -hy + ghy - th / 2 - 0.1):
        wall_x(k, "s", "wall_plaster", -ghx, ghx, -ghy + th / 2, gz, gz + gh, th, [(-gw / 2, gw / 2, gz, gz + 2.7)])
        wall_x(k, "s", "wall_plaster", -ghx, ghx, ghy - th / 2, gz, gz + gh, th, [(-gw / 2, gw / 2, gz, gz + 2.7)])
        for sgn in (-1, 1):
            with k.at(yaw=sgn * math.pi / 2):
                wall_x(k, "s", "wall_plaster", -(ghy - th), ghy - th, -ghx + th / 2, gz, gz + gh, th)
        door(k, "s", -gw / 2, gw / 2, gz, gz + 2.7, -ghy + 0.2, leaf="wood_red", studs=True, stud_trim="bronze")
        for x in (-gw / 2 - 0.1, gw / 2 + 0.1): column(k, "s", x, -ghy - 0.25, gz, gh - 0.4, r=0.17, seg=8, base=True)
        sh = Shape(a=1.25, up=0.04, corner=0.25, thick=0.26)
        for grp in ("i", "r"):
            hole = Hole(0.5, 0.0, 1.6, 1.4, seed=3.1) if grp == "r" else None
            gable_roof(k, grp, ghx, ghy, gz + gh - 0.1, gz + gh + 1.7, 1.0, 0.6, sh, nu=8, nv=5, hole=hole, fill="wall_plaster", trim="roof_tile" if grp == "i" else "roof_tile_dark")
    mhx, mhy = 6.2, 3.2
    with k.at(0, hy - th - mhy - 0.4):
        k.box("b", "stone", (-mhx - 0.25, -mhy - 0.25, 0.25), (mhx + 0.25, mhy + 0.25, 0.75), top_trim="stone_dark")
        f_ops = [(-1.0, 1.0, 0.75, 3.1, "door")] + [(sg * 3.9 - 0.7, sg * 3.9 + 0.7, 1.7, 2.7, "win") for sg in (-1, 1)]
        xe = [-mhx, -mhx / 3, mhx / 3, mhx]
        ring(k, "s", "wall_plaster", mhx, mhy, 0.75, 3.9, 0.5, {"f": f_ops, "b": [(-0.7, 0.7, 1.7, 2.7, "win")]}, frame={"f": xe}, frame_trim="wood_red",
             door_kw=dict(leaf="wood_red", studs=True))
        shl = Shape(a=1.15, up=0.04, corner=0.3, thick=0.26); shu = Shape(a=1.3, up=0, corner=0, t_up=1.0, thick=0.26)
        for grp in ("i", "r"):
            hole = Hole(-1.5, -0.8, 2.5, 1.6, seed=1.9) if grp == "r" else None
            trm = "roof_tile" if grp == "i" else "roof_tile_dark"
            skirt(k, grp, mhx - 0.8, mhy - 0.5, 4.6, mhx + 1.2, mhy + 1.2, 3.8, shl, nu=14, nv=5, hole=hole, trim=trm)
            gable_roof(k, grp, mhx - 0.8, mhy - 0.5, 4.6, 6.4, 0.0, 0.35, shu, nu=12, nv=6, hole=hole, fill="wall_plaster", trim=trm)
    for sgn in (-1, 1):
        with k.at(sgn * (hx - th - 2.0 - 0.35), 0.4, yaw=0.0):
            with k.at(yaw=math.pi / 2):
                _gable_bldg(k, 4.0, 2.0, 0.25, 2.8, "wall_plaster", "roof_tile", ov_s=0.9, ov_g=0.5, rise=1.5,
                            ops={"b": [(-1.0 * sgn, 1.0 * sgn, 0.25, 2.4, "door")] if False else []}, hole=Hole(0.5, 0.0, 1.5, 1.2, seed=2.5))
    segs = fp_rect(-hx - 0.2, -hy - 0.2, hx + 0.2, hy + 0.2, 0.55)
    rubble(k, 0, 0, hx * 0.8, hy * 0.8, 1.6, 90, seed=31, beams=10, base_z=0.25)
    return dict(segs=segs, circles=[], h=7.4, fig=(3.5, -hy - 3.0),
                fire=[G(0, hy - 5.0, 6.0) + [2.2], G(-7.5, 0, 4.5) + [1.8], G(0, -hy + 2.0, 5.2) + [1.6], G(7.5, 1.5, 4.4) + [1.6]],
                smoke=[G(0, hy - 5.0, 6.6) + [3.4]], dust=G(0, 0, 1.5) + [8.0], brk=1)

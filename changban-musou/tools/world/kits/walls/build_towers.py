"""Builds tower_corner, tower_watch, tower_beacon, rubble_tower, rubble_gate (.wkm) and previews.
Tower frame: centred at the origin on the ground, +y = front (the ladder side of the wooden towers).
tools/slot.sh blender --background --factory-startup --python tools/world/kits/walls/build_towers.py -- corner watch beacon rubble [--nopreview]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from roofs import *
from arch import *
import rubble

# nominal heights, mirrored in kit_walls.gd
CORNER = dict(H=14.0, hb=3.6, ht=3.15, zp=1.2, Hb=6.6)
WATCH = dict(H=10.0, base=2.3, top=1.75, Hp=6.0)
BEACON = dict(H=10.4, hb=4.2, ht=2.15, Hb=8.8)


def corner_tower():
    k = Kit("tower_corner")
    c = CORNER
    pl = k.part("plinth", "stone")
    b, t = c["hb"] + 0.5, c["hb"] + 0.14
    pl.hexa([(-b, -b, -0.6), (b, -b, -0.6), (b, b, -0.6), (-b, b, -0.6)], [(-t, -t, c["zp"]), (t, -t, c["zp"]), (t, t, c["zp"]), (-t, t, c["zp"])], skip=("nz",))
    body = k.part("body", "wall_rammed")
    square_layers(body, c["hb"], c["ht"], c["zp"], c["Hb"], 12, seed=3)
    hbt = c["ht"] + 0.04
    body.face([(-hbt, -hbt, c["Hb"]), (hbt, -hbt, c["Hb"]), (hbt, hbt, c["Hb"]), (-hbt, hbt, c["Hb"])], hint=(0, 0, 1))
    co = k.part("corbel", "stone")
    for dz, ho in ((0.5, 0.06), (0.32, 0.14), (0.14, 0.22)):  # stepped cornice under the platform
        h = c["ht"] + ho
        co.box(-h, -h, c["Hb"] - dz - 0.08, h, h, c["Hb"] - dz + 0.1, skip=("nz",))
    # a door and arrow slits on the front
    dr = k.part("door", "wood_dark")
    hf = lerp(c["hb"], c["ht"], 0.1) + 0.05
    dr.box(-0.8, hf - 0.02, c["zp"], 0.8, hf + 0.1, c["zp"] + 2.2, skip=("nz", "ny"))
    sl = k.part("slit", "charred")
    for z in (3.4, 4.8):
        for sx in (-1, 1):
            h = lerp(c["hb"], c["ht"], (z - c["zp"]) / (c["Hb"] - c["zp"])) + 0.05
            sl.box(sx * 1.4 - 0.09, h, z, sx * 1.4 + 0.09, h + 0.02, z + 0.6, skip=("nz", "pz", "px", "nx", "ny"))
    z0 = c["Hb"] + 0.05
    dk = k.part("deck", "stone_paving")
    dk.box(-c["ht"], -c["ht"], c["Hb"], c["ht"], c["ht"], z0, skip=("nz",))
    merlon_ring(k, c["ht"], c["ht"], z0, low=0.8, high=1.35, t=0.5, trim="wall_rammed")
    s1 = storey(k, 0, 0, z0, 2, 2, 1.9, 1.9, 2.3, r=0.24, windows=True, wall_in=0.1)
    hx = s1["hx"]
    ze1 = s1["top"] + 0.55
    skirt_roof(k, 0, 0, ze1, hx + 1.7, hx + 1.7, 1.45, 1.45, 0.9, rs=0.85, oh=1.0)
    z2 = ze1 + 0.9
    s2 = storey(k, 0, 0, z2, 1, 1, 2.6, 2.6, 1.5, r=0.2, windows=False, deck=False, bracket=True)
    ze2 = s2["top"] + 0.5
    info = hip_roof(k, 0, 0, ze2, 1.3 + 1.8, 1.3 + 1.8, 1.9, rs=0.95, oh=1.0)
    k.anchor("top", (0, 0, info["top"] + 1.1))
    return k, 9.5


def watch_tower():
    k = Kit("tower_watch")
    w = WATCH
    R = rng(7)
    leg = k.part("legs", "wood_weathered")
    br = k.part("braces", "wood_dark")
    Hp = w["Hp"]
    corners = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
    for sx, sy in corners:
        A, B = (sx * w["base"], sy * w["base"], -0.4), (sx * w["top"], sy * w["top"], Hp)
        beam(leg, A, B, 0.34, 0.34)
    for z in (1.7, 3.7, Hp - 0.25):
        h = lerp(w["base"], w["top"], (z + 0.4) / (Hp + 0.4))
        for (a, b2) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            beam(br, (a[0] * h, a[1] * h, z), (b2[0] * h, b2[1] * h, z), 0.2, 0.2)
    for z0_, z1_ in ((0.2, 1.7), (1.7, 3.7), (3.7, Hp - 0.25)):
        h0 = lerp(w["base"], w["top"], (z0_ + 0.4) / (Hp + 0.4))
        h1 = lerp(w["base"], w["top"], (z1_ + 0.4) / (Hp + 0.4))
        for (a, b2) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            beam(br, (a[0] * h0, a[1] * h0, z0_), (b2[0] * h1, b2[1] * h1, z1_), 0.14, 0.14)
    # ladder on the +y side
    ld = k.part("ladder", "wood_plank")
    yb = w["base"] + 0.45
    yt = w["top"] + 0.3
    for sx in (-0.34, 0.34):
        beam(ld, (sx, yb + 0.25, 0.0), (sx, yt, Hp + 0.1), 0.1, 0.08, up=(1, 0, 0))
    n = 16
    for i in range(1, n):
        f = i / n
        y = lerp(yb + 0.25, yt, f)
        z = lerp(0.0, Hp + 0.1, f)
        ld.box(-0.34, y - 0.03, z - 0.03, 0.34, y + 0.05, z + 0.03)
    # platform
    dk = k.part("deck", "wood_plank")
    h = w["top"] + 0.55
    dk.box(-h, -h, Hp, h, h, Hp + 0.14)
    fa = k.part("deckfascia", "wood_dark")
    for (a, b2, c_, d_) in ((-h - 0.03, -h - 0.03, h + 0.03, -h + 0.1), (-h - 0.03, h - 0.1, h + 0.03, h + 0.03), (-h - 0.03, -h + 0.1, -h + 0.1, h - 0.1), (h - 0.1, -h + 0.1, h + 0.03, h - 0.1)):
        fa.box(a, b2, Hp - 0.22, c_, d_, Hp + 0.0)
    # roof posts + railing
    ps = k.part("posts", "wood_red")
    hp = w["top"] + 0.15
    for sx, sy in corners:
        ps.box(sx * hp - 0.1, sy * hp - 0.1, Hp + 0.14, sx * hp + 0.1, sy * hp + 0.1, Hp + 2.5)
    rl = k.part("rails", "wood_weathered")
    for z in (0.5, 0.95):
        for (a, b2) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            if a == (1, 1) and b2 == (-1, 1) and False:
                continue
            beam(rl, (a[0] * hp, a[1] * hp, Hp + 0.14 + z), (b2[0] * hp, b2[1] * hp, Hp + 0.14 + z), 0.08, 0.1)
    for sx in (-0.5, 0.0, 0.5):
        for sy in (-1, 1):
            rl.box(sx * hp - 0.04, sy * hp - 0.04, Hp + 0.14, sx * hp + 0.04, sy * hp + 0.04, Hp + 1.05)
            rl.box(sy * hp - 0.04, sx * hp - 0.04, Hp + 0.14, sy * hp + 0.04, sx * hp + 0.04, Hp + 1.05)
    bm = k.part("beamring", "wood_dark")
    ze = Hp + 2.5
    for (a, b2) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        beam(bm, (a[0] * hp, a[1] * hp, ze + 0.1), (b2[0] * hp, b2[1] * hp, ze + 0.1), 0.22, 0.28)
    info = hip_roof(k, 0, 0, ze + 0.3, hp + 1.25, hp + 1.25, 1.6, rs=0.7, oh=0.8, curl=0.22)
    k.anchor("top", (0, 0, info["top"] + 0.9))
    return k, 7.5


def beacon():
    k = Kit("tower_beacon")
    c = BEACON
    pl = k.part("plinth", "stone")
    b, t = c["hb"] + 0.6, c["hb"] + 0.15
    pl.hexa([(-b, -b, -0.6), (b, -b, -0.6), (b, b, -0.6), (-b, b, -0.6)], [(-t, -t, 0.5), (t, -t, 0.5), (t, t, 0.5), (-t, t, 0.5)], skip=("nz",))
    body = k.part("body", "wall_rammed")
    square_layers(body, c["hb"] - 0.05, c["ht"], 0.5, c["Hb"], 18, seed=5, lip=0.05, step=0.07)
    top = c["ht"] + 0.05
    dk = k.part("deck", "stone_paving")
    dk.box(-top, -top, c["Hb"], top, top, c["Hb"] + 0.06, skip=("nz",))
    body.face([(-top, -top, c["Hb"]), (top, -top, c["Hb"]), (top, top, c["Hb"]), (-top, top, c["Hb"])], hint=(0, 0, 1))
    pa = k.part("par", "wall_rammed")
    z0 = c["Hb"] + 0.06
    t_ = 0.45
    pa.box(-top, -top, z0, top, -top + t_, z0 + 0.8, skip=("nz",))
    pa.box(-top, top - t_, z0, top, top, z0 + 0.8, skip=("nz",))
    pa.box(-top, -top + t_, z0, -top + t_, top - t_, z0 + 0.8, skip=("nz",))
    pa.box(top - t_, -top + t_, z0, top, top - t_, z0 + 0.8, skip=("nz",))
    cp = k.part("cap", "roof_tile_dark")
    cp.box(-top - 0.05, -top - 0.05, z0 + 0.8, top + 0.05, top + 0.05, z0 + 0.9, skip=("nz", "pz"))
    for (x0, y0, x1, y1) in ((-top, -top, top, -top + t_), (-top, top - t_, top, top), (-top, -top + t_, -top + t_, top - t_), (top - t_, -top + t_, top, top - t_)):
        cp.box(x0 - 0.04, y0 - 0.04, z0 + 0.8, x1 + 0.04, y1 + 0.04, z0 + 0.9, skip=("nz",))
    # fire cage
    ir = k.part("cage", "iron")
    ch = k.part("logs", "charred")
    r = 0.75
    n = 10
    for i in range(n):
        a = 2 * math.pi * i / n
        ir.box(math.cos(a) * r - 0.04, math.sin(a) * r - 0.04, z0, math.cos(a) * r + 0.04, math.sin(a) * r + 0.04, z0 + 1.7)
    for z in (z0 + 0.15, z0 + 0.9, z0 + 1.65):
        ir.sweep([(math.cos(2 * math.pi * i / 16) * r, math.sin(2 * math.pi * i / 16) * r, z) for i in range(17)], lambda i, s: circle_section(0.05, 5), cap_end=False)
    R = rng(9)
    for i in range(14):
        a = R.uniform(0, 6.28)
        rr = R.uniform(0.0, 0.5)
        with ch.at(T(math.cos(a) * rr, math.sin(a) * rr, z0 + 0.25 + R.uniform(0, 0.7)), Rz(R.uniform(0, 6.28)), Ry(R.uniform(-0.5, 0.5))):
            ch.box(-0.45, -0.08, -0.08, 0.45, 0.08, 0.08)
    ch.cyl(0, 0, z0 + 0.0, z0 + 0.12, 0.7, 0.7, n=10, caps=("pz",))
    # ladder on the +y side
    ld = k.part("ladder", "wood_plank")
    hb_ = c["hb"] - 0.05
    for sx in (-0.4, 0.4):
        beam(ld, (sx, hb_ + 0.9, 0.0), (sx, c["ht"] + 0.15, c["Hb"] + 0.9), 0.1, 0.08, up=(1, 0, 0))
    n = 22
    for i in range(1, n):
        f = i / n
        ld.box(-0.4, lerp(hb_ + 0.9, c["ht"] + 0.15, f) - 0.03, f * (c["Hb"] + 0.9) - 0.03, 0.4, lerp(hb_ + 0.9, c["ht"] + 0.15, f) + 0.05, f * (c["Hb"] + 0.9) + 0.03)
    k.anchor("fire", (0, 0, z0 + 0.9))
    return k, 9.0


def wall_ladder():
    """Siege ladder leaning on a wall: top touches the wall face (y = 0), foot 3 m outside (+y), 7.2 m high. Module 'ladder'."""
    k = Kit("wall_ladder")
    rl = k.part("ladder.rails", "wood_weathered")
    rg = k.part("ladder.rungs", "wood_plank")
    top, out, h = 7.2, 3.0, 7.2
    for sx in (-0.38, 0.38):
        beam(rl, (sx, 0.0, h), (sx, out, 0.0), 0.11, 0.08, up=(1, 0, 0))
    n = 21
    for i in range(1, n):
        f = i / n
        y, z = f * out, h * (1 - f)
        rg.box(-0.38, y - 0.04, z - 0.03, 0.38, y + 0.04, z + 0.03)
    return k, 5.0


def rubble_tower():
    k = Kit("rubble_tower")
    rubble.heap(k, "heap", 0, 0, 4.6, 4.6, 2.6, 78, 17, size=(0.5, 1.5), timbers=9, timber_len=3.0, below=0.3,
                mix=(("wall_rammed", 0.38), ("stone", 0.2), ("stone_dark", 0.08), ("roof_tile_dark", 0.14), ("roof_tile", 0.1), ("charred", 0.1)))
    tl = k.part("tiles", "roof_tile_dark")
    R = rng(19)
    for i in range(36):
        a, r = R.uniform(0, 6.28), R.uniform(0.2, 1.0)
        rubble.chunk(tl, R, math.cos(a) * r * 5.2, math.sin(a) * r * 5.2, 0.05, 0.4, flat=0.3)
    return k, 6.0


def rubble_gate():
    k = Kit("rubble_gate")
    R = rng(23)
    pl = k.part("planks", "wood_plank")
    for i in range(22):
        with pl.at(T(R.uniform(-3.5, 3.5), R.uniform(-1.6, 1.6), R.uniform(0.05, 0.5)), Rz(R.uniform(0, 6.28)), Rx(R.uniform(-0.4, 0.4))):
            pl.box(-R.uniform(0.4, 1.3), -0.12, -0.03, R.uniform(0.4, 1.3), 0.12, 0.03)
    tb = k.part("timber", "wood_dark")
    for i in range(7):
        with tb.at(T(R.uniform(-3, 3), R.uniform(-1.2, 1.2), R.uniform(0.15, 0.6)), Rz(R.uniform(0, 6.28)), Ry(R.uniform(-0.3, 0.3))):
            L_ = R.uniform(1.5, 3.2)
            tb.box(-L_ / 2, -0.14, -0.1, L_ / 2, 0.14, 0.1)
    ir = k.part("straps", "iron")
    for i in range(9):
        with ir.at(T(R.uniform(-3, 3), R.uniform(-1.4, 1.4), R.uniform(0.1, 0.5)), Rz(R.uniform(0, 6.28)), Rx(R.uniform(-0.3, 0.3))):
            ir.box(-0.6, -0.1, -0.02, 0.6, 0.1, 0.02)
    ch = k.part("charred", "charred")
    for i in range(6):
        with ch.at(T(R.uniform(-2.5, 2.5), R.uniform(-1.2, 1.2), R.uniform(0.1, 0.4)), Rz(R.uniform(0, 6.28))):
            ch.box(-0.7, -0.12, -0.08, 0.7, 0.12, 0.08)
    rubble.heap(k, "earth", 0, 0, 3.4, 1.8, 0.55, 14, 29, size=(0.3, 0.7), below=0.1)
    return k, 5.0


def preview(kit, tag, R, tgt_z, extra_views=()):
    c, rad = kit_bounds(kit)
    render_views(kit, tag, [("front", 195, 12, 1.5), ("corner", 135, 22, 1.5), ("back", 320, 16, 1.5)] + list(extra_views), (0, 0, c.z), rad, figure=[(rad * 0.5, rad * 0.45)])


BUILD = {
    "corner": (corner_tower, 6.0), "watch": (watch_tower, 4.6), "beacon": (beacon, 5.2), "rubble_tower": (rubble_tower, 1.5), "rubble_gate": (rubble_gate, 1.0), "ladder": (wall_ladder, 3.0),
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    prev = "--nopreview" not in args
    names = [a for a in args if not a.startswith("--")] or list(BUILD)
    for nm in names:
        fn, tz = BUILD[nm]
        kit, R = fn()
        kit.build_objects()
        kit.bake_ao(rays=12, maxd=3.0)
        kit.export()
        print("TOWER", nm, "tris", sum(len(o.data.loop_triangles) for o in kit.objs))
        if prev:
            preview(kit, kit.name, R * 1.3 if nm not in ("rubble_tower", "rubble_gate") else R * 1.8, tz)


main()

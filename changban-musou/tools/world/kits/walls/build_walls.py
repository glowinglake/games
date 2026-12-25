"""Builds wall_<style>.wkm.* (modules of one wall style) and renders previews.
tools/slot.sh blender --background --factory-startup --python tools/world/kits/walls/build_walls.py -- rammed brick stone palisade fence ruin [--nopreview] [--checker]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import wall_modules as W
import rubble


def mods_earth(kit, style):
    d = W.STYLES[style]
    straight = W.straight_stone if style == "stone" else W.straight_earth
    for i, (var, H) in enumerate(zip("abc", d["H"])):
        straight(kit, "seg_" + var, W.Sec(style, H), seed=11 + i)
    mid = W.Sec(style, d["H"][1])
    W.pier(kit, "pier", mid)
    W.pier(kit, "end", mid, lx=1.0)
    W.endbk(kit, "endbk", mid)
    kit.default_m = S(-1, 1, 1)
    W.endbk(kit, "endbkl", mid)
    kit.default_m = Matrix.Identity(4)
    W.stairs(kit, "stairs", mid)
    W.breach(kit, "breach", mid)


def mods_ruin(kit):
    d = W.STYLES["ruin"]
    for i, (var, H) in enumerate(zip("abc", d["H"])):
        W.straight_ruin(kit, "seg_" + var, W.Sec("ruin", H), seed=21 + i, mean=0.62 + 0.14 * i)
    mid = W.Sec("ruin", d["H"][1])
    W.pier(kit, "pier", mid)
    W.pier(kit, "end", mid, lx=1.0)
    W.endbk(kit, "endbk", mid)
    kit.default_m = S(-1, 1, 1)
    W.endbk(kit, "endbkl", mid)
    kit.default_m = Matrix.Identity(4)
    W.breach(kit, "breach", mid)


def mods_wood(kit, style):
    d = W.STYLES[style]
    fn = W.straight_palisade if style == "palisade" else W.straight_fence
    for i, (var, H) in enumerate(zip("abc", d["H"])):
        fn(kit, "seg_" + var, H, seed=31 + i)
    H = d["H"][1]
    if style == "palisade":
        for nm, big in (("pier", 1.0), ("end", 1.0)):
            lg = kit.part(nm + ".logs", "wood_bark")
            R = rng(41)
            for k in range(8):
                a = 2 * math.pi * k / 8
                with lg.at(T(math.cos(a) * 0.30, math.sin(a) * 0.30, 0), Rx(R.uniform(-.03, .03))):
                    h = H + 0.9 + R.uniform(-0.2, 0.2)
                    lg.cyl(0, 0, -0.4, h - 0.5, 0.2, 0.19, n=8)
                    lg.cyl(0, 0, h - 0.5, h, 0.19, 0.03, n=8)
            kit.part(nm + ".band", "wood_weathered").cyl(0, 0, 1.0, 1.25, 0.5, 0.5, n=12)
            kit.part(nm + ".band2", "rope").cyl(0, 0, H - 0.8, H - 0.6, 0.48, 0.48, n=12)
        for nm, mm in (("endbk", Matrix.Identity(4)), ("endbkl", S(-1, 1, 1))):
            kit.default_m = mm
            R = rng(43)
            lg = kit.part(nm + ".logs", "wood_bark")
            for k in range(5):
                h = H * R.uniform(0.2, 0.8)
                with lg.at(T(R.uniform(-0.2, 0.2) + 0.3 * k - 0.6, -0.6 + 0.3 * k, 0), Rx(R.uniform(-0.5, 0.5)), Ry(R.uniform(-0.4, 0.4))):
                    lg.cyl(0, 0, -0.4, h, 0.17, 0.14, n=8)
        kit.default_m = Matrix.Identity(4)
        lg = kit.part("breach.logs", "wood_bark")
        R = rng(44)
        for k in range(9):
            with lg.at(T(R.uniform(-1.8, 1.8), R.uniform(-1.2, 1.2), 0.12), Rz(R.uniform(0, 6.28)), Rx(R.uniform(-0.2, 0.2))):
                lg.cyl(0, 0, -R.uniform(0.6, 1.4), R.uniform(0.6, 1.4), 0.17, 0.15, n=8, rot=0)
    else:
        for nm in ("pier", "end"):
            pk = kit.part(nm + ".post", "wood_weathered")
            pk.box(-0.14, -0.14, -0.4, 0.14, 0.14, H + 0.25, skip=("nz",))
            kit.part(nm + ".cap", "wood_dark").box(-0.2, -0.2, H + 0.25, 0.2, 0.2, H + 0.35, skip=("nz",))
        R = rng(45)
        for nm, mm in (("endbk", Matrix.Identity(4)), ("endbkl", S(-1, 1, 1))):
            kit.default_m = mm
            pk = kit.part(nm + ".post", "wood_weathered")
            with pk.at(T(-0.3, 0, 0), Rx(0.35)):
                pk.box(-0.07, -0.07, -0.3, 0.07, 0.07, H * 0.7)
        kit.default_m = Matrix.Identity(4)
        pl = kit.part("breach.planks", "wood_plank")
        for k in range(8):
            with pl.at(T(R.uniform(-1.5, 1.5), R.uniform(-0.6, 0.6), 0.05), Rz(R.uniform(0, 6.28))):
                pl.box(-0.5, -0.05, 0, 0.5, 0.05, 0.03)


RUN = [("end", -9.5, 0, 0.0), ("seg_a", -6, 0, 0.0), ("seg_b", -2, 0, 0.0), ("seg_c", 2, 0, 0.0), ("seg_b", 6, 0, 0.0), ("pier", 9.5, 0, 0.0)]
EXTRA_EARTH = [("stairs", -4.0, 0, 0.0), ("seg_b", 6.0, 0, 0.0), ("endbk", 8.5, 0, 0.0), ("breach", 14.0, 0, 0.0), ("endbk", 19.5, 0, 3.14159), ("seg_a", 22.5, 0, 0.0)]
EXTRA_SMALL = [("endbk", -6, 0, 0.0), ("seg_b", -2, 0, 0.0), ("breach", 5.0, 0, 0.0), ("endbk", 12, 0, 3.14159), ("seg_a", 15, 0, 0.0)]


def show(kit, tag, lay, views, tgt, rad, fig):
    created = []
    for pre, x, y, rot in lay:
        created += place_copies(kit, pre, (x, y, 0), rot)
    render_views(kit, tag, views, tgt, rad, figure=fig, hide_originals=True)
    for c in created:
        bpy.data.objects.remove(c)


def preview(kit, style):
    small = style in ("palisade", "fence")
    show(kit, "wall_" + style, RUN, [("front", 192, 14, 1.0), ("corner", 140, 25, 1.0), ("back", 340, 24, 1.0)], (0, 0, 3.0 if not small else 1.8), 14 if not small else 10, [(-1.0, 3.2)])
    extra = EXTRA_EARTH if style in ("rammed", "brick", "stone") else EXTRA_SMALL
    cx = 9.0 if style in ("rammed", "brick", "stone") else 4.0
    show(kit, "wall_" + style + "_extra", extra, [("a", 150, 24, 1.0), ("b", 225, 30, 1.0)], (cx, 0, 2.5), 17 if style in ("rammed", "brick", "stone") else 11, [(cx - 2, 4.5)])


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    prev = "--nopreview" not in args
    styles = [a for a in args if not a.startswith("--")] or list(W.STYLES)
    for style in styles:
        kit = Kit("wall_" + style)
        if style in ("rammed", "brick", "stone"):
            mods_earth(kit, style)
        elif style == "ruin":
            mods_ruin(kit)
        else:
            mods_wood(kit, style)
        kit.build_objects()
        kit.bake_ao(tile=4.0)
        kit.export()
        print("STYLE", style, "tris", sum(len(o.data.loop_triangles) for o in kit.objs))
        if prev:
            preview(kit, style)


main()

"""Builds gate_great / gate_town / gate_small / gate_postern (.wkm) with real door leaves (parts leaf_l*, leaf_r*) and previews.
Gate frame: wall along x, outside = +y, passage along y, origin at the centre of the mass on the ground.
tools/slot.sh blender --background --factory-startup --python tools/world/kits/walls/build_gates.py -- great town small postern [--nopreview] [--checker]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from roofs import *
from arch import *
import rubble

# W, D = mass size at the base; Hm = mass top; P = passage width; zs, zc = arch spring and crown height; bat = batter (inward at the top)
GATES = {
    "great": dict(W=26.0, D=12.0, Hm=9.8, P=10.0, zs=5.6, zc=9.0, bat=0.9, pl=1.4, yd=1.4, leaf=4.78),
    "town": dict(W=15.0, D=8.0, Hm=6.4, P=7.0, zs=3.9, zc=5.6, bat=0.6, pl=1.0, yd=0.8, leaf=3.28),
    "small": dict(W=9.0, D=4.4, Hm=4.0, P=4.0, zs=2.7, zc=3.5, bat=0.3, pl=0.7, yd=0.5, leaf=1.88),
    "postern": dict(W=5.2, D=3.4, Hm=7.0, P=2.5, zs=2.1, zc=2.9, bat=0.35, pl=0.8, yd=0.3, leaf=1.13),
}


class G:
    def __init__(self, kind):
        self.kind = kind
        self.__dict__.update(GATES[kind])
        self.a = self.P / 2

    def X(self, z):
        return self.W / 2 - self.bat * z / self.Hm

    def Y(self, z):
        return self.D / 2 - self.bat * z / self.Hm

    def za(self, x):
        return self.zs + (self.zc - self.zs) * math.sqrt(max(0.0, 1.0 - (x / self.a) ** 2))


def mass(kit, g, trim="wall_rammed"):
    N = 16
    ms = kit.part("mass", trim)
    pl = kit.part("plinth", "stone")
    a, zt, z1 = g.a, g.Hm, g.pl
    xs = [-a + 2 * a * i / N for i in range(N + 1)]
    for side in (1, -1):
        Yf = lambda z, s=side: s * g.Y(z)
        for i in range(N):
            za0, za1 = g.za(xs[i]), g.za(xs[i + 1])
            ms.face([(xs[i], Yf(za0), za0), (xs[i + 1], Yf(za1), za1), (xs[i + 1], Yf(zt), zt), (xs[i], Yf(zt), zt)], hint=(0, side, 0.05))
        for sx in (-1, 1):
            xo0, xo1 = sx * g.X(z1), sx * g.X(zt)
            ms.face([(xo0, Yf(z1), z1), (sx * a, Yf(z1), z1), (sx * a, Yf(zt), zt), (xo1, Yf(zt), zt)], hint=(0, side, 0.05))
    for sx in (-1, 1):  # side faces
        ms.face([(sx * g.X(z1), -g.Y(z1), z1), (sx * g.X(z1), g.Y(z1), z1), (sx * g.X(zt), g.Y(zt), zt), (sx * g.X(zt), -g.Y(zt), zt)], hint=(sx, 0, 0.05))
    # plinth, two halves with the portal between
    for sx in (-1, 1):
        xb, xt = g.X(0) + 0.45, g.X(z1) + 0.14
        yb, yt = g.D / 2 + 0.45, g.Y(z1) + 0.14
        xi = a
        bot = [(sx * xb, -yb, -0.6), (sx * xi, -yb, -0.6), (sx * xi, yb, -0.6), (sx * xb, yb, -0.6)]
        top = [(sx * xt, -yt, z1), (sx * xi, -yt, z1), (sx * xi, yt, z1), (sx * xt, yt, z1)]
        if sx > 0:
            bot, top = [bot[1], bot[0], bot[3], bot[2]], [top[1], top[0], top[3], top[2]]
        pl.hexa(bot, top, skip=("nz", "s1" if sx < 0 else "s3"))
    # deck on top
    dk = kit.part("deck", "stone_paving")
    dk.box(-g.X(zt) + 0.05, -g.Y(zt) + 0.05, zt, g.X(zt) - 0.05, g.Y(zt) - 0.05, zt + 0.05, skip=("nz",))
    ms.face([(-g.X(zt), -g.Y(zt), zt), (g.X(zt), -g.Y(zt), zt), (g.X(zt), g.Y(zt), zt), (-g.X(zt), g.Y(zt), zt)], hint=(0, 0, 1))


def tunnel(kit, g):
    a, zs, zc = g.a, g.zs, g.zc
    br = kit.part("lining", "wall_brick")
    fl = kit.part("floor_p", "stone_paving")
    Y0 = g.Y(0)
    fl.box(-a, -Y0, 0.0, a, Y0, 0.03, skip=("nz", "nx", "px", "ny", "py"))
    # niche for the open leaves
    L = g.leaf
    ya, yb = max(-Y0 + 0.5, g.yd - L - 0.45), g.yd + 0.45
    nd = 0.174 * L + 0.42
    for sx in (-1, 1):
        def wall(y0_, y1_):
            if y1_ - y0_ > 1e-3:
                br.face([(sx * a, y0_, 0), (sx * a, y1_, 0), (sx * a, y1_, zs), (sx * a, y0_, zs)], hint=(-sx, 0, 0))
        wall(-Y0, ya)
        wall(yb, Y0)
        # niche: back, ceiling strip, end caps
        br.face([(sx * (a + nd), ya, 0), (sx * (a + nd), yb, 0), (sx * (a + nd), yb, zs), (sx * (a + nd), ya, zs)], hint=(-sx, 0, 0))
        br.face([(sx * a, ya, zs), (sx * (a + nd), ya, zs), (sx * (a + nd), yb, zs), (sx * a, yb, zs)], hint=(0, 0, -1))
        br.face([(sx * a, ya, 0), (sx * (a + nd), ya, 0), (sx * (a + nd), ya, zs), (sx * a, ya, zs)], hint=(0, 1, 0))
        br.face([(sx * a, yb, 0), (sx * (a + nd), yb, 0), (sx * (a + nd), yb, zs), (sx * a, yb, zs)], hint=(0, -1, 0))
    # vault: half ellipse extruded along y, ends follow the batter of the facades
    n = 14
    ys = [-1.0, -0.5, 0.0, 0.5, 1.0]
    P = []
    for t in range(n + 1):
        th = math.pi * t / n
        x, z = -a * math.cos(th), zs + (zc - zs) * math.sin(th)
        P.append([(x, y * g.Y(z) if abs(y) == 1.0 else y * Y0, z) for y in ys])
    br.grid(P, smooth=False, hint=lambda c: V(-c.x, 0, zs * 0.5 - c.z))
    # arch ring (voussoirs) proud of both facades + keystone
    st = kit.part("archring", "stone")
    rw = 0.65 if g.kind in ("great", "town") else 0.45
    m = 14
    for side in (1, -1):
        def ff(x, z, s=side):
            return (x, s * (g.Y(z) + 0.12), z)
        inner = [(-a, 0.0)] + [(-a, zs)] + [(a * math.cos(math.pi - math.pi * i / m), zs + (zc - zs) * math.sin(math.pi * i / m)) for i in range(1, m)] + [(a, zs), (a, 0.0)]
        outer = [(-a - rw, 0.0)] + [(-a - rw, zs)] + [((a + rw) * math.cos(math.pi - math.pi * i / m), zs + (zc - zs + rw) * math.sin(math.pi * i / m)) for i in range(1, m)] + [(a + rw, zs), (a + rw, 0.0)]
        for i in range(len(inner) - 1):
            st.face([ff(*inner[i]), ff(*inner[i + 1]), ff(*outer[i + 1]), ff(*outer[i])], hint=(0, side, 0))
        kz = zc + rw * 0.6
        st.box(-0.34, side * (g.Y(zc) + 0.0), zc - 0.02, 0.34, side * (g.Y(zc) + 0.3), kz + 0.5, skip=("nz",)) if side > 0 else st.box(-0.34, -(g.Y(zc) + 0.3), zc - 0.02, 0.34, -(g.Y(zc)), kz + 0.5, skip=("nz",))


def parapet(kit, g, tx=None):
    z = g.Hm + 0.05
    lo, hi, t = {"great": (0.85, 1.5, 0.55), "town": (0.8, 1.35, 0.5), "small": (0.5, 0.95, 0.38), "postern": (0.8, 1.4, 0.5)}[g.kind]
    merlon_ring(kit, g.X(g.Hm) - 0.02, g.Y(g.Hm) - 0.02, z, trim="wall_brick" if g.kind == "town" else "wall_rammed", low=lo, high=hi, t=t, period=2.0 if g.kind != "small" else 1.5)


def leaves(kit, g):
    a = g.a - 0.02
    door_leaf(kit, "leaf_l", -a, g.yd, -1, g.P / 2, g.zs, g.zc, g.leaf)
    door_leaf(kit, "leaf_r", a, g.yd, +1, g.P / 2, g.zs, g.zc, g.leaf)
    kit.anchor("hinge_l", (-a, g.yd, 0))
    kit.anchor("hinge_r", (a, g.yd, 0))


def lanterns(kit, pts):
    p = kit.part("lantern", "lantern_paper")
    c = kit.part("lantern_cap", "bronze")
    for x, y, z in pts:
        p.box(x - 0.22, y - 0.22, z - 0.7, x + 0.22, y + 0.22, z - 0.1, skip=("pz", "nz"))
        c.box(x - 0.26, y - 0.26, z - 0.1, x + 0.26, y + 0.26, z, skip=("nz",))
        c.box(x - 0.24, y - 0.24, z - 0.78, x + 0.24, y + 0.24, z - 0.7, skip=("pz",))
        c.box(x - 0.01, y - 0.01, z, x + 0.01, y + 0.01, z + 0.35)


def banner_hooks(kit, pts):
    """pts: (x, y, z, yaw): iron hook = bracket sticking out of a beam; anchor_banner_N at the tip."""
    ir = kit.part("hooks", "iron")
    for i, (x, y, z, yaw) in enumerate(pts):
        with ir.at(T(x, y, z), Rz(yaw)):
            ir.box(-0.04, 0.0, -0.05, 0.04, 0.9, 0.05)
            ir.box(-0.04, 0.82, -0.05, 0.04, 0.9, 0.35)
            ir.box(-0.1, -0.08, -0.25, 0.1, 0.0, 0.25)
        tip = Rz(yaw) @ V(0, 0.86, 0.3)
        kit.anchor("banner_%d" % i, (x + tip.x, y + tip.y, z + tip.z))


def build(kind):
    g = G(kind)
    kit = Kit("gate_" + kind)
    mass(kit, g, "wall_brick" if kind == "town" else "wall_rammed")
    tunnel(kit, g)
    leaves(kit, g)
    parapet(kit, g)
    zt = g.Hm + 0.05
    if kind == "great":
        s1 = storey(kit, 0, 0, zt, 6, 2, 3.2, 3.0, 2.9, r=0.34, rot=0.0, wall_in=0.12)
        ze1 = s1["top"] + 0.6
        hx, hy = s1["hx"], s1["hy"]
        s2z = ze1 + 1.1
        skirt_roof(kit, 0, 0, ze1, hx + 2.0, hy + 2.0, 6.5, 3.1, 1.1, rs=1.15, oh=1.1)
        s2 = storey(kit, 0, 0, s2z, 4, 2, 3.0, 2.6, 2.4, r=0.3, wall_in=0.1)
        ze2 = s2["top"] + 0.6
        hx2, hy2 = s2["hx"], s2["hy"]
        info = hip_roof(kit, 0, 0, ze2, hx2 + 2.3, hy2 + 2.3, 3.0, rs=1.25, oh=1.2)
        lanterns(kit, [(sx * (hx + 1.6), sy * (hy + 1.6), ze1 + 0.2) for sx in (-1, 1) for sy in (-1, 1)] + [(0.0, hy + 1.7, ze1 + 0.2)])
        banner_hooks(kit, [(x, g.Y(g.Hm), g.Hm + 1.05, 0.0) for x in (-10.5, -7.5, 7.5, 10.5)])
        kit.anchor("top", (0, 0, info["top"] + 0.9))
    elif kind == "town":
        s1 = storey(kit, 0, 0, zt, 4, 2, 2.6, 2.3, 2.6, r=0.3)
        ze = s1["top"] + 0.6
        info = hip_roof(kit, 0, 0, ze, s1["hx"] + 2.0, s1["hy"] + 2.0, 2.6, rs=1.1, oh=1.1)
        lanterns(kit, [(sx * (s1["hx"] + 1.4), sy * (s1["hy"] + 1.4), ze + 0.2) for sx in (-1, 1) for sy in (-1, 1)])
        banner_hooks(kit, [(x, g.Y(g.Hm), g.Hm + 1.05, 0.0) for x in (-6.0, 6.0)])
        kit.anchor("top", (0, 0, info["top"] + 0.9))
    elif kind == "small":
        s1 = storey(kit, 0, 0, zt, 2, 1, 2.2, 2.0, 2.3, r=0.24, windows=False)
        ze = s1["top"] + 0.6
        info = hip_roof(kit, 0, 0, ze, s1["hx"] + 1.7, s1["hy"] + 1.7, 1.9, rs=0.9, oh=1.0)
        kit.anchor("top", (0, 0, info["top"] + 0.7))
    kit.anchor("passage", (0, 0, 0))
    return kit, g


def breaks_heap(kit):
    pass


def preview(kit, g, tag, leaves_open=False):
    c, R = kit_bounds(kit)
    R *= 1.6
    tgt = (0, 0, c.z)
    views = [("front", 200, 12, 1.0), ("corner", 140, 20, 1.0), ("back", 310, 14, 1.0)]
    render_views(kit, tag, views, tgt, R, figure=[(g.P / 2 + 1.6, g.D / 2 + 2.5), (-1.2, g.D / 2 + 3.0)])
    # open pose: leaves swung 100 degrees
    for ob in list(kit.objs):
        pn = ob.name.split("__")[0]
        if pn.startswith("leaf_l"):
            ob.rotation_euler.z = math.radians(-100)
        if pn.startswith("leaf_r"):
            ob.rotation_euler.z = math.radians(100)
    render_views(kit, tag + "_open", [("front", 200, 12, 1.0), ("tunnel", 175, 6, 0.8)], tgt, R, figure=[(g.P / 2 + 1.6, g.D / 2 + 2.5)])


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    prev = "--nopreview" not in args
    for kind in [a for a in args if not a.startswith("--")] or list(GATES):
        kit, g = build(kind)
        kit.build_objects()
        kit.bake_ao(rays=12, maxd=3.5)
        kit.export()
        print("GATE", kind, "tris", sum(len(o.data.loop_triangles) for o in kit.objs))
        if prev:
            preview(kit, g, "gate_" + kind)


main()

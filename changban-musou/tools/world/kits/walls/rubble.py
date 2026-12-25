"""Rubble heaps (collapsed rammed earth, stone, broken tiles, timbers) used by breaches, ruins, broken gates and towers."""
import math
from common import *

MIX_EARTH = (("wall_rammed", 0.55), ("stone", 0.25), ("stone_dark", 0.1), ("roof_tile_dark", 0.1))


def _pick(R, mix):
    t = R.random() * sum(w for _, w in mix)
    for trim, w in mix:
        t -= w
        if t <= 0:
            return trim
    return mix[-1][0]


def chunk(p, R, cx, cy, cz, size, flat=0.7, jit=0.16):
    """One irregular convex chunk (jittered box), random yaw/tilt."""
    sx, sy, sz = size * R.uniform(0.7, 1.3), size * R.uniform(0.7, 1.3), size * flat * R.uniform(0.7, 1.2)

    def corner(i, j, zz):
        return ((i - 0.5) * sx + R.uniform(-jit, jit) * size, (j - 0.5) * sy + R.uniform(-jit, jit) * size, zz * sz + R.uniform(-jit, jit) * size * 0.5)
    bot = [corner(0, 0, -0.5), corner(1, 0, -0.5), corner(1, 1, -0.5), corner(0, 1, -0.5)]
    top = [corner(0, 0, 0.5), corner(1, 0, 0.5), corner(1, 1, 0.5), corner(0, 1, 0.5)]
    with p.at(T(cx, cy, cz), Rz(R.uniform(0, 6.28)), Rx(R.uniform(-0.35, 0.35)), Ry(R.uniform(-0.35, 0.35))):
        p.hexa(bot, top)


def heap(kit, name, cx, cy, rx, ry, hmax, n, seed, mix=MIX_EARTH, size=(0.45, 1.3), yaw=0.0, timbers=0, timber_len=2.4, below=0.15):
    """Elliptic mound of chunks with a few timbers. Parts: <name>.<trim>."""
    R = rng(seed)
    parts = {}
    for i in range(n):
        a = R.uniform(0, 2 * math.pi)
        r = math.sqrt(R.random()) * 0.96
        x, y = r * math.cos(a), r * math.sin(a)
        h = hmax * max(0.0, 1 - r * r) ** 1.1
        sz = lerp(size[0], size[1], max(0.0, 1.0 - r)) * R.uniform(0.8, 1.15)
        trim = _pick(R, mix)
        p = parts.get(trim) or kit.part(name + "." + trim.replace("_", ""), trim)
        parts[trim] = p
        wx = cx + (x * rx) * math.cos(yaw) - (y * ry) * math.sin(yaw)
        wy = cy + (x * rx) * math.sin(yaw) + (y * ry) * math.cos(yaw)
        chunk(p, R, wx, wy, max(0.0, h * R.uniform(0.35, 0.95)) + sz * 0.25 - below, sz)
    if timbers:
        tp = kit.part(name + ".timber", "wood_weathered")
        for i in range(timbers):
            a = R.uniform(0, 2 * math.pi)
            r = R.uniform(0.0, 0.7)
            x, y = r * rx * math.cos(a), r * ry * math.sin(a)
            h = hmax * max(0.0, 1 - r * r) * 0.8
            with tp.at(T(cx + x, cy + y, h + 0.2), Rz(R.uniform(0, 6.28)), Ry(R.uniform(-0.5, 0.5))):
                L_ = timber_len * R.uniform(0.6, 1.2)
                tp.box(-L_ / 2, -0.09, -0.09, L_ / 2, 0.09, 0.09)

"""Runs sim_test.gd in the Python GDScript simulator. Never starts Godot.

    python3 tools/check/gdsim.py tools/world/weather_tests/run_sim.py

The gdsim engine stubs have no Geometry2D and no mesh arrays for primitive meshes, so this file adds small stand-ins first.
"""
import math
import os
import sys

from gdrt import containers as C
from gdrt import engine as E
from gdrt import vec as V

# ---- stand-ins for engine functions that the simulator leaves empty
G2 = E.cls("Geometry2D")


def _pip(self, p, poly):
    pts = [(q.x, q.y) for q in poly]
    x, y = p.x, p.y
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _closest(self, p, a, b):
    abx, aby = b.x - a.x, b.y - a.y
    l2 = abx * abx + aby * aby
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((p.x - a.x) * abx + (p.y - a.y) * aby) / l2))
    return V.Vector2(a.x + abx * t, a.y + aby * t)


def _offset(self, poly, delta, join=0):
    out = C.Array()
    out.append(poly)
    return out


def _triangulate(self, poly):
    n = len(poly)
    idx = []
    for i in range(1, n - 1):
        idx += [0, i, i + 1]
    return C.PackedInt32Array(idx)


G2.is_point_in_polygon = _pip
G2.get_closest_point_to_segment = _closest
G2.offset_polygon = _offset
G2.triangulate_polygon = _triangulate

PM = E.cls("PrimitiveMesh")


def _gma(self):
    a = C.Array()
    for _ in range(13):
        a.append(None)
    a[0] = C.PackedVector3Array([V.Vector3(0, 0, 0), V.Vector3(1, 0, 0), V.Vector3(0, 1, 0)])
    a[1] = C.PackedVector3Array([V.Vector3(0, 0, 1)] * 3)
    a[12] = C.PackedInt32Array([0, 1, 2])
    return a


PM.get_mesh_arrays = _gma

# ---- run
here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "tools/world/weather_tests"
T = sim.load(os.path.join(here, "sim_test.gd"))
Node3D = E.cls("Node3D")
total = 0
for name in ("test_geometry", "test_fx", "test_weather", "test_water", "test_water_straight", "test_banners", "test_flag"):
    t = T.new()
    root = Node3D()
    sim.tree.root.add_child(root)
    print("=== " + name)
    getattr(t, name)(root, sim)
    total += t.fails
    root.queue_free()
    sim.run(0.1)
print("TOTAL FAILS:", total)
sys.exit(1 if total else 0)

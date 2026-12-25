"""Micro benchmark of the hot gdrt math operations: python3 tools/check/tests/bench_gdrt.py [--n 300000] [--float32]

Prints operations per second and microseconds per operation. Reference: a plain Python call of an empty lambda is about 0.03 us.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300000)
    ap.add_argument("--float32", action="store_true")
    args = ap.parse_args()
    from gdrt import config
    config.float32 = args.float32
    from gdrt.vec import Vector2, Vector3, Vector2i, Rect2
    from gdrt.xform import Basis, Quaternion, Transform3D, Transform2D
    from gdrt.color import Color

    a2, b2 = Vector2(1.5, 2.5), Vector2(0.25, -4.0)
    a3, b3 = Vector3(1.5, 2.5, -3.5), Vector3(0.25, -4.0, 1.0)
    basis = Basis(Vector3(0, 0.6, 0.8), 0.7)
    quat = Quaternion(Vector3(0, 0.6, 0.8), 0.7)
    t3 = Transform3D(basis, Vector3(1, 2, 3))
    t2 = Transform2D(0.3, Vector2(1, 2))
    c1, c2 = Color(0.1, 0.2, 0.3, 1.0), Color(0.9, 0.8, 0.7, 0.5)
    i2 = Vector2i(3, 4)
    rect = Rect2(0, 0, 4, 4)
    cases = [
        ("Vector2 + Vector2", lambda: a2 + b2),
        ("Vector2 - Vector2", lambda: a2 - b2),
        ("Vector2 * float", lambda: a2 * 2.5),
        ("Vector2 / float", lambda: a2 / 2.5),
        ("Vector2.length()", lambda: a2.length()),
        ("Vector2.normalized()", lambda: a2.normalized()),
        ("Vector2.distance_to()", lambda: a2.distance_to(b2)),
        ("Vector2.dot()", lambda: a2.dot(b2)),
        ("Vector2.rotated()", lambda: a2.rotated(0.3)),
        ("Vector2.lerp()", lambda: a2.lerp(b2, 0.3)),
        ("Vector2(x, y) construct", lambda: Vector2(1.5, 2.5)),
        ("Vector2 == Vector2", lambda: a2 == b2),
        ("Vector2i + Vector2i", lambda: i2 + i2),
        ("Rect2.has_point()", lambda: rect.has_point(a2)),
        ("Vector3 + Vector3", lambda: a3 + b3),
        ("Vector3 * float", lambda: a3 * 2.5),
        ("Vector3.length()", lambda: a3.length()),
        ("Vector3.normalized()", lambda: a3.normalized()),
        ("Vector3.distance_to()", lambda: a3.distance_to(b3)),
        ("Vector3.dot()", lambda: a3.dot(b3)),
        ("Vector3.cross()", lambda: a3.cross(b3)),
        ("Vector3.lerp()", lambda: a3.lerp(b3, 0.3)),
        ("Basis * Vector3", lambda: basis * a3),
        ("Basis * Basis", lambda: basis * basis),
        ("Transform3D * Vector3", lambda: t3 * a3),
        ("Transform3D * Transform3D", lambda: t3 * t3),
        ("Transform2D * Vector2", lambda: t2 * a2),
        ("Quaternion * Vector3", lambda: quat * a3),
        ("Quaternion * Quaternion", lambda: quat * quat),
        ("Color.lerp()", lambda: c1.lerp(c2, 0.3)),
        ("Color * float", lambda: c1 * 0.5),
    ]
    n = args.n
    base = None
    print(f"{'operation':32s} {'ops/s':>12s} {'us/op':>8s}   (n={n}, float32={args.float32})")
    for name, fn in cases:
        for _ in range(1000):
            fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        dt = time.perf_counter() - t0
        if base is None:
            t0 = time.perf_counter()
            noop = lambda: None  # noqa: E731
            for _ in range(n):
                noop()
            base = (time.perf_counter() - t0) / n
        per = dt / n - base  # subtract the cost of calling the lambda
        print(f"{name:32s} {1 / max(per, 1e-9):12,.0f} {per * 1e6:8.3f}")


if __name__ == "__main__":
    main()

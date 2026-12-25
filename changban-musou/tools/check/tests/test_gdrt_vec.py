"""Tests of gdrt.vec (Vector2/2i/3/3i/4/4i, Rect2/Rect2i, AABB, Plane).

Expected values come from, in this order: (1) the Godot 4.8 class reference examples (run by gdrt_docexamples), (2) the C++ source in
tools/check/data/src_ref (named in the comment of a test), (3) hand derivation (stated). Never from running gdrt itself.
Run: python3 -m unittest discover -s tools/check/tests -p 'test_gdrt_vec.py'
"""
import math
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

import gdrt_docexamples as docs  # noqa: E402
import gdrt_xmlwalk as xw  # noqa: E402
from gdrt import vec  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.vec import (  # noqa: E402
    AABB, Plane, Rect2, Rect2i, Vector2, Vector2i, Vector3, Vector3i, Vector4, Vector4i,
)

PI = math.pi
VEC_TYPES = ("Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Vector4i", "Rect2", "Rect2i", "AABB", "Plane")

# Documentation examples that disagree with the 4.8 source code (checked by hand; documentation is stale or wrong).
DOC_ERRORS = {
    # operator * (int) of Vector4i returns a Vector4i; the doc text shows floats by mistake
    ("Vector4i", "Vector4i(10, 20, 30, 40) * 2"),
    # trailing prose in the comment of the example
    ("Vector2", "Vector2(1, 0).angle()"),
}


def flat(v):
    return xw.flat(v)


class Base(unittest.TestCase):
    def near(self, v, *expected, tol=1e-6):
        got = flat(v) if not isinstance(v, (list, tuple)) else list(v)
        self.assertEqual(len(got), len(expected), f"{v} vs {expected}")
        for g, e in zip(got, expected):
            if math.isnan(e):
                self.assertTrue(math.isnan(g), f"{v} vs {expected}")
            else:
                self.assertAlmostEqual(g, e, delta=tol, msg=f"{v} vs {expected}")

    def err(self, fn, *args, text=None):
        with self.assertRaises(GDError) as cm:
            fn(*args)
        if text:
            self.assertIn(text, str(cm.exception))


class TestXmlCompleteness(unittest.TestCase):
    """Every constructor, member, constant, method and operator of the XML exists and has the documented type."""

    def test_walk(self):
        bad = []
        total = 0
        for t in VEC_TYPES:
            for kind, desc, err in xw.walk(t):
                total += 1
                if err:
                    bad.append(f"{t} {kind} {desc}: {err}")
        self.assertGreater(total, 400)
        self.assertEqual(bad, [])


class TestDocExamples(unittest.TestCase):
    def test_documented_outputs(self):
        checked, mism, skipped = docs.run(VEC_TYPES)
        self.assertGreater(checked, 40)
        unexpected = [m for m in mism if (m[0], m[1]) not in DOC_ERRORS]
        self.assertEqual(unexpected, [])


class TestText(Base):
    # core/math/vector2.cpp:219 uses String::num_real(x, true): whole numbers print with ".0" (also seen in the docs).
    def test_str_vectors(self):
        self.assertEqual(str(Vector2(1, 2)), "(1.0, 2.0)")
        self.assertEqual(str(Vector2(0.5, 1.25)), "(0.5, 1.25)")
        self.assertEqual(str(Vector2(1 / 3, -2)), "(0.333333, -2.0)")
        self.assertEqual(str(Vector3(1, 2, 3)), "(1.0, 2.0, 3.0)")
        self.assertEqual(str(Vector4(1, 2, 3, 4.5)), "(1.0, 2.0, 3.0, 4.5)")
        self.assertEqual(str(Vector2i(1, -2)), "(1, -2)")
        self.assertEqual(str(Vector3i(1, 2, 3)), "(1, 2, 3)")

    def test_num_real_precision_rule(self):
        # num_real(float): 6 decimals, minus floor(log10(|x|)) for |x| > 10 (ustring.cpp:1578-1622)
        self.assertEqual(vec.fstr(123456.789), "123456.8")
        self.assertEqual(vec.fstr(12.3456789), "12.34568")  # 6 - floor(log10(12.3)) = 5 decimals
        self.assertEqual(vec.fstr(0.000001), "0.000001")
        self.assertEqual(vec.fstr(1e-7), "0.0")
        self.assertEqual(vec.fstr(float("inf")), "inf")
        self.assertEqual(vec.fstr(float("nan")), "nan")
        self.assertEqual(vec.fstr(-0.5), "-0.5")

    def test_str_rect_plane_aabb(self):
        self.assertEqual(str(Rect2(1, 2, 3, 4)), "[P: (1.0, 2.0), S: (3.0, 4.0)]")
        self.assertEqual(str(Rect2i(1, 2, 3, 4)), "[P: (1, 2), S: (3, 4)]")
        self.assertEqual(str(AABB(Vector3(1, 2, 3), Vector3(4, 5, 6))), "[P: (1.0, 2.0, 3.0), S: (4.0, 5.0, 6.0)]")
        # plane.cpp:189: D uses num_real(d, false) -> no ".0"
        self.assertEqual(str(Plane(Vector3(0, 1, 0), 2.0)), "[N: (0.0, 1.0, 0.0), D: 2]")

    def test_var_str(self):
        self.assertEqual(Vector2(1, 0.5).var_str(), "Vector2(1, 0.5)")
        self.assertEqual(Vector3i(1, 2, 3).var_str(), "Vector3i(1, 2, 3)")
        self.assertEqual(Rect2(0, 0, 4, 3).var_str(), "Rect2(0, 0, 4, 3)")


class TestVector2(Base):
    def test_arithmetic(self):
        a, b = Vector2(10, 20), Vector2(3, 4)
        self.near(a + b, 13, 24)
        self.near(a - b, 7, 16)
        self.near(a * b, 30, 80)
        self.near(a / Vector2(2, 5), 5, 4)
        self.near(a * 2, 20, 40)
        self.near(0.5 * a, 5, 10)
        self.near(a / 4, 2.5, 5)
        self.near(-a, -10, -20)
        self.near(+a, 10, 20)

    def test_division_by_zero_is_ieee(self):
        # vector2.h: x / p_rvalue, no check -> inf / nan, no error
        v = Vector2(1, -1) / 0.0
        self.assertEqual((v.x, v.y), (math.inf, -math.inf))
        z = Vector2(0, 0) / 0.0
        self.assertTrue(math.isnan(z.x))
        self.assertEqual(Vector2(1, 1).inverse().x, 1.0)
        self.assertEqual(Vector2(0, 2).inverse().x, math.inf)

    def test_bad_operands_raise(self):
        self.err(lambda: Vector2(1, 2) + 5, text="Invalid operands 'Vector2' and 'int' in operator '+'.")
        self.err(lambda: Vector2(1, 2) * "a")
        self.err(lambda: 5 - Vector2(1, 2))
        self.err(lambda: Vector2(1, 2) < 3)

    def test_compare_hash(self):
        self.assertTrue(Vector2(1, 2) == Vector2(1.0, 2.0))
        self.assertFalse(Vector2(1, 2) == Vector2i(1, 2))
        self.assertTrue(Vector2(1, 2) != Vector2(1, 3))
        self.assertEqual({Vector2(1, 2): "a"}[Vector2(1.0, 2.0)], "a")
        nan = Vector2(math.nan, 0)
        self.assertFalse(nan == nan)
        # lexicographic order of vector2.h operator<
        self.assertTrue(Vector2(1, 5) < Vector2(2, 0))
        self.assertTrue(Vector2(1, 1) < Vector2(1, 2))
        self.assertTrue(Vector2(1, 2) <= Vector2(1, 2))
        self.assertFalse(Vector2(1, 3) <= Vector2(1, 2))
        self.assertTrue(Vector2(2, 0) >= Vector2(1, 9))

    def test_truthiness_variant_is_zero(self):
        self.assertFalse(Vector2.ZERO)
        self.assertTrue(Vector2(0, 0.1))

    def test_length_normalize(self):
        self.assertEqual(Vector2(3, 4).length(), 5.0)
        self.assertEqual(Vector2(3, 4).length_squared(), 25.0)
        self.near(Vector2(3, 4).normalized(), 0.6, 0.8)
        self.near(Vector2.ZERO.normalized(), 0, 0)  # vector2.cpp:42 zero() when length 0
        self.near(Vector2(math.inf, 1).normalized(), 0, 0)  # not finite -> zero
        self.assertTrue(Vector2(0.6, 0.8).is_normalized())
        self.assertFalse(Vector2(1, 1).is_normalized())
        self.assertEqual(Vector2(1, 1).distance_to(Vector2(4, 5)), 5.0)
        self.assertEqual(Vector2(1, 1).distance_squared_to(Vector2(4, 5)), 25.0)
        self.near(Vector2(0, 0).direction_to(Vector2(0, 7)), 0, 1)

    def test_angles(self):
        self.assertAlmostEqual(Vector2(1, 1).angle(), PI / 4)
        self.assertAlmostEqual(Vector2(1, 0).angle_to(Vector2(0, 1)), PI / 2)
        self.assertAlmostEqual(Vector2(0, 1).angle_to(Vector2(1, 0)), -PI / 2)
        self.assertAlmostEqual(Vector2(1, 1).angle_to_point(Vector2(1, 2)), PI / 2)
        self.near(Vector2.from_angle(PI / 2), 0, 1)
        self.near(Vector2.RIGHT.rotated(PI / 2), 0, 1)
        self.near(Vector2(0, 1).rotated(PI), 0, -1)
        self.near(Vector2(1, 0).slerp(Vector2(0, 1), 0.5), math.sqrt(0.5), math.sqrt(0.5))
        self.near(Vector2(2, 0).slerp(Vector2(0, 4), 0.5), 3 * math.sqrt(0.5), 3 * math.sqrt(0.5))  # lengths lerped 2 -> 4

    def test_products(self):
        self.assertEqual(Vector2(1, 2).dot(Vector2(3, 4)), 11.0)
        self.assertEqual(Vector2(1, 2).cross(Vector2(3, 4)), -2.0)  # 1*4 - 2*3
        self.near(Vector2(1, 0).orthogonal(), 0, -1)  # (y, -x), vector2.h
        self.near(Vector2(2, 3).project(Vector2(4, 0)), 2, 0)
        self.assertEqual(Vector2(4, 2).aspect(), 2.0)

    def test_reflection(self):
        n = Vector2(0, 1)
        self.near(Vector2(1, -1).reflect(n), -1, -1)  # 2*n*(v.n) - v
        self.near(Vector2(1, -1).bounce(n), 1, 1)
        self.near(Vector2(1, -1).slide(n), 1, 0)
        self.err(lambda: Vector2(1, 1).slide(Vector2(2, 0)), text="must be normalized")  # MATH_CHECKS error

    def test_rounding_and_snapping(self):
        self.near(Vector2(0.5, -0.5).round(), 1, -1)  # std::round: away from zero
        self.near(Vector2(2.5, -2.5).round(), 3, -3)
        self.near(Vector2(1.7, -1.2).floor(), 1, -2)
        self.near(Vector2(1.2, -1.7).ceil(), 2, -1)
        self.near(Vector2(1.4, 2.6).snapped(Vector2(1, 1)), 1, 3)
        self.near(Vector2(7, 7).snappedf(5), 5, 5)  # floor(7/5+0.5)*5
        self.near(Vector2(7, 7).snappedf(0), 7, 7)  # step 0: unchanged
        self.near(Vector2(-1, 5).posmod(3), 2, 2)
        self.near(Vector2(-1, 5).posmodv(Vector2(3, 4)), 2, 1)
        self.near(Vector2(-2, 0).sign(), -1, 0)
        self.near(Vector2(-3, 4).abs(), 3, 4)

    def test_clamps_minmax(self):
        self.near(Vector2(-5, 5).clamp(Vector2(-1, -1), Vector2(1, 1)), -1, 1)
        self.near(Vector2(-5, 5).clampf(-2, 2), -2, 2)
        self.near(Vector2(1, 5).min(Vector2(3, 2)), 1, 2)
        self.near(Vector2(1, 5).max(Vector2(3, 2)), 3, 5)
        self.near(Vector2(1, 5).minf(2), 1, 2)
        self.near(Vector2(1, 5).maxf(2), 2, 5)
        self.assertEqual((Vector2(1, 2).min_axis_index(), Vector2(1, 2).max_axis_index()), (0, 1))
        self.assertEqual((Vector2(2, 2).min_axis_index(), Vector2(2, 2).max_axis_index()), (1, 0))  # ties, vector2.h

    def test_interpolation(self):
        self.near(Vector2(0, 0).lerp(Vector2(10, 20), 0.25), 2.5, 5)
        self.near(Vector2(10, 10).move_toward(Vector2(20, 10), 3), 13, 10)
        self.near(Vector2(10, 10).move_toward(Vector2(11, 10), 3), 11, 10)
        self.near(Vector2(3, 4).limit_length(2), 1.2, 1.6)
        self.near(Vector2(0.3, 0.4).limit_length(2), 0.3, 0.4)
        # cubic_interpolate of equal control points is linear in this setting (Catmull-Rom with pre=a, post=b)
        self.near(Vector2(0, 0).cubic_interpolate(Vector2(1, 1), Vector2(-1, -1), Vector2(2, 2), 0.5), 0.5, 0.5)
        self.near(Vector2(0, 0).bezier_interpolate(Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), 0.5), 0.5, 0.75)  # B(0.5)
        self.near(Vector2(0, 0).bezier_derivative(Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), 0.5), 1.5, 0.0)

    def test_approx_and_finite(self):
        self.assertTrue(Vector2(1, 1).is_equal_approx(Vector2(1.000001, 1)))
        self.assertFalse(Vector2(1, 1).is_equal_approx(Vector2(1.01, 1)))
        self.assertTrue(Vector2(1e-6, 0).is_zero_approx())
        self.assertFalse(Vector2(1, 0).is_zero_approx())
        self.assertFalse(Vector2(math.nan, 0).is_finite())
        self.assertTrue(Vector2(1, 2).is_finite())

    def test_index_with_setitem(self):
        v = Vector2(1, 2)
        self.assertEqual((v[0], v[1]), (1.0, 2.0))
        self.err(lambda: v[2], text="Out of bounds get index '2'")
        self.err(lambda: v[-1])  # variant_setget.cpp: negative index is out of bounds for builtin vectors
        self.near(v._with("x", 5), 5, 2)
        self.near(v._with("y", 7), 1, 7)
        self.near(v._setitem(1, 9), 1, 9)
        self.near(v, 1, 2)  # immutable
        self.err(v._with, "z", 1)
        self.near(v._with("x", 3), 3, 2)  # int value converts to float
        self.assertIs(type(v._with("x", 3).x), float)

    def test_iteration_is_range(self):
        # variant_setget.cpp iter_init: Vector2 iterates from x (inclusive) to y (exclusive) in steps of 1
        self.assertEqual(list(Vector2(1, 4)), [1.0, 2.0, 3.0])
        self.assertEqual(list(Vector2(3, 3)), [])
        self.assertEqual(list(Vector2(2.5, 5)), [2.5, 3.5, 4.5])

    def test_constructors(self):
        self.near(Vector2(), 0, 0)
        self.near(Vector2(Vector2i(3, 4)), 3, 4)
        self.near(Vector2(Vector2(1, 2)), 1, 2)
        self.assertIs(type(Vector2(1, 2).x), float)
        self.err(Vector2, "a", 1)
        self.err(Vector2, 1)
        with self.assertRaises((GDError, TypeError)):  # wrong argument count (the transpiler rejects it statically)
            Vector2(1, 2, 3)

    def test_constants(self):
        self.near(Vector2.UP, 0, -1)  # 2D: up is -y
        self.near(Vector2.DOWN, 0, 1)
        self.near(Vector2.LEFT, -1, 0)
        self.near(Vector2.RIGHT, 1, 0)
        self.assertEqual(Vector2.INF.x, math.inf)
        self.assertEqual((Vector2.AXIS_X, Vector2.AXIS_Y), (0, 1))


class TestVector2i(Base):
    def test_docs_semantics(self):
        self.assertEqual(str(Vector2i(10, -20) % Vector2i(7, 8)), "(3, -4)")  # truncated remainder (docs)
        self.assertEqual(str(Vector2i(10, -20) % 7), "(3, -6)")
        self.assertEqual(str(Vector2i(10, 15) * 0.9), "(9.0, 13.5)")  # int * float -> Vector2
        self.assertEqual(str(Vector2i(1, 2) / 2.5), "(0.4, 0.8)")

    def test_integer_division_truncates_toward_zero(self):
        self.near(Vector2i(7, -7) / 2, 3, -3)  # C++ int division
        self.near(Vector2i(-7, 7) / Vector2i(2, -2), -3, -3)
        self.near(Vector2i(-7, 7) % 3, -1, 1)  # sign of the dividend
        self.assertIs(type(Vector2i(7, 7) / 2), Vector2i)
        self.assertIs(type(Vector2i(7, 7) / 2.0), Vector2)
        # division_no_overflow / modulo_no_overflow with -1
        self.near(Vector2i(-0x80000000, 5) / -1, 0x80000000, -5)  # int32 overflow not wrapped by operators (documented)
        self.near(Vector2i(5, 6) % -1, 0, 0)

    def test_division_by_zero_errors(self):
        self.err(lambda: Vector2i(1, 2) / 0, text="Division by zero error in operator '/'.")
        self.err(lambda: Vector2i(1, 2) / Vector2i(1, 0), text="Division by zero error")
        self.err(lambda: Vector2i(1, 2) / 0.0, text="Division by zero error")
        self.err(lambda: Vector2i(1, 2) % 0, text="Modulo by zero error")

    def test_constructors_truncate_and_wrap(self):
        self.near(Vector2i(Vector2(1.9, -1.9)), 1, -1)  # float -> int truncates
        self.assertEqual(Vector2i(2 ** 31, 0).x, -2 ** 31)  # int32 member
        self.assertEqual(Vector2i(1.9, 2.1).x, 1)
        self.assertEqual(Vector2i.MAX.x, 2 ** 31 - 1)
        self.assertEqual(Vector2i.MIN.y, -2 ** 31)
        self.near(Vector2(Vector2i(3, 4)), 3, 4)

    def test_methods(self):
        self.assertEqual(Vector2i(3, 4).length(), 5.0)
        self.assertEqual(Vector2i(3, 4).length_squared(), 25)
        self.assertEqual(Vector2i(1, 1).distance_squared_to(Vector2i(4, 5)), 25)
        self.assertEqual(Vector2i(1, 1).distance_to(Vector2i(4, 5)), 5.0)
        self.near(Vector2i(-3, 4).abs(), 3, 4)
        self.near(Vector2i(-3, 0).sign(), -1, 0)
        self.near(Vector2i(7, -7).snappedi(5), 5, -5)  # floor(7/5+.5)*5, floor(-7/5+.5)*5
        self.near(Vector2i(7, 8).snapped(Vector2i(5, 0)), 5, 8)
        self.near(Vector2i(-5, 5).clampi(-1, 1), -1, 1)
        self.near(Vector2i(9, 1).mini(4), 4, 1)
        self.near(Vector2i(9, 1).maxi(4), 9, 4)
        self.near(Vector2i(2, 9).clamp(Vector2i(3, 0), Vector2i(5, 5)), 3, 5)
        self.assertEqual(Vector2i(1, 2).aspect(), 0.5)
        self.assertEqual(Vector2i(4, 4).max_axis_index(), 0)

    def test_hash_eq_iteration(self):
        self.assertEqual({Vector2i(1, 2): 1}[Vector2i(1, 2)], 1)
        self.assertEqual(list(Vector2i(2, 5)), [2, 3, 4])
        self.assertEqual(list(Vector2i(5, 2)), [])

    def test_index_assignment(self):
        v = Vector2i(1, 2)
        self.near(v._with("y", 9), 1, 9)
        self.near(v._with("y", 9.7), 1, 9)  # float assigned to an int member is truncated
        self.err(v._with, "y", "a")


class TestVector3(Base):
    def test_docs_arithmetic(self):
        self.near(Vector3(10, 20, 30) * Vector3(3, 4, 5), 30, 80, 150)
        self.near(Vector3(10, 20, 30) / Vector3(2, 5, 3), 5, 4, 10)

    def test_cross_dot(self):
        x, y, z = Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)
        self.near(x.cross(y), 0, 0, 1)  # right handed
        self.near(y.cross(z), 1, 0, 0)
        self.near(z.cross(x), 0, 1, 0)
        self.assertEqual(Vector3(1, 2, 3).dot(Vector3(4, 5, 6)), 32.0)
        self.near(Vector3(1, 2, 3).cross(Vector3(4, 5, 6)), -3, 6, -3)

    def test_rotation_conventions(self):
        # Basis::set_axis_angle (basis.cpp:841): +Y rotation by 90 degrees takes +X to -Z
        self.near(Vector3.RIGHT.rotated(Vector3.UP, PI / 2), 0, 0, -1)
        self.near(Vector3.UP.rotated(Vector3.RIGHT, PI / 2), 0, 0, 1)
        self.near(Vector3.RIGHT.rotated(Vector3.BACK, PI / 2), 0, 1, 0)
        self.err(lambda: Vector3.RIGHT.rotated(Vector3(0, 2, 0), 1.0), text="must be normalized")

    def test_angles(self):
        self.assertAlmostEqual(Vector3.RIGHT.angle_to(Vector3.UP), PI / 2)
        self.assertAlmostEqual(Vector3.RIGHT.signed_angle_to(Vector3.UP, Vector3.BACK), PI / 2)
        self.assertAlmostEqual(Vector3.RIGHT.signed_angle_to(Vector3.UP, Vector3.FORWARD), -PI / 2)
        self.near(Vector3.RIGHT.slerp(Vector3.UP, 0.5), math.sqrt(0.5), math.sqrt(0.5), 0)
        self.near(Vector3(1, 0, 0).slerp(Vector3(-1, 0, 0), 0.5), 0, 0, 0)  # colinear: falls back to lerp (vector3.h)

    def test_reflection_and_planes(self):
        n = Vector3.UP
        self.near(Vector3(1, -2, 3).slide(n), 1, 0, 3)
        self.near(Vector3(1, -2, 3).reflect(n), -1, -2, -3)
        self.near(Vector3(1, -2, 3).bounce(n), 1, 2, 3)

    def test_misc_methods(self):
        self.assertEqual(Vector3(1, 2, 2).length(), 3.0)
        self.near(Vector3(0, 3, 4).normalized(), 0, 0.6, 0.8)
        self.near(Vector3(1, 2, 3).posmod(2), 1, 0, 1)
        self.near(Vector3(1.4, -1.6, 0).round(), 1, -2, 0)
        self.assertEqual(Vector3(1, 5, 3).min_axis_index(), 0)
        self.assertEqual(Vector3(1, 5, 3).max_axis_index(), 1)
        self.assertEqual((Vector3(1, 1, 1).min_axis_index(), Vector3(1, 1, 1).max_axis_index()), (2, 0))  # tie rules of vector3.h
        self.near(Vector3(3, 4, 0).limit_length(2.5), 1.5, 2, 0)
        self.near(Vector3(0, 0, 0).move_toward(Vector3(0, 10, 0), 4), 0, 4, 0)
        self.near(Vector3(1, 2, 3).project(Vector3(1, 0, 0)), 1, 0, 0)
        self.near(Vector3(1, 2, 3).inverse(), 1, 0.5, 1 / 3)
        self.near(Vector3(1, 2, 3).snapped(Vector3(2, 2, 2)), 2, 2, 4)

    def test_octahedron_roundtrip(self):
        for v in (Vector3(0.3, 0.5, 0.8), Vector3(-0.3, 0.5, -0.8), Vector3(0, 0, 1), Vector3(0, -1, 0)):
            n = v.normalized()
            self.near(Vector3.octahedron_decode(n.octahedron_encode()), n.x, n.y, n.z, tol=1e-6)

    def test_outer_product_is_basis(self):
        b = Vector3(1, 2, 3).outer(Vector3(4, 5, 6))
        self.assertEqual(b._tuple(), (4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 12.0, 15.0, 18.0))  # rows[i] = v_i * w, vector3.cpp:122

    def test_iteration_is_range_with_step(self):
        self.assertEqual(list(Vector3(0, 10, 3)), [0.0, 3.0, 6.0, 9.0])
        self.assertEqual(list(Vector3(10, 0, -4)), [10.0, 6.0, 2.0])
        self.assertEqual(list(Vector3(0, 10, -1)), [])
        self.assertEqual(list(Vector3(0, 10, 0)), [])
        self.assertEqual(list(Vector3i(0, 10, 4)), [0, 4, 8])

    def test_constants(self):
        self.near(Vector3.FORWARD, 0, 0, -1)
        self.near(Vector3.BACK, 0, 0, 1)
        self.near(Vector3.MODEL_FRONT, 0, 0, 1)
        self.near(Vector3.MODEL_LEFT, 1, 0, 0)
        self.assertEqual((Vector3.AXIS_X, Vector3.AXIS_Y, Vector3.AXIS_Z), (0, 1, 2))

    def test_index(self):
        v = Vector3(1, 2, 3)
        self.assertEqual((v[0], v[1], v[2]), (1.0, 2.0, 3.0))
        self.err(lambda: v[3])
        self.near(v._with("z", 9), 1, 2, 9)
        self.near(v._setitem(0, -1), -1, 2, 3)


class TestVector3i4(Base):
    def test_vector3i(self):
        self.assertEqual(str(Vector3i(1, 2, 3) * 2), "(2, 4, 6)")
        self.near(Vector3i(7, -7, 8) / 2, 3, -3, 4)
        self.near(Vector3i(7, -7, 8) % 4, 3, -3, 0)
        self.assertEqual(Vector3i(1, 2, 2).length(), 3.0)
        self.assertEqual(Vector3i(1, 2, 3).length_squared(), 14)
        self.assertEqual(Vector3i(1, 5, 3).max_axis_index(), 1)
        self.near(Vector3i(Vector3(1.9, 2.9, -3.9)), 1, 2, -3)
        self.near(Vector3(Vector3i(1, 2, 3)), 1, 2, 3)

    def test_vector4(self):
        v = Vector4(1, 2, 3, 4)
        self.near(v + v, 2, 4, 6, 8)
        self.assertEqual(v.dot(v), 30.0)
        self.assertEqual(v.length(), math.sqrt(30))
        self.near(Vector4(0, 0, 0, 2).normalized(), 0, 0, 0, 1)
        self.near(Vector4.ZERO.normalized(), 0, 0, 0, 0)
        # vector4.cpp: min_axis_index uses <=, max_axis_index uses > (ties go to the later / earlier axis)
        self.assertEqual((Vector4(1, 1, 1, 1).min_axis_index(), Vector4(1, 1, 1, 1).max_axis_index()), (3, 0))
        self.assertEqual(Vector4(3, 1, 2, 5).max_axis_index(), 3)
        self.near(Vector4(1, 2, 3, 4).lerp(Vector4(3, 4, 5, 6), 0.5), 2, 3, 4, 5)
        self.near(Vector4(1.5, 2.5, -1.5, 0.4).round(), 2, 3, -2, 0)
        self.assertEqual(str(v), "(1.0, 2.0, 3.0, 4.0)")
        self.assertTrue(Vector4(1, 0, 0, 0).is_normalized())

    def test_vector4i(self):
        v = Vector4i(1, 2, 3, 4)
        self.near(v * 2, 2, 4, 6, 8)
        self.near(Vector4i(7, 7, -7, 7) / 2, 3, 3, -3, 3)
        self.assertEqual((Vector4i(1, 1, 1, 1).min_axis_index(), Vector4i(1, 1, 1, 1).max_axis_index()), (3, 0))
        self.assertEqual(v.length_squared(), 30)
        self.err(lambda: v / Vector4i(1, 1, 0, 1))
        self.assertEqual(str(v), "(1, 2, 3, 4)")


class TestRect2(Base):
    def test_has_point_end_exclusive(self):
        r = Rect2(0, 0, 2, 2)  # rect2.h has_point: x >= position.x + size.x is outside
        self.assertTrue(r.has_point(Vector2(0, 0)))
        self.assertTrue(r.has_point(Vector2(1.999, 1)))
        self.assertFalse(r.has_point(Vector2(2, 1)))
        self.assertFalse(r.has_point(Vector2(-0.1, 1)))

    def test_intersects(self):
        a = Rect2(0, 0, 2, 2)
        self.assertFalse(a.intersects(Rect2(2, 0, 2, 2)))
        self.assertTrue(a.intersects(Rect2(2, 0, 2, 2), True))
        self.assertTrue(a.intersects(Rect2(1, 1, 2, 2)))
        self.assertFalse(a.intersects(Rect2(3, 3, 1, 1), True))

    def test_intersection_merge(self):
        self.assertEqual(Rect2(0, 0, 4, 4).intersection(Rect2(2, 2, 4, 4)), Rect2(2, 2, 2, 2))
        self.assertEqual(Rect2(0, 0, 1, 1).intersection(Rect2(5, 5, 1, 1)), Rect2())
        self.assertEqual(Rect2(0, 0, 1, 1).merge(Rect2(3, 4, 1, 1)), Rect2(0, 0, 4, 5))

    def test_expand_grow_abs(self):
        self.assertEqual(Rect2(0, 0, 2, 2).expand(Vector2(5, -1)), Rect2(0, -1, 5, 3))
        self.assertEqual(Rect2(0, 0, 2, 2).expand(Vector2(1, 1)), Rect2(0, 0, 2, 2))
        self.assertEqual(Rect2(1, 1, 2, 2).grow(1), Rect2(0, 0, 4, 4))
        self.assertEqual(Rect2(1, 1, 2, 2).grow_individual(1, 2, 3, 4), Rect2(0, -1, 6, 8))
        self.assertEqual(Rect2(1, 1, 2, 2).grow_side(2, 5), Rect2(1, 1, 7, 2))  # SIDE_RIGHT = 2
        self.assertEqual(Rect2(1, 1, 2, 2).grow_side(1, 5), Rect2(1, -4, 2, 7))  # SIDE_TOP = 1
        self.assertEqual(Rect2(5, 5, -2, -3).abs(), Rect2(3, 2, 2, 3))

    def test_misc(self):
        r = Rect2(1, 2, 4, 6)
        self.assertEqual(r.get_area(), 24.0)
        self.near(r.get_center(), 3, 5)
        self.near(r.end, 5, 8)
        self.assertTrue(r.has_area())
        self.assertFalse(Rect2(0, 0, 0, 3).has_area())
        self.assertTrue(Rect2(0, 0, 10, 10).encloses(Rect2(1, 1, 2, 2)))
        self.assertFalse(Rect2(0, 0, 10, 10).encloses(Rect2(9, 9, 2, 2)))
        self.near(r.get_support(Vector2(1, -1)), 5, 2)
        self.assertTrue(r.is_equal_approx(Rect2(1, 2, 4.000001, 6)))
        self.assertTrue(r.is_finite())

    def test_members_and_with(self):
        r = Rect2(1, 2, 4, 6)
        self.assertEqual(r._with("end", Vector2(9, 9)), Rect2(1, 2, 8, 7))
        self.assertEqual(r._with("size", Vector2(1, 1)), Rect2(1, 2, 1, 1))
        self.assertEqual(r._with("position", Vector2(0, 0)).position, Vector2(0, 0))
        self.err(r._with, "position", 1)

    def test_constructors(self):
        self.assertEqual(Rect2(Vector2(1, 2), Vector2(3, 4)), Rect2(1, 2, 3, 4))
        self.assertEqual(Rect2(Rect2i(1, 2, 3, 4)), Rect2(1, 2, 3, 4))
        self.assertEqual(Rect2(), Rect2(0, 0, 0, 0))
        self.assertFalse(Rect2())
        self.err(Rect2, 1, 2, 3)

    def test_negative_size_error(self):
        # rect2.h MATH_CHECKS: ERR_PRINT("Rect2 size is negative, ...")
        self.err(lambda: Rect2(0, 0, -1, 1).has_point(Vector2(0, 0)), text="Rect2 size is negative")
        self.err(lambda: Rect2(0, 0, 1, 1).merge(Rect2(0, 0, -1, 1)), text="Rect2 size is negative")


class TestRect2i(Base):
    def test_basic(self):
        r = Rect2i(1, 2, 5, 5)
        self.assertEqual(r.get_center(), Vector2i(3, 4))  # position + size / 2 (integer division)
        self.assertEqual(r.get_area(), 25)
        self.assertEqual(r.end, Vector2i(6, 7))
        self.assertTrue(r.has_point(Vector2i(5, 6)))
        self.assertFalse(r.has_point(Vector2i(6, 6)))
        self.assertTrue(r.intersects(Rect2i(5, 6, 3, 3)))
        self.assertFalse(r.intersects(Rect2i(6, 2, 3, 3)))
        self.assertEqual(r.intersection(Rect2i(3, 3, 10, 10)), Rect2i(3, 3, 3, 4))
        self.assertEqual(r.merge(Rect2i(0, 0, 1, 1)), Rect2i(0, 0, 6, 7))
        self.assertEqual(r.grow(1), Rect2i(0, 1, 7, 7))
        self.assertEqual(Rect2i(5, 5, -2, -3).abs(), Rect2i(3, 2, 2, 3))
        self.assertEqual(r.expand(Vector2i(10, 0)), Rect2i(1, 0, 9, 7))
        self.assertEqual(Rect2i(Rect2(1.9, 2.9, 3.9, 4.9)), Rect2i(1, 2, 3, 4))
        self.assertEqual(str(r), "[P: (1, 2), S: (5, 5)]")


class TestAABB(Base):
    def test_basic(self):
        a = AABB(Vector3(0, 0, 0), Vector3(2, 4, 8))
        self.assertEqual(a.get_volume(), 64.0)
        self.assertTrue(a.has_volume())
        self.assertTrue(a.has_surface())
        self.assertFalse(AABB(Vector3(0, 0, 0), Vector3(0, 0, 3)).has_volume())
        self.assertTrue(AABB(Vector3(0, 0, 0), Vector3(0, 0, 3)).has_surface())
        self.near(a.get_center(), 1, 2, 4)
        self.near(a.end, 2, 4, 8)
        self.near(a.get_endpoint(0), 0, 0, 0)
        self.near(a.get_endpoint(1), 0, 0, 8)  # aabb.h endpoint order
        self.near(a.get_endpoint(7), 2, 4, 8)
        self.err(a.get_endpoint, 8)
        self.near(a.get_support(Vector3(1, -1, 1)), 2, 0, 8)

    def test_has_point_end_inclusive(self):
        a = AABB(Vector3(0, 0, 0), Vector3(1, 1, 1))
        self.assertTrue(a.has_point(Vector3(1, 1, 1)))  # aabb.h has_point uses > for the far side
        self.assertFalse(a.has_point(Vector3(1.001, 1, 1)))

    def test_intersects_and_intersection(self):
        a = AABB(Vector3(0, 0, 0), Vector3(2, 2, 2))
        self.assertFalse(a.intersects(AABB(Vector3(2, 0, 0), Vector3(1, 1, 1))))  # touching faces do not intersect
        self.assertTrue(a.intersects(AABB(Vector3(1, 1, 1), Vector3(1, 1, 1))))
        r = a.intersection(AABB(Vector3(1, 1, 1), Vector3(5, 5, 5)))
        self.assertEqual(r, AABB(Vector3(1, 1, 1), Vector3(1, 1, 1)))
        self.assertEqual(a.intersection(AABB(Vector3(9, 9, 9), Vector3(1, 1, 1))), AABB())
        self.assertEqual(a.merge(AABB(Vector3(-1, 0, 0), Vector3(1, 5, 1))), AABB(Vector3(-1, 0, 0), Vector3(3, 5, 2)))
        self.assertTrue(a.encloses(AABB(Vector3(0, 0, 0), Vector3(2, 2, 2))))
        self.assertFalse(a.encloses(AABB(Vector3(1, 1, 1), Vector3(2, 2, 2))))

    def test_rays_segments_planes(self):
        a = AABB(Vector3(0, 0, 0), Vector3(1, 2, 3))
        self.near(a.intersects_ray(Vector3(0.5, 0.5, -5), Vector3(0, 0, 1)), 0.5, 0.5, 0)
        self.near(a.intersects_ray(Vector3(0.5, 0.5, 1), Vector3(0, 0, 1)), 0.5, 0.5, 1)  # inside: returns the origin
        self.assertIsNone(a.intersects_ray(Vector3(5, 5, 5), Vector3(1, 0, 0)))
        self.assertIsNone(a.intersects_ray(Vector3(0.5, 0.5, 10), Vector3(0, 0, 1)))  # box behind the ray
        self.near(a.intersects_segment(Vector3(0.5, 0.5, -5), Vector3(0.5, 0.5, 5)), 0.5, 0.5, 0)
        self.assertIsNone(a.intersects_segment(Vector3(0.5, 0.5, -5), Vector3(0.5, 0.5, -1)))
        self.assertTrue(a.intersects_plane(Plane(Vector3(0, 1, 0), 1.0)))
        self.assertFalse(a.intersects_plane(Plane(Vector3(0, 1, 0), 5.0)))

    def test_axes(self):
        a = AABB(Vector3(0, 0, 0), Vector3(2, 4, 8))
        self.near(a.get_longest_axis(), 0, 0, 1)
        self.assertEqual((a.get_longest_axis_index(), a.get_longest_axis_size()), (2, 8.0))
        self.near(a.get_shortest_axis(), 1, 0, 0)
        self.assertEqual((a.get_shortest_axis_index(), a.get_shortest_axis_size()), (0, 2.0))

    def test_negative_size_error(self):
        self.err(lambda: AABB(Vector3(0, 0, 0), Vector3(-1, 1, 1)).has_point(Vector3(0, 0, 0)), text="AABB size is negative")

    def test_grow_expand_members(self):
        a = AABB(Vector3(4, 4, 4), Vector3(8, 8, 8))
        self.assertEqual(a.grow(4), AABB(Vector3(0, 0, 0), Vector3(16, 16, 16)))
        self.assertEqual(a._with("end", Vector3(5, 5, 5)), AABB(Vector3(4, 4, 4), Vector3(1, 1, 1)))
        self.assertEqual(AABB(Vector3(5, 0, 5), Vector3(-20, -10, -5)).abs(), AABB(Vector3(-15, -10, 0), Vector3(20, 10, 5)))


class TestPlane(Base):
    def test_distance_and_normalize(self):
        p = Plane(Vector3(0, 1, 0), 2.0)
        self.assertEqual(p.distance_to(Vector3(1, 5, 1)), 3.0)
        self.assertTrue(p.is_point_over(Vector3(0, 3, 0)))
        self.assertFalse(p.is_point_over(Vector3(0, 1, 0)))
        self.assertTrue(p.has_point(Vector3(7, 2, 7)))
        self.assertFalse(p.has_point(Vector3(7, 2.01, 7)))
        self.near(p.get_center(), 0, 2, 0)
        self.near(p.project(Vector3(3, 7, 4)), 3, 2, 4)
        q = Plane(Vector3(0, 2, 0), 4.0).normalized()
        self.near(q.normal, 0, 1, 0)
        self.assertEqual(q.d, 2.0)
        self.assertEqual(Plane(Vector3(0, 0, 0), 5.0).normalized(), Plane())  # zero-length normal -> zero plane

    def test_constructors(self):
        self.assertEqual(Plane(0, 1, 0, 2), Plane(Vector3(0, 1, 0), 2.0))
        self.assertEqual(Plane(Vector3(0, 1, 0)), Plane(Vector3(0, 1, 0), 0.0))
        self.assertEqual(Plane(Vector3(0, 1, 0), Vector3(5, 3, 5)), Plane(Vector3(0, 1, 0), 3.0))  # normal, point -> d = n.p
        # three points, clockwise (plane.h): normal = (p1 - p3) x (p1 - p2) = (0, 1, 0)
        self.assertEqual(Plane(Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 0, 1)), Plane(Vector3(0, 1, 0), 0.0))
        self.assertEqual(Plane.PLANE_XZ, Plane(0, 1, 0, 0))
        self.err(Plane, 1)

    def test_intersections(self):
        self.near(Plane.PLANE_XY.intersect_3(Plane.PLANE_YZ, Plane.PLANE_XZ), 0, 0, 0)
        self.assertIsNone(Plane.PLANE_XY.intersect_3(Plane.PLANE_XY, Plane.PLANE_XZ))
        p = Plane(Vector3(0, 1, 0), 0.0)
        self.near(p.intersects_ray(Vector3(0, 5, 0), Vector3(0, -1, 0)), 0, 0, 0)
        self.assertIsNone(p.intersects_ray(Vector3(0, 5, 0), Vector3(0, 1, 0)))  # pointing away
        self.assertIsNone(p.intersects_ray(Vector3(0, 5, 0), Vector3(1, 0, 0)))  # parallel
        self.near(p.intersects_segment(Vector3(0, 2, 0), Vector3(0, -2, 0)), 0, 0, 0)
        self.assertIsNone(p.intersects_segment(Vector3(0, 2, 0), Vector3(0, 1, 0)))

    def test_members(self):
        p = Plane(Vector3(0, 1, 0), 2.0)
        self.assertEqual((p.x, p.y, p.z, p.d), (0.0, 1.0, 0.0, 2.0))
        self.assertEqual(p._with("z", 5.0).normal, Vector3(0, 1, 5))
        self.assertEqual(p._with("d", 9).d, 9.0)
        self.assertEqual(-p, Plane(Vector3(0, -1, 0), -2.0))


class TestNumpyOracle(Base):
    """Random vectors against numpy (Rodrigues rotation, norms, products)."""

    def test_rotated_matches_rodrigues(self):
        import numpy as np
        rng = np.random.RandomState(77)
        for _ in range(50):
            axis = rng.randn(3)
            axis /= np.linalg.norm(axis)
            ang = float(rng.uniform(-6, 6))
            v = rng.randn(3)
            K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
            R = np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)
            self.near(Vector3(*v).rotated(Vector3(*axis), ang), *(R @ v), tol=1e-9)

    def test_products_and_norms(self):
        import numpy as np
        rng = np.random.RandomState(5)
        for _ in range(50):
            a, b = rng.randn(3), rng.randn(3)
            va, vb = Vector3(*a), Vector3(*b)
            self.near(va.cross(vb), *np.cross(a, b), tol=1e-12)
            self.assertAlmostEqual(va.dot(vb), float(a @ b), places=12)
            self.assertAlmostEqual(va.length(), float(np.linalg.norm(a)), places=12)
            self.near(va.normalized(), *(a / np.linalg.norm(a)), tol=1e-12)
            self.assertAlmostEqual(va.angle_to(vb), math.acos(float(a @ b) / np.linalg.norm(a) / np.linalg.norm(b)), places=9)
            self.near(va.project(vb), *((a @ b) / (b @ b) * b), tol=1e-9)
            a2, b2 = a[:2], b[:2]
            self.assertAlmostEqual(Vector2(*a2).cross(Vector2(*b2)), float(a2[0] * b2[1] - a2[1] * b2[0]), places=12)

    def test_python_protocols(self):
        import copy
        v = Vector2(1, 2)
        self.assertEqual(copy.deepcopy(v), v)
        self.assertEqual(copy.copy(Rect2(1, 2, 3, 4)), Rect2(1, 2, 3, 4))
        self.assertEqual(sorted([Vector2(2, 1), Vector2(1, 5), Vector2(1, 2)]), [Vector2(1, 2), Vector2(1, 5), Vector2(2, 1)])
        self.assertEqual(abs(Vector2(-1, 2)), Vector2(1, 2))
        self.assertEqual(abs(Vector3i(-1, 2, -3)), Vector3i(1, 2, 3))
        self.assertIs(type(Vector3(1, 2, 3).x), float)
        self.assertIs(type(Vector3(1, 2.5, 3).z), float)  # mixed int / float arguments convert
        self.assertEqual(Vector2(True, False), Vector2(1.0, 0.0))  # bool converts like in the engine's Variant conversion


class TestFloat32Mode(unittest.TestCase):
    """config.float32 rounds components to 32 bit like the engine's real_t (run in a fresh interpreter)."""

    def test_float32(self):
        code = (
            "import sys; sys.path.insert(0, %r)\n"
            "from gdrt import config; config.float32 = True\n"
            "from gdrt.vec import Vector2, Vector3, Rect2\n"
            "from gdrt.xform import Basis\n"
            "v = Vector2(0.1, 0.2)\n"
            "print(repr(v.x))\n"
            "print(repr((v + Vector2(0.2, 0.1)).x))\n"
            "print(repr(Vector3(1, 0, 0).rotated(Vector3(0, 1, 0), 0.3).x))\n"
            "print(repr(Rect2(0.1, 0.1, 0.3, 0.3).get_center().x))\n"
            "print(repr((Basis() * Vector3(0.1, 0.2, 0.3)).y))\n" % os.path.join(HERE, "..")
        )
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.split()
        import struct
        f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]  # noqa: E731
        self.assertEqual(float(out[0]), f32(0.1))
        for t in out:
            self.assertEqual(float(t), f32(float(t)), t)  # every printed component is exactly a float32 value
        self.assertAlmostEqual(float(out[2]), math.cos(0.3), delta=1e-6)


if __name__ == "__main__":
    unittest.main()

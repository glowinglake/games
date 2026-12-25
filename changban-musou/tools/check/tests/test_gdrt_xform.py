"""Tests of gdrt.xform (Quaternion, Basis, Transform2D, Transform3D, Projection).

Independent oracle: numpy (rotation matrices from axis-angle / Euler written here, matrix products, inverses), plus the Godot 4.8
class reference examples and hand derivations. Conventions checked: Basis rows/columns, right handed rotation, Euler orders.
Run: python3 -m unittest discover -s tools/check/tests -p 'test_gdrt_xform.py'
"""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

import gdrt_docexamples as docs  # noqa: E402
import gdrt_xmlwalk as xw  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.vec import AABB, Plane, Rect2, Vector2, Vector3, Vector4  # noqa: E402
from gdrt.xform import Basis, Projection, Quaternion, Transform2D, Transform3D  # noqa: E402

PI = math.pi
XFORM_TYPES = ("Quaternion", "Basis", "Transform2D", "Transform3D", "Projection")
DOC_ERRORS = set()


# ---- numpy oracle -------------------------------------------------------------------------------------------------
def rot_axis_angle(axis, angle):
    """Rodrigues' rotation matrix (right handed), independent of gdrt."""
    a = np.asarray(axis, dtype=float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * (K @ K)


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


EULER = {0: lambda x, y, z: Rx(x) @ Ry(y) @ Rz(z), 1: lambda x, y, z: Rx(x) @ Rz(z) @ Ry(y),
         2: lambda x, y, z: Ry(y) @ Rx(x) @ Rz(z), 3: lambda x, y, z: Ry(y) @ Rz(z) @ Rx(x),
         4: lambda x, y, z: Rz(z) @ Rx(x) @ Ry(y), 5: lambda x, y, z: Rz(z) @ Ry(y) @ Rx(x)}


def np_basis(b):
    return np.array(b._tuple()).reshape(3, 3)  # rows[i][j]


def np_t3(t):
    m = np.eye(4)
    m[:3, :3] = np_basis(t.basis)
    m[:3, 3] = [t.origin.x, t.origin.y, t.origin.z]
    return m


def np_t2(t):
    m = np.eye(3)
    m[:2, 0] = [t.x.x, t.x.y]
    m[:2, 1] = [t.y.x, t.y.y]
    m[:2, 2] = [t.origin.x, t.origin.y]
    return m


def from_np_basis(m):
    return Basis(Vector3(*m[:, 0]), Vector3(*m[:, 1]), Vector3(*m[:, 2]))


def from_np_t3(m):
    return Transform3D(from_np_basis(m[:3, :3]), Vector3(*m[:3, 3]))


def np_proj(p):
    return np.array(p._m()).reshape(4, 4).T  # columns[c][r] -> M[r][c]


class Base(unittest.TestCase):
    def near(self, v, *expected, tol=1e-6):
        got = xw.flat(v) if not isinstance(v, (list, tuple)) else list(v)
        self.assertEqual(len(got), len(expected), f"{v} vs {expected}")
        for g, e in zip(got, expected):
            self.assertAlmostEqual(g, e, delta=tol, msg=f"{v} vs {expected}")

    def mat(self, got, exp, tol=1e-6):
        self.assertTrue(np.allclose(got, exp, atol=tol), f"\n{got}\nvs\n{exp}")

    def err(self, fn, *args, text=None):
        with self.assertRaises(GDError) as cm:
            fn(*args)
        if text:
            self.assertIn(text, str(cm.exception))


rng = np.random.RandomState(20261223)


def rand_rot():
    axis = rng.randn(3)
    return Vector3(*(axis / np.linalg.norm(axis))), float(rng.uniform(-3, 3))


class TestXmlCompleteness(unittest.TestCase):
    def test_walk(self):
        bad, total = [], 0
        for t in XFORM_TYPES:
            for kind, desc, err in xw.walk(t):
                total += 1
                if err:
                    bad.append(f"{t} {kind} {desc}: {err}")
        self.assertGreater(total, 200)
        self.assertEqual(bad, [])


class TestDocExamples(unittest.TestCase):
    def test_documented_outputs(self):
        checked, mism, skipped = docs.run(XFORM_TYPES)
        self.assertGreaterEqual(checked, 4)
        self.assertEqual([m for m in mism if (m[0], m[1]) not in DOC_ERRORS], [])


class TestBasis(Base):
    def test_layout_and_text(self):
        # basis.h: Basis(x_axis, y_axis, z_axis) are COLUMNS; basis.x is column 0; [i] returns the column
        b = Basis(Vector3(1, 2, 3), Vector3(4, 5, 6), Vector3(7, 8, 9))
        self.assertEqual(b.x, Vector3(1, 2, 3))
        self.assertEqual(b[1], Vector3(4, 5, 6))
        self.assertEqual(b.z, Vector3(7, 8, 9))
        self.assertEqual(b._tuple(), (1.0, 4.0, 7.0, 2.0, 5.0, 8.0, 3.0, 6.0, 9.0))  # rows[0] = (1, 4, 7)
        self.assertEqual(str(Basis()), "[X: (1.0, 0.0, 0.0), Y: (0.0, 1.0, 0.0), Z: (0.0, 0.0, 1.0)]")
        self.assertEqual(b.transposed()._tuple(), (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0))
        self.err(lambda: b[3])
        self.assertEqual(b._with("y", Vector3(0, 0, 0)).y, Vector3(0, 0, 0))
        self.assertEqual(b._setitem(2, Vector3(1, 1, 1)).z, Vector3(1, 1, 1))
        self.assertEqual(b.x, Vector3(1, 2, 3))  # immutable

    def test_axis_angle_matches_numpy(self):
        for _ in range(20):
            axis, ang = rand_rot()
            self.mat(np_basis(Basis(axis, ang)), rot_axis_angle([axis.x, axis.y, axis.z], ang))

    def test_multiplication_and_vectors(self):
        for _ in range(20):
            a1, t1 = rand_rot()
            a2, t2 = rand_rot()
            b1, b2 = Basis(a1, t1), Basis(a2, t2)
            self.mat(np_basis(b1 * b2), np_basis(b1) @ np_basis(b2))
            v = Vector3(*rng.randn(3))
            self.near(b1 * v, *(np_basis(b1) @ [v.x, v.y, v.z]))
            self.near(v * b1, *(np_basis(b1).T @ [v.x, v.y, v.z]))  # Vector3 * Basis = xform_inv

    def test_scalar_ops(self):
        b = Basis(Vector3(1, 2, 3), Vector3(4, 5, 6), Vector3(7, 8, 9))
        self.mat(np_basis(b * 2), np_basis(b) * 2)
        self.mat(np_basis(b / 4), np_basis(b) / 4)

    def test_inverse_determinant_transpose(self):
        for _ in range(10):
            m = rng.randn(3, 3)
            b = from_np_basis(m)
            self.assertAlmostEqual(b.determinant(), np.linalg.det(m), places=9)
            self.mat(np_basis(b.inverse()), np.linalg.inv(m), 1e-8)
            self.mat(np_basis(b.transposed()), m.T)
        self.err(Basis(Vector3(1, 0, 0), Vector3(1, 0, 0), Vector3(0, 0, 1)).inverse, text="det == 0")

    def test_euler_orders(self):
        for order in range(6):
            for _ in range(10):
                e = rng.uniform(-1.2, 1.2, 3)
                b = Basis.from_euler(Vector3(*e), order)
                self.mat(np_basis(b), EULER[order](*e))
                self.near(b.get_euler(order), *e, tol=1e-6)

    def test_euler_default_is_yxz(self):
        e = Vector3(0.3, -0.6, 0.9)
        self.mat(np_basis(Basis.from_euler(e)), EULER[2](0.3, -0.6, 0.9))
        self.near(Basis.from_euler(e).get_euler(), 0.3, -0.6, 0.9)
        # docs: Basis.from_euler(Vector3(TAU / 4, 0, 0)).z == (0, -1, 0)
        self.near(Basis.from_euler(Vector3(PI / 2, 0, 0)).z, 0, -1, 0)

    def test_euler_gimbal_lock_branches(self):
        # get_euler YXZ with m12 == -1 / +1 (basis.cpp): pitch +-90 degrees still reproduces the matrix
        for x in (PI / 2, -PI / 2):
            b = Basis.from_euler(Vector3(x, 0.4, 0.0), 2)
            e = b.get_euler(2)
            self.mat(np_basis(Basis.from_euler(e, 2)), np_basis(b), 1e-6)

    def test_scale_and_decomposition(self):
        s = Vector3(2, 3, 4)
        b = Basis(Vector3.UP, 0.5).scaled_local(s)  # R * S
        self.near(b.get_scale(), 2, 3, 4)
        self.mat(np_basis(b.get_rotation_quaternion() and Basis(b.get_rotation_quaternion())), rot_axis_angle([0, 1, 0], 0.5))
        self.mat(np_basis(Basis.from_scale(s)), np.diag([2, 3, 4]))
        # scaled(): S.M (rows scaled), scaled_local(): M.S (columns scaled) (basis.cpp scale / scale_local)
        m = np.arange(1.0, 10.0).reshape(3, 3)
        bm = from_np_basis(m)
        self.mat(np_basis(bm.scaled(s)), np.diag([2, 3, 4]) @ m)
        self.mat(np_basis(bm.scaled_local(s)), m @ np.diag([2, 3, 4]))
        # negative determinant -> scale has the sign (basis.cpp get_scale)
        self.near(Basis.FLIP_X.get_scale(), -1, -1, -1)

    def test_rotated(self):
        m = rot_axis_angle([0, 1, 0], 0.3)
        b = Basis(Vector3.UP, 0.3)
        r = rot_axis_angle([1, 0, 0], 0.7)
        self.mat(np_basis(b.rotated(Vector3.RIGHT, 0.7)), r @ m)  # rotated(): left multiplication
        self.mat(np_basis(b.rotated_local(Vector3.RIGHT, 0.7)), m @ r)

    def test_orthonormalize_and_predicates(self):
        m = np.array([[1.0, 0.3, 0.0], [0.0, 2.0, 0.1], [0.0, 0.0, 3.0]])
        b = from_np_basis(m).orthonormalized()
        self.mat(np_basis(b) @ np_basis(b).T, np.eye(3), 1e-9)
        self.assertTrue(b.is_orthonormal())
        self.assertTrue(Basis(Vector3.UP, 1.0).is_conformal())
        self.assertFalse(Basis(Vector3(1, 0, 0), Vector3(1, 1, 0), Vector3(0, 0, 1)).is_conformal())
        self.assertTrue(Basis().is_equal_approx(Basis(Vector3.UP, 1e-7)))
        self.assertTrue(Basis().is_finite())
        self.assertAlmostEqual(Basis().tdotx(Vector3(1, 2, 3)), 1.0)
        self.assertAlmostEqual(Basis(Vector3.UP, PI / 2).tdotz(Vector3(1, 0, 0)), 1.0)  # column 2 . v

    def test_looking_at(self):
        # basis.cpp looking_at: default -Z (the model "front" in Godot cameras) points at the target
        for target in (Vector3(1, 2, 3), Vector3(0, 0, -5), Vector3(-2, 0.1, 4)):
            b = Basis.looking_at(target)
            self.near(b.z, *(-np.array([target.x, target.y, target.z]) / np.linalg.norm([target.x, target.y, target.z])))
            self.assertAlmostEqual(b.determinant(), 1.0, places=9)
            self.assertAlmostEqual(b.x.dot(Vector3.UP), 0.0, places=9)  # x axis horizontal for up = +Y
            bm = Basis.looking_at(target, Vector3.UP, True)
            self.near(bm.z, *(np.array([target.x, target.y, target.z]) / np.linalg.norm([target.x, target.y, target.z])))
        self.err(Basis.looking_at, Vector3(0, 0, 0), text="target vector can't be zero")
        self.err(Basis.looking_at, Vector3(1, 0, 0), Vector3(0, 0, 0), text="up vector can't be zero")
        # colinear up -> engine warns and picks a perpendicular axis instead of failing
        b = Basis.looking_at(Vector3(0, 1, 0), Vector3(0, 1, 0))
        self.assertAlmostEqual(b.determinant(), 1.0, places=6)

    def test_slerp_coaxial(self):
        a = Basis(Vector3.UP, 0.2)
        b = Basis(Vector3.UP, 1.0)
        self.mat(np_basis(a.slerp(b, 0.5)), rot_axis_angle([0, 1, 0], 0.6), 1e-6)
        self.mat(np_basis(a.slerp(b, 0.0)), np_basis(a), 1e-6)

    def test_quaternion_roundtrip_and_checks(self):
        axis, ang = rand_rot()
        b = Basis(axis, ang)
        q = Quaternion(b)
        self.mat(np_basis(Basis(q)), np_basis(b), 1e-6)
        scaled = b.scaled_local(Vector3(2, 2, 2))
        self.err(Quaternion, scaled, text="must be normalized in order to be casted to a Quaternion")
        self.mat(np_basis(Basis(scaled.get_rotation_quaternion())), np_basis(b), 1e-6)

    def test_axis_angle_extraction(self):
        axis, ang = Basis(Vector3(0, 0.6, 0.8), 1.2).get_axis_angle()
        self.near(axis, 0, 0.6, 0.8)
        self.assertAlmostEqual(ang, 1.2)
        axis, ang = Basis().get_axis_angle()
        self.near(axis, 0, 1, 0)
        self.assertEqual(ang, 0.0)

    def test_constants_and_errors(self):
        self.near(Basis.FLIP_Y.y, 0, -1, 0)
        self.assertEqual(Basis.IDENTITY, Basis())
        self.err(Basis, Vector3(1, 0, 0), 5, 6)
        self.err(lambda: Basis(Vector3(2, 0, 0), 1.0), text="must be normalized")
        self.err(lambda: Basis() + Basis(), text="Invalid operands")


class TestQuaternion(Base):
    def test_str_and_constructors(self):
        self.assertEqual(str(Quaternion()), "(0, 0, 0, 1)")  # quaternion.cpp:276 num_real(..., false)
        self.assertEqual(str(Quaternion(0.5, 0.5, 0.5, 0.5)), "(0.5, 0.5, 0.5, 0.5)")
        self.near(Quaternion(), 0, 0, 0, 1)
        self.near(Quaternion(Quaternion(1, 2, 3, 4)), 1, 2, 3, 4)
        q = Quaternion(Vector3(0, 1, 0), PI)  # (axis*sin(a/2), cos(a/2))
        self.near(q, 0, 1, 0, 0)
        self.near(Quaternion(Vector3(0, 0, 0)._with("x", 1.0), 0.0), 0, 0, 0, 1)
        self.err(Quaternion, Vector3(0, 2, 0), 1.0, text="must be normalized")
        self.near(Quaternion(Vector3.UP, Vector3.RIGHT) * Vector3.UP, 1, 0, 0)  # shortest arc
        self.near(Quaternion(Vector3.UP, Vector3.UP), 0, 0, 0, 1)
        self.err(Quaternion, Vector3.ZERO, Vector3.UP, text="must not be zero")

    def test_against_rotation_matrices(self):
        for _ in range(20):
            a1, t1 = rand_rot()
            a2, t2 = rand_rot()
            q1, q2 = Quaternion(a1, t1), Quaternion(a2, t2)
            r1, r2 = rot_axis_angle([a1.x, a1.y, a1.z], t1), rot_axis_angle([a2.x, a2.y, a2.z], t2)
            self.mat(np_basis(Basis(q1 * q2)), r1 @ r2)  # Hamilton product composes like matrices
            v = Vector3(*rng.randn(3))
            self.near(q1 * v, *(r1 @ [v.x, v.y, v.z]))
            self.near(v * q1, *(r1.T @ [v.x, v.y, v.z]))
            self.near(q1.inverse() * (q1 * v), v.x, v.y, v.z)
            self.assertAlmostEqual(q1.length(), 1.0, places=9)

    def test_xform_requires_unit_quaternion(self):
        self.err(lambda: Quaternion(1, 1, 1, 1) * Vector3.UP, text="must be normalized")
        self.err(Quaternion(2, 0, 0, 0).inverse, text="must be normalized")

    def test_arith_and_methods(self):
        q = Quaternion(1, 2, 3, 4)
        self.near(q + q, 2, 4, 6, 8)
        self.near(q - q, 0, 0, 0, 0)
        self.near(q * 2, 2, 4, 6, 8)
        self.near(2 * q, 2, 4, 6, 8)
        self.near(q / 2, 0.5, 1, 1.5, 2)
        self.near(-q, -1, -2, -3, -4)
        self.assertEqual(q.dot(q), 30.0)
        self.assertEqual(q.length_squared(), 30.0)
        self.near(q.normalized(), *(np.array([1, 2, 3, 4]) / math.sqrt(30)))
        self.assertEqual((q[0], q[3]), (1.0, 4.0))
        self.err(lambda: q[4])

    def test_slerp(self):
        a = Quaternion(Vector3.UP, 0.2)
        b = Quaternion(Vector3.UP, 1.0)
        self.near(a.slerp(b, 0.5), *xw.flat(Quaternion(Vector3.UP, 0.6)))
        self.near(a.slerp(b, 0.0), *xw.flat(a))
        self.near(a.slerp(b, 1.0), *xw.flat(b))
        self.near(a.slerpni(b, 0.5), *xw.flat(Quaternion(Vector3.UP, 0.6)))
        # shortest path: -q is the same rotation
        self.near(a.slerp(-b, 0.5), *xw.flat(Quaternion(Vector3.UP, 0.6)))
        self.err(Quaternion(1, 1, 1, 1).slerp, b, 0.5, text="must be normalized")
        self.assertAlmostEqual(a.angle_to(b), 0.8, places=6)

    def test_euler(self):
        for _ in range(10):
            e = rng.uniform(-1.2, 1.2, 3)
            q = Quaternion.from_euler(Vector3(*e))
            self.mat(np_basis(Basis(q)), EULER[2](*e))  # YXZ convention
            self.near(q.get_euler(), *e, tol=1e-6)
            self.near(q.get_euler(0), *xw.flat(Basis(q).get_euler(0)), tol=1e-9)

    def test_axis_angle_log_exp(self):
        q = Quaternion(Vector3(0, 0.6, 0.8), 1.5)
        self.near(q.get_axis(), 0, 0.6, 0.8)
        self.assertAlmostEqual(q.get_angle(), 1.5)
        self.near(q.log().exp(), *xw.flat(q))
        self.near(Quaternion().log(), 0, 0, 0, 0)
        self.near(Quaternion(0, 0, 0, 0).exp(), 0, 0, 0, 1)

    def test_spherical_cubic(self):
        a, b = Quaternion(Vector3.UP, 0.0), Quaternion(Vector3.UP, 1.0)
        pre, post = Quaternion(Vector3.UP, -1.0), Quaternion(Vector3.UP, 2.0)
        r = a.spherical_cubic_interpolate(b, pre, post, 0.5)
        self.assertAlmostEqual(r.get_angle(), 0.5, places=6)  # equally spaced coaxial control points: linear in angle
        r2 = a.spherical_cubic_interpolate_in_time(b, pre, post, 0.5, 1.0, -1.0, 2.0)
        self.assertAlmostEqual(r2.get_angle(), 0.5, places=6)

    def test_predicates_and_with(self):
        q = Quaternion(0, 0, 0, 1)
        self.assertTrue(q.is_normalized())
        self.assertFalse(Quaternion(1, 1, 1, 1).is_normalized())
        self.assertTrue(q.is_equal_approx(Quaternion(0, 0, 1e-7, 1)))
        self.assertTrue(q.is_finite())
        self.near(q._with("y", 0.5), 0, 0.5, 0, 1)
        self.near(q._setitem(0, 2), 2, 0, 0, 1)
        self.assertFalse(Quaternion.IDENTITY)  # Variant zero is the identity


class TestTransform3D(Base):
    def test_text_and_members(self):
        t = Transform3D(Basis(), Vector3(1, 2, 3))
        self.assertEqual(str(t), "[X: (1.0, 0.0, 0.0), Y: (0.0, 1.0, 0.0), Z: (0.0, 0.0, 1.0), O: (1.0, 2.0, 3.0)]")
        self.assertEqual(t.origin, Vector3(1, 2, 3))
        self.assertEqual(t._with("origin", Vector3(0, 0, 0)).origin, Vector3(0, 0, 0))
        self.assertEqual(Transform3D(Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1), Vector3(1, 2, 3)), t)
        self.assertEqual(Transform3D.IDENTITY, Transform3D())
        self.near(Transform3D.FLIP_Z.basis.z, 0, 0, -1)
        self.err(Transform3D, 1, 2)

    def test_against_numpy(self):
        for _ in range(15):
            a1, t1 = rand_rot()
            a2, t2 = rand_rot()
            o1, o2 = rng.randn(3), rng.randn(3)
            T1 = Transform3D(Basis(a1, t1).scaled_local(Vector3(*rng.uniform(0.5, 2, 3))), Vector3(*o1))
            T2 = Transform3D(Basis(a2, t2), Vector3(*o2))
            self.mat(np_t3(T1 * T2), np_t3(T1) @ np_t3(T2))
            v = rng.randn(3)
            self.near(T1 * Vector3(*v), *(np_t3(T1) @ [*v, 1])[:3])
            self.near(Vector3(*v) * T1, *(np_basis(T1.basis).T @ (v - o1)))  # v * T = xform_inv: transpose of the basis, not the inverse
            self.mat(np_t3(T1.affine_inverse()), np.linalg.inv(np_t3(T1)), 1e-8)
            self.near(T1.affine_inverse() * (T1 * Vector3(*v)), *v, tol=1e-7)
            T3 = Transform3D(Basis(a1, t1), Vector3(*o1))  # rigid
            self.mat(np_t3(T3.inverse()), np.linalg.inv(np_t3(T3)), 1e-8)

    def test_rotate_scale_translate_semantics(self):
        a, ang = Vector3(0, 0.6, 0.8), 0.9
        T = Transform3D(Basis(Vector3.UP, 0.4), Vector3(1, 2, 3))
        M = np_t3(T)
        R = np.eye(4)
        R[:3, :3] = rot_axis_angle([0, 0.6, 0.8], ang)
        self.mat(np_t3(T.rotated(a, ang)), R @ M)  # transform.cpp rotated: left multiplication (rotates the origin too)
        self.mat(np_t3(T.rotated_local(a, ang)), M @ R)
        S = np.diag([2.0, 3.0, 4.0, 1.0])
        self.mat(np_t3(T.scaled(Vector3(2, 3, 4))), S @ M)
        self.mat(np_t3(T.scaled_local(Vector3(2, 3, 4))), M @ S)
        Tr = np.eye(4)
        Tr[:3, 3] = [5, 6, 7]
        self.mat(np_t3(T.translated(Vector3(5, 6, 7))), Tr @ M)
        self.mat(np_t3(T.translated_local(Vector3(5, 6, 7))), M @ Tr)

    def test_looking_at(self):
        T = Transform3D(Basis(), Vector3(1, 2, 3))
        r = T.looking_at(Vector3(1, 2, -7))
        self.near(r.basis.z, 0, 0, 1)  # looks along -Z towards the target which lies at -Z
        self.assertEqual(r.origin, Vector3(1, 2, 3))
        self.err(T.looking_at, Vector3(1, 2, 3), text="origin and target can't be equal")

    def test_interpolate_with(self):
        a = Transform3D(Basis(Vector3.UP, 0.0), Vector3(0, 0, 0))
        b = Transform3D(Basis(Vector3.UP, 1.0), Vector3(2, 4, 6))
        m = a.interpolate_with(b, 0.5)
        self.mat(np_basis(m.basis), rot_axis_angle([0, 1, 0], 0.5), 1e-6)
        self.near(m.origin, 1, 2, 3)
        s = Transform3D(Basis().scaled_local(Vector3(2, 2, 2)), Vector3(0, 0, 0))
        self.near(a.interpolate_with(s, 0.5).basis.get_scale(), 1.5, 1.5, 1.5)

    def test_aabb_plane_transform(self):
        T = Transform3D(Basis(Vector3.UP, PI / 2), Vector3(10, 0, 0))
        r = T * AABB(Vector3(0, 0, 0), Vector3(1, 2, 3))
        # rotating the box 90 deg around +Y maps (x, z) -> (z, -x): x in [-0,..]; bounds (position, size)
        self.near(r.position, 10, 0, -1)
        self.near(r.size, 3, 2, 1)
        p = T * Plane(Vector3(0, 1, 0), 2.0)
        self.near(p.normal, 0, 1, 0)
        self.assertAlmostEqual(p.d, 2.0)
        q = T * Plane(Vector3(1, 0, 0), 0.0)  # plane x = 0 rotated: normal (1,0,0) -> (0,0,-1), moved by origin
        self.near(q.normal, 0, 0, -1)
        self.assertAlmostEqual(q.d, 0.0, places=9)
        inv = T.affine_inverse()
        self.near(AABB(Vector3(0, 0, 0), Vector3(1, 1, 1)) * T, *xw.flat(T.xform_inv(AABB(Vector3(0, 0, 0), Vector3(1, 1, 1)))))
        self.near(inv * (T * Vector3(1, 2, 3)), 1, 2, 3)

    def test_scalar_ops_and_errors(self):
        T = Transform3D(Basis(), Vector3(1, 2, 3))
        self.near((T * 2).origin, 2, 4, 6)
        self.near((T / 2).origin, 0.5, 1, 1.5)
        self.assertTrue(T.is_equal_approx(Transform3D(Basis(), Vector3(1, 2, 3.0000001))))
        self.assertTrue(T.is_finite())
        self.err(lambda: T * "a")
        self.assertEqual(T.orthonormalized().basis, Basis())

    def test_from_projection(self):
        T = Transform3D(Basis(Vector3.UP, 0.3), Vector3(1, 2, 3))
        P = Projection(T)
        self.mat(np_proj(P), np_t3(T))
        self.assertEqual(Transform3D(P), T)


class TestTransform2D(Base):
    def test_text_members_ctors(self):
        self.assertEqual(str(Transform2D()), "[X: (1.0, 0.0), Y: (0.0, 1.0), O: (0.0, 0.0)]")
        t = Transform2D(PI / 2, Vector2(5, 6))
        self.near(t.x, 0, 1)  # (cos, sin)
        self.near(t.y, -1, 0)
        self.near(t.origin, 5, 6)
        # transform_2d.cpp: Transform2D(rot, scale, skew, pos)
        s = Transform2D(0.5, Vector2(2, 3), 0.0, Vector2(1, 1))
        self.near(s.x, 2 * math.cos(0.5), 2 * math.sin(0.5))
        self.near(s.y, -3 * math.sin(0.5), 3 * math.cos(0.5))
        self.assertEqual(Transform2D(Vector2(1, 0), Vector2(0, 1), Vector2(5, 5)).origin, Vector2(5, 5))
        self.assertEqual(Transform2D.FLIP_Y.y, Vector2(0, -1))
        self.assertEqual(t[2], Vector2(5, 6))
        self.err(lambda: t[3])
        self.assertEqual(t._with("origin", Vector2(0, 0)).origin, Vector2(0, 0))

    def test_against_numpy(self):
        for _ in range(15):
            T1 = Transform2D(float(rng.uniform(-3, 3)), Vector2(*rng.randn(2)))
            T1 = Transform2D(T1.x * float(rng.uniform(0.5, 2)), T1.y * float(rng.uniform(0.5, 2)), T1.origin)
            T2 = Transform2D(float(rng.uniform(-3, 3)), Vector2(*rng.randn(2)))
            self.mat(np_t2(T1 * T2), np_t2(T1) @ np_t2(T2))
            v = rng.randn(2)
            self.near(T1 * Vector2(*v), *(np_t2(T1) @ [*v, 1])[:2])
            self.near(Vector2(*v) * T1, *(np_t2(T1)[:2, :2].T @ (v - np_t2(T1)[:2, 2])))  # xform_inv uses the transposed basis
            self.mat(np_t2(T1.affine_inverse()), np.linalg.inv(np_t2(T1)), 1e-8)
            self.near(T1.basis_xform(Vector2(*v)), *(np_t2(T1)[:2, :2] @ v))
            self.near(T1.basis_xform_inv(Vector2(*v)), *(np_t2(T1)[:2, :2].T @ v))
            self.assertAlmostEqual(T1.determinant(), np.linalg.det(np_t2(T1)[:2, :2]), places=9)

    def test_rotation_scale_skew(self):
        t = Transform2D(0.7, Vector2(2, 3), 0.2, Vector2(1, 1))
        self.assertAlmostEqual(t.get_rotation(), 0.7)
        self.near(t.get_scale(), 2, 3)
        self.assertAlmostEqual(t.get_skew(), 0.2, places=6)
        self.near(Transform2D.FLIP_X.get_scale(), 1, -1)  # det < 0: the sign goes on y (transform_2d.cpp get_scale)
        self.near(Transform2D.FLIP_Y.get_scale(), 1, -1)

    def test_rotated_scaled_translated(self):
        t = Transform2D(0.4, Vector2(1, 2))
        M = np_t2(t)
        R = np.eye(3)
        R[:2, :2] = [[math.cos(0.9), -math.sin(0.9)], [math.sin(0.9), math.cos(0.9)]]
        self.mat(np_t2(t.rotated(0.9)), R @ M)
        self.mat(np_t2(t.rotated_local(0.9)), M @ R)
        S = np.diag([2.0, 3.0, 1.0])
        self.mat(np_t2(t.scaled(Vector2(2, 3))), S @ M)
        self.mat(np_t2(t.scaled_local(Vector2(2, 3))), M @ S)
        Tr = np.eye(3)
        Tr[:2, 2] = [5, 6]
        self.mat(np_t2(t.translated(Vector2(5, 6))), Tr @ M)
        self.mat(np_t2(t.translated_local(Vector2(5, 6))), M @ Tr)

    def test_inverse_and_predicates(self):
        t = Transform2D(0.4, Vector2(1, 2))
        self.mat(np_t2(t.inverse()), np.linalg.inv(np_t2(t)), 1e-9)
        self.assertTrue(t.is_conformal())
        self.assertTrue(Transform2D(Vector2(1, 0), Vector2(0, 2), Vector2(0, 0)).is_conformal() is False)
        self.assertTrue(t.is_equal_approx(Transform2D(0.4, Vector2(1, 2.0000001))))
        self.assertTrue(t.is_finite())
        self.err(Transform2D(Vector2(0, 0), Vector2(0, 0), Vector2(0, 0)).affine_inverse)
        o = Transform2D(Vector2(2, 0), Vector2(1, 3), Vector2(0, 0)).orthonormalized()
        self.near(o.x, 1, 0)
        self.near(o.y, 0, 1)

    def test_interpolate_and_looking_at(self):
        a = Transform2D(0.0, Vector2(0, 0))
        b = Transform2D(1.0, Vector2(2, 4))
        m = a.interpolate_with(b, 0.5)
        self.assertAlmostEqual(m.get_rotation(), 0.5, places=9)
        self.near(m.origin, 1, 2)
        t = Transform2D(0.0, Vector2(1, 1)).looking_at(Vector2(1, 5))
        self.assertAlmostEqual(t.get_rotation(), PI / 2, places=6)  # +X now points at +Y
        self.near(t.origin, 1, 1)

    def test_rect2(self):
        t = Transform2D(PI / 2, Vector2(10, 0))
        r = t * Rect2(0, 0, 2, 4)
        self.near(r.position, 6, 0, tol=1e-6)
        self.near(r.size, 4, 2, tol=1e-6)
        self.near(Rect2(0, 0, 2, 4) * t, *xw.flat(t.xform_inv(Rect2(0, 0, 2, 4))))

    def test_ops_errors(self):
        t = Transform2D()
        self.near((t * 2).origin, 0, 0)
        self.near((Transform2D(Vector2(1, 0), Vector2(0, 1), Vector2(2, 4)) / 2).origin, 1, 2)
        self.err(lambda: t * "a")


class TestProjection(Base):
    def test_perspective_matches_formula(self):
        # projection.cpp set_perspective: cot(fovy/2)/aspect, cot, -(f+n)/(f-n), -1, -2fn/(f-n)
        p = Projection.create_perspective(90.0, 2.0, 0.1, 100.0)
        M = np_proj(p)
        f = 1.0 / math.tan(math.radians(45))
        exp = np.array([[f / 2, 0, 0, 0], [0, f, 0, 0], [0, 0, -(100.1) / 99.9, -2 * 100 * 0.1 / 99.9], [0, 0, -1, 0]])
        self.mat(M, exp, 1e-9)
        # get_fov() uses columns[0][0]: it is the HORIZONTAL fov (projection.cpp get_fov): 2*atan(1/(cot/aspect))
        self.assertAlmostEqual(p.get_fov(), math.degrees(2 * math.atan2(1, f / 2)), places=6)
        self.assertAlmostEqual(Projection.create_perspective(90.0, 1.0, 0.1, 100.0).get_fov(), 90.0, places=6)
        self.assertAlmostEqual(p.get_z_near(), 0.1, places=6)
        self.assertAlmostEqual(p.get_z_far(), 100.0, places=4)
        self.assertAlmostEqual(p.get_aspect(), 2.0, places=9)
        self.assertFalse(p.is_orthogonal())
        self.assertAlmostEqual(Projection.get_fovy(90.0, 0.5), math.degrees(2 * math.atan(0.5)), places=9)

    def test_matrix_ops_against_numpy(self):
        p = Projection.create_perspective(60.0, 1.7, 0.2, 500.0)
        q = Projection(Transform3D(Basis(Vector3.UP, 0.3), Vector3(1, 2, 3)))
        self.mat(np_proj(p * q), np_proj(p) @ np_proj(q))
        self.mat(np_proj(p.inverse()), np.linalg.inv(np_proj(p)), 1e-6)
        self.assertAlmostEqual(p.determinant(), np.linalg.det(np_proj(p)), places=6)
        v = Vector4(1, 2, 3, 1)
        self.near(p * v, *(np_proj(p) @ [1, 2, 3, 1]))
        self.near(v * p, *(np_proj(p).T @ [1, 2, 3, 1]))
        self.assertEqual(p[0], p.x)
        self.near(p._setitem(3, Vector4(1, 2, 3, 4)).w, 1, 2, 3, 4)
        self.err(lambda: p[4])

    def test_orthogonal_frustum_planes(self):
        o = Projection.create_orthogonal(-2, 2, -1, 1, 0.5, 10)
        M = np_proj(o)
        self.mat(M, np.array([[0.5, 0, 0, 0], [0, 1, 0, 0], [0, 0, -2 / 9.5, -10.5 / 9.5], [0, 0, 0, 1]]), 1e-9)
        self.assertTrue(o.is_orthogonal())
        self.near(o.get_viewport_half_extents(), 2, 1)
        fr = Projection.create_frustum(-1, 1, -1, 1, 1, 100)
        self.assertAlmostEqual(fr.get_fov(), 90.0, places=6)
        self.err(Projection.create_frustum, 1, -1, -1, 1, 1, 100)
        pl = Projection.create_perspective(90.0, 1.0, 1.0, 10.0).get_projection_plane(Projection.PLANE_NEAR)
        self.near(pl.normal, 0, 0, 1)  # camera looks along -Z, near plane faces the camera
        self.assertAlmostEqual(pl.d, -1.0, places=6)

    def test_misc(self):
        p = Projection.create_perspective(60.0, 1.0, 0.1, 100.0)
        a = p.perspective_znear_adjusted(1.0)
        self.assertAlmostEqual(a.get_z_near(), 1.0, places=5)
        self.assertAlmostEqual(a.get_z_far(), 100.0, places=3)
        self.near(p.flipped_y().y, *(-np.array(xw.flat(p.y))))
        self.assertAlmostEqual(p.jitter_offseted(Vector2(0.5, 0.25)).w.x, 0.5)
        self.assertEqual(Projection.IDENTITY, Projection())
        self.assertEqual(Projection.ZERO.x, Vector4(0, 0, 0, 0))
        self.assertEqual(str(Projection()), "[X: (1.0, 0.0, 0.0, 0.0), Y: (0.0, 1.0, 0.0, 0.0), Z: (0.0, 0.0, 1.0, 0.0), W: (0.0, 0.0, 0.0, 1.0)]")
        self.assertEqual(Projection.create_depth_correction(True).y, Vector4(0, -1, 0, 0))
        self.assertAlmostEqual(p.get_lod_multiplier(), 2 / p.x.x)
        self.err(Projection.ZERO.inverse)
        fit = Projection.create_fit_aabb(AABB(Vector3(0, 0, 0), Vector3(2, 4, 8)))
        self.near(fit * Vector4(2, 4, 8, 1), 1, 1, 1, 1)


if __name__ == "__main__":
    unittest.main()

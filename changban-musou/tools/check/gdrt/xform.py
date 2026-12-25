"""gdrt.xform: Quaternion, Basis, Transform2D, Transform3D, Projection (immutable value types).

Contract: gdrt/CONVENTIONS.md. Spec: Godot 4.8-stable XML + core/math/{quaternion,basis,transform_2d,transform_3d,projection}.cpp.
Basis keeps its 9 numbers row-major (`rows[i][j]` of the C++ source) in slots `xx xy xz yx yy yz zx zy zz`;
`basis.x`, `.y`, `.z` and `basis[i]` are the *columns* (the axes), exactly as in GDScript.
Errors that the engine prints in MATH_CHECKS builds (debug editor) raise GDError.
"""
from __future__ import annotations

import math as _m

from .errors import GDError
from . import vec as _v
from .vec import (
    Vector2, Vector3, Vector4, Rect2, AABB, Plane, VALUE_CLASSES, _NA, _new, _bad_op, _tn, _toflt, _sqrt, _atan2,
    _sin, _cos, fdiv, fsqrt, facos, fasin, is_equal_approx, is_finite, UNIT_EPSILON, CMP_EPSILON, rtos_fix, num_real,
    TAU, PI, INF, NAN, lerpf, cubic_interpolate, cubic_interpolate_in_time, _chkv,
)

_fmod = _v._fmod
EULER_XYZ, EULER_XZY, EULER_YXZ, EULER_YZX, EULER_ZXY, EULER_ZYX = range(6)


def _angle_difference(a, b):
    d = _fmod(b - a, TAU)
    return _fmod(2.0 * d, TAU) - d


def _lerp_angle(a, b, w):
    return a + _angle_difference(a, b) * w


def _vec(x, y, z):
    r = _new(Vector3)
    r.x = x
    r.y = y
    r.z = z
    return r


def _vec2(x, y):
    r = _new(Vector2)
    r.x = x
    r.y = y
    return r


def _is_int(t):
    return t is int


# =====================================================================================================================
# Quaternion
# =====================================================================================================================
class Quaternion:
    __slots__ = ("x", "y", "z", "w")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is float and type(b) is float and type(c) is float and type(d) is float:
            self.x = a
            self.y = b
            self.z = c
            self.w = d
            return
        if a is _NA:
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
            self.w = 1.0
            return
        if d is not _NA:
            self.x = _toflt(a)
            self.y = _toflt(b)
            self.z = _toflt(c)
            self.w = _toflt(d)
            return
        if b is _NA:
            if ta is Quaternion:
                self.x = a.x
                self.y = a.y
                self.z = a.z
                self.w = a.w
                return
            if ta is Basis:
                q = a.get_quaternion()
                self.x = q.x
                self.y = q.y
                self.z = q.z
                self.w = q.w
                return
        elif c is _NA and ta is Vector3:
            tb = type(b)
            if tb is Vector3:
                q = _arc(a, b)
            elif tb is float or tb is int:
                q = _axis_angle_q(a, float(b))
            else:
                q = None
            if q is not None:
                self.x = q[0]
                self.y = q[1]
                self.z = q[2]
                self.w = q[3]
                return
        raise GDError("Invalid call. Nonexistent constructor 'Quaternion(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    # -- value semantics
    def _with(self, name, v):
        v = _toflt(v)
        if name == "x":
            return Quaternion(v, self.y, self.z, self.w)
        if name == "y":
            return Quaternion(self.x, v, self.z, self.w)
        if name == "z":
            return Quaternion(self.x, self.y, v, self.w)
        if name == "w":
            return Quaternion(self.x, self.y, self.z, v)
        raise GDError(f"Invalid set index '{name}' (on base: 'Quaternion') with value of type 'float'")

    def _setitem(self, i, v):
        if i in (0, 1, 2, 3):
            return self._with("xyzw"[i], v)
        raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")

    def __getitem__(self, i):
        if i == 0:
            return self.x
        if i == 1:
            return self.y
        if i == 2:
            return self.z
        if i == 3:
            return self.w
        raise GDError(f"Out of bounds get index '{i}' (on base: '{self!r}')")

    def __eq__(self, o):
        return type(o) is Quaternion and self.x == o.x and self.y == o.y and self.z == o.z and self.w == o.w

    def __ne__(self, o):
        return not (type(o) is Quaternion and self.x == o.x and self.y == o.y and self.z == o.z and self.w == o.w)

    def __hash__(self):
        return hash((self.x, self.y, self.z, self.w))

    def __bool__(self):
        return not (self.x == 0.0 and self.y == 0.0 and self.z == 0.0 and self.w == 1.0)

    def __str__(self):
        return "(" + ", ".join(num_real(c, False) for c in (self.x, self.y, self.z, self.w)) + ")"

    def __repr__(self):
        return f"Quaternion({self.x!r}, {self.y!r}, {self.z!r}, {self.w!r})"

    def var_str(self):
        return "Quaternion(" + ", ".join(rtos_fix(c) for c in (self.x, self.y, self.z, self.w)) + ")"

    # -- operators
    def __add__(self, o):
        if type(o) is Quaternion:
            return Quaternion(self.x + o.x, self.y + o.y, self.z + o.z, self.w + o.w)
        _bad_op("+", self, o)

    def __sub__(self, o):
        if type(o) is Quaternion:
            return Quaternion(self.x - o.x, self.y - o.y, self.z - o.z, self.w - o.w)
        _bad_op("-", self, o)

    def __neg__(self):
        return Quaternion(-self.x, -self.y, -self.z, -self.w)

    def __pos__(self):
        return self

    def __mul__(self, o):
        t = type(o)
        if t is Quaternion:
            x = self.x
            y = self.y
            z = self.z
            w = self.w
            r = _new(Quaternion)
            r.x = w * o.x + x * o.w + y * o.z - z * o.y
            r.y = w * o.y + y * o.w + z * o.x - x * o.z
            r.z = w * o.z + z * o.w + x * o.y - y * o.x
            r.w = w * o.w - x * o.x - y * o.y - z * o.z
            return r
        if t is float or t is int:
            return Quaternion(self.x * o, self.y * o, self.z * o, self.w * o)
        if t is Vector3:
            return self.xform(o)
        _bad_op("*", self, o)

    def __rmul__(self, o):
        t = type(o)
        if t is float or t is int:
            return Quaternion(self.x * o, self.y * o, self.z * o, self.w * o)
        _bad_op("*", o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is float or t is int:
            s = fdiv(1.0, o)
            return Quaternion(self.x * s, self.y * s, self.z * s, self.w * s)
        _bad_op("/", self, o)

    def __radd__(self, o):
        _bad_op("+", o, self)

    def __rsub__(self, o):
        _bad_op("-", o, self)

    def __rtruediv__(self, o):
        _bad_op("/", o, self)

    # -- methods
    def length_squared(self):
        return self.x * self.x + self.y * self.y + self.z * self.z + self.w * self.w

    def length(self):
        return _sqrt(self.x * self.x + self.y * self.y + self.z * self.z + self.w * self.w)

    def dot(self, q):
        return self.x * q.x + self.y * q.y + self.z * q.z + self.w * q.w

    def is_normalized(self):
        l = self.length_squared()
        return l == 1.0 or abs(l - 1.0) < UNIT_EPSILON

    def _need_norm(self, what="quaternion"):
        if not self.is_normalized():
            raise GDError(f"The {what} {self} must be normalized.")

    def normalized(self):
        l = self.length()
        s = fdiv(1.0, l)
        return Quaternion(self.x * s, self.y * s, self.z * s, self.w * s)

    def inverse(self):
        self._need_norm()
        return Quaternion(-self.x, -self.y, -self.z, self.w)

    def is_equal_approx(self, q):
        return (is_equal_approx(self.x, q.x) and is_equal_approx(self.y, q.y) and is_equal_approx(self.z, q.z)
                and is_equal_approx(self.w, q.w))

    def is_finite(self):
        return is_finite(self.x) and is_finite(self.y) and is_finite(self.z) and is_finite(self.w)

    def angle_to(self, to):
        d = self.dot(to)
        return facos(d * d * 2.0 - 1.0)

    def get_euler(self, order=2):
        self._need_norm()
        return Basis(self).get_euler(order)

    @staticmethod
    def from_euler(e):
        h1 = e.y * 0.5
        h2 = e.x * 0.5
        h3 = e.z * 0.5
        c1 = _cos(h1)
        s1 = _sin(h1)
        c2 = _cos(h2)
        s2 = _sin(h2)
        c3 = _cos(h3)
        s3 = _sin(h3)
        return Quaternion(s1 * c2 * s3 + c1 * s2 * c3,
                          s1 * c2 * c3 - c1 * s2 * s3,
                          -s1 * s2 * c3 + c1 * c2 * s3,
                          s1 * s2 * s3 + c1 * c2 * c3)

    def get_axis(self):
        w = self.w
        if abs(w) > 1.0 - CMP_EPSILON:
            return _vec(self.x, self.y, self.z)
        r = fdiv(1.0, fsqrt(1.0 - w * w))
        return _vec(self.x * r, self.y * r, self.z * r)

    def get_angle(self):
        return 2.0 * facos(self.w)

    def log(self):
        if abs(self.w) > 1.0 - CMP_EPSILON:
            return Quaternion(self.x * 2.0, self.y * 2.0, self.z * 2.0, 0.0)
        v = self.get_axis() * self.get_angle()
        return Quaternion(v.x, v.y, v.z, 0.0)

    def exp(self):
        v = _vec(self.x, self.y, self.z)
        theta = v.length()
        v = v.normalized()
        if theta < CMP_EPSILON or not v.is_normalized():
            return Quaternion(0.0, 0.0, 0.0, 1.0)
        return Quaternion(v, theta)

    def slerp(self, to, w):
        self._need_norm("start quaternion")
        to._need_norm("end quaternion")
        cosom = self.dot(to)
        if cosom < 0.0:
            cosom = -cosom
            to1 = -to
        else:
            to1 = to
        if (1.0 - cosom) > CMP_EPSILON:
            omega = facos(cosom)
            sinom = _sin(omega)
            s0 = fdiv(_sin((1.0 - w) * omega), sinom)
            s1 = fdiv(_sin(w * omega), sinom)
        else:
            s0 = 1.0 - w
            s1 = w
        return Quaternion(s0 * self.x + s1 * to1.x, s0 * self.y + s1 * to1.y, s0 * self.z + s1 * to1.z,
                          s0 * self.w + s1 * to1.w)

    def slerpni(self, to, w):
        self._need_norm("start quaternion")
        to._need_norm("end quaternion")
        dot = self.dot(to)
        if abs(dot) > 0.9999:
            return self
        theta = facos(dot)
        sin_t = fdiv(1.0, _sin(theta))
        nf = _sin(w * theta) * sin_t
        inf_ = _sin((1.0 - w) * theta) * sin_t
        return Quaternion(inf_ * self.x + nf * to.x, inf_ * self.y + nf * to.y, inf_ * self.z + nf * to.z,
                          inf_ * self.w + nf * to.w)

    def _sci_prepare(self, b, pre_a, post_b):
        f = Basis(self).get_rotation_quaternion()
        pre = Basis(pre_a).get_rotation_quaternion()
        to = Basis(b).get_rotation_quaternion()
        post = Basis(post_b).get_rotation_quaternion()
        if _signbit(f.dot(pre)):
            pre = -pre
        flip2 = _signbit(f.dot(to))
        if flip2:
            to = -to
        flip3 = (to.dot(post) <= 0) if flip2 else _signbit(to.dot(post))
        if flip3:
            post = -post
        return f, pre, to, post

    def spherical_cubic_interpolate(self, b, pre_a, post_b, w):
        self._need_norm("start quaternion")
        b._need_norm("end quaternion")
        f, pre, to, post = self._sci_prepare(b, pre_a, post_b)
        blend = f.slerp(to, w).normalized()
        inv = blend.inverse()
        lf = (inv * f).log()
        lt = (inv * to).log()
        lp = (inv * pre).log()
        lq = (inv * post).log()
        ln = Quaternion(cubic_interpolate(lf.x, lt.x, lp.x, lq.x, w), cubic_interpolate(lf.y, lt.y, lp.y, lq.y, w),
                        cubic_interpolate(lf.z, lt.z, lp.z, lq.z, w), 0.0)
        return blend * ln.exp()

    def spherical_cubic_interpolate_in_time(self, b, pre_a, post_b, w, b_t, pre_a_t, post_b_t):
        self._need_norm("start quaternion")
        b._need_norm("end quaternion")
        f, pre, to, post = self._sci_prepare(b, pre_a, post_b)
        blend = f.slerp(to, w).normalized()
        inv = blend.inverse()
        lf = (inv * f).log()
        lt = (inv * to).log()
        lp = (inv * pre).log()
        lq = (inv * post).log()
        a = (b_t, pre_a_t, post_b_t)
        ln = Quaternion(cubic_interpolate_in_time(lf.x, lt.x, lp.x, lq.x, w, *a),
                        cubic_interpolate_in_time(lf.y, lt.y, lp.y, lq.y, w, *a),
                        cubic_interpolate_in_time(lf.z, lt.z, lp.z, lq.z, w, *a), 0.0)
        return blend * ln.exp()

    def xform(self, v):
        ux = self.x
        uy = self.y
        uz = self.z
        w = self.w
        l = ux * ux + uy * uy + uz * uz + w * w
        if not (l == 1.0 or abs(l - 1.0) < UNIT_EPSILON):
            raise GDError(f"The quaternion {self} must be normalized.")
        vx = v.x
        vy = v.y
        vz = v.z
        uvx = uy * vz - uz * vy
        uvy = uz * vx - ux * vz
        uvz = ux * vy - uy * vx
        r = _new(Vector3)
        r.x = vx + (uvx * w + (uy * uvz - uz * uvy)) * 2.0
        r.y = vy + (uvy * w + (uz * uvx - ux * uvz)) * 2.0
        r.z = vz + (uvz * w + (ux * uvy - uy * uvx)) * 2.0
        return r

    def xform_inv(self, v):
        return self.inverse().xform(v)


def _signbit(x):
    return _m.copysign(1.0, x) < 0


def _axis_angle_q(axis, angle):
    if not axis.is_normalized():
        raise GDError(f"The axis Vector3 {axis} must be normalized.")
    d = axis.length()
    if d == 0:
        return (0.0, 0.0, 0.0, 0.0)
    s = _sin(angle * 0.5) / d
    return (axis.x * s, axis.y * s, axis.z * s, _cos(angle * 0.5))


def _arc(v0, v1):
    """Quaternion(Vector3 arc_from, Vector3 arc_to): shortest arc."""
    if v0.is_zero_approx() or v1.is_zero_approx():
        raise GDError("The vectors must not be zero.")
    n0 = v0.normalized()
    n1 = v1.normalized()
    d = n0.dot(n1)
    if abs(d) > 0.99999975:  # ALMOST_ONE for float32 builds
        if d >= 0:
            return (0.0, 0.0, 0.0, 1.0)
        a = n0.get_any_perpendicular()
        q = Quaternion(a.x, a.y, a.z, 0.0)
    else:
        c = n0.cross(n1)
        s = _sqrt((1.0 + d) * 2.0)
        rs = 1.0 / s
        q = Quaternion(c.x * rs, c.y * rs, c.z * rs, s * 0.5)
    q = q.normalized()
    return (q.x, q.y, q.z, q.w)


def _get_any_perpendicular(self):
    if self.is_zero_approx():
        raise GDError("The Vector3 must not be zero.")
    ref = Vector3.RIGHT if (abs(self.x) <= abs(self.y) and abs(self.x) <= abs(self.z)) else Vector3.UP
    return self.cross(ref).normalized()


Vector3.get_any_perpendicular = _get_any_perpendicular
Quaternion.IDENTITY = Quaternion(0.0, 0.0, 0.0, 1.0)


# =====================================================================================================================
# Basis
# =====================================================================================================================
class Basis:
    __slots__ = ("xx", "xy", "xz", "yx", "yy", "yz", "zx", "zy", "zz")

    def __init__(self, a=_NA, b=_NA, c=_NA):
        ta = type(a)
        if a is _NA:
            self.xx = 1.0
            self.xy = 0.0
            self.xz = 0.0
            self.yx = 0.0
            self.yy = 1.0
            self.yz = 0.0
            self.zx = 0.0
            self.zy = 0.0
            self.zz = 1.0
            return
        if b is _NA:
            if ta is Basis:
                self.xx = a.xx
                self.xy = a.xy
                self.xz = a.xz
                self.yx = a.yx
                self.yy = a.yy
                self.yz = a.yz
                self.zx = a.zx
                self.zy = a.zy
                self.zz = a.zz
                return
            if ta is Quaternion:
                d = a.length_squared()
                s = fdiv(2.0, d)
                xs = a.x * s
                ys = a.y * s
                zs = a.z * s
                wx = a.w * xs
                wy = a.w * ys
                wz = a.w * zs
                xx = a.x * xs
                xy = a.x * ys
                xz = a.x * zs
                yy = a.y * ys
                yz = a.y * zs
                zz = a.z * zs
                self.xx = 1.0 - (yy + zz)
                self.xy = xy - wz
                self.xz = xz + wy
                self.yx = xy + wz
                self.yy = 1.0 - (xx + zz)
                self.yz = yz - wx
                self.zx = xz - wy
                self.zy = yz + wx
                self.zz = 1.0 - (xx + yy)
                return
        elif c is _NA:
            tb = type(b)
            if ta is Vector3 and (tb is float or tb is int):
                _set_axis_angle(self, a, float(b))
                return
        elif ta is Vector3 and type(b) is Vector3 and type(c) is Vector3:
            self.xx = a.x
            self.xy = b.x
            self.xz = c.x
            self.yx = a.y
            self.yy = b.y
            self.yz = c.y
            self.zx = a.z
            self.zy = b.z
            self.zz = c.z
            return
        raise GDError("Invalid call. Nonexistent constructor 'Basis(%s)'." % ", ".join(_tn(v) for v in (a, b, c) if v is not _NA))

    @staticmethod
    def _from_rows(xx, xy, xz, yx, yy, yz, zx, zy, zz):
        r = _new(Basis)
        r.xx = xx
        r.xy = xy
        r.xz = xz
        r.yx = yx
        r.yy = yy
        r.yz = yz
        r.zx = zx
        r.zy = zy
        r.zz = zz
        return r

    # -- columns (axes)
    @property
    def x(self):
        return _vec(self.xx, self.yx, self.zx)

    @property
    def y(self):
        return _vec(self.xy, self.yy, self.zy)

    @property
    def z(self):
        return _vec(self.xz, self.yz, self.zz)

    def get_column(self, i):
        if i == 0:
            return _vec(self.xx, self.yx, self.zx)
        if i == 1:
            return _vec(self.xy, self.yy, self.zy)
        if i == 2:
            return _vec(self.xz, self.yz, self.zz)
        raise GDError(f"Out of bounds get index '{i}' (on base: 'Basis')")

    __getitem__ = get_column

    def get_row(self, i):
        if i == 0:
            return _vec(self.xx, self.xy, self.xz)
        if i == 1:
            return _vec(self.yx, self.yy, self.yz)
        if i == 2:
            return _vec(self.zx, self.zy, self.zz)
        raise GDError(f"Out of bounds get row '{i}'")

    def _set_column(self, i, v):
        if type(v) is not Vector3:
            raise GDError(f"Invalid assignment of index '{i}' (on base: 'Basis') with value of type '{_tn(v)}'.")
        r = Basis._from_rows(self.xx, self.xy, self.xz, self.yx, self.yy, self.yz, self.zx, self.zy, self.zz)
        if i == 0:
            r.xx = v.x
            r.yx = v.y
            r.zx = v.z
        elif i == 1:
            r.xy = v.x
            r.yy = v.y
            r.zy = v.z
        elif i == 2:
            r.xz = v.x
            r.yz = v.y
            r.zz = v.z
        else:
            raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")
        return r

    def _setitem(self, i, v):
        return self._set_column(i, v)

    def _with(self, name, v):
        if name in ("x", "y", "z"):
            return self._set_column("xyz".index(name), v)
        raise GDError(f"Invalid set index '{name}' (on base: 'Basis') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return (type(o) is Basis and self.xx == o.xx and self.xy == o.xy and self.xz == o.xz and self.yx == o.yx
                and self.yy == o.yy and self.yz == o.yz and self.zx == o.zx and self.zy == o.zy and self.zz == o.zz)

    def __ne__(self, o):
        return not self.__eq__(o)

    def __hash__(self):
        return hash((self.xx, self.xy, self.xz, self.yx, self.yy, self.yz, self.zx, self.zy, self.zz))

    def __bool__(self):
        return not self.__eq__(Basis.IDENTITY)

    def __str__(self):
        return f"[X: {self.x}, Y: {self.y}, Z: {self.z}]"

    def __repr__(self):
        return f"Basis({self.x!r}, {self.y!r}, {self.z!r})"

    def var_str(self):
        return "Basis(" + ", ".join(rtos_fix(v) for v in (self.xx, self.xy, self.xz, self.yx, self.yy, self.yz, self.zx, self.zy, self.zz)) + ")"

    def _tuple(self):
        return (self.xx, self.xy, self.xz, self.yx, self.yy, self.yz, self.zx, self.zy, self.zz)

    # -- operators
    def __mul__(self, o):
        t = type(o)
        if t is Vector3:
            r = _new(Vector3)
            x = o.x
            y = o.y
            z = o.z
            r.x = self.xx * x + self.xy * y + self.xz * z
            r.y = self.yx * x + self.yy * y + self.yz * z
            r.z = self.zx * x + self.zy * y + self.zz * z
            return r
        if t is Basis:
            r = _new(Basis)
            # result[i][j] = sum_k self[i][k] * o[k][j]  (p_matrix.tdotx(rows[i]) ...)
            r.xx = o.xx * self.xx + o.yx * self.xy + o.zx * self.xz
            r.xy = o.xy * self.xx + o.yy * self.xy + o.zy * self.xz
            r.xz = o.xz * self.xx + o.yz * self.xy + o.zz * self.xz
            r.yx = o.xx * self.yx + o.yx * self.yy + o.zx * self.yz
            r.yy = o.xy * self.yx + o.yy * self.yy + o.zy * self.yz
            r.yz = o.xz * self.yx + o.yz * self.yy + o.zz * self.yz
            r.zx = o.xx * self.zx + o.yx * self.zy + o.zx * self.zz
            r.zy = o.xy * self.zx + o.yy * self.zy + o.zy * self.zz
            r.zz = o.xz * self.zx + o.yz * self.zy + o.zz * self.zz
            return r
        if t is float or t is int:
            return Basis._from_rows(*(v * o for v in self._tuple()))
        _bad_op("*", self, o)

    def __rmul__(self, o):
        _bad_op("*", o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is float or t is int:
            return Basis._from_rows(*(fdiv(v, o) for v in self._tuple()))
        _bad_op("/", self, o)

    def __add__(self, o):
        _bad_op("+", self, o)

    def __sub__(self, o):
        _bad_op("-", self, o)

    def xform(self, v):
        return self * v

    def xform_inv(self, v):
        x = v.x
        y = v.y
        z = v.z
        return _vec(self.xx * x + self.yx * y + self.zx * z, self.xy * x + self.yy * y + self.zy * z,
                    self.xz * x + self.yz * y + self.zz * z)

    # -- methods
    def determinant(self):
        return (self.xx * (self.yy * self.zz - self.zy * self.yz)
                - self.yx * (self.xy * self.zz - self.zy * self.xz)
                + self.zx * (self.xy * self.yz - self.yy * self.xz))

    def tdotx(self, v):
        return self.xx * v.x + self.yx * v.y + self.zx * v.z

    def tdoty(self, v):
        return self.xy * v.x + self.yy * v.y + self.zy * v.z

    def tdotz(self, v):
        return self.xz * v.x + self.yz * v.y + self.zz * v.z

    def transposed(self):
        return Basis._from_rows(self.xx, self.yx, self.zx, self.xy, self.yy, self.zy, self.xz, self.yz, self.zz)

    def inverse(self):
        yy_zz = self.yy * self.zz - self.yz * self.zy  # cofac(1,1,2,2)
        co0 = yy_zz
        co1 = self.yz * self.zx - self.yx * self.zz  # cofac(1,2,2,0)
        co2 = self.yx * self.zy - self.yy * self.zx  # cofac(1,0,2,1)
        det = self.xx * co0 + self.xy * co1 + self.xz * co2
        if det == 0:
            raise GDError('Condition "det == 0" is true.')
        s = 1.0 / det
        return Basis._from_rows(
            co0 * s, (self.xz * self.zy - self.xy * self.zz) * s, (self.xy * self.yz - self.xz * self.yy) * s,
            co1 * s, (self.xx * self.zz - self.xz * self.zx) * s, (self.xz * self.yx - self.xx * self.yz) * s,
            co2 * s, (self.xy * self.zx - self.xx * self.zy) * s, (self.xx * self.yy - self.xy * self.yx) * s)

    def orthonormalized(self):
        x = self.x.normalized()
        y = self.y
        y = (y - x * x.dot(y)).normalized()
        z = self.z
        z = (z - x * x.dot(z) - y * y.dot(z)).normalized()
        return Basis(x, y, z)

    def is_orthogonal(self):
        x = self.x
        y = self.y
        z = self.z
        return abs(x.dot(y)) < CMP_EPSILON and abs(x.dot(z)) < CMP_EPSILON and abs(y.dot(z)) < CMP_EPSILON

    def is_orthonormal(self):
        x = self.x
        y = self.y
        z = self.z
        return (is_equal_approx(x.length_squared(), 1.0) and is_equal_approx(y.length_squared(), 1.0)
                and is_equal_approx(z.length_squared(), 1.0) and abs(x.dot(y)) < CMP_EPSILON
                and abs(x.dot(z)) < CMP_EPSILON and abs(y.dot(z)) < CMP_EPSILON)

    def is_conformal(self):
        x = self.x
        y = self.y
        z = self.z
        xl = x.length_squared()
        return (is_equal_approx(xl, y.length_squared()) and is_equal_approx(xl, z.length_squared())
                and abs(x.dot(y)) < CMP_EPSILON and abs(x.dot(z)) < CMP_EPSILON and abs(y.dot(z)) < CMP_EPSILON)

    def is_diagonal(self):
        return all(abs(v) < CMP_EPSILON for v in (self.xy, self.xz, self.yx, self.yz, self.zx, self.zy))

    def is_rotation(self):
        d = self.determinant()
        return self.is_conformal() and (d == 1.0 or abs(d - 1.0) < UNIT_EPSILON)

    def is_equal_approx(self, o):
        return all(is_equal_approx(a, b) for a, b in zip(self._tuple(), o._tuple()))

    def is_finite(self):
        return all(is_finite(v) for v in self._tuple())

    @staticmethod
    def from_scale(s):
        return Basis._from_rows(s.x, 0.0, 0.0, 0.0, s.y, 0.0, 0.0, 0.0, s.z)

    def scaled(self, s):
        return Basis._from_rows(self.xx * s.x, self.xy * s.x, self.xz * s.x, self.yx * s.y, self.yy * s.y,
                                self.yz * s.y, self.zx * s.z, self.zy * s.z, self.zz * s.z)

    def scaled_local(self, s):
        return Basis._from_rows(self.xx * s.x, self.xy * s.y, self.xz * s.z, self.yx * s.x, self.yy * s.y,
                                self.yz * s.z, self.zx * s.x, self.zy * s.y, self.zz * s.z)

    def rotated(self, axis, angle):
        return Basis(axis, angle) * self

    def rotated_local(self, axis, angle):
        return self * Basis(axis, angle)

    def get_scale_abs(self):
        return _vec(_vec(self.xx, self.yx, self.zx).length(), _vec(self.xy, self.yy, self.zy).length(),
                    _vec(self.xz, self.yz, self.zz).length())

    def get_scale(self):
        det = self.determinant()
        sign = 1.0 if det > 0 else (-1.0 if det < 0 else 0.0)
        a = self.get_scale_abs()
        return _vec(sign * a.x, sign * a.y, sign * a.z)

    def get_rotation_quaternion(self):
        m = self.orthonormalized()
        if m.determinant() < 0:
            m = m.scaled(_vec(-1.0, -1.0, -1.0))
        return m.get_quaternion()

    def get_quaternion(self):
        if not self.is_rotation():
            raise GDError(f"Basis {self} must be normalized in order to be casted to a Quaternion. Use get_rotation_quaternion() or call orthonormalized() if the Basis contains linearly independent vectors.")
        m = self._tuple()
        r = ((m[0], m[1], m[2]), (m[3], m[4], m[5]), (m[6], m[7], m[8]))
        trace = r[0][0] + r[1][1] + r[2][2]
        t = [0.0, 0.0, 0.0, 0.0]
        if trace > 0.0:
            s = _sqrt(trace + 1.0)
            t[3] = s * 0.5
            s = 0.5 / s
            t[0] = (r[2][1] - r[1][2]) * s
            t[1] = (r[0][2] - r[2][0]) * s
            t[2] = (r[1][0] - r[0][1]) * s
        else:
            i = (2 if r[1][1] < r[2][2] else 1) if r[0][0] < r[1][1] else (2 if r[0][0] < r[2][2] else 0)
            j = (i + 1) % 3
            k = (i + 2) % 3
            s = fsqrt(r[i][i] - r[j][j] - r[k][k] + 1.0)
            t[i] = s * 0.5
            s = fdiv(0.5, s)
            t[3] = (r[k][j] - r[j][k]) * s
            t[j] = (r[j][i] + r[i][j]) * s
            t[k] = (r[k][i] + r[i][k]) * s
        return Quaternion(t[0], t[1], t[2], t[3])

    def get_axis_angle(self):
        """-> (axis: Vector3, angle: float) like Basis::get_axis_angle."""
        r = ((self.xx, self.xy, self.xz), (self.yx, self.yy, self.yz), (self.zx, self.zy, self.zz))
        z0 = lambda v: abs(v) < CMP_EPSILON  # noqa: E731
        if z0(r[0][1] - r[1][0]) and z0(r[0][2] - r[2][0]) and z0(r[1][2] - r[2][1]):
            if self.is_diagonal() and abs(r[0][0] + r[1][1] + r[2][2] - 3) < 3 * CMP_EPSILON:
                return _vec(0.0, 1.0, 0.0), 0.0
            xx = (r[0][0] + 1) / 2
            yy = (r[1][1] + 1) / 2
            zz = (r[2][2] + 1) / 2
            xy = (r[0][1] + r[1][0]) / 4
            xz = (r[0][2] + r[2][0]) / 4
            yz = (r[1][2] + r[2][1]) / 4
            sq12 = 0.7071067811865476
            if xx > yy and xx > zz:
                if xx < CMP_EPSILON:
                    x, y, z = 0.0, sq12, sq12
                else:
                    x = _sqrt(xx)
                    y = xy / x
                    z = xz / x
            elif yy > zz:
                if yy < CMP_EPSILON:
                    x, y, z = sq12, 0.0, sq12
                else:
                    y = _sqrt(yy)
                    x = xy / y
                    z = yz / y
            else:
                if zz < CMP_EPSILON:
                    x, y, z = sq12, sq12, 0.0
                else:
                    z = _sqrt(zz)
                    x = xz / z
                    y = yz / z
            return _vec(x, y, z), PI
        s = _sqrt((r[2][1] - r[1][2]) ** 2 + (r[0][2] - r[2][0]) ** 2 + (r[1][0] - r[0][1]) ** 2)
        if abs(s) < CMP_EPSILON:
            s = 1.0
        return (_vec((r[2][1] - r[1][2]) / s, (r[0][2] - r[2][0]) / s, (r[1][0] - r[0][1]) / s),
                facos((r[0][0] + r[1][1] + r[2][2] - 1) / 2))

    @staticmethod
    def from_euler(e, order=2):
        c = _cos(e.x)
        s = _sin(e.x)
        xm = Basis._from_rows(1.0, 0.0, 0.0, 0.0, c, -s, 0.0, s, c)
        c = _cos(e.y)
        s = _sin(e.y)
        ym = Basis._from_rows(c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c)
        c = _cos(e.z)
        s = _sin(e.z)
        zm = Basis._from_rows(c, -s, 0.0, s, c, 0.0, 0.0, 0.0, 1.0)
        if order == 0:
            return xm * (ym * zm)
        if order == 1:
            return xm * zm * ym
        if order == 2:
            return ym * xm * zm
        if order == 3:
            return ym * zm * xm
        if order == 4:
            return zm * xm * ym
        if order == 5:
            return zm * ym * xm
        raise GDError("Invalid Euler order parameter.")

    def get_euler(self, order=2):
        eps = 0.00000025
        a = _atan2
        r = ((self.xx, self.xy, self.xz), (self.yx, self.yy, self.yz), (self.zx, self.zy, self.zz))
        hp = PI / 2.0
        if order == 0:  # XYZ
            sy = r[0][2]
            if sy < 1.0 - eps:
                if sy > -(1.0 - eps):
                    if r[1][0] == 0 and r[0][1] == 0 and r[1][2] == 0 and r[2][1] == 0 and r[1][1] == 1:
                        return _vec(0.0, a(r[0][2], r[0][0]), 0.0)
                    return _vec(a(-r[1][2], r[2][2]), fasin(sy), a(-r[0][1], r[0][0]))
                return _vec(a(r[2][1], r[1][1]), -hp, 0.0)
            return _vec(a(r[2][1], r[1][1]), hp, 0.0)
        if order == 1:  # XZY
            sz = r[0][1]
            if sz < 1.0 - eps:
                if sz > -(1.0 - eps):
                    return _vec(a(r[2][1], r[1][1]), a(r[0][2], r[0][0]), fasin(-sz))
                return _vec(-a(r[1][2], r[2][2]), 0.0, hp)
            return _vec(-a(r[1][2], r[2][2]), 0.0, -hp)
        if order == 2:  # YXZ
            m12 = r[1][2]
            if m12 < 1 - eps:
                if m12 > -(1 - eps):
                    if r[1][0] == 0 and r[0][1] == 0 and r[0][2] == 0 and r[2][0] == 0 and r[0][0] == 1:
                        return _vec(a(-m12, r[1][1]), 0.0, 0.0)
                    return _vec(fasin(-m12), a(r[0][2], r[2][2]), a(r[1][0], r[1][1]))
                return _vec(hp, a(r[0][1], r[0][0]), 0.0)
            return _vec(-hp, -a(r[0][1], r[0][0]), 0.0)
        if order == 3:  # YZX
            sz = r[1][0]
            if sz < 1.0 - eps:
                if sz > -(1.0 - eps):
                    return _vec(a(-r[1][2], r[1][1]), a(-r[2][0], r[0][0]), fasin(sz))
                return _vec(a(r[2][1], r[2][2]), 0.0, -hp)
            return _vec(a(r[2][1], r[2][2]), 0.0, hp)
        if order == 4:  # ZXY
            sx = r[2][1]
            if sx < 1.0 - eps:
                if sx > -(1.0 - eps):
                    return _vec(fasin(sx), a(-r[2][0], r[2][2]), a(-r[0][1], r[1][1]))
                return _vec(-hp, a(r[0][2], r[0][0]), 0.0)
            return _vec(hp, a(r[0][2], r[0][0]), 0.0)
        if order == 5:  # ZYX
            sy = r[2][0]
            if sy < 1.0 - eps:
                if sy > -(1.0 - eps):
                    return _vec(a(r[2][1], r[2][2]), fasin(-sy), a(r[1][0], r[0][0]))
                return _vec(0.0, hp, -a(r[0][1], r[1][1]))
            return _vec(0.0, -hp, -a(r[0][1], r[1][1]))
        raise GDError("Invalid parameter for get_euler(order)")

    def lerp(self, to, w):
        return Basis._from_rows(*(a + (b - a) * w for a, b in zip(self._tuple(), to._tuple())))

    def slerp(self, to, w):
        q = Quaternion(self).slerp(Quaternion(to), w)
        b = Basis(q)
        r0 = lerpf(_vec(self.xx, self.xy, self.xz).length(), _vec(to.xx, to.xy, to.xz).length(), w)
        r1 = lerpf(_vec(self.yx, self.yy, self.yz).length(), _vec(to.yx, to.yy, to.yz).length(), w)
        r2 = lerpf(_vec(self.zx, self.zy, self.zz).length(), _vec(to.zx, to.zy, to.zz).length(), w)
        return Basis._from_rows(b.xx * r0, b.xy * r0, b.xz * r0, b.yx * r1, b.yy * r1, b.yz * r1, b.zx * r2,
                                b.zy * r2, b.zz * r2)

    @staticmethod
    def looking_at(target, up=None, use_model_front=False):
        if up is None:
            up = Vector3.UP
        if target.is_zero_approx():
            raise GDError("The target vector can't be zero.")
        if up.is_zero_approx():
            raise GDError("The up vector can't be zero.")
        vz = target.normalized()
        if not use_model_front:
            vz = -vz
        vx = up.cross(vz)
        if vx.is_zero_approx():
            vx = up.get_any_perpendicular()  # engine also prints a warning
        vx = vx.normalized()
        vy = vz.cross(vx)
        return Basis(vx, vy, vz)


def _set_axis_angle(self, axis, angle):
    if not axis.is_normalized():
        raise GDError(f"The axis Vector3 {axis} must be normalized.")
    ax = axis.x
    ay = axis.y
    az = axis.z
    c = _cos(angle)
    s = _sin(angle)
    t = 1.0 - c
    self.xx = ax * ax + c * (1.0 - ax * ax)
    self.yy = ay * ay + c * (1.0 - ay * ay)
    self.zz = az * az + c * (1.0 - az * az)
    xyzt = ax * ay * t
    zyxs = az * s
    self.xy = xyzt - zyxs
    self.yx = xyzt + zyxs
    xyzt = ax * az * t
    zyxs = ay * s
    self.xz = xyzt + zyxs
    self.zx = xyzt - zyxs
    xyzt = ay * az * t
    zyxs = ax * s
    self.yz = xyzt - zyxs
    self.zy = xyzt + zyxs


Basis.IDENTITY = Basis()
Basis.FLIP_X = Basis._from_rows(-1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
Basis.FLIP_Y = Basis._from_rows(1.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 1.0)
Basis.FLIP_Z = Basis._from_rows(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, -1.0)


# =====================================================================================================================
# Transform2D
# =====================================================================================================================
def _containers():
    from . import containers
    return containers


class Transform2D:
    __slots__ = ("x", "y", "origin")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is Vector2 and type(b) is Vector2 and type(c) is Vector2 and d is _NA:
            self.x = a
            self.y = b
            self.origin = c
            return
        if a is _NA:
            self.x = _vec2(1.0, 0.0)
            self.y = _vec2(0.0, 1.0)
            self.origin = _vec2(0.0, 0.0)
            return
        if b is _NA and ta is Transform2D:
            self.x = a.x
            self.y = a.y
            self.origin = a.origin
            return
        if (ta is float or ta is int) and type(b) is Vector2 and c is _NA:
            cr = _cos(a)
            sr = _sin(a)
            self.x = _vec2(cr, sr)
            self.y = _vec2(-sr, cr)
            self.origin = b
            return
        if (ta is float or ta is int) and type(b) is Vector2 and (type(c) is float or type(c) is int) and type(d) is Vector2:
            self.x = _vec2(_cos(a) * b.x, _sin(a) * b.x)
            self.y = _vec2(-_sin(a + c) * b.y, _cos(a + c) * b.y)
            self.origin = d
            return
        raise GDError("Invalid call. Nonexistent constructor 'Transform2D(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    @staticmethod
    def _mk(x, y, o):
        r = _new(Transform2D)
        r.x = x
        r.y = y
        r.origin = o
        return r

    def _with(self, name, v):
        if name == "x":
            return Transform2D(_chkv(v, Vector2, name), self.y, self.origin)
        if name == "y":
            return Transform2D(self.x, _chkv(v, Vector2, name), self.origin)
        if name == "origin":
            return Transform2D(self.x, self.y, _chkv(v, Vector2, name))
        raise GDError(f"Invalid set index '{name}' (on base: 'Transform2D') with value of type '{_tn(v)}'")

    def _setitem(self, i, v):
        if i in (0, 1, 2):
            return self._with(("x", "y", "origin")[i], v)
        raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")

    def __getitem__(self, i):
        if i == 0:
            return self.x
        if i == 1:
            return self.y
        if i == 2:
            return self.origin
        raise GDError(f"Out of bounds get index '{i}' (on base: '{self!r}')")

    def __eq__(self, o):
        return type(o) is Transform2D and self.x == o.x and self.y == o.y and self.origin == o.origin

    def __ne__(self, o):
        return not self.__eq__(o)

    def __hash__(self):
        return hash((self.x, self.y, self.origin))

    def __bool__(self):
        return not self.__eq__(Transform2D.IDENTITY)

    def __str__(self):
        return f"[X: {self.x}, Y: {self.y}, O: {self.origin}]"

    def __repr__(self):
        return f"Transform2D({self.x!r}, {self.y!r}, {self.origin!r})"

    def var_str(self):
        return "Transform2D(" + ", ".join(rtos_fix(v) for v in (self.x.x, self.x.y, self.y.x, self.y.y, self.origin.x, self.origin.y)) + ")"

    # -- transforms
    def basis_xform(self, v):
        return _vec2(self.x.x * v.x + self.y.x * v.y, self.x.y * v.x + self.y.y * v.y)

    def basis_xform_inv(self, v):
        return _vec2(self.x.x * v.x + self.x.y * v.y, self.y.x * v.x + self.y.y * v.y)

    def xform(self, v):
        t = type(v)
        if t is Vector2:
            return _vec2(self.x.x * v.x + self.y.x * v.y + self.origin.x, self.x.y * v.x + self.y.y * v.y + self.origin.y)
        if t is Rect2:
            x = self.x * v.size.x
            y = self.y * v.size.y
            pos = self.xform(v.position)
            r = Rect2(pos, Vector2(0.0, 0.0))
            for p in (pos + x, pos + y, pos + x + y):
                r = r.expand(p)
            return r
        _bad_op("*", self, v)

    def xform_inv(self, v):
        t = type(v)
        if t is Vector2:
            vx = v.x - self.origin.x
            vy = v.y - self.origin.y
            return _vec2(self.x.x * vx + self.x.y * vy, self.y.x * vx + self.y.y * vy)
        if t is Rect2:
            p = v.position
            s = v.size
            ends = [self.xform_inv(p), self.xform_inv(Vector2(p.x, p.y + s.y)),
                    self.xform_inv(Vector2(p.x + s.x, p.y + s.y)), self.xform_inv(Vector2(p.x + s.x, p.y))]
            r = Rect2(ends[0], Vector2(0.0, 0.0))
            for e in ends[1:]:
                r = r.expand(e)
            return r
        _bad_op("*", v, self)

    def __mul__(self, o):
        t = type(o)
        if t is Vector2 or t is Rect2:
            return self.xform(o)
        if t is Transform2D:
            ox = o.x
            oy = o.y
            org = self.xform(o.origin)
            x0 = self.x.x * ox.x + self.y.x * ox.y
            x1 = self.x.y * ox.x + self.y.y * ox.y
            y0 = self.x.x * oy.x + self.y.x * oy.y
            y1 = self.x.y * oy.x + self.y.y * oy.y
            return Transform2D._mk(_vec2(x0, x1), _vec2(y0, y1), org)
        if t is float or t is int:
            return Transform2D._mk(self.x * o, self.y * o, self.origin * o)
        pv = _containers_cls("PackedVector2Array")
        if pv is not None and t is pv:
            return t([self.xform(p) for p in o])
        _bad_op("*", self, o)

    def __rmul__(self, o):
        _bad_op("*", o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is float or t is int:
            return Transform2D._mk(self.x / o, self.y / o, self.origin / o)
        _bad_op("/", self, o)

    def __add__(self, o):
        _bad_op("+", self, o)

    def __sub__(self, o):
        _bad_op("-", self, o)

    # -- methods
    def determinant(self):
        return self.x.x * self.y.y - self.x.y * self.y.x

    def get_origin(self):
        return self.origin

    def get_rotation(self):
        return _atan2(self.x.y, self.x.x)

    def get_scale(self):
        det = self.determinant()
        sign = 1.0 if det > 0 else (-1.0 if det < 0 else 0.0)
        return _vec2(self.x.length(), sign * self.y.length())

    def get_skew(self):
        det = self.determinant()
        sign = 1.0 if det > 0 else (-1.0 if det < 0 else 0.0)
        return facos(self.x.normalized().dot(self.y.normalized() * sign)) - PI * 0.5

    def inverse(self):
        t = Transform2D._mk(_vec2(self.x.x, self.y.x), _vec2(self.x.y, self.y.y), self.origin)
        return Transform2D._mk(t.x, t.y, t.basis_xform(-self.origin))

    def affine_inverse(self):
        det = self.determinant()
        if det == 0:
            raise GDError('Condition "det == 0" is true.')
        idet = 1.0 / det
        c0 = _vec2(self.y.y * idet, self.x.y * -idet)
        c1 = _vec2(self.y.x * -idet, self.x.x * idet)
        t = Transform2D._mk(c0, c1, self.origin)
        return Transform2D._mk(c0, c1, t.basis_xform(-self.origin))

    def is_conformal(self):
        a = self.x
        b = self.y
        if is_equal_approx(a.x, b.y) and is_equal_approx(a.y, -b.x):
            return True
        return is_equal_approx(a.x, -b.y) and is_equal_approx(a.y, b.x)

    def is_equal_approx(self, o):
        return self.x.is_equal_approx(o.x) and self.y.is_equal_approx(o.y) and self.origin.is_equal_approx(o.origin)

    def is_finite(self):
        return self.x.is_finite() and self.y.is_finite() and self.origin.is_finite()

    def orthonormalized(self):
        x = self.x.normalized()
        y = self.y
        y = (y - x * x.dot(y)).normalized()
        return Transform2D._mk(x, y, self.origin)

    def rotated(self, angle):
        return Transform2D(angle, _vec2(0.0, 0.0)) * self

    def rotated_local(self, angle):
        return self * Transform2D(angle, _vec2(0.0, 0.0))

    def scaled(self, s):
        # scale(): basis columns scaled component-wise then origin *= scale
        return Transform2D._mk(_vec2(self.x.x * s.x, self.x.y * s.y), _vec2(self.y.x * s.x, self.y.y * s.y), self.origin * s)

    def scaled_local(self, s):
        return Transform2D._mk(self.x * s.x, self.y * s.y, self.origin)

    def translated(self, off):
        return Transform2D._mk(self.x, self.y, self.origin + off)

    def translated_local(self, off):
        return Transform2D._mk(self.x, self.y, self.origin + self.basis_xform(off))

    def _set_rotation(self, rot):
        scale = self.get_scale()
        cr = _cos(rot)
        sr = _sin(rot)
        x = _vec2(cr, sr)
        y = _vec2(-sr, cr)
        return Transform2D._mk(x.normalized() * scale.x, y.normalized() * scale.y, self.origin)

    def looking_at(self, target=None):
        if target is None:
            target = _vec2(0.0, 0.0)
        ret = Transform2D(self.get_rotation(), self.origin)
        tp = self.affine_inverse().xform(target)
        return ret._set_rotation(ret.get_rotation() + (tp * self.get_scale()).angle())

    def interpolate_with(self, o, w):
        return Transform2D(_lerp_angle(self.get_rotation(), o.get_rotation(), w),
                           self.get_scale().lerp(o.get_scale(), w),
                           _lerp_angle(self.get_skew(), o.get_skew(), w),
                           self.origin.lerp(o.origin, w))


def _containers_cls(name):
    try:
        from . import containers
    except ImportError:
        return None
    return getattr(containers, name, None)


Transform2D.IDENTITY = Transform2D()
Transform2D.FLIP_X = Transform2D._mk(_vec2(-1.0, 0.0), _vec2(0.0, 1.0), _vec2(0.0, 0.0))
Transform2D.FLIP_Y = Transform2D._mk(_vec2(1.0, 0.0), _vec2(0.0, -1.0), _vec2(0.0, 0.0))


# =====================================================================================================================
# Transform3D
# =====================================================================================================================
class Transform3D:
    __slots__ = ("basis", "origin")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is Basis and type(b) is Vector3 and c is _NA:
            self.basis = a
            self.origin = b
            return
        if a is _NA:
            self.basis = Basis.IDENTITY
            self.origin = _vec(0.0, 0.0, 0.0)
            return
        if b is _NA:
            if ta is Transform3D:
                self.basis = a.basis
                self.origin = a.origin
                return
            if ta is Projection:
                c0, c1, c2, c3 = a.x, a.y, a.z, a.w
                self.basis = Basis._from_rows(c0.x, c1.x, c2.x, c0.y, c1.y, c2.y, c0.z, c1.z, c2.z)
                self.origin = _vec(c3.x, c3.y, c3.z)
                return
            if ta is Basis:
                self.basis = a
                self.origin = _vec(0.0, 0.0, 0.0)
                return
        if ta is Vector3 and type(b) is Vector3 and type(c) is Vector3 and type(d) is Vector3:
            self.basis = Basis(a, b, c)
            self.origin = d
            return
        raise GDError("Invalid call. Nonexistent constructor 'Transform3D(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    @staticmethod
    def _mk(basis, origin):
        r = _new(Transform3D)
        r.basis = basis
        r.origin = origin
        return r

    def _with(self, name, v):
        if name == "basis":
            return Transform3D(_chkv(v, Basis, name), self.origin)
        if name == "origin":
            return Transform3D(self.basis, _chkv(v, Vector3, name))
        raise GDError(f"Invalid set index '{name}' (on base: 'Transform3D') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is Transform3D and self.basis == o.basis and self.origin == o.origin

    def __ne__(self, o):
        return not self.__eq__(o)

    def __hash__(self):
        return hash((self.basis, self.origin))

    def __bool__(self):
        return not self.__eq__(Transform3D.IDENTITY)

    def __str__(self):
        b = self.basis
        return f"[X: {b.x}, Y: {b.y}, Z: {b.z}, O: {self.origin}]"

    def __repr__(self):
        return f"Transform3D({self.basis!r}, {self.origin!r})"

    def var_str(self):
        o = self.origin
        return "Transform3D(" + ", ".join(rtos_fix(v) for v in self.basis._tuple() + (o.x, o.y, o.z)) + ")"

    # -- transforms
    def xform(self, v):
        t = type(v)
        b = self.basis
        o = self.origin
        if t is Vector3:
            r = _new(Vector3)
            x = v.x
            y = v.y
            z = v.z
            r.x = b.xx * x + b.xy * y + b.xz * z + o.x
            r.y = b.yx * x + b.yy * y + b.yz * z + o.y
            r.z = b.zx * x + b.zy * y + b.zz * z + o.z
            return r
        if t is AABB:
            mn = v.position
            mx = v.position + v.size
            rows = ((b.xx, b.xy, b.xz), (b.yx, b.yy, b.yz), (b.zx, b.zy, b.zz))
            tmin = [o.x, o.y, o.z]
            tmax = [o.x, o.y, o.z]
            for i in range(3):
                for j in range(3):
                    e = rows[i][j] * mn[j]
                    f = rows[i][j] * mx[j]
                    if e < f:
                        tmin[i] += e
                        tmax[i] += f
                    else:
                        tmin[i] += f
                        tmax[i] += e
            pos = _vec(*tmin)
            return AABB(pos, _vec(*tmax) - pos)
        if t is Plane:
            bi = b.inverse().transposed()
            point = self.xform(v.normal * v.d)
            normal = bi.xform(v.normal).normalized()
            return Plane(normal, normal.dot(point))
        _bad_op("*", self, v)

    def xform_inv(self, v):
        t = type(v)
        b = self.basis
        o = self.origin
        if t is Vector3:
            x = v.x - o.x
            y = v.y - o.y
            z = v.z - o.z
            return _vec(b.xx * x + b.yx * y + b.zx * z, b.xy * x + b.yy * y + b.zy * z, b.xz * x + b.yz * y + b.zz * z)
        if t is AABB:
            p = v.position
            s = v.size
            verts = [_vec(p.x + s.x, p.y + s.y, p.z + s.z), _vec(p.x + s.x, p.y + s.y, p.z),
                     _vec(p.x + s.x, p.y, p.z + s.z), _vec(p.x + s.x, p.y, p.z),
                     _vec(p.x, p.y + s.y, p.z + s.z), _vec(p.x, p.y + s.y, p.z), _vec(p.x, p.y, p.z + s.z),
                     _vec(p.x, p.y, p.z)]
            r = AABB(self.xform_inv(verts[0]), _vec(0.0, 0.0, 0.0))
            for pt in verts[1:]:
                r = r.expand(self.xform_inv(pt))
            return r
        if t is Plane:
            inv = self.affine_inverse()
            bt = b.transposed()
            point = inv.xform(v.normal * v.d)
            normal = bt.xform(v.normal).normalized()
            return Plane(normal, normal.dot(point))
        _bad_op("*", v, self)

    def __mul__(self, o):
        t = type(o)
        if t is Vector3:
            b = self.basis
            org = self.origin
            r = _new(Vector3)
            x = o.x
            y = o.y
            z = o.z
            r.x = b.xx * x + b.xy * y + b.xz * z + org.x
            r.y = b.yx * x + b.yy * y + b.yz * z + org.y
            r.z = b.zx * x + b.zy * y + b.zz * z + org.z
            return r
        if t is Transform3D:
            return Transform3D._mk(self.basis * o.basis, self.xform(o.origin))
        if t is AABB or t is Plane:
            return self.xform(o)
        if t is float or t is int:
            return Transform3D._mk(self.basis * o, self.origin * o)
        pv = _containers_cls("PackedVector3Array")
        if pv is not None and t is pv:
            return t([self.xform(p) for p in o])
        _bad_op("*", self, o)

    def __rmul__(self, o):
        _bad_op("*", o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is float or t is int:
            return Transform3D._mk(self.basis / o, self.origin / o)
        _bad_op("/", self, o)

    def __add__(self, o):
        _bad_op("+", self, o)

    def __sub__(self, o):
        _bad_op("-", self, o)

    # -- methods
    def affine_inverse(self):
        bi = self.basis.inverse()
        return Transform3D._mk(bi, bi.xform(-self.origin))

    def inverse(self):
        bt = self.basis.transposed()
        return Transform3D._mk(bt, bt.xform(-self.origin))

    def rotated(self, axis, angle):
        pb = Basis(axis, angle)
        return Transform3D._mk(pb * self.basis, pb.xform(self.origin))

    def rotated_local(self, axis, angle):
        return Transform3D._mk(self.basis * Basis(axis, angle), self.origin)

    def scaled(self, s):
        return Transform3D._mk(self.basis.scaled(s), self.origin * s)

    def scaled_local(self, s):
        return Transform3D._mk(self.basis.scaled_local(s), self.origin)

    def translated(self, off):
        return Transform3D._mk(self.basis, self.origin + off)

    def translated_local(self, off):
        return Transform3D._mk(self.basis, self.origin + self.basis.xform(off))

    def orthonormalized(self):
        return Transform3D._mk(self.basis.orthonormalized(), self.origin)

    def looking_at(self, target, up=None, use_model_front=False):
        if up is None:
            up = Vector3.UP
        if self.origin.is_equal_approx(target):
            raise GDError("The transform's origin and target can't be equal.")
        return Transform3D._mk(Basis.looking_at(target - self.origin, up, use_model_front), self.origin)

    def interpolate_with(self, o, w):
        src_scale = self.basis.get_scale()
        src_rot = self.basis.get_rotation_quaternion()
        dst_scale = o.basis.get_scale()
        dst_rot = o.basis.get_rotation_quaternion()
        q = src_rot.slerp(dst_rot, w).normalized()
        sc = src_scale.lerp(dst_scale, w)
        # Basis::set_quaternion_scale: diagonal(scale) then rotate(q) = Basis(q) * diag(scale)
        basis = Basis(q) * Basis.from_scale(sc)
        return Transform3D._mk(basis, self.origin.lerp(o.origin, w))

    def is_equal_approx(self, o):
        return self.basis.is_equal_approx(o.basis) and self.origin.is_equal_approx(o.origin)

    def is_finite(self):
        return self.basis.is_finite() and self.origin.is_finite()


Transform3D.IDENTITY = Transform3D()
Transform3D.FLIP_X = Transform3D._mk(Basis.FLIP_X, _vec(0.0, 0.0, 0.0))
Transform3D.FLIP_Y = Transform3D._mk(Basis.FLIP_Y, _vec(0.0, 0.0, 0.0))
Transform3D.FLIP_Z = Transform3D._mk(Basis.FLIP_Z, _vec(0.0, 0.0, 0.0))


# =====================================================================================================================
# Projection (4x4, columns x y z w are Vector4)
# =====================================================================================================================
def _rad(deg):
    return deg * (PI / 180.0)


def _deg(rad):
    return rad * (180.0 / PI)


class Projection:
    __slots__ = ("x", "y", "z", "w")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is Vector4 and type(b) is Vector4 and type(c) is Vector4 and type(d) is Vector4:
            self.x = a
            self.y = b
            self.z = c
            self.w = d
            return
        if a is _NA:
            self.x = Vector4(1.0, 0.0, 0.0, 0.0)
            self.y = Vector4(0.0, 1.0, 0.0, 0.0)
            self.z = Vector4(0.0, 0.0, 1.0, 0.0)
            self.w = Vector4(0.0, 0.0, 0.0, 1.0)
            return
        if b is _NA:
            if ta is Projection:
                self.x = a.x
                self.y = a.y
                self.z = a.z
                self.w = a.w
                return
            if ta is Transform3D:
                bs = a.basis
                o = a.origin
                self.x = Vector4(bs.xx, bs.yx, bs.zx, 0.0)
                self.y = Vector4(bs.xy, bs.yy, bs.zy, 0.0)
                self.z = Vector4(bs.xz, bs.yz, bs.zz, 0.0)
                self.w = Vector4(o.x, o.y, o.z, 1.0)
                return
        raise GDError("Invalid call. Nonexistent constructor 'Projection(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    @staticmethod
    def _of(m):
        """From a flat column-major list of 16 floats."""
        r = _new(Projection)
        r.x = Vector4(m[0], m[1], m[2], m[3])
        r.y = Vector4(m[4], m[5], m[6], m[7])
        r.z = Vector4(m[8], m[9], m[10], m[11])
        r.w = Vector4(m[12], m[13], m[14], m[15])
        return r

    def _m(self):
        x, y, z, w = self.x, self.y, self.z, self.w
        return [x.x, x.y, x.z, x.w, y.x, y.y, y.z, y.w, z.x, z.y, z.z, z.w, w.x, w.y, w.z, w.w]

    def _col(self, i):
        if i == 0:
            return self.x
        if i == 1:
            return self.y
        if i == 2:
            return self.z
        if i == 3:
            return self.w
        raise GDError(f"Out of bounds get index '{i}' (on base: '{self!r}')")

    __getitem__ = _col

    def _setitem(self, i, v):
        if type(v) is not Vector4:
            raise GDError(f"Invalid assignment of index '{i}' (on base: 'Projection') with value of type '{_tn(v)}'.")
        cols = [self.x, self.y, self.z, self.w]
        if i not in (0, 1, 2, 3):
            raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")
        cols[i] = v
        return Projection(*cols)

    def _with(self, name, v):
        if name in ("x", "y", "z", "w"):
            return self._setitem("xyzw".index(name), v)
        raise GDError(f"Invalid set index '{name}' (on base: 'Projection') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is Projection and self._m() == o._m()

    def __ne__(self, o):
        return not self.__eq__(o)

    def __hash__(self):
        return hash(tuple(self._m()))

    def __bool__(self):
        return not self.__eq__(Projection.IDENTITY)

    def __str__(self):
        return f"[X: {self.x}, Y: {self.y}, Z: {self.z}, W: {self.w}]"

    def __repr__(self):
        return f"Projection({self.x!r}, {self.y!r}, {self.z!r}, {self.w!r})"

    def var_str(self):
        return "Projection(" + ", ".join(rtos_fix(v) for v in self._m()) + ")"

    # -- operators
    def __mul__(self, o):
        t = type(o)
        if t is Projection:
            a = self._m()
            b = o._m()
            out = [0.0] * 16
            for j in range(4):
                for i in range(4):
                    ab = 0.0
                    for k in range(4):
                        ab += a[k * 4 + i] * b[j * 4 + k]
                    out[j * 4 + i] = ab
            return Projection._of(out)
        if t is Vector4:
            return self.xform(o)
        _bad_op("*", self, o)

    def __rmul__(self, o):
        _bad_op("*", o, self)

    def xform(self, v):
        t = type(v)
        m = self._m()
        if t is Vector4:
            return Vector4(m[0] * v.x + m[4] * v.y + m[8] * v.z + m[12] * v.w,
                           m[1] * v.x + m[5] * v.y + m[9] * v.z + m[13] * v.w,
                           m[2] * v.x + m[6] * v.y + m[10] * v.z + m[14] * v.w,
                           m[3] * v.x + m[7] * v.y + m[11] * v.z + m[15] * v.w)
        if t is Vector3:
            w = m[3] * v.x + m[7] * v.y + m[11] * v.z + m[15]
            ret = Vector3(m[0] * v.x + m[4] * v.y + m[8] * v.z + m[12], m[1] * v.x + m[5] * v.y + m[9] * v.z + m[13],
                          m[2] * v.x + m[6] * v.y + m[10] * v.z + m[14])
            return ret / w
        _bad_op("*", self, v)

    def xform_inv(self, v):
        m = self._m()
        return Vector4(m[0] * v.x + m[1] * v.y + m[2] * v.z + m[3] * v.w,
                       m[4] * v.x + m[5] * v.y + m[6] * v.z + m[7] * v.w,
                       m[8] * v.x + m[9] * v.y + m[10] * v.z + m[11] * v.w,
                       m[12] * v.x + m[13] * v.y + m[14] * v.z + m[15] * v.w)

    # -- methods
    def determinant(self):
        c = [[self.x.x, self.x.y, self.x.z, self.x.w], [self.y.x, self.y.y, self.y.z, self.y.w],
             [self.z.x, self.z.y, self.z.z, self.z.w], [self.w.x, self.w.y, self.w.z, self.w.w]]
        return (c[0][3] * c[1][2] * c[2][1] * c[3][0] - c[0][2] * c[1][3] * c[2][1] * c[3][0]
                - c[0][3] * c[1][1] * c[2][2] * c[3][0] + c[0][1] * c[1][3] * c[2][2] * c[3][0]
                + c[0][2] * c[1][1] * c[2][3] * c[3][0] - c[0][1] * c[1][2] * c[2][3] * c[3][0]
                - c[0][3] * c[1][2] * c[2][0] * c[3][1] + c[0][2] * c[1][3] * c[2][0] * c[3][1]
                + c[0][3] * c[1][0] * c[2][2] * c[3][1] - c[0][0] * c[1][3] * c[2][2] * c[3][1]
                - c[0][2] * c[1][0] * c[2][3] * c[3][1] + c[0][0] * c[1][2] * c[2][3] * c[3][1]
                + c[0][3] * c[1][1] * c[2][0] * c[3][2] - c[0][1] * c[1][3] * c[2][0] * c[3][2]
                - c[0][3] * c[1][0] * c[2][1] * c[3][2] + c[0][0] * c[1][3] * c[2][1] * c[3][2]
                + c[0][1] * c[1][0] * c[2][3] * c[3][2] - c[0][0] * c[1][1] * c[2][3] * c[3][2]
                - c[0][2] * c[1][1] * c[2][0] * c[3][3] + c[0][1] * c[1][2] * c[2][0] * c[3][3]
                + c[0][2] * c[1][0] * c[2][1] * c[3][3] - c[0][0] * c[1][2] * c[2][1] * c[3][3]
                - c[0][1] * c[1][0] * c[2][2] * c[3][3] + c[0][0] * c[1][1] * c[2][2] * c[3][3])

    def inverse(self):
        m = self._m()
        MAT = lambda r, c: m[c * 4 + r]  # noqa: E731
        r = [[MAT(i, 0), MAT(i, 1), MAT(i, 2), MAT(i, 3)] + [1.0 if j == i else 0.0 for j in range(4)] for i in range(4)]
        r0, r1, r2, r3 = r
        if abs(r3[0]) > abs(r2[0]):
            r3, r2 = r2, r3
        if abs(r2[0]) > abs(r1[0]):
            r2, r1 = r1, r2
        if abs(r1[0]) > abs(r0[0]):
            r1, r0 = r0, r1
        if r0[0] == 0.0:
            raise GDError('Condition "0.0 == r0[0]" is true.')
        m1 = r1[0] / r0[0]
        m2 = r2[0] / r0[0]
        m3 = r3[0] / r0[0]
        for k in range(1, 4):
            s = r0[k]
            r1[k] -= m1 * s
            r2[k] -= m2 * s
            r3[k] -= m3 * s
        for k in range(4, 8):
            s = r0[k]
            if s != 0.0:
                r1[k] -= m1 * s
                r2[k] -= m2 * s
                r3[k] -= m3 * s
        if abs(r3[1]) > abs(r2[1]):
            r3, r2 = r2, r3
        if abs(r2[1]) > abs(r1[1]):
            r2, r1 = r1, r2
        if r1[1] == 0.0:
            raise GDError('Condition "0.0 == r1[1]" is true.')
        m2 = r2[1] / r1[1]
        m3 = r3[1] / r1[1]
        for k in (2, 3):
            r2[k] -= m2 * r1[k]
            r3[k] -= m3 * r1[k]
        for k in range(4, 8):
            s = r1[k]
            if s != 0.0:
                r2[k] -= m2 * s
                r3[k] -= m3 * s
        if abs(r3[2]) > abs(r2[2]):
            r3, r2 = r2, r3
        if r2[2] == 0.0:
            raise GDError('Condition "0.0 == r2[2]" is true.')
        m3 = r3[2] / r2[2]
        for k in range(3, 8):
            r3[k] -= m3 * r2[k]
        if r3[3] == 0.0:
            raise GDError('Condition "0.0 == r3[3]" is true.')
        s = 1.0 / r3[3]
        for k in range(4, 8):
            r3[k] *= s
        m2 = r2[3]
        s = 1.0 / r2[2]
        for k in range(4, 8):
            r2[k] = s * (r2[k] - r3[k] * m2)
        m1 = r1[3]
        for k in range(4, 8):
            r1[k] -= r3[k] * m1
        m0 = r0[3]
        for k in range(4, 8):
            r0[k] -= r3[k] * m0
        m1 = r1[2]
        s = 1.0 / r1[1]
        for k in range(4, 8):
            r1[k] = s * (r1[k] - r2[k] * m1)
        m0 = r0[2]
        for k in range(4, 8):
            r0[k] -= r2[k] * m0
        m0 = r0[1]
        s = 1.0 / r0[0]
        for k in range(4, 8):
            r0[k] = s * (r0[k] - r1[k] * m0)
        out = [0.0] * 16
        for i, row in enumerate((r0, r1, r2, r3)):
            for c in range(4):
                out[c * 4 + i] = row[4 + c]
        return Projection._of(out)

    def flipped_y(self):
        m = self._m()
        for i in range(4):
            m[4 + i] = -m[4 + i]
        return Projection._of(m)

    def jitter_offseted(self, off):
        m = self._m()
        m[12] += off.x
        m[13] += off.y
        return Projection._of(m)

    def get_z_far(self):
        return fdiv(self.w.w - self.w.z, self.z.w - self.z.z)

    def get_z_near(self):
        return fdiv(self.w.w + self.w.z, self.z.w + self.z.z)

    def get_aspect(self):
        return fdiv(self.y.y, self.x.x)

    def get_fov(self):
        if self.z.x == 0:
            return _deg(2.0 * _atan2(1.0, self.x.x))
        right = _atan2(self.z.x + 1.0, self.x.x)
        left = _atan2(self.z.x - 1.0, self.x.x)
        return _deg(right - left)

    def is_orthogonal(self):
        return self.z.w == 0.0

    @staticmethod
    def get_fovy(fovx, aspect):
        return _deg(_m.atan(aspect * _m.tan(_rad(fovx) * 0.5)) * 2.0)

    def get_lod_multiplier(self):
        return fdiv(2.0, self.x.x)

    def get_pixels_per_meter(self, for_pixel_width):
        width = 2.0 * (-self.get_z_near() * self.z.w + self.w.w) / self.x.x
        return int(for_pixel_width / width)

    def get_viewport_half_extents(self):
        w = -self.get_z_near() * self.z.w + self.w.w
        return Vector2(fdiv(w, self.x.x), fdiv(w, self.y.y))

    def get_far_plane_half_extents(self):
        w = -self.get_z_far() * self.z.w + self.w.w
        return Vector2(fdiv(w, self.x.x), fdiv(w, self.y.y))

    def get_projection_plane(self, plane):
        m = self._m()
        spec = {0: (3, 2, 1), 1: (3, 2, -1), 2: (3, 0, 1), 3: (3, 1, -1), 4: (3, 0, -1), 5: (3, 1, 1)}
        if plane not in spec:
            return Plane()
        a, b, sgn = spec[plane]
        p = Plane(m[a] + sgn * m[b], m[a + 4] + sgn * m[b + 4], m[a + 8] + sgn * m[b + 8], m[a + 12] + sgn * m[b + 12])
        p = Plane(-p.normal, p.d)
        return p.normalized()

    def perspective_znear_adjusted(self, new_znear):
        m = self._m()
        zfar = self.get_z_far()
        dz = zfar - new_znear
        m[10] = -(zfar + new_znear) / dz
        m[14] = -2.0 * new_znear * zfar / dz
        return Projection._of(m)

    # -- static creators
    @staticmethod
    def create_depth_correction(flip_y):
        m = [0.0] * 16
        m[0] = 1.0
        m[5] = -1.0 if flip_y else 1.0
        m[10] = -0.5  # reverse_z and remap_z (defaults of set_depth_correction)
        m[14] = 0.5
        m[15] = 1.0
        return Projection._of(m)

    @staticmethod
    def create_light_atlas_rect(rect):
        m = [0.0] * 16
        m[0] = rect.size.x
        m[5] = rect.size.y
        m[10] = 1.0
        m[12] = rect.position.x
        m[13] = rect.position.y
        m[15] = 1.0
        return Projection._of(m)

    @staticmethod
    def create_fit_aabb(aabb):
        mn = aabb.position
        mx = aabb.position + aabb.size
        m = [0.0] * 16
        m[0] = fdiv(2.0, mx.x - mn.x)
        m[12] = fdiv(-(mx.x + mn.x), mx.x - mn.x)
        m[5] = fdiv(2.0, mx.y - mn.y)
        m[13] = fdiv(-(mx.y + mn.y), mx.y - mn.y)
        m[10] = fdiv(2.0, mx.z - mn.z)
        m[14] = fdiv(-(mx.z + mn.z), mx.z - mn.z)
        m[15] = 1.0
        return Projection._of(m)

    @staticmethod
    def create_perspective(fovy, aspect, znear, zfar, flip_fov=False):
        if flip_fov:
            fovy = Projection.get_fovy(fovy, 1.0 / aspect)
        radians = _rad(fovy / 2.0)
        dz = zfar - znear
        sine = _sin(radians)
        if dz == 0 or sine == 0 or aspect == 0:
            return Projection()
        cot = _cos(radians) / sine
        m = [0.0] * 16
        m[0] = cot / aspect
        m[5] = cot
        m[10] = -(zfar + znear) / dz
        m[11] = -1.0
        m[14] = -2.0 * znear * zfar / dz
        m[15] = 0.0
        return Projection._of(m)

    @staticmethod
    def create_perspective_hmd(fovy, aspect, znear, zfar, flip_fov, eye, intraocular, convergence):
        if flip_fov:
            fovy = Projection.get_fovy(fovy, 1.0 / aspect)
        ymax = znear * _m.tan(_rad(fovy / 2.0))
        xmax = ymax * aspect
        shift = (intraocular / 2.0) * znear / convergence
        if eye == 1:
            left, right, mt = -xmax + shift, xmax + shift, intraocular / 2.0
        elif eye == 2:
            left, right, mt = -xmax - shift, xmax - shift, -intraocular / 2.0
        else:
            left, right, mt = -xmax, xmax, 0.0
        p = Projection.create_frustum(left, right, -ymax, ymax, znear, zfar)
        cm = [1.0 if i % 5 == 0 else 0.0 for i in range(16)]
        cm[12] = mt
        return p * Projection._of(cm)

    @staticmethod
    def create_for_hmd(eye, aspect, intraocular, display_width, display_to_lens, oversample, znear, zfar):
        f1 = (intraocular * 0.5) / display_to_lens
        f2 = ((display_width - intraocular) * 0.5) / display_to_lens
        f3 = (display_width / 4.0) / display_to_lens
        add = ((f1 + f2) * (oversample - 1.0)) / 2.0
        f1 += add
        f2 += add
        f3 *= oversample
        f3 /= aspect
        if eye == 1:
            return Projection.create_frustum(-f2 * znear, f1 * znear, -f3 * znear, f3 * znear, znear, zfar)
        if eye == 2:
            return Projection.create_frustum(-f1 * znear, f2 * znear, -f3 * znear, f3 * znear, znear, zfar)
        return Projection()

    @staticmethod
    def create_orthogonal(left, right, bottom, top, znear, zfar):
        m = [1.0 if i % 5 == 0 else 0.0 for i in range(16)]
        m[0] = fdiv(2.0, right - left)
        m[12] = -fdiv(right + left, right - left)
        m[5] = fdiv(2.0, top - bottom)
        m[13] = -fdiv(top + bottom, top - bottom)
        m[10] = fdiv(-2.0, zfar - znear)
        m[14] = -fdiv(zfar + znear, zfar - znear)
        m[15] = 1.0
        return Projection._of(m)

    @staticmethod
    def create_orthogonal_aspect(size, aspect, znear, zfar, flip_fov=False):
        if not flip_fov:
            size *= aspect
        return Projection.create_orthogonal(-size / 2, +size / 2, -size / aspect / 2, +size / aspect / 2, znear, zfar)

    @staticmethod
    def create_frustum(left, right, bottom, top, znear, zfar):
        if right <= left:
            raise GDError('Condition "p_right <= p_left" is true.')
        if top <= bottom:
            raise GDError('Condition "p_top <= p_bottom" is true.')
        if zfar <= znear:
            raise GDError('Condition "p_far <= p_near" is true.')
        x = 2 * znear / (right - left)
        y = 2 * znear / (top - bottom)
        a = (right + left) / (right - left)
        b = (top + bottom) / (top - bottom)
        c = -(zfar + znear) / (zfar - znear)
        d = -2 * zfar * znear / (zfar - znear)
        return Projection._of([x, 0.0, 0.0, 0.0, 0.0, y, 0.0, 0.0, a, b, c, -1.0, 0.0, 0.0, d, 0.0])

    @staticmethod
    def create_frustum_aspect(size, aspect, offset, znear, zfar, flip_fov=False):
        if not flip_fov:
            size *= aspect
        return Projection.create_frustum(-size / 2 + offset.x, +size / 2 + offset.x, -size / aspect / 2 + offset.y,
                                         +size / aspect / 2 + offset.y, znear, zfar)


Projection.IDENTITY = Projection()
Projection.ZERO = Projection(Vector4(0.0, 0.0, 0.0, 0.0), Vector4(0.0, 0.0, 0.0, 0.0), Vector4(0.0, 0.0, 0.0, 0.0),
                             Vector4(0.0, 0.0, 0.0, 0.0))
Projection.PLANE_NEAR, Projection.PLANE_FAR, Projection.PLANE_LEFT = 0, 1, 2
Projection.PLANE_TOP, Projection.PLANE_RIGHT, Projection.PLANE_BOTTOM = 3, 4, 5

VALUE_CLASSES.extend([Quaternion, Basis, Transform2D, Transform3D, Projection])

from . import config as _config  # noqa: E402

if _config.float32:
    _v.enable_float32()

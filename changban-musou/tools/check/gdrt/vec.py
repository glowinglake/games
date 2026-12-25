"""gdrt.vec: Vector2/2i/3/3i/4/4i, Rect2/Rect2i, AABB, Plane (GDScript value types, immutable).

Contract: gdrt/CONVENTIONS.md.  Spec: Godot 4.8-stable class reference XML and core/math/*.cpp (tools/check/data/src_ref).

Design notes
- All classes use __slots__ and are *treated as immutable*.  Member / index assignment is done by the transpiler as
  `v = v._with("x", 5)` and `v = v._setitem(1, 5)`.
- Components of float types are Python floats (stored in 64 bit; `enable_float32()` switches to 32 bit rounding).
  Components of int types are Python ints; constructors wrap them to 32 bit (Godot stores int32), operators do not
  re-wrap (a documented deviation: overflow of int32 in vector arithmetic does not wrap).
- Engine errors (ERR_FAIL_* in MATH_CHECKS builds, which the debug editor build has) raise `GDError`
  (the engine would print an error and return a default value).
- Hot classes (Vector2, Vector3) are generated from templates below so that every method is unrolled.
"""
from __future__ import annotations

import math as _m
import struct as _struct

from . import config
from .errors import GDError

_new = object.__new__
_NA = object()  # "argument not given" sentinel for constructors

INF = _m.inf
NAN = _m.nan
PI = _m.pi
TAU = _m.tau
CMP_EPSILON = 0.00001
UNIT_EPSILON = 0.001  # DEBUG builds without PRECISE_MATH_CHECKS
CMP_EPSILON2 = CMP_EPSILON * CMP_EPSILON

_sqrt = _m.sqrt
_atan2 = _m.atan2
_sin = _m.sin
_cos = _m.cos
_isnan = _m.isnan
_isinf = _m.isinf
_copysign = _m.copysign

# Every value class of gdrt registers itself here (vec, xform, color) for enable_float32().
VALUE_CLASSES: list = []


# ---------------------------------------------------------------------------------------------------------------------
# scalar helpers (Godot Math:: semantics, no Python exceptions for domain errors)
# ---------------------------------------------------------------------------------------------------------------------
def _tn(x) -> str:
    """Godot type name of a Python value (for error messages)."""
    t = type(x)
    if t is float:
        return "float"
    if t is int:
        return "int"
    if t is bool:
        return "bool"
    if t is str:
        return "String"
    if x is None:
        return "Nil"
    return t.__name__


def _bad_op(op: str, a, b=_NA):
    if b is _NA:
        raise GDError(f"Invalid operand '{_tn(a)}' in operator '{op}'.")
    raise GDError(f"Invalid operands '{_tn(a)}' and '{_tn(b)}' in operator '{op}'.")


def fdiv(a, b):
    """IEEE float division (Python raises on x/0.0, C++ gives inf or nan)."""
    try:
        return a / b
    except ZeroDivisionError:
        if a != a or a == 0:
            return NAN
        neg = (a < 0) != (_copysign(1.0, b) < 0)
        return -INF if neg else INF


def _fmod(x, y):
    try:
        return _m.fmod(x, y)
    except (ValueError, ZeroDivisionError):
        return NAN


def fposmod(x, y):
    value = _fmod(x, y)
    if (value < 0 and y > 0) or (value > 0 and y < 0):
        value += y
    return value + 0.0


def ffloor(x):
    try:
        return float(_m.floor(x))
    except (OverflowError, ValueError):
        return x


def fceil(x):
    try:
        return float(_m.ceil(x))
    except (OverflowError, ValueError):
        return x


def fround(x):
    """C std::round: half away from zero."""
    try:
        if x >= 0.0:
            f = float(_m.floor(x))
            return f + 1.0 if x - f >= 0.5 else f
        f = float(_m.ceil(x))
        return f - 1.0 if f - x >= 0.5 else f
    except (OverflowError, ValueError):
        return x


def fsign(x):
    return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)


def fsnapped(value, step):
    if step != 0:
        return ffloor(value / step + 0.5) * step
    return value


def fasin(x):
    try:
        return _m.asin(x)
    except ValueError:
        return NAN


def facos(x):
    try:
        return _m.acos(x)
    except ValueError:
        return NAN


def fsqrt(x):
    return _sqrt(x) if x >= 0 else NAN


def is_equal_approx(a, b, tol=None):
    if a == b:
        return True
    if tol is None:
        tol = CMP_EPSILON * abs(a)
        if tol < CMP_EPSILON:
            tol = CMP_EPSILON
    return abs(a - b) < tol


def is_zero_approx(x):
    return abs(x) < CMP_EPSILON


def is_finite(x):
    return not (x != x or x == INF or x == -INF)


def lerpf(a, b, w):
    return a + (b - a) * w


def clampf(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def cubic_interpolate(f, to, pre, post, w):
    return 0.5 * ((f * 2.0) + (-pre + to) * w + (2.0 * pre - 5.0 * f + 4.0 * to - post) * (w * w)
                  + (-pre + 3.0 * f - 3.0 * to + post) * (w * w * w))


def cubic_interpolate_in_time(f, to, pre, post, w, to_t, pre_t, post_t):
    t = lerpf(0.0, to_t, w)
    a1 = lerpf(pre, f, 0.0 if pre_t == 0 else (t - pre_t) / -pre_t)
    a2 = lerpf(f, to, 0.5 if to_t == 0 else t / to_t)
    a3 = lerpf(to, post, 1.0 if post_t - to_t == 0 else (t - to_t) / (post_t - to_t))
    b1 = lerpf(a1, a2, 0.0 if to_t - pre_t == 0 else (t - pre_t) / (to_t - pre_t))
    b2 = lerpf(a2, a3, 1.0 if post_t == 0 else t / post_t)
    return lerpf(b1, b2, 0.5 if to_t == 0 else t / to_t)


def bezier_interpolate(start, c1, c2, end, t):
    omt = 1.0 - t
    omt2 = omt * omt
    omt3 = omt2 * omt
    t2 = t * t
    t3 = t2 * t
    return start * omt3 + c1 * omt2 * t * 3.0 + c2 * omt * t2 * 3.0 + end * t3


def bezier_derivative(start, c1, c2, end, t):
    omt = 1.0 - t
    omt2 = omt * omt
    t2 = t * t
    return (c1 - start) * 3.0 * omt2 + (c2 - c1) * 6.0 * omt * t + (end - c2) * 3.0 * t2


def i32(v: int) -> int:
    """Wrap to int32 (what an int32_t member holds)."""
    if -0x80000000 <= v <= 0x7FFFFFFF:
        return v
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def _toint(v):
    """Variant -> int64 conversion used by int vector members: int, bool, float (truncate); subclasses (numpy scalars) accepted."""
    t = type(v)
    if t is int:
        return v
    if t is float:
        if v != v or v in (INF, -INF):
            return 0
        return int(v)
    if t is bool:
        return int(v)
    if isinstance(v, float):
        return _toint(float(v))
    if isinstance(v, int):
        return int(v)
    raise GDError(f"Cannot convert argument from {_tn(v)} to int.")


def _tofloat(v):
    t = type(v)
    if t is float:
        return v
    if t is int or t is bool:
        return float(v)
    if isinstance(v, (float, int)):
        return float(v)
    raise GDError(f"Cannot convert argument from {_tn(v)} to float.")


def _toflt(v):
    """Like _tofloat but for the operands of operators / methods (bool is not accepted)."""
    t = type(v)
    if t is float:
        return v
    if t is int:
        return float(v)
    if t is not bool and isinstance(v, (float, int)):
        return float(v)
    raise GDError(f"Cannot convert argument from {_tn(v)} to float.")


# ---------------------------------------------------------------------------------------------------------------------
# number -> text (core/string/ustring.cpp String::num, num_real, num_scientific)
# ---------------------------------------------------------------------------------------------------------------------
def num(p_num: float, decimals: int = -1) -> str:
    """String::num(double, int)."""
    if p_num != p_num:
        return "nan"
    if p_num == INF:
        return "inf"
    if p_num == -INF:
        return "-inf"
    if decimals < 0:
        decimals = 14
        a = abs(p_num)
        if a > 10:
            decimals -= int(_m.floor(_m.log10(a)))
    if decimals > 32:
        decimals = 32
    if decimals < 0:
        buf = "%lf" % p_num
    else:
        buf = "%.*f" % (decimals, p_num)
    if "." in buf:
        # destroy trailing zeroes, except one after the period
        z = len(buf) - 1
        while z > 0:
            if buf[z] == "0":
                buf = buf[:z]
            elif buf[z] == ".":
                buf = buf[: z + 1] + "0"
                break
            else:
                break
            z -= 1
    return buf


def num_real(p_num: float, trailing: bool = False, double: bool = False) -> str:
    """String::num_real(float|double, bool). Vector/Quaternion/Plane strings use the float overload."""
    if p_num != p_num or p_num in (INF, -INF):
        return num(p_num, 0)
    try:
        ip = int(p_num)
        if p_num == float(ip) and abs(ip) < (1 << 63):
            return str(ip) + (".0" if trailing else "")
    except (OverflowError, ValueError):
        pass
    decimals = 14 if double else 6
    a = abs(p_num)
    if a > 10:
        decimals -= int(_m.floor(_m.log10(a)))
    return num(p_num, decimals)


def fstr(x: float) -> str:
    """How a float component prints inside str(Vector2(...)): `1.0`, `0.5`, `1.25` (num_real, float overload, trailing .0)."""
    return num_real(x, True)


def num_scientific(x: float) -> str:
    """Shortest round-trip text like grisu2::to_chars (used by var_to_str)."""
    if x != x or x in (INF, -INF):
        return num(x, 0)
    r = repr(float(x))
    if "e" in r:
        mant, exp = r.split("e")
        if mant.endswith(".0"):
            mant = mant[:-2]
        e = int(exp)
        return f"{mant}e{'-' if e < 0 else '+'}{abs(e):02d}"
    if r.endswith(".0"):
        r = r[:-2]
    return r


def rtos_fix(x: float) -> str:
    """VariantWriter rtos_fix: text used by var_to_str for float members."""
    if x == 0.0:
        return "0"
    if x != x or x in (INF, -INF):
        return num(x, 0)
    f32 = _struct.unpack("<f", _struct.pack("<f", x))[0] if abs(x) < 3.4e38 else x
    if f32 == x:
        # shortest text that round-trips through float32
        for p in range(1, 10):
            s = "%.*g" % (p, x)
            if _struct.unpack("<f", _struct.pack("<f", float(s)))[0] == x:
                return num_scientific(float(s))
    return num_scientific(x)


_FLOAT32_PACK = _struct.Struct("<f")


def f32(x: float) -> float:
    """Round to float32."""
    try:
        return _FLOAT32_PACK.unpack(_FLOAT32_PACK.pack(x))[0]
    except OverflowError:
        return INF if x > 0 else -INF


def _chk_normal(v, what="normal"):
    """MATH_CHECKS: `The normal Vector2 (..) must be normalized.`"""
    if not v.is_normalized():
        raise GDError(f"The {what} {type(v).__name__} {v} must be normalized.")


# ---------------------------------------------------------------------------------------------------------------------
# lazy access to xform (circular dependency vec <-> xform)
# ---------------------------------------------------------------------------------------------------------------------
_xf = None


def _X():
    global _xf
    if _xf is None:
        from . import xform as m
        _xf = m
    return _xf


def _containers():
    from . import containers
    return containers


# ---------------------------------------------------------------------------------------------------------------------
# Vector2/3/4 and Vector2i/3i/4i: generated from one template (unrolled code, fast)
# ---------------------------------------------------------------------------------------------------------------------
_COMPS = ("x", "y", "z", "w")
_FLOAT_VEC = {2: "Vector2", 3: "Vector3", 4: "Vector4"}
_INT_VEC = {2: "Vector2i", 3: "Vector3i", 4: "Vector4i"}


def _vinit(cls, self, args):
    """Slow path of the vector constructors: validates overloads, converts ints to floats."""
    given = [a for a in args if a is not _NA]
    comps = cls._C
    n = len(comps)
    isint = cls._INT
    k = len(given)
    if k == 0:
        z = 0 if isint else 0.0
        for c in comps:
            object.__setattr__(self, c, z)
        return
    if k == 1:
        a = given[0]
        ta = type(a)
        if ta is cls:
            for c in comps:
                object.__setattr__(self, c, getattr(a, c))
            return
        if ta is cls._OTHER:
            for c in comps:
                v = getattr(a, c)
                object.__setattr__(self, c, i32(_toint(v)) if isint else float(v))
            return
        raise GDError(f"Invalid call. Nonexistent constructor '{cls.__name__}({_tn(a)})'.")
    if k == n:
        try:
            if isint:
                vals = [i32(_toint(a)) for a in given]
            else:
                vals = [_tofloat(a) for a in given]
        except GDError:
            raise GDError(f"Invalid call. Nonexistent constructor '{cls.__name__}({', '.join(_tn(g) for g in given)})'.") from None
        for c, a in zip(comps, vals):
            object.__setattr__(self, c, a)
        return
    raise GDError(f"Invalid call. Nonexistent constructor '{cls.__name__}' with {k} arguments.")


def _vec_src(NAME: str, n: int, INT: bool, OTHER: str, FNAME: str, INAME: str) -> str:
    """Python source of one vector class. FNAME/INAME: the float/int class of this dimension."""
    C = _COMPS[:n]
    CT = ", ".join(C)
    sub = {"N": NAME, "OTHER": OTHER, "FN": FNAME, "IN": INAME, "n": str(n), "CT": CT}
    L = []

    def emit(t: str, **kw):
        t = t.strip("\n")
        for k, v in {**sub, **kw}.items():
            t = t.replace("@" + k + "@", v)
        L.append(t)

    def R(f, cls=None):
        """one-line statement list building a result of class `cls` (default NAME) from per-component expressions"""
        cls = cls or NAME
        return ("r = _new(%s); " % cls) + "; ".join("r.%s = %s" % (c, f(c)) for c in C) + "; return r"

    S = lambda f: ", ".join(f(c) for c in C)  # noqa: E731
    z = "0" if INT else "0.0"
    zero_new = R(lambda c: z)
    all_eq = " and ".join(f"self.{c} == o.{c}" for c in C)
    any_ne = " or ".join(f"self.{c} != o.{c}" for c in C)
    tself = "(" + S(lambda c: f"self.{c}") + ",)"
    tother = "(" + S(lambda c: f"o.{c}") + ",)"
    mulcls = NAME if INT else NAME

    emit('''
class @N@:
    __slots__ = (@SLOTS@)
    _C = (@SLOTS@)
    _INT = @INT@
    _OTHER = None
    AXIS_X = 0''', SLOTS=", ".join(repr(c) for c in C) + ",", INT=str(INT))
    for i, c in enumerate(C):
        emit(f"    AXIS_{c.upper()} = {i}")
    # ---- constructor
    cond_ = " and ".join(f"type({c}) is {'int' if INT else 'float'}" for c in C)
    if INT:
        cond_ += " and " + " and ".join(f"-0x80000000 <= {c} <= 0x7FFFFFFF" for c in C)
    if INT:
        mixed = ""
    else:
        mixed = (f"        if " + " and ".join(f"(type({c}) is int or type({c}) is float)" for c in C) + ":\n"
                 f"            " + "; ".join(f"self.{c} = float({c})" for c in C) + "\n            return\n")
    emit('''
    def __init__(self, @ARGS@):
        if @COND@:
            @ASSIGN@
            return
@MIXED@        _vinit(@N@, self, (@CT@,))''', ARGS=", ".join(f"{c}=_NA" for c in C), COND=cond_,
         ASSIGN="; ".join(f"self.{c} = {c}" for c in C), MIXED=mixed)
    # ---- add / sub / neg / pos
    for op, py, nm in (("+", "add", "__add__"), ("-", "sub", "__sub__")):
        emit('''
    def @NM@(self, o):
        if type(o) is @N@:
            @RES@
        _bad_op('@OP@', self, o)''', NM=nm, OP=op, RES=R(lambda c: f"self.{c} {op} o.{c}"))
    emit('''
    def __neg__(self):
        @RES@

    def __pos__(self):
        return self''', RES=R(lambda c: f"-self.{c}"))
    # ---- comparisons
    emit('''
    def __eq__(self, o):
        if type(o) is @N@:
            return @EQ@
        return False

    def __ne__(self, o):
        if type(o) is @N@:
            return @NE@
        return True

    def __lt__(self, o):
        if type(o) is @N@:
            return @TS@ < @TO@
        _bad_op('<', self, o)

    def __le__(self, o):
        if type(o) is @N@:
            return @TS@ <= @TO@
        _bad_op('<=', self, o)

    def __gt__(self, o):
        if type(o) is @N@:
            return @TS@ > @TO@
        _bad_op('>', self, o)

    def __ge__(self, o):
        if type(o) is @N@:
            return @TS@ >= @TO@
        _bad_op('>=', self, o)

    def __hash__(self):
        return hash(@TS@)

    def __bool__(self):
        return @NZ@''', EQ=all_eq, NE=any_ne, TS=tself, TO=tother, NZ=" or ".join(f"self.{c} != 0" for c in C))
    # ---- index / with
    idx = "\n".join(f"        if i == {i}:\n            return self.{c}" for i, c in enumerate(C))
    emit('''
    def __getitem__(self, i):
@IDX@
        raise GDError(f"Out of bounds get index '{i}' (on base: '{self!r}')")

    def _with(self, name, v):
@WITH@
        raise GDError(f"Invalid set index '{name}' (on base: '@N@') with value of type '{_tn(v)}'")

    def _setitem(self, i, v):
@SETI@
        raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")''',
         IDX=idx,
         WITH="\n".join(f"        if name == '{c}':\n            return @N@({', '.join('v' if d == c else 'self.' + d for d in C)})".replace("@N@", NAME) for c in C),
         SETI="\n".join(f"        if i == {i}:\n            return @N@({', '.join('v' if d == c else 'self.' + d for d in C)})".replace("@N@", NAME) for i, c in enumerate(C)))
    # ---- iteration (Variant::iter_init): Vector2/2i from..to, Vector3/3i from..to step
    if n == 2:
        emit('''
    def __iter__(self):
        i = self.x
        if i < self.y:
            while i < self.y:
                yield i
                i += @ONE@''', ONE="1" if INT else "1.0")
    elif n == 3:
        emit('''
    def __iter__(self):
        i = self.x
        to = self.y
        step = self.z
        if i == to or (step <= 0 if i < to else step >= 0):
            return
        while True:
            yield i
            i += step
            if (step < 0 and i <= to) or (step > 0 and i >= to):
                return''')
    # ---- string
    if INT:
        emit('''
    def __str__(self):
        return "(" + ", ".join((@STRS@)) + ")"

    def __repr__(self):
        return "@N@(%s)" % ", ".join((@STRS@))''', STRS=", ".join(f"str(self.{c})" for c in C) + ",")
    else:
        emit('''
    def __str__(self):
        return "(" + ", ".join((@STRS@)) + ")"

    def __repr__(self):
        return "@N@(%s)" % ", ".join((@REPRS@))''', STRS=", ".join(f"fstr(self.{c})" for c in C) + ",",
             REPRS=", ".join(f"repr(self.{c})" for c in C) + ",")
    emit('''
    def var_str(self):
        """var_to_str text (VariantWriter)."""
        return "@N@(" + ", ".join((@VS@)) + ")"''', VS=", ".join(f"{'str' if INT else 'rtos_fix'}(self.{c})" for c in C) + ",")
    # ---- length etc.
    if INT:
        emit('''
    def length_squared(self):
        return @LS@

    def length(self):
        return _sqrt(float(@LS@))

    def distance_squared_to(self, o):
        return @DS@

    def distance_to(self, o):
        return _sqrt(float(@DS@))''', LS=" + ".join(f"self.{c} * self.{c}" for c in C),
             DS=" + ".join(f"(o.{c} - self.{c}) * (o.{c} - self.{c})" for c in C))
    else:
        emit('''
    def length_squared(self):
        return @LS@

    def length(self):
        return _sqrt(@LS@)

    def distance_squared_to(self, o):
        return @DS@

    def distance_to(self, o):
        return _sqrt(@DS@)

    def dot(self, o):
        return @DOT@''', LS=" + ".join(f"self.{c} * self.{c}" for c in C),
             DS=" + ".join(f"(self.{c} - o.{c}) * (self.{c} - o.{c})" for c in C) if n == 2 else
             " + ".join(f"(o.{c} - self.{c}) * (o.{c} - self.{c})" for c in C),
             DOT=" + ".join(f"self.{c} * o.{c}" for c in C))
    # ---- abs sign
    if INT:
        emit('''
    def abs(self):
        @A@

    def sign(self):
        @SG@''', A=R(lambda c: f"abs(self.{c})"), SG=R(lambda c: f"(1 if self.{c} > 0 else (-1 if self.{c} < 0 else 0))"))
    else:
        emit('''
    def abs(self):
        @A@

    def sign(self):
        @SG@

    def floor(self):
        @FL@

    def ceil(self):
        @CE@

    def round(self):
        @RO@''', A=R(lambda c: f"abs(self.{c})"), SG=R(lambda c: f"(1.0 if self.{c} > 0 else (-1.0 if self.{c} < 0 else 0.0))"),
             FL=R(lambda c: f"ffloor(self.{c})"), CE=R(lambda c: f"fceil(self.{c})"), RO=R(lambda c: f"fround(self.{c})"))
    # ---- min max clamp
    ms = "mini" if INT else "minf"
    xs = "maxi" if INT else "maxf"
    cs = "clampi" if INT else "clampf"
    emit('''
    def min(self, o):
        @MIN@

    def @MS@(self, s):
        @MINS@

    def max(self, o):
        @MAX@

    def @XS@(self, s):
        @MAXS@

    def clamp(self, lo, hi):
        @CL@

    def @CS@(self, lo, hi):
        @CLS@''', MS=ms, XS=xs, CS=cs,
         MIN=R(lambda c: f"self.{c} if self.{c} < o.{c} else o.{c}"),
         MINS=R(lambda c: f"self.{c} if self.{c} < s else s"),
         MAX=R(lambda c: f"self.{c} if self.{c} > o.{c} else o.{c}"),
         MAXS=R(lambda c: f"self.{c} if self.{c} > s else s"),
         CL=R(lambda c: f"lo.{c} if self.{c} < lo.{c} else (hi.{c} if self.{c} > hi.{c} else self.{c})"),
         CLS=R(lambda c: f"lo if self.{c} < lo else (hi if self.{c} > hi else self.{c})"))
    # ---- axis index
    if n == 2:
        emit('''
    def min_axis_index(self):
        return 0 if self.x < self.y else 1

    def max_axis_index(self):
        return 1 if self.x < self.y else 0''')
    elif n == 3:
        emit('''
    def min_axis_index(self):
        x = self.x; y = self.y; z = self.z
        return (0 if x < z else 2) if x < y else (1 if y < z else 2)

    def max_axis_index(self):
        x = self.x; y = self.y; z = self.z
        return (2 if y < z else 1) if x < y else (2 if x < z else 0)''')
    else:
        emit('''
    def min_axis_index(self):
        idx = 0
        val = self.x
        for i in (1, 2, 3):
            v = self[i]
            if v <= val:
                idx = i
                val = v
        return idx

    def max_axis_index(self):
        idx = 0
        val = self.x
        for i in (1, 2, 3):
            v = self[i]
            if v > val:
                idx = i
                val = v
        return idx''')
    # ---- snapped
    if INT:
        emit('''
    def snapped(self, step):
        @SN@

    def snappedi(self, step):
        @SNS@''', SN=R(lambda c: f"_isnap(self.{c}, step.{c})"), SNS=R(lambda c: f"_isnap(self.{c}, step)"))
    else:
        emit('''
    def snapped(self, step):
        @SN@

    def snappedf(self, step):
        @SNS@

    def posmod(self, m):
        @PM@

    def posmodv(self, m):
        @PMV@''', SN=R(lambda c: f"fsnapped(self.{c}, step.{c})"), SNS=R(lambda c: f"fsnapped(self.{c}, step)"),
             PM=R(lambda c: f"fposmod(self.{c}, m)"), PMV=R(lambda c: f"fposmod(self.{c}, m.{c})"))
    # ---- operators with scalars / other
    if INT:
        # * : Vector (int), int -> same type; float -> float vector. / and % with integer semantics.
        emit('''
    def __mul__(self, o):
        t = type(o)
        if t is @N@:
            @MV@
        if t is int:
            @MS@
        if t is float:
            @MF@
        _bad_op('*', self, o)

    def __rmul__(self, o):
        t = type(o)
        if t is int:
            @MS@
        if t is float:
            @MF@
        _bad_op('*', o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is @N@:
            if @ZV@:
                raise GDError("Division by zero error in operator '/'.")
            @DV@
        if t is int:
            if o == 0:
                raise GDError("Division by zero error in operator '/'.")
            @DS@
        if t is float:
            if o == 0:
                raise GDError("Division by zero error in operator '/'.")
            @DF@
        _bad_op('/', self, o)

    def __mod__(self, o):
        t = type(o)
        if t is @N@:
            if @ZV@:
                raise GDError("Modulo by zero error in operator '%'.")
            @MDV@
        if t is int:
            if o == 0:
                raise GDError("Modulo by zero error in operator '%'.")
            @MDS@
        _bad_op('%', self, o)''',
             MV=R(lambda c: f"self.{c} * o.{c}"), MS=R(lambda c: f"self.{c} * o"),
             MF=R(lambda c: f"self.{c} * o", FNAME),
             ZV=" or ".join(f"o.{c} == 0" for c in C),
             DV=R(lambda c: f"_idiv(self.{c}, o.{c})"), DS=R(lambda c: f"_idiv(self.{c}, o)"),
             DF=R(lambda c: f"self.{c} / o", FNAME),
             MDV=R(lambda c: f"_imod(self.{c}, o.{c})"), MDS=R(lambda c: f"_imod(self.{c}, o)"))
    else:
        emit('''
    def __mul__(self, o):
        t = type(o)
        if t is @N@:
            @MV@
        if t is float or t is int:
            @MS@
        return self._mul_other(o)

    def __rmul__(self, o):
        t = type(o)
        if t is float or t is int:
            @MS2@
        _bad_op('*', o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is float or t is int:
            if o != 0:
                @DS@
            @DS0@
        if t is @N@:
            @DV@
        _bad_op('/', self, o)''',
             MV=R(lambda c: f"self.{c} * o.{c}"), MS=R(lambda c: f"self.{c} * o"), MS2=R(lambda c: f"o * self.{c}"),
             DS=R(lambda c: f"self.{c} / o"), DS0=R(lambda c: f"fdiv(self.{c}, o)"),
             DV=R(lambda c: f"fdiv(self.{c}, o.{c})"))
    # reflected + - / for nicer errors
    emit('''
    def __radd__(self, o):
        _bad_op('+', o, self)

    def __rsub__(self, o):
        _bad_op('-', o, self)

    def __rtruediv__(self, o):
        _bad_op('/', o, self)''')
    # ---- float-only math
    if not INT:
        emit('''
    def inverse(self):
        @INV@

    def is_finite(self):
        return @FIN@

    def is_zero_approx(self):
        return @ZA@

    def is_equal_approx(self, o):
        return @EA@

    def is_normalized(self):
        l = @LS@
        return l == 1.0 or abs(l - 1.0) < UNIT_EPSILON

    def normalized(self):
        @LOCALS@
        l = @LS2@
        if l - l == 0.0 and l != 0.0:
            l = _sqrt(l)
            @NORM@
        @ZERO@

    def lerp(self, to, w):
        @LERP@

    def direction_to(self, to):
        return @N@(@DIFF@).normalized()

    def cubic_interpolate(self, b, pre, post, w):
        @CUB@

    def cubic_interpolate_in_time(self, b, pre, post, w, b_t, pre_t, post_t):
        @CUBT@''',
             INV=R(lambda c: f"fdiv(1.0, self.{c})"),
             FIN=" and ".join(f"is_finite(self.{c})" for c in C),
             ZA=" and ".join(f"abs(self.{c}) < CMP_EPSILON" for c in C),
             EA=" and ".join(f"is_equal_approx(self.{c}, o.{c})" for c in C),
             LS=" + ".join(f"self.{c} * self.{c}" for c in C),
             LOCALS="; ".join(f"{c} = self.{c}" for c in C),
             LS2=" + ".join(f"{c} * {c}" for c in C),
             NORM=R(lambda c: f"{c} / l"), ZERO=zero_new,
             LERP=R(lambda c: f"self.{c} + (to.{c} - self.{c}) * w"),
             DIFF=", ".join(f"to.{c} - self.{c}" for c in C),
             CUB=R(lambda c: f"cubic_interpolate(self.{c}, b.{c}, pre.{c}, post.{c}, w)"),
             CUBT=R(lambda c: f"cubic_interpolate_in_time(self.{c}, b.{c}, pre.{c}, post.{c}, w, b_t, pre_t, post_t)"))
        if n <= 3:
            emit('''
    def bezier_interpolate(self, c1, c2, end, t):
        @BI@

    def bezier_derivative(self, c1, c2, end, t):
        @BD@

    def limit_length(self, length=1.0):
        l = self.length()
        if l > 0 and length < l:
            @LIM@
        return self

    def move_toward(self, to, delta):
        vd = to - self
        l = vd.length()
        if l <= delta or l < CMP_EPSILON:
            return to
        return self + vd / l * delta

    def project(self, b):
        return b * fdiv(self.dot(b), b.length_squared())

    def reflect(self, n):
        _chk_normal(n)
        return 2.0 * n * self.dot(n) - self

    def bounce(self, n):
        return -self.reflect(n)

    def slide(self, n):
        _chk_normal(n)
        return self - n * self.dot(n)''',
                 BI=R(lambda c: f"bezier_interpolate(self.{c}, c1.{c}, c2.{c}, end.{c}, t)"),
                 BD=R(lambda c: f"bezier_derivative(self.{c}, c1.{c}, c2.{c}, end.{c}, t)"),
                 LIM=R(lambda c: f"self.{c} / l * length"))
    return "\n".join(L) + "\n"


def _isnap(v, step):
    """Math::snapped for ints (computed in double, result truncated to int)."""
    if step != 0:
        return int(_m.floor(v / step + 0.5) * step)
    return v


def _idiv(a, b):
    """C++ int division (truncate toward zero) with Math::division_no_overflow."""
    if b == -1:
        return -a
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _imod(a, b):
    """C++ int remainder (sign of dividend) with Math::modulo_no_overflow."""
    if b == -1:
        return 0
    r = abs(a) % abs(b)
    return -r if a < 0 else r


_vecns = globals()
for _n in (2, 3, 4):
    for _int in (False, True):
        _name = (_INT_VEC if _int else _FLOAT_VEC)[_n]
        _other = (_FLOAT_VEC if _int else _INT_VEC)[_n]
        _src = _vec_src(_name, _n, _int, _other, _FLOAT_VEC[_n], _INT_VEC[_n])
        exec(compile(_src, f"<gdrt.vec.{_name}>", "exec"), _vecns)
for _n in (2, 3, 4):
    for _cn in (_FLOAT_VEC[_n], _INT_VEC[_n]):
        _vecns[_cn].__abs__ = _vecns[_cn].abs  # Python abs(v) == v.abs() (GDScript abs() accepts vectors)
    _vecns[_FLOAT_VEC[_n]]._OTHER = _vecns[_INT_VEC[_n]]
    _vecns[_INT_VEC[_n]]._OTHER = _vecns[_FLOAT_VEC[_n]]
    VALUE_CLASSES.append(_vecns[_FLOAT_VEC[_n]])
    VALUE_CLASSES.append(_vecns[_INT_VEC[_n]])
del _n, _int, _name, _other, _src, _cn


# ---------------------------------------------------------------------------------------------------------------------
# hand written parts of the vectors
# ---------------------------------------------------------------------------------------------------------------------
def _attach(cls, static=False, name=None):
    def deco(fn):
        setattr(cls, name or fn.__name__, staticmethod(fn) if static else fn)
        return fn
    return deco


Vector2 = _vecns["Vector2"]
Vector3 = _vecns["Vector3"]
Vector4 = _vecns["Vector4"]
Vector2i = _vecns["Vector2i"]
Vector3i = _vecns["Vector3i"]
Vector4i = _vecns["Vector4i"]


def _mk2(x, y):
    r = _new(Vector2)
    r.x = x
    r.y = y
    return r


def _mk3(x, y, z):
    r = _new(Vector3)
    r.x = x
    r.y = y
    r.z = z
    return r


# ---- Vector2
@_attach(Vector2)
def angle(self):
    return _atan2(self.y, self.x)


@_attach(Vector2, static=True)
def from_angle(a):
    return _mk2(_cos(a), _sin(a))


@_attach(Vector2)
def cross(self, o):
    return self.x * o.y - self.y * o.x


@_attach(Vector2)
def angle_to(self, o):
    return _atan2(self.x * o.y - self.y * o.x, self.x * o.x + self.y * o.y)


@_attach(Vector2)
def angle_to_point(self, o):
    return _atan2(o.y - self.y, o.x - self.x)


@_attach(Vector2)
def aspect(self):
    return fdiv(self.x, self.y)


@_attach(Vector2)
def orthogonal(self):
    return _mk2(self.y, -self.x)


@_attach(Vector2)
def rotated(self, by):
    s = _sin(by)
    c = _cos(by)
    return _mk2(self.x * c - self.y * s, self.x * s + self.y * c)


@_attach(Vector2)
def slerp(self, to, w):
    sl = self.x * self.x + self.y * self.y
    el = to.x * to.x + to.y * to.y
    if sl == 0.0 or el == 0.0:
        return self.lerp(to, w)
    start = _sqrt(sl)
    result = lerpf(start, _sqrt(el), w)
    ang = self.angle_to(to)
    return self.rotated(ang * w) * (result / start)


@_attach(Vector2)
def _mul_other(self, o):
    if type(o) is _X().Transform2D:
        return o.xform_inv(self)
    _bad_op("*", self, o)


# ---- Vector3
@_attach(Vector3)
def cross(self, o):
    return _mk3(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)


@_attach(Vector3)
def angle_to(self, o):
    cx = self.y * o.z - self.z * o.y
    cy = self.z * o.x - self.x * o.z
    cz = self.x * o.y - self.y * o.x
    return _atan2(_sqrt(cx * cx + cy * cy + cz * cz), self.x * o.x + self.y * o.y + self.z * o.z)


@_attach(Vector3)
def signed_angle_to(self, o, axis):
    cx = self.y * o.z - self.z * o.y
    cy = self.z * o.x - self.x * o.z
    cz = self.x * o.y - self.y * o.x
    ua = _atan2(_sqrt(cx * cx + cy * cy + cz * cz), self.x * o.x + self.y * o.y + self.z * o.z)
    sign = cx * axis.x + cy * axis.y + cz * axis.z
    return -ua if sign < 0 else ua


@_attach(Vector3)
def rotated(self, axis, angle):
    """Basis(axis, angle).xform(self); axis must be normalized (MATH_CHECKS)."""
    if not axis.is_normalized():
        raise GDError(f"The axis Vector3 {axis} must be normalized.")
    ax = axis.x
    ay = axis.y
    az = axis.z
    c = _cos(angle)
    s = _sin(angle)
    t = 1.0 - c
    r00 = ax * ax + c * (1.0 - ax * ax)
    r11 = ay * ay + c * (1.0 - ay * ay)
    r22 = az * az + c * (1.0 - az * az)
    xyzt = ax * ay * t
    zyxs = az * s
    r01 = xyzt - zyxs
    r10 = xyzt + zyxs
    xyzt = ax * az * t
    zyxs = ay * s
    r02 = xyzt + zyxs
    r20 = xyzt - zyxs
    xyzt = ay * az * t
    zyxs = ax * s
    r12 = xyzt - zyxs
    r21 = xyzt + zyxs
    x = self.x
    y = self.y
    z = self.z
    return _mk3(r00 * x + r01 * y + r02 * z, r10 * x + r11 * y + r12 * z, r20 * x + r21 * y + r22 * z)


@_attach(Vector3)
def slerp(self, to, w):
    sl = self.length_squared()
    el = to.length_squared()
    if sl == 0.0 or el == 0.0:
        return self.lerp(to, w)
    axis = self.cross(to)
    als = axis.length_squared()
    if als == 0.0:
        return self.lerp(to, w)
    axis = axis / _sqrt(als)
    start = _sqrt(sl)
    result = lerpf(start, _sqrt(el), w)
    ang = self.angle_to(to)
    return self.rotated(axis, ang * w) * (result / start)


@_attach(Vector3)
def octahedron_encode(self):
    s = abs(self.x) + abs(self.y) + abs(self.z)
    nx = fdiv(self.x, s)
    ny = fdiv(self.y, s)
    nz = fdiv(self.z, s)
    if nz >= 0.0:
        ox = nx
        oy = ny
    else:
        ox = (1.0 - abs(ny)) * (1.0 if nx >= 0.0 else -1.0)
        oy = (1.0 - abs(nx)) * (1.0 if ny >= 0.0 else -1.0)
    return _mk2(ox * 0.5 + 0.5, oy * 0.5 + 0.5)


@_attach(Vector3, static=True)
def octahedron_decode(uv):
    fx = uv.x * 2.0 - 1.0
    fy = uv.y * 2.0 - 1.0
    nz = 1.0 - abs(fx) - abs(fy)
    t = clampf(-nz, 0.0, 1.0)
    nx = fx + (-t if fx >= 0 else t)
    ny = fy + (-t if fy >= 0 else t)
    return _mk3(nx, ny, nz).normalized()


@_attach(Vector3)
def outer(self, o):
    return _X().Basis._from_rows(self.x * o.x, self.x * o.y, self.x * o.z,
                                 self.y * o.x, self.y * o.y, self.y * o.z,
                                 self.z * o.x, self.z * o.y, self.z * o.z)


@_attach(Vector3)
def _mul_other(self, o):
    X = _X()
    t = type(o)
    if t is X.Basis or t is X.Quaternion or t is X.Transform3D:
        return o.xform_inv(self)
    _bad_op("*", self, o)


@_attach(Vector4)
def _mul_other(self, o):
    if type(o) is _X().Projection:
        return o.xform_inv(self)
    _bad_op("*", self, o)


@_attach(Vector2i)
def aspect(self):
    return fdiv(float(self.x), float(self.y))


def _setconsts(cls, **kw):
    for k, v in kw.items():
        setattr(cls, k, v)


_setconsts(Vector2, ZERO=Vector2(0.0, 0.0), ONE=Vector2(1.0, 1.0), INF=Vector2(INF, INF),
           LEFT=Vector2(-1.0, 0.0), RIGHT=Vector2(1.0, 0.0), UP=Vector2(0.0, -1.0), DOWN=Vector2(0.0, 1.0))
_setconsts(Vector2i, ZERO=Vector2i(0, 0), ONE=Vector2i(1, 1), MIN=Vector2i(-0x80000000, -0x80000000),
           MAX=Vector2i(0x7FFFFFFF, 0x7FFFFFFF), LEFT=Vector2i(-1, 0), RIGHT=Vector2i(1, 0), UP=Vector2i(0, -1),
           DOWN=Vector2i(0, 1))
_setconsts(Vector3, ZERO=Vector3(0.0, 0.0, 0.0), ONE=Vector3(1.0, 1.0, 1.0), INF=Vector3(INF, INF, INF),
           LEFT=Vector3(-1.0, 0.0, 0.0), RIGHT=Vector3(1.0, 0.0, 0.0), UP=Vector3(0.0, 1.0, 0.0),
           DOWN=Vector3(0.0, -1.0, 0.0), FORWARD=Vector3(0.0, 0.0, -1.0), BACK=Vector3(0.0, 0.0, 1.0),
           MODEL_LEFT=Vector3(1.0, 0.0, 0.0), MODEL_RIGHT=Vector3(-1.0, 0.0, 0.0), MODEL_TOP=Vector3(0.0, 1.0, 0.0),
           MODEL_BOTTOM=Vector3(0.0, -1.0, 0.0), MODEL_FRONT=Vector3(0.0, 0.0, 1.0), MODEL_REAR=Vector3(0.0, 0.0, -1.0))
_setconsts(Vector3i, ZERO=Vector3i(0, 0, 0), ONE=Vector3i(1, 1, 1), MIN=Vector3i(-0x80000000, -0x80000000, -0x80000000),
           MAX=Vector3i(0x7FFFFFFF, 0x7FFFFFFF, 0x7FFFFFFF), LEFT=Vector3i(-1, 0, 0), RIGHT=Vector3i(1, 0, 0),
           UP=Vector3i(0, 1, 0), DOWN=Vector3i(0, -1, 0), FORWARD=Vector3i(0, 0, -1), BACK=Vector3i(0, 0, 1))
_setconsts(Vector4, ZERO=Vector4(0.0, 0.0, 0.0, 0.0), ONE=Vector4(1.0, 1.0, 1.0, 1.0), INF=Vector4(INF, INF, INF, INF))
_setconsts(Vector4i, ZERO=Vector4i(0, 0, 0, 0), ONE=Vector4i(1, 1, 1, 1),
           MIN=Vector4i(-0x80000000, -0x80000000, -0x80000000, -0x80000000),
           MAX=Vector4i(0x7FFFFFFF, 0x7FFFFFFF, 0x7FFFFFFF, 0x7FFFFFFF))


# ---------------------------------------------------------------------------------------------------------------------
# Rect2, Rect2i
# ---------------------------------------------------------------------------------------------------------------------
def _neg_size_err(what: str, fn: str, abs_name: str = None):
    raise GDError(f"{what} size is negative, this is not supported. Use {what}.abs() to get {'an' if what == 'AABB' else 'a'} {what} with a positive size.")


class Rect2:
    __slots__ = ("position", "size")
    _V = Vector2

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        if type(a) is Vector2 and type(b) is Vector2 and c is _NA:
            self.position = a
            self.size = b
            return
        if a is _NA:
            self.position = Vector2(0.0, 0.0)
            self.size = Vector2(0.0, 0.0)
            return
        if b is _NA:
            if type(a) is Rect2:
                self.position = a.position
                self.size = a.size
                return
            if type(a) is Rect2i:
                self.position = Vector2(a.position)
                self.size = Vector2(a.size)
                return
        elif c is _NA:
            pass
        elif d is not _NA:
            self.position = Vector2(_toflt(a), _toflt(b))
            self.size = Vector2(_toflt(c), _toflt(d))
            return
        raise GDError("Invalid call. Nonexistent constructor 'Rect2(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    # -- members
    @property
    def end(self):
        return self.position + self.size

    def _with(self, name, v):
        if name == "position":
            return Rect2(_chkv(v, Vector2, "position"), self.size)
        if name == "size":
            return Rect2(self.position, _chkv(v, Vector2, "size"))
        if name == "end":
            return Rect2(self.position, _chkv(v, Vector2, "end") - self.position)
        raise GDError(f"Invalid set index '{name}' (on base: 'Rect2') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is Rect2 and self.position == o.position and self.size == o.size

    def __ne__(self, o):
        return not (type(o) is Rect2 and self.position == o.position and self.size == o.size)

    def __hash__(self):
        return hash((self.position, self.size))

    def __bool__(self):
        return bool(self.position) or bool(self.size)

    def __mul__(self, o):
        if type(o) is _X().Transform2D:
            return o.xform_inv(self)
        _bad_op("*", self, o)

    def __str__(self):
        return f"[P: {self.position}, S: {self.size}]"

    def __repr__(self):
        return f"Rect2({self.position!r}, {self.size!r})"

    def var_str(self):
        return f"Rect2({rtos_fix(self.position.x)}, {rtos_fix(self.position.y)}, {rtos_fix(self.size.x)}, {rtos_fix(self.size.y)})"

    def _neg(self):
        s = self.size
        if s.x < 0 or s.y < 0:
            _neg_size_err("Rect2", "")

    # -- methods
    def abs(self):
        return Rect2(self.position + self.size.minf(0.0), self.size.abs())

    def get_area(self):
        return self.size.x * self.size.y

    def get_center(self):
        return self.position + self.size * 0.5

    def has_area(self):
        return self.size.x > 0.0 and self.size.y > 0.0

    def has_point(self, p):
        pos = self.position
        s = self.size
        if s.x < 0 or s.y < 0:
            _neg_size_err("Rect2", "")
        if p.x < pos.x or p.y < pos.y:
            return False
        if p.x >= pos.x + s.x or p.y >= pos.y + s.y:
            return False
        return True

    def encloses(self, b):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2", "")
        p = self.position
        bp = b.position
        return (bp.x >= p.x and bp.y >= p.y and bp.x + bs.x <= p.x + s.x and bp.y + bs.y <= p.y + s.y)

    def intersects(self, b, include_borders=False):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2", "")
        p = self.position
        bp = b.position
        if include_borders:
            if p.x > bp.x + bs.x or p.x + s.x < bp.x or p.y > bp.y + bs.y or p.y + s.y < bp.y:
                return False
        else:
            if p.x >= bp.x + bs.x or p.x + s.x <= bp.x or p.y >= bp.y + bs.y or p.y + s.y <= bp.y:
                return False
        return True

    def intersection(self, b):
        if not self.intersects(b):
            return Rect2()
        pos = b.position.max(self.position)
        end = (b.position + b.size).min(self.position + self.size)
        return Rect2(pos, end - pos)

    def merge(self, b):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2", "")
        pos = b.position.min(self.position)
        end = (b.position + bs).max(self.position + s)
        return Rect2(pos, end - pos)

    def expand(self, to):
        s = self.size
        if s.x < 0 or s.y < 0:
            _neg_size_err("Rect2", "")
        begin = self.position
        end = begin + s
        bx = to.x if to.x < begin.x else begin.x
        by = to.y if to.y < begin.y else begin.y
        ex = to.x if to.x > end.x else end.x
        ey = to.y if to.y > end.y else end.y
        return Rect2(Vector2(bx, by), Vector2(ex - bx, ey - by))

    def grow(self, amount):
        p = self.position
        s = self.size
        return Rect2(Vector2(p.x - amount, p.y - amount), Vector2(s.x + amount * 2, s.y + amount * 2))

    def grow_individual(self, left, top, right, bottom):
        p = self.position
        s = self.size
        return Rect2(Vector2(p.x - left, p.y - top), Vector2(s.x + left + right, s.y + top + bottom))

    def grow_side(self, side, amount):
        if side < 0 or side > 3:
            raise GDError(f"Invalid argument for 'grow_side': side must be in 0..3 (is {side}).")
        return self.grow_individual(amount if side == 0 else 0, amount if side == 1 else 0,
                                    amount if side == 2 else 0, amount if side == 3 else 0)

    def get_support(self, direction):
        p = self.position
        s = self.size
        return Vector2(p.x + s.x if direction.x > 0.0 else p.x, p.y + s.y if direction.y > 0.0 else p.y)

    def is_equal_approx(self, r):
        return self.position.is_equal_approx(r.position) and self.size.is_equal_approx(r.size)

    def is_finite(self):
        return self.position.is_finite() and self.size.is_finite()


def _chkv(v, cls, what):
    if type(v) is not cls:
        raise GDError(f"Invalid set index '{what}' with value of type '{_tn(v)}' (expected {cls.__name__}).")
    return v


class Rect2i:
    __slots__ = ("position", "size")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        if type(a) is Vector2i and type(b) is Vector2i and c is _NA:
            self.position = a
            self.size = b
            return
        if a is _NA:
            self.position = Vector2i(0, 0)
            self.size = Vector2i(0, 0)
            return
        if b is _NA:
            if type(a) is Rect2i:
                self.position = a.position
                self.size = a.size
                return
            if type(a) is Rect2:
                self.position = Vector2i(a.position)
                self.size = Vector2i(a.size)
                return
        elif c is _NA:
            pass
        elif d is not _NA and all(type(v) is int for v in (a, b, c, d)):
            self.position = Vector2i(a, b)
            self.size = Vector2i(c, d)
            return
        raise GDError("Invalid call. Nonexistent constructor 'Rect2i(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    @property
    def end(self):
        return self.position + self.size

    def _with(self, name, v):
        if name == "position":
            return Rect2i(_chkv(v, Vector2i, "position"), self.size)
        if name == "size":
            return Rect2i(self.position, _chkv(v, Vector2i, "size"))
        if name == "end":
            return Rect2i(self.position, _chkv(v, Vector2i, "end") - self.position)
        raise GDError(f"Invalid set index '{name}' (on base: 'Rect2i') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is Rect2i and self.position == o.position and self.size == o.size

    def __ne__(self, o):
        return not (type(o) is Rect2i and self.position == o.position and self.size == o.size)

    def __hash__(self):
        return hash((self.position, self.size))

    def __bool__(self):
        return bool(self.position) or bool(self.size)

    def __str__(self):
        return f"[P: {self.position}, S: {self.size}]"

    def __repr__(self):
        return f"Rect2i({self.position!r}, {self.size!r})"

    def var_str(self):
        return f"Rect2i({self.position.x}, {self.position.y}, {self.size.x}, {self.size.y})"

    def abs(self):
        return Rect2i(self.position + self.size.mini(0), self.size.abs())

    def get_area(self):
        return self.size.x * self.size.y

    def get_center(self):
        return self.position + self.size / 2

    def has_area(self):
        return self.size.x > 0 and self.size.y > 0

    def has_point(self, p):
        pos = self.position
        s = self.size
        if s.x < 0 or s.y < 0:
            _neg_size_err("Rect2i", "")
        return not (p.x < pos.x or p.y < pos.y or p.x >= pos.x + s.x or p.y >= pos.y + s.y)

    def encloses(self, b):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2i", "")
        p = self.position
        bp = b.position
        return (bp.x >= p.x and bp.y >= p.y and bp.x + bs.x <= p.x + s.x and bp.y + bs.y <= p.y + s.y)

    def intersects(self, b):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2i", "")
        p = self.position
        bp = b.position
        return not (p.x >= bp.x + bs.x or p.x + s.x <= bp.x or p.y >= bp.y + bs.y or p.y + s.y <= bp.y)

    def intersection(self, b):
        if not self.intersects(b):
            return Rect2i()
        pos = b.position.max(self.position)
        end = (b.position + b.size).min(self.position + self.size)
        return Rect2i(pos, end - pos)

    def merge(self, b):
        s = self.size
        bs = b.size
        if s.x < 0 or s.y < 0 or bs.x < 0 or bs.y < 0:
            _neg_size_err("Rect2i", "")
        pos = b.position.min(self.position)
        end = (b.position + bs).max(self.position + s)
        return Rect2i(pos, end - pos)

    def expand(self, to):
        s = self.size
        if s.x < 0 or s.y < 0:
            _neg_size_err("Rect2i", "")
        begin = self.position
        end = begin + s
        bx = to.x if to.x < begin.x else begin.x
        by = to.y if to.y < begin.y else begin.y
        ex = to.x if to.x > end.x else end.x
        ey = to.y if to.y > end.y else end.y
        return Rect2i(Vector2i(bx, by), Vector2i(ex - bx, ey - by))

    def grow(self, amount):
        p = self.position
        s = self.size
        return Rect2i(Vector2i(p.x - amount, p.y - amount), Vector2i(s.x + amount * 2, s.y + amount * 2))

    def grow_individual(self, left, top, right, bottom):
        p = self.position
        s = self.size
        return Rect2i(Vector2i(p.x - left, p.y - top), Vector2i(s.x + left + right, s.y + top + bottom))

    def grow_side(self, side, amount):
        if side < 0 or side > 3:
            raise GDError(f"Invalid argument for 'grow_side': side must be in 0..3 (is {side}).")
        return self.grow_individual(amount if side == 0 else 0, amount if side == 1 else 0,
                                    amount if side == 2 else 0, amount if side == 3 else 0)


VALUE_CLASSES.extend([Rect2, Rect2i])


# ---------------------------------------------------------------------------------------------------------------------
# AABB
# ---------------------------------------------------------------------------------------------------------------------
class AABB:
    __slots__ = ("position", "size")

    def __init__(self, a=_NA, b=_NA):
        if type(a) is Vector3 and type(b) is Vector3:
            self.position = a
            self.size = b
            return
        if a is _NA:
            self.position = Vector3(0.0, 0.0, 0.0)
            self.size = Vector3(0.0, 0.0, 0.0)
            return
        if b is _NA and type(a) is AABB:
            self.position = a.position
            self.size = a.size
            return
        raise GDError("Invalid call. Nonexistent constructor 'AABB(%s)'." % ", ".join(_tn(v) for v in (a, b) if v is not _NA))

    @property
    def end(self):
        return self.position + self.size

    def _with(self, name, v):
        if name == "position":
            return AABB(_chkv(v, Vector3, "position"), self.size)
        if name == "size":
            return AABB(self.position, _chkv(v, Vector3, "size"))
        if name == "end":
            return AABB(self.position, _chkv(v, Vector3, "end") - self.position)
        raise GDError(f"Invalid set index '{name}' (on base: 'AABB') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is AABB and self.position == o.position and self.size == o.size

    def __ne__(self, o):
        return not (type(o) is AABB and self.position == o.position and self.size == o.size)

    def __hash__(self):
        return hash((self.position, self.size))

    def __bool__(self):
        return bool(self.position) or bool(self.size)

    def __mul__(self, o):
        if type(o) is _X().Transform3D:
            return o.xform_inv(self)
        _bad_op("*", self, o)

    def __str__(self):
        return f"[P: {self.position}, S: {self.size}]"

    def __repr__(self):
        return f"AABB({self.position!r}, {self.size!r})"

    def var_str(self):
        p = self.position
        s = self.size
        return f"AABB({rtos_fix(p.x)}, {rtos_fix(p.y)}, {rtos_fix(p.z)}, {rtos_fix(s.x)}, {rtos_fix(s.y)}, {rtos_fix(s.z)})"

    def _chk(self, *others):
        for a in (self,) + others:
            s = a.size
            if s.x < 0 or s.y < 0 or s.z < 0:
                _neg_size_err("AABB", "")

    def abs(self):
        return AABB(self.position + self.size.minf(0.0), self.size.abs())

    def get_volume(self):
        s = self.size
        return s.x * s.y * s.z

    def has_volume(self):
        s = self.size
        return s.x > 0.0 and s.y > 0.0 and s.z > 0.0

    def has_surface(self):
        s = self.size
        return s.x > 0.0 or s.y > 0.0 or s.z > 0.0

    def get_center(self):
        return self.position + self.size * 0.5

    def get_endpoint(self, idx):
        p = self.position
        s = self.size
        if idx == 0:
            return Vector3(p.x, p.y, p.z)
        if idx == 1:
            return Vector3(p.x, p.y, p.z + s.z)
        if idx == 2:
            return Vector3(p.x, p.y + s.y, p.z)
        if idx == 3:
            return Vector3(p.x, p.y + s.y, p.z + s.z)
        if idx == 4:
            return Vector3(p.x + s.x, p.y, p.z)
        if idx == 5:
            return Vector3(p.x + s.x, p.y, p.z + s.z)
        if idx == 6:
            return Vector3(p.x + s.x, p.y + s.y, p.z)
        if idx == 7:
            return Vector3(p.x + s.x, p.y + s.y, p.z + s.z)
        raise GDError("Condition \"get_endpoint\" failed: index out of range (0..7).")

    def get_longest_axis(self):
        s = self.size
        axis = Vector3(1.0, 0.0, 0.0)
        m = s.x
        if s.y > m:
            axis = Vector3(0.0, 1.0, 0.0)
            m = s.y
        if s.z > m:
            axis = Vector3(0.0, 0.0, 1.0)
        return axis

    def get_longest_axis_index(self):
        s = self.size
        axis = 0
        m = s.x
        if s.y > m:
            axis = 1
            m = s.y
        if s.z > m:
            axis = 2
        return axis

    def get_longest_axis_size(self):
        s = self.size
        m = s.x
        if s.y > m:
            m = s.y
        if s.z > m:
            m = s.z
        return m

    def get_shortest_axis(self):
        s = self.size
        axis = Vector3(1.0, 0.0, 0.0)
        m = s.x
        if s.y < m:
            axis = Vector3(0.0, 1.0, 0.0)
            m = s.y
        if s.z < m:
            axis = Vector3(0.0, 0.0, 1.0)
        return axis

    def get_shortest_axis_index(self):
        s = self.size
        axis = 0
        m = s.x
        if s.y < m:
            axis = 1
            m = s.y
        if s.z < m:
            axis = 2
        return axis

    def get_shortest_axis_size(self):
        s = self.size
        m = s.x
        if s.y < m:
            m = s.y
        if s.z < m:
            m = s.z
        return m

    def get_support(self, direction):
        p = self.position
        s = self.size
        return Vector3(p.x + s.x if direction.x > 0.0 else p.x, p.y + s.y if direction.y > 0.0 else p.y,
                       p.z + s.z if direction.z > 0.0 else p.z)

    def grow(self, by):
        p = self.position
        s = self.size
        return AABB(Vector3(p.x - by, p.y - by, p.z - by), Vector3(s.x + 2.0 * by, s.y + 2.0 * by, s.z + 2.0 * by))

    def has_point(self, pt):
        self._chk()
        p = self.position
        s = self.size
        if pt.x < p.x or pt.y < p.y or pt.z < p.z:
            return False
        if pt.x > p.x + s.x or pt.y > p.y + s.y or pt.z > p.z + s.z:
            return False
        return True

    def encloses(self, b):
        self._chk(b)
        smin = self.position
        smax = smin + self.size
        dmin = b.position
        dmax = dmin + b.size
        return (smin.x <= dmin.x and smax.x >= dmax.x and smin.y <= dmin.y and smax.y >= dmax.y
                and smin.z <= dmin.z and smax.z >= dmax.z)

    def intersects(self, b):
        self._chk(b)
        p = self.position
        s = self.size
        bp = b.position
        bs = b.size
        if p.x >= bp.x + bs.x or p.x + s.x <= bp.x:
            return False
        if p.y >= bp.y + bs.y or p.y + s.y <= bp.y:
            return False
        if p.z >= bp.z + bs.z or p.z + s.z <= bp.z:
            return False
        return True

    def intersection(self, b):
        self._chk(b)
        smin = self.position
        smax = smin + self.size
        dmin = b.position
        dmax = dmin + b.size
        if smin.x > dmax.x or smax.x < dmin.x:
            return AABB()
        mnx = smin.x if smin.x > dmin.x else dmin.x
        mxx = smax.x if smax.x < dmax.x else dmax.x
        if smin.y > dmax.y or smax.y < dmin.y:
            return AABB()
        mny = smin.y if smin.y > dmin.y else dmin.y
        mxy = smax.y if smax.y < dmax.y else dmax.y
        if smin.z > dmax.z or smax.z < dmin.z:
            return AABB()
        mnz = smin.z if smin.z > dmin.z else dmin.z
        mxz = smax.z if smax.z < dmax.z else dmax.z
        return AABB(Vector3(mnx, mny, mnz), Vector3(mxx - mnx, mxy - mny, mxz - mnz))

    def merge(self, b):
        self._chk(b)
        b1 = self.position
        b2 = b.position
        e1 = self.size + b1
        e2 = b.size + b2
        mn = Vector3(b1.x if b1.x < b2.x else b2.x, b1.y if b1.y < b2.y else b2.y, b1.z if b1.z < b2.z else b2.z)
        mx = Vector3(e1.x if e1.x > e2.x else e2.x, e1.y if e1.y > e2.y else e2.y, e1.z if e1.z > e2.z else e2.z)
        return AABB(mn, mx - mn)

    def expand(self, to):
        self._chk()
        begin = self.position
        end = begin + self.size
        bx = to.x if to.x < begin.x else begin.x
        by = to.y if to.y < begin.y else begin.y
        bz = to.z if to.z < begin.z else begin.z
        ex = to.x if to.x > end.x else end.x
        ey = to.y if to.y > end.y else end.y
        ez = to.z if to.z > end.z else end.z
        return AABB(Vector3(bx, by, bz), Vector3(ex - bx, ey - by, ez - bz))

    def intersects_plane(self, plane):
        over = False
        under = False
        for i in range(8):
            if plane.distance_to(self.get_endpoint(i)) > 0:
                over = True
            else:
                under = True
        return under and over

    def intersects_segment(self, frm, to):
        """Variant: the first intersection point or null."""
        self._chk()
        mn = 0.0
        mx = 1.0
        axis = 0
        p = self.position
        s = self.size
        for i in range(3):
            seg_from = frm[i]
            seg_to = to[i]
            box_begin = p[i]
            box_end = box_begin + s[i]
            if seg_from < seg_to:
                if seg_from > box_end or seg_to < box_begin:
                    return None
                length = seg_to - seg_from
                cmin = fdiv(box_begin - seg_from, length) if seg_from < box_begin else 0.0
                cmax = fdiv(box_end - seg_from, length) if seg_to > box_end else 1.0
            else:
                if seg_to > box_end or seg_from < box_begin:
                    return None
                length = seg_to - seg_from
                cmin = fdiv(box_end - seg_from, length) if seg_from > box_end else 0.0
                cmax = fdiv(box_begin - seg_from, length) if seg_to < box_begin else 1.0
            if cmin > mn:
                mn = cmin
                axis = i
            if cmax < mx:
                mx = cmax
            if mx < mn:
                return None
        return frm + (to - frm) * mn

    def intersects_ray(self, frm, direction):
        """Variant: the entry point (the origin if inside) or null."""
        self._chk()
        end = self.position + self.size
        tmin = -1e20
        tmax = 1e20
        axis = 0
        pos = self.position
        for i in range(3):
            d = direction[i]
            if d == 0:
                if frm[i] < pos[i] or frm[i] > end[i]:
                    return None
            else:
                t1 = (pos[i] - frm[i]) / d
                t2 = (end[i] - frm[i]) / d
                if t1 > t2:
                    t1, t2 = t2, t1
                if t1 >= tmin:
                    tmin = t1
                    axis = i
                if t2 < tmax:
                    if t2 < 0:
                        return None
                    tmax = t2
                if tmin > tmax:
                    return None
        if tmin < 0:
            return frm
        pt = frm + direction * tmin
        return pt._setitem(axis, pos[axis] if direction[axis] >= 0 else end[axis])

    def is_equal_approx(self, o):
        return self.position.is_equal_approx(o.position) and self.size.is_equal_approx(o.size)

    def is_finite(self):
        return self.position.is_finite() and self.size.is_finite()


VALUE_CLASSES.append(AABB)


# ---------------------------------------------------------------------------------------------------------------------
# Plane
# ---------------------------------------------------------------------------------------------------------------------
class Plane:
    __slots__ = ("normal", "d")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is Vector3:
            tb = type(b)
            if b is _NA:
                self.normal = a
                self.d = 0.0
                return
            if tb is float or tb is int:
                if c is _NA:
                    self.normal = a
                    self.d = float(b)
                    return
            elif tb is Vector3:
                if c is _NA:
                    self.normal = a
                    self.d = a.dot(b)
                    return
                if type(c) is Vector3 and d is _NA:
                    # CLOCKWISE: (p1 - p3) x (p1 - p2)
                    n = (a - c).cross(a - b).normalized()
                    self.normal = n
                    self.d = n.dot(a)
                    return
        elif a is _NA:
            self.normal = Vector3(0.0, 0.0, 0.0)
            self.d = 0.0
            return
        elif ta is Plane and b is _NA:
            self.normal = a.normal
            self.d = a.d
            return
        elif d is not _NA:
            self.normal = Vector3(_toflt(a), _toflt(b), _toflt(c))
            self.d = _toflt(d)
            return
        raise GDError("Invalid call. Nonexistent constructor 'Plane(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    x = property(lambda self: self.normal.x)
    y = property(lambda self: self.normal.y)
    z = property(lambda self: self.normal.z)

    def _with(self, name, v):
        n = self.normal
        if name == "normal":
            return Plane(_chkv(v, Vector3, "normal"), self.d)
        if name == "d":
            return Plane(n, _toflt(v))
        if name in ("x", "y", "z"):
            return Plane(n._with(name, v), self.d)
        raise GDError(f"Invalid set index '{name}' (on base: 'Plane') with value of type '{_tn(v)}'")

    def __eq__(self, o):
        return type(o) is Plane and self.normal == o.normal and self.d == o.d

    def __ne__(self, o):
        return not (type(o) is Plane and self.normal == o.normal and self.d == o.d)

    def __hash__(self):
        return hash((self.normal, self.d))

    def __bool__(self):
        return bool(self.normal) or self.d != 0.0

    def __neg__(self):
        return Plane(-self.normal, -self.d)

    def __pos__(self):
        return self

    def __mul__(self, o):
        if type(o) is _X().Transform3D:
            return o.xform_inv(self)
        _bad_op("*", self, o)

    def __str__(self):
        return f"[N: {self.normal}, D: {num_real(self.d, False)}]"

    def __repr__(self):
        return f"Plane({self.normal!r}, {self.d!r})"

    def var_str(self):
        n = self.normal
        return f"Plane({rtos_fix(n.x)}, {rtos_fix(n.y)}, {rtos_fix(n.z)}, {rtos_fix(self.d)})"

    def distance_to(self, p):
        n = self.normal
        return n.x * p.x + n.y * p.y + n.z * p.z - self.d

    def is_point_over(self, p):
        n = self.normal
        return n.x * p.x + n.y * p.y + n.z * p.z > self.d

    def has_point(self, p, tolerance=CMP_EPSILON):
        return abs(self.distance_to(p)) <= tolerance

    def get_center(self):
        return self.normal * self.d

    def project(self, p):
        return p - self.normal * self.distance_to(p)

    def normalized(self):
        l = self.normal.length()
        if l == 0:
            return Plane()
        return Plane(self.normal / l, self.d / l)

    def intersect_3(self, b, c):
        n0 = self.normal
        n1 = b.normal
        n2 = c.normal
        denom = n0.cross(n1).dot(n2)
        if abs(denom) < CMP_EPSILON:
            return None
        return (n1.cross(n2) * self.d + n2.cross(n0) * b.d + n0.cross(n1) * c.d) / denom

    def intersects_ray(self, frm, direction):
        n = self.normal
        den = n.dot(direction)
        if abs(den) < CMP_EPSILON:
            return None
        dist = (n.dot(frm) - self.d) / den
        if dist > CMP_EPSILON:
            return None
        dist = -dist
        return frm + direction * dist

    def intersects_segment(self, begin, end):
        seg = begin - end
        n = self.normal
        den = n.dot(seg)
        if abs(den) < CMP_EPSILON:
            return None
        dist = (n.dot(begin) - self.d) / den
        if dist < -CMP_EPSILON or dist > 1.0 + CMP_EPSILON:
            return None
        dist = -dist
        return begin + seg * dist

    def is_equal_approx(self, o):
        return self.normal.is_equal_approx(o.normal) and is_equal_approx(self.d, o.d)

    def is_finite(self):
        return self.normal.is_finite() and is_finite(self.d)


Plane.PLANE_YZ = Plane(Vector3(1.0, 0.0, 0.0), 0.0)
Plane.PLANE_XZ = Plane(Vector3(0.0, 1.0, 0.0), 0.0)
Plane.PLANE_XY = Plane(Vector3(0.0, 0.0, 1.0), 0.0)
VALUE_CLASSES.append(Plane)


# ---------------------------------------------------------------------------------------------------------------------
# float32 mode: wrap every constructor / method result so that components are rounded to 32 bit like the engine
# ---------------------------------------------------------------------------------------------------------------------
_F32_SLOTS = {}


def _round_value(v):
    t = type(v)
    if t is float:
        return f32(v)
    names = _F32_SLOTS.get(t)
    if names is None:
        return v
    for n in names:
        o = getattr(v, n)
        r = _round_value(o)
        if r is not o:
            object.__setattr__(v, n, r)
    return v


def enable_float32():
    """Make every float value class of gdrt round its components to float32 (idempotent).
    Call once at program start, before values are created; the transpiler does it when `config.float32` is set."""
    import functools
    for cls in VALUE_CLASSES:
        if cls.__dict__.get("_f32_done"):
            continue
        names = tuple(n for n in cls.__slots__ if n != "__weakref__")
        _F32_SLOTS[cls] = names
        float_class = not getattr(cls, "_INT", False) and cls.__name__ not in ("Rect2i", "Vector2i", "Vector3i", "Vector4i")
        if not float_class:
            continue
        for name, fn in list(cls.__dict__.items()):
            if name.startswith("__") and name not in ("__init__", "__add__", "__sub__", "__mul__", "__rmul__", "__truediv__", "__neg__"):
                continue
            if name in ("var_str", "_f32_done"):
                continue
            if isinstance(fn, staticmethod):
                inner = fn.__func__

                def sw(*a, _f=inner, **k):
                    return _round_result(_f(*a, **k))
                setattr(cls, name, staticmethod(functools.wraps(inner)(sw)))
            elif callable(fn) and not isinstance(fn, type):
                if name == "__init__":
                    def init(self, *a, _f=fn, _n=names, **k):
                        _f(self, *a, **k)
                        for n in _n:
                            o = object.__getattribute__(self, n)
                            r = _round_value(o)
                            if r is not o:
                                object.__setattr__(self, n, r)
                    setattr(cls, name, functools.wraps(fn)(init))
                else:
                    def mw(self, *a, _f=fn, **k):
                        return _round_result(_f(self, *a, **k))
                    setattr(cls, name, functools.wraps(fn)(mw))
        cls._f32_done = True


def _round_result(r):
    t = type(r)
    if t is float:
        return f32(r)
    if t in _F32_SLOTS:
        return _round_value(r)
    return r


if config.float32:
    enable_float32()

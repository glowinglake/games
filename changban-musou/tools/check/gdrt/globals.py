"""gdrt.globals: the global functions of GDScript (@GlobalScope.xml and @GDScript.xml) plus the global constants.

Names are exposed through `GLOBALS` (GDScript name -> callable) and through module `__getattr__`, so
`from gdrt.globals import min, max, print, range` works while the module itself keeps Python's builtins.
Python keywords/builtins differ from GDScript in two places: `assert` is `GLOBALS["assert"]` (also `gd_assert`),
and `range` returns an Array (use `gd_range(...)` for a lazy Python range in `for` loops).
Math follows core/variant/variant_utility.cpp and core/math/math_funcs.h; `float` arguments are doubles.
Anything that needs scene/object support is a hook: set `gdrt.globals.resource_loader` (load/preload).
"""
import builtins
import math
import sys

from . import core, rand as _rand
from . import _generated_consts as _C
from .core import (GDError, GDAssertError, engine_error, to_str, typeof, i64, sat_i64, f32, is_true, lt, gt, eq_strict,
                   TYPE_NIL, TYPE_BOOL, TYPE_INT, TYPE_FLOAT, TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH,
                   TYPE_VECTOR2, TYPE_VECTOR2I, TYPE_VECTOR3, TYPE_VECTOR3I, TYPE_VECTOR4, TYPE_VECTOR4I,
                   TYPE_ARRAY, TYPE_DICTIONARY, TYPE_OBJECT, TYPE_QUATERNION, TYPE_BASIS, TYPE_COLOR,
                   TYPE_TRANSFORM2D, TYPE_TRANSFORM3D, TYPE_MAX, TYPE_NAMES)
from . import config

_abs = builtins.abs
_min = builtins.min
_max = builtins.max
_round = builtins.round
_pow = builtins.pow
_len = builtins.len
_range = builtins.range
_isinstance = builtins.isinstance
_type = builtins.type

PI = math.pi
TAU = math.tau
INF = math.inf
NAN = math.nan
CMP_EPSILON = 0.00001

GLOBALS = {}
warning_log = []
resource_loader = None  # callable(path) -> Resource ; set by gdsim


def _g(name=None):
    def deco(fn):
        GLOBALS[name or fn.__name__[2:]] = fn
        return fn
    return deco


def _out():
    return getattr(config, "out", None) or sys.stdout


def _err():
    return getattr(config, "err", None) or sys.stderr


# ----------------------------------------------------------------------------------------------------------------
# trigonometry and friends (C semantics for domain errors: nan / inf, never an exception)
# ----------------------------------------------------------------------------------------------------------------
@_g()
def g_sin(x):
    try:
        return math.sin(x)
    except ValueError:
        return NAN


@_g()
def g_cos(x):
    try:
        return math.cos(x)
    except ValueError:
        return NAN


@_g()
def g_tan(x):
    try:
        return math.tan(x)
    except ValueError:
        return NAN


@_g()
def g_sinh(x):
    try:
        return math.sinh(x)
    except OverflowError:
        return INF if x > 0 else -INF


@_g()
def g_cosh(x):
    try:
        return math.cosh(x)
    except OverflowError:
        return INF


@_g()
def g_tanh(x):
    return math.tanh(x)


@_g()
def g_asin(x):
    return -PI / 2 if x < -1 else (PI / 2 if x > 1 else math.asin(x))


@_g()
def g_acos(x):
    return PI if x < -1 else (0.0 if x > 1 else math.acos(x))


@_g()
def g_atan(x):
    return math.atan(x)


@_g()
def g_atan2(y, x):
    return math.atan2(y, x)


@_g()
def g_asinh(x):
    return math.asinh(x)


@_g()
def g_acosh(x):
    return 0.0 if x < 1 else math.acosh(x)


@_g()
def g_atanh(x):
    return -INF if x <= -1 else (INF if x >= 1 else math.atanh(x))


@_g()
def g_sqrt(x):
    try:
        return math.sqrt(x)
    except ValueError:
        return NAN


@_g()
def g_exp(x):
    try:
        return math.exp(x)
    except OverflowError:
        return INF


@_g()
def g_log(x):
    try:
        return math.log(x)
    except ValueError:
        return -INF if x == 0 else NAN


@_g()
def g_pow(x, y):
    return core._cpow(float(x), float(y))


@_g()
def g_fmod(x, y):
    try:
        return math.fmod(x, y)
    except ValueError:
        return NAN


def _fmod(x, y):
    try:
        return math.fmod(x, y)
    except ValueError:
        return NAN


@_g()
def g_fposmod(x, y):
    v = _fmod(x, y)
    if (v < 0 and y > 0) or (v > 0 and y < 0):
        v += y
    return v + 0.0


@_g()
def g_posmod(x, y):
    if y == 0:
        return engine_error("Division by zero in posmod is undefined. Returning 0 as fallback.", 0)
    v = core.imod(x, y)
    if (v < 0 and y > 0) or (v > 0 and y < 0):
        v += y
    return v


def _floor(x):
    try:
        return float(math.floor(x))
    except (ValueError, OverflowError):  # nan / inf
        return x


def _ceil(x):
    try:
        return float(math.ceil(x))
    except (ValueError, OverflowError):
        return x


def _round_half_away(x):
    if x != x or x in (INF, -INF):
        return x
    a = _abs(x)
    r = math.floor(a)
    if a - r >= 0.5:
        r += 1
    return math.copysign(float(r), x)


_VEC_KINDS = (TYPE_VECTOR2, TYPE_VECTOR2I, TYPE_VECTOR3, TYPE_VECTOR3I, TYPE_VECTOR4, TYPE_VECTOR4I)
_INT_VEC_KINDS = (TYPE_VECTOR2I, TYPE_VECTOR3I, TYPE_VECTOR4I)
_NUM_ARG_MSG = 'Argument "x" must be "int", "float", "Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", or "Vector4i".'


def _bad_x(name):
    raise GDError("Invalid argument for \"%s()\" function: %s" % (name, _NUM_ARG_MSG))


@_g()
def g_floor(x):
    t = _type(x)
    if t is float:
        return _floor(x)
    if t is int:
        return x
    k = typeof(x)
    if k in _INT_VEC_KINDS:
        return x
    if k in _VEC_KINDS:
        return x.floor()
    _bad_x("floor")


@_g()
def g_ceil(x):
    t = _type(x)
    if t is float:
        return _ceil(x)
    if t is int:
        return x
    k = typeof(x)
    if k in _INT_VEC_KINDS:
        return x
    if k in _VEC_KINDS:
        return x.ceil()
    _bad_x("ceil")


@_g()
def g_round(x):
    t = _type(x)
    if t is float:
        return _round_half_away(x)
    if t is int:
        return x
    k = typeof(x)
    if k in _INT_VEC_KINDS:
        return x
    if k in _VEC_KINDS:
        return x.round()
    _bad_x("round")


@_g()
def g_floorf(x):
    return _floor(float(x))


@_g()
def g_floori(x):
    return sat_i64(_floor(float(x)))


@_g()
def g_ceilf(x):
    return _ceil(float(x))


@_g()
def g_ceili(x):
    return sat_i64(_ceil(float(x)))


@_g()
def g_roundf(x):
    return _round_half_away(float(x))


@_g()
def g_roundi(x):
    return sat_i64(_round_half_away(float(x)))


@_g()
def g_abs(x):
    t = _type(x)
    if t is float:
        return _abs(x)
    if t is int:
        return x if x > 0 else (x if x == core.INT_MIN else -x)
    k = typeof(x)
    if k in _VEC_KINDS:
        return x.abs()
    _bad_x("abs")


@_g()
def g_absf(x):
    return _abs(float(x))


@_g()
def g_absi(x):
    return x if x > 0 else (x if x == core.INT_MIN else -x)


def _sign_num(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


@_g()
def g_sign(x):
    t = _type(x)
    if t is float:
        return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)
    if t is int:
        return _sign_num(x)
    k = typeof(x)
    if k in _VEC_KINDS:
        return x.sign()
    _bad_x("sign")


@_g()
def g_signf(x):
    x = float(x)
    return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)


@_g()
def g_signi(x):
    return _sign_num(x)


@_g()
def g_is_nan(x):
    return x != x


@_g()
def g_is_inf(x):
    return _abs(x) == INF


@_g()
def g_is_finite(x):
    return x == x and _abs(x) != INF


@_g()
def g_is_equal_approx(a, b):
    if a == b:
        return True
    tol = CMP_EPSILON * _abs(a)
    if tol < CMP_EPSILON:
        tol = CMP_EPSILON
    return _abs(a - b) < tol


@_g()
def g_is_zero_approx(x):
    return _abs(x) < CMP_EPSILON


@_g()
def g_is_same(a, b):
    ka = typeof(a)
    if ka != typeof(b):
        return False
    if ka == TYPE_FLOAT:
        return a == b or (a != a and b != b)
    if ka in (TYPE_ARRAY, TYPE_DICTIONARY, TYPE_OBJECT) or core._PACKED.count(ka):
        return a is b
    return a == b


@_g()
def g_ease(x, curve):
    if x < 0:
        x = 0.0
    elif x > 1.0:
        x = 1.0
    if curve > 0:
        if curve < 1.0:
            return 1.0 - core._cpow(1.0 - x, 1.0 / curve)
        return core._cpow(x, curve)
    if curve < 0:
        if x < 0.5:
            return core._cpow(x * 2.0, -curve) * 0.5
        return (1.0 - core._cpow(1.0 - (x - 0.5) * 2.0, -curve)) * 0.5 + 0.5
    return 0.0


_SD = (0.9999, 0.09999, 0.009999, 0.0009999, 0.00009999, 0.000009999, 0.0000009999, 0.00000009999,
       0.000000009999, 0.0000000009999)


@_g()
def g_step_decimals(step):
    a = _abs(step)
    decs = a - sat_i64(a)
    for i in _range(10):
        if decs >= _SD[i]:
            return i
    return 0


def _snapped_f(v, step):
    if step != 0:
        v = _floor(v / step + 0.5) * step
    return v


@_g()
def g_snappedf(x, step):
    return _snapped_f(float(x), float(step))


@_g()
def g_snappedi(x, step):
    return sat_i64(_snapped_f(float(x), float(step)))


@_g()
def g_snapped(x, step):
    kx = typeof(x)
    if kx not in (TYPE_INT, TYPE_FLOAT) + _VEC_KINDS:
        _bad_x("snapped")
    ks = typeof(step)
    if kx != ks:
        if kx in (TYPE_INT, TYPE_FLOAT):
            if ks not in (TYPE_INT, TYPE_FLOAT):
                raise GDError('Argument "step" must be "int" or "float".')
        else:
            raise GDError("Invalid type of argument 'step': expected %s." % TYPE_NAMES[kx])
    if ks == TYPE_INT:
        return g_snappedi(x, step)
    if ks == TYPE_FLOAT:
        return g_snappedf(x, step)
    return x.snapped(step)


@_g()
def g_lerpf(a, b, w):
    return a + (b - a) * w


@_g()
def g_lerp(a, b, w):
    ka = typeof(a)
    if ka not in (TYPE_INT, TYPE_FLOAT, TYPE_VECTOR2, TYPE_VECTOR3, TYPE_VECTOR4, TYPE_QUATERNION, TYPE_BASIS, TYPE_COLOR,
                  TYPE_TRANSFORM2D, TYPE_TRANSFORM3D):
        raise GDError('Argument "from" must be "int", "float", "Vector2", "Vector3", "Vector4", "Color", "Quaternion", "Basis", "Transform2D", or "Transform3D".')
    if ka != typeof(b):
        raise GDError("Invalid type of argument 'to': expected %s." % TYPE_NAMES[ka])
    w = float(w)
    if ka == TYPE_INT or ka == TYPE_FLOAT:
        return a + (b - a) * w
    if ka in (TYPE_QUATERNION, TYPE_BASIS):
        return a.slerp(b, w)
    if ka in (TYPE_TRANSFORM2D, TYPE_TRANSFORM3D):
        return a.interpolate_with(b, w)
    return a.lerp(b, w)


@_g()
def g_cubic_interpolate(f, to, pre, post, w):
    return 0.5 * ((f * 2.0) + (-pre + to) * w + (2.0 * pre - 5.0 * f + 4.0 * to - post) * (w * w)
                  + (-pre + 3.0 * f - 3.0 * to + post) * (w * w * w))


def _angle_prep(f, to, pre, post):
    from_rot = _fmod(f, TAU)
    pre_diff = _fmod(pre - from_rot, TAU)
    pre_rot = from_rot + _fmod(2.0 * pre_diff, TAU) - pre_diff
    to_diff = _fmod(to - from_rot, TAU)
    to_rot = from_rot + _fmod(2.0 * to_diff, TAU) - to_diff
    post_diff = _fmod(post - to_rot, TAU)
    post_rot = to_rot + _fmod(2.0 * post_diff, TAU) - post_diff
    return from_rot, to_rot, pre_rot, post_rot


@_g()
def g_cubic_interpolate_angle(f, to, pre, post, w):
    a, b, c, d = _angle_prep(f, to, pre, post)
    return g_cubic_interpolate(a, b, c, d, w)


@_g()
def g_cubic_interpolate_in_time(f, to, pre, post, w, to_t, pre_t, post_t):
    lp = g_lerpf
    t = lp(0.0, to_t, w)
    a1 = lp(pre, f, 0.0 if pre_t == 0 else (t - pre_t) / -pre_t)
    a2 = lp(f, to, 0.5 if to_t == 0 else t / to_t)
    a3 = lp(to, post, 1.0 if post_t - to_t == 0 else (t - to_t) / (post_t - to_t))
    b1 = lp(a1, a2, 0.0 if to_t - pre_t == 0 else (t - pre_t) / (to_t - pre_t))
    b2 = lp(a2, a3, 1.0 if post_t == 0 else t / post_t)
    return lp(b1, b2, 0.5 if to_t == 0 else t / to_t)


@_g()
def g_cubic_interpolate_angle_in_time(f, to, pre, post, w, to_t, pre_t, post_t):
    a, b, c, d = _angle_prep(f, to, pre, post)
    return g_cubic_interpolate_in_time(a, b, c, d, w, to_t, pre_t, post_t)


@_g()
def g_bezier_interpolate(s, c1, c2, e, t):
    omt = 1.0 - t
    omt2 = omt * omt
    omt3 = omt2 * omt
    t2 = t * t
    t3 = t2 * t
    return s * omt3 + c1 * omt2 * t * 3.0 + c2 * omt * t2 * 3.0 + e * t3


@_g()
def g_bezier_derivative(s, c1, c2, e, t):
    omt = 1.0 - t
    omt2 = omt * omt
    t2 = t * t
    return (c1 - s) * 3.0 * omt2 + (c2 - c1) * 6.0 * omt * t + (e - c2) * 3.0 * t2


@_g()
def g_angle_difference(f, to):
    d = _fmod(to - f, TAU)
    return _fmod(2.0 * d, TAU) - d


@_g()
def g_lerp_angle(f, to, w):
    return f + g_angle_difference(f, to) * w


@_g()
def g_inverse_lerp(f, to, v):
    try:
        return (v - f) / (to - f)
    except ZeroDivisionError:
        return core.fdiv(v - f, to - f)


@_g()
def g_remap(v, istart, istop, ostart, ostop):
    return g_lerpf(ostart, ostop, g_inverse_lerp(istart, istop, v))


@_g()
def g_smoothstep(f, to, s):
    if g_is_equal_approx(f, to):
        if f <= to:
            return 0.0 if s <= f else 1.0
        return 1.0 if s <= to else 0.0
    try:
        v = (s - f) / (to - f)
    except ZeroDivisionError:
        v = core.fdiv(s - f, to - f)
    v = 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)
    return v * v * (3.0 - 2.0 * v)


@_g()
def g_move_toward(f, to, delta):
    if _abs(to - f) <= delta:
        return to
    d = to - f
    sg = 1.0 if d > 0 else (-1.0 if d < 0 else 0.0)
    return f + sg * delta


@_g()
def g_rotate_toward(f, to, delta):
    diff = g_angle_difference(f, to)
    ad = _abs(diff)
    lo = ad - PI
    c = delta if (delta >= lo and delta <= ad) else (lo if delta < lo else ad)
    return f + c * (1.0 if diff >= 0.0 else -1.0)


@_g()
def g_deg_to_rad(d):
    return d * (PI / 180.0)


@_g()
def g_rad_to_deg(r):
    return r * (180.0 / PI)


@_g()
def g_linear_to_db(lin):
    return g_log(lin) * 8.6858896380650365530225783783321


@_g()
def g_db_to_linear(db):
    return g_exp(db * 0.11512925464970228420089957273422)


def _wrapf(v, lo, hi):
    rng = hi - lo
    if _abs(rng) < CMP_EPSILON:
        return lo
    result = v - (rng * _floor((v - lo) / rng))
    if g_is_equal_approx(result, hi):
        return lo
    return result


@_g()
def g_wrapf(v, lo, hi):
    return _wrapf(float(v), float(lo), float(hi))


@_g()
def g_wrapi(v, lo, hi):
    rng = hi - lo
    if rng == 0:
        return lo
    return lo + core.imod(core.imod(v - lo, rng) + rng, rng)


def _i32(x):
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


@_g()
def g_wrap(v, lo, hi):
    kv, kl, kh = typeof(v), typeof(lo), typeof(hi)
    if kv not in (TYPE_INT, TYPE_FLOAT):
        raise GDError('Invalid type of argument 1: expected "float".')
    if kl not in (TYPE_INT, TYPE_FLOAT):
        raise GDError("Invalid type of argument 2: expected %s." % TYPE_NAMES[kv])
    if kh not in (TYPE_INT, TYPE_FLOAT):
        raise GDError("Invalid type of argument 3: expected %s." % TYPE_NAMES[kv])
    if kv == TYPE_INT and kl == TYPE_INT and kh == TYPE_INT:
        return g_wrapi(_i32(v), _i32(lo), _i32(hi))
    return _wrapf(float(v), float(lo), float(hi))


def _fract(v):
    return v - _floor(v)


@_g()
def g_pingpong(v, length):
    if length != 0.0:
        return _abs(_fract((v - length) / (length * 2.0)) * length * 2.0 - length)
    return 0.0


@_g()
def g_nearest_po2(v):
    x = v & 0xFFFFFFFFFFFFFFFF
    x = (x - 1) & 0xFFFFFFFFFFFFFFFF
    for s in (1, 2, 4, 8, 16, 32):
        x |= x >> s
    return i64(x + 1)


# --- min / max / clamp -------------------------------------------------------------------------------------------
def _minmax(name, args, op):
    n = _len(args)
    if n < 2:
        raise GDError("Too few arguments for %s() call. Expected at least 2 but received %d." % (name, n))
    base = args[0]
    for i in _range(n):
        t = _type(args[i])
        if t is not int and t is not float:
            raise GDError("Invalid type in function '%s'. The argument %d should be float but is %s." % (name, i + 1, core.type_name_of(args[i])))
        if i == 0:
            continue
        if op(base, args[i]):
            base = args[i]
    return base


@_g()
def g_max(*args):
    return _minmax("max", args, lt)


@_g()
def g_min(*args):
    return _minmax("min", args, gt)


@_g()
def g_maxf(a, b):
    return a if a > b else b


@_g()
def g_minf(a, b):
    return a if a < b else b


@_g()
def g_maxi(a, b):
    return a if a > b else b


@_g()
def g_mini(a, b):
    return a if a < b else b


@_g()
def g_clamp(v, lo, hi):
    if lt(v, lo):
        v = lo
    if gt(v, hi):
        v = hi
    return v


@_g()
def g_clampf(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


@_g()
def g_clampi(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


# ----------------------------------------------------------------------------------------------------------------
# random (see gdrt.rand)
# ----------------------------------------------------------------------------------------------------------------
GLOBALS["randi"] = _rand.randi
GLOBALS["randf"] = _rand.randf
GLOBALS["randf_range"] = _rand.randf_range
GLOBALS["randi_range"] = _rand.randi_range
GLOBALS["randfn"] = _rand.randfn
GLOBALS["randomize"] = _rand.randomize
GLOBALS["seed"] = _rand.seed
GLOBALS["rand_from_seed"] = lambda seed: _packed_int64(_rand.rand_from_seed(seed))


def _packed_int64(items):
    try:
        from .containers import PackedInt64Array
        return PackedInt64Array(items)
    except ImportError:
        return list(items)


# ----------------------------------------------------------------------------------------------------------------
# printing
# ----------------------------------------------------------------------------------------------------------------
def _join(args):
    return "".join([to_str(a) for a in args])


@_g()
def g_str(*args):
    if not args:
        raise GDError("Too few arguments for str() call. Expected at least 1 but received 0.")
    return _join(args)


@_g()
def g_print(*args):
    _out().write(_join(args) + "\n")


_BB = None


@_g()
def g_print_rich(*args):
    import re
    s = _join(args)
    s = re.sub(r"\[/?(?:b|i|u|s|code|p|center|left|right|fill|indent|url|font|font_size|outline_size|color|bgcolor|fgcolor|"
               r"outline_color|img|lang|hint|table|cell|ul|ol|wave|tornado|shake|fade|rainbow|pulse|char|opentype_features|"
               r"dropcap|kbd|ordered|unordered)(?:[= ][^\]]*)?\]", "", s)
    _out().write(s + "\n")


@_g()
def g_print_verbose(*args):
    pass


@_g()
def g_printerr(*args):
    _err().write(_join(args) + "\n")


@_g()
def g_printraw(*args):
    _out().write(_join(args))


@_g()
def g_prints(*args):
    _out().write(" ".join([to_str(a) for a in args]) + "\n")


@_g()
def g_printt(*args):
    _out().write("\t".join([to_str(a) for a in args]) + "\n")


@_g()
def g_push_error(*args):
    engine_error(_join(args))


@_g()
def g_push_warning(*args):
    msg = _join(args)
    warning_log.append(msg)
    _err().write("WARNING: %s\n" % msg)


@_g()
def g_print_debug(*args):
    _out().write(_join(args) + "\n")


@_g()
def g_print_stack():
    pass


@_g()
def g_get_stack():
    from .containers import Array
    return Array()


@_g("assert")
def gd_assert(cond, message=""):
    if not cond:
        raise GDAssertError("Assertion failed: %s" % message if message else "Assertion failed.")


# ----------------------------------------------------------------------------------------------------------------
# types and conversions
# ----------------------------------------------------------------------------------------------------------------
GLOBALS["typeof"] = core.typeof
GLOBALS["hash"] = core.gd_hash
GLOBALS["var_to_str"] = core.var_to_str
GLOBALS["str_to_var"] = core.str_to_var


@_g()
def g_type_string(t):
    if t < 0 or t >= TYPE_MAX:
        return engine_error("Invalid type argument p_to type_string(), use the TYPE_* constants.", "<invalid type>")
    return TYPE_NAMES[t]


_ERROR_NAMES = ["OK", "Failed", "Unavailable", "Unconfigured", "Unauthorized", "Parameter out of range", "Out of memory",
                "File not found", "File: Bad drive", "File: Bad path", "File: Permission denied", "File already in use",
                "Can't open file", "Can't write file", "Can't read file", "File unrecognized", "File corrupt",
                "Missing dependencies for file", "End of file", "Can't open", "Can't create", "Query failed",
                "Already in use", "Locked", "Timeout", "Can't connect", "Can't resolve", "Connection error",
                "Can't acquire resource", "Can't fork", "Invalid data", "Invalid parameter", "Already exists",
                "Does not exist", "Can't read database", "Can't write database", "Compilation failed",
                "Method not found", "Link failed", "Script failed", "Cyclic link detected", "Invalid declaration",
                "Duplicate symbol", "Parse error", "Busy", "Skip", "Help", "Bug", "Printer on fire"]


@_g()
def g_error_string(err):
    if err < 0 or err >= _len(_ERROR_NAMES):
        return "(invalid error code)"
    return _ERROR_NAMES[err]


def _cls(name):
    import importlib
    for modname in ("vec", "xform", "color", "containers"):
        try:
            m = importlib.import_module("gdrt." + modname)
        except ImportError:
            continue
        c = getattr(m, name, None)
        if c is not None:
            return c
    raise GDError("Type %s is not available in this gdrt build." % name)


def _var_to_int(x):
    t = _type(x)
    if t is int:
        return x
    if t is float:
        return sat_i64(x)
    if t is bool:
        return 1 if x else 0
    if core.typeof(x) in (TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH):
        return core.to_int(str.__str__(x))
    return 0


def _var_to_float(x):
    t = _type(x)
    if t is float:
        return x
    if t is int:
        return float(x)
    if t is bool:
        return 1.0 if x else 0.0
    if core.typeof(x) in (TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH):
        return core.to_float(str.__str__(x))
    return 0.0


@_g()
def g_type_convert(v, t):
    if t < 0 or t >= TYPE_MAX:
        return engine_error("Invalid type argument p_to type_convert(), use the TYPE_* constants. Returning the unconverted Variant.", v)
    k = typeof(v)
    if t == TYPE_NIL:
        return None
    if t == TYPE_BOOL:
        return is_true(v)
    if t == TYPE_INT:
        return _var_to_int(v)
    if t == TYPE_FLOAT:
        return _var_to_float(v)
    if t == TYPE_STRING:
        return to_str(v)
    from .string import StringName, NodePath
    if t == TYPE_STRING_NAME:
        return StringName(to_str(v)) if k in (TYPE_STRING, TYPE_STRING_NAME) else StringName("")
    if t == TYPE_NODE_PATH:
        return NodePath(to_str(v)) if k in (TYPE_STRING, TYPE_NODE_PATH) else NodePath("")
    if k == t:
        return v
    name = TYPE_NAMES[t]
    cls = _cls(name)
    pairs = {
        (TYPE_VECTOR2, TYPE_VECTOR2I), (TYPE_VECTOR2I, TYPE_VECTOR2), (TYPE_VECTOR3, TYPE_VECTOR3I), (TYPE_VECTOR3I, TYPE_VECTOR3),
        (TYPE_VECTOR4, TYPE_VECTOR4I), (TYPE_VECTOR4I, TYPE_VECTOR4),
    }
    if (t, k) in pairs:
        return cls(v)
    if t == TYPE_ARRAY and k in core._PACKED:
        return cls(list(v))
    if t in core._PACKED and (k == TYPE_ARRAY or k in core._PACKED):
        return cls(list(v))
    if t == TYPE_OBJECT:
        return None
    try:
        return cls()
    except TypeError:
        return None


@_g()
def g_convert(v, t):
    if t < 0 or t >= TYPE_MAX:
        raise GDError("Invalid type argument for convert(), use TYPE_* constants.")
    return g_type_convert(v, t)


@_g()
def g_len(x):
    k = typeof(x)
    if k in (TYPE_STRING, TYPE_STRING_NAME, TYPE_DICTIONARY, TYPE_ARRAY) or k in core._PACKED:
        return _len(x)
    raise GDError("Value of type '%s' can't provide a length." % TYPE_NAMES[k] if k != TYPE_OBJECT else
                  "Value of type 'Object' can't provide a length.")


@_g()
def g_char(code):
    if code <= 0 or (code & 0xFFFFF800) == 0xD800 or code > 0x10FFFF:
        raise GDError("%d is not a valid character code." % code)
    return chr(code)


@_g()
def g_ord(s):
    if typeof(s) not in (TYPE_STRING, TYPE_STRING_NAME) or _len(s) != 1:
        raise GDError("Expected a string of length 1 (a character).")
    return ord(s)


def gd_range(*args):
    """`range(...)` for loops: a lazy Python range with GDScript's rules (ints only, step 0 is an error)."""
    n = _len(args)
    if n < 1 or n > 3:
        raise GDError("Invalid call to function 'range': expected 1 to 3 arguments, got %d." % n)
    for i, a in enumerate(args):
        if _type(a) is not int:
            raise GDError("Invalid type in function 'range'. Cannot convert argument %d from %s to int." % (i + 1, core.type_name_of(a)))
    if n == 3 and args[2] == 0:
        raise GDError("Step argument is 0!")
    r = _range(*args)
    if _len(r) > 0x7FFFFFFF:
        raise GDError("Range too big.")
    return r


@_g("range")
def g_range(*args):
    from .containers import Array
    return Array(gd_range(*args))


@_g()
def g_Color8(r8, g8, b8, a8=255):
    return _cls("Color")(r8 / 255.0, g8 / 255.0, b8 / 255.0, a8 / 255.0)


@_g()
def g_is_instance_valid(x):
    if x is None or typeof(x) != TYPE_OBJECT:
        return False
    fn = getattr(x, "_gd_is_valid", None)
    return True if fn is None else bool(fn())


@_g()
def g_is_instance_of(value, tp):
    if _type(tp) is int:
        if tp < 0 or tp >= TYPE_MAX:
            raise GDError("Invalid type argument for is_instance_of(), use TYPE_* constants for built-in types.")
        return typeof(value) == tp
    if value is None:
        return False
    if _isinstance(tp, _type):
        return _isinstance(value, tp)
    raise GDError("Invalid type argument for is_instance_of(), should be a TYPE_* constant, a class, or a script.")


@_g()
def g_type_exists(name):
    try:
        import gdapi
    except ImportError:
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        import gdapi
    return gdapi.load().classes.get(str(name)) is not None


class WeakRef:
    """GDScript WeakRef: holds a strong reference but reports null once the object is freed."""
    _gd_class = "WeakRef"

    def __init__(self, obj=None):
        self._obj = obj

    def get_ref(self):
        o = self._obj
        if o is None:
            return None
        fn = getattr(o, "_gd_is_valid", None)
        if fn is not None and not fn():
            return None
        return o

    def get_class(self):
        return "WeakRef"


@_g()
def g_weakref(obj):
    if obj is not None and typeof(obj) != TYPE_OBJECT:
        raise GDError("Invalid type of argument 1: expected Object.")
    return WeakRef(obj)


class RID:
    """RID: an opaque id. `RID()` is the invalid RID (id 0)."""
    __slots__ = ("id",)

    def __init__(self, id_=0):
        if _type(id_) is RID:
            id_ = id_.id
        self.id = id_

    def get_id(self):
        return self.id

    def is_valid(self):
        return self.id != 0

    def __eq__(self, o):
        return _type(o) is RID and o.id == self.id

    def __ne__(self, o):
        return not self.__eq__(o)

    def __lt__(self, o):
        return self.id < o.id

    def __hash__(self):
        return hash(self.id)

    def __str__(self):
        return "RID(%d)" % self.id

    __repr__ = __str__


_rid_counter = [0]


@_g()
def g_rid_allocate_id():
    _rid_counter[0] += 1
    return _rid_counter[0]


@_g()
def g_rid_from_int64(base):
    return RID(base)


@_g()
def g_load(path):
    if resource_loader is None:
        raise GDError("load(%r): no resource loader installed (gdsim installs one)." % (path,))
    return resource_loader(path)


GLOBALS["preload"] = g_load


def _no(name):
    def f(*a, **k):
        raise GDError("%s() is not available in gdrt (see UNIMPLEMENTED.md)." % name)
    f.__name__ = name
    return f


for _n in ("var_to_bytes", "var_to_bytes_with_objects", "bytes_to_var", "bytes_to_var_with_objects", "instance_from_id",
           "is_instance_id_valid", "inst_to_dict", "dict_to_inst"):
    GLOBALS[_n] = _no(_n)

GLOBALS["gd_range"] = gd_range

# global constants (PI, TAU, INF, NAN and every enum constant of @GlobalScope)
CONSTANTS = dict(_C.CONSTANTS)
ENUMS = _C.ENUMS


def __getattr__(name):
    fn = GLOBALS.get(name)
    if fn is not None:
        return fn
    if name in CONSTANTS:
        return CONSTANTS[name]
    raise AttributeError("module 'gdrt.globals' has no attribute %r" % name)


def __dir__():
    return sorted(set(GLOBALS) | set(CONSTANTS) | set(globals()))


__all__ = sorted(set(GLOBALS) | set(CONSTANTS) | {"gd_range", "WeakRef", "RID"})

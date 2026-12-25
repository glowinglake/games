"""gdrt.core: Variant type ids, number formatting, dynamic operators, conversions, stringification, var_to_str.

Everything here follows the Godot 4.8-stable C++ source (see tools/check/data/src_ref/):
  core/variant/variant_op.h/.cpp (operators), core/variant/variant.cpp (stringify), core/string/ustring.cpp
  (String::num, num_real, num_scientific), core/variant/variant_parser.cpp (var_to_str), thirdparty/grisu2.

Deviations from CONVENTIONS.md, found while reading the source:
  * `==` and `!=` between two values of unrelated Variant types are NOT "false": Godot raises
    `Invalid operands 'int' and 'String' in operator '=='.` (only int/float, String/StringName, and anything
    against null (or Object against Object) are valid). `eq()` does the same. `eq_strict()` is
    `Variant::operator==` (different Variant types are simply unequal); Array.has/find/erase use that one.
  * `str(1.0 / 3.0)` is `0.33333333333333` in 4.8 (`String::num_real(double)` keeps 14 significant decimals
    for |x| <= 10). Vector components use the float32 rule (`num_real32`: `0.333333`), and `str(Vector2(1, 2))`
    is `(1.0, 2.0)` in 4.8 (core/math/vector2.cpp uses `num_real(x, true)`), not `(1, 2)` as CONVENTIONS.md says.

`str(x)` of containers and value types goes through `to_str()` here, which is the single authority for the
text of Array / Dictionary / Packed arrays; value types are asked with Python `str(x)` (their `__str__`).
"""
import math
import struct
import sys

from .errors import GDError, GDAssertError, GDParseError
from . import config

INT_MIN = -0x8000000000000000
INT_MAX = 0x7FFFFFFFFFFFFFFF
_M64 = 0xFFFFFFFFFFFFFFFF
_M32 = 0xFFFFFFFF
INF = math.inf
NAN = math.nan


def i64(x):
    """Wrap a Python int to the signed 64 bit range (what C++ int64_t arithmetic does)."""
    x &= _M64
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def sat_i64(x):
    """int64_t(double) as the arm64/x86 cvttsd2si instructions do it: NaN -> 0 (arm) / INT_MIN (x86); we use 0; saturates."""
    if x != x:
        return 0
    if x >= 9.223372036854775807e18:
        return INT_MAX
    if x <= -9.223372036854775808e18:
        return INT_MIN
    return int(x)


def f32(x):
    """Round a Python float to float32 precision."""
    try:
        return struct.unpack("f", struct.pack("f", x))[0]
    except OverflowError:
        return math.inf if x > 0 else -math.inf


# ----------------------------------------------------------------------------------------------------------------
# Variant types
# ----------------------------------------------------------------------------------------------------------------
TYPE_NIL = 0
TYPE_BOOL = 1
TYPE_INT = 2
TYPE_FLOAT = 3
TYPE_STRING = 4
TYPE_VECTOR2 = 5
TYPE_VECTOR2I = 6
TYPE_RECT2 = 7
TYPE_RECT2I = 8
TYPE_VECTOR3 = 9
TYPE_VECTOR3I = 10
TYPE_TRANSFORM2D = 11
TYPE_VECTOR4 = 12
TYPE_VECTOR4I = 13
TYPE_PLANE = 14
TYPE_QUATERNION = 15
TYPE_AABB = 16
TYPE_BASIS = 17
TYPE_TRANSFORM3D = 18
TYPE_PROJECTION = 19
TYPE_COLOR = 20
TYPE_STRING_NAME = 21
TYPE_NODE_PATH = 22
TYPE_RID = 23
TYPE_OBJECT = 24
TYPE_CALLABLE = 25
TYPE_SIGNAL = 26
TYPE_DICTIONARY = 27
TYPE_ARRAY = 28
TYPE_PACKED_BYTE_ARRAY = 29
TYPE_PACKED_INT32_ARRAY = 30
TYPE_PACKED_INT64_ARRAY = 31
TYPE_PACKED_FLOAT32_ARRAY = 32
TYPE_PACKED_FLOAT64_ARRAY = 33
TYPE_PACKED_STRING_ARRAY = 34
TYPE_PACKED_VECTOR2_ARRAY = 35
TYPE_PACKED_VECTOR3_ARRAY = 36
TYPE_PACKED_COLOR_ARRAY = 37
TYPE_PACKED_VECTOR4_ARRAY = 38
TYPE_MAX = 39

# Variant::get_type_name
TYPE_NAMES = [
    "Nil", "bool", "int", "float", "String", "Vector2", "Vector2i", "Rect2", "Rect2i", "Vector3", "Vector3i",
    "Transform2D", "Vector4", "Vector4i", "Plane", "Quaternion", "AABB", "Basis", "Transform3D", "Projection",
    "Color", "StringName", "NodePath", "RID", "Object", "Callable", "Signal", "Dictionary", "Array",
    "PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
    "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array",
]
_NAME_TO_TYPE = {n: i for i, n in enumerate(TYPE_NAMES) if n != "Nil"}
_NAME_TO_TYPE["NoneType"] = TYPE_NIL

_PYTYPE_CACHE = {type(None): TYPE_NIL, bool: TYPE_BOOL, int: TYPE_INT, float: TYPE_FLOAT, str: TYPE_STRING,
                 list: TYPE_ARRAY, dict: TYPE_DICTIONARY}


def typeof(x):
    """GDScript `typeof(x)`: the Variant.Type id (TYPE_*) of a gdrt value."""
    t = type(x)
    r = _PYTYPE_CACHE.get(t)
    if r is None:
        r = TYPE_OBJECT
        for c in t.__mro__:
            k = _NAME_TO_TYPE.get(c.__name__)
            if k is not None and k != TYPE_OBJECT:
                r = k
                break
            if c is str:
                r = TYPE_STRING
                break
        _PYTYPE_CACHE[t] = r
    return r


def type_string(t):
    """GDScript `type_string(type)`: the name of a Variant.Type id."""
    if 0 <= t < TYPE_MAX:
        return TYPE_NAMES[t]
    return ""


def type_name_of(x):
    """Name used in Godot's error messages for a value ('int', 'String', 'Nil', the class name of an object)."""
    k = typeof(x)
    if k == TYPE_OBJECT:
        fn = getattr(x, "get_class", None)
        if fn is not None:
            try:
                return str(fn())
            except Exception:
                pass
        return type(x).__name__
    return TYPE_NAMES[k]


def _invalid(op, a, b=None):
    if b is None and op in ("unary-", "unary+", "~", "not"):
        return GDError("Invalid operand '%s' in operator '%s'." % (type_name_of(a), op))
    return GDError("Invalid operands '%s' and '%s' in operator '%s'." % (type_name_of(a), type_name_of(b), op))


# ----------------------------------------------------------------------------------------------------------------
# Number -> text   (String::num, num_real, num_scientific)
# ----------------------------------------------------------------------------------------------------------------
_MAX_DECIMALS = 32


def num(x, decimals=-1):
    """String::num(double, int decimals): fixed notation, trailing zeros stripped but one kept after the period."""
    if x != x:
        return "nan"
    if x == INF:
        return "inf"
    if x == -INF:
        return "-inf"
    if decimals < 0:
        decimals = 14
        a = abs(x)
        if a > 10:
            decimals -= int(math.floor(math.log10(a)))
    if decimals > _MAX_DECIMALS:
        decimals = _MAX_DECIMALS
    # C: decimals < 0 -> "%lf" (6 decimals)
    s = "%f" % x if decimals < 0 else "%.*f" % (decimals, x)
    if "." in s:
        # strip trailing zeros, keep one digit after the period
        z = len(s) - 1
        while z > 0:
            ch = s[z]
            if ch == "0":
                s = s[:z]
            elif ch == ".":
                s = s[:z + 1] + "0"
                break
            else:
                break
            z -= 1
    return s


def _saturated_int_equal(x):
    """`x == (double)(int64_t)x` with the saturating conversion of arm64."""
    return float(sat_i64(x)) == x


def num_real(x, trailing=True):
    """String::num_real(double, bool): Variant float -> String (`str(1.0)` is `1.0`, `str(1.0/3.0)` is `0.33333333333333`)."""
    if x != x or x in (INF, -INF):
        return num(x, 0)
    if _saturated_int_equal(x):
        return str(sat_i64(x)) + (".0" if trailing else "")
    decimals = 14
    a = abs(x)
    if a > 10:
        decimals -= int(math.floor(math.log10(a)))
    return num(x, decimals)


def num_real32(x, trailing=True):
    """String::num_real(float, bool): the text of a float32 value (vector components, colors...)."""
    if x != x or x in (INF, -INF):
        return num(x, 0)
    x = f32(x)
    if _saturated_int_equal(x):
        return str(sat_i64(x)) + (".0" if trailing else "")
    decimals = 6
    a = abs(x)
    if a > 10:
        decimals -= int(math.floor(f32(math.log10(a))))
    return num(x, decimals)


def fstr(x):
    """Text of a GDScript float (`str(x)`)."""
    return num_real(x, True)


def _shortest_digits(x, single):
    """Shortest round-trip decimal digits of a positive finite float: (digit string, decimal exponent of the last digit)."""
    if single:
        import numpy as np
        s = np.format_float_scientific(np.float32(x), unique=True, trim="-")
        mant, _, exp = s.partition("e")
    else:
        s = repr(float(x))
        if "e" in s or "E" in s:
            mant, _, exp = s.lower().partition("e")
        else:
            mant, exp = s, "0"
    if "." in mant:
        ip, fp = mant.split(".")
    else:
        ip, fp = mant, ""
    digits = (ip + fp)
    e10 = int(exp) - len(fp)
    stripped = digits.lstrip("0")
    digits = stripped.rstrip("0")
    e10 += len(stripped) - len(digits)
    if not digits:
        digits = "0"
    return digits, e10


def num_scientific(x, single=False):
    """String::num_scientific: shortest round-trip text (grisu2 format_buffer with min_exp -4, max_exp 15)."""
    if x != x or x in (INF, -INF):
        return num(x, 0)
    neg = math.copysign(1.0, x) < 0
    x = -x if neg else x
    if x == 0:
        return "-0" if neg else "0"
    digits, e = _shortest_digits(x, single)
    k = len(digits)
    n = k + e
    if k <= n <= 15:
        out = digits + "0" * (n - k)
    elif 0 < n <= 15:
        out = digits[:n] + "." + digits[n:]
    elif -4 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        ex = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("-" if ex < 0 else "+") + "%02d" % abs(ex)
    return "-" + out if neg else out


# ----------------------------------------------------------------------------------------------------------------
# Escapes (String::c_escape ...), used by stringify and strings
# ----------------------------------------------------------------------------------------------------------------
def c_escape(s):
    return (s.replace("\\", "\\\\").replace("\a", "\\a").replace("\b", "\\b").replace("\f", "\\f")
             .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t").replace("\v", "\\v")
             .replace("'", "\\'").replace('"', '\\"'))


def c_escape_multiline(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


# ----------------------------------------------------------------------------------------------------------------
# Stringification   (Variant::stringify, str(x))
# ----------------------------------------------------------------------------------------------------------------
_MAX_RECURSION = 100
_PACKED = (TYPE_PACKED_BYTE_ARRAY, TYPE_PACKED_INT32_ARRAY, TYPE_PACKED_INT64_ARRAY, TYPE_PACKED_FLOAT32_ARRAY,
           TYPE_PACKED_FLOAT64_ARRAY, TYPE_PACKED_STRING_ARRAY, TYPE_PACKED_VECTOR2_ARRAY,
           TYPE_PACKED_VECTOR3_ARRAY, TYPE_PACKED_COLOR_ARRAY, TYPE_PACKED_VECTOR4_ARRAY)


def _clean(x, depth):
    """stringify_variant_clean: strings are quoted inside containers."""
    s = to_str(x, depth)
    k = typeof(x)
    if k == TYPE_STRING:
        return '"' + c_escape(s) + '"'
    if k == TYPE_STRING_NAME:
        return '&"' + c_escape(s) + '"'
    if k == TYPE_NODE_PATH:
        return '^"' + c_escape(s) + '"'
    return s


def to_str(x, depth=0):
    """GDScript `str(x)` / Variant::stringify."""
    t = type(x)
    if t is str:
        return x
    if t is int:
        return str(x)
    if t is float:
        return num_real(x, True)
    if t is bool:
        return "true" if x else "false"
    if x is None:
        return "<null>"
    k = typeof(x)
    if k == TYPE_STRING or k == TYPE_STRING_NAME or k == TYPE_NODE_PATH:
        return str.__str__(x)
    if k == TYPE_ARRAY:
        if depth > _MAX_RECURSION:
            return "[...]"
        depth += 1
        return "[" + ", ".join([_clean(v, depth) for v in x]) + "]"
    if k == TYPE_DICTIONARY:
        if depth > _MAX_RECURSION:
            return "{ ... }"
        depth += 1
        if not x:
            return "{ }"
        return "{ " + ", ".join([_clean(kk, depth) + ": " + _clean(vv, depth) for kk, vv in x.items()]) + " }"
    if k in _PACKED:
        return "[" + ", ".join([_clean(v, depth) for v in x]) + "]"
    if k == TYPE_OBJECT:
        fn = getattr(x, "_gd_to_string", None)
        if fn is not None:
            return fn()
        fn = getattr(x, "to_string", None)
        if fn is not None:
            return str(fn())
        return "<%s#%d>" % (type(x).__name__, id(x) & 0xFFFFFFFF)
    if k == TYPE_RID:
        return "RID(%d)" % getattr(x, "id", 0)
    return str(x)


variant_to_str = to_str


# ----------------------------------------------------------------------------------------------------------------
# Hashing (hash())
# ----------------------------------------------------------------------------------------------------------------
def hash_djb2(s):
    h = 5381
    for ch in s:
        h = ((h << 5) + h + ord(ch)) & _M32
    return h


def _rotl32(x, r):
    return ((x << r) | (x >> (32 - r))) & _M32


def murmur3_one_32(v, seed=0x7F07C65):
    v = (v & _M32) * 0xCC9E2D51 & _M32
    v = _rotl32(v, 15)
    v = v * 0x1B873593 & _M32
    seed ^= v
    seed = _rotl32(seed, 13)
    return (seed * 5 + 0xE6546B64) & _M32


def murmur3_one_64(v, seed=0x7F07C65):
    seed = murmur3_one_32(v & _M32, seed)
    return murmur3_one_32((v >> 32) & _M32, seed)


def fmix32(h):
    h ^= h >> 16
    h = h * 0x85EBCA6B & _M32
    h ^= h >> 13
    h = h * 0xC2B2AE35 & _M32
    h ^= h >> 16
    return h


def hash_one_uint64(v):
    v &= _M64
    v = ((~v & _M64) + (v << 18)) & _M64
    v ^= v >> 31
    v = v * 21 & _M64
    v ^= v >> 11
    v = (v + (v << 6)) & _M64
    v ^= v >> 22
    return v & _M32


def murmur3_one_double(x, seed=0x7F07C65):
    if x == 0.0:
        bits = 0
    elif x != x:
        bits = struct.unpack("<Q", struct.pack("<d", math.nan))[0]
    else:
        bits = struct.unpack("<Q", struct.pack("<d", x))[0]
    return murmur3_one_64(bits, seed)


def murmur3_one_float(x, seed=0x7F07C65):
    if x == 0.0:
        bits = 0
    elif x != x:
        bits = struct.unpack("<I", struct.pack("<f", math.nan))[0]
    else:
        bits = struct.unpack("<I", struct.pack("<f", x))[0]
    return murmur3_one_32(bits, seed)


def gd_hash(x):
    """GDScript `hash(x)`: exact for null, bool, int, float, String, StringName, Vector2i/3i; a stable structural
    32 bit value (not Godot's) for the other types."""
    t = type(x)
    if t is int:
        return hash_one_uint64(x)
    if t is float:
        return murmur3_one_double(x)
    if t is str:
        return hash_djb2(x)
    if t is bool:
        return 1 if x else 0
    if x is None:
        return 0
    k = typeof(x)
    if k in (TYPE_STRING, TYPE_STRING_NAME):
        return hash_djb2(str.__str__(x))
    if k == TYPE_VECTOR2I:
        return murmur3_one_32(x.y, murmur3_one_32(x.x))
    if k == TYPE_VECTOR3I:
        return murmur3_one_32(x.z, murmur3_one_32(x.y, murmur3_one_32(x.x)))
    if k in (TYPE_ARRAY,):
        h = 0x7F07C65
        for v in x:
            h = murmur3_one_32(gd_hash(v), h)
        return fmix32(h)
    if k == TYPE_DICTIONARY:
        h = 0x7F07C65
        for kk, vv in x.items():
            h = murmur3_one_32(gd_hash(kk) ^ gd_hash(vv), h)
        return fmix32(h)
    try:
        return hash(x) & _M32
    except TypeError:
        return id(x) & _M32


# ----------------------------------------------------------------------------------------------------------------
# Dynamic operators.  Fast paths first; the slow paths follow variant_op.cpp.
# ----------------------------------------------------------------------------------------------------------------
def _is_num(t):
    return t is int or t is float


def add(a, b):
    ta = type(a)
    tb = type(b)
    if ta is float:
        if tb is float or tb is int:
            return a + b
    elif ta is int:
        if tb is int:
            r = a + b
            if -0x8000000000000000 <= r <= 0x7FFFFFFFFFFFFFFF:
                return r
            return i64(r)
        if tb is float:
            return a + b
    return _add_slow(a, b)


def _add_slow(a, b):
    ka = typeof(a)
    kb = typeof(b)
    if ka in (TYPE_STRING, TYPE_STRING_NAME) and kb in (TYPE_STRING, TYPE_STRING_NAME):
        return str.__str__(a) + str.__str__(b)
    if ka == TYPE_ARRAY and kb == TYPE_ARRAY:
        from .containers import Array
        return Array(list(a) + list(b))
    if ka in _PACKED and ka == kb:
        return type(a)(list(a) + list(b))
    if ka == TYPE_BOOL or kb == TYPE_BOOL or ka == TYPE_NIL or kb == TYPE_NIL or ka in (TYPE_INT, TYPE_FLOAT, TYPE_STRING) or kb in (TYPE_INT, TYPE_FLOAT, TYPE_STRING):
        if not (ka in (TYPE_INT, TYPE_FLOAT) and kb in (TYPE_INT, TYPE_FLOAT)):
            # int/float with anything else is only valid for vector * etc. (not +); strings only with strings
            raise _invalid("+", a, b)
    try:
        r = a + b
    except TypeError:
        raise _invalid("+", a, b) from None
    if r is NotImplemented:
        raise _invalid("+", a, b)
    return r


def sub(a, b):
    ta = type(a)
    tb = type(b)
    if ta is float:
        if tb is float or tb is int:
            return a - b
    elif ta is int:
        if tb is int:
            r = a - b
            if -0x8000000000000000 <= r <= 0x7FFFFFFFFFFFFFFF:
                return r
            return i64(r)
        if tb is float:
            return a - b
    return _arith_slow("-", a, b)


def mul(a, b):
    ta = type(a)
    tb = type(b)
    if ta is float:
        if tb is float or tb is int:
            return a * b
    elif ta is int:
        if tb is int:
            r = a * b
            if -0x8000000000000000 <= r <= 0x7FFFFFFFFFFFFFFF:
                return r
            return i64(r)
        if tb is float:
            return a * b
    return _arith_slow("*", a, b)


def _arith_slow(op, a, b):
    ka = typeof(a)
    kb = typeof(b)
    if ka in (TYPE_BOOL, TYPE_NIL, TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH, TYPE_ARRAY, TYPE_DICTIONARY) or \
            kb in (TYPE_BOOL, TYPE_NIL, TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH, TYPE_ARRAY, TYPE_DICTIONARY):
        raise _invalid(op, a, b)
    try:
        if op == "-":
            r = a - b
        elif op == "*":
            r = a * b
        elif op == "/":
            r = a / b
        else:
            raise _invalid(op, a, b)
    except TypeError:
        raise _invalid(op, a, b) from None
    if r is NotImplemented:
        raise _invalid(op, a, b)
    return r


def idiv(a, b):
    """int / int with C semantics (truncation toward zero)."""
    if b == 0:
        raise GDError("Division by zero error in operator '/'.")
    q = a // b
    if q < 0 and q * b != a:
        q += 1
    if q > 0x7FFFFFFFFFFFFFFF:  # INT_MIN / -1
        return INT_MIN
    return q


def imod(a, b):
    """int % int with C semantics (the sign of the dividend)."""
    if b == 0:
        raise GDError("Modulo by zero error in operator '%'.")
    if b == -1:
        return 0
    r = abs(a) % abs(b)
    return -r if a < 0 else r


def fdiv(a, b):
    """float / float (also int mixed in): division by zero gives inf or nan like C."""
    try:
        return a / b
    except ZeroDivisionError:
        a = float(a)
        if a != a or a == 0.0:
            return NAN
        neg = (a < 0) != (math.copysign(1.0, float(b)) < 0)
        return -INF if neg else INF
    except OverflowError:
        return float(a) / float(b)


def div(a, b):
    ta = type(a)
    tb = type(b)
    if ta is float and tb is float:
        try:
            return a / b
        except ZeroDivisionError:
            return fdiv(a, b)
    if ta is int and tb is int:
        return idiv(a, b)
    if (ta is float or ta is int) and (tb is float or tb is int):
        return fdiv(float(a), float(b))
    return _div_slow(a, b)


def _div_slow(a, b):
    ka = typeof(a)
    kb = typeof(b)
    if ka in (TYPE_BOOL, TYPE_NIL, TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH, TYPE_ARRAY, TYPE_DICTIONARY) or \
            kb in (TYPE_BOOL, TYPE_NIL, TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH, TYPE_ARRAY, TYPE_DICTIONARY):
        raise _invalid("/", a, b)
    try:
        r = a / b
    except TypeError:
        raise _invalid("/", a, b) from None
    except ZeroDivisionError:
        raise GDError("Division by zero error in operator '/'.") from None
    if r is NotImplemented:
        raise _invalid("/", a, b)
    return r


def mod(a, b):
    ta = type(a)
    tb = type(b)
    if ta is int and tb is int:
        return imod(a, b)
    ka = typeof(a)
    kb = typeof(b)
    if ka in (TYPE_STRING, TYPE_STRING_NAME):
        from .string import format_op
        return format_op(a, b)
    if ka in (TYPE_VECTOR2I, TYPE_VECTOR3I, TYPE_VECTOR4I):
        try:
            return a % b
        except TypeError:
            raise _invalid("%", a, b) from None
        except ZeroDivisionError:
            raise GDError("Modulo by zero error in operator '%'.") from None
    raise _invalid("%", a, b)


def _cpow(a, b):
    try:
        return math.pow(a, b)
    except ValueError:
        if a == 0.0 and b < 0:  # C: pow(+-0, negative) = +-inf (the sign survives only for odd integer exponents)
            if b == math.floor(b) and int(b) % 2 != 0 and math.copysign(1.0, a) < 0:
                return -INF
            return INF
        return NAN
    except OverflowError:
        if a < 0 and float(b).is_integer() and int(b) % 2 == 1:
            return -INF
        return INF
    except ZeroDivisionError:
        if float(b).is_integer() and int(b) % 2 == 1 and math.copysign(1.0, a) < 0:
            return -INF
        return INF


def pow_(a, b):
    ta = type(a)
    tb = type(b)
    if ta is int and tb is int:
        return sat_i64(_cpow(float(a), float(b)))
    if (ta is float or ta is int) and (tb is float or tb is int):
        return _cpow(float(a), float(b))
    raise _invalid("**", a, b)


def neg(a):
    t = type(a)
    if t is float:
        return -a
    if t is int:
        return a if a == INT_MIN else -a
    if t is bool or a is None:
        raise _invalid("unary-", a)
    try:
        return -a
    except TypeError:
        raise _invalid("unary-", a) from None


def pos(a):
    t = type(a)
    if t is float or t is int:
        return a
    if t is bool or a is None:
        raise _invalid("unary+", a)
    try:
        return +a
    except TypeError:
        raise _invalid("unary+", a) from None


def _int_pair(op, a, b):
    if type(a) is not int or type(b) is not int:
        raise _invalid(op, a, b)


def bit_and(a, b):
    if type(a) is int and type(b) is int:
        return a & b
    raise _invalid("&", a, b)


def bit_or(a, b):
    if type(a) is int and type(b) is int:
        return a | b
    raise _invalid("|", a, b)


def bit_xor(a, b):
    if type(a) is int and type(b) is int:
        return a ^ b
    raise _invalid("^", a, b)


def bit_not(a):
    if type(a) is int:
        return ~a
    raise _invalid("~", a)


def shl(a, b):
    _int_pair("<<", a, b)
    if a < 0 or b < 0:
        raise GDError("Invalid operands for bit shifting. Only positive operands are supported.")
    return i64(a << (b & 63))


def shr(a, b):
    _int_pair(">>", a, b)
    if a < 0 or b < 0:
        raise GDError("Invalid operands for bit shifting. Only positive operands are supported.")
    return a >> (b & 63)


# --- comparison ---------------------------------------------------------------------------------------------------
_NIL_OK_EQ = True


def eq(a, b):
    """`a == b` for Variants (variant_op.cpp): valid pairs only, else GDError."""
    ta = type(a)
    tb = type(b)
    if ta is tb and (ta is float or ta is int or ta is str or ta is bool):
        return a == b
    if (ta is int and tb is float) or (ta is float and tb is int):
        return float(a) == float(b)
    return _eq_slow(a, b)


def _eq_slow(a, b):
    ka = typeof(a)
    kb = typeof(b)
    if ka == kb:
        if ka == TYPE_OBJECT:
            return a is b
        if ka == TYPE_NIL:
            return True
        return a == b
    if ka == TYPE_NIL:
        return False
    if kb == TYPE_NIL:
        return False
    if ka in (TYPE_STRING, TYPE_STRING_NAME) and kb in (TYPE_STRING, TYPE_STRING_NAME):
        return str.__str__(a) == str.__str__(b)
    if (ka == TYPE_INT and kb == TYPE_FLOAT) or (ka == TYPE_FLOAT and kb == TYPE_INT):
        return float(a) == float(b)
    if ka == TYPE_OBJECT and kb == TYPE_NIL:
        return False
    raise _invalid("==", a, b)


def ne(a, b):
    ta = type(a)
    tb = type(b)
    if ta is tb and (ta is float or ta is int or ta is str or ta is bool):
        return a != b
    try:
        return not eq(a, b)
    except GDError:
        raise GDError("Invalid operands '%s' and '%s' in operator '!='." % (type_name_of(a), type_name_of(b))) from None


def eq_strict(a, b):
    """Variant::operator== : values of different Variant types are unequal (used by Array.has/find/erase, Dictionary keys)."""
    ta = type(a)
    if ta is type(b) and (ta is float or ta is int or ta is str or ta is bool):
        return a == b
    ka = typeof(a)
    if ka != typeof(b):
        return False
    if ka == TYPE_OBJECT:
        return a is b
    return a == b


def _cmp_check(op, a, b):
    ka = typeof(a)
    kb = typeof(b)
    ok = False
    if ka in (TYPE_INT, TYPE_FLOAT) and kb in (TYPE_INT, TYPE_FLOAT):
        ok = True
    elif ka == kb and ka in (TYPE_BOOL, TYPE_STRING, TYPE_STRING_NAME, TYPE_VECTOR2, TYPE_VECTOR2I, TYPE_VECTOR3,
                             TYPE_VECTOR3I, TYPE_VECTOR4, TYPE_VECTOR4I, TYPE_RID, TYPE_ARRAY):
        ok = True
    if not ok:
        raise _invalid(op, a, b)
    return ka


def lt(a, b):
    ta = type(a)
    tb = type(b)
    if (ta is float or ta is int) and (tb is float or tb is int):
        return a < b
    if ta is str and tb is str:
        return a < b
    k = _cmp_check("<", a, b)
    if k == TYPE_ARRAY:
        return _array_lt(a, b)
    return a < b


def le(a, b):
    ta = type(a)
    tb = type(b)
    if (ta is float or ta is int) and (tb is float or tb is int):
        return a <= b
    if ta is str and tb is str:
        return a <= b
    k = _cmp_check("<=", a, b)
    if k == TYPE_ARRAY:
        return not _array_lt(b, a)
    return a <= b


def gt(a, b):
    ta = type(a)
    tb = type(b)
    if (ta is float or ta is int) and (tb is float or tb is int):
        return a > b
    if ta is str and tb is str:
        return a > b
    k = _cmp_check(">", a, b)
    if k == TYPE_ARRAY:
        return _array_lt(b, a)
    return a > b


def ge(a, b):
    ta = type(a)
    tb = type(b)
    if (ta is float or ta is int) and (tb is float or tb is int):
        return a >= b
    if ta is str and tb is str:
        return a >= b
    k = _cmp_check(">=", a, b)
    if k == TYPE_ARRAY:
        return not _array_lt(a, b)
    return a >= b


def _array_lt(a, b):
    """Array < Array: lexicographic by Variant comparison, a shorter prefix is smaller (Array::operator<)."""
    n = min(len(a), len(b))
    for i in range(n):
        x = a[i]
        y = b[i]
        if eq_strict(x, y):
            continue
        return lt(x, y)
    return len(a) < len(b)


def in_(a, c):
    """GDScript `a in c`."""
    k = typeof(c)
    if k == TYPE_DICTIONARY:
        h = getattr(c, "has", None)
        if h is not None:
            return h(a)
        return a in c
    if k == TYPE_ARRAY or k in _PACKED:
        for x in c:
            if x is a or eq_strict(a, x):
                return True
        return False
    if k in (TYPE_STRING, TYPE_STRING_NAME):
        ka = typeof(a)
        if ka not in (TYPE_STRING, TYPE_STRING_NAME):
            raise _invalid("in", a, c)
        return str.__str__(a) in str.__str__(c)
    if k == TYPE_OBJECT and c is not None:
        fn = getattr(c, "_gd_has_property", None)
        if fn is not None:
            return fn(a)
    raise _invalid("in", a, c)


def not_(a):
    return not is_true(a)


def is_true(x):
    """Variant::booleanize: the value of `if x:` / `not x`."""
    t = type(x)
    if t is bool:
        return x
    if t is int or t is float or t is str:
        return bool(x)
    if x is None:
        return False
    k = typeof(x)
    if k == TYPE_OBJECT:
        fn = getattr(x, "_gd_is_valid", None)
        return True if fn is None else bool(fn())
    return bool(x)


# ----------------------------------------------------------------------------------------------------------------
# Conversions: int(), float(), bool(), str()
# ----------------------------------------------------------------------------------------------------------------
def to_int(x):
    t = type(x)
    if t is int:
        return x
    if t is float:
        return sat_i64(x)
    if t is bool:
        return 1 if x else 0
    if t is str or isinstance(x, str):
        from .string import str_to_int
        return str_to_int(str.__str__(x))
    raise GDError("Invalid type in function 'int'. Cannot convert argument 1 from %s to int." % type_name_of(x))


def to_float(x):
    t = type(x)
    if t is float:
        return x
    if t is int:
        return float(x)
    if t is bool:
        return 1.0 if x else 0.0
    if t is str or isinstance(x, str):
        from .string import str_to_float
        return str_to_float(str.__str__(x))
    raise GDError("Invalid type in function 'float'. Cannot convert argument 1 from %s to float." % type_name_of(x))


def to_bool(x):
    t = type(x)
    if t is bool:
        return x
    if t is int or t is float:
        return x != 0
    raise GDError("Invalid type in function 'bool'. Cannot convert argument 1 from %s to bool." % type_name_of(x))


# ----------------------------------------------------------------------------------------------------------------
# var_to_str / str_to_var   (core/variant/variant_parser.cpp)
# ----------------------------------------------------------------------------------------------------------------
def _rtos_fix(x):
    if x == 0.0:
        return "0"
    if x != x or x in (INF, -INF):
        return num_scientific(x)
    if f32(x) == x:
        return num_scientific(x, single=True)
    return num_scientific(x)


def _write_floats(name, vals):
    return name + "(" + ", ".join(_rtos_fix(v) for v in vals) + ")"


def _comps(x, names):
    return [getattr(x, n) for n in names]


def _is_cls(x, name):
    return type(x).__name__ == name


def var_to_str(x, _depth=0):
    """GDScript `var_to_str(x)`: the text format of VariantWriter::write (non-compat)."""
    t = type(x)
    if x is None:
        return "null"
    if t is bool:
        return "true" if x else "false"
    if t is int:
        return str(x)
    if t is float:
        s = _rtos_fix(x)
        if s not in ("inf", "-inf", "nan") and "." not in s and "e" not in s and "E" not in s:
            s += ".0"
        return s
    k = typeof(x)
    if k == TYPE_STRING:
        return '"' + c_escape_multiline(x) + '"'
    if k == TYPE_STRING_NAME:
        return '&"' + c_escape(str.__str__(x)) + '"'
    if k == TYPE_NODE_PATH:
        return 'NodePath("' + c_escape(str.__str__(x)) + '")'
    if k == TYPE_VECTOR2:
        return _write_floats("Vector2", (x.x, x.y))
    if k == TYPE_VECTOR2I:
        return "Vector2i(%d, %d)" % (x.x, x.y)
    if k == TYPE_VECTOR3:
        return _write_floats("Vector3", (x.x, x.y, x.z))
    if k == TYPE_VECTOR3I:
        return "Vector3i(%d, %d, %d)" % (x.x, x.y, x.z)
    if k == TYPE_VECTOR4:
        return _write_floats("Vector4", (x.x, x.y, x.z, x.w))
    if k == TYPE_VECTOR4I:
        return "Vector4i(%d, %d, %d, %d)" % (x.x, x.y, x.z, x.w)
    if k == TYPE_RECT2:
        return _write_floats("Rect2", (x.position.x, x.position.y, x.size.x, x.size.y))
    if k == TYPE_RECT2I:
        return "Rect2i(%d, %d, %d, %d)" % (x.position.x, x.position.y, x.size.x, x.size.y)
    if k == TYPE_PLANE:
        return _write_floats("Plane", (x.normal.x, x.normal.y, x.normal.z, x.d))
    if k == TYPE_AABB:
        return _write_floats("AABB", (x.position.x, x.position.y, x.position.z, x.size.x, x.size.y, x.size.z))
    if k == TYPE_QUATERNION:
        return _write_floats("Quaternion", (x.x, x.y, x.z, x.w))
    if k == TYPE_COLOR:
        return _write_floats("Color", (x.r, x.g, x.b, x.a))
    if k == TYPE_TRANSFORM2D:
        return _write_floats("Transform2D", (x.x.x, x.x.y, x.y.x, x.y.y, x.origin.x, x.origin.y))
    if k == TYPE_BASIS:
        # VariantWriter writes rows[i][j]; Basis.x/y/z are columns, so row i = (x[i], y[i], z[i]).
        vals = []
        for i in range(3):
            vals += [x.x[i], x.y[i], x.z[i]]
        return _write_floats("Basis", vals)
    if k == TYPE_TRANSFORM3D:
        b = x.basis
        vals = []
        for i in range(3):
            vals += [b.x[i], b.y[i], b.z[i]]
        vals += [x.origin.x, x.origin.y, x.origin.z]
        return _write_floats("Transform3D", vals)
    if k == TYPE_PROJECTION:
        vals = []
        for c in (x.x, x.y, x.z, x.w):
            vals += [c.x, c.y, c.z, c.w]
        return _write_floats("Projection", vals)
    if k == TYPE_RID:
        i = getattr(x, "id", 0)
        return "RID()" if not i else "RID(%d)" % i
    if k == TYPE_SIGNAL:
        return "Signal()"
    if k == TYPE_CALLABLE:
        return "Callable()"
    if k == TYPE_OBJECT:
        return "null"
    if k == TYPE_DICTIONARY:
        if _depth > _MAX_RECURSION:
            return "{}"
        keys = list(x.keys())
        try:
            keys.sort(key=_string_like_key)
        except TypeError:
            pass
        if not keys:
            body = "{}"
        else:
            body = "{\n" + ",\n".join(var_to_str(kk, _depth + 1) + ": " + var_to_str(x[kk], _depth + 1) for kk in keys) + "\n}"
        if _is_typed(x):
            return "Dictionary[%s, %s](%s)" % (_ctype_name(x.get_typed_key_builtin(), x.get_typed_key_class_name()),
                                              _ctype_name(x.get_typed_value_builtin(), x.get_typed_value_class_name()), body)
        return body
    if k == TYPE_ARRAY:
        if _depth > _MAX_RECURSION:
            return "[]"
        body = "[" + ", ".join(var_to_str(v, _depth + 1) for v in x) + "]"
        if _is_typed(x):
            return "Array[%s](%s)" % (_ctype_name(x.get_typed_builtin(), x.get_typed_class_name()), body)
        return body
    if k in _PACKED:
        nm = TYPE_NAMES[k]
        if k == TYPE_PACKED_BYTE_ARRAY:
            if len(x) == 0:
                return "PackedByteArray()"
            import base64
            return 'PackedByteArray("' + base64.b64encode(bytes(x)).decode("ascii") + '")'
        if k in (TYPE_PACKED_INT32_ARRAY, TYPE_PACKED_INT64_ARRAY):
            return nm + "(" + ", ".join(str(v) for v in x) + ")"
        if k in (TYPE_PACKED_FLOAT32_ARRAY, TYPE_PACKED_FLOAT64_ARRAY):
            return nm + "(" + ", ".join(_rtos_fix(v) for v in x) + ")"
        if k == TYPE_PACKED_STRING_ARRAY:
            return nm + "(" + ", ".join('"' + c_escape_multiline(v) + '"' for v in x) + ")"
        if k == TYPE_PACKED_VECTOR2_ARRAY:
            return nm + "(" + ", ".join(_rtos_fix(c) for v in x for c in (v.x, v.y)) + ")"
        if k == TYPE_PACKED_VECTOR3_ARRAY:
            return nm + "(" + ", ".join(_rtos_fix(c) for v in x for c in (v.x, v.y, v.z)) + ")"
        if k == TYPE_PACKED_VECTOR4_ARRAY:
            return nm + "(" + ", ".join(_rtos_fix(c) for v in x for c in (v.x, v.y, v.z, v.w)) + ")"
        if k == TYPE_PACKED_COLOR_ARRAY:
            return nm + "(" + ", ".join(_rtos_fix(c) for v in x for c in (v.r, v.g, v.b, v.a)) + ")"
    raise GDError("var_to_str: unsupported value of type %s" % type_name_of(x))


def _is_typed(x):
    f = getattr(x, "is_typed", None)
    return f is not None and f()


def _ctype_name(tid, class_name):
    if tid == TYPE_NIL:
        return "Variant"
    if tid == TYPE_OBJECT:
        return class_name or "Object"
    return TYPE_NAMES[tid]


def _ctype_id(name):
    name = name.strip()
    if name == "Variant":
        return TYPE_NIL, ""
    k = _NAME_TO_TYPE.get(name)
    if k is not None and k != TYPE_OBJECT:
        return k, ""
    return TYPE_OBJECT, name


def _string_like_key(v):
    """StringLikeVariantOrder: strings sort among themselves by text, other types by type id first."""
    k = typeof(v)
    if k in (TYPE_STRING, TYPE_STRING_NAME, TYPE_NODE_PATH):
        return (TYPE_STRING, str.__str__(v))
    return (k, v if k in (TYPE_INT, TYPE_FLOAT, TYPE_BOOL) else 0)


class _VarParser:
    def __init__(self, text):
        self.s = text
        self.i = 0
        self.n = len(text)

    def err(self, msg):
        line = self.s.count("\n", 0, self.i) + 1
        raise GDParseError("Parse Error: %s at line %d" % (msg, line))

    def ws(self):
        s = self.s
        while self.i < self.n:
            c = s[self.i]
            if c in " \t\r\n":
                self.i += 1
            elif c == ";":
                while self.i < self.n and s[self.i] != "\n":
                    self.i += 1
            else:
                break

    def parse(self):
        v = self.value()
        self.ws()
        if self.i != self.n:
            self.err("Unexpected token")
        return v

    def string(self):
        s = self.s
        self.i += 1
        out = []
        while True:
            if self.i >= self.n:
                self.err("Unterminated String")
            c = s[self.i]
            self.i += 1
            if c == '"':
                return "".join(out)
            if c == "\\":
                if self.i >= self.n:
                    self.err("Unterminated String")
                e = s[self.i]
                self.i += 1
                m = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", "a": "\a", "v": "\v"}
                if e in m:
                    out.append(m[e])
                elif e == "u" or e == "U":
                    cnt = 4 if e == "u" else 6
                    h = s[self.i:self.i + cnt]
                    self.i += cnt
                    out.append(chr(int(h, 16)))
                else:
                    out.append(e)
            else:
                out.append(c)

    def number(self):
        s = self.s
        j = self.i
        if s[j] == "-":
            j += 1
        if s.startswith("0x", j):
            j += 2
            while j < self.n and s[j] in "0123456789abcdefABCDEF":
                j += 1
            v = int(s[self.i:j], 16)
            self.i = j
            return v
        while j < self.n and s[j].isdigit():
            j += 1
        is_float = False
        if j < self.n and s[j] == ".":
            is_float = True
            j += 1
            while j < self.n and s[j].isdigit():
                j += 1
        if j < self.n and s[j] in "eE":
            k = j + 1
            if k < self.n and s[k] in "+-":
                k += 1
            if k < self.n and s[k].isdigit():
                is_float = True
                j = k
                while j < self.n and s[j].isdigit():
                    j += 1
        txt = s[self.i:j]
        self.i = j
        return float(txt) if is_float else i64(int(txt))

    def args(self):
        """Parse `( a, b, ... )` of a constructor; the '(' is the current char."""
        self.ws()
        if self.s[self.i] != "(":
            self.err("Expected '('")
        self.i += 1
        out = []
        self.ws()
        if self.s[self.i] == ")":
            self.i += 1
            return out
        while True:
            out.append(self.value())
            self.ws()
            c = self.s[self.i]
            self.i += 1
            if c == ")":
                return out
            if c != ",":
                self.err("Expected ',' or ')'")

    def value(self):
        self.ws()
        if self.i >= self.n:
            self.err("Unexpected EOF")
        s = self.s
        c = s[self.i]
        if c == '"':
            return self.string()
        if c == "&" and s.startswith('&"', self.i):
            self.i += 1
            from .string import StringName
            return StringName(self.string())
        if c == "^" and s.startswith('^"', self.i):
            self.i += 1
            from .string import NodePath
            return NodePath(self.string())
        if c == "-" or c.isdigit():
            if c == "-" and s.startswith("-inf", self.i):
                self.i += 4
                return -INF
            return self.number()
        if c == "[":
            self.i += 1
            from .containers import Array
            arr = Array()
            self.ws()
            if s[self.i] == "]":
                self.i += 1
                return arr
            while True:
                arr.append(self.value())
                self.ws()
                c2 = s[self.i]
                self.i += 1
                if c2 == "]":
                    return arr
                if c2 != ",":
                    self.err("Expected ',' or ']'")
        if c == "{":
            self.i += 1
            from .containers import Dictionary
            d = Dictionary()
            self.ws()
            if s[self.i] == "}":
                self.i += 1
                return d
            while True:
                k = self.value()
                self.ws()
                if s[self.i] != ":":
                    self.err("Expected ':'")
                self.i += 1
                d[k] = self.value()
                self.ws()
                c2 = s[self.i]
                self.i += 1
                if c2 == "}":
                    return d
                if c2 != ",":
                    self.err("Expected ',' or '}'")
        if c.isalpha() or c == "_":
            j = self.i
            while j < self.n and (s[j].isalnum() or s[j] == "_"):
                j += 1
            name = s[self.i:j]
            if name == "true":
                self.i = j
                return True
            if name == "false":
                self.i = j
                return False
            if name == "null":
                self.i = j
                return None
            if name == "nan":
                self.i = j
                return NAN
            if name == "inf":
                self.i = j
                return INF
            if name == "inf_neg":
                self.i = j
                return -INF
            self.i = j
            if name in ("Array", "Dictionary") and self.s[self.i:self.i + 1] == "[":
                # typed container: Array[int]([...]) / Dictionary[String, int]({...})
                depth = 0
                k = self.i
                while True:
                    if s[k] == "[":
                        depth += 1
                    elif s[k] == "]":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                tnames = [t for t in s[self.i + 1:k].split(",")]
                self.i = k + 1
                a = self.args()
                return _typed_container(name, tnames, a[0])
            a = self.args()
            return _construct(name, a, self)
        self.err("Unexpected character %r" % c)


def _find_class(name):
    import importlib
    for modname in ("vec", "xform", "color", "containers", "string"):
        try:
            m = importlib.import_module("gdrt." + modname)
        except ImportError:
            continue
        cls = getattr(m, name, None)
        if cls is not None and isinstance(cls, type):
            return cls
    return None


def _typed_container(name, tnames, body):
    if name == "Array":
        cls = _find_class("Array")
        tid, cname = _ctype_id(tnames[0])
        return cls.typed(tid, cname, None, list(body))
    cls = _find_class("Dictionary")
    kt, kc = _ctype_id(tnames[0])
    vt, vc = _ctype_id(tnames[1])
    return cls.typed(kt, vt, kc, None, vc, None, dict(body))


def _construct(name, a, p):
    cls = _find_class(name)
    if cls is None:
        if name == "RID":
            return None
        p.err("Unknown constructor '%s'" % name)
    n = len(a)
    if name == "PackedByteArray" and n == 1 and type(a[0]) is str:
        import base64
        return cls(list(base64.b64decode(a[0])))
    if name in ("PackedVector2Array", "PackedVector3Array", "PackedVector4Array", "PackedColorArray"):
        k = {"PackedVector2Array": 2, "PackedVector3Array": 3, "PackedVector4Array": 4, "PackedColorArray": 4}[name]
        elem = _find_class(name[6:-5])
        return cls([elem(*a[i:i + k]) for i in range(0, n, k)])
    if name.startswith("Packed"):
        return cls(a)
    # the text format writes matrices as flat component lists
    if name == "AABB" and n == 6:
        V3 = _find_class("Vector3")
        return cls(V3(*a[:3]), V3(*a[3:]))
    if name == "Basis" and n == 9:
        V3 = _find_class("Vector3")
        return cls(V3(a[0], a[3], a[6]), V3(a[1], a[4], a[7]), V3(a[2], a[5], a[8]))
    if name == "Transform3D" and n == 12:
        V3 = _find_class("Vector3")
        B = _find_class("Basis")
        return cls(B(V3(a[0], a[3], a[6]), V3(a[1], a[4], a[7]), V3(a[2], a[5], a[8])), V3(a[9], a[10], a[11]))
    if name == "Transform2D" and n == 6:
        V2 = _find_class("Vector2")
        return cls(V2(a[0], a[1]), V2(a[2], a[3]), V2(a[4], a[5]))
    if name == "Projection" and n == 16:
        V4 = _find_class("Vector4")
        return cls(V4(*a[0:4]), V4(*a[4:8]), V4(*a[8:12]), V4(*a[12:16]))
    return cls(*a)


def str_to_var(text):
    """GDScript `str_to_var(text)`: parse the text format of var_to_str. Returns null on a parse error."""
    try:
        return _VarParser(text).parse()
    except (GDParseError, IndexError, ValueError):
        return None


# ----------------------------------------------------------------------------------------------------------------
# Engine errors (ERR_FAIL_*, push_error): Godot prints them and the script goes on with a default value.
# In strict mode (the default of gdsim) they raise, so a test cannot miss them.
# ----------------------------------------------------------------------------------------------------------------
error_log = []


def engine_error(msg, default=None):
    error_log.append(msg)
    if config.strict:
        raise GDError(msg)
    out = getattr(config, "err", None) or sys.stderr
    out.write("ERROR: %s\n" % msg)
    return default

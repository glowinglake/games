"""gdlite runtime: Godot semantics for operators, str(), method dispatch on String / Array / Dictionary, global functions and constants."""
import functools
import hashlib
import math
import random
import re
import types

from .values import (Vector2, Vector2i, Vector3, Color, Rect2, Rect2i, Transform2D, PackedArrayBase, PACKED_CLASSES,
                     PackedStringArray, PackedFloat32Array, PackedFloat64Array, PackedInt32Array, PackedInt64Array,
                     PackedByteArray, PackedVector2Array, PackedVector3Array, PackedColorArray, VALUE_CLASSES, cp,
                     fmt_float, fdiv, _idiv, _round, _sign, _snap, INF, NAN)


class GDError(RuntimeError):
    """A runtime error that Godot would also report (null call, bad index, division by zero ...)."""


class GDAssert(AssertionError):
    pass


class GDEnum(dict):
    """enum Name {A, B}: a dictionary whose keys are also attributes (Name.A)."""

    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError("enum has no member '%s'" % k) from None


class State:
    """Mutable process-wide state (warnings, prints) that the tools read."""
    warnings = []
    errors = []
    prints = []
    dummy_consts = {}
    echo = False
    hooks = {}
    rng = random.Random(12345)


# ------------------------------------------------------------------ text of values

def quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def g_str(v="", *more):
    c = v.__class__
    if c is str:
        return v
    if more:
        return "".join(g_str(x) for x in (v,) + more)
    if v is None:
        return "<null>"
    if c is bool:
        return "true" if v else "false"
    if c is int:
        return str(v)
    if c is float:
        return fmt_float(v)
    if c in VALUE_CLASSES:
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_elem(x) for x in v) + "]"
    if c is dict:
        if not v:
            return "{  }"
        return "{ " + ", ".join("%s: %s" % (_elem(k), _elem(x)) for k, x in v.items()) + " }"
    if isinstance(v, (types.FunctionType, types.MethodType, functools.partial, Callable)):
        return "Callable"
    if isinstance(v, type):
        return v.__name__
    f = getattr(v, "_g_to_string", None)
    if f is not None:
        return f()
    return "<%s#%d>" % (type(v).__name__, id(v) % 100000)


def _elem(x):
    return quote(x) if x.__class__ is str else g_str(x)


TYPE_NAMES = {"nil": 0, "bool": 1, "int": 2, "float": 3, "string": 4, "vector2": 5, "vector2i": 6, "rect2": 7, "rect2i": 8,
              "vector3": 9, "vector3i": 10, "transform2d": 11, "vector4": 12, "vector4i": 13, "plane": 14, "quaternion": 15,
              "aabb": 16, "basis": 17, "transform3d": 18, "projection": 19, "color": 20, "string_name": 21, "node_path": 22,
              "rid": 23, "object": 24, "callable": 25, "signal": 26, "dictionary": 27, "array": 28,
              "packed_byte_array": 29, "packed_int32_array": 30, "packed_int64_array": 31, "packed_float32_array": 32,
              "packed_float64_array": 33, "packed_string_array": 34, "packed_vector2_array": 35,
              "packed_vector3_array": 36, "packed_color_array": 37, "packed_vector4_array": 38, "max": 39}

_TYPEOF = {bool: 1, int: 2, float: 3, str: 4, Vector2: 5, Vector2i: 6, Rect2: 7, Rect2i: 8, Vector3: 9, Transform2D: 11,
           Color: 20, dict: 27, list: 28, PackedByteArray: 29, PackedInt32Array: 30, PackedInt64Array: 31,
           PackedFloat32Array: 32, PackedFloat64Array: 33, PackedStringArray: 34, PackedVector2Array: 35,
           PackedVector3Array: 36, PackedColorArray: 37}


def g_typeof(v):
    if v is None:
        return 0
    t = _TYPEOF.get(v.__class__)
    if t is not None:
        return t
    if isinstance(v, list):
        return 28
    if isinstance(v, (types.FunctionType, types.MethodType, functools.partial, Callable)):
        return 25
    if v.__class__.__name__ == "Signal":
        return 26
    return 24


# ------------------------------------------------------------------ conversions

_INT_RE = re.compile(r"\s*[-+]?\d+")
_FLOAT_RE = re.compile(r"\s*[-+]?(?:\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)")


def str_to_int(s):
    m = _INT_RE.match(s)
    return int(m.group()) if m else 0


def str_to_float(s):
    m = _FLOAT_RE.match(s)
    return float(m.group()) if m else 0.0


def g_int(v=0):
    c = v.__class__
    if c is int:
        return v
    if c is float:
        if v != v or v in (INF, -INF):
            return 0
        return int(v)
    if c is bool:
        return 1 if v else 0
    if c is str:
        return str_to_int(v)
    if v is None:
        return 0
    if c is Vector2:
        return Vector2i(v)
    raise GDError("Cannot convert %s to int" % c.__name__)


def g_float(v=0.0):
    c = v.__class__
    if c is float:
        return v
    if c is int or c is bool:
        return float(v)
    if c is str:
        return str_to_float(v)
    if v is None:
        return 0.0
    raise GDError("Cannot convert %s to float" % c.__name__)


def g_bool(v=False):
    return bool(v)


# ------------------------------------------------------------------ operators

def g_div(a, b):
    ca, cb = a.__class__, b.__class__
    if ca is int and cb is int:
        if b == 0:
            raise GDError("Division by zero error in operator '/'.")
        q = abs(a) // abs(b)
        return q if (a >= 0) == (b >= 0) else -q
    if (ca is float or ca is int) and (cb is float or cb is int):
        return fdiv(a, b)
    return a / b


_FMT = re.compile(r"%([-+ 0#]*)(\*|\d+)?(?:\.(\*|\d+))?([sdifxXocuv%])")


def format_percent(fmt, args):
    if not isinstance(args, list):
        args = [args]
    it = iter(args)
    used = [0]

    def nxt():
        used[0] += 1
        try:
            return next(it)
        except StopIteration:
            raise GDError("not enough arguments for format string")

    def repl(m):
        flags, width, prec, conv = m.group(1), m.group(2), m.group(3), m.group(4)
        if conv == "%":
            return "%"
        if width == "*":
            width = str(g_int(nxt()))
        if prec == "*":
            prec = str(g_int(nxt()))
        v = nxt()
        if conv == "s" or conv == "v":
            txt = g_str(v)
            if prec is not None and conv == "s":
                txt = txt[:int(prec)]
        elif conv in "dui":
            n = g_int(v) if not isinstance(v, str) else str_to_int(v)
            txt = str(abs(n))
            sign = "-" if n < 0 else ("+" if "+" in flags else (" " if " " in flags else ""))
            if width is not None and "0" in flags and "-" not in flags:
                txt = txt.rjust(int(width) - len(sign), "0")
            txt = sign + txt
        elif conv == "f":
            x = g_float(v)
            p = int(prec) if prec is not None else 6
            txt = "%.*f" % (p, x)
            if "+" in flags and x >= 0:
                txt = "+" + txt
            if width is not None and "0" in flags and "-" not in flags:
                neg = txt.startswith(("-", "+"))
                body = txt[1:] if neg else txt
                txt = (txt[0] if neg else "") + body.rjust(int(width) - (1 if neg else 0), "0")
        elif conv in "xXo":
            n = g_int(v)
            txt = format(n, {"x": "x", "X": "X", "o": "o"}[conv])
            if width is not None and "0" in flags:
                txt = txt.rjust(int(width), "0")
        elif conv == "c":
            txt = chr(g_int(v))
        else:
            txt = g_str(v)
        if width is not None:
            w = int(width)
            txt = txt.ljust(w) if "-" in flags else txt.rjust(w)
        return txt

    out = _FMT.sub(repl, fmt)
    if used[0] < len(args):
        raise GDError("not all arguments converted during string formatting")
    return out


def g_mod(a, b):
    ca = a.__class__
    if ca is str:
        return format_percent(a, b)
    cb = b.__class__
    if ca is int and cb is int:
        if b == 0:
            raise GDError("Invalid operands to operator %, division by zero.")
        return int(math.fmod(a, b))
    if (ca is float or ca is int) and (cb is float or cb is int):
        return math.fmod(a, b) if b != 0 else NAN
    return a % b


def g_iter(x):
    c = x.__class__
    if c is int:
        return range(x)
    if c is list or c is range:
        return x
    if c is dict:
        return list(x)
    if c is str:
        return list(x)
    if c is float:
        return range(int(x))
    if x is None:
        raise GDError("Cannot iterate over a null value.")
    if isinstance(x, (list, tuple)):
        return x
    if c is Vector2i:
        return range(x.x, x.y)
    raise GDError("Cannot iterate over a value of type %s." % c.__name__)


def g_is(v, t):
    """Godot `v is T`."""
    if t is None:
        return v is None
    if isinstance(t, type):
        if t in (int, float, bool):
            return v.__class__ is t
        return isinstance(v, t)
    m = TYPE_CHECKS.get(t)
    if m is not None:
        return m(v)
    return False


def g_await(v=None):
    return v


def g_assert(cond, msg=""):
    if not cond:
        raise GDAssert("Assertion failed" + (": " + g_str(msg) if msg else ""))


def g_bool_op(v):
    return bool(v)


def g_f(v):
    """Implicit int -> float conversion of float typed variables, parameters and returns."""
    return float(v) if v.__class__ is int else v


# ------------------------------------------------------------------ Callable (minimal)

class Callable:
    def __init__(self, obj=None, name=None):
        self.fn = None
        if callable(obj) and name is None:
            self.fn = obj
        elif obj is not None and name is not None:
            self.fn = getattr(obj, name, None)
            if self.fn is None:
                raise GDError("Callable: %s has no method '%s'" % (type(obj).__name__, name))
        self.bound = ()
        self.obj = obj

    def __call__(self, *a):
        return self.fn(*(a + self.bound))

    def call(self, *a):
        return self(*a)

    def callv(self, args):
        return self(*args)

    def bind(self, *b):
        c = Callable(self.fn)
        c.bound = b + self.bound
        return c

    def is_valid(self):
        return self.fn is not None

    def is_null(self):
        return self.fn is None

    def get_object(self):
        return self.obj

    def __eq__(self, o):
        return isinstance(o, Callable) and self.fn == o.fn and self.bound == o.bound

    def __hash__(self):
        return hash((self.fn, self.bound))


# ------------------------------------------------------------------ method tables

def _norm_idx(n, i):
    return i + n if i < 0 else i


def _s_substr(s, frm, n=-1):
    if frm < 0:
        frm = 0
    return s[frm:] if n < 0 else s[frm:frm + n]


def _s_left(s, n):
    return s[:n] if n >= 0 else s[:len(s) + n]


def _s_right(s, n):
    if n >= 0:
        return s[len(s) - n:] if n < len(s) else s
    return s[-n:]


_WS = " \t\n\r\f\v"


def _s_strip_edges(s, left=True, right=True):
    if left and right:
        return s.strip(_WS)
    if left:
        return s.lstrip(_WS)
    if right:
        return s.rstrip(_WS)
    return s


def _s_split(s, delim="", allow_empty=True, maxsplit=0):
    if delim == "":
        parts = list(s)
    else:
        parts = s.split(delim, maxsplit) if maxsplit > 0 else s.split(delim)
    if not allow_empty:
        parts = [p for p in parts if p != ""]
    return PackedStringArray(parts)


def _s_format(s, values, placeholder="{_}"):
    if isinstance(values, dict):
        for k, v in values.items():
            s = s.replace("{%s}" % g_str(k), g_str(v))
    elif isinstance(values, list):
        for i, v in enumerate(values):
            if isinstance(v, list) and len(v) == 2:
                s = s.replace("{%s}" % g_str(v[0]), g_str(v[1]))
            else:
                s = s.replace("{%d}" % i, g_str(v))
    return s


def _s_find(s, what, frm=0):
    return s.find(what, max(0, frm))


def _s_rfind(s, what, frm=-1):
    return s.rfind(what) if frm < 0 else s.rfind(what, 0, frm + len(what))


def _s_pad_zeros(s, digits):
    neg = s.startswith("-")
    body = s[1:] if neg else s
    return ("-" if neg else "") + body.rjust(digits, "0")


def _s_is_valid_int(s):
    return re.fullmatch(r"[-+]?\d+", s) is not None


def _s_is_valid_float(s):
    return re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", s) is not None


def _s_capitalize(s):
    return " ".join(w[:1].upper() + w[1:].lower() for w in s.replace("_", " ").split(" "))


def _s_get_slice(s, delim, i):
    parts = s.split(delim)
    return parts[i] if 0 <= i < len(parts) else ""


def _s_hash(s):
    return int.from_bytes(hashlib.md5(s.encode()).digest()[:4], "little")


STR_M = {
    "length": len, "is_empty": lambda s: s == "", "substr": _s_substr, "left": _s_left, "right": _s_right,
    "begins_with": lambda s, p: s.startswith(p), "ends_with": lambda s, p: s.endswith(p),
    "to_upper": lambda s: s.upper(), "to_lower": lambda s: s.lower(), "strip_edges": _s_strip_edges,
    "split": _s_split, "join": lambda s, arr: s.join(g_str(x) for x in arr),
    "unicode_at": lambda s, i: ord(s[i]), "format": _s_format, "find": _s_find, "rfind": _s_rfind,
    "findn": lambda s, w, f=0: s.lower().find(w.lower(), f), "replace": lambda s, a, b: s.replace(a, b),
    "replacen": lambda s, a, b: re.sub(re.escape(a), b.replace("\\", "\\\\"), s, flags=re.I),
    "to_int": str_to_int, "to_float": str_to_float, "is_valid_int": _s_is_valid_int,
    "is_valid_float": _s_is_valid_float, "contains": lambda s, w: w in s, "containsn": lambda s, w: w.lower() in s.lower(),
    "capitalize": _s_capitalize, "repeat": lambda s, n: s * max(0, n), "lstrip": lambda s, c: s.lstrip(c),
    "rstrip": lambda s, c: s.rstrip(c), "trim_prefix": lambda s, p: s[len(p):] if p and s.startswith(p) else s,
    "trim_suffix": lambda s, p: s[:-len(p)] if p and s.endswith(p) else s, "pad_zeros": _s_pad_zeros,
    "count": lambda s, w, a=0, b=0: s.count(w), "get_slice": _s_get_slice,
    "get_extension": lambda s: s.rsplit(".", 1)[1] if "." in s.split("/")[-1] else "",
    "get_file": lambda s: s.split("/")[-1], "get_base_dir": lambda s: s.rsplit("/", 1)[0] if "/" in s else "",
    "path_join": lambda s, p: (s.rstrip("/") + "/" + p) if s else p, "hash": _s_hash,
    "md5_text": lambda s: hashlib.md5(s.encode()).hexdigest(), "sha256_text": lambda s: hashlib.sha256(s.encode()).hexdigest(),
    "to_utf8_buffer": lambda s: PackedByteArray(s.encode()), "nocasecmp_to": lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower()),
    "casecmp_to": lambda a, b: (a > b) - (a < b), "is_absolute_path": lambda s: s.startswith(("/", "res://", "user://")),
    "to_snake_case": lambda s: re.sub(r"(?<!^)(?=[A-Z])", "_", s).lower(), "reverse": lambda s: s[::-1],
    "is_valid_identifier": lambda s: re.fullmatch(r"[A-Za-z_]\w*", s) is not None, "json_escape": lambda s: s,
    "c_escape": lambda s: s, "pad_decimals": lambda s, n: s, "to_wide_char_buffer": lambda s: PackedByteArray(s.encode()),
    "is_subsequence_of": lambda a, b: _subseq(a, b), "is_numeric": lambda s: s.isdigit(),
}


def _subseq(a, b):
    it = iter(b)
    return all(c in it for c in a)


def _default_for(arr):
    if isinstance(arr, (PackedInt32Array, PackedInt64Array, PackedByteArray)):
        return 0
    if isinstance(arr, (PackedFloat32Array, PackedFloat64Array)):
        return 0.0
    if isinstance(arr, PackedStringArray):
        return ""
    if isinstance(arr, PackedVector2Array):
        return Vector2()
    if isinstance(arr, PackedVector3Array):
        return Vector3()
    if isinstance(arr, PackedColorArray):
        return Color()
    return None


def _a_resize(a, n):
    if n < len(a):
        del a[n:]
    else:
        d = _default_for(a)
        a.extend(cp(d) for _ in range(n - len(a)))
    return 0


def _a_erase(a, v):
    try:
        a.remove(v)
    except ValueError:
        pass


def _a_find(a, v, frm=0):
    try:
        return a.index(v, max(0, frm))
    except ValueError:
        return -1


def _a_rfind(a, v, frm=-1):
    for i in range(len(a) - 1 if frm < 0 else frm, -1, -1):
        if a[i] == v:
            return i
    return -1


def _a_slice(a, begin, end=2147483647, step=1, deep=False):
    n = len(a)
    begin = begin + n if begin < 0 else begin
    end = end + n if end < 0 else min(end, n)
    out = a[begin:end:step] if step > 0 else a[begin:end][::step]
    return type(a)(out) if isinstance(a, PackedArrayBase) else list(out)


def deep_copy(v):
    if isinstance(v, dict):
        return {k: deep_copy(x) for k, x in v.items()}
    if isinstance(v, PackedArrayBase):
        return type(v)(deep_copy(x) for x in v)
    if isinstance(v, list):
        return [deep_copy(x) for x in v]
    return cp(v)


def _a_duplicate(a, deep=False):
    if deep:
        return deep_copy(a)
    return type(a)([cp(x) for x in a]) if isinstance(a, PackedArrayBase) else [cp(x) for x in a]


def _cmp_from_less(f):
    return functools.cmp_to_key(lambda a, b: -1 if f(a, b) else (1 if f(b, a) else 0))


def _a_pop_back(a):
    return a.pop() if a else None


def _a_pop_front(a):
    return a.pop(0) if a else None


def _a_pop_at(a, i):
    i = _norm_idx(len(a), i)
    return a.pop(i) if 0 <= i < len(a) else None


def _a_insert(a, i, v):
    a.insert(_norm_idx(len(a), i) if i < 0 else i, v)
    return 0


def _a_reduce(a, f, acc=None):
    for x in a:
        acc = f(acc, x)
    return acc


def _a_assign(a, src):
    a[:] = list(src)


def _a_max(a):
    return max(a) if a else None


def _a_min(a):
    return min(a) if a else None


def _a_shuffle(a):
    State.rng.shuffle(a)


def _a_bsearch(a, v, before=True):
    import bisect
    return bisect.bisect_left(a, v) if before else bisect.bisect_right(a, v)


def _a_append_array(a, b):
    a.extend(b)


def _a_find_custom(a, f, frm=0):
    for i in range(frm, len(a)):
        if f(a[i]):
            return i
    return -1


def _a_set(a, i, v):
    a[i] = v


ARR_M = {
    "size": len, "is_empty": lambda a: not a, "append": lambda a, v: a.append(v), "push_back": lambda a, v: a.append(v),
    "push_front": lambda a, v: a.insert(0, v), "append_array": _a_append_array, "has": lambda a, v: v in a, "erase": _a_erase,
    "find": _a_find, "rfind": _a_rfind, "back": lambda a: a[-1] if a else None, "front": lambda a: a[0] if a else None,
    "pop_back": _a_pop_back, "pop_front": _a_pop_front, "pop_at": _a_pop_at, "insert": _a_insert, "resize": _a_resize,
    "fill": lambda a, v: a.__setitem__(slice(None), [cp(v) for _ in a]), "slice": _a_slice, "duplicate": _a_duplicate,
    "sort": lambda a: a.sort(), "sort_custom": lambda a, f: a.sort(key=_cmp_from_less(f)), "reverse": lambda a: a.reverse(),
    "clear": lambda a: a.clear(), "remove_at": lambda a, i: a.pop(_norm_idx(len(a), i)), "shuffle": _a_shuffle,
    "pick_random": lambda a: State.rng.choice(a) if a else None, "map": lambda a, f: [f(x) for x in a],
    "filter": lambda a, f: [x for x in a if f(x)], "reduce": _a_reduce, "any": lambda a, f: any(f(x) for x in a),
    "all": lambda a, f: all(f(x) for x in a), "count": lambda a, v: a.count(v), "max": _a_max, "min": _a_min,
    "bsearch": _a_bsearch, "join": lambda a, sep="": sep.join(g_str(x) for x in a), "get": lambda a, i: a[i],
    "set": _a_set, "assign": _a_assign, "hash": lambda a: hash(tuple(map(repr, a))) & 0x7FFFFFFF,
    "make_read_only": lambda a: None, "is_read_only": lambda a: False, "find_custom": _a_find_custom,
    "to_byte_array": lambda a: PackedByteArray(a), "is_typed": lambda a: False,
}


def _d_merge(d, other, overwrite=False):
    for k, v in other.items():
        if overwrite or k not in d:
            d[k] = v


def _d_merged(d, other, overwrite=False):
    r = dict(d)
    _d_merge(r, other, overwrite)
    return r


def _d_erase(d, k):
    return d.pop(k, _MISSING) is not _MISSING


_MISSING = object()


def _d_find_key(d, v):
    for k, x in d.items():
        if x == v:
            return k
    return None


def _d_get_or_add(d, k, default=None):
    if k not in d:
        d[k] = default
    return d[k]


DICT_M = {
    "size": len, "is_empty": lambda d: not d, "has": lambda d, k: k in d, "has_all": lambda d, ks: all(k in d for k in ks),
    "erase": _d_erase, "keys": lambda d: list(d.keys()), "values": lambda d: [cp(v) for v in d.values()],
    "get": lambda d, k, default=None: d.get(k, default), "merge": _d_merge, "merged": _d_merged,
    "duplicate": lambda d, deep=False: deep_copy(d) if deep else {k: cp(v) for k, v in d.items()},
    "clear": lambda d: d.clear(), "find_key": _d_find_key, "get_or_add": _d_get_or_add,
    "set": lambda d, k, v: d.__setitem__(k, v), "hash": lambda d: hash(repr(d)) & 0x7FFFFFFF,
    "make_read_only": lambda d: None, "is_read_only": lambda d: False, "is_typed": lambda d: False,
    "recursive_equal": lambda a, b, depth=1: a == b,
}

CALLABLE_M = {
    "call": lambda f, *a: f(*a), "callv": lambda f, args: f(*args), "is_valid": lambda f: True,
    "bind": lambda f, *b: Callable(functools.partial(f, *b)) if False else _bound(f, b), "is_null": lambda f: False,
    "get_object": lambda f: getattr(f, "__self__", None),
}


def _bound(f, extra):
    c = Callable(f)
    c.bound = tuple(extra)
    return c


NUM_M = {"is_equal_approx": lambda a, b: abs(a - b) < 1e-5}

METH = {str: STR_M, list: ARR_M, dict: DICT_M, int: NUM_M, float: NUM_M, bool: {}}
for _c in PACKED_CLASSES:
    METH[_c] = ARR_M
for _c in (types.FunctionType, types.MethodType, functools.partial, types.BuiltinFunctionType):
    METH[_c] = CALLABLE_M


def g_call(o, name, *args):
    """Method call on a value whose type is not known at translation time."""
    tab = METH.get(o.__class__)
    if tab is not None:
        f = tab.get(name)
        if f is None:
            raise GDError("Invalid call. Nonexistent function '%s' in base '%s'." % (name, _base_name(o)))
        return f(o, *args)
    if isinstance(o, dict):
        f = DICT_M.get(name)
        if f is not None:
            return f(o, *args)
    elif isinstance(o, list):
        f = ARR_M.get(name)
        if f is not None:
            return f(o, *args)
    if o is None:
        raise GDError("Invalid call. Nonexistent function '%s' in base 'Nil' (null instance)." % name)
    if getattr(o, "_g_freed", False):
        raise GDError("Invalid call. Function '%s' on a freed instance." % name)
    try:
        m = getattr(o, name)
    except AttributeError:
        raise GDError("Invalid call. Nonexistent function '%s' in base '%s'. (stub missing? see tools/ui/gdlite/engine.py)"
                      % (name, _base_name(o))) from None
    return m(*args)


def _base_name(o):
    return {str: "String", list: "Array", dict: "Dictionary", int: "int", float: "float", bool: "bool"}.get(o.__class__, type(o).__name__)


# ------------------------------------------------------------------ global functions

def _anyfloat(*a):
    return any(x.__class__ is float for x in a)


def g_min(*a):
    if len(a) == 1 and isinstance(a[0], list):
        a = a[0]
    r = min(a)
    return float(r) if r.__class__ is int and _anyfloat(*a) else r


def g_max(*a):
    if len(a) == 1 and isinstance(a[0], list):
        a = a[0]
    r = max(a)
    return float(r) if r.__class__ is int and _anyfloat(*a) else r


def g_clamp(v, lo, hi):
    r = lo if v < lo else (hi if v > hi else v)
    return float(r) if r.__class__ is int and _anyfloat(v, lo, hi) else r


def g_abs(x):
    return x.abs() if hasattr(x, "abs") else abs(x)


def g_sign(x):
    if x.__class__ is float:
        return float(_sign(x))
    return _sign(x)


def g_lerp(a, b, t):
    if a.__class__ in (float, int) and b.__class__ in (float, int):
        return a + (b - a) * t
    return a.lerp(b, t)


def g_smoothstep(a, b, x):
    if a == b:
        return 0.0
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def g_fposmod(a, b):
    return a - b * math.floor(a / b) if b != 0 else NAN


def g_posmod(a, b):
    if b == 0:
        raise GDError("Division by zero error in posmod().")
    return int(a) % int(b)


def g_floor(x):
    return x.floor() if hasattr(x, "floor") else float(math.floor(x))


def g_ceil(x):
    return x.ceil() if hasattr(x, "ceil") else float(math.ceil(x))


def g_round(x):
    return x.round() if hasattr(x, "round") else float(_round(x))


def g_snapped(x, step):
    if hasattr(x, "snapped"):
        return x.snapped(step)
    return _snap(x, step)


def g_wrapf(v, lo, hi):
    r = hi - lo
    return lo if r == 0 else v - r * math.floor((v - lo) / r)


def g_wrapi(v, lo, hi):
    r = hi - lo
    return lo if r == 0 else lo + ((v - lo) % r)


def g_remap(v, a, b, c, d):
    return c + (d - c) * ((v - a) / (b - a)) if b != a else c


def g_move_toward(a, b, d):
    return b if abs(b - a) <= d else a + _sign(b - a) * d


def g_lerp_angle(a, b, t):
    d = math.fmod(b - a, math.tau)
    d = math.fmod(2.0 * d, math.tau) - d
    return a + d * t


def g_pow(a, b):
    try:
        return math.pow(a, b)
    except (OverflowError, ValueError):
        return INF if a > 0 else NAN


def g_linear_to_db(x):
    return 20.0 * math.log10(x) if x > 0 else -INF


def g_db_to_linear(x):
    return 10.0 ** (x / 20.0)


def g_range(*a):
    return range(*[int(x) for x in a])


def g_print(*a):
    s = "".join(g_str(x) for x in a)
    State.prints.append(s)
    if State.echo:
        print(s)


def g_prints(*a):
    s = " ".join(g_str(x) for x in a)
    State.prints.append(s)
    if State.echo:
        print(s)


def g_push_warning(*a):
    State.warnings.append("".join(g_str(x) for x in a))


def g_push_error(*a):
    State.errors.append("".join(g_str(x) for x in a))


def g_randf():
    return State.rng.random()


def g_randi():
    return State.rng.randrange(0, 2 ** 32)


def g_randf_range(a, b):
    return State.rng.uniform(a, b)


def g_randi_range(a, b):
    return State.rng.randint(min(a, b), max(a, b))


def g_len(x):
    return len(x)


def g_is_instance_valid(o):
    return o is not None and not getattr(o, "_g_freed", False)


def g_load(path):
    f = State.hooks.get("load")
    return f(path) if f else None


def g_array(src=None, *rest):
    return [] if src is None else list(src)


def g_dictionary(src=None):
    return {} if src is None else dict(src)


def g_string(v=""):
    return g_str(v)


def g_char(c):
    return chr(c)


def g_hash(v):
    return hash(repr(v)) & 0x7FFFFFFF


def g_is_equal_approx(a, b):
    return abs(a - b) < 1e-5 * max(1.0, abs(a)) if isinstance(a, (int, float)) else a.is_equal_approx(b)


def g_is_zero_approx(a):
    return abs(a) < 1e-5


def g_atan2(y, x):
    return math.atan2(y, x)


def g_log(x):
    return math.log(x) if x > 0 else (-INF if x == 0 else NAN)


def g_sqrt(x):
    return math.sqrt(x) if x >= 0 else NAN


def g_asin(x):
    return math.asin(max(-1.0, min(1.0, x)))


def g_acos(x):
    return math.acos(max(-1.0, min(1.0, x)))


def g_snappedi(x, step):
    return int(_snap(x, step))


def g_var_to_str(v):
    return g_str(v)


def g_inverse_lerp(a, b, v):
    return (v - a) / (b - a) if b != a else 0.0


def g_is_nan(x):
    return x != x


def g_is_inf(x):
    return x in (INF, -INF)


def g_is_finite(x):
    return not (g_is_nan(x) or g_is_inf(x))


def g_ease(x, c):
    if x < 0:
        x = 0
    elif x > 1:
        x = 1
    if c > 0:
        return x ** c if c < 1.0 else 1.0 - (1.0 - x) ** (1.0 / c) if False else x ** c
    if c < 0:
        return 1.0 - (1.0 - x) ** (-c)
    return 0.0


def g_ord_dummy(*a):
    return 0


# ------------------------------------------------------------------ constants

def _key_table():
    k = {"KEY_NONE": 0, "KEY_SPACE": 32, "KEY_EXCLAM": 33, "KEY_QUOTEDBL": 34, "KEY_NUMBERSIGN": 35, "KEY_DOLLAR": 36,
         "KEY_PERCENT": 37, "KEY_AMPERSAND": 38, "KEY_APOSTROPHE": 39, "KEY_PARENLEFT": 40, "KEY_PARENRIGHT": 41,
         "KEY_ASTERISK": 42, "KEY_PLUS": 43, "KEY_COMMA": 44, "KEY_MINUS": 45, "KEY_PERIOD": 46, "KEY_SLASH": 47,
         "KEY_COLON": 58, "KEY_SEMICOLON": 59, "KEY_LESS": 60, "KEY_EQUAL": 61, "KEY_GREATER": 62, "KEY_QUESTION": 63,
         "KEY_AT": 64, "KEY_BRACKETLEFT": 91, "KEY_BACKSLASH": 92, "KEY_BRACKETRIGHT": 93, "KEY_ASCIITILDE": 126,
         "KEY_QUOTELEFT": 96}
    for i in range(10):
        k["KEY_%d" % i] = 48 + i
    for i in range(26):
        k["KEY_" + chr(65 + i)] = 65 + i
    special = ["ESCAPE", "TAB", "BACKTAB", "BACKSPACE", "ENTER", "KP_ENTER", "INSERT", "DELETE", "PAUSE", "PRINT", "SYSREQ",
               "CLEAR", "HOME", "END", "LEFT", "UP", "RIGHT", "DOWN", "PAGEUP", "PAGEDOWN", "SHIFT", "CTRL", "META", "ALT",
               "CAPSLOCK", "NUMLOCK", "SCROLLLOCK"]
    for i, n in enumerate(special):
        k["KEY_" + n] = 0x400001 + i
    for i in range(1, 17):
        k["KEY_F%d" % i] = 0x400000 + 0x1F + i  # F1 = 0x40001F? (Godot: 4194332)
    for i in range(10):
        k["KEY_KP_%d" % i] = 0x400000 + 0x2B + i
    return k


KEYS = _key_table()

JOY = {"JOY_BUTTON_A": 0, "JOY_BUTTON_B": 1, "JOY_BUTTON_X": 2, "JOY_BUTTON_Y": 3, "JOY_BUTTON_BACK": 4,
       "JOY_BUTTON_GUIDE": 5, "JOY_BUTTON_START": 6, "JOY_BUTTON_LEFT_STICK": 7, "JOY_BUTTON_RIGHT_STICK": 8,
       "JOY_BUTTON_LEFT_SHOULDER": 9, "JOY_BUTTON_RIGHT_SHOULDER": 10, "JOY_BUTTON_DPAD_UP": 11,
       "JOY_BUTTON_DPAD_DOWN": 12, "JOY_BUTTON_DPAD_LEFT": 13, "JOY_BUTTON_DPAD_RIGHT": 14, "JOY_BUTTON_MISC1": 15,
       "JOY_AXIS_LEFT_X": 0, "JOY_AXIS_LEFT_Y": 1, "JOY_AXIS_RIGHT_X": 2, "JOY_AXIS_RIGHT_Y": 3, "JOY_AXIS_TRIGGER_LEFT": 4,
       "JOY_AXIS_TRIGGER_RIGHT": 5}

MOUSE = {"MOUSE_BUTTON_LEFT": 1, "MOUSE_BUTTON_RIGHT": 2, "MOUSE_BUTTON_MIDDLE": 3, "MOUSE_BUTTON_WHEEL_UP": 4,
         "MOUSE_BUTTON_WHEEL_DOWN": 5, "MOUSE_BUTTON_WHEEL_LEFT": 6, "MOUSE_BUTTON_WHEEL_RIGHT": 7,
         "MOUSE_BUTTON_XBUTTON1": 8, "MOUSE_BUTTON_XBUTTON2": 9, "MOUSE_BUTTON_MASK_LEFT": 1, "MOUSE_BUTTON_MASK_RIGHT": 2}

ERR = {"OK": 0, "FAILED": 1, "ERR_UNAVAILABLE": 2, "ERR_UNCONFIGURED": 3, "ERR_UNAUTHORIZED": 4,
       "ERR_PARAMETER_RANGE_ERROR": 5, "ERR_OUT_OF_MEMORY": 6, "ERR_FILE_NOT_FOUND": 7, "ERR_FILE_BAD_DRIVE": 8,
       "ERR_FILE_BAD_PATH": 9, "ERR_FILE_NO_PERMISSION": 10, "ERR_FILE_ALREADY_IN_USE": 11, "ERR_FILE_CANT_OPEN": 12,
       "ERR_FILE_CANT_WRITE": 13, "ERR_FILE_CANT_READ": 14, "ERR_FILE_UNRECOGNIZED": 15, "ERR_FILE_CORRUPT": 16,
       "ERR_FILE_MISSING_DEPENDENCIES": 17, "ERR_FILE_EOF": 18, "ERR_CANT_OPEN": 19, "ERR_CANT_CREATE": 20,
       "ERR_QUERY_FAILED": 21, "ERR_ALREADY_IN_USE": 22, "ERR_LOCKED": 23, "ERR_TIMEOUT": 24, "ERR_CANT_CONNECT": 25,
       "ERR_CANT_RESOLVE": 26, "ERR_CONNECTION_ERROR": 27, "ERR_INVALID_DATA": 30, "ERR_INVALID_PARAMETER": 31,
       "ERR_ALREADY_EXISTS": 32, "ERR_DOES_NOT_EXIST": 33, "ERR_PARSE_ERROR": 43, "ERR_BUSY": 44, "ERR_SKIP": 45,
       "ERR_HELP": 46, "ERR_BUG": 47}


def _types_consts():
    names = ["NIL", "BOOL", "INT", "FLOAT", "STRING", "VECTOR2", "VECTOR2I", "RECT2", "RECT2I", "VECTOR3", "VECTOR3I",
             "TRANSFORM2D", "VECTOR4", "VECTOR4I", "PLANE", "QUATERNION", "AABB", "BASIS", "TRANSFORM3D", "PROJECTION",
             "COLOR", "STRING_NAME", "NODE_PATH", "RID", "OBJECT", "CALLABLE", "SIGNAL", "DICTIONARY", "ARRAY",
             "PACKED_BYTE_ARRAY", "PACKED_INT32_ARRAY", "PACKED_INT64_ARRAY", "PACKED_FLOAT32_ARRAY",
             "PACKED_FLOAT64_ARRAY", "PACKED_STRING_ARRAY", "PACKED_VECTOR2_ARRAY", "PACKED_VECTOR3_ARRAY",
             "PACKED_COLOR_ARRAY", "PACKED_VECTOR4_ARRAY", "MAX"]
    return {"TYPE_" + n: i for i, n in enumerate(names)}


def _align_consts():
    d = {"HORIZONTAL_ALIGNMENT_LEFT": 0, "HORIZONTAL_ALIGNMENT_CENTER": 1, "HORIZONTAL_ALIGNMENT_RIGHT": 2,
         "HORIZONTAL_ALIGNMENT_FILL": 3, "VERTICAL_ALIGNMENT_TOP": 0, "VERTICAL_ALIGNMENT_CENTER": 1,
         "VERTICAL_ALIGNMENT_BOTTOM": 2, "VERTICAL_ALIGNMENT_FILL": 3, "SIDE_LEFT": 0, "SIDE_TOP": 1, "SIDE_RIGHT": 2,
         "SIDE_BOTTOM": 3, "CORNER_TOP_LEFT": 0, "CORNER_TOP_RIGHT": 1, "CORNER_BOTTOM_RIGHT": 2, "CORNER_BOTTOM_LEFT": 3,
         "PI": math.pi, "TAU": math.tau, "INF": INF, "NAN": NAN, "SPKEY": 1 << 24,
         "INT_MAX": 2 ** 63 - 1, "INT_MIN": -2 ** 63}
    return d


def _type_checks():
    t = {}
    from . import values as V
    for n in ("Vector2", "Vector2i", "Vector3", "Color", "Rect2", "Rect2i", "Transform2D"):
        t[n] = getattr(V, n)
    return t


TYPE_CHECKS = {}


def make_globals():
    """Everything that bare names in GDScript resolve to when they are neither members nor locals."""
    g = {
        "sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": g_asin, "acos": g_acos, "atan": math.atan,
        "atan2": g_atan2, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh, "pow": g_pow, "sqrt": g_sqrt,
        "exp": math.exp, "log": g_log, "abs": g_abs, "absf": lambda x: abs(float(x)), "absi": lambda x: abs(int(x)),
        "sign": g_sign, "signf": lambda x: float(_sign(x)), "signi": lambda x: _sign(int(x)), "clamp": g_clamp,
        "clampf": lambda v, a, b: float(min(max(v, a), b)), "clampi": lambda v, a, b: int(min(max(v, a), b)),
        "min": g_min, "max": g_max, "minf": lambda *a: float(min(a)), "maxf": lambda *a: float(max(a)),
        "mini": lambda *a: int(min(a)), "maxi": lambda *a: int(max(a)), "lerp": g_lerp, "lerpf": lambda a, b, t: a + (b - a) * t,
        "smoothstep": g_smoothstep, "fmod": math.fmod, "fposmod": g_fposmod, "posmod": g_posmod, "floor": g_floor,
        "floori": lambda x: int(math.floor(x)), "floorf": lambda x: float(math.floor(x)), "ceilf": lambda x: float(math.ceil(x)), "ceil": g_ceil, "ceili": lambda x: int(math.ceil(x)), "round": g_round,
        "roundf": lambda x: float(_round(x)), "roundi": lambda x: int(_round(x)), "snappedf": lambda x, s: float(_snap(x, s)),
        "snappedi": g_snappedi, "snapped": g_snapped, "wrapf": g_wrapf, "wrapi": g_wrapi, "wrap": g_wrapf, "remap": g_remap,
        "move_toward": g_move_toward, "lerp_angle": g_lerp_angle, "inverse_lerp": g_inverse_lerp, "ease": g_ease,
        "is_equal_approx": g_is_equal_approx, "is_zero_approx": g_is_zero_approx, "is_nan": g_is_nan, "is_inf": g_is_inf,
        "is_finite": g_is_finite, "range": g_range, "str": g_str, "int": g_int, "float": g_float, "bool": g_bool,
        "len": g_len, "print": g_print, "prints": g_prints, "printt": g_prints, "printerr": g_push_error,
        "print_rich": g_print, "print_debug": g_print, "push_warning": g_push_warning, "push_error": g_push_error,
        "linear_to_db": g_linear_to_db, "db_to_linear": g_db_to_linear, "deg_to_rad": math.radians,
        "rad_to_deg": math.degrees, "is_instance_valid": g_is_instance_valid, "randf": g_randf, "randi": g_randi,
        "randf_range": g_randf_range, "randi_range": g_randi_range, "randomize": lambda: None,
        "seed": lambda s: State.rng.seed(s), "typeof": g_typeof, "hash": g_hash, "char": g_char, "load": g_load,
        "preload": g_load, "var_to_str": g_var_to_str, "Array": g_array, "Dictionary": g_dictionary, "String": g_string,
        "StringName": g_string, "NodePath": g_string, "Callable": Callable, "weakref": lambda o: (lambda: o),
        "Vector2": Vector2, "Vector2i": Vector2i, "Vector3": Vector3, "Color": Color, "Rect2": Rect2, "Rect2i": Rect2i,
        "Transform2D": Transform2D,
        "PackedStringArray": PackedStringArray, "PackedFloat32Array": PackedFloat32Array,
        "PackedFloat64Array": PackedFloat64Array, "PackedInt32Array": PackedInt32Array,
        "PackedInt64Array": PackedInt64Array, "PackedByteArray": PackedByteArray, "PackedVector2Array": PackedVector2Array,
        "PackedVector3Array": PackedVector3Array, "PackedColorArray": PackedColorArray,
        "_gd_div": g_div, "_gd_mod": g_mod, "_gd_call": g_call, "_gd_iter": g_iter, "_gd_is": g_is, "_gd_cp": cp,
        "_gd_enum": GDEnum, "_gd_await": g_await, "_gd_assert": g_assert, "_gd_bool": g_bool_op, "_gd_f": g_f,
    }
    g.update(KEYS)
    g.update(JOY)
    g.update(MOUSE)
    g.update(ERR)
    g.update(_types_consts())
    g.update(_align_consts())
    TYPE_CHECKS.clear()
    TYPE_CHECKS.update({g_str: lambda v: v.__class__ is str, g_array: lambda v: isinstance(v, list),
                        g_dictionary: lambda v: v.__class__ is dict, g_string: lambda v: v.__class__ is str,
                        g_int: lambda v: v.__class__ is int, g_float: lambda v: v.__class__ is float,
                        g_bool: lambda v: v.__class__ is bool, Callable: lambda v: callable(v)})
    return g


def dummy_const(owner, name):
    """Stable dummy int for an unknown ALL_CAPS member of an engine stub. Recorded once for the end-of-run warning."""
    key = "%s.%s" % (owner, name)
    v = State.dummy_consts.get(key)
    if v is None:
        v = 9000 + len(State.dummy_consts)
        State.dummy_consts[key] = v
    return v

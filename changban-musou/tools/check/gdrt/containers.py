"""gdrt.containers: Array, Dictionary and the ten Packed*Array classes with Godot 4.8 semantics.

Spec: core/variant/array.cpp, dictionary.cpp, container_type_validate.{h,cpp}, core/templates/vector.h,
core/variant/variant.cpp (can_convert_strict, hash_compare), variant_op.h (Array + Array), variant_call.cpp
(Packed array methods), core/io/marshalls.cpp (var codecs).  All in tools/check/data/src_ref/.

Design (speed matters, see CONVENTIONS.md):
  * `Array(list)`, `Dictionary(dict)`, `Packed*Array(list)` keep the C-level `__getitem__`, `__setitem__`,
    `__len__`, `__iter__`.  Where Godot checks something that Python would not, the check lives in a SUBCLASS:
      - `TypedArray(Array)` / `TypedDictionary(Dictionary)`: element/key/value type validation on every store.
      - `ReadOnlyArray(TypedArray)` / `ReadOnlyDictionary(TypedDictionary)`: `make_read_only()` switches the
        object's `__class__`; every mutator raises.
    `Array.typed(...)` / `Dictionary.typed(...)` build the typed classes.  A plain `Array` is an untyped array.
  * Reading a missing Dictionary key raises GDError through `__missing__` (free on hits).
  * `a[i]` out of range raises Python's IndexError (the gdsim harness maps it to a GDError); `a.get(i)` raises GDError.
  * Packed arrays: `a[i] = v` is NOT coerced by default (hot path).  All methods (`set`, `push_back`, `append`,
    `fill`, `insert`, `resize`, `append_array`, constructors) coerce like Godot.  `set_checked(True)` also makes
    `__setitem__` coerce (slower; use in tests and when static types are unknown).
  * Engine errors (ERR_FAIL_* in the C++ code) call `fail(msg)`: raises GDError when `config.strict`, else prints
    `ERROR: ...` to stderr and the method returns Godot's default value.
  * GDScript `Array(arr)` / `Dictionary(d)` SHARE the data (copy constructor = reference): use `array_ctor` /
    `dict_ctor` for exact constructor semantics.  The Python classes themselves copy (list/dict semantics).

Known deviations (also listed in UNIMPLEMENTED.md): sorting is stable (Godot: introsort, unstable); `hash()` of
containers is not the engine value; `1` and `1.0` (and `True`) collide as Dictionary keys (Python hashing); Array /
Dictionary have content-based `__hash__` so they can be dictionary keys (mutating them afterwards breaks the dict, as in Godot).
"""
import struct
import sys
import zlib
from functools import cmp_to_key

from .errors import GDError
from . import config

INT_MAX32 = 2147483647
_NoneType = type(None)

# Variant type ids (Variant::Type) -- same numbers as core.TYPE_*
T_NIL, T_BOOL, T_INT, T_FLOAT, T_STRING = 0, 1, 2, 3, 4
T_VECTOR2, T_VECTOR2I, T_RECT2, T_RECT2I, T_VECTOR3, T_VECTOR3I = 5, 6, 7, 8, 9, 10
T_TRANSFORM2D, T_VECTOR4, T_VECTOR4I, T_PLANE, T_QUATERNION, T_AABB = 11, 12, 13, 14, 15, 16
T_BASIS, T_TRANSFORM3D, T_PROJECTION, T_COLOR, T_STRING_NAME, T_NODE_PATH = 17, 18, 19, 20, 21, 22
T_RID, T_OBJECT, T_CALLABLE, T_SIGNAL, T_DICTIONARY, T_ARRAY = 23, 24, 25, 26, 27, 28
T_PBA, T_PIA32, T_PIA64, T_PFA32, T_PFA64, T_PSA, T_PV2A, T_PV3A, T_PCA, T_PV4A = 29, 30, 31, 32, 33, 34, 35, 36, 37, 38
TYPE_NAMES = [
    "Nil", "bool", "int", "float", "String", "Vector2", "Vector2i", "Rect2", "Rect2i", "Vector3", "Vector3i",
    "Transform2D", "Vector4", "Vector4i", "Plane", "Quaternion", "AABB", "Basis", "Transform3D", "Projection",
    "Color", "StringName", "NodePath", "RID", "Object", "Callable", "Signal", "Dictionary", "Array",
    "PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
    "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array",
]
_NAME_TO_T = {n: i for i, n in enumerate(TYPE_NAMES) if i}
_PACKED_T = frozenset(range(T_PBA, T_PV4A + 1))

# Error enum values used here (@GlobalScope.Error)
OK = 0
FAILED = 1
ERR_PARAMETER_RANGE_ERROR = 5
ERR_FILE_NOT_FOUND = 7
ERR_FILE_CANT_OPEN = 12
ERR_FILE_CANT_WRITE = 13
ERR_FILE_CANT_READ = 14
ERR_FILE_EOF = 18
ERR_LOCKED = 23
ERR_INVALID_DATA = 30
ERR_INVALID_PARAMETER = 31
ERR_PARSE_ERROR = 43

errors_log = []   # every engine error message produced by `fail` (tests may inspect / clear it)


def fail(msg):
    """ERR_FAIL_* of the C++ engine: strict mode raises, otherwise print `ERROR: msg` and let the caller return its default."""
    errors_log.append(msg)
    if config.strict:
        raise GDError(msg)
    sys.stderr.write("ERROR: %s\n" % msg)


# ----------------------------------------------------------------------------------------------------------------
# lazy access to the sibling modules (they are written in parallel; nothing here needs them at import time)
# ----------------------------------------------------------------------------------------------------------------
_core_mod = None


def _core():
    global _core_mod
    if _core_mod is None:
        from . import core as m
        _core_mod = m
    return _core_mod


_val_mods = None


def _valtype(name):
    """The class `name` of gdrt.vec / xform / color (lazy import)."""
    global _val_mods
    if _val_mods is None:
        import importlib
        mods = []
        for n in ("vec", "xform", "color"):
            try:
                mods.append(importlib.import_module("." + n, __package__))
            except ImportError:
                pass
        _val_mods = mods
    for m in _val_mods:
        c = getattr(m, name, None)
        if c is not None:
            return c
    raise GDError("The value type %s is not available (gdrt.vec / xform / color are missing)." % name)


def _strtype(name):
    """StringName / NodePath classes of gdrt.string (lazy)."""
    from . import string as s
    return getattr(s, name)


_TID = {_NoneType: T_NIL, bool: T_BOOL, int: T_INT, float: T_FLOAT, str: T_STRING, list: T_ARRAY, dict: T_DICTIONARY}


def vtype(v):
    """Variant type id of a Python value (cached per Python type)."""
    t = type(v)
    r = _TID.get(t)
    if r is None:
        r = getattr(t, "VARIANT_TYPE", None)
        if r is None:
            r = T_OBJECT
            for c in t.__mro__:
                k = _NAME_TO_T.get(c.__name__)
                if k is not None and k != T_OBJECT:
                    r = k
                    break
        _TID[t] = r
    return r


def type_name(tid):
    return TYPE_NAMES[tid] if 0 <= tid < len(TYPE_NAMES) else ""


def _f2i(x):
    """int64_t(double): saturating, NaN -> 0 (arm64)."""
    if x != x:
        return 0
    if x >= 9.223372036854775807e18:
        return 0x7FFFFFFFFFFFFFFF
    if x <= -9.223372036854775808e18:
        return -0x8000000000000000
    return int(x)


def _f32(x):
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return float("inf") if x > 0 else float("-inf")


# ----------------------------------------------------------------------------------------------------------------
# Variant comparison used by Array.find/has/erase/count, ==, Dictionary.find_key
# ----------------------------------------------------------------------------------------------------------------
def hash_compare(a, b, semantic=True):
    """Variant::hash_compare: different Variant types are unequal (1 != 1.0, "a" != &"a"); NaN equals NaN only when `semantic`."""
    ta = type(a)
    if ta is type(b):
        if ta is float:
            return a == b or (semantic and a != a and b != b)
        if ta is int or ta is str or ta is bool or a is None:
            return a == b
    else:
        if vtype(a) != vtype(b):
            return False
    return a == b


def string_like_compare(a, b):
    """StringLikeVariantComparator: hash_compare, plus String == StringName."""
    if hash_compare(a, b):
        return True
    return isinstance(a, str) and isinstance(b, str) and str.__eq__(a, b)


def _less(a, b):
    """Variant OP_LESS with invalid operand pairs meaning false."""
    try:
        return bool(a < b)
    except TypeError:
        return False


def _call(cb, *args):
    """Call a Callable-like: Python callable, or an object with .call(*args)."""
    if callable(cb):
        return cb(*args)
    return cb.call(*args)


def _bool(v):
    """Variant -> bool as `result.operator bool()`."""
    return bool(v)


# ----------------------------------------------------------------------------------------------------------------
# type conversion for typed containers (Variant::can_convert_strict + Variant::construct)
# ----------------------------------------------------------------------------------------------------------------
_CONV_FROM = {
    T_BOOL: {T_INT, T_FLOAT}, T_INT: {T_BOOL, T_FLOAT}, T_FLOAT: {T_BOOL, T_INT},
    T_STRING: {T_NODE_PATH, T_STRING_NAME},
    T_VECTOR2: {T_VECTOR2I}, T_VECTOR2I: {T_VECTOR2}, T_RECT2: {T_RECT2I}, T_RECT2I: {T_RECT2},
    T_TRANSFORM2D: {T_TRANSFORM3D}, T_VECTOR3: {T_VECTOR3I}, T_VECTOR3I: {T_VECTOR3},
    T_VECTOR4: {T_VECTOR4I}, T_VECTOR4I: {T_VECTOR4},
    T_QUATERNION: {T_BASIS}, T_BASIS: {T_QUATERNION},
    T_TRANSFORM3D: {T_TRANSFORM2D, T_QUATERNION, T_BASIS, T_PROJECTION}, T_PROJECTION: {T_TRANSFORM3D},
    T_COLOR: {T_STRING, T_INT}, T_RID: {T_OBJECT}, T_OBJECT: set(),
    T_STRING_NAME: {T_STRING}, T_NODE_PATH: {T_STRING},
    T_ARRAY: set(_PACKED_T),
}
for _p in _PACKED_T:
    _CONV_FROM[_p] = {T_ARRAY}


def can_convert_strict(src, dst):
    if src == dst or dst == T_NIL:
        return True
    if src == T_NIL:
        return dst == T_OBJECT
    return src in _CONV_FROM.get(dst, ())


def _packed_class(tid):
    return {T_PBA: PackedByteArray, T_PIA32: PackedInt32Array, T_PIA64: PackedInt64Array,
            T_PFA32: PackedFloat32Array, T_PFA64: PackedFloat64Array, T_PSA: PackedStringArray,
            T_PV2A: PackedVector2Array, T_PV3A: PackedVector3Array, T_PCA: PackedColorArray,
            T_PV4A: PackedVector4Array}[tid]


def construct(tid, v):
    """Variant::construct(tid, v) for the pairs `can_convert_strict` allows."""
    src = vtype(v)
    if src == tid:
        return v
    if tid == T_BOOL:
        return bool(v)
    if tid == T_INT:
        return int(v) if src == T_BOOL else _f2i(v)
    if tid == T_FLOAT:
        return float(v)
    if tid == T_STRING:
        return str.__str__(v)
    if tid == T_STRING_NAME:
        return _strtype("StringName")(v)
    if tid == T_NODE_PATH:
        return _strtype("NodePath")(v)
    if tid == T_ARRAY:
        return Array(v)
    if tid in _PACKED_T:
        return _packed_class(tid)(v)
    if tid == T_RID:
        return v.get_rid() if hasattr(v, "get_rid") else fail("Cannot convert an Object to RID.")
    return _valtype(TYPE_NAMES[tid])(v)


def default_value(tid):
    """The value `Variant::construct(tid)` without arguments gives (what typed containers fill with)."""
    if tid == T_NIL or tid == T_OBJECT:
        return None
    if tid == T_BOOL:
        return False
    if tid == T_INT:
        return 0
    if tid == T_FLOAT:
        return 0.0
    if tid == T_STRING:
        return ""
    if tid == T_STRING_NAME:
        return _strtype("StringName")("")
    if tid == T_NODE_PATH:
        return _strtype("NodePath")("")
    if tid == T_ARRAY:
        return Array()
    if tid == T_DICTIONARY:
        return Dictionary()
    if tid in _PACKED_T:
        return _packed_class(tid)()
    if tid == T_CALLABLE or tid == T_SIGNAL or tid == T_RID:
        from . import obj
        return getattr(obj, TYPE_NAMES[tid])()
    return _valtype(TYPE_NAMES[tid])()


def _object_ok(v, cn, script, op, where):
    """ContainerTypeValidate::_internal_validate_object for a non-null object value."""
    if getattr(v, "_freed", False):
        return fail("Attempted to %s an invalid (previously freed?) object instance into a '%s'." % (op, where))
    if cn:
        isc = getattr(v, "is_class", None)
        ok = False
        if isc is not None:
            try:
                ok = bool(isc(cn))
            except Exception:
                ok = False
        if not ok:
            ok = any(k.__name__ == cn for k in type(v).__mro__)
        if not ok:
            nm = getattr(v, "get_class", None)
            nm = str(nm()) if nm is not None else type(v).__name__
            return fail("Attempted to %s an object of type '%s' into a %s of incompatible type '%s'." % (op, nm, where, cn))
    if script is not None:
        if not (isinstance(script, type) and isinstance(v, script)):
            sn = getattr(script, "__name__", str(script))
            return fail("Attempted to %s an object into a %s of incompatible type '%s'." % (op, where, sn))
    return True


def validate(t, v, op, where="TypedArray"):
    """ContainerTypeValidate::validate: return the (possibly converted) value or call fail() and return the NOTHING marker."""
    tid = t[0]
    vt = vtype(v)
    if vt != tid:
        if v is None and tid == T_OBJECT:
            return v
        if can_convert_strict(vt, tid):
            return construct(tid, v)
        fail("Attempted to %s a variable of type '%s' into a %s of incompatible type '%s'." % (
            op, type_name(vt), where, type_name(tid)))
        return _NOTHING
    if tid != T_OBJECT or v is None:
        return v
    return v if _object_ok(v, t[1], t[2], op, where) else _NOTHING


_NOTHING = object()   # returned by validate() after a non-strict failure


def can_reference(a, b):
    """ContainerTypeValidate::can_reference(this=a, other=b): may a container of type `b` be used where `a` is expected."""
    if a[0] != b[0]:
        return False
    if a[0] != T_OBJECT:
        return True
    if not a[1]:
        return True
    if not b[1]:
        return False
    if a[1] != b[1] and not _class_inherits(b[1], a[1]):
        return False
    if a[2] is None:
        return True
    if b[2] is None:
        return False
    if a[2] is not b[2] and not (isinstance(b[2], type) and issubclass(b[2], a[2])):
        return False
    return True


def _class_inherits(child, parent):
    try:
        import gdapi
        return gdapi.load().is_subclass(child, parent)
    except Exception:
        return False


_UNTYPED = (T_NIL, "", None)


def _norm_t(t):
    if t is None or t[0] == T_NIL:
        return _UNTYPED
    return t


# ----------------------------------------------------------------------------------------------------------------
# Array
# ----------------------------------------------------------------------------------------------------------------
def _ro_error():
    return fail("Array is in read-only state.")


class Array(list):
    """GDScript Array.  An untyped, writable array: all hot operations are plain `list` C methods."""
    VARIANT_TYPE = T_ARRAY
    _t = None   # element type (tid, class_name, script) for TypedArray, else None

    # ---- construction -------------------------------------------------------------------------------------------
    @staticmethod
    def typed(tid, class_name="", script=None, items=None):
        """A typed array `Array[T]`: tid is a Variant type id; class_name/script only for T_OBJECT."""
        if tid == T_NIL:
            a = Array()
        else:
            if class_name and tid != T_OBJECT:
                fail("Class names can only be set for type OBJECT")
            a = TypedArray()
            a._t = (tid, str(class_name), script)
        if items is not None:
            a.assign(items)
        return a

    # ---- python protocol ----------------------------------------------------------------------------------------
    def __eq__(self, other):
        if self is other:
            return True
        if not isinstance(other, Array):
            return False
        if len(self) != len(other):
            return False
        for a, b in zip(self, other):
            if not hash_compare(a, b, False):
                return False
        return True

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((T_ARRAY, tuple(self)))

    def __add__(self, other):
        if not isinstance(other, Array):
            raise GDError("Invalid operands 'Array' and '%s' in operator '+'." % _core().type_name_of(other))
        r = Array()
        if self._t is not None and self._t[0] and _norm_t(self._t) == _norm_t(other._t):
            r = TypedArray()
            r._t = self._t
        list.extend(r, self)
        list.extend(r, other)
        return r

    def __iadd__(self, other):          # `a += b` in GDScript builds a new array and rebinds a
        return self.__add__(other)

    def __str__(self):
        return _core().to_str(self)

    def __repr__(self):
        return "Array(%s)" % list.__repr__(self)

    def __contains__(self, v):
        try:
            i = list.index(self, v)          # C speed; Python equality is a superset of the strict Variant equality
        except ValueError:
            return False
        if type(list.__getitem__(self, i)) is type(v):
            return True
        return self.find(v) != -1            # slow path: keep scanning with the strict comparison

    # ---- element access -----------------------------------------------------------------------------------------
    def size(self):
        return len(self)

    def is_empty(self):
        return not self

    def get(self, index):
        n = len(self)
        if index >= n or index < -n:
            raise GDError("Out of bounds get index '%d' (on base: 'Array')" % index)
        return self[index]

    def set(self, index, value):
        n = len(self)
        if index >= n or index < -n:
            raise GDError("Out of bounds set index '%d' (on base: 'Array')" % index)
        self[index] = value

    def front(self):
        if not self:
            return fail("Can't take value from empty array.")
        return self[0]

    def back(self):
        if not self:
            return fail("Can't take value from empty array.")
        return self[-1]

    # ---- adding / removing --------------------------------------------------------------------------------------
    push_back = list.append
    # append: inherited list.append

    def push_front(self, value):
        list.insert(self, 0, value)

    def append_array(self, array):
        if not isinstance(array, Array):
            return fail("Invalid type in function 'append_array' in base 'Array'. Cannot convert argument 1 from %s to Array." % _core().type_name_of(array))
        list.extend(self, array)

    def insert(self, position, value):
        n = len(self)
        if position < 0:
            position += n
        if position < 0 or position > n:
            fail("The calculated index %d is out of bounds (the array has %d elements). Leaving the array untouched." % (position, n))
            return ERR_INVALID_PARAMETER
        list.insert(self, position, value)
        return OK

    def pop_back(self):
        return list.pop(self) if self else None

    def pop_front(self):
        return list.pop(self, 0) if self else None

    def pop_at(self, position):
        n = len(self)
        if not n:
            return None
        if position < 0:
            position += n
        if position < 0 or position >= n:
            return fail("The calculated index %s is out of bounds (the array has %s elements). Leaving the array untouched and returning `null`." % (position, n))
        return list.pop(self, position)

    def remove_at(self, position):
        n = len(self)
        if position < 0:
            position += n
        if position < 0 or position >= n:
            return fail("The calculated index %d is out of bounds (the array has %d elements). Leaving the array untouched." % (position, n))
        del self[position]

    def erase(self, value):
        # Vector::erase uses Variant::operator== (hash_compare): String and StringName are different here
        for i, e in enumerate(self):
            if hash_compare(e, value):
                del self[i]
                return

    def clear(self):
        del self[:]

    def resize(self, size):
        n = len(self)
        if size < 0:
            fail("Condition \"p_size < 0\" is true. Returning: ERR_INVALID_PARAMETER")
            return ERR_INVALID_PARAMETER
        if size < n:
            del self[size:]
        elif size > n:
            dv = self._default_elem()
            if type(dv) in (int, float, str, bool, _NoneType):
                list.extend(self, [dv] * (size - n))
            else:   # value types / containers: a fresh default object per slot
                tid = self._t[0]
                list.extend(self, [default_value(tid) for _ in range(size - n)])
        return OK

    def _default_elem(self):
        t = self._t
        if t is None or t[0] == T_OBJECT:
            return None
        return default_value(t[0])

    def fill(self, value):
        n = len(self)
        self[:] = [value] * n

    # ---- searching ----------------------------------------------------------------------------------------------
    def find(self, what, from_=0):
        n = len(self)
        if n == 0 or from_ < 0:
            return -1
        tv = type(what)
        i = from_
        index = list.index
        while True:
            try:
                i = index(self, what, i)
            except ValueError:
                return -1
            e = self[i]
            if type(e) is tv:
                if tv is not float or e == what:
                    return i
            elif string_like_compare(e, what):
                return i
            i += 1

    def rfind(self, what, from_=-1):
        n = len(self)
        if n == 0:
            return -1
        if from_ < 0:
            from_ += n
        if from_ < 0 or from_ >= n:
            from_ = n - 1
        for i in range(from_, -1, -1):
            if string_like_compare(self[i], what):
                return i
        return -1

    def find_custom(self, callable_, from_=0):
        if from_ < 0 or not self:
            return -1
        for i in range(from_, len(self)):
            res = _call(callable_, self[i])
            if type(res) is not bool:
                fail("Error calling method from 'find_custom': Return type of callable must be boolean.")
                return -1
            if res:
                return i
        return -1

    def rfind_custom(self, callable_, from_=-1):
        n = len(self)
        if n == 0:
            return -1
        if from_ < 0:
            from_ += n
        if from_ < 0 or from_ >= n:
            from_ = n - 1
        for i in range(from_, -1, -1):
            res = _call(callable_, self[i])
            if type(res) is not bool:
                fail("Error calling method from 'rfind_custom': Return type of callable must be boolean.")
                return -1
            if res:
                return i
        return -1

    def count(self, value):
        c = 0
        for e in self:
            if string_like_compare(e, value):
                c += 1
        return c

    def has(self, value):
        return self.__contains__(value)

    # ---- functional ---------------------------------------------------------------------------------------------
    def filter(self, callable_):
        r = self._like()
        for e in self:
            if _call(callable_, e):
                list.append(r, e)
        return r

    def map(self, callable_):
        return Array([_call(callable_, e) for e in self])

    def reduce(self, callable_, accum=None):
        start = 0
        ret = accum
        if ret is None and len(self) > 0:
            ret = self[0]
            start = 1
        for i in range(start, len(self)):
            ret = _call(callable_, ret, self[i])
        return ret

    def any(self, callable_):
        for e in self:
            if _call(callable_, e):
                return True
        return False

    def all(self, callable_):
        for e in self:
            if not _call(callable_, e):
                return False
        return True

    # ---- order --------------------------------------------------------------------------------------------------
    def sort(self):
        try:
            list.sort(self)
        except TypeError:
            list.sort(self, key=cmp_to_key(_cmp_less))

    def sort_custom(self, callable_):
        f = callable_ if callable(callable_) else callable_.call
        list.sort(self, key=lambda v: _K(v, f))

    def shuffle(self):
        n = len(self)
        if n < 2:
            return
        r = _rand_u32
        for i in range(n - 1, 0, -1):
            j = r() % (i + 1)
            self[i], self[j] = self[j], self[i]

    def reverse(self):
        list.reverse(self)

    def pick_random(self):
        if not self:
            return fail("Can't take value from empty array.")
        return self[_rand_u32() % len(self)]

    def min(self):
        n = len(self)
        if n == 0:
            return None
        mi = 0
        for i in range(1, n):
            try:
                if self[i] < self[mi]:
                    mi = i
            except TypeError:
                return None
        return self[mi]

    def max(self):
        n = len(self)
        if n == 0:
            return None
        mi = 0
        for i in range(1, n):
            try:
                if self[i] > self[mi]:
                    mi = i
            except TypeError:
                return None
        return self[mi]

    def bsearch(self, value, before=True):
        lo, hi = 0, len(self)
        if before:
            while lo < hi:
                mid = (lo + hi) >> 1
                if _less(self[mid], value):
                    lo = mid + 1
                else:
                    hi = mid
        else:
            while lo < hi:
                mid = (lo + hi) >> 1
                if _less(value, self[mid]):
                    hi = mid
                else:
                    lo = mid + 1
        return lo

    def bsearch_custom(self, value, func, before=True):
        lo, hi = 0, len(self)
        if before:
            while lo < hi:
                mid = (lo + hi) >> 1
                if _bool(_call(func, self[mid], value)):
                    lo = mid + 1
                else:
                    hi = mid
        else:
            while lo < hi:
                mid = (lo + hi) >> 1
                if _bool(_call(func, value, self[mid])):
                    hi = mid
                else:
                    lo = mid + 1
        return lo

    # ---- copying ------------------------------------------------------------------------------------------------
    def _like(self):
        """An empty array of the same element type (writable)."""
        if self._t is not None and self._t[0]:
            r = TypedArray()
            r._t = self._t
            return r
        return Array()

    def duplicate(self, deep=False):
        r = self._like()
        if deep:
            list.extend(r, [_dup(e) for e in self])
        else:
            list.extend(r, self)
        return r

    def duplicate_deep(self, deep_subresources_mode=1):
        return self.duplicate(True)

    def slice(self, begin, end=INT_MAX32, step=1, deep=False):
        r = self._like()
        if step == 0:
            fail("Slice step cannot be zero.")
            return r
        s = len(self)
        if s == 0 or (begin < -s and step < 0) or (begin >= s and step > 0):
            return r
        b = min(max(begin, -s), s - 1)
        if b < 0:
            b += s
        e = min(max(end, -s - 1), s)
        if e < 0:
            e += s
        if step > 0 and b > e:
            fail("Slice step is positive, but bounds are decreasing.")
            return r
        if step < 0 and b < e:
            fail("Slice step is negative, but bounds are increasing.")
            return r
        diff = e - b
        n = (abs(diff) // abs(step)) + (1 if abs(diff) % abs(step) else 0)
        src = b
        for _ in range(n):
            v = self[src]
            list.append(r, _dup(v) if deep else v)
            src += step
        return r

    def assign(self, array):
        """Array::assign: copy the contents of another array, converting to this array's element type."""
        src = list(array)
        st = _norm_t(getattr(array, "_t", None)) if isinstance(array, Array) else _UNTYPED
        self._assign_list(src, st)

    def _assign_list(self, src, st):
        self[:] = src

    # ---- typing / flags -----------------------------------------------------------------------------------------
    def is_typed(self):
        return self._t is not None and self._t[0] != T_NIL

    def is_same_typed(self, array):
        return _norm_t(self._t) == _norm_t(getattr(array, "_t", None))

    def get_typed_builtin(self):
        return self._t[0] if self._t else 0

    def get_typed_class_name(self):
        return _strtype("StringName")(self._t[1] if self._t else "")

    def get_typed_script(self):
        return self._t[2] if self._t else None

    def make_read_only(self):
        if self._t is None:
            self._t = _UNTYPED
        self.__class__ = ReadOnlyArray

    def is_read_only(self):
        return False

    def hash(self):
        return _core().gd_hash(self)

    def recursive_equal(self, array, recursion_count=0):
        return self == array


class _K:
    """Sort key whose `<` calls the user comparator once (Python's sort only needs `<`)."""
    __slots__ = ("v", "f")

    def __init__(self, v, f):
        self.v = v
        self.f = f

    def __lt__(self, other):
        return bool(self.f(self.v, other.v))


def _cmp_less(a, b):
    if _less(a, b):
        return -1
    if _less(b, a):
        return 1
    return 0


def _dup(v):
    """Variant::recursive_duplicate(deep=true) for the element types that matter (Array, Dictionary)."""
    if isinstance(v, Array):
        return v.duplicate(True)
    if isinstance(v, Dictionary):
        return v.duplicate(True)
    return v


def _rand_u32():
    try:
        from . import rand
        return rand.randi()
    except (ImportError, AttributeError):
        import random
        return random.getrandbits(32)


class TypedArray(Array):
    """`Array[T]`: validates (and converts) every stored value."""
    __slots__ = ()
    _t = _UNTYPED

    def _v(self, value, op):
        t = self._t
        if t is None or t[0] == T_NIL:
            return value
        return validate(t, value, op)

    def __setitem__(self, i, value):
        if isinstance(i, slice):
            return list.__setitem__(self, i, [self._v(x, "set") for x in value])
        v = self._v(value, "set")
        if v is not _NOTHING:
            list.__setitem__(self, i, v)

    def append(self, value):
        v = self._v(value, "push_back")
        if v is not _NOTHING:
            list.append(self, v)

    push_back = append

    def push_front(self, value):
        v = self._v(value, "push_front")
        if v is not _NOTHING:
            list.insert(self, 0, v)

    def set(self, index, value):
        n = len(self)
        if index >= n or index < -n:
            raise GDError("Out of bounds set index '%d' (on base: 'Array')" % index)
        v = self._v(value, "set")
        if v is not _NOTHING:
            list.__setitem__(self, index, v)

    def append_array(self, array):
        if not isinstance(array, Array):
            return fail("Invalid type in function 'append_array' in base 'Array'. Cannot convert argument 1 from %s to Array." % _core().type_name_of(array))
        t = self._t
        if t is None or t[0] == T_NIL or can_reference(t, _norm_t(array._t)):
            list.extend(self, array)
            return
        out = []
        for x in list(array):
            v = validate(t, x, "append_array")
            if v is _NOTHING:
                return
            out.append(v)
        list.extend(self, out)

    def insert(self, position, value):
        v = self._v(value, "insert")
        if v is _NOTHING:
            return ERR_INVALID_PARAMETER
        return Array.insert(self, position, v)

    def fill(self, value):
        v = self._v(value, "fill")
        if v is not _NOTHING:
            self[:] = [v] * len(self)

    def erase(self, value):
        v = self._v(value, "erase")
        if v is not _NOTHING:
            Array.erase(self, v)

    def find(self, what, from_=0):
        if not self:
            return -1
        v = self._v(what, "find")
        return -1 if v is _NOTHING else Array.find(self, v, from_)

    def rfind(self, what, from_=-1):
        if not self:
            return -1
        v = self._v(what, "rfind")
        return -1 if v is _NOTHING else Array.rfind(self, v, from_)

    def count(self, value):
        if not self:
            return 0
        v = self._v(value, "count")
        return 0 if v is _NOTHING else Array.count(self, v)

    def has(self, value):
        v = self._v(value, "use 'has' with")
        return False if v is _NOTHING else Array.find(self, v) != -1

    def __contains__(self, value):
        return self.has(value)

    def bsearch(self, value, before=True):
        v = self._v(value, "binary search using")
        return -1 if v is _NOTHING else Array.bsearch(self, v, before)

    def bsearch_custom(self, value, func, before=True):
        v = self._v(value, "binary search with a custom comparator using")
        return -1 if v is _NOTHING else Array.bsearch_custom(self, v, func, before)

    def _assign_list(self, src, st):
        t = self._t
        if t is None or t[0] == T_NIL or _norm_t(st) == _norm_t(t) or (st[0] == T_OBJECT and can_reference(t, st)):
            self[:] = src
            return
        if t[0] == T_OBJECT or st[0] == T_OBJECT:
            if st[0] == T_NIL and t[0] == T_OBJECT or (st[0] == T_OBJECT and can_reference(st, t)):
                for i, e in enumerate(src):
                    if e is not None and (vtype(e) != T_OBJECT or validate(t, e, "assign") is _NOTHING):
                        return fail("Unable to convert array index %d from '%s' to '%s'." % (i, type_name(vtype(e)), type_name(t[0])))
                self[:] = src
                return
            return fail('Cannot assign contents of "Array[%s]" to "Array[%s]".' % (type_name(st[0]), type_name(t[0])))
        out = []
        if st[0] == T_NIL:
            for i, e in enumerate(src):
                if vtype(e) == t[0]:
                    out.append(e)
                elif can_convert_strict(vtype(e), t[0]):
                    out.append(construct(t[0], e))
                else:
                    return fail("Unable to convert array index %d from '%s' to '%s'." % (i, type_name(vtype(e)), type_name(t[0])))
        elif can_convert_strict(st[0], t[0]):
            out = [construct(t[0], e) for e in src]
        else:
            return fail("Cannot assign contents of 'Array[%s]' to 'Array[%s]'." % (type_name(st[0]), type_name(t[0])))
        self[:] = out


class ReadOnlyArray(TypedArray):
    """After `make_read_only()`: every mutator fails with `Array is in read-only state.`"""
    __slots__ = ()

    def _ro(self, *a, **k):
        return _ro_error()

    def __setitem__(self, i, v):
        return _ro_error()

    def __delitem__(self, i):
        return _ro_error()

    append = push_back = push_front = set = append_array = fill = erase = clear = reverse = sort = sort_custom = _ro
    shuffle = remove_at = assign = _ro

    def insert(self, position, value):
        _ro_error()
        return ERR_LOCKED

    def resize(self, size):
        _ro_error()
        return ERR_LOCKED

    def pop_back(self):
        return _ro_error()

    pop_front = pop_at = pop_back

    def is_read_only(self):
        return True

    def make_read_only(self):
        pass


# ----------------------------------------------------------------------------------------------------------------
# Dictionary
# ----------------------------------------------------------------------------------------------------------------
def _dro():
    return fail("Dictionary is in read-only state.")


class Dictionary(dict):
    """GDScript Dictionary (insertion ordered).  Reading a missing key raises GDError through `__missing__`."""
    VARIANT_TYPE = T_DICTIONARY
    _kt = None
    _vt = None

    @staticmethod
    def typed(key_tid=0, value_tid=0, key_class="", key_script=None, value_class="", value_script=None, items=None):
        """`Dictionary[K, V]`; (0, 0) gives an untyped dictionary."""
        if key_tid == T_NIL and value_tid == T_NIL:
            d = Dictionary()
        else:
            if (key_class and key_tid != T_OBJECT) or (value_class and value_tid != T_OBJECT):
                fail("Class names can only be set for type OBJECT.")
            d = TypedDictionary()
            d._kt = (key_tid, str(key_class), key_script)
            d._vt = (value_tid, str(value_class), value_script)
        if items is not None:
            d.assign(items)
        return d

    def __missing__(self, key):
        raise GDError("Invalid access to property or key '%s' on a base object of type 'Dictionary'." % _core().to_str(key))

    def __eq__(self, other):
        if self is other:
            return True
        if not isinstance(other, Dictionary) or len(self) != len(other):
            return False
        for k, v in dict.items(self):
            if k not in other:
                return False
            if not hash_compare(v, dict.__getitem__(other, k), False):
                return False
        return True

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((T_DICTIONARY, tuple(sorted(hash((k, v)) for k, v in dict.items(self)))))

    def __str__(self):
        return _core().to_str(self)

    def __repr__(self):
        return "Dictionary(%s)" % dict.__repr__(self)

    def __or__(self, other):
        raise GDError("Invalid operands 'Dictionary' and '%s' in operator '|'." % _core().type_name_of(other))

    # GDScript API ------------------------------------------------------------------------------------------------
    size = dict.__len__
    get = dict.get          # get(key, default=null)

    has = dict.__contains__

    def has_all(self, keys):
        for k in keys:
            if k not in self:
                return False
        return True

    def is_empty(self):
        return not self

    def set(self, key, value):
        self[key] = value
        return True

    def erase(self, key):
        if key in self:
            del self[key]
            return True
        return False

    def keys(self):
        return Array(dict.keys(self))

    def values(self):
        return Array(dict.values(self))

    def get_or_add(self, key, default=None):
        if key in self:
            return dict.__getitem__(self, key)
        self[key] = default
        return default

    def find_key(self, value):
        for k, v in dict.items(self):
            if hash_compare(v, value) or (isinstance(v, str) and isinstance(value, str) and str.__eq__(v, value)):
                return k
        return None

    def merge(self, dictionary, overwrite=False):
        for k, v in dict.items(dictionary):
            if overwrite or k not in self:
                self[k] = v

    def merged(self, dictionary, overwrite=False):
        r = self.duplicate()
        r.merge(dictionary, overwrite)
        return r

    def duplicate(self, deep=False):
        if self._kt is not None or self._vt is not None:
            r = TypedDictionary()
            r._kt, r._vt = self._kt, self._vt
        else:
            r = Dictionary()
        if deep:
            for k, v in dict.items(self):
                dict.__setitem__(r, _dup(k), _dup(v))
        else:
            dict.update(r, self)
        return r

    def duplicate_deep(self, deep_subresources_mode=1):
        return self.duplicate(True)

    def sort(self):
        items = list(dict.items(self))
        try:
            items.sort(key=lambda kv: kv[0])
        except TypeError:
            items.sort(key=cmp_to_key(lambda a, b: _cmp_less(a[0], b[0])))
        dict.clear(self)
        dict.update(self, items)

    def hash(self):
        return _core().gd_hash(self)

    def recursive_equal(self, dictionary, recursion_count=0):
        return self == dictionary

    def assign(self, dictionary):
        dict.clear(self)
        dict.update(self, dictionary)

    def is_typed(self):
        return self.is_typed_key() or self.is_typed_value()

    def is_typed_key(self):
        return self._kt is not None and self._kt[0] != T_NIL

    def is_typed_value(self):
        return self._vt is not None and self._vt[0] != T_NIL

    def is_same_typed(self, dictionary):
        return self.is_same_typed_key(dictionary) and self.is_same_typed_value(dictionary)

    def is_same_typed_key(self, dictionary):
        return _norm_t(self._kt) == _norm_t(getattr(dictionary, "_kt", None))

    def is_same_typed_value(self, dictionary):
        return _norm_t(self._vt) == _norm_t(getattr(dictionary, "_vt", None))

    def get_typed_key_builtin(self):
        return self._kt[0] if self._kt else 0

    def get_typed_value_builtin(self):
        return self._vt[0] if self._vt else 0

    def get_typed_key_class_name(self):
        return _strtype("StringName")(self._kt[1] if self._kt else "")

    def get_typed_value_class_name(self):
        return _strtype("StringName")(self._vt[1] if self._vt else "")

    def get_typed_key_script(self):
        return self._kt[2] if self._kt else None

    def get_typed_value_script(self):
        return self._vt[2] if self._vt else None

    def make_read_only(self):
        if self._kt is None:
            self._kt = _UNTYPED
        if self._vt is None:
            self._vt = _UNTYPED
        self.__class__ = ReadOnlyDictionary

    def is_read_only(self):
        return False


class TypedDictionary(Dictionary):
    """`Dictionary[K, V]`: keys and values are validated/converted on every store."""
    __slots__ = ()
    _kt = _UNTYPED
    _vt = _UNTYPED

    def _k(self, key, op):
        t = self._kt
        return key if t is None or t[0] == T_NIL else validate(t, key, op, "TypedDictionary.Key")

    def _v(self, value, op):
        t = self._vt
        return value if t is None or t[0] == T_NIL else validate(t, value, op, "TypedDictionary.Value")

    def __setitem__(self, key, value):
        k = self._k(key, "set")
        if k is _NOTHING:
            return
        v = self._v(value, "set")
        if v is not _NOTHING:
            dict.__setitem__(self, k, v)

    def __getitem__(self, key):
        k = self._k(key, "use `operator[]`")
        if k is _NOTHING:
            return default_value(self._vt[0]) if self._vt and self._vt[0] else None
        return dict.__getitem__(self, k)

    def __contains__(self, key):
        k = self._k(key, "use 'has'")
        return False if k is _NOTHING else dict.__contains__(self, k)

    def get(self, key, default=None):
        k = self._k(key, "get")
        return default if k is _NOTHING else dict.get(self, k, default)

    def has(self, key):
        return self.__contains__(key)

    def erase(self, key):
        k = self._k(key, "erase")
        if k is _NOTHING or not dict.__contains__(self, k):
            return False
        dict.__delitem__(self, k)
        return True

    def get_or_add(self, key, default=None):
        k = self._k(key, "get_or_add")
        if k is _NOTHING:
            return default
        if dict.__contains__(self, k):
            return dict.__getitem__(self, k)
        v = self._v(default, "add")
        if v is _NOTHING:
            return default
        dict.__setitem__(self, k, v)
        return v

    def merge(self, dictionary, overwrite=False):
        for kk, vv in dict.items(dictionary):
            k = self._k(kk, "merge")
            if k is _NOTHING:
                return
            v = self._v(vv, "merge")
            if v is _NOTHING:
                return
            if overwrite or not dict.__contains__(self, k):
                dict.__setitem__(self, k, v)

    def find_key(self, value):
        v = self._v(value, "find_key")
        return None if v is _NOTHING else Dictionary.find_key(self, v)

    def keys(self):
        a = Array.typed(self._kt[0], self._kt[1], self._kt[2]) if self._kt and self._kt[0] else Array()
        list.extend(a, dict.keys(self))
        return a

    def values(self):
        a = Array.typed(self._vt[0], self._vt[1], self._vt[2]) if self._vt and self._vt[0] else Array()
        list.extend(a, dict.values(self))
        return a

    def assign(self, dictionary):
        kt, vt = self._kt, self._vt
        out = {}
        for kk, vv in dict.items(dictionary):
            k = kk if not kt or not kt[0] else self._conv(kt, kk, "key")
            v = vv if not vt or not vt[0] else self._conv(vt, vv, "value")
            if k is _NOTHING or v is _NOTHING:
                return
            out[k] = v
        dict.clear(self)
        dict.update(self, out)

    @staticmethod
    def _conv(t, x, what):
        vt = vtype(x)
        if vt == t[0]:
            if t[0] == T_OBJECT and x is not None and validate(t, x, "assign") is _NOTHING:
                return _NOTHING
            return x
        if x is None and t[0] == T_OBJECT:
            return x
        if can_convert_strict(vt, t[0]):
            return construct(t[0], x)
        fail('Unable to convert %s from "%s" to "%s".' % (what, type_name(vt), type_name(t[0])))
        return _NOTHING


class ReadOnlyDictionary(TypedDictionary):
    __slots__ = ()

    def _ro(self, *a, **k):
        return _dro()

    __setitem__ = __delitem__ = clear = merge = assign = sort = _ro

    def erase(self, key):
        _dro()
        return False

    def set(self, key, value):
        _dro()
        return False

    def get_or_add(self, key, default=None):
        if key in self:
            return dict.__getitem__(self, key)
        return _dro()

    def is_read_only(self):
        return True

    def make_read_only(self):
        pass

    def __getitem__(self, key):
        return Dictionary.__getitem__(self, key)


def array_ctor(*args):
    """GDScript constructors of Array: `Array()`, `Array(from)` (shares the data when `from` is an Array),
    `Array(packed)`, `Array(base, type, class_name, script)` (typed array made from base)."""
    n = len(args)
    if n == 0:
        return Array()
    if n == 1:
        a = args[0]
        if isinstance(a, Array):
            return a
        if vtype(a) in _PACKED_T:
            return Array(a)
        raise GDError("Invalid type in constructor 'Array'. Cannot convert argument 1 from %s to Array." % _core().type_name_of(a))
    if n == 4:
        base, tid, cn, script = args
        return Array.typed(tid, cn, script, items=base)
    raise GDError("Invalid constructor 'Array(%s)'." % ", ".join(_core().type_name_of(a) for a in args))


def dict_ctor(*args):
    n = len(args)
    if n == 0:
        return Dictionary()
    if n == 1:
        a = args[0]
        if isinstance(a, Dictionary):
            return a
        raise GDError("Invalid type in constructor 'Dictionary'. Cannot convert argument 1 from %s to Dictionary." % _core().type_name_of(a))
    if n == 7:
        base, kt, kc, ks, vt, vc, vs = args
        return Dictionary.typed(kt, vt, kc, ks, vc, vs, items=base)
    raise GDError("Invalid constructor 'Dictionary(%s)'." % ", ".join(_core().type_name_of(a) for a in args))


# ----------------------------------------------------------------------------------------------------------------
# Packed arrays
# ----------------------------------------------------------------------------------------------------------------
def _bad(v, ename, tname):
    raise GDError("Invalid type in function in base '%s'. Cannot convert argument from %s to %s." % (
        tname, _core().type_name_of(v), ename))


def _co_int_base(v, bits, name):
    t = type(v)
    if t is int:
        pass
    elif t is bool:
        v = int(v)
    elif t is float:
        v = _f2i(v)
    else:
        _bad(v, "int", name)
    return v


def _co_byte(v):
    if type(v) is int and 0 <= v <= 255:
        return v
    return _co_int_base(v, 8, "PackedByteArray") & 0xFF


def _co_i32(v):
    if type(v) is int and -2147483648 <= v <= 2147483647:
        return v
    return ((_co_int_base(v, 32, "PackedInt32Array") + 0x80000000) & 0xFFFFFFFF) - 0x80000000


def _co_i64(v):
    if type(v) is int and -0x8000000000000000 <= v <= 0x7FFFFFFFFFFFFFFF:
        return v
    return ((_co_int_base(v, 64, "PackedInt64Array") + 0x8000000000000000) & 0xFFFFFFFFFFFFFFFF) - 0x8000000000000000


def _co_f64(v):
    t = type(v)
    if t is float:
        return v
    if t is int or t is bool:
        return float(v)
    _bad(v, "float", "PackedFloat64Array")


def _co_f32(v):
    t = type(v)
    if t is not float:
        if t is int or t is bool:
            v = float(v)
        else:
            _bad(v, "float", "PackedFloat32Array")
    return _f32(v) if config.float32 else v


def _co_str(v):
    t = type(v)
    if t is str:
        return v
    if isinstance(v, str):
        return str.__str__(v)
    _bad(v, "String", "PackedStringArray")


def _co_vec(name, tid, itid):
    def co(v):
        vt = vtype(v)
        if vt == tid:
            return v
        if vt == itid:
            return _valtype(name)(v)
        _bad(v, name, "Packed%sArray" % name)
    return co


class _Packed(list):
    """Base of the ten Packed*Array classes.  `a[i]`, `len(a)`, iteration and `a[i] = v` are C speed."""
    VARIANT_TYPE = 0
    _tname = ""
    _checked = False
    _co = staticmethod(lambda v: v)

    @classmethod
    def _dflt(cls):
        return 0

    def __init__(self, src=()):
        if src:
            if type(src) is type(self) or (self.VARIANT_TYPE == T_PBA and type(src) in (bytes, bytearray)):
                list.__init__(self, src)
            else:
                co = self._co
                try:
                    list.__init__(self, [co(x) for x in src])
                except TypeError:
                    raise GDError("Invalid type in constructor '%s'. Cannot convert argument 1 from %s to Array." % (
                        self._tname, _core().type_name_of(src))) from None

    @classmethod
    def _new(cls, items):
        r = cls()
        list.extend(r, items)
        return r

    # ---- protocol -----------------------------------------------------------------------------------------------
    def __eq__(self, other):
        return type(other) is type(self) and list.__eq__(self, other)

    def __ne__(self, other):
        return not (type(other) is type(self) and list.__eq__(self, other))

    def __hash__(self):
        return hash((self.VARIANT_TYPE, tuple(self)))

    def __add__(self, other):
        if type(other) is not type(self):
            raise GDError("Invalid operands '%s' and '%s' in operator '+'." % (self._tname, _core().type_name_of(other)))
        r = type(self)()
        list.extend(r, self)
        list.extend(r, other)
        return r

    def __iadd__(self, other):
        return self.__add__(other)

    def __str__(self):
        return _core().to_str(self)

    def __repr__(self):
        return "%s(%s)" % (self._tname, list.__repr__(self))

    # ---- API ----------------------------------------------------------------------------------------------------
    def size(self):
        return len(self)

    def is_empty(self):
        return not self

    def clear(self):
        del self[:]

    def get(self, index):
        n = len(self)
        if index >= n or index < -n:
            raise GDError("Index p_index = %d is out of bounds (size() = %d)." % (index, n))
        return self[index]

    def set(self, index, value):
        n = len(self)
        if index >= n or index < -n:
            raise GDError("Index p_index = %d is out of bounds (size() = %d)." % (index, n))
        list.__setitem__(self, index, self._co(value))

    def push_back(self, value):
        list.append(self, self._co(value))
        return False

    def append(self, value):
        list.append(self, self._co(value))
        return False

    def append_array(self, array):
        if type(array) is not type(self):
            if isinstance(array, Array):
                array = type(self)(array)  # Godot converts an Array argument to the packed type (Variant::can_convert_strict)
            else:
                raise GDError("Invalid type in function 'append_array' in base '%s'. Cannot convert argument 1 from %s to %s." % (
                    self._tname, _core().type_name_of(array), self._tname))
        list.extend(self, array)

    def insert(self, at_index, value):
        n = len(self)
        if at_index < 0 or at_index > n:
            fail("Index p_pos = %d is out of bounds (new_size = %d)." % (at_index, n + 1))
            return ERR_INVALID_PARAMETER
        list.insert(self, at_index, self._co(value))
        return OK

    def remove_at(self, index):
        n = len(self)
        if index < 0 or index >= n:
            return fail("Index p_index = %d is out of bounds (size() = %d)." % (index, n))
        del self[index]

    def resize(self, new_size):
        n = len(self)
        if new_size < 0:
            fail("Condition \"p_size < 0\" is true. Returning: ERR_INVALID_PARAMETER")
            return ERR_INVALID_PARAMETER
        if new_size < n:
            del self[new_size:]
        else:
            d = self._dflt
            list.extend(self, [d() for _ in range(new_size - n)])
        return OK

    def fill(self, value):
        v = self._co(value)
        self[:] = [v] * len(self)

    def find(self, value, from_=0):
        if from_ < 0 or not self:
            return -1
        try:
            return list.index(self, self._co(value), from_)
        except ValueError:
            return -1

    def rfind(self, value, from_=-1):
        n = len(self)
        if from_ < 0:
            from_ += n
        if from_ < 0 or from_ >= n:
            from_ = n - 1
        v = self._co(value)
        for i in range(from_, -1, -1):
            if self[i] == v:
                return i
        return -1

    def count(self, value):
        return list.count(self, self._co(value))

    def has(self, value):
        return list.__contains__(self, self._co(value))

    def erase(self, value):
        try:
            list.remove(self, self._co(value))
            return True
        except ValueError:
            return False

    def reverse(self):
        list.reverse(self)

    def sort(self):
        list.sort(self)

    def bsearch(self, value, before=True):
        v = self._co(value)
        lo, hi = 0, len(self)
        if before:
            while lo < hi:
                mid = (lo + hi) >> 1
                if self[mid] < v:
                    lo = mid + 1
                else:
                    hi = mid
        else:
            while lo < hi:
                mid = (lo + hi) >> 1
                if v < self[mid]:
                    hi = mid
                else:
                    lo = mid + 1
        return lo

    def duplicate(self):
        r = type(self)()
        list.extend(r, self)
        return r

    def slice(self, begin, end=INT_MAX32):
        s = len(self)
        b = min(max(begin, -s), s)
        if b < 0:
            b += s
        e = min(max(end, -s), s)
        if e < 0:
            e += s
        if b > e:
            fail("Condition \"begin > end\" is true. Returning: result")
            return type(self)()
        return type(self)._new(self[b:e])

    def to_byte_array(self):
        return PackedByteArray(self._pack())

    def _pack(self):
        raise GDError("to_byte_array is not available on %s" % self._tname)


class PackedByteArray(_Packed):
    VARIANT_TYPE = T_PBA
    _tname = "PackedByteArray"
    _co = staticmethod(_co_byte)

    def to_bytes(self):
        """Python `bytes` of the content (helper for tests and the other gdrt modules)."""
        return bytes(self)

    # ---- string helpers
    def get_string_from_utf8(self):
        try:
            return bytes(self).decode("utf-8")
        except UnicodeDecodeError:
            return ""                                   # XML: returns an empty string if the source is not valid UTF-8

    def get_string_from_ascii(self):
        return bytes(self).decode("latin-1")            # XML: maps every byte to a character

    def get_string_from_utf16(self):
        return bytes(self).decode("utf-16-le", errors="replace")

    def get_string_from_utf32(self):
        return bytes(self).decode("utf-32-le", errors="replace")

    def get_string_from_wchar(self):
        return bytes(self).decode("utf-32-le", errors="replace")

    def get_string_from_multibyte_char(self, encoding=""):
        return bytes(self).decode(encoding or "utf-8", errors="replace")

    def hex_encode(self):
        return bytes(self).hex()

    # ---- number codecs
    def _chk(self, off, n):
        if off < 0 or off > len(self) - n:
            fail("Condition \"p_offset < 0 || p_offset > size - %d\" is true. Returning: 0" % n)
            return False
        return True

    def _dec(self, fmt, off, n, default=0):
        if not self._chk(off, n):
            return default
        return struct.unpack_from(fmt, bytes(self[off:off + n]))[0]

    def _enc(self, fmt, off, n, value):
        if not self._chk(off, n):
            return
        self[off:off + n] = struct.pack(fmt, value)

    def decode_u8(self, byte_offset):
        return self._dec("<B", byte_offset, 1)

    def decode_s8(self, byte_offset):
        return self._dec("<b", byte_offset, 1)

    def decode_u16(self, byte_offset):
        return self._dec("<H", byte_offset, 2)

    def decode_s16(self, byte_offset):
        return self._dec("<h", byte_offset, 2)

    def decode_u32(self, byte_offset):
        return self._dec("<I", byte_offset, 4)

    def decode_s32(self, byte_offset):
        return self._dec("<i", byte_offset, 4)

    def decode_u64(self, byte_offset):
        return self._dec("<q", byte_offset, 8)          # variant_call.cpp: (int64_t)decode_uint64(): the result is signed

    def decode_s64(self, byte_offset):
        return self._dec("<q", byte_offset, 8)

    def decode_half(self, byte_offset):
        return self._dec("<e", byte_offset, 2, 0.0)

    def decode_float(self, byte_offset):
        return self._dec("<f", byte_offset, 4, 0.0)

    def decode_double(self, byte_offset):
        return self._dec("<d", byte_offset, 8, 0.0)

    def encode_u8(self, byte_offset, value):
        self._enc("<B", byte_offset, 1, value & 0xFF)

    def encode_s8(self, byte_offset, value):
        self._enc("<b", byte_offset, 1, ((value + 0x80) & 0xFF) - 0x80)

    def encode_u16(self, byte_offset, value):
        self._enc("<H", byte_offset, 2, value & 0xFFFF)

    def encode_s16(self, byte_offset, value):
        self._enc("<h", byte_offset, 2, ((value + 0x8000) & 0xFFFF) - 0x8000)

    def encode_u32(self, byte_offset, value):
        self._enc("<I", byte_offset, 4, value & 0xFFFFFFFF)

    def encode_s32(self, byte_offset, value):
        self._enc("<i", byte_offset, 4, ((value + 0x80000000) & 0xFFFFFFFF) - 0x80000000)

    def encode_u64(self, byte_offset, value):
        self._enc("<Q", byte_offset, 8, value & 0xFFFFFFFFFFFFFFFF)

    def encode_s64(self, byte_offset, value):
        self._enc("<q", byte_offset, 8, ((value + 0x8000000000000000) & 0xFFFFFFFFFFFFFFFF) - 0x8000000000000000)

    def encode_half(self, byte_offset, value):
        self._enc("<e", byte_offset, 2, float(value))

    def encode_float(self, byte_offset, value):
        self._enc("<f", byte_offset, 4, float(value))

    def encode_double(self, byte_offset, value):
        self._enc("<d", byte_offset, 8, float(value))

    def _bswap(self, n, offset, count):
        size = len(self)
        if count < 0:
            count = (size - offset) // n
        if offset < 0 or offset + count * n > size:
            return fail("Condition \"p_offset < 0 || p_offset + p_count * %d > size\" is true." % n)
        for i in range(count):
            a = offset + i * n
            self[a:a + n] = self[a:a + n][::-1]

    def bswap16(self, offset=0, count=-1):
        self._bswap(2, offset, count)

    def bswap32(self, offset=0, count=-1):
        self._bswap(4, offset, count)

    def bswap64(self, offset=0, count=-1):
        self._bswap(8, offset, count)

    # ---- typed views
    def _to_typed(self, cls, fmt, n, name):
        size = len(self)
        if size % n:
            fail("Condition \"size %% %d != 0\" is true. Returning: %s()" % (n, name))
            return cls()
        cnt = size // n
        vals = struct.unpack("<%d%s" % (cnt * (n // struct.calcsize("<" + fmt)), fmt), bytes(self)) if size else ()
        return cls._from_flat(vals)

    def to_int32_array(self):
        return self._to_typed(PackedInt32Array, "i", 4, "PackedInt32Array")

    def to_int64_array(self):
        return self._to_typed(PackedInt64Array, "q", 8, "PackedInt64Array")

    def to_float32_array(self):
        return self._to_typed(PackedFloat32Array, "f", 4, "PackedFloat32Array")

    def to_float64_array(self):
        return self._to_typed(PackedFloat64Array, "d", 8, "PackedFloat64Array")

    def to_vector2_array(self):
        return self._to_typed(PackedVector2Array, "f", 8, "PackedVector2Array")

    def to_vector3_array(self):
        return self._to_typed(PackedVector3Array, "f", 12, "PackedVector3Array")

    def to_vector4_array(self):
        return self._to_typed(PackedVector4Array, "f", 16, "PackedVector4Array")

    def to_color_array(self):
        return self._to_typed(PackedColorArray, "f", 16, "PackedColorArray")

    # ---- compression (zlib/gzip from the standard library; FASTLZ, ZSTD, BROTLI are not available)
    def compress(self, compression_mode=0):
        data = bytes(self)
        if compression_mode == 1:
            return PackedByteArray(zlib.compress(data))
        if compression_mode == 3:
            import gzip
            return PackedByteArray(gzip.compress(data, mtime=0))
        if compression_mode == 2:
            try:
                from compression import zstd
                return PackedByteArray(zstd.compress(data))
            except ImportError:
                pass
        fail("Compression mode %d is not available in gdrt (supported: DEFLATE=1, GZIP=3, ZSTD=2)." % compression_mode)
        return PackedByteArray()

    def decompress(self, buffer_size, compression_mode=0):
        out = self._decompress(compression_mode)
        if out is None:
            return PackedByteArray()
        if len(out) > buffer_size:
            fail("Decompression failed: the output does not fit in buffer_size (%d)." % buffer_size)
            return PackedByteArray()
        return PackedByteArray(out)

    def decompress_dynamic(self, max_output_size, compression_mode=0):
        if compression_mode not in (1, 3, 4):
            fail("decompress_dynamic only accepts brotli, gzip and deflate compression modes.")
            return PackedByteArray()
        out = self._decompress(compression_mode)
        if out is None:
            return PackedByteArray()
        if max_output_size >= 0 and len(out) > max_output_size:
            fail("Decompressed data exceeded max_output_size (%d)." % max_output_size)
            return PackedByteArray()
        return PackedByteArray(out)

    def _decompress(self, mode):
        data = bytes(self)
        try:
            if mode == 1:
                return zlib.decompress(data)
            if mode == 3:
                import gzip
                return gzip.decompress(data)
            if mode == 2:
                from compression import zstd
                return zstd.decompress(data)
        except Exception:
            fail("Failed to decompress the buffer.")
            return None
        fail("Compression mode %d is not available in gdrt." % mode)
        return None

    # ---- variants
    def encode_var(self, byte_offset, value, allow_objects=False):
        data = encode_variant(value, allow_objects)
        need = byte_offset + len(data)
        if len(self) < need:
            list.extend(self, [0] * (need - len(self)))
        self[byte_offset:need] = data
        return len(data)

    def decode_var(self, byte_offset, allow_objects=False):
        if byte_offset < 0:
            return fail("Condition \"p_offset < 0\" is true. Returning: Variant()")
        try:
            v, _n = decode_variant(bytes(self), byte_offset, allow_objects)
        except GDError as e:
            fail(str(e))
            return None
        return v

    def decode_var_size(self, byte_offset, allow_objects=False):
        if byte_offset < 0:
            return fail("Condition \"p_offset < 0\" is true. Returning: 0") or 0
        try:
            _v, n = decode_variant(bytes(self), byte_offset, allow_objects)
        except GDError:
            return 0
        return n

    def has_encoded_var(self, byte_offset, allow_objects=False):
        if byte_offset < 0:
            return False
        try:
            decode_variant(bytes(self), byte_offset, allow_objects)
            return True
        except GDError:
            return False


class PackedInt32Array(_Packed):
    VARIANT_TYPE = T_PIA32
    _tname = "PackedInt32Array"
    _co = staticmethod(_co_i32)

    def _pack(self):
        return struct.pack("<%di" % len(self), *self)

    @classmethod
    def _from_flat(cls, vals):
        return cls._new(vals)


class PackedInt64Array(_Packed):
    VARIANT_TYPE = T_PIA64
    _tname = "PackedInt64Array"
    _co = staticmethod(_co_i64)

    def _pack(self):
        return struct.pack("<%dq" % len(self), *self)

    @classmethod
    def _from_flat(cls, vals):
        return cls._new(vals)


class PackedFloat32Array(_Packed):
    VARIANT_TYPE = T_PFA32
    _tname = "PackedFloat32Array"
    _co = staticmethod(_co_f32)

    @classmethod
    def _dflt(cls):
        return 0.0

    def _pack(self):
        return struct.pack("<%df" % len(self), *self)

    @classmethod
    def _from_flat(cls, vals):
        return cls._new(vals)


class PackedFloat64Array(_Packed):
    VARIANT_TYPE = T_PFA64
    _tname = "PackedFloat64Array"
    _co = staticmethod(_co_f64)

    @classmethod
    def _dflt(cls):
        return 0.0

    def _pack(self):
        return struct.pack("<%dd" % len(self), *self)

    @classmethod
    def _from_flat(cls, vals):
        return cls._new(vals)


class PackedStringArray(_Packed):
    VARIANT_TYPE = T_PSA
    _tname = "PackedStringArray"
    _co = staticmethod(_co_str)

    @classmethod
    def _dflt(cls):
        return ""

    def _pack(self):
        # PackedStringArray.to_byte_array: every string as UTF-8 followed by a 0 byte (variant_call.cpp)
        return b"".join(s.encode("utf-8") + b"\0" for s in self)


class _PackedFloats(_Packed):
    """Packed array of value types that are made of float32 components (Vector2/3/4, Color)."""
    _tid = 0
    _itid = 0
    _vname = ""
    _comps = 0

    @classmethod
    def _dflt(cls):
        return _valtype(cls._vname)()

    @classmethod
    def _from_flat(cls, vals):
        n = cls._comps
        V = _valtype(cls._vname)
        return cls._new([V(*vals[i:i + n]) for i in range(0, len(vals), n)])

    def _pack(self):
        out = []
        for v in self:
            out.extend(self._flat(v))
        return struct.pack("<%df" % len(out), *out)

    @staticmethod
    def _flat(v):
        raise NotImplementedError


class PackedVector2Array(_PackedFloats):
    VARIANT_TYPE = T_PV2A
    _tname = "PackedVector2Array"
    _vname = "Vector2"
    _comps = 2
    _co = staticmethod(_co_vec("Vector2", T_VECTOR2, T_VECTOR2I))

    @staticmethod
    def _flat(v):
        return (v.x, v.y)

    def __mul__(self, xform):
        if vtype(xform) != T_TRANSFORM2D:
            raise GDError("Invalid operands 'PackedVector2Array' and '%s' in operator '*'." % _core().type_name_of(xform))
        return PackedVector2Array._new([xform * v for v in self])


class PackedVector3Array(_PackedFloats):
    VARIANT_TYPE = T_PV3A
    _tname = "PackedVector3Array"
    _vname = "Vector3"
    _comps = 3
    _co = staticmethod(_co_vec("Vector3", T_VECTOR3, T_VECTOR3I))

    @staticmethod
    def _flat(v):
        return (v.x, v.y, v.z)

    def __mul__(self, xform):
        if vtype(xform) != T_TRANSFORM3D:
            raise GDError("Invalid operands 'PackedVector3Array' and '%s' in operator '*'." % _core().type_name_of(xform))
        return PackedVector3Array._new([xform * v for v in self])


class PackedVector4Array(_PackedFloats):
    VARIANT_TYPE = T_PV4A
    _tname = "PackedVector4Array"
    _vname = "Vector4"
    _comps = 4
    _co = staticmethod(_co_vec("Vector4", T_VECTOR4, T_VECTOR4I))

    @staticmethod
    def _flat(v):
        return (v.x, v.y, v.z, v.w)


def _co_color(v):
    if vtype(v) == T_COLOR:
        return v
    _bad(v, "Color", "PackedColorArray")


class PackedColorArray(_PackedFloats):
    VARIANT_TYPE = T_PCA
    _tname = "PackedColorArray"
    _vname = "Color"
    _comps = 4
    _co = staticmethod(_co_color)

    @staticmethod
    def _flat(v):
        return (v.r, v.g, v.b, v.a)


PACKED_CLASSES = (PackedByteArray, PackedInt32Array, PackedInt64Array, PackedFloat32Array, PackedFloat64Array,
                  PackedStringArray, PackedVector2Array, PackedVector3Array, PackedColorArray, PackedVector4Array)


def _checked_setitem(self, i, value):
    if isinstance(i, slice):
        return list.__setitem__(self, i, [self._co(x) for x in value])
    list.__setitem__(self, i, self._co(value))


def set_checked(on=True):
    """Make `packed[i] = v` coerce/validate like Godot (slower).  Methods are always checked."""
    for c in PACKED_CLASSES:
        if on:
            c.__setitem__ = _checked_setitem
        elif "__setitem__" in c.__dict__:
            del c.__setitem__
    _Packed._checked = bool(on)


# ----------------------------------------------------------------------------------------------------------------
# Variant binary codec (core/io/marshalls.cpp): used by PackedByteArray.encode_var/decode_var, FileAccess.store_var/get_var
# ----------------------------------------------------------------------------------------------------------------
def encode_variant(value, allow_objects=False):
    from . import misc
    return misc.encode_variant(value, allow_objects)


def decode_variant(buf, offset=0, allow_objects=False):
    from . import misc
    return misc.decode_variant(buf, offset, allow_objects)


__all__ = ["Array", "TypedArray", "ReadOnlyArray", "Dictionary", "TypedDictionary", "ReadOnlyDictionary",
           "PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
           "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array",
           "array_ctor", "dict_ctor", "set_checked", "hash_compare", "string_like_compare", "fail", "vtype",
           "can_convert_strict", "construct", "default_value", "validate", "errors_log"]

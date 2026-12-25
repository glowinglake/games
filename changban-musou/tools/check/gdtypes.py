"""Static type model of the GDScript checker (a Python port of the type logic of Godot 4.8's gdscript_analyzer.cpp).

THIS FILE IS THE CONTRACT BETWEEN gdanalyze.py (expression/statement analysis), gdclass.py (class tables) and the
checker driver. The T class and the function signatures below are fixed; bodies marked TODO are implemented by the
"types" worker. Do not change a signature without telling the others.

A T is an immutable description of the static type of an expression, variable or member:

    kind   "variant"  Variant / unknown / untyped. `hard` False = weak (the default for untyped code: no errors)
           "builtin"  int float bool String StringName NodePath Vector2 ... Array Dictionary Callable Signal Color RID Packed*Array
                      (name = Godot's type name; `args` = element types of a typed Array (1) or Dictionary (2))
           "native"   an engine class (name = "Node3D")
           "script"   a user script class (info = gdclass.ClassInfo; name = display name)
           "enum"     an enum type (info = EnumInfo; behaves as int; name = "MyEnum" or "Node.ProcessMode")
           "void"     return type of a function that returns nothing
           "null"     the type of the literal null
    hard   True when the type is certain (declared, inferred with :=, literal, constructor...). False = weak Variant.
    meta   True when the expression denotes the TYPE itself (Vector2, Node, MyClass, MyEnum, preload("x.gd")) not a value of it.
    const  the constant value when known (NOCONST otherwise): int/float/bool/str/None or Vector2-like python values
           from gdrt (when gdconst can fold it)
"""

NOCONST = object()


class T:
    __slots__ = ("kind", "name", "args", "info", "hard", "meta", "const")

    def __init__(self, kind, name="", args=(), info=None, hard=True, meta=False, const=NOCONST):
        self.kind = kind
        self.name = name
        self.args = tuple(args)
        self.info = info
        self.hard = hard
        self.meta = meta
        self.const = const

    # --- convenience
    def __repr__(self):
        return "T(%s)" % type_name(self)

    def __eq__(self, o):
        # `info` identifies the class/enum of script and enum types; for builtins it only carries a Sig (Callable/Signal) and is ignored
        if not isinstance(o, T) or self.kind != o.kind or self.name != o.name or self.args != o.args or self.meta != o.meta:
            return False
        if self.kind in ("script", "enum"):
            return self.info is o.info or (self.kind == "enum" and self.name == o.name)
        return True

    def __hash__(self):
        return hash((self.kind, self.name, self.args, self.meta))

    def with_(self, **kw):
        d = dict(kind=self.kind, name=self.name, args=self.args, info=self.info, hard=self.hard, meta=self.meta, const=self.const)
        d.update(kw)
        return T(**d)

    def as_meta(self):
        return self.with_(meta=True, const=NOCONST)

    def as_value(self):
        return self.with_(meta=False, const=NOCONST)

    def weak(self):
        return self.with_(hard=False, const=NOCONST)

    def with_const(self, v):
        return self.with_(const=v)

    @property
    def is_variant(self):
        return self.kind == "variant"

    @property
    def is_builtin(self):
        return self.kind == "builtin"

    def is_(self, builtin_name):
        return self.kind == "builtin" and self.name == builtin_name and not self.meta

    @property
    def is_numeric(self):
        return self.kind == "builtin" and self.name in ("int", "float") and not self.meta or (self.kind == "enum" and not self.meta)

    @property
    def is_object(self):
        return self.kind in ("native", "script") and not self.meta

    @property
    def known(self):
        """True when static checks may rely on this type (a hard, non-variant type)."""
        return self.hard and self.kind != "variant"

    @property
    def is_const(self):
        return self.const is not NOCONST


class EnumInfo:
    """An enum declared in a script (gdclass) or in the engine (api). values: name -> int (or None when not yet evaluated)."""
    __slots__ = ("name", "values", "owner", "node", "is_flags")

    def __init__(self, name, values, owner=None, node=None, is_flags=False):
        self.name = name
        self.values = values
        self.owner = owner      # ClassInfo or engine class name or None (global)
        self.node = node
        self.is_flags = is_flags


VARIANT = T("variant", "Variant", hard=True)          # an explicit `: Variant` annotation (hard Variant)
WEAK = T("variant", "Variant", hard=False)            # untyped / unknown
VOID = T("void", "void")
NULL = T("null", "null")
INT = T("builtin", "int")
FLOAT = T("builtin", "float")
BOOL = T("builtin", "bool")
STRING = T("builtin", "String")
STRING_NAME = T("builtin", "StringName")
NODE_PATH = T("builtin", "NodePath")
ARRAY = T("builtin", "Array")
DICTIONARY = T("builtin", "Dictionary")
CALLABLE = T("builtin", "Callable")
SIGNAL = T("builtin", "Signal")

BUILTIN_NAMES = {
    "bool", "int", "float", "String", "Vector2", "Vector2i", "Rect2", "Rect2i", "Vector3", "Vector3i", "Transform2D",
    "Vector4", "Vector4i", "Plane", "Quaternion", "AABB", "Basis", "Transform3D", "Projection", "Color", "StringName",
    "NodePath", "RID", "Callable", "Signal", "Dictionary", "Array", "PackedByteArray", "PackedInt32Array",
    "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array", "PackedStringArray", "PackedVector2Array",
    "PackedVector3Array", "PackedColorArray", "PackedVector4Array",
}


def builtin(name, args=()):
    return T("builtin", name, args)


def native(name):
    return T("native", name)


def script(info, name=None):
    return T("script", name or getattr(info, "display_name", "?"), info=info)


def enum_(info, name=None):
    return T("enum", name or info.name or "enum", info=info)


def array_of(elem):
    return T("builtin", "Array", (elem,))


def dict_of(k, v):
    return T("builtin", "Dictionary", (k, v))


def type_name(t):
    """Godot's display form used in messages: int, Array[int], Dictionary[String, int], Node3D, Foo, Variant, void, null."""
    if t.kind == "variant":
        return "Variant"
    if t.kind == "builtin" and t.args:
        return "%s[%s]" % (t.name, ", ".join(type_name(a) for a in t.args))
    if t.meta:
        return t.name
    return t.name


# --------------------------------------------------------------------------------------------------------------
# Signatures: functions, methods, constructors
class Param:
    __slots__ = ("name", "type", "has_default", "default")

    def __init__(self, name, type, has_default=False, default=None):
        self.name = name
        self.type = type
        self.has_default = has_default
        self.default = default


class Sig:
    """A callable signature. params excludes the vararg part; vararg=True accepts any number of extra Variant args."""
    __slots__ = ("name", "params", "ret", "vararg", "static", "is_const", "owner", "virtual", "is_coroutine", "node")

    def __init__(self, name, params, ret, vararg=False, static=False, is_const=False, owner=None, virtual=False,
                 is_coroutine=False, node=None):
        self.name = name
        self.params = list(params)
        self.ret = ret
        self.vararg = vararg
        self.static = static
        self.is_const = is_const
        self.owner = owner
        self.virtual = virtual
        self.is_coroutine = is_coroutine
        self.node = node

    @property
    def min_args(self):
        n = 0
        for i, p in enumerate(self.params):
            if not p.has_default:
                n = i + 1
        return n

    @property
    def max_args(self):
        return None if self.vararg else len(self.params)

    def __repr__(self):
        return "Sig(%s(%s) -> %s)" % (self.name, ", ".join("%s: %s" % (p.name, type_name(p.type)) for p in self.params),
                                      type_name(self.ret))



# --------------------------------------------------------------------------------------------------------------
# Engine data

import gdapi as _gdapi

API = _gdapi.load()


class _Opaque:
    """A constant whose value is not materialised (for example Vector2.ZERO when gdrt cannot be imported)."""
    __slots__ = ()

    def __repr__(self):
        return "OPAQUE"


OPAQUE = _Opaque()


def _is_const(v):
    return v is not NOCONST


# Variant type names used by Variant::can_convert_strict. "Nil" is null, "Object" any object.
_STRICT_FROM = {
    "bool": ("int", "float"),
    "int": ("bool", "float"),
    "float": ("bool", "int"),
    "String": ("NodePath", "StringName"),
    "Vector2": ("Vector2i",),
    "Vector2i": ("Vector2",),
    "Rect2": ("Rect2i",),
    "Rect2i": ("Rect2",),
    "Transform2D": ("Transform3D",),
    "Vector3": ("Vector3i",),
    "Vector3i": ("Vector3",),
    "Vector4": ("Vector4i",),
    "Vector4i": ("Vector4",),
    "Quaternion": ("Basis",),
    "Basis": ("Quaternion",),
    "Transform3D": ("Transform2D", "Quaternion", "Basis", "Projection"),
    "Projection": ("Transform3D",),
    "Color": ("String", "int"),
    "RID": ("Object",),
    "Object": (),
    "StringName": ("String",),
    "NodePath": ("String",),
    "Array": ("PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
              "PackedStringArray", "PackedColorArray", "PackedVector2Array", "PackedVector3Array", "PackedVector4Array"),
    "PackedByteArray": ("Array",),
    "PackedInt32Array": ("Array",),
    "PackedInt64Array": ("Array",),
    "PackedFloat32Array": ("Array",),
    "PackedFloat64Array": ("Array",),
    "PackedStringArray": ("Array",),
    "PackedVector2Array": ("Array",),
    "PackedVector3Array": ("Array",),
    "PackedColorArray": ("Array",),
    "PackedVector4Array": ("Array",),
}

# Variant::can_convert (used by `as` casts): like the strict table, plus strings
_CONVERT_FROM = dict(_STRICT_FROM)
_CONVERT_FROM["bool"] = ("int", "float", "String")
_CONVERT_FROM["int"] = ("bool", "float", "String")
_CONVERT_FROM["float"] = ("bool", "int", "String")


def _nil_name(n):
    return "Nil" if n in ("null", "void", "Nil", None) else n


def can_convert_strict(from_builtin, to_builtin):
    """Port of Variant::can_convert_strict between Variant type names ("Nil"/"null" = null, "Object" = any object)."""
    f = _nil_name(from_builtin)
    t = _nil_name(to_builtin)
    if f == t:
        return True
    if t == "Nil":
        return True
    if f == "Nil":
        return t == "Object"
    return f in _STRICT_FROM.get(t, ())


def can_convert(from_builtin, to_builtin):
    """Port of Variant::can_convert (non strict: used for `as` casts)."""
    f = _nil_name(from_builtin)
    t = _nil_name(to_builtin)
    if f == t:
        return True
    if t == "Nil":
        return True
    if f == "Nil":
        return t == "Object"
    if t == "String":
        return f not in ("Object", "Nil")
    return f in _CONVERT_FROM.get(t, ())


def _vt(t):
    """Variant type name of a T as Godot's DataType.builtin_type sees it (None for variant)."""
    k = t.kind
    if k == "builtin":
        return t.name
    if k in ("null", "void"):
        return "Nil"
    if k in ("native", "script"):
        return "Object"
    if k == "enum":
        return "Dictionary" if t.meta else "int"
    return None


def elem_type(t, i=0):
    """Element type i of a typed Array (i=0) / Dictionary (0 key, 1 value); None when the container is not typed there."""
    if t.kind == "builtin" and len(t.args) > i:
        a = t.args[i]
        if a.kind != "variant":
            return a
    return None


def has_elem(t, i=0):
    return elem_type(t, i) is not None


def _same_elem(a, b):
    """DataType::operator== for element types: weak types compare equal to everything."""
    if not a.hard or not b.hard:
        return True
    if a.kind != b.kind:
        return False
    if a.kind == "variant":
        return True
    if a.kind == "builtin":
        return a.name == b.name
    if a.kind == "native":
        return a.name == b.name
    if a.kind == "enum":
        return a.name == b.name
    if a.kind == "script":
        return a.info is b.info or a.name == b.name
    return a.kind in ("null", "void")


# --------------------------------------------------------------------------------------------------------------
# Types from the engine API

_TYPE_CACHE = {}
_PTR_RE = ("*", "::", "uint8_t", "int32_t", "int64_t", "const ", "void*")


def _enum_t(enum_full, force=False, owner_hint=None):
    """Enum T for a full enum name. Bitfield enums are plain `int` for property/argument types (BitField[T] is not supported by
    the analyzer) unless `force` (enum names and constants of the enum are still enum typed)."""
    e = API.resolve_enum(enum_full, owner_hint) if enum_full else None
    if e is None:
        return None
    if getattr(e, "bitfield", False) and not force:
        return INT
    info = EnumInfo(e.full_name, dict(e.values), owner=e.owner or None, node=None, is_flags=False)
    return T("enum", e.full_name, info=info)


def from_api_type(typestr, enum=None):
    """T for a type string of the XML (`int`, `Array[Node]`, `Node[]`, `Variant`, `void`, `Node`) plus its optional enum attribute.
    Enum-typed values become kind "enum" (int-like). Unknown names become WEAK. Types are hard (declared by the engine)."""
    key = (typestr, enum)
    r = _TYPE_CACHE.get(key)
    if r is not None:
        return r
    r = _from_api_type(typestr, enum)
    _TYPE_CACHE[key] = r
    return r


def _from_api_type(typestr, enum):
    if not typestr:
        return WEAK
    ts = typestr.strip()
    if ts == "void":
        return VOID
    if ts == "Variant" or ts == "Nil":
        return VARIANT
    for bad in _PTR_RE:
        if bad in ts:
            return WEAK
    base, params = _gdapi.split_type(ts)
    if base == "Array":
        if params:
            e = _from_api_type(params[0], None)
            if e.kind == "variant":
                return ARRAY
            return T("builtin", "Array", (e,))
        return ARRAY
    if base == "Dictionary":
        if params:
            ps = [_from_api_type(p, None) for p in params]
            while len(ps) < 2:
                ps.append(VARIANT)
            if all(p.kind == "variant" for p in ps):
                return DICTIONARY
            return T("builtin", "Dictionary", tuple(ps))
        return DICTIONARY
    if base in BUILTIN_NAMES:
        if enum and base == "int":
            e = _enum_t(enum)
            if e is not None:
                return e
        return T("builtin", base)
    if API.cls(base) is not None and API.cls(base).kind != "builtin":
        return T("native", base)
    if enum:
        e = _enum_t(enum)
        if e is not None:
            return e
    return WEAK


def _arg_type(a):
    return from_api_type(a.type, getattr(a, "enum_full", None))


_SIG_CACHE = {}


def sig_from_method(m, owner=None):
    """Sig of a gdapi.Method (cached)."""
    key = (id(m), owner)
    s = _SIG_CACHE.get(key)
    if s is not None:
        return s
    params = [Param(a.name, _arg_type(a), a.default is not None, a.default) for a in m.args]
    ret = from_api_type(m.ret, m.ret_enum_full)
    s = Sig(m.name, params, ret, vararg=bool(m.vararg), static=bool(m.static), is_const=bool(m.const), owner=owner,
            virtual=bool(m.virtual))
    _SIG_CACHE[key] = s
    return s


def callable_type(sig):
    """T of a Callable that refers to `sig` (a method reference); the Sig is kept in T.info."""
    return T("builtin", "Callable", info=sig)


def signal_type(sig):
    return T("builtin", "Signal", info=sig)


def callable_sig(t):
    return t.info if t.kind == "builtin" and t.name == "Callable" and isinstance(t.info, Sig) else None


def callable_return_type(t):
    """Return type of calling a Callable value: always Variant for Callable.call() (hard Variant), but the referenced method's
    type when known (for direct `callable.call()` refinement)."""
    s = callable_sig(t)
    return s.ret if s is not None else VARIANT


def _const_from_api(c):
    """T of a gdapi.Const (class, builtin or global constant)."""
    if c.enum_full and c.type == "int":
        e = _enum_t(c.enum_full, force=True)
        if e is not None and e.kind == "enum":
            return e.with_const(c.value)
    ty = c.type or "int"
    if ty == "int" and isinstance(c.value, int):
        return INT.with_const(c.value)
    if ty == "float":
        v = c.value
        if isinstance(v, str):
            v = {"inf": float("inf"), "-inf": float("-inf"), "nan": float("nan")}.get(v, v)
        return FLOAT.with_const(v)
    t = from_api_type(ty)
    if isinstance(c.value, str):
        return t.with_const(_materialize(c.value))
    return t.with_const(c.value)


def _materialize(text):
    try:
        from gdrt import core as _core
        return _core.str_to_var(text)
    except Exception:
        return OPAQUE


# --------------------------------------------------------------------------------------------------------------
# Native (engine class) members

_NM_CACHE = {}


def native_member(class_name, name):
    """Look up `name` in an engine class and its ancestors. Returns None or a tuple (kind, obj, owner) with kind in
    "method" (obj: Sig), "property" (obj: T), "signal" (obj: Sig whose params are the signal args), "constant" (obj: T),
    "enum" (obj: T meta enum), "theme_item" (obj: T)."""
    key = (class_name, name)
    if key in _NM_CACHE:
        return _NM_CACHE[key]
    r = _native_member(class_name, name)
    _NM_CACHE[key] = r
    return r


def _native_member(class_name, name):
    if API.cls(class_name) is None:
        return None
    found = API.find_member(class_name, name)
    if found is None:
        return None
    kind, obj, owner = found
    if kind == "method":
        return ("method", sig_from_method(obj, owner), owner)
    if kind == "property":
        return ("property", from_api_type(obj.type, obj.enum_full), owner)
    if kind == "signal":
        params = [Param(a.name, _arg_type(a)) for a in obj.args]
        return ("signal", Sig(name, params, VOID, owner=owner), owner)
    if kind == "constant":
        return ("constant", _const_from_api(obj), owner)
    if kind == "enum":
        e = _enum_t(obj.full_name, force=True)
        if e is None or e.kind != "enum":
            return None
        return ("enum", e.as_meta(), owner)
    if kind == "theme_item":
        return ("theme_item", from_api_type(obj.type), owner)
    return None


def native_property_info(class_name, name):
    """gdapi.Member of a native property (with `readonly`, `setter`, `getter`, `default`), or None."""
    r = API.find_member(class_name, name)
    if r is not None and r[0] == "property":
        return r[1]
    return None


def property_type(base, name):
    """Type of a *property* (not method/signal) `name` of a builtin value type or a native/script instance base, or None."""
    if base.kind == "builtin" and not base.meta:
        c = API.builtins.get(base.name)
        if c is not None and name in c.members:
            m = c.members[name]
            return from_api_type(m.type, m.enum_full)
        return None
    if base.kind in ("native", "script"):
        cn = base.name if base.kind == "native" else base.info.native_base
        r = native_member(cn, name)
        if r is not None and r[0] == "property":
            return r[1]
    return None


def signal_sig(class_name, name):
    r = native_member(class_name, name)
    return r[1] if r is not None and r[0] == "signal" else None


def static_native_method(class_name, name):
    """Sig of a static method of an engine class (or any method of an engine singleton), else None."""
    r = native_member(class_name, name)
    if r is None or r[0] != "method":
        return None
    c = API.cls(class_name)
    if r[1].static or (c is not None and c.kind == "singleton"):
        return r[1]
    return None


def native_virtuals(class_name):
    """dict name -> Sig of the virtual methods (`_ready`, `_process`, `_input` ...) of the class and its ancestors."""
    out = {}
    for name, (m, owner) in API.virtuals(class_name).items():
        s = sig_from_method(m, owner)
        out[name] = s
    return out


def native_is_subclass(child, parent):
    return API.is_subclass(child, parent) if API.cls(child) is not None else False


def native_new_check(class_name):
    """Check `ClassName.new()` for an engine class. Returns None when it is allowed, else the Godot error message."""
    c = API.cls(class_name)
    if c is None:
        return None
    if c.kind == "singleton" or class_name in API.globals.singletons:
        return 'Cannot construct native class "%s" because it is an engine singleton.' % class_name
    if c.instantiable is False:
        return 'Native class "%s" cannot be constructed as it is abstract.' % class_name
    return None


def constructor_for_native(class_name):
    """Sig of `Foo.new()` for an engine class: no parameters, returns T(native)."""
    return Sig("new", [], T("native", class_name), static=True)


def singleton_type(name):
    cn = API.globals.singletons.get(name)
    if cn is None:
        return None
    return T("native", cn)


# --------------------------------------------------------------------------------------------------------------
# Names of types and resources

def class_exists(name):
    """True for an engine class name (not a builtin Variant type)."""
    c = API.cls(name)
    return c is not None and c.kind != "builtin" and name != "Variant"


def is_builtin_name(name):
    return name in BUILTIN_NAMES


def meta_type_of_name(name):
    """Meta T of an identifier that names an engine type: builtin Variant types (`Vector2`, `Array`, `int`), engine classes
    (`Node`, `Input` is a singleton and gives a value instead: see global_constant) or the pseudo type `Variant`. None otherwise."""
    if name in BUILTIN_NAMES:
        return T("builtin", name).as_meta()
    if name == "Variant":
        return VARIANT.as_meta()
    if class_exists(name):
        return T("native", name).as_meta()
    return None


# class of the resource that `preload()` of a file with this extension yields (run-time `get_class()`), hard and constant
_RESOURCE_CLASS_BY_EXT = {
    ".tscn": "PackedScene", ".scn": "PackedScene", ".glb": "PackedScene", ".gltf": "PackedScene", ".fbx": "PackedScene",
    ".png": "CompressedTexture2D", ".jpg": "CompressedTexture2D", ".jpeg": "CompressedTexture2D", ".webp": "CompressedTexture2D",
    ".svg": "CompressedTexture2D", ".bmp": "CompressedTexture2D", ".tga": "CompressedTexture2D", ".exr": "CompressedTexture2D",
    ".hdr": "CompressedTexture2D", ".dds": "CompressedTexture2D",
    ".wav": "AudioStreamWAV", ".ogg": "AudioStreamOggVorbis", ".mp3": "AudioStreamMP3",
    ".gdshader": "Shader", ".gdshaderinc": "ShaderInclude", ".ttf": "FontFile", ".otf": "FontFile", ".woff": "FontFile",
    ".woff2": "FontFile", ".json": "JSON", ".obj": "ArrayMesh", ".mesh": "ArrayMesh", ".material": "Material",
    ".tres": "Resource", ".res": "Resource", ".theme": "Theme", ".ctex": "CompressedTexture2D",
}


def resource_class_for_path(path):
    """Native class name of a resource file by extension (None when unknown: the caller should use `Resource`)."""
    i = path.rfind(".")
    return _RESOURCE_CLASS_BY_EXT.get(path[i:].lower()) if i >= 0 else None


def resource_type_for_path(path):
    """T of `preload(path)` for a non-script resource: hard native type with a constant marker (a loaded resource is a constant)."""
    cn = resource_class_for_path(path) or "Resource"
    return T("native", cn, const=OPAQUE)


# --------------------------------------------------------------------------------------------------------------
# Global scope: constants, enums, singletons, utility functions

_GC_CACHE = {}


def global_constant(name):
    """T (with const value when scalar) of a @GlobalScope constant/enum value (`PI`, `KEY_ESCAPE`, `OK`) or global enum
    (meta T of kind enum for `Key`, `Error`...), or a singleton (`Input` -> native T). None if absent."""
    if name in _GC_CACHE:
        return _GC_CACHE[name]
    r = _global_constant(name)
    _GC_CACHE[name] = r
    return r


def _global_constant(name):
    c = API.globals.constants.get(name)
    if c is not None:
        return _const_from_api(c)
    cn = API.globals.singletons.get(name)
    if cn is not None:
        return T("native", cn)
    e = API.globals.enums.get(name)
    if e is not None:
        et = _enum_t(e.full_name, force=True)
        if et is not None and et.kind == "enum":
            return et.as_meta()
        return INT.as_meta()
    return None


# GDScript-only utility functions (@GDScript): (is_constant)
_GD_UTILITY_CONST = {"convert": True, "type_exists": True, "char": True, "ord": True, "range": False, "load": False,
                     "inst_to_dict": False, "dict_to_inst": False, "Color8": True, "print_debug": False,
                     "print_stack": False, "get_stack": False, "len": True, "is_instance_of": True}
# Variant utility functions of type MATH: folded at compile time when every argument is constant (core/variant/variant_utility.cpp)
_MATH_UTILITY = frozenset(
    "abs absf absi acos acosh angle_difference asin asinh atan atan2 atanh bezier_derivative bezier_interpolate ceil "
    "ceilf ceili clamp clampf clampi cos cosh cubic_interpolate cubic_interpolate_angle cubic_interpolate_angle_in_time "
    "cubic_interpolate_in_time db_to_linear deg_to_rad ease exp floor floorf floori fmod fposmod inverse_lerp "
    "is_equal_approx is_finite is_inf is_nan is_zero_approx lerp lerp_angle lerpf linear_to_db log max maxf maxi min "
    "minf mini move_toward nearest_po2 pingpong posmod pow rad_to_deg remap rotate_toward round roundf roundi sign "
    "signf signi sin sinh smoothstep snapped snappedf snappedi sqrt step_decimals tan tanh wrap wrapf wrapi".split())
# Variant utility functions that are variadic in the engine but need a minimum number of arguments
_VARARG_MIN = {"min": 2, "max": 2, "range": 1}

_UF_CACHE = {}


def utility_function(name):
    """Sig of a global utility function (@GlobalScope functions such as clamp, lerp, print, randf, and @GDScript functions
    such as load, range, len, char, convert, is_instance_of). None if absent. GDScript utilities win over Variant utilities
    (as in the analyzer). Functions that return Variant return the HARD Variant (so `:= lerp(...)` is an inference error)."""
    if name in _UF_CACHE:
        return _UF_CACHE[name]
    m = API.gdscript.functions.get(name)
    owner = "@GDScript"
    if m is None:
        m = API.globals.functions.get(name)
        owner = "@GlobalScope"
    if m is None:
        _UF_CACHE[name] = None
        return None
    s = sig_from_method(m, owner)
    if name in _VARARG_MIN and not s.params:
        s = Sig(name, [Param("arg%d" % (i + 1), VARIANT) for i in range(_VARARG_MIN[name])], s.ret, vararg=True, owner=owner)
    if name == "range":
        s = Sig("range", [Param("n", INT)], ARRAY, vararg=True, owner=owner)
    _UF_CACHE[name] = s
    return s


def utility_function_is_constant(name):
    """True when Godot folds a call at compile time if all arguments are constants."""
    if name in _GD_UTILITY_CONST:
        return _GD_UTILITY_CONST[name]
    return name in _MATH_UTILITY


# --------------------------------------------------------------------------------------------------------------
# Builtin types: members, methods, constructors, constants

_BM_CACHE = {}


def builtin_method(base, name):
    """Sig of a method of a builtin type (`Vector2.length`, `Array.push_back`, `String.begins_with`). `base` is a builtin T
    (value or meta: static methods like `Vector2.from_angle` are looked up on the meta type) or a meta enum (Dictionary methods).
    The static return types are exactly the engine's (Array.pop_back() is Variant, Array.duplicate() is Array) with ONE deliberate
    refinement: `duplicate`, `duplicate_deep`, `slice`, `filter`, `merged` keep the element types of a typed receiver, because
    they do at run time. Returns None if absent."""
    bn = "Dictionary" if base.kind == "enum" else base.name if base.kind == "builtin" else None
    if bn is None:
        return None
    key = (bn, name)
    s = _BM_CACHE.get(key)
    if s is None and key not in _BM_CACHE:
        c = API.builtins.get(bn)
        m = c.methods.get(name) if c is not None else None
        s = sig_from_method(m, bn) if m is not None else None
        _BM_CACHE[key] = s
    if s is not None and base.kind == "builtin" and base.args and bn in ("Array", "Dictionary") and \
            name in ("duplicate", "duplicate_deep", "slice", "filter", "merged"):
        s = Sig(s.name, s.params, base.as_value().with_(hard=True), s.vararg, s.static, s.is_const, s.owner, s.virtual)
    return s


_CTOR_CACHE = {}


def constructor_sigs(t):
    """List of Sig for the constructors of a builtin type (Vector2(x, y) ...). Includes the copy constructor and the
    implicit default constructor (an empty-argument Sig) when the XML lists one."""
    bn = t.name if t.kind == "builtin" else None
    if bn is None:
        return []
    r = _CTOR_CACHE.get(bn)
    if r is None:
        c = API.builtins.get(bn)
        r = []
        if c is not None:
            ret = T("builtin", bn)
            for ct in c.constructors:
                r.append(Sig(bn, [Param(a.name, _arg_type(a)) for a in ct.args], ret, static=True))
        _CTOR_CACHE[bn] = r
    return r


def builtin_constant(base, name):
    """T of a constant/enum value of a builtin *meta* type (`Vector2.ZERO`, `Vector3.AXIS_X`, `Color.RED`, `Vector3.Axis`) or None."""
    c = API.builtins.get(base.name) if base.kind == "builtin" else None
    if c is None:
        return None
    k = c.constants.get(name)
    if k is not None:
        return _const_from_api(k)
    e = c.enums.get(name)
    if e is not None:
        et = _enum_t(e.full_name, force=True)
        return et.as_meta() if et is not None and et.kind == "enum" else None
    return None


def member_type(base, name):
    """Type of base.name:
      - builtin value types: members (`Vector2.x`), methods (as Callable T), Dictionary keys (typed value or weak);
      - builtin meta types: constants and enums (`Vector2.ZERO`, `Vector3.Axis`);
      - enum meta types: the enum values (`MyEnum.A` -> enum value T with const);
      - native/script instances: ONLY the engine part of the class (properties, methods as Callable T, signals as Signal T,
        constants, enums). Script members are the caller's job (ClassInfo.find first);
      - native meta: constants, enums and static methods.
    None = no such member (Godot: `Cannot find member "x" in base "Y".`). Variant base: WEAK."""
    k = base.kind
    if k == "variant":
        return WEAK
    if k == "enum":
        if base.meta:
            v = base.info.values.get(name) if base.info is not None else None
            if name in (base.info.values if base.info is not None else {}):
                t = base.as_value()
                return t.with_const(v) if v is not None else t
            return None
        return None
    if k in ("null", "void"):
        return None
    if k == "builtin":
        bn = base.name
        if base.meta:
            return builtin_constant(base, name)
        if bn == "Dictionary":
            if base.args:
                kt = base.args[0]
                if not (kt.kind == "variant" or (kt.kind == "builtin" and kt.name in ("String", "StringName"))):
                    return None
                vt = base.args[1] if len(base.args) > 1 else VARIANT
                return WEAK if vt.kind == "variant" else vt.with_(hard=base.hard)
            return WEAK
        c = API.builtins.get(bn)
        if c is None:
            return None
        m = c.members.get(name)
        if m is not None:
            return from_api_type(m.type, m.enum_full)
        sig = builtin_method(base, name)
        if sig is not None:
            return callable_type(sig)
        return None
    if k in ("native", "script"):
        cn = base.name if k == "native" else base.info.native_base
        if k == "native" and base.meta:
            r = native_member(cn, name)
            if r is None:
                return None
            if r[0] in ("constant", "enum"):
                return r[1]
            if r[0] == "method" and (r[1].static or API.cls(cn).kind == "singleton"):
                return callable_type(r[1])
            return None
        r = native_member(cn, name)
        if r is None:
            return None
        kind, obj, owner = r
        if kind == "method":
            return callable_type(obj)
        if kind == "signal":
            return signal_type(obj)
        return obj
    return None


# --------------------------------------------------------------------------------------------------------------
# Compatibility

def _src_native_for(source):
    if source.kind == "native":
        return "GDScriptNativeClass" if source.meta else source.name
    if source.kind == "script":
        return "GDScript" if source.meta else (source.info.native_base if source.info is not None else "Object")
    return None


def is_compatible(target, source, implicit=True):
    """Port of GDScriptAnalyzer::is_type_compatible(p_target, p_source, p_allow_implicit_conversion=implicit)
    (check_type_compatibility). Variant targets accept anything; weak/Variant sources are always compatible.
    Typed collections follow the engine rule: both typed -> element types must match, typed target with untyped source is accepted
    (the assignment is then unsafe: see check_assign)."""
    tk = target.kind
    if tk == "variant":
        return True
    sk = source.kind
    if sk == "variant":
        return True
    if tk in ("null", "void"):
        return True  # DataType NIL target: can_convert_strict(x -> NIL) is always true
    if tk == "builtin":
        tvt = target.name
        svt = _vt(source)
        valid = sk in ("builtin", "null", "void") and svt == tvt
        if not valid and implicit:
            valid = can_convert_strict(svt, tvt)
        if not valid and tvt == "int" and sk == "enum" and not source.meta:
            valid = True
        if valid and tvt == "Array" and svt == "Array":
            if has_elem(target, 0) and has_elem(source, 0):
                valid = _same_elem(target.args[0], source.args[0])
        if valid and tvt == "Dictionary" and svt == "Dictionary":
            if has_elem(target, 0) and has_elem(source, 0):
                valid = _same_elem(target.args[0], source.args[0])
            if valid and has_elem(target, 1) and has_elem(source, 1):
                valid = _same_elem(target.args[1], source.args[1])
        return valid
    if tk == "enum":
        if sk == "builtin" and source.name == "int":
            return True
        if sk == "enum":
            return source.name == target.name or (source.info is not None and source.info is target.info)
        return False
    # target is an object type from here on
    if sk == "null":
        return True
    if sk == "native":
        if tk != "native":
            return False
        src_native = _src_native_for(source)
    elif sk == "script":
        src_native = _src_native_for(source)
    else:
        src_native = None
    if tk == "native":
        if src_native is None:
            return False
        if target.meta:
            return native_is_subclass(src_native, "GDScriptNativeClass") or src_native == "GDScriptNativeClass"
        return src_native == target.name or native_is_subclass(src_native, target.name)
    if tk == "script":
        if target.meta:
            return src_native == "GDScript"
        if sk != "script" or source.meta or source.info is None or target.info is None:
            return False
        return source.info.is_subclass_of(target.info)
    return False


def is_compatible_strict_collections(target, source):
    """is_type_compatible_strict_collections: an untyped Array/Dictionary is NOT compatible with a typed one (constant contexts)."""
    if target.kind == "builtin" and source.kind == "builtin":
        if target.name == "Array" and source.name == "Array" and has_elem(target, 0) and not has_elem(source, 0):
            return False
        if target.name == "Dictionary" and source.name == "Dictionary" and \
                (has_elem(target, 0) or has_elem(target, 1)) and not (has_elem(source, 0) or has_elem(source, 1)):
            return False
    return is_compatible(target, source)


def is_narrowing(target, source):
    return target.kind == "builtin" and target.name == "int" and source.kind == "builtin" and source.name == "float"


def _enum_has_value(t, v):
    return t.info is not None and any(x == v for x in t.info.values.values())


def check_assign(target, source, source_const=NOCONST, *, allow_downcast=True, call_arg=False):
    """Port of the assignment / argument / return / initializer compatibility logic of GDScriptAnalyzer
    (resolve_assignable, reduce_assignment, validate_call_arg, resolve_return, update_const_expression_builtin_type).
    Returns (verdict, detail): verdict is one of
        "ok"          assignable without conversion warnings
        "narrowing"   float -> int (warning NARROWING_CONVERSION)
        "int-as-enum" int -> enum without cast (warning INT_AS_ENUM_WITHOUT_CAST; Godot does not emit it for call arguments;
                      detail == "no-match" when the constant int is not a value of the enum: INT_AS_ENUM_WITHOUT_MATCH)
        "downcast"    source is a supertype of the target (accepted, checked at run time; UNSAFE_*)
        "unsafe"      weak/Variant source (accepted, checked at run time)
        "unsafe-array" untyped Array (or Dictionary) assigned to a typed one: accepted by the analyzer but Godot raises
                      "Trying to assign an array of type ..." at run time unless the value is typed
        "mismatch"    error. detail = (source_type_name, target_type_name, kind) with kind "const" when the source is a constant
                      expression (message `Cannot assign|pass|include a value of type "S" as "T".`) else "generic"
                      (`Cannot assign a value of type S to variable ... with specified type T.`)
    `source_const`: the constant value of the source expression when it is a constant (null literal -> None) else NOCONST.
    `allow_downcast=False` for constant declarations. `call_arg=True` applies validate_call_arg's order of checks."""
    tk = target.kind
    if tk == "variant" or not target.hard:
        return "ok", None  # Variant accepts anything; a weak (untyped) variable is never an error
    sk = source.kind
    names = lambda: (type_name(source), type_name(target))
    if _is_const(source_const) and tk in ("builtin", "enum") and sk != "variant" and not target.meta:
        # update_const_expression_builtin_type: strict check first
        if not is_compatible(target, source, True):
            return "mismatch", names() + ("const",)
        if tk == "enum" and sk == "builtin" and source.name == "int":
            if isinstance(source_const, int) and not isinstance(source_const, bool) and not _enum_has_value(target, source_const) \
                    and target.info is not None and target.info.values:
                return "int-as-enum", "no-match"
            return "int-as-enum", None
        if is_narrowing(target, source):
            return "narrowing", None
        if tk == "builtin" and target.name in ("Array", "Dictionary") and sk == "builtin":
            return _collection_verdict(target, source)
        return "ok", None
    if sk == "variant" or not source.hard:
        return "unsafe", None
    if call_arg:
        if target.hard and not is_compatible(target, source, True):
            if not is_compatible(source, target):
                return "mismatch", names() + ("generic",)
            return "downcast", None
    else:
        if not is_compatible(target, source, True):
            if allow_downcast and is_compatible(source, target):
                return "downcast", None
            return "mismatch", names() + ("generic",)
    if tk == "enum" and sk == "builtin" and source.name == "int":
        return "int-as-enum", None
    if tk == "builtin" and sk == "builtin" and target.name in ("Array", "Dictionary") and source.name == target.name:
        v = _collection_verdict(target, source)
        if v[0] != "ok":
            return v
    if is_narrowing(target, source):
        return "narrowing", None
    return "ok", None


def _collection_verdict(target, source):
    if target.name == "Array" and has_elem(target, 0) and not has_elem(source, 0):
        return "unsafe-array", None
    if target.name == "Dictionary" and ((has_elem(target, 0) and not has_elem(source, 0)) or
                                         (has_elem(target, 1) and not has_elem(source, 1))):
        return "unsafe-array", None
    return "ok", None


def check_cast(operand, cast_type):
    """Port of reduce_cast validity. Returns "ok", "unsafe" (weak/variant operand or int -> enum) or "invalid"
    (error `Invalid cast. Cannot convert from "X" to "Y".`)."""
    if cast_type.kind == "variant":
        return "ok"
    if operand.kind == "variant" or not operand.hard:
        return "unsafe"

    def is_b(t):  # DataType kind BUILTIN (null and void are builtin NIL)
        return t.kind in ("builtin", "null", "void")

    ovt, cvt = _vt(operand), _vt(cast_type)
    if ovt == "int" and cast_type.kind == "enum":
        return "unsafe"
    if operand.kind == "enum" and cvt == "int":
        return "ok"
    if is_b(operand) and is_b(cast_type):
        return "ok" if can_convert(ovt, cvt) else "invalid"
    if not is_b(operand) and not is_b(cast_type):
        return "ok" if (is_compatible(cast_type, operand) or is_compatible(operand, cast_type)) else "invalid"
    return "invalid"


def infer_decl(init, infer=False, is_const=False):
    """Type of a variable/constant/parameter declared from an initializer, and the inference problem (port of resolve_assignable).
    `infer` = declared with `:=`. Returns (T, problem), problem in:
        None        fine
        "unset"     `:=` from a value without a set type (a weak/untyped value): error
                    `Cannot infer the type of "x" variable because the value doesn't have a set type.`
        "null"      `:=` from null: error `... because the value is "null".`
        "variant"   `:=` from a hard Variant (`lerp()`, `Array.pop_back()`, `Object.get()` ...): INFERENCE_ON_VARIANT, an ERROR by default
    The returned type is hard for `:=` and constants (ANNOTATED_INFERRED) and weak for `var x = value`; a null value gives a Variant
    for variables (not for constants)."""
    problem = None
    if infer:
        if init.kind == "variant" and not init.hard or not init.hard:
            problem = "unset"
        elif init.kind == "null" and not is_const:
            problem = "null"
        elif init.kind == "variant" and init.hard:
            problem = "variant"
    t = init
    if t.kind in ("null", "void") and t.hard and not is_const:
        t = VARIANT if (infer or is_const) else WEAK
    hard = bool(infer or is_const)
    if t.kind == "variant":
        t = VARIANT if hard else WEAK
    else:
        t = t.with_(hard=hard, const=init.const if is_const else NOCONST)
    return t, problem


def check_type_test(operand, test_type):
    """`x is T`: returns "ok" or "impossible" (error `Expression is of type "X" so it can't be of type "Y".`; only for hard operands)."""
    if operand.kind == "variant" or not operand.hard:
        return "ok"
    if not is_compatible(test_type, operand) and not is_compatible(operand, test_type):
        return "impossible"
    return "ok"


def ternary_type(true_t, false_t):
    """Result type of `a if c else b` and whether the branches are incompatible (warning INCOMPATIBLE_TERNARY)."""
    hard = true_t.hard and false_t.hard
    if true_t.kind == "variant" or false_t.kind == "variant":
        return WEAK, False
    result = true_t
    incompatible = False
    if not is_compatible(true_t, false_t):
        result = false_t
        if not is_compatible(false_t, true_t):
            result = WEAK
            incompatible = True
    if result.kind == "variant":
        return WEAK, incompatible
    return result.with_(hard=hard, const=NOCONST), incompatible


# --------------------------------------------------------------------------------------------------------------
# Declaration-level helpers (override checks, member name conflicts)

def native_member_conflict(class_name, name):
    """has_member_name_conflict_in_native_type: a script member may not reuse a signal, property or integer constant name of its
    native base class, nor `script`. (Error `Member "x" redefined (original in native class 'Node')`.)"""
    if name == "script":
        return True
    r = native_member(class_name, name)
    return r is not None and r[0] in ("signal", "property", "constant")


def native_method_override_owner(class_name, name):
    """Class that owns the real (non-virtual) engine method `name` that a script function of this name overrides, else None.
    Godot reports NATIVE_METHOD_OVERRIDE (default level ERROR) for it; virtual methods (`_ready`...) are not affected."""
    r = native_member(class_name, name)
    if r is not None and r[0] == "method" and not r[1].virtual:
        return r[2]
    return None


def _par_name(t):
    n = type_name(t)
    return "Variant" if n == "null" else n


def signature_text(sig):
    """The `Parent signature is "..."` text of the override error: `_process(float) -> void`, `foo(int, String = <default>, ...) -> int`."""
    out = sig.name + "("
    n = len(sig.params)
    defaults = sum(1 for p in sig.params if p.has_default)
    parts = []
    for j, p in enumerate(sig.params):
        txt = _par_name(p.type)
        if j >= n - defaults:
            txt += " = <default>"
        parts.append(txt)
    out += ", ".join(parts)
    if sig.vararg:
        out += (", " if sig.params else "") + "..."
    out += ") -> "
    ret = sig.ret
    rs = "Variant" if (ret.kind == "variant" and not ret.hard) else type_name(ret)
    out += "void" if rs in ("null", "void") else rs
    return out


def override_check(parent, cur_params, cur_ret, cur_default_count=0, cur_static=False, cur_vararg=False):
    """Port of the override check of resolve_function_signature (editor builds). `parent` is the Sig of the parent method (engine
    virtual or script function); `cur_params`: list of T for the overriding function's parameters (untyped -> WEAK); `cur_ret`: T of
    the declared return type or None when it is not declared (then the parent's is inherited). Returns (ok, parent_signature_text)."""
    valid = bool(cur_static) == bool(parent.static)
    if cur_ret is not None:
        pr = parent.ret
        if cur_ret.kind == "variant":
            valid = valid and pr.kind == "variant"
        elif cur_ret.kind in ("void", "null"):
            if pr.hard and pr.kind not in ("void", "null"):
                valid = False
        else:
            valid = valid and is_compatible(pr, cur_ret)
    pmin = len(parent.params) - sum(1 for p in parent.params if p.has_default)
    pmax = float("inf") if parent.vararg else len(parent.params)
    cmin = len(cur_params) - cur_default_count
    cmax = float("inf") if cur_vararg else len(cur_params)
    valid = valid and cmin <= pmin and pmax <= cmax
    if valid:
        for i, pp in enumerate(parent.params):
            if i >= len(cur_params):
                break
            cp = cur_params[i]
            if pp.type.kind == "variant" and pp.type.hard:
                valid = valid and cp.kind == "variant"
            else:
                valid = valid and is_compatible(cp, pp.type)
    return valid, signature_text(parent)


# --------------------------------------------------------------------------------------------------------------
# Literals

def type_from_value(v):
    """T of a constant Python value (int, float, bool, str, None), hard, with const set."""
    if v is None:
        return NULL.with_const(None)
    if isinstance(v, bool):
        return BOOL.with_const(v)
    if isinstance(v, int):
        return INT.with_const(v)
    if isinstance(v, float):
        return FLOAT.with_const(v)
    if isinstance(v, str):
        return STRING.with_const(v)
    return WEAK


def array_literal_type(target_hint, elem_types, elem_consts=None):
    """Type of an array literal `[a, b]` used where `target_hint` (T or None) is expected (update_array_literal_element_type).
    Returns (T, errors): errors is a list of (element_index, message); on an error Godot keeps the array untyped."""
    base = ARRAY
    if target_hint is None or target_hint.kind != "builtin" or target_hint.name != "Array" or not has_elem(target_hint, 0):
        return base, []
    expected = elem_type(target_hint, 0)
    if expected.args:
        expected = expected.with_(args=())
    errors = []
    for i, et in enumerate(elem_types):
        c = elem_consts[i] if elem_consts else NOCONST
        if _is_const(c) and expected.kind in ("builtin", "enum") and et.kind != "variant":
            if not is_compatible(expected, et, True):
                errors.append((i, 'Cannot include a value of type "%s" as "%s".' % (type_name(et), type_name(expected))))
                return base, errors
        if et.kind == "variant" or not et.hard:
            continue
        if not is_compatible(expected, et, True):
            if is_compatible(et, expected):
                continue
            errors.append((i, 'Cannot have an element of type "%s" in an array of type "Array[%s]".' % (type_name(et), type_name(expected))))
            return base, errors
    return array_of(expected), errors


def dict_literal_type(target_hint, key_types, value_types, key_consts=None, value_consts=None):
    """Type of a dictionary literal used where `target_hint` is expected. Returns (T, errors) like array_literal_type."""
    base = DICTIONARY
    if target_hint is None or target_hint.kind != "builtin" or target_hint.name != "Dictionary" or \
            not (has_elem(target_hint, 0) or has_elem(target_hint, 1)):
        return base, []
    ek = target_hint.args[0] if len(target_hint.args) > 0 else VARIANT
    ev = target_hint.args[1] if len(target_hint.args) > 1 else VARIANT
    ek = ek.with_(args=()) if ek.args else ek
    ev = ev.with_(args=()) if ev.args else ev
    errors = []
    for i in range(len(key_types)):
        for kind, ty, exp, consts in (("key", key_types[i], ek, key_consts), ("value", value_types[i], ev, value_consts)):
            c = consts[i] if consts else NOCONST
            if exp.kind == "variant":
                continue
            if _is_const(c) and exp.kind in ("builtin", "enum") and ty.kind != "variant":
                if not is_compatible(exp, ty, True):
                    errors.append((i, 'Cannot include a value of type "%s" as "%s".' % (type_name(ty), type_name(exp))))
                    return base, errors
            if ty.kind == "variant" or not ty.hard:
                continue
            if not is_compatible(exp, ty, True):
                if is_compatible(ty, exp):
                    continue
                errors.append((i, 'Cannot have a %s of type "%s" in a dictionary of type "Dictionary[%s, %s]".' % (
                    kind, type_name(ty), type_name(ek), type_name(ev))))
                return base, errors
    return T("builtin", "Dictionary", (ek, ev)), errors


# --------------------------------------------------------------------------------------------------------------
# Operators (from the Variant operator registrations: core/variant/variant_op.cpp, return types from the class reference)

_OPS = None  # (op, left, right) -> ret type name


def _build_ops():
    xml = {}
    for b in API.builtins.values():
        for o in b.operators:
            xml[(o.name, o.left, o.right if o.right is not None else "Nil")] = o.ret
    ops = {}
    boolean = ("==", "!=", "<", "<=", ">", ">=", "and", "or", "xor", "not", "in")
    for op, lefts in _REGISTERED_OPS.items():
        for left, rights in lefts.items():
            for right in rights.split():
                ret = xml.get((op, left, right))
                if ret is None:
                    if op in boolean:
                        ret = "bool"
                    elif left in ("String", "StringName") and op in ("+", "%"):
                        ret = "String"
                    else:
                        ret = "Variant"
                ops[(op, left, right)] = ret
    return ops


def _ops():
    global _OPS
    if _OPS is None:
        _OPS = _build_ops()
    return _OPS


def _ret_t(ret, hard):
    if ret == "Variant":
        return WEAK
    if ret == "Nil":
        return NULL
    if ret in BUILTIN_NAMES:
        return T("builtin", ret, hard=hard)
    return WEAK


_BOOL_H = T("builtin", "bool")


def _operation_type(op, a, b):
    """Port of get_operation_type. Returns (type, valid)."""
    if op in ("and", "or"):
        return _BOOL_H, True
    avt = _vt(a)
    bvt = _vt(b)
    hard = a.hard and b.hard
    if op == "+" and avt == "Array" and bvt == "Array":
        if has_elem(a, 0) and has_elem(b, 0) and _same_elem(a.args[0], b.args[0]):
            return a.with_(hard=hard, const=NOCONST, meta=False), True
    ret = _ops().get((op, avt, bvt))
    if ret is not None:
        return _ret_t(ret, hard), True
    return WEAK, not hard


def binary_op(op, a, b):
    """Result type of `a op b` for op in + - * / % ** << >> & | ^ == != < <= > >= and or in (port of reduce_binary_op without
    constant folding). Returns None when the operands are invalid (error `Invalid operands "A" and "B" for "op" operator.`).
    A weak/Variant operand never makes it invalid: the result is WEAK. `and`/`or` -> bool; `== null` -> bool;
    String % anything -> String."""
    if op in ("and", "or"):
        return _BOOL_H
    if op in ("==", "!=") and (a.kind == "null" or b.kind == "null"):
        return _BOOL_H
    if op == "%" and a.kind == "builtin" and a.name == "String" and not a.meta:
        return T("builtin", "String", hard=a.hard)
    if a.kind == "variant" or b.kind == "variant":
        return WEAK
    t, valid = _operation_type(op, a, b)
    return t if valid else None


_UNARY = {"-": "unary-", "+": "unary+", "~": "~", "not": "not", "!": "not"}


def unary_op(op, a):
    """op in - + ~ not. None = invalid (error `Invalid operand of type "X" for unary operator "op".`)."""
    if a.kind == "variant":
        return WEAK
    o = _UNARY.get(op, op)
    ret = _ops().get((o, _vt(a), "Nil"))
    if ret is not None:
        return _ret_t(ret, a.hard)
    return WEAK if not a.hard else None


def operator_names():
    return sorted({k[0] for k in _ops()})


# --------------------------------------------------------------------------------------------------------------
# Indexing and iteration

_INDEX_INT = ("PackedByteArray", "PackedInt32Array", "PackedInt64Array", "Vector2i", "Vector3i", "Vector4i")
_INDEX_FLOAT = ("PackedFloat32Array", "PackedFloat64Array", "Vector2", "Vector3", "Vector4", "Quaternion")
_INDEX_STRING = ("PackedStringArray", "String")
_INDEX_V2 = ("PackedVector2Array", "Transform2D", "Rect2")
_INDEX_V3 = ("PackedVector3Array", "AABB", "Basis")
_NO_INDEX = ("RID", "bool", "Callable", "float", "int", "NodePath", "Signal", "StringName")
_IDX_NUM = ("PackedByteArray", "PackedFloat32Array", "PackedFloat64Array", "PackedInt32Array", "PackedInt64Array",
            "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array",
            "Array", "String")
_IDX_STR_ONLY = ("Rect2", "Rect2i", "Plane", "Quaternion", "AABB")
_IDX_STR_OR_NUM = ("Basis", "Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Vector4i", "Transform2D",
                   "Transform3D", "Projection")


def index_type(base, index):
    """Type of base[index] (port of the non-constant branch of reduce_subscript). Returns (type, error) where error is None or a
    Godot message (`Invalid index type "X" for a base of type "Y".`, `Cannot use subscript operator on a base of type "X".`,
    `Only "String" or "StringName" can be used as index for type "X", but received "Y".`). A weak/Variant base gives (WEAK, None)."""
    if base.kind == "variant":
        return WEAK, None
    if base.kind in ("null", "void"):
        return WEAK, 'Cannot use subscript operator on a base of type "null".'
    hard = base.hard
    err = None
    ivt = _vt(index)
    if base.kind == "builtin" and not base.meta and index.kind != "variant":
        bn = base.name
        error = False
        if index.kind in ("builtin", "null"):
            if bn in _IDX_NUM:
                error = ivt not in ("int", "float")
            elif bn in _IDX_STR_ONLY:
                error = ivt not in ("String", "StringName")
            elif bn in _IDX_STR_OR_NUM:
                error = ivt not in ("int", "float", "String", "StringName")
            elif bn == "Color":
                error = ivt not in ("int", "String", "StringName")
            elif bn == "Dictionary":
                kt = elem_type(base, 0)
                if kt is not None and kt.hard:
                    kvt = _vt(kt)
                    if ivt == "Nil":
                        error = kvt != "Object"
                    elif ivt in ("String", "StringName"):
                        error = kvt not in ("String", "StringName")
                    elif ivt == "int":
                        error = kvt not in ("int", "float")
                    else:
                        error = kvt != ivt
        elif bn == "Dictionary":
            kt = elem_type(base, 0)
            if kt is not None and kt.hard and index.kind in ("native", "script"):
                kvt = _vt(kt)
                if kvt == "Object":
                    error = not _can_reference(kt, index)
                else:
                    error = kvt != "Nil"
            elif kt is not None and kt.hard and index.kind == "enum":
                kvt = _vt(kt)
                error = kvt not in ("int", "float")
        # (Godot reports no error for other non-builtin index kinds on non-dictionary bases)
        if error:
            err = 'Invalid index type "%s" for a base of type "%s".' % (type_name(index), type_name(base))
    elif base.kind != "builtin" and index.kind != "variant":
        if ivt not in ("String", "StringName"):
            err = 'Only "String" or "StringName" can be used as index for type "%s", but received "%s".' % (type_name(base), type_name(index))
    # resulting type
    if base.kind != "builtin" or base.meta:
        return WEAK, err
    bn = base.name
    if bn in _NO_INDEX:
        return WEAK, 'Cannot use subscript operator on a base of type "%s".' % type_name(base)
    if bn in _INDEX_INT:
        return INT.with_(hard=hard), err
    if bn in _INDEX_FLOAT:
        return FLOAT.with_(hard=hard), err
    if bn in _INDEX_STRING:
        return STRING.with_(hard=hard), err
    if bn in _INDEX_V2:
        return T("builtin", "Vector2", hard=hard), err
    if bn == "Rect2i":
        return T("builtin", "Vector2i", hard=hard), err
    if bn in _INDEX_V3:
        return T("builtin", "Vector3", hard=hard), err
    if bn == "PackedColorArray":
        return T("builtin", "Color", hard=hard), err
    if bn == "PackedVector4Array":
        return T("builtin", "Vector4", hard=hard), err
    if bn in ("Transform3D", "Projection", "Plane", "Color"):
        return WEAK, err
    if bn == "Array":
        e = elem_type(base, 0)
        return (e.with_(hard=hard, const=NOCONST) if e is not None else WEAK), err
    if bn == "Dictionary":
        e = elem_type(base, 1)
        return (e.with_(hard=hard, const=NOCONST) if e is not None else WEAK), err
    return WEAK, err


def _can_reference(key_t, index_t):
    """DataType::can_reference for object key types."""
    if index_t.meta:
        return False
    if key_t.kind == "native" and index_t.kind == "native":
        return key_t.name == index_t.name or native_is_subclass(index_t.name, key_t.name)
    if key_t.kind == "native" and index_t.kind == "script":
        return native_is_subclass(index_t.info.native_base, key_t.name) or index_t.info.native_base == key_t.name
    if key_t.kind == "script" and index_t.kind == "script":
        return index_t.info.is_subclass_of(key_t.info)
    return key_t.kind != "script"


_PACKED_ELEM = {
    "PackedByteArray": "int", "PackedInt32Array": "int", "PackedInt64Array": "int", "PackedFloat32Array": "float",
    "PackedFloat64Array": "float", "PackedStringArray": "String", "PackedVector2Array": "Vector2",
    "PackedVector3Array": "Vector3", "PackedColorArray": "Color", "PackedVector4Array": "Vector4",
}


def packed_element_type(t):
    n = _PACKED_ELEM.get(t.name) if t.kind == "builtin" else None
    return T("builtin", n) if n else None


def iterate_type(t):
    """Type of the loop variable of `for x in <t>` (port of resolve_for); None if t cannot be iterated (error
    `Unable to iterate on value of type "X".`). int -> int; float -> float; String -> String; Vector2i/3i -> int; Vector2/3 -> float;
    Array[T] -> T; Dictionary[K, V] -> K; Packed*Array -> element; untyped Array/Dictionary -> WEAK; Object -> WEAK (script
    `_iter_get` return types are the caller's business); Variant/weak -> WEAK. NOTE: `for i in range(...)` is special-cased by
    the analyzer (loop variable is int); use INT when the iterable is a call of `range`."""
    if t.kind == "variant":
        return WEAK
    hard = t.hard
    if t.kind == "builtin" and not t.meta:
        e = elem_type(t, 0)
        if e is not None and t.name in ("Array", "Dictionary"):
            return e.with_(hard=hard, const=NOCONST)
        pe = packed_element_type(t)
        if pe is not None:
            return pe.with_(hard=hard)
        if t.name in ("int", "float", "String"):
            return T("builtin", t.name, hard=hard)
        if t.name in ("Vector2i", "Vector3i"):
            return INT.with_(hard=hard)
        if t.name in ("Vector2", "Vector3"):
            return FLOAT.with_(hard=hard)
        if t.name in ("Array", "Dictionary"):
            return WEAK
    if t.kind in ("native", "script") and not t.meta:
        return WEAK
    if not hard:
        return WEAK
    if t.kind == "enum" and not t.meta:
        return None
    if t.kind == "enum" and t.meta:
        return WEAK
    return None


def is_iterable(t):
    return iterate_type(t) is not None


# --------------------------------------------------------------------------------------------------------------
# GENERATED from tools/check/data/src_ref/core__variant__variant_op.cpp (Variant::_register_variant_operators): every
# (operator, left type, right type) combination the engine registers; unary operators use right == "Nil".
# Regenerate with `python3 tools/check/gdtypes.py --regen-ops` (prints the literal).
_REGISTERED_OPS = {
    '!=': {
        'AABB': 'AABB Nil',
        'Array': 'Array Nil',
        'Basis': 'Basis Nil',
        'Callable': 'Callable Nil',
        'Color': 'Color Nil',
        'Dictionary': 'Dictionary Nil',
        'Nil': 'AABB Array Basis Callable Color Dictionary Nil NodePath Object PackedByteArray PackedColorArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array PackedStringArray PackedVector2Array PackedVector3Array PackedVector4Array Plane Projection Quaternion RID Rect2 Rect2i Signal String StringName Transform2D Transform3D Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i bool float int',
        'NodePath': 'Nil NodePath',
        'Object': 'Nil Object',
        'PackedByteArray': 'Nil PackedByteArray',
        'PackedColorArray': 'Nil PackedColorArray',
        'PackedFloat32Array': 'Nil PackedFloat32Array',
        'PackedFloat64Array': 'Nil PackedFloat64Array',
        'PackedInt32Array': 'Nil PackedInt32Array',
        'PackedInt64Array': 'Nil PackedInt64Array',
        'PackedStringArray': 'Nil PackedStringArray',
        'PackedVector2Array': 'Nil PackedVector2Array',
        'PackedVector3Array': 'Nil PackedVector3Array',
        'PackedVector4Array': 'Nil PackedVector4Array',
        'Plane': 'Nil Plane',
        'Projection': 'Nil Projection',
        'Quaternion': 'Nil Quaternion',
        'RID': 'Nil RID',
        'Rect2': 'Nil Rect2',
        'Rect2i': 'Nil Rect2i',
        'Signal': 'Nil Signal',
        'String': 'Nil String StringName',
        'StringName': 'Nil String StringName',
        'Transform2D': 'Nil Transform2D',
        'Transform3D': 'Nil Transform3D',
        'Vector2': 'Nil Vector2',
        'Vector2i': 'Nil Vector2i',
        'Vector3': 'Nil Vector3',
        'Vector3i': 'Nil Vector3i',
        'Vector4': 'Nil Vector4',
        'Vector4i': 'Nil Vector4i',
        'bool': 'Nil bool',
        'float': 'Nil float int',
        'int': 'Nil float int',
    },
    '%': {
        'String': 'AABB Array Basis Callable Color Dictionary Nil NodePath Object PackedByteArray PackedColorArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array PackedStringArray PackedVector2Array PackedVector3Array PackedVector4Array Plane Projection Quaternion RID Rect2 Rect2i Signal String StringName Transform2D Transform3D Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i bool float int',
        'StringName': 'AABB Array Basis Callable Color Dictionary Nil NodePath Object PackedByteArray PackedColorArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array PackedStringArray PackedVector2Array PackedVector3Array PackedVector4Array Plane Projection Quaternion RID Rect2 Rect2i Signal String StringName Transform2D Transform3D Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i bool float int',
        'Vector2i': 'Vector2i int',
        'Vector3i': 'Vector3i int',
        'Vector4i': 'Vector4i int',
        'int': 'int',
    },
    '&': {
        'int': 'int',
    },
    '*': {
        'AABB': 'Transform3D',
        'Basis': 'Basis Vector3 float int',
        'Color': 'Color float int',
        'PackedVector2Array': 'Transform2D',
        'PackedVector3Array': 'Transform3D',
        'Plane': 'Transform3D',
        'Projection': 'Projection Vector4',
        'Quaternion': 'Quaternion Vector3 float int',
        'Rect2': 'Transform2D',
        'Transform2D': 'PackedVector2Array Rect2 Transform2D Vector2 float int',
        'Transform3D': 'AABB PackedVector3Array Plane Transform3D Vector3 float int',
        'Vector2': 'Transform2D Vector2 float int',
        'Vector2i': 'Vector2i float int',
        'Vector3': 'Basis Quaternion Transform3D Vector3 float int',
        'Vector3i': 'Vector3i float int',
        'Vector4': 'Projection Vector4 float int',
        'Vector4i': 'Vector4i float int',
        'float': 'Color Quaternion Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i float int',
        'int': 'Color Quaternion Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i float int',
    },
    '**': {
        'float': 'float int',
        'int': 'float int',
    },
    '+': {
        'Array': 'Array',
        'Color': 'Color',
        'PackedByteArray': 'PackedByteArray',
        'PackedColorArray': 'PackedColorArray',
        'PackedFloat32Array': 'PackedFloat32Array',
        'PackedFloat64Array': 'PackedFloat64Array',
        'PackedInt32Array': 'PackedInt32Array',
        'PackedInt64Array': 'PackedInt64Array',
        'PackedStringArray': 'PackedStringArray',
        'PackedVector2Array': 'PackedVector2Array',
        'PackedVector3Array': 'PackedVector3Array',
        'PackedVector4Array': 'PackedVector4Array',
        'Quaternion': 'Quaternion',
        'String': 'String StringName',
        'StringName': 'String StringName',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'float': 'float int',
        'int': 'float int',
    },
    '-': {
        'Color': 'Color',
        'Quaternion': 'Quaternion',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'float': 'float int',
        'int': 'float int',
    },
    '/': {
        'Basis': 'float int',
        'Color': 'Color float int',
        'Quaternion': 'float int',
        'Transform2D': 'float int',
        'Transform3D': 'float int',
        'Vector2': 'Vector2 float int',
        'Vector2i': 'Vector2i float int',
        'Vector3': 'Vector3 float int',
        'Vector3i': 'Vector3i float int',
        'Vector4': 'Vector4 float int',
        'Vector4i': 'Vector4i float int',
        'float': 'float int',
        'int': 'float int',
    },
    '<': {
        'Array': 'Array',
        'RID': 'RID',
        'String': 'String',
        'StringName': 'StringName',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'bool': 'bool',
        'float': 'float int',
        'int': 'float int',
    },
    '<<': {
        'int': 'int',
    },
    '<=': {
        'Array': 'Array',
        'RID': 'RID',
        'String': 'String',
        'StringName': 'StringName',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'bool': 'bool',
        'float': 'float int',
        'int': 'float int',
    },
    '==': {
        'AABB': 'AABB Nil',
        'Array': 'Array Nil',
        'Basis': 'Basis Nil',
        'Callable': 'Callable Nil',
        'Color': 'Color Nil',
        'Dictionary': 'Dictionary Nil',
        'Nil': 'AABB Array Basis Callable Color Dictionary Nil NodePath Object PackedByteArray PackedColorArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array PackedStringArray PackedVector2Array PackedVector3Array PackedVector4Array Plane Projection Quaternion RID Rect2 Rect2i Signal String StringName Transform2D Transform3D Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i bool float int',
        'NodePath': 'Nil NodePath',
        'Object': 'Nil Object',
        'PackedByteArray': 'Nil PackedByteArray',
        'PackedColorArray': 'Nil PackedColorArray',
        'PackedFloat32Array': 'Nil PackedFloat32Array',
        'PackedFloat64Array': 'Nil PackedFloat64Array',
        'PackedInt32Array': 'Nil PackedInt32Array',
        'PackedInt64Array': 'Nil PackedInt64Array',
        'PackedStringArray': 'Nil PackedStringArray',
        'PackedVector2Array': 'Nil PackedVector2Array',
        'PackedVector3Array': 'Nil PackedVector3Array',
        'PackedVector4Array': 'Nil PackedVector4Array',
        'Plane': 'Nil Plane',
        'Projection': 'Nil Projection',
        'Quaternion': 'Nil Quaternion',
        'RID': 'Nil RID',
        'Rect2': 'Nil Rect2',
        'Rect2i': 'Nil Rect2i',
        'Signal': 'Nil Signal',
        'String': 'Nil String StringName',
        'StringName': 'Nil String StringName',
        'Transform2D': 'Nil Transform2D',
        'Transform3D': 'Nil Transform3D',
        'Vector2': 'Nil Vector2',
        'Vector2i': 'Nil Vector2i',
        'Vector3': 'Nil Vector3',
        'Vector3i': 'Nil Vector3i',
        'Vector4': 'Nil Vector4',
        'Vector4i': 'Nil Vector4i',
        'bool': 'Nil bool',
        'float': 'Nil float int',
        'int': 'Nil float int',
    },
    '>': {
        'Array': 'Array',
        'RID': 'RID',
        'String': 'String',
        'StringName': 'StringName',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'bool': 'bool',
        'float': 'float int',
        'int': 'float int',
    },
    '>=': {
        'Array': 'Array',
        'RID': 'RID',
        'String': 'String',
        'StringName': 'StringName',
        'Vector2': 'Vector2',
        'Vector2i': 'Vector2i',
        'Vector3': 'Vector3',
        'Vector3i': 'Vector3i',
        'Vector4': 'Vector4',
        'Vector4i': 'Vector4i',
        'bool': 'bool',
        'float': 'float int',
        'int': 'float int',
    },
    '>>': {
        'int': 'int',
    },
    '^': {
        'int': 'int',
    },
    'and': {
        'Nil': 'Object bool float int',
        'Object': 'Nil Object bool float int',
        'bool': 'Nil Object bool float int',
        'float': 'Nil Object bool float int',
        'int': 'Nil Object bool float int',
    },
    'in': {
        'AABB': 'Array Dictionary',
        'Array': 'Array Dictionary',
        'Basis': 'Array Dictionary',
        'Callable': 'Array Dictionary',
        'Color': 'Array Dictionary PackedColorArray',
        'Dictionary': 'Array Dictionary',
        'Nil': 'Array Dictionary',
        'NodePath': 'Array Dictionary',
        'Object': 'Array Dictionary',
        'PackedByteArray': 'Array Dictionary',
        'PackedColorArray': 'Array Dictionary',
        'PackedFloat32Array': 'Array Dictionary',
        'PackedFloat64Array': 'Array Dictionary',
        'PackedInt32Array': 'Array Dictionary',
        'PackedInt64Array': 'Array Dictionary',
        'PackedStringArray': 'Array Dictionary',
        'PackedVector2Array': 'Array Dictionary',
        'PackedVector3Array': 'Array Dictionary',
        'PackedVector4Array': 'Array Dictionary',
        'Plane': 'Array Dictionary',
        'Projection': 'Array Dictionary',
        'Quaternion': 'Array Dictionary',
        'RID': 'Array Dictionary',
        'Rect2': 'Array Dictionary',
        'Rect2i': 'Array Dictionary',
        'Signal': 'Array Dictionary',
        'String': 'Array Dictionary Object PackedStringArray String StringName',
        'StringName': 'Array Dictionary Object PackedStringArray String StringName',
        'Transform2D': 'Array Dictionary',
        'Transform3D': 'Array Dictionary',
        'Vector2': 'Array Dictionary PackedVector2Array',
        'Vector2i': 'Array Dictionary',
        'Vector3': 'Array Dictionary PackedVector3Array',
        'Vector3i': 'Array Dictionary',
        'Vector4': 'Array Dictionary PackedVector4Array',
        'Vector4i': 'Array Dictionary',
        'bool': 'Array Dictionary',
        'float': 'Array Dictionary PackedByteArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array',
        'int': 'Array Dictionary PackedByteArray PackedFloat32Array PackedFloat64Array PackedInt32Array PackedInt64Array',
    },
    'not': {
        'AABB': 'Nil',
        'Array': 'Nil',
        'Basis': 'Nil',
        'Callable': 'Nil',
        'Color': 'Nil',
        'Dictionary': 'Nil',
        'Nil': 'Nil',
        'NodePath': 'Nil',
        'Object': 'Nil',
        'PackedByteArray': 'Nil',
        'PackedColorArray': 'Nil',
        'PackedFloat32Array': 'Nil',
        'PackedFloat64Array': 'Nil',
        'PackedInt32Array': 'Nil',
        'PackedInt64Array': 'Nil',
        'PackedStringArray': 'Nil',
        'PackedVector2Array': 'Nil',
        'PackedVector3Array': 'Nil',
        'PackedVector4Array': 'Nil',
        'Plane': 'Nil',
        'Projection': 'Nil',
        'Quaternion': 'Nil',
        'RID': 'Nil',
        'Rect2': 'Nil',
        'Rect2i': 'Nil',
        'Signal': 'Nil',
        'String': 'Nil',
        'StringName': 'Nil',
        'Transform2D': 'Nil',
        'Transform3D': 'Nil',
        'Vector2': 'Nil',
        'Vector2i': 'Nil',
        'Vector3': 'Nil',
        'Vector3i': 'Nil',
        'Vector4': 'Nil',
        'Vector4i': 'Nil',
        'bool': 'Nil',
        'float': 'Nil',
        'int': 'Nil',
    },
    'or': {
        'Nil': 'Nil Object bool float int',
        'Object': 'Nil Object bool float int',
        'bool': 'Nil Object bool float int',
        'float': 'Nil Object bool float int',
        'int': 'Nil Object bool float int',
    },
    'unary+': {
        'Color': 'Nil',
        'Plane': 'Nil',
        'Quaternion': 'Nil',
        'Vector2': 'Nil',
        'Vector2i': 'Nil',
        'Vector3': 'Nil',
        'Vector3i': 'Nil',
        'Vector4': 'Nil',
        'Vector4i': 'Nil',
        'float': 'Nil',
        'int': 'Nil',
    },
    'unary-': {
        'Color': 'Nil',
        'Plane': 'Nil',
        'Quaternion': 'Nil',
        'Vector2': 'Nil',
        'Vector2i': 'Nil',
        'Vector3': 'Nil',
        'Vector3i': 'Nil',
        'Vector4': 'Nil',
        'Vector4i': 'Nil',
        'float': 'Nil',
        'int': 'Nil',
    },
    'xor': {
        'Nil': 'Object bool float int',
        'Object': 'Nil Object bool float int',
        'bool': 'Nil Object bool float int',
        'float': 'Nil Object bool float int',
        'int': 'Nil Object bool float int',
    },
    '|': {
        'int': 'int',
    },
    '~': {
        'int': 'Nil',
    },
}


def _regen_ops_literal():
    """Print the _REGISTERED_OPS literal from variant_op.cpp (maintenance helper)."""
    import collections
    import os
    import re
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "src_ref", "core__variant__variant_op.cpp")
    src = open(path).read()
    body = src[src.index("void Variant::_register_variant_operators"):]
    body = body[:body.index("#undef register_string_op")]
    regs = re.findall(r"register_op<(.+?)>\(Variant::(OP_\w+),\s*Variant::(\w+),\s*Variant::(\w+)\)", body)
    tn = {"NIL": "Nil", "BOOL": "bool", "INT": "int", "FLOAT": "float", "STRING": "String", "STRING_NAME": "StringName",
          "NODE_PATH": "NodePath", "OBJECT": "Object", "RID": "RID"}
    for n in BUILTIN_NAMES:
        tn[re.sub(r"(\d)(ARRAY)$", r"\1_\2", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", n).upper())] = n
    opn = {"OP_EQUAL": "==", "OP_NOT_EQUAL": "!=", "OP_LESS": "<", "OP_LESS_EQUAL": "<=", "OP_GREATER": ">",
           "OP_GREATER_EQUAL": ">=", "OP_ADD": "+", "OP_SUBTRACT": "-", "OP_MULTIPLY": "*", "OP_DIVIDE": "/",
           "OP_NEGATE": "unary-", "OP_POSITIVE": "unary+", "OP_MODULE": "%", "OP_POWER": "**", "OP_SHIFT_LEFT": "<<",
           "OP_SHIFT_RIGHT": ">>", "OP_BIT_AND": "&", "OP_BIT_OR": "|", "OP_BIT_XOR": "^", "OP_BIT_NEGATE": "~",
           "OP_AND": "and", "OP_OR": "or", "OP_XOR": "xor", "OP_NOT": "not", "OP_IN": "in"}
    rows = set((opn[op], tn[l], tn[r]) for _, op, l, r in regs)
    for op in ("OP_ADD", "OP_EQUAL", "OP_NOT_EQUAL", "OP_IN"):
        for a in ("String", "StringName"):
            for b in ("String", "StringName"):
                rows.add((opn[op], a, b))
    for m in re.findall(r"register_string_modulo_op\((?:[^,]+),\s*Variant::(\w+)\)", body):
        for a in ("String", "StringName"):
            rows.add(("%", a, tn[m]))
    t = collections.defaultdict(lambda: collections.defaultdict(list))
    for op, l, r in sorted(rows):
        t[op][l].append(r)
    print("_REGISTERED_OPS = {")
    for op in sorted(t):
        print("    %r: {" % op)
        for l in sorted(t[op]):
            print("        %r: %r," % (l, " ".join(t[op][l])))
        print("    },")
    print("}")


if __name__ == "__main__":
    import sys
    if "--regen-ops" in sys.argv:
        _regen_ops_literal()

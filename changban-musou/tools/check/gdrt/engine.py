"""gdrt.engine: engine class stubs built from the Godot 4.8 API database (gdapi) plus hand-written behaviour.

    engine.cls("Node3D")            Python class (cached; MRO follows the Godot hierarchy)
    engine.Node3D                   same, as a module attribute
    engine.singleton("Input")       the engine singleton instance
    engine.is_class(value, "Node3D")
    engine.new_tree() / engine.tree the SceneTree driver (see engine_node.SceneTree)

Generic layer (every API class): properties exist exactly as in the XML with their defaults and type coercion, methods exist
with their argument counts and return the default value of their return type (recorded in `obj._gd_calls` when
`engine.record_calls` is on), signals exist with their parameter counts, constants and enums are class attributes.
Hand-written classes (engine_node, engine_3d, engine_res, singletons) override parts of it.
"""
import sys

from . import config
from .errors import GDError
from . import obj as _obj
from .obj import GDObject, RefCounted, Resource, Callable, Signal, GDEnum, GDAttributeError, pyname

import gdapi

API = gdapi.load()

record_calls = False      # when True, calls to generic (non hand-written) engine methods are appended to obj._gd_calls
warnings = []             # non fatal problems noticed by the stubs (strings)
tree = None               # the current SceneTree (engine_node); set by new_tree()

_classes = {"Object": GDObject, "RefCounted": RefCounted, "Resource": Resource}
_singletons = {}
_hand_modules_loaded = False


def _core():
    from . import core
    return core


def _cont():
    from . import containers
    return containers


# ----------------------------------------------------------------------------------------------------------------
# type handling for properties and defaults
# ----------------------------------------------------------------------------------------------------------------
def split_type(t):
    """'Array[Node]' -> ('Array', ['Node']); 'Node[]' -> ('Array', ['Node']); 'int' -> ('int', [])."""
    if t.endswith("[]"):
        return "Array", [t[:-2]]
    if "[" in t and t.endswith("]"):
        base, rest = t.split("[", 1)
        return base, [x.strip() for x in rest[:-1].split(",")]
    return t, []


_TYPE_ID = {}


def _type_id(name):
    if not _TYPE_ID:
        c = _core()
        for i, n in enumerate(c.TYPE_NAMES):
            _TYPE_ID[n] = i
    return _TYPE_ID.get(name)


def default_for(ptype):
    """Default value of an API type string (`void`/`Variant` -> None, objects -> None, enums -> 0)."""
    base, args = split_type(ptype)
    if base in ("void", "Variant", "Object"):
        return None
    tid = _type_id(base)
    if tid is not None:
        if tid == 0:
            return None
        if tid == _core().TYPE_OBJECT:
            return None
        if tid == _core().TYPE_ARRAY:
            return _cont().Array()
        if tid == _core().TYPE_DICTIONARY:
            return _cont().Dictionary()
        return _cont().default_value(tid)
    if base.startswith("Packed") and base.endswith("Array"):
        return getattr(_cont(), base)()
    if API.cls(base) is not None:
        return None
    return 0      # enum or unknown names behave as int


_MUTABLE = ("Array", "Dictionary", "Packed")


def _is_mutable_type(ptype):
    return ptype.startswith(_MUTABLE) or ptype.endswith("[]")


def parse_default(ptype, src):
    """Value of a XML `default` attribute for a property of type `ptype`."""
    if src is None or src == "":
        return default_for(ptype)
    c = _core()
    base, args = split_type(ptype)
    try:
        s = src.strip()
        if s == "null":
            return None
        if base in ("int", "float", "bool") or base not in ("String", "StringName", "NodePath"):
            v = c.str_to_var(s)
            if v is not None or s == "null":
                if base == "float" and type(v) is int:
                    return float(v)
                if base == "int" and type(v) is float:
                    return int(v)
                if base == "Array" or ptype.endswith("[]"):
                    return v if hasattr(v, "append") else default_for(ptype)
                return v
    except Exception:
        pass
    if base in ("String",):
        if len(src) >= 2 and src[0] == '"' and src[-1] == '"':
            return src[1:-1]
        return src
    if base in ("StringName", "NodePath"):
        from . import string as S
        t = src
        if t.startswith("&") or t.startswith("^"):
            t = t[1:]
        if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
            t = t[1:-1]
        return (S.StringName if base == "StringName" else S.NodePath)(t)
    return default_for(ptype)


class _Coercer:
    """Convert/validate a value stored into an API-typed slot (property or argument)."""
    __slots__ = ("ptype", "tid", "cname", "pyt", "is_enum", "is_object", "is_variant")

    def __init__(self, ptype, enum=None):
        self.ptype = ptype
        base, args = split_type(ptype)
        self.is_enum = bool(enum)
        self.is_variant = base == "Variant"
        self.cname = None
        self.is_object = False
        self.tid = None
        self.pyt = None
        if self.is_variant:
            return
        if enum:
            self.tid = 2
            self.pyt = int
            return
        t = _type_id(base)
        if t is not None and t != _core().TYPE_OBJECT:
            self.tid = t
            self.pyt = {1: bool, 2: int, 3: float, 4: str}.get(t)
        elif base == "Object" or API.cls(base) is not None:
            self.is_object = True
            self.cname = base
        elif base.startswith("Packed"):
            self.tid = _type_id(base)
        else:
            self.is_variant = True      # unknown name (enum written without the enum attribute): accept ints

    def __call__(self, v, owner="", prop=""):
        if self.is_variant:
            return v
        if self.pyt is not None and type(v) is self.pyt:
            return v
        if self.is_object:
            if v is None:
                return v
            if isinstance(v, GDObject):
                if getattr(v, "_freed", False):
                    raise GDError("Invalid assignment of property or key '%s' with a previously freed instance on a base object of type '%s'." % (prop, owner))
                cn = self.cname
                if cn == "Object" or isinstance(v, cls(cn)):
                    return v
            elif hasattr(v, "get_class") and (self.cname == "Object" or (hasattr(v, "is_class") and v.is_class(self.cname))):
                return v
            raise GDError("Invalid assignment of property or key '%s' with value of type '%s' on a base object of type '%s'." % (
                prop, _core().type_name_of(v), owner))
        cn = _cont()
        vt = cn.vtype(v)
        if vt == self.tid:
            return v
        if vt == 0:
            raise GDError("Invalid assignment of property or key '%s' with value of type 'Nil' on a base object of type '%s'." % (prop, owner))
        if cn.can_convert_strict(vt, self.tid):
            return cn.construct(self.tid, v)
        raise GDError("Invalid assignment of property or key '%s' with value of type '%s' on a base object of type '%s'." % (
            prop, _core().type_name_of(v), owner))


# ----------------------------------------------------------------------------------------------------------------
# generic members
# ----------------------------------------------------------------------------------------------------------------
class ApiProp:
    """Data descriptor for an API property: value kept in the instance dict under the property name."""
    __slots__ = ("name", "ptype", "default", "mutable", "coerce", "owner", "readonly")
    _gd_generic = True

    def __init__(self, name, ptype, default_src, enum, owner, readonly=False):
        self.name = name
        self.ptype = ptype
        self.default = parse_default(ptype, default_src)
        self.mutable = _is_mutable_type(ptype)
        self.coerce = _Coercer(ptype, enum)
        self.owner = owner
        self.readonly = readonly

    def __get__(self, o, owner=None):
        if o is None:
            return self
        try:
            return o.__dict__[self.name]
        except KeyError:
            d = self.default
            if self.mutable:
                d = default_for(self.ptype)
                o.__dict__[self.name] = d
            return d

    def __set__(self, o, v):
        o.__dict__[self.name] = self.coerce(v, self.owner, self.name)


def _is_accessor(info, m):
    return False


def _make_method(owner, m, prop_for):
    name = m.name
    py = pyname(name)
    nargs = len(m.args)
    nreq = sum(1 for a in m.args if a.default is None)
    vararg = m.vararg
    ret = m.ret
    static = m.static
    p = prop_for.get(name)

    if p is not None and not static:
        kind, prop = p
        if (kind == "set" and nargs == 1) or (kind == "get" and nargs == 0):
            def accessor(self, *args):
                if kind == "set":
                    if len(args) != 1:
                        raise GDError("Invalid call to function '%s' in base '%s'. Expected 1 arguments." % (name, owner))
                    setattr(self, pyname(prop), args[0])
                    return None
                if args:
                    raise GDError("Invalid call to function '%s' in base '%s'. Expected 0 arguments." % (name, owner))
                return getattr(self, pyname(prop))
            accessor.__name__ = py
            accessor._gd_generic = True
            return accessor

    suffix = name.split("_", 1)[1] if "_" in name else name
    is_set = name.startswith("set_") and nargs >= 2
    is_get = (name.startswith("get_") or name.startswith("is_")) and nargs >= 1

    def method(self, *args):
        n = len(args)
        if n < nreq or (not vararg and n > nargs):
            raise GDError("Invalid call to function '%s' in base '%s'. Expected %s arguments." % (
                name, owner, ("%d" % nreq) if nreq == nargs else ("%d to %d" % (nreq, nargs))))
        if record_calls:
            self.__dict__.setdefault("_gd_calls", []).append((name, args))
        if is_set and n >= 2:
            # indexed accessor pair (set_param(index, value) / get_param(index)): remember the values
            self.__dict__.setdefault("_gd_idx", {})[(suffix, args[:-1])] = args[-1]
            return None
        if is_get and n >= 1:
            st = self.__dict__.get("_gd_idx")
            if st is not None and (suffix, args) in st:
                return st[(suffix, args)]
        return default_for(ret)

    def smethod(*args):
        n = len(args)
        if n < nreq or (not vararg and n > nargs):
            raise GDError("Invalid call to function '%s' in base '%s'. Expected %s arguments." % (
                name, owner, ("%d" % nreq) if nreq == nargs else ("%d to %d" % (nreq, nargs))))
        return default_for(ret)
    if static:
        smethod.__name__ = py
        smethod._gd_generic = True
        return staticmethod(smethod)
    method.__name__ = py
    method._gd_generic = True
    return method


def _hand_defined(pycls, pn):
    """True when `pn` is defined by hand-written code in the class or an ancestor (not a generic API member)."""
    for k in pycls.__mro__:
        if pn in k.__dict__:
            v = k.__dict__[pn]
            if isinstance(v, staticmethod):
                v = v.__func__
            return not getattr(v, "_gd_generic", False)
    return False


def _augment(pycls, info):
    """Add the API members of `info` that the Python class does not define itself."""
    d = pycls.__dict__
    name = info.name
    props = {}
    prop_for = {}
    for pn, p in info.members.items():
        if p.setter:
            prop_for.setdefault(p.setter, ("set", pn))
        if p.getter:
            prop_for.setdefault(p.getter, ("get", pn))
    names = []
    for pn, p in info.members.items():
        names.append(pn)
        if _hand_defined(pycls, pyname(pn)):
            continue
        setattr(pycls, pyname(pn), ApiProp(pn, p.type, p.default, p.enum, name, readonly=not p.setter))
    for mn, m in info.methods.items():
        if m.virtual or mn.startswith("_"):
            continue
        if _hand_defined(pycls, pyname(mn)):
            continue
        setattr(pycls, pyname(mn), _make_method(name, m, prop_for))
    sigs = dict(d.get("_gd_signals") or {}) if isinstance(d.get("_gd_signals"), dict) else {}
    for sn, s in info.signals.items():
        sigs.setdefault(sn, len(s.args))
    if sigs:
        pycls._gd_signals = sigs
    for cn, c in info.constants.items():
        if _hand_defined(pycls, pyname(cn)):
            continue
        v = c.value
        try:
            v = int(v)
        except (TypeError, ValueError):
            try:
                v = float(v)
            except (TypeError, ValueError):
                pass
        setattr(pycls, cn, v)
    for en, e in info.enums.items():
        if en not in d:
            setattr(pycls, en, GDEnum(en, dict(e.values)))
    pycls._gd_propnames = tuple(names)
    pycls._gd_native = name


def cls(name):
    """Python class of the engine class `name` (hand-written or built from the API)."""
    c = _classes.get(name)
    if c is not None:
        return c
    _load_hand()
    c = _classes.get(name)
    if c is not None:
        return c
    info = API.classes.get(name)
    if info is None:
        raise GDError("Unknown engine class '%s'." % name)
    parent = cls(info.parent) if info.parent else GDObject
    py = type(name, (parent,), {"_gd_native": name, "__module__": "gdrt.engine"})
    _augment(py, info)
    _classes[name] = py
    return py


def register(name, pycls):
    """Register a hand-written class for engine class `name` (augmented with the rest of the API)."""
    info = API.classes.get(name)
    pycls._gd_native = name
    _classes[name] = pycls
    if info is not None:
        _augment(pycls, info)
    return pycls


def _load_hand():
    global _hand_modules_loaded
    if _hand_modules_loaded:
        return
    _hand_modules_loaded = True
    # RefCounted / Resource / Object come from obj.py; augment them with the API (constants, methods that are not defined)
    for n in ("Object", "RefCounted", "Resource"):
        _augment(_classes[n], API.classes[n])
    from . import engine_node, engine_3d, engine_res  # noqa: F401  (they call register())


def is_class(value, name):
    """`value is Name` for an engine class name."""
    if value is None or not isinstance(value, GDObject):
        return False
    if getattr(value, "_freed", False):
        return False
    try:
        return isinstance(value, cls(name))
    except GDError:
        return value.is_class(name)


def singleton(name):
    """The singleton object of an engine singleton (Input, OS, Engine, ...)."""
    from . import singletons
    return singletons.get(name)


def new_tree(*, reset_time=True):
    """Create a fresh SceneTree and make it the current one (`engine.tree`)."""
    global tree
    _load_hand()
    from . import engine_node
    tree = engine_node.SceneTree()
    tree._gd_activate(reset_time)
    return tree


def reset():
    """Forget the tree, singletons state, queued deferred calls (between tests)."""
    global tree
    tree = None
    _singletons.clear()
    del _obj.deferred[:]
    from . import singletons
    singletons.reset()
    warnings.clear()


def __getattr__(name):
    if name.startswith("_"):
        raise AttributeError(name)
    if name in API.globals.singletons:
        return singleton(name)
    if API.classes.get(name) is not None:
        return cls(name)
    raise AttributeError("module 'gdrt.engine' has no attribute %r" % name)

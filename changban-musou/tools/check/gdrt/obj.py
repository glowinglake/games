"""gdrt.obj: the GDScript object model (Object, RefCounted, Resource, Callable, Signal, coroutines, new/is/cast).

Contract: gdrt/OBJ_CONVENTIONS.md. Everything the transpiler (gdtranspile.py) emits that concerns objects is defined here.

Exports used by generated code:
    GDObject RefCounted Resource Callable Signal RID Coroutine GDEnum GDAttributeError
    new(cls, *args)  is_(value, tp)  cast(value, tp)  pyname(name)  co(result)  start_coroutine(gen)  await_(x)
    is_instance_valid(x)  loader  flush_deferred()  call_deferred(fn, *args)
"""
import keyword
import weakref
from types import GeneratorType, MethodType

from . import config
from .errors import GDError

_PYKW = set(keyword.kwlist) | {"None", "True", "False", "__class__", "self"}


def pyname(name):
    """Python attribute name for a GDScript identifier (keywords get a trailing underscore)."""
    name = str(name)
    return name + "_" if name in _PYKW else name


def gdname(name):
    """Inverse of pyname."""
    if name.endswith("_") and name[:-1] in _PYKW:
        return name[:-1]
    return name


class GDAttributeError(GDError, AttributeError):
    """Godot's 'Invalid access to property or key' error. Also an AttributeError so getattr(x, name, default) works."""


def _core():
    from . import core
    return core


def _typeof(v):
    return _core().typeof(v)


# ----------------------------------------------------------------------------------------------------------------
# instance ids
# ----------------------------------------------------------------------------------------------------------------
_next_id = [26_000_000_000]
_instances = weakref.WeakValueDictionary()


def instance_from_id(i):
    return _instances.get(i)


def is_instance_id_valid(i):
    o = _instances.get(i)
    return o is not None and not getattr(o, "_freed", False)


# ----------------------------------------------------------------------------------------------------------------
# deferred calls
# ----------------------------------------------------------------------------------------------------------------
deferred = []          # list of (fn, args)


def call_deferred(fn, *args):
    deferred.append((fn, args))


def flush_deferred(limit=10000):
    """Run the deferred queue (also calls queued by deferred calls) like MessageQueue::flush."""
    n = 0
    while deferred and n < limit:
        batch = list(deferred)
        del deferred[:]
        for fn, args in batch:
            n += 1
            owner = getattr(fn, "__self__", None)
            if owner is not None and getattr(owner, "_freed", False):
                continue
            r = fn(*args)
            if type(r) is GeneratorType:
                start_coroutine(r)


# ----------------------------------------------------------------------------------------------------------------
# Object
# ----------------------------------------------------------------------------------------------------------------
class _FreedObject:
    """__class__ of an object after free(): every access raises like Godot's 'previously freed' object."""
    _gd_native = "Object"

    def __getattribute__(self, name):
        if name in ("_freed", "__class__", "__dict__", "_gd_freed_class"):
            return object.__getattribute__(self, name)
        if name == "_gd_is_valid":
            return lambda: False
        if name == "_gd_to_string":
            return lambda: "<Freed Object>"
        if name == "get_class":
            return lambda: "Object"
        raise GDAttributeError("Invalid access to property or key '%s' on a base object of type 'previously freed'." % name)

    def __setattr__(self, name, value):
        raise GDError("Invalid assignment of property or key '%s' with value of type '%s' on a base object of type 'previously freed'."
                      % (name, _core().type_name_of(value)))

    def __str__(self):
        return "<Freed Object>"

    __repr__ = __str__


_FreedObject._freed = True


def _checked_setattr(self, name, value):
    if not name or name[0] == "_" or name in type(self)._gd_valid_attrs():
        object.__setattr__(self, name, value)
        return
    raise GDError("Invalid assignment of property or key '%s' with value of type '%s' on a base object of type '%s'."
                  % (name, _core().type_name_of(value), type(self)._gd_native))


class GDMeta(type):
    """Metaclass of every engine/script class. A script class object doubles as the `GDScript` resource of its script:
    `load("res://x.gd") as GDScript`, `script.can_instantiate()`, `script.new()` work on the Python class itself."""

    def __instancecheck__(cls, inst):
        if type.__instancecheck__(cls, inst):
            return True
        if isinstance(inst, type) and issubclass(inst, GDObject) and cls.__dict__.get("_gd_native") in _SCRIPT_BASES:
            return any("_gd_path" in k.__dict__ for k in inst.__mro__)
        return False

    def can_instantiate(cls):
        return any("_gd_path" in k.__dict__ for k in cls.__mro__)

    def get_global_name(cls):
        from .string import StringName
        for k in cls.__mro__:
            if "_gd_path" in k.__dict__:
                return StringName(k.__dict__.get("_gd_name", "") or "")
        return StringName("")

    def get_base_script(cls):
        first = True
        for k in cls.__mro__:
            if "_gd_path" in k.__dict__:
                if first:
                    first = False
                    continue
                return k
        return None

    def get_instance_base_type(cls):
        from .string import StringName
        return StringName(cls._gd_native)

    def instance_has(cls, base_object):
        return isinstance(base_object, cls)

    def is_tool(cls):
        return False

    def has_source_code(cls):
        return True

    def is_abstract(cls):
        return False

    def get_script_constant_map(cls):
        from .containers import Dictionary
        return Dictionary()


_SCRIPT_BASES = ("GDScript", "Script", "Resource", "RefCounted", "Object")


class GDObject(metaclass=GDMeta):
    """Godot `Object`. Script classes derive from engine classes that derive from this."""
    _gd_native = "Object"
    _gd_signals = ()
    _freed = False
    _gd_checked = True
    _gd_cache = {}

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        if "_gd_path" in cls.__dict__:
            cls.__setattr__ = object.__setattr__      # script classes: no attribute whitelist (speed)
            cls._gd_checked = False
        cls._gd_cache = {}

    __setattr__ = _checked_setattr

    def __init__(self, *args):
        self._gd_construct()
        self._gd_init_members()
        f = getattr(type(self), "_init", None)
        if f is not None:
            r = f(self, *args)
            if type(r) is GeneratorType:
                start_coroutine(r)
        elif args:
            raise GDError("Too many arguments for the constructor of '%s'." % type(self)._gd_native)

    @classmethod
    def new(cls, *args):
        return cls(*args)

    def _gd_construct(self):
        d = self.__dict__
        _next_id[0] += 1
        d["_gd_id"] = _next_id[0]
        _instances[_next_id[0]] = self

    def _gd_init_members(self):
        pass

    # ---- class-level tables
    @classmethod
    def _gd_sigmap(cls):
        m = cls._gd_cache.get("sigs") if "_gd_cache" in cls.__dict__ else None
        if m is None:
            m = {}
            for k in reversed(cls.__mro__):
                s = k.__dict__.get("_gd_signals")
                if not s:
                    continue
                if isinstance(s, dict):
                    m.update(s)
                else:
                    params = k.__dict__.get("_gd_signal_params", {})
                    for n in s:
                        m[n] = params.get(n)
            cls._gd_cache["sigs"] = m
        return m

    @classmethod
    def _gd_valid_attrs(cls):
        m = cls.__dict__["_gd_cache"].get("attrs")
        if m is None:
            m = set()
            for k in cls.__mro__:
                m.update(n for n in k.__dict__ if n[0] != "_")
                m.update(k.__dict__.get("_gd_propnames", ()))
            m.update(cls._gd_sigmap())
            cls._gd_cache["attrs"] = m
        return m

    # ---- attribute fallback: signals, then errors
    def __getattr__(self, name):
        if name and name[0] != "_":
            tbl = type(self)._gd_sigmap()
            if name in tbl:
                s = Signal(self, name, tbl[name])
                self.__dict__[name] = s
                return s
        raise GDAttributeError("Invalid access to property or key '%s' on a base object of type '%s'." % (name, type(self)._gd_native))

    # ---- hooks used by core / globals / containers
    def _gd_is_valid(self):
        return not self._freed

    def _gd_to_string(self):
        f = getattr(type(self), "_to_string", None)
        if f is not None:
            return str(f(self))
        return self.to_string()

    def _gd_has_property(self, name):
        return hasattr(self, pyname(name)) and not callable(getattr(self, pyname(name), None))

    # ---- Object API
    def get_class(self):
        return type(self)._gd_native

    def is_class(self, name):
        import gdapi
        api = gdapi.load()
        n = type(self)._gd_native
        return n == str(name) or (api.cls(n) is not None and api.is_subclass(n, str(name)))

    def get_instance_id(self):
        return self.__dict__["_gd_id"]

    def to_string(self):
        f = getattr(type(self), "_to_string", None)
        if f is not None:
            return str(f(self))
        return "<%s#%d>" % (type(self)._gd_native, self.__dict__["_gd_id"])

    def __str__(self):
        return self._gd_to_string()

    def __repr__(self):
        return "<%s %s>" % (type(self).__name__, self.__dict__.get("_gd_id"))

    def get(self, property):
        n = pyname(property)
        try:
            v = getattr(self, n)
        except AttributeError:
            return None
        if isinstance(v, Signal) or (callable(v) and not isinstance(v, (Callable,)) and hasattr(v, "__self__")):
            return None
        return v

    def set(self, property, value):
        n = pyname(property)
        d = self.__dict__
        if n in d or hasattr(type(self), n):
            setattr(self, n, value)
        elif "/" in n:
            d.setdefault("_gd_paths", {})[n] = value
        return None

    def get_indexed(self, property_path):
        parts = str(property_path).split(":")
        v = self.get(parts[0])
        for p in parts[1:]:
            v = v.get(p) if hasattr(v, "get") and not isinstance(v, (list, str)) else getattr(v, p)
        return v

    def set_indexed(self, property_path, value):
        parts = str(property_path).split(":")
        if len(parts) == 1:
            return self.set(parts[0], value)
        stack = [self.get(parts[0])]
        for p in parts[1:-1]:
            stack.append(getattr(stack[-1], p))
        v = value
        for i in range(len(parts) - 1, 0, -1):
            base = stack[i - 1] if i - 1 < len(stack) else None
            tgt = stack[i - 1]
            if hasattr(tgt, "_with"):
                v = tgt._with(parts[i], v)
            else:
                setattr(tgt, parts[i], v)
                v = tgt
        self.set(parts[0], v)

    def call(self, method, *args):
        n = pyname(method)
        f = getattr(self, n, None)
        if f is None or isinstance(f, Signal) or not callable(f):
            raise GDError("Invalid call. Nonexistent function '%s' in base '%s'." % (method, type(self)._gd_native))
        r = f(*args)
        if type(r) is GeneratorType:
            r = start_coroutine(r)
        return r

    def callv(self, method, arg_array):
        return self.call(method, *list(arg_array))

    def call_deferred(self, method, *args):
        n = pyname(method)
        f = getattr(self, n, None)
        if f is None or not callable(f):
            raise GDError("Invalid call. Nonexistent function '%s' in base '%s'." % (method, type(self)._gd_native))
        deferred.append((f, args))
        return None

    def set_deferred(self, property, value):
        deferred.append((lambda: self.set(property, value), ()))

    def has_method(self, method):
        f = getattr(type(self), pyname(method), None)
        if f is None:
            f = self.__dict__.get(pyname(method))
        return callable(f) and not isinstance(f, (type, Signal))

    def has_signal(self, signal):
        return str(signal) in type(self)._gd_sigmap() or str(signal) in self.__dict__.get("_gd_user_signals", ())

    def get_signal_list(self):
        from .containers import Array, Dictionary
        return Array([Dictionary({"name": n, "args": Array(), "default_args": Array(), "flags": 1, "id": 0, "return": Dictionary()})
                      for n in type(self)._gd_sigmap()])

    def add_user_signal(self, signal, arguments=()):
        self.__dict__.setdefault("_gd_user_signals", {})[str(signal)] = len(arguments)
        self.__dict__[str(signal)] = Signal(self, str(signal), len(arguments))

    def has_user_signal(self, signal):
        return str(signal) in self.__dict__.get("_gd_user_signals", ())

    def _sig(self, signal):
        n = str(signal)
        s = getattr(self, pyname(n), None)
        if not isinstance(s, Signal):
            raise GDError("Nonexistent signal '%s' in %s." % (n, self))
        return s

    def connect(self, signal, callable, flags=0):
        return self._sig(signal).connect(callable, flags)

    def disconnect(self, signal, callable):
        return self._sig(signal).disconnect(callable)

    def is_connected(self, signal, callable):
        return self._sig(signal).is_connected(callable)

    def emit_signal(self, signal, *args):
        n = str(signal)
        s = getattr(self, pyname(n), None)
        if not isinstance(s, Signal):
            raise GDError("Can't emit non-existing signal \"%s\"." % n)
        s.emit(*args)
        return 0

    def get_signal_connection_list(self, signal):
        return self._sig(signal).get_connections()

    def get_incoming_connections(self):
        from .containers import Array
        return Array()

    def set_meta(self, name, value):
        if value is None:
            self.__dict__.get("_gd_meta", {}).pop(str(name), None)
        else:
            self.__dict__.setdefault("_gd_meta", {})[str(name)] = value

    def get_meta(self, name, default=None):
        m = self.__dict__.get("_gd_meta", {})
        if str(name) in m:
            return m[str(name)]
        if default is None and str(name) not in m:
            raise GDError("The object does not have any 'meta' values with the key '%s'." % name)
        return default

    def has_meta(self, name):
        return str(name) in self.__dict__.get("_gd_meta", {})

    def remove_meta(self, name):
        self.__dict__.get("_gd_meta", {}).pop(str(name), None)

    def get_meta_list(self):
        from .containers import Array
        return Array(self.__dict__.get("_gd_meta", {}).keys())

    def notification(self, what, reversed=False):
        f = getattr(type(self), "_notification", None)
        if f is not None:
            f(self, what)

    def get_script(self):
        return type(self) if "_gd_path" in _mro_first_script(type(self)) else None

    def set_script(self, script):
        raise GDError("set_script() is not supported by gdsim.")

    def get_property_list(self):
        from .containers import Array, Dictionary
        out = Array()
        for k, v in self.__dict__.items():
            if k and k[0] != "_" and not isinstance(v, Signal):
                out.append(Dictionary({"name": k, "type": _typeof(v), "hint": 0, "hint_string": "", "usage": 4096}))
        return out

    def get_method_list(self):
        from .containers import Array, Dictionary
        out = Array()
        seen = set()
        for k in type(self).__mro__:
            for n, v in k.__dict__.items():
                if n[0] != "_" and callable(v) and n not in seen:
                    seen.add(n)
                    out.append(Dictionary({"name": gdname(n), "args": Array(), "default_args": Array(), "flags": 1, "id": 0, "return": Dictionary()}))
        return out

    def can_translate_messages(self):
        return True

    def tr(self, message, context=""):
        return message

    def free(self):
        if self._freed:
            raise GDError("Invalid call. Nonexistent function 'free' in base 'previously freed'.")
        self._gd_on_free()
        _mark_freed(self)

    def _gd_on_free(self):
        pass

    def is_queued_for_deletion(self):
        return False

    def get_instance(self):
        return self

    def __eq__(self, other):
        return self is other

    def __hash__(self):
        return object.__hash__(self)


def _mro_first_script(cls):
    for k in cls.__mro__:
        if "_gd_path" in k.__dict__:
            return {"_gd_path": 1}
    return {}


def _mark_freed(o):
    d = o.__dict__
    d["_gd_freed_class"] = type(o)
    o.__class__ = _FreedObject


def is_instance_valid(x):
    return x is not None and not getattr(x, "_freed", False) and _typeof(x) == _core().TYPE_OBJECT


class RefCounted(GDObject):
    _gd_native = "RefCounted"

    def reference(self):
        return True

    def unreference(self):
        return False

    def init_ref(self):
        return True

    def get_reference_count(self):
        return 1


class Resource(RefCounted):
    _gd_native = "Resource"
    _gd_signals = {"changed": 0, "setup_local_to_scene_requested": 0}
    _gd_propnames = ("resource_name", "resource_path", "resource_local_to_scene", "resource_scene_unique_id")

    def _gd_construct(self):
        GDObject._gd_construct(self)
        d = self.__dict__
        d["resource_name"] = ""
        d["resource_path"] = ""
        d["resource_local_to_scene"] = False
        d["resource_scene_unique_id"] = ""

    def emit_changed(self):
        self.changed.emit()

    def take_over_path(self, path):
        self.__dict__["resource_path"] = path

    def set_path_cache(self, path):
        self.__dict__["resource_path"] = path

    def get_rid(self):
        from .globals import RID as _RID
        return _RID(self.__dict__["_gd_id"])

    def duplicate(self, subresources=False):
        import copy
        c = copy.copy(self)
        d = c.__dict__
        _next_id[0] += 1
        d["_gd_id"] = _next_id[0]
        _instances[_next_id[0]] = c
        d["resource_path"] = ""
        for k, v in list(d.items()):
            if k[0] != "_" and isinstance(v, Signal):
                d[k] = Signal(c, v.name, v._nparams)
        if "_gd_conns" in d:
            d["_gd_conns"] = {}
        return c

    def duplicate_deep(self, deep_subresources_mode=1):
        return self.duplicate(True)

    def _setup_local_to_scene(self):
        pass

    def to_string(self):
        return GDObject.to_string(self)


# ----------------------------------------------------------------------------------------------------------------
# Callable
# ----------------------------------------------------------------------------------------------------------------
def _fn_arity(fn):
    """(min, max) positional arity of a Python function/bound method; max None = varargs. None if unknown."""
    bound = 0
    f = fn
    if isinstance(fn, MethodType):
        f = fn.__func__
        bound = 1
    code = getattr(f, "__code__", None)
    if code is None:
        return None
    n = code.co_argcount - bound
    nd = len(f.__defaults__ or ())
    if code.co_flags & 0x04:
        return (max(0, n - nd), None)
    return (max(0, n - nd), n)


class Callable:
    __slots__ = ("fn", "obj", "name", "bound", "unbound", "_custom")

    def __init__(self, a=None, b=None):
        self.fn = None
        self.obj = None
        self.name = ""
        self.bound = ()
        self.unbound = 0
        self._custom = False
        if a is None and b is None:
            return
        if isinstance(a, Callable) and b is None:
            self.fn, self.obj, self.name, self.bound, self.unbound, self._custom = a.fn, a.obj, a.name, a.bound, a.unbound, a._custom
            return
        if b is None and callable(a):
            self.fn = a
            self.obj = getattr(a, "__self__", None)
            self.name = getattr(a, "__name__", "<anonymous lambda>")
            self._custom = getattr(a, "__self__", None) is None
            return
        if isinstance(b, str):
            if a is None:
                return
            self.obj = a
            self.name = str(b)
            return
        raise GDError("Invalid arguments for the Callable constructor.")

    @staticmethod
    def of(fn, obj=None, name=None):
        """Wrap a Python callable (lambda, bound method...). `obj` is the owner reported by get_object()."""
        c = Callable()
        c.fn = fn
        c.obj = obj if obj is not None else getattr(fn, "__self__", None)
        c.name = name or gdname(getattr(fn, "__name__", "<anonymous lambda>"))
        c._custom = obj is None and getattr(fn, "__self__", None) is None
        return c

    # ---- resolution
    def _target(self):
        if self.fn is not None:
            return self.fn
        o = self.obj
        if o is None:
            raise GDError("Attempt to call function '%s' on a null instance." % self.name) if self.name else GDError("Attempt to call a null Callable.")
        if getattr(o, "_freed", False):
            raise GDError("Attempt to call function '%s' on a previously freed instance." % self.name)
        f = getattr(o, pyname(self.name), None)
        if f is None or not callable(f):
            raise GDError("Attempt to call function '%s' on a base object of type '%s': function not found." % (self.name, getattr(o, "get_class", lambda: type(o).__name__)()))
        return f

    def call(self, *args):
        f = self._target()
        if self.unbound:
            args = args[:len(args) - self.unbound] if self.unbound <= len(args) else ()
        if self.bound:
            args = args + self.bound
        ar = _fn_arity(f)
        if ar is not None:
            lo, hi = ar
            n = len(args)
            if n < lo:
                raise GDError("Invalid call to '%s': too few arguments (expected %d, got %d)." % (self.get_method(), lo, n))
            if hi is not None and n > hi:
                raise GDError("Invalid call to '%s': too many arguments (expected %d, got %d)." % (self.get_method(), hi, n))
        r = f(*args)
        if type(r) is GeneratorType:
            return start_coroutine(r)
        return r

    __call__ = call

    def callv(self, arguments):
        return self.call(*list(arguments))

    def call_deferred(self, *args):
        deferred.append((lambda: self.call(*args), ()))

    def bind(self, *args):
        c = Callable(self)
        c.bound = tuple(args) + self.bound      # later binds come first (CallableCustomBind nesting)
        return c

    def bindv(self, arguments):
        return self.bind(*list(arguments))

    def unbind(self, argcount):
        c = Callable(self)
        c.unbound = self.unbound + int(argcount)
        return c

    def is_null(self):
        return self.fn is None and self.obj is None

    def is_custom(self):
        return self.fn is not None and (self._custom or self.obj is None)

    def is_standard(self):
        return not self.is_custom()

    def is_valid(self):
        if self.fn is not None:
            o = self.obj
            return not (o is not None and getattr(o, "_freed", False))
        o = self.obj
        if o is None or getattr(o, "_freed", False):
            return False
        return callable(getattr(o, pyname(self.name), None))

    def get_object(self):
        o = self.obj
        return None if o is not None and getattr(o, "_freed", False) else o

    def get_object_id(self):
        return self.obj.get_instance_id() if self.obj is not None and hasattr(self.obj, "get_instance_id") else 0

    def get_method(self):
        from .string import StringName
        return StringName(self.name)

    def get_argument_count(self):
        f = self._target()
        ar = _fn_arity(f)
        if ar is None:
            return 0
        n = ar[1] if ar[1] is not None else ar[0]
        return max(0, n + self.unbound - len(self.bound))

    def get_bound_arguments(self):
        from .containers import Array
        return Array(self.bound)

    def get_bound_arguments_count(self):
        return len(self.bound)

    def hash(self):
        return hash((self.name, id(self.obj), self.bound))

    def rpc(self, *args):
        raise GDError("rpc() is not supported by gdsim.")

    def rpc_id(self, peer_id, *args):
        raise GDError("rpc_id() is not supported by gdsim.")

    def __eq__(self, other):
        if not isinstance(other, Callable):
            return False
        if self.fn is not None or other.fn is not None:
            return self.fn == other.fn and self.bound == other.bound and self.unbound == other.unbound
        return self.obj is other.obj and self.name == other.name and self.bound == other.bound and self.unbound == other.unbound

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((self.name, id(self.obj) if self.fn is None else hash(self.fn), self.bound))

    def __bool__(self):
        return True

    def __str__(self):
        if self.is_null():
            return "Callable()"
        o = self.obj
        if o is not None:
            return "%s::%s" % (type(o).__name__ if not hasattr(o, "get_class") else o.get_class(), self.name)
        return self.name

    __repr__ = __str__

    @staticmethod
    def create(variant, method):
        return Callable(variant, str(method))


# ----------------------------------------------------------------------------------------------------------------
# Signal
# ----------------------------------------------------------------------------------------------------------------
CONNECT_DEFERRED = 1
CONNECT_PERSIST = 2
CONNECT_ONE_SHOT = 4
CONNECT_REFERENCE_COUNTED = 8


class Signal:
    __slots__ = ("obj", "name", "_nparams", "_conns")

    def __init__(self, obj=None, name="", nparams=None):
        if isinstance(obj, Signal):
            self.obj, self.name, self._nparams = obj.obj, obj.name, obj._nparams
            self._conns = obj._conns
            return
        if name and obj is not None and not isinstance(name, str):
            name = str(name)
        self.obj = obj
        self.name = str(name)
        self._nparams = nparams
        if obj is not None:
            self._conns = obj.__dict__.setdefault("_gd_conns", {}).setdefault(self.name, [])
        else:
            self._conns = []

    def is_null(self):
        return self.obj is None and not self.name

    def get_object(self):
        return self.obj

    def get_object_id(self):
        return self.obj.get_instance_id() if self.obj is not None else 0

    def get_name(self):
        from .string import StringName
        return StringName(self.name)

    def _fail(self, msg):
        raise GDError(msg)

    def connect(self, callable, flags=0):
        c = callable if isinstance(callable, Callable) else Callable.of(callable)
        for e in self._conns:
            if e[0] == c:
                if flags & CONNECT_REFERENCE_COUNTED:
                    e[2] += 1
                    return 0
                self._fail("Signal '%s' is already connected to given callable '%s' in that object." % (self.name, c))
        if c.is_null():
            self._fail("Cannot connect to '%s': the provided callable is null." % self.name)
        self._conns.append([c, flags, 1])
        return 0

    def disconnect(self, callable):
        c = callable if isinstance(callable, Callable) else Callable.of(callable)
        for i, e in enumerate(self._conns):
            if e[0] == c:
                e[2] -= 1
                if e[2] <= 0 or not (e[1] & CONNECT_REFERENCE_COUNTED):
                    del self._conns[i]
                return None
        self._fail("Attempt to disconnect a nonexistent connection from '%s'. Signal: '%s', callable: '%s'." % (self.obj, self.name, c))

    def is_connected(self, callable):
        c = callable if isinstance(callable, Callable) else Callable.of(callable)
        return any(e[0] == c for e in self._conns)

    def has_connections(self):
        return bool(self._conns)

    def get_connections(self):
        from .containers import Array, Dictionary
        return Array([Dictionary({"signal": self, "callable": e[0], "flags": e[1]}) for e in self._conns])

    def emit(self, *args):
        conns = self._conns
        if not conns:
            return None
        for e in list(conns):
            c = e[0]
            if e not in conns:
                continue
            o = c.obj
            if o is not None and c.fn is None and getattr(o, "_freed", False):
                conns.remove(e)
                continue
            flags = e[1]
            if flags & CONNECT_ONE_SHOT:
                if e in conns:
                    conns.remove(e)
            if flags & CONNECT_DEFERRED:
                deferred.append((_deferred_call, (c, args)))
                continue
            try:
                c.call(*args)
            except GDError as err:
                if str(err).startswith("Invalid call to '"):
                    raise GDError("Error calling from signal '%s' to callable: '%s': %s" % (self.name, c, _arity_text(c, args, err))) from None
                raise
        return None

    def __call__(self, *args):
        return self.emit(*args)

    def __eq__(self, other):
        return isinstance(other, Signal) and self.obj is other.obj and self.name == other.name

    def __hash__(self):
        return hash((id(self.obj), self.name))

    def __str__(self):
        return "Signal()" if self.is_null() else "%s::%s" % (self.obj.get_class() if self.obj is not None else "", self.name)

    __repr__ = __str__


def _deferred_call(c, args):
    c.call(*args)


def _arity_text(c, args, err):
    t = str(err)
    ar = _fn_arity(c._target()) if c.fn is not None or c.obj is not None else None
    if ar is not None:
        n = len(args) + 0
        n_eff = n - c.unbound + len(c.bound) if c.unbound <= n else len(c.bound)
        lo, hi = ar
        if n_eff < lo:
            return "Method expected %d arguments, but called with %d." % (lo, n_eff)
        if hi is not None and n_eff > hi:
            return "Method expected %d arguments, but called with %d." % (hi, n_eff)
    return t


# ----------------------------------------------------------------------------------------------------------------
# Coroutines (await)
# ----------------------------------------------------------------------------------------------------------------
class Coroutine:
    """GDScriptFunctionState: the object returned by calling a coroutine that did not finish immediately."""
    _gd_native = "GDScriptFunctionState"

    def __init__(self, gen):
        self._gen = gen
        self.done = False
        self.result = None
        self.completed = Signal(self, "completed", 1)
        self._started = False
        self._waiting = None

    def is_valid(self, extended_check=False):
        return not self.done

    def resume(self, arg=None):
        self._step(arg)

    def get_class(self):
        return "GDScriptFunctionState"

    def _step(self, value):
        gen = self._gen
        while True:
            try:
                req = gen.send(value) if self._started else gen.send(None)
                self._started = True
            except StopIteration as stop:
                self.done = True
                self.result = stop.value
                self._gen = None
                self.completed.emit(self.result)
                return
            value = None
            if isinstance(req, _Await):
                kind = req.kind
                tgt = req.target
                if kind == "value":
                    value = tgt
                    continue
                if kind == "co":
                    if tgt.done:
                        value = tgt.result
                        continue
                    tgt._on_done(self)
                    return
                if kind == "signal":
                    _wait_signal(tgt, self)
                    return
            value = req
            continue

    def _on_done(self, waiter):
        def cb(res=None):
            waiter._step(res)
        self.completed.connect(Callable.of(cb), CONNECT_ONE_SHOT)


class _Await:
    __slots__ = ("kind", "target")

    def __init__(self, kind, target):
        self.kind = kind
        self.target = target


def _wait_signal(sig, co):
    def cb(*args):
        if len(args) == 0:
            v = None
        elif len(args) == 1:
            v = args[0]
        else:
            from .containers import Array
            v = Array(args)
        co._step(v)
    sig.connect(Callable.of(cb), CONNECT_ONE_SHOT)


def start_coroutine(gen):
    """Run a generator-based GDScript coroutine up to its first suspension. Returns the result when it finished at once,
    else the Coroutine (GDScriptFunctionState)."""
    co = Coroutine(gen)
    co._step(None)
    if co.done:
        return co.result
    return co


def co(result):
    """Normalise the result of a call that may be a coroutine generator (unknown callee)."""
    if type(result) is GeneratorType:
        return start_coroutine(result)
    return result


def await_(x):
    """`await x` -> `(yield await_(x))`: Signal (resume on emit), Coroutine (resume when done), anything else resumes at once."""
    if isinstance(x, Signal):
        return _Await("signal", x)
    if isinstance(x, Coroutine):
        return _Await("co", x)
    if type(x) is GeneratorType:
        r = start_coroutine(x)
        return await_(r) if isinstance(r, Coroutine) else _Await("value", r)
    return _Await("value", x)


# ----------------------------------------------------------------------------------------------------------------
# misc value helpers
# ----------------------------------------------------------------------------------------------------------------
from .globals import RID  # noqa: E402,F401  (RID lives in globals; obj re-exports it for containers.default_value)


class GDEnum(dict):
    """An enum declared in a script: `Cls.Phase.IDLE`, `Cls.Phase.keys()`, `Cls.Phase["IDLE"]`."""

    def __init__(self, name, values=None):
        dict.__init__(self, values or {})
        self.__dict__["_enum_name"] = name

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise GDAttributeError("Invalid access to property or key '%s' on a base object of type 'Dictionary'." % name) from None

    def __missing__(self, key):
        raise GDError("Invalid access to property or key '%s' on a base object of type 'Dictionary'." % key)

    def keys_list(self):
        return list(self.keys())

    def get_enum_name(self):
        return self._enum_name


def _typeof_name_class(tp):
    return tp


def _is_py_type(v, tp):
    return isinstance(v, tp)


_NAME_TO_PYTYPE = None


def _builtin_pytype(name):
    from . import core
    return core.TYPE_NAMES.index(name) if name in core.TYPE_NAMES else None


def is_(value, tp):
    """`value is tp` for a script class, engine class (python class or name), or builtin type (TYPE_* int or name)."""
    if value is None:
        return False
    if isinstance(tp, type):
        if issubclass(tp, GDObject):
            return isinstance(value, tp)
        if tp is int:
            return type(value) is int
        if tp is float:
            return type(value) is float
        if tp is bool:
            return type(value) is bool
        if tp is str:
            return isinstance(value, str) and type(value).__name__ == "str"
        return isinstance(value, tp)
    if isinstance(tp, int) and not isinstance(tp, bool):
        return _typeof(value) == tp
    if isinstance(tp, str):
        k = _builtin_pytype(tp)
        if k is not None and tp != "Object":
            return _typeof(value) == k
        if _typeof(value) != _core().TYPE_OBJECT:
            return False
        if getattr(value, "_freed", False):
            return False
        try:
            return value.is_class(tp)
        except Exception:
            return False
    return False


def cast(value, tp):
    """`value as tp`: objects give null when the cast fails; builtin types convert like Variant::construct."""
    if value is None:
        return None
    if isinstance(tp, type) and issubclass(tp, GDObject) or (isinstance(tp, str) and _builtin_pytype(tp) is None) or tp == "Object":
        return value if is_(value, tp) else None
    c = _core()
    if isinstance(tp, str):
        tid = _builtin_pytype(tp)
    elif isinstance(tp, int):
        tid = tp
    else:
        tid = {int: c.TYPE_INT, float: c.TYPE_FLOAT, bool: c.TYPE_BOOL, str: c.TYPE_STRING}.get(tp)
        if tid is None:
            return value if isinstance(value, tp) else None
    if _typeof(value) == tid:
        return value
    if tid == c.TYPE_INT:
        return c.to_int(value)
    if tid == c.TYPE_FLOAT:
        return c.to_float(value)
    if tid == c.TYPE_BOOL:
        return c.to_bool(value)
    if tid == c.TYPE_STRING:
        return c.to_str(value)
    raise GDError("Invalid cast: could not convert value of type '%s' to '%s'." % (c.type_name_of(value), c.TYPE_NAMES[tid]))


def new(cls, *args):
    return cls(*args)


# ----------------------------------------------------------------------------------------------------------------
# load / preload hook (gdrt.loader implements the file side)
# ----------------------------------------------------------------------------------------------------------------
class _LoaderHooks:
    """`script_loader(path) -> python class` is installed by gdsim; `load(path)` resolves the rest (see gdrt.loader)."""
    script_loader = None
    errors = []

    def load(self, path):
        return loader_module().load(path)

    def preload(self, path):
        return loader_module().load(path)


def loader_module():
    import importlib
    return importlib.import_module("gdrt.loader")


loader = _LoaderHooks()

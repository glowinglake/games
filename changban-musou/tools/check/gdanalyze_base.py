"""Shared helpers of the body analyzer (gdanalyze.py): locals, scopes, function contexts, safe wrappers around gdtypes."""
import gdapi
import gdtypes as gt
from gdast import *  # noqa: F401,F403

API = gdapi.load()
NOCONST = gt.NOCONST


class _ConstUnknown:
    """cv value for a constant expression whose value is not tracked (Vector2(1, 2), [1, 2], preload(...))."""
    def __repr__(self):
        return "CONST_UNKNOWN"


CONST_UNKNOWN = _ConstUnknown()

# "Gave up" weak type: like gt.WEAK for every check, but `infer-variant` is not reported for it (our typing may be less precise than Godot's).
UNSURE_NAME = "?"
UNSURE = gt.T("variant", UNSURE_NAME, hard=False)


def is_unsure(t):
    return t.kind == "variant" and t.name == UNSURE_NAME


def known(t):
    """True when static checks may rely on the type: hard and not Variant."""
    return t is not None and t.hard and t.kind != "variant"


def is_int_like(t):
    return t.kind == "enum" or (t.kind == "builtin" and t.name in ("int", "Vector2i", "Vector3i", "Vector4i") and not t.meta)


class Local:
    __slots__ = ("name", "kind", "type", "node", "used", "assignments", "has_init", "cv", "line", "col", "static")

    def __init__(self, name, kind, type, node, has_init=True, cv=NOCONST):
        self.name = name
        self.kind = kind            # var const param for bind lambda_param
        self.type = type
        self.node = node
        self.used = 0
        self.assignments = 1 if has_init else 0
        self.has_init = has_init
        self.cv = cv
        self.line = node.line if node is not None else 0
        self.col = node.col if node is not None else 0
        self.static = False


class Scope:
    __slots__ = ("parent", "vars", "fn", "ordered")

    def __init__(self, parent, fn):
        self.parent = parent
        self.vars = {}
        self.fn = fn
        self.ordered = []

    def lookup(self, name):
        s = self
        while s is not None:
            v = s.vars.get(name)
            if v is not None:
                return v
            s = s.parent
        return None

    def declare(self, local):
        self.vars[local.name] = local
        self.ordered.append(local)


class FnCtx:
    """Context of the function/lambda/initializer being analyzed."""
    __slots__ = ("ci", "fn", "static", "ret", "parent", "scope", "is_lambda", "loop", "name", "has_await", "in_init",
                 "returns_seen", "script", "is_const_ctx", "suppress")

    def __init__(self, ci, fn=None, static=False, ret=None, parent=None, is_lambda=False, name=""):
        self.ci = ci
        self.fn = fn
        self.static = static
        self.ret = ret          # declared return T or None (untyped => no checks)
        self.parent = parent
        self.scope = Scope(parent.scope if parent is not None else None, self)
        self.is_lambda = is_lambda
        self.loop = 0
        self.name = name
        self.has_await = False
        self.in_init = False
        self.returns_seen = []
        self.script = ci.script
        self.is_const_ctx = False
        self.suppress = 0

    def push(self):
        self.scope = Scope(self.scope, self)
        return self.scope

    def pop(self):
        self.scope = self.scope.parent


# ---------------------------------------------------------------------------------------------------------------
# Safe wrappers around gdtypes (gdtypes functions raise NotImplementedError until the types worker has filled them in;
# the analyzer then degrades to silence).

def _safe(fn, default, *a, **kw):
    try:
        return fn(*a, **kw)
    except NotImplementedError:
        return default


def t_native_member(cls, name):
    return _safe(gt.native_member, None, cls, name)


def t_builtin_method(base, name):
    return _safe(gt.builtin_method, None, base, name)


def t_member_type(base, name):
    return _safe(gt.member_type, None, base, name)


def t_constructor_sigs(t):
    return _safe(gt.constructor_sigs, None, t)


def t_utility(name):
    return _safe(gt.utility_function, None, name)


def t_global_constant(name):
    return _safe(gt.global_constant, None, name)


def t_compat(target, source, implicit=True):
    return _safe(gt.is_compatible, True, target, source, implicit)


def t_check_assign(target, source, cv=NOCONST):
    return _safe(gt.check_assign, ("unsafe", None), target, source, cv)


def t_binary(op, a, b):
    return _safe(gt.binary_op, UNSURE, op, a, b)


def t_unary(op, a):
    return _safe(gt.unary_op, UNSURE, op, a)


def t_index(base, idx):
    return _safe(gt.index_type, (UNSURE, None), base, idx)


def t_iterate(t):
    return _safe(gt.iterate_type, UNSURE, t)


def t_virtuals(cls):
    return _safe(gt.native_virtuals, {}, cls)


def t_from_api(typestr, enum=None):
    return _safe(gt.from_api_type, UNSURE, typestr, enum)


def t_can_convert(a, b):
    return _safe(gt.can_convert_strict, True, a, b)


def native_is_sub(child, parent):
    if child == parent:
        return True
    if API.cls(child) is None or API.cls(parent) is None:
        return False
    return API.is_subclass(child, parent)


_desc_cache = {}


def descendant_member_names(cls_name):
    """Names of all methods/properties/signals/constants declared in any engine class that is `cls_name` or derives from it."""
    r = _desc_cache.get(cls_name)
    if r is not None:
        return r
    names = set()
    for cn, c in API.classes.items():
        if cn == cls_name or API.is_subclass(cn, cls_name):
            names.update(c.methods.keys())
            names.update(c.members.keys())
            names.update(c.signals.keys())
            names.update(c.constants.keys())
            names.update(c.enums.keys())
    _desc_cache[cls_name] = names
    return names


def type_label(t):
    return gt.type_name(t)


STATIC_FREE_NAMES = set()


def cv_of_t(t):
    """cv of a type that carries a constant (native constants, global constants): value, CONST_UNKNOWN or NOCONST."""
    c = getattr(t, "const", NOCONST)
    if c is NOCONST:
        return NOCONST
    if c is getattr(gt, "OPAQUE", None):
        return CONST_UNKNOWN
    return c

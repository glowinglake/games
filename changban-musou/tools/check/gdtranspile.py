"""gdtranspile: GDScript 4 -> Python source (for gdsim).

    info = ScriptInfo(path, text)                       # parse + class tables
    res = transpile(info, env)                          # env: object with the project hooks, see `Env`
    res.source, res.line_map, res.needs

The generated module defines the Python classes of the script (the main class and inner classes), the helper
`_gd_static_init()` (constants, enums, static vars) and relies on the runtime namespace built by gdsim.py
(`gdsim_rt.py` helpers named `_r_*`, utility functions `_u_*`, engine classes `_e_*`, singletons `_s_*`, global script
classes `_g_*`). Protocol: tools/check/gdrt/OBJ_CONVENTIONS.md (generated classes subclass gdrt.obj.GDObject).

Only the Python standard library is used.
"""
import keyword
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import gdapi  # noqa: E402
from gdast import *  # noqa: F401,F403,E402
from gdparse import parse  # noqa: E402

API = gdapi.load()
NOOPT = bool(os.environ.get("GDSIM_NOOPT"))   # debugging aid: disable the inlining optimizations (differential tests)

# ------------------------------------------------------------------------------------------------------------------
# static type tags
#   str  : "int" "float" "bool" "String" "StringName" "NodePath" "Vector2" ... "Array" "Dictionary" "Callable" "Signal" ... "null" "void"
#   tuple: ("Array", elem) ("Dictionary", k, v) ("N", native_class) ("S", ClassTable) ("MS", ClassTable) ("MN", name)
#          ("MB", builtin_name) ("ME", Member)       (M* = the class / type itself used as a value)
#   None : unknown (Variant)
VALUE_TYPES = {"Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Vector4i", "Rect2", "Rect2i", "AABB", "Plane",
               "Quaternion", "Basis", "Transform2D", "Transform3D", "Projection", "Color"}
VECTOR_LIKE = {"Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Vector4i", "Color", "Quaternion"}
PACKED_ELEM = {"PackedByteArray": "int", "PackedInt32Array": "int", "PackedInt64Array": "int", "PackedFloat32Array": "float",
               "PackedFloat64Array": "float", "PackedStringArray": "String", "PackedVector2Array": "Vector2",
               "PackedVector3Array": "Vector3", "PackedVector4Array": "Vector4", "PackedColorArray": "Color"}
BUILTIN_TYPES = set(API.builtins) - {"Variant"}
BUILTIN_TYPES |= {"int", "float", "bool"}
NUM = ("int", "float")
PYKW = set(keyword.kwlist) | {"None", "True", "False"}
RESERVED_BUILTIN_NAMES = {"len", "int", "float", "str", "bool", "list", "dict", "range", "type", "isinstance", "min", "max",
                          "abs", "id", "object", "super", "tuple", "set", "sorted", "enumerate", "zip", "map", "filter",
                          "sum", "any", "all", "round", "iter", "next", "repr", "hash", "callable", "getattr", "setattr",
                          "hasattr", "bytes", "format", "input", "open", "vars", "dir", "slice", "property",
                          "staticmethod", "classmethod", "print", "chr", "ord", "pow", "divmod", "reversed", "complex",
                          "frozenset", "bin", "hex", "oct", "globals", "locals", "exec", "eval", "compile", "memoryview",
                          "bytearray", "NotImplemented", "Ellipsis", "BaseException", "Exception", "GDError"}
_MANGLE_RE = re.compile(r"^(_r_|_u_|_e_|_s_|_g_|_k\d|_t\d|_C\d|_B\d|_ts\d|_gd_|_pl\d)")


def mangle(name):
    """Python identifier for a GDScript identifier (local variables, parameters, members)."""
    if name in PYKW or name in RESERVED_BUILTIN_NAMES or _MANGLE_RE.match(name) or name.startswith("__"):
        return name + "_"
    return name


def member_py(name):
    """Attribute name used for members (matches gdrt.obj.pyname for keywords)."""
    if name in PYKW or name.startswith("__") or name.startswith("_gd_"):
        return name + "_"
    return name


NOFOLD = object()
INT_MIN = -(1 << 63)
INT_MAX = (1 << 63) - 1


def tbase(t):
    if t is None:
        return None
    return t[0] if isinstance(t, tuple) else t


def is_num(t):
    return t == "int" or t == "float"


def tag_from_api(typestr, enum=None):
    """Type tag for a type string of the class reference XML."""
    if not typestr or typestr in ("Variant", "void"):
        return "void" if typestr == "void" else None
    if typestr.endswith("[]"):
        e = tag_from_api(typestr[:-2])
        return ("Array", e)
    if typestr.startswith("Array["):
        return ("Array", tag_from_api(typestr[6:-1]))
    if typestr.startswith("Dictionary["):
        inner = typestr[11:-1]
        k, _, v = inner.partition(",")
        return ("Dictionary", tag_from_api(k.strip()), tag_from_api(v.strip()))
    if typestr in BUILTIN_TYPES:
        return typestr
    if enum:
        return "int"
    c = API.classes.get(typestr)
    if c is not None:
        return ("N", typestr)
    return None


def elem_tag(t):
    """Element type tag for indexing/iterating a value of tag t (None if unknown)."""
    b = tbase(t)
    if b == "Array":
        return t[1] if isinstance(t, tuple) else None
    if b in PACKED_ELEM:
        return PACKED_ELEM[b]
    if b == "String" or b == "StringName":
        return "String"
    if b in ("Vector2", "Vector3", "Vector4", "Color", "Quaternion"):
        return "float"
    if b in ("Vector2i", "Vector3i", "Vector4i"):
        return "int"
    if b == "Dictionary":
        return t[2] if isinstance(t, tuple) and len(t) > 2 else None
    return None


def builtin_member_tag(tname, member):
    c = API.builtins.get(tname)
    if c is None:
        return None
    m = c.members.get(member)
    if m is not None:
        return tag_from_api(m.type, getattr(m, "enum", None))
    return None


def builtin_method_ret(tname, name):
    c = API.builtins.get(tname)
    if c is None:
        return None, False
    m = c.methods.get(name)
    if m is None:
        return None, False
    return tag_from_api(m.ret, getattr(m, "ret_enum", None)), True


_OPS_CACHE = {}


def builtin_binop_tag(op, ta, tb):
    """Result tag of a builtin operator pair from the class reference; (tag, known)."""
    key = (op, ta, tb)
    r = _OPS_CACHE.get(key)
    if r is not None:
        return r
    res = (None, False)
    c = API.builtins.get(ta)
    if c is not None:
        for o in c.operators:
            if o.name == op and o.left == ta and o.right == tb:
                res = (tag_from_api(o.ret), True)
                break
    _OPS_CACHE[key] = res
    return res


# ------------------------------------------------------------------------------------------------------------------
# class tables

class Member:
    __slots__ = ("kind", "name", "node", "owner", "static", "tagv", "tag_done", "enum_vals", "prop", "ann")

    def __init__(self, kind, name, node, owner, static=False):
        self.kind = kind          # var const func signal enum enum_value class
        self.name = name
        self.node = node
        self.owner = owner
        self.static = static
        self.tagv = None
        self.tag_done = False
        self.enum_vals = None
        self.prop = None          # for vars with accessors: dict(set=Func|None, get=Func|None, setn=name, getn=name)
        self.ann = ()

    @property
    def onready(self):
        return any(a.name == "onready" for a in self.node.ann) if self.kind == "var" else False


class ClassTable:
    def __init__(self, node, outer, script, index):
        self.node = node
        self.outer = outer
        self.script = script
        self.index = index
        self.alias = "_C%d" % index
        self.members = {}
        self.inners = {}
        self.name = node.name or (None if outer is None else "Inner")
        self.base_table = None       # ClassTable of the script base class
        self.native_base = "RefCounted"
        self.base_py = None          # python expression of the base class (set by the generator)
        self.resolved = False
        self.pyname = None

    @property
    def is_main(self):
        return self.outer is None

    def chain(self):
        t = self
        seen = 0
        while t is not None and seen < 64:
            yield t
            t = t.base_table
            seen += 1

    def find(self, name):
        for t in self.chain():
            m = t.members.get(name)
            if m is not None:
                return m
        return None

    def find_outer(self, name):
        """Static things (consts, enums, inner classes) of lexically enclosing classes."""
        o = self.outer
        while o is not None:
            m = o.find(name)
            if m is not None and m.kind in ("const", "enum", "enum_value", "class", "func") and (m.kind != "func" or m.static):
                return m
            o = o.outer
        return None

    def is_subclass_of(self, other):
        return any(t is other for t in self.chain())

    def display(self):
        if self.outer is None:
            return self.name or os.path.basename(self.script.path)
        return "%s.%s" % (self.outer.display(), self.name)

    def __repr__(self):
        return "ClassTable(%s)" % self.display()


class ScriptInfo:
    def __init__(self, path, text):
        self.path = path
        self.text = text
        self.tree, self.parse_diags = parse(text, path)
        self.class_name = self.tree.class_name
        self.tables = []
        self.main = self._build(self.tree, None)
        self.main.name = self.class_name
        self.is_tool = any(a.name == "tool" for a in self.tree.ann)

    def _build(self, node, outer):
        t = ClassTable(node, outer, self, len(self.tables))
        self.tables.append(t)
        for m in node.members:
            if isinstance(m, Var):
                t.members[m.name] = Member("const" if m.is_const else "var", m.name, m, t, bool(m.is_static) or bool(m.is_const))
            elif isinstance(m, Func):
                t.members[m.name] = Member("func", m.name, m, t, bool(m.is_static))
            elif isinstance(m, Sig):
                t.members[m.name] = Member("signal", m.name, m, t)
            elif isinstance(m, Enum):
                mem = Member("enum", m.name or "", m, t, True)
                if m.name:
                    t.members[m.name] = mem
                for it in m.items:
                    v = Member("enum_value", it.name, it, t, True)
                    v.enum_vals = mem
                    if it.name not in t.members:
                        t.members[it.name] = v
            elif isinstance(m, Cls):
                inner = self._build(m, t)
                mem = Member("class", m.name, m, t, True)
                mem.tagv = ("MS", inner)
                mem.tag_done = True
                t.members[m.name] = mem
                t.inners[m.name] = inner
        return t


# ------------------------------------------------------------------------------------------------------------------
class TranspileError(Exception):
    pass


class ModuleResult:
    def __init__(self):
        self.source = ""
        self.line_map = []        # python line (1-based) -> GDScript line
        self.needs = {"globals": set(), "util": set(), "engine": set(), "singletons": set(), "builtins": set()}
        self.deps = []            # script paths that must be loaded before this module is executed (base classes)
        self.class_aliases = {}   # alias -> ClassTable
        self.base_exprs = {}      # "_B<n>" -> ("script", path) | ("engine", name)
        self.tables = []
        self.const_pool = []      # (name, python expr) evaluated after the namespace exists


class LocalVar:
    __slots__ = ("name", "py", "tag", "const", "foldv", "param")

    def __init__(self, name, py, tag, const=False, foldv=NOFOLD, param=False):
        self.name = name
        self.py = py
        self.tag = tag
        self.const = const
        self.foldv = foldv
        self.param = param


class Res:
    """Result of resolving an identifier."""
    __slots__ = ("kind", "py", "tag", "member", "value")

    def __init__(self, kind, py, tag=None, member=None, value=NOFOLD):
        self.kind = kind      # local member static func signal class meta enum value global utility native builtin singleton const
        self.py = py
        self.tag = tag
        self.member = member
        self.value = value


# ------------------------------------------------------------------------------------------------------------------
# base-class resolution (needs the environment to find other scripts)

def resolve_tables(info, env):
    """Fill base_table / native_base of every ClassTable of `info`."""
    for t in info.tables:
        if t.resolved:
            continue
        t.resolved = True
        ext = t.node.ext
        if ext is None:
            t.native_base = "RefCounted"
            continue
        base = None
        names = list(ext.names)
        if ext.path is not None:
            other = env.script_info(env.resolve_path(ext.path, info))
            if other is None:
                raise TranspileError("%s: cannot resolve base class path %r" % (info.path, ext.path))
            base = other.main
        elif names:
            first = names[0]
            found = None
            o = t
            while o is not None:
                cand = o.inners.get(first)
                if cand is not None and cand is not t:
                    found = cand
                    break
                o = o.outer
            if found is not None:
                base = found
                names = names[1:]
            elif API.cls(first) is not None and first not in BUILTIN_TYPES:
                t.native_base = first
                continue
            else:
                other = env.global_class(first)
                if other is None:
                    raise TranspileError("%s: unknown base class %r" % (info.path, first))
                base = other.main
                names = names[1:]
        for n in names:
            nxt = base.inners.get(n)
            if nxt is None:
                raise TranspileError("%s: unknown nested base class %r" % (info.path, n))
            base = nxt
        if base is not None:
            resolve_tables(base.script, env)
            t.base_table = base
            t.native_base = base.native_base


# ------------------------------------------------------------------------------------------------------------------
class Fn:
    """State of the function (or lambda, or initializer) being generated."""

    def __init__(self, kind, table, static=False, parent=None, name="", node=None):
        self.kind = kind
        self.table = table
        self.static = static
        self.parent = parent
        self.name = name
        self.node = node
        self.scopes = [{}]
        self.captures = {}      # py name -> LocalVar of the enclosing function (lambdas only)
        self.ntemp = 0
        self.is_coro = False
        self.accessor_of = None
        self.accessor_names = ()
        self.ret_tag = None
        self.loop_depth = 0
        self.used_names = set()

    def lookup_local(self, name):
        for sc in reversed(self.scopes):
            lv = sc.get(name)
            if lv is not None:
                return lv
        if self.parent is not None:
            lv = self.parent.lookup_local(name)
            if lv is not None:
                cap = LocalVar(lv.name, lv.py, lv.tag, lv.const, lv.foldv)
                self.scopes[0][name] = cap
                self.captures[lv.py] = lv
                return cap
        return None

    def declare(self, name, tag, const=False, foldv=NOFOLD, param=False):
        py = mangle(name)
        lv = LocalVar(name, py, tag, const, foldv, param)
        self.scopes[-1][name] = lv
        self.used_names.add(py)
        return lv

    def temp(self, tag=None):
        self.ntemp += 1
        py = "_t%d" % self.ntemp
        lv = LocalVar("$" + py, py, tag)
        self.scopes[0]["$" + py] = lv
        return lv


class Env:
    """What the generator needs from the project (gdsim.Sim implements it)."""

    def script_info(self, path):
        raise NotImplementedError

    def resolve_path(self, path, from_info):
        raise NotImplementedError

    def global_class(self, name):
        raise NotImplementedError

    def autoload_names(self):
        return {}

    def file_exists(self, path):
        return True


def contains_await(nodes):
    """True if any statement/expression in `nodes` contains `await` outside nested lambdas."""
    stack = list(nodes) if isinstance(nodes, (list, tuple)) else [nodes]
    while stack:
        n = stack.pop()
        if n is None:
            continue
        if isinstance(n, (list, tuple)):
            stack.extend(n)
            continue
        if isinstance(n, AwaitE):
            return True
        if isinstance(n, LambdaE):
            continue
        if isinstance(n, Node):
            for c in n.children():
                stack.append(c)
    return False


_DYN_STRING_NAMES = None


def dyn_names():
    global _DYN_STRING_NAMES
    if _DYN_STRING_NAMES is None:
        try:
            from gdrt import string as _s
            names = set(_s.STRING_METHODS)
        except Exception:
            names = set()
        names |= {"call", "callv", "bind", "bindv", "unbind", "is_valid", "get_method", "get_object", "is_null",
                  "get_argument_count", "get_bound_arguments"}
        names |= {n for n in dir(str) if not n.startswith("_")}
        _DYN_STRING_NAMES = frozenset(names)
    return _DYN_STRING_NAMES


BIN_PY = {"+": "+", "-": "-", "*": "*", "&": "&", "|": "|", "^": "^"}
CMP_PY = {"==": "==", "!=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}
DYN_FN = {"+": "_r_add", "-": "_r_sub", "*": "_r_mul", "/": "_r_div", "%": "_r_mod", "**": "_r_pow", "<<": "_r_shl",
          ">>": "_r_shr", "&": "_r_band", "|": "_r_bor", "^": "_r_bxor", "==": "_r_eq", "!=": "_r_ne", "<": "_r_lt",
          "<=": "_r_le", ">": "_r_gt", ">=": "_r_ge", "in": "_r_in"}


def py_lit(v):
    if v is None:
        return "None"
    if v is True:
        return "True"
    if v is False:
        return "False"
    if isinstance(v, float):
        if v != v:
            return "_r_NAN"
        if v == float("inf"):
            return "_r_INF"
        if v == float("-inf"):
            return "(-_r_INF)"
        r = repr(v)
        return "(%s)" % r if v < 0 or r.startswith("-") else r
    if isinstance(v, int):
        return "(%d)" % v if v < 0 else str(v)
    return repr(v)


class Gen:
    def __init__(self, info, env):
        self.info = info
        self.env = env
        self.res = ModuleResult()
        self.lines = []
        self.ind = 0
        self.cur_line = 1
        self.pre = []
        self.fn = None
        self.memo = {}
        self.kpool = {}
        self.kpool_lines = []
        self.fold_guard = set()
        self.nlambda = 0
        self.tspecs = {}
        self.spec_lines = []
        self.need_globals = self.res.needs["globals"]
        self.in_class_stack = []

    # ---- output
    def emit(self, text, line=None):
        self.lines.append((self.ind, text, line if line is not None else self.cur_line))

    def flush_pre(self):
        if self.pre:
            for rel, text, ln in self.pre:
                self.lines.append((self.ind + rel, text, ln))
            self.pre = []

    # ---- const pool for StringName / NodePath literals
    def kconst(self, kind, value):
        key = (kind, value)
        name = self.kpool.get(key)
        if name is None:
            name = "_k%d" % len(self.kpool)
            self.kpool[key] = name
            self.kpool_lines.append("%s = %s(%r)" % (name, "_r_SN" if kind == "sn" else "_r_NP", value))
        return name

    # ---- types
    def tag_of_typeref(self, tr, table=None):
        if tr is None:
            return None
        table = table or (self.fn.table if self.fn else self.info.main)
        names = tr.names
        first = names[0]
        if first == "void" and len(names) == 1:
            return "void"
        if first == "Variant":
            return None
        if tr.args:
            if first == "Array":
                return ("Array", self.tag_of_typeref(tr.args[0], table))
            if first == "Dictionary" and len(tr.args) == 2:
                return ("Dictionary", self.tag_of_typeref(tr.args[0], table), self.tag_of_typeref(tr.args[1], table))
            return None
        cur = None
        if first in BUILTIN_TYPES and len(names) == 1:
            return first
        m = None
        t = table
        while t is not None and m is None:
            m = t.find(first)
            if m is not None and m.kind not in ("class", "enum", "const"):
                m = None
            if m is None:
                t = t.outer
        if m is not None:
            if m.kind == "class":
                cur = ("S", m.tagv[1])
            elif m.kind == "enum":
                cur = "int"
            elif m.kind == "const":
                tg = self.member_tag(m)
                if isinstance(tg, tuple) and tg[0] == "MS":
                    cur = ("S", tg[1])
        elif API.cls(first) is not None:
            cur = ("N", first)
        elif first in API.globals.enums:
            cur = "int"
        else:
            g = self.env.global_class(first)
            if g is not None:
                cur = ("S", g.main)
        for n in names[1:]:
            if isinstance(cur, tuple) and cur[0] == "S":
                mm = cur[1].find(n)
                if mm is not None and mm.kind == "class":
                    cur = ("S", mm.tagv[1])
                elif mm is not None and mm.kind == "enum":
                    cur = "int"
                else:
                    return None
            elif isinstance(cur, tuple) and cur[0] == "N":
                r = API.find_member(cur[1], n)
                cur = "int" if r and r[0] == "enum" else None
            else:
                return None
        return cur

    def member_tag(self, m):
        if m.tag_done:
            return m.tagv
        m.tag_done = True
        m.tagv = None
        node = m.node
        if m.kind in ("var", "const"):
            saved_fn = self.fn
            owner = m.owner
            try:
                self.fn = Fn("member_init", owner, static=bool(m.static))
                if node.type is not None:
                    m.tagv = self.tag_of_typeref(node.type, owner)
                elif node.init is not None and (node.infer or m.kind == "const"):
                    m.tagv = self.ty(node.init)
                    if m.tagv == "null":
                        m.tagv = None
            finally:
                self.fn = saved_fn
        elif m.kind == "func":
            m.tagv = None
        elif m.kind == "enum":
            m.tagv = ("ME", m)
        elif m.kind == "enum_value":
            m.tagv = "int"
        return m.tagv

    def func_ret_tag(self, m):
        node = m.node
        if node.ret is None:
            return None
        return self.tag_of_typeref(node.ret, m.owner)

    # ---- constant folding
    def fold(self, n):
        if isinstance(n, Lit):
            if n.kind in ("int", "float", "string", "bool"):
                return n.value
            return NOFOLD
        if isinstance(n, Un):
            v = self.fold(n.x)
            if v is NOFOLD:
                return NOFOLD
            if n.op == "-" and type(v) in (int, float):
                return -v
            if n.op == "+" and type(v) in (int, float):
                return v
            if n.op == "not" and type(v) is bool:
                return not v
            if n.op == "~" and type(v) is int:
                return ~v
            return NOFOLD
        if isinstance(n, Bin):
            a = self.fold(n.a)
            if a is NOFOLD:
                return NOFOLD
            b = self.fold(n.b)
            if b is NOFOLD:
                return NOFOLD
            return self.fold_bin(n.op, a, b)
        if isinstance(n, Name):
            lv = self.fn.lookup_local(n.name) if self.fn else None
            if lv is not None:
                return lv.foldv if lv.const else NOFOLD
            r = self.resolve(n.name, quiet=True)
            if r is not None and r.value is not NOFOLD:
                return r.value
            return NOFOLD
        if isinstance(n, Attr):
            r = self.resolve_attr_const(n)
            return r
        return NOFOLD

    def fold_bin(self, op, a, b):
        ta, tb = type(a), type(b)
        num = (ta in (int, float)) and (tb in (int, float))
        try:
            if op == "+":
                if num or (ta is str and tb is str):
                    return a + b
            elif op == "-" and num:
                return a - b
            elif op == "*" and num:
                return a * b
            elif op == "/" and num:
                if ta is int and tb is int:
                    if b == 0:
                        return NOFOLD
                    q = abs(a) // abs(b)
                    return q if (a < 0) == (b < 0) else -q
                if b == 0:
                    return NOFOLD
                return a / b
            elif op == "%" and ta is int and tb is int:
                if b == 0:
                    return NOFOLD
                r = abs(a) % abs(b)
                return -r if a < 0 else r
            elif op == "**" and num:
                if ta is int and tb is int:
                    return NOFOLD if b < 0 or b > 62 else a ** b
                return float(a) ** float(b)
            elif op in ("<<", ">>") and ta is int and tb is int:
                if 0 <= b < 63:
                    r = (a << b) if op == "<<" else (a >> b)
                    if INT_MIN <= r <= INT_MAX:
                        return r
                return NOFOLD
            elif op == "&" and ta is int and tb is int:
                return a & b
            elif op == "|" and ta is int and tb is int:
                return a | b
            elif op == "^" and ta is int and tb is int:
                return a ^ b
            elif op in CMP_PY and (num or (ta is str and tb is str) or (ta is bool and tb is bool)):
                return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
            elif op == "and" and ta is bool and tb is bool:
                return a and b
            elif op == "or" and ta is bool and tb is bool:
                return a or b
        except (OverflowError, ValueError, ZeroDivisionError):
            return NOFOLD
        return NOFOLD

    def const_value_of(self, m):
        """Folded value of a script const/enum value member (NOFOLD if not foldable)."""
        key = id(m)
        if key in self.fold_guard:
            return NOFOLD
        self.fold_guard.add(key)
        gen = self if m.owner.script is self.info else None
        try:
            if m.kind == "const":
                node = m.node
                if node.init is None:
                    return NOFOLD
                saved = self.fn
                try:
                    self.fn = Fn("member_init", m.owner, static=True)
                    if m.owner.script is not self.info:
                        return self._foreign_fold(m)
                    v = self.fold(node.init)
                finally:
                    self.fn = saved
                if v is not NOFOLD and node.type is not None:
                    tg = self.tag_of_typeref(node.type, m.owner)
                    if tg == "float" and type(v) is int:
                        v = float(v)
                return v
            if m.kind == "enum_value":
                return self.enum_value_of(m)
            return NOFOLD
        finally:
            self.fold_guard.discard(key)

    def _foreign_fold(self, m):
        # constants of other scripts: fold with a generator bound to that script (shares the environment)
        g = self.env.fold_gen(m.owner.script)
        return g.const_value_of(m)

    def enum_value_of(self, m):
        """Value of an enum_value member (sequential numbering with explicit values)."""
        en = m.enum_vals
        if en.enum_vals is None:
            vals = {}
            nxt = 0
            ok = True
            saved = self.fn
            self.fn = Fn("member_init", en.owner, static=True)
            try:
                for it in en.node.items:
                    if it.value is not None:
                        v = NOFOLD
                        if en.owner.script is self.info:
                            v = self.fold(it.value)
                        else:
                            v = self.env.fold_gen(en.owner.script).fold_in(en.owner, it.value)
                        if type(v) is not int:
                            ok = False
                            nxt = None
                            vals[it.name] = NOFOLD
                            continue
                        nxt = v
                    if nxt is None:
                        vals[it.name] = NOFOLD
                        continue
                    vals[it.name] = nxt
                    nxt += 1
            finally:
                self.fn = saved
            en.enum_vals = vals
        v = en.enum_vals.get(m.name, NOFOLD)
        return v

    def fold_in(self, table, node):
        saved = self.fn
        self.fn = Fn("member_init", table, static=True)
        try:
            return self.fold(node)
        finally:
            self.fn = saved

    def resolve_attr_const(self, n):
        """Fold `Enum.VALUE`, `Class.CONST`, `Class.Enum.VALUE`, `Node.NATIVE_CONST`."""
        base = n.obj
        # Enum.VALUE / Class.CONST
        tg = self.meta_tag_of(base)
        if tg is None:
            return NOFOLD
        k = tg[0]
        if k == "ME":
            en = tg[1]
            if en.kind == "enum":
                for it in en.node.items:
                    if it.name == n.name:
                        mem = en.owner.members.get(n.name)
                        if mem is not None and mem.kind == "enum_value":
                            return self.const_value_of(mem)
                        # name shadowed by another member: evaluate through a temporary member
                        tmp = Member("enum_value", it.name, it, en.owner, True)
                        tmp.enum_vals = en
                        return self.enum_value_of(tmp)
            return NOFOLD
        if k == "MS":
            m = tg[1].find(n.name)
            if m is not None and m.kind in ("const", "enum_value"):
                return self.const_value_of(m)
            return NOFOLD
        if k == "MN":
            r = API.find_member(tg[1], n.name)
            if r is not None and r[0] == "constant":
                c = r[1]
                try:
                    return int(c.value)
                except (TypeError, ValueError):
                    try:
                        return float(c.value)
                    except (TypeError, ValueError):
                        return NOFOLD
            return NOFOLD
        return NOFOLD

    def meta_tag_of(self, node):
        """Tag ('MS'|'MN'|'MB'|'ME', x) if `node` denotes a type used as a value, else None."""
        if isinstance(node, Name):
            lv = self.fn.lookup_local(node.name) if self.fn else None
            if lv is not None:
                return None
            r = self.resolve(node.name, quiet=True)
            if r is not None and isinstance(r.tag, tuple) and r.tag[0] in ("MS", "MN", "MB", "ME"):
                return r.tag
            return None
        if isinstance(node, Attr):
            t = self.meta_tag_of(node.obj)
            if t is None:
                return None
            if t[0] == "MS":
                m = t[1].find(node.name)
                if m is not None and m.kind in ("class", "enum"):
                    tg = self.member_tag(m)
                    return tg if isinstance(tg, tuple) and tg[0] in ("MS", "ME") else None
                if m is not None and m.kind == "const":
                    tg = self.member_tag(m)
                    return tg if isinstance(tg, tuple) and tg[0] == "MS" else None
            return None
        return None


def _api_const_value(c):
    try:
        return int(c.value)
    except (TypeError, ValueError):
        try:
            return float(c.value)
        except (TypeError, ValueError):
            return NOFOLD


def _tag_of_pyvalue(v):
    t = type(v)
    if t is bool:
        return "bool"
    if t is int:
        return "int"
    if t is float:
        return "float"
    if t is str:
        return "String"
    return None


class GenResolve(Gen):
    """Identifier resolution and static typing."""

    def class_ref(self, table):
        """Python expression for the class object of a ClassTable."""
        if table.script is self.info:
            return table.alias
        if table.is_main and table.script.class_name and self.env.global_class(table.script.class_name) is table.script:
            self.need_globals.add(table.script.class_name)
            return "_g_" + table.script.class_name
        chain = []
        t = table
        while t.outer is not None:
            chain.append(t.name)
            t = t.outer
        chain.reverse()
        key = (t.script.path, tuple(chain))
        d = self.res.needs.setdefault("pl", {})
        for nm, k in d.items():
            if k == key:
                return nm
        nm = "_pl%d" % len(d)
        d[nm] = key
        return nm

    def res_member(self, m, outer_access=False):
        t = m.owner
        k = m.kind
        if k == "var":
            tag = self.member_tag(m)
            fn = self.fn
            attr = member_py(m.name)
            if m.static:
                return Res("static", "%s.%s" % (self.class_ref(t), attr), tag, m)
            if fn.accessor_of == m.name or m.name in fn.accessor_names:
                return Res("member", "self._gd_b_%s" % m.name, tag, m)
            return Res("member", "self.%s" % attr, tag, m)
        if k == "const":
            v = self.const_value_of(m)
            tag = self.member_tag(m)
            if v is not NOFOLD:
                return Res("const", py_lit(v), _tag_of_pyvalue(v) or tag, m, v)
            return Res("static", "%s.%s" % (self.class_ref(t), member_py(m.name)), tag, m)
        if k == "enum_value":
            v = self.const_value_of(m)
            if v is not NOFOLD:
                return Res("const", py_lit(v), "int", m, v)
            return Res("static", "%s.%s" % (self.class_ref(t), member_py(m.name)), "int", m)
        if k == "func":
            return Res("func", "", self.func_ret_tag(m), m)
        if k == "signal":
            return Res("member", "self.%s" % member_py(m.name), "Signal", m)
        if k == "enum":
            return Res("meta", "%s.%s" % (self.class_ref(t), member_py(m.name)), ("ME", m), m)
        if k == "class":
            inner = m.tagv[1]
            return Res("meta", self.class_ref(inner), ("MS", inner), m)
        return None

    def resolve(self, name, quiet=False):
        fn = self.fn
        lv = fn.lookup_local(name)
        if lv is not None:
            return Res("local", lv.py, lv.tag, None, lv.foldv if lv.const else NOFOLD)
        table = fn.table
        m = table.find(name)
        if m is not None:
            return self.res_member(m)
        m = table.find_outer(name)
        if m is not None:
            return self.res_member(m, True)
        r = API.find_member(table.native_base, name)
        if r is not None:
            kind, obj, owner = r
            if kind == "property":
                return Res("member", "self.%s" % member_py(name), tag_from_api(obj.type, getattr(obj, "enum", None)), None)
            if kind == "method":
                return Res("func", "", tag_from_api(obj.ret, getattr(obj, "ret_enum", None)), None, NOFOLD)
            if kind == "signal":
                return Res("member", "self.%s" % member_py(name), "Signal", None)
            if kind == "constant":
                v = _api_const_value(obj)
                if v is not NOFOLD:
                    return Res("const", py_lit(v), _tag_of_pyvalue(v), None, v)
            if kind == "enum":
                return Res("meta", "", ("ME", None), None)
        g = self.env.global_class(name)
        if g is not None:
            self.need_globals.add(name)
            return Res("global", "_g_" + name, ("MS", g.main))
        if name in self.env.autoload_names():
            ai = self.env.autoload_info(name)
            tag = ("S", ai.main) if ai is not None else None
            return Res("autoload", "_r_autoload(%r)" % name, tag)
        if name in API.globals.singletons:
            self.res.needs["singletons"].add(name)
            return Res("singleton", "_s_" + name, ("N", API.globals.singletons[name]))
        if name in BUILTIN_TYPES:
            self.res.needs["builtins"].add(name)
            return Res("meta", name, ("MB", name))
        if API.cls(name) is not None and name not in ("Variant",):
            self.res.needs["engine"].add(name)
            return Res("meta", "_e_" + name, ("MN", name))
        if name in ("PI", "TAU"):
            import math
            v = math.pi if name == "PI" else math.tau
            return Res("const", py_lit(v), "float", None, v)
        if name == "INF":
            return Res("const", "_r_INF", "float", None, NOFOLD)
        if name == "NAN":
            return Res("const", "_r_NAN", "float", None, NOFOLD)
        c = API.globals.constants.get(name)
        if c is not None:
            v = _api_const_value(c)
            if v is not NOFOLD:
                return Res("const", py_lit(v), _tag_of_pyvalue(v), None, v)
        if name in API.globals.enums:
            return Res("meta", "_r_genum(%r)" % name, ("ME", None), None)
        u = API.globals.functions.get(name) or API.gdscript.functions.get(name)
        if u is not None:
            self.res.needs["util"].add(name)
            return Res("utility", "_u_" + name, tag_from_api(u.ret, getattr(u, "ret_enum", None)), None)
        return None

    # ---- static types of expressions (pure; no code generated)
    def ty(self, n):
        k = id(n)
        if k in self.memo:
            return self.memo[k]
        self.memo[k] = None  # recursion guard
        t = self._ty(n)
        self.memo[k] = t
        return t

    def _ty(self, n):
        if isinstance(n, Lit):
            return {"int": "int", "float": "float", "string": "String", "bool": "bool", "null": "null",
                    "sname": "StringName", "npath": "NodePath"}[n.kind]
        if isinstance(n, Name):
            r = self.resolve(n.name, quiet=True)
            return r.tag if r is not None else None
        if isinstance(n, SelfE):
            t = self.fn.table
            return ("S", t)
        if isinstance(n, Attr):
            return self.ty_attr(n)
        if isinstance(n, Call):
            return self.ty_call(n)
        if isinstance(n, Index):
            return elem_tag(self.ty(n.obj))
        if isinstance(n, Un):
            if n.op == "not":
                return "bool"
            t = self.ty(n.x)
            if n.op in ("-", "+") and (is_num(t) or tbase(t) in VECTOR_LIKE):
                return t
            if n.op == "~" and t == "int":
                return "int"
            return None
        if isinstance(n, Bin):
            return self.ty_bin(n.op, self.ty(n.a), self.ty(n.b))
        if isinstance(n, (IsE,)):
            return "bool"
        if isinstance(n, Cast):
            return self.tag_of_typeref(n.type)
        if isinstance(n, Tern):
            a, b = self.ty(n.a), self.ty(n.b)
            return a if a == b else None
        if isinstance(n, ArrayE):
            return "Array"
        if isinstance(n, DictE):
            return "Dictionary"
        if isinstance(n, LambdaE):
            return "Callable"
        if isinstance(n, GetNodeE):
            return ("N", "Node")
        if isinstance(n, PreloadE):
            if isinstance(n.path, Lit) and isinstance(n.path.value, str) and n.path.value.endswith(".gd"):
                info = self.env.script_info(self.env.resolve_path(n.path.value, self.info))
                if info is not None:
                    return ("MS", info.main)
            return None
        return None

    def ty_bin(self, op, ta, tb):
        if op in ("and", "or", "in", "==", "!=", "<", "<=", ">", ">="):
            return "bool"
        if ta == "int" and tb == "int":
            if op in ("+", "-", "*", "/", "%", "**", "<<", ">>", "&", "|", "^"):
                return "int"
        if is_num(ta) and is_num(tb):
            if op in ("+", "-", "*", "/", "**"):
                return "float"
            return None
        if ta == "String" and tb == "String" and op == "+":
            return "String"
        if ta == "String" and op == "%":
            return "String"
        a, b = tbase(ta), tbase(tb)
        if a in BUILTIN_TYPES and b in BUILTIN_TYPES:
            r, known = builtin_binop_tag(op, a, b)
            if known:
                if a == "Array" and b == "Array" and op == "+":
                    return ta if ta == tb else "Array"
                return r
        return None

    def ty_attr(self, n):
        base = n.obj
        mt = self.meta_tag_of(base)
        if mt is not None:
            k = mt[0]
            if k == "MS":
                m = mt[1].find(n.name)
                if m is None:
                    return None
                if m.kind == "var" and m.static:
                    return self.member_tag(m)
                if m.kind == "const":
                    v = self.const_value_of(m)
                    return _tag_of_pyvalue(v) if v is not NOFOLD else self.member_tag(m)
                if m.kind == "enum_value":
                    return "int"
                if m.kind in ("enum", "class"):
                    return self.member_tag(m)
                return None
            if k == "ME":
                return "int"
            if k == "MN":
                r = API.find_member(mt[1], n.name)
                if r and r[0] == "constant":
                    return _tag_of_pyvalue(_api_const_value(r[1])) or "int"
                if r and r[0] == "property":
                    return tag_from_api(r[1].type)
                return None
            if k == "MB":
                c = API.builtins.get(mt[1])
                cn = c.constants.get(n.name) if c else None
                if cn is not None:
                    return tag_from_api(cn.type) or mt[1]
                return None
            return None
        t = self.ty(base)
        b = tbase(t)
        if b in VALUE_TYPES:
            return builtin_member_tag(b, n.name)
        if b == "Dictionary":
            return t[2] if isinstance(t, tuple) and len(t) > 2 else None
        if b == "S":
            tab = t[1]
            m = tab.find(n.name)
            if m is not None:
                if m.kind == "var":
                    return self.member_tag(m)
                if m.kind == "signal":
                    return "Signal"
                if m.kind == "const":
                    v = self.const_value_of(m)
                    return _tag_of_pyvalue(v) if v is not NOFOLD else self.member_tag(m)
                if m.kind == "func":
                    return "Callable"
                return None
            r = API.find_member(tab.native_base, n.name)
        elif b == "N":
            r = API.find_member(t[1], n.name)
        else:
            return None
        if r is None:
            return None
        if r[0] == "property":
            return tag_from_api(r[1].type, getattr(r[1], "enum", None))
        if r[0] == "signal":
            return "Signal"
        if r[0] == "method":
            return "Callable"
        if r[0] == "constant":
            return _tag_of_pyvalue(_api_const_value(r[1])) or "int"
        return None

    def ty_call(self, n):
        fn = n.fn
        if isinstance(fn, SuperE):
            t = self.fn.table
            if fn.name:
                bt = t.base_table
                if bt is not None:
                    m = bt.find(fn.name)
                    if m is not None and m.kind == "func":
                        return self.func_ret_tag(m)
                r = API.find_member(t.native_base, fn.name)
                if r and r[0] == "method":
                    return tag_from_api(r[1].ret, getattr(r[1], "ret_enum", None))
            return None
        if isinstance(fn, Name):
            if self.fn.lookup_local(fn.name) is not None:
                return None
            r = self.resolve(fn.name, quiet=True)
            if r is None:
                return None
            if r.kind == "func":
                return r.tag
            if r.kind == "utility":
                if fn.name in ("int", "float", "bool"):
                    return fn.name
                return r.tag
            if r.kind == "meta" and isinstance(r.tag, tuple) and r.tag[0] == "MB":
                b = r.tag[1]
                if b == "Array" and len(n.args) == 4:
                    return None
                return b
            return None
        if isinstance(fn, Attr):
            name = fn.name
            mt = self.meta_tag_of(fn.obj)
            if mt is not None:
                if mt[0] == "MS":
                    if name == "new":
                        return ("S", mt[1])
                    m = mt[1].find(name)
                    if m is not None and m.kind == "func":
                        return self.func_ret_tag(m)
                    return None
                if mt[0] == "MN":
                    if name == "new":
                        return ("N", mt[1])
                    r = API.find_member(mt[1], name)
                    if r and r[0] == "method":
                        return tag_from_api(r[1].ret, getattr(r[1], "ret_enum", None))
                    return None
                if mt[0] == "MB":
                    t, known = builtin_method_ret(mt[1], name)
                    return t if known else None
                return None
            # singleton / global value receivers
            t = self.ty(fn.obj)
            b = tbase(t)
            if b == "Array" and isinstance(t, tuple):
                if name in ("pop_back", "pop_front", "front", "back", "pick_random", "min", "max", "pop_at"):
                    return t[1]
                if name in ("duplicate", "slice", "filter"):
                    return t
            if b == "Dictionary" and isinstance(t, tuple) and len(t) > 2:
                if name == "keys":
                    return ("Array", t[1])
                if name == "values":
                    return ("Array", t[2])
            if b in BUILTIN_TYPES:
                r, known = builtin_method_ret(b, name)
                return r if known else None
            if b == "S":
                tab = t[1]
                m = tab.find(name)
                if m is not None:
                    return self.func_ret_tag(m) if m.kind == "func" else None
                r = API.find_member(tab.native_base, name)
            elif b == "N":
                r = API.find_member(t[1], name)
            else:
                return None
            if r and r[0] == "method":
                return tag_from_api(r[1].ret, getattr(r[1], "ret_enum", None))
            return None
        return None


class GenExpr(GenResolve):
    """Expression code generation."""

    def ex(self, n, want=None):
        m = getattr(self, "x_" + type(n).__name__, None)
        if m is None:
            raise TranspileError("%s:%d: unsupported expression %s" % (self.info.path, n.line, type(n).__name__))
        self.cur_line = n.line or self.cur_line
        return m(n, want)

    def exs(self, nodes, wants=None):
        out = []
        for i, a in enumerate(nodes):
            out.append(self.ex(a, wants[i] if wants and i < len(wants) else None))
        return out

    # ---- literals
    def x_Lit(self, n, want=None):
        k = n.kind
        if k == "sname":
            return self.kconst("sn", n.value)
        if k == "npath":
            return self.kconst("np", n.value)
        if k == "float" and want == "float":
            return py_lit(float(n.value))
        return py_lit(n.value)

    def x_SelfE(self, n, want=None):
        return "self"

    def x_Name(self, n, want=None):
        r = self.resolve(n.name)
        if r is None:
            return "_r_undef(%r)" % n.name
        k = r.kind
        if k == "local":
            if r.value is not NOFOLD:
                return py_lit(r.value)
            return r.py
        if k == "func":
            m = r.member
            if m is not None and (m.static or self.fn.static):
                return "_r_mcs(%s.%s)" % (self.class_ref(m.owner), member_py(n.name))
            return "_r_mc(self, %r)" % n.name
        if k == "utility":
            return "_r_mcs(%s)" % r.py
        if k == "meta" and not r.py:
            return "None"
        if k == "const" and r.value is not NOFOLD:
            return py_lit(r.value)
        return r.py

    def x_Attr(self, n, want=None):
        v = self.resolve_attr_const(n)
        if v is not NOFOLD:
            return py_lit(v)
        base = n.obj
        py = member_py(n.name)
        mt = self.meta_tag_of(base)
        if mt is not None:
            k = mt[0]
            if k == "MS":
                ref = self.class_ref(mt[1])
                m = mt[1].find(n.name)
                if m is not None and m.kind == "func":
                    return "_r_mcs(%s.%s)" % (ref, py)
                return "%s.%s" % (ref, py)
            if k == "MN":
                r = API.find_member(mt[1], n.name)
                if r and r[0] == "method":
                    self.res.needs["engine"].add(mt[1])
                    return "_r_mcs(_e_%s.%s)" % (mt[1], py)
                self.res.needs["engine"].add(mt[1])
                return "_e_%s.%s" % (mt[1], py)
            if k == "MB":
                return "%s.%s" % (self.ex(base), py)
            if k == "ME":
                return "%s.%s" % (self.ex(base), py)
        # global singleton / value receivers
        recv = self.ex(base)
        rt = self.ty(base)
        b = tbase(rt)
        if b == "Dictionary":
            return "%s[%r]" % (recv, n.name)
        if b in VALUE_TYPES or b in BUILTIN_TYPES:
            return "%s.%s" % (recv, py)
        if b == "S":
            m = rt[1].find(n.name)
            if m is not None and m.kind == "func":
                return "_r_mc(%s, %r)" % (recv, n.name)
            if m is None:
                r = API.find_member(rt[1].native_base, n.name)
                if r and r[0] == "method":
                    return "_r_mc(%s, %r)" % (recv, n.name)
            return "%s.%s" % (recv, py)
        if b == "N":
            r = API.find_member(rt[1], n.name)
            if r and r[0] == "method":
                return "_r_mc(%s, %r)" % (recv, n.name)
            return "%s.%s" % (recv, py)
        if py != n.name:
            return "_r_ga2(%s, %r, %r)" % (recv, n.name, py)
        return "_r_ga(%s, %r)" % (recv, n.name)

    def x_Index(self, n, want=None):
        return "%s[%s]" % (self.ex(n.obj), self.ex(n.index))

    # ---- operators
    def truth_code(self, code, t):
        if t == "bool":
            return code
        if t == "int" or t == "float":
            return "(%s != 0)" % code
        if t == "null":
            return "False"
        if t == "String":
            return "(%s != '')" % code
        if tbase(t) in ("Array", "Dictionary") or tbase(t) in PACKED_ELEM:
            return "_r_bool(%s)" % code
        return "_r_truth(%s)" % code

    def truth(self, n):
        if isinstance(n, Bin) and n.op in ("and", "or"):
            return "(%s %s %s)" % (self.truth(n.a), n.op, self.truth(n.b))
        if isinstance(n, Un) and n.op == "not":
            return "(not %s)" % self.truth(n.x)
        fv = self.fold(n)
        if fv is not NOFOLD and isinstance(fv, bool):
            return "True" if fv else "False"
        return self.truth_code(self.ex(n), self.ty(n))

    def x_Un(self, n, want=None):
        fv = self.fold(n)
        if fv is not NOFOLD:
            return py_lit(fv)
        if n.op == "not":
            return "(not %s)" % self.truth(n.x)
        t = self.ty(n.x)
        c = self.ex(n.x)
        if n.op == "-":
            if is_num(t) or tbase(t) in VECTOR_LIKE or tbase(t) in VALUE_TYPES:
                return "(-%s)" % c
            return "_r_neg(%s)" % c
        if n.op == "+":
            return c if is_num(t) else "_r_pos(%s)" % c
        if n.op == "~":
            return "(~%s)" % c if t == "int" else "_r_bnot(%s)" % c
        raise TranspileError("bad unary operator %s" % n.op)

    def x_Bin(self, n, want=None):
        op = n.op
        if op in ("and", "or"):
            return "(%s %s %s)" % (self.truth(n.a), op, self.truth(n.b))
        fv = self.fold(n)
        if fv is not NOFOLD:
            return py_lit(fv)
        if op in ("==", "!="):
            if isinstance(n.b, Lit) and n.b.kind == "null":
                return "(%s %s None)" % (self.ex(n.a), "is" if op == "==" else "is not")
            if isinstance(n.a, Lit) and n.a.kind == "null":
                return "(%s %s None)" % (self.ex(n.b), "is" if op == "==" else "is not")
        ta, tb = self.ty(n.a), self.ty(n.b)
        a = self.ex(n.a)
        b = self.ex(n.b)
        return self.binop(op, a, ta, b, tb, n)

    def binop(self, op, a, ta, b, tb, node=None):
        if op in CMP_PY:
            direct = False
            if is_num(ta) and is_num(tb):
                direct = True
            elif ta == tb and ta in ("String", "bool", "StringName", "NodePath") and ta is not None:
                direct = True
            elif {ta, tb} == {"String", "StringName"}:
                direct = True
            elif op in ("==", "!=") and ta == tb and (ta in VALUE_TYPES):
                direct = True
            if direct:
                return "(%s %s %s)" % (a, CMP_PY[op], b)
            return "%s(%s, %s)" % (DYN_FN[op], a, b)
        if op == "/":
            if ta == "int" and tb == "int":
                return "_r_idiv(%s, %s)" % (a, b)
            if is_num(ta) and is_num(tb):
                if self.is_nonzero_lit(b):
                    return "(%s / %s)" % (a, b)
                if not NOOPT and _SIMPLE_CODE.match(b):
                    return "(%s / %s if %s else _r_fdiv(%s, %s))" % (a, b, b, a, b)
                return "_r_fdiv(%s, %s)" % (a, b)
            if self.builtin_pair(op, ta, tb):
                return "(%s / %s)" % (a, b)
            return "_r_div(%s, %s)" % (a, b)
        if op == "%":
            if ta == "int" and tb == "int":
                return "_r_imod(%s, %s)" % (a, b)
            if ta == "String":
                return "_r_fmt(%s, %s)" % (a, b)
            if self.builtin_pair(op, ta, tb):
                return "(%s %% %s)" % (a, b)
            return "_r_mod(%s, %s)" % (a, b)
        if op in ("**", "<<", ">>"):
            return "%s(%s, %s)" % (DYN_FN[op], a, b)
        if op in ("&", "|", "^"):
            if ta == "int" and tb == "int":
                return "(%s %s %s)" % (a, op, b)
            return "%s(%s, %s)" % (DYN_FN[op], a, b)
        if op in ("+", "-", "*"):
            if is_num(ta) and is_num(tb):
                return "(%s %s %s)" % (a, op, b)
            if op == "+" and ta == "String" and tb == "String":
                return "(%s + %s)" % (a, b)
            if self.builtin_pair(op, ta, tb):
                return "(%s %s %s)" % (a, op, b)
            return "%s(%s, %s)" % (DYN_FN[op], a, b)
        if op == "in":
            return "_r_in(%s, %s)" % (a, b)
        raise TranspileError("unsupported operator %s" % op)

    def builtin_pair(self, op, ta, tb):
        a, b = tbase(ta), tbase(tb)
        if a is None or b is None:
            return False
        if a not in BUILTIN_TYPES or b not in BUILTIN_TYPES:
            return False
        if a in ("int", "float", "bool", "String", "StringName", "NodePath", "Callable", "Signal", "RID", "Dictionary"):
            if not (a in NUM and b in VALUE_TYPES):
                return False
        if a == "Array" and b == "Array":
            return op == "+"
        _, known = builtin_binop_tag(op, a, b)
        return known

    @staticmethod
    def is_nonzero_lit(code):
        try:
            return float(code.strip("()")) != 0.0
        except ValueError:
            return False

    def x_Tern(self, n, want=None):
        return "(%s if %s else %s)" % (self.ex(n.a, want), self.truth(n.cond), self.ex(n.b, want))

    # ---- type tests and casts
    def type_value_expr(self, tr):
        """Python expression for the class/type name used by `is` / `as`."""
        tg = self.tag_of_typeref(tr)
        if isinstance(tg, tuple):
            if tg[0] == "S":
                return self.class_ref(tg[1])
            if tg[0] == "N":
                self.res.needs["engine"].add(tg[1])
                return "_e_" + tg[1]
            if tg[0] in ("Array", "Dictionary"):
                return repr(tg[0])
        if isinstance(tg, str):
            return repr(tg)
        name = ".".join(tr.names)
        return "_r_undef(%r)" % name

    def x_IsE(self, n, want=None):
        return "_r_is(%s, %s)" % (self.ex(n.x), self.type_value_expr(n.type))

    def x_Cast(self, n, want=None):
        tg = self.tag_of_typeref(n.type)
        c = self.ex(n.x)
        st = self.ty(n.x)
        if tg == "float":
            return c if st == "float" else "_r_to_float(%s)" % c
        if tg == "int":
            return c if st == "int" else "_r_to_int(%s)" % c
        return "_r_cast(%s, %s)" % (c, self.type_value_expr(n.type))

    # ---- collections
    def spec_expr(self, tag):
        """Python expression of a typed-container element spec for tag (None for Variant)."""
        if tag is None:
            return "None"
        key = repr(tag) if not isinstance(tag, tuple) or tag[0] not in ("S",) else ("S", id(tag[1]))
        nm = self.tspecs.get(key)
        if nm is not None:
            return nm
        nm = "_ts%d" % len(self.tspecs)
        self.tspecs[key] = nm
        if isinstance(tag, tuple) and tag[0] == "S":
            self.spec_lines.append("%s = _r_spec_script(lambda: %s, %r)" % (nm, self.class_ref(tag[1]), tag[1].display()))
        elif isinstance(tag, tuple) and tag[0] == "N":
            self.spec_lines.append("%s = _r_spec_native(%r)" % (nm, tag[1]))
        elif isinstance(tag, tuple):
            self.spec_lines.append("%s = _r_spec_builtin(%r)" % (nm, tag[0]))
        else:
            self.spec_lines.append("%s = _r_spec_builtin(%r)" % (nm, tag))
        return nm

    def x_ArrayE(self, n, want=None):
        items = [self.ex(i) for i in n.items]
        if isinstance(want, tuple) and want[0] == "Array" and want[1] is not None:
            return "_r_tarr(%s, [%s])" % (self.spec_expr(want[1]), ", ".join(items))
        if not items:
            return "Array()"
        return "Array([%s])" % ", ".join(items)

    def x_DictE(self, n, want=None):
        pairs = ["%s: %s" % (self.ex(k), self.ex(v)) for k, v in n.items]
        if isinstance(want, tuple) and want[0] == "Dictionary" and len(want) > 2 and (want[1] is not None or want[2] is not None):
            return "_r_tdict(%s, %s, {%s})" % (self.spec_expr(want[1]), self.spec_expr(want[2]), ", ".join(pairs))
        if not pairs:
            return "Dictionary()"
        return "Dictionary({%s})" % ", ".join(pairs)

    # ---- misc expressions
    def x_AwaitE(self, n, want=None):
        if self.fn is None or not self.fn.is_coro:
            raise TranspileError("%s:%d: await outside a coroutine" % (self.info.path, n.line))
        return "(yield _r_await(%s))" % self.ex(n.x)

    def x_GetNodeE(self, n, want=None):
        return "self.get_node(%r)" % n.path

    def x_PreloadE(self, n, want=None):
        if not (isinstance(n.path, Lit) and isinstance(n.path.value, str)):
            raise TranspileError("%s:%d: preload needs a constant string path" % (self.info.path, n.line))
        p = self.env.resolve_path(n.path.value, self.info)
        return "_r_preload(%r)" % p

    def x_Assign(self, n, want=None):
        raise TranspileError("%s:%d: assignment inside an expression" % (self.info.path, n.line))

    def x_LambdaE(self, n, want=None):
        fnode = n.fn
        outer = self.fn
        child = Fn("lambda", outer.table, static=outer.static, parent=outer, name="<lambda>", node=fnode)
        child.is_coro = contains_await(fnode.body)
        child.accessor_of = outer.accessor_of
        child.accessor_names = outer.accessor_names
        self.nlambda += 1
        lname = "_lam%d" % self.nlambda
        saved = (self.fn, self.lines, self.ind, self.pre, self.cur_line)
        self.fn = child
        self.lines = []
        self.ind = 1
        self.pre = []
        try:
            params, pro = self.param_list(fnode, child)
            for l in pro:
                self.emit(l, fnode.line)
            self.stmts(fnode.body)
            if not self.lines:
                self.emit("pass")
            body_lines = list(self.lines)
        finally:
            self.fn, self.lines, self.ind, self.pre, self.cur_line = saved
        caps = ["%s=%s" % (py, py) for py in child.captures]
        if caps:
            params = params + (["*"] if not any(p.startswith("*") for p in params) else []) + caps
        gen = "_gd_co_" + lname if child.is_coro else lname
        block = [(0, "def %s(%s):" % (gen, ", ".join(params)), fnode.line)]
        for ind, text, ln in body_lines:
            block.append((ind, text, ln))
        if child.is_coro:
            block.append((0, "%s = _r_coro(%s)" % (lname, gen), fnode.line))
        self.pre.extend(block)
        return "_r_L(%s)" % lname


UTIL_VARIADIC_STR = {"str"}
_SIMPLE_CODE = re.compile(r"^\(?-?[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*(\[[A-Za-z0-9_.]*\])?\)?$")


class GenCall(GenExpr):
    """Calls."""

    def arg_wants(self, m):
        if m is None or m.kind != "func":
            return None
        return [self.tag_of_typeref(p.type, m.owner) if p.type is not None else None for p in m.node.params]

    def args_code(self, args, wants=None):
        return ", ".join(self.exs(args, wants))

    def x_Call(self, n, want=None):
        f = n.fn
        self.cur_line = n.line or self.cur_line
        if isinstance(f, SuperE):
            return self.call_super(n)
        if isinstance(f, Name):
            return self.call_name(n)
        return self.call_attr(n)

    def call_super(self, n):
        f = n.fn
        t = self.fn.table
        fname = f.name or self.fn.name
        args = self.args_code(n.args)
        pyn = member_py(fname)
        sep = ", " if args else ""
        bt = t.base_table
        if bt is not None:
            m = bt.find(fname)
            if m is not None and m.kind == "func" and not m.static:
                return "%s.%s(self%s%s)" % (self.class_ref(m.owner), pyn, sep, args)
            if m is not None and m.kind == "func":
                return "%s.%s(%s)" % (self.class_ref(m.owner), pyn, args)
            self.res.needs["engine"].add(t.native_base)
            return "_r_supcall(_e_%s, %r, self%s%s)" % (t.native_base, pyn, sep, args)
        self.res.needs["engine"].add(t.native_base)
        return "_r_supcall(_e_%s, %r, self%s%s)" % (t.native_base, pyn, sep, args)

    def call_name(self, n):
        name = n.fn.name
        lv = self.fn.lookup_local(name)
        if lv is not None:
            # GDScript does not allow calling a variable directly; Godot reports "Function not found in base self".
            return "_r_undef_fn(%r)" % name
        r = self.resolve(name)
        if r is None:
            return "_r_undef_fn(%r)" % name
        k = r.kind
        if k == "func":
            m = r.member
            if m is not None:
                args = self.args_code(n.args, self.arg_wants(m))
                if m.static or self.fn.static:
                    return "%s.%s(%s)" % (self.class_ref(m.owner), member_py(name), args)
                return "self.%s(%s)" % (member_py(name), args)
            return "self.%s(%s)" % (member_py(name), self.args_code(n.args))
        if k == "utility":
            return self.call_utility(name, n, r)
        if k == "meta" and isinstance(r.tag, tuple) and r.tag[0] == "MB":
            return self.call_builtin_ctor(r.tag[1], n)
        if k in ("member", "static"):
            # a Callable stored in a variable is called with .call(); direct call is an error in GDScript
            return "_r_undef_fn(%r)" % name
        return "_r_undef_fn(%r)" % name

    def call_builtin_ctor(self, b, n):
        args = n.args
        if b == "int":
            if len(args) == 1:
                t = self.ty(args[0])
                c = self.ex(args[0])
                if t == "int":
                    return c
                if t == "float":
                    return ("_r_ci(%s)" if NOOPT else "_r_int(%s)") % c
                return "_r_to_int(%s)" % c
            return "_r_to_int(%s)" % self.args_code(args)
        if b == "float":
            if len(args) == 1:
                t = self.ty(args[0])
                c = self.ex(args[0])
                if t == "float":
                    return c
                if t == "int":
                    return "_r_float(%s)" % c
                return "_r_to_float(%s)" % c
            return "_r_to_float(%s)" % self.args_code(args)
        if b == "bool":
            return "_r_to_bool(%s)" % self.args_code(args)
        if b == "String":
            return "_r_to_str(%s)" % self.args_code(args) if args else "''"
        if b == "StringName":
            return "_r_SN(%s)" % self.args_code(args)
        if b == "NodePath":
            return "_r_NP(%s)" % self.args_code(args)
        if b == "Array":
            if len(args) == 0:
                return "Array()"
            return "_r_array_ctor(%s)" % self.args_code(args)
        if b == "Dictionary":
            if len(args) == 0:
                return "Dictionary()"
            return "_r_dict_ctor(%s)" % self.args_code(args)
        if b == "Callable":
            return "_r_Callable(%s)" % self.args_code(args)
        if b == "Signal":
            return "_r_Signal(%s)" % self.args_code(args)
        if b == "RID":
            return "_r_RID(%s)" % self.args_code(args)
        self.res.needs["builtins"].add(b)
        return "%s(%s)" % (b, self.args_code(args))

    def call_utility(self, name, n, r):
        args = n.args
        if name == "str":
            if len(args) == 1:
                return "_r_to_str(%s)" % self.ex(args[0])
            return "_u_str(%s)" % self.args_code(args)
        if name == "load":
            return "_u_load(%s)" % self.args_code(args)
        if name == "preload":
            raise TranspileError("preload is parsed as an expression")
        if name in ("print", "prints", "printt", "printraw", "print_rich", "push_error", "push_warning", "printerr", "print_debug"):
            return "_u_%s(%s)" % (name, self.args_code(args))
        u = API.globals.functions.get(name)
        if u is not None and not u.vararg:
            codes = []
            tags = []
            for i, a in enumerate(args):
                c = self.ex(a)
                t = self.ty(a)
                if i < len(u.args) and u.args[i].type == "float":
                    c = self.coerce(c, t, "float") if t == "int" else c
                    t = "float" if t == "int" else t
                codes.append(c)
                tags.append(t)
            simple = all(_SIMPLE_CODE.match(c) or self.is_nonzero_lit(c) or c.replace(".", "", 1).strip("()-").isdigit() for c in codes)
            allf = all(t == "float" for t in tags)
            if allf and simple and not NOOPT:
                if name == "maxf" and len(codes) == 2:
                    return "(%s if %s > %s else %s)" % (codes[0], codes[0], codes[1], codes[1])
                if name == "minf" and len(codes) == 2:
                    return "(%s if %s < %s else %s)" % (codes[0], codes[0], codes[1], codes[1])
                if name == "clampf" and len(codes) == 3:
                    x, lo, hi = codes
                    return "(%s if %s < %s else (%s if %s > %s else %s))" % (lo, x, lo, hi, x, hi, x)
                if name == "absf" and len(codes) == 1:
                    return "_r_abs(%s)" % codes[0]
            return "%s(%s)" % (r.py, ", ".join(codes))
        if name == "len" and len(args) == 1:
            t = self.ty(args[0])
            if tbase(t) in ("Array", "Dictionary", "String") or tbase(t) in PACKED_ELEM:
                return "len(%s)" % self.ex(args[0]) if False else "_r_len(%s)" % self.ex(args[0])
        return "%s(%s)" % (r.py, self.args_code(args))

    def call_attr(self, n):
        f = n.fn
        obj = f.obj
        name = f.name
        pyn = member_py(name)
        mt = self.meta_tag_of(obj)
        if mt is not None:
            k = mt[0]
            if k == "MS":
                ref = self.class_ref(mt[1])
                m = mt[1].find(name)
                if name == "new" and m is None:
                    return "%s.new(%s)" % (ref, self.args_code(n.args))
                return "%s.%s(%s)" % (ref, pyn, self.args_code(n.args, self.arg_wants(m)))
            if k == "MN":
                self.res.needs["engine"].add(mt[1])
                if name == "new":
                    a = self.args_code(n.args)
                    return "_r_newn(_e_%s%s%s)" % (mt[1], ", " if a else "", a)
                return "_e_%s.%s(%s)" % (mt[1], pyn, self.args_code(n.args))
            if k == "MB":
                b = mt[1]
                if b == "String":
                    return "_r_SSTATIC[%r](%s)" % (name, self.args_code(n.args))
                self.res.needs["builtins"].add(b)
                return "%s.%s(%s)" % (b, pyn, self.args_code(n.args))
            # enums: Enum.keys() etc.
        recv = self.ex(obj)
        rt = self.ty(obj)
        b = tbase(rt)
        wants = None
        if b == "S":
            wants = self.arg_wants(rt[1].find(name))
        args = self.args_code(n.args, wants)
        sep = ", " if args else ""
        if b in ("String", "StringName"):
            return "_r_scall(%s, %r%s%s)" % (recv, name, sep, args)
        if b == "NodePath":
            return "_r_cm(%s, %r%s%s)" % (recv, name, sep, args)
        if b in ("int", "float", "bool"):
            return "_r_cm(%s, %r%s%s)" % (recv, name, sep, args)
        if isinstance(obj, SelfE) or b in ("S", "N") or b in BUILTIN_TYPES or b == "ME":
            if b == "Dictionary" and name in ("size",):
                return "%s.%s(%s)" % (recv, pyn, args)
            return "%s.%s(%s)" % (recv, pyn, args)
        if name in dyn_names():
            return "_r_cm(%s, %r%s%s)" % (recv, name, sep, args)
        return "%s.%s(%s)" % (recv, pyn, args)


def py_lit(v):  # noqa: F811  (redefined with NaN/inf handling above; kept for Gen helpers defined before)
    if v is None:
        return "None"
    if v is True:
        return "True"
    if v is False:
        return "False"
    if isinstance(v, float):
        if v != v:
            return "_r_NAN"
        if v == float("inf"):
            return "_r_INF"
        if v == float("-inf"):
            return "(-_r_INF)"
        r = repr(v)
        return "(%s)" % r if r.startswith("-") else r
    if isinstance(v, int):
        return "(%d)" % v if v < 0 else str(v)
    return repr(v)


DEFAULTS = {"int": "0", "float": "0.0", "bool": "False", "String": "''", "StringName": "_r_SN('')", "NodePath": "_r_NP('')"}


class GenStmt(GenCall):
    """Statements."""

    # ---- helpers
    def default_for_tag(self, tag):
        b = tbase(tag)
        if b in DEFAULTS:
            return DEFAULTS[b]
        if b == "Array":
            if isinstance(tag, tuple) and tag[1] is not None:
                return "_r_tarr(%s, [])" % self.spec_expr(tag[1])
            return "Array()"
        if b == "Dictionary":
            if isinstance(tag, tuple) and len(tag) > 2 and (tag[1] is not None or tag[2] is not None):
                return "_r_tdict(%s, %s, {})" % (self.spec_expr(tag[1]), self.spec_expr(tag[2]))
            return "Dictionary()"
        if b in ("Callable", "Signal", "RID"):
            return "_r_%s()" % b
        if b in BUILTIN_TYPES:
            self.res.needs["builtins"].add(b)
            return "%s()" % b
        return "None"

    def coerce(self, code, src, dst):
        d = tbase(dst)
        if d == "float":
            if src == "float":
                return code
            if src == "int":
                try:
                    return py_lit(float(int(code.strip("()"))))
                except ValueError:
                    return "_r_float(%s)" % code
            if src is None:
                return "_r_cf(%s)" % code
            return code
        if d == "int":
            if src == "float" or src is None:
                return "_r_ci(%s)" % code
            return code
        if d == "Array" and isinstance(dst, tuple) and dst[1] is not None:
            if isinstance(src, tuple) and src[0] == "Array" and src[1] == dst[1]:
                return code
            if code.startswith("_r_tarr(") or code.startswith("Array(["):
                return code
            return "_r_ta(%s, %s)" % (code, self.spec_expr(dst[1]))
        return code

    def body(self, nodes):
        self.ind += 1
        n0 = len(self.lines)
        self.fn.scopes.append({})
        try:
            self.stmts(nodes)
        finally:
            self.fn.scopes.pop()
        if len(self.lines) == n0:
            self.emit("pass")
        self.ind -= 1

    def stmts(self, nodes):
        for st in nodes:
            self.stmt(st)

    def stmt(self, st):
        self.cur_line = st.line or self.cur_line
        m = getattr(self, "s_" + type(st).__name__)
        m(st)

    def out(self, text, line=None):
        self.flush_pre()
        self.emit(text, line)

    # ---- simple statements
    def s_Pass(self, st):
        self.out("pass")

    def s_Breakpoint(self, st):
        self.out("pass")

    def s_Break(self, st):
        self.out("break")

    def s_Continue(self, st):
        self.out("continue")

    def s_Assert(self, st):
        c = self.truth(st.cond)
        msg = self.ex(st.msg) if st.msg is not None else "None"
        self.out("if not %s: _r_assert(%s)" % (c, msg))

    def s_Return(self, st):
        if st.x is None:
            self.out("return")
            return
        rt = self.fn.ret_tag
        code = self.ex(st.x, rt)
        if rt is not None and rt != "void":
            code = self.coerce(code, self.ty(st.x), rt)
        self.out("return %s" % code)

    def s_ExprS(self, st):
        x = st.x
        if isinstance(x, Assign):
            self.assign_stmt(x)
            return
        code = self.ex(x)
        self.out(code)

    def s_VarS(self, st):
        fn = self.fn
        tag = self.tag_of_typeref(st.type) if st.type is not None else None
        if st.init is not None:
            if st.infer:
                tag = self.ty(st.init)
                if tag in ("null", "void"):
                    tag = None
            code = self.ex(st.init, tag)
            if st.type is not None or st.infer:
                code = self.coerce(code, self.ty(st.init), tag)
        else:
            code = self.default_for_tag(tag) if (st.type is not None) else "None"
        foldv = NOFOLD
        if st.is_const and st.init is not None:
            foldv = self.fold(st.init)
            if foldv is not NOFOLD and tag == "float" and type(foldv) is int:
                foldv = float(foldv)
            if tag is None and foldv is not NOFOLD:
                tag = _tag_of_pyvalue(foldv)
        lv = fn.declare(st.name, tag, const=st.is_const and foldv is not NOFOLD, foldv=foldv)
        self.out("%s = %s" % (lv.py, code))

    # ---- assignment
    def simple_node(self, n):
        if isinstance(n, (Name, SelfE, Lit)):
            return True
        if isinstance(n, Attr):
            return self.simple_node(n.obj)
        if isinstance(n, Index):
            return self.simple_node(n.obj) and self.simple_node(n.index)
        return False

    def hoist(self, n):
        """Return an equivalent node whose sub-expressions are side-effect free (impure ones go to temps)."""
        if self.simple_node(n):
            return n
        if isinstance(n, Attr):
            return Attr(self.hoist_value(n.obj), n.name, line=n.line, col=n.col)
        if isinstance(n, Index):
            return Index(self.hoist_value(n.obj), self.hoist_value(n.index), line=n.line, col=n.col)
        return n

    def hoist_value(self, n):
        if self.simple_node(n):
            return n
        if isinstance(n, (Attr, Index)) and (isinstance(n, Index) or not isinstance(n.obj, (Call, AwaitE))):
            h = self.hoist(n)
            if self.simple_node(h):
                return h
        t = self.ty(n)
        code = self.ex(n)
        lv = self.fn.temp(t)
        self.out("%s = %s" % (lv.py, code))
        nm = Name(lv.name, line=n.line, col=n.col)
        self.memo[id(nm)] = t
        return nm

    def assign_stmt(self, a):
        tgt = a.target
        op = a.op
        if op == "=":
            ttag = self.ty(tgt)
            val = self.ex(a.value, ttag)
            val = self.coerce(val, self.ty(a.value), ttag)
            self.assign_to(tgt, val)
            return
        bop = op[:-1]
        tgt = self.hoist(tgt)
        ttag = self.ty(tgt)
        rt = self.ty(a.value)
        rhs = self.ex(a.value)
        if bop in ("+", "-", "*") and is_num(ttag) and is_num(rt) and (ttag == "float" or rt == "int") and self.aug_ok(tgt):
            self.out("%s %s= %s" % (self.ex(tgt), bop, rhs))
            return
        cur = self.ex(tgt)
        new = self.binop(bop, cur, ttag, rhs, rt)
        rtag = self.ty_bin(bop, ttag, rt)
        new = self.coerce(new, rtag, ttag)
        self.assign_to(tgt, new)

    def aug_ok(self, tgt):
        if isinstance(tgt, Name):
            r = self.resolve(tgt.name)
            return r is not None and r.kind in ("local", "member", "static")
        if isinstance(tgt, Attr):
            if self.meta_tag_of(tgt.obj) is not None:
                return False
            return tbase(self.ty(tgt.obj)) in ("S", "N")
        if isinstance(tgt, Index):
            b = tbase(self.ty(tgt.obj))
            return b in ("Array", "Dictionary") or b in PACKED_ELEM
        return False

    def assign_to(self, t, val):
        self.flush_pre()
        if isinstance(t, Name):
            r = self.resolve(t.name)
            if r is None or r.kind not in ("local", "member", "static"):
                self.out("_r_undef(%r)" % t.name)
                return
            self.out("%s = %s" % (r.py, val))
        elif isinstance(t, Attr):
            self.assign_attr(t, val)
        elif isinstance(t, Index):
            self.assign_index(t, val)
        else:
            raise TranspileError("%s:%d: invalid assignment target" % (self.info.path, t.line))

    def lvalue_ok(self, n):
        return isinstance(n, (Name, Attr, Index))

    def assign_attr(self, t, val):
        obj = t.obj
        py = member_py(t.name)
        mt = self.meta_tag_of(obj)
        if mt is not None:
            if mt[0] == "MS":
                self.out("%s.%s = %s" % (self.class_ref(mt[1]), py, val))
                return
            self.out("%s.%s = %s" % (self.ex(obj), py, val))
            return
        rt = self.ty(obj)
        b = tbase(rt)
        recv = self.ex(obj)
        if b in VALUE_TYPES:
            self.assign_to(obj, "%s._with(%r, %s)" % (recv, t.name, val))
            return
        if b == "Dictionary":
            self.out("%s[%r] = %s" % (recv, t.name, val))
            return
        if isinstance(obj, SelfE) or b in ("S", "N"):
            self.out("%s.%s = %s" % (recv, py, val))
            return
        expr = "_r_with(%s, %r, %s)" % (recv, t.name, val)
        if self.lvalue_ok(obj) and self.simple_node(obj):
            self.assign_to(obj, expr)
        else:
            self.out(expr)

    def assign_index(self, t, val):
        obj = t.obj
        bt = self.ty(obj)
        b = tbase(bt)
        recv = self.ex(obj)
        idx = self.ex(t.index)
        if b in VALUE_TYPES:
            self.assign_to(obj, "%s._setitem(%s, %s)" % (recv, idx, val))
            return
        if b in ("Array", "Dictionary") or b in PACKED_ELEM:
            self.out("%s[%s] = %s" % (recv, idx, val))
            return
        expr = "_r_setitem(%s, %s, %s)" % (recv, idx, val)
        if self.lvalue_ok(obj) and self.simple_node(obj):
            self.assign_to(obj, expr)
        else:
            self.out(expr)

    # ---- control flow
    def s_If(self, st):
        cond = self.truth(st.cond)
        self.out("if %s:" % cond)
        self.body(st.body)
        self.else_part(st.orelse)

    def else_part(self, orelse):
        if not orelse:
            return
        if len(orelse) == 1 and isinstance(orelse[0], If) and orelse[0].is_elif:
            el = orelse[0]
            self.cur_line = el.line
            saved_pre = self.pre
            self.pre = []
            cond = self.truth(el.cond)
            if not self.pre:
                self.pre = saved_pre
                self.emit("elif %s:" % cond)
                self.body(el.body)
                self.else_part(el.orelse)
                return
            pre = self.pre
            self.pre = saved_pre
            self.emit("else:")
            self.ind += 1
            self.pre = pre
            self.flush_pre()
            self.emit("if %s:" % cond)
            self.body(el.body)
            self.else_part(el.orelse)
            self.ind -= 1
            return
        self.emit("else:")
        self.body(orelse)

    def s_While(self, st):
        saved_pre = self.pre
        self.pre = []
        cond = self.truth(st.cond)
        if self.pre:
            pre = self.pre
            self.pre = saved_pre
            self.out("while True:")
            self.ind += 1
            self.pre = pre
            self.flush_pre()
            self.emit("if not %s: break" % cond)
            self.ind -= 1
        else:
            self.pre = saved_pre
            self.out("while %s:" % cond)
        self.fn.loop_depth += 1
        self.body(st.body)
        self.fn.loop_depth -= 1

    def s_For(self, st):
        fn = self.fn
        it = st.iter
        vtag = self.tag_of_typeref(st.vtype) if st.vtype is not None else None
        iter_code = None
        elem = None
        if isinstance(it, Call) and isinstance(it.fn, Name) and it.fn.name == "range" and fn.lookup_local("range") is None \
                and self.table_find("range") is None:
            if not NOOPT and it.args and all(self.ty(a) == "int" for a in it.args) and len(it.args) <= 3 and not (
                    len(it.args) == 3 and self.fold(it.args[2]) in (0, NOFOLD) and self.fold(it.args[2]) == 0):
                iter_code = "_r_range(%s)" % self.args_code(it.args)
            else:
                iter_code = "_r_gdrange(%s)" % self.args_code(it.args)
            elem = "int"
        else:
            code = self.ex(it)
            tg = self.ty(it)
            b = tbase(tg)
            if b == "int":
                iter_code = "_r_range(%s)" % code
                elem = "int"
            elif b == "Array" or b in PACKED_ELEM or b in ("String", "StringName"):
                iter_code = code
                elem = elem_tag(tg)
            elif b == "Dictionary":
                iter_code = "list(%s)" % code
                elem = tg[1] if isinstance(tg, tuple) and len(tg) > 1 else None
            else:
                iter_code = "_r_iter(%s)" % code
        if vtag is not None:
            elem = vtag
        fn.scopes.append({})
        lv = fn.declare(st.var, elem)
        self.out("for %s in %s:" % (lv.py, iter_code))
        fn.loop_depth += 1
        self.body(st.body)
        fn.loop_depth -= 1
        fn.scopes.pop()

    def table_find(self, name):
        return self.fn.table.find(name)

    # ---- match
    def s_Match(self, st):
        subj_t = self.ty(st.subject)
        self.cur_match_subject = st.subject
        code = self.ex(st.subject)
        tmp = self.fn.temp(subj_t)
        self.out("%s = %s" % (tmp.py, code))
        first = True
        n_emitted = 0
        for br in st.branches:
            self.fn.scopes.append({})
            tests = [self.pattern_test(p, tmp.py) for p in br.patterns]
            test = tests[0] if len(tests) == 1 else "(%s)" % " or ".join(tests)
            if br.guard is not None:
                test = "(%s and %s)" % (test, self.truth(br.guard))
            self.cur_line = br.line
            self.flush_pre()
            self.emit(("if %s:" if first else "elif %s:") % test, br.line)
            first = False
            n_emitted += 1
            self.ind += 1
            n0 = len(self.lines)
            self.stmts(br.body)
            if len(self.lines) == n0:
                self.emit("pass")
            self.ind -= 1
            self.fn.scopes.pop()

    def pattern_test(self, p, s):
        if isinstance(p, PWild):
            return "True"
        if isinstance(p, PBind):
            lv = self.fn.declare(p.name, None)
            return "(((%s := %s),) is not None)" % (lv.py, s)
        if isinstance(p, PLit):
            fv = self.fold(p.x)
            st = self.ty(self.cur_match_subject) if getattr(self, "cur_match_subject", None) is not None else None
            if not NOOPT and fv is not NOFOLD and ((type(fv) is int and st == "int") or (type(fv) is str and st == "String")):
                return "(%s == %s)" % (s, py_lit(fv))
            return "_r_meq(%s, %s)" % (s, self.ex(p.x))
        if isinstance(p, PArr):
            items = p.items
            rest_i = next((i for i, x in enumerate(items) if isinstance(x, PRest)), None)
            conds = ["_r_isarr(%s)" % s]
            if rest_i is None:
                conds.append("len(%s) == %d" % (s, len(items)))
                pairs = [(i, "%s[%d]" % (s, i), x) for i, x in enumerate(items)]
            else:
                before = items[:rest_i]
                after = items[rest_i + 1:]
                conds.append("len(%s) >= %d" % (s, len(before) + len(after)))
                pairs = [(i, "%s[%d]" % (s, i), x) for i, x in enumerate(before)]
                pairs += [(i, "%s[%d]" % (s, -(len(after) - i)), x) for i, x in enumerate(after)]
            for i, sub, x in pairs:
                if isinstance(x, PWild):
                    continue
                t = self.fn.temp(None)
                conds.append("(((%s := %s),) is not None)" % (t.py, sub))
                conds.append(self.pattern_test(x, t.py))
            return "(%s)" % " and ".join(conds)
        if isinstance(p, PDict):
            conds = ["_r_isdict(%s)" % s]
            has_rest = any(k is None for k, v in p.items)
            keys = [(k, v) for k, v in p.items if k is not None]
            if not has_rest:
                conds.append("len(%s) == %d" % (s, len(keys)))
            for k, v in keys:
                kc = self.ex(k)
                conds.append("_r_has(%s, %s)" % (s, kc))
                if v is not None:
                    t = self.fn.temp(None)
                    conds.append("(((%s := %s[%s]),) is not None)" % (t.py, s, kc))
                    conds.append(self.pattern_test(v, t.py))
            return "(%s)" % " and ".join(conds)
        if isinstance(p, PRest):
            return "True"
        raise TranspileError("%s:%d: unsupported pattern" % (self.info.path, p.line))


class Generator(GenStmt):
    """Module level: functions, classes, static init."""

    # ---- parameters
    def default_is_simple(self, d):
        if isinstance(d, Lit):
            return True
        if isinstance(d, Un) and d.op in ("-", "+") and isinstance(d.x, Lit):
            return True
        if self.fold(d) is not NOFOLD:
            return True
        if isinstance(d, Attr):
            mt = self.meta_tag_of(d.obj)
            if mt is not None and mt[0] in ("MB", "ME", "MS", "MN"):
                return True
        if isinstance(d, Name):
            r = self.resolve(d.name, quiet=True)
            if r is not None and r.kind in ("const",):
                return True
        return False

    def param_list(self, fnode, fnctx):
        params, pro = [], []
        for p in fnode.params:
            tag = self.tag_of_typeref(p.type, fnctx.table) if p.type is not None else None
            if p.infer and p.default is not None:
                tag = self.ty(p.default)
            lv = fnctx.declare(p.name, tag, param=True)
            if p.default is None:
                params.append(lv.py)
            else:
                dcode = self.ex(p.default, tag)
                dcode = self.coerce(dcode, self.ty(p.default), tag)
                if self.default_is_simple(p.default):
                    params.append("%s=%s" % (lv.py, dcode))
                else:
                    params.append("%s=_r_UNSET" % lv.py)
                    pro.append("if %s is _r_UNSET: %s = %s" % (lv.py, lv.py, dcode))
            if tag == "float":
                pro.append("if %s.__class__ is int: %s = _r_float(%s)" % (lv.py, lv.py, lv.py))
        if fnode.rest is not None:
            lv = fnctx.declare(fnode.rest.name, "Array", param=True)
            params.append("*" + lv.py)
            pro.append("%s = Array(%s)" % (lv.py, lv.py))
        return params, pro

    # ---- functions
    def gen_func(self, fnode, table, static, accessor_of=None, accessor_names=()):
        name = member_py(fnode.name)
        fn = Fn("method", table, static=static, name=fnode.name, node=fnode)
        fn.is_coro = bool(fnode.body) and contains_await(fnode.body)
        fn.ret_tag = self.tag_of_typeref(fnode.ret, table) if fnode.ret is not None else None
        fn.accessor_of = accessor_of
        fn.accessor_names = accessor_names
        saved = self.fn
        self.fn = fn
        self.cur_line = fnode.line
        try:
            params, pro = self.param_list(fnode, fn)
            allp = params if static else ["self"] + params
            pyfn = "_gd_co_" + name if fn.is_coro else name
            if static and not fn.is_coro:
                self.emit("@staticmethod", fnode.line)
            self.emit("def %s(%s):" % (pyfn, ", ".join(allp)), fnode.line)
            self.ind += 1
            n0 = len(self.lines)
            for l in pro:
                self.emit(l, fnode.line)
            if fnode.body:
                self.stmts(fnode.body)
            if len(self.lines) == n0:
                self.emit("pass")
            if fn.is_coro and not any("yield" in t for _, t, _ in self.lines[n0:]):
                self.emit("return None; yield", fnode.line)  # keep it a generator
            self.ind -= 1
            if fn.is_coro:
                if static:
                    self.emit("%s = staticmethod(_r_coro(%s))" % (name, pyfn), fnode.line)
                else:
                    self.emit("%s = _r_coro(%s)" % (name, pyfn), fnode.line)
        finally:
            self.fn = saved

    # ---- class
    def base_expr(self, t):
        if t.base_table is None:
            self.res.needs["engine"].add(t.native_base)
            return "_e_" + t.native_base
        b = t.base_table
        if b.script is self.info:
            if b.outer is t.outer and b.outer is not None:
                return b.pyname
            raise TranspileError("%s: inner class %s extends a non-sibling inner class" % (self.info.path, t.display()))
        if b.script.path not in self.res.deps:
            self.res.deps.append(b.script.path)
        return self.class_ref(b)

    def sort_inners(self, table):
        inners = list(table.inners.values())
        out, seen = [], set()

        def visit(c):
            if id(c) in seen:
                return
            seen.add(id(c))
            b = c.base_table
            if b is not None and b in inners:
                visit(b)
            out.append(c)
        for c in inners:
            visit(c)
        return out

    def prop_info(self, table):
        """name -> dict for vars with accessors (inline code or setget pointers)."""
        props = {}
        for m in table.node.members:
            if isinstance(m, Var) and not m.is_const and (m.getter or m.setter or m.getter_name or m.setter_name):
                props[m.name] = m
        return props

    def gen_class(self, t):
        node = t.node
        base = self.base_expr(t)
        t.pyname = mangle(t.name or "_Main") if t.name else "_Main"
        if not t.is_main and t.name:
            t.pyname = t.name if t.name not in PYKW else t.name + "_"
        self.res.class_aliases[t.alias] = t
        self.emit("class %s(%s):" % (t.pyname, base), node.line)
        self.ind += 1
        path = self.info.path
        chain = []
        o = t
        while o.outer is not None:
            chain.append(o.name)
            o = o.outer
        chain.reverse()
        self.emit("_gd_path = %r" % (path + ("::" + ".".join(chain) if chain else "")), node.line)
        self.emit("_gd_name = %r" % (t.name or ""), node.line)
        sigs = {}
        for m in node.members:
            if isinstance(m, Sig):
                sigs[m.name] = len(m.params)
        self.emit("_gd_signals = %r" % sigs, node.line)
        props = self.prop_info(t)
        acc_funcs = {}   # accessor function name -> var names (setget pointer style)
        for vn, v in props.items():
            for fname in (v.setter_name, v.getter_name):
                if fname:
                    acc_funcs.setdefault(fname, set()).add(vn)
        # inline constants and enums
        for m in node.members:
            if isinstance(m, Var) and m.is_const:
                mem = t.members.get(m.name)
                v = self.const_value_of(mem) if mem is not None and mem.node is m else NOFOLD
                if v is not NOFOLD:
                    self.emit("%s = %s" % (member_py(m.name), py_lit(v)), m.line)
            elif isinstance(m, Enum):
                self.gen_enum_inline(t, m)
        # methods
        for m in node.members:
            if isinstance(m, Func):
                self.gen_func(m, t, bool(m.is_static), accessor_names=tuple(acc_funcs.get(m.name, ())))
        self.gen_init_members(t, props)
        self.gen_onready(t)
        self.gen_properties(t, props)
        # signals referenced as class attributes are created lazily by GDObject.__getattr__
        for c in self.sort_inners(t):
            self.gen_class(c)
        self.ind -= 1

    def gen_enum_inline(self, t, m):
        vals = []
        ok = True
        for it in m.items:
            mem = t.members.get(it.name)
            if mem is None or mem.kind != "enum_value" or mem.node is not it:
                tmp = Member("enum_value", it.name, it, t, True)
                tmp.enum_vals = t.members.get(m.name) if m.name else None
                if tmp.enum_vals is None:
                    en = Member("enum", "", m, t, True)
                    tmp.enum_vals = en
                mem = tmp
            v = self.enum_value_of(mem)
            if type(v) is not int:
                ok = False
                break
            vals.append((it.name, v))
        if not ok:
            return
        for nm, v in vals:
            if m.name is None or t.members.get(nm) is not None:
                self.emit("%s = %d" % (member_py(nm), v), m.line)
        if m.name:
            self.emit("%s = _r_enum(%r, {%s})" % (member_py(m.name), m.name, ", ".join("%r: %d" % kv for kv in vals)), m.line)

    def gen_init_members(self, t, props):
        node = t.node
        fn = Fn("member_init", t, static=False, name="_gd_init_members")
        saved = self.fn
        self.fn = fn
        self.emit("def _gd_init_members(self):", node.line)
        self.ind += 1
        self.emit("%s._gd_init_members(self)" % self.super_ref(t), node.line)
        try:
            for m in node.members:
                if not isinstance(m, Var) or m.is_const or m.is_static:
                    continue
                if any(a.name == "onready" for a in m.ann):
                    continue
                self.gen_var_init(t, m, props)
        finally:
            self.fn = saved
        self.ind -= 1

    def super_ref(self, t):
        if t.base_table is not None:
            return self.class_ref(t.base_table)
        self.res.needs["engine"].add(t.native_base)
        return "_e_" + t.native_base

    def gen_var_init(self, t, m, props):
        mem = t.members.get(m.name)
        self.cur_line = m.line
        tag = self.member_tag(mem) if mem is not None and mem.node is m else None
        if m.init is not None:
            code = self.ex(m.init, tag)
            if m.type is not None or m.infer:
                code = self.coerce(code, self.ty(m.init), tag)
        else:
            code = self.default_for_tag(tag) if (m.type is not None) else "None"
        self.flush_pre()
        target = "self._gd_b_%s" % m.name if m.name in props else "self.%s" % member_py(m.name)
        self.emit("%s = %s" % (target, code), m.line)

    def gen_onready(self, t):
        node = t.node
        vs = [m for m in node.members if isinstance(m, Var) and not m.is_const and not m.is_static and any(a.name == "onready" for a in m.ann)]
        if not vs:
            return
        fn = Fn("member_init", t, static=False, name="_gd_onready")
        saved = self.fn
        self.fn = fn
        props = self.prop_info(t)
        self.emit("def _gd_onready(self):", node.line)
        self.ind += 1
        self.emit("_r_supcall(%s, '_gd_onready', self)" % self.super_ref(t), node.line)
        try:
            for m in vs:
                self.gen_var_init(t, m, props)
        finally:
            self.fn = saved
        self.ind -= 1

    def gen_properties(self, t, props):
        for name, v in props.items():
            py = member_py(name)
            line = v.line
            backing = "self._gd_b_%s" % name
            getter = "_gd_get_%s" % name
            setter = "_gd_set_%s" % name
            # getter
            if v.getter is not None:
                self.gen_accessor(v.getter, t, v, getter, is_setter=False)
            elif v.getter_name:
                self.emit("def %s(self):" % getter, line)
                self.emit("    return self.%s()" % member_py(v.getter_name), line)
            else:
                self.emit("def %s(self):" % getter, line)
                self.emit("    return %s" % backing, line)
            if v.setter is not None:
                self.gen_accessor(v.setter, t, v, setter, is_setter=True)
            elif v.setter_name:
                self.emit("def %s(self, value):" % setter, line)
                self.emit("    self.%s(value)" % member_py(v.setter_name), line)
            else:
                self.emit("def %s(self, value):" % setter, line)
                self.emit("    %s = value" % backing, line)
            self.emit("%s = property(%s, %s)" % (py, getter, setter), line)

    def gen_accessor(self, fnode, t, v, pyname, is_setter):
        fn = Fn("accessor", t, static=bool(v.is_static), name=pyname, node=fnode)
        fn.accessor_of = v.name
        fn.ret_tag = self.tag_of_typeref(v.type, t) if v.type is not None else None
        saved = self.fn
        self.fn = fn
        self.cur_line = fnode.line
        try:
            params, pro = self.param_list(fnode, fn)
            self.emit("def %s(%s):" % (pyname, ", ".join(["self"] + params)), fnode.line)
            self.ind += 1
            n0 = len(self.lines)
            for l in pro:
                self.emit(l, fnode.line)
            if is_setter and fnode.params and fn.ret_tag is None:
                pass
            self.stmts(fnode.body or [])
            if len(self.lines) == n0:
                self.emit("pass")
            self.ind -= 1
        finally:
            self.fn = saved

    # ---- module
    def generate(self):
        info = self.info
        resolve_tables(info, self.env)
        body_start = len(self.lines)
        main = info.main
        self.gen_class(main)
        self.ind = 0
        for t in info.tables:
            if t.outer is None:
                self.emit("%s = %s" % (t.alias, t.pyname), t.node.line)
        # inner aliases (outer first)
        order = [t for t in info.tables if t.outer is not None]
        for t in order:
            chain = []
            o = t
            while o.outer is not None:
                chain.append(member_py(o.name))
                o = o.outer
            chain.reverse()
            self.emit("%s = %s.%s" % (t.alias, o.alias, ".".join(chain)), t.node.line)
        self.gen_static_init()
        res = self.res
        header = []
        header.extend(self.kpool_lines)
        header.extend(self.spec_lines)
        lines = []
        gdl = []
        for text in header:
            lines.append(text)
            gdl.append(1)
        for ind, text, ln in self.lines:
            lines.append("    " * ind + text)
            gdl.append(ln)
        res.source = "\n".join(lines) + "\n"
        res.line_map = [0] + gdl
        res.tables = info.tables
        return res

    def gen_static_init(self):
        info = self.info
        self.ind = 0
        fn_lines_start = len(self.lines)
        self.emit("def _gd_static_init():", 1)
        self.ind = 1
        n0 = len(self.lines)
        saved = self.fn
        try:
            for t in info.tables:
                self.fn = Fn("static_init", t, static=True, name="_gd_static_init")
                for m in t.node.members:
                    self.cur_line = m.line
                    if isinstance(m, Var) and m.is_const:
                        mem = t.members.get(m.name)
                        if mem is not None and mem.node is m and self.const_value_of(mem) is not NOFOLD:
                            continue
                        tag = self.member_tag(mem) if mem is not None and mem.node is m else None
                        code = self.ex(m.init, tag) if m.init is not None else "None"
                        if m.type is not None:
                            code = self.coerce(code, self.ty(m.init), tag)
                        self.flush_pre()
                        if isinstance(m.init, (ArrayE, DictE)):
                            code = "_r_ro(%s)" % code
                        self.emit("%s.%s = %s" % (t.alias, member_py(m.name), code), m.line)
                    elif isinstance(m, Var) and m.is_static:
                        mem = t.members.get(m.name)
                        tag = self.member_tag(mem) if mem is not None and mem.node is m else None
                        if m.init is not None:
                            code = self.ex(m.init, tag)
                            if m.type is not None or m.infer:
                                code = self.coerce(code, self.ty(m.init), tag)
                        else:
                            code = self.default_for_tag(tag) if m.type is not None else "None"
                        self.flush_pre()
                        target = "%s._gd_b_%s" % (t.alias, m.name) if (m.getter or m.setter) else "%s.%s" % (t.alias, member_py(m.name))
                        self.emit("%s = %s" % (target, code), m.line)
                    elif isinstance(m, Enum):
                        self.gen_enum_static(t, m)
                if t.members.get("_static_init") is not None and t.members["_static_init"].kind == "func":
                    self.emit("%s._static_init()" % t.alias, t.node.line)
        finally:
            self.fn = saved
        if len(self.lines) == n0:
            self.emit("pass")
        self.ind = 0

    def gen_enum_static(self, t, m):
        # only enums that were not emitted inline (values not foldable)
        ok = True
        for it in m.items:
            mem = t.members.get(it.name)
            tmp = mem if (mem is not None and mem.kind == "enum_value" and mem.node is it) else None
            if tmp is None:
                tmp = Member("enum_value", it.name, it, t, True)
                tmp.enum_vals = t.members.get(m.name) if m.name else Member("enum", "", m, t, True)
            if type(self.enum_value_of(tmp)) is not int:
                ok = False
        if ok:
            return
        items = []
        for it in m.items:
            items.append("(%r, %s)" % (it.name, self.ex(it.value) if it.value is not None else "None"))
        self.flush_pre()
        self.emit("_r_enum_dyn(%s, %r, [%s], %r)" % (t.alias, m.name or "", ", ".join(items), [i.name for i in m.items]), m.line)


def transpile(info, env):
    g = Generator(info, env)
    return g.generate()

"""AST node classes of the GDScript 4 parser (gdparse.py). Plain classes with __slots__.

Every node has `line` and `col` (1-based). Expression nodes also have `t`, a slot that the analyzer fills with the
inferred type (a gdtypes.T object) and, for constants, `cv` (the constant value or NOTCONST).
"""


class Node:
    __slots__ = ("line", "col")
    _fields: tuple = ()

    def __repr__(self):
        return "%s(%s)" % (type(self).__name__, ", ".join("%s=%r" % (f, getattr(self, f, None)) for f in self._fields))

    def children(self):
        for f in self._fields:
            v = getattr(self, f, None)
            if isinstance(v, Node):
                yield v
            elif isinstance(v, (list, tuple)):
                for x in v:
                    if isinstance(x, Node):
                        yield x
                    elif isinstance(x, (list, tuple)):
                        for y in x:
                            if isinstance(y, Node):
                                yield y


def _mk(name, fields, extra=(), base=Node):
    fields = tuple(fields.split()) if isinstance(fields, str) else tuple(fields)
    extra = tuple(extra.split()) if isinstance(extra, str) else tuple(extra)
    slots = fields + extra
    ns = {"__slots__": slots, "_fields": fields}

    def __init__(self, *args, line=0, col=0, **kw):
        self.line = line
        self.col = col
        for f, a in zip(fields, args):
            setattr(self, f, a)
        for f in fields[len(args):]:
            setattr(self, f, kw.pop(f, None))
        for f in extra:
            setattr(self, f, kw.pop(f, None))
        if kw:
            raise TypeError("unknown fields for %s: %s" % (name, list(kw)))

    ns["__init__"] = __init__
    cls = type(name, (base,), ns)
    return cls


class Expr(Node):
    __slots__ = ("t", "cv")


def _mke(name, fields, extra=()):
    return _mk(name, fields, extra, base=Expr)


# ---- expressions
Lit = _mke("Lit", "value kind")  # kind: int float string bool null sname npath
Name = _mke("Name", "name", "ref")  # identifier; analyzer sets .ref (a Symbol)
SelfE = _mke("SelfE", "")
Attr = _mke("Attr", "obj name", "ref")
Index = _mke("Index", "obj index")
Call = _mke("Call", "fn args", "ref")  # fn: Name | Attr | SuperE
SuperE = _mke("SuperE", "name")  # super.name(...) or super(...) when name is None
Un = _mke("Un", "op x")  # op: - + ~ not
Bin = _mke("Bin", "op a b")
IsE = _mke("IsE", "x type")
Cast = _mke("Cast", "x type")
Tern = _mke("Tern", "a cond b")  # a if cond else b
Assign = _mke("Assign", "target op value")
ArrayE = _mke("ArrayE", "items")
DictE = _mke("DictE", "items", "lua")  # items: list of (key_expr, value_expr)
LambdaE = _mke("LambdaE", "fn")
AwaitE = _mke("AwaitE", "x")
GetNodeE = _mke("GetNodeE", "path dollar")
PreloadE = _mke("PreloadE", "path")
# ---- types
TypeRef = _mk("TypeRef", "names args")  # names: ["Foo", "Bar"] for Foo.Bar; args: [TypeRef] for Array[int]
# ---- statements
ExprS = _mk("ExprS", "x", "ann")
VarS = _mk("VarS", "name type init infer is_const", "ann sym")  # local var / const
If = _mk("If", "cond body orelse", "ann is_elif")
While = _mk("While", "cond body", "ann")
For = _mk("For", "var vtype iter body", "ann sym")
Match = _mk("Match", "subject branches", "ann")
Branch = _mk("Branch", "patterns guard body")
Return = _mk("Return", "x", "ann")
Break = _mk("Break", "", "ann")
Continue = _mk("Continue", "", "ann")
Pass = _mk("Pass", "", "ann")
Breakpoint = _mk("Breakpoint", "", "ann")
Assert = _mk("Assert", "cond msg", "ann")
# ---- patterns
PLit = _mk("PLit", "x")  # literal or constant expression pattern
PBind = _mk("PBind", "name", "sym")
PWild = _mk("PWild", "")
PArr = _mk("PArr", "items")  # items: patterns, PRest allowed
PDict = _mk("PDict", "items")  # items: (key_expr | None, pattern | None); (None, None) = rest `..`
PRest = _mk("PRest", "")
# ---- declarations
Annot = _mk("Annot", "name args")
Ext = _mk("Ext", "path names")  # extends "res://x.gd".A.B  or  extends A.B
Param = _mk("Param", "name type default infer", "sym")
Func = _mk("Func", "name params rest ret body is_static is_lambda ann", "abstract is_coroutine has_return scope sym cls")
Sig = _mk("Sig", "name params", "ann")
Enum = _mk("Enum", "name items", "ann")  # items: list of EnumItem
EnumItem = _mk("EnumItem", "name value")
Var = _mk("Var", "name type init infer is_const is_static ann",
          "getter setter setter_param getter_name setter_name sym")
Cls = _mk("Cls", "name ext members is_inner ann", "class_name sym scope end_line header_indent")


def walk(node):
    """Yield node and all descendants (pre-order)."""
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        kids = list(n.children())
        kids.reverse()
        stack.extend(kids)


class Diag:
    """One diagnostic. severity: 'error' (Godot refuses to load or raises at run time) or 'warning'."""
    __slots__ = ("line", "col", "severity", "code", "msg", "path")

    def __init__(self, line, col, severity, code, msg, path=None):
        self.line = line
        self.col = col
        self.severity = severity
        self.code = code
        self.msg = msg
        self.path = path

    def __repr__(self):
        return "Diag(%s:%s %s %s: %s)" % (self.path or "", self.line, self.severity, self.code, self.msg)

    def key(self):
        return (self.line, self.col, self.code, self.msg)

"""Body analyzer of the GDScript checker: names, types, calls, operators, assignments, returns, flow and Godot's
default-on warnings, for every function body and member initializer of a script.

Entry point (called by gdcheck.py):    analyze_script(project, script, diags)

Annotation contract (for the simulator and other tools), set on every analyzed expression node `e` of gdast.Expr:
    e.t    gdtypes.T   the static type (UNSURE / WEAK for "unknown")
    e.cv   constant value (int, float, bool, str, None for null), gdanalyze_base.CONST_UNKNOWN for a constant expression with
           an untracked value (Vector2(1, 2), [1, 2], preload(...)), or gdtypes.NOCONST when not constant
    Name.ref / Attr.ref / Call.ref   the resolved symbol when known: a gdclass.Member, a gdanalyze_base.Local, a gdtypes.Sig
           (functions), ("native", kind, owner) tuples for engine members, or None
Philosophy: zero false errors. Only hard types produce errors; everything uncertain stays silent.
"""
import os
import sys

import gdapi
import gdclass
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdast import Diag
from gdanalyze_base import *  # noqa: F401,F403
from gdanalyze_base import (API, NOCONST, CONST_UNKNOWN, UNSURE, Local, Scope, FnCtx, known, is_unsure, t_native_member,
                            t_virtuals, t_from_api, native_is_sub, descendant_member_names)
from gdanalyze_expr import ExprMixin
from gdanalyze_call import CallMixin
from gdanalyze_stmt import StmtMixin

ExprMixin._H[Call] = CallMixin._call

sys.setrecursionlimit(max(sys.getrecursionlimit(), 6000))

# warning code -> the `@warning_ignore("...")` name (gddecl handles the filtering; we only report)


class Hooks(gdclass.Hooks):
    def __init__(self, st):
        self.st = st

    def member_type(self, m):
        self.st.member_type(m)

    def const_value(self, m):
        return self.st.member_cv(m)


class Analyzer(ExprMixin, CallMixin, StmtMixin):
    def __init__(self, project):
        self.project = project
        self.diags = {}            # script path -> [Diag]
        self.seen = {}             # script path -> set of keys
        self.done = set()          # script paths analyzed
        self.m_cv = {}             # id(Member) -> cv of a const member
        self.m_state = {}          # id(Member) -> "init-done"
        self.m_init = {}           # id(Member) -> (T, cv) of the analyzed initializer
        self.sigs = {}             # id(Func) -> gt.Sig
        self.enum_done = set()
        self.bases_done = set()
        self.hooks = Hooks(self)
        self._declared_names = None
        project.hooks = self.hooks

    # ---------------------------------------------------------------- reporting
    def report(self, script, node, severity, code, msg, line=None, col=None):
        path = script.path
        ln = line if line is not None else (node.line if node is not None else 1)
        cl = col if col is not None else (node.col if node is not None else 1)
        key = (ln, code, msg)
        s = self.seen.setdefault(path, set())
        if key in s:
            return
        s.add(key)
        self.diags.setdefault(path, []).append(Diag(ln, cl, severity, code, msg, path))

    def err(self, ctx, node, code, msg):
        if ctx is not None and ctx.suppress:
            return
        self.report(ctx.script, node, "error", code, msg)

    def warn(self, ctx, node, code, msg):
        if ctx is not None and ctx.suppress:
            return
        self.report(ctx.script, node, "warning", code, msg)

    # ---------------------------------------------------------------- driver
    def ensure_bases(self, script):
        if script.path in self.bases_done:
            return
        self.bases_done.add(script.path)
        script.ensure_parsed()
        gdclass.resolve_bases_in_script(script, script.diags)

    def run(self, script):
        if script.path in self.done:
            return
        self.done.add(script.path)
        script.ensure_parsed()
        self.ensure_bases(script)
        self.diags.setdefault(script.path, [])
        self.analyze_class(script.main)

    # ---------------------------------------------------------------- types of declarations
    def resolve_type(self, ci, tr, ctx=None, report=False, node=None):
        """T for a TypeRef (value form). None for unknown (reported when report)."""
        if tr is None:
            return None
        diags = []
        t = gdclass.resolve_typeref(ci, tr, diags)
        if t is None:
            t = self.resolve_enum_typeref(ci, tr)
            if t is not None:
                self.ensure_t_bases(t)
                return t
        if t is not None:
            self.ensure_t_bases(t)
        if report and diags:
            for d in diags:
                self.report(ci.script, tr, "error", "unknown-type", d.msg)
        return t

    def ensure_t_bases(self, t):
        if t.kind == "script" and t.info is not None:
            self.ensure_bases(t.info.script)
        elif t.kind == "enum" and t.info is not None and getattr(t.info, "node", None) is not None:
            self.ensure_enum(t.info)
        for a in t.args:
            self.ensure_t_bases(a)

    def resolve_enum_typeref(self, ci, tr):
        """`Key`, `Error`, `Node.ProcessMode`, `Input.MouseMode`... (global and native enums used as types)."""
        names = tr.names
        if tr.args:
            return None
        first = names[0]
        # an enum or class of the native base class (`ProcessMode` inside a script that extends Node)
        if len(names) == 1:
            nb = ci.native_base
            r = t_native_member(nb, first) if API.cls(nb) is not None else None
            if r is not None and r[0] == "enum" and isinstance(r[1], gt.T):
                return r[1].as_value()
        # autoload singletons are usable as types (`Log`, `Log.LogType`)
        if first in self.project.autoloads:
            asc = self.project.autoload_script(first)
            if asc is not None and asc.main is not None:
                self.ensure_bases(asc)
                cur = gt.script(asc.main, asc.class_name or first)
                for n in names[1:]:
                    cur = gdclass._type_member(ci, cur, n)
                    if cur is None:
                        return None
                return cur
            return UNSURE
        if len(names) == 1 and names[0] in API.globals.enums:
            t = gt.global_constant(names[0])
            if isinstance(t, gt.T) and t.kind == "enum":
                return t.as_value()
            return UNSURE
        if len(names) == 2 and API.cls(names[0]) is not None:
            r = t_native_member(names[0], names[1])
            if r is not None and r[0] == "enum" and isinstance(r[1], gt.T):
                return r[1].as_value()
        return None

    def user_sig(self, m):
        fn = m.node
        s = self.sigs.get(id(fn))
        if s is not None:
            return s
        ci = m.owner
        params = []
        for p in fn.params:
            t = self.resolve_type(ci, p.type) if p.type is not None else None
            if t is None:
                t = UNSURE if p.type is not None else gt.WEAK
                if p.infer and p.default is not None:
                    t = self.infer_default_type(ci, p.default)
            params.append(gt.Param(p.name, t, p.default is not None))
        ret = self.resolve_type(ci, fn.ret) if fn.ret is not None else None
        if ret is None:
            ret = gt.WEAK if fn.ret is None else UNSURE
        s = gt.Sig(fn.name, params, ret, vararg=fn.rest is not None, static=bool(fn.is_static), owner=ci,
                   is_coroutine=bool(fn.is_coroutine), node=fn)
        self.sigs[id(fn)] = s
        return s

    def infer_default_type(self, ci, default):
        """Type of a `p := default` parameter: the type of a literal/constant default (hard) or UNSURE."""
        if isinstance(default, Lit):
            return {"int": gt.INT, "float": gt.FLOAT, "string": gt.STRING, "bool": gt.BOOL, "sname": gt.STRING_NAME,
                    "npath": gt.NODE_PATH}.get(default.kind, UNSURE)
        return UNSURE

    def new_ctx(self, ci, fn=None, static=False, name="<init>"):
        return FnCtx(ci, fn, static=static, ret=None, name=name)

    # member type hook ----------------------------------------------------------------
    def member_type(self, m):
        if m.resolving:
            return
        m.resolving = True
        try:
            m._type = self._member_type(m)
        finally:
            m.resolving = False

    def _member_type(self, m):
        ci = m.owner
        k = m.kind
        if k == "var":
            node = m.node
            if node.type is not None:
                t = self.resolve_type(ci, node.type)
                return t if t is not None else UNSURE
            if node.infer:
                it, cv = self.member_init(m)
                if it is None:
                    return UNSURE
                return self.hard_infer(it)
            if node.init is not None:
                it, cv = self.member_init(m)
                if it is not None and it.kind != "variant" and it.kind != "null":
                    return it.weak()
            if node.getter is not None and node.getter.ret is not None:
                t = self.resolve_type(ci, node.getter.ret)
                if t is not None:
                    return t.weak()
            return gt.WEAK
        if k == "const":
            node = m.node
            if node.type is not None:
                t = self.resolve_type(ci, node.type)
                if t is not None:
                    self.member_init(m)
                    return t
            it, cv = self.member_init(m)
            if it is None:
                return UNSURE
            return it
        if k == "func":
            return gt.CALLABLE
        if k == "signal":
            return gt.SIGNAL
        if k == "enum":
            self.ensure_enum(m.enum)
            return gt.enum_(m.enum, m.name if m.owner.outer is None else m.owner.display_name + "." + m.name).as_meta()
        if k == "enum_value":
            self.ensure_enum(m.enum)
            et = gt.enum_(m.enum, m.enum.name or "enum")
            v = m.enum.values.get(m.name)
            return et.with_const(v) if v is not None else et
        if k == "class":
            return gt.script(m.sig, m.sig.display_name).as_meta()
        return UNSURE

    def hard_infer(self, t):
        """Type of a `:=` variable from the initializer type `t`. Variants/null/void give UNSURE (the declaration itself is
        reported by check_decl_assign; UNSURE avoids follow-up errors)."""
        if t.kind in ("null", "variant", "void"):
            return UNSURE
        if t.meta:
            return t
        return t.with_(hard=True, const=NOCONST)

    def member_cv(self, m):
        if m.kind == "const":
            self.member_init(m)
            return self.m_cv.get(id(m), NOCONST)
        if m.kind == "enum_value":
            self.ensure_enum(m.enum)
            v = m.enum.values.get(m.name)
            return v if v is not None else NOCONST
        return NOCONST

    def member_init(self, m):
        """Analyze (once) the initializer of var/const member `m`; returns (T, cv) or (None, NOCONST)."""
        key = id(m)
        r = self.m_init.get(key)
        if r is not None:
            return r
        node = m.node
        if node.init is None:
            self.m_init[key] = (None, NOCONST)
            return self.m_init[key]
        if self.m_state.get(key) == "busy":
            return (None, NOCONST)
        self.m_state[key] = "busy"
        try:
            self.ensure_bases(m.owner.script)
            ctx = FnCtx(m.owner, None, static=bool(m.static) or (m.kind == "const"), name="<init>")
            ctx.in_init = True
            ctx.is_const_ctx = m.kind == "const"
            if m.kind == "const":
                ctx.static = True
            expect = None
            if node.type is not None:
                expect = self.resolve_type(m.owner, node.type)
            t = self.expr(node.init, ctx, expect)
            cv = node.init.cv
            self.m_cv[key] = cv
            r = (t, cv)
        finally:
            self.m_state[key] = "done"
        self.m_init[key] = r
        return r

    def ensure_enum(self, einfo):
        """Evaluate the values of a script enum (once): explicit constant ints, implicit previous + 1."""
        if id(einfo) in self.enum_done:
            return
        self.enum_done.add(id(einfo))
        node = einfo.node
        ci = einfo.owner
        if node is None or not hasattr(ci, "script"):
            return
        ctx = FnCtx(ci, None, static=True, name="<enum>")
        nxt = 0
        for it in node.items:
            if it.value is not None:
                self.expr(it.value, ctx)
                cv = it.value.cv
                if isinstance(cv, int) and not isinstance(cv, bool):
                    nxt = cv
                elif cv is NOCONST:
                    self.err(ctx, it.value, "enum-misuse", "Enum values must be constant.")
                    nxt = None
                elif cv is CONST_UNKNOWN:
                    nxt = None
                else:
                    self.err(ctx, it.value, "enum-misuse", "Enum values must be integers.")
                    nxt = None
            einfo.values[it.name] = nxt
            if nxt is not None:
                nxt += 1

    # ---------------------------------------------------------------- classes
    def analyze_class(self, ci):
        script = ci.script
        for mem in ci.node.members:
            try:
                self.analyze_member(ci, mem)
            except RecursionError:
                self.report(script, mem, "warning", "internal", "gdanalyze: expression too deeply nested to analyze.")
            except Exception as ex:  # a bug of the checker must never hide the diagnostics of the rest of the file
                import traceback
                tb = traceback.extract_tb(ex.__traceback__)[-1]
                self.report(script, mem, "warning", "internal",
                            "gdanalyze crashed on this declaration (%s: %s at %s:%d); please report." % (type(ex).__name__, ex, os.path.basename(tb.filename), tb.lineno))

    def analyze_member(self, ci, mem):
        if True:
            if isinstance(mem, Var):
                m = ci.members.get(mem.name)
                if m is None or m.node is not mem:
                    m = gdclass.Member("const" if mem.is_const else "var", mem.name, mem, ci, bool(mem.is_static))
                self.analyze_var_member(ci, m)
            elif isinstance(mem, Func):
                m = ci.members.get(mem.name)
                if m is None or m.node is not mem:
                    m = gdclass.Member("func", mem.name, mem, ci, bool(mem.is_static))
                self.analyze_func_member(ci, m)
            elif isinstance(mem, Enum):
                for m in ci.members.values():
                    if m.kind == "enum" and m.node is mem:
                        self.ensure_enum(m.enum)
                        break
                else:
                    # anonymous enum: values are enum_value members
                    for it in mem.items:
                        m2 = ci.members.get(it.name)
                        if m2 is not None and m2.kind == "enum_value" and m2.enum is not None:
                            self.ensure_enum(m2.enum)
                            break
            elif isinstance(mem, Sig):
                ctx = FnCtx(ci, None, name="<signal>")
                for p in mem.params:
                    if p.type is not None:
                        self.resolve_type(ci, p.type, ctx, report=True)
            elif isinstance(mem, Cls):
                inner = ci.inners.get(mem.name)
                if inner is not None:
                    self.analyze_class(inner)

    def analyze_var_member(self, ci, m):
        node = m.node
        is_const = m.kind == "const"
        kind_word = "constant" if is_const else "variable"
        declared = None
        if node.type is not None:
            declared = self.resolve_type(ci, node.type, None, report=True)
        self.member_init(m)
        t, cv = self.m_init.get(id(m), (None, NOCONST))
        ctx = FnCtx(ci, None, static=bool(m.static), name="<init>")
        if node.init is not None and t is not None:
            if is_const and cv is NOCONST:
                self.err(ctx, node.init, "const-expr", 'Assigned value for constant "%s" isn\'t a constant expression.' % node.name)
            self.check_decl_assign(ctx, node, node.init, declared, t, kind_word)
        if declared is not None and declared.kind == "enum" and node.init is None and not declared.meta:
            vals = declared.info.values if declared.info is not None else {}
            if vals and 0 not in vals.values() and None not in vals.values():
                self.warn(ctx, node, "enum-variable-without-default",
                          'The variable "%s" has an enum type and does not set an explicit default value. The default will be set to "0".' % node.name)
        # accessors
        for acc in (node.getter, node.setter):
            if acc is not None:
                self.analyze_func_body(ci, acc, static=bool(m.static), setter_type=declared if acc is node.setter else None,
                                       var_type=declared)

    def check_decl_assign(self, ctx, decl, init, declared, init_t, kind_word):
        """`var x: T = init` / `var x := init` / `const X = init` checks shared by members and locals."""
        name = decl.name
        if decl.infer:
            if init_t is None or is_unsure(init_t):
                return
            if init_t.kind == "null" and not decl.is_const:
                self.err(ctx, init, "infer-variant",
                         'Cannot infer the type of "%s" %s because the value is "null".' % (name, kind_word))
            elif init_t.kind == "variant" and not init_t.hard:
                self.err(ctx, init, "infer-variant",
                         'Cannot infer the type of "%s" %s because the value doesn\'t have a set type.' % (name, kind_word))
            elif init_t.kind == "variant" and init_t.hard:
                self.err(ctx, init, "infer-variant",
                         "The %s type is being inferred from a Variant value, so it will be typed as Variant. (Warning treated as error.)" % kind_word)
            return
        if declared is None or declared.kind == "variant":
            return
        self.check_assignable(ctx, init, declared, init_t, 'Cannot assign a value of type %s to %s "%s" with specified type %s.',
                              (kind_word, name), decl_name=name)

    def unsafe_array_warn(self, ctx, node, target, source):
        self.warn(ctx, node, "typed-array",
                  'A value of type "%s" is used where "%s" is required: this only works when the value is a typed array of that type at run time (Godot raises otherwise).'
                  % (gt.type_name(source), gt.type_name(target)))

    def check_assignable(self, ctx, node, target, source, fmt, fmt_args, decl_name=None):
        """Common compatibility check (declaration style message). Reports assign-type / narrowing / int-as-enum."""
        if not known(target) or not known(source):
            return
        verdict, detail = gt.check_assign(target, source, node.cv if hasattr(node, "cv") else NOCONST) if self._t_ready() else ("unsafe", None)
        if verdict == "mismatch":
            if fmt is not None:
                msg = fmt % ((gt.type_name(source),) + tuple(fmt_args) + (gt.type_name(target),))
            else:
                msg = detail
            self.err(ctx, node, "assign-type", msg)
        elif verdict == "narrowing":
            self.warn(ctx, node, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")
        elif verdict == "unsafe-array":
            self.unsafe_array_warn(ctx, node, target, source)
        elif verdict == "int-as-enum":
            self.warn(ctx, node, "int-as-enum-without-cast",
                      'Integer used when an enum value is expected. If this is intended, cast the integer to the enum type using the "as" keyword.')

    _ready_cache = None

    def _t_ready(self):
        if Analyzer._ready_cache is None:
            try:
                gt.check_assign(gt.INT, gt.INT)
                Analyzer._ready_cache = True
            except NotImplementedError:
                Analyzer._ready_cache = False
        return Analyzer._ready_cache

    # ---------------------------------------------------------------- functions
    def analyze_func_member(self, ci, m):
        fn = m.node
        self.analyze_func_body(ci, fn, static=bool(fn.is_static))

    def analyze_func_body(self, ci, fn, static=False, setter_type=None, var_type=None, parent_ctx=None, is_lambda=False):
        """Analyze a function (member function, accessor or lambda). Returns the FnCtx."""
        ret = None
        if fn.ret is not None:
            ret = self.resolve_type(ci, fn.ret, None, report=True)
        ctx = FnCtx(ci, fn, static=static, ret=ret, parent=parent_ctx, is_lambda=is_lambda,
                    name=fn.name or "<anonymous lambda>")
        if parent_ctx is not None:
            ctx.suppress = parent_ctx.suppress
        # parameters
        for p in fn.params:
            pt = None
            if p.type is not None:
                pt = self.resolve_type(ci, p.type, None, report=True)
                if pt is None:
                    pt = UNSURE
            elif setter_type is not None and fn.name.endswith("_setter"):
                pt = setter_type
            if p.default is not None:
                dctx = FnCtx(ci, None, static=static, name="<default>")
                dctx.is_const_ctx = False
                dt = self.expr(p.default, dctx, pt)
                if pt is not None:
                    if known(pt):
                        self.check_param_default(dctx, p, pt, dt)
                elif p.infer:
                    if is_unsure(dt):
                        pt = UNSURE
                    elif dt.kind == "null":
                        self.err(dctx, p.default, "infer-variant", 'Cannot infer the type of "%s" parameter because the value is "null".' % p.name)
                        pt = UNSURE
                    elif dt.kind == "variant":
                        self.err(dctx, p.default, "infer-variant",
                                 'Cannot infer the type of "%s" parameter because the value doesn\'t have a set type.' % p.name)
                        pt = UNSURE
                    else:
                        pt = self.hard_infer(dt)
            if pt is None:
                pt = gt.WEAK
            loc = Local(p.name, "param", pt, p, has_init=True)
            p.sym = loc
            ctx.scope.declare(loc)
        if fn.rest is not None:
            loc = Local(fn.rest.name, "param", gt.ARRAY, fn.rest, has_init=True)
            fn.rest.sym = loc
            ctx.scope.declare(loc)
        if fn.body is None:
            return ctx
        if fn.name == "_init" and fn.ret is not None and ret is not None and not (ret.kind == "void"):
            self.err(ctx, fn.ret, "return-type", "Constructor cannot have an explicit return type.")
        returns = self.block(fn.body, ctx, new_scope=False)
        fn.has_return = returns
        # missing return
        if (fn.ret is not None and ret is not None and ret.hard and ret.kind != "void" and not returns
                and (is_lambda or fn.name != "_init")):
            self.err(ctx, fn.ret, "missing-return", "Not all code paths return a value.")
        # unused parameters (also for lambdas)
        fname = fn.name or "<anonymous lambda>"
        for loc in ctx.scope.ordered:
            if loc.kind == "param" and loc.used == 0 and not loc.name.startswith("_"):
                self.warn(ctx, loc.node, "unused-param",
                          'The parameter "%s" is never used in the function "%s()". If this is intended, prefix it with an underscore: "_%s".'
                          % (loc.name, fname, loc.name))
        self.report_unused_locals(ctx, ctx.scope)
        return ctx

    def check_param_default(self, dctx, p, pt, dt):
        if not known(dt):
            return
        verdict, detail = gt.check_assign(pt, dt, p.default.cv) if self._t_ready() else ("unsafe", None)
        if verdict == "mismatch":
            self.err(dctx, p.default, "assign-type",
                     'Cannot assign a value of type %s to parameter "%s" with specified type %s.'
                     % (gt.type_name(dt), p.name, gt.type_name(pt)))
        elif verdict == "narrowing":
            self.warn(dctx, p.default, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")

    # ---------------------------------------------------------------- misc helpers shared with mixins
    def class_is_node(self, ci):
        return native_is_sub(ci.native_base, "Node")

    def declared_anywhere(self, name):
        """True when any script of the project declares a func/var/const/signal/enum/class called `name` (cached text scan)."""
        if self._declared_names is None:
            import re
            names = set()
            pat = re.compile(r"^[ \t]*(?:@[A-Za-z_]+(?:\([^)\n]*\))?[ \t]*)*(?:static[ \t]+)?(?:func|var|const|signal|enum|class)[ \t]+([A-Za-z_][A-Za-z0-9_]*)", re.M)
            pat2 = re.compile(r"^[ \t]*enum[ \t]*(?:[A-Za-z_][A-Za-z0-9_]*)?[ \t]*\{([^}]*)\}", re.M)
            pro = self.project
            pro.scan()
            files = []
            if pro.root and os.path.isdir(pro.root):
                for dp, dn, fn in os.walk(pro.root):
                    dn[:] = [d for d in dn if not d.startswith(".")]
                    for f in fn:
                        if f.endswith(".gd"):
                            files.append(os.path.join(dp, f))
            for fs in files:
                try:
                    with open(fs, encoding="utf-8") as fh:
                        txt = fh.read()
                except OSError:
                    continue
                names.update(pat.findall(txt))
                for body in pat2.findall(txt):
                    for part in body.split(","):
                        n = part.split("=")[0].strip()
                        if n:
                            names.add(n)
            for sc in pro.scripts.values():
                names.update(pat.findall(sc.text))
            self._declared_names = names
        return name in self._declared_names


def get_analyzer(project):
    st = getattr(project, "_gda", None)
    if st is None:
        st = Analyzer(project)
        project._gda = st
    return st


def analyze_script(project, script, diags):
    st = get_analyzer(project)
    st.run(script)
    diags.extend(st.diags.get(script.path, []))

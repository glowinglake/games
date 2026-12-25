"""Statement analysis of the body analyzer: locals, control flow, returns, assignments, match, warnings."""
import gdapi
import gdclass
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdanalyze_base import *  # noqa: F401,F403
from gdanalyze_base import (API, NOCONST, CONST_UNKNOWN, UNSURE, Local, FnCtx, known, is_unsure, is_int_like,
                            t_native_member, t_compat, t_check_assign, t_binary, t_iterate, native_is_sub)
from gdanalyze_expr import fold_binary

LOCAL_KIND_NAMES = {"var": "variable", "const": "constant", "param": "parameter", "for": "for loop iterator",
                    "bind": "pattern bind", "lambda_param": "parameter"}
NOT_ITERABLE = {"bool", "Callable", "Signal", "Color", "Rect2", "Rect2i", "AABB", "Plane", "Quaternion", "Basis",
                "Transform2D", "Transform3D", "Projection", "RID"}
PACKED_ELEM = {"PackedByteArray": gt.INT, "PackedInt32Array": gt.INT, "PackedInt64Array": gt.INT,
               "PackedFloat32Array": gt.FLOAT, "PackedFloat64Array": gt.FLOAT, "PackedStringArray": gt.STRING}
MEMBER_KIND_NAMES = {"var": "variable", "const": "constant", "func": "function", "signal": "signal", "enum": "enum",
                     "enum_value": "enum value", "class": "class"}


class _QuietCtx:
    """A ctx wrapper whose diagnostics are suppressed (used to compute types of weak values without reporting)."""
    def __init__(self, ctx):
        self.__dict__["_c"] = ctx
        self.__dict__["suppress"] = 1

    def __getattr__(self, n):
        return getattr(self._c, n)


class StmtMixin:
    # ------------------------------------------------------------------ blocks
    def block(self, stmts, ctx, new_scope=True):
        """Analyze a list of statements. Returns True when the suite certainly returns (Godot's has_return)."""
        if new_scope:
            ctx.push()
        has_return = False
        unreach_flagged = False
        fname = self.enclosing_fn_name(ctx) if not ctx.is_lambda else None
        for st in stmts:
            unreachable = has_return and not unreach_flagged
            r = self.stmt(st, ctx)
            if unreachable:
                unreach_flagged = True
                self.warn(ctx, st, "unreachable", 'Unreachable code (statement after return) in function "%s()".' % (fname if fname else "<anonymous lambda>"))
            if r:
                has_return = True
        if new_scope:
            self.report_unused_locals(ctx, ctx.scope)
            ctx.pop()
        return has_return

    def report_unused_locals(self, ctx, scope):
        for loc in scope.ordered:
            if loc.used == 0 and not loc.name.startswith("_"):
                if loc.kind == "var":
                    self.warn(ctx, loc.node, "unused-var",
                              'The local variable "%s" is declared but never used in the block. If this is intended, prefix it with an underscore: "_%s".' % (loc.name, loc.name))
                elif loc.kind == "const":
                    self.warn(ctx, loc.node, "unused-local-constant",
                              'The local constant "%s" is declared but never used in the block. If this is intended, prefix it with an underscore: "_%s".' % (loc.name, loc.name))
                elif loc.kind == "bind" and loc.has_init is False:
                    pass

    def stmt(self, st, ctx):
        h = self._S.get(type(st))
        if h is None:
            return False
        return bool(h(self, st, ctx))

    # ------------------------------------------------------------------ simple statements
    def _pass(self, st, ctx):
        return False

    def _break(self, st, ctx):
        return False

    def _expr_stmt(self, st, ctx):
        x = st.x
        if isinstance(x, Call):
            self.call_expr(x, ctx, is_root=True)
        elif isinstance(x, Assign):
            self.expr(x, ctx)
        elif isinstance(x, AwaitE):
            self.expr(x, ctx)
        else:
            self.expr(x, ctx)
            if isinstance(x, Tern):
                self.warn(ctx, x, "standalone-ternary", "Standalone ternary operator (the return value is being discarded).")
            elif not isinstance(x, (LambdaE, PreloadE)):
                self.warn(ctx, x, "standalone-expression", "Standalone expression (the line may have no effect).")
        return False

    def _assert(self, st, ctx):
        self.expr(st.cond, ctx)
        if st.msg is not None:
            mt = self.expr(st.msg, ctx)
            if known(mt) and not (mt.kind == "builtin" and mt.name == "String"):
                self.err(ctx, st.msg, "arg-type", "Expected string for assert error message.")
        cv = st.cond.cv
        if cv is not NOCONST and cv is not CONST_UNKNOWN:
            if bool(cv):
                self.warn(ctx, st.cond, "assert-always-true", "Assert statement is redundant because the expression is always true.")
            elif not (isinstance(st.cond, Lit) and st.cond.kind == "bool"):
                self.warn(ctx, st.cond, "assert-always-false", "Assert statement will raise an error because the expression is always false.")
        return False

    # ------------------------------------------------------------------ declarations
    def declared_local_check(self, ctx, node, name, kind):
        prev = ctx.scope.lookup(name)
        if prev is not None:
            self.err(ctx, node, "dup-decl", 'There is already a %s named "%s" declared in this scope.' % (LOCAL_KIND_NAMES.get(prev.kind, "variable"), name))
            return True
        return False

    def _var(self, st, ctx):
        ci = ctx.ci
        is_const = st.is_const
        kind_word = "constant" if is_const else "variable"
        declared = None
        if st.type is not None:
            declared = self.resolve_type(ci, st.type, ctx, report=True)
        init_t = None
        if st.init is not None:
            if is_const:
                ctx.is_const_ctx = True
            init_t = self.expr(st.init, ctx, declared if declared is not None and isinstance(st.init, (ArrayE, DictE)) else None)
            ctx.is_const_ctx = False
            if is_const and st.init.cv is NOCONST:
                self.err(ctx, st.init, "const-expr", 'Assigned value for constant "%s" isn\'t a constant expression.' % st.name)
            if st.infer or declared is not None:
                self.check_decl_assign(ctx, st, st.init, declared, init_t, kind_word)
        # the local's type
        if declared is not None:
            lt = declared
        elif st.infer:
            lt = self.hard_infer(init_t) if init_t is not None else UNSURE
        elif init_t is not None and not is_const:
            lt = init_t.weak() if (init_t.kind not in ("variant", "null") and not init_t.meta) else gt.WEAK
            if init_t.meta:
                lt = init_t
        elif init_t is not None:
            lt = init_t
        else:
            lt = gt.WEAK
        dup = self.declared_local_check(ctx, st, st.name, kind_word)
        self.is_shadowing(ctx, st, st.name, kind_word, True)
        loc = Local(st.name, "const" if is_const else "var", lt, st, has_init=st.init is not None,
                    cv=st.init.cv if (is_const and st.init is not None) else NOCONST)
        st.sym = loc
        if not dup:
            ctx.scope.declare(loc)
        else:
            ctx.scope.declare(loc)
        return False

    def is_shadowing(self, ctx, node, name, context, in_local):
        if ctx is None:
            return
        ci = ctx.ci
        # global identifiers
        if name in API.gdscript.functions or name in API.globals.functions:
            self.warn(ctx, node, "shadow", 'The %s "%s" has the same name as a built-in function.' % (context, name))
            return
        if API.cls(name) is not None and name not in API.builtins:
            self.warn(ctx, node, "shadow", 'The %s "%s" has the same name as a native class.' % (context, name))
            return
        pro = self.project
        pro.scan()
        if name in pro.global_classes:
            self.warn(ctx, node, "shadow", 'The %s "%s" has the same name as a global class defined in "%s".' % (context, name, pro.global_classes[name].rsplit("/", 1)[-1]))
            return
        if name in gt.BUILTIN_NAMES:
            self.warn(ctx, node, "shadow", 'The %s "%s" has the same name as a built-in type.' % (context, name))
            return
        if in_local:
            first = True
            for c in ci.chain():
                m = c.members.get(name)
                if m is not None:
                    line = m.node.line
                    if first:
                        self.warn(ctx, node, "shadow", 'The local %s "%s" is shadowing an already-declared %s at line %d in the current class.'
                                  % (context, name, MEMBER_KIND_NAMES[m.kind], line))
                    else:
                        bn = c.name or c.display_name
                        self.warn(ctx, node, "shadow", 'The local %s "%s" is shadowing an already-declared %s at line %d in the base class "%s".'
                                  % (context, name, MEMBER_KIND_NAMES[m.kind], line, bn))
                    return
                first = False
        nb = ci.native_base
        for cn in (API.ancestors(nb) if API.cls(nb) else []):
            c = API.cls(cn)
            if c is None:
                continue
            what = None
            if name in c.methods and not getattr(c.methods[name], "virtual", False):
                what = "method"
            elif name in c.signals:
                what = "signal"
            elif name in c.members:
                what = "property"
            elif name in c.constants:
                what = "constant"
            elif name in c.enums:
                what = "enum"
            if what is not None:
                self.warn(ctx, node, "shadow", 'The local %s "%s" is shadowing an already-declared %s in the base class "%s".' % (context, name, what, cn))
                return

    # ------------------------------------------------------------------ control flow
    def _if(self, st, ctx):
        self.expr(st.cond, ctx)
        r1 = self.block(st.body, ctx)
        r2 = False
        if st.orelse:
            r2 = self.block(st.orelse, ctx)
            return r1 and r2
        return False

    def _while(self, st, ctx):
        self.expr(st.cond, ctx)
        ctx.loop += 1
        try:
            self.block(st.body, ctx)
        finally:
            ctx.loop -= 1
        return False

    def iterate_info(self, ctx, node, lt):
        """Type of the loop variable for `for x in <lt>`; reports `iterate` errors."""
        if lt.kind == "variant":
            return UNSURE if is_unsure(lt) else gt.WEAK
        if not lt.hard:
            r = self.iterate_info(_QuietCtx(ctx), node, lt.with_(hard=True))
            return r.weak() if r.kind != "variant" else r
        if lt.meta:
            return gt.WEAK
        if lt.kind == "enum":
            return gt.INT
        if lt.kind == "builtin":
            n = lt.name
            if n == "Array":
                if lt.args:
                    return lt.args[0]
                return gt.WEAK
            if n == "Dictionary":
                if lt.args:
                    return lt.args[0]
                return gt.WEAK
            if n in ("int", "float", "String"):
                return gt.builtin(n)
            if n in ("Vector2i", "Vector3i"):
                return gt.INT
            if n in ("Vector2", "Vector3"):
                return gt.FLOAT
            if n in PACKED_ELEM:
                return PACKED_ELEM[n]
            if n == "PackedVector2Array":
                return gt.builtin("Vector2")
            if n == "PackedVector3Array":
                return gt.builtin("Vector3")
            if n == "PackedVector4Array":
                return gt.builtin("Vector4")
            if n == "PackedColorArray":
                return gt.builtin("Color")
            if n in NOT_ITERABLE:
                self.err(ctx, node, "iterate", 'Unable to iterate on value of type "%s".' % gt.type_name(lt))
                return UNSURE
            return UNSURE
        if lt.kind in ("native", "script"):
            # objects may define _iter_init/_iter_next/_iter_get: Godot checks _iter_get on the static type
            if lt.kind == "script" and lt.info is not None:
                if lt.info.find("_iter_get") is not None:
                    return gt.WEAK
            return gt.WEAK
        if lt.kind == "null":
            return UNSURE
        return UNSURE

    def _for(self, st, ctx):
        lt = self.expr(st.iter, ctx)
        is_range = isinstance(st.iter, Call) and isinstance(st.iter.fn, Name) and st.iter.fn.name == "range" \
            and ctx.scope.lookup("range") is None and ctx.ci.find("range") is None
        if is_range:
            vt = gt.INT
        else:
            vt = self.iterate_info(ctx, st.iter, lt)
        if st.vtype is not None:
            sp = self.resolve_type(ctx.ci, st.vtype, ctx, report=True)
            if sp is not None and sp.kind != "variant":
                if known(vt) and not vt.meta and known(sp):
                    if not t_compat(sp, vt, True) and not t_compat(vt, sp):
                        self.err(ctx, st.vtype, "iterate", 'Unable to iterate on value of type "%s" with variable of type "%s".' % (gt.type_name(lt), gt.type_name(sp)))
                vt = sp
            elif sp is not None:
                vt = sp
        ctx.push()
        # `for` variable lives in the loop suite; duplicates of outer locals are errors too
        dup = ctx.scope.parent.lookup(st.var) if ctx.scope.parent is not None else None
        loc = Local(st.var, "for", vt if vt is not None else UNSURE, st, has_init=True)
        st.sym = loc
        ctx.scope.declare(loc)
        ctx.loop += 1
        try:
            self.block(st.body, ctx, new_scope=False)
        finally:
            ctx.loop -= 1
        self.report_unused_locals(ctx, ctx.scope)
        ctx.pop()
        self.is_shadowing(ctx, st, st.var, '"for" iterator variable', True)
        return False

    # ------------------------------------------------------------------ match
    def _match(self, st, ctx):
        subj_t = self.expr(st.subject, ctx)
        all_ret = True
        have_wild = False
        for br in st.branches:
            ctx.push()
            binds = []
            if len(br.patterns) > 1 and any(self.pattern_has_bind(p) for p in br.patterns):
                self.err(ctx, br, "match-pattern", "Cannot use a variable bind with multiple patterns.")
            for p in br.patterns:
                if have_wild:
                    self.warn(ctx, p, "unreachable-pattern", "Unreachable pattern (pattern after wildcard or bind).")
                    have_wild = have_wild
                self.pattern(p, ctx, subj_t, binds, top=True)
            if br.guard is not None:
                self.expr(br.guard, ctx)
            r = self.block(br.body, ctx, new_scope=False)
            if len(br.patterns) == 1:
                for loc in binds:
                    if loc.used == 0 and not loc.name.startswith("_"):
                        self.warn(ctx, loc.node, "unused-var",
                                  'The local variable "%s" is declared but never used in the block. If this is intended, prefix it with an underscore: "_%s".' % (loc.name, loc.name))
            ctx.scope.ordered = [l for l in ctx.scope.ordered if l.kind != "bind"]
            self.report_unused_locals(ctx, ctx.scope)
            ctx.pop()
            if any(isinstance(p, (PWild, PBind)) for p in br.patterns):
                have_wild = True
            all_ret = all_ret and r
        return all_ret and have_wild

    def pattern_has_bind(self, p):
        if isinstance(p, PBind):
            return True
        if isinstance(p, PArr):
            return any(self.pattern_has_bind(x) for x in p.items)
        if isinstance(p, PDict):
            return any(v is not None and self.pattern_has_bind(v) for k, v in p.items)
        return False

    def pattern(self, p, ctx, subj_t, binds, top=False):
        if isinstance(p, PLit):
            t = self.expr(p.x, ctx)
            x = p.x
            if p.x.cv is NOCONST:
                y = x
                while y is not None and isinstance(y, Attr):
                    y = y.obj
                if not isinstance(y, Name):
                    self.err(ctx, p.x, "match-pattern", 'Expression in match pattern must be a constant expression, an identifier, or an attribute access ("A.B").')
        elif isinstance(p, PBind):
            lt = subj_t if top else gt.WEAK
            loc = Local(p.name, "bind", lt if lt is not None else UNSURE, p, has_init=True)
            p.sym = loc
            if ctx.scope.lookup(p.name) is not None:
                prev = ctx.scope.lookup(p.name)
                self.err(ctx, p, "dup-decl", 'There is already a %s named "%s" declared in this scope.' % (LOCAL_KIND_NAMES.get(prev.kind, "variable"), p.name))
            ctx.scope.declare(loc)
            binds.append(loc)
            self.is_shadowing(ctx, p, p.name, "pattern bind", True)
        elif isinstance(p, PArr):
            for it in p.items:
                self.pattern(it, ctx, None, binds)
        elif isinstance(p, PDict):
            for k, v in p.items:
                if k is not None:
                    self.expr(k, ctx)
                    if k.cv is NOCONST:
                        self.err(ctx, k, "match-pattern", "Expression in dictionary pattern key must be a constant.")
                if v is not None:
                    self.pattern(v, ctx, None, binds)

    # ------------------------------------------------------------------ return
    def _return(self, st, ctx):
        ret = ctx.ret
        fn = ctx.fn
        if st.x is None:
            return True
        void_fn = ret is not None and ret.hard and ret.kind == "void"
        is_call = isinstance(st.x, Call)
        if void_fn and is_call:
            t = self.call_expr(st.x, ctx, is_root=True)
        else:
            t = self.expr(st.x, ctx, ret if (ret is not None and isinstance(st.x, (ArrayE, DictE))) else None)
        if ctx.fn is not None and ctx.fn.name == "_init" and not ctx.is_lambda:
            self.err(ctx, st, "void-return-value", "Constructor cannot return a value.")
            return True
        if void_fn:
            if not is_call:
                self.err(ctx, st, "void-return-value", "A void function cannot return a value.")
            return True
        if ret is not None and ret.hard and ret.kind != "variant" and ret.kind != "void":
            if t.kind == "void":
                return True
            if known(t) and not t.meta:
                verdict, detail = t_check_assign(ret, t, st.x.cv)
                if verdict == "mismatch":
                    self.err(ctx, st, "return-type", 'Cannot return value of type "%s" because the function return type is "%s".' % (gt.type_name(t), gt.type_name(ret)))
                elif verdict == "narrowing":
                    self.warn(ctx, st, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")
                elif verdict == "unsafe-array" and not isinstance(st.x, ArrayE):
                    self.unsafe_array_warn(ctx, st.x, ret, t)
        return True

    # ------------------------------------------------------------------ assignment
    def assign_expr(self, e, ctx):
        tgt = e.target
        op = e.op
        # value first (Godot reduces the assigned value before the assignee)
        # target analysis: pure assignment to a local does not count as a use
        if isinstance(tgt, Name):
            loc = ctx.scope.lookup(tgt.name)
            if loc is not None and loc.kind in ("var", "param", "for", "bind"):
                before = loc.used
                tt = self.expr(tgt, ctx)
                loc.used = before
                loc.assignments += 1
                self_loc = loc
            else:
                tt = self.expr(tgt, ctx)
                self_loc = None
        else:
            tt = self.expr(tgt, ctx)
            self_loc = None
        expect = tt if (known(tt) and tt.kind == "builtin" and tt.name in ("Array", "Dictionary") and isinstance(e.value, (ArrayE, DictE))) else None
        vt = self.expr(e.value, ctx, expect)
        # target mutability
        self.check_target(e, ctx, tgt, tt)
        if op != "=":
            bop = op[:-1]
            if isinstance(tgt, Name) and self_loc is not None and self_loc.kind == "var" and self_loc.assignments == 1 and not self_loc.has_init:
                self.warn(ctx, e, "unassigned-variable-op-assign",
                          'The variable "%s" is modified with the compound-assignment operator "%s" but was not previously initialized.' % (tgt.name, op))
            if known(tt) and known(vt) and not tt.meta and not vt.meta:
                r = t_binary(bop, tt, vt)
                if r is None:
                    self.err(ctx, e, "operator", 'Invalid operands "%s" and "%s" for assignment operator.' % (gt.type_name(tt), gt.type_name(vt)))
                    return UNSURE
                if bop == "/" and is_int_like(tt) and is_int_like(vt):
                    self.warn(ctx, e, "integer-division", "Integer division. Decimal part will be discarded.")
                if isinstance(r, gt.T) and known(tt) and known(r) and tt.kind != "variant":
                    verdict, detail = t_check_assign(tt, r)
                    if verdict == "mismatch":
                        self.err(ctx, e.value, "assign-type", 'Value of type "%s" cannot be assigned to a variable of type "%s".' % (gt.type_name(r), gt.type_name(tt)))
            elif bop == "/" and is_int_like(tt) and is_int_like(vt):
                self.warn(ctx, e, "integer-division", "Integer division. Decimal part will be discarded.")
            return tt if known(tt) else UNSURE
        if known(tt) and tt.kind != "variant" and not tt.meta and known(vt) and not vt.meta:
            verdict, detail = t_check_assign(tt, vt, e.value.cv)
            if verdict == "mismatch":
                code = "assign-type"
                if isinstance(tgt, Index) and getattr(tgt.obj, "t", None) is not None and tgt.obj.t.kind == "builtin":
                    if tgt.obj.t.name == "Dictionary" and tgt.obj.t.args:
                        code = "typed-dict"
                    elif tgt.obj.t.name == "Array" and tgt.obj.t.args:
                        code = "typed-array"
                self.err(ctx, e.value, code, 'Value of type "%s" cannot be assigned to a variable of type "%s".' % (gt.type_name(vt), gt.type_name(tt)))
            elif verdict == "narrowing":
                self.warn(ctx, e.value, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")
            elif verdict == "unsafe-array" and not isinstance(e.value, ArrayE):
                self.unsafe_array_warn(ctx, e.value, tt, vt)
            elif verdict == "int-as-enum":
                self.warn(ctx, e.value, "int-as-enum-without-cast",
                          'Integer used when an enum value is expected. If this is intended, cast the integer to the enum type using the "as" keyword.')
        return tt if known(tt) else UNSURE

    def check_target(self, e, ctx, tgt, tt):
        """Constant / read-only checks of an assignment target."""
        if isinstance(tgt, Name):
            ref = getattr(tgt, "ref", None)
            if isinstance(ref, Local):
                if ref.kind == "const":
                    self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
            elif isinstance(ref, gdclass.Member):
                if ref.kind in ("const", "enum_value"):
                    self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
                elif ref.kind in ("func", "signal", "class", "enum"):
                    self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
            elif isinstance(ref, tuple) and len(ref) >= 3 and ref[1] == "constant":
                self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
            elif isinstance(ref, tuple) and len(ref) >= 4 and ref[1] == "property":
                pass
            elif tgt.cv is not NOCONST and ref is None and tgt.t is not None and tgt.t.kind != "variant":
                self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
        elif isinstance(tgt, Attr):
            ref = getattr(tgt, "ref", None)
            if isinstance(ref, gdclass.Member) and ref.kind in ("const", "enum_value", "func", "signal"):
                self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
            elif isinstance(ref, tuple) and len(ref) >= 4:
                if ref[1] == "constant":
                    self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
                elif ref[1] == "property" and self.native_readonly(tgt):
                    self.err(ctx, tgt, "readonly-prop", "Cannot assign a new value to a read-only property.")
            elif tgt.cv is not NOCONST and tgt.t is not None and known(tgt.t) and not isinstance(ref, gdclass.Member):
                bt = getattr(tgt.obj, "t", None)
                if bt is not None and bt.meta:
                    self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")
        elif isinstance(tgt, Index):
            b = tgt.obj
            bt = getattr(b, "t", None)
            if b.cv is not NOCONST and isinstance(bt, gt.T) and bt.kind not in ("script", "variant") and not bt.meta:
                self.err(ctx, tgt, "const-assign", "Cannot assign a new value to a constant.")

    def native_readonly(self, tgt):
        ref = tgt.ref
        owner = ref[2]
        name = tgt.name
        bt = getattr(tgt.obj, "t", None)
        cn = None
        if bt is not None and bt.kind == "native":
            cn = bt.name
        elif bt is not None and bt.kind == "script" and bt.info is not None:
            cn = bt.info.native_base
        if cn is None:
            return False
        r = API.find_member(cn, name)
        if r is None or r[0] != "property":
            return False
        mem = r[1]
        return bool(getattr(mem, "readonly", False)) and not getattr(mem, "setter", None)

    _S = {}


StmtMixin._S = {
    Pass: StmtMixin._pass,
    Breakpoint: StmtMixin._pass,
    Break: StmtMixin._break,
    Continue: StmtMixin._break,
    ExprS: StmtMixin._expr_stmt,
    Assert: StmtMixin._assert,
    VarS: StmtMixin._var,
    If: StmtMixin._if,
    While: StmtMixin._while,
    For: StmtMixin._for,
    Match: StmtMixin._match,
    Return: StmtMixin._return,
}

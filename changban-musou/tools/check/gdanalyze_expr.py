"""Expression analysis (names, attributes, subscripts, operators, casts, literals, lambdas...) of the body analyzer."""
import math
import os

import gdapi
import gdclass
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdanalyze_base import *  # noqa: F401,F403
from gdanalyze_base import (API, NOCONST, CONST_UNKNOWN, UNSURE, Local, Scope, FnCtx, known, is_unsure, is_int_like,
                            t_native_member, t_builtin_method, t_member_type, t_global_constant, t_compat, t_binary,
                            t_unary, t_index, t_from_api, native_is_sub, descendant_member_names, t_check_assign, cv_of_t)

LITERAL_TYPES = {"int": gt.INT, "float": gt.FLOAT, "string": gt.STRING, "bool": gt.BOOL, "null": gt.NULL,
                 "sname": gt.STRING_NAME, "npath": gt.NODE_PATH}

DICT_METHODS = None
GENERIC_NATIVE = {"Node", "Object", "RefCounted", "Resource", "Node2D", "Node3D", "Control", "CanvasItem", "CollisionObject2D",
                  "CollisionObject3D", "PhysicsBody2D", "PhysicsBody3D", "Window", "Viewport", "Area2D", "Area3D",
                  "CharacterBody2D", "CharacterBody3D", "RigidBody2D", "RigidBody3D", "StaticBody2D", "StaticBody3D",
                  "VisualInstance3D", "GeometryInstance3D", "Container", "BaseButton", "Range", "Popup", "Script"}


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def fold_binary(op, a, b):
    """Constant folding of scalar binary operations; returns NOCONST when not foldable. Raises ZeroDivisionError for int / 0, int % 0."""
    if a is NOCONST or b is NOCONST or a is CONST_UNKNOWN or b is CONST_UNKNOWN:
        return NOCONST
    try:
        if op == "and":
            return bool(a) and bool(b)
        if op == "or":
            return bool(a) or bool(b)
        if _is_num(a) and _is_num(b):
            ints = isinstance(a, int) and isinstance(b, int)
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if ints:
                    if b == 0:
                        raise ZeroDivisionError
                    q = abs(a) // abs(b)
                    return q if (a >= 0) == (b >= 0) else -q
                return a / b if b != 0 else (math.inf if a > 0 else -math.inf if a < 0 else math.nan)
            if op == "%":
                if ints:
                    if b == 0:
                        raise ZeroDivisionError
                    return int(math.fmod(a, b))
                return NOCONST
            if op == "**":
                if ints and b >= 0:
                    return a ** b
                return float(a) ** float(b)
            if op in ("<<", ">>", "&", "|", "^") and ints:
                if op == "<<":
                    return a << b if 0 <= b < 64 else NOCONST
                if op == ">>":
                    return a >> b if 0 <= b < 64 else NOCONST
                return {"&": a & b, "|": a | b, "^": a ^ b}[op]
            if op == "==":
                return a == b
            if op == "!=":
                return a != b
            if op == "<":
                return a < b
            if op == "<=":
                return a <= b
            if op == ">":
                return a > b
            if op == ">=":
                return a >= b
        if isinstance(a, str) and isinstance(b, str):
            if op == "+":
                return a + b
            if op == "==":
                return a == b
            if op == "!=":
                return a != b
        if isinstance(a, bool) and isinstance(b, bool):
            if op == "==":
                return a == b
            if op == "!=":
                return a != b
    except (OverflowError, ValueError):
        return NOCONST
    return NOCONST


def is_const(cv):
    return cv is not NOCONST


class ExprMixin:
    # ------------------------------------------------------------------ dispatch
    def expr(self, e, ctx, expect=None, root=False):
        """Analyze expression `e`; sets e.t and e.cv; returns e.t."""
        e.cv = NOCONST
        h = self._H.get(type(e))
        if h is None:
            t = UNSURE
        else:
            t = h(self, e, ctx, expect)
        e.t = t
        return t

    # ------------------------------------------------------------------ literals
    def _lit(self, e, ctx, expect):
        e.cv = e.value
        return LITERAL_TYPES[e.kind]

    def _self(self, e, ctx, expect):
        if ctx.static:
            fn = self.enclosing_fn_name(ctx)
            self.err(ctx, e, "static-instance", 'Cannot use "self" inside a static function.' if fn else 'Cannot use "self" inside a static variable initializer.')
            return UNSURE
        return gt.script(ctx.ci, ctx.ci.display_name)

    def enclosing_fn_name(self, ctx):
        c = ctx
        while c is not None and c.is_lambda:
            c = c.parent
        if c is None or c.fn is None:
            return None
        return c.fn.name

    # ------------------------------------------------------------------ names
    def _name(self, e, ctx, expect):
        return self.resolve_name(e.name, e, ctx, can_be_builtin=False)

    def resolve_name(self, name, e, ctx, can_be_builtin=False, as_callee=False):
        loc = ctx.scope.lookup(name)
        if loc is not None:
            loc.used += 1
            e.ref = loc
            if loc.kind == "const" and loc.cv is not NOCONST:
                e.cv = loc.cv
            return loc.type
        ci = ctx.ci
        m, via_outer = ci.find_visible(name)
        if m is not None:
            e.ref = m
            return self.member_value(m, e, ctx, via_outer)
        r = t_native_member(ci.native_base, name)
        if r is not None:
            kind, obj, owner = r[0], r[1], (r[2] if len(r) > 2 else None)
            e.ref = ("native", kind, owner, obj)
            if ctx.static and kind in ("property", "method", "signal"):
                if not (kind == "method" and getattr(obj, "static", False)):
                    srcw = {"property": "non-static variable", "method": "non-static function", "signal": "signal"}[kind]
                    self.static_err(ctx, e, srcw, name)
            if kind == "property":
                return obj
            if kind == "method":
                return gt.CALLABLE
            if kind == "signal":
                return gt.SIGNAL
            if kind == "constant":
                e.cv = cv_of_t(obj) if isinstance(obj, gt.T) and cv_of_t(obj) is not NOCONST else CONST_UNKNOWN
                return obj.with_(const=NOCONST) if isinstance(obj, gt.T) else obj
            if kind == "enum":
                return obj
            return UNSURE
        # globals
        if name in gt.BUILTIN_NAMES:
            if can_be_builtin:
                return gt.builtin(name).as_meta()
            self.err(ctx, e, "builtin-as-value", "Builtin type cannot be used as a name on its own.")
            return UNSURE
        c = API.cls(name)
        if c is not None and name not in gt.BUILTIN_NAMES and name not in API.builtins:
            if name in API.globals.singletons or c.kind == "singleton":
                e.cv = NOCONST
                return gt.native(name)
            return gt.native(name).as_meta()
        sc = self.project.global_class(name)
        if sc is not None:
            self.ensure_bases(sc)
            if sc.main is not None:
                return gt.script(sc.main, sc.class_name or name).as_meta()
        if name in self.project.autoloads:
            asc = self.project.autoload_script(name)
            if asc is not None and asc.main is not None:
                self.ensure_bases(asc)
                return gt.script(asc.main, asc.class_name or name)
            return gt.native("Node")
        if name in API.globals.singletons:
            return gt.native(API.globals.singletons[name])
        if name in API.globals.constants:
            tc = t_global_constant(name)
            const = API.globals.constants[name]
            try:
                v = const.value
                v = int(v) if const.type in (None, "", "int") and str(v).lstrip("-").isdigit() else (float(v) if name in ("PI", "TAU", "INF", "NAN") else v)
            except (ValueError, TypeError):
                v = CONST_UNKNOWN
            e.cv = v if isinstance(v, (int, float)) else CONST_UNKNOWN
            if isinstance(tc, gt.T):
                return tc.with_const(NOCONST) if tc.const is not NOCONST else tc
            if name in ("PI", "TAU", "INF", "NAN"):
                return gt.FLOAT
            return gt.INT
        if name in API.globals.enums:
            if not can_be_builtin:
                self.err(ctx, e, "enum-misuse", 'Global enum "%s" cannot be used on its own.' % name)
                return UNSURE
            tc = t_global_constant(name)
            return tc if isinstance(tc, gt.T) else UNSURE
        if name in API.globals.functions or name in API.gdscript.functions:
            e.cv = CONST_UNKNOWN
            return gt.CALLABLE
        if name == "Variant" and can_be_builtin:
            return gt.VARIANT.as_meta()
        self.err(ctx, e, "undefined-identifier", 'Identifier "%s" not declared in the current scope.' % name)
        return gt.WEAK

    def static_err(self, ctx, e, what, name):
        fn = self.enclosing_fn_name(ctx)
        if fn is not None:
            self.err(ctx, e, "static-instance", 'Cannot access %s "%s" from the static function "%s()".' % (what, name, fn))
        else:
            self.err(ctx, e, "static-instance", 'Cannot access %s "%s" from a static variable initializer.' % (what, name))

    def member_value(self, m, e, ctx, via_outer):
        k = m.kind
        if k == "var":
            if ctx.static and not m.static and not via_outer:
                self.static_err(ctx, e, "non-static variable", m.name)
            m.used = True
            return m.type
        if k == "const":
            cv = self.member_cv(m)
            e.cv = cv
            return m.type
        if k == "func":
            if ctx.static and not m.static and not via_outer:
                self.static_err(ctx, e, "non-static function", m.name)
            return gt.CALLABLE
        if k == "signal":
            if ctx.static and not via_outer:
                self.static_err(ctx, e, "signal", m.name)
            m.used = True
            return gt.SIGNAL
        if k == "enum":
            return m.type
        if k == "enum_value":
            e.cv = self.member_cv(m)
            return m.type
        if k == "class":
            return m.type
        return UNSURE

    # ------------------------------------------------------------------ attributes
    def _attr(self, e, ctx, expect):
        obj = e.obj
        if isinstance(obj, Name):
            obj.cv = NOCONST
            bt = self.resolve_name(obj.name, obj, ctx, can_be_builtin=True)
            obj.t = bt
        else:
            bt = self.expr(obj, ctx)
        return self.attr_of(e, bt, e.name, ctx)

    def builtin_has(self, tname, name):
        c = API.builtins.get(tname)
        if c is None:
            return None
        return name in c.members or name in c.methods or name in c.constants or name in c.enums

    def attr_of(self, e, bt, name, ctx, as_call=False):
        """Type of `base.name` where `base` has type `bt`. Sets e.ref/e.cv; reports unknown members."""
        if bt.kind == "variant" or bt.kind in ("null", "void"):
            return gt.WEAK if (bt.kind == "variant" and not is_unsure(bt)) else UNSURE
        if not bt.hard:
            # weak but typed (untyped variable holding a known type): no errors, no type
            return UNSURE
        k = bt.kind
        if k == "builtin":
            if bt.meta:
                return self.builtin_meta_attr(e, bt, name, ctx)
            if bt.name == "Dictionary":
                if bt.args and len(bt.args) == 2 and name not in (API.builtins["Dictionary"].methods if "Dictionary" in API.builtins else ()):
                    return bt.args[1]
                if name in (API.builtins["Dictionary"].methods if "Dictionary" in API.builtins else ()):
                    return gt.CALLABLE
                return gt.WEAK
            mt = t_member_type(bt, name)
            if mt is not None:
                return mt
            has = self.builtin_has(bt.name, name)
            if has is False:
                self.err(ctx, e, "unknown-member", 'Cannot find member "%s" in base "%s".' % (name, gt.type_name(bt)))
                return gt.WEAK
            bm = t_builtin_method(bt, name)
            if bm is not None or has:
                return gt.CALLABLE
            return UNSURE
        if k == "enum":
            if bt.meta:
                info = bt.info
                if info is not None and hasattr(info, "node") and getattr(info, "node", None) is not None:
                    self.ensure_enum(info)
                vals = info.values if info is not None else {}
                if name in vals:
                    v = vals[name]
                    if v is not None:
                        e.cv = v
                    return gt.enum_(info, bt.name)
                if name in ("keys", "values", "size", "has", "get", "find_key", "is_empty", "hash", "duplicate", "merged", "has_all", "keys", "values"):
                    return gt.CALLABLE
                if vals or info is not None:
                    self.err(ctx, e, "enum-misuse", 'Cannot find member "%s" in base "%s".' % (name, bt.name))
                return UNSURE
            return UNSURE
        if k == "native":
            return self.native_attr(e, bt, name, ctx)
        if k == "script":
            return self.script_attr(e, bt, name, ctx)
        return UNSURE

    def builtin_meta_attr(self, e, bt, name, ctx):
        c = API.builtins.get(bt.name)
        mt = t_member_type(bt, name)
        if mt is not None:
            if isinstance(mt, gt.T) and cv_of_t(mt) is not NOCONST:
                e.cv = cv_of_t(mt)
            else:
                e.cv = CONST_UNKNOWN if (c is not None and name in c.constants) else NOCONST
            return mt
        if c is not None:
            if name in c.constants:
                e.cv = CONST_UNKNOWN
                tt = c.constants[name]
                return t_from_api(getattr(tt, "type", "") or bt.name)
            if name in c.enums:
                return UNSURE
            for en in c.enums.values():
                if name in getattr(en, "values", {}):
                    e.cv = en.values[name] if isinstance(en.values[name], int) else CONST_UNKNOWN
                    return gt.INT
            if name in c.methods:
                return gt.CALLABLE
            self.err(ctx, e, "unknown-member", 'Cannot find member "%s" in base "%s".' % (name, bt.name))
            return gt.WEAK
        return UNSURE

    def native_attr(self, e, bt, name, ctx):
        cls = bt.name
        r = t_native_member(cls, name)
        if bt.meta:
            if r is not None:
                kind, obj = r[0], r[1]
                e.ref = ("native", kind, r[2] if len(r) > 2 else None, obj)
                if kind == "constant":
                    if isinstance(obj, gt.T) and cv_of_t(obj) is not NOCONST:
                        e.cv = cv_of_t(obj)
                    else:
                        e.cv = CONST_UNKNOWN
                    return obj
                if kind == "enum":
                    return obj
                if kind == "method":
                    return gt.CALLABLE
                return obj if isinstance(obj, gt.T) else UNSURE
            self.err(ctx, e, "unknown-member", 'Cannot find member "%s" in base "%s".' % (name, cls))
            return gt.WEAK
        if r is not None:
            kind, obj = r[0], r[1]
            e.ref = ("native", kind, r[2] if len(r) > 2 else None, obj)
            if kind == "property":
                return obj
            if kind == "method":
                return gt.CALLABLE
            if kind == "signal":
                return gt.SIGNAL
            if kind == "constant":
                if isinstance(obj, gt.T) and cv_of_t(obj) is not NOCONST:
                    e.cv = cv_of_t(obj)
                else:
                    e.cv = CONST_UNKNOWN
                return obj
            if kind == "enum":
                return obj
            return UNSURE
        gp = self.getter_prop(cls, name)
        if gp is not None:
            return gp
        self.runtime_unknown(ctx, e, bt, name, "property")
        return gt.WEAK

    def getter_prop(self, cls, name):
        """Engine properties without documentation exist when a getter/setter method does (`KinematicCollision2D.collider`)."""
        for pre in ("get_", "is_", "has_"):
            r = t_native_member(cls, pre + name)
            if r is not None and r[0] == "method":
                sig = r[1]
                if not sig.params:
                    return sig.ret if sig.ret is not None and sig.ret.kind != "void" else UNSURE
        r = t_native_member(cls, "set_" + name)
        if r is not None and r[0] == "method":
            return UNSURE
        return None

    def script_attr(self, e, bt, name, ctx):
        ci = bt.info
        if ci is None:
            return UNSURE
        self.ensure_bases(ci.script)
        m = ci.find(name)
        if bt.meta:
            if name == "new":
                return gt.CALLABLE
            if m is not None:
                e.ref = m
                k = m.kind
                if k == "const":
                    e.cv = self.member_cv(m)
                    return m.type
                if k in ("enum", "class"):
                    return m.type
                if k == "enum_value":
                    e.cv = self.member_cv(m)
                    return m.type
                if k == "var" and m.static:
                    return m.type
                if k == "func" and m.static:
                    return gt.CALLABLE
                if k == "func":
                    return gt.CALLABLE
            r = t_native_member(ci.native_base, name)
            if r is not None and r[0] in ("constant", "enum", "method"):
                if r[0] == "constant":
                    e.cv = cv_of_t(r[1]) if isinstance(r[1], gt.T) and cv_of_t(r[1]) is not NOCONST else CONST_UNKNOWN
                    return r[1]
                return r[1] if r[0] == "enum" else gt.CALLABLE
            self.err(ctx, e, "unknown-member", 'Cannot find member "%s" in base "%s".' % (name, bt.name))
            return gt.WEAK
        if m is not None:
            e.ref = m
            k = m.kind
            if k == "var":
                return m.type
            if k == "const":
                e.cv = self.member_cv(m)
                return m.type
            if k == "func":
                return gt.CALLABLE
            if k == "signal":
                return gt.SIGNAL
            return m.type
        r = t_native_member(ci.native_base, name)
        if r is not None:
            kind, obj = r[0], r[1]
            e.ref = ("native", kind, r[2] if len(r) > 2 else None, obj)
            if kind == "property":
                return obj
            if kind == "method":
                return gt.CALLABLE
            if kind == "signal":
                return gt.SIGNAL
            if kind == "constant":
                e.cv = cv_of_t(obj) if isinstance(obj, gt.T) and cv_of_t(obj) is not NOCONST else CONST_UNKNOWN
                return obj
            return obj if isinstance(obj, gt.T) else UNSURE
        gp = self.getter_prop(ci.native_base, name)
        if gp is not None:
            return gp
        self.runtime_unknown(ctx, e, bt, name, "property")
        return gt.WEAK

    def runtime_unknown(self, ctx, e, bt, name, what):
        """Missing member on a hard-typed native/script receiver: Godot loads the script but raises when it runs."""
        if bt.kind == "script":
            ci = bt.info
            if ci is None:
                return
            for c in ci.chain():
                for dyn in ("_get", "_set", "_get_property_list", "_property_get_revert"):
                    if dyn in c.members:
                        return
                if what == "function" and ("has_method" in c.members or "call" in c.members):
                    return
            native = ci.native_base
        else:
            native = bt.name
        if API.cls(native) is None:
            return
        dn = descendant_member_names(native)
        if name in dn or ("get_" + name) in dn or ("set_" + name) in dn or ("is_" + name) in dn or ("has_" + name) in dn:
            return
        if self.declared_anywhere(name):
            return
        if name.startswith("@"):
            return
        base = bt.name
        if what == "function":
            msg = "Invalid call. Nonexistent function '%s' in base '%s' (Godot loads the script but raises when this runs)." % (name, base)
        else:
            msg = "Invalid access to property or key '%s' on a base object of type '%s' (Godot loads the script but raises when this runs)." % (name, base)
        self.err(ctx, e, "unknown-member", msg)

    # ------------------------------------------------------------------ subscript
    def _index(self, e, ctx, expect):
        bt = self.expr(e.obj, ctx)
        it = self.expr(e.index, ctx)
        if not known(bt):
            return gt.WEAK if (bt.kind == "variant" and not is_unsure(bt)) else UNSURE
        if bt.meta:
            return UNSURE
        if bt.kind == "builtin" and bt.name == "Dictionary" and not bt.args:
            return gt.WEAK
        bc, ic = e.obj.cv, e.index.cv
        if isinstance(bc, (list, str)) and isinstance(ic, int) and not isinstance(ic, bool) and not isinstance(bc, bool):
            n = len(bc)
            if not (-n <= ic < n):
                self.err(ctx, e.index, "subscript", 'Cannot get index "%s" from "%s".' % (ic, self.cv_str(bc)))
                return gt.WEAK
        r = t_index(bt, it)
        res, msg = (r if isinstance(r, tuple) else (r, None))
        if msg is not None:
            code = "subscript"
            if bt.kind == "builtin" and bt.name == "Dictionary" and bt.args:
                code = "typed-dict"
            self.err(ctx, e, code, msg)
            return gt.WEAK
        return res if res is not None else UNSURE

    def cv_str(self, v):
        if isinstance(v, list):
            return "[" + ", ".join(self.cv_str(x) for x in v) + "]"
        if isinstance(v, str):
            return v
        return str(v)

    # ------------------------------------------------------------------ operators
    def _un(self, e, ctx, expect):
        t = self.expr(e.x, ctx)
        cv = e.x.cv
        if e.op == "not":
            if cv is not NOCONST and cv is not CONST_UNKNOWN:
                e.cv = not bool(cv)
            elif cv is CONST_UNKNOWN:
                e.cv = CONST_UNKNOWN
            return gt.BOOL
        if cv is not NOCONST and cv is not CONST_UNKNOWN and _is_num(cv):
            e.cv = -cv if e.op == "-" else (cv if e.op == "+" else (~cv if isinstance(cv, int) else NOCONST))
        elif cv is CONST_UNKNOWN:
            e.cv = CONST_UNKNOWN
        if not known(t):
            return gt.WEAK if (t.kind == "variant" and not is_unsure(t)) else UNSURE
        if t.meta:
            return UNSURE
        r = t_unary(e.op, t)
        if r is None:
            self.err(ctx, e, "operator", 'Invalid operand of type "%s" for unary operator "%s".' % (gt.type_name(t), e.op))
            return UNSURE
        return r

    def _bin(self, e, ctx, expect):
        op = e.op
        lt = self.expr(e.a, ctx)
        rt = self.expr(e.b, ctx)
        ca, cb = e.a.cv, e.b.cv
        # integer division warning (does not need hard types)
        if op == "/" and is_int_like(lt) and not lt.meta and (is_int_like(rt) or (rt.kind == "builtin" and rt.name == lt.name)):
            self.warn(ctx, e, "integer-division", "Integer division. Decimal part will be discarded.")
        # constants
        if ca is not NOCONST and cb is not NOCONST:
            if ca is CONST_UNKNOWN or cb is CONST_UNKNOWN:
                e.cv = CONST_UNKNOWN
            else:
                try:
                    v = fold_binary(op, ca, cb)
                except ZeroDivisionError:
                    v = NOCONST
                    self.err(ctx, e, "operator", "Division by zero error in operator '%s'." % op)
                if v is not NOCONST:
                    e.cv = v
                elif op in ("and", "or"):
                    e.cv = NOCONST
                else:
                    e.cv = CONST_UNKNOWN
        if op in ("and", "or"):
            return gt.BOOL
        if op == "in":
            if known(lt) and known(rt) and not lt.meta and not rt.meta:
                if t_binary("in", lt, rt) is None:
                    self.err(ctx, e, "operator", 'Invalid operands "%s" and "%s" for "in" operator.' % (gt.type_name(lt), gt.type_name(rt)))
            return gt.BOOL
        if lt.kind == "null" or rt.kind == "null":
            if op in ("==", "!="):
                return gt.BOOL
        if lt.kind == "variant" or rt.kind == "variant":
            return gt.WEAK if (lt.kind == "variant" and not is_unsure(lt)) or (rt.kind == "variant" and not is_unsure(rt)) else UNSURE
        if op == "%" and lt.kind == "builtin" and lt.name in ("String", "StringName") and not lt.meta:
            return gt.STRING
        if not (known(lt) and known(rt)) or lt.meta or rt.meta:
            return UNSURE
        r = t_binary(op, lt, rt)
        if r is None:
            self.err(ctx, e, "operator", 'Invalid operands "%s" and "%s" for "%s" operator.' % (gt.type_name(lt), gt.type_name(rt), op))
            return UNSURE
        if isinstance(r, gt.T):
            return r.with_(const=NOCONST) if r.const is not NOCONST else r
        return UNSURE

    # ------------------------------------------------------------------ is / as / ternary
    def _is(self, e, ctx, expect):
        ot = self.expr(e.x, ctx)
        tt = self.resolve_type(ctx.ci, e.type, ctx, report=True)
        if tt is not None and known(ot) and known(tt) and not ot.meta and not tt.meta:
            if gt.check_type_test(ot, tt) == "impossible":
                self.err(ctx, e.x, "type-test", 'Expression is of type "%s" so it can\'t be of type "%s".' % (gt.type_name(ot), gt.type_name(tt)))
        return gt.BOOL

    def _cast(self, e, ctx, expect):
        ct = self.resolve_type(ctx.ci, e.type, ctx, report=True)
        ot = self.expr(e.x, ctx, ct if (ct is not None and isinstance(e.x, (ArrayE, DictE))) else None)
        if ct is None:
            return UNSURE
        if ct.kind != "variant" and known(ot) and not ot.meta and not ct.meta:
            try:
                verdict = gt.check_cast(ot, ct)
            except NotImplementedError:
                verdict = "ok"
            if verdict == "invalid":
                self.err(ctx, e.type, "cast", 'Invalid cast. Cannot convert from "%s" to "%s".' % (gt.type_name(ot), gt.type_name(ct)))
        if ct.meta:
            return UNSURE
        return ct if ct.hard else ct.with_(hard=True)

    def _tern(self, e, ctx, expect):
        self.expr(e.cond, ctx)
        ta = self.expr(e.a, ctx, expect)
        tb = self.expr(e.b, ctx, expect)
        cc, ca, cb = e.cond.cv, e.a.cv, e.b.cv
        if cc is not NOCONST and ca is not NOCONST and cb is not NOCONST:
            if cc is CONST_UNKNOWN or ca is CONST_UNKNOWN or cb is CONST_UNKNOWN:
                e.cv = CONST_UNKNOWN
            else:
                e.cv = ca if cc else cb
        if ta.kind == "variant" or tb.kind == "variant":
            return gt.WEAK if (ta.kind == "variant" and not is_unsure(ta)) or (tb.kind == "variant" and not is_unsure(tb)) else UNSURE
        if ta.meta or tb.meta:
            return UNSURE
        res, incompatible = gt.ternary_type(ta, tb)
        if incompatible:
            if known(ta) and known(tb):
                self.warn(ctx, e, "incompatible-ternary", "Values of the ternary operator are not mutually compatible.")
            return UNSURE if not (known(ta) and known(tb)) else gt.WEAK
        return res

    # ------------------------------------------------------------------ arrays / dictionaries
    def _array(self, e, ctx, expect):
        elem = None
        if expect is not None and expect.kind == "builtin" and expect.name == "Array" and expect.args and known(expect):
            elem = expect.args[0]
        all_const = True
        bad = False
        ets = []
        for it in e.items:
            t = self.expr(it, ctx, elem if elem is not None and isinstance(it, (ArrayE, DictE)) else None)
            ets.append(t)
            if it.cv is NOCONST:
                all_const = False
        if all_const:
            vals = [it.cv for it in e.items]
            e.cv = vals if all(v is not CONST_UNKNOWN for v in vals) else CONST_UNKNOWN
        if elem is not None and elem.kind != "variant":
            for it, t in zip(e.items, ets):
                if not known(t) or t.meta:
                    continue
                if not t_compat(elem, t, True):
                    if t_compat(t, elem):
                        continue
                    self.err(ctx, it, "typed-array", 'Cannot have an element of type "%s" in an array of type "Array[%s]".' % (gt.type_name(t), gt.type_name(elem)))
                    bad = True
                    break
            return gt.array_of(elem) if not bad else gt.ARRAY
        return gt.ARRAY

    def _dict(self, e, ctx, expect):
        kt = vt = None
        if expect is not None and expect.kind == "builtin" and expect.name == "Dictionary" and len(expect.args) == 2 and known(expect):
            kt, vt = expect.args
        all_const = True
        seen = {}
        ktypes = []
        vtypes = []
        for k, v in e.items:
            t1 = self.expr(k, ctx)
            t2 = self.expr(v, ctx, vt if vt is not None and isinstance(v, (ArrayE, DictE)) else None)
            ktypes.append(t1)
            vtypes.append(t2)
            if k.cv is NOCONST or v.cv is NOCONST:
                all_const = False
            kc = k.cv
            if kc is not NOCONST and kc is not CONST_UNKNOWN and isinstance(kc, (int, str, float, bool)):
                key = (type(kc).__name__ if not isinstance(kc, str) else "str", kc)
                if key in seen:
                    self.err(ctx, k, "dup-key", 'Key "%s" was already used in this dictionary (at line %d).' % (kc, seen[key]))
                else:
                    seen[key] = v.line
        if all_const:
            e.cv = CONST_UNKNOWN
        if kt is not None:
            bad = False
            for (k, v), a, b in zip(e.items, ktypes, vtypes):
                if known(a) and not a.meta and kt.kind != "variant" and not t_compat(kt, a, True) and not t_compat(a, kt):
                    self.err(ctx, k, "typed-dict", 'Cannot have a key of type "%s" in a dictionary of type "Dictionary[%s, %s]".' % (gt.type_name(a), gt.type_name(kt), gt.type_name(vt)))
                    bad = True
                    break
                if known(b) and not b.meta and vt.kind != "variant" and not t_compat(vt, b, True) and not t_compat(b, vt):
                    self.err(ctx, v, "typed-dict", 'Cannot have a value of type "%s" in a dictionary of type "Dictionary[%s, %s]".' % (gt.type_name(b), gt.type_name(kt), gt.type_name(vt)))
                    bad = True
                    break
            if not bad:
                return gt.dict_of(kt, vt)
        return gt.DICTIONARY

    # ------------------------------------------------------------------ lambda / await / get_node / preload
    def _lambda(self, e, ctx, expect):
        fn = e.fn
        self.analyze_func_body(ctx.ci, fn, static=ctx.static, parent_ctx=ctx, is_lambda=True)
        e.cv = NOCONST
        return gt.CALLABLE

    def _await(self, e, ctx, expect):
        ctx.has_await = True
        x = e.x
        if isinstance(x, Call):
            t = self.call_expr(x, ctx, is_await=True)
        else:
            t = self.expr(x, ctx)
        sig_target = t.kind == "builtin" and t.name == "Signal" and not t.meta
        coroutine = isinstance(x, Call) and isinstance(getattr(x, "ref", None), gt.Sig) and x.ref.is_coroutine
        if known(t) and not sig_target and not coroutine and not t.meta:
            self.warn(ctx, e, "redundant-await", '"await" keyword is unnecessary because the expression isn\'t a coroutine nor a signal.')
        if sig_target or t.kind == "variant":
            return gt.WEAK if sig_target else t
        return t.with_(const=NOCONST) if t.const is not NOCONST else t

    def _getnode(self, e, ctx, expect):
        ch = "$" if e.dollar else "%"
        if not self.class_is_node(ctx.ci):
            self.err(ctx, e, "get-node-misuse", 'Cannot use shorthand "get_node()" notation ("%s") on a class that isn\'t a node.' % ch)
            return gt.WEAK
        if ctx.static:
            self.err(ctx, e, "static-instance", 'Cannot use shorthand "get_node()" notation ("%s") in a static function.' % ch)
            return gt.WEAK
        return gt.native("Node")

    PRELOAD_TYPES = {
        ".tscn": "PackedScene", ".scn": "PackedScene", ".glb": "PackedScene", ".gltf": "PackedScene", ".fbx": "PackedScene",
        ".png": "Texture2D", ".jpg": "Texture2D", ".jpeg": "Texture2D", ".webp": "Texture2D", ".svg": "Texture2D", ".exr": "Texture2D",
        ".hdr": "Texture2D", ".bmp": "Texture2D", ".tga": "Texture2D",
        ".wav": "AudioStream", ".ogg": "AudioStream", ".mp3": "AudioStream",
        ".gdshader": "Shader", ".gdshaderinc": "ShaderInclude", ".json": "JSON", ".tres": "Resource", ".res": "Resource",
        ".ttf": "FontFile", ".otf": "FontFile", ".woff": "FontFile", ".woff2": "FontFile", ".obj": "Mesh", ".csv": "Translation",
        ".txt": "Resource", ".theme": "Theme", ".material": "Material",
    }

    def _preload(self, e, ctx, expect):
        pt = self.expr(e.path, ctx)
        cv = e.path.cv
        if cv is NOCONST or cv is CONST_UNKNOWN:
            self.err(ctx, e.path, "bad-path", "Preloaded path must be a constant string.")
            return UNSURE
        if not isinstance(cv, str):
            self.err(ctx, e.path, "bad-path", "Preloaded path must be a constant string.")
            return UNSURE
        e.cv = CONST_UNKNOWN
        return self.resource_type(ctx, e.path, cv, preload=True)

    def resource_path_exists(self, ctx, path):
        pro = self.project
        if path.startswith("uid://"):
            return True
        if path.startswith("res://"):
            return os.path.exists(pro.to_fs(path))
        base = ctx.ci.script.path
        if base.startswith("res://"):
            d = os.path.dirname(pro.to_fs(base))
        else:
            d = os.path.dirname(os.path.abspath(base)) if os.path.isabs(base) or os.path.exists(base) else (pro.root or "")
        return os.path.exists(os.path.normpath(os.path.join(d, path)))

    def resource_type(self, ctx, node, path, preload):
        ext = os.path.splitext(path)[1].lower()
        if not self.resource_path_exists(ctx, path):
            shown = path
            if not path.startswith("res://"):
                base = ctx.ci.script.path
                d = os.path.dirname(base) if base.startswith("res://") else ""
                shown = os.path.normpath(os.path.join(d, path)) if d else path
                if base.startswith("res://"):
                    shown = "res://" + shown[6:] if shown.startswith("res:/") and not shown.startswith("res://") else shown
            if preload:
                self.err(ctx, node, "bad-path", 'Preload file "%s" does not exist.' % shown)
            else:
                self.err(ctx, node, "bad-path", "Cannot open file '%s'." % shown)
            return UNSURE if preload else gt.native("Resource")
        if ext == ".gd":
            sc = self.project.get_script(path, ctx.ci.script)
            if sc is not None and sc.main is not None:
                self.ensure_bases(sc)
                return gt.script(sc.main, sc.class_name or os.path.basename(sc.path)).as_meta()
            return UNSURE
        cn = self.PRELOAD_TYPES.get(ext)
        if cn is not None:
            return gt.native(cn)
        return gt.native("Resource")

    # ------------------------------------------------------------------ assignment
    def _assign(self, e, ctx, expect):
        return self.assign_expr(e, ctx)

    _H = {}


ExprMixin._H = {
    Lit: ExprMixin._lit,
    SelfE: ExprMixin._self,
    Name: ExprMixin._name,
    Attr: ExprMixin._attr,
    Index: ExprMixin._index,
    Un: ExprMixin._un,
    Bin: ExprMixin._bin,
    IsE: ExprMixin._is,
    Cast: ExprMixin._cast,
    Tern: ExprMixin._tern,
    ArrayE: ExprMixin._array,
    DictE: ExprMixin._dict,
    LambdaE: ExprMixin._lambda,
    AwaitE: ExprMixin._await,
    GetNodeE: ExprMixin._getnode,
    PreloadE: ExprMixin._preload,
    Assign: ExprMixin._assign,
}

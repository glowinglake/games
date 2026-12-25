"""Call analysis of the body analyzer: constructors, utility functions, self calls, method calls, super calls,
argument validation and the signal helpers (emit/connect arity)."""
import os

import gdapi
import gdclass
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdanalyze_base import *  # noqa: F401,F403
from gdanalyze_base import (API, NOCONST, CONST_UNKNOWN, UNSURE, Local, FnCtx, known, is_unsure, t_native_member,
                            t_builtin_method, t_constructor_sigs, t_utility, t_compat, t_check_assign, t_virtuals,
                            native_is_sub, t_from_api, descendant_member_names)

# Utility functions that Godot never folds at analysis time or that must not count as constant expressions.
IMPURE = {"print", "prints", "printt", "print_rich", "printerr", "printraw", "print_debug", "print_stack", "push_error",
          "push_warning", "randf", "randi", "randomize", "randf_range", "randi_range", "randfn", "rand_from_seed", "seed",
          "load", "get_stack", "assert", "instance_from_id", "is_instance_valid", "is_instance_of", "weakref", "range",
          "rid_allocate", "rid_from_int64", "str_to_var", "bytes_to_var", "bytes_to_var_with_objects", "var_to_bytes",
          "var_to_bytes_with_objects", "type_exists", "dict_to_inst", "inst_to_dict", "typeof", "error_string",
          "is_same"}
TYPED_ARRAY_ARG = {"append": 0, "push_back": 0, "push_front": 0, "insert": 1, "fill": 0}
VALUE_CTORS_NOT_CONST = {"Array", "Dictionary", "Callable", "Signal", "RID", "PackedByteArray", "PackedInt32Array",
                         "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array", "PackedStringArray",
                         "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array"}


class CallMixin:
    # ------------------------------------------------------------------ entry
    def _call(self, e, ctx, expect):
        return self.call_expr(e, ctx, False, False, expect)

    def call_expr(self, e, ctx, is_root=False, is_await=False, expect=None):
        e.cv = NOCONST
        fn = e.fn
        if isinstance(fn, SuperE):
            t = self.call_super(e, ctx, is_root, is_await)
        elif isinstance(fn, Name):
            t = self.call_name(e, ctx, is_root, is_await, expect)
        elif isinstance(fn, Attr):
            t = self.call_attr(e, ctx, is_root, is_await, expect)
        else:
            for a in e.args:
                self.expr(a, ctx)
            t = UNSURE
        e.t = t
        try:
            self.string_name_checks(e, ctx)
        except (AttributeError, TypeError):
            pass
        return t

    # ------------------------------------------------------------------ string names of methods and properties
    def check_name_literal(self, ctx, node, base_t, lit, what):
        """`Callable(obj, "m")`, `obj.call_deferred("m")`, `tween_property(obj, "p", ...)`: the literal must name something that exists."""
        if not isinstance(lit, str) or lit == "" or base_t is None or not known(base_t) or base_t.meta:
            return
        if base_t.kind not in ("native", "script"):
            return
        name = lit.split(":", 1)[0] if what == "property" else lit
        if "/" in name or name.startswith("@") or name == "":
            return
        if name in self.guard_names(ctx.ci.script):
            return  # defensive `if obj.has_method("name"): obj.call("name")` style coupling
        if base_t.kind == "script":
            ci = base_t.info
            if ci is None:
                return
            self.ensure_bases(ci.script)
            if ci.find(name) is not None:
                return
            for c in ci.chain():
                for dyn in ("_get", "_set", "_get_property_list", "_property_get_revert", "has_method"):
                    if dyn in c.members:
                        return
            native = ci.native_base
        else:
            native = base_t.name
        if API.cls(native) is None:
            return
        dn = descendant_member_names(native)
        if name in dn or (what == "property" and (("get_" + name) in dn or ("set_" + name) in dn or ("is_" + name) in dn)):
            return
        if t_native_member(native, name) is not None or self.declared_anywhere(name):
            return
        self.err(ctx, node, "unknown-member", '%s "%s" does not exist on "%s": Godot raises when this runs.' % ("Method" if what == "method" else "Property", name, base_t.name))

    _guards = {}

    def guard_names(self, script):
        g = self._guards.get(script.path)
        if g is None:
            import re
            g = set(re.findall(r"has_method\(\s*[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']", script.text))
            g.update(re.findall(r"has_signal\(\s*[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']", script.text))
            self._guards[script.path] = g
        return g

    def string_name_checks(self, e, ctx):
        fn = e.fn
        if isinstance(fn, Name) and fn.name in ("call_deferred", "call", "callv") and e.args and not ctx.static:
            self.check_name_literal(ctx, e.args[0], gt.script(ctx.ci, ctx.ci.display_name), e.args[0].cv, "method")
        elif isinstance(fn, Name) and fn.name == "Callable" and len(e.args) == 2 and ctx.scope.lookup("Callable") is None:
            self.check_name_literal(ctx, e.args[1], getattr(e.args[0], "t", None), e.args[1].cv, "method")
        elif isinstance(fn, Attr):
            nm = fn.name
            recv_t = getattr(fn.obj, "t", None)
            if nm in ("call_deferred", "call", "callv") and e.args:
                self.check_name_literal(ctx, e.args[0], recv_t, e.args[0].cv, "method")
            elif nm in ("tween_property", "tween_method") and len(e.args) >= 2:
                tgt_t = getattr(e.args[0], "t", None)
                if nm == "tween_property":
                    self.check_name_literal(ctx, e.args[1], tgt_t, e.args[1].cv, "property")
                else:
                    pass

    # ------------------------------------------------------------------ helpers
    def analyze_args(self, e, ctx, sig=None):
        ats = []
        for i, a in enumerate(e.args):
            exp = None
            if sig is not None and i < len(sig.params):
                pt = sig.params[i].type
                if known(pt) and pt.kind == "builtin" and pt.name in ("Array", "Dictionary") and isinstance(a, (ArrayE, DictE)):
                    exp = pt
            ats.append(self.expr(a, ctx, exp))
        return ats

    def validate_args(self, e, ctx, sig, ats, name):
        n = len(e.args)
        params = sig.params
        if n < sig.min_args:
            self.err(ctx, e, "arg-count", 'Too few arguments for "%s()" call. Expected at least %d but received %d.' % (name, sig.min_args, n))
        if not sig.vararg and n > len(params):
            self.err(ctx, e.args[len(params)], "arg-count", 'Too many arguments for "%s()" call. Expected at most %d but received %d.' % (name, len(params), n))
        for i, (a, at) in enumerate(zip(e.args, ats)):
            if i >= len(params):
                break
            pt = params[i].type
            if not known(pt) or pt.kind == "variant":
                continue
            if not known(at) or at.meta or pt.meta:
                continue
            verdict, detail = t_check_assign(pt, at, a.cv)
            if verdict == "mismatch":
                self.err(ctx, a, "arg-type", 'Invalid argument for "%s()" function: argument %d should be "%s" but is "%s".'
                         % (name, i + 1, gt.type_name(pt), gt.type_name(at)))
            elif verdict == "narrowing":
                self.warn(ctx, a, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")
            elif verdict == "unsafe-array" and not isinstance(a, ArrayE):
                self.unsafe_array_warn(ctx, a, pt, at)

    def ret_of(self, sig, e, ctx, is_root, is_await, name):
        ret = sig.ret
        if sig.ret is not None and ret.kind == "void":
            if not is_root and not is_await:
                self.err(ctx, e, "void-value-use", 'Cannot get return value of call to "%s()" because it returns "void".' % name)
            return gt.VOID
        if sig.is_coroutine and not is_await and not is_root:
            self.err(ctx, e, "await-misuse", 'Function "%s()" is a coroutine, so it must be called with "await".' % name)
        return ret if ret is not None else UNSURE

    def arg_cv_all(self, e):
        return all(a.cv is not NOCONST for a in e.args)

    # ------------------------------------------------------------------ name calls
    def call_name(self, e, ctx, is_root, is_await, expect):
        fn = e.fn
        name = fn.name
        if name == "Object":
            self.analyze_args(e, ctx)
            self.err(ctx, e, "abstract-new", 'Invalid constructor "Object()", use "Object.new()" instead.')
            return UNSURE
        if name in gt.BUILTIN_NAMES and ctx.scope.lookup(name) is None and ctx.ci.find(name) is None:
            return self.call_builtin_ctor(e, ctx, name, expect)
        # a local variable that shadows nothing callable: Godot looks only at functions of self
        if name in API.globals.functions or name in API.gdscript.functions:
            if ctx.ci.find_func(name) is None and t_native_member(ctx.ci.native_base, name) is None:
                return self.call_utility(e, ctx, name, is_root, is_await)
        return self.call_self(e, ctx, name, is_root, is_await)

    def call_builtin_ctor(self, e, ctx, tname, expect):
        bt = gt.builtin(tname)
        ats = self.analyze_args(e, ctx)
        if tname == "Array" and len(e.args) == 4:
            return gt.ARRAY
        res = bt
        sigs = t_constructor_sigs(bt)
        allconst = self.arg_cv_all(e) and tname not in VALUE_CTORS_NOT_CONST
        if allconst:
            e.cv = CONST_UNKNOWN
        if not sigs:
            return res
        n = len(e.args)
        # a single weak/variant argument is always acceptable (resolved at run time)
        if n == 1 and (not known(ats[0]) or ats[0].meta):
            return res
        if n == 1 and ats[0].kind == "builtin" and ats[0].name == tname and not ats[0].meta:
            return res
        fits = [s for s in sigs if s.min_args <= n <= len(s.params)]
        if not fits:
            if allconst:
                mx = max(len(s.params) for s in sigs)
                mn = min((len(s.params) for s in sigs if len(s.params) > n), default=None)
                if n > mx:
                    self.err(ctx, e, "arg-count", 'Too many arguments for "%s()" constructor. Received %d but expected %d.' % (tname, n, mx))
                else:
                    self.err(ctx, e, "arg-count", 'Too few arguments for "%s()" constructor. Received %d but expected %d.' % (tname, n, mn if mn is not None else mx))
            else:
                self.err(ctx, e, "arg-type", 'No constructor of "%s" matches the signature "%s".' % (tname, self.sig_str(tname, ats)))
            return res
        for s in fits:
            ok = True
            for a, at, p in zip(e.args, ats, s.params):
                if not known(at) or at.meta or not known(p.type) or p.type.kind == "variant":
                    continue
                if not t_compat(p.type, at, True):
                    ok = False
                    break
            if ok:
                return res
        if any(not known(a) or a.meta for a in ats):
            return res
        if allconst and len(fits) >= 1:
            s = fits[0]
            for i, (at, p) in enumerate(zip(ats, s.params)):
                if known(p.type) and p.type.kind != "variant" and not t_compat(p.type, at, True):
                    self.err(ctx, e.args[i], "arg-type", 'Invalid argument for "%s()" constructor: argument %d should be "%s" but is "%s".'
                             % (tname, i + 1, gt.type_name(p.type), gt.type_name(at)))
                    return res
        self.err(ctx, e, "arg-type", 'No constructor of "%s" matches the signature "%s".' % (tname, self.sig_str(tname, ats)))
        return res

    def sig_str(self, tname, ats):
        return "%s(%s)" % (tname, ", ".join(gt.type_name(a) if known(a) or a.kind != "variant" else "Variant" for a in ats))

    def call_utility(self, e, ctx, name, is_root, is_await):
        sig = t_utility(name)
        if name == "range":
            ats = self.analyze_args(e, ctx)
            n = len(e.args)
            if n == 0:
                self.err(ctx, e, "arg-count", 'Invalid call for "range()" function. Expected at least 1 argument, none given.')
            elif n > 3:
                self.err(ctx, e, "arg-count", 'Invalid call for "range()" function. Expected at most 3 arguments, %d given.' % n)
            for a, at in zip(e.args, ats):
                if known(at) and not at.meta and not (at.kind == "builtin" and at.name in ("int", "float", "bool")) and at.kind != "enum":
                    self.err(ctx, a, "arg-type", 'Invalid argument for "range()" function: argument %d should be "int" but is "%s".' % (e.args.index(a) + 1, gt.type_name(at)))
            return gt.ARRAY
        if name == "load":
            ats = self.analyze_args(e, ctx, sig)
            if len(e.args) >= 1 and isinstance(e.args[0].cv, str) and e.args[0].cv.startswith("res://"):
                if not self.resource_path_exists(ctx, e.args[0].cv):
                    self.err(ctx, e.args[0], "bad-path", "Cannot open file '%s'." % e.args[0].cv)
            if sig is not None:
                self.validate_args(e, ctx, sig, ats, name)
            if len(e.args) >= 1 and isinstance(e.args[0].cv, str) and e.args[0].cv.endswith(".gd"):
                return gt.native("GDScript")
            return gt.native("Resource")
        ats = self.analyze_args(e, ctx, sig)
        if sig is None:
            return UNSURE
        self.validate_args(e, ctx, sig, ats, name)
        if name not in IMPURE and self.arg_cv_all(e) and sig.ret.kind != "void":
            e.cv = CONST_UNKNOWN
        e.ref = sig
        # known special results
        if name == "len":
            return gt.INT
        return self.ret_of(sig, e, ctx, is_root, is_await, name)

    # ------------------------------------------------------------------ implicit self calls
    def call_self(self, e, ctx, name, is_root, is_await):
        ci = ctx.ci
        m = ci.find(name)
        fn = e.fn
        fname = self.enclosing_fn_name(ctx)
        r = None
        if m is not None and m.kind == "func":
            sig = self.user_sig(m)
            fn.ref = m
            e.ref = sig
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            if ctx.static and not sig.static:
                if fname is not None:
                    self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" from the static function "%s()".' % (name, fname))
                else:
                    self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" from a static variable initializer.' % name)
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        if m is None:
            r = t_native_member(ci.native_base, name)
            if r is not None and r[0] == "method":
                sig = r[1]
                fn.ref = ("native", "method", r[2] if len(r) > 2 else None, sig)
                e.ref = sig
                ats = self.analyze_args(e, ctx, sig)
                self.validate_args(e, ctx, sig, ats, name)
                if ctx.static and not sig.static:
                    if fname is not None:
                        self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" from the static function "%s()".' % (name, fname))
                    else:
                        self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" from a static variable initializer.' % name)
                return self.ret_of(sig, e, ctx, is_root, is_await, name)
            if r is None and name in t_virtuals(ci.native_base):
                self.analyze_args(e, ctx)
                return UNSURE
        # something else called like a function
        ats = self.analyze_args(e, ctx)
        other_t = None
        if m is not None:
            other_t = m.type if m.kind in ("var", "const") else (gt.SIGNAL if m.kind == "signal" else None)
        elif r is not None:
            other_t = r[1] if r[0] in ("property",) and isinstance(r[1], gt.T) else (gt.SIGNAL if r[0] == "signal" else None)
        if other_t is not None and other_t.kind != "variant" and not other_t.meta:
            if other_t.kind == "builtin" and other_t.name == "Callable":
                self.err(ctx, fn, "not-callable", 'Name "%s" is a Callable. You can call it with "%s.call()" instead.' % (name, name))
            else:
                self.err(ctx, fn, "not-callable", 'Name "%s" called as a function but is a "%s".' % (name, gt.type_name(other_t)))
            return UNSURE
        if m is not None and m.kind in ("class", "enum", "enum_value"):
            self.err(ctx, fn, "not-callable", 'Member "%s" is not a function.' % name)
            return UNSURE
        self.err(ctx, fn, "unknown-function", 'Function "%s()" not found in base self.' % name)
        return gt.WEAK

    # ------------------------------------------------------------------ super
    def call_super(self, e, ctx, is_root, is_await):
        fn = e.fn
        ci = ctx.ci
        name = fn.name
        if name is None:
            c = ctx
            if ctx.is_lambda:
                self.err(ctx, e, "super-misuse", "Cannot use `super()` inside a lambda.")
                self.analyze_args(e, ctx)
                return UNSURE
            name = ctx.fn.name if ctx.fn is not None else None
            if name is None:
                self.analyze_args(e, ctx)
                return UNSURE
        m = ci.base.find(name) if ci.base is not None else None
        if m is not None and m.kind == "func":
            sig = self.user_sig(m)
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            e.ref = sig
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        r = t_native_member(ci.native_base, name)
        if r is not None and r[0] == "method":
            sig = r[1]
            ats = self.analyze_args(e, ctx, sig)
            if getattr(sig, "virtual", False) and name != "_init":
                self.err(ctx, e, "super-misuse", 'Cannot call the parent class\' virtual function "%s()" because it hasn\'t been defined.' % name)
                return UNSURE
            self.validate_args(e, ctx, sig, ats, name)
            e.ref = sig
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        self.analyze_args(e, ctx)
        if name == "_init" or name in t_virtuals(ci.native_base):
            if name != "_init":
                self.err(ctx, e, "super-misuse", 'Cannot call the parent class\' virtual function "%s()" because it hasn\'t been defined.' % name)
            return UNSURE
        self.err(ctx, e, "unknown-function", 'Function "%s()" not found in base self.' % name)
        return UNSURE

    # ------------------------------------------------------------------ attribute calls
    def call_attr(self, e, ctx, is_root, is_await, expect):
        fn = e.fn
        name = fn.name
        obj = fn.obj
        is_self = isinstance(obj, SelfE)
        if isinstance(obj, Name):
            obj.cv = NOCONST
            bt = self.resolve_name(obj.name, obj, ctx, can_be_builtin=True)
            obj.t = bt
        else:
            bt = self.expr(obj, ctx)
        fn.t = UNSURE
        fn.cv = NOCONST
        if name == "free" and is_self:
            self.analyze_args(e, ctx)
            self.err(ctx, e, "self-free", 'Calling "self.free()" can lead to bugs and crashes. Consider using "queue_free()" instead.')
            return gt.VOID
        # unknown / weak receivers
        if bt.kind in ("variant", "null", "void") or not bt.hard:
            self.analyze_args(e, ctx)
            if bt.kind == "variant" and not is_unsure(bt):
                return gt.WEAK
            return UNSURE
        k = bt.kind
        if k == "builtin":
            if bt.meta:
                return self.call_builtin_meta(e, ctx, bt, name, is_root, is_await)
            return self.call_builtin_value(e, ctx, bt, name, is_root, is_await, obj)
        if k == "enum":
            ats = self.analyze_args(e, ctx)
            return UNSURE
        if k == "native":
            if bt.meta:
                return self.call_native_meta(e, ctx, bt, name, is_root, is_await)
            return self.call_native_value(e, ctx, bt, name, is_root, is_await, is_self, obj)
        if k == "script":
            if bt.meta:
                return self.call_script_meta(e, ctx, bt, name, is_root, is_await)
            return self.call_script_value(e, ctx, bt, name, is_root, is_await, is_self, obj)
        self.analyze_args(e, ctx)
        return UNSURE

    # --- builtin types
    def call_builtin_meta(self, e, ctx, bt, name, is_root, is_await):
        c = API.builtins.get(bt.name)
        sig = t_builtin_method(bt, name)
        if sig is None and c is not None and name in c.methods:
            self.analyze_args(e, ctx)
            return UNSURE
        if sig is None:
            self.analyze_args(e, ctx)
            if c is not None:
                self.err(ctx, e, "unknown-member", 'Function "%s()" not found in base %s.' % (name, bt.name))
            return UNSURE
        ats = self.analyze_args(e, ctx, sig)
        e.ref = sig
        self.validate_args(e, ctx, sig, ats, name)
        if not sig.static:
            self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" on the class "%s" directly. Make an instance instead.' % (name, bt.name))
        if self.arg_cv_all(e) and bt.name not in VALUE_CTORS_NOT_CONST:
            e.cv = CONST_UNKNOWN
        return self.ret_of(sig, e, ctx, is_root, is_await, name)

    def call_builtin_value(self, e, ctx, bt, name, is_root, is_await, obj):
        c = API.builtins.get(bt.name)
        sig = t_builtin_method(bt, name)
        if sig is None and c is not None and name in c.methods:
            self.analyze_args(e, ctx)
            return UNSURE
        if sig is None:
            ats = self.analyze_args(e, ctx)
            if c is not None:
                if name in c.members:
                    self.err(ctx, e.fn, "not-callable", 'Name "%s" called as a function but is a "%s".' % (name, bt.name))
                else:
                    self.err(ctx, e, "unknown-member", 'Function "%s()" not found in base %s.' % (name, gt.type_name(bt)))
            return UNSURE
        e.ref = sig
        # signal and callable helpers
        if bt.name == "Signal":
            return self.call_signal_method(e, ctx, sig, name, obj, is_root, is_await)
        ats = self.analyze_args(e, ctx, sig)
        self.validate_args(e, ctx, sig, ats, name)
        if bt.name == "Array" and bt.args and name in TYPED_ARRAY_ARG:
            self.check_typed_array_arg(e, ctx, bt, name, ats)
        if obj.cv is not NOCONST and self.arg_cv_all(e) and bt.name not in VALUE_CTORS_NOT_CONST:
            e.cv = CONST_UNKNOWN
        return self.ret_of(sig, e, ctx, is_root, is_await, name)

    def check_typed_array_arg(self, e, ctx, bt, name, ats):
        i = TYPED_ARRAY_ARG[name]
        if i >= len(ats):
            return
        elem = bt.args[0]
        at = ats[i]
        if not known(at) or at.meta or not known(elem) or elem.kind == "variant":
            return
        if not t_compat(elem, at, True) and not t_compat(at, elem, True):
            self.err(ctx, e.args[i], "typed-array", 'Cannot %s a value of type "%s" in an array of type "%s": Godot raises when this runs.'
                     % (name, gt.type_name(at), gt.type_name(bt)))

    # --- native classes
    def call_native_meta(self, e, ctx, bt, name, is_root, is_await):
        cls = bt.name
        if name == "new":
            ats = self.analyze_args(e, ctx)
            c = API.cls(cls)
            if c is not None and c.kind == "singleton":
                self.err(ctx, e, "abstract-new", 'Cannot construct native class "%s" because it is an engine singleton.' % cls)
            elif c is not None and getattr(c, "instantiable", None) is False:
                self.err(ctx, e, "abstract-new", 'Native class "%s" cannot be constructed as it is abstract.' % cls)
            if e.args:
                self.err(ctx, e.args[0], "arg-count", 'Too many arguments for "new()" call. Expected at most 0 but received %d.' % len(e.args))
            return gt.native(cls)
        r = t_native_member(cls, name)
        if r is not None and r[0] == "method":
            sig = r[1]
            e.ref = sig
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            if not sig.static:
                self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" on the class "%s" directly. Make an instance instead.' % (name, cls))
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        self.analyze_args(e, ctx)
        if r is not None:
            return UNSURE
        self.err(ctx, e, "unknown-function", 'Static function "%s()" not found in base "%s".' % (name, cls))
        return UNSURE

    def call_native_value(self, e, ctx, bt, name, is_root, is_await, is_self, obj):
        cls = bt.name
        if name == "new" and API.cls(cls) is not None and API.cls(cls).kind == "singleton":
            self.analyze_args(e, ctx)
            self.err(ctx, e, "abstract-new", 'Cannot construct native class "%s" because it is an engine singleton.' % cls)
            return gt.native(cls)
        r = t_native_member(cls, name)
        if r is not None and r[0] == "method":
            sig = r[1]
            e.ref = sig
            if name in ("emit_signal", "connect", "disconnect", "is_connected") and True:
                ats = self.analyze_args(e, ctx, sig)
                self.validate_args(e, ctx, sig, ats, name)
                self.check_signal_name_call(e, ctx, bt, name, obj)
                return self.ret_of(sig, e, ctx, is_root, is_await, name)
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            if sig.static and not is_self and API.cls(cls) is not None and API.cls(cls).kind != "singleton":
                self.warn(ctx, e, "static-called-on-instance",
                          'The function "%s()" is a static function but was called from an instance. Instead, it should be directly called from the type: "%s.%s()".' % (name, cls, name))
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        ats = self.analyze_args(e, ctx)
        if r is not None:
            pt = r[1] if r[0] == "property" and isinstance(r[1], gt.T) else (gt.SIGNAL if r[0] == "signal" else None)
            if pt is not None and pt.kind != "variant":
                if pt.kind == "builtin" and pt.name == "Callable":
                    self.err(ctx, e.fn, "not-callable", 'Name "%s" is a Callable. You can call it with "%s.call()" instead.' % (name, name))
                else:
                    self.err(ctx, e.fn, "not-callable", 'Name "%s" called as a function but is a "%s".' % (name, gt.type_name(pt)))
            return UNSURE
        self.runtime_unknown(ctx, e.fn, bt, name, "function")
        return gt.WEAK

    # --- script classes
    def call_script_meta(self, e, ctx, bt, name, is_root, is_await):
        ci = bt.info
        if ci is None:
            self.analyze_args(e, ctx)
            return UNSURE
        self.ensure_bases(ci.script)
        if name == "new":
            init = ci.find_func("_init")
            node = ci.node
            if any(isinstance(a, Annot) and a.name == "abstract" for a in getattr(node, "ann", []) or []):
                self.err(ctx, e, "abstract-new", 'Cannot construct abstract class "%s".' % bt.name)
            if init is not None:
                sig = self.user_sig(init)
                ats = self.analyze_args(e, ctx, sig)
                self.validate_args(e, ctx, sig, ats, "new")
            else:
                ats = self.analyze_args(e, ctx)
                nb = ci.native_base
                c = API.cls(nb)
                if c is not None and getattr(c, "instantiable", None) is False:
                    self.err(ctx, e, "abstract-new", 'Class "%s" cannot be constructed as it is based on abstract native class "%s".' % (bt.name, nb))
                if e.args:
                    self.err(ctx, e.args[0], "arg-count", 'Too many arguments for "new()" call. Expected at most 0 but received %d.' % len(e.args))
            return gt.script(ci, bt.name)
        m = ci.find(name)
        if m is not None and m.kind == "func":
            sig = self.user_sig(m)
            e.ref = sig
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            if not sig.static:
                self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" on the class "%s" directly. Make an instance instead.' % (name, bt.name))
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        self.analyze_args(e, ctx)
        if m is not None:
            return UNSURE
        # native statics (Script / GDScript methods or the native base's static methods)
        gd = API.cls("GDScript")
        if (gd is not None and name in gd.methods) or API.find_member("Script", name) is not None:
            return UNSURE
        r = t_native_member(ci.native_base, name)
        if r is not None:
            return UNSURE
        self.err(ctx, e, "unknown-function", 'Static function "%s()" not found in base "%s".' % (name, bt.name))
        return UNSURE

    def call_script_value(self, e, ctx, bt, name, is_root, is_await, is_self, obj):
        ci = bt.info
        if ci is None:
            self.analyze_args(e, ctx)
            return UNSURE
        self.ensure_bases(ci.script)
        m = ci.find(name)
        r = None
        if m is not None and m.kind == "func":
            sig = self.user_sig(m)
            e.ref = sig
            e.fn.ref = m
            ats = self.analyze_args(e, ctx, sig)
            self.validate_args(e, ctx, sig, ats, name)
            if is_self and ctx.static and not sig.static:
                fname = self.enclosing_fn_name(ctx)
                self.err(ctx, e, "static-instance", 'Cannot call non-static function "%s()" from the static function "%s()".' % (name, fname))
            if sig.static and not is_self:
                self.warn(ctx, e, "static-called-on-instance",
                          'The function "%s()" is a static function but was called from an instance. Instead, it should be directly called from the type: "%s.%s()".' % (name, bt.name, name))
            return self.ret_of(sig, e, ctx, is_root, is_await, name)
        if m is None:
            r = t_native_member(ci.native_base, name)
            if r is not None and r[0] == "method":
                sig = r[1]
                e.ref = sig
                ats = self.analyze_args(e, ctx, sig)
                self.validate_args(e, ctx, sig, ats, name)
                if name in ("emit_signal", "connect", "disconnect", "is_connected"):
                    self.check_signal_name_call(e, ctx, bt, name, obj)
                return self.ret_of(sig, e, ctx, is_root, is_await, name)
        ats = self.analyze_args(e, ctx)
        other_t = None
        if m is not None:
            other_t = m.type if m.kind in ("var", "const") else (gt.SIGNAL if m.kind == "signal" else None)
        elif r is not None:
            other_t = r[1] if r[0] == "property" and isinstance(r[1], gt.T) else (gt.SIGNAL if r[0] == "signal" else None)
        if other_t is not None and other_t.kind != "variant" and not other_t.meta:
            if other_t.kind == "builtin" and other_t.name == "Callable":
                self.err(ctx, e.fn, "not-callable", 'Name "%s" is a Callable. You can call it with "%s.call()" instead.' % (name, name))
            else:
                self.err(ctx, e.fn, "not-callable", 'Name "%s" called as a function but is a "%s".' % (name, gt.type_name(other_t)))
            return UNSURE
        if m is not None or r is not None:
            return UNSURE
        if is_self:
            if name in t_virtuals(ci.native_base):
                return UNSURE
            self.err(ctx, e.fn, "unknown-function", 'Function "%s()" not found in base self.' % name)
            return gt.WEAK
        self.runtime_unknown(ctx, e.fn, bt, name, "function")
        return gt.WEAK

    # ------------------------------------------------------------------ signals
    def signal_info(self, expr):
        """(name, param_count) of the signal denoted by `expr` (a Name/Attr already analyzed), or None."""
        ref = getattr(expr, "ref", None)
        if isinstance(ref, gdclass.Member) and ref.kind == "signal":
            return ref.name, len(ref.node.params)
        if isinstance(ref, tuple) and len(ref) >= 4 and ref[1] == "signal" and isinstance(ref[3], gt.Sig):
            return ref[3].name, len(ref[3].params)
        return None

    def callable_arity(self, cb):
        """(min, max or None, label, bound, unbound) of a Callable expression, or None when unknown."""
        bound = 0
        unbound = 0
        x = cb
        label = None
        while isinstance(x, Call) and isinstance(x.fn, Attr) and x.fn.name in ("bind", "unbind") and not isinstance(x.fn.obj, SelfE):
            if x.fn.name == "bind":
                bound += len(x.args)
            else:
                v = x.args[0].cv if x.args else NOCONST
                if not isinstance(v, int) or isinstance(v, bool):
                    return None
                unbound += v
            x = x.fn.obj
        if isinstance(x, LambdaE):
            fn = x.fn
            mn = sum(1 for p in fn.params if p.default is None)
            mx = None if fn.rest is not None else len(fn.params)
            return mn, mx, "lambda", bound, unbound
        ref = getattr(x, "ref", None)
        if isinstance(x, (Name, Attr)):
            if isinstance(ref, gdclass.Member) and ref.kind == "func":
                sig = self.user_sig(ref)
                return sig.min_args, (None if sig.vararg else len(sig.params)), ref.name, bound, unbound
            if isinstance(ref, tuple) and len(ref) >= 4 and ref[1] == "method" and isinstance(ref[3], gt.Sig):
                sig = ref[3]
                return sig.min_args, (None if sig.vararg else len(sig.params)), sig.name, bound, unbound
        return None

    def check_connect(self, e, ctx, sig_name, sig_params, cb_expr, flagsless=True):
        ar = self.callable_arity(cb_expr)
        if ar is None or sig_params is None:
            return
        mn, mx, label, bound, unbound = ar
        k = sig_params + bound - unbound
        if k < 0:
            return
        if k < mn or (mx is not None and k > mx):
            acc = ("%d" % mn) if mx == mn else ("%d to %s" % (mn, "any" if mx is None else mx))
            self.err(ctx, e, "signal-arity",
                     'Signal "%s" emits %d argument(s)%s but "%s()" accepts %s: connecting it fails at run time.'
                     % (sig_name, sig_params, (" (+%d bound)" % bound) if bound else "", label, acc))

    def call_signal_method(self, e, ctx, sig, name, obj, is_root, is_await):
        ats = self.analyze_args(e, ctx, sig)
        info = self.signal_info(obj)
        if name == "emit" and info is not None:
            n = len(e.args)
            if n != info[1]:
                self.err(ctx, e, "signal-arity", 'Signal "%s" is declared with %d parameter(s) but emit() was called with %d argument(s).' % (info[0], info[1], n))
        elif name == "connect" and info is not None and e.args:
            self.check_connect(e, ctx, info[0], info[1], e.args[0])
        return self.ret_of(sig, e, ctx, is_root, is_await, name)

    def signals_of(self, bt):
        """Set of signal names of a script/native type, or None if unknown."""
        names = set()
        if bt.kind == "script":
            ci = bt.info
            if ci is None:
                return None
            for c in ci.chain():
                for m in c.members.values():
                    if m.kind == "signal":
                        names.add(m.name)
            nb = ci.native_base
        else:
            nb = bt.name
        c = API.cls(nb)
        if c is None:
            return None
        for cn in API.ancestors(nb):
            cc = API.cls(cn)
            if cc is not None:
                names.update(cc.signals.keys())
        return names

    def check_signal_name_call(self, e, ctx, bt, name, obj):
        """`emit_signal("x")`, `connect("x", cb)`, `disconnect("x", cb)`, `is_connected("x", cb)` with a literal name."""
        if not e.args:
            return
        lit = e.args[0].cv
        if not isinstance(lit, str):
            return
        if self.has_user_signals():
            return
        names = self.signals_of(bt)
        if names is None:
            return
        if lit not in names:
            native = bt.info.native_base if bt.kind == "script" and bt.info is not None else bt.name
            if lit in descendant_member_names(native) or self.declared_anywhere(lit):
                return  # a subclass may declare it (duck typing)
            self.err(ctx, e.args[0], "unknown-signal", 'Invalid signal name: signal "%s" does not exist in base "%s" (Godot raises when this runs).' % (lit, bt.name))
            return
        if name == "connect" and len(e.args) >= 2 and bt.kind == "script":
            ci = bt.info
            for c in ci.chain():
                m = c.members.get(lit)
                if m is not None and m.kind == "signal":
                    self.check_connect(e, ctx, lit, len(m.node.params), e.args[1])
                    break
        elif name == "connect" and len(e.args) >= 2 and bt.kind == "native":
            r = t_native_member(bt.name, lit)
            if r is not None and r[0] == "signal" and isinstance(r[1], gt.Sig):
                self.check_connect(e, ctx, lit, len(r[1].params), e.args[1])
        elif name == "emit_signal":
            if bt.kind == "script":
                for c in bt.info.chain():
                    m = c.members.get(lit)
                    if m is not None and m.kind == "signal":
                        n = len(e.args) - 1
                        if n != len(m.node.params):
                            self.err(ctx, e, "signal-arity", 'Signal "%s" is declared with %d parameter(s) but emit_signal() was called with %d argument(s).' % (lit, len(m.node.params), n))
                        break

    _user_signals = None

    def has_user_signals(self):
        if self._user_signals is None:
            found = False
            pro = self.project
            if pro.root and os.path.isdir(pro.root):
                for dp, dn, fn in os.walk(pro.root):
                    dn[:] = [d for d in dn if not d.startswith(".")]
                    for f in fn:
                        if f.endswith(".gd"):
                            try:
                                with open(os.path.join(dp, f), encoding="utf-8") as fh:
                                    if "add_user_signal" in fh.read():
                                        found = True
                            except OSError:
                                pass
            for sc in pro.scripts.values():
                if "add_user_signal" in sc.text:
                    found = True
            self._user_signals = found
        return self._user_signals

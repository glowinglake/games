"""Declaration-level checks of the GDScript checker (no expression typing).

    gddecl.check_script(project, script, diags)    called by gdcheck after the class tables are built
    gddecl.suppress(script, diags)                 removes warnings silenced by @warning_ignore / _start / _restore, applies
                                                   the project's warning levels (project.godot debug/gdscript/warnings/*)
    gddecl.check_project(project, results)         project-level checks (input actions, autoloads, main scene, scenes)
    gddecl.shadow_diag(ci, name, context, local_scope, line, col)   shared SHADOWED_* warning logic (also for fork X)
    gddecl.resolve_type_ref(project_ctx...)        see Checker.resolve

What it reports (Godot 4.8 messages, ported from gdscript_analyzer.cpp / gdscript_parser.cpp):
    class-name-clash, unknown-type, cyclic-inheritance (gdclass), member-redefined, override-sig, native-clash,
    annotation-misuse, export-type, onready-with-export, get-node-default-without-onready, property-accessor, abstract rules,
    unused-signal, empty-file, redundant-static-unload, missing-tool, dup-decl for enum names, shadow (parameters, enum members).
"""
import os
import re

import gdapi
import gdclass
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdast import Diag, walk
from gddecl_tables import *  # noqa: F401,F403
from gddecl_tables import (ANNOTATIONS, CLASS_LEVEL, STANDALONE, SCRIPT, CLASS, VARIABLE, CONSTANT, SIGNAL, FUNCTION,
                           STATEMENT, EXPORT_NAMES, EXPORT_TYPE, PACKED_OF, PACKED_ELEM, WARNING_SET, DEFAULT_LEVEL,
                           WARNING_AS_ERROR_CODES, warning_names)

API = gdapi.load()

KIND_NAME = {"var": "variable", "const": "constant", "func": "function", "signal": "signal", "enum": "enum",
             "enum_value": "enum value", "class": "class"}
VARIANT_TYPE_NAMES = set(gt.BUILTIN_NAMES)

_GLOBAL_FUNCS = None


def global_function_names():
    """Names of built-in functions (@GlobalScope utility functions and @GDScript functions): SHADOWED_GLOBAL_IDENTIFIER."""
    global _GLOBAL_FUNCS
    if _GLOBAL_FUNCS is None:
        _GLOBAL_FUNCS = set(API.globals.functions) | set(API.gdscript.functions)
    return _GLOBAL_FUNCS


# ----------------------------------------------------------------------------------------------------------------
# native class helpers (ClassDB queries over the XML API)

_NATIVE_CACHE = {}


def class_exists(name):
    return name in API.classes


def _native_sets(name):
    """Per class: own method/signal/property/constant/enum name sets (no inheritance)."""
    r = _NATIVE_CACHE.get(name)
    if r is None:
        c = API.classes.get(name)
        if c is None:
            r = (set(), set(), set(), set(), set())
        else:
            r = (set(c.methods), set(c.signals), set(c.members), set(c.constants), set(c.enums))
        _NATIVE_CACHE[name] = r
    return r


def native_chain(name):
    return API.ancestors(name) if name in API.classes else []


def native_conflict(name, native):
    """has_member_name_conflict_in_native_type: signal / property / integer constant of the class or an ancestor, or "script"."""
    if name == "script":
        return True
    for c in native_chain(native):
        _, sigs, props, consts, _ = _native_sets(c)
        if name in sigs or name in props or name in consts:
            return True
    return False


def native_shadow_kind(name, native):
    """(kind, owner class) for the first native class of the chain that has method/signal/property/constant/enum `name`."""
    for c in native_chain(native):
        meths, sigs, props, consts, enums = _native_sets(c)
        if name in meths:
            return "method", c
        if name in sigs:
            return "signal", c
        if name in props:
            return "property", c
        if name in consts:
            return "constant", c
        if name in enums:
            return "enum", c
    return None


def native_method(native, name):
    """(Method, owner class) for a method visible on `native` (class or ancestors), or None."""
    for c in native_chain(native):
        m = API.classes[c].methods.get(name)
        if m is not None:
            return m, c
    return None


def native_is_sub(child, parent):
    if child == parent:
        return True
    return child in API.classes and parent in API.classes and API.is_subclass(child, parent)


# ----------------------------------------------------------------------------------------------------------------
# API type string -> T

def api_type(ts, enum=None):
    if enum:
        short = enum
        return gt.T("enum", short, info=gt.EnumInfo(short, {}), hard=True)
    if ts is None or ts == "void":
        return gt.VOID
    if ts == "Variant":
        return gt.VARIANT
    if ts.endswith("[]"):
        return gt.array_of(api_type(ts[:-2]))
    if ts.startswith("Array[") and ts.endswith("]"):
        return gt.array_of(api_type(ts[6:-1]))
    if ts.startswith("Dictionary[") and ts.endswith("]"):
        a, _, b = ts[11:-1].partition(",")
        return gt.dict_of(api_type(a.strip()), api_type(b.strip()))
    if ts in gt.BUILTIN_NAMES:
        return gt.builtin(ts)
    if ts in API.classes:
        return gt.native(ts)
    return gt.WEAK


def _nil(t):
    return t.kind in ("void", "null")


def _k(t):
    """Kind in Godot's DataType terms."""
    if t.kind == "variant":
        return "variant"
    if t.kind == "void" or t.kind == "null":
        return "nil"
    return t.kind


def native_of(t):
    """Native base class name of an object type."""
    if t.kind == "native":
        return t.name
    if t.kind == "script" and t.info is not None:
        return t.info.native_base
    return None


def compat(target, source, implicit=False):
    """check_type_compatibility(target, source, implicit) of the analyzer (no warnings)."""
    tk, sk = _k(target), _k(source)
    if tk == "variant" or sk == "variant":
        return True
    if tk in ("nil", "builtin"):
        if tk == "nil":
            valid = sk == "nil"
            if not valid and implicit:
                valid = True  # nil converts to anything
            return valid
        valid = (sk == "builtin" and target.name == source.name)
        if not valid and implicit and sk in ("builtin", "nil"):
            valid = _can_convert_strict(source.name if sk == "builtin" else "Nil", target.name)
        if not valid and target.name == "int" and sk == "enum" and not source.meta:
            valid = True
        if valid and target.name == "Array" and source.name == "Array" and sk == "builtin":
            if target.args and source.args:
                valid = target.args[0] == source.args[0]
        if valid and target.name == "Dictionary" and source.name == "Dictionary" and sk == "builtin":
            if len(target.args) == 2 and len(source.args) == 2:
                valid = target.args == source.args
        return valid
    if tk == "enum":
        if sk == "builtin" and source.name == "int":
            return True
        if sk == "enum":
            return source.name == target.name
        return False
    # target is an object
    if sk == "nil":
        return True
    if sk in ("builtin", "enum"):
        return False
    if sk == "native":
        if tk != "native":
            return False
        return native_is_sub(source.name, target.name) if not target.meta else False
    if sk == "script":
        if tk == "native":
            return native_is_sub(source.info.native_base, target.name) if source.info else True
        if tk == "script":
            if source.info is None or target.info is None:
                return True
            return source.info.is_subclass_of(target.info)
        return False
    return False


_STRICT = {
    "bool": {"int", "float"}, "int": {"bool", "float"}, "float": {"bool", "int"}, "String": {"NodePath", "StringName"},
    "Vector2": {"Vector2i"}, "Vector2i": {"Vector2"}, "Rect2": {"Rect2i"}, "Rect2i": {"Rect2"}, "Transform2D": {"Transform3D"},
    "Vector3": {"Vector3i"}, "Vector3i": {"Vector3"}, "Vector4": {"Vector4i"}, "Vector4i": {"Vector4"},
    "Quaternion": {"Basis"}, "Basis": {"Quaternion"}, "Transform3D": {"Transform2D", "Quaternion", "Basis", "Projection"},
    "Projection": {"Transform3D"}, "Color": {"String", "int"}, "StringName": {"String"}, "NodePath": {"String"},
    "Array": {"PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
              "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array"},
}
for _p in ("PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
           "PackedStringArray", "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "PackedVector4Array"):
    _STRICT[_p] = {"Array"}


def _can_convert_strict(frm, to):
    if frm == to:
        return True
    if to == "Nil":
        return True
    if frm == "Nil":
        return to == "Object"
    return frm in _STRICT.get(to, ())


# ----------------------------------------------------------------------------------------------------------------
# helpers on the AST

def lit_value(e):
    """Constant value of a literal-only expression: returns (True, value, type-name) or (False, None, None)."""
    if isinstance(e, Lit):
        if e.kind == "int":
            return True, e.value, "int"
        if e.kind == "float":
            return True, e.value, "float"
        if e.kind == "string":
            return True, e.value, "String"
        if e.kind == "bool":
            return True, e.value, "bool"
        if e.kind == "sname":
            return True, e.value, "StringName"
        if e.kind == "npath":
            return True, e.value, "NodePath"
        if e.kind == "null":
            return True, None, "null"
    if isinstance(e, Un) and e.op in ("-", "+") and isinstance(e.x, Lit) and e.x.kind in ("int", "float"):
        v = e.x.value
        return True, (-v if e.op == "-" else v), e.x.kind
    if isinstance(e, Bin) and e.op in ("+", "-", "*") :
        ok1, v1, t1 = lit_value(e.a)
        ok2, v2, t2 = lit_value(e.b)
        if ok1 and ok2 and t1 in ("int", "float") and t2 in ("int", "float"):
            r = v1 + v2 if e.op == "+" else v1 - v2 if e.op == "-" else v1 * v2
            return True, r, "float" if "float" in (t1, t2) else "int"
        if ok1 and ok2 and t1 == "String" and t2 == "String" and e.op == "+":
            return True, v1 + v2, "String"
    return False, None, None


def node_end_line(n):
    """Largest line number found in the subtree (approximation of the node's end line)."""
    best = n.line if hasattr(n, "line") else 0
    stack = [n]
    while stack:
        x = stack.pop()
        if x.line and x.line > best:
            best = x.line
        for k in x.children():
            stack.append(k)
        # property accessors and abstract data are not in _fields
        for extra in ("getter", "setter"):
            f = getattr(x, extra, None) if isinstance(x, Var) else None
            if isinstance(f, Node):
                stack.append(f)
    return best


def all_classes(ci):
    yield ci
    for inner in ci.inners.values():
        yield from all_classes(inner)


def class_lines(script):
    """Line/column of the `class_name` and `extends` statements at file level (from the text)."""
    cn = ex = None
    for i, line in enumerate(script.text.split("\n"), 1):
        if cn is None:
            m = re.match(r"^(@\w+(\([^)]*\))?\s+)*class_name[ \t]+([A-Za-z_]\w*)", line)
            if m:
                cn = (i, m.start(3) + 1, m.group(3))
        if ex is None and re.match(r"^(@\w+(\([^)]*\))?\s+)*(class_name[ \t]+\w+[ \t]+)?extends\b", line):
            ex = i
        if cn and ex:
            break
    return cn, ex


# ----------------------------------------------------------------------------------------------------------------

class Checker:
    def __init__(self, project, script, diags):
        self.project = project
        self.script = script
        self.diags = diags
        self.tree = script.tree
        self.main = script.main
        self.autoload_singletons = _autoload_singletons(project)
        self._cn, self._ex = class_lines(script)

    # ---- reporting
    def err(self, node_or_line, code, msg, col=None, severity="error"):
        if isinstance(node_or_line, int):
            line, c = node_or_line, col or 1
        else:
            line, c = node_or_line.line, node_or_line.col if col is None else col
        self.diags.append(Diag(line, c, severity, code, msg))

    def warn(self, node_or_line, code, msg, col=None):
        self.err(node_or_line, code, msg, col, "warning")

    # ---- driver
    def run(self):
        s = self.script
        self.check_empty_file()
        for ci in all_classes(self.main):
            self.check_class(ci)
        self.check_header_annotations()
        self.check_warning_regions()
        self.check_unused_members()

    def check_empty_file(self):
        has_code = False
        for line in self.script.text.split("\n"):
            t = line.strip()
            if t and not t.startswith("#"):
                has_code = True
                break
        if not has_code:
            self.warn(1, "empty-file", "Empty script file.")

    # ---- class level
    def check_class(self, ci):
        node = ci.node
        self.check_class_name(ci)
        self.check_base_extras(ci)
        names_seen = {}
        has_static_data = False
        for m in node.members:
            if isinstance(m, Var):
                if m.is_static and not m.is_const:
                    has_static_data = True
                self.check_var(ci, m)
            elif isinstance(m, Func):
                if m.name == "_static_init":
                    has_static_data = True
                self.check_func(ci, m)
            elif isinstance(m, Sig):
                self.check_signal(ci, m)
            elif isinstance(m, Enum):
                self.check_enum(ci, m)
            elif isinstance(m, Cls):
                self.check_member_annotations(ci, m, m.ann, "class")
                self.check_name_conflict(ci, m.name, m, "class")
                sub = ci.inners.get(m.name)
                if sub is not None and _has_static_data(sub):
                    has_static_data = True
        if ci.is_main:
            self.check_abstract_rules(ci)
            for a in node.ann:
                if a.name == "static_unload" and not has_static_data:
                    self.warn(a, "redundant-static-unload",
                              'The "@static_unload" annotation is redundant because the file does not have a class with static variables.')
        else:
            self.check_abstract_rules(ci)

    def check_class_name(self, ci):
        name = ci.name
        if not name:
            return
        if ci.is_main:
            cn = self._cn
            if cn is None:
                return
            line, col, _ = cn
        else:
            line, col = ci.node.line, ci.node.col
        node = (line, col)
        msg = None
        if name in VARIANT_TYPE_NAMES:
            msg = 'Class "%s" hides a built-in type.' % name
        elif class_exists(name):
            msg = 'Class "%s" hides a native class.' % name
        else:
            self.project.scan()
            reg = self.project.global_classes.get(name)
            dups = self.project.duplicate_global_classes().get(name)
            if dups:
                reg = sorted(dups)[0]    # deterministic: the first path (sorted) owns the name
            if reg is not None and (not ci.is_main or not _same_path(reg, self.script.path)):
                # the global class registry points to another script (or this is an inner class with a global name)
                msg = 'Class "%s" hides a global script class.' % name
            if msg is None and name in self.autoload_singletons:
                msg = 'Class "%s" hides an autoload singleton.' % name
        if msg:
            self.err(line, "class-name-clash", msg, col)

    def check_cycles(self):
        """Cyclic inheritance between inner classes, reported on the first class (in resolution order) of the cycle."""
        reported = set()
        for ci in all_classes(self.main):
            if ci.outer is None or id(ci) in reported:
                continue
            chain = []
            cur = ci
            while cur is not None and cur.outer is not None:
                if cur in chain:
                    break
                chain.append(cur)
                ext = cur.node.ext
                nxt = None
                if ext is not None and ext.path is None and ext.names:
                    o = cur.outer
                    while o is not None and nxt is None:
                        cand = o.inners.get(ext.names[0])
                        if cand is not None and cand is not cur:
                            nxt = cand
                        o = o.outer
                    if nxt is not None:
                        for n in ext.names[1:]:
                            nxt = nxt.inners.get(n) if nxt is not None else None
                cur = nxt
            if cur is ci:
                for c in chain:
                    reported.add(id(c))
                self.err(ci.node, "cyclic-inheritance", "Cyclic inheritance.")

    def check_base_extras(self, ci):
        ext = ci.node.ext
        if ext is None:
            return
        if ext.path is None and ext.names:
            first = ext.names[0]
            if first in API.globals.singletons and ci.base is None and not self.project.global_class(first):
                self.err(ext, "unknown-type", 'Cannot inherit native class "%s" because it is an engine singleton.' % first)
        if ci.is_main and ci.base is not None:
            try:
                base_tool = any(a.name == "tool" for a in ci.base.script.tree.ann)
            except AttributeError:
                base_tool = False
            this_tool = any(a.name == "tool" for a in ci.node.ann)
            if base_tool and not this_tool:
                self.warn(ext, "missing-tool", 'The base class script has the "@tool" annotation, but this script does not have it.')

    # ---- member names
    def check_name_conflict(self, ci, name, node, kind):
        """check_class_member_name_conflict for var/const/signal/enum/enum value/class members."""
        if not name:
            return
        for c in (ci.base.chain() if ci.base else ()):
            old = c.members.get(name)
            if old is not None:
                if old.kind in ("var", "const", "enum", "enum_value", "class", "signal", "func"):
                    pn = c.name or ("res://" + c.script.path[6:] if c.script.path.startswith("res://") else c.script.path)
                    if c.name is None:
                        pn = c.script.path
                    self.err(node, "member-redefined", 'The member "%s" already exists in parent class %s.' % (name, pn))
                    return
        native = ci.native_base
        if native and class_exists(native):
            if native_conflict(name, native):
                self.err(node, "member-redefined", "Member \"%s\" redefined (original in native class '%s')" % (name, native))
                return
            if class_exists(name):
                self.err(node, "member-redefined", 'The member "%s" shadows a native class.' % name)
                return
            if name in VARIANT_TYPE_NAMES:
                self.err(node, "member-redefined", 'The member "%s" cannot have the same name as a builtin type.' % name)
                return

    # ---- type references
    def resolve(self, ci, tr, report=True, local_consts=()):
        """Port of resolve_datatype for a TypeRef seen in class `ci`. Returns T (WEAK when unresolvable)."""
        names = tr.names
        first = names[0]

        def bad(msg, node=None):
            if report:
                n = node or tr
                self.err(n, "unknown-type", msg)
            return gt.WEAK

        if first == "void" and len(names) == 1:
            return gt.VOID
        if first in local_consts:
            return gt.WEAK
        result = None
        if first == "Variant":
            if len(names) == 2:
                q = "Variant." + names[1]
                if q in API.globals.enums:
                    return gt.T("enum", q, info=gt.EnumInfo(q, {}))
                return bad('Name "%s" is not a nested type of "Variant".' % names[1])
            if len(names) > 2:
                return bad("Variant only contains enum types, which do not have nested types.")
            result = gt.VARIANT
        elif first in VARIANT_TYPE_NAMES:
            if len(names) == 2:
                b = API.builtins.get(first)
                if b is not None and names[1] in b.enums:
                    return gt.T("enum", "%s.%s" % (first, names[1]), info=gt.EnumInfo(names[1], {}))
                return bad('Name "%s" is not a nested type of "%s".' % (names[1], first))
            if len(names) > 2:
                return bad("Built-in types only contain enum types, which do not have nested types.")
            args = []
            if first == "Array":
                if tr.args:
                    if len(tr.args) != 1:
                        return bad("Typed arrays require exactly one collection element type.")
                    e = self.resolve(ci, tr.args[0], report, local_consts)
                    if e.kind != "variant":
                        args = [e]
            elif first == "Dictionary":
                if tr.args:
                    if len(tr.args) != 2:
                        return bad("Typed dictionaries require exactly two collection element types.")
                    k = self.resolve(ci, tr.args[0], report, local_consts)
                    v = self.resolve(ci, tr.args[1], report, local_consts)
                    args = [k, v]
            elif tr.args:
                return bad("Only arrays and dictionaries can specify collection element types.")
            return gt.builtin(first, args)
        elif class_exists(first):
            result = gt.native(first)
        else:
            sc = self.project.global_class(first)
            if sc is not None:
                result = gt.script(sc.main, sc.class_name) if sc.main is not None else gt.WEAK
            elif first in self.project.autoloads or first in self.autoload_singletons:
                asc = self.project.autoload_script(first)
                result = gt.script(asc.main, first) if asc is not None and asc.main is not None else gt.WEAK
            elif ci.native_base in API.classes and any(first in API.classes[c].enums for c in native_chain(ci.native_base)):
                result = gt.T("enum", first, info=gt.EnumInfo(first, {}))
            elif first in API.globals.enums:
                if len(names) > 1:
                    return bad("Enums cannot contain nested types.", tr)
                result = gt.T("enum", first, info=gt.EnumInfo(first, {}))
            else:
                scope = []

                def add(c):
                    if c in scope:
                        return
                    scope.append(c)
                    if c.base is not None:
                        add(c.base)
                    if c.outer is not None:
                        add(c.outer)
                add(ci)
                found = False
                for sc_ci in scope:
                    if sc_ci.name == first and sc_ci is not ci or (sc_ci.name == first):
                        result = gt.script(sc_ci, sc_ci.display_name)
                        found = True
                        break
                    m = sc_ci.members.get(first)
                    if m is None:
                        continue
                    if m.kind == "class":
                        result = gt.script(m.sig, m.sig.display_name)
                    elif m.kind == "enum":
                        result = gt.T("enum", first, info=m.enum)
                    elif m.kind == "const":
                        init = m.node.init
                        if isinstance(init, PreloadE):
                            p = init.path
                            if isinstance(p, Lit) and isinstance(p.value, str):
                                s2 = self.project.get_script(p.value, sc_ci.script)
                                result = gt.script(s2.main, s2.class_name or p.value) if s2 is not None and s2.main else gt.WEAK
                            else:
                                result = gt.WEAK
                        elif isinstance(init, (Lit, ArrayE, DictE, Un, Bin)):
                            return bad('"%s" is a constant, so it can\'t be used as a type.' % first)
                        else:
                            result = gt.WEAK  # could be a type alias (const A = B.C); not evaluated here
                    else:
                        return bad('"%s" is a %s, so it can\'t be used as a type.' % (first, KIND_NAME.get(m.kind, m.kind)))
                    found = True
                    break
                if not found:
                    return bad('Could not find type "%s" in the current scope.' % first)
        if result is None:
            return bad('Could not find type "%s" in the current scope.' % first)
        if len(names) > 1:
            if result.kind == "script":
                for n in names[1:]:
                    base_info = result.info
                    m = base_info.find(n) if base_info is not None else None
                    if m is None:
                        return bad('Could not find type "%s" under base "%s".' % (n, result.name), tr)
                    if m.kind == "class":
                        result = gt.script(m.sig, m.sig.display_name)
                    elif m.kind == "enum":
                        result = gt.T("enum", "%s.%s" % (result.name, n), info=m.enum)
                    elif m.kind == "const" and isinstance(m.node.init, PreloadE):
                        result = gt.WEAK
                        break
                    else:
                        return bad('Member "%s" under base "%s" is not a valid type.' % (n, result.name), tr)
            elif result.kind == "native":
                if len(names) > 2:
                    return bad("Enums cannot contain nested types.")
                if any(names[1] in API.classes[c].enums for c in native_chain(result.name)):
                    result = gt.T("enum", "%s.%s" % (result.name, names[1]), info=gt.EnumInfo(names[1], {}))
                else:
                    return bad('Could not find type "%s" in "%s".' % (names[1], first), tr)
            elif result.kind == "variant" and result.hard is False:
                pass
            else:
                return bad('Could not find nested type "%s" under base "%s".' % (names[1], gt.type_name(result)), tr)
        if tr.args and result.kind != "builtin":
            return bad("Only arrays and dictionaries can specify collection element types.")
        return result

    def resolve_all_in(self, ci, root, local_consts):
        """Resolve every TypeRef under AST node `root` (not descending into other classes)."""
        arg_ids = set()
        for n in walk(root):
            if isinstance(n, TypeRef):
                for a in n.args:
                    arg_ids.add(id(a))
        for n in walk(root):
            if isinstance(n, TypeRef) and id(n) not in arg_ids:
                self.resolve(ci, n, True, local_consts)

    @staticmethod
    def local_consts_of(fn):
        out = set()
        if fn is None:
            return out
        for n in walk(fn):
            if isinstance(n, VarS) and n.is_const:
                out.add(n.name)
        return out

    # ---- variables
    def check_var(self, ci, v):
        kind = "const" if v.is_const else "var"
        self.check_name_conflict(ci, v.name, v, kind)
        declared = None
        if v.type is not None:
            declared = self.resolve(ci, v.type)
        if v.init is not None:
            lc = set()
            self.resolve_all_in(ci, v.init, lc)
        for fn in (v.getter, v.setter):
            if fn is not None:
                self.check_accessor_types(ci, fn)
        self.check_member_annotations(ci, v, v.ann, "constant" if v.is_const else "variable")
        if not v.is_const:
            self.apply_var_annotations(ci, v, declared)
            self.check_get_node_default(v)
            self.check_setget(ci, v, declared)
            self.check_enum_default(ci, v, declared)

    def check_accessor_types(self, ci, fn):
        lc = self.local_consts_of(fn)
        for p in fn.params:
            if p.type is not None:
                self.resolve(ci, p.type, True, lc)
        if fn.ret is not None:
            self.resolve(ci, fn.ret, True, lc)
        for st in fn.body or []:
            self.resolve_all_in(ci, st, lc)

    def check_enum_default(self, ci, v, declared):
        if declared is None or declared.kind != "enum" or v.init is not None or v.is_static and False:
            return
        info = declared.info
        vals = getattr(info, "values", None)
        # the declared enum is a class enum of this script: compute its values
        em = None
        for c in ci.chain():
            m = c.members.get(declared.name.split(".")[-1])
            if m is not None and m.kind == "enum":
                em = m
                break
        if em is None:
            return
        values = enum_values(em.node)
        if values is None:
            return
        if 0 not in values.values():
            self.warn(v, "enum-variable-without-default",
                      'The variable "%s" has an enum type and does not set an explicit default value. The default will be set to "0".' % v.name)

    def check_get_node_default(self, v):
        names = {a.name for a in v.ann}
        if v.is_static or "onready" in names or v.init is None:
            return
        expr = v.init
        if isinstance(expr, Cast):
            expr = expr.x
        syntax = None
        if isinstance(expr, GetNodeE):
            syntax = "$" if expr.dollar else "%"
        elif isinstance(expr, Call):
            fn = expr.fn
            if isinstance(fn, Name) and fn.name == "get_node":
                syntax = "get_node()"
            elif isinstance(fn, Attr) and fn.name == "get_node" and isinstance(fn.obj, SelfE):
                syntax = "get_node()"
        if syntax:
            self.err(v, "get-node-default-without-onready",
                     'The default value uses "%s" which won\'t return nodes in the scene tree before "_ready()" is called. '
                     'Use the "@onready" annotation to solve this. (Warning treated as error.)' % syntax)

    def check_setget(self, ci, v, declared):
        if v.getter_name:
            fm = ci.members.get(v.getter_name)
            if fm is None or fm.kind != "func":
                self.err(v, "property-accessor", 'Getter "%s" not found.' % v.getter_name)
            else:
                f = fm.node
                if f.params:
                    self.err(v, "property-accessor", 'Function "%s" cannot be used as getter because of its signature.' % f.name)
                elif f.ret is not None and declared is not None and declared.kind != "variant":
                    rt = self.resolve(ci, f.ret, False)
                    if rt.kind != "void" and not compat(declared, rt, True):
                        self.err(v, "property-accessor", 'Function with return type "%s" cannot be used as getter for a property of type "%s".'
                                 % (gt.type_name(rt), gt.type_name(declared)))
        if v.setter_name:
            fm = ci.members.get(v.setter_name)
            if fm is None or fm.kind != "func":
                self.err(v, "property-accessor", 'Setter "%s" not found.' % v.setter_name)
            else:
                f = fm.node
                if len(f.params) != 1:
                    self.err(v, "property-accessor", 'Function "%s" cannot be used as setter because of its signature.' % f.name)
                elif f.params[0].type is not None and declared is not None and declared.kind != "variant":
                    pt = self.resolve(ci, f.params[0].type, False)
                    if not compat(declared, pt, True):
                        self.err(v, "property-accessor", 'Function with argument type "%s" cannot be used as setter for a property of type "%s".'
                                 % (gt.type_name(pt), gt.type_name(declared)))

    # ---- signals, enums
    def check_signal(self, ci, s):
        self.check_name_conflict(ci, s.name, s, "signal")
        for p in s.params:
            if p.type is not None:
                self.resolve(ci, p.type)
        self.check_member_annotations(ci, s, s.ann, "signal")

    def check_enum(self, ci, e):
        seen = {}
        for it in e.items:
            if it.name in seen:
                self.err(it, "dup-decl", 'Name "%s" was already in this enum (at line %d).' % (it.name, seen[it.name]))
            seen[it.name] = it.line
        if e.name:
            self.check_name_conflict(ci, e.name, e, "enum")
        for it in e.items:
            if e.name is None:
                self.check_name_conflict(ci, it.name, it, "enum_value")
                d = shadow_diag(ci, it.name, "enum member", False, it.line, it.col, only_global=True)
                if d:
                    self.diags.append(d)
        self.check_member_annotations(ci, e, e.ann, "enum")

    # ---- functions
    def check_func(self, ci, f):
        self.check_member_annotations(ci, f, f.ann, "function")
        lc = self.local_consts_of(f)
        # parameters
        for p in f.params:
            if p.type is not None:
                self.resolve(ci, p.type, True, lc)
            if p.default is not None:
                self.resolve_all_in(ci, p.default, lc)
            d = shadow_diag(ci, p.name, "function parameter", True, p.line, p.col)
            if d:
                self.diags.append(d)
        if f.rest is not None:
            rp = f.rest
            if rp.type is not None:
                rt = self.resolve(ci, rp.type, True, lc)
                if not (rt.kind == "builtin" and rt.name == "Array"):
                    self.err(rp.type, "syntax", 'The rest parameter type must be "Array", but "%s" is specified.' % gt.type_name(rt))
                elif rt.args and rt.args[0].kind != "variant":
                    self.err(rp.type, "syntax", "Typed arrays are currently not supported for the rest parameter.")
            d = shadow_diag(ci, rp.name, "function parameter", True, rp.line, rp.col)
            if d:
                self.diags.append(d)
        ret = None
        if f.ret is not None:
            ret = self.resolve(ci, f.ret, True, lc)
        if f.name == "_init":
            if ret is not None and ret.kind != "void":
                self.err(f.ret, "return-type", "Constructor cannot have an explicit return type.")
        elif f.name == "_static_init":
            if not f.is_static:
                self.err(f, "syntax", "Static constructor must be declared static.")
            if f.params or f.rest:
                self.err(f, "syntax", "Static constructor cannot have parameters.")
            if ret is not None and ret.kind != "void":
                self.err(f.ret, "return-type", "Static constructor cannot have an explicit return type.")
        # body
        has_abstract = any(a.name == "abstract" for a in f.ann)
        if f.body is None:
            if not has_abstract:
                self.err(f, "syntax", 'A function must either have a ":" followed by a body, or be marked as "@abstract".')
        elif has_abstract:
            self.err(f.body[0] if f.body else f, "syntax", "An abstract function cannot have a body.")
        if f.body:
            for st in f.body:
                self.resolve_all_in(ci, st, lc)
        if f.name not in ("_init", "_static_init"):
            self.check_override(ci, f, ret)

    def param_types(self, ci, f):
        out = []
        for p in f.params:
            out.append(self.resolve(ci, p.type, False) if p.type is not None else gt.WEAK)
        return out

    def check_override(self, ci, f, ret):
        name = f.name
        parent = None   # (ptypes, pret, ndefaults, vararg, static, abstract)
        native_owner = None
        # script base chain first
        for c in (ci.base.chain() if ci.base else ()):
            m = c.members.get(name)
            if m is not None:
                if m.kind != "func":
                    self.err(f, "override-sig", 'Member "%s" is not a function.' % name)
                    return
                pf = m.node
                ptypes = self.param_types(c, pf)
                pret = self.resolve(c, pf.ret, False) if pf.ret is not None else gt.WEAK
                nd = sum(1 for p in pf.params if p.default is not None)
                parent = (ptypes, pret, nd, pf.rest is not None, bool(pf.is_static), [p.name for p in pf.params])
                break
        if parent is None and ci.native_base in API.classes:
            nm = native_method(ci.native_base, name)
            if nm is not None:
                meth, owner = nm
                ptypes = [api_type(a.type, a.enum) for a in meth.args]
                pret = api_type(meth.ret, getattr(meth, "ret_enum", None))
                nd = sum(1 for a in meth.args if a.default is not None)
                parent = (ptypes, pret, nd, bool(meth.vararg), bool(meth.static), [a.name for a in meth.args])
                if not meth.virtual:
                    native_owner = owner
        if parent is None:
            return
        ptypes, pret, nd, vararg, pstatic, _ = parent
        valid = bool(f.is_static) == pstatic
        if f.ret is not None and ret is not None:
            if ret.kind == "variant":
                valid = valid and (pret.kind == "variant")
            elif ret.kind == "void":
                if pret.hard and pret.kind not in ("void", "null"):
                    valid = False
            else:
                valid = valid and compat(pret, ret)
        parent_min = len(ptypes) - nd
        parent_max = 1 << 30 if vararg else len(ptypes)
        nd_cur = sum(1 for p in f.params if p.default is not None)
        cur_min = len(f.params) - nd_cur
        cur_max = 1 << 30 if f.rest is not None else len(f.params)
        valid = valid and cur_min <= parent_min and parent_max <= cur_max
        if valid:
            cur_types = self.param_types(ci, f)
            for i, pt in enumerate(ptypes):
                if i >= len(f.params):
                    break
                ct = cur_types[i]
                if pt.kind == "variant" and pt.hard:
                    valid = valid and ct.kind == "variant"
                else:
                    valid = valid and compat(ct, pt)
        if not valid:
            sig = "%s(" % name
            for j, pt in enumerate(ptypes):
                if j > 0:
                    sig += ", "
                s = gt.type_name(pt) if pt.kind != "void" else "Variant"
                if s == "null":
                    s = "Variant"
                sig += s
                if j >= len(ptypes) - nd:
                    sig += " = <default>"
            if vararg:
                if ptypes:
                    sig += ", "
                sig += "..."
            sig += ") -> "
            rs = gt.type_name(pret)
            if pret.kind == "variant" and not pret.hard:
                rs = "Variant"
            sig += "void" if rs in ("null", "void") else rs
            self.err(f, "override-sig", 'The function signature doesn\'t match the parent. Parent signature is "%s".' % sig)
        if native_owner is not None:
            self.err(f, "native-clash", 'The method "%s()" overrides a method from native class "%s". This won\'t be called by the engine '
                     'and may not work as expected. (Warning treated as error.)' % (name, native_owner))

    # ---- abstract classes (4.5+)
    def check_abstract_rules(self, ci):
        """Port of the abstract-class checks at the end of GDScriptAnalyzer::resolve_class_body."""
        if any(a.name == "abstract" for a in ci.node.ann):
            return
        impl = set()
        c = ci
        while c is not None:
            if c is not ci and not any(a.name == "abstract" for a in c.node.ann):
                break
            for m in c.node.members:
                if not isinstance(m, Func):
                    continue
                if any(a.name == "abstract" for a in m.ann):
                    cname = ci.name or os.path.basename(ci.script.path)
                    if c is ci:
                        self.err(ci.node if not ci.is_main else (self.tree.ext or ci.node), "abstract-rule",
                                 'Class "%s" is not abstract but contains abstract methods. Mark the class as "@abstract" or '
                                 'remove "@abstract" from all methods in this class.' % cname)
                        break
                    elif m.name not in impl:
                        bname = c.name or os.path.basename(c.script.path)
                        self.err(ci.node.ext or ci.node, "abstract-rule",
                                 'Class "%s" must implement "%s.%s()" and other inherited abstract methods or be marked as "@abstract".'
                                 % (cname, bname, m.name))
                        break
                else:
                    impl.add(m.name)
            c = c.base

    # ---- annotations
    def check_member_annotations(self, ci, node, anns, kind):
        """Annotations that precede a class member (var/const/signal/func/class/enum)."""
        bit = {"variable": VARIABLE, "constant": CONSTANT, "signal": SIGNAL, "function": FUNCTION, "class": CLASS, "enum": 0}[kind]
        seen = {}
        for a in anns or []:
            info = self.check_ann_basic(a, CLASS_LEVEL | STANDALONE)
            if info is None:
                continue
            targets = info[0]
            if not (targets & bit) or bit == 0:
                self.err(a, "annotation-misuse", 'Annotation "@%s" cannot be applied to a %s.' % (a.name, kind))
                continue
            if a.name in seen and a.name in ("abstract", "onready"):
                if a.name == "onready":
                    self.err(a, "annotation-misuse", '"@onready" annotation can only be used once per variable.')
                else:
                    self.err(a, "annotation-misuse", '"@abstract" annotation can only be used once per %s.' % ("class" if kind == "class" else "function"))
            seen[a.name] = a
            if a.name == "abstract" and kind == "function" and getattr(node, "is_static", False):
                self.err(a, "annotation-misuse", '"@abstract" annotation cannot be applied to static functions.')

    def check_ann_basic(self, a, allowed):
        """Validate name / level / argument count and types of one annotation. Returns the table entry, or None if invalid."""
        info = ANNOTATIONS.get(a.name)
        if info is None:
            if a.name in ("deprecated", "experimental", "tutorial"):
                self.err(a, "annotation-misuse", '"@%s" annotation does not exist. Use "## @%s: ..." instead.' % (a.name, a.name))
            else:
                self.err(a, "annotation-misuse", 'Unrecognized annotation: "@%s".' % a.name)
            return None
        targets, argt, ndef, vararg = info
        if not (targets & allowed):
            if targets & SCRIPT:
                self.err(a, "annotation-misuse", 'Annotation "@%s" must be at the top of the script, before "extends" and "class_name".' % a.name)
            else:
                self.err(a, "annotation-misuse", 'Annotation "@%s" is not allowed in this level.' % a.name)
            return None
        n = len(a.args)
        if not vararg and n > len(argt):
            self.err(a, "annotation-misuse", 'Annotation "@%s" requires at most %d arguments, but %d were given.' % (a.name, len(argt), n))
            return None
        if n < len(argt) - ndef:
            self.err(a, "annotation-misuse", 'Annotation "@%s" requires at least %d arguments, but %d were given.' % (a.name, len(argt) - ndef, n))
            return None
        if a.name in ("icon", "warning_ignore_start", "warning_ignore_restore"):
            for i, arg in enumerate(a.args):
                if not (isinstance(arg, Lit) and isinstance(arg.value, str)):
                    self.err(arg, "annotation-misuse", 'Argument %d of annotation "@%s" must be a string literal.' % (i + 1, a.name))
                    return None
        # argument types (resolve_annotation): only literal-evaluable arguments are checked
        for i, arg in enumerate(a.args):
            exp = argt[min(i, len(argt) - 1)] if argt else None
            if exp is None:
                continue
            ok, val, tn = lit_value(arg)
            if not ok:
                continue
            want = {"S": "String", "F": "float", "I": "int"}[exp]
            if tn == want:
                continue
            if want == "int" and tn == "float":
                self.warn(arg, "narrowing", "Narrowing conversion (float is converted to int and loses precision).")
                continue
            if not _can_convert_strict(tn if tn != "null" else "Nil", want):
                self.err(arg, "annotation-misuse", 'Invalid argument for annotation "@%s": argument %d should be "%s" but is "%s".'
                         % (a.name, i + 1, want, tn))
                return None
        if a.name == "icon" and a.args and a.args[0].value == "":
            self.err(a.args[0], "annotation-misuse", '"@icon" annotation argument must contain the path to the icon.')
        if a.name in ("warning_ignore", "warning_ignore_start", "warning_ignore_restore"):
            for arg in a.args:
                ok, val, tn = lit_value(arg)
                if ok and tn == "String" and val.lower() not in WARNING_SET:
                    self.err(a, "annotation-misuse", 'Invalid warning name: "%s".' % val)
                    return None
        return info

    def apply_var_annotations(self, ci, v, declared):
        """Application of @onready / @export* to a member variable (parser actions + analyzer)."""
        exported = False
        onready = False
        is_node = native_is_sub(ci.native_base, "Node")
        for a in v.ann:
            n = a.name
            if n == "onready":
                if not is_node:
                    self.err(a, "annotation-misuse", '"@onready" can only be used in classes that inherit "Node".')
                    continue
                if v.is_static:
                    self.err(a, "annotation-misuse", '"@onready" annotation cannot be applied to a static variable.')
                    continue
                if onready:
                    continue  # reported by check_member_annotations
                onready = True
            elif n in EXPORT_NAMES or n in ("export_storage", "export_custom", "export_tool_button"):
                if v.is_static:
                    self.err(a, "annotation-misuse", 'Annotation "@%s" cannot be applied to a static variable.' % n)
                    continue
                if exported:
                    self.err(a, "annotation-misuse", 'Annotation "@%s" cannot be used with another "@export" annotation.' % n)
                    continue
                if n in ("export_storage", "export_custom"):
                    exported = True
                    continue
                if n == "export_tool_button":
                    if not any(x.name == "tool" for x in self.tree.ann):
                        self.err(a, "annotation-misuse", 'Tool buttons can only be used in tool scripts (add "@tool" to the top of the script).')
                        continue
                    exported = True
                    continue
                if self.check_export(ci, v, a, declared):
                    exported = True
        if exported and onready:
            self.err(v, "onready-with-export",
                     '"@onready" will set the default value after "@export" takes effect and will override it. (Warning treated as error.)')

    # ---- export annotations
    def quick_type(self, e):
        """Type of a trivially typed initializer (literals, builtin constructors); None when unknown."""
        if isinstance(e, Lit):
            return {"int": gt.INT, "float": gt.FLOAT, "string": gt.STRING, "bool": gt.BOOL, "sname": gt.STRING_NAME,
                    "npath": gt.NODE_PATH}.get(e.kind)
        if isinstance(e, Un) and e.op in ("-", "+"):
            return self.quick_type(e.x) if isinstance(e.x, Lit) and e.x.kind in ("int", "float") else None
        if isinstance(e, ArrayE):
            return gt.ARRAY
        if isinstance(e, DictE):
            return gt.DICTIONARY
        if isinstance(e, Call) and isinstance(e.fn, Name) and e.fn.name in VARIANT_TYPE_NAMES:
            return gt.builtin(e.fn.name)
        if isinstance(e, Attr) and isinstance(e.obj, Name) and e.obj.name in VARIANT_TYPE_NAMES:
            if e.obj.name in ("Vector2", "Vector3", "Vector4", "Vector2i", "Vector3i", "Color", "Rect2", "Basis", "Transform3D",
                              "Transform2D", "Quaternion", "AABB", "Plane") and e.name.isupper():
                return gt.builtin(e.obj.name)
        return None

    def err_export_type(self, a, name, expected, provided_t):
        """_get_annotation_error_string"""
        types = []
        for t in expected:
            types.append(t)
            types.append("Array[%s]" % t)
            types.extend(PACKED_OF.get(t, ()))
        q = ['"%s"' % t for t in types]
        if len(q) == 1:
            s = q[0]
        elif len(q) == 2:
            s = q[0] + " or " + q[1]
        else:
            s = ", ".join(q[:-1]) + ", or " + q[-1]
        self.err(a, "export-type", '"@%s" annotation requires a variable of type %s, but type "%s" was given instead.'
                 % (name, s, gt.type_name(provided_t)))

    def check_export(self, ci, v, a, declared):
        n = a.name
        # string argument checks
        for i, arg in enumerate(a.args):
            ok, val, tn = lit_value(arg)
            if ok and tn == "String":
                if n != "export_placeholder":
                    if val == "":
                        self.err(arg, "annotation-misuse", 'Argument %d of annotation "@%s" is empty.' % (i + 1, n))
                        return False
                    if "," in val:
                        self.err(arg, "annotation-misuse", 'Argument %d of annotation "@%s" contains a comma. Use separate arguments instead.' % (i + 1, n))
                        return False
                if n == "export_flags":
                    t = val.split(":", 1)
                    if t[0] == "":
                        self.err(arg, "annotation-misuse", 'Invalid argument %d of annotation "@export_flags": Expected flag name.' % (i + 1))
                        return False
                    if len(t) == 2:
                        if t[1] == "":
                            self.err(arg, "annotation-misuse", 'Invalid argument %d of annotation "@export_flags": Expected flag value.' % (i + 1))
                            return False
                        if not re.fullmatch(r"\s*[+-]?\d+", t[1]):
                            self.err(arg, "annotation-misuse", 'Invalid argument %d of annotation "@export_flags": The flag value must be a valid integer.' % (i + 1))
                            return False
                        iv = int(t[1])
                        if iv < 1 or iv >= (1 << 32):
                            self.err(arg, "annotation-misuse", 'Invalid argument %d of annotation "@export_flags": The flag value must be at least 1 and at most 2 ** 32 - 1.' % (i + 1))
                            return False
                    elif i >= 32:
                        self.err(arg, "annotation-misuse", 'Invalid argument %d of annotation "@export_flags": Starting from argument 33, the flag value must be specified explicitly.' % (i + 1))
                        return False
                elif n == "export_node_path":
                    nc = val
                    g = self.project.global_class(val)
                    if g is not None and g.main is not None:
                        nc = g.main.native_base
                    if not class_exists(nc):
                        self.err(arg, "export-type", 'Invalid argument %d of annotation "@export_node_path": The class "%s" was not found in the global scope.' % (i + 1, val))
                        return False
                    if not native_is_sub(nc, "Node"):
                        self.err(arg, "export-type", 'Invalid argument %d of annotation "@export_node_path": The class "%s" does not inherit "Node".' % (i + 1, val))
                        return False
        # the variable's type
        et = declared
        provided = declared
        init_t = self.quick_type(v.init) if v.init is not None else None
        if (et is None or et.kind == "variant") and init_t is not None:
            et = init_t
        if et is None and v.type is None and v.init is not None and v.infer is False:
            et = None
        if et is None and v.type is None and v.init is not None and not v.infer:
            et = None  # unknown initializer type: cannot check
        if provided is None:
            provided = et if et is not None else gt.VARIANT
        # arrays: check the element type
        is_array = False
        is_dict = False
        if et is not None and et.kind == "builtin":
            if et.name == "Array" and et.args:
                is_array = True
                et = et.args[0]
            elif et.name in PACKED_ELEM:
                is_array = True
                et = gt.builtin(PACKED_ELEM[et.name])
            elif et.name == "Dictionary" and len(et.args) == 2:
                is_dict = True
        default_check = True
        if n == "export_range":
            pass
        elif n == "export_multiline":
            default_check = False
            if et is not None and et.kind != "variant" and not (et.kind == "builtin" and et.name in ("String", "Dictionary")):
                self.err_export_type(a, n, ["String", "Dictionary"], provided)
                return False
        elif n == "export":
            default_check = False
            if v.type is None and v.init is None:
                self.err(a, "export-type", 'Cannot use simple "@export" annotation with variable without type or initializer, since type can\'t be inferred.')
                return False
            if et is None:
                if v.type is None and v.init is not None:
                    return True  # initializer type unknown to this pass (the body analyzer reports uninferable cases)
                return True
            subjects = [et]
            if is_dict:
                subjects = [et.args[0], et.args[1]]
            for s in subjects:
                if not self._simple_export_ok(a, ci, s):
                    return False
        elif n == "export_enum":
            default_check = False
            if et is not None and et.kind != "variant":
                ok = et.kind == "builtin" and et.name in ("int", "String", "StringName")
                if not ok:
                    self.err_export_type(a, n, ["int", "String", "StringName"], provided)
                    return False
        if default_check:
            want = EXPORT_TYPE.get(n)
            if want and et is not None and et.kind != "variant":
                have = et.name if et.kind == "builtin" else None
                if not (have == want or (want == "float" and have == "int") or (want == "int" and have == "float")):
                    self.err_export_type(a, n, [want], provided)
                    return False
        return True

    def _simple_export_ok(self, a, ci, t):
        if t.kind in ("builtin", "variant", "enum"):
            return True
        if t.kind in ("native", "script"):
            nb = native_of(t)
            if nb and native_is_sub(nb, "Resource"):
                return True
            if nb and native_is_sub(nb, "Node"):
                if not native_is_sub(ci.native_base, "Node"):
                    self.err(a, "export-type", 'Node export is only supported in Node-derived classes, but the current class inherits "%s".' % ci.native_base)
                    return False
                return True
            self.err(a, "export-type", "Export type can only be built-in, a resource, a node, or an enum.")
            return False
        self.err(a, "export-type", "Export type can only be built-in, a resource, a node, or an enum.")
        return False

    # ---- header (script level) annotations and standalone ones
    def check_header_annotations(self):
        tree = self.tree
        cn, ex = self._cn, self._ex
        limit = 1 << 30
        if cn:
            limit = min(limit, cn[0])
        if ex:
            limit = min(limit, ex)
        first_member = None
        for m in tree.members:
            ml = m.line
            for a in getattr(m, "ann", None) or []:
                ml = min(ml, a.line)
            first_member = ml if first_member is None else min(first_member, ml)
        if first_member is not None:
            limit = min(limit, first_member)
        seen = {}
        for a in tree.ann:
            if a.name in ("tool", "icon", "static_unload") and a.line > limit:
                info = ANNOTATIONS[a.name]
                self.err(a, "annotation-misuse", 'Annotation "@%s" must be at the top of the script, before "extends" and "class_name".' % a.name)
                continue
            if a.name in ("tool", "icon", "static_unload", "abstract"):
                info = self.check_ann_basic(a, SCRIPT | CLASS_LEVEL | STANDALONE)
                if info is None:
                    continue
                if a.name in seen:
                    if a.name == "tool":
                        self.err(a, "annotation-misuse", '"@tool" annotation can only be used once.')
                    elif a.name == "icon":
                        self.err(a, "annotation-misuse", '"@icon" annotation can only be used once.')
                    elif a.name == "static_unload":
                        self.err(a, "annotation-misuse", '"@static_unload" annotation can only be used once per script.')
                    else:
                        self.err(a, "annotation-misuse", '"@abstract" annotation can only be used once per class.')
                seen[a.name] = a
            elif a.name in ("export_category", "export_group", "export_subgroup", "warning_ignore", "warning_ignore_start",
                            "warning_ignore_restore"):
                self.check_ann_basic(a, SCRIPT | CLASS_LEVEL | STANDALONE)
            else:
                self.check_ann_basic(a, SCRIPT | CLASS_LEVEL | STANDALONE)
        # inner-class level standalone annotations are not kept by the parser; statements are checked here
        for ci in all_classes(self.main):
            for m in ci.node.members:
                if isinstance(m, Func):
                    self.check_stmt_annotations(m.body or [])
                elif isinstance(m, Var):
                    for fn in (m.getter, m.setter):
                        if fn is not None:
                            self.check_stmt_annotations(fn.body or [])

    def check_stmt_annotations(self, stmts):
        for st in stmts:
            anns = getattr(st, "ann", None)
            for a in anns or []:
                info = ANNOTATIONS.get(a.name)
                if info is None:
                    self.err(a, "annotation-misuse", 'Unrecognized annotation: "@%s".' % a.name)
                elif not (info[0] & (STATEMENT | STANDALONE)):
                    self.err(a, "annotation-misuse", 'Annotation "@%s" is not allowed in this level.' % a.name)
                else:
                    if info[0] & STANDALONE and a.name not in ("warning_ignore_start", "warning_ignore_restore"):
                        self.err(a, "annotation-misuse", "Unexpected standalone annotation.")
                    else:
                        self.check_ann_basic(a, STATEMENT | STANDALONE)
            for ch in _child_blocks(st):
                self.check_stmt_annotations(ch)

    def check_warning_regions(self):
        """@warning_ignore_start / _restore pairing (text based: the parser attaches standalone annotations to statements)."""
        active = {}
        for i, line in enumerate(self.script.text.split("\n"), 1):
            m = re.match(r"^\s*@(warning_ignore_start|warning_ignore_restore)\((.*)\)\s*(#.*)?$", line)
            if not m:
                continue
            start = m.group(1) == "warning_ignore_start"
            for w in re.findall(r'"([^"]*)"', m.group(2)):
                lw = w.lower()
                if lw not in WARNING_SET:
                    continue  # reported as invalid by check_ann_basic
                if start:
                    if lw in active:
                        self.err(i, "annotation-misuse", 'Warning "%s" is already being ignored by "@warning_ignore_start" at line %d.' % (w.upper(), active[lw]))
                    else:
                        active[lw] = i
                else:
                    if lw not in active:
                        self.err(i, "annotation-misuse", 'Warning "%s" is not being ignored by "@warning_ignore_start".' % w.upper())
                    else:
                        del active[lw]

    # ---- usage based warnings: unused signals, unused private variables
    def check_unused_members(self):
        used_here = set()
        for n in walk(self.tree):
            if isinstance(n, Name):
                used_here.add(n.name)
            elif isinstance(n, Attr):
                used_here.add(n.name)
        text_names = None
        for ci in all_classes(self.main):
            for m in ci.node.members:
                if isinstance(m, Sig):
                    if m.name in used_here:
                        continue
                    if text_names is None:
                        text_names = _project_names(self.project, self.script)
                    if m.name in text_names:
                        continue
                    self.warn(m, "unused-signal", 'The signal "%s" is declared but never explicitly used in the class.' % m.name)
                elif isinstance(m, Var) and not m.is_const and m.name.startswith("_") and not m.name.startswith("__"):
                    pass
            for m in ci.node.members:
                if isinstance(m, Var) and not m.is_const and m.name.startswith("_"):
                    if m.name in used_here:
                        continue
                    if text_names is None:
                        text_names = _project_names(self.project, self.script)
                    if m.name in text_names:
                        continue
                    # setters/getters use the name inside their own bodies, which `used_here` covers
                    self.warn(m, "unused-private-class-variable", 'The class variable "%s" is declared but never used in the class.' % m.name)


def _has_static_data(ci):
    for m in ci.node.members:
        if isinstance(m, Var) and m.is_static and not m.is_const:
            return True
        if isinstance(m, Func) and m.name == "_static_init":
            return True
    return any(_has_static_data(i) for i in ci.inners.values())


def _child_blocks(st):
    if isinstance(st, If):
        return [st.body, st.orelse]
    if isinstance(st, (While, For)):
        return [st.body]
    if isinstance(st, Match):
        return [b.body for b in st.branches]
    return []


def _same_path(a, b):
    return os.path.normpath(a.replace("res://", "")) == os.path.normpath(b.replace("res://", ""))


_AUTOLOAD_CACHE = {}


def _autoload_singletons(project):
    key = id(project)
    r = _AUTOLOAD_CACHE.get(key)
    if r is not None:
        return r
    r = set()
    if project.root:
        pg = os.path.join(project.root, "project.godot")
        if os.path.exists(pg):
            sect = None
            with open(pg, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("[") and line.endswith("]"):
                        sect = line[1:-1]
                    elif sect == "autoload" and "=" in line:
                        k, v = line.split("=", 1)
                        if v.strip().strip('"').startswith("*"):
                            r.add(k.strip())
    _AUTOLOAD_CACHE[key] = r
    return r


_NAMES_CACHE = {}
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _project_names(project, script):
    """Identifiers that appear in project scripts after a '.' or inside string literals (for cross-script signal usage)."""
    key = id(project)
    r = _NAMES_CACHE.get(key)
    if r is None:
        r = {}
        _NAMES_CACHE[key] = r
        project.scan()
        paths = []
        if project.root:
            for dp, dn, fn in os.walk(project.root):
                dn[:] = [d for d in dn if not d.startswith(".")]
                for f in fn:
                    if f.endswith(".gd"):
                        paths.append(os.path.join(dp, f))
        for p in paths:
            try:
                with open(p, encoding="utf-8") as fh:
                    txt = fh.read()
            except OSError:
                continue
            r[p] = set(re.findall(r"\.\s*([A-Za-z_][A-Za-z0-9_]*)", txt)) | set(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', txt)) | set(
                re.findall(r"'([A-Za-z_][A-Za-z0-9_]*)'", txt))
    names = set()
    own = os.path.abspath(project.to_fs(script.path)) if script.path.startswith("res://") else script.path
    for p, s in r.items():
        if os.path.abspath(p) != own:
            names |= s
    # strings of the own script too (emit_signal("x"), connect("x", ...))
    names |= set(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', script.text))
    return names


def enum_values(enode):
    """name -> int for an Enum node when every value is a literal integer expression; None otherwise."""
    out = {}
    prev = -1
    for it in enode.items:
        if it.value is None:
            prev += 1
        else:
            ok, v, tn = lit_value(it.value)
            if not ok or tn != "int":
                return None
            prev = v
        out[it.name] = prev
    return out


# ----------------------------------------------------------------------------------------------------------------
# shadowing (is_shadowing of the analyzer)

def shadow_diag(ci, name, context, local_scope, line, col, only_global=False):
    """SHADOWED_* warning for identifier `name` declared in class `ci` (context: "function parameter", "variable", "enum member"...).
    Returns a Diag or None. Port of GDScriptAnalyzer::is_shadowing. `local_scope` True also checks class members."""
    def mk(msg):
        return Diag(line, col, "warning", "shadow", msg)

    if name in global_function_names():
        return mk('The %s "%s" has the same name as a %s.' % (context, name, "built-in function"))
    if class_exists(name):
        return mk('The %s "%s" has the same name as a %s.' % (context, name, "native class"))
    project = ci.script.project
    gc = project.global_classes.get(name) if (project.scan() or True) else None
    if gc is not None:
        return mk('The %s "%s" has the same name as a %s.' % (context, name, 'global class defined in "%s"' % os.path.basename(gc)))
    if name in VARIANT_TYPE_NAMES:
        return mk('The %s "%s" has the same name as a %s.' % (context, name, "built-in type"))
    if only_global:
        return None
    if local_scope:
        base = ci
        m = base.members.get(name)
        if m is not None:
            return mk('The local %s "%s" is shadowing an already-declared %s at line %d in the current class.'
                      % (context, name, KIND_NAME.get(m.kind, m.kind), _member_line(m)))
        c = base.base
        while c is not None:
            m = c.members.get(name)
            if m is not None:
                bname = c.name or c.script.path
                return mk('The local %s "%s" is shadowing an already-declared %s at line %d in the base class "%s".'
                          % (context, name, KIND_NAME.get(m.kind, m.kind), _member_line(m), bname))
            c = c.base
    nk = native_shadow_kind(name, ci.native_base)
    if nk is not None:
        kind, owner = nk
        return mk('The local %s "%s" is shadowing an already-declared %s in the base class "%s".' % (context, name, kind, owner))
    return None


def _member_line(m):
    return m.node.line


# ----------------------------------------------------------------------------------------------------------------
# warning suppression and levels

def _ignore_ranges(script):
    """warning name -> list of (first_line, last_line) silenced by @warning_ignore and the _start/_restore regions."""
    ranges = {}

    def add(name, a, b):
        ranges.setdefault(name, []).append((a, max(a, b)))

    def names_of(ann):
        out = []
        for arg in ann.args:
            ok, val, tn = lit_value(arg)
            if ok and tn == "String" and val.lower() in WARNING_SET:
                out.append(val.lower())
        return out

    def span(node, ann):
        start = ann.line
        end = node.line
        if isinstance(node, (Var, VarS)):
            end = node_end_line(node.init) if node.init is not None else node.line
        elif isinstance(node, If):
            end = node_end_line(node.cond)
        elif isinstance(node, While):
            end = node_end_line(node.cond)
        elif isinstance(node, For):
            end = node_end_line(node.iter)
        elif isinstance(node, Match):
            end = node_end_line(node.subject)
        elif isinstance(node, Cls):
            end = node.line
            for a2 in node.ann:
                start = min(start, a2.line)
                end = max(end, a2.line)
        elif isinstance(node, Func):
            end = node.line
            for p in node.params:
                end = max(end, p.line)
                if p.default is not None:
                    end = max(end, node_end_line(p.default))
        elif isinstance(node, Branch):
            end = node.line
            for p in node.patterns:
                end = max(end, node_end_line(p))
        else:
            end = node_end_line(node)
        return start, max(start, end)

    tree = script.tree
    if tree is None:
        return ranges
    # header annotations apply to the head class: up to the class_name / extends line
    cn, ex = class_lines(script)
    head_end = max([x for x in ((cn[0] if cn else 0), (ex or 0))] + [1])
    for a in tree.ann:
        if a.name == "warning_ignore":
            for w in names_of(a):
                add(w, a.line, head_end)
    for n in walk(tree):
        anns = getattr(n, "ann", None)
        if not anns or n is tree:
            continue
        if not isinstance(anns, list):
            continue
        for a in anns:
            if getattr(a, "name", None) == "warning_ignore":
                for w in names_of(a):
                    s, e = span(n, a)
                    add(w, s, e)
    # regions (text based)
    active = {}
    for i, line in enumerate(script.text.split("\n"), 1):
        m = re.match(r"^\s*@(warning_ignore_start|warning_ignore_restore)\((.*)\)\s*(#.*)?$", line)
        if not m:
            continue
        for w in re.findall(r'"([^"]*)"', m.group(2)):
            lw = w.lower()
            if lw not in WARNING_SET:
                continue
            if m.group(1) == "warning_ignore_start":
                active.setdefault(lw, i)
            elif lw in active:
                add(lw, active.pop(lw), i)
    return ranges


def project_warning_levels(project):
    """name -> level (0 ignore, 1 warn, 2 error) from project.godot [debug] gdscript/warnings/* (defaults otherwise)."""
    lv = getattr(project, "_warning_levels", None)
    if lv is not None:
        return lv
    lv = dict(DEFAULT_LEVEL)
    enable = True
    if project.root:
        pg = os.path.join(project.root, "project.godot")
        if os.path.exists(pg):
            sect = None
            with open(pg, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("[") and line.endswith("]"):
                        sect = line[1:-1]
                        continue
                    if sect != "debug" or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip()
                    if k == "gdscript/warnings/enable":
                        enable = v.lower() != "false"
                    elif k.startswith("gdscript/warnings/"):
                        name = k[len("gdscript/warnings/"):]
                        if name in lv:
                            try:
                                lv[name] = int(v)
                            except ValueError:
                                pass
    if not enable:
        for k in lv:
            lv[k] = 0
    project._warning_levels = lv
    return lv


def suppress(script, diags):
    """Drop warnings (and the four warning-level-ERROR diagnostics) silenced in the source, then apply project levels.
    Works in place on `diags` and returns it."""
    ranges = _ignore_ranges(script)
    levels = project_warning_levels(script.project)
    out = []
    for d in diags:
        names = warning_names(d)
        if names:
            drop = False
            for w in names:
                for a, b in ranges.get(w, ()):
                    if a <= d.line <= b:
                        drop = True
                        break
                if drop:
                    break
            if drop:
                continue
            lvl = levels.get(names[0], 1)
            if lvl == 0:
                continue
            if lvl == 2 and d.severity == "warning":
                d.severity = "error"
                d.msg += " (Warning treated as error.)"
            elif lvl == 1 and d.severity == "error" and d.code in WARNING_AS_ERROR_CODES:
                d.severity = "warning"
                d.msg = d.msg.replace(" (Warning treated as error.)", "")
        out.append(d)
    diags[:] = out
    return diags


# ----------------------------------------------------------------------------------------------------------------

# parser messages (gdparse) that belong to another tag in the corpus / TAGS.md
_RETAG = (
    ("Parameter with name ", "dup-decl"),
    ('"class_name" can only be used once.', "dup-decl"),
    ("Standalone lambdas cannot be accessed", "lambda"),
)


def check_script(project, script, diags):
    script.ensure_parsed()
    # gdclass reports duplicate enum values with a different text; this module reports Godot's own wording.
    diags[:] = [d for d in diags if not (d.code == "dup-decl" and d.msg.startswith("Enum value ") and "enum value" in d.msg)
                and d.code != "cyclic-inheritance"
                # gdparse does not accept `pass` as a class member yet (Godot does): see docs/REQUESTS_D.md
                and d.msg != 'Unexpected "pass" in class body.']
    for d in diags:
        if d.code == "syntax":
            for prefix, tag in _RETAG:
                if d.msg.startswith(prefix):
                    d.code = tag
    ck = Checker(project, script, diags)
    ck.run()
    ck.check_cycles()


def check_project(project, results):
    import gddecl_proj
    return gddecl_proj.check_project(project, results)

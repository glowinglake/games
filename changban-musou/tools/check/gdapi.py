#!/usr/bin/env python3
"""gdapi: queryable Godot 4.8-stable engine API database (from the class reference XML).

Usage as a library (no Godot binary is ever needed or started):

    import sys; sys.path.insert(0, "tools/check")
    import gdapi
    api = gdapi.load()                    # data/api.json (built from data/xml_src when missing), < 0.5 s
    api.cls("Node3D").methods["look_at"]  # Method
    api.find_member("MeshInstance3D", "global_position")   # ("property", Member, "Node3D")

Usage as a tool:

    python3 tools/check/gdapi.py --build               # rebuild api.json, class_registry.json, api_stats.txt
    python3 tools/check/gdapi.py describe Node3D [--full]
    python3 tools/check/gdapi.py describe-global lerp  # function / constant / enum / singleton / annotation
    python3 tools/check/gdapi.py stats

Source of truth: data/xml_src/*.xml (class reference of 4.8-stable, commit 6b1d9928...) plus, only for the
"instantiable" flag, the registration files in data/src_ref/ (register_*_types.cpp, read as text, never run).

Facts about the XML that the data model follows (all verified on the real files):
  * Typed arrays are written `Node[]` (not `Array[Node]`); typed dictionaries `Dictionary[K, V]`.
    `split_type()` understands both spellings. Types are otherwise kept exactly as the XML writes them.
  * Enums are only named by constants (`<constant enum="...">`); `enum="Node.ProcessMode"` is the full
    spelling, `enum="ProcessMode"` is relative to the class that owns the XML element, or global.
    Each element therefore also carries `enum_full` (resolved at build time), e.g. "Node.ProcessMode",
    "Key", "Variant.Type" (global enums with a dot exist: Variant.Type, Variant.Operator).
  * PI, TAU, INF, NAN are constants of @GDScript.xml, not of @GlobalScope.xml. They are in
    `api.gdscript.constants` AND merged into `api.globals.constants` (Const.owner tells the origin).
  * `<constant>` has no `type` attribute: Const.type is inferred from the value (int/float/Color/Vector2...).
  * The XML lists no `in`/`and`/`or`/`not` operators, only the symbolic ones (see Op).
  * deprecated/experimental: None when absent, otherwise a non-empty message string.
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
XML_DIR = os.path.join(DATA, "xml_src")
SRC_REF_DIR = os.path.join(DATA, "src_ref")
JSON_PATH = os.path.join(DATA, "api.json")
REGISTRY_PATH = os.path.join(DATA, "class_registry.json")
STATS_PATH = os.path.join(DATA, "api_stats.txt")

VERSION = "4.8-stable"
COMMIT = "6b1d9928daae3867beddb1110a99468b4b09cf34"
FORMAT = 1  # bump when the JSON layout changes

# --------------------------------------------------------------------------------------------------
# data classes
# --------------------------------------------------------------------------------------------------


class Arg:
    """One parameter. `type` and `enum` exactly as in the XML; `enum_full` is the resolved enum name or None."""
    __slots__ = ("name", "type", "default", "enum", "enum_full", "bitfield")

    def __init__(self, name, type, default=None, enum=None, enum_full=None, bitfield=False):
        self.name = name
        self.type = type
        self.default = default
        self.enum = enum
        self.enum_full = enum_full
        self.bitfield = bitfield

    def __repr__(self):
        return "Arg(%s)" % _arg_str(self)


class Method:
    """`synthetic`: True for the plain setter/getter of a property. The class reference omits those methods
    (DocTools hides a getter without arguments and a setter with one argument and no return value); they do exist
    and are callable in GDScript (node.set_position(v), node.get_position()), so the database adds them with the
    property's type (the real parameter type can differ slightly, e.g. Node.set_name takes String)."""
    __slots__ = ("name", "ret", "ret_enum", "ret_enum_full", "ret_bitfield", "args", "vararg", "static",
                 "const", "virtual", "required", "deprecated", "experimental", "synthetic")

    def __init__(self, name, ret="void", ret_enum=None, ret_enum_full=None, ret_bitfield=False, args=None,
                 vararg=False, static=False, const=False, virtual=False, required=False,
                 deprecated=None, experimental=None, synthetic=False):
        self.name = name
        self.ret = ret
        self.ret_enum = ret_enum
        self.ret_enum_full = ret_enum_full
        self.ret_bitfield = ret_bitfield
        self.args = args if args is not None else []
        self.vararg = vararg
        self.static = static
        self.const = const
        self.virtual = virtual
        self.required = required
        self.deprecated = deprecated
        self.experimental = experimental
        self.synthetic = synthetic

    def __repr__(self):
        return "Method(%s)" % signature(self)


class Member:
    """A property of a class, or a member of a builtin (Vector2.x). `readonly`: a class property without setter."""
    __slots__ = ("name", "type", "enum", "enum_full", "bitfield", "default", "setter", "getter",
                 "deprecated", "experimental", "readonly", "overrides")

    def __init__(self, name, type, enum=None, enum_full=None, bitfield=False, default=None, setter="",
                 getter="", deprecated=None, experimental=None, readonly=False, overrides=None):
        self.name = name
        self.type = type
        self.enum = enum
        self.enum_full = enum_full
        self.bitfield = bitfield
        self.default = default
        self.setter = setter
        self.getter = getter
        self.deprecated = deprecated
        self.experimental = experimental
        self.readonly = readonly
        self.overrides = overrides

    def __repr__(self):
        return "Member(%s: %s)" % (self.name, self.enum or self.type)


class Signal:
    __slots__ = ("name", "args", "deprecated", "experimental")

    def __init__(self, name, args=None, deprecated=None, experimental=None):
        self.name = name
        self.args = args if args is not None else []
        self.deprecated = deprecated
        self.experimental = experimental

    def __repr__(self):
        return "Signal(%s(%s))" % (self.name, ", ".join(_arg_str(a) for a in self.args))


class Const:
    """`value`: int, float, or str (as in the XML: 'Vector2(0, 0)', 'inf', 'nan'). `type` is inferred.
    `owner`: class name, '@GlobalScope' or '@GDScript'."""
    __slots__ = ("name", "value", "enum", "enum_full", "type", "bitfield", "deprecated", "experimental", "owner")

    def __init__(self, name, value, enum=None, enum_full=None, type="int", bitfield=False, deprecated=None,
                 experimental=None, owner=""):
        self.name = name
        self.value = value
        self.enum = enum
        self.enum_full = enum_full
        self.type = type
        self.bitfield = bitfield
        self.deprecated = deprecated
        self.experimental = experimental
        self.owner = owner

    def __repr__(self):
        return "Const(%s=%r)" % (self.name, self.value)


class Enum:
    """`name` short name; `full_name` 'Node.ProcessMode' or a global name ('Key', 'Variant.Type');
    `owner` the class name, or '' for global enums."""
    __slots__ = ("name", "full_name", "owner", "values", "bitfield")

    def __init__(self, name, full_name, owner="", values=None, bitfield=False):
        self.name = name
        self.full_name = full_name
        self.owner = owner
        self.values = values if values is not None else {}
        self.bitfield = bitfield

    def __repr__(self):
        return "Enum(%s, %d values%s)" % (self.full_name, len(self.values), ", bitfield" if self.bitfield else "")


class ThemeItem:
    __slots__ = ("name", "type", "data_type", "default")

    def __init__(self, name, type, data_type, default=None):
        self.name = name
        self.type = type
        self.data_type = data_type
        self.default = default

    def __repr__(self):
        return "ThemeItem(%s: %s %s)" % (self.name, self.data_type, self.type)


class Ctor:
    __slots__ = ("args",)

    def __init__(self, args=None):
        self.args = args if args is not None else []

    def __repr__(self):
        return "Ctor(%s)" % ", ".join(_arg_str(a) for a in self.args)


class Op:
    """Operator of a builtin. `name`: '+', '-', '*', '/', '%', '**', '==', '!=', '<', '<=', '>', '>=', '&', '|',
    '^', '~', '<<', '>>', 'unary-', 'unary+', '[]'. `right` is None for unary operators."""
    __slots__ = ("name", "left", "right", "ret")

    def __init__(self, name, left, right, ret):
        self.name = name
        self.left = left
        self.right = right
        self.ret = ret

    def __repr__(self):
        return "Op(%s %s %s -> %s)" % (self.left, self.name, self.right, self.ret)


class Annotation:
    __slots__ = ("name", "args", "vararg", "qualifiers")

    def __init__(self, name, args=None, vararg=False, qualifiers=""):
        self.name = name
        self.args = args if args is not None else []
        self.vararg = vararg
        self.qualifiers = qualifiers

    def __repr__(self):
        return "Annotation(%s(%s%s))" % (self.name, ", ".join(_arg_str(a) for a in self.args),
                                         ", ..." if self.vararg else "")


class Cls:
    """A class, singleton, or builtin Variant type.
    kind: "class" | "builtin" | "singleton"; api_type: "core" | "editor"; module: "core" or the module name;
    instantiable: True/False/None (None = unknown; always None for builtins, they use constructors);
    class_flags: list of strings (see build_registry): abstract, virtual, singleton, internal, runtime, custom_instance,
    editor, platform:<name>, builtin, module:<name>."""
    __slots__ = ("name", "parent", "kind", "api_type", "module", "brief", "methods", "members", "signals",
                 "constants", "enums", "theme_items", "constructors", "operators", "indexing_return_type",
                 "is_keyed", "instantiable", "class_flags", "deprecated", "experimental")

    def __init__(self, name, parent=None, kind="class", api_type="core", module="core", brief="",
                 methods=None, members=None, signals=None, constants=None, enums=None, theme_items=None,
                 constructors=None, operators=None, indexing_return_type=None, is_keyed=False,
                 instantiable=None, class_flags=None, deprecated=None, experimental=None):
        self.name = name
        self.parent = parent
        self.kind = kind
        self.api_type = api_type
        self.module = module
        self.brief = brief
        self.methods = methods if methods is not None else {}
        self.members = members if members is not None else {}
        self.signals = signals if signals is not None else {}
        self.constants = constants if constants is not None else {}
        self.enums = enums if enums is not None else {}
        self.theme_items = theme_items if theme_items is not None else {}
        self.constructors = constructors if constructors is not None else []
        self.operators = operators if operators is not None else []
        self.indexing_return_type = indexing_return_type
        self.is_keyed = is_keyed
        self.instantiable = instantiable
        self.class_flags = class_flags if class_flags is not None else []
        self.deprecated = deprecated
        self.experimental = experimental

    def __repr__(self):
        return "Cls(%s%s)" % (self.name, " : " + self.parent if self.parent else "")


class _Namespace:
    """Plain holder with __slots__ (api.globals, api.gdscript)."""
    __slots__ = ()


class GlobalScope(_Namespace):
    """@GlobalScope: functions {name: Method}, constants {name: Const} (also PI/TAU/INF/NAN from @GDScript),
    enums {full name: Enum}, singletons {name: class name}."""
    __slots__ = ("functions", "constants", "enums", "singletons")

    def __init__(self):
        self.functions = {}
        self.constants = {}
        self.enums = {}
        self.singletons = {}


class GDScriptScope(_Namespace):
    """@GDScript: functions {name: Method}, annotations {name: Annotation}, constants {name: Const}."""
    __slots__ = ("functions", "annotations", "constants")

    def __init__(self):
        self.functions = {}
        self.annotations = {}
        self.constants = {}


# --------------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------------

_INT_RE = re.compile(r"-?\d+\Z")
_FLOAT_RE = re.compile(r"-?(?:\d+\.\d*|\d*\.\d+|\d+)(?:[eE][+-]?\d+)?\Z")


def split_type(t):
    """Split a type string into (base, [params]).
    "Array[Node]" -> ("Array", ["Node"]); "Node[]" (the XML spelling) -> ("Array", ["Node"]);
    "Dictionary[StringName, Variant]" -> ("Dictionary", ["StringName", "Variant"]); "Node" -> ("Node", []).
    Nested brackets are kept inside the parameter text: "Array[Array[int]]" -> ("Array", ["Array[int]"])."""
    t = t.strip()
    if t.endswith("[]") and "*" not in t:
        return "Array", [t[:-2].strip()]
    i = t.find("[")
    if i <= 0 or not t.endswith("]"):
        return t, []
    base = t[:i].strip()
    inner = t[i + 1:-1]
    params, depth, cur = [], 0, []
    for ch in inner:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            params.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    last = "".join(cur).strip()
    if last or params:
        params.append(last)
    return base, params


def norm_type(t):
    """Canonical GDScript spelling of a type string: "Node[]" -> "Array[Node]"; others unchanged."""
    base, params = split_type(t)
    if not params:
        return t
    return "%s[%s]" % (base, ", ".join(norm_type(p) for p in params))


def _infer_const_type(value):
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if value in ("inf", "nan", "-inf"):
        return "float"
    m = re.match(r"([A-Za-z_]\w*)\(", value)
    if m:
        return m.group(1)
    return "String"


def _parse_value(s):
    if _INT_RE.match(s):
        return int(s)
    if _FLOAT_RE.match(s):
        return float(s)
    return s


_BB_PARAM = re.compile(r"\[(?:param|method|member|signal|constant|enum|annotation|theme_item|operator|constructor)\s+([^\]]+)\]")
_BB_PAIR = re.compile(r"\[/?(?:b|i|u|s|code|kbd|center|codeblock|codeblocks|gdscript|csharp|br|url[^\]]*|color[^\]]*|font[^\]]*|img[^\]]*|lb|rb)\]")
_BB_CLS = re.compile(r"\[(\w[\w.@]*)\]")


def _clean_bbcode(s):
    s = s.replace("[lb]", "\x01").replace("[rb]", "\x02").replace("[br]", " ")
    s = _BB_PARAM.sub(r"\1", s)
    s = _BB_PAIR.sub("", s)
    s = _BB_CLS.sub(r"\1", s)
    return s.replace("\x01", "[").replace("\x02", "]")


def _first_sentence(text):
    text = " ".join((text or "").split())
    text = _clean_bbcode(text)
    m = re.search(r"(?<=[.!?])\s", text)
    return text[:m.start()] if m else text


def _arg_str(a):
    s = "%s: %s" % (a.name, a.enum or a.type)
    if a.default is not None:
        s += " = %s" % a.default
    return s


def signature(m):
    """GDScript-like one-line signature of a Method."""
    parts = [_arg_str(a) for a in m.args]
    if m.vararg:
        parts.append("...")
    pre = ""
    if m.virtual:
        pre += "virtual "
    if m.static:
        pre += "static "
    post = " const" if m.const else ""
    return "%s%s(%s) -> %s%s" % (pre, m.name, ", ".join(parts), m.ret_enum or m.ret, post)


# --------------------------------------------------------------------------------------------------
# build: XML -> raw model (plain dicts / lists, JSON serialisable)
# --------------------------------------------------------------------------------------------------


def _prune(d):
    return {k: v for k, v in d.items() if v is not None and v is not False and v != [] and v != {}}


def _dep(e, attr):
    """deprecated/experimental attribute: None when absent, otherwise a non-empty message."""
    if attr not in e.attrib:
        return None
    return e.get(attr) or attr


def _parse_args(e):
    out = []
    params = sorted(e.findall("param"), key=lambda p: int(p.get("index", "0")))
    for p in params:
        out.append(_prune({
            "name": p.get("name"), "type": p.get("type"), "default": p.get("default"),
            "enum": p.get("enum"), "bitfield": p.get("is_bitfield") == "true"}))
    return out


def _parse_method(e):
    quals = (e.get("qualifiers") or "").split()
    ret = e.find("return")
    return _prune({
        "name": e.get("name"),
        "ret": ret.get("type") if ret is not None else "void",
        "ret_enum": ret.get("enum") if ret is not None else None,
        "ret_bitfield": ret is not None and ret.get("is_bitfield") == "true",
        "args": _parse_args(e),
        "vararg": "vararg" in quals, "static": "static" in quals, "const": "const" in quals,
        "virtual": "virtual" in quals, "required": "required" in quals,
        "deprecated": _dep(e, "deprecated"), "experimental": _dep(e, "experimental")})


def _parse_xml_class(path, modname):
    with open(path, "rb") as f:
        data = f.read()
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("unexpected DTD in %s" % path)
    root = ET.fromstring(data)
    c = {"name": root.get("name"), "parent": root.get("inherits"), "api_type": root.get("api_type", "core"),
         "module": modname,
         "brief": _first_sentence((root.findtext("brief_description") or "")),
         "deprecated": _dep(root, "deprecated"), "experimental": _dep(root, "experimental")}
    # methods
    c["methods"] = [_parse_method(m) for m in root.findall("methods/method")]
    # members
    members = []
    for m in root.findall("members/member"):
        members.append(_prune({
            "name": m.get("name"), "type": m.get("type", ""), "enum": m.get("enum"),
            "bitfield": m.get("is_bitfield") == "true", "default": m.get("default"),
            "setter": m.get("setter") or None, "getter": m.get("getter") or None,
            "deprecated": _dep(m, "deprecated"), "experimental": _dep(m, "experimental"),
            "overrides": m.get("overrides")}))
    c["members"] = members
    c["signals"] = [_prune({"name": s.get("name"), "args": _parse_args(s),
                            "deprecated": _dep(s, "deprecated"), "experimental": _dep(s, "experimental")})
                    for s in root.findall("signals/signal")]
    consts = []
    for k in root.findall("constants/constant"):
        consts.append(_prune({
            "name": k.get("name"), "value": _parse_value(k.get("value")), "enum": k.get("enum"),
            "bitfield": k.get("is_bitfield") == "true",
            "deprecated": _dep(k, "deprecated"), "experimental": _dep(k, "experimental")}))
    c["constants"] = consts
    c["theme_items"] = [_prune({"name": t.get("name"), "type": t.get("type"), "data_type": t.get("data_type"),
                                "default": t.get("default")}) for t in root.findall("theme_items/theme_item")]
    ctors = []
    for k in root.findall("constructors/constructor"):
        ctors.append({"args": _parse_args(k)})
    c["constructors"] = ctors
    ops = []
    for o in root.findall("operators/operator"):
        nm = o.get("name")
        assert nm.startswith("operator "), nm
        ps = o.findall("param")
        ops.append({"name": nm[len("operator "):].strip(), "right": ps[0].get("type") if ps else None,
                    "right_name": ps[0].get("name") if ps else None, "ret": o.find("return").get("type")})
    c["operators"] = ops
    anns = []
    for a in root.findall("annotations/annotation"):
        q = a.get("qualifiers") or ""
        anns.append(_prune({"name": a.get("name"), "args": _parse_args(a), "vararg": "vararg" in q.split(),
                            "qualifiers": q}))
    c["annotations"] = anns
    return c


def _xml_files(xml_dir):
    out = []
    for fn in sorted(os.listdir(xml_dir)):
        if not fn.endswith(".xml"):
            continue
        parts = fn[:-4].split("__")
        # doc__classes__X.xml -> core ; modules__<mod>__doc_classes__X.xml -> <mod>
        modname = parts[1] if parts[0] == "modules" and len(parts) > 2 else "core"
        out.append((os.path.join(xml_dir, fn), modname))
    return out


_NON_CLASS = {"@GlobalScope", "@GDScript"}


def _build_model(xml_dir):
    """Parse every XML file into the raw model (dicts)."""
    raw = {}
    for path, modname in _xml_files(xml_dir):
        c = _parse_xml_class(path, modname)
        if c["name"] in raw:
            raise ValueError("duplicate class %s" % c["name"])
        raw[c["name"]] = c
    gs = raw.pop("@GlobalScope")
    gd = raw.pop("@GDScript")
    builtin_names = {n for n, c in raw.items() if c["parent"] is None and n != "Object"}
    classes = {n: c for n, c in raw.items() if n not in builtin_names}
    builtins = {n: c for n, c in raw.items() if n in builtin_names}
    return classes, builtins, gs, gd


def _build_enums(classes, builtins, gs, gd):
    """Collect enum definitions from the constants. Returns {full_name: dict(name, owner, values, bitfield)}."""
    defs = {}

    def add(owner, consts):
        for k in consts:
            en = k.get("enum")
            if not en:
                continue
            if owner and "." not in en:
                full = "%s.%s" % (owner, en)
                short, own = en, owner
            elif owner:  # dotted enum in a class: take as is (full name)
                full = en
                own, short = en.split(".", 1)[0], en.split(".", 1)[1]
            else:
                full, short, own = en, en, ""
            d = defs.get(full)
            if d is None:
                d = defs[full] = {"name": short, "owner": own, "values": {}, "bitfield": False}
            d["values"][k["name"]] = k["value"]
            if k.get("bitfield"):
                d["bitfield"] = True

    for n, c in classes.items():
        add(n, c["constants"])
    for n, c in builtins.items():
        add(n, c["constants"])
    add("", gs["constants"])
    return defs


def _make_resolver(defs, parents):
    def chain(cn):
        seen = []
        while cn and cn not in seen:
            seen.append(cn)
            cn = parents.get(cn)
        return seen

    def canon(raw_name, ctx):
        """Resolve an enum string written in the XML of class `ctx` (None for global elements)."""
        if not raw_name:
            return None
        if "." in raw_name:
            if raw_name in defs:
                return raw_name
        else:
            for cn in chain(ctx):
                full = "%s.%s" % (cn, raw_name)
                if full in defs:
                    return full
        if raw_name in defs:
            return raw_name
        return None
    return canon


def _synthesize_accessors(classes):
    """Add the plain setter/getter methods that the class reference hides (see Method.synthetic).
    Returns the number added. Parents are processed first so that an accessor of an ancestor is not duplicated."""
    done = set()
    added = [0]

    def visit(cn):
        if cn in done:
            return
        done.add(cn)
        c = classes[cn]
        par = c["parent"]
        if par in classes:
            visit(par)
        taken = set()
        p = par
        while p in classes:
            taken.update(m["name"] for m in classes[p]["methods"])
            p = classes[p]["parent"]
        taken.update(m["name"] for m in c["methods"])
        for mem in c["members"]:
            if mem.get("overrides"):
                continue
            setter, getter = mem.get("setter"), mem.get("getter")
            enum, enum_full, bit = mem.get("enum"), mem.get("enum_full"), mem.get("bitfield")
            if setter and setter not in taken:
                arg = _prune({"name": mem["name"], "type": mem["type"], "enum": enum, "enum_full": enum_full,
                              "bitfield": bit})
                c["methods"].append(_prune({"name": setter, "ret": "void", "args": [arg],
                                            "deprecated": mem.get("deprecated"), "synthetic": True}))
                taken.add(setter)
                added[0] += 1
            if getter and getter not in taken:
                c["methods"].append(_prune({"name": getter, "ret": mem["type"], "ret_enum": enum,
                                            "ret_enum_full": enum_full, "ret_bitfield": bit, "const": True,
                                            "deprecated": mem.get("deprecated"), "synthetic": True}))
                taken.add(getter)
                added[0] += 1
    for cn in classes:
        visit(cn)
    return added[0]


def _annotate_enums(classes, builtins, gs, gd, canon):
    """Add enum_full to every enum-carrying element; return list of unresolved (where, raw)."""
    unresolved = []

    def fix_args(args, ctx, where):
        for a in args:
            if a.get("enum"):
                full = canon(a["enum"], ctx)
                if full:
                    a["enum_full"] = full
                else:
                    unresolved.append((where, a["enum"]))

    def fix_class(cn, c):
        ctx = cn
        for m in c["methods"]:
            where = "%s.%s" % (cn, m["name"])
            fix_args(m.get("args", []), ctx, where)
            if m.get("ret_enum"):
                full = canon(m["ret_enum"], ctx)
                if full:
                    m["ret_enum_full"] = full
                else:
                    unresolved.append((where + " (return)", m["ret_enum"]))
        for m in c["members"]:
            if m.get("enum"):
                full = canon(m["enum"], ctx)
                if full:
                    m["enum_full"] = full
                else:
                    unresolved.append(("%s.%s (member)" % (cn, m["name"]), m["enum"]))
        for s in c["signals"]:
            fix_args(s.get("args", []), ctx, "%s.%s (signal)" % (cn, s["name"]))
        for k in c["constants"]:
            if k.get("enum"):
                full = canon(k["enum"], ctx)
                if full:
                    k["enum_full"] = full
                else:
                    unresolved.append(("%s.%s (constant)" % (cn, k["name"]), k["enum"]))
        for k in c["constructors"]:
            fix_args(k.get("args", []), ctx, "%s constructor" % cn)

    for cn, c in classes.items():
        fix_class(cn, c)
    for cn, c in builtins.items():
        fix_class(cn, c)
    # global scopes have no class context
    for name, c in (("@GlobalScope", gs), ("@GDScript", gd)):
        for m in c["methods"]:
            where = "%s.%s" % (name, m["name"])
            fix_args(m.get("args", []), None, where)
            if m.get("ret_enum"):
                full = canon(m["ret_enum"], None)
                if full:
                    m["ret_enum_full"] = full
                else:
                    unresolved.append((where + " (return)", m["ret_enum"]))
        for k in c["constants"]:
            if k.get("enum"):
                full = canon(k["enum"], None)
                if full:
                    k["enum_full"] = full
                else:
                    unresolved.append(("%s.%s (constant)" % (name, k["name"]), k["enum"]))
        for a in c["annotations"]:
            fix_args(a.get("args", []), None, "%s.%s" % (name, a["name"]))
    return unresolved


# --------------------------------------------------------------------------------------------------
# build: registration files (instantiable flag)
# --------------------------------------------------------------------------------------------------

_REG_MACRO = {
    "GDREGISTER_CLASS": "class",
    "GDREGISTER_VIRTUAL_CLASS": "virtual",
    "GDREGISTER_ABSTRACT_CLASS": "abstract",
    "GDREGISTER_INTERNAL_CLASS": "internal",
    "GDREGISTER_RUNTIME_CLASS": "runtime",
}
_REG_TMPL = {
    "register_class": "class",
    "register_abstract_class": "abstract",
    "register_custom_instance_class": "custom_instance",
    "register_internal_class": "internal",
    "register_runtime_class": "runtime",
}
_REG_RE = re.compile(
    r"\b(?:(GDREGISTER_(?:CLASS|VIRTUAL_CLASS|ABSTRACT_CLASS|INTERNAL_CLASS|RUNTIME_CLASS))\s*\(\s*([\w:]+)\s*\)"
    r"|ClassDB::(register_(?:class|abstract_class|custom_instance_class|internal_class|runtime_class))\s*<\s*([\w:]+)\s*>)")
_REG_FILE_RE = re.compile(r"(?:^|__)register_[a-z_]*types\.(?:cpp|mm)\Z|__api__api\.cpp\Z|\Amain__main\.cpp\Z")


def _strip_cpp(text):
    """Blank out comments and string/char literal contents, keep newlines and layout."""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        nx = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nx == "/":
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and nx == "*":
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            i += 2
        elif ch == '"' or ch == "'":
            q = ch
            out.append(q)
            i += 1
            while i < n and text[i] != q:
                if text[i] == "\\":
                    i += 1
                if i < n and text[i] == "\n":
                    out.append("\n")
                i += 1
            out.append(q)
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


_TOOLS_RE = re.compile(r"\bTOOLS_ENABLED\b")
_EDITOR_IF_RE = re.compile(
    r"(?<![!\w])if\s*\(\s*(?:Engine::get_singleton\(\)->is_editor_hint\(\)|is_editor)\s*\)")
_GUARD_HDR_RE = re.compile(r"(?:if|else|switch|case|for|while)\b")
_PLATFORM_RE = re.compile(r"\b(ANDROID|IOS|VISIONOS|WEB|MACOS|WINDOWS|LINUXBSD)_ENABLED\b")


def _pp_frame_editor(frame):
    expr, branch, neg = frame
    if not _TOOLS_RE.search(expr):
        return False
    return (branch == "if") != neg


def scan_registrations(src_dir=SRC_REF_DIR):
    """Scan the register_*_types.cpp files (plain text) for ClassDB registrations.
    Returns {class_name: [ {macro, kind, file, line, level, editor, guards, platform} ]}."""
    regs = {}
    for fn in sorted(os.listdir(src_dir)):
        if not _REG_FILE_RE.search(fn):
            continue
        with open(os.path.join(src_dir, fn), "r", encoding="utf-8", errors="replace") as f:
            text = _strip_cpp(f.read())
        file_platform = None
        mp = re.match(r"platform__(\w+?)__api__api\.cpp\Z", fn)
        if mp:
            file_platform = mp.group(1)
        pp = []        # preprocessor frames (expr, branch, negated)
        braces = []    # header text of each open brace
        fn_level = [None]
        buf = []
        cont = False

        def flush(lineno):
            """Return the text collected since the last ; { } or directive; record registrations in it."""
            stmt = " ".join("".join(buf).split())
            del buf[:]
            for m in _REG_RE.finditer(stmt):
                if m.group(1):
                    macro, cname, kind = m.group(1), m.group(2), _REG_MACRO[m.group(1)]
                else:
                    macro, cname, kind = "ClassDB::" + m.group(3), m.group(4), _REG_TMPL[m.group(3)]
                cname = cname.split("::")[-1]
                level = None
                for h in braces:
                    mm = re.search(r"p_level\s*==\s*MODULE_INITIALIZATION_LEVEL_(\w+)|"
                                   r"\Acase\s+MODULE_INITIALIZATION_LEVEL_(\w+)\s*:", h)
                    if mm:
                        level = mm.group(1) or mm.group(2)
                if level is None:
                    level = fn_level[0]
                editor = level == "EDITOR" or any(_pp_frame_editor(fr) for fr in pp)
                guards = []
                for fr in pp:
                    guards.append("#%s%s" % ("else:" if fr[1] == "else" else "", fr[0]))
                for h in braces:
                    if _GUARD_HDR_RE.match(h):
                        guards.append(h)
                        if _EDITOR_IF_RE.search(h):
                            editor = True
                platform = file_platform
                for g in guards:
                    mpl = _PLATFORM_RE.search(g)
                    if mpl and not g.startswith("#else"):
                        platform = mpl.group(1).lower()
                regs.setdefault(cname, []).append({
                    "macro": macro, "kind": kind, "file": fn, "line": lineno, "level": level,
                    "editor": bool(editor), "guards": guards, "platform": platform})
            return stmt

        for lineno, line in enumerate(text.split("\n"), 1):
            s = line.strip()
            if cont:
                cont = s.endswith("\\")
                continue
            if s.startswith("#"):
                flush(lineno)
                cont = s.endswith("\\")
                d = re.match(r"#\s*(\w+)\s*(.*)", s)
                if not d:
                    continue
                kw, rest = d.group(1), d.group(2).strip()
                if kw == "ifdef":
                    pp.append(("defined(%s)" % rest, "if", False))
                elif kw == "ifndef":
                    pp.append(("defined(%s)" % rest, "if", True))
                elif kw in ("if", "elif"):
                    neg = rest.startswith("!") and rest.count("defined") == 1
                    fr = (rest.lstrip("!") if neg else rest, "if", neg)
                    if kw == "if" or not pp:
                        pp.append(fr)
                    else:
                        pp[-1] = fr
                elif kw == "else":
                    if pp:
                        pp[-1] = (pp[-1][0], "else", pp[-1][2])
                elif kw == "endif":
                    if pp:
                        pp.pop()
                continue
            for ch in line:
                if ch == "{":
                    hdr = flush(lineno)
                    braces.append(hdr)
                    if len(braces) == 1:
                        fn_level[0] = None
                    mm = re.search(r"p_level\s*!=\s*MODULE_INITIALIZATION_LEVEL_(\w+)", hdr)
                    if mm and len(braces) == 2:
                        fn_level[0] = mm.group(1)
                elif ch == "}":
                    flush(lineno)
                    if braces:
                        braces.pop()
                elif ch == ";":
                    buf.append(";")
                    flush(lineno)
                else:
                    buf.append(ch)
            buf.append("\n")
        flush(len(text.split("\n")))
    return regs


def _decide_instantiable(cname, kind, api_type, regs):
    """Return (instantiable True/False/None, flags list)."""
    flags = []
    rs = regs.get(cname, [])
    game = [r for r in rs if not r["editor"]]
    editor = [r for r in rs if r["editor"]]
    kinds = {r["kind"] for r in game}
    plats = sorted({r["platform"] for r in game if r["platform"]})
    if kind == "singleton":
        flags.append("singleton")
    if api_type == "editor" or (editor and not game):
        flags.append("editor")
    if "virtual" in kinds:
        flags.append("virtual")
    if "runtime" in kinds:
        flags.append("runtime")
    if "custom_instance" in kinds:
        flags.append("custom_instance")
    if "internal" in kinds and not (kinds & {"class", "virtual", "runtime", "custom_instance"}):
        flags.append("internal")
    if "abstract" in kinds and not (kinds & {"class", "virtual", "runtime", "custom_instance"}):
        flags.append("abstract")
    if game and all(r["platform"] for r in game):
        for p in plats:
            flags.append("platform:" + p)
    if kind == "singleton":
        return False, flags        # GDScript analyzer: "Cannot construct native class ... engine singleton"
    if api_type == "editor":
        return False, flags        # ClassDB::can_instantiate is false for editor-API classes at game runtime
    if kinds & {"class", "virtual", "runtime", "custom_instance"}:
        return True, flags
    if kinds & {"abstract", "internal"}:
        return False, flags
    if editor and not game:
        return False, flags
    return None, flags


# --------------------------------------------------------------------------------------------------
# build: driver
# --------------------------------------------------------------------------------------------------


def build(xml_dir=XML_DIR, out_path=JSON_PATH, src_ref_dir=SRC_REF_DIR, write_stats=True, verbose=True):
    """Rebuild api.json (and class_registry.json, api_stats.txt) from the XML sources."""
    classes, builtins, gs, gd = _build_model(xml_dir)
    # singletons from the members of @GlobalScope
    singletons = {m["name"]: m["type"] for m in gs["members"]}
    singleton_classes = set(singletons.values())
    defs = _build_enums(classes, builtins, gs, gd)
    parents = {n: c["parent"] for n, c in classes.items()}
    canon = _make_resolver(defs, parents)
    unresolved = _annotate_enums(classes, builtins, gs, gd, canon)
    _synthesize_accessors(classes)

    # Const.owner, type, operator class names, builtin indexing info
    for cn, c in list(classes.items()) + list(builtins.items()):
        for k in c["constants"]:
            k["type"] = _infer_const_type(k["value"])
        for o in c["operators"]:
            o["left"] = cn
        c["is_keyed"] = False
        for o in c["operators"]:
            if o["name"] == "[]":
                c["indexing_return_type"] = o["ret"]
                c["is_keyed"] = o.get("right_name") == "key"
    for c in (gs, gd):
        for k in c["constants"]:
            k["type"] = _infer_const_type(k["value"])

    # registrations / instantiable
    regs = scan_registrations(src_ref_dir) if os.path.isdir(src_ref_dir) else {}
    registry = {}
    for cn, c in classes.items():
        kind = "singleton" if cn in singleton_classes else "class"
        c["kind"] = kind
        inst, flags = _decide_instantiable(cn, kind, c["api_type"], regs)
        c["instantiable"] = inst
        c["class_flags"] = flags
        if cn in regs:
            registry[cn] = regs[cn]
    for cn, c in builtins.items():
        c["kind"] = "builtin"
        c["instantiable"] = None
        c["class_flags"] = ["builtin"]
    unreg_xml = sorted(cn for cn, c in classes.items() if cn not in regs and c["instantiable"] is None)
    registered_not_in_xml = sorted(n for n in regs if n not in classes and n not in builtins)

    # enums: class-local ones are attached to their class, global ones (owner "") go to globals
    for cn, c in list(classes.items()) + list(builtins.items()):
        c["enums"] = {d["name"]: {"values": d["values"], "bitfield": d["bitfield"]}
                      for full, d in defs.items() if d["owner"] == cn}
        for o in c["operators"]:
            o.pop("right_name", None)
    gen = {full: {"values": d["values"], "bitfield": d["bitfield"]} for full, d in defs.items() if d["owner"] == ""}

    data = {
        "format": FORMAT, "version": VERSION, "commit": COMMIT,
        "classes": classes, "builtins": builtins,
        "globals": {
            "functions": gs["methods"],
            "constants": gs["constants"],
            "enums": gen,
            "singletons": singletons,
        },
        "gdscript": {
            "functions": gd["methods"],
            "annotations": gd["annotations"],
            "constants": gd["constants"],
        },
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out_path)
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump({"note": "ClassDB registrations found in data/src_ref (4.8-stable); editor=True means guarded by TOOLS_ENABLED, "
                           "editor init level or is_editor_hint",
                   "registrations": registry, "xml_classes_without_registration": unreg_xml,
                   "registered_but_not_in_xml": registered_not_in_xml},
                  f, ensure_ascii=False, indent=1, sort_keys=True)
    global _API
    _API = None
    api = load(out_path)
    if write_stats:
        with open(STATS_PATH, "w", encoding="utf-8") as f:
            f.write(stats_text(api, unresolved))
    if verbose:
        print("built %s: %d classes, %d builtins, unresolved enums %d" %
              (out_path, len(api.classes), len(api.builtins), len(unresolved)))
    return api


# --------------------------------------------------------------------------------------------------
# load
# --------------------------------------------------------------------------------------------------


def _mk_args(lst):
    return [Arg(a["name"], a["type"], a.get("default"), a.get("enum"), a.get("enum_full"), a.get("bitfield", False))
            for a in lst]


def _mk_method(m):
    return Method(m["name"], m.get("ret", "void"), m.get("ret_enum"), m.get("ret_enum_full"),
                  m.get("ret_bitfield", False), _mk_args(m.get("args", ())), m.get("vararg", False),
                  m.get("static", False), m.get("const", False), m.get("virtual", False),
                  m.get("required", False), m.get("deprecated"), m.get("experimental"), m.get("synthetic", False))


def _mk_const(k, owner):
    return Const(k["name"], k["value"], k.get("enum"), k.get("enum_full"), k.get("type", "int"),
                 k.get("bitfield", False), k.get("deprecated"), k.get("experimental"), owner)


def _mk_enum(name, full, owner, d):
    return Enum(name, full, owner, dict(d["values"]), d.get("bitfield", False))


def _mk_cls(c, kind_default, singleton_names):
    cn = c["name"]
    is_class = kind_default == "class"
    members = {}
    for m in c["members"]:
        members[m["name"]] = Member(
            m["name"], m.get("type", ""), m.get("enum"), m.get("enum_full"), m.get("bitfield", False),
            m.get("default"), m.get("setter") or "", m.get("getter") or "", m.get("deprecated"),
            m.get("experimental"), is_class and not m.get("setter"), m.get("overrides"))
    cls = Cls(
        cn, c.get("parent"), c.get("kind", kind_default), c.get("api_type", "core"), c.get("module", "core"),
        c.get("brief", ""),
        {m["name"]: _mk_method(m) for m in c["methods"]},
        members,
        {s["name"]: Signal(s["name"], _mk_args(s.get("args", ())), s.get("deprecated"), s.get("experimental"))
         for s in c["signals"]},
        {k["name"]: _mk_const(k, cn) for k in c["constants"]},
        {},
        {t["name"]: ThemeItem(t["name"], t.get("type"), t.get("data_type"), t.get("default"))
         for t in c["theme_items"]},
        [Ctor(_mk_args(k.get("args", ()))) for k in c["constructors"]],
        [Op(o["name"], o["left"], o.get("right"), o["ret"]) for o in c["operators"]],
        c.get("indexing_return_type"), c.get("is_keyed", False), c.get("instantiable"),
        list(c.get("class_flags", ())), c.get("deprecated"), c.get("experimental"))
    for en, d in c.get("enums", {}).items():
        cls.enums[en] = _mk_enum(en, "%s.%s" % (cn, en), cn, d)
    return cls


class API:
    """The database. See the module docstring."""

    def __init__(self, data):
        self.format = data["format"]
        self.version = data["version"]
        self.commit = data["commit"]
        g = data["globals"]
        self.globals = GlobalScope()
        self.gdscript = GDScriptScope()
        self.classes = {}
        self.builtins = {}
        self._enums = {}          # full name -> Enum
        self._anc = {}
        singletons = dict(g["singletons"])
        for cn, c in data["classes"].items():
            self.classes[cn] = _mk_cls(c, "class", singletons)
        for cn, c in data["builtins"].items():
            self.builtins[cn] = _mk_cls(c, "builtin", singletons)
        self.globals.functions = {m["name"]: _mk_method(m) for m in g["functions"]}
        self.globals.constants = {k["name"]: _mk_const(k, "@GlobalScope") for k in g["constants"]}
        self.globals.enums = {full: _mk_enum(full, full, "", d) for full, d in g["enums"].items()}
        self.globals.singletons = singletons
        gd = data["gdscript"]
        self.gdscript.functions = {m["name"]: _mk_method(m) for m in gd["functions"]}
        self.gdscript.constants = {k["name"]: _mk_const(k, "@GDScript") for k in gd["constants"]}
        self.gdscript.annotations = {
            a["name"]: Annotation(a["name"], _mk_args(a.get("args", ())), a.get("vararg", False), a.get("qualifiers", ""))
            for a in gd["annotations"]}
        for k in self.gdscript.constants.values():
            self.globals.constants.setdefault(k.name, k)
        for e in self.globals.enums.values():
            self._enums[e.full_name] = e
        for cls in list(self.classes.values()) + list(self.builtins.values()):
            for e in cls.enums.values():
                self._enums[e.full_name] = e

    # -- lookup ---------------------------------------------------------------------------------
    def cls(self, name):
        """Class or builtin by name, None if unknown."""
        c = self.classes.get(name)
        if c is None:
            c = self.builtins.get(name)
        return c

    def parent(self, name):
        c = self.cls(name)
        return c.parent if c else None

    def ancestors(self, name):
        """[name, parent, ..., 'Object']; [] for an unknown name; [name] for a builtin."""
        a = self._anc.get(name)
        if a is None:
            a = []
            c = self.cls(name)
            while c is not None and c.name not in a:
                a.append(c.name)
                c = self.cls(c.parent) if c.parent else None
            self._anc[name] = a
        return a

    def is_subclass(self, child, parent):
        """True when `child` is `parent` or derives from it."""
        return parent in self.ancestors(child)

    def children(self, name):
        return [c.name for c in self.classes.values() if c.parent == name]

    def resolve_enum(self, name, ctx=None):
        """Enum by full name ('Node.ProcessMode', 'Key', 'Variant.Type'). With `ctx` (the class that owns the XML
        element) a class-relative name such as 'ProcessMode' is searched in ctx and its ancestors first."""
        if not name:
            return None
        if "." not in name and ctx:
            for cn in self.ancestors(ctx):
                e = self._enums.get("%s.%s" % (cn, name))
                if e is not None:
                    return e
        return self._enums.get(name)

    def find_member(self, cls_name, member_name):
        """(kind, obj, owner_class) for a method / property / signal / constant / enum / theme_item of the class or
        one of its ancestors (most derived wins), None if absent. Builtins are searched on their own."""
        for cn in self.ancestors(cls_name):
            c = self.cls(cn)
            o = c.methods.get(member_name)
            if o is not None:
                return "method", o, cn
            o = c.members.get(member_name)
            if o is not None:
                return "property", o, cn
            o = c.signals.get(member_name)
            if o is not None:
                return "signal", o, cn
            o = c.constants.get(member_name)
            if o is not None:
                return "constant", o, cn
            o = c.enums.get(member_name)
            if o is not None:
                return "enum", o, cn
            o = c.theme_items.get(member_name)
            if o is not None:
                return "theme_item", o, cn
        return None

    def find_all(self, cls_name, member_name):
        """Every (kind, obj, owner) with that name along the inheritance chain (overrides included)."""
        out = []
        for cn in self.ancestors(cls_name):
            c = self.cls(cn)
            for kind, table in (("method", c.methods), ("property", c.members), ("signal", c.signals),
                                ("constant", c.constants), ("enum", c.enums), ("theme_item", c.theme_items)):
                o = table.get(member_name)
                if o is not None:
                    out.append((kind, o, cn))
        return out

    def virtuals(self, cls_name):
        """{name: (Method, owner)} of all virtual methods the class can override (most derived signature wins)."""
        out = {}
        for cn in self.ancestors(cls_name):
            for m in self.cls(cn).methods.values():
                if m.virtual and m.name not in out:
                    out[m.name] = (m, cn)
        return out

    def type_known(self, t):
        """True if the (XML or GDScript spelled) type names something in the database."""
        base, params = split_type(t)
        if base in ("void", "Variant", "Nil") or base in self.classes or base in self.builtins:
            return all(self.type_known(p) for p in params)
        return False

    def find_global(self, name):
        """What a bare identifier can be in GDScript, from the engine API:
        ('function'|'gdscript_function'|'constant'|'enum'|'singleton'|'class'|'builtin', obj) or None."""
        o = self.globals.functions.get(name)
        if o is not None:
            return "function", o
        o = self.gdscript.functions.get(name)
        if o is not None:
            return "gdscript_function", o
        o = self.globals.constants.get(name)
        if o is not None:
            return "constant", o
        o = self.globals.enums.get(name)
        if o is not None:
            return "enum", o
        if name in self.globals.singletons:
            return "singleton", self.classes.get(self.globals.singletons[name])
        o = self.classes.get(name)
        if o is not None:
            return "class", o
        o = self.builtins.get(name)
        if o is not None:
            return "builtin", o
        return None


_API = None


def load(path=None):
    """Load the database (builds api.json from data/xml_src when it is missing). Memoised for the default path.
    Takes about 0.05 s: json decode + object construction, no cache file needed."""
    global _API
    if path is None and _API is not None:
        return _API
    p = path or JSON_PATH
    if not os.path.exists(p):
        if path is not None:
            raise FileNotFoundError(p)
        build(verbose=False)
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != FORMAT:
        raise ValueError("api.json has format %r, gdapi expects %r: run `python3 tools/check/gdapi.py --build`"
                         % (data.get("format"), FORMAT))
    api = API(data)
    if path is None:
        _API = api
    return api


# --------------------------------------------------------------------------------------------------
# stats
# --------------------------------------------------------------------------------------------------


def _all_enum_refs(api):
    """Yield (where, owner_class_or_None, raw_enum, enum_full) for every enum string in the database."""
    for cn, c in list(api.classes.items()) + list(api.builtins.items()):
        for m in c.methods.values():
            if m.ret_enum:
                yield "%s.%s (return)" % (cn, m.name), cn, m.ret_enum, m.ret_enum_full
            for a in m.args:
                if a.enum:
                    yield "%s.%s(%s)" % (cn, m.name, a.name), cn, a.enum, a.enum_full
        for m in c.members.values():
            if m.enum:
                yield "%s.%s (member)" % (cn, m.name), cn, m.enum, m.enum_full
        for s in c.signals.values():
            for a in s.args:
                if a.enum:
                    yield "%s.%s signal(%s)" % (cn, s.name, a.name), cn, a.enum, a.enum_full
        for k in c.constants.values():
            if k.enum:
                yield "%s.%s (constant)" % (cn, k.name), cn, k.enum, k.enum_full
        for ct in c.constructors:
            for a in ct.args:
                if a.enum:
                    yield "%s ctor(%s)" % (cn, a.name), cn, a.enum, a.enum_full
    for m in list(api.globals.functions.values()) + list(api.gdscript.functions.values()):
        if m.ret_enum:
            yield "global %s (return)" % m.name, None, m.ret_enum, m.ret_enum_full
        for a in m.args:
            if a.enum:
                yield "global %s(%s)" % (m.name, a.name), None, a.enum, a.enum_full
    for k in api.globals.constants.values():
        if k.enum:
            yield "global const %s" % k.name, None, k.enum, k.enum_full
    for an in api.gdscript.annotations.values():
        for a in an.args:
            if a.enum:
                yield "annotation %s(%s)" % (an.name, a.name), None, a.enum, a.enum_full


def _all_type_refs(api):
    for cn, c in list(api.classes.items()) + list(api.builtins.items()):
        for m in c.methods.values():
            yield "%s.%s (return)" % (cn, m.name), m.ret
            for a in m.args:
                yield "%s.%s(%s)" % (cn, m.name, a.name), a.type
        for m in c.members.values():
            yield "%s.%s (member)" % (cn, m.name), m.type
        for s in c.signals.values():
            for a in s.args:
                yield "%s.%s signal(%s)" % (cn, s.name, a.name), a.type
        for ct in c.constructors:
            for a in ct.args:
                yield "%s ctor(%s)" % (cn, a.name), a.type
        for o in c.operators:
            yield "%s operator %s" % (cn, o.name), o.ret
            if o.right:
                yield "%s operator %s (right)" % (cn, o.name), o.right
    for m in list(api.globals.functions.values()) + list(api.gdscript.functions.values()):
        yield "global %s (return)" % m.name, m.ret
        for a in m.args:
            yield "global %s(%s)" % (m.name, a.name), a.type


def collect_stats(api):
    """Return an ordered list of (label, value)."""
    cls_all = list(api.classes.values())
    bl = list(api.builtins.values())

    def n(f, items):
        return sum(1 for x in items if f(x))
    out = []
    out.append(("version", api.version))
    out.append(("commit", api.commit))
    out.append(("classes (api.classes)", len(api.classes)))
    out.append(("  api_type core", n(lambda c: c.api_type == "core", cls_all)))
    out.append(("  api_type editor", n(lambda c: c.api_type == "editor", cls_all)))
    out.append(("  singletons", n(lambda c: c.kind == "singleton", cls_all)))
    out.append(("  deprecated", n(lambda c: c.deprecated, cls_all)))
    out.append(("  experimental", n(lambda c: c.experimental, cls_all)))
    out.append(("  instantiable True", n(lambda c: c.instantiable is True, cls_all)))
    out.append(("  instantiable False", n(lambda c: c.instantiable is False, cls_all)))
    out.append(("  instantiable None (unknown)", n(lambda c: c.instantiable is None, cls_all)))
    for fl in ("abstract", "virtual", "internal", "runtime", "custom_instance", "editor"):
        out.append(("  flag " + fl, n(lambda c, fl=fl: fl in c.class_flags, cls_all)))
    out.append(("builtins (api.builtins)", len(api.builtins)))
    for label, getter in (("methods", lambda c: c.methods), ("members", lambda c: c.members),
                          ("signals", lambda c: c.signals), ("constants", lambda c: c.constants),
                          ("enums", lambda c: c.enums), ("theme items", lambda c: c.theme_items)):
        out.append(("class %s" % label, sum(len(getter(c)) for c in cls_all)))
        out.append(("builtin %s" % label, sum(len(getter(c)) for c in bl)))
    out.append(("builtin constructors", sum(len(c.constructors) for c in bl)))
    out.append(("builtin operators", sum(len(c.operators) for c in bl)))
    allm = [m for c in cls_all for m in c.methods.values()]
    out.append(("class methods: virtual", n(lambda m: m.virtual, allm)))
    out.append(("class methods: virtual required", n(lambda m: m.required, allm)))
    out.append(("class methods: static", n(lambda m: m.static, allm)))
    out.append(("class methods: vararg", n(lambda m: m.vararg, allm)))
    out.append(("class methods: const", n(lambda m: m.const, allm)))
    out.append(("class methods: deprecated", n(lambda m: m.deprecated, allm)))
    out.append(("class methods: synthetic property accessors (hidden in the XML)", n(lambda m: m.synthetic, allm)))
    out.append(("class members overriding a parent property", sum(1 for c in cls_all for m in c.members.values() if m.overrides)))
    out.append(("class members read-only", sum(1 for c in cls_all for m in c.members.values() if m.readonly)))
    out.append(("global functions (@GlobalScope)", len(api.globals.functions)))
    out.append(("global constants (incl. @GDScript PI/TAU/INF/NAN)", len(api.globals.constants)))
    out.append(("global enums", len(api.globals.enums)))
    out.append(("global singletons", len(api.globals.singletons)))
    out.append(("@GDScript functions", len(api.gdscript.functions)))
    out.append(("@GDScript annotations", len(api.gdscript.annotations)))
    out.append(("@GDScript constants", len(api.gdscript.constants)))
    refs = list(_all_enum_refs(api))
    bad = [r for r in refs if r[3] is None]
    unresolved = [r for r in refs if api.resolve_enum(r[2], r[1]) is None]
    out.append(("enum references (all spellings)", len(refs)))
    out.append(("enum references unresolvable (build-time enum_full missing)", len(bad)))
    out.append(("enum references unresolvable (resolve_enum with owner class)", len(unresolved)))
    trefs = list(_all_type_refs(api))
    unknown = {}
    for where, t in trefs:
        if not api.type_known(t):
            unknown.setdefault(t, []).append(where)
    out.append(("type references", len(trefs)))
    out.append(("distinct type strings unknown to the database", len(unknown)))
    return out, bad, unknown


def stats_text(api, unresolved_build=None):
    out, bad, unknown = collect_stats(api)
    lines = ["Godot %s (commit %s) API database statistics" % (api.version, api.commit), ""]
    for label, v in out[2:]:
        lines.append("%-62s %s" % (label, v))
    if bad:
        lines.append("")
        lines.append("Unresolvable enum references:")
        for b in bad[:50]:
            lines.append("  %s -> %r" % (b[0], b[2]))
    lines.append("")
    lines.append("Type strings unknown to the database (native pointer types of GDExtension-only methods, etc.):")
    for t in sorted(unknown):
        lines.append("  %-45s e.g. %s" % (t, unknown[t][0]))
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------------
# describe
# --------------------------------------------------------------------------------------------------


def _members_lines(api, cn, c, indent="  "):
    lines = []
    flag = []
    if c.deprecated:
        flag.append("deprecated")
    if c.experimental:
        flag.append("experimental")
    for s in c.signals.values():
        lines.append("%ssignal %s(%s)" % (indent, s.name, ", ".join(_arg_str(a) for a in s.args)))
    for m in c.members.values():
        extra = ""
        if m.readonly:
            extra += " [readonly]"
        if m.overrides:
            extra += " [overrides %s]" % m.overrides
        if m.deprecated:
            extra += " [deprecated]"
        d = " = %s" % m.default if m.default is not None else ""
        lines.append("%svar %s: %s%s%s" % (indent, m.name, m.enum or m.type, d, extra))
    for m in c.methods.values():
        extra = " [deprecated]" if m.deprecated else ""
        if m.synthetic:
            extra += " [property accessor]"
        lines.append("%sfunc %s%s" % (indent, signature(m), extra))
    for e in c.enums.values():
        lines.append("%senum %s%s {%s}" % (indent, e.name, " (bitfield)" if e.bitfield else "",
                                           ", ".join("%s=%s" % kv for kv in e.values.items())))
    plain = [k for k in c.constants.values() if not k.enum]
    for k in plain:
        lines.append("%sconst %s: %s = %s" % (indent, k.name, k.type, k.value))
    for t in c.theme_items.values():
        lines.append("%stheme_%s %s: %s" % (indent, t.data_type, t.name, t.type))
    return lines


def describe(api, name, full=False):
    c = api.cls(name)
    if c is None:
        return "unknown class %r" % name
    out = []
    head = "%s %s" % (c.kind, c.name)
    if c.parent:
        head += " extends " + " > ".join(api.ancestors(name)[1:])
    out.append(head)
    info = ["api=%s" % c.api_type, "module=%s" % c.module]
    if c.kind != "builtin":
        info.append("instantiable=%s" % c.instantiable)
    if c.class_flags:
        info.append("flags=%s" % ",".join(c.class_flags))
    if c.deprecated:
        info.append("DEPRECATED: " + c.deprecated)
    if c.experimental:
        info.append("EXPERIMENTAL")
    out.append("  [" + "; ".join(info) + "]")
    if c.brief:
        out.append("  " + c.brief)
    if c.kind == "builtin":
        for ct in c.constructors:
            out.append("  new %s(%s)" % (c.name, ", ".join(_arg_str(a) for a in ct.args)))
        if c.indexing_return_type:
            out.append("  index [%s] -> %s" % ("key" if c.is_keyed else "int", c.indexing_return_type))
        for o in c.operators:
            if o.name == "[]":
                continue
            out.append("  operator %s%s -> %s" % (o.name, "" if o.right is None else " (%s)" % o.right, o.ret))
        for k in c.constants.values():
            if k.enum:
                continue
            out.append("  const %s: %s = %s" % (k.name, k.type, k.value))
    out.extend(_members_lines(api, name, c))
    anc = api.ancestors(name)[1:]
    for a in anc:
        ac = api.cls(a)
        if full:
            out.append("inherited from %s:" % a)
            out.extend(_members_lines(api, a, ac, "    "))
        else:
            parts = []
            for label, table in (("signals", ac.signals), ("properties", ac.members), ("methods", ac.methods),
                                 ("enums", ac.enums), ("constants", ac.constants)):
                names = [k for k in table]
                if names:
                    parts.append("%s: %s" % (label, " ".join(names)))
            if parts:
                out.append("inherited from %s:" % a)
                for p in parts:
                    out.append("    " + p)
    return "\n".join(out)


def describe_global(api, name):
    out = []
    f = api.globals.functions.get(name)
    if f:
        out.append("@GlobalScope function: func %s" % signature(f))
    f = api.gdscript.functions.get(name)
    if f:
        out.append("@GDScript function: func %s" % signature(f))
    k = api.globals.constants.get(name)
    if k:
        out.append("constant (%s): %s: %s = %r%s" % (k.owner, k.name, k.type, k.value,
                                                      "  enum %s" % k.enum_full if k.enum else ""))
    e = api.globals.enums.get(name)
    if e:
        out.append("global enum %s%s: %s" % (e.full_name, " (bitfield)" if e.bitfield else "",
                                              ", ".join("%s=%s" % kv for kv in e.values.items())))
    if name in api.globals.singletons:
        out.append("singleton %s: class %s" % (name, api.globals.singletons[name]))
    a = api.gdscript.annotations.get(name) or api.gdscript.annotations.get("@" + name)
    if a:
        out.append("annotation %r" % a)
    if name in api.classes or name in api.builtins:
        out.append("class/builtin %s (use `describe %s`)" % (name, name))
    return "\n".join(out) if out else "unknown global %r" % name


def _main(argv):
    if len(argv) >= 2 and argv[1] in ("--build", "build"):
        build()
        return 0
    api = load()
    if len(argv) >= 3 and argv[1] == "describe":
        print(describe(api, argv[2], "--full" in argv[3:]))
        return 0
    if len(argv) >= 3 and argv[1] == "describe-global":
        print(describe_global(api, argv[2]))
        return 0
    if len(argv) >= 2 and argv[1] == "stats":
        print(stats_text(api))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    # import under the real module name (isolated mode `-I` does not put the script folder on sys.path)
    sys.path.insert(0, HERE)
    import gdapi as _self
    sys.exit(_self._main(sys.argv))

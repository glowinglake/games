"""Project index and class tables of the GDScript checker.

    Project(root)                    the Godot project (res:// = root); scripts are parsed lazily and cached
    Script                           one .gd file: text, tree (gdast.Cls), parse diags, main ClassInfo
    ClassInfo                        one class (the script's main class or an inner class): members, base, native base
    Member                           var / const / func / signal / enum / enum_value / class of a ClassInfo

Contract used by gdanalyze.py (expression analysis) and gdcheck.py (driver); see gdtypes.py for T.
"""
import os
import re

import gdapi
import gdtypes as gt
from gdast import *  # noqa: F401,F403
from gdast import Diag
from gdparse import parse

API = gdapi.load()

_CLASS_NAME_RE = re.compile(r"^class_name[ \t]+([A-Za-z_][A-Za-z0-9_]*)", re.M)


class Member:
    """A declared member of a ClassInfo.

    kind: "var" | "const" | "func" | "signal" | "enum" | "enum_value" | "class"
    node: the AST node (Var, Func, Sig, Enum, EnumItem, Cls)
    owner: the ClassInfo that declares it
    declared: T or None; filled by ClassInfo.resolve_member_types()  (explicit type annotation, or enum/class meta type)
    type: property; the final type, filled lazily (for `:=` members the analyzer infers it through project.hooks)
    """
    __slots__ = ("kind", "name", "node", "owner", "static", "_type", "resolving", "enum", "sig", "used")

    def __init__(self, kind, name, node, owner, static=False):
        self.kind = kind
        self.name = name
        self.node = node
        self.owner = owner
        self.static = static
        self._type = None
        self.resolving = False
        self.enum = None     # EnumInfo for kind "enum"; for "enum_value" the owning EnumInfo
        self.sig = None
        self.used = False

    @property
    def type(self):
        if self._type is None:
            self.owner.script.project.hooks.member_type(self)
        return self._type if self._type is not None else gt.WEAK

    @type.setter
    def type(self, v):
        self._type = v

    def __repr__(self):
        return "Member(%s %s in %s)" % (self.kind, self.name, self.owner.display_name)


class ClassInfo:
    def __init__(self, node, outer, script):
        self.node = node
        self.outer = outer
        self.script = script
        self.members = {}               # own members by name
        self.inners = {}                # own inner ClassInfo by name
        self.base = None                # ClassInfo of the script base class, if any
        self.native_base = "RefCounted"  # engine class at the root of the chain
        self.base_resolved = False
        self.resolving = False
        self.cyclic = False
        self.name = node.name or None   # class_name / inner class name
        self.diags_done = False
        self.static_funcs = set()

    @property
    def display_name(self):
        if self.outer is None:
            return self.name or os.path.basename(self.script.path)
        return "%s.%s" % (self.outer.display_name, self.name)

    @property
    def is_main(self):
        return self.outer is None

    def __repr__(self):
        return "ClassInfo(%s)" % self.display_name

    # ---- lookup
    def chain(self):
        """This class and all script base classes (most derived first)."""
        c = self
        seen = set()
        while c is not None and id(c) not in seen:
            seen.add(id(c))
            yield c
            c = c.base

    def find(self, name):
        """Member `name` declared here or in a script base class (not native). Inner classes included."""
        for c in self.chain():
            m = c.members.get(name)
            if m is not None:
                return m
        return None

    def find_visible(self, name):
        """Like find(), but also looks in the lexically enclosing classes for static things (consts, enums, inner classes).
        Returns (member, via_outer: bool)."""
        m = self.find(name)
        if m is not None:
            return m, False
        o = self.outer
        while o is not None:
            m = o.find(name)
            if m is not None and m.kind in ("const", "enum", "enum_value", "class"):
                return m, True
            o = o.outer
        return None, False

    def is_subclass_of(self, other):
        return any(c is other for c in self.chain())

    def all_script_bases(self):
        return list(self.chain())

    def native_chain(self):
        return API.ancestors(self.native_base) if API.cls(self.native_base) else []

    def inherits_native(self, name):
        return self.native_base == name or gt_native_is_sub(self.native_base, name)

    def find_func(self, name):
        m = self.find(name)
        return m if m is not None and m.kind == "func" else None

    def all_members(self):
        for c in self.chain():
            for m in c.members.values():
                yield m


def gt_native_is_sub(child, parent):
    return API.is_subclass(child, parent) if API.cls(child) else False


class EnumInfoLocal(gt.EnumInfo):
    __slots__ = ()


class Script:
    def __init__(self, project, path, text):
        self.project = project
        self.path = path            # "res://scripts/x.gd" or a display name for in-memory sources
        self.text = text
        self.tree = None
        self.parse_diags = []
        self.main = None
        self.diags = []             # analysis diagnostics of this script
        self.analyzed = False
        self.class_name = None
        m = _CLASS_NAME_RE.search(text)
        if m:
            self.class_name = m.group(1)

    def ensure_parsed(self):
        if self.tree is None:
            self.tree, self.parse_diags = parse(self.text, self.path)
            self.class_name = self.tree.class_name
            self.main = build_class(self.tree, None, self, self.diags)
        return self.tree

    @property
    def dirname(self):
        if self.path.startswith("res://"):
            return os.path.dirname(self.path)
        return os.path.dirname(self.path)


class Hooks:
    """Callbacks the analyzer installs so that class tables can ask for inferred member types."""

    def member_type(self, member):
        member._type = gt.WEAK

    def const_value(self, member):
        return gt.NOCONST


class Project:
    def __init__(self, root=None):
        self.root = os.path.abspath(root) if root else None
        self.scripts = {}           # res path or key -> Script
        self.global_classes = {}    # class_name -> res path
        self.autoloads = {}         # name -> res path
        self.hooks = Hooks()
        self.scanned = False
        self.loading = set()

    # ---- paths
    def to_fs(self, respath, base_dir=None):
        if respath.startswith("res://"):
            return os.path.join(self.root or "", respath[6:])
        if os.path.isabs(respath):
            return respath
        if base_dir and base_dir.startswith("res://"):
            return os.path.join(self.root or "", base_dir[6:], respath)
        if base_dir:
            return os.path.join(base_dir, respath)
        return os.path.join(self.root or "", respath)

    def to_res(self, fs):
        fs = os.path.abspath(fs)
        if self.root and fs.startswith(self.root + os.sep):
            return "res://" + fs[len(self.root) + 1:].replace(os.sep, "/")
        return fs

    def resolve_path(self, path, from_script=None):
        """Absolute res path of a path used in preload/load/extends (relative paths are relative to the script)."""
        if path.startswith("res://") or path.startswith("uid://") or os.path.isabs(path):
            return path
        if from_script is not None:
            sp = from_script.path
            if sp.startswith("res://"):
                import posixpath
                return "res://" + posixpath.normpath(posixpath.join(posixpath.dirname(sp[6:]), path))
            return os.path.normpath(os.path.join(os.path.dirname(sp), path))
        return "res://" + path

    def exists(self, path, from_script=None):
        p = self.resolve_path(path, from_script)
        if p.startswith("uid://"):
            return True
        fs = self.to_fs(p) if p.startswith("res://") else p
        return os.path.exists(fs)

    # ---- scripts
    def scan(self):
        """Index class_name declarations and autoloads."""
        if self.scanned or not self.root:
            self.scanned = True
            return
        self.scanned = True
        for dp, dn, fn in os.walk(self.root):
            dn[:] = sorted(d for d in dn if not d.startswith(".") and d not in ("addons",))
            for f in sorted(fn):
                if f.endswith(".gd"):
                    fs = os.path.join(dp, f)
                    try:
                        with open(fs, encoding="utf-8") as fh:
                            txt = fh.read()
                    except OSError:
                        continue
                    m = _CLASS_NAME_RE.search(txt)
                    if m:
                        res = self.to_res(fs)
                        # the first one wins; duplicates are reported by the driver
                        self.global_classes.setdefault(m.group(1), res)
                        self._dups = getattr(self, "_dups", {})
                        self._dups.setdefault(m.group(1), []).append(res)
        pg = os.path.join(self.root, "project.godot")
        if os.path.exists(pg):
            sect = None
            with open(pg, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("[") and line.endswith("]"):
                        sect = line[1:-1]
                    elif sect == "autoload" and "=" in line:
                        k, v = line.split("=", 1)
                        v = v.strip().strip('"')
                        if v.startswith("*"):
                            v = v[1:]
                        self.autoloads[k.strip()] = v

    def duplicate_global_classes(self):
        self.scan()
        return {k: v for k, v in getattr(self, "_dups", {}).items() if len(v) > 1}

    def get_script(self, path, from_script=None):
        """Script for a res:// path (or relative path); None if missing. Cached."""
        p = self.resolve_path(path, from_script)
        s = self.scripts.get(p)
        if s is not None:
            return s
        fs = self.to_fs(p) if p.startswith("res://") else p
        if not os.path.isfile(fs):
            return None
        try:
            with open(fs, encoding="utf-8") as fh:
                txt = fh.read()
        except (OSError, UnicodeDecodeError):
            return None
        s = Script(self, p, txt)
        self.scripts[p] = s
        s.ensure_parsed()
        return s

    def add_source(self, key, text):
        s = Script(self, key, text)
        self.scripts[key] = s
        s.ensure_parsed()
        return s

    def global_class(self, name):
        """Script of a global `class_name` (None if absent)."""
        self.scan()
        p = self.global_classes.get(name)
        if p is None:
            s = None
            for sc in self.scripts.values():
                if sc.class_name == name:
                    s = sc
            return s
        return self.get_script(p)

    def autoload_script(self, name):
        self.scan()
        p = self.autoloads.get(name)
        if p is None:
            return None
        return self.get_script(p)


def build_class(node, outer, script, diags):
    """Create the ClassInfo tree of a parsed Cls node and register members (reporting duplicates)."""
    ci = ClassInfo(node, outer, script)
    kinds = {"var": "variable", "const": "constant", "func": "function", "signal": "signal", "enum": "enum",
             "enum_value": "enum value", "class": "class"}

    def add(m, n):
        old = ci.members.get(m.name)
        if old is not None and m.name:
            diags.append(Diag(n.line, n.col, "error", "dup-decl",
                              '%s "%s" has the same name as a previously declared %s.' % (kinds[m.kind].capitalize(), m.name, kinds[old.kind])))
            return
        if m.name:
            ci.members[m.name] = m

    for mem in node.members:
        if isinstance(mem, Var):
            m = Member("const" if mem.is_const else "var", mem.name, mem, ci, bool(mem.is_static))
            add(m, mem)
        elif isinstance(mem, Func):
            m = Member("func", mem.name, mem, ci, bool(mem.is_static))
            add(m, mem)
        elif isinstance(mem, Sig):
            add(Member("signal", mem.name, mem, ci), mem)
        elif isinstance(mem, Enum):
            vals = {}
            einfo = gt.EnumInfo(mem.name, vals, owner=ci, node=mem)
            for it in mem.items:
                vals[it.name] = None
            if mem.name:
                m = Member("enum", mem.name, mem, ci, True)
                m.enum = einfo
                add(m, mem)
            for it in mem.items:
                if mem.name:
                    continue  # values of a NAMED enum are only reachable as Name.VALUE (Godot); anonymous enums are class constants
                v = Member("enum_value", it.name, it, ci, True)
                v.enum = einfo
                if it.name in ci.members:
                    old = ci.members[it.name]
                    diags.append(Diag(it.line, it.col, "error", "dup-decl",
                                      'Enum value "%s" has the same name as a previously declared %s.' % (it.name, kinds[old.kind])))
                else:
                    ci.members[it.name] = v
        elif isinstance(mem, Cls):
            inner = build_class(mem, ci, script, diags)
            m = Member("class", mem.name, mem, ci, True)
            m.sig = inner
            add(m, mem)
            if mem.name:
                ci.inners[mem.name] = inner
    return ci


# ----------------------------------------------------------------------------------------------------------------
# Inheritance

def resolve_base(ci, diags):
    """Fill ci.base / ci.native_base from `extends`. Reports unknown or cyclic bases (once)."""
    if ci.base_resolved:
        return
    if ci.resolving:
        ci.cyclic = True
        return
    ci.resolving = True
    try:
        ext = ci.node.ext
        project = ci.script.project
        if ext is None:
            ci.native_base = "RefCounted" if ci.outer is None or True else "RefCounted"
            ci.base_resolved = True
            return
        base = None
        names = list(ext.names)
        if ext.path is not None:
            sc = project.get_script(ext.path, ci.script)
            if sc is None:
                diags.append(Diag(ext.line, ext.col, "error", "bad-path", 'Could not resolve super class path "%s".' % ext.path))
                ci.native_base = "Object"
                ci.base_resolved = True
                return
            base = sc.main
        elif names:
            first = names[0]
            # an inner class of this or an enclosing class
            c = ci.outer if ci.outer is not None else None
            found = None
            o = ci
            while o is not None:
                cand = o.inners.get(first)
                if cand is not None and cand is not ci:
                    found = cand
                    break
                if o.outer is None:
                    break
                o = o.outer
            if found is None and ci.outer is None:
                found = ci.inners.get(first) if False else None
            if found is not None:
                base = found
                names = names[1:]
            elif API.cls(first) is not None and first not in gt.BUILTIN_NAMES:
                ci.native_base = first
                ci.base_resolved = True
                if len(names) > 1:
                    diags.append(Diag(ext.line, ext.col, "error", "unknown-type", 'Could not find base class "%s".' % ".".join(names)))
                return
            else:
                sc = project.global_class(first)
                if sc is None:
                    sc2 = project.autoload_script(first)
                    sc = sc2
                if sc is None:
                    diags.append(Diag(ext.line, ext.col, "error", "unknown-type", 'Could not find base class "%s".' % first))
                    ci.native_base = "Object"
                    ci.base_resolved = True
                    return
                base = sc.main
                names = names[1:]
        for n in names:
            inner = base.inners.get(n) if base is not None else None
            if inner is None:
                diags.append(Diag(ext.line, ext.col, "error", "unknown-type", 'Could not find nested type "%s".' % n))
                ci.native_base = "Object"
                ci.base_resolved = True
                return
            base = inner
        if base is not None:
            if base is ci or base.is_subclass_of(ci):
                diags.append(Diag(ci.node.line, ci.node.col, "error", "cyclic-inheritance", "Cyclic inheritance."))
                ci.cyclic = True
                ci.native_base = "Object"
                ci.base_resolved = True
                return
            resolve_base(base, diags)
            if base.cyclic and not base.base_resolved:
                ci.cyclic = True
                diags.append(Diag(ci.node.line, ci.node.col, "error", "cyclic-inheritance", "Cyclic inheritance."))
                ci.native_base = "Object"
                ci.base_resolved = True
                return
            ci.base = base
            ci.native_base = base.native_base
        ci.base_resolved = True
    finally:
        ci.resolving = False


def resolve_bases_in_script(script, diags):
    def rec(ci):
        resolve_base(ci, diags)
        for inner in ci.inners.values():
            rec(inner)
    rec(script.main)


# ----------------------------------------------------------------------------------------------------------------
# Type references

def resolve_typeref(ci, tr, diags=None, allow_void=False):
    """T for a TypeRef (gdast) seen inside class `ci`. Returns None and reports (when diags is not None) if unknown."""
    if tr is None:
        return None
    names = tr.names
    first = names[0]

    def err(msg):
        if diags is not None:
            diags.append(Diag(tr.line, tr.col, "error", "unknown-type", msg))
        return None

    if first == "void" and len(names) == 1:
        return gt.VOID
    project = ci.script.project
    if len(names) == 1 and tr.args:
        if first == "Array" and len(tr.args) == 1:
            e = resolve_typeref(ci, tr.args[0], diags)
            if e is None:
                return None
            return gt.array_of(e.as_value() if not e.meta else e)
        if first == "Dictionary" and len(tr.args) == 2:
            k = resolve_typeref(ci, tr.args[0], diags)
            v = resolve_typeref(ci, tr.args[1], diags)
            if k is None or v is None:
                return None
            return gt.dict_of(k, v)
        return err('Could not find type "%s" in the current scope.' % first)  # only Array/Dictionary take arguments
    cur = None
    if first == "Variant" and len(names) == 1:
        return gt.VARIANT
    if first in gt.BUILTIN_NAMES:
        cur = gt.builtin(first)
    else:
        # inner classes / consts / enums of this class and enclosing classes, then global classes, natives, autoloads
        m, _ = ci.find_visible(first)
        if m is not None:
            cur = _type_of_type_member(ci, m)
        elif first in ("Object",) or (API.cls(first) is not None and not API.cls(first).kind == "builtin"):
            cur = gt.native(first)
        else:
            sc = project.global_class(first)
            if sc is not None:
                cur = gt.script(sc.main, sc.class_name)
            elif first in project.autoloads and False:
                cur = None
    if cur is None:
        return err('Could not find type "%s" in the current scope.' % first)
    for n in names[1:]:
        cur = _type_member(ci, cur, n)
        if cur is None:
            return err('Could not find nested type "%s".' % n)
    return cur


def _type_of_type_member(ci, m):
    if m.kind == "class":
        return gt.script(m.sig, m.sig.display_name)
    if m.kind == "enum":
        return gt.enum_(m.enum, m.owner.display_name + "." + m.name if m.owner.outer is not None else m.name)
    if m.kind == "const":
        # a constant holding a preloaded script used as a type: `const Foo = preload("foo.gd")`
        init = m.node.init
        if isinstance(init, PreloadE) and isinstance(init.path, Lit) and isinstance(init.path.value, str):
            sc = ci.script.project.get_script(init.path.value, ci.script)
            if sc is not None:
                return gt.script(sc.main, sc.class_name or os.path.basename(sc.path))
        if isinstance(init, Name):
            pass
    return None


def _type_member(ci, base, name):
    if base.kind == "script":
        inner = base.info.find(name)
        if inner is not None:
            return _type_of_type_member(base.info, inner)
        return None
    if base.kind == "native":
        r = gt.native_member(base.name, name)
        if r and r[0] == "enum":
            return r[1]
    return None


def make_project_for_source(filename, project_root):
    if project_root is None:
        d = os.path.dirname(os.path.abspath(filename)) if filename and not filename.startswith("<") else os.getcwd()
        project_root = d
    return Project(project_root)

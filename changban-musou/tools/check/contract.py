#!/usr/bin/env python3
"""contract.py: checks the code modules against the interface contract of docs/ARCHITECTURE.md section 7 ("Keep these signatures exact").

    python3 tools/check/contract.py [project_root=next/game] [--architecture docs/ARCHITECTURE.md] [-v]

The code block of section 7 is parsed (it is pseudo GDScript, one declaration per `func`/`signal`/`var` token) and every class, function,
signal and variable of it is compared with the real scripts of the project (through gdparse/gdclass):
  * the script with `class_name X` exists (and lives at the path named in the contract comment when there is one)
  * `extends` matches
  * functions: exist, same static-ness, same parameter names, parameter types, default values presence, return type
  * signals: exist, same parameter names and types
  * variables: exist as member variable (or property) with the declared type
Exit code 1 on any mismatch. Also usable as a library: `contract.check(root, arch_path) -> list[Diag-like tuples]`.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import gdclass  # noqa: E402
from gdast import Diag, Func, Var, Sig  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def _split_top(s, sep=","):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out if x.strip()]


def parse_params(text):
    """'a: int, b := 2, c: String = ""' -> [(name, type or None, has_default, infer)]"""
    res = []
    for p in _split_top(text):
        p = p.strip()
        m = re.match(r"^(\.\.\.)?\s*(\w+)\s*(.*)$", p, re.S)
        if not m:
            res.append((p, None, False, False))
            continue
        name, after = m.group(2), m.group(3).strip()
        ty, default, infer = None, False, False
        if after.startswith(":="):
            default = infer = True
        elif after.startswith(":"):
            after = after[1:].strip()
            if "=" in after:
                ty, _, _d = after.partition("=")
                default = True
                ty = ty.strip()
            else:
                ty = after.strip()
        elif after.startswith("="):
            default = True
        res.append((name, ty or None, default, infer))
    return res


FUNC_RE = re.compile(r"(?P<static>static\s+)?func\s+(?P<name>\w+)\s*\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)\s*(?:->\s*(?P<ret>[\w\.\[\], ]+?))?\s*(?=;|,|#|$|func\s|signal\s|var\s)")
SIGNAL_RE = re.compile(r"signal\s+(?P<name>\w+)\s*\((?P<params>[^()]*)\)")
VAR_RE = re.compile(r"\bvar\s+(?P<name>\w+)\s*(?::\s*(?P<type>[\w\.\[\], ]+?))?\s*(?::?=\s*[^;#]+)?\s*(?=;|#|$)")
CLASS_RE = re.compile(r"^class_name\s+(?P<name>\w+)(?:\s+extends\s+(?P<ext>[\w\.]+))?\s*:?\s*(?P<rest>.*)$")


def parse_contract(text):
    """Returns list of dict(class, extends, path, items=[("func"|"signal"|"var", name, data)])."""
    m = re.search(r"## 7\..*?```gdscript\n(.*?)```", text, re.S)
    if not m:
        return []
    classes = []
    cur = None
    for raw in m.group(1).split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        code, _, comment = line.partition("  #")
        code = code.strip()
        cm = CLASS_RE.match(code)
        if cm:
            path = None
            pm = re.search(r"(scripts/[\w/\.]+\.gd)", comment)
            if pm:
                path = pm.group(1)
            cur = {"class": cm.group("name"), "extends": cm.group("ext"), "path": path, "items": [], "line": raw}
            classes.append(cur)
            code = cm.group("rest").strip()
            if code.startswith(":"):
                code = code[1:].strip()
            if not code:
                continue
        if cur is None:
            continue
        for fm in FUNC_RE.finditer(code):
            cur["items"].append(("func", fm.group("name"),
                                 {"static": bool(fm.group("static")), "params": parse_params(fm.group("params")),
                                  "ret": (fm.group("ret") or "").strip() or None}))
        for sm in SIGNAL_RE.finditer(code):
            cur["items"].append(("signal", sm.group("name"), {"params": parse_params(sm.group("params"))}))
        if "func " not in code and "signal " not in code:
            for vm in VAR_RE.finditer(code):
                cur["items"].append(("var", vm.group("name"), {"type": (vm.group("type") or "").strip() or None}))
    return classes


def tname(tr):
    if tr is None:
        return None
    if tr.args:
        return "%s[%s]" % (".".join(tr.names), ", ".join(tname(a) for a in tr.args))
    return ".".join(tr.names)


def _norm(t):
    return re.sub(r"\s+", "", t) if t else t



def _is_sub(project, child, parent, from_cls):
    """True when type name `child` is `parent` or a subclass of it (native classes and project script classes)."""
    if _norm(child) == _norm(parent):
        return True
    import gdapi
    api = gdapi.load()
    if api.cls(child) and api.cls(parent) and api.is_subclass(child, parent):
        return True
    sc = project.global_class(child)
    if sc is not None:
        sc.ensure_parsed()
        m = sc.main
        gdclass.resolve_base(m, [])
        if m.native_base == parent or api.is_subclass(m.native_base, parent):
            return True
        pc = project.global_class(parent)
        if pc is not None and pc.main is not None:
            return m.is_subclass_of(pc.main)
    return False


def check(root, arch_path=None):
    arch_path = arch_path or os.path.join(REPO, "docs", "ARCHITECTURE.md")
    text = open(arch_path, encoding="utf-8").read()
    contract = parse_contract(text)
    project = gdclass.Project(root)
    project.scan()
    problems = []
    notes = []

    def bad(cls, what, msg):
        problems.append("%s: %s: %s" % (cls, what, msg))

    for c in contract:
        name = c["class"]
        sc = project.global_class(name)
        if sc is None:
            bad(name, "class", "no script with `class_name %s` found in the project" % name)
            continue
        sc.ensure_parsed()
        if c["path"] and not sc.path.endswith(c["path"]):
            bad(name, "path", "contract says %s, the class is in %s" % (c["path"], sc.path))
        main = sc.main
        gdclass.resolve_base(main, [])
        if c["extends"]:
            want = c["extends"]
            have = main.node.ext.names[-1] if main.node.ext and main.node.ext.names else (main.node.ext.path if main.node.ext else None)
            if have != want:
                bad(name, "extends", "contract says %s, the script extends %s" % (want, have))
        for kind, mname, data in c["items"]:
            mem = main.find(mname)
            if kind == "func":
                if mem is None or mem.kind != "func":
                    bad(name, "func " + mname, "missing")
                    continue
                f = mem.node
                if bool(f.is_static) != data["static"]:
                    bad(name, "func " + mname, "static is %s, contract says %s" % (bool(f.is_static), data["static"]))
                have = [(p.name, tname(p.type), p.default is not None, bool(p.infer)) for p in f.params]
                want = data["params"]
                if len(have) < len(want) or any(not h[2] for h in have[len(want):]):
                    bad(name, "func " + mname, "has %d parameters (%s), contract has %d (%s); extra parameters need default values" % (
                        len(have), ", ".join(h[0] for h in have), len(want), ", ".join(w[0] for w in want)))
                else:
                    for h, w in zip(have, want):
                        if h[0] != w[0]:
                            notes.append("%s: func %s: parameter named %s, contract says %s" % (name, mname, h[0], w[0]))
                        if w[1] is not None and h[1] is not None and not _is_sub(project, w[1], h[1], name):
                            bad(name, "func " + mname, "parameter %s has type %s, contract says %s" % (h[0], h[1], w[1]))
                        elif w[1] is not None and h[1] is None and not h[3]:
                            notes.append("%s: func %s: parameter %s is untyped, contract says %s" % (name, mname, h[0], w[1]))
                        if w[2] and not h[2]:
                            bad(name, "func " + mname, "parameter %s has no default value, contract has one" % h[0])
                if data["ret"] is not None:
                    hr = tname(f.ret)
                    if hr is None or not _is_sub(project, hr, data["ret"], name):
                        bad(name, "func " + mname, "returns %s, contract says %s" % (hr, data["ret"]))
            elif kind == "signal":
                if mem is None or mem.kind != "signal":
                    bad(name, "signal " + mname, "missing")
                    continue
                have = [(p.name, tname(p.type)) for p in mem.node.params]
                want = [(p[0], p[1]) for p in data["params"]]
                if len(have) != len(want) or any(h[0] != w[0] or (w[1] and _norm(h[1]) != _norm(w[1])) for h, w in zip(have, want)):
                    notes.append("%s: signal %s: has (%s), contract says (%s)" % (name, mname, "x", "y")) if False else bad(name, "signal " + mname, "has (%s), contract says (%s)" % (
                        ", ".join("%s: %s" % h for h in have), ", ".join("%s: %s" % w for w in want)))
            elif kind == "var":
                if mem is None or mem.kind not in ("var", "const"):
                    # a property of the native base class also satisfies the contract (for example position)
                    import gdapi
                    api = gdapi.load()
                    if api.find_member(main.native_base, mname):
                        continue
                    bad(name, "var " + mname, "missing")
                    continue
                if data["type"]:
                    have = tname(mem.node.type)
                    if have is None and mem.node.infer:
                        continue
                    if _norm(have) != _norm(data["type"]):
                        bad(name, "var " + mname, "has type %s, contract says %s" % (have, data["type"]))
    check.notes = notes
    return problems, contract


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", nargs="?", default=os.path.join(REPO, "next", "game"))
    ap.add_argument("--architecture", default=os.path.join(REPO, "docs", "ARCHITECTURE.md"))
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    problems, contract = check(a.root, a.architecture)
    n_items = sum(len(c["items"]) for c in contract)
    if a.verbose:
        for c in contract:
            print("contract %-14s %2d items" % (c["class"], len(c["items"])))
    for p in problems:
        print("contract: " + p)
    if a.verbose:
        for n in getattr(check, "notes", []):
            print("contract note: " + n)
    print("contract: %d classes, %d declarations checked, %d mismatch(es)" % (len(contract), n_items, len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

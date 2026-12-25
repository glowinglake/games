#!/usr/bin/env python3
"""gdcheck: static checker for GDScript 4 (Godot 4.8) without the engine.

    python3 tools/check/gdcheck.py next/game              # every script of the project (res:// = that folder)
    python3 tools/check/gdcheck.py next/game/scripts/x.gd # single files (project root = nearest project.godot)
    options: --json  --errors-only  --no-warn CODE,...  -q  --stats

Library use:
    import gdcheck
    diags = gdcheck.check_source(text, filename="x.gd", project_root=None)     # list[gdast.Diag]
    diags = gdcheck.check_file(path)
    result = gdcheck.check_project(root)                                       # dict path -> list[Diag]

Pipeline per script (every stage appends Diag objects; severity "error" = Godot refuses to load the script or raises
at run time; "warning" = Godot's default-on warnings and our own advisories):
  1. gdparse        syntax, indentation, loop control
  2. gdclass        class tables, duplicate members, inheritance
  3. gddecl         declaration-level checks (overrides, annotations, exports, constants, signals, paths, class_name)   [optional module]
  4. gdanalyze      function bodies and initializers: names, types, calls, operators, returns, flow, warnings           [optional module]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import gdclass  # noqa: E402
from gdast import Diag  # noqa: E402

SKIP_DIRS = {".godot", ".git", ".import", "node_modules"}


def _optional(name):
    """Import an optional pipeline stage. GDCHECK_DISABLE=gdanalyze,gddecl switches stages off (for isolating one stage in tests)."""
    if name in os.environ.get("GDCHECK_DISABLE", "").split(","):
        return None
    try:
        return __import__(name)
    except ImportError:
        return None


def check_script(project, script):
    """Run every stage on `script` (a gdclass.Script of `project`). Returns the sorted diagnostic list."""
    diags = []
    script.ensure_parsed()
    diags.extend(script.parse_diags)
    diags.extend(script.diags)            # duplicate members found while building the class tables
    _stage("gdclass", diags, gdclass.resolve_bases_in_script, script, diags)
    decl = _optional("gddecl")
    if decl is not None:
        _stage("gddecl", diags, decl.check_script, project, script, diags)
    body = _optional("gdanalyze")
    if body is not None:
        _stage("gdanalyze", diags, body.analyze_script, project, script, diags)
    for d in diags:
        d.path = script.path
    if decl is not None:
        _stage("gddecl.suppress", diags, decl.suppress, script, diags)
    return finalize(script, diags)


def _stage(name, diags, fn, *args):
    """Run one pipeline stage; a crash of the checker itself becomes a visible `internal` diagnostic instead of aborting the run."""
    try:
        fn(*args)
    except RecursionError:
        diags.append(Diag(1, 1, "warning", "internal", "checker stage %s hit the recursion limit (deeply nested source)" % name))
    except Exception as e:  # noqa: BLE001
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1]
        diags.append(Diag(1, 1, "warning", "internal", "checker bug in stage %s: %s: %s (%s:%d)" % (
            name, type(e).__name__, e, os.path.basename(tb.filename), tb.lineno)))


def finalize(script, diags):
    seen = set()
    out = []
    for d in diags:
        k = (d.line, d.col, d.code, d.msg, d.severity)
        if k in seen:
            continue
        seen.add(k)
        out.append(d)
    out.sort(key=lambda d: (d.line, d.col, 0 if d.severity == "error" else 1))
    return out


def check_source(text, filename="<src>", project_root=None):
    """Check source text. `filename` decides how relative preload()/extends paths resolve; project_root is res://."""
    if project_root is None and filename and not filename.startswith("<") and os.path.exists(filename):
        project_root = find_project_root(filename) or os.path.dirname(os.path.abspath(filename))
    project = gdclass.Project(project_root or os.getcwd())
    key = project.to_res(filename) if (filename and not filename.startswith("<") and project.root) else filename
    script = project.add_source(key, text)
    return check_script(project, script)


def check_file(path, project_root=None):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    root = project_root or find_project_root(path)
    project = gdclass.Project(root or os.path.dirname(os.path.abspath(path)))
    key = project.to_res(path)
    script = project.scripts.get(key) or project.add_source(key, text)
    return check_script(project, script)


def find_project_root(path):
    d = os.path.dirname(os.path.abspath(path)) if not os.path.isdir(path) else os.path.abspath(path)
    while True:
        if os.path.exists(os.path.join(d, "project.godot")):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            return None
        d = nd


def list_scripts(root):
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            if f.endswith(".gd"):
                out.append(os.path.join(dp, f))
    return out


def check_project(root, files=None):
    """Check all scripts (or `files`) of a project. Returns {res_path: [Diag]}."""
    project = gdclass.Project(root)
    project.scan()
    result = {}
    project.checked_files = {project.to_res(f) for f in files} if files else None
    for fs in (files or list_scripts(project.root)):
        res = project.to_res(fs)
        script = project.get_script(res)
        if script is None:
            result[res] = [Diag(1, 1, "error", "io", "Cannot read file.", res)]
            continue
        result[res] = check_script(project, script)
    decl = _optional("gddecl")
    if decl is not None and hasattr(decl, "check_project"):
        decl.check_project(project, result)
    return result


def main(argv):
    import argparse
    import time
    ap = argparse.ArgumentParser(description="Static checker for GDScript 4 (Godot 4.8-stable API). Never starts Godot.")
    ap.add_argument("paths", nargs="*", default=[], help="project folder(s) or .gd files (default: next/game)")
    ap.add_argument("--files-from", metavar="FILE", help="read the .gd paths to check from FILE (one per line, - = stdin)")
    ap.add_argument("--json", action="store_true", help="machine readable output")
    ap.add_argument("--errors-only", action="store_true", help="hide warnings")
    ap.add_argument("--no-warn", default="", help="comma separated codes to hide, for example unused-var,shadow")
    ap.add_argument("--only", default="", help="comma separated codes: show only these")
    ap.add_argument("-q", "--quiet", action="store_true", help="only the summary line")
    ap.add_argument("--stats", action="store_true", help="count by code")
    ap.add_argument("--color", action="store_true", help="colour severities (off by default)")
    args = ap.parse_args(argv)
    t0 = time.time()
    hide = {c for c in args.no_warn.split(",") if c}
    only = {c for c in args.only.split(",") if c}
    paths = list(args.paths)
    if args.files_from:
        fh = sys.stdin if args.files_from == "-" else open(args.files_from, encoding="utf-8")
        paths += [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    if not paths:
        paths = ["next/game"]
    total_e = total_w = nfiles = 0
    all_out = []
    by_code = {}
    # group single files by project root so a project is indexed once
    jobs = []        # (root, files or None)
    single = {}
    for p in paths:
        if os.path.isdir(p):
            root = find_project_root(p) or os.path.abspath(p)
            files = list_scripts(p) if os.path.abspath(p) != root else None
            jobs.append((root, files))
        else:
            root = find_project_root(p)
            if root:
                single.setdefault(root, []).append(os.path.abspath(p))
            else:
                jobs.append((None, [p]))
    for root, files in single.items():
        jobs.append((root, files))
    for root, files in jobs:
        if root is None:
            res = {files[0]: check_file(files[0])}
        else:
            res = check_project(root, files)
        for path in sorted(res):
            nfiles += 1 if path.endswith(".gd") else 0
            for d in sorted(res[path], key=lambda d: (d.line, d.col)):
                if d.code in hide or (only and d.code not in only):
                    continue
                if d.severity == "warning" and args.errors_only:
                    continue
                if d.severity == "error":
                    total_e += 1
                else:
                    total_w += 1
                by_code[(d.severity, d.code)] = by_code.get((d.severity, d.code), 0) + 1
                all_out.append((path, d))
    if args.json:
        print(json.dumps([{"path": p, "line": d.line, "col": d.col, "severity": d.severity, "code": d.code, "msg": d.msg}
                          for p, d in all_out], indent=1))
    elif not args.quiet:
        red, yel, off = ("\033[31m", "\033[33m", "\033[0m") if args.color else ("", "", "")
        for p, d in all_out:
            c = red if d.severity == "error" else yel
            print("%s:%d:%d: %s%s%s [%s] %s" % (p.replace("res://", ""), d.line, d.col, c, d.severity, off, d.code, d.msg))
    if args.stats:
        for (sev, code), n in sorted(by_code.items(), key=lambda kv: -kv[1]):
            print("  %5d  %-8s %s" % (n, sev, code))
    print("gdcheck: %d file(s), %d error(s), %d warning(s) in %.1fs" % (nfiles, total_e, total_w, time.time() - t0))
    return 1 if total_e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Project-level checks, run once by gdcheck.check_project after all scripts were checked.

    unknown-action   (warning) a string literal used as an input action name that nothing defines
    bad-path         (error)   project.godot main scene / autoload missing; scene/resource files that reference missing files
    bad-path         (warning) res:// literal passed to FileAccess/DirAccess/ResourceLoader/Image loaders that does not exist
Results are appended to `results` ({res path: [Diag]}); scenes and project.godot appear as extra keys.
"""
import os
import re

from gdast import *  # noqa: F401,F403
from gdast import Diag, walk

# calls whose string-literal arguments are input action names: attribute name -> argument positions (None = all)
ACTION_CALLS = {
    "is_action_pressed": (0,), "is_action_released": (0,), "is_action": (0,), "is_action_just_pressed": (0,),
    "is_action_just_released": (0,), "get_action_strength": (0,), "get_action_raw_strength": (0,), "action_press": (0,),
    "action_release": (0,), "get_axis": (0, 1), "get_vector": (0, 1, 2, 3), "is_action_type": (0,),
}
DEFINING_CALLS = {"add_action", "action_add_event", "has_action"}
# calls on these receivers only count (InputMap / Input / any InputEvent variable); other classes may have methods of the same name
BUILTIN_UI_PREFIX = "ui_"

FILE_LOAD_CALLS = {  # (receiver name or None, method) whose first argument is a path that must exist
    ("FileAccess", "open"), ("ResourceLoader", "load"), ("DirAccess", "open"), ("Image", "load_from_file"),
    ("AudioStreamOggVorbis", "load_from_file"), ("AudioStreamWAV", "load_from_file"), ("FontFile", "load_dynamic_font"),
}


def _project_input_actions(project):
    names = set()
    pg = os.path.join(project.root, "project.godot") if project.root else None
    if pg and os.path.exists(pg):
        sect = None
        with open(pg, encoding="utf-8") as fh:
            for line in fh:
                s = line.rstrip("\n")
                m = re.match(r"^\[(.+)\]\s*$", s)
                if m:
                    sect = m.group(1)
                    continue
                if sect == "input":
                    mm = re.match(r"^([A-Za-z0-9_./-]+)\s*=\s*\{", s)
                    if mm:
                        names.add(mm.group(1))
    return names


def _call_target(call):
    """(receiver-name-or-None, method-name) of a Call node whose callee is a plain name or an attribute."""
    fn = call.fn
    if isinstance(fn, Attr):
        recv = fn.obj.name if isinstance(fn.obj, Name) else None
        return recv, fn.name
    if isinstance(fn, Name):
        return None, fn.name
    return None, None


def _literal_strings(node):
    return {n.value for n in walk(node) if isinstance(n, Lit) and n.kind in ("string", "sname") and isinstance(n.value, str)}


def check_project(project, results):
    root = project.root
    if not root:
        return results
    added = {}
    checked = getattr(project, "checked_files", None)   # set of res paths when only some files are checked, else None

    def add(path, d):
        if checked is not None and path not in checked:
            return
        d.path = path
        added.setdefault(path, []).append(d)

    # make sure every script of the project is parsed (definitions of input actions may live anywhere)
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith(".")]
        for f in fn:
            if f.endswith(".gd"):
                project.get_script(project.to_res(os.path.join(dp, f)))

    # ---- input actions
    defined = _project_input_actions(project)
    uses = []   # (res path, Diag-like info)
    for res, script in list(project.scripts.items()):
        if script.tree is None or not res.startswith("res://"):
            continue
        dynamic_defs = False
        for n in walk(script.tree):
            if not isinstance(n, Call):
                continue
            recv, meth = _call_target(n)
            if meth is None:
                continue
            if meth in DEFINING_CALLS and recv == "InputMap":
                if n.args and isinstance(n.args[0], Lit) and n.args[0].kind in ("string", "sname"):
                    defined.add(n.args[0].value)
                elif n.args:
                    dynamic_defs = True
                    defined |= _literal_strings(script.tree)  # a table of names feeds add_action(name) in a loop: be generous
            if meth in ACTION_CALLS and (recv in ("Input", "InputMap") or recv is not None or True):
                for i in ACTION_CALLS[meth]:
                    if i < len(n.args):
                        a = n.args[i]
                        if isinstance(a, Lit) and a.kind in ("string", "sname") and isinstance(a.value, str):
                            uses.append((res, a, a.value))
    for res, a, name in uses:
        if name.startswith(BUILTIN_UI_PREFIX) or name in defined:
            continue
        add(res, Diag(a.line, a.col, "warning", "unknown-action",
                      'The input action "%s" is not defined in project.godot nor added with InputMap.add_action().' % name))

    # ---- project.godot
    pg = os.path.join(root, "project.godot")
    if os.path.exists(pg) and checked is None:
        sect = None
        with open(pg, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                s = line.strip()
                m = re.match(r"^\[(.+)\]$", s)
                if m:
                    sect = m.group(1)
                    continue
                if "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip()
                path = None
                if sect == "application" and k == "run/main_scene":
                    path = v.strip('"')
                elif sect == "autoload":
                    path = v.strip('"').lstrip("*")
                elif sect == "application" and k == "config/icon":
                    path = v.strip('"')
                if path and path.startswith("res://") and not os.path.exists(project.to_fs(path)):
                    add("res://project.godot", Diag(i, 1, "error", "bad-path", '%s "%s" does not exist.' % (
                        "Main scene" if k == "run/main_scene" else "Autoload script" if sect == "autoload" else "File", path)))

    # ---- scenes and resources: ext_resource paths
    for dp, dn, fn in os.walk(root if checked is None else os.devnull):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if not f.endswith((".tscn", ".tres")):
                continue
            fs = os.path.join(dp, f)
            res = project.to_res(fs)
            try:
                with open(fs, encoding="utf-8") as fh:
                    lines = fh.read().split("\n")
            except (OSError, UnicodeDecodeError):
                continue
            for i, line in enumerate(lines, 1):
                if line.startswith("[ext_resource"):
                    m = re.search(r'path="([^"]+)"', line)
                    if m and m.group(1).startswith("res://") and not os.path.exists(project.to_fs(m.group(1))):
                        add(res, Diag(i, 1, "error", "bad-path", 'Resource "%s" does not exist.' % m.group(1)))

    # ---- literal res:// paths passed to file loaders
    for res, script in list(project.scripts.items()):
        if script.tree is None or not res.startswith("res://"):
            continue
        for n in walk(script.tree):
            if not isinstance(n, Call):
                continue
            tgt = _call_target(n)
            if tgt in FILE_LOAD_CALLS and n.args:
                a = n.args[0]
                if isinstance(a, Lit) and a.kind == "string" and a.value.startswith("res://") and "*" not in a.value:
                    if not os.path.exists(project.to_fs(a.value)):
                        add(res, Diag(a.line, a.col, "warning", "bad-path",
                                      'Path "%s" does not exist (%s.%s).' % (a.value, tgt[0], tgt[1])))

    for path, ds in added.items():
        lst = results.setdefault(path, [])
        lst.extend(ds)
        lst.sort(key=lambda d: (d.line, d.col, 0 if d.severity == "error" else 1))
    return results

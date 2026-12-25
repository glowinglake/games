"""Helper for test_gdrt_engine: calls every API method of every instantiable engine class with generated arguments.
Only GDError may escape (a missing/invalid argument is a Godot error too); anything else is a bug of the stub."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gdapi  # noqa: E402
from gdrt import engine as E  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.obj import pyname  # noqa: E402

SKIP_METHODS = {"free", "queue_free", "set_script", "notification", "propagate_notification", "call_deferred", "emit_signal", "reparent",
                "replace_by", "quit", "change_scene_to_file", "change_scene_to_packed", "change_scene_to_node", "set_pause", "delay_msec", "delay_usec"}


def make_arg(a, cache):
    ty = a.type
    base, targs = E.split_type(ty)
    if a.enum:
        return 0
    if base == "Object" or (gdapi.load().cls(base) is not None and base not in cache.get("_bad", ())):
        info = gdapi.load().cls(base)
        if info is not None and info.instantiable is not False and info.kind != "singleton":
            try:
                return E.cls(base)()
            except Exception:
                cache.setdefault("_bad", set()).add(base)
                return None
        return None
    return E.default_for(ty)


def walk():
    api = gdapi.load()
    E.reset()
    E.new_tree()
    cache = {}
    problems = []
    calls = 0
    for name, info in sorted(api.classes.items()):
        if info.instantiable is False or info.kind == "singleton" or info.api_type != "core":
            continue
        try:
            o = E.cls(name)()
        except Exception as e:
            problems.append((name, "new", repr(e)[:100]))
            continue
        for pn in info.members:
            try:
                getattr(o, pyname(pn))
            except Exception as e:
                problems.append((name, "get " + pn, repr(e)[:100]))
        for mn, m in info.methods.items():
            if m.virtual or mn.startswith("_") or m.static or mn in SKIP_METHODS:
                continue
            f = getattr(o, pyname(mn), None)
            if f is None:
                problems.append((name, "missing " + mn, ""))
                continue
            args = [make_arg(a, cache) for a in m.args if a.default is None]
            if any(x is None and gdapi.load().cls(E.split_type(a.type)[0]) is not None and E.split_type(a.type)[0] != "Variant"
                   for x, a in zip(args, [a for a in m.args if a.default is None])):
                continue        # a required object argument that cannot be built: skipped
            calls += 1
            try:
                f(*args)
            except GDError:
                pass
            except Exception as e:
                problems.append((name, "call %s%r" % (mn, args)[:60], type(e).__name__ + ": " + str(e)[:80]))
    return calls, problems


SING_SKIP = {"crash", "kill", "execute", "create_process", "shell_open", "shell_show_in_file_manager", "read_string_from_stdin", "alert", "move_to_trash",
             "delay_msec", "delay_usec", "request_permission", "request_permissions", "open_with_program", "set_restart_on_exit"}


def walk_singletons():
    api = gdapi.load()
    E.reset()
    E.new_tree()
    cache = {}
    problems = []
    calls = 0
    for name in sorted(api.globals.singletons):
        info = api.cls(name)
        if info is None or info.api_type != "core":
            continue
        try:
            o = E.singleton(name)
        except Exception as e:
            problems.append((name, "singleton", repr(e)[:100]))
            continue
        for pn in info.members:
            try:
                getattr(o, pyname(pn))
            except Exception as e:
                problems.append((name, "get " + pn, repr(e)[:100]))
        for mn, m in info.methods.items():
            if m.virtual or mn.startswith("_") or mn in SING_SKIP or mn in SKIP_METHODS:
                continue
            f = getattr(o, pyname(mn), None)
            if f is None:
                problems.append((name, "missing " + mn, ""))
                continue
            req = [a for a in m.args if a.default is None]
            args = [make_arg(a, cache) for a in req]
            if any(x is None and gdapi.load().cls(E.split_type(a.type)[0]) is not None and E.split_type(a.type)[0] != "Variant" for x, a in zip(args, req)):
                continue
            calls += 1
            try:
                f(*args)
            except GDError:
                pass
            except Exception as e:
                problems.append((name, "call %s%r" % (mn, args)[:60], type(e).__name__ + ": " + str(e)[:80]))
    return calls, problems


if __name__ == "__main__":
    c, p = walk_singletons()
    print(c, "singleton calls", len(p), "problems")
    for x in p[:80]:
        print(x)
    c, p = walk()
    print(c, "calls", len(p), "problems")
    for x in p[:80]:
        print(x)

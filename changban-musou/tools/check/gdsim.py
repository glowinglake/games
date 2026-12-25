#!/usr/bin/env python3
"""gdsim: runs GDScript logic outside the engine (GDScript -> Python transpiler + gdrt runtime). Never starts Godot.

    python3 tools/check/gdsim.py tools/check/tests/ai_director.gd         run a test script (see below)
    python3 tools/check/gdsim.py tests/foo.py                              run a python test (a `sim` object is predefined)
    python3 tools/check/gdsim.py --all                                     every test of tools/check/tests/sim (py and gd)
    python3 tools/check/gdsim.py --transpile next/game/scripts/x.gd        print the generated Python
    python3 tools/check/gdsim.py --typecheck-all [--project game]          transpile + compile every script of the project
    options: --project DIR (res:// root, default next/game)  --seed N  -q

A `.gd` test script is run like this: if it extends SceneTree, `_init()` runs as the main loop script (`quit(code)` gives the
exit code). Otherwise the script is instantiated; `_init()` runs as usual, then `run()` (or `main()`) when it exists; an int
return value is the exit code (0 = pass; the tests return their number of failed checks).

Library use (see tools/check/README.md):
    from gdsim import Sim
    sim = Sim("next/game")
    Fighter = sim.load("Fighter")              # class_name or res:// path -> Python class of the script
    f = sim.new("Fighter"); f.setup("zhao_yun", 0, 0, 1.0)
    sim.run(5.0)                               # step the scene tree for 5 simulated seconds
"""
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import gdapi  # noqa: E402
import gdrt  # noqa: E402
from gdrt import config as _config  # noqa: E402
from gdrt import obj, core  # noqa: E402
from gdrt import globals as G  # noqa: E402
from gdrt.errors import GDError  # noqa: E402

import gdsim_rt  # noqa: E402
import gdtranspile as T  # noqa: E402

API = gdapi.load()
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LINE_MAPS = {}     # python filename -> (res path, line_map)


# --------------------------------------------------------------------------------------------------------------------
# GDScript level error reporting
class GDScriptError(GDError):
    """A GDError with the GDScript call stack that was recorded when the Python exception was converted."""

    def __init__(self, msg, stack=None, cause=None):
        GDError.__init__(self, msg)
        self.gd_message = msg
        self.gd_stack = stack or []
        self.cause = cause

    def __str__(self):
        base = self.gd_message
        if self.gd_stack:
            base += "\n" + "\n".join("   at: %s:%d (%s)" % s for s in self.gd_stack)
        return base


def gd_stack_of(exc):
    """Stack of (script path, GDScript line, function) from the traceback of a Python exception (innermost first)."""
    out = []
    tb = exc.__traceback__
    frames = []
    while tb is not None:
        frames.append((tb.tb_frame, tb.tb_lineno))
        tb = tb.tb_next
    for fr, ln in reversed(frames):
        ent = LINE_MAPS.get(fr.f_code.co_filename)
        if ent is None:
            continue
        path, lm = ent
        gl = lm[ln] if 0 < ln < len(lm) else 0
        out.append((path, gl, fr.f_code.co_name))
    return out


def convert_exception(e):
    """GDScriptError for any exception raised while running generated code (GDErrors keep their message)."""
    if isinstance(e, GDScriptError):
        return e
    stack = gd_stack_of(e)
    if isinstance(e, GDError):
        return GDScriptError(str(e), stack, e)
    if isinstance(e, AttributeError):
        msg = str(e)
        # 'NoneType' object has no attribute 'foo'
        import re
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", msg)
        if m:
            base = "Nil" if m.group(1) == "NoneType" else m.group(1)
            msg = "Invalid call. Nonexistent function '%s' in base '%s'." % (obj.gdname(m.group(2)), base)
        return GDScriptError(msg, stack, e)
    if isinstance(e, IndexError):
        return GDScriptError("Out of bounds get index (%s)" % e, stack, e)
    if isinstance(e, ZeroDivisionError):
        return GDScriptError("Division by zero error in operator '/'.", stack, e)
    if isinstance(e, TypeError):
        return GDScriptError("Invalid operands or arguments: %s" % e, stack, e)
    if isinstance(e, KeyError):
        return GDScriptError("Invalid access to property or key %s." % e, stack, e)
    if isinstance(e, RecursionError):
        return GDScriptError("Stack overflow (infinite recursion).", stack, e)
    return GDScriptError("%s: %s" % (type(e).__name__, e), stack, e)


# --------------------------------------------------------------------------------------------------------------------
class Module:
    def __init__(self, path, info, res):
        self.path = path
        self.info = info
        self.res = res
        self.ns = None
        self.main = None
        self.executed = False
        self.injected = set()
        self.inited = False


class Sim(T.Env):
    def __init__(self, project_root="next/game", seed=None, reset_engine=True):
        root = os.path.abspath(project_root if os.path.isabs(project_root) else os.path.join(os.getcwd(), project_root))
        if not os.path.isdir(root) and os.path.isdir(os.path.join(REPO, project_root)):
            root = os.path.join(REPO, project_root)
        self.root = root
        _config.res_root = root
        self.infos = {}
        self.modules = {}
        self.fold_gens = {}
        self.init_queue = []
        self.waiters = {}
        self.autoloads_def = {}
        self.autoload_inst = {}
        self.global_paths = {}
        self.errors = []
        self.depth = 0
        self.transpile_time = 0.0
        self._scan()
        from gdrt import engine
        self.engine = engine
        if reset_engine:
            try:
                engine.reset()
            except Exception:
                pass
        try:
            self.tree = engine.new_tree()
        except ImportError as e:        # engine stubs of S2 not complete yet
            self.tree = None
            self.errors.append("engine.new_tree failed: %s" % e)
        if seed is not None:
            gdrt.rand.seed_global(seed) if hasattr(gdrt.rand, "seed_global") else G.GLOBALS["seed"](seed)
        self.base_ns = dict(gdsim_rt.HELPERS)
        self.base_ns["_r_preload"] = self.preload
        self.base_ns["_r_autoload"] = self.get_autoload
        self.base_ns["__builtins__"] = __builtins__
        G.resource_loader = self.load_resource
        obj.loader.script_loader = self.script_class_for_path
        self._install_loader()
        self.autoload = _AutoloadView(self)

    # ---- project scan
    def _scan(self):
        import re
        rx = re.compile(r"^class_name[ \t]+([A-Za-z_][A-Za-z0-9_]*)", re.M)
        for dp, dn, fn in os.walk(self.root):
            dn[:] = [d for d in dn if not d.startswith(".")]
            for f in fn:
                if f.endswith(".gd"):
                    full = os.path.join(dp, f)
                    try:
                        with open(full, encoding="utf-8") as fh:
                            txt = fh.read()
                    except OSError:
                        continue
                    m = rx.search(txt)
                    if m:
                        res = "res://" + os.path.relpath(full, self.root).replace(os.sep, "/")
                        self.global_paths.setdefault(m.group(1), res)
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
                        self.autoloads_def[k.strip()] = v

    def _install_loader(self):
        pass

    _GDRT_NATIVE = ("RandomNumberGenerator", "JSON", "FileAccess", "DirAccess", "RegEx", "RegExMatch", "Marshalls",
                    "HashingContext", "ConfigFile")

    def engine_class(self, name):
        """Python class for an engine class name: gdrt's own implementation (rand, misc) wins over the generic stub."""
        if name in self._GDRT_NATIVE:
            for modname in ("rand", "misc"):
                mod = getattr(gdrt, modname, None)
                c = getattr(mod, name, None) if mod is not None else None
                if c is not None:
                    return c
        return self.engine.cls(name)

    # ---- Env interface (gdtranspile)
    def fs(self, path):
        if path.startswith("res://"):
            return os.path.join(self.root, path[6:])
        return path

    def norm(self, path):
        if path.startswith("res://"):
            rest = os.path.normpath(path[6:]).replace(os.sep, "/")
            return "res://" + rest
        if os.path.isabs(path):
            full = os.path.normpath(path)
            if full.startswith(self.root + os.sep):
                return "res://" + os.path.relpath(full, self.root).replace(os.sep, "/")
            return full
        return path

    def resolve_path(self, path, from_info):
        if path.startswith("res://") or path.startswith("uid://"):
            return self.norm(path)
        if os.path.isabs(path):
            full = os.path.normpath(path)
            if full.startswith(self.root + os.sep):
                return "res://" + os.path.relpath(full, self.root).replace(os.sep, "/")
            return full
        if from_info is not None and os.path.isabs(from_info.path):
            return self.norm(os.path.join(os.path.dirname(from_info.path), path))
        base = os.path.dirname(from_info.path[6:]) if from_info is not None and from_info.path.startswith("res://") else ""
        return self.norm("res://" + os.path.join(base, path))

    def script_info(self, path):
        path = self.norm(path)
        info = self.infos.get(path)
        if info is not None:
            return info
        fs = self.fs(path)
        if not os.path.isfile(fs):
            return None
        with open(fs, encoding="utf-8") as fh:
            text = fh.read()
        info = T.ScriptInfo(path, text)
        self.infos[path] = info
        return info

    def global_class(self, name):
        p = self.global_paths.get(name)
        return self.script_info(p) if p else None

    def autoload_names(self):
        return self.autoloads_def

    def autoload_info(self, name):
        p = self.autoloads_def.get(name)
        if p is None or not p.endswith(".gd"):
            return None
        return self.script_info(p)

    def file_exists(self, path):
        return os.path.exists(self.fs(path))

    def fold_gen(self, info):
        g = self.fold_gens.get(id(info))
        if g is None:
            g = T.Generator(info, self)
            T.resolve_tables(info, self)
            self.fold_gens[id(info)] = g
        return g

    # ---- loading
    def load_module(self, path):
        path = self.norm(path)
        m = self.modules.get(path)
        if m is not None:
            return m
        info = self.script_info(path)
        if info is None:
            raise GDError("Cannot open file '%s'." % path)
        t0 = time.time()
        res = T.transpile(info, self)
        self.transpile_time += time.time() - t0
        m = Module(path, info, res)
        self.modules[path] = m
        fname = "<gd:%s>" % path
        LINE_MAPS[fname] = (path, res.line_map)
        try:
            code = compile(res.source, fname, "exec")
        except SyntaxError as e:
            raise GDError("internal transpiler error in %s: %s (python line %s):\n%s" % (
                path, e, e.lineno, "\n".join(res.source.split("\n")[max(0, (e.lineno or 1) - 3):(e.lineno or 1) + 2]))) from None
        ns = dict(self.base_ns)
        m.ns = ns
        ns["__name__"] = "gdscript:" + path
        self.depth += 1
        try:
            for d in res.deps:
                self.load_module(d)
            self._inject(m, strict=False)
            exec(code, ns)
            m.main = ns[info.main.alias]
            m.executed = True
            self._fix_waiters(m)
            self._inject(m, strict=True)
        finally:
            self.depth -= 1
        self.init_queue.append(m)
        if self.depth == 0:
            self.run_static_inits()
        return m

    def _target_class(self, path, chain):
        m = self.load_module(path) if path not in self.modules else self.modules[path]
        if not m.executed:
            return None
        c = m.main
        for n in chain:
            c = getattr(c, T.member_py(n))
        return c

    def _inject(self, m, strict):
        res = m.res
        ns = m.ns
        needs = res.needs
        eng = self.engine
        for n in needs["engine"]:
            k = "_e_" + n
            if k not in ns:
                ns[k] = self.engine_class(n)
        for n in needs["singletons"]:
            k = "_s_" + n
            if k not in ns:
                ns[k] = eng.singleton(n)
        for n in needs["builtins"]:
            if n not in ns:
                v = getattr(gdrt, n, None)
                if v is not None:
                    ns[n] = v
        for n in needs["util"]:
            k = "_u_" + n
            if k not in ns:
                f = G.GLOBALS.get(n)
                if f is None:
                    f = getattr(G, n)
                ns[k] = f
        for n in needs["globals"]:
            k = "_g_" + n
            if k in ns:
                continue
            p = self.global_paths.get(n)
            dm = self.modules.get(p)
            if dm is None and (strict or p in [x for x in m.res.deps]):
                dm = self.load_module(p)
            if dm is not None and dm.executed:
                ns[k] = dm.main
            elif dm is not None or strict:
                self.waiters.setdefault(p, []).append((ns, k, ()))
        for k, (p, chain) in needs.get("pl", {}).items():
            if k in ns:
                continue
            dm = self.modules.get(p)
            if dm is None and (strict or p in m.res.deps):
                dm = self.load_module(p)
            if dm is not None and dm.executed:
                ns[k] = self._target_class(p, chain)
            elif dm is not None or strict:
                self.waiters.setdefault(p, []).append((ns, k, chain))

    def _fix_waiters(self, m):
        for ns, k, chain in self.waiters.pop(m.path, []):
            c = m.main
            for n in chain:
                c = getattr(c, T.member_py(n))
            ns[k] = c

    def run_static_inits(self):
        while self.init_queue:
            m = self.init_queue.pop(0)
            if m.inited:
                continue
            m.inited = True
            try:
                m.ns["_gd_static_init"]()
            except Exception as e:
                raise convert_exception(e) from e

    # ---- public API
    def path_of(self, name_or_path):
        if "/" in name_or_path or name_or_path.endswith(".gd"):
            if name_or_path.startswith("res://"):
                return self.norm(name_or_path)
            if os.path.isabs(name_or_path) or os.path.exists(name_or_path):
                return self.norm(os.path.abspath(name_or_path))
            return self.norm("res://" + name_or_path)
        p = self.global_paths.get(name_or_path)
        if p is None:
            raise GDError("Unknown script class '%s'." % name_or_path)
        return p

    def load(self, name_or_path):
        m = self.load_module(self.path_of(name_or_path))
        return m.main

    def new(self, name_or_path, *args):
        return self.load(name_or_path).new(*args)

    def call_static(self, name_or_path, func, *args):
        return getattr(self.load(name_or_path), obj.pyname(func))(*args)

    def script_class_for_path(self, path):
        return self.load(path)

    def preload(self, path):
        return self.load_resource(path)

    def load_resource(self, path):
        path = self.norm(path) if path.startswith("res://") else path
        if path.endswith(".gd"):
            return self.load(path)
        return obj.loader.load(path)

    def get_autoload(self, name):
        inst = self.autoload_inst.get(name)
        if inst is None:
            p = self.autoloads_def.get(name)
            if p is None:
                raise GDError("Autoload '%s' is not defined." % name)
            if p.endswith(".gd"):
                inst = self.load(p).new()
            else:
                inst = obj.loader.load(p).instantiate()
            self.autoload_inst[name] = inst
            root = self.tree.root
            if hasattr(inst, "get_parent") and hasattr(root, "add_child") and getattr(inst, "_gd_native", "") != "":
                try:
                    root.add_child(inst)
                except Exception:
                    pass
        return inst

    def step(self, dt=1.0 / 60.0):
        self.tree.step(dt)

    def run(self, seconds, dt=1.0 / 60.0):
        t = 0.0
        n = int(round(seconds / dt))
        for _ in range(n):
            self.tree.step(dt)

    def guard(self, fn, *args, **kw):
        """Call fn and convert any exception to GDScriptError (with the GDScript stack)."""
        try:
            return fn(*args, **kw)
        except GDScriptError:
            raise
        except Exception as e:
            raise convert_exception(e) from e

    # ---- running test scripts
    def run_gd_main(self, path):
        """Run a .gd file as a test: returns the exit code."""
        cls = self.load(path)
        sc = self.engine.cls("SceneTree")
        try:
            if issubclass(cls, sc):
                inst = cls.__new__(cls)
                inst._gd_construct()
                inst._gd_init_members()
                self.engine.tree = inst
                inst._gd_activate(True)
                self.tree = inst
                init = getattr(cls, "_init", None)
                if init is not None:
                    init(inst)
                rc = getattr(inst, "_exit_code", None)
                if rc is None:
                    rc = inst.__dict__.get("_exit_code", 0)
                return int(rc or 0)
            inst = cls.new()
            for name in ("run", "main", "_run", "test"):
                f = getattr(cls, name, None)
                if f is not None and not name.startswith("__"):
                    r = f(inst)
                    if isinstance(r, bool):
                        return 0 if r else 1
                    if isinstance(r, int):
                        return 1 if r != 0 else 0
                    return 0
            return 0
        except Exception as e:
            ce = convert_exception(e)
            sys.stdout.flush()
            sys.stderr.write("SCRIPT ERROR: %s\n" % ce)
            if os.environ.get("GDSIM_TRACE"):
                traceback.print_exc()
            return 2


class _AutoloadView:
    def __init__(self, sim):
        self.sim = sim

    def __getitem__(self, name):
        return self.sim.get_autoload(name)

    def __getattr__(self, name):
        return self.sim.get_autoload(name)


# --------------------------------------------------------------------------------------------------------------------
def transpile_text(path, project_root):
    sim = Sim(project_root)
    info = sim.script_info(sim.path_of(os.path.abspath(path)))
    T.resolve_tables(info, sim)
    res = T.transpile(info, sim)
    return res.source


def typecheck_all(project_root, verbose=False):
    sim = Sim(project_root)
    bad = 0
    n = 0
    t0 = time.time()
    for dp, dn, fn in os.walk(sim.root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if not f.endswith(".gd"):
                continue
            full = os.path.join(dp, f)
            res = "res://" + os.path.relpath(full, sim.root).replace(os.sep, "/")
            n += 1
            try:
                info = sim.script_info(res)
                if info.parse_diags:
                    raise T.TranspileError("syntax: %s" % info.parse_diags[0].msg)
                r = T.transpile(info, sim)
                compile(r.source, "<gd:%s>" % res, "exec")
            except Exception as e:  # noqa: BLE001
                bad += 1
                print("%s: %s: %s" % (res, type(e).__name__, str(e).split("\n")[0]))
    print("typecheck-all: %d script(s), %d failed, %.1fs" % (n, bad, time.time() - t0))
    return 1 if bad else 0


def load_all(project_root):
    """Transpile, exec and run the static init of every script (no instances are created)."""
    sim = Sim(project_root)
    bad = 0
    n = 0
    t0 = time.time()
    for dp, dn, fn in os.walk(sim.root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if not f.endswith(".gd"):
                continue
            res = "res://" + os.path.relpath(os.path.join(dp, f), sim.root).replace(os.sep, "/")
            n += 1
            try:
                sim.load(res)
            except Exception as e:  # noqa: BLE001
                bad += 1
                ce = convert_exception(e)
                print("%s: %s" % (res, str(ce).split("\n")[0]))
    print("load-all: %d script(s), %d failed, %.1fs" % (n, bad, time.time() - t0))
    return 1 if bad else 0


def run_py_test(path, sim):
    ns = {"__name__": "__main__", "__file__": path, "sim": sim, "Sim": Sim, "gdsim": sys.modules[__name__]}
    with open(path, encoding="utf-8") as fh:
        code = compile(fh.read(), path, "exec")
    saved = sys.argv
    sys.argv = [path] + list(_config.cmdline_user_args)   # a py test sees its own argv, like a script run by itself
    try:
        exec(code, ns)
    except SystemExit as e:
        return int(e.code or 0)
    finally:
        sys.argv = saved
    return 0


def run_all(project_root, quiet=False):
    d = os.path.join(HERE, "tests", "sim")
    files = sorted(f for f in os.listdir(d) if f.endswith((".py", ".gd")) and not f.startswith(("_", "bench_", "perf_")) and not f.endswith(("_perf.py", "_bench.py"))) if os.path.isdir(d) else []
    failed = []
    for f in files:
        full = os.path.join(d, f)
        t0 = time.time()
        import subprocess
        p = subprocess.run([sys.executable, os.path.abspath(__file__), full, "--project", project_root, "-q"],
                           capture_output=True, text=True)
        ok = p.returncode == 0
        print("%-40s %s  (%.1fs)" % (f, "ok" if ok else "FAILED", time.time() - t0))
        if not ok:
            failed.append(f)
            print(p.stdout[-2000:])
            print(p.stderr[-2000:])
    print("gdsim --all: %d test file(s), %d failed" % (len(files), len(failed)))
    return 1 if failed else 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Run GDScript outside the engine (never starts Godot).")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--project", default=os.path.join(REPO, "next", "game"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--transpile", action="store_true")
    ap.add_argument("--typecheck-all", action="store_true")
    ap.add_argument("--load-all", action="store_true", help="exec every script and run its static init")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("-q", "--quiet", action="store_true")
    argv = list(sys.argv[1:] if argv is None else argv)
    user_args = []
    if "--" in argv:
        i = argv.index("--")
        argv, user_args = argv[:i], argv[i + 1:]
    args = ap.parse_args(argv)
    _config.cmdline_user_args = user_args
    proj = args.project
    if args.typecheck_all:
        return typecheck_all(proj)
    if args.load_all:
        return load_all(proj)
    if args.all:
        return run_all(proj, args.quiet)
    if not args.paths:
        ap.print_help()
        return 2
    if args.transpile:
        for p in args.paths:
            print(transpile_text(p, proj))
        return 0
    rc = 0
    for p in args.paths:
        sim = Sim(proj, seed=args.seed)
        if p.endswith(".py"):
            rc = max(rc, run_py_test(p, sim))
        else:
            rc = max(rc, sim.run_gd_main(os.path.abspath(p)))
    return rc


if __name__ == "__main__":
    sys.exit(main())

"""Runs PURE GDScript (no scene access) outside the engine with the project's own transpiler and runtime (tools/check/gdtranspile.py, gdrt).
Never starts Godot. Used by flora_view.py to run the mesh generators of next/game/scripts/world/world_flora_gen.gd and kit_flora.gd statics.

    from gdrun import GDRun
    r = GDRun()                                   # project root found above this file
    G = r.load("res://scripts/world/world_flora_gen.gd")   # returns the main class
    d = G.tree("pine", 0, 0)                      # a Dictionary of PackedArrays, as in the engine

Only the helper names that the generators need exist (see HELPERS); an unknown one raises NameError with its name.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "check"))
import gdtranspile as T  # noqa: E402
import gdrt  # noqa: E402
from gdrt import core as _core, string as _string  # noqa: E402


class _Env(T.Env):
    def __init__(self, run):
        self.run = run

    def script_info(self, path):
        return self.run.info(path)

    def resolve_path(self, path, from_info):
        return self.run.fs(path)

    def fold_gen(self, script_info):
        if not hasattr(self, "_folds"):
            self._folds = {}
        k = id(script_info)
        if k not in self._folds:
            self._folds[k] = T.Generator(script_info, self)
        return self._folds[k]

    def global_class(self, name):
        path = self.run.classes.get(name)
        return self.run.info(path) if path else None


class GDRun:
    def __init__(self, game_dir=None):
        self.game = game_dir or os.path.join(ROOT, "next", "game")
        self.infos = {}
        self.loaded = {}
        self.loaded_ns = {}
        self.classes = {}
        self.ns = {}
        self._scan()
        self._ns()

    def fs(self, res):
        return os.path.join(self.game, res[6:]) if res.startswith("res://") else res

    def _scan(self):
        for d, _, fs in os.walk(os.path.join(self.game, "scripts")):
            for f in fs:
                if f.endswith(".gd"):
                    p = os.path.join(d, f)
                    try:
                        for line in open(p).read().split("\n")[:6]:
                            if line.startswith("class_name "):
                                self.classes[line.split()[1]] = p
                    except OSError:
                        pass

    def info(self, path):
        p = self.fs(path)
        if p not in self.infos:
            self.infos[p] = T.ScriptInfo(p, open(p).read())
        return self.infos[p]

    def _ns(self):
        ns = self.ns
        G = gdrt.G
        for n in ("Vector2", "Vector3", "Vector2i", "Vector3i", "Color", "Basis", "Transform3D", "Quaternion", "Dictionary", "Array", "AABB",
                  "PackedVector2Array", "PackedVector3Array", "PackedInt32Array", "PackedFloat32Array", "PackedColorArray", "PackedStringArray",
                  "PackedByteArray", "Rect2", "Transform2D"):
            ns[n] = getattr(gdrt, n)
        ns["_e_RefCounted"] = gdrt.RefCounted
        ns["_e_RandomNumberGenerator"] = gdrt.RandomNumberGenerator
        ns["_e_Resource"] = gdrt.Resource
        ns["_e_Object"] = gdrt.GDObject
        ns["_r_range"] = lambda *a: range(*[int(x) for x in a])
        ns["_r_scall"] = _string.scall
        ns["_r_imod"] = _core.imod
        ns["_r_idiv"] = _core.idiv
        ns["_r_fdiv"] = _core.fdiv
        ns["_r_div"] = _core.div
        ns["_r_mod"] = _core.mod
        ns["_r_mul"] = _core.mul
        ns["_r_add"] = _core.add
        ns["_r_sub"] = _core.sub
        ns["_r_float"] = float
        ns["_r_to_int"] = _core.to_int
        ns["_r_to_float"] = _core.to_float
        ns["_r_to_str"] = _core.to_str
        ns["_r_cf"] = lambda x: float(x)
        ns["_r_ci"] = lambda x: int(x)
        ns["_r_meq"] = lambda a, b: a == b
        ns["_r_eq"] = lambda a, b: a == b
        ns["_r_newn"] = lambda cls: cls.new() if hasattr(cls, "new") else cls()
        ns["_r_UNSET"] = object()
        ns["_r_fmt"] = _string.format_op
        ns["_r_spec_native"] = lambda n: ("native", n)
        ns["_r_spec_script"] = lambda f, n=None: ("script", n)
        ns["_r_spec_builtin"] = lambda n: ("builtin", n)
        ns["_r_tarr"] = lambda spec, items: gdrt.Array(items)
        ns["_r_ta"] = lambda v, spec: v
        ns["_r_tdict"] = lambda k, v, items: gdrt.Dictionary(items)
        ns["_r_int"] = lambda x: int(x)
        ns["_r_bool"] = bool
        ns["_r_str"] = str
        ns["_r_abs"] = abs
        ns["_r_shr"] = lambda a, b: a >> b
        ns["_r_shl"] = lambda a, b: a << b
        ns["_r_bxor"] = lambda a, b: a ^ b
        ns["_r_band"] = lambda a, b: a & b
        ns["_r_bor"] = lambda a, b: a | b
        ns["_r_is"] = gdrt.is_
        ns["_r_ro"] = lambda x: x
        ns["_r_cast"] = lambda x, t=None: x
        ns["_r_len"] = lambda x: len(x) if hasattr(x, "__len__") else x.size()
        for k in dir(G):
            if not k.startswith("_"):
                ns["_u_" + k] = getattr(G, k)
        ns["_u_round"] = G.round
        ns["_NAMESPACE"] = ns

    def lazy(self, name):
        run = self

        class Lazy:
            def __getattr__(self, attr):
                cls = run.load_class(name)
                return getattr(cls, attr)

            def __call__(self, *a, **k):
                return run.load_class(name)(*a, **k)

        return Lazy()

    def load_class(self, name):
        return self.load(self.classes[name])

    def load(self, path):
        """Transpiles and runs one script in its own namespace (every script has its own _C0 alias); returns its main class."""
        info = self.info(path)
        key = info.class_name or path
        if key in self.loaded:
            return self.loaded[key]
        res = T.transpile(info, _Env(self))
        ns = dict(self.ns)
        for e in res.needs.get("engine", ()):
            if ("_e_" + e) not in ns:
                try:
                    ns["_e_" + e] = getattr(gdrt, e)
                except AttributeError:
                    ns["_e_" + e] = type(e, (gdrt.RefCounted,), {})
        for g in res.needs.get("globals", ()):
            ns["_g_" + g] = self.lazy(g)
            ns[g] = ns["_g_" + g]
        code = compile(res.source, self.fs(path), "exec")
        exec(code, ns)
        if "_gd_static_init" in ns:
            ns["_gd_static_init"]()
        cls = ns[info.class_name]
        self.loaded[key] = cls
        self.loaded_ns[key] = ns
        return cls

"""gdrt: GDScript runtime for gdsim (values, strings, containers, math, random, globals).

Names are re-exported lazily from the submodules, so importing `gdrt` never fails while a submodule is missing:
    import gdrt; gdrt.Vector2(1, 2); gdrt.Array(); gdrt.GDError; gdrt.randi(); gdrt.PI
Search order: core, string, rand, vec, xform, color, containers, misc, obj, then the GDScript global functions and
constants of gdrt.globals (`gdrt.G` is that module). Read gdrt/CONVENTIONS.md for the value mapping.
"""
import importlib

from .errors import GDError, GDAssertError, GDParseError  # noqa: F401
from . import config  # noqa: F401

_ORDER = ("core", "string", "rand", "vec", "xform", "color", "containers", "misc", "obj")
_SUBMODULES = set(_ORDER) | {"globals", "errors", "config", "gen_consts", "_generated_consts"}
_cache = {}


def _load(modname):
    try:
        return importlib.import_module("gdrt." + modname)
    except ModuleNotFoundError as e:
        if e.name == "gdrt." + modname:
            return None
        raise


def __getattr__(name):
    if name in _cache:
        return _cache[name]
    if name == "G":
        m = _load("globals")
        _cache[name] = m
        return m
    if name in _SUBMODULES:
        m = _load(name)
        if m is not None:
            return m
    if not name.startswith("_"):
        for modname in _ORDER:
            m = _load(modname)
            if m is not None and hasattr(m, name) and name not in getattr(m, "_private", ()):
                v = getattr(m, name)
                _cache[name] = v
                return v
        g = _load("globals")
        if g is not None:
            try:
                v = getattr(g, name)
            except AttributeError:
                v = None
            else:
                _cache[name] = v
                return v
    raise AttributeError("module 'gdrt' has no attribute %r" % name)

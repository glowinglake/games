"""Finds .gd files, translates them in dependency order (cached), and builds fresh execution environments."""
import hashlib
import marshal
import os
import pickle
import re
import sys
import traceback

from . import engine, rt, translate
from .translate import ClassInfo, StubInfo, TranslateError

CACHE_DIR = "/tmp/ui_preview/cache"
PKG_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(PKG_DIR, "..", "..", "..")) + os.sep
# Written by other agents and replaced by Python stand-ins unless --real is given.
PREFER_STANDIN = {"Controls", "AudioBus"}


def _pkg_hash():
    h = hashlib.sha1()
    for fn in ("translate.py", "engine.py", "rt.py", "values.py"):
        with open(os.path.join(PKG_DIR, fn), "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def camel(stem):
    return "".join(p.capitalize() for p in re.split(r"[_\W]+", stem) if p)


_HDR = {}


def _hdr_cache():
    if not _HDR:
        try:
            with open(os.path.join(CACHE_DIR, "headers.pickle"), "rb") as f:
                _HDR.update(pickle.load(f))
        except Exception:
            _HDR["__loaded__"] = True
    return _HDR


def _hdr_save():
    try:
        with open(os.path.join(CACHE_DIR, "headers.pickle"), "wb") as f:
            pickle.dump(_HDR, f)
    except Exception:
        pass


class Entry:
    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as f:
            self.src = f.read()
        self.stem = os.path.splitext(os.path.basename(path))[0]
        key = hashlib.sha1(self.src.encode()).hexdigest()
        h = _hdr_cache()
        if path in h and h[path][0] == key:
            self.class_name, self.base = h[path][1], h[path][2]
        else:
            self.class_name, self.base = translate.header_of(self.src)
            h[path] = (key, self.class_name, self.base)
            h["__dirty__"] = True
        self.name = self.class_name or camel(self.stem)
        self.base = self.base or "RefCounted"
        self.tr = None
        self.error = None


class Env:
    """One execution environment: a namespace with every class executed once (fresh statics)."""

    def __init__(self, ns, failed):
        self.ns = ns
        self.failed = failed

    def cls(self, name):
        return self.ns[name]


class Loader:
    def __init__(self, dirs, real=(), verbose=False):
        self.dirs = list(dirs)
        self.real = set(real)
        self.verbose = verbose
        self.entries = []
        self.by_name = {}
        self.infos = {}
        self._stubs = {}
        self.skipped = []          # (path, error)
        self.standin_used = []     # names replaced by Python stand-ins
        self.pkg = _pkg_hash()
        self.discover()
        self.translate_all()

    # ---------------------------------------------------------------- discovery
    def discover(self):
        files = []
        for d in self.dirs:
            for root, _, names in os.walk(d):
                for n in names:
                    if n.endswith(".gd"):
                        files.append(os.path.join(root, n))
        files.sort()
        os.makedirs(CACHE_DIR, exist_ok=True)
        for p in files:
            try:
                e = Entry(p)
            except Exception as ex:  # unreadable
                self.skipped.append((p, "cannot read: %s" % ex))
                continue
            self.entries.append(e)
        # duplicates of a class_name: files directly in a scripts/ root lose against files in sub folders
        groups = {}
        for e in self.entries:
            groups.setdefault(e.name, []).append(e)
        keep = []
        for name, es in groups.items():
            if len(es) > 1:
                es.sort(key=lambda e: (-e.path.count(os.sep), e.path))
                for loser in es[1:]:
                    self.skipped.append((loser.path, "duplicate class %s (kept %s)" % (name, os.path.relpath(es[0].path))))
            keep.append(es[0])
        if _HDR.pop("__dirty__", False):
            _hdr_save()
        self.entries = sorted(keep, key=lambda e: e.path)
        self.by_name = {e.name: e for e in self.entries}

    # ---------------------------------------------------------------- class info lookup
    def find_class(self, name):
        i = self.infos.get(name)
        if i is not None:
            return i
        s = self._stubs.get(name)
        if s is None:
            cls = engine.NS_STUBS.get(name) or engine.STANDINS.get(name)
            if cls is None:
                return None
            s = self._stubs[name] = StubInfo(cls)
        return s

    # ---------------------------------------------------------------- translation
    def order(self):
        done, out, state = set(), [], {}

        def visit(e):
            st = state.get(e.name)
            if st == 2:
                return
            if st == 1:
                e.error = "cyclic extends"
                return
            state[e.name] = 1
            b = self.by_name.get(e.base)
            if b is not None and b is not e:
                visit(b)
            state[e.name] = 2
            out.append(e)

        for e in self.entries:
            visit(e)
        return out

    def translate_all(self):
        os.makedirs(CACHE_DIR, exist_ok=True)
        self.sorted = self.order()
        for e in self.sorted:
            if e.error:
                self.skipped.append((e.path, e.error))
                continue
            base = self.find_class(e.base)
            if base is None:
                e.error = "unknown base class '%s'" % e.base if e.base not in self.by_name else "base class '%s' failed to translate" % e.base
                self.skipped.append((e.path, e.error))
                continue
            key = hashlib.sha1((self.pkg + e.src + e.name + e.base + base.signature()).encode()).hexdigest()
            cp = os.path.join(CACHE_DIR, key + ".bin")
            tr = None
            ep = os.path.join(CACHE_DIR, key + ".err")
            if os.path.exists(ep):
                try:
                    with open(ep) as f:
                        e.error = f.read()
                    self.skipped.append((e.path, e.error))
                    continue
                except Exception:
                    pass
            if os.path.exists(cp):
                try:
                    with open(cp, "rb") as f:
                        info, code = pickle.load(f)
                    tr = translate.Translated(e.path, info.name, info.base, info, marshal.loads(code))
                except Exception:
                    tr = None
            if tr is None:
                try:
                    tr = translate.translate(e.path, e.src, self.find_class, e.name)
                except TranslateError as ex:
                    e.error = "%d: %s" % (ex.line, ex.msg) + (("  | " + ex.text.strip()) if ex.text else "")
                    self.skipped.append((e.path, e.error))
                    try:
                        with open(ep, "w") as f:
                            f.write(e.error)
                    except Exception:
                        pass
                    continue
                except RecursionError:
                    e.error = "translator recursion error"
                    self.skipped.append((e.path, e.error))
                    continue
                try:
                    with open(cp, "wb") as f:
                        pickle.dump((tr.info, marshal.dumps(tr.code)), f)
                except Exception:
                    pass
            e.tr = tr
            self.infos[tr.class_name] = tr.info

    # ---------------------------------------------------------------- environments
    def build_env(self, extra_names=()):
        """Fresh namespace with all translated classes executed. Classes that fail at class-creation time are reported."""
        engine.reset_state()
        ns = engine.make_namespace()
        rt.State.hooks["load"] = lambda p: self._load(ns, p)
        failed = []
        pending = [e for e in self.sorted if e.tr is not None]
        for e in list(pending):
            if e.name in PREFER_STANDIN and e.name not in self.real:
                pending.remove(e)
                if e.name not in self.standin_used:
                    self.standin_used.append(e.name)
        progress = True
        errors = {}
        while pending and progress:
            progress = False
            for e in list(pending):
                try:
                    exec(e.tr.code, ns)
                    pending.remove(e)
                    progress = True
                except NameError as ex:
                    errors[e.path] = ex
                except Exception as ex:
                    pending.remove(e)
                    failed.append((e.path, format_exc(ex)))
                    progress = True
        for e in pending:
            failed.append((e.path, format_exc(errors[e.path])))
        for name, cls in engine.STANDINS.items():
            if name not in ns:
                ns[name] = cls
                if name not in self.standin_used and name not in PREFER_STANDIN:
                    self.standin_used.append(name)
        return Env(ns, failed)

    def _load(self, ns, path):
        if path.endswith(".gd"):
            base = os.path.basename(path)[:-3]
            for e in self.entries:
                if e.stem == base and e.name in ns:
                    return ns[e.name]
        if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            from . import engine as _eng
            return _eng.ResourceLoader.load(path)
        return None


def format_exc(ex):
    """Traceback limited to .gd frames (with the GDScript source line) and the error text."""
    lines = []
    tb = ex.__traceback__
    for fs in traceback.extract_tb(tb):
        if fs.filename.endswith(".gd"):
            rel = os.path.relpath(fs.filename, PROJECT) if fs.filename.startswith(PROJECT) else fs.filename
            lines.append("  at %s:%d in %s()  | %s" % (rel, fs.lineno, fs.name, (fs.line or "").strip()))
    last = traceback.extract_tb(tb)[-1] if tb else None
    msg = "%s: %s" % (type(ex).__name__, ex)
    if last is not None and not last.filename.endswith(".gd"):
        msg += "   [in %s:%d %s]" % (os.path.basename(last.filename), last.lineno, last.name)
    if isinstance(ex, AttributeError) and "'dict'" in str(ex):
        msg += "   (Dictionary.key access is not supported: write d[\"key\"])"
    lines.append(msg)
    return "\n".join(lines)

#!/usr/bin/env python3
"""Run GDScript test scripts without the engine.  python3 tools/ui/run_tests.py [file.gd|dir ...] [-v] [-k substring]

A test script is `extends RefCounted` with functions named test_* (test_bug_* = known bug in the game code: expected to fail). They call the global check(cond, message) (all checks
run, failures are collected) or assert(). before_each() / after_each() run around every test. Every test gets a fresh
environment (all classes re-executed, fresh static variables) and an empty user:// folder."""
import argparse
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from gdlite import engine, rt  # noqa: E402
from gdlite.loader import Loader, format_exc  # noqa: E402

SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "next", "game", "scripts"))


class Results:
    def __init__(self):
        self.fails = []

    def check(self, cond, msg=""):
        if not cond:
            f = sys._getframe(1)
            loc = "?"
            while f is not None:
                if f.f_code.co_filename.endswith(".gd"):
                    loc = "%s:%d" % (os.path.relpath(f.f_code.co_filename), f.f_lineno)
                    break
                f = f.f_back
            self.fails.append("%s  %s" % (loc, rt.g_str(msg)))
        return bool(cond)

    def check_eq(self, a, b, msg=""):
        return self.check(a == b, "%s (got %s, expected %s)" % (rt.g_str(msg), rt.g_str(a), rt.g_str(b)))


def collect(paths):
    files = []
    for p in paths:
        p = os.path.abspath(p)
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in sorted(names):
                    if n.startswith("test_") and n.endswith(".gd"):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
        else:
            print("not found: %s" % p)
            sys.exit(2)
    return sorted(set(files))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=[os.path.join(HERE, "tests")])
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("-k", default="", help="only tests whose name contains this text")
    args = ap.parse_args()
    files = collect(args.paths)
    t0 = time.time()
    loader = Loader([SCRIPTS, os.path.join(HERE, "tests")])
    os.environ["CHANGBAN_TEST"] = "1"
    n_pass = n_fail = n_known = 0
    failures = []
    for path in files:
        ent = next((e for e in loader.entries if os.path.normpath(e.path) == os.path.normpath(path)), None)
        if ent is None or ent.tr is None:
            n_fail += 1
            err = ent.error if ent else "file not loaded"
            print("FAIL %s: cannot translate: %s" % (os.path.relpath(path, HERE), err))
            failures.append(path)
            continue
        # test names in definition order
        probe = loader.build_env()
        cls = probe.ns.get(ent.name)
        if cls is None:
            n_fail += 1
            print("FAIL %s: class did not load: %s" % (ent.name, [e for p, e in probe.failed if p == ent.path]))
            continue
        names = [n for n in cls.__dict__ if n.startswith("test_")]
        for name in names:
            if args.k and args.k not in name:
                continue
            env = loader.build_env()
            res = Results()
            env.ns["check"] = res.check
            env.ns["check_eq"] = res.check_eq
            env.ns["Profile"].path = "user://profile_test.json"
            shutil.rmtree(engine.USER_ROOT, ignore_errors=True)
            os.makedirs(engine.USER_ROOT, exist_ok=True)
            rt.State.warnings.clear()
            inst = env.ns[ent.name].new()
            t1 = time.time()
            try:
                if hasattr(inst, "before_each"):
                    inst.before_each()
                getattr(inst, name)()
                if hasattr(inst, "after_each"):
                    inst.after_each()
            except Exception as ex:
                res.fails.append("raised: " + format_exc(ex).replace("\n", "\n      "))
            label = "%s.%s" % (ent.name, name)
            if name.startswith("test_bug_"):
                # known bug in the game code: the test must fail until the bug is fixed
                if res.fails:
                    n_known += 1
                    print("known bug %s: %s" % (label, res.fails[0]))
                else:
                    n_fail += 1
                    print("FAIL %s: the known bug seems fixed, rename test_bug_* to test_*" % label)
            elif res.fails:
                n_fail += 1
                print("FAIL %s" % label)
                for f in res.fails[:15]:
                    print("      " + f)
                if len(res.fails) > 15:
                    print("      ... %d more failed checks" % (len(res.fails) - 15))
            else:
                n_pass += 1
                if args.verbose:
                    print("ok   %s (%.2fs)" % (label, time.time() - t1))
    print("%d passed, %d failed, %d known bugs in %.1fs (%d test files)" % (n_pass, n_fail, n_known, time.time() - t0, len(files)))
    if rt.State.dummy_consts:
        print("WARNING unknown engine constants (dummy ints): " + ", ".join(sorted(rt.State.dummy_consts)))
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()

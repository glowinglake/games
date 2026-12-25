#!/usr/bin/env python3
"""Runs gdcheck.check_source on every script of tools/check/corpus and compares the result with the EXPECT markers.

  python3 tools/check/tests/run_corpus.py            # full run (needs tools/check/gdcheck.py)
  python3 tools/check/tests/run_corpus.py --lint     # only checks the corpus files themselves (no checker needed)
  python3 tools/check/tests/run_corpus.py -v --only 07   # verbose, only files whose path contains "07"

Layout (see corpus/TAGS.md):
  corpus/broken/*.gd   each has marker comments `# EXPECT: error|warning <tag>` on the line where Godot reports it
  corpus/ok/*.gd       valid scripts; any error is a false positive; markers (warnings only) are optional
  corpus/runtime/*.gd  Godot loads them; the failure comes at run time (`# EXPECT: runtime <tag>`); informational
Tolerance markers: `# ALLOW: error` tolerates extra errors on that line.
Exit code: 0 all good, 1 a broken script was missed / wrong tag / an ok script has an error, 2 checker not available.
"""
import argparse
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK_DIR = os.path.dirname(HERE)
CORPUS = os.path.join(CHECK_DIR, "corpus")
EXPECT_RE = re.compile(r"#\s*EXPECT:\s*(error|warning|runtime)\s+([a-z0-9][a-z0-9-]*)")
ALLOW_RE = re.compile(r"#\s*ALLOW:\s*(error|warning)")
# Files whose expected tag is one of these cascade in Godot too: extra errors after the marked line are tolerated.
LENIENT_TAGS = {"syntax", "indent", "cyclic-inheritance"}


class Marker:
    __slots__ = ("line", "severity", "tag")

    def __init__(self, line, severity, tag):
        self.line, self.severity, self.tag = line, severity, tag


def read_corpus(kind):
    folder = os.path.join(CORPUS, kind)
    out = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != "support")
        for f in sorted(files):
            if f.endswith(".gd"):
                out.append(os.path.join(root, f))
    return out


def parse_markers(text):
    markers, allow = [], set()
    for i, line in enumerate(text.split("\n"), 1):
        for m in EXPECT_RE.finditer(line):
            markers.append(Marker(i, m.group(1), m.group(2)))
        if ALLOW_RE.search(line):
            allow.add(i)
    return markers, allow


def known_tags():
    tags = set()
    path = os.path.join(CORPUS, "TAGS.md")
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^([a-z0-9][a-z0-9-]*) \| (error|warning|runtime) \|", line)
        if m:
            tags.add(m.group(1))
    return tags


def lint(verbose=False):
    """Checks the corpus files themselves. Returns a list of problem strings."""
    problems = []
    tags = known_tags()
    seen_names = set()
    for kind in ("broken", "ok", "runtime"):
        for path in read_corpus(kind):
            rel = os.path.relpath(path, CORPUS)
            text = open(path, encoding="utf-8").read()
            if not text.endswith("\n"):
                problems.append(f"{rel}: no newline at end of file")
            markers, _ = parse_markers(text)
            lines = text.split("\n")
            if kind == "broken" and not markers:
                problems.append(f"{rel}: broken script without EXPECT marker")
            if kind == "runtime" and not all(m.severity == "runtime" for m in markers):
                problems.append(f"{rel}: runtime scripts need `EXPECT: runtime <tag>` markers only")
            if kind == "runtime" and not markers:
                problems.append(f"{rel}: runtime script without marker")
            if kind in ("broken", "ok") and any(m.severity == "runtime" for m in markers):
                problems.append(f"{rel}: `runtime` markers belong in corpus/runtime")
            if kind == "ok" and any(m.severity == "error" for m in markers):
                problems.append(f"{rel}: ok script with an expected error")
            for m in markers:
                if m.tag not in tags:
                    problems.append(f"{rel}:{m.line}: tag `{m.tag}` is not in TAGS.md")
            per_line = collections.Counter(m.line for m in markers)
            for ln, n in per_line.items():
                if n > 1:
                    problems.append(f"{rel}:{ln}: {n} markers on one line")
            # Style: tab indentation, except where the file demonstrates an indentation error / spaces.
            deliberately_spaced = any(m.tag == "indent" for m in markers)
            if not deliberately_spaced:
                for i, ln in enumerate(lines, 1):
                    if re.match(r"^ +\S", ln) and not ln.lstrip().startswith("#"):
                        problems.append(f"{rel}:{i}: space indentation in a tab file")
                        break
            if re.search(r"[ \t]+$", text, re.M):
                problems.append(f"{rel}: trailing whitespace")
            base = os.path.basename(path)
            if base in seen_names:
                problems.append(f"{rel}: duplicate file name")
            seen_names.add(base)
    return problems


def load_checker():
    sys.path.insert(0, CHECK_DIR)
    try:
        import gdcheck  # noqa: F401
    except ImportError as e:  # not written yet, or broken
        return None, str(e)
    if not hasattr(gdcheck, "check_source"):
        return None, "gdcheck.py has no check_source(text, filename, project_root=None)"
    return gdcheck, ""


def diag_fields(d):
    return (int(getattr(d, "line", 0)), str(getattr(d, "severity", "")), str(getattr(d, "code", "")), str(getattr(d, "msg", "")))


def run_file(gdcheck, path):
    text = open(path, encoding="utf-8").read()
    markers, allow = parse_markers(text)
    try:
        diags = [diag_fields(d) for d in gdcheck.check_source(text, path, project_root=None)]
        crashed = None
    except Exception as e:  # a crash of the checker is a finding too
        diags, crashed = [], f"{type(e).__name__}: {e}"
    return text, markers, allow, diags, crashed


def judge_broken(path, markers, allow, diags):
    """Returns (hits, misses, wrong_tags, extras_error, extras_other)."""
    hits, misses, wrong = [], [], []
    used = set()
    for m in markers:
        exact = [i for i, d in enumerate(diags) if d[0] == m.line and d[1] == m.severity and d[2] == m.tag]
        if exact:
            hits.append(m)
            used.update(exact)
            continue
        same = [i for i, d in enumerate(diags) if d[0] == m.line and d[1] == m.severity]
        if same:
            wrong.append((m, [diags[i][2] for i in same]))
            used.update(same)
        else:
            misses.append(m)
    marked_lines = {m.line for m in markers}
    first_line = min(marked_lines) if marked_lines else 0
    lenient = any(m.tag in LENIENT_TAGS for m in markers)
    extras_error, extras_other = [], []
    for i, d in enumerate(diags):
        if i in used:
            continue
        line, sev = d[0], d[1]
        tolerated = line in allow or line in marked_lines or (lenient and line >= first_line)
        if sev == "error" and not tolerated:
            extras_error.append(d)
        else:
            extras_other.append(d)
    return hits, misses, wrong, extras_error, extras_other


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lint", action="store_true", help="only check the corpus files (markers, tags, style)")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--only", default="", help="only files whose relative path contains this text")
    args = ap.parse_args()

    problems = lint()
    for p in problems:
        print("LINT:", p)
    if args.lint:
        n = sum(len(read_corpus(k)) for k in ("broken", "ok", "runtime"))
        print(f"lint: {n} corpus files, {len(problems)} problem(s)")
        return 1 if problems else 0

    gdcheck, why = load_checker()
    if gdcheck is None:
        print("gdcheck is not available yet:", why)
        print("Write tools/check/gdcheck.py with check_source(text, filename, project_root=None) -> list of Diag(line, col, severity, code, msg).")
        return 2

    per_tag = collections.defaultdict(lambda: collections.Counter())
    failures = 0
    infos = []
    for kind in ("broken", "ok", "runtime"):
        files = [p for p in read_corpus(kind) if args.only in os.path.relpath(p, CORPUS)]
        for path in files:
            rel = os.path.relpath(path, CORPUS)
            text, markers, allow, diags, crashed = run_file(gdcheck, path)
            if crashed:
                print(f"CRASH   {rel}: {crashed}")
                failures += 1
                continue
            if kind == "broken":
                hits, misses, wrong, extras_error, extras_other = judge_broken(path, markers, allow, diags)
                for m in hits:
                    per_tag[m.tag]["found"] += 1
                    if args.verbose:
                        print(f"found   {rel}:{m.line} {m.severity} {m.tag}")
                for m in misses:
                    per_tag[m.tag]["missed"] += 1
                    failures += 1
                    got = [f"{d[1]}:{d[0]}:{d[2]}" for d in diags] or ["nothing"]
                    print(f"MISSED  {rel}:{m.line} expected {m.severity} {m.tag}; checker reported {', '.join(got)}")
                for m, tags in wrong:
                    per_tag[m.tag]["wrong-tag"] += 1
                    failures += 1
                    print(f"WRONG   {rel}:{m.line} expected {m.severity} {m.tag}; got tag(s) {', '.join(tags)}")
                for d in extras_error:
                    failures += 1
                    print(f"EXTRA   {rel}:{d[0]} unexpected error {d[2]}: {d[3]}")
                for d in extras_other:
                    infos.append(f"extra   {rel}:{d[0]} {d[1]} {d[2]}: {d[3]}")
            elif kind == "ok":
                for d in diags:
                    line, sev, code, msg = d
                    if sev == "error":
                        failures += 1
                        per_tag["(false positive)"]["error"] += 1
                        print(f"FALSEPOS {rel}:{line} {code}: {msg}")
                    else:
                        expected = any(m.line == line and m.severity == "warning" and m.tag == code for m in markers)
                        if not expected:
                            infos.append(f"warning {rel}:{line} {code}: {msg}")
                for m in markers:
                    if m.severity == "warning" and not any(d[0] == m.line and d[1] == "warning" and d[2] == m.tag for d in diags):
                        failures += 1
                        per_tag[m.tag]["missed"] += 1
                        print(f"MISSED  {rel}:{m.line} expected warning {m.tag}")
            else:  # runtime: informational
                for m in markers:
                    got = [d for d in diags if d[0] == m.line]
                    state = ", ".join(f"{d[1]} {d[2]}" for d in got) if got else "not flagged (matches Godot's analyzer)"
                    per_tag["(runtime) " + m.tag]["flagged" if got else "not flagged"] += 1
                    if args.verbose or got:
                        infos.append(f"runtime {rel}:{m.line} {m.tag}: {state}")
    print()
    if infos and args.verbose:
        for i in infos:
            print(i)
    else:
        print(f"{len(infos)} informational line(s) (extra warnings, runtime-case results); use -v to list them")
    print()
    print(f"{'tag':38} {'found':>6} {'missed':>7} {'wrong':>6} {'other':>6}")
    for tag in sorted(per_tag):
        c = per_tag[tag]
        other = sum(v for k, v in c.items() if k not in ("found", "missed", "wrong-tag"))
        print(f"{tag:38} {c['found']:6} {c['missed']:7} {c['wrong-tag']:6} {other:6}")
    print(f"\nfailures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

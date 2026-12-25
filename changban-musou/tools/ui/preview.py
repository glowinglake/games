#!/usr/bin/env python3
"""Render GDScript UI screens to PNG without the engine.  python3 tools/ui/preview.py <scenario.json> [options]"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from gdlite import canvas, engine, rt  # noqa: E402
from gdlite.loader import Loader, format_exc  # noqa: E402
from gdlite.values import Vector2, Vector2i  # noqa: E402

SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "next", "game", "scripts"))
RES = os.path.normpath(os.path.join(HERE, "..", "..", "next", "game")) + os.sep


def resolve_script(spec, scenario_dir):
    if spec.startswith("res://"):
        return os.path.normpath(os.path.join(RES, spec[6:]))
    for base in (scenario_dir, HERE, os.getcwd()):
        p = os.path.normpath(os.path.join(base, spec))
        if os.path.exists(p):
            return p
    return os.path.normpath(os.path.join(HERE, spec))


def text_boxes_outside(calls, w, h):
    out = []
    for c in calls:
        if c[0] != "text" or not c[5].strip():
            continue
        _, xf, chain, x, y, text, size = c[:7]
        if chain is None or chain.primary is None:
            continue
        tw, asc, desc = chain.width(text, size), chain.ascent(size), chain.descent(size)
        a, b, cc, d, e, f = xf
        xs, ys = [], []
        for px, py in ((x, y - asc), (x + tw, y - asc), (x + tw, y + desc), (x, y + desc)):
            xs.append(a * px + cc * py + e)
            ys.append(b * px + d * py + f)
        if min(xs) < -1 or min(ys) < -1 or max(xs) > w + 1 or max(ys) > h + 1:
            out.append("%r (%d..%d, %d..%d)" % (text[:40], min(xs), max(xs), min(ys), max(ys)))
    return out


def run_calls(screen, calls):
    for meth, margs in calls:
        if meth == "move_focus" and len(margs) == 2 and all(isinstance(v, (int, float)) for v in margs):
            margs = [margs]  # ["move_focus", [1, 0]] means one Vector2i argument
        conv = []
        for a in margs:
            if isinstance(a, list) and len(a) == 2 and all(isinstance(v, (int, float)) for v in a):
                a = Vector2i(a[0], a[1]) if meth == "move_focus" else Vector2(a[0], a[1])
            conv.append(a)
        rt.g_call(screen, meth, *conv)
        screen._g_tick(0.0)


def run_shot(loader, shot, args, scenario_dir):
    name = shot["name"]
    ww, wh = (int(v) for v in (args.size or shot.get("size", [1920, 1080])))
    # project stretch: canvas_items + expand, base 1920x1080. A smaller window is the same layout scaled; a wider or taller
    # window gets a bigger virtual size.
    stretch = min(ww / 1920.0, wh / 1080.0)
    w, h = ww / stretch, wh / stretch
    env = loader.build_env()
    ns = env.ns
    for path, err in env.failed:
        pass
    path = resolve_script(shot["script"], scenario_dir)
    ent = next((e for e in loader.entries if os.path.normpath(e.path) == path), None)
    if ent is None:
        raise RuntimeError("script not found: %s" % shot["script"])
    if ent.tr is None:
        raise RuntimeError("script failed to translate: %s" % ent.error)
    if ent.name not in ns:
        bad = [e for p, e in env.failed if os.path.normpath(p) == path]
        raise RuntimeError("class %s failed to load:\n%s" % (ent.name, bad[0] if bad else "?"))
    style, nav, profile = ns["UiStyle"], ns["UiNav"], ns["Profile"]
    style.log_fit = True
    style.fit_log = []
    profile.path = "user://preview_profile.json"
    for suf in ("", ".bak", ".tmp", ".corrupt"):
        p = engine.to_host(profile.path + suf)
        if os.path.exists(p):
            os.remove(p)
    profile.reset_memory()
    ov = shot.get("profile")
    if ov:
        d = profile.data()
        for k, v in ov.items():
            if k == "settings":
                d["settings"].update(v)
            elif k == "heroes":
                for hid, rec in v.items():
                    d["heroes"].setdefault(hid, {"level": 1, "xp": 0, "owned": 0, "equipped": 0}).update(rec)
            elif isinstance(v, dict) and isinstance(d.get(k), dict):
                d[k].update(v)
            else:
                d[k] = v
    nav.pad_mode = bool(shot.get("pad_mode", False))
    screen = ns[ent.name].new()
    root = engine.TREE.root
    root._g_size = Vector2(w, h)
    root.add_child(screen)
    screen.size = Vector2(w, h)
    if hasattr(screen, "open"):
        screen.open(shot.get("ctx", {}))
    run_calls(screen, shot.get("pre_calls", []))
    screen._g_tick(0.0)
    if shot.get("focus"):
        screen.set_focus(shot["focus"], True)
    steps = int(round(float(shot.get("t", 0.0)) * 30))
    for _ in range(steps):
        screen._g_tick(1 / 30.0)
    run_calls(screen, shot.get("calls", []))
    t0 = time.time()
    calls = engine.collect_draw(screen)
    img = canvas.render(calls, w, h, stretch * args.scale, args.ss, args.bg)
    out = os.path.join(args.out, name + ".png")
    os.makedirs(args.out, exist_ok=True)
    img.save(out)
    items = list(getattr(screen, "items", []) or [])
    stage_w, stage_h = style.STAGE.x, style.STAGE.y
    outside = []
    for it in items:
        r = it.rect
        if r.position.x < -0.5 or r.position.y < -0.5 or r.end.x > stage_w + 0.5 or r.end.y > stage_h + 0.5:
            outside.append(it.id)
    return {"name": name, "png": out, "calls": len(calls), "items": len(items), "fit": list(style.fit_log),
            "outside": outside, "text_out": text_boxes_outside(calls, w, h), "render_s": time.time() - t0, "size": (img.width, img.height)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scenario")
    ap.add_argument("--out", default="/tmp/ui_preview")
    ap.add_argument("--only", action="append", default=[], help="render only the shot with this name (repeatable)")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--size", default=None, help="override every shot size, for example 1280x720")
    ap.add_argument("--ss", type=int, default=2, help="supersampling factor (default 2)")
    ap.add_argument("--bg", default="#120f0f", help="clear color behind the screen (#rrggbb or 'transparent')")
    ap.add_argument("--real", default="", help="comma list of classes to use from .gd files instead of Python stand-ins (Controls,AudioBus)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if args.size:
        args.size = args.size.lower().split("x")
    if args.bg == "transparent":
        args.bg = (0.0, 0.0, 0.0, 0.0)
    else:
        c = args.bg.lstrip("#")
        args.bg = tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (1.0,)
    scen_path = os.path.abspath(args.scenario)
    with open(scen_path) as f:
        shots = json.load(f)
    if isinstance(shots, dict):
        shots = shots.get("shots", [])
    if args.only:
        shots = [s for s in shots if s["name"] in args.only]
    rt.State.echo = args.verbose
    t0 = time.time()
    loader = Loader([SCRIPTS, os.path.join(HERE, "demo")], real=[x for x in args.real.split(",") if x], verbose=args.verbose)
    print("translated %d scripts in %.1fs, skipped %d%s" % (len(loader.infos), time.time() - t0, len(loader.skipped),
                                                          (": " + ", ".join(os.path.basename(p) for p, _ in loader.skipped)) if loader.skipped else ""))
    for p, e in loader.skipped:
        if args.verbose or "/ui/" in p or "/app/" in p:
            print("  skipped %s: %s" % (os.path.relpath(p, HERE), e))
    failed_any = False
    first_env = True
    for shot in shots:
        t1 = time.time()
        try:
            r = run_shot(loader, shot, args, os.path.dirname(scen_path))
        except Exception as ex:
            failed_any = True
            print("%s: ERROR" % shot.get("name", "?"))
            print("   " + format_exc(ex).replace("\n", "\n   "))
            if args.verbose:
                import traceback
                traceback.print_exc()
            continue
        print("%s  calls=%d items=%d fit=%d outside_items=%s text_outside=%d  (%dx%d, %.1fs)" % (
            r["png"], r["calls"], r["items"], len(r["fit"]), r["outside"] or "none", len(r["text_out"]), r["size"][0], r["size"][1],
            time.time() - t1))
        for l in r["fit"][:12]:
            print("    fit: " + l)
        if len(r["fit"]) > 12:
            print("    fit: ... %d more" % (len(r["fit"]) - 12))
        for l in r["text_out"][:8]:
            print("    text outside window: " + l)
    if loader.standin_used:
        print("Python stand-ins used for: " + ", ".join(loader.standin_used))
    if rt.State.dummy_consts:
        print("WARNING unknown engine constants (dummy ints): " + ", ".join(sorted(rt.State.dummy_consts)))
    uw = sorted(set(rt.State.warnings))
    if uw:
        print("script warnings (%d unique): %s" % (len(uw), "; ".join(w[:90] for w in uw[:6])))
    sys.exit(1 if failed_any else 0)


if __name__ == "__main__":
    main()

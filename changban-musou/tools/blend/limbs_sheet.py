"""Fast variant sheets for the limb slots: builds full appearance blocks (any slots) without the AO bake (8x faster under load), then renders with catalog.py.
  tools/blend/limbs_sheet.sh <variants.json> <out.jpg> [--view front|torso|three_quarter|back] [--cols 6] [--ao]
variants.json: [{"label": "x", "app": {"shoulders": {...}, "arms": {...}}, "body": "Male_Adult_09", "palette": {...}, "hero": "gan_ning" (optional: take its appearance), "stance": "one"}, ...]
Step 1 (inside Blender): meshes to /tmp/limbs_sheet/<tag>/, step 2: catalog.py.
"""
import json, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import build, slots, presets, export          # noqa: E402
A = sys.argv[sys.argv.index("--") + 1:]
vs = json.load(open(A[0])); tag = A[1]; use_ao = "--ao" in A
OUT = A[2]; VIEW = A[A.index("--view") + 1] if "--view" in A else "front"; COLS = A[A.index("--cols") + 1] if "--cols" in A else "6"
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
if not use_ao: export.bake_ao = lambda *a, **k: None
slots.load_all(); outd = f"/tmp/limbs_sheet/{tag}"; os.makedirs(outd, exist_ok=True)
palette = {"main": "#e8e8e4", "accent": "#1c3f7a", "metal": "#c9d2de", "trim": "#c8923a", "fx": "#9fc4ff"}
names = []
for i, v in enumerate(vs):
    name = f"zz_{tag}_{i:02d}"; body = v.get("body", "Male_Adult_09")
    if v.get("hero"):
        hero = json.load(open(f"{ROOT}/next/game/data/heroes/{v['hero']}.json")); hero["id"] = name
        if v.get("app"): hero["appearance"] = dict(hero.get("appearance", {}), **v["app"])
    else:
        hero = {"id": name, "palette": dict(palette, **v.get("palette", {})), "appearance": dict({"body": body}, **v["app"]), "gender": "f" if body.startswith("Female") else "m", "stance": v.get("stance", "one")}
    try:
        build.run(name, hero, outd, defaults=presets.PRESETS[v.get("preset", "zhao_yun")], fast=True)
        names.append((name, v["label"])); print("BUILT", v["label"], flush=True)
    except Exception as e:
        traceback.print_exc(); print("SHEETFAIL", v["label"], e, flush=True)
open(f"{outd}/labels.txt", "w").write("\n".join(f"{n}\t{l}" for n, l in names))

import runpy
items = [f"{l}={outd}/{n}" for n, l in names] + [a[1:] for a in A if a.startswith("@")]
sys.argv = ["blender", "--", OUT, "--view", VIEW, "--cols", COLS, "--size", os.environ.get("SIZE", "460"), "--samples", os.environ.get("SAMPLES", "8")] + items
runpy.run_path(os.path.join(ROOT, "tools", "preview", "catalog.py"), run_name="__main__")

"""female_sheet: builds several appearance blocks in ONE Blender process and renders them side by side (look at every style before release).

  tools/slot.sh blender --background --factory-startup --python tools/blend/female_sheet.py -- OUT.jpg [--view front|three_quarter|torso|back|side] [--size 700] [--full] SPEC [SPEC ...]
  SPEC = name=path.json   (json: {"app": {appearance block}, "height": 0.97, "stance": "one"}  or a bare appearance block)
         name=hero:<id>   (the appearance block of next/game/data/heroes/<id>.json)
Slots that are left out are built bare (face is skipped unless the block has one, so the sheet works while the face team edits).  --full = default slot presets of zhao_yun for missing slots.
"""
import json, os, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from factory import build, slots, presets      # noqa: E402
slots.load_all()
A = sys.argv[sys.argv.index("--") + 1:]
out = A[0]; view = A[A.index("--view") + 1] if "--view" in A else "front"; size = A[A.index("--size") + 1] if "--size" in A else "700"
specs = [a for a in A[1:] if "=" in a]; tmp = "/tmp/female_sheet"; os.makedirs(tmp, exist_ok=True)
BARE = {"face": False, "hair": {"style": "none"}, "headgear": False, "legs": False, "shoulders": False, "arms": False, "cloak": False, "torso": False, "skirt": False}
items = []
for sp in specs:
    n, v = sp.split("=", 1)
    if v.startswith("hero:"):
        h = json.load(open(f"{ROOT}/next/game/data/heroes/{v[5:]}.json")); h.setdefault("palette", {})
    else:
        d = json.load(open(v)); h = {"id": n, "gender": "f", "palette": {}}
        if "app" in d: h.update({k: d[k] for k in d if k != "app"}); h["appearance"] = d["app"]
        else: h["appearance"] = d
    app = h.get("appearance", {})
    if "--full" not in A and not v.startswith("hero:"): app = dict(BARE, **app)
    h["appearance"] = app
    build.run(n, h, tmp, defaults=presets.PRESETS["zhao_yun"] if ("--full" in A or v.startswith("hero:")) else {}, fast=True)
    items.append(f"{n}={tmp}/{n}")
sys.argv = ["blender", "--", out, "--view", view, "--cols", str(min(len(items), 4)), "--size", size] + items
runpy.run_path(os.path.join(ROOT, "tools", "preview", "catalog.py"), run_name="__main__")

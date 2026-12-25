"""Builds every style (or the given variants) of one slot on a standard body and renders a labelled sheet.

  tools/blend/slot_sheet.sh <slot> [--body Male_Adult_09] [--view head|front|three_quarter|back|torso] [--variants file.json] [--out docs/factory/img/slot_<slot>.jpg] [--only a,b,c] [--cols 6] [--tag T]   (--tag T: work folder /tmp/slot_sheet/<slot>T, so parallel runs do not clash; env SLOT_SHEET_ROOT moves the root)

variants.json: [{"label": "tiger helmet", "opts": {"style": "horned", "plume": "#aa0000"}}, ...]  (default: one variant per registered style with default options)
Step 1 (this script, inside Blender) writes meshes to /tmp/slot_sheet/<slot>/, step 2 (slot_sheet.sh) runs tools/preview/catalog.py on them.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import build, slots, presets                     # noqa: E402
A = sys.argv[sys.argv.index("--") + 1:]
slot = A[0]
def opt(n, d=None): return A[A.index(n) + 1] if n in A else d
body = opt("--body", "Male_Adult_09"); only = opt("--only"); variants = opt("--variants"); tag = opt("--tag", "")
os.environ["FACTORY_CLOTH_PROXY"] = "1"      # fix(cloaks): cloth-sim entries are not meshes; with this flag cloak_lib.sheet() also builds a static hanging proxy so the sheet shows them (never set in real builds)
slots.load_all()
if variants: vs = json.load(open(variants))
else: vs = [{"label": k, "opts": {"style": k}} for k in slots.REG[slot] if k != "_default"]
if only: vs = [v for v in vs if v["label"] in only.split(",")]
outd = f"{os.environ.get('SLOT_SHEET_ROOT', '/tmp/slot_sheet')}/{slot}{tag}"; os.makedirs(outd, exist_ok=True)
palette = {"main": "#e8e8e4", "accent": "#1c3f7a", "metal": "#c9d2de", "trim": "#c8923a", "fx": "#9fc4ff"}
names = []
for i, v in enumerate(vs):
    name = f"zz_{slot}{tag}_{i:02d}"
    app = {"body": body, slot: ([v["opts"]] if slot == "extras" and isinstance(v["opts"], dict) else v["opts"])}      # fix(cloaks): extras is a list in build.py
    if slot == "extras": app.setdefault("cloak", "none")                       # fix(cloaks): the default cape hides back items; a variant may bring its own "app": {...} block
    app.update(v.get("app", {}))
    hero = {"id": name, "palette": dict(palette, **v.get("palette", {})), "appearance": app, "gender": "f" if body.startswith("Female") else "m", "stance": v.get("stance", "one")}
    if "height" in v: hero["height"] = v["height"]
    try:
        build.run(name, hero, outd, defaults=presets.PRESETS[v.get("preset", "zhao_yun")], fast=True)
        names.append((name, v["label"]))
    except Exception as e:
        import traceback; traceback.print_exc(); print("SHEETFAIL", v["label"], e)
open(f"{outd}/labels.txt", "w").write("\n".join(f"{n}\t{l}" for n, l in names))

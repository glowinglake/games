"""Builds every Rocketbox avatar as a bare body (hair cards, no armor) into /tmp/bodies_sheet/ and writes labels.txt (name, height, eye height).
   tools/slot.sh blender --background --factory-startup --python tools/blend/bodies_sheet.py -- [name ...]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import build, slots, presets, core
A = sys.argv[sys.argv.index("--") + 1:]
slots.load_all()
names = A or sorted(d for d in os.listdir(core.AV) if os.path.exists(f"{core.AV}/{d}/{d}_facial.fbx"))
os.makedirs("/tmp/bodies_sheet", exist_ok=True); rows = []
for n in names:
    hero = {"id": "zz_body_" + n, "palette": {}, "appearance": {"body": n}}
    try:
        c, h = build.run("zz_body_" + n, hero, "/tmp/bodies_sheet", defaults=presets.PRESETS["bare"], fast=True)
        rows.append((n, c.head_top, c.eye_z, c.female))
    except Exception as e:
        import traceback; traceback.print_exc(); print("BODYFAIL", n, e)
open("/tmp/bodies_sheet/labels.txt", "w").write("\n".join(f"{n}\t{h:.2f}m" + ("" ) for n, h, e, f in rows))

"""Builds the real appearance blocks of the given heroes (scratch ids zz_*, folder /tmp/limbs_check) to prove that the authors' free-form limb words build.
  tools/slot.sh blender --background --factory-startup --python tools/blend/limbs_check.py -- gan_ning meng_huo ...   (then tools/preview/catalog.py on /tmp/limbs_check/zz_<id>)
Heroes whose slots are null in the json (not authored yet) get the Zhao Yun defaults."""
import json, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import build, slots, presets, export          # noqa: E402
export.bake_ao = lambda *a, **k: None          # no AO bake: 8x faster, geometry only
A = sys.argv[sys.argv.index("--") + 1:]
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
slots.load_all(); out = "/tmp/limbs_check"; os.makedirs(out, exist_ok=True)
for hid in A:
    hero = json.load(open(f"{ROOT}/next/game/data/heroes/{hid}.json")); hero["id"] = "zz_" + hid
    try:
        c, head = build.run("zz_" + hid, hero, out, defaults=presets.PRESETS["zhao_yun"], fast=True)
        print("CHECKOK", hid, head["tris"], flush=True)
    except Exception as e:
        traceback.print_exc(); print("CHECKFAIL", hid, e, flush=True)

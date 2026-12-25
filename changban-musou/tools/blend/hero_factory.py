"""Hero factory entry.  Builds a hero from the "appearance" block of data/heroes/<id>.json.

  tools/slot.sh blender --background --factory-startup --python tools/blend/hero_factory.py -- <hero id> [options]

Options:  --data DIR        data root (default next/game/data)       --out DIR   output folder (default next/game/assets/heroes)
          --app-json JSON   use this appearance block instead of the file's       --fast   few AO samples (preview quality)
          --hero-json FILE  use this hero json instead of data/heroes/<id>.json
          --preset NAME     slot defaults for slots the appearance leaves out: zhao_yun | soldier (default: zhao_yun)
"""
import faulthandler
import json
import os
import sys
faulthandler.dump_traceback_later(int(os.environ.get("FACTORY_WATCHDOG", "300")), exit=True)      # a hung build dumps its stack and stops after 5 minutes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import build, slots, presets          # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
hid = A[0]
def opt(name, default=None):
    return A[A.index(name) + 1] if name in A else default
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
data = opt("--data", os.path.join(ROOT, "next", "game", "data")); out = opt("--out", os.path.join(ROOT, "next", "game", "assets", "heroes"))
hf = opt("--hero-json", os.path.join(data, "heroes", hid + ".json"))
hero = json.load(open(hf)) if os.path.exists(hf) else {"id": hid}
if opt("--app-json"): hero["appearance"] = json.loads(opt("--app-json"))
hero.setdefault("palette", {})
slots.load_all()
build.run(hid, hero, out, defaults=presets.PRESETS[opt("--preset", "zhao_yun")], fast="--fast" in A)

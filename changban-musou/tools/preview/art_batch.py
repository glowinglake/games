"""art_batch: build and render several heroes in ONE Blender process (slots are scarce).  (art, 2026-12-23)

  tools/slot.sh blender --background --factory-startup --python tools/preview/art_batch.py -- [--build] [--card] [--turn] [--portrait] [--samples N]
          [--out DIR] [--preset NAME] [--fast] id1 id2 ...
Cards go to DIR/<id>_full.png (default /tmp/art/ui), turntables to DIR/<id>_turn.jpg, portraits to DIR/<id>.png and <id>_icon.png.
--ship writes the cards, portraits and turntables to the game folders (next/game/assets/ui/portraits, shots/heroes) instead.
"""
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
A = sys.argv[sys.argv.index("--") + 1:]
flags = {"--build", "--card", "--turn", "--portrait", "--fast", "--ship"}
opts = {}
ids = []
it = iter(A)
for x in it:
    if x in flags:
        opts[x] = True
    elif x in ("--samples", "--out", "--preset", "--yaw", "--exp", "--look"):
        opts[x] = next(it)
    else:
        ids.append(x)
out = opts.get("--out", "/tmp/art/ui")
ship = "--ship" in opts
for hid in ids:
    try:
        if "--build" in opts:
            sys.argv = ["blender", "--", hid] + (["--fast"] if "--fast" in opts else [])
            runpy.run_path(os.path.join(REPO, "tools", "blend", "hero_factory.py"), run_name="__main__")
        only = [k for k, f in (("card", "--card"), ("turn", "--turn"), ("portrait,icon", "--portrait")) if f in opts]
        if only:
            sys.argv = ["blender", "--", hid, "--only", ",".join(only), "--samples", opts.get("--samples", "48")]
            if not ship:
                sys.argv += ["--out-ui", out, "--turn-out", os.path.join(out, hid + "_turn.jpg")]
            if "--preset" in opts:
                sys.argv += ["--preset", opts["--preset"]]
            if "--yaw" in opts:
                sys.argv += ["--yaw", opts["--yaw"]]
            if "--look" in opts:
                sys.argv += ["--look", opts["--look"]]
            if "--exp" in opts:
                sys.argv += ["--exp", opts["--exp"]]
            runpy.run_path(os.path.join(HERE, "hero_card.py"), run_name="__main__")
        os.makedirs("/tmp/art/done", exist_ok=True)
        open(os.path.join("/tmp/art/done", hid + (".ship" if ship else ".prev")), "w").write("ok")
    except SystemExit:
        pass
    except Exception:
        traceback.print_exc()
        print("art_batch: FAILED", hid)

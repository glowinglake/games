"""Smoke test of the whole Battle scene in the simulator: world build, crowd, officers, director, HUD feed (stub nodes).

    python3 tools/check/gdsim.py tools/check/tests/sim/battle_smoke.py                     # first campaign, 6 simulated seconds
    python3 tools/check/gdsim.py tools/check/tests/sim/battle_smoke.py -- all 10           # every campaign of data/index.json, 10 s each
    python3 tools/check/gdsim.py tools/check/tests/sim/battle_smoke.py -- guandu zhao_yun 30

A run passes when Battle.setup, add_child (which builds the world in coroutine steps) and the stepping raise no GDScript error.
Rendering calls are recorded no-ops, so this proves logic and API use (names, arguments, types, nodes), not looks.
"""
import json
import os
import sys
import time

import gdrt
from gdsim import Sim, REPO

args = sys.argv[1:]
proj = os.environ.get("GDSIM_PROJECT", "next/game")   # a different res:// root (for example a patched copy)
root = os.path.join(REPO, proj)
idx = json.load(open(os.path.join(root, "data/index.json")))
which = args[0] if args else idx["campaigns"][0]
seconds = float(args[-1]) if args and args[-1].replace(".", "").isdigit() else 6.0
heroes = args[1] if len(args) > 2 and not args[1].replace(".", "").isdigit() else None
campaigns = idx["campaigns"] if which == "all" else [which]
if not args:
    seconds = 6.0

bad = 0
for cid in campaigns:
    camp = json.load(open(os.path.join(root, "data/campaigns/%s.json" % cid)))
    hero = heroes or (camp.get("default_heroes") or ["zhao_yun"])[0]
    t0 = time.time()
    sim = Sim(proj)
    Battle = sim.load("Battle")
    b = Battle.new()
    cfg = gdrt.Dictionary({"campaign": cid, "hero": hero, "weapon": 0, "difficulty": "normal", "mode": "campaign"})

    def go():
        b.setup(cfg)
        sim.tree.root.add_child(b)
        guard = 0
        # the world builds in steps over several frames (Battle._ready awaits); run until the battle reports it is ready or 600 frames
        while guard < 600 and not getattr(b, "_ready_done", True):
            sim.step(1 / 60)
            guard += 1
        sim.run(seconds, 1 / 60)

    try:
        sim.guard(go)
        sol = ""
        try:
            sol = " soldiers=%d" % int(b.sim.n) if hasattr(b, "sim") and b.sim is not None and hasattr(b.sim, "n") else ""
        except Exception:
            pass
        print("PASS %-14s hero=%-12s %.1fs sim, %.1fs wall%s" % (cid, hero, seconds, time.time() - t0, sol))
    except Exception as e:
        bad += 1
        print("FAIL %-14s hero=%-12s %s: %s" % (cid, hero, type(e).__name__, e))
        for fr in getattr(e, "gd_stack", [])[:8]:
            print("     at %s:%s (%s)" % fr)
sys.exit(1 if bad else 0)

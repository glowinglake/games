"""The gdsim tests written by the other agents (fast ones): engine_moveset, engine_fighter, world_buildings, world_siege,
ai_sim_smoke. A missing file is skipped; a test that returns a non-zero value or raises fails."""
import os
import sys

from gdsim import Sim, REPO, convert_exception

T = os.path.join(REPO, "tools", "check", "tests")
bad = 0
for name in ("engine_moveset", "engine_fighter", "world_buildings", "world_siege", "ai_sim_smoke"):
    path = os.path.join(T, name + ".gd")
    if not os.path.exists(path):
        print("skip", name)
        continue
    s = Sim(os.path.join(REPO, "next", "game"))
    rc = s.run_gd_main(path)
    print("%s: %s" % (name, "ok" if rc == 0 else "FAILED rc=%s" % rc))
    bad += 1 if rc else 0
sys.exit(1 if bad else 0)

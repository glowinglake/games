"""The 87 checks of game/tests/run_tests.gd (they all passed in the real engine) must pass in gdsim too."""
import io
import os
import sys
import contextlib

from gdrt import config
from gdsim import Sim, REPO

sim = Sim(os.path.join(REPO, "game"))
buf = io.StringIO()
config.out = buf
try:
    rc = sim.run_gd_main(os.path.join(REPO, "game", "tests", "run_tests.gd"))
finally:
    config.out = None
out = buf.getvalue()
print(out)
if "87 checks, 0 failed" not in out:
    print("FAIL: expected '87 checks, 0 failed'")
    sys.exit(1)

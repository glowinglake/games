"""Every script of next/game (and game/) transpiles, compiles, executes its class body and its static init."""
import os
import sys

from gdsim import REPO, load_all

rc = 0
for proj in ("next/game", "game"):
    rc |= load_all(os.path.join(REPO, proj))
sys.exit(rc)

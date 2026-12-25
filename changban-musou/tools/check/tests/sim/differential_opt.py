"""The inlining optimizations of the transpiler must not change behaviour: the CrowdSim state after 400 frames is identical with
and without them (GDSIM_NOOPT=1 disables them)."""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
script = os.path.join(here, "_crowd_digest.py")
a = subprocess.run([sys.executable, script, "400"], capture_output=True, text=True).stdout.strip()
b = subprocess.run([sys.executable, script, "400"], capture_output=True, text=True, env=dict(os.environ, GDSIM_NOOPT="1")).stdout.strip()
print("optimized  :", a)
print("unoptimized:", b)
sys.exit(0 if a and a == b else 1)

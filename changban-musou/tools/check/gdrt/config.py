"""Global switches of the gdrt runtime. Plain module attributes; tests may change them."""
import os

# Folder that `res://` maps to. gdsim sets this to the project's game folder (`next/game`).
res_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "next", "game"))
# Folder that `user://` maps to (a fresh temp folder, created on first use).
user_root = None
# Round every component of a vector, color, matrix to float32 on construction (Godot stores 32 bit). Slower; default off.
float32 = False
# True: a run-time error propagates as an exception (a test fails). False: reserved.
strict = True
# Simulated clock in seconds for Time.get_ticks_*; None = real clock.
sim_time = None

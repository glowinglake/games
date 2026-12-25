"""ai lead: CPU cost of the new CrowdSim against the old one in the same interpreter (ratio is what counts, not the absolute ms).

    python3 tools/check/tests/sim/ai_perf.py [N=300] [T=30]
The old sim (OldCrowdSim, 3 attackers at most) and the new one get the same number of soldiers and the same still player.
The real engine runs the old sim at 0.55 ms for 300 soldiers (measured by the user's game), so new_ms = 0.55 x ratio is an estimate.
"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from gdsim import Sim  # noqa: E402
from gdrt import Vector2, Vector3, Dictionary, Array  # noqa: E402


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    sim = Sim("next/game")
    Old = sim.load("OldCrowdSim")
    NavMap = sim.load("NavMap")
    CrowdSim = sim.load("CrowdSim")
    F = sim.load(os.path.join(HERE, "_stub_fighter.gd"))
    pl = F.new()
    pl.team = 0
    pl.player = True
    pl.officer_id = ""
    pl.position = Vector3(0.0, 0.0, 30.0)
    dt = 1.0 / 60.0
    frames = int(secs * 60)
    old = Old.new(n, 5)
    t0 = time.perf_counter()
    for _ in range(frames):
        old.step(dt, Vector2(0.0, 30.0), True)
    t_old = (time.perf_counter() - t0) / frames * 1000.0
    rows = []
    for diff in ["easy", "normal", "hard", "nightmare"]:
        nav = NavMap.new()
        nav.build(Dictionary({"size": Array([200.0, 160.0])}), Dictionary({
            "bounds": Array([-100.0, -80.0, 100.0, 80.0]),
            "circles": Array([Array([0.0, -30.0, 3.0]), Array([40.0, 20.0, 1.0]), Array([-40.0, 20.0, 1.0])]),
            "segments": Array([Array([-30.0, 0.0, 30.0, 0.0, 1.0])]), "water": Array(), "gates": Dictionary()}))
        enemy = int(n * 0.75)
        camp = Dictionary({"start": Dictionary({"pos": Array([0.0, 30.0])}), "map": Dictionary({"size": Array([200.0, 160.0])}),
                           "soldiers": Dictionary({"enemy": enemy, "ally": n - enemy, "reserve": 20,
                                                   "mix": Dictionary({"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1})}),
                           "bases": Array()})
        cs = CrowdSim.new()
        cs.setup(Dictionary({"campaign": camp, "difficulty": diff, "reserve": 20, "looks": Dictionary({"0": 0, "1": 1})}), nav, 7)
        fighters = Array([pl])
        # first 10 s: soldiers walk in; measure the next part, which is the contact fight
        for _ in range(600):
            cs.step(dt, fighters)
        u0, th0 = cs.updates, cs.thinks
        t0 = time.perf_counter()
        worst = 0.0
        for _ in range(frames):
            a = time.perf_counter()
            cs.step(dt, fighters)
            worst = max(worst, time.perf_counter() - a)
        ms = (time.perf_counter() - t0) / frames * 1000.0
        rows.append((diff, ms, worst * 1000.0, (cs.updates - u0) / frames, (cs.thinks - th0) / frames, cs.count(0) + cs.count(1)))
    print("N=%d soldiers, %.0f s of contact, python interpreter (not Godot)" % (n, secs))
    print("old sim: %.2f ms per frame" % t_old)
    for r in rows:
        print("new %-9s %.2f ms per frame (worst %.1f ms)  ratio %.2f  updates/frame %.0f  thinks/frame %.0f  alive %d  -> estimate %.2f ms in Godot (old 0.55 ms x ratio)" % (
            r[0], r[1], r[2], r[1] / t_old, r[3], r[4], r[5], 0.55 * r[1] / t_old))


main()

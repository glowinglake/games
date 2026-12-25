"""Benchmark: next/game CrowdSim with N soldiers for T simulated seconds, stub fighters.

    python3 tools/check/tests/sim/bench_crowd.py [N=300] [T=60] [--profile]
Prints frames/s and ms/frame (also an estimate for the 300 soldier / 60 s goal).
"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from gdsim import Sim  # noqa: E402
from gdrt import Vector2, Vector3  # noqa: E402


def make_fighter(sim, team, pos, player=False, oid=""):
    F = sim.load(os.path.join(HERE, "_stub_fighter.gd"))
    f = F.new()
    f.team = team
    f.player = player
    f.officer_id = oid
    f.position = Vector3(pos.x, 0.0, pos.y)
    return f


def build(sim, n_total):
    NavMap = sim.load("NavMap")
    CrowdSim = sim.load("CrowdSim")
    nav = NavMap.new()
    from gdrt import Dictionary, Array
    nav.build(Dictionary({"size": Array([200.0, 160.0])}), Dictionary({
        "bounds": Array([-100.0, -80.0, 100.0, 80.0]),
        "circles": Array([Array([0.0, -30.0, 3.0]), Array([40.0, 20.0, 1.0]), Array([-40.0, 20.0, 1.0])]),
        "segments": Array([Array([-30.0, 0.0, 30.0, 0.0, 1.0])]), "water": Array(), "gates": Dictionary()}))
    enemy = int(n_total * 0.75)
    ally = n_total - enemy
    camp = Dictionary({"start": Dictionary({"pos": Array([0.0, 30.0])}), "map": Dictionary({"size": Array([200.0, 160.0])}),
                       "soldiers": Dictionary({"enemy": enemy, "ally": ally, "reserve": 40,
                                               "mix": Dictionary({"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1})}),
                       "bases": Array([Dictionary({"id": "b1", "pos": Array([60.0, -50.0]), "radius": 9.0, "owner": "enemy"})])})
    sim_ = CrowdSim.new()
    sim_.setup(Dictionary({"campaign": camp, "difficulty": "normal", "reserve": 40,
                           "looks": Dictionary({"0": 0, "1": 1})}), nav, 7)
    return sim_


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else 300
    secs = float(args[1]) if len(args) > 1 else 60.0
    sim = Sim("next/game" if os.path.isdir("next/game") else os.path.join(HERE, "..", "..", "..", "..", "next", "game"))
    cs = build(sim, n)
    pl = make_fighter(sim, 0, Vector2(0.0, 30.0), True)
    off = [make_fighter(sim, 1, Vector2(-10.0 + 5 * i, 20.0), False, "o%d" % i) for i in range(6)]
    from gdrt import Array as _A
    fighters = _A([pl] + off)
    dt = 1.0 / 60.0
    frames = int(secs * 60)
    prof = "--profile" in sys.argv
    if prof:
        import cProfile
        import pstats
        pr = cProfile.Profile()
        pr.enable()
    t0 = time.perf_counter()
    nev = 0
    for f in range(frames):
        cs.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
        nev += len(cs.step(dt, fighters))
    el = time.perf_counter() - t0
    if prof:
        pr.disable()
        pstats.Stats(pr).sort_stats("cumulative").print_stats(25)
    print("CrowdSim: %d slots (%d requested), %d frames (%.0f simulated s): %.1f s -> %.1f frames/s, %.2f ms/frame, %d events"
          % (cs.n, n, frames, secs, el, frames / el, el / frames * 1000.0, nev))
    print("goal 300 soldiers x 60 s in <= 120 s: %s" % ("OK" if el * (300.0 / max(n, 1)) * (60.0 / secs) <= 120.0 else "SLOWER"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

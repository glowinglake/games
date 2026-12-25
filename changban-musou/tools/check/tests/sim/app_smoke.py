"""Smoke test of the App flow (Title -> Menu -> Campaign map -> Hero -> Weapon -> Briefing, plus Free battle, Gallery, Armory, Settings, Credits,
Back navigation, Pause-free) in the simulator. Every screen script is built, opened and stepped for a few frames; no GDScript error may escape.

    python3 tools/check/gdsim.py tools/check/tests/sim/app_smoke.py
    python3 tools/check/gdsim.py tools/check/tests/sim/app_smoke.py -- battle     # also goes on to Loading and runs the Battle for 3 s

Layout is not simulated (Control sizes are zero), so this proves the logic, signals, data access and API use of the screens, not their looks.
"""
import json
import os
import sys

import gdrt
from gdsim import Sim, REPO

args = sys.argv[1:]
proj = os.environ.get("GDSIM_PROJECT", "next/game")
root = os.path.join(REPO, proj)
idx = json.load(open(os.path.join(root, "data/index.json")))
camp = idx["campaigns"][0]
camp_data = json.load(open(os.path.join(root, "data/campaigns/%s.json" % camp)))
hero = (camp_data.get("default_heroes") or [idx["heroes"]["shu"][0]])[0]

sim = Sim(proj)
App = sim.load("App")
app = App.new()
app.quiet = True
bad = []


def settle(seconds=1.5):
    """Step until the fade is over (the screen swap is asynchronous) or the time is up."""
    sim.run(0.1, 1 / 60)
    t = 0.0
    while t < seconds and app.is_fading():
        sim.run(1 / 30, 1 / 60)
        t += 1 / 30
    sim.run(0.2, 1 / 60)


def step(name, fn):
    try:
        sim.guard(fn)
        print("ok    %s  (state=%s)" % (name, app.flow.state))
    except Exception as e:
        bad.append(name)
        print("FAIL  %s: %s: %s" % (name, type(e).__name__, e))
        for fr in getattr(e, "gd_stack", [])[:6]:
            print("        at %s:%s (%s)" % fr)


def go(target, data=None):
    def f():
        sc = app._shown
        if sc is None:
            raise RuntimeError("no screen is shown in state %s" % app.flow.state)
        sc.go.emit(target, gdrt.Dictionary(data or {}))
        settle()
        if app.flow.state != target and target not in ("quit",):
            raise RuntimeError("expected state %s, flow is in %s" % (target, app.flow.state))
    return f


def back():
    def f():
        sc = app._shown
        sc.back_requested.emit()
        settle()
    return f


def boot():
    sim.tree.root.add_child(app)
    settle(3.0)


step("boot (title screen)", boot)
step("title -> menu", go("menu"))
for sub in ("settings", "credits", "gallery", "armory"):
    step("menu -> " + sub, go(sub))
    step(sub + " back", back())
    if app.flow.state != "menu":
        step("reset to menu after " + sub, lambda: (app.flow.reset_to("menu"), app._request_swap(), settle()))
step("menu -> campaign map", go("campaign"))
step("campaign -> hero select", go("hero", {"campaign": camp}))
step("hero -> weapon select", go("weapon", {"hero": hero}))
step("weapon -> briefing", go("briefing", {"weapon": 0}))
step("briefing back", back())
step("weapon back", back())
step("hero back", back())
step("campaign back to menu", back())
step("menu -> free battle", go("free"))
step("free -> hero select", go("hero", {"campaign": camp}))
step("hero back", back())
step("free back", back())
if "battle" in args and not bad:
    step("menu -> campaign", go("campaign"))
    step("campaign -> hero", go("hero", {"campaign": camp}))
    step("hero -> weapon", go("weapon", {"hero": hero}))
    step("weapon -> briefing", go("briefing", {"weapon": 0}))
    step("briefing -> loading", go("loading", {}))

    def run_battle():
        for _ in range(900):
            sim.run(1 / 6, 1 / 60)
            if app.flow.state == "battle":
                break
        if app.flow.state != "battle":
            raise RuntimeError("loading did not reach the battle (state %s)" % app.flow.state)
        sim.run(3.0, 1 / 60)
    step("loading -> battle (+3 s)", run_battle)
print("%d step(s) failed" % len(bad))
sys.exit(1 if bad else 0)

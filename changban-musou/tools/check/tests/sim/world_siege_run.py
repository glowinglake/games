"""KitSiege deck and link in a running scene tree (gdsim, no Godot): the plank surface is at y = 0.05 exactly in world space once the
float node has settled, set_state sequences (burning / burnt / sunk, heating / cut / intact) change the scene as documented.

    python3 tools/check/gdsim.py tools/check/tests/sim/world_siege_run.py
"""
import sys

import gdrt
from gdsim import Sim

sim = Sim("next/game")
KitSiege = sim.load("KitSiege")
V2 = gdrt.Vector2
fails = 0
rows = 0


def ok(name, cond, detail=""):
    global fails, rows
    rows += 1
    if not cond:
        fails += 1
        print("FAIL", name, detail)


def piece(type_, params, pos=(0.0, 0.0), yaw=0.0):
    p = gdrt.Dictionary({"id": "t_" + type_, "type": type_, "pos": V2(*pos), "yaw": yaw, "scale": 1.0, "seed": 3, "team": -1,
                         "params": gdrt.Dictionary(params)})
    pc = KitSiege.build(type_, p, None)
    sim.tree.root.add_child(pc)
    return pc


def up_ys(pc, name):
    """World y of every vertex of the meshes called `name` below the piece whose normal looks up."""
    out = []
    stack = [pc]
    while stack:
        n = stack.pop()
        for ch in n.get_children():
            stack.append(ch)
        if str(n.name) == name and n.mesh is not None:
            arr = n.mesh.surface_get_arrays(0)
            xf = n.global_transform
            for v, nr in zip(arr[0], arr[1]):
                if (xf.basis * nr).y > 0.95:
                    out.append((xf * v).y)
    return out


def at(ys, y, tol=1e-3):
    return sum(1 for v in ys if abs(v - y) < tol)


def count(pc, name):
    n = 0
    stack = [pc]
    while stack:
        x = stack.pop()
        for ch in x.get_children():
            stack.append(ch)
        if str(x.name) == name:
            n += 1
    return n


deck = piece("deck", {"rect": gdrt.Array([-6.0, -12.0, 6.0, 12.0]), "hulls": 4, "seed": 5})
sim.run(1.0, 1 / 30)
ys = up_ys(deck, "m_wood_plank")
ok("deck plank surface at y 0.05 exactly", at(ys, 0.05) > 1000 and at(ys, 0.05) >= 0.9 * len(ys) - 200, "%d of %d" % (at(ys, 0.05), len(ys)))
ok("deck has no bob when intact", abs(deck.get_node("float").position.y - (-0.35)) < 1e-3, str(deck.get_node("float").position.y))
deck.set_state("burning")
sim.run(0.5, 1 / 30)
ok("deck burning flag", bool(deck.burning))
deck.set_state("burnt")
ok("deck burnt: no fire", not bool(deck.burning))
deck.set_state("sunk")
sim.run(9.0, 1 / 30)
ok("deck sunk goes 3.5 m down", abs(deck.get_node("float").sink - (-3.5)) < 0.02, str(deck.get_node("float").sink))
ok("deck sunk lists 3 deg", abs(deck.get_node("float").list_deg - 3.0) < 0.1, str(deck.get_node("float").list_deg))
ys2 = up_ys(deck, "m_charred") or up_ys(deck, "m_wood_plank")
mean2 = sum(ys2) / len(ys2)
ok("deck sunk: planks 3.5 m lower (mean y -3.45, list 3 deg)", abs(mean2 - (0.05 - 3.5)) < 0.15, str(mean2))

link = piece("link", {"a": gdrt.Array([0.0, -12.0]), "b": gdrt.Array([0.0, 12.0]), "rect": gdrt.Array([-3.0, -14.0, 3.0, 14.0]), "winch": True, "seed": 5})
sim.run(0.5, 1 / 30)
ys3 = up_ys(link, "m_wood_plank")
ok("link plank surface at y 0.05 exactly", at(ys3, 0.05) > 400, "%d of %d" % (at(ys3, 0.05), len(ys3)))
q0 = link.half_a.quaternion
link.set_state("heating")
sim.run(0.5, 1 / 30)
ok("link heating", bool(link.burning))
link.set_state("cut")
sim.run(2.5, 1 / 30)
ok("link cut tilts both halves", link.half_a.quaternion != q0 and link.broken)
ys4 = up_ys(link, "m_wood_plank")
ok("link cut: the middle ends go under", min(ys4) < -0.3 and at(ys4, 0.05) < 20, str(min(ys4)))
link.set_state("intact")
ok("link intact mends", not bool(link.broken) and link.half_a.quaternion == q0)

# with a real WorldCtx + WorldFx: flames and smoke are made on ignite and stopped on extinguish / sink
WorldCtx = sim.load("WorldCtx")
WorldFx = sim.load("WorldFx")
ctx = WorldCtx.new()
fx = WorldFx.new()
sim.tree.root.add_child(fx)
ctx.fx = fx


def piece_ctx(type_, params, pos=(0.0, 0.0)):
    p = gdrt.Dictionary({"id": "c_" + type_, "type": type_, "pos": V2(*pos), "yaw": 0.0, "scale": 1.0, "seed": 3, "team": -1,
                         "params": gdrt.Dictionary(params)})
    pc = KitSiege.build(type_, p, ctx)
    sim.tree.root.add_child(pc)
    return pc


d2 = piece_ctx("deck", {"rect": gdrt.Array([-6.0, -12.0, 6.0, 12.0]), "seed": 5}, (40.0, 0.0))
bob = d2.get_node("float")
d2.set_state("burning")
sim.run(0.5, 1 / 30)
nf = len(bob.fires)
ok("deck burning: 2..6 flames + 2 smoke columns", 4 <= nf <= 8, str(nf))
ok("deck flames are children of the float node", all(f.get_parent() == bob for f in bob.fires))
d2.set_state("burnt")
sim.run(0.5, 1 / 30)
ok("deck burnt: flames stopped", len(bob.fires) == 0)
d3 = piece_ctx("deck", {"rect": gdrt.Array([-6.0, -12.0, 6.0, 12.0]), "seed": 6}, (80.0, 0.0))
d3.set_state("burning")
sim.run(0.2, 1 / 30)
d3.set_state("sunk")
sim.run(9.0, 1 / 30)
ok("deck sunk: flames die", len(d3.get_node("float").fires) == 0)
l2 = piece_ctx("link", {"a": gdrt.Array([0.0, -12.0]), "b": gdrt.Array([0.0, 12.0]), "rect": gdrt.Array([-3.0, -14.0, 3.0, 14.0]), "seed": 5}, (120.0, 0.0))
l2.set_state("heating")
sim.run(0.3, 1 / 30)
ok("link heating: smoke columns", len(l2._smoke) >= 2, str(len(l2._smoke)))
l2.set_state("cut")
sim.run(2.5, 1 / 30)
ok("link cut: smoke stops", len(l2._smoke) == 0, str(len(l2._smoke)))

print("checks: %d  failed: %d" % (rows, fails))
sys.exit(1 if fails else 0)

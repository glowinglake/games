import hashlib
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_crowd as B
from gdsim import Sim
from gdrt import Vector2, Array
sim = Sim("next/game")
cs = B.build(sim, 200)
pl = B.make_fighter(sim, 0, Vector2(0.0, 30.0), True)
fighters = Array([pl])
nev = 0
for f in range(int(sys.argv[1])):
    cs.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
    nev += len(cs.step(1 / 60, fighters))
h = hashlib.md5()
for i in range(cs.n):
    h.update(repr((round(cs.px[i], 4), round(cs.pz[i], 4), cs.state[i], round(cs.hp[i], 3))).encode())
print(nev, h.hexdigest())

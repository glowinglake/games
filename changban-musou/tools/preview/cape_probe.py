"""cape_probe: how deep does the cape of a real hero sit inside the legs (engine-free, real GDScript through gdsim)?

    python3 -I tools/preview/cape_probe.py [hero_id] [lod]

The hero's real mesh header and weapon are used. The cape surface is sampled exactly like cape.gdshader draws it (Catmull-Rom over the 7 x 9 points
that the game sends to the shader), 25 x 40 samples, and compared with the four leg capsules (thigh, shin: bone axes of the rig, radii as in
FighterBody._leg_capsules) and the body capsules. Penetration = capsule radius - distance to the axis. A cape that lies on the body has about 0.
Prints per state: worst depth, share of frames where more than 2 cm of the cape is inside a leg, and the mean number of samples inside.
"""
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "check"))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import runtime_check as rc  # noqa: E402
from gdsim import Sim  # noqa: E402
from gdrt.vec import Vector3  # noqa: E402

GAME = os.path.join(REPO, "next", "game")
NX, NY = 7, 9


def real_root():
    root = tempfile.mkdtemp(prefix="cape_probe_")
    for d in ("scripts", "shaders", "data"):
        shutil.copytree(os.path.join(GAME, d), os.path.join(root, d))
    for f in ("project.godot", "main.tscn"):
        shutil.copy(os.path.join(GAME, f), os.path.join(root, f))
    os.makedirs(os.path.join(root, "assets"))
    for d in os.listdir(os.path.join(GAME, "assets")):
        os.symlink(os.path.join(GAME, "assets", d), os.path.join(root, "assets", d))
    return root


def cr(t):
    a = t * t
    b = a * t
    return 0.5 * np.array([-t + 2 * a - b, 2 - 5 * a + 3 * b, t + 4 * a - 3 * b, b - a])


def surface(pts, nu=25, nv=40):
    P = np.array([[p.x, p.y, p.z] for p in pts]).reshape(NY, NX, 3)

    def at(i, j):
        return P[min(max(j, 0), NY - 1), min(max(i, 0), NX - 1)]
    out = []
    for v in np.linspace(0.0, 1.0, nv):
        gy = v * (NY - 1)
        cy = min(int(math.floor(gy)), NY - 2)
        wy = cr(gy - cy)
        for u in np.linspace(0.0, 1.0, nu):
            gx = u * (NX - 1)
            cx = min(int(math.floor(gx)), NX - 2)
            wx = cr(gx - cx)
            r = np.zeros(3)
            for y in range(4):
                q = sum(at(cx - 1 + k, cy + y - 1) * wx[k] for k in range(4))
                r += q * wy[y]
            out.append(r)
    return np.array(out)


def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def run(hero_id="zhao_yun", level=0, seconds=3.0, verbose=True):
    root = real_root()
    try:
        sim = Sim(root)
        rc.stub(sim)
        GD = sim.load("GameData")
        hero = GD.hero(hero_id)
        weapon = GD.weapon(str(hero["weapon"]))
        fb = sim.new("FighterBody")
        fb.setup(hero, weapon, 3)
        holder = sim.engine.cls("Node3D")()
        sim.tree.root.add_child(sim.engine.cls("Camera3D")())
        sim.tree.root.add_child(holder)
        holder.add_child(fb)
        fb._lod_t = 1e9
        fb._set_lod(level)
        cape = [e for e in fb._cl if e["kind"] == "cape" and e["gpu"]]
        if not cape:
            print("no gpu cape on", hero_id)
            return {}
        mat = cape[0]["sim"].material_override
        k = fb._csc
        R = sim.load("Rig")
        res = {}
        plan = (("stand (free)", "free", 0.0), ("guard", "guard", 0.0), ("walk", "free", 2.0), ("run", "free", 6.6), ("L1", "move", 0.0), ("H3", "move", 0.0))
        for label, mode, spd in plan:
            deep = []
            inside = []
            z = 0.0
            frames = int(seconds * 60)
            for f in range(frames):
                kw = {"mode": mode, "speed": spd, "phase": (f * 0.2) % 6.283, "t": f / 60.0, "block_t": 0.8}
                if mode == "move":
                    kw["move_id"] = "L1" if label == "L1" else "H3"
                    kw["move_t"] = (f % 50) / 60.0
                z += spd / 60.0
                fb.position = Vector3(0.0, 0.0, z)
                fb.tick(1.0 / 60.0, rc.view(**kw))
                sim.tree.step(1.0 / 60.0)
                if f < 60:
                    continue
                pts = mat.get_shader_parameter("pts")
                S = surface(pts)

                def bone(i):
                    o = fb._bone_world(i).origin
                    return np.array([o.x, o.y, o.z])
                caps = []
                for ul, ll, ft in ((R.UL_L, R.LL_L, R.FOOT_L), (R.UL_R, R.LL_R, R.FOOT_R)):
                    caps.append((bone(ul), bone(ll), 0.17 * k))
                    caps.append((bone(ll), bone(ft), 0.10 * k))
                depth = np.zeros(len(S))
                for a, b, r in caps:
                    depth = np.maximum(depth, r - seg_dist(S, a, b))
                deep.append(float(depth.max()))
                inside.append(int((depth > 0.02).sum()))
            res[label] = (max(deep), float(np.mean(np.array(deep) > 0.02)), float(np.mean(inside)))
            if verbose:
                print("%-14s worst depth %.3f m   frames with > 2 cm inside a leg: %3.0f%%   mean samples inside (of 1000): %.1f" % (label, res[label][0], 100 * res[label][1], res[label][2]))
        return res
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    hid = sys.argv[1] if len(sys.argv) > 1 else "zhao_yun"
    lv = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    run(hid, lv)

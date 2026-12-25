"""army_sheet: renders a row of one army soldier in clip poses (same pose math as the game: tools/preview/rigpy.py), with the textures.
    tools/slot.sh blender --background --factory-startup --python tools/blend/army_sheet.py -- <mesh path without extension> <out.png>
        [--poses rest,spear_idle@0,spear_run@0.25,...] [--view three_quarter|side|back|front] [--w PX] [--h PX] [--clips DIR] [--wind X]
Poses are <clip>@<k> (k = 0..1 of the clip, the nearest dumped pose is used) read from the JSON files of the clip dump (default tools/blend/army_clips:
spear.json blade.json bow.json any.json, made from CrowdAnim by tools/check/tests/ai_anim_dump.gd)."""
import sys, os, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "preview"))
import numpy as np
import rigpy as rp, binview as bv
import bpy
a = sys.argv[sys.argv.index("--") + 1:]
path, out = a[0], a[1]
def opt(n, d=None): return a[a.index(n) + 1] if n in a else d
poses = opt("--poses", "rest,spear_idle@0,spear_run@0.25,spear_thrust_strike@0.5,spear_sweep_strike@0.5,any_death_0@0.6").split(",")
view = opt("--view", "three_quarter"); W = int(opt("--w", 2400)); H = int(opt("--h", 640)); cdir = opt("--clips", os.path.join(os.path.dirname(os.path.abspath(__file__)), "army_clips"))
cache = {}
def clip_rows(fam):
    if fam not in cache: cache[fam] = json.load(open(f"{cdir}/{fam}.json"))
    return cache[fam]
def get_pose(spec):
    if spec == "rest": return {}
    name, _, k = spec.partition("@"); k = float(k or 0)
    fam = "any" if name.startswith("any_") else "bow" if name.startswith("bow_") else "spear" if name.startswith("spear_") else "blade"
    rows = [r for r in clip_rows(fam) if r["clip"] == name]
    if not rows: raise SystemExit("no clip " + name)
    r = min(rows, key=lambda r: abs(r["k"] - k))
    return {kk: np.array(v, float) if isinstance(v, list) else v for kk, v in r["pose"].items()}
meshes = [bv.load_cbm2(x) for x in path.split(",")]
rig = rp.Rig()
bv.reset_scene()
step = float(opt('--step', 2.1))
for i, sp in enumerate(poses):
    p = get_pose(sp); rig.solve(p); rig.ground() if sp != "rest" and not sp.startswith("any_") else None
    mesh = meshes[i % len(meshes)]; gg = np.array(rig.g); pos, nrm = rp.skin_positions(mesh, gg, normals=True)
    pos = pos + np.array([i * step, 0, 0])
    bv.build_object("s%d" % i, mesh, positions=pos, normals=nrm)
n = len(poses); cx = (n - 1) * step / 2
bv.setup_studio(target=(cx, 0, 0.9), size=2.4, ground=True, mood="studio", ambient=0.6)
cam = bv.make_camera(view, target=(cx, 0, 1.0), size=max(2.7, ((n - 1) * step + 2.2) / (W / H)), aspect=W / H, fit=1.0)
bv.render(out, W, H, samples=24)
print("rendered", out, "tris", [int(len(m["index"])) for m in meshes])

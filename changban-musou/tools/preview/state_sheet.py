"""state_sheet: contact sheets of the body states of FighterBody (free, run, move, guard, react, dodge, air, launch, stun, down, getup, dead, win, intro).
The bone transforms come from state_dump.py (the real FighterBody GDScript run through gdsim), the drawing reuses pose_sheet.py (real skinned mesh + weapon).

    python3 -I tools/preview/state_dump.py /tmp/states.json
    tools/slot.sh blender --background --factory-startup --python tools/preview/state_sheet.py -- /tmp/states.json OUT_DIR [mode ...] [--views side,front,back] [--real HERO_ID]
--real: draws the real hero (state_dump.py --real HERO_ID) and its cape surface from the dump.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pose_sheet as ps  # noqa: E402
import rigpy as rp  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    views = ["side", "front"]
    if "--views" in argv:
        i = argv.index("--views")
        views = argv[i + 1].split(",")
        del argv[i:i + 2]
    real = None
    if "--real" in argv:
        i = argv.index("--real")
        real = argv[i + 1]
        del argv[i:i + 2]
    src, outdir, want = argv[0], argv[1], argv[2:]
    states = json.load(open(src))
    if real:
        import card_cloth as ccl
        root = os.path.join(ps.REPO, "next", "game")
        hero, mesh, wmesh = ps.load_hero(root, real)
        capes = [c for c in (mesh.get("cloth") or []) if c.get("kind") == "cape"]
        cape_name = capes[0]["material"] if capes else ""
    else:
        root = os.path.join(ps.REPO, "tools", "preview", "testdata")
        hero, mesh, wmesh = ps.load_hero(root, "zhao_yun_legacy")
    tip_local = ps.weapon_tip(wmesh)
    args = {"ids": [], "out": None, "frames": 8, "views": views, "data": root, "cols": 5, "width": 2300, "engine": "eevee", "samples": 24,
            "assets_roots": [os.path.join(root, "assets"), ps.bv.DEFAULT_ASSETS]}
    files = []
    for name, frames in states.items():
        if want and name not in want:
            continue
        poses, tags = [], []
        for fr in frames:
            P = {"g": np.array(fr["g"]), "spin": fr["body_yaw"], "lift": 0.0, "weapon": np.array(fr["weapon"])}
            pose = ps.finish_pose(P, mesh, wmesh, tip_local, fr["t"])
            if real and "cape" in fr and cape_name:
                rows = np.array(fr["cape"])
                pose["cloth"] = [{"kind": "cape", "rows": rows, "mat": ccl._desc_for(mesh, cape_name), "lining": ccl._desc_for(mesh, cape_name, True),
                                  "L": float(np.linalg.norm(np.diff(rows[:, rows.shape[1] // 2], axis=0), axis=1).sum()), "out": np.array([0.0, 0.0, -1.0])}]
            off = np.array(fr["body_pos"])
            if pose.get("cloth"):
                pose["cloth"][0]["rows"] = pose["cloth"][0]["rows"] + off
            pose["pos"] = pose["pos"] + off
            if pose["wpos"] is not None:
                pose["wpos"] = pose["wpos"] + off
            pose["tip"] = pose["tip"] + off
            poses.append(pose)
            tags.append("")
        path = np.array([p["tip"] for p in poses] + [poses[-1]["tip"] + 1e-3])
        ps.path_t = np.array([p["t"] for p in poses] + [poses[-1]["t"] + 1e-3])
        files += ps.render_sheet(args, name, f"FighterBody state: {name}", poses, tags, path, [], [], views, outdir, "body", mesh, wmesh,
                                 "frames of the real GDScript FighterBody (gdsim), preview test hero")
        print("state_sheet:", name)
    print("state_sheet: %d sheets" % len(files))


if __name__ == "__main__":
    main()

"""state_dump: runs FighterBody (the real GDScript, through gdsim) for each body state and writes the bone transforms of chosen frames to JSON.
state_sheet.py (Blender) draws them on the real skinned mesh. Never starts Godot.

    python3 -I tools/preview/state_dump.py OUT.json [--real HERO_ID] [--lod N] [mode ...]
    --real: the real hero (assets/heroes/<id>, data/heroes/<id>, its weapon and its header cloth) instead of the preview test hero; the frames also carry the cape
            surface as the game sends it to cape.gdshader (7 x 9 points, Catmull-Rom resampled to 17 x 25), after 1.5 s of settling
    modes: free run move_L1 move_H3 guard react_f react_l dodge air launch stun down getup dead win intro   (default: all)
The body is the preview test hero (tools/preview/testdata, cbm2 mesh) with its own weapon mesh. Output per mode: frames [{t, g (22x4x4), body_pos, body_yaw_deg, weapon (4x4, in body space)}].
"""
import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "check"))
sys.path.insert(0, HERE)
import runtime_check as rc  # noqa: E402
from gdsim import Sim  # noqa: E402
from gdrt.vec import Vector2, Vector3  # noqa: E402
from gdrt.containers import Dictionary  # noqa: E402

# mode name -> (view kwargs, frame times in seconds to record, how long to run in total)
PLAN = {
    "free": ({"mode": "free"}, [0.5], 0.5),
    "run": ({"mode": "free", "speed": 6.6}, [0.5, 0.62, 0.74, 0.86, 0.98], 1.0),
    "walk": ({"mode": "free", "speed": 2.0}, [0.5, 0.7, 0.9, 1.1, 1.3], 1.4),
    "move_L1": ({"mode": "move", "move_id": "L1"}, [0.0, 0.09, 0.16, 0.22, 0.30, 0.46], 0.5),
    "move_H3": ({"mode": "move", "move_id": "H3"}, [0.0, 0.2, 0.4, 0.6, 0.76, 0.9], 1.0),
    "guard": ({"mode": "guard", "block_t": 0.0}, [0.3], 0.5),
    "react_f": ({"mode": "react", "react_dir": Vector2(0, 1), "dur": 0.4}, [0.05, 0.1, 0.2, 0.3], 0.4),
    "react_l": ({"mode": "react", "react_dir": Vector2(-0.9, 0.2), "dur": 0.4}, [0.05, 0.1, 0.2, 0.3], 0.4),
    "dodge": ({"mode": "dodge", "dur": 0.42}, [0.05, 0.15, 0.25, 0.35], 0.42),
    "air": ({"mode": "air", "grounded": False, "vy": 4.0}, [0.3], 0.35),
    "launch": ({"mode": "launch", "grounded": False}, [0.1, 0.3, 0.5, 0.8, 1.1], 1.2),
    "stun": ({"mode": "stun", "kind": "break"}, [0.1, 0.4, 0.8, 1.2], 1.3),
    "down": ({"mode": "down"}, [0.1, 0.3, 0.5, 0.8, 1.2], 1.3),
    "getup": ({"mode": "getup", "dur": 0.5}, [0.05, 0.15, 0.25, 0.35, 0.5], 0.5),
    "dead": ({"mode": "dead"}, [0.1, 0.4, 0.8, 1.6, 2.4], 2.5),
    "win": ({"mode": "win"}, [0.3, 0.8, 1.3, 1.8], 2.0),
    "intro": ({"mode": "intro"}, [0.5, 1.0, 1.5, 2.0, 2.6], 2.8),
}


def mat4(t):
    b = t.basis
    return [[b.x.x, b.y.x, b.z.x, t.origin.x], [b.x.y, b.y.y, b.z.y, t.origin.y], [b.x.z, b.y.z, b.z.z, t.origin.z], [0, 0, 0, 1]]


def main():
    argv = sys.argv[1:]
    real = None
    lod = 0
    for flag in ("--real", "--lod"):
        if flag in argv:
            i = argv.index(flag)
            if flag == "--real":
                real = argv[i + 1]
            else:
                lod = int(argv[i + 1])
            del argv[i:i + 2]
    out = argv[0]
    want = argv[1:] or list(PLAN)
    if real:
        import cape_probe as cp
        root = cp.real_root()
    else:
        root = rc.overlay()
        for ext in (".bin", ".json"):
            shutil.copyfile(os.path.join(rc.TEST, "assets", "weapons", "zhao_yun_legacy" + ext), os.path.join(root, "assets", "weapons", "zhao_yun_legacy" + ext))
    sim = Sim(root)
    rc.stub(sim)
    if real:
        GD = sim.load("GameData")
        hero = GD.hero(real)
        weapon = GD.weapon(str(hero["weapon"]))
    else:
        hero = rc.gd(json.load(open(os.path.join(rc.TEST, "data", "heroes", "zhao_yun_legacy.json"))))
        weapon = rc.gd(json.load(open(os.path.join(rc.TEST, "data", "weapons", "zhao_yun_legacy.json"))))
    result = {}
    holder = sim.engine.cls("Node3D")()
    sim.tree.root.add_child(sim.engine.cls("Camera3D")())
    sim.tree.root.add_child(holder)
    for name in want:
        kw, times, total = PLAN[name]
        fb = sim.new("FighterBody")
        fb.setup(hero, weapon, 3 if real else 0)
        holder.add_child(fb)
        fb._lod_t = 1e9
        fb._set_lod(lod)
        cape = [e for e in fb._cl if e["kind"] == "cape" and e["gpu"]] if real else []
        settle = 90 if real else 0                  # frames of free standing (or walking at the speed of the state) before the state starts
        n = int(round(total * 60))
        picks = {int(round(t * 60)): t for t in times}
        frames = []
        z = 0.0
        for k in range(-settle, n + 1):
            t = max(k, 0) / 60.0
            v = {"mode": "free", "speed": 0.0, "phase": 0.0, "vy": 0.0, "grounded": True, "block": 0.0, "dodge_dir": Vector3(0, 0, 1), "flash": 0.0, "statuses": Dictionary(),
                 "armor_glow": 0.0, "tele": 0.0, "fade": 1.0, "win": False, "rage": 0, "musou": False, "react_side": 1.0, "react_dir": Vector2(0, 1), "react_kind": "hit"}
            v["trail_info"] = Dictionary({"on": False, "style": "blade", "color": "", "entry": Dictionary()})
            v.update(kw)
            if k < 0:
                v["mode"] = "free"
                v["speed"] = kw.get("speed", 0.0) if kw.get("mode") == "free" else 0.0
            mode = v["mode"]
            if name == "run":
                v["phase"] = (t * 10.0) % (2 * math.pi)
            if name == "walk":
                v["phase"] = (t * 6.0) % (2 * math.pi)
            z += float(v["speed"]) / 60.0
            fb.position = Vector3(0.0, 0.0, z)
            if mode == "move":
                v["t"] = t
                v["move"] = v.pop("move_id")
            elif mode in ("react", "launch", "stun"):
                v["react"] = t
            elif mode == "dodge":
                v["dodge"] = t
                v["dodge_dur"] = 0.42
            elif mode == "down":
                v["down"] = t
            elif mode == "getup":
                v["getup"] = t
            elif mode == "dead":
                v["dead_t"] = t
            if mode == "stun":
                v["react_kind"] = "break"
            fb.pose(Dictionary(v), 1 / 60.0)
            sim.tree.step(1 / 60.0)
            if k in picks:
                w = fb._wp[0]["node"].transform
                fr = {"t": picks[k], "g": [mat4(x) for x in fb._rig.g], "body_pos": [fb._body.position.x, fb._body.position.y, fb._body.position.z],
                      "body_yaw": math.degrees(fb._body.rotation.y), "weapon": mat4(w), "mode_name": name}
                if cape:
                    import cape_probe as cp
                    S = cp.surface(cape[0]["sim"].material_override.get_shader_parameter("pts"), 25, 17) - [0.0, 0.0, z]
                    fr["cape"] = S.reshape(17, 25, 3).tolist()
                    fr["cape_material"] = str(cape[0]["material"]) if "material" in cape[0] else ""
                frames.append(fr)
        result[name] = frames
        fb.queue_free() if hasattr(fb, "queue_free") else None
        holder.remove_child(fb)
        print("state_dump:", name, len(frames), "frames")
    json.dump(result, open(out, "w"))
    shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()

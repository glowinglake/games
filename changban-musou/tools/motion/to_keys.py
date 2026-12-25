#!/usr/bin/env python3
"""Turn a motion clip range into move keys for a hero (ARCHITECTURE 4.1 "keys" format).

  python3 -I tools/motion/to_keys.py <clip name|path> <t0> <t1> <n> [--speed 1.3 | --dur 0.5] [--ik] [--feet] [--hands] [--face hit|<t>]

t0, t1 are seconds INSIDE the clip (see data/motions/index.json and docs/MOTIONS.md for lengths and the hit time `peak`).
n = number of keys (evenly spaced from t0 to t1, both included). --speed divides the times (2 = twice as fast), --dur sets the
final length of the key list in seconds instead. The output is a JSON array to paste into a move's "keys", times start at 0.
Fields: t, spin (degrees, linear), lift (metres in the air), pose: hero-level joints
  spine head ua_r la_r ua_l la_l ul_r ll_r ul_l ll_l pelvis_rot [hand_r hand_l] [grip_r aim reach] [foot_l foot_r foot_rot_l foot_rot_r]
Hero-level `spine` and `pelvis_rot` are inverted from the rig-level clip values (hero.gd splits the spine 0.16/0.84 x, 0.30/0.70 y).
Start from these keys, then exaggerate: bigger angles, shorter times, a sharper strike. Keys are body motion only: set `sword`, `hand_r`,
and the weapon path yourself, or use --ik for polearm clips (grip_r, aim, reach from the capture).
Prints the clip's hand/foot peak times to stderr: put the hit near them.
--face hit: `spin` is measured from the body heading at the strongest hand peak instead of from the first key, so the body faces the target
at the hit and starts turned by the stance angle (boxing and dash clips turn 40-110 degrees during the move; without this flag the strike
goes sideways). --face <seconds> uses that clip time as the reference. The first key then has a non-zero `spin`: the hero starts turned.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DIR = os.path.join(ROOT, "next", "game", "data", "motions")

def lerp(a, b, t): return [x + (y - x) * t for x, y in zip(a, b)]

def sample(arr, t, fps, loop=False):
    n = len(arr); f = t * fps
    if loop: f = f % n
    f = max(0.0, min(n - 1.0, f))
    k = int(math.floor(f)); u = f - k
    k2 = (k + 1) % n if loop else min(n - 1, k + 1)
    return lerp(arr[k], arr[k2], u)

def main(a):
    if len(a) < 4:
        print(__doc__); return 1
    name, t0, t1, n = a[0], float(a[1]), float(a[2]), int(a[3])
    opt = a[4:]
    path = name if os.path.exists(name) else os.path.join(DIR, name + ".json")
    c = json.load(open(path)); fps = c["fps"]
    speed = 1.0
    if "--speed" in opt: speed = float(opt[opt.index("--speed") + 1])
    if "--dur" in opt: speed = (t1 - t0) / float(opt[opt.index("--dur") + 1])
    hands = "--hands" in opt; ik = "--ik" in opt and "ik" in c; feet = "--feet" in opt
    keys = []
    yaw0 = sample([[y, 0, 0] for y in c["yaw"]], t0, fps)[0]
    if "--face" in opt:
        fa = opt[opt.index("--face") + 1]
        if fa == "hit":
            pk = c.get("meta", {}).get("peak", {})
            best = max((pk[h] for h in ("hand_l", "hand_r") if h in pk), key=lambda v: v[1])
            tface = float(best[0])
        else:
            tface = float(fa)
        yaw0 = sample([[y, 0, 0] for y in c["yaw"]], tface, fps)[0]
    for i in range(n):
        tc = t0 + (t1 - t0) * (i / max(1, n - 1))
        j = {nm: sample(arr, tc, fps) for nm, arr in c["j"].items()}
        S = j["spine"]; P = j["pelvis_rot"]
        H = [S[0] / 0.84, S[1] / 0.70, S[2]]
        pr = [P[0] - 0.16 * H[0], P[1] - 0.30 * H[1], P[2]]
        pose = {"spine": H, "pelvis_rot": pr, "head": j["head"]}
        for k in ("ua_r", "la_r", "ua_l", "la_l", "ul_r", "ll_r", "ul_l", "ll_l"): pose[k] = j[k]
        if hands: pose["hand_r"] = j["hand_r"]; pose["hand_l"] = j["hand_l"]
        fl = sample(c["foot_l"], tc, fps); fr = sample(c["foot_r"], tc, fps)
        if feet:
            pose["foot_l"] = fl; pose["foot_r"] = fr
            pose["foot_rot_l"] = sample(c["foot_rot_l"], tc, fps); pose["foot_rot_r"] = sample(c["foot_rot_r"], tc, fps)
        if ik:
            for k in ("grip_r", "grip_l", "aim"): pose[k] = sample(c["ik"][k], tc, fps)
            pose["reach"] = sample([[r, 0, 0] for r in c["ik"]["reach"]], tc, fps)[0]
        lift = max(0.0, min(fl[1], fr[1]) - 0.102)
        spin = sample([[y, 0, 0] for y in c["yaw"]], tc, fps)[0] - yaw0
        def r1(v): return [round(x, 1) for x in v] if isinstance(v, list) else round(v, 3)
        out = {"t": round((tc - t0) / speed, 3), "spin": round(spin, 1), "lift": round(lift, 3), "pose": {}}
        for k, v in pose.items():
            out["pose"][k] = ([round(x, 3) for x in v] if k.startswith(("grip", "aim", "foot_l", "foot_r")) and not k.startswith("foot_rot") else r1(v))
        keys.append(out)
    print("[" + ",\n ".join(json.dumps(k, separators=(",", ":")) for k in keys) + "]")
    pk = c.get("meta", {}).get("peak", {})
    sys.stderr.write("clip %s: %.2f s%s, key span %.2f s -> %.2f s at speed x%.2f. peaks (time s, m/s): %s\n" %
                     (c["name"], c["dur"], " loop" if c.get("loop") else "", t1 - t0, (t1 - t0) / speed, speed, pk))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

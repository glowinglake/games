#!/usr/bin/env python3
"""Checks retargeted clips (data/motions/*.json) and rebuilds data/motions/index.json.
  python3 -I tools/motion/validate.py [clip.json ...]      (default: all clips)
Reports: array shapes, NaN, joint range, loop seam, foot sliding on planted frames, penetration, reach. No Godot."""
import glob, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rigmath as rm
import post
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DIR = os.path.join(ROOT, "next", "game", "data", "motions")

RANGE = {"la_l": (-178, 12, 0), "la_r": (-178, 12, 0), "ll_l": (-12, 178, 0), "ll_r": (-12, 178, 0)}   # joint: (min, max, axis)

def check(path):
    c = json.load(open(path)); n = c["n"]; name = c["name"]; issues = []; info = {}
    for k, arr in list(c["j"].items()) + [(k, c[k]) for k in ("pelvis", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r", "travel")]:
        if len(arr) != n: issues.append("length of %s is %d, expected %d" % (k, len(arr), n))
        for v in arr:
            if any((x != x) or abs(x) > 1e5 for x in v): issues.append("bad number in " + k); break
    if len(c["yaw"]) != n or len(c["contact_l"]) != n: issues.append("yaw/contact length")
    for jn, (lo, hi, ax) in RANGE.items():
        vals = [v[ax] for v in c["j"][jn]]
        if min(vals) < lo or max(vals) > hi: issues.append("%s out of range [%.0f, %.0f]" % (jn, min(vals), max(vals)))
    # loop seam: the wrap step must look like a normal step
    if c.get("loop"):
        worst = 0.0
        for jn, arr in c["j"].items():
            def st(a, b): return max(abs(((b[i] - a[i] + 180) % 360) - 180) for i in range(3))
            seam = st(arr[n - 1], arr[0]); ref = 0.5 * (st(arr[n - 2], arr[n - 1]) + st(arr[0], arr[1]))
            worst = max(worst, seam - 2.5 * ref)
        info["seam_excess"] = round(worst, 1)
        if worst > 4.0: issues.append("loop seam jump (%.1f deg more than the neighbouring steps)" % worst)
    # feet
    slide = []; low = 9; high_pelvis = -9
    for s in ("l", "r"):
        f = c["foot_" + s]; ct = c["contact_" + s]
        w = []
        for k in range(n):
            y = math.radians(c["yaw"][k]); t = c["travel"][k]
            p = f[k]
            w.append((t[0] + p[0] * math.cos(y) + p[2] * math.sin(y), t[1] - p[0] * math.sin(y) + p[2] * math.cos(y)))
            low = min(low, p[1])
        for k in range(3, n - 3):
            if all(ct[k + q] for q in range(-3, 4)):
                slide.append(math.hypot(w[k][0] - w[k - 1][0], w[k][1] - w[k - 1][1]) * c["fps"])
    if slide:
        info["slide_max"] = round(max(slide), 2); info["slide_mean"] = round(sum(slide) / len(slide), 3)
        if max(slide) > 0.35: issues.append("planted foot slides %.2f m/s" % max(slide))
    info["foot_min_y"] = round(low, 3)
    if low < 0.045 and c.get("feet_ik", True): issues.append("foot below floor (ankle y %.3f)" % low)
    ys = [v[1] for v in c["pelvis"]]
    info["pelvis_y"] = [round(min(ys), 2), round(max(ys), 2)]
    # reach of the planted legs through the real rig
    r = rm.rig(); over = 0.0
    if not c.get("feet_ik", True): info["feet_ik"] = False
    for k in range(0, n, max(1, n // 40)):
        r.solve(rm.pose_at(c, k))
        for s in ("l", "r"):
            if c["contact_" + s][k] and c.get("feet_ik", True):
                hip = r.pos("ul_" + s); ank = r.pos("foot_" + s)
                tgt = c["foot_" + s][k]
                over = max(over, math.dist(ank, tgt))
    # floating / sunken bodies: height of the lowest body part above its own floor offset (feet: ankle height)
    air = any(t in post.AIR_TAGS for t in c.get("tags", [])) or "run" in name or name.startswith(("air", "jump", "knock", "dodge", "roll", "strike_air", "strike_leap", "strike_kick_jump", "strike_spin", "strike_pole_spin"))
    fl = dict(post.FLOOR); fl["foot_l"] = fl["foot_r"] = rm.ANKLE
    trunk = post.TRUNK + ("foot_l", "foot_r")
    floating = sunk = 0; worst_f = 0.0; worst_s = 0.0
    for k in range(n):
        r.solve(rm.pose_at(c, k))
        lowk = min(r.pos(b)[1] - fl[b] for b in fl)
        if lowk > 0.07 and not air: floating += 1; worst_f = max(worst_f, lowk)
        lowt = min(r.pos(b)[1] - fl[b] for b in trunk)      # arms and hands may touch the floor; the trunk and feet may not sink
        if lowt < -0.04: sunk += 1; worst_s = min(worst_s, lowt)
    if floating > max(3, 0.15 * n): issues.append("body floats up to %.0f cm above the floor in %d of %d frames" % (worst_f * 100, floating, n))
    if sunk > max(2, 0.1 * n): issues.append("body sinks up to %.0f cm into the floor in %d of %d frames" % (-worst_s * 100, sunk, n))
    info["ik_miss_cm"] = round(over * 100, 1)
    if over > 0.05: issues.append("planted foot not reached by IK (miss %.1f cm)" % (over * 100))
    return c, issues, info

def main(files):
    files = files or sorted(glob.glob(os.path.join(DIR, "*.json")))
    files = [f for f in files if os.path.basename(f) != "index.json"]
    index = {}
    bad = 0
    for f in files:
        try:
            c, issues, info = check(f)
        except Exception as e:
            print("%-30s ERROR %r" % (os.path.basename(f), e)); bad += 1; continue
        mark = "OK  " if not issues else "WARN"
        if issues: bad += 1
        print("%s %-26s n=%3d %s %s%s" % (mark, c["name"], c["n"], "loop" if c.get("loop") else "once", info, ("  " + "; ".join(issues)) if issues else ""))
        index[c["name"]] = {"n": c["n"], "dur": c["dur"], "loop": c.get("loop", False), "tags": c.get("tags", []), "src": c.get("src", ""),
                            "mps": c["meta"].get("root_mps", 0), "peak": c["meta"].get("peak", {}), "ik": "ik" in c}
    if not sys.argv[1:] or "--index" in sys.argv:
        with open(os.path.join(DIR, "index.json"), "w") as fh: json.dump(index, fh, indent=0, sort_keys=True)
        print("index.json: %d clips" % len(index))
    print("%d clips, %d with warnings" % (len(files), bad))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if not a.startswith("--")])

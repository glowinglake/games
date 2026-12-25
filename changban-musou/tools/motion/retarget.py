#!/usr/bin/env python3
"""Motion retargeter: converts capture / keyframe clips to our 22-bone pose format.

  python3 -I tools/motion/retarget.py tools/motion/clips/*.json            # all clips in the spec files
  python3 -I tools/motion/retarget.py --only walk,run tools/motion/clips/loco.json
  python3 -I tools/motion/retarget.py --list-sources                       # what source clips exist

Spec file = JSON list of clips (see docs/MOTIONS.md). Source landmarks are extracted by background Blender
(tools/slot.sh blender ... extract_blender.py) into tools/motion/cache/, then solved by solve.py (pure python).
Never starts Godot.
"""
import gzip, json, os, subprocess, sys, glob, re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(HERE, "cache")
OUTDIR = os.path.join(ROOT, "next", "game", "data", "motions")
S = os.path.join(ROOT, "assets-src", "scout")

UAL1 = os.path.join(S, "quaternius-ual", "ual1", "Animation Library[Standard]", "Godot", "AnimationLibrary_Godot_Standard.glb")
UAL2 = os.path.join(S, "quaternius-ual", "ual2", "Universal Animation Library 2 [Standard]", "Unreal-Godot", "UAL2_Standard.glb")
LICENSES = {
    "ual": {"license": "CC0 1.0", "credit": "Universal Animation Library by Quaternius (CC0)"},
    "accad": {"license": "CC BY 3.0", "credit": "Open Motion Project by ACCAD/The Ohio State University (CC BY 3.0)"},
    "cmu": {"license": "CMU free for commercial use", "credit": "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."},
    "s100": {"license": "CC BY 4.0", "credit": "The 100STYLE Dataset - Ian Mason (CC BY 4.0)"},
}

def resolve(src):
    """'accad:Male2_E3_CrossLeft' -> dict(path, rig, action, kind, key)."""
    kind, _, rest = src.partition(":")
    key = re.sub(r"[^A-Za-z0-9_.-]", "_", src)
    if kind == "ual1": return dict(path=UAL1, rig="ual1", action=rest, kind="ual", key=key)
    if kind == "ual2": return dict(path=UAL2, rig="ual2", action=rest, kind="ual", key=key)
    if kind == "accad":
        for d in ("male2", "male1", "female1"):
            p = os.path.join(S, "accad", d, rest + ".bvh")
            if os.path.exists(p): return dict(path=p, rig="accad", action=None, kind="accad", key=key)
        raise FileNotFoundError(src)
    if kind == "cmu": return dict(path=os.path.join(S, "cmu", "bvh", rest + ".bvh"), rig="cmu", action=None, kind="cmu", key=key)
    if kind == "s100": return dict(path=os.path.join(S, "100style", "bvh", rest + ".bvh"), rig="s100", action=None, kind="s100", key=key)
    raise ValueError("unknown source kind " + src)

def cache_path(r): return os.path.join(CACHE, r["key"] + ".json.gz")

def extract(jobs):
    """Run background Blender for the sources that are not cached yet."""
    if not jobs: return
    os.makedirs(CACHE, exist_ok=True)
    # one Blender run per file (GLB packs share the import), at most a few clips per run
    by_file = {}
    for j in jobs: by_file.setdefault(j["path"], []).append(j)
    procs = []
    for path, js in by_file.items():
        jf = os.path.join(CACHE, "_jobs_%d.json" % abs(hash(path)))
        json.dump([{"key": j["key"], "path": j["path"], "rig": j["rig"], "action": j["action"]} for j in js], open(jf, "w"))
        cmd = [os.path.join(ROOT, "tools", "slot.sh"), "blender", "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", os.path.join(HERE, "extract_blender.py"), "--", CACHE, jf]
        procs.append((path, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True), jf))
        if len(procs) >= 4:
            finish(procs.pop(0))
    for p in procs: finish(p)

def finish(p):
    path, pr, jf = p
    out = pr.communicate()[0]
    for line in out.splitlines():
        if line.startswith(("OK", "FAIL")): print("  extract", line)
    os.remove(jf)

def rnd(clip):
    def r1(v, d): return [round(x, d) for x in v]
    clip["j"] = {k: [r1(v, 2) for v in arr] for k, arr in clip["j"].items()}
    for k in ("pelvis", "foot_l", "foot_r"): clip[k] = [r1(v, 4) for v in clip[k]]
    for k in ("foot_rot_l", "foot_rot_r"): clip[k] = [r1(v, 2) for v in clip[k]]
    clip["travel"] = [r1(v, 4) for v in clip["travel"]]
    clip["yaw"] = r1(clip["yaw"], 2)
    return clip

def run(specs, only=None, out=OUTDIR, quiet=False, preview=None, npv=10):
    import solve
    todo = []
    for sp in specs:
        if only and sp["name"] not in only: continue
        todo.append(sp)
    jobs = []; seen = set()
    for sp in todo:
        r = resolve(sp["src"]); sp["_r"] = r
        if not os.path.exists(cache_path(r)) and r["key"] not in seen:
            seen.add(r["key"]); jobs.append(r)
    extract(jobs)
    os.makedirs(out, exist_ok=True)
    made = []
    for sp in todo:
        r = sp["_r"]
        if not os.path.exists(cache_path(r)):
            print("MISSING cache for", sp["name"], r["key"]); continue
        cache = solve.load_cache(cache_path(r))
        if preview: sp = dict(sp, _debug=True)
        try:
            clip = solve.solve_clip(cache, sp)
        except Exception as e:
            import traceback; traceback.print_exc(); print("FAIL", sp["name"], e); continue
        lic = LICENSES[r["kind"]]
        dbg = clip.pop("_dbg", None)
        import post
        clip = post.apply(clip, sp)
        clip = rnd(clip)
        clip["name"] = sp["name"]
        clip["src"] = sp["src"]
        clip["tags"] = sp.get("tags", [])
        clip["license"] = lic["license"]; clip["credit"] = lic["credit"]
        if sp.get("note"): clip["note"] = sp["note"]
        for k in ("use", "arms", "legs"):
            if k in sp: clip[k] = sp[k]
        fn = os.path.join(out, sp["name"] + ".json")
        with open(fn, "w") as fh: json.dump(clip, fh, separators=(",", ":"))
        made.append(sp["name"])
        if preview:
            import preview as pv
            os.makedirs(preview, exist_ok=True)
            if dbg and len(dbg["pelvis"]) != clip["n"]: dbg = None
            pv.render(clip, os.path.join(preview, sp["name"] + ".png"), npv, dbg)
        if not quiet:
            m = clip["meta"]
            print("%-28s n=%3d dur=%.2fs %s root=%.2f m/s speedx=%.2f  <- %s" % (sp["name"], clip["n"], clip["dur"], "loop" if clip["loop"] else "once", m["root_mps"], m["speed_factor"], sp["src"]))
    return made

def list_sources():
    """Print every source clip that can be used in a spec ("src": "<kind>:<name>")."""
    import struct
    def glb_actions(p):
        b = open(p, "rb").read()
        ln = struct.unpack("<I", b[12:16])[0]
        js = json.loads(b[20:20 + ln])
        acc = js["accessors"]
        out = []
        for a in js.get("animations", []):
            tmax = 0.0
            for smp in a["samplers"]: tmax = max(tmax, acc[smp["input"]].get("max", [0])[0])
            out.append("%s (%.2fs)" % (a.get("name"), tmax))
        return out
    def bvh_info(p):
        n = fr = 0
        with open(p) as fh:
            for line in fh:
                if line.startswith("Frames:"): n = int(line.split(":")[1])
                if line.startswith("Frame Time"): fr = 1.0 / float(line.split(":")[1]); break
        return n, fr
    print("ual1:<action>   (24 fps, 53 bones, CC0)\n  " + "\n  ".join(glb_actions(UAL1)))
    print("ual2:<action>   (24 fps, 65 bones, CC0)\n  " + "\n  ".join(glb_actions(UAL2)))
    for d in ("male2", "male1", "female1"):
        print("accad:<name>   (%s, 30 fps, CC BY 3.0)" % d)
        row = []
        for p in sorted(glob.glob(os.path.join(S, "accad", d, "*.bvh"))):
            n, fr = bvh_info(p); row.append("%s [%d]" % (os.path.basename(p)[:-4], n))
        print("  " + ", ".join(row))
    print("cmu:<id>   (120 fps; frame numbers are BVH frames, frame 1 = inserted T-pose)")
    row = []
    for p in sorted(glob.glob(os.path.join(S, "cmu", "bvh", "*.bvh"))):
        n, fr = bvh_info(p); row.append("%s [%d]" % (os.path.basename(p)[:-4], n))
    print("  " + ", ".join(row))
    print("s100:<name>   (60 fps, 100STYLE CC BY 4.0, long gait loops)")
    row = []
    for p in sorted(glob.glob(os.path.join(S, "100style", "bvh", "*.bvh"))):
        n, fr = bvh_info(p); row.append("%s [%d]" % (os.path.basename(p)[:-4], n))
    print("  " + ", ".join(row))

def main(argv):
    if "--list-sources" in argv[1:]: return list_sources()
    args = argv[1:]
    only = None; out = OUTDIR; files = []; preview = None; npv = 10
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--only": only = set(args[i + 1].split(",")); i += 2; continue
        if a == "--out": out = args[i + 1]; i += 2; continue
        if a == "--preview": preview = args[i + 1]; i += 2; continue
        if a == "--n": npv = int(args[i + 1]); i += 2; continue
        files.append(a); i += 1
    specs = []
    for f in files:
        d = json.load(open(f))
        specs += d if isinstance(d, list) else d["clips"]
    run(specs, only, out, preview=preview, npv=npv)

if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python3
"""Render motion clips on the real hero mesh (Blender background, no Godot).

  python3 -I tools/motion/hero_sheet.py <clip> [<clip> ...] [--hero zhao_yun] [--out DIR] [--frames 8] [--views side,front] [--keys 16] [--face hit]

Builds a temporary data root in /tmp/motion_hero_<hero> (the hero json with `moves` replaced by the clips, converted like
`to_keys.py --feet --hands --ik`), then runs tools/preview/pose_sheet.py through tools/slot.sh. Sheets: DIR/<hero>_<clip>_<view>.jpg
(default DIR /tmp/motion_hero_sheets). Weapon and hero looks come from the hero json: look at the sheet, then judge the clip.
"""
import json, os, subprocess, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "next", "game")

def opt(a, name, default):
    return a[a.index(name) + 1] if name in a else default

def main(a):
    clips = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"): i += 2
        else: clips.append(a[i]); i += 1
    if not clips:
        print(__doc__); return 1
    hero = opt(a, "--hero", "zhao_yun"); out = opt(a, "--out", "/tmp/motion_hero_sheets")
    frames = opt(a, "--frames", "8"); views = opt(a, "--views", "side,front"); nkeys = int(opt(a, "--keys", "16"))
    root = "/tmp/motion_hero_" + hero
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(os.path.join(root, "data", "heroes")); os.makedirs(os.path.join(root, "data", "weapons"))
    os.symlink(os.path.join(GAME, "assets"), os.path.join(root, "assets"))
    wdir = os.path.join(GAME, "data", "weapons")
    if os.path.isdir(wdir):
        for f in os.listdir(wdir): shutil.copy(os.path.join(wdir, f), os.path.join(root, "data", "weapons", f))
    h = json.load(open(os.path.join(GAME, "data", "heroes", hero + ".json")))
    moves = {}
    for nm in clips:
        c = json.load(open(os.path.join(GAME, "data", "motions", nm + ".json")))
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "to_keys.py"), nm, "0", str(c["dur"]), str(nkeys),
                            "--feet", "--hands", "--ik"] + (["--face", opt(a, "--face", "hit")] if "--face" in a else []),
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stderr); return 1
        moves[nm] = {"name": nm, "dur": c["dur"], "cancel": 0.5, "hits": [], "keys": json.loads(r.stdout)}
    h["moves"] = moves
    json.dump(h, open(os.path.join(root, "data", "heroes", hero + ".json"), "w"))
    os.makedirs(out, exist_ok=True)
    cmd = [os.path.join(ROOT, "tools", "slot.sh"), "blender", "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", os.path.join(ROOT, "tools", "preview", "pose_sheet.py"), "--", hero] + clips + [
           "--data", root, "--out", out, "--frames", frames, "--views", views, "--cols", "4", "--width", "2000"]
    sys.stderr.write("running: %s\n" % " ".join(cmd))
    return subprocess.call(cmd)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

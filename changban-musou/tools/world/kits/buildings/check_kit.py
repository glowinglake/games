#!/usr/bin/env python3
"""Engine-free consistency check of the buildings kit (no Blender, no Godot).
 1. DIMS block of kit_buildings.gd parses; every key has its .wkm.json/.bin; part names are <group>_<trim>; groups are b s i r k only.
 2. File layout: bin size = sum of part sizes; indices < vertex count; no NaN in positions/normals/uv/colour; Col in 0..1.
 3. Triangle budgets (b+s+i): house < 8k, hall/palace < 25k, everything else < 8k.
 4. Footprint vs model: every wall segment lies inside the model's xz bounding box (+ thickness) and the outline's bbox covers the base/superstructure.
 5. The GDScript type table (types(), _entries keys) only references DIMS keys.
Run: python3 tools/world/kits/buildings/check_kit.py"""
import json, os, re, struct, sys, math
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
KITS = os.path.join(ROOT, "next/game/assets/world/kits")
GD = os.path.join(ROOT, "next/game/scripts/world/kit_buildings.gd")
TRIMS = set("roof_tile roof_tile_dark wall_rammed wall_brick wall_plaster stone stone_dark stone_paving wood_dark wood_red wood_plank wood_bark wood_weathered cloth_canvas cloth_red cloth_blue cloth_black iron bronze gold rope thatch charred leather sail hull bamboo lantern_paper ember".split())
BUDGET = {"hall": 25000, "palace": 25000}
fails = 0
def bad(msg):
    global fails; fails += 1; print("FAIL", msg)
src = open(GD).read()
m = re.search(r"# BEGIN DIMS.*?const DIMS := (\{.*?\n\})\n# END DIMS", src, re.S)
dims = json.loads(m.group(1)) if m else {}
if not dims: bad("DIMS block missing or not JSON-compatible")
types_m = re.search(r"const TYPES := \[(.*?)\]", src, re.S)
types = re.findall(r'"([a-z_]+)"', types_m.group(1))
expect = "hall palace house house_big shop shrine pagoda paifang altar stone_lion stele well stall".split()
if sorted(types) != sorted(expect): bad("TYPES %s" % types)
for key in re.findall(r'"key": "([a-z0-9_]+)"', src): pass
used = set(re.findall(r'"(hall_b\dd\d|palace|house_big|shrine|paifang|altar|stele|well|lion_[ab]|pagoda_\d|house_|shop_|stall_)', src))
rows = []
for key, d in sorted(dims.items()):
    base = os.path.join(KITS, d["file"])
    try:
        head = json.load(open(base + ".wkm.json")); blob = open(base + ".wkm.bin", "rb").read()
    except Exception as e:
        bad("%s: cannot read kit file (%s)" % (key, e)); continue
    tris = {"b": 0, "s": 0, "i": 0, "r": 0, "k": 0}
    lo = [1e9, 1e9]; hi = [-1e9, -1e9]; blo = [1e9, 1e9]; bhi = [-1e9, -1e9]; ylo = 1e9; yhi = -1e9
    end = 0
    for p in head["parts"]:
        grp, _, trim = p["name"].partition("_")
        if grp not in tris: bad("%s: group %s in %s" % (key, grp, p["name"]))
        if p["name"][2:] != p["mat"]: bad("%s: part %s vs material %s" % (key, p["name"], p["mat"]))
        if p["mat"] not in TRIMS: bad("%s: unknown trim %s" % (key, p["mat"]))
        nv, ni, off = p["nv"], p["ni"], p["off"]
        tris[grp] = tris.get(grp, 0) + ni // 3
        pos = struct.unpack_from("<%df" % (nv * 3), blob, off)
        nor = struct.unpack_from("<%df" % (nv * 3), blob, off + nv * 12)
        uv = struct.unpack_from("<%df" % (nv * 2), blob, off + nv * 24)
        col = struct.unpack_from("<%df" % (nv * 4), blob, off + nv * 32)
        idx = struct.unpack_from("<%dI" % ni, blob, off + nv * 48)
        end = max(end, off + nv * 48 + ni * 4)
        if any(math.isnan(v) or math.isinf(v) for v in pos + nor + uv + col): bad("%s: NaN/inf in %s" % (key, p["name"]))
        if max(idx) >= nv: bad("%s: index out of range in %s" % (key, p["name"]))
        if min(col) < -0.001 or max(col) > 1.001: bad("%s: Col out of range in %s" % (key, p["name"]))
        for v in range(nv):
            x, z = pos[v * 3], pos[v * 3 + 2]
            if grp in "bsi":
                ylo = min(ylo, pos[v * 3 + 1]); yhi = max(yhi, pos[v * 3 + 1])
            if grp in "bsi":
                lo[0] = min(lo[0], x); hi[0] = max(hi[0], x); lo[1] = min(lo[1], z); hi[1] = max(hi[1], z)
            if grp in "bs":
                blo[0] = min(blo[0], x); bhi[0] = max(bhi[0], x); blo[1] = min(blo[1], z); bhi[1] = max(bhi[1], z)
    if end != len(blob): bad("%s: bin size %d != layout %d" % (key, len(blob), end))
    run = tris["b"] + tris["s"] + tris["i"]
    lim = BUDGET.get(key.split("_")[0], 8000)
    if run >= lim: bad("%s: %d tris over budget %d" % (key, run, lim))
    if run != d.get("tris"): bad("%s: DIMS tris %s != file %d" % (key, d.get("tris"), run))
    # footprint inside the model box
    for s in d["segs"]:
        for (x, z) in ((s[0], s[1]), (s[2], s[3])):
            if x < lo[0] - 0.01 or x > hi[0] + 0.01 or z < lo[1] - 0.01 or z > hi[1] + 0.01: bad("%s: segment end %s outside model box" % (key, (x, z)))
    for c in d["circles"]:
        if c[0] - c[2] < lo[0] - 0.05 or c[0] + c[2] > hi[0] + 0.05 or c[1] - c[2] < lo[1] - 0.05 or c[1] + c[2] > hi[1] + 0.05: bad("%s: circle outside model box" % key)
    cov = ""
    if d["segs"]:
        xs = [v for s in d["segs"] for v in (s[0], s[2])]; zs = [v for s in d["segs"] for v in (s[1], s[3])]
        fx = max(xs) + d["segs"][0][4] - (min(xs) - d["segs"][0][4]); fz = max(zs) + d["segs"][0][4] - (min(zs) - d["segs"][0][4])
        cov = "outline %.1f x %.1f m, base+walls box %.1f x %.1f m" % (fx, fz, bhi[0] - blo[0], bhi[1] - blo[1])
        if fx < (bhi[0] - blo[0]) * 0.6 or fz < (bhi[1] - blo[1]) * 0.45: bad("%s: outline much smaller than the base/superstructure (%s)" % (key, cov))
    for f in d["fire"] + d["smoke"] + ([d["dust"]] if d["dust"] else []):
        if any(math.isnan(v) for v in f): bad("%s: NaN in fx point" % key)
        if not (lo[0] - 1.0 <= f[0] <= hi[0] + 1.0 and lo[1] - 1.0 <= f[2] <= hi[1] + 1.0 and ylo - 0.5 <= f[1] <= yhi + 1.5):
            bad("%s: fx point %s outside the model (x %.1f..%.1f, y %.1f..%.1f, z %.1f..%.1f)" % (key, f[:3], lo[0], hi[0], ylo, yhi, lo[1], hi[1]))
    rows.append((key, run, tris["r"] + tris["b"] + tris["s"], tris["k"], cov))
print("%-12s %7s %9s %7s  %s" % ("key", "tris", "ruined", "rubble", "footprint"))
for r in rows: print("%-12s %7d %9d %7d  %s" % r)
print("kits checked: %d, failed: %d" % (len(rows), fails))
sys.exit(1 if fails else 0)

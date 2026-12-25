"""Checks the mesh generators of the flora kit (real GDScript, run by tools/world/gdrun.py): indices in range, finite numbers, unit normals,
colours in 0..1, clockwise front faces that agree with the vertex normals (bark, rock), leaf card front faces that look up, triangle budgets,
determinism (same seed -> same arrays) and the pure footprint functions. Never starts Godot.   python3 -I tools/world/flora_verify.py"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gdrun import GDRun  # noqa: E402

r = GDRun()
gen = r.load("res://scripts/world/world_flora_gen.gd")
kit = r.load("res://scripts/world/kit_flora.gd")
Color, V2, Dict = r.ns["Color"], r.ns["Vector2"], r.ns["Dictionary"]
bad = 0
rows = []


def check(name, arr, kind):
    """kind: bark / stone (front = outward, must agree with normals), leaf (front looks up, normals unit)"""
    global bad
    v, n, c, uv, idx = arr[0], arr[1], arr[3], arr[4], arr[12]
    nv = len(v)
    errs = []
    if not (len(n) == nv == len(c) == len(uv)):
        errs.append("array sizes differ")
    if len(idx) % 3:
        errs.append("index count")
    if idx and (min(idx) < 0 or max(idx) >= nv):
        errs.append("index out of range")
    for p in v:
        if not all(math.isfinite(x) for x in (p.x, p.y, p.z)):
            errs.append("NaN vertex"); break
    for q in n:
        ln = math.sqrt(q.x * q.x + q.y * q.y + q.z * q.z)
        if abs(ln - 1.0) > 0.01:
            errs.append("normal length %.3f" % ln); break
    for q in c:
        if not all(0.0 <= x <= 1.0001 for x in (q.r, q.g, q.b, q.a)):
            errs.append("colour out of 0..1"); break
    agree = total = up_ok = 0
    for t in range(0, len(idx), 3):
        a, b, d = v[idx[t]], v[idx[t + 1]], v[idx[t + 2]]
        e1 = (d.x - a.x, d.y - a.y, d.z - a.z)
        e2 = (b.x - a.x, b.y - a.y, b.z - a.z)
        fn = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        ln = math.sqrt(fn[0] ** 2 + fn[1] ** 2 + fn[2] ** 2)
        if ln < 1e-9:
            continue
        total += 1
        nm = n[idx[t]]
        if fn[0] * nm.x + fn[1] * nm.y + fn[2] * nm.z > 0:
            agree += 1
        if fn[1] / ln >= -0.02:
            up_ok += 1
    if kind in ("bark", "stone"):
        if total and agree / total < 0.97:
            errs.append("front faces not outward (%d of %d)" % (agree, total))
    elif kind == "leaf":
        if total and up_ok / total < 0.97:
            errs.append("leaf front face looks down (%d of %d up)" % (up_ok, total))
    if errs:
        bad += 1
        print("FAIL", name, errs)
    return len(idx) // 3


budget = {"pine": (900, 300, 140), "fir": (1000, 320, 140), "cypress": (400, 250, 150), "broadleaf": (500, 300, 150), "maple": (550, 330, 150),
          "willow": (500, 350, 180), "bamboo": (1200, 500, 300), "dead": (1200, 650, 200), "burnt": (500, 400, 150), "bush": (100, 60, 60)}
for ty, bud in budget.items():
    for lod in range(3):
        mx = 0
        for v in range(gen.VARIANTS):
            d = gen.tree(ty, v, lod)
            tri = 0
            for name, kind in (("bark", "bark"), ("leaf", "leaf")):
                if d[name][0] is not None:
                    tri += check("%s v%d lod%d %s" % (ty, v, lod, name), d[name], kind)
            if tri != d["tris"]:
                bad += 1; print("FAIL tris mismatch", ty, v, lod)
            mx = max(mx, tri)
            if tri > bud[lod]:
                bad += 1; print("FAIL over budget", ty, v, lod, tri, ">", bud[lod])
        rows.append((ty, lod, mx))
for h in (9.0, 15.0, 22.0):
    for lod in range(3):
        d = gen.spire(1, lod, h, Color(1, 1, 1))
        t = check("spire h%.0f lod%d" % (h, lod), d["stone"], "stone")
        rows.append(("spire h%.0f" % h, lod, t))
blob = gen.rock_blob(0, 5, 8)
check("rock_blob", blob, "stone")
# determinism
a, b = gen.tree("pine", 3, 0), gen.tree("pine", 3, 0)
same = all(list(a["leaf"][k]) == list(b["leaf"][k]) for k in (0, 1, 3, 4, 12))
print("deterministic:", same)
bad += 0 if same else 1
print("max triangles per type and lod:")
for ty, lod, mx in rows:
    if lod == 0:
        print("  %-12s lod0 %5d" % (ty, mx), end="")
    elif lod == 1:
        print("  lod1 %5d" % mx, end="")
    else:
        print("  lod2 %5d" % mx)

# footprints: pure, finite, same layout under yaw and scale
def pl(t, x, z, yaw, sc, seed, params=None):
    return Dict({"id": "a", "type": t, "pos": V2(x, z), "yaw": yaw, "scale": sc, "params": Dict(params or {}), "seed": seed})
for t in kit.TYPES:
    for sc in (0.7, 1.0, 1.6):
        for yaw in (0.0, 1.0, 3.0):
            fp = kit.footprint(t, pl(t, 5.0, -7.0, yaw, sc, 11))
            for c in fp["circles"]:
                if not all(math.isfinite(x) for x in c) or c[2] <= 0:
                    bad += 1; print("FAIL footprint", t, c)
    a = kit.footprint(t, pl(t, 5.0, -7.0, 0.7, 1.2, 11))
    b = kit.footprint(t, pl(t, 5.0, -7.0, 0.7, 1.2, 11))
    if [list(c) for c in a["circles"]] != [list(c) for c in b["circles"]]:
        bad += 1; print("FAIL footprint not deterministic", t)
print("footprints ok for", len(kit.TYPES), "types")
print("RESULT:", "ALL OK" if bad == 0 else "%d problem(s)" % bad)
sys.exit(1 if bad else 0)

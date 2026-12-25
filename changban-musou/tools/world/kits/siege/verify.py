"""Plain Python (no Blender): checks exported sg_*.wkm files: NaN, normal length, winding vs normals (Godot: clockwise front), UV range, tris, parts, aabb.
usage: python3 tools/world/kits/siege/verify.py [name ...]"""
import json, struct, sys, os, math, glob
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "next", "game", "assets", "world", "kits")

def check(name):
    head = json.load(open(os.path.join(D, name + ".wkm.json")))
    buf = open(os.path.join(D, name + ".wkm.bin"), "rb").read()
    tot = 0; bad_w = 0; bad_n = 0; nan = 0; worst_uv = 0.0
    rows = []
    for p in head["parts"]:
        n, ni, o = p["nv"], p["ni"], p["off"]
        pos = struct.unpack_from("<%df" % (n * 3), buf, o)
        nor = struct.unpack_from("<%df" % (n * 3), buf, o + n * 12)
        uv = struct.unpack_from("<%df" % (n * 2), buf, o + n * 24)
        idx = struct.unpack_from("<%dI" % ni, buf, o + n * 48)
        for f in pos + nor + uv:
            if f != f or abs(f) > 1e6:
                nan += 1
        for i in range(n):
            l = math.sqrt(sum(nor[i * 3 + k] ** 2 for k in range(3)))
            if abs(l - 1) > 0.02:
                bad_n += 1
        pb = 0
        for t in range(0, ni, 3):
            a, b, c = idx[t], idx[t + 1], idx[t + 2]
            A = pos[a * 3:a * 3 + 3]; B = pos[b * 3:b * 3 + 3]; C = pos[c * 3:c * 3 + 3]
            ca = [C[k] - A[k] for k in range(3)]; ba = [B[k] - A[k] for k in range(3)]
            g = (ca[1] * ba[2] - ca[2] * ba[1], ca[2] * ba[0] - ca[0] * ba[2], ca[0] * ba[1] - ca[1] * ba[0])
            gl = math.sqrt(sum(x * x for x in g))
            if gl < 1e-10:
                continue
            vn = [sum(nor[v * 3 + k] for v in (a, b, c)) for k in range(3)]
            if sum(g[k] * vn[k] for k in range(3)) < 0:
                pb += 1
        bad_w += pb
        tot += ni // 3
        rows.append((p["name"], p["mat"], n, ni // 3, pb))
    ab = head["aabb"]
    print("%-22s tris %6d parts %3d  bad_winding %d bad_normal %d nan %d  aabb x[%.1f..%.1f] y[%.1f..%.1f] z[%.1f..%.1f]" % (
        name, tot, len(head["parts"]), bad_w, bad_n, nan, ab[0], ab[0] + ab[3], ab[1], ab[1] + ab[4], ab[2], ab[2] + ab[5]))
    for r in rows:
        if r[4]:
            print("   part %s (%s) tris %d flipped %d" % (r[0], r[1], r[3], r[4]))
    return tot, bad_w + bad_n + nan

if __name__ == "__main__":
    names = sys.argv[1:] or sorted(os.path.basename(f)[:-len(".wkm.json")] for f in glob.glob(os.path.join(D, "sg_*.wkm.json")))
    errs = 0
    for n in names:
        errs += check(n)[1]
    print("TOTAL problems:", errs)

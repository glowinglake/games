"""Renders the flora meshes that the REAL GDScript generators (next/game/scripts/world/world_flora_gen.gd, run by tools/world/gdrun.py
with the project's own transpiler, never Godot) make, with the card textures, in Blender (Eevee). LOOK at the result.

  python3 -I tools/world/flora_view.py out.png SPEC [SPEC ...] [--size WxH] [--az DEG] [--el DEG] [--dist M] [--sun ELEV]
  SPEC  type:variants[@lod]   e.g.  pine:0-3   maple:0,1,2@1   rock_spire:0-2   willow:0   bush:0-2   all:0   (all = every tree type, one variant)
        options per spec after '+': color=red|orange|gold|dry   snow=1   ember=1   height=15 (spire)
Writes out.png and prints triangle counts. A 1.8 m figure stands beside the first object for scale.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from gdrun import GDRun  # noqa: E402

TREE_TYPES = ["pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead", "burnt", "bush"]


def arrays_to_json(arr):
    # Mesh.ARRAY_VERTEX 0, NORMAL 1, TEX_UV 4, COLOR 3, INDEX 12
    v, n, c, uv, idx = arr[0], arr[1], arr[3], arr[4], arr[12]
    return {
        "v": [[p.x, p.y, p.z] for p in v], "n": [[p.x, p.y, p.z] for p in n],
        "uv": [[p.x, p.y] for p in uv], "c": [[q.r, q.g, q.b, q.a] for q in c], "i": [int(i) for i in idx],
    }


def parse_spec(s):
    opts = {}
    if "+" in s:
        s, o = s.split("+", 1)
        for kv in o.split("+"):
            k, _, v = kv.partition("=")
            opts[k] = v
    lod = 0
    if "@" in s:
        s, l = s.split("@")
        lod = int(l)
    t, _, vs = s.partition(":")
    variants = []
    for part in (vs or "0").split(","):
        if "-" in part:
            a, b = part.split("-")
            variants += list(range(int(a), int(b) + 1))
        else:
            variants.append(int(part))
    return t, variants, lod, opts


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        return 1
    out = args[0]
    size, az, el, dist, sun = "1500x640", 25.0, 14.0, 0.0, 28.0
    specs = []
    i = 1
    while i < len(args):
        if args[i] == "--size":
            size = args[i + 1]; i += 2
        elif args[i] == "--az":
            az = float(args[i + 1]); i += 2
        elif args[i] == "--el":
            el = float(args[i + 1]); i += 2
        elif args[i] == "--dist":
            dist = float(args[i + 1]); i += 2
        elif args[i] == "--sun":
            sun = float(args[i + 1]); i += 2
        else:
            specs.append(args[i]); i += 1
    r = GDRun()
    gen = r.load("res://scripts/world/world_flora_gen.gd")
    kit = r.load("res://scripts/world/kit_flora.gd")
    Color = r.ns["Color"]
    objs = []
    x = 0.0
    total = 0
    for sp in specs:
        t, variants, lod, opts = parse_spec(sp)
        types = TREE_TYPES if t == "all" else [t]
        for ty in types:
            for v in variants:
                o = {"type": ty, "variant": v, "lod": lod, "surfaces": [], "x": 0.0}
                if ty == "rock_spire":
                    h = float(opts.get("height", 14.0))
                    d = gen.spire(v, lod, h, Color(1, 1, 1))
                    o["surfaces"].append(dict(arrays_to_json(d["stone"]), mat="stone"))
                    o["w"] = d["radius"] * 2.0 + 3.5
                    o["h"] = h
                    tris = d["tris"]
                elif ty == "crops":
                    # Python mirror of KitFlora._crops (crossed quads of WorldFlora.card_mesh on a row grid): a look test of the card tiles only
                    import math, random
                    rnd = random.Random(7 + v)
                    kind = [0, 1, 2][v % 3]
                    hgt = [0.85, 0.7, 1.35][kind]
                    pv, pn, puv, pc, pi = [], [], [], [], []
                    W_, D_ = 12.0, 8.0
                    for rr in range(int(D_ / 0.6)):
                        for cc in range(int(W_ / 0.85)):
                            x0 = -W_ / 2 + (cc + 0.5) * 0.85 + rnd.uniform(-0.12, 0.12)
                            z0 = -D_ / 2 + (rr + 0.5) * 0.6 + rnd.uniform(-0.1, 0.1)
                            sc = rnd.uniform(0.85, 1.2)
                            for q in range(2):
                                a = q * math.pi / 2 + rnd.uniform(-0.12, 0.12) * (1 if q == 0 else 0)
                                dx, dz = math.cos(a), math.sin(a)
                                k0 = len(pv)
                                for rowi in range(2):
                                    t = float(rowi)
                                    for sidx in range(2):
                                        sx = -0.5 + sidx
                                        pv.append([x0 + dx * sx * sc, t * hgt * sc, z0 + dz * sx * sc])
                                        pn.append([-dz, 0, dx])
                                        puv.append([float(sidx), 1.0 - t])
                                        pc.append([t, 0, 0, 1])
                                pi += [k0, k0 + 1, k0 + 2, k0 + 1, k0 + 3, k0 + 2]
                    o["surfaces"].append({"v": pv, "n": pn, "uv": puv, "c": pc, "i": pi, "mat": "crop", "tile": kind})
                    o["w"] = W_ + 1.0
                    o["h"] = 3.0
                    tris = len(pi) // 3
                elif ty == "rock_blob":
                    o["surfaces"].append(dict(arrays_to_json(gen.rock_blob(v, 5, 8)), mat="rock"))
                    o["w"] = 4.0
                    o["h"] = 1.5
                    tris = len(o["surfaces"][0]["i"]) // 3
                else:
                    kind = "pine" if ty == "pine_snow" else ty
                    d = gen.tree(kind, v, lod)
                    st = dict(kit.STYLE[ty])
                    color = opts.get("color", "")
                    if color in ("red", "orange", "gold") and ty == "maple":
                        mc = str(kit.MAPLE_COLORS[color])
                        st["a"] = st["b"] = st["c"] = mc
                    if color == "dry":
                        for k in ("dark", "a", "b", "c"):
                            st[k] = str(kit.DRY[k])
                    snow = 1.0 if (ty == "pine_snow" or opts.get("snow") == "1") else 0.0
                    for name in ("bark", "leaf"):
                        arr = d[name]
                        if arr[0] is None:
                            continue
                        s = arrays_to_json(arr)
                        s["mat"] = name
                        s["style"] = {k: (st[k] if not isinstance(st[k], (int, float)) else float(st[k])) for k in st}
                        s["style"]["type"] = ty
                        s["snow"] = snow
                        s["ember"] = float(opts.get("ember", 0.0)) if ty == "burnt" else 0.0
                        o["surfaces"].append(s)
                    o["w"] = max(d["crown"] * 2.0 + 2.5, 3.0)
                    o["h"] = d["height"]
                    tris = d["tris"]
                o["tris"] = tris
                total += tris
                print("%-10s v%d lod%d  %5d tris  h %.1f  w %.1f" % (ty, v, lod, tris, o["h"], o["w"]))
                objs.append(o)
    cur = 0.0
    for o in objs:
        o["x"] = cur + o["w"] * 0.5
        cur += o["w"] + 1.0
    # centre the row on x = 0
    for o in objs:
        o["x"] -= cur * 0.5
    data = {"objs": objs, "size": size, "az": az, "el": el, "dist": dist, "sun": sun, "width": cur, "height": max(o["h"] for o in objs),
            "tex": os.path.join(ROOT, "next", "game", "assets", "world", "tex"), "trim": os.path.join(ROOT, "next", "game", "assets", "world", "trim")}
    tmp = tempfile.mkdtemp(prefix="flora_view_")
    jp = os.path.join(tmp, "data.json")
    json.dump(data, open(jp, "w"))
    cmd = [os.path.join(ROOT, "tools", "slot.sh"), "blender", "--background", "--factory-startup", "--python", os.path.join(HERE, "flora_blender.py"), "--", jp, os.path.abspath(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    tail = [l for l in (res.stdout + res.stderr).splitlines() if "Error" in l or "Traceback" in l or "FLORA" in l or "rror" in l]
    print("\n".join(tail[-12:]))
    print("total tris", total, "->", out)
    return 0 if os.path.exists(out) else 2


if __name__ == "__main__":
    sys.exit(main())

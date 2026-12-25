"""Weapon factory: reads data/weapons/<id>.json (the "model" block) and writes assets/weapons/<id>.bin/.json (+ <id>_l for dual weapons).

    tools/slot.sh blender --background --factory-startup --python tools/blend/weapon_factory.py -- <weapon id> [<weapon id> ...]
        [--data next/game/data] [--out next/game/assets/weapons] [--model-json '<json>'] [--no-ao] [--list] [--static-tassels]

--model-json takes either a model block or a whole weapon json ({"id":..,"dual":..,"model":{..}}); <weapon id> then only names the output.
Every option is documented in docs/factory/WEAPONS.md.  Geometry code is in tools/blend/factory/weapons/.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import numpy as np
from factory import export, materials
from factory.weapons import registry, mats
from factory.weapons.core import Ctx, merge, Opts, EA


def parse(argv):
    a = argv[argv.index("--") + 1:] if "--" in argv else []
    o = {"id": None, "data": os.path.join(REPO, "next", "game", "data"), "out": os.path.join(REPO, "next", "game", "assets", "weapons"),
         "model": None, "ao": True, "static": False, "list": False, "tag": None, "presets": False, "all": False, "only": None, "ids": []}
    i = 0
    while i < len(a):
        x = a[i]
        if x == "--data": o["data"] = a[i + 1]; i += 2
        elif x == "--out": o["out"] = a[i + 1]; i += 2
        elif x == "--model-json": o["model"] = a[i + 1]; i += 2
        elif x == "--no-ao": o["ao"] = False; i += 1
        elif x == "--static-tassels": o["static"] = True; i += 1
        elif x == "--list": o["list"] = True; i += 1
        elif x == "--list-presets": o["presets"] = True; i += 1
        elif x == "--all-presets": o["all"] = True; i += 1
        elif x == "--only": o["only"] = a[i + 1]; i += 2
        else:
            o["ids"].append(x); o["id"] = o["id"] or x; i += 1
    return o


def leaf_paths(d, prefix=""):
    out = []
    for k, v in d.items():
        p = prefix + k
        if isinstance(v, dict): out += leaf_paths(v, p + ".")
        else: out.append(p)
    return out


def build_one(model, name, out, left, opt, types):
    import bpy
    t0 = time.time()
    ctx = Ctx(model, mirror=left)
    kind = ctx.o("type", None)
    if kind not in types: raise SystemExit(f"unknown weapon type '{kind}'. Known: {sorted(types)}")
    ctx.static_tassels = opt["static"]
    types[kind](ctx)
    ctx.o("dual", False); ctx.o("left", None); ctx.o("preset", None); ctx.o("tier_ornament", None); ctx.o("tier_min", None); ctx.o("tier_roles", None); ctx.o("materials", None); ctx.o("colors", None); ctx.o("doc", None)
    b = ctx.b
    if not b.FS: raise SystemExit("empty weapon")
    # geometry extent along the shaft (Godot z = -blender y)
    V = np.array(b.VS); zs = -V[:, 1]
    # materials
    colors = model.get("colors", {}) or {}; mover = model.get("materials", {}) or {}
    descs = {}; roles = {}
    tr = {**mats.TIER_ROLE_DEFAULT, **(model.get("tier_roles", {}) or {})}
    for m in b.MATS:
        role = mats.ALIASES.get(m, m)
        if role not in mats.ROLES: raise SystemExit(f"unknown material role '{m}'")
        descs[m] = mats.descriptor(role, colors, mover.get(m))
        roles[m] = tr.get(m, "none")
    for o_ in list(bpy.data.objects): bpy.data.objects.remove(o_, do_unlink=True)      # fresh scene: material names must stay exact
    for m_ in list(bpy.data.meshes): bpy.data.meshes.remove(m_)
    for m_ in list(bpy.data.materials): bpy.data.materials.remove(m_)
    ob = b.to_blender(name)
    t1 = time.time()
    if opt["ao"]: export.bake_ao(ob, samples=40, distance=0.12)
    else:
        import bpy as _b
        _b.context.view_layer.objects.active = ob
        ob.data.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    t2 = time.time()
    tips = {"base": ctx.G(ctx.tips[0]), "tip": ctx.G(ctx.tips[1])} if ctx.tips else {"base": [0, 0, 0], "tip": [0, 0, float(zs.max())]}
    head = {"kind": kind, "weapon": True, "tips": tips, "sockets": ctx.sockets, "length": round(float(zs.max() - zs.min()), 4),
            "reach_default": round(float(ctx.info.get("reach", 0.2)) * ctx.scale, 4), "two_hand": bool(ctx.info.get("two_hand", False)),
            "grip_radius": round(float(ctx.info.get("grip_r", 0.0145)) * ctx.scale, 4), "left": bool(left),
            "tier_roles": roles, "materials": descs}
    if ctx.cloth: head["cloth"] = ctx.cloth
    tm = {k: int(v) for k, v in (model.get("tier_min", {}) or {}).items() if k in descs}
    if tm: head["tier_min"] = tm
    for k in ("fire_dir", "hit_center", "hit_radius"): 
        if k in ctx.info: head[k] = ctx.info[k]
    os.makedirs(out, exist_ok=True)
    h = export.write_mesh(ob, os.path.join(out, name), b, head, uv_set=lambda n: 2)
    bad = [sf["mat"] for sf in h["surfaces"] if sf["mat"] not in descs]
    if bad: raise SystemExit(f"surface names {bad} have no material descriptor")
    # checks: re-read the written file and look for degenerate triangles, NaNs and a wrong header
    warn = []
    raw = open(os.path.join(out, name + ".bin"), "rb").read()
    deg = 0; nanv = 0
    for sf in h["surfaces"]:
        v = sf["verts"]; off = sf["off"]
        P_ = np.frombuffer(raw, "<f4", v * 3, off).reshape(v, 3); N_ = np.frombuffer(raw, "<f4", v * 3, off + v * 12).reshape(v, 3)
        ix = np.frombuffer(raw, "<i4", sf["tris"] * 3, off + v * 72).reshape(-1, 3)
        ar = np.linalg.norm(np.cross(P_[ix[:, 1]] - P_[ix[:, 0]], P_[ix[:, 2]] - P_[ix[:, 0]]), axis=1)
        deg += int(((ix[:, 0] == ix[:, 1]) | (ix[:, 1] == ix[:, 2]) | (ix[:, 0] == ix[:, 2]) | (ar < 1e-12)).sum())
        nanv += int(np.isnan(P_).any() or np.isnan(N_).any())
    if deg: warn.append(f"{deg} degenerate triangles")
    if nanv: warn.append("NaN in positions or normals")
    for a0, a1, r in ctx.zones:
        pass
    if not (0.012 <= head["grip_radius"] <= 0.0181): warn.append(f"grip radius {head['grip_radius']} outside 0.012-0.018")
    if h["tris"] > 12000: warn.append(f"{h['tris']} triangles (> 12000)")
    bpy.data.objects.remove(ob, do_unlink=True)
    for m_ in list(bpy.data.meshes): bpy.data.meshes.remove(m_)
    for m_ in list(bpy.data.materials): bpy.data.materials.remove(m_)
    print("WEAPON", name, "type", kind, "tris", h["tris"], "length", head["length"], "reach", head["reach_default"], "build %.1fs ao %.1fs write %.1fs" % (t1 - t0, t2 - t1, time.time() - t2))
    for w in warn: print("WARN", name, w)
    return ctx


def run_one(wid, data, opt, types):
    whole = data if "model" in data else {"model": data, "dual": data.get("dual", False)}
    model = dict(whole["model"])
    if "preset" in model:
        from factory.weapons import presets
        if model["preset"] not in presets.PRESETS: raise SystemExit(f"unknown preset '{model['preset']}'. Known: {presets.names()}")
        model = merge(presets.PRESETS[model["preset"]], {k: v for k, v in model.items() if k != "preset"})
        model["preset"] = whole["model"]["preset"]
    dual = bool(whole.get("dual", model.get("dual", False)))
    ctx_r = build_one(model, wid, opt["out"], False, opt, types)
    SKIP = ("colors", "materials", "tier_roles", "tier_min", "left", "preset", "doc", "dual", "tier_ornament")
    unused = [u for u in ctx_r.o.unused() if u.split(".")[0].split("[")[0] not in SKIP and not u.startswith("_")]
    if "length" in whole and ctx_r.info.get("a_max") is not None:
        pass
    if dual:
        ml = merge({k: v for k, v in model.items() if k != "left"}, model.get("left", {}) or {})
        ctx_l = build_one(ml, wid + "_l", opt["out"], True, opt, types)
        unused += ["left." + p for p in leaf_paths(model.get("left", {}) or {}) if p not in ctx_l.o.seen and p.split(".")[0] not in SKIP]
    for u in unused: print("WARN", wid, "unused option", u)


def main():
    opt = parse(sys.argv)
    types = registry()
    if opt["list"]:
        print("TYPES", " ".join(sorted(types))); return
    if opt["presets"]:
        from factory.weapons import presets
        print("PRESETS", " ".join(presets.names())); return
    if opt["all"]:
        from factory.weapons import presets
        for nm in presets.names():
            if opt["only"] and opt["only"] not in nm: continue
            run_one(nm, {"model": {"preset": nm}}, opt, types)
        return
    for wid in (opt["ids"] or ["model"]):
        if opt["model"]:
            data = json.loads(opt["model"])
        else:
            data = json.load(open(os.path.join(opt["data"], "weapons", wid + ".json")))
        run_one(wid, data, opt, types)


main()

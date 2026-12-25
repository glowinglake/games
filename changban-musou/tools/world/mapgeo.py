"""mapgeo: shared geometry of the maps tools (bake_maps.py, map_preview.py, check_map.py). Pure Python + numpy, no engine.

Reads a campaign JSON, a maps_demo JSON or a bare map block and turns it into numbers:
  - Catmull-Rom smoothing, river ribbons, lake / marsh / sea shapes, roads, terrain features
  - exact Python ports of the kit footprints (KitBuildings DIMS table is PARSED from kit_buildings.gd; KitWalls and KitSiege are ported line by line)
  - an approximate port of the flora table and of scatter (random positions: the engine draws its own, so those dots are marked approximate)
  - compute_obstacles(map): the same dictionary as WorldObstacles.compute (docs/MAP_KIT.md section 13) plus an "items" list for drawing.
Units: metres, [x, z]; JSON angles in degrees, internal angles in radians. +Y up is not used here (flat map).
"""
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "next", "game")
KITS_DIR = os.path.join(GAME, "scripts", "world")
THEMES_PATH = os.path.join(GAME, "assets", "world", "themes.json")
CAMPAIGN_DIR = os.path.join(GAME, "data", "campaigns")
DEMO_DIR = os.path.join(GAME, "data", "maps_demo")
MAPS_OUT = os.path.join(GAME, "assets", "world", "maps")

HERO_SPEED = 7.0
TAU = math.tau


# ------------------------------------------------------------------------------------------------------------------ input
def load_json(path):
    with open(path) as f:
        return json.load(f)


def load_themes():
    return load_json(THEMES_PATH)


def theme_of(map_block, themes=None):
    themes = themes or load_themes()
    return themes.get(map_block.get("theme", "plains"), themes["plains"])


def split_input(obj, default_id="map"):
    """-> (map block, extras) for a campaign json, a maps_demo json ({"map","bases","start"}) or a bare map block."""
    if "map" in obj:
        return obj["map"], {"id": obj.get("id", default_id), "bases": obj.get("bases", []), "start": obj.get("start", {"pos": [0, 0], "yaw": 0})}
    return obj, {"id": default_id, "bases": [], "start": {"pos": [0, 0], "yaw": 0}}


def list_inputs():
    """Every campaign and every maps_demo file: [(id, path, kind)]."""
    out = []
    if os.path.isdir(CAMPAIGN_DIR):
        for fn in sorted(os.listdir(CAMPAIGN_DIR)):
            if fn.endswith(".json"):
                try:
                    d = load_json(os.path.join(CAMPAIGN_DIR, fn))
                except ValueError:
                    continue
                if "map" in d:
                    out.append((d.get("id", fn[:-5]), os.path.join(CAMPAIGN_DIR, fn), "campaign"))
    if os.path.isdir(DEMO_DIR):
        for fn in sorted(os.listdir(DEMO_DIR)):
            if fn.endswith(".json"):
                out.append((fn[:-5], os.path.join(DEMO_DIR, fn), "demo"))
    return out


def load_by_name(name):
    """name = campaign id, maps_demo name or a path -> (id, map, extras, path)."""
    if os.path.isfile(name):
        d = load_json(name)
        stem = os.path.splitext(os.path.basename(name))[0]
        m, ex = split_input(d, stem)
        if "id" not in d:
            ex["id"] = stem
        return ex["id"], m, ex, name
    for i, p, k in list_inputs():
        if i == name:
            d = load_json(p)
            m, ex = split_input(d, i)
            ex["id"] = i
            return i, m, ex, p
    raise SystemExit("unknown map: " + name)


# ------------------------------------------------------------------------------------------------------------------ basic geometry
def v2(a, default=(0.0, 0.0)):
    if a is None:
        return default
    try:
        return (float(a[0]), float(a[1]))
    except (TypeError, IndexError, ValueError):
        return default


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c + v[1] * s, -v[0] * s + v[1] * c)


def seg_dist(px, pz, x0, z0, x1, z1):
    dx, dz = x1 - x0, z1 - z0
    l2 = dx * dx + dz * dz
    if l2 < 1e-12:
        return math.hypot(px - x0, pz - z0)
    t = max(0.0, min(1.0, ((px - x0) * dx + (pz - z0) * dz) / l2))
    return math.hypot(px - (x0 + t * dx), pz - (z0 + t * dz))


def poly_contains(poly, x, z):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def catmull(pts, per=8):
    """Uniform Catmull-Rom through pts (ends reflected). Returns a list of (x, z). Same maths as bake_ground.py."""
    p = [np.array(q, np.float64) for q in pts]
    if len(p) < 2:
        return [tuple(q) for q in p]
    if len(p) == 2:
        return [tuple(p[0] + (p[1] - p[0]) * k / per) for k in range(per)] + [tuple(p[1])]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(per):
            t = k / per
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)))
    out.append(tuple(p[-2]))
    return out


def offset_line(line, d):
    a = np.array(line, np.float64)
    t = np.gradient(a, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    return a + n * d


def ribbon_poly(path, width, per=8):
    """Closed polygon of a river ribbon: Catmull-Rom centre line, +-width/2 along the normal."""
    c = catmull(path, per)
    left = offset_line(c, width / 2.0)
    right = offset_line(c, -width / 2.0)
    return [tuple(q) for q in left] + [tuple(q) for q in right[::-1]]


def polyline_len(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


# ------------------------------------------------------------------------------------------------------------------ rectangle and terrain
def walk_rect(m):
    w, d = m.get("size", [200, 160])
    return (-w / 2.0, -d / 2.0, w / 2.0, d / 2.0)


def cliff_lines(m):
    """Cliff features -> [(side, inset, height, line (x0,z0,x1,z1))] with the line where the wall segment stands."""
    x0, z0, x1, z1 = walk_rect(m)
    out = []
    for f in m.get("terrain", []):
        if f.get("type") != "cliffs":
            continue
        s = str(f.get("side", "w"))[:1]
        ins = float(f.get("inset", 0.0))
        sides = ["n", "s", "e", "w"] if s == "a" else [s]
        for sd in sides:
            if sd == "n":
                ln = (x0, z0 + ins, x1, z0 + ins)
            elif sd == "s":
                ln = (x0, z1 - ins, x1, z1 - ins)
            elif sd == "w":
                ln = (x0 + ins, z0, x0 + ins, z1)
            else:
                ln = (x1 - ins, z0, x1 - ins, z1)
            out.append((sd, ins, float(f.get("height", 30)), ln))
    return out


def blocked_bands(m):
    """Rectangles (x0, z0, x1, z1) of ground that lies beyond a cliff foot (not walkable)."""
    x0, z0, x1, z1 = walk_rect(m)
    out = []
    for sd, ins, _h, _ln in cliff_lines(m):
        if sd == "n":
            out.append((x0, z0, x1, z0 + ins))
        elif sd == "s":
            out.append((x0, z1 - ins, x1, z1))
        elif sd == "w":
            out.append((x0, z0, x0 + ins, z1))
        else:
            out.append((x1 - ins, z0, x1, z1))
    return out


def sea_sides(m):
    out = []
    for f in m.get("terrain", []):
        if f.get("type") == "sea":
            out.append(str(f.get("side", "s"))[:1])
    for w in m.get("water", []):
        if w.get("kind") == "sea":
            out.append(str(w.get("side", "s"))[:1])
    return out


def water_shapes(m, per=8):
    """[{kind, poly (list of (x,z)) or None, sea (side) or None, shallow, ways, path, width, flow, level, idx}]. River = Catmull-Rom ribbon."""
    out = []
    for i, w in enumerate(m.get("water", [])):
        k = w.get("kind", "river")
        sh = bool(w.get("shallow", False))
        d = {"kind": k, "shallow": sh, "ways": [list(map(float, q)) for q in w.get("ways", [])], "path": w.get("path"), "width": float(w.get("width", 0)),
             "flow": w.get("flow"), "level": w.get("level", -0.35), "idx": i, "poly": None, "sea": None, "id": w.get("id")}
        if k == "river" and w.get("path"):
            d["poly"] = ribbon_poly(w["path"], float(w.get("width", 10)), per)
        elif k in ("lake", "marsh") and w.get("poly"):
            d["poly"] = [v2(q) for q in w["poly"]]
        elif k == "sea":
            d["sea"] = str(w.get("side", "s"))[:1]
        if d["poly"] or d["sea"]:
            out.append(d)
    return out


def sea_rect(m, side, ext=400.0):
    x0, z0, x1, z1 = walk_rect(m)
    if side == "n":
        return (x0 - ext, z0 - ext, x1 + ext, z0)
    if side == "s":
        return (x0 - ext, z1, x1 + ext, z1 + ext)
    if side == "w":
        return (x0 - ext, z0 - ext, x0, z1 + ext)
    return (x1, z0 - ext, x1 + ext, z1 + ext)


# ------------------------------------------------------------------------------------------------------------------ KitBuildings (DIMS parsed from the .gd)
_DIMS_CACHE = {}


def bld_dims():
    if "b" not in _DIMS_CACHE:
        with open(os.path.join(KITS_DIR, "kit_buildings.gd")) as f:
            txt = f.read()
        mt = re.search(r"# BEGIN DIMS\n(.*?)# END DIMS", txt, re.S)
        body = mt.group(1)
        body = body[body.index(":=") + 2:]
        body = re.sub(r",\s*([}\]])", r"\1", body)
        _DIMS_CACHE["b"] = json.loads(body)
    return _DIMS_CACHE["b"]


BLD_TYPES = ["hall", "palace", "house", "house_big", "shop", "shrine", "pagoda", "paifang", "altar", "stone_lion", "stele", "well", "stall"]


def _new_fp():
    return {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}}


def _prm(p):
    d = p.get("params", {})
    return d if isinstance(d, dict) else {}


def _bld_variant(p, count):
    prm = _prm(p)
    if "variant" in prm:
        return int(prm["variant"]) % count
    sv = int(p.get("seed", 0))
    if sv == 0:
        x, z = p["pos"]
        sv = int(math.floor(x * 7.0)) * 31 + int(math.floor(z * 13.0)) * 17 + 101
    return sv % count


def _bld_entries(t, p):
    prm = _prm(p)
    if t == "hall":
        bays = 7 if int(prm.get("bays", 5)) >= 6 else 5
        depth = 4 if int(prm.get("depth", 3)) >= 4 else 3
        return [("hall_b%dd%d" % (bays, depth), (0.0, 0.0), 0.0)]
    if t in ("house", "shop", "stall"):
        return [(t + "_" + "abc"[_bld_variant(p, 3)], (0.0, 0.0), 0.0)]
    if t == "palace":
        return [("palace", (0.0, 0.0), 0.0)]
    if t in ("house_big", "shrine", "paifang", "altar", "stele", "well"):
        return [(t, (0.0, 0.0), 0.0)]
    if t == "pagoda":
        return [("pagoda_%d" % max(3, min(5, int(prm.get("tiers", 4)))), (0.0, 0.0), 0.0)]
    if t == "stone_lion":
        if prm.get("pair", False):
            gap = max(2.5, min(30.0, float(prm.get("gap", 6.0))))
            turn = math.pi * 0.5 if str(prm.get("face", "front")) == "in" else 0.0
            return [("lion_a", (-gap * 0.5, 0.0), turn), ("lion_b", (gap * 0.5, 0.0), -turn)]
        return [("lion_a", (0.0, 0.0), 0.0)]
    return []


def bld_footprint(t, p):
    out = _new_fp()
    dims = bld_dims()
    pos = p["pos"]
    yaw = p.get("yaw", 0.0)
    sc = float(p.get("scale", 1.0))
    breakable = []

    def world(lp, eoff, eyaw):
        r = rot(lp, eyaw)
        r = rot((r[0] + eoff[0], r[1] + eoff[1]), yaw)
        return (pos[0] + r[0] * sc, pos[1] + r[1] * sc)

    for key, eoff, eyaw in _bld_entries(t, p):
        d = dims.get(key)
        if not d:
            continue
        for s in d["segs"]:
            a = world((s[0], s[1]), eoff, eyaw)
            b = world((s[2], s[3]), eoff, eyaw)
            out["segments"].append([a[0], a[1], b[0], b[1], s[4] * sc])
            if int(d.get("brk", 0)) == 1:
                breakable.append(len(out["segments"]) - 1)
        for c in d["circles"]:
            cc = world((c[0], c[1]), eoff, eyaw)
            out["circles"].append([cc[0], cc[1], c[2] * sc])
    if breakable:
        out["breaks"][str(p.get("id", "")) or "all"] = breakable
    return out


# ------------------------------------------------------------------------------------------------------------------ KitWalls (port of kit_walls.gd)
WALL_STYLES = {
    "rammed": {"h": [5.0, 7.0, 9.0], "t": 3.0, "lim": [3.5, 12.0, 2.0, 4.5], "stairs": True},
    "brick": {"h": [6.0, 8.0, 10.0], "t": 3.2, "lim": [4.0, 13.0, 2.2, 4.8], "stairs": True},
    "stone": {"h": [4.5, 6.0, 8.0], "t": 2.6, "lim": [3.0, 10.0, 1.8, 4.0], "stairs": True},
    "palisade": {"h": [2.8, 3.6, 4.4], "t": 0.6, "lim": [2.2, 5.5, 0.6, 0.6], "stairs": False},
    "fence": {"h": [1.0, 1.4, 1.8], "t": 0.3, "lim": [0.8, 2.2, 0.3, 0.3], "stairs": False},
    "ruin": {"h": [3.2, 4.4, 5.6], "t": 3.0, "lim": [2.5, 7.0, 2.0, 4.5], "stairs": False},
}
GATES = {
    "great": {"w": 26.0, "d": 12.0, "p": 10.0, "bat": 0.9, "yd": 1.4, "hinge": 4.98},
    "town": {"w": 15.0, "d": 8.0, "p": 7.0, "bat": 0.6, "yd": 0.8, "hinge": 3.48},
    "small": {"w": 9.0, "d": 4.4, "p": 4.0, "bat": 0.3, "yd": 0.5, "hinge": 1.98},
    "postern": {"w": 5.2, "d": 3.4, "p": 2.5, "bat": 0.35, "yd": 0.3, "hinge": 1.23},
}
TOWERS = {"watchtower": {"base": 2.3}, "corner_tower": {"half": 3.6}, "beacon": {"half": 4.0}}
BRIDGES = {
    "bridge_stone": {"w": 6.0, "len": 24.0, "lmin": 14.0, "lmax": 40.0, "rail": 0.22, "railw": 0.4},
    "bridge_wood": {"w": 3.6, "len": 18.0, "lmin": 8.0, "lmax": 40.0, "rail": 0.14, "railw": 0.2},
}
WALL_LANDMARKS = ["watchtower", "corner_tower", "gate_tower", "beacon", "bridge_stone", "bridge_wood"]
STAIR_L = 12.0


def _norm(v):
    l = math.hypot(v[0], v[1])
    return (v[0] / l, v[1] / l) if l > 1e-12 else (0.0, 0.0)


def _rect_bands(c, u, v, hx, hz, rmax):
    out = []
    long_u = hx >= hz
    hs = hz if long_u else hx
    hl = hx if long_u else hz
    nb = max(1, int(math.ceil(hs / rmax)))
    r = hs / nb
    a_dir = u if long_u else v
    b_dir = v if long_u else u
    ext = max(0.0, hl - r)
    for k in range(nb):
        off = -hs + r * (2.0 * k + 1.0)
        m = (c[0] + b_dir[0] * off, c[1] + b_dir[1] * off)
        p0 = (m[0] - a_dir[0] * ext, m[1] - a_dir[1] * ext)
        p1 = (m[0] + a_dir[0] * ext, m[1] + a_dir[1] * ext)
        out.append([p0[0], p0[1], p1[0], p1[1], r])
    return out


def _gate_segments(d_, origin, d, opened, sc):
    segs, leaves = [], []
    w, dd, pp = d_["w"] * sc, d_["d"] * sc, d_["p"] * sc
    n = (-d[1], d[0])
    for sx in (-1.0, 1.0):
        xlo = pp / 2.0
        xhi = w / 2.0 - 0.3 * sc
        cx = sx * (xlo + xhi) / 2.0
        c = (origin[0] + d[0] * cx, origin[1] + d[1] * cx)
        segs += _rect_bands(c, d, n, (xhi - xlo) / 2.0, dd / 2.0 - 0.3 * sc, 1.5 * sc)
    if not opened:
        yd = d_["yd"] * sc
        hinge = d_["hinge"] * sc
        for sx in (-1.0, 1.0):
            a = (origin[0] + d[0] * (sx * hinge) + n[0] * -yd, origin[1] + d[1] * (sx * hinge) + n[1] * -yd)
            b = (origin[0] + d[0] * (sx * 0.2 * sc) + n[0] * -yd, origin[1] + d[1] * (sx * 0.2 * sc) + n[1] * -yd)
            segs.append([a[0], a[1], b[0], b[1], 0.5 * sc])
            leaves.append(len(segs) - 1)
    return segs, leaves


def _xf(p, lx, lz):
    yaw = p.get("yaw", 0.0)
    sc = float(p.get("scale", 1.0))
    x, z = -lx * sc, -lz * sc
    c, s = math.cos(yaw), math.sin(yaw)
    pos = p["pos"]
    return (pos[0] + x * c + z * s, pos[1] - x * s + z * c)


def walls_landmark_footprint(t, p):
    out = _new_fp()
    segs = out["segments"]
    sc = float(p.get("scale", 1.0))
    pid = str(p.get("id", ""))
    prm = _prm(p)
    if t == "watchtower":
        b = TOWERS[t]["base"] * sc
        for sx in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                q = _xf(p, sx * b, sz * b)
                segs.append([q[0], q[1], q[0], q[1], 0.55 * sc])
    elif t in ("corner_tower", "beacon"):
        h = TOWERS[t]["half"] * sc
        o = _xf(p, 0.0, 0.0)
        ax = _xf(p, 1.0, 0.0)
        az = _xf(p, 0.0, 1.0)
        u = _norm((ax[0] - o[0], ax[1] - o[1]))
        v = _norm((az[0] - o[0], az[1] - o[1]))
        segs += _rect_bands(o, u, v, h, h, 1.3 * sc)
    elif t == "gate_tower":
        kind = str(prm.get("kind", "great"))
        if kind not in GATES:
            kind = "great"
        o = _xf(p, 0.0, 0.0)
        a = _xf(p, 1.0, 0.0)
        ax = _norm((a[0] - o[0], a[1] - o[1]))
        s2, leaves = _gate_segments(GATES[kind], o, ax, bool(prm.get("open", False)), sc)
        segs += s2
        if pid:
            out["gates"][pid] = leaves
    elif t in BRIDGES:
        bd = BRIDGES[t]
        blen = max(bd["lmin"], min(bd["lmax"], float(prm.get("length", bd["len"]))))
        bw = max(2.0, min(12.0, float(prm.get("width", bd["w"]))))
        a = _xf(p, 0.0, -blen / 2.0 - 0.6)
        b = _xf(p, 0.0, blen / 2.0 + 0.6)
        out["ways"].append([a[0], a[1], b[0], b[1], (bw / 2.0 - bd["rail"] - 0.2) * sc])
        for sx in (-1.0, 1.0):
            r0 = _xf(p, sx * (bw / 2.0 - bd["rail"]), -blen / 2.0)
            r1 = _xf(p, sx * (bw / 2.0 - bd["rail"]), blen / 2.0)
            segs.append([r0[0], r0[1], r1[0], r1[1], bd["railw"] * 0.5 * sc])
    if pid and t in ("watchtower", "corner_tower", "beacon", "gate_tower"):
        out["breaks"][pid] = list(range(len(segs)))
    return out


def _at_to_s(at, cum, total):
    v = float(at)
    if v >= 1.999:
        return cum[max(0, min(len(cum) - 1, int(math.floor(v + 0.5))))]
    return max(0.0, min(1.0, v)) * total


def _locate(pts, cum, s):
    i = 0
    while i < len(pts) - 2 and cum[i + 1] < s:
        i += 1
    e0, e1 = cum[i], cum[i + 1]
    t = 0.0 if e1 - e0 < 1e-6 else max(0.0, min(1.0, (s - e0) / (e1 - e0)))
    d = _norm((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
    pos = (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t)
    return pos, d


def _complement(cuts, total, fp_only):
    cs = []
    for c in cuts:
        if fp_only and c[2] == "stairs":
            continue
        cs.append([max(0.0, c[0]), min(total, c[1]), c[2]])
    cs.sort(key=lambda a: a[0])
    runs = []
    cur = 0.0
    cur_kind = "free"
    for c in cs:
        if c[0] > cur + 0.01:
            runs.append([cur, c[0], cur_kind, c[2]])
        if c[1] > cur:
            cur = c[1]
            cur_kind = c[2]
    if total > cur + 0.01:
        runs.append([cur, total, cur_kind, "free"])
    return runs


def wall_plan(w):
    pts = []
    for q in w.get("path", []):
        v = (float(q[0]), float(q[1]))
        if not pts or math.dist(pts[-1], v) > 0.05:
            pts.append(v)
    if len(pts) < 2:
        return {"ok": False}
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + math.dist(pts[i], pts[i - 1]))
    total = cum[-1]
    sname = str(w.get("style", "rammed"))
    if sname not in WALL_STYLES:
        sname = "rammed"
    st = WALL_STYLES[sname]
    lim = st["lim"]
    h_eff = max(lim[0], min(lim[1], float(w.get("height", st["h"][1]))))
    t_eff = max(lim[2], min(lim[3], float(w.get("thick", st["t"]))))
    plan = {"ok": True, "pts": pts, "cum": cum, "total": total, "style": sname, "h": h_eff, "t": t_eff, "id": str(w.get("id", ""))}
    cuts, gates = [], []
    for gi, gd in enumerate(w.get("gates", [])):
        kind = str(gd.get("kind", "great"))
        if kind not in GATES:
            kind = "small"
        d_ = GATES[kind]
        s = _at_to_s(gd.get("at", 0.5), cum, total)
        half = d_["w"] / 2.0 - d_["bat"]
        gid = str(gd.get("id", "")) or "gate_%d" % gi
        pos, dr = _locate(pts, cum, s)
        gates.append({"id": gid, "kind": kind, "s": s, "pos": pos, "dir": dr, "open": bool(gd.get("open", False)), "half": half})
        cuts.append([s - half, s + half, "gate", gi])
    plan["gates"] = gates
    for b in w.get("broken", []):
        if len(b) >= 2:
            s0 = max(0.0, min(1.0, min(float(b[0]), float(b[1])))) * total
            s1 = max(0.0, min(1.0, max(float(b[0]), float(b[1])))) * total
            if s1 - s0 > 0.5:
                cuts.append([s0, s1, "broken", -1])
    towers = []
    tw = w.get("towers")
    if isinstance(tw, dict):
        every = max(6.0, float(tw.get("every", 36.0)))
        tkind = str(tw.get("kind", "watch"))
        ids = tw.get("ids", [])
        n = max(1, int(math.floor(total / every + 0.5)))
        tpos = [total * i / n for i in range(n + 1)]
        if tkind == "corner":
            for i in range(1, len(pts) - 1):
                a = _norm((pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
                b2 = _norm((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
                ang = math.atan2(a[0] * b2[1] - a[1] * b2[0], a[0] * b2[0] + a[1] * b2[1])
                if abs(ang) > 0.35:
                    if not any(abs(e - cum[i]) < 8.0 for e in tpos):
                        tpos.append(cum[i])
        tpos.sort()
        ti = 0
        for s in tpos:
            halfw = 3.3 if tkind == "corner" else 0.0
            if any(s > c[0] - halfw - 3.0 and s < c[1] + halfw + 3.0 for c in cuts):
                continue
            pos, dr = _locate(pts, cum, s)
            towers.append({"s": s, "pos": pos, "dir": dr, "kind": "corner_tower" if tkind == "corner" else "watchtower", "id": str(ids[ti]) if ti < len(ids) else ""})
            ti += 1
            if tkind == "corner":
                cuts.append([s - halfw, s + halfw, "tower", ti - 1])
    plan["towers"] = towers
    stairs = []
    if st["stairs"]:
        for q in w.get("stairs", []):
            if isinstance(q, (list, tuple)):
                q = q[0]
            s2 = _at_to_s(q, cum, total)
            lo = max(0.0, min(total, s2 - STAIR_L / 2.0))
            hi = max(0.0, min(total, s2 + STAIR_L / 2.0))
            if hi - lo > STAIR_L - 0.5:
                pos, dr = _locate(pts, cum, (lo + hi) / 2.0)
                stairs.append({"s0": lo, "s1": hi, "pos": pos, "dir": dr})
                cuts.append([lo, hi, "stairs", len(stairs) - 1])
    plan["stairs"] = stairs
    plan["cuts"] = cuts
    plan["runs"] = _complement(cuts, total, False)
    plan["runs_fp"] = _complement(cuts, total, True)
    secs = []
    for b in w.get("breakable", []):
        sc0 = _at_to_s(b.get("at", 0.5), cum, total)
        ln = max(3.0, float(b.get("len", 10.0)))
        secs.append({"id": str(b.get("id", "break_%d" % len(secs))), "s0": max(0.0, sc0 - ln / 2.0), "s1": min(total, sc0 + ln / 2.0)})
    if not secs and str(w.get("id", "")) != "" and total > 12.0:
        ln2 = min(10.0, total * 0.25)
        secs.append({"id": str(w.get("id", "")), "s0": total / 2.0 - ln2 / 2.0, "s1": total / 2.0 + ln2 / 2.0})
    plan["sections"] = secs
    return plan


def wall_footprint(w):
    out = _new_fp()
    plan = wall_plan(w)
    if not plan["ok"]:
        return out, plan
    segs, circles = out["segments"], out["circles"]
    pts, cum = plan["pts"], plan["cum"]
    half = plan["t"] / 2.0
    secs = plan["sections"]
    for s in secs:
        out["breaks"][s["id"]] = []
    for run in plan["runs_fp"]:
        a, b = run[0], run[1]
        marks = [a, b]
        for i in range(1, len(pts) - 1):
            if a + 0.01 < cum[i] < b - 0.01:
                marks.append(cum[i])
        for s in secs:
            for k in ("s0", "s1"):
                if a + 0.01 < s[k] < b - 0.01:
                    marks.append(s[k])
        marks.sort()
        for k in range(len(marks) - 1):
            u0, u1 = marks[k], marks[k + 1]
            if u1 - u0 < 0.05:
                continue
            p0, _ = _locate(pts, cum, u0 + 0.001)
            p1, _ = _locate(pts, cum, u1 - 0.001)
            segs.append([p0[0], p0[1], p1[0], p1[1], half])
            mid = (u0 + u1) / 2.0
            for s in secs:
                if s["s0"] < mid < s["s1"]:
                    out["breaks"][s["id"]].append(len(segs) - 1)
    for c in plan["cuts"]:
        if c[2] == "broken" and c[1] - c[0] >= 5.0:
            for e in (c[0] + 1.3, c[1] - 1.3):
                q, _ = _locate(pts, cum, e)
                circles.append([q[0], q[1], 0.9])
    for g in plan["gates"]:
        gs, leaves = _gate_segments(GATES[g["kind"]], g["pos"], g["dir"], g["open"], 1.0)
        base = len(segs)
        idx = [base + l for l in leaves]
        segs += gs
        out["gates"][g["id"]] = idx
        out["breaks"].setdefault(g["id"], list(idx))
    for t in plan["towers"]:
        d = t["dir"]
        o = t["pos"]
        first = len(segs)
        if t["kind"] == "corner_tower":
            n = (-d[1], d[0])
            segs += _rect_bands(o, d, n, 3.6, 3.6, 1.3)
        else:
            tb = TOWERS["watchtower"]["base"]
            n = (-d[1], d[0])
            for sx in (-1.0, 1.0):
                for sz in (-1.0, 1.0):
                    q = (o[0] + d[0] * sx * tb + n[0] * sz * tb, o[1] + d[1] * sx * tb + n[1] * sz * tb)
                    segs.append([q[0], q[1], q[0], q[1], 0.55])
        if t["id"]:
            out["breaks"][t["id"]] = list(range(first, len(segs)))
    for s in plan["stairs"]:
        d, o = s["dir"], s["pos"]
        n = (-d[1], d[0])
        off = plan["t"] / 2.0 + 1.5
        a2 = (o[0] + d[0] * (-STAIR_L / 2.0 + 1.4) + n[0] * off, o[1] + d[1] * (-STAIR_L / 2.0 + 1.4) + n[1] * off)
        b3 = (o[0] + d[0] * (STAIR_L / 2.0 - 1.4) + n[0] * off, o[1] + d[1] * (STAIR_L / 2.0 - 1.4) + n[1] * off)
        segs.append([a2[0], a2[1], b3[0], b3[1], 1.4])
    return out, plan


# ------------------------------------------------------------------------------------------------------------------ KitSiege (port of kit_siege.gd footprints)
SIEGE_TYPES = ["warship", "warship_small", "boat", "boat_bridge", "pier", "siege_ladder", "catapult", "ram", "siege_tower", "tent", "tent_big", "tent_round", "camp",
               "barricade", "cart", "wagon", "haystack", "wreck", "brazier", "lantern_post", "banner_pole", "arrows", "spears", "shields", "barrel", "crate", "stump", "log",
               "corpses_pile"]
LEAN_DEG = [12.0, 18.0, 24.0]


def _hh(s, i):
    """kit_siege.gd _h(): non-negative 31-bit integer hash -> 0..1 (the kit changed from the 64-bit form on 2026-12-23; the self test compares with the engine)."""
    x = ((abs(s) * 73856093) ^ (abs(i) * 19349663) ^ 0x5bd1e995) & 0x7FFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0x7FFFFFFF
    x = x ^ (x >> 16)
    return float(x & 0xFFFF) / 65535.0


def _sg_seed(p):
    return int(_prm(p).get("seed", p.get("seed", 1)))


def _sg_w(p, lx, lz):
    yaw = p.get("yaw", 0.0)
    s = float(p.get("scale", 1.0))
    c, sn = math.cos(yaw), math.sin(yaw)
    return (p["pos"][0] + (lx * c + lz * sn) * s, p["pos"][1] + (-lx * sn + lz * c) * s)


def _sg_circ(p, lx, lz, r):
    w = _sg_w(p, lx, lz)
    return [w[0], w[1], r * float(p.get("scale", 1.0))]


def _sg_seg(p, ax, az, bx, bz, ht):
    a = _sg_w(p, ax, az)
    b = _sg_w(p, bx, bz)
    return [a[0], a[1], b[0], b[1], ht * float(p.get("scale", 1.0))]


def _sg_rect4(out, p, hx, z0, z1, ht):
    out["segments"].append(_sg_seg(p, -hx, z0, hx, z0, ht))
    out["segments"].append(_sg_seg(p, hx, z0, hx, z1, ht))
    out["segments"].append(_sg_seg(p, hx, z1, -hx, z1, ht))
    out["segments"].append(_sg_seg(p, -hx, z1, -hx, z0, ht))


def _sg_hull(out, p, hw, z0, z1, hw_tip, z_tip, ht, stern, bow):
    for sx in (-1.0, 1.0):
        out["segments"].append(_sg_seg(p, sx * hw, z0, sx * hw, z1, ht))
        out["segments"].append(_sg_seg(p, sx * hw, z1, sx * hw_tip, z_tip, ht))
    out["circles"].append(_sg_circ(p, 0.0, stern[0], stern[1]))
    out["circles"].append(_sg_circ(p, 0.0, bow[0], bow[1]))


def _sg_to_local(p, w):
    d = (w[0] - p["pos"][0], w[1] - p["pos"][1])
    yaw = p.get("yaw", 0.0)
    s = max(0.001, float(p.get("scale", 1.0)))
    c, sn = math.cos(yaw), math.sin(yaw)
    return ((d[0] * c - d[1] * sn) / s, (d[0] * sn + d[1] * c) / s)


def _sg_bridge_geom(p):
    prm = _prm(p)
    count = int(prm.get("count", 0))
    if "from" in prm and "to" in prm:
        a = _sg_to_local(p, v2(prm["from"]))
        b = _sg_to_local(p, v2(prm["to"]))
        if count <= 0:
            count = max(10, min(14, int(math.floor((math.dist(a, b) - 6.0) / 3.0 + 0.5))))
    else:
        if count <= 0:
            count = 12
        half = (count * 3.0 + 6.0) * 0.5
        a = (0.0, -half)
        b = (0.0, half)
    d = (b[0] - a[0], b[1] - a[1])
    ln = math.hypot(*d)
    return a, b, (d[0] / max(ln, 0.001), d[1] / max(ln, 0.001))


def siege_camp_layout(p):
    prm = _prm(p)
    size = max(16.0, min(120.0, float(prm.get("size", 36.0))))
    half = size * 0.5
    sd = _sg_seed(p)
    n_tents = int(prm.get("tents", max(4, int(size * size / 110.0))))
    n_round = int(prm.get("round", int(n_tents / 5.0)))
    items = []
    street = 3.4
    items.append(["tentbig", 0.0, half - 6.5, math.pi])
    rows_max = max(1, int((size - 24.0) / 6.0) + 1)
    rows = min(rows_max, int(math.ceil(n_tents / 4.0)))
    rs = 6.0 if rows <= 1 else max(6.0, min(9.0, (size - 24.0) / (rows - 1)))
    placed = 0
    for r in range(rows):
        z = -half + 8.0 + r * rs
        for col in range(2):
            for side in (-1.0, 1.0):
                if placed >= n_tents:
                    break
                x = side * (street + 2.5 + col * 6.6)
                jx = (_hh(sd, placed * 3 + 1) - 0.5) * 0.4
                jz = (_hh(sd, placed * 3 + 2) - 0.5) * 0.6
                items.append(["tent", x + jx, z + jz, 0.0])
                placed += 1
    for i in range(n_round):
        side2 = -1.0 if i % 2 == 0 else 1.0
        items.append(["tentround", side2 * (half - 6.0), half - 6.0 - math.floor(i / 2.0) * 8.0, 0.0])
    fz = -half + 5.0
    while fz < half - 10.0:
        items.append(["fire", 0.0, fz, 0.0])
        fz += 13.0
    items.append(["fire", 0.0, half - 11.5, 0.0])
    ring = []
    if prm.get("palisade", False):
        rr = half + 5.0
        n = max(12, int(math.floor(TAU * rr / 3.0 + 0.5)))
        gate_ang = math.pi
        for k in range(n):
            a0 = TAU * k / n
            a1 = TAU * (k + 1) / n
            am = (a0 + a1) * 0.5
            diff = (am - gate_ang + math.pi) % TAU - math.pi
            if abs(diff) < 3.9 / rr:
                continue
            ring.append([rr * math.sin(a0), rr * math.cos(a0), rr * math.sin(a1), rr * math.cos(a1)])
    return items, ring


def siege_footprint(t, p):
    out = _new_fp()
    prm = _prm(p)
    if t == "warship":
        _sg_hull(out, p, 3.7, -17.0, 6.0, 1.3, 18.0, 0.8, [-18.4, 3.4], [19.0, 1.2])
    elif t == "warship_small":
        _sg_hull(out, p, 2.0, -8.0, 3.5, 0.8, 9.0, 0.7, [-9.0, 2.0], [9.6, 0.7])
    elif t == "boat":
        _sg_hull(out, p, 0.45, -1.8, 1.4, 0.2, 2.8, 0.3, [-2.6, 0.5], [3.0, 0.25])
    elif t == "boat_bridge":
        a, b, d = _sg_bridge_geom(p)
        n = (-d[1], d[0])
        s = float(p.get("scale", 1.0))
        wa, wb = _sg_w(p, a[0], a[1]), _sg_w(p, b[0], b[1])
        out["ways"].append([wa[0], wa[1], wb[0], wb[1], 1.75 * s])
        for sg in (-1.0, 1.0):
            ra = (a[0] + n[0] * 1.8 * sg, a[1] + n[1] * 1.8 * sg)
            rb = (b[0] + n[0] * 1.8 * sg, b[1] + n[1] * 1.8 * sg)
            out["segments"].append(_sg_seg(p, ra[0], ra[1], rb[0], rb[1], 0.12))
    elif t == "pier":
        ln = float(prm.get("length", 10.0))
        a = _sg_seg(p, 0.0, -3.0, 0.0, ln, 1.55)
        out["ways"].append(a)
    elif t == "siege_ladder":
        v = int(prm["variant"]) % 3 if "variant" in prm else _sg_seed(p) % 3
        lean = math.radians(LEAN_DEG[v])
        out["segments"].append(_sg_seg(p, 0.0, 0.0, 0.0, 6.5 * math.sin(lean), 0.3))
    elif t == "catapult":
        _sg_rect4(out, p, 1.95, -2.8, 2.8, 0.3)
    elif t == "ram":
        _sg_rect4(out, p, 2.0, -3.8, 3.8, 0.3)
    elif t == "siege_tower":
        _sg_rect4(out, p, 2.6, -2.6, 2.6, 0.3)
    elif t == "tent":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 2.4))
    elif t == "tent_big":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 4.4))
    elif t == "tent_round":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 3.0))
    elif t == "camp":
        items, ring = siege_camp_layout(p)
        for it in items:
            k, x, z = it[0], it[1], it[2]
            if k == "tent":
                out["circles"].append(_sg_circ(p, x, z, 2.4))
            elif k == "tentbig":
                out["circles"].append(_sg_circ(p, x, z, 4.4))
            elif k == "tentround":
                out["circles"].append(_sg_circ(p, x, z, 3.0))
            elif k == "fire":
                out["circles"].append(_sg_circ(p, x, z, 0.8))
        for r in ring:
            out["segments"].append(_sg_seg(p, r[0], r[1], r[2], r[3], 0.25))
    elif t == "barricade":
        half = float(prm.get("length", 8.0)) * 0.5
        st = str(prm.get("style", "cheval"))
        out["segments"].append(_sg_seg(p, -half, 0.0, half, 0.0, 0.6 if st == "cheval" else 0.55))
    elif t == "cart":
        _sg_rect4(out, p, 0.8, -1.1, 1.1, 0.12)
    elif t == "wagon":
        _sg_rect4(out, p, 1.0, -1.9, 1.9, 0.14)
    elif t == "haystack":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 1.5))
    elif t == "wreck":
        if str(prm.get("kind", "ship")) == "wagon":
            _sg_rect4(out, p, 1.0, -1.5, 1.5, 0.15)
        else:
            _sg_hull(out, p, 1.5, -5.0, 3.0, 0.5, 6.0, 0.7, [-6.0, 1.8], [6.5, 0.6])
    elif t == "brazier":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.45))
    elif t == "lantern_post":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.25))
    elif t == "banner_pole":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.3))
    elif t == "barrel":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.4 + 0.25 * (int(prm.get("count", 1)) - 1)))
    elif t == "crate":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.55 + 0.3 * (int(prm.get("count", 1)) - 1)))
    elif t == "stump":
        out["circles"].append(_sg_circ(p, 0.0, 0.0, 0.4))
    elif t == "log":
        hl = float(prm.get("length", 3.0)) * 0.5
        out["segments"].append(_sg_seg(p, 0.0, -hl, 0.0, hl, 0.28))
    return out


# ------------------------------------------------------------------------------------------------------------------ flora (kit_flora.gd does not exist yet: approximate table)
# radius of the trunk / rock circle at scale 1; None = not an obstacle. APPROXIMATE (replace by the kit table when kit_flora.gd exists).
FLORA_R = {"pine": 0.55, "pine_snow": 0.6, "fir": 0.5, "cypress": 0.45, "broadleaf": 0.9, "maple": 0.9, "willow": 0.8, "bamboo": 0.9, "dead": 0.4, "burnt": 0.4,
           "boulder": 1.1, "rock_cluster": 2.0, "rock_spire": 1.4}
FLORA_SOFT = ["bush", "crops", "reeds", "grass"]
FLORA_TREES = ["pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead", "burnt"]
FLORA_ROCKS = ["boulder", "rock_cluster", "rock_spire"]


def flora_table():
    """Trunk radius per flora type: TRUNK_R parsed from kit_flora.gd (exact for trees); rocks are approximate (their circles depend on seeded layouts, the engine run
    through gdsim gives them exactly). -> (table, exact_for_trees)"""
    path = os.path.join(KITS_DIR, "kit_flora.gd")
    table = dict(FLORA_R)
    if not os.path.exists(path):
        return table, False
    with open(path) as f:
        txt = f.read()
    mt = re.search(r"const TRUNK_R\s*:?=\s*\{(.*?)\}", txt, re.S)
    if not mt:
        return table, False
    got = 0
    for k, v in re.findall(r'"([a-z_]+)"\s*:\s*([0-9.]+)', mt.group(1)):
        table[k] = float(v)
        got += 1
    return table, got > 0


# ------------------------------------------------------------------------------------------------------------------ placements and obstacles
def _placement(e, default_type=None):
    pos = v2(e.get("pos"))
    p = {"id": str(e.get("id", "")), "type": e.get("type", default_type), "pos": pos, "yaw": math.radians(float(e.get("yaw", 0.0))),
         "scale": float(e.get("scale", 1.0)), "params": _prm(e), "seed": int(e.get("seed", 0)), "team": int(e.get("team", -1))}
    return p


def kit_of(t):
    if t in BLD_TYPES:
        return "buildings"
    if t in WALL_LANDMARKS:
        return "walls"
    if t in SIEGE_TYPES:
        return "siege"
    if t in FLORA_R or t in FLORA_SOFT:
        return "flora"
    return None


def footprint_of(t, p):
    k = kit_of(t)
    if k == "buildings":
        return bld_footprint(t, p), True
    if k == "walls":
        return walls_landmark_footprint(t, p), True
    if k == "siege":
        return siege_footprint(t, p), True
    out = _new_fp()
    if k == "flora":
        table, exact = flora_table()
        r = table.get(t)
        if r:
            out["circles"].append([p["pos"][0], p["pos"][1], r * p["scale"]])
        return out, exact
    return out, False


def fp_bbox_radius(fp, pos):
    """Largest distance from pos to any footprint point (for avoid margins)."""
    r = 0.0
    for c in fp["circles"]:
        r = max(r, math.dist(pos, (c[0], c[1])) + c[2])
    for s in fp["segments"]:
        r = max(r, math.dist(pos, (s[0], s[1])) + s[4], math.dist(pos, (s[2], s[3])) + s[4])
    return r


def keep_clear_points(m, extras):
    """The 'center' of avoid: 22 m around the origin, the bases and the start."""
    pts = [(0.0, 0.0)]
    for b in extras.get("bases", []):
        pts.append(v2(b.get("pos")))
    st = extras.get("start", {})
    if st:
        pts.append(v2(st.get("pos")))
    return pts


def road_lines(m, per=8):
    out = []
    for r in m.get("roads", []):
        if len(r.get("path", [])) >= 2:
            out.append({"line": catmull(r["path"], per), "width": float(r.get("width", 4.0)), "paved": bool(r.get("paved", False)), "ruts": bool(r.get("ruts", True))})
    return out


def area_sampler(area):
    """-> (bbox, contains(x,z)) for {"rect"|"circle"|"ring"|"poly"}."""
    if "rect" in area:
        a = area["rect"]
        x0, z0, x1, z1 = min(a[0], a[2]), min(a[1], a[3]), max(a[0], a[2]), max(a[1], a[3])
        return (x0, z0, x1, z1), (lambda x, z: x0 <= x <= x1 and z0 <= z <= z1)
    if "circle" in area:
        cx, cz, r = area["circle"]
        return (cx - r, cz - r, cx + r, cz + r), (lambda x, z: math.hypot(x - cx, z - cz) <= r)
    if "ring" in area:
        cx, cz, r0, r1 = area["ring"]
        return (cx - r1, cz - r1, cx + r1, cz + r1), (lambda x, z: r0 <= math.hypot(x - cx, z - cz) <= r1)
    if "poly" in area:
        pl = [v2(q) for q in area["poly"]]
        xs = [q[0] for q in pl]
        zs = [q[1] for q in pl]
        return (min(xs), min(zs), max(xs), max(zs)), (lambda x, z: poly_contains(pl, x, z))
    return (0, 0, 0, 0), (lambda x, z: False)


def deck_rects(m):
    """Walkable deck and link rectangles over water (map.decks, map.links; red_cliffs form of docs/CAMPAIGNS.md): [{"id", "kind": deck|link, "rect": (x0, z0, x1, z1)}].
    Accepted forms of one entry: {"rect": [x0, z0, x1, z1]}, {"pos": [x, z], "size": [w, d]} (centre) or a bare [x0, z0, x1, z1]."""
    out = []
    for key, kind in (("decks", "deck"), ("links", "link")):
        for i, e in enumerate(m.get(key, []) or []):
            r = None
            idv = "%s_%d" % (kind, i)
            if isinstance(e, dict):
                idv = str(e.get("id", idv))
                if "rect" in e and len(e["rect"]) >= 4:
                    r = [float(v) for v in e["rect"][:4]]
                elif "pos" in e and "size" in e:
                    cx, cz = float(e["pos"][0]), float(e["pos"][1])
                    w, d = float(e["size"][0]), float(e["size"][1])
                    r = [cx - w / 2, cz - d / 2, cx + w / 2, cz + d / 2]
            elif isinstance(e, (list, tuple)) and len(e) >= 4:
                r = [float(v) for v in e[:4]]
            if r:
                out.append({"id": idv, "kind": kind, "rect": (min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3]))})
    return out


def compute_obstacles(m, extras=None, scatter_seed_shift=0, with_scatter=True):
    """Python version of WorldObstacles.compute: dictionary as in MAP_KIT section 13, plus 'items' (for drawing) and 'approx' (list of what is not exact)."""
    extras = extras or {"bases": [], "start": {"pos": [0, 0]}}
    x0, z0, x1, z1 = walk_rect(m)
    res = {"bounds": [x0, z0, x1, z1], "circles": [], "segments": [], "water": [], "gates": {}, "breaks": {}, "ids": {}, "items": [], "approx": set(), "cliffs": [],
           "blocked_rects": blocked_bands(m), "sea": sea_sides(m), "scatter": [], "deck_rects": deck_rects(m)}
    circles, segments = res["circles"], res["segments"]

    def absorb(fp, item):
        ci0, si0 = len(circles), len(segments)
        circles.extend(fp["circles"])
        segments.extend(fp["segments"])
        item["circles"] = list(range(ci0, len(circles)))
        item["segments"] = list(range(si0, len(segments)))
        for gid, idx in fp["gates"].items():
            res["gates"][gid] = {"segments": [si0 + i for i in idx], "pos": item.get("pos")}
        for bid, idx in fp["breaks"].items():
            res["breaks"][bid] = [si0 + i for i in idx]
        for w in fp["ways"]:
            item.setdefault("ways", []).append(w)
        if item.get("id"):
            res["ids"][item["id"]] = {"pos": list(item["pos"]) if item.get("pos") else None, "circles": item["circles"], "segments": item["segments"]}

    # water
    for w in water_shapes(m):
        entry = {"poly": [list(q) for q in w["poly"]] if w["poly"] else None, "shallow": w["shallow"], "ways": list(w["ways"]), "kind": w["kind"], "sea": w["sea"]}
        res["water"].append(entry)
    # cliffs
    for sd, ins, h, ln in cliff_lines(m):
        res["cliffs"].append({"side": sd, "inset": ins, "height": h, "line": ln})
        segments.append([ln[0], ln[1], ln[2], ln[3], 1.0])
    # mounds
    for f in m.get("terrain", []):
        if f.get("type") == "mound":
            pos = v2(f.get("pos"))
            circles.append([pos[0], pos[1], float(f.get("radius", 8.0))])
            res["items"].append({"kind": "mound", "type": "mound", "pos": pos, "r": float(f.get("radius", 8.0)), "circles": [len(circles) - 1], "segments": [], "exact": True})
    # walls
    for wi, w in enumerate(m.get("walls", [])):
        fp, plan = wall_footprint(w)
        item = {"kind": "wall", "type": "wall:" + plan.get("style", "rammed"), "id": str(w.get("id", "")), "plan": plan, "w": w, "exact": True, "pos": None}
        absorb(fp, item)
        for g in plan.get("gates", []):
            res["gates"].setdefault(g["id"], {"segments": [], "pos": list(g["pos"])})["pos"] = list(g["pos"])
        if plan.get("ok"):
            res["items"].append(item)
        for wy in fp["ways"]:
            res["water"].append({"poly": None, "shallow": False, "ways": [wy]})
    # landmarks
    for e in m.get("landmarks", []):
        t = e.get("type")
        p = _placement(e)
        fp, exact = footprint_of(t, p)
        item = {"kind": "landmark", "type": t, "id": p["id"], "pos": p["pos"], "yaw": p["yaw"], "scale": p["scale"], "p": p, "exact": exact}
        if kit_of(t) is None:
            item["exact"] = False
            res["approx"].add("landmark type without kit: " + str(t))
        if kit_of(t) == "flora" and not exact:
            res["approx"].add("flora radii")
        absorb(fp, item)
        if fp["ways"]:
            res["water"].append({"poly": None, "shallow": False, "ways": fp["ways"]})
        res["items"].append(item)
    # props (single)
    scatters = []
    for e in m.get("props", []):
        t = e.get("type")
        if t == "scatter":
            scatters.append(e)
            continue
        p = _placement(e)
        fp, exact = footprint_of(t, p)
        item = {"kind": "prop", "type": t, "id": p["id"], "pos": p["pos"], "yaw": p["yaw"], "scale": p["scale"], "p": p, "exact": exact}
        if e.get("solid") and not fp["circles"] and not fp["segments"]:
            fp["circles"].append([p["pos"][0], p["pos"][1], float(e.get("r", 1.0))])
            item["exact"] = True
        elif kit_of(t) == "flora":
            res["approx"].add("flora radii")
        elif kit_of(t) is None:
            item["exact"] = False
        absorb(fp, item)
        res["items"].append(item)
    res["_scatters"] = scatters
    res["_clear"] = keep_clear_points(m, extras)
    if with_scatter:
        scatter_props(m, extras, res, scatter_seed_shift)
    res["approx"] = sorted(res["approx"])
    return res


def landmark_avoid_shapes(res):
    shapes = []
    for it in res["items"]:
        if it["kind"] in ("landmark",):
            shapes.append(it)
    return shapes


def scatter_props(m, extras, res, shift=0):
    """APPROXIMATE scatter: dart throwing with numpy default_rng(seed). The engine draws its own random numbers: positions differ, density and rules are the same."""
    table, flora_exact = flora_table()
    seed0 = int(m.get("seed", 0))
    roads = road_lines(m)
    wall_items = [it for it in res["items"] if it["kind"] == "wall"]
    wshapes = [w for w in water_shapes(m)]
    clear = res["_clear"]
    lm = [it for it in res["items"] if it["kind"] == "landmark"]
    lm_circles = []
    for it in lm:
        for ci in it["circles"]:
            c = res["circles"][ci]
            lm_circles.append((c[0], c[1], c[2] + 1.5))
    lm_segs = []
    for it in lm:
        for si in it["segments"]:
            lm_segs.append(res["segments"][si])
    wall_segs = []
    for it in wall_items:
        for si in it["segments"]:
            wall_segs.append(res["segments"][si])
    x0, z0, x1, z1 = res["bounds"]
    for si, e in enumerate(res["_scatters"]):
        kind = e.get("kind", "pine")
        count = int(e.get("count", 20))
        area = e.get("in", {"rect": [x0, z0, x1, z1]})
        bb, inside = area_sampler(area)
        scl = e.get("scale", [0.8, 1.3])
        if not isinstance(scl, (list, tuple)):
            scl = [float(scl), float(scl)]
        mind = float(e.get("min_dist", 2.0))
        rng = np.random.default_rng((int(e.get("seed", 1)) * 1000003 + seed0 * 7919 + si + shift * 97) & 0xFFFFFFFF)
        avoid = e.get("avoid", [])
        rbase = table.get(kind)
        pts = []
        tries = 0
        grid = {}
        cell = max(mind, 0.5)
        while len(pts) < count and tries < count * 30 + 200:
            tries += 1
            x = rng.uniform(bb[0], bb[2])
            z = rng.uniform(bb[1], bb[3])
            if not inside(x, z):
                continue
            if not (x0 <= x <= x1 and z0 <= z <= z1):
                continue
            ok = True
            # keep out of blocked cliff bands
            for br in res["blocked_rects"]:
                if br[0] <= x <= br[2] and br[1] <= z <= br[3]:
                    ok = False
                    break
            if not ok:
                continue
            if "center" in avoid:
                for q in clear:
                    if math.hypot(x - q[0], z - q[1]) < 22.0:
                        ok = False
                        break
            if ok and "roads" in avoid:
                for r in roads:
                    hw = r["width"] / 2.0 + 1.0
                    ln = r["line"]
                    for i in range(len(ln) - 1):
                        if seg_dist(x, z, ln[i][0], ln[i][1], ln[i + 1][0], ln[i + 1][1]) < hw:
                            ok = False
                            break
                    if not ok:
                        break
            if ok and "water" in avoid:
                for w in wshapes:
                    if w["poly"] and poly_contains(w["poly"], x, z):
                        ok = False
                        break
                    if w["sea"]:
                        sr = sea_rect(m, w["sea"])
                        if sr[0] <= x <= sr[2] and sr[1] <= z <= sr[3]:
                            ok = False
                            break
                if ok:
                    for sd in res["sea"]:
                        sr = sea_rect(m, sd)
                        if sr[0] <= x <= sr[2] and sr[1] <= z <= sr[3]:
                            ok = False
            if ok and "walls" in avoid:
                for s in wall_segs:
                    if seg_dist(x, z, s[0], s[1], s[2], s[3]) < s[4] + 1.5:
                        ok = False
                        break
            if ok and "landmarks" in avoid:
                for c in lm_circles:
                    if math.hypot(x - c[0], z - c[1]) < c[2] + 1.0:
                        ok = False
                        break
                if ok:
                    for s in lm_segs:
                        if seg_dist(x, z, s[0], s[1], s[2], s[3]) < s[4] + 2.0:
                            ok = False
                            break
            if not ok:
                continue
            gx, gz = int(x // cell), int(z // cell)
            near = False
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q in grid.get((gx + dx, gz + dz), ()):
                        if math.hypot(x - q[0], z - q[1]) < mind:
                            near = True
                            break
                    if near:
                        break
                if near:
                    break
            if near:
                continue
            sc = float(rng.uniform(scl[0], scl[1]))
            pts.append((x, z, sc))
            grid.setdefault((gx, gz), []).append((x, z))
        entry = {"kind": kind, "count": count, "placed": len(pts), "pts": pts, "radius": rbase, "obstacle": rbase is not None and rbase > 0, "area": area}
        if rbase is None and kind in SIEGE_TYPES:
            for (x, z, sc) in pts:
                p = {"id": "", "type": kind, "pos": (x, z), "yaw": float(rng.uniform(0, TAU)), "scale": sc, "params": {}, "seed": 1, "team": -1}
                fp = siege_footprint(kind, p)
                res["circles"].extend(fp["circles"])
                res["segments"].extend(fp["segments"])
            entry["obstacle"] = True
        elif entry["obstacle"]:
            for (x, z, sc) in pts:
                res["circles"].append([x, z, rbase * sc])
        res["scatter"].append(entry)
        res["approx"].add("scatter positions")
        if not flora_exact and entry["obstacle"]:
            res["approx"].add("flora radii")


# ------------------------------------------------------------------------------------------------------------------ exact obstacles through gdsim
_EXACT_CACHE = {}


def gdsim_obstacles(path, timeout=180):
    """Runs the real WorldObstacles.compute on a map file through tools/check/gdsim.py (no engine) and returns its result dictionary, or None when gdsim, the
    dump script or WorldObstacles is missing or fails. About 4 s."""
    import subprocess
    gdsim = os.path.join(ROOT, "tools", "check", "gdsim.py")
    script = os.path.join(ROOT, "tools", "check", "tests", "world_maps_dump.gd")
    if not (os.path.exists(gdsim) and os.path.exists(script) and os.path.exists(os.path.join(KITS_DIR, "world_obstacles.gd"))):
        return None
    key = (os.path.abspath(path), os.path.getmtime(path))
    if key in _EXACT_CACHE:
        return _EXACT_CACHE[key]
    env = dict(os.environ)
    env["MAPS_DUMP"] = os.path.abspath(path)
    try:
        pr = subprocess.run([sys.executable, "-I", gdsim, "--project", GAME, script], capture_output=True, text=True, env=env, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = None
    for line in pr.stdout.splitlines():
        if line.startswith("@@OBST "):
            try:
                out = json.loads(line[7:])
            except ValueError:
                out = None
    _EXACT_CACHE[key] = out
    return out


def merge_exact(res, ex, tol=0.02):
    """Replaces the approximate parts of a compute_obstacles result by the engine's own numbers (WorldObstacles through gdsim) and counts how many structure
    items of the Python ports differ from it (res['exact_mismatch'], a list of item names). Returns True when merged."""
    its = ex["items"]
    if len(its) != len(res["items"]):
        res["approx"] = sorted(set(res["approx"]) | {"gdsim result not merged (item count differs: %d vs %d)" % (len(its), len(res["items"]))})
        return False
    bad = []
    for a, b in zip(res["items"], its):
        ok = len(a.get("circles", [])) == len(b["circles"]) and len(a.get("segments", [])) == len(b["segments"])
        if ok:
            for ia, ib in zip(a.get("circles", []), b["circles"]):
                if any(abs(x - y) > tol for x, y in zip(res["circles"][ia], ex["circles"][ib])):
                    ok = False
            for ia, ib in zip(a.get("segments", []), b["segments"]):
                if any(abs(x - y) > tol for x, y in zip(res["segments"][ia], ex["segments"][ib])):
                    ok = False
        if not ok:
            bad.append("%s:%s" % (a.get("id") or "-", a.get("type")))
    for a, b in zip(res["items"], its):
        a["circles"] = list(b["circles"])
        a["segments"] = list(b["segments"])
    res["circles"] = ex["circles"]
    res["segments"] = ex["segments"]
    res["gates"] = ex["gates"]
    res["breaks"] = ex["breaks"]
    res["ids"] = ex["ids"]
    res["water"] = [{"poly": [tuple(q) for q in w["poly"]] if w.get("poly") else None, "shallow": bool(w.get("shallow", False)), "ways": [list(x) for x in w.get("ways", [])],
                     "kind": w.get("kind"), "sea": None} for w in ex["water"]]
    table, _ = flora_table()
    groups = {}
    for t, pos, sc, yaw in ex["scatter"]:
        groups.setdefault(t, []).append((pos[0], pos[1], sc))
    res["scatter"] = []
    for t, pts in groups.items():
        r = table.get(t)
        res["scatter"].append({"kind": t, "count": len(pts), "placed": len(pts), "pts": pts, "radius": r, "obstacle": bool(r) or t in SIEGE_TYPES, "area": None})
    res["approx"] = []
    res["exact"] = True
    res["exact_mismatch"] = bad
    return True


# ------------------------------------------------------------------------------------------------------------------ small helpers for the tools
def describe(m, extras):
    w, d = m.get("size", [0, 0])
    return "%s theme=%s size=%dx%d seed=%s" % (extras.get("id", "?"), m.get("theme"), w, d, m.get("seed"))


def stable_hash(*objs):
    import hashlib
    h = hashlib.sha1()
    for o in objs:
        h.update(json.dumps(o, sort_keys=True, default=str).encode())
    return h.hexdigest()[:12]

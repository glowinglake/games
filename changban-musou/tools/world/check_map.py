"""check_map.py: reachability and scale check of battlefield maps, without the engine.

  python3 -I tools/world/check_map.py [--all | <campaign id | maps_demo name | json path> ...] [--cell 1.0] [--body 0.6] [--draws 3] [--exact auto|on|off] [-v]

Rasterises the obstacles (circles, wall / building / gate segments as capsules, non-shallow water minus the `ways` capsules, cliff bands) at 1 m cells,
inflated by the body radius (default 0.6 m = half a soldier column), flood fills from `start` and reports:
  - walkable fraction of the rectangle, free ground that cannot be reached (pockets), start and bases that are blocked or unreachable
  - clearance and free-area fraction of an 18 m arena around each base
  - run times (path length / 7 m/s) start -> bases and base -> nearest base (design goal: 25-60 s between main places)
The obstacle list is the engine's own WorldObstacles.compute run through tools/check/gdsim.py (--exact auto, default; needs about 4 s); without gdsim it comes
from mapgeo.compute_obstacles (exact Python ports of the kit footprints, APPROXIMATE scatter positions: the check then runs --draws scatter draws and reports the
worst one). Exit code 1 when the start or a base is unreachable.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mapgeo as G  # noqa: E402

SPEED = G.HERO_SPEED


class Grid:
    def __init__(self, rect, cell):
        self.x0, self.z0, self.x1, self.z1 = rect
        self.cell = cell
        self.nx = int(math.ceil((self.x1 - self.x0) / cell))
        self.nz = int(math.ceil((self.z1 - self.z0) / cell))
        self.xs = self.x0 + (np.arange(self.nx) + 0.5) * cell
        self.zs = self.z0 + (np.arange(self.nz) + 0.5) * cell

    def ij(self, x, z):
        return (int(np.clip((z - self.z0) / self.cell, 0, self.nz - 1)), int(np.clip((x - self.x0) / self.cell, 0, self.nx - 1)))

    def window(self, x0, z0, x1, z1):
        i0 = max(0, int(math.floor((x0 - self.x0) / self.cell)))
        i1 = min(self.nx, int(math.ceil((x1 - self.x0) / self.cell)) + 1)
        j0 = max(0, int(math.floor((z0 - self.z0) / self.cell)))
        j1 = min(self.nz, int(math.ceil((z1 - self.z0) / self.cell)) + 1)
        return i0, i1, j0, j1


def mark_circle(g, arr, cx, cz, r, val=True):
    i0, i1, j0, j1 = g.window(cx - r, cz - r, cx + r, cz + r)
    if i1 <= i0 or j1 <= j0:
        return
    X = g.xs[i0:i1][None, :]
    Z = g.zs[j0:j1][:, None]
    arr[j0:j1, i0:i1] |= ((X - cx) ** 2 + (Z - cz) ** 2) < r * r if val else False


def mark_capsule(g, arr, ax, az, bx, bz, r, val=True):
    i0, i1, j0, j1 = g.window(min(ax, bx) - r, min(az, bz) - r, max(ax, bx) + r, max(az, bz) + r)
    if i1 <= i0 or j1 <= j0:
        return
    X = g.xs[i0:i1][None, :]
    Z = g.zs[j0:j1][:, None]
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 < 1e-9 else np.clip(((X - ax) * dx + (Z - az) * dz) / l2, 0.0, 1.0)
    d2 = (X - (ax + t * dx)) ** 2 + (Z - (az + t * dz)) ** 2
    hit = d2 < r * r
    if val:
        arr[j0:j1, i0:i1] |= hit
    else:
        arr[j0:j1, i0:i1] &= ~hit


def mark_poly(g, poly):
    im = Image.new("L", (g.nx, g.nz), 0)
    ImageDraw.Draw(im).polygon([((x - g.x0) / g.cell, (z - g.z0) / g.cell) for x, z in poly], fill=255)
    return np.asarray(im) > 127


def geodist(blocked, src, cell):
    """8-connected geodesic distance in metres from cell src (j, i); inf where unreachable. Vectorised relaxation."""
    nz, nx = blocked.shape
    INF = np.float32(1e9)
    d = np.full((nz, nx), INF, np.float32)
    if blocked[src]:
        return np.full((nz, nx), np.inf, np.float32)
    d[src] = 0.0
    dg = np.float32(math.sqrt(2.0))
    free = ~blocked
    pad_d = np.full((nz + 2, nx + 2), INF, np.float32)
    pad_f = np.zeros((nz + 2, nx + 2), bool)
    pad_f[1:-1, 1:-1] = free
    for it in range(4000):
        pad_d[1:-1, 1:-1] = d
        best = d.copy()
        for dj, di, w in ((-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1), (-1, -1, dg), (-1, 1, dg), (1, -1, dg), (1, 1, dg)):
            nb = pad_d[1 + dj:1 + dj + nz, 1 + di:1 + di + nx] + w
            if dj != 0 and di != 0:
                # no cutting corners: both orthogonal neighbours must be free
                ok = pad_f[1 + dj:1 + dj + nz, 1:1 + nx] & pad_f[1:1 + nz, 1 + di:1 + di + nx]
                nb = np.where(ok, nb, INF)
            np.minimum(best, nb, out=best)
        best = np.where(free, best, INF)
        if np.array_equal(best, d):
            break
        d = best
    d[d >= INF] = np.inf
    return d * np.float32(cell)


def obstacles(m, extras, path=None, exact="auto", shift=0):
    """Obstacle dictionary: the real WorldObstacles through gdsim when available (exact), else the Python port with approximate scatter."""
    if exact != "off" and path:
        e = G.gdsim_obstacles(path)
        if e is not None:
            res = G.compute_obstacles(m, extras, with_scatter=False)
            if G.merge_exact(res, e):
                return res
        elif exact == "on":
            raise SystemExit("gdsim / WorldObstacles not available (--exact on)")
    return G.compute_obstacles(m, extras, scatter_seed_shift=shift)


def analyse(m, extras, cell=1.0, body=0.6, shift=0, arena=18.0, open_gates=True, res=None):
    if res is None:
        res = G.compute_obstacles(m, extras, scatter_seed_shift=shift)
    gate_idx = set()
    if open_gates:   # True = every gate, or a set of gate ids
        for gid, gv in res["gates"].items():
            if open_gates is True or gid in open_gates:
                gate_idx.update(gv.get("segments", []))
    rect = G.walk_rect(m)
    g = Grid(rect, cell)
    blocked = np.zeros((g.nz, g.nx), bool)
    for c in res["circles"]:
        mark_circle(g, blocked, c[0], c[1], c[2] + body)
    for si, s in enumerate(res["segments"]):
        if si in gate_idx:
            continue
        mark_capsule(g, blocked, s[0], s[1], s[2], s[3], s[4] + body)
    water = np.zeros((g.nz, g.nx), bool)
    ways = []
    for w in res["water"]:
        if w.get("poly") and not w.get("shallow"):
            water |= mark_poly(g, w["poly"])
        for wy in w.get("ways", []):
            ways.append(wy)
    shallow = np.zeros((g.nz, g.nx), bool)
    for w in res["water"]:
        if w.get("poly") and w.get("shallow"):
            shallow |= mark_poly(g, w["poly"])
    open_way = np.zeros_like(water)
    for wy in ways:
        mark_capsule(g, open_way, wy[0], wy[1], wy[2], wy[3], max(wy[4] - 0.2, 0.3))
    water &= ~open_way
    for dk in res.get("deck_rects", []):     # decks and links over water are walkable (map.decks / map.links)
        x0_, z0_, x1_, z1_ = dk["rect"]
        water &= ~((g.xs[None, :] > x0_ - 0.2) & (g.xs[None, :] < x1_ + 0.2) & (g.zs[:, None] > z0_ - 0.2) & (g.zs[:, None] < z1_ + 0.2))
    blocked |= water
    cliffcells = np.zeros_like(blocked)
    for (bx0, bz0, bx1, bz1) in res["blocked_rects"]:
        X = g.xs[None, :]
        Z = g.zs[:, None]
        cliffcells |= (X > bx0) & (X < bx1) & (Z > bz0) & (Z < bz1)
    blocked |= cliffcells
    start = G.v2(extras.get("start", {}).get("pos"), (0.0, 0.0))
    bases = []
    for b in extras.get("bases", []):
        bases.append({"id": b.get("id", "?"), "name": b.get("name", b.get("id", "?")), "pos": G.v2(b.get("pos")), "radius": float(b.get("radius", 8.0)), "owner": b.get("owner", ""), "style": b.get("style", "")})
    out = {"res": res, "grid": g, "blocked": blocked, "water": water, "shallow": shallow, "start": start, "bases": bases, "cell": cell, "body": body, "notes": [], "warn": [], "fail": []}
    # reach from start
    sj, si = g.ij(*start)
    # if the start cell itself is blocked, search the nearest free cell within 3 m and say so
    if blocked[sj, si]:
        out["warn"].append("start (%.0f, %.0f) is inside an obstacle" % start)
        free_js, free_is = np.where(~blocked)
        k = np.argmin((free_js - sj) ** 2 + (free_is - si) ** 2)
        if math.hypot(free_js[k] - sj, free_is[k] - si) * cell > 4.0:
            out["fail"].append("start is blocked (no free cell within 4 m)")
            return out
        sj, si = int(free_js[k]), int(free_is[k])
    dist0 = geodist(blocked, (sj, si), cell)
    reach = np.isfinite(dist0)
    out["dist_start"] = dist0
    out["reach"] = reach
    total = max(1, int((~cliffcells).sum()))   # the cliff bands are not part of the walkable ground
    out["walk_frac"] = float(reach.sum()) / total
    out["free_frac"] = float(((~blocked) & ~cliffcells).sum()) / total
    out["water_frac"] = float((water).sum()) / total
    out["shallow_frac"] = float(shallow.sum()) / total
    pocket = (~blocked) & (~reach)
    out["pocket_cells"] = int(pocket.sum())
    # pockets: label connected components (4-neighbour) with a simple flood fill, report those >= 30 cells
    pockets = []
    if pocket.any():
        seen = np.zeros_like(pocket)
        js, is_ = np.where(pocket)
        for j, i in zip(js, is_):
            if seen[j, i]:
                continue
            stack = [(j, i)]
            seen[j, i] = True
            cells = []
            while stack:
                a, b = stack.pop()
                cells.append((a, b))
                for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    na, nb = a + da, b + db
                    if 0 <= na < g.nz and 0 <= nb < g.nx and pocket[na, nb] and not seen[na, nb]:
                        seen[na, nb] = True
                        stack.append((na, nb))
            if len(cells) >= 30:
                cj = sum(c[0] for c in cells) / len(cells)
                ci = sum(c[1] for c in cells) / len(cells)
                pockets.append({"cells": len(cells), "center": (g.x0 + (ci + 0.5) * cell, g.z0 + (cj + 0.5) * cell)})
    pockets.sort(key=lambda p: -p["cells"])
    boxes = []
    for it in res["items"]:
        if it["kind"] == "landmark" and len(it.get("segments", [])) >= 3 and it["type"] not in ("camp", "catapult", "ram", "siege_tower", "cart", "wagon", "barricade"):
            xs = [v for si in it["segments"] for v in (res["segments"][si][0], res["segments"][si][2])]
            zs = [v for si in it["segments"] for v in (res["segments"][si][1], res["segments"][si][3])]
            boxes.append((min(xs), min(zs), max(xs), max(zs)))
    inside = [p for p in pockets if any(b[0] <= p["center"][0] <= b[2] and b[1] <= p["center"][1] <= b[3] for b in boxes)]
    out["pockets_in_buildings"] = len(inside)
    pockets = [p for p in pockets if p not in inside]
    out["pockets"] = pockets
    # distance to nearest blocked cell (clearance) via the blocked coordinates
    bj, bi = np.where(blocked)
    bx = g.xs[bi]
    bz = g.zs[bj]
    X = g.xs[None, :]
    Z = g.zs[:, None]
    for b in bases:
        j, i = g.ij(*b["pos"])
        b["blocked"] = bool(blocked[j, i])
        # the capture circle counts: the base is reached when reachable ground exists within 0.7 of its radius (at most 9 m) of the centre
        rc = min(b["radius"] * 0.7, 9.0)
        d2 = (X - b["pos"][0]) ** 2 + (Z - b["pos"][1]) ** 2
        cand = reach & (d2 < rc * rc)
        if cand.any():
            kk = np.argmin(np.where(cand, d2, 1e18))
            aj, ai = divmod(int(kk), g.nx)
            b["anchor"] = (float(g.xs[ai]), float(g.zs[aj]))
            b["reach"] = True
            b["d_start"] = float(dist0[aj, ai])
            b["t_start"] = b["d_start"] / SPEED
        else:
            b["anchor"] = None
            b["reach"] = False
            b["t_start"] = None
            b["d_start"] = None
        if len(bx):
            b["clear"] = float(np.min(np.hypot(bx - b["pos"][0], bz - b["pos"][1]))) - body
        else:
            b["clear"] = 99.0
        inside = (d2 < arena * arena) & (X >= g.x0) & (X <= g.x1) & (Z >= g.z0) & (Z <= g.z1) & ~cliffcells
        b["arena_free"] = float((reach & inside).sum()) / max(1, float(inside.sum()))
        b["arena_r"] = arena
        if not b["reach"]:
            out["fail"].append("base %s unreachable from start" % b["id"])
    sj0, si0 = sj, si
    out["start_cell"] = (sj0, si0)
    # base-to-base times (only between reachable bases)
    out["pair"] = {}
    srcs = [b for b in bases if b["reach"]]
    cache = {}
    for b in srcs:
        j, i = g.ij(*b["anchor"])
        cache[b["id"]] = geodist(blocked, (j, i), cell)
    for a in srcs:
        for b in srcs:
            if a is b:
                continue
            j, i = g.ij(*b["anchor"])
            d = cache[a["id"]][j, i]
            if np.isfinite(d):
                out["pair"][(a["id"], b["id"])] = float(d)
    out["geo"] = cache
    for b in bases:
        ts = [(d / SPEED, bid) for (aid, bid), d in out["pair"].items() if aid == b["id"]]
        ts.sort()
        b["near"] = ts[0] if ts else None
    return out


def path_between(an, a, b, maxn=400):
    """Polyline (world coords) of the shortest path from a to b (xz) by walking down the geodesic field of b. Needs 'geo' of b's source."""
    g = an["grid"]
    bid = None
    for bb in an["bases"]:
        if math.dist(bb["pos"], b) < 0.5 and bb.get("reach"):
            bid = bb["id"]
            break
    if bid is None or bid not in an["geo"]:
        return []
    d = an["geo"][bid]
    j, i = g.ij(*a)
    if not np.isfinite(d[j, i]):
        return []
    pts = [(g.xs[i], g.zs[j])]
    for _ in range(maxn * 4):
        best = (d[j, i], j, i)
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if dj == 0 and di == 0:
                    continue
                nj, ni = j + dj, i + di
                if 0 <= nj < g.nz and 0 <= ni < g.nx and d[nj, ni] < best[0]:
                    best = (d[nj, ni], nj, ni)
        if best[1] == j and best[2] == i:
            break
        _, j, i = best
        pts.append((g.xs[i], g.zs[j]))
        if d[j, i] < 1.0:
            break
    return pts



def _seg_seg_dist(a, b):
    """Distance between two segments (x0,z0,x1,z1)."""
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    p0, p1, q0, q1 = (a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3])
    if (ccw(p0, q0, q1) * ccw(p1, q0, q1) < 0) and (ccw(p0, p1, q0) * ccw(p0, p1, q1) < 0):
        return 0.0
    return min(G.seg_dist(p0[0], p0[1], *b[:4]), G.seg_dist(p1[0], p1[1], *b[:4]), G.seg_dist(q0[0], q0[1], *a[:4]), G.seg_dist(q1[0], q1[1], *a[:4]))


def overlaps(res, tol=0.4):
    """Structures (landmarks, single props, mounds, walls; not scatter) that overlap each other by more than tol metres. Items of one wall may touch (gates)."""
    shapes = []
    for ii, it in enumerate(res["items"]):
        for ci in it.get("circles", []):
            c = res["circles"][ci]
            shapes.append((ii, "c", c))
        for si in it.get("segments", []):
            s = res["segments"][si]
            shapes.append((ii, "s", s))
    out = {}
    n = len(shapes)
    for a in range(n):
        ia, ka, sa = shapes[a]
        for b in range(a + 1, n):
            ib, kb, sb = shapes[b]
            if ia == ib:
                continue
            ita, itb = res["items"][ia], res["items"][ib]
            if ita["kind"] == "wall" and itb["kind"] == "wall":
                continue   # walls meeting at corners are fine
            if "siege_ladder" in (ita.get("type"), itb.get("type")):
                continue   # leans on the wall on purpose
            if "mound" in (ita["kind"], itb["kind"]):
                mi, oi = (ita, itb) if ita["kind"] == "mound" else (itb, ita)
                if oi.get("pos") and math.dist(mi["pos"], oi["pos"]) <= mi["r"]:
                    continue   # something that stands on the mound
            if ka == "c" and kb == "c":
                d = math.hypot(sa[0] - sb[0], sa[1] - sb[1]) - sa[2] - sb[2]
            elif ka == "c" and kb == "s":
                d = G.seg_dist(sa[0], sa[1], *sb[:4]) - sa[2] - sb[4]
            elif ka == "s" and kb == "c":
                d = G.seg_dist(sb[0], sb[1], *sa[:4]) - sb[2] - sa[4]
            else:
                if max(sa[0], sa[2]) + sa[4] < min(sb[0], sb[2]) - sb[4] or max(sb[0], sb[2]) + sb[4] < min(sa[0], sa[2]) - sa[4]:
                    continue
                if max(sa[1], sa[3]) + sa[4] < min(sb[1], sb[3]) - sb[4] or max(sb[1], sb[3]) + sb[4] < min(sa[1], sa[3]) - sa[4]:
                    continue
                d = _seg_seg_dist(sa, sb) - sa[4] - sb[4]
            if d < -tol:
                key = (min(ia, ib), max(ia, ib))
                out[key] = min(out.get(key, 0.0), d)
    rows = []
    for (ia, ib), d in sorted(out.items(), key=lambda kv: kv[1]):
        ia_, ib_ = res["items"][ia], res["items"][ib]
        def nm(it):
            return "%s%s@(%.0f,%.0f)" % (it.get("id") + ":" if it.get("id") else "", it.get("type"), *(it["pos"] if it.get("pos") else (0, 0)))
        rows.append("%s x %s  %.1f m" % (nm(ia_), nm(ib_), -d))
    return rows


def report(mid, m, extras, cell=1.0, body=0.6, draws=3, verbose=False, path=None, exact="auto"):
    lines = []
    ok = True
    worst = None
    first = obstacles(m, extras, path, exact, 0)
    if first.get("exact"):
        draws = 1
    for k in range(max(1, draws)):
        an = analyse(m, extras, cell, body, shift=k, res=first if k == 0 else None)
        score = (len(an["fail"]), -an.get("walk_frac", 0))
        if worst is None or score > worst[0]:
            worst = (score, an, k)
    an = worst[1]
    W, D = m.get("size", [0, 0])
    res = an["res"]
    lines.append("== %s  %s %dx%d  obstacles: %d circles, %d segments, %d water, %s" % (
        mid, m.get("theme"), W, D, len(res["circles"]), len(res["segments"]), len(res["water"]),
        ("EXACT (WorldObstacles through gdsim; Python kit ports differ in %d items)" % len(res["exact_mismatch"])) if res.get("exact") else "approx: " + (", ".join(res["approx"]) or "none")))
    if an["fail"] and "walk_frac" not in an:
        lines.append("   FAIL " + "; ".join(an["fail"]))
        return lines, False, an
    lines.append("   (all gates treated as open)")
    lines.append("   reachable %.0f%% of the rectangle (free %.0f%%, deep water %.0f%%, shallow %.0f%%); unreachable free pockets (outside buildings): %d areas >= 30 cells (%d more are building interiors; worst draw %d of %d)" % (
        100 * an["walk_frac"], 100 * an["free_frac"], 100 * an["water_frac"], 100 * an["shallow_frac"], len(an["pockets"]), an["pockets_in_buildings"], worst[2] + 1, draws))
    for p in an["pockets"][:4]:
        lines.append("   WARN pocket of %d cells around (%.0f, %.0f)" % (p["cells"], p["center"][0], p["center"][1]))
    for b in an["bases"]:
        t = "%4.0f s" % b["t_start"] if b["t_start"] is not None else "UNREACHABLE"
        near = "nearest base %s %.0f s" % (b["near"][1], b["near"][0]) if b.get("near") else ""
        flag = "     "
        if not b["reach"]:
            flag = "FAIL "
        elif b["arena_free"] < 0.6 and b["owner"] == "enemy" and b.get("style") != "camp":
            flag = "WARN "
        lines.append("   %s%-16s start->base %s  clearance %.1f m  arena(%.0f m) free %.0f%%  %s" % (flag, b["id"], t, b["clear"], b["arena_r"], 100 * b["arena_free"], near))
        if b["reach"] and b["arena_free"] < 0.6 and b["owner"] == "enemy" and b.get("style") != "camp":
            an["warn"].append("base %s arena %.0f%% free" % (b["id"], 100 * b["arena_free"]))
        if b.get("near") and b["near"][0] > 65.0:
            an["warn"].append("base %s: nearest base %s is %.0f s away (goal 25-60 s between main places)" % (b["id"], b["near"][1], b["near"][0]))
    if res["gates"]:
        ac = analyse(m, extras, cell, body, shift=0, open_gates=False, res=first)
        if "reach" in ac:
            need = [b["id"] for b in ac["bases"] if not b["reach"]]
            start_note = "" if ac["walk_frac"] > 0.3 * an["walk_frac"] else " (the start area itself is closed in by gates)"
            if need:
                lines.append("   note: with every gate closed %d base(s) cannot be reached (%s)%s: the campaign must open them (open_gate) or give a way round" % (len(need), ", ".join(need), start_note))
                gids = [g for g, gv in res["gates"].items() if gv.get("segments")]
                frees = []
                for g in gids:
                    a1 = analyse(m, extras, cell, body, shift=0, open_gates={g}, res=first)
                    if "reach" in a1:
                        k = [b["id"] for b in a1["bases"] if b["reach"] and b["id"] in need]
                        if k:
                            frees.append("%s frees %s" % (g, ",".join(k)))
                if frees:
                    lines.append("   note: opening one gate alone: " + "; ".join(frees))
            else:
                lines.append("   note: all bases are reachable even with every gate closed")
        else:
            lines.append("   note: with every gate closed the start is blocked")
    ov = overlaps(res)
    for row in ov[:12]:
        lines.append("   WARN overlap " + row)
    if len(ov) > 12:
        lines.append("   WARN ... and %d more overlaps" % (len(ov) - 12))
    for w in an["warn"]:
        lines.append("   WARN " + w)
    for f in an["fail"]:
        lines.append("   FAIL " + f)
    if an["fail"]:
        ok = False
    return lines, ok, an


def main(argv):
    args = list(argv)
    cell, body, draws, verbose = 1.0, 0.6, 3, "-v" in args
    exact = "auto"
    names = []
    i = 0
    do_all = False
    while i < len(args):
        a = args[i]
        if a == "--cell":
            cell = float(args[i + 1]); i += 1
        elif a == "--body":
            body = float(args[i + 1]); i += 1
        elif a == "--draws":
            draws = int(args[i + 1]); i += 1
        elif a == "--all":
            do_all = True
        elif a == "--exact":
            exact = args[i + 1]; i += 1
        elif not a.startswith("-"):
            names.append(a)
        i += 1
    if do_all:
        names = [x[0] for x in G.list_inputs()]
    if not names:
        print(__doc__)
        return 2
    rc = 0
    for nm in names:
        mid, m, ex, path = G.load_by_name(nm)
        lines, ok, _ = report(mid, m, ex, cell, body, draws, verbose, path, exact)
        print("\n".join(lines))
        if not ok:
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

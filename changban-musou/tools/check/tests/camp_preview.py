#!/usr/bin/env python3
"""Top-down preview of a campaign map (author camp-1). Uses the validator's Obstacles class, so the picture is what the validator sees.
usage: camp_preview.py <campaign.json> <out.png> [scale_px_per_m]
Also prints walking times (BFS on the walkable grid, 7 m/s) between consecutive key points when --route is given."""
import json, math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import validate_data as V
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FOOT = {  # approximate footprints of kit landmarks (circle r, or rect w x d)
    "altar": ("c", 8.7), "haystack": ("c", 1.5), "tent": ("c", 2.4), "tent_big": ("c", 4.4), "tent_round": ("c", 3.0),
    "ram": ("r", 4.0, 9.5), "siege_tower": ("r", 5.4, 5.4), "catapult": ("r", 3.8, 5.6), "cart": ("r", 1.6, 2.2),
    "wagon": ("r", 2.2, 3.8), "well": ("c", 1.25), "house": ("r", 9.0, 7.0), "house_big": ("r", 20.4, 17.4),
    "hall": ("r", 25.8, 19.9), "shrine": ("r", 10.4, 9.6), "stele": ("r", 2.3, 4.1), "wreck": ("r", 4.4, 14.0),
    "watchtower": ("c", 2.3), "gate_tower": ("c", 4.0), "corner_tower": ("c", 3.0), "beacon": ("c", 2.0),
    "barricade": ("r", 8.0, 1.2), "stall": ("r", 3.2, 2.3), "shop": ("r", 7.0, 7.0), "pagoda": ("c", 5.2),
}


def load(path):
    return json.load(open(path))


def camp_rect(lm):
    p = lm.get("params", {})
    size = p.get("size", 36)
    tents = p.get("tents", int(size * size / 110))
    # street along local z, tents on both sides: width about 2*(2.4*2+4)+... approximate
    length = size
    width = min(size * 0.55, 22)
    return width, length


def draw(d, out, S=4.0, extra=None):
    mp = d["map"]
    W, D = mp["size"]
    ob = V.Obstacles(mp)
    open_all = set(ob.gate_ids.keys())
    free_closed, meta = ob.grid(set(g for g, o in ob.gate_ids.items() if o), cell=1.0)
    PAD = 40
    iw, ih = int(W * S) + 2 * PAD, int(D * S) + 2 * PAD
    img = Image.new("RGB", (iw, ih), (30, 34, 30))
    dr = ImageDraw.Draw(img, "RGBA")

    def px(x, z):
        return PAD + (x + W / 2) * S, PAD + (z + D / 2) * S

    dr.rectangle([PAD, PAD, PAD + W * S, PAD + D * S], fill=(92, 98, 74))
    # flammable fields
    for f in (extra or {}).get("fields", []):
        pts = [px(*p) for p in f["poly"]]
        dr.polygon(pts, fill=(190, 160, 80, 120))
    # roads
    for r in mp.get("roads", []):
        pts = [px(*p) for p in r["path"]]
        dr.line(pts, fill=(130, 110, 80, 200), width=int(r.get("width", 4) * S))
    # water
    for wt in ob.water:
        if wt["type"] == "river":
            pts = [px(*p) for p in wt["pts"]]
            dr.line(pts, fill=(50, 90, 160, 255), width=int(wt["hw"] * 2 * S))
        else:
            dr.polygon([px(*p) for p in wt["poly"]], fill=(50, 90, 160, 255) if not wt["shallow"] else (90, 140, 170, 200))
    for w in ob.ways:
        dr.line([px(w[0], w[1]), px(w[2], w[3])], fill=(150, 110, 60, 255), width=max(2, int(w[4] * 2 * S)))
    # walls (all gates closed drawn dark red, open gates as gaps)
    segs_open = ob.wall_segments(set(g for g, o in ob.gate_ids.items() if o))
    for x0, z0, x1, z1, hw, wid in segs_open:
        dr.line([px(x0, z0), px(x1, z1)], fill=(60, 56, 52, 255), width=max(2, int(hw * 2 * S)))
    # gates: closed ones in red (centre of the gate passage), open ones as green tick
    for w in ob.walls:
        for c, width, gid in w["gates"]:
            pts, cum = w["pts"], w["cum"]
            for i in range(1, len(pts)):
                if cum[i - 1] <= c <= cum[i]:
                    f = (c - cum[i - 1]) / max(1e-9, cum[i] - cum[i - 1])
                    gx = pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f
                    gz = pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f
                    ux = (pts[i][0] - pts[i - 1][0]); uz = (pts[i][1] - pts[i - 1][1]); n = math.hypot(ux, uz)
                    ux, uz = ux / n, uz / n
                    col = (80, 220, 90, 255) if ob.gate_ids.get(gid) else (230, 60, 50, 255)
                    dr.line([px(gx - ux * width / 2, gz - uz * width / 2), px(gx + ux * width / 2, gz + uz * width / 2)], fill=col, width=3)
                    if gid:
                        dr.text(px(gx + 2, gz + 2), gid, fill=col)
    for cx, cz, r, label in ob.circles:
        a = px(cx - r, cz - r); b = px(cx + r, cz + r)
        dr.ellipse([a, b], fill=(110, 100, 90, 255))
    # landmarks
    for lm in mp.get("landmarks", []):
        t = lm["type"]; x, z = lm["pos"]
        yaw = math.radians(lm.get("yaw", 0)); sc = lm.get("scale", 1.0)
        if t == "camp":
            w, l = camp_rect(lm)
            # local z along (sin yaw, cos yaw)
            fx, fz = math.sin(yaw), math.cos(yaw)
            rx, rz = fz, -fx
            pts = []
            for a, b in ((-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2)):
                pts.append(px(x + rx * a + fx * b, z + rz * a + fz * b))
            dr.polygon(pts, fill=(200, 190, 110, 150), outline=(240, 230, 150, 255))
        elif t in FOOT:
            f = FOOT[t]
            if f[0] == "c":
                r = f[1] * sc
                dr.ellipse([px(x - r, z - r), px(x + r, z + r)], fill=(190, 150, 90, 200), outline=(255, 220, 140, 255))
            else:
                w, l = f[1] * sc, f[2] * sc
                fx, fz = math.sin(yaw), math.cos(yaw); rx, rz = fz, -fx
                pts = [px(x + rx * a + fx * b, z + rz * a + fz * b) for a, b in ((-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2))]
                dr.polygon(pts, fill=(190, 150, 90, 200), outline=(255, 220, 140, 255))
        elif t.startswith("bridge") or t in ("boat_bridge", "pier"):
            pass
        else:
            dr.ellipse([px(x - 1, z - 1), px(x + 1, z + 1)], fill=(220, 220, 120, 255))
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 10)
    except Exception:
        font = ImageFont.load_default()
    # areas
    for aid, (pos, r) in {**CHK_AREAS(d)}.items():
        a = px(pos[0] - r, pos[1] - r); b = px(pos[0] + r, pos[1] + r)
        dr.ellipse([a, b], outline=(255, 255, 255, 140), width=1)
    # bases
    for b in d["bases"]:
        x, z = b["pos"]; r = b["radius"]
        own = str(b.get("owner", "enemy"))
        col = (80, 140, 255, 255) if own in ("player", "ally", "0") else (255, 80, 70, 255)
        dr.ellipse([px(x - r, z - r), px(x + r, z + r)], outline=col, width=2)
        dr.text(px(x - r, z - r - 3), b["id"], fill=col, font=font)
    # officers
    for o in d.get("officers", []):
        x, z = o["pos"]; own = _team(o.get("team", "enemy"))
        col = (120, 200, 255, 255) if own == 0 else (255, 150, 120, 255)
        p = px(x, z)
        dr.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=col, outline=(0, 0, 0, 255))
        dr.text((p[0] + 5, p[1] - 5), o["id"] + ("*" if o.get("arrive") == "event" else ""), fill=col, font=font)
    # start
    sx, sz = d["start"]["pos"]; p = px(sx, sz)
    dr.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=(80, 255, 80, 255), outline=(0, 0, 0, 255))
    yaw = math.radians(d["start"].get("yaw", 0))
    dr.line([p, (p[0] + math.sin(yaw) * 18, p[1] + math.cos(yaw) * 18)], fill=(80, 255, 80, 255), width=2)
    # ticks
    for gx in range(int(-W / 2), int(W / 2) + 1, 20):
        q = px(gx, -D / 2); dr.line([(q[0], q[1] - 6), q], fill=(200, 200, 200, 255)); dr.text((q[0] - 8, q[1] - 18), str(gx), fill=(200, 200, 200, 255), font=font)
    for gz in range(int(-D / 2), int(D / 2) + 1, 20):
        q = px(-W / 2, gz); dr.line([(q[0] - 6, q[1]), q], fill=(200, 200, 200, 255)); dr.text((2, q[1] - 5), str(gz), fill=(200, 200, 200, 255), font=font)
    # extra marks
    for m in (extra or {}).get("marks", []):
        p = px(*m["pos"]); dr.text(p, m["text"], fill=(255, 255, 0, 255), font=font)
    img.save(out)
    return meta, ob


def _team(v):
    return V._team_val(v)


def CHK_AREAS(d):
    out = {}
    for b in d.get("bases", []):
        out[b["id"]] = (tuple(b["pos"]), b["radius"])
    mp = d["map"]
    for lm in mp.get("landmarks", []):
        if "id" in lm and ("radius" in lm or "r" in lm):
            out[lm["id"]] = (tuple(lm["pos"]), lm.get("radius", lm.get("r")))
    ar = mp.get("areas") or []
    if isinstance(ar, list):
        for a in ar:
            out[a["id"]] = (tuple(a["pos"]), a.get("radius", a.get("r", 6)))
    return out


def route_times(d, ob, stops, speed=7.0, open_gates=None):
    """BFS path length on 1 m grid between consecutive stops (list of (label, (x,z)))."""
    og = set(open_gates) if open_gates is not None else set(ob.gate_ids.keys())
    free, meta = ob.grid(og, cell=1.0)
    hx, hz, cell, nx, nz = meta
    from collections import deque
    def idx(p):
        return int((p[1] + hz) / cell), int((p[0] + hx) / cell)
    res = []
    for (la, a), (lb, b) in zip(stops, stops[1:]):
        iz, ix = idx(a)
        dist = -np.ones((nz, nx), dtype=np.float32)
        dq = deque([(iz, ix)]); dist[iz, ix] = 0
        tz, tx = idx(b)
        found = None
        while dq:
            z, x = dq.popleft()
            if (z, x) == (tz, tx):
                found = dist[z, x]; break
            for dz, dx, c in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
                zz, xx = z + dz, x + dx
                if 0 <= zz < nz and 0 <= xx < nx and free[zz, xx] and dist[zz, xx] < 0:
                    if dz and dx and not (free[z, xx] and free[zz, x]):
                        continue
                    dist[zz, xx] = dist[z, x] + c
                    dq.append((zz, xx))
        res.append((la, lb, found, None if found is None else found / speed))
    return res


if __name__ == "__main__":
    d = load(sys.argv[1])
    S = float(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 4.0
    meta, ob = draw(d, sys.argv[2], S)
    print("saved", sys.argv[2])

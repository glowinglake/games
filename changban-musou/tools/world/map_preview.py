"""map_preview.py: top-down plan of a battlefield, without the engine.

  python3 -I tools/world/map_preview.py <campaign json | maps_demo json | map block json | id> out.png [--scale 5] [--no-check] [--exact auto|on|off] [--dump obstacles.json]

Draws (x east = right, z south = down, 5 px per metre by default): walkable rectangle, cliff bands, terrain features, roads (paved grey), water (river ribbon from
path + width with the same Catmull-Rom smoothing as the baker, lakes, marsh, sea, `ways`), walls with gates (mass outline, closed leaves red, open green) and towers,
structure footprints (circles and capsules), scatter props as dots, bases (radius, owner), the start with its facing, fires, and the run times (path length / 7 m/s)
from the start to every base. A 1.8 m figure and a 20 m scale bar are always drawn. The legend says what is exact (ported from the kit .gd files) and what is approximate.
Obstacle numbers come from tools/world/mapgeo.py (compute_obstacles). WorldObstacles.compute and gdsim are used instead as soon as both exist (not yet).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mapgeo as G  # noqa: E402
import check_map as CM  # noqa: E402

OUT_M = 24.0      # metres of surroundings drawn around the walkable rectangle
PANEL_W = 420
HEAD_H = 56
FOOT_H = 70

TREE_COL = {"pine": (36, 100, 52), "pine_snow": (200, 215, 230), "fir": (30, 90, 60), "cypress": (30, 80, 60), "broadleaf": (70, 140, 60), "maple": (205, 85, 35),
            "willow": (110, 150, 70), "bamboo": (90, 160, 80), "dead": (110, 90, 70), "burnt": (50, 45, 45), "boulder": (130, 130, 130), "rock_cluster": (115, 115, 120),
            "rock_spire": (95, 95, 105)}
STYLE_COL = {"rammed": (150, 95, 60), "brick": (105, 105, 120), "stone": (125, 125, 115), "palisade": (140, 100, 50), "fence": (170, 140, 80), "ruin": (150, 130, 110)}
OWNER_COL = {"enemy": (205, 45, 45), "player": (40, 100, 215), "ally": (40, 100, 215), "neutral": (120, 120, 120), "": (120, 120, 120)}


def font(sz):
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()


F10, F12, F14, F18 = font(10), font(12), font(14), font(18)


def lighten(c, k):
    return tuple(int(v + (255 - v) * k) for v in c)


def hex2rgb(h, default=(200, 190, 150)):
    try:
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, AttributeError):
        return default


class Canvas:
    def __init__(self, m, S):
        self.m = m
        self.S = S
        wx0, wz0, wx1, wz1 = G.walk_rect(m)
        self.wx0, self.wz0, self.wx1, self.wz1 = wx0, wz0, wx1, wz1
        self.X0 = wx0 - OUT_M
        self.Z0 = wz0 - OUT_M
        self.mw = int((wx1 - wx0 + 2 * OUT_M) * S)
        self.mh = int((wz1 - wz0 + 2 * OUT_M) * S)
        self.W = self.mw + PANEL_W
        self.H = self.mh + HEAD_H + FOOT_H
        self.img = Image.new("RGB", (self.W, self.H), (245, 244, 240))
        self.d = ImageDraw.Draw(self.img)
        self.ov = None

    def P(self, x, z):
        return ((x - self.X0) * self.S, (z - self.Z0) * self.S + HEAD_H)

    def begin_overlay(self):
        self.ov = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        self.od = ImageDraw.Draw(self.ov)

    def end_overlay(self):
        base = self.img.convert("RGBA")
        base.alpha_composite(self.ov)
        self.img = base.convert("RGB")
        self.d = ImageDraw.Draw(self.img)
        self.ov = None

    def circle(self, d, x, z, r, fill=None, outline=None, width=1, min_px=1.5):
        cx, cy = self.P(x, z)
        rp = max(r * self.S, min_px)
        d.ellipse([cx - rp, cy - rp, cx + rp, cy + rp], fill=fill, outline=outline, width=width)

    def capsule(self, d, a, b, r, fill, outline=None):
        pa, pb = self.P(*a), self.P(*b)
        w = max(2, int(round(2 * r * self.S)))
        if outline:
            d.line([pa, pb], fill=outline, width=w + 2)
            rr = w / 2 + 1
            for p in (pa, pb):
                d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=outline)
        d.line([pa, pb], fill=fill, width=w)
        rr = w / 2
        for p in (pa, pb):
            d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=fill)

    def polygon(self, d, pts, fill=None, outline=None):
        d.polygon([self.P(*p) for p in pts], fill=fill, outline=outline)

    def line(self, d, pts, fill, width=1, dash=None):
        pp = [self.P(*p) for p in pts]
        if not dash:
            d.line(pp, fill=fill, width=width)
            return
        on, off = dash
        carry = 0.0
        draw_on = True
        for k in range(len(pp) - 1):
            a, b = np.array(pp[k]), np.array(pp[k + 1])
            L = float(np.linalg.norm(b - a))
            if L < 1e-6:
                continue
            u = (b - a) / L
            pos = 0.0
            while pos < L:
                seg = (on if draw_on else off) - carry
                e = min(L, pos + seg)
                if draw_on:
                    d.line([tuple(a + u * pos), tuple(a + u * e)], fill=fill, width=width)
                if pos + seg <= L:
                    draw_on = not draw_on
                    carry = 0.0
                else:
                    carry += e - pos
                pos = e

    def text(self, xz, s, fnt=F12, fill=(20, 20, 20), anchor="mm", halo=(255, 255, 255), px_off=(0, 0)):
        x, y = self.P(*xz)
        self.d.text((x + px_off[0], y + px_off[1]), s, font=fnt, fill=fill, anchor=anchor, stroke_width=2 if halo else 0, stroke_fill=halo)


def draw_ground(cv, m, th):
    S = cv.S
    d = cv.d
    gt = th.get("ground", {})
    base = hex2rgb(gt.get("tint_base", "#c7b88a"))
    inside = lighten(base, 0.45)
    # outside
    d.rectangle([0, HEAD_H, cv.mw, HEAD_H + cv.mh], fill=(172, 172, 164))
    x0, y0 = cv.P(cv.wx0, cv.wz0)
    x1, y1 = cv.P(cv.wx1, cv.wz1)
    d.rectangle([x0, y0, x1, y1], fill=inside)
    # outside hatch
    for k in range(-cv.mh, cv.mw, 14):
        d.line([(max(0, k), HEAD_H + max(0, -k)), (min(cv.mw, k + cv.mh), HEAD_H + min(cv.mh, cv.mw - k))], fill=(160, 160, 152), width=1)
    d.rectangle([x0, y0, x1, y1], fill=inside)
    # grid 20 m
    gx = math.ceil(cv.wx0 / 20.0) * 20
    while gx <= cv.wx1 + 1e-6:
        a, b = cv.P(gx, cv.wz0), cv.P(gx, cv.wz1)
        d.line([a, b], fill=lighten(base, 0.2) if gx % 100 else (120, 120, 120), width=1)
        if gx % 40 == 0:
            cv.text((gx, cv.wz0 - 2.5), str(int(gx)), F10, (90, 90, 90), halo=None)
        gx += 20
    gz = math.ceil(cv.wz0 / 20.0) * 20
    while gz <= cv.wz1 + 1e-6:
        a, b = cv.P(cv.wx0, gz), cv.P(cv.wx1, gz)
        d.line([a, b], fill=lighten(base, 0.2) if gz % 100 else (120, 120, 120), width=1)
        if gz % 40 == 0:
            cv.text((cv.wx0 - 3.5, gz), str(int(gz)), F10, (90, 90, 90), halo=None)
        gz += 20


def draw_cliffs(cv, an):
    d = cv.d
    for (bx0, bz0, bx1, bz1) in an["res"]["blocked_rects"]:
        x0, y0 = cv.P(bx0, bz0)
        x1, y1 = cv.P(bx1, bz1)
        d.rectangle([x0, y0, x1, y1], fill=(120, 100, 82))
        step = 9
        for k in range(int(x0 - (y1 - y0)), int(x1), step):
            d.line([(max(x0, k), y0 + max(0, x0 - k)), (min(x1, k + (y1 - y0)), min(y1, y0 + (x1 - k)))], fill=(95, 78, 62), width=1)
    for c in an["res"]["cliffs"]:
        ln = c["line"]
        cv.line(d, [(ln[0], ln[1]), (ln[2], ln[3])], (60, 40, 30), 3)
        mid = ((ln[0] + ln[2]) / 2, (ln[1] + ln[3]) / 2)
        cv.text(mid, "cliff %s h%d" % (c["side"].upper(), c["height"]), F10, (255, 240, 220), halo=(60, 40, 30))


def draw_water(cv, m, an):
    d = cv.d
    deep, shal = (66, 118, 190), (132, 192, 222)
    for w in an["res"]["water"]:
        poly = w.get("poly")
        if not poly:
            continue
        col = shal if w.get("shallow") else deep
        cv.polygon(d, poly, fill=col, outline=(40, 80, 140))
        if w.get("shallow"):
            xs = [q[0] for q in poly]
            zs = [q[1] for q in poly]
            for x in np.arange(min(xs), max(xs), 4.0):
                for z in np.arange(min(zs), max(zs), 4.0):
                    if G.poly_contains(poly, x, z):
                        cv.circle(d, x, z, 0.2, fill=(90, 150, 190), min_px=1)
    for w in an["res"]["water"]:
        if w.get("sea") and not w.get("poly"):
            sr = G.sea_rect(m, w["sea"], ext=OUT_M + 4)
            cv.polygon(d, [(sr[0], sr[1]), (sr[2], sr[1]), (sr[2], sr[3]), (sr[0], sr[3])], fill=deep)
    if not an["res"].get("exact"):
        for sd in an["res"]["sea"]:
            if not any(w.get("sea") == sd for w in an["res"]["water"]):
                sr = G.sea_rect(m, sd, ext=OUT_M + 4)
                cv.polygon(d, [(sr[0], sr[1]), (sr[2], sr[1]), (sr[2], sr[3]), (sr[0], sr[3])], fill=deep)
    for w in G.water_shapes(m):
        if w["kind"] == "river" and w["path"]:
            cl = G.catmull(w["path"], 8)
            cv.line(d, cl, (200, 225, 245), 1, dash=(8, 8))
            f = w.get("flow")
            if f:
                mid = cl[len(cl) // 2]
                n = math.hypot(f[0], f[1]) or 1
                a = (mid[0], mid[1])
                b = (mid[0] + f[0] / n * 8, mid[1] + f[1] / n * 8)
                cv.line(d, [a, b], (255, 255, 255), 2)
                cv.circle(d, b[0], b[1], 0.8, fill=(255, 255, 255))


def draw_roads(cv, m):
    d = cv.d
    for r in G.road_lines(m):
        w = max(2, int(r["width"] * cv.S))
        pp = [cv.P(*q) for q in r["line"]]
        if r["paved"]:
            d.line(pp, fill=(110, 110, 118), width=w + 4, joint="curve")
            d.line(pp, fill=(176, 176, 184), width=w, joint="curve")
        else:
            d.line(pp, fill=(150, 124, 88), width=w + 2, joint="curve")
            d.line(pp, fill=(196, 170, 128), width=w, joint="curve")
            if r["ruts"]:
                pass
        for q in (pp[0], pp[-1]):
            rr = w / 2
            d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], fill=(176, 176, 184) if r["paved"] else (196, 170, 128))


def draw_scatter(cv, an):
    d = cv.d
    for sc in an["res"]["scatter"]:
        kind = sc["kind"]
        col = TREE_COL.get(kind)
        if col is None:
            col = {"bush": (120, 160, 80), "crops": (210, 190, 90), "reeds": (150, 180, 100), "grass": (140, 180, 90)}.get(kind, (150, 120, 90))
        r = sc["radius"] or 0.0
        pts = sc["pts"]
        if not sc["obstacle"]:
            for (x, z, s) in pts[:2500]:
                cv.circle(d, x, z, 0.3, fill=col, min_px=1)
            continue
        for (x, z, s) in pts:
            rr = (r * s) if r else 0.5
            cv.circle(d, x, z, rr * (1.6 if kind in TREE_COL and kind not in ("boulder", "rock_cluster", "rock_spire") else 1.0), fill=col + (110,) if False else col,
                      outline=(20, 40, 20) if kind in TREE_COL else (60, 60, 60), min_px=2)


def item_color(it):
    k = it["kind"]
    t = it.get("type", "")
    if k == "wall":
        return STYLE_COL.get(it["plan"]["style"], (130, 100, 70))
    if k == "mound":
        return (150, 125, 90)
    if t in G.BLD_TYPES:
        return (182, 112, 84)
    if t in ("warship", "warship_small", "boat", "boat_bridge", "pier", "wreck"):
        return (112, 80, 52)
    if t in ("bridge_wood", "bridge_stone"):
        return (160, 130, 90)
    if t in ("watchtower", "corner_tower", "gate_tower", "beacon"):
        return (120, 70, 140)
    if t in ("tent", "tent_big", "tent_round", "camp"):
        return (214, 160, 70)
    if t in ("catapult", "ram", "siege_tower", "siege_ladder", "cart", "wagon", "barricade", "haystack"):
        return (190, 120, 40)
    return (130, 130, 130)


def draw_structures(cv, an, m):
    d = cv.d
    res = an["res"]
    circles, segs = res["circles"], res["segments"]
    # structure footprints
    for it in res["items"]:
        col = item_color(it)
        edge = (40, 30, 30) if it.get("exact", True) else (220, 40, 200)
        for si in it.get("segments", []):
            s = segs[si]
            cv.capsule(d, (s[0], s[1]), (s[2], s[3]), s[4], col, edge)
        for ci in it.get("circles", []):
            c = circles[ci]
            cv.circle(d, c[0], c[1], c[2], fill=col, outline=edge)
        for wy in it.get("ways", []):
            cv.capsule(d, (wy[0], wy[1]), (wy[2], wy[3]), wy[4], (214, 190, 140), (120, 95, 60))
    # water ways (map level)
    for w in G.water_shapes(m):
        for wy in w["ways"]:
            cv.capsule(d, (wy[0], wy[1]), (wy[2], wy[3]), wy[4], (225, 210, 170), (150, 120, 80))
    # decks and links over water (map.decks / map.links): wooden rectangles
    for dk in res.get("deck_rects", []):
        x0, z0, x1, z1 = dk["rect"]
        col = (160, 118, 72) if dk["kind"] == "deck" else (196, 160, 104)
        cv.polygon(d, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], fill=col, outline=(70, 45, 20))
        zz = z0 + 1.5
        while zz < z1 - 0.2:
            cv.line(d, [(x0, zz), (x1, zz)], (120, 85, 50), 1)
            zz += 1.5
        cv.text(((x0 + x1) / 2, (z0 + z1) / 2), dk["id"], F10, (40, 20, 5))
    # walls: orientation ticks, gates, towers
    for it in res["items"]:
        if it["kind"] != "wall":
            continue
        plan = it["plan"]
        pts = plan["pts"]
        cv.line(d, pts, (255, 255, 255), 1, dash=(6, 6))
        # battlement side ticks (left of the path on the top-down map = -n)
        acc = 0.0
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            L = math.dist(a, b)
            if L < 1e-6:
                continue
            ux, uz = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            ox_, oz_ = uz, -ux
            pos = 6.0 - acc if acc < 6.0 else 0.0
            while pos < L:
                q = (a[0] + ux * pos, a[1] + uz * pos)
                cv.line(d, [q, (q[0] + ox_ * (plan["t"] / 2 + 1.6), q[1] + oz_ * (plan["t"] / 2 + 1.6))], (60, 60, 60), 1)
                pos += 10.0
            acc = (acc + L) % 10.0
        for g in plan["gates"]:
            gd = G.GATES[g["kind"]]
            dx, dz = g["dir"]
            nx, nz = -dz, dx
            hw, hd = gd["w"] / 2, gd["d"] / 2
            corners = [(g["pos"][0] + dx * sx * hw + nx * sz * hd, g["pos"][1] + dz * sx * hw + nz * sz * hd) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            cv.polygon(d, corners, outline=(0, 140, 0) if g["open"] else (200, 0, 0))
            cv.polygon(d, [corners[0], corners[1], corners[2], corners[3]], outline=(0, 140, 0) if g["open"] else (200, 0, 0))
            cv.text((g["pos"][0] + nx * (hd + 2.5), g["pos"][1] + nz * (hd + 2.5)), "%s %s %s" % (g["id"], g["kind"], "open" if g["open"] else "closed"), F10, (120, 0, 0))
        for b in plan.get("cuts", []):
            if b[2] == "broken" and b[1] - b[0] >= 0.5:
                p0, _ = G._locate(pts, plan["cum"], b[0] + 0.01)
                p1, _ = G._locate(pts, plan["cum"], b[1] - 0.01)
                cv.line(d, [p0, p1], (220, 30, 30), 2, dash=(4, 4))
        for t in plan["towers"]:
            cv.circle(d, t["pos"][0], t["pos"][1], 0.9, fill=(250, 220, 60), outline=(60, 40, 0))
        if it["id"]:
            mid, _ = G._locate(pts, plan["cum"], plan["total"] / 2)
            cv.text(mid, it["id"], F10, (60, 30, 10), px_off=(0, -9))
    # labels of landmarks with an id
    for it in res["items"]:
        if it["kind"] in ("landmark", "mound") and (it.get("id") or it["type"] in ("camp", "palace", "hall", "great")):
            pos = it["pos"]
            ext = 0.0
            for ci in it.get("circles", []):
                ext = max(ext, math.dist(pos, circles[ci][:2]) + circles[ci][2])
            for si in it.get("segments", []):
                ext = max(ext, math.dist(pos, segs[si][:2]) + segs[si][4])
            cv.text(pos, (it.get("id") or it["type"]).replace("_", " ")[:18] if it["kind"] == "landmark" else "mound", F10, (50, 20, 20), px_off=(0, -(ext * cv.S + 8) if ext > 3 else -9))


def draw_actors(cv, m, extras, an):
    d = cv.d
    # areas
    for a in m.get("areas", []):
        p = G.v2(a.get("pos"))
        cv.circle(d, p[0], p[1], float(a.get("radius", 5)), outline=(110, 110, 160))
    # fires
    for f in m.get("fires", []):
        p = G.v2(f.get("pos"))
        r = float(f.get("radius", 2.0))
        kind = f.get("kind", "camp")
        col = {"burn": (255, 80, 10), "camp": (255, 150, 30), "torch": (255, 200, 60)}.get(kind, (255, 150, 30))
        cv.circle(d, p[0], p[1], r, fill=col, outline=(150, 40, 0), min_px=3)
        if kind == "burn":
            cv.circle(d, p[0], p[1], r * 1.8, outline=(255, 90, 20))
    # bases
    for b in an["bases"]:
        col = OWNER_COL.get(b["owner"], (120, 120, 120))
        cv.circle(d, b["pos"][0], b["pos"][1], b["radius"], outline=col, width=3)
        cx, cy = cv.P(*b["pos"])
        d.line([(cx, cy), (cx, cy - 22)], fill=col, width=2)
        d.polygon([(cx, cy - 22), (cx + 14, cy - 17), (cx, cy - 12)], fill=col)
        cv.text(b["pos"], b["name"][:22], F12, col, px_off=(0, 12))
    # start
    sp = an["start"]
    yaw = math.radians(float(extras.get("start", {}).get("yaw", 0.0)))
    fx, fz = math.sin(yaw), math.cos(yaw)
    tip = (sp[0] + fx * 5.0, sp[1] + fz * 5.0)
    L = (sp[0] - fz * 1.8 - fx * 1.2, sp[1] + fx * 1.8 - fz * 1.2)
    R = (sp[0] + fz * 1.8 - fx * 1.2, sp[1] - fx * 1.8 - fz * 1.2)
    cv.polygon(d, [tip, L, R], fill=(20, 190, 60), outline=(0, 90, 20))
    cv.text(sp, "START", F12, (0, 110, 30), px_off=(0, 18))
    # a 18 m arena disc around each base would clutter: only a faint ring on the start
    cv.circle(d, sp[0], sp[1], 18.0, outline=(60, 170, 90))


def draw_runtimes(cv, extras, an):
    d = cv.d
    if "geo" not in an:
        return []
    rows = []
    sp = an["start"]
    for b in an["bases"]:
        if not b["reach"]:
            cv.text(b["pos"], "UNREACHABLE", F14, (255, 255, 255), halo=(220, 0, 0), px_off=(0, -26))
            continue
        path = CM.path_between(an, sp, b["pos"])
        if len(path) >= 2:
            cv.line(d, path, (200, 20, 200), 1, dash=(7, 5))
            mid = path[len(path) // 2]
            cv.text(mid, "%d s" % round(b["t_start"]), F12, (140, 0, 140), halo=(255, 255, 255))
        rows.append("start -> %-14s %4.0f m  %3.0f s" % (b["id"][:14], b["d_start"], b["t_start"]))
    return rows


def draw_figure_and_scale(cv):
    d = cv.d
    S = cv.S
    x = 20
    y = cv.H - 14
    # 20 m scale bar
    d.line([(x, y), (x + 20 * S, y)], fill=(0, 0, 0), width=3)
    for k in (0, 10, 20):
        d.line([(x + k * S, y - 6), (x + k * S, y + 4)], fill=(0, 0, 0), width=2)
    d.text((x + 10 * S, y - 12), "20 m", font=F12, fill=(0, 0, 0), anchor="mm")
    # 1.8 m figure (side view, true scale)
    fx = x + 20 * S + 50
    h = 1.8 * S
    d.ellipse([fx - 0.13 * S, y - h, fx + 0.13 * S, y - h + 0.26 * S], fill=(40, 40, 40))
    d.line([(fx, y - h + 0.26 * S), (fx, y - 0.85 * S)], fill=(40, 40, 40), width=max(2, int(0.35 * S)))
    d.line([(fx, y - 0.85 * S), (fx - 0.15 * S, y)], fill=(40, 40, 40), width=max(2, int(0.2 * S)))
    d.line([(fx, y - 0.85 * S), (fx + 0.15 * S, y)], fill=(40, 40, 40), width=max(2, int(0.2 * S)))
    d.line([(fx + 22, y), (fx + 22, y - h)], fill=(0, 0, 0), width=1)
    d.line([(fx + 18, y), (fx + 26, y)], fill=(0, 0, 0), width=1)
    d.line([(fx + 18, y - h), (fx + 26, y - h)], fill=(0, 0, 0), width=1)
    d.text((fx + 32, y - h / 2), "1.8 m figure", font=F12, fill=(0, 0, 0), anchor="lm")
    # soldier column 1.2 m
    sx = fx + 140
    d.line([(sx, y - 4), (sx + 1.2 * S, y - 4)], fill=(0, 0, 0), width=3)
    d.text((sx + 1.2 * S + 8, y - 4), "1.2 m soldier column", font=F12, fill=(0, 0, 0), anchor="lm")


def draw_panel(cv, m, extras, an, rows, th, S):
    d = cv.d
    x = cv.mw + 14
    y = HEAD_H + 4
    d.rectangle([cv.mw, HEAD_H, cv.W, cv.H], fill=(250, 250, 247))
    d.line([(cv.mw, HEAD_H), (cv.mw, cv.H)], fill=(160, 160, 160), width=1)

    def T(s, f=F12, fill=(30, 30, 30), dy=None):
        nonlocal y
        d.text((x, y), s, font=f, fill=fill)
        y += dy if dy else f.size + 4

    res = an["res"]
    T("LEGEND (plan: x east right, z south down)", F14, (0, 0, 0))

    def sw(col, label, kind="box"):
        nonlocal y
        if kind == "box":
            d.rectangle([x, y + 1, x + 22, y + 11], fill=col, outline=(40, 40, 40))
        elif kind == "dot":
            d.ellipse([x + 6, y, x + 16, y + 10], fill=col, outline=(40, 40, 40))
        elif kind == "ring":
            d.ellipse([x + 4, y - 1, x + 18, y + 13], outline=col, width=3)
        elif kind == "line":
            d.line([(x, y + 6), (x + 22, y + 6)], fill=col, width=3)
        d.text((x + 30, y), label, font=F12, fill=(30, 30, 30))
        y += 17

    sw((172, 172, 164), "outside the walkable rectangle")
    sw((120, 100, 82), "cliff band (not walkable), cliff line")
    sw((66, 118, 190), "deep water (blocks); light = shallow (walks)")
    sw((225, 210, 170), "ways (bridge, deck, ford: re-open water)")
    sw((160, 118, 72), "deck / link rectangle over water (map.decks, map.links)")
    sw((196, 170, 128), "road (dirt)", "line")
    sw((176, 176, 184), "road (paved)", "line")
    sw((150, 95, 60), "wall footprint (colour = style), ticks = battlement side")
    sw((200, 0, 0), "gate mass outline: red closed, green open", "ring")
    sw((250, 220, 60), "wall tower (leg circles drawn as footprint)", "dot")
    sw((182, 112, 84), "building footprint")
    sw((214, 160, 70), "tent / camp footprint")
    sw((112, 80, 52), "ship / boat / pier")
    sw((120, 70, 140), "tower / gate_tower landmark")
    sw((36, 100, 52), "tree (circle = trunk radius x 1.6 for show)", "dot")
    sw((130, 130, 130), "rock", "dot")
    sw((255, 150, 30), "fire (orange; big fire has outer ring)", "dot")
    sw((205, 45, 45), "base: red = enemy", "ring")
    sw((40, 100, 215), "base: blue = player / ally", "ring")
    sw((20, 190, 60), "start and facing; thin ring = 18 m arena", "box")
    sw((200, 20, 200), "run path from start (distance / 7 m/s)", "line")
    y += 6
    if res.get("exact"):
        T("EXACT: obstacles = the engine's WorldObstacles.compute", F12, (0, 100, 0))
        T("  run through gdsim (water, scatter, footprints).", F10)
        mm = res.get("exact_mismatch", [])
        T("  Python kit ports differ in %d items%s" % (len(mm), (": " + ", ".join(mm[:3])) if mm else " (none)"), F10)
    else:
        T("EXACT (ported from the kit .gd files):", F12, (0, 100, 0))
        T("  KitBuildings DIMS (parsed), KitWalls (walls, gates,", F10)
        T("  towers, bridges), KitSiege (all types, camp layout)", F10)
        T("  mounds, cliffs, water ribbon (Catmull-Rom), roads", F10)
        T("APPROXIMATE (magenta outline when a structure):", F12, (170, 0, 140))
        for a in res["approx"]:
            T("  " + a, F10)
        T("  (scatter: random positions, the engine draws its own)", F10)
    y += 6
    T("MAP", F14, (0, 0, 0))
    W, D = m.get("size", [0, 0])
    T("%s  theme %s  %dx%d m  seed %s" % (extras.get("id", "?"), m.get("theme"), W, D, m.get("seed")), F12)
    T("time %s  weather %s  legacy %s" % (m.get("time", "-"), m.get("weather", th.get("weather", "-")), m.get("legacy", "-")), F12)
    terr = ", ".join(("%s %s" % (f.get("type"), f.get("side", f.get("pos", "")))) for f in m.get("terrain", []))
    T("terrain: " + terr[:60], F10)
    if len(terr) > 60:
        T("   " + terr[60:120], F10)
    T("obstacles: %d circles, %d segments, %d water, %d gates" % (len(res["circles"]), len(res["segments"]), len(res["water"]), len(res["gates"])), F10)
    nw = len(m.get("walls", []))
    T("walls %d  landmarks %d  props %d  fires %d" % (nw, len(m.get("landmarks", [])), len(m.get("props", [])), len(m.get("fires", []))), F10)
    y += 6
    T("REACH (1 m cells, body 0.6 m, all gates open)", F14, (0, 0, 0))
    if "reach" in an:
        T("reachable %.0f%% of the rectangle; free %.0f%%; water %.0f%%" % (100 * an["walk_frac"], 100 * an["free_frac"], 100 * an["water_frac"]), F12)
        T("unreachable free pockets: %d (>= 30 cells)" % len(an["pockets"]), F12, (170, 0, 0) if an["pockets"] else (0, 100, 0))
        bad = [b["id"] for b in an["bases"] if not b["reach"]]
        T("unreachable bases: " + (", ".join(bad) if bad else "none"), F12, (170, 0, 0) if bad else (0, 100, 0))
    else:
        T("not run", F12)
    y += 6
    T("RUN TIMES (path / 7 m/s)", F14, (0, 0, 0))
    for r in rows[:14]:
        T(r, F10)
    near = [(b["id"], b["near"]) for b in an["bases"] if b.get("near")]
    if near:
        T("nearest base of each base:", F10)
        for bid, (t, oid) in near[:10]:
            T("  %-14s -> %-14s %3.0f s" % (bid[:14], oid[:14], t), F10)


def render(m, extras, S=5.0, check=True, path=None, exact="auto"):
    themes = G.load_themes()
    th = G.theme_of(m, themes)
    res0 = CM.obstacles(m, extras, path, exact, 0)
    if check:
        an = CM.analyse(m, extras, cell=1.0, body=0.6, shift=0, open_gates=True, res=res0)
        if "reach" not in an:   # start blocked: still draw
            an["res"] = res0
            an.setdefault("start", G.v2(extras.get("start", {}).get("pos")))
            an.setdefault("bases", [{"id": b.get("id"), "name": b.get("name", b.get("id")), "pos": G.v2(b.get("pos")), "radius": float(b.get("radius", 8)), "owner": b.get("owner", ""),
                                     "reach": False, "t_start": None, "d_start": None} for b in extras.get("bases", [])])
    else:
        res = res0
        an = {"res": res, "start": G.v2(extras.get("start", {}).get("pos")), "bases": [{"id": b.get("id"), "name": b.get("name", b.get("id")), "pos": G.v2(b.get("pos")),
              "radius": float(b.get("radius", 8)), "owner": b.get("owner", ""), "reach": True, "t_start": None, "d_start": None} for b in extras.get("bases", [])]}
    cv = Canvas(m, S)
    draw_ground(cv, m, th)
    draw_cliffs(cv, an)
    draw_water(cv, m, an)
    draw_roads(cv, m)
    draw_scatter(cv, an)
    draw_structures(cv, an, m)
    rows = draw_runtimes(cv, extras, an)
    draw_actors(cv, m, extras, an)
    # header and footer
    d = cv.d
    d.rectangle([0, 0, cv.W, HEAD_H - 2], fill=(35, 40, 55))
    d.text((12, 10), "%s   theme %s   %dx%d m   seed %s" % (extras.get("id", "?"), m.get("theme"), m.get("size", [0, 0])[0], m.get("size", [0, 0])[1], m.get("seed")), font=F18, fill=(255, 255, 255))
    d.text((12, 33), "top-down plan, %.0f px per metre. Run times: distance / %.0f m/s." % (S, G.HERO_SPEED), font=F12, fill=(200, 205, 220))
    d.rectangle([0, HEAD_H + cv.mh, cv.mw, cv.H], fill=(245, 244, 240))
    draw_figure_and_scale(cv)
    draw_panel(cv, m, extras, an, rows, th, S)
    # frame of the walkable rectangle
    x0, y0 = cv.P(cv.wx0, cv.wz0)
    x1, y1 = cv.P(cv.wx1, cv.wz1)
    cv.d.rectangle([x0, y0, x1, y1], outline=(0, 0, 0), width=3)
    return cv.img, an


def main(argv):
    args = list(argv)
    S = 5.0
    exact = "auto"
    check = True
    dump = None
    pos = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--scale":
            S = float(args[i + 1]); i += 1
        elif a == "--no-check":
            check = False
        elif a == "--exact":
            exact = args[i + 1]; i += 1
        elif a == "--dump":
            dump = args[i + 1]; i += 1
        else:
            pos.append(a)
        i += 1
    if len(pos) < 2:
        print(__doc__)
        return 2
    mid, m, ex, path = G.load_by_name(pos[0])
    img, an = render(m, ex, S, check, path, exact)
    img.save(pos[1])
    res = an["res"]
    msg = "%s -> %s  %dx%d px" % (mid, pos[1], img.size[0], img.size[1])
    if "reach" in an:
        bad = [b["id"] for b in an["bases"] if not b["reach"]]
        msg += "  reach %.0f%%  unreachable bases: %s  pockets: %d" % (100 * an["walk_frac"], ",".join(bad) or "none", len(an["pockets"]))
    print(msg)
    if dump:
        out = {k: res[k] for k in ("bounds", "circles", "segments", "gates", "breaks", "ids")}
        out["water"] = res["water"]
        json.dump(out, open(dump, "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

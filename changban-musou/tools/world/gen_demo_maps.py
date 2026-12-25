"""gen_demo_maps.py: writes next/game/data/maps_demo/<theme>.json (ten complete map blocks, one per theme) from small Python layout code.

  python3 -I tools/world/gen_demo_maps.py [name ...]        (no name = all ten)

The JSON files are the product: authors copy a block from them. This script is only the way they were drawn (loops for tents, houses and
palisades; the coordinates come from the layout code). Look at a map with tools/world/map_preview.py, check it with tools/world/check_map.py.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mapgeo as G  # noqa: E402

OUT = G.DEMO_DIR


# ------------------------------------------------------------------------------------------------------------------ helpers
def lm(id_, type_, x, z, yaw=0, scale=None, team=None, seed=None, **params):
    e = {"id": id_, "type": type_, "pos": [round(x, 2), round(z, 2)], "yaw": yaw}
    if scale is not None and scale != 1.0:
        e["scale"] = scale
    if team is not None:
        e["team"] = team
    if seed is not None:
        e["seed"] = seed
    if params:
        e["params"] = params
    return e


def prop(type_, x, z, yaw=0, scale=None, **params):
    e = {"type": type_, "pos": [round(x, 2), round(z, 2)], "yaw": yaw}
    if scale is not None and scale != 1.0:
        e["scale"] = scale
    if params:
        e["params"] = params
    return e


def scatter(kind, count, area, avoid=("roads", "water", "walls", "landmarks", "center"), scale=(0.8, 1.3), min_dist=3.0, seed=1):
    return {"type": "scatter", "kind": kind, "count": count, "in": area, "avoid": list(avoid), "scale": list(scale), "min_dist": min_dist, "seed": seed}


def rect(x0, z0, x1, z1):
    return {"rect": [x0, z0, x1, z1]}


def ring(x, z, r0, r1):
    return {"ring": [x, z, r0, r1]}


def circle(x, z, r):
    return {"circle": [x, z, r]}


def poly(pts):
    return {"poly": [list(p) for p in pts]}


def fire(x, z, r=2.0, kind="camp"):
    return {"pos": [round(x, 2), round(z, 2)], "radius": r, "kind": kind}


def base(id_, name, x, z, radius, owner, captain=False, style=None, gate=None):
    b = {"id": id_, "name": name, "pos": [x, z], "radius": radius, "owner": owner, "captain": captain}
    if style:
        b["style"] = style
    if gate:
        b["gate"] = gate
    return b


def wall(id_, path, style, height=None, thick=None, towers=None, gates=None, **kw):
    w = {"id": id_, "path": [list(p) for p in path], "style": style}
    if height is not None:
        w["height"] = height
    if thick is not None:
        w["thick"] = thick
    if towers:
        w["towers"] = towers
    if gates:
        w["gates"] = gates
    w.update(kw)
    return w


def road(path, width=4, ruts=True, paved=False):
    return {"path": [list(p) for p in path], "width": width, "ruts": ruts, "paved": paved}


def river_at(path, width, x):
    """(z centre, z of the north bank, z of the south bank) of a river at world x, from the real ribbon polygon (vertical line at x)."""
    pl = G.ribbon_poly(path, width, 12)
    zs = []
    n = len(pl)
    for i in range(n):
        a, b = pl[i], pl[(i + 1) % n]
        if (a[0] - x) * (b[0] - x) <= 0 and a[0] != b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            zs.append(a[1] + t * (b[1] - a[1]))
    zs.sort()
    zn, zsb = zs[0], zs[-1]
    return (zn + zsb) / 2.0, zn, zsb


def river_point(path, width, x, side):
    zc, zn, zs = river_at(path, width, x)
    return (x, zn if side == "n" else zs if side == "s" else zc)


def save(name, m, bases, start, note=None):
    d = {"map": m, "bases": bases, "start": start}
    if note:
        d = {"_note": note, **d}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(d, f, indent=1)
    print("wrote", name)


# ------------------------------------------------------------------------------------------------------------------ 1. fortress
def fortress():
    W, D = 240, 260
    cl = 80          # cliff lines at x = +-80 (inset 40)
    ZO, ZI = -40, -82   # outer wall, inner wall z
    walls = [
        # outer wall: east -> west so that the battlements face south (towards the attackers); great gate in the middle, a breach in the east part, ladders and a fire
        wall("wall_outer", [(cl + 2, ZO), (-cl - 2, ZO)], "stone", 9, 3.6, towers={"every": 54, "kind": "corner", "ids": ["tw_o1", "tw_o2", "tw_o3", "tw_o4"], "height": 15},
             gates=[{"id": "gate_outer", "at": 0.5, "kind": "great", "open": False}], broken=[[0.14, 0.2]], ladders=[[0.33, 3], [0.7, 3]], burning=[0.64], stairs=[0.37, 0.63], seed=3),
        # inner wall: brick, town gate, watch towers
        wall("wall_inner", [(cl + 2, ZI), (-cl - 2, ZI)], "brick", 9, 3.4, towers={"every": 40, "kind": "watch", "ids": ["tw_i1", "tw_i2", "tw_i3", "tw_i4", "tw_i5"]},
             gates=[{"id": "gate_inner", "at": 0.5, "kind": "town", "open": False}], broken=[[0.8, 0.87]], stairs=[0.3, 0.6], seed=4),
        # palisade wings that funnel the approach (west and east of the road, in front of the camp)
        wall("pal_w", [(-72, 50), (-34, 50), (-34, 30)], "palisade", 3.6, None, towers={"every": 40, "kind": "watch"}),
        wall("pal_e", [(72, 50), (34, 50), (34, 30)], "palisade", 3.6, None, towers={"every": 40, "kind": "watch"}),
    ]
    lms = [
        lm("camp_main", "camp", 0, 98, 0, size=44, tents=16, palisade=True, seed=7, color="blue"),
        lm("cat_1", "catapult", -52, -8, 180, loaded=True),
        lm("cat_2", "catapult", -30, 2, 180, loaded=False),
        lm("cat_3", "catapult", 30, 2, 180, loaded=True),
        lm("cat_4", "catapult", 50, -8, 180, loaded=False),
        lm("ram_1", "ram", -14, -26, 180),
        lm("ram_2", "ram", 14, -26, 180, burning=True),
        lm("st_w", "siege_tower", -62, -28, 180, ramp="up"),
        lm("st_e", "siege_tower", 40, -29, 180, ramp="down"),
        lm("barr_1", "barricade", -36, -30, 0, length=14, style="stakes"),
        lm("barr_2", "barricade", 34, -33, 0, length=10, style="stakes"),
        lm("wreck_1", "wreck", 66, -24, 40, kind="wagon"),
        lm("cart_1", "cart", -20, 22, 70, loaded=True),
        lm("cart_2", "wagon", 20, 24, 110),
        lm("hay_1", "haystack", -62, 70, 0),
        lm("hay_2", "haystack", 64, 76, 0),
        lm("tent_cmd", "tent_big", -52, 72, 180, team=0),
        # outer ward: barracks, stable yard, wells
        lm("barr_w1", "house_big", -54, -66, 0, seed=11),
        lm("barr_e1", "house_big", 54, -66, 0, seed=12),
        lm("well_o", "well", -24, -72),
        lm("hs_1", "house", -68, -70, 90, seed=3, variant=1),
        lm("hs_2", "house", 68, -70, 270, seed=4, variant=0),
        lm("wt_ward_w", "watchtower", -30, -62, 0, height=12),
        lm("wt_ward_e", "watchtower", 30, -62, 0, height=12),
        # inner court: keep hall, lions, stele, beacon
        lm("keep_hall", "hall", 0, -114, 0, bays=7, depth=3, seed=1),
        lm("lion_w", "stone_lion", -22, -100, 0, seed=1),
        lm("lion_e", "stone_lion", 22, -100, 0, seed=2),
        lm("stele_k", "stele", -40, -104, 0),
        lm("beacon_k", "beacon", 62, -110, 0),
        lm("tower_k1", "corner_tower", -64, -116, 0, height=16),
        lm("tower_k2", "corner_tower", 64, -96, 0, height=16),
    ]
    props = [
        scatter("pine", 36, rect(-78, -128, -52, 128), min_dist=6.5, seed=1, scale=(0.9, 1.4)),
        scatter("pine", 36, rect(52, -128, 78, 128), min_dist=6.5, seed=2, scale=(0.9, 1.4)),
        scatter("rock_cluster", 12, rect(-78, -126, -58, 124), min_dist=14, seed=3, scale=(0.9, 1.6)),
        scatter("rock_cluster", 12, rect(58, -126, 78, 124), min_dist=14, seed=4, scale=(0.9, 1.6)),
        scatter("rock_spire", 6, rect(-78, -60, 78, 120), min_dist=24, seed=5, scale=(0.8, 1.3)),
        scatter("boulder", 30, rect(-78, 10, 78, 128), min_dist=7, seed=6, scale=(0.6, 1.4)),
        scatter("bush", 80, rect(-78, 0, 78, 128), avoid=("roads", "water", "walls", "landmarks", "center"), min_dist=3, seed=7, scale=(0.8, 1.2)),
        scatter("bush", 40, rect(-78, -128, 78, -20), min_dist=4, seed=8),
        scatter("arrows", 14, rect(-70, -38, 70, -14), avoid=("roads", "walls", "landmarks"), min_dist=5, seed=9, scale=(1, 1)),
        scatter("shields", 6, rect(-60, -36, 60, -16), avoid=("roads", "walls", "landmarks"), min_dist=9, seed=10, scale=(1, 1)),
        prop("corpses_pile", -8, -34, 20, size=1.2), prop("corpses_pile", 14, -32, 100, size=1.0), prop("corpses_pile", 58, -34, 0, size=1.4),
        prop("banner_pole", -14, 58, 0, team=0), prop("banner_pole", 14, 58, 0, team=0),
        prop("banner_pole", -14, -50, 0, team=1), prop("banner_pole", 14, -50, 0, team=1),
        prop("banner_pole", -12, -74, 0, team=1), prop("banner_pole", 12, -74, 0, team=1),
        prop("brazier", -9, -66), prop("brazier", 9, -66), prop("brazier", -8, -92), prop("brazier", 8, -92),
        prop("barrel", -30, -77, count=3), prop("crate", -26, -76, count=2), prop("barrel", 30, -77, count=2), prop("crate", 34, -76, count=3),
        prop("lantern_post", -6, -102), prop("lantern_post", 6, -102),
    ]
    fires = [fire(-44, 26), fire(44, 28), fire(0, 62), fire(-64, -34, 2.5, "burn"), fire(34, -38, 2.0, "torch"), fire(-34, -38, 2.0, "torch"),
             fire(-8, -86, 1.5, "torch"), fire(8, -86, 1.5, "torch")]
    m = {"theme": "fortress", "size": [W, D], "seed": 9301, "time": "dawn", "sky": "fortress", "weather": "clear",
         "ground": {"base": "gravel", "trample": "loess", "patch": "rock", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 0.6}, {"type": "cliffs", "side": "w", "height": 80, "inset": 40, "terraces": 3},
                     {"type": "cliffs", "side": "e", "height": 80, "inset": 40, "terraces": 3},
                     {"type": "ridge", "side": "n", "height": 170, "dist": 50}, {"type": "ridge", "side": "s", "height": 70, "dist": 100}],
         "roads": [road([(0, 130), (0, 90), (0, 40), (0, 4), (0, ZO + 2)], 7), road([(0, ZO - 3), (0, -60), (0, ZI + 2)], 6),
                   road([(0, ZI - 3), (0, -100)], 6, True, True), road([(70, -30), (62, -4), (34, 24), (8, 46), (0, 56)], 4)],
         "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_08", "ambience": "amb_fortress"}
    bases = [base("siege_camp", "Siege Camp", 0, 98, 12, "ally", False, "camp"),
             base("outer_gate", "Great Gate", 0, -24, 12, "enemy", True, "gate", "gate_outer"),
             base("inner_gate", "Inner Gate", 0, -66, 11, "enemy", True, "gate", "gate_inner"),
             base("keep", "The Keep", 0, -94, 10, "enemy", True, "camp")]
    save("fortress", m, bases, {"pos": [0, 66], "yaw": 180},
         note="gate_outer and gate_inner start closed (Director open_gate); until then the east breach in wall_outer and the west breach in wall_inner are the way in")


# ------------------------------------------------------------------------------------------------------------------ 2. river_night
def river_night():
    W, D = 240, 220
    path = [(-150, -8), (-70, 12), (0, -6), (70, 14), (150, -4)]
    rw = 62
    xb = -40   # boat bridge column
    bs = river_point(path, rw, xb, "s")
    bn = river_point(path, rw, xb, "n")
    south_edge = lambda x: river_at(path, rw, x)[2]
    north_edge = lambda x: river_at(path, rw, x)[1]
    # ships on the river: enemy fleet north half, allied fleet south half
    ships = []
    for i, x in enumerate((-90, -8, 36, 80)):
        zc = river_at(path, rw, x)[0]
        ships.append(lm("wei_%d" % (i + 1), "warship", x, zc - 15, 90, team=1, sail="up", burning=(i == 1), seed=i + 1))
    for i, x in enumerate((-90, 6, 60)):
        zc = river_at(path, rw, x)[0]
        ships.append(lm("wu_%d" % (i + 1), "warship", x, zc + 16, 90, team=0, sail="furled" if i == 2 else "up", burning=(i == 1), seed=10 + i))
    smalls = []
    for i, (x, dz, yw) in enumerate(((-24, -1, 20), (4, 2, 160), (66, 2, 75), (-62, 3, 100), (-82, -1, 40))):
        zc = river_at(path, rw, x)[0]
        smalls.append(lm("sampan_%d" % (i + 1), "boat", x, zc + dz, yw))
    smalls.append(lm("brander_1", "warship_small", 38, river_at(path, rw, 38)[0], 95, team=0, burning=True))
    smalls.append(lm("brander_2", "warship_small", 76, river_at(path, rw, 76)[0] - 4, 88, team=0, burning=True))
    smalls.append(lm("wreck_a", "wreck", -75, river_at(path, rw, -75)[0] + 4, 20, kind="ship", burning=True))
    zs_pier = south_edge(70)
    lms = ships + smalls + [
        lm("bridge_boats", "boat_bridge", xb, (bs[1] + bn[1]) / 2, 0, count=12, **{"from": [xb, bs[1] + 1.0], "to": [xb, bn[1] - 1.0]}),
        lm("pier_s", "pier", 70, zs_pier + 2, 180, length=11),
        lm("pier_n", "pier", 20, north_edge(20) - 2, 0, length=9),
        lm("camp_south", "camp", -30, 78, 0, size=38, tents=12, palisade=True, color="blue", seed=5),
        lm("camp_north", "camp", 56, -82, 180, size=40, tents=14, palisade=True, color="red", seed=6),
        lm("tent_wu", "tent_big", 76, 70, 180, team=0),
        lm("tower_s1", "watchtower", -80, south_edge(-80) + 10, 0, height=11),
        lm("tower_s2", "watchtower", 26, south_edge(26) + 12, 0, height=11),
        lm("tower_n1", "watchtower", -74, north_edge(-74) - 10, 0, height=11),
        lm("tower_n2", "watchtower", 10, north_edge(10) - 10, 0, height=12),
                lm("cart_s", "cart", -64, 56, 20), lm("wagon_n", "wagon", -8, -62, 70), lm("hay_n", "haystack", -20, -80, 0),
        lm("hay_s", "haystack", 96, 62, 0),
    ]
    props = []
    for i in range(10):
        x = -110 + i * 24
        props.append(prop("brazier", x, south_edge(x) + 4.5))
    for i in range(9):
        x = -104 + i * 25
        props.append(prop("brazier", x, north_edge(x) - 4.5))
    props += [
        scatter("reeds", 400, poly([(-120, south_edge(-120) + 1), (120, south_edge(120) + 1), (120, south_edge(120) + 7), (-120, south_edge(-120) + 7)]), avoid=("water", "landmarks"), min_dist=0.9, seed=1, scale=(0.9, 1.25)),
        scatter("reeds", 400, poly([(-120, north_edge(-120) - 7), (120, north_edge(120) - 7), (120, north_edge(120) - 1), (-120, north_edge(-120) - 1)]), avoid=("water", "landmarks"), min_dist=0.9, seed=2, scale=(0.9, 1.25)),
        scatter("willow", 14, rect(-115, 50, 115, 105), min_dist=14, seed=3, scale=(0.9, 1.3)),
        scatter("willow", 14, rect(-115, -105, 115, -48), min_dist=14, seed=4, scale=(0.9, 1.3)),
        scatter("boulder", 14, rect(-115, -105, 115, 105), min_dist=14, seed=5, scale=(0.6, 1.2)),
        scatter("bush", 60, rect(-115, -105, 115, 105), avoid=("roads", "water", "walls", "landmarks", "center"), min_dist=4, seed=6),
        prop("crate", -66, 60, count=3), prop("barrel", -60, 62, count=2), prop("crate", 48, -60, count=2), prop("barrel", 44, -62, count=3),
        prop("banner_pole", -42, 60, team=0), prop("banner_pole", -18, 60, team=0), prop("banner_pole", 40, -66, team=1), prop("banner_pole", 72, -66, team=1),
        prop("spears", -10, 50, 30), prop("shields", 6, -48, 80), prop("arrows", 14, -44, 10),
    ]
    fires = [fire(-30, 78, 2.5), fire(56, -82, 2.5), fire(-70, 44, 1.5, "torch"), fire(100, 60, 1.5, "torch"), fire(-95, -60, 1.5, "torch")]
    walls = [wall("palisade_n", [(-110, north_edge(-110) - 14), (-60, north_edge(-60) - 14), (-20, north_edge(-20) - 14)], "palisade", 3.6, None,
                  towers={"every": 34, "kind": "watch"}, gates=[{"id": "gate_n_w", "at": 0.5, "kind": "small", "open": True}]),
             wall("palisade_n2", [(40, north_edge(40) - 12), (90, north_edge(90) - 12), (120, north_edge(120) - 12)], "palisade", 3.6, None,
                  towers={"every": 40, "kind": "watch"}, broken=[[0.45, 0.55]]),
             wall("fence_s", [(-112, south_edge(-112) + 14), (-62, south_edge(-62) + 20)], "fence", 1.4)]
    water = [{"kind": "river", "path": [list(p) for p in path], "width": rw, "depth": 3.0, "flow": [1, 0.1],
              "ways": [[-112, river_at(path, rw, -112)[0] - 5, -112, river_at(path, rw, -112)[0] + 5, 4.0]] if False else []}]
    # a ford at the far west (shallow crossing) and a second one at the east end
    fw = river_at(path, rw, -118)
    fe = river_at(path, rw, 112)
    water[0]["ways"] = [[-118, fw[1] - 1, -118, fw[2] + 1, 4.0], [112, fe[1] - 1, 112, fe[2] + 1, 4.0]]
    m = {"theme": "river_night", "size": [W, D], "seed": 9302, "time": "night", "sky": "river_night", "weather": "embers",
         "ground": {"base": "sand", "trample": "mud", "patch": "dry", "wet": 0.4, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 0.8}, {"type": "ridge", "side": "n", "height": 40, "dist": 60}, {"type": "ridge", "side": "s", "height": 30, "dist": 70},
                     {"type": "ridge", "side": "e", "height": 30, "dist": 90}, {"type": "ridge", "side": "w", "height": 30, "dist": 90}],
         "roads": [road([(-110, 96), (-70, 82), (-30, 74), (30, 70), (76, 58)], 5), road([(-30, 58), (xb, bs[1] + 4)], 4),
                   road([(xb, bn[1] - 4), (xb + 6, -60), (30, -76)], 4), road([(-118, fw[2] + 3), (-118, 70), (-100, 90)], 3.5), road([(112, fe[1] - 3), (112, -60), (80, -78)], 3.5)],
         "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_05", "ambience": "amb_river_night"}
    bases = [base("south_camp", "Wu Landing Camp", -30, 78, 12, "ally", False, "camp"),
             base("fire_pier", "Fire Pier", 70, zs_pier - 4, 10, "ally", False, "flag"),
             base("bridge_head_n", "North Bridge Head", xb, bn[1] - 10, 11, "enemy", True, "flag"),
             base("north_camp", "Wei Naval Camp", 56, -82, 12, "enemy", True, "camp")]
    save("river_night", m, bases, {"pos": [-66, 92], "yaw": 180})


# ------------------------------------------------------------------------------------------------------------------ placement helper
class Placer:
    """Keeps structure footprints apart: try_add() refuses an entry that is closer than `margin` metres to something already placed."""

    def __init__(self):
        self.shapes = []

    @staticmethod
    def shapes_of(entry):
        p = G._placement(entry)
        fp, _ = G.footprint_of(entry["type"], p)
        out = [("c", c) for c in fp["circles"]] + [("s", s) for s in fp["segments"]]
        return out

    @staticmethod
    def dist(a, b):
        ka, sa = a
        kb, sb = b
        if ka == "c" and kb == "c":
            return math.hypot(sa[0] - sb[0], sa[1] - sb[1]) - sa[2] - sb[2]
        if ka == "c":
            return G.seg_dist(sa[0], sa[1], *sb[:4]) - sa[2] - sb[4]
        if kb == "c":
            return G.seg_dist(sb[0], sb[1], *sa[:4]) - sb[2] - sa[4]
        import check_map as CM
        return CM._seg_seg_dist(sa, sb) - sa[4] - sb[4]

    def add_shapes(self, shapes):
        self.shapes.extend(shapes)

    def add(self, entry):
        self.shapes.extend(self.shapes_of(entry))

    def keepout_rect(self, x0, z0, x1, z1):
        if (x1 - x0) >= (z1 - z0):
            h = (z1 - z0) / 2.0
            self.shapes.append(("s", [x0 + h, (z0 + z1) / 2, x1 - h, (z0 + z1) / 2, h]))
        else:
            h = (x1 - x0) / 2.0
            self.shapes.append(("s", [(x0 + x1) / 2, z0 + h, (x0 + x1) / 2, z1 - h, h]))

    def keepout_walls(self, walls):
        for w in walls:
            fp, _ = G.wall_footprint(w)
            self.shapes.extend([("s", s) for s in fp["segments"]] + [("c", c) for c in fp["circles"]])

    def try_add(self, entry, margin=2.5, bounds=None):
        sh = self.shapes_of(entry)
        if bounds:
            for kind, g in sh:
                r = g[2] if kind == "c" else g[4]
                xs = [g[0]] if kind == "c" else [g[0], g[2]]
                zs = [g[1]] if kind == "c" else [g[1], g[3]]
                if min(xs) - r < bounds[0] or max(xs) + r > bounds[2] or min(zs) - r < bounds[1] or max(zs) + r > bounds[3]:
                    return False
        for a in sh:
            for b in self.shapes:
                if self.dist(a, b) < margin:
                    return False
        self.shapes.extend(sh)
        return True


def blob(cx, cz, r, seed=1, n=14, jitter=0.28):
    """Irregular closed polygon around (cx, cz) with mean radius r."""
    import random
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, math.tau) for _ in range(3)]
    pts = []
    for k in range(n):
        a = math.tau * k / n
        rr = r * (1 + jitter * (0.5 * math.sin(2 * a + ph[0]) + 0.35 * math.sin(3 * a + ph[1]) + 0.25 * math.sin(5 * a + ph[2])))
        pts.append((round(cx + rr * math.cos(a), 1), round(cz + rr * math.sin(a), 1)))
    return pts


def rect_loop_cw(x0, z0, x1, z1):
    """Closed clockwise loop (x east, z south): the battlements (left of the path) face outwards."""
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0)]


def at_frac(path, d):
    """Fraction of the path length at distance d along it."""
    tot = sum(math.dist(path[i], path[i + 1]) for i in range(len(path) - 1))
    return round(d / tot, 4)


# ------------------------------------------------------------------------------------------------------------------ plains (Changban dusk)
def plains():
    W, D = 220, 180
    riv = [(84, -95), (90, -40), (86, 20), (90, 95)]
    rwid = 10
    zr = 12
    # x of the stream at z = zr
    c = G.catmull(riv, 24)
    xr = min(c, key=lambda q: abs(q[1] - zr))[0]
    walls = [
        wall("line_n", [(-34, -56), (34, -58)], "palisade", 3.6, None, towers={"every": 34, "kind": "watch"}, broken=[[0.42, 0.56]]),
        wall("line_w", [(-72, -52), (-72, 10)], "palisade", 3.6, None, towers={"every": 40, "kind": "watch"}, broken=[[0.2, 0.3], [0.4, 0.6]]),
        wall("line_e", [(60, -44), (62, 30)], "palisade", 3.6, None, towers={"every": 40, "kind": "watch"}, broken=[[0.3, 0.4], [0.62, 0.74]]),
        wall("hamlet_wall", [(-100, -40), (-82, -40), (-82, -56)], "ruin", 4.4, 3.0, broken=[[0.42, 0.55]]),
        wall("camp_fence", [(-24, 60), (24, 62)], "fence", 1.4),
    ]
    lms = [
        lm("camp_west", "camp", -50, 44, 0, size=40, tents=14, palisade=True, color="canvas", seed=3),
        lm("camp_hill", "mound_tent", 0, 0) if False else lm("cao_tent", "tent_big", 0, -72, 180, team=1),
        lm("cao_beacon", "beacon", -14, -74, 0),
        lm("bridge", "bridge_wood", xr, zr, 90, length=18, width=5),
        lm("well_h", "well", -88, -46),
        lm("hs_1", "house", -96, -62, 0, seed=1, variant=0, ruined=True, burning=True),
        lm("hs_2", "house", -84, -66, 20, seed=2, variant=1, ruined=True, burning=True),
        lm("hs_3", "house", -66, -64, 340, seed=3, variant=2, ruined=True),
        lm("stall_h", "stall", -100, -28, 90, variant=2),
        lm("cart_h", "cart", -92, -30, 50, broken=True),
        lm("tent_e", "tent_big", 74, -62, 180, team=1),
        lm("barr_1", "barricade", -4, -26, 0, length=12, style="cheval"),
        lm("barr_2", "barricade", 30, 6, 90, length=10, style="cheval"),
        lm("hay_1", "haystack", -20, 76, 0), lm("hay_2", "haystack", 40, -30, 0, burning=True), lm("hay_3", "haystack", -70, 14, 0),
        lm("wreck_c", "wreck", 24, -10, 30, kind="wagon"),
    ]
    # wagon circle at (60, 54): 9 wagons on a ring, refugee carts
    for k in range(9):
        a = math.tau * k / 9
        lms.append(lm("wag_%d" % k, "wagon", 60 + 11 * math.cos(a), 54 + 11 * math.sin(a), math.degrees(-a) + 90, loaded=(k % 3 != 0), broken=(k == 4)))
    lms += [lm("wag_cart_%d" % k, "cart", 60 + 3.5 * math.cos(k * 2.1), 54 + 3.5 * math.sin(k * 2.1), 40 * k, loaded=True) for k in range(3)]
    props = [
        scatter("dead", 26, ring(0, 0, 40, 100), min_dist=9, seed=1, scale=(0.8, 1.3)),
        scatter("boulder", 34, ring(0, 0, 34, 104), min_dist=6, seed=2, scale=(0.6, 1.5)),
        scatter("rock_cluster", 6, ring(0, 0, 50, 104), min_dist=22, seed=3, scale=(0.8, 1.3)),
        scatter("bush", 70, rect(-108, -88, 82, 88), min_dist=4, seed=4),
        scatter("reeds", 120, poly([(80, -92), (80, 92), (84, 92), (84, -92)]), avoid=("water", "landmarks"), min_dist=1.2, seed=5, scale=(0.9, 1.2)),
        scatter("arrows", 16, rect(-70, -50, 70, 30), avoid=("roads", "walls", "landmarks"), min_dist=8, seed=6, scale=(1, 1)),
        scatter("spears", 6, rect(-60, -40, 60, 30), avoid=("roads", "walls", "landmarks"), min_dist=14, seed=7, scale=(1, 1)),
        scatter("shields", 6, rect(-60, -40, 60, 30), avoid=("roads", "walls", "landmarks"), min_dist=14, seed=8, scale=(1, 1)),
        scatter("banner_pole", 7, ring(-50, 44, 22, 28), avoid=("landmarks",), min_dist=8, seed=9, scale=(1, 1)),
        prop("corpses_pile", 18, -18, 40, size=1.2), prop("corpses_pile", -34, -8, 120, size=1.0), prop("corpses_pile", 52, 10, 0, size=1.5),
        prop("barrel", -90, -34, count=2), prop("crate", -78, -50, count=2), prop("barrel", 66, 70, count=3), prop("crate", 52, 70, count=2),
        prop("brazier", -6, -70), prop("brazier", 6, -70),
    ]
    fires = [fire(-70 + 40 * math.cos(a), 44 + 24 * math.sin(a), 2.0) for a in (0.5, 1.6, 2.7, 4.0, 5.2)]
    fires += [fire(0, -2, 2.0), fire(-90, -58, 3.0, "burn"), fire(-80, -62, 2.5, "burn"), fire(40, -30, 2.5, "burn"), fire(30, 20, 1.5, "torch"), fire(60, 54, 2.0)]
    m = {"theme": "plains", "size": [W, D], "seed": 208, "time": "dusk", "sky": "plains", "weather": "embers", "legacy": "changban",
         "ground": {"base": "dry", "trample": "mud", "patch": "leaf", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 1.0}, {"type": "ridge", "side": "all", "height": 150, "dist": 120}, {"type": "mound", "pos": [0, -72], "radius": 9, "height": 6}],
         "roads": [road([(-110, -30), (-60, -18), (0, -4), (55, 6), (xr - 12, zr), (110, 18)], 4), road([(-30, -90), (-12, -50), (0, -4), (10, 30), (22, 90)], 3),
                   road([(-50, 20), (-34, 4), (-10, -2)], 2.6), road([(60, 40), (50, 20), (40, 8)], 2.6)],
         "water": [{"kind": "river", "path": [list(p) for p in riv], "width": rwid, "depth": 1.6, "flow": [0, 1], "ways": []}],
         "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_02", "ambience": "amb_plains"}
    bases = [base("camp_west", "Refugee Camp", -50, 44, 12, "ally", False, "camp"), base("hamlet", "Burnt Hamlet", -88, -50, 10, "enemy", True, "flag"),
             base("wagon_ring", "Wagon Ring", 60, 54, 10, "enemy", True, "camp"), base("bridge_head", "Bridge Head", xr + 12, zr, 9, "ally", False, "flag")]
    save("plains", m, bases, {"pos": [-8, 2], "yaw": 90})


# ------------------------------------------------------------------------------------------------------------------ forest_fire
def forest_fire():
    W, D = 220, 220
    lms = [
        lm("camp_w", "camp", -84, 6, 90, size=30, tents=8, palisade=False, color="canvas", seed=11),
        lm("shrine_f", "shrine", 30, 48, 0, seed=1),
        lm("stone_l1", "stone_lion", 30, 70, 0, pair=True, gap=14),
        lm("tower_r", "watchtower", 4, -76, 0, height=12),
        lm("barr_r1", "barricade", -8, -62, 0, length=12, style="stakes"),
        lm("barr_r2", "barricade", 16, -62, 0, length=12, style="stakes"),
        lm("tent_r", "tent_round", 18, -80, 0, burning=True),
        lm("camp_e", "camp", 82, -14, 270, size=26, tents=7, palisade=False, color="red", seed=12),
        lm("hay_b1", "haystack", 64, 10, 0, burning=True), lm("hay_b2", "haystack", 70, 18, 0, burning=True),
        lm("wag_1", "wagon", 52, -18, 30, broken=True), lm("cart_1", "cart", 60, 30, 110, loaded=True), lm("wag_2", "wagon", -52, 40, 80, loaded=True),
        lm("wreck_f", "wreck", 40, -36, 50, kind="wagon"),
        lm("hs_f1", "house", -20, -34, 30, seed=5, variant=1, ruined=True, burning=True),
        lm("hs_f2", "house", -8, 34, 330, seed=6, variant=0, ruined=True),
        lm("well_f", "well", -34, 30),
        lm("stele_f", "stele", 36, 40, 180),
    ]
    props = [
        # the forest: broadleaf everywhere, clearings come from `center` (22 m around the start, the bases and the origin) and from the structures
        scatter("broadleaf", 560, rect(-108, -108, 108, 108), min_dist=4.8, seed=1, scale=(0.9, 1.3), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("broadleaf", 380, rect(-108, -108, 108, 108), min_dist=5.6, seed=2, scale=(1.0, 1.5), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("burnt", 160, circle(72, 8, 52), min_dist=4.4, seed=3, scale=(0.9, 1.3), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("dead", 20, rect(-108, -108, 108, 108), min_dist=12, seed=4, avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("bush", 90, rect(-108, -108, 108, 108), min_dist=3.5, seed=5, avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("boulder", 24, rect(-108, -108, 108, 108), min_dist=9, seed=6, scale=(0.6, 1.3)),
        scatter("stump", 18, rect(-108, -108, 108, 108), min_dist=9, seed=7, scale=(1, 1)),
        prop("log", -30, -20, 20, length=5), prop("log", 52, 32, 70, length=4), prop("barrel", -62, 22, count=3), prop("crate", -66, 26, count=2), prop("barrel", 98, -2, count=2),
        prop("banner_pole", -70, -4, team=0), prop("banner_pole", 78, -22, team=1), prop("banner_pole", 14, -70, team=1),
        prop("spears", -58, 18, 40), prop("arrows", 40, 20, 10), prop("shields", 20, 44, 80),
    ]
    fires = [fire(-84, 6, 2.0), fire(82, -14, 2.0), fire(70, 12, 5.5, "burn"), fire(86, 24, 6.0, "burn"), fire(58, -30, 5.0, "burn"), fire(92, -34, 5.5, "burn"),
             fire(48, 46, 4.0, "burn"), fire(100, 6, 5.0, "burn"), fire(18, -80, 3.0, "burn"), fire(-20, -34, 3.0, "burn"), fire(36, -4, 2.5, "burn"), fire(-86, 2, 1.5, "torch")]
    water = [{"kind": "lake", "poly": [list(p) for p in blob(-30, 70, 16, 4)], "depth": 2.0, "flow": [0, 0]}]
    m = {"theme": "forest_fire", "size": [W, D], "seed": 9304, "time": "dusk", "sky": "forest_fire", "weather": "ash",
         "ground": {"base": "needles", "trample": "ash", "patch": "leaf", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 1.2}, {"type": "ridge", "side": "all", "height": 90, "dist": 70}, {"type": "mound", "pos": [-8, -14], "radius": 7, "height": 5},
                     {"type": "mound", "pos": [-60, -60], "radius": 9, "height": 6}],
         "roads": [road([(-104, 14), (-84, 6), (-60, -10), (-40, -40), (-10, -60), (4, -64), (30, -50), (60, -34), (82, -16), (104, -4)], 4),
                   road([(-60, -10), (-44, 14), (-30, 40), (10, 54), (30, 54)], 3), road([(30, 54), (50, 30), (60, 10), (72, 4)], 3)],
         "water": water, "walls": [], "landmarks": lms, "props": props, "fires": fires, "music": "battle_07", "ambience": "amb_forest_fire"}
    bases = [base("west_camp", "Allied Camp", -84, 6, 12, "ally", False, "camp"), base("ridge_post", "Ridge Watch", 6, -66, 11, "enemy", True, "flag"),
             base("shrine", "Forest Shrine", 30, 63, 11, "enemy", True, "flag"), base("east_camp", "Burning Camp", 82, -14, 12, "enemy", True, "camp")]
    save("forest_fire", m, bases, {"pos": [-102, 18], "yaw": 90})


# ------------------------------------------------------------------------------------------------------------------ mountain
def mountain():
    W, D = 220, 200
    walls = [
        wall("terrace_a", [(-108, 48), (34, 48)], "stone", 5, 2.6, ladders=[[0.5, 2]], stairs=[0.15]),
        wall("terrace_b", [(108, 6), (-34, 6)], "stone", 5, 2.6, ladders=[[0.5, 2]], stairs=[0.85]),
        wall("plateau_wall", [(108, -44), (-108, -44)], "stone", 7, 3.0, towers={"every": 54, "kind": "watch", "ids": ["pt_1", "pt_2", "pt_3", "pt_4", "pt_5"], "height": 12},
             gates=[{"id": "gate_plateau", "at": at_frac([(108, -44), (-108, -44)], 108 - 62), "kind": "small", "open": False}], broken=[[0.04, 0.08]],
             ladders=[[0.3, 2], [0.62, 3]], stairs=[0.8], seed=2),
        wall("camp_wall", rect_loop_cw(-78, -94, 26, -56), "stone", 5, 2.6, towers={"every": 34, "kind": "watch"},
             gates=[{"id": "gate_camp", "at": at_frac(rect_loop_cw(-78, -94, 26, -56), 104 + 38 + 60), "kind": "town", "open": True}]),
    ]
    lms = [
        lm("camp_pl", "camp", -34, -76, 180, size=34, tents=10, palisade=False, color="red", seed=21),
        lm("tent_cmd", "tent_big", 56, -76, 180, team=1),
        lm("cat_p1", "catapult", 8, -70, 0, loaded=True), lm("cat_p2", "catapult", -92, -62, 0, loaded=False),
        lm("lad_1", "siege_ladder", -40, -41.5, 180, variant=1), lm("lad_2", "siege_ladder", -8, -41.5, 180, variant=2), lm("lad_3", "siege_ladder", 22, -41.5, 180, variant=0),
        lm("hay_p", "haystack", 70, -62, 0), lm("well_p", "well", 8, -86), lm("stele_p", "stele", 70, -92, 0),
        lm("beacon_p", "beacon", 92, -90, 0), lm("wt_p1", "watchtower", -90, -50, 0, height=11), lm("wt_p2", "watchtower", 100, -50, 0, height=11),
        lm("camp_low", "camp", 70, 84, 0, size=26, tents=6, palisade=False, color="blue", seed=22),
        lm("wt_low", "watchtower", 40, 74, 0, height=10),
        lm("barr_a", "barricade", 56, 40, 0, length=10, style="stakes"), lm("barr_b", "barricade", -56, 2, 0, length=10, style="stakes"),
        lm("cart_m", "cart", 80, 30, 60, loaded=True), lm("cart_n", "cart", -80, 28, 120, broken=True),
        lm("post_m", "tent", -76, 24, 90, team=1), lm("post_m2", "tent", -70, 30, 90, team=1),
        lm("shrine_m", "shrine", -10, 26, 0),
    ]
    props = [
        scatter("pine", 70, rect(-108, -96, 108, 96), min_dist=8, seed=1, scale=(0.9, 1.4)),
        scatter("boulder", 50, rect(-108, -40, 108, 96), min_dist=7, seed=2, scale=(0.7, 1.6)),
        scatter("rock_cluster", 14, rect(-108, -40, 108, 96), min_dist=16, seed=3, scale=(0.9, 1.6)),
        scatter("rock_spire", 6, rect(-108, -96, 108, 96), min_dist=30, seed=4, scale=(0.8, 1.3)),
        scatter("bush", 60, rect(-108, -96, 108, 96), min_dist=4, seed=5),
        prop("brazier", -64, -40), prop("brazier", 14, -40), prop("brazier", 54, -40), prop("brazier", 100, -46),
        prop("banner_pole", -20, -50, team=1), prop("banner_pole", 12, -48, team=1), prop("banner_pole", 56, -50, team=1),
        prop("barrel", -62, -84, count=3), prop("crate", -66, -80, count=3), prop("barrel", 62, -70, count=2),
        prop("arrows", -30, -36, 10), prop("shields", 10, -34, 70), prop("spears", 40, -34, 20),
    ]
    fires = [fire(-34, -74, 2.0), fire(56, -70, 2.0), fire(70, 84, 2.0), fire(-72, 28, 1.6, "camp"), fire(-90, -44, 1.5, "torch"), fire(100, -46, 1.5, "torch"), fire(-10, -46, 1.5, "torch")]
    water = [{"kind": "lake", "poly": [list(p) for p in blob(-84, -80, 9, 3)], "depth": 3.0, "flow": [0, 0]}]
    m = {"theme": "mountain", "size": [W, D], "seed": 9305, "time": "morning", "sky": "mountain", "weather": "fog",
         "ground": {"base": "grass", "trample": "rock", "patch": "gravel", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 1.6}, {"type": "ridge", "side": "all", "height": 220, "dist": 60}],
         "roads": [road([(70, 98), (68, 66), (56, 54), (40, 40), (-10, 30), (-60, 28), (-76, 20), (-72, 12), (-50, 0), (0, -10), (60, -16), (80, -30), (62, -46), (60, -60)], 4)],
         "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_09", "ambience": "amb_mountain"}
    bases = [base("lower_camp", "Lower Camp", 70, 84, 11, "ally", False, "camp"), base("mid_post", "Switchback Post", -74, 26, 10, "enemy", True, "flag"),
             base("plateau_gate", "Plateau Gate", 62, -46, 10, "enemy", True, "gate", "gate_plateau"), base("plateau_camp", "Pass Camp", -34, -72, 12, "enemy", True, "camp")]
    save("mountain", m, bases, {"pos": [70, 98], "yaw": 180})


# ------------------------------------------------------------------------------------------------------------------ snow
def snow():
    W, D = 220, 190
    loop = rect_loop_cw(-46, -18, 46, 42)
    walls = [
        wall("palisade_main", loop, "palisade", 4.2, None, towers={"every": 32, "kind": "watch", "ids": ["wt_%d" % i for i in range(1, 12)]},
             gates=[{"id": "gate_n", "at": at_frac(loop, 46), "kind": "small", "open": False}, {"id": "gate_s", "at": at_frac(loop, 92 + 60 + 46), "kind": "town", "open": False},
                    {"id": "gate_e", "at": at_frac(loop, 92 + 30), "kind": "small", "open": True}], broken=[[at_frac(loop, 92 + 60 + 92 + 30), at_frac(loop, 92 + 60 + 92 + 40)]], seed=3),
        wall("outpost_pal", rect_loop_cw(66, -64, 98, -34), "palisade", 3.6, None, towers={"every": 40, "kind": "watch"}, gates=[{"id": "gate_o", "at": at_frac(rect_loop_cw(66, -64, 98, -34), 32 + 30 + 16), "kind": "small", "open": True}]),
        wall("barricade_fence", [(-100, 62), (-70, 56)], "fence", 1.4),
    ]
    lms = [
        lm("camp_main", "camp", 0, 12, 0, size=40, tents=14, palisade=False, color="canvas", seed=31),
        lm("tent_cmd2", "tent_big", -30, 26, 90, team=0), lm("tent_rd", "tent_round", 30, -6, 0), lm("tent_rd2", "tent_round", -32, -6, 0),
        lm("hay_s1", "haystack", 36, 34, 0), lm("hay_s2", "haystack", -38, 36, 0), lm("cart_s1", "cart", 26, 32, 70, loaded=True), lm("cart_s2", "wagon", -22, 34, 100),
        lm("wt_out1", "watchtower", 62, -30, 0, height=10),
        lm("tent_o1", "tent", 76, -52, 90, team=1), lm("tent_o2", "tent", 88, -46, 270, team=1), lm("tent_o3", "tent_big", 82, -56, 180, team=1),
        lm("barr_n1", "barricade", -28, -52, 0, length=14, style="stakes"), lm("barr_n2", "barricade", 4, -58, 0, length=12, style="stakes"),
        lm("beacon_n", "beacon", -50, -76, 0), lm("tower_n", "watchtower", -4, -78, 0, height=11),
        lm("tent_pass", "tent", -20, -74, 0, team=1), lm("tent_pass2", "tent_big", 14, -78, 180, team=1),
        lm("cart_ice", "cart", -46, 52, 40, broken=True),
        lm("hs_hut", "house", 96, 40, 270, seed=2, variant=1), lm("hs_hut2", "house", 84, 62, 200, seed=3, variant=0), lm("well_h", "well", 88, 48),
    ]
    props = [
        scatter("pine_snow", 230, rect(-108, -93, 108, 93), min_dist=5.6, seed=1, scale=(0.9, 1.5), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("pine_snow", 110, ring(0, 10, 60, 110), min_dist=5.4, seed=2, scale=(1.0, 1.6), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("boulder", 30, rect(-108, -93, 108, 93), min_dist=9, seed=3, scale=(0.7, 1.5)),
        scatter("rock_cluster", 8, rect(-108, -93, 108, 93), min_dist=26, seed=4, scale=(0.9, 1.4)),
        scatter("bush", 40, rect(-108, -93, 108, 93), min_dist=5, seed=5),
        prop("brazier", -4, -22), prop("brazier", 4, -22), prop("brazier", -4, 46), prop("brazier", 4, 46), prop("brazier", 50, -4), prop("brazier", 50, 4),
        prop("banner_pole", -10, 52, team=0), prop("banner_pole", 10, 52, team=0), prop("banner_pole", 0, -70, team=1), prop("banner_pole", 74, -40, team=1),
        prop("barrel", -34, -2, count=3), prop("crate", 38, 8, count=3), prop("barrel", 20, 36, count=2), prop("crate", -14, 38, count=2),
        prop("log", -70, 44, 90, length=5), prop("stump", 58, 14), prop("stump", -62, 20), prop("arrows", -10, -42, 40), prop("shields", 12, -40, 100),
    ]
    fires = [fire(0, 12, 2.0), fire(-18, 6, 2.0), fire(18, 22, 2.0), fire(-30, 30, 1.6), fire(70, -52, 1.8), fire(84, -42, 1.8), fire(-4, -66, 1.8), fire(-20, -72, 1.6, "torch"), fire(14, -70, 1.6, "torch")]
    water = [{"kind": "lake", "poly": [list(p) for p in blob(-62, 62, 24, 5, 16, 0.25)], "depth": 0.6, "flow": [0, 0], "shallow": True}]
    m = {"theme": "snow", "size": [W, D], "seed": 9306, "time": "noon", "sky": "snow", "weather": "snow",
         "ground": {"base": "snow", "trample": "rock", "patch": "gravel", "wet": 0.0, "snow": 0.9},
         "terrain": [{"type": "hills", "amp": 1.3}, {"type": "ridge", "side": "all", "height": 190, "dist": 70}],
         "roads": [road([(110, -4), (70, 0), (50, 0)], 4), road([(0, 44), (0, 70), (-20, 90)], 4, True), road([(0, -20), (0, -50), (-6, -62), (-20, -90)], 3.6),
                   road([(70, -22), (68, -8), (52, 0)], 3), road([(50, 40), (70, 56), (86, 56)], 3)],
         "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_10", "ambience": "amb_snow"}
    bases = [base("main_camp", "Winter Camp", 0, 12, 14, "ally", False, "camp"), base("outpost", "East Outpost", 82, -48, 11, "enemy", True, "camp"),
             base("pass_watch", "Pass Watch", -4, -66, 11, "enemy", True, "flag"), base("ice_hut", "Ice Hamlet", 88, 52, 10, "enemy", True, "flag")]
    save("snow", m, bases, {"pos": [0, 72], "yaw": 180})


# ------------------------------------------------------------------------------------------------------------------ castle_town
def castle_town():
    W, D = 260, 220
    X0, Z0, X1, Z1 = -100, -80, 100, 80
    loop = rect_loop_cw(X0, Z0, X1, Z1)          # clockwise: top (x east), right (z south), bottom (x west), left (z north)
    top, right, bottom = X1 - X0, Z1 - Z0, X1 - X0
    gate_n = at_frac(loop, (0 - X0))                       # on the top edge at x = 0
    gate_e = at_frac(loop, top + (0 - Z0))                 # right edge at z = 0
    gate_s = at_frac(loop, top + right + (X1 - 0))         # bottom edge at x = 0 (the path runs west there)
    gate_w = at_frac(loop, top + right + bottom + (Z1 - 0))   # left edge at z = 0
    walls = [
        wall("town_wall", loop, "brick", 9, 3.4, towers={"every": 70, "kind": "corner"},
             gates=[{"id": "gate_n", "at": gate_n, "kind": "town", "open": False}, {"id": "gate_e", "at": gate_e, "kind": "town", "open": False},
                    {"id": "gate_s", "at": gate_s, "kind": "great", "open": True}, {"id": "gate_w", "at": gate_w, "kind": "town", "open": False}], stairs=[0.06, 0.31, 0.56, 0.81], seed=5),
    ]
    keep_loop = rect_loop_cw(22, -70, 90, -18)
    kl = sum(math.dist(keep_loop[i], keep_loop[i + 1]) for i in range(4))
    walls.append(wall("keep_wall", keep_loop, "brick", 8, 3.0, towers={"every": 80, "kind": "corner", "ids": ["kt_1", "kt_2", "kt_3", "kt_4"]},
                      gates=[{"id": "gate_keep", "at": at_frac(keep_loop, 68 + 52 + 68 + 26), "kind": "town", "open": True}], seed=6))
    # the keep gate is on the WEST edge of the compound (left edge runs north: z from -18 to -70, middle z = -44)
    pl = Placer()
    pl.keepout_walls(walls)
    lms = []

    def put(entry, margin=2.5):
        if pl.try_add(entry, margin, bounds=(X0 + 3, Z0 + 3, X1 - 3, Z1 - 3)):
            lms.append(entry)
            return True
        return False

    def fixed(entry):
        pl.add(entry)
        lms.append(entry)

    # streets as keep-out so that houses stay off them: N-S x in [-6, 6], E-W z in [-6, 6]
    pl.keepout_rect(-6, Z0, 6, Z1)
    pl.keepout_rect(X0, -6, X1, 6)
    # keep: palace facing west (yaw 270), on its courtyard
    fixed(lm("palace", "palace", 68, -44, 270))
    for e in (lm("lion_k1", "stone_lion", 46, -52, 270, seed=1), lm("lion_k2", "stone_lion", 46, -36, 270, seed=2), lm("stele_k", "stele", 30, -28, 90),
              lm("well_k", "well", 32, -62), lm("sh_k", "shrine", 80, -26, 0, seed=3)):
        put(e, 1.0)
    # town hall NW, paifang at the plaza, plaza well
    put(lm("hall_t", "hall", -52, -44, 0, bays=5, depth=4, seed=1))
    put(lm("lion_t1", "stone_lion", -62, -20, 0, seed=1), 0.5)
    put(lm("lion_t2", "stone_lion", -42, -20, 0, seed=2), 0.5)
    put(lm("stele_t", "stele", -30, -30, 0))
    fixed(lm("paifang_n", "paifang", 0, -26, 0))
    fixed(lm("paifang_s", "paifang", 0, 28, 0))
    fixed(lm("well_p", "well", 11, 11))
    fixed(lm("well_p2", "well", -11, -11))
    # market: stalls on both sides of the east-west street, east of the plaza
    for i in range(8):
        x = 22 + i * 9
        fixed(lm("stall_n%d" % i, "stall", x, -9.5, 0, seed=i + 1, variant=i % 3))
        fixed(lm("stall_s%d" % i, "stall", x + 4, 9.5, 180, seed=i + 11, variant=(i + 1) % 3))
    # shops west of the plaza
    for i in range(5):
        x = -18 - i * 12
        fixed(lm("shop_n%d" % i, "shop", x, -12.5, 0, seed=i + 1, variant=i % 3))
        fixed(lm("shop_s%d" % i, "shop", x - 4, 12.5, 180, seed=i + 7, variant=(i + 1) % 3))
    # houses in rows north-west (between hall and wall), south-west and south-east, big compounds
    put(lm("pagoda_t", "pagoda", 72, 52, 0, tiers=4), 3.0)
    put(lm("shrine_s", "shrine", -72, 50, 0, seed=4), 3.0)
    put(lm("shrine_n", "shrine", -78, -50, 0, seed=5), 3.0)
    for (id_, x, z, yaw, sd) in (("hb_1", -64, 30, 0, 11), ("hb_2", 62, 30, 0, 12), ("hb_3", -64, -66, 0, 13)):
        put(lm(id_, "house_big", x, z, yaw, seed=sd))
    seed = 1
    for z in (22, 44, 62):
        for x in range(-92, 94, 15):
            if abs(x) < 10:
                continue
            e = lm("h_%d_%d" % (z, x), "house", x + (seed % 3) - 1, z, 180 if z == 22 else (0 if z == 44 else 180), seed=seed, variant=seed % 3)
            put(e, 3.0)
            seed += 1
    for x in range(-92, -62, 15):
        put(lm("hn_%d" % x, "house", x, -22, 0, seed=seed, variant=seed % 3), 3.0)
        seed += 1
    for x in range(-92, -30, 15):
        put(lm("hn2_%d" % x, "house", x, -66, 0, seed=seed, variant=seed % 3), 3.0)
        seed += 1
    put(lm("stall_g1", "stall", 30, 40, 180, variant=0), 2.0)
    put(lm("stall_g2", "stall", 40, 40, 180, variant=1), 2.0)
    for p in ((-28, 40), (28, 24), (-20, -50), (20, -62)):
        put(lm("well_%d_%d" % p, "well", p[0], p[1]), 3.0)
    # outside: south approach fields and the river with the stone bridge to the north gate
    lms += [lm("bridge_n", "bridge_stone", 0, -95.5, 0, length=20, width=7),
            lm("hay_o1", "haystack", -50, 100, 0), lm("hay_o2", "haystack", 70, 96, 0), lm("cart_o", "cart", 20, 96, 80, loaded=True),
            lm("camp_out", "camp", -88, 97, 90, size=22, tents=5, palisade=False, color="blue", seed=41)]
    props = [
        scatter("willow", 26, rect(-98, -78, 98, 78), min_dist=12, seed=1, scale=(0.9, 1.3), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("broadleaf", 36, rect(-128, 84, 128, 108), min_dist=12, seed=2, scale=(0.9, 1.4)),
        scatter("broadleaf", 24, rect(-128, -108, 128, -86), min_dist=12, seed=3, scale=(0.9, 1.4)),
        scatter("broadleaf", 18, rect(104, -80, 128, 84), min_dist=12, seed=4), scatter("broadleaf", 18, rect(-128, -80, -104, 84), min_dist=12, seed=5),
        scatter("bush", 60, rect(-98, -78, 98, 78), min_dist=4, seed=6),
        scatter("crops", 12, rect(-124, 84, -30, 108), avoid=("roads", "landmarks"), min_dist=14, seed=7, scale=(1, 1.4)),
        scatter("crops", 12, rect(30, 84, 124, 108), avoid=("roads", "landmarks"), min_dist=14, seed=8, scale=(1, 1.4)),
        scatter("reeds", 120, poly([(-125, -105), (125, -105), (125, -103), (-125, -103)]), avoid=("water", "landmarks"), min_dist=1.2, seed=9),
    ]
    props += [prop("lantern_post", -60 + i * 20, 6.5) for i in range(7) if abs(-60 + i * 20) > 8]
    props += [prop("lantern_post", 6.5, -64 + i * 20) for i in range(7) if abs(-64 + i * 20) > 14]
    props += [prop("banner_pole", -9, 72, team=0), prop("banner_pole", 9, 72, team=0), prop("banner_pole", 9, -20, team=1), prop("banner_pole", -9, -72, team=1),
              prop("barrel", 10, 5, count=2), prop("crate", 80, -6, count=2), prop("brazier", -8, 72), prop("brazier", 8, 72)]
    water = [{"kind": "river", "path": [[-140, -97], [-60, -95], [0, -97], [60, -95], [140, -97]], "width": 14, "depth": 2.0, "flow": [1, 0], "ways": []}]
    roads = [road([(0, Z0 - 4), (0, Z1 + 4)], 10, False, True), road([(X0 - 4, 0), (X1 + 4, 0)], 10, False, True),
             road([(0, 84), (0, 118)], 8, True, False), road([(0, -84), (0, -108)], 8, True, False), road([(104, 0), (130, 4)], 6, True, False), road([(-104, 0), (-130, -4)], 6, True, False),
             road([(0, 84), (-40, 96), (-86, 94)], 4, True, False), road([(60, 0), (60, 28)], 3, False, True)]
    m = {"theme": "castle_town", "size": [W, D], "seed": 9307, "time": "noon", "sky": "castle_town", "weather": "leaves",
         "ground": {"base": "cobble", "trample": "mud", "patch": "grass", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 0.7}, {"type": "ridge", "side": "n", "height": 120, "dist": 90}, {"type": "ridge", "side": "e", "height": 90, "dist": 100},
                     {"type": "ridge", "side": "w", "height": 90, "dist": 100}, {"type": "ridge", "side": "s", "height": 60, "dist": 120}],
         "roads": roads, "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": [], "music": "battle_03", "ambience": "amb_castle_town"}
    bases = [base("south_gate", "South Gate", 0, 68, 11, "ally", False, "gate", "gate_s"), base("market", "East Market", 40, 0, 12, "enemy", True, "flag"),
             base("east_gate", "East Gate", 90, 0, 10, "enemy", True, "gate", "gate_e"), base("keep", "The Keep Court", 34, -44, 9, "enemy", True, "camp")]
    save("castle_town", m, bases, {"pos": [0, 98], "yaw": 180},
         note="gate_s is open; gate_n, gate_e, gate_w and gate_keep start closed (Director open_gate)")


# ------------------------------------------------------------------------------------------------------------------ marsh
def marsh():
    W, D = 240, 200
    moat = [(-130, -34), (-60, -31), (0, -34), (60, -31), (130, -34)]
    mw = 14
    cwall = rect_loop_cw(-52, -92, 52, -46)
    cl_len = sum(math.dist(cwall[i], cwall[i + 1]) for i in range(4))
    walls = [wall("castle_wall", cwall, "brick", 8, 3.2, towers={"every": 80, "kind": "corner", "ids": ["ct_1", "ct_2", "ct_3", "ct_4"]},
                  gates=[{"id": "gate_c", "at": at_frac(cwall, 104 + 46 + 52), "kind": "town", "open": True}, {"id": "gate_cw", "at": at_frac(cwall, 104 + 46 + 104 + 23), "kind": "postern", "open": False}], seed=7),
             wall("causeway_fence", [(-74, 44), (-74, 8)], "fence", 1.4)]
    lms = [
        lm("donjon", "pagoda", 0, -74, 0, tiers=5),
        lm("hall_c", "hall", -30, -66, 0, bays=5, depth=3, seed=1) if False else lm("keep_house", "house_big", -30, -70, 0, seed=3),
        lm("keep_house2", "house_big", 30, -70, 0, seed=4),
        lm("well_c", "well", 0, -56), lm("lion_c1", "stone_lion", -9, -54, 0, seed=1), lm("lion_c2", "stone_lion", 9, -54, 0, seed=2),
        lm("bridge_c", "bridge_stone", 0, -32, 0, length=20, width=7),
        lm("bridge_w", "bridge_wood", -92, -33, 0, length=20, width=3.6),
        lm("tower_m1", "watchtower", -44, -12, 0, height=10), lm("tower_m2", "watchtower", 44, -12, 0, height=10),
        lm("camp_r", "camp", -74, 66, 90, size=28, tents=8, palisade=False, color="blue", seed=51),
        lm("camp_i", "camp", 68, 40, 270, size=26, tents=7, palisade=False, color="red", seed=52),
        lm("pier_i", "pier", 40, 62, 0, length=8), lm("boat_1", "boat", 30, 72, 40), lm("boat_2", "boat", -20, 40, 100), lm("boat_3", "boat", 96, 8, 70),
        lm("hay_m", "haystack", -50, 52, 0), lm("cart_m", "cart", -40, 30, 60, loaded=True), lm("wreck_m", "wreck", 4, 52, 20, kind="ship"),
        lm("hut_1", "house", -20, 14, 90, seed=2, variant=1), lm("hut_2", "house", 2, 22, 0, seed=3, variant=0), lm("hut_3", "house", 14, 8, 200, seed=4, variant=2, ruined=True),
        lm("stele_m", "stele", 10, -12, 0),
    ]
    # irregular shallow pools (walkable, slow) with ground between them; two small deep ponds block
    # flooded plain: shallow pools on a loose hex grid (walkable, slow) that merge into one wet mass; islands of ground are carved around the camps, huts and towers
    islands = [(-74, 66, 22), (68, 40, 22), (-20, 14, 16), (2, 22, 16), (14, 8, 16), (-44, -12, 10), (44, -12, 10), (-98, 86, 15), (0, 14, 15), (-60, 36, 12), (86, 80, 14),
               (30, 66, 12), (-92, -10, 12), (96, -2, 12), (-30, 90, 12), (40, 90, 10)]
    water = [{"kind": "river", "path": [list(p) for p in moat], "width": mw, "depth": 2.4, "flow": [1, 0], "ways": []}]
    import random
    rnd = random.Random(9308)
    k = 0
    for row in range(-1, 8):
        for col in range(-1, 9):
            x = -115 + col * 30 + (15 if row % 2 else 0) + rnd.uniform(-5, 5)
            z = -12 + row * 26 + rnd.uniform(-5, 5)
            if z < -10 or x < -122 or x > 124 or z > 112:
                continue
            r = rnd.uniform(19, 26)
            if any(math.hypot(x - ix, z - iz) < ir + 6 for ix, iz, ir in islands):
                continue
            pts = []
            for (px, pz) in blob(x, z, r, 300 + k, 12, 0.25):
                for ix, iz, ir in islands:
                    d = math.hypot(px - ix, pz - iz)
                    if d < ir:
                        px, pz = ix + (px - ix) * ir / max(d, 0.1), iz + (pz - iz) * ir / max(d, 0.1)
                pts.append((round(px, 1), round(pz, 1)))
            water.append({"kind": "marsh", "poly": [list(p) for p in pts], "depth": 0.5, "flow": [0, 0], "shallow": True})
            k += 1
    water.append({"kind": "lake", "poly": [list(p) for p in blob(-4, 78, 10, 7, 12, 0.2)], "depth": 3.0, "flow": [0, 0]})
    props = [
        scatter("reeds", 700, rect(-118, -26, 118, 96), avoid=("landmarks", "walls"), min_dist=1.0, seed=1, scale=(0.9, 1.3)),
        scatter("willow", 34, rect(-118, -26, 118, 96), min_dist=12, seed=2, scale=(0.9, 1.4), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("willow", 12, rect(-118, -92, -58, -40), min_dist=12, seed=3, scale=(0.9, 1.4)),
        scatter("willow", 12, rect(58, -92, 118, -40), min_dist=12, seed=4, scale=(0.9, 1.4)),
        scatter("dead", 12, rect(-118, -26, 118, 96), min_dist=16, seed=5, avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("bush", 60, rect(-118, -26, 118, 96), min_dist=3, seed=6),
        scatter("boulder", 12, rect(-118, -26, 118, 96), min_dist=14, seed=7, scale=(0.6, 1.1)),
        prop("brazier", -7, -30), prop("brazier", 7, -30), prop("brazier", -7, -38), prop("brazier", 7, -38),
        prop("lantern_post", -13, -52), prop("lantern_post", 13, -60), prop("banner_pole", -48, -50, team=1), prop("banner_pole", 48, -50, team=1),
        prop("banner_pole", -56, 56, team=0), prop("banner_pole", 82, 26, team=1),
        prop("barrel", -96, 78, count=3), prop("crate", -90, 84, count=2), prop("barrel", 90, 56, count=2),
        prop("spears", -70, 50, 30), prop("shields", 62, 28, 100), prop("arrows", 8, 46, 70),
    ]
    fires = [fire(-74, 66, 2.0), fire(68, 40, 2.0), fire(-44, -8, 1.5, "torch"), fire(44, -8, 1.5, "torch"), fire(-7, -48, 1.5, "torch"), fire(7, -48, 1.5, "torch")]
    roads = [road([(-100, 84), (-74, 66), (-60, 40), (-30, 14), (-5, -8), (0, -28)], 3.4), road([(104, 54), (68, 40), (40, 18), (8, 0), (-5, -8)], 3.4),
             road([(-92, -22), (-92, -33), (-92, -44), (-70, -66), (-54, -68)], 3)]
    m = {"theme": "marsh", "size": [W, D], "seed": 9308, "time": "dusk", "sky": "marsh", "weather": "rain",
         "ground": {"base": "marsh", "trample": "mud", "patch": "grass", "wet": 0.9, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 0.5}, {"type": "mound", "pos": [0, -74], "radius": 9, "height": 7}, {"type": "ridge", "side": "n", "height": 40, "dist": 60},
                     {"type": "ridge", "side": "e", "height": 25, "dist": 90}, {"type": "ridge", "side": "w", "height": 25, "dist": 90}, {"type": "ridge", "side": "s", "height": 18, "dist": 100}],
         "roads": roads, "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_06", "ambience": "amb_marsh"}
    bases = [base("reed_camp", "Reed Camp", -74, 66, 12, "ally", False, "camp"), base("island_camp", "Island Camp", 68, 40, 12, "enemy", True, "camp"),
             base("causeway", "Causeway Huts", 0, 14, 11, "enemy", True, "flag"), base("castle_court", "Castle Court", 0, -60, 9, "enemy", True, "flag")]
    save("marsh", m, bases, {"pos": [-98, 86], "yaw": 45})


# ------------------------------------------------------------------------------------------------------------------ canyon
def canyon():
    W, D = 260, 170
    fort = rect_loop_cw(-10, 8, 36, 40)
    walls = [
        wall("fort_wall", fort, "rammed", 7, 3.0, towers={"every": 46, "kind": "corner", "ids": ["ft_1", "ft_2", "ft_3", "ft_4"]},
             gates=[{"id": "gate_fort", "at": at_frac(fort, 23), "kind": "town", "open": True}], stairs=[0.4], seed=8),
        wall("choke_w", [(-45, -52), (-45, -43)], "palisade", 3.6, None),
        wall("choke_e", [(-45, 43), (-45, 52)], "palisade", 3.6, None),
        wall("ruin_e", [(78, 40), (96, 40)], "ruin", 4.4, 3.0, broken=[[0.4, 0.55]]),
    ]
    lms = [
        lm("camp_mouth", "camp", -112, 6, 90, size=28, tents=8, palisade=False, color="blue", seed=61),
        lm("barr_c1", "barricade", -45, -22, 0, length=8, style="cheval"), lm("barr_c2", "barricade", -45, 18, 0, length=8, style="cheval"),
        lm("wag_c", "wagon", -52, 0, 70, broken=True), lm("cart_c", "cart", -38, 8, 110, loaded=True), lm("hay_c", "haystack", -54, -14, 0),
        lm("tent_f", "tent", 2, 18, 90, team=1), lm("tent_f2", "tent", 2, 26, 90, team=1), lm("tent_f3", "tent_round", 24, 20, 0), lm("well_f", "well", 24, 32),
        lm("hs_f1", "house", 14, 30, 180, seed=2, variant=0), lm("hall_f", "shrine", 0, 0, 0) if False else lm("stele_f", "stele", -4, 34, 90),
        lm("beacon", "beacon", 108, -34, 0), lm("wt_b", "watchtower", 90, -30, 0, height=12), lm("hay_b", "haystack", 98, -24, 0),
        lm("tent_b", "tent_big", 104, 2, 180, team=1), lm("camp_b", "camp", 100, 24, 270, size=24, tents=6, palisade=False, color="red", seed=62),
        lm("wt_m", "watchtower", 40, -24, 0, height=12), lm("barr_m", "barricade", 56, -4, 90, length=10, style="stakes"), lm("wag_m", "wagon", 60, 14, 20, loaded=True),
    ]
    props = [
        scatter("rock_spire", 22, rect(-126, -52, 126, -40), min_dist=14, seed=1, scale=(0.8, 1.4), avoid=("roads", "water", "walls", "landmarks")),
        scatter("rock_spire", 22, rect(-126, 40, 126, 52), min_dist=14, seed=2, scale=(0.8, 1.4), avoid=("roads", "water", "walls", "landmarks")),
        scatter("boulder", 60, rect(-126, -54, 126, 54), min_dist=7, seed=3, scale=(0.6, 1.5)),
        scatter("rock_cluster", 10, rect(-126, -54, 126, 54), min_dist=20, seed=4, scale=(0.9, 1.5)),
        scatter("dead", 20, rect(-126, -54, 126, 54), min_dist=14, seed=5),
        scatter("bush", 90, rect(-126, -54, 126, 54), min_dist=4, seed=6),
        prop("banner_pole", -100, -8, team=0), prop("banner_pole", -100, 20, team=0), prop("banner_pole", -45, 0, team=1), prop("banner_pole", 106, -10, team=1),
        prop("brazier", -48, -4), prop("brazier", -42, 4), prop("brazier", 100, -30), prop("barrel", 106, 22, count=3), prop("crate", 96, 12, count=3),
        prop("arrows", -30, 0, 40), prop("shields", 50, 4, 10), prop("spears", -20, -10, 80), prop("corpses_pile", 8, -10, 40, size=1.2),
    ]
    fires = [fire(-112, 6, 2.0), fire(100, 24, 2.0), fire(26, 28, 1.5), fire(108, -34, 2.0, "torch"), fire(-48, -2, 1.5, "torch"), fire(-42, 8, 1.5, "torch")]
    water = [{"kind": "river", "path": [[-136, -22], [-70, -14], [-10, -22], [50, -12], [136, -24]], "width": 5, "depth": 0.6, "flow": [1, 0], "shallow": True, "ways": []}]
    roads = [road([(-132, 4), (-100, 4), (-60, 2), (-45, 0), (-20, -4), (20, -4), (60, 2), (100, -6), (130, -6)], 6), road([(26, -4), (26, 10)], 3.2), road([(100, -6), (104, -32)], 3.2)]
    m = {"theme": "canyon", "size": [W, D], "seed": 9309, "time": "afternoon", "sky": "canyon", "weather": "fog",
         "ground": {"base": "loess", "trample": "gravel", "patch": "rock", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 0.5}, {"type": "cliffs", "side": "n", "height": 60, "inset": 32, "terraces": 4}, {"type": "cliffs", "side": "s", "height": 60, "inset": 32, "terraces": 4},
                     {"type": "ridge", "side": "n", "height": 90, "dist": 50}, {"type": "ridge", "side": "s", "height": 90, "dist": 50},
                     {"type": "mound", "pos": [-45, -34], "radius": 9, "height": 4}, {"type": "mound", "pos": [-45, 34], "radius": 9, "height": 4},
                     {"type": "mound", "pos": [66, -34], "radius": 10, "height": 5}],
         "roads": roads, "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_04", "ambience": "amb_canyon"}
    bases = [base("mouth_camp", "Canyon Mouth Camp", -112, 6, 12, "ally", False, "camp"), base("choke", "The Choke", -45, 0, 12, "enemy", True, "flag"),
             base("fort", "Loess Fort", 13, 4, 10, "enemy", True, "gate", "gate_fort"), base("beacon_hill", "Beacon Tower", 102, -10, 12, "enemy", True, "flag")]
    save("canyon", m, bases, {"pos": [-122, 8], "yaw": 90})


# ------------------------------------------------------------------------------------------------------------------ autumn_plateau
def autumn_plateau():
    W, D = 240, 200
    ridge = [(-112, -58), (-70, -62), (-30, -60), (10, -64), (50, -60), (90, -62), (112, -58)]
    walls = [wall("watch_line", ridge, "palisade", 3.6, None, towers={"every": 36, "kind": "watch", "ids": ["wl_%d" % i for i in range(1, 9)], "height": 11},
                  gates=[{"id": "gate_ridge", "at": 0.5, "kind": "small", "open": False}], broken=[[0.2, 0.26], [0.74, 0.8]], burning=[0.62], seed=9),
             wall("fence_pond", [(14, 40), (46, 46)], "fence", 1.4)]
    lms = [
        lm("camp_siege", "camp", 56, 58, 0, size=48, tents=20, palisade=False, color="red", seed=71),
        lm("cat_1", "catapult", -40, -34, 180, loaded=True), lm("cat_2", "catapult", -16, -30, 180, loaded=False), lm("cat_3", "catapult", 20, -32, 180, loaded=True),
        lm("cat_4", "catapult", 46, -28, 180, loaded=True), lm("ram_1", "ram", 0, -48, 180), lm("ram_2", "ram", -28, -50, 180, burning=True),
        lm("st_1", "siege_tower", -60, -44, 180, ramp="up"), lm("st_2", "siege_tower", 70, -44, 180, ramp="down"),
        lm("barr_1", "barricade", -50, -26, 0, length=14, style="stakes"), lm("barr_2", "barricade", 36, -22, 0, length=12, style="stakes"),
        lm("beacon", "beacon", 100, -76, 0), lm("camp_back", "camp", -62, -84, 0, size=26, tents=6, palisade=False, color="blue", seed=72),
        lm("tent_gen", "tent_big", 18, -86, 180, team=0), lm("hay_a", "haystack", -90, 22, 0), lm("hay_b", "haystack", 94, 40, 0), lm("hay_c", "haystack", 10, 84, 0),
        lm("cart_a", "cart", -30, 40, 70, loaded=True), lm("wag_a", "wagon", 84, 70, 100), lm("wreck_a", "wreck", -80, -20, 40, kind="wagon"),
        lm("hs_a", "house", -100, 60, 90, seed=3, variant=1), lm("hs_b", "house", -100, 80, 90, seed=4, variant=2), lm("well_a", "well", -88, 70),
        lm("shrine_a", "shrine", -20, 70, 0, seed=2),
    ]
    props = []
    groves = [(-72, 12, 26), (40, 4, 20), (-20, 56, 20), (96, 8, 18), (-96, -26, 18), (16, -8, 14)]
    for i, (x, z, r) in enumerate(groves):
        props.append(scatter("maple", int(r * r * 0.065), circle(x, z, r), min_dist=5.5, seed=10 + i, scale=(0.9, 1.4), avoid=("roads", "water", "walls", "landmarks", "center")))
    props += [
        scatter("maple", 60, rect(-116, -96, 116, 96), min_dist=12, seed=30, scale=(0.9, 1.4), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("broadleaf", 24, ring(0, 0, 90, 130), min_dist=10, seed=31, scale=(0.9, 1.3), avoid=("roads", "water", "walls", "landmarks", "center")),
        scatter("boulder", 34, rect(-116, -96, 116, 96), min_dist=9, seed=32, scale=(0.6, 1.5)),
        scatter("rock_cluster", 6, rect(-116, -96, 116, 96), min_dist=30, seed=33, scale=(0.8, 1.3)),
        scatter("bush", 120, rect(-116, -96, 116, 96), min_dist=3.5, seed=34),
        scatter("reeds", 60, circle(30, 40, 20), avoid=("landmarks",), min_dist=1.2, seed=35),
        prop("banner_pole", -14, -44, team=1), prop("banner_pole", 12, -42, team=1), prop("banner_pole", 40, 50, team=1), prop("banner_pole", 70, 50, team=1),
        prop("banner_pole", -60, -70, team=0), prop("brazier", -4, -58), prop("brazier", 4, -58), prop("barrel", 30, 90, count=3), prop("crate", 90, 80, count=3),
        prop("spears", -22, -42, 60), prop("arrows", 4, -40, 20), prop("shields", 30, -38, 100), prop("corpses_pile", -34, -52, 80, size=1.3), prop("corpses_pile", 24, -52, 10, size=1.1),
    ]
    fires = [fire(56, 58, 2.0), fire(-62, -84, 2.0), fire(100, -76, 2.0, "torch"), fire(-20, -58, 1.5, "torch"), fire(34, -62, 1.5, "torch"), fire(-60, -56, 1.5, "torch")]
    water = [{"kind": "lake", "poly": [list(p) for p in blob(30, 40, 14, 9, 14, 0.25)], "depth": 1.5, "flow": [0, 0]}]
    roads = [road([(60, 100), (56, 80), (60, 40), (36, 10), (10, -20), (4, -50), (4, -58)], 5), road([(-110, 40), (-70, 36), (-30, 34), (10, 30)], 3.6),
             road([(4, -66), (4, -90)], 4), road([(60, 40), (92, 30), (112, 20)], 3.6)]
    m = {"theme": "autumn_plateau", "size": [W, D], "seed": 9310, "time": "dusk", "sky": "autumn_plateau", "weather": "leaves",
         "ground": {"base": "dry", "trample": "leaf", "patch": "grass", "wet": 0.0, "snow": 0.0},
         "terrain": [{"type": "hills", "amp": 1.2}, {"type": "ridge", "side": "all", "height": 80, "dist": 90}, {"type": "mound", "pos": [-30, -78], "radius": 7, "height": 4},
                     {"type": "mound", "pos": [64, -78], "radius": 8, "height": 5}],
         "roads": roads, "water": water, "walls": walls, "landmarks": lms, "props": props, "fires": fires, "music": "battle_01", "ambience": "amb_plateau"}
    bases = [base("siege_camp", "Siege Camp", 56, 58, 12, "ally", False, "camp"), base("grove", "Maple Grove Clearing", -66, 10, 11, "enemy", True, "flag"),
             base("ridge_gate", "Ridge Gate", 4, -58, 11, "enemy", True, "gate", "gate_ridge"), base("beacon_ridge", "Beacon Ridge", 96, -62, 10, "enemy", True, "flag")]
    save("autumn_plateau", m, bases, {"pos": [58, 90], "yaw": 180})


GENERATORS = {"plains": plains, "fortress": fortress, "river_night": river_night, "forest_fire": forest_fire, "mountain": mountain, "snow": snow, "castle_town": castle_town, "marsh": marsh,
              "canyon": canyon, "autumn_plateau": autumn_plateau}


def main(argv):
    names = [a for a in argv if not a.startswith("-")] or list(GENERATORS)
    for n in names:
        GENERATORS[n]()


if __name__ == "__main__":
    main(sys.argv[1:])

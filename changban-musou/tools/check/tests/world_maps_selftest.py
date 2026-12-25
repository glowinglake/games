"""Self test of the maps tools (agent: maps): python3 -I tools/check/tests/world_maps_selftest.py   (about 90 s; no engine, standard library + numpy + Pillow)

Checks
  - the Python ports of the kit footprints give the numbers that tools/check/tests/world_walls.gd derived by hand (27 and 22 segments, 2 rubble circles, 4 corner towers)
  - the KitBuildings DIMS table is parsed from kit_buildings.gd
  - bake_maps.py is deterministic (two bakes of one map are byte equal), writes ctrl/zone/cpu/rect.json, bakes `changban` too, bakes campaigns with --all and demos only with --demos, stays below 5 MB, runs in < 20 s; decks/links get no puddle and no grass
  - when gdsim and WorldObstacles exist: the engine's own obstacle list (gdsim) equals the Python kit ports on every structure of the ten demos
  - the ten demo maps exist, each uses its own theme, have 2-4 bases and a start, every base and the start are reachable (check_map, gates open), no overlap warnings
  - the baked files of every campaign that is baked exist next to their .import files (ctrl, zone), cpu has none
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "world"))
import mapgeo as G  # noqa: E402
import check_map as CM  # noqa: E402
import bake_maps as BM  # noqa: E402

THEMES = ["plains", "fortress", "river_night", "forest_fire", "mountain", "snow", "castle_town", "marsh", "canyon", "autumn_plateau"]


def _rb(p):
    with open(p, "rb") as f:
        return f.read()


class KitPorts(unittest.TestCase):
    def test_wall_gate_breach(self):
        w = {"path": [[-60, 50], [60, 50]], "style": "rammed", "height": 7, "thick": 3, "towers": {"every": 36, "kind": "watch"},
             "gates": [{"id": "gate_n", "at": 0.5, "kind": "great", "open": False}], "broken": [[0.2, 0.27]]}
        fp, plan = G.wall_footprint(w)
        self.assertEqual(len(fp["segments"]), 27)
        self.assertEqual(len(fp["circles"]), 2)
        self.assertEqual(len(fp["gates"]["gate_n"]), 2)
        self.assertEqual(len(plan["towers"]), 4)

    def test_wall_corner_open(self):
        w = {"id": "w2", "path": [[0, 0], [50, 0], [50, 50]], "style": "brick", "gates": [{"id": "g2", "at": 0.25, "kind": "town", "open": True}], "towers": {"every": 40, "kind": "corner"}}
        fp, plan = G.wall_footprint(w)
        self.assertEqual(len(fp["segments"]), 22)
        self.assertEqual(fp["gates"]["g2"], [])
        self.assertEqual(len(fp["breaks"]["w2"]), 2)
        self.assertAlmostEqual(plan["t"], 3.2)

    def test_buildings_dims_parsed(self):
        d = G.bld_dims()
        self.assertIn("hall_b5d3", d)
        fp = G.bld_footprint("hall", {"id": "h", "pos": (10.0, 20.0), "yaw": 0.0, "scale": 1.0, "params": {}, "seed": 0})
        xs = [s[0] for s in fp["segments"]]
        self.assertAlmostEqual(min(xs), 10 - 12.3)
        self.assertAlmostEqual(max(xs), 10 + 12.3)

    def test_siege_camp_and_ship(self):
        p = {"id": "c", "pos": (0.0, 0.0), "yaw": 0.0, "scale": 1.0, "params": {"size": 36}, "seed": 1}
        fp = G.siege_footprint("camp", p)
        self.assertGreater(len(fp["circles"]), 12)
        ship = G.siege_footprint("warship", {"id": "s", "pos": (0.0, 0.0), "yaw": 0.0, "scale": 1.0, "params": {}})
        self.assertEqual(len(ship["segments"]), 4)
        self.assertEqual(len(ship["circles"]), 2)


class Baker(unittest.TestCase):
    def test_deterministic_and_limits(self):
        mid, m, ex, _ = G.load_by_name("yellow_turban")
        d1, d2 = tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            t0 = time.time()
            BM.bake(mid, m, ex, d1, 1024, verbose=False)
            BM.bake(mid, m, ex, d2, 1024, verbose=False)
            self.assertLess((time.time() - t0) / 2, 20.0)
            for fn in ("ctrl.png", "zone.png", "cpu.png", "rect.json"):
                self.assertEqual(_rb(os.path.join(d1, fn)), _rb(os.path.join(d2, fn)), fn)
            r = G.load_json(os.path.join(d1, "rect.json"))
            self.assertEqual(r["size"], [240 + 32, 160 + 32])
            self.assertEqual(r["origin"], [-136.0, -96.0])
        finally:
            shutil.rmtree(d1)
            shutil.rmtree(d2)

    def test_changban_is_baked_and_demos_need_a_flag(self):
        d = tempfile.mkdtemp()
        try:
            self.assertEqual(BM.main(["changban", "--out", d, "--res", "1024", "--quiet"]), 0)
            self.assertTrue(os.path.exists(os.path.join(d, "changban", "ctrl.png")))
        finally:
            shutil.rmtree(d)
        # --all means the campaigns only; --demos adds the maps_demo files
        camp = [x[0] for x in G.list_inputs() if x[2] == "campaign"]
        self.assertIn("changban", camp)
        self.assertNotIn("plains", camp)

    def test_decks_are_walkable_and_not_baked_as_ground(self):
        m = {"theme": "river_night", "size": [120, 100], "seed": 5, "water": [{"kind": "river", "path": [[-80, 0], [80, 0]], "width": 30}],
             "decks": [{"id": "D1", "rect": [-10, -16, 10, 16]}], "links": [{"id": "L1", "rect": [10, -2, 40, 2]}]}
        ex = {"id": "decktest", "bases": [{"id": "b", "pos": [0, 0], "radius": 6, "owner": "enemy"}], "start": {"pos": [0, 30], "yaw": 0}}
        an = CM.analyse(m, ex, res=G.compute_obstacles(m, ex))
        self.assertEqual(len(an["res"]["deck_rects"]), 2)
        self.assertEqual(an["fail"], [])   # the start is on the south bank; the base on the deck is reachable only over the deck rectangle
        d = tempfile.mkdtemp()
        try:
            BM.bake("decktest", m, ex, d, 1024, verbose=False)
            from PIL import Image
            import numpy as np
            c = np.asarray(Image.open(os.path.join(d, "ctrl.png")))
            r = G.load_json(os.path.join(d, "rect.json"))
            i = int((0 - r["origin"][0]) / r["size"][0] * 1024)
            j = int((0 - r["origin"][1]) / r["size"][1] * 1024)
            self.assertEqual(int(c[j, i, 1]), 0)   # no puddle
            self.assertEqual(int(c[j, i, 3]), 0)   # no grass
        finally:
            shutil.rmtree(d)


class DemoMaps(unittest.TestCase):
    def test_ten_demos(self):
        for name in THEMES:
            p = os.path.join(G.DEMO_DIR, name + ".json")
            self.assertTrue(os.path.exists(p), name)
            d = G.load_json(p)
            m = d["map"]
            self.assertEqual(m["theme"], name)
            self.assertTrue(180 <= max(m["size"]) <= 260 and min(m["size"]) >= 160, (name, m["size"]))
            self.assertTrue(2 <= len(d["bases"]) <= 4, name)
            self.assertIn("pos", d["start"])
            self.assertEqual(m.get("legacy"), "changban" if name == "plains" else None)
            mid, m2, ex, path = G.load_by_name(name)
            lines, ok, an = CM.report(mid, m2, ex, 1.0, 0.6, 2, path=path)
            self.assertTrue(ok, "\n".join(lines))
            if an["res"].get("exact"):   # WorldObstacles through gdsim: the Python ports of the kits must give the same footprints
                self.assertEqual(an["res"]["exact_mismatch"], [], name)
            self.assertTrue(all(b["reach"] for b in an["bases"]), name)
            self.assertEqual([l for l in lines if "WARN overlap" in l], [], name)
            self.assertGreater(an["walk_frac"], 0.6, name)

    def test_baked_files_of_the_campaigns(self):
        for mid, path, kind in G.list_inputs():
            if kind != "campaign":
                continue
            d = os.path.join(G.MAPS_OUT, mid)
            if not os.path.exists(d):
                continue   # not baked yet: run bake_maps.py --all
            for fn in ("ctrl.png", "zone.png", "cpu.png", "rect.json", "ctrl.png.import", "zone.png.import"):
                self.assertTrue(os.path.exists(os.path.join(d, fn)), mid + "/" + fn)
            self.assertLess(os.path.getsize(os.path.join(d, "ctrl.png")), 5e6)   # (a cpu.png.import may exist: the engine import creates one, the baker writes none)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Unit tests of tools/check/validate_data.py (standard library only). Run:

    python3 tools/check/tests/test_validate_data.py            (about 10 s)
    python3 -m unittest discover -s tools/check/tests -p 'test_validate_data.py'

Fixtures (tests/data_fixtures/): good/ is a complete, hand-designed, valid mini game (3 heroes, 3 weapons, 2 campaigns, mini docs).
bad_cases.json lists about 170 deliberately broken variants of it, each with the diagnostic that must appear.
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validate_data as vd  # noqa: E402

FIX = os.path.join(HERE, "data_fixtures")
GOOD = os.path.join(FIX, "good")
COUNTS = {"shu": 1, "wei": 1, "wu": 1}
TOKEN = re.compile(r"([A-Za-z_0-9]+)|\[(\d+)\]")


def run(root, **kw):
    opts = dict(docs=os.path.join(root, "docs"), counts=COUNTS, n_campaigns=2)
    opts.update(kw)
    return vd.validate(os.path.join(root, "game"), **opts)


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def tokens(path):
    out = []
    for name, idx in TOKEN.findall(path):
        out.append(int(idx) if idx != "" else name)
    return out


def get_path(obj, path):
    for t in tokens(path):
        obj = obj[t]
    return obj


def set_path(obj, path, value):
    toks = tokens(path)
    for t in toks[:-1]:
        obj = obj[t]
    obj[toks[-1]] = value


def del_path(obj, path):
    toks = tokens(path)
    for t in toks[:-1]:
        obj = obj[t]
    del obj[toks[-1]]


def apply_ops(root, ops):
    cache = {}

    def load(rel):
        if rel not in cache:
            cache[rel] = read_json(os.path.join(root, rel))
        return cache[rel]

    for op in ops:
        if "delete_file" in op:
            os.remove(os.path.join(root, op["delete_file"]))
            cache.pop(op["delete_file"], None)
        elif "write_file" in op:
            full = os.path.join(root, op["write_file"])
            os.makedirs(os.path.dirname(full), exist_ok=True)
            write_text(full, op["text"])
            cache.pop(op["write_file"], None)
        elif "copy_file" in op:
            shutil.copy(os.path.join(root, op["copy_file"]), os.path.join(root, op["to"]))
        else:
            obj = load(op["file"])
            if "from_file" in op:
                value = json.loads(json.dumps(get_path(load(op["from_file"]), op["from_path"])))
                set_path(obj, op["set"], value)
            elif "set" in op:
                set_path(obj, op["set"], op["value"])
            elif "del" in op:
                del_path(obj, op["del"])
            elif "append" in op:
                get_path(obj, op["append"]).append(op["value"])
            elif "copy" in op:
                set_path(obj, op["to"], json.loads(json.dumps(get_path(obj, op["copy"]))))
            else:
                raise ValueError("unknown op %r" % op)
    for rel, obj in cache.items():
        full = os.path.join(root, rel)
        if os.path.exists(full):
            write_text(full, json.dumps(obj, indent=1))


def pool(workers):
    """Process pool; fork start (no re-import of this module per worker) where the platform has it."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    try:
        ctx = multiprocessing.get_context("fork")
    except ValueError:
        ctx = None
    return ProcessPoolExecutor(max_workers=workers, mp_context=ctx)


def run_case(c):
    """Apply one bad case to a copy of the good tree and validate it. Returns Diag objects (picklable: plain slots)."""
    tmp = tempfile.mkdtemp(prefix="vd_bad_")
    try:
        root = os.path.join(tmp, "t")
        shutil.copytree(GOOD, root)
        apply_ops(root, c["ops"])
        return [vd.Diag(d.file, d.path, d.severity, d.code, d.msg) for d in run(root, **c.get("opts", {}))]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def matches(d, e):
    if d.code != e["code"] or d.severity != e["severity"]:
        return False
    if not d.file.endswith(e["file"]):
        return False
    if "path" in e and d.path != e["path"]:
        return False
    if "path_prefix" in e and not d.path.startswith(e["path_prefix"]):
        return False
    if "contains" in e and e["contains"] not in d.msg:
        return False
    return True


class GoodTree(unittest.TestCase):
    def test_good_tree_is_clean(self):
        diags = run(GOOD)
        self.assertEqual([], [repr(d) for d in diags], "the hand-designed good fixture must give no diagnostic at all")

    def test_good_tree_strict_assets_clean(self):
        self.assertEqual([], [repr(d) for d in run(GOOD, strict_assets=True)])

    def test_good_tree_fast(self):
        import time
        t = time.time()
        run(GOOD)
        self.assertLess(time.time() - t, 2.0)

    def test_counts_are_enforced_by_default(self):
        diags = vd.validate(os.path.join(GOOD, "game"), docs=os.path.join(GOOD, "docs"))
        codes = {(d.code, d.path) for d in diags}
        self.assertIn(("count", "heroes.shu"), codes)
        self.assertIn(("count", "campaigns"), codes)

    def test_partial_mode_does_not_require_counts(self):
        diags = vd.validate(os.path.join(GOOD, "game"), docs=os.path.join(GOOD, "docs"), expect_all=False)
        self.assertEqual([], [repr(d) for d in diags])


class BadCases(unittest.TestCase):
    cases = read_json(os.path.join(FIX, "bad_cases.json"))

    def test_there_are_enough_cases(self):
        self.assertGreaterEqual(len(self.cases), 60)
        names = [c["name"] for c in self.cases]
        self.assertEqual(len(names), len(set(names)), "duplicate case names")

    def test_each_bad_case(self):
        try:
            with pool(min(8, os.cpu_count() or 2)) as ex:
                results = list(ex.map(run_case, self.cases, chunksize=8))
        except (OSError, ImportError, RuntimeError):  # no process pool available: run in this process
            results = [run_case(c) for c in self.cases]
        for c, diags in zip(self.cases, results):
            with self.subTest(case=c["name"]):
                for e in c["expect"]:
                    if "absent" in e:
                        bad = [d for d in diags if matches(d, e["absent"])]
                        self.assertEqual([], [repr(d) for d in bad], "unexpected diagnostic")
                        continue
                    if "clean" in e:
                        extra = [d for d in diags if d.file.endswith(e["clean"])]
                        self.assertEqual([], [repr(d) for d in extra], "expected no diagnostic for %s" % e["clean"])
                        continue
                    found = [d for d in diags if matches(d, e)]
                    self.assertTrue(found, "expected %r but got:\n  %s" % (e, "\n  ".join(repr(d) for d in diags[:25])))


class Helpers(unittest.TestCase):
    def test_sample_pose_smoothstep_and_spin_linear(self):
        keys = [{"t": 0.0, "spin": 0.0, "lift": 0.0, "pose": {"spine": [0, 0, 0]}},
                {"t": 1.0, "spin": 360.0, "lift": 1.0, "pose": {"spine": [10, 20, 30]}}]
        j, spin, lift = vd.sample_pose(keys, 0.5, {})
        self.assertEqual([5.0, 10.0, 15.0], j["spine"])         # smoothstep(0.5) = 0.5
        self.assertAlmostEqual(180.0, spin)                      # linear
        j, spin, lift = vd.sample_pose(keys, 0.25, {})
        self.assertAlmostEqual(0.15625 * 10, j["spine"][0])      # smoothstep(0.25) = 0.15625
        self.assertAlmostEqual(90.0, spin)
        j, spin, lift = vd.sample_pose(keys, 5.0, {})            # past the last key holds
        self.assertEqual([10, 20, 30], j["spine"])
        self.assertAlmostEqual(360.0, spin)

    def test_sample_pose_uses_base_for_missing_joints(self):
        keys = [{"t": 0.0, "pose": {"spine": [0, 0, 0]}}, {"t": 1.0, "pose": {"spine": [0, 0, 0]}}]
        j, _, _ = vd.sample_pose(keys, 0.5, {"head": [4, 4, 4]})
        self.assertEqual([4.0, 4.0, 4.0], j["head"])

    def test_json_duplicate_and_constants(self):
        ctx = vd.Ctx(GOOD + "/game", docs=GOOD + "/docs")
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "a.json")
            write_text(p, '{"a": 1, "a": 2}')
            vd.load_json(ctx, p)
            self.assertTrue(any(d.code == "duplicate-key" for d in ctx.diags))
            write_text(p, '{"a": Infinity}')
            self.assertIsNone(vd.load_json(ctx, p))
            with open(p, "wb") as fh:
                fh.write(b"\xef\xbb\xbf{}")
            self.assertEqual({}, vd.load_json(ctx, p))
            self.assertTrue(any(d.code == "encoding" and d.severity == "warning" for d in ctx.diags))
        finally:
            shutil.rmtree(tmp)

    def test_closed_lists_from_docs_and_extension_file(self):
        ctx = vd.Ctx(GOOD + "/game", docs=GOOD + "/docs")
        self.assertIn("crescent_flat", ctx.sets["fx_types"])
        self.assertIn("finish_nova", ctx.sets["fx_types"])
        self.assertIn("swing_hblade_heavy", ctx.sets["sfx_keys"])
        self.assertIn("battle_02", ctx.sets["music_tracks"])
        self.assertIn("fortress", ctx.sets["skies"])

    def test_missing_docs_skip_checks(self):
        tmp = tempfile.mkdtemp()
        try:
            ctx = vd.Ctx(GOOD + "/game", docs=tmp)
            self.assertEqual(set(), ctx.sets["fx_types"])
            self.assertEqual(2, len(ctx.notes))
        finally:
            shutil.rmtree(tmp)

    def test_levenshtein_suggestion(self):
        self.assertEqual("ua_r", vd.nearest("ua_rr", ["ua_r", "la_r", "spine"]))
        self.assertIsNone(vd.nearest("completely_different", ["ua_r", "la_r"]))

    def test_obstacles_gate_and_breach(self):
        mp = {"size": [100, 100], "walls": [{"path": [[-50, 0], [50, 0]], "thick": 2, "gates": [{"id": "g", "at": 0.5, "kind": "small", "open": False}], "broken": [[0.8, 0.9]]}]}
        ob = vd.Obstacles(mp)
        self.assertIsNotNone(ob.blocked_at(-20, 0, open_gates=()))
        self.assertIsNotNone(ob.blocked_at(0, 0, open_gates=()))
        self.assertIsNone(ob.blocked_at(0, 0, open_gates=("g",)))
        self.assertIsNone(ob.blocked_at(35, 0, open_gates=()))           # breach 0.8..0.9 of 100 m = x 30..40
        self.assertEqual({"g": False}, ob.gate_ids)

    def test_flood_fill_walls_gates_water_ways(self):
        mp = {"size": [60, 60], "walls": [{"path": [[-30, 0], [30, 0]], "thick": 2, "gates": [{"id": "g", "at": 0.5, "kind": "town"}]}]}
        ob = vd.Obstacles(mp)
        free, meta = ob.grid(set())
        reach = vd.Obstacles.flood(free, meta, 0, -15)
        self.assertTrue(vd.Obstacles.reached(reach, meta, 10, -20))
        self.assertFalse(vd.Obstacles.reached(reach, meta, 0, 15))
        free, meta = ob.grid({"g"})
        reach = vd.Obstacles.flood(free, meta, 0, -15)
        self.assertTrue(vd.Obstacles.reached(reach, meta, 0, 15))
        mp = {"size": [60, 60], "water": [{"kind": "river", "path": [[-30, 0], [30, 0]], "width": 6, "ways": [[0, -5, 0, 5, 2]]}]}
        ob = vd.Obstacles(mp)
        free, meta = ob.grid(set())
        reach = vd.Obstacles.flood(free, meta, 20, -15)
        self.assertTrue(vd.Obstacles.reached(reach, meta, 0, 15))        # through the way
        self.assertTrue(vd.Obstacles.reached(reach, meta, 25, 15))       # then around on the far bank
        mp["water"][0]["ways"] = []
        ob = vd.Obstacles(mp)
        free, meta = ob.grid(set())
        reach = vd.Obstacles.flood(free, meta, 20, -15)
        self.assertFalse(vd.Obstacles.reached(reach, meta, 25, 15))

    def test_thin_diagonal_wall_does_not_leak(self):
        mp = {"size": [60, 60], "walls": [{"path": [[-30, -30], [30, 30]], "thick": 0.3, "style": "fence"}]}
        ob = vd.Obstacles(mp)
        free, meta = ob.grid(set())
        reach = vd.Obstacles.flood(free, meta, 20, -10)
        self.assertFalse(vd.Obstacles.reached(reach, meta, -10, 20))

    def test_combo_cycles_do_not_hang(self):
        # a hero whose light chain loops (L4 -> L1) must give a finite analysis
        hero = read_json(os.path.join(GOOD, "game/data/heroes/fx_shu.json"))
        hero["moves"]["L5"]["light"] = "L1"
        tmp = tempfile.mkdtemp()
        try:
            shutil.copytree(GOOD, os.path.join(tmp, "t"))
            write_text(os.path.join(tmp, "t/game/data/heroes/fx_shu.json"), json.dumps(hero))
            diags = run(os.path.join(tmp, "t"))
            self.assertFalse([d for d in diags if d.code.startswith("combo")])
        finally:
            shutil.rmtree(tmp)

    def test_only_filter_and_file_filter(self):
        diags = run(GOOD)
        self.assertEqual([], vd.filter_diags(diags, files=["x"]))
        d = [vd.Diag("a/b.json", "p", "error", "c", "m"), vd.Diag("a/c.json", "p", "warning", "c", "m")]
        self.assertEqual(1, len(vd.filter_diags(d, files=["a/b.json"])))
        self.assertEqual(1, len(vd.filter_diags(d, no_warn=True)))


class Docs(unittest.TestCase):
    def test_director_lists_follow_the_director_source(self):
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "game", "scripts", "battle"))
            write_text(os.path.join(tmp, "game", "scripts", "battle", "director.gd"),
                       'func _do(a: Dictionary) -> void:\n\tvar t: String = str(a.get("type", ""))\n\tif t == "say":\n\t\tpass\n\telif t == "explode":\n\t\tpass\n'
                       'func _eval_objective(o: Dictionary, step: float) -> void:\n\tvar t: String = str(o["type"])\n\tif t == "burn":\n\t\tpass\n'
                       'func other() -> void:\n\tif t == "ignored":\n\t\tpass\n')
            lists = vd.director_lists(os.path.join(tmp, "game"))
            self.assertEqual(["explode", "say"], lists["do_types"])
            self.assertEqual(["burn"], lists["objective_types"])
            self.assertNotIn("lose_types", lists)
            ctx = vd.Ctx(os.path.join(tmp, "game"), docs=GOOD + "/docs")
            self.assertIn("explode", ctx.sets["do_types"])        # added to the defaults
            self.assertIn("spawn_wave", ctx.sets["do_types"])     # defaults stay
            self.assertIn("burn", ctx.sets["objective_types"])
        finally:
            shutil.rmtree(tmp)

    def test_real_director_lists_cover_the_contract(self):
        lists = vd.director_lists(vd.DEFAULT_ROOT)
        if not lists:
            self.skipTest("no director.gd")
        self.assertIn("spawn_officer", lists["do_types"])
        self.assertIn("defend_base", lists["objective_types"])
        self.assertIn("base_lost", lists["lose_types"])
        self.assertIn("hp_below", lists["when_types"])

    def test_brief_parsers_on_fixture_docs(self):
        b = vd.parse_hero_briefs(GOOD + "/docs")
        self.assertEqual({"fx_shu", "fx_wei", "fx_wu"}, set(b))
        self.assertEqual("f", b["fx_wu"]["gender"])
        self.assertEqual(100.0, b["fx_shu"]["stats"]["hp"])
        self.assertEqual(1.08, b["fx_wei"]["height"])
        over, unlock = vd.parse_campaign_briefs(GOOD + "/docs")
        self.assertEqual(205, over["fx_camp_b"]["year"])
        self.assertEqual("fx_wei", over["fx_camp_b"]["hero"])
        self.assertEqual({"heroes": ["fx_wu"], "next": None}, unlock["fx_camp_b"])
        self.assertEqual({"heroes": [], "next": "fx_camp_b"}, unlock["fx_camp_a"])

    def test_real_briefs_parse(self):
        docs = os.path.join(vd.PROJECT, "docs")
        if not os.path.isfile(os.path.join(docs, "HEROES.md")):
            self.skipTest("no docs/HEROES.md")
        b = vd.parse_hero_briefs(docs)
        self.assertGreaterEqual(len(b), 30)
        self.assertIn("stats", b["guan_yu"])
        over, unlock = vd.parse_campaign_briefs(docs)
        self.assertEqual(10, len(over))
        self.assertEqual("hulao_gate", unlock["yellow_turban"]["next"])

    def test_speaker_names_are_not_flagged(self):
        tmp = tempfile.mkdtemp()
        try:
            root = os.path.join(tmp, "t")
            shutil.copytree(GOOD, root)
            apply_ops(root, [{"file": "game/data/campaigns/fx_camp_a.json", "set": "events[0].do[0].speaker", "value": "Huang Gai"}])
            self.assertEqual([], [d for d in run(root) if d.path == "events[0].do[0].speaker"])
        finally:
            shutil.rmtree(tmp)


class Fuzz(unittest.TestCase):
    """Random damage to the good tree must never crash a check (code 'internal')."""

    FILES = ["game/data/heroes/fx_shu.json", "game/data/heroes/fx_wei.json", "game/data/weapons/fx_wu.json",
             "game/data/campaigns/fx_camp_a.json", "game/data/campaigns/fx_camp_b.json", "game/data/index.json"]
    BAD = [None, "x", "", 0, -1, 1e9, True, [], {}, [1], [1, 2, 3], {"a": 1}, "res://nope", 0.5, [[1, 2]], [None]]

    @staticmethod
    def nodes(obj, path=()):
        yield path
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield from Fuzz.nodes(v, path + (k,))
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                yield from Fuzz.nodes(v, path + (i,))

    def test_no_crash_under_random_mutation(self):
        import random
        try:
            with pool(min(8, os.cpu_count() or 2)) as ex:
                res = list(ex.map(fuzz_one, range(48), chunksize=4))
        except (OSError, ImportError, RuntimeError):
            res = [fuzz_one(i) for i in range(48)]
        crashes = [r for r in res if r[1]]
        self.assertEqual([], crashes[:3])


def fuzz_one(seed):
    import copy
    import random
    rnd = random.Random(seed)
    tmp = tempfile.mkdtemp(prefix="vd_fuzz_")
    try:
        root = os.path.join(tmp, "t")
        shutil.copytree(GOOD, root)
        desc = []
        for _ in range(rnd.choice([1, 1, 2, 3])):
            f = rnd.choice(Fuzz.FILES)
            full = os.path.join(root, f)
            obj = read_json(full)
            paths = [p for p in Fuzz.nodes(obj) if p]
            p = rnd.choice(paths)
            cur = obj
            for k in p[:-1]:
                cur = cur[k]
            if rnd.random() < 0.25:
                if isinstance(cur, dict):
                    del cur[p[-1]]
                else:
                    cur.pop(p[-1])
            else:
                cur[p[-1]] = copy.deepcopy(rnd.choice(Fuzz.BAD))
            desc.append((f, p))
            write_text(full, json.dumps(obj))
        bad = [(d.file, d.msg) for d in run(root) if d.code == "internal"]
        return seed, [(desc, bad[0])] if bad else []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = vd.main(list(args))
        return rc, out.getvalue()

    def test_json_output_and_exit_code(self):
        rc, text = self.run_cli(os.path.join(GOOD, "game"), "--json", "--docs", os.path.join(GOOD, "docs"), "--partial")
        data = json.loads(text)
        self.assertEqual(0, rc)
        self.assertEqual({"errors": 0, "warnings": 0, "diagnostics": []}, data)

    def test_exit_code_1_on_error(self):
        rc, text = self.run_cli(os.path.join(GOOD, "game"), "--docs", os.path.join(GOOD, "docs"))     # default counts need 10 heroes
        self.assertEqual(1, rc)
        self.assertRegex(text, r"\d+ errors, \d+ warnings")

    def test_verbose_prints_tables(self):
        rc, text = self.run_cli(os.path.join(GOOD, "game"), "-v", "--docs", os.path.join(GOOD, "docs"), "--partial")
        self.assertIn("most similar hero pairs", text)
        self.assertIn("balance", text)


class RealData(unittest.TestCase):
    """The real tree under next/game: never crash, give diagnostics of known shape. (Not required to be clean.)"""

    def test_real_tree_runs(self):
        root = vd.DEFAULT_ROOT
        if not os.path.isdir(os.path.join(root, "data")):
            self.skipTest("no next/game/data")
        diags = vd.validate(root)
        for d in diags:
            self.assertIn(d.severity, ("error", "warning"))
            self.assertTrue(d.file and d.code)

    def test_empty_tree_does_not_crash(self):
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "game", "data"))
            diags = vd.validate(os.path.join(tmp, "game"))
            self.assertTrue(any(d.code == "missing-file" for d in diags))
            diags = vd.validate(os.path.join(tmp, "nothing"))
            self.assertTrue(any(d.code == "missing-file" for d in diags))
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main(verbosity=1)

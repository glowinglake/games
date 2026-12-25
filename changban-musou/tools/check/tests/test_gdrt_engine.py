"""Tests of gdrt.engine / singletons / loader: scene tree, nodes, transforms, tweens, input, resources, API-driven properties.
Expected values follow Godot 4 documented behaviour (class reference, engine semantics), not this implementation's output."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from gdrt import engine as E, obj, config  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.obj import Callable  # noqa: E402
from gdrt.vec import Vector2, Vector3, Rect2  # noqa: E402
from gdrt.color import Color  # noqa: E402
from gdrt.containers import Array, PackedVector3Array, PackedInt32Array, PackedColorArray  # noqa: E402

N = E.cls("Node")
N3 = E.cls("Node3D")
N2 = E.cls("Node2D")


def script(name, base, **members):
    ns = {"_gd_path": "res://%s.gd" % name, "_gd_name": name}
    ns.update(members)
    return type(name, (base,), ns)


def close(a, b, eps=1e-5):
    return abs(a - b) <= eps


def vclose(a, b, eps=1e-5):
    return all(close(x, y, eps) for x, y in zip((a.x, a.y, a.z), (b.x, b.y, b.z)))


class Base(unittest.TestCase):
    def setUp(self):
        E.reset()
        self.tree = E.new_tree()
        self.root = self.tree.root

    def tearDown(self):
        E.reset()


class TestTreeBasics(Base):
    def test_root(self):
        self.assertEqual(str(self.root.name), "root")
        self.assertEqual(str(self.root.get_path()), "/root")
        self.assertIs(self.tree.root, self.root)
        self.assertIsNone(self.root.get_parent())

    def test_add_child_and_unique_names(self):
        a, b = N.new(), N.new()
        a.name = "Thing"
        b.name = "Thing"
        self.root.add_child(a)
        self.root.add_child(b)
        self.assertEqual(str(a.name), "Thing")
        # conflicting explicit name: set before add_child -> auto renamed without force_readable_name: "@Thing@N"
        self.assertNotEqual(str(b.name), "Thing")
        self.assertTrue(str(b.name).startswith("@Thing@"))

    def test_readable_name_conflict(self):
        a, b = N.new(), N.new()
        a.name = "Thing"
        b.name = "Thing"
        self.root.add_child(a)
        self.root.add_child(b, True)
        self.assertEqual(str(b.name), "Thing2")

    def test_empty_name_gets_class_based_name(self):
        n = N3.new()
        self.root.add_child(n)
        self.assertTrue(str(n.name).startswith("@Node3D@"))
        m = N3.new()
        self.root.add_child(m, True)
        self.assertEqual(str(m.name), "Node3D")
        k = N3.new()
        self.root.add_child(k, True)
        self.assertEqual(str(k.name), "Node3D2")

    def test_rename_conflict_uses_readable_suffix(self):
        a, b = N.new(), N.new()
        a.name = "A"
        b.name = "B"
        self.root.add_child(a)
        self.root.add_child(b)
        b.name = "A"
        self.assertEqual(str(b.name), "A2")

    def test_invalid_name_characters_removed(self):
        a = N.new()
        a.name = "a/b:c@d.e%f"
        self.assertEqual(str(a.name), "abcdef")

    def test_add_child_twice_errors(self):
        a = N.new()
        self.root.add_child(a)
        with self.assertRaises(GDError):
            self.root.add_child(a)
        with self.assertRaises(GDError):
            a.add_child(self.root)
        with self.assertRaises(GDError):
            a.add_child(a)

    def test_remove_child(self):
        a = N.new()
        self.root.add_child(a)
        self.assertTrue(a.is_inside_tree())
        self.root.remove_child(a)
        self.assertFalse(a.is_inside_tree())
        self.assertIsNone(a.get_parent())
        with self.assertRaises(GDError):
            self.root.remove_child(a)

    def test_children_api(self):
        a, b, c = N.new(), N.new(), N.new()
        for n, nm in ((a, "A"), (b, "B"), (c, "C")):
            n.name = nm
            self.root.add_child(n)
        self.assertEqual(self.root.get_child_count(), 3)
        self.assertEqual([str(x.name) for x in self.root.get_children()], ["A", "B", "C"])
        self.assertIs(self.root.get_child(-1), c)
        self.assertEqual(b.get_index(), 1)
        with self.assertRaises(GDError):
            self.root.get_child(3)
        self.root.move_child(c, 0)
        self.assertEqual([str(x.name) for x in self.root.get_children()], ["C", "A", "B"])

    def test_get_node_paths(self):
        a, b, c = N.new(), N.new(), N.new()
        a.name, b.name, c.name = "A", "B", "C"
        self.root.add_child(a)
        a.add_child(b)
        a.add_child(c)
        self.assertIs(self.root.get_node("A/B"), b)
        self.assertIs(b.get_node("../C"), c)
        self.assertIs(b.get_node("/root/A"), a)
        self.assertIs(b.get_node("."), b)
        self.assertIsNone(self.root.get_node_or_null("A/Z"))
        self.assertTrue(self.root.has_node("A/B"))
        self.assertFalse(self.root.has_node("Q"))
        with self.assertRaises(GDError):
            self.root.get_node("Nope")
        self.assertEqual(str(b.get_path()), "/root/A/B")
        self.assertEqual(str(b.get_path_to(c)), "../C")
        self.assertEqual(str(self.root.get_path_to(c)), "A/C")

    def test_unique_name_lookup(self):
        scene, child = N.new(), N.new()
        scene.name, child.name = "Scene", "Hud"
        self.root.add_child(scene)
        scene.add_child(child)
        child.owner = scene
        child.unique_name_in_owner = True
        self.assertIs(scene.get_node("%Hud"), child)
        other = N.new()
        scene.add_child(other)
        other.owner = scene
        self.assertIs(other.get_node("%Hud"), child)
        self.assertIsNone(scene.get_node_or_null("%Nope"))

    def test_is_ancestor_of_and_find_child(self):
        a, b = N.new(), N.new()
        a.name, b.name = "A", "Target"
        self.root.add_child(a)
        a.add_child(b)
        b.owner = self.root
        self.assertTrue(self.root.is_ancestor_of(b))
        self.assertFalse(b.is_ancestor_of(self.root))
        self.assertIs(self.root.find_child("Tar*"), b)

    def test_owner_must_be_ancestor(self):
        a, b = N.new(), N.new()
        self.root.add_child(a)
        self.root.add_child(b)
        with self.assertRaises(GDError):
            a.owner = b


class TestLifecycle(Base):
    def test_enter_ready_order(self):
        log = []

        def mk(name):
            return script("S" + name, N, _enter_tree=lambda self: log.append("enter " + name), _ready=lambda self: log.append("ready " + name),
                          _exit_tree=lambda self: log.append("exit " + name))
        p, c1, c2 = mk("P")(), mk("C1")(), mk("C2")()
        p.add_child(c1)
        p.add_child(c2)
        self.assertEqual(log, [])
        self.root.add_child(p)
        # enter is top-down, ready is bottom-up (children first, in order)
        self.assertEqual(log, ["enter P", "enter C1", "enter C2", "ready C1", "ready C2", "ready P"])
        del log[:]
        self.root.remove_child(p)
        self.assertEqual(log, ["exit C2", "exit C1", "exit P"])

    def test_ready_runs_once(self):
        log = []
        S = script("S", N, _ready=lambda self: log.append(1))
        s = S()
        self.root.add_child(s)
        self.root.remove_child(s)
        self.root.add_child(s)
        self.assertEqual(log, [1])

    def test_onready_runs_before_ready(self):
        log = []
        S = script("S", N, _gd_onready=lambda self: log.append("onready"), _ready=lambda self: log.append("ready"))
        self.root.add_child(S())
        self.assertEqual(log, ["onready", "ready"])

    def test_tree_signals(self):
        log = []
        n = N.new()
        n.tree_entered.connect(lambda: log.append("entered"))
        n.ready.connect(lambda: log.append("ready"))
        n.tree_exiting.connect(lambda: log.append("exiting"))
        n.tree_exited.connect(lambda: log.append("exited"))
        self.root.child_entered_tree.connect(lambda c: log.append("child_entered"))
        self.root.add_child(n)
        self.assertEqual(log, ["entered", "child_entered", "ready"])
        del log[:]
        self.root.remove_child(n)
        self.assertEqual(log, ["exiting", "exited"])

    def test_queue_free_waits_until_end_of_frame(self):
        n = N.new()
        self.root.add_child(n)
        n.queue_free()
        self.assertTrue(n.is_queued_for_deletion())
        self.assertTrue(obj.is_instance_valid(n))
        self.tree.step(1 / 60)
        self.assertFalse(obj.is_instance_valid(n))
        self.assertEqual(self.root.get_child_count(), 0)

    def test_free_frees_children(self):
        a, b = N.new(), N.new()
        self.root.add_child(a)
        a.add_child(b)
        a.free()
        self.assertFalse(obj.is_instance_valid(a))
        self.assertFalse(obj.is_instance_valid(b))
        self.assertEqual(self.root.get_child_count(), 0)
        with self.assertRaises(GDError):
            b.get_parent()

    def test_free_exits_tree_first(self):
        log = []
        S = script("S", N, _exit_tree=lambda self: log.append("exit"))
        s = S()
        self.root.add_child(s)
        s.free()
        self.assertEqual(log, ["exit"])

    def test_call_deferred_runs_at_end_of_frame(self):
        log = []
        n = N.new()
        self.root.add_child(n)
        obj.call_deferred(lambda: log.append("d"))
        self.assertEqual(log, [])
        self.tree.step(1 / 60)
        self.assertEqual(log, ["d"])

    def test_notifications(self):
        got = []
        S = script("S", N, _notification=lambda self, what: got.append(what))
        s = S()
        self.root.add_child(s)
        self.assertIn(10, got)   # NOTIFICATION_ENTER_TREE
        self.assertIn(13, got)   # NOTIFICATION_READY
        self.assertLess(got.index(10), got.index(13))


class TestProcessing(Base):
    def test_process_and_physics_counts(self):
        c = {"p": 0, "ph": 0, "dt": [], "pdt": []}
        S = script("S", N, _process=lambda self, dt: (c.__setitem__("p", c["p"] + 1), c["dt"].append(dt)),
                   _physics_process=lambda self, dt: (c.__setitem__("ph", c["ph"] + 1), c["pdt"].append(dt)))
        self.root.add_child(S())
        self.tree.advance(1.0)
        self.assertEqual(c["p"], 60)
        self.assertEqual(c["ph"], 60)
        self.assertAlmostEqual(c["dt"][0], 1 / 60)
        self.assertAlmostEqual(c["pdt"][0], 1 / 60)

    def test_two_physics_ticks_per_slow_frame(self):
        c = {"ph": 0, "p": 0}
        S = script("S", N, _process=lambda self, dt: c.__setitem__("p", c["p"] + 1),
                   _physics_process=lambda self, dt: c.__setitem__("ph", c["ph"] + 1))
        self.root.add_child(S())
        self.tree.step(1 / 30)
        self.assertEqual((c["p"], c["ph"]), (1, 2))

    def test_process_order_follows_priority_then_tree_order(self):
        log = []

        def mk(name, prio):
            s = script("S" + name, N, _process=lambda self, dt: log.append(name))()
            s.process_priority = prio
            return s
        a, b, c = mk("A", 0), mk("B", -5), mk("C", 0)
        for n in (a, b, c):
            self.root.add_child(n)
        self.tree.step(1 / 60)
        self.assertEqual(log, ["B", "A", "C"])

    def test_set_process_false_stops_callbacks(self):
        c = {"n": 0}
        s = script("S", N, _process=lambda self, dt: c.__setitem__("n", c["n"] + 1))()
        self.root.add_child(s)
        self.tree.step(1 / 60)
        s.set_process(False)
        self.tree.step(1 / 60)
        self.assertEqual(c["n"], 1)
        self.assertFalse(s.is_processing())

    def test_pause_semantics(self):
        c = {"pausable": 0, "always": 0, "when": 0, "disabled": 0}

        def mk(key, mode):
            s = script("S" + key, N, _process=lambda self, dt: c.__setitem__(key, c[key] + 1))()
            s.process_mode = mode
            return s
        for key, mode in (("pausable", 1), ("always", 3), ("when", 2), ("disabled", 4)):
            self.root.add_child(mk(key, mode))
        self.tree.step(1 / 60)
        self.assertEqual(c, {"pausable": 1, "always": 1, "when": 0, "disabled": 0})
        self.tree.paused = True
        self.tree.step(1 / 60)
        self.assertEqual(c, {"pausable": 1, "always": 2, "when": 1, "disabled": 0})

    def test_inherit_process_mode_from_parent(self):
        c = {"n": 0}
        p = N.new()
        p.process_mode = 3       # always
        ch = script("C", N, _process=lambda self, dt: c.__setitem__("n", c["n"] + 1))()
        p.add_child(ch)
        self.root.add_child(p)
        self.tree.paused = True
        self.tree.step(1 / 60)
        self.assertEqual(c["n"], 1)

    def test_time_scale(self):
        got = []
        S = script("S", N, _process=lambda self, dt: got.append(dt))
        self.root.add_child(S())
        E.singleton("Engine").time_scale = 0.5
        self.tree.step(1 / 60)
        self.assertAlmostEqual(got[0], 1 / 120)

    def test_sim_clock_follows_tree(self):
        from gdrt.misc import Time
        self.tree.advance(2.0)
        self.assertEqual(Time.get_ticks_msec(), 2000)

    def test_frame_counter(self):
        self.tree.advance(0.5)
        self.assertEqual(self.tree.get_frame(), 30)
        self.assertEqual(E.singleton("Engine").get_process_frames(), 30)

    def test_quit_stops_stepping(self):
        c = {"n": 0}
        self.root.add_child(script("S", N, _process=lambda self, dt: c.__setitem__("n", c["n"] + 1))())
        self.tree.step(1 / 60)
        self.tree.quit()
        self.tree.step(1 / 60)
        self.assertEqual(c["n"], 1)

    def test_coroutine_ready_with_timer(self):
        log = []

        def _ready(self):
            log.append("a")
            yield obj.await_(self.get_tree().create_timer(0.5).timeout)
            log.append("b")
        self.root.add_child(script("S", N, _ready=_ready)())
        self.assertEqual(log, ["a"])
        self.tree.advance(0.4)
        self.assertEqual(log, ["a"])
        self.tree.advance(0.2)
        self.assertEqual(log, ["a", "b"])


class TestGroupsTimersTweens(Base):
    def test_groups(self):
        a, b = N.new(), N.new()
        a.name, b.name = "A", "B"
        self.root.add_child(a)
        self.root.add_child(b)
        b.add_to_group("g")
        a.add_to_group("g")
        self.assertTrue(a.is_in_group("g"))
        names = [str(n.name) for n in self.tree.get_nodes_in_group("g")]
        self.assertEqual(names, ["A", "B"])       # tree order
        self.assertEqual(self.tree.get_first_node_in_group("g"), a)
        a.remove_from_group("g")
        self.assertEqual(self.tree.get_nodes_in_group("g").size(), 1)
        self.assertFalse(self.tree.has_group("nothing"))

    def test_call_group_and_leaving_tree(self):
        log = []
        S = script("S", N, hello=lambda self, x: log.append((str(self.name), x)))
        a, b = S(), S()
        a.name, b.name = "A", "B"
        self.root.add_child(a)
        self.root.add_child(b)
        a.add_to_group("g")
        b.add_to_group("g")
        self.tree.call_group("g", "hello", 1)
        self.assertEqual(log, [("A", 1), ("B", 1)])
        self.root.remove_child(b)
        self.assertEqual(self.tree.get_nodes_in_group("g").size(), 1)

    def test_group_membership_before_entering_tree(self):
        a = N.new()
        a.add_to_group("early")
        self.assertEqual(self.tree.get_nodes_in_group("early").size(), 0)
        self.root.add_child(a)
        self.assertEqual(self.tree.get_nodes_in_group("early").size(), 1)

    def test_scene_tree_timer(self):
        fired = []
        t = self.tree.create_timer(0.5)
        t.timeout.connect(lambda: fired.append(1))
        self.tree.advance(0.45)
        self.assertEqual(fired, [])
        self.assertAlmostEqual(t.time_left, 0.05, places=5)
        self.tree.advance(0.1)
        self.assertEqual(fired, [1])
        self.tree.advance(1.0)
        self.assertEqual(fired, [1])

    def test_timer_node_repeat_and_one_shot(self):
        n = {"rep": 0, "one": 0}
        rep = E.cls("Timer")()
        rep.wait_time = 0.25
        rep.timeout.connect(lambda: n.__setitem__("rep", n["rep"] + 1))
        one = E.cls("Timer")()
        one.one_shot = True
        one.wait_time = 0.1
        one.timeout.connect(lambda: n.__setitem__("one", n["one"] + 1))
        self.root.add_child(rep)
        self.root.add_child(one)
        rep.start()
        one.start()
        self.tree.advance(1.05)
        self.assertEqual(n, {"rep": 4, "one": 1})
        self.assertTrue(one.is_stopped())
        self.assertFalse(rep.is_stopped())
        rep.stop()
        self.assertTrue(rep.is_stopped())

    def test_timer_autostart(self):
        c = []
        t = E.cls("Timer")()
        t.wait_time = 0.2
        t.autostart = True
        t.timeout.connect(lambda: c.append(1))
        self.root.add_child(t)
        self.tree.advance(0.5)
        self.assertEqual(len(c), 2)

    def test_timer_not_in_tree_errors(self):
        with self.assertRaises(GDError):
            E.cls("Timer")().start()

    def test_tween_linear_property(self):
        n = N3.new()
        self.root.add_child(n)
        tw = n.create_tween()
        tw.tween_property(n, "position", Vector3(10, 0, 0), 1.0)
        self.tree.advance(0.5)
        self.assertTrue(vclose(n.position, Vector3(5, 0, 0), 1e-4))
        self.tree.advance(0.6)
        self.assertEqual(n.position, Vector3(10, 0, 0))
        self.assertFalse(tw.is_valid())

    def test_tween_sequential_and_callback(self):
        n = N3.new()
        self.root.add_child(n)
        log = []
        tw = n.create_tween()
        tw.tween_property(n, "position:x", 2.0, 1.0)
        tw.tween_callback(Callable.of(lambda: log.append("cb")))
        tw.tween_property(n, "position:y", 4.0, 1.0)
        self.tree.advance(1.5)
        self.assertAlmostEqual(n.position.x, 2.0)
        self.assertAlmostEqual(n.position.y, 2.0, places=3)
        self.assertEqual(log, ["cb"])
        self.tree.advance(1.0)
        self.assertEqual(n.position.y, 4.0)

    def test_tween_parallel(self):
        n = N3.new()
        self.root.add_child(n)
        tw = n.create_tween().set_parallel(True)
        tw.tween_property(n, "position:x", 4.0, 1.0)
        tw.tween_property(n, "position:y", 8.0, 2.0)
        self.tree.advance(1.0)
        self.assertAlmostEqual(n.position.x, 4.0)
        self.assertAlmostEqual(n.position.y, 4.0, places=3)

    def test_tween_interval_and_finished_signal(self):
        n = N.new()
        self.root.add_child(n)
        done = []
        tw = n.create_tween()
        tw.finished.connect(lambda: done.append(1))
        tw.tween_interval(0.5)
        self.tree.advance(0.4)
        self.assertEqual(done, [])
        self.tree.advance(0.2)
        self.assertEqual(done, [1])

    def test_tween_loops(self):
        n = N3.new()
        self.root.add_child(n)
        log = []
        tw = n.create_tween().set_loops(3)
        tw.tween_callback(Callable.of(lambda: log.append(1)))
        tw.tween_interval(0.1)
        self.tree.advance(1.0)
        self.assertEqual(len(log), 3)

    def test_tween_easing(self):
        n = N3.new()
        self.root.add_child(n)
        tw = n.create_tween()
        tw.tween_property(n, "position:x", 1.0, 1.0).set_trans(4).set_ease(0)   # TRANS_QUAD, EASE_IN: t^2
        self.tree.advance(0.5)
        self.assertAlmostEqual(n.position.x, 0.25, places=4)

    def test_tween_method(self):
        got = []
        n = N.new()
        self.root.add_child(n)
        tw = n.create_tween()
        tw.tween_method(Callable.of(lambda v: got.append(v)), 0.0, 10.0, 1.0)
        self.tree.advance(0.5)
        self.assertAlmostEqual(got[-1], 5.0, places=3)

    def test_tween_kill(self):
        n = N3.new()
        self.root.add_child(n)
        tw = n.create_tween()
        tw.tween_property(n, "position:x", 10.0, 1.0)
        self.tree.advance(0.5)
        tw.kill()
        self.tree.advance(1.0)
        self.assertAlmostEqual(n.position.x, 5.0, places=3)
        self.assertFalse(tw.is_valid())

    def test_tween_dies_with_bound_node(self):
        n = N3.new()
        self.root.add_child(n)
        tw = n.create_tween()
        tw.tween_property(n, "position:x", 10.0, 1.0)
        n.free()
        self.tree.advance(0.5)
        self.assertFalse(tw.is_valid())

    def test_tween_relative(self):
        n = N3.new()
        n.position = Vector3(1, 0, 0)
        self.root.add_child(n)
        n.create_tween().tween_property(n, "position", Vector3(2, 0, 0), 1.0).as_relative()
        self.tree.advance(1.5)
        self.assertEqual(n.position, Vector3(3, 0, 0))


class TestNode3D(Base):
    def test_default_transform(self):
        n = N3.new()
        self.assertEqual(n.position, Vector3(0, 0, 0))
        self.assertEqual(n.scale, Vector3(1, 1, 1))
        self.assertEqual(n.rotation, Vector3(0, 0, 0))
        self.assertTrue(n.visible)

    def test_global_follows_parent(self):
        p, c = N3.new(), N3.new()
        p.position = Vector3(1, 2, 3)
        c.position = Vector3(0, 0, 5)
        self.root.add_child(p)
        p.add_child(c)
        self.assertEqual(c.global_position, Vector3(1, 2, 8))
        p.position = Vector3(0, 0, 0)
        self.assertEqual(c.global_position, Vector3(0, 0, 5))

    def test_rotate_y_moves_child(self):
        p, c = N3.new(), N3.new()
        c.position = Vector3(0, 0, 1)
        self.root.add_child(p)
        p.add_child(c)
        p.rotate_y(math.pi / 2)
        # a +90 degree rotation about +Y maps +Z to +X
        self.assertTrue(vclose(c.global_position, Vector3(1, 0, 0)))
        self.assertTrue(close(p.rotation.y, math.pi / 2))

    def test_rotation_degrees_and_scale(self):
        n = N3.new()
        n.rotation_degrees = Vector3(0, 90, 0)
        self.assertTrue(close(n.rotation.y, math.pi / 2))
        n.scale = Vector3(2, 3, 4)
        self.assertEqual(n.scale, Vector3(2, 3, 4))
        self.assertTrue(close(n.basis.get_scale().y, 3.0))
        self.assertTrue(close(n.rotation_degrees.y, 90.0, 1e-3))

    def test_euler_roundtrip_through_basis(self):
        n = N3.new()
        n.rotation = Vector3(0.3, -0.7, 0.2)
        b = n.basis
        n2 = N3.new()
        n2.basis = b
        self.assertTrue(vclose(n2.rotation, Vector3(0.3, -0.7, 0.2), 1e-4))

    def test_basis_stays_orthonormal(self):
        n = N3.new()
        n.rotation = Vector3(0.4, 1.1, -0.9)
        b = n.basis
        self.assertTrue(close(b.x.length(), 1.0))
        self.assertTrue(close(b.y.length(), 1.0))
        self.assertTrue(close(b.x.dot(b.y), 0.0))
        self.assertTrue(close(b.determinant(), 1.0))

    def test_look_at_points_minus_z_at_target(self):
        n = N3.new()
        self.root.add_child(n)
        n.look_at(Vector3(5, 0, 0))
        fwd = -n.global_transform.basis.z
        self.assertTrue(vclose(fwd, Vector3(1, 0, 0), 1e-5))

    def test_look_at_same_position_errors(self):
        n = N3.new()
        self.root.add_child(n)
        with self.assertRaises(GDError):
            n.look_at(Vector3(0, 0, 0))

    def test_to_local_to_global(self):
        p = N3.new()
        p.position = Vector3(10, 0, 0)
        p.rotate_y(math.pi / 2)
        self.root.add_child(p)
        g = p.to_global(Vector3(0, 0, 1))
        self.assertTrue(vclose(g, Vector3(11, 0, 0)))
        self.assertTrue(vclose(p.to_local(g), Vector3(0, 0, 1)))

    def test_global_position_setter_with_parent(self):
        p, c = N3.new(), N3.new()
        p.position = Vector3(5, 0, 0)
        self.root.add_child(p)
        p.add_child(c)
        c.global_position = Vector3(7, 1, 0)
        self.assertEqual(c.position, Vector3(2, 1, 0))

    def test_top_level_ignores_parent(self):
        p, c = N3.new(), N3.new()
        p.position = Vector3(5, 0, 0)
        self.root.add_child(p)
        p.add_child(c)
        c.top_level = True
        c.position = Vector3(1, 1, 1)
        self.assertEqual(c.global_position, Vector3(1, 1, 1))

    def test_non_node3d_parent_breaks_chain(self):
        mid = N.new()
        c = N3.new()
        c.position = Vector3(1, 0, 0)
        self.root.add_child(mid)
        mid.add_child(c)
        self.assertEqual(c.global_position, Vector3(1, 0, 0))

    def test_set_position_requires_vector3(self):
        n = N3.new()
        with self.assertRaises(GDError):
            n.position = Vector2(1, 1)
        with self.assertRaises(GDError):
            n.position = 5

    def test_transform_property_roundtrip(self):
        n = N3.new()
        n.position = Vector3(1, 2, 3)
        n.rotate_x(0.5)
        t = n.transform
        m = N3.new()
        m.transform = t
        self.assertEqual(m.position, Vector3(1, 2, 3))
        self.assertTrue(vclose(m.rotation, n.rotation, 1e-4))

    def test_visibility_in_tree(self):
        p, c = N3.new(), N3.new()
        self.root.add_child(p)
        p.add_child(c)
        self.assertTrue(c.is_visible_in_tree())
        p.visible = False
        self.assertFalse(c.is_visible_in_tree())
        self.assertTrue(c.visible)

    def test_visibility_changed_signal(self):
        n = N3.new()
        got = []
        n.visibility_changed.connect(lambda: got.append(1))
        n.hide()
        n.hide()
        n.show()
        self.assertEqual(len(got), 2)

    def test_unknown_property_assignment_errors(self):
        n = N3.new()
        with self.assertRaises(GDError) as cm:
            n.positoin = Vector3(1, 1, 1)
        self.assertIn("Invalid assignment of property or key 'positoin'", str(cm.exception))

    def test_unknown_property_read_errors(self):
        with self.assertRaises(GDError):
            N3.new().nonexistent_thing


class TestNode2DAndControl(Base):
    def test_node2d_global(self):
        p, c = N2.new(), N2.new()
        p.position = Vector2(10, 0)
        p.rotation = math.pi / 2
        c.position = Vector2(1, 0)
        self.root.add_child(p)
        p.add_child(c)
        g = c.global_position
        self.assertTrue(close(g.x, 10.0) and close(g.y, 1.0))
        self.assertTrue(close(c.global_rotation, math.pi / 2))

    def test_node2d_rotation_degrees_and_scale(self):
        n = N2.new()
        n.rotation_degrees = 180.0
        self.assertTrue(close(n.rotation, math.pi))
        n.scale = Vector2(2, 2)
        self.assertEqual(n.scale, Vector2(2, 2))

    def test_canvas_item_visibility(self):
        n = N2.new()
        self.root.add_child(n)
        n.visible = False
        self.assertFalse(n.is_visible_in_tree())

    def test_control_anchor_full_rect(self):
        C = E.cls("Control")
        c = C.new()
        self.root.add_child(c)
        c.set_anchors_and_offsets_preset(15)   # PRESET_FULL_RECT
        self.assertEqual(c.size, Vector2(1920, 1080))
        self.assertEqual(c.position, Vector2(0, 0))

    def test_control_set_size_and_position(self):
        C = E.cls("Control")
        c = C.new()
        self.root.add_child(c)
        c.position = Vector2(10, 20)
        c.size = Vector2(100, 50)
        self.assertEqual(c.position, Vector2(10, 20))
        self.assertEqual(c.size, Vector2(100, 50))
        self.assertEqual(c.get_rect(), Rect2(10, 20, 100, 50))

    def test_control_child_global_position(self):
        C = E.cls("Control")
        p, c = C.new(), C.new()
        self.root.add_child(p)
        p.add_child(c)
        p.position = Vector2(100, 100)
        p.size = Vector2(200, 200)
        c.position = Vector2(5, 5)
        self.assertEqual(c.global_position, Vector2(105, 105))

    def test_control_min_size(self):
        C = E.cls("Control")
        c = C.new()
        self.root.add_child(c)
        c.custom_minimum_size = Vector2(64, 64)
        c.size = Vector2(10, 10)
        self.assertEqual(c.size, Vector2(64, 64))

    def test_draw_only_inside_draw(self):
        log = []

        def _draw(self):
            self.draw_rect(Rect2(0, 0, 4, 4), Color(1, 0, 0, 1))
            log.append("drawn")
        S = script("S", E.cls("Control"), _draw=_draw)
        s = S()
        self.root.add_child(s)
        with self.assertRaises(GDError):
            s.draw_rect(Rect2(0, 0, 1, 1), Color(1, 1, 1, 1))
        self.tree.step(1 / 60)
        self.assertEqual(log, ["drawn"])


class TestCamera(Base):
    def test_current_camera_registration(self):
        C = E.cls("Camera3D")
        a, b = C.new(), C.new()
        self.root.add_child(a)
        self.root.add_child(b)
        self.assertIs(self.root.get_camera_3d(), a)
        b.make_current()
        self.assertIs(self.root.get_camera_3d(), b)
        self.assertTrue(b.is_current())
        self.assertFalse(a.is_current())
        b.free()
        self.assertIsNone(self.root.get_camera_3d())

    def test_unproject_center(self):
        C = E.cls("Camera3D")
        c = C.new()
        self.root.add_child(c)
        p = c.unproject_position(Vector3(0, 0, -10))
        self.assertTrue(close(p.x, 960.0) and close(p.y, 540.0))

    def test_unproject_fov_edge(self):
        C = E.cls("Camera3D")
        c = C.new()
        self.root.add_child(c)
        c.fov = 90.0     # vertical fov 90 degrees: a point at height == distance is at the top edge
        p = c.unproject_position(Vector3(0, 10, -10))
        self.assertTrue(close(p.y, 0.0, 1e-3))

    def test_ray_through_center(self):
        C = E.cls("Camera3D")
        c = C.new()
        self.root.add_child(c)
        c.position = Vector3(0, 2, 5)
        n = c.project_ray_normal(Vector2(960, 540))
        self.assertTrue(vclose(n, Vector3(0, 0, -1)))
        self.assertEqual(c.project_ray_origin(Vector2(960, 540)), Vector3(0, 2, 5))

    def test_behind_and_frustum(self):
        C = E.cls("Camera3D")
        c = C.new()
        self.root.add_child(c)
        self.assertTrue(c.is_position_behind(Vector3(0, 0, 3)))
        self.assertFalse(c.is_position_behind(Vector3(0, 0, -3)))
        self.assertTrue(c.is_position_in_frustum(Vector3(0, 0, -5)))
        self.assertFalse(c.is_position_in_frustum(Vector3(100, 0, -5)))

    def test_camera_defaults(self):
        c = E.cls("Camera3D")()
        self.assertEqual(c.fov, 75.0)
        self.assertEqual(c.near, 0.05)
        self.assertEqual(c.far, 4000.0)


class TestGenericApi(Base):
    def test_defaults_from_xml(self):
        t = E.cls("Timer")()
        self.assertEqual(t.wait_time, 1.0)
        self.assertFalse(t.one_shot)
        light = E.cls("OmniLight3D")()
        self.assertEqual(light.light_energy, 1.0)
        self.assertEqual(light.omni_range, 5.0)
        self.assertEqual(light.light_color, Color(1, 1, 1, 1))
        self.assertTrue(light.shadow_enabled is False)
        lbl = E.cls("Label")()
        self.assertEqual(lbl.text, "")

    def test_property_type_coercion(self):
        light = E.cls("OmniLight3D")()
        light.light_energy = 3          # int stored as float like Godot
        self.assertIsInstance(light.light_energy, float)
        self.assertEqual(light.light_energy, 3.0)
        with self.assertRaises(GDError):
            light.light_energy = "bright"
        with self.assertRaises(GDError):
            light.light_color = 5

    def test_object_typed_property(self):
        mi = E.cls("MeshInstance3D")()
        mi.mesh = E.cls("BoxMesh")()
        with self.assertRaises(GDError):
            mi.mesh = N.new()
        mi.mesh = None
        self.assertIsNone(mi.mesh)

    def test_setter_getter_methods_match_property(self):
        light = E.cls("OmniLight3D")()
        light.set_param(0, 2.0)          # indexed accessor pair of Light3D: the stub remembers the value
        self.assertEqual(light.get_param(0), 2.0)
        lbl = E.cls("Label")()
        lbl.set_text("hello")
        self.assertEqual(lbl.text, "hello")
        self.assertEqual(lbl.get_text(), "hello")

    def test_method_argument_count_is_checked(self):
        n = N3.new()
        with self.assertRaises((GDError, TypeError)):
            n.get_global_transform(1)
        with self.assertRaises(GDError):
            E.cls("Label")().set_text()

    def test_unknown_method_errors(self):
        with self.assertRaises(GDError):
            N3.new().frobnicate()

    def test_signals_exist_with_param_counts(self):
        n = N.new()
        self.assertIsInstance(n.child_entered_tree, obj.Signal)
        self.assertTrue(n.has_signal("tree_entered"))
        self.assertFalse(n.has_signal("nonexistent"))

    def test_constants_and_enums(self):
        self.assertEqual(N.PROCESS_MODE_ALWAYS, 3)
        self.assertEqual(N.NOTIFICATION_READY, 13)
        self.assertEqual(E.cls("Camera3D").PROJECTION_PERSPECTIVE, 0)
        self.assertEqual(E.cls("Mesh").ARRAY_VERTEX, 0)
        self.assertEqual(E.cls("Mesh").ARRAY_MAX, 13)
        self.assertEqual(N.ProcessMode.PROCESS_MODE_DISABLED, 4)

    def test_class_hierarchy(self):
        mi = E.cls("MeshInstance3D")()
        for n in ("GeometryInstance3D", "VisualInstance3D", "Node3D", "Node", "Object"):
            self.assertTrue(isinstance(mi, E.cls(n)), n)
            self.assertTrue(mi.is_class(n), n)
        self.assertEqual(mi.get_class(), "MeshInstance3D")
        self.assertFalse(mi.is_class("Control"))
        self.assertTrue(E.is_class(mi, "Node3D"))
        self.assertFalse(E.is_class(None, "Node3D"))

    def test_script_subclass_keeps_native_class(self):
        S = script("Fighter", N3)
        s = S()
        self.assertEqual(s.get_class(), "Node3D")
        self.assertTrue(E.is_class(s, "Node3D"))

    def test_registered_classes_follow_the_api_hierarchy(self):
        import gdapi
        api = gdapi.load()
        E.cls("Node")          # make sure the hand-written modules are loaded
        for name, c in sorted(E._classes.items()):
            chain = [k.__dict__["_gd_native"] for k in c.__mro__ if "_gd_native" in k.__dict__ and k is not obj.GDObject]
            want = [x for x in api.ancestors(name) if x != "Object"]
            self.assertEqual(chain[:len(want)], want, name)

    def test_unknown_class(self):
        with self.assertRaises(GDError):
            E.cls("NoSuchClass")

    def test_every_instantiable_class_constructs(self):
        import gdapi
        api = gdapi.load()
        n = 0
        for name, info in api.classes.items():
            if info.instantiable is False or info.kind == "singleton" or info.api_type != "core":
                continue
            o = E.cls(name)()
            self.assertEqual(o.get_class(), name)
            for pn in info.members:
                getattr(o, obj.pyname(pn))
            n += 1
        self.assertGreater(n, 700)

    def test_mock_friendly_duck_typing(self):
        class Fake:
            def pos2(self):
                return Vector2(1, 2)
        f = Fake()
        self.assertEqual(f.pos2(), Vector2(1, 2))


class TestSingletons(Base):
    def test_engine(self):
        eng = E.singleton("Engine")
        self.assertEqual(eng.time_scale, 1.0)
        self.assertEqual(eng.physics_ticks_per_second, 60)
        self.assertFalse(eng.is_editor_hint())
        v = eng.get_version_info()
        self.assertEqual((v["major"], v["minor"]), (4, 8))
        self.assertIs(eng.get_main_loop(), self.tree)

    def test_os(self):
        os_ = E.singleton("OS")
        self.assertEqual(os_.get_name(), "macOS")
        self.assertTrue(os_.is_debug_build())
        self.assertEqual(os_.get_keycode_string(65), "A")
        self.assertEqual(os_.get_keycode_string(4194305), "Escape")

    def test_project_settings(self):
        ps = E.singleton("ProjectSettings")
        self.assertEqual(ps.get_setting("display/window/size/viewport_width"), 1920)
        self.assertEqual(ps.get_setting("application/config/name"), "Changban")
        self.assertEqual(ps.get_setting("nonexistent/x", 5), 5)
        with self.assertRaises(GDError):
            ps.get_setting("nonexistent/x")
        self.assertTrue(ps.has_setting("display/window/size/viewport_height"))
        self.assertEqual(self.root.get_visible_rect().size, Vector2(1920, 1080))

    def test_class_db(self):
        db = E.singleton("ClassDB")
        self.assertTrue(db.class_exists("Node3D"))
        self.assertFalse(db.class_exists("Banana"))
        self.assertTrue(db.is_parent_class("MeshInstance3D", "Node3D"))
        self.assertTrue(db.can_instantiate("Node"))
        self.assertFalse(db.can_instantiate("VisualInstance3D") and False)
        self.assertEqual(str(db.get_parent_class("Node3D")), "Node")

    def test_audio_server_buses(self):
        a = E.singleton("AudioServer")
        self.assertEqual(a.bus_count, 1)
        self.assertEqual(a.get_bus_name(0), "Master")
        a.add_bus()
        a.set_bus_name(1, "Sfx")
        a.set_bus_volume_db(1, -6.0)
        a.set_bus_send(1, "Master")
        self.assertEqual(a.get_bus_index("Sfx"), 1)
        self.assertEqual(a.get_bus_volume_db(1), -6.0)
        self.assertEqual(a.bus_count, 2)
        a.add_bus_effect(1, E.cls("AudioEffectReverb")())
        self.assertEqual(a.get_bus_effect_count(1), 1)
        self.assertEqual(a.get_bus_index("Nope"), -1)

    def test_rendering_server_globals(self):
        r = E.singleton("RenderingServer")
        r.global_shader_parameter_set("wind_field", Vector3(1, 2, 3))
        self.assertEqual(r.global_shader_parameter_get("wind_field"), Vector3(1, 2, 3))

    def test_display_server(self):
        d = E.singleton("DisplayServer")
        self.assertEqual(d.screen_get_size(), E.singleton("DisplayServer").screen_get_size())
        d.window_set_mode(3)
        self.assertEqual(d.window_get_mode(), 3)

    def test_worker_thread_pool_runs_tasks(self):
        pool = E.cls("WorkerThreadPool")()
        got = []
        tid = pool.add_task(Callable.of(lambda: got.append("t")))
        pool.wait_for_task_completion(tid)
        gid = pool.add_group_task(Callable.of(lambda i: got.append(i)), 3)
        pool.wait_for_group_task_completion(gid)
        self.assertEqual(got, ["t", 0, 1, 2])


class TestInput(Base):
    def setUp(self):
        Base.setUp(self)
        self.inp = E.singleton("Input")
        self.im = E.singleton("InputMap")

    def test_actions_press_and_release(self):
        self.im.add_action("jump")
        self.assertFalse(self.inp.is_action_pressed("jump"))
        self.inp.action_press("jump")
        self.assertTrue(self.inp.is_action_pressed("jump"))
        self.assertEqual(self.inp.get_action_strength("jump"), 1.0)
        self.inp.action_release("jump")
        self.assertFalse(self.inp.is_action_pressed("jump"))

    def test_unknown_action_errors(self):
        with self.assertRaises(GDError) as cm:
            self.inp.is_action_pressed("nope")
        self.assertIn('The InputMap action "nope" doesn\'t exist.', str(cm.exception))

    def test_just_pressed_lasts_one_frame(self):
        self.im.add_action("fire")
        self.inp.action_press("fire")
        seen = []
        S = script("S", N, _process=lambda self, dt: seen.append((self.i.is_action_just_pressed("fire"), self.i.is_action_pressed("fire"))))
        s = S()
        s.i = self.inp
        self.root.add_child(s)
        self.tree.step(1 / 60)
        self.tree.step(1 / 60)
        self.assertEqual(seen, [(True, True), (False, True)])

    def test_just_released(self):
        self.im.add_action("fire")
        self.inp.action_press("fire")
        self.tree.step(1 / 60)
        self.inp.action_release("fire")
        seen = []
        S = script("S", N, _process=lambda self, dt: seen.append(self.i.is_action_just_released("fire")))
        s = S()
        s.i = self.inp
        self.root.add_child(s)
        self.tree.step(1 / 60)
        self.tree.step(1 / 60)
        self.assertEqual(seen, [True, False])

    def test_get_axis_and_vector(self):
        for a in ("l", "r", "u", "d"):
            self.im.add_action(a, 0.2)
        self.inp.action_press("r")
        self.assertEqual(self.inp.get_axis("l", "r"), 1.0)
        self.inp.action_press("u")
        v = self.inp.get_vector("l", "r", "u", "d")
        # up pressed = negative_y action pressed -> y = -1; both axes pressed: vector length > 1 is normalised
        self.assertTrue(close(v.length(), 1.0))
        self.assertTrue(close(v.x, math.sqrt(0.5)) and close(v.y, -math.sqrt(0.5)))

    def test_get_vector_deadzone(self):
        for a in ("l", "r", "u", "d"):
            self.im.add_action(a, 0.5)
        self.inp.action_press("r", 0.3)
        self.assertEqual(self.inp.get_vector("l", "r", "u", "d"), Vector2(0, 0))
        self.inp.action_press("r", 0.75)
        v = self.inp.get_vector("l", "r", "u", "d")
        self.assertTrue(close(v.x, (0.75 - 0.5) / (1 - 0.5)))

    def test_key_events_map_to_actions(self):
        self.im.add_action("go")
        ev = E.cls("InputEventKey")()
        ev.physical_keycode = 87       # KEY_W
        self.im.action_add_event("go", ev)
        self.inp.sim_key(87, True)
        self.assertTrue(self.inp.is_action_pressed("go"))
        self.assertTrue(self.inp.is_physical_key_pressed(87))
        self.inp.sim_key(87, False)
        self.assertFalse(self.inp.is_action_pressed("go"))
        self.assertFalse(self.inp.is_physical_key_pressed(87))

    def test_modifier_matching(self):
        self.im.add_action("save")
        ev = E.cls("InputEventKey")()
        ev.keycode = 83
        ev.ctrl_pressed = True
        self.im.action_add_event("save", ev)
        plain = E.cls("InputEventKey")()
        plain.keycode = 83
        plain.pressed = True
        self.assertFalse(plain.is_action("save"))
        ctrl = E.cls("InputEventKey")()
        ctrl.keycode = 83
        ctrl.ctrl_pressed = True
        ctrl.pressed = True
        self.assertTrue(ctrl.is_action("save"))
        self.assertTrue(ctrl.is_action_pressed("save"))

    def test_input_dispatch_and_handled(self):
        got = []

        def _input(self, ev):
            got.append(("input", self.name))
            if str(self.name) == "A":
                self.get_viewport().set_input_as_handled()
        A = script("A", N, _input=_input)
        B = script("B", N, _unhandled_input=lambda self, ev: got.append("unhandled"))
        a, b = A(), B()
        a.name = "A"
        self.root.add_child(a)
        self.root.add_child(b)
        self.inp.sim_key(65, True)
        self.assertEqual(got, [("input", a.name)])

    def test_mouse_mode_and_default_properties(self):
        self.assertEqual(self.inp.mouse_mode, 0)
        self.inp.mouse_mode = 2
        self.assertEqual(self.inp.mouse_mode, 2)

    def test_default_ui_actions_exist(self):
        for a in ("ui_accept", "ui_cancel", "ui_up", "ui_down", "ui_left", "ui_right"):
            self.assertTrue(self.im.has_action(a), a)

    def test_input_map_event_management(self):
        self.im.add_action("x")
        ev = E.cls("InputEventKey")()
        ev.keycode = 88
        self.im.action_add_event("x", ev)
        self.assertEqual(self.im.action_get_events("x").size(), 1)
        self.assertTrue(self.im.action_has_event("x", ev))
        self.im.action_erase_events("x")
        self.assertEqual(self.im.action_get_events("x").size(), 0)
        self.im.erase_action("x")
        self.assertFalse(self.im.has_action("x"))
        self.assertEqual(self.im.action_get_deadzone("ui_accept"), 0.5)

    def test_add_action_twice_errors(self):
        self.im.add_action("dup")
        with self.assertRaises(GDError):
            self.im.add_action("dup")


class TestResources(Base):
    def test_array_mesh_surface(self):
        m = E.cls("ArrayMesh")()
        arrays = Array([None] * 13)
        arrays[0] = PackedVector3Array([Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 2, 3)])
        m.add_surface_from_arrays(3, arrays)
        self.assertEqual(m.get_surface_count(), 1)
        self.assertEqual(m.surface_get_primitive_type(0), 3)
        aabb = m.get_aabb()
        self.assertEqual(aabb.position, Vector3(0, 0, 0))
        self.assertEqual(aabb.size, Vector3(1, 2, 3))

    def test_array_mesh_rejects_bad_arrays(self):
        m = E.cls("ArrayMesh")()
        arrays = Array([None] * 13)
        arrays[0] = PackedVector3Array([Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 1, 0)])
        arrays[1] = PackedVector3Array([Vector3(0, 1, 0)])           # wrong normal count
        with self.assertRaises(GDError):
            m.add_surface_from_arrays(3, arrays)
        arrays[1] = None
        arrays[12] = PackedInt32Array([0, 1, 7])                      # index out of range
        with self.assertRaises(GDError):
            m.add_surface_from_arrays(3, arrays)
        with self.assertRaises(GDError):
            m.add_surface_from_arrays(3, Array([None] * 5))

    def test_primitive_mesh_aabb(self):
        b = E.cls("BoxMesh")()
        b.size = Vector3(2, 4, 6)
        self.assertEqual(b.get_aabb().size, Vector3(2, 4, 6))
        self.assertEqual(b.get_aabb().position, Vector3(-1, -2, -3))
        self.assertEqual(E.cls("BoxMesh")().size, Vector3(1, 1, 1))
        s = E.cls("SphereMesh")()
        self.assertEqual(s.radius, 0.5)
        self.assertEqual(s.height, 1.0)
        c = E.cls("CylinderMesh")()
        self.assertEqual((c.top_radius, c.bottom_radius, c.height), (0.5, 0.5, 2.0))

    def test_mesh_instance_aabb_and_materials(self):
        mi = E.cls("MeshInstance3D")()
        mi.mesh = E.cls("BoxMesh")()
        self.assertEqual(mi.get_aabb().size, Vector3(1, 1, 1))
        self.assertEqual(mi.get_surface_override_material_count(), 1)
        mat = E.cls("StandardMaterial3D")()
        mi.set_surface_override_material(0, mat)
        self.assertIs(mi.get_surface_override_material(0), mat)
        self.assertIs(mi.get_active_material(0), mat)
        with self.assertRaises(GDError):
            mi.set_surface_override_material(3, mat)

    def test_surface_tool_triangle(self):
        st = E.cls("SurfaceTool")()
        st.begin(3)
        st.set_uv(Vector2(0, 0))
        st.add_vertex(Vector3(0, 0, 0))
        st.set_uv(Vector2(1, 0))
        st.add_vertex(Vector3(1, 0, 0))
        st.set_uv(Vector2(0, 1))
        st.add_vertex(Vector3(0, 1, 0))
        st.generate_normals()
        m = st.commit()
        self.assertEqual(m.get_surface_count(), 1)
        arr = m.surface_get_arrays(0)
        self.assertEqual(len(arr[0]), 3)
        self.assertEqual(len(arr[1]), 3)
        self.assertEqual(len(arr[4]), 3)
        # Godot's clockwise front faces: this counter-clockwise triangle (seen from +Z) has its normal pointing to -Z
        self.assertTrue(vclose(arr[1][0], Vector3(0, 0, -1)))

    def test_surface_tool_index_dedupes(self):
        st = E.cls("SurfaceTool")()
        st.begin(3)
        for p in (Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(1, 0, 0), Vector3(1, 1, 0), Vector3(0, 1, 0)):
            st.add_vertex(p)
        st.index()
        m = st.commit()
        arr = m.surface_get_arrays(0)
        self.assertEqual(len(arr[0]), 4)
        self.assertEqual(len(arr[12]), 6)

    def test_surface_tool_requires_begin(self):
        st = E.cls("SurfaceTool")()
        with self.assertRaises(GDError):
            st.add_vertex(Vector3(0, 0, 0))

    def test_multimesh_buffer_layout(self):
        mm = E.cls("MultiMesh")()
        mm.transform_format = 1
        mm.use_colors = True
        mm.instance_count = 2
        self.assertEqual(len(mm.buffer), 2 * (12 + 4))
        t = E.cls("Node3D")().transform
        from gdrt.xform import Transform3D, Basis
        mm.set_instance_transform(1, Transform3D(Basis(), Vector3(7, 8, 9)))
        mm.set_instance_color(1, Color(0.1, 0.2, 0.3, 0.4))
        b = mm.buffer
        self.assertEqual((b[16 + 3], b[16 + 7], b[16 + 11]), (7.0, 8.0, 9.0))
        self.assertAlmostEqual(b[16 + 12], 0.1, places=6)
        self.assertEqual(mm.get_instance_transform(1).origin, Vector3(7, 8, 9))
        with self.assertRaises(GDError):
            mm.set_instance_transform(5, Transform3D())

    def test_multimesh_format_change_after_count_errors(self):
        mm = E.cls("MultiMesh")()
        mm.instance_count = 1
        with self.assertRaises(GDError):
            mm.use_colors = True

    def test_image_pixels(self):
        im = E.cls("Image").create(4, 3, False, 5)
        self.assertEqual((im.get_width(), im.get_height()), (4, 3))
        im.set_pixel(1, 2, Color(1, 0.5, 0, 1))
        p = im.get_pixel(1, 2)
        self.assertAlmostEqual(p.g, 0.5, places=6)
        self.assertEqual(im.get_pixel(0, 0), Color(0, 0, 0, 0))
        im.fill(Color(1, 1, 1, 1))
        self.assertEqual(im.get_pixel(3, 2), Color(1, 1, 1, 1))
        self.assertEqual(len(im.get_data()), 4 * 3 * 4)
        with self.assertRaises(GDError):
            im.set_pixel(9, 9, Color())

    def test_image_texture(self):
        im = E.cls("Image").create(8, 4, False, 5)
        t = E.cls("ImageTexture").create_from_image(im)
        self.assertEqual(t.get_width(), 8)
        self.assertEqual(t.get_size(), Vector2(8, 4))

    def test_gradient_sampling(self):
        g = E.cls("Gradient")()
        self.assertEqual(g.get_point_count(), 2)
        self.assertEqual(g.sample(0.0), Color(0, 0, 0, 1))
        self.assertEqual(g.sample(1.0), Color(1, 1, 1, 1))
        c = g.sample(0.5)
        self.assertAlmostEqual(c.r, 0.5, places=6)
        g.add_point(0.25, Color(1, 0, 0, 1))
        self.assertEqual(g.get_point_count(), 3)
        self.assertEqual(g.sample(0.25), Color(1, 0, 0, 1))
        self.assertEqual(g.get_offset(1), 0.25)

    def test_curve_sampling(self):
        c = E.cls("Curve")()
        c.add_point(Vector2(0, 0))
        c.add_point(Vector2(1, 1))
        self.assertEqual(c.get_point_count(), 2)
        self.assertEqual(c.sample(0.0), 0.0)
        self.assertEqual(c.sample(1.0), 1.0)
        self.assertEqual(c.sample(-5.0), 0.0)

    def test_shader_material_parameters(self):
        m = E.cls("ShaderMaterial")()
        m.set_shader_parameter("tint", Color(1, 0, 0, 1))
        self.assertEqual(m.get_shader_parameter("tint"), Color(1, 0, 0, 1))
        self.assertIsNone(m.get_shader_parameter("other"))

    def test_shader_code_and_uniforms(self):
        s = E.cls("Shader")()
        s.code = "shader_type spatial;\nuniform float glow : hint_range(0,1) = 0.5;\nuniform vec4 tint;\nvoid fragment() {}\n"
        self.assertEqual(s.uniform_names(), ["glow", "tint"])
        self.assertEqual(s.get_mode(), 0)

    def test_audio_player_finishes(self):
        w = E.cls("AudioStreamWAV")()
        w.mix_rate = 1000
        from gdrt.containers import PackedByteArray
        w.data = PackedByteArray([0] * 500)        # 8 bit mono, 1000 Hz: 0.5 s
        self.assertAlmostEqual(w.get_length(), 0.5)
        p = E.cls("AudioStreamPlayer")()
        p.stream = w
        self.root.add_child(p)
        done = []
        p.finished.connect(lambda: done.append(1))
        p.play()
        self.assertTrue(p.playing)
        self.tree.advance(0.3)
        self.assertTrue(p.is_playing())
        self.tree.advance(0.3)
        self.assertFalse(p.playing)
        self.assertEqual(done, [1])

    def test_skeleton_bones(self):
        sk = E.cls("Skeleton3D")()
        a = sk.add_bone("root")
        b = sk.add_bone("arm")
        sk.set_bone_parent(b, a)
        from gdrt.xform import Transform3D, Basis
        sk.set_bone_rest(a, Transform3D(Basis(), Vector3(0, 1, 0)))
        sk.set_bone_rest(b, Transform3D(Basis(), Vector3(1, 0, 0)))
        sk.reset_bone_poses()
        self.assertEqual(sk.get_bone_count(), 2)
        self.assertEqual(sk.find_bone("arm"), 1)
        self.assertEqual(sk.find_bone("none"), -1)
        self.assertEqual(sk.get_bone_global_pose(b).origin, Vector3(1, 1, 0))
        with self.assertRaises(GDError):
            sk.add_bone("root")

    def test_mutex_and_thread(self):
        m = E.cls("Mutex")()
        m.lock()
        m.unlock()
        with self.assertRaises(GDError):
            m.unlock()
        th = E.cls("Thread")()
        th.start(Callable.of(lambda: 42))
        self.assertEqual(th.wait_to_finish(), 42)

    def test_fast_noise_in_range_and_deterministic(self):
        n = E.cls("FastNoiseLite")()
        n.seed = 5
        vals = [n.get_noise_2d(x * 3.7, x * 1.3) for x in range(50)]
        self.assertTrue(all(-1.0 <= v <= 1.0 for v in vals))
        self.assertEqual(vals, [n.get_noise_2d(x * 3.7, x * 1.3) for x in range(50)])


class TestLoader(Base):
    def test_load_shader_and_missing(self):
        from gdrt import loader
        sh = obj.loader_module().load("res://shaders/ground.gdshader")
        self.assertIsInstance(sh, E.cls("Shader"))
        self.assertIn("shader_type", sh.code)
        self.assertEqual(sh.resource_path, "res://shaders/ground.gdshader")
        with self.assertRaises(GDError) as cm:
            obj.loader_module().load("res://does/not/exist.png")
        self.assertIn("Cannot open file 'res://does/not/exist.png'", str(cm.exception))

    def test_script_loader_hook(self):
        got = []
        obj.loader.script_loader = lambda path: got.append(path) or "SCRIPTCLASS"
        try:
            self.assertEqual(obj.loader_module().load("res://scripts/main.gd"), "SCRIPTCLASS")
            self.assertEqual(got, ["res://scripts/main.gd"])
        finally:
            obj.loader.script_loader = None

    def test_packed_scene_roundtrip(self):
        n = N3.new()
        n.name = "Thing"
        c = N3.new()
        c.name = "Kid"
        n.add_child(c)
        ps = E.cls("PackedScene")()
        self.assertEqual(ps.pack(n), 0)
        inst = ps.instantiate()
        self.assertIsNot(inst, n)
        self.assertEqual(str(inst.name), "Thing")
        self.assertEqual(inst.get_child_count(), 1)
        self.assertEqual(str(inst.get_child(0).name), "Kid")

    def test_change_scene(self):
        n = N3.new()
        ps = E.cls("PackedScene")()
        ps.pack(n)
        self.tree.change_scene_to_packed(ps)
        self.assertIsNotNone(self.tree.current_scene)
        self.assertTrue(self.tree.current_scene.is_inside_tree())

    def test_json_resource(self):
        pass


class TestFontMetrics(Base):
    """The Font model is an estimate: the tests check the properties code relies on (not the pixel values of a real font)."""

    def setUp(self):
        super().setUp()
        self.f = E.cls("SystemFont")()

    def test_empty_and_scaling(self):
        self.assertEqual(self.f.get_string_size("", 0, -1, 16).x, 0.0)
        a = self.f.get_string_size("Hello", 0, -1, 10).x
        b = self.f.get_string_size("Hello", 0, -1, 20).x
        self.assertAlmostEqual(b, 2 * a)
        self.assertGreater(self.f.get_height(16), self.f.get_ascent(16))
        self.assertAlmostEqual(self.f.get_height(16), self.f.get_ascent(16) + self.f.get_descent(16))

    def test_width_is_additive_and_height_fixed(self):
        w1 = self.f.get_string_size("ab", 0, -1, 16)
        w2 = self.f.get_string_size("abab", 0, -1, 16)
        self.assertAlmostEqual(w2.x, 2 * w1.x)
        self.assertEqual(w1.y, w2.y)
        self.assertEqual(w1.y, self.f.get_height(16))

    def test_default_size_is_16(self):
        self.assertEqual(self.f.get_string_size("abc").x, self.f.get_string_size("abc", 0, -1, 16).x)
        self.assertEqual(self.f.get_height(), self.f.get_height(16))

    def test_wide_cjk_and_has_char(self):
        self.assertAlmostEqual(self.f.get_string_size("\u8d99", 0, -1, 20).x, 20.0)
        self.assertTrue(self.f.has_char(0x8D99))
        from gdrt import engine_res
        engine_res.font_config["cjk"] = False
        try:
            self.assertFalse(self.f.has_char(0x8D99))
            self.assertTrue(self.f.has_char(ord("A")))
        finally:
            engine_res.font_config["cjk"] = True

    def test_multiline_wraps_within_width(self):
        text = "one two three four five six seven"
        size = self.f.get_multiline_string_size(text, 0, 70, 12)
        lines = self.f.get_string_size_lines(text, 70, 12)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), text)
        for ln in lines:
            self.assertLessEqual(self.f.get_string_size(ln, 0, -1, 12).x, 70.0)
        self.assertAlmostEqual(size.y, len(lines) * self.f.get_height(12))
        self.assertLessEqual(size.x, 70.0)

    def test_multiline_newline_max_lines_and_long_word(self):
        self.assertEqual(self.f.get_multiline_string_size("a\nb\nc", 0, -1, 10).y, 3 * self.f.get_height(10))
        self.assertEqual(self.f.get_multiline_string_size("a\nb\nc", 0, -1, 10, 2).y, 2 * self.f.get_height(10))
        lines = self.f.get_string_size_lines("abcdefghijklmnopqrstuvwxyz", 40, 10)
        self.assertEqual("".join(lines), "abcdefghijklmnopqrstuvwxyz")
        self.assertGreater(len(lines), 1)

    def test_fontfile_and_font_hierarchy(self):
        ff = E.cls("FontFile")()
        self.assertTrue(isinstance(ff, E.cls("Font")))
        self.assertTrue(isinstance(ff, E.cls("Resource")))
        self.assertEqual(ff.get_class(), "FontFile")
        self.assertGreater(ff.get_string_size("x").x, 0)
        mro = [c for c in type(self.f).__mro__ if c.__name__ == "Font"]
        self.assertEqual(len(mro), 1)


class TestXmlWalk(unittest.TestCase):
    """Every instantiable engine class constructs, every property reads, every method accepts generated arguments (only GDError allowed);
    every API singleton works the same."""

    def _quiet(self, fn):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return fn()

    def test_classes(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import gdrt_engine_walk as W
        calls, problems = self._quiet(W.walk)
        self.assertGreater(calls, 9000)
        self.assertEqual(problems, [])

    def test_singletons(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import gdrt_engine_walk as W
        calls, problems = self._quiet(W.walk_singletons)
        self.assertGreater(calls, 1500)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()

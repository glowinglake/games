"""Tests of gdrt.obj: objects, signals, callables, coroutines, free(), is/cast.
Expected values follow Godot 4 semantics (class reference and engine behaviour), not the output of this implementation."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from gdrt import obj  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.obj import (Callable, Signal, RefCounted, Resource, GDObject, GDEnum, GDAttributeError, await_, co, start_coroutine,  # noqa: E402
                      is_, cast, pyname, new, is_instance_valid, flush_deferred)
from gdrt.containers import Array  # noqa: E402


def mkclass(name="T", base=RefCounted, signals=(), params=None, **members):
    ns = {"_gd_path": "res://%s.gd" % name, "_gd_name": name, "_gd_signals": signals}
    if params:
        ns["_gd_signal_params"] = params
    ns.update(members)
    return type(name, (base,), ns)


class TestConstruction(unittest.TestCase):
    def test_init_order_and_args(self):
        log = []

        def pinit(self):
            log.append("parent members")
            self.a = 1

        def cinit(self):
            log.append("child members")
            self.b = 2

        P = mkclass("P", _gd_init_members=pinit, _init=lambda self, x=0: log.append("P._init %s" % x))
        C = mkclass("C", base=P, _gd_init_members=lambda self: (P._gd_init_members(self), cinit(self)),
                    _init=lambda self, x=0: log.append("C._init %s" % x))
        c = C.new(7)
        self.assertEqual(log, ["parent members", "child members", "C._init 7"])
        self.assertEqual((c.a, c.b), (1, 2))

    def test_new_equals_call(self):
        A = mkclass("A", _init=lambda self, x: setattr(self, "x", x))
        self.assertEqual(A(3).x, 3)
        self.assertEqual(A.new(4).x, 4)
        self.assertEqual(new(A, 5).x, 5)

    def test_too_many_args_without_init(self):
        A = mkclass("A")
        with self.assertRaises(GDError):
            A.new(1)

    def test_class_name_and_to_string(self):
        A = mkclass("A")
        a = A.new()
        self.assertEqual(a.get_class(), "RefCounted")
        self.assertTrue(str(a).startswith("<RefCounted#"))
        self.assertTrue(a.is_class("Object"))
        self.assertTrue(a.is_class("RefCounted"))
        self.assertFalse(a.is_class("Node"))
        self.assertNotEqual(a.get_instance_id(), A.new().get_instance_id())

    def test_custom_to_string(self):
        A = mkclass("A", _to_string=lambda self: "hello")
        self.assertEqual(str(A.new()), "hello")

    def test_pyname(self):
        self.assertEqual(pyname("from"), "from_")
        self.assertEqual(pyname("lambda"), "lambda_")
        self.assertEqual(pyname("position"), "position")


class TestAttributes(unittest.TestCase):
    def test_unknown_attribute_message(self):
        a = mkclass("A").new()
        with self.assertRaises(GDError) as cm:
            a.nope
        self.assertIn("Invalid access to property or key 'nope' on a base object of type 'RefCounted'", str(cm.exception))

    def test_getattr_default_works(self):
        a = mkclass("A").new()
        self.assertEqual(getattr(a, "nope", 5), 5)
        self.assertIsInstance(GDAttributeError("x"), AttributeError)

    def test_get_set_call(self):
        A = mkclass("A", f=lambda self, x, y=1: x + y)
        a = A.new()
        a.v = 3
        self.assertEqual(a.get("v"), 3)
        self.assertIsNone(a.get("missing"))
        a.set("v", 9)
        self.assertEqual(a.v, 9)
        self.assertEqual(a.call("f", 1), 2)
        self.assertEqual(a.callv("f", Array([1, 5])), 6)
        with self.assertRaises(GDError):
            a.call("nothing")
        self.assertTrue(a.has_method("f"))
        self.assertFalse(a.has_method("v"))
        self.assertFalse(a.has_method("zzz"))

    def test_meta(self):
        a = mkclass("A").new()
        self.assertFalse(a.has_meta("k"))
        a.set_meta("k", 5)
        self.assertTrue(a.has_meta("k"))
        self.assertEqual(a.get_meta("k"), 5)
        self.assertEqual(a.get_meta("zz", 7), 7)
        with self.assertRaises(GDError):
            a.get_meta("zz")
        a.remove_meta("k")
        self.assertFalse(a.has_meta("k"))

    def test_has_signal(self):
        a = mkclass("A", signals=("hit",)).new()
        self.assertTrue(a.has_signal("hit"))
        self.assertFalse(a.has_signal("miss"))


class TestSignals(unittest.TestCase):
    def setUp(self):
        self.log = []
        log = self.log
        self.A = mkclass("A", signals=("hit", "done"), on_hit=lambda self, n: log.append(("A", n)), on_two=lambda self, a, b: log.append((a, b)))

    def test_emit_order_is_connection_order(self):
        a = self.A.new()
        b = self.A.new()
        a.hit.connect(Callable(b, "on_hit"))
        a.hit.connect(Callable(a, "on_hit"))
        a.hit.emit(1)
        self.assertEqual(self.log, [("A", 1), ("A", 1)])
        self.assertEqual(a.hit.get_connections().size(), 2)

    def test_connect_twice_is_an_error(self):
        a = self.A.new()
        a.hit.connect(Callable(a, "on_hit"))
        with self.assertRaises(GDError) as cm:
            a.hit.connect(Callable(a, "on_hit"))
        self.assertIn("already connected", str(cm.exception))

    def test_one_shot(self):
        a = self.A.new()
        a.hit.connect(Callable(a, "on_hit"), obj.CONNECT_ONE_SHOT)
        a.hit.emit(1)
        a.hit.emit(2)
        self.assertEqual(self.log, [("A", 1)])
        self.assertFalse(a.hit.is_connected(Callable(a, "on_hit")))

    def test_deferred(self):
        a = self.A.new()
        a.hit.connect(Callable(a, "on_hit"), obj.CONNECT_DEFERRED)
        a.hit.emit(3)
        self.assertEqual(self.log, [])
        flush_deferred()
        self.assertEqual(self.log, [("A", 3)])

    def test_disconnect(self):
        a = self.A.new()
        c = Callable(a, "on_hit")
        a.hit.connect(c)
        self.assertTrue(a.hit.is_connected(c))
        a.hit.disconnect(c)
        self.assertFalse(a.hit.is_connected(c))
        a.hit.emit(1)
        self.assertEqual(self.log, [])
        with self.assertRaises(GDError):
            a.hit.disconnect(c)

    def test_arity_error_text(self):
        a = self.A.new()
        a.hit.connect(Callable(a, "on_hit"))
        with self.assertRaises(GDError) as cm:
            a.hit.emit()
        self.assertIn("Error calling from signal 'hit' to callable", str(cm.exception))
        self.assertIn("Method expected 1 arguments, but called with 0.", str(cm.exception))
        with self.assertRaises(GDError) as cm2:
            a.hit.emit(1, 2)
        self.assertIn("Method expected 1 arguments, but called with 2.", str(cm2.exception))

    def test_bind_appends_after_signal_args(self):
        a = self.A.new()
        a.done.connect(Callable(a, "on_two").bind("bound"))
        a.done.emit("sig")
        self.assertEqual(self.log, [("sig", "bound")])

    def test_unbind_drops_trailing_signal_args(self):
        a = self.A.new()
        a.done.connect(Callable(a, "on_hit").unbind(1))
        a.done.emit("x", "ignored")
        self.assertEqual(self.log, [("A", "x")])

    def test_emit_signal_by_name(self):
        a = self.A.new()
        a.connect("hit", Callable(a, "on_hit"))
        a.emit_signal("hit", 5)
        self.assertEqual(self.log, [("A", 5)])
        with self.assertRaises(GDError):
            a.emit_signal("missing")

    def test_disconnect_during_emit(self):
        a = self.A.new()
        c2 = Callable(a, "on_hit")

        def first(n):
            self.log.append("first")
            a.hit.disconnect(c2)
        a.hit.connect(Callable.of(first))
        a.hit.connect(c2)
        a.hit.emit(1)
        self.assertEqual(self.log, ["first"])

    def test_freed_target_is_skipped(self):
        a = self.A.new()
        b = self.A.new()
        a.hit.connect(Callable(b, "on_hit"))
        b.free()
        a.hit.emit(1)
        self.assertEqual(self.log, [])

    def test_python_callable_connect(self):
        a = self.A.new()
        got = []
        a.hit.connect(lambda n: got.append(n))
        a.hit.emit(8)
        self.assertEqual(got, [8])

    def test_user_signal(self):
        a = self.A.new()
        a.add_user_signal("custom", [{"name": "x"}])
        self.assertTrue(a.has_user_signal("custom"))
        got = []
        a.custom.connect(lambda x: got.append(x))
        a.emit_signal("custom", 1)
        self.assertEqual(got, [1])


class TestCallable(unittest.TestCase):
    def test_null_callable(self):
        c = Callable()
        self.assertTrue(c.is_null())
        self.assertFalse(c.is_valid())
        with self.assertRaises(GDError):
            c.call()

    def test_method_callable(self):
        A = mkclass("A", add=lambda self, a, b: a + b)
        a = A.new()
        c = Callable(a, "add")
        self.assertFalse(c.is_null())
        self.assertTrue(c.is_valid())
        self.assertIs(c.get_object(), a)
        self.assertEqual(str(c.get_method()), "add")
        self.assertEqual(c.call(1, 2), 3)
        self.assertEqual(c.callv(Array([4, 5])), 9)
        self.assertEqual(c(1, 1), 2)

    def test_bind_order_newest_first(self):
        f = Callable.of(lambda *a: a)
        self.assertEqual(f.bind(1).call("x"), ("x", 1))
        self.assertEqual(f.bind(1).bind(2).call("x"), ("x", 2, 1))
        self.assertEqual(f.bind(1, 2).call(), (1, 2))

    def test_unbind(self):
        f = Callable.of(lambda *a: a)
        self.assertEqual(f.unbind(1).call(1, 2, 3), (1, 2))
        self.assertEqual(f.unbind(2).call(1, 2, 3), (1,))

    def test_equality_and_hash(self):
        A = mkclass("A", m=lambda self: 1)
        a = A.new()
        self.assertEqual(Callable(a, "m"), Callable(a, "m"))
        self.assertNotEqual(Callable(a, "m"), Callable(A.new(), "m"))
        self.assertEqual(hash(Callable(a, "m")), hash(Callable(a, "m")))
        self.assertNotEqual(Callable(a, "m").bind(1), Callable(a, "m"))

    def test_freed_object(self):
        A = mkclass("A", m=lambda self: 1)
        a = A.new()
        c = Callable(a, "m")
        a.free()
        self.assertFalse(c.is_valid())
        with self.assertRaises(GDError):
            c.call()

    def test_missing_method(self):
        a = mkclass("A").new()
        with self.assertRaises(GDError):
            Callable(a, "zzz").call()
        self.assertFalse(Callable(a, "zzz").is_valid())

    def test_arity_check(self):
        c = Callable.of(lambda a, b: 0)
        with self.assertRaises(GDError):
            c.call(1)
        with self.assertRaises(GDError):
            c.call(1, 2, 3)
        self.assertEqual(Callable.of(lambda a, b=2: a + b).call(1), 3)

    def test_argument_count(self):
        A = mkclass("A", m=lambda self, a, b: 0)
        a = A.new()
        self.assertEqual(Callable(a, "m").get_argument_count(), 2)
        self.assertEqual(Callable(a, "m").bind(1).get_argument_count(), 1)

    def test_lambda_is_custom(self):
        c = Callable.of(lambda: 1)
        self.assertTrue(c.is_custom())
        self.assertEqual(c.call(), 1)


class TestFree(unittest.TestCase):
    def test_free_makes_access_fail(self):
        A = mkclass("A")
        a = A.new()
        a.x = 1
        self.assertTrue(is_instance_valid(a))
        a.free()
        self.assertFalse(is_instance_valid(a))
        with self.assertRaises(GDError) as cm:
            a.x
        self.assertIn("previously freed", str(cm.exception))
        self.assertEqual(str(a), "<Freed Object>")
        with self.assertRaises(GDError):
            a.free()

    def test_is_instance_valid_values(self):
        self.assertFalse(is_instance_valid(None))
        self.assertFalse(is_instance_valid(5))
        self.assertTrue(is_instance_valid(RefCounted.new()))

    def test_freed_instances_fail_isinstance_cast(self):
        A = mkclass("A")
        a = A.new()
        a.free()
        self.assertFalse(is_(a, A))


class TestCoroutines(unittest.TestCase):
    def test_await_signal_returns_value(self):
        A = mkclass("A", signals=("done",))
        a = A.new()
        out = []

        def run():
            v = yield await_(a.done)
            out.append(v)
            return v * 2
        r = co(run())
        self.assertFalse(r.done)
        self.assertTrue(r.is_valid())
        a.done.emit(21)
        self.assertTrue(r.done)
        self.assertEqual(r.result, 42)
        self.assertEqual(out, [21])

    def test_await_signal_without_args_gives_null(self):
        a = mkclass("A", signals=("done",)).new()
        got = []

        def run():
            got.append((yield await_(a.done)))
        co(run())
        a.done.emit()
        self.assertEqual(got, [None])

    def test_await_signal_with_two_args_gives_array(self):
        a = mkclass("A", signals=("done",)).new()
        got = []

        def run():
            got.append((yield await_(a.done)))
        co(run())
        a.done.emit(1, 2)
        self.assertEqual(list(got[0]), [1, 2])
        self.assertIsInstance(got[0], Array)

    def test_finishing_at_once_returns_the_value(self):
        def run():
            if False:
                yield
            return 5
        self.assertEqual(co(run()), 5)

    def test_await_plain_value_continues(self):
        def run():
            v = yield await_(7)
            return v + 1
        self.assertEqual(co(run()), 8)

    def test_await_coroutine(self):
        A = mkclass("A", signals=("done",))
        a = A.new()

        def inner():
            v = yield await_(a.done)
            return v + 1

        def outer():
            r = yield await_(co(inner()))
            return r * 10
        c = co(outer())
        a.done.emit(1)
        self.assertTrue(c.done)
        self.assertEqual(c.result, 20)

    def test_callable_call_starts_coroutines(self):
        a = mkclass("A", signals=("s",)).new()

        def run():
            yield await_(a.s)
            return 1
        r = Callable.of(run).call()
        self.assertIsInstance(r, obj.Coroutine)

    def test_completed_signal(self):
        a = mkclass("A", signals=("s",)).new()
        got = []

        def run():
            yield await_(a.s)
            return 3
        c = co(run())
        c.completed.connect(lambda v: got.append(v))
        a.s.emit()
        self.assertEqual(got, [3])

    def test_init_coroutine_runs(self):
        a = mkclass("A", signals=("s",))
        done = []

        def _init(self):
            yield await_(self.s)
            done.append(1)
        T = mkclass("T", base=a, _init=_init)
        t = T.new()
        self.assertEqual(done, [])
        t.s.emit()
        self.assertEqual(done, [1])


class TestIsCast(unittest.TestCase):
    def test_script_class_is(self):
        A = mkclass("A")
        B = mkclass("B", base=A)
        self.assertTrue(is_(B.new(), A))
        self.assertTrue(is_(B.new(), B))
        self.assertFalse(is_(A.new(), B))
        self.assertFalse(is_(None, A))

    def test_builtin_is(self):
        self.assertTrue(is_(5, int))
        self.assertFalse(is_(5, float))
        self.assertTrue(is_(5.0, float))
        self.assertTrue(is_("a", str))
        self.assertFalse(is_(True, int))
        self.assertTrue(is_(True, bool))
        self.assertTrue(is_(5, "int"))
        self.assertTrue(is_(RefCounted.new(), "RefCounted"))
        self.assertTrue(is_(RefCounted.new(), "Object"))

    def test_cast_objects(self):
        A = mkclass("A")
        B = mkclass("B", base=A)
        a, b = A.new(), B.new()
        self.assertIs(cast(b, A), b)
        self.assertIsNone(cast(a, B))
        self.assertIsNone(cast(None, A))

    def test_cast_builtin(self):
        self.assertEqual(cast(3.9, int), 3)
        self.assertEqual(cast(3, float), 3.0)
        self.assertEqual(cast("12", int), 12)
        self.assertEqual(cast(5, str), "5")


class TestEnum(unittest.TestCase):
    def test_enum_access(self):
        e = GDEnum("Phase", {"IDLE": 0, "RUN": 1})
        self.assertEqual(e.IDLE, 0)
        self.assertEqual(e.RUN, 1)
        self.assertEqual(e["RUN"], 1)
        self.assertEqual(list(e.keys()), ["IDLE", "RUN"])
        with self.assertRaises(GDError):
            e.NOPE


class TestResource(unittest.TestCase):
    def test_resource_defaults(self):
        r = Resource.new()
        self.assertEqual(r.resource_path, "")
        self.assertEqual(r.resource_name, "")
        r.resource_name = "x"
        self.assertEqual(r.resource_name, "x")

    def test_changed_signal(self):
        r = Resource.new()
        got = []
        r.changed.connect(lambda: got.append(1))
        r.emit_changed()
        self.assertEqual(got, [1])

    def test_duplicate_is_independent(self):
        r = Resource.new()
        r.resource_name = "a"
        d = r.duplicate()
        d.resource_name = "b"
        self.assertEqual(r.resource_name, "a")
        self.assertNotEqual(r.get_instance_id(), d.get_instance_id())


if __name__ == "__main__":
    unittest.main()

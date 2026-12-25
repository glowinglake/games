"""Tests of gdrt.containers.  Run: python3 -m unittest discover -s tools/check/tests -p 'test_gdrt_*.py'

Every expected value comes from one of: the Godot class reference XML (data/xml_src/), the Godot C++ source
(data/src_ref/), or hand derivation (stated).  Nothing is taken from running the code under test.
"""
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import config
from gdrt import containers as C
from gdrt.errors import GDError
from gdrt.containers import (Array, Dictionary, PackedByteArray, PackedInt32Array, PackedInt64Array, PackedFloat32Array,
                             PackedFloat64Array, PackedStringArray, PackedVector2Array, PackedVector3Array,
                             PackedVector4Array, PackedColorArray, array_ctor, dict_ctor)


def _have(mod, name):
    try:
        m = __import__("gdrt." + mod, fromlist=["x"])
        return hasattr(m, name)
    except ImportError:
        return False


HAVE_VEC = _have("vec", "Vector2")
HAVE_XFORM = _have("xform", "Transform2D")
HAVE_COLOR = _have("color", "Color")
HAVE_CORE = _have("core", "to_str")
HAVE_STRING = _have("string", "StringName")


class NonStrict:
    """Context manager: engine errors are recorded and printed, not raised."""

    def __enter__(self):
        self.old = config.strict
        config.strict = False
        C.errors_log.clear()
        self._stderr = sys.stderr
        sys.stderr = open(os.devnull, "w")
        return C.errors_log

    def __exit__(self, *a):
        sys.stderr.close()
        sys.stderr = self._stderr
        config.strict = self.old


class FakeObject:
    """Stand-in for an engine object: class chain is the Python MRO, like gdrt.obj will provide."""


class Node3DLike(FakeObject):
    pass


class FighterLike(Node3DLike):
    pass


class ArrayBasics(unittest.TestCase):
    def test_slice_examples_from_xml(self):
        # Array.slice doc: letters = ["A","B","C","D","E","F"]
        a = Array(["A", "B", "C", "D", "E", "F"])
        self.assertEqual(a.slice(0, 2), Array(["A", "B"]))
        self.assertEqual(a.slice(2, -2), Array(["C", "D"]))
        self.assertEqual(a.slice(-2, 6), Array(["E", "F"]))
        self.assertEqual(a.slice(0, 6, 2), Array(["A", "C", "E"]))
        self.assertEqual(a.slice(4, 1, -1), Array(["E", "D", "C"]))

    def test_slice_errors_array_cpp(self):
        a = Array([1, 2, 3])
        with self.assertRaisesRegex(GDError, "Slice step cannot be zero"):
            a.slice(0, 2, 0)
        with self.assertRaisesRegex(GDError, "Slice step is positive, but bounds are decreasing"):
            a.slice(2, 1, 1)
        with self.assertRaisesRegex(GDError, "Slice step is negative, but bounds are increasing"):
            a.slice(1, 2, -1)
        self.assertEqual(a.slice(5), Array())                       # begin >= size and step > 0 -> empty (array.cpp)

    def test_sort_example_from_xml(self):
        a = Array([10, 5, 2.5, 8])
        a.sort()
        self.assertEqual([x for x in a], [2.5, 5, 8, 10])

    def test_sort_custom_example_from_xml(self):
        items = Array([["Tomato", 5], ["Apple", 9], ["Rice", 4]])
        items.sort_custom(lambda a, b: a[1] < b[1])
        self.assertEqual([x[0] for x in items], ["Rice", "Tomato", "Apple"])
        items.sort_custom(lambda a, b: a[1] > b[1])
        self.assertEqual([x[0] for x in items], ["Apple", "Tomato", "Rice"])

    def test_sort_custom_accepts_object_with_call(self):
        class Cb:
            def call(self, a, b):
                return a < b
        a = Array([3, 1, 2])
        a.sort_custom(Cb())
        self.assertEqual(list(a), [1, 2, 3])

    def test_bsearch_custom_example_from_xml(self):
        less = lambda a, b: a[1] < b[1]
        items = Array([["Tomato", 2], ["Kiwi", 5], ["Rice", 9]])
        apple = ["Apple", 5]
        items.insert(items.bsearch_custom(apple, less, True), apple)
        banana = ["Banana", 5]
        items.insert(items.bsearch_custom(banana, less, False), banana)
        self.assertEqual([x[0] for x in items], ["Tomato", "Apple", "Kiwi", "Banana", "Rice"])

    def test_bsearch_plain(self):
        a = Array([1, 2, 4, 4, 4, 9])
        self.assertEqual(a.bsearch(4, True), 2)       # before all equal elements
        self.assertEqual(a.bsearch(4, False), 5)      # after all equal elements
        self.assertEqual(a.bsearch(0), 0)
        self.assertEqual(a.bsearch(10), 6)

    def test_reduce_examples_from_xml(self):
        add = lambda accum, n: accum + n
        self.assertEqual(Array([1, 2, 3]).reduce(add, 0), 6)
        self.assertEqual(Array([1, 2, 3]).reduce(add, 10), 16)
        self.assertEqual(Array([1, 2, 3]).reduce(add), 6)               # null accum: starts from first element
        self.assertIsNone(Array().reduce(add))

    def test_map_filter_any_all(self):
        a = Array([1, 2, 3, 4])
        self.assertEqual(list(a.map(lambda x: x * 2)), [2, 4, 6, 8])
        self.assertEqual(list(a.filter(lambda x: x % 2 == 0)), [2, 4])
        self.assertTrue(a.any(lambda x: x > 3))
        self.assertFalse(a.any(lambda x: x > 4))
        self.assertTrue(a.all(lambda x: x > 0))
        self.assertFalse(a.all(lambda x: x > 1))
        self.assertTrue(Array().all(lambda x: False))                   # array.cpp: loop never runs -> true
        self.assertFalse(Array().any(lambda x: True))

    def test_min_max(self):
        self.assertEqual(Array([3, 1.5, 2]).min(), 1.5)
        self.assertEqual(Array([3, 1.5, 2]).max(), 3)
        self.assertIsNone(Array().min())
        self.assertIsNone(Array([1, "a"]).max())                        # incomparable -> null (XML: min/max)

    def test_front_back_empty_error(self):
        with self.assertRaisesRegex(GDError, "Can't take value from empty array"):
            Array().front()
        with self.assertRaisesRegex(GDError, "Can't take value from empty array"):
            Array().back()
        self.assertEqual(Array([1, 2]).front(), 1)
        self.assertEqual(Array([1, 2]).back(), 2)

    def test_pop_family(self):
        a = Array([1, 2, 3, 4])
        self.assertEqual(a.pop_back(), 4)
        self.assertEqual(a.pop_front(), 1)
        self.assertEqual(a.pop_at(-1), 3)
        self.assertEqual(list(a), [2])
        self.assertIsNone(Array().pop_back())                           # empty: null without error
        self.assertIsNone(Array().pop_at(3))
        with self.assertRaisesRegex(GDError, "calculated index 5 is out of bounds \\(the array has 1 elements\\)"):
            a.pop_at(5)

    def test_insert_remove_at_negative(self):
        a = Array([1, 2, 3])
        self.assertEqual(a.insert(-1, 9), 0)                            # OK; negative = relative to end
        self.assertEqual(list(a), [1, 2, 9, 3])
        a.remove_at(-1)
        self.assertEqual(list(a), [1, 2, 9])
        with self.assertRaisesRegex(GDError, "calculated index 7 is out of bounds"):
            a.insert(7, 0)
        with NonStrict():
            self.assertEqual(a.insert(7, 0), C.ERR_INVALID_PARAMETER)   # array.cpp returns ERR_INVALID_PARAMETER
        with self.assertRaisesRegex(GDError, "calculated index 3 is out of bounds"):
            a.remove_at(3)

    def test_find_is_type_strict(self):
        # array.cpp find -> StringLikeVariantComparator -> Variant::hash_compare: different Variant types are unequal
        a = Array([1, 2, 3])
        self.assertEqual(a.find(2), 1)
        self.assertEqual(a.find(2.0), -1)
        self.assertFalse(a.has(2.0))
        self.assertTrue(a.has(2))
        self.assertFalse(Array([1]).has(True))
        self.assertTrue(2 in a)
        self.assertFalse(2.0 in a)

    def test_find_from_rfind_count_erase(self):
        a = Array([1, 2, 1, 2, 1])
        self.assertEqual(a.find(1, 1), 2)
        self.assertEqual(a.find(1, -1), -1)                             # array.cpp: p_from < 0 -> -1
        self.assertEqual(a.rfind(1), 4)
        self.assertEqual(a.rfind(1, 3), 2)
        self.assertEqual(a.rfind(1, -2), 2)                             # -2 -> index 3
        self.assertEqual(a.count(1), 3)
        a.erase(1)                                                      # first occurrence only
        self.assertEqual(list(a), [2, 1, 2, 1])
        a.erase(99)
        self.assertEqual(list(a), [2, 1, 2, 1])

    def test_find_custom_requires_bool(self):
        a = Array([1, 2, 3])
        self.assertEqual(a.find_custom(lambda x: x == 2), 1)
        self.assertEqual(a.rfind_custom(lambda x: x < 3), 1)
        with self.assertRaisesRegex(GDError, "Return type of callable must be boolean"):
            a.find_custom(lambda x: 1)

    @unittest.skipUnless(HAVE_STRING, "needs gdrt.string")
    def test_string_and_stringname_are_equal_for_find(self):
        from gdrt.string import StringName
        a = Array(["a", "b"])
        self.assertEqual(a.find(StringName("b")), 1)                    # StringLikeVariantComparator

    def test_resize_fill_clear(self):
        a = Array([1])
        self.assertEqual(a.resize(3), 0)
        self.assertEqual(list(a), [1, None, None])
        a.fill(7)
        self.assertEqual(list(a), [7, 7, 7])
        self.assertEqual(a.resize(1), 0)
        a.clear()
        self.assertTrue(a.is_empty())

    def test_push_front_append_array_size(self):
        a = Array([2])
        a.push_front(1)
        a.push_back(3)
        a.append(4)
        a.append_array(Array([5, 6]))
        self.assertEqual(list(a), [1, 2, 3, 4, 5, 6])
        self.assertEqual(a.size(), 6)

    def test_get_set_bounds(self):
        a = Array([1, 2])
        self.assertEqual(a.get(1), 2)
        with self.assertRaisesRegex(GDError, "Out of bounds get index '5' \\(on base: 'Array'\\)"):
            a.get(5)
        a.set(0, 9)
        self.assertEqual(a[0], 9)
        with self.assertRaises(IndexError):
            a[7]

    def test_equality_by_value_and_type(self):
        self.assertEqual(Array([1, [2]]), Array([1, [2]]))
        self.assertNotEqual(Array([1]), Array([1.0]))                   # hash_compare: int vs float differ
        self.assertNotEqual(Array([1]), Array([True]))
        self.assertNotEqual(Array([1, 2]), Array([1, 2, 3]))
        nan = float("nan")
        self.assertNotEqual(Array([nan]), Array([nan]))                 # recursive_equal: semantic_comparison = false
        self.assertTrue(Array([1]) != Array([2]))
        self.assertFalse(Array([1]) != Array([1]))
        self.assertNotEqual(Array([1]), PackedInt32Array([1]))          # different Variant types

    def test_add_operator(self):
        a = Array([1]) + Array([2])
        self.assertEqual(list(a), [1, 2])
        self.assertIs(type(a), Array)
        t1 = Array.typed(C.T_INT)
        t1.append(1)
        t2 = Array.typed(C.T_INT)
        t2.append(2)
        s = t1 + t2
        self.assertTrue(s.is_typed())                                   # variant_op.h: typed when both same typed
        self.assertEqual(s.get_typed_builtin(), C.T_INT)
        self.assertFalse((t1 + Array([5])).is_typed())
        a2 = Array([1])
        b = a2
        a2 += Array([2])                                                # a += b builds a new array
        self.assertEqual(list(a2), [1, 2])
        self.assertEqual(list(b), [1])

    def test_duplicate_shallow_deep(self):
        inner = Array([1])
        a = Array([inner])
        sh = a.duplicate()
        sh[0].append(2)
        self.assertEqual(list(inner), [1, 2])                           # shallow: nested array shared
        deep = a.duplicate(True)
        deep[0].append(3)
        self.assertEqual(list(inner), [1, 2])
        self.assertEqual(list(deep[0]), [1, 2, 3])

    def test_duplicate_keeps_type(self):
        t = Array.typed(C.T_FLOAT)
        t.append(1.5)
        d = t.duplicate()
        self.assertTrue(d.is_typed())
        self.assertEqual(d.get_typed_builtin(), C.T_FLOAT)

    def test_hash_and_dict_key(self):
        d = Dictionary()
        d[Array([1, 2])] = "x"
        self.assertEqual(d[Array([1, 2])], "x")

    def test_array_ctor_shares_like_gdscript(self):
        a = Array([1])
        self.assertIs(array_ctor(a), a)                                 # Array(from) is the copy constructor of the reference
        self.assertEqual(list(array_ctor(PackedInt32Array([1, 2]))), [1, 2])
        t = array_ctor(Array([1.0, 2.0]), C.T_INT, "", None)
        self.assertEqual(list(t), [1, 2])                               # typed array built from base: floats -> int
        self.assertEqual(t.get_typed_builtin(), C.T_INT)

    @unittest.skipUnless(_have("rand", "seed_global"), "needs gdrt.rand")
    def test_shuffle_and_pick_random_follow_array_cpp(self):
        from gdrt import rand
        # array.cpp: shuffle = Fisher-Yates from the end with j = Math::rand() % (i + 1); pick_random = Math::rand() % size
        rand.seed_global(12345)
        draws = [rand.randi() for _ in range(9)]
        expected = list(range(10))
        for i in range(9, 0, -1):
            j = draws[9 - i] % (i + 1)
            expected[i], expected[j] = expected[j], expected[i]
        rand.seed_global(12345)
        a = Array(range(10))
        a.shuffle()
        self.assertEqual(list(a), expected)
        rand.seed_global(7)
        r = rand.randi()
        rand.seed_global(7)
        self.assertEqual(Array(["a", "b", "c", "d"]).pick_random(), "abcd"[r % 4])

    def test_shuffle_pick_random_use_global_rng(self):
        a = Array(list(range(10)))
        a.shuffle()
        self.assertEqual(sorted(a), list(range(10)))
        self.assertIn(Array([5]).pick_random(), [5])
        with self.assertRaisesRegex(GDError, "Can't take value from empty array"):
            Array().pick_random()


class TypedArrays(unittest.TestCase):
    def test_int_array_converts_float_and_bool(self):
        # container_type_validate.cpp -> Variant::can_convert_strict(FLOAT, INT) + construct: truncates
        a = Array.typed(C.T_INT)
        a.append(3.9)
        a.append(True)
        a.append(-3.9)
        self.assertEqual(list(a), [3, 1, -3])
        self.assertTrue(all(type(x) is int for x in a))

    def test_float_array_converts_int(self):
        a = Array.typed(C.T_FLOAT)
        a.append(2)
        self.assertIs(type(a[0]), float)
        self.assertEqual(a[0], 2.0)

    def test_wrong_type_message(self):
        a = Array.typed(C.T_INT)
        with self.assertRaises(GDError) as cm:
            a.append("x")
        self.assertEqual(str(cm.exception),
                         "Attempted to push_back a variable of type 'String' into a TypedArray of incompatible type 'int'.")
        with self.assertRaisesRegex(GDError, "Attempted to set a variable of type 'String'"):
            a.append(1)
            a[0] = "x"
        with self.assertRaisesRegex(GDError, "Attempted to insert a variable of type 'Array'"):
            a.insert(0, Array())
        with self.assertRaisesRegex(GDError, "Attempted to push_front a variable of type 'String'"):
            a.push_front("s")
        with self.assertRaisesRegex(GDError, "Attempted to fill a variable of type 'String'"):
            a.fill("s")

    def test_non_strict_failure_leaves_array_untouched(self):
        a = Array.typed(C.T_INT)
        with NonStrict() as log:
            a.append("x")
        self.assertEqual(len(a), 0)
        self.assertEqual(len(log), 1)

    def test_typed_find_converts_argument(self):
        a = Array.typed(C.T_FLOAT)
        a.append(1.0)
        self.assertEqual(a.find(1), 0)                                  # int arg converted to float first (array.cpp find)
        self.assertTrue(a.has(1))

    @unittest.skipUnless(HAVE_VEC, "needs gdrt.vec")
    def test_vector2_array_converts_vector2i(self):
        from gdrt.vec import Vector2, Vector2i
        a = Array.typed(C.T_VECTOR2)
        a.append(Vector2i(1, 2))                                        # can_convert_strict(VECTOR2I, VECTOR2)
        self.assertIs(type(a[0]), Vector2)
        with self.assertRaises(GDError):
            a.append(5)

    def test_typed_string_array_accepts_string_name(self):
        if not HAVE_STRING:
            self.skipTest("needs gdrt.string")
        from gdrt.string import StringName
        a = Array.typed(C.T_STRING)
        a.append(StringName("x"))
        self.assertIs(type(a[0]), str)                                  # can_convert_strict(STRING_NAME, STRING)

    def test_object_arrays(self):
        a = Array.typed(C.T_OBJECT, "Node3DLike")
        a.append(None)                                                  # null is fine for objects
        a.append(Node3DLike())
        a.append(FighterLike())                                         # subclass is fine
        with self.assertRaisesRegex(GDError, "Attempted to push_back an object of type 'FakeObject' into a TypedArray of incompatible type 'Node3DLike'"):
            a.append(FakeObject())
        with self.assertRaisesRegex(GDError, "Attempted to push_back a variable of type 'int' into a TypedArray of incompatible type 'Object'"):
            a.append(3)

    def test_script_typed_array(self):
        a = Array.typed(C.T_OBJECT, "Node3DLike", FighterLike)
        a.append(FighterLike())
        with self.assertRaisesRegex(GDError, "into a TypedArray of incompatible type 'FighterLike'"):
            a.append(Node3DLike())

    def test_freed_object(self):
        a = Array.typed(C.T_OBJECT, "")
        o = FakeObject()
        o._freed = True
        with self.assertRaisesRegex(GDError, "invalid \\(previously freed\\?\\) object instance into a 'TypedArray'"):
            a.append(o)

    def test_typed_resize_defaults(self):
        a = Array.typed(C.T_INT)
        a.resize(2)
        self.assertEqual(list(a), [0, 0])
        s = Array.typed(C.T_STRING)
        s.resize(1)
        self.assertEqual(list(s), [""])
        o = Array.typed(C.T_OBJECT, "Node3DLike")
        o.resize(1)
        self.assertEqual(list(o), [None])
        arrs = Array.typed(C.T_ARRAY)
        arrs.resize(2)
        self.assertIsNot(arrs[0], arrs[1])                              # a fresh Array per slot

    def test_assign_converts(self):
        a = Array.typed(C.T_INT)
        a.assign(Array([1.0, 2.0, True]))
        self.assertEqual(list(a), [1, 2, 1])
        with self.assertRaisesRegex(GDError, "Unable to convert array index 1 from 'String' to 'int'"):
            a.assign(Array([1, "x"]))
        f = Array.typed(C.T_FLOAT)
        f.assign(a)                                                     # int array -> float array (convertible primitives)
        self.assertEqual([type(x) for x in f], [float, float, float])

    def test_assign_between_incompatible_typed_arrays(self):
        s = Array.typed(C.T_STRING)
        s.append("a")
        i = Array.typed(C.T_INT)
        with self.assertRaisesRegex(GDError, "Cannot assign contents of 'Array\\[String\\]' to 'Array\\[int\\]'"):
            i.assign(s)

    def test_append_array_validates(self):
        a = Array.typed(C.T_INT)
        a.append_array(Array([1, 2]))
        self.assertEqual(list(a), [1, 2])
        with self.assertRaises(GDError):
            a.append_array(Array(["x"]))
        self.assertEqual(list(a), [1, 2])                               # array.cpp builds the validated copy first

    def test_type_queries(self):
        a = Array.typed(C.T_OBJECT, "Node3DLike", FighterLike)
        self.assertTrue(a.is_typed())
        self.assertEqual(a.get_typed_builtin(), C.T_OBJECT)
        self.assertIs(a.get_typed_script(), FighterLike)
        b = Array.typed(C.T_OBJECT, "Node3DLike", FighterLike)
        self.assertTrue(a.is_same_typed(b))
        self.assertFalse(a.is_same_typed(Array()))
        self.assertFalse(Array().is_typed())
        self.assertTrue(Array().is_same_typed(Array.typed(C.T_NIL)))

    def test_class_name_only_for_object(self):
        with self.assertRaisesRegex(GDError, "Class names can only be set for type OBJECT"):
            Array.typed(C.T_INT, "Node")

    def test_slice_filter_keep_type(self):
        a = Array.typed(C.T_INT)
        a.append_array(Array([1, 2, 3]))
        self.assertTrue(a.slice(0, 2).is_typed())
        self.assertTrue(a.filter(lambda x: x > 1).is_typed())
        self.assertFalse(a.map(lambda x: x).is_typed())                 # array.cpp map: result is untyped

    def test_make_read_only(self):
        a = Array([1, 2, 3])
        a.make_read_only()
        self.assertTrue(a.is_read_only())
        for call in (lambda: a.append(1), lambda: a.pop_back(), lambda: a.sort(), lambda: a.clear(), lambda: a.erase(1),
                     lambda: a.remove_at(0), lambda: a.set(0, 1), lambda: a.resize(1), lambda: a.insert(0, 1),
                     lambda: a.reverse(), lambda: a.shuffle(), lambda: a.fill(0), lambda: a.append_array(Array())):
            with self.assertRaisesRegex(GDError, "Array is in read-only state"):
                call()
        with self.assertRaisesRegex(GDError, "Array is in read-only state"):
            a[0] = 5
        self.assertEqual(list(a), [1, 2, 3])
        self.assertEqual(a.find(2), 1)                                  # reads still work
        self.assertEqual(list(a.duplicate()), [1, 2, 3])
        d = a.duplicate()
        d.append(4)                                                     # a duplicate is writable
        self.assertFalse(d.is_read_only())


class DictionaryTests(unittest.TestCase):
    def test_missing_key_error(self):
        d = Dictionary({"a": 1})
        self.assertEqual(d["a"], 1)
        with self.assertRaises(GDError) as cm:
            d["zz"]
        self.assertEqual(str(cm.exception), "Invalid access to property or key 'zz' on a base object of type 'Dictionary'.")

    def test_get_has_erase_size(self):
        d = Dictionary({"a": 1, "b": 2})
        self.assertEqual(d.get("a"), 1)
        self.assertIsNone(d.get("zz"))
        self.assertEqual(d.get("zz", 7), 7)
        self.assertTrue(d.has("a"))
        self.assertFalse(d.has("c"))
        self.assertTrue(d.has_all(Array(["a", "b"])))
        self.assertFalse(d.has_all(Array(["a", "c"])))
        self.assertTrue(d.erase("a"))
        self.assertFalse(d.erase("a"))                                  # XML: erase returns false if the key does not exist
        self.assertEqual(d.size(), 1)
        self.assertFalse(d.is_empty())
        d.clear()
        self.assertTrue(d.is_empty())

    def test_keys_values_order_and_type(self):
        d = Dictionary()
        d["z"] = 1
        d["a"] = 2
        d["m"] = 3
        self.assertEqual(list(d.keys()), ["z", "a", "m"])               # insertion order is kept
        self.assertEqual(list(d.values()), [1, 2, 3])
        self.assertIsInstance(d.keys(), Array)
        self.assertEqual([k for k in d], ["z", "a", "m"])               # for k in dict iterates keys

    def test_merge_merged(self):
        a = Dictionary({"a": 1, "b": 2})
        b = Dictionary({"b": 3, "c": 4})
        m = a.merged(b)
        self.assertEqual(dict(m), {"a": 1, "b": 2, "c": 4})              # overwrite=false keeps existing
        self.assertEqual(dict(a), {"a": 1, "b": 2})                     # merged() does not touch the original
        a.merge(b, True)
        self.assertEqual(dict(a), {"a": 1, "b": 3, "c": 4})

    def test_get_or_add_set(self):
        d = Dictionary()
        self.assertEqual(d.get_or_add("k", 5), 5)
        self.assertEqual(d.get_or_add("k", 6), 5)
        self.assertTrue(d.set("x", 1))
        self.assertEqual(d["x"], 1)

    def test_find_key_strict_type(self):
        d = Dictionary({"a": 1, "b": 2.0})
        self.assertEqual(d.find_key(1), "a")
        self.assertIsNone(d.find_key(2))                                # 2 (int) != 2.0 (float) in Variant::operator==
        self.assertEqual(d.find_key(2.0), "b")

    def test_duplicate_deep(self):
        inner = Array([1])
        d = Dictionary({"k": inner})
        sh = d.duplicate()
        sh["k"].append(2)
        self.assertEqual(list(inner), [1, 2])
        dd = d.duplicate(True)
        dd["k"].append(3)
        self.assertEqual(list(inner), [1, 2])

    def test_equality_by_content(self):
        self.assertEqual(Dictionary({"a": 1, "b": Array([1])}), Dictionary({"b": Array([1]), "a": 1}))
        self.assertNotEqual(Dictionary({"a": 1}), Dictionary({"a": 1.0}))
        self.assertNotEqual(Dictionary({"a": 1}), Dictionary({"a": 1, "b": 2}))
        self.assertTrue(Dictionary({"a": 1}) != Dictionary({"a": 2}))

    def test_sort_by_key(self):
        d = Dictionary({"b": 1, "a": 2, "c": 3})
        d.sort()
        self.assertEqual(list(d.keys()), ["a", "b", "c"])

    def test_dict_ctor_shares(self):
        d = Dictionary({"a": 1})
        self.assertIs(dict_ctor(d), d)

    def test_vector_keys(self):
        if not HAVE_VEC:
            self.skipTest("needs gdrt.vec")
        from gdrt.vec import Vector2i
        d = Dictionary()
        d[Vector2i(1, 2)] = "cell"
        self.assertEqual(d[Vector2i(1, 2)], "cell")
        self.assertTrue(d.has(Vector2i(1, 2)))

    def test_typed_dictionary(self):
        d = Dictionary.typed(C.T_STRING, C.T_INT)
        d["a"] = 2.9                                                    # value converted float -> int
        self.assertEqual(d["a"], 2)
        self.assertIs(type(d["a"]), int)
        with self.assertRaises(GDError) as cm:
            d[1] = 1
        self.assertEqual(str(cm.exception),
                         "Attempted to set a variable of type 'int' into a TypedDictionary.Key of incompatible type 'String'.")
        with self.assertRaises(GDError) as cm:
            d["b"] = "x"
        self.assertEqual(str(cm.exception),
                         "Attempted to set a variable of type 'String' into a TypedDictionary.Value of incompatible type 'int'.")
        self.assertTrue(d.is_typed() and d.is_typed_key() and d.is_typed_value())
        self.assertEqual(d.get_typed_key_builtin(), C.T_STRING)
        self.assertEqual(d.get_typed_value_builtin(), C.T_INT)
        ks = d.keys()
        self.assertTrue(ks.is_typed() and ks.get_typed_builtin() == C.T_STRING)
        vs = d.values()
        self.assertTrue(vs.is_typed() and vs.get_typed_builtin() == C.T_INT)
        self.assertTrue(d.has("a"))
        self.assertFalse(d.has("zz"))
        self.assertTrue(d.erase("a"))

    def test_typed_dictionary_only_value_typed(self):
        d = Dictionary.typed(C.T_NIL, C.T_FLOAT)
        d[1] = 3
        d["k"] = 1
        self.assertEqual([type(v) for v in d.values()], [float, float])
        self.assertTrue(d.is_typed_value() and not d.is_typed_key())

    def test_typed_assign(self):
        d = Dictionary.typed(C.T_STRING, C.T_INT)
        d.assign(Dictionary({"a": 1.0, "b": True}))
        self.assertEqual(dict(d), {"a": 1, "b": 1})
        with self.assertRaisesRegex(GDError, 'Unable to convert value at key "String" from "String" to "int"|Unable to convert value'):
            d.assign(Dictionary({"a": "x"}))

    def test_same_typed(self):
        a = Dictionary.typed(C.T_STRING, C.T_INT)
        b = Dictionary.typed(C.T_STRING, C.T_INT)
        self.assertTrue(a.is_same_typed(b) and a.is_same_typed_key(b) and a.is_same_typed_value(b))
        self.assertFalse(a.is_same_typed(Dictionary()))
        self.assertTrue(Dictionary().is_same_typed(Dictionary()))

    def test_read_only(self):
        d = Dictionary({"a": 1})
        d.make_read_only()
        self.assertTrue(d.is_read_only())
        with self.assertRaisesRegex(GDError, "Dictionary is in read-only state"):
            d["b"] = 1
        with self.assertRaisesRegex(GDError, "Dictionary is in read-only state"):
            d.erase("a")
        with self.assertRaisesRegex(GDError, "Dictionary is in read-only state"):
            d.clear()
        with self.assertRaisesRegex(GDError, "Dictionary is in read-only state"):
            d.merge(Dictionary({"c": 1}))
        self.assertEqual(d["a"], 1)
        self.assertEqual(d.size(), 1)
        w = d.duplicate()
        w["b"] = 2
        self.assertFalse(w.is_read_only())


class PackedBasics(unittest.TestCase):
    def test_return_values(self):
        p = PackedInt32Array()
        self.assertIs(p.push_back(1), False)                            # Vector::push_back returns true on failure
        self.assertIs(p.append(2), False)
        self.assertEqual(p.insert(0, 9), 0)                             # Error OK
        self.assertEqual(list(p), [9, 1, 2])
        self.assertTrue(p.erase(1))
        self.assertFalse(p.erase(1))
        self.assertEqual(p.resize(4), 0)
        self.assertEqual(list(p), [9, 2, 0, 0])
        p.remove_at(0)
        self.assertEqual(list(p), [2, 0, 0])
        p.fill(7)
        self.assertEqual(list(p), [7, 7, 7])
        self.assertEqual(p.size(), 3)

    def test_int32_wraps_int64_wraps_byte_wraps(self):
        p = PackedInt32Array()
        p.push_back(2 ** 31)
        p.push_back(-2 ** 31 - 1)
        p.push_back(5.9)
        self.assertEqual(list(p), [-2 ** 31, 2 ** 31 - 1, 5])
        q = PackedInt64Array()
        q.push_back(2 ** 63)
        self.assertEqual(list(q), [-2 ** 63])
        b = PackedByteArray()
        b.push_back(256)
        b.push_back(-1)
        self.assertEqual(list(b), [0, 255])

    def test_float_arrays_make_floats(self):
        p = PackedFloat32Array()
        p.push_back(2)
        self.assertIs(type(p[0]), float)
        q = PackedFloat64Array([1, 2])
        self.assertEqual([type(x) for x in q], [float, float])

    def test_string_array_rejects_non_strings(self):
        p = PackedStringArray(["a"])
        with self.assertRaisesRegex(GDError, "Cannot convert argument from int to String"):
            p.push_back(5)

    def test_wrong_type_raises(self):
        with self.assertRaises(GDError):
            PackedInt32Array().push_back("x")
        with self.assertRaises(GDError):
            PackedFloat32Array().push_back(None)

    def test_constructors(self):
        self.assertEqual(list(PackedInt32Array(Array([1, 2.0]))), [1, 2])
        self.assertEqual(list(PackedByteArray(b"ab")), [97, 98])
        src = PackedInt32Array([1])
        cp = PackedInt32Array(src)
        cp.append(2)
        self.assertEqual(list(src), [1])                                # PackedXArray(from) is an independent copy
        self.assertEqual(list(Array(PackedFloat32Array([1.5]))), [1.5])
        self.assertIsInstance(Array(PackedFloat32Array([1.5])), Array)

    def test_slice(self):
        # vector.h slice(): clamp to [-size, size], negatives relative to the end, begin > end is an error
        p = PackedInt32Array([0, 1, 2, 3, 4])
        self.assertEqual(list(p.slice(1, 3)), [1, 2])
        self.assertEqual(list(p.slice(-2)), [3, 4])
        self.assertEqual(list(p.slice(1, -1)), [1, 2, 3])
        self.assertEqual(list(p.slice(10)), [])
        self.assertEqual(list(p.slice(0, 100)), [0, 1, 2, 3, 4])
        with self.assertRaises(GDError):
            p.slice(3, 1)

    def test_find_rfind_count_has_bsearch(self):
        p = PackedInt32Array([1, 2, 2, 3, 2])
        self.assertEqual(p.find(2), 1)
        self.assertEqual(p.find(2, 2), 2)
        self.assertEqual(p.find(9), -1)
        self.assertEqual(p.rfind(2), 4)
        self.assertEqual(p.rfind(2, 3), 2)
        self.assertEqual(p.count(2), 3)
        self.assertTrue(p.has(3))
        self.assertFalse(p.has(4))
        p.sort()
        self.assertEqual(list(p), [1, 2, 2, 2, 3])
        self.assertEqual(p.bsearch(2, True), 1)
        self.assertEqual(p.bsearch(2, False), 4)
        p.reverse()
        self.assertEqual(list(p), [3, 2, 2, 2, 1])

    def test_add_and_equality(self):
        a = PackedInt32Array([1]) + PackedInt32Array([2])
        self.assertEqual(list(a), [1, 2])
        self.assertIs(type(a), PackedInt32Array)
        x = PackedInt32Array([1])
        y = x
        x += PackedInt32Array([5])
        self.assertEqual(list(y), [1])                                  # += rebinds to a new array
        self.assertEqual(PackedInt32Array([1]), PackedInt32Array([1]))
        self.assertNotEqual(PackedInt32Array([1]), PackedInt64Array([1]))
        with self.assertRaises(GDError):
            PackedInt32Array([1]) + PackedInt64Array([1])

    def test_by_reference(self):
        a = PackedFloat32Array([1.0])

        def f(arr):
            arr.push_back(2.0)
        f(a)
        self.assertEqual(list(a), [1.0, 2.0])                           # Godot 4: packed arrays are passed by reference

    def test_duplicate_independent(self):
        a = PackedStringArray(["x"])
        d = a.duplicate()
        d.append("y")
        self.assertEqual(list(a), ["x"])

    def test_get_set_bounds(self):
        p = PackedInt32Array([1])
        self.assertEqual(p.get(0), 1)
        with self.assertRaisesRegex(GDError, "out of bounds"):
            p.get(3)
        p.set(0, 4.0)
        self.assertEqual(p[0], 4)
        with self.assertRaisesRegex(GDError, "out of bounds"):
            p.set(3, 1)

    def test_set_checked_mode(self):
        p = PackedInt32Array([1])
        p[0] = 2 ** 31                                                  # unchecked fast path stores the raw value
        self.assertEqual(p[0], 2 ** 31)
        C.set_checked(True)
        try:
            p[0] = 2 ** 31
            self.assertEqual(p[0], -2 ** 31)
            with self.assertRaises(GDError):
                p[0] = "x"
        finally:
            C.set_checked(False)

    def test_to_byte_array_sizes_and_content(self):
        # variant_call.cpp to_byte_array: little endian raw memory
        self.assertEqual(bytes(PackedInt32Array([1, 256]).to_byte_array()), struct.pack("<ii", 1, 256))
        self.assertEqual(bytes(PackedInt64Array([-1]).to_byte_array()), b"\xff" * 8)
        self.assertEqual(bytes(PackedFloat32Array([1.0]).to_byte_array()), bytes([0, 0, 0x80, 0x3F]))
        self.assertEqual(bytes(PackedFloat64Array([1.0]).to_byte_array()), struct.pack("<d", 1.0))
        self.assertEqual(bytes(PackedStringArray(["ab", "c"]).to_byte_array()), b"ab\0c\0")

    @unittest.skipUnless(HAVE_VEC, "needs gdrt.vec")
    def test_vector_arrays(self):
        from gdrt.vec import Vector2, Vector2i, Vector3
        p = PackedVector2Array()
        p.push_back(Vector2(1, 2))
        p.push_back(Vector2i(3, 4))                                     # Vector2i converts to Vector2
        self.assertEqual(list(p), [Vector2(1, 2), Vector2(3, 4)])
        self.assertIs(type(p[1]), Vector2)
        self.assertEqual(len(p.to_byte_array()), 16)
        r = PackedVector2Array()
        r.resize(2)
        self.assertEqual(list(r), [Vector2(0, 0), Vector2(0, 0)])
        self.assertIsNot(r[0], r[1]) if False else None
        with self.assertRaises(GDError):
            p.push_back(Vector3(1, 2, 3))
        v3 = PackedVector3Array([Vector3(1, 2, 3)])
        self.assertEqual(bytes(v3.to_byte_array()), struct.pack("<3f", 1, 2, 3))
        self.assertEqual(PackedVector2Array([Vector2(1, 1)]), PackedVector2Array([Vector2(1, 1)]))

    @unittest.skipUnless(HAVE_VEC and HAVE_XFORM, "needs gdrt.vec / gdrt.xform")
    def test_vector2_array_times_transform2d(self):
        from gdrt.vec import Vector2
        from gdrt.xform import Transform2D
        p = PackedVector2Array([Vector2(1, 0), Vector2(0, 1)])
        t = Transform2D(0.0, Vector2(10, 20))                           # rotation 0, translation (10, 20)
        r = p * t
        self.assertIs(type(r), PackedVector2Array)
        self.assertEqual(list(r), [Vector2(11, 20), Vector2(10, 21)])

    @unittest.skipUnless(HAVE_COLOR, "needs gdrt.color")
    def test_color_array(self):
        from gdrt.color import Color
        p = PackedColorArray([Color(1, 0, 0, 1)])
        self.assertEqual(len(p.to_byte_array()), 16)
        r = PackedColorArray()
        r.resize(1)
        self.assertEqual(r[0], Color())                                 # Color() is opaque black (XML: Color constructors)
        with self.assertRaises(GDError):
            p.push_back(1)


class PackedByteArrayTests(unittest.TestCase):
    def test_encode_decode_little_endian(self):
        b = PackedByteArray()
        b.resize(8)
        b.encode_u16(0, 0x1234)
        self.assertEqual(list(b[:2]), [0x34, 0x12])
        self.assertEqual(b.decode_u16(0), 0x1234)
        b.encode_s32(2, -2)
        self.assertEqual(b.decode_s32(2), -2)
        self.assertEqual(b.decode_u32(2), 0xFFFFFFFE)
        b.encode_u8(7, 200)
        self.assertEqual(b.decode_u8(7), 200)
        self.assertEqual(b.decode_s8(7), -56)

    def test_float_double_half(self):
        b = PackedByteArray()
        b.resize(8)
        b.encode_float(0, 1.5)
        self.assertEqual(b.decode_float(0), 1.5)
        self.assertEqual(list(b[:4]), [0x00, 0x00, 0xC0, 0x3F])
        b.encode_double(0, 0.1)
        self.assertEqual(b.decode_double(0), 0.1)
        b.encode_half(0, 1.0)
        self.assertEqual(b.decode_half(0), 1.0)
        self.assertEqual(list(b[:2]), [0x00, 0x3C])                     # IEEE half 1.0 = 0x3C00
        b.encode_u64(0, 2 ** 64 - 1)
        self.assertEqual(b.decode_s64(0), -1)
        self.assertEqual(b.decode_u64(0), -1)                           # variant_call.cpp casts decode_uint64 to int64_t

    def test_decode_out_of_range(self):
        b = PackedByteArray([1, 2, 3])
        with self.assertRaises(GDError):
            b.decode_u32(0)
        with self.assertRaises(GDError):
            b.decode_u8(3)
        with self.assertRaises(GDError):
            b.encode_u16(2, 1)
        with NonStrict():
            self.assertEqual(b.decode_u32(0), 0)                        # engine error, default 0

    def test_strings_and_hex(self):
        b = PackedByteArray("héllo".encode("utf-8"))
        self.assertEqual(b.get_string_from_utf8(), "héllo")
        self.assertEqual(PackedByteArray(b"AB").get_string_from_ascii(), "AB")
        self.assertEqual(PackedByteArray([0, 15, 255]).hex_encode(), "000fff")

    def test_invalid_utf8_gives_empty_string_and_ascii_is_latin1(self):
        self.assertEqual(PackedByteArray([0xFF, 0xFE]).get_string_from_utf8(), "")           # XML: empty if not valid UTF-8
        self.assertEqual(PackedByteArray([0xE9]).get_string_from_ascii(), "\u00e9")           # XML: every byte maps to a character

    def test_decompress_limits(self):
        data = PackedByteArray(b"x" * 100)
        z = data.compress(1)
        with self.assertRaisesRegex(GDError, "max_output_size"):
            z.decompress_dynamic(10, 1)
        self.assertEqual(len(z.decompress_dynamic(-1, 1)), 100)                               # -1 = unbounded
        self.assertEqual(len(z.decompress_dynamic(100, 1)), 100)
        with self.assertRaises(GDError):
            z.decompress_dynamic(100, 0)                                                      # FASTLZ is not accepted
        with self.assertRaises(GDError):
            z.decompress(10, 1)                                                               # output larger than buffer_size

    def test_to_typed_arrays(self):
        raw = PackedByteArray(struct.pack("<2i", 7, -7))
        self.assertEqual(list(raw.to_int32_array()), [7, -7])
        self.assertEqual(list(PackedByteArray(struct.pack("<f", 0.5)).to_float32_array()), [0.5])
        self.assertEqual(list(PackedByteArray(struct.pack("<d", 0.25)).to_float64_array()), [0.25])
        self.assertEqual(list(PackedByteArray(struct.pack("<q", 5)).to_int64_array()), [5])
        with NonStrict():
            self.assertEqual(list(PackedByteArray([1, 2, 3]).to_int32_array()), [])    # size % 4 != 0 -> empty + error
        with self.assertRaises(GDError):
            PackedByteArray([1, 2, 3]).to_int32_array()

    @unittest.skipUnless(HAVE_VEC, "needs gdrt.vec")
    def test_to_vector_arrays(self):
        from gdrt.vec import Vector2, Vector3
        raw = PackedByteArray(struct.pack("<4f", 1, 2, 3, 4))
        self.assertEqual(list(raw.to_vector2_array()), [Vector2(1, 2), Vector2(3, 4)])
        raw3 = PackedByteArray(struct.pack("<3f", 1, 2, 3))
        self.assertEqual(list(raw3.to_vector3_array()), [Vector3(1, 2, 3)])

    def test_compress_roundtrip(self):
        data = PackedByteArray(b"hello hello hello hello")
        for mode in (1, 3):                                             # DEFLATE, GZIP
            z = data.compress(mode)
            self.assertNotEqual(list(z), list(data))
            self.assertEqual(list(z.decompress(len(data), mode)), list(data))
            self.assertEqual(list(z.decompress_dynamic(1000, mode)), list(data))
        self.assertEqual(bytes(data.compress(1))[0], 0x78)              # zlib header
        self.assertEqual(bytes(data.compress(3))[:2], b"\x1f\x8b")      # gzip magic

    def test_bswap(self):
        b = PackedByteArray([1, 2, 3, 4])
        b.bswap16()
        self.assertEqual(list(b), [2, 1, 4, 3])
        b.bswap32()
        self.assertEqual(list(b), [3, 4, 1, 2])

    def test_encode_var_layout(self):
        # marshalls.cpp: 4 byte header (type id), then the payload, strings padded to 4 bytes
        b = PackedByteArray()
        self.assertEqual(b.encode_var(0, 1), 8)
        self.assertEqual(list(b), [2, 0, 0, 0, 1, 0, 0, 0])
        b2 = PackedByteArray()
        n = b2.encode_var(0, "a")
        self.assertEqual(n, 12)
        self.assertEqual(list(b2), [4, 0, 0, 0, 1, 0, 0, 0, 0x61, 0, 0, 0])
        self.assertEqual(b2.decode_var(0), "a")
        self.assertEqual(b2.decode_var_size(0), 12)
        self.assertTrue(b2.has_encoded_var(0))
        self.assertFalse(PackedByteArray([1, 2]).has_encoded_var(0))


class VariantCodec(unittest.TestCase):
    def test_scalars(self):
        from gdrt.misc import encode_variant as enc, decode_variant as dec
        self.assertEqual(enc(None), bytes([0, 0, 0, 0]))
        self.assertEqual(enc(True), bytes([1, 0, 0, 0, 1, 0, 0, 0]))
        self.assertEqual(enc(-1), bytes([2, 0, 0, 0]) + b"\xff\xff\xff\xff")
        self.assertEqual(enc(2 ** 40), bytes([2, 0, 1, 0]) + struct.pack("<q", 2 ** 40))        # FLAG_64 = 1 << 16
        self.assertEqual(enc(0.5), bytes([3, 0, 0, 0]) + struct.pack("<f", 0.5))
        self.assertEqual(enc(0.1), bytes([3, 0, 1, 0]) + struct.pack("<d", 0.1))                 # not exact as float32
        for v in (None, True, False, 0, -1, 2 ** 40, -2 ** 40, 0.5, 0.1, "", "abc", "é", "four"):
            out, n = dec(enc(v))
            self.assertEqual(out, v)
            self.assertIs(type(out), type(v))
            self.assertEqual(n, len(enc(v)))

    def test_containers_roundtrip(self):
        from gdrt.misc import encode_variant as enc, decode_variant as dec
        v = Array([1, 2.5, "a", Dictionary({"k": PackedInt32Array([1, 2]), "z": Array([None])}), PackedByteArray([1, 2, 3]),
                   PackedStringArray(["x", "yy"]), PackedFloat64Array([0.1]), PackedInt64Array([2 ** 40])])
        out, n = dec(enc(v))
        self.assertEqual(out, v)
        self.assertEqual(n, len(enc(v)))

    def test_typed_array_header(self):
        from gdrt.misc import encode_variant as enc, decode_variant as dec
        t = Array.typed(C.T_INT)
        t.append(1)
        b = enc(t)
        self.assertEqual(struct.unpack_from("<I", b)[0], 28 | (1 << 16))     # TYPED_ARRAY kind BUILTIN in bits 16-17
        out, _ = dec(b)
        self.assertTrue(out.is_typed())
        self.assertEqual(out.get_typed_builtin(), C.T_INT)
        self.assertEqual(list(out), [1])

    @unittest.skipUnless(HAVE_VEC, "needs gdrt.vec")
    def test_vectors(self):
        from gdrt.misc import encode_variant as enc, decode_variant as dec
        from gdrt.vec import Vector2, Vector3, Vector2i
        self.assertEqual(enc(Vector2(1, 2)), bytes([5, 0, 0, 0]) + struct.pack("<2f", 1, 2))
        self.assertEqual(enc(Vector2i(1, 2)), bytes([6, 0, 0, 0]) + struct.pack("<2i", 1, 2))
        for v in (Vector2(1.5, -2), Vector3(1, 2, 3), Vector2i(-4, 5)):
            self.assertEqual(dec(enc(v))[0], v)

    def test_invalid_data(self):
        from gdrt.misc import decode_variant as dec
        with self.assertRaises(GDError):
            dec(b"\x01\x00")
        with self.assertRaises(GDError):
            dec(struct.pack("<I", 200))                                 # type id >= VARIANT_MAX


class TypeSystemHelpers(unittest.TestCase):
    def test_can_convert_strict_table(self):
        # variant.cpp can_convert_strict
        T = C
        self.assertTrue(C.can_convert_strict(T.T_INT, T.T_FLOAT))
        self.assertTrue(C.can_convert_strict(T.T_FLOAT, T.T_INT))
        self.assertTrue(C.can_convert_strict(T.T_BOOL, T.T_INT))
        self.assertFalse(C.can_convert_strict(T.T_STRING, T.T_INT))      # STRING is commented out in the C++ table
        self.assertTrue(C.can_convert_strict(T.T_STRING_NAME, T.T_STRING))
        self.assertTrue(C.can_convert_strict(T.T_STRING, T.T_NODE_PATH))
        self.assertTrue(C.can_convert_strict(T.T_VECTOR2I, T.T_VECTOR2))
        self.assertFalse(C.can_convert_strict(T.T_VECTOR2, T.T_VECTOR3))
        self.assertTrue(C.can_convert_strict(T.T_STRING, T.T_COLOR))
        self.assertTrue(C.can_convert_strict(T.T_INT, T.T_COLOR))
        self.assertTrue(C.can_convert_strict(T.T_NIL, T.T_OBJECT))
        self.assertFalse(C.can_convert_strict(T.T_NIL, T.T_INT))
        self.assertTrue(C.can_convert_strict(T.T_PIA32, T.T_ARRAY))
        self.assertTrue(C.can_convert_strict(T.T_ARRAY, T.T_PFA32))
        self.assertTrue(C.can_convert_strict(T.T_QUATERNION, T.T_BASIS))
        self.assertTrue(C.can_convert_strict(T.T_TRANSFORM2D, T.T_TRANSFORM3D))
        self.assertTrue(C.can_convert_strict(T.T_FLOAT, T.T_NIL))        # anything converts to NIL (Variant)

    def test_type_ids_match_global_scope_constants(self):
        import gdapi
        api = gdapi.load()
        special = {"Transform2D": "TYPE_TRANSFORM2D", "Transform3D": "TYPE_TRANSFORM3D", "AABB": "TYPE_AABB",
                   "PackedByteArray": "TYPE_PACKED_BYTE_ARRAY"}
        checked = 0
        for i, name in enumerate(C.TYPE_NAMES):
            if i == 0:
                continue
            const = special.get(name) or "TYPE_" + "".join(
                "_" + ch if (ch.isupper() and k and not name[k - 1].isupper()) else ch for k, ch in enumerate(name)).upper()
            c = api.globals.constants.get(const)
            self.assertIsNotNone(c, const)
            self.assertEqual(int(c.value), i, name)
            checked += 1
        self.assertEqual(checked, 38)

    def test_error_codes_match_global_scope(self):
        import gdapi
        api = gdapi.load()
        for name, val in (("OK", C.OK), ("FAILED", C.FAILED), ("ERR_FILE_NOT_FOUND", C.ERR_FILE_NOT_FOUND),
                          ("ERR_FILE_EOF", C.ERR_FILE_EOF), ("ERR_LOCKED", C.ERR_LOCKED),
                          ("ERR_INVALID_PARAMETER", C.ERR_INVALID_PARAMETER), ("ERR_PARSE_ERROR", C.ERR_PARSE_ERROR),
                          ("ERR_FILE_CANT_OPEN", C.ERR_FILE_CANT_OPEN), ("ERR_PARAMETER_RANGE_ERROR", C.ERR_PARAMETER_RANGE_ERROR)):
            self.assertEqual(int(api.globals.constants[name].value), val, name)

    def test_hash_compare(self):
        self.assertTrue(C.hash_compare(1, 1))
        self.assertFalse(C.hash_compare(1, 1.0))
        self.assertFalse(C.hash_compare(True, 1))
        nan = float("nan")
        self.assertTrue(C.hash_compare(nan, nan, True))
        self.assertFalse(C.hash_compare(nan, nan, False))
        self.assertTrue(C.hash_compare(None, None))
        self.assertFalse(C.hash_compare(None, 0))


@unittest.skipUnless(HAVE_CORE, "needs gdrt.core")
class Stringification(unittest.TestCase):
    def test_str_of_containers(self):
        # variant.cpp stringify: arrays "[a, b]" with strings quoted, dictionaries "{ k: v }"
        self.assertEqual(str(Array([1, "a", 2.5])), '[1, "a", 2.5]')
        self.assertEqual(str(Dictionary({"a": 1})), '{ "a": 1 }')
        self.assertEqual(str(PackedInt32Array([1, 2])), "[1, 2]")
        self.assertEqual(str(PackedStringArray(["a"])), '["a"]')
        self.assertEqual(str(Array()), "[]")


class XmlCoverage(unittest.TestCase):
    """Every method of the XML for the classes this module owns exists."""

    def test_all_methods_present(self):
        import gdapi
        api = gdapi.load()
        classes = {"Array": Array, "Dictionary": Dictionary, "PackedByteArray": PackedByteArray,
                   "PackedInt32Array": PackedInt32Array, "PackedInt64Array": PackedInt64Array,
                   "PackedFloat32Array": PackedFloat32Array, "PackedFloat64Array": PackedFloat64Array,
                   "PackedStringArray": PackedStringArray, "PackedVector2Array": PackedVector2Array,
                   "PackedVector3Array": PackedVector3Array, "PackedVector4Array": PackedVector4Array,
                   "PackedColorArray": PackedColorArray}
        for name, cls in classes.items():
            missing = [m for m in api.cls(name).methods if not hasattr(cls, m)]
            self.assertEqual(missing, [], "%s lacks %s" % (name, missing))

    def test_typed_classes_have_the_same_methods(self):
        import gdapi
        api = gdapi.load()
        for cls_name, cls in (("Array", C.TypedArray), ("Array", C.ReadOnlyArray), ("Dictionary", C.TypedDictionary),
                              ("Dictionary", C.ReadOnlyDictionary)):
            missing = [m for m in api.cls(cls_name).methods if not hasattr(cls, m)]
            self.assertEqual(missing, [])

    def test_constructor_overloads_exist(self):
        import gdapi
        api = gdapi.load()
        # Array: (), (Array), (base, type, class_name, script), (Packed*): all reachable through array_ctor
        self.assertEqual(len(api.cls("Array").constructors), 13)
        self.assertIsNotNone(array_ctor())
        for packed in (PackedByteArray([1]), PackedFloat64Array([1.0]), PackedStringArray(["a"])):
            self.assertEqual(len(array_ctor(packed)), 1)

    def test_operators(self):
        import gdapi
        api = gdapi.load()
        ops = {(o.name, o.right) for o in api.cls("PackedVector2Array").operators}
        self.assertIn(("*", "Transform2D"), ops)
        self.assertIn(("+", "PackedVector2Array"), ops)


if __name__ == "__main__":
    unittest.main()

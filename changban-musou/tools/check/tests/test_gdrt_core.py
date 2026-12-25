"""Tests for gdrt.core. Sources of the expected values: `doc:` class reference, `src:` C++ source (data/src_ref),
`hand:` derivation from the quoted source lines."""
import math
import os
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import core, config  # noqa: E402
from gdrt.core import GDError  # noqa: E402


class TestTypeIds(unittest.TestCase):
    def test_type_ids_match_class_reference(self):  # doc: @GlobalScope enum Variant.Type
        root = ET.parse(os.path.join(HERE, "..", "data", "xml_src", "doc__classes__@GlobalScope.xml")).getroot()
        seen = 0
        for c in root.iter("constant"):
            if c.get("enum") == "Variant.Type":
                self.assertEqual(getattr(core, c.get("name")), int(c.get("value")), c.get("name"))
                seen += 1
        self.assertEqual(seen, 40)   # 39 types + TYPE_MAX
        self.assertEqual(core.TYPE_MAX, 39)

    def test_type_names(self):  # doc: type_string examples
        self.assertEqual(core.type_string(core.TYPE_INT), "int")
        self.assertEqual(core.type_string(core.TYPE_STRING), "String")
        self.assertEqual(core.type_string(core.TYPE_PACKED_VECTOR4_ARRAY), "PackedVector4Array")
        self.assertEqual(core.type_string(99), "")

    def test_typeof(self):
        for v, t in ((None, core.TYPE_NIL), (True, core.TYPE_BOOL), (3, core.TYPE_INT), (3.0, core.TYPE_FLOAT),
                     ("x", core.TYPE_STRING), ([], core.TYPE_ARRAY), ({}, core.TYPE_DICTIONARY), (object(), core.TYPE_OBJECT)):
            self.assertEqual(core.typeof(v), t, repr(v))
        from gdrt.string import StringName, NodePath
        self.assertEqual(core.typeof(StringName("a")), core.TYPE_STRING_NAME)
        self.assertEqual(core.typeof(NodePath("a")), core.TYPE_NODE_PATH)

        class Vector2i:  # typeof is decided by the class name
            pass
        self.assertEqual(core.typeof(Vector2i()), core.TYPE_VECTOR2I)

        class PackedFloat32Array(list):
            pass
        self.assertEqual(core.typeof(PackedFloat32Array()), core.TYPE_PACKED_FLOAT32_ARRAY)


class TestNumberText(unittest.TestCase):
    def test_float_str(self):  # src String::num_real(double, true)
        f = core.fstr
        self.assertEqual(f(1.0), "1.0")
        self.assertEqual(f(0.1), "0.1")
        self.assertEqual(f(100.0), "100.0")
        self.assertEqual(f(-5.5), "-5.5")
        self.assertEqual(f(-0.0), "0.0")                              # hand: (double)(int64)-0.0 == -0.0, prints "0" + ".0"
        self.assertEqual(f(0.1 + 0.2), "0.3")                         # hand: "%.14f" of 0.30000000000000004 strips to 0.3
        self.assertEqual(f(1.0 / 3.0), "0.33333333333333")            # hand: 14 decimals
        self.assertEqual(f(100.0 / 3.0), "33.3333333333333")          # hand: 14 - floor(log10(33.3)) = 13 decimals
        self.assertEqual(f(1e20), "100000000000000000000.0")          # hand: decimals < 0 -> "%lf", zeros stripped
        self.assertEqual(f(1e15), "1000000000000000.0")               # hand: int64 path
        self.assertEqual(f(2.5e-7), "0.00000025")
        self.assertEqual(f(float("nan")), "nan")
        self.assertEqual(f(float("inf")), "inf")
        self.assertEqual(f(float("-inf")), "-inf")
        self.assertEqual(f(3.14159265358979), "3.14159265358979")     # 14 decimals: exactly what the double prints

    def test_float32_str(self):  # src String::num_real(float, false): vector components
        self.assertEqual(core.num_real32(1.0 / 3.0, False), "0.333333")
        self.assertEqual(core.num_real32(0.1, False), "0.1")
        self.assertEqual(core.num_real32(2.0, False), "2")
        self.assertEqual(core.num_real32(2.0, True), "2.0")
        self.assertEqual(core.num_real32(-1.5, False), "-1.5")
        self.assertEqual(core.num_real32(123.456, False), "123.456")  # hand: 6 - floor(log10 123) = 4 decimals -> 123.4560 -> 123.456

    def test_num_scientific(self):  # src grisu2 format_buffer with min_exp -4, max_exp 15
        n = core.num_scientific
        self.assertEqual(n(0.1), "0.1")
        self.assertEqual(n(1.0), "1")
        self.assertEqual(n(100000.0), "100000")
        self.assertEqual(n(1e20), "1e+20")
        self.assertEqual(n(1.5e-7), "1.5e-07")
        self.assertEqual(n(0.0001), "0.0001")
        self.assertEqual(n(0.00001), "1e-05")
        self.assertEqual(n(123456789012345.0), "123456789012345")
        self.assertEqual(n(1234567890123456.0), "1.234567890123456e+15")
        self.assertEqual(n(-2.5), "-2.5")
        self.assertEqual(n(0.0), "0")
        self.assertEqual(n(0.1, single=True), "0.1")
        self.assertEqual(n(1.0 / 3.0, single=True), "0.33333334")      # hand: shortest float32 round-trip digits
        self.assertEqual(n(1.0 / 3.0), "0.3333333333333333")
        self.assertEqual(n(float("inf")), "inf")

    def test_to_str_containers(self):  # src Variant::stringify
        self.assertEqual(core.to_str([1, 2.5, "a", None, True]), '[1, 2.5, "a", <null>, true]')
        self.assertEqual(core.to_str({"a": 1, 2: [3]}), '{ "a": 1, 2: [3] }')
        self.assertEqual(core.to_str({}), "{ }")
        self.assertEqual(core.to_str([]), "[]")
        self.assertEqual(core.to_str([[1], {"k": "v"}]), '[[1], { "k": "v" }]')
        self.assertEqual(core.to_str(None), "<null>")
        self.assertEqual(core.to_str(True), "true")
        self.assertEqual(core.to_str("a\"b"), 'a"b')
        self.assertEqual(core.to_str(["a\"b\n"]), '["a\\"b\\n"]')   # quoted + c_escape inside containers
        # doc: str example: len(str([10, 20, 30])) == 12
        self.assertEqual(len(core.to_str([10, 20, 30])), 12)

    def test_var_to_str(self):  # src VariantWriter::write + doc var_to_str example
        v = core.var_to_str
        self.assertEqual(v(None), "null")
        self.assertEqual(v(True), "true")
        self.assertEqual(v(7), "7")
        self.assertEqual(v(1.0), "1.0")
        self.assertEqual(v(0.5), "0.5")
        self.assertEqual(v(0.0), "0.0")
        self.assertEqual(v(-0.0), "0.0")
        self.assertEqual(v(1e20), "1e+20")
        self.assertEqual(v('he said "hi"\n'), '"he said \\"hi\\"\n"')     # c_escape_multiline keeps the newline
        self.assertEqual(v([1, "a", 2.5]), '[1, "a", 2.5]')
        self.assertEqual(v({"a": 1, "b": 2}), '{\n"a": 1,\n"b": 2\n}')     # doc: var_to_str
        self.assertEqual(v({}), "{}")
        self.assertEqual(v({"b": 1, "a": 2}), '{\n"a": 2,\n"b": 1\n}')    # src: keys are sorted

    def test_str_to_var_scalars(self):  # src VariantParser
        s = core.str_to_var
        self.assertEqual(s("12"), 12)
        self.assertEqual(s("-12"), -12)
        self.assertEqual(s("1.5"), 1.5)
        self.assertEqual(s("1e3"), 1000.0)
        self.assertEqual(s("true"), True)
        self.assertIsNone(s("null"))
        self.assertEqual(s('"a\\nb"'), "a\nb")
        self.assertIsNone(s("not valid ]"))


class TestOperators(unittest.TestCase):
    def test_int_division_and_modulo(self):  # src: C++ truncation, modulo_no_overflow
        for a, b, q, r in ((7, 2, 3, 1), (-7, 2, -3, -1), (7, -2, -3, 1), (-7, -2, 3, -1), (6, 3, 2, 0), (-6, 3, -2, 0)):
            self.assertEqual(core.idiv(a, b), q, (a, b))
            self.assertEqual(core.imod(a, b), r, (a, b))
            self.assertEqual(core.div(a, b), q)
            self.assertEqual(core.mod(a, b), r)
        self.assertEqual(core.idiv(core.INT_MIN, -1), core.INT_MIN)   # src division_no_overflow
        self.assertEqual(core.imod(core.INT_MIN, -1), 0)              # src modulo_no_overflow
        with self.assertRaises(GDError) as c:
            core.idiv(1, 0)
        self.assertEqual(str(c.exception), "Division by zero error in operator '/'.")
        with self.assertRaises(GDError) as c:
            core.imod(1, 0)
        self.assertEqual(str(c.exception), "Modulo by zero error in operator '%'.")

    def test_float_division(self):  # C semantics
        self.assertEqual(core.fdiv(1.0, 0.0), math.inf)
        self.assertEqual(core.fdiv(-1.0, 0.0), -math.inf)
        self.assertEqual(core.fdiv(1.0, -0.0), -math.inf)
        self.assertTrue(math.isnan(core.fdiv(0.0, 0.0)))
        self.assertEqual(core.div(1, 2.0), 0.5)
        self.assertEqual(core.div(1.0, 4), 0.25)
        self.assertEqual(core.div(1, 0.0), math.inf)
        with self.assertRaises(GDError):
            core.mod(1.5, 2.0)             # src: no float % operator registered

    def test_overflow_wraps(self):  # src: int64_t arithmetic
        self.assertEqual(core.add(core.INT_MAX, 1), core.INT_MIN)
        self.assertEqual(core.sub(core.INT_MIN, 1), core.INT_MAX)
        self.assertEqual(core.mul(core.INT_MAX, 2), -2)
        self.assertEqual(core.neg(core.INT_MIN), core.INT_MIN)
        self.assertEqual(core.add(1, 2.5), 3.5)
        self.assertEqual(core.mul(2, 2.5), 5.0)
        self.assertEqual(core.sub(1, 0.5), 0.5)

    def test_string_ops(self):
        self.assertEqual(core.add("a", "b"), "ab")
        from gdrt.string import StringName
        self.assertEqual(core.add(StringName("a"), "b"), "ab")
        self.assertIs(type(core.add(StringName("a"), "b")), str)
        with self.assertRaises(GDError) as c:
            core.add("a", 1)
        self.assertEqual(str(c.exception), "Invalid operands 'String' and 'int' in operator '+'.")
        with self.assertRaises(GDError) as c:
            core.add(True, 1)
        self.assertEqual(str(c.exception), "Invalid operands 'bool' and 'int' in operator '+'.")
        with self.assertRaises(GDError):
            core.add(None, 1)
        self.assertEqual(core.mod("%d-%s", [5, "x"]), "5-x")   # String % Array
        self.assertEqual(core.mod("%d", 5), "5")

    def test_comparisons(self):
        self.assertTrue(core.eq(1, 1.0))
        self.assertTrue(core.eq(1.0, 1))
        self.assertTrue(core.eq("a", "a"))
        self.assertTrue(core.eq(None, None))
        self.assertFalse(core.eq(None, 1))
        self.assertFalse(core.eq(1, None))
        self.assertFalse(core.eq(float("nan"), float("nan")))
        self.assertTrue(core.ne(1, 2))
        with self.assertRaises(GDError) as c:
            core.eq(1, "1")                 # src: no (int, String) == evaluator is registered
        self.assertEqual(str(c.exception), "Invalid operands 'int' and 'String' in operator '=='.")
        with self.assertRaises(GDError):
            core.eq(True, 1)                # src: (bool, int) is not registered either
        from gdrt.string import StringName
        self.assertTrue(core.eq("a", StringName("a")))   # src: register_string_op covers String/StringName pairs
        self.assertFalse(core.eq_strict(1, 1.0))         # Variant::operator== is strict about the type
        self.assertTrue(core.eq_strict(1, 1))
        self.assertFalse(core.eq_strict("a", StringName("a")))
        self.assertTrue(core.lt(1, 2.5))
        self.assertTrue(core.lt("a", "b"))
        self.assertFalse(core.lt(2, 2))
        self.assertTrue(core.le(2, 2))
        self.assertTrue(core.gt(3, 2.5))
        self.assertTrue(core.ge(2.5, 2.5))
        with self.assertRaises(GDError):
            core.lt(1, "a")
        with self.assertRaises(GDError):
            core.lt([1], 2)
        self.assertTrue(core.lt([1, 2], [1, 3]))         # src Array::operator<
        self.assertTrue(core.lt([1], [1, 0]))
        self.assertFalse(core.lt([2], [1, 9]))

    def test_pow_shift_bits(self):
        self.assertEqual(core.pow_(2, 10), 1024)
        self.assertIs(type(core.pow_(2, 10)), int)
        self.assertEqual(core.pow_(2, -1), 0)              # src: R(Math::pow(...)) with R = int64_t truncates 0.5
        self.assertEqual(core.pow_(2.0, 0.5), math.sqrt(2.0))
        self.assertEqual(core.pow_(2, 0.5), math.sqrt(2.0))
        self.assertEqual(core.pow_(0.0, -1.0), math.inf)
        self.assertTrue(math.isnan(core.pow_(-8.0, 1.0 / 3.0)))
        self.assertEqual(core.pow_(10.0, 400.0), math.inf)
        self.assertEqual(core.shl(1, 3), 8)
        self.assertEqual(core.shr(16, 2), 4)
        self.assertEqual(core.shl(1, 63), core.INT_MIN)    # wraps in int64_t
        with self.assertRaises(GDError) as c:
            core.shl(-1, 1)
        self.assertIn("Invalid operands for bit shifting", str(c.exception))
        self.assertEqual(core.bit_and(6, 3), 2)
        self.assertEqual(core.bit_or(6, 3), 7)
        self.assertEqual(core.bit_xor(6, 3), 5)
        self.assertEqual(core.bit_not(0), -1)
        with self.assertRaises(GDError):
            core.bit_and(1.0, 1)

    def test_in(self):
        self.assertTrue(core.in_(2, [1, 2, 3]))
        self.assertFalse(core.in_(2.0, [1, 2, 3]))        # src Variant::operator== is strict about the type
        self.assertTrue(core.in_("k", {"k": 1}))
        self.assertFalse(core.in_("z", {"k": 1}))
        self.assertTrue(core.in_("ell", "hello"))
        with self.assertRaises(GDError):
            core.in_(1, "hello")
        with self.assertRaises(GDError):
            core.in_(1, 5)

    def test_truthiness(self):  # src Variant::booleanize
        self.assertFalse(core.is_true(None))
        self.assertFalse(core.is_true(0))
        self.assertFalse(core.is_true(0.0))
        self.assertFalse(core.is_true(""))
        self.assertFalse(core.is_true([]))
        self.assertFalse(core.is_true({}))
        self.assertTrue(core.is_true("a"))
        self.assertTrue(core.is_true([0]))
        self.assertTrue(core.is_true(object()))


class TestConversions(unittest.TestCase):
    def test_to_int(self):  # doc: type_convert + src Variant::operator int64_t
        self.assertEqual(core.to_int(3.9), 3)
        self.assertEqual(core.to_int(-3.9), -3)
        self.assertEqual(core.to_int("12"), 12)
        self.assertEqual(core.to_int("  7x"), 7)
        self.assertEqual(core.to_int(True), 1)
        self.assertEqual(core.to_int(float("nan")), 0)
        self.assertEqual(core.to_int(1e30), core.INT_MAX)
        self.assertEqual(core.to_int(-1e30), core.INT_MIN)
        with self.assertRaises(GDError):
            core.to_int([1])

    def test_to_float(self):
        self.assertEqual(core.to_float(3), 3.0)
        self.assertEqual(core.to_float("1e3"), 1000.0)
        self.assertEqual(core.to_float("abc"), 0.0)
        self.assertEqual(core.to_float(False), 0.0)

    def test_to_bool(self):
        self.assertTrue(core.to_bool(1))
        self.assertFalse(core.to_bool(0.0))
        with self.assertRaises(GDError):
            core.to_bool("x")


class TestHash(unittest.TestCase):
    def test_strings(self):  # hand: djb2, start 5381, h = h*33 + c
        self.assertEqual(core.gd_hash(""), 5381)
        self.assertEqual(core.gd_hash("a"), 177670)
        self.assertEqual(core.gd_hash("ab"), 177670 * 33 + 98)
        self.assertEqual(core.gd_hash("a" * 10) & 0xFFFFFFFF, core.gd_hash("a" * 10))

    def test_stable_and_distinct(self):
        self.assertEqual(core.gd_hash(1), core.gd_hash(1))
        self.assertNotEqual(core.gd_hash(1), core.gd_hash(2))
        self.assertEqual(core.gd_hash(0.0), core.gd_hash(-0.0))      # src: +-0.0 hash the same
        self.assertEqual(core.gd_hash(None), 0)
        self.assertEqual(core.gd_hash(True), 1)
        self.assertEqual(core.gd_hash([1, 2]), core.gd_hash([1, 2]))
        self.assertNotEqual(core.gd_hash([1, 2]), core.gd_hash([2, 1]))


class TestEngineError(unittest.TestCase):
    def test_strict(self):
        old = config.strict
        try:
            config.strict = True
            with self.assertRaises(GDError):
                core.engine_error("boom")
            config.strict = False
            import io
            buf = io.StringIO()
            config.err = buf
            self.assertEqual(core.engine_error("quiet", 5), 5)
            self.assertIn("ERROR: quiet", buf.getvalue())
        finally:
            config.strict = old
            config.err = None


def _have(mod):
    try:
        __import__("gdrt." + mod)
        return True
    except ImportError:
        return False


@unittest.skipUnless(_have("vec") and _have("xform") and _have("color") and _have("containers"),
                     "gdrt value type modules are not all available")
class TestWithValueTypes(unittest.TestCase):
    def test_var_to_str_roundtrip(self):  # src VariantWriter::write formats (components via rtos_fix: shortest text, no ".0")
        from gdrt.vec import Vector2, Vector2i, Vector3, Vector4, Rect2, AABB, Plane
        from gdrt.xform import Basis, Transform2D, Transform3D, Quaternion, Projection
        from gdrt.color import Color
        from gdrt.containers import Array, Dictionary, PackedInt32Array, PackedByteArray, PackedVector2Array, PackedStringArray
        from gdrt.string import StringName, NodePath
        cases = [
            (Vector2(1, 2.5), "Vector2(1, 2.5)"),
            (Vector2i(3, -4), "Vector2i(3, -4)"),
            (Vector3(0.1, 2, 3), "Vector3(0.1, 2, 3)"),
            (Rect2(1, 2, 3, 4), "Rect2(1, 2, 3, 4)"),
            (Color(1, 0.5, 0, 1), "Color(1, 0.5, 0, 1)"),
            (Quaternion(0, 0, 0, 1), "Quaternion(0, 0, 0, 1)"),
            (Basis.IDENTITY, "Basis(1, 0, 0, 0, 1, 0, 0, 0, 1)"),
            (Transform3D(Basis.IDENTITY, Vector3(1, 2, 3)), "Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 2, 3)"),
            (Transform2D.IDENTITY, "Transform2D(1, 0, 0, 1, 0, 0)"),
            (StringName("abc"), '&"abc"'),
            (NodePath("a/b:c"), 'NodePath("a/b:c")'),
            (Array([1, "a", Vector2(1, 2)]), '[1, "a", Vector2(1, 2)]'),
            (PackedInt32Array([1, 2, 3]), "PackedInt32Array(1, 2, 3)"),
            (PackedStringArray(["a", "b"]), 'PackedStringArray("a", "b")'),
            (PackedByteArray([1, 2, 3]), 'PackedByteArray("AQID")'),               # base64 in the non-compat format
            (PackedVector2Array([Vector2(1, 2), Vector2(3, 4)]), "PackedVector2Array(1, 2, 3, 4)"),
        ]
        for val, text in cases:
            self.assertEqual(core.var_to_str(val), text)
            self.assertEqual(core.str_to_var(text), val, text)
        for val in (AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)), Plane(Vector3(0, 1, 0), 2.0), Projection.IDENTITY,
                    Vector4(1, 2, 3, 4)):
            self.assertEqual(core.str_to_var(core.var_to_str(val)), val)
        d = Dictionary()
        d["a"] = Array([1, 2])
        d["b"] = 1.5
        self.assertEqual(core.var_to_str(d), '{\n"a": [1, 2],\n"b": 1.5\n}')
        self.assertEqual(core.str_to_var(core.var_to_str(d))["a"], Array([1, 2]))

    def test_typed_containers_text(self):  # src VariantWriter: "Array[T](...)" and "Dictionary[K, V](...)"
        from gdrt.containers import Array, Dictionary
        a = Array.typed(core.TYPE_INT, "", None, [1, 2, 3])
        self.assertEqual(core.var_to_str(a), "Array[int]([1, 2, 3])")
        b = core.str_to_var("Array[int]([1, 2, 3])")
        self.assertTrue(b.is_typed())
        self.assertEqual(b.get_typed_builtin(), core.TYPE_INT)
        self.assertEqual(list(b), [1, 2, 3])
        d = Dictionary.typed(core.TYPE_STRING, core.TYPE_INT, "", None, "", None, {"a": 1})
        self.assertEqual(core.var_to_str(d), 'Dictionary[String, int]({\n"a": 1\n})')
        e = core.str_to_var(core.var_to_str(d))
        self.assertTrue(e.is_typed())
        self.assertEqual(e["a"], 1)
        self.assertEqual(core.str_to_var("Array[Node]([])").get_typed_class_name(), "Node")

    def test_dynamic_ops_on_value_types(self):
        from gdrt.vec import Vector2, Vector3
        from gdrt.containers import Array
        self.assertEqual(core.add(Vector2(1, 2), Vector2(3, 4)), Vector2(4, 6))
        self.assertEqual(core.mul(2, Vector2(1, 2)), Vector2(2, 4))
        self.assertEqual(core.mul(Vector2(1, 2), 2.0), Vector2(2, 4))
        self.assertEqual(core.neg(Vector2(1, 2)), Vector2(-1, -2))
        self.assertTrue(core.eq(Vector2(1, 2), Vector2(1, 2)))
        self.assertFalse(core.eq(Vector2(1, 2), None))
        self.assertEqual(core.add(Array([1]), Array([2])), Array([1, 2]))
        self.assertEqual(core.typeof(Array([1])), core.TYPE_ARRAY)
        with self.assertRaises(GDError) as c:
            core.add(Vector2(1, 2), 1)
        self.assertEqual(str(c.exception), "Invalid operands 'Vector2' and 'int' in operator '+'.")
        with self.assertRaises(GDError):
            core.eq(Vector2(1, 2), Vector3(1, 2, 3))
        self.assertFalse(core.is_true(Vector2(0, 0)))
        self.assertTrue(core.is_true(Vector2(1, 0)))

    def test_str_of_value_types(self):  # src Variant::stringify via the types' own text
        from gdrt.vec import Vector2
        from gdrt.containers import Array
        self.assertEqual(core.to_str(Vector2(1, 2)), "(1.0, 2.0)")      # src vector2.cpp: num_real(x, true)
        self.assertEqual(core.to_str(Array([Vector2(1, 0.5)])), "[(1.0, 0.5)]")


if __name__ == "__main__":
    unittest.main()

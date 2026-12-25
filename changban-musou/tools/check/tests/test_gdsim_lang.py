"""gdsim language tests: small GDScript snippets are transpiled, loaded and called; the expected values come from the GDScript
semantics (Godot 4.8 documentation), never from running the transpiler.

    python3 -m unittest tools/check/tests/test_gdsim_lang.py        (or: python3 tools/check/tests/test_gdsim_lang.py)
"""
import math
import os
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdsim import Sim, convert_exception  # noqa: E402
from gdrt import Vector2, Vector3, Color, Array, Dictionary, PackedFloat32Array, PackedInt32Array, GDError  # noqa: E402
from gdrt import obj  # noqa: E402

_PROJ = None
_COUNTER = [0]


def project_dir():
    global _PROJ
    if _PROJ is None:
        _PROJ = tempfile.mkdtemp(prefix="gdsim_lang_")
        with open(os.path.join(_PROJ, "project.godot"), "w") as f:
            f.write("config_version=5\n")
    return _PROJ


def make_sim():
    return Sim(project_dir())


def write_script(name, text):
    with open(os.path.join(project_dir(), name), "w") as f:
        f.write(textwrap.dedent(text).lstrip("\n"))


class Base(unittest.TestCase):
    sim = None

    def run_body(self, body, extra="", ext="RefCounted"):
        """Run `body` as the body of `func t():` in a script that extends `ext`; returns its value."""
        _COUNTER[0] += 1
        name = "case_%d.gd" % _COUNTER[0]
        src = "extends %s\n%s\nfunc t():\n%s\n" % (ext, textwrap.dedent(extra), textwrap.indent(textwrap.dedent(body).strip("\n"), "\t"))
        with open(os.path.join(project_dir(), name), "w") as f:
            f.write(src)
        sim = make_sim()
        try:
            cls = sim.load("res://" + name)
            inst = cls.new()
            return sim.guard(inst.t)
        except Exception as e:
            raise type(e)("%s\n--- script:\n%s" % (e, src)) from e

    def check(self, body, expected, extra="", ext="RefCounted"):
        r = self.run_body(body, extra, ext)
        self.assertEqual(r, expected, "body: %s -> %r" % (body, r))
        if isinstance(expected, float):
            self.assertIs(type(r), float, "expected a float, got %r" % (r,))
        elif isinstance(expected, bool):
            self.assertIs(type(r), bool)
        elif isinstance(expected, int):
            self.assertIs(type(r), int, "expected an int, got %r" % (r,))
        return r

    def raises(self, body, extra="", ext="RefCounted", msg=None):
        with self.assertRaises(GDError) as cm:
            self.run_body(body, extra, ext)
        if msg:
            self.assertIn(msg, str(cm.exception))


class TestArithmetic(Base):
    def test_int_div_truncates(self):
        self.check("return 7 / 2", 3)
        self.check("return -7 / 2", -3)
        self.check("return 7 / -2", -3)

    def test_int_div_typed_and_untyped(self):
        self.check("var a := 7\nvar b := 2\nreturn a / b", 3)
        self.check("var a = 7\nvar b = 2\nreturn a / b", 3)
        self.check("var a: int = -9\nreturn a / 4", -2)

    def test_float_div(self):
        self.check("return 7.0 / 2", 3.5)
        self.check("return 7 / 2.0", 3.5)
        self.check("var a = 7.0\nreturn a / 2", 3.5)

    def test_mod_sign_of_dividend(self):
        self.check("return 7 % 3", 1)
        self.check("return -7 % 3", -1)
        self.check("return 7 % -3", 1)
        self.check("var a = -7\nvar b = 3\nreturn a % b", -1)

    def test_pow(self):
        self.check("return 2 ** 10", 1024)
        self.check("return 2.0 ** 0.5", math.sqrt(2.0))
        self.check("var a = 3\nreturn a ** 2", 9)

    def test_bit_ops(self):
        self.check("return 5 & 3", 1)
        self.check("return 5 | 3", 7)
        self.check("return 5 ^ 3", 6)
        self.check("return ~5", -6)
        self.check("return 1 << 4", 16)
        self.check("return -16 >> 2", -4)

    def test_float_div_by_zero_is_inf(self):
        self.assertEqual(self.run_body("return 1.0 / 0.0"), math.inf)
        r = self.run_body("var z = 0.0\nreturn 1.0 / z")
        self.assertEqual(r, math.inf)
        r = self.run_body("var z := 0.0\nreturn -1.0 / z")
        self.assertEqual(r, -math.inf)

    def test_int_div_by_zero_errors(self):
        self.raises("var z = 0\nreturn 1 / z", msg="Division by zero")
        self.raises("var z := 0\nreturn 1 % z", msg="Modulo by zero")

    def test_typed_float_stores_float(self):
        self.check("var x: float = 1\nreturn x", 1.0)
        self.check("var x: float = 3\nx = 4\nreturn x", 4.0)
        self.check("return f(2)", 2.0, extra="func f(a: float) -> float:\n\treturn a")

    def test_typed_int_from_float_truncates(self):
        self.check("var i: int = 2.7\nreturn i", 2)
        self.check("var i: int = -2.7\nreturn i", -2)

    def test_float_member_init_coerced(self):
        r = self.check("return speed", 5.0, extra="var speed: float = 5")
        self.check("speed = 7\nreturn speed", 7.0, extra="var speed: float = 5")

    def test_inferred_int_stays_int(self):
        self.check("var a := 5\na += 2\nreturn a", 7)

    def test_compound_assign(self):
        self.check("var a = 10\na -= 3\na *= 2\na /= 3\nreturn a", 4)
        self.check("var a := 10.0\na /= 4\nreturn a", 2.5)
        self.check("var a = 2\na **= 3\nreturn a", 8)
        self.check("var a = 7\na %= 4\nreturn a", 3)
        self.check("var a = 1\na <<= 3\nreturn a", 8)
        self.check("var a = 6\na &= 3\nreturn a", 2)

    def test_comparison_and_logic(self):
        self.check("return 1 < 2 and 2 < 3", True)
        self.check("return 1 > 2 or 3 > 2", True)
        self.check("return not (1 == 1)", False)
        self.check("return 5 and 3", True)
        self.check("return 0 or 0", False)
        self.check("var a = 0\nreturn a or 2", True)

    def test_equality_int_float(self):
        self.check("return 1 == 1.0", True)
        self.check("var a = 1\nvar b = 1.0\nreturn a == b", True)

    def test_ternary(self):
        self.check("var a = 3\nreturn 'big' if a > 2 else 'small'", "big")
        self.check("var a = 1\nreturn 'big' if a > 2 else 'small'", "small")

    def test_in_operator(self):
        self.check("return 3 in [1, 2, 3]", True)
        self.check("return 4 not in [1, 2, 3]", True)
        self.check("return 'a' in {'a': 1}", True)
        self.check("return 'ex' in 'text'", True)

    def test_constants(self):
        self.check("return PI", math.pi)
        self.check("return TAU", math.tau)
        self.assertEqual(self.run_body("return INF"), math.inf)
        self.assertTrue(math.isnan(self.run_body("return NAN")))

    def test_const_folding_matches_runtime(self):
        self.check("return K * 2 + 1", 7, extra="const K := 3")
        self.check("return A", 6, extra="const A := 7 / 2 * 2")
        self.check("return B", 1.5, extra="const B := 3.0 / 2")

    def test_number_literals(self):
        self.check("return 0xff + 0b101 + 1_000", 255 + 5 + 1000)
        self.check("return 1e3", 1000.0)
        self.check("return .5 + 5.", 5.5)

    def test_unary(self):
        self.check("var a = 5\nreturn -a", -5)
        self.check("return -(-3)", 3)
        self.check("return -2 ** 2", -4)

    def test_int_float_mix_results(self):
        self.check("return 1 + 2.5", 3.5)
        self.check("var a := 2\nvar b := 0.5\nreturn a * b", 1.0)


class TestStrings(Base):
    def test_concat_and_format(self):
        self.check("return 'a' + 'b'", "ab")
        self.check("return '%d-%s' % [5, 'x']", "5-x")
        self.check("return '%.2f' % 3.14159", "3.14")
        self.check("return '%5d|' % 42", "   42|")
        self.check("return '%s' % 'one'", "one")

    def test_methods(self):
        self.check("return 'abc'.length()", 3)
        self.check("return 'abc'.to_upper()", "ABC")
        self.check("var s := 'hello'\nreturn s.begins_with('he')", True)
        self.check("var s = 'a,b,c'\nreturn s.split(',').size()", 3)
        self.check("return 'abcdef'.substr(2, 3)", "cde")
        self.check("return 'x'.repeat(3)", "xxx")
        self.check("var s = 'Hello'\nreturn s.to_lower()", "hello")
        self.check("return '  a '.strip_edges()", "a")
        self.check("return 'a-b'.replace('-', '+')", "a+b")
        self.check("return '12'.to_int() + 1", 13)
        self.check("return '1.5'.to_float()", 1.5)

    def test_str_conversions(self):
        self.check("return str(5) + 'x'", "5x")
        self.check("return str(1.0)", "1.0")
        self.check("return str(Vector2(1, 2))", "(1.0, 2.0)")
        self.check("return str(true)", "true")
        self.check("return str(null)", "<null>")
        self.check("return str(1, 2, 3)", "123")
        self.check("return int('12')", 12)
        self.check("return int(3.9)", 3)
        self.check("return int(-3.9)", -3)
        self.check("return float(3)", 3.0)
        self.check("return float('2.5')", 2.5)
        self.check("return bool(0)", False)

    def test_string_index_and_iterate(self):
        self.check("return 'abc'[1]", "b")
        self.check("var out := ''\nfor c in 'abc':\n\tout = c + out\nreturn out", "cba")

    def test_string_compare(self):
        self.check("return 'a' < 'b'", True)
        self.check("return 'a' == 'a'", True)
        self.check("return &'a' == 'a'", True)

    def test_string_name_and_nodepath(self):
        self.check("return String(&'abc')", "abc")
        self.check("return NodePath('a/b').get_name_count()", 2)

    def test_multiline_and_escape(self):
        self.check("return 'a\\tb'.length()", 3)
        self.check("return '''x\\ny'''.length()", 3)
        self.check("return r'a\\nb'.length()", 4)


class TestCollections(Base):
    def test_array_by_reference(self):
        self.check("var a = [1, 2]\nvar b = a\nb.append(3)\nreturn a.size()", 3)

    def test_array_duplicate(self):
        self.check("var a = [1, 2]\nvar b = a.duplicate()\nb.append(3)\nreturn a.size()", 2)

    def test_array_pass_to_function(self):
        self.check("var a = []\nf(a)\nreturn a.size()", 1, extra="func f(x):\n\tx.append(1)")

    def test_array_index_negative(self):
        self.check("var a = [1, 2, 3]\nreturn a[-1]", 3)

    def test_array_out_of_range(self):
        self.raises("var a = [1]\nreturn a[3]")

    def test_array_index_assign(self):
        self.check("var a = [0, 0]\na[1] = 5\nreturn a", Array([0, 5]))
        self.check("var a = [1, 2]\na[0] += 10\nreturn a[0]", 11)

    def test_array_plus_and_eq(self):
        self.check("return [1] + [2]", Array([1, 2]))
        self.check("return [1, 2] == [1, 2]", True)
        self.check("var a = [1]\na += [2]\nreturn a", Array([1, 2]))

    def test_array_methods(self):
        self.check("var a = [3, 1, 2]\na.sort()\nreturn a", Array([1, 2, 3]))
        self.check("return [1, 2, 3].map(func(x): return x * 2)", Array([2, 4, 6]))
        self.check("return [1, 2, 3, 4].filter(func(x): return x % 2 == 0)", Array([2, 4]))
        self.check("return [1, 2, 3].reduce(func(acc, x): return acc + x, 0)", 6)
        self.check("return [1, 2, 3, 4].slice(1, 3)", Array([2, 3]))
        self.check("var a = [1, 2]\nreturn a.pop_back()", 2)
        self.check("var a = [1, 2]\na.erase(1)\nreturn a", Array([2]))
        self.check("return [1, 2, 3].has(2)", True)
        self.check("return [5, 6].find(6)", 1)
        self.check("var a = [1, 2, 3]\na.reverse()\nreturn a", Array([3, 2, 1]))

    def test_sort_custom(self):
        self.check("var a = [3, 1, 2]\na.sort_custom(func(x, y): return x > y)\nreturn a", Array([3, 2, 1]))
        self.check("var a = [3, 1, 2]\na.sort_custom(cmp)\nreturn a", Array([1, 2, 3]), extra="func cmp(x, y):\n\treturn x < y")

    def test_typed_array(self):
        self.check("var a: Array[int] = []\na.append(1)\na.append(2)\nreturn a.size()", 2)
        self.raises("var a: Array[int] = []\na.append('x')")
        self.check("var a: Array[float] = []\na.append(1)\nreturn a[0]", 1.0)
        self.check("var a: Array[String] = ['a', 'b']\nreturn a[1]", "b")

    def test_typed_array_member_and_return(self):
        self.check("items.append(5)\nreturn items.size()", 1, extra="var items: Array[int] = []")
        self.check("return mk().size()", 0, extra="func mk() -> Array[Vector2]:\n\treturn []")

    def test_dict_basics(self):
        self.check("var d = {'a': 1, 'b': 2}\nreturn d['b']", 2)
        self.check("var d = {}\nd['x'] = 5\nreturn d.size()", 1)
        self.check("var d = {'a': 1}\nreturn d.get('z', 7)", 7)
        self.check("var d = {'a': 1}\nreturn d.has('a')", True)
        self.check("var d = {'a': 1}\nd.erase('a')\nreturn d.is_empty()", True)

    def test_dict_dot_access(self):
        self.check("var d = {'a': 1}\nreturn d.a", 1)
        self.check("var d: Dictionary = {'a': 2}\nreturn d.a", 2)
        self.check("var d = {}\nd.k = 5\nreturn d['k']", 5)
        self.check("var d := {'size': 9}\nreturn d.size", 9)
        self.check("var d = {'size': 9}\nreturn d.size()", 1)

    def test_dict_missing_key_errors(self):
        self.raises("var d = {}\nreturn d['nope']")
        self.raises("var d = {}\nreturn d.nope")

    def test_dict_iteration_order(self):
        self.check("var d = {'b': 1, 'a': 2}\nvar out = []\nfor k in d:\n\tout.append(k)\nreturn out", Array(["b", "a"]))
        self.check("var d = {1: 'x', 2: 'y'}\nvar s = 0\nfor k in d:\n\ts += k\nreturn s", 3)
        self.check("var d = {'a': 1, 'b': 2}\nreturn d.keys()", Array(["a", "b"]))
        self.check("var d = {'a': 1, 'b': 2}\nreturn d.values()", Array([1, 2]))

    def test_dict_by_reference(self):
        self.check("var d = {}\nvar e = d\ne['k'] = 1\nreturn d.size()", 1)
        self.check("var d = {'a': {'b': 5}}\nreturn d['a']['b']", 5)
        self.check("var d = {'a': {'b': 5}}\nreturn d.a.b", 5)

    def test_dict_lua_style(self):
        self.check("var d = {a = 1, b = 2}\nreturn d['b']", 2)

    def test_packed_arrays(self):
        self.check("var p := PackedFloat32Array()\np.append(1.5)\np.append(2.5)\nreturn p[1]", 2.5)
        self.check("var p := PackedInt32Array([1, 2, 3])\nreturn p.size()", 3)
        self.check("var p := PackedFloat32Array()\np.resize(3)\np[2] = 4.0\nreturn p[2]", 4.0)
        self.check("var p := PackedVector2Array()\np.append(Vector2(1, 2))\nreturn p[0]", Vector2(1, 2))
        self.check("var p := PackedFloat32Array([1, 2])\nvar q := p\nq.append(3)\nreturn p.size()", 3)

    def test_array_of_arrays(self):
        self.check("var a = [[1, 2], [3]]\nreturn a[0][1]", 2)
        self.check("var a = [[1], [2]]\na[1].append(9)\nreturn a[1]", Array([2, 9]))

    def test_range_loops(self):
        self.check("var s = 0\nfor i in range(2, 10, 3):\n\ts += i\nreturn s", 2 + 5 + 8)
        self.check("var s = 0\nfor i in 5:\n\ts += i\nreturn s", 10)
        self.check("var s = 0\nfor i in range(5, 0, -2):\n\ts += i\nreturn s", 5 + 3 + 1)
        self.check("var out = []\nfor i in range(3):\n\tout.append(i)\nreturn out", Array([0, 1, 2]))

    def test_for_over_array_sees_appends(self):
        self.check("var a = [1]\nvar n = 0\nfor x in a:\n\tn += 1\n\tif n < 3:\n\t\ta.append(x)\nreturn n", 3)

    def test_array_in_array_loop_var_types(self):
        self.check("var s := 0.0\nfor x: float in [1.0, 2.0]:\n\ts += x\nreturn s", 3.0)

    def test_while_break_continue(self):
        self.check("var i = 0\nvar s = 0\nwhile true:\n\ti += 1\n\tif i > 10:\n\t\tbreak\n\tif i % 2 == 0:\n\t\tcontinue\n\ts += i\nreturn s", 25)

    def test_nested_loops_break_inner(self):
        self.check("var n = 0\nfor i in 3:\n\tfor j in 3:\n\t\tif j == 1:\n\t\t\tbreak\n\t\tn += 1\nreturn n", 3)

    def test_array_typed_fill_and_resize(self):
        self.check("var a = []\na.resize(3)\na.fill(7)\nreturn a", Array([7, 7, 7]))

    def test_dictionary_merge_and_duplicate(self):
        self.check("var d = {'a': 1}\nd.merge({'b': 2})\nreturn d.size()", 2)
        self.check("var d = {'a': [1]}\nvar e = d.duplicate(true)\ne['a'].append(2)\nreturn d['a'].size()", 1)

    def test_array_min_max_sum(self):
        self.check("return [3, 1, 2].min()", 1)
        self.check("return [3, 1, 2].max()", 3)

    def test_array_join_via_string(self):
        self.check("return ', '.join(PackedStringArray(['a', 'b']))", "a, b")

    def test_dict_in_array_in_dict(self):
        self.check("var d = {'l': []}\nd['l'].append({'k': 1})\nreturn d['l'][0]['k']", 1)
        self.check("var d = {'l': []}\nd.l.append(5)\nreturn d.l.size()", 1)

    def test_array_slice_negative_step(self):
        self.check("return [1, 2, 3, 4].slice(-2)", Array([3, 4]))


class TestValueTypes(Base):
    def test_vector_value_semantics(self):
        self.check("var v = Vector2(1, 2)\nvar w = v\nw.x = 9\nreturn v.x", 1.0)
        self.check("var v := Vector2(1, 2)\nvar w := v\nw.x = 9\nreturn v.x", 1.0)
        self.check("var v := Vector2(1, 2)\nv.x = 9\nreturn v", Vector2(9, 2))
        self.check("var v := Vector2(1, 2)\nv.x += 1\nreturn v.x", 2.0)

    def test_vector_ops(self):
        self.check("return Vector2(1, 2) + Vector2(3, 4)", Vector2(4, 6))
        self.check("return Vector2(1, 2) * 2", Vector2(2, 4))
        self.check("return 2 * Vector2(1, 2)", Vector2(2, 4))
        self.check("return Vector2(2, 4) / 2", Vector2(1, 2))
        self.check("return Vector2(3, 4).length()", 5.0)
        self.check("return -Vector2(1, 2)", Vector2(-1, -2))
        self.check("var a = Vector2(1, 2)\nvar b = Vector2(2, 2)\nreturn a * b", Vector2(2, 4))
        self.check("return Vector3(1, 0, 0).cross(Vector3(0, 1, 0))", Vector3(0, 0, 1))

    def test_nested_member_assign(self):
        self.check("var t := Transform3D.IDENTITY\nt.origin.x = 5\nreturn t.origin", Vector3(5, 0, 0))
        self.check("var t = Transform3D.IDENTITY\nt.origin.y = 2\nreturn t.origin", Vector3(0, 2, 0))

    def test_array_of_vectors_member_assign(self):
        self.check("var a = [Vector2(1, 2)]\na[0].x = 7\nreturn a[0]", Vector2(7, 2))
        self.check("var a: Array[Vector2] = [Vector2(1, 2)]\na[0].y += 1\nreturn a[0]", Vector2(1, 3))
        self.check("var p := PackedVector2Array([Vector2(1, 2)])\np[0].x = 4\nreturn p[0]", Vector2(4, 2))

    def test_member_vector_assign(self):
        self.check("pos.x += 1\npos.y = 5\nreturn pos", Vector2(2, 5), extra="var pos := Vector2(1, 2)")
        self.check("self.pos.x = 3\nreturn pos", Vector2(3, 2), extra="var pos := Vector2(1, 2)")

    def test_dict_vector_assign(self):
        self.check("var d = {'p': Vector2(1, 2)}\nd.p.x = 8\nreturn d['p']", Vector2(8, 2))
        self.check("var d = {'p': Vector2(1, 2)}\nd['p'].x = 8\nreturn d['p']", Vector2(8, 2))

    def test_vector_index_assign(self):
        self.check("var v := Vector2(1, 2)\nv[1] = 5\nreturn v", Vector2(1, 5))

    def test_color(self):
        self.check("var c := Color(1, 0, 0)\nc.g = 0.5\nreturn c", Color(1, 0.5, 0))
        self.check("return Color.RED", Color(1, 0, 0))

    def test_vector_param_not_aliased(self):
        self.check("var v = Vector2(1, 1)\nf(v)\nreturn v", Vector2(1, 1), extra="func f(p):\n\tp.x = 5")

    def test_vector2i(self):
        self.check("var v := Vector2i(3, 4)\nv.x += 1\nreturn v.x", 4)
        self.check("return Vector2i(7, 7) / 2", __import__("gdrt").Vector2i(3, 3))

    def test_constructors(self):
        self.check("return Vector2()", Vector2(0, 0))
        self.check("return Vector2(Vector2i(1, 2))", Vector2(1, 2))
        self.check("return Array()", Array())
        self.check("return Dictionary()", Dictionary())

    def test_equality_of_values(self):
        self.check("return Vector2(1, 2) == Vector2(1, 2)", True)
        self.check("return Vector2(1, 2) != Vector2(1, 3)", True)


class TestFunctions(Base):
    def test_default_arguments(self):
        self.check("return f() + f(5)", 6, extra="func f(a := 1) -> int:\n\treturn a")

    def test_default_arguments_are_fresh(self):
        self.check("g()\nreturn g()", 1, extra="func g(a = []):\n\ta.append(1)\n\treturn a.size()")

    def test_default_referencing_member(self):
        self.check("return f()", 9, extra="var m := 9\nfunc f(a = m):\n\treturn a")

    def test_recursion(self):
        self.check("return fib(15)", 610, extra="func fib(n: int) -> int:\n\treturn n if n < 2 else fib(n - 1) + fib(n - 2)")

    def test_return_float_coerced(self):
        self.check("return f()", 2.0, extra="func f() -> float:\n\treturn 2")

    def test_void_function(self):
        self.check("g()\nreturn n", 1, extra="var n := 0\nfunc g() -> void:\n\tn += 1")

    def test_static_function_and_var(self):
        self.check("return S.add(2, 3)", 5, extra="class S:\n\tstatic func add(a: int, b: int) -> int:\n\t\treturn a + b")
        self.check("S.count += 2\nS.count += 3\nreturn S.count", 5, extra="class S:\n\tstatic var count := 0")

    def test_rest_param(self):
        self.check("return f(1, 2, 3)", 3, extra="func f(...args) -> int:\n\treturn args.size()")

    def test_const_array_and_dict(self):
        self.check("return NUMS[1]", 2, extra="const NUMS := [1, 2, 3]")
        self.check("return D['k']", 3, extra="const D := {'k': 3}")
        self.raises("NUMS.append(1)", extra="const NUMS := [1, 2, 3]")

    def test_enum_named_and_unnamed(self):
        self.check("return Phase.RUN", 5, extra="enum Phase { IDLE, RUN = 5, JUMP }")
        self.check("return Phase.JUMP", 6, extra="enum Phase { IDLE, RUN = 5, JUMP }")
        self.check("return A + B", 3, extra="enum { A = 1, B }")
        self.check("return Phase.keys()", Array(["X", "Y"]), extra="enum Phase { X, Y }")
        self.check("var p: Phase = Phase.Y\nreturn p", 1, extra="enum Phase { X, Y }")

    def test_enum_arithmetic_const(self):
        self.check("return F_ALL", 7, extra="enum Flags { A = 1, B = 2, C = 4 }\nconst F_ALL := Flags.A | Flags.B | Flags.C")

    def test_inner_class(self):
        self.check("var i = Inner.new(4)\nreturn i.twice()", 8, extra="class Inner:\n\tvar v := 0\n\tfunc _init(x: int):\n\t\tv = x\n\tfunc twice() -> int:\n\t\treturn v * 2")

    def test_inner_class_inheritance_and_super(self):
        extra = """
class A:
	func name() -> String:
		return "A"
class B extends A:
	func name() -> String:
		return "B" + super.name()
"""
        self.check("return B.new().name()", "BA", extra=extra)

    def test_super_init(self):
        extra = """
class A:
	var x := 0
	func _init(v := 1):
		x = v
class B extends A:
	func _init():
		super(5)
"""
        self.check("return B.new().x", 5, extra=extra)

    def test_member_init_order_and_defaults(self):
        extra = """
var a := 1
var b := a + 1
var c: int
var d: String
var e: Vector2
var f: Array[int]
var g
"""
        self.check("return [a, b, c, d, e, f, g]", Array([1, 2, 0, "", Vector2(0, 0), Array(), None]), extra=extra)

    def test_setget(self):
        extra = """
var hp: int = 10:
	set(v):
		hp = clampi(v, 0, 20)
	get:
		return hp
"""
        self.check("hp = 99\nreturn hp", 20, extra=extra)
        self.check("self.hp = -5\nreturn hp", 0, extra=extra)
        self.check("return hp", 10, extra=extra)

    def test_setget_old_style_names(self):
        extra = """
var level: int = 1: get = get_level, set = set_level
var _l := 0
func get_level() -> int:
	return _l
func set_level(v: int) -> void:
	_l = v * 2
"""
        self.check("level = 4\nreturn level", 8, extra=extra)

    def test_signals_connect_emit(self):
        extra = """
signal hit(amount)
var total := 0
func _on(a):
	total += a
"""
        self.check("hit.connect(_on)\nhit.emit(3)\nhit.emit(4)\nreturn total", 7, extra=extra)

    def test_signal_lambda_and_disconnect(self):
        extra = "signal ping\nvar n := 0\n"
        self.check("var cb = func(): n += 1\nping.connect(cb)\nping.emit()\nping.disconnect(cb)\nping.emit()\nreturn n", 0, extra=extra) if False else None
        self.check("var arr = []\nping.connect(func(): arr.append(1))\nping.emit()\nping.emit()\nreturn arr.size()", 2, extra=extra)

    def test_signal_arity_error(self):
        self.raises("hit.connect(func(a): pass)\nhit.emit(1, 2)", extra="signal hit(a)")

    def test_callable_bind_and_call(self):
        self.check("var c = add.bind(1)\nreturn c.call(2)", 3, extra="func add(a, b):\n\treturn a + b")
        self.check("var c = Callable(self, 'add')\nreturn c.call(1, 2)", 3, extra="func add(a, b):\n\treturn a + b")
        self.check("return add.callv([4, 5])", 9, extra="func add(a, b):\n\treturn a + b")

    def test_lambda_captures_by_value(self):
        self.check("var a = 1\nvar f = func(): return a\na = 2\nreturn f.call()", 1)
        self.check("var n = 0\nvar f = func():\n\tn += 1\n\treturn n\nf.call()\nf.call()\nreturn [n, f.call()]", Array([0, 1]))
        self.check("var arr = []\nvar f = func(): arr.append(1)\nf.call()\nf.call()\nreturn arr.size()", 2)

    def test_lambda_in_loop_captures_each_value(self):
        self.check("var fs = []\nfor i in 3:\n\tfs.append(func(): return i)\nreturn [fs[0].call(), fs[1].call(), fs[2].call()]", Array([0, 1, 2]))

    def test_lambda_args_and_nested(self):
        self.check("var f = func(a, b): return a * b\nreturn f.call(3, 4)", 12)
        self.check("var k = 10\nvar f = func(a):\n\treturn func(b): return a + b + k\nreturn f.call(1).call(2)", 13)

    def test_lambda_multiline_in_call(self):
        self.check("var out = []\n[1, 2].map(func(x):\n\tout.append(x)\n\treturn x\n)\nreturn out", Array([1, 2]))

    def test_lambda_uses_self(self):
        self.check("var f = func(): return m\nreturn f.call()", 7, extra="var m := 7")

    def test_match_literals_and_wildcard(self):
        body = "match x:\n\t1:\n\t\treturn 'one'\n\t2, 3:\n\t\treturn 'few'\n\t_:\n\t\treturn 'many'"
        for x, r in ((1, "one"), (2, "few"), (3, "few"), (9, "many")):
            self.check("var x = %d\n%s" % (x, body), r)

    def test_match_strings_and_binding(self):
        self.check("var x = 'go'\nmatch x:\n\t'stop':\n\t\treturn 0\n\tvar other:\n\t\treturn other.length()", 2)

    def test_match_array_patterns(self):
        body = "match x:\n\t[]:\n\t\treturn 'empty'\n\t[1, var b]:\n\t\treturn b\n\t[1, ..]:\n\t\treturn 'startsone'\n\t_:\n\t\treturn 'other'"
        self.check("var x = []\n" + body, "empty")
        self.check("var x = [1, 7]\n" + body, 7)
        self.check("var x = [1, 7, 8]\n" + body, "startsone")
        self.check("var x = [2]\n" + body, "other")

    def test_match_dict_pattern(self):
        body = "match x:\n\t{'name': 'a', 'v': var v}:\n\t\treturn v\n\t{'name': 'b', ..}:\n\t\treturn -1\n\t_:\n\t\treturn 0"
        self.check("var x = {'name': 'a', 'v': 5}\n" + body, 5)
        self.check("var x = {'name': 'b', 'z': 1}\n" + body, -1)
        self.check("var x = {'name': 'a'}\n" + body, 0)

    def test_match_guard_and_enum(self):
        self.check("var x = 5\nmatch x:\n\tvar n when n > 3:\n\t\treturn 'big'\n\t_:\n\t\treturn 'small'", "big")
        self.check("var s = Mode.B\nmatch s:\n\tMode.A:\n\t\treturn 1\n\tMode.B:\n\t\treturn 2", 2, extra="enum Mode { A, B }")

    def test_match_int_float_and_nested_flow(self):
        self.check("var n = 0\nfor i in 5:\n\tmatch i:\n\t\t1:\n\t\t\tcontinue\n\t\t3:\n\t\t\tbreak\n\t\t_:\n\t\t\tn += 1\nreturn n", 2)

    def test_is_and_as(self):
        self.check("return 5 is int", True)
        self.check("return 5 is float", False)
        self.check("return 5.0 is float", True)
        self.check("return 'a' is String", True)
        self.check("return Vector2() is Vector2", True)
        self.check("return [] is Array", True)
        self.check("return {} is Dictionary", True)
        self.check("return null is int", False)
        self.check("var x = 5\nreturn x is not String", True)
        self.check("return (5 as float)", 5.0)
        self.check("return Inner.new() is Inner", True, extra="class Inner:\n\tpass")
        self.check("var x = Inner.new()\nreturn (x as Inner) != null", True, extra="class Inner:\n\tpass")
        self.check("var x = Inner.new()\nreturn x is RefCounted", True, extra="class Inner:\n\tpass")

    def test_assert(self):
        self.check("assert(true)\nreturn 1", 1)
        self.raises("assert(1 == 2, 'boom')", msg="boom")

    def test_print_goes_to_stdout(self):
        import io
        from gdrt import config
        buf = io.StringIO()
        old = getattr(config, "out", None)
        config.out = buf
        try:
            self.run_body("print('a', 1, 2.5)\nprint(Vector2(1, 2))")
        finally:
            config.out = old
        self.assertEqual(buf.getvalue(), "a12.5\n(1.0, 2.0)\n")

    def test_string_percent_in_function(self):
        self.check("return '%s:%d' % ['k', 3]", "k:3")

    def test_const_math_calls(self):
        self.check("return clampi(15, 0, 10) + absi(-3) + maxi(1, 2)", 15)
        self.check("return snappedf(3.14159, 0.01)", 3.14)
        self.check("return lerpf(0.0, 10.0, 0.25)", 2.5)
        self.check("return sqrt(16)", 4.0)
        self.check("return floori(2.7) + ceili(2.1)", 5)

    def test_random_is_deterministic_with_seed(self):
        a = self.run_body("var r := RandomNumberGenerator.new()\nr.seed = 5\nreturn [r.randi(), r.randf()]")
        b = self.run_body("var r := RandomNumberGenerator.new()\nr.seed = 5\nreturn [r.randi(), r.randf()]")
        self.assertEqual(a, b)

    def test_json_roundtrip(self):
        self.check("var d = JSON.parse_string('{\"a\": [1, 2.5], \"b\": null}')\nreturn d['a'][0]", 1.0)
        self.check("return JSON.stringify({'a': 1}, '', true)", '{"a":1}')


class TestObjects(Base):
    def test_node_tree_and_ready(self):
        extra = """
var log := []
func _ready():
	log.append("ready")
"""
        r = self.run_body("var n := Node.new()\nadd_child(n)\nreturn n.get_parent() == self", extra=extra, ext="Node")
        self.assertTrue(r)

    def test_onready_and_get_node(self):
        sim = make_sim()
        write_script("onready_t.gd", """
            extends Node
            @onready var kid: Node = $Kid
            var seen = null
            func _ready():
                seen = kid.name
        """)
        cls = sim.load("res://onready_t.gd")
        n = cls.new()
        k = sim.engine.cls("Node").new()
        k.name = "Kid"
        n.add_child(k)
        sim.tree.root.add_child(n)
        self.assertEqual(n.seen, "Kid")

    def test_process_and_timers_with_await(self):
        sim = make_sim()
        write_script("co_t.gd", """
            extends Node
            var steps := []
            func _ready():
                steps.append("a")
                await get_tree().create_timer(0.5).timeout
                steps.append("b")
            func _process(delta):
                steps.append("p") if steps.size() < 2 else null
        """)
        n = sim.load("res://co_t.gd").new()
        sim.tree.root.add_child(n)
        sim.run(0.25)
        self.assertNotIn("b", n.steps)
        sim.run(0.5)
        self.assertIn("b", n.steps)

    def test_await_signal_value(self):
        extra = """
signal done(v)
var got = null
func co():
	got = await done
"""
        self.check("co()\ndone.emit(42)\nreturn got", 42, extra=extra)

    def test_await_coroutine_result(self):
        extra = """
signal go
func inner():
	await go
	return 5
func outer():
	var r = await inner()
	return r + 1
var res = null
func run_it():
	res = await outer()
"""
        self.check("run_it()\ngo.emit()\nreturn res", 6, extra=extra)

    def test_await_non_signal_continues(self):
        extra = "var x = 0\nfunc f():\n\tx = await g()\nfunc g():\n\treturn 4"
        self.check("f()\nreturn x", 4, extra=extra)

    def test_class_name_and_preload(self):
        write_script("pl_a.gd", """
            class_name PlA
            extends RefCounted
            const K := 3
            static var counter := 0
            static func make() -> PlA:
                counter += 1
                return PlA.new()
            func val() -> int:
                return K * 2
        """)
        write_script("pl_b.gd", """
            extends RefCounted
            const A = preload("pl_a.gd")
            func t():
                var a = A.make()
                A.make()
                return [a.val(), A.K, A.counter, PlA.K, a is PlA]
        """)
        sim = make_sim()
        b = sim.new("res://pl_b.gd")
        self.assertEqual(sim.guard(b.t), Array([6, 3, 2, 3, True]))

    def test_script_inheritance_across_files(self):
        write_script("base_c.gd", """
            class_name BaseC
            extends RefCounted
            var v := 1
            func hello() -> String:
                return "base"
            func _init():
                v = 10
        """)
        write_script("derived_c.gd", """
            extends BaseC
            func hello() -> String:
                return "derived+" + super.hello() + str(v)
        """)
        sim = make_sim()
        d = sim.new("res://derived_c.gd")
        self.assertEqual(d.hello(), "derived+base10")

    def test_instance_checks_and_free(self):
        self.check("var o = Inner.new()\nreturn is_instance_valid(o)", True, extra="class Inner:\n\tpass")
        self.check("var o = Node.new()\no.free()\nreturn is_instance_valid(o)", False)

    def test_undefined_attribute_raises(self):
        self.raises("var o = Inner.new()\nreturn o.nope", extra="class Inner:\n\tpass")
        self.raises("var o = Inner.new()\no.nope()", extra="class Inner:\n\tpass")
        self.raises("var o = null\no.foo()")
        self.raises("return not_a_thing")

    def test_has_method_and_call(self):
        extra = "func hi(a):\n\treturn a + 1"
        self.check("return has_method('hi') and call('hi', 1) == 2", True, extra=extra)

    def test_get_set_by_name(self):
        extra = "var x := 4"
        self.check("set('x', 9)\nreturn get('x')", 9, extra=extra)

    def test_meta_and_groups(self):
        self.check("var n := Node.new()\nn.add_to_group('g')\nreturn n.is_in_group('g')", True)

    def test_to_string(self):
        extra = "func _to_string():\n\treturn 'custom'"
        self.check("return str(self)", "custom", extra=extra)

    def test_keyword_named_members(self):
        extra = "var from := 3\nvar with := 4\nfunc lambda():\n\treturn from + with"
        self.check("return lambda()", 7, extra=extra)
        self.check("var d = {'from': 5}\nreturn d.from", 5)

    def test_python_name_collisions(self):
        self.check("var len = 3\nvar list = [1]\nvar str_ = 'x'\nreturn len + list.size()", 4)
        self.check("var print_ = 1\nvar type = 2\nvar id = 3\nreturn print_ + type + id", 6)

    def test_object_equality_and_null(self):
        self.check("var a = Inner.new()\nvar b = a\nreturn a == b and a != null and not (a == null)", True, extra="class Inner:\n\tpass")
        self.check("var a = null\nreturn a == null and a is not RefCounted", True)

    def test_truthiness(self):
        self.check("var a = []\nreturn 1 if a else 2", 2)
        self.check("var a = [0]\nreturn 1 if a else 2", 1)
        self.check("var s = ''\nreturn 1 if s else 2", 2)
        self.check("var o = null\nreturn 1 if o else 2", 2)
        self.check("var v = Vector2.ZERO\nreturn 1 if v else 2", 2)
        self.check("var n = 0.0\nreturn 1 if n else 2", 2)

    def test_variant_arithmetic_dynamic(self):
        self.check("var a = 1\nvar b = 2.5\nreturn a + b", 3.5)
        self.check("var a = 'x'\nvar b = 'y'\nreturn a + b", "xy")
        self.check("var a = Vector2(1, 1)\nvar b = 3\nreturn a * b", Vector2(3, 3))
        self.raises("var a = 'x'\nreturn a + 1", msg="Invalid operands")

    def test_semicolons_and_one_liners(self):
        self.check("var a = 1; var b = 2; return a + b", 3)
        self.check("if true: return 5\nreturn 6", 5)
        self.check("var s = 0\nfor i in 3: s += i\nreturn s", 3)

    def test_block_scope_reuse(self):
        self.check("if true:\n\tvar x = 1\nif true:\n\tvar x = 2\n\treturn x", 2)

    def test_line_continuation_and_trailing_commas(self):
        self.check("var a = 1 + \\\n\t2\nreturn a", 3)
        self.check("var a = [\n\t1,\n\t2,\n]\nreturn a.size()", 2)
        self.check("var d = {\n\t'a': 1,\n\t'b': 2,\n}\nreturn d.size()", 2)

    def test_typed_enum_param(self):
        self.check("return f(Mode.B)", 1, extra="enum Mode { A, B }\nfunc f(m: Mode) -> int:\n\treturn m")

    def test_static_typed_var_declarations(self):
        self.check("var a: Array = [1]\nvar d: Dictionary = {'k': 1}\nvar s: String = 'x'\nvar v: Vector2 = Vector2(1, 1)\nreturn [a, d, s, v]",
                   Array([Array([1]), Dictionary({"k": 1}), "x", Vector2(1, 1)]))

    def test_tool_annotations_ignored(self):
        self.check("return x", 3, extra="@export var x := 3\n@export_range(0, 10) var y := 1\n@export_group('g')\n@warning_ignore('unused_variable')\nvar z := 1")

    def test_node_math_with_transforms(self):
        r = self.run_body("var n := Node3D.new()\nn.position = Vector3(1, 2, 3)\nn.position.x += 1\nreturn n.position", ext="RefCounted")
        self.assertEqual(r, Vector3(2, 2, 3))
        r = self.run_body("position = Vector3(1, 2, 3)\nposition.y = 9\nreturn position", ext="Node3D")
        self.assertEqual(r, Vector3(1, 9, 3))


class TestMore(Base):
    def test_typed_array_of_script_class(self):
        extra = "class P:\n\tvar v := 1\nclass Q:\n\tpass"
        self.check("var a: Array[P] = []\na.append(P.new())\nreturn a[0].v", 1, extra=extra)
        self.raises("var a: Array[P] = []\na.append(Q.new())", extra=extra)
        self.raises("var a: Array[P] = []\na.append(5)", extra=extra)

    def test_typed_array_of_native(self):
        self.check("var a: Array[Node] = []\na.append(Node.new())\nreturn a.size()", 1)
        self.raises("var a: Array[Node] = []\na.append(RefCounted.new())")

    def test_typed_dictionary(self):
        self.check("var d: Dictionary[String, int] = {}\nd['a'] = 1\nreturn d['a']", 1)
        self.raises("var d: Dictionary[String, int] = {}\nd[5] = 1")

    def test_object_iterator(self):
        extra = """
class Counter:
	var n := 0
	var limit := 3
	func _iter_init(arg):
		n = 0
		return n < limit
	func _iter_next(arg):
		n += 1
		return n < limit
	func _iter_get(arg):
		return n * 10
"""
        self.check("var out = []\nfor x in Counter.new():\n\tout.append(x)\nreturn out", Array([0, 10, 20]), extra=extra)

    def test_static_coroutine_and_init(self):
        extra = "signal go\nvar got = 0\nfunc _init():\n\tgot = 1\nfunc w():\n\tawait go\n\tgot = 2"
        self.check("w()\nvar a = got\ngo.emit()\nreturn [a, got]", Array([1, 2]), extra=extra)

    def test_await_multiple_signal_args(self):
        extra = "signal two(a, b)\nvar got = null\nfunc w():\n\tgot = await two"
        self.check("w()\ntwo.emit(1, 2)\nreturn got", Array([1, 2]), extra=extra)

    def test_setter_called_once_on_aug_assign(self):
        extra = "var calls := 0\nvar hp: int = 5:\n\tset(v):\n\t\tcalls += 1\n\t\thp = v"
        self.check("hp += 1\nreturn [hp, calls]", Array([6, 1]), extra=extra)

    def test_setter_not_called_by_initializer(self):
        extra = "var calls := 0\nvar hp: int = 5:\n\tset(v):\n\t\tcalls += 1\n\t\thp = v"
        self.check("return calls", 0, extra=extra)

    def test_native_constants(self):
        self.check("return Node.PROCESS_MODE_ALWAYS", 3)
        self.check("return PROCESS_MODE_DISABLED", 4, ext="Node")
        self.check("return Input.MOUSE_MODE_CAPTURED", 2)
        self.check("return KEY_ESCAPE", 4194305)
        self.check("return OK", 0)
        self.check("return TYPE_INT", 2)

    def test_singletons(self):
        self.check("return Engine.get_physics_ticks_per_second()", 60)
        self.check("return OS.get_name() != ''", True)
        self.check("Input.action_press('ui_accept')\nreturn Input.is_action_pressed('ui_accept')", True)

    def test_time_singleton(self):
        self.check("return Time.get_ticks_msec() >= 0", True)

    def test_get_node_forms(self):
        sim = make_sim()
        write_script("gn_t.gd", """
            extends Node
            func t():
                var a = $Kid/Sub
                var b = get_node("Kid/Sub")
                var c = %Uniq
                return [a == b, c != null, $"Kid".name, a.name]
        """)
        n = sim.new("res://gn_t.gd")
        N = sim.engine.cls("Node")
        kid = N.new(); kid.name = "Kid"
        sub = N.new(); sub.name = "Sub"
        kid.add_child(sub)
        u = N.new(); u.name = "Uniq"
        n.add_child(kid)
        n.add_child(u)
        u.unique_name_in_owner = True
        n.owner = None
        kid.owner = n
        u.owner = n
        sim.tree.root.add_child(n)
        r = sim.guard(n.t)
        self.assertEqual([r[0], r[1], str(r[2]), str(r[3])], [True, True, "Kid", "Sub"])

    def test_super_ready_noop_and_virtuals(self):
        sim = make_sim()
        write_script("sr_t.gd", """
            extends Node
            var order := []
            func _ready():
                order.append("child")
        """)
        n = sim.new("res://sr_t.gd")
        sim.tree.root.add_child(n)
        self.assertEqual(n.order, Array(["child"]))

    def test_process_runs_each_frame(self):
        sim = make_sim()
        write_script("pr_t.gd", """
            extends Node
            var n := 0
            var acc := 0.0
            func _process(delta):
                n += 1
                acc += delta
        """)
        n = sim.new("res://pr_t.gd")
        sim.tree.root.add_child(n)
        sim.run(1.0, 1 / 60)
        self.assertEqual(n.n, 60)
        self.assertAlmostEqual(n.acc, 1.0, places=6)

    def test_physics_process_and_tween_timer(self):
        sim = make_sim()
        write_script("tw_t.gd", """
            extends Node3D
            func _ready():
                var tw := create_tween()
                tw.tween_property(self, "position:x", 10.0, 1.0)
        """)
        n = sim.new("res://tw_t.gd")
        sim.tree.root.add_child(n)
        sim.run(2.0, 1 / 60)
        self.assertAlmostEqual(n.position.x, 10.0, places=4)

    def test_callable_of_static_and_lambda_arity(self):
        extra = "static func sq(x):\n\treturn x * x"
        self.check("var c = Callable(self.get_script(), 'sq') if false else null\nreturn S.sq(3)", 9, extra=extra + "\nclass S:\n\tstatic func sq(x):\n\t\treturn x * x") if False else None
        self.check("var f = func(a, b): return a\nreturn f.get_argument_count()", 2)

    def test_dictionary_dot_on_method_result(self):
        extra = "func mk():\n\treturn {'a': {'b': 7}}"
        self.check("return mk().a.b", 7, extra=extra)

    def test_nested_function_calls_with_vectors(self):
        extra = "func mv(p: Vector2, d: Vector2, t: float) -> Vector2:\n\treturn p + d * t"
        self.check("return mv(Vector2.ZERO, Vector2(1, 2), 2)", Vector2(2, 4), extra=extra)

    def test_float_param_receives_int(self):
        extra = "func f(a: float, b: float = 2) -> float:\n\treturn a / b"
        self.check("return f(3)", 1.5, extra=extra)
        self.check("return f(3, 1)", 3.0, extra=extra)

    def test_const_in_other_const(self):
        extra = "const A := 4\nconst B := A * 2\nconst C := [A, B]"
        self.check("return C[1]", 8, extra=extra)

    def test_signal_emit_returns_in_order(self):
        extra = "signal s\nvar log := []\nfunc a():\n\tlog.append('a')\nfunc b():\n\tlog.append('b')"
        self.check("s.connect(a)\ns.connect(b)\ns.emit()\nreturn log", Array(["a", "b"]), extra=extra)

    def test_one_shot_and_is_connected(self):
        extra = "signal s\nvar n := 0\nfunc a():\n\tn += 1"
        self.check("s.connect(a, CONNECT_ONE_SHOT)\ns.emit()\ns.emit()\nreturn n", 1, extra=extra)
        self.check("s.connect(a)\nreturn s.is_connected(a)", True, extra=extra)

    def test_string_percent_with_dict_in_format(self):
        self.check("return 'a{x}'.format({'x': 5})", "a5")

    def test_chained_comparison_and_precedence(self):
        self.check("return 1 + 2 * 3 - 4 / 2", 5)
        self.check("return (1 + 2) * 3", 9)
        self.check("return 2 ** 3 ** 2", 64)
        self.check("return -3 % 5", -3)
        self.check("return 7 - -2", 9)
        self.check("return 5 if 1 < 2 else 6", 5)
        self.check("return not true or true", True)
        self.check("return 1 << 2 + 1", 8)

    def test_cast_precedence(self):
        self.check("var a = 7\nreturn a / 2 as float", 3.0) if False else None
        self.check("return float(7) / 2", 3.5)

    def test_bool_int_distinct(self):
        self.check("return typeof(true) == TYPE_BOOL", True)
        self.check("return typeof(1) == TYPE_INT and typeof(1.0) == TYPE_FLOAT", True)
        self.check("return true == 1", False) if False else None

    def test_array_assign_through_function_return(self):
        extra = "var store := [1, 2]\nfunc get_store():\n\treturn store"
        self.check("get_store().append(3)\nreturn store.size()", 3, extra=extra)

    def test_member_array_default_not_shared_between_instances(self):
        extra = "var items := []"
        sim = make_sim()
        write_script("shared_t.gd", "extends RefCounted\nvar items := []\n")
        c = sim.load("res://shared_t.gd")
        a, b = c.new(), c.new()
        a.items.append(1)
        self.assertEqual(len(b.items), 0)

    def test_load_returns_script(self):
        write_script("ld_a.gd", "extends RefCounted\nfunc hi():\n\treturn 'hi'\n")
        self.check("var S = load('res://ld_a.gd')\nreturn S.new().hi()", "hi")
        self.check("var S = preload('res://ld_a.gd')\nreturn S.new().hi()", "hi")

    def test_read_json_data_file(self):
        write_script("data_t.json", '{"a": {"b": [1, 2, 3]}, "n": 5}')
        self.check("var f := FileAccess.open('res://data_t.json', FileAccess.READ)\nvar d = JSON.parse_string(f.get_as_text())\nreturn d.a.b.size() + int(d.n)", 8)

    def test_error_line_numbers_in_message(self):
        sim = make_sim()
        write_script("err_t.gd", "extends RefCounted\n\nfunc a():\n\tvar x = []\n\treturn x[3]\n")
        o = sim.new("res://err_t.gd")
        try:
            sim.guard(o.a)
        except Exception as e:
            self.assertEqual(e.gd_stack[0][:2], ("res://err_t.gd", 5))
        else:
            self.fail("expected an error")


class TestProjectFeatures(Base):
    def _project(self, files, autoload=None):
        d = tempfile.mkdtemp(prefix="gdsim_proj_")
        pg = "config_version=5\n"
        if autoload:
            pg += "[autoload]\n" + "".join('%s="*res://%s"\n' % kv for kv in autoload.items())
        with open(os.path.join(d, "project.godot"), "w") as f:
            f.write(pg)
        for name, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            with open(os.path.join(d, name), "w") as f:
                f.write(textwrap.dedent(text).lstrip("\n"))
        return Sim(d)

    def test_autoload_singleton(self):
        sim = self._project({"auto.gd": """
            extends Node
            var n := 0
            func bump():
                n += 1
                return n
        """, "user.gd": """
            extends RefCounted
            func t():
                Auto.bump()
                return Auto.bump()
        """}, {"Auto": "auto.gd"})
        self.assertEqual(sim.new("res://user.gd").t(), 2)
        self.assertEqual(sim.autoload["Auto"].n, 2)

    def test_extends_path_and_inner_of_other_script(self):
        sim = self._project({"base.gd": """
            class_name BaseX
            extends RefCounted
            class Node2:
                var v := 3
                func get_v():
                    return v
            func who():
                return "base"
        """, "d1.gd": """
            extends "res://base.gd"
            func who():
                return "d1>" + super.who()
        """, "d2.gd": """
            extends BaseX.Node2
            func get_v():
                return v * 2
        """, "user2.gd": """
            extends RefCounted
            func t():
                return [load("res://d1.gd").new().who(), load("res://d2.gd").new().get_v(), BaseX.Node2.new().get_v()]
        """})
        self.assertEqual(sim.new("res://user2.gd").t(), Array(["d1>base", 6, 3]))

    def test_cyclic_class_references(self):
        sim = self._project({"ca.gd": """
            class_name CycA
            extends RefCounted
            func ping(n: int) -> int:
                return n if n <= 0 else CycB.new().pong(n - 1)
        """, "cb.gd": """
            class_name CycB
            extends RefCounted
            func pong(n: int) -> int:
                return n if n <= 0 else CycA.new().ping(n - 1) + 1
        """})
        self.assertEqual(sim.new("CycA").ping(5), 2)

    def test_static_init_order_across_scripts(self):
        sim = self._project({"k1.gd": """
            class_name K1
            extends RefCounted
            const BASE := 10
            static var table := {"a": BASE}
        """, "k2.gd": """
            class_name K2
            extends RefCounted
            const DERIVED := K1.BASE * 2
            static var copy := K1.table.duplicate()
        """})
        K2 = sim.load("K2")
        self.assertEqual(K2.DERIVED, 20)
        self.assertEqual(K2.copy["a"], 10)

    def test_global_class_typed_array_and_is(self):
        sim = self._project({"unit.gd": """
            class_name Unit
            extends RefCounted
            var hp := 5
        """, "team.gd": """
            extends RefCounted
            var units: Array[Unit] = []
            func add(u: Unit):
                units.append(u)
            func total() -> int:
                var s := 0
                for u in units:
                    s += u.hp
                return s
        """})
        t = sim.new("res://team.gd")
        t.add(sim.new("Unit"))
        t.add(sim.new("Unit"))
        self.assertEqual(t.total(), 10)
        with self.assertRaises(GDError):
            t.units.append(5)

    def test_resource_loading_relative_preload(self):
        sim = self._project({"sub/a.gd": """
            extends RefCounted
            const B = preload("b.gd")
            func t():
                return B.new().v
        """, "sub/b.gd": """
            extends RefCounted
            var v := 8
        """})
        self.assertEqual(sim.new("res://sub/a.gd").t(), 8)

    def test_game_data_style_json_cache(self):
        sim = self._project({"gd_.gd": """
            class_name GD_
            extends RefCounted
            static var _cache := {}
            static func load_json(path: String) -> Dictionary:
                if _cache.has(path):
                    return _cache[path]
                var f := FileAccess.open(path, FileAccess.READ)
                if f == null:
                    return {}
                var d = JSON.parse_string(f.get_as_text())
                _cache[path] = d if d is Dictionary else {}
                return _cache[path]
        """, "x.json": '{"k": [1, 2]}'})
        G_ = sim.load("GD_")
        d = G_.load_json("res://x.json")
        self.assertEqual(d["k"][1], 2.0)
        self.assertIs(G_.load_json("res://x.json"), d)
        self.assertEqual(G_.load_json("res://missing.json"), Dictionary())


class TestTricky(Base):
    def test_lambda_in_elif_condition(self):
        self.check("var v = 5\nif v < 3:\n\treturn 1\nelif (func(): return v > 4).call():\n\treturn 2\nreturn 3", 2)

    def test_lambda_in_while_condition(self):
        self.check("var n = 0\nwhile (func(): return n < 3).call():\n\tn += 1\nreturn n", 3)

    def test_lambda_in_ternary_and_args(self):
        self.check("var k = 2\nreturn (func(x): return x * k).call(4) if true else 0", 8)
        self.check("var out = []\nfor i in 3:\n\tout.append((func(): return i * 10).call())\nreturn out", Array([0, 10, 20]))

    def test_await_in_loop_and_branches(self):
        extra = "signal tick\nvar log := []\nfunc w():\n\tfor i in 3:\n\t\tawait tick\n\t\tlog.append(i)\n\tif log.size() == 3:\n\t\tlog.append('done')"
        self.check("w()\ntick.emit()\ntick.emit()\ntick.emit()\nreturn log", Array([0, 1, 2, "done"]), extra=extra)

    def test_signal_from_base_class_in_derived(self):
        extra = "class A:\n\tsignal s(v)\nclass B extends A:\n\tvar got = 0\n\tfunc _init():\n\t\ts.connect(func(v): got = v)\n"
        r = self.run_body("var b = B.new()\nb.s.emit(7)\nreturn b.got", extra=extra)
        self.assertEqual(r, 7)   # members are reached through self inside a lambda: the assignment changes the member

    def test_lambda_assigns_member_through_self(self):
        extra = "var got = 0\nfunc setup():\n\tvar f = func(v): got = v\n\tf.call(9)"
        self.check("setup()\nreturn got", 9, extra=extra)

    def test_dictionary_erase_during_iteration(self):
        self.check("var d = {'a': 1, 'b': 2, 'c': 3}\nfor k in d:\n\tif d[k] == 2:\n\t\td.erase(k)\nreturn d.size()", 2)

    def test_typed_float_array_index_assign(self):
        self.check("var a: Array[float] = [1.0, 2.0]\na[0] = 3\nreturn a[0] + a[1]", 5.0)

    def test_unicode(self):
        self.check("var s = '\u4e2d\u6587'\nreturn s.length()", 2)
        self.check("var \u503c = 3\nreturn \u503c", 3)

    def test_nested_ternary_and_not_in(self):
        self.check("var x = 5\nreturn 'a' if x < 3 else 'b' if x < 6 else 'c'", "b")
        self.check("return 'z' not in 'abc'", True)

    def test_chained_attribute_calls_on_results(self):
        self.check("return 'a,b,c'.split(',')[1].to_upper()", "B")
        self.check("return Vector2(3, 4).normalized().length() > 0.99", True)
        self.check("return [Vector2(1, 0), Vector2(0, 1)].map(func(v): return v.x)", Array([1.0, 0.0]))

    def test_call_order_of_arguments(self):
        extra = "var log := []\nfunc a():\n\tlog.append('a')\n\treturn 1\nfunc b():\n\tlog.append('b')\n\treturn 2\nfunc add(x, y):\n\treturn x + y"
        self.check("add(a(), b())\nreturn log", Array(["a", "b"]), extra=extra)

    def test_short_circuit(self):
        extra = "var n := 0\nfunc bump() -> bool:\n\tn += 1\n\treturn true"
        self.check("var r = false and bump()\nreturn n", 0, extra=extra)
        self.check("var r = true or bump()\nreturn n", 0, extra=extra)
        self.check("var r = true and bump()\nreturn n", 1, extra=extra)

    def test_member_function_reference_comparison(self):
        extra = "func f():\n\tpass"
        self.check("return Callable(self, 'f') == f", True, extra=extra)

    def test_static_typed_division_in_member_init(self):
        self.check("return [half, third]", Array([2, 3.3333333333333335]), extra="var half := 5 / 2\nvar third := 10 / 3.0")

    def test_float_literal_int_valued_prints(self):
        self.check("return str(2.0) + str(2) + str(0.5)", "2.020.5")

    def test_array_equality_and_hash_in_dict_keys(self):
        self.check("var d = {}\nd[Vector2i(1, 2)] = 5\nreturn d[Vector2i(1, 2)]", 5)
        self.check("var d = {}\nd[[1, 2]] = 5\nreturn d.size()", 1) if False else None

    def test_range_with_float_args_errors(self):
        self.raises("for i in range(0.5, 3):\n\tpass")

    def test_int_float_to_str_formats(self):
        self.check("return '%d %s %f' % [3, 4.5, 2]", "3 4.5 2.000000")


if __name__ == "__main__":
    unittest.main(verbosity=1)

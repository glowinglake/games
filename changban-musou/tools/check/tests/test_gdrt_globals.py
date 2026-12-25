"""Tests for gdrt.globals. `doc:` expected values come from the code examples of @GlobalScope.xml / @GDScript.xml,
`src:` from core/variant/variant_utility.cpp, core/math/math_funcs.h, modules/gdscript/gdscript_utility_functions.cpp."""
import io
import math
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import core, config, globals as G  # noqa: E402
from gdrt.errors import GDError, GDAssertError  # noqa: E402


class TestMathDocs(unittest.TestCase):
    def test_abs_sign_round(self):  # doc: abs, sign, round, floor, ceil
        self.assertEqual(G.abs(-1), 1)
        self.assertEqual(G.abs(-1.2), 1.2)
        self.assertIs(type(G.abs(-1)), int)
        self.assertEqual(G.absf(-1.2), 1.2)
        self.assertEqual(G.absi(-1), 1)
        self.assertEqual(G.sign(-6.0), -1.0)
        self.assertEqual(G.sign(0.0), 0.0)
        self.assertEqual(G.sign(6.0), 1.0)
        self.assertEqual(G.sign(float("nan")), 0.0)
        self.assertEqual(G.sign(-3), -1)
        self.assertIs(type(G.sign(-3)), int)
        self.assertEqual(G.signf(-6.5), -1.0)
        self.assertEqual(G.signf(float("nan")), 0.0)
        self.assertEqual(G.signi(-6), -1)
        self.assertEqual(G.round(2.4), 2.0)
        self.assertEqual(G.round(2.5), 3.0)
        self.assertEqual(G.round(2.6), 3.0)
        self.assertEqual(G.round(-2.5), -3.0)        # src: std::round rounds half away from zero
        self.assertEqual(G.round(0.49999999999999994), 0.0)
        self.assertEqual(G.roundi(2.5), 3)
        self.assertEqual(G.floor(2.99), 2.0)
        self.assertEqual(G.floor(-2.99), -3.0)
        self.assertEqual(G.floori(-2.99), -3)
        self.assertEqual(G.ceil(1.45), 2.0)
        self.assertEqual(G.ceil(1.001), 2.0)
        self.assertEqual(G.ceili(1.001), 2)
        self.assertIs(type(G.floor(3)), int)         # src: floor(int) returns the int
        with self.assertRaises(GDError):
            G.floor("x")

    def test_trig(self):  # doc
        self.assertAlmostEqual(G.acos(0.866025), 0.523599, places=5)
        self.assertAlmostEqual(G.acosh(2), 1.31695789692482, places=12)
        self.assertEqual(G.acosh(-1), 0.0)
        self.assertAlmostEqual(G.asin(0.5), 0.523599, places=5)
        self.assertAlmostEqual(G.asinh(0.9), 0.8088669356527824, places=12)
        self.assertAlmostEqual(G.atan(0.5), 0.463648, places=5)
        self.assertAlmostEqual(G.atan2(0, -1), 3.141593, places=5)
        self.assertAlmostEqual(G.atanh(0.9), 1.47221948958322, places=12)
        self.assertEqual(G.atanh(-2), -math.inf)
        self.assertAlmostEqual(G.cos(math.pi * 2), 1.0)
        self.assertAlmostEqual(G.cos(math.pi), -1.0)
        self.assertAlmostEqual(G.cos(G.deg_to_rad(90)), 0.0, places=12)
        self.assertAlmostEqual(G.cosh(1), 1.543081, places=6)
        self.assertAlmostEqual(G.deg_to_rad(180), 3.141593, places=6)
        self.assertAlmostEqual(G.sin(0.523599), 0.5, places=5)
        self.assertAlmostEqual(G.sin(G.deg_to_rad(90)), 1.0)
        self.assertAlmostEqual(G.sinh(G.log(2.0)), 0.75)
        self.assertAlmostEqual(G.tan(G.deg_to_rad(45)), 1.0)
        self.assertAlmostEqual(G.tanh(G.log(2.0)), 0.6)
        self.assertAlmostEqual(G.rad_to_deg(0.523599), 30.0, places=4)
        self.assertAlmostEqual(G.rad_to_deg(math.pi), 180.0)
        self.assertAlmostEqual(G.rad_to_deg(math.pi * 2), 360.0)
        self.assertTrue(math.isnan(G.sin(math.inf)))         # C: sin(inf) is nan, no exception
        self.assertEqual(G.asin(2.0), math.pi / 2)            # src: asin/acos clamp
        self.assertEqual(G.acos(-2.0), math.pi)

    def test_exp_log_pow_sqrt(self):  # doc
        self.assertAlmostEqual(G.exp(2), 7.389, places=3)
        self.assertEqual(G.exp(1000.0), math.inf)
        self.assertAlmostEqual(G.log(10), 2.302585, places=6)
        self.assertEqual(G.log(0.0), -math.inf)
        self.assertTrue(math.isnan(G.log(-1.0)))
        self.assertEqual(G.pow(2, 5), 32.0)
        self.assertEqual(G.pow(4, 1.5), 8.0)
        self.assertEqual(G.sqrt(9), 3.0)
        self.assertAlmostEqual(G.sqrt(10.24), 3.2)
        self.assertTrue(math.isnan(G.sqrt(-1)))

    def test_clamp_min_max(self):  # doc
        self.assertEqual(G.clamp(-10, -1, 5), -1)
        self.assertEqual(G.clamp(8.1, 0.9, 5.5), 5.5)
        self.assertEqual(G.clampf(42.1, 1.0, 20.5), 20.5)
        self.assertEqual(G.clampf(-10.0, -1.0, 1.0), -1.0)
        self.assertEqual(G.clampi(42, 1, 20), 20)
        self.assertEqual(G.clampi(-10, -1, 1), -1)
        self.assertEqual(G.max(1, 7, 3, -6, 5), 7)
        self.assertEqual(G.min(1, 7, 3, -6, 5), -6)
        self.assertEqual(G.maxf(3.6, 24), 24)
        self.assertEqual(G.maxf(-3.99, -4), -3.99)
        self.assertEqual(G.maxi(1, 2), 2)
        self.assertEqual(G.maxi(-3, -4), -3)
        self.assertEqual(G.minf(3.6, 24), 3.6)
        self.assertEqual(G.minf(-3.99, -4), -4.0)
        self.assertEqual(G.mini(1, 2), 1)
        self.assertEqual(G.mini(-3, -4), -4)
        self.assertIs(type(G.max(2, 2.0)), int)       # src: keeps the first argument when neither is smaller
        self.assertEqual(G.max(1, 2.5), 2.5)
        with self.assertRaises(GDError):
            G.max(1)
        with self.assertRaises(GDError):
            G.min(1, "a")

    def test_lerp_family(self):  # doc
        self.assertEqual(G.lerp(0, 4, 0.75), 3.0)
        self.assertEqual(G.lerp(20, 30, 0.75), 27.5)
        self.assertEqual(G.lerpf(0, 4, 0.75), 3.0)
        self.assertEqual(G.inverse_lerp(20, 30, 27.5), 0.75)
        self.assertEqual(G.remap(75, 0, 100, -1, 1), 0.5)
        self.assertEqual(G.move_toward(5, 10, 4), 9)
        self.assertEqual(G.move_toward(10, 5, 4), 6)
        self.assertEqual(G.move_toward(5, 10, 9), 10)
        self.assertEqual(G.move_toward(10, 5, -1.5), 11.5)
        self.assertEqual(G.smoothstep(0, 2, -5.0), 0.0)
        self.assertEqual(G.smoothstep(0, 2, 0.5), 0.15625)
        self.assertEqual(G.smoothstep(0, 2, 1.0), 0.5)
        self.assertEqual(G.smoothstep(0, 2, 2.0), 1.0)
        # hand from src: lerp_angle takes the short way round
        self.assertAlmostEqual(G.lerp_angle(math.radians(350), math.radians(10), 0.5), math.radians(360), places=9)
        self.assertAlmostEqual(G.angle_difference(math.radians(350), math.radians(10)), math.radians(20), places=9)
        self.assertEqual(G.cubic_interpolate(0.0, 1.0, 0.0, 1.0, 0.0), 0.0)     # hand: weight 0 gives `from`
        self.assertEqual(G.cubic_interpolate(0.0, 1.0, 0.0, 1.0, 1.0), 1.0)     # hand: weight 1 gives `to`
        self.assertEqual(G.bezier_interpolate(0.0, 1.0, 2.0, 3.0, 0.5), 1.5)    # hand: 0.125*0 + .375*1 + .375*2 + .125*3
        self.assertEqual(G.bezier_derivative(0.0, 1.0, 2.0, 3.0, 0.5), 3.0)     # hand: straight line, slope 3
        self.assertAlmostEqual(G.rotate_toward(0.0, 1.0, 0.25), 0.25)

    def test_mod_wrap_snap(self):  # doc
        self.assertEqual(G.fmod(7, 5.5), 1.5)
        self.assertTrue(math.isnan(G.fmod(1.0, 0.0)))
        self.assertEqual(G.fposmod(-1.0, 1.5), 0.5)
        self.assertEqual(G.posmod(-1, 3), 2)
        self.assertEqual(G.posmod(7, -3), -2)         # src posmod: C remainder then adjust
        self.assertEqual(G.wrap(4, 5, 10), 9)
        self.assertIs(type(G.wrap(4, 5, 10)), int)
        self.assertEqual(G.wrap(7, 5, 10), 7)
        self.assertEqual(G.wrap(10.5, 5, 10), 5.5)
        self.assertEqual(G.wrapi(-6, -5, -1), -2)      # doc: wrapi
        self.assertEqual(G.wrapi(5, 0, 3), 2)
        self.assertEqual(G.wrapi(3, 0, 3), 0)
        self.assertAlmostEqual(G.wrapf(10.5, 5.0, 10.0), 5.5)
        self.assertEqual(G.wrapf(10.0, 5.0, 10.0), 5.0)
        self.assertEqual(G.snapped(100, 32), 96)
        self.assertIs(type(G.snapped(100, 32)), int)
        self.assertAlmostEqual(G.snapped(3.14159, 0.01), 3.14)
        self.assertEqual(G.snappedf(32.0, 2.5), 32.5)
        self.assertAlmostEqual(G.snappedf(3.14159, 0.01), 3.14)
        self.assertEqual(G.snappedi(53, 16), 48)
        self.assertEqual(G.snappedi(4096, 100), 4100)
        self.assertEqual(G.step_decimals(5), 0)
        self.assertEqual(G.step_decimals(1.0005), 4)
        self.assertEqual(G.step_decimals(0.000000005), 9)
        self.assertEqual(G.nearest_po2(3), 4)
        self.assertEqual(G.nearest_po2(4), 4)
        self.assertEqual(G.nearest_po2(5), 8)
        self.assertEqual(G.nearest_po2(0), 0)
        self.assertEqual(G.nearest_po2(-1), 0)
        for v, want in zip(range(-3, 7), (3.0, 2.0, 1.0, 0.0, 1.0, 2.0, 3.0, 2.0, 1.0, 0.0)):
            self.assertEqual(G.pingpong(float(v), 3.0), want, v)      # doc: pingpong table
        self.assertEqual(G.pingpong(1.0, 0.0), 0.0)

    def test_ease(self):  # hand from src Math::ease
        self.assertEqual(G.ease(0.25, 2.0), 0.0625)
        self.assertEqual(G.ease(0.0, 3.0), 0.0)
        self.assertEqual(G.ease(1.0, 3.0), 1.0)
        self.assertEqual(G.ease(0.5, 0.0), 0.0)                      # curve 0 is "constant"
        self.assertAlmostEqual(G.ease(0.25, 0.5), 1.0 - math.pow(0.75, 2.0))
        self.assertEqual(G.ease(0.25, -2.0), 0.125)                  # hand: x < 0.5: pow(x * 2, 2) * 0.5
        self.assertEqual(G.ease(2.0, 2.0), 1.0)                      # clamped to [0, 1]

    def test_approx(self):
        self.assertTrue(G.is_equal_approx(0.1 + 0.2, 0.3))
        self.assertFalse(G.is_equal_approx(1.0, 1.001))
        self.assertTrue(G.is_zero_approx(0.000001))
        self.assertFalse(G.is_zero_approx(0.001))
        self.assertTrue(G.is_nan(float("nan")))
        self.assertTrue(G.is_inf(-math.inf))
        self.assertTrue(G.is_finite(1.0))
        self.assertFalse(G.is_finite(math.inf))
        self.assertAlmostEqual(G.linear_to_db(0.5), -6.0206, places=3)
        self.assertAlmostEqual(G.db_to_linear(-6.0206), 0.5, places=4)

    def test_is_same(self):  # doc: is_same (Array is a reference type)
        a = []
        b = []
        self.assertTrue(G.is_same(a, a))
        self.assertFalse(G.is_same(a, b))
        self.assertTrue(G.is_same(1, 1))
        self.assertFalse(G.is_same(1, 1.0))
        self.assertTrue(G.is_same(float("nan"), float("nan")))
        self.assertTrue(G.is_same("a", "a"))


class TestTypeFunctions(unittest.TestCase):
    def test_typeof_and_names(self):  # doc: type_string
        self.assertEqual(G.typeof(1), 2)
        self.assertEqual(G.type_string(core.TYPE_INT), "int")
        self.assertEqual(G.type_string(core.TYPE_STRING), "String")
        with self.assertRaises(GDError):                             # src: ERR_FAIL_INDEX_V_MSG (an engine error)
            G.type_string(40)

    def test_str_and_convert(self):  # doc: str, type_convert
        self.assertEqual(G.str(1, "a", 2.5, None), "1a2.5<null>")
        self.assertEqual(len(G.str([10, 20, 30])), 12)
        with self.assertRaises(GDError):
            G.str()
        self.assertEqual(G.type_convert("Hi!", core.TYPE_INT), 0)
        self.assertEqual(G.type_convert("123", core.TYPE_INT), 123)
        self.assertEqual(G.type_convert(123.4, core.TYPE_INT), 123)
        self.assertIsNone(G.type_convert("Hi!", core.TYPE_NIL))
        self.assertEqual(G.type_convert(5, core.TYPE_FLOAT), 5.0)
        self.assertEqual(G.type_convert(5, core.TYPE_STRING), "5")
        self.assertEqual(G.convert("3.5", core.TYPE_FLOAT), 3.5)
        self.assertEqual(G.type_convert(0, core.TYPE_BOOL), False)

    def test_len_char_ord(self):  # src gdscript_utility_functions
        self.assertEqual(G.len("abc"), 3)
        self.assertEqual(G.len([1, 2]), 2)
        self.assertEqual(G.len({"a": 1}), 1)
        with self.assertRaises(GDError) as c:
            G.len(5)
        self.assertEqual(str(c.exception), "Value of type 'int' can't provide a length.")
        self.assertEqual(G.char(65), "A")
        self.assertEqual(G.ord("A"), 65)
        with self.assertRaises(GDError):
            G.char(0)
        with self.assertRaises(GDError):
            G.ord("ab")

    def test_range(self):  # src: range(); lazy variant for loops
        self.assertEqual(list(G.range(3)), [0, 1, 2])
        self.assertEqual(list(G.range(2, 5)), [2, 3, 4])
        self.assertEqual(list(G.range(10, 0, -3)), [10, 7, 4, 1])
        self.assertEqual(list(G.range(5, 2)), [])
        self.assertEqual(list(G.range(0, 5, -1)), [])
        self.assertEqual(list(G.gd_range(1, 8, 3)), [1, 4, 7])
        self.assertEqual(len(G.gd_range(1_000_000)), 1_000_000)
        with self.assertRaises(GDError) as c:
            G.gd_range(0, 5, 0)
        self.assertEqual(str(c.exception), "Step argument is 0!")
        with self.assertRaises(GDError):
            G.gd_range(1.5)
        with self.assertRaises(GDError):
            G.gd_range()

    def test_error_string(self):  # doc: error_string
        self.assertEqual(G.error_string(G.OK), "OK")
        self.assertEqual(G.error_string(G.ERR_BUSY), "Busy")
        self.assertEqual(G.error_string(G.ERR_OUT_OF_MEMORY), "Out of memory")
        self.assertEqual(G.error_string(999), "(invalid error code)")

    def test_constants(self):
        self.assertEqual(G.PI, math.pi)
        self.assertEqual(G.TAU, math.tau)
        self.assertEqual(G.INF, math.inf)
        self.assertTrue(math.isnan(G.NAN))
        self.assertEqual(G.KEY_ESCAPE, 4194305)
        self.assertEqual(G.OK, 0)
        self.assertEqual(G.TYPE_FLOAT, 3)
        self.assertEqual(G.MOUSE_BUTTON_LEFT, 1)
        self.assertIn("Key", G.ENUMS)
        self.assertIn("KEY_A", G.ENUMS["Key"])

    def test_instance_helpers(self):
        class Obj:
            freed = False

            def _gd_is_valid(self):
                return not self.freed
        o = Obj()
        self.assertTrue(G.is_instance_valid(o))
        w = G.weakref(o)
        self.assertIs(w.get_ref(), o)
        o.freed = True
        self.assertFalse(G.is_instance_valid(o))
        self.assertIsNone(w.get_ref())
        self.assertFalse(G.is_instance_valid(None))
        self.assertFalse(G.is_instance_valid(5))
        self.assertTrue(G.is_instance_of(5, core.TYPE_INT))
        self.assertFalse(G.is_instance_of(5, core.TYPE_FLOAT))
        self.assertTrue(G.is_instance_of(Obj(), Obj))
        self.assertEqual(G.rid_from_int64(7).get_id(), 7)
        self.assertTrue(G.rid_from_int64(7) == G.rid_from_int64(7))

    def test_load_hook(self):
        with self.assertRaises(GDError):
            G.load("res://x.tres")
        G.resource_loader = lambda p: ("loaded", p)
        try:
            self.assertEqual(G.load("res://x"), ("loaded", "res://x"))
            self.assertEqual(G.preload("res://y"), ("loaded", "res://y"))
        finally:
            G.resource_loader = None


class TestPrintAndAssert(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.err = io.StringIO()
        config.out = self.out
        config.err = self.err

    def tearDown(self):
        config.out = None
        config.err = None
        config.strict = True

    def test_print_family(self):  # src: print joins without separator, prints with a space, printt with a tab
        G.print("a", 1, 2.5, None, True)
        G.prints("a", 1)
        G.printt("a", 1)
        G.printraw("x", "y")
        G.print_rich("[b]bold[/b] [color=red]red[/color]")
        self.assertEqual(self.out.getvalue(), "a12.5<null>true\na 1\na\t1\nxybold red\n")
        G.printerr("bad")
        self.assertEqual(self.err.getvalue(), "bad\n")

    def test_push_error_warning(self):
        config.strict = True
        with self.assertRaises(GDError):
            G.push_error("boom", 1)
        config.strict = False
        G.push_error("soft")
        G.push_warning("careful")
        self.assertIn("ERROR: soft", self.err.getvalue())
        self.assertIn("WARNING: careful", self.err.getvalue())

    def test_assert(self):
        G.GLOBALS["assert"](True)
        with self.assertRaises(GDAssertError):
            G.GLOBALS["assert"](False, "nope")

    def test_posmod_zero_is_engine_error(self):  # src posmod: ERR_FAIL_COND_V_MSG(p_y == 0, 0, ...)
        config.strict = False
        self.assertEqual(G.posmod(1, 0), 0)


class TestCoverage(unittest.TestCase):
    """Every function of @GlobalScope.xml and @GDScript.xml exists in gdrt.globals or is listed in UNIMPLEMENTED.md."""

    def test_all_functions(self):
        base = os.path.join(HERE, "..", "data", "xml_src")
        names = []
        for fname in ("doc__classes__@GlobalScope.xml", "modules__gdscript__doc_classes__@GDScript.xml"):
            root = ET.parse(os.path.join(base, fname)).getroot()
            names += [m.get("name") for m in root.find("methods")]
        with open(os.path.join(HERE, "..", "gdrt", "UNIMPLEMENTED.md")) as f:
            md = f.read()
        section = md.split("## core/string/rand/globals", 1)[1].split("\n## ", 1)[0]
        listed = set(re.findall(r"`([a-z_0-9A-Z]+)`", section))
        missing = []
        stubs = []
        for n in names:
            if n not in G.GLOBALS:
                missing.append(n)
            elif getattr(G.GLOBALS[n], "__name__", "") == n and n in ("var_to_bytes", "var_to_bytes_with_objects", "bytes_to_var",
                                                                       "bytes_to_var_with_objects", "instance_from_id",
                                                                       "is_instance_id_valid", "inst_to_dict", "dict_to_inst"):
                stubs.append(n)
                if n not in listed:
                    missing.append(n + " (stub without a UNIMPLEMENTED entry)")
        self.assertEqual(missing, [])
        self.assertTrue(stubs)  # the table above must not silently become empty

    def test_constants_cover_enum_values(self):
        base = os.path.join(HERE, "..", "data", "xml_src")
        root = ET.parse(os.path.join(base, "doc__classes__@GlobalScope.xml")).getroot()
        bad = [c.get("name") for c in root.iter("constant") if getattr(G, c.get("name"), None) != int(c.get("value"))]
        self.assertEqual(bad, [])


try:
    import gdrt.vec  # noqa: F401
    HAVE_VEC = True
except ImportError:
    HAVE_VEC = False


@unittest.skipUnless(HAVE_VEC, "gdrt.vec not available")
class TestWithVectors(unittest.TestCase):
    def test_vector_math_functions(self):  # doc: abs, sign, snapped, type_convert on vectors
        from gdrt.vec import Vector2, Vector3, Vector2i, Vector3i
        self.assertEqual(G.abs(Vector2(-3.5, -4)), Vector2(3.5, 4))
        self.assertEqual(G.abs(Vector2i(-5, -6)), Vector2i(5, 6))
        self.assertEqual(G.abs(Vector3(-7, 8.5, -3.8)), Vector3(7, 8.5, 3.8))
        self.assertEqual(G.abs(Vector3i(-7, -8, -9)), Vector3i(7, 8, 9))
        self.assertEqual(G.sign(Vector3(-6.0, 0.0, 6.0)), Vector3(-1, 0, 1))
        self.assertEqual(G.snapped(Vector2(34, 70), Vector2(8, 8)), Vector2(32, 72))
        self.assertEqual(G.type_convert(5, core.TYPE_VECTOR2), Vector2(0, 0))
        self.assertEqual(G.floor(Vector2(1.5, -1.5)), Vector2(1, -2))
        self.assertEqual(G.lerp(Vector2(0, 0), Vector2(10, 20), 0.5), Vector2(5, 10))
        self.assertEqual(G.is_same(Vector2(0, 0), Vector2(0, 0)), True)
        self.assertEqual(G.is_same(Vector2(0, 0), Vector2(1, 1)), False)


if __name__ == "__main__":
    unittest.main()

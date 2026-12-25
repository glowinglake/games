"""Tests of gdrt.color.Color.

Expected values: Godot 4.8 class reference examples (gdrt_docexamples), color.cpp/color.h formulas (named in comments), and
hand derivation. OKHSL values are the published reference values of Bjorn Ottosson's implementation (sRGB red).
Run: python3 -m unittest discover -s tools/check/tests -p 'test_gdrt_color.py'
"""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

import gdrt_docexamples as docs  # noqa: E402
import gdrt_xmlwalk as xw  # noqa: E402
from gdrt.color import Color  # noqa: E402
from gdrt.errors import GDError  # noqa: E402

# Documented outputs that disagree with the 4.8 source (verified by reading color.cpp): the examples were written for the
# truncating implementation of Godot 3 (`(uint8_t)(g * 255)`); 4.x rounds (`Math::round`), so 127.5 -> 128 -> 0x80, not 0x7F.
DOC_ERRORS = {
    ("Color", "color.to_argb32()"),
    ("Color", "color.to_argb64()"),
    ("Color", "color.to_rgba32()"),
    ("Color", "color.to_rgba64()"),
}


class Base(unittest.TestCase):
    def near(self, c, *expected, tol=1e-6):
        got = [c.r, c.g, c.b, c.a]
        for g, e in zip(got, expected):
            self.assertAlmostEqual(g, e, delta=tol, msg=f"{c} vs {expected}")

    def err(self, fn, *args, text=None):
        with self.assertRaises(GDError) as cm:
            fn(*args)
        if text:
            self.assertIn(text, str(cm.exception))


class TestXmlAndDocs(unittest.TestCase):
    def test_walk(self):
        bad, total = [], 0
        for kind, desc, err in xw.walk("Color"):
            total += 1
            if err:
                bad.append(f"{kind} {desc}: {err}")
        self.assertGreater(total, 200)  # 148 constants, members, methods, constructors, operators
        self.assertEqual(bad, [])

    def test_documented_outputs(self):
        checked, mism, skipped = docs.run(("Color",))
        self.assertGreaterEqual(checked, 6)
        self.assertEqual([m for m in mism if (m[0], m[1]) not in DOC_ERRORS], [])

    def test_all_named_colors_in_xml(self):
        import gdapi
        names = [n for n in gdapi.load().builtins["Color"].constants]
        self.assertGreaterEqual(len(names), 140)
        for n in names:
            self.assertIsInstance(getattr(Color, n), Color, n)


class TestConstruction(Base):
    def test_constructors(self):
        self.near(Color(), 0, 0, 0, 1)  # color.h: default alpha is 1
        self.near(Color(1, 0.5, 0.25), 1, 0.5, 0.25, 1)
        self.near(Color(1, 0.5, 0.25, 0.1), 1, 0.5, 0.25, 0.1)
        self.near(Color(Color.RED, 0.5), 1, 0, 0, 0.5)
        self.near(Color(Color.RED), 1, 0, 0, 1)
        self.near(Color("red"), 1, 0, 0, 1)
        self.near(Color("#00ff00", 0.25), 0, 1, 0, 0.25)
        self.assertIs(type(Color(1, 0, 0).r), float)
        self.err(Color, 1, "a", 3)
        self.err(Color, 1, 2)

    def test_html(self):
        self.near(Color.html("#ff8000"), 1, 128 / 255, 0, 1)
        self.near(Color.html("ff8000"), 1, 128 / 255, 0, 1)  # '#' optional
        self.near(Color.html("#f80"), 1, 136 / 255, 0, 1)  # 3 digits: x / 15
        self.near(Color.html("#f808"), 1, 136 / 255, 0, 8 * 17 / 255)  # 4 digits with alpha
        self.near(Color.html("#11223344"), 17 / 255, 34 / 255, 51 / 255, 68 / 255)
        self.near(Color.html(""), 0, 0, 0, 1)
        self.err(Color.html, "#ff", text="Invalid color code: #ff.")
        self.err(Color.html, "#gg0000", text="Invalid color code")
        self.assertTrue(Color.html_is_valid("#abc"))
        self.assertTrue(Color.html_is_valid("AABBCCDD"))
        self.assertFalse(Color.html_is_valid("#abcde"))
        self.assertFalse(Color.html_is_valid("#xyz"))
        self.assertFalse(Color.html_is_valid(""))

    def test_names(self):
        self.near(Color("dark_red"), 139 / 255, 0, 0, 1)
        self.near(Color("Dark Red"), 139 / 255, 0, 0, 1)  # spaces, '-', '_', ''' and '.' are ignored, case insensitive
        self.near(Color("DARK-RED"), 139 / 255, 0, 0, 1)
        self.err(Color, "not a colour", text="Invalid color name")
        self.near(Color.from_string("garbage", Color.BLUE), 0, 0, 1, 1)
        self.near(Color.from_string("#102030", Color.BLUE), 16 / 255, 32 / 255, 48 / 255, 1)
        self.near(Color.TRANSPARENT, 1, 1, 1, 0)  # color_names.inc: 0xFFFFFF00
        self.near(Color.REBECCA_PURPLE, 102 / 255, 51 / 255, 153 / 255, 1)

    def test_hex_ints(self):
        self.near(Color.hex(0xFF8000FF), 1, 128 / 255, 0, 1)
        self.near(Color.hex64(0xFFFF8000000000FF), 1, 0x8000 / 65535, 0, 0xFF / 65535)
        self.near(Color.from_rgba8(255, 128, 0), 1, 128 / 255, 0, 1)
        self.near(Color.from_rgba8(255, 128, 0, 0), 1, 128 / 255, 0, 0)
        # rgbe: r = 256 * 2^(24 - 24)
        self.near(Color.from_rgbe9995(256 | (24 << 27)), 256, 0, 0, 1)


class TestOutputs(Base):
    def test_text(self):
        self.assertEqual(str(Color(1, 0.5, 0.25, 1)), "(1.0, 0.5, 0.25, 1.0)")
        self.assertEqual(str(Color(0.12345678, 0, 0, 0.99999)), "(0.1235, 0.0, 0.0, 1.0)")  # String::num(x, 4)
        self.assertEqual(Color(1, 0.5, 0.2).to_html(False), "ff8033")  # round(127.5) = 128 = 0x80 (color.cpp _append_hex)
        self.assertEqual(Color(1, 0.5, 0.2).to_html(), "ff8033ff")
        self.assertEqual(Color.RED.to_html(), "ff0000ff")
        self.assertEqual(Color(2, -1, 0.5).to_html(False), "ff0080")  # clamped to 0..255
        self.assertEqual(Color(1, 0, 0).var_str(), "Color(1, 0, 0, 1)")

    def test_packing(self):
        c = Color.html("#11223344")
        self.assertEqual(hex(c.to_rgba32()), "0x11223344")
        self.assertEqual(hex(c.to_argb32()), "0x44112233")
        self.assertEqual(hex(c.to_abgr32()), "0x44332211")
        self.assertEqual(hex(c.to_rgba64()), "0x1111222233334444")
        self.assertEqual(hex(c.to_argb64()), "0x4444111122223333")
        self.assertEqual(hex(c.to_abgr64()), "0x4444333322221111")
        self.assertEqual(Color.WHITE.to_rgba64(), -1)  # int64 view of 0xFFFFFFFFFFFFFFFF
        self.assertEqual(Color.WHITE.to_rgba32(), 0xFFFFFFFF)
        self.assertEqual(Color(1, 0.5, 0.2).to_abgr64(), -225178692812801)  # value printed by the 4.8 docs

    def test_8bit_members(self):
        c = Color(1, 0.5, 0.2, 0.0)
        self.assertEqual((c.r8, c.g8, c.b8, c.a8), (255, 128, 51, 0))
        self.near(c._with("r8", 128), 128 / 255, 0.5, 0.2, 0.0)
        self.near(c._with("g8", 300), 1, 1, 0.2, 0.0)  # clamped (color.h set_g8)
        self.assertIs(type(c.r8), int)


class TestMath(Base):
    def test_operators(self):
        a, b = Color(0.5, 0.5, 0.5, 1), Color(0.25, 0.5, 1, 0.5)
        self.near(a + b, 0.75, 1, 1.5, 1.5)
        self.near(a - b, 0.25, 0, -0.5, 0.5)
        self.near(a * b, 0.125, 0.25, 0.5, 0.5)
        self.near(a / b, 2, 1, 0.5, 2)
        self.near(a * 2, 1, 1, 1, 2)
        self.near(a / 2, 0.25, 0.25, 0.25, 0.5)
        self.near(-a, 0.5, 0.5, 0.5, 0)  # color.h: 1 - c (alpha included)
        self.near(a / Color(0, 1, 1, 1), math.inf, 0.5, 0.5, 1)
        self.near(a / 0.0, math.inf, math.inf, math.inf, math.inf)
        self.assertTrue(a == Color(0.5, 0.5, 0.5, 1.0))
        self.assertTrue(a != b)
        self.assertEqual((a[0], a[3]), (0.5, 1.0))
        self.err(lambda: a[4])
        self.err(lambda: a + 1)
        self.err(lambda: a < b)  # Color has no `<` operator in Variant
        self.assertFalse(Color())  # Variant zero is Color() = opaque black
        self.assertTrue(Color.WHITE)

    def test_blending(self):
        self.near(Color(1, 0, 0, 1).blend(Color(0, 0, 1, 0.5)), 0.5, 0, 0.5, 1)  # color.h blend: "over" operator
        self.near(Color(1, 0, 0, 0).blend(Color(0, 0, 1, 0)), 0, 0, 0, 0)
        self.near(Color(0.2, 0.4, 0.6, 0.8).lerp(Color(1, 1, 1, 0), 0.5), 0.6, 0.7, 0.8, 0.4)
        self.near(Color(0.5, 0.5, 0.5, 0.5).darkened(0.5), 0.25, 0.25, 0.25, 0.5)  # alpha unchanged
        self.near(Color(0.5, 0.5, 0.5, 0.5).lightened(0.5), 0.75, 0.75, 0.75, 0.5)
        self.near(Color(0.2, 0.4, 0.6, 0.8).inverted(), 0.8, 0.6, 0.4, 0.8)
        self.near(Color(2, -1, 0.5, 3).clamp(), 1, 0, 0.5, 1)
        self.near(Color(2, -1, 0.5, 3).clamp(Color(0, 0, 0, 0), Color(0.5, 0.5, 0.5, 0.5)), 0.5, 0, 0.5, 0.5)
        self.assertAlmostEqual(Color.WHITE.get_luminance(), 1.0, places=6)
        self.assertAlmostEqual(Color(1, 0, 0).get_luminance(), 0.2126, places=6)
        self.assertTrue(Color(0.1, 0.2, 0.3).is_equal_approx(Color(0.1000001, 0.2, 0.3)))

    def test_srgb_linear(self):
        self.near(Color(0.5, 0.5, 0.5, 0.3).srgb_to_linear(), 0.21404114, 0.21404114, 0.21404114, 0.3, tol=1e-6)
        self.near(Color(0.2140411, 0, 1, 1).linear_to_srgb(), 0.5, 0, 1, 1, tol=1e-6)
        self.near(Color(0.02, 0.02, 0.02).srgb_to_linear(), 0.02 / 12.92, 0.02 / 12.92, 0.02 / 12.92, 1)  # linear toe
        self.near(Color(0.001, 0, 0).linear_to_srgb(), 0.01292, 0, 0, 1)

    def test_hsv(self):
        self.near(Color.from_hsv(0, 1, 1), 1, 0, 0, 1)
        self.near(Color.from_hsv(1 / 3, 1, 1), 0, 1, 0, 1)
        self.near(Color.from_hsv(2 / 3, 1, 1), 0, 0, 1, 1)
        self.near(Color.from_hsv(0.5, 0.5, 1.0, 0.2), 0.5, 1, 1, 0.2)
        self.near(Color.from_hsv(0.3, 0, 0.7), 0.7, 0.7, 0.7, 1)
        c = Color(0.2, 0.6, 0.4)
        self.assertAlmostEqual(c.h, 0.4166666666666667, places=9)  # (2 + (b - r) / delta) / 6
        self.assertAlmostEqual(c.s, 0.6666666666666667, places=9)
        self.assertAlmostEqual(c.v, 0.6, places=9)
        for r, g, b in ((0.9, 0.1, 0.3), (0.0, 0.5, 1.0), (0.3, 0.3, 0.3), (0.2, 0.8, 0.8)):
            c = Color(r, g, b, 0.5)
            self.near(Color.from_hsv(c.h, c.s, c.v, 0.5), r, g, b, 0.5, tol=1e-9)
        self.near(Color.RED._with("h", 1 / 3), 0, 1, 0, 1)
        self.near(Color.RED._with("s", 0.0), 1, 1, 1, 1)
        self.near(Color.RED._with("v", 0.5), 0.5, 0, 0, 1)

    def test_ok_hsl(self):
        red = Color.RED
        # published OKHSL of sRGB red: h = 29.23 deg, s = 1, l = 0.568 (Ottosson, bottosson.github.io/posts/colorpicker)
        self.assertAlmostEqual(red.ok_hsl_h, 29.234 / 360, places=3)
        self.assertAlmostEqual(red.ok_hsl_s, 1.0, places=3)
        self.assertAlmostEqual(red.ok_hsl_l, 0.568, places=3)
        self.assertEqual((Color.BLACK.ok_hsl_h, Color.BLACK.ok_hsl_s, Color.BLACK.ok_hsl_l), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(Color.WHITE.ok_hsl_l, 1.0, places=4)
        self.assertAlmostEqual(Color(0.5, 0.5, 0.5).ok_hsl_s, 0.0, places=3)
        for r, g, b in ((0.2, 0.7, 0.3), (0.9, 0.1, 0.4), (0.1, 0.3, 0.9), (0.6, 0.55, 0.1), (0.5, 0.2, 0.2)):
            c = Color(r, g, b, 0.7)
            back = Color.from_ok_hsl(c.ok_hsl_h, c.ok_hsl_s, c.ok_hsl_l, 0.7)
            self.near(back, r, g, b, 0.7, tol=2e-4)
        self.near(Color.from_ok_hsl(0.3, 0.5, 1.0), 1, 1, 1, 1)
        self.near(Color.from_ok_hsl(0.3, 0.5, 0.0), 0, 0, 0, 1)
        self.near(Color.RED._with("ok_hsl_l", 0.3), *self._set_l(0.3), tol=1e-6)

    @staticmethod
    def _set_l(l):
        c = Color.RED
        d = Color.from_ok_hsl(c.ok_hsl_h, c.ok_hsl_s, l, 1.0)
        return d.r, d.g, d.b, d.a

    def test_member_set_errors(self):
        self.near(Color.RED._with("a", 0.5), 1, 0, 0, 0.5)
        self.near(Color.RED._setitem(1, 0.25), 1, 0.25, 0, 1)
        self.err(Color.RED._with, "q", 1)
        self.err(Color.RED._with, "r", "x")


if __name__ == "__main__":
    unittest.main()

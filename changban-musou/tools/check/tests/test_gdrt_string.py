"""Tests for gdrt.string. Expected values come from the Godot 4.8 class reference (doc__classes__String.xml code
examples, quoted as `doc:`), from the C++ source in data/src_ref (`src:` + function), or from hand derivation (`hand:`)."""
import os
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import core, string as S  # noqa: E402
from gdrt.errors import GDError  # noqa: E402
from gdrt.string import scall, format_op, STRING_METHODS, STRING_STATICS, StringName, NodePath  # noqa: E402


def have_containers():
    try:
        import gdrt.containers  # noqa: F401
        return True
    except ImportError:
        return False


def lst(x):
    return list(x)


class TestStringDocs(unittest.TestCase):
    def test_bigrams(self):  # doc: bigrams
        self.assertEqual(lst(scall("Get up!", "bigrams")), ["Ge", "et", "t ", " u", "up", "p!"])

    def test_chr(self):  # doc: chr
        self.assertEqual(STRING_STATICS["chr"](65), "A")
        self.assertEqual(STRING_STATICS["chr"](129302), "\U0001F916")

    def test_capitalize(self):  # doc: capitalize
        self.assertEqual(scall("move_local_x", "capitalize"), "Move Local X")
        self.assertEqual(scall("sceneFile_path", "capitalize"), "Scene File Path")
        self.assertEqual(scall("2D, FPS, PNG", "capitalize"), "2d, Fps, Png")
        self.assertEqual(scall("example-name", "capitalize"), "Example Name")

    def test_case_conversions(self):  # doc: to_snake_case, to_kebab_case
        self.assertEqual(scall("Node2D", "to_snake_case"), "node_2d")
        self.assertEqual(scall("2nd place", "to_snake_case"), "2_nd_place")
        self.assertEqual(scall("Texture3DAssetFolder", "to_snake_case"), "texture_3d_asset_folder")
        self.assertEqual(scall("Node2D", "to_kebab_case"), "node-2d")
        self.assertEqual(scall("2nd place", "to_kebab_case"), "2-nd-place")
        self.assertEqual(scall("Texture3DAssetFolder", "to_kebab_case"), "texture-3d-asset-folder")
        # hand: camel/pascal follow src to_camel_case/to_pascal_case on the separated words
        self.assertEqual(scall("move_local_x", "to_camel_case"), "moveLocalX")
        self.assertEqual(scall("move_local_x", "to_pascal_case"), "MoveLocalX")

    def test_find_family(self):  # doc: find
        self.assertEqual(scall("Team", "find", "I"), -1)
        self.assertEqual(scall("Potato", "find", "t"), 2)
        self.assertEqual(scall("Potato", "find", "t", 3), 4)
        self.assertEqual(scall("Potato", "find", "t", 5), -1)
        # hand from src String::rfind: from=-1 means "last possible start"
        self.assertEqual(scall("Potato", "rfind", "t"), 4)
        self.assertEqual(scall("Potato", "rfind", "t", 3), 2)
        self.assertEqual(scall("Potato", "findn", "T"), 2)
        self.assertEqual(scall("Potato", "rfindn", "T"), 4)
        self.assertEqual(scall("abc", "find", ""), -1)  # src: empty `what` returns -1
        self.assertFalse(scall("abc", "contains", ""))
        self.assertTrue(scall("abc", "containsn", "B"))

    def test_format(self):  # doc: format
        v = scall("Waiting for {0} is a play by {1}, and {0} Engine is named after it.", "format", ["Godot", "Samuel Beckett"])
        self.assertEqual(v, "Waiting for Godot is a play by Samuel Beckett, and Godot Engine is named after it.")
        self.assertEqual(scall("User {id} is {name}.", "format", {"id": 42, "name": "Godot"}), "User 42 is Godot.")
        self.assertEqual(scall("User {} is {}.", "format", [42, "Godot"], "{}"), "User 42 is Godot.")
        self.assertEqual(scall("User {id} is {name}.", "format", [["id", 42], ["name", "Godot"]]), "User 42 is Godot.")
        self.assertEqual(scall("{0} {1}", "format", ["{1}", "x"]), "x x")
        self.assertEqual(scall("{0} {1}", "format", ["x", "{0}"]), "x {0}")
        self.assertEqual(scall("{a} {b}", "format", {"a": "{b}", "b": "c"}), "c c")
        self.assertEqual(scall("{a} {b}", "format", {"b": "c", "a": "{b}"}), "{b} c")

    def test_paths(self):  # doc: get_base_dir/get_basename/get_extension/get_file
        self.assertEqual(scall("/path/to/file.txt", "get_base_dir"), "/path/to")
        self.assertEqual(scall("/path/to/file.txt", "get_basename"), "/path/to/file")
        for s, ext in (("/path/to/file.txt", "txt"), ("cool.txt", "txt"), ("cool.font.tres", "tres"), (".pack1", "pack1"),
                       ("file.txt.", ""), ("file.txt..", ""), ("txt", ""), ("", "")):
            self.assertEqual(scall(s, "get_extension"), ext, s)
        self.assertEqual(scall("/path/to/icon.png", "get_file"), "icon.png")
        self.assertEqual(scall("./path/to///../file", "simplify_path"), "path/file")  # doc: simplify_path
        # hand from src: URL scheme / drive prefixes survive, '..' above the root is dropped for absolute paths
        self.assertEqual(scall("res://a/../b//c.gd", "simplify_path"), "res://b/c.gd")
        self.assertEqual(scall("/a/b/../..", "simplify_path"), "/")
        self.assertEqual(scall("a/b/../../..", "simplify_path"), "..")
        self.assertEqual(scall("a", "path_join", "b"), "a/b")
        self.assertEqual(scall("a/", "path_join", "b"), "a/b")
        self.assertEqual(scall("", "path_join", "b"), "b")

    def test_slices(self):  # doc: get_slice, get_slice_count
        self.assertEqual(scall("i/am/example/hi", "get_slice", "/", 2), "example")
        self.assertEqual(scall("i/am/example/string", "get_slice_count", "/"), 4)
        self.assertEqual(scall("i am example string", "get_slice_count", "/"), 1)
        self.assertEqual(scall("a,b,c", "get_slicec", ord(","), 1), "b")  # src get_slicec
        self.assertEqual(scall("abc", "get_slice", "/", 7), "abc")  # src: no splitter found returns the whole string

    def test_subsequence(self):  # doc: is_subsequence_of
        t = "Wow, incredible!"
        self.assertTrue(scall("inedible", "is_subsequence_of", t))
        self.assertTrue(scall("Word!", "is_subsequence_of", t))
        self.assertFalse(scall("Window", "is_subsequence_of", t))
        self.assertTrue(scall("", "is_subsequence_of", t))

    def test_validators(self):  # doc: is_valid_*
        for s, r in (("node_2d", True), ("TYPE_FLOAT", True), ("1st_method", False), ("MyMethod#2", False)):
            self.assertEqual(scall(s, "is_valid_ascii_identifier"), r, s)
            self.assertEqual(scall(s, "is_valid_identifier"), r, s)
        for s, r in (("1.7", True), ("24", True), ("7e3", True), ("Hello", False)):
            self.assertEqual(scall(s, "is_valid_float"), r, s)
        self.assertTrue(scall("A08E", "is_valid_hex_number"))
        self.assertTrue(scall("-AbCdEf", "is_valid_hex_number"))
        self.assertFalse(scall("2.5", "is_valid_hex_number"))
        self.assertTrue(scall("0xDEADC0DE", "is_valid_hex_number", True))
        for s, r in (("7", True), ("1.65", False), ("Hi", False), ("+3", True), ("-12", True)):
            self.assertEqual(scall(s, "is_valid_int"), r, s)
        for s, r in (("node_2d", True), ("1st_method", False), ("MyMethod#2", False), ("állóképesség", True),
                     ("выносливость", True), ("体力", True)):
            self.assertEqual(scall(s, "is_valid_unicode_identifier"), r, s)
        # doc: is_valid_filename / validate_filename
        self.assertTrue(scall("ok.txt", "is_valid_filename"))
        self.assertFalse(scall(" lead", "is_valid_filename"))
        self.assertFalse(scall("a/b", "is_valid_filename"))
        self.assertEqual(scall("a/b:c", "validate_filename"), "a_b_c")
        self.assertTrue(scall("#ff00aa", "is_valid_html_color"))
        self.assertFalse(scall("#ff00a", "is_valid_html_color"))

    def test_join_left_right(self):  # doc: join, left, right
        fruits = ["Apple", "Orange", "Pear", "Kiwi"]
        self.assertEqual(scall(", ", "join", fruits), "Apple, Orange, Pear, Kiwi")
        self.assertEqual(scall("---", "join", fruits), "Apple---Orange---Pear---Kiwi")
        self.assertEqual(scall("Hello World!", "left", 3), "Hel")
        self.assertEqual(scall("Hello World!", "left", -4), "Hello Wo")
        self.assertEqual(scall("Hello World!", "right", 3), "ld!")
        self.assertEqual(scall("Hello World!", "right", -4), "o World!")

    def test_num(self):  # doc: num
        num = STRING_STATICS["num"]
        self.assertEqual(num(3.141593), "3.141593")
        self.assertEqual(num(3.141593, 3), "3.142")
        self.assertEqual(num(3.14159300), "3.141593")
        self.assertEqual(num(42.129999, 5), "42.13")
        self.assertEqual(num(-0.0000012345432123454321), "-0.00000123454321")
        self.assertEqual(num(-10000.0000012345432123454321), "-10000.0000012345")
        self.assertEqual(num(float("nan")), "nan")
        self.assertEqual(num(float("-inf")), "-inf")
        self.assertEqual(STRING_STATICS["num_int64"](-255, 16), "-ff")
        self.assertEqual(STRING_STATICS["num_int64"](255, 16, True), "FF")
        self.assertEqual(STRING_STATICS["num_uint64"](-1, 16), "ffffffffffffffff")

    def test_similarity(self):  # doc: similarity (the result is a float32)
        self.assertEqual(scall("ABC123", "similarity", "ABC123"), 1.0)
        self.assertEqual(scall("ABC123", "similarity", "XYZ456"), 0.0)
        self.assertAlmostEqual(scall("ABC123", "similarity", "123ABC"), 0.8, places=6)
        self.assertAlmostEqual(scall("ABC123", "similarity", "abc123"), 0.4, places=6)
        self.assertEqual(scall("ABC123", "similarity", "123ABC"), core.f32(0.8))

    def test_split_family(self):  # doc: split, rsplit, split_floats
        self.assertEqual(lst(scall("One,Two,Three,Four", "split", ",", True, 2)), ["One", "Two", "Three,Four"])
        self.assertEqual(lst(scall("One,Two,Three,Four", "rsplit", ",", True, 1)), ["One,Two,Three", "Four"])
        self.assertEqual(lst(scall("a,b,,c", "split", ",")), ["a", "b", "", "c"])  # src String::split
        self.assertEqual(lst(scall("a,b,,c", "split", ",", False)), ["a", "b", "c"])
        self.assertEqual(lst(scall("abc", "split", "")), ["a", "b", "c"])
        self.assertEqual(lst(scall("", "split", ",")), [""])
        self.assertEqual(lst(scall("", "split", ",", False)), [])
        self.assertEqual(lst(scall("a,b,c,d", "rsplit", ",", True, 2)), ["a,b", "c", "d"])  # hand from src rsplit
        self.assertEqual(lst(scall("1,2,4.5", "split_floats", ",")), [1.0, 2.0, 4.5])
        self.assertEqual(lst(scall("1| ||4.5", "split_floats", "|")), [1.0, 0.0, 0.0, 4.5])
        # src String::split_floats: " " is a non-empty segment, so it stays (the class reference text says [1.0, 4.5]; source wins)
        self.assertEqual(lst(scall("1| ||4.5", "split_floats", "|", False)), [1.0, 0.0, 4.5])

    def test_to_float_to_int(self):  # doc: to_float, to_int, bin_to_int, hex_to_int
        self.assertEqual(scall("12.35", "to_float"), 12.35)
        self.assertEqual(scall("1.2.3", "to_float"), 1.2)
        self.assertEqual(scall("12xy3", "to_float"), 12.0)
        self.assertEqual(scall("1e3", "to_float"), 1000.0)
        self.assertEqual(scall("Hello!", "to_float"), 0.0)
        self.assertEqual(scall("123", "to_int"), 123)
        self.assertEqual(scall("x1y2z3", "to_int"), 123)
        self.assertEqual(scall("-1.2.3", "to_int"), -1)
        self.assertEqual(scall("Hello!", "to_int"), 0)
        self.assertEqual(scall("101", "bin_to_int"), 5)
        self.assertEqual(scall("0b101", "bin_to_int"), 5)
        self.assertEqual(scall("-0b10", "bin_to_int"), -2)
        self.assertEqual(scall("0xff", "hex_to_int"), 255)
        self.assertEqual(scall("ab", "hex_to_int"), 171)
        self.assertEqual(scall("-0x10", "hex_to_int"), -16)
        # src built_in_strtod: leading blanks and '+' are skipped, a lone '.' reads nothing
        self.assertEqual(scall("  +.5", "to_float"), 0.5)
        self.assertEqual(scall(".", "to_float"), 0.0)
        self.assertEqual(scall("1e", "to_float"), 1.0)

    def test_misc_doc_free(self):
        self.assertEqual(scall("  hi \n", "strip_edges"), "hi")
        self.assertEqual(scall("  hi ", "strip_edges", True, False), "hi ")
        self.assertEqual(scall("xxhixx", "lstrip", "x"), "hixx")
        self.assertEqual(scall("xxhixx", "rstrip", "x"), "xxhi")
        self.assertEqual(scall("prefix_x", "trim_prefix", "prefix_"), "x")
        self.assertEqual(scall("x.gd", "trim_suffix", ".gd"), "x")
        self.assertEqual(scall("ab", "repeat", 3), "ababab")
        self.assertEqual(scall("abc", "reverse"), "cba")
        self.assertEqual(scall("abc", "insert", 1, "XY"), "aXYbc")
        self.assertEqual(scall("abcdef", "erase", 1, 2), "adef")
        self.assertEqual(scall("a\nb\n\nc", "indent", "\t"), "\ta\n\tb\n\n\tc")
        self.assertEqual(scall("\t\ta\n\t\t\tb", "dedent"), "a\n\tb")
        self.assertEqual(scall("a.b.a", "replace", "a", "x"), "x.b.x")
        self.assertEqual(scall("aAa", "replacen", "A", "x"), "xxx")
        self.assertEqual(scall("a", "replace", "", "x"), "a")
        self.assertEqual(scall("a-b_c", "remove_chars", "-_"), "abc")
        self.assertEqual(scall("a.b", "replace_char", ord("."), ord("_")), "a_b")
        self.assertEqual(scall("12.5", "pad_zeros", 4), "0012.5")
        self.assertEqual(scall("1.5", "pad_decimals", 3), "1.500")
        self.assertEqual(scall("1.55555", "pad_decimals", 2), "1.55")  # src: pad_decimals truncates
        self.assertEqual(scall("abc", "pad_decimals", 0), "abc")
        self.assertEqual(scall("5", "lpad", 3, "0"), "005")
        self.assertEqual(scall("5", "rpad", 3, "*"), "5**")
        self.assertEqual(scall("abc", "substr", 1), "bc")
        self.assertEqual(scall("abc", "substr", 1, 1), "b")
        self.assertEqual(scall("abc", "substr", 5), "")
        self.assertEqual(scall("a<b>&", "xml_escape"), "a&lt;b&gt;&amp;")
        self.assertEqual(scall("a'b\"", "xml_escape", True), "a&apos;b&quot;")
        self.assertEqual(scall("&lt;&#65;&#x42;&amp;&foo;", "xml_unescape"), "<AB&&foo;")
        self.assertEqual(scall("a\nb\"c\\", "c_escape"), 'a\\nb\\"c\\\\')
        self.assertEqual(scall('a\\nb\\"c\\\\', "c_unescape"), 'a\nb"c\\')
        self.assertEqual(scall('a"b\n', "json_escape"), 'a\\"b\\n')
        self.assertEqual(scall("Godot Engine:docs", "uri_encode"), "Godot%20Engine%3Adocs")  # doc has a typo; src: upper hex
        self.assertEqual(scall("a%20b+c", "uri_decode"), "a b c")
        self.assertEqual(scall("abc", "unicode_at", 1), 98)
        self.assertEqual(scall("Hello", "hash"), 0 + core.hash_djb2("Hello"))
        self.assertEqual(core.hash_djb2(""), 5381)          # hand: djb2 start value
        self.assertEqual(core.hash_djb2("a"), 5381 * 33 + 97)
        self.assertEqual(scall("abc", "md5_text"), "900150983cd24fb0d6963f7d28e17f72")   # well-known md5("abc")
        self.assertEqual(scall("abc", "sha1_text"), "a9993e364706816aba3e25717850c26c9cd0d89d")
        self.assertEqual(scall("abc", "sha256_text"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertTrue(scall("hello.gd", "match", "*.gd"))
        self.assertFalse(scall("hello.gd", "match", "*.GD"))
        self.assertTrue(scall("hello.gd", "matchn", "*.GD"))
        self.assertFalse(scall("a.b", "match", "a?b"))  # src: '?' never matches '.'
        self.assertFalse(scall("", "match", "*"))        # doc: empty string never matches
        self.assertEqual(scall("a", "casecmp_to", "b"), -1)
        self.assertEqual(scall("b", "casecmp_to", "a"), 1)
        self.assertEqual(scall("a", "casecmp_to", "a"), 0)
        self.assertEqual(scall("a", "nocasecmp_to", "A"), 0)
        self.assertEqual(scall("abc", "casecmp_to", "ab"), 1)  # doc: longer is greater
        self.assertEqual(scall("img10", "naturalnocasecmp_to", "IMG2"), 1)  # doc: natural order 10 > 2
        self.assertEqual(scall("img2", "naturalcasecmp_to", "img10"), -1)
        self.assertEqual(scall("img2", "naturalcasecmp_to", "img2"), 0)
        self.assertEqual(scall("ABC", "to_lower"), "abc")
        self.assertEqual(scall("abc", "to_upper"), "ABC")
        self.assertEqual(scall("ab", "count", "a"), 1)
        self.assertEqual(scall("aaa", "count", "aa"), 1)  # src: non overlapping
        self.assertEqual(scall("aAa", "countn", "a"), 3)
        self.assertEqual(scall("a b", "strip_escapes"), "a b")
        self.assertEqual(scall("a\tb", "strip_escapes"), "ab")

    def test_humanize_size(self):  # src humanize_size: digits = 2 if size/div < 100, 1 if < 1024 else 0
        h = STRING_STATICS["humanize_size"]
        self.assertEqual(h(100), "100 B")
        self.assertEqual(h(1024), "1024 B")           # p_size > _div*1024 is false for exactly 1024
        self.assertEqual(h(1536), "1.50 KiB")
        self.assertEqual(h(150 * 1024 * 1024 + 1), "150.0 MiB")


class TestFormatOperator(unittest.TestCase):
    def test_basic(self):  # src String::sprintf, hand derived
        self.assertEqual(format_op("%d", 42), "42")
        self.assertEqual(format_op("%d", [42]), "42")
        self.assertEqual(format_op("%5.2f", 3.14159), " 3.14")
        self.assertEqual(format_op("%f", 1.5), "1.500000")
        self.assertEqual(format_op("%.3f", 2), "2.000")
        self.assertEqual(format_op("%05d", -42), "-0042")
        self.assertEqual(format_op("%+d", 5), "+5")
        self.assertEqual(format_op("%x", 255), "ff")
        self.assertEqual(format_op("%X", 255), "FF")
        self.assertEqual(format_op("%o", 8), "10")
        self.assertEqual(format_op("%c", 65), "A")
        self.assertEqual(format_op("%s", 1.0), "1.0")
        self.assertEqual(format_op("%s and %s", ["a", [1, 2]]), "a and [1, 2]")
        self.assertEqual(format_op("%10s|", "ab"), "        ab|")
        self.assertEqual(format_op("%-10s|", "ab"), "ab        |")
        self.assertEqual(format_op("100%%", []), "100%")
        self.assertEqual(format_op("%d", 3.9), "3")          # src: float truncated to int64
        self.assertEqual(format_op("%*d", [4, 7]), "   7")
        self.assertEqual(format_op("%2$s %1$s", ["a", "b"]), "b a")
        self.assertEqual(format_op("%ux", [-1]), "ffffffff")   # src: unsigned hex of a negative int32-range value
        self.assertEqual(format_op("%ux", [-1 << 40]), "ffffff0000000000")
        self.assertEqual(format_op("%.2f%%", 99.5), "99.50%")

    def test_doc_tables(self):  # doc: fposmod and posmod tables in @GlobalScope.xml
        from gdrt import globals as G
        want = ["-1.5           -0.0  |  0.0",
                "-1.0           -1.0  |  0.5",
                "-0.5           -0.5  |  1.0",
                " 0.0            0.0  |  0.0",
                " 0.5            0.5  |  0.5",
                " 1.0            1.0  |  1.0",
                " 1.5            0.0  |  0.0"]
        got = []
        for i in range(7):
            x = i * 0.5 - 1.5
            got.append(format_op("%4.1f           %4.1f  | %4.1f", [x, G.fmod(x, 1.5), G.fposmod(x, 1.5)]))
        self.assertEqual(got, want)
        want2 = ["-3        0  |  0", "-2       -2  |  1", "-1       -1  |  2", " 0        0  |  0",
                 " 1        1  |  1", " 2        2  |  2", " 3        0  |  0"]
        got2 = [format_op("%2d       %2d  | %2d", [i, core.imod(i, 3), G.posmod(i, 3)]) for i in range(-3, 4)]
        self.assertEqual(got2, want2)

    def test_vector_and_errors(self):
        self.assertEqual(format_op("%v", Vector2(1.5, -2.0)), "(1.500000, -2.000000)")   # src %v: num(abs) then pad_decimals(6)
        self.assertEqual(format_op("%.1v", Vector2(1.5, 2.0)), "(1.5, 2.0)")
        with self.assertRaises(GDError) as c:
            format_op("%d", "x")
        self.assertIn("a number is required", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%d %d", [1])
        self.assertIn("not enough arguments for format string", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%d", [1, 2])
        self.assertIn("not all arguments converted during string formatting", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%", [])
        self.assertIn("incomplete format", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%y", [1])
        self.assertIn("unsupported format character", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%c", [-1])
        self.assertIn("unsigned integer is lower than minimum", str(c.exception))
        with self.assertRaises(GDError) as c:
            format_op("%.1.2f", [1.0])
        self.assertIn("too many decimal points", str(c.exception))


class Vector2:  # the class NAME decides the Variant type in gdrt.core.typeof
    def __init__(self, x, y):
        self.x, self.y = x, y


class TestTypes(unittest.TestCase):
    def test_stringname_has_methods(self):
        sn = StringName("Hello")
        self.assertEqual(sn.length(), 5)
        self.assertEqual(sn.to_upper(), "HELLO")
        self.assertEqual(type(sn.to_upper()), str)
        self.assertEqual(sn, "Hello")
        self.assertEqual(core.typeof(sn), core.TYPE_STRING_NAME)

    def test_nodepath(self):  # src NodePath semantics, hand derived
        p = NodePath("Player/Sprite:position:x")
        self.assertEqual(p.get_name_count(), 2)
        self.assertEqual(p.get_name(0), "Player")
        self.assertEqual(p.get_name(1), "Sprite")
        self.assertEqual(p.get_subname_count(), 2)
        self.assertEqual(p.get_subname(1), "x")
        self.assertEqual(p.get_concatenated_names(), "Player/Sprite")
        self.assertEqual(p.get_concatenated_subnames(), "position:x")
        self.assertFalse(p.is_absolute())
        self.assertTrue(NodePath("/root/Main").is_absolute())
        self.assertEqual(core.typeof(p), core.TYPE_NODE_PATH)


class TestMethodCoverage(unittest.TestCase):
    """Every String / StringName / NodePath method of the class reference exists."""

    def _methods(self, fname):
        root = ET.parse(os.path.join(HERE, "..", "data", "xml_src", fname)).getroot()
        return [(m.get("name"), "static" in (m.get("qualifiers") or "")) for m in root.find("methods")]

    def test_string(self):
        miss = []
        for name, static in self._methods("doc__classes__String.xml"):
            table = STRING_STATICS if static else STRING_METHODS
            if name not in table:
                miss.append(name)
        self.assertEqual(miss, [])

    def test_stringname(self):
        miss = [n for n, st in self._methods("doc__classes__StringName.xml") if not hasattr(StringName("a"), n)]
        self.assertEqual(miss, [])

    def test_nodepath(self):
        miss = [n for n, st in self._methods("doc__classes__NodePath.xml") if not hasattr(NodePath("a"), n)]
        self.assertEqual(miss, [])


@unittest.skipUnless(have_containers(), "gdrt.containers is not written yet")
class TestWithContainers(unittest.TestCase):
    def test_returns_packed(self):
        r = scall("a,b", "split", ",")
        self.assertEqual(type(r).__name__, "PackedStringArray")
        self.assertEqual(type(scall("a", "to_utf8_buffer")).__name__, "PackedByteArray")
        self.assertEqual(list(scall("é", "to_utf8_buffer")), [0xC3, 0xA9])


if __name__ == "__main__":
    unittest.main()

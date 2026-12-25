"""Tests of gdrt.misc (JSON, Time, FileAccess, DirAccess, RegEx, Marshalls, HashingContext, ConfigFile).

Expected values come from the Godot class reference XML, the Godot C++ source (core/io/json.cpp, core/os/time.cpp,
core/io/config_file.cpp, thirdparty/grisu2), well-known constants (MD5/SHA of "abc", unix timestamps) or hand derivation
that is spelled out in the comments.
"""
import math
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import config
from gdrt import containers as C
from gdrt import misc as M
from gdrt.errors import GDError
from gdrt.containers import Array, Dictionary, PackedByteArray, PackedInt32Array, PackedStringArray, PackedFloat32Array
from gdrt.misc import JSON, FileAccess, DirAccess, Time, RegEx, Marshalls, HashingContext, ConfigFile


def _have(mod, name):
    try:
        m = __import__("gdrt." + mod, fromlist=["x"])
        return hasattr(m, name)
    except ImportError:
        return False


HAVE_VEC = _have("vec", "Vector2")
HAVE_CORE = _have("core", "to_str")


class NonStrict:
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


def parse(text):
    j = JSON()
    err = j.parse(text)
    return err, j.data, j.get_error_message(), j.get_error_line()


@unittest.skipUnless(HAVE_CORE, "needs gdrt.core")
class JsonParse(unittest.TestCase):
    def test_all_numbers_are_floats(self):
        # JSON class reference + json.cpp (r_token.value = double)
        v = JSON.parse_string('{"a": 1, "b": [2, 3.5], "c": {"d": -2.5e1}}')
        self.assertIs(type(v["a"]), float)
        self.assertEqual(v["a"], 1.0)
        self.assertEqual([type(x) for x in v["b"]], [float, float])
        self.assertEqual(v["c"]["d"], -25.0)
        self.assertIsInstance(v, Dictionary)
        self.assertIsInstance(v["b"], Array)

    def test_literals_and_strings(self):
        v = JSON.parse_string('[true, false, null, "x\\ny"]')
        self.assertEqual(list(v), [True, False, None, "x\ny"])

    def test_key_order_is_kept(self):
        v = JSON.parse_string('{"z": 1, "a": 2, "m": 3}')
        self.assertEqual(list(v.keys()), ["z", "a", "m"])

    def test_whitespace_and_trailing_commas(self):
        self.assertEqual(list(JSON.parse_string("  \n\t[ 1 ,\n 2 ]  ")), [1.0, 2.0])
        # json.cpp: a comma is consumed and then the closing bracket ends the container: trailing commas are accepted
        self.assertEqual(list(JSON.parse_string("[1,]")), [1.0])
        self.assertEqual(dict(JSON.parse_string('{"a":1,}')), {"a": 1.0})

    def test_numbers(self):
        self.assertEqual(JSON.parse_string("1e3"), 1000.0)
        self.assertEqual(JSON.parse_string("-1.5e2"), -150.0)
        self.assertEqual(JSON.parse_string("0.5"), 0.5)
        self.assertEqual(JSON.parse_string("01"), 1.0)                  # the engine's strtod accepts leading zeros
        self.assertEqual(JSON.parse_string("1e99999"), math.inf)        # what stringify writes for infinity
        self.assertEqual(JSON.parse_string("-1e99999"), -math.inf)
        z = JSON.parse_string("-0")
        self.assertEqual(z, 0.0)
        self.assertEqual(math.copysign(1.0, z), -1.0)
        self.assertEqual(JSON.parse_string("0.1"), 0.1)
        self.assertEqual(JSON.parse_string("123.456e-2"), 1.23456)      # 123456 / 10^5 * ... exact for <= 15 digits

    def test_escapes(self):
        self.assertEqual(JSON.parse_string('"\\u00e9"'), "é")
        self.assertEqual(JSON.parse_string('"\\ud83d\\ude00"'), "\U0001F600")      # surrogate pair
        self.assertEqual(JSON.parse_string('"a\\/b\\\\c\\"d"'), 'a/b\\c"d')
        self.assertEqual(JSON.parse_string('"\\b\\f\\r\\t"'), "\b\f\r\t")
        self.assertEqual(JSON.parse_string('"a\\u0000b"'), "ab")                   # String += 0 is a no-op

    def test_raw_newline_inside_string_is_accepted(self):
        self.assertEqual(JSON.parse_string('"a\nb"'), "a\nb")

    def test_error_messages_and_lines(self):
        # (text, message, line) from json.cpp; the line counter starts at 0
        cases = [
            ('{"a" 1}', "Expected ':'", 0),
            ("[1 2]", "Expected ','", 0),
            ('{"a":1} x', "Expected 'EOF'", 0),
            ("tru", "Expected 'true', 'false', or 'null', got 'tru'", 0),
            ('"abc', "Unterminated string", 0),
            ("@", "Unexpected character", 0),
            ('"\\q"', "Invalid escape sequence", 0),
            ("[1,", "Expected ']'", 0),
            ('{"a":', "Expected '}'", 0),
            ("", "Expected value, got 'EOF'", 0),
            # json.cpp quirk: the tk_name entries already contain quotes and vformat adds a second pair
            ('{"a": }', "Expected value, got ''}''", 0),
            ("[,1]", "Expected value, got '',''", 0),
            ('{1: 2}', "Expected key", 0),
            ('{"a" 1,\n"b"}', "Expected ':'", 0),
            ('{\n"a" 1}', "Expected ':'", 1),
            ('[\n\n1 2]', "Expected ','", 2),
            ('"\\u12G4"', "Malformed hex constant in string", 0),
            ('"\\ud83d"', "Invalid UTF-16 sequence in string, unpaired lead surrogate", 0),
            ('"\\udc00"', "Invalid UTF-16 sequence in string, unpaired trail surrogate", 0),
            ("1.5.2", "Expected 'EOF'", 0),
            (".5", "Unexpected character", 0),
            ("NaN", "Expected 'true', 'false', or 'null', got 'NaN'", 0),
        ]
        for text, msg, line in cases:
            err, data, m, ln = parse(text)
            self.assertEqual(err, C.ERR_PARSE_ERROR, text)
            self.assertEqual(m, msg, text)
            self.assertEqual(ln, line, text)

    def test_parse_string_failure_is_an_engine_error(self):
        with self.assertRaisesRegex(GDError, "Parse JSON failed. Error at line 0: Expected ':'"):
            JSON.parse_string('{"a" 1}')
        with NonStrict():
            self.assertIsNone(JSON.parse_string("{"))

    def test_instance_api(self):
        j = JSON()
        self.assertEqual(j.parse('{"a": 1}', True), 0)
        self.assertEqual(j.get_parsed_text(), '{"a": 1}')
        self.assertEqual(j.data["a"], 1.0)
        self.assertEqual(j.get_error_line(), 0)
        self.assertEqual(j.parse("]"), C.ERR_PARSE_ERROR)
        self.assertEqual(j.get_error_message(), "Expected value, got '']''")
        j.set_data(Array([1]))
        self.assertEqual(j.get_parsed_text(), "")
        self.assertEqual(list(j.get_data()), [1])

    def test_depth_limit(self):
        deep = "[" * 1200 + "]" * 1200
        err, _, msg, _ = parse(deep)
        self.assertEqual(msg, "JSON structure is too deep")
        self.assertEqual(err, 6)                                        # ERR_OUT_OF_MEMORY


@unittest.skipUnless(HAVE_CORE, "needs gdrt.core")
class JsonStringify(unittest.TestCase):
    def test_sorted_keys_by_default(self):
        d = Dictionary({"b": 1, "a": 2})
        self.assertEqual(JSON.stringify(d), '{"a":2,"b":1}')
        self.assertEqual(JSON.stringify(d, "", False), '{"b":1,"a":2}')

    def test_indent_layout(self):
        # json.cpp: colon is ": " with an indent, every element on its own line, closing bracket at the parent indent
        d = Dictionary({"a": Array([1, 2]), "e": Array(), "o": Dictionary()})
        self.assertEqual(JSON.stringify(d, "  "), '{\n  "a": [\n    1,\n    2\n  ],\n  "e": [],\n  "o": {}\n}')
        self.assertEqual(JSON.stringify(Array([1, Array([2])]), "\t"), "[\n\t1,\n\t[\n\t\t2\n\t]\n]")

    def test_scalars(self):
        self.assertEqual(JSON.stringify(None), "null")
        self.assertEqual(JSON.stringify(True), "true")
        self.assertEqual(JSON.stringify(False), "false")
        self.assertEqual(JSON.stringify(-7), "-7")
        self.assertEqual(JSON.stringify("a"), '"a"')
        self.assertEqual(JSON.stringify(Array()), "[]")
        self.assertEqual(JSON.stringify(Dictionary()), "{}")

    def test_float_formatting(self):
        # json.cpp: precision = max(1, 14 - floor(log10(|x|))), String::num strips trailing zeros but keeps one after the point
        self.assertEqual(JSON.stringify(0.0), "0.0")
        self.assertEqual(JSON.stringify(-0.0), "0.0")
        self.assertEqual(JSON.stringify(1.0), "1.0")
        self.assertEqual(JSON.stringify(1.5), "1.5")
        self.assertEqual(JSON.stringify(100.0), "100.0")
        self.assertEqual(JSON.stringify(0.1), "0.1")
        self.assertEqual(JSON.stringify(-2.5), "-2.5")
        self.assertEqual(JSON.stringify(123456.789), "123456.789")
        self.assertEqual(JSON.stringify(1.0 / 3.0), "0.333333333333333")      # %.15f
        self.assertEqual(JSON.stringify(2.0 / 3.0), "0.666666666666667")
        self.assertEqual(JSON.stringify(1e15), "1000000000000000.0")
        self.assertEqual(JSON.stringify(1e20), "100000000000000000000.0")
        self.assertEqual(JSON.stringify(0.000001), "0.000001")

    def test_float_non_finite(self):
        self.assertEqual(JSON.stringify(math.inf), "1e99999")
        self.assertEqual(JSON.stringify(-math.inf), "-1e99999")
        with NonStrict():
            self.assertEqual(JSON.stringify(math.nan), "null")

    def test_full_precision(self):
        # grisu2 format_buffer: fixed notation for -4 < n <= 15, else d.digitse+XX; ".0" appended when there is no '.' / 'e'
        f = lambda x: JSON.stringify(x, "", True, True)
        self.assertEqual(f(0.1), "0.1")
        self.assertEqual(f(100.0), "100.0")
        self.assertEqual(f(123456.789), "123456.789")
        self.assertEqual(f(1e14), "100000000000000.0")
        self.assertEqual(f(1e15), "1e+15")
        self.assertEqual(f(1e20), "1e+20")
        self.assertEqual(f(1.5e-7), "1.5e-07")
        self.assertEqual(f(0.0001), "0.0001")
        self.assertEqual(f(0.00001), "1e-05")
        self.assertEqual(f(0.1 + 0.2), "0.30000000000000004")

    def test_string_escapes(self):
        self.assertEqual(JSON.stringify('a"b\\c\nd\te\r\b\f\v'), '"a\\"b\\\\c\\nd\\te\\r\\b\\f\\v"')
        self.assertEqual(JSON.stringify("é/"), '"é/"')

    def test_non_string_keys_are_stringified(self):
        d = Dictionary()
        d[2] = "b"
        d[1] = "a"
        self.assertEqual(JSON.stringify(d), '{"1":"a","2":"b"}')           # sorted by Variant < : 1 before 2

    def test_packed_arrays(self):
        # json.cpp lists Int32/Int64/Float32/Float64/String packed arrays as JSON arrays; other types fall to the string branch
        self.assertEqual(JSON.stringify(PackedInt32Array([1, 2])), "[1,2]")
        self.assertEqual(JSON.stringify(PackedStringArray(["a"])), '["a"]')
        self.assertEqual(JSON.stringify(PackedFloat32Array([0.5])), "[0.5]")
        self.assertEqual(JSON.stringify(PackedByteArray([1, 2])), '"[1, 2]"')

    def test_circular_structure(self):
        a = Array()
        a.append(a)
        with self.assertRaisesRegex(GDError, "Converting circular structure to JSON"):
            JSON.stringify(a)
        d = Dictionary()
        d["self"] = d
        with self.assertRaisesRegex(GDError, "Converting circular structure to JSON"):
            JSON.stringify(d)

    @unittest.skipUnless(HAVE_VEC, "needs gdrt.vec")
    def test_other_types_become_strings(self):
        from gdrt.vec import Vector2
        self.assertEqual(JSON.stringify(Vector2(1, 2)), '"(1.0, 2.0)"')       # vector2.cpp: String::num_real(x, true)

    def test_roundtrip(self):
        d = Dictionary({"name": "Zhao Yun", "hp": 100.0, "moves": Array(["L1", "L2"]), "armor": False, "x": None})
        self.assertEqual(JSON.parse_string(JSON.stringify(d, "\t")), d)
        self.assertEqual(JSON.parse_string(JSON.stringify(d)), d)


class StrtodTests(unittest.TestCase):
    def test_values_and_end(self):
        v, end = M.strtod("12.5abc\0", 0)
        self.assertEqual((v, end), (12.5, 4))
        self.assertEqual(M.strtod("  -3\0", 0), (-3.0, 4))
        self.assertEqual(M.strtod("1e\0", 0), (1.0, 1))                 # "e" without digits is not part of the number
        self.assertEqual(M.strtod("x\0", 0), (0.0, 0))
        self.assertEqual(M.strtod("1e+2\0", 0), (100.0, 4))
        self.assertEqual(M.strtod("0.3\0", 0)[0], 0.3)                  # 3 / 10 is correctly rounded
        self.assertEqual(M.strtod(".5\0", 0), (0.5, 2))


class TimeTests(unittest.TestCase):
    def setUp(self):
        self.old = config.sim_time

    def tearDown(self):
        config.sim_time = self.old

    def test_datetime_dict_from_unix_time(self):
        d = Time.get_datetime_dict_from_unix_time(0)
        self.assertEqual(dict(d), {"year": 1970, "month": 1, "day": 1, "weekday": 4, "hour": 0, "minute": 0, "second": 0})
        self.assertEqual(list(d.keys()), ["year", "month", "day", "weekday", "hour", "minute", "second"])
        # 951782400 = 2000-01-01 (946684800) + 59 days = 2000-02-29, a Tuesday
        d = Time.get_datetime_dict_from_unix_time(951782400)
        self.assertEqual((d["year"], d["month"], d["day"], d["weekday"]), (2000, 2, 29, 2))
        d = Time.get_datetime_dict_from_unix_time(-1)
        self.assertEqual((d["year"], d["month"], d["day"], d["weekday"], d["hour"], d["minute"], d["second"]),
                         (1969, 12, 31, 3, 23, 59, 59))
        d = Time.get_datetime_dict_from_unix_time(1700000000)
        self.assertEqual((d["year"], d["month"], d["day"], d["weekday"], d["hour"], d["minute"], d["second"]),
                         (2023, 11, 14, 2, 22, 13, 20))

    def test_strings_from_unix_time(self):
        self.assertEqual(Time.get_datetime_string_from_unix_time(1700000000), "2023-11-14T22:13:20")
        self.assertEqual(Time.get_datetime_string_from_unix_time(1700000000, True), "2023-11-14 22:13:20")
        self.assertEqual(Time.get_date_string_from_unix_time(1700000000), "2023-11-14")
        self.assertEqual(Time.get_time_string_from_unix_time(1700000000), "22:13:20")
        self.assertEqual(Time.get_time_string_from_unix_time(86399), "23:59:59")
        self.assertEqual(Time.get_date_dict_from_unix_time(0)["weekday"], Time.WEEKDAY_THURSDAY)
        self.assertEqual(dict(Time.get_time_dict_from_unix_time(3661)), {"hour": 1, "minute": 1, "second": 1})

    def test_unix_time_from_dict_and_string(self):
        self.assertEqual(Time.get_unix_time_from_datetime_dict(Dictionary({"year": 2000, "month": 2, "day": 29})), 951782400)
        self.assertEqual(Time.get_unix_time_from_datetime_dict(Dictionary({"year": 2023, "month": 11, "day": 14, "hour": 22, "minute": 13, "second": 20})), 1700000000)
        self.assertEqual(Time.get_unix_time_from_datetime_string("2000-02-29T00:00:00"), 951782400)
        self.assertEqual(Time.get_unix_time_from_datetime_string("1970-01-02"), 86400)
        self.assertEqual(Time.get_unix_time_from_datetime_string("1969-12-31 23:59:59"), -1)
        self.assertEqual(Time.get_unix_time_from_datetime_string("12:00:01"), 12 * 3600 + 1)     # time only: 1970-01-01
        self.assertEqual(Time.get_datetime_string_from_datetime_dict(Dictionary({"year": 2023, "month": 1, "day": 5}), True), "2023-01-05 00:00:00")

    def test_datetime_dict_from_string(self):
        d = Time.get_datetime_dict_from_datetime_string("2000-02-29T01:02:03", True)
        self.assertEqual(dict(d), {"year": 2000, "month": 2, "day": 29, "weekday": 2, "hour": 1, "minute": 2, "second": 3})
        d = Time.get_datetime_dict_from_datetime_string("2000-02-29T01:02:03", False)
        self.assertNotIn("weekday", d)

    def test_validation_messages(self):
        with self.assertRaisesRegex(GDError, "Invalid month value of: 13. See the Time.Month enum for valid values."):
            Time.get_unix_time_from_datetime_dict(Dictionary({"year": 2000, "month": 13, "day": 1}))
        with self.assertRaisesRegex(GDError, "Invalid month value of: 0, months are 1-indexed and cannot be 0."):
            Time.get_unix_time_from_datetime_dict(Dictionary({"month": 0}))
        with self.assertRaisesRegex(GDError, "Invalid day value of: 30 which is larger than the maximum for this month, 29."):
            Time.get_unix_time_from_datetime_dict(Dictionary({"year": 2000, "month": 2, "day": 30}))
        with self.assertRaisesRegex(GDError, "Invalid day value of: 29 which is larger than the maximum for this month, 28."):
            Time.get_unix_time_from_datetime_dict(Dictionary({"year": 1900, "month": 2, "day": 29}))     # 1900 is not a leap year
        with self.assertRaisesRegex(GDError, "Invalid hour value of: 24."):
            Time.get_unix_time_from_datetime_dict(Dictionary({"hour": 24}))
        with self.assertRaisesRegex(GDError, "Dictionary is empty"):
            Time.get_unix_time_from_datetime_dict(Dictionary())
        with self.assertRaisesRegex(GDError, "Invalid ISO 8601 date string."):
            Time.get_unix_time_from_datetime_string("2000-02")

    def test_offset_string(self):
        self.assertEqual(Time.get_offset_string_from_offset_minutes(90), "+01:30")
        self.assertEqual(Time.get_offset_string_from_offset_minutes(-90), "-01:30")
        self.assertEqual(Time.get_offset_string_from_offset_minutes(0), "+00:00")

    def test_simulated_clock(self):
        config.sim_time = 1.5
        self.assertEqual(Time.get_ticks_msec(), 1500)
        self.assertEqual(Time.get_ticks_usec(), 1500000)
        config.sim_time = 2.0
        self.assertEqual(Time.get_ticks_msec(), 2000)
        t0 = Time.get_unix_time_from_system()
        config.sim_time = 3.0
        self.assertAlmostEqual(Time.get_unix_time_from_system() - t0, 1.0)

    def test_real_clock_moves(self):
        config.sim_time = None
        a = Time.get_ticks_usec()
        b = Time.get_ticks_usec()
        self.assertGreaterEqual(b, a)
        self.assertIsInstance(Time.get_ticks_msec(), int)

    def test_system_dicts_shape(self):
        d = Time.get_datetime_dict_from_system(True)
        self.assertEqual(list(d.keys()), ["year", "month", "day", "weekday", "hour", "minute", "second", "dst"])
        self.assertEqual(list(Time.get_date_dict_from_system().keys()), ["year", "month", "day", "weekday"])
        self.assertEqual(list(Time.get_time_dict_from_system().keys()), ["hour", "minute", "second"])
        self.assertRegex(Time.get_datetime_string_from_system(True), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertEqual(list(Time.get_time_zone_from_system().keys()), ["bias", "name"])

    def test_constants(self):
        self.assertEqual(Time.MONTH_JANUARY, 1)
        self.assertEqual(Time.MONTH_DECEMBER, 12)
        self.assertEqual(Time.WEEKDAY_SUNDAY, 0)
        self.assertEqual(Time.WEEKDAY_SATURDAY, 6)


class FileAccessTests(unittest.TestCase):
    def setUp(self):
        self.old = config.user_root
        config.user_root = tempfile.mkdtemp(prefix="gdrt_test_")

    def tearDown(self):
        shutil.rmtree(config.user_root, ignore_errors=True)
        config.user_root = self.old

    def write(self, path, data):
        f = FileAccess.open(path, FileAccess.WRITE)
        self.assertIsNotNone(f)
        if isinstance(data, str):
            f.store_string(data)
        else:
            f.store_buffer(PackedByteArray(data))
        f.close()

    def test_flags(self):
        self.assertEqual((FileAccess.READ, FileAccess.WRITE, FileAccess.READ_WRITE, FileAccess.WRITE_READ), (1, 2, 3, 7))

    def test_missing_file(self):
        self.assertIsNone(FileAccess.open("user://nope.txt", FileAccess.READ))
        self.assertEqual(FileAccess.get_open_error(), C.ERR_FILE_NOT_FOUND)
        self.assertFalse(FileAccess.file_exists("user://nope.txt"))

    def test_res_is_read_only(self):
        self.assertIsNone(FileAccess.open("res://should_not_exist.txt", FileAccess.WRITE))
        self.assertEqual(FileAccess.get_open_error(), C.ERR_FILE_CANT_OPEN)

    def test_text_roundtrip_and_lines(self):
        self.write("user://a.txt", "one\ntwo\r\nthree")
        f = FileAccess.open("user://a.txt", FileAccess.READ)
        self.assertEqual(f.get_length(), 14)
        self.assertEqual(f.get_line(), "one")
        self.assertFalse(f.eof_reached())
        self.assertEqual(f.get_line(), "two")                           # 4.8 get_line: "\r\n" ends a line too
        self.assertEqual(f.get_line(), "three")
        self.assertTrue(f.eof_reached())                                # the last line had no "\n": EOF was hit while reading
        self.assertEqual(f.get_as_text(), "one\ntwo\r\nthree")
        self.assertEqual(f.get_as_text(True), "one\ntwo\nthree")
        self.assertEqual(FileAccess.get_file_as_string("user://a.txt"), "one\ntwo\r\nthree")

    def test_get_line_lone_cr_and_nul(self):
        self.write("user://cr.txt", b"a\rb\0c\r")
        f = FileAccess.open("user://cr.txt", FileAccess.READ)
        self.assertEqual(f.get_line(), "a")
        self.assertEqual(f.get_line(), "b")
        self.assertEqual(f.get_line(), "c")
        self.assertFalse(f.eof_reached())                               # the trailing "\r" re-read hack leaves no EOF

    def test_csv_rules(self):
        self.write("user://q.csv", 'a;"b;c";"x""y"\n"multi\nline";z\n')
        f = FileAccess.open("user://q.csv", FileAccess.READ)
        self.assertEqual(list(f.get_csv_line(";")), ["a", "b;c", 'x"y'])
        self.assertEqual(list(f.get_csv_line(";")), ["multi\nline", "z"])
        with self.assertRaisesRegex(GDError, "Only single character delimiters"):
            f.get_csv_line("ab")
        with self.assertRaisesRegex(GDError, "double quotation mark character"):
            f.get_csv_line('"')

    def test_eof_after_trailing_newline(self):
        self.write("user://b.txt", "a\nb\n")
        f = FileAccess.open("user://b.txt", FileAccess.READ)
        self.assertEqual(f.get_line(), "a")
        self.assertEqual(f.get_line(), "b")
        self.assertFalse(f.eof_reached())                               # file_access.cpp: EOF only after a read ran past the end
        self.assertEqual(f.get_line(), "")
        self.assertTrue(f.eof_reached())

    def test_binary_little_endian(self):
        f = FileAccess.open("user://c.bin", FileAccess.WRITE)
        f.store_8(0xAB)
        f.store_16(0x1234)
        f.store_32(0xDEADBEEF)
        f.store_64(2 ** 40 + 5)
        f.store_float(1.5)
        f.store_double(0.1)
        f.store_half(1.0)
        f.close()
        raw = FileAccess.get_file_as_bytes("user://c.bin")
        self.assertEqual(list(raw[:7]), [0xAB, 0x34, 0x12, 0xEF, 0xBE, 0xAD, 0xDE])
        f = FileAccess.open("user://c.bin", FileAccess.READ)
        self.assertEqual(f.get_8(), 0xAB)
        self.assertEqual(f.get_16(), 0x1234)
        self.assertEqual(f.get_32(), 0xDEADBEEF)
        self.assertEqual(f.get_64(), 2 ** 40 + 5)
        self.assertEqual(f.get_float(), 1.5)
        self.assertEqual(f.get_double(), 0.1)
        self.assertEqual(f.get_half(), 1.0)
        self.assertEqual(f.get_position(), f.get_length())
        self.assertFalse(f.eof_reached())
        self.assertEqual(f.get_8(), 0)
        self.assertTrue(f.eof_reached())

    def test_big_endian_flag(self):
        f = FileAccess.open("user://d.bin", FileAccess.WRITE)
        f.set_big_endian(True)
        self.assertTrue(f.is_big_endian())
        f.store_16(0x1234)
        f.close()
        self.assertEqual(list(FileAccess.get_file_as_bytes("user://d.bin")), [0x12, 0x34])

    def test_seek_and_buffer(self):
        self.write("user://e.bin", bytes(range(10)))
        f = FileAccess.open("user://e.bin", FileAccess.READ)
        f.seek(4)
        self.assertEqual(list(f.get_buffer(3)), [4, 5, 6])
        self.assertEqual(f.get_position(), 7)
        f.seek_end(-2)
        self.assertEqual(f.get_8(), 8)
        self.assertEqual(len(f.get_buffer(100)), 1)                     # short read
        self.assertTrue(f.eof_reached())
        f.seek(0)
        self.assertFalse(f.eof_reached())                               # seek clears the EOF state

    def test_pascal_string_and_var(self):
        f = FileAccess.open("user://f.bin", FileAccess.WRITE)
        f.store_pascal_string("héllo")
        f.store_var(Dictionary({"a": Array([1, 2.5])}))
        f.close()
        f = FileAccess.open("user://f.bin", FileAccess.READ)
        self.assertEqual(f.get_pascal_string(), "héllo")
        self.assertEqual(f.get_var(), Dictionary({"a": Array([1, 2.5])}))

    def test_store_line_and_csv(self):
        f = FileAccess.open("user://g.csv", FileAccess.WRITE)
        f.store_line("x")
        f.store_csv_line(PackedStringArray(["a", "b,c", 'd"e']))
        f.close()
        self.assertEqual(FileAccess.get_file_as_string("user://g.csv"), 'x\na,"b,c","d""e"\n')
        f = FileAccess.open("user://g.csv", FileAccess.READ)
        self.assertEqual(f.get_line(), "x")
        self.assertEqual(list(f.get_csv_line()), ["a", "b,c", 'd"e'])

    def test_read_write_modes(self):
        self.write("user://h.txt", "hello")
        f = FileAccess.open("user://h.txt", FileAccess.READ_WRITE)        # keeps content
        self.assertEqual(f.get_as_text(), "hello")
        f.seek(0)
        f.store_string("J")
        f.close()
        self.assertEqual(FileAccess.get_file_as_string("user://h.txt"), "Jello")
        f = FileAccess.open("user://h.txt", FileAccess.WRITE_READ)        # truncates
        self.assertEqual(f.get_length(), 0)

    def test_reading_requires_open_mode(self):
        self.write("user://i.txt", "x")
        f = FileAccess.open("user://i.txt", FileAccess.READ)
        with self.assertRaises(GDError):
            f.store_8(1)

    def test_get_file_as_missing(self):
        with self.assertRaisesRegex(GDError, "Can't open file from path 'user://zz.txt'"):
            FileAccess.get_file_as_string("user://zz.txt")

    def test_res_paths_read_project_files(self):
        if not os.path.isfile(os.path.join(config.res_root, "project.godot")):
            self.skipTest("no project at res_root")
        f = FileAccess.open("res://project.godot", FileAccess.READ)
        self.assertIsNotNone(f)
        self.assertIn("config/name", f.get_as_text())
        self.assertTrue(FileAccess.file_exists("res://project.godot"))

    def test_hashes(self):
        self.write("user://j.txt", "abc")
        self.assertEqual(FileAccess.get_md5("user://j.txt"), "900150983cd24fb0d6963f7d28e17f72")
        self.assertEqual(FileAccess.get_sha256("user://j.txt"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_path_getters(self):
        self.write("user://k.txt", "")
        f = FileAccess.open("user://k.txt", FileAccess.READ)
        self.assertEqual(f.get_path(), "user://k.txt")
        self.assertTrue(f.get_path_absolute().endswith("k.txt"))
        self.assertTrue(f.is_open())
        f.close()
        self.assertFalse(f.is_open())

    def test_utf8_bom_is_skipped_in_get_as_text(self):
        self.write("user://bom.txt", b"\xef\xbb\xbfabc")
        self.assertEqual(FileAccess.get_file_as_string("user://bom.txt"), "abc")


class DirAccessTests(unittest.TestCase):
    def setUp(self):
        self.old = config.user_root
        config.user_root = tempfile.mkdtemp(prefix="gdrt_test_")

    def tearDown(self):
        shutil.rmtree(config.user_root, ignore_errors=True)
        config.user_root = self.old

    def test_make_list_remove(self):
        self.assertEqual(DirAccess.make_dir_recursive_absolute("user://a/b"), 0)
        self.assertTrue(DirAccess.dir_exists_absolute("user://a/b"))
        f = FileAccess.open("user://a/x.txt", FileAccess.WRITE)
        f.close()
        d = DirAccess.open("user://a")
        self.assertEqual(list(d.get_files()), ["x.txt"])
        self.assertEqual(list(d.get_directories()), ["b"])
        d.list_dir_begin()
        seen = []
        n = d.get_next()
        while n != "":
            seen.append((n, d.current_is_dir()))
            n = d.get_next()
        d.list_dir_end()
        self.assertEqual(sorted(seen), [("b", True), ("x.txt", False)])
        self.assertEqual(d.remove("x.txt"), 0)
        self.assertEqual(list(d.get_files()), [])
        self.assertEqual(DirAccess.remove_absolute("user://a/b"), 0)

    def test_open_missing_returns_null(self):
        self.assertIsNone(DirAccess.open("user://nowhere"))
        self.assertEqual(DirAccess.get_open_error(), C.ERR_FILE_NOT_FOUND)

    def test_res_listing_and_read_only(self):
        if not os.path.isdir(config.res_root):
            self.skipTest("no project at res_root")
        d = DirAccess.open("res://")
        self.assertIsNotNone(d)
        self.assertIn("project.godot", list(d.get_files()))
        self.assertEqual(d.make_dir("zz_new"), C.ERR_FILE_NOT_FOUND - 7 + 20)     # ERR_CANT_CREATE = 20
        self.assertEqual(d.remove("project.godot"), 2)                            # ERR_UNAVAILABLE

    def test_change_dir(self):
        DirAccess.make_dir_recursive_absolute("user://p/q")
        d = DirAccess.open("user://p")
        self.assertEqual(d.change_dir("q"), 0)
        self.assertEqual(d.get_current_dir(), "user://p/q")
        self.assertEqual(d.change_dir("nope"), C.ERR_INVALID_PARAMETER)


class RegExTests(unittest.TestCase):
    def test_search_groups(self):
        r = RegEx.create_from_string(r"(\d+)-(\d+)")
        m = r.search("ab 12-34 cd")
        self.assertEqual(list(m.get_strings()), ["12-34", "12", "34"])
        self.assertEqual((m.get_start(), m.get_end()), (3, 8))
        self.assertEqual(m.get_string(2), "34")
        self.assertEqual(m.get_start(1), 3)
        self.assertEqual(m.get_group_count(), 2)
        self.assertEqual(m.get_subject(), "ab 12-34 cd")
        self.assertIsNone(r.search("none"))

    def test_named_groups(self):
        r = RegEx.create_from_string(r"(?<year>\d{4})-(?<mon>\d\d)")
        m = r.search("on 2024-05-06")
        self.assertEqual(m.get_string("year"), "2024")
        self.assertEqual(m.get_string("mon"), "05")
        self.assertEqual(m.get_string("nope"), "")
        self.assertEqual(m.get_names()["year"], 1)
        self.assertEqual(list(r.get_names()), ["year", "mon"])

    def test_search_all_and_sub(self):
        r = RegEx.create_from_string(r"\d")
        self.assertEqual([x.get_string() for x in r.search_all("a1b22")], ["1", "2", "2"])
        self.assertEqual(r.sub("a1b2", "#", True), "a#b#")
        self.assertEqual(r.sub("a1b2", "#"), "a#b2")
        sw = RegEx.create_from_string(r"(\w+)@(\w+)")
        self.assertEqual(sw.sub("x@y", "$2@$1"), "y@x")

    def test_invalid_pattern(self):
        with NonStrict():
            self.assertIsNone(RegEx.create_from_string("(", False))
        r = RegEx()
        with NonStrict():
            self.assertEqual(r.compile("(", False), 1)
        self.assertFalse(r.is_valid())
        self.assertEqual(r.compile("a+"), 0)
        self.assertTrue(r.is_valid())
        self.assertEqual(r.get_pattern(), "a+")


class MarshallsHashing(unittest.TestCase):
    def test_base64(self):
        self.assertEqual(Marshalls.raw_to_base64(PackedByteArray(b"abc")), "YWJj")
        self.assertEqual(bytes(Marshalls.base64_to_raw("YWJj")), b"abc")
        self.assertEqual(Marshalls.utf8_to_base64("hello"), "aGVsbG8=")
        self.assertEqual(Marshalls.base64_to_utf8("aGVsbG8="), "hello")
        # bytes 02 00 00 00 01 00 00 00 (encode_variant(1)) -> groups [2,0,0] [0,1,0] [0,0]
        self.assertEqual(Marshalls.variant_to_base64(1), "AgAAAAEAAAA=")
        self.assertEqual(Marshalls.base64_to_variant("AgAAAAEAAAA="), 1)

    def test_hashing_context(self):
        for kind, hexd in ((HashingContext.HASH_MD5, "900150983cd24fb0d6963f7d28e17f72"),
                           (HashingContext.HASH_SHA1, "a9993e364706816aba3e25717850c26c9cd0d89d"),
                           (HashingContext.HASH_SHA256, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")):
            h = HashingContext()
            self.assertEqual(h.start(kind), 0)
            self.assertEqual(h.update(PackedByteArray(b"a")), 0)
            self.assertEqual(h.update(PackedByteArray(b"bc")), 0)
            self.assertEqual(bytes(h.finish()).hex(), hexd)
        self.assertEqual(HashingContext().update(PackedByteArray()), 2)       # ERR_UNAVAILABLE before start()


@unittest.skipUnless(HAVE_CORE, "needs gdrt.core")
class ConfigFileTests(unittest.TestCase):
    def test_values_and_sections(self):
        c = ConfigFile()
        c.set_value("audio", "volume", 0.5)
        c.set_value("audio", "mute", False)
        c.set_value("player", "name", "Zhao")
        self.assertEqual(c.get_value("audio", "volume"), 0.5)
        self.assertEqual(c.get_value("audio", "zz", 7), 7)
        self.assertEqual(list(c.get_sections()), ["audio", "player"])
        self.assertEqual(list(c.get_section_keys("audio")), ["volume", "mute"])
        self.assertTrue(c.has_section_key("audio", "mute"))
        with self.assertRaisesRegex(GDError, 'Couldn\'t find the given section "audio" and key "zz", and no default was given.'):
            c.get_value("audio", "zz")
        c.set_value("audio", "mute", None)                                 # null erases the key
        self.assertFalse(c.has_section_key("audio", "mute"))
        c.erase_section("player")
        self.assertFalse(c.has_section("player"))

    def test_encode_format(self):
        # config_file.cpp: "[section]\n\n" then key=value lines, sections separated by one extra "\n"
        c = ConfigFile()
        c.set_value("a", "x", 1)
        c.set_value("a", "s", "t")
        c.set_value("b", "y", True)
        self.assertEqual(c.encode_to_text(), '[a]\n\nx=1\ns="t"\n\n[b]\n\ny=true\n')

    def test_parse_roundtrip(self):
        c = ConfigFile()
        c.set_value("s", "n", 5)
        c.set_value("s", "f", 2.5)
        c.set_value("s", "t", "hi")
        d = ConfigFile()
        self.assertEqual(d.parse(c.encode_to_text()), 0)
        self.assertEqual((d.get_value("s", "n"), d.get_value("s", "f"), d.get_value("s", "t")), (5, 2.5, "hi"))
        self.assertEqual(d.parse("[bad"), C.ERR_PARSE_ERROR)

    def test_save_load(self):
        old = config.user_root
        config.user_root = tempfile.mkdtemp(prefix="gdrt_test_")
        try:
            c = ConfigFile()
            c.set_value("s", "k", 3)
            self.assertEqual(c.save("user://c.cfg"), 0)
            d = ConfigFile()
            self.assertEqual(d.load("user://c.cfg"), 0)
            self.assertEqual(d.get_value("s", "k"), 3)
            self.assertEqual(ConfigFile().load("user://missing.cfg"), C.ERR_FILE_NOT_FOUND)
        finally:
            shutil.rmtree(config.user_root, ignore_errors=True)
            config.user_root = old


class XmlCoverage(unittest.TestCase):
    """Every method / constant of the XML for the classes of this module exists, except the ones listed in
    gdrt/UNIMPLEMENTED.md (they exist but raise GDError)."""

    UNIMPLEMENTED = {
        "FileAccess": {"get_extended_attribute", "get_extended_attribute_string", "get_extended_attributes_list",
                       "set_extended_attribute", "set_extended_attribute_string", "remove_extended_attribute",
                       "open_compressed", "open_encrypted", "open_encrypted_with_pass"},
        "ConfigFile": {"load_encrypted", "load_encrypted_pass", "save_encrypted", "save_encrypted_pass"},
        "JSON": {"from_native", "to_native"},
    }

    def test_methods_and_constants(self):
        import gdapi
        api = gdapi.load()
        targets = {"JSON": JSON, "FileAccess": FileAccess, "Time": Time, "RegEx": RegEx, "RegExMatch": M.RegExMatch,
                   "DirAccess": DirAccess, "Marshalls": Marshalls, "HashingContext": HashingContext, "ConfigFile": ConfigFile}
        for name, obj in targets.items():
            c = api.cls(name)
            missing = [m for m in c.methods if not hasattr(obj, m)]
            self.assertEqual(missing, [], "%s lacks %s" % (name, missing))
            cmiss = [k for k in c.constants if not hasattr(obj, k)]
            self.assertEqual(cmiss, [], "%s lacks constants %s" % (name, cmiss))

    def test_unimplemented_are_documented_and_raise(self):
        with open(os.path.join(HERE, "..", "gdrt", "UNIMPLEMENTED.md")) as fh:
            doc = fh.read()
        for cls, names in self.UNIMPLEMENTED.items():
            for n in names:
                self.assertIn(n, doc, "%s.%s must be listed in UNIMPLEMENTED.md" % (cls, n))
        with self.assertRaises(GDError):
            FileAccess.open_compressed("user://x", 1)
        with self.assertRaises(GDError):
            JSON.to_native(None)

    def test_enum_values_match_xml(self):
        import gdapi
        api = gdapi.load()
        for cname, obj in (("FileAccess", FileAccess), ("Time", Time), ("HashingContext", HashingContext)):
            for k, c in api.cls(cname).constants.items():
                self.assertEqual(getattr(obj, k), int(c.value), "%s.%s" % (cname, k))


if __name__ == "__main__":
    unittest.main()

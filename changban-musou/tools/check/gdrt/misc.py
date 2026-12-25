"""gdrt.misc: JSON, FileAccess, DirAccess, Time, RegEx/RegExMatch, Marshalls, HashingContext, ConfigFile and the Variant
binary codec (encode_variant / decode_variant).

Spec: core/io/json.cpp (parser/stringifier ported line by line, including its quirks: line numbers start at 0, all
numbers are floats, Godot's own strtod), core/os/time.cpp, core/io/file_access.cpp, core/io/marshalls.cpp (all in
tools/check/data/src_ref/).  Engine errors (ERR_FAIL_*) go through `containers.fail`.
"""
import base64
import hashlib
import math
import os
import re
import struct
import sys
import tempfile
import time as _time

from .errors import GDError
from . import config
from . import containers as C
from .containers import (Array, Dictionary, PackedByteArray, PackedStringArray, PackedInt32Array, fail, vtype,
                         OK, FAILED, ERR_FILE_NOT_FOUND, ERR_FILE_CANT_OPEN, ERR_FILE_CANT_WRITE,
                         ERR_FILE_CANT_READ, ERR_FILE_EOF, ERR_INVALID_DATA, ERR_INVALID_PARAMETER, ERR_PARSE_ERROR)

ERR_OUT_OF_MEMORY = 6
ERR_UNAVAILABLE = 2
ERR_DOES_NOT_EXIST = 33
ERR_ALREADY_EXISTS = 32
ERR_BUSY = 44
ERR_CANT_CREATE = 20
ERR_CANT_OPEN = 19
MAX_RECURSION_DEPTH = 1024      # Variant::MAX_RECURSION_DEPTH


def _core():
    return C._core()


class _ObjectMixin:
    """The few Object methods the classes below need (the full Object lives in gdrt.obj, written later)."""

    def get_class(self):
        return type(self).__name__

    def is_class(self, name):
        return any(k.__name__ == name for k in type(self).__mro__) or name in ("Object", "RefCounted")

    def free(self):
        pass


# ----------------------------------------------------------------------------------------------------------------
# JSON
# ----------------------------------------------------------------------------------------------------------------
_TK_CURLY_OPEN, _TK_CURLY_CLOSE, _TK_BRACKET_OPEN, _TK_BRACKET_CLOSE, _TK_IDENT, _TK_STRING, _TK_NUMBER, _TK_COLON, \
    _TK_COMMA, _TK_EOF = range(10)
_TK_NAME = ["'{'", "'}'", "'['", "']'", "identifier", "string", "number", "':'", "','", "EOF"]
_HEX = "0123456789abcdefABCDEF"


def strtod(s, i):
    """Godot's built-in strtod (Tcl algorithm, core/string/ustring.cpp): returns (value, end_index).
    `s` must end with a NUL sentinel.  Not always correctly rounded for more than 15 digits, exactly like the engine."""
    start = i
    n = len(s)
    while s[i] in " \t\n":
        i += 1
    sign = False
    if s[i] == "-":
        sign = True
        i += 1
    elif s[i] == "+":
        i += 1
    dec_pt = -1
    mant = 0
    while True:
        c = s[i]
        if not ("0" <= c <= "9"):
            if c != "." or dec_pt >= 0:
                break
            dec_pt = mant
        i += 1
        mant += 1
    p_exp = i
    i -= mant
    if dec_pt < 0:
        dec_pt = mant
    else:
        mant -= 1
    if mant > 18:
        frac_exp = dec_pt - 18
        mant = 18
    else:
        frac_exp = dec_pt - mant
    if mant == 0:
        return (-0.0 if sign else 0.0), start
    frac1 = 0
    while mant > 9:
        c = s[i]
        i += 1
        if c == ".":
            c = s[i]
            i += 1
        frac1 = 10 * frac1 + (ord(c) - 48)
        mant -= 1
    frac2 = 0
    while mant > 0:
        c = s[i]
        i += 1
        if c == ".":
            c = s[i]
            i += 1
        frac2 = 10 * frac2 + (ord(c) - 48)
        mant -= 1
    fraction = (1.0e9 * frac1) + frac2
    i = p_exp
    exp = 0
    exp_sign = False
    if s[i] in "Ee":
        i += 1
        if s[i] == "-":
            exp_sign = True
            i += 1
        else:
            if s[i] == "+":
                i += 1
            exp_sign = False
        if not ("0" <= s[i] <= "9"):
            i = p_exp
            return (-fraction if sign else fraction), i
        while "0" <= s[i] <= "9":
            exp = exp * 10 + (ord(s[i]) - 48)
            i += 1
    exp = frac_exp - exp if exp_sign else frac_exp + exp
    if exp < 0:
        exp_sign = True
        exp = -exp
    else:
        exp_sign = False
    if exp > 511:
        exp = 511
    dbl_exp = 1.0
    powers = (10.0, 100.0, 1.0e4, 1.0e8, 1.0e16, 1.0e32, 1.0e64, 1.0e128, 1.0e256)
    d = 0
    while exp != 0:
        if exp & 1:
            dbl_exp *= powers[d]
        exp >>= 1
        d += 1
    if exp_sign:
        fraction /= dbl_exp
    else:
        fraction *= dbl_exp
    return (-fraction if sign else fraction), i


class _JsonParser:
    __slots__ = ("s", "i", "n", "line", "err")

    def __init__(self, text):
        self.s = text + "\0"
        self.i = 0
        self.n = len(text)
        self.line = 0
        self.err = ""

    # returns (error, token_type, token_value)
    def token(self):
        s = self.s
        while True:
            c = s[self.i]
            if c == "\n":
                self.line += 1
                self.i += 1
                continue
            if c == "\0":
                return OK, _TK_EOF, None
            if c == "{":
                self.i += 1
                return OK, _TK_CURLY_OPEN, None
            if c == "}":
                self.i += 1
                return OK, _TK_CURLY_CLOSE, None
            if c == "[":
                self.i += 1
                return OK, _TK_BRACKET_OPEN, None
            if c == "]":
                self.i += 1
                return OK, _TK_BRACKET_CLOSE, None
            if c == ":":
                self.i += 1
                return OK, _TK_COLON, None
            if c == ",":
                self.i += 1
                return OK, _TK_COMMA, None
            if c == '"':
                return self._string()
            if c <= " ":
                self.i += 1
                continue
            if c == "-" or "0" <= c <= "9":
                val, end = strtod(s, self.i)
                self.i = end
                return OK, _TK_NUMBER, val
            if ("a" <= c <= "z") or ("A" <= c <= "Z"):
                j = self.i
                while ("a" <= s[j] <= "z") or ("A" <= s[j] <= "Z"):
                    j += 1
                ident = s[self.i:j]
                self.i = j
                return OK, _TK_IDENT, ident
            self.err = "Unexpected character"
            return ERR_PARSE_ERROR, None, None

    def _hex4(self, at):
        """Four hex digits after position `at` (exclusive); returns value or an error string."""
        s = self.s
        res = 0
        for j in range(4):
            c = s[at + j + 1]
            if c == "\0":
                return None, "Unterminated string"
            if c not in _HEX:
                return None, "Malformed hex constant in string"
            res = (res << 4) | int(c, 16)
        return res, None

    def _string(self):
        s = self.s
        self.i += 1
        out = []
        while True:
            c = s[self.i]
            if c == "\0":
                self.err = "Unterminated string"
                return ERR_PARSE_ERROR, None, None
            if c == '"':
                self.i += 1
                break
            if c == "\\":
                self.i += 1
                nxt = s[self.i]
                if nxt == "\0":
                    self.err = "Unterminated string"
                    return ERR_PARSE_ERROR, None, None
                if nxt == "b":
                    res = 8
                elif nxt == "t":
                    res = 9
                elif nxt == "n":
                    res = 10
                elif nxt == "f":
                    res = 12
                elif nxt == "r":
                    res = 13
                elif nxt == "u":
                    res, e = self._hex4(self.i)
                    if e:
                        self.err = e
                        return ERR_PARSE_ERROR, None, None
                    self.i += 4
                    if (res & 0xFFFFFC00) == 0xD800:
                        if s[self.i + 1] != "\\" or s[self.i + 2] != "u":
                            self.err = "Invalid UTF-16 sequence in string, unpaired lead surrogate"
                            return ERR_PARSE_ERROR, None, None
                        self.i += 2
                        trail, e = self._hex4(self.i)
                        if e:
                            self.err = e
                            return ERR_PARSE_ERROR, None, None
                        if (trail & 0xFFFFFC00) == 0xDC00:
                            res = (res << 10) + trail - ((0xD800 << 10) + 0xDC00 - 0x10000)
                            self.i += 4
                        else:
                            self.err = "Invalid UTF-16 sequence in string, unpaired lead surrogate"
                            return ERR_PARSE_ERROR, None, None
                    elif (res & 0xFFFFFC00) == 0xDC00:
                        self.err = "Invalid UTF-16 sequence in string, unpaired trail surrogate"
                        return ERR_PARSE_ERROR, None, None
                elif nxt in '"\\/':
                    res = ord(nxt)
                else:
                    self.err = "Invalid escape sequence"
                    return ERR_PARSE_ERROR, None, None
                if res:      # String::operator+=(char32_t 0) is a no-op
                    out.append(chr(res))
            else:
                if c == "\n":
                    self.line += 1
                out.append(c)
            self.i += 1
        return OK, _TK_STRING, "".join(out)

    def value(self, ttype, tval, depth):
        if depth > MAX_RECURSION_DEPTH:
            self.err = "JSON structure is too deep"
            return ERR_OUT_OF_MEMORY, None
        if ttype == _TK_CURLY_OPEN:
            return self.obj(depth + 1)
        if ttype == _TK_BRACKET_OPEN:
            return self.arr(depth + 1)
        if ttype == _TK_IDENT:
            if tval == "true":
                return OK, True
            if tval == "false":
                return OK, False
            if tval == "null":
                return OK, None
            self.err = "Expected 'true', 'false', or 'null', got '%s'" % tval
            return ERR_PARSE_ERROR, None
        if ttype == _TK_NUMBER or ttype == _TK_STRING:
            return OK, tval
        self.err = "Expected value, got '%s'" % _TK_NAME[ttype]
        return ERR_PARSE_ERROR, None

    def arr(self, depth):
        a = Array()
        need_comma = False
        while self.i < self.n:
            e, tt, tv = self.token()
            if e:
                return e, None
            if tt == _TK_BRACKET_CLOSE:
                return OK, a
            if need_comma:
                if tt != _TK_COMMA:
                    self.err = "Expected ','"
                    return ERR_PARSE_ERROR, None
                need_comma = False
                continue
            e, v = self.value(tt, tv, depth)
            if e:
                return e, None
            a.append(v)
            need_comma = True
        self.err = "Expected ']'"
        return ERR_PARSE_ERROR, None

    def obj(self, depth):
        d = Dictionary()
        at_key = True
        key = ""
        need_comma = False
        while self.i < self.n:
            if at_key:
                e, tt, tv = self.token()
                if e:
                    return e, None
                if tt == _TK_CURLY_CLOSE:
                    return OK, d
                if need_comma:
                    if tt != _TK_COMMA:
                        self.err = "Expected '}' or ','"
                        return ERR_PARSE_ERROR, None
                    need_comma = False
                    continue
                if tt != _TK_STRING:
                    self.err = "Expected key"
                    return ERR_PARSE_ERROR, None
                key = tv
                e, tt, tv = self.token()
                if e:
                    return e, None
                if tt != _TK_COLON:
                    self.err = "Expected ':'"
                    return ERR_PARSE_ERROR, None
                at_key = False
            else:
                e, tt, tv = self.token()
                if e:
                    return e, None
                e, v = self.value(tt, tv, depth)
                if e:
                    return e, None
                d[key] = v
                need_comma = True
                at_key = True
        self.err = "Expected '}'"
        return ERR_PARSE_ERROR, None


def _json_parse(text):
    """JSON::_parse_string: returns (error, value, error_message, error_line)."""
    old = sys.getrecursionlimit()
    if old < 6000:                       # nesting up to 1024 levels (Variant::MAX_RECURSION_DEPTH) needs 2 frames each
        sys.setrecursionlimit(6000)
    try:
        return _json_parse2(text)
    finally:
        sys.setrecursionlimit(old)


def _json_parse2(text):
    p = _JsonParser(text)
    e, tt, tv = p.token()
    if e:
        return e, None, p.err, p.line
    e, val = p.value(tt, tv, 0)
    if e == OK and p.i < p.n:
        e2, tt2, _ = p.token()
        if e2 or tt2 != _TK_EOF:
            p.err = "Expected 'EOF'"
            return ERR_PARSE_ERROR, None, p.err, p.line
    return e, val, p.err, p.line


def json_escape(s):
    return (s.replace("\\", "\\\\").replace("\b", "\\b").replace("\f", "\\f").replace("\n", "\\n")
            .replace("\r", "\\r").replace("\t", "\\t").replace("\v", "\\v").replace('"', '\\"'))


_nan_warned = [False]


def _json_stringify(out, v, indent, cur, sort_keys, markers, full):
    if cur > MAX_RECURSION_DEPTH:
        out.append("...")
        return fail("JSON structure is too deep. Bailing.")
    colon = ":" if not indent else ": "
    end = "" if not indent else "\n"
    t = type(v)
    if v is None:
        out.append("null")
        return
    if t is bool:
        out.append("true" if v else "false")
        return
    if t is int:
        out.append(str(v))
        return
    if t is float:
        if not math.isfinite(v):
            if v == math.inf:
                out.append("1e99999")
            elif v == -math.inf:
                out.append("-1e99999")
            else:
                if not _nan_warned[0]:
                    _nan_warned[0] = True
                    sys.stderr.write('WARNING: `NaN` ("Not a Number") found in argument passed to JSON.stringify(). `NaN` cannot be represented in JSON, so the value has been replaced with `null`.\n')
                out.append("null")
            return
        if v == 0.0:
            out.append("0.0")
            return
        core = _core()
        if full:
            sci = core.num_scientific(v)
            out.append(sci if ("." in sci or "e" in sci) else sci + ".0")
        else:
            magnitude = math.log10(abs(v))
            precision = max(1, 14 - int(math.floor(magnitude)))
            out.append(core.num(v, precision))
        return
    k = vtype(v)
    if k in (C.T_ARRAY, C.T_PIA32, C.T_PIA64, C.T_PFA32, C.T_PFA64, C.T_PSA):
        if id(v) in markers:
            out.append('"[...]"')
            return fail("Converting circular structure to JSON.")
        if not v:
            out.append("[]")
            return
        out.append("[")
        out.append(end)
        markers.add(id(v))
        first = True
        pad = indent * (cur + 1)
        for e in v:
            if first:
                first = False
            else:
                out.append(",")
                out.append(end)
            out.append(pad)
            _json_stringify(out, e, indent, cur + 1, sort_keys, markers, full)
        out.append(end)
        out.append(indent * cur)
        out.append("]")
        markers.discard(id(v))
        return
    if k == C.T_DICTIONARY:
        if id(v) in markers:
            out.append('"{...}"')
            return fail("Converting circular structure to JSON.")
        if not v:
            out.append("{}")
            return
        out.append("{")
        out.append(end)
        markers.add(id(v))
        keys = list(dict.keys(v))
        if sort_keys:
            skeys = [(str.__str__(kk) if isinstance(kk, str) else None, kk) for kk in keys]
            keys.sort(key=lambda kk: _order_key(kk))
        first = True
        pad = indent * (cur + 1)
        for kk in keys:
            if first:
                first = False
            else:
                out.append(",")
                out.append(end)
            out.append(pad)
            _json_stringify(out, _core().to_str(kk), indent, cur + 1, sort_keys, markers, full)
            out.append(colon)
            _json_stringify(out, dict.__getitem__(v, kk), indent, cur + 1, sort_keys, markers, full)
        out.append(end)
        out.append(indent * cur)
        out.append("}")
        markers.discard(id(v))
        return
    out.append('"')
    out.append(json_escape(_core().to_str(v)))
    out.append('"')


def _order_key(k):
    """StringLikeVariantOrder for sorting keys: strings by code point; other types by Variant `<` after type id."""
    if isinstance(k, str):
        return (0, str.__str__(k))
    try:
        return (1, vtype(k), k)
    except Exception:
        return (2, 0, id(k))


class JSON(_ObjectMixin):
    """JSON resource: static `stringify` / `parse_string`, instance `parse`, `data`, `get_error_line`..."""

    def __init__(self):
        self.data = None
        self._text = ""
        self._err_line = 0
        self._err_str = ""

    @staticmethod
    def stringify(data, indent="", sort_keys=True, full_precision=False):
        out = []
        old = sys.getrecursionlimit()
        if old < 6000:
            sys.setrecursionlimit(6000)
        try:
            _json_stringify(out, data, indent, 0, sort_keys, set(), full_precision)
        finally:
            sys.setrecursionlimit(old)
        return "".join(out)

    @staticmethod
    def parse_string(json_string):
        e, val, msg, line = _json_parse(json_string)
        if e != OK:
            return fail("Parse JSON failed. Error at line %d: %s" % (line, msg))
        return val

    def parse(self, json_text, keep_text=False):
        e, val, msg, line = _json_parse(json_text)
        self.data = val
        self._err_str = msg
        self._err_line = 0 if e == OK else line
        if keep_text:
            self._text = json_text
        return e

    def get_data(self):
        return self.data

    def set_data(self, data):
        self.data = data
        self._text = ""

    def get_parsed_text(self):
        return self._text

    def get_error_line(self):
        return self._err_line

    def get_error_message(self):
        return self._err_str

    @staticmethod
    def from_native(variant, full_objects=False):
        raise GDError("JSON.from_native is not implemented in gdrt.")

    @staticmethod
    def to_native(json, allow_objects=False):
        raise GDError("JSON.to_native is not implemented in gdrt.")


# ----------------------------------------------------------------------------------------------------------------
# Time
# ----------------------------------------------------------------------------------------------------------------
_START = _time.monotonic()
_MONTH_DAYS = ((31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31), (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31))


def _leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _cdiv(a, b):
    """C++ integer division (truncate toward zero)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def _total_leap_days(y):
    if y > 0:
        y -= 1
        return 1 + (_cdiv(y, 4) - _cdiv(y, 100) + _cdiv(y, 400))
    return _cdiv(y, 4) - _cdiv(y, 100) + _cdiv(y, 400)


def _year_to_days(y):
    return y * 365 + _total_leap_days(y)


def _days_to_year(days):
    year = _cdiv(400 * days, _year_to_days(400))
    if year < 0:
        year -= 1
    if _year_to_days(year) > days:
        year -= 1
    if _year_to_days(year + 1) <= days:
        year += 1
    return year


def _unix_to_ymd(t):
    day_number = int(math.floor(t / 86400.0))
    d = day_number + _year_to_days(1970)
    year = _days_to_year(d)
    d -= _year_to_days(year)
    m = 0
    tbl = _MONTH_DAYS[1 if _leap(year) else 0]
    while d >= tbl[m]:
        d -= tbl[m]
        m += 1
    return year, m + 1, d + 1, day_number


def _unix_to_hms(t):
    day_clock = t % 86400
    return day_clock // 3600, (day_clock // 60) % 60, day_clock % 60


class _Time(_ObjectMixin):
    """The `Time` singleton.  `config.sim_time` (seconds) replaces the system clock when it is not None."""
    MONTH_JANUARY, MONTH_FEBRUARY, MONTH_MARCH, MONTH_APRIL, MONTH_MAY, MONTH_JUNE, MONTH_JULY, MONTH_AUGUST, \
        MONTH_SEPTEMBER, MONTH_OCTOBER, MONTH_NOVEMBER, MONTH_DECEMBER = range(1, 13)
    WEEKDAY_SUNDAY, WEEKDAY_MONDAY, WEEKDAY_TUESDAY, WEEKDAY_WEDNESDAY, WEEKDAY_THURSDAY, WEEKDAY_FRIDAY, \
        WEEKDAY_SATURDAY = range(7)

    def get_class(self):
        return "Time"

    # ---- clocks
    def get_ticks_usec(self):
        if config.sim_time is not None:
            return int(config.sim_time * 1e6)
        return int((_time.monotonic() - _START) * 1e6)

    def get_ticks_msec(self):
        return self.get_ticks_usec() // 1000

    def get_unix_time_from_system(self):
        if config.sim_time is not None:
            return 1767225600.0 + config.sim_time      # fixed epoch 2026-01-01T00:00:00Z plus the simulated seconds
        return _time.time()

    def _sys(self, utc):
        t = self.get_unix_time_from_system()
        st = _time.gmtime(t) if utc else _time.localtime(t)
        return st

    # ---- from unix time
    def get_datetime_dict_from_unix_time(self, unix_time_val):
        h, mi, s = _unix_to_hms(unix_time_val)
        y, mo, d, dn = _unix_to_ymd(unix_time_val)
        return Dictionary({"year": y, "month": mo, "day": d, "weekday": (dn + 4) % 7, "hour": h, "minute": mi, "second": s})

    def get_date_dict_from_unix_time(self, unix_time_val):
        y, mo, d, dn = _unix_to_ymd(unix_time_val)
        return Dictionary({"year": y, "month": mo, "day": d, "weekday": (dn + 4) % 7})

    def get_time_dict_from_unix_time(self, unix_time_val):
        h, mi, s = _unix_to_hms(unix_time_val)
        return Dictionary({"hour": h, "minute": mi, "second": s})

    def get_datetime_string_from_unix_time(self, unix_time_val, use_space=False):
        h, mi, s = _unix_to_hms(unix_time_val)
        y, mo, d, _ = _unix_to_ymd(unix_time_val)
        return "%04d-%02d-%02d%s%02d:%02d:%02d" % (y, mo, d, " " if use_space else "T", h, mi, s)

    def get_date_string_from_unix_time(self, unix_time_val):
        y, mo, d, _ = _unix_to_ymd(unix_time_val)
        return "%04d-%02d-%02d" % (y, mo, d)

    def get_time_string_from_unix_time(self, unix_time_val):
        return "%02d:%02d:%02d" % _unix_to_hms(unix_time_val)

    # ---- parsing / dictionaries
    @staticmethod
    def _validate(year, month, day, hour, minute, second):
        if month == 0:
            return "Invalid month value of: %d, months are 1-indexed and cannot be 0. See the Time.Month enum for valid values." % month
        if month < 0:
            return "Invalid month value of: %d." % month
        if month > 12:
            return "Invalid month value of: %d. See the Time.Month enum for valid values." % month
        if hour > 23 or hour < 0:
            return "Invalid hour value of: %d." % hour
        if minute > 59 or minute < 0:
            return "Invalid minute value of: %d." % minute
        if second > 59:
            return "Invalid second value of: %d (leap seconds are not supported)." % second
        if second < 0:
            return "Invalid second value of: %d." % second
        if day == 0:
            return "Invalid day value of: %d, days are 1-indexed and cannot be 0." % day
        if day < 0:
            return "Invalid day value of: %d." % day
        dim = _MONTH_DAYS[1 if _leap(year) else 0][month - 1]
        if day > dim:
            return "Invalid day value of: %d which is larger than the maximum for this month, %d." % (day, dim)
        return None

    @staticmethod
    def _day_number(year, month, day):
        dn = day - 1
        tbl = _MONTH_DAYS[1 if _leap(year) else 0]
        for i in range(month - 1):
            dn += tbl[i]
        return dn + _year_to_days(year) - _year_to_days(1970)

    @staticmethod
    def _parse_iso(s):
        year, month, day, hour, minute, second = 1970, 1, 1, 0, 0, 0
        has_date = has_time = False
        date = time_ = ""
        if s.find("T") > 0:
            has_date = has_time = True
            parts = s.split("T")
            if len(parts) < 2:
                return None, "Invalid ISO 8601 date/time string."
            date, time_ = parts[0], parts[1]
        elif s.find(" ") > 0:
            has_date = has_time = True
            parts = s.split(" ")
            if len(parts) < 2:
                return None, "Invalid ISO 8601 date/time string."
            date, time_ = parts[0], parts[1]
        elif s.find("-", 1) > 0:
            has_date = True
            date = s
        elif s.find(":") > 0:
            has_time = True
            time_ = s
        if has_date:
            nums = [int(x) if re.fullmatch(r"[-+]?\d+", x) else 0 for x in date.split("-") if x != ""]
            if len(nums) < 3:
                return None, "Invalid ISO 8601 date string."
            year, month, day = nums[0], nums[1], nums[2]
            if s.find("-") == 0:
                year *= -1
        if has_time:
            nums = [int(x) if re.fullmatch(r"[-+]?\d+", x) else 0 for x in time_.split(":") if x != ""]
            if len(nums) < 3:
                return None, "Invalid ISO 8601 time string."
            hour, minute, second = nums[0], nums[1], nums[2]
        return (year, month, day, hour, minute, second), None

    def get_datetime_dict_from_datetime_string(self, datetime, weekday):
        r, err = self._parse_iso(datetime)
        if r is None:
            return fail(err) or Dictionary()
        year, month, day, hour, minute, second = r
        d = Dictionary({"year": year, "month": month, "day": day})
        if weekday:
            d["weekday"] = (self._day_number(year, month, day) + 4) % 7
        d["hour"] = hour
        d["minute"] = minute
        d["second"] = second
        return d

    @staticmethod
    def _extract(dt):
        g = dt.get
        return (int(g("year", 1970)), int(g("month", 1)), int(g("day", 1)), int(g("hour", 0)), int(g("minute", 0)),
                int(g("second", 0)))

    def get_datetime_string_from_datetime_dict(self, datetime, use_space=False):
        if not datetime:
            return fail("Invalid datetime Dictionary: Dictionary is empty.") or ""
        y, mo, d, h, mi, s = self._extract(datetime)
        err = self._validate(y, mo, d, h, mi, s)
        if err:
            return fail(err) or ""
        return "%04d-%02d-%02d%s%02d:%02d:%02d" % (y, mo, d, " " if use_space else "T", h, mi, s)

    def get_unix_time_from_datetime_dict(self, datetime):
        if not datetime:
            return fail("Invalid datetime Dictionary: Dictionary is empty") or 0
        y, mo, d, h, mi, s = self._extract(datetime)
        err = self._validate(y, mo, d, h, mi, s)
        if err:
            return fail(err) or 0
        return self._day_number(y, mo, d) * 86400 + h * 3600 + mi * 60 + s

    def get_unix_time_from_datetime_string(self, datetime):
        r, err = self._parse_iso(datetime)
        if r is None:
            return fail(err) or -1
        y, mo, d, h, mi, s = r
        err = self._validate(y, mo, d, h, mi, s)
        if err:
            return fail(err) or 0
        return self._day_number(y, mo, d) * 86400 + h * 3600 + mi * 60 + s

    def get_offset_string_from_offset_minutes(self, offset_minutes):
        sign = "+"
        if offset_minutes < 0:
            sign = "-"
            offset_minutes = -offset_minutes
        return "%s%02d:%02d" % (sign, offset_minutes // 60, offset_minutes % 60)

    # ---- system time
    def get_datetime_dict_from_system(self, utc=False):
        st = self._sys(utc)
        return Dictionary({"year": st.tm_year, "month": st.tm_mon, "day": st.tm_mday, "weekday": (st.tm_wday + 1) % 7,
                           "hour": st.tm_hour, "minute": st.tm_min, "second": st.tm_sec,
                           "dst": bool(st.tm_isdst > 0)})

    def get_date_dict_from_system(self, utc=False):
        st = self._sys(utc)
        return Dictionary({"year": st.tm_year, "month": st.tm_mon, "day": st.tm_mday, "weekday": (st.tm_wday + 1) % 7})

    def get_time_dict_from_system(self, utc=False):
        st = self._sys(utc)
        return Dictionary({"hour": st.tm_hour, "minute": st.tm_min, "second": st.tm_sec})

    def get_datetime_string_from_system(self, utc=False, use_space=False):
        st = self._sys(utc)
        return "%04d-%02d-%02d%s%02d:%02d:%02d" % (st.tm_year, st.tm_mon, st.tm_mday, " " if use_space else "T",
                                                  st.tm_hour, st.tm_min, st.tm_sec)

    def get_date_string_from_system(self, utc=False):
        st = self._sys(utc)
        return "%04d-%02d-%02d" % (st.tm_year, st.tm_mon, st.tm_mday)

    def get_time_string_from_system(self, utc=False):
        st = self._sys(utc)
        return "%02d:%02d:%02d" % (st.tm_hour, st.tm_min, st.tm_sec)

    def get_time_zone_from_system(self):
        lt = _time.localtime()
        return Dictionary({"bias": int(-(lt.tm_gmtoff or 0) // 60), "name": lt.tm_zone or "UTC"})


Time = _Time()


# ----------------------------------------------------------------------------------------------------------------
# paths, FileAccess, DirAccess
# ----------------------------------------------------------------------------------------------------------------
_user_dir = [None]


def user_root():
    if config.user_root is None:
        config.user_root = tempfile.mkdtemp(prefix="gdrt_user_")
    return config.user_root


def globalize_path(path):
    """`res://a` -> res_root/a, `user://a` -> user_root/a, anything else is returned unchanged."""
    if path.startswith("res://"):
        return os.path.join(config.res_root, path[6:])
    if path.startswith("user://"):
        return os.path.join(user_root(), path[7:])
    return path


def _is_res(path):
    return path.startswith("res://")


class FileAccess(_ObjectMixin):
    READ, WRITE, READ_WRITE, WRITE_READ = 1, 2, 3, 7
    COMPRESSION_FASTLZ, COMPRESSION_DEFLATE, COMPRESSION_ZSTD, COMPRESSION_GZIP, COMPRESSION_BROTLI = range(5)
    UNIX_READ_OWNER, UNIX_WRITE_OWNER, UNIX_EXECUTE_OWNER = 256, 128, 64
    UNIX_READ_GROUP, UNIX_WRITE_GROUP, UNIX_EXECUTE_GROUP = 32, 16, 8
    UNIX_READ_OTHER, UNIX_WRITE_OTHER, UNIX_EXECUTE_OTHER = 4, 2, 1
    UNIX_SET_USER_ID, UNIX_SET_GROUP_ID, UNIX_RESTRICTED_DELETE = 2048, 1024, 512
    _last_open_error = OK

    def __init__(self):
        self._f = None
        self._path = ""
        self._flags = 0
        self._eof = False
        self._err = OK
        self._big = False

    # ---- static
    @staticmethod
    def open(path, flags):
        gp = globalize_path(path)
        mode = {1: "rb", 2: "wb", 3: "r+b", 7: "w+b"}.get(flags)
        if mode is None:
            FileAccess._last_open_error = ERR_INVALID_PARAMETER
            return None
        if flags != 1 and _is_res(path):
            FileAccess._last_open_error = ERR_FILE_CANT_OPEN      # res:// is read-only in an exported game
            return None
        try:
            if flags in (2, 7):
                os.makedirs(os.path.dirname(gp) or ".", exist_ok=True)
            f = open(gp, mode)
        except FileNotFoundError:
            FileAccess._last_open_error = ERR_FILE_NOT_FOUND
            return None
        except OSError:
            FileAccess._last_open_error = ERR_FILE_CANT_OPEN
            return None
        fa = FileAccess()
        fa._f, fa._path, fa._flags = f, path, flags
        FileAccess._last_open_error = OK
        return fa

    @staticmethod
    def get_open_error():
        return FileAccess._last_open_error

    @staticmethod
    def file_exists(path):
        return os.path.isfile(globalize_path(path))

    @staticmethod
    def get_file_as_bytes(path):
        f = FileAccess.open(path, 1)
        if f is None:
            fail("Can't open file from path '%s'." % path)
            return PackedByteArray()
        return f.get_buffer(f.get_length())

    @staticmethod
    def get_file_as_string(path):
        f = FileAccess.open(path, 1)
        if f is None:
            fail("Can't open file from path '%s'." % path)
            return ""
        return f.get_as_text()

    @staticmethod
    def get_md5(path):
        try:
            with open(globalize_path(path), "rb") as f:
                return hashlib.md5(f.read()).hexdigest()
        except OSError:
            return ""

    @staticmethod
    def get_sha256(path):
        try:
            with open(globalize_path(path), "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return ""

    @staticmethod
    def get_modified_time(file):
        try:
            return int(os.path.getmtime(globalize_path(file)))
        except OSError:
            return 0

    @staticmethod
    def get_size(file):
        try:
            return os.path.getsize(globalize_path(file))
        except OSError:
            return -1

    @staticmethod
    def get_access_time(file):
        try:
            return int(os.stat(globalize_path(file)).st_atime)
        except OSError:
            return 0

    @staticmethod
    def get_unix_permissions(file):
        try:
            return os.stat(globalize_path(file)).st_mode & 0o7777
        except OSError:
            return 0

    @staticmethod
    def set_unix_permissions(file, permissions):
        if _is_res(file):
            return ERR_UNAVAILABLE
        try:
            os.chmod(globalize_path(file), permissions)
        except OSError:
            return FAILED
        return OK

    @staticmethod
    def get_hidden_attribute(file):
        return os.path.basename(file).startswith(".")

    @staticmethod
    def set_hidden_attribute(file, hidden):
        return ERR_UNAVAILABLE

    @staticmethod
    def get_read_only_attribute(file):
        try:
            return not os.access(globalize_path(file), os.W_OK)
        except OSError:
            return False

    @staticmethod
    def set_read_only_attribute(file, ro):
        return ERR_UNAVAILABLE

    @staticmethod
    def _unavail(*a, **k):
        raise GDError("This FileAccess feature (extended attributes, encryption, Godot compressed files) is not implemented in gdrt.")

    get_extended_attribute = get_extended_attribute_string = get_extended_attributes_list = _unavail
    set_extended_attribute = set_extended_attribute_string = remove_extended_attribute = _unavail
    open_compressed = open_encrypted = open_encrypted_with_pass = _unavail

    @staticmethod
    def create_temp(mode_flags, prefix="", extension="", keep=False):
        fd, p = tempfile.mkstemp(prefix=prefix, suffix=("." + extension) if extension else "")
        os.close(fd)
        fa = FileAccess()
        fa._f, fa._path, fa._flags = open(p, {1: "rb", 2: "wb", 3: "r+b", 7: "w+b"}.get(mode_flags, "w+b")), p, mode_flags
        return fa

    # ---- state
    def is_open(self):
        return self._f is not None

    def close(self):
        if self._f is not None:
            self._f.close()
            self._f = None

    def flush(self):
        if self._f is not None:
            self._f.flush()

    def get_path(self):
        return self._path

    def get_path_absolute(self):
        return os.path.abspath(globalize_path(self._path))

    def get_error(self):
        return self._err

    def get_position(self):
        return self._f.tell() if self._f else 0

    def get_length(self):
        if not self._f:
            return 0
        pos = self._f.tell()
        self._f.seek(0, 2)
        n = self._f.tell()
        self._f.seek(pos)
        return n

    def seek(self, position):
        if self._f:
            self._f.seek(max(0, position))
            self._err = OK
            self._eof = False

    def seek_end(self, position=0):
        if self._f:
            self._f.seek(position, 2)
            self._err = OK
            self._eof = False

    def eof_reached(self):
        return self._err == ERR_FILE_EOF

    def resize(self, length):
        if self._f is None or self._flags == 1:
            return ERR_FILE_CANT_WRITE
        self._f.truncate(length)
        return OK

    def set_big_endian(self, big_endian):
        self._big = bool(big_endian)

    def is_big_endian(self):
        return self._big

    @property
    def big_endian(self):
        return self._big

    @big_endian.setter
    def big_endian(self, v):
        self._big = bool(v)

    # ---- reading
    def _read(self, n):
        if self._f is None or self._flags == 2:
            fail("Condition \"!f\" is true." if self._f is None else "Condition \"!f\" is true. (file opened for writing only)")
            return b""
        data = self._f.read(n)
        if len(data) != n:
            self._err = ERR_FILE_EOF
        return data

    def _rd(self, fmt, n, default=0):
        data = self._read(n)
        if len(data) != n:
            return default
        return struct.unpack(("<" if not self._big else ">") + fmt, data)[0]

    def get_8(self):
        return self._rd("B", 1)

    def get_16(self):
        return self._rd("H", 2)

    def get_32(self):
        return self._rd("I", 4)

    def get_64(self):
        return self._rd("Q", 8)

    def get_half(self):
        return self._rd("e", 2, 0.0)

    def get_float(self):
        return self._rd("f", 4, 0.0)

    def get_double(self):
        return self._rd("d", 8, 0.0)

    def get_real(self):
        return self.get_float()

    def get_buffer(self, length):
        if length < 0:
            fail("Condition \"p_length < 0\" is true. Returning: Vector<uint8_t>()")
            return PackedByteArray()
        data = self._read(length)
        return PackedByteArray(data)

    def get_line(self):
        """FileAccess::get_line: ends at "\\n", "\\r\\n", a lone "\\r" or NUL; reading past the end sets EOF."""
        line = bytearray()
        c = self.get_8()
        while not self.eof_reached():
            if c == 13 or c == 10 or c == 0 or self._err != OK:
                if c == 13:
                    prev = self.get_position() - 1
                    if self.get_8() != 10:
                        self.seek(prev)            # the HACK of file_access.cpp: re-read the "\\r" so that EOF is not left set
                        self.get_8()
                return line.decode("utf-8", errors="replace")
            line.append(c)
            c = self.get_8()
        return line.decode("utf-8", errors="replace")

    def get_csv_line(self, delim=","):
        if len(delim) != 1:
            fail("Only single character delimiters are supported to parse CSV lines.")
            return PackedStringArray()
        if delim == '"':
            fail('The double quotation mark character (") is not supported as a delimiter for CSV lines.')
            return PackedStringArray()
        line = ""
        while True:                                  # a quoted entry may span several text lines
            if self.eof_reached():
                break
            line += self.get_line() + "\n"
            if line.count('"') % 2 == 0:
                break
        line = line[:-1]
        out = PackedStringArray()
        in_quote = False
        cur = ""
        i = 0
        n = len(line)
        while i < n:
            c = line[i]
            if not in_quote and c == delim:
                out.append(cur)
                cur = ""
            elif c == '"':
                if in_quote and i + 1 < n and line[i + 1] == '"':
                    cur += '"'
                    i += 1
                else:
                    in_quote = not in_quote
            else:
                cur += c
            i += 1
        if in_quote:
            sys.stderr.write("WARNING: Reached end of file before closing '\"' in CSV file '%s'.\n" % self._path)
        out.append(cur)
        return out

    def get_as_text(self, skip_cr=False):
        if self._f is None:
            return ""
        pos = self._f.tell()
        self._f.seek(0)
        data = self._f.read()
        self._f.seek(pos)
        s = data.decode("utf-8", errors="replace")
        if s.startswith("\ufeff"):
            s = s[1:]
        return s.replace("\r", "") if skip_cr else s

    def get_pascal_string(self):
        n = self.get_32()
        return self._read(n).decode("utf-8", errors="replace")

    def get_var(self, allow_objects=False):
        n = self.get_32()
        data = self._read(n)
        v, _ = decode_variant(data, 0, allow_objects)
        return v

    # ---- writing
    def _write(self, data):
        if self._f is None or self._flags == 1:
            fail("Condition \"!f\" is true.")
            return False
        self._f.write(data)
        return True

    def _wr(self, fmt, v):
        return self._write(struct.pack(("<" if not self._big else ">") + fmt, v))

    def store_8(self, value):
        return self._wr("B", value & 0xFF)

    def store_16(self, value):
        return self._wr("H", value & 0xFFFF)

    def store_32(self, value):
        return self._wr("I", value & 0xFFFFFFFF)

    def store_64(self, value):
        return self._wr("Q", value & 0xFFFFFFFFFFFFFFFF)

    def store_half(self, value):
        return self._wr("e", float(value))

    def store_float(self, value):
        return self._wr("f", float(value))

    def store_double(self, value):
        return self._wr("d", float(value))

    def store_real(self, value):
        return self.store_float(value)

    def store_buffer(self, buffer):
        return self._write(bytes(buffer))

    def store_string(self, string):
        return self._write(str.__str__(string).encode("utf-8"))

    def store_line(self, line):
        return self._write(str.__str__(line).encode("utf-8") + b"\n")

    def store_pascal_string(self, string):
        b = str.__str__(string).encode("utf-8")
        return self.store_32(len(b)) and self._write(b)

    def store_csv_line(self, values, delim=","):
        parts = []
        for v in values:
            s = _core().to_str(v)
            if delim in s or '"' in s or "\n" in s:
                s = '"' + s.replace('"', '""') + '"'
            parts.append(s)
        return self.store_line(delim.join(parts))

    def store_var(self, value, full_objects=False):
        data = encode_variant(value, full_objects)
        return self.store_32(len(data)) and self._write(data)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class DirAccess(_ObjectMixin):
    """DirAccess over res:// (read only), user:// (read/write) and absolute OS paths (read; write only under user://)."""

    def __init__(self):
        self._path = ""
        self._iter = None
        self._names = []
        self._cur = ""
        self.include_hidden = False
        self.include_navigational = False

    # ---- helpers
    def _g(self, p=""):
        """OS path of `p` (relative to the current directory unless it is absolute / res:// / user://)."""
        if p.startswith(("res://", "user://", "/")):
            return globalize_path(p)
        return os.path.join(globalize_path(self._path), p)

    def _vpath(self, p):
        if p.startswith(("res://", "user://", "/")):
            return p
        return self._path.rstrip("/") + "/" + p if not self._path.endswith("://") else self._path + p

    @staticmethod
    def _writable(vpath):
        return not _is_res(vpath)

    @staticmethod
    def open(path):
        gp = globalize_path(path)
        if not os.path.isdir(gp):
            DirAccess._err = ERR_FILE_NOT_FOUND
            return None
        d = DirAccess()
        d._path = path.rstrip("/") if not path.endswith("://") else path
        DirAccess._err = OK
        return d

    _err = OK

    @staticmethod
    def get_open_error():
        return DirAccess._err

    @staticmethod
    def create_temp(prefix="", keep=False):
        p = tempfile.mkdtemp(prefix=prefix)
        d = DirAccess()
        d._path = p
        return d

    # ---- static helpers (absolute)
    @staticmethod
    def dir_exists_absolute(path):
        return os.path.isdir(globalize_path(path))

    @staticmethod
    def file_exists_absolute(path):
        return os.path.isfile(globalize_path(path))

    @staticmethod
    def make_dir_recursive_absolute(path):
        if _is_res(path):
            return ERR_CANT_CREATE
        os.makedirs(globalize_path(path), exist_ok=True)
        return OK

    @staticmethod
    def make_dir_absolute(path):
        if _is_res(path):
            return ERR_CANT_CREATE
        gp = globalize_path(path)
        if os.path.isdir(gp):
            return ERR_ALREADY_EXISTS
        try:
            os.mkdir(gp)
        except OSError:
            return ERR_CANT_CREATE
        return OK

    @staticmethod
    def remove_absolute(path):
        if _is_res(path):
            return ERR_UNAVAILABLE
        gp = globalize_path(path)
        try:
            os.rmdir(gp) if os.path.isdir(gp) else os.remove(gp)
        except OSError:
            return FAILED
        return OK

    @staticmethod
    def rename_absolute(from_, to):
        if _is_res(from_) or _is_res(to):
            return ERR_UNAVAILABLE
        try:
            os.rename(globalize_path(from_), globalize_path(to))
        except OSError:
            return FAILED
        return OK

    @staticmethod
    def copy_absolute(from_, to, chmod_flags=-1):
        if _is_res(to):
            return ERR_UNAVAILABLE
        import shutil
        try:
            shutil.copyfile(globalize_path(from_), globalize_path(to))
        except OSError:
            return FAILED
        return OK

    @staticmethod
    def get_files_at(path):
        d = DirAccess.open(path)
        return d.get_files() if d else PackedStringArray()

    @staticmethod
    def get_directories_at(path):
        d = DirAccess.open(path)
        return d.get_directories() if d else PackedStringArray()

    @staticmethod
    def get_drive_count():
        return 0

    @staticmethod
    def get_drive_name(idx):
        return ""

    # ---- listing
    def _list(self, want_dirs):
        gp = self._g()
        try:
            names = sorted(os.listdir(gp))
        except OSError:
            return PackedStringArray()
        out = PackedStringArray()
        for n in names:
            if n.startswith(".") and not self.include_hidden:
                continue
            if want_dirs == os.path.isdir(os.path.join(gp, n)):
                out.append(n)
        return out

    def get_files(self):
        return self._list(False)

    def get_directories(self):
        return self._list(True)

    def list_dir_begin(self):
        gp = self._g()
        try:
            names = sorted(os.listdir(gp))
        except OSError:
            return FAILED
        names = [n for n in names if self.include_hidden or not n.startswith(".")]
        if self.include_navigational:
            names = [".", ".."] + names
        self._names = names
        self._iter = iter(names)
        return OK

    def get_next(self):
        if self._iter is None:
            return ""
        self._cur = next(self._iter, "")
        return self._cur

    def current_is_dir(self):
        return bool(self._cur) and os.path.isdir(os.path.join(self._g(), self._cur))

    def list_dir_end(self):
        self._iter = None
        self._cur = ""

    # ---- navigation / queries
    def get_current_dir(self, include_drive=True):
        return self._path

    def change_dir(self, to_dir):
        np = to_dir if to_dir.startswith(("res://", "user://", "/")) else self._vpath(to_dir)
        if to_dir == "..":
            base = self._path
            if base.endswith("://"):
                return ERR_UNAVAILABLE
            np = base.rsplit("/", 1)[0] if "/" in base.replace("://", "") else base
            if np.endswith(":/"):
                np += "/"
        if not os.path.isdir(globalize_path(np)):
            return ERR_INVALID_PARAMETER
        self._path = np.rstrip("/") if not np.endswith("://") else np
        return OK

    def dir_exists(self, path):
        return os.path.isdir(self._g(path))

    def file_exists(self, path):
        return os.path.isfile(self._g(path))

    def is_link(self, path):
        return os.path.islink(self._g(path))

    def read_link(self, path):
        try:
            return os.readlink(self._g(path))
        except OSError:
            return ""

    def create_link(self, source, target):
        return ERR_UNAVAILABLE

    def is_bundle(self, path):
        return False

    def is_case_sensitive(self, path):
        return sys.platform != "darwin"

    def is_equivalent(self, path_a, path_b):
        return os.path.realpath(self._g(path_a)) == os.path.realpath(self._g(path_b))

    def get_space_left(self):
        try:
            st = os.statvfs(self._g())
            return st.f_bavail * st.f_frsize
        except OSError:
            return 0

    def get_filesystem_type(self):
        return "APFS" if sys.platform == "darwin" else "UNKNOWN"

    def get_current_drive(self):
        return 0

    def get_drive_label(self, idx):
        return ""

    def get_include_hidden(self):
        return self.include_hidden

    def set_include_hidden(self, enable):
        self.include_hidden = bool(enable)

    def get_include_navigational(self):
        return self.include_navigational

    def set_include_navigational(self, enable):
        self.include_navigational = bool(enable)

    # ---- modification (user:// and absolute OS paths only)
    def make_dir(self, path):
        v = self._vpath(path)
        if not self._writable(v):
            return ERR_CANT_CREATE
        gp = self._g(path)
        if os.path.isdir(gp):
            return ERR_ALREADY_EXISTS
        try:
            os.mkdir(gp)
        except OSError:
            return ERR_CANT_CREATE
        return OK

    def make_dir_recursive(self, path):
        v = self._vpath(path)
        if not self._writable(v):
            return ERR_CANT_CREATE
        os.makedirs(self._g(path), exist_ok=True)
        return OK

    def remove(self, path):
        v = self._vpath(path)
        if not self._writable(v):
            return ERR_UNAVAILABLE
        gp = self._g(path)
        try:
            os.rmdir(gp) if os.path.isdir(gp) else os.remove(gp)
        except OSError:
            return FAILED
        return OK

    def rename(self, from_, to):
        if not (self._writable(self._vpath(from_)) and self._writable(self._vpath(to))):
            return ERR_UNAVAILABLE
        try:
            os.rename(self._g(from_), self._g(to))
        except OSError:
            return FAILED
        return OK

    def copy(self, from_, to, chmod_flags=-1):
        if not self._writable(self._vpath(to)):
            return ERR_UNAVAILABLE
        import shutil
        try:
            shutil.copyfile(self._g(from_), self._g(to))
        except OSError:
            return FAILED
        return OK


# ----------------------------------------------------------------------------------------------------------------
# RegEx / RegExMatch (Python `re`; PCRE2 syntax that differs is not translated except named groups `(?<n>...)`)
# ----------------------------------------------------------------------------------------------------------------
def _pcre_to_py(pattern):
    # (?<name>...) -> (?P<name>...)   but keep lookbehind (?<= and (?<!
    return re.sub(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", pattern)


class RegExMatch(_ObjectMixin):
    def __init__(self, m, subject, names):
        self._m = m
        self.subject = subject
        self.names = Dictionary(names)
        self.strings = PackedStringArray([(m.group(i) if m.group(i) is not None else "") for i in range(m.re.groups + 1)])

    def get_subject(self):
        return self.subject

    def get_group_count(self):
        return self._m.re.groups

    def get_names(self):
        return Dictionary(self.names)

    def get_strings(self):
        return PackedStringArray(self.strings)

    def _idx(self, name):
        if isinstance(name, str):
            if name not in self._m.re.groupindex:
                return -1
            return self._m.re.groupindex[name]
        return name

    def get_string(self, name=0):
        i = self._idx(name)
        if i < 0 or i > self._m.re.groups:
            return ""
        s = self._m.group(i)
        return "" if s is None else s

    def get_start(self, name=0):
        i = self._idx(name)
        if i < 0 or i > self._m.re.groups:
            return -1
        return self._m.start(i)

    def get_end(self, name=0):
        i = self._idx(name)
        if i < 0 or i > self._m.re.groups:
            return -1
        return self._m.end(i)


class RegEx(_ObjectMixin):
    def __init__(self):
        self._re = None
        self._pat = ""

    @staticmethod
    def create_from_string(pattern, show_error=True):
        r = RegEx()
        if r.compile(pattern, show_error) != OK:
            return None
        return r

    def clear(self):
        self._re = None
        self._pat = ""

    def compile(self, pattern, show_error=True):
        self.clear()
        try:
            self._re = re.compile(_pcre_to_py(pattern))
        except re.error as e:
            if show_error:
                sys.stderr.write("ERROR: Compiling of regular expression failed: %s\n" % e)
            return FAILED
        self._pat = pattern
        return OK

    def is_valid(self):
        return self._re is not None

    def get_pattern(self):
        return self._pat

    def get_group_count(self):
        return self._re.groups if self._re else 0

    def get_names(self):
        if not self._re:
            return PackedStringArray()
        return PackedStringArray(sorted(self._re.groupindex, key=lambda n: self._re.groupindex[n]))

    def _names(self):
        return {i: n for n, i in self._re.groupindex.items()} if self._re else {}

    def _mk(self, m, subject):
        names = {n: i for n, i in self._re.groupindex.items()}
        return RegExMatch(m, subject, names)

    def search(self, subject, offset=0, end=-1):
        if not self._re:
            return fail("Condition \"!valid\" is true. Returning: Ref<RegExMatch>()")
        m = self._re.search(subject, offset, len(subject) if end < 0 else end)
        return self._mk(m, subject) if m else None

    def search_all(self, subject, offset=0, end=-1):
        if not self._re:
            fail("Condition \"!valid\" is true. Returning: Array()")
            return Array()
        out = Array()
        e = len(subject) if end < 0 else end
        pos = offset
        while pos <= e:
            m = self._re.search(subject, pos, e)
            if not m:
                break
            out.append(self._mk(m, subject))
            pos = m.end() if m.end() > m.start() else m.end() + 1
        return out

    def sub(self, subject, replacement, all=False, offset=0, end=-1):
        if not self._re:
            fail("Condition \"!valid\" is true. Returning: String()")
            return ""
        e = len(subject) if end < 0 else end
        # Godot expands $1 and ${name}; Python expects \1 and \g<name>
        def expand(m):
            def sub_group(mm):
                g = mm.group(1) if mm.group(1) is not None else mm.group(2)
                try:
                    idx = int(g)
                    return m.group(idx) or "" if idx <= m.re.groups else ""
                except ValueError:
                    return (m.group(g) or "") if g in m.re.groupindex else ""
            return re.sub(r"\$(?:(\d+)|\{(\w+)\})", sub_group, replacement)
        head, body, tail = subject[:offset], subject[offset:e], subject[e:]
        res = self._re.sub(expand, body, count=0 if all else 1)
        return head + res + tail


# ----------------------------------------------------------------------------------------------------------------
# Marshalls, HashingContext, ConfigFile
# ----------------------------------------------------------------------------------------------------------------
class _Marshalls(_ObjectMixin):
    def get_class(self):
        return "Marshalls"

    def variant_to_base64(self, variant, full_objects=False):
        return base64.b64encode(encode_variant(variant, full_objects)).decode("ascii")

    def base64_to_variant(self, base64_str, allow_objects=False):
        v, _ = decode_variant(base64.b64decode(base64_str), 0, allow_objects)
        return v

    def raw_to_base64(self, array):
        return base64.b64encode(bytes(array)).decode("ascii")

    def base64_to_raw(self, base64_str):
        try:
            return PackedByteArray(base64.b64decode(base64_str))
        except Exception:
            return PackedByteArray()

    def utf8_to_base64(self, utf8_str):
        return base64.b64encode(str.__str__(utf8_str).encode("utf-8")).decode("ascii")

    def base64_to_utf8(self, base64_str):
        try:
            return base64.b64decode(base64_str).decode("utf-8", errors="replace")
        except Exception:
            return ""


Marshalls = _Marshalls()


class HashingContext(_ObjectMixin):
    HASH_MD5, HASH_SHA1, HASH_SHA256 = 0, 1, 2

    def __init__(self):
        self._h = None

    def start(self, type_):
        name = {0: "md5", 1: "sha1", 2: "sha256"}.get(type_)
        if name is None:
            return ERR_INVALID_PARAMETER
        self._h = hashlib.new(name)
        return OK

    def update(self, chunk):
        if self._h is None:
            return ERR_UNAVAILABLE
        self._h.update(bytes(chunk))
        return OK

    def finish(self):
        if self._h is None:
            fail("Condition \"ctx == nullptr\" is true. Returning: PackedByteArray()")
            return PackedByteArray()
        r = PackedByteArray(self._h.digest())
        self._h = None
        return r


class ConfigFile(_ObjectMixin):
    """Minimal ConfigFile: INI-like sections; values are written/read as Godot variant text through gdrt.core."""

    def __init__(self):
        self._data = {}

    def set_value(self, section, key, value):
        if value is None:                                  # null erases the key
            if section in self._data:
                self._data[section].pop(key, None)
                if not self._data[section]:
                    del self._data[section]
            return
        if section not in self._data:
            if section == "":                              # section-less keys come first
                self._data = {"": {}, **self._data}
            else:
                self._data[section] = {}
        self._data[section][key] = value

    def get_value(self, section, key, default=None):
        if section not in self._data or key not in self._data[section]:
            if default is None:
                return fail("Couldn't find the given section \"%s\" and key \"%s\", and no default was given." % (section, key))
            return default
        return self._data[section][key]

    def has_section(self, section):
        return section in self._data

    def has_section_key(self, section, key):
        return section in self._data and key in self._data[section]

    def get_sections(self):
        return PackedStringArray(self._data.keys())

    def get_section_keys(self, section):
        return PackedStringArray(self._data.get(section, {}).keys())

    def erase_section(self, section):
        self._data.pop(section, None)

    def erase_section_key(self, section, key):
        if section in self._data:
            self._data[section].pop(key, None)

    def clear(self):
        self._data = {}

    def encode_to_text(self):
        core = _core()
        out = []
        first = True
        for sec, kv in self._data.items():
            if first:
                first = False
            else:
                out.append("\n")
            if sec:
                out.append("[%s]\n\n" % sec)
            for k, v in kv.items():
                out.append("%s=%s\n" % (k, core.var_to_str(v)))
        return "".join(out)

    def parse(self, data):
        core = _core()
        self._data = {}
        section = ""
        for ln, line in enumerate(data.split("\n"), 1):
            line = line.strip()
            if not line or line.startswith(";") or line.startswith("#"):
                continue
            if line.startswith("["):
                if not line.endswith("]"):
                    return ERR_PARSE_ERROR
                section = line[1:-1]
                continue
            if "=" not in line:
                return ERR_PARSE_ERROR
            k, v = line.split("=", 1)
            self._data.setdefault(section, {})[k.strip()] = core.str_to_var(v.strip())
        return OK

    def load(self, path):
        f = FileAccess.open(path, 1)
        if f is None:
            return FileAccess.get_open_error()
        return self.parse(f.get_as_text())

    def load_encrypted(self, path, key):
        raise GDError("ConfigFile encryption is not implemented in gdrt.")

    load_encrypted_pass = save_encrypted = save_encrypted_pass = load_encrypted

    def save(self, path):
        f = FileAccess.open(path, 2)
        if f is None:
            return FileAccess.get_open_error()
        f.store_string(self.encode_to_text())
        f.close()
        return OK


# ----------------------------------------------------------------------------------------------------------------
# Variant binary codec (core/io/marshalls.cpp).  Math types are 32 bit floats (real_t = float); the decoder also accepts
# the 64 bit flag.  Objects are not supported (they need the scene-stub layer).
# ----------------------------------------------------------------------------------------------------------------
_F64 = 1 << 16


def _pad4(n):
    return (4 - n % 4) % 4


def _enc_str(s):
    b = str.__str__(s).encode("utf-8")
    return struct.pack("<I", len(b)) + b + b"\0" * _pad4(len(b))


def _fl(vals):
    return struct.pack("<%df" % len(vals), *vals)


def encode_variant(value, allow_objects=False, _depth=0):
    """Variant -> bytes exactly as marshalls.cpp `encode_variant` (32 bit reals)."""
    if _depth > MAX_RECURSION_DEPTH:
        fail("Potential infinite recursion detected. Bailing.")
        return b""
    k = vtype(value)
    hdr = k
    if k == C.T_INT:
        if not (-2147483648 <= value <= 2147483647):
            hdr |= _F64
        body = struct.pack("<q", value) if hdr & _F64 else struct.pack("<I", value & 0xFFFFFFFF)
    elif k == C.T_FLOAT:
        try:
            wide = struct.unpack("<f", struct.pack("<f", value))[0] != value
        except OverflowError:
            wide = True
        if wide:
            hdr |= _F64
        body = struct.pack("<d", value) if hdr & _F64 else struct.pack("<f", value)
    elif k == C.T_NIL:
        body = b""
    elif k == C.T_BOOL:
        body = struct.pack("<I", 1 if value else 0)
    elif k in (C.T_STRING, C.T_STRING_NAME):
        body = _enc_str(value)
    elif k == C.T_NODE_PATH:
        s = str.__str__(value)
        absolute = s.startswith("/")
        subs = s.split(":")
        names = [n for n in subs[0].split("/") if n != ""] if subs[0] else []
        subnames = subs[1:]
        body = struct.pack("<III", len(names) | 0x80000000, len(subnames), 1 if absolute else 0)
        for n in names + subnames:
            body += _enc_str(n)
    elif k in (C.T_VECTOR2, C.T_VECTOR3, C.T_VECTOR4, C.T_QUATERNION, C.T_COLOR):
        names = {C.T_VECTOR2: "xy", C.T_VECTOR3: "xyz", C.T_VECTOR4: "xyzw", C.T_QUATERNION: "xyzw", C.T_COLOR: "rgba"}[k]
        body = _fl([getattr(value, c) for c in names])
    elif k in (C.T_VECTOR2I, C.T_VECTOR3I, C.T_VECTOR4I):
        names = {C.T_VECTOR2I: "xy", C.T_VECTOR3I: "xyz", C.T_VECTOR4I: "xyzw"}[k]
        body = struct.pack("<%di" % len(names), *[getattr(value, c) for c in names])
    elif k == C.T_RECT2:
        body = _fl([value.position.x, value.position.y, value.size.x, value.size.y])
    elif k == C.T_RECT2I:
        body = struct.pack("<4i", value.position.x, value.position.y, value.size.x, value.size.y)
    elif k == C.T_AABB:
        p, s = value.position, value.size
        body = _fl([p.x, p.y, p.z, s.x, s.y, s.z])
    elif k == C.T_PLANE:
        body = _fl([value.normal.x, value.normal.y, value.normal.z, value.d])
    elif k == C.T_TRANSFORM2D:
        body = _fl([value.x.x, value.x.y, value.y.x, value.y.y, value.origin.x, value.origin.y])
    elif k == C.T_BASIS:
        cols = (value.x, value.y, value.z)
        body = _fl([cols[j][i] for i in range(3) for j in range(3)])        # rows[i][j]
    elif k == C.T_TRANSFORM3D:
        b = value.basis
        cols = (b.x, b.y, b.z)
        body = _fl([cols[j][i] for i in range(3) for j in range(3)] + [value.origin.x, value.origin.y, value.origin.z])
    elif k == C.T_PROJECTION:
        cols = (value.x, value.y, value.z, value.w)
        body = _fl([cols[i][j] for i in range(4) for j in range(4)])
    elif k == C.T_RID:
        body = struct.pack("<Q", getattr(value, "id", 0))
    elif k == C.T_OBJECT:
        if value is None:
            return struct.pack("<I", C.T_NIL)
        fail("encode_variant of Objects is not supported in gdrt.")
        return struct.pack("<I", C.T_NIL)
    elif k == C.T_DICTIONARY:
        h = hdr
        kt, vt = value._kt, value._vt
        if kt and kt[0]:
            h |= (1 if not kt[1] else 2) << 16
        if vt and vt[0]:
            h |= (1 if not vt[1] else 2) << 18
        hdr = h
        body = b""
        if kt and kt[0]:
            body += struct.pack("<I", kt[0]) if not kt[1] else _enc_str(kt[1])
        if vt and vt[0]:
            body += struct.pack("<I", vt[0]) if not vt[1] else _enc_str(vt[1])
        body += struct.pack("<I", len(value))
        for kk, vv in dict.items(value):
            body += encode_variant(kk, allow_objects, _depth + 1) + encode_variant(vv, allow_objects, _depth + 1)
    elif k == C.T_ARRAY:
        t = value._t
        body = b""
        if t and t[0]:
            hdr |= (1 if not t[1] else 2) << 16
            body += struct.pack("<I", t[0]) if not t[1] else _enc_str(t[1])
        body += struct.pack("<I", len(value))
        for e in value:
            body += encode_variant(e, allow_objects, _depth + 1)
    elif k == C.T_PBA:
        body = struct.pack("<I", len(value)) + bytes(value) + b"\0" * _pad4(len(value))
    elif k == C.T_PIA32:
        body = struct.pack("<I", len(value)) + struct.pack("<%di" % len(value), *value)
    elif k == C.T_PIA64:
        body = struct.pack("<I", len(value)) + struct.pack("<%dq" % len(value), *value)
    elif k == C.T_PFA32:
        body = struct.pack("<I", len(value)) + struct.pack("<%df" % len(value), *value)
    elif k == C.T_PFA64:
        body = struct.pack("<I", len(value)) + struct.pack("<%dd" % len(value), *value)
    elif k == C.T_PSA:
        body = struct.pack("<I", len(value)) + b"".join(_enc_str(s) for s in value)
    elif k in (C.T_PV2A, C.T_PV3A, C.T_PV4A, C.T_PCA):
        body = struct.pack("<I", len(value)) + value._pack()
    else:
        fail("encode_variant: unsupported type %s." % C.type_name(k))
        return struct.pack("<I", C.T_NIL)
    return struct.pack("<I", hdr) + body


def decode_variant(buf, offset=0, allow_objects=False, _depth=0):
    """bytes -> (value, number_of_bytes_used).  Raises GDError on invalid data (like ERR_INVALID_DATA)."""
    buf = bytes(buf)
    if _depth > MAX_RECURSION_DEPTH:
        raise GDError("Variant is too deep. Bailing.")
    if len(buf) - offset < 4:
        raise GDError("Condition \"len < 4\" is true. Returning: ERR_INVALID_DATA")
    header = struct.unpack_from("<I", buf, offset)[0]
    k = header & 0xFF
    if k >= 39:
        raise GDError("Condition \"(header & HEADER_TYPE_MASK) >= Variant::VARIANT_MAX\" is true. Returning: ERR_INVALID_DATA")
    pos = offset + 4
    f64 = bool(header & _F64)

    def need(n):
        if len(buf) - pos < n:
            raise GDError("Condition \"len < %d\" is true. Returning: ERR_INVALID_DATA" % n)

    def rd(fmt):
        nonlocal pos
        n = struct.calcsize(fmt)
        need(n)
        r = struct.unpack_from(fmt, buf, pos)
        pos += n
        return r

    def rstr():
        nonlocal pos
        need(4)
        n = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        pad = _pad4(n)
        need(n + pad)
        s = buf[pos:pos + n].decode("utf-8", errors="replace")
        pos += n + pad
        return s

    def reals(n):
        return rd("<%d%s" % (n, "d" if f64 else "f"))

    V = C._valtype
    if k == C.T_NIL:
        v = None
    elif k == C.T_BOOL:
        v = bool(rd("<I")[0])
    elif k == C.T_INT:
        v = rd("<q")[0] if f64 else rd("<i")[0]
    elif k == C.T_FLOAT:
        v = rd("<d")[0] if f64 else rd("<f")[0]
    elif k == C.T_STRING:
        v = rstr()
    elif k == C.T_STRING_NAME:
        v = C._strtype("StringName")(rstr())
    elif k == C.T_NODE_PATH:
        nc, sc, fl = rd("<III")
        nc &= 0x7FFFFFFF
        names = [rstr() for _ in range(nc)]
        subs = [rstr() for _ in range(sc)]
        s = ("/" if fl & 1 else "") + "/".join(names) + "".join(":" + x for x in subs)
        v = C._strtype("NodePath")(s)
    elif k == C.T_VECTOR2:
        v = V("Vector2")(*reals(2))
    elif k == C.T_VECTOR3:
        v = V("Vector3")(*reals(3))
    elif k == C.T_VECTOR4:
        v = V("Vector4")(*reals(4))
    elif k == C.T_QUATERNION:
        v = V("Quaternion")(*reals(4))
    elif k == C.T_COLOR:
        v = V("Color")(*rd("<4f"))
    elif k == C.T_VECTOR2I:
        v = V("Vector2i")(*rd("<2i"))
    elif k == C.T_VECTOR3I:
        v = V("Vector3i")(*rd("<3i"))
    elif k == C.T_VECTOR4I:
        v = V("Vector4i")(*rd("<4i"))
    elif k == C.T_RECT2:
        x, y, w, h = reals(4)
        v = V("Rect2")(x, y, w, h)
    elif k == C.T_RECT2I:
        v = V("Rect2i")(*rd("<4i"))
    elif k == C.T_AABB:
        a = reals(6)
        v = V("AABB")(V("Vector3")(*a[:3]), V("Vector3")(*a[3:]))
    elif k == C.T_PLANE:
        a = reals(4)
        v = V("Plane")(V("Vector3")(*a[:3]), a[3])
    elif k == C.T_TRANSFORM2D:
        a = reals(6)
        v = V("Transform2D")(V("Vector2")(a[0], a[1]), V("Vector2")(a[2], a[3]), V("Vector2")(a[4], a[5]))
    elif k == C.T_BASIS:
        a = reals(9)
        Vec3 = V("Vector3")
        v = V("Basis")(Vec3(a[0], a[3], a[6]), Vec3(a[1], a[4], a[7]), Vec3(a[2], a[5], a[8]))
    elif k == C.T_TRANSFORM3D:
        a = reals(12)
        Vec3 = V("Vector3")
        v = V("Transform3D")(V("Basis")(Vec3(a[0], a[3], a[6]), Vec3(a[1], a[4], a[7]), Vec3(a[2], a[5], a[8])),
                             Vec3(a[9], a[10], a[11]))
    elif k == C.T_PROJECTION:
        a = reals(16)
        V4 = V("Vector4")
        v = V("Projection")(V4(*a[0:4]), V4(*a[4:8]), V4(*a[8:12]), V4(*a[12:16]))
    elif k == C.T_RID:
        v = rd("<Q")[0]
    elif k == C.T_OBJECT:
        raise GDError("decode_variant of Objects is not supported in gdrt.")
    elif k == C.T_DICTIONARY:
        kind_k = (header >> 16) & 3
        kind_v = (header >> 18) & 3
        kt = vt = None
        if kind_k:
            kt = (rd("<I")[0], "", None) if kind_k == 1 else (C.T_OBJECT, rstr(), None)
        if kind_v:
            vt = (rd("<I")[0], "", None) if kind_v == 1 else (C.T_OBJECT, rstr(), None)
        cnt = rd("<I")[0] & 0x7FFFFFFF
        d = C.Dictionary.typed(kt[0] if kt else 0, vt[0] if vt else 0, kt[1] if kt else "", None, vt[1] if vt else "", None)
        for _ in range(cnt):
            kk, n1 = decode_variant(buf, pos, allow_objects, _depth + 1)
            pos += n1
            vv, n2 = decode_variant(buf, pos, allow_objects, _depth + 1)
            pos += n2
            d[kk] = vv
        v = d
    elif k == C.T_ARRAY:
        kind = (header >> 16) & 3
        t = None
        if kind:
            t = (rd("<I")[0], "", None) if kind == 1 else (C.T_OBJECT, rstr(), None)
        cnt = rd("<I")[0] & 0x7FFFFFFF
        a = C.Array.typed(t[0], t[1], None) if t else C.Array()
        for _ in range(cnt):
            e, n1 = decode_variant(buf, pos, allow_objects, _depth + 1)
            pos += n1
            a.append(e)
        v = a
    elif k == C.T_PBA:
        n = rd("<I")[0]
        need(n + _pad4(n))
        v = PackedByteArray(buf[pos:pos + n])
        pos += n + _pad4(n)
    elif k in (C.T_PIA32, C.T_PIA64, C.T_PFA32, C.T_PFA64):
        cnt = rd("<I")[0]
        fmt, cls = {C.T_PIA32: ("i", C.PackedInt32Array), C.T_PIA64: ("q", C.PackedInt64Array),
                    C.T_PFA32: ("f", C.PackedFloat32Array), C.T_PFA64: ("d", C.PackedFloat64Array)}[k]
        v = cls._new(rd("<%d%s" % (cnt, fmt)))
    elif k == C.T_PSA:
        cnt = rd("<I")[0]
        v = PackedStringArray([rstr() for _ in range(cnt)])
    elif k in (C.T_PV2A, C.T_PV3A, C.T_PV4A, C.T_PCA):
        cnt = rd("<I")[0]
        cls = C._packed_class(k)
        n = cls._comps
        fmt = "d" if (f64 and k != C.T_PCA) else "f"
        vals = rd("<%d%s" % (cnt * n, fmt)) if cnt else ()
        v = cls._from_flat(vals)
    else:
        raise GDError("decode_variant: unsupported type %d." % k)
    return v, pos - offset

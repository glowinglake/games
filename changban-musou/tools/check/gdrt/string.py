"""gdrt.string: GDScript String / StringName / NodePath on top of Python `str`.

`STRING_METHODS[name]` is a plain function whose first argument is a Python str (or StringName/NodePath);
`scall(s, name, *args)` dispatches by name. `STRING_STATICS` holds `String.num(...)`, `String.chr(...)` ...
All behaviour is ported from core/string/ustring.cpp of Godot 4.8-stable (tools/check/data/src_ref/).
StringName and NodePath are str subclasses; every String method is also attached to StringName so `sn.length()`
works on an instance directly. NodePath gets its own 11 methods.
"""
import hashlib
import math
import struct

from . import core
from .core import GDError, engine_error, num, num_scientific, to_str, c_escape, i64, f32
from .errors import GDError as _GDError

_STR = str.__str__


def _s(x):
    """Plain Python str of a String/StringName/NodePath value."""
    return x if type(x) is str else _STR(x)


class StringName(str):
    __slots__ = ()

    def __repr__(self):
        return "&" + str.__repr__(self)


class NodePath(str):
    """NodePath: `a/b:prop` style path. Compares equal to the same str (a simplification: Godot compares only NodePath to NodePath)."""
    __slots__ = ()

    def __repr__(self):
        return "NodePath(%s)" % str.__repr__(self)

    # --- helpers
    def _parts(self):
        t = _STR(self)
        if ":" in t:
            names, _, subs = t.partition(":")
        else:
            names, subs = t, ""
        return names, subs

    def is_absolute(self):
        return _STR(self).startswith("/")

    def is_empty(self):
        return len(self) == 0

    def get_name_count(self):
        names, _ = self._parts()
        parts = [p for p in names.split("/") if p != ""]
        if names.startswith("/") and not parts:
            return 0
        return len(parts)

    def get_name(self, idx):
        names, _ = self._parts()
        parts = [p for p in names.split("/") if p != ""]
        if idx < 0 or idx >= len(parts):
            return engine_error("Index idx = %d is out of bounds (name_count = %d)." % (idx, len(parts)), StringName(""))
        return StringName(parts[idx])

    def get_concatenated_names(self):
        names, _ = self._parts()
        return StringName("/".join(p for p in names.split("/") if p != ""))

    def get_subname_count(self):
        _, subs = self._parts()
        return len([p for p in subs.split(":") if p != ""]) if subs else 0

    def get_subname(self, idx):
        _, subs = self._parts()
        parts = [p for p in subs.split(":") if p != ""]
        if idx < 0 or idx >= len(parts):
            return engine_error("Index idx = %d is out of bounds (subname_count = %d)." % (idx, len(parts)), StringName(""))
        return StringName(parts[idx])

    def get_concatenated_subnames(self):
        _, subs = self._parts()
        return StringName(":".join(p for p in subs.split(":") if p != ""))

    def get_as_property_path(self):
        names, subs = self._parts()
        if not subs:
            return NodePath(":" + names) if names else NodePath("")
        return NodePath(":" + names + ":" + subs if names else ":" + subs)

    def slice(self, begin, end=2147483647):
        names, subs = self._parts()
        parts = [p for p in names.split("/") if p != ""]
        total = len(parts) + (len([p for p in subs.split(":") if p]) if subs else 0)
        if begin < 0:
            begin += total
        if end < 0:
            end += total
        end = min(end, total)
        if begin < 0 or begin >= total or end <= begin:
            return NodePath("")
        allp = parts + ([p for p in subs.split(":") if p] if subs else [])
        sel = allp[begin:end]
        nn = max(0, len(parts) - begin)
        if begin >= len(parts):
            return NodePath(":" + ":".join(sel))
        names_sel = sel[:max(0, len(parts) - begin)]
        subs_sel = sel[len(names_sel):]
        out = "/".join(names_sel)
        if subs_sel:
            out += ":" + ":".join(subs_sel)
        return NodePath(out)

    def hash(self):
        return core.hash_djb2(_STR(self))


STRING_METHODS = {}
STRING_STATICS = {}


def _method(fn):
    name = fn.__name__
    assert name.startswith("s_"), name
    STRING_METHODS[name[2:]] = fn
    return fn


def _static(fn):
    STRING_STATICS[fn.__name__[3:]] = fn
    return fn


def _psa(items):
    try:
        from .containers import PackedStringArray
        return PackedStringArray(items)
    except ImportError:
        return list(items)


def _pba(data):
    try:
        from .containers import PackedByteArray
        return PackedByteArray(list(data))
    except ImportError:
        return list(data)


def _pfa64(items):
    try:
        from .containers import PackedFloat64Array
        return PackedFloat64Array(items)
    except ImportError:
        return list(items)


# ----------------------------------------------------------------------------------------------------------------
# character helpers (core/string/char_utils.h)
# ----------------------------------------------------------------------------------------------------------------
def _is_digit(c):
    return "0" <= c <= "9"


def _is_hex_digit(c):
    return "0" <= c <= "9" or "a" <= c <= "f" or "A" <= c <= "F"


def _is_ascii_ident(c):
    return "a" <= c <= "z" or "A" <= c <= "Z" or "0" <= c <= "9" or c == "_"


def _is_whitespace(c):
    o = ord(c)
    return (o == 0x20 or o == 0xA0 or o == 0x1680 or 0x2000 <= o <= 0x200B or o == 0x202F or o == 0x205F or o == 0x3000
            or o == 0x2028 or o == 0x2029 or 0x9 <= o <= 0xD or o == 0x85)


def _lower_c(c):
    r = c.lower()
    return r if len(r) == 1 else c


def _upper_c(c):
    r = c.upper()
    return r if len(r) == 1 else c


def _lower(s):
    return "".join([_lower_c(c) for c in s]) if not s.isascii() else s.lower()


def _upper(s):
    return "".join([_upper_c(c) for c in s]) if not s.isascii() else s.upper()


def _is_upper(c):
    return c.isupper() and c.lower() != c


def _is_lower(c):
    return c.islower() and c.upper() != c


def _is_uid_start(c):
    return c.isidentifier() and c != "_" or False


def _is_uid_continue(c):
    return ("a" + c).isidentifier()


# ----------------------------------------------------------------------------------------------------------------
# numbers <-> text
# ----------------------------------------------------------------------------------------------------------------
def str_to_int(s):
    """String::to_int: digits before the first '.', every other character ignored, '-' only toggles while nothing is read."""
    s = _s(s)
    if not s:
        return 0
    dot = s.find(".")
    to = dot if dot >= 0 else len(s)
    integer = 0
    digits = 0
    positive = True
    for i in range(to):
        c = s[i]
        if "0" <= c <= "9":
            if digits > 18:
                overflow = integer > 922337203685477580 or (integer == 922337203685477580 and ((positive and c > "7") or (not positive and c > "8")))
                if overflow:
                    return engine_error("Cannot represent %s as a 64-bit signed integer, since the value is %s." % (s, "too large" if positive else "too small") + ".",
                                        core.INT_MAX if positive else core.INT_MIN)
            integer = integer * 10 + (ord(c) - 48)
            digits += 1
        elif integer == 0 and c == "-":
            positive = not positive
    return integer if positive else core.i64(-integer)


_POW10 = (10.0, 100.0, 1.0e4, 1.0e8, 1.0e16, 1.0e32, 1.0e64, 1.0e128, 1.0e256)


def str_to_float(s, return_end=False):
    """String::to_float: a port of built_in_strtod (leading blanks, sign, digits, '.', exponent; junk after is ignored)."""
    s = _s(s)
    n = len(s)
    i = 0
    while i < n and s[i] in " \t\n":
        i += 1
    sign = False
    if i < n and s[i] == "-":
        sign = True
        i += 1
    elif i < n and s[i] == "+":
        i += 1
    start = i
    dec_pt = -1
    mant_size = 0
    j = i
    while True:
        c = s[j] if j < n else "\0"
        if not ("0" <= c <= "9"):
            if c != "." or dec_pt >= 0:
                break
            dec_pt = mant_size
        j += 1
        mant_size += 1
    p_exp = j
    if dec_pt < 0:
        dec_pt = mant_size
    else:
        mant_size -= 1
    if mant_size > 18:
        frac_exp = dec_pt - 18
        mant_size = 18
    else:
        frac_exp = dec_pt - mant_size
    if mant_size == 0:
        return (0.0, 0) if return_end else 0.0
    p = start
    frac1 = 0
    while mant_size > 9:
        c = s[p]
        p += 1
        if c == ".":
            c = s[p]
            p += 1
        frac1 = 10 * frac1 + (ord(c) - 48)
        mant_size -= 1
    frac2 = 0
    while mant_size > 0:
        c = s[p]
        p += 1
        if c == ".":
            c = s[p]
            p += 1
        frac2 = 10 * frac2 + (ord(c) - 48)
        mant_size -= 1
    fraction = (1.0e9 * frac1) + frac2
    p = p_exp
    exp = 0
    exp_sign = False
    end = p
    if p < n and s[p] in "Ee":
        p += 1
        if p < n and s[p] == "-":
            exp_sign = True
            p += 1
        elif p < n and s[p] == "+":
            p += 1
        if not (p < n and "0" <= s[p] <= "9"):
            p = p_exp
            end = p
            return (-fraction if sign else fraction, end) if return_end else (-fraction if sign else fraction)
        while p < n and "0" <= s[p] <= "9":
            exp = exp * 10 + (ord(s[p]) - 48)
            p += 1
    end = p
    exp = frac_exp - exp if exp_sign else frac_exp + exp
    if exp < 0:
        exp_sign = True
        exp = -exp
    else:
        exp_sign = False
    if exp > 511:
        exp = 511
    dbl_exp = 1.0
    k = 0
    while exp != 0:
        if exp & 1:
            dbl_exp *= _POW10[k]
        exp >>= 1
        k += 1
    if exp_sign:
        fraction /= dbl_exp
    else:
        fraction *= dbl_exp
    r = -fraction if sign else fraction
    return (r, end) if return_end else r


# ----------------------------------------------------------------------------------------------------------------
# sprintf / the `%` operator
# ----------------------------------------------------------------------------------------------------------------
def _vec_comps(v, count):
    names = "xyzw"[:count]
    return [float(getattr(v, nm)) for nm in names]


def sprintf(fmt, values):
    """String::sprintf: returns (error, text). error is False on success, then text is the result; else text is the message."""
    fmt = _s(fmt)
    n = len(values)
    used = [False] * n
    out = []
    in_format = False
    value_index = 0
    selected = -1
    min_chars = 0
    min_decimals = 0
    in_decimals = False
    zeros = False
    left = False
    sign_ = False
    unsigned = False

    def pad(text, width, ch=" "):
        k = width - len(text)
        if k > 0:
            return (text + ch * k) if left else (ch * k + text)
        return text

    for c in fmt:
        if in_format:
            if c == "%":
                out.append("%")
                in_format = False
            elif c in "doxX":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                v = values[index]
                if type(v) is not int and type(v) is not float:
                    return True, "a number is required"
                value = core.sat_i64(v) if type(v) is float else v
                base = {"d": 10, "o": 8, "x": 16, "X": 16}[c]
                cap = c == "X"
                if not unsigned:
                    digits = _int_to_base(abs(value), base, cap)
                else:
                    uv = value & 0xFFFFFFFFFFFFFFFF
                    if base == 16 and value < 0 and value >= -0x80000000:
                        uv &= 0xFFFFFFFF
                    digits = _int_to_base(uv, base, cap)
                number_len = len(digits)
                negative = value < 0 and not unsigned
                pad_chars = min_chars - 1 if (negative or sign_) else min_chars
                st = digits
                k = pad_chars - len(st)
                if k > 0:
                    pc = "0" if zeros else " "
                    st = (st + pc * k) if left else (pc * k + st)
                if sign_ or negative:
                    sc = "-" if negative else "+"
                    if left:
                        st = sc + st
                    else:
                        at = 0 if zeros else len(st) - number_len
                        st = st[:at] + sc + st[at:]
                out.append(st)
                if selected == -1:
                    value_index += 1
                used[index] = True
                in_format = False
            elif c == "f":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                v = values[index]
                if type(v) is not int and type(v) is not float:
                    return True, "a number is required"
                value = float(v)
                st, is_neg = _fmt_float(value, min_decimals, min_chars, zeros, left, sign_)
                out.append(st)
                if selected == -1:
                    value_index += 1
                used[index] = True
                in_format = False
            elif c == "v":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                k = core.typeof(values[index])
                if k in (core.TYPE_VECTOR2, core.TYPE_VECTOR2I):
                    count = 2
                elif k in (core.TYPE_VECTOR3, core.TYPE_VECTOR3I):
                    count = 3
                elif k in (core.TYPE_VECTOR4, core.TYPE_VECTOR4I):
                    count = 4
                else:
                    return True, "%v requires a vector type (Vector2/3/4/2i/3i/4i)"
                comps = _vec_comps(values[index], count)
                parts = []
                for val in comps:
                    body = num(abs(val), min_decimals)
                    finite = math.isfinite(val)
                    if finite:
                        body = _pad_decimals(body, min_decimals)
                    initial = len(body)
                    pcount = min_chars - 1 if val < 0 else min_chars
                    pc = "0" if (zeros and finite) else " "
                    kk = pcount - len(body)
                    if kk > 0:
                        body = (body + pc * kk) if left else (pc * kk + body)
                    if val < 0:
                        if left:
                            body = "-" + body
                        else:
                            at = 0 if zeros else len(body) - initial
                            body = body[:at] + "-" + body[at:]
                    parts.append(body)
                out.append("(" + ", ".join(parts) + ")")
                if selected == -1:
                    value_index += 1
                used[index] = True
                in_format = False
            elif c == "s":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                st = to_str(values[index])
                k = min_chars - len(st)
                if k > 0:
                    st = (st + " " * k) if left else (" " * k + st)
                out.append(st)
                if selected == -1:
                    value_index += 1
                used[index] = True
                in_format = False
            elif c == "c":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                v = values[index]
                if type(v) is int or type(v) is float:
                    iv = core.sat_i64(v) if type(v) is float else v
                    if iv < 0:
                        return True, "unsigned integer is lower than minimum"
                    if 0xD800 <= iv <= 0xDFFF:
                        return True, "unsigned integer is invalid Unicode character"
                    if iv > 0x10FFFF:
                        return True, "unsigned integer is greater than maximum"
                    st = chr(iv)
                elif core.typeof(v) == core.TYPE_STRING:
                    st = _s(v)
                    if len(st) != 1:
                        return True, "%c requires number or single-character string"
                else:
                    return True, "%c requires number or single-character string"
                k = min_chars - len(st)
                if k > 0:
                    st = (st + " " * k) if left else (" " * k + st)
                out.append(st)
                if selected == -1:
                    value_index += 1
                used[index] = True
                in_format = False
            elif c == "-":
                left = True
            elif c == "+":
                sign_ = True
            elif c == "u":
                unsigned = True
            elif "0" <= c <= "9":
                d = ord(c) - 48
                if in_decimals:
                    min_decimals = min_decimals * 10 + d
                else:
                    if c == "0" and min_chars == 0:
                        if not left:
                            zeros = True
                    else:
                        min_chars = min_chars * 10 + d
            elif c == "$":
                if min_chars > 0:
                    selected = min_chars - 1
                min_chars = 0
                zeros = False
            elif c == ".":
                if in_decimals:
                    return True, "too many decimal points in format"
                in_decimals = True
                min_decimals = 0
            elif c == "*":
                index = selected if selected >= 0 else value_index
                if index >= n:
                    return True, "not enough arguments for format string"
                v = values[index]
                k = core.typeof(v)
                if not (type(v) is int or type(v) is float) and k not in (
                        core.TYPE_VECTOR2, core.TYPE_VECTOR2I, core.TYPE_VECTOR3, core.TYPE_VECTOR3I,
                        core.TYPE_VECTOR4, core.TYPE_VECTOR4I):
                    return True, "* wants number or vector"
                size = core.sat_i64(v) if type(v) is float else (v if type(v) is int else int(v.x))
                if in_decimals:
                    min_decimals = size
                else:
                    min_chars = size
                if selected == -1:
                    value_index += 1
                used[index] = True
            else:
                return True, "unsupported format character"
        else:
            if c == "%":
                in_format = True
                min_chars = 0
                min_decimals = 6
                zeros = False
                left = False
                sign_ = False
                in_decimals = False
                selected = -1
            else:
                out.append(c)
    if in_format:
        return True, "incomplete format"
    for u in used:
        if not u:
            return True, "not all arguments converted during string formatting"
    return False, "".join(out)


def _int_to_base(v, base, cap):
    if v == 0:
        return "0"
    digs = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if cap else "0123456789abcdefghijklmnopqrstuvwxyz"
    out = []
    while v:
        v, r = divmod(v, base)
        out.append(digs[r])
    return "".join(reversed(out))


def _pad_decimals(s, digits):
    c = s.find(".")
    if c == -1:
        if digits <= 0:
            return s
        s += "."
        c = len(s) - 1
    else:
        if digits <= 0:
            return s[:c]
    if len(s) - (c + 1) > digits:
        return s[:c + digits + 1]
    return s + "0" * (digits - len(s) + (c + 1))


def _fmt_float(value, decimals, min_chars, zeros, left, show_sign):
    is_neg = math.copysign(1.0, value) < 0
    st = num(abs(value), decimals)
    finite = math.isfinite(value)
    if finite:
        st = _pad_decimals(st, decimals)
    initial = len(st)
    pad_chars = min_chars - 1 if (is_neg or show_sign) else min_chars
    pc = "0" if (zeros and finite) else " "
    k = pad_chars - len(st)
    if k > 0:
        st = (st + pc * k) if left else (pc * k + st)
    if show_sign or is_neg:
        sc = "-" if is_neg else "+"
        if left:
            st = sc + st
        else:
            at = 0 if zeros else len(st) - initial
            st = st[:at] + sc + st[at:]
    return st, is_neg


def format_op(fmt, args):
    """`fmt % args` (the String format operator)."""
    if core.typeof(args) == core.TYPE_ARRAY:
        values = list(args)
    else:
        values = [args]
    err, text = sprintf(fmt, values)
    if err:
        raise GDError("%s in operator '%%'." % text)
    return text


# ----------------------------------------------------------------------------------------------------------------
# String methods (XML order)
# ----------------------------------------------------------------------------------------------------------------
@_method
def s_begins_with(s, text):
    return _s(s).startswith(_s(text))


@_method
def s_bigrams(s):
    s = _s(s)
    n = len(s) - 1
    return _psa([s[i:i + 2] for i in range(n)] if n > 0 else [])


@_method
def s_bin_to_int(s):
    s = _s(s)
    if not s:
        return 0
    i = 0
    sign = 1
    if s[0] == "-":
        sign = -1
        i = 1
    if len(s) > 2 and s[i] == "0" and s[i + 1:i + 2].lower() == "b":
        i += 2
    val = 0
    for c in s[i:]:
        if c not in "01":
            return 0
        val = val * 2 + (ord(c) - 48)
        if sign == 1 and val > core.INT_MAX:
            return engine_error("Cannot represent %s as a 64-bit signed integer, since the value is too large." % s, core.INT_MAX)
        if sign == -1 and val > core.INT_MAX + 1:
            return engine_error("Cannot represent %s as a 64-bit signed integer, since the value is too small." % s, core.INT_MIN)
    return val * sign


@_method
def s_c_escape(s):
    return c_escape(_s(s))


@_method
def s_c_unescape(s):
    s = _s(s)
    for a, b in (("\\a", "\a"), ("\\b", "\b"), ("\\f", "\f"), ("\\n", "\n"), ("\\r", "\r"), ("\\t", "\t"), ("\\v", "\v"),
                 ("\\'", "'"), ('\\"', '"'), ("\\\\", "\\")):
        s = s.replace(a, b)
    return s


@_method
def s_capitalize(s):
    words = _separate_compound_words(_s(s)).strip(_STRIP_CHARS)
    ret = []
    for sl in words.split(" "):
        if sl:
            ret.append(_upper_c(sl[0]) + sl[1:])
    return " ".join(ret)


_STRIP_CHARS = "".join(chr(i) for i in range(33))


def _separate_compound_words(s):
    if not s:
        return s
    n = len(s)
    start = 0
    out = []
    prev_upper = _is_upper(s[0])
    prev_lower = _is_lower(s[0])
    prev_digit = _is_digit(s[0])
    for i in range(1, n):
        cu = _is_upper(s[i])
        cl = _is_lower(s[i])
        cd = _is_digit(s[i])
        nl = _is_lower(s[i + 1]) if i + 1 < n else False
        a = prev_lower and cu
        b = (prev_upper or prev_digit) and cu and nl
        c = prev_digit and cl and nl
        d = (prev_upper or prev_lower) and cd
        if a or b or c or d:
            out.append(s[start:i] + " ")
            start = i
        prev_upper, prev_lower, prev_digit = cu, cl, cd
    out.append(s[start:])
    t = "".join(out)
    t = "".join([" " if (_is_whitespace(c) or c == "_" or c in "-\u2010\u2011") else c for c in t])
    return _lower(t)


@_method
def s_casecmp_to(s, to):
    s = _s(s)
    to = _s(to)
    if s == to:
        return 0
    if not s:
        return -1
    if not to:
        return 1
    return -1 if s < to else 1


@_method
def s_nocasecmp_to(s, to):
    a = _upper(_s(s))
    b = _upper(_s(to))
    if not a and not b:
        return 0
    if not a:
        return -1
    if not b:
        return 1
    return 0 if a == b else (-1 if a < b else 1)


def _natural_cmp(a, b, fold):
    """naturalcasecmp_to_base / naturalnocasecmp_to_base."""
    if fold:
        a = a  # characters are compared through _upper below
    ia = 0
    ib = 0
    na = len(a)
    nb = len(b)

    def ch(x, i):
        return x[i] if i < len(x) else "\0"

    while ch(a, ia) == "." or ch(b, ib) == ".":
        if ch(a, ia) != ".":
            ia += 1
            return 1
        ia += 1
        if ch(b, ib) != ".":
            ib += 1
            return -1
        ib += 1
        if ib >= nb:
            return 1
        if ia >= na:
            return -1
    while ia < na:
        if ib >= nb:
            return 1
        ca = a[ia]
        cb = b[ib]
        if _is_digit(ca):
            if not _is_digit(cb):
                return -1
            # natural_cmp_common
            sa = ia
            sb = ib
            while ia < na and _is_digit(a[ia]):
                ia += 1
            while ib < nb and _is_digit(b[ib]):
                ib += 1
            while sa < ia and a[sa] == "0":
                sa += 1
            while sb < ib and b[sb] == "0":
                sb += 1
            la = ia - sa
            lb = ib - sb
            if la < lb:
                return -1
            if la > lb:
                return 1
            while sa != ia and sb != ib:
                if a[sa] < b[sb]:
                    return -1
                if a[sa] > b[sb]:
                    return 1
                sa += 1
                sb += 1
        elif _is_digit(cb):
            return 1
        else:
            xa = _upper_c(ca) if fold else ca
            xb = _upper_c(cb) if fold else cb
            if xa < xb:
                return -1
            if xa > xb:
                return 1
            ia += 1
            ib += 1
    if ib < nb:
        return -1
    return 0


@_method
def s_naturalcasecmp_to(s, to):
    return _natural_cmp(_s(s), _s(to), False)


@_method
def s_naturalnocasecmp_to(s, to):
    return _natural_cmp(_s(s), _s(to), True)


def _file_cmp(a, b, fold):
    ia = 0
    ib = 0
    na, nb = len(a), len(b)
    while True:
        ca = a[ia] if ia < na else "\0"
        cb = b[ib] if ib < nb else "\0"
        if (ca == "_" and cb != "\0") or (ca != "\0" and cb == "_"):
            if ca != "_":
                return -1 if ca == "." else 1, a, b
            if cb != "_":
                return 1 if cb == "." else -1, a, b
            ia += 1
            ib += 1
        else:
            break
    return 0, a[ia:], b[ib:]


@_method
def s_filecasecmp_to(s, to):
    r, a, b = _file_cmp(_s(s), _s(to), False)
    return r if r else _natural_cmp(a, b, False)


@_method
def s_filenocasecmp_to(s, to):
    r, a, b = _file_cmp(_s(s), _s(to), True)
    return r if r else _natural_cmp(a, b, True)


@_method
def s_contains(s, what):
    return s_find(s, what) != -1


@_method
def s_containsn(s, what):
    return s_findn(s, what) != -1


def _count(s, what, frm, to, ci):
    s = _s(s)
    what = _s(what)
    if not what:
        return 0
    n = len(s)
    k = len(what)
    if n < k:
        return 0
    if frm >= 0 and to >= 0:
        if to == 0:
            to = n
        elif frm >= to:
            return 0
        sub = s if (frm == 0 and to == n) else s_substr(s, frm, to - frm)
    else:
        return 0
    c = 0
    idx = 0
    while True:
        idx = s_findn(sub, what, idx) if ci else s_find(sub, what, idx)
        if idx == -1:
            break
        idx += k
        c += 1
    return c


@_method
def s_count(s, what, frm=0, to=0):
    return _count(s, what, frm, to, False)


@_method
def s_countn(s, what, frm=0, to=0):
    return _count(s, what, frm, to, True)


@_method
def s_dedent(s):
    s = _s(s)
    new = []
    indent = ""
    has_indent = False
    has_text = False
    line_start = 0
    indent_stop = -1
    n = len(s)
    for i in range(n):
        c = s[i]
        if c == "\n":
            if has_text:
                new.append(s_substr(s, indent_stop, i - indent_stop))
            new.append("\n")
            has_text = False
            line_start = i + 1
            indent_stop = -1
        elif not has_text:
            if ord(c) > 32:
                has_text = True
                if not has_indent:
                    has_indent = True
                    indent = s_substr(s, line_start, i - line_start)
                    indent_stop = i
            if has_indent and indent_stop < 0:
                j = i - line_start
                if j >= len(indent) or c != indent[j]:
                    indent_stop = i
    if has_text:
        new.append(s_substr(s, indent_stop, n - indent_stop))
    return "".join(new)


@_method
def s_ends_with(s, text):
    return _s(s).endswith(_s(text))


@_method
def s_erase(s, position, chars=1):
    s = _s(s)
    if position < 0:
        return engine_error("Invalid starting position for `String.erase()`: %d. Starting position must be positive or zero." % position, "")
    if chars < 0:
        return engine_error("Invalid character count for `String.erase()`: %d. Character count must be positive or zero." % chars, "")
    return s_left(s, position) + s_substr(s, position + chars)


def _cmp_find(a, b, ci):
    return _lower(a) == _lower(b) if ci else a == b


@_method
def s_find(s, what, frm=0):
    s = _s(s)
    what = _s(what)
    k = len(what)
    n = len(s)
    if frm < 0:
        frm = n - k + frm + 1
    if frm < 0 or frm > n - k or k == 0:
        return -1
    return s.find(what, frm)


@_method
def s_findn(s, what, frm=0):
    s = _s(s)
    what = _s(what)
    k = len(what)
    n = len(s)
    if frm < 0:
        frm = n - k + frm + 1
    if frm < 0 or frm > n - k or k == 0:
        return -1
    return _lower(s).find(_lower(what), frm)


@_method
def s_rfind(s, what, frm=-1):
    s = _s(s)
    what = _s(what)
    k = len(what)
    n = len(s)
    if frm < 0:
        frm = n - k + frm + 1
    if frm < 0 or frm > n - k or k == 0:
        return -1
    return s.rfind(what, 0, frm + k)


@_method
def s_rfindn(s, what, frm=-1):
    s = _s(s)
    what = _s(what)
    k = len(what)
    n = len(s)
    if frm < 0:
        frm = n - k + frm + 1
    if frm < 0 or frm > n - k or k == 0:
        return -1
    return _lower(s).rfind(_lower(what), 0, frm + k)


@_method
def s_format(s, values, placeholder="{_}"):
    s = _s(s)
    placeholder = _s(placeholder)
    new = s
    k = core.typeof(values)
    if k == core.TYPE_ARRAY:
        for i, v in enumerate(values):
            if core.typeof(v) == core.TYPE_ARRAY:
                if len(v) == 2:
                    new = s_replace(new, s_replace(placeholder, "_", to_str(v[0])), to_str(v[1]))
                else:
                    engine_error("Invalid format: the inner Array at index %d needs to contain only 2 elements, as a key-value pair." % i)
                continue
            val = to_str(v)
            if "_" in placeholder:
                new = s_replace(new, s_replace(placeholder, "_", str(i)), val)
            else:
                new = _replace_first(new, placeholder, val)
    elif k == core.TYPE_DICTIONARY:
        for key, val in values.items():
            new = s_replace(new, s_replace(placeholder, "_", to_str(key)), to_str(val))
    elif k == core.TYPE_OBJECT and values is not None:
        names = getattr(values, "_gd_property_names", None)
        if names is not None:
            for nm in names():
                ph = s_replace(placeholder, "_", nm)
                pos = s_find(new, ph)
                if pos != -1:
                    new = _replace_common(new, ph, to_str(getattr(values, nm)), False, pos)
    else:
        engine_error("Invalid type: use Array, Dictionary or Object.")
    return new


def _replace_first(s, key, with_):
    if not key or not s:
        return s
    i = s.find(key)
    if i < 0:
        return s
    return s[:i] + with_ + s[i + len(key):]


def _replace_common(s, key, with_, ci, frm=0):
    if not key or not s:
        return s
    if not ci:
        if frm == 0:
            return s.replace(key, with_)
        return s[:frm] + s[frm:].replace(key, with_)
    low = _lower(s)
    lk = _lower(key)
    out = []
    last = 0
    pos = frm
    k = len(key)
    while True:
        i = low.find(lk, pos)
        if i < 0:
            break
        out.append(s[last:i])
        out.append(with_)
        last = i + k
        pos = last
    out.append(s[last:])
    return "".join(out)


@_method
def s_get_base_dir(s):
    s = _s(s)
    end = 0
    basepos = s.find("://")
    if basepos != -1:
        end = basepos + 3
    if end == 0:
        basepos = s.find(":/")
        if basepos == -1:
            basepos = s.find(":\\")
        if basepos != -1:
            end = basepos + 2
    if end == 0 and _is_network_share(s):
        basepos = s_find_char(s, "/", 2)
        if basepos == -1:
            basepos = s_find_char(s, "\\", 2)
        servpos = s_find_char(s, "/", basepos + 1)
        if servpos == -1:
            servpos = s_find_char(s, "\\", basepos + 1)
        if servpos != -1:
            end = servpos + 1
    if end == 0 and s.startswith("/"):
        end = 1
    if end != 0:
        rs = s[end:]
        base = s[:end]
    else:
        rs = s
        base = ""
    sep = max(rs.rfind("/"), rs.rfind("\\"))
    if sep == -1:
        return base
    return base + rs[:sep]


def s_find_char(s, ch, frm=0):
    if frm < 0 or frm >= len(s):
        return -1
    return s.find(ch, frm)


def _is_network_share(s):
    return s.startswith("//") or s.startswith("\\\\")


@_method
def s_get_basename(s):
    s = _s(s)
    pos = s.rfind(".")
    if pos < 0 or pos < max(s.rfind("/"), s.rfind("\\")):
        return s
    return s[:pos]


@_method
def s_get_extension(s):
    s = _s(s)
    pos = s.rfind(".")
    if pos < 0 or pos < max(s.rfind("/"), s.rfind("\\")):
        return ""
    return s[pos + 1:]


@_method
def s_get_file(s):
    s = _s(s)
    sep = max(s.rfind("/"), s.rfind("\\"))
    if sep == -1:
        return s
    return s[sep + 1:]


@_method
def s_get_slice(s, delimiter, slice):
    s = _s(s)
    delimiter = _s(delimiter)
    if not s or not delimiter:
        return ""
    if slice < 0:
        return ""
    if s.find(delimiter) == -1:
        return s
    parts = s.split(delimiter)
    return parts[slice] if slice < len(parts) else ""


@_method
def s_get_slice_count(s, delimiter):
    s = _s(s)
    delimiter = _s(delimiter)
    if not s or not delimiter:
        return 0
    return s.count(delimiter) + 1


@_method
def s_get_slicec(s, delimiter, slice):
    s = _s(s)
    if not s or slice < 0:
        return ""
    parts = s.split(chr(delimiter))
    return parts[slice] if slice < len(parts) else ""


@_method
def s_hash(s):
    return core.hash_djb2(_s(s))


@_method
def s_hex_decode(s):
    s = _s(s)
    if len(s) % 2 != 0:
        return engine_error("Hexadecimal string of odd length.", _pba([]))
    try:
        return _pba(bytes.fromhex(s))
    except ValueError:
        return engine_error("Invalid hexadecimal character in string.", _pba([]))


@_method
def s_hex_to_int(s):
    s = _s(s)
    if not s:
        return 0
    i = 0
    sign = 1
    if s[0] == "-":
        sign = -1
        i = 1
    if len(s) > 2 and s[i] == "0" and s[i + 1:i + 2].lower() == "x":
        i += 2
    val = 0
    for ch in s[i:]:
        c = ch.lower()
        if "0" <= c <= "9":
            d = ord(c) - 48
        elif "a" <= c <= "f":
            d = ord(c) - 97 + 10
        else:
            return engine_error('Invalid hexadecimal notation character "%s" (U+%04X) in string "%s".' % (ch, ord(ch), s), 0)
        val = val * 16 + d
        if sign == 1 and val > core.INT_MAX:
            return engine_error("Cannot represent %s as a 64-bit signed integer, since the value is too large." % s, core.INT_MAX)
        if sign == -1 and val > core.INT_MAX + 1:
            return engine_error("Cannot represent %s as a 64-bit signed integer, since the value is too small." % s, core.INT_MIN)
    return val * sign


@_method
def s_indent(s, prefix):
    s = _s(s)
    prefix = _s(prefix)
    out = []
    line_start = 0
    for i, c in enumerate(s):
        if c == "\n":
            if i == line_start:
                out.append(c)
            else:
                out.append(prefix + s[line_start:i + 1])
            line_start = i + 1
    if line_start != len(s):
        out.append(prefix + s[line_start:])
    return "".join(out)


@_method
def s_insert(s, position, what):
    s = _s(s)
    what = _s(what)
    if not what or position < 0:
        return s
    if position > len(s):
        position = len(s)
    return s[:position] + what + s[position:]


@_method
def s_is_absolute_path(s):
    s = _s(s)
    if len(s) > 1:
        return s[0] == "/" or s[0] == "\\" or ":/" in s or ":\\" in s
    if len(s) == 1:
        return s[0] == "/" or s[0] == "\\"
    return False


@_method
def s_is_empty(s):
    return len(s) == 0


@_method
def s_is_relative_path(s):
    return not s_is_absolute_path(s)


def _subseq(s, t, ci):
    if not s:
        return True
    if len(s) > len(t):
        return False
    i = 0
    for c in t:
        a = _lower_c(s[i]) if ci else s[i]
        b = _lower_c(c) if ci else c
        if a == b:
            i += 1
            if i == len(s):
                return True
    return False


@_method
def s_is_subsequence_of(s, text):
    return _subseq(_s(s), _s(text), False)


@_method
def s_is_subsequence_ofn(s, text):
    return _subseq(_s(s), _s(text), True)


@_method
def s_is_valid_ascii_identifier(s):
    s = _s(s)
    if not s or _is_digit(s[0]):
        return False
    return all(_is_ascii_ident(c) for c in s)


@_method
def s_is_valid_filename(s):
    s = _s(s)
    stripped = s.strip(_STRIP_CHARS)
    if s != stripped or not stripped:
        return False
    return not any(ch in stripped for ch in (":", "/", "\\", "?", "*", '"', "|", "%", "<", ">"))


@_method
def s_is_valid_float(s):
    s = _s(s)
    n = len(s)
    if n == 0:
        return False
    i = 0
    if s[0] in "+-":
        i = 1
    exponent = period = sign_found = exp_values = numbers = False
    for c in s[i:]:
        if _is_digit(c):
            if exponent:
                exp_values = True
            else:
                numbers = True
        elif numbers and not exponent and c in "eE":
            exponent = True
        elif not period and not exponent and c == ".":
            period = True
        elif c in "-+" and exponent and not exp_values and not sign_found:
            sign_found = True
        else:
            return False
    return numbers


@_method
def s_is_valid_hex_number(s, with_prefix=False):
    s = _s(s)
    n = len(s)
    if n == 0:
        return False
    frm = 0
    if n != 1 and s[0] in "+-":
        frm = 1
    if with_prefix:
        if n < 3:
            return False
        if s[frm] != "0" or s[frm + 1] != "x":
            return False
        frm += 2
    if frm == n:
        return False
    return all(_is_hex_digit(c) for c in s[frm:])


@_method
def s_is_valid_html_color(s):
    s = _s(s)
    if not s:
        return False
    if s[0] == "#":
        s = s[1:]
    if len(s) not in (3, 4, 6, 8):
        return False
    return all(_is_hex_digit(c) for c in s)


@_method
def s_is_valid_identifier(s):
    return s_is_valid_ascii_identifier(s)


@_method
def s_is_valid_int(s):
    s = _s(s)
    n = len(s)
    if n == 0:
        return False
    frm = 1 if (n != 1 and s[0] in "+-") else 0
    return all(_is_digit(c) for c in s[frm:])


@_method
def s_is_valid_ip_address(s):
    import ipaddress
    try:
        ipaddress.ip_address(_s(s))
        return True
    except ValueError:
        return False


@_method
def s_is_valid_unicode_identifier(s):
    s = _s(s)
    if not s:
        return False
    if not (s[0] == "_" or s[0].isidentifier()):
        return False
    return all(_is_uid_continue(c) for c in s[1:])


@_method
def s_join(s, parts):
    s = _s(s)
    out = []
    for p in parts:
        if core.typeof(p) not in (core.TYPE_STRING, core.TYPE_STRING_NAME):
            raise GDError("Invalid type in function 'join': cannot convert element of type %s to String." % core.type_name_of(p))
        out.append(_s(p))
    return s.join(out)


@_method
def s_json_escape(s):
    s = _s(s)
    for a, b in (("\\", "\\\\"), ("\b", "\\b"), ("\f", "\\f"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("\v", "\\v"), ('"', '\\"')):
        s = s.replace(a, b)
    return s


@_method
def s_left(s, length):
    s = _s(s)
    if length < 0:
        length = len(s) + length
    if length <= 0:
        return ""
    if length >= len(s):
        return s
    return s[:length]


@_method
def s_length(s):
    return len(s)


@_method
def s_lpad(s, min_length, character=" "):
    s = _s(s)
    pad = min_length - len(s)
    if pad > 0:
        return _s(character) * pad + s
    return s


@_method
def s_rpad(s, min_length, character=" "):
    s = _s(s)
    pad = min_length - len(s)
    if pad > 0:
        return s + _s(character) * pad
    return s


@_method
def s_lstrip(s, chars):
    s = _s(s)
    chars = _s(chars)
    i = 0
    while i < len(s) and s[i] in chars:
        i += 1
    return s[i:]


@_method
def s_rstrip(s, chars):
    s = _s(s)
    chars = _s(chars)
    j = len(s)
    while j > 0 and s[j - 1] in chars:
        j -= 1
    return s[:j]


def _wild(p, s, ci):
    # recursive wildcard matcher of String::match (the pattern chars '*' and '?')
    pi = 0
    si = 0
    np_ = len(p)
    ns = len(s)

    def rec(pi, si):
        while True:
            if pi >= np_:
                return si >= ns
            c = p[pi]
            if c == "*":
                return rec(pi + 1, si) or (si < ns and rec(pi, si + 1))
            if c == "?":
                if si < ns and s[si] != ".":
                    pi += 1
                    si += 1
                    continue
                return False
            if si < ns and ((s[si] == c) if not ci else (_upper_c(s[si]) == _upper_c(c))):
                pi += 1
                si += 1
                continue
            return False

    return rec(0, 0)


@_method
def s_match(s, expr):
    s = _s(s)
    expr = _s(expr)
    if not expr or not s:
        return False
    return _wild(expr, s, False)


@_method
def s_matchn(s, expr):
    s = _s(s)
    expr = _s(expr)
    if not expr or not s:
        return False
    return _wild(expr, s, True)


def _hash_buf(name, s):
    return getattr(hashlib, name)(_s(s).encode("utf-8", "surrogatepass")).digest()


@_method
def s_md5_buffer(s):
    return _pba(_hash_buf("md5", s))


@_method
def s_md5_text(s):
    return _hash_buf("md5", s).hex()


@_method
def s_sha1_buffer(s):
    return _pba(_hash_buf("sha1", s))


@_method
def s_sha1_text(s):
    return _hash_buf("sha1", s).hex()


@_method
def s_sha256_buffer(s):
    return _pba(_hash_buf("sha256", s))


@_method
def s_sha256_text(s):
    return _hash_buf("sha256", s).hex()


@_method
def s_pad_decimals(s, digits):
    return _pad_decimals(_s(s), digits)


@_method
def s_pad_zeros(s, digits):
    s = _s(s)
    end = s.find(".")
    if end == -1:
        end = len(s)
    if end == 0:
        return s
    begin = 0
    while begin < end and not _is_digit(s[begin]):
        begin += 1
    zeros = digits - (end - begin)
    if zeros <= 0:
        return s
    return s[:begin] + "0" * zeros + s[begin:]


@_method
def s_path_join(s, path):
    s = _s(s)
    path = _s(path)
    if not s:
        return path
    if s[-1] == "/" or (path and path[0] == "/"):
        return s + path
    return s + "/" + path


@_method
def s_remove_char(s, what):
    s = _s(s)
    if what == 0:
        return s
    return s.replace(chr(what), "")


@_method
def s_remove_chars(s, chars):
    s = _s(s)
    chars = _s(chars)
    if not chars:
        return s
    return "".join(c for c in s if c not in chars)


@_method
def s_repeat(s, count):
    if count < 0:
        return engine_error("Parameter count should be a positive number.", "")
    return _s(s) * count


@_method
def s_replace(s, what, forwhat):
    return _replace_common(_s(s), _s(what), _s(forwhat), False)


@_method
def s_replacen(s, what, forwhat):
    return _replace_common(_s(s), _s(what), _s(forwhat), True)


@_method
def s_replace_char(s, key, with_):
    s = _s(s)
    if with_ == 0:
        return engine_error("`with` must not be the NUL character.", s)
    if key == 0:
        return s
    return s.replace(chr(key), chr(with_))


@_method
def s_replace_chars(s, keys, with_):
    s = _s(s)
    keys = _s(keys)
    if with_ == 0:
        return engine_error("`with` must not be the NUL character.", s)
    w = chr(with_)
    return "".join([w if c in keys else c for c in s])


@_method
def s_reverse(s):
    return _s(s)[::-1]


@_method
def s_right(s, length):
    s = _s(s)
    if length < 0:
        length = len(s) + length
    if length <= 0:
        return ""
    if length >= len(s):
        return s
    return s[len(s) - length:]


def _split(s, splitter, allow_empty, maxsplit):
    ret = []
    n = len(s)
    if n == 0:
        if allow_empty:
            ret.append("")
        return ret
    frm = 0
    while True:
        if not splitter:
            end = frm + 1
        else:
            end = s.find(splitter, frm)
            if end < 0:
                end = n
        if allow_empty or end > frm:
            if maxsplit <= 0:
                ret.append(s[frm:end])
            else:
                if maxsplit == len(ret):
                    ret.append(s[frm:])
                    break
                ret.append(s[frm:end])
        if end == n:
            break
        frm = end + len(splitter)
    return ret


@_method
def s_split(s, delimiter="", allow_empty=True, maxsplit=0):
    return _psa(_split(_s(s), _s(delimiter), allow_empty, maxsplit))


@_method
def s_rsplit(s, delimiter="", allow_empty=True, maxsplit=0):
    s = _s(s)
    splitter = _s(delimiter)
    ret = []
    remaining = len(s)
    k = len(splitter)
    while True:
        if remaining < k or (maxsplit > 0 and maxsplit == len(ret)):
            if allow_empty or remaining > 0:
                ret.append(s[:remaining])
            break
        if k == 0:
            left_edge = remaining - 1
            if left_edge == 0:
                left_edge -= 1
        else:
            left_edge = s_rfind(s, splitter, remaining - k)
        if left_edge < 0:
            ret.append(s[:remaining])
            break
        start = left_edge + k
        if allow_empty or start < remaining:
            ret.append(s[start:remaining])
        remaining = left_edge
    ret.reverse()
    return _psa(ret)


@_method
def s_split_floats(s, delimiter, allow_empty=True):
    s = _s(s)
    splitter = _s(delimiter)
    ret = []
    n = len(s)
    if n == 0:
        return _pfa64(ret)
    frm = 0
    while True:
        end = s_find(s, splitter, frm)
        if end < 0:
            end = n
        if allow_empty or end > frm:
            ret.append(str_to_float(s[frm:end]))
        if end == n:
            break
        frm = end + len(splitter)
    return _pfa64(ret)


@_method
def s_similarity(s, text):
    s = _s(s)
    text = _s(text)
    if s == text:
        return 1.0
    if len(s) < 2 or len(text) < 2:
        return 0.0
    src = len(s) - 1
    tgt = len(text) - 1
    inter = 0
    for i in range(src):
        a, b = s[i], s[i + 1]
        for j in range(tgt):
            if a == text[j] and b == text[j + 1]:
                inter += 1
                break
    return f32((2.0 * inter) / (src + tgt))


def _simplify_dirs(dirs, absolute):
    i = 0
    while i < len(dirs):
        d = dirs[i]
        if d == ".":
            del dirs[i]
            i -= 1
        elif d == "..":
            if i != 0 and dirs[i - 1] != "..":
                del dirs[i]
                del dirs[i - 1]
                i -= 2
            elif absolute and i == 0:
                del dirs[i]
                i -= 1
        i += 1
    return dirs




def _simplify_path(orig):
    if True:
        absolute = s_is_absolute_path(orig) and not orig.startswith("res://")
        s = orig
        drive = ""
        p = s.find("://")
        found = False
        if p > 0 and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") for c in s[:p]):
            found = True
            drive = s[:p + 3]
            s = s[p + 3:]
        if not found:
            if _is_network_share(s):
                drive = s[:2]
                s = s[2:]
            elif s.startswith("/") or s.startswith("\\"):
                drive = s[:1]
                s = s[1:]
            else:
                p = s.find(":/")
                if p == -1:
                    p = s.find(":\\")
                if p != -1 and p < s.find("/"):
                    drive = s[:p + 2]
                    s = s[p + 2:]
        s = s.replace("\\", "/")
        while True:
            c2 = s.replace("//", "/")
            if c2 == s:
                break
            s = c2
        dirs = [d for d in s.split("/") if d != ""]
        return drive + "/".join(_simplify_dirs(dirs, absolute))


@_method
def s_simplify_path(s):
    return _simplify_path(_s(s))


@_method
def s_strip_edges(s, left=True, right=True):
    s = _s(s)
    n = len(s)
    beg = 0
    end = n
    if left:
        while beg < n and ord(s[beg]) <= 32:
            beg += 1
    if right:
        while end > 0 and ord(s[end - 1]) <= 32:
            end -= 1
    if beg >= end:
        return ""
    return s[beg:end]


@_method
def s_strip_escapes(s):
    return "".join(c for c in _s(s) if ord(c) >= 32)


@_method
def s_substr(s, frm, len_=-1):
    s = _s(s)
    n = len(s)
    if len_ == -1:
        len_ = n - frm
    if n == 0 or frm < 0 or frm >= n or len_ <= 0:
        return ""
    return s[frm:frm + len_]


@_method
def s_to_ascii_buffer(s):
    s = _s(s)
    out = []
    for c in s:
        o = ord(c)
        if o <= 0x7F:
            out.append(o)
        else:
            engine_error("Invalid unicode codepoint (%x), cannot represent as ASCII/Latin-1" % o)
            out.append(0x20)
    return _pba(out)


@_method
def s_to_camel_case(s):
    words = _separate_compound_words(_s(s)).strip(_STRIP_CHARS)
    out = []
    for i, sl in enumerate(words.split(" ") if words else []):
        if sl:
            out.append((_lower_c(sl[0]) if i == 0 else _upper_c(sl[0])) + sl[1:])
    return "".join(out)


@_method
def s_to_float(s):
    return str_to_float(s) if len(s) else 0.0


@_method
def s_to_int(s):
    return str_to_int(s)


@_method
def s_to_kebab_case(s):
    return _separate_compound_words(_s(s)).replace(" ", "-")


@_method
def s_to_lower(s):
    return _lower(_s(s))


@_method
def s_to_multibyte_char_buffer(s, encoding=""):
    return _pba(_s(s).encode("utf-8", "replace"))


@_method
def s_to_pascal_case(s):
    words = _separate_compound_words(_s(s)).strip(_STRIP_CHARS)
    out = []
    for sl in words.split(" ") if words else []:
        if sl:
            out.append(_upper_c(sl[0]) + sl[1:])
    return "".join(out)


@_method
def s_to_snake_case(s):
    return _separate_compound_words(_s(s)).replace(" ", "_")


@_method
def s_to_upper(s):
    return _upper(_s(s))


@_method
def s_to_utf8_buffer(s):
    return _pba(_s(s).encode("utf-8", "surrogatepass"))


@_method
def s_to_utf16_buffer(s):
    return _pba(_s(s).encode("utf-16-le", "surrogatepass"))


@_method
def s_to_utf32_buffer(s):
    return _pba(_s(s).encode("utf-32-le", "surrogatepass"))


@_method
def s_to_wchar_buffer(s):
    return _pba(_s(s).encode("utf-32-le", "surrogatepass"))


@_method
def s_trim_prefix(s, prefix):
    s = _s(s)
    prefix = _s(prefix)
    return s[len(prefix):] if prefix and s.startswith(prefix) else s


@_method
def s_trim_suffix(s, suffix):
    s = _s(s)
    suffix = _s(suffix)
    return s[:len(s) - len(suffix)] if suffix and s.endswith(suffix) else s


@_method
def s_unicode_at(s, at):
    s = _s(s)
    if at < 0 or at >= len(s):
        return engine_error("Index at = %d is out of bounds (length = %d)." % (at, len(s)), 0)
    return ord(s[at])


@_method
def s_uri_decode(s):
    src = _s(s).encode("utf-8", "surrogatepass")
    res = bytearray()
    i = 0
    n = len(src)
    hexd = b"0123456789abcdefABCDEF"
    while i < n:
        b = src[i]
        if b == 0x25 and i + 2 < n:
            o1 = src[i + 1]
            if o1 in hexd:
                o2 = src[i + 2]
                if o2 in hexd:
                    res.append(int(bytes([o1, o2]).decode(), 16))
                    i += 2
            else:
                res.append(b)
        elif b == 0x2B:
            res.append(0x20)
        else:
            res.append(b)
        i += 1
    return res.decode("utf-8", "replace")


@_method
def s_uri_encode(s):
    res = []
    for b in _s(s).encode("utf-8", "surrogatepass"):
        c = chr(b)
        if c in ".-~" or _is_ascii_ident(c):
            res.append(c)
        else:
            res.append("%%%02X" % b)
    return "".join(res)


@_method
def s_uri_file_decode(s):
    src = _s(s).encode("utf-8", "surrogatepass")
    res = bytearray()
    i = 0
    n = len(src)
    hexd = b"0123456789abcdefABCDEF"
    while i < n:
        b = src[i]
        if b == 0x25 and i + 2 < n:
            o1 = src[i + 1]
            if o1 in hexd:
                o2 = src[i + 2]
                if o2 in hexd:
                    res.append(int(bytes([o1, o2]).decode(), 16))
                    i += 2
            else:
                res.append(b)
        else:
            res.append(b)
        i += 1
    return res.decode("utf-8", "replace")


@_method
def s_validate_filename(s):
    name = _s(s).strip(_STRIP_CHARS)
    for ch in (":", "/", "\\", "?", "*", '"', "|", "%", "<", ">"):
        name = name.replace(ch, "_")
    return name


@_method
def s_validate_node_name(s):
    return "".join("_" if c in '.:@/"%' else c for c in _s(s))


@_method
def s_xml_escape(s, escape_quotes=False):
    s = _s(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if escape_quotes:
        s = s.replace("'", "&apos;").replace('"', "&quot;")
    return s


@_method
def s_xml_unescape(s):
    s = _s(s)
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c != "&":
            out.append(c)
            i += 1
            continue
        rest = n - i
        eat = 1
        ch = c
        if rest >= 4 and s[i + 1] == "#":
            val = 0
            ok = False
            overflow = False
            if s[i + 2] == "x":
                j = i + 3
                e = j
                while j < n:
                    e = j + 1
                    ct = s[j]
                    if ct == ";":
                        break
                    if not _is_hex_digit(ct):
                        break
                    val = (val << 4) | int(ct, 16)
                    if val > 0xFFFFFFFF:
                        overflow = True
                        break
                    j += 1
                eat = e - i
            else:
                j = i + 2
                e = j
                while j < n:
                    e = j + 1
                    ct = s[j]
                    if ct == ";" or not _is_digit(ct):
                        break
                    j += 1
                eat = e - i
                if s[i + eat - 1] == ";":
                    v = str_to_int(s[i + 2:i + eat - 1])
                    if 0 < v <= 0xFFFFFFFF:
                        val = v
                    else:
                        overflow = True
            if val == 0 or overflow or s[i + eat - 1] != ";" or val > 0x10FFFF:
                eat = 1
                ch = c
            else:
                ch = chr(val)
        elif s.startswith("&gt;", i):
            ch, eat = ">", 4
        elif s.startswith("&lt;", i):
            ch, eat = "<", 4
        elif s.startswith("&amp;", i):
            ch, eat = "&", 5
        elif s.startswith("&quot;", i):
            ch, eat = '"', 6
        elif s.startswith("&apos;", i):
            ch, eat = "'", 6
        out.append(ch)
        i += eat
    return "".join(out)


# ----------------------------------------------------------------------------------------------------------------
# static methods: String.num(...), String.chr(...), ...
# ----------------------------------------------------------------------------------------------------------------
@_static
def st_chr(code):
    if code < 0 or code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
        return engine_error("Unicode parsing error: Invalid unicode codepoint (%x)." % code, "")
    return chr(code) if code else ""


@_static
def st_num(number, decimals=-1):
    return num(float(number), decimals)


@_static
def st_num_int64(number, base=10, capitalize_hex=False):
    if base < 2 or base > 36:
        return engine_error("Cannot convert to base %d, since the value is %s." % (base, "less than 2." if base < 2 else "greater than 36."), "")
    return ("-" if number < 0 else "") + _int_to_base(abs(number), base, capitalize_hex)


@_static
def st_num_uint64(number, base=10, capitalize_hex=False):
    if base < 2 or base > 36:
        return engine_error("Cannot convert to base %d, since the value is %s." % (base, "less than 2." if base < 2 else "greater than 36."), "")
    return _int_to_base(number & 0xFFFFFFFFFFFFFFFF, base, capitalize_hex)


@_static
def st_num_scientific(number):
    return num_scientific(float(number))


@_static
def st_humanize_size(size):
    size &= 0xFFFFFFFFFFFFFFFF
    magnitude = 0
    div = 1
    while size > div * 1024 and magnitude < 6:
        div *= 1024
        magnitude += 1
    if magnitude == 0:
        return "%d B" % size
    suffix = ("", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB")[magnitude]
    q = size // div
    digits = 2 if q < 100 else (1 if q < 1024 else 0)
    return _pad_decimals(num(size / float(div)), digits) + " " + suffix


# ----------------------------------------------------------------------------------------------------------------
# dispatch
# ----------------------------------------------------------------------------------------------------------------
def scall(s, name, *args):
    """Call the String method `name` on `s` (a str/StringName/NodePath)."""
    fn = STRING_METHODS.get(name)
    if fn is None:
        raise GDError("Invalid call. Nonexistent function '%s' in base 'String'." % name)
    return fn(s, *args)


def _attach():
    for nm, fn in STRING_METHODS.items():
        setattr(StringName, nm, fn)


_attach()
